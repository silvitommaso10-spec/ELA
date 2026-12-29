"""A project on GitHub over the API (M14.7, ADR 0085): the repository is a gesture of the user's,
the yes to a push is given where every yes is, and one of a project that is closed to the phone is
not there and rings nobody (decisions 153, 157, 158, 163)."""

from __future__ import annotations

import re
import shlex
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response

from ela.api import approvals, project_reach
from ela.api.companion import ONLY_AT_THE_MAC
from ela.devices import LOCAL_USER
from ela.domain import (
    ELA_FIRST_COMMIT,
    Approval,
    ApprovalId,
    ErrorMetadata,
    ProjectHalted,
    ProjectId,
    PullRequestSet,
    RepositoryNamed,
    SendingRefused,
    WholeApproved,
    WorkPushed,
)
from ela.executive.executor import ASKED
from ela.executive.remote import IN_PROGRESS
from ela.ports import (
    ELA_ITSELF,
    GITHUB_KEY,
    GITHUB_REFUSED,
    PROJECT_NOT_NOW,
    ShortAnswer,
    Starts,
    TakenWork,
    ToSend,
    Workflow,
)
from ela.testing.fakes import FakeClock
from tests.api.projects import Served, serving
from tests.api.test_companion_projects import AWAY, iphone, looking
from tests.api.test_console_projects import console
from tests.api.test_projects import agreed, born, facts, proposed, refused, says, shown
from tests.composition.support import create_schema, database_url, declare
from tests.design import markup
from tests.executive.rig import done, judged
from tests.executive.told import commit

REPOSITORY = "me/page"
EXPIRED = (
    "you said yes to this step, and that yes has expired: it lasted 60 minutes from your answer"
)
CI = Workflow(".github/workflows/ci.yml", Starts.YES, Starts.PERHAPS, ("DEPLOY",))


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(datetime.now(UTC))


@pytest.fixture
async def served(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, clock: FakeClock
) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch, clock=clock) as one:
        one.host.names = {"refs/heads/main": commit("a")}
        one.host.known, one.host.under = {commit("a")}, {commit("a")}
        one.sessions.commits = [TakenWork(at * 40) for at in "123456789"]
        yield one


async def names(served: Served, project: str, repository: str | None = REPOSITORY) -> Response:
    answer = await served.client.post(
        f"/projects/{project}/repository", json={"repository": repository}
    )
    await served.still(ProjectId(UUID(project)))
    return answer


async def asking(served: Served, *then: Any) -> tuple[str, dict[str, Any]]:
    """A project whose first stage passed its check, and the question of its push."""
    project = await proposed(served, *(then or (done(), judged(), done("second"), judged())))
    assert (await names(served, project)).status_code == 200
    page = await shown(served, project, "/plan")
    assert (await says(served, project, "yes", fingerprint=page["fingerprint"])).status_code == 200
    return project, await question(served)


async def question(served: Served) -> dict[str, Any]:
    (one,) = (await served.client.get("/approvals")).json()
    return dict(one)


async def answers(served: Served, project: str, asked: dict[str, Any], how: str) -> Response:
    answer = await served.client.post(
        f"/tasks/{asked['task_id']}/{how}", json={"approval_id": asked["id"]}
    )
    await served.still(ProjectId(UUID(project)))
    return answer


async def comes_back(
    served: Served, clock: FakeClock, project: str, asked: dict[str, Any]
) -> dict[str, Any]:
    """The question that is there again, because the hour of the yes to ``asked`` went by while the
    Mac wanted for its charge (M4.3b, ADR 0090 §1)."""
    served.battery.left = 9
    assert (await answers(served, project, asked, "approve")).status_code == 200
    clock.advance(timedelta(hours=1))
    served.battery.left = None
    served.ela.projects.wake(ProjectId(UUID(project)))
    await served.still(ProjectId(UUID(project)))
    again = await question(served)
    assert again["id"] != asked["id"] and again["task_id"] == asked["task_id"]
    assert again["why"] == [EXPIRED, *asked["why"]] and served.host.did == []
    return again


async def finished(served: Served) -> str:
    """A project that is done, with its work and its pull request on GitHub."""
    project, asked = await asking(served)
    for _ in range(3):  # the push, the pull request, and the push of the second stage
        assert (await answers(served, project, asked, "approve")).status_code == 200
        waiting = (await served.client.get("/approvals")).json()
        asked = waiting[0] if waiting else asked
    whole = await shown(served, project)
    for one in whole["questions"]:
        await served.client.post(f"/questions/{one['id']}/answer", json={"answer": "it is fine"})
    await served.still(ProjectId(UUID(project)))
    return project


# The gesture ------------------------------------------------------------------------------------


async def test_the_page_proposes_what_the_folder_says_and_writes_nothing(served: Served) -> None:
    served.sessions.comes_from = REPOSITORY
    project = await born(served, "/a/folder")
    page = await shown(served, project, "/repository")
    assert (page["proposed"], page["named"], page["repository"]) == (REPOSITORY, None, REPOSITORY)
    assert (page["private"], page["into"]) == (True, "main")
    assert page["branch"] == f"ela/{project}"
    assert (page["workflows"], page["begin"]) == (None, None), "there is no work to read yet"
    assert (await shown(served, project))["github"] is None
    assert not [one for one in await facts(served, project) if isinstance(one, RepositoryNamed)]


async def test_with_no_folder_and_no_name_there_is_only_the_place_to_say_one(
    served: Served,
) -> None:
    page = await shown(served, await born(served), "/repository")
    assert (page["proposed"], page["repository"], page["reason"]) == (None, None, None)
    assert served.host.asked == []


async def test_the_page_names_the_workflows_that_would_start_and_their_secrets(
    served: Served,
) -> None:
    served.sessions.starting = (CI,)
    project = await proposed(served)
    page = await shown(served, project, f"/repository?name={REPOSITORY}")
    assert page["workflows"] == [
        {
            "path": CI.path,
            "push": "yes",
            "pull_request": "perhaps",
            "secrets": ["DEPLOY"],
        }
    ]
    assert served.sessions.read_for[-1] == (None, f"ela/{project}", "main")


async def test_where_nothing_of_the_project_is_the_page_has_the_command_that_puts_it(
    served: Served,
) -> None:
    project = await proposed(served)
    served.sessions.sends = ToSend(1, common=False, roots=(commit("a"),))
    served.host.names.clear()
    served.host.under.clear()
    began = (await shown(served, project, f"/repository?name={REPOSITORY}"))["begin"]
    words = shlex.split(began)
    assert words[0] == "git" and UUID(project).hex in words[1]
    assert words[-3:-1] == ["push", f"https://github.com/{REPOSITORY}.git"]
    assert words[-1] == f"{commit('a')}:refs/heads/main"
    served.host.under.add(commit("a"))
    assert (await shown(served, project, f"/repository?name={REPOSITORY}"))["begin"] is None


@pytest.mark.parametrize("call", ["repository", "has", "heads"])
async def test_why_it_cannot_go_there_is_on_the_page_and_refuses_the_gesture(
    served: Served, call: str
) -> None:
    served.host.wrong[call] = ErrorMetadata(code=GITHUB_KEY, message="there is no key")
    project = await proposed(served)
    page = await shown(served, project, f"/repository?name={REPOSITORY}")
    assert (page["reason"], page["why"]) == (GITHUB_KEY, "there is no key")
    assert refused(await names(served, project), GITHUB_KEY) == "there is no key"
    assert (await shown(served, project))["github"] is None


async def test_ela_s_own_repository_is_refused(served: Served) -> None:
    served.host.known.add(ELA_FIRST_COMMIT)
    project = await born(served)
    assert "ELA's own" in refused(await names(served, project), ELA_ITSELF)


async def test_one_that_is_not_there_is_refused_and_an_address_is_no_name(served: Served) -> None:
    project = await born(served)
    refused(await names(served, project, "me/other"), GITHUB_REFUSED)
    for wrong in ("https://github.com/me/page", "me", "me/page/x", "../x", "me/page\n", ""):
        answer = await names(served, project, f" {wrong}" if wrong == "me" else wrong)
        expected = 200 if wrong == "me/page\n" else 422  # what is around a name is not of it
        assert answer.status_code == expected, wrong


async def test_who_named_it_is_the_user_and_its_name_is_as_github_writes_it(served: Served) -> None:
    project = await born(served)
    assert (await names(served, project, "ME/Page")).status_code == 200
    (named,) = [one for one in await facts(served, project) if isinstance(one, RepositoryNamed)]
    assert (named.repository, named.by) == (REPOSITORY, LOCAL_USER.id)
    github = (await shown(served, project))["github"]
    assert (github["repository"], github["pushed"], github["off"]) == (REPOSITORY, None, False)
    assert (await names(served, project, None)).status_code == 200
    assert (await shown(served, project))["github"] is None


# The yes and the no -----------------------------------------------------------------------------


async def test_the_yes_is_given_where_every_yes_is_and_the_work_goes_on_by_itself(
    served: Served,
) -> None:
    project, asked = await asking(served)
    whole = await shown(served, project)
    assert (whole["state"], whole["needs"]) == ("waits for you", "sending")
    assert whole["github"]["asks"] == asked["task_id"]
    assert served.host.did == []
    assert (await answers(served, project, asked, "approve")).json()["state"] == "QUEUED"
    assert [one[0] for one in served.host.did] == ["push"]
    (pushed,) = [one for one in await facts(served, project) if isinstance(one, WorkPushed)]
    github = (await shown(served, project))["github"]
    assert (github["pushed"], github["private"]) == (pushed.commit, True)
    assert github["asks"] == (await question(served))["task_id"] != asked["task_id"]


async def test_a_no_is_the_user_s_and_nothing_goes_there(served: Served) -> None:
    project, asked = await asking(served)
    assert (await answers(served, project, asked, "deny")).json()["state"] == "DENIED"
    (no,) = [one for one in await facts(served, project) if isinstance(one, SendingRefused)]
    assert no.by == LOCAL_USER.id
    whole = await shown(served, project)
    assert whole["github"]["off"] and whole["done"] == 1 and served.host.did == []
    assert (await served.client.get("/approvals")).json() == []


async def test_the_stop_of_the_task_that_asks_is_a_stop_of_the_project(served: Served) -> None:
    project, asked = await asking(served)
    answer = await served.client.post(f"/tasks/{asked['task_id']}/cancel", json={"reason": "no"})
    assert answer.status_code == 200, answer.text
    await served.still(ProjectId(UUID(project)))
    assert any(isinstance(one, ProjectHalted) for one in await facts(served, project))
    assert (await shown(served, project))["state"] == "stopped" and served.host.did == []


async def test_the_yes_of_a_page_is_walked_once(
    served: Served, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The page says yes and goes on with the task, as it does for every other; this one is the
    room's to walk."""
    project, asked = await asking(served)

    async def twice(*asked: Any) -> None:
        raise AssertionError("the page walked it too")

    monkeypatch.setattr(approvals, "run_task", twice)
    async with console(served) as browser:
        page = await browser.get("/console/approval", params={"id": asked["id"]})
        assert page.status_code == 200 and "me/page" in page.text
        yes = {"id": asked["id"], "answer": "yes"}
        assert (await browser.post("/console/answer", data=yes)).status_code == 303
    await served.still(ProjectId(UUID(project)))
    assert [one[0] for one in served.host.did] == ["push"]


@AWAY
async def test_from_away_the_whole_question_is_read_and_the_yes_is_given(
    served: Served, who: str
) -> None:
    """What a policy of the user's could cover is said from the phone too (decision 168), with the
    question as it is at the Mac above the two buttons."""
    project, asked = await asking(served)
    async with looking(served, who) as (browser, at):
        page = await browser.get(f"{at}approval", params={"id": asked["id"]})
        said = markup.parse(page.text).text()
        for part in (asked["target"], asked["does"], asked["goal"], *asked["stated"]):
            assert part in said
        assert f'action="{at}answer"' in page.text and ONLY_AT_THE_MAC not in said
        yes = await browser.post(f"{at}answer", data={"id": asked["id"], "answer": "yes"})
        assert yes.status_code == 303, yes.text
    await served.still(ProjectId(UUID(project)))
    assert [one[0] for one in served.host.did] == ["push"]
    answered = await served.ela.approvals.get(ApprovalId(UUID(asked["id"])))
    assert answered.responded_by not in (None, LOCAL_USER.id), "the yes is of who gave it"


@AWAY
async def test_from_away_the_no_is_the_user_s_too(served: Served, who: str) -> None:
    project, asked = await asking(served)
    async with looking(served, who) as (browser, at):
        said = await browser.post(f"{at}answer", data={"id": asked["id"], "answer": "no"})
        assert said.status_code == 303
    await served.still(ProjectId(UUID(project)))
    (no,) = [one for one in await facts(served, project) if isinstance(one, SendingRefused)]
    assert no.by != LOCAL_USER.id and served.host.did == []


NOT_ENOUGH = pytest.mark.parametrize(
    ("private", "sends", "why"),
    [
        (False, None, "the repository is public"),
        (True, {"yours": 1, "first": commit("a"), "last": commit("a")}, "1 commit of yours"),
        (True, {"with_keys": (commit("2"),)}, "the shape of a key"),
    ],
    ids=["public", "a commit of the user's", "the shape of a key"],
)


@AWAY
@NOT_ENOUGH
async def test_what_no_policy_is_enough_for_is_read_from_away_and_answered_at_the_mac(
    served: Served, who: str, private: bool, sends: dict[str, Any] | None, why: str
) -> None:
    """The page has the whole question, no button, and the reason; and who calls the route by hand
    has answered nothing, neither with a yes nor with a no."""
    served.host.private = private
    if sends is not None:
        served.sessions.sends = ToSend(2, **sends)
    project, asked = await asking(served)
    async with looking(served, who) as (browser, at):
        page = await browser.get(f"{at}approval", params={"id": asked["id"]})
        said = markup.parse(page.text).text()
        assert asked["does"] in said and why in said and ONLY_AT_THE_MAC in said
        assert f'action="{at}answer"' not in page.text
        for word in ("yes", "no"):
            by_hand = await browser.post(f"{at}answer", data={"id": asked["id"], "answer": word})
            assert by_hand.status_code == 409, by_hand.text
            assert "no policy is enough" in markup.parse(by_hand.text).text()
    assert served.host.did == [] and await question(served) == asked
    assert (await answers(served, project, asked, "approve")).status_code == 200
    assert [one[0] for one in served.host.did] == ["push"]


@AWAY
@NOT_ENOUGH
async def test_a_question_that_comes_back_is_answered_where_the_first_one_was(
    served: Served,
    clock: FakeClock,
    who: str,
    private: bool,
    sends: dict[str, Any] | None,
    why: str,
) -> None:
    """The yes of the Mac expired, and the question is there again: what no policy is enough for is
    still for the Mac alone, on the page and on the route (decision 203)."""
    served.host.private = private
    if sends is not None:
        served.sessions.sends = ToSend(2, **sends)
    project, asked = await asking(served)
    again = await comes_back(served, clock, project, asked)
    assert again["beyond"] == asked["beyond"] and why in again["beyond"]
    async with looking(served, who) as (browser, at):
        page = await browser.get(f"{at}approval", params={"id": again["id"]})
        said = markup.parse(page.text).text()
        assert EXPIRED in said and why in said and ONLY_AT_THE_MAC in said
        assert f'action="{at}answer"' not in page.text
        yes = {"id": again["id"], "answer": "yes"}
        assert (await browser.post(f"{at}answer", data=yes)).status_code == 409
    assert served.host.did == [] and await question(served) == again


@AWAY
async def test_a_question_that_comes_back_is_answered_from_away_when_a_policy_could_do(
    served: Served, clock: FakeClock, who: str
) -> None:
    project, asked = await asking(served)
    again = await comes_back(served, clock, project, asked)
    assert again["beyond"] == asked["beyond"] == ""
    async with looking(served, who) as (browser, at):
        page = await browser.get(f"{at}approval", params={"id": again["id"]})
        assert EXPIRED in markup.parse(page.text).text() and ONLY_AT_THE_MAC not in page.text
        yes = await browser.post(f"{at}answer", data={"id": again["id"], "answer": "yes"})
        assert yes.status_code == 303, yes.text
    await served.still(ProjectId(UUID(project)))
    assert [one[0] for one in served.host.did] == ["push"]


@NOT_ENOUGH
async def test_what_no_policy_is_enough_for_has_its_two_buttons_in_the_browser_of_the_mac(
    served: Served, private: bool, sends: dict[str, Any] | None, why: str
) -> None:
    served.host.private = private
    if sends is not None:
        served.sessions.sends = ToSend(2, **sends)
    project, asked = await asking(served)
    async with console(served) as browser:
        page = await browser.get("/console/approval", params={"id": asked["id"]})
        said = markup.parse(page.text).text()
        assert why in said and ONLY_AT_THE_MAC not in said
        assert 'action="/console/answer"' in page.text
        yes = await browser.post("/console/answer", data={"id": asked["id"], "answer": "yes"})
        assert yes.status_code == 303, yes.text
    await served.still(ProjectId(UUID(project)))
    assert [one[0] for one in served.host.did] == ["push"]


@AWAY
@NOT_ENOUGH
async def test_what_became_too_much_between_the_page_and_the_yes_does_not_leave(
    served: Served, who: str, private: bool, sends: dict[str, Any] | None, why: str
) -> None:
    """The question said that a policy was enough, and the user said yes to it from their phone: if
    meanwhile it is not any more nothing leaves, and the question that comes is for the Mac."""
    project, asked = await asking(served)
    async with looking(served, who) as (browser, at):
        page = await browser.get(f"{at}approval", params={"id": asked["id"]})
        assert f'action="{at}answer"' in page.text
        served.host.private = private
        if sends is not None:
            served.sessions.sends = ToSend(2, **sends)
        yes = {"id": asked["id"], "answer": "yes"}
        assert (await browser.post(f"{at}answer", data=yes)).status_code == 303
        await served.still(ProjectId(UUID(project)))
        again = await question(served)
        assert served.host.did == [] and again["id"] != asked["id"] and why in again["beyond"]
        assert (await browser.post(f"{at}answer", data=yes)).status_code == 404
        yes = {"id": again["id"], "answer": "yes"}
        assert (await browser.post(f"{at}answer", data=yes)).status_code == 409
    assert served.host.did == [] and await question(served) == again


@AWAY
async def test_a_question_that_does_not_say_whether_a_policy_is_enough_is_for_the_mac(
    served: Served, who: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One that was asked before ELA wrote it: what is not known is a no."""
    _, asked = await asking(served)
    waiting = served.ela.approvals.pending

    async def before(*args: Any, **named: Any) -> tuple[Approval, ...]:
        return tuple(
            one.model_copy(
                update={
                    "metadata": {
                        **one.metadata,
                        ASKED: {k: v for k, v in one.metadata[ASKED].items() if k != "beyond"},
                    }
                }
            )
            for one in await waiting(*args, **named)
        )

    monkeypatch.setattr(served.ela.approvals, "pending", before)
    async with looking(served, who) as (browser, at):
        page = await browser.get(f"{at}approval", params={"id": asked["id"]})
        assert page.status_code == 200 and "me/page" not in page.text
        said = await browser.post(f"{at}answer", data={"id": asked["id"], "answer": "yes"})
        assert said.status_code == 409
    assert served.host.did == []


@AWAY
async def test_a_task_of_the_user_s_under_a_project_is_no_push_and_stays_on_the_mac(
    served: Served, who: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What is said from away is a push of ELA's for a project that is there: the same question of
    a task that is no project's says its id alone, as it always did."""
    _, asked = await asking(served)

    async def nobody_s(*_: Any) -> tuple[Any, ...]:
        return ()

    monkeypatch.setattr(project_reach, "every_project", nobody_s)
    async with looking(served, who) as (browser, at):
        page = await browser.get(f"{at}approval", params={"id": asked["id"]})
        assert page.status_code == 200 and "me/page" not in page.text
        said = await browser.post(f"{at}answer", data={"id": asked["id"], "answer": "yes"})
        assert said.status_code == 409
        assert "stays on the Mac" in markup.parse(said.text).text()
    assert served.host.did == []


# Closed to the phone ----------------------------------------------------------------------------


async def test_the_question_of_a_closed_project_is_not_there_on_the_phone_and_rings_nobody(
    served: Served,
) -> None:
    project = await proposed(served, done(), judged(), done("second"), judged())
    assert (await names(served, project)).status_code == 200
    assert (await says(served, project, "phone", open=False)).status_code == 200
    async with iphone(served) as phone:
        rang = len(served.bell.said)  # for the roadmap, before the user closed it
        page = await shown(served, project, "/plan")
        await says(served, project, "yes", fingerprint=page["fingerprint"])
        asked = await question(served)
        assert (served.bell.rung, len(served.bell.said)) == ([], rang)
        home = (await phone.get("/companion/")).text
        assert asked["id"] not in home and "me/page" not in home
        there = {"id": asked["id"]}
        nothing = await phone.get("/companion/approval", params={"id": str(uuid4())})
        found = await phone.get("/companion/approval", params=there)
        assert (found.status_code, nothing.status_code) == (404, 404)
        said = await phone.post("/companion/answer", data={**there, "answer": "yes"})
        assert said.status_code == 404 and served.host.did == []
    async with console(served) as mac:
        assert "me/page" in (await mac.get("/console/approval", params=there)).text
    assert (await answers(served, project, asked, "approve")).status_code == 200
    assert [one[0] for one in served.host.did] == ["push"]


@AWAY
async def test_one_closed_while_the_yes_arrives_is_one_that_never_was(
    served: Served, who: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary of 2026-12-27: whether the question is there and whose it is were two readings
    of the projects, and one closed between them was answered as one that is there."""
    project, asked = await asking(served)
    every, readings = project_reach.every_project, 0

    async def closed_after_one(*of: Any) -> Any:
        nonlocal readings
        readings += 1
        if readings == 2:
            await says(served, project, "phone", open=False)
        return await every(*of)

    async with looking(served, who) as (browser, at):
        monkeypatch.setattr(project_reach, "every_project", closed_after_one)
        said = await browser.post(f"{at}answer", data={"id": asked["id"], "answer": "yes"})
    assert said.status_code in (303, 404)


async def test_a_console_that_is_away_sees_no_policy_of_a_project_closed_to_the_phone(
    served: Served,
) -> None:
    """What a policy of it did, and when, says that the project is there and when it works
    (the adversary of 2026-12-27; ADR 0084 §9)."""
    project, _ = await asking(served)
    place = [f"projects/{project}", f"github.com/{REPOSITORY}", f"ela/{project}"]
    body = {"capability": "github.push", "scope": place, "limits": {}, "days": 30, "model": None}
    made = await served.client.post("/policies", json=body)
    assert made.status_code == 201, made.text
    short = made.json()["short"]
    async with console(served, away=True) as away, console(served) as mac:
        assert short in (await away.get("/console/policies")).text
        await says(served, project, "phone", open=False)
        assert short not in (await away.get("/console/policies")).text
        assert short in (await mac.get("/console/policies")).text
        revoked = await served.client.post(f"/policies/{made.json()['id']}/revoke")
        assert revoked.status_code == 200, revoked.text
        assert short not in (await away.get("/console/policies")).text
        assert short in (await mac.get("/console/policies")).text


async def test_the_question_of_a_project_the_phone_sees_rings(served: Served) -> None:
    served.sessions.answers = [ShortAnswer("NOW - aspetta il suo sì")]
    await asking(served)
    # Of the projects' own bell, which hears what the user wants of it, and of no other.
    assert (served.bell.rung, served.bell.said[-1:]) == ([], ["project_waits_for_you"])


# The yes to the whole diff ----------------------------------------------------------------------


async def test_the_yes_to_the_whole_is_to_one_commit_and_takes_the_word_away(
    served: Served,
) -> None:
    project = await finished(served)
    whole = await shown(served, project)
    assert whole["state"] == "done", whole
    waits = whole["github"]["approve"]
    assert waits == whole["github"]["pushed"]
    says = whole["github"]["approve_title"], whole["github"]["approve_text"]
    assert f"ha detto di sì a tutto il lavoro, fino al commit {waits[:12]}." in says[1]
    path = f"/projects/{project}/whole"
    wrong = await served.client.post(path, json={"commit": commit("a")})
    assert "read it again" in refused(wrong, PROJECT_NOT_NOW)
    assert (await served.client.post(path, json={"commit": waits})).status_code == 200
    await served.still(ProjectId(UUID(project)))
    (yes,) = [one for one in await facts(served, project) if isinstance(one, WholeApproved)]
    assert (yes.commit, yes.by) == (waits, LOCAL_USER.id)
    # To change the title is a gesture of ELA's there, and it asks as the others do.
    asked = await question(served)
    flat = " ".join(says[1].split())
    assert f"The title will be «{says[0]}», and the text: {flat}" in asked["does"]
    assert (await answers(served, project, asked, "approve")).status_code == 200
    title, body = served.host.words[1]
    assert not title.startswith(IN_PROGRESS)
    hour = r"\d\d:\d\d UTC del \d\d/\d\d/\d{4}"  # the one thing the two pages could not say
    assert (title, re.sub(hour, "[ora e giorno in cui ELA lo scrive]", body)) == says
    github = (await shown(served, project))["github"]
    assert (github["approve_title"], github["approve_text"]) == (None, None)
    assert (github["ready"], github["approve"], github["pull_open"]) == (True, None, True)
    assert github["pull_address"] == f"https://github.com/{REPOSITORY}/pull/1"
    last = [one for one in await facts(served, project) if isinstance(one, PullRequestSet)][-1]
    assert last.ready


async def test_there_is_no_whole_diff_to_say_yes_to_before_the_end(served: Served) -> None:
    project, asked = await asking(served)
    answer = await served.client.post(f"/projects/{project}/whole", json={"commit": commit("2")})
    assert "no whole diff waits" in refused(answer, PROJECT_NOT_NOW)
    alone = await agreed(served, done(), judged(), done("second"), judged())
    answer = await served.client.post(f"/projects/{alone}/whole", json={"commit": commit("2")})
    assert "no whole diff waits" in refused(answer, PROJECT_NOT_NOW)
    assert asked["task_id"]


async def test_a_policy_is_born_for_a_private_repository_and_for_the_one_that_was_named(
    served: Served,
) -> None:
    """Decision 156: it would cover nothing. The tool is asked before it is written, at the preview
    and again at the birth."""
    project = await born(served)
    place = [f"projects/{project}", f"github.com/{REPOSITORY}", f"ela/{project}"]
    body = {"capability": "github.push", "scope": place, "limits": {}, "days": 30}

    async def both() -> list[tuple[int, Any]]:
        shown_ = await served.client.post("/policies/preview", json=body)
        made = await served.client.post("/policies", json={**body, "model": None})
        return [(one.status_code, one.json()) for one in (shown_, made)]

    for code, said in await both():
        assert code == 422 and PROJECT_NOT_NOW in str(said), said
    assert (await names(served, project)).status_code == 200
    served.host.private = False
    for code, said in await both():
        assert code == 422 and "public" in str(said), said
    assert (await served.client.get("/policies")).json()["policies"] == []
    served.host.private = True
    assert [code for code, _ in await both()] == [200, 201]


async def test_none_of_the_three_is_there_away_from_the_mac(
    served: Served,
) -> None:
    project = await born(served)

    async def refused_to(browser: AsyncClient) -> None:
        for method, path, body in (
            ("GET", "repository", None),
            ("POST", "repository", {"repository": REPOSITORY}),
            ("POST", "whole", {"commit": commit("a")}),
        ):
            answer = await browser.request(method, f"/projects/{project}/{path}", json=body)
            assert answer.status_code in (401, 403, 404), answer.text

    async with iphone(served) as phone:
        await refused_to(phone)
    assert (await shown(served, project))["github"] is None
