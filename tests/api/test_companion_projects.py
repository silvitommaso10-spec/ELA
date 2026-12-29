"""The projects on the phone (M14.7, ADR 0084 §9; decision 132): see, answer, stop — and a project
the user closed to their phone, which is not there.

That it is not there is proved by comparing whole answers: what the phone gets is, byte for byte,
what it got before the project existed, and for an id of the project what an id of nothing gets.
The same is asked of a console that is not at the Mac, which sees what the phone sees.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response

from ela.api import project_reach, project_words
from ela.api.project_words import AT_THE_MAC, NO_PROJECTS, NOTHING_CHANGED
from ela.api.schemas import ProjectOut
from ela.api.security import COMPANION_ROUTES
from ela.domain import ChangeAsked, PhoneSet, ProjectId, QuestionCause
from ela.executive.moves import Needed
from ela.ports import AskedQuestion, FileDiff
from tests.api.projects import PATIENCE, Served, serving
from tests.api.test_companion import waiting_question
from tests.api.test_console import PHONE_PEER, TAILNET, code_for, opened, origin
from tests.api.test_console_projects import (
    BAD,
    asked_of,
    console,
    fields,
    forms,
    found,
    framed,
    images,
    out,
    page,
    pictured,
    text_of,
)
from tests.api.test_projects import MODEL, PHRASE, agreed, born, facts, proposed, says, shown
from tests.composition.support import create_schema, database_url, declare
from tests.executive.rig import asks, done, judged
from tests.executive.told import PLAN

AT = "/companion/project"


@pytest.fixture
async def served(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as one:
        yield one


@asynccontextmanager
async def iphone(served: Served) -> AsyncIterator[AsyncClient]:
    """A phone on the tailnet, enrolled as one."""
    async with opened(served.app, TAILNET, PHONE_PEER) as browser:
        code = await code_for(served.client, "COMPANION")
        answered = await browser.post(
            "/companion/enroll",
            data={"code": code, "name": "iPhone", "os": "IOS"},
            headers=origin(TAILNET),
        )
        assert answered.status_code == 303, answered.text
        browser.headers.update(origin(TAILNET))
        yield browser


@pytest.fixture
async def phone(served: Served) -> AsyncIterator[AsyncClient]:
    async with iphone(served) as one:
        yield one


async def to_look_at(served: Served) -> str:
    """A project that waits for the user to look at its last stage."""
    return await agreed(served, done(), judged(), done("second"), judged())


# What the phone shows, and what it can do -------------------------------------------------------


async def test_the_home_says_which_projects_wait_and_leads_to_them_all(
    served: Served, phone: AsyncClient
) -> None:
    assert "progetti" not in (await phone.get("/companion/")).text
    project = await to_look_at(served)
    home = await page(phone, "/companion/")
    links = [one.get("href") for one in found(home, "a")]
    assert f"{AT}?id={project}" in links and "/companion/projects" in links
    assert "aspetta te · rispondi alla domanda" in text_of(home)
    assert "1 aspettano te · 1 in tutto" in text_of(home)
    assert "WAITING APPROVAL" in text_of(home)
    await says(served, project, "stop")
    still = text_of(await page(phone, "/companion/"))
    assert "Nessun progetto aspetta te." in still and "0 aspettano te · 1 in tutto" in still


async def test_the_list_begins_with_the_word_and_the_last_born(
    served: Served, phone: AsyncClient
) -> None:
    assert NO_PROJECTS in text_of(await page(phone, "/companion/projects"))
    first = await to_look_at(served)
    second = await born(served)
    seen = await page(phone, "/companion/projects")
    rows = [one for one in found(seen, "a") if str(one.get("href")).startswith(f"{AT}?id=")]
    assert [one.get("href") for one in rows] == [f"{AT}?id={second}", f"{AT}?id={first}"]
    assert text_of(rows[1]).startswith("aspetta te · rispondi alla domanda")
    # One under the other: beside it a long sentence leaves the word a column of one word a line.
    for row in rows:
        (title,) = (one for one in found(row, "span") if "ela-row__title" in str(one.get("class")))
        assert PHRASE in text_of(title) and "ela-stack" in str(title.get("class"))


async def test_the_page_says_everything_and_offers_the_answer_and_the_stop(
    served: Served, phone: AsyncClient
) -> None:
    project = await to_look_at(served)
    seen = await page(phone, AT, id=project)
    said = text_of(seen)
    assert said.index("aspetta te") < said.index(PHRASE)
    for one in PLAN.stages:
        assert one.title in said and one.criterion in said
    assert "Controllo passato" in said and PLAN.goal in said
    assert said.count(AT_THE_MAC) == 1
    assert set(forms(seen)) == {f"{AT}/answer", f"{AT}/notice", f"{AT}/stop"}
    assert f"{AT}/diff?id={project}" in [one.get("href") for one in found(seen, "a")]


@pytest.mark.parametrize("needs", [Needed.MODEL, Needed.YES, Needed.RESUME])
async def test_what_only_the_mac_gives_is_said_first_and_has_no_button(
    served: Served, phone: AsyncClient, needs: Needed
) -> None:
    project = await (born if needs is Needed.MODEL else proposed)(served)
    if needs is Needed.RESUME:
        await says(served, project, "stop")
    assert (await shown(served, project))["needs"] == needs.value
    seen = await page(phone, AT, id=project)
    said = text_of(seen)
    assert said.count(AT_THE_MAC) == 1 and said.index(AT_THE_MAC) < said.index(PHRASE)
    given = set() if needs is Needed.RESUME else {f"{AT}/stop"}
    told = set() if needs is Needed.MODEL else {f"{AT}/notice"}
    assert set(forms(seen)) == given | told


def test_the_gestures_of_the_phone_are_the_answer_the_word_on_a_notice_and_the_stop() -> None:
    """The closed list: a gesture of tomorrow is decided here, and not by who adds its route."""
    given = {path for method, path in COMPANION_ROUTES if method == "POST" and "project" in path}
    assert given == {f"{AT}/answer", f"{AT}/notice", f"{AT}/stop"}


async def test_the_yes_of_the_phone_is_its_button_and_words_are_words(
    served: Served, phone: AsyncClient
) -> None:
    project = await agreed(
        served, done(), judged(), done("second"), judged(), done("again"), judged()
    )
    question = await asked_of(served, project)
    yes, words = forms(await page(phone, AT, id=project))[f"{AT}/answer"]
    (button,) = found(yes, "button")
    assert text_of(button) == project_words.YES_WORDS[QuestionCause.LOOK]
    seen = text_of(await page(phone, AT, id=project))
    asked = project_words.what_it_asks(QuestionCause.LOOK, 2, True)
    assert seen.index(asked) < seen.index(question["text"][:40]), "what it asks, over its words"
    assert fields(words) == {"id": question["id"], "gesture": "words"}
    for word in ("1", question["choices"][0]):
        said = await phone.post(f"{AT}/answer", data={**fields(words), "answer": word})
        assert said.status_code == 422, said.text
    said = await phone.post(f"{AT}/answer", data={**fields(words), "answer": "sì"})
    assert "Parole tue per la sessione, e non un sì" in said.text
    await served.still(ProjectId(UUID(project)))
    assert (await shown(served, project))["state"] == "waits for you"
    question = await asked_of(served, project)
    said = await phone.post(f"{AT}/answer", data={"id": question["id"], "gesture": "yes"})
    assert "la tappa è come la vuoi, ed è fatta" in said.text
    await served.still(ProjectId(UUID(project)))
    assert (await shown(served, project))["state"] == "done"


async def test_who_answered_and_who_stopped_is_the_phone(
    served: Served, phone: AsyncClient
) -> None:
    project = await to_look_at(served)
    question = await asked_of(served, project)
    (device,) = (await served.client.get("/devices")).json()[1:]
    await phone.post(
        f"{AT}/answer", data={"id": question["id"], "gesture": "words", "answer": "più grande"}
    )
    (kept,) = [
        one
        for one in await served.ela.questions.of_project(ProjectId(UUID(project)))
        if str(one.id) == question["id"]
    ]
    assert kept.answered_by == device["id"]
    other = await born(served)
    stopped = await phone.post(f"{AT}/stop", data={"id": other})
    assert stopped.status_code == 303
    assert stopped.headers["location"] == f"{AT}?id={other}"
    assert (await facts(served, other))[-1].by == device["id"]
    assert forms(await page(phone, AT, id=other)) == {}


async def test_the_diff_of_the_phone_is_in_fields_that_are_only_read(
    served: Served, phone: AsyncClient
) -> None:
    project = await to_look_at(served)
    served.sessions.changes = (FileDiff(BAD, 1, 0, f"+{BAD}"),)
    seen = await page(phone, f"{AT}/diff", id=project)
    (field,) = found(seen, "textarea")
    assert "readonly" in field.attributes and "<script>" in field.text()
    assert found(seen, "script") == []
    served.sessions.changes = ()
    whole = await page(phone, f"{AT}/diff", id=project, whole="true")
    assert NOTHING_CHANGED in text_of(whole)


async def test_the_words_of_a_session_are_inert_on_the_phone(
    served: Served, phone: AsyncClient
) -> None:
    project = await agreed(
        served, asks(AskedQuestion(QuestionCause.OUTSIDE_NEEDED, BAD, (BAD, "no")))
    )
    answer = await phone.get(AT, params={"id": project})
    assert "script-src" in answer.headers["content-security-policy"] or (
        "default-src 'none'" in answer.headers["content-security-policy"]
    )
    seen = await page(phone, AT, id=project)
    assert found(seen, "script") == [] and "\u202e" not in answer.text
    assert "\u2028" not in answer.text and "Lo chiede la sessione" in text_of(seen)
    assert any("ELA dice" in one for one in framed(seen))


# A project closed to the phone is not there -----------------------------------------------------


@asynccontextmanager
async def looking(served: Served, who: str) -> AsyncIterator[tuple[AsyncClient, str]]:
    """Who is not at the Mac, and where its pages are."""
    if who == "a phone":
        async with iphone(served) as one:
            yield one, "/companion/"
    else:
        async with console(served, away=True) as one:
            yield one, "/console/"


AWAY = pytest.mark.parametrize("who", ["a phone", "a console that is away"])


async def everything(browser: AsyncClient, at: str) -> dict[str, str]:
    """Every page that lists something, as it is served."""
    paths = [at, f"{at}projects", *([f"{at}approvals"] if at == "/console/" else [])]
    return {path: (await browser.get(path)).text for path in paths}


@AWAY
async def test_a_project_closed_to_the_phone_leaves_no_trace_in_any_list(
    served: Served, who: str
) -> None:
    """Its question, its legs that are done, the leg that goes now, the task it was born in: the
    pages are the ones of before it was born."""
    async with looking(served, who) as (browser, at):
        before = await everything(browser, at)
        served.sessions.held = asyncio.Event()
        project = await born(served)
        chosen = await served.client.post(f"/projects/{project}/model", json={"model": MODEL})
        assert chosen.status_code == 200
        async with asyncio.timeout(PATIENCE):
            while (await shown(served, project))["state"] != "working":
                await asyncio.sleep(0.01)
        there = await everything(browser, at)
        assert there[at] != before[at] and there[f"{at}projects"] != before[f"{at}projects"]
        closed = await served.client.post(f"/projects/{project}/phone", json={"open": False})
        assert closed.json()["phone"] is False
        assert await everything(browser, at) == before, "while it works"
        served.sessions.held.set()
        await says(served, project, "close")
        assert (await shown(served, project))["state"] == "closed"
        assert await everything(browser, at) == before, "and when its tasks are finished"
        await says(served, project, "phone", open=True)
        assert await everything(browser, at) != before


@AWAY
async def test_a_question_of_a_closed_project_rings_nowhere_on_the_page(
    served: Served, who: str
) -> None:
    async with looking(served, who) as (browser, at):
        before = await everything(browser, at)
        project = await to_look_at(served)
        assert "WAITING APPROVAL" in (await browser.get(at)).text
        await says(served, project, "phone", open=False)
        assert await everything(browser, at) == before


def like_nothing(answer: Response, nothing: Response, given: str, other: str) -> None:
    assert answer.status_code == nothing.status_code == 404
    assert answer.text.replace(given, other) == nothing.text
    assert {k: v for k, v in answer.headers.items() if k != "content-length"} == {
        k: v for k, v in nothing.headers.items() if k != "content-length"
    }


@AWAY
async def test_the_pictures_are_seen_from_away_and_close_with_their_project(
    served: Served, who: str
) -> None:
    """One that is open shows them beside its question; of one that is closed, a picture whose
    name somebody kept is what a picture of nothing is."""
    async with looking(served, who) as (browser, at):
        project = await pictured(served)
        seen = await page(browser, f"{at}project", id=project)
        paths = [source for source, _ in images(seen)]
        assert len(paths) == 2 and all(one.startswith(f"{at}project/picture?") for one in paths)
        for path in paths:
            got = await browser.get(path)
            assert got.content == served.sessions.files[path[-64:]]
        await says(served, project, "phone", open=False)
        nothing = str(uuid4())
        for path in paths:
            there = await browser.get(path)
            none = await browser.get(path.replace(project, nothing))
            like_nothing(there, none, project, nothing)


@AWAY
async def test_asked_for_by_id_it_is_what_an_id_of_nothing_is(served: Served, who: str) -> None:
    """The project, its diff, its task, its legs, its question; and every gesture on it."""
    async with looking(served, who) as (browser, at):
        project = await to_look_at(served)
        question = (await asked_of(served, project))["id"]
        notice = (await shown(served, project))["notices"][0]["id"]
        await says(served, project, "phone", open=False)
        before = await facts(served, project)
        born_in = (await shown(served, project))["task"]
        tasks = (await served.client.get("/tasks")).json()
        legs = [one["id"] for one in tasks if one["parent_id"] == born_in]
        assert legs
        nothing = str(uuid4())
        asked = [(f"{at}project", project), (f"{at}project/diff", project)]
        asked += [(f"{at}cancel", one) for one in (born_in, *legs)]
        if at == "/console/":
            asked += [(f"{at}task", one) for one in (born_in, *legs)]
        for path, given in asked:
            there = await browser.get(path, params={"id": given})
            like_nothing(there, await browser.get(path, params={"id": nothing}), given, nothing)
        gestures: list[tuple[str, dict[str, str]]] = [
            (f"{at}project/answer", {"id": question, "gesture": "yes"}),
            (f"{at}project/answer", {"id": question, "gesture": "words", "answer": "meno"}),
            (f"{at}project/notice", {"id": project, "notice": notice, "word": ""}),
            (f"{at}project/stop", {"id": project}),
            *((f"{at}cancel", {"id": one}) for one in (born_in, *legs)),
        ]
        for path, sent in gestures:
            there = await browser.post(path, data=sent)
            none = await browser.post(path, data={**sent, "id": nothing})
            like_nothing(there, none, sent["id"], nothing)
        assert await facts(served, project) == before
        assert (await asked_of(served, project))["answer"] is None


@AWAY
async def test_a_question_that_waits_no_more_is_not_there_away_from_the_mac(
    served: Served, who: str
) -> None:
    async with looking(served, who) as (browser, at):
        project = await to_look_at(served)
        question = (await asked_of(served, project))["id"]
        await says(served, project, "close")
        said = await browser.post(f"{at}project/answer", data={"id": question, "gesture": "yes"})
        assert said.status_code == 404


async def test_the_mac_sees_a_project_that_is_closed_to_the_phone(served: Served) -> None:
    async with console(served) as mac:
        project = await to_look_at(served)
        there = await everything(mac, "/console/")
        await says(served, project, "phone", open=False)
        assert await everything(mac, "/console/") == there
        assert (await mac.get("/console/project", params={"id": project})).status_code == 200


@AWAY
async def test_a_project_nobody_can_read_is_not_there_away_from_the_mac(
    served: Served, who: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the user closed it nobody can say: and saying that it cannot be read would say that it
    is there."""
    async with looking(served, who) as (browser, at):
        before = await everything(browser, at)
        project = await born(served)

        async def unreadable(_: Any) -> Any:
            raise ValueError("a fact of a kind nobody knows")

        monkeypatch.setattr(served.ela.projects._projects, "events", unreadable)  # noqa: SLF001
        assert await everything(browser, at) == before
        nothing = str(uuid4())
        like_nothing(
            await browser.get(f"{at}project", params={"id": project}),
            await browser.get(f"{at}project", params={"id": nothing}),
            project,
            nothing,
        )


@AWAY
async def test_a_permission_asked_by_the_work_of_a_closed_project_is_not_there(
    served: Served, who: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The yes a policy asks for a task of the project: neither listed nor answered from away."""
    task, approval = await waiting_question(served.client, privacy="TRUSTED")
    hidden = out(phone=False, task=UUID(str(task)))

    async def one_closed(_: Any) -> tuple[ProjectOut, ...]:
        return (hidden,)

    async with looking(served, who) as (browser, at):
        asked = {"id": str(approval)}
        assert (await browser.get(f"{at}approval", params=asked)).status_code == 200
        monkeypatch.setattr(project_reach, "every_project", one_closed)
        for text in (await everything(browser, at)).values():
            assert str(approval) not in text and str(task) not in text
        assert (await browser.get(f"{at}approval", params=asked)).status_code == 404
        said = await browser.post(f"{at}answer", data={**asked, "answer": "yes"})
        assert said.status_code == 404
    waits = (await served.client.get("/approvals")).json()
    assert [one["id"] for one in waits] == [str(approval)]


async def test_the_phone_is_a_fact_of_the_user_said_at_the_mac(served: Served) -> None:
    """Until they say it, it sees it; the last word is the one that holds; and the audit has the
    name of the fact and no more."""
    project = await born(served)
    assert (await shown(served, project))["phone"] is True
    for word in (False, True, False):
        assert (await says(served, project, "phone", open=word)).json()["phone"] is word
    said = [one for one in await facts(served, project) if isinstance(one, PhoneSet)]
    assert [one.open for one in said] == [False, True, False]
    assert not any(isinstance(one, ChangeAsked) for one in await facts(served, project))
    written = json.dumps([str(one) for one in await served.ela.audit.read()])
    assert "PHONE_SET" in written and PHRASE not in written
    refused = await served.client.post(f"/projects/{project}/phone", json={"open": "no"})
    assert refused.status_code == 422
