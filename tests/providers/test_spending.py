"""What the adapter says about money (M14.1, ADR 0057): the worst case, and the two facts.

The month's cap reads three things the adapter writes, and nothing else: the worst case of a
request before it is made, whether a request left this machine (``usage.sent``), and its cost —
``None`` when nobody knows it. Every test here proves one of the three, and the code the second
cap gets when a monthly spend limit set in the console — the organization's, or a workspace's —
is the one that stopped a call.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import httpx2
import pytest
from anthropic import AsyncAnthropic
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from ela.domain import ErrorMetadata, WorstCase
from ela.ports import (
    PROVIDER_BAD_REQUEST,
    PROVIDER_RATE_LIMITED,
    PROVIDER_SERVER_ERROR,
    PROVIDER_SPEND_LIMIT,
    PROVIDER_TIMEOUT,
    PROVIDER_UNAVAILABLE,
    PROVIDER_UNKNOWN_MODEL_HINT,
    PROVIDER_UNREACHABLE,
    PROVIDER_UNSUPPORTED_PARAMETER,
    WorstCases,
)
from ela.providers.anthropic import AnthropicProvider
from ela.providers.anthropic.errors import ORGANIZATION_LIMIT_PREFIX, WORKSPACE_LIMIT_PREFIX
from ela.providers.anthropic.models import (
    HAIKU_5_5,
    MODELS,
    OPUS_5_6,
    PROFILES,
    SMALLEST_OUTPUT_TOKENS,
    SONNET_5_6,
)
from ela.testing.fakes import FakeClock, FakeIdGenerator
from tests.providers.support import (
    SECRET,
    Sleeper,
    answer,
    connection_error,
    make_provider,
    request,
    settings,
    status_error,
    timeout_error,
    unparseable_answer,
)

WORKSPACE = "wrkspc_01TEST"


# --------------------------------------------------------------------------------------
# The worst case on the window: the payload's own max_tokens, the rest of the window, the model's
# price. The one on what the call carries is in ``test_counting.py`` (M14.1d, ADR 0091)
# --------------------------------------------------------------------------------------


async def test_the_worst_case_of_a_plain_request() -> None:
    provider, client = make_provider()

    bound = await provider.worst_case(request())

    assert isinstance(bound, WorstCases)
    assert bound.window == WorstCase(
        amount=Decimal("2.032768"),
        currency="USD",
        model=SONNET_5_6,
        input_tokens=1_000_000 - 4_096,
        output_tokens=4_096,
    )
    assert client is not None and client.messages.calls == [], "nothing left this machine"


@pytest.mark.parametrize(
    ("hint", "model", "amount"),
    [
        ("planning", OPUS_5_6, Decimal("4.065536")),
        ("balanced", SONNET_5_6, Decimal("2.032768")),
        ("routine", HAIKU_5_5, Decimal("0.508192")),
        (HAIKU_5_5, HAIKU_5_5, Decimal("0.508192")),
    ],
)
async def test_the_worst_case_is_the_profiles_model(hint: str, model: str, amount: Decimal) -> None:
    provider, _ = make_provider()

    bound = await provider.worst_case(request(model_hint=hint))

    assert isinstance(bound, WorstCases)
    assert (bound.window.model, bound.window.amount) == (model, amount)
    assert bound.counted.model == model and bound.counted.amount < amount


@given(
    hint=st.sampled_from([None, *sorted(PROFILES), *sorted(MODELS)]),
    asked=st.one_of(st.none(), st.integers(min_value=1, max_value=SMALLEST_OUTPUT_TOKENS)),
    default=st.integers(min_value=1, max_value=SMALLEST_OUTPUT_TOKENS),
)
@hypothesis_settings(max_examples=60, deadline=None)
def test_the_output_side_is_the_max_tokens_the_payload_carries(
    hint: str | None, asked: int | None, default: int
) -> None:
    """Not a second estimate (decision D): the bound and the call agree on every request."""
    parameters = {} if asked is None else {"max_output_tokens": asked}
    provider, client = make_provider(
        answer("ok"), provider_settings=settings(anthropic_max_output_tokens=default)
    )

    bound = asyncio.run(provider.worst_case(request(model_hint=hint, parameters=parameters)))
    result = asyncio.run(provider.complete(request(model_hint=hint, parameters=parameters)))

    assert client is not None
    if result.error is not None:
        assert isinstance(bound, ErrorMetadata) and bound.code == result.error.code
        return
    assert isinstance(bound, WorstCases)
    sent = client.messages.calls[0]
    for worst in (bound.counted, bound.window):
        assert worst.output_tokens == sent["max_tokens"]
        assert worst.model == sent["model"]
    room = MODELS[sent["model"]].context_window - sent["max_tokens"]
    assert bound.window.input_tokens == room


async def test_a_request_refused_before_the_network_has_no_worst_case_but_the_same_error() -> None:
    provider, _ = make_provider()

    unknown = await provider.worst_case(request(model_hint="gpt-4"))
    unsupported = await provider.worst_case(request(parameters={"temperature": 0.2}))

    assert isinstance(unknown, ErrorMetadata) and unknown.code == PROVIDER_UNKNOWN_MODEL_HINT
    assert isinstance(unsupported, ErrorMetadata)
    assert unsupported.code == PROVIDER_UNSUPPORTED_PARAMETER


async def test_without_a_key_there_is_no_worst_case_but_the_error_complete_gives() -> None:
    """Nothing leaves this machine to bound a call, and yet a provider without a key does not bound
    one: it cannot make it. Same error, same words, same order as ``complete`` — on a node without
    a key the refusal names the key instead of a price."""
    provider, _ = make_provider(configured=False)

    bound = await provider.worst_case(request(model_hint="gpt-4"))
    answered = await provider.complete(request(model_hint="gpt-4"))

    assert isinstance(bound, ErrorMetadata) and bound.code == PROVIDER_UNAVAILABLE
    assert answered.error is not None
    assert (bound.code, bound.message) == (answered.error.code, answered.error.message)


# --------------------------------------------------------------------------------------
# The two facts: did it leave this machine, and does anybody know what it cost
# --------------------------------------------------------------------------------------


async def test_an_answer_was_sent_and_has_a_cost() -> None:
    provider, _ = make_provider(answer("ok"))
    usage = (await provider.complete(request())).usage
    assert usage.sent is True
    assert usage.cost is not None and usage.cost > 0


async def test_a_refusal_was_sent_and_costs_its_tokens() -> None:
    provider, _ = make_provider(answer("", stop_reason="refusal", refusal_category="cyber"))
    usage = (await provider.complete(request())).usage
    assert usage.sent is True
    assert usage.cost is not None and usage.cost > 0


async def test_without_a_key_nothing_was_sent() -> None:
    provider, _ = make_provider(configured=False)
    assert (await provider.complete(request())).usage.sent is False


async def test_a_request_refused_before_the_network_was_not_sent() -> None:
    provider, client = make_provider()
    assert (await provider.complete(request(model_hint="gpt-4"))).usage.sent is False
    assert (await provider.complete(request(parameters={"top_k": 3}))).usage.sent is False
    assert client is not None and client.messages.calls == []


@pytest.mark.parametrize(
    "failure",
    [
        status_error(400),
        status_error(401, error_type="authentication_error"),
        status_error(404, error_type="not_found_error"),
        status_error(409, error_type="conflict_error"),
        status_error(429, error_type="rate_limit_error"),
        status_error(529, error_type="overloaded_error"),
    ],
    ids=["400", "401", "404", "409", "429", "529"],
)
async def test_a_request_the_api_turned_down_was_sent_and_cost_nothing(
    failure: BaseException,
) -> None:
    """A ``4xx`` and the ``529`` are turned down before anything runs (ADR 0057)."""
    provider, _ = make_provider(failure, provider_settings=settings(anthropic_max_retries=0))

    usage = (await provider.complete(request())).usage

    assert usage.sent is True
    assert usage.cost == Decimal(0) and usage.currency == "USD"


@pytest.mark.parametrize(
    "failure",
    [
        status_error(500, error_type="api_error"),
        status_error(504, error_type="timeout_error"),
        timeout_error(),
        connection_error(),
        unparseable_answer(),
    ],
    ids=["500", "504", "timeout", "connection", "unreadable"],
)
async def test_a_failure_nobody_knows_the_outcome_of_has_no_cost(failure: BaseException) -> None:
    """The zero ELA wrote until M14.1 was a number nobody measured: now it is ``None``."""
    provider, _ = make_provider(failure)

    usage = (await provider.complete(request())).usage

    assert usage.sent is True
    assert (usage.cost, usage.currency) == (None, None)
    assert (usage.input_tokens, usage.output_tokens) == (0, 0), "the tokens it reported"


def behind(said: Exception, sent: list[int]) -> AnthropicProvider:
    """The real provider with the real SDK, on a transport that says ``said`` instead of answering:
    the exception under the SDK's own is what this milestone reads, so the SDK must be the one that
    chains it."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(len(request.content))
        raise said

    client = AsyncAnthropic(
        api_key=SECRET,
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return AnthropicProvider(
        client, clock=FakeClock(), ids=FakeIdGenerator(), settings=settings(), sleep=Sleeper()
    )


@pytest.mark.parametrize(
    ("said", "code"),
    [
        (httpx2.ConnectError("no route"), PROVIDER_UNREACHABLE),
        (httpx2.ConnectTimeout("no answer to the connection"), PROVIDER_TIMEOUT),
    ],
    ids=["refused", "timeout"],
)
async def test_a_call_whose_connection_was_never_made_was_not_sent_and_cost_nothing(
    said: Exception, code: str
) -> None:
    """M14.1d, decision 57: nothing left this machine. The code is the one it was, and nothing is
    tried again."""
    tries: list[int] = []

    result = await behind(said, tries).complete(request())

    assert result.usage.sent is False
    assert (result.usage.cost, result.usage.currency) == (Decimal(0), "USD")
    assert result.usage.request_bytes is None, "as for a call refused before the network"
    assert result.error is not None and result.error.code == code
    assert result.error.retryable is True, "the nature of the failure is unchanged"
    assert len(tries) == 1


@pytest.mark.parametrize(
    "said",
    [
        httpx2.ReadTimeout("no answer"),
        httpx2.ReadError("reset"),
        httpx2.WriteError("reset"),
        httpx2.RemoteProtocolError("closed"),
        httpx2.PoolTimeout("no connection free"),
    ],
    ids=lambda said: type(said).__name__,
)
async def test_a_connection_that_broke_after_it_was_made_has_no_known_outcome(
    said: Exception,
) -> None:
    """The negative case: only the two exceptions of a connection never made close at zero."""
    result = await behind(said, []).complete(request())

    assert result.usage.sent is True
    assert (result.usage.cost, result.usage.currency) == (None, None)


async def test_a_turned_down_try_then_a_connection_never_made_was_sent_and_cost_nothing() -> None:
    """The first try left, and the API turned it down before running it; the second never left."""
    never = connection_error(httpx2.ConnectError("no route"))
    provider, client = make_provider(status_error(429), never, answer("ok"), sleep=Sleeper())

    usage = (await provider.complete(request())).usage

    assert client is not None and len(client.messages.calls) == 2, "no third try"
    assert (usage.sent, usage.cost) == (True, Decimal(0))


async def test_a_turned_down_try_then_an_unknown_one_has_no_cost() -> None:
    provider, client = make_provider(status_error(429), timeout_error(), sleep=Sleeper())

    result = await provider.complete(request())

    assert client is not None and len(client.messages.calls) == 2
    assert result.usage.cost is None


# --------------------------------------------------------------------------------------
# The second cap: a monthly spend limit set in the console, with a name of its own
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("prefix", "which"),
    [
        (ORGANIZATION_LIMIT_PREFIX, "the organization's monthly spend limit"),
        (WORKSPACE_LIMIT_PREFIX, "a workspace's monthly spend limit"),
    ],
    ids=["organization", "workspace"],
)
async def test_a_spend_limit_set_in_the_console_has_a_code_of_its_own(
    prefix: str, which: str
) -> None:
    """The ``400`` of a spend limit somebody set, the organization's or a workspace's — the
    documentation's own beginnings (``api/rate-limits``, read on 2026-10-07). The reason says the
    fact and which limit; it does not say why — ELA may be in order with its own month (§23)."""
    words = f"{prefix}. You will regain access on 2026-11-01 at 00:00 UTC."
    sleeper = Sleeper()
    provider, client = make_provider(status_error(400, words=words), sleep=sleeper)

    result = await provider.complete(request())

    assert result.error is not None
    assert result.error.code == PROVIDER_SPEND_LIMIT
    assert result.error.retryable is False
    assert "a spend limit of the provider was reached" in result.error.message
    assert which in result.error.message
    assert "regain" not in result.error.message, "the server's words are read, never kept"
    assert client is not None and len(client.messages.calls) == 1 and sleeper.delays == []
    assert result.usage.cost == Decimal(0), "turned down: it cost nothing"


async def test_the_tier_s_spend_cap_is_a_spend_limit_and_is_not_tried_again() -> None:
    """The ``429`` of the usage tier's monthly spend cap is told by ``error.details.error_code``, a
    field and not a sentence (``api/rate-limits``, read on 2026-10-07). It holds until the month
    turns, so sending it again is two more answers that say the same: ADR 0020 §8, revised by ADR
    0057 §10, tries again only the ``429`` of frequency and the ``529``."""
    refusal = status_error(
        429,
        error_type="rate_limit_error",
        words="You have reached your API usage limits: ... You will regain access on 2026-11-01.",
        details={"error_code": "enforced_spend_limit_reached"},
    )
    sleeper = Sleeper()
    provider, client = make_provider(refusal, sleep=sleeper)

    result = await provider.complete(request())

    assert result.error is not None
    assert result.error.code == PROVIDER_SPEND_LIMIT
    assert result.error.retryable is False
    assert "the usage tier's monthly spend cap" in result.error.message
    assert "regain" not in result.error.message, "the server's words are read, never kept"
    assert client is not None and len(client.messages.calls) == 1 and sleeper.delays == []
    assert result.usage.cost == Decimal(0), "turned down: it cost nothing"


@pytest.mark.parametrize(
    "words",
    [
        "Your credit balance is too low to access the API.",
        "messages: at least one message is required",
        "You have reached your API usage limits",
        "",
    ],
)
async def test_any_other_bad_request_is_still_a_bad_request(words: str) -> None:
    """If a sentence ever changes, the answer falls back to what it was before M14.1. And a 400
    the documentation does not write is not guessed: an exhausted credit balance is one — the
    documentation says only that the API cannot be called until credits are added —, and it stays
    a bad request, which §23 of the guide tells how to read (ADR 0057 §10)."""
    provider, _ = make_provider(status_error(400, words=words))

    result = await provider.complete(request())

    assert result.error is not None and result.error.code == PROVIDER_BAD_REQUEST


async def test_a_bad_request_with_no_body_is_a_bad_request() -> None:
    failure = status_error(400)
    failure.body = None
    provider, _ = make_provider(failure)

    result = await provider.complete(request())

    assert result.error is not None and result.error.code == PROVIDER_BAD_REQUEST


@pytest.mark.parametrize(
    "details",
    [None, {"error_code": "something_else"}, {}],
    ids=["no-details", "another-error-code", "no-error-code"],
)
async def test_a_429_is_a_spend_limit_by_its_field_and_never_by_its_words(
    details: dict[str, str] | None,
) -> None:
    """Without the tier's ``error_code`` a ``429`` is a rate limit, whatever its sentence says."""
    provider, _ = make_provider(
        status_error(429, words=ORGANIZATION_LIMIT_PREFIX, details=details),
        provider_settings=settings(anthropic_max_retries=0),
    )
    result = await provider.complete(request())
    assert result.error is not None and result.error.code == PROVIDER_RATE_LIMITED


# --------------------------------------------------------------------------------------
# Where the call was billed (review decision 12)
# --------------------------------------------------------------------------------------


async def test_the_workspace_of_the_key_travels_with_the_answer() -> None:
    provider, _ = make_provider(answer("ok", workspace=WORKSPACE))
    assert (await provider.complete(request())).workspace == WORKSPACE


async def test_an_answer_with_no_workspace_says_none() -> None:
    provider, _ = make_provider(answer("ok"))
    assert (await provider.complete(request())).workspace is None


async def test_a_failure_has_no_workspace() -> None:
    provider, _ = make_provider(
        status_error(529), provider_settings=settings(anthropic_max_retries=0)
    )
    result = await provider.complete(request())
    assert result.error is not None and result.error.code == PROVIDER_SERVER_ERROR
    assert result.workspace is None
