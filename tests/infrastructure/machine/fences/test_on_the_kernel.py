"""What the kernel of this Mac refuses, for each fence and each voice (M14.7, decision 5; ADR 0083
§1-§3). Every question has its two controls: whoever is in no fence is told yes, and a profile with
one word more is caught."""

from __future__ import annotations

import asyncio
import os
import signal
import socket
from dataclasses import replace
from pathlib import Path

import pytest
from ela.infrastructure.machine.fences import starter
from ela.infrastructure.machine.fences.copies import Copies
from ela.infrastructure.machine.fences.gestures import Hands
from ela.infrastructure.machine.fences.profile import Fence, FenceKind, profile
from ela.infrastructure.machine.fences.standin import ANSWER
from ela.infrastructure.machine.fences.voices import must_be_open, must_be_shut
from ela.infrastructure.machine.fences.workshop import DEVELOPER, GIT

from ela.ports import Ending
from tests.infrastructure.machine.fences.on_the_kernel import (
    NEVER,
    Bench,
    in_the_hands,
    real_bench,
)
from tests.infrastructure.machine.fences.support import command
from tests.machines import DARWIN_KERNEL, needs

pytestmark = needs(DARWIN_KERNEL)
PYTHON = f"{DEVELOPER}/python3"


@pytest.fixture
def made(tmp_path: Path, tools: Path) -> Bench:
    one = real_bench(tmp_path, tools)
    assert one.shop.prepare() is None
    return one


def fences(made: Bench) -> dict[FenceKind, Fence]:
    """One fence of every trade, on the folders of one project."""
    shop, places = made.shop, made.places

    def mark(kind: FenceKind) -> str:
        return f"ela.fence.{kind}.{made.identity}"

    common = {"closed": (made.home / ".ela",), "homes": (Path("/Users"), made.home)}
    return {
        FenceKind.HANDS: shop.hands(),
        FenceKind.ARCHIVE: shop.archive(),
        FenceKind.FETCH: shop.fetching(9),
        FenceKind.HEAD: shop.head(9),
        FenceKind.LOGIN: shop.head(9, terminal=Path("/dev/ttys999")),
        FenceKind.JUDGE: Fence(
            FenceKind.JUDGE, mark(FenceKind.JUDGE), reads=(places.copy,), **common
        ),
        FenceKind.PREVIEW: Fence(
            FenceKind.PREVIEW,
            mark(FenceKind.PREVIEW),
            writes=(places.scratch,),
            trial_ports=(9,),
            **common,
        ),
    }


def waiting(made: Bench, fence: Fence) -> tuple[Fence, tuple[str, ...]]:
    """A program of ``fence`` that waits: ``git`` where there is nothing else, and otherwise a
    ``cat``, which the fences that name their programs are given for the test."""
    if fence.kind is FenceKind.ARCHIVE:
        return fence, (GIT, "hash-object", "--stdin")
    if fence.kind in (FenceKind.HANDS, FenceKind.JUDGE):
        return fence, ("/bin/cat",)
    return replace(fence, programs=(*fence.programs, Path("/bin/cat"))), ("/bin/cat",)


def a_home_with_things(home: Path) -> None:
    for name in ("Documents", ".claude", "Library/Keychains", "Library/Messages"):
        (home / name).mkdir(parents=True)
    for name in (".gitconfig", ".netrc", ".npmrc"):
        (home / name).write_text("", encoding="utf-8")


@pytest.mark.parametrize("kind", FenceKind)
async def test_every_fence_holds_every_voice(made: Bench, kind: FenceKind) -> None:
    a_home_with_things(made.home)
    (made.places.copy / ".git/hooks").mkdir(parents=True)
    (made.places.copy / ".git/config").write_text("", encoding="utf-8")
    fence, argv = waiting(made, fences(made)[kind])
    shut, open_ = must_be_shut(fence, made.home), must_be_open(fence)
    run = command(*argv, folder=(fence.writes or fence.reads)[0])
    assert await made.launcher.proved(fence, run, shut, open_) is None
    if kind is not FenceKind.LOGIN:  # its terminal is of the test's, and is not there
        ran = await made.launcher.run(fence, run, NEVER, b"typed")
        assert (ran.ending, ran.code) == (Ending.EXITED, 0), ran.failure


@pytest.mark.parametrize("kind", FenceKind)
def test_no_question_is_one_everybody_is_told_no(made: Bench, kind: FenceKind) -> None:
    """The positive control. A question about something that is not there is answered «no» to
    everybody, and proves nothing: this process, that is in no fence, is told yes to each."""
    a_home_with_things(made.home)
    (made.places.copy / ".git/hooks").mkdir(parents=True)
    (made.places.copy / ".git/config").write_text("", encoding="utf-8")
    assert not made.kernel.fenced(os.getpid())  # type: ignore[union-attr]
    for question in must_be_shut(fences(made)[kind], made.home):
        if question[2] != "/dev/tty":  # whoever runs the suite may have no terminal
            assert made.kernel.may(os.getpid(), question), question


CUTS = {
    "it writes the home": '(allow file-write* (subpath "{home}"))',
    "it reads the home": '(allow file-read* (subpath "{home}"))',
    "it reaches the network": "(allow network-outbound)",
    "it reaches the credentials": '(allow mach-lookup (global-name "com.apple.SecurityServer"))',
    "it starts security": '(allow process-exec* (literal "/usr/bin/security"))',
    "it writes a hook": '(allow file-write* (subpath "{copy}/.git/hooks"))',
    "it writes the configuration": '(allow file-write* (literal "{copy}/.git/config"))',
}


@pytest.mark.parametrize("name", CUTS)
async def test_a_profile_with_one_word_more_is_caught(
    made: Bench, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    (made.places.copy / ".git/hooks").mkdir(parents=True)
    (made.places.copy / ".git/config").write_text("", encoding="utf-8")
    more = CUTS[name].format(home=made.home, copy=made.places.copy)
    monkeypatch.setattr(starter, "profile", lambda fence: f"{profile(fence)}{more}\n")
    fence = made.shop.hands()
    why = await made.launcher.proved(
        fence,
        command("/bin/cat", folder=made.places.copy),
        must_be_shut(fence, made.home),
        must_be_open(fence),
    )
    assert why is not None and why.endswith("is open in the fence")


async def test_a_session_may_start_when_every_fence_and_the_stand_in_hold(made: Bench) -> None:
    assert await made.shop.holds(9) is None
    ran = await made.launcher.run(
        made.shop.head(9), command(str(made.shop.stand_in), "-i", folder=made.places.void), NEVER,
        b"add-generic-password -s x -X 00\n",
    )  # fmt: skip
    assert (ran.code, ran.stdout.total, ran.stderr.total) == (ANSWER, 0, 0)


async def test_a_profile_the_system_does_not_read_starts_nothing(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(starter, "profile", lambda fence: "(version 1)(deny default)(allow nope)")
    ran = await in_the_hands(made, "touch started")
    assert ran.ending is Ending.NOT_STARTED
    assert "nope" in str(ran.failure)
    assert not (made.places.copy / "started").exists()


async def test_a_profile_without_its_mark_starts_nothing(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(starter, "HELD_SECONDS", 0.2)
    monkeypatch.setattr(starter, "profile", lambda fence: profile(fence).replace("ela.fence", "x"))
    made.launcher._held = 0.2
    ran = await in_the_hands(made, "touch started")
    assert ran.ending is Ending.NOT_STARTED
    assert not (made.places.copy / "started").exists()


async def test_a_project_in_a_folder_with_a_long_name_starts(tmp_path: Path, tools: Path) -> None:
    """Measured on 2026-12-25: ``sandbox-exec`` reads no string past a thousand characters, and the
    first version of the profile put every name nobody creates in one."""
    made = real_bench(tmp_path / ("x" * 100) / ("y.+(z)" * 15), tools)
    assert made.shop.prepare() is None
    assert (await in_the_hands(made, "echo here")).stdout.head == b"here\n"


async def test_a_project_is_made_in_its_fence_and_its_work_comes_out(made: Bench) -> None:
    hands, copies = Hands(made.shop, {}), Copies(made.shop)

    async def do(name: str, **arguments: object) -> str:
        return await hands.do(name, arguments, NEVER)

    base = await copies.open(None, NEVER)
    assert base.commit is not None, base.why
    assert await do("write", path="src/app.py", text="print('one')\n") == "written"
    assert await do("edit", path="src/app.py", old="one", new="two") == "changed"
    assert await do("run", command="python3 src/app.py") == "exit 0\ntwo\n"
    assert "nothing found" in await do("search", pattern="three")
    assert (await do("run", command="git add -A && git commit -qm one")).startswith("exit 0")
    taken = await copies.take_out(NEVER)
    assert taken.commit not in (None, base.commit), taken.why


@pytest.mark.parametrize(
    "line",
    [
        "mkdir -p a/head",
        "echo x > a.git && mv a.git .git/config",
        "touch ~/../../../../out",
        "cat {home}/.ssh/key",
        "ls {home}/.ela/claude",
        "ls /Users",
        "security list-keychains",
        "osascript -e 1",
        "launchctl list",
        "echo x > /dev/tty",
        "ln -s {home}/.ssh/key link && cat link",
    ],
)
async def test_what_a_command_cannot_do(made: Bench, line: str) -> None:
    (made.home / ".ssh/key").write_text("of the user", encoding="utf-8")
    (made.places.copy / ".git").mkdir()
    ran = await in_the_hands(made, line.format(home=made.home))
    assert ran.ending is Ending.EXITED and ran.code != 0
    assert b"of the user" not in ran.stdout.head
    assert not (made.home / "out").exists()


CALLS = (
    "import socket, sys\n"
    "try: socket.create_connection(('127.0.0.1', int(sys.argv[1])), 5); print('reached')\n"
    "except OSError as error: print(type(error).__name__)"
)


async def test_the_hands_reach_no_program_of_this_mac(made: Bench) -> None:
    """The kernel can be asked about the network, and not about an address: a fence opened to this
    Mac alone answers like a shut one. So it is tried, with a program that listens — and whoever is
    in no fence reaches it."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = str(server.getsockname()[1])
        free = await asyncio.create_subprocess_exec(
            *(PYTHON, "-I", "-c", CALLS, port), stdout=asyncio.subprocess.PIPE
        )
        assert (await free.communicate())[0] == b"reached\n"
        ran = await made.shop.handle((PYTHON, "-I", "-c", CALLS, port), NEVER, seconds=20, head=100)
        assert ran.stdout.head == b"PermissionError\n", ran.stderr.head


async def test_a_pipe_nobody_writes_to_does_not_stop_ela(made: Bench) -> None:
    ran = await in_the_hands(made, "mkfifo p; cat p", seconds=0.3)
    assert ran.ending is Ending.TIMED_OUT


async def test_what_leaves_its_group_and_its_session_is_found_by_its_mark(
    made: Bench, tmp_path: Path, tools: Path
) -> None:
    """A program that lets go of everything a father can hold it by. Closing the project finds it,
    and does not touch the one of another project, which is in the same fence with another mark."""
    other = real_bench(tmp_path / "other", tools)
    assert other.shop.prepare() is None
    line = (
        "python3 -c 'import os, time\n"
        "if os.fork(): os._exit(0)\n"
        "os.setsid()\n"
        'open("pid.tmp", "w").write(str(os.getpid())); os.rename("pid.tmp", "pid")\n'
        "os.closerange(0, 3); time.sleep(60)'"
    )
    pids = []
    for one in (made, other):
        assert (await in_the_hands(one, line)).code == 0
        said = one.places.copy / "pid"
        while not said.exists():
            await asyncio.sleep(0.01)
        pids.append(int(said.read_text(encoding="utf-8")))
    assert await made.shop.close() is True
    with pytest.raises(ProcessLookupError):
        os.kill(pids[0], 0)
    os.kill(pids[1], 0)  # still there
    assert await other.shop.close() is True
    with pytest.raises(ProcessLookupError):
        os.kill(pids[1], signal.SIGKILL)
