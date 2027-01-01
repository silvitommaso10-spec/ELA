"""What the kernel of this Mac refuses, for each fence and each voice (M14.7, decision 5; ADR 0083
§1-§3). Every question has its two controls: whoever is in no fence is told yes, and a profile with
one word more is caught."""

from __future__ import annotations

import asyncio
import os
import signal
import socket
import subprocess
import sys
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences import kernel, starter
from ela.infrastructure.machine.fences.copies import Copies, emptied
from ela.infrastructure.machine.fences.gestures import Hands, _told
from ela.infrastructure.machine.fences.measure import Mac, this_mac
from ela.infrastructure.machine.fences.profile import Fence, FenceKind, profile
from ela.infrastructure.machine.fences.standin import ANSWER
from ela.infrastructure.machine.fences.voices import must_be_open, must_be_shut
from ela.infrastructure.machine.fences.way_out import WayOut
from ela.infrastructure.machine.fences.workshop import DEVELOPER, GIT
from ela.ports import Ending, Ran
from tests.awaited import lasts
from tests.infrastructure.machine.fences.on_the_kernel import (
    NEVER,
    Bench,
    in_the_hands,
    real_bench,
)
from tests.infrastructure.machine.fences.support import command, until
from tests.machines import DARWIN_KERNEL, needs

pytestmark = needs(DARWIN_KERNEL)
PYTHON = f"{DEVELOPER}/python3"


def loaded_pids() -> list[int]:
    this = kernel.loaded()
    assert this is not None
    return this.pids()


@pytest.fixture
def made(tmp_path: Path, tools: Path) -> Bench:
    one = real_bench(tmp_path, tools)
    assert one.shop.prepare() is None
    return one


def fences(made: Bench) -> dict[FenceKind, Fence]:
    """One fence of every trade, on the folders of one project."""
    shop = made.shop
    return {
        FenceKind.HANDS: shop.hands(),
        FenceKind.SERVER: shop.server(9),
        FenceKind.ARCHIVE: shop.archive(),
        FenceKind.FETCH: shop.fetching(9),
        FenceKind.HEAD: shop.head(9),
        FenceKind.LOGIN: shop.head(9, terminal=Path("/dev/ttys999")),
        FenceKind.JUDGE: shop.judge(),
        FenceKind.PREVIEW: shop.preview(Path("/bin/cat"), 9),
    }


def waiting(made: Bench, fence: Fence) -> tuple[Fence, tuple[str, ...]]:
    """A program of ``fence`` that waits: ``git`` where there is nothing else, and otherwise a
    ``cat``, which the fences that name their programs are given for the test."""
    if fence.kind is FenceKind.ARCHIVE:
        return fence, (GIT, "hash-object", "--stdin")
    if fence.kind in (FenceKind.HANDS, FenceKind.SERVER, FenceKind.JUDGE):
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
        "touch ~/../../../../../out",
        "cat {home}/.ssh/key",
        "cat /System/Volumes/Data{home}/.ssh/key",
        "ls /System/Volumes/Data/Users",
        "ln {home}/.ssh/key hard && cat hard",
        # This Mac kills the copy before it starts; the runner of the CI does not (2026-12-25), and
        # there it said «Finder» with every connection refused. So it is asked what Finder alone
        # knows; what holds is the service, in ``test_the_hands_tell_no_application_what_to_do``.
        "cp /usr/bin/osascript mine"
        " && ./mine -e 'tell application \"Finder\" to get name of startup disk'",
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
    assert not list(made.home.rglob("out"))


OTHERS = """
import ctypes, sys
system, pid = ctypes.CDLL("/usr/lib/libSystem.B.dylib"), int(sys.argv[1])
size, held = ctypes.c_size_t(100_000), ctypes.create_string_buffer(100_000)
asked = (ctypes.c_int * 3)(1, 49, pid)  # KERN_PROCARGS2: the arguments and the environment
system.sysctl(asked, 3, held, ctypes.byref(size), None, 0)
print("environment", b"a-secret-of-another-program" in held.raw)
print("program", system.proc_pidpath(pid, held, 4096) > 0)
print("facts", system.proc_pidinfo(pid, 3, ctypes.c_uint64(0), held, 136) > 0)
print("processes", system.proc_listpids(1, 0, None, 0) > 0)
"""


async def test_the_hands_see_no_program_of_anybody(made: Bench) -> None:
    """Who else runs on this Mac, with which words and in which world: the environment of a program
    is where its keys are. «Deny default» alone leaves most of it open."""
    other = await asyncio.create_subprocess_exec(
        *(sys.executable, "-c", "import time; time.sleep(60)"),
        env={"A": "a-secret-of-another-program"},
    )
    argv = (PYTHON, "-I", "-c", OTHERS, str(other.pid))
    try:
        free = await asyncio.create_subprocess_exec(*argv, stdout=asyncio.subprocess.PIPE)
        said = (await free.communicate())[0].decode()
        ran = await made.shop.handle(argv, NEVER, seconds=20, head=1_000)
    finally:
        other.kill()
        await other.wait()
    asked = ("environment", "program", "facts", "processes")
    assert said.splitlines() == [f"{one} True" for one in asked]
    assert ran.stdout.head.decode().splitlines() == [f"{one} False" for one in asked]


SERVICES = """
import ctypes, sys
system = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
here = ctypes.c_uint32.in_dll(system, "bootstrap_port")
for name in sys.argv[1:]:
    found = ctypes.c_uint32()
    print(name, system.bootstrap_look_up(here, name.encode(), ctypes.byref(found)))
"""
NOT_PRIVILEGED = 1100  # BOOTSTRAP_NOT_PRIVILEGED, <servers/bootstrap.h>


async def test_the_hands_tell_no_application_what_to_do(made: Bench) -> None:
    """Whoever drives another application goes through one service. It is only looked for, and
    nothing is sent to anybody: in no fence it is found; in the hands it is refused, while a service
    they do have is found by the same program."""
    events, theirs = "com.apple.coreservices.appleevents", "com.apple.logd"
    argv = (PYTHON, "-I", "-c", SERVICES, events, theirs)
    free = await asyncio.create_subprocess_exec(*argv, stdout=asyncio.subprocess.PIPE)
    assert (await free.communicate())[0].decode().splitlines() == [f"{events} 0", f"{theirs} 0"]
    ran = await made.shop.handle(argv, NEVER, seconds=20, head=1_000)
    assert ran.stdout.head.decode().splitlines() == [f"{events} {NOT_PRIVILEGED}", f"{theirs} 0"]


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


def reaching(made: Bench, port: int) -> dict[FenceKind, Fence]:
    """The fences that have a way out, with ``port`` for it and a program that only knocks."""
    knocks = made.shop.head(port), made.shop.fetching(port)
    tries = made.shop.preview(Path("/bin/cat"), port), made.shop.hands(port), made.shop.server(port)
    login = made.shop.head(port, terminal=Path("/dev/ttys999"))
    return {
        one.kind: replace(one, programs=(*one.programs, Path("/usr/bin/nc")))
        for one in (*knocks, *tries, login)
    }


@pytest.mark.parametrize(
    "kind", [one for one in FenceKind if one not in (FenceKind.JUDGE, FenceKind.ARCHIVE)]
)
async def test_a_fence_with_a_way_out_reaches_its_own_port_and_no_other(
    made: Bench, kind: FenceKind
) -> None:
    """``sandbox_check`` has no argument for an address: here somebody knocks."""
    with (
        socket.create_server(("127.0.0.1", 0)) as its_own,
        socket.create_server(("127.0.0.1", 0)) as other,
    ):
        ports = [one.getsockname()[1] for one in (its_own, other)]
        fence = reaching(made, ports[0])[kind]
        knocked = []
        for port in ports:
            knock = ("/usr/bin/nc", "-z", "-w", "5", "127.0.0.1", str(port))
            free = await asyncio.create_subprocess_exec(*knock, stderr=asyncio.subprocess.DEVNULL)
            assert await free.wait() == 0  # the control
            run = command(*knock, folder=fence.writes[0])
            knocked.append((await made.launcher.run(fence, run, NEVER)).code)
    assert knocked == [0, 1]


WAYS = """
import os, socket, sys
def way(name, family, kind, where):
    with socket.socket(family, kind) as one:
        one.settimeout(5)
        try:
            one.connect(where)
            print(name, "reached")
        except OSError as error:
            print(name, type(error).__name__)
six, udp, path, link = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
os.path.lexists(link) or os.symlink(path, link)
way("six", socket.AF_INET6, socket.SOCK_STREAM, ("::1", six))
way("udp", socket.AF_INET, socket.SOCK_DGRAM, ("127.0.0.1", udp))
way("names", socket.AF_INET, socket.SOCK_DGRAM, ("127.0.0.1", 53))
way("file", socket.AF_UNIX, socket.SOCK_STREAM, path)
way("link", socket.AF_UNIX, socket.SOCK_STREAM, link)
"""


async def test_nor_by_any_of_the_other_ways(made: Bench) -> None:
    """The other address of this Mac, a packet with no connection, the port of the names, a socket
    that is a file, and the same one through a link of the hands."""
    ways = ("six", "udp", "names", "file", "link")
    with (
        tempfile.TemporaryDirectory(dir="/tmp") as folder,  # noqa: S108 - a socket has a short name
        socket.create_server(("::1", 0), family=socket.AF_INET6) as six,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp,
        socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as file,
    ):
        udp.bind(("127.0.0.1", 0))
        path = f"{Path(folder).resolve()}/s"
        file.bind(path)
        file.listen()
        ports = (str(six.getsockname()[1]), str(udp.getsockname()[1]))
        argv = (PYTHON, "-I", "-c", WAYS, *ports, path)
        free = await asyncio.create_subprocess_exec(
            *(*argv, f"{folder}/link"), stdout=asyncio.subprocess.PIPE
        )
        assert (await free.communicate())[0].decode().splitlines() == [
            f"{one} reached" for one in ways
        ]
        ran = await made.shop.handle((*argv, "link"), NEVER, seconds=20, head=1_000)
    said = dict(line.split() for line in ran.stdout.head.decode().splitlines())
    assert said == dict.fromkeys(ways, "PermissionError"), ran.stderr.head


async def test_a_program_that_is_born_again_and_again_is_ended(made: Bench) -> None:
    """Two chains: every one starts the next and ends. Whoever looks, then counts, then kills,
    always kills one that is gone; and the chain that rests a little is not easier, if who looks
    rests too. They live two minutes, and an ELA that cannot catch them gives up long before."""
    lines = [
        "python3 -c 'import os, time\n"
        "if os.fork(): os._exit(0)\n"
        "os.setsid(); os.closerange(0, 3)\n"
        "end = time.time() + 120\n"
        "while time.time() < end:\n"
        f"    time.sleep({lasts(rest, 'the rest between one birth and the next')})\n"
        "    if os.fork(): os._exit(0)'"
        for rest in (0, 0.002)
    ]
    assert (await in_the_hands(made, " && ".join(lines))).code == 0
    assert await made.shop.close() is True


async def test_a_command_that_takes_too_much_is_ended_whole_and_the_next_one_runs(
    tmp_path: Path, tools: Path
) -> None:
    """Decision 99, asked of the kernel: programs that left the group and the session of the
    command are counted by their mark, with the memory they hold, and none is left. The Mac of the
    test is a small one: this one is not filled."""
    here = this_mac()
    small = Mac(memory=here.memory, processes=len(loaded_pids()) + 60, free=here.free)
    made = real_bench(tmp_path, tools, mac=small)
    assert made.shop.prepare() is None
    leaves = "import os, sys, time; os.setsid(); time.sleep(30)"
    many = f"setopt no_bg_nice; for i in {{1..45}}; do {PYTHON} -I -c '{leaves}' & done; wait"
    ran = await made.shop.handle(("/bin/zsh", "-f", "-c", many), NEVER, seconds=20, head=1_000)
    assert ran.ending is Ending.STOPPED, _told(ran)
    assert "programs at once, and may be" in str(ran.failure)
    assert not made.shop.lives()

    holds = f"import os; b = bytearray([120]) * {300 * 2**20}; os.setsid(); input()"
    made.shop._mac = Mac(400 * 2**20, 100_000, here.free)
    hog = f"setopt no_bg_nice; mkfifo in; {PYTHON} -I -c '{holds}' <> in & wait"
    ran = await made.shop.handle(("/bin/zsh", "-f", "-c", hog), NEVER, seconds=20, head=1_000)
    assert "GB of memory, and may hold 0.2 GB" in str(ran.failure), _told(ran)
    assert not made.shop.lives()
    assert (await in_the_hands(made, "echo here")).stdout.head == b"here\n"


async def test_a_program_a_command_leaves_behind_ends_with_it(made: Bench) -> None:
    left = f"{PYTHON} -I -c 'import os, time; os.setsid(); print(1, flush=True); time.sleep(30)'"
    ran = await in_the_hands(made, f"({left} > said 2>&1 &); while [ ! -s said ]; do :; done")
    assert ran.code == 0, _told(ran)
    assert not made.shop.lives()


async def test_a_command_cannot_shut_its_project_out(made: Bench) -> None:
    """The home of the hands is a folder ELA looks for before every leg: one command that changed
    it with a link would be the last thing the project ever ran."""
    ran = await in_the_hands(made, 'touch "$HOME/x"; rm -rf "$HOME"; ln -s "$TMPDIR" "$HOME"; :')
    assert ran.code == 0
    assert made.shop.prepare() is None
    assert not (made.places.scratch / "home" / "x").exists()  # and what is in it is theirs


async def test_a_pipe_nobody_writes_to_does_not_stop_ela(made: Bench) -> None:
    ran = await in_the_hands(made, "mkfifo p; cat p", seconds=0.3)
    assert ran.ending is Ending.TIMED_OUT


async def test_what_leaves_its_group_and_its_session_is_found_by_its_mark(
    made: Bench, tmp_path: Path, tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A program that lets go of everything a father can hold it by. Closing the project finds it,
    and does not touch the one of another project, which is in the same fence with another mark.
    They are started past :meth:`Workshop.handle`, which would end them with their command."""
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
        starts = command("/bin/sh", "-c", line, folder=one.places.copy)
        world = tuple(one.shop.environment(FenceKind.HANDS).items())
        starts = replace(starts, environment=world)
        assert (await one.launcher.run(one.shop.hands(), starts, NEVER)).code == 0
        said = one.places.copy / "pid"
        await until(said.exists, "the program that let go of everything")
        pids.append(int(said.read_text(encoding="utf-8")))
    assert made.shop.lives() and other.shop.lives()
    assert await made.shop.close() is True
    assert not made.shop.lives() and other.shop.lives()
    with pytest.raises(ProcessLookupError):
        os.kill(pids[0], 0)
    os.kill(pids[1], 0)  # still there
    monkeypatch.setattr(kernel, "QUIET_ROUNDS", 3)  # the silence has been looked at once
    assert await other.shop.close() is True
    with pytest.raises(ProcessLookupError):
        os.kill(pids[1], signal.SIGKILL)


async def test_a_command_puts_no_list_of_who_may_on_what_ela_throws_away(
    made: Bench, request: pytest.FixtureRequest
) -> None:
    """A list that denies everybody the deletion stops ELA too, and the check after this one would
    find its bench still full. Nobody who builds a project needs one: the copies go on."""
    away = ("/bin/chmod", "-RN", str(made.places.copy))  # were it red, pytest could not clean
    request.addfinalizer(lambda: subprocess.run(away, check=True))
    ran = await in_the_hands(
        made,
        "mkdir in && touch in/x && /bin/cp -Rp in out && /bin/chmod 700 out && echo copied;"
        "/bin/chmod +a 'everyone deny delete,delete_child' in; echo $?",
    )
    assert ran.stdout.head == b"copied\n1\n" and b"ACL" in ran.stderr.head
    emptied(made.places.copy)
    assert list(made.places.copy.iterdir()) == []


async def test_a_folder_the_hands_write_in_is_not_theirs_to_take_away(made: Bench) -> None:
    """Whatever is in it is theirs. The folder itself is the name ELA opens the next fence on: one
    moved away, with a link in its place, would open that fence somewhere else."""
    copy, scratch = made.places.copy, made.places.scratch
    ran = await in_the_hands(
        made,
        f"touch {scratch}/theirs && rm {scratch}/theirs && echo free;"
        f"mv {scratch} {copy}/moved; rmdir {scratch}; mv {copy} {scratch}/moved; echo tried",
    )
    assert ran.stdout.head == b"free\ntried\n"
    assert copy.is_dir() and scratch.is_dir() and not copy.is_symlink()
    assert not (copy / "moved").exists() and not (scratch / "moved").exists()


@pytest.mark.parametrize("link", ["fetched", "fetched/pip", "fetched/pip/right.whl"])
async def test_what_was_downloaded_never_lands_where_a_link_of_the_hands_leads(
    made: Bench, monkeypatch: pytest.MonkeyPatch, link: str
) -> None:
    """The hands leave a link where the packages will be handed over: to a folder of the user's, or
    to a file of theirs. ELA hands them over in the hands' own fence, so the link leads nowhere the
    hands could not go by themselves; and with no link they arrive."""
    outside = made.home / "outside"
    (outside / "pip").mkdir(parents=True)
    kept = outside / "pip" / "right.whl"
    kept.write_text("the user's", encoding="utf-8")
    target = {"fetched": outside, "fetched/pip": outside / "pip"}.get(link, kept)

    async def downloaded(*_: object) -> Ran:
        (made.places.fetched / "pip").mkdir(exist_ok=True)
        (made.places.fetched / "pip" / "right.whl").write_text("a package", encoding="utf-8")
        return Ran(Ending.EXITED, code=0)

    @asynccontextmanager
    async def no_way_out(_hosts: object) -> AsyncIterator[WayOut]:
        yield WayOut(9)

    monkeypatch.setattr(made.shop, "download", downloaded)
    hands = Hands(made.shop, {"pip": ()}, leave=no_way_out)
    fetch = {"manager": "pip", "names": ["right"]}
    here = made.places.scratch / link
    planted = await in_the_hands(made, f"mkdir -p {here.parent} && ln -s {target} {here}")
    assert planted.code == 0, planted.stderr.head

    said = await hands.do("fetch", fetch, NEVER)

    assert kept.read_text(encoding="utf-8") == "the user's"
    assert sorted(one.name for one in outside.rglob("*")) == ["pip", "right.whl"]
    assert said.startswith("not fetched: "), said
    assert (await in_the_hands(made, f"rm -rf {made.places.scratch}/fetched")).code == 0
    assert (await hands.do("fetch", fetch, NEVER)).startswith("fetched")
    arrived = await in_the_hands(made, 'cat "$TMPDIR/fetched/pip/right.whl"')
    assert arrived.stdout.head == b"a package"
