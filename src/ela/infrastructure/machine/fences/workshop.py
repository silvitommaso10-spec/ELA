"""One project's folders and fences, and how a program is started in each (M14.7, ADR 0083 §1-§3).

Everything a session does passes from here: ELA never starts a program of a project outside a
fence, and never starts its own git on a copy a session has touched. The environment of each fence
is a closed world — :func:`head_environment` for Claude Code, ``fetcher.py`` for who downloads,
:meth:`Workshop.environment` for the others —: no key, no token, no variable of ELA's.

**The mark of a fence is the project's id.** It is not a secret — a process with no fence may look
any name up, and is told apart by that —, and so what a crash of ELA left alive is found again by
the project alone, with nothing to remember.
"""

from __future__ import annotations

import asyncio
import os
import stat
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from ela.infrastructure.machine.fences import fetcher, standin
from ela.infrastructure.machine.fences.kernel import Seatbelt
from ela.infrastructure.machine.fences.measure import Mac, Measure
from ela.infrastructure.machine.fences.profile import HOMES, MARK_PREFIX, Fence, FenceKind
from ela.infrastructure.machine.fences.starter import (
    HELD_SECONDS,
    LOOK_SECONDS,
    NOT_HELD,
    FencedLauncher,
    asked,
)
from ela.infrastructure.machine.fences.voices import must_be_open, must_be_shut
from ela.infrastructure.machine.fences.way_out import WayOut
from ela.infrastructure.machine.launcher import Halt
from ela.ports import Command, Ending, Ran

__all__ = ["DEVELOPER", "GIT", "Places", "Workshop", "head_environment"]

DEVELOPER: Final = "/Library/Developer/CommandLineTools/usr/bin"
GIT: Final = f"{DEVELOPER}/git"
"""The git of the command line tools, by its real path: ``/usr/bin/git`` is a door that looks for
it, and that the archive's fence does not open."""
_HANDS_PATH: Final = f"{DEVELOPER}:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
_LANG: Final = "C.UTF-8"
GRACE: Final = 1.0
PROOF_SECONDS: Final = 10.0


@dataclass(frozen=True, slots=True)
class Places:
    """The folders of one project, and the two every project shares."""

    project: Path
    """``<projects>/<id>``: everything of the project, and nothing of another."""
    configuration: Path
    """Where Claude Code keeps the login and the records of the sessions."""
    tools: Path
    """Where the stand-in of ``security`` is installed, once for every project."""
    bench: str | None = None
    """Where a check works instead of the project's own copy: a folder of this name, thrown away
    before each use, with a copy, a temporary folder and a home that no session ever saw."""

    @property
    def _of_the_hands(self) -> Path:
        return self.project if self.bench is None else self.project / self.bench

    @property
    def copy(self) -> Path:
        """The repository the hands work in."""
        return self._of_the_hands / "copy"

    @property
    def copied(self) -> Path:
        """The file that is there once the copy was made **to the end**: a folder with a ``.git``
        may be what a stop, a crash or a full disk left of one. No fence opens it."""
        return self.project / "copied"

    @property
    def scratch(self) -> Path:
        """The hands' temporary folder, with an empty home inside."""
        return self._of_the_hands / "scratch"

    @property
    def archive(self) -> Path:
        """ELA's own repository of the project, that no session sees."""
        return self.project / "archive"

    @property
    def fetched(self) -> Path:
        """What the packages are downloaded into."""
        return self.project / "fetched"

    @property
    def fetching(self) -> Path:
        """The temporary folder of who downloads."""
        return self.project / "fetching"

    @property
    def preview(self) -> Path:
        """The one folder of the browser that takes the pictures: emptied before each."""
        return self.project / "preview"

    @property
    def pictures(self) -> Path:
        """The pictures of the project, each named with its sha256. No fence opens it."""
        return self.project / "pictures"

    @property
    def void(self) -> Path:
        """The folder Claude Code runs in: empty, and it cannot write there."""
        return self.project / "void"

    @property
    def head(self) -> Path:
        """The temporary folder of Claude Code."""
        return self.project / "head"

    def every(self) -> tuple[Path, ...]:
        """All of them, each after the one it is in."""
        own = (self.copy, self.scratch, self.archive, self.fetched, self.fetching)
        return (
            *(self.configuration, self.tools, self.project, self._of_the_hands),
            *(*own, self.preview, self.pictures, self.void, self.head, self.scratch / "home"),
        )


def head_environment(places: Places, stand_in: Path, proxy: WayOut, term: str) -> dict[str, str]:
    """The closed world of Claude Code, in a session and in a login: the login is in its folder,
    the proxy is the only way out, and everything it would do by itself is off."""
    return {
        "PATH": f"{stand_in.parent}:/usr/bin:/bin",
        "HOME": str(places.void),
        "TMPDIR": str(places.head),
        "CLAUDE_CODE_TMPDIR": str(places.head),
        "LANG": _LANG,
        "TERM": term,
        "CLAUDE_CONFIG_DIR": str(places.configuration),
        "HTTPS_PROXY": proxy.url,
        "HTTP_PROXY": proxy.url,
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1",
        "CLAUDE_CODE_MAX_RETRIES": "3",
        "DISABLE_AUTOUPDATER": "1",
        "DISABLE_ERROR_REPORTING": "1",
        "DISABLE_TELEMETRY": "1",
        "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
    }


class Workshop:
    """The fences of one project."""

    def __init__(
        self,
        places: Places,
        *,
        identity: str,
        kernel: Seatbelt,
        launcher: FencedLauncher,
        claude: Path,
        toolchain: fetcher.Toolchain,
        home: Path,
        closed: Sequence[Path],
        mac: Mac,
        disk_least: int,
        homes: Sequence[Path] = HOMES,
        held: float = HELD_SECONDS,
        browser: Callable[[], Path | None] = lambda: None,
        certificates: Path | None = None,
    ) -> None:
        """``mac`` is what a command may take a part of, and ``disk_least`` what it never may of the
        disk; ``browser`` says where the empty browser is, if it is installed. ``certificates`` are
        those of a false provider, and only a test has one: no caller in ``src`` names it
        (architecture rule 78)."""
        self.places = places
        self.claude = claude
        self.toolchain = toolchain
        self._identity = identity
        self._kernel = kernel
        self._launcher = launcher
        self._home = home
        self._closed = tuple(closed)
        self._mac = mac
        self._disk_least = disk_least
        self._going: Counter[str] = Counter()
        self._ending: defaultdict[str, set[asyncio.Task[None]]] = defaultdict(set)
        self._one_download = asyncio.Lock()
        self._homes = tuple(homes)
        self._held = held
        self.browser = browser
        self._certificates = certificates

    # --- what there is before a fence ---------------------------------------------------

    def prepare(self) -> str | None:
        """Make the folders, and the stand-in; ``None`` if they are what ELA thinks they are.

        Each is a folder of this user's, closed to others, and **never a link**: the kernel looks
        at where a path really leads, and a link would open another place under this name."""
        for folder in self.places.every():
            try:
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                found = folder.lstat()
            except OSError as error:
                return f"{folder.name} cannot be prepared: {type(error).__name__}"
            if not stat.S_ISDIR(found.st_mode) or found.st_uid != os.getuid():
                return f"{folder.name} is not a folder of yours"
            if folder.resolve() != folder:
                return f"{folder.name} is reached through a link"
        if standin.install(self.stand_in.parent) is None:
            return f"the stand-in of security is not the one ELA carries: {self.stand_in}"
        return None

    @property
    def stand_in(self) -> Path:
        """Where the stand-in is: its folder has its fingerprint for a name, so that the one of
        another version of ELA is another program in another place, and not one that changed."""
        return self.places.tools / standin.FINGERPRINT[:16] / standin.NAME

    def bench(self, name: str) -> Workshop:
        """The same project at another table: its fences have the same marks, so that one stop ends
        them all, and its hands another copy and another home."""
        other = copy(self)
        other.places = replace(self.places, bench=name)
        return other

    # --- the fences ---------------------------------------------------------------------

    def mark(self, kind: FenceKind) -> str:
        """The mark of this project's fence of ``kind``."""
        return f"{MARK_PREFIX}{kind}.{self._identity}"

    def hands(self, port: int | None = None) -> Fence:
        """Every command of the session. It reads what was downloaded for it, and only reads it.
        ``port`` is of the trial server, which it reaches while there is one."""
        return self._of_the_session(FenceKind.HANDS, port)

    def server(self, port: int) -> Fence:
        """The trial server: what the hands have, and ``port`` to listen on."""
        return self._of_the_session(FenceKind.SERVER, port)

    def _of_the_session(self, kind: FenceKind, port: int | None) -> Fence:
        places = self.places
        return self._fence(
            kind,
            # The home is in the other already: named, it is not theirs to take away or to change
            # with a link, and the next leg finds the folder it looks for.
            writes=(places.copy, places.scratch, places.scratch / "home"),
            reads=(places.fetched,),
            copy=places.copy,
            trial_ports=() if port is None else (port,),
        )

    def judge(self) -> Fence:
        """Who only reads: the copy, and nothing else of the project. It writes nowhere."""
        return self._fence(FenceKind.JUDGE, reads=(self.places.copy,))

    def preview(self, browser: Path, port: int | None) -> Fence:
        """The browser of the pictures, with a folder to write in. It reads the copy and reaches
        nothing; or it reaches the trial server on ``port``, and reads no copy."""
        copy = (self.places.copy,) if port is None else ()
        return self._fence(
            FenceKind.PREVIEW,
            writes=(self.places.preview,),
            reads=(browser.parent, *copy),
            programs=(browser,),
            trial_ports=() if port is None else (port,),
        )

    def archive(self, *, reads: Sequence[Path] = (), writes: Sequence[Path] = ()) -> Fence:
        """ELA's git: its repository, and for one gesture alone what that gesture names."""
        return self._fence(
            FenceKind.ARCHIVE, writes=(self.places.archive, *writes), reads=tuple(reads)
        )

    def fetching(self, proxy: int) -> Fence:
        """Who downloads: its two folders, the programs that do it, and no copy."""
        places = self.places
        return self._fence(
            FenceKind.FETCH,
            writes=(places.fetched, places.fetching),
            files=self._trusted(),
            programs=self.toolchain.programs(),
            proxy=proxy,
        )

    def head(self, proxy: int, *, terminal: Path | None = None) -> Fence:
        """Claude Code: in a session, or — with the terminal — while the user logs in."""
        places = self.places
        return self._fence(
            FenceKind.HEAD if terminal is None else FenceKind.LOGIN,
            writes=(places.configuration, places.head),
            reads=(places.void,),
            files=self._trusted(),
            programs=(self.claude,),
            configuration=places.configuration,
            stand_in=self.stand_in,
            proxy=proxy,
            terminal=terminal,
        )

    def _fence(
        self,
        kind: FenceKind,
        *,
        writes: tuple[Path, ...] = (),
        reads: tuple[Path, ...] = (),
        files: tuple[Path, ...] = (),
        programs: tuple[Path, ...] = (),
        copy: Path | None = None,
        configuration: Path | None = None,
        stand_in: Path | None = None,
        proxy: int | None = None,
        trial_ports: tuple[int, ...] = (),
        terminal: Path | None = None,
    ) -> Fence:
        """The one place a fence of a project is described: ELA's own places are shut in it, and
        so are the folders of every other project."""
        return Fence(
            kind,
            self.mark(kind),
            writes=writes,
            reads=reads,
            files=files,
            programs=programs,
            closed=self._closed,
            homes=self._homes,
            copy=copy,
            configuration=configuration,
            stand_in=stand_in,
            proxy=proxy,
            trial_ports=trial_ports,
            terminal=terminal,
        )

    # --- whether they hold --------------------------------------------------------------

    async def holds(self, proxy: int, *, reads_only: bool = False) -> str | None:
        """Before a session: whether the fence of its commands — the hands', or the judge's for one
        that ``reads_only`` — and the one of ELA's git hold, asked of the kernel, and the stand-in
        answers in the fence of Claude Code. ``None`` if so, else the first thing that is not as it
        must be. Claude Code is asked about when it is there (:meth:`is_held`), and who downloads
        at every download."""
        wrong = await self._commands_hold(self.judge() if reads_only else self.hands())
        wrong = wrong or await self.archive_holds()
        return wrong or await self.stand_in_answers(self.head(proxy))

    async def hands_hold(self) -> str | None:
        """Whether the fence of the hands holds, where there is no session: before the tests ELA
        runs by itself."""
        return await self._commands_hold(self.hands())

    async def preview_holds(self, browser: Path, quiet: Sequence[str]) -> str | None:
        """Whether the fence of the pictures holds, asked about the browser itself while it waits
        with no page to open: it is the only program there."""
        waits = (str(browser), *quiet, f"--user-data-dir={self.places.preview / 'waits'}")
        return await self._proved(self.preview(browser, None), waits)

    async def _commands_hold(self, fence: Fence) -> str | None:
        return await self._proved(fence, ("/bin/cat",))

    async def archive_holds(
        self, *, reads: Sequence[Path] = (), writes: Sequence[Path] = ()
    ) -> str | None:
        """Whether the fence of ELA's git holds, with the folders it is opened besides: asked
        before a copy is made, too, when there is no session yet."""
        fence = self.archive(reads=reads, writes=writes)
        return await self._proved(fence, (GIT, "hash-object", "--stdin"))

    async def _proved(self, fence: Fence, argv: tuple[str, ...]) -> str | None:
        """What is not as it must be, with the name of the fence, or ``None``."""
        where = str((*fence.writes, *fence.reads)[0])
        waiting = Command(
            argv, tuple(self.environment(fence.kind).items()), where, PROOF_SECONDS, GRACE, 400, 0
        )
        await self._ended(fence.mark)
        wrong = await self._launcher.proved(
            fence, waiting, must_be_shut(fence, self._home), must_be_open(fence)
        )
        return None if wrong is None else f"{fence.kind}: {wrong}"

    async def is_held(self, pid: int, fence: Fence) -> str | None:
        """Whether ``pid`` — Claude Code, started and not trusted with anything yet — is in
        ``fence``, and what must be shut is shut for it. ``None`` if so."""
        clock = asyncio.get_running_loop().time
        deadline = clock() + self._held
        while not self._kernel.holds(pid, fence.mark):
            if clock() >= deadline:
                return NOT_HELD
            await asyncio.sleep(LOOK_SECONDS)
        return asked(self._kernel, pid, must_be_shut(fence, self._home), must_be_open(fence))

    async def stand_in_answers(self, fence: Fence) -> str | None:
        """Whether the stand-in is whole and answers «it is not there» in ``fence``, in silence and
        soon enough. Twice: the first start of a new program costs more on macOS."""
        if not standin.whole(self.stand_in):
            return "the stand-in of security changed"
        clock = asyncio.get_running_loop().time
        ran, took = Ran(Ending.NOT_STARTED), 0.0
        for _ in range(2):
            begun = clock()
            ran = await self._launcher.run(
                fence,
                Command(
                    (str(self.stand_in), "-i"),
                    (),
                    str(self.places.void),
                    PROOF_SECONDS,
                    GRACE,
                    9,
                    0,
                ),
                NEVER,
                b"a proof\n",
            )
            took = clock() - begun
        if ran.code != standin.ANSWER or ran.stdout.total or took >= standin.ANSWER_SECONDS:
            return f"the stand-in of security answers {ran.ending} {ran.code} in {took:.1f} s"
        return None

    # --- the programs -------------------------------------------------------------------

    def environment(self, kind: FenceKind) -> Mapping[str, str]:
        """The closed world of the hands, of the judge and of the archive."""
        places = self.places
        if kind is FenceKind.JUDGE:
            return {"PATH": "/usr/bin:/bin", "LANG": _LANG}
        if kind is FenceKind.PREVIEW:
            alone = str(places.preview)
            return {"PATH": "/usr/bin:/bin", "HOME": alone, "TMPDIR": alone, "LANG": _LANG}
        if kind is FenceKind.ARCHIVE:
            return {
                "PATH": f"{DEVELOPER}:/usr/bin:/bin",
                "HOME": str(places.archive),
                "TMPDIR": str(places.archive),
                "LANG": _LANG,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_TERMINAL_PROMPT": "0",
            }
        return {
            "PATH": _HANDS_PATH,
            "HOME": str(places.scratch / "home"),
            "TMPDIR": str(places.scratch),
            "LANG": _LANG,
            "SHELL": "/bin/zsh",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "ELA",
            "GIT_AUTHOR_EMAIL": "ela@localhost",
            "GIT_COMMITTER_NAME": "ELA",
            "GIT_COMMITTER_EMAIL": "ela@localhost",
            "npm_config_cache": str(places.scratch / "fetched" / "npm"),
            "npm_config_offline": "true",
            "PIP_NO_INDEX": "1",
            "PIP_FIND_LINKS": str(places.scratch / "fetched" / "pip"),
        }

    async def handle(
        self,
        argv: Sequence[str],
        stop: Halt,
        *,
        typed: bytes = b"",
        seconds: float,
        head: int,
        tail: int = 0,
        also: Mapping[str, str] = MappingProxyType({}),
        port: int | None = None,
    ) -> Ran:
        """One command of the session, in the copy, with the hands' fence, and no more of the Mac
        than it may take; ``also`` is what one of ELA's adds to their world, and ``port`` the one of
        the trial server, while there is one."""
        environment = tuple({**self.environment(FenceKind.HANDS), **also}.items())
        command = Command(
            tuple(argv), environment, str(self.places.copy), seconds, GRACE, head, tail
        )
        return await self._measured(self.hands(port), command, stop, typed)

    async def serve(self, line: str, stop: Halt, port: int, *, seconds: float, tail: int) -> Ran:
        """The trial server, from ``line`` to its end, and the end of whatever it started: nobody
        else has its mark. It is told where to listen."""
        fence = self.server(port)
        wrong = await self._commands_hold(fence)
        if wrong is not None:
            return Ran(Ending.NOT_STARTED, failure=wrong)
        where = {"PORT": str(port), "HOST": "127.0.0.1"}
        environment = tuple({**self.environment(FenceKind.SERVER), **where}.items())
        argv = ("/bin/zsh", "-f", "-c", line)
        command = Command(argv, environment, str(self.places.copy), seconds, GRACE, 0, tail)
        return await self._measured(fence, command, stop)

    def is_the_server(self, pid: int) -> bool:
        """Whether ``pid`` is a process of this project's trial server, as the kernel says it."""
        return self._kernel.holds(pid, self.mark(FenceKind.SERVER))

    async def look(
        self, browser: Path, argv: Sequence[str], stop: Halt, port: int | None, seconds: float
    ) -> Ran:
        """One page opened by the browser of the pictures, in its fence, and no more of the Mac than
        a command may take."""
        environment = tuple(self.environment(FenceKind.PREVIEW).items())
        folder = str(self.places.preview)
        command = Command(tuple(argv), environment, folder, seconds, GRACE, 400, 0)
        return await self._measured(self.preview(browser, port), command, stop)

    async def read(
        self, argv: Sequence[str], stop: Halt, *, seconds: float, head: int, tail: int = 0
    ) -> Ran:
        """One command of a session that only reads, in the copy, with the judge's fence."""
        environment = tuple(self.environment(FenceKind.JUDGE).items())
        command = Command(
            tuple(argv), environment, str(self.places.copy), seconds, GRACE, head, tail
        )
        return await self._launcher.run(self.judge(), command, stop)

    async def git(
        self,
        arguments: Sequence[str],
        stop: Halt,
        *,
        reads: Sequence[Path] = (),
        writes: Sequence[Path] = (),
        seconds: float = 300.0,
        typed: bytes = b"",
        most: int = 64_000,
    ) -> Ran:
        """One git of ELA's, in the archive's fence, with no hook, no configuration but its own,
        and nothing left behind it: a repository that grows would start its own housekeeping. Of
        what it answers ELA keeps ``most`` bytes, and counts the others."""
        environment = tuple(self.environment(FenceKind.ARCHIVE).items())
        quiet = ("-c", "core.hooksPath=/dev/null", "-c", "gc.auto=0", "-c", "maintenance.auto=0")
        argv = (GIT, *quiet, *arguments)
        command = Command(argv, environment, str(self.places.archive), seconds, GRACE, most, 0)
        fence = self.archive(reads=reads, writes=writes)
        return await self._launcher.run(fence, command, stop, typed)

    async def download(
        self, manager: str, names: Sequence[str], proxy: WayOut, stop: Halt
    ) -> Ran | None:
        """The download of ``names``, once the kernel says that its fence holds: of the two that
        have a way out, the one that no session proves. ``None`` when this Mac has no such
        manager. One at a time: the end of the one before ends whoever is in the fence, and the
        program the kernel is asked about would be there already."""
        command = fetcher.command(
            manager,
            names,
            self.toolchain,
            into=self.places.fetched,
            scratch=self.places.fetching,
            proxy=proxy.url,
            certificates=self._certificates,
        )
        if command is None:
            return None
        fence = self.fetching(proxy.port)
        async with self._one_download:
            wrong = await self._proved(fence, fetcher.waiting(manager, command))
            if wrong is not None:
                return Ran(Ending.NOT_STARTED, failure=wrong)
            return await self._measured(fence, command, stop)

    async def _measured(
        self, fence: Fence, command: Command, stop: Halt, typed: bytes = b""
    ) -> Ran:
        """``command`` in ``fence``, ended when it takes too much of the Mac: then it is
        :attr:`Ending.STOPPED`, with why. **It is over when nothing of it is left**: who left its
        group is looked for by the mark — once, because every gesture ends here, and the end of
        the leg looks until nobody answers —, unless another command of the same fence is going,
        whose look counts it, and whose end ends it."""
        mark = fence.mark
        await self._ended(mark)
        measure = Measure(
            self._kernel, mark, self._mac, self.places.project, disk_least=self._disk_least
        )
        running = asyncio.ensure_future(self._launcher.run(fence, command, stop, typed))
        passing = asyncio.ensure_future(measure.passed())
        self._going[mark] += 1
        try:
            await asyncio.wait({running, passing}, return_when=asyncio.FIRST_COMPLETED)
            if running.done():
                return running.result()
            await self._kernel.close(mark)
            return replace(await running, ending=Ending.STOPPED, failure=passing.result())
        finally:
            # A session that ends cancels its hands until they are gone, and what this command held
            # would stay in the count that all the projects share: its end goes on without them.
            end = asyncio.ensure_future(self._over(measure, mark, passing, running))
            self._ending[mark].add(end)
            end.add_done_callback(self._ending[mark].discard)
            await asyncio.shield(end)

    async def _over(self, measure: Measure, mark: str, *its: asyncio.Future[Any]) -> None:
        """The end of one command and of its look: nothing of it is left, and nobody counts it."""
        for one in its:
            one.cancel()
        try:
            await asyncio.wait(its)
        finally:
            self._going[mark] -= 1
            if not self._going[mark]:
                measure.over()
        if not self._going[mark] and measure.own():
            await self._kernel.close(mark)

    async def _ended(self, mark: str) -> None:
        """Return when no command of ``mark`` is ending any more: an end may close the fence, and
        whatever began there meanwhile would be ended with it."""
        while ending := self._ending[mark]:
            await asyncio.wait(ending)

    def head_environment(self, proxy: WayOut, term: str = "dumb") -> dict[str, str]:
        """The closed world of Claude Code, in a session and in a login."""
        environment = head_environment(self.places, self.stand_in, proxy, term)
        if self._certificates is not None:
            environment["NODE_EXTRA_CA_CERTS"] = str(self._certificates)
        return environment

    def _trusted(self) -> tuple[Path, ...]:
        return () if self._certificates is None else (self._certificates,)

    async def close(self) -> bool:
        """End every process of this project's fences, whoever started it and whatever group it
        left for; whether the kernel finds nobody any more. **It is over when every end of a command
        is**: whoever comes next has the same marks, and a workshop that knows nothing of them."""
        marks = tuple(self.mark(kind) for kind in FenceKind)
        closed = await self._kernel.close(*marks)
        for mark in marks:
            await self._ended(mark)
        return closed

    def lives(self) -> bool:
        """Whether there is a process of this project's fences."""
        return self._kernel.lives(*(self.mark(kind) for kind in FenceKind))


class _Never:
    """A stop nobody asks for: a proof has no task."""

    async def stopped(self) -> None:
        await asyncio.Event().wait()


NEVER: Final = _Never()
