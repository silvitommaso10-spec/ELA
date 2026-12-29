"""An hour with no sign (M14.7, decision 86), with a clock of the test's: no time goes by here."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator

import pytest

from ela.infrastructure.machine.fences import signs as module
from ela.infrastructure.machine.fences.signs import SILENCE_SECONDS, Signs


class Time:
    """What the clock says, and a sleep that is over when the clock gets there."""

    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []
        self.moved = asyncio.Event()

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        until = self.now + seconds
        while self.now < until:
            self.moved.clear()
            await self.moved.wait()

    async def goes_by(self, seconds: float) -> None:
        self.now += seconds
        self.moved.set()
        for _ in range(5):
            await asyncio.sleep(0)


@pytest.fixture
def time(monkeypatch: pytest.MonkeyPatch) -> Iterator[Time]:
    one, real = Time(), asyncio.sleep

    async def sleep(seconds: float) -> None:
        await (real(0) if seconds == 0 else one.sleep(seconds))

    monkeypatch.setattr(module.asyncio, "sleep", sleep)
    yield one


async def begun(time: Time, monkeypatch: pytest.MonkeyPatch) -> tuple[Signs, asyncio.Task[None]]:
    signs = Signs()
    signs._clock = lambda: time.now
    signs.heard()
    waiting = asyncio.create_task(signs.silence())
    await time.goes_by(0)
    return signs, waiting


async def test_an_hour_from_the_last_sign_is_silence(
    time: Time, monkeypatch: pytest.MonkeyPatch
) -> None:
    signs, waiting = await begun(time, monkeypatch)
    await time.goes_by(SILENCE_SECONDS - 1)
    signs.heard()
    await time.goes_by(SILENCE_SECONDS - 1)
    assert not waiting.done()
    await time.goes_by(1)
    assert waiting.done()


async def test_while_a_gesture_is_going_nothing_is_counted(
    time: Time, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two together: it counts from the end of the last."""
    signs, waiting = await begun(time, monkeypatch)
    with signs.gesture():
        with signs.gesture():
            await time.goes_by(SILENCE_SECONDS * 3)
        await time.goes_by(SILENCE_SECONDS * 3)
        assert not waiting.done()
    await time.goes_by(SILENCE_SECONDS - 1)
    assert not waiting.done()
    await time.goes_by(1)
    assert waiting.done()


async def test_the_clock_is_the_one_that_stands_still_while_the_mac_sleeps() -> None:
    assert Signs()._clock == asyncio.get_running_loop().time
