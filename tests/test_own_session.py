"""The launcher of the suite in a session of its own, and the guard that names it (M9.5b, ADR 0076).

**The launcher** (``tests/own_session.py``) is built here with real children, in a folder of the
test: a command that writes what it is and what it receives, sometimes with a grandchild in its
group. What is asserted is what the SPEC says of it: the command in a session of its own, with the
launcher's streams and environment; every ``SIGINT``, ``SIGTERM`` and ``SIGHUP`` handed to the
command's group each time it arrives; no kill of its own; the wait for the command and not for its
group; the command's exit, or 128 plus the signal that ended it; only the standard library.

**Inside the fences of M13.17b**, as every test (decision 158 (g)): the launches are the test's own,
from this file. Every test kills, at the end, the group its launcher made and waits for it to be
gone, and no test sends a signal to a group it did not make: the signals of the runner are sent to
the launcher's pid, as the runner sends them.

**The guard** is built by injection: the kernel and the reading of the sessions are arguments, so
``darwin`` with the session of pid 1, ``darwin`` with another, ``darwin`` with a reading that fails,
``win32`` and ``linux`` are each shown here, on any machine. The session of ``launchd`` itself is
not built — no test can — and the runs that hold the rule of the kernel are named in ADR 0076.
"""

from __future__ import annotations

import ast
import contextlib
import io
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from tests import machines, own_session
from tests.a_signal_already_there import born_ignoring, told_before_it_waits, written
from tests.awaited import first
from tests.conftest import pytest_configure, the_session_of_the_suite

LAUNCHER = machines.ROOT / "tests" / "own_session.py"
STARTED = re.compile(r"^own_session: pid (\d+), in a session of its own: (.*)$", re.MULTILINE)
"""The one line the launcher writes on stderr before anything else of its own."""

CHILD = """
import os, signal, subprocess, sys

record, role, leave_on = sys.argv[1], sys.argv[2], sys.argv[3]


def write(line):
    with open(record, "a", encoding="utf-8") as out:
        out.write(line + "\\n")


def got(number):
    name = signal.Signals(number).name
    write(f"{role} {name}")
    if name == leave_on:
        sys.exit(0)


told = {signal.SIGINT, signal.SIGTERM, signal.SIGHUP}
signal.pthread_sigmask(signal.SIG_BLOCK, told)
for number in told:
    signal.signal(number, signal.SIG_DFL)
write(f"ready {role} {os.getpid()} {os.getpgid(0)} {os.getsid(0)}")
if role == "child" and "with-a-grandchild" in sys.argv:
    stays = "never" if leave_on == "now" else leave_on
    subprocess.Popen([sys.executable, __file__, record, "grandchild", stays])
if leave_on == "now":
    sys.exit(0)
while True:
    got(signal.sigwait(told))
"""
"""A command that says what it is and every signal it receives, and leaves on the one it is told
to — or at once, ``now``, or ``never``. With ``with-a-grandchild`` it starts one in its own group,
which leaves on the same signal, and stays when the command leaves ``now``.

The three signals are blocked and taken with ``sigwait``, with no function on them (M9.8b): one that
came before the wait began was seen by nobody until the next. The grandchild is the same program:
it is born with them blocked, and takes them the same way."""


def until(check: Callable[[], bool], what: str, seconds: float = 20.0) -> None:
    """An event, waited for: ``seconds`` is the ceiling of a machine that does not answer, not the
    measure of anything."""
    deadline = time.monotonic() + seconds
    while not check():
        if time.monotonic() > deadline:
            pytest.fail(f"never happened within {seconds:g} s: {what}")
        time.sleep(0.01)


def gone(group: int) -> bool:
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


@dataclass
class Launched:
    """A launcher started by a test, with what it wrote and the group its command lives in."""

    process: subprocess.Popen[bytes]
    folder: Path
    record: Path
    groups: list[int]

    @property
    def stderr(self) -> str:
        return (self.folder / "stderr.txt").read_text(encoding="utf-8")

    @property
    def stdout(self) -> str:
        return (self.folder / "stdout.txt").read_text(encoding="utf-8")

    def lines(self) -> list[str]:
        if not self.record.exists():
            return []
        return self.record.read_text(encoding="utf-8").splitlines()

    def ready(self, role: str) -> int:
        """The pid of ``role``, once it has said it is ready."""
        until(lambda: any(line.startswith(f"ready {role} ") for line in self.lines()), role)
        (line,) = [line for line in self.lines() if line.startswith(f"ready {role} ")]
        return int(line.split()[2])

    def got(self, role: str, name: str) -> None:
        until(lambda: f"{role} {name}" in self.lines(), f"{role} got {name}")

    def ended(self) -> int:
        """The launcher's exit, waited for."""
        return self.process.wait(timeout=20)


@dataclass
class Launches:
    folder: Path
    made: list[Launched] = field(default_factory=list)

    def __call__(
        self,
        *command: str,
        env: dict[str, str] | None = None,
        stdin: Path | None = None,
        started: bool = True,
    ) -> Launched:
        folder = self.folder / f"launch-{len(self.made)}"
        folder.mkdir()
        record = folder / "record.txt"
        with contextlib.ExitStack() as files:
            process = subprocess.Popen(
                [sys.executable, "-I", str(LAUNCHER), *command],
                cwd=folder,
                env=env,
                stdin=files.enter_context(stdin.open("rb")) if stdin else subprocess.DEVNULL,
                stdout=files.enter_context((folder / "stdout.txt").open("wb")),
                stderr=files.enter_context((folder / "stderr.txt").open("wb")),
            )
        launched = Launched(process, folder, record, [])
        self.made.append(launched)
        if started:
            until(lambda: STARTED.search(launched.stderr) is not None, "the launcher's first line")
            match = STARTED.search(launched.stderr)
            assert match is not None
            launched.groups.append(int(match.group(1)))
        return launched


@pytest.fixture
def launches(tmp_path: Path) -> Iterator[Launches]:
    """The launchers of a test. At the end every launcher still alive is killed — by pid, it is the
    test's — and every group a launcher made for the test is killed and waited for until it is gone
    (decision 158 (g))."""
    made = Launches(tmp_path)
    try:
        yield made
    finally:
        for launched in made.made:
            if launched.process.poll() is None:
                launched.process.kill()
            launched.process.wait()
        for launched in made.made:
            for group in launched.groups:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(group, signal.SIGKILL)
        for launched in made.made:
            for group in launched.groups:
                until(lambda group=group: gone(group), f"the group {group} gone")


def child_of(launches: Launches, leave_on: str, *more: str) -> Launched:
    """The command that records, launched — with its record file named on its command line."""
    script = launches.folder / "child.py"
    script.write_text(CHILD, encoding="utf-8")
    record = launches.folder / f"record-{len(launches.made)}.txt"
    launched = launches(sys.executable, str(script), str(record), "child", leave_on, *more)
    launched.record = record
    return launched


# ----------------------------------------------------------------------------------------
# The launcher, with real children
# ----------------------------------------------------------------------------------------

posix = machines.needs(machines.POSIX, why="sessions, process groups and signals are POSIX's")


@posix
@pytest.mark.parametrize("name", own_session.PASSED_ON)
async def test_the_command_of_these_tests_told_before_its_wait_begins_says_it_and_leaves(
    tmp_path: Path, name: str
) -> None:
    """Of :data:`CHILD`, and not of the launcher (M9.8b): a signal that is already there when its
    wait begins is received like any other. What is built, and what is not, is in
    ``tests/a_signal_already_there.py``."""
    script, record = tmp_path / "child.py", tmp_path / "record.txt"
    script.write_text(CHILD, encoding="utf-8")
    number = getattr(signal, name)

    async with told_before_it_waits(script, number, str(record), "child", name) as process:
        code = await first(process.wait(), f"the end of a command told {name} before its wait")

    assert code == 0
    ready, *received = record.read_text(encoding="utf-8").splitlines()
    assert ready.startswith("ready child ") and received == [f"child {name}"]


@posix
@pytest.mark.parametrize("name", own_session.PASSED_ON)
async def test_the_command_of_these_tests_born_ignoring_a_signal_says_it_and_leaves(
    tmp_path: Path, name: str
) -> None:
    """What is ignored is inherited, and is thrown away even where it is blocked: the command takes
    it back. Told once it is ready, and not before."""
    script, record = tmp_path / "child.py", tmp_path / "record.txt"
    script.write_text(CHILD, encoding="utf-8")
    number = getattr(signal, name)

    async with born_ignoring(script, number, str(record), "child", name) as process:
        await first(written(record), "a command that says it is ready")
        process.send_signal(number)
        code = await first(process.wait(), f"the end of a command told {name}")

    assert code == 0
    assert record.read_text(encoding="utf-8").splitlines()[1:] == [f"child {name}"]


@posix
def test_the_command_runs_in_a_session_and_a_group_of_its_own(launches: Launches) -> None:
    launched = child_of(launches, "now")
    pid = launched.ready("child")
    (line,) = [line for line in launched.lines() if line.startswith("ready child ")]
    _, _, said_pid, pgid, sid = line.split()

    assert launched.ended() == 0
    assert int(said_pid) == int(pgid) == int(sid) == pid
    assert int(sid) != os.getsid(0), "the session is the command's, not the test's"
    assert launched.groups == [pid], "the first line names the command's pid, its group"
    match = STARTED.search(launched.stderr)
    assert match is not None and sys.executable in match.group(2)


@posix
def test_the_streams_and_the_environment_are_the_launcher_s(launches: Launches) -> None:
    said = launches.folder / "stdin.txt"
    said.write_text("a line from the launcher's stdin\n", encoding="utf-8")
    echo = (
        "import os, sys; line = sys.stdin.readline().strip(); "
        "print('out:' + line); print('err:' + line, file=sys.stderr); "
        "print('env:' + os.environ['OWN_SESSION_PASSED'])"
    )
    env = dict(os.environ, OWN_SESSION_PASSED="a value given to the launcher")

    launched = launches(sys.executable, "-c", echo, env=env, stdin=said)

    assert launched.ended() == 0
    assert "out:a line from the launcher's stdin" in launched.stdout
    assert "env:a value given to the launcher" in launched.stdout
    assert "err:a line from the launcher's stdin" in launched.stderr


@posix
@pytest.mark.parametrize("code", [0, 3])
def test_the_exit_of_the_command_is_the_launcher_s(launches: Launches, code: int) -> None:
    launched = launches(sys.executable, "-c", f"raise SystemExit({code})")

    assert launched.ended() == code


@posix
def test_a_command_killed_by_a_signal_is_128_plus_its_number_and_said(launches: Launches) -> None:
    launched = launches(
        sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGTERM)"
    )

    assert launched.ended() == 128 + signal.SIGTERM
    assert "SIGTERM" in launched.stderr


@posix
@pytest.mark.parametrize("name", own_session.PASSED_ON)
def test_a_signal_to_the_launcher_reaches_the_command_and_its_group(
    launches: Launches, name: str
) -> None:
    launched = child_of(launches, name, "with-a-grandchild")
    launched.ready("child")
    launched.ready("grandchild")

    os.kill(launched.process.pid, getattr(signal, name))

    assert launched.ended() == 0, "the launcher waited, and the command left with 0"
    launched.got("child", name)
    launched.got("grandchild", name)


@posix
def test_two_signals_in_a_row_reach_the_group_both_and_in_their_order(
    launches: Launches,
) -> None:
    """What the runner does at the limit of a step: ``SIGINT``, and then ``SIGTERM``."""
    launched = child_of(launches, "SIGTERM", "with-a-grandchild")
    launched.ready("child")
    launched.ready("grandchild")

    os.kill(launched.process.pid, signal.SIGINT)
    launched.got("child", "SIGINT")
    launched.got("grandchild", "SIGINT")
    os.kill(launched.process.pid, signal.SIGTERM)

    assert launched.ended() == 0
    launched.got("grandchild", "SIGTERM")
    for role in ("child", "grandchild"):
        mine = [line for line in launched.lines() if line.startswith(f"{role} SIG")]
        assert mine == [f"{role} SIGINT", f"{role} SIGTERM"]


@posix
def test_the_launcher_does_not_die_of_a_signal_it_hands_on_and_kills_nobody(
    launches: Launches,
) -> None:
    """A command that stays after ``SIGTERM``: the launcher stays with it, kills nothing, and
    hands on the next signal too."""
    launched = child_of(launches, "SIGHUP")
    pid = launched.ready("child")

    os.kill(launched.process.pid, signal.SIGTERM)
    launched.got("child", "SIGTERM")
    assert launched.process.poll() is None, "the launcher left after a signal it handed on"
    assert alive(pid), "the command is not killed"
    os.kill(launched.process.pid, signal.SIGHUP)

    assert launched.ended() == 0
    launched.got("child", "SIGHUP")


@posix
def test_the_launcher_waits_for_its_command_and_not_for_its_group(launches: Launches) -> None:
    launched = child_of(launches, "now", "with-a-grandchild")
    grandchild = launched.ready("grandchild")

    assert launched.ended() == 0
    assert alive(grandchild), "the grandchild was left in the group, and the launcher did not wait"


@posix
def test_a_command_that_does_not_start_is_127_and_said(launches: Launches) -> None:
    missing = str(launches.folder / "no-such-command")

    launched = launches(missing, started=False)

    assert launched.ended() == 127
    assert "no-such-command" in launched.stderr


@posix
def test_without_a_command_it_says_how_and_is_2(launches: Launches) -> None:
    launched = launches(started=False)

    assert launched.ended() == 2
    assert own_session.USAGE in launched.stderr


# ----------------------------------------------------------------------------------------
# The launcher, by injection
# ----------------------------------------------------------------------------------------


def test_every_signal_is_handed_on_each_time_and_in_its_order() -> None:
    handed: list[tuple[int, int]] = []
    forwarder = own_session.Forwarder(lambda group, number: handed.append((group, number)))
    forwarder.started(4242)

    forwarder(signal.SIGINT)
    forwarder(signal.SIGTERM)
    forwarder(signal.SIGINT)

    assert handed == [(4242, signal.SIGINT), (4242, signal.SIGTERM), (4242, signal.SIGINT)]


def test_a_signal_that_arrives_before_the_command_is_handed_on_when_it_exists() -> None:
    handed: list[tuple[int, int]] = []
    forwarder = own_session.Forwarder(lambda group, number: handed.append((group, number)))

    forwarder(signal.SIGTERM)
    assert handed == []
    forwarder.started(4242)

    assert handed == [(4242, signal.SIGTERM)]


def test_a_group_that_is_gone_is_not_an_error() -> None:
    """The command left between the signal and its handing on (decision 158 (e))."""

    def gone_already(group: int, number: int) -> None:
        raise ProcessLookupError(3, "No such process")

    forwarder = own_session.Forwarder(gone_already)
    forwarder.started(4242)

    forwarder(signal.SIGINT)


def test_a_system_without_sessions_is_refused_with_2() -> None:
    said = io.StringIO()

    assert own_session.main(["make", "check"], posix=False, err=said) == 2
    assert "POSIX" in said.getvalue()


def not_standard(source: str) -> list[str]:
    """The modules a source imports that are not of the standard library (decision 158 (f))."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""] if node.level == 0 else ["." * node.level]
        else:
            continue
        found += [
            name
            for name in names
            if name.split(".")[0] not in sys.stdlib_module_names and name != "__future__"
        ]
    return found


def test_the_launcher_imports_only_the_standard_library() -> None:
    assert not_standard(LAUNCHER.read_text(encoding="utf-8")) == []


def test_an_import_from_outside_the_standard_library_is_found() -> None:
    source = LAUNCHER.read_text(encoding="utf-8")

    assert not_standard(source + "\nimport pytest\n") == ["pytest"]
    assert not_standard(source + "\nfrom tests import machines\n") == ["tests"]
    assert not_standard(source + "\nfrom . import machines\n") == ["."]


# ----------------------------------------------------------------------------------------
# The guard, by injection
# ----------------------------------------------------------------------------------------


def sessions(suite: int, launchd: int, asked: list[int] | None = None) -> Callable[[int], int]:
    def read(pid: int) -> int:
        if asked is not None:
            asked.append(pid)
        return {0: suite, 1: launchd}[pid]

    return read


def test_on_darwin_in_the_session_of_launchd_the_suite_does_not_start() -> None:
    said = own_session.refusal("darwin", sessions(1, 1))

    assert said == own_session.REFUSED
    assert own_session.COMMAND in said
    assert "launchd" in said and "SIGSTOP" in said and "SIGHUP" in said and "ADR 0076" in said


def test_on_darwin_in_a_session_of_its_own_the_suite_starts() -> None:
    assert own_session.refusal("darwin", sessions(30922, 1)) is None


@pytest.mark.parametrize("pid", [0, 1])
def test_on_darwin_a_reading_that_fails_stops_the_suite_and_says_what_and_why(pid: int) -> None:
    def read(asked: int) -> int:
        if asked == pid:
            raise PermissionError(1, "Operation not permitted")
        return 1

    said = own_session.refusal("darwin", read)

    assert said is not None and said != own_session.REFUSED
    assert f"os.getsid({pid})" in said
    assert "PermissionError" in said and "Operation not permitted" in said


@pytest.mark.parametrize("kernel", ["win32", "linux"])
def test_off_darwin_nothing_is_read_and_nothing_is_said(kernel: str) -> None:
    asked: list[int] = []

    assert own_session.refusal(kernel, sessions(1, 1, asked)) is None
    assert asked == []


class MainProcess:
    """A configuration of pytest as the guard sees it in the main process: no ``workerinput``."""


class Worker:
    """A configuration of pytest in a worker of xdist."""

    workerinput: dict[str, str] = {}


def test_the_hook_refuses_in_the_main_process_and_asks_nothing_in_a_worker() -> None:
    asked: list[int] = []

    with pytest.raises(pytest.UsageError) as refused:
        the_session_of_the_suite(MainProcess(), "darwin", sessions(1, 1, asked))
    assert str(refused.value) == own_session.REFUSED
    assert asked == [0, 1]

    asked.clear()
    the_session_of_the_suite(Worker(), "darwin", sessions(1, 1, asked))
    assert asked == []

    the_session_of_the_suite(MainProcess(), "darwin", sessions(30922, 1))


def test_the_guard_is_the_first_thing_the_suite_does() -> None:
    """Before ``suite_log.configured`` and before the fences (decision 159 (d)): the first
    statement of ``pytest_configure`` after its docstring."""
    import inspect

    body = ast.parse(inspect.getsource(pytest_configure)).body[0]
    assert isinstance(body, ast.FunctionDef)
    first = body.body[1]

    assert isinstance(first, ast.Expr) and isinstance(first.value, ast.Call)
    assert ast.unparse(first.value.func) == "the_session_of_the_suite"
    assert [ast.unparse(argument) for argument in first.value.args] == [
        "config",
        "machines.here().kernel",
        "machines.session_of",
    ]
