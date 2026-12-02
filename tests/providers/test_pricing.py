"""The cost estimate (ADR 0020 §6, ADR 0057): Decimal money, ``None`` where the price is unknown,
and the worst case a cap reserves before a call (M14.1)."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

import pytest

from ela.providers.anthropic import pricing
from ela.providers.anthropic.models import (
    HAIKU_5_5,
    MODELS,
    OPUS_5_5,
    SONNET_5_5,
    Model,
    model_for_hint,
)
from ela.providers.anthropic.pricing import (
    CURRENCY,
    PRICES,
    TIERS,
    Price,
    estimate_cost,
    worst_cost,
)
from tests.domain.examples import HAIKU_4_5_ID


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        # 1000 input + 400 output, priced per million: e.g. (1000×$4 + 400×$20) / 1_000_000.
        (OPUS_5_5, Decimal("0.012")),
        (SONNET_5_5, Decimal("0.006")),
        (HAIKU_5_5, Decimal("0.0003")),
    ],
)
def test_a_thousand_in_and_four_hundred_out(model: str, expected: Decimal) -> None:
    cost = estimate_cost(model, input_tokens=1_000, output_tokens=400, cached_input_tokens=None)
    assert cost == expected


def test_cached_input_is_billed_at_its_own_rate() -> None:
    """A cached token of Sonnet 5.5 is a twentieth of an input token (the page of 2026-10-08,
    M14.6); adding the two would overcharge the cache."""
    full = estimate_cost(SONNET_5_5, input_tokens=1_000, output_tokens=0, cached_input_tokens=None)
    cached = estimate_cost(SONNET_5_5, input_tokens=0, output_tokens=0, cached_input_tokens=1_000)
    assert full == Decimal("0.002")
    assert cached == Decimal("0.0001")


def test_no_tokens_costs_nothing_on_a_known_model() -> None:
    assert estimate_cost(SONNET_5_5, input_tokens=0, output_tokens=0, cached_input_tokens=0) == 0


def test_an_unknown_model_has_no_price_and_no_zero() -> None:
    """``0`` would be summed into a total as if the call were free; ``None`` says: unknown."""
    assert estimate_cost("gpt-4", input_tokens=10, output_tokens=10, cached_input_tokens=0) is None


def test_a_small_call_is_not_rounded_down_to_free() -> None:
    cost = estimate_cost(HAIKU_5_5, input_tokens=3, output_tokens=1, cached_input_tokens=None)
    assert cost is not None and cost > 0


def test_money_is_decimal_not_float() -> None:
    for price in PRICES.values():
        assert isinstance(price.input, Decimal)
        assert isinstance(price.output, Decimal)
        assert isinstance(price.cache_read, Decimal)


def test_the_id_of_haiku_4_5_the_world_still_holds_names_no_model_of_the_list() -> None:
    """M14.6b (decision 5): out of ``MODELS`` and ``PRICES``, and no tombstone — the id a real
    database and a real ``.env`` may still hold is a hint that names nothing, like any other."""
    assert HAIKU_4_5_ID not in MODELS
    assert HAIKU_4_5_ID not in PRICES
    assert model_for_hint(HAIKU_4_5_ID) is None


def outside_the_list(
    prices: Mapping[str, object], models: Mapping[str, object], tiers: Mapping[str, object]
) -> set[str]:
    """What breaks the closed world of the price list (M14.1c): a model without a price, a price
    without a model, a tier without a price."""
    return (set(models) ^ set(prices)) | (set(tiers) - set(prices))


def test_every_model_ela_uses_has_a_price() -> None:
    """R2 of M14.1c: with the branch of a model with no price gone, the fail-safe stands on this —
    and on a ``Model`` born only in ``models.py`` (architecture rule)."""
    assert set(PRICES) == set(MODELS)
    assert outside_the_list(PRICES, MODELS, TIERS) == set()
    assert CURRENCY == "USD"


def test_a_price_list_that_is_not_the_list_of_the_models_is_seen() -> None:
    """R5, the negative case of R2, on lists built here: one model more, one less, a tier more."""
    assert outside_the_list(PRICES, {**MODELS, "claude-x": None}, TIERS) == {"claude-x"}
    assert outside_the_list({**PRICES, "claude-x": None}, MODELS, TIERS) == {"claude-x"}
    fewer = {name: price for name, price in PRICES.items() if name != OPUS_5_5}
    assert outside_the_list(fewer, MODELS, TIERS) == {OPUS_5_5}
    assert outside_the_list(PRICES, MODELS, {**TIERS, "claude-x": ()}) == {"claude-x"}


def test_the_worst_case_of_every_model_is_an_amount() -> None:
    """R3 of M14.1c: for every model of the list, with its own output ceiling."""
    for model in MODELS.values():
        worst = worst_cost(model, output_tokens=model.max_output_tokens)
        assert isinstance(worst, Decimal) and worst >= 0, model.id


def test_the_cache_read_rate_is_a_twentieth_on_the_5_5_models_and_a_tenth_on_haiku() -> None:
    """The pricing page of 2026-10-08 (M14.6): Opus 5.5 and Sonnet 5.5 read their cache at 0.05×,
    both tiers of Haiku 5.5 at 0.1×."""
    assert PRICES[OPUS_5_5].cache_read == PRICES[OPUS_5_5].input / 20
    assert PRICES[SONNET_5_5].cache_read == PRICES[SONNET_5_5].input / 10 / 2
    for price in (PRICES[HAIKU_5_5], *(tier for _, tier in TIERS[HAIKU_5_5])):
        assert price.cache_read == price.input / 10


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        # (window − 4096) × input + 4096 × output, per million: the numbers of ADR 0067 §2, at the
        # tier the window reaches.
        (OPUS_5_5, Decimal("4.065536")),
        (SONNET_5_5, Decimal("2.032768")),
        (HAIKU_5_5, Decimal("0.508192")),
    ],
)
def test_the_worst_case_fills_the_window_with_input_and_the_budget_with_output(
    model: str, expected: Decimal
) -> None:
    assert worst_cost(MODELS[model], output_tokens=4_096) == expected


def test_the_worst_case_is_never_below_a_call_that_fits_the_window() -> None:
    """Any split of the window under the budget costs no more than the worst case: the bound holds
    because an output token costs more than an input one."""
    model = MODELS[HAIKU_5_5]
    worst = worst_cost(model, output_tokens=4_096)
    assert worst is not None
    for output in (0, 1, 2_048, 4_096):
        cost = estimate_cost(
            HAIKU_5_5,
            input_tokens=model.context_window - output,
            output_tokens=output,
            cached_input_tokens=None,
        )
        assert cost is not None and cost <= worst


def test_a_model_with_no_price_has_no_worst_case() -> None:
    """``None`` is not ``0``: with a cap, a call nobody can bound is a call that is not made."""
    unknown = Model("gpt-4", max_output_tokens=4_096, context_window=8_192)
    assert worst_cost(unknown, output_tokens=1_000) is None


def test_the_worst_case_is_rounded_up(monkeypatch: pytest.MonkeyPatch) -> None:
    """A bound rounded down is not a bound: what lies beyond the eighth decimal goes up.

    Today's prices never reach the ninth decimal, so the price that does is the test's own — on a
    model of the list, Opus 5.5, which has no tiers (M14.6b: no ``Model`` of the test's own). Its
    window at that price is 0.000000333 USD, and up is 0.00000034."""
    third = Price(Decimal("0.000000333"), Decimal("0.000000333"), Decimal("0"))
    monkeypatch.setattr(pricing, "PRICES", {OPUS_5_5: third})
    assert worst_cost(MODELS[OPUS_5_5], output_tokens=1) == Decimal("0.00000034")
