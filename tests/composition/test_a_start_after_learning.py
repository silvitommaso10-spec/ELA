"""ELA is closed while it learns, and started again (M15.4, criterion 9; ADR 0088 §3): what it was
learning from is lost and **it is said**, and nothing goes out a second time.

On the composed ELA, its own start and its own stop: the order of the two is what is proved. A
start ends the tasks of the one before by its own hand **before** ``recover()``, which would end
them as forgotten ones, and nobody would count what was lost."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from ela.api import create_app
from ela.composition import Ela, Settings, build, root
from ela.domain import AuditEventType, StepState, TaskState
from ela.executive.errands import CUT
from ela.memory.the_yes import TEXT, mark_of
from ela.ports import Clock, IdGenerator
from ela.providers.anthropic import AnthropicProvider, AnthropicSettings
from ela.testing.fakes import FakeClock, FakePower
from tests.awaited import first
from tests.composition.support import create_schema, database_url, declare
from tests.memory.support import NOON, answer, proposed
from tests.providers.support import SECRET, FakeAnthropic
from tests.providers.support import answer as message

SAID = "Non sopporto lo zafferanone."
HERS = answer(proposed("Non vuole lo zafferanone.", "Non sopporto lo zafferanone"))


@asynccontextmanager
async def started(
    monkeypatch: pytest.MonkeyPatch, clock: FakeClock, client: Any
) -> AsyncIterator[Ela]:
    def provider(
        clock: Clock, ids: IdGenerator, *, settings: AnthropicSettings | None = None
    ) -> AnthropicProvider:
        assert settings is not None
        return AnthropicProvider(client, clock=clock, ids=ids, settings=settings)

    async def shown(folder: Path) -> bool:
        return True

    monkeypatch.setattr(root, "anthropic_provider", provider)
    ela = await build(Settings.load(), clock=clock, power=FakePower(), show_folder=shown)
    app = create_app(ela)
    try:
        async with app.router.lifespan_context(app):
            yield ela
    finally:
        await ela.aclose()


async def _numbers(ela: Ela) -> tuple[int, int, int]:
    """What the view of the memory says: the memories there are, what waits, what was lost."""
    seen = await ela.memory.overview()
    assert seen is not None
    return seen.total, seen.waiting, seen.lost


async def _are(ela: Ela, numbers: tuple[int, int, int]) -> None:
    while await _numbers(ela) != numbers:
        await asyncio.sleep(0.002)


async def _the_task(ela: Ela) -> Any:
    (task,) = await ela.repository.tasks(errands=True)
    return task


@pytest.mark.parametrize("later", [timedelta(minutes=1), timedelta(hours=3)])
async def test_what_ela_was_learning_from_is_lost_and_said(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, later: timedelta
) -> None:
    """After a minute, and after the time ``recover()`` gives to who was forgotten."""
    declare(monkeypatch, tmp_path, ELA_SPENDING_CAP_USD="30", ELA_ANTHROPIC_API_KEY=SECRET)
    await create_schema(database_url(tmp_path))
    clock, client = FakeClock(NOON), FakeAnthropic()
    arrived, never = asyncio.Event(), asyncio.Event()

    async def hangs(**payload: Any) -> Any:
        client.messages.calls.append(payload)
        arrived.set()
        await never.wait()

    client.messages.create = hangs  # type: ignore[method-assign]
    async with started(monkeypatch, clock, client) as ela:
        await ela.memory.open()
        await ela.memory.say_yes(mark_of(TEXT), "mac")
        await ela.errands.learn(await ela.memory.learning.hears(SAID))
        await first(arrived.wait(), "the call has left")
        assert await _numbers(ela) == (0, 1, 0)

    clock.advance(later)
    again = FakeAnthropic(message(HERS))
    async with started(monkeypatch, clock, again) as ela:
        task = await _the_task(ela)
        assert task.state is TaskState.CANCELLED
        ending = await ela.engine.ending(task)
        assert ending is not None and CUT in ending.reason
        kinds = [event.event_type for event in await ela.audit.read(task_id=task.id)]
        assert kinds.count(AuditEventType.TASK_CANCELLED) == 1
        states = (await ela.engine.graph(task.id)).states
        assert StepState.RUNNING not in states.values(), "the start has closed its step"
        assert await _numbers(ela) == (0, 0, 1)
        assert again.messages.calls == [], "a call that may have been paid is not made again"

        # And from here on it learns, like any other day.
        await ela.errands.learn(await ela.memory.learning.hears(SAID))
        await first(_are(ela, (1, 0, 1)), "what was said again is a memory")
