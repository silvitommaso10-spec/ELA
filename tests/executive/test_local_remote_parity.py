"""The same plan leaves the same trail here and on a node (M12.2, criterion 5; dec. A).

The defect of two paths is the one ADR 0031 was written about: two roads that should say the same
thing and drift in silence. M12.2 guards against it by sharing everything except the transport —
the second half of a call has one implementation — and by **measuring it**: the audit of a plan run
in this process and the audit of the same plan run on a node are compared, event type by event type.

They are equal, with no exceptions to list, and that is a property of the design rather than a
coincidence: the claim writes no audit event (the STARTED record lives in the result store) and
``STEP_RELEASED`` appears only when an assignment expires, which here none does.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ela.api.schemas import WorkResultIn
from ela.domain import AuditEventType, ExecutionStatus, PrivacyLevel, StepState
from ela.executive import Delivery, Envelope, RunOutcome
from ela.node import envelope_of
from ela.node.client import Reply
from ela.ports import NODE_NUMBERS, QUESTION, QUESTIONS, SLOWEST_QUESTION_MS, StopPoint
from ela.testing.fakes import FakeClock, FakeTool
from ela.tools import ToolRegistry
from tests.executive.support import World, world
from tests.node.support import world as node_world
from tests.permissions.support import ECHO

E = AuditEventType


async def here() -> list[AuditEventType]:
    """The plan walked in this process, as every plan was walked before M12.2."""
    w = world()
    task, _ = await w.queued(ECHO.id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.COMPLETED
    return await w.event_types(task.id)


async def there() -> list[AuditEventType]:
    """The same plan, on a node that is not this machine: assigned, claimed, delivered, closed."""
    w = world()
    remote = await w.remote()
    task, (step,) = await w.queued(ECHO.id, max_privacy=PrivacyLevel.TRUSTED)

    assigned = await w.runner.run(task.id)
    assert assigned.outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, step.id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)
    delivered = await w.executor.deliver(
        stand.assignment.id,
        remote.id,
        Envelope(
            form=Delivery.RESULT,
            status=ExecutionStatus.SUCCEEDED,
            output={"ok": True},
            duration_ms=7,
            node={"finished_at": "2026-09-11T08:00:02Z"},
        ),
    )
    assert delivered.step_state is StepState.COMPLETED
    closed = await w.runner.run(task.id)
    assert closed.outcome is RunOutcome.COMPLETED
    return await w.event_types(task.id)


async def test_the_same_plan_leaves_the_same_trail_here_and_there() -> None:
    """The measurement dec. A promised. A divergence in the second half — a ``TOOL_EXECUTED`` with
    the ``recovered`` mark, a missing ``EXECUTION_VERIFIED``, an extra event of the transport —
    fails here, which is the only place that would notice it."""
    assert await there() == await here()


async def test_the_trail_of_a_remote_run_still_names_the_node_that_ran_it() -> None:
    """Equal sequences are not identical events: what changes is the node, and it must change.

    A trail that named this machine for work done elsewhere would be the worst of both — the same
    shape and a false fact — so the parity above is about the *shape*, and this is about the fact.
    """
    w = world()
    remote = await w.remote()
    task, (step,) = await w.queued(ECHO.id, max_privacy=PrivacyLevel.TRUSTED)
    await w.runner.run(task.id)
    stand = await w.assignments.standing(task.id, step.id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)
    await w.executor.deliver(
        stand.assignment.id,
        remote.id,
        Envelope(form=Delivery.RESULT, status=ExecutionStatus.SUCCEEDED, output={"ok": True}),
    )

    executed = [e for e in await w.events(task.id) if e.event_type is E.TOOL_EXECUTED][-1]

    assert executed.device_id == remote.id
    assert executed.payload["device"] == str(remote.id)
    (result,) = await w.results.for_step(task.id, step.id)
    assert result.device_id == remote.id


# ----------------------------------------------------------------------------------------
# A tool that asks: what is the same here and there, and what only a node has (M13.11, 354)
# ----------------------------------------------------------------------------------------

POINT = StopPoint(here="the point", on_a_node=QUESTION)
SAID = {"status": 200}
"""What the tool itself produces, on whichever machine it runs."""


def asking(w: World) -> World:
    """The echo of this world as a tool that asks, with the numbers such a tool declares."""
    tool = w.fake_tools[ECHO.id]
    tool.stop_point = POINT
    tool.audit_numbers = frozenset({"status", "stopped_at", *NODE_NUMBERS})
    tool.output = SAID
    return w


async def executed(w: World, task_id: Any) -> Mapping[str, Any]:
    (event,) = [e for e in await w.events(task_id) if e.event_type is E.TOOL_EXECUTED]
    return event.payload


async def test_a_tool_that_asks_says_the_same_here_and_there_but_for_the_numbers_of_the_questions(
    tmp_path: Path,
) -> None:
    """**The parity, said openly** (354; ADR 0080 §2). The same tool, run here by the Core and on a
    node by the node's own code, delivered through the shape of the API.

    **The same**: the events, the keys of ``TOOL_EXECUTED``, what the tool said, and every number
    it declares — one it did not produce is ``None`` on both sides.

    **Only a node's**: how many questions it asked the Core and the slowest. On the Core nobody asks
    and nobody measures, so there the two keys **are not**: not in the result, not among the numbers
    of the audit, neither ``None`` nor zero."""
    here_ = asking(world())
    task, (step,) = await here_.queued(ECHO.id)
    assert (await here_.runner.run(task.id)).outcome is RunOutcome.COMPLETED
    on_the_core = await executed(here_, task.id)
    (result,) = await here_.results.for_step(task.id, step.id)
    events = await here_.event_types(task.id)

    there_ = asking(world())
    remote = await there_.remote()
    task, (step,) = await there_.queued(ECHO.id, max_privacy=PrivacyLevel.TRUSTED)
    assert (await there_.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await there_.assignments.standing(task.id, step.id)
    assert stand.assignment is not None
    taken = await there_.executor.begin(stand.assignment.id, remote.id)
    built = node_world(tmp_path, FakeClock(there_.clock.now()))
    tool = FakeTool(ECHO.id, built.clock, built.ids, output=SAID, stop_point=POINT)

    async def ask() -> Reply:
        return Reply(200, {"stopped": False})

    envelope = await envelope_of(
        replace(built, tools=ToolRegistry((tool,))),
        {
            "assignment_id": str(taken.assignment.id),
            "capability_id": str(ECHO.id),
            "decision": taken.assignment.decision.model_dump(mode="json"),
            "arguments": dict(taken.arguments),
        },
        ask=ask,
    )
    sent = WorkResultIn.model_validate({"assignment_id": taken.assignment.id, **envelope})
    await there_.executor.deliver(taken.assignment.id, remote.id, sent.envelope())
    assert (await there_.runner.run(task.id)).outcome is RunOutcome.COMPLETED
    on_the_node = await executed(there_, task.id)
    (carried,) = await there_.results.for_step(task.id, step.id)

    # The same.
    assert await there_.event_types(task.id) == events
    assert set(on_the_node) == set(on_the_core)
    assert on_the_core["numbers"] == {"status": 200, "stopped_at": None}
    assert {k: v for k, v in on_the_node["numbers"].items() if k not in NODE_NUMBERS} == dict(
        on_the_core["numbers"]
    )
    assert {k: v for k, v in carried.output.items() if k not in NODE_NUMBERS} == dict(result.output)
    # Only a node's.
    assert NODE_NUMBERS & set(on_the_core["numbers"]) == set()
    assert NODE_NUMBERS & set(result.output) == set()
    assert on_the_node["numbers"][QUESTIONS] == carried.output[QUESTIONS] == 1
    assert on_the_node["numbers"][SLOWEST_QUESTION_MS] == carried.output[SLOWEST_QUESTION_MS] >= 0
