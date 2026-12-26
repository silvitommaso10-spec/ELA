"""``ela project``: the work ELA does on your projects (M14.7, ADR 0084).

``login`` is not a call to ELA: Claude Code runs in this terminal, in the fence of a login, and
what you paste goes from the terminal to it. ELA reads only how it ended.
"""

from __future__ import annotations

import asyncio
import contextlib
import signal
import sys
from collections.abc import Mapping
from typing import Final

import typer

from ela.cli.errors import CONFIGURATION, REFUSED, fail, handled
from ela.composition.fences import LoginEnd, Outcome, claude_login
from ela.composition.settings import Settings

__all__ = ["app"]

app = typer.Typer(no_args_is_help=True, help="The work ELA does on your projects (ADR 0084).")

NEEDS_A_TERMINAL: Final = (
    "the login is done by hand: run this command in a terminal, with nothing on a pipe"
)
BEFORE_THE_LOGIN: Final = (
    "Claude Code will print an address. Open it in your own browser, say yes there with your "
    "account of Claude, and paste here the code it gives you. The login is kept in a folder of "
    "ELA's, apart from your own Claude Code. Ctrl-C leaves without doing it."
)
_ENDINGS: Final[Mapping[Outcome, str]] = {
    Outcome.KEPT: "the login is done, and it is kept: ELA can work on your projects",
    Outcome.NOT_STARTED: "the login did not begin, and nothing was asked of your account",
    Outcome.NOT_FINISHED: "the login was not finished: do it again when you want",
    Outcome.NOT_KEPT: (
        "your account said yes and Claude Code could not keep the login: it is a fault of ELA's "
        "fence, and not of your account. Doing it again will not help"
    ),
    Outcome.NO_FILE: "Claude Code says it is done, and there is no login in its file: do it again",
}
"""One sentence for each ending. Only the first says that there is a login."""


def on_a_terminal() -> bool:
    """Whether somebody is there, at both ends."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def keyboard() -> int:
    """The terminal the login is done on."""
    return sys.stdin.fileno()


def _show(data: bytes) -> None:
    """What Claude Code prints, as it comes."""
    stdout = typer.get_binary_stream("stdout")
    stdout.write(data)
    stdout.flush()


async def _logged_in(settings: Settings) -> LoginEnd:
    """The login; ``Ctrl-C`` ends it, and the terminal is put back as it was."""
    interrupted = asyncio.Event()
    loop = asyncio.get_running_loop()
    with contextlib.suppress(NotImplementedError):  # Windows, where there is no fence either
        loop.add_signal_handler(signal.SIGINT, interrupted.set)
    return await claude_login(settings, keyboard=keyboard(), show=_show, interrupted=interrupted)


def _how(ended: LoginEnd) -> str:
    """The ending in words, and what somebody who helps would ask about."""
    said = [_ENDINGS[ended.outcome]]
    if ended.stopped is not None:
        said.append(f"why: {ended.stopped}")
    said.extend(f"Claude Code wrote: {line}" for line in ended.said)
    if ended.refused:
        said.append(f"it asked for hosts a login does not need: {', '.join(ended.refused)}")
    return "\n".join(said)


@app.command("login")
@handled
def login() -> None:
    """Log in to Claude for ELA's sessions, once, in this terminal."""
    if not on_a_terminal():
        fail(CONFIGURATION, NEEDS_A_TERMINAL)
    settings = Settings.load()
    typer.echo(f"{BEFORE_THE_LOGIN}\n")
    ended = asyncio.run(_logged_in(settings))
    typer.echo("")
    if ended.outcome is not Outcome.KEPT:
        fail(REFUSED, _how(ended))
    typer.echo(_how(ended))
