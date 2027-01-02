"""In-memory implementations of every port in :mod:`ela.ports`, for the tests (spec §51).

One fake per port, deterministic and without I/O. Each fake honours the contract of its port —
the same contract tests in ``tests/contracts/`` run on the fakes and on every real adapter — and
records what it receives (``calls``, ``requests``) as tuples, so a test can assert on *what* was
asked, not only on what came back.

A fake that builds entities (the Guardian, a tool, a provider) takes a :class:`~ela.ports.Clock`
and an :class:`~ela.ports.IdGenerator`: an adapter owns its own clock and id source, the caller
never passes "now" to a tool.

This package is for tests only. Rule 6 (ADR 0005) forbids any production module of ``ela`` from
importing it, and rule 7 keeps it dependent on nothing but the standard library, the domain and
the ports.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Collection,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final, NamedTuple, cast
from uuid import UUID

from ela.domain import (
    OF_THE_BELL,
    Admission,
    Approval,
    ApprovalId,
    ApprovalStatus,
    Assignment,
    AssignmentId,
    AssignmentState,
    AuditEvent,
    AuditEventType,
    Authorization,
    AuthorizationId,
    CapabilityId,
    CapabilitySpec,
    DecisionId,
    Device,
    DeviceAvailability,
    DeviceId,
    DeviceRole,
    DeviceStatus,
    Enrollment,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    JsonMapping,
    LegEnded,
    ModelRoute,
    PermissionDecision,
    PermissionOutcome,
    Picture,
    PictureSize,
    PlanAuthor,
    PlanId,
    PowerSource,
    ProbeFamily,
    Project,
    ProjectEvent,
    ProjectId,
    ProviderRequest,
    ProviderResult,
    ProviderResultId,
    ProviderStatus,
    ProviderUsage,
    Question,
    QuestionId,
    RawCapture,
    RawHeardSegment,
    RawObservation,
    RawRecognition,
    RawSpeech,
    RawTranscript,
    Reservation,
    RiskLevel,
    SessionCover,
    StepId,
    Task,
    TaskEvent,
    TaskEventId,
    TaskEventType,
    TaskId,
    TaskPlan,
    TaskState,
    TaskStep,
    TestsRan,
    WorstCase,
)
from ela.ports import (
    ANNOUNCED_FIELDS,
    BRANCH_MOVED,
    DOWNLOAD_GESTURE,
    FOLDER_CHANGED,
    GITHUB_REFUSED,
    HELD,
    HELD_IN_PART,
    NAVIGATION,
    NOT_HELD,
    PROFILE_STEP,
    PROFILE_TASK,
    PROFILE_WINDOW,
    PROJECT_NOT_NOW,
    PROVIDER_BUSY,
    PROVIDER_UNAVAILABLE,
    QUESTION_NOT_KEPT,
    SESSION_STOPPED,
    SHUT_QUIT,
    SHUT_TOLD,
    STARTED_ID,
    VAULT_LOCKED,
    VAULT_UNAUTHENTICATED,
    VAULT_UNLOCKED,
    VERIFICATION_NO_CONDITIONS,
    VERIFICATION_NOT_SUCCEEDED,
    VERIFICATION_UNKNOWN_CONDITION,
    VERIFICATION_WRONG_CAPABILITY,
    Agreed,
    AlreadyExistsError,
    AnotherPage,
    ApprovalAlreadyAnsweredError,
    ApprovalExpiredError,
    AskedQuestion,
    AssignmentExpiredError,
    AssignmentHeldElsewhereError,
    AssignmentNodeBusyError,
    AssignmentStateError,
    AssignmentStillLiveError,
    AuthorizationAlreadyRevokedError,
    AuthorizationExhaustedError,
    AuthorizationExpiredError,
    AuthorizationRevokedError,
    Browser,
    BrowserStopped,
    CallRequest,
    Clock,
    Command,
    CoreUnanswered,
    DeviceRevokedError,
    Downloaded,
    DownloadNotStarted,
    Ending,
    EnrollmentConsumedError,
    EnrollmentExpiredError,
    EnrollmentRoleError,
    Field,
    FileDiff,
    Forwarded,
    FoundFolder,
    GivenFile,
    Glanced,
    IdentityConflictError,
    IdGenerator,
    KeepsQuestion,
    KnownMemory,
    Landed,
    LeftSite,
    LegEnd,
    MemoryYes,
    ModelProvider,
    NotAllowedError,
    NotFoundError,
    NoWindow,
    Opened,
    PageForm,
    PageGone,
    Pictured,
    PlanModel,
    ProfileBusy,
    ProjectLeg,
    Prospect,
    QuestionAlreadyAnsweredError,
    Ran,
    RemotePull,
    RemoteRepository,
    RemoteRun,
    RoutingError,
    Secret,
    Sending,
    SessionEnd,
    SessionHandle,
    SessionHost,
    SessionPlan,
    SessionTool,
    ShortAnswer,
    StopPoint,
    TakenWork,
    TaskStop,
    ToolPort,
    ToolStopped,
    ToSend,
    VaultEntry,
    VaultFailed,
    VaultNotOpen,
    VaultTaken,
    VerifierPort,
    WaitingPage,
    Workflow,
    WorkSeen,
    WorstCases,
    check_answer,
    check_limit,
    check_verifiable,
    tried,
)

__all__ = [
    "DEFAULT_START",
    "FAKE_CALL_WORST",
    "FAKE_CONDITION",
    "FAKE_CURRENCY",
    "FAKE_SESSION_TOOLS",
    "FAKE_WORST_CASE",
    "FakeAccountBrowser",
    "FakeAgentSession",
    "FakeApprovalStore",
    "FakeAssignmentStore",
    "FakeAuditLog",
    "FakeAuthorizationStore",
    "FakeBell",
    "FakeBrowser",
    "FakeCapabilityRegistry",
    "FakeClock",
    "FakeCodeHost",
    "FakeDeviceRegistry",
    "FakeEnrollmentStore",
    "FakeExecutionResultStore",
    "FakeIdGenerator",
    "FakeLauncher",
    "FakeLeg",
    "FakeListening",
    "FakeLocalBeat",
    "FakeMemoryIdentity",
    "FakeMemoryYesStore",
    "FakeModelGateway",
    "FakeModelProvider",
    "FakeModelRouter",
    "FakePage",
    "FakePermissionGuardian",
    "FakePower",
    "FakeProbe",
    "FakeProjectSession",
    "FakeProjectStore",
    "FakeProjectWork",
    "FakeProviderRegistry",
    "FakeQuestionStore",
    "FakeScreenCapture",
    "FakeSpeech",
    "FakeStop",
    "FakeTaskPages",
    "FakeTaskRepository",
    "FakeTextRecognition",
    "FakeTool",
    "FakeToolRegistry",
    "FakeVault",
    "FakeVaultEntry",
    "FakeVerifier",
    "FakeVerifierRegistry",
    "GuardianCall",
    "SessionScript",
    "ToolCall",
    "VerifierCall",
    "finished",
    "session_tool_names",
]

DEFAULT_START: Final = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
"""Where a :class:`FakeClock` starts unless told otherwise."""

FAKE_CONDITION: Final = "fake.ok"
"""The one condition a :class:`FakeVerifier` can check unless told otherwise; it holds."""


# --------------------------------------------------------------------------------------
# Time and identity
# --------------------------------------------------------------------------------------


class FakeClock:
    """A clock that moves only when the test says so (port :class:`~ela.ports.Clock`)."""

    def __init__(self, start: datetime = DEFAULT_START) -> None:
        if start.tzinfo is None or start.tzinfo.utcoffset(start) is None:
            raise ValueError("FakeClock needs a timezone-aware start")
        self._now = start.astimezone(UTC)

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        """Move forward by ``delta``; a negative delta is refused, the fake is monotonic."""
        if delta < timedelta(0):
            raise ValueError("FakeClock only moves forward")
        self._now += delta


class FakeIdGenerator:
    """Sequential, readable UUIDs (port :class:`~ela.ports.IdGenerator`).

    ``00000000-0000-4000-8000-000000000001``, ``...002``, and so on: two fresh generators produce
    the same sequence, so a test can predict the id an entity will get.
    """

    def __init__(self) -> None:
        self._next = 1

    def new_uuid(self) -> UUID:
        value = UUID(f"00000000-0000-4000-8000-{self._next:012d}")
        self._next += 1
        return value


# --------------------------------------------------------------------------------------
# Persistence
# --------------------------------------------------------------------------------------


class FakeTaskRepository:
    """Tasks, their events and their plans in dictionaries (port ``TaskRepository``)."""

    def __init__(self) -> None:
        self._tasks: dict[TaskId, Task] = {}
        self._events: dict[TaskId, tuple[TaskEvent, ...]] = {}
        self._event_ids: set[TaskEventId] = set()
        self._plans: dict[TaskId, TaskPlan] = {}
        self._plan_ids: set[PlanId] = set()

    def _require_parent(self, task: Task) -> None:
        if task.parent_id is not None and task.parent_id not in self._tasks:
            raise NotFoundError("task", task.parent_id)

    def _those(self, errands: bool) -> Iterator[Task]:
        """Every task, or every one a person asked for."""
        return (one for one in self._tasks.values() if errands or one.errand is None)

    async def add(self, task: Task) -> None:
        self._require_parent(task)
        if task.id in self._tasks:
            raise AlreadyExistsError("task", task.id)
        self._tasks[task.id] = task
        self._events[task.id] = ()

    async def save(self, task: Task) -> None:
        self._require_parent(task)
        if task.id not in self._tasks:
            raise NotFoundError("task", task.id)
        self._tasks[task.id] = task

    async def get(self, task_id: TaskId) -> Task:
        try:
            return self._tasks[task_id]
        except KeyError:
            raise NotFoundError("task", task_id) from None

    async def tasks(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState] | None = None,
        limit: int | None = None,
    ) -> tuple[Task, ...]:
        check_limit(limit)
        selected = (t for t in self._those(errands) if states is None or t.state in states)
        return tuple(selected)[:limit]

    async def count(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState] | None = None,
        apart: frozenset[TaskId] = frozenset(),
    ) -> Mapping[TaskState, int]:
        counted: dict[TaskState, int] = {}
        for task in self._those(errands):
            if (states is None or task.state in states) and not apart & {task.id, task.parent_id}:
                counted[task.state] = counted.get(task.state, 0) + 1
        return counted

    async def finished(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState],
        limit: int,
        apart: frozenset[TaskId] = frozenset(),
    ) -> tuple[Task, ...]:
        check_limit(limit)
        selected = [
            (index, task)
            for index, task in enumerate(self._those(errands))
            if task.state in states and not apart & {task.id, task.parent_id}
        ]
        # Newest hour first, the last inserted first on a tie, and no hour at the end: the order
        # the SQL writes as ``finished_at DESC NULLS LAST, seq DESC``.
        selected.sort(
            key=lambda pair: (
                pair[1].finished_at is not None,
                pair[1].finished_at or datetime.min.replace(tzinfo=UTC),
                pair[0],
            ),
            reverse=True,
        )
        return tuple(task for _, task in selected)[:limit]

    async def due(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState] | None = None,
        limit: int | None = None,
    ) -> tuple[Task, ...]:
        check_limit(limit)
        selected = [
            task
            for task in self._those(errands)
            if task.deadline is not None and (states is None or task.state in states)
        ]
        # ``sorted`` is stable, so insertion order breaks ties exactly as ``seq`` does in SQL.
        selected.sort(key=lambda task: cast(datetime, task.deadline))
        return tuple(selected)[:limit]

    async def due_count(self, *, errands: bool, states: frozenset[TaskState] | None = None) -> int:
        return sum(
            1
            for task in self._those(errands)
            if task.deadline is not None and (states is None or task.state in states)
        )

    async def left_running(
        self, *, states: frozenset[TaskState], moves: frozenset[TaskEventType]
    ) -> tuple[TaskId, ...]:
        found = []
        for task in self._tasks.values():
            last = {e.step_id: e.event_type for e in self._events[task.id] if e.event_type in moves}
            if task.state in states and TaskEventType.STEP_STARTED in last.values():
                found.append(task.id)
        return tuple(found)

    async def append_event(self, event: TaskEvent) -> None:
        if event.task_id not in self._tasks:
            raise NotFoundError("task", event.task_id)
        if event.id in self._event_ids:
            raise AlreadyExistsError("task event", event.id)
        self._event_ids.add(event.id)
        self._events[event.task_id] = (*self._events[event.task_id], event)

    async def events(self, task_id: TaskId) -> tuple[TaskEvent, ...]:
        try:
            return self._events[task_id]
        except KeyError:
            raise NotFoundError("task", task_id) from None

    async def add_plan(self, plan: TaskPlan) -> None:
        if plan.task_id not in self._tasks:
            raise NotFoundError("task", plan.task_id)
        if plan.task_id in self._plans or plan.id in self._plan_ids:
            raise AlreadyExistsError("task plan", plan.id)
        self._plans[plan.task_id] = plan
        self._plan_ids.add(plan.id)

    async def plan(self, task_id: TaskId) -> TaskPlan:
        if task_id not in self._tasks:
            raise NotFoundError("task", task_id)
        try:
            return self._plans[task_id]
        except KeyError:
            raise NotFoundError("task plan", task_id) from None


class FakeBell:
    """A bell that remembers what it rang and never touches a network (port ``Bell``).

    ``ready`` is a flag and not a deduction: a test that wants the silent case — no topic, or no
    address to open — turns it off, and one that wants the bell to fail turns ``delivers`` off.
    """

    def __init__(self, *, ready: bool = True, delivers: bool = True, name: str = "fake") -> None:
        self.rung: list[RiskLevel] = []
        self.said: list[str] = []
        """The voices of the projects that rang, by their names: there is nothing else to keep."""
        self.serving: tuple[str, ...] = ()
        self.delivers = delivers
        self._ready = ready
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def ready(self) -> bool:
        return self._ready

    def serving_at(self, addresses: Sequence[str]) -> None:
        """Not a member of the port: the composition hands this over as a callable (ADR 0043 §8),
        and the fake keeps it so a test can wire one the same way production does."""
        self.serving = tuple(addresses)

    async def approval_waiting(self, risk: RiskLevel) -> bool:
        self.rung.append(risk)
        return self.delivers

    async def stage_finished(self) -> bool:
        return self._said("stage_finished")

    async def project_waits_for_you(self) -> bool:
        return self._said("project_waits_for_you")

    async def project_on_hold(self) -> bool:
        return self._said("project_on_hold")

    def _said(self, voice: str) -> bool:
        self.said.append(voice)
        return self.delivers


class FakeAuditLog:
    """An append-only trail kept as a tuple (port :class:`~ela.ports.AuditLog`).

    The state is a tuple rebuilt on every append: not even this class has a list to mutate.
    """

    def __init__(self) -> None:
        self._events: tuple[AuditEvent, ...] = ()

    async def append(self, event: AuditEvent) -> None:
        if any(existing.id == event.id for existing in self._events):
            raise AlreadyExistsError("audit event", event.id)
        self._events = (*self._events, event)

    async def read(
        self,
        *,
        task_id: TaskId | None = None,
        since: datetime | None = None,
        limit: int | None = None,
        newest_first: bool = False,
        authorization_id: AuthorizationId | None = None,
        event_type: AuditEventType | None = None,
    ) -> tuple[AuditEvent, ...]:
        check_limit(limit)
        source = reversed(self._events) if newest_first else self._events
        selected = (
            event
            for event in source
            if (task_id is None or event.task_id == task_id)
            and (since is None or event.created_at >= since)
            and (authorization_id is None or event.authorization_id == authorization_id)
            and (event_type is None or event.event_type is event_type)
        )
        return tuple(selected)[:limit]


class FakeDeviceRegistry:
    """Nodes by id (port :class:`~ela.ports.DeviceRegistryPort`).

    ``devices`` seeds the registry in the order given, as :class:`FakeCapabilityRegistry` and
    :class:`FakeToolRegistry` do: a test that needs a node to exist should not have to await it.
    """

    def __init__(self, devices: Iterable[Device] = ()) -> None:
        self._devices: dict[DeviceId, Device] = {device.id: device for device in devices}
        self._secret_hashes: dict[DeviceId, str] = {}

    async def register(self, device: Device) -> None:
        if device.id in self._devices:
            raise AlreadyExistsError("device", device.id)
        self._devices[device.id] = device

    async def update(self, device: Device) -> None:
        if device.id not in self._devices:
            raise NotFoundError("device", device.id)
        self._devices[device.id] = device

    async def get(self, device_id: DeviceId) -> Device:
        try:
            return self._devices[device_id]
        except KeyError:
            raise NotFoundError("device", device_id) from None

    async def devices(self) -> tuple[Device, ...]:
        return tuple(self._devices.values())

    async def enroll(self, device: Device, *, secret_hash: str) -> None:
        await self.register(device)
        self._secret_hashes[device.id] = secret_hash

    async def secret_hash(self, device_id: DeviceId) -> str | None:
        await self.get(device_id)
        return self._secret_hashes.get(device_id)

    async def announce(self, device: Device, *, expected_revision: int) -> int:
        current = await self.get(device.id)
        if current.revoked_at is not None:
            raise DeviceRevokedError(device.id, current.revoked_at)
        if current.revision != expected_revision:
            raise IdentityConflictError(device.id, expected_revision, current.revision)
        declared = {field: getattr(device, field) for field in ANNOUNCED_FIELDS}
        revision = expected_revision + 1
        self._devices[device.id] = current.model_copy(update={**declared, "revision": revision})
        return revision

    async def observe(
        self,
        device_id: DeviceId,
        *,
        seen_at: datetime,
        availability: DeviceAvailability,
        status: DeviceStatus | None = None,
        current_workload: float | None = None,
        power_source: PowerSource | None = None,
    ) -> None:
        current = await self.get(device_id)
        observed: dict[str, object] = {"last_seen_at": seen_at, "availability": availability}
        if status is not None:
            observed["status"] = status
        if current_workload is not None:
            observed["current_workload"] = current_workload
        if power_source is not None:
            observed["power_source"] = power_source
        self._devices[device_id] = current.model_copy(update=observed)

    async def revoke(self, device_id: DeviceId, *, at: datetime) -> bool:
        current = await self.get(device_id)
        if current.revoked_at is not None:
            return False
        self._devices[device_id] = current.model_copy(update={"revoked_at": at})
        return True


class FakeEnrollmentStore:
    """One-shot codes by hash (port :class:`~ela.ports.EnrollmentStore`).

    Never a hash in an error: the same discipline as the adapter, so a test that passes on the
    fake is not passing on something the adapter could not do.
    """

    def __init__(self) -> None:
        self._codes: dict[str, Enrollment] = {}

    async def offer(self, enrollment: Enrollment) -> None:
        if self._codes.get(enrollment.code_hash) is not None:
            raise AlreadyExistsError("enrollment", "code")
        self._codes[enrollment.code_hash] = enrollment

    async def consume(
        self, code_hash: str, *, device_id: DeviceId, now: datetime, role: DeviceRole
    ) -> Enrollment:
        """The order of the port: unknown, spent, the wrong role, expired (M12.5 dec. C.5)."""
        enrollment = self._codes.get(code_hash)
        if enrollment is None:
            raise NotFoundError("enrollment", "code")
        if enrollment.device_id is not None:
            raise EnrollmentConsumedError(enrollment.device_id)
        if enrollment.role is not role:
            raise EnrollmentRoleError(enrollment.role, role)
        if enrollment.expires_at <= now:
            raise EnrollmentExpiredError(enrollment.expires_at)
        spent = enrollment.model_copy(update={"consumed_at": now, "device_id": device_id})
        self._codes[code_hash] = spent
        return spent


class FakeAssignmentStore:
    """Work handed to remote nodes, by id, in insertion order (port ``AssignmentStore``).

    Kept as **rows** — the field values of each assignment — and every read rebuilds the entity,
    validated, the way the adapter's mapper does. A move writes fields of the row and never copies
    the entity: ``model_copy`` does not run the validators, which is why architecture rules 5 and
    15 watch it, and a move the entity refuses must fail here as it fails on a real read.

    Every move checks what the adapter's conditional ``UPDATE`` checks, in the port's order, and
    writes only when everything holds: the same refusals for the same reasons, so a test that
    passes on the fake is not passing on something the adapter could not do. The two constraints
    the table holds — one id, one assignment per step that is not ``EXPIRED`` — are checked by
    scanning, like the ``STARTED`` index of :class:`FakeExecutionResultStore`.
    """

    def __init__(self) -> None:
        self._rows: dict[AssignmentId, dict[str, Any]] = {}

    async def add(self, assignment: Assignment) -> None:
        if assignment.id in self._rows:
            raise AlreadyExistsError("assignment", assignment.id)
        if any(
            row["task_id"] == assignment.task_id
            and row["step_id"] == assignment.step_id
            and row["state"] is not AssignmentState.EXPIRED
            for row in self._rows.values()
        ):
            raise AlreadyExistsError("open assignment for step", assignment.step_id)
        self._rows[assignment.id] = assignment.model_dump()

    async def get(self, assignment_id: AssignmentId) -> Assignment:
        return Assignment.model_validate(self._row(assignment_id))

    async def for_step(self, task_id: TaskId, step_id: StepId) -> tuple[Assignment, ...]:
        return tuple(
            Assignment.model_validate(row)
            for row in self._rows.values()
            if row["task_id"] == task_id and row["step_id"] == step_id
        )

    async def offered_to(self, device_id: DeviceId) -> tuple[Assignment, ...]:
        return tuple(
            Assignment.model_validate(row)
            for row in self._rows.values()
            if row["device_id"] == device_id and row["state"] is AssignmentState.OFFERED
        )

    async def claim(
        self,
        assignment_id: AssignmentId,
        *,
        device_id: DeviceId,
        now: datetime,
        expires_at: datetime,
    ) -> Assignment:
        row = self._movable(assignment_id, device_id, AssignmentState.OFFERED, now)
        if any(
            held["device_id"] == device_id
            and held["state"] is AssignmentState.CLAIMED
            and held["expires_at"] > now
            for held in self._rows.values()
        ):
            raise AssignmentNodeBusyError(assignment_id, device_id)
        return self._write(
            assignment_id,
            {**row, "state": AssignmentState.CLAIMED, "claimed_at": now, "expires_at": expires_at},
        )

    async def deliver(
        self, assignment_id: AssignmentId, *, device_id: DeviceId, now: datetime, digest: str
    ) -> Assignment:
        row = self._movable(assignment_id, device_id, AssignmentState.CLAIMED, now)
        return self._write(
            assignment_id,
            {
                **row,
                "state": AssignmentState.DELIVERED,
                "delivered_at": now,
                "delivery_digest": digest,
            },
        )

    async def renew(
        self,
        assignment_id: AssignmentId,
        *,
        device_id: DeviceId,
        now: datetime,
        expires_at: datetime,
    ) -> Assignment:
        row = self._movable(assignment_id, device_id, AssignmentState.CLAIMED, now)
        return self._write(assignment_id, {**row, "expires_at": expires_at})

    async def withdraw(self, assignment_id: AssignmentId, *, now: datetime) -> Assignment:
        row = self._row(assignment_id)
        if row["state"] is not AssignmentState.OFFERED:
            return Assignment.model_validate(row)
        return self._write(assignment_id, {**row, "state": AssignmentState.WITHDRAWN})

    async def expire(self, assignment_id: AssignmentId, *, now: datetime) -> Assignment:
        row = self._row(assignment_id)
        if row["state"] is AssignmentState.EXPIRED:
            return Assignment.model_validate(row)
        if row["state"] is AssignmentState.DELIVERED:
            raise AssignmentStateError(assignment_id, row["state"])
        if row["expires_at"] > now:
            raise AssignmentStillLiveError(assignment_id, row["expires_at"])
        return self._write(assignment_id, {**row, "state": AssignmentState.EXPIRED})

    async def cut_short(self, device_id: DeviceId, *, now: datetime) -> int:
        live = [
            assignment_id
            for assignment_id, row in self._rows.items()
            if row["device_id"] == device_id
            and row["state"] in {AssignmentState.OFFERED, AssignmentState.CLAIMED}
            and row["expires_at"] > now
        ]
        for assignment_id in live:
            self._write(assignment_id, {**self._rows[assignment_id], "expires_at": now})
        return len(live)

    def _row(self, assignment_id: AssignmentId) -> dict[str, Any]:
        try:
            return self._rows[assignment_id]
        except KeyError:
            raise NotFoundError("assignment", assignment_id) from None

    def _movable(
        self,
        assignment_id: AssignmentId,
        device_id: DeviceId,
        state: AssignmentState,
        now: datetime,
    ) -> dict[str, Any]:
        """What a move's ``UPDATE`` asks of the row, in the port's order."""
        row = self._row(assignment_id)
        if row["device_id"] != device_id:
            raise AssignmentHeldElsewhereError(assignment_id, row["device_id"])
        if row["state"] is not state:
            raise AssignmentStateError(assignment_id, row["state"])
        if row["expires_at"] <= now:
            raise AssignmentExpiredError(assignment_id, row["expires_at"])
        return row

    def _write(self, assignment_id: AssignmentId, row: dict[str, Any]) -> Assignment:
        """The row, validated as an entity before it is kept: a move the entity refuses is not."""
        moved = Assignment.model_validate(row)
        self._rows[assignment_id] = row
        return moved


class FakeAuthorizationStore:
    """Grants by id, with a use counter each (port :class:`~ela.ports.AuthorizationStore`).

    **It keeps rows, as the SQL store does, and reads them back** — the shape of the fake of the
    assignments. A revocation writes ``revoked_at`` into the row and the read rebuilds the grant:
    nothing here coins or widens a grant (rule 15), and ``ela.testing`` imports nothing but the
    domain and the ports (contract 6) — so it cannot borrow a function of ``ela.permissions``
    (M13.12, ADR 0062)."""

    def __init__(self) -> None:
        self._rows: dict[AuthorizationId, dict[str, Any]] = {}
        self._uses: dict[AuthorizationId, int] = {}

    async def grant(self, authorization: Authorization) -> None:
        if authorization.id in self._rows:
            raise AlreadyExistsError("authorization", authorization.id)
        self._rows[authorization.id] = authorization.model_dump()
        self._uses[authorization.id] = 0

    async def get(self, authorization_id: AuthorizationId) -> Authorization:
        try:
            return Authorization.model_validate(self._rows[authorization_id])
        except KeyError:
            raise NotFoundError("authorization", authorization_id) from None

    async def for_capability(self, capability_id: CapabilityId) -> tuple[Authorization, ...]:
        return tuple(
            Authorization.model_validate(row)
            for row in self._rows.values()
            if row["capability_id"] == capability_id
        )

    async def uses(self, authorization_id: AuthorizationId) -> int:
        try:
            return self._uses[authorization_id]
        except KeyError:
            raise NotFoundError("authorization", authorization_id) from None

    async def revoke(self, authorization_id: AuthorizationId, *, at: datetime) -> Authorization:
        """Same rules as the SQL store: unknown, already revoked — the first instant stays —, or
        the instant written into the row, once."""
        grant = await self.get(authorization_id)
        if grant.revoked_at is not None:
            raise AuthorizationAlreadyRevokedError(authorization_id, grant.revoked_at)
        self._rows[authorization_id]["revoked_at"] = at
        return await self.get(authorization_id)

    async def consume(self, authorization_id: AuthorizationId, *, now: datetime) -> int:
        """Same rules as the SQL store, in the same order: unknown, revoked, expired, exhausted,
        count."""
        grant = await self.get(authorization_id)
        uses = self._uses[authorization_id]
        if grant.revoked_at is not None:
            raise AuthorizationRevokedError(authorization_id, grant.revoked_at)
        if grant.expires_at is not None and grant.expires_at <= now:
            raise AuthorizationExpiredError(authorization_id, grant.expires_at)
        if grant.max_uses is not None and uses >= grant.max_uses:
            raise AuthorizationExhaustedError(authorization_id, uses, grant.max_uses)
        self._uses[authorization_id] = uses + 1
        return uses + 1


class FakeApprovalStore:
    """Requests for consent by id, answered once (port :class:`~ela.ports.ApprovalStore`)."""

    def __init__(self) -> None:
        self._approvals: dict[ApprovalId, Approval] = {}

    async def add(self, approval: Approval) -> None:
        if approval.status is not ApprovalStatus.PENDING:
            raise ValueError(f"a request is added PENDING, not {approval.status.value}")
        if approval.id in self._approvals:
            raise AlreadyExistsError("approval", approval.id)
        self._approvals[approval.id] = approval

    async def get(self, approval_id: ApprovalId) -> Approval:
        try:
            return self._approvals[approval_id]
        except KeyError:
            raise NotFoundError("approval", approval_id) from None

    async def for_task(self, task_id: TaskId) -> tuple[Approval, ...]:
        return tuple(a for a in self._approvals.values() if a.task_id == task_id)

    async def pending(
        self, *, now: datetime | None = None, limit: int | None = None
    ) -> tuple[Approval, ...]:
        check_limit(limit)
        waiting = [
            approval
            for approval in self._approvals.values()
            if approval.status is ApprovalStatus.PENDING
            and not (
                now is not None and approval.expires_at is not None and approval.expires_at <= now
            )
        ]
        return tuple(waiting if limit is None else waiting[:limit])

    async def respond(
        self,
        approval_id: ApprovalId,
        *,
        status: ApprovalStatus,
        responded_by: str,
        now: datetime,
    ) -> Approval:
        """Same rules as the SQL store, in the same order: bad status, unknown, answered,
        expired, then the write."""
        check_answer(status)
        approval = await self.get(approval_id)
        if approval.status is not ApprovalStatus.PENDING:
            raise ApprovalAlreadyAnsweredError(approval_id, approval.status)
        if approval.expires_at is not None and approval.expires_at <= now:
            raise ApprovalExpiredError(approval_id, approval.expires_at)
        answered = approval.model_copy(
            update={"status": status, "responded_by": responded_by, "responded_at": now}
        )
        self._approvals[approval_id] = answered
        return answered


class FakeProjectStore:
    """Projects by id, each with its facts in order (port :class:`~ela.ports.ProjectStore`)."""

    def __init__(self) -> None:
        self._projects: dict[ProjectId, Project] = {}
        self._events: list[ProjectEvent] = []

    async def add(self, project: Project) -> None:
        if project.id in self._projects:
            raise AlreadyExistsError("project", project.id)
        self._projects[project.id] = project

    async def get(self, project_id: ProjectId) -> Project:
        try:
            return self._projects[project_id]
        except KeyError:
            raise NotFoundError("project", project_id) from None

    async def all(self) -> tuple[Project, ...]:
        return tuple(self._projects.values())

    async def note(self, event: ProjectEvent) -> None:
        await self.get(event.project_id)
        if any(one.id == event.id for one in self._events):
            raise AlreadyExistsError("fact of a project", event.id)
        self._events.append(event)

    async def events(self, project_id: ProjectId) -> tuple[ProjectEvent, ...]:
        return tuple(one for one in self._events if one.project_id == project_id)


class FakeQuestionStore:
    """Questions of the sessions by id, answered once (port :class:`~ela.ports.QuestionStore`)."""

    def __init__(self) -> None:
        self._questions: dict[QuestionId, Question] = {}

    async def add(self, question: Question) -> None:
        if question.answer is not None:
            raise ValueError("a question is added without an answer")
        if question.id in self._questions:
            raise AlreadyExistsError("question", question.id)
        self._questions[question.id] = question

    async def get(self, question_id: QuestionId) -> Question:
        try:
            return self._questions[question_id]
        except KeyError:
            raise NotFoundError("question", question_id) from None

    async def open(self) -> tuple[Question, ...]:
        return tuple(one for one in self._questions.values() if one.answer is None)

    async def of_project(self, project_id: ProjectId) -> tuple[Question, ...]:
        return tuple(one for one in self._questions.values() if one.project_id == project_id)

    async def record_answer(
        self, question_id: QuestionId, *, answer: str, answered_by: str, now: datetime
    ) -> Question:
        question = await self.get(question_id)
        if question.answer is not None:
            raise QuestionAlreadyAnsweredError(question_id)
        answered = question.model_copy(
            update={"answer": answer, "answered_by": answered_by, "answered_at": now}
        )
        self._questions[question_id] = answered
        return answered

    async def mark_heard(self, heard: Collection[QuestionId], *, now: datetime) -> None:
        for one in tuple(self._questions.values()):
            if one.id in heard and one.answer is not None and one.heard_at is None:
                self._questions[one.id] = one.model_copy(update={"heard_at": now})


class FakeExecutionResultStore:
    """Results by id, insert-only (port :class:`~ela.ports.ExecutionResultStore`).

    Two refusals, as the port describes: a repeated id, and a second ``STARTED`` record for a
    step that already has one (ADR 0021 §1-bis).
    """

    def __init__(self) -> None:
        self._results: dict[ExecutionId, ExecutionResult] = {}

    async def add(self, result: ExecutionResult) -> None:
        # What the domain refuses is refused here too, as by the SQL store (M13.1c, ADR 0055): a
        # copy skips the validators, and a fake that kept it would pass what production fails.
        result = ExecutionResult.model_validate(result.model_dump())
        if result.id in self._results:
            raise AlreadyExistsError("execution result", result.id)
        if result.status is ExecutionStatus.STARTED and any(
            held.status is ExecutionStatus.STARTED
            and held.task_id == result.task_id
            and held.step_id == result.step_id
            for held in self._results.values()
        ):
            raise AlreadyExistsError("started record for step", result.step_id)
        self._results[result.id] = result

    async def get(self, result_id: ExecutionId) -> ExecutionResult:
        try:
            return self._results[result_id]
        except KeyError:
            raise NotFoundError("execution result", result_id) from None

    async def for_step(self, task_id: TaskId, step_id: StepId) -> tuple[ExecutionResult, ...]:
        return tuple(
            r for r in self._results.values() if r.task_id == task_id and r.step_id == step_id
        )

    async def for_task(self, task_id: TaskId) -> tuple[ExecutionResult, ...]:
        return tuple(r for r in self._results.values() if r.task_id == task_id)

    async def spending(self, since: datetime, until: datetime) -> tuple[ExecutionResult, ...]:
        """The period's reservations and what closes them, as the SQL store reads them."""
        reservations = [
            r
            for r in self._results.values()
            if r.status is ExecutionStatus.STARTED
            and r.worst_case is not None
            and since <= r.created_at < until
        ]
        ids = {str(r.id) for r in reservations}
        closing = [
            r
            for r in self._results.values()
            if r.status is not ExecutionStatus.STARTED and r.metadata.get(STARTED_ID) in ids
        ]
        return (*reservations, *closing)

    async def reserve(
        self,
        record: ExecutionResult,
        since: datetime,
        until: datetime,
        admits: Callable[[tuple[ExecutionResult, ...]], bool],
    ) -> bool:
        """The read and the insert with nothing between them that yields to the event loop: the
        fake's reads do not suspend, so one call is one step of the loop."""
        if not admits(await self.spending(since, until)):
            return False
        await self.add(record)
        return True


# --------------------------------------------------------------------------------------
# Capabilities, decisions and tools
# --------------------------------------------------------------------------------------


class FakeCapabilityRegistry:
    """Specifications by id, fixed at construction (:class:`~ela.ports.CapabilityRegistryPort`).

    Read-only like the port (ADR 0010): the specifications are given to the constructor, a
    duplicate id is an :class:`~ela.ports.AlreadyExistsError`, and nothing can be added later.
    Unlike the real registry it validates nothing else: a test may register a HIGH capability to
    see it denied.
    """

    def __init__(self, specs: Iterable[CapabilitySpec] = ()) -> None:
        catalogue: dict[CapabilityId, CapabilitySpec] = {}
        for spec in specs:
            if spec.id in catalogue:
                raise AlreadyExistsError("capability", spec.id)
            catalogue[spec.id] = spec
        self._specs: Mapping[CapabilityId, CapabilitySpec] = MappingProxyType(catalogue)

    def get(self, capability_id: CapabilityId) -> CapabilitySpec:
        try:
            return self._specs[capability_id]
        except KeyError:
            raise NotFoundError("capability", capability_id) from None

    def specs(self) -> tuple[CapabilitySpec, ...]:
        return tuple(self._specs.values())


class GuardianCall(NamedTuple):
    """What a :class:`FakePermissionGuardian` was asked, verbatim."""

    capability: CapabilitySpec
    arguments: JsonMapping
    task: Task | None
    step: TaskStep | None
    authorization: Authorization | None
    authorization_uses: int
    author: PlanAuthor | None = None
    session: SessionCover | None = None
    device_id: DeviceId | None = None


class FakePermissionGuardian:
    """A Guardian driven by a table (port :class:`~ela.ports.PermissionGuardianPort`).

    ``outcomes`` maps a capability id to the outcome to return. Anything not in the table is
    ``DENIED`` with an explicit reason: the fail-safe of §33 holds in the fake as well, so a test
    that forgets to configure a capability sees a denial, never a silent permission.
    """

    def __init__(
        self,
        clock: Clock,
        ids: IdGenerator,
        *,
        outcomes: Mapping[CapabilityId, PermissionOutcome] | None = None,
    ) -> None:
        self._clock = clock
        self._ids = ids
        self._outcomes: dict[CapabilityId, PermissionOutcome] = dict(outcomes or {})
        self.calls: tuple[GuardianCall, ...] = ()

    def decide(
        self,
        capability: CapabilitySpec,
        arguments: JsonMapping,
        *,
        task: Task | None = None,
        step: TaskStep | None = None,
        authorization: Authorization | None = None,
        authorization_uses: int = 0,
        author: PlanAuthor | None = None,
        session: SessionCover | None = None,
        device_id: DeviceId | None = None,
    ) -> PermissionDecision:
        self.calls = (
            *self.calls,
            GuardianCall(
                capability,
                arguments,
                task,
                step,
                authorization,
                authorization_uses,
                author,
                session,
                device_id,
            ),
        )
        outcome = self._outcomes.get(capability.id)
        if outcome is None:
            outcome = PermissionOutcome.DENIED
            reason = f"no rule for {capability.id}: denied by default (§33)"
        else:
            reason = f"configured outcome for {capability.id}"
        return PermissionDecision(
            id=DecisionId(self._ids.new_uuid()),
            created_at=self._clock.now(),
            capability_id=capability.id,
            outcome=outcome,
            risk=capability.risk,
            reason=reason,
            task_id=None if task is None else task.id,
            step_id=None if step is None else step.id,
            authorization_id=None if authorization is None else authorization.id,
        )


class FakeStop:
    """The stop of a task as a tool sees it, scripted by the test (port ``TaskStop``, M6.3c).

    The two sides of a tool's point, built and never waited for: ``stopped=True`` is a task stopped
    **before** the point — :meth:`listen` raises ``ToolStopped`` and the port sees no effect —;
    ``after=<point>`` is a task stopped **right after** the tool passed it — the listening there
    goes through, and the stop is raised the instant after. ``listened`` is every place the tool
    listened at, in order: what a test reads to know the tool listened where it declared.
    """

    def __init__(
        self,
        *,
        stopped: bool = False,
        after: str | None = None,
        unanswered: str | None = None,
        yes_at: str | None = None,
    ) -> None:
        self.event = asyncio.Event()
        if stopped:
            self.event.set()
        self.after = after
        self.listened: list[str] = []
        self.asked_at: list[str] = []
        """Every place the tool asked at, in order (M13.11, the stop; ADR 0080)."""
        self.unanswered = unanswered
        """The place where the question gets no answer: awaited there, :meth:`asked` raises
        :class:`~ela.ports.CoreUnanswered` — the node's Core that did not answer."""
        self.yes_at = yes_at
        """The place where the question answers yes: the stop the Core wrote by then, raised by
        the asking — as a node's stop raises it on a yes (M13.11, ADR 0080 §2)."""

    def listen(self, where: str) -> None:
        self.listened.append(where)
        if self.event.is_set():
            raise ToolStopped(where)
        if where == self.after:
            self.event.set()

    def is_set(self) -> bool:
        return self.event.is_set()

    def stopped(self) -> Awaitable[object]:
        return self.event.wait()

    def asked(self, where: str) -> Awaitable[object]:
        self.asked_at.append(where)
        return self._answer(where)

    async def _answer(self, where: str) -> None:
        if where == self.unanswered:
            raise CoreUnanswered(f"the Core did not answer before {where}")
        if where == self.yes_at:
            self.event.set()


class ToolCall(NamedTuple):
    """One execution a :class:`FakeTool` accepted."""

    decision: PermissionDecision
    arguments: JsonMapping


class FakeLauncher:
    """A launcher that launches nothing and remembers what it was handed (port ``CommandLauncher``).

    What a real child receives is asserted on real children
    (``tests/infrastructure/machine/test_launcher.py``); this is for the tests of the tool and of
    the executor, which need to know **what the tool decided** and **how many times it launched**.
    """

    def __init__(self, ran: Ran | None = None) -> None:
        self.ran = Ran(Ending.EXITED, code=0) if ran is None else ran
        self.commands: tuple[Command, ...] = ()

    async def run(self, command: Command, stop: TaskStop) -> Ran:
        """The command «starts» — it is remembered — and a stop of its task already raised ends it
        as the real launcher would, with the group stopped (M6.3c)."""
        self.commands = (*self.commands, command)
        if stop.is_set():
            return Ran(Ending.HALTED, signal=15)
        return self.ran


@dataclass
class FakePage:
    """What a :class:`FakeBrowser` page answers (M13.4): a script, not a browser.

    ``texts`` maps a selector to the text of its element, and ``None`` to the whole page's;
    ``counts`` how many elements a selector finds — one when it is not listed —; ``fields`` what an
    element declares; ``left`` a navigation the boundary refused at the opening,
    ``left_after_click`` one the click started; ``shown`` whether an awaited text appears, and
    ``changes_to`` the text the page shows once the tool is done with it, for the verifier's look.
    ``second_factor`` is whether the page asks for a one-time code — what only the browser with
    the profile says (M13.9). ``landed`` is where the page is after the click — ``None`` for
    where it was opened —, ``landed_status`` the status of its document then, and
    ``counts_after_click`` what a selector finds once the click was made: what a login leaves to
    read (decision 106). ``another`` is the page this one opened, which was stopped — ``None``
    when it opened none (M13.4f).

    **Where the page is** is ``address`` from the opening, and ``landed`` once the click was
    made: the boundary of the page is asked about it at every use (:class:`FakeBrowser`).
    """

    status: int | None = 200
    address: str | None = None
    title: str = "a page"
    texts: dict[str | None, str] = field(default_factory=lambda: {None: "the text of the page"})
    counts: dict[str, int] = field(default_factory=dict)
    fields: dict[str, Field] = field(default_factory=dict)
    left: str | None = None
    left_after_click: str | None = None
    shown: bool = True
    changes_to: dict[str | None, str] | None = None
    second_factor: bool = False
    landed: str | None = None
    landed_status: int | None = 200
    counts_after_click: dict[str, int] = field(default_factory=dict)
    another: AnotherPage | None = None
    waited: str | None = None
    """What a page taken back with ``resume`` says the boundary refused while it waited between
    two steps (M13.10): :attr:`~ela.ports.Opened.waited`."""
    forms: tuple[PageForm, ...] = ()
    """The forms that hold a password field, as the browser with the profile reads them
    (M13.10)."""
    download: bytes | None = None
    """What a download gesture on this page writes — the bytes the browser would put in the folder
    of the target under a name of its own —, ``None`` for a gesture that starts no download
    (M13.13)."""
    download_refused: str | None = None
    """The address of a download the page started while the door was closed (M13.13)."""
    unreachable: str | None = None
    """The address the browser tried to reach, when the page it shows — ``address``, or
    ``landed`` once the click was made — is **its own page** for it (M13.9b, ADR 0066): what the
    boundary is asked about, through :func:`~ela.ports.tried`, as the adapters do."""


@dataclass
class FakeVaultEntry:
    """One entry of a :class:`FakeVault`: what the vault holds, and how its username is shown."""

    id: str
    name: str
    addresses: tuple[str, ...]
    username: str
    password: str | None
    shown: str = ""
    """The username masked, as the adapter would give it before a yes."""


class FakeVault:
    """A vault a test fills (port :class:`~ela.ports.Vault`).

    ``state`` is what the vault says of itself; ``key`` the session key that opens it. Before a
    yes, :meth:`find` gives every entry **without a value** — the username as ``shown`` —; after
    one, :meth:`take` gives the addresses and the two secrets. ``calls`` records what was asked,
    in order; ``raising[member]`` is raised by that member instead of answering.
    """

    def __init__(
        self,
        entries: Iterable[FakeVaultEntry] = (),
        *,
        state: str = VAULT_UNLOCKED,
        key: str = "the-key-of-the-fake-vault",
    ) -> None:
        self.entries: list[FakeVaultEntry] = list(entries)
        self.state = state
        self.key = key
        self.calls: list[str] = []
        self.raising: dict[str, Exception] = {}

    def _asked(self, member: str, said: str = "") -> None:
        self.calls.append(f"{member}:{said}" if said else member)
        if member in self.raising:
            raise self.raising[member]

    async def status(self) -> str:
        self._asked("status")
        return self.state

    async def unlock(self, key: Secret) -> bool:
        self._asked("unlock")
        if self.state == VAULT_UNAUTHENTICATED or key.reveal() != self.key:
            return False
        self.state = VAULT_UNLOCKED
        return True

    async def lock(self) -> None:
        self._asked("lock")
        if self.state == VAULT_UNLOCKED:
            self.state = VAULT_LOCKED

    async def forget(self) -> None:
        self._asked("forget")
        if self.state == VAULT_UNLOCKED:
            self.state = VAULT_LOCKED

    async def find(self, address: str) -> tuple[VaultEntry, ...]:
        self._asked("find", address)
        if self.state != VAULT_UNLOCKED:
            raise VaultNotOpen(self.state)
        return tuple(
            VaultEntry(
                id=entry.id,
                name=entry.name,
                addresses=entry.addresses,
                username=entry.shown,
                has_password=bool(entry.password),
            )
            for entry in self.entries
        )

    async def take(self, entry: str) -> VaultTaken:
        self._asked("take", entry)
        if self.state != VAULT_UNLOCKED:
            raise VaultNotOpen(self.state)
        for held in self.entries:
            if held.id == entry and held.password:
                return VaultTaken(
                    addresses=held.addresses,
                    username=Secret(held.username),
                    password=Secret(held.password),
                )
        raise VaultFailed("bw get item failed: no such entry, or it could not be read")


class FakeBrowser:
    """A browser that opens nothing and remembers what it was asked (port ``Browser``, M13.4).

    What a real browser does is asserted on a real browser
    (``tests/infrastructure/machine/test_browser.py``); this is for the tool, the verifiers, the
    executor and the API, which need to know **what the tool decided** — the address, the boundary,
    each gesture — and to answer **when the test decides**. ``raising`` makes one member raise the
    given error; ``click_reached`` and ``click_released``, when set, hold the click until the test
    lets it go — the precondition of a stop given halfway, built instead of waited for.
    :meth:`stall` does the same for ``count`` and ``text`` (M13.4b): a cancellation that arrives
    **after the opening** needs the tool held on the page, and a read has no click to be held at.

    A page handed to a task with :meth:`hold` (M13.10) is in ``holding``, and the look leaves it
    open; :meth:`resume` takes it back with a new boundary and is in ``resumed``.

    **Every use of a page asks the boundary where the page is, before and after, as the real
    adapters do** (M13.4f, ADR 0064 §4) — the function the tool handed to :meth:`open`, about
    the address the page of the script is at — and raises :class:`~ela.ports.LeftSite`: a fake
    that did not would let a tool's test pass on a page the real browser refuses, and an
    architecture test finds it. ``moves[member]`` is where the page is found **when that member
    is reached**, ``moves_during[member]`` where it has gone **once the member has done its
    work**: the page that ends elsewhere at a step of a tool, built instead of raced for.
    """

    def __init__(self, page: FakePage | None = None, *, installed: bool = True) -> None:
        self.page = FakePage() if page is None else page
        self.installed_answer = installed
        self.raising: dict[str, Exception] = {}
        self.opened: list[str] = []
        self.allowed: list[Callable[[str], bool]] = []
        self.openings: list[str] = []
        """The name each :meth:`open` was given (M13.11, ADR 0075 §7)."""
        self.kills: dict[str, tuple[str, ...]] = {}
        """What a test says the closings of an opening killed: :meth:`killed_under` hands it over
        once, and takes it away."""
        self.fills: list[tuple[str, str]] = []
        self.clicks: list[str] = []
        self.kept: list[str] = []
        self.closed: list[str] = []
        self.glances: list[tuple[str, str | None, str | None, float]] = []
        self.click_reached: asyncio.Event | None = None
        self.click_released: asyncio.Event | None = None
        self.launch_reached: asyncio.Event | None = None
        self.launch_released: asyncio.Event | None = None
        """Held, when set, while «the browser starts» — before the navigation and its listening
        (M6.3c): the window where a stop finds the site not yet visited."""
        self.killed: tuple[str, ...] = ()
        """What :meth:`settle` answers it had to kill: nothing, unless the test says otherwise."""
        self.settled: list[Callable[[], Awaitable[None]]] = []
        """The grace of every :meth:`settle`, in order: what ELA's close gave it (M13.4e)."""
        self.moves: dict[str, str] = {}
        self.moves_during: dict[str, str] = {}
        self.appearing: dict[str, asyncio.Event] = {}
        """The elements :meth:`appear_later` holds: :meth:`appeared` waits for each until the test
        sets its event (M13.10)."""
        self.waited: list[str] = []
        """Every selector :meth:`appeared` was asked to wait for, in order."""
        self.given: list[tuple[str, GivenFile]] = []
        """Every file given to a page, with the selector of its field (M13.13)."""
        self.holding_a_file: list[str] = []
        """Every page that holds a file since it was given one (M13.13)."""
        self.downloads: list[tuple[str, str]] = []
        """Every download asked of a page — its selector and the folder — in order (M13.13)."""
        self.holding: list[str] = []
        """Every page handed to a task with :meth:`hold`, in order (M13.10)."""
        self.resumed: list[str] = []
        """Every page taken back with :meth:`resume`, in order."""
        self._kept_by_a_task: set[str] = set()
        self._open: dict[str, bool] = {}
        self._boundaries: dict[str, Callable[[str], bool]] = {}
        self._where: str | None = None
        self._clicked = False
        self._stopped = False
        self._held: dict[str, tuple[asyncio.Event, asyncio.Event]] = {}

    def _raise(self, member: str) -> None:
        error = self.raising.get(member)
        if error is not None:
            raise error

    def stall(self, member: str) -> tuple[asyncio.Event, asyncio.Event]:
        """Hold ``count``, ``appeared``, ``text`` — or a download while its file arrives — from now
        on: the first event is set when the member is reached, and the member answers when the
        test sets the second."""
        if member not in ("count", "appeared", "text", "download", "downloaded_from"):
            raise ValueError(f"{member} is not a member this fake holds")
        self._held[member] = (asyncio.Event(), asyncio.Event())
        return self._held[member]

    async def _wait(self, member: str) -> None:
        held = self._held.get(member)
        if held is not None:
            reached, released = held
            reached.set()
            await released.wait()

    def _on(self, page: str, member: str | None = None) -> None:
        """The page, to be used by ``member``: there, and **inside its boundary**."""
        if self._stopped:
            raise BrowserStopped("ELA is stopping")
        if page not in self._open:
            raise PageGone(page)
        if member is not None:
            self._within(page, self.moves.get(member), made=False)

    def _done(self, page: str, member: str) -> None:
        """``member`` has done its work: the boundary is asked again, and what was read on a
        page that ended elsewhere meanwhile is thrown away."""
        if page in self._boundaries:
            self._within(page, self.moves_during.get(member), made=True)

    def _within(self, page: str, moved: str | None, *, made: bool) -> None:
        if moved is not None:
            self._where = moved
        address = self._address()
        if not self._boundaries[page](address):
            raise LeftSite(address, made=made)

    def _address(self) -> str:
        """Where the page of the script is now, **as the boundary is asked about it**: where the
        browser tried to go, when the page is its own (M13.9b) — :func:`~ela.ports.tried`, the
        adapters' own function."""
        return tried(self._shown(), self.page.unreachable)

    def _shown(self) -> str:
        """The address of the page the script shows now, the browser's own page included."""
        if self._where is not None:
            return self._where
        landed = self.page.landed if self._clicked else None
        return landed or self.page.address or self.opened[-1]

    def _unanswered(self) -> str | None:
        """The address the site did not answer at, when the page is the browser's own."""
        shown = self._shown()
        placed = tried(shown, self.page.unreachable)
        return placed if placed != shown else None

    async def installed(self) -> bool:
        self._raise("installed")
        return self.installed_answer

    async def _launched(self) -> None:
        """The browser starts: the wait a test can hold a tool at, before the tool's point."""
        if self.launch_reached is not None and self.launch_released is not None:
            self.launch_reached.set()
            await self.launch_released.wait()

    async def open(
        self,
        address: str,
        allowed: Callable[[str], bool],
        stop: TaskStop,
        opening: str = "",
    ) -> Opened:
        self._raise("open")
        self.openings.append(opening)
        await self._launched()
        # Asked right before the listening, as the adapter does (M13.11, ADR 0080 §3).
        await stop.asked(NAVIGATION)
        stop.listen(NAVIGATION)
        self.opened.append(address)
        self.allowed.append(allowed)
        page = f"page-{len(self.opened)}"
        self._open[page] = False
        self._boundaries[page] = allowed
        # A page that was just opened has been clicked by nobody, and is where it was opened.
        self._clicked = False
        self._where = None
        # And it is asked where it is, as the adapters ask: what an opening returns is said of a
        # page inside its boundary. A page found outside is closed, like every refused opening.
        try:
            self._within(page, None, made=False)
        except LeftSite:
            del self._open[page]
            self.closed.append(page)  # an opening that raises leaves nothing open behind it
            raise
        return Opened(
            page=page,
            status=self.page.status,
            address=address if self.page.address is None else self.page.address,
            left=self.page.left,
        )

    async def killed_under(self, opening: str) -> tuple[str, ...]:
        return self.kills.pop(opening, ())

    async def count(self, page: str, selector: str) -> int:
        self._on(page, "count")
        await self._wait("count")
        self._raise("count")
        self._done(page, "count")
        if self._clicked and selector in self.page.counts_after_click:
            return self.page.counts_after_click[selector]
        return self.page.counts.get(selector, 1)

    def appear_later(self, selector: str) -> asyncio.Event:
        """Hold the element ``selector`` names: :meth:`appeared` waits for it until the test sets
        the event it answers — an element that appears after a gesture, or never, built instead of
        raced for (M13.10)."""
        self.appearing[selector] = asyncio.Event()
        return self.appearing[selector]

    async def appeared(self, page: str, selector: str) -> int:
        """How many elements ``selector`` finds once one is visible (M13.10). One the script counts
        ``0`` is never there: **the tool's time runs out while it is waited for**, and the fake
        says so at once with the ``TimeoutError`` that deadline raises, instead of making the test
        wait it. One :meth:`appear_later` holds is waited for until the test lets it appear."""
        self._on(page, "appeared")
        self.waited.append(selector)
        await self._wait("appeared")
        held = self.appearing.get(selector)
        if held is not None:
            await held.wait()
        self._raise("appeared")
        self._done(page, "appeared")
        if self._clicked and selector in self.page.counts_after_click:
            found = self.page.counts_after_click[selector]
        else:
            found = self.page.counts.get(selector, 1)
        if found == 0:
            raise TimeoutError
        return found

    async def field(self, page: str, selector: str) -> Field:
        self._on(page, "field")
        self._done(page, "field")
        return self.page.fields.get(selector, Field(type="text", autocomplete=""))

    async def fill(self, page: str, selector: str, value: str) -> None:
        self._on(page, "fill")
        self._raise("fill")
        self.fills.append((selector, value))
        self._done(page, "fill")

    async def click(self, page: str, selector: str) -> None:
        self._on(page, "click")
        if self.click_reached is not None and self.click_released is not None:
            self.click_reached.set()
            await self.click_released.wait()
        self._raise("click")
        self.clicks.append(selector)
        self._clicked = True
        self._done(page, "click")

    async def text(self, page: str, selector: str | None) -> str:
        self._on(page, "text")
        await self._wait("text")
        self._raise("text")
        self._done(page, "text")
        return self.page.texts.get(selector, "")

    async def title(self, page: str) -> str:
        self._on(page, "title")
        self._done(page, "title")
        return self.page.title

    async def left(self, page: str) -> str | None:
        self._on(page, "left")
        return self.page.left_after_click if self._clicked else self.page.left

    async def unanswered(self, page: str) -> str | None:
        self._on(page, "unanswered")
        return self._unanswered()

    async def give(self, page: str, selector: str, file: GivenFile) -> None:
        self._on(page, "give")
        self._raise("give")
        self.given.append((selector, file))
        self.holding_a_file.append(page)
        self._done(page, "give")

    async def download(self, page: str, selector: str, stop: TaskStop, into: str) -> Downloaded:
        self._on(page, "download")
        self._raise("download")
        stop.listen(DOWNLOAD_GESTURE)
        self.downloads.append((selector, into))
        await self._wait("download")  # the file arrives: a test can hold it here
        # The click was made: the boundary is asked again **before anything is kept** — a page
        # that ended elsewhere meanwhile leaves no file, as the real browser throws it away.
        self._done(page, "download")
        return self._downloaded(into)

    async def downloaded_from(
        self,
        address: str,
        allowed: Callable[[str], bool],
        stop: TaskStop,
        into: str,
        arrived: Callable[[], None],
    ) -> Downloaded:
        self._raise("downloaded_from")
        await self._launched()
        stop.listen(DOWNLOAD_GESTURE)
        self.opened.append(address)
        self.downloads.append(("", into))
        await self._wait("downloaded_from")  # the file arrives: a test can hold it here
        if self.page.left is not None or not allowed(address):
            # The site sent the browser outside the boundary: the gate refused, nothing began.
            raise DownloadNotStarted(
                "the address led outside the boundary", left=self.page.left or address
            )
        got = self._downloaded(into)
        # The file is whole, and nothing has closed yet: said as the real browser says it — and if
        # whoever is told raises, nobody has this download, and its file goes (M13.4g).
        try:
            arrived()
        except BaseException:
            (Path(into) / got.name).unlink()
            raise
        return got

    def _downloaded(self, into: str) -> Downloaded:
        """What the browser does with the door open on ``into``: the bytes of the page's download
        under a name of its own — or no download, and nothing written."""
        if self.page.download is None:
            raise DownloadNotStarted("the gesture started no download")
        name = f"download-{len(self.downloads)}"
        Path(into).mkdir(parents=True, exist_ok=True)
        (Path(into) / name).write_bytes(self.page.download)
        return Downloaded(name)

    async def refused_download(self, page: str) -> str | None:
        return self.page.download_refused if page in self._open else None

    async def another(self, page: str) -> AnotherPage | None:
        return self.page.another if page in self._open else None

    async def keep(self, page: str) -> None:
        if page in self._open:
            self._open[page] = True
            self.kept.append(page)

    async def glance(
        self,
        page: str,
        *,
        selector: str | None,
        expect: str | None,
        seconds: float,
        looked: Callable[[], None],
    ) -> Glanced:
        self.glances.append((page, selector, expect, seconds))
        if not self._open.get(page, False):
            self._raise("glance")
            raise PageGone(page)
        # The look is over, however it ended: said first, and then the page is released — also a
        # page that is elsewhere, before the wait or once it has ended, of which it then says
        # nothing —, whatever whoever is told does of it, unless a task holds the page (M13.4g).
        try:
            return self._glanced(page, selector, expect)
        finally:
            try:
                looked()
            finally:
                if page not in self._kept_by_a_task:
                    del self._open[page]

    def _glanced(self, page: str, selector: str | None, expect: str | None) -> Glanced:
        self._raise("glance")
        self._within(page, self.moves.get("glance"), made=False)
        self._within(page, self.moves_during.get("glance"), made=True)
        texts = self.page.texts if self.page.changes_to is None else self.page.changes_to
        found: int | None = None
        if selector is not None:
            counts = self.page.counts_after_click if self._clicked else {}
            found = counts.get(selector, self.page.counts.get(selector, 1))
        return Glanced(
            text=texts.get(selector) if selector in texts else None,
            shown=None if expect is None else self.page.shown,
            left=self.page.left_after_click if self._clicked else self.page.left,
            another=self.page.another,
            found=found,
            status=self.page.landed_status if self._clicked else self.page.status,
            unanswered=self._unanswered(),
        )

    async def hold(self, page: str) -> None:
        if page in self._open:
            self._open[page] = True
            self._kept_by_a_task.add(page)
            self.holding.append(page)

    async def resume(self, page: str, allowed: Callable[[str], bool]) -> Opened:
        self._raise("resume")
        if self._stopped:
            raise BrowserStopped("ELA is stopping")
        if page not in self._open:
            raise PageGone(page)
        self._kept_by_a_task.discard(page)
        self._open[page] = False
        self._boundaries[page] = allowed
        self.allowed.append(allowed)
        self.resumed.append(page)
        self._within(page, self.moves.get("resume"), made=False)
        return Opened(
            page=page,
            status=self.page.status,
            address=self._address(),
            left=None,
            waited=self.page.waited,
        )

    async def where(self, page: str) -> str | None:
        return self._address() if page in self._open else None

    async def close(self, page: str) -> None:
        self.closed.append(page)
        self._open.pop(page, None)
        self._kept_by_a_task.discard(page)

    async def settle(self, grace: Callable[[], Awaitable[None]]) -> tuple[str, ...]:
        """What ELA's close asks of the browser it was built with (the composition's contract,
        M13.4e). Nothing was started, so nothing is waited for: the grace is kept, not awaited."""
        self.settled.append(grace)
        return self.killed

    def stop(self) -> None:
        """What the stop signal does to a real one: every page closed, what runs is stopped, and
        from then on every use of a page says so (M13.4c) — not that the page is gone."""
        self._stopped = True
        self._open.clear()
        self._kept_by_a_task.clear()
        for member in (
            "open",
            "count",
            "appeared",
            "fill",
            "click",
            "text",
            "glance",
            "installed",
            "resume",
        ):
            self.raising[member] = BrowserStopped("ELA is stopping")


class FakeAccountBrowser(FakeBrowser):
    """The browser with the profile that lasts, for the tools and the routes (port
    ``AccountBrowser``, M13.9).

    Everything :class:`FakeBrowser` is, and what the profile adds as the test says it:
    ``holder`` is who holds the folder beside the pages of this fake itself — ``None``, or one of
    the port's three names —; ``linked_answer`` and ``saved_answer`` what the profile says of
    itself; ``windows`` every window that was opened, by its address; ``secrets`` what
    :meth:`fill_secret` wrote, in order — **opened**, as the adapter opens it to type it, which is
    the one thing a fake of this port may do with a secret (architecture rule 68).
    ``raising`` is honoured by ``occupied``, ``window``, ``shut``, ``linked``, ``saved``,
    ``profiles``, ``fill_secret``, ``can_show`` and ``holds`` too. ``shuts`` is the grace of
    every browser that was told to quit, and ``shut_answer`` how it ended.

    ``screen`` is whether a window can be had (decision 143): with ``False``, ``can_show`` says
    so and ``open_shown`` raises :class:`~ela.ports.NoWindow` and opens nothing. ``shown_opens``
    is every address that was opened **with a window**, beside ``opened``, which has them all.
    ``held`` is what :meth:`holds` was asked, in order — opened, like ``secrets`` —; ``changed``
    the fields a key landed in since they were written — they hold what was typed no more
    (decision 144) —, and ``shortened`` the fields whose page keeps less than it is given: they
    hold a beginning of it (decision 152).
    """

    def __init__(
        self,
        page: FakePage | None = None,
        *,
        installed: bool = True,
        holder: str | None = None,
        linked: bool = False,
        saved: int = 0,
        profiles: int = 1,
        screen: bool = True,
    ) -> None:
        super().__init__(page, installed=installed)
        self.holder = holder
        self.screen = screen
        self.shown_opens: list[str] = []
        self.held: list[tuple[str, str]] = []
        self.changed: set[str] = set()
        self.shortened: set[str] = set()
        self.linked_answer = linked
        self.saved_answer = saved
        self.profiles_answer = profiles
        self.shut_answer: str = SHUT_QUIT
        self.shuts: list[Callable[[], Awaitable[None]]] = []
        self.windows: list[str | None] = []
        self.secrets: list[tuple[str, str]] = []
        self.landings: list[str] = []

    def _held_by(self) -> str | None:
        if any(page not in self._kept_by_a_task for page in self._open):
            return PROFILE_STEP
        return PROFILE_TASK if self._open else self.holder

    async def occupied(self) -> str | None:
        self._raise("occupied")
        return self._held_by()

    async def open(
        self,
        address: str,
        allowed: Callable[[str], bool],
        stop: TaskStop,
        opening: str = "",
    ) -> Opened:
        self._raise("open")
        holder = self._held_by()
        if holder is not None:
            raise ProfileBusy(holder)
        return await super().open(address, allowed, stop, opening)

    async def downloaded_from(
        self,
        address: str,
        allowed: Callable[[str], bool],
        stop: TaskStop,
        into: str,
        arrived: Callable[[], None],
    ) -> Downloaded:
        """An opening on the profile like any other: refused while the folder is held."""
        self._raise("downloaded_from")
        holder = self._held_by()
        if holder is not None:
            raise ProfileBusy(holder)
        return await super().downloaded_from(address, allowed, stop, into, arrived)

    async def can_show(self) -> bool:
        self._raise("can_show")
        return self.screen

    async def open_shown(
        self, address: str, allowed: Callable[[str], bool], stop: TaskStop, opening: str = ""
    ) -> Opened:
        """What the adapter does: with no window to be had nothing is opened; with one, the
        page is opened as every other, and written down as one that has a window."""
        self._raise("open_shown")
        if not self.screen:
            raise NoWindow("no window can be had")
        opened = await self.open(address, allowed, stop, opening)
        self.shown_opens.append(address)
        return opened

    async def holds(self, page: str, selector: str, value: Secret) -> str:
        self._on(page, "holds")
        self._raise("holds")
        self.held.append((selector, value.reveal()))
        self._done(page, "holds")
        if selector in self.changed:
            return NOT_HELD
        return HELD_IN_PART if selector in self.shortened else HELD

    async def field(self, page: str, selector: str) -> Field:
        found = await super().field(page, selector)
        return found if found.method is not None else replace(found, method="post")

    async def glance(
        self,
        page: str,
        *,
        selector: str | None,
        expect: str | None,
        seconds: float,
        looked: Callable[[], None],
    ) -> Glanced:
        glanced = await super().glance(
            page, selector=selector, expect=expect, seconds=seconds, looked=looked
        )
        return replace(glanced, second_factor=self.page.second_factor)

    async def landed(self, page: str) -> Landed:
        self._on(page, "landed")
        self._raise("landed")
        self.landings.append(page)
        self._done(page, "landed")
        return Landed(
            address=self._address(), status=self.page.landed_status, unanswered=self._unanswered()
        )

    async def window(self, address: str | None) -> None:
        self._raise("window")
        holder = self._held_by()
        if holder is not None:
            raise ProfileBusy(holder)
        self.windows.append(address)
        self.holder = PROFILE_WINDOW

    async def shut(self, grace: Callable[[], Awaitable[None]]) -> str | None:
        """What the adapter does, as the test says it: a step is not ended, nothing is ``None``,
        and whatever else holds the folder is told — ``shut_answer`` says how it ended — and the
        folder is free. The grace is kept, never waited for."""
        self._raise("shut")
        holder = self._held_by()
        if holder in {PROFILE_STEP, PROFILE_TASK}:
            raise ProfileBusy(holder)
        if holder is None:
            return None
        self.shuts.append(grace)
        if self.shut_answer != SHUT_TOLD:
            self.holder = None
        return self.shut_answer

    async def linked(self) -> bool:
        self._raise("linked")
        return self.linked_answer

    async def saved(self) -> int:
        self._raise("saved")
        return self.saved_answer

    async def profiles(self) -> int:
        self._raise("profiles")
        return self.profiles_answer

    async def forms(self, page: str) -> tuple[PageForm, ...]:
        self._on(page, "forms")
        self._raise("forms")
        self._done(page, "forms")
        return self.page.forms

    async def fill_secret(self, page: str, selector: str, value: Secret) -> None:
        self._on(page, "fill_secret")
        self._raise("fill_secret")
        self.secrets.append((selector, value.reveal()))
        self._done(page, "fill_secret")


class FakeTaskPages:
    """The room of the pages a task keeps between two of its steps (port ``TaskPages``, M13.10),
    for the tools and the routes.

    ``continued`` are the steps whose page is kept for the step right after them — the fact the
    real room reads from the plan, here said by the test. What is kept is held on its browser and
    handed back as the real room does: one page per task, to the same browser, and a page of the
    other browser closed. ``offered`` is every page a step offered, ``released`` every task that
    opened another page; ``until`` is what :meth:`waiting` says of every page.
    """

    def __init__(
        self,
        continued: Iterable[StepId] = (),
        *,
        until: datetime | None = None,
        expected: str | None = None,
        on: Mapping[DeviceId, str] | None = None,
        on_nodes: Iterable[WaitingPage] = (),
    ) -> None:
        self.continued = set(continued)
        self.until = until
        self.place = expected
        """What :meth:`expected` says of every task — a node's room, said by the test."""
        self.on: dict[DeviceId, str] = dict(on or {})
        """What :meth:`place_on` says of every task, machine by machine — the Core's room holding
        pages on nodes (M13.11, S4), said by the test."""
        self.on_nodes = tuple(on_nodes)
        """The pages held on nodes, as :meth:`waiting` says them after the Core's own."""
        self.kept: dict[TaskId, tuple[str, Browser, bool]] = {}
        self.offered: list[tuple[TaskId, StepId, str]] = []
        self.released: list[TaskId] = []

    async def leave(
        self, task: TaskId, step: StepId, page: str, browser: Browser, *, profile: bool
    ) -> bool:
        self.offered.append((task, step, page))
        if step not in self.continued:
            return False
        await self.release(task)
        await browser.hold(page)
        self.kept[task] = (page, browser, profile)
        return True

    async def take(self, task: TaskId, browser: Browser) -> str | None:
        kept = self.kept.pop(task, None)
        if kept is None:
            return None
        page, holder, _ = kept
        if holder is not browser:
            await holder.close(page)
            return None
        return page

    async def where(self, task: TaskId, browser: Browser) -> str | None:
        kept = self.kept.get(task)
        if kept is None or kept[1] is not browser:
            return None
        return await browser.where(kept[0])

    async def release(self, task: TaskId) -> None:
        self.released.append(task)
        kept = self.kept.pop(task, None)
        if kept is not None:
            await kept[1].close(kept[0])

    async def waiting(self) -> tuple[WaitingPage, ...]:
        return (
            *(
                WaitingPage(task=task, profile=profile, until=self.until)
                for task, (_, _, profile) in self.kept.items()
            ),
            *self.on_nodes,
        )

    async def expected(self, task: TaskId) -> str | None:
        del task
        return self.place

    async def place_on(self, task: TaskId, machine: DeviceId) -> str | None:
        del task
        return self.on.get(machine)


def _both(worst: WorstCase) -> WorstCases:
    """One worst case as both of a call's: a test that does not look at which the gate chooses."""
    return WorstCases(counted=worst, window=worst)


class FakeTool:
    """A tool that returns a fixed result once the decision allows it (port :class:`ToolPort`).

    The check comes first and is the contract of every tool: a decision that is not ``ALLOWED``,
    is for another capability or has expired raises :class:`~ela.ports.NotAllowedError` and leaves
    ``calls`` untouched. A decision expiring at this very instant is already expired.
    """

    def __init__(
        self,
        capability_id: CapabilityId,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str = "fake-tool",
        output: JsonMapping | None = None,
        status: ExecutionStatus = ExecutionStatus.SUCCEEDED,
        idempotent: bool = True,
        relocatable: bool | None = None,
        prospect: Prospect | None = None,
        usage: ProviderUsage | None = None,
        audit_numbers: frozenset[str] = frozenset(),
        stop_point: StopPoint | None = None,
        error: ErrorMetadata | None = None,
    ) -> None:
        self._capability_id = capability_id
        self._clock = clock
        self._ids = ids
        self._name = name
        self.stop_point = StopPoint(here=None, on_a_node=None) if stop_point is None else stop_point
        """Where it listens for the stop of its task (M6.3c): nowhere — its point is the call —,
        unless a test gives it a point, and then it listens there before it «acts»."""
        self.under_the_root = False
        """Declared like every tool's (M13.17, ADR 0074): a fake looks at no disk."""
        self.idempotent = idempotent
        """Whether twice is once (ADR 0015 §8, ADR 0021 §1): ``False`` is how a test builds a
        tool the executor must run under the STARTED protocol."""
        self._relocatable = relocatable
        self.audit_numbers = audit_numbers
        """What of its result enters ``TOOL_EXECUTED`` (M13.2): nothing, unless a test says so."""
        self.output: JsonMapping = {} if output is None else output
        """What the tool answers with, settable so a test can put a number or a string in it."""
        self._status = status
        self._error = error
        """What it reports with a status that did not succeed (M13.1c): the test's, or one of its
        own — a result that did not succeed says why, or the domain does not build it (§64)."""
        self._usage = usage
        self.calls: tuple[ToolCall, ...] = ()
        self.named: tuple[JsonMapping | None, ...] = ()
        """What every :meth:`execute` was handed as ``named``, in order (M13.10): what the
        executor gave back of the question, with the yes."""
        self.sites: tuple[tuple[str, ...] | None, ...] = ()
        """The boundary each call was handed (M13.11, ADR 0075 §5): ``None`` but for a read on a
        node, whose order carries the declared sites."""
        self.prospects = Prospect() if prospect is None else prospect
        self.assertions = Prospect()
        self.asserted_for: list[tuple[TaskId | None, DeviceId | None]] = []
        """The task and the machine each :meth:`asserted` was asked for (M13.11, S4)."""
        self.places: Prospect = Prospect()
        """What :meth:`prospect_place` answers (M13.14): nothing to refuse, by default — a test
        that wants a place refused sets it."""
        self.looked_at: tuple[str, ...] = ()
        """Every place :meth:`prospect_place` was asked about, in order."""
        self.looked_with: tuple[tuple[str, ...], ...] = ()
        """The values each of those asks carried (M13.15), in the same order."""
        self.covered: Prospect | None = None
        """What :meth:`prospect_covered` answers when a test sets it (M13.15)."""
        self.covered_asks: tuple[dict[str, object], ...] = ()
        """Every :meth:`prospect_covered` ask, in order."""
        self.bound: WorstCases | WorstCase | ErrorMetadata | None = None
        """The most a call costs, settable: two worst cases, or one that is both (M14.1d)."""

    @property
    def capability_id(self) -> CapabilityId:
        return self._capability_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def relocatable(self) -> bool:
        """Whether a node's expired claim is placed again (M13.3, ADR 0048): what the test says,
        or else what :attr:`idempotent` says **now** — the one predicate the claim read before
        M13.3, so a test that turns ``idempotent`` off after building the world keeps meaning
        what it meant. A test that wants the two apart sets this."""
        return self.idempotent if self._relocatable is None else self._relocatable

    @relocatable.setter
    def relocatable(self, value: bool) -> None:
        self._relocatable = value

    async def prospect(self, arguments: JsonMapping, task: TaskId | None = None) -> Prospect:
        """Whatever the test set: nothing to show and nothing to refuse, by default."""
        return self.prospects

    async def asserted(
        self,
        arguments: JsonMapping,
        task: TaskId | None = None,
        machine: DeviceId | None = None,
    ) -> Prospect:
        """What the call asserts without looking (M13.3): whatever the test set, empty by
        default — and never what :attr:`prospects` says, so a test sees which one was asked. The
        task and the machine it was asked for are kept in :attr:`asserted_for` (M13.11, S4)."""
        self.asserted_for.append((task, machine))
        return self.assertions

    async def prospect_covered(
        self, arguments: JsonMapping, task: TaskId | None = None
    ) -> Prospect:
        """What a covered call would meet (M13.15): whatever the test set in :attr:`covered`, or
        — by default, as for :class:`~ela.tools.base.Tool` — :meth:`prospect`'s answer. Each ask is
        remembered in :attr:`covered_asks`, so a test sees which of the two was asked."""
        self.covered_asks = (*self.covered_asks, dict(arguments))
        return self.prospects if self.covered is None else self.covered

    async def prospect_place(self, place: str, values: tuple[str, ...] = ()) -> Prospect:
        """Whether a call could start in ``place`` (M13.14) with each of ``values`` (M13.15):
        whatever the test set in :attr:`places`, and the place and its values are remembered in
        :attr:`looked_at` and :attr:`looked_with`."""
        self.looked_at = (*self.looked_at, place)
        self.looked_with = (*self.looked_with, values)
        return self.places

    async def worst_case(self, arguments: JsonMapping) -> WorstCases | ErrorMetadata | None:
        """What the test set in :attr:`bound`: ``None`` — a tool that spends nothing — by default
        (M14.1)."""
        return _both(self.bound) if isinstance(self.bound, WorstCase) else self.bound

    async def execute(
        self,
        decision: PermissionDecision,
        arguments: JsonMapping,
        stop: TaskStop,
        named: JsonMapping | None = None,
        sites: tuple[str, ...] | None = None,
    ) -> ExecutionResult:
        self.named = (*self.named, named)
        self.sites = (*self.sites, sites)
        if decision.capability_id != self._capability_id:
            raise NotAllowedError(
                self._capability_id, f"the decision is about {decision.capability_id}"
            )
        if decision.outcome is not PermissionOutcome.ALLOWED:
            raise NotAllowedError(self._capability_id, f"outcome is {decision.outcome.value}")
        if decision.expires_at is not None and decision.expires_at <= self._clock.now():
            raise NotAllowedError(self._capability_id, f"decision expired at {decision.expires_at}")
        if self.stop_point.here is not None:
            # Asked right before the listening, with nothing between (M13.11, ADR 0080): on the Core
            # the wait is already done; on a node it is the question.
            await stop.asked(self.stop_point.here)
            stop.listen(self.stop_point.here)
        self.calls = (*self.calls, ToolCall(decision, arguments))
        return ExecutionResult(
            id=ExecutionId(self._ids.new_uuid()),
            created_at=self._clock.now(),
            capability_id=self._capability_id,
            status=self._status,
            task_id=decision.task_id,
            step_id=decision.step_id,
            tool_name=self._name,
            output=self.output,
            error=self._failure(),
            usage=self._usage,
            duration_ms=0,
        )

    def _failure(self) -> ErrorMetadata | None:
        if self._status in (ExecutionStatus.SUCCEEDED, ExecutionStatus.STARTED):
            return None
        if self._error is not None:
            return self._error
        return ErrorMetadata(
            code=f"fake.{self._status.value.lower()}",
            message=f"{self._name} reported {self._status.value}",
            tool_name=self._name,
        )


class FakeToolRegistry:
    """Tools by capability id, fixed at construction (port :class:`~ela.ports.ToolRegistryPort`).

    The key is the tool's own ``capability_id``; a second tool for the same capability is an
    :class:`~ela.ports.AlreadyExistsError`, and nothing can be added later.
    """

    def __init__(self, tools: Iterable[ToolPort] = ()) -> None:
        table: dict[CapabilityId, ToolPort] = {}
        for tool in tools:
            if tool.capability_id in table:
                raise AlreadyExistsError("tool", tool.capability_id)
            table[tool.capability_id] = tool
        self._tools: Mapping[CapabilityId, ToolPort] = MappingProxyType(table)

    def get(self, capability_id: CapabilityId) -> ToolPort:
        try:
            return self._tools[capability_id]
        except KeyError:
            raise NotFoundError("tool", capability_id) from None

    def tools(self) -> tuple[ToolPort, ...]:
        return tuple(self._tools.values())


# --------------------------------------------------------------------------------------
# Verification
# --------------------------------------------------------------------------------------


class VerifierCall(NamedTuple):
    """One verification a :class:`FakeVerifier` was asked, verbatim."""

    conditions: tuple[str, ...]
    arguments: JsonMapping
    result: ExecutionResult


class FakeVerifier:
    """A verifier that answers from a table of failures (port :class:`~ela.ports.VerifierPort`).

    ``conditions`` is its vocabulary; ``failures`` maps a condition to the failure it reports
    (any other known condition holds). The preconditions of the contract come first, as for
    every verifier: another capability, a result that did not succeed, no condition or an
    unknown one are failures with the codes of :func:`~ela.ports.check_verifiable`. Every call
    is recorded in ``calls``, whatever it answered; nothing is ever written anywhere.
    """

    def __init__(
        self,
        capability_id: CapabilityId,
        *,
        name: str = "fake-verifier",
        conditions: Iterable[str] = (FAKE_CONDITION,),
        failures: Mapping[str, ErrorMetadata] | None = None,
        reads_the_machine: bool = False,
    ) -> None:
        self._capability_id = capability_id
        self._name = name
        self._conditions = frozenset(conditions)
        self.reads_the_machine = reads_the_machine
        """Declared like every verifier's (ADR 0038 §14); a fake reads nothing, unless told."""
        self.under_the_root = False
        """Declared like every verifier's (M13.17, ADR 0074): a fake looks at no disk."""
        self._failures: Mapping[str, ErrorMetadata] = MappingProxyType(
            {} if failures is None else dict(failures)
        )
        self.failure_codes: frozenset[str] = frozenset(
            {
                VERIFICATION_WRONG_CAPABILITY,
                VERIFICATION_NOT_SUCCEEDED,
                VERIFICATION_NO_CONDITIONS,
                VERIFICATION_UNKNOWN_CONDITION,
            }
        ) | {failure.code for failure in self._failures.values()}
        """Its vocabulary of failures (ADR 0014 §2): the contract's codes and its table's."""
        unknown = set(self._failures) - self._conditions
        if unknown:
            raise ValueError(f"failures for conditions outside the vocabulary: {sorted(unknown)}")
        self.calls: tuple[VerifierCall, ...] = ()

    @property
    def capability_id(self) -> CapabilityId:
        return self._capability_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def conditions(self) -> frozenset[str]:
        return self._conditions

    async def verify(
        self, conditions: Sequence[str], arguments: JsonMapping, result: ExecutionResult
    ) -> tuple[ErrorMetadata, ...]:
        self.calls = (*self.calls, VerifierCall(tuple(conditions), arguments, result))
        refused = check_verifiable(self._capability_id, self._conditions, conditions, result)
        if refused:
            return refused
        return tuple(
            self._failures[condition].model_copy(
                update={"details": {**self._failures[condition].details, "condition": condition}}
            )
            for condition in conditions
            if condition in self._failures
        )


class FakeVerifierRegistry:
    """Verifiers by capability id, fixed at construction (port
    :class:`~ela.ports.VerifierRegistryPort`), keyed like :class:`FakeToolRegistry`."""

    def __init__(self, verifiers: Iterable[VerifierPort] = ()) -> None:
        table: dict[CapabilityId, VerifierPort] = {}
        for verifier in verifiers:
            if verifier.capability_id in table:
                raise AlreadyExistsError("verifier", verifier.capability_id)
            table[verifier.capability_id] = verifier
        self._verifiers: Mapping[CapabilityId, VerifierPort] = MappingProxyType(table)

    def get(self, capability_id: CapabilityId) -> VerifierPort:
        try:
            return self._verifiers[capability_id]
        except KeyError:
            raise NotFoundError("verifier", capability_id) from None

    def verifiers(self) -> tuple[VerifierPort, ...]:
        return tuple(self._verifiers.values())


# --------------------------------------------------------------------------------------
# Model providers
# --------------------------------------------------------------------------------------


FAKE_CURRENCY: Final = "USD"
FAKE_WORST_CASE: Final = Decimal("0.01")
"""What a :class:`FakeModelProvider` reserves for a call unless a test says otherwise: one cent."""


class FakeModelProvider:
    """A provider that answers from a canned reply (port :class:`~ela.ports.ModelProvider`).

    ``reply`` is a string or a function of the request. ``usage`` counts words, deterministically.
    With ``error`` set, every result carries that error and an empty output, which is how a real
    provider reports a failure (a result, not an exception). ``status`` says whether the provider
    is configured at all (ADR 0020 §2); an ``UNAVAILABLE`` fake answers with
    :data:`~ela.ports.PROVIDER_UNAVAILABLE`, says it sent nothing, and records no request, as the
    real one does.

    ``cost`` is what every answered call reports it cost, ``None`` by default — a model with no
    price. ``finish_reason`` is what an answer that did not fail reports, ``end_turn`` by default:
    ``max_tokens`` is how a test says the answer was cut (M14.2). ``worst`` is what
    :meth:`worst_case` answers (M14.1): a bound of one cent by default, or the error a test wants;
    it is asked without the network, so it records nothing.
    """

    def __init__(
        self,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str = "fake",
        reply: str | Callable[[ProviderRequest], str] = "ok",
        error: ErrorMetadata | None = None,
        status: ProviderStatus = ProviderStatus.AVAILABLE,
        cost: Decimal | None = None,
        worst: WorstCases | WorstCase | ErrorMetadata | None = None,
        finish_reason: str = "end_turn",
    ) -> None:
        self._clock = clock
        self._ids = ids
        self._name = name
        self._reply = reply
        self._finish_reason = finish_reason
        self._error = error
        self._status = status
        self._cost = cost
        self._worst = worst
        self.requests: tuple[ProviderRequest, ...] = ()

    @property
    def name(self) -> str:
        return self._name

    @property
    def status(self) -> ProviderStatus:
        return self._status

    async def complete(self, request: ProviderRequest) -> ProviderResult:
        if self._status is ProviderStatus.UNAVAILABLE:
            return self._unusable(request)
        self.requests = (*self.requests, request)
        if self._error is not None:
            output = ""
        elif callable(self._reply):
            output = self._reply(request)
        else:
            output = self._reply
        prompt_words = len(request.input.split()) + len((request.instructions or "").split())
        return ProviderResult(
            id=ProviderResultId(self._ids.new_uuid()),
            created_at=self._clock.now(),
            request_id=request.id,
            provider=self._name,
            model=f"{self._name}-model",
            output=output,
            usage=ProviderUsage(
                input_tokens=prompt_words,
                output_tokens=len(output.split()),
                cost=self._cost,
                currency=None if self._cost is None else FAKE_CURRENCY,
            ),
            finish_reason="error" if self._error is not None else self._finish_reason,
            error=self._error,
        )

    async def worst_case(self, request: ProviderRequest) -> WorstCases | ErrorMetadata:
        """What the test set, or one cent on this fake's model: never the network."""
        if self._worst is None:
            return _both(
                WorstCase(
                    amount=FAKE_WORST_CASE,
                    currency=FAKE_CURRENCY,
                    model=f"{self._name}-model",
                    input_tokens=1_000,
                    output_tokens=100,
                )
            )
        return _both(self._worst) if isinstance(self._worst, WorstCase) else self._worst

    def _unusable(self, request: ProviderRequest) -> ProviderResult:
        """What every provider answers when it is not configured (ADR 0020 §2): no work done."""
        return ProviderResult(
            id=ProviderResultId(self._ids.new_uuid()),
            created_at=self._clock.now(),
            request_id=request.id,
            provider=self._name,
            model="",
            output="",
            usage=ProviderUsage(input_tokens=0, output_tokens=0, sent=False),
            error=ErrorMetadata(
                code=PROVIDER_UNAVAILABLE,
                message=f"provider {self._name} is not configured",
                retryable=False,
            ),
        )


class FakeProviderRegistry:
    """Providers by name (port :class:`~ela.ports.ProviderRegistryPort`)."""

    def __init__(self) -> None:
        self._providers: dict[str, ModelProvider] = {}

    def register(self, provider: ModelProvider) -> None:
        if provider.name in self._providers:
            raise AlreadyExistsError("provider", provider.name)
        self._providers[provider.name] = provider

    def get(self, name: str) -> ModelProvider:
        try:
            return self._providers[name]
        except KeyError:
            raise NotFoundError("provider", name) from None

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))


class FakeModelRouter:
    """A router that always chooses the same provider (port ``ModelRouterPort``).

    Honours ``model_hint`` over ``profile`` the way the real one does (ADR 0022 §3), so a test of
    the tool can prove the hint wins without building a policy. With ``error`` set every call
    raises it, which is how a test reaches the branches where nothing is sent: an unknown task
    type, a route with no usable provider.

    ``calls`` records ``(task_type, model_hint)`` per call, so a test can assert that the tool
    asked what the arguments said and not what it preferred.
    """

    def __init__(
        self,
        *,
        provider: str = "fake",
        profile: str = "balanced",
        skipped: tuple[str, ...] = (),
        error: RoutingError | None = None,
    ) -> None:
        self._provider = provider
        self._profile = profile
        self._skipped = skipped
        self._error = error
        self.calls: tuple[tuple[str | None, str | None], ...] = ()

    def route(self, task_type: str | None, model_hint: str | None) -> ModelRoute:
        self.calls = (*self.calls, (task_type, model_hint))
        if self._error is not None:
            raise self._error
        return ModelRoute(
            task_type=task_type,
            provider=self._provider,
            profile=model_hint if model_hint else self._profile,
            skipped=self._skipped,
        )


class FakeProbe:
    """A :class:`~ela.ports.PerceptionProbe` that answers whatever the test wrote down.

    ``answers`` is consumed one reading at a time and the last one repeats, so a test can say
    "first the microphone is idle, then it is in use" without driving a clock. ``calls`` records
    the families each read asked for — the question the cadence scheduler gets right or wrong.

    Honours the port's promise not to raise: a test that wants a broken probe uses
    :attr:`fails`, and even then the failure is the caller's to see, not this fake's to invent.
    """

    __slots__ = ("_answers", "calls", "fails")

    def __init__(
        self, answers: Sequence[RawObservation] | None = None, *, fails: bool = False
    ) -> None:
        self._answers = list(answers or [RawObservation()])
        self.calls: tuple[frozenset[ProbeFamily], ...] = ()
        self.fails = fails

    async def read(self, families: frozenset[ProbeFamily]) -> RawObservation:
        """The next answer; the last one repeats once the list runs out."""
        self.calls = (*self.calls, families)
        if self.fails:
            raise RuntimeError("the probe broke its contract")
        return self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]


class FakeSpeech:
    """A :class:`~ela.ports.SpeechPort` that says nothing and reports what the test wrote down.

    ``report`` is how the helper ended; ``there`` is whether this machine has a voice at all.

    ``said`` records every sentence it was asked for, and it is what proves the two properties
    the milestone rests on: **when the voice is switched off, this is never called**, and when it
    is called it is called with the text that was asked for and nothing else. A test asserts an
    empty ``said``, not the absence of a sound — no runner has ears, so not attempting to speak
    is the behaviour, and behaviour is only tested by watching for it.

    ``spoken_seconds`` defaults to a duration long enough for any text a test uses, because the
    verifier's floor is a real check and a fake that reported zero would fail it for the wrong
    reason. A test that wants that failure passes its own ``report``.

    Honours the port's promise not to raise: a helper that dies reports how, it does not throw.
    """

    __slots__ = ("_report", "said", "there")

    def __init__(self, *, report: RawSpeech | None = None, there: bool = True) -> None:
        self._report = report if report is not None else RawSpeech(exit_code=0, spoken_seconds=60.0)
        self.there = there
        self.said: tuple[str, ...] = ()

    async def available(self) -> bool:
        return self.there

    async def speak(self, text: str) -> RawSpeech:
        """Record what was asked, make no sound, and report."""
        self.said = (*self.said, text)
        return self._report


class FakePower:
    """What this machine runs on, as the test wrote it down (a ``PowerReading`` of the composition).

    ``source`` is the answer, and a test changes it between two calls to unplug the machine;
    ``asked`` counts the readings, which is what proves the property M12.3c rests on: the power
    source is read at every heartbeat and never kept from an earlier one. ``UNKNOWN`` unless told
    otherwise, which is what every node and ``local`` were before M12.3c.
    """

    __slots__ = ("asked", "source")

    def __init__(self, source: PowerSource = PowerSource.UNKNOWN) -> None:
        self.source = source
        self.asked = 0

    async def __call__(self) -> PowerSource:
        self.asked += 1
        return self.source


class FakeLocalBeat:
    """A heartbeat of ``local`` that is counted and lands nowhere (:class:`~ela.ports.LocalBeat`).

    Since M13.3 the runner asks for a beat before every placement, so ``local`` is alive whenever
    it is about to be chosen. A test about what the runner does when **no node is eligible** —
    which stays reachable for a node that is not this machine, or for a capability no node has —
    declares this beat to build the precondition with the one node of its world; ``beats`` counts
    what was asked, which is what proves the runner asks before every ``place`` and ``confirm``.
    """

    __slots__ = ("beats",)

    def __init__(self) -> None:
        self.beats = 0

    async def beat(self) -> None:
        self.beats += 1


class FakeListening:
    """A :class:`~ela.ports.ListeningPort` that hears whatever the test wrote down.

    ``report`` is the transcript it hands back; ``there`` is whether this machine can listen at
    all.

    ``asked`` records every duration it was called with, and that is what proves the property the
    milestone rests on: **when the permission is denied, this is never called.** A test asserts an
    empty ``asked``, not the absence of a recording — attempting from a denied state is how a
    permanent refusal gets recorded in the operating system (ADR 0029 §7), and worse here, since
    opening a refused microphone succeeds and hands back silence that a transcriber turns into
    words nobody said. Not attempting is the behaviour, and behaviour is only tested by watching
    for it.

    The default report carries a peak above zero: a fake that reported silence would send every
    test down the ``listen.no_signal`` path for the wrong reason. A test that wants that path
    passes its own ``report``.

    Honours the port's promise not to raise: a helper that dies reports how, it does not throw.
    """

    __slots__ = ("_report", "asked", "there")

    def __init__(self, *, report: RawTranscript | None = None, there: bool = True) -> None:
        self._report = (
            report
            if report is not None
            else RawTranscript(
                exit_code=0,
                recorded_seconds=3.0,
                peak=3330,
                language="it",
                segments=(
                    RawHeardSegment(
                        text=" Ela, sposta la call di domani.", start_ms=0, end_ms=1840
                    ),
                ),
            )
        )
        self.there = there
        self.asked: tuple[int, ...] = ()

    async def available(self) -> bool:
        return self.there

    async def listen(self, seconds: int) -> RawTranscript:
        """Record what was asked, open nothing, and report."""
        self.asked = (*self.asked, seconds)
        return self._report


class FakeScreenCapture:
    """A :class:`~ela.ports.ScreenCapturePort` that writes whatever the test wrote down.

    ``payload`` is the bytes the helper "captures" — a valid PNG header for a success, junk or
    ``None`` for the failures a real helper produces: exited zero and wrote nothing, exited zero
    and wrote something that is not an image. ``report`` is how it ended.

    ``calls`` records every ``(destination, display)`` it was asked for, and that is what proves
    the property the milestone rests on: **when the permission is missing, this is never called.**
    A test asserts an empty ``calls``, not the absence of a file — attempting the capture is what
    records a permanent denial in the operating system, so not attempting it is the behaviour, and
    behaviour is only tested by watching for it.

    Honours the port's promise not to raise: a helper that dies reports how, it does not throw.
    """

    __slots__ = ("_payload", "_report", "calls", "there")

    def __init__(
        self,
        *,
        payload: bytes | None = None,
        report: RawCapture | None = None,
        there: bool = True,
    ) -> None:
        self._payload = payload
        self._report = report if report is not None else RawCapture(exit_code=0)
        self.there = there
        self.calls: tuple[tuple[str, int], ...] = ()

    async def available(self) -> bool:
        return self.there

    async def capture(self, destination: str, display: int) -> RawCapture:
        """Record the call, write ``payload`` if there is one, and report."""
        self.calls = (*self.calls, (destination, display))
        if self._payload is not None:
            Path(destination).write_bytes(self._payload)
        return self._report


class FakeTextRecognition:
    """A :class:`~ela.ports.TextRecognitionPort` that reports whatever the test wrote down.

    ``calls`` records every ``(source, languages, region)``, and it is what proves the two
    properties this tool rests on: that **nothing is recognised when the image is not whole** — a
    truncated PNG makes the real framework answer successfully with zero lines, so refusing before
    the call is the behaviour, and a behaviour is only tested by watching for it — and that the
    region reaching the framework is the *flipped* one, since a rectangle that is upside down does
    not raise, it reads the wrong half of the screen.

    Honours the port's promise not to raise: a helper that dies reports how, it does not throw.
    """

    __slots__ = ("_report", "calls", "there")

    def __init__(self, *, report: RawRecognition | None = None, there: bool = True) -> None:
        self._report = report if report is not None else RawRecognition(exit_code=0)
        self.there = there
        self.calls: tuple[tuple[str, tuple[str, ...], tuple[float, ...] | None], ...] = ()

    async def available(self) -> bool:
        return self.there

    async def recognise(
        self, source: str, *, languages: tuple[str, ...], region: tuple[float, ...] | None
    ) -> RawRecognition:
        """Record the call and report."""
        self.calls = (*self.calls, (source, languages, region))
        return self._report


# --------------------------------------------------------------------------------------
# The guided session of the browser (M14.3, ADR 0060)
# --------------------------------------------------------------------------------------

FAKE_CALL_WORST: Final = Decimal("0.01")
"""The worst case of one call of a session to the fake model, whatever its ``max_tokens``."""

FAKE_SESSION_TOOLS: Final = frozenset({"mcp__ela__act", "mcp__ela__read"})
"""The two tools a session offers, by the names Claude Code gives them."""


def _cost_of(body: bytes) -> ProviderUsage:
    return ProviderUsage(
        input_tokens=len(body) // 4,
        output_tokens=10,
        cost=Decimal("0.0001"),
        currency=FAKE_CURRENCY,
        request_bytes=len(body),
    )


class FakeModelGateway:
    """Implements :class:`~ela.ports.ModelGateway` with nothing leaving the machine: every call it
    is handed answers a scripted stream, and is counted in :attr:`forwarded` — the fake provider
    that «counts zero» when a session is refused before the network."""

    def __init__(
        self,
        *,
        prices: Mapping[str, Decimal] | None = None,
        status: int = 200,
        chunks: Sequence[bytes] = (b"event: message_stop\ndata: {}\n\n",),
        usage: Callable[[bytes], ProviderUsage | None] = _cost_of,
    ) -> None:
        self.forwarded: list[tuple[Admission, bytes, str | None]] = []
        self._prices = {"fake-model": FAKE_CALL_WORST} if prices is None else dict(prices)
        self._status = status
        self._chunks = tuple(chunks)
        self._usage = usage

    async def read(self, body: bytes) -> CallRequest:
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return CallRequest(None, None, None, cached=False, request_bytes=len(body))
        tools = data.get("tools")
        model, max_tokens = data.get("model"), data.get("max_tokens")
        return CallRequest(
            model=model if isinstance(model, str) else None,
            max_tokens=max_tokens if type(max_tokens) is int else None,
            tools=(
                tuple(str(one.get("name")) for one in tools if isinstance(one, dict))
                if isinstance(tools, list)
                else None
            ),
            cached="cache_control" in body.decode(errors="replace"),
            request_bytes=len(body),
        )

    async def worst(
        self, model: str, max_tokens: int, *, body: bytes, beta: str | None, spoken: int
    ) -> WorstCases:
        """The test's price, whatever the body: a fake counts nothing."""
        return _both(
            WorstCase(
                amount=self._prices[model],
                currency=FAKE_CURRENCY,
                model=model,
                input_tokens=1_000,
                output_tokens=max_tokens,
            )
        )

    async def forward(self, admission: Admission, body: bytes, beta: str | None) -> Forwarded:
        self.forwarded.append((admission, body, beta))
        chunks = self._chunks
        usage = self._usage(body)

        async def answer() -> AsyncIterator[bytes]:
            for chunk in chunks:
                yield chunk

        return Forwarded(
            status=self._status,
            content_type="text/event-stream",
            chunks=answer(),
            usage=lambda: usage,
        )


SessionScript = Callable[[SessionPlan, SessionHost], Awaitable[SessionEnd]]
"""What a fake session does instead of a model: given the plan and the host, it calls back —
``started``, ``gesture``, ``asked`` — and says how it ended."""


def finished(text: str = "done", subtype: str = "success") -> SessionEnd:
    """How a fake session ends: its last text, and the subtype of its end."""
    return SessionEnd(
        text=text, subtype=subtype, reported_cost="0", version="fake", denials=0, closed=True
    )


def session_tool_names(offered: Sequence[SessionTool]) -> frozenset[str]:
    """The names a session gives the tools ``offered``: ``mcp__ela__<tool>``, as Claude Code does
    for ELA's server (the adapter's own rule, written again for the fakes)."""
    return frozenset(f"mcp__ela__{one.name}" for one in offered)


async def _starts_and_ends(plan: SessionPlan, host: SessionHost) -> SessionEnd:
    """The default script: the tools of the plan at the start, and the turn ended."""
    refused = await host.started(tuple(sorted(session_tool_names(plan.tools))))
    if refused is not None:
        return finished("", "error_during_execution")
    return finished()


class FakeAgentSession:
    """Implements :class:`~ela.ports.AgentSession` with a script instead of Claude Code.

    It records every launch and every interrupt; an interrupt cancels the script and ends the
    session ``error_during_execution``, as Claude Code ends a turn it was interrupted in."""

    def __init__(
        self,
        script: SessionScript = _starts_and_ends,
        *,
        unready: ErrorMetadata | None = None,
        refused: ErrorMetadata | None = None,
        left_running: bool = False,
        held: asyncio.Event | None = None,
    ) -> None:
        self.launched: list[tuple[Reservation, SessionPlan]] = []
        self.held = held
        """When set, an interrupt waits for it before it reaches the script: the session stays
        open in the room for as long as the test holds it."""
        self.interrupted: list[StepId] = []
        self.swept = 0
        """How many times the start-up swept the folders of the sessions."""
        self._script = script
        self._unready = unready
        self._refused = refused
        self._left_running = left_running
        self._alive: set[StepId] = set()

    async def tools(self, offered: Sequence[SessionTool]) -> frozenset[str]:
        """The names a session gives the tools of its plan, as the adapter names them."""
        return session_tool_names(offered)

    async def ready(self) -> ErrorMetadata | None:
        return self._unready

    async def running(self, session: StepId) -> bool:
        return session in self._alive

    async def sweep(self) -> int:
        self.swept += 1
        return 0

    async def launch(
        self, reservation: Reservation, plan: SessionPlan, host: SessionHost
    ) -> SessionHandle | ErrorMetadata:
        if self._refused is not None:
            return self._refused
        self.launched.append((reservation, plan))
        self._alive.add(plan.session)
        interrupted = asyncio.Event()

        async def run() -> SessionEnd:
            work = asyncio.ensure_future(self._script(plan, host))
            stop = asyncio.ensure_future(interrupted.wait())
            try:
                await asyncio.wait((work, stop), return_when=asyncio.FIRST_COMPLETED)
                if work.done():
                    end = work.result()
                    return replace(end, closed=end.closed and not self._left_running)
                work.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await work
                return replace(
                    finished("", "error_during_execution"), closed=not self._left_running
                )
            finally:
                stop.cancel()
                if not self._left_running:
                    self._alive.discard(plan.session)

        async def interrupt() -> None:
            self.interrupted.append(plan.session)
            if self.held is not None:
                await self.held.wait()
            interrupted.set()

        return SessionHandle(ended=asyncio.ensure_future(run()), interrupt=interrupt)


@dataclass(frozen=True)
class FakeLeg:
    """How a leg of :class:`FakeProjectSession` ends, and what it asks before."""

    end: LegEnd
    asks: tuple[AskedQuestion, ...] = ()


class FakeProjectSession:
    """Implements :class:`~ela.ports.ProjectSession` with the ends the test wrote, one a leg.

    A leg waits for ``held``, when there is one, a copy for ``making``, and a leg that asked for
    ``asked`` — unless the project is stopped: then it ends as the real one does, with
    :data:`~ela.ports.SESSION_STOPPED`. A question that ``keep`` does not take is in ``unkept``.

    What git would say is in plain fields the test changes: ``folder``, ``seen``, ``commits`` — the
    work of each taking out, one after another, and the last again —, ``tests``, ``changes`` and
    ``pictures``, which :meth:`picture` finds by what they are."""

    def __init__(
        self,
        ends: Sequence[FakeLeg] = (),
        *,
        unopened: ErrorMetadata | None = None,
        held: asyncio.Event | None = None,
        making: asyncio.Event | None = None,
        asked: asyncio.Event | None = None,
    ) -> None:
        self.legs: list[ProjectLeg] = []
        self.opened: list[tuple[ProjectId, str | None]] = []
        self.taken: list[ProjectId] = []
        self.checked: list[tuple[ProjectId, str]] = []
        self.stopped: list[ProjectId] = []
        self.unkept: list[AskedQuestion] = []
        self.written: list[Mapping[str, bytes]] = []
        self.tried: list[tuple[str, ...]] = []
        self.away: list[ProjectId] = []
        self.forgotten: list[ProjectId] = []
        self.swept = 0
        self.held = held
        self.making = making
        self.asked = asked
        self.folder: FoundFolder | ErrorMetadata = FoundFolder("a" * 40, (), "seen")
        self.offered: tuple[PlanModel, ...] | ErrorMetadata = (
            PlanModel("claude-opus-5-6", "Opus", "the first", True),
        )
        self.commits: list[TakenWork | ErrorMetadata] = [TakenWork("0" * 40)]
        self.seen: WorkSeen | ErrorMetadata | None = None
        self.tests: tuple[TestsRan, ...] | ErrorMetadata | None = None
        self.changes: tuple[FileDiff, ...] | ErrorMetadata = ()
        self.diffed: list[tuple[str | None, bool]] = []
        self.pictures: Pictured | ErrorMetadata | None = None
        self.pictured: list[tuple[str, tuple[str, ...], str | None]] = []
        self.files: dict[str, bytes] = {}
        self.answers: list[ShortAnswer | ErrorMetadata] = []
        self.questioned: list[tuple[str, str, str]] = []
        self.answering: asyncio.Event | None = None
        self.waited: list[float] = []
        self.waiting: asyncio.Event | None = None
        self.meanwhile: Callable[[], object] | None = None
        self.comes_from: str | ErrorMetadata | None = None
        self.starting: tuple[Workflow, ...] | ErrorMetadata = ()
        self.read_for: list[tuple[str | None, str, str]] = []
        self.sends: ToSend | ErrorMetadata = ToSend(1)
        self.counted: list[tuple[str, tuple[str, ...], str | None]] = []
        self.unpacked: ErrorMetadata | None = None
        self.left: tuple[ProjectId, ...] = ()
        self.alive: set[ProjectId] = set()
        self.login: datetime | None = None
        self.ends = list(ends)
        self._unopened = unopened
        self._stops: dict[ProjectId, asyncio.Event] = {}

    async def look(self, project: ProjectId, source: str) -> FoundFolder | ErrorMetadata:
        return self.folder

    async def models(self, project: ProjectId) -> tuple[PlanModel, ...] | ErrorMetadata:
        return self.offered

    async def open(
        self, project: ProjectId, source: str | None, seen: str | None = None
    ) -> TakenWork | ErrorMetadata:
        self.opened.append((project, source))
        if await self._stopped(project, self.making):
            return ErrorMetadata(code=SESSION_STOPPED, message="stopped")
        if seen is not None and isinstance(self.folder, FoundFolder) and seen != self.folder.seen:
            return ErrorMetadata(code=FOLDER_CHANGED, message="it changed")
        return self._unopened or TakenWork("a" * 40)

    async def write(
        self, project: ProjectId, files: Mapping[str, bytes], message: str
    ) -> TakenWork | ErrorMetadata:
        self.written.append(dict(files))
        return self._commit()

    async def work(
        self, leg: ProjectLeg, keep: KeepsQuestion, named: Callable[[str], Awaitable[None]]
    ) -> LegEnd:
        self.legs.append(leg)
        session = leg.resume or "session-1"
        error = ErrorMetadata(code=SESSION_STOPPED, message="stopped")
        if await self._stopped(leg.project, self.held):
            return LegEnd(session, "", error, closed=True)
        if not self.ends:
            return LegEnd(session, "done", None, closed=True)
        one = self.ends.pop(0)
        if one.end.session_id is not None:
            await named(one.end.session_id)
        for question in one.asks:
            try:
                await keep(one.end.session_id or session, question)
            except Exception:
                self.unkept.append(question)
        if one.asks and await self._stopped(leg.project, self.asked):
            return replace(one.end, error=error)
        if self.unkept:
            lost = ErrorMetadata(code=QUESTION_NOT_KEPT, message="it could not be written")
            return replace(one.end, error=lost)
        return one.end

    async def ask(self, model: str, instructions: str, prompt: str) -> ShortAnswer | ErrorMetadata:
        """What the test wrote, one answer a question; with none left, an error: nobody judged."""
        self.questioned.append((model, instructions, prompt))
        if await self._stopped(OF_THE_BELL, self.answering):
            return ErrorMetadata(code=SESSION_STOPPED, message="stopped")
        nobody = ErrorMetadata(code=PROVIDER_BUSY, message="nobody answers")
        return self.answers.pop(0) if self.answers else nobody

    async def _stopped(self, project: ProjectId, held: asyncio.Event | None) -> bool:
        """Wait for ``held``, if there is one; whether the project was stopped before it."""
        if held is None:
            return False
        stop = self._stops[project] = asyncio.Event()
        waits = [asyncio.ensure_future(one.wait()) for one in (held, stop)]
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for one in waits:
                one.cancel()
            del self._stops[project]
        return stop.is_set()

    async def take_out(self, project: ProjectId) -> TakenWork | ErrorMetadata:
        self.taken.append(project)
        return self._commit()

    def _commit(self) -> TakenWork | ErrorMetadata:
        return self.commits.pop(0) if len(self.commits) > 1 else self.commits[0]

    async def put_away(self, project: ProjectId) -> ErrorMetadata | None:
        self.away.append(project)
        return None

    async def inspect(self, project: ProjectId, commit: str) -> WorkSeen | ErrorMetadata:
        """What the test wrote, or the two files as they were last written and nothing else."""
        plan = self.written[-1] if self.written else {}
        return self.seen or WorkSeen(plan, (), (), ())

    async def try_out(
        self, project: ProjectId, commit: str, commands: Sequence[str]
    ) -> tuple[TestsRan, ...] | ErrorMetadata:
        """What the test wrote, or a yes to every command."""
        self.tried.append(tuple(commands))
        if self.tests is not None:
            return self.tests
        return tuple(TestsRan(command=one, passed=True, how="exit 0") for one in commands)

    async def take_pictures(
        self, project: ProjectId, commit: str, looks: Sequence[str], serves: str | None
    ) -> Pictured | ErrorMetadata:
        """What the test wrote, or a picture of every place at both widths, whose bytes say it."""
        self.pictured.append((commit, tuple(looks), serves))
        if self.pictures is not None:
            return self.pictures
        taken = []
        for at in looks:
            for size in PictureSize:
                content = f"{commit} {at} {size}".encode()
                digest = hashlib.sha256(content).hexdigest()
                self.files[digest] = content
                taken.append(Picture(at=at, size=size, digest=digest))
        return Pictured(tuple(taken), serves=serves)

    async def picture(self, project: ProjectId, digest: str) -> bytes | None:
        return self.files.get(digest)

    async def diff(
        self, project: ProjectId, commit: str | None = None, *, whole: bool = False
    ) -> tuple[FileDiff, ...] | ErrorMetadata:
        self.diffed.append((commit, whole))
        return self.changes

    async def mark_checked(self, project: ProjectId, commit: str) -> ErrorMetadata | None:
        self.checked.append((project, commit))
        return None

    async def wait(self, project: ProjectId, seconds: float) -> ErrorMetadata | None:
        """No time goes by here: ``meanwhile`` is what the test makes happen."""
        self.waited.append(seconds)
        if self.meanwhile is not None:
            self.meanwhile()
        if await self._stopped(project, self.waiting):
            return ErrorMetadata(code=SESSION_STOPPED, message="stopped")
        return None

    async def origin(self, project: ProjectId, source: str) -> str | ErrorMetadata | None:
        return self.comes_from

    async def workflows(
        self,
        project: ProjectId,
        commit: str | None,
        branch: str,
        base: str,
        there: Sequence[Workflow],
    ) -> tuple[Workflow, ...] | ErrorMetadata:
        self.read_for.append((commit, branch, base))
        if isinstance(self.starting, ErrorMetadata):
            return self.starting
        return (*self.starting, *there)

    async def to_send(
        self, project: ProjectId, commit: str, there: Sequence[str], at: str | None
    ) -> ToSend | ErrorMetadata:
        """What the test wrote, or one commit of a session's."""
        self.counted.append((commit, tuple(there), at))
        return self.sends

    async def packed(
        self, project: ProjectId, commit: str, there: Sequence[str]
    ) -> bytes | ErrorMetadata:
        """Bytes that say of what they are."""
        return f"PACK {commit}".encode() if self.unpacked is None else self.unpacked

    async def stop(self, project: ProjectId) -> bool:
        self.stopped.append(project)
        if project in self._stops:
            self._stops[project].set()
        while project in self._stops:  # until the leg is over, as the real one
            await asyncio.sleep(0)
        return True

    async def running(self, project: ProjectId) -> bool:
        return project in self.alive

    async def login_at(self) -> datetime | None:
        return self.login

    async def sweep(self) -> tuple[ProjectId, ...]:
        self.swept += 1
        return self.left

    async def forget(self, project: ProjectId) -> int:
        self.forgotten.append(project)
        return 1


class FakeCodeHost:
    """Implements :class:`~ela.ports.CodeHost`: one repository in memory, which moves as GitHub's
    does. ``wrong`` is what the calls named in it answer; ``did`` is what changed something there,
    in its order, and ``asked`` every call by its name."""

    def __init__(
        self,
        name: str = "me/page",
        *,
        private: bool = True,
        default: str = "main",
        base: str | None = None,
    ) -> None:
        self.name = name
        self.private = private
        self.default = default
        self.key_until: datetime | None = None
        self.names: dict[str, str] = {} if base is None else {f"refs/heads/{default}": base}
        self.known: set[str] = set(self.names.values())
        self.under: set[str] = set(self.names.values())
        """What is in the history of the main branch: ``known`` is of its copies too."""
        self.starting: tuple[Workflow, ...] = ()
        self.pulls: list[RemotePull] = []
        self.words: dict[int, tuple[str, str]] = {}
        self.running: list[tuple[RemoteRun, ...]] = [()]
        """What the runs are, one look after another, and the last again."""
        self.jobs: dict[int, tuple[str, ...]] = {}
        self.wrong: dict[str, ErrorMetadata] = {}
        self.asked: list[str] = []
        self.did: list[tuple[str, ...]] = []

    async def _answers(self, call: str, name: str) -> ErrorMetadata | None:
        await asyncio.sleep(0)
        self.asked.append(call)
        if name.casefold() != self.name.casefold():
            return ErrorMetadata(code=GITHUB_REFUSED, message="no such repository")
        return self.wrong.get(call)

    async def repository(self, name: str) -> RemoteRepository | ErrorMetadata:
        wrong = await self._answers("repository", name)
        found = RemoteRepository(self.name, self.private, self.default, self.key_until)
        return wrong or found

    async def has(self, name: str, commit: str) -> bool | ErrorMetadata:
        wrong = await self._answers("has", name)
        return commit in self.known if wrong is None else wrong

    async def holds(self, name: str, branch: str, commit: str) -> bool | ErrorMetadata:
        wrong = await self._answers("holds", name)
        if wrong is not None:
            return wrong
        under = self.under if branch == self.default else ()
        return commit in under or self.names.get(f"refs/heads/{branch}") == commit

    async def heads(self, name: str) -> Mapping[str, str] | ErrorMetadata:
        wrong = await self._answers("heads", name)
        return dict(self.names) if wrong is None else wrong

    async def push(
        self, name: str, branch: str, old: str | None, new: str, pack: bytes
    ) -> ErrorMetadata | None:
        wrong = await self._answers("push", name)
        if wrong is not None:
            return wrong
        if self.names.get(f"refs/heads/{branch}") != old:
            return ErrorMetadata(code=BRANCH_MOVED, message="it moved")
        self.did.append(("push", name, branch, str(old), new, pack.decode()))
        self.names[f"refs/heads/{branch}"] = new
        self.known.add(new)
        return None

    async def pull(self, name: str, branch: str, base: str) -> RemotePull | ErrorMetadata | None:
        wrong = await self._answers("pull", name)
        if wrong is not None:
            return wrong
        return next((one for one in reversed(self.pulls)), None)

    async def open_pull(
        self, name: str, branch: str, base: str, title: str, body: str
    ) -> RemotePull | ErrorMetadata:
        wrong = await self._answers("open_pull", name)
        if wrong is not None:
            return wrong
        number = len(self.pulls) + 1
        opened = RemotePull(number, True, title, self.names[f"refs/heads/{branch}"])
        self.pulls.append(opened)
        self.words[number] = (title, body)
        self.did.append(("open_pull", name, branch, base, title))
        return opened

    async def set_words(
        self, name: str, number: int, title: str, body: str
    ) -> ErrorMetadata | None:
        wrong = await self._answers("set_words", name)
        if wrong is None:
            self.words[number] = (title, body)
            self.did.append(("set_words", name, str(number), title))
        return wrong

    def closes(self) -> None:
        """Somebody closes, or merges, the last pull request."""
        self.pulls[-1] = replace(self.pulls[-1], open=False)

    async def workflows(
        self, name: str, branch: str, base: str
    ) -> tuple[Workflow, ...] | ErrorMetadata:
        wrong = await self._answers("workflows", name)
        return self.starting if wrong is None else wrong

    async def runs(
        self, name: str, branch: str, commit: str
    ) -> tuple[RemoteRun, ...] | ErrorMetadata:
        wrong = await self._answers("runs", name)
        if wrong is not None:
            return wrong
        return self.running.pop(0) if len(self.running) > 1 else self.running[0]

    async def failed(self, name: str, run: int) -> tuple[str, ...] | ErrorMetadata:
        wrong = await self._answers("failed", name)
        return self.jobs.get(run, ()) if wrong is None else wrong


class FakeProjectWork:
    """Implements :class:`~ela.ports.ProjectWork` with the end the test wrote for every leg, and
    what it wrote for what would go to GitHub."""

    def __init__(self, ends: LegEnded | ErrorMetadata | None = None) -> None:
        self.ends = ends or LegEnded(number=1, session_id="session-1", done=True)
        self.would: Sending | ErrorMetadata = ErrorMetadata(
            code=PROJECT_NOT_NOW, message="nothing to send"
        )
        self.may: ErrorMetadata | None = None
        self.yeses: list[Agreed | None] = []
        self.looked: list[tuple[ProjectId, CapabilityId | None, Agreed]] = []
        self.births: list[tuple[TaskId, StepId, str, str | None]] = []
        self.legs: list[tuple[ProjectId, CapabilityId]] = []
        self.facts: set[tuple[ProjectId, int | None]] = set()
        self.alive: set[ProjectId] = set()

    async def born(self, task: TaskId, step: StepId, phrase: str, source: str | None) -> ProjectId:
        self.births.append((task, step, phrase, source))
        project = ProjectId(step)
        self.facts.add((project, None))
        return project

    async def sending(
        self, project_id: ProjectId, capability: CapabilityId, yes: Agreed
    ) -> Sending | ErrorMetadata:
        self.looked.append((project_id, capability, yes))
        return self.would

    async def may_go(self, project_id: ProjectId, yes: Agreed) -> ErrorMetadata | None:
        self.looked.append((project_id, None, yes))
        return self.may

    async def leg(
        self,
        project_id: ProjectId,
        capability: CapabilityId,
        stop: TaskStop,
        yes: Agreed | None = None,
    ) -> LegEnded | ErrorMetadata:
        self.legs.append((project_id, capability))
        self.yeses.append(yes)
        if isinstance(self.ends, LegEnded):
            self.facts.add((project_id, self.ends.number))
        return self.ends

    async def written(self, project_id: ProjectId, leg: int | None) -> bool:
        return (project_id, leg) in self.facts

    async def running(self, project_id: ProjectId) -> bool:
        return project_id in self.alive


class FakeMemoryIdentity:
    """Implements :class:`~ela.ports.MemoryIdentity` in a variable."""

    def __init__(self) -> None:
        self._known: KnownMemory | None = None

    async def get(self) -> KnownMemory | None:
        return self._known

    async def begin(self, memory_id: str) -> None:
        self._known = KnownMemory(memory_id, folder_made=False)

    async def made(self) -> None:
        if self._known is None:
            raise NotFoundError("memory", "begun")
        self._known = replace(self._known, folder_made=True)


class FakeMemoryYesStore:
    """Implements :class:`~ela.ports.MemoryYesStore` in a list."""

    def __init__(self, *said: MemoryYes) -> None:
        self.said = [*said]

    async def last(self) -> MemoryYes | None:
        return self.said[-1] if self.said else None

    async def add(self, said: MemoryYes) -> None:
        self.said.append(said)
