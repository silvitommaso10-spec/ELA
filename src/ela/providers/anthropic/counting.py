"""What a call can cost at most, from what it carries (M14.1d, ADR 0091).

Until M14.1d the input of a worst case was the whole window of the model, the one upper bound the
provider writes (ADR 0057 §2): a call that lost its answer held two dollars until the month turned,
for a call of half a cent. The input is now the least of two: what the window leaves to the output,
and **the bytes of the call plus** :data:`MARGIN_TOKENS`. No text has been seen to take more tokens
than its bytes, by ELA nor in the provider's own examples, and **the provider does not write that
none can**: so the bound is checked on every outcome (:mod:`ela.executive.spending`), and the first
call over it brings every model back to the window.

**One function weighs a call** (architecture rule 83): the provider for a request it would send, the
gateway for the body a guided session wrote. Two rules make the bytes a bound and not a hope:

* **the longest form of the text**: a provider that normalized what it reads would read more bytes
  than were sent — one character of three becomes thirty-three in NFKC —, so the count is the
  longest of the text as it is and of its four Unicode forms;
* **a closed world**: a key, a kind of block or a beta that is not in this module may be billed for
  something that is not in the body — a picture, a tool of the provider's, a file — and what is not
  known here is weighed on the window, **and named** (M14.1e): who decides that a form is not known
  is who says what it is, and a known one is one where there was nothing to name.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Callable, Iterator, Mapping
from typing import Any, Final

from ela.domain import WorstCase
from ela.ports import COUNTED_SINCE, WorstCases
from ela.providers.anthropic.models import Model
from ela.providers.anthropic.pricing import CURRENCY, worst_cost

__all__ = ["BETAS", "MARGIN_TOKENS", "counted_input", "longest_bytes", "weigh"]

MARGIN_TOKENS: Final = 1024
"""Room for what the provider adds of its own to the text of a call. The biggest addition its table
writes for Haiku 5.5 is 406 tokens, for a forced tool, which ELA does not send; for the tools as ELA
sends them it is 286. With the thinking it adds a system prompt whose length it does not say. The
table is read again with the price list (ADR 0091)."""

FORMS: Final = ("NFC", "NFD", "NFKC", "NFKD")

BETAS: Final = frozenset(
    {
        "claude-code-20250219",
        "context-management-2025-06-27",
        "effort-2025-11-24",
        "interleaved-thinking-2025-05-14",
        "per-turn-control-2026-07-01",
        "thinking-display-updates-2026-08-18",
        "thinking-token-count-2026-05-13",
    }
)
"""What the Claude Code of the lock asks of the API beyond its version, all seven: none adds input
that is not in the body."""

NAME_CHARS: Final = 64
"""The most of somebody else's name that enters a reason (M14.1e): a key, a type, a beta. The
longest the SDK of the lock writes has 45 characters; a reason stays in the log for ever."""


def longest_bytes(value: Any) -> int:
    """The UTF-8 bytes of ``value`` written as the SDK writes a body — no space, every character as
    itself —, in the longest of its five forms. The text as it is is one of the five: the count is
    never less than what is sent."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    forms = (text, *(unicodedata.normalize(form, text) for form in FORMS))
    # A lone surrogate, which JSON may carry and UTF-8 may not, is three bytes and not an error.
    return max(len(form.encode("utf-8", "surrogatepass")) for form in forms)


def counted_input(
    body: Any, *, received: int = 0, beta: str | None = None, spoken: int | None = None
) -> int | None:
    """The most input tokens the call of ``body`` can be billed for, or ``None`` if its form is not
    one this module knows — then nobody has counted it, and the window is the bound.

    ``received`` is how many bytes arrived, for a body somebody else wrote: they count, if they are
    more. ``spoken`` is, **inside a guided session**, the output tokens of the calls it has already
    made (``None`` anywhere else): a thought comes back as a summary and is billed at its full
    length, which no byte of the body limits and those outputs do — so it is only there that a
    thinking block is a known one.
    """
    if _unknown(body, beta=beta, thoughts=spoken is not None) is not None:
        return None
    return _count(body, received=received, spoken=spoken)


def _count(body: Any, *, received: int, spoken: int | None) -> int:
    return max(longest_bytes(body), received) + MARGIN_TOKENS + (spoken or 0)


def weigh(
    model: Model,
    body: Any,
    *,
    output_tokens: int,
    received: int = 0,
    beta: str | None = None,
    spoken: int | None = None,
) -> WorstCases:
    """The two worst cases of one call: on what it carries and on the window of its model. The gate
    of the Core chooses (:class:`~ela.ports.WorstCases`).

    The two are the same one when the model was not measured since
    :data:`~ela.ports.COUNTED_SINCE` (:attr:`Model.measured_on`), when a beta or the form of the
    body is not known, and when the call is counted and is as long as the window leaves. Then, and
    only then, ``uncounted`` says which of them it is: one, the first in this order (M14.1e).
    """
    room = max(model.context_window - output_tokens, 0)
    window = _worst(model, room, output_tokens)
    if model.measured_on is None or model.measured_on < COUNTED_SINCE:
        why = f"ELA has no measure of {model.id} since {COUNTED_SINCE}"
    elif (unknown := _unknown(body, beta=beta, thoughts=spoken is not None)) is not None:
        why = f"ELA does not know {unknown}"
    else:
        counted = _count(body, received=received, spoken=spoken)
        if counted < room:
            return WorstCases(counted=_worst(model, counted, output_tokens), window=window)
        why = f"it is counted at {counted} input tokens, and the window leaves {room}"
    return WorstCases(counted=window, window=window, uncounted=why)


def _worst(model: Model, input_tokens: int, output_tokens: int) -> WorstCase:
    return WorstCase(
        amount=worst_cost(model, input_tokens=input_tokens, output_tokens=output_tokens),
        currency=CURRENCY,
        model=model.id,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


# --------------------------------------------------------------------------------------
# The closed world: every key, every kind of block, every beta ELA sends or lets through
# --------------------------------------------------------------------------------------

Finds = Callable[[Any, str], Iterator[str]]
"""What a form that is known does with a value and the place it is in, in words: **it says, in the
order they are written, the things it does not know**, and nothing for a value it knows. What it
says holds names — of a key where every other key is known, of a ``type`` — and **never a value**;
of a key whose value has another form it names the key (M14.1e, ADR 0091)."""


def _named(name: str) -> str:
    """A name somebody else wrote, as JSON writes it in ASCII: in quotes, and every character that
    commands a terminal, turns a line round or is not text as an escape of its own. Harmless where
    it is born, because the command line prints a reason as it is, and a lone surrogate would lose
    the whole of it (``result.not_text``). Cut at :data:`NAME_CHARS`, and it says so."""
    said = json.dumps(name[:NAME_CHARS])
    if len(name) <= NAME_CHARS:
        return said
    return f"{said} (the first {NAME_CHARS} of its {len(name)} characters)"


def _is(kind: type) -> Finds:
    """Exactly ``kind``: ``True`` is not a number here."""

    def finds(value: Any, at: str) -> Iterator[str]:
        if type(value) is not kind:
            yield f"the form of {at}"

    return finds


def _one_of(*values: str) -> Finds:
    def finds(value: Any, at: str) -> Iterator[str]:
        if not (isinstance(value, str) and value in values):
            yield f"the form of {at}"

    return finds


def _free(value: Any, at: str) -> Iterator[str]:
    """JSON the caller chooses — the input of a tool, its schema —: text, counted as text, and
    **not looked at**: it is the person's and the page's, and not even a key of it is named."""
    yield from ()


def _shape(
    what: str, required: Mapping[str, Finds], optional: Mapping[str, Finds] | None = None
) -> Finds:
    """An object, called ``what``, with every key of ``required``, any of ``optional``, and **no
    other**."""
    known = {**required, **(optional or {})}

    def finds(value: Any, at: str) -> Iterator[str]:
        if not isinstance(value, dict):
            yield f"the form of {at}"
        else:
            for key, one in value.items():
                if key in known:
                    yield from known[key](one, f'the key "{key}" of {what}')
                else:
                    yield f"the key {_named(key)} of {what}"
            for key in required:
                if key not in value:
                    yield f'{what} with no "{key}"'

    return finds


def _each(item: Finds) -> Finds:
    def finds(value: Any, at: str) -> Iterator[str]:
        if not isinstance(value, list):
            yield f"the form of {at}"
        else:
            for one in value:
                yield from item(one, f"an item of {at}")

    return finds


def _by_type(what: str, shapes: Mapping[str, Finds]) -> Finds:
    """An object of one of ``shapes``, chosen by its ``type`` and not by trying them all: an unknown
    type is named as a type, and an unknown key with the block it is in."""

    def finds(value: Any, at: str) -> Iterator[str]:
        if not isinstance(value, dict):
            yield f"the form of {at}"
        elif "type" not in value:
            yield f'{what} with no "type"'
        elif not isinstance(kind := value["type"], str):
            yield f'the form of the key "type" of {what}'
        elif kind not in shapes:
            yield f"the type {_named(kind)} of {what}"
        else:
            yield from shapes[kind](value, at)

    return finds


def _words(blocks: Finds) -> Finds:
    """Text, or a list of ``blocks``."""
    each = _each(blocks)

    def finds(value: Any, at: str) -> Iterator[str]:
        if type(value) is not str:
            yield from each(value, at)

    return finds


def _typed(
    what: str, kind: str, required: Mapping[str, Finds], optional: Mapping[str, Finds] | None = None
) -> dict[str, Finds]:
    """One entry of :func:`_by_type`: its ``type`` is what chose it."""
    return {kind: _shape(what, {"type": _is(str), **required}, optional)}


_TEXT: Final = _typed('a "text" block', "text", {"text": _is(str)})


def _text_in(where: str) -> Finds:
    return _words(_by_type(f"a block in {where}", _TEXT))


_EFFORT: Final = _shape('"output_config"', {"effort": _is(str)})
_TOOL_USE: Final = _typed(
    'a "tool_use" block', "tool_use", {"id": _is(str), "name": _is(str), "input": _free}
)
_TOOL_RESULT: Final = _typed(
    'a "tool_result" block',
    "tool_result",
    {"tool_use_id": _is(str), "content": _text_in('a "tool_result" block')},
    {"is_error": _is(bool)},
)
_THOUGHT: Final = _typed(
    'a "thinking" block', "thinking", {"thinking": _is(str), "signature": _is(str)}
)
_TOOL: Final = _shape("a tool", {"name": _is(str), "description": _is(str), "input_schema": _free})
_AN_EDIT: Final = 'an edit of "context_management"'
_KEPT: Final = _by_type(
    _AN_EDIT, _typed(_AN_EDIT, "clear_thinking_20251015", {"keep": _one_of("all")})
)
_THINKING: Final = _by_type(
    '"thinking"', _typed('"thinking"', "adaptive", {}, {"display": _is(str)})
)


def _envelope(*blocks: Mapping[str, Finds]) -> Finds:
    """The body of a call whose messages are made of ``blocks``."""
    known = {kind: shape for one in blocks for kind, shape in one.items()}
    message = _shape(
        "a message",
        {
            "role": _one_of("user", "assistant", "system"),
            "content": _words(_by_type("a block in a message", known)),
        },
        {"output_config": _EFFORT},
    )
    return _shape(
        "the call",
        {"model": _is(str), "max_tokens": _is(int), "messages": _each(message)},
        {
            "stream": _is(bool),
            "system": _text_in('"system"'),
            "tools": _each(_TOOL),
            "metadata": _shape('"metadata"', {"user_id": _is(str)}),
            "output_config": _EFFORT,
            "thinking": _THINKING,
            "context_management": _shape('"context_management"', {"edits": _each(_KEPT)}),
        },
    )


_CALL: Final = _envelope(_TEXT, _TOOL_USE, _TOOL_RESULT)
_CALL_OF_A_SESSION: Final = _envelope(_TEXT, _TOOL_USE, _TOOL_RESULT, _THOUGHT)


def _unknown(body: Any, *, beta: str | None, thoughts: bool) -> str | None:
    """The first thing of a call that is not in this module, or ``None``: a beta — one header with
    commas —, and then the form of the body. One: a second is read only once the
    first is in the list."""
    for one in (beta or "").split(","):
        if (name := one.strip()) and name not in BETAS:
            return f"the beta {_named(name)}"
    return next((_CALL_OF_A_SESSION if thoughts else _CALL)(body, "the call"), None)
