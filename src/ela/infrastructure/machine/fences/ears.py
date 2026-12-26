"""Who listens on this Mac, as the system says it (M14.7, ADR 0083 §8, ADR 0084 §5).

Two ask: the login, whose program may listen for the browser's answer and nowhere else, and a trial
server of a project, which has to be the project's and heard on this Mac alone. **A connection that
was taken lives on when nobody listens any more**, so of the server every end of one is asked too.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
from dataclasses import dataclass
from typing import Final

__all__ = ["LSOF", "End", "ends_at", "listeners"]

LSOF: Final = "/usr/sbin/lsof"
_LISTENING: Final = ("-sTCP:LISTEN",)


@dataclass(frozen=True, slots=True)
class End:
    """The end a program has of a door or of a connection: whose, at which address of this Mac, and
    whether it ``listens`` there, or somebody is on it already."""

    pid: int
    at: str
    listens: bool


async def ends_at(port: int) -> tuple[End, ...]:
    """Every end on this TCP port of this Mac. The other end of a connection to it is not one."""
    found = []
    for pid, where in await listeners(f"-iTCP:{port}", state=()):
        here, taken, _ = where.partition("->")
        if here.endswith(f":{port}"):
            found.append(End(pid, here, listens=not taken))
    return tuple(found)


async def listeners(
    *which: str, state: tuple[str, ...] = _LISTENING
) -> tuple[tuple[int, str], ...]:
    """The programs that listen among those ``which`` names to ``lsof``, each with where; in any
    ``state`` when none is named. The one that looks does not outlive the look."""
    asking = await asyncio.create_subprocess_exec(
        *(LSOF, "-nP", "-a", *which, *state, "-Fpn"),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        said, _ = await asking.communicate()
    finally:
        with suppress(ProcessLookupError):
            asking.kill()
    found, pid = [], 0
    for line in said.decode(errors="replace").split():
        if line[:1] == "p":
            pid = int(line[1:])
        elif line[:1] == "n":
            found.append((pid, line[1:]))
    return tuple(found)
