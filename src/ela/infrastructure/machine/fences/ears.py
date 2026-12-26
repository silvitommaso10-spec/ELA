"""Who listens on this Mac, as the system says it (M14.7, ADR 0083 §8, ADR 0084 §5).

Two ask: the login, whose program may listen for the browser's answer and nowhere else, and a trial
server of a project, which has to be the project's and heard on this Mac alone.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
from typing import Final

__all__ = ["LSOF", "listeners"]

LSOF: Final = "/usr/sbin/lsof"


async def listeners(*which: str) -> tuple[tuple[int, str], ...]:
    """The programs that listen among those ``which`` names to ``lsof``, each with where. The one
    that looks does not outlive the look."""
    asking = await asyncio.create_subprocess_exec(
        *(LSOF, "-nP", "-a", *which, "-sTCP:LISTEN", "-Fpn"),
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
