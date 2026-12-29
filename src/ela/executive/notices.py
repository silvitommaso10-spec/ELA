"""What there is to tell the user of a project, and when the bell rings for it (M14.7, ADR 0084 §10;
T8, T9). Pure: the facts of a project go in, what to do comes out, and nothing is remembered.

**The hour never decides alone.** Whether to ring is judged, each time, by a short session that
hears one card of facts and answers in one form. What is not a judgement is here, in code, before it
and after it: what the user asked for is applied as it is; a question is never silent — it rings, or
it has its hour, and is put off twice at most —; a ring that did not arrive is no ring, and is rung
again; and when nobody can judge, a question rings and the rest is in the report.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Final

from ela.domain import (
    BESIDE_THE_WORK,
    LINE_CHARS,
    LegBegan,
    LegEnded,
    LegNamed,
    NoticeBefore,
    NoticeCard,
    Noticed,
    NoticeOutcome,
    NoticeReason,
    NoticeSaid,
    NoticeVoice,
    NoticeWhat,
    NoticeWish,
    NoticeWishDropped,
    NoticeWished,
    NoticeWord,
    PlanProposed,
    ProjectClosed,
    ProjectEvent,
    ProjectEventId,
    Question,
    QuestionCause,
    SendingAsked,
    StageClosed,
    StageStopped,
    visible,
)
from ela.executive.moves import Needed, Over, Rest, Wait, plan_of, stages_closed, waiting
from ela.executive.standing import ProjectStanding, needed_of, on_the_phone, windows_of
from ela.ports import (
    GITHUB_BUSY,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    NO_NETWORK,
    PROVIDER_BUSY,
)

__all__ = [
    "HERE_FOR",
    "HOURS_MOST",
    "LEARNS_FROM",
    "OUT_OF_FORM",
    "PUT_OFF_MOST",
    "RING_OR_NOT",
    "Decided",
    "Notice",
    "Told",
    "HAPPENED",
    "before_the_judge",
    "card_of",
    "card_said",
    "judged",
    "learnt",
    "not_arrived",
    "put_off",
    "still_waits",
    "told_of",
    "to_tell",
    "wishes_of",
    "without_the_judge",
    "word_for",
]

HOURS_MOST: Final = timedelta(hours=12)
"""How far the hour of a notice that is put off may be."""
PUT_OFF_MOST: Final = 2
"""How many times the one who judges may put the same notice off: at the second hour it rings."""
LEARNS_FROM: Final = 10
"""How many of the last things the user said of a notice go in the next cards."""
RANG_LAST: Final = 5
"""How many of the last rings go in a card, whatever the user said of them."""
RING_AGAIN: Final = timedelta(minutes=5)
"""How long after a ring that did not arrive ELA rings again: twice as long each time after."""
OUT_OF_FORM: Final = "answer.out_of_form"
"""The code of an answer that is not one of the three: nobody judged."""
HERE_FOR: Final = timedelta(minutes=5)
"""How long after the user did something with ELA they are still using it."""


@dataclass(frozen=True, slots=True)
class Notice:
    """Something to tell: what, the fact it is of, since when, and the stage, where there is one."""

    what: NoticeWhat
    about: ProjectEventId
    since: datetime
    stage: int | None = None


@dataclass(frozen=True, slots=True)
class Decided:
    """What to do about a notice, and why."""

    outcome: NoticeOutcome
    reason: NoticeReason
    until: datetime | None = None
    why: str = ""
    code: str | None = None


@dataclass(frozen=True, slots=True)
class Told:
    """A notice that was written, with the last word the user said of it."""

    event: ProjectEvent
    fact: Noticed
    word: NoticeWord | None


# What there is to tell ---------------------------------------------------------------------------

_OF_A_CAUSE: Final = {
    QuestionCause.LOOK: NoticeWhat.LOOK,
    QuestionCause.STUCK: NoticeWhat.STUCK,
    QuestionCause.CHECK_FAILED: NoticeWhat.STUCK,
    QuestionCause.PLAN_TOUCHED: NoticeWhat.STUCK,
    QuestionCause.BRANCH_MOVED: NoticeWhat.STUCK,
    QuestionCause.CHECKS_SILENT: NoticeWhat.STUCK,
}
_OF_A_NEED: Final = {
    Needed.MODEL: NoticeWhat.MODEL,
    Needed.YES: NoticeWhat.ROADMAP,
    Needed.RESUME: NoticeWhat.MEND,
}
_OF_A_WAIT: Final = {
    LIMITS_REACHED: NoticeWhat.LIMITS,
    LOGIN_EXPIRED: NoticeWhat.LOGIN,
    NO_NETWORK: NoticeWhat.NETWORK,
    PROVIDER_BUSY: NoticeWhat.NETWORK,
    GITHUB_BUSY: NoticeWhat.NETWORK,
}


def to_tell(standing: ProjectStanding, *, bell: bool = True) -> tuple[Notice, ...]:
    """What the user was not told yet, or was put off: the stages that are finished, and then what
    the project waits for now — though nobody could be rung for it before, if somebody can now:
    ``bell`` is whether there is one. Nothing of a project the user stopped or closed: they
    know."""
    if isinstance(standing.move, Over) and standing.move.why is not Rest.DONE:
        return ()
    found = [
        Notice(NoticeWhat.STAGE, one.id, one.at, one.fact.stage)
        for one in standing.events
        if isinstance(one.fact, StageClosed)
    ]
    left = [one for one in found if _is_open(one, standing.events)]
    now = _of_now(standing)
    if now is not None and _waits_to_be_told(now, standing.events, bell):
        left.append(now)
    return tuple(left)


def _of_now(standing: ProjectStanding) -> Notice | None:
    """What it waits for. While a leg goes nothing is said yet: a session that asked still works.
    **With the user's yes in hand it does not wait for them** (decision 215): what holds the work is
    told as every other wait of the Mac, and when the yes is over it is the question that comes back
    that calls them."""
    move, events, needed = standing.move, standing.events, needed_of(standing)
    if standing.going is not None:
        return None
    if needed is Needed.ANSWER:
        asked = waiting(events, standing.questions)
        return _that_stopped(events, _OF_A_CAUSE.get(asked[0].cause, NoticeWhat.QUESTION), asked)
    if needed is Needed.SENDING:
        return _that_is_asked(events)
    if needed is not None:
        return _that_stopped(events, _OF_A_NEED[needed])
    code = move.code if isinstance(move, Wait) else None
    if standing.held is not None and not isinstance(move, Over):
        code = standing.held.code
    if code is None:
        return None
    holds = _that_holds(events, code)
    yes = None if standing.sending is None else standing.sending.yes
    return holds if yes is None else replace(holds, since=yes.given)


def _that_stopped(
    events: Sequence[ProjectEvent], what: NoticeWhat, asked: Sequence[Question] = ()
) -> Notice | None:
    """**One notice for one stop**, however many questions it has: it is of the fact that made the
    work stop, and an answer to one of two is not another stop. A project the user has just begun,
    that waits for its first model, has not stopped: there is nothing to tell."""
    stops = [one for one in events if isinstance(one.fact, LegEnded | StageStopped | PlanProposed)]
    if not stops:
        return None
    since = min((one.created_at for one in asked), default=stops[-1].at)
    return Notice(what, stops[-1].id, since, _stage_of(events))


def _that_is_asked(events: Sequence[ProjectEvent]) -> Notice:
    """Of each question of what would go to GitHub, one notice: the yes to a push and the one to its
    pull request are two."""
    asked = [one for one in events if isinstance(one.fact, SendingAsked)]
    return Notice(NoticeWhat.SENDING, asked[-1].id, asked[-1].at, _stage_of(events))


def _that_holds(events: Sequence[ProjectEvent], code: str) -> Notice:
    """**One notice for one wait**, however many times ELA tried again meanwhile: it is of the first
    leg that found it, or, where no leg did, of the last thing that went as it must."""
    what = _OF_A_WAIT.get(code, NoticeWhat.MACHINE)
    goes = [one for one in events if not _comes_to_nothing(one)]
    after = events[events.index(goes[-1]) + 1 :]
    ends = [
        (one, one.fact)
        for one in after
        if isinstance(one.fact, LegEnded) and one.fact.code in _OF_A_WAIT
    ]
    if ends and ends[-1][1].code == code:
        first = _first_of(ends)
        return Notice(what, first.id, first.at, _stage_of(events))
    return Notice(what, goes[-1].id, (after or goes[-1:])[0].at, _stage_of(events))


def _first_of(ends: Sequence[tuple[ProjectEvent, LegEnded]]) -> ProjectEvent:
    """The first leg of the wait the last one is in. **After a login ELA tries only when there is a
    new one**, so each time it runs out is another; and so is a window of the plan that comes back
    at another hour. What else stopped ELA in between does not make it another."""
    first, last = ends[-1]
    if last.code == LOGIN_EXPIRED:
        return first
    for event, one in reversed(ends):
        if _OF_A_WAIT[str(one.code)] is not _OF_A_WAIT[str(last.code)]:
            continue
        if len({one.returns_at, last.returns_at} - {None}) > 1:
            break
        first = event
    return first


def _comes_to_nothing(event: ProjectEvent) -> bool:
    fact = event.fact
    if isinstance(fact, LegEnded):
        return fact.code is not None
    return isinstance(fact, (LegBegan, LegNamed, *BESIDE_THE_WORK))


def _stage_of(events: Sequence[ProjectEvent]) -> int | None:
    began = [one.fact.stage for one in events if isinstance(one.fact, LegBegan)]
    return began[-1] if began else None


def _written(notice: Notice, events: Sequence[ProjectEvent]) -> list[tuple[int, Noticed]]:
    """What was written of this notice, with its place."""
    return [
        (place, one.fact)
        for place, one in enumerate(events)
        if isinstance(one.fact, Noticed)
        and (one.fact.about, one.fact.what) == (notice.about, notice.what)
    ]


def _is_open(notice: Notice, events: Sequence[ProjectEvent]) -> bool:
    written = _written(notice, events)
    return not written or written[-1][1].outcome is NoticeOutcome.LATER


def _waits_to_be_told(notice: Notice, events: Sequence[ProjectEvent], bell: bool) -> bool:
    """Whether what the project waits for is still to be told: also when it was over and is there
    again, or nobody could be rung for it and now somebody can. **It is waiting still.**"""
    if _is_open(notice, events):
        return True
    why = _written(notice, events)[-1][1].reason
    return (
        why is NoticeReason.OVER
        or (why is NoticeReason.NO_PHONE and on_the_phone(events))
        or (why is NoticeReason.NO_BELL and bell)
    )


# What is not a judgement -------------------------------------------------------------------------


def before_the_judge(
    notice: Notice,
    standing: ProjectStanding,
    *,
    now: datetime,
    bell: bool,
    gone: str | None,
) -> Decided | datetime | None:
    """What the code decides by itself: what to do, or the hour it was put off to, or ``None`` when
    it has to be judged. ``bell`` is whether there is one to ring, ``gone`` why nobody can judge.

    In this order: a project the phone does not see, and no bell, ring nothing, and have no hour to
    ring at; **what the user asked for wins over all the rest**, and the last thing they asked over
    the ones before; a ring that was decided, and did not arrive, is not decided again."""
    events = standing.events
    if not on_the_phone(events):
        return Decided(NoticeOutcome.KEPT, NoticeReason.NO_PHONE)
    if not bell:
        return Decided(NoticeOutcome.KEPT, NoticeReason.NO_BELL)
    written = _written(notice, events)
    asked = _asked_for(notice, events, now)
    place, last = written[-1] if written else (-1, None)
    if last is not None and last.until is not None and now < last.until:
        same = asked is not None and asked[1].quiet_until == last.until
        newer = asked is not None and asked[0] > place
        if same if last.reason is NoticeReason.ASKED else not newer:
            return last.until
    if asked is not None:
        if asked[1].quiet_until is not None:
            return Decided(NoticeOutcome.LATER, NoticeReason.ASKED, asked[1].quiet_until)
        return Decided(NoticeOutcome.RANG, NoticeReason.ASKED)
    if notice.what is NoticeWhat.STAGE and notice.stage != stages_closed(events):
        return Decided(NoticeOutcome.KEPT, NoticeReason.ANOTHER)
    if notice.what is NoticeWhat.STAGE and _by_a_yes(notice, events):
        return Decided(NoticeOutcome.KEPT, NoticeReason.YOURS)
    if last is not None and last.reason is NoticeReason.NOT_ARRIVED:
        return Decided(NoticeOutcome.RANG, NoticeReason.NOT_ARRIVED)
    if notice.what is NoticeWhat.LOGIN:
        return Decided(NoticeOutcome.RANG, NoticeReason.LOGIN)
    if _put_off(written) >= PUT_OFF_MOST:
        return Decided(NoticeOutcome.RANG, NoticeReason.HOUR)
    return None if gone is None else without_the_judge(notice, gone)


def _by_a_yes(notice: Notice, events: Sequence[ProjectEvent]) -> bool:
    """Whether the user closed this stage themselves, saying yes to what they saw of it."""
    place, closed = next(
        (place, one.fact)
        for place, one in enumerate(events)
        if one.id == notice.about and isinstance(one.fact, StageClosed)
    )
    stops = [one.fact for one in events[:place] if isinstance(one.fact, StageStopped)]
    return stops[-1:] != [] and (stops[-1].cause, stops[-1].commit) == (
        QuestionCause.LOOK,
        closed.commit,
    )


def not_arrived(notice: Notice, events: Sequence[ProjectEvent], *, now: datetime) -> datetime:
    """When to ring again for a ring that did not arrive: the network may be down for a minute or
    for a night, and each ring has its row in the audit."""
    times = sum(one.reason is NoticeReason.NOT_ARRIVED for _, one in _written(notice, events))
    doubled = min(times, 10)  # past it the most there can be is there already
    return now + min(RING_AGAIN * (1 << doubled), HOURS_MOST)


def without_the_judge(notice: Notice, code: str) -> Decided:
    """Nobody judged it, and ``code`` is why: what waits for the user rings, the rest does not."""
    rings = notice.what.voice is NoticeVoice.WAITS_FOR_YOU
    outcome = NoticeOutcome.RANG if rings else NoticeOutcome.KEPT
    return Decided(outcome, NoticeReason.NO_JUDGE, code=code)


def _put_off(written: Sequence[tuple[int, Noticed]]) -> int:
    """How many times the one who judges put it off: an hour the user asked for is not one."""
    return sum(one.reason is NoticeReason.JUDGED for _, one in written)


def wishes_of(
    events: Sequence[ProjectEvent], now: datetime
) -> tuple[tuple[ProjectEvent, NoticeWished], ...]:
    """What the user asked of the bell and still holds: not what they took back, nor a night that is
    over, nor a stage that is finished and was told, or that the roadmap does not have any more; and
    of a closed project nothing."""
    if any(isinstance(one.fact, ProjectClosed) for one in events):
        return ()
    dropped = {one.fact.wished for one in events if isinstance(one.fact, NoticeWishDropped)}
    told = {
        one.fact.about
        for one in events
        if isinstance(one.fact, Noticed) and one.fact.outcome is not NoticeOutcome.LATER
    }
    over = {
        one.fact.stage for one in events if isinstance(one.fact, StageClosed) and one.id in told
    }
    proposed = plan_of(events)
    stages = None if proposed is None else len(proposed.plan.stages)
    return tuple(
        (one, one.fact)
        for one in events
        if isinstance(one.fact, NoticeWished)
        and one.id not in dropped
        and (one.fact.wish.stage is None or stages is None or one.fact.wish.stage <= stages)
        and (one.fact.wish.quiet_until is None or now < one.fact.wish.quiet_until)
        and one.fact.wish.stage not in over
    )


def _asked_for(
    notice: Notice, events: Sequence[ProjectEvent], now: datetime
) -> tuple[int, NoticeWish] | None:
    """The last thing the user asked that is about this notice, and its place."""
    for event, fact in reversed(wishes_of(events, now)):
        wish = fact.wish
        of_it = wish.rings is notice.what.voice and wish.stage in (None, notice.stage)
        quiet = wish.quiet_until is not None and (wish.quiet_from is None or wish.quiet_from <= now)
        if quiet or of_it:
            return events.index(event), wish
    return None


def put_off(standing: ProjectStanding) -> Noticed | None:
    """What ELA wrote of the notice of now, while it waits for its hour: the hour stands beside the
    question it is of."""
    now = _of_now(standing)
    written = [] if now is None else _written(now, standing.events)
    return written[-1][1] if written and written[-1][1].until is not None else None


def still_waits(standing: ProjectStanding) -> frozenset[ProjectEventId]:
    """What was put off and still waits for its hour: not what was told after, nor what the user
    answered before it came."""
    written = [_written(one, standing.events)[-1:] for one in to_tell(standing)]
    return frozenset(
        standing.events[place].id for last in written for place, one in last if one.until
    )


def word_for(outcome: NoticeOutcome) -> NoticeWord:
    """What can be said of a notice: of one that rang that it could wait, and of one that did not
    that it should have rung."""
    rang = outcome is NoticeOutcome.RANG
    return NoticeWord.COULD_WAIT if rang else NoticeWord.SHOULD_HAVE_RUNG


# The card ----------------------------------------------------------------------------------------


def told_of(events: Sequence[ProjectEvent]) -> tuple[Told, ...]:
    """Every notice that was written, in order, with the last word the user said of it."""
    words = {one.fact.notice: one.fact.word for one in events if isinstance(one.fact, NoticeSaid)}
    return tuple(
        Told(one, one.fact, words.get(one.id)) for one in events if isinstance(one.fact, Noticed)
    )


def learnt(told: Sequence[Told]) -> tuple[NoticeBefore, ...]:
    """What the next card says of the ones before, of every project: the last ones the user said
    something of, and the last ones that rang. No rule is made of them: whoever judges reads them,
    and the user can take back every one."""
    ordered = sorted(told, key=lambda one: one.event.at)
    said = [one for one in ordered if one.word is not None][-LEARNS_FROM:]
    rang = [one for one in ordered if one.fact.outcome is NoticeOutcome.RANG][-RANG_LAST:]
    return tuple(
        NoticeBefore(
            at=one.event.at,
            what=one.fact.what,
            outcome=one.fact.outcome,
            here=one.fact.card.here,
            said=one.word,
        )
        for one in ordered
        if one in said or one in rang
    )


def card_of(
    notice: Notice,
    standing: ProjectStanding,
    *,
    now: datetime,
    offset: timedelta,
    seen_at: datetime | None,
    others: int,
    before: tuple[NoticeBefore, ...],
) -> NoticeCard:
    """What ELA knows when it decides."""
    events = standing.events
    proposed = plan_of(events)
    return NoticeCard(
        what=notice.what,
        since=notice.since,
        stage=notice.stage,
        stages=0 if proposed is None else len(proposed.plan.stages),
        closed=stages_closed(events),
        stops=notice.what.voice is not NoticeVoice.STAGE_FINISHED or _of_now(standing) is not None,
        others=others,
        windows=windows_of(events),
        now=now,
        offset=round(offset.total_seconds() / 60),
        seen_at=seen_at,
        here=seen_at is not None and now - seen_at < HERE_FOR,
        put_off=_put_off(_written(notice, events)),
        before=before,
    )


HAPPENED: Final = {
    NoticeWhat.STAGE: "a stage is finished: it passed its check",
    NoticeWhat.QUESTION: "the session that works asked the user something",
    NoticeWhat.LOOK: "a stage is ready to be looked at, and waits for the user's yes",
    NoticeWhat.STUCK: "ELA stopped the work, and asks the user what to do",
    NoticeWhat.ROADMAP: "a goal and a roadmap are ready, and wait for the user's yes",
    NoticeWhat.SENDING: "finished work would go to GitHub, and waits for the user's yes",
    NoticeWhat.MODEL: "the user has to choose the model again",
    NoticeWhat.MEND: "something does not let the work go on, and only the user can mend it",
    NoticeWhat.LIMITS: "the limits of the user's plan are reached: it goes on when they come back",
    NoticeWhat.LOGIN: "the login is over: only the user can do it again",
    NoticeWhat.NETWORK: "the provider, or GitHub, cannot be reached: ELA tries again by itself",
    NoticeWhat.MACHINE: "the Mac cannot go on now: ELA tries again by itself",
}
"""What happened, in ELA's words: of a project they say nothing else."""
_SAID: Final = {
    None: "the user said nothing of it",
    NoticeWord.COULD_WAIT: "the user said that it could have waited",
    NoticeWord.SHOULD_HAVE_RUNG: "the user said that it should have rung",
}
_BECAME: Final = {
    NoticeOutcome.RANG: "it rang",
    NoticeOutcome.LATER: "it was put off",
    NoticeOutcome.KEPT: "it did not ring",
}

RING_OR_NOT: Final = """\
You decide whether a phone rings. ELA, a personal assistant, works on a project of its user, and
something happened that they may want to know. You are given one card of facts, and nothing else.

Think of the person: what does it cost them to be called now, and what does it cost to wait? Work
that stands still until they answer costs more the longer they could have answered; something that
goes on by itself seldom needs a ring. An hour is never a reason by itself: it is one fact beside
the others. What the user said of the times before counts more than what you would think.

Answer with one line and nothing else, in one of these three forms:

NOW - why, in one short sentence
AT 2026-01-31 08:30 - why, in one short sentence
REPORT - why, in one short sentence

NOW rings the phone now. AT rings it later: the day and the hour are the ones of the card's clock,
after now, and at most twelve hours from now. REPORT does not ring: the user reads it when they
look. REPORT is not allowed when the work waits for the user: then it is NOW or AT.
"""
"""What the session that judges is told. It has no tools, and hears :func:`card_said` alone."""


def card_said(card: NoticeCard) -> str:
    """The card, line by line: ELA's own words for numbers, moments and closed lists."""
    zone = timezone(timedelta(minutes=card.offset))

    def at(moment: datetime) -> str:
        return moment.astimezone(zone).strftime("%A %Y-%m-%d %H:%M")

    yours = card.what.voice is NoticeVoice.WAITS_FOR_YOU
    last = card.what is NoticeWhat.STAGE and card.closed == card.stages
    still = f"this project stands still: {'yes' if card.stops else 'no'}"
    lines = [
        f"now: {at(card.now)}",
        f"what happened: {HAPPENED[card.what]}",
        f"since: {at(card.since)}",
        f"the work waits for the user: {'yes, REPORT is not allowed' if yours else 'no'}",
        "it was the last: the project is done" if last else still,
        f"stages finished: {card.closed} of {card.stages}",
        f"other projects that can go on meanwhile: {card.others}",
    ]
    for one in card.windows:
        used = "" if one.used is None else f", {one.used:.0%} used"
        back = "" if one.returns_at is None else f", it comes back {at(one.returns_at)}"
        name = visible(one.name, lines=False)
        lines.append(f"window {name} of the user's plan{used}{back}")
    seen = "not since ELA was started" if card.seen_at is None else at(card.seen_at)
    lines.append(f"the user last did something with ELA: {seen}")
    lines.append(f"the user is using ELA now: {'yes' if card.here else 'no'}")
    if card.put_off:
        lines.append(f"it was put off already: {card.put_off} time, and this is its hour")
    lines.append("the times before, the oldest first:" if card.before else "times before: none")
    for before in card.before:
        here = ", while they were using ELA" if before.here else ""
        lines.append(
            f"- {at(before.at)}: {HAPPENED[before.what]}; {_BECAME[before.outcome]}{here}; "
            f"{_SAID[before.said]}"
        )
    return "\n".join(lines)


_FORM: Final = re.compile(r"(NOW|REPORT|AT (\d{4}-\d\d-\d\d \d\d:\d\d)) - (\S.*)")


def judged(text: str, card: NoticeCard) -> Decided | None:
    """What the session said, or ``None`` when it is not in the form: an hour that is gone or too
    far, a question left for the report, one word more. Its sentence is content from outside: kept
    as it was said, and shown inert."""
    said = _FORM.fullmatch(text.strip())
    if said is None:
        return None
    word, hour, sentence = said.groups()
    why = sentence[:LINE_CHARS]
    if word == "NOW":
        return Decided(NoticeOutcome.RANG, NoticeReason.JUDGED, why=why)
    if word == "REPORT":
        if card.what.voice is NoticeVoice.WAITS_FOR_YOU:
            return None
        return Decided(NoticeOutcome.KEPT, NoticeReason.JUDGED, why=why)
    try:
        until = datetime.fromisoformat(hour)
    except ValueError:  # a day that is not in the calendar
        return None
    until = until.replace(tzinfo=timezone(timedelta(minutes=card.offset)))
    if not card.now < until <= card.now + HOURS_MOST:
        return None
    return Decided(NoticeOutcome.LATER, NoticeReason.JUDGED, until, why)
