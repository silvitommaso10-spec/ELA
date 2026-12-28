"""The page held on a node between two steps, on the Core's side (M13.11, S4; ADR 0082).

A world with the room of the pages, as the composition builds it, and the read and the act that
travel — their verifier reads the machine, and a node carries it. The node is the test: it claims
with ``begin`` and delivers with ``deliver``, as the routes do. What is held: the step that leaves
its page goes where the weights say, and the step that continues goes where its page is; the order
says ``leaves`` and, for the step that continues, ``place``; «held» is accepted only where the SPEC
says; the renewal of a delivered assignment is a reading of the room; the take lets the tenure go;
and a step that continues on a page held nowhere fails before any question.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ela.devices import LOCAL_DEVICE_ID
from ela.domain import ExecutionStatus, PrivacyLevel, StepState, TaskState
from ela.executive import Delivery, Envelope, RunOutcome, Verdict
from ela.ports import NO_PAGE_TO_CONTINUE
from tests.executive.support import OK, World, world
from tests.executive.test_verified_on_the_node import selected_on
from tests.permissions.support import CATALOGUE, ECHO

PLACE = "sito.example/modulo"


def chained_world(*, asks: bool = False, **options: Any) -> World:
    """The browsing world of ``test_verified_on_the_node.py``, with the room of the pages — and,
    with ``asks``, an act that asks, ``HIGH`` as ``browser.act`` is."""
    from ela.domain import CapabilityId as Id
    from ela.domain import RiskLevel
    from ela.permissions import BROWSER_ACT, BROWSER_READ
    from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeTool, FakeVerifier

    clock, ids = FakeClock(), FakeIdGenerator()
    shaped = {"type": "object"}
    read_like = ECHO.model_copy(update={"id": Id(BROWSER_READ), "input_schema": shaped})
    act_like = ECHO.model_copy(
        update={
            "id": Id(BROWSER_ACT),
            "input_schema": shaped,
            **({"risk": RiskLevel.HIGH} if asks else {}),
        }
    )
    return world(
        catalogue=(*CATALOGUE, read_like, act_like),
        tools=[
            FakeTool(BROWSER_READ, clock, ids, name="browser-read"),
            FakeTool(BROWSER_ACT, clock, ids, name="browser-act"),
        ],
        verifiers=[
            FakeVerifier(BROWSER_READ, reads_the_machine=True),
            FakeVerifier(BROWSER_ACT, reads_the_machine=True),
        ],
        carried=frozenset({BROWSER_READ, BROWSER_ACT}),
        pages=True,
        **options,
    )


def answered_held(held: str | None = PLACE) -> Envelope:
    return Envelope(
        form=Delivery.RESULT,
        status=ExecutionStatus.SUCCEEDED,
        output={"ok": True},
        duration_ms=10,
        node={"ran_at": "2026-12-10T10:00:00Z"},
        verdict=Verdict((OK,)),
        held=held,
    )


async def chain(w: World, *, continues: bool = True) -> tuple[Any, Any, Any]:
    """A read that leaves its page and an act that continues on it, handed to a node that wins."""
    from ela.permissions import BROWSER_ACT, BROWSER_READ

    remote = await w.remote()
    task, steps = await w.queued(
        BROWSER_READ,
        BROWSER_ACT,
        max_privacy=PrivacyLevel.TRUSTED,
        arguments=({}, {"continues": True} if continues else {}),
    )
    return task, steps, remote


async def first_delivered(w: World, *, held: str | None = PLACE) -> tuple[Any, Any, Any, Any]:
    task, steps, remote = await chain(w)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    claimed = await w.executor.begin(stand.assignment.id, remote.id)
    delivered = await w.executor.deliver(stand.assignment.id, remote.id, answered_held(held))
    return task, steps, remote, (claimed, delivered)


async def test_the_step_that_leaves_its_page_goes_where_the_weights_say_and_says_it() -> None:
    """S4, 8: the refusal of S1, 11 falls — the read goes to the node that wins, and its order
    says that it leaves its page (from the plan, by the room's function)."""
    w = chained_world()
    task, _, remote, (claimed, delivered) = await first_delivered(w)

    assert await selected_on(w, task.id) == [remote.id]
    assert claimed.leaves is True and claimed.place is None
    assert delivered.step_state is StepState.COMPLETED
    assert delivered.held is not None, "the room holds the page the node held"
    assert w.pages is not None and await w.pages.machine_of(task.id) == remote.id


async def test_the_step_that_continues_goes_where_its_page_is_and_carries_the_place() -> None:
    """S4.1, the Core's half: the act that continues is placed on the node that holds the page —
    against a second node that would win on points —, its order carries the place, and the take
    lets the tenure go (318)."""
    w = chained_world()
    task, steps, remote, _ = await first_delivered(w)
    winner = await w.remote("pc-piu-veloce")
    assert winner.id != remote.id

    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[1].id)
    assert stand.assignment is not None and stand.assignment.device_id == remote.id
    claimed = await w.executor.begin(stand.assignment.id, remote.id)

    assert claimed.place == PLACE and claimed.leaves is False
    assert w.pages is not None and not await w.pages.keeps(task.id), "the take let it go"


async def test_a_held_page_is_not_kept_unless_the_order_left_it() -> None:
    """296 and 14: «held» from a step that leaves nothing is no refusal — the result is taken, and
    the room holds nothing."""
    w = chained_world()
    task, steps, remote = await chain(w, continues=False)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    claimed = await w.executor.begin(stand.assignment.id, remote.id)

    delivered = await w.executor.deliver(stand.assignment.id, remote.id, answered_held())

    assert claimed.leaves is False
    assert delivered.step_state is StepState.COMPLETED and delivered.held is None


async def test_a_held_page_of_a_step_its_verdict_failed_is_not_kept() -> None:
    """296: only a step completed after its verdict leaves a page held."""
    from tests.executive.support import BAD

    w = chained_world()
    task, steps, remote = await chain(w)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)
    failing = answered_held()._replace(verdict=Verdict((OK,), failed=((OK, "fake.mismatch"),)))

    delivered = await w.executor.deliver(stand.assignment.id, remote.id, failing)

    assert delivered.step_state is StepState.FAILED and delivered.held is None
    assert BAD != OK


async def test_a_replica_reads_the_room_and_registers_nothing() -> None:
    """ADR 0038 §12, and the adversary of S4 rewritten, 5: the same envelope again is the same
    answer — it reads the room — and after the room forgot, it says nothing held."""
    w = chained_world()
    task, steps, remote, (_, first) = await first_delivered(w)
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None and w.pages is not None

    again = await w.executor.deliver(stand.assignment.id, remote.id, answered_held())
    await w.pages.forget(remote.id)
    forgotten = await w.executor.deliver(stand.assignment.id, remote.id, answered_held())

    assert again.held == first.held
    assert forgotten.held is None


async def test_the_renewal_of_a_delivered_assignment_reads_the_room_and_writes_nothing() -> None:
    """292: held while the room holds it, until the end it names; nothing in the audit."""
    w = chained_world()
    task, steps, remote, (_, delivered) = await first_delivered(w)
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    events = len(await w.events())

    holding = await w.executor.holding(stand.assignment.id, remote.id)

    assert holding is not None and holding.held and holding.until == delivered.held
    assert len(await w.events()) == events
    assert await w.executor.holding(stand.assignment.id, LOCAL_DEVICE_ID) is None


async def test_after_the_take_the_old_tenure_is_held_while_the_step_that_continues_lives() -> None:
    """318, and the adversary after 322, 6: the closing does not race the take — while the
    assignment of the step that continues lives, the renewal of the old tenure says held, until
    that assignment's expiry; once it is delivered, no."""
    w = chained_world()
    task, steps, remote, _ = await first_delivered(w)
    old = await w.assignments.standing(task.id, steps[0].id)
    assert old.assignment is not None
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    new = await w.assignments.standing(task.id, steps[1].id)
    assert new.assignment is not None
    await w.executor.begin(new.assignment.id, remote.id)

    alive = await w.executor.holding(old.assignment.id, remote.id)
    await w.executor.deliver(new.assignment.id, remote.id, answered_held(None))
    over = await w.executor.holding(old.assignment.id, remote.id)

    assert alive is not None and alive.held and alive.until is not None
    assert over is not None and not over.held


async def test_a_step_that_continues_on_a_page_held_nowhere_fails_before_any_question() -> None:
    """291, and the adversary after 322, 4: the node announced itself again, the room forgot, and
    the next run fails the step that continues with its code — after ``_stand``, before ``_node``,
    with no yes spent — instead of waiting for ever."""
    w = chained_world()
    task, steps, remote, _ = await first_delivered(w)
    assert w.pages is not None
    await w.pages.forget(remote.id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.FAILED
    assert await w.step_state(task.id, steps[1].id) is StepState.FAILED
    assert (await w.task(task.id)).state is TaskState.FAILED
    assert NO_PAGE_TO_CONTINUE in (run.reason or "")


async def test_a_held_page_of_a_task_already_over_is_not_kept() -> None:
    """The adversary of S4 rewritten, 14: a delivery in a task that ended is taken (ADR 0054 §9),
    and leaves nothing held."""
    w = chained_world()
    task, steps, remote = await chain(w)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)
    await w.engine.cancel(task.id, reason="la prova")

    delivered = await w.executor.deliver(stand.assignment.id, remote.id, answered_held())

    assert delivered.held is None


def test_a_held_page_is_said_only_by_a_tool_that_answered_and_in_a_bounded_place() -> None:
    from ela.executive.executor import HELD_MOST, check_envelope

    for envelope in (
        Envelope(form=Delivery.REFUSED, held=PLACE),
        answered_held("x" * (HELD_MOST + 1)),
        answered_held(""),
    ):
        try:
            check_envelope(envelope)
        except ValueError as refused:
            assert "a page is held only by a tool that answered" in str(refused)
        else:
            raise AssertionError(f"accepted {envelope}")
    check_envelope(answered_held("x" * HELD_MOST))


async def test_a_plan_whose_first_step_continues_fails_it_from_the_queue() -> None:
    """The branch's moves from a task still ``QUEUED`` and a step ``PENDING``: started, the step
    started with no machine, then failed."""
    from ela.permissions import BROWSER_READ

    w = chained_world()
    await w.remote()
    task, (step,) = await w.queued(
        BROWSER_READ, max_privacy=PrivacyLevel.TRUSTED, arguments=({"continues": True},)
    )

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.FAILED
    assert await w.step_state(task.id, step.id) is StepState.FAILED


async def test_a_step_running_with_no_work_out_fails_when_its_page_is_gone() -> None:
    """From ``RUNNING`` — the step was started, and nothing holds work for it —: failed at once."""
    w = chained_world()
    task, steps, remote, _ = await first_delivered(w)
    assert w.pages is not None
    await w.pages.forget(remote.id)
    await w.engine.start_step(task.id, steps[1].id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.FAILED
    assert await w.step_state(task.id, steps[1].id) is StepState.FAILED


async def test_the_renewal_of_work_that_is_not_a_delivered_one_is_today_s() -> None:
    """``holding`` answers only for this node's delivered work: an id nobody minted, work not
    delivered, and the last step of a plan — which leaves nothing — have the answers of today."""
    from uuid import uuid4

    from ela.domain import AssignmentId

    w = chained_world()
    task, steps, remote = await chain(w, continues=False)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)

    assert await w.executor.holding(AssignmentId(uuid4()), remote.id) is None
    assert await w.executor.holding(stand.assignment.id, remote.id) is None
    await w.executor.deliver(stand.assignment.id, remote.id, answered_held(None))
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    last = await w.assignments.standing(task.id, steps[1].id)
    assert last.assignment is not None
    await w.executor.begin(last.assignment.id, remote.id)
    await w.executor.deliver(last.assignment.id, remote.id, answered_held(None))

    said = await w.executor.holding(last.assignment.id, remote.id)

    assert said is not None and not said.held


async def test_without_a_room_nothing_is_held_and_a_chain_continues_on_the_core() -> None:
    """A world with no room — every world of a test before S4 —: a delivery holds nothing, its
    renewal says so, and a step that continues is placed on the Core."""
    from ela.permissions import BROWSER_READ
    from tests.executive.test_verified_on_the_node import browsing_world

    w = browsing_world()
    remote = await w.remote()
    task, (step,) = await w.queued(BROWSER_READ, max_privacy=PrivacyLevel.TRUSTED)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, step.id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)
    delivered = await w.executor.deliver(stand.assignment.id, remote.id, answered_held())
    said = await w.executor.holding(stand.assignment.id, remote.id)
    other, _ = await w.queued(
        BROWSER_READ, max_privacy=PrivacyLevel.TRUSTED, arguments=({"continues": True},)
    )

    await w.runner.run(other.id)

    assert delivered.held is None and said is not None and not said.held
    assert await selected_on(w, other.id) == [LOCAL_DEVICE_ID]


def the_act(w: World) -> Any:
    from ela.permissions import BROWSER_ACT

    return next(tool for tool in w.tools.tools() if tool.capability_id == BROWSER_ACT)


async def test_the_question_of_a_step_that_continues_on_a_node_names_the_node_s_place() -> None:
    """S4, point 13 and the adversary after 322, 8 and 10: the act that continues is asked about
    on the node that holds its page — ``asserted`` receives the task and the machine —, and the
    question says it in its own words: the node said where the page is, and checks it."""
    from ela.executive import ASKED, UNSEEN_HELD_PAGE
    from ela.ports import Prospect, Visit

    w = chained_world(asks=True)
    act = the_act(w)
    act.assertions = Prospect(
        visit=Visit(
            site="sito.example",
            label="the form",
            does="fills it",
            address=PLACE,
            gestures=(),
            expect="",
            timeout_seconds=30,
        )
    )
    task, steps, remote, _ = await first_delivered(w)

    assert (await w.runner.run(task.id)).outcome is RunOutcome.WAITING_APPROVAL
    (asked,) = [one for one in await w.approvals.for_task(task.id) if one.step_id == steps[1].id]

    assert act.asserted_for == [(task.id, remote.id)]
    assert asked.metadata[ASKED]["unseen"] == UNSEEN_HELD_PAGE
    assert asked.metadata[ASKED]["address"] == PLACE


async def test_the_question_of_a_step_that_continues_on_a_node_expires_with_the_page() -> None:
    """S4, point 3: no later than the end the room names — the first acceptance plus the cap,
    with no question before —, against a TTL that would outlast it."""
    from datetime import timedelta

    from ela.executive import MAX_APPROVAL_TTL
    from ela.executive.pages import TENURE_CAP

    w = chained_world(asks=True, approval_ttl=MAX_APPROVAL_TTL)
    task, steps, remote, _ = await first_delivered(w)
    accepted = w.clock.now()
    # Within the heartbeat's TTL: the node is still alive, and the TTL would outlast the end.
    w.clock.advance(timedelta(seconds=30))

    assert (await w.runner.run(task.id)).outcome is RunOutcome.WAITING_APPROVAL
    (asked,) = [one for one in await w.approvals.for_task(task.id) if one.step_id == steps[1].id]

    assert asked.expires_at == accepted + TENURE_CAP
    assert asked.expires_at < w.clock.now() + MAX_APPROVAL_TTL


async def test_the_question_of_a_step_on_a_node_that_does_not_continue_keeps_its_ttl() -> None:
    """Point 3 is for a step that continues: an act on a node that continues nothing expires
    after the TTL, as every question, and is asked about with the browser's words of S1."""
    from datetime import timedelta

    from ela.executive import ASKED, MAX_APPROVAL_TTL, UNSEEN_PAGE
    from ela.ports import Prospect, Visit

    w = chained_world(asks=True, approval_ttl=MAX_APPROVAL_TTL)
    the_act(w).assertions = Prospect(
        visit=Visit(
            site="sito.example",
            label="the form",
            does="fills it",
            address=PLACE,
            gestures=(),
            expect="",
            timeout_seconds=30,
        )
    )
    task, steps, remote = await chain(w, continues=False)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)
    await w.executor.deliver(stand.assignment.id, remote.id, answered_held(None))
    # Within the heartbeat's TTL: the node is still alive, and the TTL would outlast the end.
    w.clock.advance(timedelta(seconds=30))

    assert (await w.runner.run(task.id)).outcome is RunOutcome.WAITING_APPROVAL
    (asked,) = [one for one in await w.approvals.for_task(task.id) if one.step_id == steps[1].id]

    assert asked.expires_at == w.clock.now() + MAX_APPROVAL_TTL
    assert asked.metadata[ASKED]["unseen"] == UNSEEN_PAGE


async def test_another_step_asking_on_that_machine_while_the_page_is_held_keeps_its_ttl() -> None:
    """Point 3 is for the step that continues, and for no other: a step of the same task that does
    not continue, asked about on the machine while the page is held there, expires after the TTL."""
    from datetime import timedelta

    from ela.domain import (
        PlanAuthor,
        PlanAuthorKind,
        PlanId,
        RiskLevel,
        StepId,
        TaskPlan,
        TaskStep,
    )
    from ela.executive import MAX_APPROVAL_TTL
    from ela.permissions import BROWSER_ACT, BROWSER_READ

    w = chained_world(asks=True, approval_ttl=MAX_APPROVAL_TTL)
    remote = await w.remote()

    def made(capability: Any, arguments: dict[str, Any], *after: StepId) -> TaskStep:
        return TaskStep(
            id=StepId(w.ids.new_uuid()),
            created_at=w.now,
            goal="a step",
            required_capabilities=(capability,),
            arguments=arguments,
            risk=RiskLevel.LOW,
            expected_result="done",
            success_conditions=(OK,),
            dependencies=after,
            requires_authorization=False,
        )

    read = made(BROWSER_READ, {})
    other = made(BROWSER_ACT, {})
    act = made(BROWSER_ACT, {"continues": True}, read.id, other.id)
    task = await w.engine.create(w.intent(), max_privacy=PrivacyLevel.TRUSTED)
    await w.engine.start_planning(task.id)
    await w.engine.plan(
        task.id,
        TaskPlan(
            id=PlanId(w.ids.new_uuid()),
            created_at=w.now,
            task_id=task.id,
            goal="read, ask elsewhere, continue",
            steps=(read, act, other),
            author=PlanAuthor(by=PlanAuthorKind.HAND),
        ),
    )
    await w.engine.queue(task.id)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    assert [one for one in await w.approvals.for_task(task.id)] == []
    stand = await w.assignments.standing(task.id, read.id)
    assert stand.assignment is not None and stand.assignment.device_id == remote.id
    await w.executor.begin(stand.assignment.id, remote.id)
    await w.executor.deliver(stand.assignment.id, remote.id, answered_held())
    assert w.pages is not None and await w.pages.machine_of(task.id) == remote.id
    w.clock.advance(timedelta(seconds=30))

    assert (await w.runner.run(task.id)).outcome is RunOutcome.WAITING_APPROVAL
    (asked,) = await w.approvals.for_task(task.id)

    assert asked.step_id == other.id
    assert asked.expires_at == w.clock.now() + MAX_APPROVAL_TTL


async def test_where_the_page_of_a_task_is_held_and_then_in_use() -> None:
    """Point 13 (293, 318; the adversary after 322, 9): held on the node until the end the room
    names; once the node took the step that continues, **in use** there, with no end named; and
    nothing for a task that holds no page — before its first delivery, and once it is over."""
    from ela.executive import PageOf

    w = chained_world()
    task, steps, remote = await chain(w)
    assert await w.executor.page_of(task.id) is None, "nothing left yet"
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    assert await w.executor.page_of(task.id) is None, "a step out that continues nothing uses none"
    stand = await w.assignments.standing(task.id, steps[0].id)
    assert stand.assignment is not None
    await w.executor.begin(stand.assignment.id, remote.id)
    delivered = await w.executor.deliver(stand.assignment.id, remote.id, answered_held())

    assert await w.executor.page_of(task.id) == PageOf(remote.id, delivered.held)
    from ela.permissions import BROWSER_ACT, BROWSER_READ

    other, _ = await w.queued(
        BROWSER_READ,
        BROWSER_ACT,
        max_privacy=PrivacyLevel.TRUSTED,
        arguments=({}, {"continues": True}),
    )
    assert await w.executor.page_of(other.id) is None, "another task's page is not this one's"

    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, steps[1].id)
    assert stand.assignment is not None
    assert await w.executor.page_of(task.id) == PageOf(remote.id, delivered.held), "offered"
    await w.executor.begin(stand.assignment.id, remote.id)

    assert await w.executor.page_of(task.id) == PageOf(remote.id, None, in_use=True)

    await w.engine.cancel(task.id, reason="the end of the story")
    assert await w.executor.page_of(task.id) is None


async def test_without_a_room_or_a_plan_no_page_is_said() -> None:
    from tests.executive.support import world as plain_world

    w = plain_world()
    task, _ = await w.queued(ECHO.id)
    chained = chained_world()
    unplanned = await chained.engine.create(chained.intent())

    assert await w.executor.page_of(task.id) is None, "no room"
    assert await chained.executor.page_of(unplanned.id) is None, "no plan"


# ----------------------------------------------------------------------------------------
# A yes that lasts from its answer, and the page it keeps (M4.3b, ADR 0090; decision 377)
# ----------------------------------------------------------------------------------------

LASTS = timedelta(minutes=10)
"""How long a yes lasts here: not the default, so that two durations that differ are seen."""


async def asked_there(w: World) -> tuple[Any, Any, Any, Any, Any]:
    """The act that continues on the node has asked, and waits: the task, its steps, the node, the
    assignment that left the page, and the question."""
    task, steps, remote, _ = await first_delivered(w)
    left = (await w.assignments.standing(task.id, steps[0].id)).assignment
    assert left is not None
    run = await w.runner.run(task.id)
    assert run.outcome is RunOutcome.WAITING_APPROVAL
    return task, steps, remote, left, run.executions[-1].approval


async def yes(w: World, task: Any, approval: Any) -> datetime:
    await w.engine.approve(task.id, await w.answered(approval))
    return w.now


async def test_the_page_a_yes_keeps_ends_when_the_grant_the_run_writes_does() -> None:
    """One duration for the two: before the ``run`` the room counts it from the answer, after the
    ``run`` it reads the grant, and the two ends are one — by the executor that writes it."""
    w = chained_world(asks=True, authorization_ttl=LASTS)
    task, _, remote, _, approval = await asked_there(w)
    w.clock.advance(timedelta(seconds=20))
    answered = await yes(w, task, approval)
    assert w.pages is not None
    before = await w.pages.ends_on(task.id, remote.id)
    w.clock.advance(timedelta(seconds=20))

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.ASSIGNED
    (grant,) = [
        one
        for one in await w.store.for_capability(approval.capability_id)
        if one.approval_id == approval.id
    ]
    assert before == grant.expires_at == answered + LASTS
    assert await w.pages.ends_on(task.id, remote.id) == before


async def test_a_yes_over_when_the_run_comes_finds_no_page_and_the_step_fails() -> None:
    """The end of the yes let the page go — here the renewal of the node reads it —: the step that
    continues has nothing to continue on, and **no question comes back**, as for any page that is
    gone (291). For every other step an expired yes is asked again (ADR 0090 §1)."""
    w = chained_world(asks=True, authorization_ttl=LASTS)
    task, steps, remote, left, approval = await asked_there(w)
    await yes(w, task, approval)
    w.clock.advance(LASTS)
    assert w.pages is not None and await w.pages.tenure(left.id) is None
    await w.devices.heartbeat(remote.id)

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.FAILED
    assert NO_PAGE_TO_CONTINUE in (run.reason or "")
    assert await w.step_state(task.id, steps[1].id) is StepState.FAILED
    assert [one.id for one in await w.approvals.for_task(task.id)] == [approval.id]


async def test_a_grant_born_over_names_no_end_and_the_question_that_comes_back_keeps_its_ttl() -> (
    None
):
    """**What** ``_expiry`` **answers with a grant that is born already over** (decision 377): the
    ``run`` comes at the end of the yes, before the room looks at the clock. The room has the page
    still, the grant it reads is past its end, and a past end is no end (``ends_on``: ``None``): the
    question comes back, says why, and expires after its own TTL."""
    from ela.executive import ASKED
    from ela.executive.executor import DEFAULT_APPROVAL_TTL

    w = chained_world(asks=True, authorization_ttl=LASTS)
    task, _, remote, left, approval = await asked_there(w)
    answered = await yes(w, task, approval)
    w.clock.advance(LASTS)
    await w.devices.heartbeat(remote.id)
    assert w.pages is not None and await w.pages.keeps(task.id), "the room did not look yet"

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.WAITING_APPROVAL
    again = run.executions[-1].approval
    grant = run.executions[-1].authorization
    assert grant is not None and grant.expires_at == answered + LASTS == w.now
    assert again is not None and again.id != approval.id
    assert list(again.metadata[ASKED]["why"])[0].startswith("you said yes to this step")
    assert again.expires_at == w.now + DEFAULT_APPROVAL_TTL
    # The room of the Core, and only it: the node may have closed the page already (ADR 0082 §1).
    assert await w.pages.tenure(left.id) == again.expires_at
