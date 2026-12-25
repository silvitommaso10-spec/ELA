"""The questions of the sessions that work on a project, over the API (M14.7, ADR 0083 §9): what is
listed, one answer for ever, who may give it, and that the work goes on — after a restart too."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ela.api import create_app, security
from ela.api.security import SESSION_KEY_HEADER, SURFACES
from ela.composition import Ela, Settings, build, root
from ela.devices import LOCAL_USER
from ela.domain import (
    ANSWER_CHARS,
    AuditEventType,
    ProjectId,
    Question,
    QuestionCause,
    QuestionId,
)
from ela.testing.fakes import FakeProjectSession
from tests.api.support import AUTHORIZED, BASE
from tests.api.test_enrolment_page import GROUNDS, enrolled
from tests.api.test_security import a_node
from tests.composition.support import create_schema, database_url, declare

PROJECT = ProjectId(uuid.UUID(int=7))
TEXT = "Di che colore? <script>alert(1)</script>"
ANSWER = "verde come il prato"


@dataclass
class Served:
    ela: Ela
    app: FastAPI
    client: AsyncClient
    sessions: FakeProjectSession


@asynccontextmanager
async def serving(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Served]:
    """An ELA over the database already there, its start-up run, its sessions the fake's."""
    sessions = FakeProjectSession()
    monkeypatch.setattr(root, "_project_sessions", lambda *_: sessions)
    ela = await build(Settings.load())
    app = create_app(ela)
    try:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url=BASE, headers=AUTHORIZED
            ) as client,
        ):
            yield Served(ela, app, client, sessions)
    finally:
        await ela.aclose()


@pytest.fixture
async def served(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as one:
        yield one


async def a_question(served: Served, *, session: str = "s-1", days: int = 0) -> Question:
    question = Question(
        id=QuestionId(uuid.uuid4()),
        created_at=served.ela.clock.now() - timedelta(days=days),
        project_id=PROJECT,
        session_id=session,
        model="opus",
        cause=QuestionCause.OUTSIDE_NEEDED,
        text=TEXT,
        choices=("rosso", "verde"),
    )
    await served.ela.questions.add(question)
    return question


def path_of(question: Question) -> str:
    return f"/questions/{question.id}/answer"


async def legs(served: Served, how_many: int) -> list[Any]:
    async with asyncio.timeout(5):
        while len(await rows(served, AuditEventType.PROJECT_SESSION_ENDED)) < how_many:
            await asyncio.sleep(0.01)
    return served.sessions.legs


async def rows(served: Served, kind: AuditEventType) -> list[Any]:
    return [one for one in await served.ela.audit.read() if one.event_type is kind]


async def test_what_waits_is_listed_as_the_session_wrote_it(served: Served) -> None:
    assert (await served.client.get("/questions")).json() == []
    question = await a_question(served, days=400)
    (listed,) = (await served.client.get("/questions")).json()
    assert listed == {
        "id": str(question.id),
        "created_at": listed["created_at"],
        "project_id": str(PROJECT),
        "cause": "OUTSIDE_NEEDED",
        "text": TEXT,
        "choices": ["rosso", "verde"],
        "answer": None,
        "answered_at": None,
    }


async def test_an_answer_is_signed_by_the_user_and_the_work_goes_on(served: Served) -> None:
    question = await a_question(served)
    answered = await served.client.post(path_of(question), json={"answer": f"  {ANSWER} "})

    assert answered.status_code == 200
    assert answered.json()["answer"] == ANSWER
    assert (await served.client.get("/questions")).json() == []
    (leg,) = await legs(served, 1)
    assert (leg.project, leg.resume, leg.model) == (PROJECT, "s-1", "opus")
    assert TEXT in leg.prompt and ANSWER in leg.prompt
    kept = await served.ela.questions.get(question.id)
    assert kept.answered_by == LOCAL_USER.id and kept.heard_at is not None
    (row,) = await rows(served, AuditEventType.QUESTION_ANSWERED)
    assert row.actor == LOCAL_USER
    assert dict(row.payload) == {
        "question_id": str(question.id),
        "project_id": str(PROJECT),
        "session_id": "s-1",
    }
    assert ANSWER not in repr(await served.ela.audit.read())


async def test_a_second_answer_changes_nothing(served: Served) -> None:
    question = await a_question(served)
    await served.client.post(path_of(question), json={"answer": ANSWER})
    await legs(served, 1)
    for words in (ANSWER, "rosso"):
        again = await served.client.post(path_of(question), json={"answer": words})
        assert again.status_code == 409
        assert again.json()["error"]["code"] == "not_answerable"
    assert (await served.ela.questions.get(question.id)).answer == ANSWER
    assert len(await rows(served, AuditEventType.QUESTION_ANSWERED)) == 1
    assert len(served.sessions.legs) == 1


async def test_two_answers_at_once_leave_one_and_start_one_leg(served: Served) -> None:
    question = await a_question(served)
    sent = [
        served.client.post(path_of(question), json={"answer": words})
        for words in ("rosso", "verde", "blu")
    ]
    answers = await asyncio.gather(*sent)
    assert sorted(one.status_code for one in answers) == [200, 409, 409]
    (won,) = (one.json()["answer"] for one in answers if one.status_code == 200)
    (leg,) = await legs(served, 1)
    assert (await served.ela.questions.get(question.id)).answer == won and won in leg.prompt


async def test_the_work_waits_for_the_other_answers_of_its_session(served: Served) -> None:
    first, second = await a_question(served), await a_question(served)
    await a_question(served, session="another")
    await served.client.post(path_of(first), json={"answer": "rosso"})
    assert served.sessions.legs == []
    await served.client.post(path_of(second), json={"answer": "verde"})
    (leg,) = await legs(served, 1)
    assert leg.resume == "s-1"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"answer": ""},
        {"answer": "   "},
        {"answer": "x" * (ANSWER_CHARS + 1)},
        {"answer": "verde", "answered_by": "somebody"},
    ],
)
async def test_what_is_not_an_answer_is_refused(served: Served, body: dict[str, str]) -> None:
    question = await a_question(served)
    assert (await served.client.post(path_of(question), json=body)).status_code == 422
    assert (await served.ela.questions.get(question.id)).answer is None


async def test_a_question_nobody_asked_is_not_found(served: Served) -> None:
    answered = await served.client.post(f"/questions/{uuid.uuid4()}/answer", json={"answer": "x"})
    assert answered.status_code == 404


async def test_an_answer_ela_had_no_time_to_tell_is_told_at_the_next_start(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The order of the route is the proof: the answer is there before anything starts."""
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as before:
        question = await a_question(before)
        await before.ela.projects.stopped()
        answered = await before.client.post(path_of(question), json={"answer": ANSWER})
        assert answered.status_code == 200 and before.sessions.legs == []

    async with serving(monkeypatch) as after:
        (leg,) = await legs(after, 1)
        assert after.sessions.swept == 1
        assert leg.resume == "s-1" and ANSWER in leg.prompt


async def every_identity_but_the_core(served: Served) -> dict[str, dict[str, str]]:
    """The headers of whoever else ELA knows, each one real: enrolled, or minted, on this ELA."""
    code = await served.client.post("/nodes/enrollments", json={"privacy": "TRUSTED"})
    known = {
        "nobody": {},
        "a node": await a_node(served.client),
        "a code": {"Authorization": f"Bearer {code.json()['code']}"},
        "a guided session": {SESSION_KEY_HEADER: "x" * 40},
    }
    for ground in GROUNDS:
        cookie = await enrolled(served.app, served.client, ground)
        known[ground.surface.prefix] = {"Cookie": f"{ground.surface.cookie}={cookie}"}
    return known


async def test_only_the_user_answers(served: Served, monkeypatch: pytest.MonkeyPatch) -> None:
    """The pages of the console and of the phone get theirs in the second block: until then their
    cookie opens nothing here."""
    question = await a_question(served)
    known = await every_identity_but_the_core(served)
    assert {one.prefix for one in SURFACES} < set(known)
    monkeypatch.setattr(security, "from_this_machine", lambda request: True)
    async with AsyncClient(transport=ASGITransport(app=served.app), base_url=BASE) as anonymous:
        for who, headers in known.items():
            for method, path in (("GET", "/questions"), ("POST", path_of(question))):
                answer = await anonymous.request(
                    method, path, headers=headers, json={"answer": ANSWER}
                )
                assert answer.status_code == 401, f"{who} on {method} {path}"
                assert TEXT not in answer.text
    assert (await served.ela.questions.get(question.id)).answer is None
    assert served.sessions.legs == []
