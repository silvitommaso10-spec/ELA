"""What ELA sends: which model a hint chooses, and which parameters are allowed (§25, §26).

The hint is a *profile* — the vocabulary of §25 — not a vendor's model id, and the translation is
closed: what nobody mapped is refused, never silently replaced by the default.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from ela.providers.anthropic.models import (
    DEFAULT_MODEL,
    EFFORT_LEVELS,
    HAIKU_5_5,
    MODELS,
    PROFILES,
    SMALLEST_OUTPUT_TOKENS,
    Model,
    model_for_hint,
)
from ela.providers.anthropic.payload import ALLOWED_PARAMETERS, build_payload
from tests.providers.support import answer, make_provider, request, settings

OPUS_5_6 = "claude-opus-5-6"
SONNET_5_6 = "claude-sonnet-5-6"


def test_no_hint_is_the_default_model() -> None:
    """Since M7.3 the router names a profile on every call it makes, so this is what answers a
    request built outside that path (ADR 0022 §8): the balanced model, not a configured one."""
    model = model_for_hint(None)
    assert model is not None and model.id == SONNET_5_6 == DEFAULT_MODEL


@pytest.mark.parametrize(
    ("hint", "expected"),
    [
        ("reasoning", OPUS_5_6),
        ("planning", OPUS_5_6),
        ("coding", OPUS_5_6),
        ("quality", OPUS_5_6),
        ("analysis", OPUS_5_6),
        ("balanced", SONNET_5_6),
        ("classification", HAIKU_5_5),
        ("extraction", HAIKU_5_5),
        ("cheap", HAIKU_5_5),
        ("fast", HAIKU_5_5),
        ("routine", HAIKU_5_5),
    ],
)
def test_the_profiles_of_the_spec(hint: str, expected: str) -> None:
    model = model_for_hint(hint)
    assert model is not None and model.id == expected


def test_a_model_id_is_accepted_as_itself() -> None:
    model = model_for_hint(OPUS_5_6)
    assert model is not None and model.id == OPUS_5_6


def test_an_unknown_hint_resolves_to_nothing() -> None:
    assert model_for_hint("telepathy") is None


def test_every_profile_points_at_a_model_ela_knows() -> None:
    assert set(PROFILES.values()) <= set(MODELS)


async def test_the_body_of_a_plain_request() -> None:
    provider, client = make_provider(answer())

    await provider.complete(request(text="ciao"))

    assert client is not None
    assert client.messages.calls == [
        {
            "model": SONNET_5_6,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": "ciao"}],
            "output_config": {"effort": "medium"},
        }
    ]


async def test_instructions_become_the_system_prompt() -> None:
    provider, client = make_provider(answer())

    await provider.complete(request(instructions="Rispondi per punti."))

    assert client is not None and client.messages.calls[0]["system"] == "Rispondi per punti."


async def test_the_output_budget_can_be_asked_for() -> None:
    provider, client = make_provider(answer())

    await provider.complete(request(parameters={"max_output_tokens": 800}))

    assert client is not None and client.messages.calls[0]["max_tokens"] == 800


@pytest.mark.parametrize("model", sorted(MODELS))
async def test_the_default_budget_fits_every_model(model: str) -> None:
    """M14.6b (decision 8): the default budget is held under the smallest output of the list when
    the settings are read, so every model receives it as it is — there is no clamp. With the largest
    default the settings accept, each model of ``MODELS`` is sent that ``max_tokens``, never more
    than it can produce. That the smallest and not the largest holds it is not measurable today:
    the three models produce the same 128 000 (ADR 0067)."""
    provider, client = make_provider(
        answer(model=model),
        provider_settings=settings(anthropic_max_output_tokens=SMALLEST_OUTPUT_TOKENS),
    )

    await provider.complete(request(model_hint=model))

    assert client is not None
    assert client.messages.calls[0]["max_tokens"] == SMALLEST_OUTPUT_TOKENS
    assert MODELS[model].max_output_tokens >= SMALLEST_OUTPUT_TOKENS


@pytest.mark.parametrize("value", [0, -1, "800", 1.5, True])
async def test_an_impossible_budget_is_refused(value: object) -> None:
    provider, client = make_provider()

    result = await provider.complete(request(parameters={"max_output_tokens": value}))

    assert result.error is not None
    assert "max_output_tokens" in result.error.message
    assert client is not None and client.messages.calls == []


async def test_a_budget_larger_than_the_model_is_refused() -> None:
    provider, _ = make_provider()

    result = await provider.complete(request(parameters={"max_output_tokens": 200_000}))

    assert result.error is not None
    assert "128000" in result.error.message


@pytest.mark.parametrize("model", [OPUS_5_6, SONNET_5_6, HAIKU_5_5])
async def test_a_call_that_names_no_effort_carries_the_one_of_its_model(model: str) -> None:
    """M14.8 (decision 13): the effort is a choice ELA writes, never the default of the vendor — a
    model that changes would change it, and nobody would have chosen."""
    provider, client = make_provider(answer(model=model))

    await provider.complete(request(model_hint=model))

    assert client is not None
    assert client.messages.calls[0]["output_config"] == {"effort": "medium"}
    assert MODELS[model].effort == "medium"


def test_the_effort_sent_is_read_from_the_model() -> None:
    """The three models have the same word today: a payload that wrote ``medium`` by itself would
    pass the test above. The model of the list with another word sends the other word."""
    other = dataclasses.replace(MODELS[HAIKU_5_5], effort="low")

    assert build_payload(request(), other, 4_096)["output_config"] == {"effort": "low"}


async def test_the_effort_a_step_writes_wins_over_the_one_of_its_model() -> None:
    provider, client = make_provider(answer())

    await provider.complete(request(parameters={"effort": "low"}))

    assert client is not None
    assert client.messages.calls[0]["output_config"] == {"effort": "low"}


def test_a_model_without_an_effort_cannot_be_built() -> None:
    """No default: whoever adds a model chooses, because the levels are the model's own."""
    fields: dict[str, Any] = {"max_output_tokens": 128_000, "context_window": 1_000_000}

    with pytest.raises(TypeError, match="effort"):
        Model("claude-x", **fields)


def test_the_effort_of_every_model_is_a_level_the_api_takes() -> None:
    assert {model.effort for model in MODELS.values()} <= set(EFFORT_LEVELS)


@pytest.mark.parametrize("value", ["enormous", "", None])
async def test_an_invalid_effort_is_refused(value: object) -> None:
    """``None`` too: a step that writes the key says a value, and is not answered with another."""
    provider, client = make_provider()

    result = await provider.complete(request(parameters={"effort": value}))

    assert result.error is not None
    assert "effort" in result.error.message
    assert client is not None and client.messages.calls == []


def test_the_allowlist_is_exactly_two_keys() -> None:
    assert set(ALLOWED_PARAMETERS) == {"max_output_tokens", "effort"}


async def test_thinking_and_sampling_are_never_sent() -> None:
    """Removed on every current model: sending either is a 400 (ADR 0020 §5)."""
    provider, client = make_provider(answer())

    await provider.complete(request(parameters={"effort": "max"}))

    assert client is not None
    sent = client.messages.calls[0]
    assert "thinking" not in sent
    assert "temperature" not in sent
    assert "stream" not in sent
    assert "tools" not in sent
