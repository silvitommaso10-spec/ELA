"""Task Engine (spec §14): the one entry point of a task's life cycle.

Every operation here goes through the state machine of M1.2 (:func:`ela.tasks.state_machine.
transition`), persists the task and its :class:`~ela.domain.TaskEvent` in the
:class:`~ela.ports.TaskRepository`, and writes one :class:`~ela.domain.AuditEvent` in the
:class:`~ela.ports.AuditLog` (§32). Nothing else in the Core changes the state of a task: rule 5
(ADR 0004) keeps the state machine the only place that moves a task, rule 10 (ADR 0008) keeps this
module the only caller of the state machine.

The engine is table-driven. :data:`OPERATIONS` says, for each operation, from which states it
applies, where it leads, which audit type it writes and which key makes it idempotent; the table
is checked against ADR 0008 by ``tests/docs/test_adr_engine.py`` and against the transition table
by ``tests/tasks/test_engine_table.py`` (every legal transition of ADR 0004 is some operation's).
:data:`STEP_OPERATIONS` does the same for the steps of the plan (M3.2, ADR 0009): a step's state
is folded from the ``STEP_*`` events of the trail by :mod:`ela.tasks.graph`, and this module is
the only writer of those events (rule 11).

Three rules run through every operation (ADR 0008):

* **The stored task is the truth.** Methods take a ``TaskId``, reload the task under a per-task
  lock and apply the table to what is stored, never to a caller's copy.
* **Already applied is a no-op, differently applied is an error.** An operation whose target is
  the stored state returns the stored task and writes nothing; if the operation has a key (an
  approval, a decision, a result) the key must be the one the trail recorded, else
  :class:`~ela.tasks.errors.TaskEngineError` (§14 "evitare duplicazioni", §33).
* **Save, then event, then audit.** There is no unit of work across ports (ADR 0006 §4); this
  order is the one where a crash in the middle leaves a gap, never a duplicate, on retry.

The clock is checked before every write: an instant earlier than the last one recorded for the
task is a fault and raises :class:`~ela.tasks.errors.ClockSkewError` (the deferral of M1.2).
Recovery (§14 "recuperare attività") is :meth:`TaskEngine.recover`: EXECUTING tasks without a
sign of life for ``orphan_after`` are failed with code :data:`ORPHANED`, and WAITING_APPROVAL
tasks whose request for consent has expired are EXPIRED (M5.3, ADR 0015 §6): the engine reads
the :class:`~ela.ports.ApprovalStore` for that and writes nothing to it — the request stays as
it was asked, the fact is ``TASK_EXPIRED``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Final, NamedTuple
from uuid import UUID, uuid5

from pydantic import JsonValue

from ela.domain import (
    Actor,
    ActorKind,
    Approval,
    ApprovalStatus,
    AuditEvent,
    AuditEventId,
    AuditEventType,
    CapabilityId,
    DecisionId,
    DeviceId,
    ErrorMetadata,
    ExecutionResult,
    ExecutionStatus,
    PermissionDecision,
    PermissionOutcome,
    PrivacyLevel,
    StepId,
    StepState,
    Task,
    TaskEvent,
    TaskEventId,
    TaskEventType,
    TaskId,
    TaskPlan,
    TaskState,
    UserIntent,
)
from ela.ports import (
    AlreadyExistsError,
    ApprovalStore,
    AuditLog,
    Clock,
    IdGenerator,
    TaskRepository,
)
from ela.tasks.ending import REASONED, Ending, of_the_audit, of_the_trail
from ela.tasks.errors import ClockSkewError, IllegalStepTransitionError, TaskEngineError
from ela.tasks.graph import STEP_EVENTS, GraphState, TaskGraph
from ela.tasks.state_machine import (
    TERMINAL_STATES,
    IllegalTransitionError,
    can_transition,
    transition,
)

__all__ = [
    "CLOSINGS",
    "ENDED_ONLY",
    "LIVE_STATES",
    "OPERATIONS",
    "ORPHANED",
    "STEP_OPERATIONS",
    "SYSTEM_ACTOR",
    "TASK_NAMESPACE",
    "TERMINAL_STATES",
    "Operation",
    "RecoverySummary",
    "StepOperation",
    "TaskEngine",
    "child_id",
    "errand_id",
]

_S = TaskState
_P = StepState

TASK_NAMESPACE: Final = UUID("6f1c2a4e-3b7d-4d8a-9e21-5c0b7a1d2e33")
"""The UUID namespace of root task ids: ``TaskId = uuid5(TASK_NAMESPACE, str(intent.id))``.

Arbitrary and fixed forever: one intent gives one root task, however many times the request is
retried (ADR 0008 §8). Changing it would change the id of every root task.
"""


def child_id(parent_id: TaskId, key: str) -> TaskId:
    """The id of the child ``key`` of ``parent_id``: one child per parent and key (M14.2, ADR 0058).

    Derived, like the id of a root task, so that asking twice — a retry, a crash between the
    creation and what follows — finds the same child instead of making a second one. In the same
    namespace as the root tasks: ``"<key>/<uuid>"`` is never the string of an intent's id.
    """
    return TaskId(uuid5(TASK_NAMESPACE, f"{key}/{parent_id}"))


def errand_id(errand: CapabilityId, about: str, attempt: int) -> TaskId:
    """The id of the task ELA gives itself to use ``errand`` about one thing, for the ``attempt``-th
    time (M15.4, ADR 0088 §1).

    Derived like every other, and the number is in it on purpose: the same thing is not done twice
    because whoever asks has to say that it is another time, and not because it remembers.
    """
    return TaskId(uuid5(TASK_NAMESPACE, f"{errand}/{about}/{attempt}"))


ORPHANED: Final = "orphaned"
"""The error code of a task failed by :meth:`TaskEngine.recover`."""

SYSTEM_ACTOR: Final = Actor(kind=ActorKind.SYSTEM, id="task-engine")
"""Who acts when nobody asked: expiries, recovery, the cancellation of dependent steps."""

LIVE_STATES: Final[frozenset[TaskState]] = frozenset(TaskState) - TERMINAL_STATES
"""The states a task can still leave: the sources of ``cancel`` and ``expire`` (ADR 0004 P3).

Exported beside :data:`TERMINAL_STATES`, its complement, which the engine re-exports (M17.2b): the
contract 7 of import-linter keeps ``ela.api`` away from the state machine, and «which states are
final» is one answer, read from here by whoever may not read it there."""


class Operation(NamedTuple):
    """One row of :data:`OPERATIONS`: what an operation is allowed to do and how it is recorded."""

    name: str
    sources: frozenset[TaskState]
    target: TaskState
    audit_type: AuditEventType
    key: str | None
    """The metadata field that makes the operation idempotent, or ``None`` for state alone."""


class StepOperation(NamedTuple):
    """One row of :data:`STEP_OPERATIONS`: a move of one step of the plan (ADR 0009)."""

    name: str
    sources: frozenset[StepState]
    target: StepState
    event_type: TaskEventType
    audit_type: AuditEventType
    key: str | None


class RecoverySummary(NamedTuple):
    """What :meth:`TaskEngine.recover` did: the orphans it failed, the candidates it left alone,
    the tasks whose request for consent had expired (ADR 0015 §6)."""

    failed: tuple[Task, ...]
    skipped: tuple[Task, ...]
    """Candidates that had changed under the lock: no longer EXECUTING or WAITING_APPROVAL,
    alive again, or answered in the meantime."""
    expired: tuple[Task, ...] = ()
    """WAITING_APPROVAL tasks whose last PENDING request had expired: now EXPIRED."""


OPERATIONS: Final[Mapping[str, Operation]] = MappingProxyType(
    {
        op.name: op
        for op in (
            Operation(
                "start_planning",
                frozenset({_S.CREATED}),
                _S.PLANNING,
                AuditEventType.TASK_PLANNING_STARTED,
                None,
            ),
            Operation(
                "request_approval",
                frozenset({_S.PLANNING, _S.EXECUTING}),
                _S.WAITING_APPROVAL,
                AuditEventType.APPROVAL_REQUESTED,
                "approval_id",
            ),
            Operation(
                "approve",
                frozenset({_S.WAITING_APPROVAL}),
                _S.QUEUED,
                AuditEventType.APPROVAL_RESOLVED,
                "approval_id",
            ),
            Operation(
                "deny_by_approval",
                frozenset({_S.WAITING_APPROVAL}),
                _S.DENIED,
                AuditEventType.APPROVAL_RESOLVED,
                "approval_id",
            ),
            Operation(
                "deny_by_decision",
                frozenset({_S.PLANNING, _S.EXECUTING}),
                _S.DENIED,
                AuditEventType.TASK_DENIED,
                "decision_id",
            ),
            Operation(
                "queue",
                frozenset({_S.PLANNING, _S.EXECUTING}),
                _S.QUEUED,
                AuditEventType.TASK_QUEUED,
                None,
            ),
            Operation(
                "start", frozenset({_S.QUEUED}), _S.EXECUTING, AuditEventType.TASK_STARTED, None
            ),
            Operation(
                "complete",
                frozenset({_S.EXECUTING}),
                _S.COMPLETED,
                AuditEventType.TASK_COMPLETED,
                "result_id",
            ),
            Operation(
                "fail",
                frozenset({_S.PLANNING, _S.EXECUTING}),
                _S.FAILED,
                AuditEventType.TASK_FAILED,
                None,
            ),
            Operation("cancel", LIVE_STATES, _S.CANCELLED, AuditEventType.TASK_CANCELLED, None),
            Operation("expire", LIVE_STATES, _S.EXPIRED, AuditEventType.TASK_EXPIRED, None),
            Operation(
                "recover", frozenset({_S.EXECUTING}), _S.FAILED, AuditEventType.TASK_FAILED, None
            ),
            Operation(
                "deny_by_cap",
                frozenset({_S.EXECUTING}),
                _S.DENIED,
                AuditEventType.TASK_DENIED,
                "decision_id",
            ),
            Operation(
                "deny_by_planning",
                frozenset({_S.PLANNING}),
                _S.DENIED,
                AuditEventType.TASK_DENIED,
                "planning_task_id",
            ),
        )
    }
)
"""The operations that change state, as decided in ADR 0008 §3, in the order of its table — and
then the rows a later ADR added, in the order of theirs: ``deny_by_cap`` (ADR 0057 §7) and
``deny_by_planning`` (ADR 0058).

``create``, ``plan`` and ``heartbeat`` are not here: they do not move the task through the
transition table. ``deny`` is two rows because it records two different facts: an approval the
user rejected (``APPROVAL_RESOLVED``) and a decision of the Guardian (``TASK_DENIED``). The third
denial, the cap's, is an operation of its own: what it stops is a call the Guardian let through.
The fourth, ``deny_by_planning``, closes a task whose plan nobody could write because the call that
would have written it was denied — by the user's no or by the cap, on the planning task (M14.2):
a no of the user is a denial, not a failure.
"""

STEP_OPERATIONS: Final[Mapping[str, StepOperation]] = MappingProxyType(
    {
        op.name: op
        for op in (
            StepOperation(
                "start_step",
                frozenset({_P.PENDING}),
                _P.RUNNING,
                TaskEventType.STEP_STARTED,
                AuditEventType.STEP_STARTED,
                None,
            ),
            StepOperation(
                "complete_step",
                frozenset({_P.RUNNING}),
                _P.COMPLETED,
                TaskEventType.STEP_COMPLETED,
                AuditEventType.STEP_COMPLETED,
                "result_id",
            ),
            StepOperation(
                "fail_step",
                frozenset({_P.RUNNING}),
                _P.FAILED,
                TaskEventType.STEP_FAILED,
                AuditEventType.STEP_FAILED,
                None,
            ),
            StepOperation(
                "cancel_step",
                frozenset({_P.PENDING}),
                _P.CANCELLED,
                TaskEventType.STEP_CANCELLED,
                AuditEventType.STEP_CANCELLED,
                None,
            ),
            StepOperation(
                "release_step",
                frozenset({_P.RUNNING}),
                _P.PENDING,
                TaskEventType.STEP_RELEASED,
                AuditEventType.STEP_RELEASED,
                "assignment_id",
            ),
            StepOperation(
                "stop_step",
                frozenset({_P.RUNNING}),
                _P.CANCELLED,
                TaskEventType.STEP_CANCELLED,
                AuditEventType.STEP_CANCELLED,
                None,
            ),
        )
    }
)
"""The moves of one step of the plan: ADR 0009's table, in its order, then ADR 0038's row and ADR
0054's.

``cancel_step`` has no public method: it is the propagation of ``fail_step`` to the PENDING
descendants of the failed step, written with the SYSTEM actor because nobody asked for it.
``release_step`` has one caller, the service of the assignments (architecture rule 50): only it
can see that the store holds nothing for the step. ``stop_step`` closes a RUNNING step whose task
ended before its tool passed its point of no return (M6.3c, ADR 0054 §4): idempotent by state, like
``fail_step``, and only on a task that has ended.
"""

CLOSINGS: Final[frozenset[str]] = frozenset({"complete_step", "fail_step", "stop_step"})
"""The step operations that also apply to a task that has **ended** (M6.3c, ADR 0054 §4).

They close a RUNNING step and do nothing else: a tool past its point finishes after the stop and
its step closes like any other, and a step whose tool never passed it closes ``CANCELLED``.
``start_step`` and ``release_step`` still want an EXECUTING task — nothing starts or goes back in
play in a task that is over.
"""

ENDED_ONLY: Final[frozenset[str]] = frozenset({"stop_step"})
"""The step operations that apply **only** to a task that has ended: in a live task a step stops
only because its task did."""

Guard = Callable[[Task, tuple[TaskEvent, ...], datetime], Awaitable[None]]
Payload = Mapping[str, JsonValue]


def _declared(task: Task) -> str:
    """What the summary of a created task says about where it may run (M12.2, ADR 0038 §16).

    Nothing at the default: a task that stays on this machine is what every task was before M12.2,
    and a default is not news. The payload carries the level either way, so the fact is queryable
    without the sentence having to repeat it — and when somebody *did* declare something, whoever
    reads the trail sees it without opening the payload.
    """
    if task.max_privacy is PrivacyLevel.LOCAL_ONLY:
        return ""
    return f", may run on a {task.max_privacy.value} node"


def _last_seen(task: Task, events: tuple[TaskEvent, ...]) -> datetime:
    """The last instant anything was recorded for the task: its trail, or its birth."""
    return max([task.created_at, *(event.created_at for event in events)])


def _last_change(events: tuple[TaskEvent, ...]) -> Mapping[str, JsonValue]:
    """The metadata of the last state change: which operation moved the task, with which key."""
    for event in reversed(events):
        if event.event_type is TaskEventType.STATE_CHANGED:
            return event.metadata
    return {}


def _last_step_change(events: tuple[TaskEvent, ...], step_id: StepId) -> Mapping[str, JsonValue]:
    """The metadata of the last ``STEP_*`` event of one step: which operation, with which key.

    Only asked about a step that is no longer PENDING, and a step leaves PENDING through one of
    these events only: the event exists, so there is no default.
    """
    return next(
        event.metadata
        for event in reversed(events)
        if event.step_id == step_id and event.event_type in STEP_EVENTS
    )


async def _require_plan(task: Task, _events: tuple[TaskEvent, ...], _now: datetime) -> None:
    if task.plan_id is None:
        raise TaskEngineError(task.id, "the task has no plan: nothing to queue or approve")


async def _require_deadline_passed(
    task: Task, _events: tuple[TaskEvent, ...], now: datetime
) -> None:
    if task.deadline is None:
        raise TaskEngineError(task.id, "the task has no deadline: it cannot expire")
    if task.deadline > now:
        raise TaskEngineError(
            task.id, f"the deadline {task.deadline.isoformat()} has not passed at {now.isoformat()}"
        )


def _said(error: ErrorMetadata) -> str:
    """A failure in the words of a transition: ``code: message`` (ADR 0045 §12-bis), the code alone
    when the message is empty (M13.1c, ADR 0055).

    Every transition to ``FAILED`` says it so — ``fail`` and the orphan of
    :meth:`TaskEngine.recover` — because the reason of a transition is what ``run`` reports, and
    until M13.1c the code stood beside it, in the error of the audit event, where no line a person
    reads showed it. The engine writes the words of its transitions, as it writes «rejected by» and
    «approved by»: so the runner passes them and composes nothing (ADR 0019 §2).
    """
    return f"{error.code}: {error.message}" if error.message else error.code


class TaskEngine:
    """The life cycle of tasks, on a repository, an audit log, a clock and an id source (§14).

    ``actor`` is who the engine says it is in the audit trail when ELA acts; the user acts through
    an :class:`~ela.domain.Approval`, the system through expiry and recovery. ``orphan_after`` is
    how long an EXECUTING task may stay silent before :meth:`recover` fails it. ``approvals`` is
    where :meth:`recover` reads whether the request a WAITING_APPROVAL task waits on has expired
    (ADR 0015 §6): mandatory, because an engine that cannot see the requests cannot close them.
    """

    def __init__(
        self,
        repository: TaskRepository,
        audit_log: AuditLog,
        clock: Clock,
        ids: IdGenerator,
        *,
        approvals: ApprovalStore,
        actor: Actor,
        orphan_after: timedelta,
    ) -> None:
        if orphan_after <= timedelta(0):
            raise ValueError(f"orphan_after must be positive, not {orphan_after}")
        self._repository = repository
        self._audit_log = audit_log
        self._clock = clock
        self._ids = ids
        self._approvals = approvals
        self._actor = actor
        self._orphan_after = orphan_after
        self._locks: dict[TaskId, asyncio.Lock] = {}
        self._stops: dict[TaskId, asyncio.Event] = {}

    # ----------------------------------------------------------------------------------
    # Operations that do not go through the transition table
    # ----------------------------------------------------------------------------------

    async def create(
        self,
        intent: UserIntent,
        *,
        goal: str | None = None,
        deadline: datetime | None = None,
        max_privacy: PrivacyLevel = PrivacyLevel.LOCAL_ONLY,
    ) -> Task:
        """The root task of ``intent``: created once, returned as stored on every retry.

        ``max_privacy`` is how far the content of this task may travel (M12.2, D18, D20), declared
        here and never again: the default is the strictest level, so whoever creates a task without
        saying anything creates one that stays on this machine. Tasks ELA creates for itself — the
        subtasks of a plan, the Proactive Core tomorrow — therefore come into the world at the
        default, and cannot widen themselves.
        """
        task_id = TaskId(uuid5(TASK_NAMESPACE, str(intent.id)))
        async with self._lock(task_id):
            now = self._clock.now()
            task = Task(
                id=task_id,
                created_at=now,
                goal=intent.text if goal is None else goal,
                state=TaskState.CREATED,
                intent_id=intent.id,
                deadline=deadline,
                max_privacy=max_privacy,
            )
            try:
                await self._repository.add(task)
            except AlreadyExistsError:
                return await self._repository.get(task_id)
            await self._audit_log.append(
                AuditEvent(
                    id=AuditEventId(self._ids.new_uuid()),
                    created_at=now,
                    event_type=AuditEventType.TASK_CREATED,
                    actor=self._actor,
                    summary=f"create: task {task_id} from intent {intent.id}{_declared(task)}",
                    task_id=task_id,
                    payload={
                        "operation": "create",
                        "intent_id": str(intent.id),
                        "channel": intent.channel.value,
                        "goal": task.goal,
                        "max_privacy": task.max_privacy.value,
                    },
                )
            )
            return task

    async def create_child(self, parent_id: TaskId, *, key: str, goal: str) -> Task:
        """The child ``key`` of ``parent_id``: created once, returned as stored on every retry.

        M14.2, ADR 0058: the first producer of ``parent_id``. The child carries the parent's request
        and deadline — it is the same thing the user asked —, and comes into the world at the
        **default** ``max_privacy``, the strictest: a task ELA creates for itself cannot widen
        itself (``create``), so the planning task of M14.2 runs on this machine. Moves no state,
        like ``create``; its ``TASK_CREATED`` names the parent and the key.

        :raises NotFoundError: the parent does not exist — a child of nobody is not a task.
        """
        parent = await self._repository.get(parent_id)
        task_id = child_id(parent_id, key)
        async with self._lock(task_id):
            now = self._clock.now()
            task = Task(
                id=task_id,
                created_at=now,
                goal=goal,
                state=TaskState.CREATED,
                intent_id=parent.intent_id,
                parent_id=parent_id,
                deadline=parent.deadline,
            )
            try:
                await self._repository.add(task)
            except AlreadyExistsError:
                return await self._repository.get(task_id)
            await self._audit_log.append(
                AuditEvent(
                    id=AuditEventId(self._ids.new_uuid()),
                    created_at=now,
                    event_type=AuditEventType.TASK_CREATED,
                    actor=self._actor,
                    summary=f"create_child: task {task_id}, child of task {parent_id} ({key})",
                    task_id=task_id,
                    payload={
                        "operation": "create_child",
                        "parent_id": str(parent_id),
                        "key": key,
                        "intent_id": None if task.intent_id is None else str(task.intent_id),
                        "goal": task.goal,
                        "max_privacy": task.max_privacy.value,
                    },
                )
            )
            return task

    async def create_errand(
        self, errand: CapabilityId, *, about: str, attempt: int, goal: str
    ) -> Task:
        """The task ELA gives itself to use ``errand`` about ``about``, an id: created once for each
        attempt, returned as stored on every retry (M15.4, ADR 0088 §1).

        **The only writer of ``Task.errand``.** No intent and no parent: nobody asked for it, and
        ``goal`` is a sentence of the code's, never a word of the person's. At the default
        ``max_privacy``, the strictest, like every task ELA gives itself. Moves no state.
        """
        task_id = errand_id(errand, about, attempt)
        async with self._lock(task_id):
            now = self._clock.now()
            task = Task(
                id=task_id, created_at=now, goal=goal, state=TaskState.CREATED, errand=errand
            )
            try:
                await self._repository.add(task)
            except AlreadyExistsError:
                return await self._repository.get(task_id)
            await self._audit_log.append(
                AuditEvent(
                    id=AuditEventId(self._ids.new_uuid()),
                    created_at=now,
                    event_type=AuditEventType.TASK_CREATED,
                    actor=self._actor,
                    summary=f"create_errand: task {task_id} of ELA's for {errand}",
                    task_id=task_id,
                    payload={
                        "operation": "create_errand",
                        "errand": errand,
                        "about": about,
                        "attempt": attempt,
                        "goal": task.goal,
                        "max_privacy": task.max_privacy.value,
                    },
                )
            )
            return task

    async def plan(self, task_id: TaskId, plan: TaskPlan) -> Task:
        """Attach ``plan`` to a PLANNING task: store it, set ``plan_id``, record and audit it.

        The steps must form a DAG (ADR 0009): a cycle, a dependency on a step outside the plan or
        a duplicate id is refused before anything is written.
        """
        if plan.task_id != task_id:
            raise TaskEngineError(task_id, f"the plan belongs to task {plan.task_id}")
        TaskGraph.from_plan(plan)
        async with self._lock(task_id):
            task = await self._repository.get(task_id)
            if task.plan_id is not None:
                if task.plan_id == plan.id:
                    return task
                raise TaskEngineError(task_id, f"the task already has plan {task.plan_id}")
            if task.state is not TaskState.PLANNING:
                raise TaskEngineError(task_id, f"a plan needs a PLANNING task, not {task.state}")
            now = self._now(task, await self._repository.events(task_id))
            try:
                await self._repository.add_plan(plan)
            except AlreadyExistsError:
                # Stored before a crash that came before ``save``: continue with the same plan.
                stored = await self._repository.plan(task_id)
                if stored.id != plan.id:
                    raise TaskEngineError(task_id, f"a plan {stored.id} is stored") from None
            planned = task.model_copy(update={"plan_id": plan.id})
            await self._repository.save(planned)
            await self._repository.append_event(
                TaskEvent(
                    id=TaskEventId(self._ids.new_uuid()),
                    created_at=now,
                    task_id=task_id,
                    event_type=TaskEventType.PLAN_ATTACHED,
                    message=plan.goal,
                    metadata={"operation": "plan", "plan_id": str(plan.id)},
                )
            )
            await self._audit_log.append(
                AuditEvent(
                    id=AuditEventId(self._ids.new_uuid()),
                    created_at=now,
                    event_type=AuditEventType.PLAN_CREATED,
                    actor=self._actor,
                    summary=f"plan: {len(plan.steps)} step(s) for task {task_id}",
                    task_id=task_id,
                    payload={
                        "operation": "plan",
                        "plan_id": str(plan.id),
                        "steps": len(plan.steps),
                        "goal": plan.goal,
                        # Who wrote it (M14.2, ADR 0058): the first answer to «why did it do that».
                        "author": plan.author.model_dump(mode="json", exclude_none=True),
                    },
                )
            )
            return planned

    async def heartbeat(self, task_id: TaskId) -> Task:
        """A sign of life for an EXECUTING task: a trail event, no audit (ADR 0008 §5)."""
        async with self._lock(task_id):
            task = await self._repository.get(task_id)
            if task.state is not TaskState.EXECUTING:
                raise TaskEngineError(
                    task_id, f"a heartbeat needs an EXECUTING task, not {task.state}"
                )
            now = self._now(task, await self._repository.events(task_id))
            await self._repository.append_event(
                TaskEvent(
                    id=TaskEventId(self._ids.new_uuid()),
                    created_at=now,
                    task_id=task_id,
                    event_type=TaskEventType.HEARTBEAT,
                )
            )
            return task

    async def recover(self) -> RecoverySummary:
        """Fail every EXECUTING task silent for ``orphan_after`` or longer (§14, closed bound),
        then expire every WAITING_APPROVAL task whose request has expired (ADR 0015 §6).

        Safe to call at any time, not only at start-up: each candidate is re-read under its own
        lock, and one that is no longer EXECUTING — or alive again — is skipped, never failed,
        while the others proceed (ADR 0008 §6). Likewise a task answered between the read and
        the lock is skipped: its answer is in the store and whoever resumes it moves it.
        """
        now = self._clock.now()
        failed: list[Task] = []
        skipped: list[Task] = []
        executing = frozenset({TaskState.EXECUTING})
        for candidate in await self._repository.tasks(states=executing, errands=True):
            if not self._is_orphan(now, candidate, await self._repository.events(candidate.id)):
                continue
            async with self._lock(candidate.id):
                task = await self._repository.get(candidate.id)
                events = await self._repository.events(candidate.id)
                if task.state is not TaskState.EXECUTING or not self._is_orphan(now, task, events):
                    skipped.append(task)
                    continue
                last_seen = _last_seen(task, events)
                error = ErrorMetadata(
                    code=ORPHANED,
                    message=f"no sign of life since {last_seen.isoformat()}",
                    retryable=True,
                    details={
                        "last_seen_at": last_seen.isoformat(),
                        "orphan_after_seconds": self._orphan_after.total_seconds(),
                    },
                )
                failed.append(
                    await self._apply_loaded(
                        OPERATIONS["recover"],
                        task,
                        events,
                        actor=SYSTEM_ACTOR,
                        reason=_said(error),
                        error=error,
                        payload={"code": ORPHANED},
                    )
                )
        expired: list[Task] = []
        waiting = frozenset({TaskState.WAITING_APPROVAL})
        for candidate in await self._repository.tasks(states=waiting, errands=True):
            if await self._expired_request(candidate.id, now) is None:
                continue
            async with self._lock(candidate.id):
                task = await self._repository.get(candidate.id)
                request = await self._expired_request(candidate.id, now)
                if task.state is not TaskState.WAITING_APPROVAL or request is None:
                    skipped.append(task)
                    continue
                events = await self._repository.events(candidate.id)
                assert request.expires_at is not None
                expired.append(
                    await self._apply_loaded(
                        OPERATIONS["expire"],
                        task,
                        events,
                        actor=SYSTEM_ACTOR,
                        reason=(
                            f"approval {request.id} expired at {request.expires_at.isoformat()}"
                        ),
                        payload={
                            "approval_id": str(request.id),
                            "expires_at": request.expires_at.isoformat(),
                        },
                    )
                )
        return RecoverySummary(tuple(failed), tuple(skipped), tuple(expired))

    async def _expired_request(self, task_id: TaskId, now: datetime) -> Approval | None:
        """The request the task waits on — its last PENDING one — if it has expired at ``now``
        (closed bound); ``None`` if there is none, or it can still be answered."""
        pending = [
            a for a in await self._approvals.for_task(task_id) if a.status is ApprovalStatus.PENDING
        ]
        if not pending:
            return None
        last = pending[-1]
        if last.expires_at is None or last.expires_at > now:
            return None
        return last

    # ----------------------------------------------------------------------------------
    # Operations of the table
    # ----------------------------------------------------------------------------------

    async def start_planning(self, task_id: TaskId) -> Task:
        """CREATED → PLANNING: the planner took the task."""
        return await self._apply(
            OPERATIONS["start_planning"],
            task_id,
            actor=self._actor,
            reason="the planner took the task",
        )

    async def request_approval(self, task_id: TaskId, approval: Approval) -> Task:
        """PLANNING/EXECUTING → WAITING_APPROVAL: a step needs the user's consent (§30)."""
        self._check_approval(task_id, approval, ApprovalStatus.PENDING)
        return await self._apply(
            OPERATIONS["request_approval"],
            task_id,
            actor=self._actor,
            reason=approval.prompt,
            key=approval.id,
            payload={"step_id": str(approval.step_id), "capability_id": approval.capability_id},
            guard=_require_plan,
        )

    async def approve(self, task_id: TaskId, approval: Approval) -> Task:
        """WAITING_APPROVAL → QUEUED: the user granted the approval."""
        self._check_approval(task_id, approval, ApprovalStatus.GRANTED)
        return await self._apply(
            OPERATIONS["approve"],
            task_id,
            actor=_user_actor(task_id, approval),
            reason=f"approved by {approval.responded_by}",
            key=approval.id,
            payload={"status": approval.status.value, "responded_by": approval.responded_by},
        )

    async def deny(
        self,
        task_id: TaskId,
        *,
        decision: PermissionDecision | None = None,
        approval: Approval | None = None,
    ) -> Task:
        """→ DENIED, by the user (a rejected approval) or by the Guardian (a DENIED decision)."""
        if approval is not None and decision is None:
            self._check_approval(task_id, approval, ApprovalStatus.REJECTED)
            return await self._apply(
                OPERATIONS["deny_by_approval"],
                task_id,
                actor=_user_actor(task_id, approval),
                reason=f"rejected by {approval.responded_by}",
                key=approval.id,
                payload={"status": approval.status.value, "responded_by": approval.responded_by},
            )
        if decision is not None and approval is None:
            if decision.outcome is not PermissionOutcome.DENIED:
                raise TaskEngineError(task_id, f"the decision is {decision.outcome}, not DENIED")
            if decision.task_id != task_id:
                raise TaskEngineError(task_id, f"the decision is about task {decision.task_id}")
            return await self._apply(
                OPERATIONS["deny_by_decision"],
                task_id,
                actor=self._actor,
                reason=decision.reason,
                key=decision.id,
                decision_id=decision.id,
                payload={"capability_id": decision.capability_id},
            )
        raise TaskEngineError(task_id, "deny needs exactly one of decision and approval")

    async def deny_by_cap(
        self,
        task_id: TaskId,
        *,
        decision: PermissionDecision,
        reason: str,
        payload: Payload,
    ) -> Task:
        """→ DENIED by the month's spending cap (§30; M14.1, ADR 0057).

        ``decision`` is the Guardian's, which **let the call through**: the cap is not a permission
        and a "yes" does not raise it (decision G), so the denial comes after an ``ALLOWED`` — or,
        before a question, after a ``REQUIRES_APPROVAL`` that a yes could not make pass (review
        decision 7) — and names it. A ``DENIED`` is ``deny_by_decision``'s, and refused here.
        ``reason`` is the sentence that names the line of the ``.env``; ``payload`` the numbers it
        was judged on.
        """
        if decision.task_id != task_id:
            raise TaskEngineError(task_id, f"the decision is about task {decision.task_id}")
        if decision.outcome is PermissionOutcome.DENIED:
            raise TaskEngineError(
                task_id, "a Guardian's no is deny_by_decision: the cap stops what it let through"
            )
        return await self._apply(
            OPERATIONS["deny_by_cap"],
            task_id,
            actor=self._actor,
            reason=reason,
            key=decision.id,
            decision_id=decision.id,
            payload={"capability_id": decision.capability_id, **payload},
        )

    async def deny_by_planning(
        self, task_id: TaskId, *, planning_task_id: TaskId, reason: str
    ) -> Task:
        """PLANNING → DENIED: the call that would have written the plan was denied (ADR 0058).

        ``planning_task_id`` is the child that asked for that call, and it must be **this task's
        planning child and DENIED** — by the user's no or by the month's cap —: a denial of a task
        is a fact, and an engine that wrote one for a call that was not denied would write a fact
        nobody decided (§33). ``reason`` is the child's end, in the child's own words (ADR 0055).
        """
        planning = await self._repository.get(planning_task_id)
        if planning.parent_id != task_id:
            raise TaskEngineError(
                task_id, f"task {planning_task_id} is not the planning task of {task_id}"
            )
        if planning.state is not TaskState.DENIED:
            raise TaskEngineError(
                task_id,
                f"the planning task {planning_task_id} was not denied: it is "
                f"{planning.state.value}",
            )
        return await self._apply(
            OPERATIONS["deny_by_planning"],
            task_id,
            actor=self._actor,
            reason=reason,
            key=planning_task_id,
        )

    async def queue(self, task_id: TaskId, *, reason: str = "") -> Task:
        """PLANNING/EXECUTING → QUEUED: ready to run, or interrupted and to be resumed (§15)."""
        return await self._apply(
            OPERATIONS["queue"], task_id, actor=self._actor, reason=reason, guard=_require_plan
        )

    async def start(self, task_id: TaskId, *, device_id: DeviceId | None = None) -> Task:
        """QUEUED → EXECUTING: a node took the task (§17 decides which)."""
        return await self._apply(
            OPERATIONS["start"],
            task_id,
            actor=self._actor,
            reason="" if device_id is None else f"on device {device_id}",
            device_id=device_id,
        )

    async def complete(self, task_id: TaskId, result: ExecutionResult) -> Task:
        """EXECUTING → COMPLETED, on a result that says SUCCEEDED (§63) and a plan whose every
        step is COMPLETED (ADR 0004 P7 "tutti gli step eseguiti"; ADR 0009)."""
        if result.task_id != task_id:
            raise TaskEngineError(task_id, f"the result is about task {result.task_id}")
        if result.status is not ExecutionStatus.SUCCEEDED:
            raise TaskEngineError(task_id, f"the result is {result.status}, not SUCCEEDED")
        return await self._apply(
            OPERATIONS["complete"],
            task_id,
            actor=self._actor,
            reason="",
            key=result.id,
            device_id=result.device_id,
            payload={"capability_id": result.capability_id, "tool_name": result.tool_name},
            guard=self._require_graph_complete,
        )

    async def fail(self, task_id: TaskId, error: ErrorMetadata) -> Task:
        """PLANNING/EXECUTING → FAILED, with the error turned into information (§64): the words of
        the transition are the error's ``code: message`` (M13.1c, ADR 0055), which ``run`` passes
        on."""
        return await self._apply(
            OPERATIONS["fail"],
            task_id,
            actor=self._actor,
            reason=_said(error),
            error=error,
            payload={"code": error.code},
        )

    async def cancel(
        self, task_id: TaskId, *, reason: str = "", actor: Actor | None = None
    ) -> Task:
        """→ CANCELLED from any live state, by the user (§65) or by ELA."""
        return await self._apply(
            OPERATIONS["cancel"],
            task_id,
            actor=self._actor if actor is None else actor,
            reason=reason,
        )

    async def expire(self, task_id: TaskId) -> Task:
        """→ EXPIRED from any live state, once ``deadline <= now`` (closed, ADR 0005 §2-bis)."""
        return await self._apply(
            OPERATIONS["expire"],
            task_id,
            actor=SYSTEM_ACTOR,
            reason="the deadline passed",
            guard=_require_deadline_passed,
        )

    def stop_signal(self, task_id: TaskId) -> asyncio.Event:
        """The stop of ``task_id`` in this process: raised when the task ends (M6.3c, ADR 0054 §2).

        The mechanism of ``Ela.stopping`` (ADR 0047 §7) narrowed to one task. **Only the engine
        raises it** (architecture rule 58), in :meth:`_apply_loaded`, after the row, the trail and
        the audit of the transition are written: the stop is a fact before it is a signal. In
        memory and of one process: a process that is born again has no tool in flight, and what it
        finds open the executor closes at start-up.
        """
        return self._stops.setdefault(task_id, asyncio.Event())

    # ----------------------------------------------------------------------------------
    # The Task Graph: the steps of the plan (§15, ADR 0009)
    # ----------------------------------------------------------------------------------

    async def graph(self, task_id: TaskId) -> GraphState:
        """The plan of the task as a graph, with where every step stands: read, never written.

        ``NotFoundError`` of the repository if the task is unknown or has no plan.
        """
        async with self._lock(task_id):
            await self._repository.get(task_id)
            return await self._graph(task_id, await self._repository.events(task_id))

    async def ending(self, task: Task) -> Ending | None:
        """Why ``task`` ended, in the words of the transition that ended it: **the one reading** of
        them (M13.1e, ADR 0059; decision A). ``None`` for a task that has not ended, and for
        ``COMPLETED``, which explains itself.

        The audit first — one read, every event of the task —, and the trail only without the row
        the audit should have (ADR 0054 §7). For a task denied by its planning, the planning task it
        names is read too, and who said no to it is who said no (M14.2): followed through the key,
        never read out of the words. A read, under no lock: the end of a task is written once.
        """
        if task.state not in REASONED:
            return None
        found = of_the_audit(task, await self._audit_log.read(task_id=task.id))
        if found is None:
            found = of_the_trail(task, await self._repository.events(task.id))
        if found.planning_task_id is None:
            return found
        child = await self.ending(await self._repository.get(found.planning_task_id))
        # ``deny_by_planning`` checks that the child is DENIED before it writes (ADR 0058 §1).
        assert child is not None
        return found._replace(responded_by=child.responded_by)

    async def start_step(
        self, task_id: TaskId, step_id: StepId, *, device_id: DeviceId | None = None
    ) -> GraphState:
        """PENDING → RUNNING for a step whose every dependency is COMPLETED (§13)."""
        return await self._apply_step(
            STEP_OPERATIONS["start_step"],
            task_id,
            step_id,
            reason="" if device_id is None else f"on device {device_id}",
            device_id=device_id,
            must_be_ready=True,
        )

    async def complete_step(
        self, task_id: TaskId, step_id: StepId, result: ExecutionResult
    ) -> GraphState:
        """RUNNING → COMPLETED, on a result that says SUCCEEDED for this task and this step."""
        if result.task_id != task_id:
            raise TaskEngineError(task_id, f"the result is about task {result.task_id}")
        if result.step_id != step_id:
            raise TaskEngineError(task_id, f"the result is about step {result.step_id}")
        if result.status is not ExecutionStatus.SUCCEEDED:
            raise TaskEngineError(task_id, f"the result is {result.status}, not SUCCEEDED")
        return await self._apply_step(
            STEP_OPERATIONS["complete_step"],
            task_id,
            step_id,
            reason="",
            key=result.id,
            device_id=result.device_id,
            payload={"capability_id": result.capability_id, "tool_name": result.tool_name},
        )

    async def fail_step(
        self,
        task_id: TaskId,
        step_id: StepId,
        error: ErrorMetadata,
        *,
        stopped_if_ended: str | None = None,
    ) -> GraphState:
        """RUNNING → FAILED, then every PENDING descendant → CANCELLED with the reason (§15).

        A retry on a step already FAILED writes no second failure but completes the cascade a
        crash may have cut short (ADR 0009: idempotent by outcome).

        ``stopped_if_ended`` is for a step whose tool **did not act** (M6.3c, ADR 0054 §4): in a
        live task it fails as always, and in a task that has ended it is stopped instead, with this
        reason — decided under the task's lock, so a stop that lands in between is seen.
        """
        return await self._apply_step(
            STEP_OPERATIONS["fail_step"],
            task_id,
            step_id,
            reason=error.message,
            error=error,
            payload={"code": error.code},
            cascade=error,
            stopped_if_ended=stopped_if_ended,
        )

    async def release_step(
        self, task_id: TaskId, step_id: StepId, *, key: UUID, device_id: DeviceId | None = None
    ) -> GraphState:
        """RUNNING → PENDING: work handed to a node expired, and the store has nothing for the
        step (ADR 0038 §8). ``key`` is the id of that assignment; ``device_id`` the node it named.

        **Idempotent by key, read in the trail and not in the state** (ADR 0008 §8). A released
        step is placed again, so the next time anyone looks it may be RUNNING once more — on
        another node, or here — and asking the state would release it a second time. So a
        ``STEP_RELEASED`` of this step with this key is the answer: the call writes nothing and
        returns the graph as it is. Any other call from a state that is not RUNNING is refused.

        The engine does not know the tools nor the results, so it cannot tell whether a step may
        go back in play: that guard lives in the one caller (architecture rule 50).
        """
        where = "" if device_id is None else f" on node {device_id}"
        return await self._apply_step(
            STEP_OPERATIONS["release_step"],
            task_id,
            step_id,
            reason=f"assignment {key}{where} expired with nothing in the store",
            key=key,
            device_id=device_id,
            once=True,
        )

    async def stop_step(self, task_id: TaskId, step_id: StepId, *, reason: str) -> GraphState:
        """RUNNING → CANCELLED, on a task that has ended (M6.3c, ADR 0054 §4).

        The step's tool did not pass its point of no return — stopped there, failed before it, or
        never called —, so the step did not act. Idempotent by state, like ``fail_step``: a second
        call on a step already CANCELLED writes nothing. The one caller is the executor
        (architecture rule 17), which is the one that knows whether the tool passed its point.
        """
        return await self._apply_step(STEP_OPERATIONS["stop_step"], task_id, step_id, reason=reason)

    # ----------------------------------------------------------------------------------
    # The one write path
    # ----------------------------------------------------------------------------------

    def _lock(self, task_id: TaskId) -> asyncio.Lock:
        return self._locks.setdefault(task_id, asyncio.Lock())

    def _now(self, task: Task, events: tuple[TaskEvent, ...]) -> datetime:
        """The clock, refused if it went backwards with respect to the task (ADR 0008 §7)."""
        now = self._clock.now()
        last_seen = _last_seen(task, events)
        if now < last_seen:
            raise ClockSkewError(task.id, now, last_seen)
        return now

    def _is_orphan(self, now: datetime, task: Task, events: tuple[TaskEvent, ...]) -> bool:
        """Silent for ``orphan_after`` or longer: the bound is closed (ADR 0005 §2-bis)."""
        return now - _last_seen(task, events) >= self._orphan_after

    def _check_approval(self, task_id: TaskId, approval: Approval, status: ApprovalStatus) -> None:
        if approval.task_id != task_id:
            raise TaskEngineError(task_id, f"the approval is about task {approval.task_id}")
        if approval.status is not status:
            raise TaskEngineError(task_id, f"the approval is {approval.status}, not {status}")

    async def _graph(self, task_id: TaskId, events: tuple[TaskEvent, ...]) -> GraphState:
        graph = TaskGraph.from_plan(await self._repository.plan(task_id))
        return GraphState(graph, graph.states(events))

    async def _require_graph_complete(
        self, task: Task, events: tuple[TaskEvent, ...], _now: datetime
    ) -> None:
        """Every step of the plan is COMPLETED: executing is not succeeding (§63, P7)."""
        state = await self._graph(task.id, events)
        pending = [str(s) for s in state.graph.order if state.states[s] is not StepState.COMPLETED]
        if pending:
            raise TaskEngineError(
                task.id, f"{len(pending)} step(s) not COMPLETED: {', '.join(pending)}"
            )

    async def _apply(
        self,
        op: Operation,
        task_id: TaskId,
        *,
        actor: Actor,
        reason: str,
        key: UUID | None = None,
        payload: Payload | None = None,
        error: ErrorMetadata | None = None,
        decision_id: DecisionId | None = None,
        device_id: DeviceId | None = None,
        guard: Guard | None = None,
    ) -> Task:
        async with self._lock(task_id):
            task = await self._repository.get(task_id)
            events = await self._repository.events(task_id)
            return await self._apply_loaded(
                op,
                task,
                events,
                actor=actor,
                reason=reason,
                key=key,
                payload=payload,
                error=error,
                decision_id=decision_id,
                device_id=device_id,
                guard=guard,
            )

    async def _apply_loaded(
        self,
        op: Operation,
        task: Task,
        events: tuple[TaskEvent, ...],
        *,
        actor: Actor,
        reason: str,
        key: UUID | None = None,
        payload: Payload | None = None,
        error: ErrorMetadata | None = None,
        decision_id: DecisionId | None = None,
        device_id: DeviceId | None = None,
        guard: Guard | None = None,
    ) -> Task:
        """The write path proper, on a task already read under its lock by the caller."""
        task_id = task.id
        if task.state is op.target:
            return self._already_applied(op, task, events, key)
        if task.state not in op.sources:
            if can_transition(task.state, op.target):
                raise TaskEngineError(
                    task_id,
                    f"{op.name} does not apply from {task.state}: another operation does",
                )
            raise IllegalTransitionError(task_id, task.state, op.target)
        now = self._now(task, events)
        if guard is not None:
            await guard(task, events, now)
        keyed: dict[str, JsonValue] = {} if op.key is None else {op.key: str(key)}
        moved = transition(
            task,
            op.target,
            event_id=TaskEventId(self._ids.new_uuid()),
            now=now,
            message=reason,
            metadata={"operation": op.name, **keyed},
        )
        await self._repository.save(moved.task)
        await self._repository.append_event(moved.event)
        await self._audit_log.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=now,
                event_type=op.audit_type,
                actor=actor,
                summary=f"{op.name}: {task.state.value} -> {op.target.value}"
                + (f" ({reason})" if reason else ""),
                task_id=task_id,
                decision_id=decision_id,
                device_id=device_id,
                error=error,
                payload={
                    "operation": op.name,
                    "previous_state": task.state.value,
                    "new_state": op.target.value,
                    "reason": reason,
                    **keyed,
                    **({} if payload is None else payload),
                },
            )
        )
        if op.target in TERMINAL_STATES:
            # After the third write and with no await after it (ADR 0054 §2): a tool reacts only
            # to a stop the audit already has, and TASK_CANCELLED precedes what the stop causes.
            self.stop_signal(task_id).set()
        return moved.task

    def _already_applied(
        self, op: Operation, task: Task, events: tuple[TaskEvent, ...], key: UUID | None
    ) -> Task:
        """The no-op of an already applied operation, unless it was applied with another key.

        Same operation *and* same key: a request and its grant share the approval id, so the
        key alone would mistake a task QUEUED by hand for one queued by that approval.
        """
        if op.key is None:
            return task
        recorded = _last_change(events)
        if recorded.get("operation") == op.name and recorded.get(op.key) == str(key):
            return task
        raise TaskEngineError(
            task.id,
            f"already {op.target.value} with {op.key} {recorded.get(op.key)!r} "
            f"(by {recorded.get('operation')}), not {key}",
        )

    # ----------------------------------------------------------------------------------
    # The write path of a step (ADR 0009): event, then audit; the task itself is not saved
    # ----------------------------------------------------------------------------------

    async def _apply_step(
        self,
        op: StepOperation,
        task_id: TaskId,
        step_id: StepId,
        *,
        reason: str,
        key: UUID | None = None,
        payload: Payload | None = None,
        error: ErrorMetadata | None = None,
        device_id: DeviceId | None = None,
        must_be_ready: bool = False,
        cascade: ErrorMetadata | None = None,
        once: bool = False,
        stopped_if_ended: str | None = None,
    ) -> GraphState:
        async with self._lock(task_id):
            task = await self._repository.get(task_id)
            events = await self._repository.events(task_id)
            ended = task.state in TERMINAL_STATES
            if op.name in ENDED_ONLY and not ended:
                raise TaskEngineError(
                    task_id, f"{op.name} needs a task that has ended, not {task.state}"
                )
            if task.state is not TaskState.EXECUTING and not (ended and op.name in CLOSINGS):
                raise TaskEngineError(
                    task_id, f"{op.name} needs an EXECUTING task, not {task.state}"
                )
            graph, states = await self._graph(task_id, events)
            graph.step(step_id)
            current = states[step_id]
            if ended and stopped_if_ended is not None and current is _P.RUNNING:
                # Only a step still RUNNING is stopped: one already FAILED is a retry of its
                # failure, and finishes the cascade a crash may have cut short.
                op, reason, key, payload = (
                    STEP_OPERATIONS["stop_step"],
                    stopped_if_ended,
                    None,
                    None,
                )
                error, cascade = None, None
            if once and _applied_with(events, op, step_id, key):
                return GraphState(graph, states)
            if current is op.target and not once:
                self._step_already_applied(op, task_id, events, step_id, key)
            elif current not in op.sources:
                raise IllegalStepTransitionError(step_id, current.value, op.target.value)
            else:
                now = self._now(task, events)
                if must_be_ready and step_id not in graph.ready(states):
                    waiting = sorted(
                        str(d) for d in graph.dependencies(step_id) if states[d] is not _P.COMPLETED
                    )
                    raise TaskEngineError(
                        task_id, f"step {step_id} is not ready: waiting for {', '.join(waiting)}"
                    )
                keyed: dict[str, JsonValue] = {} if op.key is None else {op.key: str(key)}
                events = await self._write_step(
                    op,
                    task_id,
                    step_id,
                    events,
                    now=now,
                    actor=self._actor,
                    previous=current,
                    reason=reason,
                    keyed=keyed,
                    payload=payload,
                    error=error,
                    device_id=device_id,
                )
            if cascade is not None:
                events = await self._cancel_dependents(graph, task, events, step_id, cascade)
            return GraphState(graph, graph.states(events))

    def _step_already_applied(
        self,
        op: StepOperation,
        task_id: TaskId,
        events: tuple[TaskEvent, ...],
        step_id: StepId,
        key: UUID | None,
    ) -> None:
        """Same rule as for the task (ADR 0008 §8): same operation and same key, or refused."""
        if op.key is None:
            return
        recorded = _last_step_change(events, step_id)
        if recorded.get("operation") == op.name and recorded.get(op.key) == str(key):
            return
        raise TaskEngineError(
            task_id,
            f"step {step_id} already {op.target.value} with {op.key} {recorded.get(op.key)!r} "
            f"(by {recorded.get('operation')}), not {key}",
        )

    async def _cancel_dependents(
        self,
        graph: TaskGraph,
        task: Task,
        events: tuple[TaskEvent, ...],
        failed: StepId,
        error: ErrorMetadata,
    ) -> tuple[TaskEvent, ...]:
        """PENDING → CANCELLED for every descendant of ``failed`` still PENDING, in order.

        Called on the first failure and on every retry, so a cascade cut short by a crash is
        completed by the next call; steps already CANCELLED are left alone.
        """
        op = STEP_OPERATIONS["cancel_step"]
        reason = f"dependency {failed} failed: {error.message}"
        for step_id in graph.to_cancel(failed, graph.states(events)):
            events = await self._write_step(
                op,
                task.id,
                step_id,
                events,
                now=self._now(task, events),
                actor=SYSTEM_ACTOR,
                previous=StepState.PENDING,
                reason=reason,
                keyed={"cause_step_id": str(failed)},
                payload=None,
                error=None,
                device_id=None,
            )
        return events

    async def _write_step(
        self,
        op: StepOperation,
        task_id: TaskId,
        step_id: StepId,
        events: tuple[TaskEvent, ...],
        *,
        now: datetime,
        actor: Actor,
        previous: StepState,
        reason: str,
        keyed: Mapping[str, JsonValue],
        payload: Payload | None,
        error: ErrorMetadata | None,
        device_id: DeviceId | None,
    ) -> tuple[TaskEvent, ...]:
        """Event, then audit (ADR 0008 §4); returns the trail with the new event appended."""
        event = TaskEvent(
            id=TaskEventId(self._ids.new_uuid()),
            created_at=now,
            task_id=task_id,
            event_type=op.event_type,
            step_id=step_id,
            message=reason,
            metadata={"operation": op.name, **keyed},
        )
        await self._repository.append_event(event)
        await self._audit_log.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=now,
                event_type=op.audit_type,
                actor=actor,
                summary=f"{op.name}: step {step_id} {previous.value} -> {op.target.value}"
                + (f" ({reason})" if reason else ""),
                task_id=task_id,
                step_id=step_id,
                device_id=device_id,
                error=error,
                payload={
                    "operation": op.name,
                    "step_id": str(step_id),
                    "previous_step_state": previous.value,
                    "new_step_state": op.target.value,
                    "reason": reason,
                    **keyed,
                    **({} if payload is None else payload),
                },
            )
        )
        return (*events, event)


def _applied_with(
    events: tuple[TaskEvent, ...], op: StepOperation, step_id: StepId, key: UUID | None
) -> bool:
    """Whether ``op`` was already written for ``step_id`` with ``key`` — anywhere in the trail."""
    return any(
        event.step_id == step_id
        and event.event_type is op.event_type
        and event.metadata.get(op.key or "") == str(key)
        for event in events
    )


def _user_actor(task_id: TaskId, approval: Approval) -> Actor:
    """Who answered the approval; a resolved approval without a name is refused (§33)."""
    if not approval.responded_by:
        raise TaskEngineError(task_id, f"approval {approval.id} does not say who responded")
    return Actor(kind=ActorKind.USER, id=approval.responded_by)
