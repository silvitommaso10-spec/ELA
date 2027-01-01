"""The launcher of ``terminal.run``, on **real children** (M13.2, ADR 0047).

What the tool decides — ``argv``, the environment, the folder, the times, the two halves of the
output — the launcher executes to the letter, and this file asserts it where it can only be
asserted: on a process that really starts. Plain POSIX, so it runs on both runners of ``make
check``; the grandchildren are made with ``sys.executable``, which every runner has.

Each property is asserted as a **fact**, not as a time (ADR 0026 §6): the group is empty when the
launcher returns, the grandchild that held the pipe did not hold the launcher. Where a wait is
unavoidable it is a deadlock guard — a hang becomes a failure — and never what decides the verdict.
"""

from __future__ import annotations

import asyncio
import contextlib
import gc
import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine import ProcessGroupLauncher
from ela.ports import Command, Ending
from ela.testing.fakes import FakeStop
from tests.awaited import AN_HOUR, CEILING, clock_in_hand, ended, first

GUARD = 30.0
"""A deadlock guard, and nothing else: no verdict here depends on it."""
ENVIRONMENT = (
    ("PATH", "/usr/bin:/bin:/usr/sbin:/sbin"),
    ("HOME", "/tmp/ela-casa"),
    ("TMPDIR", "/tmp/ela-tmp"),
    ("LANG", "C.UTF-8"),
)


def command(
    *argv: str,
    folder: Path,
    timeout: float = GUARD,
    grace: float = 0.2,
    head: int = 4096,
    tail: int = 4096,
) -> Command:
    return Command(
        argv=argv,
        environment=ENVIRONMENT,
        folder=str(folder),
        timeout=timeout,
        grace=grace,
        head=head,
        tail=tail,
    )


def python(source: str) -> tuple[str, str, str]:
    return (sys.executable, "-c", textwrap.dedent(source))


@pytest.fixture
def launcher() -> ProcessGroupLauncher:
    return ProcessGroupLauncher(asyncio.Event())


@pytest.fixture
def leftovers() -> Iterator[list[int]]:
    """Pids a test made on purpose to outlive its launcher: killed at the end whatever happens."""
    pids: list[int] = []
    yield pids
    for pid in pids:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)


def gone(group: int) -> bool:
    """Whether the kernel knows no process of ``group``. macOS answers «not permitted» of a group
    whose processes have all ended and nobody has collected yet: it is still there."""
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def gone_pid(pid: int) -> bool:
    """One process, asked of the kernel: a zombie nobody reaps yet counts as gone, because it runs
    nothing — and the launcher's child is reaped by the loop, its grandchildren by nobody here."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return _zombie(pid)


def _zombie(pid: int) -> bool:
    state = subprocess.run(
        ["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, check=False
    )
    return state.stdout.strip().startswith("Z") or not state.stdout.strip()


# ----------------------------------------------------------------------------------------
# What the child receives
# ----------------------------------------------------------------------------------------


async def test_argv_arrives_as_a_list_and_nothing_is_interpreted_on_the_way(
    launcher: ProcessGroupLauncher, tmp_path: Path
) -> None:
    """Criterion 1: a space, a quote, a ``$`` and a backslash arrive identical — no shell."""
    arguments = ("una frase con spazi", "'virgolette'", '"doppie"', "$HOME", "a\\b", "*")

    ran = await launcher.run(
        command(
            *python("import json, sys; print(json.dumps(sys.argv[1:]))"),
            *arguments,
            folder=tmp_path,
        ),
        FakeStop(),
    )

    assert ran.ending is Ending.EXITED and ran.code == 0
    assert json.loads(ran.stdout.head) == list(arguments)


async def test_the_child_receives_the_closed_environment_and_nothing_else(
    launcher: ProcessGroupLauncher, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Criterion 4: ``/usr/bin/env`` prints the four names, and a variable of the Core's does not
    arrive — nor ``SSH_AUTH_SOCK``, nor a ``PATH`` with ``.venv/bin`` in front."""
    monkeypatch.setenv("ELA_API_TOKEN_DI_PROVA", "non-deve-arrivare")
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/agente")

    ran = await launcher.run(command("/usr/bin/env", folder=tmp_path), FakeStop())

    assert ran.ending is Ending.EXITED and ran.code == 0
    printed = ran.stdout.head.decode().splitlines()
    assert sorted(printed) == sorted(f"{name}={value}" for name, value in ENVIRONMENT)


async def test_the_child_starts_in_the_folder_it_was_given_and_never_in_ela_s(
    launcher: ProcessGroupLauncher, tmp_path: Path
) -> None:
    """Criterion 9: today every child of ELA starts in ELA's folder, which holds its ``.env``."""
    folder = (tmp_path / "progetto").resolve()
    folder.mkdir()

    ran = await launcher.run(
        command(*python("import os; print(os.getcwd())"), folder=folder), FakeStop()
    )

    assert ran.stdout.head.decode().strip() == str(folder)
    assert Path.cwd().resolve() != folder


def test_the_child_reads_the_end_of_file_and_not_the_stdin_of_ela(tmp_path: Path) -> None:
    """Criterion 5: the Core is given a stdin **with data in it**, and its child reads nothing.

    In a process of its own, because a worker of the suite must keep its own stdin: the Core here
    is a small script that runs the launcher, and the data is on its stdin, as a TTY would be.
    """
    script = textwrap.dedent(
        f"""
        import asyncio, sys
        from ela.infrastructure.machine import ProcessGroupLauncher
        from ela.ports import Command
        from ela.testing.fakes import FakeStop
        child = [sys.executable, "-c", "import sys; print(repr(sys.stdin.read()))"]
        ran = asyncio.run(ProcessGroupLauncher(asyncio.Event()).run(Command(
            argv=tuple(child), environment={ENVIRONMENT!r}, folder={str(tmp_path)!r},
            timeout=30.0, grace=0.2, head=4096, tail=4096), FakeStop()))
        print(ran.stdout.head.decode().strip())
        """
    )

    core = subprocess.run(
        [sys.executable, "-c", script],
        input=b"dati che il figlio non deve leggere\n",
        capture_output=True,
        timeout=GUARD,
        check=True,
    )

    assert core.stdout.decode().strip() == "''"


# ----------------------------------------------------------------------------------------
# How it ends, and what it leaves behind
# ----------------------------------------------------------------------------------------


async def test_a_code_is_an_exit_and_a_signal_is_a_signal(
    launcher: ProcessGroupLauncher, tmp_path: Path
) -> None:
    exited = await launcher.run(
        command(*python("raise SystemExit(3)"), folder=tmp_path), FakeStop()
    )
    hung_up = await launcher.run(
        command(*python("import os, signal; os.kill(os.getpid(), signal.SIGHUP)"), folder=tmp_path),
        FakeStop(),
    )

    assert (exited.ending, exited.code, exited.signal) == (Ending.EXITED, 3, None)
    assert (hung_up.ending, hung_up.code, hung_up.signal) == (Ending.SIGNALLED, None, 1)


def grandchild(pids: Path) -> str:
    """A child that makes a grandchild, says both pids — on stdout and in ``pids``, which is the
    event a test waits for — prints a line, and never ends by itself."""
    return f"""
        import os, pathlib, subprocess, sys, time
        grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        print("parziale", flush=True)
        pathlib.Path({str(pids)!r}).write_text(f"{{os.getpid()}} {{grandchild.pid}}")
        time.sleep(600)
    """


async def written(pids: Path) -> tuple[int, int]:
    """The two pids, once the child has written them: a wait on an event, under the guard."""
    async with asyncio.timeout(GUARD):
        while len(said := (pids.read_text() if pids.exists() else "").split()) < 2:
            await asyncio.sleep(0.02)
    return int(said[0]), int(said[1])


async def test_past_the_timeout_the_group_is_empty_when_the_launcher_returns(
    launcher: ProcessGroupLauncher, tmp_path: Path, leftovers: list[int]
) -> None:
    """Criterion 10: the grandchild included, and asserted as a fact of the process table."""
    pids = tmp_path / "pids"
    running = asyncio.create_task(
        launcher.run(command(*python(grandchild(pids)), folder=tmp_path, timeout=3.0), FakeStop())
    )
    child, grand = await written(pids)
    leftovers.extend((child, grand))

    ran = await asyncio.wait_for(running, GUARD)

    assert ran.ending is Ending.TIMED_OUT
    assert gone(child), "the group of the command outlived the launcher"
    assert b"parziale" in ran.stdout.head, "and what it printed until then is kept"


async def test_at_the_signal_of_stopping_the_group_is_emptied_the_same_way(
    tmp_path: Path, leftovers: list[int]
) -> None:
    """«La ripresa»: a Ctrl-C of ``ela serve`` does not reach a group of its own, so ELA does."""
    stopping = asyncio.Event()
    pids = tmp_path / "pids"
    running = asyncio.create_task(
        ProcessGroupLauncher(stopping).run(
            command(*python(grandchild(pids)), folder=tmp_path), FakeStop()
        )
    )
    child, grand = await written(pids)
    leftovers.extend((child, grand))
    stopping.set()

    ran = await asyncio.wait_for(running, GUARD)

    assert ran.ending is Ending.STOPPED
    assert gone(child)
    assert b"parziale" in ran.stdout.head


async def test_once_stopping_nothing_new_starts(tmp_path: Path) -> None:
    stopping = asyncio.Event()
    stopping.set()

    ran = await ProcessGroupLauncher(stopping).run(
        command(*python("print('partito')"), folder=tmp_path), FakeStop()
    )

    assert ran.ending is Ending.STOPPED
    assert ran.stdout.total == 0


async def test_a_program_that_ends_leaving_a_descendant_on_its_pipe_has_ended(
    launcher: ProcessGroupLauncher, tmp_path: Path, leftovers: list[int]
) -> None:
    """A program ended by itself is ``EXITED`` with its code, never a timeout: a descendant left in
    its group on the pipe does not hold the launcher until the timeout — it is stopped with the
    group, which is empty when the launcher returns (ADR 0047 §7). Before, the launcher waited the
    whole timeout for the pipe and reported ``TIMED_OUT`` for a program that had returned 0."""
    leaving = """
        import subprocess, sys
        left = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        print(left.pid, flush=True)
    """

    ran = await asyncio.wait_for(
        launcher.run(command(*python(leaving), folder=tmp_path, timeout=GUARD * 2), FakeStop()),
        GUARD,
    )

    left = int(ran.stdout.head.decode().split()[0])
    leftovers.append(left)
    assert (ran.ending, ran.code) == (Ending.EXITED, 0)
    assert gone_pid(left), "the descendant left in the group outlived the launcher"


async def test_a_grandchild_that_escapes_the_group_does_not_hold_the_launcher(
    launcher: ProcessGroupLauncher, tmp_path: Path, leftovers: list[int]
) -> None:
    """Decision 7's declared limit: a program that makes a session of its own survives — and it
    must not keep the launcher waiting on a pipe it still holds, nor turn the end of the program
    that made it into a timeout."""
    escaping = """
        import os, subprocess, sys
        escaped = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(600)"], start_new_session=True
        )
        print(escaped.pid, flush=True)
    """

    ran = await asyncio.wait_for(
        launcher.run(command(*python(escaping), folder=tmp_path, timeout=GUARD * 2), FakeStop()),
        GUARD,
    )

    leftovers.append(int(ran.stdout.head.decode().split()[0]))
    assert (ran.ending, ran.code) == (Ending.EXITED, 0)


async def test_a_grandchild_that_ignores_sigterm_is_killed_and_the_group_emptied(
    tmp_path: Path, leftovers: list[int]
) -> None:
    """The breath ends, ``SIGKILL`` goes to the group, and the launcher returns only when the kernel
    knows no process of it — the case ADR 0047 §7 measured at 2024–2028 ms. The grandchild says it
    is deaf to ``SIGTERM`` before the stop is raised: an event, not a sleep."""
    stopping = asyncio.Event()
    ready = tmp_path / "sordo"
    deaf = (
        "import pathlib, signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
        f"pathlib.Path({str(ready)!r}).write_text('x'); time.sleep(600)"
    )
    source = f"""
        import os, subprocess, sys, time
        grandchild = subprocess.Popen([sys.executable, "-c", {deaf!r}])
        print(os.getpid(), grandchild.pid, flush=True)
        time.sleep(600)
    """
    running = asyncio.create_task(
        ProcessGroupLauncher(stopping).run(command(*python(source), folder=tmp_path), FakeStop())
    )
    async with asyncio.timeout(GUARD):
        while not ready.exists():
            await asyncio.sleep(0.02)
    stopping.set()

    ran = await asyncio.wait_for(running, GUARD)

    child, grand = (int(pid) for pid in ran.stdout.head.decode().split())
    leftovers.extend((child, grand))
    assert ran.ending is Ending.STOPPED
    assert gone(child), "the group outlived the launcher"
    assert gone_pid(grand), "the grandchild deaf to SIGTERM outlived the launcher"


async def test_a_task_stopped_after_the_exec_stops_the_group_and_says_who_asked(
    launcher: ProcessGroupLauncher, tmp_path: Path, leftovers: list[int]
) -> None:
    """The stop of the task, not of ELA (M6.3c, ADR 0054 §3): the program is past its point, and
    the group is stopped as for the timeout — the ending is ``HALTED``, and no process of the group
    outlives the launcher. The child says it has started before the stop is raised: an event, not
    a sleep."""
    ready = tmp_path / "partito"
    source = f"""
        import os, pathlib, time
        print(os.getpid(), flush=True)
        pathlib.Path({str(ready)!r}).write_text("x")
        time.sleep(600)
    """
    stop = FakeStop()
    running = asyncio.create_task(launcher.run(command(*python(source), folder=tmp_path), stop))
    async with asyncio.timeout(GUARD):
        while not ready.exists():
            await asyncio.sleep(0.02)
    stop.event.set()

    ran = await asyncio.wait_for(running, GUARD)

    (child,) = (int(pid) for pid in ran.stdout.head.decode().split())
    leftovers.append(child)
    assert ran.ending is Ending.HALTED
    assert gone(child), "the group outlived the launcher"


async def test_a_cancelled_run_kills_the_group_and_goes_away(
    launcher: ProcessGroupLauncher, tmp_path: Path, leftovers: list[int]
) -> None:
    """Cancelled once the child and its own child are there — they say so —, the run comes back
    with its group **already** empty: a fact of the process table at that instant, not of a while
    after it."""
    pids = tmp_path / "pids"
    running = asyncio.create_task(
        launcher.run(command(*python(grandchild(pids)), folder=tmp_path), FakeStop())
    )
    try:
        child, grand = await first(written(pids), "the pids of the child and of its own", running)
        leftovers.extend((child, grand))
    finally:
        running.cancel()
        await asyncio.wait({running}, timeout=GUARD)

    assert running.cancelled(), "the cancellation goes out as it came"
    assert gone(child), "the group outlived the cancelled run"
    assert gone_pid(grand), "the grandchild outlived the cancelled run"


# ----------------------------------------------------------------------------------------
# Cancelled while it starts (M13.2b)
# ----------------------------------------------------------------------------------------


HELD = GUARD + CEILING
"""How long a run is waited for whose launch the test holds: the hold has its own guard, and it is
inside this wait. A deadlock guard too: a green test is over in a fraction of a second."""


def at_the_launch(
    monkeypatch: pytest.MonkeyPatch, then: Callable[[], None]
) -> list[subprocess.Popen[bytes]]:
    """``then`` is called **inside the launch**: the kernel has started the launcher's program, or
    refused it, and the launch has not come back to the loop yet. A slow machine gives that instant
    by chance — the macOS runner did, on 2026-12-28 —; here the test makes it. What the test starts
    by other means (``ps``) has no session of its own, and is left alone. Returns the programs."""
    real = subprocess.Popen
    started: list[subprocess.Popen[bytes]] = []

    def popen(*arguments: Any, **named: Any) -> subprocess.Popen[bytes]:
        if not named.get("start_new_session"):
            return real(*arguments, **named)
        try:
            started.append(real(*arguments, **named))
            return started[-1]
        finally:
            then()

    monkeypatch.setattr(subprocess, "Popen", popen)
    return started


def said_by(pids: Path) -> tuple[int, int]:
    """The two pids, waited for **without giving the loop a turn**: the launch is held here."""
    deadline = time.monotonic() + GUARD
    while len(said := (pids.read_text() if pids.exists() else "").split()) < 2:
        assert time.monotonic() < deadline, "the program never said its pids"
        time.sleep(0.002)
    return int(said[0]), int(said[1])


def cancel_after(turns: int, running: Callable[[], asyncio.Task[Any]]) -> None:
    """Cancel the run ``turns`` turns of the loop from now; 0 is now."""
    if turns:
        asyncio.get_running_loop().call_soon(cancel_after, turns - 1, running)
    else:
        running().cancel()


async def over(running: asyncio.Task[Any], leftovers: list[int]) -> None:
    """The run is over before the test is, whatever it did: what holds one that never came back is
    the group it left alive, whose number is its first process."""
    if not running.done():
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(leftovers[0], signal.SIGKILL)
        for pid in leftovers:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
    await ended("the run", running)


@pytest.mark.parametrize("turns", range(10))
async def test_a_run_cancelled_while_its_program_starts_leaves_nothing_alive(
    launcher: ProcessGroupLauncher,
    tmp_path: Path,
    leftovers: list[int],
    monkeypatch: pytest.MonkeyPatch,
    turns: int,
) -> None:
    """The program is there, and has a child of its own, when the cancellation comes; the launch is
    not back. ``turns`` are the ones the loop takes to bring it back, and one more, a case each: to
    the caller they are one instant, «cancelled», and what it is owed is the same — the cancellation
    goes out, and the group is **already** empty."""
    pids = tmp_path / "pids"

    def there() -> None:
        leftovers.extend(said_by(pids))
        cancel_after(turns, lambda: running)

    at_the_launch(monkeypatch, there)
    running = asyncio.create_task(
        launcher.run(command(*python(grandchild(pids)), folder=tmp_path), FakeStop())
    )
    try:
        await asyncio.wait({running}, timeout=HELD)
        assert running.done(), "the cancelled run never came back"
        child, grand = leftovers
        assert gone(child), "the group outlived the cancelled run"
        assert gone_pid(grand), "the grandchild outlived the cancelled run"
        assert running.cancelled(), "the cancellation goes out as it came"
    finally:
        await over(running, leftovers)


@pytest.mark.parametrize("between", [2, 5, 8])
async def test_a_run_cancelled_twice_while_its_program_starts_is_emptied_after_it_is_gone(
    launcher: ProcessGroupLauncher,
    tmp_path: Path,
    leftovers: list[int],
    monkeypatch: pytest.MonkeyPatch,
    between: int,
) -> None:
    """Who cancels again, some turns later, is not made to wait: the run goes away at once. What the
    first cancellation began goes on without it, and the group is emptied all the same."""
    pids = tmp_path / "pids"

    def there() -> None:
        leftovers.extend(said_by(pids))
        cancel_after(0, lambda: running)
        cancel_after(between, lambda: running)

    async def nobody_left() -> None:
        while not (gone(leftovers[0]) and gone_pid(leftovers[1])):
            await asyncio.sleep(0.02)

    at_the_launch(monkeypatch, there)
    running = asyncio.create_task(
        launcher.run(command(*python(grandchild(pids)), folder=tmp_path), FakeStop())
    )
    try:
        await asyncio.wait({running}, timeout=HELD)
        assert running.cancelled(), "the cancellation goes out as it came"
        await first(nobody_left(), "the end of the group of a run cancelled twice")
    finally:
        await over(running, leftovers)


async def test_a_run_cancelled_while_it_starts_closes_the_pipes_an_escaped_grandchild_holds(
    launcher: ProcessGroupLauncher,
    tmp_path: Path,
    leftovers: list[int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Decision 7's declared limit, at this instant too: who left the group survives — and neither
    holds the launcher nor keeps its pipes open on this side."""
    pids = tmp_path / "pids"
    escaping = f"""
        import os, pathlib, subprocess, sys, time
        escaped = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(600)"], start_new_session=True
        )
        pathlib.Path({str(pids)!r}).write_text(f"{{os.getpid()}} {{escaped.pid}}")
        time.sleep(600)
    """

    def there() -> None:
        leftovers.extend(said_by(pids))
        cancel_after(0, lambda: running)

    started = at_the_launch(monkeypatch, there)
    running = asyncio.create_task(
        launcher.run(command(*python(escaping), folder=tmp_path), FakeStop())
    )
    try:
        await asyncio.wait({running}, timeout=HELD)
        assert running.done(), "the cancelled run never came back"
        child, escaped = leftovers
        assert running.cancelled()
        assert gone(child), "the group outlived the cancelled run"
        assert not gone_pid(escaped), "it left the group: this test needs it alive, on the pipes"
        (program,) = started
        assert program.stdout is not None and program.stderr is not None
        async with asyncio.timeout(CEILING):
            while not (program.stdout.closed and program.stderr.closed):
                await asyncio.sleep(0)
    finally:
        await over(running, leftovers)


async def test_a_run_cancelled_while_it_starts_gives_its_program_the_breath(
    launcher: ProcessGroupLauncher,
    tmp_path: Path,
    leftovers: list[int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Stopped like any other: ``SIGTERM`` first, and then **the time its command gives it** to put
    away what it was doing. The program holds the signal until it waits for it: none is lost.

    The command gives it an hour, and at half of it ELA has looked again and the program is still
    there, putting away (M9.12: it put away in a fifth of a second, and a breath of ELA's own,
    whatever the command said, was enough). The clock of the loop is the test's."""
    pids, asked, goes_on, put_away = (
        tmp_path / one for one in ("pids", "chiesto", "avanti", "riposto")
    )
    tidy = f"""
        import os, pathlib, signal, time
        signal.pthread_sigmask(signal.SIG_BLOCK, {{signal.SIGTERM}})
        pathlib.Path({str(pids)!r}).write_text(f"{{os.getpid()}} {{os.getpid()}}")
        signal.sigwait({{signal.SIGTERM}})
        pathlib.Path({str(asked)!r}).write_text("x")
        while not pathlib.Path({str(goes_on)!r}).exists():
            time.sleep(0.01)
        pathlib.Path({str(put_away)!r}).write_text("x")
    """
    looks, signals, moves_on = 0, os.killpg, clock_in_hand()

    def looked(group: int, sent: int) -> None:
        nonlocal looks
        looks += sent == 0
        signals(group, sent)

    def there() -> None:
        leftovers.extend(said_by(pids))
        cancel_after(0, lambda: running)

    async def until(holds: Callable[[], bool]) -> None:
        while not holds():
            await asyncio.sleep(0.01)

    monkeypatch.setattr(os, "killpg", looked)
    at_the_launch(monkeypatch, there)
    running = asyncio.create_task(
        launcher.run(command(*python(tidy), folder=tmp_path, grace=AN_HOUR), FakeStop())
    )
    try:
        await first(until(asked.exists), "the signal that asks it to end", running)
        moves_on(AN_HOUR / 2)
        before = looks
        await first(until(lambda: looks >= before + 2), "ELA looking twice more", running)
        goes_on.write_text("x")
        await asyncio.wait({running}, timeout=HELD)
        assert running.cancelled()
        assert put_away.exists(), "the program was killed before its breath was over"
    finally:
        await over(running, leftovers)


@pytest.mark.parametrize("late", [False, True], ids=["at once", "a few turns later"])
async def test_a_run_cancelled_while_its_launch_is_refused_goes_away_and_leaves_no_exception(
    launcher: ProcessGroupLauncher, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, late: bool
) -> None:
    """Nothing started, so there is nothing to empty: the cancellation goes out as it came, and the
    refusal, which nobody will ask for any more, is not left in a task for the loop to complain of.

    The kernel refuses an ``exec`` at once. What a launch can refuse later is the connecting of its
    pipes, and there the loop's launch is the test's: it fails after some turns."""
    garbage = tmp_path / "non-un-programma"
    garbage.write_bytes(b"\x00\x01\x02 non sono un eseguibile")
    garbage.chmod(0o755)
    loop = asyncio.get_running_loop()
    complaints: list[dict[str, Any]] = []
    loop.set_exception_handler(lambda _, said: complaints.append(said))
    running: list[asyncio.Task[Any]] = []

    async def refused_later(*_: Any, **__: Any) -> None:
        cancel_after(0, lambda: running[0])
        for _ in range(5):
            await asyncio.sleep(0)
        raise OSError("the pipes of the program could not be connected")

    if late:
        monkeypatch.setattr(loop, "subprocess_exec", refused_later)
    else:
        at_the_launch(monkeypatch, lambda: cancel_after(0, lambda: running[0]))
    running.append(
        asyncio.create_task(launcher.run(command(str(garbage), folder=tmp_path), FakeStop()))
    )

    await asyncio.wait(running, timeout=CEILING)
    cancelled = running[0].cancelled()
    running.clear()  # a task is heard of when nobody holds it: its caller's traceback does
    for _ in range(10):
        await asyncio.sleep(0)
    gc.collect()

    assert cancelled, "the cancellation goes out as it came"
    assert complaints == []


async def test_between_the_stop_it_was_asked_after_and_the_fork_the_loop_takes_no_turn(
    launcher: ProcessGroupLauncher, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What ``terminal.run`` declares (``stop_point``, ADR 0054 §3): it listens for the stop of its
    task right before the launcher, so no stop can come between that and the program's start."""
    order: list[str] = []
    at_the_launch(monkeypatch, lambda: order.append("the fork"))
    running = asyncio.create_task(
        launcher.run(command(*python("pass"), folder=tmp_path), FakeStop())
    )
    asyncio.get_running_loop().call_soon(order.append, "another turn of the loop")

    await asyncio.wait_for(running, GUARD)

    assert order == ["the fork", "another turn of the loop"]


async def test_what_the_kernel_refuses_is_a_run_that_never_started(
    launcher: ProcessGroupLauncher, tmp_path: Path
) -> None:
    """Decision 5: the one refusal that is only found by trying."""
    garbage = tmp_path / "non-un-programma"
    garbage.write_bytes(b"\x00\x01\x02 non sono un eseguibile")
    garbage.chmod(0o755)

    ran = await launcher.run(command(str(garbage), folder=tmp_path), FakeStop())

    assert ran.ending is Ending.NOT_STARTED
    assert ran.failure is not None and "Errno" in ran.failure


# ----------------------------------------------------------------------------------------
# The output: capped while it is read, and counted in raw bytes
# ----------------------------------------------------------------------------------------


async def test_the_output_is_capped_while_it_is_read_and_every_byte_is_counted(
    launcher: ProcessGroupLauncher, tmp_path: Path
) -> None:
    """Decision 8: 100 000 bytes through a launcher that keeps ten of the head and ten of the tail.

    The two streams are kept apart, each with its own counts.
    """
    source = """
        import sys
        sys.stdout.write("".join(str(n % 10) for n in range(100000)))
        sys.stderr.write("errore")
    """

    ran = await launcher.run(
        command(*python(source), folder=tmp_path, head=10, tail=10), FakeStop()
    )

    assert ran.stdout.head == b"0123456789"
    assert ran.stdout.tail == b"0123456789"
    assert ran.stdout.total == 100000
    assert (ran.stderr.head + ran.stderr.tail, ran.stderr.total) == (b"errore", 6)


async def test_what_fits_is_kept_whole(launcher: ProcessGroupLauncher, tmp_path: Path) -> None:
    ran = await launcher.run(
        command(*python("print('corto')"), folder=tmp_path, head=10, tail=10), FakeStop()
    )

    assert ran.stdout.head + ran.stdout.tail == b"corto\n"
    assert ran.stdout.total == 6
