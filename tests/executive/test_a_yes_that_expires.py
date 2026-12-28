"""A yes lasts from its answer, and an expired one is asked again, saying why (M4.3b, ADR 0090).

Until M4.3b the hour of a yes began when its step was run again: a yes left in the queue was still
good days later, though every surface promises «one use, within an hour of your yes». Here the
whole road, on the Core and on a node: the three distances from the answer — inside the hour, at
its last instant, three days on —, the bell, the second yes; the line that says why the question
came back, for a yes that expired and never for one that was only spent; and the edge of the hour,
declared and not repaired: an hour that ends between the decision and the act.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from uuid import uuid5

import pytest

from ela.domain import (
    Approval,
    AssignmentState,
    AuditEventType,
    AuthorizationId,
    PermissionOutcome,
    PrivacyLevel,
    Task,
    TaskState,
    TaskStep,
)
from ela.executive import (
    ASKED,
    AUTHORIZATION_NAMESPACE,
    AssignmentRefusedError,
    Delivery,
    Envelope,
    Run,
    RunOutcome,
)
from ela.permissions import authorization_from_approval, short_id
from ela.ports import AuthorizationExhaustedError, NotAllowedError
from ela.testing.fakes import FakeBell
from ela.tools.base import check_decision
from tests.executive.support import World, world
from tests.executive.test_policy_question import termed_world
from tests.permissions.policy_support import TERMED, TERMED_ARGS, policy_for
from tests.permissions.support import ECHO, NOTE

E = AuditEventType
HOUR = timedelta(hours=1)
INSTANT = timedelta(microseconds=1)
EXPIRED = (
    "you said yes to this step, and that yes has expired: it lasted 60 minutes from your answer"
)


def last(run: Run) -> Any:
    return run.executions[-1]


def why(approval: Approval) -> list[str] | None:
    """The lines «why I ask» of a question, or ``None`` when it has none."""
    asked = approval.metadata[ASKED]
    return list(asked["why"]) if "why" in asked else None


async def yes(w: World, task: Task, approval: Approval) -> datetime:
    """Tommaso's yes to ``approval``, now: the instant of the answer."""
    await w.engine.approve(task.id, await w.answered(approval))
    return w.now


async def asked_on_the_core(w: World) -> tuple[Task, TaskStep, Approval]:
    """A step of this machine that has asked, and waits."""
    task, step = await w.running(NOTE.id, requires_authorization=True, start=False)
    run = await w.runner.run(task.id)
    assert run.outcome is RunOutcome.WAITING_APPROVAL
    approval = last(run).approval
    assert approval is not None and why(approval) is None, "the first question is today's"
    return task, step, approval


async def asked_for_a_node(w: World) -> tuple[Task, TaskStep, Approval]:
    """The same for a step a node that is not this machine will do."""
    task, step = await w.running(
        ECHO.id, requires_authorization=True, start=False, max_privacy=PrivacyLevel.TRUSTED
    )
    run = await w.runner.run(task.id)
    assert run.outcome is RunOutcome.WAITING_APPROVAL
    return task, step, last(run).approval


# ----------------------------------------------------------------------------------------
# On the Core: the three distances, the bell, the second yes
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("waited", [timedelta(0), timedelta(minutes=59), HOUR - INSTANT], ids=str)
async def test_inside_the_hour_of_the_answer_the_step_runs(waited: timedelta) -> None:
    w = world(bell=FakeBell())
    task, _, approval = await asked_on_the_core(w)
    w.clock.advance(timedelta(hours=5))  # the question waited: it is the answer that starts it
    answered = await yes(w, task, approval)
    w.clock.advance(waited)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.COMPLETED
    assert last(run).authorization.expires_at == answered + HOUR
    assert len(w.bell.rung) == 1


@pytest.mark.parametrize("waited", [HOUR, timedelta(days=3)], ids=str)
async def test_after_the_hour_the_question_comes_back_rings_and_the_second_yes_ends_it(
    waited: timedelta,
) -> None:
    """At the last instant too: the bound is closed (ADR 0005 §2-bis)."""
    w = world(bell=FakeBell())
    task, step, approval = await asked_on_the_core(w)
    await yes(w, task, approval)
    w.clock.advance(waited)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    again = last(run).approval
    assert again is not None and again.id != approval.id
    assert last(run).decision.outcome is PermissionOutcome.REQUIRES_APPROVAL
    assert why(again) == [EXPIRED]
    assert len(w.bell.rung) == 2, "the bell rings for the question that came back"
    assert w.tool(NOTE.id).calls == (), "nothing was done under the yes that expired"
    assert await w.store.uses(last(run).authorization.id) == 0

    await yes(w, task, again)
    done = await w.runner.run(task.id)

    assert done.outcome is RunOutcome.COMPLETED
    assert len(w.tool(NOTE.id).calls) == 1
    assert (await w.engine.graph(task.id)).states[step.id].value == "COMPLETED"


async def test_a_second_yes_that_expires_too_says_its_own_length_and_not_the_first_one_s() -> None:
    """Two yeses to one step, an hour each: the third question is about the second."""
    w = world()
    task, _, approval = await asked_on_the_core(w)
    for _ in range(2):
        await yes(w, task, approval)
        w.clock.advance(HOUR)
        run = await w.runner.run(task.id)
        assert run.outcome is RunOutcome.WAITING_APPROVAL
        approval = last(run).approval
        assert why(approval) == [EXPIRED]


async def test_a_grant_already_in_the_store_keeps_its_own_end_and_the_line_says_its_length() -> (
    None
):
    """A grant of before M4.3b was counted from its ``run``: nobody rewrites it. The line reads
    the length from the grant — its end less the answer —, and not from the configuration."""
    w = world()
    task, step, approval = await asked_on_the_core(w)
    answered = await yes(w, task, approval)
    of_before = authorization_from_approval(
        await w.approvals.get(approval.id),
        task=task,
        step=step,
        capability=NOTE,
        now=answered + timedelta(minutes=30),
        authorization_id=AuthorizationId(uuid5(AUTHORIZATION_NAMESPACE, str(approval.id))),
    ).model_copy(update={"expires_at": answered + timedelta(minutes=30) + HOUR})
    await w.store.grant(of_before)
    w.clock.advance(timedelta(minutes=90))

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    assert last(run).authorization == of_before
    assert why(last(run).approval) == [EXPIRED.replace("60 minutes", "90 minutes")]


# ----------------------------------------------------------------------------------------
# The line: with a policy, and for a yes that was spent
# ----------------------------------------------------------------------------------------


async def test_the_lines_of_the_policies_follow_the_one_of_the_yes() -> None:
    w = termed_world()
    task, step = await w.running(TERMED.id, arguments={**TERMED_ARGS, "budget": "5"})
    policy = policy_for(
        TERMED, limits={"budget": "1.10", "count": "30"}, created_at=w.now - timedelta(hours=1)
    )
    await w.store.grant(policy)
    first = await w.execute(task.id, step.id)
    assert first.approval is not None
    of_the_policy = f"budget 5 is above the 1.10 of policy {short_id(policy.id)}"
    assert why(first.approval) == [of_the_policy], "the first question is today's"
    await yes(w, task, first.approval)
    w.clock.advance(HOUR)
    await w.alive()
    await w.engine.start(task.id, device_id=w.node.id)

    again = await w.execute(task.id, step.id)

    assert again.approval is not None
    assert why(again.approval) == [EXPIRED, of_the_policy]


async def test_an_expired_yes_is_asked_again_even_if_a_policy_covers_by_now() -> None:
    """As a yes that was spent (ADR 0015 §6): a yes given to a step stays its answer, and a
    policy born since does not take its place."""
    w = termed_world()
    task, step = await w.running(TERMED.id, arguments=dict(TERMED_ARGS))
    first = await w.execute(task.id, step.id)
    assert first.approval is not None
    await yes(w, task, first.approval)
    policy = policy_for(TERMED, created_at=w.now)
    await w.store.grant(policy)
    w.clock.advance(HOUR)
    await w.alive()
    await w.engine.start(task.id, device_id=w.node.id)

    again = await w.execute(task.id, step.id)

    assert again.approval is not None
    lines = why(again.approval)
    assert lines is not None and lines[0] == EXPIRED
    assert f"policy {short_id(policy.id)} covers this call" in lines[1]
    assert await w.store.uses(policy.id) == 0


async def spent_on_an_offer_nobody_took(w: World) -> tuple[Any, Task, TaskStep]:
    """A yes spent and nothing done: the work was offered to a node, and the offer lapsed."""
    remote = await w.remote()
    task, step, approval = await asked_for_a_node(w)
    await yes(w, task, approval)
    run = await w.runner.run(task.id)
    assert run.outcome is RunOutcome.ASSIGNED
    offer = (await w.assignments.standing(task.id, step.id)).assignment
    assert offer is not None and offer.expires_at - w.now < HOUR
    assert await w.store.uses(offer.authorization_id) == 1  # type: ignore[arg-type]
    w.clock.advance(offer.expires_at - w.now)
    return remote, task, step


async def test_a_yes_that_was_only_spent_is_asked_again_without_the_line() -> None:
    """Spent and still inside its hour: it has not expired, and the question does not say so."""
    w = world()
    remote, task, _ = await spent_on_an_offer_nobody_took(w)
    await w.devices.heartbeat(remote.id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    assert why(last(run).approval) is None


async def test_a_yes_another_call_spends_at_its_last_instant_is_asked_again_without_the_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other road to a question: the Guardian found the yes good, and ``consume`` did not. The
    two read one instant, so a yes refused there is spent and never expired: no line, up to the
    last instant of the hour."""
    w = world()
    task, _, approval = await asked_on_the_core(w)
    await yes(w, task, approval)
    w.clock.advance(HOUR - INSTANT)

    async def spent_by_another(authorization_id: AuthorizationId, *, now: datetime) -> int:
        assert now == w.now
        raise AuthorizationExhaustedError(authorization_id, 1, 1)

    monkeypatch.setattr(w.store, "consume", spent_by_another)
    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    assert last(run).decision.outcome is PermissionOutcome.ALLOWED
    assert why(last(run).approval) is None


async def test_a_yes_spent_and_then_expired_is_asked_again_with_the_line() -> None:
    """True of it too: the sentence says that the yes is over, never that it was not used."""
    w = world()
    remote, task, _ = await spent_on_an_offer_nobody_took(w)
    w.clock.advance(HOUR)
    await w.devices.heartbeat(remote.id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    assert why(last(run).approval) == [EXPIRED]


# ----------------------------------------------------------------------------------------
# A node that was off
# ----------------------------------------------------------------------------------------


async def test_a_yes_given_with_the_node_off_is_asked_again_when_the_node_is_back() -> None:
    """The road from the phone: the node goes silent, the yes is given, the step waits for its
    device; three days on the node is back, and the next ``run`` asks."""
    w = world()
    remote = await w.remote()
    task, _, approval = await asked_for_a_node(w)
    w.clock.advance(timedelta(minutes=5))  # past the node's heartbeat: it is off
    await yes(w, task, approval)
    waiting = await w.runner.run(task.id)
    assert waiting.outcome is RunOutcome.WAITING_DEVICE
    w.clock.advance(timedelta(days=3))
    await w.devices.heartbeat(remote.id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    assert why(last(run).approval) == [EXPIRED]


# ----------------------------------------------------------------------------------------
# The edge of the hour, declared in ADR 0090 and not repaired
# ----------------------------------------------------------------------------------------


def an_hour_that_ends_after_the_spend(w: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """The clock passes the end of the yes right after the use is spent: the stretch between the
    decision and the act, which on the Core lasts milliseconds, built to the instant."""
    consume = w.store.consume

    async def slowly(*args: Any, **kwargs: Any) -> int:
        spent = await consume(*args, **kwargs)
        w.clock.advance(timedelta(milliseconds=5))
        return spent

    monkeypatch.setattr(w.store, "consume", slowly)


async def test_on_the_core_the_tool_refuses_the_yes_is_spent_and_nothing_is_done(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    w = world()
    task, _, approval = await asked_on_the_core(w)
    await yes(w, task, approval)
    w.clock.advance(HOUR - timedelta(milliseconds=5))
    an_hour_that_ends_after_the_spend(w, monkeypatch)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.FAILED
    assert "tool.refused" in (run.reason or "")
    assert (await w.task(task.id)).state is TaskState.FAILED
    assert await w.store.uses(last(run).authorization.id) == 1
    assert w.tool(NOTE.id).calls == ()
    assert E.TOOL_EXECUTED not in await w.event_types(task.id)


async def test_an_hour_that_ends_before_the_offer_raises_and_the_next_run_asks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The one request that raises :class:`AssignmentRefusedError` (it revises ADR 0038 §11): the
    API does not translate it, and it is a 500."""
    w = world()
    remote = await w.remote()
    task, step, approval = await asked_for_a_node(w)
    await yes(w, task, approval)
    w.clock.advance(HOUR - timedelta(milliseconds=5))
    await w.devices.heartbeat(remote.id)
    with monkeypatch.context() as patched:
        an_hour_that_ends_after_the_spend(w, patched)
        with pytest.raises(AssignmentRefusedError, match="the decision has expired"):
            await w.runner.run(task.id)
    assert (await w.assignments.standing(task.id, step.id)).assignment is None

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    assert why(last(run).approval) == [EXPIRED]


async def offered_in_the_last_seconds(w: World, left: timedelta) -> tuple[Any, Task, Any]:
    """The work offered to a node when ``left`` is all that remains of the yes."""
    remote = await w.remote()
    task, step, approval = await asked_for_a_node(w)
    await yes(w, task, approval)
    w.clock.advance(HOUR - left)
    await w.devices.heartbeat(remote.id)
    run = await w.runner.run(task.id)
    assert run.outcome is RunOutcome.ASSIGNED
    offer = (await w.assignments.standing(task.id, step.id)).assignment
    assert offer is not None and offer.expires_at - w.now == left, "it ends with the yes"
    return remote, task, offer


async def test_an_offer_nobody_takes_ends_with_the_hour_and_the_next_run_asks() -> None:
    w = world()
    left = timedelta(seconds=10)
    remote, task, _ = await offered_in_the_last_seconds(w, left)
    w.clock.advance(left)
    await w.devices.heartbeat(remote.id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    assert why(last(run).approval) == [EXPIRED]


async def test_a_node_that_took_the_work_refuses_a_yes_that_ended_on_its_clock() -> None:
    """After the claim the node's own clock reads the end again: it refuses, and the task fails."""
    w = world()
    left = timedelta(seconds=10)
    remote, task, offer = await offered_in_the_last_seconds(w, left)
    w.clock.advance(left - timedelta(seconds=1))
    claimed = await w.executor.begin(offer.id, remote.id)
    assert claimed.assignment.state is AssignmentState.CLAIMED
    w.clock.advance(timedelta(seconds=1))
    with pytest.raises(NotAllowedError, match="decision expired"):  # what the node's tool reads
        check_decision(offer.decision, ECHO.id, w.now)

    await w.executor.deliver(offer.id, remote.id, Envelope(form=Delivery.REFUSED, node={}))
    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.FAILED
    assert "tool.refused" in (run.reason or "")
    assert E.TOOL_EXECUTED not in await w.event_types(task.id)
