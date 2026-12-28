"""The projects over the API (M14.7, ADR 0084 §7): from a sentence to a stage that is done, what
each of the two yeses is to, what is refused and why, and who may say anything at all."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.routing import APIRoute
from httpx import ASGITransport, AsyncClient, Response

from ela.api import projects, security
from ela.api.projects import ALL_AT_THE_END
from ela.api.security import SURFACES
from ela.composition.fences import PACKAGE_SITES
from ela.devices import LOCAL_USER
from ela.domain import (
    PHRASE_CHARS,
    CopyMade,
    ErrorMetadata,
    ModelChosen,
    PlanApproved,
    PlanWindow,
    ProjectId,
    SessionChoice,
)
from ela.executive.disclosure import LINKS, where_it_goes
from ela.executive.roadmap import files
from ela.ports import (
    FOLDER_CHANGED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    NO_FENCE,
    PROJECT_NOT_NOW,
    FileDiff,
    FoundFolder,
)
from ela.testing.fakes import FakeLeg
from tests.api.projects import PATIENCE, Served, serving
from tests.api.support import BASE
from tests.api.test_questions import every_identity_but_the_core
from tests.composition.support import create_schema, database_url, declare
from tests.executive.rig import (
    broke,
    done,
    end,
    judged,
    planned,
)
from tests.executive.told import PLAN

PHRASE = "una pagina con le ore di apertura <b>del negozio</b>"
MODEL = "claude-opus-5-6"


@pytest.fixture
async def served(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as one:
        yield one


async def born(served: Served, folder: str | None = None) -> str:
    answer = await served.client.post("/projects", json={"phrase": PHRASE, "folder": folder})
    assert answer.status_code == 200, answer.text
    return str(answer.json()["id"])


async def says(served: Served, project: str, what: str, **body: Any) -> Response:
    """What the user says of a project, and everything that goes on by itself after it."""
    answer = await served.client.post(f"/projects/{project}/{what}", json=body or None)
    await served.still(ProjectId(UUID(project)))
    return answer


async def shown(served: Served, project: str, page: str = "") -> Any:
    answer = await served.client.get(f"/projects/{project}{page}")
    assert answer.status_code == 200, answer.text
    return answer.json()


async def proposed(served: Served, *then: Any) -> str:
    """A project whose goal and roadmap wait for the yes; ``then`` are the legs after it."""
    served.sessions.ends = [planned(), *then]
    project = await born(served)
    assert (await says(served, project, "model", model=MODEL)).status_code == 200
    return project


async def agreed(served: Served, *then: Any) -> str:
    project = await proposed(served, *then)
    page = await shown(served, project, "/plan")
    assert (await says(served, project, "yes", fingerprint=page["fingerprint"])).status_code == 200
    return project


def refused(answer: Response, code: str) -> str:
    """A refusal by the wire code of the projects, with ``code`` as its first word."""
    assert answer.status_code == 409, answer.text
    error = answer.json()["error"]
    assert error["code"] == "project.refused"
    first, _, why = error["message"].partition(": ")
    assert first == code and why
    return str(why)


async def facts(served: Served, project: str) -> list[Any]:
    from uuid import UUID

    return [
        one.fact for one in await served.ela.projects._projects.events(ProjectId(UUID(project)))
    ]


# From a sentence to a stage that is done --------------------------------------------------------


async def test_a_project_is_born_and_nothing_begins(served: Served) -> None:
    answer = await served.client.post("/projects", json={"phrase": f"  {PHRASE} "})
    born = answer.json()
    assert (born["phrase"], born["folder"], born["model"]) == (PHRASE, None, None)
    assert (born["state"], born["needs"], born["stages"]) == ("waits for you", "model", 0)
    assert (await served.client.get("/projects")).json() == [born]
    assert served.sessions.legs == []
    whole = await shown(served, born["id"])
    assert (whole["goal"], whole["roadmap"], whole["questions"]) == (None, [], [])


async def test_a_project_goes_from_the_sentence_to_what_there_is_to_look_at(
    served: Served,
) -> None:
    choice = SessionChoice(what="ho scelto HTML", why="basta")
    window = PlanWindow(name="five_hour", used=0.25)
    ends = {"choices": (choice,), "windows": (window,), "declared_cost": "0.25"}
    worked = FakeLeg(end("worker", done=True, **ends))
    seen = judged(why="è come dice il criterio")
    project = await agreed(served, worked, seen, done("second"), judged())

    whole = await shown(served, project)
    assert whole["goal"] == PLAN.goal
    assert [one["title"] for one in whole["roadmap"]] == [one.title for one in PLAN.stages]
    first, second = whole["roadmap"]
    assert (first["state"], second["state"], whole["done"]) == ("done", "now", 1)
    assert first["checked"]["passed"] and first["checked"]["judged"] == "è come dice il criterio"
    assert whole["choices"] == [choice.model_dump()]
    assert [(one["name"], one["used"]) for one in whole["windows"]] == [("five_hour", 0.25)]
    assert whole["cost"] == "0.25"
    assert (whole["state"], whole["needs"], whole["reason"]) == (
        "waits for you",
        "answer",
        "project.look",
    )
    (asked,) = whole["questions"]
    assert (await served.client.get("/questions")).json()["questions"] == [asked]
    # What the question tells to look for is there: the command, for the commit it asks of.
    assert "with the command that the project shows" in asked["text"]
    assert second["checked"]["commit"] in whole["take"]
    assert UUID(project).hex in whole["take"]


async def test_work_that_did_not_pass_is_not_there_to_be_taken(served: Served) -> None:
    project = await agreed(served, done(), judged(False, why="non lo fa"), broke(NO_FENCE))
    assert (await shown(served, project))["take"] is None


async def test_who_said_it_is_the_user_and_is_in_the_facts(served: Served) -> None:
    project = await agreed(served, done(), judged())
    kept = await facts(served, project)
    (model,) = [one for one in kept if isinstance(one, ModelChosen)]
    (yes,) = [one for one in kept if isinstance(one, PlanApproved)]
    assert (model.model, model.by, model.seen) == (MODEL, LOCAL_USER.id, None)
    assert yes.by == LOCAL_USER.id


# The page of the model --------------------------------------------------------------------------


async def test_the_page_of_the_model_shows_the_folder_the_models_and_where_it_goes(
    served: Served,
) -> None:
    served.sessions.folder = FoundFolder("c" * 40, ("CLAUDE.md", ".mcp.json"), "the-mark")
    project = await born(served, "/a/folder")
    page = await shown(served, project, "/model")
    assert page["folder"] == {
        "path": "/a/folder",
        "commit": "c" * 40,
        "speaks": ["CLAUDE.md", ".mcp.json"],
    }
    assert page["seen"] == "the-mark"
    assert page["phrase"] == PHRASE, "the yes sends it: the page has to say so (decision 148)"
    assert page["models"] == [{"id": MODEL, "name": "Opus", "says": "the first", "first": True}]
    goes = where_it_goes(served.ela.settings.training_seen)
    assert [(one["title"], tuple(one["lines"])) for one in page["where_it_goes"]] == [
        (one.title, one.lines) for one in goes
    ]
    assert [(one["name"], one["url"]) for one in page["links"]] == list(LINKS)
    assert served.sessions.legs == [], "looking says no word to any model"


async def test_a_yes_to_a_model_is_to_the_folder_its_page_showed(served: Served) -> None:
    """The mark that goes back is the one of the page: without it, or with another, nothing."""
    project = await born(served, "/a/folder")
    for seen in (None, "another"):
        refused(await says(served, project, "model", model=MODEL, seen=seen), FOLDER_CHANGED)
    assert (await shown(served, project))["needs"] == "model"
    assert served.sessions.opened == [] and served.sessions.legs == []
    served.sessions.ends = [planned()]
    assert (await says(served, project, "model", model=MODEL, seen="seen")).status_code == 200
    (chosen,) = [one for one in await facts(served, project) if isinstance(one, ModelChosen)]
    assert chosen.seen == "seen"
    assert any(isinstance(one, CopyMade) for one in await facts(served, project))


async def test_a_model_the_plan_does_not_offer_is_refused(served: Served) -> None:
    project = await born(served)
    assert MODEL in refused(await says(served, project, "model", model="opus-9"), MODEL_GONE)
    assert served.sessions.legs == []


@pytest.mark.parametrize("what", ["folder", "offered"])
async def test_what_the_machine_refuses_is_said_with_its_code(served: Served, what: str) -> None:
    project = await born(served, "/a/folder")
    setattr(served.sessions, what, ErrorMetadata(code=LOGIN_EXPIRED, message="do it again"))
    assert "do it again" in refused(
        await served.client.get(f"/projects/{project}/model"), LOGIN_EXPIRED
    )
    refused(await says(served, project, "model", model=MODEL, seen="seen"), LOGIN_EXPIRED)
    assert served.sessions.legs == []


# The page of the yes ----------------------------------------------------------------------------


async def test_the_page_of_the_yes_shows_the_two_files_byte_by_byte(served: Served) -> None:
    project = await proposed(served)
    page = await shown(served, project, "/plan")
    assert {name: text.encode() for name, text in page["files"].items()} == files(PLAN)
    assert page["model"] == MODEL
    assert page["where_it_goes"] and page["links"]
    assert [(one["manager"], tuple(one["sites"])) for one in page["packages"]] == [
        (one, PACKAGE_SITES[one]) for one in PLAN.managers
    ]


async def test_the_sites_of_the_page_are_the_ones_the_yes_opens(served: Served) -> None:
    """One table, handed to the page and to the fences by the same composition."""
    wants = PLAN.model_copy(update={"managers": ("npm", "pip")})
    served.sessions.ends = [planned(wants)]
    project = await born(served)
    await says(served, project, "model", model=MODEL)
    page = await shown(served, project, "/plan")
    assert [one["manager"] for one in page["packages"]] == ["npm", "pip"]
    assert all(one["sites"] for one in page["packages"])
    assert served.ela.package_sites is PACKAGE_SITES


async def test_a_roadmap_that_shows_everything_at_the_end_is_said_so(served: Served) -> None:
    first, second = PLAN.stages
    late = PLAN.model_copy(update={"stages": (first, first, first, second)})
    served.sessions.ends = [planned(late)]
    project = await born(served)
    await says(served, project, "model", model=MODEL)
    page = await shown(served, project, "/plan")
    assert (page["notes"], page["stages"]) == ([ALL_AT_THE_END], 4)


async def test_a_yes_is_to_the_two_files_its_page_showed(served: Served) -> None:
    project = await proposed(served, planned(PLAN.model_copy(update={"goal": "un altro"})))
    first = (await shown(served, project, "/plan"))["fingerprint"]
    refused(await says(served, project, "yes", fingerprint="0" * 64), PROJECT_NOT_NOW)
    await says(served, project, "change", words="un altro obiettivo")
    second = (await shown(served, project, "/plan"))["fingerprint"]
    assert second != first
    refused(await says(served, project, "yes", fingerprint=first), PROJECT_NOT_NOW)
    assert len(served.sessions.legs) == 2, "no work began"
    assert (await says(served, project, "yes", fingerprint=second)).status_code == 200


async def test_a_yes_is_said_once(served: Served) -> None:
    project = await agreed(served, done(), judged())
    refused(await served.client.get(f"/projects/{project}/plan"), PROJECT_NOT_NOW)
    yes = [one for one in await facts(served, project) if isinstance(one, PlanApproved)]
    refused(await says(served, project, "yes", fingerprint=yes[0].fingerprint), PROJECT_NOT_NOW)


# What the user wants of the work ----------------------------------------------------------------


async def test_a_stop_ends_what_goes_and_going_on_begins_again(served: Served) -> None:
    project = await proposed(served, done(), judged())
    page = await shown(served, project, "/plan")
    served.sessions.held = asyncio.Event()
    await served.client.post(f"/projects/{project}/yes", json={"fingerprint": page["fingerprint"]})
    async with asyncio.timeout(PATIENCE):
        while len(served.sessions.legs) < 2:
            await asyncio.sleep(0.01)
    assert (await shown(served, project))["what"].startswith("a session works on stage 1")
    refused(await served.client.post(f"/projects/{project}/forget"), PROJECT_NOT_NOW)

    halted = await says(served, project, "stop")
    assert (halted.json()["state"], halted.json()["needs"]) == ("stopped", "resume")
    refused(await says(served, project, "stop"), PROJECT_NOT_NOW)
    legs = len(served.sessions.legs)
    served.sessions.held = None
    assert (await says(served, project, "resume")).json()["state"] == "working"
    assert len(served.sessions.legs) > legs


async def test_going_on_after_what_was_mended(served: Served) -> None:
    served.sessions.ends = [broke(NO_FENCE), planned()]
    project = await born(served)
    refused(await says(served, project, "resume"), PROJECT_NOT_NOW)
    await says(served, project, "model", model=MODEL)
    whole = await shown(served, project)
    assert (whole["needs"], whole["reason"]) == ("resume", NO_FENCE)
    assert (await says(served, project, "resume")).status_code == 200
    assert (await shown(served, project))["needs"] == "yes"


async def test_a_change_needs_something_to_change(served: Served) -> None:
    project = await born(served)
    refused(await says(served, project, "change", words="meno tappe"), PROJECT_NOT_NOW)


async def test_the_words_of_a_change_reach_the_session_that_proposes_again(
    served: Served,
) -> None:
    project = await proposed(served, planned())
    assert (await says(served, project, "change", words="meno tappe")).status_code == 200
    assert "meno tappe" in served.sessions.legs[-1].prompt
    assert (await shown(served, project))["needs"] == "yes"


async def test_a_closed_project_is_closed_for_ever_and_can_be_forgotten(served: Served) -> None:
    project = await proposed(served)
    assert (await says(served, project, "close")).json()["state"] == "closed"
    for page in ("/model", "/plan"):
        refused(await served.client.get(f"/projects/{project}{page}"), PROJECT_NOT_NOW)
    sent: dict[str, dict[str, Any]] = {
        "model": {"model": MODEL},
        "yes": {"fingerprint": "x"},
        "change": {"words": "x"},
        "stop": {},
        "resume": {},
        "close": {},
    }
    for what, body in sent.items():
        refused(await says(served, project, what, **body), PROJECT_NOT_NOW)
    assert (await says(served, project, "forget")).json() == {"records": 1}
    assert [str(one) for one in served.sessions.forgotten] == [project]


async def test_the_diff_is_the_stage_s_or_the_whole(served: Served) -> None:
    project = await agreed(served, done(), judged(), done("second"), judged())
    asked: list[bool] = []

    async def diff(_: ProjectId, commit: str | None = None, *, whole: bool = False) -> Any:
        asked.append(whole)
        return (FileDiff("a.html", 2, 1, "+<p>\n", 3, False),)

    served.sessions.diff = diff  # type: ignore[method-assign]
    (one,) = await shown(served, project, "/diff")
    await shown(served, project, "/diff?whole=true")
    assert asked == [False, True]
    assert one == {
        "path": "a.html",
        "added": 2,
        "removed": 1,
        "text": "+<p>\n",
        "left_out": 3,
        "binary": False,
    }


# What is no project, and who is no user ---------------------------------------------------------


@pytest.mark.parametrize(
    ("what", "body"),
    [
        ("", {}),
        ("", {"phrase": "   "}),
        ("", {"phrase": "x" * (PHRASE_CHARS + 1)}),
        ("", {"phrase": "x", "folder": ""}),
        ("", {"phrase": "x", "model": "opus"}),
        ("/model", {}),
        ("/model", {"model": ""}),
        ("/model", {"model": MODEL, "by": "me"}),
        ("/yes", {}),
        ("/yes", {"fingerprint": ""}),
        ("/yes", {"fingerprint": "x", "by": "me"}),
        ("/change", {"words": " \n "}),
        ("/change", {"words": "x" * (PHRASE_CHARS + 1)}),
    ],
)
async def test_a_body_that_says_less_or_more_is_refused(
    served: Served, what: str, body: dict[str, Any]
) -> None:
    project = f"/{await born(served)}" if what else ""
    before = len(await served.ela.projects.all())
    answer = await served.client.post(f"/projects{project}{what}", json=body)
    assert answer.status_code == 422, answer.text
    assert len(await served.ela.projects.all()) == before


def every_route(project: str) -> list[tuple[str, str, dict[str, Any] | None]]:
    at = f"/projects/{project}"
    return [
        ("POST", "/projects", {"phrase": "un'altra"}),
        ("GET", "/projects", None),
        ("GET", at, None),
        ("GET", f"{at}/diff", None),
        ("GET", f"{at}/model", None),
        ("POST", f"{at}/model", {"model": MODEL}),
        ("GET", f"{at}/plan", None),
        ("POST", f"{at}/yes", {"fingerprint": "x"}),
        ("POST", f"{at}/change", {"words": "x"}),
        ("POST", f"{at}/stop", None),
        ("POST", f"{at}/phone", {"open": False}),
        ("POST", f"{at}/resume", None),
        ("POST", f"{at}/wish", {"words": "stanotte no"}),
        ("POST", f"{at}/unwish", {"wish": str(uuid4())}),
        ("POST", f"{at}/notice", {"notice": str(uuid4()), "word": None}),
        ("POST", f"{at}/close", None),
        ("POST", f"{at}/forget", None),
        ("GET", f"{at}/repository", None),
        ("POST", f"{at}/repository", {"repository": None}),
        ("POST", f"{at}/whole", {"commit": "x"}),
    ]


async def test_a_project_there_is_not_is_not_found(served: Served) -> None:
    for method, path, body in every_route(str(uuid4()))[2:]:
        answer = await served.client.request(method, path, json=body)
        assert answer.status_code == 404, f"{method} {path}: {answer.text}"


async def test_only_the_user_says_anything_and_sees_anything(
    served: Served, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nobody else ELA knows reaches one of these routes: not a node, not a guided session — which
    is a program of a vendor's, as the sessions of a project are —, not yet the pages."""
    project = await proposed(served)
    page = await shown(served, project, "/plan")
    known = await every_identity_but_the_core(served)
    assert {one.prefix for one in SURFACES} < set(known)
    routes = every_route(project)
    yes = ("POST", f"/projects/{project}/yes", {"fingerprint": page["fingerprint"]})
    monkeypatch.setattr(security, "from_this_machine", lambda request: True)
    async with AsyncClient(transport=ASGITransport(app=served.app), base_url=BASE) as anonymous:
        for who, headers in known.items():
            for method, path, body in [*routes, yes]:
                answer = await anonymous.request(method, path, headers=headers, json=body)
                assert answer.status_code == 401, f"{who} on {method} {path}"
                assert "negozio" not in answer.text
    assert (await shown(served, project))["needs"] == "yes"
    assert len(await served.ela.projects.all()) == 1


def test_the_list_of_the_routes_is_the_whole_list() -> None:
    """A route added tomorrow is asked «who may» by the test above, or this one is red."""
    coded = {
        (method, route.path.replace("{project}", "x"))
        for route in projects.router.routes
        if isinstance(route, APIRoute)
        for method in route.methods
    }
    assert coded == {(method, path) for method, path, _ in every_route("x")}


async def test_the_words_of_the_user_and_of_the_session_reach_no_audit(served: Served) -> None:
    project = await agreed(served, done(), judged(why="parole del giudice"))
    await says(served, project, "change", words="parole del cambio")
    written = repr(await served.ela.audit.read())
    for words in (PHRASE, PLAN.goal, "parole del giudice", "parole del cambio"):
        assert words not in written
