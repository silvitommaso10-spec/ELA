"""``MemoryYesStore`` on SQLAlchemy (port in :mod:`ela.ports`; M15.4, ADR 0088 §7).

A table that is only added to: what somebody agreed to, and when, is never written over.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from ela.infrastructure.persistence.engine import make_session_factory
from ela.infrastructure.persistence.orm import MemoryYesRow
from ela.ports import MemoryYes

__all__ = ["SqlMemoryYesStore"]


class SqlMemoryYesStore:
    """Every yes, in ``memory_yes`` (port ``MemoryYesStore``)."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessions = make_session_factory(engine)

    @property
    def engine(self) -> AsyncEngine:
        """The engine this store is bound to."""
        return self._engine

    async def last(self) -> MemoryYes | None:
        last = select(MemoryYesRow).order_by(MemoryYesRow.seq.desc()).limit(1)
        async with self._sessions() as session:
            row = (await session.scalars(last)).one_or_none()
        return None if row is None else MemoryYes(row.given, row.text, row.by, row.created_at)

    async def add(self, said: MemoryYes) -> None:
        async with self._sessions() as session, session.begin():
            session.add(
                MemoryYesRow(created_at=said.at, given=said.given, text=said.text, by=said.by)
            )
