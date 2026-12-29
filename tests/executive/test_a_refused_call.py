"""A call the tool refused because its permission had expired (M14.1d, ADR 0091).

**The outcome is known: nothing left.** A call that spends has its reservation in the ``STARTED``
record, and until M14.1d a refusal left it open at its worst case until the month turned (M4.3b,
0.70 $ a session). The refusal now writes the row that closes it, as a stop does — ``CANCELLED``,
``tool.refused``, nothing sent — **before** the step fails, on the Core and for a node, and a crash
between the two is told apart from an interruption. The sentence says which clock said no.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid5

import pytest

from ela.domain import (
    AssignmentState,
    AuditEventType,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    Ledger,
    StepId,
    StepState,
    TaskId,
    TaskState,
)
from ela.executive import (
    DELIVERY_NAMESPACE,
    EXECUTION_INTERRUPTED,
    EXECUTION_STOPPED,
    NOT_REACHED,
    POINT,
    TOOL_REFUSED,
    Delivery,
    Envelope,
    RunOutcome,
)
from ela.executive.spending import SpendingGate
from ela.ports import STARTED_ID
from ela.testing.fakes import FakeClock, FakeExecutionResultStore
from tests.executive.support import OK, World
from tests.executive.test_spending_gate import BOUND, a_world, handed
from tests.permissions.support import ECHO

E = AuditEventType
CAP = Decimal(5)
CLOSED = Ledger(spent=Decimal(0), reserved=Decimal(0), open=0, unknown=0)
"""The month of a call that never left: nothing spent, nothing held."""


class Dying(FakeExecutionResultStore):
    """A store whose process dies at the write a test names: before the row, or right after it."""

    def __init__(self) -> None:
        super().__init__()
        self.dies: str | None = None

    async def add(self, result: ExecutionResult) -> None:
        if result.status is ExecutionStatus.CANCELLED and self.dies == "before":
            raise ConnectionError("the process died")
        await super().add(result)
        if result.status is ExecutionStatus.CANCELLED and self.dies == "after":
            raise ConnectionError("the process died")


def late(w: World) -> None:
    """The clock of the tool goes a day ahead of the decision's: it will refuse it."""
    w.tool(ECHO.id)._clock = FakeClock(w.now + timedelta(days=1))  # noqa: SLF001


async def month(w: World) -> Ledger:
    return (await SpendingGate(w.results, CAP).ledger(w.now))[1]


async def said(w: World, task: TaskId) -> list[tuple[str, str]]:
    """Why the steps of ``task`` failed, as the audit says it."""
    return [
        (event.error.code, event.error.message)
        for event in await w.events(task)
        if event.event_type is E.STEP_FAILED and event.error is not None
    ]


def the_row(row: ExecutionResult, started: ExecutionResult) -> None:
    """``row`` closes ``started`` and says that nothing left."""
    assert row.status is ExecutionStatus.CANCELLED
    assert row.error is not None and row.error.code == TOOL_REFUSED
    assert row.usage is not None and row.usage.sent is False and row.usage.cost is None
    assert (row.usage.input_tokens, row.usage.output_tokens) == (0, 0)
    assert row.metadata == {STARTED_ID: str(started.id), POINT: NOT_REACHED}
    same = ("task_id", "step_id", "tool_name", "device_id", "decision_id", "authorization_id")
    assert all(getattr(row, name) == getattr(started, name) for name in same)


# --------------------------------------------------------------------------------------
# On the Core
# --------------------------------------------------------------------------------------


async def test_a_refusal_on_the_core_closes_its_reservation_and_says_the_core_s_clock() -> None:
    """Criterion 4."""
    w = a_world(cap=CAP)
    late(w)
    task, step = await w.running(ECHO.id, conditions=(OK,))

    execution = await w.execute(task.id, step.id)

    started, row = await w.results.for_step(task.id, step.id)
    the_row(row, started)
    assert started.worst_case == BOUND
    assert await month(w) == CLOSED
    assert await w.step_state(task.id, step.id) is StepState.FAILED
    assert execution.result is None, "nothing ran: the row is the reservation's, not a run"
    assert E.TOOL_EXECUTED not in await w.event_types(task.id)
    assert w.tool(ECHO.id).calls == ()
    assert execution.decision is not None and execution.decision.expires_at is not None
    until = execution.decision.expires_at.isoformat()
    assert await said(w, task.id) == [
        (
            TOOL_REFUSED,
            f"the permission for this call, good until {until}, had expired by the Core's clock "
            "before fake-core.echo started: nothing was done",
        )
    ]


async def test_a_tool_that_spends_nothing_writes_no_row_and_says_the_same_sentence() -> None:
    w = a_world(cap=None, bound=None)
    late(w)
    task, step = await w.running(ECHO.id, conditions=(OK,))

    await w.execute(task.id, step.id)

    (only,) = await w.results.for_step(task.id, step.id)
    assert only.status is ExecutionStatus.STARTED, "as before M14.1d: nothing was reserved"
    ((code, message),) = await said(w, task.id)
    assert code == TOOL_REFUSED and "had expired by the Core's clock" in message


async def test_the_task_fails_with_the_sentence_and_the_month_is_as_it_was() -> None:
    """What the user reads of it: the reason of the task (ADR 0055)."""
    w = a_world(cap=CAP)
    late(w)
    task, _ = await w.queued(ECHO.id, conditions=(OK,))

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.FAILED
    assert "had expired by the Core's clock" in (run.reason or "")
    assert await month(w) == CLOSED


async def test_a_task_that_ended_meanwhile_closes_its_step_and_its_reservation() -> None:
    """The «ferma» arrives while the tool refuses: the step is ``CANCELLED``, and the row is
    there."""
    w = a_world(cap=CAP)
    late(w)
    task, step = await w.running(ECHO.id, conditions=(OK,))
    tool, refusing = w.tool(ECHO.id), w.tool(ECHO.id).execute

    async def stopped_while_it_refuses(*args: Any, **given: Any) -> ExecutionResult:
        await w.engine.cancel(task.id, reason="ferma")
        return await refusing(*args, **given)

    tool.execute = stopped_while_it_refuses  # type: ignore[method-assign]

    await w.execute(task.id, step.id)

    assert await w.step_state(task.id, step.id) is StepState.CANCELLED
    assert await month(w) == CLOSED


# --------------------------------------------------------------------------------------
# On the Core, with a crash between the two writes
# --------------------------------------------------------------------------------------


async def refused_and_dead(when: str) -> tuple[World, TaskId, StepId]:
    """A call the tool refused, in a process that died ``when``: before the row that closes the
    reservation, or after it and before the step failed. The process that comes back has a clock of
    its own, and its tool would act."""
    store = Dying()
    w = a_world(cap=CAP, results=store)
    tool = w.tool(ECHO.id)
    right = tool._clock  # noqa: SLF001
    late(w)
    task, step = await w.running(ECHO.id, conditions=(OK,))
    store.dies = when
    with pytest.raises(ConnectionError):
        await w.execute(task.id, step.id)
    store.dies = None
    tool._clock = right  # noqa: SLF001
    assert await w.step_state(task.id, step.id) is StepState.RUNNING
    return w, task.id, step.id


async def test_a_crash_after_the_row_closes_as_a_refusal_and_runs_nothing() -> None:
    w, task, step = await refused_and_dead("after")

    await w.execute(task, step)

    assert await w.step_state(task, step) is StepState.FAILED
    ((code, message),) = await said(w, task)
    assert code == TOOL_REFUSED and "had expired by the Core's clock" in message
    assert E.TOOL_EXECUTED not in await w.event_types(task), "no tool ran, and none is written"
    assert w.tool(ECHO.id).calls == ()
    assert await month(w) == CLOSED
    assert len(await w.results.for_step(task, step)) == 2


async def test_a_crash_before_the_row_is_an_interruption_as_it_was() -> None:
    """It is true: nothing written says that the tool refused, and the month holds the worst
    case."""
    w, task, step = await refused_and_dead("before")

    await w.execute(task, step)

    ((code, _),) = await said(w, task)
    assert code == EXECUTION_INTERRUPTED
    assert (await month(w)).reserved == BOUND.amount
    assert w.tool(ECHO.id).calls == ()


async def test_a_crash_after_a_stop_before_the_point_is_a_run_as_it_was() -> None:
    """The row of a refusal has the form of a stop before the point (ADR 0054 §4), and only the
    refusal's is no run: the stop's still gets its ``TOOL_EXECUTED`` when the step is resumed."""
    w, task, step = await refused_and_dead("before")
    (started,) = await w.results.for_step(task, step)
    stopped = started.model_copy(
        update={
            "id": ExecutionId(uuid5(DELIVERY_NAMESPACE, "a stop")),
            "status": ExecutionStatus.CANCELLED,
            "worst_case": None,
            "error": ErrorMetadata(code=EXECUTION_STOPPED, message="stopped before it acted"),
            "metadata": {STARTED_ID: str(started.id), POINT: NOT_REACHED},
        }
    )
    await w.results.add(stopped)

    await w.execute(task, step)

    assert E.TOOL_EXECUTED in await w.event_types(task)
    ((code, _),) = await said(w, task)
    assert code == EXECUTION_STOPPED


async def test_a_row_of_a_task_that_ended_is_closed_at_the_start() -> None:
    w, task, step = await refused_and_dead("after")
    await w.engine.cancel(task, reason="ferma")

    await w.executor.close_every_open_step()

    assert await w.step_state(task, step) is StepState.CANCELLED
    assert E.TOOL_EXECUTED not in await w.event_types(task)
    assert await month(w) == CLOSED


# --------------------------------------------------------------------------------------
# From a node
# --------------------------------------------------------------------------------------

REFUSED = Envelope(form=Delivery.REFUSED)


async def taken() -> tuple[World, Any, Any, Any, ExecutionResult]:
    w = a_world(cap=CAP)
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    (started,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    return w, step, remote, assignment, started


async def test_a_refusal_of_a_node_closes_its_reservation_and_names_the_node() -> None:
    """Criterion 4, from a node: no field of the envelope is new, and the Core knows the reason —
    only an expired decision is refused there."""
    w, step, remote, assignment, started = await taken()

    delivered = await w.executor.deliver(assignment.id, remote.id, REFUSED)

    _, row = await w.results.for_step(assignment.task_id, step.id)
    the_row(row, started)
    assert row.id == uuid5(DELIVERY_NAMESPACE, str(assignment.id))
    assert await month(w) == CLOSED
    assert delivered.step_state is StepState.FAILED
    assert delivered.assignment.state is AssignmentState.DELIVERED
    assert E.TOOL_EXECUTED not in await w.event_types(assignment.task_id)
    until = assignment.decision.expires_at.isoformat()
    assert await said(w, assignment.task_id) == [
        (
            TOOL_REFUSED,
            f"the permission for this call, good until {until}, had expired by the clock of node "
            f"{remote.id} before fake-core.echo started: nothing was done",
        )
    ]


async def test_a_refusal_of_a_node_that_spends_nothing_writes_no_row() -> None:
    w = a_world(cap=None, bound=None)
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    await w.executor.deliver(assignment.id, remote.id, REFUSED)  # type: ignore[attr-defined]

    (only,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert only.status is ExecutionStatus.STARTED
    ((_, message),) = await said(w, assignment.task_id)  # type: ignore[attr-defined]
    assert f"by the clock of node {remote.id}" in message  # type: ignore[attr-defined]


async def test_the_same_refusal_twice_writes_one_row() -> None:
    w, step, remote, assignment, _ = await taken()

    await w.executor.deliver(assignment.id, remote.id, REFUSED)
    again = await w.executor.deliver(assignment.id, remote.id, REFUSED)

    assert again.step_state is StepState.FAILED
    assert len(await w.results.for_step(assignment.task_id, step.id)) == 2
    assert len(await said(w, assignment.task_id)) == 1


async def dead_after_the_row() -> tuple[World, Any, Any, Any]:
    """The Core died between the row of a node's refusal and the end of its step."""
    w, step, remote, assignment, _ = await taken()
    failing = w.engine.fail_step

    async def dies(*args: Any, **given: Any) -> Any:
        raise ConnectionError("the process died")

    w.engine.fail_step = dies  # type: ignore[method-assign]
    with pytest.raises(ConnectionError):
        await w.executor.deliver(assignment.id, remote.id, REFUSED)
    w.engine.fail_step = failing  # type: ignore[method-assign]
    assert len(await w.results.for_step(assignment.task_id, step.id)) == 2
    assert await w.step_state(assignment.task_id, step.id) is StepState.RUNNING
    return w, step, remote, assignment


async def test_a_node_that_comes_back_after_the_crash_ends_what_was_begun() -> None:
    w, step, remote, assignment = await dead_after_the_row()

    delivered = await w.executor.deliver(assignment.id, remote.id, REFUSED)

    assert delivered.assignment.state is AssignmentState.DELIVERED
    assert delivered.step_state is StepState.FAILED
    assert len(await w.results.for_step(assignment.task_id, step.id)) == 2
    assert await month(w) == CLOSED


async def test_a_node_that_never_comes_back_leaves_a_refusal_and_not_an_interruption() -> None:
    w, step, remote, assignment = await dead_after_the_row()
    w.clock.advance(timedelta(seconds=121))
    await w.alive()

    run = await w.runner.run(assignment.task_id)

    assert run.outcome is RunOutcome.FAILED
    ((code, message),) = await said(w, assignment.task_id)
    assert code == TOOL_REFUSED and f"by the clock of node {remote.id}" in message
    assert E.TOOL_EXECUTED not in await w.event_types(assignment.task_id)
    assert (await w.task(assignment.task_id)).state is TaskState.FAILED
    assert await month(w) == CLOSED
