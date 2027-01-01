"""The SDK's own log stays off, whatever the environment asks (M15.4, 201; ADR 0088 §2): with
``ANTHROPIC_LOG=debug`` it writes the whole request, and in a request there is what the person said.

Nothing here looks at the level of a logger: the variable is set, the root listens to everything,
one request goes to a transport of the test's, and its words are looked for in every line."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from functools import partial

import httpx2
import pytest
from anthropic import AsyncAnthropic, DefaultAsyncHttpxClient
from anthropic._utils._logs import setup_logging
from pydantic import SecretStr

from ela.providers import anthropic as adapter
from ela.providers.anthropic import AnthropicSettings, anthropic_provider
from ela.testing.fakes import FakeClock, FakeIdGenerator
from tests.providers.support import SECRET, answer, request

WORD, ANSWERED = "zafferanone", "curcumone"
SDK = ("anthropic", "httpx2", "httpcore2")


@pytest.fixture
def loud(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    """A machine where somebody asked to read everything, the way the SDK reads it at its import."""
    loggers = [logging.getLogger(name) for name in SDK]
    before = [one.level for one in loggers]
    monkeypatch.setenv("ANTHROPIC_LOG", "debug")
    setup_logging()
    caplog.set_level(logging.DEBUG)
    yield
    for one, level in zip(loggers, before, strict=True):
        one.setLevel(level)


async def _asks(monkeypatch: pytest.MonkeyPatch) -> list[httpx2.Request]:
    """One request of the real provider, with the real client of the SDK."""
    arrived: list[httpx2.Request] = []

    def answers(asked: httpx2.Request) -> httpx2.Response:
        arrived.append(asked)
        return httpx2.Response(200, json=answer(ANSWERED).model_dump(mode="json"))

    client = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answers))
    monkeypatch.setattr(adapter, "AsyncAnthropic", partial(AsyncAnthropic, http_client=client))
    settings = AnthropicSettings(_env_file=None, anthropic_api_key=SecretStr(SECRET))
    provider = anthropic_provider(FakeClock(), FakeIdGenerator(), settings=settings)
    said = await provider.complete(request(text=f"Non sopporto lo {WORD}."))
    assert said.output == ANSWERED
    return arrived


@pytest.mark.usefixtures("loud")
async def test_what_is_asked_is_in_no_line_of_any_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    (arrived,) = await _asks(monkeypatch)
    assert WORD in arrived.content.decode(), "the words did leave, in the request"
    assert WORD not in caplog.text and ANSWERED not in caplog.text and SECRET not in caplog.text


@pytest.mark.usefixtures("loud")
async def test_without_it_the_sdk_writes_the_whole_request(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """What the test above would see: the same road, and the line that shuts it taken away."""
    monkeypatch.setattr(logging.getLogger("anthropic"), "setLevel", lambda _: None)
    await _asks(monkeypatch)
    assert WORD in caplog.text
