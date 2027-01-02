"""The room of the guided sessions of the browser (M14.3, ADR 0060): one door for every gesture.

A guided session is a session of Claude Code that ELA launches for one step of ``browser.guided``.
Its model looks at a page and asks for the next gesture; **every gesture is a child task** of the
session's task — created with a derived id, planned with the session as its author and the
session's sites as the narrowing of its scope (``TaskStep.within``), queued, walked by the runner
under the lock of ``run`` — so the Guardian, the grant, the tool, the verifier and the audit are
the ones of every task. There is no second door: the model proposes, the Guardian decides.

The room also holds what the gateway reads: each session's budget (``SessionBudget``), which
weighs every call against the reservation before it leaves, and the token the session presents.
Both live in memory: the reservation is already in the month's ledger, and a crash leaves the
``STARTED`` record open at its worst case (ADR 0057 §4).

The context of ELA never enters a session: this module does not import ``ela.context`` (contract
15, as for the Planner).
"""

from __future__ import annotations

import asyncio
import contextlib
import secrets
from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final
from uuid import UUID, uuid5

from pydantic import ValidationError

from ela.domain import (
    Admission,
    AuditEventType,
    CapabilityId,
    ErrorMetadata,
    ExecutionStatus,
    JsonMapping,
    JsonValue,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    SessionCover,
    StepId,
    Task,
    TaskId,
    TaskPlan,
    TaskState,
    TaskStep,
    WorstCase,
)
from ela.executive.planner import planning_id
from ela.executive.runner import TaskRunner
from ela.executive.spending import BudgetRefusal, SessionBudget, SpendingGate
from ela.executive.stops import StopOfTask
from ela.ports import (
    BROWSER_EXPECT_VISIBLE,
    BROWSER_LOGIN_FORM_GONE,
    GUIDED_FOLDER_CHANGED,
    GUIDED_SESSION_GONE,
    GUIDED_STOPPED,
    GUIDED_UNRESERVED,
    LOGIN_FORM,
    LOGIN_FORM_NOT_FOUND,
    NO_LOGIN_FORM,
    AuditLog,
    CallRequest,
    CapabilityRegistryPort,
    ExecutionResultStore,
    Forwarded,
    Gesture,
    ModelGateway,
    NotFoundError,
    OpenedSession,
    SessionGestures,
    SessionTally,
    TaskRepository,
    VerifierRegistryPort,
    WorstCases,
)
from ela.tasks.engine import TERMINAL_STATES, TaskEngine, child_id

__all__ = [
    "GESTURE_KEY",
    "SESSIONS_PATH",
    "START_WAIT_SECONDS",
    "SessionRoom",
    "gesture_key",
]

SESSIONS_PATH: Final = "/sessions"
"""Where the gateway of a session listens, on ELA's own port: ``/sessions/<step>/v1/messages``."""

GESTURE_KEY: Final = "gesture"
"""The key of a gesture's child task: ``gesture-<n>/<step of the session>``, so asking again for the
same gesture finds the same child (M14.2's form)."""

START_WAIT_SECONDS: Final = 30.0
"""How long the first call of a session waits for the check of the tools of its start (decision
22): the start and the first call travel on two channels, and the call is admitted only after the
check. A start that never arrives is a session halted, not a call let out."""

_NAMESPACE: Final = UUID("1d9a5d6c-8f3b-4e47-9a0f-6c2d4b8e7a15")
"""The namespace of the ids of a gesture's plan and step, derived from the child's id."""


def gesture_key(number: int, session: StepId) -> str:
    """The key of the ``number``-th gesture of ``session``."""
    return f"{GESTURE_KEY}-{number}/{session}"


@dataclass(slots=True)
class _Live:
    """One open session: its task, its capability, its budget, its token, its sites and its
    gestures."""

    task_id: TaskId
    capability: CapabilityId
    gestures: SessionGestures
    budget: SessionBudget
    token: str
    sites: tuple[str, ...]
    halted: asyncio.Future[ErrorMetadata]
    checked: asyncio.Event = field(default_factory=asyncio.Event)
    closed: asyncio.Event = field(default_factory=asyncio.Event)
    looks: int = 0
    refused: int = 0
    acts: int = 0


class SessionRoom:
    """The room of the guided sessions (implements :class:`~ela.ports.Gestures`).

    Built with the engine and the catalogue, **before** the runner and the verifiers exist — the
    tools are built before them in the composition (``root.py``), and the tool of
    ``browser.guided`` holds this room —; the two are handed over once, with :meth:`bind`: the one
    late binding of ELA's graph, written.
    """

    def __init__(
        self,
        *,
        engine: TaskEngine,
        repository: TaskRepository,
        results: ExecutionResultStore,
        capabilities: CapabilityRegistryPort,
        spending: SpendingGate,
        gateway: ModelGateway,
        running: set[TaskId],
        audit: AuditLog,
    ) -> None:
        self._engine = engine
        self._audit = audit
        self._repository = repository
        self._results = results
        self._capabilities = capabilities
        self._spending = spending
        self._gateway = gateway
        self._running = running
        self._runner: TaskRunner | None = None
        self._verifiers: VerifierRegistryPort | None = None
        self._live: dict[StepId, _Live] = {}

    def bind(self, *, runner: TaskRunner, verifiers: VerifierRegistryPort) -> None:
        """Hand the room the runner and the verifiers, once: the composition calls this after
        building them — they are built after the tools, and the tool of ``browser.guided`` holds
        this room (and its verifier too)."""
        if self._runner is not None:
            raise RuntimeError("the room of the sessions is bound already")
        self._runner = runner
        self._verifiers = verifiers

    # The tool's side ------------------------------------------------------------------------

    async def open(
        self,
        task_id: TaskId,
        step_id: StepId,
        *,
        capability: CapabilityId,
        sites: tuple[str, ...],
        tools: frozenset[str],
        gestures: SessionGestures,
    ) -> OpenedSession | ErrorMetadata:
        # A plan by hand carries the caller's step ids, so one file sent to two tasks gives two
        # sessions one step: the identity of the path, of the folder and of the place here. The
        # second is refused before it touches the first — the code the adapter gives a folder it
        # cannot prepare, which is what ``<sessions>/<step>`` would be (M14.3, the proof's plans).
        if step_id in self._live:
            return ErrorMetadata(
                code=GUIDED_FOLDER_CHANGED,
                message=f"step {step_id} has a session open already, in another task: its folder "
                "and its gateway are that session's",
            )
        reservation = await self._spending.reservation(task_id, step_id)
        if reservation is None:
            return ErrorMetadata(
                code=GUIDED_UNRESERVED,
                message=f"step {step_id} has no reservation of the cap: a session is not launched",
            )
        live = _Live(
            task_id=task_id,
            capability=capability,
            gestures=gestures,
            budget=SessionBudget(reservation, tools),
            token=secrets.token_urlsafe(32),
            sites=sites,
            halted=asyncio.get_running_loop().create_future(),
        )
        self._live[step_id] = live
        return OpenedSession(
            session=step_id,
            token=live.token,
            reservation=reservation,
            path=f"{SESSIONS_PATH}/{step_id}",
        )

    async def start(self, session: StepId, tools: Sequence[str]) -> ErrorMetadata | None:
        live = self._live.get(session)
        if live is None:
            return ErrorMetadata(code=GUIDED_SESSION_GONE, message=f"no open session {session}")
        refused = live.budget.start(tools)
        live.checked.set()
        if refused is None:
            return None
        error = _error(refused)
        await self.halt(session, error)
        return error

    async def gesture(
        self, session: StepId, capability: CapabilityId, arguments: JsonMapping
    ) -> Gesture:
        live = self._live.get(session)
        if live is None or live.halted.done():
            # Over, or being ended by ELA — the «ferma» of its task, a halt, its seconds: the
            # room is closed by the tool a moment later, and no gesture is made in between.
            return Gesture(f"the session {session} is over", TaskState.CANCELLED, acted=False)
        live.looks += 1
        number = live.looks
        if capability == live.gestures.act:
            live.acts += 1
        if capability not in live.gestures.capabilities():
            live.refused += 1
            return Gesture(f"gesture {number}: no such gesture", TaskState.DENIED, acted=False)
        if capability == live.gestures.login:
            # Shielded, like every gesture: a login is two children walked to their end.
            return await asyncio.shield(
                asyncio.ensure_future(self._login(live, session, number, arguments))
            )
        # Shielded (M14.3): the interrupt of the session cancels the call of its in-process tool,
        # and a runner cancelled halfway would leave the child's step open and its lock let go.
        # The gesture goes on to the end its own stop gives it; the session stops waiting for it.
        made = asyncio.ensure_future(self._made(live, session, number, capability, arguments))
        child = await asyncio.shield(made)
        if child is None:
            live.refused += 1
            return Gesture(
                f"gesture {number}: its arguments are not a call ELA can plan",
                TaskState.DENIED,
                acted=False,
            )
        if child.state is TaskState.DENIED:
            live.refused += 1
        acted = capability == live.gestures.act and child.state is TaskState.COMPLETED
        return Gesture(await self._said(number, child), child.state, acted=acted)

    async def halt(self, session: StepId, error: ErrorMetadata) -> None:
        live = self._live.get(session)
        if live is not None and not live.halted.done():
            live.halted.set_result(error)

    async def halted(self, session: StepId) -> ErrorMetadata:
        live = self._live.get(session)
        if live is None:
            return ErrorMetadata(code=GUIDED_SESSION_GONE, message=f"no open session {session}")
        return await asyncio.shield(live.halted)

    async def close(self, session: StepId, *, reason: str) -> SessionTally:
        live = self._live.pop(session)
        live.closed.set()
        live.checked.set()
        await self._stop_children(live, session, reason)
        budget = live.budget
        budget.close()
        return SessionTally(
            usage=budget.usage(),
            calls=len(budget.settled),
            unknown=budget.unknown,
            input_minus_bytes_max=budget.input_minus_bytes_max,
            input_minus_weighed_max=budget.input_minus_weighed_max,
            looks=live.looks,
            refused=live.refused,
            acts=live.acts,
            per_call=tuple(
                (call.model, call.input_tokens, call.output_tokens, call.request_bytes)
                for call in budget.settled
            ),
        )

    async def is_open(self, session: StepId) -> bool:
        return session in self._live

    async def attest(self, session: StepId) -> SessionCover | None:
        """The room's word about ``session``, for the step the executor is deciding now (M13.9,
        ADR 0063; decision 29): open, in which task, of which capability, on which sites — or
        ``None`` for a session that is over or never was. **Built here and nowhere else**
        (architecture rule 67), and read from what is true at this moment: nobody is handed a
        word to keep. A session is here only while its own step runs — :meth:`open` wants the
        reservation of its ``STARTED`` record, which exists because that step was permitted.

        **And not from the moment ELA ends it**: a session that was halted, whose task was
        stopped, or whose seconds are over is still in the room until its tool closes it, and
        has no word any more (re-read of 2026-10-11)."""
        live = self._live.get(session)
        if live is None or live.halted.done():
            return None
        return SessionCover(
            session=session, task_id=live.task_id, capability_id=live.capability, sites=live.sites
        )

    async def gesture_ids(self, task_id: TaskId, session: StepId, count: int) -> tuple[TaskId, ...]:
        return tuple(child_id(task_id, gesture_key(n, session)) for n in range(1, count + 1))

    # The gateway's side -----------------------------------------------------------------------

    def token(self, session: StepId) -> str | None:
        """The token of an open session, for the one module that compares it (rule 31)."""
        live = self._live.get(session)
        return None if live is None or live.closed.is_set() else live.token

    async def relay(
        self, session: StepId, body: bytes, beta: str | None
    ) -> Forwarded | ErrorMetadata:
        """One call of the session: weighed by its budget, and forwarded only if admitted. A call
        refused **halts the session**: a session that receives errors retries, and every retry is a
        new call that would be refused again."""
        live = self._live.get(session)
        if live is None or live.closed.is_set():
            return ErrorMetadata(code=GUIDED_SESSION_GONE, message=f"no open session {session}")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(live.checked.wait(), START_WAIT_SECONDS)
        request = await self._gateway.read(body)
        worst, why = await self._weighed(live, request, body, beta)
        admitted = live.budget.admit(request, worst, why)
        if isinstance(admitted, BudgetRefusal):
            error = _error(admitted)
            await self.halt(session, error)
            return error
        forwarded = await self._gateway.forward(admitted, body, beta)
        return Forwarded(
            status=forwarded.status,
            content_type=forwarded.content_type,
            chunks=self._settled(live, admitted, forwarded),
            usage=forwarded.usage,
        )

    async def _weighed(
        self, live: _Live, request: CallRequest, body: bytes, beta: str | None
    ) -> tuple[WorstCase | None, str | None]:
        """The worst case of one call of ``live``, on the body it wrote (M14.1d, ADR 0091), or
        ``None`` with no ``max_tokens`` to work it out with. The gate chooses and says why, and a
        session with a call that took more than it was weighed at is weighed on the window from
        there."""
        budget, tokens = live.budget, request.max_tokens
        if tokens is None or tokens < 1:
            return None, None
        worst = await self._gateway.worst(
            budget.reservation.model, tokens, body=body, beta=beta, spoken=budget.spoken
        )
        return self._spending.choose(worst, over=budget.over)

    async def chosen(self, worst: WorstCases) -> tuple[WorstCase, str | None]:
        return self._spending.choose(worst)

    @staticmethod
    async def _settled(
        live: _Live, admitted: Admission, forwarded: Forwarded
    ) -> AsyncIterator[bytes]:
        """The body of the call, passed on as it comes; the call is settled when it ends — or when
        whoever reads it stops, an outcome nobody knows, at its worst case."""
        try:
            async for chunk in forwarded.chunks:
                yield chunk
        finally:
            live.budget.settle(admitted, forwarded.usage())

    # The stop's side --------------------------------------------------------------------------

    async def stop_gestures(self, task_id: TaskId, *, reason: str) -> tuple[Task, ...]:
        """The «ferma» of a session's task, carried down to its live gestures (ADR 0054): each child
        still alive is cancelled, and returned so that the route closes what it left open. The
        session itself hears the stop of its own task."""
        stopped: list[Task] = []
        for session, live in list(self._live.items()):
            if live.task_id == task_id:
                # Halted here, where the stop arrives: the tool hears the stop of its task on
                # its own, and until it closes the room no gesture is made and none is covered.
                await self.halt(session, ErrorMetadata(code=GUIDED_STOPPED, message=reason))
                stopped.extend(await self._stop_children(live, session, reason))
        return tuple(stopped)

    async def close_orphans(self) -> tuple[Task, ...]:
        """At start-up: the gestures still alive whose session's task has ended — the window of a
        crash, a restart with a question open —, found with a read of the repository and
        cancelled. The caller closes the steps they left open."""
        alive = frozenset(TaskState) - TERMINAL_STATES
        stopped: list[Task] = []
        for task in await self._repository.tasks(states=alive):
            if task.parent_id is None or not await self._is_gesture(task):
                continue
            parent = await self._repository.get(TaskId(task.parent_id))
            if parent.state in TERMINAL_STATES:
                stopped.append(
                    await self._engine.cancel(
                        task.id, reason=f"the guided session of task {parent.id} has ended"
                    )
                )
        return tuple(stopped)

    async def _is_gesture(self, task: Task) -> bool:
        assert task.parent_id is not None
        try:
            plan = await self._repository.plan(task.id)
        except NotFoundError:
            return task.id != planning_id(TaskId(task.parent_id))
        return plan.author.by is PlanAuthorKind.SESSION

    async def _stop_children(self, live: _Live, session: StepId, reason: str) -> list[Task]:
        stopped: list[Task] = []
        for identifier in await self.gesture_ids(live.task_id, session, live.looks):
            try:
                child = await self._repository.get(identifier)
            except NotFoundError:
                continue
            if child.state not in TERMINAL_STATES:
                stopped.append(await self._engine.cancel(identifier, reason=reason))
        return stopped

    # A login, as two children (M13.10, ADR 0065 §4) ------------------------------------------

    async def _login(
        self, live: _Live, session: StepId, number: int, arguments: JsonMapping
    ) -> Gesture:
        """The login the model asked for: **a read of its page**, covered by the session as every
        read, whose result says the one login form of the page — or why there is none, and then
        nothing more is born: no question, no yes spent —; and **the login itself**, a
        ``browser.login`` with the selectors the read wrote, which asks the user every time. Two
        gestures of the session, each a child with a key of its own. The model gives the site,
        and optionally the path and the text to wait for; it never gives or sees the password,
        the entry or the username."""
        site, path, expect = (
            arguments.get("site"),
            arguments.get("path", "/"),
            arguments.get("expect_text"),
        )
        if (
            set(arguments) - {"site", "path", "expect_text"}
            or not isinstance(site, str)
            or not isinstance(path, str)
            or (expect is not None and (not isinstance(expect, str) or not expect))
        ):
            live.refused += 1
            return Gesture(
                f"gesture {number}: its arguments are not a call ELA can plan",
                TaskState.DENIED,
                acted=False,
            )
        read = await self._made(
            live, session, number, live.gestures.read, {"site": site, "path": path}
        )
        if read is None:
            return self._unplanned(live, number)
        if read.state is not TaskState.COMPLETED:
            live.refused += int(read.state is TaskState.DENIED)  # a read said no to is refused
            return Gesture(await self._said(number, read), read.state, acted=False)
        found = await self._output(read)
        form = found.get(LOGIN_FORM)
        if not isinstance(form, Mapping):
            code = found.get(NO_LOGIN_FORM)
            return Gesture(
                f"gesture {number}: no login — {code or LOGIN_FORM_NOT_FOUND}: no form ELA can "
                "name, and no question was asked",
                TaskState.FAILED,
                acted=False,
            )
        assert live.gestures.login is not None  # noqa: S101 — the caller said it is this one
        live.looks += 1
        second = live.looks
        called: dict[str, JsonValue] = {"site": site, "path": path, **form}
        if expect is not None:
            called["expect_text"] = expect
        # The conditions by the fact (decision 31): a text to wait for, or the form gone.
        conditions = (BROWSER_EXPECT_VISIBLE,) if expect is not None else (BROWSER_LOGIN_FORM_GONE,)
        child = await self._made(
            live, session, second, live.gestures.login, called, conditions=conditions
        )
        if child is None:
            return self._unplanned(live, second)
        if child.state is TaskState.DENIED:
            live.refused += 1
        acted = child.state is TaskState.COMPLETED
        if acted:
            live.acts += 1
        return Gesture(await self._logged(second, child), child.state, acted=acted)

    @staticmethod
    def _unplanned(live: _Live, number: int) -> Gesture:
        live.refused += 1
        return Gesture(
            f"gesture {number}: its arguments are not a call ELA can plan",
            TaskState.DENIED,
            acted=False,
        )

    async def _output(self, child: Task) -> JsonMapping:
        """What the last result of a child that worked holds."""
        plan = await self._repository.plan(child.id)
        rows = await self._results.for_step(child.id, plan.steps[0].id)
        done = [row.output for row in rows if row.status is ExecutionStatus.SUCCEEDED]
        return done[-1] if done else {}

    async def _logged(self, number: int, child: Task) -> str:
        """What the model reads of a login (decision 12): **a list of the room's own, closed** —
        the state of the child, its code, where the page ended, with which status, and whether
        the password field was still there. **Never the sentence** of an end, which for every
        other gesture the room shows whole; a no of the user's is «denied», and nothing else."""
        lines = [f"gesture {number}: {child.state.value}"]
        if child.state is TaskState.DENIED:
            return lines[0]
        plan = await self._repository.plan(child.id)
        rows = await self._results.for_step(child.id, plan.steps[0].id)
        if child.state is not TaskState.COMPLETED:
            lines.extend(f"code: {code}" for code in await self._codes(child))
        said = rows[-1].output if rows else {}
        lines.extend(f"{key}: {said[key]}" for key in _LOGIN_SHOWN if key in said)
        return "\n".join(lines)

    async def _codes(self, child: Task) -> list[str]:
        """The codes of a login that did not complete, as the step's ``STEP_FAILED`` recorded them
        — the tool's own, or each failure of a verification that failed —; the code of the end of
        the task when its step never failed: a no, a stop. Codes, never sentences."""
        for event in reversed(await self._audit.read(task_id=child.id)):
            error = event.error
            if event.event_type is AuditEventType.STEP_FAILED and error is not None:
                found = error.details.get("failures")
                codes = [
                    str(one["code"])
                    for one in (found if isinstance(found, (list, tuple)) else ())
                    if isinstance(one, Mapping) and isinstance(one.get("code"), str)
                ]
                return codes or [error.code]
        ending = await self._engine.ending(child)
        return [ending.code] if ending is not None and ending.code else []

    # A gesture, as a child task ---------------------------------------------------------------

    async def _made(
        self,
        live: _Live,
        session: StepId,
        number: int,
        capability: CapabilityId,
        arguments: JsonMapping,
        *,
        conditions: tuple[str, ...] | None = None,
    ) -> Task | None:
        """The child of a gesture, created, planned and walked to its end — or ``None``."""
        child = await self._child(live, session, number, capability, arguments, conditions)
        return None if child is None else await self._walk(live, child)

    async def _child(
        self,
        live: _Live,
        session: StepId,
        number: int,
        capability: CapabilityId,
        arguments: JsonMapping,
        conditions: tuple[str, ...] | None = None,
    ) -> Task | None:
        site = arguments.get("site")
        where = site if isinstance(site, str) and site in live.sites else "a site outside it"
        child = await self._engine.create_child(
            live.task_id,
            key=gesture_key(number, session),
            goal=f"gesture {number} of the session of step {session}: {capability} on {where}",
        )
        # A gesture's number is the session's own count, so its child is always new: no retry
        # finds one half made in this room, and a room does not outlive its process.
        child = await self._engine.start_planning(child.id)
        plan = self._plan(live, session, number, child, capability, arguments, conditions)
        if plan is None:
            await self._engine.cancel(
                child.id, reason="the arguments of the gesture are not a call ELA can plan"
            )
            return None
        await self._engine.plan(child.id, plan)
        return await self._engine.queue(child.id, reason="planned by the guided session")

    def _plan(
        self,
        live: _Live,
        session: StepId,
        number: int,
        child: Task,
        capability: CapabilityId,
        arguments: JsonMapping,
        chosen: tuple[str, ...] | None = None,
    ) -> TaskPlan | None:
        assert self._verifiers is not None, "the room of the sessions has no verifiers: bind() it"
        spec = self._capabilities.get(capability)
        conditions = (
            tuple(sorted(self._verifiers.get(capability).conditions)) if chosen is None else chosen
        )
        plan_id = PlanId(uuid5(_NAMESPACE, f"{child.id}/gesture"))
        try:
            step = TaskStep(
                id=StepId(uuid5(_NAMESPACE, f"{plan_id}/0")),
                created_at=child.created_at,
                goal=f"{capability}, asked by the model of the session of step {session}",
                required_capabilities=(capability,),
                arguments={
                    **arguments,
                    "purpose": f"gesture {number} of the guided session of step {session}",
                },
                risk=spec.risk,
                expected_result=f"what {capability} answers, read back by the session",
                success_conditions=conditions,
                requires_authorization=spec.requires_authorization,
                within=live.sites,
            )
        except ValidationError:
            return None
        return TaskPlan(
            id=plan_id,
            created_at=child.created_at,
            task_id=child.id,
            goal=child.goal,
            steps=(step,),
            author=PlanAuthor(
                by=PlanAuthorKind.SESSION, session=session, model=live.budget.reservation.model
            ),
        )

    async def _walk(self, live: _Live, child: Task) -> Task:
        """Walk the child under the lock of ``run`` and wait for its end: a ``browser.act`` waits
        for the user's yes — given on the console, the phone or with the CLI — and the session
        waits with it. The check and the insert of the lock with nothing in between (rule of
        ``tests/architecture/test_travel_rules.py``)."""
        assert self._runner is not None, "the room of the sessions has no runner: bind() it"
        if child.id not in self._running:
            self._running.add(child.id)
            try:
                await self._runner.run(child.id)
            finally:
                self._running.discard(child.id)
        await self._ended(live, child.id)
        return await self._repository.get(child.id)

    async def _ended(self, live: _Live, task_id: TaskId) -> None:
        if (await self._repository.get(task_id)).state in TERMINAL_STATES:
            return
        ended = asyncio.ensure_future(_awaited(StopOfTask(self._engine.stop_signal(task_id), None)))
        closing = asyncio.ensure_future(live.closed.wait())
        try:
            await asyncio.wait((ended, closing), return_when=asyncio.FIRST_COMPLETED)
        finally:
            for waiting in (ended, closing):
                waiting.cancel()

    async def _said(self, number: int, child: Task) -> str:
        """What the session reads of a gesture: the result of the child, or why it ended."""
        if child.state is not TaskState.COMPLETED:
            ending = await self._engine.ending(child)
            why = child.state.value if ending is None else ending.reason
            return f"gesture {number}: {child.state.value} — {why}"
        plan = await self._repository.plan(child.id)
        rows = await self._results.for_step(child.id, plan.steps[0].id)
        done = [row.output for row in rows if row.status is ExecutionStatus.SUCCEEDED]
        return "\n".join([f"gesture {number}: {child.state.value}", *_lines(done[-1])])


_LOGIN_SHOWN: Final = (
    "ended_at",
    "ended_status",
    "_".join(("password", "field", "still", "there")),
)
"""What of a login's result the session reads, beside the state and the code (decision 12): where
the page ended, with which status, and whether the password field was still there."""

_SHOWN: Final = ("address", "status", "title", "gestures", "another_page", "text")
"""What of a gesture's result the session reads, in this order: the text last, since it is long.
``another_page`` is there since M13.4f (ADR 0064 §5): a page that opened another — which was
stopped — is said to whoever guides the session, by the origin alone."""


def _lines(output: JsonMapping) -> Iterable[str]:
    for key in _SHOWN:
        if key in output:
            yield f"{key}: {output[key]}"


async def _awaited(stop: StopOfTask) -> None:
    """The end of a gesture's task, read through the stop of one call: the engine raises it when
    the task ends, and nobody but the engine raises it (rule 58)."""
    await stop.stopped()


def _error(refused: BudgetRefusal) -> ErrorMetadata:
    return ErrorMetadata(code=refused.code.value, message=refused.reason, retryable=False)
