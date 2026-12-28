"""The room of the projects: who makes them go on, and who makes them stop (M14.7, ADR 0084 §6).

**Nobody waits for an answer.** What comes next in a project is read from its facts, one thing is
done, and it is read again; where there is nothing to do the walk ends, and what makes it begin
again is the user — a choice, a yes, an answer —, a start-up of ELA, or **the one wait** of this
module, which looks at the clock of the wall at least every minute: a Mac that slept does not make
it late.

**Every leg of a session is a task**, a child of the one the project was born in: its plan is
ELA's, and names the project and nothing else. The tool of that step comes back here, to
:meth:`ProjectRoom.leg`, and **the move is read again there**: a plan, whoever wrote it, starts only
what the facts say comes next, and nothing before the user's yes.

**A leg on GitHub waits for the user's yes, and nobody waits with it** (ADR 0085 §2): its task stays
where the executor left it, a fact names it, and the project goes on when they answer — from
wherever they do: this room, and nobody else, walks that task to its end. A question that nobody
answered in time is not asked again by itself, in the night.

A leg that is cut leaves its first fact without a last one. The next start-up writes it, and the
work goes on from the same session. An answer is marked as heard only when the leg that carried it
ended by itself: it is never lost, and may be told twice.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections import Counter
from collections.abc import Awaitable, Callable, Iterator, Sequence
from datetime import datetime, timedelta
from typing import Final
from uuid import UUID, uuid5

from pydantic import ValidationError

from ela.domain import (
    NO_PROJECT,
    OF_THE_BELL,
    TO_GITHUB,
    Actor,
    Approval,
    ApprovalStatus,
    CapabilityId,
    ChangeAsked,
    CopyMade,
    ErrorMetadata,
    IntentChannel,
    IntentId,
    JsonMapping,
    LegBegan,
    LegEnded,
    LegTrade,
    ModelChosen,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    Project,
    ProjectClosed,
    ProjectEvent,
    ProjectFact,
    ProjectHalted,
    ProjectId,
    Question,
    RecordsForgotten,
    RepositoryNamed,
    SendingAsked,
    SendingRefused,
    StagePictured,
    StepId,
    Task,
    TaskId,
    TaskPlan,
    TaskState,
    TaskStep,
    UserIntent,
)
from ela.executive.legs import ROOM, ProjectLegs
from ela.executive.moves import (
    AskUser,
    CloseStage,
    Leg,
    Move,
    Needed,
    NeedsUser,
    Over,
    Rest,
    Wait,
    next_move,
    waiting,
)
from ela.executive.notices import put_off
from ela.executive.planner import planning_id
from ela.executive.remote import branch_of, on_github, over_with, sending_asked
from ela.executive.ringing import ProjectRinger, UserSeen
from ela.executive.runner import TaskRunner
from ela.executive.sending import ProjectSender, WhereItGoes, not_there
from ela.executive.standing import (
    ProjectStanding,
    SendingQuestion,
    Unreadable,
    Waiting,
    passed_last,
    sending_question,
    whole_to_approve,
)
from ela.permissions.capabilities import (
    GITHUB_CHECKS,
    GITHUB_PULL_REQUEST,
    GITHUB_PUSH,
    PROJECT_CHECK,
    PROJECT_PLAN,
    PROJECT_WORK,
    github_place,
)
from ela.ports import (
    GITHUB_REFUSED,
    NOT_ANSWERED,
    NOT_CLOSED,
    PROJECT_NOT_NOW,
    SENDING_CHANGED,
    SESSION_BROKE,
    SESSION_STOPPED,
    Agreed,
    AlreadyExistsError,
    ApprovalStore,
    AuditLog,
    Bell,
    CapabilityRegistryPort,
    Clock,
    CodeHost,
    FileDiff,
    FoundFolder,
    IdGenerator,
    NotFoundError,
    PlanModel,
    ProjectSession,
    ProjectStore,
    ProjectUnreadableError,
    QuestionStore,
    Sending,
    TaskRepository,
    TaskStop,
    VerifierRegistryPort,
)
from ela.tasks.engine import TERMINAL_STATES, TaskEngine
from ela.tasks.errors import TaskError

__all__ = ["LOOK_AGAIN", "RECORDS_KEPT", "Ground", "ProjectRoom", "TRADES"]

TRADES: Final = {
    LegTrade.PLAN: PROJECT_PLAN,
    LegTrade.WORK: PROJECT_WORK,
    LegTrade.CHECK: PROJECT_CHECK,
    LegTrade.PUSH: GITHUB_PUSH,
    LegTrade.PULL_REQUEST: GITHUB_PULL_REQUEST,
    LegTrade.CHECKS: GITHUB_CHECKS,
}
"""The capability of each trade."""

LOOK_AGAIN: Final = timedelta(minutes=1)
"""How long at most between two looks at the clock, at the machine and at the login."""
RECORDS_KEPT: Final = timedelta(days=30)
"""How long the records of the sessions of a project that is closed are kept (decision 46)."""

Ground = Callable[[], Awaitable[ErrorMetadata | None]]
"""Why this Mac cannot carry a leg now — the battery, the disk —, or ``None``. Read again at every
decision, and never remembered."""

_CLOSING: Final = ErrorMetadata(code=SESSION_STOPPED, message="ELA is closing")
_STOPPED: Final = ErrorMetadata(code=SESSION_STOPPED, message="you stopped it")
_ALIVE: Final = ErrorMetadata(
    code=NOT_CLOSED,
    message="a process of its last session is still alive, and ELA tries again to end it",
)
_UNANSWERED: Final = ErrorMetadata(
    code=NOT_ANSWERED,
    message="nobody answered what ELA asked about GitHub in time: tell it to go on, and it asks "
    "again",
)
_BY_ITS_OWN: Final = ErrorMetadata(
    code=PROJECT_NOT_NOW,
    message="the work of a project goes to GitHub by the steps ELA makes for it, and by no other "
    "plan",
)
_NOT_THAT: Final = ErrorMetadata(
    code=SENDING_CHANGED, message="what comes next is not what ELA had asked about"
)
_TAKEN_AWAY: Final = "what the user said since takes its reason away"
_ON_GITHUB: Final = frozenset(TRADES[one] for one in TO_GITHUB)
_NAMESPACE: Final = UUID("7c0e5f5e-1b1a-4d0f-9d0c-4a9f0f7f6e21")
"""The namespace of the ids ELA derives: a project from the step it was born in, a plan from its
task."""


class ProjectRoom:
    """Implements :class:`~ela.ports.ProjectWork`, and is the user's door to the projects."""

    def __init__(
        self,
        *,
        sessions: ProjectSession,
        projects: ProjectStore,
        questions: QuestionStore,
        approvals: ApprovalStore,
        host: CodeHost,
        engine: TaskEngine,
        repository: TaskRepository,
        capabilities: CapabilityRegistryPort,
        audit: AuditLog,
        clock: Clock,
        ids: IdGenerator,
        running: set[TaskId],
        ground: Ground,
        bell: Bell,
        seen: UserSeen,
        authorization_ttl: timedelta,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        ticks: Callable[[], float] = time.monotonic,
        stopping: asyncio.Event | None = None,
    ) -> None:
        """``stopping`` is the stop of the whole ELA: from there nothing begins any more, though
        :meth:`stopped` comes later. ``authorization_ttl`` is how long a yes lasts from its answer,
        **the executor's own**, as for the room of the pages: it has no default, because one that
        was not handed over would say another hour than the one the yes is over at."""
        self._stopping = asyncio.Event() if stopping is None else stopping
        self._over = False
        self._sessions = sessions
        self._projects = projects
        self._questions = questions
        self._approvals = approvals
        self._engine = engine
        self._repository = repository
        self._capabilities = capabilities
        self._clock = clock
        self._ids = ids
        self._running = running
        self._ground = ground
        self._authorization_ttl = authorization_ttl
        self._sleep = sleep
        self._runner: TaskRunner | None = None
        self._verifiers: VerifierRegistryPort | None = None
        self._sender = ProjectSender(sessions=sessions, host=host, clock=clock)
        self._legs = ProjectLegs(
            sessions=sessions,
            projects=projects,
            questions=questions,
            audit=audit,
            clock=clock,
            ids=ids,
            cut=lambda project: _CLOSING if self._closing else self._cut.get(project),
            sender=self._sender,
            ticks=ticks,
        )
        self._ringer = ProjectRinger(
            sessions=sessions,
            legs=self._legs,
            bell=bell,
            audit=audit,
            clock=clock,
            ids=ids,
            seen=seen,
            ground=ground,
            standing=self.standing,
            every=self.all,
            closing=lambda: self._closing,
        )
        self._tells: dict[ProjectId, asyncio.Task[None]] = {}
        self._news: set[ProjectId] = set()
        self._turns: dict[ProjectId, asyncio.Lock] = {}
        self._walks: dict[ProjectId, asyncio.Task[None]] = {}
        self._again: set[ProjectId] = set()
        self._going: set[ProjectId] = set()
        self._cut: dict[ProjectId, ErrorMetadata] = {}
        self._held: dict[ProjectId, ErrorMetadata] = {}
        self._waits: dict[ProjectId, datetime] = {}
        self._waiting: asyncio.Task[None] | None = None
        self._asking: Counter[ProjectId] = Counter()
        self._alive: set[ProjectId] = set()
        self._refused: dict[ProjectId, ErrorMetadata] = {}
        """Why the last leg that was asked for did not begin: for its last fact."""
        self._asked: dict[TaskId, ProjectId] = {}
        """The tasks that wait for the user's yes, and of which project."""

    @property
    def _closing(self) -> bool:
        return self._over or self._stopping.is_set()

    def bind(self, *, runner: TaskRunner, verifiers: VerifierRegistryPort) -> None:
        """Hand the room the runner and the verifiers, once: they are built after the tools, and the
        tools of the projects hold this room."""
        if self._runner is not None:
            raise RuntimeError("the room of the projects is bound already")
        self._runner, self._verifiers = runner, verifiers

    # The tools' side ----------------------------------------------------------------------------

    async def born(self, task: TaskId, step: StepId, phrase: str, source: str | None) -> ProjectId:
        """The project of this step: born once, whoever asks twice. Nothing of it goes on before the
        user chooses the model."""
        project = Project(
            id=_project_of(step),
            created_at=self._clock.now(),
            phrase=phrase,
            source=source,
            task_id=task,
        )
        with contextlib.suppress(AlreadyExistsError):
            await self._projects.add(project)
        return project.id

    async def leg(
        self,
        project_id: ProjectId,
        capability: CapabilityId,
        stop: TaskStop,
        yes: Agreed | None = None,
    ) -> LegEnded | ErrorMetadata:
        """The leg that comes next, if it is one of this ``capability``; refused with its reason,
        and with nothing begun, if anything else does. It is over when nothing of it is left."""
        try:
            project = await self._projects.get(project_id)
        except NotFoundError:
            return ErrorMetadata(code=PROJECT_NOT_NOW, message=f"there is no project {project_id}")
        if capability in _ON_GITHUB and not await self._of_its_own(project, yes):
            return _BY_ITS_OWN
        async with self._turn(project_id):
            # Before the facts are read: what the user says from here on cuts this very leg.
            self._going.add(project_id)
            watches = [
                asyncio.ensure_future(self._stopped_with(project_id, stop)),
                asyncio.ensure_future(self._watched(project_id)),
            ]
            try:
                move = await self._coming(project_id, capability, yes)
                if isinstance(move, Leg):
                    wrong = _CLOSING if self._closing else await self._ground()
                    if wrong is None:
                        return await self._run(project, move, yes)
                    move = wrong
                self._refused[project_id] = move
                return move
            finally:
                for one in watches:
                    one.cancel()
                self._going.discard(project_id)
                self._cut.pop(project_id, None)

    async def _coming(
        self, project_id: ProjectId, capability: CapabilityId, yes: Agreed | None
    ) -> Leg | ErrorMetadata:
        """The leg that comes next, if it is one of this ``capability`` and goes where the step
        says. What waits for the user's yes is what comes next for the step that has it."""
        move = await self._next(project_id, asked=capability not in _ON_GITHUB)
        if not isinstance(move, Leg) or TRADES[move.trade] != capability:
            return _not_now(capability)
        if move.trade not in TO_GITHUB:
            return move
        on = on_github(await self._facts(project_id), {})
        return not_there(project_id, on, yes) or move

    async def sending(
        self, project_id: ProjectId, capability: CapabilityId, yes: Agreed
    ) -> Sending | ErrorMetadata:
        """What the next leg would do on GitHub now: the archive is read, and GitHub is asked."""
        try:
            project = await self._projects.get(project_id)
        except NotFoundError:
            return ErrorMetadata(code=PROJECT_NOT_NOW, message=f"there is no project {project_id}")
        if not await self._of_its_own(project, yes):
            return _BY_ITS_OWN
        said = await self._would_send(project, capability, yes)
        if isinstance(said, ErrorMetadata):
            self._refused[project_id] = said
        return said

    async def _would_send(
        self, project: Project, capability: CapabilityId, yes: Agreed
    ) -> Sending | ErrorMetadata:
        async with self._turn(project.id):
            if self._closing:
                return _CLOSING
            with self._asked_of(project.id):
                move = await self._coming(project.id, capability, yes)
                if isinstance(move, ErrorMetadata):
                    return move
                seen = await self._sender.look(project, move, await self._facts(project.id))
                return seen if isinstance(seen, ErrorMetadata) else seen.sending

    async def _of_its_own(self, project: Project, yes: Agreed | None) -> bool:
        """Whether what goes to GitHub is a step this room made for the project. **One of another
        plan has the same three places, and is not**: its question would be of no project, told to
        a phone this one is closed to, and the one the room asked would wait for ever (§2)."""
        if yes is None or yes.task is None:
            return False
        try:
            task, plan = await self._repository.get(yes.task), await self._repository.plan(yes.task)
        except NotFoundError:
            return False
        return task.parent_id == project.task_id and plan.author.by is PlanAuthorKind.ROOM

    async def may_go(self, project_id: ProjectId, yes: Agreed) -> ErrorMetadata | None:
        """Why a policy that names this place would let nothing go: read of the facts and of
        GitHub, whatever comes next in the project."""
        try:
            on = on_github(await self._facts(project_id), {})
            await self._projects.get(project_id)
        except NotFoundError:
            return ErrorMetadata(code=PROJECT_NOT_NOW, message=f"there is no project {project_id}")
        wrong = not_there(project_id, on, yes)
        if on is None or wrong is not None:
            return wrong
        found = await self._sender.there(project_id, on.repository)
        if isinstance(found, ErrorMetadata):
            return found
        if found.private:
            return None
        why = "the repository is public: ELA asks every time, whatever a policy says"
        return ErrorMetadata(code=GITHUB_REFUSED, message=why)

    async def _run(self, project: Project, move: Leg, yes: Agreed | None) -> LegEnded:
        """The leg, which has its last fact whatever happens: without one it would be no try, and
        begin again at once and for ever."""
        try:
            return await self._legs.run(project, move, yes)
        except Exception as error:
            why = f"what it ended with could not be written: {type(error).__name__}"
            await self._legs.cut_short(project.id, SESSION_BROKE, why)
            raise

    async def written(self, project_id: ProjectId, leg: int | None) -> bool:
        """Whether the project is kept and, of a ``leg``, whether it has its last fact."""
        try:
            await self._projects.get(project_id)
        except NotFoundError:
            return False
        events = await self._facts(project_id)
        return leg is None or leg in _ended(events)

    async def running(self, project_id: ProjectId) -> bool:
        """Whether the kernel knows of a process of this project."""
        return await self._sessions.running(project_id)

    async def _stopped_with(self, project: ProjectId, stop: TaskStop) -> None:
        """A stop of the leg's task is a stop of the project, and a fact before anything is ended:
        ELA may be closed, or die, right after."""
        await stop.stopped()
        try:
            await self._halted(project)
        finally:
            await self._end(project, _CLOSING if self._closing else _STOPPED)

    async def _halted(self, project: ProjectId) -> None:
        await self._legs.note(project, ProjectHalted(by="the stop of its task"))

    async def _watched(self, project: ProjectId) -> None:
        """While a leg goes, the ground under it is looked at every minute."""
        while (wrong := await self._ground()) is None:
            await self._sleep(LOOK_AGAIN.total_seconds())
        await self._end(project, wrong)

    async def _end(self, project: ProjectId, why: ErrorMetadata) -> None:
        """End what goes of this project, and why: of two reasons the first is the one. What does
        not die is said with the project, and tried again every minute."""
        if project in self._going:
            self._cut.setdefault(project, why)
        if not await self._sessions.stop(project):
            self._alive.add(project)

    # The user's side ----------------------------------------------------------------------------

    async def begin(self, phrase: str, source: str | None) -> ProjectId | ErrorMetadata:
        """A new project, by the one door there is: a task whose step is ``project.plan`` with the
        user's sentence. A plan of the Planner that says the same comes in by the same."""
        now = self._clock.now()
        intent = UserIntent(
            id=IntentId(self._ids.new_uuid()),
            created_at=now,
            text=phrase,
            channel=IntentChannel.API,
        )
        task = await self._engine.create(intent, goal="a new project")
        arguments = {"phrase": phrase} | ({} if source is None else {"folder": source})
        await self._planned(task, PROJECT_PLAN, arguments)
        broke = await self._walked(task.id)
        project = _project_of(_step_of(task.id))
        if await self.written(project, None):
            return project
        ended = (await self._repository.get(task.id)).state.value
        message = f"the project is not there: its task ended {ended}{broke}"
        return ErrorMetadata(code=PROJECT_NOT_NOW, message=message)

    async def look(self, project_id: ProjectId) -> FoundFolder | ErrorMetadata | None:
        """What is in the folder the project begins from; ``None`` when it begins from nothing, or
        ELA has its copy already and the folder is only the user's again."""
        project = await self._projects.get(project_id)
        if project.source is None or await self._copied(project_id):
            return None
        async with self._turn(project_id):
            if await self._copied(project_id):  # by the leg this waited for
                return None
            if self._closing:
                return _CLOSING
            with self._asked_of(project_id):
                return await self._sessions.look(project_id, project.source)

    async def _copied(self, project_id: ProjectId) -> bool:
        events = await self._facts(project_id)
        return any(isinstance(one.fact, CopyMade) for one in events)

    async def models(self, project_id: ProjectId) -> tuple[PlanModel, ...] | ErrorMetadata:
        """The models of the user's plan, asked of Claude Code now: beside whatever goes, because
        the user may choose another while a leg runs."""
        await self._projects.get(project_id)
        async with self._turn(NO_PROJECT):
            if self._closing:
                return _CLOSING
            with self._asked_of(NO_PROJECT):
                return await self._sessions.models(NO_PROJECT)

    async def diff(
        self, project_id: ProjectId, *, whole: bool
    ) -> tuple[FileDiff, ...] | ErrorMetadata:
        """What the work changed: in the stage that goes, or in the ``whole`` project up to the last
        work that passed its check, which is the one the user can take: nothing, until one did.
        **While a yes to all of it is waited for, up to the commit that yes is to** (ADR 0085 §9):
        work that passed and was taken off the roadmap before it left is not what they approve."""
        await self._projects.get(project_id)
        if self._closing:
            return _CLOSING
        passed = None
        if whole:
            standing = await self.standing(project_id)
            passed = whole_to_approve(standing) or passed_last(standing.events)
            if passed is None:
                return ()
        with self._asked_of(project_id):
            return await self._sessions.diff(project_id, passed, whole=whole)

    async def where(self, project_id: ProjectId, asked: str | None) -> WhereItGoes:
        """What the user reads when they say to which repository the work goes: beside whatever
        goes, and nothing is written."""
        project = await self._projects.get(project_id)
        events = await self._facts(project_id)
        with self._asked_of(project_id):
            return await self._sender.where(project, events, asked)

    async def picture(self, project_id: ProjectId, digest: str) -> bytes | None:
        """A picture ELA took of the work of this project, by its sha256: ``None`` for one that no
        fact of it names, and for one that is no more what was taken."""
        facts = await self._facts(project_id)
        taken = {
            one.digest
            for event in facts
            if isinstance(event.fact, StagePictured)
            for one in event.fact.pictures
        }
        return await self._sessions.picture(project_id, digest) if digest in taken else None

    async def all(self) -> tuple[ProjectStanding | Unreadable, ...]:
        """Every project and where it stands, in the order they were born. One that cannot be read
        hides none of the others."""
        return tuple([await self._stands(one) for one in await self._projects.all()])

    async def _stands(self, project: Project) -> ProjectStanding | Unreadable:
        try:
            return await self.standing(project.id)
        except ProjectUnreadableError as error:
            return Unreadable(project, error.why)

    async def standing(self, project_id: ProjectId) -> ProjectStanding:
        """Where a project stands now: **one moment of it**. What comes next is worked out from the
        very facts and questions that are handed over, never from a second reading: ELA may stop
        and ask in between. The facts are read first, because a question is there before its."""
        project = await self._projects.get(project_id)
        events = await self._facts(project_id)
        questions = await self._questions_of(project_id)
        going = [
            one.fact
            for one in events
            if isinstance(one.fact, LegBegan) and one.fact.number not in _ended(events)
        ]
        return ProjectStanding(
            project,
            events,
            questions,
            await self._move(events, questions),
            going[-1] if going and project_id in self._going else None,
            _ALIVE if project_id in self._alive else self._held.get(project_id),
            await self._sending(events),
        )

    async def _sending(self, events: Sequence[ProjectEvent]) -> SendingQuestion | None:
        """The question of what would go to GitHub as it stands now: read of its approval and of the
        task that asks, which may be over (decision 215)."""
        asked = sending_asked(events)
        if asked is None:
            return None
        waits = (await self._repository.get(asked.task_id)).state is TaskState.WAITING_APPROVAL
        question = (await self._approvals.for_task(asked.task_id))[-1]
        now, lasts = self._clock.now(), self._authorization_ttl
        return sending_question(question, waits=waits, now=now, lasts=lasts)

    async def waiting(self) -> Waiting:
        """The questions that wait for the user, of every project, the oldest first, and the hour
        of the ones ELA did not ring for yet. One that a
        change of the roadmap answered, or of a project that is closed, does not. Of a project that
        cannot be read nobody knows, and it is named."""
        found: list[Question] = []
        unreadable: list[Unreadable] = []
        hours: dict[ProjectId, datetime] = {}
        for project in await self._projects.all():
            try:
                of_it = await self._questions_of(project.id)
                if any(one.answer is None for one in of_it):
                    found.extend(waiting(await self._facts(project.id), of_it))
                    later = put_off(await self.standing(project.id))
                    if later is not None and later.until is not None:
                        hours[project.id] = later.until
            except ProjectUnreadableError as error:
                unreadable.append(Unreadable(project, error.why))
        found.sort(key=lambda one: one.created_at)
        return Waiting(tuple(found), tuple(unreadable), hours)

    async def _facts(self, project_id: ProjectId) -> tuple[ProjectEvent, ...]:
        with _read(project_id, "what happened to it"):
            return await self._projects.events(project_id)

    async def _questions_of(self, project_id: ProjectId) -> tuple[Question, ...]:
        with _read(project_id, "one of its questions"):
            return await self._questions.of_project(project_id)

    async def take(self, project_id: ProjectId, fact: ProjectFact, actor: Actor) -> None:
        """What the user said of a project: it is a fact first, then what goes is ended if the fact
        is against it, and then what comes next begins."""
        await self._projects.get(project_id)
        await self._legs.note(project_id, fact, actor)
        over = isinstance(fact, ChangeAsked | ProjectHalted | ProjectClosed)
        named = isinstance(fact, RepositoryNamed)
        if over or (named and await self._goes_there(project_id)):
            await self._end(project_id, _STOPPED)
        if over or named:
            await self._withdrawn(project_id)
        self.wake(project_id)
        self._tell(project_id)  # what they asked of the bell holds while a leg goes, too

    async def _goes_there(self, project_id: ProjectId) -> bool:
        """Whether the leg that goes is one on GitHub: a session is no matter of where."""
        going = (await self.standing(project_id)).going
        return going is not None and going.trade in TO_GITHUB

    async def _withdrawn(self, project_id: ProjectId) -> None:
        """What was asked of GitHub is over with what the user said: its question goes with its
        task, or a yes to it would be to nothing."""
        facts = [one.fact for one in await self._facts(project_id)]
        asked = [one.task_id for one in facts if isinstance(one, SendingAsked)]
        for task in asked[-1:]:
            await self._taken_back(task, _TAKEN_AWAY)

    async def _taken_back(self, task: TaskId, reason: str) -> None:
        """End a task that waits for a yes, and close the step it left open."""
        self._asked.pop(task, None)
        if task in self._running or (await self._repository.get(task)).state in TERMINAL_STATES:
            return
        with contextlib.suppress(TaskError):  # it was answered, or ended, at this very moment
            await self._engine.cancel(task, reason=reason)
            await self._walked(task)

    def moved(self, task: TaskId) -> bool:
        """The user answered the question of this task, or stopped it. Whether it is one this room
        walks: then nobody else has to, and it is going on already."""
        project = self._asked.get(task)
        if project is not None:
            self.wake(project)
        return project is not None

    async def tells(self, task: Task) -> bool:
        """Whether a task is of a project: what it asks is told as everything else that waits for
        the user there (ADR 0085 §2), and by nobody else."""
        return any(one.task_id in (task.id, task.parent_id) for one in await self._projects.all())

    async def forget(self, project_id: ProjectId, actor: Actor) -> int:
        """Delete the records of its sessions, once nothing of it goes. How many there were."""
        await self._projects.get(project_id)
        async with self._turn(project_id):
            return await self._forgotten(project_id, actor)

    async def _forgotten(self, project_id: ProjectId, actor: Actor = ROOM) -> int:
        with self._asked_of(project_id):
            records = await self._sessions.forget(project_id)
        await self._legs.note(project_id, RecordsForgotten(records=records), actor)
        return records

    @contextlib.contextmanager
    def _asked_of(self, project: ProjectId) -> Iterator[None]:
        """Something of the machine is asked for this project: a closing ELA ends that too."""
        self._asking[project] += 1
        try:
            yield
        finally:
            self._asking[project] -= 1

    # What makes it go on ------------------------------------------------------------------------

    def wake(self, project_id: ProjectId) -> None:
        """Do what comes next in this project, in the background: this returns at once."""
        self._waits.pop(project_id, None)
        if self._closing:
            return
        self._again.add(project_id)
        if project_id not in self._walks:
            walk = asyncio.ensure_future(self._walk(project_id))
            self._walks[project_id] = walk

    async def _walk(self, project_id: ProjectId) -> None:
        """One thing after another, until there is nothing to do. Woken meanwhile, it looks once
        more: what was said while it ended is not missed. **Nobody waits for a walk**: what breaks
        it is shown with the project, and tried again in a minute."""
        try:
            while project_id in self._again and not self._closing:
                self._again.discard(project_id)
                try:
                    project = await self._projects.get(project_id)
                    while await self._goes(project) and not self._closing:
                        self._tell(project_id)
                except Exception as error:
                    self._holds(project_id, _broke(error))
                self._tell(project_id)
        finally:
            self._walks.pop(project_id, None)

    def _tell(self, project_id: ProjectId) -> None:
        """Tell the user what there is to tell of this project, in the background: **the work never
        waits for the bell**, nor for who judges whether it rings."""
        if self._closing:
            return
        self._news.add(project_id)
        if project_id not in self._tells:
            self._tells[project_id] = asyncio.ensure_future(self._told(project_id))

    async def _told(self, project_id: ProjectId) -> None:
        try:
            while project_id in self._news and not self._closing:
                self._news.discard(project_id)
                try:
                    async with self._turn(OF_THE_BELL):
                        with self._asked_of(OF_THE_BELL):
                            hour = await self._ringer.tell(project_id)
                except Exception:  # it is tried again, and the work knows nothing of it
                    hour = self._clock.now() + LOOK_AGAIN
                if hour is not None:
                    self._wait(project_id, hour)
        finally:
            self._tells.pop(project_id, None)

    async def _goes(self, project: Project) -> bool:
        """Do the next thing. Whether to look for another at once."""
        async with self._turn(project.id):
            move = await self._next(project.id)
            wrong = await self._cannot(project.id, move)
            if wrong is None and isinstance(move, CloseStage):
                wrong = await self._legs.close(project, move)
            if wrong is not None:
                self._holds(project.id, wrong)
                return False
            if move != NeedsUser(Needed.SENDING):  # what holds a yes is known when it is read
                self._held.pop(project.id, None)
            if isinstance(move, AskUser):
                await self._legs.ask(project, move, await self._model(project.id))
            elif isinstance(move, Wait):
                again = self._clock.now() + LOOK_AGAIN
                self._wait(project.id, again if move.until is None else move.until)
            elif isinstance(move, Over) and move.why is Rest.CLOSED:
                await self._closed(project.id)
            if move != NeedsUser(Needed.SENDING) and not isinstance(move, Leg):
                return isinstance(move, CloseStage)
        if isinstance(move, Leg):
            return await self._as_a_task(project, move)
        return await self._answered(project)

    async def _cannot(self, project_id: ProjectId, move: Move) -> ErrorMetadata | None:
        """What keeps ELA from doing this move now: something of before that is still alive, or the
        ground."""
        if project_id in self._alive:
            if not await self._sessions.stop(project_id):
                return _ALIVE
            self._alive.discard(project_id)
        return await self._ground() if isinstance(move, Leg) else None

    def _holds(self, project_id: ProjectId, why: ErrorMetadata) -> None:
        """It is shown with the project, and looked at again in a minute."""
        self._held[project_id] = why
        self._wait(project_id, self._clock.now() + LOOK_AGAIN)

    async def _next(self, project_id: ProjectId, *, asked: bool = True) -> Move:
        events = await self._facts(project_id)
        return await self._move(events, await self._questions_of(project_id), asked=asked)

    async def _move(
        self, events: Sequence[ProjectEvent], questions: Sequence[Question], *, asked: bool = True
    ) -> Move:
        login_at = await self._sessions.login_at()
        return next_move(events, questions, now=self._clock.now(), login_at=login_at, asked=asked)

    async def _model(self, project_id: ProjectId) -> str:
        """The model the user chose last."""
        events = await self._facts(project_id)
        return [one.fact.model for one in events if isinstance(one.fact, ModelChosen)][-1]

    async def _closed(self, project_id: ProjectId) -> None:
        """A project that is closed: thirty days after, the records of its sessions go."""
        events = await self._facts(project_id)
        closed = [one.at for one in events if isinstance(one.fact, ProjectClosed)][-1]
        if any(isinstance(one.fact, RecordsForgotten) and one.at >= closed for one in events):
            return
        if self._clock.now() < closed + RECORDS_KEPT:
            self._wait(project_id, closed + RECORDS_KEPT)
            return
        await self._forgotten(project_id)

    # A leg, as a child task ---------------------------------------------------------------------

    async def _as_a_task(self, project: Project, move: Leg) -> bool:
        """Walk the task of this leg to its end, or to the question it asks. Whether to go on."""
        before = await self._facts(project.id)
        child = await self._child(project, move)
        return await self._through(project, move, child.id, before)

    async def _through(
        self, project: Project, move: Leg, task: TaskId, before: tuple[ProjectEvent, ...]
    ) -> bool:
        self._refused.pop(project.id, None)
        broke = await self._walked(task)
        child = await self._repository.get(task)
        if child.state is TaskState.WAITING_APPROVAL and move.trade in TO_GITHUB:
            return await self._asks(project, move, task, before)
        self._asked.pop(task, None)
        events = await self._facts(project.id)
        if child.state is TaskState.CANCELLED:
            if not any(isinstance(one.fact, ProjectHalted) for one in events[len(before) :]):
                await self._halted(project.id)  # it was stopped before the leg began
            return False
        if self._closing:
            return False
        if child.state not in TERMINAL_STATES:
            await self._engine.cancel(child.id, reason="the leg of the project did not begin")
        still = events == before and await self._next(project.id, asked=False) == move
        if still and not await self._cannot(project.id, move):
            # A try like the others, or it would be made for ever.
            await self._did_not_begin(project, move, f"{child.state.value}{broke}")
        return True

    async def _did_not_begin(self, project: Project, move: Leg, how: str) -> None:
        """Write that the leg did not begin, and why: for one on GitHub, what kept it from it."""
        why = ErrorMetadata(code=SESSION_BROKE, message=f"its task ended {how} before it began")
        refused = self._refused.pop(project.id, None) if move.trade in TO_GITHUB else None
        await self._legs.never_began(project, move, refused or why)

    async def _asks(
        self, project: Project, move: Leg, task: TaskId, before: tuple[ProjectEvent, ...]
    ) -> bool:
        """The leg waits for the user's yes, and a fact says so. **What they said while it was being
        asked may have taken its reason away**: then the question goes with it."""
        self._asked[task] = project.id
        events = await self._facts(project.id)
        if over_with(events[len(before) :]):
            await self._taken_back(task, _TAKEN_AWAY)
            return True
        question = (await self._approvals.for_task(task))[-1]
        await self._says_it_asks(project.id, move.trade, question, sending_asked(events))
        if await self._next(project.id) != NeedsUser(Needed.SENDING):
            await self._taken_back(task, _TAKEN_AWAY)
            return True
        self._wait(project.id, self._clock.now() + LOOK_AGAIN)
        return False

    async def _says_it_asks(
        self, project_id: ProjectId, trade: LegTrade, question: Approval, said: SendingAsked | None
    ) -> None:
        """**One question, one fact, one notice**, however many times it is looked at (decision
        187): the fact names the question, because the same task may ask again."""
        if said is not None and said.approval_id == question.id:
            return
        fact = SendingAsked(trade=trade, task_id=question.task_id, approval_id=question.id)
        await self._legs.note(
            project_id,
            fact,
            task_id=str(question.task_id),
            approval_id=str(question.id),
            trade=trade.value,
        )

    async def _answered(self, project: Project) -> bool:
        """What became of the question about GitHub: a yes is walked, a no is a fact, and one that
        nobody can answer any more is over. Whether to go on."""
        move = await self._next(project.id, asked=False)
        events = await self._facts(project.id)
        asked = sending_asked(events)
        if asked is None:
            return True  # something was said at this very moment
        task = await self._repository.get(asked.task_id)
        if not isinstance(move, Leg) or move.trade is not asked.trade:
            gone = Leg(asked.trade, "", session=False)  # another ELA asked it, and saw it otherwise
            await self._legs.never_began(project, gone, _NOT_THAT)
            await self._taken_back(task.id, _TAKEN_AWAY)
            return True
        self._asked[task.id] = project.id
        answers = await self._approvals.for_task(task.id)
        if task.state is TaskState.WAITING_APPROVAL and self._unheard(answers[-1]):
            task = await self._heard(task, answers[-1])
        if task.state is TaskState.WAITING_APPROVAL:
            now, until = self._clock.now(), answers[-1].expires_at
            if until is None or until > now:
                self._held.pop(project.id, None)
                await self._says_it_asks(project.id, move.trade, answers[-1], asked)
                self._wait(project.id, now + LOOK_AGAIN)
                return False
            await self._legs.never_began(project, move, _UNANSWERED)
            await self._taken_back(task.id, "nobody answered in time")
            return True
        if task.state is TaskState.EXPIRED:
            self._refused[project.id] = _UNANSWERED
        elif task.state is TaskState.CANCELLED:
            self._asked.pop(task.id, None)
            self._held.pop(project.id, None)
            await self._halted(project.id)  # they stopped it, and that is a stop of the project
            return False
        elif task.state not in TERMINAL_STATES:
            if task.id in self._running:  # somebody walks it from another place
                self._held.pop(project.id, None)
                self._wait(project.id, self._clock.now() + LOOK_AGAIN)
                return False
            wrong = await self._cannot(project.id, move)
            if wrong is not None:
                self._holds(project.id, wrong)
                return False
            self._held.pop(project.id, None)
            return await self._through(project, move, task.id, events)
        self._asked.pop(task.id, None)
        said_no = [one for one in answers if one.status is ApprovalStatus.REJECTED]
        if said_no:
            by = str(said_no[-1].responded_by)
            await self._legs.note(project.id, SendingRefused(trade=move.trade, by=by))
        else:
            await self._did_not_begin(project, move, task.state.value)
        return True

    def _unheard(self, answer: Approval) -> bool:
        """Whether the user's answer was written and nobody told the engine: ELA died between the
        two. Not before a minute, because until then who wrote it may be telling it now."""
        said = answer.status in (ApprovalStatus.GRANTED, ApprovalStatus.REJECTED)
        at = answer.responded_at
        return said and at is not None and at + LOOK_AGAIN <= self._clock.now()

    async def _heard(self, task: Task, answer: Approval) -> Task:
        """Finish what the answer began, with the answer that is in the store and no other."""
        if answer.status is ApprovalStatus.GRANTED:
            return await self._engine.approve(task.id, answer)
        denied = await self._engine.deny(task.id, approval=answer)
        await self._walked(task.id)  # its open step is closed at the door
        return denied

    async def _child(self, project: Project, move: Leg) -> Task:
        capability = TRADES[move.trade]
        goal = f"a leg of project {project.id}: {capability}"
        child = await self._engine.create_child(
            project.task_id, key=f"leg/{self._ids.new_uuid()}", goal=goal
        )
        arguments: JsonMapping = {"project": str(project.id)}
        if move.trade in TO_GITHUB:
            on = on_github(await self._facts(project.id), {})
            assert on is not None, "a leg on GitHub has where it goes"
            arguments = github_place(project.id, on.repository, branch_of(project.id))
        return await self._planned(child, capability, arguments)

    async def _planned(self, task: Task, capability: CapabilityId, arguments: JsonMapping) -> Task:
        """The plan of ELA's for ``task``: one step, under every condition its verifier has."""
        assert self._verifiers is not None, "the room of the projects has no verifiers: bind() it"
        task = await self._engine.start_planning(task.id)
        spec = self._capabilities.get(capability)
        plan = PlanId(uuid5(_NAMESPACE, f"{task.id}/plan"))
        step = TaskStep(
            id=_step_of(task.id),
            created_at=task.created_at,
            goal=task.goal,
            required_capabilities=(capability,),
            arguments=arguments,
            risk=spec.risk,
            expected_result="what happened, as a fact of the project",
            success_conditions=tuple(sorted(self._verifiers.get(capability).conditions)),
            requires_authorization=spec.requires_authorization,
        )
        await self._engine.plan(
            task.id,
            TaskPlan(
                id=plan,
                created_at=task.created_at,
                task_id=task.id,
                goal=task.goal,
                steps=(step,),
                author=PlanAuthor(by=PlanAuthorKind.ROOM),
            ),
        )
        return await self._engine.queue(task.id, reason="the work on a project")

    async def _walked(self, task: TaskId) -> str:
        """Walk a task to its end; what broke the walk, by its name."""
        assert self._runner is not None, "the room of the projects has no runner: bind() it"
        self._running.add(task)
        try:
            await self._runner.run(task)
        except Exception as error:
            return f", {type(error).__name__}"
        finally:
            self._running.discard(task)
        return ""

    # The one wait -------------------------------------------------------------------------------

    def _wait(self, project_id: ProjectId, until: datetime) -> None:
        """At ``until`` the project is woken, or before, if something else of it comes first: who
        is woken looks at everything, and waits again for what is left."""
        if self._closing:
            return
        self._waits[project_id] = min(until, self._waits.get(project_id, until))
        if self._waiting is None or self._waiting.done():
            self._waiting = asyncio.ensure_future(self._waited())

    async def _waited(self) -> None:
        """Wake every project at its moment, and look at what there is to tell of it: a leg that
        goes is no reason to miss an hour. It sleeps a minute at most, and reads the clock of the
        wall again: a Mac that slept for hours is a minute late, and no more."""
        while self._waits:
            now = self._clock.now()
            for project in [one for one, until in self._waits.items() if until <= now]:
                self.wake(project)
                self._tell(project)
            if self._waits:
                left = min(self._waits.values()) - now
                await self._sleep(min(left, LOOK_AGAIN).total_seconds())

    # The start and the end of ELA ---------------------------------------------------------------

    async def at_start(self) -> tuple[ProjectId, ...]:
        """At start-up: what a crash left alive is ended, the leg it cut has its last fact, and
        every project goes on from there. Answers the projects something of which is still alive:
        they are shown so, and ELA tries again every minute."""
        self._alive = set(await self._sessions.sweep())
        alive = tuple(sorted(self._alive))
        for project in await self._projects.all():
            try:
                await self._legs.cut_short(project.id)
            except Exception as error:  # one that cannot be read keeps none of the others
                self._holds(project.id, _broke(error))
            else:
                self.wake(project.id)
        return alive

    async def close_orphans(self) -> tuple[Task, ...]:
        """At start-up, before :meth:`at_start`: the tasks of the legs a crash cut are ended. The
        caller closes the steps they left open. **One that waits for the user's yes was cut by
        nothing**: its question is still there, and so is its task."""
        every = await self._projects.all()
        parents = {one.task_id for one in every}
        waits = {await self._waits_for_a_yes(one.id) for one in every}
        ended: list[Task] = []
        for task in await self._repository.tasks(states=frozenset(TaskState) - TERMINAL_STATES):
            if task.id in waits:
                continue
            if task.parent_id in parents and await self._is_a_leg(task, TaskId(task.parent_id)):
                reason = "ELA was closed while this leg was going"
                ended.append(await self._engine.cancel(task.id, reason=reason))
        return tuple(ended)

    async def _waits_for_a_yes(self, project_id: ProjectId) -> TaskId | None:
        try:
            asked = sending_asked(await self._facts(project_id))
        except ProjectUnreadableError:
            return None
        return None if asked is None else asked.task_id

    async def _is_a_leg(self, task: Task, parent: TaskId) -> bool:
        try:
            plan = await self._repository.plan(task.id)
        except NotFoundError:
            return task.id != planning_id(parent)
        return plan.author.by is PlanAuthorKind.ROOM

    async def stopped(self) -> None:
        """ELA is closing: nothing begins any more, what goes is ended, and what the legs had to say
        is written. Returns when nothing of them is left."""
        self._over = True
        if self._waiting is not None:
            self._waiting.cancel()
        walks = dict(self._walks)
        asked = {project for project, many in self._asking.items() if many}
        going = {*walks, *self._going, *asked}
        stops = [asyncio.ensure_future(self._end(one, _CLOSING)) for one in going]
        for waited in (stops, walks.values()):  # every one ends, and only then is a wrong one said
            if waited:
                await asyncio.wait(waited)
        for project in going:  # a leg somebody else's walk is in
            async with self._turn(project):
                pass
        await asyncio.gather(*stops, *walks.values())
        await asyncio.gather(*self._tells.values())

    def _turn(self, project: ProjectId) -> asyncio.Lock:
        """One thing at a time for a project."""
        return self._turns.setdefault(project, asyncio.Lock())


@contextlib.contextmanager
def _read(project_id: ProjectId, what: str) -> Iterator[None]:
    """What the store cannot turn into what this ELA knows is one error, whatever it was: it says
    which kind of fact, where that is what is wrong, and never a word of what is in it."""
    try:
        yield
    except ValueError as error:
        kinds = [] if not isinstance(error, ValidationError) else error.errors(include_url=False)
        tags = [one["ctx"]["tag"] for one in kinds if one["type"] == "union_tag_invalid"]
        named = f" (it knows no {str(tags[0])[:40]!r})" if tags else ""
        why = f"{what} is not something this ELA can read{named}: a newer ELA may have written it"
        raise ProjectUnreadableError(project_id, why) from None


def _broke(error: Exception) -> ErrorMetadata:
    return ErrorMetadata(code=SESSION_BROKE, message=type(error).__name__)


def _step_of(task: TaskId) -> StepId:
    """The one step of a task ELA planned here."""
    return StepId(uuid5(_NAMESPACE, f"{task}/step"))


def _project_of(step: StepId) -> ProjectId:
    """The project that was born in ``step``."""
    return ProjectId(uuid5(_NAMESPACE, f"project/{step}"))


def _ended(events: Sequence[ProjectEvent]) -> frozenset[int]:
    """The numbers of the legs that have their last fact."""
    return frozenset(one.fact.number for one in events if isinstance(one.fact, LegEnded))


def _not_now(capability: CapabilityId) -> ErrorMetadata:
    return ErrorMetadata(
        code=PROJECT_NOT_NOW, message=f"what comes next in the project is not a leg of {capability}"
    )
