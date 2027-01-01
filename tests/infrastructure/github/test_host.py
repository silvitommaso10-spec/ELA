"""ELA's adapter of GitHub, against a git server that is git's (M14.7, ADR 0085; decision 164)."""

from __future__ import annotations

import ast
import asyncio
import inspect
import json
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from ela.domain import ErrorMetadata
from ela.infrastructure.github import host as of_the_host
from ela.ports import (
    BRANCH_MOVED,
    GITHUB_BUSY,
    GITHUB_KEY,
    GITHUB_REFUSED,
    NO_NETWORK,
    CodeHost,
    RemotePull,
    RemoteRepository,
    RemoteRun,
    Starts,
    Workflow,
)
from tests.awaited import clock_in_hand
from tests.infrastructure.github.conftest import BRANCH, There, Work
from tests.infrastructure.github.false_github import a_key, git, said_by_git
from tests.infrastructure.github.reading import meanwhile

NAME = "somebody/thing"
Works = Callable[[int], Work]


def code_of(found: object) -> str:
    assert isinstance(found, ErrorMetadata), found
    return found.code


async def seeded(there: There, work: Work, commit: str) -> None:
    """The repository of GitHub with ``commit`` on its first branch, put there by its owner."""
    bare = there.github.kept[NAME].bare
    git(work.folder, "push", "--quiet", str(bare), f"{commit}:refs/heads/main")


def test_it_is_the_port(there: There) -> None:
    assert isinstance(there.host, CodeHost)


# --- the repository -----------------------------------------------------------------------------


async def test_a_repository_as_it_is(there: There) -> None:
    there.github.holds(NAME, private=False, default="trunk")

    found = await there.host.repository("Somebody/Thing")

    assert found == RemoteRepository(NAME, False, "trunk", datetime(2027, 3, 1, 10, tzinfo=UTC))


async def test_a_key_with_no_end_has_none(there: There) -> None:
    there.github.holds(NAME)
    there.github.until = None

    found = await there.host.repository(NAME)

    assert isinstance(found, RemoteRepository)
    assert found.key_until is None


async def test_who_cannot_write_there_is_told(there: There) -> None:
    there.github.holds(NAME, writes=False)

    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


async def test_an_archived_one_takes_nothing(there: There) -> None:
    there.github.holds(NAME, archived=True)

    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


async def test_one_that_is_not_there_is_told(there: There) -> None:
    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


async def test_one_with_another_name_is_not_followed(there: There) -> None:
    """A redirect would carry the key where the answer says."""
    there.github.answers = [
        httpx.Response(301, headers={"location": "https://api.github.com/repositories/1"})
    ]
    found = await there.host.repository(NAME)

    assert code_of(found) == GITHUB_REFUSED
    assert len(there.github.asked) == 1


WHOLE: Any = {
    **{"full_name": NAME, "private": True, "default_branch": "main"},
    **{"archived": False, "permissions": {"push": True}},
}
"""All that ELA wants to hear of a repository."""


async def test_an_answer_about_another_is_no_answer(there: There) -> None:
    there.github.answers = [
        httpx.Response(200, json=WHOLE),
        httpx.Response(200, json={**WHOLE, "full_name": "another/one"}),
    ]

    assert isinstance(await there.host.repository(NAME), RemoteRepository)
    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


@pytest.mark.parametrize(
    "but",
    [
        {"full_name": None},
        {"private": "yes"},
        {"private": None},
        {"default_branch": ""},
        {"default_branch": None},
        {"archived": None},
        {"disabled": True},
        {"permissions": None},
        {"permissions": {}},
        {"permissions": {"push": "yes"}},
    ],
)
async def test_whatever_does_not_say_it_all_is_a_no(there: There, but: Any) -> None:
    """Whether it is private decides whether a policy is enough: ELA does not guess it. Each of
    these says all the rest: one word is missing, and it is that one that is a no."""
    there.github.answers = [
        httpx.Response(200, json=WHOLE),
        httpx.Response(200, json={**WHOLE, **but}),
    ]

    assert isinstance(await there.host.repository(NAME), RemoteRepository)
    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


async def test_a_list_is_no_repository(there: There) -> None:
    there.github.answers = [httpx.Response(200, json=[WHOLE])]

    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


async def test_what_is_not_json_is_a_no(there: There) -> None:
    there.github.answers = [httpx.Response(200, text="<html>")]

    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


@pytest.mark.parametrize(
    "name", ["", "thing", "a/b/c", "../x", "a/..", "a b/c", "https://x/y", "a/b?c", "a/b#c"]
)
async def test_what_is_not_a_name_is_asked_to_nobody(there: There, name: str) -> None:
    assert code_of(await there.host.repository(name)) == GITHUB_REFUSED
    assert code_of(await there.host.heads(name)) == GITHUB_REFUSED
    assert there.github.asked == []


async def test_whether_a_commit_is_there(there: There, work: Works) -> None:
    there.github.holds(NAME)
    mine = work(2)
    assert await there.host.has(NAME, mine.commits[0]) is False  # it is empty

    await seeded(there, mine, mine.commits[0])

    assert await there.host.has(NAME, mine.commits[0]) is True
    assert await there.host.has(NAME, mine.commits[1]) is False


# --- the push -----------------------------------------------------------------------------------


async def test_the_first_push_and_the_next(there: There, work: Works) -> None:
    kept, mine = there.github.holds(NAME), work(3)
    first, second = mine.commits[1:]
    assert await there.host.heads(NAME) == {}

    assert await there.host.push(NAME, BRANCH, None, first, mine.pack(first)) is None
    assert await there.host.heads(NAME) == {f"refs/heads/{BRANCH}": first}

    assert await there.host.push(NAME, BRANCH, first, second, mine.pack(second, first)) is None
    assert kept.names() == {f"refs/heads/{BRANCH}": second}
    git(kept.bare, "fsck", "--full", "--strict")


async def test_a_branch_that_moved_is_not_touched(there: There, work: Works) -> None:
    kept, mine = there.github.holds(NAME), work(3)
    first, theirs, second = mine.commits
    assert await there.host.push(NAME, BRANCH, None, theirs, mine.pack(theirs)) is None

    found = await there.host.push(NAME, BRANCH, first, second, mine.pack(second))

    assert code_of(found) == BRANCH_MOVED
    assert kept.at(BRANCH) == theirs


async def test_one_that_moves_while_ela_sends_is_not_touched_either(
    there: There, work: Works
) -> None:
    kept, mine = there.github.holds(NAME), work(3)
    first, theirs, second = mine.commits
    assert await there.host.push(NAME, BRANCH, None, first, mine.pack(first)) is None

    def meanwhile(there: Any) -> None:
        git(mine.folder, "push", "--quiet", str(there.bare), f"{theirs}:refs/heads/{BRANCH}")

    there.github.between = meanwhile
    found = await there.host.push(NAME, BRANCH, first, second, mine.pack(second))

    assert code_of(found) == BRANCH_MOVED
    assert kept.at(BRANCH) == theirs


async def test_a_push_that_had_arrived_already_went_well(there: There, work: Works) -> None:
    """The answer was lost, and the branch is where it had to go."""
    there.github.holds(NAME)
    mine = work(2)
    first, second = mine.commits
    assert await there.host.push(NAME, BRANCH, None, second, mine.pack(second)) is None

    assert await there.host.push(NAME, BRANCH, first, second, mine.pack(second)) is None


@pytest.mark.parametrize(
    "branch",
    ["main", "ela", "ela/x", "work", "", f"{BRANCH}/x", f"x/{BRANCH}", BRANCH.upper(), "../main"],
)
async def test_no_other_branch_is_written(there: There, work: Works, branch: str) -> None:
    kept, mine = there.github.holds(NAME), work(1)

    found = await there.host.push(NAME, branch, None, mine.commits[0], mine.pack(mine.commits[0]))
    opened = await there.host.open_pull(NAME, branch, "main", "t", "b")

    assert code_of(found) == code_of(opened) == GITHUB_REFUSED
    assert there.github.asked == []
    assert kept.names() == {}


async def test_nothing_goes_with_a_commit_that_is_none(there: There) -> None:
    there.github.holds(NAME)

    with pytest.raises(ValueError):
        await there.host.push(NAME, BRANCH, "main", "1" * 40, b"")
    with pytest.raises(ValueError):
        await there.host.push(NAME, BRANCH, None, "0" * 40, b"")
    assert there.github.asked == []


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ("refusing to allow a token to create or update workflow `x`", "workflow"),
        ("push declined due to repository rule violations", "a rule of the repository"),
        ("protected branch hook declined", "a rule of the repository"),
        ("something new", "did not take the branch"),
    ],
)
async def test_why_github_did_not_take_it_is_said_in_ela_s_words(
    there: There, work: Works, said: str, words: str
) -> None:
    there.github.holds(NAME)
    mine = work(1)

    def line(text: str) -> str:
        return f"{len(text) + 4:04x}{text}"

    told = line("unpack ok\n") + line(f"ng refs/heads/{BRANCH} {said}\n") + "0000"
    there.github.answers = [httpx.Response(200, text=told)]
    found = await there.host.push(NAME, BRANCH, None, mine.commits[0], mine.pack(mine.commits[0]))

    assert code_of(found) == GITHUB_REFUSED
    assert words in found.message  # type: ignore[union-attr]
    assert said not in found.message  # type: ignore[union-attr]


async def test_an_answer_that_is_not_git_s_is_no_yes(there: There, work: Works) -> None:
    there.github.holds(NAME)
    mine = work(1)
    there.github.answers = [httpx.Response(200, text="welcome to the hotel")]

    found = await there.host.push(NAME, BRANCH, None, mine.commits[0], b"")

    assert code_of(found) == GITHUB_REFUSED
    there.github.answers = [httpx.Response(200, text="welcome to the hotel")]
    assert code_of(await there.host.heads(NAME)) == GITHUB_REFUSED


# --- what a branch holds ------------------------------------------------------------------------


async def test_whether_a_branch_holds_a_commit(there: There, work: Works) -> None:
    """ELA knows what she has: of a branch somebody went on with, GitHub is asked whether a commit
    of hers is under it."""
    kept, mine = there.github.holds(NAME, default="some/trunk"), work(3)
    bare = str(kept.bare)
    git(mine.folder, "push", "--quiet", bare, f"{mine.commits[1]}:refs/heads/some/trunk")
    git(mine.folder, "push", "--quiet", bare, f"{mine.commits[2]}:refs/heads/ahead")
    aside = git(
        mine.folder, "commit-tree", f"{mine.commits[0]}^{{tree}}", "-p", mine.commits[0], "-m", "x"
    )
    apart = git(mine.folder, "commit-tree", f"{mine.commits[0]}^{{tree}}", "-m", "apart")
    for name, commit in (("aside", aside), ("apart", apart)):
        git(mine.folder, "push", "--quiet", bare, f"{commit}:refs/heads/{name}")

    found = {
        commit: await there.host.holds(NAME, "some/trunk", commit)
        for commit in (*mine.commits, aside, apart, "e" * 40)
    }

    under, at, ahead = mine.commits
    assert found == {
        under: True,
        at: True,
        ahead: False,
        aside: False,
        apart: False,
        "e" * 40: False,
    }
    assert not await there.host.holds(NAME, "nowhere", under)


async def test_what_does_not_say_whether_it_holds_it_is_no_answer(there: There) -> None:
    there.github.holds(NAME)
    for said in ([], {}, {"status": "who knows"}, {"status": 3}):
        there.github.answers = [httpx.Response(200, json=said)]
        assert code_of(await there.host.holds(NAME, "main", HERE)) == GITHUB_REFUSED
    # «Not found» may be of the whole repository, and then nobody knows.
    assert code_of(await there.host.holds("me/other", "main", HERE)) == GITHUB_REFUSED
    assert await there.host.holds(NAME, "main", HERE) is False, "an empty one holds nothing"


# --- the workflows of the main branch -----------------------------------------------------------


async def test_the_workflows_of_the_main_branch(there: There, work: Works) -> None:
    kept, mine = there.github.holds(NAME, default="trunk"), work(1)
    folder = ".github/workflows"
    mine.commit(f"{folder}/ci.yml", "on: [push, pull_request]\nx: ${{ secrets.A }}\n")
    mine.commit(f"{folder}/only here.yaml", "on: {pull_request: {branches: [trunk]}}")
    mine.commit(f"{folder}/notes.md", "on: push")
    mine.commit(f"{folder}/deeper.yml/ci.yml", "on: push")
    (mine.folder / folder / "link.yml").symlink_to("ci.yml")
    mine.commit("x", "x")
    git(mine.folder, "push", "--quiet", str(kept.bare), "main:refs/heads/trunk")

    found = await there.host.workflows(NAME, BRANCH, "trunk")

    assert found == (
        Workflow(f"{folder}/ci.yml", Starts.YES, Starts.YES, ("A",)),
        Workflow(f"{folder}/link.yml", Starts.PERHAPS, Starts.PERHAPS, ("*",)),
        Workflow(f"{folder}/only here.yaml", Starts.NO, Starts.YES),
    )


async def test_a_main_branch_with_no_workflow_has_none(there: There, work: Works) -> None:
    there.github.holds(NAME)
    assert await there.host.workflows(NAME, BRANCH, "main") == ()
    await seeded(there, mine := work(1), mine.commits[0])
    assert await there.host.workflows(NAME, BRANCH, "main") == ()
    assert code_of(await there.host.workflows("me/other", BRANCH, "main")) == GITHUB_REFUSED


async def test_ela_goes_on_while_it_reads_one(
    there: There, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A third of a second for a long one, and there may be many: a stop has to be heard."""
    ci = httpx.Response(200, json={"encoding": "base64", "content": "b246IHB1c2g="})
    there.github.answers = [listed("a.yml", "b.yml"), ci, ci]

    found = await meanwhile(monkeypatch, there.host.workflows(NAME, BRANCH, "main"))

    assert isinstance(found, tuple) and [one.push for one in found] == [Starts.YES] * 2


def listed(*names: Any, **more: Any) -> httpx.Response:
    return httpx.Response(
        200, json=[{"type": "file", "size": 9, "name": one} | more for one in names]
    )


@pytest.mark.parametrize(
    "held",
    [
        httpx.Response(404, json={}),
        httpx.Response(200, json={"encoding": "none", "content": ""}),
        httpx.Response(200, json={"encoding": "base64", "content": None}),
        httpx.Response(200, json={"encoding": "base64", "content": "a"}),
        httpx.Response(200, json=[]),
    ],
)
async def test_one_that_cannot_be_read_may_start_and_may_be_given_everything(
    there: There, held: httpx.Response
) -> None:
    there.github.answers = [listed("a.yml"), held]

    (found,) = await there.host.workflows(NAME, BRANCH, "main")

    assert (found.push, found.pull_request, found.secrets) == (
        Starts.PERHAPS,
        Starts.PERHAPS,
        ("*",),
    )


async def test_as_many_are_read_as_ela_waits_for(there: There) -> None:
    ci = httpx.Response(200, json={"encoding": "base64", "content": "b246IHB1c2g="})
    there.github.answers = [listed(*(f"{at:03}.yml" for at in range(42))), *[ci] * 42]
    found = await there.host.workflows(NAME, BRANCH, "main")
    assert isinstance(found, tuple)
    assert [one.push for one in found] == [Starts.YES] * 40 + [Starts.PERHAPS] * 2
    assert len(there.github.asked) == 41, "the list, and forty of them"

    there.github.asked.clear()
    there.github.answers = [listed("a.yml", size=300_000), ci]
    assert (await there.host.workflows(NAME, BRANCH, "main"))[0].push is Starts.PERHAPS
    assert len(there.github.asked) == 1


@pytest.mark.parametrize("name", [None, 3, "a/b.yml", {}])
async def test_a_list_that_does_not_say_the_names_is_no_list(there: There, name: Any) -> None:
    there.github.answers = [listed(name)]

    assert code_of(await there.host.workflows(NAME, BRANCH, "main")) == GITHUB_REFUSED


async def test_a_name_that_no_address_can_say_is_not_asked_about(there: There) -> None:
    there.github.holds(NAME)
    there.github.answers = [
        httpx.Response(200, content=rb'[{"type":"file","size":1,"name":"\udcff.yml"}]')
    ]

    (found,) = await there.host.workflows(NAME, BRANCH, "main")

    assert found.pull_request is Starts.PERHAPS
    assert found.path.encode(), "and its name is one that can be written"


# --- the pull request ---------------------------------------------------------------------------


async def test_a_pull_request_is_opened_found_and_written_again(there: There, work: Works) -> None:
    kept, mine = there.github.holds(NAME), work(2)
    await seeded(there, mine, mine.commits[0])
    commit = mine.commits[1]
    assert await there.host.push(NAME, BRANCH, None, commit, mine.pack(commit)) is None
    assert await there.host.pull(NAME, BRANCH, "main") is None

    opened = await there.host.open_pull(NAME, BRANCH, "main", "a title", "a text")

    assert opened == RemotePull(1, True, "a title", commit)
    assert kept.pulls[0]["draft"] is False
    asked = json.loads(there.github.asked[-1].content)
    assert (asked["draft"], asked["maintainer_can_modify"]) == (False, False)
    assert await there.host.pull(NAME, BRANCH, "main") == opened

    assert await there.host.set_words(NAME, 1, "another", "text") is None
    assert (kept.pulls[0]["title"], kept.pulls[0]["body"]) == ("another", "text")
    assert kept.pulls[0]["state"] == "open"


def test_what_the_tests_own_git_says_arrives_whole(tmp_path: Path) -> None:
    """A pack ends with a sum, and one in forty of them ends with a byte that reads as a space: the
    tests' own git cut it, and two tests here were red once (2026-12-27)."""
    said_by_git(tmp_path, "init", "-q")
    for held in (b"a pack \n", b" \x00\x0b"):
        name = git(tmp_path, "hash-object", "-w", "--stdin", typed=held)
        assert said_by_git(tmp_path, "cat-file", "blob", name) == held


async def test_the_open_one_comes_before_one_that_was_closed(there: There, work: Works) -> None:
    kept, mine = there.github.holds(NAME), work(2)
    await seeded(there, mine, mine.commits[0])
    commit = mine.commits[1]
    assert await there.host.push(NAME, BRANCH, None, commit, mine.pack(commit)) is None
    assert isinstance(await there.host.open_pull(NAME, BRANCH, "main", "one", ""), RemotePull)
    kept.pulls[0]["state"] = "closed"

    closed = await there.host.pull(NAME, BRANCH, "main")
    assert isinstance(closed, RemotePull)
    assert (closed.number, closed.open) == (1, False)

    assert isinstance(await there.host.open_pull(NAME, BRANCH, "main", "two", ""), RemotePull)
    found = await there.host.pull(NAME, BRANCH, "main")
    assert isinstance(found, RemotePull)
    assert (found.number, found.open) == (2, True)

    kept.pulls[0]["state"], kept.pulls[1]["state"] = "open", "closed"  # the older, opened again
    found = await there.host.pull(NAME, BRANCH, "main")
    assert isinstance(found, RemotePull)
    assert (found.number, found.open) == (1, True)


async def test_one_of_a_copy_of_the_repository_is_not_ours(there: There, work: Works) -> None:
    kept, mine = there.github.holds(NAME), work(2)
    await seeded(there, mine, mine.commits[0])
    assert (
        await there.host.push(NAME, BRANCH, None, mine.commits[1], mine.pack(mine.commits[1]))
        is None
    )
    assert isinstance(await there.host.open_pull(NAME, BRANCH, "main", "one", ""), RemotePull)
    kept.pulls[0]["head"]["repo"] = {"full_name": "other/thing"}

    assert await there.host.pull(NAME, BRANCH, "main") is None


async def test_one_into_another_branch_is_not_the_one_ela_speaks_of(
    there: There, work: Works
) -> None:
    """Somebody may open one of ELA's branch into a branch of theirs: its merge puts nothing in the
    main one, and its title is not ELA's."""
    kept, mine = there.github.holds(NAME), work(2)
    await seeded(there, mine, mine.commits[0])
    git(kept.bare, "branch", "aside", "main")
    commit = mine.commits[1]
    assert await there.host.push(NAME, BRANCH, None, commit, mine.pack(commit)) is None
    assert isinstance(await there.host.open_pull(NAME, BRANCH, "aside", "one", ""), RemotePull)

    assert await there.host.pull(NAME, BRANCH, "main") is None
    said = [httpx.Response(200, json=list(kept.pulls))]  # and if GitHub said it all the same
    there.github.answers = list(said)
    assert await there.host.pull(NAME, BRANCH, "main") is None
    there.github.answers = list(said)
    assert isinstance(await there.host.pull(NAME, BRANCH, "aside"), RemotePull)


async def test_one_that_cannot_be_opened_is_told(there: There) -> None:
    there.github.holds(NAME)

    assert code_of(await there.host.open_pull(NAME, BRANCH, "main", "t", "b")) == GITHUB_REFUSED
    there.github.answers = [httpx.Response(201, json={"number": "one"})]
    assert code_of(await there.host.open_pull(NAME, BRANCH, "main", "t", "b")) == GITHUB_REFUSED


# --- the checks ---------------------------------------------------------------------------------

HERE, OTHER = "a" * 40, "b" * 40


async def test_only_the_runs_of_that_very_commit_count(there: There) -> None:
    kept = there.github.holds(NAME)
    kept.run(1, HERE, BRANCH, conclusion="failure")
    kept.run(3, HERE, BRANCH, status="in_progress", conclusion=None)
    kept.run(2, HERE, BRANCH, event="pull_request")
    kept.run(4, OTHER, BRANCH)

    found = await there.host.runs(NAME, BRANCH, HERE)

    assert isinstance(found, tuple)
    assert sorted(found, key=lambda one: one.id) == [
        RemoteRun(2, ".github/workflows/ci.yml", "pull_request", "completed", "success"),
        RemoteRun(3, ".github/workflows/ci.yml", "push", "in_progress", None),
    ]


async def test_the_name_of_a_workflow_is_what_comes_before_its_branch(there: There) -> None:
    """GitHub may write where it took the file from after its name; and a name may have an «@»."""
    kept = there.github.holds(NAME)
    folder = ".github/workflows"
    for number, path in enumerate(("ci.yml@main", "a@b.yml", "a@b.yaml@refs/heads/x@y.yml"), 1):
        kept.run(number, HERE, BRANCH, path=f"{folder}/{path}")

    found = await there.host.runs(NAME, BRANCH, HERE)

    assert isinstance(found, tuple)
    assert [one.workflow for one in found] == [
        f"{folder}/{name}" for name in ("ci.yml", "a@b.yml", "a@b.yaml")
    ]


@pytest.mark.parametrize(
    "of_another",
    [
        {"head_sha": OTHER},
        {"head_branch": "main"},
        {"head_branch": None},
        {"repository": {"full_name": "other/thing"}},
        {"head_repository": {"full_name": "other/thing"}},
        {"head_repository": None},
        {"event": "workflow_dispatch"},
    ],
)
async def test_a_green_run_of_something_else_is_nobody_s_yes(
    there: There, of_another: dict[str, Any]
) -> None:
    """Whatever GitHub answers when it is asked for a commit, each run is looked at again."""
    kept = there.github.holds(NAME)
    run = kept.run(1, HERE, BRANCH) | of_another
    there.github.answers = [httpx.Response(200, json={"workflow_runs": [run]})]

    assert await there.host.runs(NAME, BRANCH, HERE) == ()


@pytest.mark.parametrize(
    "said",
    [
        {},
        {"workflow_runs": {}},
        {"workflow_runs": [{}] * 100},
    ],
)
async def test_runs_that_cannot_be_read_are_no_runs(there: There, said: Any) -> None:
    there.github.answers = [httpx.Response(200, json=said)]

    assert code_of(await there.host.runs(NAME, BRANCH, HERE)) == GITHUB_REFUSED


@pytest.mark.parametrize(
    "wrong", [{"id": "1"}, {"path": None}, {"status": None}, {"conclusion": 1}]
)
async def test_a_run_that_does_not_say_it_all_is_no_run(
    there: There, wrong: dict[str, Any]
) -> None:
    kept = there.github.holds(NAME)
    there.github.answers = [
        httpx.Response(200, json={"workflow_runs": [kept.run(1, HERE, BRANCH) | wrong]})
    ]

    assert code_of(await there.host.runs(NAME, BRANCH, HERE)) == GITHUB_REFUSED


async def test_the_jobs_that_did_not_pass_and_where(there: There) -> None:
    kept = there.github.holds(NAME)
    kept.jobs[7] = [
        {
            "name": "tests",
            "conclusion": "failure",
            "steps": [
                {"name": "get it", "conclusion": "success"},
                {"name": "run‮ them\n", "conclusion": "failure"},
                {"name": "say it", "conclusion": "skipped"},
            ],
        },
        {"name": "lint", "conclusion": "success", "steps": []},
        {"name": "long", "conclusion": "timed_out", "steps": None},
    ]

    found = await there.host.failed(NAME, 7)

    assert isinstance(found, tuple)
    assert found[0].startswith("tests: run")
    assert "‮" not in found[0] and "\n" not in found[0]
    assert found[1:] == ("long",)
    there.github.answers = [httpx.Response(200, json={})]
    assert code_of(await there.host.failed(NAME, 7)) == GITHUB_REFUSED


# --- the key, and the ways it goes wrong --------------------------------------------------------


QUESTIONS = 11


async def every_question(there: There) -> list[object]:
    host = there.host
    return [
        await host.repository(NAME),
        await host.has(NAME, HERE),
        await host.holds(NAME, "main", HERE),
        await host.heads(NAME),
        await host.push(NAME, BRANCH, None, HERE, b"PACK"),
        await host.pull(NAME, BRANCH, "main"),
        await host.open_pull(NAME, BRANCH, "main", "t", "b"),
        await host.set_words(NAME, 1, "t", "b"),
        await host.workflows(NAME, BRANCH, "main"),
        await host.runs(NAME, BRANCH, HERE),
        await host.failed(NAME, 1),
    ]


async def test_without_a_key_nothing_is_asked(there: There) -> None:
    there.file.chmod(0o644)

    assert {code_of(one) for one in await every_question(there)} == {GITHUB_KEY}
    assert there.github.asked == []


async def test_a_key_github_does_not_take_is_told(there: There) -> None:
    there.github.holds(NAME)
    there.file.write_text(a_key("Zz99"))

    assert {code_of(one) for one in await every_question(there)} == {GITHUB_KEY}


@pytest.mark.parametrize(
    ("code", "headers", "expected"),
    [
        (500, {}, GITHUB_BUSY),
        (429, {}, GITHUB_BUSY),
        (403, {"x-ratelimit-remaining": "0"}, GITHUB_BUSY),
        (403, {"retry-after": "60"}, GITHUB_BUSY),
        (403, {}, GITHUB_REFUSED),
        (302, {"location": "https://example.org"}, GITHUB_REFUSED),
        (418, {}, GITHUB_REFUSED),
    ],
)
async def test_every_answer_that_is_not_a_yes_has_its_word(
    there: There, code: int, headers: dict[str, str], expected: str
) -> None:
    written = "what GitHub wrote"
    there.github.answers = [
        httpx.Response(code, headers=headers, text=written) for _ in range(QUESTIONS)
    ]

    found = await every_question(there)

    assert {code_of(one) for one in found} == {expected}
    assert not any(written in str(one) for one in found)
    assert len(there.github.asked) == QUESTIONS  # nobody was asked twice, and nothing was followed


async def test_the_permission_that_is_missing_is_named(there: There) -> None:
    said = {"x-accepted-github-permissions": "pull_requests=write"}
    there.github.answers = [httpx.Response(403, headers=said)]
    found = await there.host.set_words(NAME, 1, "t", "b")
    assert found is not None and "pull_requests=write" in found.message

    said = {"x-accepted-github-permissions": "<b>anything</b>"}
    there.github.answers = [httpx.Response(403, headers=said)]
    found = await there.host.set_words(NAME, 1, "t", "b")
    assert found is not None and "anything" not in found.message


async def test_a_404_about_a_commit_is_a_no_only_while_the_repository_is_there(
    there: There, work: Works
) -> None:
    """Of a commit it has not GitHub answers 422. A 404 may be of the whole repository, and then
    whether it is ELA's own is not known: that is no «it is not»."""
    there.github.holds(NAME)
    mine = work(1)
    await seeded(there, mine, mine.commits[0])
    there.github.answers = [httpx.Response(404)]

    assert await there.host.has(NAME, "e" * 40) is False
    there.github.answers = [httpx.Response(404), httpx.Response(404)]
    assert code_of(await there.host.has(NAME, "e" * 40)) == GITHUB_REFUSED


async def test_an_answer_too_deep_to_be_read_is_a_no(there: There) -> None:
    there.github.answers = [httpx.Response(200, content=b"[" * 200_000)]

    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


async def test_an_answer_that_comes_a_drop_at_a_time_ends(there: There) -> None:
    """The seconds are of the whole request, and not of each piece of it. **The clock of the loop
    is the test's** (M9.12): a second goes by with every drop, and the request is over before the
    drops are; one that counted again from each of them would take them all."""
    limit, came = int(of_the_host._SECONDS), 0  # noqa: SLF001
    moves_on = clock_in_hand()

    async def drops() -> AsyncIterator[bytes]:
        nonlocal came
        for _ in range(10 * limit):
            moves_on(1)
            await asyncio.sleep(0)
            came += 1
            yield b" "

    there.github.answers = [httpx.Response(200, content=drops())]

    assert code_of(await there.host.repository(NAME)) == NO_NETWORK
    assert 0 < came <= limit


def test_no_file_keeps_what_would_open_the_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``SSLKEYLOGFILE`` makes Python write what reads the traffic: a header with a key is in it."""
    monkeypatch.setenv("SSLKEYLOGFILE", str(tmp_path / "secrets"))

    assert of_the_host._closed().keylog_filename is None  # noqa: SLF001


async def test_nothing_of_the_environment_says_where_a_request_goes_or_whom_it_trusts(
    there: There, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A proxy, or a file of other authorities, would see the key go by."""
    (tmp_path / "theirs.pem").write_text("nobody's", encoding="utf-8")
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "theirs.pem"))
    assert of_the_host._closed().get_ca_certs()  # noqa: SLF001
    there.github.holds(NAME)
    client, made = httpx.AsyncClient, []

    def made_with(**how: Any) -> httpx.AsyncClient:
        made.append((how["trust_env"], how["follow_redirects"]))
        return client(**how)

    monkeypatch.setattr(of_the_host.httpx, "AsyncClient", made_with)
    assert isinstance(await there.host.repository(NAME), RemoteRepository)
    assert made == [(False, False)]


async def test_without_a_network_it_is_said_and_the_key_is_in_no_word(there: There) -> None:
    broke = [httpx.ConnectError(f"no road, with {a_key()}") for _ in range(QUESTIONS)]
    there.github.answers = list(broke)

    found = await every_question(there)

    assert {code_of(one) for one in found} == {NO_NETWORK}
    assert not any(a_key() in repr(one) for one in found)


async def test_an_answer_without_an_end_is_not_read_to_the_end(
    there: There, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It says it all, and then goes on: what is too much is a no and not a cut."""
    whole = json.dumps(WHOLE).encode()
    monkeypatch.setattr(of_the_host, "_READ_MOST", len(whole))
    there.github.answers = [httpx.Response(200, content=one) for one in (whole, whole + b" ")]

    assert isinstance(await there.host.repository(NAME), RemoteRepository)
    assert code_of(await there.host.repository(NAME)) == GITHUB_REFUSED


async def test_the_key_goes_in_one_header_and_to_the_two_hosts_alone(
    there: There, work: Works, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HTTPS_PROXY", "http://somewhere.example.org:3128")
    kept, mine = there.github.holds(NAME), work(2)
    await seeded(there, mine, mine.commits[0])
    commit = mine.commits[1]
    assert await there.host.push(NAME, BRANCH, None, commit, mine.pack(commit)) is None
    assert isinstance(await there.host.open_pull(NAME, BRANCH, "main", "t", "b"), RemotePull)
    await every_question(there)

    for one in there.github.asked:
        assert (one.url.scheme, one.url.host) in (
            ("https", "github.com"),
            ("https", "api.github.com"),
        )
        assert a_key() not in str(one.url)
        assert a_key().encode() not in one.content
        others = {name: said for name, said in one.headers.items() if name != "authorization"}
        assert a_key() not in str(others)
    for file in kept.bare.rglob("*"):
        assert not file.is_file() or a_key().encode() not in file.read_bytes()


def test_no_request_merges_closes_or_deletes() -> None:
    """**ELA never merges** (decision 28): GitHub protects nothing of a private repository on the
    free plan, and the permission to merge is the one to push. So what holds it is that no line of
    the adapter asks for it."""
    tree = ast.parse(inspect.getsource(of_the_host))
    written = [
        one.value
        for one in ast.walk(tree)
        if isinstance(one, ast.Constant) and type(one.value) is str
    ]
    docs = {ast.get_docstring(one, clean=False) for one in ast.walk(tree) if _has_a_docstring(one)}
    methods = {
        call.args[0].value
        for call in ast.walk(tree)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Attribute)
        and call.func.attr == "_ask"
        and isinstance(call.args[0], ast.Constant)
    }
    calls = [
        call
        for call in ast.walk(tree)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Attribute)
        and call.func.attr == "_ask"
    ]

    assert all(isinstance(one.args[0], ast.Constant) for one in calls)
    assert methods == {"GET", "POST", "PATCH"}
    roads = [one for one in written if one not in docs and one.startswith(("/", ".git/"))]
    assert not any("merge" in one or "refs" in one.replace("info/refs", "") for one in roads)
    changed = {
        key.value
        for one in ast.walk(tree)
        if isinstance(one, ast.Dict)
        for key in one.keys
        if isinstance(key, ast.Constant)
    }
    assert "merge_method" not in changed and "auto_merge" not in changed
    patches = [one for one in calls if one.args[0].value == "PATCH"]  # type: ignore[attr-defined]
    assert len(patches) == 1
    bodies = [it.value for it in patches[0].keywords if it.arg == "body"]
    assert [ast.unparse(one) for one in bodies] == ["{'title': title, 'body': body}"]


def _has_a_docstring(one: ast.AST) -> bool:
    return isinstance(one, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
