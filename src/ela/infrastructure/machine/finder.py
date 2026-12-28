"""The Finder, on one folder (M15.4, ADR 0087 §8): what «Apri la cartella» does.

**By the bundle of the Finder and never by the kind of what is there**: ``open`` alone, given a
folder whose name ends in ``.app``, would start it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from ela.infrastructure.machine.darwin import Spawn, spawn

__all__ = ["OPEN", "shown_in_finder"]

OPEN: Final = "/usr/bin/open"
FINDER: Final = "com.apple.finder"
SHOWN_WITHIN_SECONDS: Final = 10.0


async def shown_in_finder(folder: Path, run: Spawn = spawn, binary: str = OPEN) -> bool:
    """Show ``folder`` to who is at this Mac, and say whether it was shown."""
    try:
        code, _ = await run((binary, "-b", FINDER, str(folder.absolute())), SHOWN_WITHIN_SECONDS)
    except OSError:
        return False
    return code == 0
