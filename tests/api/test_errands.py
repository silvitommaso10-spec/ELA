"""A task ELA gave itself, seen from the routes (M15.4, ADR 0088 §1).

It is in none of the lists of the person's — what they asked for, what ended, what is due, how many
there are — and it is one page like every other for whoever has its id. Nobody makes it walk but
ELA, and **anybody stops it**.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from httpx import AsyncClient

from ela.composition import Ela
from ela.domain import CapabilityId, Task, TaskId, TaskState
from tests.api.support import Clocked, echo_plan, queued
from tests.domain.examples import AUDIT_EVENT

LEARN = CapabilityId("memory.learn")


async def _errand(ela: Ela, attempt: int, **fields: Any) -> Task:
    made = await ela.engine.create_errand(
        LEARN, about=str(AUDIT_EVENT.id), attempt=attempt, goal="Learn."
    )
    made = made.model_copy(update=fields)
    await ela.repository.save(made)
    return made


async def test_it_is_in_no_list_of_the_person_s(clocked: Clocked) -> None:
    client, ela, now = clocked.client, clocked.ela, clocked.clock.now()
    mine = await queued(client, echo_plan())
    await client.post(f"/tasks/{mine}/run")
    other = (await client.post("/tasks", json={"text": "una cosa da fare"})).json()["id"]
    soon = now + timedelta(minutes=1)
    alive = await _errand(ela, 1, state=TaskState.QUEUED, deadline=soon)
    ended = await _errand(ela, 2, state=TaskState.COMPLETED, finished_at=now + timedelta(hours=1))

    listed = (await client.get("/tasks")).json()
    assert [one["id"] for one in listed] == [mine, other]
    finished = (await client.get("/tasks/finished", params={"limit": 5})).json()
    assert ([one["id"] for one in finished["tasks"]], finished["total"]) == ([mine], 1)
    counted = (await client.get("/diagnostics")).json()["tasks"]
    assert counted == {"CREATED": 1, "COMPLETED": 1}
    around = await client.get("/context")
    assert other in around.text
    assert str(alive.id) not in around.text and str(ended.id) not in around.text
    work, due = around.json()["work"], around.json()["deadlines"]
    assert (work["shown"], work["total"], work["states"]) == (1, 1, {"CREATED": 1})
    assert (due["shown"], due["total"]) == (0, 0), "nothing of the person's is due"

    page = (await client.get(f"/tasks/{alive.id}")).json()
    assert (page["id"], page["goal"]) == (str(alive.id), "Learn.")


async def test_the_health_of_the_database_is_asked_of_every_task(
    client: AsyncClient, ela: Ela
) -> None:
    await _errand(ela, 1)
    assert (await client.get("/health")).status_code == 200


async def test_nobody_else_plans_it_or_makes_it_walk(client: AsyncClient, ela: Ela) -> None:
    """Who has its id would go round the turn and the month; the refusal comes before anything."""
    new = await _errand(ela, 1)
    ready = await _errand(ela, 2, state=TaskState.QUEUED)
    asked = {
        f"/tasks/{new.id}/plan": echo_plan(),
        f"/tasks/{new.id}/planning": None,
        f"/tasks/{new.id}/run": None,
        f"/tasks/{ready.id}/run": None,
    }
    for path, body in asked.items():
        answer = await client.post(path, json=body)
        assert (answer.status_code, answer.json()["error"]["code"]) == (409, "conflict"), path
        assert "ELA gave itself this task" in answer.json()["error"]["message"]
    for one in (new, ready):
        assert await ela.repository.get(one.id) == one
        assert await ela.repository.events(one.id) == ()


async def test_anybody_stops_it(client: AsyncClient, ela: Ela) -> None:
    task = await _errand(ela, 1, state=TaskState.QUEUED)
    answer = await client.post(f"/tasks/{task.id}/cancel", json={})
    assert answer.status_code == 200
    assert (await ela.repository.get(TaskId(task.id))).state is TaskState.CANCELLED
