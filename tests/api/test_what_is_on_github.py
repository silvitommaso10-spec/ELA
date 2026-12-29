"""What the surfaces are told of the work on GitHub (M14.7, ADR 0085 §5, §6, §8, §9), from the facts
alone: whose the pull request is, which work the yes was to, and what said nothing there."""

from __future__ import annotations

from typing import Any

import pytest

from ela.api.schemas import GitHubOut, SentOut
from ela.domain import ProjectFact, RemoteSays, RepositoryNamed, WholeApproved
from ela.executive.reports import reports_of
from tests.domain.projects import USER
from tests.executive.test_standing import standing
from tests.executive.told import AGREED, CLOSED, NAMED, commit, pulled, pushed, ran

HERE = (*AGREED, NAMED, *CLOSED)
QUIET = "ci.yml: it ran, and checked nothing"


def there(*facts: ProjectFact) -> GitHubOut:
    found = GitHubOut.of(standing(*HERE, *facts))
    assert found is not None
    return found


def sent(*facts: ProjectFact) -> SentOut:
    """What the report of the session that worked says of it."""
    last = reports_of(standing(*HERE, *facts))[0].there
    assert last is not None
    return SentOut.of(last)


def yes_to(letter: str) -> WholeApproved:
    return WholeApproved(commit=commit(letter), by=USER)


def test_without_a_repository_there_is_nothing_to_say() -> None:
    assert GitHubOut.of(standing(*AGREED, *CLOSED)) is None
    nowhere = RepositoryNamed(repository=None, by=USER)
    assert GitHubOut.of(standing(*HERE, *pushed(4, "a"), nowhere)) is None


def test_approved_is_only_of_the_work_the_yes_was_to() -> None:
    """Never of the title, which may say that it is over for another reason, or for another work."""
    first = (*pushed(4, "a"), *pulled(5))
    assert not there(*first).approved and not there(yes_to("a")).approved
    assert there(*first, yes_to("a")).approved
    over = (*first, yes_to("a"), *pulled(6, opened=False, ready=True))
    assert (there(*over).approved, there(*over).ready) == (True, True)
    again = there(*over, *pushed(7, "b", pull=7, ready=True))
    assert (again.approved, again.ready) == (False, True)


@pytest.mark.parametrize("by_ela", [True, False])
def test_a_pull_request_of_somebody_else_is_said_to_be_theirs(by_ela: bool) -> None:
    """Its title is of theirs too: that it does not say «[in lavoro]» means nothing of the work."""
    more: dict[str, Any] = {"by_ela": by_ela, "ready": True}
    for facts in (pushed(4, "a", pull=3, **more), (*pushed(4, "a"), *pulled(5, **more))):
        assert there(*facts).theirs is not by_ela
    said = sent(*pushed(4, "a"), *pulled(5, **more))
    assert (said.theirs, said.ready) == (not by_ela, by_ela)
    assert (said.pull_request, said.pull_open) == (7, True)


def test_what_said_nothing_stays_beside_a_yes() -> None:
    facts = (*pushed(4, "a"), *ran(5, "a", RemoteSays.PASSED, absent=(QUIET,)))
    for said in (there(*facts), sent(*facts)):
        assert (said.says, said.absent) == (RemoteSays.PASSED, (QUIET,))
    before = sent(*pushed(4, "a"))
    assert (before.says, before.absent, before.why) == (None, (), "")
