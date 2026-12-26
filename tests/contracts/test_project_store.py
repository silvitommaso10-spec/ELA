"""Contract of ``ProjectStore`` (M14.7, ADR 0084 §1): a project is added once, and what happens to
it is added after it, in order, and never rewritten."""

from __future__ import annotations

from uuid import UUID

import pytest

from ela.domain import ProjectEvent, ProjectEventId, ProjectId
from ela.ports import AlreadyExistsError, NotFoundError, ProjectStore
from tests.domain.projects import FACTS, NOW, PROJECT

OTHER = PROJECT.model_copy(update={"id": ProjectId(UUID(int=901)), "source": None})
UNKNOWN = ProjectId(UUID(int=999))


def events(project: ProjectId, start: int = 1) -> tuple[ProjectEvent, ...]:
    """One event for each kind of fact there is."""
    return tuple(
        ProjectEvent(id=ProjectEventId(UUID(int=n)), project_id=project, at=NOW, fact=fact)
        for n, fact in enumerate(FACTS, start)
    )


async def test_a_project_comes_back_as_it_was_added(project_store: ProjectStore) -> None:
    await project_store.add(PROJECT)
    await project_store.add(OTHER)
    assert await project_store.get(PROJECT.id) == PROJECT
    assert await project_store.all() == (PROJECT, OTHER)
    with pytest.raises(AlreadyExistsError):
        await project_store.add(PROJECT.model_copy(update={"phrase": "another"}))
    assert await project_store.get(PROJECT.id) == PROJECT
    with pytest.raises(NotFoundError):
        await project_store.get(UNKNOWN)


async def test_every_fact_comes_back_whole_and_in_order(project_store: ProjectStore) -> None:
    await project_store.add(PROJECT)
    await project_store.add(OTHER)
    mine, theirs = events(PROJECT.id), events(OTHER.id, start=100)
    for one, two in zip(mine, theirs, strict=True):
        await project_store.note(one)
        await project_store.note(two)
    assert await project_store.events(PROJECT.id) == mine
    assert await project_store.events(OTHER.id) == theirs
    assert await project_store.events(UNKNOWN) == ()


async def test_a_fact_is_never_rewritten(project_store: ProjectStore) -> None:
    await project_store.add(PROJECT)
    first, second, *_ = events(PROJECT.id)
    await project_store.note(first)
    with pytest.raises(AlreadyExistsError):
        await project_store.note(second.model_copy(update={"id": first.id}))
    assert await project_store.events(PROJECT.id) == (first,)


async def test_a_fact_of_no_project_is_refused(project_store: ProjectStore) -> None:
    with pytest.raises(NotFoundError):
        await project_store.note(events(UNKNOWN)[0])
    assert await project_store.events(UNKNOWN) == ()


def test_the_port_offers_no_way_to_change_or_remove() -> None:
    """The whole surface, by name: a method that updated or deleted would be one more here."""
    names = {name for name in vars(ProjectStore) if not name.startswith("_")}
    assert names == {"add", "get", "all", "note", "events"}
