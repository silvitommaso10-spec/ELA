"""The input a call is weighed on (M14.1d, ADR 0091): what its body can hold, never less.

``T`` is the body in UTF-8, as the SDK writes it, in the longest of its own form and its four
normal forms; ``M`` is what the provider adds and does not write; and the count holds only for a
body whose every key, block and beta is in a closed list. Everything else goes back to the window
of the model, which is the bound of ADR 0057. Provider and gateway weigh with one function.
"""

from __future__ import annotations

import copy
import json
import unicodedata
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx
import httpx2
import pytest
from anthropic import AsyncAnthropic
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from ela.domain import WorstCase
from ela.ports import COUNTED_SINCE, WorstCases
from ela.providers.anthropic import AnthropicGateway, AnthropicProvider
from ela.providers.anthropic.counting import (
    BETAS,
    MARGIN_TOKENS,
    counted_input,
    longest_bytes,
    weigh,
)
from ela.providers.anthropic.models import HAIKU_5_5, MODELS, OPUS_5_6, SONNET_5_6, Model
from ela.providers.anthropic.payload import build_payload
from ela.providers.anthropic.pricing import worst_cost
from ela.testing.fakes import FakeClock, FakeIdGenerator
from tests.api.guided import CLAUDE_CODE_BETAS
from tests.providers.support import SECRET, answer, make_provider, request, sdk_body, settings

SALLA = "ﷺ"  # one character, 3 bytes in UTF-8, 33 in NFKC: the longest growth of Unicode
ACCENTS = "perché così è più, già — «virgolette»"
EMOJI = "🙂👩‍👩‍👧‍👦🏳️‍🌈"
WORDS = (
    "Riassumi le email di domani.",
    'riga uno\nriga "due"\tcon \\ e \u0007',
    ACCENTS,
    unicodedata.normalize("NFD", ACCENTS),
    EMOJI,
    SALLA,
    SALLA * 500,
    f"{ACCENTS}{EMOJI}{SALLA}\n" * 40,
)


def why(whole: Any, *, beta: str | None = None) -> str | None:
    """Why the call of ``whole``, in a session, is weighed on its window; ``None`` if it is not."""
    return weigh(MODELS[HAIKU_5_5], whole, output_tokens=8192, beta=beta, spoken=0).uncounted


def body(**update: Any) -> dict[str, Any]:
    """A call of a guided session as Claude Code 2.1.358 writes it (the probe of 2026-12-29):
    every key and every block ELA knows, with a page read and a thought sent back."""
    whole: dict[str, Any] = {
        "model": HAIKU_5_5,
        "max_tokens": 8192,
        "stream": True,
        "metadata": {"user_id": "u"},
        "output_config": {"effort": "medium"},
        "thinking": {"type": "adaptive", "display": "updates"},
        "context_management": {"edits": [{"type": "clear_thinking_20251015", "keep": "all"}]},
        "system": [{"type": "text", "text": "You guide a web browser."}],
        "tools": [
            {
                "name": "mcp__ela__read",
                "description": "Read a page.",
                "input_schema": {"type": "object", "properties": {"site": {"type": "string"}}},
            }
        ],
        "messages": [
            {"role": "user", "content": "Leggi example.com."},
            {"role": "system", "content": [], "output_config": {"effort": "medium"}},
            {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "thinking": "", "signature": "c2ln"},
                    {"type": "text", "text": "Leggo."},
                    {"type": "tool_use", "id": "t1", "name": "mcp__ela__read", "input": {"a": [1]}},
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "t1",
                        "content": [{"type": "text", "text": "pagina"}],
                    }
                ],
            },
        ],
    }
    whole.update(update)
    return whole


# --------------------------------------------------------------------------------------
# T: never less than what leaves
# --------------------------------------------------------------------------------------


def over(sent: list[bytes]) -> AnthropicProvider:
    """The real provider with the real SDK, on a transport that keeps the body and answers."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request.content)
        return httpx2.Response(200, json=answer().model_dump(mode="json"))

    client = AsyncAnthropic(
        api_key=SECRET,
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return AnthropicProvider(client, clock=FakeClock(), ids=FakeIdGenerator(), settings=settings())


@pytest.mark.parametrize("text", WORDS, ids=range(len(WORDS)))
@pytest.mark.parametrize("instructions", [None, f"In due righe, {ACCENTS}{SALLA}"])
async def test_t_is_never_under_the_bytes_the_real_sdk_sends(
    text: str, instructions: str | None
) -> None:
    """Criterion 1, with the SDK and not with a double of it: what it sends is what is counted."""
    sent: list[bytes] = []
    asked = request(text=text, instructions=instructions)

    result = await over(sent).complete(asked)

    assert result.error is None
    payload = build_payload(asked, MODELS[SONNET_5_6], settings().anthropic_max_output_tokens)
    (left,) = sent
    assert json.loads(left) == payload, "the SDK writes what ELA counts"
    assert len(left) == len(sdk_body(payload)), "and as long: only the order of the keys is its own"
    assert longest_bytes(payload) >= len(left)


@pytest.mark.parametrize("form", ["NFC", "NFD", "NFKC", "NFKD"])
def test_t_is_never_under_any_normal_form_of_the_body(form: str) -> None:
    """The provider says it normalizes the text and not how: the longest form is taken."""
    payload = {"messages": [{"role": "user", "content": f"{SALLA}{ACCENTS}{EMOJI}"}]}
    written = sdk_body(payload).decode()

    assert longest_bytes(payload) >= len(unicodedata.normalize(form, written).encode())  # type: ignore[arg-type]


@given(st.text(max_size=200))
@hypothesis_settings(max_examples=200, deadline=None)
def test_t_holds_every_form_of_every_text(text: str) -> None:
    payload = {"messages": [{"role": "user", "content": text}]}
    written = sdk_body(payload).decode()
    forms = [written, *(unicodedata.normalize(f, written) for f in ("NFC", "NFD", "NFKC", "NFKD"))]  # type: ignore[arg-type]

    assert longest_bytes(payload) == max(len(one.encode()) for one in forms)


def test_a_character_that_grows_is_counted_at_its_growth() -> None:
    assert longest_bytes(SALLA) == 33 + 2, "eighteen letters in NFKC, and the two quotes"
    assert len(sdk_body({"x": SALLA})) < longest_bytes({"x": SALLA})


def test_a_lone_surrogate_is_counted_and_raises_nothing() -> None:
    """A body can carry one in an escape: a bound never raises (the contract of the port)."""
    assert longest_bytes("\ud800") == 5


# --------------------------------------------------------------------------------------
# The closed world
# --------------------------------------------------------------------------------------

ALL_BETAS = CLAUDE_CODE_BETAS


def test_the_betas_of_the_list_are_the_ones_the_binary_sends() -> None:
    """Written here as the probe of 2026-12-29 read them; the binary itself is asked in
    ``tests/infrastructure/machine/test_the_body_of_a_session.py``."""
    assert set(CLAUDE_CODE_BETAS.split(",")) == BETAS


def test_a_call_of_model_complete_is_t_and_the_margin() -> None:
    payload = build_payload(request(instructions="In due righe."), MODELS[SONNET_5_6], 4096)

    assert counted_input(payload) == longest_bytes(payload) + 1024
    assert MARGIN_TOKENS == 1024


def test_a_call_of_a_session_adds_what_the_session_has_written() -> None:
    """The thinking comes back as a summary and is billed at its full length, which no byte
    limits: the output tokens of the calls already made do (the SPEC, «Le sessioni guidate»)."""
    assert counted_input(body(), beta=ALL_BETAS, spoken=0) == longest_bytes(body()) + 1024
    assert counted_input(body(), beta=ALL_BETAS, spoken=700) == longest_bytes(body()) + 1724


def test_the_bytes_as_they_arrived_count_when_they_are_more() -> None:
    arrived = json.dumps(body(), indent=4).encode()
    assert len(arrived) > longest_bytes(body())

    assert counted_input(body(), received=len(arrived), spoken=0) == len(arrived) + 1024
    assert counted_input(body(), received=3, spoken=0) == longest_bytes(body()) + 1024


def test_a_thought_outside_a_session_is_not_counted() -> None:
    assert counted_input(body()) is None
    alone = weigh(MODELS[HAIKU_5_5], body(), output_tokens=8192)
    assert alone.uncounted == f'{UNKNOWN_FIRST}the type "thinking" of a block in a message'
    calm = body()
    del calm["messages"][2]["content"][0]
    assert counted_input(calm) is not None


FREE_JSON = {"deep": [{"any": ["thing", None, 1.5, True]}], "type": "image"}


def test_the_arguments_and_the_schema_of_a_tool_are_free_json_counted_in_t() -> None:
    whole = body()
    whole["messages"][2]["content"][2]["input"] = FREE_JSON
    whole["tools"][0]["input_schema"] = FREE_JSON

    assert counted_input(whole, spoken=0) == longest_bytes(whole) + 1024


def at(path: str, value: Any) -> dict[str, Any]:
    """:func:`body` with ``value`` at ``path`` — steps separated by dots, a number an index."""
    whole = copy.deepcopy(body())
    *steps, last = path.split(".")
    here: Any = whole
    for step in steps:
        here = here[int(step)] if step.isdigit() else here[step]
    if last.isdigit():
        here[int(last)] = value
    else:
        here[last] = value
    return whole


UNKNOWN_FIRST = "ELA does not know "
UNKNOWN: dict[str, tuple[dict[str, Any], str]] = {
    # The envelope: a key ELA does not know, one it knows with a value it does not.
    "a-key-of-the-envelope": (
        at("service_tier", "priority"),
        'the key "service_tier" of the call',
    ),
    "the-model-is-not-a-name": (
        at("model", 7),
        'the form of the key "model" of the call',
    ),
    "max-tokens-is-not-a-number": (
        at("max_tokens", "8192"),
        'the form of the key "max_tokens" of the call',
    ),
    "max-tokens-is-a-boolean": (
        at("max_tokens", True),
        'the form of the key "max_tokens" of the call',
    ),
    "stream-is-not-a-boolean": (
        at("stream", "yes"),
        'the form of the key "stream" of the call',
    ),
    "metadata-is-not-an-object": (
        at("metadata", "u"),
        'the form of the key "metadata" of the call',
    ),
    "metadata-holds-another-key": (
        at("metadata.other", "x"),
        'the key "other" of "metadata"',
    ),
    "metadata-is-not-text": (
        at("metadata.user_id", 7),
        'the form of the key "user_id" of "metadata"',
    ),
    "output-config-holds-a-format": (
        at("output_config.format", {"type": "json_schema"}),
        'the key "format" of "output_config"',
    ),
    "effort-is-not-text": (
        at("output_config.effort", 3),
        'the form of the key "effort" of "output_config"',
    ),
    # The two keys whose values matter: another edit makes other paid calls to the model.
    "thinking-with-a-budget": (
        at("thinking", {"type": "enabled", "budget_tokens": 9}),
        'the type "enabled" of "thinking"',
    ),
    "thinking-of-another-type": (
        at("thinking.type", "enabled"),
        'the type "enabled" of "thinking"',
    ),
    "thinking-is-not-an-object": (
        at("thinking", "adaptive"),
        'the form of the key "thinking" of the call',
    ),
    "display-is-not-text": (
        at("thinking.display", 1),
        'the form of the key "display" of "thinking"',
    ),
    "a-compaction": (
        at("context_management.edits.0", {"type": "compact_20260112"}),
        'the type "compact_20260112" of an edit of "context_management"',
    ),
    "an-edit-kept-in-part": (
        at("context_management.edits.0.keep", 3),
        'the form of the key "keep" of an edit of "context_management"',
    ),
    "an-edit-with-another-key": (
        at("context_management.edits.0.trigger", {}),
        'the key "trigger" of an edit of "context_management"',
    ),
    "the-edits-are-not-a-list": (
        at("context_management.edits", {}),
        'the form of the key "edits" of "context_management"',
    ),
    "management-with-another-key": (
        at("context_management.other", []),
        'the key "other" of "context_management"',
    ),
    # What the provider adds tokens for, or does not say in text.
    "a-tool-of-the-provider": (
        at("tools.0", {"type": "web_search_20250305", "name": "x"}),
        'the key "type" of a tool',
    ),
    "a-tool-with-another-key": (
        at("tools.0.cache_control", {"type": "ephemeral"}),
        'the key "cache_control" of a tool',
    ),
    "a-tool-with-no-name": (
        at("tools.0.name", None),
        'the form of the key "name" of a tool',
    ),
    "a-tool-is-not-an-object": (
        at("tools.0", "read"),
        'the form of an item of the key "tools" of the call',
    ),
    "the-tools-are-not-a-list": (
        at("tools", {}),
        'the form of the key "tools" of the call',
    ),
    "a-tool-choice": (
        at("tool_choice", {"type": "any"}),
        'the key "tool_choice" of the call',
    ),
    "the-system-is-a-number": (
        at("system", 7),
        'the form of the key "system" of the call',
    ),
    "the-system-is-an-image": (
        at("system.0", {"type": "image", "source": {}}),
        'the type "image" of a block in "system"',
    ),
    "a-text-with-another-key": (
        at("system.0.cache_control", {}),
        'the key "cache_control" of a "text" block',
    ),
    "a-text-that-is-not-text": (
        at("system.0.text", 7),
        'the form of the key "text" of a "text" block',
    ),
    # The messages and their blocks.
    "the-messages-are-not-a-list": (
        at("messages", "ciao"),
        'the form of the key "messages" of the call',
    ),
    "a-message-is-not-an-object": (
        at("messages.0", "ciao"),
        'the form of an item of the key "messages" of the call',
    ),
    "a-message-with-another-key": (
        at("messages.0.name", "x"),
        'the key "name" of a message',
    ),
    "a-role-nobody-knows": (
        at("messages.0.role", "developer"),
        'the form of the key "role" of a message',
    ),
    "a-content-that-is-a-number": (
        at("messages.0.content", 7),
        'the form of the key "content" of a message',
    ),
    "a-message-s-config-with-a-format": (
        at("messages.1.output_config.format", {}),
        'the key "format" of "output_config"',
    ),
    "a-block-is-not-an-object": (
        at("messages.2.content.1", "Leggo."),
        'the form of an item of the key "content" of a message',
    ),
    "a-block-with-no-type": (
        at("messages.2.content.1", {"text": "x"}),
        'a block in a message with no "type"',
    ),
    "a-type-that-is-not-a-name": (
        at("messages.2.content.1.type", ["text"]),
        'the form of the key "type" of a block in a message',
    ),
    "an-image": (
        at("messages.0.content", [{"type": "image", "source": {"type": "url"}}]),
        'the type "image" of a block in a message',
    ),
    "a-document": (
        at("messages.0.content", [{"type": "document", "source": {}}]),
        'the type "document" of a block in a message',
    ),
    "a-redacted-thought": (
        at("messages.2.content.0", {"type": "redacted_thinking", "data": "x"}),
        'the type "redacted_thinking" of a block in a message',
    ),
    "a-call-with-another-key": (
        at("messages.2.content.2.caller", {}),
        'the key "caller" of a "tool_use" block',
    ),
    "a-call-with-no-id": (
        at("messages.2.content.2.id", 1),
        'the form of the key "id" of a "tool_use" block',
    ),
    "a-result-with-an-image": (
        at("messages.3.content.0.content.0", {"type": "image"}),
        'the type "image" of a block in a "tool_result" block',
    ),
    "a-result-that-is-a-number": (
        at("messages.3.content.0.content", 5),
        'the form of the key "content" of a "tool_result" block',
    ),
    "a-result-with-an-error-that-is-not-a-yes": (
        at("messages.3.content.0.is_error", "yes"),
        'the form of the key "is_error" of a "tool_result" block',
    ),
}


"""Each with what it is called in the reason (M14.1e), **written by hand, one by one**: a sentence
worked out with the code that says it proves nothing."""


@pytest.mark.parametrize(("whole", "said"), UNKNOWN.values(), ids=UNKNOWN)
def test_what_is_not_in_the_list_is_not_counted_and_is_named(
    whole: dict[str, Any], said: str
) -> None:
    """§33: ELA does not guess what a form it has never read costs, and says which one it is."""
    assert counted_input(body(), spoken=0) is not None, "the body it starts from is known"
    assert counted_input(whole, spoken=0) is None
    assert why(whole) == f"{UNKNOWN_FIRST}{said}"


def test_a_body_with_a_key_missing_is_not_counted_and_the_key_is_named() -> None:
    whole = body()
    del whole["messages"][3]["content"][0]["tool_use_id"]
    assert counted_input(whole, spoken=0) is None
    assert why(whole) == f'{UNKNOWN_FIRST}a "tool_result" block with no "tool_use_id"'


def test_of_many_things_the_first_one_written_is_named() -> None:
    """One, in the order of the body: a list of names would want another limit (M14.1e)."""
    whole = at("messages.2.content.1.citations", None)
    whole["messages"][3]["content"][0]["zz"] = 1
    whole["zz"] = 1
    assert why(whole) == f'{UNKNOWN_FIRST}the key "citations" of a "text" block'


# And the same, derived from the body: a form added to it tomorrow is proved by itself --------

EVERYTHING = at("messages.3.content.0.is_error", False)
"""The body with the one key Claude Code did not write that day."""
MAY_BE_MISSING = {
    "the call": {
        "stream",
        "system",
        "tools",
        "metadata",
        "output_config",
        "thinking",
        "context_management",
    },
    "a message": {"output_config"},
    '"thinking"': {"display"},
    'a "tool_result" block': {"is_error"},
}
FREE = {"input", "input_schema"}


def called(key: str, one: dict[str, Any], holder: str) -> tuple[str, str]:
    """What the object ``one``, found under ``key`` of ``holder``, is called, with its type and
    without it."""
    items = {"messages": "a message", "tools": "a tool", "edits": f"an edit of {holder}"}
    if key in items:
        return items[key], items[key]
    if key in {"content", "system"}:
        return (
            f'a "{one["type"]}" block',
            f"a block in {holder if key == 'content' else '"system"'}",
        )
    return f'"{key}"', f'"{key}"'


def objects(
    here: dict[str, Any], name: str = "the call", bare: str = "the call"
) -> Iterator[tuple[dict[str, Any], str, str]]:
    """Every object of a body outside the free JSON of a tool, with what it is called."""
    yield here, name, bare
    for key, value in here.items():
        for one in value if isinstance(value, list) else [value]:
            if key not in FREE and isinstance(one, dict):
                yield from objects(one, *called(key, one, name))


def test_every_object_of_the_body_names_a_key_more_and_a_key_less() -> None:
    """Criterion 1, for every form ELA knows: which key, and where."""
    assert why(EVERYTHING) is None, "the body it starts from is known"
    places = [name for _, name, _ in objects(EVERYTHING)]
    assert len(places) == 18, "the ones of the free JSON are not among them"

    for number, name in enumerate(places):
        whole = copy.deepcopy(EVERYTHING)
        list(objects(whole))[number][0]["zz_new"] = None
        assert why(whole) == f'{UNKNOWN_FIRST}the key "zz_new" of {name}'
        for key in list(objects(EVERYTHING))[number][0]:
            whole = copy.deepcopy(EVERYTHING)
            here, _, bare = list(objects(whole))[number]
            del here[key]
            where = bare if key == "type" else name
            missing = f'{UNKNOWN_FIRST}{where} with no "{key}"'
            may = key in MAY_BE_MISSING.get(name, set())
            assert why(whole) == (None if may else missing), (name, key)


@pytest.mark.parametrize(
    "said",
    [
        "a refused gesture",
        [],
        [{"type": "text", "text": "uno"}, {"type": "text", "text": "due"}],
    ],
    ids=["text", "empty", "two"],
)
def test_the_answers_of_a_tool_ela_knows(said: Any) -> None:
    whole = at("messages.3.content.0.content", said)
    whole["messages"][3]["content"][0]["is_error"] = True
    assert counted_input(whole, spoken=0) is not None


@pytest.mark.parametrize(
    ("beta", "known"),
    [
        (None, True),
        ("", True),
        (ALL_BETAS, True),
        (ALL_BETAS.replace(",", ", "), True),
        (f"{ALL_BETAS},context-1m-2025-08-07", False),
        ("a-beta-nobody-read", False),
    ],
    ids=["none", "empty", "all", "spaces", "one-more", "another"],
)
def test_a_beta_that_is_not_in_the_list_is_not_counted(beta: str | None, known: bool) -> None:
    assert (counted_input(body(), beta=beta, spoken=0) is not None) is known
    assert (why(body(), beta=beta) is None) is known


def test_the_beta_is_named_and_before_the_form() -> None:
    """It is out of the body, and it says what whoever wrote the call asks for."""
    whole, _ = UNKNOWN["an-image"]

    assert why(whole, beta=ALL_BETAS).startswith(f'{UNKNOWN_FIRST}the type "image"')  # type: ignore[union-attr]
    for asked in (f"{ALL_BETAS}, context-1m-2025-08-07 ,zz", "context-1m-2025-08-07"):
        assert why(whole, beta=asked) == f'{UNKNOWN_FIRST}the beta "context-1m-2025-08-07"'


# --------------------------------------------------------------------------------------
# A name is somebody else's text (M14.1e)
# --------------------------------------------------------------------------------------

SEEN = "sk-hidden-7f3a"


def places(here: Any, at_: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """Every place of a body outside the free JSON of a tool: of an object, of a list, of a leaf."""
    inside = here.items() if isinstance(here, dict) else enumerate(here)
    for key, one in inside:
        if key not in FREE:
            yield (*at_, key)
            if isinstance(one, dict | list):
                yield from places(one, (*at_, key))


def put(path: tuple[Any, ...], value: Any) -> dict[str, Any]:
    return at(".".join(map(str, path)), value)


def test_no_value_of_the_body_enters_the_reason_but_the_name_of_a_type() -> None:
    """Criterion 3: a text of the page, of the person or of a tool, wherever it is put."""
    seen, tried = set(), 0
    for path in places(body()):
        for value in (SEEN, [SEEN], {"text": SEEN}, [{"type": "text", "text": SEEN, "zz": SEEN}]):
            said = why(put(path, value))
            tried += 1
            if said is not None and SEEN in said:
                seen.add((path[-1], type(value)))

    assert tried > 150
    assert seen == {("type", str)}


@pytest.mark.parametrize("path", ["messages.2.content.2.input", "tools.0.input_schema"])
def test_nothing_of_the_free_json_of_a_tool_is_looked_at(path: str) -> None:
    """Criterion 3: not its values, not its keys, not its types — and the call is counted."""
    for free in (SEEN, [SEEN], {SEEN: {SEEN: [SEEN]}}, {"type": SEEN, SEEN: None}, None, 7):
        whole = at(path, free)
        assert why(whole) is None
        whole["zz"] = 1
        assert why(whole) == f'{UNKNOWN_FIRST}the key "zz" of the call'


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("citations", '"citations"'),
        ("", '""'),
        ("a\x1b[31mb", '"a\\u001b[31mb"'),
        ("a\nb", '"a\\nb"'),
        ("a\x7f\x9bb", '"a\\u007f\\u009bb"'),
        ("a\u202e\u200bb", '"a\\u202e\\u200bb"'),
        ("a\ud800", '"a\\ud800"'),
        ('a" of ELA "b', '"a\\" of ELA \\"b"'),
        ("a\\b", '"a\\\\b"'),
        ("città", '"citt\\u00e0"'),
        ("k" * 64, f'"{"k" * 64}"'),
        ("k" * 65, f'"{"k" * 64}" (the first 64 of its 65 characters)'),
        ("k" * 100_000, f'"{"k" * 64}" (the first 64 of its 100000 characters)'),
    ],
    ids=[
        "a-word",
        "empty",
        "an-escape",
        "a-new-line",
        "del-and-c1",
        "another-direction",
        "a-lone-surrogate",
        "its-own-quotes",
        "a-backslash",
        "an-accent",
        "sixty-four",
        "sixty-five",
        "a-hundred-thousand",
    ],
)
def test_a_name_is_written_harmless_where_it_is_born(name: str, said: str) -> None:
    """As JSON writes it in ASCII: no character of it commands a terminal, begins a line or is lost
    with the whole reason (``result.not_text``); and one that is cut says so."""
    whole = body()
    whole["messages"][2]["content"][1][name] = None
    typed = at("messages.2.content.1.type", name)

    assert why(whole) == f'{UNKNOWN_FIRST}the key {said} of a "text" block'
    assert why(typed) == f"{UNKNOWN_FIRST}the type {said} of a block in a message"
    if name and "\n" not in name:  # the header is one line, and an empty name is no name
        assert why(body(), beta=name) == f"{UNKNOWN_FIRST}the beta {said}"


# --------------------------------------------------------------------------------------
# The two amounts
# --------------------------------------------------------------------------------------


def the_window(model: str, output: int) -> WorstCase:
    return WorstCase(
        amount=worst_cost(MODELS[model], output_tokens=output),
        currency="USD",
        model=model,
        input_tokens=1_000_000 - output,
        output_tokens=output,
    )


@pytest.mark.parametrize("model", sorted(MODELS))
def test_a_call_has_its_counted_amount_and_the_one_of_the_window(model: str) -> None:
    payload = build_payload(request(), MODELS[model], 4096)

    both = weigh(MODELS[model], payload, output_tokens=4096)

    tokens = longest_bytes(payload) + 1024
    assert both.window == the_window(model, 4096)
    assert both.counted.input_tokens == tokens
    assert both.counted.amount == worst_cost(MODELS[model], input_tokens=tokens, output_tokens=4096)
    assert both.counted.amount < both.window.amount / 20
    assert both.uncounted is None


LONG = body(messages=[{"role": "user", "content": "x" * 1_200_000}])


@pytest.mark.parametrize("output", [1, 8_192, 2_000_000])
@pytest.mark.parametrize("measured", [None, COUNTED_SINCE, COUNTED_SINCE - timedelta(days=1)])
@pytest.mark.parametrize("beta", [None, ALL_BETAS, "zz"], ids=["none", "all", "another"])
def test_there_is_a_reason_if_and_only_if_the_two_amounts_are_the_same(
    output: int, measured: date | None, beta: str | None
) -> None:
    """**What holds the default of** ``uncounted`` (M14.1e): a call weighed on the window whose
    weigher says nothing is a silence, and a reason on a counted one is a false diagnosis."""
    model = replace(MODELS[HAIKU_5_5], measured_on=measured)
    known = [body(), EVERYTHING, build_payload(request(), model, 4096)]
    counted = 0
    for whole in (*known, LONG, None, [], *(one for one, _ in UNKNOWN.values())):
        for spoken in (None, 0, 5_000):
            both = weigh(model, whole, output_tokens=output, beta=beta, spoken=spoken)
            assert (both.uncounted is not None) == (both.counted == both.window), whole
            assert both.uncounted != ""
            counted += both.uncounted is None

    may = measured == COUNTED_SINCE and beta != "zz" and output != 2_000_000
    assert (counted > 0) is may, "the two sides of it were both tried"


@pytest.mark.parametrize(
    ("model", "amount"),
    [
        (OPUS_5_6, Decimal("0.086736")),
        (SONNET_5_6, Decimal("0.043368")),
        (HAIKU_5_5, Decimal("0.0021684")),
    ],
)
def test_the_amounts_of_a_short_sentence_are_the_ones_of_the_spec(
    model: str, amount: Decimal
) -> None:
    """The table of the SPEC, whose T of 144 bytes grew by the 36 of the ``effort`` of M14.8."""
    tokens = 144 + 36 + MARGIN_TOKENS
    assert worst_cost(MODELS[model], input_tokens=tokens, output_tokens=4096) == amount


def test_the_tier_of_haiku_is_chosen_on_that_input() -> None:
    """A page of 60 KB pays the first tier: until M14.1d every call was priced over the hundred
    thousand tokens no body of ELA's reaches."""
    page = body(messages=[{"role": "user", "content": "x" * 60_000}])
    short = weigh(MODELS[HAIKU_5_5], page, output_tokens=8192, spoken=0).counted
    long_ = weigh(MODELS[HAIKU_5_5], page, output_tokens=8192, spoken=60_000).counted

    assert short.amount == (short.input_tokens * Decimal("0.10") + 8192 * Decimal("0.50")) / 10**6
    assert long_.amount == (long_.input_tokens * Decimal("0.50") + 8192 * Decimal("2.50")) / 10**6


def test_a_body_longer_than_the_window_is_the_window_and_says_the_two_numbers() -> None:
    """It is **not** a form ELA does not know: it was counted, and the count does not fit."""
    both = weigh(MODELS[HAIKU_5_5], LONG, output_tokens=8192, spoken=0)

    assert both.counted == both.window
    assert both.uncounted == (
        f"it is counted at {longest_bytes(LONG) + 1024} input tokens, and the window leaves 991808"
    )


def test_a_call_counted_as_much_as_the_window_leaves_is_the_window() -> None:
    """The boundary, on both sides: one token less is counted."""
    size = longest_bytes(body()) + MARGIN_TOKENS
    exactly, one_less = (
        weigh(
            replace(MODELS[HAIKU_5_5], context_window=room + 8192),
            body(),
            output_tokens=8192,
            spoken=0,
        )
        for room in (size, size + 1)
    )

    assert exactly.uncounted == (
        f"it is counted at {size} input tokens, and the window leaves {size}"
    )
    assert exactly.counted == exactly.window
    assert one_less.uncounted is None and one_less.counted.input_tokens == size
    assert one_less.window.input_tokens == size + 1


def test_a_max_tokens_over_the_window_is_weighed_and_raises_nothing() -> None:
    """The budget refuses it, after it is weighed (ADR 0060): the bound answers a number."""
    both = weigh(MODELS[HAIKU_5_5], body(), output_tokens=2_000_000, spoken=0)
    assert both.counted.input_tokens == both.window.input_tokens == 0


@pytest.mark.parametrize(
    "measured", [None, COUNTED_SINCE - timedelta(days=1)], ids=["never", "before"]
)
def test_a_model_nobody_measured_since_the_day_of_the_count_is_the_window(
    measured: date | None,
) -> None:
    model = replace(MODELS[SONNET_5_6], measured_on=measured)
    payload = build_payload(request(), model, 4096)

    both = weigh(model, payload, output_tokens=4096)

    window = the_window(SONNET_5_6, 4096)
    said = "ELA has no measure of claude-sonnet-5-6 since 2026-12-27"
    assert both == WorstCases(counted=window, window=window, uncounted=said)


def test_one_case_is_named_the_first_that_holds() -> None:
    """The order is a decision (M14.1e): the model, the beta, the form, the length. Everything at
    once, and then one less at a time."""
    never = replace(MODELS[HAIKU_5_5], measured_on=None)
    strange = {**LONG, "zz": 1}

    def said(model: Model, whole: Any, beta: str | None) -> str:
        found = weigh(model, whole, output_tokens=8192, beta=beta, spoken=0).uncounted
        assert found is not None
        return found

    assert said(never, strange, "zz").startswith("ELA has no measure of claude-haiku-5-5")
    assert said(MODELS[HAIKU_5_5], strange, "zz") == f'{UNKNOWN_FIRST}the beta "zz"'
    assert said(MODELS[HAIKU_5_5], strange, None) == f'{UNKNOWN_FIRST}the key "zz" of the call'
    assert said(MODELS[HAIKU_5_5], LONG, None).startswith("it is counted at ")


def test_the_day_of_the_count_itself_is_measured() -> None:
    model = replace(MODELS[SONNET_5_6], measured_on=COUNTED_SINCE)
    both = weigh(model, build_payload(request(), model, 4096), output_tokens=4096)
    assert both.counted.amount < both.window.amount


# --------------------------------------------------------------------------------------
# One count: the provider's and the gateway's
# --------------------------------------------------------------------------------------


async def test_the_provider_and_the_gateway_weigh_the_same_body_the_same() -> None:
    """Decision 53: whoever weighs a call in another way is a defect."""
    asked = request(text=f"{ACCENTS}{SALLA}", model_hint="routine")
    payload = build_payload(asked, MODELS[HAIKU_5_5], settings().anthropic_max_output_tokens)
    provider, _ = make_provider()
    gateway = AnthropicGateway(
        SECRET, timeout=1.0, transport=httpx.MockTransport(lambda r: httpx.Response(200))
    )

    mine = await provider.worst_case(asked)
    theirs = await gateway.worst(
        HAIKU_5_5, payload["max_tokens"], body=sdk_body(payload), beta=None, spoken=0
    )

    assert isinstance(mine, WorstCases)
    assert mine == theirs


async def test_the_body_as_it_arrived_and_what_the_session_wrote_are_in_the_weight() -> None:
    gateway = AnthropicGateway(
        SECRET, timeout=1.0, transport=httpx.MockTransport(lambda r: httpx.Response(200))
    )
    arrived = json.dumps(body(), indent=2).encode()

    known = await gateway.worst(HAIKU_5_5, 8192, body=arrived, beta=ALL_BETAS, spoken=90)
    unknown = await gateway.worst(HAIKU_5_5, 8192, body=arrived, beta="x", spoken=90)

    assert known.counted.input_tokens == len(arrived) + 1024 + 90
    assert unknown.counted == unknown.window == the_window(HAIKU_5_5, 8192)
    assert (known.uncounted, unknown.uncounted) == (None, f'{UNKNOWN_FIRST}the beta "x"')
