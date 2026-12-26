"""Where a project stands, in one word and in ELA's own sentence (M14.7, ADR 0084 §7; T6).

Pure, and kept nowhere: the word is read from the same facts and by the same function that says what
comes next (:mod:`ela.executive.moves`), so what a surface shows and what ELA does cannot part.

What ELA says and what somebody else said are two fields: ``what`` is ELA's, ``why`` may hold words
of Claude Code or of the project, and whoever shows it shows it as such.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Final

from ela.domain import (
    ErrorMetadata,
    LegBegan,
    LegEnded,
    LegTrade,
    ModelChosen,
    Noticed,
    PhoneSet,
    PlanWindow,
    Project,
    ProjectEvent,
    ProjectId,
    ProjectStage,
    Question,
    QuestionCause,
    SessionChoice,
    StageChecked,
    StagePictured,
)
from ela.executive.moves import Move, Needed, NeedsUser, Over, Rest, Wait, plan_of, stages_closed
from ela.executive.moves import waiting as still_waiting

__all__ = [
    "CAUSES",
    "Said",
    "StageNow",
    "StageState",
    "ProjectStanding",
    "State",
    "Unreadable",
    "Waiting",
    "choices_of",
    "cost_of",
    "for_the_pictures",
    "model_of",
    "on_the_phone",
    "passed_last",
    "said_of",
    "stages_of",
    "windows_of",
]


@dataclass(frozen=True, slots=True)
class ProjectStanding:
    """Where a project stands, read now. ``move`` is what comes next; ``going`` the leg that runs,
    if one does; ``held`` what keeps the Mac, or this project, from going on."""

    project: Project
    events: tuple[ProjectEvent, ...]
    questions: tuple[Question, ...]
    move: Move
    going: LegBegan | None
    held: ErrorMetadata | None


@dataclass(frozen=True, slots=True)
class Unreadable:
    """A project this ELA cannot read, and what is wrong in ELA's words. Nothing of it goes on, and
    nothing of it is touched."""

    project: Project
    why: str


class State(StrEnum):
    """The one word (T6): a closed list."""

    WORKING = "working"
    WAITS_FOR_YOU = "waits for you"
    WAITS = "waits"
    STOPPED = "stopped"
    DONE = "done"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class Waiting:
    """The questions that wait for the user, and the projects of which nobody can say whether they
    ask something."""

    questions: tuple[Question, ...]
    unreadable: tuple[Unreadable, ...]
    hours: Mapping[ProjectId, datetime]
    """When ELA looks again at whether to ring for the ones of a project, where it did not yet."""


@dataclass(frozen=True, slots=True)
class Said:
    """The word, ELA's sentence, the code of the reason if there is one, the words that came with
    it, until when, where there is an hour, and what only the user can give."""

    state: State
    what: str
    reason: str | None = None
    why: str = ""
    until: datetime | None = None
    needs: Needed | None = None


CAUSES: Final = {
    QuestionCause.PLAN_MUST_CHANGE: "project.plan_must_change",
    QuestionCause.PLAN_TOUCHED: "project.plan_must_change",
    QuestionCause.OUTSIDE_NEEDED: "project.outside_needed",
    QuestionCause.TO_BEGIN: "project.to_begin",
    QuestionCause.LOOK: "project.look",
    QuestionCause.STUCK: "project.stuck",
    QuestionCause.CHECK_FAILED: "project.check_failed",
}
"""The code of each reason the work stops for the user."""

_NEEDS: Final = {
    Needed.MODEL: "choose its model",
    Needed.YES: "read its goal and its roadmap, and say yes or what to change",
    Needed.ANSWER: "answer its question",
    Needed.RESUME: "mend what is wrong, then tell it to go on",
}
_OVER: Final = {
    Rest.DONE: (State.DONE, "every stage is done"),
    Rest.HALTED: (State.STOPPED, "you stopped it, and nothing goes on until you say so"),
    Rest.CLOSED: (State.CLOSED, "you closed it"),
}


def said_of(standing: ProjectStanding) -> Said:
    """Where it stands. What goes now comes before what comes next: a leg that is ending is still
    a leg."""
    move, held = standing.move, standing.held
    code, why = (None, "") if held is None else (held.code, held.message)
    if isinstance(move, Over) and move.why is not Rest.DONE:
        state, what = _OVER[move.why]
        needs = Needed.RESUME if move.why is Rest.HALTED else None
        return Said(state, what, code, why, needs=needs)
    if standing.going is not None:
        return Said(State.WORKING, _doing(standing.going, standing))
    if isinstance(move, Over):
        return Said(*_OVER[move.why], code, why)
    if isinstance(move, NeedsUser):
        reason = move.code
        if move.what is Needed.ANSWER:
            reason = CAUSES[still_waiting(standing.events, standing.questions)[0].cause]
        return Said(State.WAITS_FOR_YOU, _NEEDS[move.what], reason, move.why, needs=move.what)
    if held is not None:
        return Said(State.WAITS, "it goes on by itself when this is over", held.code, held.message)
    if isinstance(move, Wait):
        if move.until is None:
            return Said(State.WAITS, "it goes on by itself after a new login", move.code)
        return Said(State.WAITS, "it goes on by itself", move.code, until=move.until)
    return Said(State.WORKING, "it is about to go on")


def _doing(leg: LegBegan, standing: ProjectStanding) -> str:
    if leg.trade is LegTrade.PLAN:
        return "a session writes the goal and the roadmap"
    of = f"stage {leg.stage} of {len(_stages(standing.events))}"
    if leg.trade is LegTrade.WORK:
        return f"a session works on {of}"
    if for_the_pictures(leg, standing.events):
        return f"ELA takes the pictures of {of}"
    return f"ELA checks {of}"


def for_the_pictures(leg: LegBegan, events: Sequence[ProjectEvent]) -> bool:
    """Whether the work had passed its check when this leg of a check began. What this very leg said
    of it does not count: it is still checking, and has not ended."""
    facts = [one.fact for one in events]
    works = [one.commit for one in facts if isinstance(one, LegEnded) and one.commit]
    before = [one for one in facts if isinstance(one, StageChecked) and one.number != leg.number]
    return before[-1:] != [] and before[-1].passed and works[-1:] == [before[-1].commit]


def model_of(events: Sequence[ProjectEvent]) -> str | None:
    """The model the user chose last."""
    chosen = [one.fact.model for one in events if isinstance(one.fact, ModelChosen)]
    return chosen[-1] if chosen else None


def on_the_phone(events: Sequence[ProjectEvent]) -> bool:
    """Whether the user's phone sees the project: the last word they said of it, and until they say
    one it does."""
    said = [one.fact.open for one in events if isinstance(one.fact, PhoneSet)]
    return said[-1] if said else True


def passed_last(events: Sequence[ProjectEvent]) -> str | None:
    """The last commit that passed its check: what the user may take out of ELA. Work that did not
    pass is offered to nobody, because nothing looked at all of what it would start."""
    checks = [one.fact for one in events if isinstance(one.fact, StageChecked)]
    return next((one.commit for one in reversed(checks) if one.passed), None)


class StageState(StrEnum):
    """A stage is done when its check and the user's word say so, and never by a session's."""

    DONE = "done"
    NOW = "now"
    TO_DO = "to do"


@dataclass(frozen=True, slots=True)
class StageNow:
    """A stage of the roadmap that was proposed last, where it stands, the last check of it, and
    what was taken pictures of: **of the very commit that check passed**, and of no other."""

    number: int
    stage: ProjectStage
    state: StageState
    checked: StageChecked | None
    pictured: StagePictured | None = None


def _stages(events: Sequence[ProjectEvent]) -> tuple[ProjectStage, ...]:
    proposed = plan_of(events)
    return () if proposed is None else proposed.plan.stages


def stages_of(standing: ProjectStanding) -> tuple[StageNow, ...]:
    """The roadmap, stage by stage. The one of now is the first that is not done, and only while
    there is work on it: before the yes they are all to do."""
    events = standing.events
    closed = stages_closed(events)
    begun = {one.fact.stage for one in events if isinstance(one.fact, LegBegan)}
    last = {one.fact.stage: one.fact for one in events if isinstance(one.fact, StageChecked)}
    found = []
    for number, stage in enumerate(_stages(events), 1):
        now = number == closed + 1 and number in begun
        state = StageState.NOW if now else StageState.TO_DO
        if number <= closed:
            state = StageState.DONE
        checked = last.get(number)
        found.append(StageNow(number, stage, state, checked, _pictured(events, checked)))
    return tuple(found)


def _pictured(events: Sequence[ProjectEvent], checked: StageChecked | None) -> StagePictured | None:
    if checked is None or not checked.passed:
        return None
    of_it = [
        one.fact
        for one in events
        if isinstance(one.fact, StagePictured)
        and (one.fact.stage, one.fact.commit) == (checked.stage, checked.commit)
    ]
    return of_it[-1] if of_it else None


def choices_of(events: Sequence[ProjectEvent]) -> tuple[SessionChoice, ...]:
    """What the sessions decided by themselves, and said so (T1), in order."""
    return tuple(
        one for event in events if isinstance(event.fact, LegEnded) for one in event.fact.choices
    )


def windows_of(events: Sequence[ProjectEvent]) -> tuple[PlanWindow, ...]:
    """Where the windows of the user's plan were, the last time a session was told."""
    told = [one.fact.windows for one in events if isinstance(one.fact, LegEnded)]
    return next((one for one in reversed(told) if one), ())


def cost_of(events: Sequence[ProjectEvent]) -> Decimal | None:
    """What the sessions cost, as Claude Code declares it and nobody charges it; ``None`` where no
    session said it. **The one place where it is summed**: a session that goes on says the cost of
    the whole of it again, so of each session the last word counts, and once."""
    last: dict[str, Decimal] = {}
    for event in events:
        fact = event.fact
        if isinstance(fact, LegEnded) and fact.cost is not None:
            told = _amount(fact.cost)
            if told is not None:
                last[fact.session_id or f"leg {fact.number}"] = told
        elif isinstance(fact, Noticed) and fact.cost is not None:
            told = _amount(fact.cost)
            if told is not None:  # who judged whether the bell rang (§10): a session of its own
                last[f"notice {event.id}"] = told
    return sum(last.values(), Decimal(0)) if last else None


def _amount(told: str) -> Decimal | None:
    try:
        one = Decimal(told)
    except InvalidOperation:
        return None
    return one if one.is_finite() else None
