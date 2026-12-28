"""The pages of a project that goes to GitHub (M14.7, ADR 0085): where the user says to which
repository, what becomes of the work there, the yes to the whole of it, and what the phone sees."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from ela.api import companion_projects, console_projects, project_words
from ela.api.console import FROM_AWAY
from ela.api.project_words import (
    NO_WORK_YET,
    NO_WORKFLOWS,
    WAYS,
    WHAT_GOES_THERE,
    WORDS_FOR_NOBODY,
)
from ela.api.schemas import GitHubOut, SentOut
from ela.domain import (
    REPOSITORY_PATTERN,
    ErrorMetadata,
    LegTrade,
    ProjectId,
    Question,
    QuestionCause,
    QuestionId,
    RemoteChecked,
    RemoteSays,
    RepositoryNamed,
    StageStopped,
    WholeApproved,
)
from ela.executive import executor
from ela.executive.answers import As
from ela.executive.moves import ELA_ASKS
from ela.executive.remote import CHOICES, GO_ON_WITHOUT, WITHOUT_GITHUB
from ela.ports import GITHUB_KEY, RemoteRun, Starts, TakenWork, ToSend, Workflow
from tests.api.projects import Served, serving
from tests.api.support import note_plan
from tests.api.test_companion_projects import AWAY, iphone, looking
from tests.api.test_console_projects import console
from tests.api.test_projects import born, facts, proposed, shown
from tests.api.test_projects_on_github import (
    CI,
    REPOSITORY,
    answers,
    asking,
    finished,
    question,
)
from tests.composition.support import create_schema, database_url, declare
from tests.design import markup
from tests.executive.rig import done, judged
from tests.executive.told import commit


@pytest.fixture
async def served(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as one:
        one.host.names = {"refs/heads/main": commit("a")}
        one.host.known, one.host.under = {commit("a")}, {commit("a")}
        one.sessions.commits = [TakenWork(at * 40) for at in "123456789"]
        yield one


@pytest.fixture
async def mac(served: Served) -> AsyncIterator[AsyncClient]:
    async with console(served) as one:
        yield one


async def page(browser: AsyncClient, path: str, **asked: str) -> str:
    answer = await browser.get(path, params=asked)
    assert answer.status_code == 200, answer.text
    return str(answer.text)


# Where the work goes ----------------------------------------------------------------------------


async def test_the_page_proposes_the_origin_of_the_folder_and_the_gesture_names_it(
    served: Served, mac: AsyncClient
) -> None:
    served.sessions.comes_from = REPOSITORY
    project = await born(served, "/a/folder")
    assert "/console/project/repository?id=" in await page(mac, "/console/project", id=project)
    text = await page(mac, "/console/project/repository", id=project)
    said = markup.parse(text).text()
    assert WHAT_GOES_THERE in said and "privato" in said and NO_WORK_YET in said
    assert f'value="{REPOSITORY}"' in text
    assert (await shown(served, project))["github"] is None
    sent = {"id": project, "repository": REPOSITORY}
    assert (await mac.post("/console/project/repository", data=sent)).status_code == 303
    (named,) = [one for one in await facts(served, project) if isinstance(one, RepositoryNamed)]
    assert named.repository == REPOSITORY
    again = await page(mac, "/console/project/repository", id=project)
    assert "Non mandare più niente su GitHub" in again
    assert (await mac.post("/console/project/repository", data={"id": project})).status_code == 303
    assert (await shown(served, project))["github"] is None


async def test_the_page_says_what_would_start_there_and_what_to_put_there_first(
    served: Served, mac: AsyncClient
) -> None:
    project = await proposed(served)
    asked = {"id": project, "name": REPOSITORY}
    first = {"first": commit("a"), "last": commit("a"), "roots": (commit("a"),)}
    served.sessions.sends = ToSend(1, yours=1, common=False, **first)
    served.host.names.clear()
    served.host.under.clear()
    said = markup.parse(await page(mac, "/console/project/repository", **asked)).text()
    assert NO_WORKFLOWS in said
    assert f"push https://github.com/{REPOSITORY}.git {commit('a')}:refs/heads/main" in said
    assert "Con quel comando parte un commit tuo: aaaaaaaaaaaa." in said
    served.sessions.sends = ToSend(
        3, yours=3, first=commit("7"), last=commit("a"), common=False, roots=(commit("a"),)
    )
    said = markup.parse(await page(mac, "/console/project/repository", **asked)).text()
    assert "Con quel comando partono 3 commit tuoi, dal 777777777777 al aaaaaaaaaaaa." in said
    served.sessions.sends = ToSend(1, common=False, roots=(commit("a"),))  # born from no folder
    served.host.key_until = datetime(2027, 3, 1, 10, tzinfo=UTC)
    said = markup.parse(await page(mac, "/console/project/repository", **asked)).text()
    assert "refs/heads/main" in said and "Con quel comando" not in said
    assert "La tua chiave" in said and "vale fino al" in said and "2027" in said
    served.sessions.sends = ToSend(
        3, yours=3, common=False, roots=(commit("a"),), keys=(commit("7"),)
    )
    said = markup.parse(await page(mac, "/console/project/repository", **asked)).text()
    assert "Con quel comando" not in said and "refs/heads/main" not in said
    assert "Lì non può andare" in said and "7" * 12 in said
    served.sessions.sends = ToSend(1, yours=1, common=False, **first)
    bold = Workflow("<b>.yml", Starts.NO, Starts.YES, ("*",))
    served.sessions.starting = (CI, bold)
    text = await page(mac, "/console/project/repository", **asked)
    said = markup.parse(text).text()
    assert f"{CI.path}: al push parte, alla pull request forse parte" in said
    assert "nomina dei segreti: DEPLOY" in said and "nomina dei segreti: tutti" in said
    assert "<b>.yml" not in text and NO_WORKFLOWS not in said


async def test_a_browser_does_not_send_what_is_not_a_name(served: Served, mac: AsyncClient) -> None:
    """An address may have a key in it, and what is sent stays in the history of the browser. Its
    ``pattern`` is of the whole value, and there a bar and a hyphen are always written escaped."""
    text = await page(mac, "/console/project/repository", id=await born(served))
    (field,) = re.findall(r'<input [^>]*id="project-repository"[^>]*>', text)
    (pattern,) = re.findall(r' pattern="([^"]+)"', field)

    assert f"^{pattern.replace(chr(92) + '-', '-').replace(chr(92) + '/', '/')}$" == (
        REPOSITORY_PATTERN
    )
    assert not re.search(r"(?<!\\)-(?=\])|(?<!\\)/", pattern)


async def test_a_public_one_says_it_and_one_that_cannot_be_says_why_and_has_no_button(
    served: Served, mac: AsyncClient
) -> None:
    project = await born(served)
    asked = {"id": project, "name": REPOSITORY}
    served.host.private = False
    text = await page(mac, "/console/project/repository", **asked)
    assert "PUBBLICO" in text and f"Il lavoro va in {REPOSITORY}" in text
    served.host.wrong["repository"] = ErrorMetadata(code=GITHUB_KEY, message="there is <i>none")
    text = await page(mac, "/console/project/repository", **asked)
    said = markup.parse(text).text()
    assert GITHUB_KEY in said and "there is <i>none" in said and "<i>none" not in text
    assert f"Il lavoro va in {REPOSITORY}" not in text
    wrong = await mac.get("/console/project/repository", params={**asked, "name": "https://x/y"})
    assert wrong.status_code == 422


@AWAY
async def test_it_is_said_at_the_mac_and_nowhere_else(served: Served, who: str) -> None:
    project = await born(served)
    async with looking(served, who) as (browser, at):
        assert "project/repository" not in await page(browser, f"{at}project", id=project)
        for method, path in (("GET", "repository"), ("POST", "repository"), ("POST", "whole")):
            sent = {"id": project, "repository": REPOSITORY, "commit": commit("a")}
            how = {"params": {"id": project}} if method == "GET" else {"data": sent}
            answer = await browser.request(method, f"{at}project/{path}", **how)  # type: ignore[arg-type]
            assert answer.status_code in (403, 404, 409), answer.text
    assert (await shown(served, project))["github"] is None


# What waits, and what became of it ---------------------------------------------------------------


async def test_the_page_leads_to_what_would_leave(served: Served, mac: AsyncClient) -> None:
    project, asked = await asking(served)
    text = await page(mac, "/console/project", id=project)
    assert f"/console/approval?id={asked['id']}" in text and "di' sì o no" in (
        markup.parse(text).text()
    )
    assert (await answers(served, project, asked, "deny")).status_code == 200
    said = markup.parse(await page(mac, "/console/project", id=project)).text()
    assert "non va niente là" in said and "hai detto di no a mandare il lavoro" in said


async def test_a_question_that_was_over_before_it_was_read_leads_nowhere(
    served: Served, mac: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, asked = await asking(served)

    async def over(*_: Any) -> None:
        return None

    monkeypatch.setattr(console_projects, "approval_there", over)
    text = await page(mac, "/console/project", id=project)
    assert "/console/approval?id=" not in text and str(asked["id"]) not in text


@AWAY
async def test_from_away_too_the_page_leads_to_what_would_leave(served: Served, who: str) -> None:
    """And that page says how much of it the phone may answer (decision 168)."""
    project, asked = await asking(served)
    async with looking(served, who) as (browser, at):
        text = await page(browser, f"{at}project", id=project)
        assert f'href="{at}approval?id={asked["id"]}"' in text
        assert "di' sì o no" in markup.parse(text).text()


async def test_what_was_over_before_it_was_read_leads_nowhere_on_the_phone_either(
    served: Served, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, asked = await asking(served)

    async def over(*_: Any) -> None:
        return None

    monkeypatch.setattr(companion_projects, "approval_there", over)
    async with iphone(served) as phone:
        text = await page(phone, "/companion/project", id=project)
        assert "/companion/approval?id=" not in text and str(asked["id"]) not in text


@pytest.mark.parametrize("who", ["the Mac", "a phone"])
async def test_the_question_of_a_push_says_where_it_goes_itself_and_the_day_it_ends(
    served: Served, mac: AsyncClient, who: str
) -> None:
    """«Un nodo LOCAL_ONLY» beside a push is false: where it goes is the question itself. And one
    may wait a whole day, so the hour alone says too little (decision 177)."""
    _, asked = await asking(served)
    async with iphone(served) as phone:
        browser, at = (mac, "/console/") if who == "the Mac" else (phone, "/companion/")
        said = markup.parse(await page(browser, f"{at}approval", id=asked["id"])).text()
    ends = datetime.fromisoformat(asked["expires_at"]).astimezone()
    assert "Dove può andare" not in said and "LOCAL_ONLY" not in said
    assert f"Scade il {ends:%d/%m} alle {ends:%H:%M}" in " ".join(said.split())


@pytest.mark.parametrize("private", [True, False], ids=["a policy could do", "none is enough"])
@pytest.mark.parametrize("who", ["the Mac", "a phone", "a console that is away"])
async def test_the_question_of_a_push_says_why_it_is_asked_wherever_it_is_read(
    served: Served, mac: AsyncClient, who: str, private: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every reason there is, on every surface (decision 188): M4.3b puts there that a yes had
    expired, which is why a question comes back."""
    back = "you said yes to this step, and that yes has expired"
    lines = executor.why_lines
    monkeypatch.setattr(executor, "why_lines", lambda *a, **how: (back, *lines(*a, **how)))
    served.host.private = private
    _, asked = await asking(served)
    assert asked["why"][0] == back and len(asked["why"]) > 1
    if who == "the Mac":
        text = await page(mac, "/console/approval", id=asked["id"])
    else:
        async with looking(served, who) as (browser, at):
            text = await page(browser, f"{at}approval", id=asked["id"])
    said = " ".join(markup.parse(text).text().split())
    assert f"Perché te lo chiedo {'; '.join(asked['why'])}" in said


async def test_the_question_of_another_step_still_says_where_it_may_go(
    served: Served, mac: AsyncClient
) -> None:
    """The adversary of 2026-12-27: the task a project was born in may have other steps, and only
    the question of what goes to GitHub says by itself where the work goes."""
    asked = {"text": "x", "max_privacy": "TRUSTED"}
    task = (await served.client.post("/tasks", json=asked)).json()["id"]
    (note,), begins = note_plan()["steps"], str(uuid4())
    first = {
        **{"id": begins, "goal": "begin", "required_capabilities": ["project.plan"]},
        **{"arguments": {"phrase": "un sito"}, "risk": "LOW", "expected_result": "x"},
        "success_conditions": list(served.ela.verifiers.get("project.plan").conditions),
    }
    steps = [first, {**note, "dependencies": [begins]}]
    given = await served.client.post(f"/tasks/{task}/plan", json={"goal": "x", "steps": steps})
    assert given.status_code == 200, given.text
    assert (await served.client.post(f"/tasks/{task}/run")).status_code == 200
    (other,) = (await served.client.get("/approvals")).json()
    async with iphone(served) as phone:
        for browser, at in ((mac, "/console/"), (phone, "/companion/")):
            said = markup.parse(await page(browser, f"{at}approval", id=other["id"])).text()
            assert "Dove può andare un nodo TRUSTED" in " ".join(said.split())


async def test_a_whole_question_read_from_away_does_not_say_that_only_its_id_is_seen(
    served: Served,
) -> None:
    _, asked = await asking(served)
    async with console(served, away=True) as away:
        assert "me/page" in (text := await page(away, "/console/approval", id=asked["id"]))
        assert escape(FROM_AWAY) not in text
        assert escape(FROM_AWAY) in await page(away, "/console/task", id=asked["task_id"])


async def test_the_pull_request_and_its_checks_are_on_the_pages(
    served: Served, mac: AsyncClient
) -> None:
    served.sessions.starting = (Workflow(CI.path, Starts.YES, Starts.NO),)
    served.host.running = [(RemoteRun(1, CI.path, "push", "completed", "success"),)]
    project, asked = await asking(served)
    await answers(served, project, asked, "approve")
    await answers(served, project, await question(served), "approve")
    link = f'href="https://github.com/{REPOSITORY}/pull/1"'
    async with iphone(served) as phone:
        for browser, at in ((mac, "/console/project"), (phone, "/companion/project")):
            text = await page(browser, at, id=project)
            said = markup.parse(text).text()
            assert link in text and "n. 1, aperta, con «[in lavoro]» nel titolo" in said
            assert "aperta la pull request n. 1" in said and "passati" in said


async def test_the_yes_to_the_whole_is_under_the_whole_and_to_what_it_shows(
    served: Served, mac: AsyncClient
) -> None:
    project = await finished(served)
    waits = (await shown(served, project))["github"]["approve"]
    text = await page(mac, "/console/project", id=project)
    assert "Ogni tappa è fatta" in text
    path = "/console/project/diff"
    assert "Sì a tutto questo lavoro" not in await page(mac, path, id=project)
    shown_ = await page(mac, path, id=project, whole="true")
    assert "Sì a tutto questo lavoro" in shown_ and f'value="{waits}"' in shown_
    said = markup.parse(shown_).text()
    assert "I controlli di GitHub su questo lavoro: non ci sono" in said
    # And what ELA writes there with that yes, all of it: before the button, and not in its place.
    github = (await shown(served, project))["github"]
    words = [github["approve_title"], *github["approve_text"].split("\n\n")]
    above = said[: said.index("Sì a tutto questo lavoro")]
    assert len(words) == 4 and all(one in above for one in words)
    assert "e ne riscrive il testo" in above
    async with iphone(served) as phone:
        away = await page(phone, "/companion/project/diff", id=project, whole="true")
        assert "Sì a tutto questo lavoro" not in away
    sent = {"id": project, "commit": waits}
    assert (await mac.post("/console/project/whole", data=sent)).status_code == 303
    await served.still(ProjectId(UUID(project)))
    assert any(isinstance(one, WholeApproved) for one in await facts(served, project))
    assert "Sì a tutto questo lavoro" not in await page(mac, path, id=project, whole="true")
    assert (await mac.post("/console/project/whole", data=sent)).status_code == 409


@AWAY
async def test_the_yes_to_the_whole_is_taken_at_the_mac_alone(served: Served, who: str) -> None:
    """From away, with the very commit that waits: the page there does not offer it, and who sends
    it all the same has said nothing."""
    project = await finished(served)
    waits = (await shown(served, project))["github"]["approve"]
    async with looking(served, who) as (browser, at):
        sent = {"id": project, "commit": waits}
        answer = await browser.post(f"{at}project/whole", data=sent)
        assert answer.status_code in (403, 404, 409)
    assert (await shown(served, project))["github"]["approve"] == waits
    assert not any(isinstance(one, WholeApproved) for one in await facts(served, project))


async def test_what_the_checks_said_is_above_the_yes_to_the_whole(
    served: Served, mac: AsyncClient
) -> None:
    """At the end a no of GitHub stops nothing, and rings for nobody: it is read there, or not."""
    project, path = await finished(served), "/console/project/diff"
    waits = (await shown(served, project))["github"]["approve"]
    names = ("build<b>: test",), ("c.yml: no run",)
    checked = RemoteChecked(
        commit=waits, says=RemoteSays.FAILED, why="x", failed=names[0], absent=names[1]
    )
    await served.ela.projects._legs.note(ProjectId(UUID(project)), checked)  # noqa: SLF001
    text = await page(mac, path, id=project, whole="true")
    said = markup.parse(text).text()
    assert "I controlli di GitHub su questo lavoro: non passati" in said
    assert "build<b>: test" in said and "build<b>" not in text and "c.yml: no run" in said
    assert said.index("non passati") < said.index("Sì a tutto questo lavoro")


async def test_words_with_no_session_left_to_read_them_are_refused_and_have_no_place(
    served: Served, mac: AsyncClient
) -> None:
    project = await finished(served)
    at_the_end = StageStopped(
        stage=None,
        cause=QuestionCause.BRANCH_MOVED,
        question_id=QuestionId(uuid4()),
        commit=commit("3"),
    )
    asked = Question(
        id=at_the_end.question_id,
        created_at=served.ela.clock.now(),
        project_id=ProjectId(UUID(project)),
        session_id=ELA_ASKS,
        cause=QuestionCause.BRANCH_MOVED,
        model="opus",
        text="it moved",
        choices=CHOICES[QuestionCause.BRANCH_MOVED],
    )
    await served.ela.questions.add(asked)
    await served.ela.projects._legs.note(asked.project_id, at_the_end)  # noqa: SLF001
    text = await page(mac, "/console/project", id=project)
    said = markup.parse(text).text()
    assert "1. Riprova" in said and "Manda le parole" not in said and WORDS_FOR_NOBODY in said
    for body in ({"answer": "metti il lint"}, {"answer": "metti il lint", "gesture": "words"}):
        refused = await served.client.post(f"/questions/{asked.id}/answer", json=body)
        assert refused.status_code in (409, 422) and "ask for a change" in refused.text
    assert (await served.ela.questions.get(asked.id)).answer is None
    chose = await served.client.post(f"/questions/{asked.id}/answer", json={"answer": "2"})
    assert chose.json()["answer"] == WITHOUT_GITHUB


# The two questions where neither is a yes ---------------------------------------------------------


async def test_a_branch_that_moved_has_two_ways_on_and_neither_is_a_yes(
    served: Served, mac: AsyncClient
) -> None:
    ends = (done(), judged(), done("second"), judged())
    project, asked = await asking(served, *ends)
    served.host.names[f"refs/heads/ela/{project}"] = commit("f")
    await answers(served, project, asked, "approve")
    whole = await shown(served, project)
    (one,) = whole["questions"]
    assert (one["cause"], one["by_ela"], one["has_a_yes"]) == ("BRANCH_MOVED", True, False)
    text = await page(mac, "/console/project", id=project)
    said = markup.parse(text).text()
    assert "ci ha scritto qualcun altro" in said and 'name="gesture" value="yes"' not in text
    assert "1. Riprova" in said and "2. Vai avanti senza GitHub" in said
    # In the place for words it is not taken for a choice, and nothing is answered.
    words = {"id": one["id"], "gesture": "words", "answer": "2"}
    assert (await mac.post("/console/project/answer", data=words)).status_code in (409, 422)
    chose = await mac.post("/console/project/answer", data={"id": one["id"], "answer": "2"})
    assert "su GitHub non va più niente" in markup.parse(chose.text).text()
    await served.still(ProjectId(UUID(project)))
    after = await shown(served, project)
    assert after["github"]["off"] and served.host.did == []


async def test_what_each_way_was_taken_for_is_said(served: Served) -> None:
    project, asked = await asking(served)
    served.host.names[f"refs/heads/ela/{project}"] = commit("f")
    await answers(served, project, asked, "approve")
    (one,) = (await shown(served, project))["questions"]
    said = await served.client.post(f"/questions/{one['id']}/answer", json={"answer": "2"})
    assert (said.json()["taken"], said.json()["answer"]) == (As.CHOICE, WITHOUT_GITHUB)
    assert "until you name the repository again" in said.json()["what"]
    asks = [one for one in await facts(served, project) if isinstance(one, StageStopped)]
    assert asks[-1].cause is QuestionCause.BRANCH_MOVED


# The words, one by one ---------------------------------------------------------------------------


def github(**what: Any) -> GitHubOut:
    bare: dict[str, Any] = {
        "repository": REPOSITORY,
        "branch": "ela/x",
        "off": False,
        "private": None,
        "pushed": None,
        "pull_request": None,
        "pull_address": None,
        "pull_open": False,
        "ready": False,
        "approved": False,
        "theirs": False,
        "says": None,
        "why": "",
        "failed": (),
        "absent": (),
        "key_until": None,
        "asks": None,
        "approve": None,
        "approve_title": None,
        "approve_text": None,
    }
    return GitHubOut(**{**bare, **what})


@pytest.mark.parametrize(
    ("what", "name", "said"),
    [
        ({}, "Mandato", "ancora niente"),
        ({"off": True}, "Adesso", "non va niente là, finché non nomini di nuovo il repository"),
        ({"pushed": "a" * 40, "private": True}, "Mandato", "aaaaaaaaaaaa; il repository era priv"),
        ({"pushed": "a" * 40, "private": False}, "Mandato", "era PUBBLICO"),
        ({"pushed": "a" * 40}, "Mandato", "fino al commit aaaaaaaaaaaa"),
        ({"pull_request": 3}, "Pull request", "n. 3, non è più aperta"),
        ({"pull_request": 3, "pull_open": True}, "Pull request", "con «[in lavoro]» nel titolo"),
        (
            {"pull_request": 3, "pull_open": True, "ready": True, "approved": True},
            "Pull request",
            "hai detto di sì, e il merge lo fai tu",
        ),
        (
            {"pull_request": 3, "pull_open": True, "ready": True},
            "Pull request",
            "e a questo lavoro il tuo sì non c'è",
        ),
        (
            {"pull_request": 3, "pull_open": True, "theirs": True, "ready": True},
            "Pull request",
            "l'ha aperta qualcun altro, e ELA non ci scrive niente",
        ),
        ({"says": RemoteSays.ABSENT}, "Controlli su GitHub", "non ci sono"),
        ({"key_until": "2027-01-02T10:00:00Z"}, "La tua chiave", "vale fino al 02/01/2027 alle "),
    ],
)
def test_where_it_stands_is_said_fact_by_fact(what: dict[str, Any], name: str, said: str) -> None:
    assert said in dict(project_words.github_said(github(**what)))[name]


def test_a_yes_to_other_work_is_never_said_to_be_of_this_one() -> None:
    for what in ({"ready": True}, {"theirs": True, "ready": True, "approved": True}, {}):
        said = dict(project_words.github_said(github(pull_request=3, pull_open=True, **what)))
        assert "hai detto di sì" not in said["Pull request"], what


def sent(**what: Any) -> SentOut:
    bare: dict[str, Any] = {
        "repository": REPOSITORY,
        "commit": None,
        "private": None,
        "yours": 0,
        "pull_request": None,
        "opened": False,
        "before": None,
        "pull_open": True,
        "ready": False,
        "theirs": False,
        "says": None,
        "why": "",
        "absent": (),
        "refused": None,
    }
    return SentOut(**{**bare, **what})


@pytest.mark.parametrize(
    ("what", "said"),
    [
        ({"commit": "a" * 40}, "mandato il lavoro fino al commit aaaaaaaaaaaa"),
        (
            {"commit": "a" * 40, "yours": 1},
            "mandato il lavoro fino al commit aaaaaaaaaaaa, con un commit tuo",
        ),
        (
            {"commit": "a" * 40, "yours": 4},
            "mandato il lavoro fino al commit aaaaaaaaaaaa, con 4 commit tuoi",
        ),
        ({"pull_request": 2, "opened": True}, "aperta la pull request n. 2"),
        (
            {"pull_request": 2, "opened": True, "before": 1},
            "aperta la pull request n. 2, al posto della n. 1, che non era più aperta",
        ),
        ({"pull_request": 2, "pull_open": False}, "la pull request n. 2 non è più aperta"),
        ({"pull_request": 2, "ready": True}, "tolto «[in lavoro]» dal titolo della pull request"),
        (
            {"pull_request": 2, "theirs": True},
            "la pull request n. 2 l'ha aperta qualcun altro, e ELA non ci scrive niente",
        ),
        ({"refused": LegTrade.PUSH}, "hai detto di no a mandare il lavoro"),
        ({"refused": LegTrade.PULL_REQUEST}, "hai detto di no alla pull request"),
    ],
)
def test_what_a_session_s_work_did_there_is_in_its_report(what: dict[str, Any], said: str) -> None:
    assert dict(project_words.sent_said(sent(**what))) == {"Su GitHub": said}


def test_the_checks_there_are_a_line_of_their_own_and_only_one_word_is_a_yes() -> None:
    for says in RemoteSays:
        said = dict(project_words.sent_said(sent(says=says)))
        assert (said["Controlli su GitHub"] == "passati") is (says is RemoteSays.PASSED)
        assert "Su GitHub" not in said


def test_what_said_nothing_there_stays_beside_a_yes() -> None:
    absent = ("b\u202e.yml: it ran, and checked nothing", "c.yml: no run")
    said = dict(project_words.sent_said(sent(says=RemoteSays.PASSED, absent=absent)))
    assert said["Controlli su GitHub"] == "passati"
    beside = said["Là non hanno detto niente"]
    assert "c.yml: no run" in beside and "\u202e" not in beside and "b\\u202e.yml" in beside
    assert "Là non hanno detto niente" not in dict(project_words.sent_said(sent()))


def test_every_way_on_has_its_button_in_italian() -> None:
    assert WAYS[GO_ON_WITHOUT] == "Vai avanti senza"
