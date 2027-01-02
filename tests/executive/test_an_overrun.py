"""The day a call takes more than it was weighed at (M14.1d, ADR 0091): all go back to the window.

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
from ela.executive.spending import (
    CAP_VARIABLE,
    Foresight,
    Overrun,
    Refusal,
    SpendingCode,
    SpendingGate,
)
from ela.ports import COUNTED_SINCE, INPUT_MINUS_WEIGHED_MAX, STARTED_ID
from ela.testing.fakes import FakeClock, FakeExecutionResultStore
from tests.contracts.test_execution_result_store import OTHER, STARTED
from tests.executive.money import NOT_COUNTED, ON_THE_WINDOW, both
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
    assert gate.choose(CALL) == (COUNTED, None)
    seen = await gate.foresee(CALL, NOW)
    assert isinstance(seen, Foresight) and seen.worst == COUNTED
    written = await gate.reserve(reserved(1, worst=None), CALL)
    assert isinstance(written, ExecutionResult) and written.worst_case == COUNTED


async def test_a_gate_that_has_not_read_the_history_yet_reserves_the_window() -> None:
    """§33: until ELA has looked, nobody knows whether the limit is false."""
    gate = SpendingGate(FakeExecutionResultStore(), CAP)
    assert gate.choose(CALL) == (
        WINDOW,
        f"{ON_THE_WINDOW}ELA has not read yet whether a call took more input tokens than it was "
        "weighed at",
    )
    assert gate.window_said is None, "nothing was found: there is nothing to say"


async def test_a_call_over_its_limit_brings_every_model_back_to_the_window() -> None:
    gate = await opened()
    started = reserved(1)

    outcome = closing(started, used(901))
    assert await gate.counted(outcome, NOW, started) == outcome, "the outcome is not touched"

    assert gate.overrun == Overrun(at=outcome.created_at, model="m", tokens=1)
    assert gate.choose(CALL) == (WINDOW, gate.window_said)
    assert gate.choose(ANOTHER_MODEL) == (ANOTHER_MODEL.window, gate.window_said), "one formula"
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
    assert again.choose(CALL) == (WINDOW, again.window_said)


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
        "a call to m took 100 input tokens more than it was weighed at (ela spend)"
    )


async def test_a_call_over_the_window_it_was_weighed_on_is_not_said_to_have_been_counted() -> None:
    """The provider takes an input and a ``max_tokens`` that together pass the window (M14.1): a
    call nobody counted brings every model back as well, and the sentence holds for it too."""
    started = reserved(1, worst=WINDOW)
    gate = await opened(started, closing(started, used(WINDOW.input_tokens + 12), at=NOW))

    worst, why = gate.choose(CALL)

    assert gate.overrun == Overrun(at=NOW, model="m", tokens=12)
    assert worst == WINDOW and why is not None
    assert why.endswith("a call to m took 12 input tokens more than it was weighed at (ela spend)")
    assert "counted" not in why


# --------------------------------------------------------------------------------------
# One answer: the amount, and why it is the window (M14.1e)
# --------------------------------------------------------------------------------------

OVER = "an earlier call of this session took more input tokens than it was weighed at"
UNREAD = "ELA has not read yet whether a call took more input tokens than it was weighed at"
UNSAID = "whoever weighed it did not say why"


async def test_a_call_whose_two_amounts_are_one_says_what_who_weighed_it_says() -> None:
    gate = await opened()
    assert gate.choose(both(WINDOW, WINDOW, 'ELA does not know the beta "zz"')) == (
        WINDOW,
        f'{ON_THE_WINDOW}ELA does not know the beta "zz"',
    )


@pytest.mark.parametrize("said", [None, ""], ids=["no-word", "an-empty-one"])
async def test_the_silence_of_whoever_weighed_the_call_is_said(said: str | None) -> None:
    """§33, and it is no provider of today's: the default of ``uncounted`` is not a silence."""
    gate = await opened()
    assert gate.choose(both(WINDOW, WINDOW, said)) == (WINDOW, f"{ON_THE_WINDOW}{UNSAID}")


async def test_a_call_that_was_counted_has_no_reason_even_if_somebody_gave_one() -> None:
    gate = await opened()
    assert gate.choose(both(COUNTED, WINDOW, NOT_COUNTED)) == (COUNTED, None)


async def test_the_gate_names_one_case_the_first_that_holds() -> None:
    """All of them at once, and then one less at a time: what the gate knows of its own comes
    before what is wrong with the call."""
    unread = SpendingGate(FakeExecutionResultStore(), CAP)
    await an_overrun(unread)
    call = both(WINDOW, WINDOW, NOT_COUNTED)

    assert unread.choose(call, over=True) == (WINDOW, unread.window_said)
    unread = SpendingGate(FakeExecutionResultStore(), CAP)
    assert unread.choose(call, over=True) == (WINDOW, f"{ON_THE_WINDOW}{OVER}")
    assert unread.choose(call) == (WINDOW, f"{ON_THE_WINDOW}{UNREAD}")
    gate = await opened()
    assert gate.choose(call, over=True) == (WINDOW, f"{ON_THE_WINDOW}{OVER}")
    assert gate.choose(call) == (WINDOW, f"{ON_THE_WINDOW}{NOT_COUNTED}")


async def test_the_reservation_of_a_whole_session_never_has_a_reason() -> None:
    """It is the most the person who said yes lets it spend, and not a window: «because ELA does
    not know…», or «since … every call is weighed…», would be false of it, in every case."""
    unread = SpendingGate(FakeExecutionResultStore(), CAP)
    overrun = await opened()
    await an_overrun(overrun)

    for gate in (await opened(), unread, overrun):
        for over in (False, True):
            for said in (None, NOT_COUNTED):
                assert gate.choose(both(SESSION, SESSION, said), over=over) == (SESSION, None)


async def test_what_the_gate_chose_says_why_where_the_cap_refuses_it() -> None:
    """Before the question, and where the ``STARTED`` is written: the same gate, the same words
    (decision 13) — and none for a call that was counted, which is only dear."""
    for call, more in (
        (both(WINDOW, WINDOW, NOT_COUNTED), f"; {ON_THE_WINDOW}{NOT_COUNTED}"),
        (both(WINDOW, WINDOW.model_copy(update={"amount": Decimal(9)})), ""),
        (both(SESSION.model_copy(update={"amount": WINDOW.amount})), ""),
    ):
        gate = SpendingGate(FakeExecutionResultStore(), Decimal("0.1"))
        await gate.at_start(NOW)
        said = (
            "the monthly cap would be crossed: spent 0 + reserved 0 + this call's worst case 0.5 "
            f"> cap 0.1 USD ({CAP_VARIABLE}, 2026-12){more}"
        )
        seen = await gate.foresee(call, NOW)
        written = await gate.reserve(reserved(1, worst=None), call)
        assert isinstance(seen, Refusal) and isinstance(written, Refusal)
        assert seen.reason == written.reason == said
        assert seen.code is written.code is SpendingCode.OVER_CAP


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
