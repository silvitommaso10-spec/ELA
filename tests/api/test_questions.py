"""The questions of the sessions that work on a project, over the API (M14.7, ADR 0083 §9): what is
listed, one answer for ever, who may give it, and that the work goes on — after a restart too."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import (
    AsyncIterator,
)
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from ela.api import security
from ela.api.security import SESSION_KEY_HEADER, SURFACES
from ela.devices import LOCAL_USER
from ela.domain import (
    ANSWER_CHARS,
    AuditEventType,
    ChangeAsked,
    ErrorMetadata,
    ModelChosen,
    PlanApproved,
    Question,
    QuestionCause,
)
from ela.executive.moves import plan_of
from ela.ports import AskedQuestion
from tests.api.projects import PATIENCE, Served, serving
from tests.api.support import BASE
from tests.api.test_enrolment_page import GROUNDS, enrolled
from tests.api.test_security import a_node
from tests.composition.support import create_schema, database_url, declare
from tests.executive.rig import asks, done, judged, planned

TEXT = "Di che colore? <script>alert(1)</script>"
ANSWER = "verde come il prato"


@pytest.fixture
async def served(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as one:
        yield one


async def questions(served: Served, *, many: int = 1) -> tuple[Question, ...]:
    """What the session of a project asks before it has a plan; it has one when it is told."""
    ask = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, TEXT, ("rosso", "verde"))
    before = {one.id for one in await served.ela.questions.open()}
    served.sessions.ends = [asks(*[ask] * many, session="s-1"), planned(session="s-1")]
    project = await served.ela.projects.begin("una pagina", None)
    assert not isinstance(project, ErrorMetadata), project
    chosen = ModelChosen(model="opus", by=str(LOCAL_USER.id))
    await served.ela.projects.take(project, chosen, LOCAL_USER)
    await served.still(project, lambda: len(served.sessions.ends) == 1)
    return tuple(one for one in await served.ela.questions.open() if one.id not in before)


async def a_question(served: Served) -> Question:
    (one,) = await questions(served)
    return one


async def listed_now(served: Served) -> Any:
    """The questions that wait; and every project was read."""
    page = (await served.client.get("/questions")).json()
    assert page["unreadable"] == []
    return page["questions"]


def path_of(question: Question) -> str:
    return f"/questions/{question.id}/answer"


async def legs(served: Served, how_many: int) -> list[Any]:
    async with asyncio.timeout(PATIENCE):
        while len(await rows(served, AuditEventType.PROJECT_SESSION_ENDED)) < how_many:
            await asyncio.sleep(0.01)
    return served.sessions.legs


async def rows(served: Served, kind: AuditEventType) -> list[Any]:
    return [one for one in await served.ela.audit.read() if one.event_type is kind]


async def test_what_waits_is_listed_as_the_session_wrote_it(served: Served) -> None:
    assert await listed_now(served) == []
    question = await a_question(served)
    (listed,) = await listed_now(served)
    assert listed == {
        "id": str(question.id),
        "created_at": listed["created_at"],
        "project_id": str(question.project_id),
        "by_ela": False,
        "has_a_yes": False,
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
    assert answered.json()["taken"] == "words" and "your own words" in answered.json()["what"]
    assert await listed_now(served) == []
    _, leg = await legs(served, 2)
    assert (leg.project, leg.resume, leg.model) == (question.project_id, "s-1", "opus")
    assert TEXT in leg.prompt and ANSWER in leg.prompt
    kept = await served.ela.questions.get(question.id)
    assert kept.answered_by == LOCAL_USER.id and kept.heard_at is not None
    (row,) = await rows(served, AuditEventType.QUESTION_ANSWERED)
    assert row.actor == LOCAL_USER
    assert dict(row.payload) == {
        "question_id": str(question.id),
        "project_id": str(question.project_id),
        "session_id": "s-1",
    }
    assert ANSWER not in repr(await served.ela.audit.read())


async def test_the_number_of_a_choice_is_the_choice(served: Served) -> None:
    question = await a_question(served)
    said = (await served.client.post(path_of(question), json={"answer": "2"})).json()
    assert (said["answer"], said["taken"]) == ("verde", "choice") and "number 2" in said["what"]
    _, leg = await legs(served, 2)
    assert "verde" in leg.prompt


async def test_a_number_that_is_not_there_does_not_use_the_answer_up(served: Served) -> None:
    question = await a_question(served)
    wrong = await served.client.post(path_of(question), json={"answer": "3"})
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "invalid"
    assert "nothing was answered" in wrong.json()["error"]["message"]
    assert (await served.ela.questions.get(question.id)).answer is None
    assert [one["id"] for one in await listed_now(served)] == [str(question.id)]
    assert await rows(served, AuditEventType.QUESTION_ANSWERED) == []
    right = await served.client.post(path_of(question), json={"answer": "1"})
    assert right.json()["answer"] == "rosso"


async def a_look(served: Served) -> Question:
    """ELA's question at the second stage of a roadmap, that has something to look at."""
    served.sessions.ends = [planned(), done(), judged(), done("second"), judged()]
    project = await served.ela.projects.begin("una pagina", None)
    assert not isinstance(project, ErrorMetadata), project
    chosen = ModelChosen(model="opus", by=str(LOCAL_USER.id))
    await served.ela.projects.take(project, chosen, LOCAL_USER)
    await served.still(project)
    proposed = plan_of((await served.ela.projects.standing(project)).events)
    assert proposed is not None
    yes = PlanApproved(fingerprint=proposed.fingerprint, by=str(LOCAL_USER.id))
    await served.ela.projects.take(project, yes, LOCAL_USER)
    await served.still(project)
    (look,) = (await served.ela.projects.waiting()).questions
    return look


@pytest.mark.parametrize(
    ("body", "how", "says"),
    [
        ({"answer": "1"}, "yes", "as you want it"),
        ({"answer": "va bene"}, "words", "not as a yes"),
        ({"gesture": "yes"}, "yes", "as you want it"),
        ({"answer": "va bene", "gesture": "words"}, "words", "not as a yes"),
    ],
)
async def test_ela_says_whether_it_took_an_answer_for_a_yes(
    served: Served, body: dict[str, str], how: str, says: str
) -> None:
    look = await a_look(served)
    said = (await served.client.post(path_of(look), json=body)).json()
    assert said["taken"] == how and says in said["what"] and "stage 2" in said["what"]


@pytest.mark.parametrize("words", ["1", " 1. ", "1)", "it is fine", "It is fine."])
async def test_a_yes_is_not_written_where_one_says_what_to_change(
    served: Served, words: str
) -> None:
    """Two gestures (decision 126): the page has a button for the yes, and what is written in the
    field of the changes is a change. Nothing is guessed, and the one answer is not used up."""
    look = await a_look(served)
    wrong = await served.client.post(path_of(look), json={"answer": words, "gesture": "words"})
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "invalid"
    assert "nothing was answered" in wrong.json()["error"]["message"]
    assert (await served.ela.questions.get(look.id)).answer is None
    done_ = await served.client.post(path_of(look), json={"gesture": "yes"})
    assert done_.json()["answer"] == "it is fine"


async def test_there_is_no_yes_to_say_to_a_session(served: Served) -> None:
    question = await a_question(served)
    wrong = await served.client.post(path_of(question), json={"gesture": "yes"})
    assert wrong.status_code == 422 and "nothing was answered" in wrong.json()["error"]["message"]
    assert (await served.ela.questions.get(question.id)).answer is None
    # And the field of the words takes the number of a choice for what it is.
    said = await served.client.post(path_of(question), json={"answer": "2", "gesture": "words"})
    assert (said.json()["answer"], said.json()["taken"]) == ("verde", "choice")


async def test_a_project_that_cannot_be_read_is_named_beside_the_questions_of_the_others(
    served: Served,
) -> None:
    lost, kept = await a_question(served), await a_question(served)
    async with served.ela.database.begin() as raw:
        await raw.execute(
            text("UPDATE project_events SET fact = :fact WHERE project_id = :project"),
            {"fact": '{"kind": "BELL_RANG"}', "project": lost.project_id.hex},
        )
    page = (await served.client.get("/questions")).json()
    assert [one["id"] for one in page["questions"]] == [str(kept.id)]
    (named,) = page["unreadable"]
    assert named["project_id"] == str(lost.project_id) and "BELL_RANG" in named["why"]
    late = await served.client.post(path_of(lost), json={"answer": "rosso"})
    assert late.status_code == 409 and late.json()["error"]["code"] == "project.refused"
    assert late.json()["error"]["message"].startswith("project.unreadable: ")
    assert (await served.ela.questions.get(lost.id)).answer is None
    first, second = (await served.client.get("/projects")).json()
    assert (first["id"], first["reason"]) == (str(lost.project_id), "project.unreadable")
    assert (first["state"], first["needs"]) == ("stopped", None) and "BELL_RANG" in first["why"]
    assert second["reason"] == "project.outside_needed"


async def test_a_second_answer_changes_nothing(served: Served) -> None:
    question = await a_question(served)
    await served.client.post(path_of(question), json={"answer": ANSWER})
    await legs(served, 2)
    for words in (ANSWER, "rosso", "9"):  # a number that is not there comes after: it is answered
        again = await served.client.post(path_of(question), json={"answer": words})
        assert again.status_code == 409
        assert again.json()["error"]["code"] == "not_answerable"
        assert "already has its answer" in again.json()["error"]["message"]
    assert (await served.ela.questions.get(question.id)).answer == ANSWER
    assert len(await rows(served, AuditEventType.QUESTION_ANSWERED)) == 1
    assert len(served.sessions.legs) == 2


async def test_two_answers_at_once_leave_one_and_start_one_leg(served: Served) -> None:
    question = await a_question(served)
    sent = [
        served.client.post(path_of(question), json={"answer": words})
        for words in ("rosso", "verde", "blu")
    ]
    answers = await asyncio.gather(*sent)
    assert sorted(one.status_code for one in answers) == [200, 409, 409]
    (won,) = (one.json()["answer"] for one in answers if one.status_code == 200)
    _, leg = await legs(served, 2)
    assert (await served.ela.questions.get(question.id)).answer == won and won in leg.prompt


async def test_the_work_waits_for_the_other_answers_of_its_project(served: Served) -> None:
    first, second = await questions(served, many=2)
    await served.client.post(path_of(first), json={"answer": "rosso"})
    await served.still(first.project_id)
    assert len(served.sessions.legs) == 1
    await served.client.post(path_of(second), json={"answer": "verde"})
    _, leg = await legs(served, 2)
    assert leg.resume == "s-1" and "rosso" in leg.prompt and "verde" in leg.prompt


async def test_a_question_that_a_change_answered_waits_no_more_and_takes_no_answer(
    served: Served,
) -> None:
    question = await a_question(served)
    change = ChangeAsked(words="un altro obiettivo", by=str(LOCAL_USER.id))
    await served.ela.projects.take(question.project_id, change, LOCAL_USER)
    assert await listed_now(served) == []
    late = await served.client.post(path_of(question), json={"answer": ANSWER})
    assert late.status_code == 409 and late.json()["error"]["code"] == "not_answerable"
    assert (await served.ela.questions.get(question.id)).answer is None


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"answer": ""},
        {"answer": "   "},
        {"answer": "x" * (ANSWER_CHARS + 1)},
        {"answer": "verde", "answered_by": "somebody"},
        {"answer": "verde", "gesture": "yes"},
        {"answer": "verde", "gesture": "maybe"},
        {"gesture": "words"},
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
        assert answered.status_code == 200 and len(before.sessions.legs) == 1

    async with serving(monkeypatch) as after:
        after.sessions.ends = [planned(session="s-1")]
        await legs(after, 2)
        (leg,) = after.sessions.legs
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
    assert len(served.sessions.legs) == 1
