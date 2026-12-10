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

from typing import Any

from ela.devices import LOCAL_DEVICE_ID
from ela.domain import ExecutionStatus, PrivacyLevel, StepState, TaskState
from ela.executive import Delivery, Envelope, RunOutcome, Verdict
from ela.ports import NO_PAGE_TO_CONTINUE
from tests.executive.support import OK, World, world
from tests.executive.test_verified_on_the_node import selected_on
from tests.permissions.support import CATALOGUE, ECHO

PLACE = "sito.example/modulo"


def chained_world() -> World:
    """The browsing world of ``test_verified_on_the_node.py``, with the room of the pages."""
    from ela.domain import CapabilityId as Id
    from ela.permissions import BROWSER_ACT, BROWSER_READ
    from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeTool, FakeVerifier

    clock, ids = FakeClock(), FakeIdGenerator()
    shaped = {"type": "object"}
    read_like = ECHO.model_copy(update={"id": Id(BROWSER_READ), "input_schema": shaped})
    act_like = ECHO.model_copy(update={"id": Id(BROWSER_ACT), "input_schema": shaped})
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
