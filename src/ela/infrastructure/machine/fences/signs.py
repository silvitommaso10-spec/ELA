"""Whether a session is still there (M14.7, decision 86; ADR 0084 §6).

A session that gives no sign is not one that works slowly: every message is a sign, and so is the
end of a gesture. **While a gesture is going nothing is counted**, because it has an end of its own.
The clock is the one that stands still while the Mac sleeps.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final

__all__ = ["SILENCE_SECONDS", "Signs"]

SILENCE_SECONDS: Final = 3_600.0
"""How long ELA waits for a sign before it ends the session."""


class Signs:
    """The signs of one leg, counted from when it is made."""

    def __init__(self) -> None:
        self._clock = asyncio.get_running_loop().time
        self._last = self._clock()
        self._going = 0
        self._nothing_going = asyncio.Event()
        self._nothing_going.set()

    def heard(self) -> None:
        self._last = self._clock()

    @contextmanager
    def gesture(self) -> Iterator[None]:
        self._going += 1
        self._nothing_going.clear()
        try:
            yield
        finally:
            self._going -= 1
            self.heard()
            if not self._going:
                self._nothing_going.set()

    async def silence(self) -> None:
        """Return once there has been no sign for :data:`SILENCE_SECONDS`, with nothing going."""
        while True:
            await self._nothing_going.wait()
            left = self._last + SILENCE_SECONDS - self._clock()
            if left <= 0:
                return
            await asyncio.sleep(left)
