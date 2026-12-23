"""The three instants of a call that runs on another machine (M12.2, ADR 0038 §2, §4, §12).

What the Core writes when a node takes the work, what it builds from the envelope the node brings
back, and what it refuses on the way. On the fakes and without a route: the HTTP of it is
``tests/api/test_nodes_work.py``, and whether a node can play the whole protocol is
``tests/conformance``.

The envelope is the point of most of these: the node says what its tool said, and **everything that
places the run in the chain of §32 is the Core's** — the id, the instant, the stamp of the call. A
result arriving whole from outside would put the order of the audit in another machine's clock.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID, uuid5

import pytest

from ela.domain import (
    AssignmentState,
    AuditEventType,
    ErrorMetadata,
    ExecutionId,
    ExecutionStatus,
    PrivacyLevel,
    StepState,
    TaskStep,
)
from ela.executive import (
    DELIVERY_NAMESPACE,
    EXECUTION_STOPPED,
    NOT_REACHED,
    POINT,
    TOOL_EXCEPTION,
    TOOL_REFUSED,
    AssignmentVoidError,
    Delivery,
    DeliveryConflictError,
    Envelope,
    ExecutorError,
    RunOutcome,
    WorkNotYoursError,
    WorkRejection,
    check_envelope,
)
from ela.infrastructure.persistence.mappers import assignment_values
from ela.ports import (
    NODE_NUMBERS,
    NODE_UNANSWERED,
    QUESTION,
    QUESTIONS,
    SLOWEST_QUESTION_MS,
    AssignmentExpiredError,
    AssignmentHeldElsewhereError,
    StopPoint,
)
from tests.executive.support import OK, World, world
from tests.permissions.support import ECHO

E = AuditEventType
INSTANT = timedelta(microseconds=1)
NODE_INSTANTS = {"started_at": "2026-09-11T08:00:00Z", "finished_at": "2026-09-11T08:00:02Z"}
"""The node's own instants, an hour behind the Core's clock: reported data, never the chain's."""


async def handed(
    w: World, *, conditions: tuple[str, ...] = (OK,)
) -> tuple[TaskStep, object, object]:
    """A step of an EXECUTING task handed to a node that is not this machine."""
    remote = await w.remote()
    task, (step,) = await w.queued(ECHO.id, conditions=conditions, max_privacy=PrivacyLevel.TRUSTED)
    run = await w.runner.run(task.id)
    assert run.outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, step.id)
    assert stand.assignment is not None
    return step, remote, stand.assignment


def answered(**update: object) -> Envelope:
    """What a node brings back when its tool answered: the node's half, and nothing else."""
    fields: dict[str, object] = {
        "form": Delivery.RESULT,
        "status": ExecutionStatus.SUCCEEDED,
        "output": {"ok": True},
        "duration_ms": 12,
        "node": NODE_INSTANTS,
    }
    return Envelope(**{**fields, **update})  # type: ignore[arg-type]


# ----------------------------------------------------------------------------------------
# The claim: what the Core writes when a node takes the work (D14)
# ----------------------------------------------------------------------------------------


async def test_the_started_record_is_born_when_the_node_claims() -> None:
    """Criterion 9. Until a node takes the work nothing can have acted, so the STARTED record of a
    tool that cannot be repeated is written **at the claim** and not in ``run``: an offer nobody
    claimed leaves the step releasable, whatever its tool."""
    w = world()
    w.tool(ECHO.id).idempotent = False
    step, remote, assignment = await handed(w)
    task_id = assignment.task_id  # type: ignore[attr-defined]
    assert await w.results.for_step(task_id, step.id) == ()

    claimed = await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    (record,) = await w.results.for_step(task_id, step.id)
    assert record.status is ExecutionStatus.STARTED
    assert record.device_id == remote.id  # type: ignore[attr-defined]
    assert record.authorization_id is None
    assert claimed.assignment.state is AssignmentState.CLAIMED
    assert claimed.tool_name == w.tool(ECHO.id).name
    assert claimed.arguments == step.arguments  # the plan's, never the node's


async def test_a_repeatable_tool_leaves_nothing_behind_at_the_claim() -> None:
    """``core.echo`` can be run again, so there is nothing for a STARTED record to protect: at the
    expiry such a step is released and placed again (dec. F)."""
    w = world()
    step, remote, assignment = await handed(w)

    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    assert await w.results.for_step(assignment.task_id, step.id) == ()  # type: ignore[attr-defined]


async def test_work_another_node_claims_is_refused_and_nothing_is_written() -> None:
    w = world()
    step, remote, assignment = await handed(w)
    other = await w.remote("phone")
    before = len(await w.events())

    with pytest.raises(AssignmentHeldElsewhereError):
        await w.executor.begin(assignment.id, other.id)  # type: ignore[attr-defined]

    assert len(await w.events()) == before
    assert await w.results.for_step(assignment.task_id, step.id) == ()  # type: ignore[attr-defined]


# ----------------------------------------------------------------------------------------
# The delivery: the result the Core mints (dec. B)
# ----------------------------------------------------------------------------------------


async def test_a_node_an_hour_behind_does_not_reorder_the_chain() -> None:
    """Criterion 8. ``created_at`` is the Core's, at the instant of the gate; the node's instants
    travel in ``metadata["node"]`` as reported data. With the node's clock, ``TOOL_EXECUTED`` would
    be born before the ``PERMISSION_DECIDED`` that allowed it, and the order of §32 would come from
    outside."""
    w = world()
    step, remote, assignment = await handed(w)
    task_id = assignment.task_id  # type: ignore[attr-defined]
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    delivered = await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    (result,) = await w.results.for_step(task_id, step.id)
    assert result.id == ExecutionId(uuid5(DELIVERY_NAMESPACE, str(assignment.id)))  # type: ignore[attr-defined]
    assert result.created_at == w.now
    assert result.metadata["node"] == NODE_INSTANTS
    assert result.duration_ms == 12  # reported: the Core could only measure the network
    assert result.device_id == remote.id  # type: ignore[attr-defined]
    assert result.decision_id == assignment.decision.id  # type: ignore[attr-defined]
    assert result.tool_name == w.tool(ECHO.id).name
    types = await w.event_types(task_id)
    assert types.index(E.PERMISSION_DECIDED) < types.index(E.TOOL_EXECUTED)
    executed = [e for e in await w.events(task_id) if e.event_type is E.TOOL_EXECUTED][-1]
    assert executed.created_at == result.created_at
    assert delivered.step_state is StepState.COMPLETED
    assert delivered.assignment.state is AssignmentState.DELIVERED


async def test_the_second_half_of_a_remote_call_writes_what_a_local_one_writes() -> None:
    """The one implementation of the second half, seen from the trail: audit, verification, close.

    The parity with ``local`` is asserted in full by ``test_local_remote_parity.py``; what this one
    fixes is that the delivery goes through the **same** method, so a ``recovered`` mark — which a
    resume would add — never appears on a first delivery.
    """
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    types = await w.event_types(assignment.task_id)  # type: ignore[attr-defined]
    assert types[-3:] == [E.TOOL_EXECUTED, E.EXECUTION_VERIFIED, E.STEP_COMPLETED]
    for event in await w.events(assignment.task_id):  # type: ignore[attr-defined]
        assert "recovered" not in event.payload


async def test_an_exception_on_the_node_becomes_a_failed_result_the_core_mints() -> None:
    """The form ``_run_tool`` gives an exception here too: a FAILED result whose error names the
    type and never the message (§57)."""
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    delivered = await w.executor.deliver(  # type: ignore[attr-defined]
        assignment.id, remote.id, Envelope(form=Delivery.EXCEPTION, exception="TimeoutError")
    )

    (result,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert result.status is ExecutionStatus.FAILED
    assert result.error is not None
    assert (result.error.code, result.error.message) == (TOOL_EXCEPTION, "TimeoutError")
    assert delivered.step_state is StepState.FAILED


async def test_a_tool_that_refused_the_decision_there_fails_the_step_here() -> None:
    """The node's clock found the decision expired: no result is stored, as in this process, and
    the step fails with ``tool.refused``. The assignment is marked after, so *delivered* implies
    the step is closed."""
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    delivered = await w.executor.deliver(  # type: ignore[attr-defined]
        assignment.id, remote.id, Envelope(form=Delivery.REFUSED)
    )

    assert await w.results.for_step(assignment.task_id, step.id) == ()  # type: ignore[attr-defined]
    assert delivered.step_state is StepState.FAILED
    assert delivered.assignment.state is AssignmentState.DELIVERED
    failed = [e for e in await w.events(assignment.task_id) if e.event_type is E.STEP_FAILED]  # type: ignore[attr-defined]
    assert failed[-1].error is not None and failed[-1].error.code == TOOL_REFUSED


async def test_the_outcome_of_a_tool_that_cannot_be_repeated_names_its_started_record() -> None:
    """The two rows of one run are one run (ADR 0021 §1): the outcome carries the id of the STARTED
    record the claim wrote, so a resume can tell "it was started and came back" from two runs."""
    w = world()
    w.tool(ECHO.id).idempotent = False
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    (record,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]

    await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    settled = [
        one
        for one in await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
        if one.status is not ExecutionStatus.STARTED
    ]
    assert [one.metadata["started_id"] for one in settled] == [str(record.id)]


SECRET = "SECRET-BODY, che è contenuto dell'utente e non un dato del protocollo"
"""The shape of ``SECRET_ARGS`` (``tests/executive/test_executor_recovery.py``): a string that must
appear in the plan and nowhere else."""


async def test_the_assignment_never_carries_the_arguments_of_the_step() -> None:
    """Criterion 24. The assignment carries the **call**, not the content of the call.

    ``(decision, step.arguments)`` *is* the call (M12.1, D1): the plan is immutable, so the
    arguments are read by reference when the node takes the work, and copying them would add a place
    where the user's content lives (§57) without adding a fact. Asserted twice: the string is in no
    field of the entity, and in no **column** the mapper writes — the JSON one of the decision too.

    **The limit, declared:** this proves the assignments row and nothing else. What the node is told
    is the order, and the order does carry the arguments — that is its purpose, and its own defence
    is rule 51 plus the identity the composer compares.
    """
    w = world()
    remote = await w.remote()
    task, step = await w.running(ECHO.id, arguments={"message": SECRET})
    placement = await w.placement(
        task.id, step.id, device_id=remote.id, max_privacy=PrivacyLevel.TRUSTED
    )

    execution = await w.executor.execute(task.id, step.id, placement=placement)

    assignment = execution.assignment
    assert assignment is not None
    assert SECRET in str(step.arguments)  # the precondition: the plan has it
    assert SECRET not in str(assignment.model_dump(mode="json"))
    assert SECRET not in str(assignment_values(assignment))  # no column, the JSON one included
    # and the pair the executor would hand a tool is the pair the node is given
    claimed = await w.executor.begin(assignment.id, remote.id)
    assert claimed.arguments == step.arguments
    assert assignment.decision == execution.decision


# ----------------------------------------------------------------------------------------
# Finishing what a node left behind (ADR 0038 §2)
# ----------------------------------------------------------------------------------------


async def test_finishing_a_step_of_a_task_that_closed_withdraws_the_offer_and_closes_it() -> None:
    """Until M6.3c ``finish`` refused a task that had ended. Now it closes the step it left open:
    here an offer nobody took, which is withdrawn, and the step is ``CANCELLED`` (ADR 0054 §9)."""
    w = world()
    step, _, assignment = await handed(w)
    await w.engine.cancel(assignment.task_id, reason="basta")  # type: ignore[attr-defined]

    await w.executor.finish(assignment.task_id, step.id)  # type: ignore[attr-defined]

    assert await w.step_state(assignment.task_id, step.id) is StepState.CANCELLED  # type: ignore[attr-defined]
    (offer,) = await w.assignments._store.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert offer.state is AssignmentState.WITHDRAWN


async def test_finishing_a_step_nothing_ran_on_is_refused() -> None:
    """Nothing in the store means nobody can have acted: that step was to be **released**, and
    finishing it would invent an outcome. The runner never asks — ``lapse`` releases it — so this is
    the guard on a caller that would."""
    w = world()
    step, _, assignment = await handed(w)

    with pytest.raises(ExecutorError, match="released and not finished"):
        await w.executor.finish(assignment.task_id, step.id)  # type: ignore[attr-defined]


# ----------------------------------------------------------------------------------------
# The gate: the four refusals of the way of the work (ADR 0038 §12)
# ----------------------------------------------------------------------------------------


async def rejections(w: World) -> list[dict[str, object]]:
    return [dict(e.payload) for e in await w.events() if e.event_type is E.DEVICE_REJECTED]


async def test_work_the_core_never_minted_is_not_assigned_and_says_so() -> None:
    w = world()
    _, remote, _ = await handed(w)
    unknown = UUID("00000000-0000-4000-8000-0000000009ff")

    with pytest.raises(WorkNotYoursError):
        await w.executor.deliver(unknown, remote.id, answered())  # type: ignore[arg-type,attr-defined]

    (refusal,) = await rejections(w)
    assert refusal["reason"] == WorkRejection.NOT_ASSIGNED.value
    assert refusal["assignment_known"] is False


async def test_work_of_another_node_gets_the_same_answer_and_another_payload() -> None:
    """Criterion 16: one answer for both — a node is told nothing about other nodes' work — and two
    different reasons in the audit, because the two facts are different."""
    w = world()
    _, _, assignment = await handed(w)
    other = await w.remote("phone")

    with pytest.raises(WorkNotYoursError):
        await w.executor.deliver(assignment.id, other.id, answered())  # type: ignore[attr-defined]

    (refusal,) = await rejections(w)
    assert refusal["reason"] == WorkRejection.NOT_ASSIGNED.value
    assert refusal["assignment_known"] is True


async def test_work_not_taken_cannot_be_delivered() -> None:
    w = world()
    _, remote, assignment = await handed(w)  # offered, never claimed

    with pytest.raises(WorkNotYoursError):
        await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    assert (await rejections(w))[0]["reason"] == WorkRejection.NOT_ASSIGNED.value


async def test_the_three_ways_work_is_not_yours_are_told_one_thing() -> None:
    """Unknown, another node's, no longer taken: **one** error with one message.

    A node that could tell them apart could map which assignments exist for the others — the reason
    ADR 0023 §7 answers ``401`` and not ``404`` to a path that does not exist. The audit keeps the
    difference, where the user reads and nodes do not.
    """
    w = world()
    _, remote, assignment = await handed(w)  # offered, and so not deliverable
    other = await w.remote("phone")
    said: list[str] = []

    for when, who in (
        (UUID("00000000-0000-4000-8000-0000000009ff"), remote.id),  # type: ignore[attr-defined]
        (assignment.id, other.id),  # type: ignore[attr-defined]
        (assignment.id, remote.id),  # type: ignore[attr-defined]
    ):
        with pytest.raises(WorkNotYoursError) as caught:
            await w.executor.deliver(when, who, answered())  # type: ignore[arg-type]
        said.append(str(caught.value).replace(str(when), "<id>"))

    assert len(set(said)) == 1, said
    assert [one["assignment_known"] for one in await rejections(w)] == [False, True, True]


async def test_a_late_delivery_is_refused_and_the_audit_keeps_what_it_reported() -> None:
    """Accepting it would make the expiry of D6 a fact that depends on who passed by. What the node
    reports is kept as its **word** — the status, never the output — because for a tool that cannot
    be repeated it is the only thing that resolves "whether it acted"."""
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    w.clock.advance(assignment.expires_at - w.now)  # type: ignore[attr-defined]

    with pytest.raises(AssignmentExpiredError):
        await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    (refusal,) = await rejections(w)
    assert refusal["reason"] == WorkRejection.LATE.value
    assert refusal["reported_status"] == ExecutionStatus.SUCCEEDED.value
    assert "ok" not in str(refusal)
    assert await w.step_state(assignment.task_id, step.id) is StepState.RUNNING  # type: ignore[attr-defined]


async def test_a_delivery_for_a_task_that_closed_after_the_claim_closes_the_step() -> None:
    """The envelope was the point of no return: a task stopped after the node took the work still
    takes its delivery, and the step closes as a normal one, with the result written (M6.3c, ADR
    0054 §9). Until M6.3c this was ``task_closed``, and the node's effect was written nowhere."""
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    await w.engine.cancel(assignment.task_id, reason="the user changed their mind")  # type: ignore[attr-defined]

    delivered = await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    assert delivered.step_state is StepState.COMPLETED
    (result,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert result.status is ExecutionStatus.SUCCEEDED
    assert await rejections(w) == []


async def test_a_delivery_for_a_step_no_longer_running_is_void() -> None:
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    await w.engine.cancel(assignment.task_id, reason="the user changed their mind")  # type: ignore[attr-defined]
    await w.engine.stop_step(assignment.task_id, step.id, reason="closed by somebody else")  # type: ignore[attr-defined]

    with pytest.raises(AssignmentVoidError):
        await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    (refusal,) = await rejections(w)
    assert refusal["reason"] == WorkRejection.TASK_CLOSED.value
    assert refusal["reported_status"] == ExecutionStatus.SUCCEEDED.value


async def test_the_same_envelope_twice_is_the_same_answer_and_no_second_row() -> None:
    """A network that retries is not an action (ADR 0016 §6): the same bytes give the same answer,
    one stored result, and not one new event."""
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    first = await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]
    events = len(await w.events())

    again = await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]

    assert again.step_state is first.step_state
    assert again.execution is None  # there was nothing left to complete
    assert len(await w.results.for_step(assignment.task_id, step.id)) == 1  # type: ignore[attr-defined]
    assert len(await w.events()) == events


async def test_a_second_envelope_is_a_conflict_and_the_first_one_stands() -> None:
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    await w.executor.deliver(assignment.id, remote.id, answered())  # type: ignore[attr-defined]
    stored = (await w.results.for_step(assignment.task_id, step.id))[0]  # type: ignore[attr-defined]

    with pytest.raises(DeliveryConflictError):
        await w.executor.deliver(  # type: ignore[attr-defined]
            assignment.id, remote.id, answered(output={"ok": False})
        )

    assert (await w.results.for_step(assignment.task_id, step.id))[0] == stored  # type: ignore[attr-defined]
    (refusal,) = await rejections(w)
    assert refusal["reason"] == WorkRejection.DELIVERY_CONFLICT.value
    assert stored.id is not None and "digest" not in str(refusal)


# ----------------------------------------------------------------------------------------
# What a coherent envelope looks like (ADR 0038 §4)
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "envelope",
    [
        Envelope(form=Delivery.RESULT),
        Envelope(form=Delivery.RESULT, status=ExecutionStatus.STARTED),
        Envelope(form=Delivery.REFUSED, status=ExecutionStatus.SUCCEEDED),
        Envelope(form=Delivery.EXCEPTION),
        Envelope(form=Delivery.EXCEPTION, exception="not an identifier"),
        Envelope(form=Delivery.RESULT, status=ExecutionStatus.FAILED, exception="TimeoutError"),
        Envelope(form=Delivery.REFUSED, output={"ok": True}),
    ],
    ids=[
        "no-status",
        "a-status-no-tool-produces",
        "a-refusal-with-a-status",
        "an-exception-with-no-name",
        "a-name-that-is-not-one",
        "a-result-with-an-exception",
        "a-refusal-that-produced-something",
    ],
)
def test_an_envelope_that_tells_two_stories_is_refused(envelope: Envelope) -> None:
    """A ``ValueError`` here is a ``422`` at the route: the form says which fields mean anything,
    and ELA does not choose between two readings of one message (§33)."""
    with pytest.raises(ValueError):
        check_envelope(envelope)


def test_the_digest_is_of_the_whole_envelope_and_not_of_its_order() -> None:
    """What tells a retry from a second claim: the same envelope however its JSON arrived, and a
    different one as soon as any field differs."""
    assert answered().digest == answered().digest
    assert answered().digest != answered(output={"ok": False}).digest
    assert answered().digest != answered(duration_ms=13).digest
    assert (
        Envelope(form=Delivery.REFUSED).digest
        != Envelope(form=Delivery.EXCEPTION, exception="E").digest
    )


async def test_what_a_node_says_was_killed_enters_the_audit_of_the_step() -> None:
    """M13.11, ADR 0075 §7: the names and how many, from the envelope, in ``TOOL_EXECUTED`` — the
    audit of the step that made the opening."""
    from ela.ports import KILLED

    w = world()
    _, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    await w.executor.deliver(
        assignment.id,  # type: ignore[attr-defined]
        remote.id,  # type: ignore[attr-defined]
        answered(output={"ok": True, KILLED: {"chrome.exe": 8, "node": 1}}),
    )

    executed = [e for e in await w.events() if e.event_type is AuditEventType.TOOL_EXECUTED]
    assert executed[-1].payload[KILLED] == {"chrome.exe": 8, "node": 1}


@pytest.mark.parametrize(
    "said", [{"a\nb": 1}, {"chrome.exe": 0}, [["chrome.exe", 1]]], ids=["a-line", "zero", "a-list"]
)
async def test_what_a_node_says_was_killed_outside_its_grammar_is_a_422(said: object) -> None:
    """A ``ValueError`` at the delivery is a ``422``, before anything is written — as for the
    numbers of the audit."""
    from ela.ports import KILLED

    w = world()
    _, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    with pytest.raises(ValueError, match="killed"):
        await w.executor.deliver(
            assignment.id,  # type: ignore[attr-defined]
            remote.id,  # type: ignore[attr-defined]
            answered(output={"ok": True, KILLED: said}),
        )


# ----------------------------------------------------------------------------------------
# The two forms of a tool that asks (M13.11, the stop; ADR 0080)
# ----------------------------------------------------------------------------------------


def asking(w: World) -> None:
    """The echo of this world, as a tool that asks before its point on a node."""
    w.fake_tools[ECHO.id].stop_point = StopPoint(here="the point", on_a_node=QUESTION)


async def test_a_stopped_envelope_is_minted_as_a_stop_that_did_not_act() -> None:
    w = world()
    asking(w)
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    await w.engine.cancel(assignment.task_id, reason="the user changed their mind")  # type: ignore[attr-defined]

    delivered = await w.executor.deliver(  # type: ignore[attr-defined]
        assignment.id, remote.id, Envelope(form=Delivery.STOPPED)
    )

    (result,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert result.status is ExecutionStatus.CANCELLED
    assert result.error is not None and result.error.code == EXECUTION_STOPPED
    assert result.metadata[POINT] == NOT_REACHED
    assert result.id == uuid5(DELIVERY_NAMESPACE, str(assignment.id))
    assert delivered.step_state is not StepState.COMPLETED


async def test_the_same_stopped_envelope_twice_is_one_result() -> None:
    """The adversary of the stop, 4: the stamp of ``_minted``, its deterministic id."""
    w = world()
    asking(w)
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    await w.engine.cancel(assignment.task_id, reason="the user changed their mind")  # type: ignore[attr-defined]
    await w.executor.deliver(assignment.id, remote.id, Envelope(form=Delivery.STOPPED))  # type: ignore[attr-defined]

    await w.executor.deliver(assignment.id, remote.id, Envelope(form=Delivery.STOPPED))  # type: ignore[attr-defined]

    assert len(await w.results.for_step(assignment.task_id, step.id)) == 1  # type: ignore[attr-defined]


async def test_a_stop_the_core_did_not_write_is_refused_and_nothing_is_written() -> None:
    w = world()
    asking(w)
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    with pytest.raises(ValueError, match="a stop the Core did not write"):
        await w.executor.deliver(assignment.id, remote.id, Envelope(form=Delivery.STOPPED))  # type: ignore[attr-defined]

    assert await w.results.for_step(assignment.task_id, step.id) == ()  # type: ignore[attr-defined]


async def test_an_unanswered_envelope_is_minted_as_node_unanswered_that_did_not_act() -> None:
    w = world()
    asking(w)
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]

    await w.executor.deliver(assignment.id, remote.id, Envelope(form=Delivery.UNANSWERED))  # type: ignore[attr-defined]

    (result,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert result.status is ExecutionStatus.FAILED
    assert result.error is not None and result.error.code == NODE_UNANSWERED
    assert result.error.retryable is True
    assert result.metadata[POINT] == NOT_REACHED
    assert result.error.details == {}, "a node with the code of before says no why"


@pytest.mark.parametrize("form", [Delivery.STOPPED, Delivery.UNANSWERED])
async def test_the_two_forms_carry_the_numbers_of_the_questions_into_the_audit(
    form: Delivery,
) -> None:
    """354, «ogni step sul nodo»: a step stopped before its point, and one the Core did not answer,
    say how many questions the node asked and the slowest — in the result and in
    ``TOOL_EXECUTED``."""
    w = world()
    asking(w)
    w.fake_tools[ECHO.id].audit_numbers = NODE_NUMBERS
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    if form is Delivery.STOPPED:
        await w.engine.cancel(assignment.task_id, reason="the user changed their mind")  # type: ignore[attr-defined]
    said = {QUESTIONS: 2, SLOWEST_QUESTION_MS: 41}

    await w.executor.deliver(assignment.id, remote.id, Envelope(form=form, output=said))  # type: ignore[attr-defined]

    (result,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert result.output == said and result.metadata[POINT] == NOT_REACHED
    executed = [
        event
        for event in await w.events(assignment.task_id)  # type: ignore[attr-defined]
        if event.event_type is AuditEventType.TOOL_EXECUTED
    ][-1]
    assert executed.payload["numbers"] == said


@pytest.mark.parametrize("form", [Delivery.STOPPED, Delivery.UNANSWERED])
def test_the_two_forms_carry_nothing_else_of_an_output(form: Delivery) -> None:
    """The negative case: the tool did not act, and any other key is a tool's."""
    check_envelope(Envelope(form=form, output={QUESTIONS: 1, SLOWEST_QUESTION_MS: 3}))

    with pytest.raises(ValueError, match="carries its form alone"):
        check_envelope(Envelope(form=form, output={QUESTIONS: 1, "status": 200}))


def _lost(**change: object) -> Envelope:
    """A result whose tool lost a question after its first gesture, with ``change`` in the why."""
    details = {"why": "timeout", "before": "gesture 2 of 3", "waited_ms": 2001, **change}
    return Envelope(
        form=Delivery.RESULT,
        status=ExecutionStatus.FAILED,
        output={"status": 200, "gestures": 1},
        error=ErrorMetadata(
            code=NODE_UNANSWERED,
            message="the Core gave no answer",
            tool_name="browser-act",
            details={name: value for name, value in details.items() if value != "absent"},  # type: ignore[misc]
        ),
    )


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"before": "gesture 21 of 21"},
        {"why": "transport", "transport": "ReadError"},
        {"why": "status", "status": 503},
    ],
    ids=["timeout", "the-last-gesture", "transport", "status"],
)
def test_the_why_of_a_question_lost_after_a_gesture_is_taken(change: dict[str, object]) -> None:
    """354: the same closed vocabulary, before a gesture after the first."""
    check_envelope(_lost(**change))


def test_a_question_lost_after_a_gesture_with_no_why_is_taken() -> None:
    """A node with the code of before says none, and it is not a ``422``."""
    alone = _lost()
    assert alone.error is not None

    check_envelope(alone._replace(error=alone.error.model_copy(update={"details": {}})))


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"why": "slow"}, "why"),
        ({"before": "the first gesture"}, "before"),
        ({"before": "gesture 1 of 3"}, "before"),
        ({"before": "gesture 2 of 3 on posta.example"}, "before"),
        ({"waited_ms": -1}, "milliseconds"),
        ({"waited_ms": "absent"}, "shape"),
        ({"why": 3}, "shape"),
        ({"before": None}, "shape"),
        ({"transport": 3}, "shape"),
        ({"transport": None}, "shape"),
        ({"selector": "#custname"}, "shape"),
    ],
    ids=[
        "a-why-of-no-vocabulary",
        "before-the-point",
        "before-the-first",
        "a-site-beside-the-gesture",
        "negative",
        "without-the-wait",
        "a-why-that-is-not-a-word",
        "a-null-before",
        "a-transport-that-is-not-a-name",
        "a-null-transport",
        "a-key-more",
    ],
)
def test_the_why_of_a_question_lost_after_a_gesture_is_held_to_its_vocabulary(
    change: dict[str, object], said: str
) -> None:
    """The negative cases of 354: what a node writes there enters ``error.details``, so it is held
    where the form's is."""
    with pytest.raises(ValueError, match=said):
        check_envelope(_lost(**change))


async def test_an_unanswered_envelope_keeps_why_before_what_and_how_long_in_the_details() -> None:
    """340 (ADR 0080): what the node measured reaches ``error.details`` of ``node.unanswered``,
    which the API serves — a word, the tool's point, the milliseconds, the name of a type."""
    from ela.ports import NAVIGATION, Unanswered

    w = world()
    asking(w)
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    asked = Unanswered("transport", NAVIGATION, 1873, transport="ReadError")

    await w.executor.deliver(  # type: ignore[attr-defined]
        assignment.id, remote.id, Envelope(form=Delivery.UNANSWERED, unanswered=asked)
    )

    (result,) = await w.results.for_step(assignment.task_id, step.id)  # type: ignore[attr-defined]
    assert result.error is not None and result.error.code == NODE_UNANSWERED
    assert result.error.details == {
        "why": "transport",
        "before": "the navigation",
        "waited_ms": 1873,
        "transport": "ReadError",
    }


def test_the_details_change_the_digest_and_an_envelope_without_them_keeps_its_own() -> None:
    """The form alone keeps the digest it had — the details are listed only when there are some
    (the form of ``held``) —, and two envelopes that differ only in them are two answers."""
    import hashlib
    import json

    from ela.ports import FIRST_GESTURE, Unanswered

    alone = Envelope(form=Delivery.UNANSWERED)
    before = {
        "form": "unanswered",
        "status": None,
        "output": {},
        "error": None,
        "usage": None,
        "duration_ms": None,
        "exception": None,
        "node": {},
    }
    digest = hashlib.sha256(
        json.dumps(before, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()

    assert alone.digest == digest
    first = alone._replace(unanswered=Unanswered("timeout", FIRST_GESTURE, 2001))
    second = alone._replace(unanswered=Unanswered("timeout", FIRST_GESTURE, 2002))
    assert len({alone.digest, first.digest, second.digest}) == 3


def _unanswered(**change: object) -> object:
    from ela.ports import FIRST_GESTURE, Unanswered

    return Unanswered("timeout", FIRST_GESTURE, 2001)._replace(**change)


@pytest.mark.parametrize(
    ("form", "change", "said"),
    [
        (Delivery.RESULT, {}, "only with the form unanswered"),
        (Delivery.STOPPED, {}, "only with the form unanswered"),
        (Delivery.UNANSWERED, {"why": "slow"}, "why"),
        (Delivery.UNANSWERED, {"before": "gesture 2 of 2"}, "before"),
        (Delivery.UNANSWERED, {"waited_ms": -1}, "milliseconds"),
        (Delivery.UNANSWERED, {"waited_ms": 600_001}, "milliseconds"),
        (Delivery.UNANSWERED, {"waited_ms": True}, "milliseconds"),
        (Delivery.UNANSWERED, {"transport": "ReadError"}, "transport"),
        (Delivery.UNANSWERED, {"why": "transport"}, "transport"),
        (Delivery.UNANSWERED, {"why": "transport", "transport": "Read Error: x"}, "transport"),
        (Delivery.UNANSWERED, {"why": "transport", "transport": "E" * 65}, "transport"),
        (Delivery.UNANSWERED, {"why": "status"}, "status"),
        (Delivery.UNANSWERED, {"status": 500}, "status"),
        (Delivery.UNANSWERED, {"why": "status", "status": 99}, "status"),
        (Delivery.UNANSWERED, {"why": "status", "status": True}, "status"),
    ],
    ids=[
        "on-a-result",
        "on-a-stop",
        "a-why-of-no-vocabulary",
        "before-a-later-gesture",
        "negative",
        "too-long",
        "a-boolean",
        "a-transport-for-a-timeout",
        "a-transport-without-its-type",
        "a-type-that-is-not-a-name",
        "a-name-too-long",
        "a-status-without-its-code",
        "a-code-for-a-timeout",
        "a-code-that-is-not-one",
        "a-code-that-is-a-boolean",
    ],
)
def test_the_details_of_an_unanswered_envelope_are_held_to_their_vocabulary(
    form: Delivery, change: dict[str, object], said: str
) -> None:
    """340, the negative cases: a closed vocabulary, checked where every envelope is (a ``422``)."""
    status = ExecutionStatus.SUCCEEDED if form is Delivery.RESULT else None

    with pytest.raises(ValueError, match=said):
        check_envelope(Envelope(form=form, status=status, unanswered=_unanswered(**change)))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "change",
    [{}, {"why": "transport", "transport": "ConnectTimeout"}, {"why": "status", "status": 410}],
    ids=["timeout", "transport", "status"],
)
def test_the_details_of_each_why_are_taken(change: dict[str, object]) -> None:
    check_envelope(Envelope(form=Delivery.UNANSWERED, unanswered=_unanswered(**change)))  # type: ignore[arg-type]


@pytest.mark.parametrize("form", [Delivery.STOPPED, Delivery.UNANSWERED])
async def test_a_form_of_a_tool_that_asks_is_refused_for_one_that_does_not(form: Delivery) -> None:
    w = world()
    step, remote, assignment = await handed(w)
    await w.executor.begin(assignment.id, remote.id)  # type: ignore[attr-defined]
    await w.engine.cancel(assignment.task_id, reason="the user changed their mind")  # type: ignore[attr-defined]

    with pytest.raises(ValueError, match="does not ask before its point"):
        await w.executor.deliver(assignment.id, remote.id, Envelope(form=form))  # type: ignore[attr-defined]


@pytest.mark.parametrize("form", [Delivery.STOPPED, Delivery.UNANSWERED])
def test_a_form_of_a_tool_that_did_not_act_carries_its_form_alone(form: Delivery) -> None:
    with pytest.raises(ValueError, match="carries its form alone"):
        check_envelope(Envelope(form=form, output={"text": "x"}))
