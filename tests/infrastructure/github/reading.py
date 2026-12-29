"""The reading of a workflow, which ends only if ELA goes on with the rest meanwhile."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Awaitable
from typing import Any

import pytest

from ela.infrastructure.github import workflows


async def meanwhile[Found](monkeypatch: pytest.MonkeyPatch, reads: Awaitable[Found]) -> Found:
    """What ``reads`` found. Of every file the reading waits until the loop did something else: on
    the loop itself nobody else would ever move, and it would wait for nothing."""
    began, moved = threading.Event(), threading.Event()
    starts, went_on = workflows._starts, []  # noqa: SLF001

    def held(*about: Any) -> Any:
        moved.clear()
        began.set()
        went_on.append(moved.wait(timeout=2))
        return starts(*about)

    async def the_rest() -> None:
        while True:
            if began.is_set():
                began.clear()
                moved.set()
            await asyncio.sleep(0.001)

    monkeypatch.setattr(workflows, "_starts", held)
    rest = asyncio.ensure_future(the_rest())
    try:
        found = await reads
    finally:
        rest.cancel()
        await asyncio.gather(rest, return_exceptions=True)
    assert went_on and all(went_on), "ELA did nothing else while it read a workflow"
    return found
