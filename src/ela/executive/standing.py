"""Where a project stands, in one word and in ELA's own sentence (M14.7, ADR 0084 §7; T6).

Pure, and kept nowhere: the word is read from the same facts and by the same function that says what
comes next (:mod:`ela.executive.moves`), so what a surface shows and what ELA does cannot part.

What ELA says and what somebody else said are two fields: ``what`` is ELA's, ``why`` may hold words
of Claude Code or of the project, and whoever shows it shows it as such.

**What comes next and what is said are two things in one place alone** (decision 215): a project
that asked to send its work to GitHub waits for that question until something came of it, and the
user is asked for an answer only while there is one to give. In between there is their yes, and it
is said until when it lasts and what holds the work.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Final

from ela.domain import (
    TO_GITHUB,
    Approval,
    ApprovalStatus,
    ErrorMetadata,
    LegBegan,
    LegEnded,
    LegTrade,
    ModelChosen,
    Noticed,
    PhoneSet,
    PlanProposed,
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
from ela.executive.remote import on_github
from ela.permissions import end_of_a_yes
from ela.ports import NOT_ANSWERED

__all__ = [
    "CAUSES",
    "Said",
    "SendingQuestion",
    "StageNow",
    "StageState",
    "ProjectStanding",
    "State",
    "Unreadable",
    "Waiting",
    "Yes",
    "choices_of",
    "cost_of",
    "model_of",
    "needed_of",
    "on_the_phone",
    "passed_last",
    "said_of",
    "sending_question",
    "stages_of",
    "whole_to_approve",
    "windows_of",
]


@dataclass(frozen=True, slots=True)
class Yes:
    """A yes that nothing came of yet: when it was ``given``, ``until`` when it lasts, and whether
    that is ``over``."""

    given: datetime
    until: datetime
    over: bool


@dataclass(frozen=True, slots=True)
class SendingQuestion:
    """The question of what would go to GitHub, read of its approval **every time, and kept
    nowhere** (decision 215). ``open`` is that somebody can answer it now; ``late`` that nobody did
    in time; ``yes`` the one that was said to it."""

    open: bool
    late: bool = False
    yes: Yes | None = None


def sending_question(
    asked: Approval, *, waits: bool, now: datetime, lasts: timedelta
) -> SendingQuestion:
    """Where a question stands. ``waits`` is whether its task still waits for the answer — one that
    was stopped can be told nothing any more, and its approval stays as it was —, and ``lasts`` how
    long a yes does from its answer."""
    if asked.status is ApprovalStatus.PENDING:
        late = asked.expires_at is not None and asked.expires_at <= now
        return SendingQuestion(open=waits and not late, late=late)
    if asked.status is not ApprovalStatus.GRANTED:
        return SendingQuestion(open=False)
    assert asked.responded_at is not None  # a store writes it with the answer
    until = end_of_a_yes(asked.responded_at, lasts)
    return SendingQuestion(open=False, yes=Yes(asked.responded_at, until, over=until <= now))


@dataclass(frozen=True, slots=True)
class ProjectStanding:
    """Where a project stands, read now. ``move`` is what comes next; ``going`` the leg that runs,
    if one does; ``held`` what keeps the Mac, or this project, from going on; ``sending`` the
    question of what would go to GitHub, while nothing came of it yet."""

    project: Project
    events: tuple[ProjectEvent, ...]
    questions: tuple[Question, ...]
    move: Move
    going: LegBegan | None
    held: ErrorMetadata | None
    sending: SendingQuestion | None = None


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
    it, until when, where there is an hour, what only the user can give, and the yes they gave
    already, where the work waits with it."""

    state: State
    what: str
    reason: str | None = None
    why: str = ""
    until: datetime | None = None
    needs: Needed | None = None
    yes: Yes | None = None


CAUSES: Final = {
    QuestionCause.PLAN_MUST_CHANGE: "project.plan_must_change",
    QuestionCause.PLAN_TOUCHED: "project.plan_must_change",
    QuestionCause.OUTSIDE_NEEDED: "project.outside_needed",
    QuestionCause.TO_BEGIN: "project.to_begin",
    QuestionCause.LOOK: "project.look",
    QuestionCause.STUCK: "project.stuck",
    QuestionCause.CHECK_FAILED: "project.check_failed",
    QuestionCause.BRANCH_MOVED: "project.branch_elsewhere",
    QuestionCause.CHECKS_SILENT: "project.checks_silent",
}
"""The code of each reason the work stops for the user."""

_NEEDS: Final = {
    Needed.MODEL: "choose its model",
    Needed.YES: "read its goal and its roadmap, and say yes or what to change",
    Needed.ANSWER: "answer its question",
    Needed.SENDING: "say yes or no to what would go to GitHub",
    Needed.RESUME: "mend what is wrong, then tell it to go on",
}
_OVER: Final = {
    Rest.DONE: (State.DONE, "every stage is done"),
    Rest.HALTED: (State.STOPPED, "you stopped it, and nothing goes on until you say so"),
    Rest.CLOSED: (State.CLOSED, "you closed it"),
}
_LATE: Final = "nobody answered in time what ELA asked about GitHub"
_HELD: Final = "it goes on by itself when this is over"
_HELD_WITH_A_YES: Final = (
    "you said yes to what would go to GitHub, and it goes on by itself when this is over"
)
_HELD_AND_OVER: Final = (
    "your yes to what would go to GitHub is over, and ELA asks you again when this Mac can go on"
)


def needed_of(standing: ProjectStanding) -> Needed | None:
    """What only the user can give now, if there is anything: **the one place that says it**, for
    what is shown and for what is told. An answer about GitHub is theirs to give while the question
    is open, and not a moment more."""
    move = standing.move
    if not isinstance(move, NeedsUser):
        return None
    if move.what is Needed.SENDING and (standing.sending is None or not standing.sending.open):
        return None
    return move.what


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
    needed = needed_of(standing)
    if isinstance(move, NeedsUser) and needed is not None:
        reason = move.code
        if needed is Needed.ANSWER:
            reason = CAUSES[still_waiting(standing.events, standing.questions)[0].cause]
        return Said(State.WAITS_FOR_YOU, _NEEDS[needed], reason, move.why, needs=needed)
    asked = standing.sending if isinstance(move, NeedsUser) else None
    if held is not None:
        yes = None if asked is None else asked.yes
        what = _HELD if yes is None else _HELD_AND_OVER if yes.over else _HELD_WITH_A_YES
        return Said(State.WAITS, what, held.code, held.message, yes=yes)
    if asked is not None and asked.late:  # the room finds it so within a minute, and says it
        return Said(State.WAITS, _LATE, NOT_ANSWERED)
    if isinstance(move, Wait):
        if move.until is None:
            return Said(State.WAITS, "it goes on by itself after a new login", move.code)
        return Said(State.WAITS, "it goes on by itself", move.code, until=move.until)
    return Said(State.WORKING, "it is about to go on")


_ON_GITHUB: Final = {
    LegTrade.PUSH: "ELA sends to GitHub",
    LegTrade.PULL_REQUEST: "ELA writes the pull request of",
    LegTrade.CHECKS: "ELA reads the checks on GitHub of",
}


def _many(standing: ProjectStanding) -> int:
    return len(_stages(standing.events))


def _doing(leg: LegBegan, standing: ProjectStanding) -> str:
    if leg.trade is LegTrade.PLAN:
        return "a session writes the goal and the roadmap"
    if leg.trade is LegTrade.WORK and not leg.session:
        return "ELA writes the goal and the roadmap down"
    of = "the work" if leg.stage is None else f"stage {leg.stage} of {_many(standing)}"
    if leg.trade in TO_GITHUB:
        return f"{_ON_GITHUB[leg.trade]} {of}"
    if leg.trade is LegTrade.WORK:
        return f"a session works on {of}"
    return f"ELA checks {of}" if leg.session else f"ELA takes the pictures of {of}"


def model_of(events: Sequence[ProjectEvent]) -> str | None:
    """The model the user chose last."""
    chosen = [one.fact.model for one in events if isinstance(one.fact, ModelChosen)]
    return chosen[-1] if chosen else None


def on_the_phone(events: Sequence[ProjectEvent]) -> bool:
    """Whether the user's phone sees the project: the last word they said of it, and until they say
    one it does."""
    said = [one.fact.open for one in events if isinstance(one.fact, PhoneSet)]
    return said[-1] if said else True


def whole_to_approve(standing: ProjectStanding) -> str | None:
    """The commit whose whole diff waits for the user's yes (ADR 0085 §9): the one at the end of
    ELA's branch on GitHub, once every stage is done, while the title of its pull request still says
    that the work goes on."""
    questions = {one.id: one for one in standing.questions}
    on, move = on_github(standing.events, questions), standing.move
    if on is None or on.off or on.pushed is None or not on.says_it_goes_on:
        return None
    done = isinstance(move, Over) and move.why is Rest.DONE
    return on.pushed.commit if done and on.approved != on.pushed.commit else None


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
    there is work on it: before the yes they are all to do. **What became of a number belongs to the
    roadmap it was in**: only a stage that is done keeps what was before the last proposal."""
    events = standing.events
    closed = stages_closed(events)
    proposed = [place for place, one in enumerate(events) if isinstance(one.fact, PlanProposed)]
    ours = events[proposed[-1] :] if proposed else ()
    begun = {one.fact.stage for one in ours if isinstance(one.fact, LegBegan)}
    found = []
    for number, stage in enumerate(_stages(events), 1):
        now = number == closed + 1 and number in begun
        state = StageState.NOW if now else StageState.TO_DO
        if number <= closed:
            state = StageState.DONE
        of_it = events if number <= closed else ours
        checks = [one.fact for one in of_it if isinstance(one.fact, StageChecked)]
        checked = next((one for one in reversed(checks) if one.stage == number), None)
        found.append(StageNow(number, stage, state, checked, _pictured(of_it, checked)))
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
