"""What the user reads when a session is over (M14.7, ADR 0084 §7; T2, decision 134).

**The facts are ELA's and the prose is the session's**, and a report keeps the two apart: how long
it took, what the check said, what is done and what is left come from what happened, and ``says`` is
what the session wrote, whoever reads it.

A report is no fact and is kept nowhere: it is read from the facts of the project, so it cannot say
something else. **The reports divide the whole story**: each one goes from the beginning of a
session that plans or works to the beginning of the next, and what ELA did in between — the check,
the pictures, the two files — is of the session it was about. So what they cost adds up to what the
project does.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from itertools import pairwise

from ela.domain import (
    LegBegan,
    LegEnded,
    LegNamed,
    LegTrade,
    NoticeOutcome,
    PlanProposed,
    PlanWindow,
    ProjectEvent,
    ProjectFact,
    PullRequestSet,
    Question,
    RemoteChecked,
    SendingRefused,
    SessionChoice,
    StageChecked,
    StageStopped,
    WorkPushed,
)
from ela.executive.moves import plan_of, stages_closed, waiting
from ela.executive.notices import Told, told_of
from ela.executive.standing import ProjectStanding, Yes, choices_of, cost_of, said_of, windows_of

__all__ = ["Report", "SentThere", "reports_of"]


@dataclass(frozen=True, slots=True)
class SentThere:
    """What went to GitHub of the work of a session, and what became of it there (ADR 0085 §5): the
    last of each. ``opened`` is the pull request ELA opened, and the one it took the place of is in
    it; ``checked`` is of what was ``pushed``; ``refused`` what the user said no to."""

    pushed: WorkPushed | None
    pull: PullRequestSet | None
    opened: PullRequestSet | None
    checked: RemoteChecked | None
    refused: LegTrade | None


@dataclass(frozen=True, slots=True)
class Report:
    """One session, from its beginning to its end, with what ELA did about it.

    ``reason`` is the code of why it did not go as it must; ``proposed`` whether it wrote the goal
    and the roadmap, and ``finished`` whether it said that its stage is: ``checked`` is what counts
    of that. ``done`` and ``left`` are the titles of the stages, as they were when the next session
    began.
    ``asked`` is whether the session itself asked something. ``to_choose`` are the questions that
    were asked meanwhile, by it or by ELA, and still wait; ``answered`` how many somebody answered.
    ``worked`` and ``slept`` are seconds: the Mac's sleep is not work. ``quiet`` is what did
    not ring of what happened from its beginning to the next one's, with why and since when, and
    ``there`` what went to GitHub meanwhile. ``yes`` is, of the last session alone, the user's yes
    its work waits with now, as the project says it (decision 215)."""

    trade: LegTrade
    stage: int | None
    began: datetime
    ended: datetime
    reason: str | None
    proposed: bool
    finished: bool
    commit: str | None
    checked: StageChecked | None
    done: tuple[str, ...]
    left: tuple[str, ...]
    asked: bool
    to_choose: tuple[Question, ...]
    answered: int
    choices: tuple[SessionChoice, ...]
    windows: tuple[PlanWindow, ...]
    cost: Decimal | None
    worked: float
    slept: float
    says: str
    quiet: tuple[Told, ...]
    there: SentThere | None
    yes: Yes | None


def reports_of(standing: ProjectStanding) -> tuple[Report, ...]:
    """The reports of a project, the last session first. One that is still at work has none."""
    events = standing.events
    begins = _begins(events)
    quiet = _quiet(events, begins)
    found = [
        _report(standing, begin, end, tuple(quiet[begin]))
        for begin, end in pairwise([*begins, len(events)])
    ]
    return tuple(one for one in reversed(found) if one is not None)


def _begins(events: Sequence[ProjectEvent]) -> list[int]:
    """Where in the story each session begins. The legs of the same one that follow each other are
    one, and a leg that never said its name is one by itself; one of ELA alone is of none."""
    names = {
        one.fact.number: one.fact.session_id
        for one in events
        if isinstance(one.fact, LegNamed | LegEnded) and one.fact.session_id is not None
    }
    begins: list[int] = []
    last: tuple[LegTrade, int | None, str] | None = None
    for place, event in enumerate(events):
        leg = event.fact
        if not isinstance(leg, LegBegan) or not _tells(leg):
            continue
        name = names.get(leg.number) or leg.resumed or f"leg {leg.number}"
        if (leg.trade, leg.stage, name) != last:
            begins.append(place)
        last = (leg.trade, leg.stage, name)
    return begins


def _tells(leg: LegBegan) -> bool:
    """Whether there is a report of it: a session that plans or works."""
    return leg.session and leg.trade is not LegTrade.CHECK


def _quiet(events: Sequence[ProjectEvent], begins: Sequence[int]) -> dict[int, list[Told]]:
    """What did not ring, by the session it happened in — **not the one it was written in**: a stage
    can be told when the next session is at work already. Of one that was put off, the last word."""
    last = {(one.fact.about, one.fact.what): one for one in told_of(events)}
    found: dict[int, list[Told]] = {begin: [] for begin in begins}
    for one in last.values() if begins else ():
        if one.fact.outcome is NoticeOutcome.RANG:
            continue
        before = [begin for begin in begins if events[begin].at <= one.fact.card.since]
        found[before[-1] if before else begins[0]].append(one)
    return found


def _report(
    standing: ProjectStanding, begin: int, end: int, quiet: tuple[Told, ...]
) -> Report | None:
    events, of_it = standing.events[:end], standing.events[begin:end]
    facts = [one.fact for one in of_it]
    legs = [one for one in facts if isinstance(one, LegBegan) and _tells(one)]
    ends = {one.fact.number: (one.at, one.fact) for one in of_it if isinstance(one.fact, LegEnded)}
    if legs[-1].number not in ends:
        return None
    ended, last = ends[legs[-1].number]
    works = [leg.commit for _, leg in ends.values() if leg.commit is not None]
    checks = [one for one in facts if isinstance(one, StageChecked) and works[-1:] == [one.commit]]
    theirs = {one for _, leg in ends.values() for one in leg.asked}
    asked = theirs | {one.question_id for one in facts if isinstance(one, StageStopped)}
    still = {one.id for one in waiting(standing.events, standing.questions)}
    proposed = plan_of(events)
    titles = () if proposed is None else tuple(one.title for one in proposed.plan.stages)
    closed = stages_closed(events)
    slept = sum(leg.slept for _, leg in ends.values())
    return Report(
        trade=legs[0].trade,
        stage=legs[0].stage,
        began=of_it[0].at,
        ended=ended,
        reason=last.code,
        proposed=any(isinstance(one, PlanProposed) for one in facts),
        finished=last.done,
        commit=last.commit,
        checked=checks[-1] if checks else None,
        done=titles[:closed],
        left=titles[closed:],
        asked=bool(theirs),
        to_choose=tuple(one for one in standing.questions if one.id in asked & still),
        answered=sum(one.id in asked and one.answer is not None for one in standing.questions),
        choices=choices_of(of_it),
        windows=windows_of(of_it),
        cost=_added(standing, begin, end),
        worked=max(0.0, sum(leg.seconds for _, leg in ends.values()) - slept),
        slept=slept,
        says=last.text,
        quiet=quiet,
        there=_there(facts),
        yes=said_of(standing).yes if end == len(standing.events) else None,
    )


def _there(facts: Sequence[ProjectFact]) -> SentThere | None:
    """``None`` when nothing of it was for GitHub: a report that said so of every session would say
    it of the projects that go nowhere."""
    pushes = [one for one in facts if isinstance(one, WorkPushed)]
    pulls = [one for one in facts if isinstance(one, PullRequestSet)]
    checks = [one for one in facts if isinstance(one, RemoteChecked)]
    noes = [one for one in facts if isinstance(one, SendingRefused)]
    if not (pushes or pulls or checks or noes):
        return None
    pushed = pushes[-1] if pushes else None
    of_it = [one for one in checks if pushed is None or one.commit == pushed.commit]
    opened = [one for one in pulls if one.opened]
    return SentThere(
        pushed=pushed,
        pull=pulls[-1] if pulls else None,
        opened=opened[-1] if opened else None,
        checked=of_it[-1] if of_it else None,
        refused=noes[-1].trade if noes else None,
    )


def _added(standing: ProjectStanding, begin: int, end: int) -> Decimal | None:
    """What the project cost more in this part of its story: a session that goes on says the whole
    of it again, so what it says cannot be summed. ``None`` where nobody said anything."""
    events, none = standing.events, Decimal(0)
    if cost_of(events[begin:end]) is None:
        return None
    return (cost_of(events[:end]) or none) - (cost_of(events[:begin]) or none)
