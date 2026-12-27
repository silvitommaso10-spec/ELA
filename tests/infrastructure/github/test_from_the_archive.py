"""ELA's own repository of a project on one side and a GitHub on the other, with nothing false
between the two but the network (M14.7, ADR 0085): what the page says, the command it gives, and
the push that comes after. Each half has its own tests, and this is where they meet: the page asked
the archive about a commit that the archive refused to speak of, and no half of it could see."""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from ela.domain import (
    CopyMade,
    ErrorMetadata,
    LegTrade,
    Project,
    ProjectEvent,
    ProjectEventId,
    ProjectFact,
    ProjectId,
    RepositoryNamed,
    TaskId,
    WorkPushed,
)
from ela.executive.moves import Leg
from ela.executive.remote import branch_of
from ela.executive.sending import ProjectSender
from ela.infrastructure.machine.fences.copies import to_begin
from ela.infrastructure.machine.fences.session import FencedProjectSession
from ela.ports import GITHUB_REFUSED, Agreed
from ela.testing.fakes import FakeClock
from tests.infrastructure.github.conftest import There
from tests.infrastructure.github.false_github import git
from tests.infrastructure.machine.fences.support import (
    NEVER,
    Bench,
    committed,
    with_a_git,
)
from tests.infrastructure.machine.fences.test_sends import a_folder, commits, worked
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)

NOW = datetime(2026, 12, 27, 9, tzinfo=UTC)
PROJECT = ProjectId(UUID("0f0e0d0c-1111-4222-8333-444455556666"))
NAME = "me/page"


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    return with_a_git(tmp_path, monkeypatch)


def told(*facts: ProjectFact) -> tuple[ProjectEvent, ...]:
    return tuple(
        ProjectEvent(id=ProjectEventId(uuid4()), project_id=PROJECT, at=NOW, fact=one)
        for one in facts
    )


async def test_an_empty_repository_from_the_page_to_the_push(
    made: Bench, there: There, tmp_path: Path
) -> None:
    source = a_folder(tmp_path)
    mine = commits(source)
    copies, work = await worked(made, source, "a")
    sessions = FencedProjectSession(tmp_path / "projects", lambda _: made.shop, {})
    sender = ProjectSender(sessions=sessions, host=there.host, clock=FakeClock(NOW))
    project = Project(
        id=PROJECT, created_at=NOW, task_id=TaskId(uuid4()), phrase="a page", source=str(source)
    )
    kept = there.github.holds(NAME)
    began, named = CopyMade(commit=mine[-1]), RepositoryNamed(repository=NAME, by="tommaso")

    page = await sender.where(project, told(began), NAME)
    assert (page.why, page.begins) == ("", mine[-1])
    push = Leg(LegTrade.PUSH, 1, commit=work[-1])
    early = await sender.look(project, push, told(began, named))
    assert isinstance(early, ErrorMetadata) and early.code == GITHUB_REFUSED

    line = to_begin(made.shop.places.archive, mine[-1], str(kept.bare), "main")
    subprocess.run(["/bin/sh", "-c", line], check=True, capture_output=True)
    page = await sender.where(project, told(began, named), None)
    assert (page.why, page.begins) == ("", None)

    seen = await sender.look(project, push, told(began, named))
    assert not isinstance(seen, ErrorMetadata), seen
    assert (seen.sending.commits, seen.sending.yours) == (1, 0)
    yes = Agreed(NAME, branch_of(PROJECT), seen.sending.bound())
    fact = await sender.do(project, push, told(began, named), yes, lambda: None)
    assert isinstance(fact, WorkPushed), fact
    assert kept.names() == {
        "refs/heads/main": mine[-1],
        f"refs/heads/{branch_of(PROJECT)}": work[-1],
    }
    # A second stage goes on from there, and one commit leaves.
    second = committed(made.shop.places.copy, "b", "b")
    assert (await copies.take_out(NEVER)).commit == second
    push = Leg(LegTrade.PUSH, 2, commit=second)
    seen = await sender.look(project, push, told(began, named, fact))
    assert not isinstance(seen, ErrorMetadata), seen
    assert (seen.sending.commits, seen.at) == (1, work[-1])
    git(kept.bare, "fsck", "--strict")


async def test_after_a_merge_on_github_nothing_of_yours_is_said_to_leave(
    made: Bench, there: There, tmp_path: Path
) -> None:
    """The life of every project: a merge that somebody made there, the branch deleted, and one
    more stage. The main branch is at a commit ELA has never seen."""
    source = a_folder(tmp_path)
    mine = commits(source)
    copies, work = await worked(made, source, "a")
    sessions = FencedProjectSession(tmp_path / "projects", lambda _: made.shop, {})
    sender = ProjectSender(sessions=sessions, host=there.host, clock=FakeClock(NOW))
    project = Project(
        id=PROJECT, created_at=NOW, task_id=TaskId(uuid4()), phrase="a page", source=str(source)
    )
    kept, branch = there.github.holds(NAME), branch_of(PROJECT)
    began, named = CopyMade(commit=mine[-1]), RepositoryNamed(repository=NAME, by="tommaso")
    git(made.shop.places.archive, "push", "-q", str(kept.bare), f"{mine[-1]}:refs/heads/main")
    push = Leg(LegTrade.PUSH, 1, commit=work[-1])
    yes = Agreed(NAME, branch)
    first = await sender.do(project, push, told(began, named), yes, lambda: None)
    assert isinstance(first, WorkPushed), first

    tree = git(kept.bare, "rev-parse", f"{work[-1]}^{{tree}}")
    both = ("-p", mine[-1], "-p", work[-1])
    merged = git(kept.bare, "commit-tree", tree, *both, "-m", "merged on GitHub")
    git(kept.bare, "update-ref", "refs/heads/main", merged)
    git(kept.bare, "update-ref", "-d", f"refs/heads/{branch}")
    second = committed(made.shop.places.copy, "b", "b")
    assert (await copies.take_out(NEVER)).commit == second

    push = Leg(LegTrade.PUSH, 2, commit=second)
    facts = told(began, named, first)
    seen = await sender.look(project, push, facts)
    assert not isinstance(seen, ErrorMetadata), seen
    assert (seen.sending.commits, seen.sending.yours, seen.sending.beyond) == (1, 0, None)
    fact = await sender.do(project, push, facts, yes, lambda: None)
    assert isinstance(fact, WorkPushed), fact
    assert kept.names()[f"refs/heads/{branch}"] == second
    git(kept.bare, "fsck", "--strict")
