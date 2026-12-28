"""``MemoryIdentity`` on SQLAlchemy (port in :mod:`ela.ports`; M15.4, ADR 0087 §1).

One row, and none before the first gesture of the person: the id of the memory and whether its
folder was made. ``begin`` puts a new one in its place in one transaction, so there are never two.
"""

from __future__ import annotations

from typing import Any, cast

from sqlalchemy import CursorResult, delete, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from ela.infrastructure.persistence.engine import make_session_factory
from ela.infrastructure.persistence.orm import MemoryIdentityRow
from ela.ports import KnownMemory, NotFoundError

__all__ = ["SqlMemoryIdentity"]


class SqlMemoryIdentity:
    """The id of the memory in ``memory_identity`` (port ``MemoryIdentity``)."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessions = make_session_factory(engine)

    @property
    def engine(self) -> AsyncEngine:
        """The engine this store is bound to."""
        return self._engine

    async def get(self) -> KnownMemory | None:
        async with self._sessions() as session:
            row = (await session.scalars(select(MemoryIdentityRow))).one_or_none()
        return None if row is None else KnownMemory(row.memory_id, row.folder_made)

    async def begin(self, memory_id: str) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(delete(MemoryIdentityRow))
            session.add(MemoryIdentityRow(memory_id=memory_id, folder_made=False))

    async def made(self) -> None:
        async with self._sessions() as session, session.begin():
            done = cast(
                "CursorResult[Any]",
                await session.execute(update(MemoryIdentityRow).values(folder_made=True)),
            )
            if done.rowcount == 0:
                raise NotFoundError("memory", "begun")
