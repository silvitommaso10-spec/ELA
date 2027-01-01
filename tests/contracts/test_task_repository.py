"""Contract of ``TaskRepository`` (spec §14, §15): tasks and their event trail, stored as given."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from random import Random
from uuid import UUID

import pytest

from ela.domain import (
    CapabilityId,
    PlanId,
    StepId,
    StepState,
    Task,
    TaskEvent,
    TaskEventId,
    TaskEventType,
    TaskId,
    TaskState,
)
from ela.ports import AlreadyExistsError, NotFoundError, TaskRepository
from ela.tasks.graph import STEP_EVENTS, TaskGraph, can_step_transition
from tests.domain.examples import TASK, TASK_EVENT, TASK_PLAN

OTHER_ID = TaskId(UUID("00000000-0000-4000-8000-000000000101"))
OTHER_TASK = TASK.model_copy(update={"id": OTHER_ID, "state": TaskState.QUEUED})
OTHER_EVENT = TASK_EVENT.model_copy(
    update={"id": TaskEventId(UUID("00000000-0000-4000-8000-000000000102"))}
)
CHILD = OTHER_TASK.model_copy(update={"parent_id": TASK.id})


async def test_add_then_get(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    assert await task_repository.get(TASK.id) == TASK


async def test_add_twice_is_rejected_and_the_first_stays(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    with pytest.raises(AlreadyExistsError):
        await task_repository.add(TASK.model_copy(update={"goal": "other"}))
    assert await task_repository.get(TASK.id) == TASK


async def test_get_unknown_is_not_found(task_repository: TaskRepository) -> None:
    with pytest.raises(NotFoundError):
        await task_repository.get(TASK.id)


async def test_save_replaces(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    changed = TASK.model_copy(update={"goal": "changed"})
    await task_repository.save(changed)
    assert await task_repository.get(TASK.id) == changed


async def test_save_unknown_is_not_found(task_repository: TaskRepository) -> None:
    with pytest.raises(NotFoundError):
        await task_repository.save(TASK)


async def test_child_after_parent_is_accepted(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.add(CHILD)
    assert await task_repository.get(CHILD.id) == CHILD


async def test_add_with_unknown_parent_is_not_found(task_repository: TaskRepository) -> None:
    """The parent must be stored first (§15): the miss names the parent, and nothing is written."""
    with pytest.raises(NotFoundError) as excinfo:
        await task_repository.add(CHILD)
    assert excinfo.value.key == TASK.id
    with pytest.raises(NotFoundError):
        await task_repository.get(CHILD.id)


async def test_save_with_unknown_parent_is_not_found(task_repository: TaskRepository) -> None:
    await task_repository.add(OTHER_TASK)
    with pytest.raises(NotFoundError) as excinfo:
        await task_repository.save(CHILD)
    assert excinfo.value.key == TASK.id
    assert await task_repository.get(OTHER_TASK.id) == OTHER_TASK


async def test_tasks_in_insertion_order_as_a_tuple(task_repository: TaskRepository) -> None:
    await task_repository.add(OTHER_TASK)
    await task_repository.add(TASK)
    tasks = await task_repository.tasks(errands=True)
    assert isinstance(tasks, tuple)
    assert tasks == (OTHER_TASK, TASK)


async def test_tasks_filtered_by_states(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.add(OTHER_TASK)
    assert await task_repository.tasks(states=frozenset({TaskState.QUEUED}), errands=True) == (
        OTHER_TASK,
    )
    assert await task_repository.tasks(states=frozenset({TaskState.COMPLETED}), errands=True) == ()
    assert await task_repository.tasks(states=frozenset(), errands=True) == ()
    both = frozenset({TaskState.PLANNING, TaskState.QUEUED})
    assert await task_repository.tasks(states=both, errands=True) == (TASK, OTHER_TASK)


async def test_tasks_limit_keeps_the_first_in_insertion_order(
    task_repository: TaskRepository,
) -> None:
    await task_repository.add(OTHER_TASK)
    await task_repository.add(TASK)
    assert await task_repository.tasks(limit=1, errands=True) == (OTHER_TASK,)
    assert await task_repository.tasks(limit=10, errands=True) == (OTHER_TASK, TASK)


@pytest.mark.parametrize("limit", [0, -1])
async def test_a_non_positive_limit_is_a_callers_bug(
    task_repository: TaskRepository, limit: int
) -> None:
    """``limit`` is ``None`` or >= 1 (review M2.1): never an empty answer to a wrong question."""
    await task_repository.add(TASK)
    with pytest.raises(ValueError):
        await task_repository.tasks(limit=limit, errands=True)


async def test_tasks_limit_applies_after_the_filter(task_repository: TaskRepository) -> None:
    await task_repository.add(OTHER_TASK)
    await task_repository.add(TASK)
    queued = frozenset({TaskState.PLANNING})
    assert await task_repository.tasks(states=queued, limit=1, errands=True) == (TASK,)


async def test_count_is_by_state_and_never_zero(task_repository: TaskRepository) -> None:
    """One entry per state that has at least one task, never one at zero (ADR 0025 §2)."""
    await task_repository.add(TASK)  # PLANNING
    await task_repository.add(OTHER_TASK)  # QUEUED

    counted = await task_repository.count(errands=True)

    assert counted == {TaskState.PLANNING: 1, TaskState.QUEUED: 1}
    assert TaskState.COMPLETED not in counted


async def test_count_of_an_empty_repository_is_an_empty_mapping(
    task_repository: TaskRepository,
) -> None:
    assert await task_repository.count(errands=True) == {}


async def test_count_counts_and_does_not_sample(task_repository: TaskRepository) -> None:
    """Three tasks in one state come back as a three, not as three rows."""
    for index in range(3):
        await task_repository.add(
            TASK.model_copy(
                update={
                    "id": TaskId(UUID(f"00000000-0000-4000-8000-00000000011{index}")),
                    "state": TaskState.QUEUED,
                }
            )
        )

    assert await task_repository.count(errands=True) == {TaskState.QUEUED: 3}


async def test_count_filtered_by_states(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.add(OTHER_TASK)

    assert await task_repository.count(states=frozenset({TaskState.QUEUED}), errands=True) == {
        TaskState.QUEUED: 1
    }
    assert await task_repository.count(states=frozenset({TaskState.COMPLETED}), errands=True) == {}
    both = frozenset({TaskState.PLANNING, TaskState.QUEUED})
    assert await task_repository.count(states=both, errands=True) == {
        TaskState.PLANNING: 1,
        TaskState.QUEUED: 1,
    }


async def test_count_of_no_state_is_the_one_case_that_differs_from_none(
    task_repository: TaskRepository,
) -> None:
    """A question about no state answers with nothing; ``None`` asks about all of them."""
    await task_repository.add(TASK)

    assert await task_repository.count(states=frozenset(), errands=True) == {}
    assert await task_repository.count(states=None, errands=True) == {TaskState.PLANNING: 1}


async def test_count_agrees_with_tasks(task_repository: TaskRepository) -> None:
    """The cheap answer and the expensive one say the same thing, which is the whole point."""
    await task_repository.add(TASK)
    await task_repository.add(OTHER_TASK)

    counted = await task_repository.count(errands=True)
    loaded: dict[TaskState, int] = {}
    for task in await task_repository.tasks(errands=True):
        loaded[task.state] = loaded.get(task.state, 0) + 1

    assert counted == loaded


async def test_new_task_has_no_events(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    assert await task_repository.events(TASK.id) == ()


async def test_events_in_append_order(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.append_event(OTHER_EVENT)
    await task_repository.append_event(TASK_EVENT)
    events = await task_repository.events(TASK.id)
    assert isinstance(events, tuple)
    assert events == (OTHER_EVENT, TASK_EVENT)


async def test_event_for_unknown_task_is_not_found(task_repository: TaskRepository) -> None:
    with pytest.raises(NotFoundError):
        await task_repository.append_event(TASK_EVENT)


async def test_duplicate_event_is_rejected(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.append_event(TASK_EVENT)
    with pytest.raises(AlreadyExistsError):
        await task_repository.append_event(TASK_EVENT)
    assert await task_repository.events(TASK.id) == (TASK_EVENT,)


async def test_events_of_unknown_task_is_not_found(task_repository: TaskRepository) -> None:
    with pytest.raises(NotFoundError):
        await task_repository.events(TASK.id)


# --------------------------------------------------------------------------------------
# Plans (M3.1, ADR 0008): one per task, stored once, read back with its steps
# --------------------------------------------------------------------------------------

OTHER_PLAN = TASK_PLAN.model_copy(
    update={"id": PlanId(UUID("00000000-0000-4000-8000-000000000103")), "task_id": OTHER_ID}
)


async def test_add_plan_then_plan(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.add_plan(TASK_PLAN)
    assert await task_repository.plan(TASK.id) == TASK_PLAN


async def test_add_plan_for_unknown_task_is_not_found(task_repository: TaskRepository) -> None:
    with pytest.raises(NotFoundError) as excinfo:
        await task_repository.add_plan(TASK_PLAN)
    assert excinfo.value.key == TASK.id


async def test_second_plan_for_the_same_task_is_rejected(task_repository: TaskRepository) -> None:
    """One plan per task: replanning is not a thing in v0.1 (ADR 0004)."""
    await task_repository.add(TASK)
    await task_repository.add_plan(TASK_PLAN)
    another = OTHER_PLAN.model_copy(update={"task_id": TASK.id})
    with pytest.raises(AlreadyExistsError):
        await task_repository.add_plan(another)
    assert await task_repository.plan(TASK.id) == TASK_PLAN


async def test_same_plan_id_on_another_task_is_rejected(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.add(OTHER_TASK)
    await task_repository.add_plan(TASK_PLAN)
    with pytest.raises(AlreadyExistsError):
        await task_repository.add_plan(TASK_PLAN.model_copy(update={"task_id": OTHER_ID}))
    with pytest.raises(NotFoundError):
        await task_repository.plan(OTHER_ID)


async def test_plan_of_a_task_without_one_is_not_found(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    with pytest.raises(NotFoundError) as excinfo:
        await task_repository.plan(TASK.id)
    assert excinfo.value.key == TASK.id


async def test_plan_of_unknown_task_is_not_found(task_repository: TaskRepository) -> None:
    with pytest.raises(NotFoundError):
        await task_repository.plan(TASK.id)


async def test_plans_belong_to_their_task(task_repository: TaskRepository) -> None:
    await task_repository.add(TASK)
    await task_repository.add(OTHER_TASK)
    await task_repository.add_plan(TASK_PLAN)
    await task_repository.add_plan(OTHER_PLAN)
    assert await task_repository.plan(TASK.id) == TASK_PLAN
    assert await task_repository.plan(OTHER_ID) == OTHER_PLAN


# ----------------------------------------------------------------------------------------
# ``due`` and ``due_count`` (M10.4, ADR 0032 §9): the question ``tasks`` cannot answer
# ----------------------------------------------------------------------------------------

LATER = TASK.model_copy(
    update={
        "id": TaskId(UUID("00000000-0000-4000-8000-000000000201")),
        "state": TaskState.QUEUED,
        "deadline": datetime(2026, 9, 10, 9, 0, tzinfo=UTC),
    }
)
SOONER = TASK.model_copy(
    update={
        "id": TaskId(UUID("00000000-0000-4000-8000-000000000202")),
        "state": TaskState.QUEUED,
        "deadline": datetime(2026, 9, 9, 9, 0, tzinfo=UTC),
    }
)
UNDATED = TASK.model_copy(
    update={"id": TaskId(UUID("00000000-0000-4000-8000-000000000203")), "deadline": None}
)


async def test_due_orders_by_deadline_and_not_by_insertion(
    task_repository: TaskRepository,
) -> None:
    """The one order that is not insertion order, which is why it is a member of its own."""
    await task_repository.add(LATER)
    await task_repository.add(SOONER)

    assert [task.id for task in await task_repository.due(errands=True)] == [SOONER.id, LATER.id]
    assert [task.id for task in await task_repository.tasks(errands=True)] == [LATER.id, SOONER.id]


async def test_due_leaves_out_a_task_with_no_deadline(task_repository: TaskRepository) -> None:
    """Not sorted to the end: a task with no deadline is not a late one (ADR 0032 §9)."""
    await task_repository.add(SOONER)
    await task_repository.add(UNDATED)

    assert [task.id for task in await task_repository.due(errands=True)] == [SOONER.id]
    assert await task_repository.due_count(errands=True) == 1


async def test_due_ties_fall_back_to_insertion_order(task_repository: TaskRepository) -> None:
    """Two tasks due at the same instant come back stably, never in whatever order the rows are."""
    first = LATER.model_copy(update={"deadline": SOONER.deadline})
    await task_repository.add(first)
    await task_repository.add(SOONER)

    assert [task.id for task in await task_repository.due(errands=True)] == [first.id, SOONER.id]


async def test_due_filters_by_state_and_limits_after_filtering(
    task_repository: TaskRepository,
) -> None:
    await task_repository.add(SOONER)
    await task_repository.add(LATER.model_copy(update={"state": TaskState.COMPLETED}))

    live = frozenset({TaskState.QUEUED})
    assert [task.id for task in await task_repository.due(states=live, errands=True)] == [SOONER.id]
    assert await task_repository.due_count(states=live, errands=True) == 1
    assert len(await task_repository.due(limit=1, errands=True)) == 1


async def test_due_of_an_empty_frozenset_asks_about_no_state_at_all(
    task_repository: TaskRepository,
) -> None:
    """The one case where ``frozenset()`` and ``None`` differ, as for ``tasks`` and ``count``."""
    await task_repository.add(SOONER)

    assert await task_repository.due(states=frozenset(), errands=True) == ()
    assert await task_repository.due_count(states=frozenset(), errands=True) == 0
    assert await task_repository.due(states=None, errands=True) != ()


async def test_due_rejects_a_non_positive_limit(task_repository: TaskRepository) -> None:
    with pytest.raises(ValueError):
        await task_repository.due(limit=0, errands=True)
    with pytest.raises(ValueError):
        await task_repository.due(limit=-1, errands=True)


async def test_due_count_counts_without_the_limit_that_due_applies(
    task_repository: TaskRepository,
) -> None:
    """The whole reason ``due_count`` exists: twenty of a hundred must be able to say a hundred."""
    await task_repository.add(SOONER)
    await task_repository.add(LATER)

    assert len(await task_repository.due(limit=1, errands=True)) == 1
    assert await task_repository.due_count(errands=True) == 2


async def test_due_count_of_an_empty_repository_is_zero(task_repository: TaskRepository) -> None:
    assert await task_repository.due_count(errands=True) == 0


# ----------------------------------------------------------------------------------------
# ``finished`` (M17.2b, ADR 0049): the last to finish first — a question with a name of its own
# ----------------------------------------------------------------------------------------

FINAL = frozenset(
    {
        TaskState.COMPLETED,
        TaskState.FAILED,
        TaskState.CANCELLED,
        TaskState.DENIED,
        TaskState.EXPIRED,
    }
)
"""The five final states, written out: a contract test does not read the code it holds to."""


def ended(number: int, state: TaskState, hour: int | None) -> Task:
    """A task in ``state`` that finished at ``hour`` o'clock — or, with ``None``, without an hour:
    what a task finished before M17.2b whose final event was lost looks like (ADR 0015 §8)."""
    return TASK.model_copy(
        update={
            "id": TaskId(UUID(f"00000000-0000-4000-8000-{number:012d}")),
            "state": state,
            "finished_at": None if hour is None else datetime(2026, 9, 26, hour, 0, tzinfo=UTC),
        }
    )


async def test_finished_puts_the_last_to_finish_first_even_if_it_was_born_first(
    task_repository: TaskRepository,
) -> None:
    """The case of M13.2: a long command, created before a short one, finishes after it."""
    long_one = ended(301, TaskState.FAILED, 12)
    short_one = ended(302, TaskState.COMPLETED, 10)
    await task_repository.add(long_one)
    await task_repository.add(short_one)

    found = await task_repository.finished(states=FINAL, limit=10, errands=True)

    assert [task.id for task in found] == [long_one.id, short_one.id]
    assert [task.id for task in await task_repository.tasks(errands=True)] == [
        long_one.id,
        short_one.id,
    ]


async def test_finished_breaks_a_tie_with_the_last_inserted_first(
    task_repository: TaskRepository,
) -> None:
    """Two outcomes at the same instant come back stably, never in whatever order the rows are."""
    first = ended(311, TaskState.COMPLETED, 9)
    second = ended(312, TaskState.CANCELLED, 9)
    await task_repository.add(first)
    await task_repository.add(second)

    found = await task_repository.finished(states=FINAL, limit=10, errands=True)

    assert [task.id for task in found] == [second.id, first.id]


async def test_finished_puts_a_task_without_its_hour_last_and_not_out(
    task_repository: TaskRepository,
) -> None:
    """A final state without an hour is at the bottom of the list, never missing from it."""
    unhoured = ended(321, TaskState.DENIED, None)
    houred = ended(322, TaskState.EXPIRED, 8)
    await task_repository.add(unhoured)
    await task_repository.add(houred)

    found = await task_repository.finished(states=FINAL, limit=10, errands=True)

    assert [task.id for task in found] == [houred.id, unhoured.id]


async def test_finished_keeps_only_the_states_asked(task_repository: TaskRepository) -> None:
    await task_repository.add(OTHER_TASK)
    await task_repository.add(ended(331, TaskState.COMPLETED, 7))

    found = await task_repository.finished(states=FINAL, limit=10, errands=True)

    assert [task.state for task in found] == [TaskState.COMPLETED]
    assert await task_repository.finished(states=frozenset(), limit=10, errands=True) == ()


async def test_finished_limit_keeps_the_last_to_finish(task_repository: TaskRepository) -> None:
    """``tasks`` keeps the first N; ``finished`` keeps the most recent, which is the point of it."""
    for number, hour in ((341, 6), (342, 11), (343, 8)):
        await task_repository.add(ended(number, TaskState.COMPLETED, hour))

    found = await task_repository.finished(states=FINAL, limit=2, errands=True)

    assert [task.finished_at.hour for task in found if task.finished_at is not None] == [11, 8]


async def test_a_task_set_apart_is_left_out_with_its_children_before_the_cut(
    task_repository: TaskRepository,
) -> None:
    """M14.7, ADR 0084 §9: neither in what is shown nor in how many they are — and what has no
    parent, or another one, stays."""
    kept, born = ended(351, TaskState.COMPLETED, 6), ended(352, TaskState.COMPLETED, 7)
    other = ended(353, TaskState.COMPLETED, 8)
    leg = ended(354, TaskState.FAILED, 10).model_copy(update={"parent_id": born.id})
    child = ended(355, TaskState.FAILED, 9).model_copy(update={"parent_id": other.id})
    for one in (kept, born, other, leg, child):
        await task_repository.add(one)
    apart = frozenset({born.id})

    found = await task_repository.finished(states=FINAL, limit=2, apart=apart, errands=True)

    assert [task.id for task in found] == [child.id, other.id]
    assert await task_repository.count(states=FINAL, apart=apart, errands=True) == {
        TaskState.COMPLETED: 2,
        TaskState.FAILED: 1,
    }
    assert sum((await task_repository.count(states=FINAL, errands=True)).values()) == 5
    assert await task_repository.count(apart=apart, errands=True) == await task_repository.count(
        states=FINAL, apart=apart, errands=True
    )


async def test_finished_rejects_a_non_positive_limit(task_repository: TaskRepository) -> None:
    with pytest.raises(ValueError):
        await task_repository.finished(states=FINAL, limit=0, errands=True)
    with pytest.raises(ValueError):
        await task_repository.finished(states=FINAL, limit=-1, errands=True)


async def test_the_hour_of_an_outcome_is_stored_and_read_back(
    task_repository: TaskRepository,
) -> None:
    """Round trip: what ``transition`` wrote is what the next reader gets."""
    task = ended(351, TaskState.FAILED, 13)
    await task_repository.add(task)

    assert await task_repository.get(task.id) == task


# What ELA gave itself (M15.4, ADR 0088 §1) --------------------------------------------------------

LEARNING = CapabilityId("memory.learn")


def _of_ela(number: int, **fields: object) -> Task:
    """An errand that looks like ``TASK`` in everything else."""
    own = {
        "id": TaskId(UUID(f"00000000-0000-4000-8000-0000000009{number:02d}")),
        "errand": LEARNING,
    }
    return TASK.model_copy(update=own | fields)


async def test_an_errand_is_stored_with_what_it_is_for(task_repository: TaskRepository) -> None:
    errand = _of_ela(1)
    await task_repository.add(errand)
    assert (await task_repository.get(errand.id)).errand == LEARNING
    await task_repository.save(errand.model_copy(update={"state": TaskState.QUEUED}))
    assert (await task_repository.get(errand.id)).errand == LEARNING
    await task_repository.add(TASK)
    assert (await task_repository.get(TASK.id)).errand is None


async def test_who_lists_the_tasks_says_whether_it_wants_the_errands(
    task_repository: TaskRepository,
) -> None:
    """In every list and every count, and **before the cut**: the errands come first here in every
    order, and a list of one that took them out after would be empty."""
    hour = datetime(2026, 9, 1, tzinfo=UTC)
    over = {"state": TaskState.COMPLETED, "deadline": hour, "finished_at": hour}
    mine = TASK.model_copy(update=over)
    own = _of_ela(1, **over | {"finished_at": hour + timedelta(hours=1)})
    own = own.model_copy(update={"deadline": hour - timedelta(hours=1)})
    await task_repository.add(own)
    await task_repository.add(mine)
    final = frozenset({TaskState.COMPLETED})

    for states in (None, final):
        assert await task_repository.tasks(states=states, limit=1, errands=False) == (mine,)
        assert await task_repository.tasks(states=states, errands=True) == (own, mine)
        assert await task_repository.due(states=states, limit=1, errands=False) == (mine,)
        assert await task_repository.due(states=states, errands=True) == (own, mine)
        assert await task_repository.due_count(states=states, errands=False) == 1
        assert await task_repository.due_count(states=states, errands=True) == 2
        counted = await task_repository.count(states=states, errands=False)
        assert counted == {TaskState.COMPLETED: 1}
        counted = await task_repository.count(states=states, errands=True)
        assert counted == {TaskState.COMPLETED: 2}
    assert await task_repository.finished(states=final, limit=1, errands=False) == (mine,)
    assert await task_repository.finished(states=final, limit=2, errands=True) == (own, mine)
    apart = frozenset({TASK.id})
    assert await task_repository.finished(states=final, limit=2, apart=apart, errands=False) == ()
    assert await task_repository.count(apart=apart, errands=False) == {}


MOVES = frozenset(STEP_EVENTS)
STEPS = tuple(StepId(UUID(f"00000000-0000-4000-8000-0000000008{one:02d}")) for one in range(3))


def _event(number: int, task: Task, kind: TaskEventType, step: StepId | None) -> TaskEvent:
    own = {
        "id": TaskEventId(UUID(int=number)),
        "task_id": task.id,
        "event_type": kind,
        "step_id": step,
    }
    return TASK_EVENT.model_copy(update=own)


async def test_a_step_left_running_is_found_whoever_the_task_was_for(
    task_repository: TaskRepository,
) -> None:
    """The step that started last is not the only one that counts: here the first is open and the
    second is not. And a task that is alive is not a task left open."""
    open_, closed = TASK.model_copy(update={"state": TaskState.FAILED}), _of_ela(1)
    alive, errand = _of_ela(2), _of_ela(3, state=TaskState.CANCELLED)
    closed = closed.model_copy(update={"state": TaskState.COMPLETED})
    for task in (errand, open_, closed, alive):
        await task_repository.add(task)
    started, done = TaskEventType.STEP_STARTED, TaskEventType.STEP_COMPLETED
    happened = [
        (open_, started, STEPS[0]),
        (open_, started, STEPS[1]),
        (open_, done, STEPS[1]),
        (open_, TaskEventType.STATE_CHANGED, None),
        (closed, started, STEPS[0]),
        (closed, done, STEPS[0]),
        (alive, started, STEPS[0]),
        (errand, started, STEPS[2]),
    ]
    for number, one in enumerate(happened, 1):
        await task_repository.append_event(_event(number, *one))
    ended = frozenset({TaskState.FAILED, TaskState.COMPLETED, TaskState.CANCELLED})

    found = await task_repository.left_running(states=ended, moves=MOVES)
    assert found == (errand.id, open_.id)
    only = frozenset({TaskState.FAILED})
    assert await task_repository.left_running(states=only, moves=MOVES) == (open_.id,)
    assert await task_repository.left_running(states=frozenset(), moves=MOVES) == ()


async def test_what_is_left_running_is_what_the_graph_folds(
    task_repository: TaskRepository,
) -> None:
    """Forty trails at random, of every path the graph allows, and the two answers side by side
    (point 198): a start-up that asked the database and missed one would leave its step open for
    ever, and one that found one too many would close a step that is closed."""
    chance, number, expected = Random(198), 0, []
    for at in range(40):
        plan = TASK_PLAN.model_copy(
            update={
                "id": PlanId(UUID(int=5000 + at)),
                "task_id": TaskId(UUID(int=7000 + at)),
                "steps": tuple(
                    TASK_PLAN.steps[0].model_copy(update={"id": step, "dependencies": ()})
                    for step in STEPS
                ),
            }
        )
        task = TASK.model_copy(update={"id": plan.task_id, "state": TaskState.FAILED})
        await task_repository.add(task)
        graph, trail = TaskGraph.from_plan(plan), []
        for _ in range(chance.randrange(9)):
            states = graph.states(trail)
            legal = [
                (kind, step)
                for step in STEPS
                for kind, target in STEP_EVENTS.items()
                if can_step_transition(states[step], target)
            ]
            if not legal:
                break
            number += 1
            trail.append(_event(number, task, *chance.choice(legal)))
            await task_repository.append_event(trail[-1])
        if StepState.RUNNING in graph.states(trail).values():
            expected.append(task.id)

    found = await task_repository.left_running(states=frozenset({TaskState.FAILED}), moves=MOVES)
    assert found == tuple(expected)
    assert 10 < len(expected) < 35  # both answers are really asked for
