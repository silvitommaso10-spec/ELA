"""A guided session weighed call by call on its own bodies (M14.1d, ADR 0091).

What the budget of a session has to know beyond ADR 0060: the output its calls have already
written, because the thinking among it comes back as a summary and is billed at its full length;
and how far the input of each call was from the one it was weighed with, which is what says that
the counted limit is false. Numbers only, and the biggest of them goes into the result.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from ela.domain import Admission, ProviderUsage, WorstCase
from ela.executive.spending import BudgetRefusal, SessionBudget, SpendingGate
from ela.testing.fakes import FakeClock, FakeExecutionResultStore
from tests.executive.money import ON_THE_WINDOW, both
from tests.executive.test_session_budget import TOOLS, call, reservation

COUNTED = WorstCase(
    amount=Decimal("0.001"), currency="USD", model="m", input_tokens=700, output_tokens=100
)
WINDOW = WorstCase(
    amount=Decimal("0.03"), currency="USD", model="m", input_tokens=9_900, output_tokens=100
)


def budget() -> SessionBudget:
    opened = SessionBudget(reservation("0.05"), TOOLS)
    assert opened.start(sorted(TOOLS)) is None
    return opened


def admitted(opened: SessionBudget, worst: WorstCase = COUNTED) -> Admission:
    let_out = opened.admit(call(max_tokens=100), worst, None)
    assert not isinstance(let_out, BudgetRefusal), let_out
    return let_out


def used(
    tokens: int, out: int = 20, *, cached: int | None = None, cost: str | None = "0.0004"
) -> ProviderUsage:
    return ProviderUsage(
        input_tokens=tokens,
        output_tokens=out,
        cached_input_tokens=cached,
        cost=None if cost is None else Decimal(cost),
    )


def test_an_admission_carries_the_input_the_call_was_weighed_with() -> None:
    assert admitted(budget()).input_tokens == 700


def test_what_a_session_has_written_is_the_output_of_its_calls() -> None:
    opened = budget()
    assert opened.spoken == 0
    for out in (20, 35):
        opened.settle(admitted(opened), used(500, out))

    assert opened.spoken == 55


@pytest.mark.parametrize(
    ("usage", "spoken"),
    [
        (None, 100),
        (used(500, 20, cost=None), 100),
        (ProviderUsage(input_tokens=0, output_tokens=0, sent=False), 0),
        (used(0, 0, cost="0"), 0),
    ],
    ids=["unknown", "no-cost", "not-sent", "turned-down"],
)
def test_a_call_nobody_knows_the_end_of_counts_its_max_tokens(
    usage: ProviderUsage | None, spoken: int
) -> None:
    opened = budget()
    in_flight = admitted(opened)
    assert opened.spoken == 100, "in flight: it may write all of them"

    opened.settle(in_flight, usage)

    assert opened.spoken == spoken


def test_the_biggest_distance_from_the_limit_is_the_session_s() -> None:
    opened = budget()
    assert opened.input_minus_weighed_max is None, "no call, no number"
    for usage in (used(500), used(680, cached=15), None):
        opened.settle(admitted(opened), usage)

    assert opened.input_minus_weighed_max == -5
    assert not opened.over


def test_a_session_whose_calls_together_pass_the_limit_is_not_over_it() -> None:
    """Decision 54: 1,400 tokens in all, against a limit of 700 a call and 1,000 in the
    ``STARTED``."""
    opened = budget()
    for _ in range(2):
        opened.settle(admitted(opened), used(700))
    opened.close()

    assert opened.usage().input_tokens == 1_400 > opened.reservation.input_tokens
    assert opened.input_minus_weighed_max == 0 and not opened.over


def test_one_call_over_its_own_limit_is_over_it() -> None:
    opened = budget()
    opened.settle(admitted(opened), used(400))
    opened.settle(admitted(opened), used(690, cached=11))

    assert opened.input_minus_weighed_max == 1 and opened.over


async def test_from_there_the_session_is_weighed_on_the_window() -> None:
    """Before its outcome is written: the gate learns it with the row, the session at once."""
    gate = SpendingGate(FakeExecutionResultStore(), Decimal(5))
    await gate.at_start(FakeClock().now())
    opened = budget()
    assert gate.choose(both(COUNTED, WINDOW), over=opened.over) == (COUNTED, None)

    opened.settle(admitted(opened), used(701))

    assert gate.choose(both(COUNTED, WINDOW), over=opened.over) == (
        WINDOW,
        f"{ON_THE_WINDOW}an earlier call of this session took more input tokens than it was "
        "weighed at",
    )
    assert gate.overrun is None


async def test_a_call_over_the_window_it_was_weighed_on_is_not_said_to_have_been_counted() -> None:
    """The provider takes an input and a ``max_tokens`` that together pass the window (M14.1): a
    call nobody counted may be billed for more than the window left it."""
    gate = SpendingGate(FakeExecutionResultStore(), Decimal(5))
    await gate.at_start(FakeClock().now())
    opened = budget()
    opened.settle(admitted(opened, WINDOW), used(WINDOW.input_tokens + 1))

    worst, why = gate.choose(both(COUNTED, WINDOW), over=opened.over)

    assert worst == WINDOW and why is not None
    assert "than it was weighed at" in why and "counted" not in why
