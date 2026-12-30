"""Which Anthropic models ELA uses, and how a vendor-independent hint chooses one (§25, §26).

``ProviderRequest.model_hint`` is a field of the domain, and the domain does not know a vendor's
model ids: the example in ``tests/domain/examples.py`` says ``"reasoning"``, not
``"claude-opus-5"``. Translating one into the other is the adapter's job, and the table below is
that translation — the two lists of §25 ("un modello molto potente può essere utilizzato per…" /
"un modello più economico può essere utilizzato per…") turned into code.

The table is **closed**: a hint nobody has mapped is an error before any byte leaves the machine
(ADR 0020 §5), never a silent fallback to the default. Routing the user somewhere they did not
ask, without a trace, is exactly what §33 forbids.

Facts about each model are from the official model overview; ADR 0086 holds the same table for
review, with the day a person last read the page — it revises the one of ADR 0067 §1, which revised
ADR 0061 §1, ADR 0057 §3 and ADR 0020 §4 — and ``tests/docs/test_adr_provider.py`` keeps the two
equal. **How much each model reasons is not a fact of the page but a choice of ELA's**
(:attr:`Model.effort`, M14.8), and the same table holds it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType
from typing import Final

__all__ = [
    "DEFAULT_MODEL",
    "EFFORT_LEVELS",
    "HAIKU_5_5",
    "MODELS",
    "OPUS_5_6",
    "PROFILES",
    "SMALLEST_OUTPUT_TOKENS",
    "SONNET_5_6",
    "Model",
    "model_for_hint",
]

OPUS_5_6: Final = "claude-opus-5-6"
SONNET_5_6: Final = "claude-sonnet-5-6"
HAIKU_5_5: Final = "claude-haiku-5-5"
"""Haiku 5.5, whose Claude API ID and alias are the same name (the models page, 2026-10-08)."""

DEFAULT_MODEL: Final = SONNET_5_6
"""The model that runs when a request names no profile at all.

Deliberately not the most capable one: the default is what starts when no one has thought about
cost, so it is the "balanced" profile. §25 gives the expensive model to planning, coding and
reasoning, and those arrive as profiles from whoever routes — the Model Router, which since M7.3
names a profile on **every** call it makes (ADR 0022 §3). So this is the answer for a
``ProviderRequest`` built outside that path, and nothing else.

It is a **constant, not a setting**: ``ELA_ANTHROPIC_MODEL`` was retired in M7.3 (ADR 0022 §8).
Choosing the model per kind of task is the routing table's job, and a variable that overrode the
default of one adapter while a table decided everything else would be a second, quieter policy.
"""

EFFORT_LEVELS: Final = ("low", "medium", "high", "xhigh", "max")
"""The values an effort may take, a model's own or a step's ``parameters["effort"]``. Every model
of :data:`MODELS` takes it since M14.6b (ADR 0067 §1): ELA does not ask whether a model does."""


@dataclass(frozen=True, slots=True)
class Model:
    """What ELA needs to know about a model before calling it."""

    id: str
    max_output_tokens: int
    context_window: int
    """Input and output of one call together, in tokens. The only upper bound on a call's input
    the documentation writes — an input that alone exceeds it is a ``400`` — and so the input side
    of the worst case a cap reserves for a call nobody counted (M14.1, ADR 0057; ADR 0091)."""
    effort: str
    """How much the model reasons when the step does not say: one of :data:`EFFORT_LEVELS`, sent
    with every call (M14.8, ADR 0086 §3). **No default**, so that whoever changes a model chooses
    again: the levels are the model's own, and the vendor's default moves with the model — high on
    the Sonnet before this one, medium on this one —, so a change of name alone would have made ELA
    reason less with nobody choosing it."""
    measured_on: date | None
    """The day a real call of ELA's to this model was found to be billed for fewer input tokens than
    the bytes it carried, with its row in ADR 0091; ``None`` if none was, and then its calls are
    weighed on the window, as they are when that day comes before
    :data:`~ela.ports.COUNTED_SINCE` (M14.1d). **No default**, so that a model that enters the table
    says which of the two it is."""


MODELS: Final[Mapping[str, Model]] = MappingProxyType(
    {
        OPUS_5_6: Model(
            OPUS_5_6,
            max_output_tokens=128_000,
            context_window=1_000_000,
            effort="medium",
            measured_on=date(2026, 12, 29),
        ),
        SONNET_5_6: Model(
            SONNET_5_6,
            max_output_tokens=128_000,
            context_window=1_000_000,
            effort="medium",
            measured_on=date(2026, 12, 29),
        ),
        HAIKU_5_5: Model(
            HAIKU_5_5,
            max_output_tokens=128_000,
            context_window=1_000_000,
            effort="medium",
            measured_on=date(2026, 12, 29),
        ),
    }
)
"""The three models the profiles name (M14.1, ADR 0057; M14.6, ADR 0061; M14.6b, ADR 0067; M14.8,
ADR 0086).

A model leaves with nothing left behind (M14.6b): no tombstone and no list of retired ids. An id
that is not here is a hint that names nothing, like any other, and the refusal says where it is
written.
What was spent on a model that left is read with the amounts written at the time — the ledger, the
reservations still open, the results —, never priced again from this table.

A model in this table is one a route can pin with a ``model_hint``: ``claude-opus-5`` costs more
than ``claude-opus-5-6``, and keeping it would be a spend no profile asked for.
``claude-fable-5-1`` stays out: it costs two and a half Opus 5.6 calls, and no profile of §25 asks
for it. The 30-day retention it needs is no longer a reason: Opus 5.6 needs it too (ADR 0086 §5)."""

SMALLEST_OUTPUT_TOKENS: Final = min(model.max_output_tokens for model in MODELS.values())
"""The output of the model of :data:`MODELS` that can produce the least (M14.6b, ADR 0067).

The default output budget is held under it when the settings are read (``AnthropicSettings``): a
budget every model can produce needs no clamp when a payload is built, and there is none. A budget
a step writes is another thing — a plan asks for it, and the payload refuses it on a model that
cannot produce it.
"""

PROFILES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "quality": OPUS_5_6,
        "reasoning": OPUS_5_6,
        "planning": OPUS_5_6,
        "coding": OPUS_5_6,
        "analysis": OPUS_5_6,
        "balanced": SONNET_5_6,
        "fast": HAIKU_5_5,
        "cheap": HAIKU_5_5,
        "classification": HAIKU_5_5,
        "extraction": HAIKU_5_5,
        "routine": HAIKU_5_5,
    }
)
"""``model_hint`` → model. The keys are §25's two lists, plus the middle the spec implies."""


def model_for_hint(hint: str | None) -> Model | None:
    """The model a hint asks for, or ``None`` if the hint names nothing (ADR 0020 §5).

    Three ways to name a model, in order: no hint at all is :data:`DEFAULT_MODEL`; a *profile* is
    what §25 talks about and what the router sends; a model id already in :data:`MODELS` is
    accepted as itself, so an operator can pin one in a route without inventing a profile for it.
    """
    if hint is None:
        return MODELS[DEFAULT_MODEL]
    if hint in PROFILES:
        return MODELS[PROFILES[hint]]
    return MODELS.get(hint)
