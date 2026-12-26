"""``ProjectStore`` on SQLAlchemy (port in :mod:`ela.ports`; M14.7, ADR 0084 §1).

Two tables, and only ``INSERT``: a project is a row that never changes, and what happens to it is a
row more in ``project_events``, in the order of ``seq``. No statement of this module updates or
deletes.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from ela.domain import Project, ProjectEvent, ProjectId
from ela.infrastructure.persistence.engine import make_session_factory
from ela.infrastructure.persistence.mappers import (
    project_event_to_row,
    project_to_row,
    row_to_project,
    row_to_project_event,
)
from ela.infrastructure.persistence.orm import ProjectEventRow, ProjectRow
from ela.ports import AlreadyExistsError, NotFoundError

__all__ = ["SqlProjectStore"]

PROJECT = "project"
FACT = "fact of a project"


class SqlProjectStore:
    """The projects in ``projects`` and their facts in ``project_events`` (port
    ``ProjectStore``)."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessions = make_session_factory(engine)

    @property
    def engine(self) -> AsyncEngine:
        """The engine this store is bound to."""
        return self._engine

    async def add(self, project: Project) -> None:
        async with self._sessions() as session, session.begin():
            session.add(project_to_row(project))
            try:
                await session.flush()
            except IntegrityError:
                raise AlreadyExistsError(PROJECT, project.id) from None

    async def get(self, project_id: ProjectId) -> Project:
        async with self._sessions() as session:
            row = await session.scalar(select(ProjectRow).where(ProjectRow.id == project_id))
        if row is None:
            raise NotFoundError(PROJECT, project_id)
        return row_to_project(row)

    async def all(self) -> tuple[Project, ...]:
        async with self._sessions() as session:
            rows = await session.scalars(select(ProjectRow).order_by(ProjectRow.seq))
            return tuple(row_to_project(row) for row in rows)

    async def note(self, event: ProjectEvent) -> None:
        async with self._sessions() as session, session.begin():
            of = select(ProjectRow.seq).where(ProjectRow.id == event.project_id)
            if await session.scalar(of) is None:
                raise NotFoundError(PROJECT, event.project_id)
            session.add(project_event_to_row(event))
            try:
                await session.flush()
            except IntegrityError:
                raise AlreadyExistsError(FACT, event.id) from None

    async def events(self, project_id: ProjectId) -> tuple[ProjectEvent, ...]:
        query = (
            select(ProjectEventRow)
            .where(ProjectEventRow.project_id == project_id)
            .order_by(ProjectEventRow.seq)
        )
        async with self._sessions() as session:
            return tuple(row_to_project_event(row) for row in await session.scalars(query))
