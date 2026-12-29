"""What a leg of a session says of itself, read and named (M14.7, ADR 0083 §7).

Pure: what Claude Code wrote comes in as plain values, and an ELA's word goes out. Every field is
one the measure saw at the version of the lock; a message in a form nobody measured is
:data:`~ela.ports.SESSION_BROKE` with what it carried, and never a guess.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from ela.domain import (
    CHOICE_CHARS,
    CHOICES_MOST,
    QUESTION_CHARS,
    ErrorMetadata,
    PlanWindow,
    QuestionCause,
)
from ela.infrastructure.machine.fences.gestures import Gesture
from ela.infrastructure.machine.fences.shown import is_seen
from ela.ports import (
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    NO_NETWORK,
    NOT_ON_SUBSCRIPTION,
    PLAN_UNKNOWN,
    PROVIDER_BUSY,
    RECORD_GONE,
    SESSION_BROKE,
    SESSION_SILENT,
    AskedQuestion,
    PlanModel,
)

__all__ = [
    "ASK",
    "QUESTIONS_MOST",
    "Said",
    "asked",
    "error_of",
    "inert",
    "listed",
    "refused_account",
    "refused_model",
    "windows_of",
]

QUESTIONS_MOST: Final = 4
"""How many questions one leg may leave: more is a form to fill, not a question."""
FIRST_PARTY: Final = "firstParty"
"""``apiProvider`` of an account of Anthropic's own service: no cloud provider in between."""
PLANS: Final = frozenset({"Claude Pro", "Claude Max"})
"""The plans of one person, as Claude Code names them. Closed: an account whose plan it does not
know — one with no plan among them — is «Claude subscription» (measured on 2026-12-25 with 2.1.358).
A plan of an organization may be paid by use, and is not here. **Not measured**: how it names Ultra,
which there is — the program has «Pro, Max, and Ultra plans» among its words, and no name of an
account's with it (2026-12-26)."""
A_KEY: Final = "Claude API"
"""What Claude Code calls an account that is a key, and no plan at all."""
_DEFAULT: Final = "default"
NAME_CHARS: Final = 100
SAYS_CHARS: Final = 300
PLAN_CHARS: Final = 60
"""How much of the name of a plan ELA does not know is shown."""

ASK: Final = Gesture(
    "ask",
    "Stop and ask the person this project is for. Only for two causes: `plan_must_change`, the "
    "goal or the roadmap cannot be kept as they are; `outside_needed`, it takes money, an account, "
    "a credential, something outside the fence. Everything else you decide yourself. Your work "
    "stops here, and goes on when the answer comes, maybe days later. Never ask for a password.",
    {
        "type": "object",
        "properties": {
            "cause": {"type": "string", "enum": ["plan_must_change", "outside_needed"]},
            "question": {"type": "string"},
            "choices": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["cause", "question"],
        "additionalProperties": False,
    },
)


@dataclass(slots=True)
class Said:
    """What the messages of a leg carried, as they came."""

    windows: dict[str, PlanWindow] = field(default_factory=dict)
    """Where each window of the plan stood, by its name: the last word on each."""
    silent: bool = False
    """Whether ELA ended it because it gave no sign."""
    limits: Mapping[str, Any] | None = None
    """The last ``rate_limit_event``, when it said that the plan's window is used up."""
    trouble: str | None = None
    """The ``error`` of the last message of an API error."""
    status: int | None = None
    """The HTTP status of the call that failed, on the result."""
    failed: bool = True
    """Whether the result said it failed; true until there is a result."""
    subtype: str = "no result"
    foreign: bool = False
    """Whether the session said it has a key, or tools that are not ELA's."""
    record_gone: bool = False
    """Whether Claude Code said that it has no record of the session it was to go on from."""


def inert(text: str, most: int) -> str:
    """A text of the session's as one can show it: no character that is not seen, and cut."""
    kept = "".join(one for one in text if is_seen(one) or one == "\n")
    return kept.strip()[:most].strip()


def asked(arguments: Mapping[str, Any], freely: QuestionCause | None = None) -> AskedQuestion | str:
    """The question of one call of :data:`ASK`, or why it is not one, for the session. With
    ``freely`` that is its cause, and it asks what it likes."""
    causes = {
        "plan_must_change": QuestionCause.PLAN_MUST_CHANGE,
        "outside_needed": QuestionCause.OUTSIDE_NEEDED,
    }
    cause = freely or causes.get(str(arguments.get("cause")))
    if cause is None:
        return f"not asked: the cause is one of {', '.join(causes)}. Anything else is yours."
    text = inert(str(arguments.get("question", "")), QUESTION_CHARS)
    if not text:
        return "not asked: the question is empty"
    offered = arguments.get("choices") or ()
    given = [inert(str(one), CHOICE_CHARS) for one in offered] if _is_a_list(offered) else []
    choices = tuple(dict.fromkeys(one for one in given if one))[:CHOICES_MOST]
    return AskedQuestion(cause=cause, text=text, choices=choices)


def _is_a_list(value: object) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str)


def refused_account(account: Mapping[str, Any]) -> ErrorMetadata | None:
    """Whether Claude Code started on the user's plan: before any word is said to it.

    Two fields of the account are read, by name. Beside them there is the user's address, and it is
    neither read nor written anywhere."""
    plan, provider = account.get("subscriptionType"), account.get("apiProvider")
    named = " ".join(inert(plan, PLAN_CHARS).split()) if isinstance(plan, str) else ""
    if named in ("", A_KEY) or provider != FIRST_PARTY:
        return ErrorMetadata(
            code=NOT_ON_SUBSCRIPTION,
            message="Claude Code did not start on a subscription: nothing was asked of it",
        )
    if plan not in PLANS:
        known = " and ".join(sorted(PLANS))
        return ErrorMetadata(
            code=PLAN_UNKNOWN,
            message=f"the plan is «{named}», and ELA knows {known}: nothing was asked of it",
        )
    return None


def _of_the_plan(models: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Claude Code adds to its list whatever it was started with, as a model of its own name: a
    model of the plan has a name for people that is not its id."""
    return [one for one in models if one.get("displayName") != one.get("value")]


def refused_model(models: Sequence[Mapping[str, Any]], model: str) -> ErrorMetadata | None:
    """Whether the model the user chose is among those of their plan."""
    there = _of_the_plan(models)
    if not any(model in (one.get("value"), one.get("resolvedModel")) for one in there):
        return ErrorMetadata(
            code=MODEL_GONE,
            message="the model of this project is not among those of the plan any more",
        )
    return None


def listed(models: Sequence[Mapping[str, Any]]) -> tuple[PlanModel, ...]:
    """The models of the plan by their own ids, each once, the one Claude Code would take first:
    it lists that one twice, as «default» and by its name, and its name is what a person knows."""
    found: dict[str, PlanModel] = {}
    there = _of_the_plan(models)
    for one in sorted(there, key=lambda one: one.get("value") != _DEFAULT):
        id = inert(str(one.get("resolvedModel") or one.get("value") or ""), NAME_CHARS)
        name = inert(str(one.get("displayName") or id), NAME_CHARS)
        says = inert(str(one.get("description") or ""), SAYS_CHARS)
        twin = found.get(id)
        if id and id != _DEFAULT and (twin is None or twin.first):
            found[id] = PlanModel(id, name, says, one.get("value") == _DEFAULT or twin is not None)
    return tuple(found.values())


def windows_of(told: Mapping[str, Any]) -> tuple[PlanWindow, ...]:
    """The windows of the plan, as the provider says they stand, from the raw words of a
    ``rate_limit_event``: the SDK has a field for one of them, and Claude Code leaves it empty — it
    was «not told» of every leg on 2026-12-26 —, while ``unifiedWindows`` names each with the part
    that is used and when it comes back (decision 127 of M14.7)."""
    named = told.get("unifiedWindows")
    if not isinstance(named, Mapping):
        return ()
    return tuple(
        _window(name, one.get("utilization"), one.get("resetsAt"))
        for name, one in named.items()
        if name and isinstance(one, Mapping)
    )


def _window(name: object, used: object, back: object) -> PlanWindow:
    part = float(used) if isinstance(used, int | float) and used >= 0 else None
    name = inert(str(name), NAME_CHARS) or "?"
    return PlanWindow(name=name, used=part, returns_at=_moment(back))


def error_of(said: Said) -> tuple[ErrorMetadata | None, datetime | None]:
    """How the leg went wrong, if it did, and when a used-up window comes back."""
    if said.foreign:
        words = "Claude Code named a key, or tools that are not ELA's"
        return _error(NOT_ON_SUBSCRIPTION, words), None
    if said.silent:
        words = "the session gave no sign for too long, and ELA ended it"
        return _error(SESSION_SILENT, words), None
    if not said.failed:
        return None, None
    if said.record_gone:
        return _error(RECORD_GONE, "Claude Code has no record of that session any more"), None
    if said.trouble == "rate_limit" or said.limits is not None:
        back = (said.limits or {}).get("resetsAt")
        return _error(LIMITS_REACHED, "the plan's window is used up"), _moment(back)
    if said.trouble == "authentication_failed":
        return _error(LOGIN_EXPIRED, "the provider does not take the login"), None
    if said.trouble == "model_not_found":
        return _error(MODEL_GONE, "the provider does not have the model of this project"), None
    if isinstance(said.status, int) and said.status >= 500:
        return _error(PROVIDER_BUSY, f"the provider answered {said.status}"), None
    if said.trouble == "server_error" and said.status is None:
        return _error(NO_NETWORK, "the provider could not be reached"), None
    return (
        _error(SESSION_BROKE, f"the session ended {said.subtype}: {said.trouble} {said.status}"),
        None,
    )


def _moment(told: object) -> datetime | None:
    """A moment of the provider's, in seconds. One written in any other way is no moment: a leg
    has questions to bring back, and does not fall over a number."""
    try:
        return datetime.fromtimestamp(told, UTC) if isinstance(told, int) else None
    except (OverflowError, OSError, ValueError):
        return None


def _error(code: str, message: str) -> ErrorMetadata:
    return ErrorMetadata(code=code, message=message)
