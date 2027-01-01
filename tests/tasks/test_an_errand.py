"""A task ELA gives itself (M15.4, ADR 0088 §1): born once for each attempt, of nobody's asking."""

from __future__ import annotations

from ela.domain import ActorKind, AuditEventType, CapabilityId, PrivacyLevel, TaskState
from ela.tasks.engine import OPERATIONS, TASK_NAMESPACE, child_id, errand_id
from tests.tasks.support import ORPHAN_AFTER, Harness, created, h

__all__ = ["h"]

LEARN = CapabilityId("memory.learn")
ABOUT = str(TASK_NAMESPACE)


async def test_an_errand_says_what_it_is_for_and_is_nobody_s_request(h: Harness) -> None:
    task = await h.engine.create_errand(LEARN, about=ABOUT, attempt=1, goal="Learn.")

    assert task == await h.repository.get(task.id)
    assert (task.errand, task.state, task.goal) == (LEARN, TaskState.CREATED, "Learn.")
    assert (task.parent_id, task.intent_id, task.deadline) == (None, None, None)
    assert task.max_privacy is PrivacyLevel.LOCAL_ONLY


async def test_it_is_born_once_for_each_attempt(h: Harness) -> None:
    """Who asks again, after a fall too, finds it as it is; another attempt is another task."""
    first = await h.engine.create_errand(LEARN, about=ABOUT, attempt=1, goal="Learn.")
    await h.engine.start_planning(first.id)

    again = await h.engine.create_errand(LEARN, about=ABOUT, attempt=1, goal="Something else.")
    second = await h.engine.create_errand(LEARN, about=ABOUT, attempt=2, goal="Learn.")

    assert (again.id, again.state, again.goal) == (first.id, TaskState.PLANNING, "Learn.")
    assert second.id != first.id
    born = [one.task_id for one in await h.audit.read() if "attempt" in one.payload]
    assert born == [first.id, second.id]


async def test_its_id_says_what_about_what_and_which_time() -> None:
    mine = errand_id(LEARN, ABOUT, 1)
    others = {
        errand_id(CapabilityId("memory.supersede"), ABOUT, 1),
        errand_id(LEARN, "abcd2345", 1),
        errand_id(LEARN, ABOUT, 2),
        child_id(mine, "memory.learn"),
    }
    assert mine == errand_id(LEARN, ABOUT, 1)
    assert len(others | {mine}) == 5


async def test_the_audit_says_the_id_of_what_it_is_about_and_no_word(h: Harness) -> None:
    task = await h.engine.create_errand(LEARN, about=ABOUT, attempt=3, goal="Learn.")

    audit = (await h.audit.read())[-1]
    assert (audit.event_type, audit.task_id) == (AuditEventType.TASK_CREATED, task.id)
    assert audit.actor.kind is not ActorKind.USER
    assert dict(audit.payload) == {
        "operation": "create_errand",
        "errand": LEARN,
        "about": ABOUT,
        "attempt": 3,
        "goal": "Learn.",
        "max_privacy": PrivacyLevel.LOCAL_ONLY.value,
    }
    assert "create_errand" not in OPERATIONS  # like ``create``: it moves no state


async def test_every_other_task_says_it_is_for_nothing(h: Harness) -> None:
    asked = await created(h)
    child = await h.engine.create_child(asked.id, key="planning", goal="g")
    assert (asked.errand, child.errand) == (None, None)


async def test_an_errand_left_walking_is_closed_at_a_start_like_every_other(h: Harness) -> None:
    """It is in no list of the person's, and a fall closes it all the same."""
    task = await h.engine.create_errand(LEARN, about=ABOUT, attempt=1, goal="Learn.")
    for state in (TaskState.PLANNING, TaskState.QUEUED, TaskState.EXECUTING):
        stored = await h.repository.get(task.id)
        await h.repository.save(stored.model_copy(update={"state": state}))

    h.clock.advance(ORPHAN_AFTER)
    found = await h.engine.recover()

    assert task.id in {one.id for one in found.failed}
    assert (await h.repository.get(task.id)).state is TaskState.FAILED
