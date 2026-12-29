"""The day the counted limit is false (M14.1d, ADR 0091): every call goes back to the window.

The limit rests on something the provider does not write, so ELA checks it on every outcome: the
input a ``STARTED`` record reserved against the one the call was billed for, the cache included. One
call over it and **every model** is weighed on its window again, which is ADR 0057 — from that
moment, after a restart, and in the months that follow, until a commit repairs the count and moves
:data:`~ela.ports.COUNTED_SINCE`. And what must **not** set it off is tested beside what must: a
defence that cannot fire is worse than none, and one that fires by itself takes the count away.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from ela.domain import (
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    ProviderUsage,
    StepId,
    WorstCase,
)
from ela.executive.executor import ASKED
from ela.executive.spending import Foresight, Overrun, SpendingGate
from ela.ports import COUNTED_SINCE, INPUT_MINUS_WEIGHED_MAX, STARTED_ID
from ela.testing.fakes import FakeClock, FakeExecutionResultStore
from tests.contracts.test_execution_result_store import OTHER, STARTED
from tests.executive.money import both
from tests.executive.support import OK, World
from tests.executive.test_executor_remote import answered
from tests.executive.test_spending_gate import a_world, handed
from tests.permissions.support import ECHO, NOTE

DAY = datetime(COUNTED_SINCE.year, COUNTED_SINCE.month, COUNTED_SINCE.day, tzinfo=UTC)
NOW = DAY + timedelta(days=2, hours=11)
COUNTED = WorstCase(
    amount=Decimal("0.01"), currency="USD", model="m", input_tokens=900, output_tokens=100
)
WINDOW = WorstCase(
    amount=Decimal("0.5"), currency="USD", model="m", input_tokens=9_900, output_tokens=100
)
CALL = both(COUNTED, WINDOW)
ANOTHER_MODEL = both(
    COUNTED.model_copy(update={"model": "another"}), WINDOW.model_copy(update={"model": "another"})
)
CAP = Decimal(5)


def reserved(
    number: int, *, at: datetime = NOW, worst: WorstCase | None = COUNTED
) -> ExecutionResult:
    return STARTED.model_copy(
        update={
            "id": ExecutionId(UUID(f"00000000-0000-4000-8000-0000000007{number:02d}")),
            "step_id": StepId(UUID(f"00000000-0000-4000-8000-0000000017{number:02d}")),
            "created_at": at,
            "worst_case": worst,
        }
    )


def used(tokens: int, *, cached: int | None = None, sent: bool = True) -> ProviderUsage:
    return ProviderUsage(
        input_tokens=tokens,
        output_tokens=5,
        cached_input_tokens=cached,
        cost=Decimal("0.002"),
        sent=sent,
    )


def closing(
    started: ExecutionResult,
    usage: ProviderUsage | None,
    *,
    at: datetime | None = None,
    output: dict[str, object] | None = None,
) -> ExecutionResult:
    return OTHER.model_copy(
        update={
            "id": ExecutionId(UUID(int=started.id.int + 0x1000000)),
            "step_id": started.step_id,
            "created_at": started.created_at + timedelta(seconds=3) if at is None else at,
            "usage": usage,
            "output": {} if output is None else output,
            "metadata": {STARTED_ID: str(started.id)},
        }
    )


async def opened(*rows: ExecutionResult, now: datetime = NOW) -> SpendingGate:
    """A gate of an ELA that has just started on these rows."""
    results = FakeExecutionResultStore()
    for row in rows:
        await results.add(row)
    gate = SpendingGate(results, CAP)
    await gate.at_start(now)
    return gate


# --------------------------------------------------------------------------------------
# The rule, on one outcome
# --------------------------------------------------------------------------------------


async def test_a_gate_that_read_no_overrun_reserves_what_was_counted() -> None:
    gate = await opened()

    assert gate.overrun is None and gate.window_said is None
    assert gate.choose(CALL) == COUNTED
    seen = await gate.foresee(CALL, NOW)
    assert isinstance(seen, Foresight) and seen.worst == COUNTED
    written = await gate.reserve(reserved(1, worst=None), CALL)
    assert isinstance(written, ExecutionResult) and written.worst_case == COUNTED


async def test_a_gate_that_has_not_read_the_history_yet_reserves_the_window() -> None:
    """§33: until ELA has looked, nobody knows whether the limit is false."""
    gate = SpendingGate(FakeExecutionResultStore(), CAP)
    assert gate.choose(CALL) == WINDOW
    assert gate.window_said is None, "nothing was found: there is nothing to say"


async def test_a_call_over_its_limit_brings_every_model_back_to_the_window() -> None:
    gate = await opened()
    started = reserved(1)

    outcome = closing(started, used(901))
    assert await gate.counted(outcome, NOW, started) == outcome, "the outcome is not touched"

    assert gate.overrun == Overrun(at=outcome.created_at, model="m", tokens=1)
    assert gate.choose(CALL) == WINDOW
    assert gate.choose(ANOTHER_MODEL) == ANOTHER_MODEL.window, "the formula is one"
    written = await gate.reserve(reserved(2, worst=None), CALL)
    assert isinstance(written, ExecutionResult) and written.worst_case == WINDOW


async def test_the_input_read_from_the_cache_counts() -> None:
    gate = await opened()
    started = reserved(1)

    await gate.counted(closing(started, used(880, cached=21)), NOW, started)

    assert gate.overrun is not None and gate.overrun.tokens == 1


@pytest.mark.parametrize(
    "usage",
    [used(900), used(880, cached=20), used(9_999, sent=False), None],
    ids=["exactly", "exactly-with-the-cache", "not-sent", "no-usage"],
)
async def test_what_is_not_over_the_limit_says_nothing(usage: ProviderUsage | None) -> None:
    gate = await opened()
    started = reserved(1)

    await gate.counted(closing(started, usage), NOW, started)

    assert gate.overrun is None


async def test_an_outcome_nothing_was_reserved_for_says_nothing() -> None:
    gate = await opened()
    free = reserved(1, worst=None)

    await gate.counted(closing(free, used(5_000)), NOW, free)
    await gate.counted(closing(free, used(5_000)), NOW, None)

    assert gate.overrun is None


async def test_a_call_of_before_the_day_of_the_count_is_not_looked_at() -> None:
    """The day is the one line a repair moves: what was before it is the count that was repaired."""
    before = reserved(1, at=DAY - timedelta(microseconds=1))
    first = reserved(2, at=DAY)

    live = await opened()
    await live.counted(closing(before, used(5_000)), NOW, before)
    assert live.overrun is None
    assert (await opened(before, closing(before, used(5_000)))).overrun is None

    await live.counted(closing(first, used(901)), NOW, first)
    assert live.overrun is not None, "the day itself is in"
    assert (await opened(first, closing(first, used(901)))).overrun == live.overrun


# --------------------------------------------------------------------------------------
# The fact is in the rows: a restart, and the months that follow
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("later", [timedelta(0), timedelta(days=40), timedelta(days=400)])
async def test_after_a_restart_the_fact_is_the_same(later: timedelta) -> None:
    """Criterion 2: also months later. What the running gate says is what a gate that starts on the
    same rows says — the day, the model, the tokens."""
    rows: list[ExecutionResult] = []
    live = await opened()
    for number, tokens in ((1, 500), (2, 950), (3, 2_000)):
        started = reserved(number, at=NOW + timedelta(minutes=number))
        outcome = closing(started, used(tokens))
        await live.counted(outcome, NOW, started)
        rows += [started, outcome]

    again = await opened(*rows, now=NOW + later)

    assert live.overrun == Overrun(at=rows[3].created_at, model="m", tokens=50), "the first one"
    assert again.overrun == live.overrun
    assert again.choose(CALL) == WINDOW


@pytest.mark.parametrize("after", [timedelta(days=40), timedelta(days=400)])
async def test_a_fact_of_a_later_month_is_read_at_the_start_too(after: timedelta) -> None:
    """The start reads every month from the day of the count to today, and not the first alone."""
    started = reserved(1, at=NOW + after)
    outcome = closing(started, used(950))

    gate = await opened(started, outcome, now=NOW + after + timedelta(days=1))

    assert gate.overrun == Overrun(at=outcome.created_at, model="m", tokens=50)


async def test_the_first_by_the_clock_is_the_fact_whatever_the_order_they_came_in() -> None:
    """A node delivers late: the order the outcomes are looked at is not the order of the rows."""
    early, late = reserved(1), reserved(2)
    first = closing(early, used(901), at=NOW + timedelta(minutes=1))
    second = closing(late, used(1_000), at=NOW + timedelta(minutes=2))

    live = await opened()
    await live.counted(second, NOW, late)
    await live.counted(first, NOW, early)

    assert live.overrun is not None and live.overrun.at == first.created_at
    assert (await opened(late, early, second, first)).overrun == live.overrun


async def test_a_reservation_still_open_says_nothing_at_the_start() -> None:
    assert (await opened(reserved(1))).overrun is None


async def test_what_the_gate_says_of_it_names_the_day_the_model_and_the_tokens() -> None:
    started = reserved(1)
    gate = await opened(started, closing(started, used(1_000), at=NOW))

    assert gate.window_said == (
        f"since {NOW.isoformat()} every call is weighed on the whole window of its model, because "
        "a call to m took 100 input tokens more than its counted limit (ela spend)"
    )


# --------------------------------------------------------------------------------------
# A session: call by call, and never the row
# --------------------------------------------------------------------------------------

SESSION = WorstCase(
    amount=Decimal("0.05"),
    currency="USD",
    model="m",
    input_tokens=9_900,
    output_tokens=100,
    per_call=True,
)


@pytest.mark.parametrize(
    ("output", "tokens"),
    [
        ({INPUT_MINUS_WEIGHED_MAX: 7}, 7),
        ({INPUT_MINUS_WEIGHED_MAX: 0}, None),
        ({INPUT_MINUS_WEIGHED_MAX: -900}, None),
        ({INPUT_MINUS_WEIGHED_MAX: None}, None),
        ({}, None),
    ],
    ids=["one-call-over", "exactly", "under", "no-call-known", "a-row-of-before"],
)
async def test_a_session_is_judged_by_its_calls_and_never_by_its_sum(
    output: dict[str, object], tokens: int | None
) -> None:
    """The ``STARTED`` of a session holds the input of one call, and its outcome the sum of all: a
    long session is over it with no call over its own (decision 54)."""
    started = reserved(1, worst=SESSION)
    outcome = closing(started, used(50_000), output=output)

    live = await opened()
    await live.counted(outcome, NOW, started)

    assert (None if live.overrun is None else live.overrun.tokens) == tokens
    assert (await opened(started, outcome)).overrun == live.overrun


# --------------------------------------------------------------------------------------
# On the road of a call: from the Core, from a node, with a yes already given
# --------------------------------------------------------------------------------------


async def spending(tokens: int = 10) -> tuple[World, SpendingGate]:
    """A world on the day of :data:`NOW` whose ``core.echo`` and ``workspace.write_note`` spend,
    and are billed for ``tokens`` of input."""
    results = FakeExecutionResultStore()
    gate = SpendingGate(results, CAP)
    await gate.at_start(NOW)
    w = a_world(
        cap=CAP, bound=CALL, usage=used(tokens), results=results, gate=gate, clock=FakeClock(NOW)
    )
    return w, gate


async def an_overrun(gate: SpendingGate) -> None:
    started = reserved(90, at=NOW)
    await gate.counted(closing(started, used(901)), NOW, started)


async def test_a_call_of_the_core_over_its_limit_is_seen_when_it_ends() -> None:
    w, gate = await spending(901)
    task, step = await w.running(ECHO.id, conditions=(OK,))

    await w.execute(task.id, step.id)
    second, again = await w.running(ECHO.id, conditions=(OK,))
    await w.execute(second.id, again.id)

    (first, _), (after, _) = (
        await w.results.for_step(task.id, step.id),
        await w.results.for_step(second.id, again.id),
    )
    assert gate.overrun is not None and gate.overrun.tokens == 1
    assert (first.worst_case, after.worst_case) == (COUNTED, WINDOW)


async def test_a_call_of_a_node_over_its_limit_is_seen_when_it_is_delivered() -> None:
    w, gate = await spending()
    step, remote, assignment = await handed(w)
    claimed = await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    assert claimed.worst_case == COUNTED

    await w.executor.deliver(assignment.id, remote.id, answered(usage=used(1_000)))  # type: ignore[attr-defined]

    assert gate.overrun is not None and gate.overrun.tokens == 100
    assert (await opened(*w.results._results.values())).overrun == gate.overrun  # noqa: SLF001


async def test_an_offer_nobody_took_is_reserved_again_on_the_window() -> None:
    w, gate = await spending()
    step, remote, assignment = await handed(w)
    await an_overrun(gate)

    claimed = await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    assert claimed.worst_case == WINDOW


async def test_an_order_already_taken_keeps_its_own() -> None:
    w, gate = await spending()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    await an_overrun(gate)

    await w.executor.deliver(assignment.id, remote.id, answered(usage=used(500)))  # type: ignore[attr-defined]

    started, outcome = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert started.worst_case == COUNTED and outcome.status is ExecutionStatus.SUCCEEDED


async def test_a_yes_already_given_is_good_and_the_gate_looks_again() -> None:
    """The numbers of the question were that instant's (ADR 0057 §6): after the yes the call is
    reserved on the window, and it runs if the month has room for it."""
    w, gate = await spending()
    task, step = await w.running(NOTE.id, requires_authorization=True, conditions=(OK,))
    asked = await w.execute(task.id, step.id)
    assert asked.approval is not None
    assert "0.01 USD, m, up to 900 tokens in" in str(asked.approval.metadata[ASKED])
    await an_overrun(gate)
    await w.engine.approve(task.id, await w.answered(asked.approval))
    await w.engine.start(task.id)

    await w.execute(task.id, step.id)

    started, outcome = await w.results.for_step(task.id, step.id)
    assert started.worst_case == WINDOW and outcome.status is ExecutionStatus.SUCCEEDED


async def test_the_amount_of_a_question_is_the_one_the_gate_would_reserve() -> None:
    w, gate = await spending()
    await an_overrun(gate)
    task, step = await w.running(NOTE.id, requires_authorization=True, conditions=(OK,))

    asked = await w.execute(task.id, step.id)

    assert asked.approval is not None
    assert "0.5 USD, m, up to 9900 tokens in" in str(asked.approval.metadata[ASKED])
