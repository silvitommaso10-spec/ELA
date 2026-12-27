"""What ELA does in one leg of a project, from its first fact to its last (M14.7, ADR 0084 §4).

A leg **begins with a fact and ends with one**, whatever happened between them: what a session said,
an error, a stop. What it hands over — a goal and a roadmap, «it is done», a verdict — becomes a
fact of ELA's here, and nowhere else.

**The check is ELA's, in this order**: first what came with every new commit is looked at, before
anything of it is run; then the tests of this stage and of all the ones before it, whose end is read
from the kernel; and only when they passed, a session that did not write the code. Its yes alone
closes nothing: :func:`~ela.executive.moves.next_move` does, from the fact written here.
"""

from __future__ import annotations

import contextlib
import secrets
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field, replace
from typing import Final, TypeVar
from uuid import uuid5

from pydantic import JsonValue

from ela.domain import (
    BESIDE_THE_WORK,
    LINE_CHARS,
    QUESTION_CHARS,
    SAID_CHARS,
    TO_GITHUB,
    Actor,
    ActorKind,
    AuditEvent,
    AuditEventId,
    AuditEventType,
    ChangeAsked,
    CopyMade,
    ErrorMetadata,
    LegBegan,
    LegEnded,
    LegNamed,
    LegTrade,
    ModelChosen,
    PlanApproved,
    PlanProposed,
    PlanWritten,
    Project,
    ProjectEvent,
    ProjectEventId,
    ProjectFact,
    ProjectId,
    PullRequestSet,
    Question,
    QuestionCause,
    QuestionId,
    RemoteChecked,
    StageChecked,
    StageClosed,
    StagePictured,
    StageStopped,
    TestsRan,
    WorkPushed,
)
from ela.executive.moves import (
    ELA_ASKS,
    AskUser,
    CloseStage,
    Leg,
    agreed,
    plan_of,
    stages_closed,
    where_to_look,
    words_on,
)
from ela.executive.roadmap import files, fingerprint
from ela.executive.sending import ProjectSender
from ela.executive.words import INSTRUCTIONS, RECORD_LOST, to_judge, told
from ela.ports import (
    BATTERY_LOW,
    DISK_FULL,
    FOLDER_CHANGED,
    NOT_CLOSED,
    RECORD_GONE,
    SESSION_BROKE,
    SESSION_STOPPED,
    WORK_REFUSED,
    Agreed,
    AlreadyExistsError,
    AskedQuestion,
    AuditLog,
    Clock,
    IdGenerator,
    KeepsQuestion,
    LegEnd,
    Pictured,
    ProjectLeg,
    ProjectSession,
    ProjectStore,
    QuestionStore,
)

__all__ = ["NOWHERE", "NO_TESTS", "ROOM", "ProjectLegs"]

NO_TESTS: Final = "its tests: there are none"
"""What a check says of the tests of a stage that has none: never that they passed."""
NOWHERE: Final = "the session did not say where to look"
"""Why there is no picture of a stage whose work was done before a session had to say it."""

ROOM: Final = Actor(id="executive.projects", kind=ActorKind.SYSTEM)
"""Who does what ELA does by itself in a project."""
_Got = TypeVar("_Got")


class _Failed(Exception):
    """The leg goes no further, and this is how it ends."""

    def __init__(self, error: ErrorMetadata) -> None:
        super().__init__(error.code)
        self.error = error


@dataclass(slots=True)
class _Going:
    """One leg while it goes: what its last fact will say."""

    project: Project
    move: Leg
    number: int
    events: tuple[ProjectEvent, ...]
    session: str | None = None
    asked: list[QuestionId] = field(default_factory=list)
    late: list[AuditEvent] = field(default_factory=list)
    commit: str | None = None
    end: LegEnd | None = None
    record_gone: bool = False
    yes: Agreed | None = None
    """What was agreed of a leg on GitHub."""


class ProjectLegs:
    """What is done of a project, one thing at a time: who calls holds its turn."""

    def __init__(
        self,
        *,
        sessions: ProjectSession,
        projects: ProjectStore,
        questions: QuestionStore,
        audit: AuditLog,
        clock: Clock,
        ids: IdGenerator,
        cut: Callable[[ProjectId], ErrorMetadata | None],
        sender: ProjectSender,
        ticks: Callable[[], float] = time.monotonic,
    ) -> None:
        """``cut`` is why the leg of a project must not go on, asked before each of its gestures;
        ``ticks`` a clock that stands still while the Mac sleeps."""
        self._sessions = sessions
        self._projects = projects
        self._questions = questions
        self._audit = audit
        self._clock = clock
        self._ids = ids
        self._cut = cut
        self._sender = sender
        self._ticks = ticks

    async def note(
        self, project: ProjectId, fact: ProjectFact, actor: Actor = ROOM, **more: JsonValue
    ) -> ProjectEvent:
        """Add a fact to a project, and its row to the audit: ids and codes, and no word of it."""
        now = self._clock.now()
        event = ProjectEvent(
            id=ProjectEventId(self._ids.new_uuid()), project_id=project, at=now, fact=fact
        )
        await self._projects.note(event)
        kind = AuditEventType.PROJECT_CHANGED
        if isinstance(fact, LegEnded):
            kind = AuditEventType.PROJECT_SESSION_ENDED
        await self._audit.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=now,
                event_type=kind,
                actor=actor,
                summary=f"project: {fact.kind.lower().replace('_', ' ')}",
                payload={"project_id": str(project), "fact": fact.kind, **more},
            )
        )
        return event

    # What ELA does by itself ------------------------------------------------------------------

    async def ask(self, project: Project, move: AskUser, model: str) -> None:
        """Write ELA's own question where the user finds it, and then the fact that it was asked.
        Cut between the two it is no question yet, and the same one is found there the next time:
        its name is of this moment of the project's."""
        events = await self._projects.events(project.id)
        moment = sum(not isinstance(one.fact, BESIDE_THE_WORK) for one in events)
        question = Question(
            id=QuestionId(uuid5(project.id, f"ask/{moment}")),
            created_at=self._clock.now(),
            project_id=project.id,
            session_id=ELA_ASKS,
            model=model,
            cause=move.cause,
            text=_cut(move.text, QUESTION_CHARS),
            choices=move.choices,
        )
        with contextlib.suppress(AlreadyExistsError):
            await self._questions.add(question)
        await self.note(
            project.id,
            StageStopped(
                cause=move.cause, question_id=question.id, stage=move.stage, commit=move.commit
            ),
            question_id=str(question.id),
            cause=move.cause.value,
        )

    async def close(self, project: Project, move: CloseStage) -> ErrorMetadata | None:
        """The stage is done: git has its mark first, and only then is it a fact."""
        wrong = await self._sessions.mark_checked(project.id, move.commit)
        if wrong is not None:
            return wrong
        await self.note(project.id, StageClosed(stage=move.stage, commit=move.commit))
        if move.heard is not None:
            await self._questions.mark_heard((move.heard,), now=self._clock.now())
        return None

    async def cut_short(
        self,
        project: ProjectId,
        code: str = SESSION_STOPPED,
        why: str = "ELA was closed while it was going",
    ) -> None:
        """Write the last fact of a leg that has only the first: ELA died while it went, or what it
        ended with could not be written. What its session asked is of it all the same."""
        legs: dict[int, str | None] = {}
        named: set[QuestionId] = set()
        for event in await self._projects.events(project):
            fact = event.fact
            if isinstance(fact, LegBegan):
                legs[fact.number] = fact.resumed
            elif isinstance(fact, LegNamed):
                legs[fact.number] = fact.session_id
            elif isinstance(fact, LegEnded):
                legs.pop(fact.number)
                named.update(fact.asked)
        for number, session in legs.items():
            asked = tuple(
                one.id
                for one in await self._questions.of_project(project)
                if one.session_id == session and one.id not in named
            )
            ended = LegEnded(number=number, session_id=session, code=code, message=why, asked=asked)
            await self.note(project, ended, leg=number, session_id=session, code=code)

    async def never_began(self, project: Project, move: Leg, why: ErrorMetadata) -> None:
        """Write a leg whose task ended before it began — a deadline, a refusal, a question nobody
        answered —: it is a try that came to nothing, and unwritten it would be tried for ever."""
        events = await self._projects.events(project.id)
        number = 1 + sum(isinstance(one.fact, LegBegan) for one in events)
        await self.note(project.id, _begins(number, move), leg=number)
        ended = LegEnded(
            number=number,
            session_id=move.resume,
            code=why.code,
            message=_cut(why.message, SAID_CHARS),
        )
        await self.note(project.id, ended, leg=number, code=why.code)

    # A leg --------------------------------------------------------------------------------------

    async def run(self, project: Project, move: Leg, yes: Agreed | None = None) -> LegEnded:
        """One leg, from its first fact to its last."""
        events = await self._projects.events(project.id)
        number = 1 + sum(isinstance(one.fact, LegBegan) for one in events)
        going = _Going(project, move, number, events, session=move.resume, yes=yes)
        begun, ticked = self._clock.now(), self._ticks()
        await self.note(project.id, _begins(number, move), leg=number)
        error: ErrorMetadata | None = None
        try:
            await self._trade(going)
        except _Failed as failed:
            error = failed.error
        except Exception as broke:  # nobody waits for a leg: what it could not say, its fact does
            closed = await self._sessions.stop(project.id)
            code = SESSION_BROKE if closed else NOT_CLOSED
            error = ErrorMetadata(code=code, message=type(broke).__name__)
        for event in going.late:
            await self._audit.append(event)
        if error is None and move.answers:
            await self._questions.mark_heard(
                tuple(one.id for one in move.answers), now=self._clock.now()
            )
        seconds = max(0.0, (self._clock.now() - begun).total_seconds())
        slept = max(0.0, seconds - (self._ticks() - ticked))
        return await self._ended(going, error, round(seconds, 1), round(slept, 1))

    async def _ended(
        self, going: _Going, error: ErrorMetadata | None, seconds: float, slept: float
    ) -> LegEnded:
        end = going.end
        fact = LegEnded(
            number=going.number,
            session_id=going.session,
            code=None if error is None else error.code,
            message="" if error is None else _cut(error.message, SAID_CHARS),
            done=error is None and (not going.move.session or (end is not None and end.done)),
            text="" if end is None else _cut(end.text, SAID_CHARS),
            choices=() if end is None else end.choices,
            asked=tuple(going.asked),
            commit=going.commit,
            looks=() if end is None else end.looks,
            serves=None if end is None else end.serves,
            returns_at=None if end is None else end.returns_at,
            windows=() if end is None else end.windows,
            cost=None if end is None else end.declared_cost,
            seconds=seconds,
            slept=slept,
        )
        await self.note(
            going.project.id,
            fact,
            leg=fact.number,
            trade=going.move.trade.value,
            session_id=fact.session_id,
            resumed=going.move.resume is not None,
            record_gone=going.record_gone,
            questions=[str(one) for one in fact.asked],
            code=fact.code,
            closed=end is None or end.closed,
            seconds=seconds,
            slept=slept,
            declared_cost=fact.cost,
            commit=fact.commit,
        )
        return fact

    async def _got(
        self, going: _Going, gesture: Callable[[], Awaitable[_Got | ErrorMetadata]]
    ) -> _Got:
        """What a gesture on the repositories gave; the leg ends there when it gave an error, and
        before it when something cut the leg."""
        cut = self._cut(going.project.id)
        gave = cut if cut is not None else await gesture()
        if isinstance(gave, ErrorMetadata):
            raise _Failed(self._cut(going.project.id) or gave)
        return gave

    async def _session(self, going: _Going, leg: ProjectLeg, fresh: str) -> LegEnd:
        """The session of the leg. One whose record is gone begins again as a new one, and hears
        ``fresh``: everything, and that it was there before."""
        project = going.project.id
        going.end = end = await self._work(going, leg)
        if leg.resume is not None and end.error is not None and end.error.code == RECORD_GONE:
            going.record_gone, going.session = True, None
            again = replace(leg, prompt=f"{RECORD_LOST}\n\n{fresh}", resume=None)
            going.end = end = await self._work(going, again)
        going.session = end.session_id or going.session
        if end.error is not None:
            cut = self._cut(project)
            raise _Failed(end.error if cut is None or not end.closed else cut)
        return end

    async def _work(self, going: _Going, leg: ProjectLeg) -> LegEnd:
        cut = self._cut(going.project.id)
        if cut is not None:
            raise _Failed(cut)

        async def named(session_id: str) -> None:
            if session_id != going.session:
                going.session = session_id
                await self.note(
                    leg.project,
                    LegNamed(number=going.number, session_id=session_id),
                    leg=going.number,
                    session_id=session_id,
                )

        return await self._sessions.work(leg, self._keeps(going, leg), named)

    def _keeps(self, going: _Going, leg: ProjectLeg) -> KeepsQuestion:
        """What writes the questions of a leg while it goes. A question that is written is one: a
        row the audit could not take waits for the end of the leg."""

        async def keep(session_id: str, one: AskedQuestion) -> None:
            now = self._clock.now()
            question = Question(
                id=QuestionId(self._ids.new_uuid()),
                created_at=now,
                project_id=leg.project,
                session_id=session_id,
                model=leg.model,
                cause=one.cause,
                text=one.text,
                choices=one.choices,
            )
            await self._questions.add(question)
            going.asked.append(question.id)
            event = AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=now,
                event_type=AuditEventType.QUESTION_ASKED,
                actor=ROOM,
                summary="project: a session asked the user",
                payload={
                    "question_id": str(question.id),
                    "project_id": str(leg.project),
                    "session_id": session_id,
                    "cause": one.cause.value,
                },
            )
            try:
                await self._audit.append(event)
            except Exception:
                going.late.append(event)

        return keep

    # The trades ---------------------------------------------------------------------------------

    async def _trade(self, going: _Going) -> None:
        if going.move.trade in TO_GITHUB:
            await self._on_github(going)
        elif going.move.trade is LegTrade.PLAN:
            await self._plan(going)
        elif going.move.trade is LegTrade.WORK:
            await self._stage(going)
        elif going.move.session:
            await self._check(going)
        else:
            await self._pictures(going)

    async def _plan(self, going: _Going) -> None:
        project, move, events = going.project, going.move, going.events
        if not any(isinstance(one.fact, CopyMade) for one in events):
            chosen = [one.fact for one in events if isinstance(one.fact, ModelChosen)][-1]
            if project.source is not None and chosen.seen is None:
                message = "you were not shown what is in the folder"
                raise _Failed(ErrorMetadata(code=FOLDER_CHANGED, message=message))
            made = await self._got(
                going, lambda: self._sessions.open(project.id, project.source, chosen.seen)
            )
            await self.note(project.id, CopyMade(commit=made.commit), commit=made.commit)
        before, closed = plan_of(events), stages_closed(events)
        plan = None if before is None else before.plan
        kept = () if plan is None else plan.stages[:closed]

        def words(begins: bool) -> str:
            return told(move, phrase=project.phrase, plan=plan, closed=closed, begins=begins)

        leg = ProjectLeg(
            project.id,
            words(move.resume is None),
            INSTRUCTIONS[LegTrade.PLAN],
            move.model,
            move.resume,
            LegTrade.PLAN,
            kept=kept,
        )
        end = await self._session(going, leg, words(True))
        if end.plan is None:
            return
        # A change the user asked for while it went is not in it: the next leg hears that one.
        since = [one.fact for one in await self._projects.events(project.id)][len(events) :]
        if not any(isinstance(one, ChangeAsked) for one in since):
            await self.note(
                project.id,
                PlanProposed(plan=end.plan, fingerprint=fingerprint(files(end.plan))),
            )

    async def _stage(self, going: _Going) -> None:
        project, move = going.project, going.move
        approved = agreed(going.events)
        assert approved is not None, "nothing is worked on without a yes"
        plan = approved.plan
        if move.writes:
            made = await self._got(
                going,
                lambda: self._sessions.write(
                    project.id, files(plan), "ELA — the goal and the roadmap"
                ),
            )
            going.commit = made.commit
            written = PlanWritten(fingerprint=approved.fingerprint, commit=made.commit)
            await self.note(project.id, written, commit=made.commit)
        if not move.session:
            return
        closed = stages_closed(going.events)

        def words(begins: bool) -> str:
            return told(move, phrase=project.phrase, plan=plan, closed=closed, begins=begins)

        leg = ProjectLeg(
            project.id,
            words(move.resume is None),
            INSTRUCTIONS[LegTrade.WORK],
            move.model,
            move.resume,
            managers=plan.managers,
            pages=() if move.stage is None else plan.stages[move.stage - 1].pages,
        )
        try:
            await self._session(going, leg, words(True))
        except _Failed as failed:
            await self._saved(going, failed.error)
            raise
        taken = await self._got(going, lambda: self._sessions.take_out(project.id))
        going.commit = taken.commit

    async def _saved(self, going: _Going, error: ErrorMetadata) -> None:
        """What a leg that did not end by itself leaves: its commits come out if they can. When it
        is the Mac that cannot go on ELA does one short thing, and the next leg takes them out: what
        is in no commit goes in one. Neither changes why the leg ended."""
        if going.end is None or not going.end.closed:
            return
        if error.code in (BATTERY_LOW, DISK_FULL):
            await self._sessions.put_away(going.project.id)
        if self._cut(going.project.id) is not None:
            return  # it is stopped or closing: the copy stays, and the next leg takes it out
        taken = await self._sessions.take_out(going.project.id)
        if not isinstance(taken, ErrorMetadata):
            going.commit = taken.commit

    async def _check(self, going: _Going) -> None:
        """The check of a stage. **A no of any of its parts is a no**, and is a fact at once."""
        project, move = going.project, going.move
        approved = agreed(going.events)
        assert approved is not None and move.stage is not None and move.commit is not None
        plan, number, commit = approved.plan, move.stage, move.commit
        said: dict[str, object] = {"number": going.number, "stage": number, "commit": commit}
        seen = await self._of_the_work(
            going, said, lambda: self._sessions.inspect(project.id, commit)
        )
        if seen is None:
            return
        said |= {"touched": seen.touched, "shown": seen.shown, "starts": seen.starts}
        if fingerprint(seen.plan) != approved.fingerprint:
            why = "the goal and the roadmap in the project are not the ones you said yes to"
            await self._says(project.id, said, why, stops=QuestionCause.PLAN_TOUCHED)
            return
        if not set(seen.starts) <= set(move.allowed):
            why = "the work touches what something else starts by itself, and nothing of it was run"
            await self._says(project.id, said, why, stops=QuestionCause.CHECK_FAILED)
            return
        stage = plan.stages[number - 1]
        commands = tuple(dict.fromkeys(one.tests for one in plan.stages[:number] if one.tests))
        tests: tuple[TestsRan, ...] = ()
        if commands:
            tests = await self._got(
                going, lambda: self._sessions.try_out(project.id, commit, commands)
            )
        absent = [] if stage.tests is not None else [NO_TESTS]
        said |= {"tests": tests, "absent": absent}
        if len(tests) < len(commands) or not all(one.passed for one in tests):
            noes = (f"$ {one.command}\n{one.how}\n{one.said}" for one in tests if not one.passed)
            await self._says(project.id, said, "These tests did not pass:\n\n" + "\n\n".join(noes))
            return
        changes = await self._of_the_work(
            going, said, lambda: self._sessions.diff(project.id, commit)
        )
        if changes is None:
            return
        asked = await self._questions.of_project(project.id)
        prompt = to_judge(
            plan,
            number,
            changes=changes,
            tests=tests,
            before=_no_before(going.events, number),
            touched=seen.touched,
            mark=secrets.token_hex(16),
            wishes=words_on(going.events, asked, number),
            serves=where_to_look(going.events)[1],
        )
        leg = ProjectLeg(
            project.id,
            prompt,
            INSTRUCTIONS[LegTrade.CHECK],
            move.model,
            trade=LegTrade.CHECK,
            commit=commit,
        )
        verdict = (await self._session(going, leg, prompt)).verdict
        if verdict is None:
            return  # it ended its turn with nothing said: that is no yes, and it is asked again
        if verdict.passed and not verdict.broken:
            judged = _cut(verdict.why, SAID_CHARS)
            await self._says(project.id, said, "", passed=True, judged=judged)
            return
        broken = "".join(f" Stage {one} does not hold any more." for one in verdict.broken)
        await self._says(project.id, said, f"{verdict.why}{broken}")

    async def _pictures(self, going: _Going) -> None:
        """What there is to see of the commit that passed its check. A picture that does not come,
        for whatever reason but a stop, is a fact too: the user is asked all the same."""
        project, move = going.project.id, going.move
        assert move.stage is not None and move.commit is not None
        looks, serves = where_to_look(going.events)
        gave = Pictured((), (NOWHERE,))
        if looks:
            commit = move.commit
            try:
                gave = await self._got(
                    going, lambda: self._sessions.take_pictures(project, commit, looks, serves)
                )
            except _Failed as failed:
                if failed.error.code in (SESSION_STOPPED, NOT_CLOSED) or self._cut(project):
                    raise
                gave = Pictured((), (failed.error.message,))
        fact = StagePictured(
            stage=move.stage,
            commit=move.commit,
            pictures=gave.pictures,
            missing=tuple(_cut(one, LINE_CHARS) for one in gave.missing),
            serves=gave.serves,
        )
        await self.note(
            project,
            fact,
            stage=fact.stage,
            commit=fact.commit,
            pictures=len(fact.pictures),
            missing=len(fact.missing),
        )

    async def _on_github(self, going: _Going) -> None:
        """One gesture of ELA's on GitHub. What was done there is a fact whatever was said after:
        only before it does a stop of the user's keep it from being done."""
        project, yes = going.project, going.yes
        assert yes is not None, "a leg on GitHub has where it goes"
        fact: WorkPushed | PullRequestSet | RemoteChecked = await self._got(
            going,
            lambda: self._sender.do(
                project, going.move, going.events, yes, lambda: self._cut(project.id)
            ),
        )
        await self.note(project.id, fact, ROOM, **_of_github(fact))

    async def _of_the_work(
        self,
        going: _Going,
        said: dict[str, object],
        gesture: Callable[[], Awaitable[_Got | ErrorMetadata]],
    ) -> _Got | None:
        """What a look at the work gave, or ``None`` when the work is such that it cannot be looked
        at whole: that is a no, with its reason, and the session that did it puts it right."""
        try:
            return await self._got(going, gesture)
        except _Failed as failed:
            if failed.error.code != WORK_REFUSED:
                raise
            await self._says(going.project.id, said, failed.error.message)
            return None

    async def _says(
        self, project: ProjectId, said: dict[str, object], why: str, **answer: object
    ) -> None:
        """What the check of a stage says, as a fact: a no, unless ``answer`` is that it passed."""
        fact = StageChecked.model_validate(
            {**said, "passed": False, "why": _cut(why, SAID_CHARS), **answer}
        )
        await self.note(
            project,
            fact,
            stage=fact.stage,
            commit=fact.commit,
            passed=fact.passed,
            stops=None if fact.stops is None else fact.stops.value,
        )


def _of_github(fact: WorkPushed | PullRequestSet | RemoteChecked) -> dict[str, JsonValue]:
    """What the audit says of it: where, what and how it ended, and no name the project gave."""
    if isinstance(fact, WorkPushed):
        return {
            "repository": fact.repository,
            "branch": fact.branch,
            "commit": fact.commit,
            "private": fact.private,
            "yours": fact.yours,
        }
    if isinstance(fact, PullRequestSet):
        return {
            "repository": fact.repository,
            "pull_request": fact.pull_request,
            "opened": fact.opened,
            "ready": fact.ready,
            "open": fact.open,
        }
    return {"commit": fact.commit, "says": fact.says.value, "failed": len(fact.failed)}


def _begins(number: int, move: Leg) -> LegBegan:
    return LegBegan(
        number=number,
        trade=move.trade,
        stage=move.stage,
        resumed=move.resume,
        session=move.session,
    )


def _no_before(events: Sequence[ProjectEvent], stage: int) -> StageChecked | None:
    """The last no this stage had, in the roadmap the user said yes to: in another one its number
    was of something else."""
    facts = [one.fact for one in events]
    began = max(place for place, fact in enumerate(facts) if isinstance(fact, PlanApproved))
    checks = [one for one in facts[began:] if isinstance(one, StageChecked) and one.stage == stage]
    return next((one for one in reversed(checks) if not one.passed), None)


def _cut(text: str, most: int) -> str:
    return text if len(text) <= most else text[: most - 1] + "…"
