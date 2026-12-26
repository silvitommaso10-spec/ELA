"""Who tells the user of the projects (M14.7, ADR 0084 §10): **the only place that rings the voices
of the projects** (architecture rule 56), and only the voice of a notice.

A notice is told once. What was done of it — it rang, it has an hour, it is for the report — is a
fact of the project, with the card ELA had in front of it, and the bell rings before that fact is
written: ELA that dies between the two rings twice, and never says that it rang when it did not.
**A ring that did not arrive is no ring**: it has an hour, and is rung again. What cannot be written
is kept here until it can: nobody is rung, or asked, twice for a disk that is full.

**The work does not wait for it and does not depend on it**: who judges is a session of its own that
sees no project, and whatever goes wrong here changes nothing of what comes next.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from ela.domain import (
    Actor,
    ActorKind,
    AuditEvent,
    AuditEventId,
    AuditEventType,
    ErrorMetadata,
    NoticeCard,
    Noticed,
    NoticeOutcome,
    NoticeReason,
    NoticeVoice,
    ProjectId,
)
from ela.executive.legs import ProjectLegs
from ela.executive.moves import Leg, Wait
from ela.executive.notices import (
    OUT_OF_FORM,
    RING_OR_NOT,
    Decided,
    Notice,
    Told,
    before_the_judge,
    card_of,
    card_said,
    judged,
    learnt,
    not_arrived,
    to_tell,
    told_of,
    without_the_judge,
)
from ela.executive.standing import ProjectStanding, Unreadable, model_of, on_the_phone
from ela.ports import (
    AuditLog,
    Bell,
    Clock,
    IdGenerator,
    ProjectSession,
    ShortAnswer,
)

__all__ = ["BELL_ACTOR", "ProjectRinger", "UserSeen"]

BELL_ACTOR = Actor(kind=ActorKind.SYSTEM, id="bell")


class UserSeen:
    """When the user last did something with ELA, from any of their surfaces. In memory alone: what
    ELA does not know after a restart it says that it does not know."""

    def __init__(self) -> None:
        self.at: datetime | None = None


@dataclass(frozen=True, slots=True)
class _Unwritten:
    """What was done of a notice and is not a fact yet: the fact, and the row of the bell, if it
    rang and the audit does not have it."""

    fact: Noticed
    row: AuditEvent | None


class ProjectRinger:
    """Tells what there is to tell of a project."""

    def __init__(
        self,
        *,
        sessions: ProjectSession,
        legs: ProjectLegs,
        bell: Bell,
        audit: AuditLog,
        clock: Clock,
        ids: IdGenerator,
        seen: UserSeen,
        ground: Callable[[], Awaitable[ErrorMetadata | None]],
        standing: Callable[[ProjectId], Awaitable[ProjectStanding]],
        every: Callable[[], Awaitable[tuple[ProjectStanding | Unreadable, ...]]],
        closing: Callable[[], bool],
        local: Callable[[datetime], datetime] = datetime.astimezone,
    ) -> None:
        """``standing`` and ``every`` read where the projects stand, ``closing`` is whether ELA is
        being closed, and ``local`` says a moment on the clock of this Mac."""
        self._sessions = sessions
        self._legs = legs
        self._bell = bell
        self._audit = audit
        self._clock = clock
        self._ids = ids
        self._seen = seen
        self._ground = ground
        self._standing = standing
        self._every = every
        self._closing = closing
        self._local = local
        self._unwritten: dict[Notice, _Unwritten] = {}

    async def tell(self, project_id: ProjectId) -> datetime | None:
        """Tell everything there is to tell now, one thing after another. Answers the first hour
        something was put off to, if there is one. An ELA that is closing tells nothing more: what
        is left is told at the next start."""
        hours: list[datetime] = []
        done: set[Notice] = set()
        while not self._closing():
            standing = await self._standing(project_id)
            left = [one for one in to_tell(standing, bell=self._bell.ready) if one not in done]
            if not left:
                break
            until = await self._one(left[0], standing)
            if until is not None:
                hours.append(until)
            done.add(left[0])
        return min(hours, default=None)

    async def _one(self, notice: Notice, standing: ProjectStanding) -> datetime | None:
        """One notice: decided, rung if it rings, and written. The hour it is looked at again."""
        project = standing.project.id
        kept = self._unwritten.pop(notice, None)
        if kept is not None and all(one.fact != kept.fact for one in standing.events):
            return await self._write(project, notice, kept)
        now = self._clock.now()
        gone = await self._ground()
        move = standing.move
        code = gone.code if gone else move.code if isinstance(move, Wait) else None
        first = before_the_judge(notice, standing, now=now, bell=self._bell.ready, gone=code)
        if isinstance(first, datetime):
            return first
        card = await self._card(notice, standing, now)
        cost = None
        if first is None:
            first, cost = await self._judge(notice, standing, card)
            if first.code is not None and self._closing():
                return None  # nobody judged it because ELA is closing
            standing = await self._standing(project)
            if notice in to_tell(standing):
                asked = before_the_judge(
                    notice, standing, now=self._clock.now(), bell=self._bell.ready, gone=None
                )
                if isinstance(asked, datetime):  # an hour they took back, and asked for again
                    asked = Decided(NoticeOutcome.LATER, NoticeReason.ASKED, asked)
                first = asked or first  # what the user asked for meanwhile wins over what it said
            else:  # they answered meanwhile, or it goes on by itself again
                first = Decided(NoticeOutcome.KEPT, NoticeReason.OVER)
        return await self._does(standing, notice, first, card, cost)

    async def _card(self, notice: Notice, standing: ProjectStanding, now: datetime) -> NoticeCard:
        """What ELA knows now. Of the other projects it is only how many go on, and what became of
        their notices; **of one the phone does not see, nothing**: what who judges writes is read
        there."""
        told: list[Told] = []
        others = 0
        for one in await self._every():
            if isinstance(one, Unreadable) or not on_the_phone(one.events):
                continue
            told.extend(told_of(one.events))
            goes = one.going is not None or isinstance(one.move, Leg)
            others += goes and one.project.id != standing.project.id
        return card_of(
            notice,
            standing,
            now=now,
            offset=self._local(now).utcoffset() or timedelta(0),
            seen_at=self._seen.at,
            others=others,
            before=learnt(told),
        )

    async def _judge(
        self, notice: Notice, standing: ProjectStanding, card: NoticeCard
    ) -> tuple[Decided, str | None]:
        """What the session said, on the model of the project; or what the code does without it."""
        model = model_of(standing.events)
        assert model is not None, "there is nothing to tell before the user chooses a model"
        said = await self._sessions.ask(model, RING_OR_NOT, card_said(card))
        if not isinstance(said, ShortAnswer):
            return without_the_judge(notice, said.code), None
        found = judged(said.text, card)
        decided = without_the_judge(notice, OUT_OF_FORM) if found is None else found
        return decided, said.declared_cost

    async def _does(
        self,
        standing: ProjectStanding,
        notice: Notice,
        decided: Decided,
        card: NoticeCard,
        cost: str | None,
    ) -> datetime | None:
        """Ring, if it rings, and write it. A ring that did not arrive has the hour of the next."""
        row = None
        if decided.outcome is NoticeOutcome.RANG:
            arrived = await self._rings(notice.what.voice)
            row = self._row(standing.project.id, notice, arrived)
            if not arrived:
                again = not_arrived(notice, standing.events, now=self._clock.now())
                decided = replace(
                    decided,
                    outcome=NoticeOutcome.LATER,
                    reason=NoticeReason.NOT_ARRIVED,
                    until=again,
                )
        fact = Noticed(
            about=notice.about,
            what=notice.what,
            outcome=decided.outcome,
            reason=decided.reason,
            card=card,
            until=decided.until,
            why=decided.why,
            unjudged=decided.code,
            cost=cost,
        )
        return await self._write(standing.project.id, notice, _Unwritten(fact, row))

    async def _write(self, project: ProjectId, notice: Notice, kept: _Unwritten) -> datetime | None:
        """The row of the bell and then the fact. What cannot be written now is written the next
        time, as it is."""
        fact = kept.fact
        self._unwritten[notice] = kept
        if kept.row is not None:
            await self._audit.append(kept.row)
            self._unwritten[notice] = _Unwritten(fact, None)
        await self._legs.note(
            project,
            fact,
            what=fact.what.value,
            outcome=fact.outcome.value,
            reason=fact.reason.value,
            code=fact.unjudged,
            declared_cost=fact.cost,
        )
        del self._unwritten[notice]
        return fact.until

    async def _rings(self, voice: NoticeVoice) -> bool:
        """Whether it arrived. A bell that breaks did not ring."""
        try:
            if voice is NoticeVoice.STAGE_FINISHED:
                return await self._bell.stage_finished()
            if voice is NoticeVoice.WAITS_FOR_YOU:
                return await self._bell.project_waits_for_you()
            return await self._bell.project_on_hold()
        except Exception:  # whatever it was, nobody heard it
            return False

    def _row(self, project: ProjectId, notice: Notice, delivered: bool) -> AuditEvent:
        """The row of the bell, as of the one for an approval (ADR 0043 §8)."""
        how = "delivered" if delivered else "not delivered"
        return AuditEvent(
            id=AuditEventId(self._ids.new_uuid()),
            created_at=self._clock.now(),
            event_type=AuditEventType.BELL_RUNG,
            actor=BELL_ACTOR,
            summary=f"bell: {how} by {self._bell.name} for a project",
            payload={
                "project_id": str(project),
                "voice": notice.what.voice.value,
                "provider": self._bell.name,
                "delivered": delivered,
            },
        )
