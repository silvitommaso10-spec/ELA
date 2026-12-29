"""Keeping the Mac awake while something of a project goes (M14.7, ADR 0084 §8; T7, decision 76).

``caffeinate``, the system's own: with the lid open the Mac does not fall asleep by itself, on
battery too — what stops the work there is the charge, and not the charger. With the lid closed it
sleeps, and the work goes on when it wakes.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Final

__all__ = ["CAFFEINATE", "awake"]

CAFFEINATE: Final = "/usr/bin/caffeinate"


@asynccontextmanager
async def awake(program: str = CAFFEINATE) -> AsyncIterator[None]:
    """The Mac does not fall asleep by itself inside this. It is let go with ELA too, however ELA
    ends. Where it cannot be asked the work goes on: a sleep in the middle loses nothing."""
    quiet = asyncio.subprocess.DEVNULL
    try:
        holds = await asyncio.create_subprocess_exec(
            *(program, "-i", "-w", str(os.getpid())),
            stdin=quiet,
            stdout=quiet,
            stderr=quiet,
            env={},
            start_new_session=True,
        )
    except OSError:
        holds = None
    try:
        yield
    finally:
        if holds is not None:
            with suppress(ProcessLookupError):
                holds.kill()
            await holds.wait()
