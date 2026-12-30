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
  known here is weighed on the window.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Callable, Mapping, Sequence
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
    if not _known(body, thoughts=spoken is not None) or not _known_betas(beta):
        return None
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

    The two are the same one when the form of the body is not known, and when the model was not
    measured since :data:`~ela.ports.COUNTED_SINCE` (:attr:`Model.measured_on`).
    """
    room = max(model.context_window - output_tokens, 0)
    window = _worst(model, room, output_tokens)
    measured = model.measured_on is not None and model.measured_on >= COUNTED_SINCE
    counted = counted_input(body, received=received, beta=beta, spoken=spoken) if measured else None
    if counted is None or counted >= room:
        return WorstCases(counted=window, window=window)
    return WorstCases(counted=_worst(model, counted, output_tokens), window=window)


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

Known = Callable[[Any], bool]


def _is(kind: type) -> Known:
    """Exactly ``kind``: ``True`` is not a number here."""
    return lambda value: type(value) is kind


def _one_of(*values: str) -> Known:
    return lambda value: isinstance(value, str) and value in values


def _free(value: Any) -> bool:
    """JSON the caller chooses — the input of a tool, its schema —: text, counted as text."""
    return True


def _shape(required: Mapping[str, Known], optional: Mapping[str, Known] | None = None) -> Known:
    """An object with every key of ``required``, any of ``optional``, and **no other**."""
    known = {**required, **(optional or {})}

    def check(value: Any) -> bool:
        return (
            isinstance(value, dict)
            and required.keys() <= value.keys() <= known.keys()
            and all(known[key](one) for key, one in value.items())
        )

    return check


def _each(known: Known) -> Known:
    return lambda value: isinstance(value, list) and all(known(one) for one in value)


def _any(kinds: Sequence[Known]) -> Known:
    return lambda value: any(known(value) for known in kinds)


_TEXT: Final = _shape({"type": _one_of("text"), "text": _is(str)})
_WORDS: Final = _any((_is(str), _each(_TEXT)))
_EFFORT: Final = _shape({"effort": _is(str)})
_TOOL_USE: Final = _shape(
    {"type": _one_of("tool_use"), "id": _is(str), "name": _is(str), "input": _free}
)
_TOOL_RESULT: Final = _shape(
    {"type": _one_of("tool_result"), "tool_use_id": _is(str), "content": _WORDS},
    {"is_error": _is(bool)},
)
_THOUGHT: Final = _shape({"type": _one_of("thinking"), "thinking": _is(str), "signature": _is(str)})
_TOOL: Final = _shape({"name": _is(str), "description": _is(str), "input_schema": _free})
_KEPT: Final = _shape({"type": _one_of("clear_thinking_20251015"), "keep": _one_of("all")})


def _envelope(*blocks: Known) -> Known:
    """The body of a call whose messages are made of ``blocks``."""
    message = _shape(
        {
            "role": _one_of("user", "assistant", "system"),
            "content": _any((_is(str), _each(_any(blocks)))),
        },
        {"output_config": _EFFORT},
    )
    return _shape(
        {"model": _is(str), "max_tokens": _is(int), "messages": _each(message)},
        {
            "stream": _is(bool),
            "system": _WORDS,
            "tools": _each(_TOOL),
            "metadata": _shape({"user_id": _is(str)}),
            "output_config": _EFFORT,
            "thinking": _shape({"type": _one_of("adaptive")}, {"display": _is(str)}),
            "context_management": _shape({"edits": _each(_KEPT)}),
        },
    )


_CALL: Final = _envelope(_TEXT, _TOOL_USE, _TOOL_RESULT)
_CALL_OF_A_SESSION: Final = _envelope(_TEXT, _TOOL_USE, _TOOL_RESULT, _THOUGHT)


def _known(body: Any, *, thoughts: bool) -> bool:
    return (_CALL_OF_A_SESSION if thoughts else _CALL)(body)


def _known_betas(beta: str | None) -> bool:
    """Every name of an ``anthropic-beta``, one header with commas, is one of :data:`BETAS`."""
    return {one.strip() for one in (beta or "").split(",")} - {""} <= BETAS
