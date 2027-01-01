"""What the provider tests build on: a client double, a sleeper, a monotonic clock, answers.

No test in this package reaches the network: the SDK client is replaced by an object with the
one method the adapter calls — ``messages.create`` — which either returns a prepared ``Message`` or
raises a prepared SDK exception, in order. ``tests/security/test_no_network.py`` proves that a
client that is not a double cannot get out through its HTTP transport either.
"""

from __future__ import annotations

import json
from typing import Any, Final, cast

import anthropic
import httpx2
from anthropic import AsyncAnthropic
from anthropic.types import Message, RefusalStopDetails, TextBlock, Usage
from pydantic import SecretStr

from ela.domain import ProviderRequest, ProviderRequestId, UtcDatetime
from ela.providers.anthropic import AnthropicProvider, AnthropicSettings
from ela.providers.anthropic.models import SONNET_5_6
from ela.testing.fakes import DEFAULT_START, FakeClock, FakeIdGenerator
from tests.domain.examples import PROVIDER_REQUEST_ID

API_URL: Final = "https://api.anthropic.com/v1/messages"
REQUEST_ID: Final = "req_0123456789"
SECRET: Final = "sk-ant-test"

STATUS_ERRORS: Final = {
    400: anthropic.BadRequestError,
    401: anthropic.AuthenticationError,
    403: anthropic.PermissionDeniedError,
    404: anthropic.NotFoundError,
    409: anthropic.ConflictError,
    422: anthropic.UnprocessableEntityError,
    429: anthropic.RateLimitError,
}


def request(
    *,
    text: str = "Riassumi le email di domani.",
    instructions: str | None = None,
    model_hint: str | None = None,
    parameters: dict[str, Any] | None = None,
) -> ProviderRequest:
    """A request in the domain's terms. ``text`` is the user's content: it must never leak."""
    return ProviderRequest(
        id=ProviderRequestId(PROVIDER_REQUEST_ID),
        created_at=cast(UtcDatetime, DEFAULT_START),
        purpose="test",
        input=text,
        instructions=instructions,
        model_hint=model_hint,
        parameters=parameters or {},
    )


def answer(
    text: str = "ecco il riassunto",
    *,
    model: str = SONNET_5_6,
    stop_reason: str = "end_turn",
    input_tokens: int = 1_200,
    output_tokens: int = 340,
    cached_input_tokens: int | None = None,
    request_id: str | None = None,
    refusal_category: str | None = None,
    blocks: list[Any] | None = None,
    workspace: str | None = None,
) -> Message:
    """A ``Message`` as the SDK would have parsed one."""
    content = blocks if blocks is not None else [TextBlock(text=text, type="text")]
    details = (
        RefusalStopDetails(type="refusal", category=refusal_category)
        if stop_reason == "refusal"
        else None
    )
    message = Message(
        id="msg_test",
        content=content,
        model=model,
        role="assistant",
        stop_reason=cast(Any, stop_reason),
        stop_details=details,
        type="message",
        usage=Usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_input_tokens=cached_input_tokens,
        ),
    )
    if request_id is not None:
        message._request_id = request_id
    if workspace is not None:
        message._workspace_id = workspace
    return message


def status_error(
    status: int,
    *,
    error_type: str = "invalid_request_error",
    retry_after: str | None = None,
    words: str = "server side text",
    details: dict[str, str] | None = None,
) -> anthropic.APIStatusError:
    """The exception the SDK raises for an HTTP status, with the headers a real one carries.

    ``details`` is the ``error.details`` object the API adds to some answers — the tier's spend
    cap carries its ``error_code`` there (``api/rate-limits``)."""
    headers = {"request-id": REQUEST_ID}
    if retry_after is not None:
        headers["retry-after"] = retry_after
    response = httpx2.Response(
        status,
        headers=headers,
        request=httpx2.Request("POST", API_URL),
    )
    error: dict[str, object] = {"type": error_type, "message": words}
    if details is not None:
        error["details"] = details
    body = {"type": "error", "error": error}
    error_class = STATUS_ERRORS.get(
        status, anthropic.InternalServerError if status >= 500 else anthropic.APIStatusError
    )
    return error_class(f"{status} {error_type}", response=response, body=body)


def unparseable_answer() -> anthropic.APIResponseValidationError:
    """A 200 whose body the SDK cannot make a ``Message`` of: an error that is neither."""
    response = httpx2.Response(
        200, json={"unexpected": True}, request=httpx2.Request("POST", API_URL)
    )
    return anthropic.APIResponseValidationError(response=response, body=None)


def connection_error(cause: Exception | None = None) -> anthropic.APIConnectionError:
    """A connection that broke, as the SDK raises it: from what its transport said."""
    broke = anthropic.APIConnectionError(request=httpx2.Request("POST", API_URL))
    broke.__cause__ = cause
    return broke


def timeout_error() -> anthropic.APITimeoutError:
    return anthropic.APITimeoutError(request=httpx2.Request("POST", API_URL))


class FakeRaw:
    """What ``messages.with_raw_response.create`` gives back: the parsed message, and the request
    that left — whose body is what the SDK serialized (M14.6, ADR 0061)."""

    def __init__(self, message: Message, body: bytes) -> None:
        self._message = message
        self.http_request = httpx2.Request("POST", API_URL, content=body)

    async def parse(self) -> Message:
        return self._message


class FakeRawMessages:
    """``client.messages.with_raw_response``: the same answers, wrapped as the SDK wraps them."""

    def __init__(self, messages: FakeMessages) -> None:
        self._messages = messages

    async def create(self, **payload: Any) -> FakeRaw:
        body = sdk_body(payload)
        self._messages.sent_bodies.append(body)
        return FakeRaw(await self._messages.create(**payload), body)


def sdk_body(payload: dict[str, Any]) -> bytes:
    """The body as SDK 1.4.0 serializes it (``_utils/_json.py``): compact, and not ASCII-escaped —
    so that a naive ``json.dumps`` of the payload would count another number of bytes."""
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


class FakeMessages:
    """``client.messages``: hands out prepared answers in order and records what it was sent."""

    def __init__(self, answers: list[Any], *, repeat: bool = False) -> None:
        self._answers = answers
        self._repeat = repeat
        self.calls: list[dict[str, Any]] = []
        self.sent_bodies: list[bytes] = []
        self.with_raw_response = FakeRawMessages(self)

    def prepare(self, *answers: Any) -> None:
        """More answers, after the ones the client was built with: for a test whose call comes
        after a world built once for every case (``tests/api/ends.py``)."""
        self._answers.extend(answers)

    async def create(self, **payload: Any) -> Message:
        self.calls.append(payload)
        assert self._answers, "the provider called the API more times than the test prepared"
        prepared = self._answers[0] if self._repeat else self._answers.pop(0)
        if isinstance(prepared, BaseException):
            raise prepared
        return cast(Message, prepared)


class FakeAnthropic:
    """The shape of ``AsyncAnthropic`` the adapter actually uses: ``.messages.create``."""

    def __init__(self, *answers: Any, repeat: bool = False) -> None:
        self.messages = FakeMessages(list(answers), repeat=repeat)


class Sleeper:
    """``asyncio.sleep`` without the sleeping: it remembers what it was asked to wait."""

    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)


class Ticks:
    """A monotonic clock that advances by ``step`` seconds at every reading."""

    def __init__(self, step: float = 0.25) -> None:
        self._now = 0.0
        self._step = step

    def __call__(self) -> float:
        now = self._now
        self._now += self._step
        return now


def settings(**overrides: Any) -> AnthropicSettings:
    """Settings with a key and no environment: a test never depends on the machine it runs on."""
    values: dict[str, Any] = {"anthropic_api_key": SecretStr(SECRET)}
    values.update(overrides)
    return AnthropicSettings(_env_file=None, **values)


def make_provider(
    *answers: Any,
    configured: bool = True,
    provider_settings: AnthropicSettings | None = None,
    sleep: Sleeper | None = None,
    monotonic: Ticks | None = None,
) -> tuple[AnthropicProvider, FakeAnthropic | None]:
    """A provider on a client double (or on no client at all, which is UNAVAILABLE)."""
    client = FakeAnthropic(*answers) if configured else None
    provider = AnthropicProvider(
        cast(AsyncAnthropic, client),
        clock=FakeClock(),
        ids=FakeIdGenerator(),
        settings=provider_settings or settings(),
        sleep=sleep or Sleeper(),
        monotonic=monotonic or Ticks(),
    )
    return provider, client
