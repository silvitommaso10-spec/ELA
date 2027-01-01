"""A room of the projects over the world of the executive (M14.7, ADR 0084 §6): the engine, the
Guardian, the runner, the tools and the verifiers are the real ones, and only the sessions of Claude
Code are the fake's. No process, no git, and no clock but the test's."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import Any, TypeVar

from ela.domain import (
    Actor,
    ActorKind,
    AuditEvent,
    AuditEventType,
    CapabilityId,
    ErrorMetadata,
    JsonMapping,
    LegEnded,
    ModelChosen,
    PlanApproved,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    PlanProposed,
    ProjectFact,
    ProjectId,
    ProjectPlan,
    Question,
    StepId,
    Task,
    TaskId,
    TaskPlan,
    TaskStep,
)
from ela.executive.projects import ProjectRoom
from ela.executive.ringing import UserSeen
from ela.permissions import (
    DEFAULT_AUTHORIZATION_TTL,
    github_checks,
    github_pull_request,
    github_push,
    project_check,
    project_plan,
    project_work,
)
from ela.ports import Agreed, AskedQuestion, LegEnd, Sending, TaskStop, Verdict
from ela.testing.fakes import (
    FakeBell,
    FakeClock,
    FakeCodeHost,
    FakeIdGenerator,
    FakeLeg,
    FakeProjectSession,
    FakeProjectStore,
    FakeQuestionStore,
)
from ela.tools.github import GITHUB_TRADES, GitHubTool
from ela.tools.projects import (
    PROJECT_NOTHING_LEFT,
    PROJECT_TRADES,
    PROJECT_WRITTEN,
    ProjectTool,
    ProjectVerifier,
)
from tests.executive.support import World, world
from tests.executive.told import PLAN

PHRASE = "una pagina con le ore di apertura del negozio"
TOMMASO = Actor(id="tommaso", kind=ActorKind.USER)
SPECS = (
    project_plan(),
    project_work(),
    project_check(),
    github_push(),
    github_pull_request(),
    github_checks(),
)
_Kind = TypeVar("_Kind")
CONDITIONS = tuple(sorted((PROJECT_WRITTEN, PROJECT_NOTHING_LEFT)))
SAID = "ho finito la pagina"
"""What a session says when it ends its turn: it is content, and reaches no audit."""


def end(session: str | None = "worker", **what: Any) -> LegEnd:
    """How a leg ends: ``code`` is its error."""
    code, message = what.pop("code", None), what.pop("message", "why")
    error = None if code is None else ErrorMetadata(code=code, message=message)
    return LegEnd(session, SAID, error, closed=what.pop("closed", True), **what)


def planned(plan: ProjectPlan = PLAN, session: str = "planner") -> FakeLeg:
    return FakeLeg(end(session, plan=plan))


def done(session: str = "worker") -> FakeLeg:
    return FakeLeg(end(session, done=True))


def shows(session: str, *looks: str, serves: str | None = None) -> FakeLeg:
    """A leg that is done, and says where one looks."""
    return FakeLeg(replace(end(session, done=True), looks=looks, serves=serves))


def judged(
    passed: bool = True, why: str = "it is as the criterion says", broken: tuple[int, ...] = ()
) -> FakeLeg:
    return FakeLeg(end("judge", verdict=Verdict(passed, why, broken)))


def asks(*questions: AskedQuestion, session: str = "worker", **what: Any) -> FakeLeg:
    return FakeLeg(end(session, **what), questions)


def broke(code: str, session: str | None = "worker", **what: Any) -> FakeLeg:
    return FakeLeg(end(session, code=code, **what))


class Door:
    """What the tools hold before there is a room, as the composition hands it to them late."""

    room: ProjectRoom

    async def born(self, task: TaskId, step: StepId, phrase: str, source: str | None) -> ProjectId:
        return await self.room.born(task, step, phrase, source)

    async def leg(
        self,
        project_id: ProjectId,
        capability: CapabilityId,
        stop: TaskStop,
        yes: Agreed | None = None,
    ) -> LegEnded | ErrorMetadata:
        return await self.room.leg(project_id, capability, stop, yes)

    async def sending(
        self, project_id: ProjectId, capability: CapabilityId, yes: Agreed
    ) -> Sending | ErrorMetadata:
        return await self.room.sending(project_id, capability, yes)

    async def may_go(self, project_id: ProjectId, yes: Agreed) -> ErrorMetadata | None:
        return await self.room.may_go(project_id, yes)

    async def tells(self, task: Task) -> bool:
        return await self.room.tells(task)

    async def written(self, project_id: ProjectId, leg: int | None) -> bool:
        return await self.room.written(project_id, leg)

    async def running(self, project_id: ProjectId) -> bool:
        return await self.room.running(project_id)


@dataclass
class Rig:
    """One ELA. :meth:`reborn` is another over the same database."""

    sessions: FakeProjectSession = field(default_factory=FakeProjectSession)
    projects: FakeProjectStore = field(default_factory=FakeProjectStore)
    questions: FakeQuestionStore = field(default_factory=FakeQuestionStore)
    before: World | None = None
    bell: FakeBell = field(default_factory=FakeBell)
    seen: UserSeen = field(default_factory=UserSeen)
    wanting: ErrorMetadata | None = None
    """What the Mac wants for: the test changes it."""
    stopping: asyncio.Event = field(default_factory=asyncio.Event)
    """The stop of ELA, which a signal raises before anybody closes the room."""
    host: FakeCodeHost = field(default_factory=FakeCodeHost)
    phone: FakeBell | None = None
    """The bell of the executor, which rings for a question of the Guardian's."""

    def __post_init__(self) -> None:
        old, door = self.before, Door()
        clock = FakeClock() if old is None else old.clock
        ids = FakeIdGenerator() if old is None else old.ids
        kept: dict[str, Any] = (
            {}
            if old is None
            else {
                "repository": old.repository,
                "audit": old.audit,
                "results": old.results,
                "approvals": old.approvals,
                "store": old.store,
            }
        )
        self.w = world(
            catalogue=SPECS,
            tools=[
                *(ProjectTool(one, door, clock, ids) for one in PROJECT_TRADES),
                *(GitHubTool(one, door, clock, ids) for one in GITHUB_TRADES),
            ],
            verifiers=[ProjectVerifier(one, door) for one in (*PROJECT_TRADES, *GITHUB_TRADES)],
            clock=clock,
            ids=ids,
            bell=self.phone,
            told_elsewhere=door.tells,
            **kept,
        )
        self._sleepers: list[asyncio.Future[None]] = []
        self.room = door.room = ProjectRoom(
            sessions=self.sessions,
            projects=self.projects,
            questions=self.questions,
            approvals=self.w.approvals,
            host=self.host,
            engine=self.w.engine,
            repository=self.w.repository,
            capabilities=self.w.registry,
            audit=self.w.audit,
            clock=clock,
            ids=ids,
            running=set(),
            ground=self._ground,
            bell=self.bell,
            seen=self.seen,
            authorization_ttl=DEFAULT_AUTHORIZATION_TTL,
            sleep=self._sleep,
            ticks=lambda: 0.0,
            stopping=self.stopping,
        )
        self.room.bind(runner=self.w.runner, verifiers=self.w.verifiers)

    def reborn(self, *legs: FakeLeg) -> Rig:
        """ELA after a restart: another room and other processes, the same database."""
        return Rig(
            FakeProjectSession(legs),
            self.projects,
            self.questions,
            self.w,
            self.bell,
            self.seen,
            host=self.host,
            phone=self.phone,
        )

    async def _ground(self) -> ErrorMetadata | None:
        return self.wanting

    async def _sleep(self, seconds: float) -> None:
        sleeper: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._sleepers.append(sleeper)
        await sleeper

    # Time ---------------------------------------------------------------------------------------

    async def later(self, **how_much: float) -> None:
        """Let this much go by, with who sleeps waking in between as their minute ends."""
        self.w.clock.advance(timedelta(**how_much))
        sleepers, self._sleepers = self._sleepers, []
        for one in sleepers:
            if not one.done():
                one.set_result(None)
        await self.quiet()

    async def quiet(self) -> None:
        """Until nothing goes on by itself: the walks are over, or wait for the test."""
        for _ in range(400):
            await asyncio.sleep(0)

    async def until(self, true: Callable[[], object]) -> None:
        async with asyncio.timeout(60):  # for a test that is red, never a time a green one takes
            while not true():
                await asyncio.sleep(0)

    # What a user does ---------------------------------------------------------------------------

    async def task(self, capability: CapabilityId, arguments: JsonMapping) -> Task:
        """A task of one step, as a route or a planner makes it, walked to its end."""
        task = await self.w.engine.create(self.w.intent())
        await self.planned(task, capability, arguments)
        await self.w.runner.run(task.id)
        return await self.w.repository.get(task.id)

    async def planned(self, task: Task, capability: CapabilityId, arguments: JsonMapping) -> None:
        """``task`` with a plan of one step that is not the room's, in the queue."""
        engine, spec = self.w.engine, self.w.registry.get(capability)
        await engine.start_planning(task.id)
        step = TaskStep(
            id=StepId(self.w.ids.new_uuid()),
            created_at=self.w.now,
            goal="a leg",
            required_capabilities=(capability,),
            arguments=arguments,
            risk=spec.risk,
            expected_result="a fact",
            success_conditions=CONDITIONS,
            requires_authorization=spec.requires_authorization,
        )
        plan = TaskPlan(
            id=PlanId(self.w.ids.new_uuid()),
            created_at=self.w.now,
            task_id=task.id,
            goal="a leg",
            steps=(step,),
            author=PlanAuthor(by=PlanAuthorKind.HAND),
        )
        await engine.plan(task.id, plan)
        await engine.queue(task.id, reason="asked")

    async def born(self, folder: str | None = None) -> ProjectId:
        """A project from the user's sentence, through the door every project comes in by."""
        project = await self.room.begin(PHRASE, folder)
        assert not isinstance(project, ErrorMetadata), project
        return project

    async def says(self, project: ProjectId, fact: ProjectFact) -> None:
        await self.room.take(project, fact, TOMMASO)
        await self.quiet()

    async def chosen(self, folder: str | None = None) -> ProjectId:
        """A project whose user chose the model."""
        project = await self.born(folder)
        await self.says(project, ModelChosen(model="opus", by=TOMMASO.id, seen=None))
        return project

    async def agreed(self) -> ProjectId:
        """A project whose user said yes to the goal and the roadmap that were proposed."""
        project = await self.chosen()
        await self.yes(project)
        return project

    async def yes(self, project: ProjectId) -> None:
        proposed = await self.last(project, PlanProposed)
        await self.says(project, PlanApproved(fingerprint=proposed.fingerprint, by=TOMMASO.id))

    async def answer(self, words: str) -> None:
        """The answer to the one question that is open."""
        (one,) = await self.questions.open()
        await self.questions.record_answer(
            one.id, answer=words, answered_by=TOMMASO.id, now=self.w.now
        )
        self.room.wake(one.project_id)
        await self.quiet()

    # What there is to see -----------------------------------------------------------------------

    async def facts(self, project: ProjectId) -> list[ProjectFact]:
        return [one.fact for one in await self.projects.events(project)]

    async def kinds(self, project: ProjectId) -> list[str]:
        return [one.kind for one in await self.facts(project)]

    async def last(self, project: ProjectId, kind: type[_Kind]) -> _Kind:
        return [one for one in await self.facts(project) if isinstance(one, kind)][-1]

    async def open_question(self) -> Question:
        (one,) = await self.questions.open()
        return one

    async def legs_of(self, project: ProjectId) -> list[Task]:
        """The tasks of the legs, in the order they were made."""
        parent = (await self.projects.get(project)).task_id
        tasks = await self.w.repository.tasks(errands=True)
        return [one for one in tasks if one.parent_id == parent]

    async def rows(self, kind: AuditEventType) -> list[AuditEvent]:
        return [one for one in await self.w.audit.read() if one.event_type is kind]


def rig(*legs: FakeLeg, **how: Any) -> Rig:
    return Rig(FakeProjectSession(legs, **how))
