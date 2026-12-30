"""``ela project repository`` and ``ela project whole`` (M14.7, ADR 0085), and what a terminal says
of a project that goes to GitHub: against the real API of an ELA whose GitHub is the fake's."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import pytest

from ela.cli import projects
from ela.cli.errors import REFUSED
from ela.cli.projects import NOT_SENT, PUT_IT_THERE, WHAT_GOES_THERE
from ela.cli.questions import TWO_WAYS
from ela.domain import ErrorMetadata, LegTrade, RemoteSays, RepositoryNamed, WholeApproved
from ela.executive.moves import Needed
from ela.ports import GITHUB_KEY, RemoteRun, Starts, TakenWork, ToSend, Workflow
from tests.cli.support import plain
from tests.cli.test_project_commands import Terminal, ela
from tests.executive.rig import done, judged
from tests.executive.told import commit
from tests.infrastructure.github.false_github import a_key

__all__ = ["ela"]

REPOSITORY = "me/page"
CI = Workflow(".github/workflows/ci.yml", Starts.YES, Starts.NO, ("DEPLOY",))


def ready(ela: Terminal) -> None:
    host = ela.served.host
    host.names, host.known = {"refs/heads/main": commit("a")}, {commit("a")}
    host.under = {commit("a")}
    ela.served.sessions.commits = [TakenWork(at * 40) for at in "123456789"]


async def asking(ela: Terminal) -> str:
    """A project whose first stage passed its check, and which asks to send it."""
    ready(ela)
    project = await ela.proposed(done(), judged(), done("second"), judged())
    assert (await ela("repository", project, REPOSITORY, "--confirm")).exit_code == 0
    assert (await ela("yes", project, "--confirm")).exit_code == 0
    return project


async def says(ela: Terminal, how: str) -> None:
    """The answer, by the route `ela task approve` calls."""
    client = ela.served.client
    (one,) = (await client.get("/approvals")).json()
    said = await client.post(f"/tasks/{one['task_id']}/{how}", json={"approval_id": one["id"]})
    assert said.status_code == 200, said.text
    for each in await ela.served.ela.projects.all():
        await ela.served.still(each.project.id)


@pytest.mark.parametrize("how", ["https://{key}@github.com/me/page", "{key}", "me", "me/page/x"])
async def test_what_is_not_a_name_is_told_here_and_asked_to_nobody(
    ela: Terminal, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """An address may have a key in it, and what is asked is written in more than one place."""
    ready(ela)
    project = await ela.proposed()
    monkeypatch.setattr(projects.client, "connect", lambda: pytest.fail("it was asked"))

    said = await ela("repository", project, how.format(key=a_key()), "--confirm")

    assert said.exit_code == REFUSED and "owner/name, and never an address" in plain(said.output)
    assert a_key() not in said.output


async def test_the_page_says_what_goes_there_and_names_nothing(ela: Terminal) -> None:
    ready(ela)
    project = await ela.proposed()
    said = await ela("repository", project)
    assert said.exit_code == 0 and WHAT_GOES_THERE in said.stdout.replace("\n", " ")
    assert f"ela project repository {project} <owner/name>" in said.stdout
    assert await ela.kept(RepositoryNamed) == []


async def test_a_repository_is_named_after_its_page_and_a_yes(ela: Terminal) -> None:
    ready(ela)
    project = await ela.proposed()
    ela.served.sessions.starting = (CI, Workflow("b\u202e.yml", Starts.PERHAPS, Starts.NO))
    ela.served.sessions.sends = ToSend(
        1, yours=1, first=commit("a"), last=commit("a"), common=False, roots=(commit("a"),)
    )
    ela.served.host.names.clear()
    ela.served.host.under.clear()
    said = await ela("repository", project, "ME/page")
    assert said.exit_code == REFUSED and NOT_SENT in said.stdout
    text = plain(said.stdout)
    assert "it is private" in text and PUT_IT_THERE in said.stdout
    assert f"{commit('a')}:refs/heads/main" in said.stdout
    assert "with it goes 1 commit of yours: aaaaaaaaaaaa" in text
    assert "  | .github/workflows/ci.yml: at the push it starts" in said.stdout
    assert "its secrets: DEPLOY" in said.stdout and "b\\u202e.yml" in said.stdout
    assert await ela.kept(RepositoryNamed) == []
    assert (await ela("repository", project, "ME/page", "--confirm")).exit_code == 0
    assert [one.repository for one in await ela.kept(RepositoryNamed)] == [REPOSITORY]
    assert (await ela("repository", project, "--none")).exit_code == 0
    assert [one.repository for one in await ela.kept(RepositoryNamed)] == [REPOSITORY, None]


async def test_where_nothing_starts_and_where_there_is_no_work_yet_it_says_so(
    ela: Terminal,
) -> None:
    ready(ela)
    ela.served.host.private = False
    ela.served.sessions.comes_from = REPOSITORY
    project = await ela.born("--folder", "/a/folder")
    first = plain((await ela("repository", project)).stdout)
    assert "there is no work to read them in yet" in first and "PUBLIC" in first
    assert "your folder says" in first
    ela.served.sessions.comes_from = None
    ela.served.sessions.ends = []
    assert (await ela("repository", project, REPOSITORY, "--confirm")).exit_code == 0
    again = plain((await ela("repository", project)).stdout)
    assert "you named" in again


async def test_a_project_born_from_no_folder_puts_there_nothing_of_the_user_s(
    ela: Terminal,
) -> None:
    ready(ela)
    project = await ela.proposed()
    ela.served.host.key_until = datetime(2027, 3, 1, 10, tzinfo=UTC)
    ela.served.sessions.sends = ToSend(1, common=False, roots=(commit("a"),))
    ela.served.host.names.clear()
    ela.served.host.under.clear()
    text = plain((await ela("repository", project, REPOSITORY)).stdout)
    assert f"{commit('a')}:refs/heads/main" in text and "with it" not in text
    assert "your key" in text and "it is good until 2027-03-01" in text


async def test_one_that_cannot_be_is_refused_before_the_question(ela: Terminal) -> None:
    ready(ela)
    ela.served.host.wrong["repository"] = ErrorMetadata(code=GITHUB_KEY, message="no \u202ekey")
    project = await ela.proposed()
    said = await ela("repository", project, REPOSITORY, "--confirm")
    assert said.exit_code == REFUSED and GITHUB_KEY in said.output
    assert "  | no \\u202ekey" in said.stdout and await ela.kept(RepositoryNamed) == []
    both = await ela("repository", project, REPOSITORY, "--none")
    assert both.exit_code == REFUSED and "not both" in both.output


async def test_a_project_that_asks_to_send_says_where_to_answer(ela: Terminal) -> None:
    project = await asking(ela)
    text = plain((await ela("show", project)).stdout)
    assert "ela approvals" in text and "nothing yet" in text
    await says(ela, "deny")
    text = plain((await ela("show", project)).stdout)
    assert "nothing goes there, until you name the repository again" in text
    _, first, _ = json.loads((await ela("show", project, "--json")).stdout)["reports"]
    assert projects._sent(first["there"]) == "you said no to sending the work"  # noqa: SLF001


@pytest.mark.parametrize("private", [True, False])
async def test_the_question_says_why_no_policy_is_enough_and_not_how_far_it_may_go(
    ela: Terminal, private: bool
) -> None:
    """Decisions 168 and 177: where the work goes is in the question, and «may go» is not said."""
    ela.served.host.private = private
    await asking(ela)
    said = await ela.other("approvals")
    text = plain(said.stdout)
    assert "may go" not in text and "github.com/me/page" in text
    assert ("no policy is enough" in text) == (not private)


async def test_what_became_of_it_there_is_said_with_its_checks(ela: Terminal) -> None:
    ela.served.sessions.starting = (CI,)
    ela.served.host.running = [(RemoteRun(1, CI.path, "push", "completed", "success"),)]
    project = await asking(ela)
    await says(ela, "approve")
    assert "sent up to commit" in plain((await ela("show", project)).stdout)
    await says(ela, "approve")
    text = plain((await ela("show", project)).stdout)
    assert "https://github.com/me/page/pull/1" in text and "it says that work goes on" in text
    _, first, _ = json.loads((await ela("show", project, "--json")).stdout)["reports"]
    said = projects._sent(first["there"])  # noqa: SLF001
    assert "opened pull request number 1" in said and "its checks: they passed" in said


async def test_the_whole_diff_is_shown_before_the_yes_to_it(ela: Terminal) -> None:
    project = await asking(ela)
    early = await ela("whole", project, "--confirm")
    assert early.exit_code == REFUSED and "no whole diff" in early.output
    for _ in range(3):
        await says(ela, "approve")
    client = ela.served.client
    for one in (await client.get("/questions")).json()["questions"]:
        await client.post(f"/questions/{one['id']}/answer", json={"answer": "it is fine"})
    for each in await ela.served.ela.projects.all():
        await ela.served.still(each.project.id)
    waits = json.loads((await ela("show", project, "--json")).stdout)["github"]["approve"]
    assert "ela project whole" in plain((await ela("show", project)).stdout)
    seen = await ela("whole", project)
    assert seen.exit_code == REFUSED and NOT_SENT in seen.stdout and waits[:12] in seen.stdout
    assert "the checks of GitHub on this work: there are none" in plain(seen.stdout)
    github = json.loads((await ela("show", project, "--json")).stdout)["github"]
    words = [github["approve_title"], *github["approve_text"].split("\n\n")]
    assert len(words) == 4 and all(one in plain(seen.stdout) for one in words)
    assert "writes its text again" in plain(seen.stdout)
    assert await ela.kept(WholeApproved) == []
    assert (await ela("whole", project, "--confirm")).exit_code == 0
    assert [one.commit for one in await ela.kept(WholeApproved)] == [waits]


async def test_two_ways_on_are_not_told_as_a_yes(ela: Terminal) -> None:
    project = await asking(ela)
    whole = json.loads((await ela("show", project, "--json")).stdout)
    ela.served.host.names[f"refs/heads/ela/{whole['id']}"] = commit("f")
    await says(ela, "approve")
    said = await ela.other("question", "list")
    assert TWO_WAYS in said.stdout and "Number 1 is the yes" not in said.stdout


GITHUB: dict[str, Any] = {
    "repository": REPOSITORY,
    "branch": "ela/x",
    "off": False,
    "private": False,
    "pushed": "a" * 40,
    "pull_request": 3,
    "pull_address": "https://github.com/me/page/pull/3",
    "pull_open": False,
    "ready": False,
    "approved": False,
    "theirs": False,
    "says": None,
    "failed": ["build\u202e: test"],
    "absent": ["ci.yml: no run"],
    "key_until": "2027-01-02",
    "approve": None,
    "approve_title": None,
    "approve_text": None,
}


def test_every_word_of_github_has_its_line() -> None:
    assert set(projects._NEXT) == set(Needed)  # noqa: SLF001
    assert set(projects._CHECKS_THERE) == set(RemoteSays)  # noqa: SLF001
    assert set(projects._STARTS) == set(Starts)  # noqa: SLF001
    assert set(projects._REFUSED) <= set(LegTrade)  # noqa: SLF001
    yes, *others = [projects._CHECKS_THERE[one] for one in RemoteSays]  # noqa: SLF001
    assert yes == "they passed" and yes not in others
    text = projects._github(GITHUB)  # noqa: SLF001
    assert "PUBLIC" in text and "not open any more" in text and "good until 2027-01-02" in text
    assert "  | did not pass: build\\u202e: test" in text and "said nothing: ci.yml" in text
    ready = {**GITHUB, "pull_open": True, "ready": True}
    assert "no yes of yours to this work" in projects._github(ready)  # noqa: SLF001
    said = projects._github({**ready, "approved": True})  # noqa: SLF001
    assert "you said yes, and the merge is yours" in said
    said = projects._github({**ready, "approved": True, "theirs": True})  # noqa: SLF001
    assert "somebody else opened it" in said and "you said yes" not in said


@pytest.mark.parametrize(
    ("what", "said"),
    [
        (
            {"commit": "a" * 40, "yours": 1},
            "to commit aaaaaaaaaaaa, with 1 commit of yours",
        ),
        ({"pull_request": 2, "opened": True, "before": 1}, "in the place of number 1, which was"),
        ({"pull_request": 2, "pull_open": False}, "pull request number 2 is not open any more"),
        ({"pull_request": 2, "ready": True}, "its title does not say any more that work goes on"),
        ({"refused": "PULL_REQUEST"}, "you said no to the pull request"),
        ({"says": "ABSENT"}, "its checks: there are none"),
        (
            {"says": "PASSED", "absent": ["c\u202e.yml: no run"]},
            "its checks: they passed; what said nothing there: c\\u202e.yml: no run",
        ),
        ({"pull_request": 2, "theirs": True}, "somebody else opened pull request number 2"),
    ],
)
def test_what_went_there_is_in_the_report(what: dict[str, Any], said: str) -> None:
    bare = dict.fromkeys(("commit", "pull_request", "before", "says", "refused"))
    held = {**bare, "yours": 0, "opened": False, "pull_open": True, "ready": False}
    held = {**held, "theirs": False, "absent": [], **what}
    assert said in projects._sent(held)  # noqa: SLF001
