"""What a session can do to a project: the tools ELA gives it (M14.7, ADR 0083 §7).

Claude Code has no tool of its own. Each gesture is one of these, and each is a program ELA starts
in a fence — the hands', the server's or the one that downloads —: nothing here opens a file of the
copy by itself, because a file of the copy may be a link, a pipe or a device.

**A command does not hold ELA**: every one has an end, its bytes are counted while they are read,
what is not text is not printed as if it were, and one that takes too much of the Mac is ended, with
the reason (``measure.py``). **A refusal of the fence is explained**
(decision 56): a name nobody may create is said before the kernel says «Operation not permitted»,
which would send the session round and round a wall it cannot see.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, Final

from ela.domain import STAGE_CHARS
from ela.infrastructure.machine.fences import fetcher
from ela.infrastructure.machine.fences.pictures import file_of, is_a_file, listed, served
from ela.infrastructure.machine.fences.profile import FORBIDDEN_NAMES
from ela.infrastructure.machine.fences.shown import is_seen, visible
from ela.infrastructure.machine.fences.trial import START_SECONDS, Trial
from ela.infrastructure.machine.fences.way_out import way_out
from ela.infrastructure.machine.fences.workshop import GIT, Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import Ending, Ran

__all__ = ["GESTURES", "READING", "Gesture", "Hands", "Shown", "forbidden"]

ANSWER_BYTES: Final = 60_000
FILE_MOST: Final = 1_000_000
QUICK_SECONDS: Final = 30.0
RUN_SECONDS: Final = 600.0
RUN_MOST: Final = 1_800

_NAMES: Final = ", ".join(FORBIDDEN_NAMES)
_WALL: Final = (
    f"ELA's fence refused something here. Nobody can create a file or a folder called {_NAMES} "
    "(whatever the capitals; HEAD.lock too) in this project, nor make a folder inside .git — so "
    "`git rebase` does not go: merge, or commit on top —, nor write outside the project, nor use "
    "the network: this is not a fault to work around. If the work needs it, ask."
)


@dataclass(frozen=True, slots=True)
class Gesture:
    """One tool as the session sees it."""

    name: str
    description: str
    schema: Mapping[str, Any]


def _object(required: tuple[str, ...], **properties: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": dict(properties),
        "required": list(required),
        "additionalProperties": False,
    }


_TEXT: Final = {"type": "string"}
_PATH: Final = {"type": "string", "description": "A path inside the project, relative to it."}

GESTURES: Final = (
    Gesture(
        "read",
        "Read a file of the project. A long one comes cut: `from_line` reads it from there on.",
        _object(("path",), path=_PATH, from_line={"type": "integer", "minimum": 1}),
    ),
    Gesture(
        "write",
        "Write a whole file of the project, and the folders it needs.",
        _object(("path", "text"), path=_PATH, text=_TEXT),
    ),
    Gesture(
        "edit",
        "Replace a passage of a file: `old` must be there exactly once.",
        _object(("path", "old", "new"), path=_PATH, old=_TEXT, new=_TEXT),
    ),
    Gesture(
        "search",
        "Search the files of the project for an extended regular expression.",
        _object(("pattern",), pattern=_TEXT, path=_PATH),
    ),
    Gesture(
        "run",
        "Run a line of zsh in the project's folder. There is no network. What it leaves running "
        "is ended with it. It may take half of this Mac's memory, and must leave room on its disk. "
        f"{RUN_SECONDS:.0f} seconds unless you say otherwise, "
        f"{RUN_MOST} at most.",
        _object(
            ("command",),
            command=_TEXT,
            seconds={"type": "integer", "minimum": 1, "maximum": RUN_MOST},
        ),
    ),
    Gesture(
        "start",
        "Start a server to try the project, with a line of zsh. It must listen on 127.0.0.1, on "
        "the port in `$PORT`, and nowhere else: that port is another every time. It has "
        f"{START_SECONDS:.0f} seconds to listen, and stays up until you `start` another or your "
        "turn ends; `run` reaches it meanwhile, and can listen nowhere itself. If the stage is "
        "looked at on a server, ELA runs this very line again on a new copy of your last commit, "
        "where nothing is installed or built: put in it what it needs first, like `npm ci`. The "
        "person sees that line, and so does the one that checks the stage.",
        _object(("command",), command=_TEXT),
    ),
    Gesture(
        "fetch",
        "Download packages, by name, with at most a version. Then install them with `run`, as "
        "usual (`npm install <name>`, `pip install <name>`): the installation finds them without "
        "a network. A package that downloads something else while it installs will not work.",
        _object(
            ("manager", "names"),
            manager={"type": "string", "enum": list(fetcher.MANAGERS)},
            names={"type": "array", "items": _TEXT},
        ),
    ),
)
"""The tools of a project, but for those with which a session hands something over (``desk.py``)."""
READING: Final = tuple(one for one in GESTURES if one.name in ("read", "search"))
"""The tools of a session that writes nothing."""
UNCOMMITTED_MOST: Final = 2_000
NOT_SEARCHED: Final = "`node_modules` and the files that are not text were not searched."


def forbidden(path: str) -> str | None:
    """The name of ``path`` nobody may create, or ``None``: compared as the volume compares it."""
    refused = {name.casefold() for name in FORBIDDEN_NAMES} | {"head.lock"}
    for name in PurePosixPath(path).parts:
        if unicodedata.normalize("NFKC", name).casefold() in refused:
            return name
    return None


Out = Callable[..., Any]


@dataclass(frozen=True, slots=True)
class Shown:
    """Where one looks at what a session made, and the line that serves it, if a server does."""

    looks: tuple[str, ...]
    serves: str | None


class Hands:
    """The gestures of one session on one project."""

    def __init__(
        self,
        workshop: Workshop,
        sites: Mapping[str, tuple[str, ...]],
        *,
        leave: Out = way_out,
        reads_only: bool = False,
    ) -> None:
        """``sites`` are the managers this project may use and the hosts each needs: the ones that
        were said yes to. Who ``reads_only`` works in the judge's fence, and not in the hands'."""
        self._shop = workshop
        self._reads_only = reads_only
        self._sites = sites
        self._leave = leave
        self._trial = Trial(workshop)

    async def over(self) -> None:
        """The leg is over, and its server with it."""
        await self._trial.end()

    async def do(self, name: str, arguments: Mapping[str, Any], stop: Halt) -> str:
        """One gesture, and what the session is told. It always answers: an exception here would
        be a silence there."""
        known: dict[str, Callable[[Mapping[str, Any], Halt], Awaitable[str]]] = {
            "read": self._read,
            "write": self._write,
            "edit": self._edit,
            "search": self._search,
            "run": self._run,
            "start": self._start,
            "fetch": self._fetch,
        }
        return await known[name](arguments, stop)

    async def uncommitted(self, stop: Halt) -> str:
        """What of the copy is in no commit, as git says it; nothing when everything is."""
        ran = await self._shop.handle(
            (GIT, "status", "--porcelain"),
            stop,
            seconds=QUICK_SECONDS,
            head=UNCOMMITTED_MOST,
            also={"GIT_CONFIG_GLOBAL": "/dev/null"},
        )
        return "" if ran.code == 0 and not ran.stdout.total else _told(ran)

    async def shows(self, looks: Sequence[str], stop: Halt) -> Shown | str:
        """Whether each of ``looks`` leads somewhere: a file of the last commit, or a server that
        was started here and is up; what it answers there, the picture shows. Said now, while who
        wrote it can put it right."""
        for at in looks:
            if served(at):
                if await self._trial.port() is None:
                    return (
                        f"{at} is of a server, and none is up: `start` it, and leave it there "
                        "until `done`"
                    )
                continue
            path, _ = file_of(at) or ("", "")
            ran = await self._quick((GIT, *listed("HEAD", path or ".")), stop)
            if ran.code != 0 or not is_a_file(ran.stdout.head, path):
                return (
                    f"{at} is not a file of your last commit. Name a file of the project, or a "
                    "path that begins with / on the server you `start`ed"
                )
        of_a_server = any(served(at) for at in looks)
        return Shown(tuple(looks), self._trial.line if of_a_server else None)

    async def _read(self, arguments: Mapping[str, Any], stop: Halt) -> str:
        first, path = int(arguments.get("from_line") or 1), str(arguments["path"])
        reads = ("/bin/cat",) if first <= 1 else ("/usr/bin/tail", "-n", f"+{first}")
        return self._seen(_told(await self._quick((*reads, "--", path), stop)))

    async def _write(self, arguments: Mapping[str, Any], stop: Halt) -> str:
        path = str(arguments["path"])
        name = forbidden(path)
        if name is not None:
            return f"not written: {name!r} is a name nobody can create here. {_WALL}"
        script = 'mkdir -p -- "$(/usr/bin/dirname -- "$1")" && /bin/cat > "$1"'
        typed = str(arguments["text"]).encode(errors="replace")
        ran = await self._quick(
            ("/bin/sh", "-c", script, "write", f"./{path}" if path[:1] != "/" else path),
            stop,
            typed,
        )
        return "written" if ran.code == 0 else f"not written: {_told(ran)}"

    async def _edit(self, arguments: Mapping[str, Any], stop: Halt) -> str:
        path, old = str(arguments["path"]), str(arguments["old"]).encode(errors="replace")
        ran = await self._quick(("/bin/cat", "--", path), stop, most=FILE_MOST)
        if ran.code != 0:
            return f"not changed: {_told(ran)}"
        if ran.stdout.total > FILE_MOST:
            return f"not changed: the file is more than {FILE_MOST} bytes"
        there = ran.stdout.head.count(old) if old else 0
        if there != 1:
            return f"not changed: `old` is there {there} times, and it must be there once"
        new = str(arguments["new"]).encode(errors="replace")
        whole = ran.stdout.head.replace(old, new)
        ran = await self._quick(("/bin/sh", "-c", '/bin/cat > "$1"', "edit", path), stop, whole)
        return "changed" if ran.code == 0 else f"not changed: {_told(ran)}"

    async def _search(self, arguments: Mapping[str, Any], stop: Halt) -> str:
        where = str(arguments.get("path") or ".")
        ran = await self._quick(
            (
                *("/usr/bin/grep", "-rnIE", "--exclude-dir=.git", "--exclude-dir=node_modules"),
                *("-e", str(arguments["pattern"]), "--", where),
            ),
            stop,
        )
        if ran.code == 1 and not ran.stderr.total:
            return f"nothing found. {NOT_SEARCHED}"
        return self._seen(_told(ran))

    async def _run(self, arguments: Mapping[str, Any], stop: Halt) -> str:
        seconds = min(float(arguments.get("seconds") or RUN_SECONDS), RUN_MOST)
        ran = await self._shop.handle(
            ("/bin/zsh", "-f", "-c", str(arguments["command"])),
            stop,
            seconds=seconds,
            head=ANSWER_BYTES // 2,
            tail=ANSWER_BYTES // 2,
            port=await self._trial.port(),
        )
        gone = self._trial.closed()
        ended = "" if gone is None else f"\nThe server you started is there no more. {gone}"
        return _told(ran) + ended

    async def _start(self, arguments: Mapping[str, Any], stop: Halt) -> str:
        line = str(arguments["command"]).strip()
        if not line or len(line) > STAGE_CHARS or not all(is_seen(one) for one in line):
            return f"not started: it is one line, of {STAGE_CHARS} characters at most"
        wrong = await self._trial.start(line, stop)
        if wrong is not None:
            return _explained(f"not started: {wrong}")
        return f"started: it answers at http://127.0.0.1:{await self._trial.port()}"

    async def _fetch(self, arguments: Mapping[str, Any], stop: Halt) -> str:
        manager = str(arguments["manager"])
        names = [str(one) for one in arguments["names"]]
        why = fetcher.refused(manager, names)
        if why is not None:
            return f"not fetched: {why}"
        if manager not in self._sites:
            return f"not fetched: {manager} is not among what this project may download with. Ask."
        places = self._shop.places
        try:
            async with self._leave(self._sites[manager]) as out:
                ran = await self._shop.download(manager, names, out, stop)
        except OSError as error:
            return f"not fetched: the way out did not open ({error})"
        if ran is None:
            return f"not fetched: there is no {manager} on this Mac"
        if ran.code != 0:
            refused = (
                f" The sites that were refused: {', '.join(out.refused)}." if out.refused else ""
            )
            return f"not fetched: {_told(ran)}{refused}"
        # The hands take it, in their own fence: the folder it goes to is theirs to fill with links,
        # and whoever copied from outside the fence would write wherever one of them leads.
        taken = await self._quick(
            ("/bin/cp", "-R", f"{places.fetched}/.", f"{places.scratch}/fetched"), stop
        )
        if taken.code != 0:
            return f"not fetched: what arrived could not be handed over. {_told(taken)}"
        return "fetched: install them now with `run`"

    def _seen(self, answer: str) -> str:
        """Who only reads must see what others would not; who works needs the very bytes."""
        return visible(answer, most=None) if self._reads_only else answer

    async def _quick(
        self, argv: tuple[str, ...], stop: Halt, typed: bytes = b"", *, most: int = ANSWER_BYTES
    ) -> Ran:
        if self._reads_only:
            return await self._shop.read(argv, stop, seconds=QUICK_SECONDS, head=most)
        return await self._shop.handle(argv, stop, typed=typed, seconds=QUICK_SECONDS, head=most)


def _told(ran: Ran) -> str:
    """What a command did, in words and in its own output, with what was left out counted."""
    if ran.ending is Ending.NOT_STARTED:
        return f"it did not start ({ran.failure})"
    how = {
        Ending.EXITED: f"exit {ran.code}",
        Ending.SIGNALLED: f"ended by signal {ran.signal}",
        Ending.TIMED_OUT: "it did not end in its time, and was stopped",
    }.get(ran.ending, "it was stopped")
    if ran.failure is not None:
        how = f"ELA stopped it: {ran.failure}"
    said = []
    for name, stream in (("", ran.stdout), ("stderr: ", ran.stderr)):
        kept = stream.head + stream.tail
        if b"\0" in kept:
            said.append(f"{name}[{stream.total} bytes that are not text]")
        elif kept:
            left = stream.total - len(kept)
            middle = f"\n[… {left} bytes left out …]\n" if left > 0 else ""
            said.append(
                name
                + stream.head.decode(errors="replace")
                + middle
                + stream.tail.decode(errors="replace")
            )
    return _explained("\n".join((how, *said)))


def _explained(text: str) -> str:
    """What a program wrote, and the fence explained where it is what stopped it."""
    return f"{text}\n{_WALL}" if "Operation not permitted" in text or "EPERM" in text else text
