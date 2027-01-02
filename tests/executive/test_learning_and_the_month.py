"""What ELA spends to learn comes after what its person asks for (M15.4, criterion 9; ADR 0088 §1):
a call to learn leaves the month room for a plan, waits when there is none, and is made again only
where the connection was never made."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from ela.domain import AuditEventType, ErrorMetadata, TaskState
from ela.executive import errands as module
from ela.executive.errands import AGAIN_AFTER, LOOKS_AGAIN
from ela.permissions.capabilities import MEMORY_LEARN
from ela.ports import PROVIDER_TIMEOUT, PROVIDER_UNREACHABLE, WorstCases
from ela.tasks.engine import errand_id
from tests.executive.learning import CAP, COST, HERS, Learner, learner
from tests.memory.support import answer, proposed

S = timedelta(seconds=1)
CENT = Decimal("0.01")
FAILED, QUEUED, DONE, DENIED = (
    TaskState.FAILED,
    TaskState.QUEUED,
    TaskState.COMPLETED,
    TaskState.DENIED,
)


async def _denied(one: Learner) -> list[object]:
    return [
        event.payload.get("code")
        for event in await one.world.audit.read()
        if event.event_type is AuditEventType.TASK_DENIED
    ]


# The room in the month ----------------------------------------------------------------------------


@pytest.mark.parametrize("left, goes", [(2 * COST, True), (2 * COST - CENT / 10, False)])
async def test_it_goes_only_if_a_plan_still_fits_after_it(
    tmp_path: Path, left: Decimal, goes: bool
) -> None:
    async with learner(tmp_path) as one:
        await one.spends(CAP - left)
        await one.learns()
        assert len(one.model.requests) == (1 if goes else 0)
        assert await one.states() == [DONE if goes else QUEUED]
        assert await one.home.numbers() == ((1, 0, 0, 0) if goes else (0, 1, 0, 0))


async def test_a_plan_that_costs_more_than_learning_is_the_one_that_decides(
    tmp_path: Path,
) -> None:
    async with learner(tmp_path) as one:
        await one.spends(CAP - 3 * COST)
        weighs = one.errands._a_plan

        async def more() -> WorstCases | ErrorMetadata:
            both = await weighs()
            assert isinstance(both, WorstCases)
            plan = both.counted.model_copy(update={"amount": 3 * COST})
            return WorstCases(counted=plan, window=plan)

        one.errands._a_plan = more
        await one.learns()
        assert one.model.requests == []


@pytest.mark.parametrize("full", ["the month is full", "there is no cap"])
async def test_without_room_it_waits_and_nothing_is_reserved(tmp_path: Path, full: str) -> None:
    async with learner(tmp_path, cap=None if full == "there is no cap" else CAP) as one:
        if full == "the month is full":
            await one.spends(CAP)
        before = len(await one.world.audit.read())
        await one.says()
        begun = len(await one.world.audit.read())
        for _ in range(5):
            await one.later(LOOKS_AGAIN)
        assert await one.states() == [QUEUED]
        assert one.model.requests == [] and await _denied(one) == []
        assert len(await one.world.audit.read()) == begun > before, "it does not say it each hour"
        assert await one.home.numbers() == (0, 1, 0, 0)


async def test_when_the_month_turns_it_goes_by_itself(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.spends(CAP)
        await one.learns()
        await one.later(timedelta(days=2))
        assert one.model.requests == [], "the 30th of December"
        await one.later(timedelta(days=3))
        assert await one.states() == [DONE]
        assert await one.home.numbers() == (1, 0, 0, 0)


async def test_who_the_person_stops_does_not_wait_for_the_month(tmp_path: Path) -> None:
    """Its words go away at the next look, and not when there is room for a call nobody makes."""
    async with learner(tmp_path) as one:
        await one.spends(CAP)
        await one.says()
        await one.rests()
        (task,) = await one.tasks()
        await one.world.engine.cancel(task.id, reason="the person said so")
        await one.later(LOOKS_AGAIN)
        assert await one.home.numbers() == (0, 0, 1, 0)
        assert one.errands._waiting == [] and one.model.requests == []


async def test_it_looks_at_the_month_every_hour_and_not_before(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.spends(CAP)
        looked: list[object] = []
        foresee = one.learn.weighs

        async def weighs(source: str) -> WorstCases | ErrorMetadata:
            looked.append(source)
            return await foresee(source)

        one.learn.weighs = weighs  # type: ignore[method-assign]
        await one.says()
        await one.rests()
        assert len(looked) == 1
        await one.later(LOOKS_AGAIN - S)
        assert len(looked) == 1
        await one.later(S)
        assert len(looked) == 2


async def test_a_race_for_the_last_place_is_not_one_of_the_three(tmp_path: Path) -> None:
    """The month filled up between the look and the reservation: the task is DENIED, which is the
    end of a task, and the source goes back to wait for the month with a task of its own."""
    async with learner(tmp_path) as one:
        reserve, taken = one.results.reserve, []

        async def reserves(*given: object) -> bool:
            if not taken:
                taken.append(True)
                await one.spends(CAP)
            return await reserve(*given)  # type: ignore[arg-type]

        one.results.reserve = reserves  # type: ignore[method-assign]
        await one.says()
        await one.rests()
        assert await one.states() == [DENIED, QUEUED]
        assert one.model.requests == []
        (waiting,) = one.errands._waiting
        assert (waiting.attempt, waiting.cut_off) == (2, 0)
        assert waiting.task == errand_id(MEMORY_LEARN, waiting.source, 2), "the second one of it"
        assert waiting.after == one.clock.now() + AGAIN_AFTER[0], "the first of the two"
        await one.later(AGAIN_AFTER[0])
        assert await one.states() == [DENIED, QUEUED], "it waits for the month like the others"

        one.model.has_no_network(2)
        one.model.says(answer(HERS))
        for by in (timedelta(days=5), *AGAIN_AFTER):
            await one.later(by)
        assert await one.states() == [DENIED, FAILED, FAILED, DONE]
        assert await one.home.numbers() == (1, 0, 0, 0)


async def test_a_call_nobody_can_bound_ends_saying_so(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        one.model.worst = ErrorMetadata(code="provider.unpriced", message="no price for it")
        await one.says()
        await one.rests()
        assert await one.states() == [DENIED], "and it does not begin again for ever"
        assert one.model.requests == []
        assert await one.home.numbers() == (0, 0, 1, 0)


async def test_a_plan_nobody_can_bound_leaves_no_room_to_keep(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.spends(CAP - COST)

        async def nobody() -> WorstCases | ErrorMetadata:
            return ErrorMetadata(code="provider.unpriced", message="no price for it")

        one.errands._a_plan = nobody
        await one.learns()
        assert await one.states() == [DONE]


# The connection that was never made ---------------------------------------------------------------


@pytest.mark.parametrize("code", [PROVIDER_UNREACHABLE, PROVIDER_TIMEOUT])
async def test_it_tries_after_one_minute_and_after_ten_and_then_it_is_lost(
    tmp_path: Path, code: str
) -> None:
    """Nobody answers, or nobody answers in time: a network that leads nowhere is the second."""
    async with learner(tmp_path) as one:
        one.model.has_no_network(3, code)
        source = await one.says()
        await one.rests()
        seen = [(len(one.model.requests), await one.states())]
        for by in (AGAIN_AFTER[0] - S, S, AGAIN_AFTER[1] - S):
            await one.later(by)
            seen.append((len(one.model.requests), await one.states()))
        assert seen == [
            (1, [FAILED, QUEUED]),
            (1, [FAILED, QUEUED]),
            (2, [FAILED, FAILED, QUEUED]),
            (2, [FAILED, FAILED, QUEUED]),
        ]
        assert await one.home.numbers() == (0, 1, 0, 0)
        await one.later(S)
        assert (len(one.model.requests), await one.states()) == (3, [FAILED] * 3)
        assert await one.home.numbers() == (0, 0, 1, 0)
        assert one.errands._waiting == []
        await one.later(timedelta(days=1))
        assert len(one.model.requests) == 3
        plans = [await one.repository.plan(task.id) for task in await one.tasks()]
        assert {plan.steps[0].arguments["source"] for plan in plans} == {source}


async def test_nothing_of_a_connection_that_was_never_made_is_paid(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        one.model.has_no_network(1)
        await one.says()
        await one.rests()
        _, held = await one.errands._spending.ledger(one.clock.now())
        assert (held.spent, held.reserved) == (0, 0)


async def test_when_another_call_goes_it_does_not_wait_for_its_minutes(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        one.model.has_no_network(1)
        await one.says()
        await one.rests()
        one.model.says(answer(proposed("Ama il mare.", "Amo il mare")))
        one.model.says(answer(HERS))
        await one.says("Amo il mare.")
        await one.rests()
        assert len(one.model.requests) == 3
        assert await one.home.numbers() == (2, 0, 0, 0)


async def test_who_waits_for_the_month_is_not_woken_by_a_call_that_went(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.spends(CAP)
        await one.says()
        await one.rests()
        (waiting,) = one.errands._waiting
        one.errands._a_call_went()
        assert waiting.after == one.clock.now() + LOOKS_AGAIN


@pytest.mark.parametrize("code", [PROVIDER_UNREACHABLE, PROVIDER_TIMEOUT])
async def test_a_call_that_may_have_arrived_is_not_made_again(tmp_path: Path, code: str) -> None:
    """The same code, and a connection that broke after the request had left."""
    async with learner(tmp_path) as one:
        one.model.fails(code, sent=True)
        await one.says()
        await one.rests()
        await one.later(timedelta(days=1))
        assert len(one.model.requests) == 1


# The clock ----------------------------------------------------------------------------------------


async def test_it_reads_the_clock_of_the_wall_again_every_minute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Mac that sleeps for two hours stops the seconds of a wait and not the hours: what was due
    in an hour goes a minute after it wakes."""
    async with learner(tmp_path) as one:
        monkeypatch.setattr(module, "_SLEEPS", 0.0)
        one.model.has_no_network(1)
        one.model.says(answer(HERS))
        await one.says()
        (waiting,) = one.errands._waiting
        await one.until("the one that found nobody has its minute", lambda: waiting.after)
        assert len(one.model.requests) == 1
        one.clock.advance(AGAIN_AFTER[0])
        await one.until("the second call has left", lambda: len(one.model.requests) == 2)
