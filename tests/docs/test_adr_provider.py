"""The tables of ADR 0020, as ADR 0057 revised them, and ``ela.providers`` say the same thing.

Four tables, four row shapes, so none is mistaken for another: §3 (the settings and their
defaults), §4 (the models, their limits and their prices), §5 (``model_hint`` -> model) and §7
(the SDK exceptions mapped onto ELA's error vocabulary). Prices and model limits are facts read
from a vendor's documentation on a given day: what this test can hold is that the document and
the code never drift apart, and the date in the ADR says when a human last checked the world.

**Since M14.1 three of them are ADR 0057's** (§3 and §10 there): the models 5.5 with their prices
and the date of the price list, the profiles, and the fifteen codes. An ADR is not rewritten, so
ADR 0020 keeps its tables as they were, and what the code answers to is the later one. The
settings, the backoff and the sentences that did not change are still read from ADR 0020.

**Since M14.6 the price list is ADR 0061's** (§1 there): Haiku 5.5 with its two tiers, the cache
of Sonnet 5.5, the profiles and the date. The codes and the default stay ADR 0057's.

**Since M14.6b it is ADR 0067's** (§1 there): the three models without Haiku 4.5, four rows, the
profiles, and the day a person read the pages again.

**Since M14.8 it is ADR 0086's** (§1 there): Opus 5.6 and Sonnet 5.6 in the place of the two 5.5,
the profiles, the day, and the sentence of the default model. The column ``effort`` no longer says
«sì»: it holds the level ELA chose, and it is read against the model and against the body of a call
that writes none. A model that does not take ``effort`` has no word there, and would want back the
refusal M14.6b took out.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

import ela.ports
import ela.tools
import ela.tools.model
from ela.ports import (
    PROVIDER_AUTHENTICATION_ERROR,
    PROVIDER_BAD_REQUEST,
    PROVIDER_ERROR_CODES,
    PROVIDER_MALFORMED_RESPONSE,
    PROVIDER_NO_OUTPUT,
    PROVIDER_RATE_LIMITED,
    PROVIDER_REFUSAL,
    PROVIDER_REJECTED,
    PROVIDER_SERVER_ERROR,
    PROVIDER_SPEND_LIMIT,
    PROVIDER_TIMEOUT,
    PROVIDER_UNAVAILABLE,
    PROVIDER_UNKNOWN_MODEL,
    PROVIDER_UNKNOWN_MODEL_HINT,
    PROVIDER_UNREACHABLE,
    PROVIDER_UNSUPPORTED_PARAMETER,
)
from ela.providers.anthropic.models import DEFAULT_MODEL, MODELS, PROFILES, model_for_hint
from ela.providers.anthropic.payload import build_payload
from ela.providers.anthropic.pricing import PRICES, TIERS
from ela.providers.anthropic.provider import BACKOFF_BASE_SECONDS, BACKOFF_CAP_SECONDS
from ela.providers.anthropic.settings import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT_SECONDS,
    AnthropicSettings,
)
from ela.tombstones import (
    RETIRED_SETTINGS,
)
from tests.providers.support import request

ADR_PATH = Path(__file__).resolve().parents[2] / "docs" / "adr" / "0020-provider-anthropic.md"
SPENDING_PATH = ADR_PATH.with_name("0057-spending-cap.md")
PRICELIST_PATH = ADR_PATH.with_name("0086-opus-5-6-and-sonnet-5-6.md")
PROFILES_HEADING = "#### I profili"
MODEL_ROW = re.compile(
    r"^\| Claude [\w.\s]+ \| `([\w.-]+)` \| \S+ \| (\d+) \| (—|fino a \d+|oltre \d+) "
    r"\| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| (\w+) \|$"
)
"""A row of the price list of ADR 0086, in the form of ADR 0061: a model and a tier — ``—`` for a
model with one price, ``fino a N`` and ``oltre N`` for the two tiers of a model priced by the length
of the prompt —, and the level of ``effort`` ELA chose for it, whatever word is written there."""
HINT_ROW = re.compile(r"^\| ((?:`\w+`(?:, )?)+) \| `([\w.-]+)` \|$")
ERROR_ROW = re.compile(r"^\| (.+) \| (.+) \| `(provider\.\w+)` \| (\*\*sì\*\*|no) \|$")
SETTING_ROW = re.compile(r"^\| `(ELA_\w+)` \| (.+) \| `?([\w.-]+)`? \| (.+) \|$")
CHECKED_ON = re.compile(r"^- \*\*Listino verificato il:\*\* (\d{4}-\d{2}-\d{2})")
MAX_PRICE_AGE_DAYS = 30
"""Thirty days since M14.1 (review decision 9; it was six months): the price is no longer a piece
of information but the number the spending gate decides with. Prices are a fact about the world,
and no test can watch the world: what the gate can do is refuse to let the last human check drift
out of sight (review of M7.1)."""
NAME = re.compile(r"`(\w+)`")
ABSENT = "assente"
"""How the §3 table writes a variable that has no default: the key is one of them."""


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def spending_text() -> str:
    """ADR 0057, where the codes are today (M14.1)."""
    return SPENDING_PATH.read_text(encoding="utf-8")


def pricelist_text() -> str:
    """ADR 0086, where the models, the prices, the profiles, the default and the date are today
    (M14.8)."""
    return PRICELIST_PATH.read_text(encoding="utf-8")


def profiles_section() -> str:
    """ADR 0086's table of the profiles, alone: its row shape is also the shape of a column an
    earlier ADR adds, so the hints are read under their heading and nowhere else."""
    text = pricelist_text()
    start = text.index(PROFILES_HEADING)
    end = text.find("\n#", start + 1)
    return text[start:end]


# ----------------------------------------------------------------------------------------
# §4 — the models and their prices
# ----------------------------------------------------------------------------------------


def _amount(text: str) -> Decimal:
    return Decimal(text.replace(",", "."))


def documented_models(
    text: str,
) -> dict[str, tuple[int, set[str], list[tuple[str, Decimal, Decimal, Decimal]]]]:
    """model → (max output, the levels of effort of its rows, its tiers as (tier, input, output,
    cache read)). A set of levels, so that two rows of one model that disagree are seen."""
    rows: dict[str, tuple[int, set[str], list[tuple[str, Decimal, Decimal, Decimal]]]] = {}
    for line in text.splitlines():
        match = MODEL_ROW.match(line)
        if match is None:
            continue
        model_id = match.group(1)
        tier = (
            match.group(3),
            _amount(match.group(4)),
            _amount(match.group(5)),
            _amount(match.group(6)),
        )
        _, efforts, tiers = rows.setdefault(model_id, (int(match.group(2)), set(), []))
        efforts.add(match.group(7))
        tiers.append(tier)
    assert rows, "ADR 0086 must contain the model table"
    return rows


def test_the_model_table_matches_the_code() -> None:
    rows = documented_models(pricelist_text())
    assert set(rows) == set(MODELS) == set(PRICES)
    for model_id, (max_output, _, tiers) in rows.items():
        assert MODELS[model_id].max_output_tokens == max_output
        base, *above = tiers
        assert base[0] in {"—"} | {f"fino a {bound}" for bound, _ in TIERS.get(model_id, ())}
        assert (PRICES[model_id].input, PRICES[model_id].output, PRICES[model_id].cache_read) == (
            base[1],
            base[2],
            base[3],
        )
        assert [
            (f"oltre {bound}", price.input, price.output, price.cache_read)
            for bound, price in TIERS.get(model_id, ())
        ] == above


def effort_problem(text: str) -> str | None:
    """Which row of the table does not hold the level its model has and sends, or ``None``."""
    for model_id, (_, efforts, _) in documented_models(text).items():
        model = MODELS[model_id]
        sent = build_payload(request(), model, 1)["output_config"]
        if efforts != {model.effort} or sent != {"effort": model.effort}:
            return (
                f"ADR 0086 §1 says {sorted(efforts)} for {model_id}, whose effort is "
                f"{model.effort!r}, and a call that writes none sends {sent}"
            )
    return None


def test_the_column_effort_is_what_the_model_has_and_what_a_call_sends() -> None:
    """M14.8, decision 13: the level is ELA's choice, written in three places — the ADR, the model
    and the body of a call whose step writes none — and the three are one."""
    text = pricelist_text()
    assert effort_problem(text) is None

    row = next(line for line in text.splitlines() if line.startswith("| Claude Sonnet 5.6 |"))
    for written in ("high", "sì", "no"):
        said = effort_problem(text.replace(row, row.replace("| medium |", f"| {written} |")))
        assert said is not None and said.startswith(f"ADR 0086 §1 says ['{written}'] for claude-s")

    second = next(line for line in text.splitlines() if "| oltre 100000 |" in line)
    said = effort_problem(text.replace(second, second.replace("| medium |", "| low |")))
    assert said is not None and "['low', 'medium'] for claude-haiku-5-5" in said


def documented_price_check(text: str) -> date:
    match = next(
        (CHECKED_ON.match(line) for line in text.splitlines() if CHECKED_ON.match(line)), None
    )
    assert match is not None, "ADR 0086 §1 must say when the prices were last checked"
    return date.fromisoformat(match.group(1))


def price_check_problem(checked: date, today: date) -> str | None:
    """Why this price check is not good enough, or ``None`` if it is (review of M7.1)."""
    if checked > today:
        return f"ADR 0086 §1 says the prices were checked on {checked}, which is in the future"
    age = (today - checked).days
    if age > MAX_PRICE_AGE_DAYS:
        return (
            f"the Anthropic prices in ADR 0086 §1 were last checked {age} days ago ({checked}). "
            "Re-verify them on platform.claude.com/docs/en/about-claude/pricing, update the table "
            "and ela/providers/anthropic/pricing.py if they changed, then update the date there."
        )
    return None


def test_the_prices_have_been_checked_recently() -> None:
    """The one thing no test can verify is whether the world still agrees with the table.

    So the gate holds the *reminder* instead: when the last human check is older than thirty days,
    this fails and says what to do. A constraint that lives in someone's memory has already
    expired.
    """
    assert price_check_problem(documented_price_check(pricelist_text()), date.today()) is None


def test_an_old_or_impossible_price_check_is_detected() -> None:
    """The negative case of the gate above, without waiting thirty days for it."""
    today = date(2027, 1, 1)
    fresh = today - timedelta(days=MAX_PRICE_AGE_DAYS)
    assert price_check_problem(fresh, today) is None

    stale = price_check_problem(fresh - timedelta(days=1), today)
    assert stale is not None
    assert "platform.claude.com" in stale
    assert str(MAX_PRICE_AGE_DAYS + 1) in stale

    ahead = price_check_problem(today + timedelta(days=1), today)
    assert ahead is not None and "in the future" in ahead

    with pytest.raises(AssertionError, match="when the prices were last checked"):
        documented_price_check("# 0061. Un ADR senza data\n")


def test_the_cache_read_rate_of_the_adr_is_the_code_s_model_by_model() -> None:
    """The ADR states the rule in words; the code states it in numbers, model by model. ADR 0020 §6
    said a tenth on all three; ADR 0057 §3 gave Opus a twentieth; the page of 2026-10-08 gives
    Sonnet 5.5 a twentieth too (ADR 0061); since M14.6b the sentence has no Haiku 4.5 (ADR 0067),
    and since M14.8 the two at a twentieth are the 5.6 (ADR 0086)."""
    assert "il 5% dell'input su Opus 5.6 e Sonnet 5.6, il 10% su Haiku 5.5" in pricelist_text()
    twentieth = {"claude-opus-5-6", "claude-sonnet-5-6"}
    for model_id, price in PRICES.items():
        share = 20 if model_id in twentieth else 10
        assert price.cache_read == price.input / share, model_id
        for _, tier in TIERS.get(model_id, ()):
            assert tier.cache_read == tier.input / share, model_id


def test_the_expensive_model_is_not_the_default() -> None:
    """The decision of §4, in the code: what starts by itself is the balanced profile.

    Since M7.3 that default is a constant and not a setting (ADR 0022 §8): what it answers is a
    request that names no profile, and the router names one on every call it makes. The sentence is
    ADR 0086's since M14.8, and the one of ADR 0057 §3 is the history of 2026-10-06."""
    today = " ".join(pricelist_text().split())
    assert "Il default è `claude-sonnet-5-6`, non il modello più potente" in today
    assert DEFAULT_MODEL == "claude-sonnet-5-6"
    model = model_for_hint(None)
    assert model is not None and model.id == DEFAULT_MODEL


def test_the_model_the_adr_leaves_out_is_not_in_the_code() -> None:
    assert "`claude-fable-5-1` resta fuori" in adr_text()
    assert "claude-fable-5-1" not in MODELS


# ----------------------------------------------------------------------------------------
# §5 — model_hint -> model
# ----------------------------------------------------------------------------------------


def documented_hints(text: str) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in text.splitlines():
        match = HINT_ROW.match(line)
        if match is not None:
            for hint in NAME.findall(match.group(1)):
                rows[hint] = match.group(2)
    assert rows, "ADR 0020 §5 must contain the hint table"
    return rows


def test_the_hint_table_matches_the_code() -> None:
    rows = documented_hints(profiles_section())
    assert rows == dict(PROFILES)
    for hint, model_id in rows.items():
        model = model_for_hint(hint)
        assert model is not None and model.id == model_id


def test_an_unmapped_hint_is_an_error_and_not_the_default() -> None:
    assert "`provider.unknown_model_hint`, **nessuna chiamata**" in adr_text()
    assert model_for_hint("telepathy") is None


# ----------------------------------------------------------------------------------------
# §7 — the error vocabulary
# ----------------------------------------------------------------------------------------


def documented_errors(text: str) -> dict[str, bool]:
    rows = {
        match.group(3): match.group(4) == "**sì**"
        for line in text.splitlines()
        if (match := ERROR_ROW.match(line)) is not None
    }
    assert rows, "ADR 0020 §7 must contain the error table"
    return rows


def test_the_error_table_is_exactly_the_vocabulary_of_the_port() -> None:
    """Fourteen in ADR 0020 §7, fifteen in ADR 0057 §10: ``provider.spend_limit``."""
    assert set(documented_errors(spending_text())) == set(PROVIDER_ERROR_CODES)
    assert len(PROVIDER_ERROR_CODES) == 15
    assert set(documented_errors(spending_text())) - set(documented_errors(adr_text())) == {
        PROVIDER_SPEND_LIMIT
    }


def test_an_answer_with_no_text_is_in_the_vocabulary_and_not_beside_it() -> None:
    """Review of M7.2: ``provider.no_output`` was a constant of ``ela.tools.model``.

    A code that names a provider failure and lives outside the closed set is what the closed set
    exists to forbid — a caller could not tell it from a code of its own making, which is the
    dependency §26 removes. The odd thing about it stays true and is written in §7: it is the one
    row that names a result nobody reported, an answer that arrived with nothing in it.
    """
    assert PROVIDER_NO_OUTPUT in PROVIDER_ERROR_CODES
    assert documented_errors(spending_text())[PROVIDER_NO_OUTPUT] is False
    assert "PROVIDER_NO_OUTPUT" in ela.ports.__all__
    assert "PROVIDER_NO_OUTPUT" not in ela.tools.model.__all__
    assert "PROVIDER_NO_OUTPUT" not in ela.tools.__all__


def test_a_turned_down_request_and_an_unreadable_answer_are_two_different_things() -> None:
    """Review of M7.1: a serialisation bug must not read as "your request was rejected"."""
    assert PROVIDER_REJECTED != PROVIDER_MALFORMED_RESPONSE
    assert {PROVIDER_REJECTED, PROVIDER_MALFORMED_RESPONSE} <= set(
        documented_errors(spending_text())
    )


def test_what_the_table_calls_retryable() -> None:
    """The nature of each code, read from the document: 429, 5xx and transport, no more. What ELA
    sends again is narrower since M14.1 — see the test below."""
    rows = documented_errors(spending_text())
    retryable = {code for code, again in rows.items() if again}
    assert retryable == {
        PROVIDER_RATE_LIMITED,
        PROVIDER_SERVER_ERROR,
        PROVIDER_TIMEOUT,
        PROVIDER_UNREACHABLE,
    }
    assert not retryable & {
        PROVIDER_NO_OUTPUT,
        PROVIDER_AUTHENTICATION_ERROR,
        PROVIDER_BAD_REQUEST,
        PROVIDER_UNKNOWN_MODEL,
        PROVIDER_REJECTED,
        PROVIDER_MALFORMED_RESPONSE,
        PROVIDER_REFUSAL,
        PROVIDER_UNAVAILABLE,
        PROVIDER_UNKNOWN_MODEL_HINT,
        PROVIDER_UNSUPPORTED_PARAMETER,
        PROVIDER_SPEND_LIMIT,
    }


def test_only_what_did_not_run_is_sent_again() -> None:
    """ADR 0020 §8 revised in the open (review decision 2): the ``429`` of frequency and the
    ``529``, and not an outcome that may have been paid — nor the ``429`` of the tier's spend cap,
    which holds until the month turns (review of ``be7f131``). ``tests/providers/test_retry.py``
    and ``tests/providers/test_spending.py`` prove it on the adapter."""
    text = spending_text()
    assert "**ADR 0020 §8 è rivisto\napertamente**" in text
    assert "**solo** per il `429` di frequenza e il `529`" in text
    assert "non per il `429` del tetto del livello" in text
    assert "**Che un `529` non si paghi è una lettura del nome**" in text


# ----------------------------------------------------------------------------------------
# §3 and §8 — the settings and the backoff
# ----------------------------------------------------------------------------------------


def documented_settings(text: str) -> dict[str, str]:
    rows = {
        match.group(1): match.group(3)
        for line in text.splitlines()
        if (match := SETTING_ROW.match(line)) is not None
    }
    assert rows, "ADR 0020 §3 must contain the settings table"
    return rows


def test_the_settings_table_matches_the_defaults() -> None:
    """ADR 0020 §3 documented five variables; ADR 0022 §8 retired one of them, and an ADR is not
    rewritten. What the code must have is what §3 declared **minus** what a later ADR retired."""
    rows = documented_settings(adr_text())
    assert set(rows) == {
        "ELA_ANTHROPIC_API_KEY",
        "ELA_ANTHROPIC_MODEL",
        "ELA_ANTHROPIC_TIMEOUT_SECONDS",
        "ELA_ANTHROPIC_MAX_RETRIES",
        "ELA_ANTHROPIC_MAX_OUTPUT_TOKENS",
    }
    assert set(rows) - set(RETIRED_SETTINGS) == {
        f"ELA_{name.upper()}"
        for name in AnthropicSettings.model_fields
        if name not in {"anthropic_model"}
    }
    settings = AnthropicSettings(_env_file=None)
    assert rows["ELA_ANTHROPIC_API_KEY"] == ABSENT
    assert settings.anthropic_api_key is None
    assert rows["ELA_ANTHROPIC_MODEL"] == "claude-sonnet-5"  # what it meant while it existed
    assert int(rows["ELA_ANTHROPIC_TIMEOUT_SECONDS"]) == DEFAULT_TIMEOUT_SECONDS == 60
    assert int(rows["ELA_ANTHROPIC_MAX_RETRIES"]) == DEFAULT_MAX_RETRIES == 2
    assert int(rows["ELA_ANTHROPIC_MAX_OUTPUT_TOKENS"]) == DEFAULT_MAX_OUTPUT_TOKENS == 4096


def test_the_retired_variable_is_the_one_a_later_adr_retired() -> None:
    """The settings a live ``AnthropicSettings`` reads are §3's minus ``ELA_ANTHROPIC_MODEL``,
    which ADR 0022 §8 retired and which is refused rather than ignored."""
    anthropic = {f"ELA_{name.upper()}" for name in AnthropicSettings.model_fields}
    assert set(RETIRED_SETTINGS) & anthropic == {"ELA_ANTHROPIC_MODEL"}
    assert "ELA_ANTHROPIC_MODEL" in documented_settings(adr_text())
    with pytest.raises(ValidationError, match="retired"):
        AnthropicSettings(_env_file=None, anthropic_model="claude-sonnet-5")


def test_the_backoff_of_the_adr_is_the_backoff_of_the_code() -> None:
    assert "`0.5 × 2ⁿ` secondi, con tetto **8 s**" in adr_text()
    assert BACKOFF_BASE_SECONDS == 0.5
    assert BACKOFF_CAP_SECONDS == 8.0
