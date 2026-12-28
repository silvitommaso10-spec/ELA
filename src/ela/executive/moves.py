"""What comes next in a project, read from what happened to it (M14.7, ADR 0084 §4-§6).

Pure, and **the only place where it is decided**: the facts of a project and its questions go in,
one move comes out. Nothing is remembered between two calls, no state is kept in a column, and a
restart of ELA finds what a leg left as it left it. Who runs a leg asks here again, at the moment
it begins, and does what this says and nothing else: a plan of a task, whoever wrote it, names a
project and never a move.

**A stage is closed only by its check**, and by the user's word where there is something to see. No
answer of the user turns a no of the tests or of the judge into a yes: an answer goes back to a
session, and the stage is checked again, whole — **unless there is nothing new to check**: work that
is the very commit that passed is shown to the user again, and is not checked twice.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Final, TypeVar

from ela.domain import (
    QUESTION_CHARS,
    SILENT,
    TO_GITHUB,
    ChangeAsked,
    LegBegan,
    LegEnded,
    LegNamed,
    LegTrade,
    ModelChosen,
    PlanApproved,
    PlanProposed,
    PlanWritten,
    ProjectClosed,
    ProjectEvent,
    ProjectHalted,
    ProjectPlan,
    ProjectResumed,
    Question,
    QuestionCause,
    QuestionId,
    RemoteChecked,
    RemoteSays,
    RepositoryNamed,
    StageChecked,
    StageClosed,
    StagePictured,
    StageStopped,
    visible,
)
from ela.executive.remote import (
    CHOICES,
    OnGitHub,
    chosen,
    on_github,
    pushed_last,
    sending_asked,
)
from ela.ports import (
    BATTERY_LOW,
    BRANCH_MOVED,
    COPY_NOT_MADE,
    DISK_FULL,
    ELA_ITSELF,
    FENCE_NOT_HELD,
    FOLDER_CHANGED,
    FROM_OUTSIDE,
    GITHUB_BUSY,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    NAMES_TAKEN,
    NO_FENCE,
    NO_NETWORK,
    NOT_CLOSED,
    NOT_ON_SUBSCRIPTION,
    PLAN_UNKNOWN,
    PROVIDER_BUSY,
    SENDING_CHANGED,
    SESSION_STOPPED,
    WORK_REFUSED,
    WORK_REWRITTEN,
)

__all__ = [
    "AGAIN_AFTER",
    "AskUser",
    "CloseStage",
    "ELA_ASKS",
    "FINE",
    "Leg",
    "Move",
    "Needed",
    "NeedsUser",
    "Over",
    "PUT_THEM_BACK",
    "Rest",
    "TRIES",
    "Wait",
    "agreed",
    "answered_yes",
    "next_move",
    "plan_of",
    "stages_closed",
    "waiting",
    "where_to_look",
    "words_on",
]

TRIES: Final = 3
"""How many times the same stage may end without getting to its end before ELA stops and says so:
the second goes on from the same session, the last begins a new one, which does not bring the wrong
road with it."""
BLIND: Final = 2
"""How many times taking the pictures of a stage may break before ELA asks the user without them."""
AGAIN_AFTER: Final = timedelta(minutes=5)
"""How long ELA lets go by before it tries the network, or a busy provider, again."""

ELA_ASKS: Final = "ela"
"""The session of a question that no session asked."""
FINE: Final = "it is fine"
"""The one answer that lets a stage go on after ELA stopped at what is seen, or at files something
else starts. Every other answer is words for the session."""
PUT_THEM_BACK: Final = "put them back as they were"
"""The answer that makes ELA write again the two files the user said yes to."""

ASK_THE_MODEL: Final = frozenset({MODEL_GONE, FOLDER_CHANGED})
"""What makes ELA show the page of the model again: what the user said yes to there is not so any
more."""
BLOCKS: Final = frozenset(
    {
        COPY_NOT_MADE,
        ELA_ITSELF,
        FENCE_NOT_HELD,
        FROM_OUTSIDE,
        NAMES_TAKEN,
        NOT_CLOSED,
        NOT_ON_SUBSCRIPTION,
        NO_FENCE,
        PLAN_UNKNOWN,
    }
)
"""What does not let a leg begin, and time does not mend: ELA says it, and waits for the user to
tell it to try again."""
WAITS: Final = frozenset({GITHUB_BUSY, LIMITS_REACHED, LOGIN_EXPIRED, NO_NETWORK, PROVIDER_BUSY})
"""What goes by with time, or with a login: ELA waits, and goes on by itself."""
NO_FAULT: Final = (
    BLOCKS | WAITS | ASK_THE_MODEL | frozenset({BATTERY_LOW, DISK_FULL, SESSION_STOPPED})
)
"""The ends that say nothing of the stage: the same session goes on after, and no try is counted."""
TRIED_AGAIN: Final = frozenset(
    {BATTERY_LOW, BRANCH_MOVED, DISK_FULL, SENDING_CHANGED, SESSION_STOPPED}
)
"""The ends of a leg on GitHub after which what comes next is read again at once. **After any other
that time does not mend ELA waits for the user**: there nothing is tried three times (ADR 0085
§5)."""


class Needed(StrEnum):
    """What only the user can give."""

    MODEL = "model"
    YES = "yes"
    ANSWER = "answer"
    SENDING = "sending"
    """Their yes, or their no, to what would go to GitHub: an approval like the others."""
    RESUME = "resume"


class Rest(StrEnum):
    """Why nothing comes next."""

    DONE = "done"
    HALTED = "halted"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class Leg:
    """A leg to run. ``resume`` is the session it goes on from, ``answers`` and ``no`` are what it
    is told, ``commit`` is what a check is of, and ``allowed`` the files the user let it go on
    with. ``writes`` is whether ELA writes the two files first; without a ``session`` it does that
    and nothing more, and one of :attr:`LegTrade.CHECK` takes the pictures of work that passed.
    ``ready`` is, for the pull request, whether its title says that the work is over."""

    trade: LegTrade
    model: str
    stage: int | None = None
    resume: str | None = None
    answers: tuple[Question, ...] = ()
    no: str | None = None
    change: str | None = None
    commit: str | None = None
    allowed: tuple[str, ...] = ()
    writes: bool = False
    session: bool = True
    ready: bool = False


@dataclass(frozen=True, slots=True)
class AskUser:
    """ELA stops here and asks: ``text`` is ELA's, and ``choices`` too."""

    cause: QuestionCause
    text: str
    choices: tuple[str, ...]
    stage: int | None = None
    commit: str | None = None


@dataclass(frozen=True, slots=True)
class CloseStage:
    """The stage is done: ELA marks ``commit`` as the one what comes after goes on from.
    ``heard`` is the question whose answer said so, if there was one."""

    stage: int
    commit: str
    heard: QuestionId | None = None


@dataclass(frozen=True, slots=True)
class NeedsUser:
    """Nothing goes on until the user gives ``what``. ``code`` and ``why`` say what happened, when
    something did."""

    what: Needed
    code: str | None = None
    why: str = ""


@dataclass(frozen=True, slots=True)
class Wait:
    """Nothing goes on until ``until``, or — when it is ``None`` — until there is a new login."""

    code: str
    until: datetime | None


@dataclass(frozen=True, slots=True)
class Over:
    """Nothing comes next."""

    why: Rest


Move = Leg | AskUser | CloseStage | NeedsUser | Wait | Over


@dataclass(slots=True)
class _Seen:
    """One leg as the facts tell it."""

    number: int
    trade: LegTrade
    model: str
    session: str | None = None


@dataclass(slots=True)
class _Work:
    """What happened of one stage — or of the plan — since it began, and what it says to do."""

    tries: int = 0
    noes: list[str] = field(default_factory=list)
    untold: str | None = None
    """The reason of the last no, until a session ended its turn after it."""
    session: str | None = None
    model: str = ""
    commit: str | None = None
    allowed: tuple[str, ...] = ()
    checked: StageChecked | None = None
    """The check nothing came after."""
    passed: str | None = None
    """The commit of the last check, if it passed: it holds for that commit whatever came after."""
    pictured: StagePictured | None = None
    """The pictures of the work as it is, or why there are none."""
    blind: int = 0
    """How many times taking them broke, and what the last time said."""
    broke: str = ""
    stopped: StageStopped | None = None
    """The question of ELA's nothing came after."""
    says: str = ""
    """What the session that worked last wrote when it ended its turn, and why it did not go as it
    must, if it did not."""
    why: str = ""
    heard: bool = False
    """The session that worked last ended its turn, and said that it is done."""
    ready: bool = False
    """The session says that it is done, or ELA wrote what there was to write: to be checked."""
    fresh: bool = False
    """The next leg begins a new session, though there is one to go on from."""


_Kind = TypeVar("_Kind")


class _Story:
    """The facts of a project, and the questions they name."""

    def __init__(self, events: Sequence[ProjectEvent], questions: Sequence[Question]) -> None:
        self.events = tuple(events)
        self.facts = tuple(one.fact for one in events)
        self.questions = {one.id: one for one in questions}
        self.legs = self._legs()

    def last(self, kind: type[_Kind], before: int | None = None) -> tuple[int, _Kind | None]:
        """The last fact of this kind and its place, or −1 and ``None``."""
        for place in range(len(self.facts) if before is None else before, 0, -1):
            fact = self.facts[place - 1]
            if isinstance(fact, kind):
                return place - 1, fact
        return -1, None

    def on_github(self) -> OnGitHub | None:
        return on_github(self.events, self.questions)

    def _legs(self) -> dict[int, _Seen]:
        """Every leg by its number. A session keeps the model it was born with: a new one is for
        the sessions that come after."""
        legs: dict[int, _Seen] = {}
        models: dict[str, str] = {}
        chosen = ""
        for fact in self.facts:
            if isinstance(fact, ModelChosen):
                chosen = fact.model
            elif isinstance(fact, LegBegan):
                model = models.get(fact.resumed or "", chosen)
                legs[fact.number] = _Seen(fact.number, fact.trade, model, fact.resumed)
            elif isinstance(fact, LegNamed | LegEnded) and fact.session_id is not None:
                seen = legs[fact.number]
                seen.session = fact.session_id
                models.setdefault(fact.session_id, seen.model)
        return legs

    def unheard(self) -> tuple[Question, ...]:
        """The answers no session has heard yet, in the order of the questions. What the user told
        ELA of a stage that is done since is over with it: it is no work for the next one."""
        over: set[QuestionId] = set()
        asked: dict[int | None, list[QuestionId]] = {}
        for fact in self.facts:
            if isinstance(fact, StageStopped):
                asked.setdefault(fact.stage, []).append(fact.question_id)
                if chosen(self.questions.get(fact.question_id), fact.cause) is not None:
                    over.add(fact.question_id)  # it was for ELA alone
            elif isinstance(fact, StageClosed):
                over.update(asked.get(fact.stage, ()))
        return tuple(
            one
            for one in self.questions.values()
            if one.answer is not None and not one.heard_at and one.id not in over
        )


def answered_yes(question: Question) -> bool:
    """Whether the answer is the first of the choices ELA gave, word for word but for the capitals
    and what is around it. **Anything else is not a yes**: it is words for the session."""
    given, choices = question.answer or "", question.choices
    return bool(choices) and given.strip().strip(".").casefold() == choices[0].casefold()


def plan_of(events: Sequence[ProjectEvent]) -> PlanProposed | None:
    """The last goal and roadmap a session proposed."""
    return _Story(events, ()).last(PlanProposed)[1]


def agreed(events: Sequence[ProjectEvent]) -> PlanProposed | None:
    """The goal and the roadmap that hold: the last ones proposed, **if the user said yes to those
    very ones** and asked for no change since."""
    return _agreed(_Story(events, ()))


def _agreed(story: _Story) -> PlanProposed | None:
    proposed_at, proposed = story.last(PlanProposed)
    approved_at, approved = story.last(PlanApproved)
    changed_at, _ = story.last(ChangeAsked)
    if proposed is None or approved is None or min(proposed_at, approved_at) < changed_at:
        return None
    if approved_at < proposed_at or approved.fingerprint != proposed.fingerprint:
        return None
    return proposed


def waiting(events: Sequence[ProjectEvent], questions: Sequence[Question]) -> tuple[Question, ...]:
    """The questions of a project that wait for the user, in their order. **A change of the goal or
    of the roadmap is an answer to all that was asked before it**, and a project that is closed asks
    nothing: those stay without an answer, and hold nothing."""
    story = _Story(events, questions)
    return () if story.last(ProjectClosed)[1] is not None else _waiting(story)


def _waiting(story: _Story) -> tuple[Question, ...]:
    """**A question of ELA's is one once it is a fact**: ELA may have died before that, and an
    answer to it would close nothing. It is asked again, as the same one."""
    changed_at, _ = story.last(ChangeAsked)
    told = {one.question_id for one in story.facts if isinstance(one, StageStopped)}
    before = {one.number for one in story.facts[: changed_at + 1] if isinstance(one, LegBegan)}
    gone: set[QuestionId] = set()
    for place, fact in enumerate(story.facts):
        if isinstance(fact, LegEnded) and fact.number in before:
            gone.update(fact.asked)
        elif isinstance(fact, StageStopped) and place < changed_at:
            gone.add(fact.question_id)
    return tuple(
        one
        for one in story.questions.values()
        if one.answer is None
        and one.id not in gone
        and (one.session_id != ELA_ASKS or one.id in told)
    )


def stages_closed(events: Sequence[ProjectEvent]) -> int:
    """How many stages are done: they are the first ones, whatever became of the roadmap since."""
    return len({one.fact.stage for one in events if isinstance(one.fact, StageClosed)})


def where_to_look(events: Sequence[ProjectEvent]) -> tuple[tuple[str, ...], str | None]:
    """Where the session that worked last on the stage of now said that one looks, and the line that
    serves it: nowhere, when none has said it. What another roadmap had there is not of this one."""
    story = _Story(events, ())
    since = max(story.last(StageClosed)[0], story.last(PlanApproved)[0])
    for fact in reversed(story.facts[since + 1 :]):
        if isinstance(fact, LegEnded) and fact.done and fact.looks:
            return fact.looks, fact.serves
    return (), None


def words_on(
    events: Sequence[ProjectEvent], questions: Sequence[Question], stage: int
) -> tuple[Question, ...]:
    """What the user wrote on a stage, answering ELA, since their yes to the roadmap: in order, and
    without what was a yes, or a choice that is for ELA alone. For the one who judges it: a change
    they asked for has to be there."""
    story = _Story(events, questions)
    since = story.last(PlanApproved)[0] + 1
    asked = [
        story.questions.get(one.question_id)
        for one in story.facts[since:]
        if isinstance(one, StageStopped) and one.stage == stage
    ]
    return tuple(
        one
        for one in asked
        if one
        and one.answer is not None
        and not answered_yes(one)
        and chosen(one, one.cause) is None
    )


def next_move(
    events: Sequence[ProjectEvent],
    questions: Sequence[Question],
    *,
    now: datetime,
    login_at: datetime | None = None,
    asked: bool = True,
) -> Move:
    """What comes next. ``login_at`` is when the user last did the login of ELA's sessions. Without
    ``asked``, what comes next once the user has said yes to what waits for it: for the leg that
    was asked, when it begins."""
    story = _Story(events, questions)
    if story.last(ProjectClosed)[1] is not None:
        return Over(Rest.CLOSED)
    resumed_at, _ = story.last(ProjectResumed)
    if story.last(ProjectHalted)[0] > resumed_at:
        return Over(Rest.HALTED)
    chosen_at, chosen = story.last(ModelChosen)
    if chosen is None:
        return NeedsUser(Needed.MODEL)
    if _waiting(story):
        return NeedsUser(Needed.ANSWER)
    if asked and sending_asked(story.events) is not None:
        return NeedsUser(Needed.SENDING)
    ended_at, ended = story.last(LegEnded)
    there = ended is not None and story.legs[ended.number].trade in TO_GITHUB
    # Why the work could not go to one repository says nothing of the next they named.
    told_at = max(resumed_at, chosen_at, story.last(RepositoryNamed)[0] if there else -1)
    if ended is not None and ended.code is not None and ended_at > told_at:
        held = _held(ended, story.events[ended_at].at, now, login_at, there=there)
        if held is not None:
            return held
    plan = _agreed(story)
    if plan is not None:
        return _stage(story, plan.plan, chosen.model)
    if story.last(PlanProposed)[0] > story.last(ChangeAsked)[0]:
        return NeedsUser(Needed.YES)
    return _planning(story, chosen.model)


def _held(
    ended: LegEnded, at: datetime, now: datetime, login_at: datetime | None, *, there: bool
) -> Move | None:
    """What the end of the last leg makes everything wait for, if anything."""
    code = str(ended.code)
    if code in ASK_THE_MODEL:
        return NeedsUser(Needed.MODEL, code, ended.message)
    if code in BLOCKS:
        return NeedsUser(Needed.RESUME, code, ended.message)
    if code == LOGIN_EXPIRED:
        return None if login_at is not None and login_at > at else Wait(code, None)
    if code in WAITS:
        until = max(ended.returns_at or at, at + AGAIN_AFTER)  # a moment that is gone is no wait
        return Wait(code, until) if now < until else None
    if there and code not in TRIED_AGAIN:
        return NeedsUser(Needed.RESUME, code, ended.message)
    return None


def _planning(story: _Story, model: str) -> Move:
    """The session that writes the goal and the roadmap, or writes them again."""
    changed_at, changed = story.last(ChangeAsked)
    # A change goes on from the session that wrote the plan: it knows why it is as it is.
    before = [one for one in story.legs.values() if one.trade is LegTrade.PLAN and one.session]
    work = _read(story, changed_at + 1, LegTrade.PLAN, _Work())
    if work.session is None and before and not work.fresh:
        work.session, work.model = before[-1].session, before[-1].model
    if work.tries >= TRIES:
        return _stuck(None, story)
    return _going_on(
        story, work, Leg(LegTrade.PLAN, model, change=None if changed is None else changed.words)
    )


def _stage(story: _Story, plan: ProjectPlan, model: str) -> Move:
    """The stage that comes after the ones that are closed."""
    closed_at, _ = story.last(StageClosed)
    approved_at, _ = story.last(PlanApproved)
    number = stages_closed(story.events) + 1
    writes = story.last(PlanWritten)[0] < approved_at
    work = _read(story, max(closed_at, approved_at) + 1, LegTrade.WORK, _Work())
    on = story.on_github()
    if number > len(plan.stages):
        return _the_files_alone(work, story, model) if writes else _at_the_end(on, story, model)
    # A history the two files cannot be written on is put right by the session first: it hears why,
    # and ELA writes them on what it leaves, before the check looks for them.
    leg = Leg(LegTrade.WORK, model, number, writes=writes and work.untold is None)
    if work.stopped is not None:
        answered = _answered(story, work, number, leg)
        if answered is not None:
            return answered
    if work.checked is not None:
        said = _after_the_check(work.checked, work, plan, model, number, on=on)
        if said is not None:
            return said
    if work.passed is not None and work.commit == work.passed and _ended(work):
        # Nothing new to check, and nothing to be stuck at: this very work passed.
        there = _to_github(on, work.passed, model, number)
        if isinstance(there, AskUser):  # they wrote something at this question, and here it is
            text = _quoting(there.text, (_LAST_TIME, work.why), (_ITS_WORDS, work.says))
            return replace(there, text=text)
        return there or _the_same_again(work.passed, work, plan, model, number)
    if len(work.noes) > 1:
        return AskUser(QuestionCause.CHECK_FAILED, _two_noes(number, work.noes), (), number)
    if work.tries >= TRIES:
        return _stuck(number, story)
    if work.ready and work.commit is not None:
        if writes:
            return replace(leg, session=False)
        return Leg(LegTrade.CHECK, model, number, commit=work.commit, allowed=work.allowed)
    return _going_on(story, work, leg)


def _ended(work: _Work) -> bool:
    """Whether no session goes on with it: it is said to be done, or the tries are over."""
    return work.ready or work.tries >= TRIES


def _the_files_alone(work: _Work, story: _Story, model: str) -> Move:
    """Nothing is left to work on, and the two files are still the ones of before. No session hears
    a no of theirs: after two ELA says so, and does not try for ever."""
    if len(work.noes) + work.tries < 2:
        return Leg(LegTrade.WORK, model, writes=True, session=False)
    text = (
        "Nothing is left to work on, but the new goal and roadmap could not be written in the "
        "project, twice. Write anything here and ELA tries again; or ask for a change of the "
        "roadmap, with a stage that puts it right."
    )
    return AskUser(QuestionCause.STUCK, _quoting(text, (_LAST_TIME, work.why)), ())


def _read(story: _Story, since: int, trade: LegTrade, work: _Work) -> _Work:
    """What happened since ``since``, fact by fact."""
    for fact in story.facts[since:]:
        if isinstance(fact, StageStopped):
            if fact.cause in CHOICES and _for_ela_alone(story, fact):
                continue  # it is about GitHub, and the stage is as it was
            work.checked, work.stopped = None, fact
            work.tries, work.noes, work.untold, work.ready = 0, [], None, False
            work.fresh = fact.cause is QuestionCause.STUCK
        elif isinstance(fact, StageChecked):
            work.checked, work.stopped = fact, None
            work.passed = fact.commit if fact.passed else None
            if not fact.passed and fact.stops is None:
                _no(work, fact.why)
        elif isinstance(fact, RemoteChecked):
            if fact.says is RemoteSays.FAILED and work.passed == fact.commit:
                # A no like the others: the session hears it, and the stage is checked again, whole.
                work.checked, work.passed = None, None
                _no(work, _remote_no(fact))
        elif isinstance(fact, StagePictured):
            work.pictured = fact
        elif isinstance(fact, LegBegan | LegEnded) and story.legs[fact.number].trade in TO_GITHUB:
            continue  # what became of it is in the facts of its own
        elif isinstance(fact, LegBegan):
            work.stopped, work.allowed = None, _still_allowed(story, fact, work)
            # One that was cut goes on, though the user's word came between the work and it.
            work.ready = work.ready or fact.trade is LegTrade.CHECK
        elif isinstance(fact, LegEnded):
            leg = story.legs[fact.number]
            if leg.trade is trade:
                _worked(work, leg, fact)
            elif leg.trade is LegTrade.CHECK and work.passed and work.passed == work.commit:
                if fact.code is not None and fact.code not in NO_FAULT:  # it was for the pictures
                    work.blind, work.broke = work.blind + 1, fact.message
            elif leg.trade is LegTrade.CHECK and work.checked is None:
                work.tries += fact.code not in NO_FAULT  # it ended, and said nothing of the stage
    return work


def _for_ela_alone(story: _Story, asked: StageStopped) -> bool:
    """Whether the answer to a question about GitHub is one of ELA's choices, or is not there yet:
    any other is words for the session."""
    question = story.questions.get(asked.question_id)
    if question is None or question.answer is None:
        return True
    return chosen(question, asked.cause) is not None


def _remote_no(checked: RemoteChecked) -> str:
    """The no of GitHub as the session hears it: which job and which step, in the project's names.
    ELA did not take what they printed: GitHub keeps it somewhere ELA does not reach."""
    names = "\n".join(map(_marked, checked.failed))
    return (
        f"On GitHub, where the project's own workflows ran on the commit {checked.commit}, these "
        "did not pass — each is a job and the step where it stopped, by the names the project "
        f"gave them:\n{names}"
    )


def _still_allowed(story: _Story, began: LegBegan, work: _Work) -> tuple[str, ...]:
    """What the user let the check go on with holds for the check, and not for work done after."""
    if began.trade is not LegTrade.CHECK:
        return ()
    _, asked = story.last(StageStopped, story.facts.index(began))
    if asked is None or asked.commit != work.commit or work.commit is None:
        return work.allowed
    question = story.questions.get(asked.question_id)
    if question is None or not answered_yes(question):
        return work.allowed
    return _starts_of(story, asked.commit)


def _starts_of(story: _Story, commit: str | None) -> tuple[str, ...]:
    for fact in reversed(story.facts):
        if isinstance(fact, StageChecked) and fact.commit == commit and fact.starts:
            return fact.starts
    return ()


def _no(work: _Work, why: str) -> None:
    work.noes.append(why)
    work.untold, work.ready = why, False


def _worked(work: _Work, leg: _Seen, ended: LegEnded) -> None:
    """The end of a leg of work, or of the plan."""
    work.checked = work.stopped = work.pictured = None
    work.blind = 0
    if leg.session is not None:
        work.session, work.model, work.fresh = leg.session, leg.model, False
    work.commit = ended.commit or work.commit
    work.says, work.why = ended.text, ended.message
    work.heard = ended.code is None and ended.done
    work.ready = work.heard and work.commit is not None
    if ended.code is None:
        work.untold = None
        if not work.ready and not ended.asked:
            _in_vain(work)
    elif ended.code in (WORK_REFUSED, WORK_REWRITTEN):
        _no(work, ended.message)
    elif ended.code == MODEL_GONE:
        work.fresh = True
    elif ended.code not in NO_FAULT:
        _in_vain(work)


def _in_vain(work: _Work) -> None:
    """A try that did not get to its end: before the last one, a new session."""
    work.tries += 1
    work.fresh = work.tries == TRIES - 1


def _going_on(story: _Story, work: _Work, leg: Leg) -> Leg:
    """The next leg of the same work: from the same session, or from a new one."""
    fresh = work.fresh or work.session is None
    return Leg(
        leg.trade,
        leg.model if fresh else work.model,
        leg.stage,
        None if fresh else work.session,
        answers=story.unheard(),
        no=work.untold,
        change=leg.change,
        writes=leg.writes,
    )


def _answered(story: _Story, work: _Work, number: int, leg: Leg) -> Move | None:
    """What the user's answer to ELA's question says to do; ``None`` when it is words."""
    asked = work.stopped
    assert asked is not None
    question = story.questions.get(asked.question_id)
    if question is None or not answered_yes(question):
        return None
    if asked.cause is QuestionCause.PLAN_TOUCHED:
        return Leg(
            LegTrade.WORK, leg.model, number, answers=(question,), writes=True, session=False
        )
    commit = asked.commit
    if asked.cause is QuestionCause.LOOK and commit is not None:
        return CloseStage(number, commit, question.id)
    if asked.cause is QuestionCause.CHECK_FAILED and commit is not None:
        allowed = _starts_of(story, commit)
        return Leg(
            LegTrade.CHECK, leg.model, number, answers=(question,), commit=commit, allowed=allowed
        )
    return None


def _after_the_check(
    checked: StageChecked,
    work: _Work,
    plan: ProjectPlan,
    model: str,
    number: int,
    *,
    on: OnGitHub | None,
) -> Move | None:
    """What a check that nothing came after says to do; ``None`` when its no goes back. **Nothing
    leaves for GitHub before a yes of ELA's own check**, and the user looks at a stage once what is
    there has said its own."""
    if checked.stops is not None:
        text = f"Stage {number}, {_named(plan.stages[number - 1].title)}: {checked.why}"
        if checked.stops is QuestionCause.PLAN_TOUCHED:
            return AskUser(checked.stops, text, (PUT_THEM_BACK,), number, checked.commit)
        names = f"{text}. What it touches:\n" + "\n".join(map(_marked, checked.starts))
        if checked.starts and len(names) <= QUESTION_CHARS:
            return AskUser(checked.stops, names, (FINE,), number, checked.commit)
        # Nobody says yes to names they cannot read: these go back to the session.
        many = f"{text}: {len(checked.starts)} names, too many to show. Write what to do of them"
        return AskUser(checked.stops, many, (), number, checked.commit)
    if not checked.passed:
        return None
    there = _to_github(on, checked.commit, model, number)
    if there is not None:
        return there
    if not plan.stages[number - 1].pages:
        return CloseStage(number, checked.commit)
    if _to_picture(work):
        return Leg(LegTrade.CHECK, model, number, commit=checked.commit, session=False)
    text = _to_look_at(work, plan, number, "It passed every check there is.")
    text = _quoting(text, _started(work), _no_pictures(work))
    return AskUser(QuestionCause.LOOK, text, (FINE,), number, checked.commit)


def _to_github(
    on: OnGitHub | None, commit: str, model: str, stage: int | None
) -> Leg | AskUser | None:
    """What there is still to do on GitHub with ``commit``, which passed ELA's check: the branch,
    its pull request, what the checks say. ``None`` when there is nothing."""
    if on is None or on.off:
        return None
    leg = Leg(LegTrade.PUSH, model, stage, commit=commit, session=False)
    pulls = replace(leg, trade=LegTrade.PULL_REQUEST)
    if on.moved:
        text = (
            "ELA's branch on GitHub is not where ELA left it: somebody else wrote there. ELA takes "
            "nothing from it, merges nothing and forces nothing. Put it back, or delete it, and "
            f"answer «{CHOICES[QuestionCause.BRANCH_MOVED][0]}»; or let the project go on without "
            "GitHub, until you name its repository again."
        )
        choices = CHOICES[QuestionCause.BRANCH_MOVED]
        return AskUser(QuestionCause.BRANCH_MOVED, text, choices, stage, commit)
    if on.says_it_is_over and on.approved != commit:
        return pulls  # their yes was not to this: the title says so before anything else leaves
    if on.pushed is None or on.pushed.commit != commit or on.again:
        return leg
    if on.wants_a_pull:
        return pulls
    if on.checked is None:
        return replace(leg, trade=LegTrade.CHECKS)
    if on.checked.says in SILENT and on.let_by != commit and stage is not None:
        text = (
            f"Stage {stage} passed ELA's own check, and GitHub has not said its own: "
            f"{on.checked.why}. That is neither a yes nor a no. Look at them there; then let the "
            "stage go on without them, or have ELA look again. Anything else you write goes to the "
            "session as a change to make."
        )
        text = _quoting(text, ("What said nothing there:", "\n".join(on.checked.absent)))
        choices = CHOICES[QuestionCause.CHECKS_SILENT]
        return AskUser(QuestionCause.CHECKS_SILENT, text, choices, stage, commit)
    return None


def _at_the_end(on: OnGitHub | None, story: _Story, model: str) -> Move:
    """Every stage is done. What the user named a repository for goes there all the same, and their
    yes to the whole diff, **if it is to the very commit that is there**, is written in the title of
    the pull request. What the checks say of it is a fact, and stops nothing any more."""
    closed_at, last = story.last(StageClosed)
    if on is None or on.off or last is None:
        return Over(Rest.DONE)
    # A stage that was sent, and then taken off the roadmap, is there: ELA takes nothing back.
    after = pushed_last(story.events[closed_at + 1 :], on.repository)
    commit = last.commit if after is None else after
    left = _to_github(on, commit, model, None)
    if left is not None:
        return left
    if on.approved == commit and on.says_it_goes_on:
        return Leg(LegTrade.PULL_REQUEST, model, commit=commit, session=False, ready=True)
    return Over(Rest.DONE)


def _to_picture(work: _Work) -> bool:
    """Whether the pictures come before the question: until they were taken, or could not be."""
    return work.pictured is None and work.blind < BLIND


def _to_look_at(work: _Work, plan: ProjectPlan, number: int, how_it_is: str) -> str:
    stage = plan.stages[number - 1]
    return (
        f"Stage {number}, {_named(stage.title)}, has a part to look at: "
        f"{_named(_short(', '.join(stage.pages), PARTS_CHARS))}. {how_it_is} "
        f"{_of_the_pictures(work)} Is it as you want it? If it is not, write what to change."
    )


def _of_the_pictures(work: _Work) -> str:
    """What there is to look at beside the question. A picture that did not come is no yes and no
    no: it is said, with the other way to see the work."""
    there = work.pictured
    if there is not None and not there.missing:
        return "ELA took its pictures on a new copy of it: they are on the page of the project."
    some = "every picture" if there is not None and there.pictures else "a picture"
    return (
        f"ELA could not take {some} of it: to see it, take the work out of ELA with the command "
        "that the project shows."
    )


def _started(work: _Work) -> tuple[str, str]:
    """The line that started what was pictured, for :func:`_quoting`: it is a session's, it is in
    no commit, and it can show what the files do not."""
    line = None if work.pictured is None else work.pictured.serves
    return (
        "To show it, ELA started this line, which a session gave and is in no commit:",
        line or "",
    )


def _no_pictures(work: _Work) -> tuple[str, str]:
    """Why a picture is not there, for :func:`_quoting`: what broke it may be the project's."""
    there = work.pictured
    missing = (work.broke,) if there is None else there.missing
    many = f", the first {_REASONS} of {len(missing)}" if len(missing) > _REASONS else ""
    said = "\n".join(visible(_short(one, REASON_CHARS), lines=False) for one in missing[:_REASONS])
    return f"Why there is no picture{many}:", said


def _the_same_again(commit: str, work: _Work, plan: ProjectPlan, model: str, number: int) -> Move:
    """The work the user looked at, after what they wrote changed nothing of it: it passed already,
    and the user hears why it is the same from who left it so, in words that are seen to be its. **A
    session that broke did not hear them**, and it is not said to have. Without a part to look at
    there is nothing to ask: what they wrote was about GitHub, and there it is as it must be."""
    if not plan.stages[number - 1].pages:
        return CloseStage(number, commit)
    if _to_picture(work):  # it may have said another place to look
        return Leg(LegTrade.CHECK, model, number, commit=commit, session=False)
    how_it_is = (
        "The session heard you, and the work is the same, byte for byte, as the one you looked at: "
        "it passed every check there is, and ELA did not check it again."
        if work.heard
        else "ELA gave what you wrote to a session, and in "
        f"{TRIES} tries none said that it was done. The work is the same, byte for byte, as the "
        "one you looked at, which passed every check there is."
    )
    text = _quoting(
        _to_look_at(work, plan, number, how_it_is),
        _started(work),
        _no_pictures(work),
        (_LAST_TIME, work.why),
        (_ITS_WORDS, work.says),
    )
    return AskUser(QuestionCause.LOOK, text, (FINE,), number, commit)


def _quoting(text: str, *quotes: tuple[str, str]) -> str:
    """ELA's ``text``, and under it what is not ELA's: each quote after the words of ELA's that say
    what it is, **every line of it behind a mark**, because the one who asks is ELA and a line of
    the project's could ask something else. As much of each as there is room for, and said when it
    is not all; one that is empty is not there."""
    there = [(f"\n\n{whose}\n", said) for whose, said in quotes if said]
    for place, (whose, said) in enumerate(there):
        after = there[place + 1 :]
        room = QUESTION_CHARS - len(text) - sum(len(one) for one, _ in [(whose, ""), *after])
        text = f"{text}{whose}{_behind(said, room // (len(after) + 1))}"
    return text


def _behind(said: str, room: int) -> str:
    lines = [_marked(line) for line in said.splitlines()]
    whole = "\n".join(lines)
    if len(whole) <= room:
        return whole
    room -= len(_MORE)
    kept = []
    for line in lines:
        if room <= len(_MARK) + 1:
            break
        kept.append(line[: room - 1])
        room -= len(line) + 1
    return "\n".join([*kept, _MORE])


def _marked(line: str) -> str:
    return f"{_MARK}{visible(line, lines=False)}"


def _named(what: str) -> str:
    """What the roadmap calls something, inside a sentence of ELA's: on one line."""
    return f"«{visible(what, lines=False)}»"


_MARK: Final = "> "
_MORE: Final = f"{_MARK}…"
_LAST_TIME: Final = "What stopped it the last time:"
_ITS_WORDS: Final = "What the session wrote, in its own words:"
_REASONS: Final = 3
"""How many pictures that did not come are named, with why, in a question."""
PARTS_CHARS: Final = 500
"""How much of the names of what one looks at is in a question: what it asks has to be in it."""


def _short(text: str, most: int) -> str:
    return text if len(text) <= most else text[: most - 1] + "…"


def _two_noes(number: int, noes: Sequence[str]) -> str:
    """Both have to be in it, whatever one of them is long."""
    return _quoting(
        f"Stage {number} did not pass its check, twice, and ELA does not go on to the next one. "
        "Write what the session should do, or ask for a change of the roadmap.",
        *zip(_WHICH, noes, strict=False),
    )


REASON_CHARS: Final = 200
"""How much of why a picture did not come is in the question."""
_WHICH: Final = ("The first time:", "The second time:")


def _stuck(number: int | None, story: _Story) -> AskUser:
    """The question of a work that does not get to its end."""
    ended = story.last(LegEnded)[1]
    what = "The goal and the roadmap" if number is None else f"Stage {number}"
    text = (
        f"{what} did not get to the end in {TRIES} tries, the last one from a new session. "
        "Write what to do differently, and ELA tries again from there."
    )
    why = "" if ended is None else ended.message
    return AskUser(QuestionCause.STUCK, _quoting(text, (_LAST_TIME, why)), (), number)
