"""The login of the subscription, done by hand in its fence (M14.7, decision 53; ADR 0083 §8).

The user does it, once, in their own terminal: Claude Code prints an address, they open it, and
paste a code back. **What they type goes from the terminal to Claude Code**: ELA reads only what
Claude Code prints, passes it on as it is, and looks in it for how the login ended; it writes it
nowhere, and gives back only lines of trouble, with nothing in them that could be a code. The login
ends in a file of the folder of the sessions, that ELA never opens: it looks at whether it is there
and how big it is.

**One of five endings, and only one of them is a login.** The exit code does not say it — Claude
Code leaves with 0 when it is interrupted —, and its own «Login successful» does not say that it
was kept: on 2026-12-25 it was not.

**Leaving it is another thing** (:func:`log_out`, decision 123): in the fence of a session, with no
terminal. The login goes from this Mac either way; whether it holds nowhere any more only the
provider can say, and ELA says whether it did.

This fence may listen on any port: the browser's answer comes back to a port of this Mac. The
kernel cannot be told «only from this Mac», so for as long as it lasts ELA looks at where the
program listens, and ends it if that is anywhere else.
"""

from __future__ import annotations

import asyncio
import os
import re
import signal
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Final

from ela.infrastructure.machine.fences.profile import Fence
from ela.infrastructure.machine.fences.starter import SANDBOX_EXEC, profile_text
from ela.infrastructure.machine.fences.way_out import WayOut
from ela.infrastructure.machine.fences.workshop import Workshop

__all__ = [
    "LOGIN_FILE",
    "LoginEnd",
    "LogoutEnd",
    "LogoutOutcome",
    "Outcome",
    "is_kept",
    "kept_at",
    "log_in",
    "log_out",
]

LOGIN_FILE: Final = ".credentials.json"
FULL_BYTES: Final = 100
"""A file with no login in it is two bytes, «{}»; one with a login is some hundreds."""
LOGIN_SECONDS: Final = 900.0
LOGOUT_SECONDS: Final = 60.0
REAP_SECONDS: Final = 3.0
RAW_SECONDS: Final = 0.7
"""How long after its question Claude Code has made the terminal raw: then Ctrl-C is given back."""
LOOKED_SECONDS: Final = 10.0
"""How long ``lsof`` has to say where the program listens: past it, nobody is looking."""
KEPT_BYTES: Final = 20_000
"""How much of what the program prints is kept of its beginning, and as much of its end."""
LSOF: Final = "/usr/sbin/lsof"
_HERE: Final = ("127.0.0.1:", "[::1]:")
_ASKED: Final = b"/oauth/authorize"
_PASTE: Final = b"Paste code"
_DONE: Final = b"Login successful"
_LOST: Final = b"Couldn't save your login"
_CONFIRMED: Final = b"Successfully logged out"
"""What Claude Code says when the provider answered that the login holds no more. Of any other
answer it says that it was not confirmed (measured on 2026-12-26 with 2.1.358)."""
_TROUBLE: Final = re.compile(
    r"fail|error|cancel|denied|expired|invalid|not permitted|couldn't", re.I
)

Listening = Callable[[int], Awaitable[tuple[str, ...]]]


class Outcome(StrEnum):
    """How a login ended."""

    KEPT = "kept"
    """Done, and in the file."""
    NOT_STARTED = "not_started"
    """No address was printed: nothing was asked of the user."""
    NOT_FINISHED = "not_finished"
    """Started, and not done: interrupted, out of time, refused."""
    NOT_KEPT = "not_kept"
    """Done, and Claude Code says it could not save it: it is of the fence, not of the account."""
    NO_FILE = "no_file"
    """Claude Code says it is done, and there is no login in the file."""


@dataclass(frozen=True, slots=True)
class LoginEnd:
    """How it ended, why ELA ended it — or never began — if it did, the lines Claude Code wrote
    about trouble, without addresses and without anything long enough to be a code, and the hosts it
    asked for and was refused."""

    outcome: Outcome
    stopped: str | None = None
    said: tuple[str, ...] = ()
    refused: tuple[str, ...] = ()


class LogoutOutcome(StrEnum):
    """How leaving a login ended."""

    CONFIRMED = "confirmed"
    """It is gone from this Mac, and the provider said that it holds nowhere any more."""
    NOT_CONFIRMED = "not_confirmed"
    """It is gone from this Mac, and nobody said whether it still holds."""
    NO_LOGIN = "no_login"
    """There was none to leave."""
    IN_USE = "in_use"
    """A session is going, or a login is being done: nothing was touched."""
    NOT_DONE = "not_done"
    """The login is still there."""


@dataclass(frozen=True, slots=True)
class LogoutEnd:
    """How it ended, why where there is a why, and the lines Claude Code wrote about trouble."""

    outcome: LogoutOutcome
    why: str | None = None
    said: tuple[str, ...] = ()


def is_kept(configuration: Path) -> bool:
    """Whether there is a login in the file: whether it is there, and its size. Never opened."""
    try:
        return (configuration / LOGIN_FILE).lstat().st_size >= FULL_BYTES
    except OSError:
        return False


def kept_at(configuration: Path) -> datetime | None:
    """When the login in the file was written; ``None`` when there is none. Never opened."""
    if not is_kept(configuration):
        return None
    return datetime.fromtimestamp((configuration / LOGIN_FILE).lstat().st_mtime, UTC)


async def log_in(
    workshop: Workshop,
    proxy: WayOut,
    *,
    keyboard: int,
    show: Callable[[bytes], None],
    interrupted: asyncio.Event,
    listening: Listening | None = None,
    sandbox: str = SANDBOX_EXEC,
    seconds: float = LOGIN_SECONDS,
) -> LoginEnd:
    """Run ``claude auth login`` in its fence, on the terminal of ``keyboard``, until it ends. The
    terminal is put back as it was, however it ends."""
    import termios  # Windows has none, and a node there imports this module

    places = workshop.places
    fence = workshop.head(proxy.port, terminal=Path(os.ttyname(keyboard)))
    term = os.environ.get("TERM", "xterm-256color")
    before = termios.tcgetattr(keyboard)
    process = await asyncio.create_subprocess_exec(
        *(sandbox, "-p", profile_text(fence), str(workshop.claude), "auth", "login"),
        stdin=keyboard,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=workshop.head_environment(proxy, term),
        cwd=places.void,
    )
    said = bytearray()
    minding = [
        asyncio.ensure_future(one)
        for one in (
            _of_the_fence(workshop, process.pid, fence),
            _only_here(process.pid, _listening if listening is None else listening),
            _in_time(seconds),
            _interrupted(interrupted),
        )
    ]
    reading = asyncio.ensure_future(_read(process, said, show, keyboard))
    stopped: str | None = None
    try:
        waiting: set[asyncio.Future[str | None]] = {*minding, reading}
        while reading in waiting and stopped is None:
            done, waiting = await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
            stopped = next((why for one in done if (why := one.result()) is not None), None)
    finally:
        try:
            for one in (*minding, reading):
                one.cancel()
            await _ended(process, REAP_SECONDS if stopped in (None, INTERRUPTED) else 0.0)
            await asyncio.gather(*minding, reading, return_exceptions=True)
        finally:
            termios.tcsetattr(keyboard, termios.TCSANOW, before)
    outcome = _outcome(process.returncode, bytes(said), stopped, is_kept(places.configuration))
    refused = tuple(dict.fromkeys(proxy.refused))
    return LoginEnd(outcome, stopped, _trouble(bytes(said)), refused)


async def log_out(
    workshop: Workshop,
    proxy: WayOut,
    *,
    sandbox: str = SANDBOX_EXEC,
    seconds: float = LOGOUT_SECONDS,
) -> LogoutEnd:
    """Run ``claude auth logout`` in the fence of a session. **The file says whether it was done**,
    and the words of Claude Code only whether the provider confirmed: it says «successfully» of a
    login that was not there too, so where there is none it is not asked."""
    places = workshop.places
    if not is_kept(places.configuration):
        return LogoutEnd(LogoutOutcome.NO_LOGIN)
    process = await asyncio.create_subprocess_exec(
        *(sandbox, "-p", profile_text(workshop.head(proxy.port))),
        *(str(workshop.claude), "auth", "logout"),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=workshop.head_environment(proxy),
        cwd=places.void,
    )
    said, why = b"", None
    try:
        said, _ = await asyncio.wait_for(process.communicate(), seconds)
    except TimeoutError:
        why = f"it did not answer in {seconds:.0f} seconds"
    finally:
        await _ended(process, 0.0)
    trouble = _trouble(said)
    if is_kept(places.configuration):
        return LogoutEnd(LogoutOutcome.NOT_DONE, why, trouble)
    sure = process.returncode == 0 and _CONFIRMED in said
    outcome = LogoutOutcome.CONFIRMED if sure else LogoutOutcome.NOT_CONFIRMED
    return LogoutEnd(outcome, why, () if sure else trouble)


def _outcome(code: int | None, said: bytes, stopped: str | None, kept: bool) -> Outcome:
    if _ASKED not in said and stopped != INTERRUPTED:
        return Outcome.NOT_STARTED
    if _LOST in said:  # whatever file is there: it is the one of before
        return Outcome.NOT_KEPT
    if code != 0 or _DONE not in said or stopped is not None:
        return Outcome.NOT_FINISHED
    return Outcome.KEPT if kept else Outcome.NO_FILE


INTERRUPTED: Final = "you interrupted it"


async def _read(
    process: asyncio.subprocess.Process,
    said: bytearray,
    show: Callable[[bytes], None],
    keyboard: int,
) -> str | None:
    """What Claude Code prints, shown as it comes; how it began and how it ended are kept.
    After its question the terminal is raw, and Ctrl-C would reach nobody: it is given back."""
    import termios

    assert process.stdout is not None
    asked = False
    while data := await process.stdout.read(4096):
        said += data
        del said[KEPT_BYTES:-KEPT_BYTES]
        show(data)
        if not asked and _PASTE in said:
            asked = True
            await asyncio.sleep(RAW_SECONDS)
            mode = termios.tcgetattr(keyboard)
            mode[3] |= termios.ISIG
            termios.tcsetattr(keyboard, termios.TCSANOW, mode)
    return None


async def _of_the_fence(workshop: Workshop, pid: int, fence: Fence) -> str | None:
    """Ends only with a reason: the program is not in its fence, or the fence does not hold."""
    wrong = await workshop.is_held(pid, fence)
    return wrong if wrong is not None else await _for_ever()


async def _only_here(pid: int, listening: Listening) -> str:
    """Ends when the program listens anywhere but on this Mac, or when nobody can say."""
    pause = 0.5
    while True:
        await asyncio.sleep(pause)
        try:
            where = await asyncio.wait_for(listening(pid), LOOKED_SECONDS)
        except TimeoutError:
            return "nobody could say where it was listening"
        if any(not one.startswith(_HERE) for one in where):
            return "it was listening beyond this Mac"
        pause = min(pause * 1.1, 2.0)


async def _in_time(seconds: float) -> str:
    await asyncio.sleep(seconds)
    return f"it was not done in {seconds / 60:.0f} minutes"


async def _interrupted(asked: asyncio.Event) -> str:
    await asked.wait()
    return INTERRUPTED


async def _for_ever() -> str | None:
    await asyncio.Event().wait()
    return None  # pragma: no cover - the line above does not end


async def _ended(process: asyncio.subprocess.Process, grace: float) -> None:
    """The program ended: by itself within ``grace``, or killed."""
    with suppress(TimeoutError):
        await asyncio.wait_for(process.wait(), grace)
        return
    with suppress(ProcessLookupError):
        process.send_signal(signal.SIGKILL)
    await process.wait()


async def _listening(pid: int) -> tuple[str, ...]:
    """Where ``pid`` listens, as ``lsof`` writes it."""
    asking = await asyncio.create_subprocess_exec(
        *(LSOF, "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-Fn"),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        said, _ = await asking.communicate()
    finally:
        with suppress(ProcessLookupError):
            asking.kill()
    return tuple(line[1:] for line in said.decode().split() if line[:1] == "n")


def _trouble(said: bytes) -> tuple[str, ...]:
    """The lines that speak of trouble, without the address and without anything that could be a
    code: what a user can bring to whoever helps them."""
    lines = []
    for line in said.decode(errors="replace").splitlines():
        if _TROUBLE.search(line):
            plain = re.sub(r"https?://\S+", "<address>", line)
            plain = re.sub(r"[A-Za-z0-9_#%=&.-]{24,}", "…", plain)
            lines.append("".join(one for one in plain if one.isprintable()).strip()[:300])
    return tuple(lines[:5])
