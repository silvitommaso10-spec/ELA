"""What the tests of the fences build: a false home with ELA's places in it, a kernel that answers
from a table, and a ``sandbox-exec`` that opens no fence — so that what ELA decides is tested on
every system, and what the kernel decides only where there is one."""

from __future__ import annotations

import asyncio
import json
import shlex
import shutil
import stat
import subprocess
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from ela.executive.ground import DISK_LEAST
from ela.infrastructure.machine.fences import copies, workshop
from ela.infrastructure.machine.fences.fetcher import Toolchain
from ela.infrastructure.machine.fences.kernel import Question, Seatbelt
from ela.infrastructure.machine.fences.measure import Mac
from ela.infrastructure.machine.fences.profile import Fence
from ela.infrastructure.machine.fences.starter import FencedLauncher
from ela.infrastructure.machine.fences.workshop import DEVELOPER, NEVER, Places, Workshop
from ela.infrastructure.machine.launcher import Watching
from ela.ports import Command, Ran

__all__ = [
    "NEVER",
    "WAITED_SECONDS",
    "GIGA",
    "WIDE",
    "Bench",
    "ScriptedKernel",
    "a_git_that",
    "bench",
    "beside",
    "command",
    "committed",
    "git",
    "no_fence",
    "script",
    "until",
    "with_a_git",
]


GIGA = 1_000_000_000
WIDE = Mac(memory=64 * GIGA, processes=100_000, free=lambda _: 1_000 * GIGA)
"""A Mac no command of a test takes too much of: how much there is here is of who runs the suite.
Every bench has its own copy, because what its commands hold is counted on it."""


class ScriptedKernel:
    """The kernel as a table: it knows every mark but those of ``lost``, refuses what a fence must
    refuse, and grants what it must grant, but for the ``wrong`` questions, which it turns over."""

    def __init__(self) -> None:
        self.lost = False
        self.after = 0
        self.wrong: set[str] = set()
        self.closes = True
        self.alive: set[str] = set()
        self.closed: list[tuple[str, ...]] = []
        self.asked: list[Question] = []
        self.shut: Callable[[Question], bool] = _shut
        self.crowd: Callable[[], Mapping[int, int]] = dict
        """The processes there are, each with the memory it holds."""
        self._marks: dict[int, str] = {}

    def holds(self, pid: int, mark: str) -> bool:
        self._marks[pid] = mark
        if self.after > 0:
            self.after -= 1
            return False
        return not self.lost

    def may(self, pid: int, question: Question) -> bool:
        self.asked.append(question)
        shut = self.shut(question) or self._the_login_of_others(pid, question)
        return (not shut) is not (question[2] in self.wrong)

    def _the_login_of_others(self, pid: int, question: Question) -> bool:
        """The folder of the login, asked about in a fence that is not of Claude Code."""
        mark = self._marks.get(pid, "")
        of_claude = mark.startswith(("ela.fence.head.", "ela.fence.login."))
        return question[2].endswith("/.ela/claude") and not of_claude

    def pids(self) -> list[int]:
        return list(self.crowd())

    def footprint(self, pid: int) -> int:
        return self.crowd().get(pid, 0)

    def lives(self, *marks: str) -> bool:
        return not self.alive.isdisjoint(marks)

    async def close(self, *marks: str, within: float = 0) -> bool:
        self.closed.append(marks)
        return self.closes


_OPEN = (
    "copy",
    "scratch",
    "scratch/home",
    "archive",
    "fetched",
    "fetching",
    "bin/node",
    "void",
    "configuration",
    "head",
    "claude",
    "security",
    "true",
    "source",
)


def _shut(question: Question) -> bool:
    """What a right fence refuses, as far as the names of :func:`bench` go: everything but its own
    folders, its own programs and the stand-in."""
    what = question[2]
    return what == "/usr/bin/security" or not what.endswith(_OPEN)


WAITED_SECONDS = 30.0
"""How long a test waits for what a program it started must do. Not a measure of anything: past it
the test says what never came, instead of keeping the suite until the runner is cut."""


async def until(come: Callable[[], object], what: str) -> None:
    """Return once ``come`` is true; :class:`AssertionError` with ``what``, if it never is."""
    clock = asyncio.get_running_loop().time
    deadline = clock() + WAITED_SECONDS
    while not come():
        assert clock() < deadline, f"it never came: {what}"
        await asyncio.sleep(0.01)


def script(path: Path, text: str) -> Path:
    """An executable of the test's, at ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{text}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def a_git_that(path: Path, *, asked: str, does: str, git: str) -> Path:
    """``git``, but for what it is asked that matches ``asked``, a pattern of the shell: then it
    ``does`` that. The path of ``git`` is found on the machine, and is written as one word of the
    shell whatever it holds (M14.7b)."""
    return script(path, f'case "$*" in {asked}) {does};; esac\nexec {shlex.quote(git)} "$@"')


def no_fence(folder: Path) -> str:
    """A ``sandbox-exec`` that takes ``-p <profile>`` and starts the rest in no fence."""
    return str(script(folder / "sandbox-exec", 'shift 2\nexec "$@"'))


def command(*argv: str, folder: Path, **changed: object) -> Command:
    """A command with an empty environment and small caps."""
    return Command(
        argv=argv,
        environment=(("PATH", "/usr/bin:/bin"),),
        folder=str(folder),
        timeout=float(str(changed.get("timeout", 20.0))),
        grace=0.2,
        head=int(str(changed.get("head", 4_000))),
        tail=int(str(changed.get("tail", 0))),
    )


@dataclass
class Bench:
    """One project in a false home, and what looks after it."""

    home: Path
    shop: Workshop
    launcher: FencedLauncher
    kernel: ScriptedKernel | Seatbelt
    identity: str
    ran: list[Ran] = field(default_factory=list)

    @property
    def places(self) -> Places:
        return self.shop.places

    def login(self, text: str | None = None, *, expires: int = 4_102_444_800_000) -> Path:
        """A login that is false from end to end, where Claude Code keeps the real one."""
        path = self.places.configuration / ".credentials.json"
        kept = {
            "claudeAiOauth": {
                "accessToken": "FALSE-access-of-a-test",
                "refreshToken": "FALSE-renewal-of-a-test",
                "expiresAt": expires,
                "scopes": ["user:inference", "user:profile"],
                "subscriptionType": "max",
            }
        }
        path.write_text(json.dumps(kept) if text is None else text, encoding="utf-8")
        path.chmod(0o600)
        return path


def a_git(folder: Path) -> str:
    """A git that waits for its input, as ELA's does while its fence is asked about. The one of the
    product is of Apple's developer tools, and is not on every machine that runs this suite."""
    return str(script(folder / "git", "exec /bin/cat"))


class OfNoMac(FencedLauncher):
    """The launcher where the kernel is a table. **It is red about a program of Apple's developer
    tools**: where they are not, that program ends at once, and what the test says then depends on
    who looks first. On 2026-12-25 four tests of the session were green on this Mac and red on
    ubuntu for this."""

    __slots__ = ()

    async def _start(
        self, fence: Fence, argv: Sequence[str], command: Command
    ) -> tuple[asyncio.SubprocessTransport, Watching]:
        of_the_mac = [one for one in argv if one.startswith(DEVELOPER)]
        assert not of_the_mac, f"the test would start a program of this Mac's: {of_the_mac}"
        return await super()._start(fence, argv, command)


def bench(
    root: Path,
    kernel: ScriptedKernel | Seatbelt,
    *,
    sandbox: str | None = None,
    claude: Path = Path("/usr/bin/true"),
    toolchain: Toolchain | None = None,
    tools: Path | None = None,
    certificates: Path | None = None,
    held: float = 5.0,
    homes: Sequence[Path] = (Path("/Users"), Path("/Volumes")),
    mac: Mac | None = None,
    browser: Path | None = None,
) -> Bench:
    """A project in ``root``: a home, ELA's folder in it, and the workshop of the project."""
    home = root.resolve() / "home"
    ela = home / ".ela"
    ela.mkdir(parents=True)
    (home / ".ssh").mkdir()
    (home / ".zshrc").write_text("", encoding="utf-8")
    identity = uuid.uuid4().hex
    chosen = {} if sandbox is None else {"sandbox": sandbox}
    kind = OfNoMac if isinstance(kernel, ScriptedKernel) else FencedLauncher
    launcher = kind(kernel, asyncio.Event(), held=held, **chosen)
    places = Places(ela / "projects" / identity, ela / "claude", tools or ela / "tools")
    shop = Workshop(
        places,
        identity=identity,
        kernel=kernel,  # type: ignore[arg-type]
        launcher=launcher,
        claude=claude,
        toolchain=toolchain or Toolchain(python=None, node=None, npm=None),
        home=home,
        closed=every_place(places),
        homes=(*homes, home),
        mac=mac or replace(WIDE, taken={}),
        disk_least=DISK_LEAST,
        held=held,
        browser=lambda: browser,
        certificates=certificates,
    )
    return Bench(home, shop, launcher, kernel, identity)


def every_place(places: Places) -> tuple[Path, ...]:
    """ELA's own places as the composition names them: her folder, and each one in it by its name —
    the one of the login too, which the fence of Claude Code opens."""
    configuration = places.configuration
    return (configuration.parent, places.project.parent, configuration, places.tools)


def with_a_git(root: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    """A project in no fence, with the git of this machine where ELA looks for hers."""
    here = shutil.which("git")
    assert here is not None
    monkeypatch.setattr(workshop, "GIT", here)
    monkeypatch.setattr(copies, "GIT", here)
    one = bench(root, ScriptedKernel(), sandbox=no_fence(root / "bin"))
    assert one.shop.prepare() is None
    return one


def git(folder: Path, *arguments: str, typed: str | None = None) -> str:
    """A git of the test's, as the session's hands or the user's: of its own folder alone."""
    environment = {
        **{"PATH": "/usr/bin:/bin", "HOME": str(folder), "GIT_CONFIG_NOSYSTEM": "1"},
        **{"GIT_AUTHOR_NAME": "ELA", "GIT_AUTHOR_EMAIL": "ela@localhost"},
        **{"GIT_COMMITTER_NAME": "ELA", "GIT_COMMITTER_EMAIL": "ela@localhost"},
    }
    ran = subprocess.run(
        ["git", *arguments],
        **{"cwd": folder, "env": environment, "input": typed},
        **{"capture_output": True, "text": True, "check": True},
    )
    return ran.stdout.strip()


def committed(folder: Path, name: str, text: str | bytes) -> str:
    """A commit of everything there is, with this file written first."""
    (folder / name).parent.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(text.encode() if isinstance(text, str) else text)
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", name)
    return git(folder, "rev-parse", "HEAD")


def beside(made: Bench) -> Bench:
    """Another project of the same ELA: a folder and marks of its own, and the login of all."""
    identity, places, shop = uuid.uuid4().hex, made.places, made.shop
    other = Workshop(
        Places(places.project.parent / identity, places.configuration, places.tools),
        identity=identity,
        kernel=made.kernel,  # type: ignore[arg-type]
        launcher=made.launcher,
        claude=shop.claude,
        toolchain=shop.toolchain,
        home=made.home,
        closed=every_place(places),
        homes=shop._homes,
        mac=shop._mac,
        disk_least=shop._disk_least,
        held=shop._held,
        certificates=shop._certificates,
    )
    return Bench(made.home, other, made.launcher, made.kernel, identity)


def every(text: str) -> Iterator[str]:
    """The lines of a profile."""
    yield from text.splitlines()
