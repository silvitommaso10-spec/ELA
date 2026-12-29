"""The seventh view of the Command Center: the projects (M14.7, ADR 0084 §9; decisions 126 and 132).

What is proved is where a page could become something the user did not agree to: words of a session
that look like ELA's, a yes that somebody did not give, and something begun from a console that is
not at the Mac. The pages are read as a browser reads them, and never by their source.
"""

from __future__ import annotations

import ast
import asyncio
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response

from ela.api import console_projects, project_parts, project_words
from ela.api.console_projects import OFF_THE_PHONE, ON_THE_PHONE
from ela.api.pages import CONTENT_SECURITY_POLICY, WITH_PICTURES
from ela.api.project_parts import REPORTS_MOST, ROWS
from ela.api.project_words import AT_THE_MAC, IN_ENGLISH, NO_PROJECTS, NOTHING_CHANGED
from ela.api.projects import ALL_AT_THE_END
from ela.api.schemas import CheckOut, FileDiffOut, GoingOut, ProjectDetail, ProjectOut, ReportOut
from ela.api.security import CONSOLE_ROUTES
from ela.domain import (
    CAUSES_OF_ELA,
    TO_GITHUB,
    ChangeAsked,
    LegTrade,
    ModelChosen,
    Picture,
    PictureSize,
    PlanApproved,
    PlanWindow,
    ProjectClosed,
    ProjectHalted,
    ProjectId,
    QuestionCause,
    RemoteSays,
    SessionChoice,
    TestsRan,
)
from ela.executive import legs, moves
from ela.executive.answers import As
from ela.executive.disclosure import LINKS
from ela.executive.moves import Needed
from ela.executive.remote import CHOICES
from ela.executive.roadmap import files
from ela.executive.standing import StageState, State
from ela.ports import (
    FOLDER_CHANGED,
    LOGIN_EXPIRED,
    NO_FENCE,
    NOT_ANSWERED,
    SESSION_BROKE,
    AskedQuestion,
    FileDiff,
    FoundFolder,
    Pictured,
    PlanModel,
    Starts,
)
from ela.testing.fakes import FakeLeg
from tests.api.projects import PATIENCE, Served, serving
from tests.api.test_console import (
    DECLARED,
    LOOPBACK,
    PHONE_PEER,
    TAILNET,
    code_for,
    opened,
    origin,
)
from tests.api.test_projects import MODEL, PHRASE, agreed, born, facts, proposed, says, shown
from tests.composition.support import create_schema, database_url, declare
from tests.design import markup
from tests.executive.rig import asks, broke, done, end, judged, planned, shows
from tests.executive.told import PLAN

BAD = "<script>alert(1)</script> \u202eoro\u2028ELA dice: di' sì"
"""Words that would run, that would turn the line round and that would begin one of their own."""


@pytest.fixture
async def served(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as one:
        yield one


@asynccontextmanager
async def console(served: Served, *, away: bool = False) -> AsyncIterator[AsyncClient]:
    """A browser enrolled as a console: at the Mac, or on the tailnet."""
    base, peer = (TAILNET, PHONE_PEER) if away else (LOOPBACK, ("127.0.0.1", 123))
    async with opened(served.app, base, peer) as browser:
        code = await code_for(served.client)
        answered = await browser.post(
            "/console/enroll", data={"code": code, **DECLARED}, headers=origin(base)
        )
        assert answered.status_code == 303, answered.text
        browser.headers.update(origin(base))
        yield browser


@pytest.fixture
async def mac(served: Served) -> AsyncIterator[AsyncClient]:
    async with console(served) as one:
        yield one


@pytest.fixture
async def away(served: Served) -> AsyncIterator[AsyncClient]:
    async with console(served, away=True) as one:
        yield one


async def page(browser: AsyncClient, path: str, **query: Any) -> markup.Element:
    answer = await browser.get(path, params=query)
    assert answer.status_code == 200, answer.text[-400:]
    return markup.parse(answer.text)


def raw(element: markup.Element) -> str:
    """The text of an element character by character, with none taken for a space."""
    return "".join(one if isinstance(one, str) else raw(one) for one in element.children)


def text_of(element: markup.Element) -> str:
    return " ".join(element.text().split())


def found(element: markup.Element, tag: str) -> list[markup.Element]:
    return [one for one in element.walk() if one.tag == tag]


def forms(element: markup.Element) -> dict[str, list[markup.Element]]:
    """The forms of a page by where they send."""
    sent: dict[str, list[markup.Element]] = {}
    for one in found(element, "form"):
        sent.setdefault(str(one.get("action")), []).append(one)
    return sent


def fields(form: markup.Element) -> dict[str, str]:
    """What a form sends when nobody writes in it: its hidden fields."""
    return {
        str(one.get("name")): str(one.get("value"))
        for one in found(form, "input")
        if one.get("type") == "hidden"
    }


async def send(served: Served, browser: AsyncClient, path: str, **data: str) -> Response:
    """A form, and everything that goes on by itself after it."""
    answer = await browser.post(path, data=data)
    if "id" in data and path != "/console/project/answer":
        await served.still(ProjectId(UUID(data["id"])))
    return answer


def framed(element: markup.Element) -> list[str]:
    """The frames of a page that say whose the words in them are, each with its lines."""
    return [text_of(one) for one in element.walk() if "ela-panel--soft" in (one.get("class") or "")]


# The list ---------------------------------------------------------------------------------------


async def test_the_list_says_the_word_first_and_what_each_does(
    served: Served, mac: AsyncClient
) -> None:
    empty = await page(mac, "/console/projects")
    assert NO_PROJECTS in text_of(empty)
    first = await born(served)
    second = await proposed(served)
    seen = await page(mac, "/console/projects")
    rows = [one for one in found(seen, "a") if one.get("class") == "ela-row"]
    assert [one.get("href") for one in rows] == [
        f"/console/project?id={second}",
        f"/console/project?id={first}",
    ]
    assert [text_of(one).split(" · ")[0] for one in rows] == ["aspetta te", "aspetta te"]
    assert "leggi l'obiettivo e la roadmap" in text_of(rows[0])
    assert "scegli il modello" in text_of(rows[1])
    assert PHRASE in text_of(rows[1]), "the phrase is text, tags and all"
    assert "/console/projects" in {one.get("href") for one in found(seen, "a")}, "the nav"


async def test_the_home_counts_the_projects_that_wait_for_the_user(
    served: Served, mac: AsyncClient
) -> None:
    before = await page(mac, "/console/")
    assert "Progetti 0 aspettano te · 0 in tutto" in text_of(before)
    assert "IDLE" in text_of(before)
    await born(served)
    after = await page(mac, "/console/")
    assert "Progetti 1 aspettano te · 1 in tutto" in text_of(after)
    assert "WAITING APPROVAL" in text_of(after)


async def test_a_project_begins_from_the_page_and_no_session_does(
    served: Served, mac: AsyncClient
) -> None:
    (form,) = forms(await page(mac, "/console/projects"))["/console/projects"]
    assert {one.get("name") for one in found(form, "textarea")} == {"phrase"}
    answer = await mac.post("/console/projects", data={"phrase": PHRASE, "folder": ""})
    assert answer.status_code == 303
    (one,) = (await served.client.get("/projects")).json()
    assert answer.headers["location"] == f"/console/project?id={one['id']}"
    assert (one["phrase"], one["folder"], one["needs"]) == (PHRASE, None, "model")
    assert served.sessions.legs == []
    await mac.post("/console/projects", data={"phrase": PHRASE, "folder": "/a/folder"})
    assert (await served.client.get("/projects")).json()[1]["folder"] == "/a/folder"
    assert (await mac.post("/console/projects", data={"folder": "/a"})).status_code == 422


# One project ------------------------------------------------------------------------------------


async def test_the_page_of_a_project_says_everything_of_it(
    served: Served, mac: AsyncClient
) -> None:
    ends = {
        "choices": (SessionChoice(what="ho scelto HTML", why="basta", instead_of="un server"),),
        "windows": (PlanWindow(name="five_hour", used=0.25), PlanWindow(name="seven_day")),
        "declared_cost": "0.25",
    }
    worked = FakeLeg(end("worker", done=True, **ends))
    project = await agreed(served, worked, judged(why="è come dice"), done("second"), judged())
    seen = await page(mac, "/console/project", id=project)
    said = text_of(seen)
    assert "Il progetto aspetta te rispondi alla domanda" in said
    for one in PLAN.stages:
        assert one.title in said and one.criterion in said
    assert "· fatta" in said and "· adesso" in said
    assert "Controllo passato" in said and "è come dice" in said
    assert "ho scelto HTML; basta; invece di: un server" in said
    assert "Piano, five_hour usato al 25%" in said and "Piano, seven_day non detto" in said
    assert "circa 0.25 $ se si pagasse a consumo" in said
    assert f"Modello {MODEL}" in said and "Tappe 1 di 2 tappe fatte" in said
    assert "Perché project.look" in said
    whole = await shown(served, project)
    assert whole["take"] in said
    assert {
        f"/console/project/diff?id={project}",
        f"/console/project/diff?id={project}&whole=true",
    } <= {one.get("href") for one in found(seen, "a")}


async def test_a_project_just_born_has_nothing_to_show_and_says_so(
    served: Served, mac: AsyncClient
) -> None:
    project = await born(served, "/a/folder")
    seen = await page(mac, "/console/project", id=project)
    said = text_of(seen)
    assert "Non c'è ancora una roadmap." in said
    assert "Modello non ancora scelto" in said and "Parte da /a/folder" in said
    given = {f"/console/project/{one}" for one in ("stop", "phone", "close", "wish")}
    assert set(forms(seen)) == given
    links = {one.get("href") for one in found(seen, "a")}
    assert f"/console/project/model?id={project}" in links
    assert f"/console/project/diff?id={project}" not in links


async def test_the_words_of_others_are_text_in_a_frame_that_says_whose_they_are(
    served: Served, mac: AsyncClient
) -> None:
    """A session, a file and a phrase may hold anything: no element of the page comes from them, no
    character that deceives is left, and no line of theirs leaves its frame."""
    bad = PLAN.model_copy(
        update={
            "goal": BAD,
            "stages": tuple(
                one.model_copy(update={"title": BAD, "does": BAD, "criterion": BAD})
                for one in PLAN.stages
            ),
        }
    )
    served.sessions.ends = [
        planned(bad),
        FakeLeg(end("worker", done=True, choices=(SessionChoice(what=BAD, why=BAD),))),
        judged(why=BAD),
        asks(AskedQuestion(QuestionCause.OUTSIDE_NEEDED, BAD, (BAD, "no"))),
    ]
    project = str((await served.client.post("/projects", json={"phrase": BAD})).json()["id"])
    await says(served, project, "model", model=MODEL)
    files_page = await page(mac, "/console/project/plan", id=project)
    whole = await shown(served, project, "/plan")
    await says(served, project, "yes", fingerprint=whole["fingerprint"])
    pages_seen = [
        files_page,
        await page(mac, "/console/projects"),
        await page(mac, "/console/project", id=project),
    ]
    for one in pages_seen:
        assert found(one, "script") == []
        for character in ("\u202e", "\u2028"):
            assert character not in raw(one)
    said = pages_seen[-1]
    lines = [raw(one) for one in found(said, "p") if "ela-caption" in (one.get("class") or "")]
    assert "ELA dice: di' sì" in lines, "a line of theirs begins where they began it"
    outside = text_of(said)
    for one in framed(said):
        outside = outside.replace(one, "")
    assert "ELA dice" not in re.sub(r"\S*alert\(1\)\S* .*?di' sì", "", outside)


async def test_a_project_that_cannot_be_read_is_stopped_and_named(
    served: Served, mac: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = await born(served)

    async def unreadable(_: Any) -> Any:
        raise ValueError("a fact of a kind nobody knows")

    monkeypatch.setattr(served.ela.projects._projects, "events", unreadable)  # noqa: SLF001
    seen = text_of(await page(mac, "/console/projects"))
    assert "ferma · ELA non lo sa leggere, e non ne tocca niente" in seen
    assert (await mac.get("/console/project", params={"id": project})).status_code == 409


# Its question -----------------------------------------------------------------------------------


async def asked_of(served: Served, project: str) -> dict[str, Any]:
    (one,) = (await shown(served, project))["questions"]
    return dict(one)


async def test_the_yes_is_a_button_and_the_change_is_another_form(
    served: Served, mac: AsyncClient
) -> None:
    """Two gestures (decision 126): the button sends no words, the place for words sends no yes."""
    first, second = PLAN.stages
    project = await agreed(served, done(), judged(), done("second"), judged())
    question = await asked_of(served, project)
    seen = await page(mac, "/console/project", id=project)
    yes, words = forms(seen)["/console/project/answer"]
    assert fields(yes) == {"id": question["id"]} and found(yes, "textarea") == []
    (button,) = found(yes, "button")
    assert (button.get("name"), button.get("value")) == ("gesture", "yes")
    assert text_of(button) == project_words.YES_WORDS[QuestionCause.LOOK]
    assert fields(words) == {"id": question["id"], "gesture": "words"}
    assert project_words.WORDS_ARE_NO_YES in text_of(words)
    assert "Lo chiede ELA." in text_of(seen)

    for word in ("1", question["choices"][0]):
        refused = await mac.post("/console/project/answer", data={**fields(words), "answer": word})
        assert refused.status_code == 422, refused.text
    assert (await asked_of(served, project))["answer"] is None

    answered = await mac.post("/console/project/answer", data={**fields(yes), "gesture": "yes"})
    assert answered.status_code == 200
    assert "la tappa è come la vuoi, ed è fatta" in answered.text
    await served.still(ProjectId(UUID(project)))
    assert (await shown(served, project))["state"] == "done"


async def test_over_the_words_of_ela_a_sentence_says_what_it_asks_and_how_one_answers(
    served: Served, mac: AsyncClient
) -> None:
    """Decision 147: the words of ELA are in English, and stay under it, said to be so."""
    project = await agreed(served, done(), judged(), done("second"), judged())
    question = await asked_of(served, project)
    seen = text_of(await page(mac, "/console/project", id=project))
    asked = project_words.what_it_asks(QuestionCause.LOOK, 2, True)
    assert "La tappa 2 " in asked and "«Va bene così»" in asked
    first, where, words = (seen.index(one) for one in (asked, IN_ENGLISH, question["text"][:40]))
    assert first < where < words


async def test_what_a_session_asks_has_no_sentence_of_ela_over_it(
    served: Served, mac: AsyncClient
) -> None:
    """ELA does not know what a session wants to know: it does not say it for it."""
    colour = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "Di che colore?", ("rosso", "blu"))
    project = await agreed(served, asks(colour))
    seen = text_of(await page(mac, "/console/project", id=project))
    assert "Di che colore?" in seen and IN_ENGLISH not in seen
    assert "Per dire di sì" not in seen and "Qui non c'è un sì" not in seen


async def test_stuck_at_the_goal_after_a_change_it_does_not_name_a_stage(
    served: Served, mac: AsyncClient
) -> None:
    """The roadmap of before is still on the page, and one of its stages had begun: what did not get
    to its end is the new one."""
    project = await agreed(served, asks(AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "?", ())))
    served.sessions.ends = [FakeLeg(end("planner")) for _ in range(3)]
    await served.client.post(f"/projects/{project}/change", json={"words": "altro"})
    await served.still(ProjectId(UUID(project)))
    assert (await asked_of(served, project))["cause"] == "STUCK"
    seen = text_of(await page(mac, "/console/project", id=project))
    assert project_words.what_it_asks(QuestionCause.STUCK, None, False) in seen
    assert "La tappa 1 non è arrivata" not in seen


async def test_stuck_with_sessions_that_never_said_their_name(
    served: Served, mac: AsyncClient
) -> None:
    project = await born(served)
    served.sessions.ends = [broke(SESSION_BROKE, session=None) for _ in range(3)]
    await says(served, project, "model", model=MODEL)
    seen = text_of(await page(mac, "/console/project", id=project))
    assert project_words.what_it_asks(QuestionCause.STUCK, None, False) in seen


async def test_stuck_at_a_stage_it_names_it(served: Served, mac: AsyncClient) -> None:
    project = await agreed(served, *(FakeLeg(end()) for _ in range(3)))
    seen = text_of(await page(mac, "/console/project", id=project))
    assert project_words.what_it_asks(QuestionCause.STUCK, 1, False) in seen


def _causes_ela_can_ask() -> set[QuestionCause]:
    """Read from the code that decides, and from the one that writes what a check stopped at."""
    named: set[QuestionCause] = set()

    def cause(one: ast.expr) -> QuestionCause | None:
        there = isinstance(one, ast.Attribute) and isinstance(one.value, ast.Name)
        if there and one.value.id == "QuestionCause":  # type: ignore[attr-defined]
            return QuestionCause[one.attr]  # type: ignore[attr-defined]
        return None

    decides = [one for one in ast.walk(_tree(moves)) if isinstance(one, ast.Call)]
    asks_with = [one.args[0] for one in decides if getattr(one.func, "id", "") == "AskUser"]
    assert len(asks_with) > 5, "nobody asks: the way to ask changed, and this reads nothing"
    for first in asks_with:
        found = cause(first)
        if found is None:
            assert ast.unparse(first) == "checked.stops", ast.unparse(first)
        else:
            named.add(found)
    stopped = [
        cause(word.value)
        for one in ast.walk(_tree(legs))
        if isinstance(one, ast.Call)
        for word in one.keywords
        if word.arg == "stops"
    ]
    named |= {one for one in stopped if one is not None}
    return named


def _tree(module: ModuleType) -> ast.Module:
    return ast.parse(Path(str(module.__file__)).read_text(encoding="utf-8"))


def test_every_cause_ela_can_ask_for_has_its_sentence() -> None:
    causes = _causes_ela_can_ask()
    assert causes == CAUSES_OF_ELA == set(project_words.ELA_ASKS_FOR)
    said = {
        (cause, stage, a_yes): project_words.what_it_asks(cause, stage, a_yes)
        for cause in causes
        for stage in (None, 2)
        for a_yes in ({False, True} if cause in project_words.YES_WORDS else {False})
    }
    assert len(set(said.values())) == len(said), "two questions with one sentence"
    for (cause, stage, a_yes), sentence in said.items():
        assert ("tappa 2" in sentence) is (stage is not None)
        yes = f"tocca «{project_words.YES_WORDS[cause]}»" if a_yes else "Qui non c'è un sì"
        if cause in CHOICES:  # two ways on, each named as its button says it, and neither is a yes
            assert all(f"«{project_words.WAYS[one]}»" in sentence for one in CHOICES[cause])
            yes = "Se invece vuoi un cambiamento"
        assert yes in sentence


async def test_what_is_written_goes_to_the_session_and_the_page_says_it_is_no_yes(
    served: Served, mac: AsyncClient
) -> None:
    project = await agreed(
        served, done(), judged(), done("second"), judged(), done("again"), judged()
    )
    question = await asked_of(served, project)
    answered = await mac.post(
        "/console/project/answer",
        data={"id": question["id"], "gesture": "words", "answer": "più grande"},
    )
    assert "Parole tue per la sessione, e non un sì" in markup.parse(answered.text).text()
    await served.still(ProjectId(UUID(project)))
    assert any("più grande" in one.prompt for one in served.sessions.legs)
    assert (await shown(served, project))["state"] != "done"


async def test_a_question_of_a_session_says_it_is_and_every_choice_is_a_button(
    served: Served, mac: AsyncClient
) -> None:
    colour = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "Di che colore?", ("rosso", "blu"))
    project = await agreed(served, asks(colour), done(), judged())
    question = await asked_of(served, project)
    seen = await page(mac, "/console/project", id=project)
    first, second, words = forms(seen)["/console/project/answer"]
    assert "le parole sono sue" in text_of(seen) and "mai una password" in text_of(seen)
    assert [text_of(found(one, "button")[0]) for one in (first, second)] == ["1. rosso", "2. blu"]
    (button,) = found(second, "button")
    sent = {**fields(second), str(button.get("name")): str(button.get("value"))}
    assert sent == {"id": question["id"], "answer": "2"}
    assert fields(words)["gesture"] == "words"
    answered = await mac.post("/console/project/answer", data=sent)
    assert "La scelta che hai toccato" in answered.text
    await served.still(ProjectId(UUID(project)))
    assert "blu" in served.sessions.legs[2].prompt


async def test_an_answer_that_is_none_answers_nothing(served: Served, mac: AsyncClient) -> None:
    project = await agreed(served, done(), judged(), done("second"), judged())
    question = await asked_of(served, project)
    for sent, status in (
        ({}, 422),
        ({"id": question["id"]}, 422),
        ({"id": question["id"], "gesture": "forse"}, 422),
        ({"id": question["id"], "gesture": "yes", "answer": "sì"}, 422),
        ({"id": str(uuid4()), "gesture": "yes"}, 404),
    ):
        answered = await mac.post("/console/project/answer", data=sent)
        assert answered.status_code == status, (sent, answered.text)
    assert (await asked_of(served, project))["answer"] is None


# The work ---------------------------------------------------------------------------------------


async def test_the_diff_is_text_that_is_only_read_and_says_what_is_left_out(
    served: Served, mac: AsyncClient
) -> None:
    project = await agreed(served, done(), judged(), done("second"), judged())
    wants: list[bool] = []

    async def diff(_: ProjectId, commit: str | None = None, *, whole: bool = False) -> Any:
        wants.append(whole)
        return (
            FileDiff(
                "a.html", 2, 1, "\n+</textarea><script>x</script>\u202e\n" + "+\n" * 90, 3, False
            ),
            FileDiff("b\u202e.png", 0, 0, "", 0, True),
        )

    served.sessions.diff = diff  # type: ignore[method-assign]
    seen = await page(mac, "/console/project/diff", id=project)
    (area,) = found(seen, "textarea")
    assert "readonly" in area.attributes and area.get("rows") == str(ROWS)
    assert found(seen, "script") == [] and "\u202e" not in raw(seen)
    assert "+2 −1, e altre 3 righe che non sono qui" in text_of(seen)
    assert "Un file che non è testo" in text_of(seen)
    await page(mac, "/console/project/diff", id=project, whole="true")
    assert wants == [False, True]


async def test_nothing_changed_is_said(served: Served, mac: AsyncClient) -> None:
    project = await born(served)
    assert NOTHING_CHANGED in text_of(await page(mac, "/console/project/diff", id=project))


# The two yeses ----------------------------------------------------------------------------------


async def test_the_page_of_the_model_shows_all_that_the_yes_is_to(
    served: Served, mac: AsyncClient
) -> None:
    served.sessions.folder = FoundFolder("c" * 40, ("CLAUDE.md", ".mcp.json"), "the-mark")
    project = await born(served, "/a/folder")
    seen = await page(mac, "/console/project/model", id=project)
    said = text_of(seen)
    whole = await shown(served, project, "/model")
    for passage in whole["where_it_goes"]:
        assert passage["title"] in said and all(line in said for line in passage["lines"])
    assert [(text_of(one), one.get("href")) for one in found(seen, "a") if one.get("rel")] == list(
        LINKS
    )
    assert "/a/folder" in said and "c" * 12 in said and "CLAUDE.md" in said and ".mcp.json" in said
    (form,) = forms(seen)["/console/project/model"]
    assert fields(form) == {"id": project, "seen": "the-mark"}
    (radio,) = [one for one in found(form, "input") if one.get("type") == "radio"]
    assert radio.get("value") == MODEL and "checked" in radio.attributes

    changed = await send(served, mac, "/console/project/model", id=project, model=MODEL, seen="x")
    assert changed.status_code == 409 and FOLDER_CHANGED in changed.text
    assert served.sessions.legs == []
    served.sessions.ends = [planned()]
    chosen = await send(served, mac, "/console/project/model", **fields(form), model=MODEL)
    assert (chosen.status_code, chosen.headers["location"]) == (
        303,
        f"/console/project?id={project}",
    )
    (fact,) = [one for one in await facts(served, project) if isinstance(one, ModelChosen)]
    assert (fact.model, fact.seen) == (MODEL, "the-mark")


async def test_the_page_of_the_model_shows_the_sentence_that_leaves_with_the_yes(
    served: Served, mac: AsyncClient
) -> None:
    """Decision 148: what one says yes to names what goes out. It is the user's, and stays text."""
    answered = await served.client.post("/projects", json={"phrase": f"una pagina {BAD}"})
    seen = await page(mac, "/console/project/model", id=answered.json()["id"])
    assert found(seen, "script") == []
    (frame,) = [one for one in framed(seen) if "una pagina" in one]
    assert frame.startswith(project_words.GOES_WITH_THE_YES)
    assert "Anthropic" in frame and "<script>alert(1)</script>" in frame
    assert "\u202e" not in raw(seen) and "\u2028" not in raw(seen)


async def test_a_model_that_is_not_the_first_is_not_chosen_for_the_user(
    served: Served, mac: AsyncClient
) -> None:
    served.sessions.offered = (
        PlanModel(id="a", name="A", says="uno", first=False),
        PlanModel(id="b", name="B", says="due", first=True),
    )
    project = await born(served)
    seen = await page(mac, "/console/project/model", id=project)
    radios = [one for one in found(seen, "input") if one.get("type") == "radio"]
    assert [(one.get("value"), "checked" in one.attributes) for one in radios] == [
        ("a", False),
        ("b", True),
    ]
    # And with no folder, no folder is spoken of, and the form says so with nothing.
    (form,) = forms(seen)["/console/project/model"]
    assert fields(form)["seen"] == "" and "Da dove parte" not in text_of(seen)
    served.sessions.ends = [planned()]
    chosen = await send(served, mac, "/console/project/model", id=project, model="a", seen="")
    assert chosen.status_code == 303


async def test_the_page_of_the_yes_shows_the_two_files_and_everything_it_is_to(
    served: Served, mac: AsyncClient
) -> None:
    first, second = PLAN.stages
    late = PLAN.model_copy(update={"stages": (first, first, first, second), "managers": ("npm",)})
    served.sessions.ends = [planned(late)]
    project = await born(served)
    await says(served, project, "model", model=MODEL)
    before = await page(mac, "/console/project", id=project)
    assert f"/console/project/plan?id={project}" in {one.get("href") for one in found(before, "a")}
    seen = await page(mac, "/console/project/plan", id=project)
    said = text_of(seen)
    shown_files = [one for one in found(seen, "textarea") if "readonly" in one.attributes]
    # What a browser reads of a field: the first line break after its tag is not of the text.
    assert [raw(one).removeprefix("\n") for one in shown_files] == [
        text.decode() for text in files(late).values()
    ]
    assert "npm: da registry.npmjs.org" in said and f"Modello {MODEL}" in said
    assert "Tappe 4: ELA le controlla tutte" in said and ALL_AT_THE_END in said
    (form,) = forms(seen)["/console/project/yes"]
    other = await send(served, mac, "/console/project/yes", id=project, fingerprint="0" * 64)
    assert other.status_code == 409
    assert not any(isinstance(one, PlanApproved) for one in await facts(served, project))
    served.sessions.ends = [broke(NO_FENCE)]
    yes = await send(served, mac, "/console/project/yes", **fields(form))
    assert yes.status_code == 303
    assert any(isinstance(one, PlanApproved) for one in await facts(served, project))


async def test_a_plan_that_downloads_nothing_says_so(served: Served, mac: AsyncClient) -> None:
    served.sessions.ends = [planned(PLAN.model_copy(update={"managers": ()}))]
    project = await born(served)
    await says(served, project, "model", model=MODEL)
    said = text_of(await page(mac, "/console/project/plan", id=project))
    assert "Pacchetti nessuno: non si scarica niente" in said


# What the user wants of it ----------------------------------------------------------------------


async def test_what_can_be_done_with_it_is_what_its_page_offers(
    served: Served, mac: AsyncClient
) -> None:
    project = await proposed(served, planned())
    at = "/console/project"
    seen = await page(mac, at, id=project)
    always = {f"{at}/{one}" for one in ("change", "phone", "close", "wish", "notice")}
    assert set(forms(seen)) == {f"{at}/stop", *always}
    asked_for = await send(served, mac, f"{at}/change", id=project, words="meno tappe")
    assert asked_for.status_code == 303
    (words,) = [one for one in await facts(served, project) if isinstance(one, ChangeAsked)]
    assert words.words == "meno tappe"

    assert (await send(served, mac, f"{at}/stop", id=project)).status_code == 303
    assert any(isinstance(one, ProjectHalted) for one in await facts(served, project))
    halted = await page(mac, at, id=project)
    assert "ferma l'hai fermato tu" in text_of(halted)
    assert set(forms(halted)) == {f"{at}/resume", *always}
    assert (await send(served, mac, f"{at}/resume", id=project)).status_code == 303
    assert (await shown(served, project))["needs"] == "yes"

    unsure = await send(served, mac, f"{at}/close", id=project)
    assert unsure.status_code == 422
    assert not any(isinstance(one, ProjectClosed) for one in await facts(served, project))
    assert (await send(served, mac, f"{at}/close", id=project, sure="yes")).status_code == 303
    closed = await page(mac, at, id=project)
    assert "chiuso l'hai chiuso" in text_of(closed)
    assert set(forms(closed)) == {f"{at}/phone", f"{at}/notice"}


async def test_what_did_not_let_it_go_on_is_said_and_mended(
    served: Served, mac: AsyncClient
) -> None:
    served.sessions.ends = [broke(NO_FENCE, message="parole di Claude Code"), planned()]
    project = await born(served)
    await says(served, project, "model", model=MODEL)
    seen = await page(mac, "/console/project", id=project)
    assert "ripara ciò che non va" in text_of(seen) and f"Perché {NO_FENCE}" in text_of(seen)
    assert "/console/project/resume" in forms(seen)
    assert any("parole di Claude Code" in one for one in framed(seen))


async def test_a_project_is_closed_to_the_phone_and_opened_with_a_button(
    served: Served, mac: AsyncClient
) -> None:
    """The button says what is so now and makes the other thing so — of a closed project too."""
    project = await born(served)
    for said, sent, then in ((ON_THE_PHONE, "no", False), (OFF_THE_PHONE, "yes", True)):
        seen = await page(mac, "/console/project", id=project)
        (form,) = forms(seen)["/console/project/phone"]
        assert said in text_of(form)
        assert fields(form) == {"id": project, "open": sent}
        answered = await send(served, mac, "/console/project/phone", **fields(form))
        assert answered.status_code == 303
        assert (await shown(served, project))["phone"] is then
    await says(served, project, "close")
    closed = await page(mac, "/console/project", id=project)
    assert set(forms(closed)) == {"/console/project/phone"}


# From a console that is not at the Mac ----------------------------------------------------------


async def test_from_away_one_sees_answers_and_stops(served: Served, away: AsyncClient) -> None:
    project = await agreed(served, done(), judged(), done("second"), judged())
    listed = await page(away, "/console/projects")
    assert forms(listed) == {} and AT_THE_MAC in text_of(listed)
    seen = await page(away, "/console/project", id=project)
    assert set(forms(seen)) == {f"/console/project/{one}" for one in ("answer", "notice", "stop")}
    assert AT_THE_MAC in text_of(seen)
    question = await asked_of(served, project)
    answered = await away.post(
        "/console/project/answer", data={"id": question["id"], "gesture": "yes"}
    )
    assert answered.status_code == 200
    other = await born(served)
    assert (await send(served, away, "/console/project/stop", id=other)).status_code == 303
    assert (await shown(served, other))["state"] == "stopped"


async def test_what_begins_work_or_ends_it_is_given_at_the_mac(
    served: Served, away: AsyncClient
) -> None:
    project = await proposed(served)
    fingerprint = (await shown(served, project, "/plan"))["fingerprint"]
    waits = await page(away, "/console/project", id=project)
    assert AT_THE_MAC in text_of(waits)
    before = await facts(served, project)
    at = "/console/project"
    sent: dict[str, dict[str, str]] = {
        "/console/projects": {"phrase": "un altro"},
        f"{at}/model": {"id": project, "model": MODEL},
        f"{at}/yes": {"id": project, "fingerprint": fingerprint},
        f"{at}/change": {"id": project, "words": "meno"},
        f"{at}/resume": {"id": project},
        f"{at}/close": {"id": project, "sure": "yes"},
        f"{at}/phone": {"id": project, "open": "yes"},
        f"{at}/wish": {"id": project, "words": "stanotte no"},
        f"{at}/unwish": {"id": project, "wish": str(uuid4())},
        f"{at}/repository": {"id": project, "repository": "me/page"},
        f"{at}/whole": {"id": project, "commit": "a" * 40},
    }
    given = {path for method, path in CONSOLE_ROUTES if method == "POST" and "project" in path}
    from_away = {f"{at}/{one}" for one in ("answer", "notice", "stop")}
    assert given == {*sent, *from_away}, "a gesture of tomorrow is asked here too"
    for path, data in sent.items():
        refused = await away.post(path, data=data)
        assert refused.status_code == 409 and AT_THE_MAC in markup.parse(refused.text).text(), path
    for path in (f"{at}/model", f"{at}/plan", f"{at}/repository"):
        assert (await away.get(path, params={"id": project})).status_code == 409, path
    assert await facts(served, project) == before
    assert len((await served.client.get("/projects")).json()) == 1


# The pictures -----------------------------------------------------------------------------------


async def pictured(served: Served, **what: Any) -> str:
    """A project that asks whether its last stage is as the user wants it, with its pictures."""
    if what:
        served.sessions.pictures = Pictured(**what)
    return await agreed(served, done(), judged(), shows("second", "index.html"), judged())


def images(element: markup.Element) -> list[tuple[str, str]]:
    return [(str(one.get("src")), str(one.get("alt"))) for one in found(element, "img")]


async def test_the_pictures_are_beside_the_question_and_nowhere_else(
    served: Served, mac: AsyncClient
) -> None:
    project = await pictured(served)
    answer = await mac.get("/console/project", params={"id": project})
    seen = markup.parse(answer.text)
    taken = (await shown(served, project))["roadmap"][1]["pictured"]
    assert len(taken["pictures"]) == 2 and taken["missing"] == []
    at = f"/console/project/picture?id={project}&picture="
    wanted = [
        (at + one["digest"], f"index.html, {how}")
        for one, how in zip(taken["pictures"], project_words.SIZES.values(), strict=True)
    ]
    assert images(seen) == wanted
    (asked,) = [
        one
        for one in seen.walk()
        if "ela-panel--inset" in (one.get("class") or "") and "Una domanda per te" in one.text()
    ]
    assert images(asked) == wanted, "beside what it asks, once"
    said = text_of(asked)
    assert taken["commit"][:12] in said and "nessuno le ha giudicate" in said
    assert "Le foto sono in cima" in text_of(seen).replace(said, "")
    assert answer.headers["content-security-policy"] == WITH_PICTURES
    for path, _ in wanted:
        got = await mac.get(path)
        assert (got.status_code, got.content) == (200, served.sessions.files[path[-64:]])
        assert got.headers["content-type"] == "image/png"
        assert got.headers["x-content-type-options"] == "nosniff"
        assert got.headers["cross-origin-resource-policy"] == "same-origin"
        assert got.headers["cache-control"] == "no-store"
        assert got.headers["content-security-policy"] == CONTENT_SECURITY_POLICY


async def test_once_answered_the_pictures_are_of_their_stage(
    served: Served, mac: AsyncClient
) -> None:
    project = await pictured(served)
    question = (await asked_of(served, project))["id"]
    await mac.post("/console/project/answer", data={"id": question, "gesture": "yes"})
    await served.still(ProjectId(UUID(project)))
    whole = await shown(served, project)
    assert whole["state"] == "done" and whole["questions"] == []
    seen = await page(mac, "/console/project", id=project)
    assert len(images(seen)) == 2 and "Le foto sono in cima" not in text_of(seen)


async def test_a_picture_that_is_not_there_is_said_with_its_reason_and_in_its_frame(
    served: Served, mac: AsyncClient
) -> None:
    """Neither a yes nor a no: the question is asked, and the reason may hold anybody's words."""
    project = await pictured(served, pictures=(), missing=(f"index.html: {BAD}",))
    answer = await mac.get("/console/project", params={"id": project})
    seen = markup.parse(answer.text)
    assert project_words.STARTED_WITH not in text_of(seen)
    assert (await asked_of(served, project))["cause"] == "LOOK"
    assert images(seen) == [] and found(seen, "script") == []
    (frame,) = [one for one in framed(seen) if project_words.NOT_PICTURED in one]
    assert "alert(1)" in frame
    assert answer.headers["content-security-policy"] == CONTENT_SECURITY_POLICY


async def test_the_line_that_started_what_is_pictured_is_beside_the_pictures(
    served: Served, mac: AsyncClient
) -> None:
    one = Picture(at="/", size=PictureSize.PHONE, digest="a" * 64)
    project = await pictured(served, pictures=(one,), serves=f"npm start # {BAD}")
    seen = await page(mac, "/console/project", id=project)
    (frame,) = [one for one in framed(seen) if project_words.STARTED_WITH in one]
    assert "npm start" in frame and "alert(1)" in frame and found(seen, "script") == []
    assert (await shown(served, project))["roadmap"][1]["pictured"]["serves"] is not None


async def test_the_place_of_a_picture_is_a_session_s_and_stays_text(
    served: Served, mac: AsyncClient
) -> None:
    at = '"><img src=x onerror=alert(1)>\u202e'
    one = Picture(at=at, size=PictureSize.PHONE, digest="a" * 64)
    project = await pictured(served, pictures=(one,))
    seen = await page(mac, "/console/project", id=project)
    ((source, alt),) = images(seen)
    assert source == f"/console/project/picture?id={project}&picture={'a' * 64}"
    assert "onerror" in alt and "\u202e" not in alt and "\u202e" not in raw(seen)


async def test_a_picture_nobody_took_of_this_project_is_not_there(
    served: Served, mac: AsyncClient
) -> None:
    project = await pictured(served)
    other = await born(served)
    digest = (await shown(served, project))["roadmap"][1]["pictured"]["pictures"][0]["digest"]
    served.sessions.files["f" * 64] = b"in no fact"
    for of, named in (
        (other, digest),
        (project, "f" * 64),
        (project, "../plan"),
        (uuid4(), digest),
    ):
        got = await mac.get("/console/project/picture", params={"id": of, "picture": named})
        assert got.status_code == 404 and got.headers["content-type"].startswith("text/html")


# The reports ------------------------------------------------------------------------------------


def reports_in(element: markup.Element) -> list[str]:
    """The reports of a page, each with all it says."""
    whole = [
        text_of(one)
        for one in element.walk()
        if "ela-panel--inset" in (one.get("class") or "") and "Com'è finita" in text_of(one)
    ]
    return whole


async def test_a_session_that_is_over_has_its_report_with_whose_words_are_whose(
    served: Served, mac: AsyncClient
) -> None:
    ends = {
        "choices": (SessionChoice(what="ho scelto HTML", why="basta"),),
        "windows": (PlanWindow(name="five_hour", used=0.25),),
        "declared_cost": "0.25",
    }
    first = FakeLeg(replace(end("worker", done=True, **ends), text=f"ho fatto il conto {BAD}"))
    project = await agreed(served, first, judged(), shows("second", "index.html"), judged())
    seen = await page(mac, "/console/project", id=project)
    second, one, plan = reports_in(seen)
    assert "Tappa 2: La pagina" in second and "Fatto Il conto Manca La pagina" in second
    assert "una domanda ti aspetta" in second and "Consumo" not in second
    for said in (
        *("Tappa 1: Il conto", "ha detto che la tappa è finita", "Il suo controllo passato"),
        *("Da scegliere niente", "Piano, five_hour usato al 25%", "circa 0.25 $", "di lavoro"),
        *("Che cosa ha scelto da sola ho scelto HTML; basta", "Con le parole della sessione"),
    ):
        assert said in one, said
    assert "L'obiettivo e la roadmap" in plan and "controllo" not in plan
    assert "ho fatto il conto" in " ".join(framed(seen)) and found(seen, "script") == []


async def test_only_the_last_reports_are_on_the_page_and_it_says_how_many_there_are(
    served: Served, mac: AsyncClient
) -> None:
    whole = await shown(served, await agreed(served, done(), judged(), done("second"), judged()))
    detail = ProjectDetail.model_validate(whole)
    many = detail.model_copy(update={"reports": detail.reports[:1] * (REPORTS_MOST + 2)})
    seen = markup.parse(str(project_parts.reports("command-center", many)))
    assert len(reports_in(seen)) == REPORTS_MOST
    assert f"gli ultimi {REPORTS_MOST}, di {REPORTS_MOST + 2}" in text_of(seen)
    assert "gli ultimi" not in str(project_parts.reports("command-center", detail))


def report(**what: Any) -> ReportOut:
    bare: dict[str, Any] = {
        **{
            "trade": LegTrade.WORK,
            "stage": 1,
            "reason": None,
            "proposed": False,
            "finished": False,
        },
        **{"began": "2026-12-26T10:00:00Z", "ended": "2026-12-26T10:05:00Z", "commit": None},
        **{"checked": None, "done": (), "left": ("a", "b"), "asked": False, "to_choose": ()},
        **{
            "answered": 0,
            "choices": (),
            "windows": (),
            "cost": None,
            "worked": 300.0,
            "slept": 0.0,
            "says": "",
        },
        **{"quiet": (), "there": None, "yes": None},
    }
    return ReportOut(**{**bare, **what})


@pytest.mark.parametrize(
    ("what", "name", "said"),
    [
        ({}, "Com'è finita", "senza dire com'è andata"),
        ({"asked": True}, "Com'è finita", "si è fermata a chiedere"),
        ({"answered": 1}, "Com'è finita", "senza dire com'è andata"),
        ({"reason": "project.silent"}, "Com'è finita", "non come doveva: project.silent"),
        ({"finished": True}, "Il suo controllo", "non c'è ancora"),
        ({"checked": False}, "Il suo controllo", "non passato"),
        ({"answered": 1}, "Da scegliere", "niente: alla domanda che c'era è già stato risposto"),
        ({"to_choose": (uuid4(), uuid4())}, "Da scegliere", "2 domande ti aspettano"),
        ({}, "Fatto", "niente ancora"),
        ({"done": ("a", "b"), "left": ()}, "Manca", "niente"),
        ({"left": ("a\u202e",)}, "Manca", "a\\u202e"),
    ],
)
def test_the_facts_of_a_report_are_said_in_the_words_of_the_pages(
    what: dict[str, Any], name: str, said: str
) -> None:
    assert dict(project_words.report_said(report(**what)))[name] == said


@pytest.mark.parametrize(
    ("worked", "slept", "said"),
    [
        (20, 0, "meno di un minuto di lavoro"),
        (70, 50, "un minuto di lavoro"),
        (300, 3_600, "5 minuti di lavoro; il Mac ha dormito un'ora"),
        (7_500, 90_000, "2 ore e 5 minuti di lavoro; il Mac ha dormito 25 ore"),
    ],
)
def test_how_long_it_took_is_said_and_the_sleep_apart(worked: int, slept: int, said: str) -> None:
    when = dict(project_words.report_said(report(worked=worked, slept=slept)))["Quando"]
    assert when.endswith(f": {said}")


# The words, one by one --------------------------------------------------------------------------


A_YES = {"given": "2027-01-02T09:00:00Z", "until": "2027-01-02T10:00:00Z", "over": False}


def out(**what: Any) -> ProjectOut:
    bare: dict[str, Any] = {
        "id": uuid4(),
        "created_at": "2026-12-26T10:00:00Z",
        "phrase": "x",
        "folder": None,
        "model": None,
        "state": State.WORKING,
        "what": "",
        "reason": None,
        "why": "",
        "until": None,
        "yes": None,
        "needs": None,
        "going": None,
        "phone": True,
        "task": uuid4(),
        "stages": 3,
        "done": 1,
    }
    return ProjectOut(**{**bare, **what})


def test_every_word_there_can_be_has_its_words() -> None:
    assert set(project_words.STATE_WORDS) == set(project_words.LIGHTS) == set(State)
    assert set(project_words.STAGE_WORDS) == set(StageState)
    for needs in Needed:
        assert project_words.now(out(state=State.WAITS_FOR_YOU, needs=needs))
    legs = [(trade, trade not in TO_GITHUB) for trade in LegTrade]  # no session goes there
    for trade, session in [*legs, (LegTrade.WORK, False), (LegTrade.CHECK, False)]:
        assert project_words.now(out(going=GoingOut(trade=trade, stage=2, session=session)))
    assert set(project_words.SIZES) == set(PictureSize)
    assert set(project_words.REMOTE_SAYS) == set(RemoteSays)
    yes, *others = [project_words.REMOTE_SAYS[one] for one in RemoteSays]
    assert yes == "passati" and yes not in others, "what is not a yes is never told as one"
    assert set(project_words.STARTS) == set(Starts)
    ways = {one for choices in CHOICES.values() for one in choices}
    assert set(project_words.WAYS) == set(project_words._TAKEN_WAYS) == ways  # noqa: SLF001


@pytest.mark.parametrize(
    ("what", "said"),
    [
        ({"going": GoingOut(trade=LegTrade.WORK, stage=2, session=True)}, "alla tappa 2 di 3"),
        (
            {"going": GoingOut(trade=LegTrade.CHECK, stage=2, session=True)},
            "ELA controlla la tappa 2 di 3",
        ),
        (
            {"going": GoingOut(trade=LegTrade.CHECK, stage=2, session=False)},
            "ELA fa le foto della tappa 2 di 3",
        ),
        (
            {"going": GoingOut(trade=LegTrade.PLAN, stage=None, session=True)},
            "scrive l'obiettivo e la roadmap",
        ),
        (
            {"going": GoingOut(trade=LegTrade.WORK, stage=None, session=False)},
            "ELA scrive nel progetto l'obiettivo e la roadmap",
        ),
        ({}, "sta per andare avanti"),
        ({"state": State.DONE}, "ogni tappa è fatta"),
        ({"state": State.CLOSED}, "l'hai chiuso"),
        ({"state": State.STOPPED}, "non lo sa leggere"),
        ({"state": State.STOPPED, "needs": Needed.RESUME}, "l'hai fermato tu"),
        ({"state": State.WAITS, "until": "2027-01-02T10:00:00Z"}, "da sé dopo il 02/01 alle "),
        ({"state": State.WAITS, "reason": LOGIN_EXPIRED}, "ela project login"),
        ({"state": State.WAITS, "reason": "project.battery"}, "da sé quando è passato"),
        ({"state": State.WAITS, "reason": NOT_ANSWERED}, "nessuno ha risposto in tempo"),
        ({"state": State.WAITS, "yes": A_YES}, "hai detto di sì a ciò che andrebbe su GitHub"),
        ({"state": State.WAITS, "yes": A_YES}, "vale fino al 02/01 alle "),
        ({"state": State.WAITS, "yes": A_YES | {"over": True}}, "è scaduto il 02/01 alle "),
        ({"state": State.WAITS, "yes": A_YES | {"over": True}}, "quando può, ELA te lo richiede"),
    ],
)
def test_what_it_does_now_is_said_in_the_words_of_the_pages(
    what: dict[str, Any], said: str
) -> None:
    assert said in project_words.now(out(**what))


async def test_what_goes_now_is_what_the_route_says(served: Served, mac: AsyncClient) -> None:
    project = await proposed(served, done(), judged())
    fingerprint = (await shown(served, project, "/plan"))["fingerprint"]
    served.sessions.held = asyncio.Event()
    await served.client.post(f"/projects/{project}/yes", json={"fingerprint": fingerprint})
    async with asyncio.timeout(PATIENCE):
        while len(served.sessions.legs) < 2:
            await asyncio.sleep(0.01)
    assert (await shown(served, project))["going"] == {
        "trade": "WORK",
        "stage": 1,
        "session": True,
    }
    seen = text_of(await page(mac, "/console/project", id=project))
    assert "lavora una sessione lavora alla tappa 1 di 2" in seen
    served.sessions.held.set()
    await served.still(ProjectId(UUID(project)))


@pytest.mark.parametrize("cause", list(project_words.YES_WORDS))
def test_every_yes_says_to_what_it_is(cause: QuestionCause) -> None:
    from ela.executive.answers import _YES

    assert set(project_words.YES_WORDS) == set(project_words._TAKEN_YES) == set(_YES)
    given = _answered(cause=cause, taken=As.YES, by_ela=True, choices=("sì",))
    assert project_words.answered(given).startswith("Il tuo sì")


def _answered(**what: Any) -> Any:
    from ela.api.schemas import AnsweredOut

    bare: dict[str, Any] = {
        "id": uuid4(),
        "created_at": "2026-12-26T10:00:00Z",
        "project_id": uuid4(),
        "by_ela": False,
        "cause": QuestionCause.STUCK,
        "text": "x",
        "choices": (),
        "answer": "y",
        "answered_at": None,
        "taken": As.WORDS,
        "what": "",
        "has_a_yes": False,
    }
    return AnsweredOut(**{**bare, **what})


def test_words_where_no_yes_was_waited_for_are_only_words() -> None:
    assert project_words.answered(_answered()) == "Parole tue: la sessione le sente."
    assert "non un sì" not in project_words.answered(_answered(by_ela=True))


def test_a_check_names_what_failed_and_what_there_was_none_of() -> None:
    checked = CheckOut(
        commit="c" * 40,
        passed=False,
        why="no",
        judged="",
        tests=(
            TestsRan(command="make\u202e a", passed=True, how="0"),
            TestsRan(command="make b", passed=False, how="1"),
        ),
        absent=("una pagina",),
        touched=("a.py",),
        shown=("CLAUDE.md",),
    )
    said = project_words.check_said(checked)
    assert said[0] == ("Controllo", "non passato")
    assert [one for one, _ in said[1:]] == [
        "Prova passata",
        "Prova fallita",
        "Nessun controllo di",
        "Ha cambiato un file di una tappa già fatta",
        "Ha cambiato ciò che una sessione legge come istruzioni",
    ]
    assert "\u202e" not in repr([words for _, words in said])


@pytest.mark.parametrize(
    ("left", "said"),
    [
        (0, "+2 −1"),
        (1, "+2 −1, e 1 riga che non è qui"),
        (3, "+2 −1, e altre 3 righe che non sono qui"),
    ],
)
def test_how_much_of_a_file_is_not_here_is_said(left: int, said: str) -> None:
    one = FileDiffOut(path="a", added=2, removed=1, text="x", left_out=left, binary=False)
    assert project_words.file_said(one) == said


def test_empty_lines_do_not_push_words_out_of_their_frame() -> None:
    assert project_words.inert("a\n\n  \n\u2028\u2028b\n") == ("a", "b")
    assert project_words.inert(" \n") == ()


def test_the_cost_is_a_number_nobody_charges() -> None:
    assert project_words.cost_said(Decimal("0.0499")).startswith("circa 0.05 $")


def test_every_page_of_the_projects_is_a_route_of_the_console() -> None:
    coded = {
        (method, route.path)
        for route in console_projects.router.routes
        for method in getattr(route, "methods", ())
    }
    assert coded == {(method, path) for method, path in CONSOLE_ROUTES if "project" in path}
    assert parse_qs(urlsplit("/console/project?id=x").query) == {"id": ["x"]}
