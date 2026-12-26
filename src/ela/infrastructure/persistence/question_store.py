"""``QuestionStore`` on SQLAlchemy (port in :mod:`ela.ports`; M14.7, ADR 0083 §9).

A question is inserted open and answered once. ``record_answer`` is a single conditional ``UPDATE``
— ``SET answer, answered_at, answered_by WHERE id = :id AND answer IS NULL`` — that SQLite runs
under its write lock, so of two answers at once one is kept (the shape of ``respond``, ADR 0015).
There is no clock in the condition: a question never expires.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from ela.domain import ProjectId, Question, QuestionId
from ela.infrastructure.persistence.engine import make_session_factory
from ela.infrastructure.persistence.mappers import question_to_row, row_to_question
from ela.infrastructure.persistence.orm import QuestionRow
from ela.ports import AlreadyExistsError, NotFoundError, QuestionAlreadyAnsweredError

__all__ = ["SqlQuestionStore"]

QUESTION = "question"


class SqlQuestionStore:
    """The questions of the sessions and their answers in ``questions`` (port
    ``QuestionStore``)."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessions = make_session_factory(engine)

    @property
    def engine(self) -> AsyncEngine:
        """The engine this store is bound to."""
        return self._engine

    async def add(self, question: Question) -> None:
        if question.answer is not None:
            raise ValueError("a question is added without an answer")
        async with self._sessions() as session, session.begin():
            session.add(question_to_row(question))
            try:
                await session.flush()
            except IntegrityError:
                raise AlreadyExistsError(QUESTION, question.id) from None

    async def get(self, question_id: QuestionId) -> Question:
        found = await self._where(QuestionRow.id == question_id)
        if not found:
            raise NotFoundError(QUESTION, question_id)
        return found[0]

    async def open(self) -> tuple[Question, ...]:
        return await self._where(QuestionRow.answer.is_(None))

    async def of_project(self, project_id: ProjectId) -> tuple[Question, ...]:
        return await self._where(QuestionRow.project_id == project_id)

    async def of_session(self, session_id: str) -> tuple[Question, ...]:
        return await self._where(QuestionRow.session_id == session_id)

    async def unheard(self) -> tuple[Question, ...]:
        return await self._where(QuestionRow.answer.is_not(None), QuestionRow.heard_at.is_(None))

    async def record_answer(
        self, question_id: QuestionId, *, answer: str, answered_by: str, now: datetime
    ) -> Question:
        """One conditional ``UPDATE``; if it touches no row, one read names the error."""
        async with self._sessions() as session, session.begin():
            result = await session.execute(
                update(QuestionRow)
                .where(QuestionRow.id == question_id, QuestionRow.answer.is_(None))
                .values(answer=answer, answered_by=answered_by, answered_at=now)
            )
            row = await session.scalar(select(QuestionRow).where(QuestionRow.id == question_id))
            if row is None:
                raise NotFoundError(QUESTION, question_id)
            if cast(CursorResult[Any], result).rowcount == 0:
                raise QuestionAlreadyAnsweredError(question_id)
            return row_to_question(row)

    async def mark_heard(self, heard: Collection[QuestionId], *, now: datetime) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(
                update(QuestionRow)
                .where(
                    QuestionRow.id.in_(heard),
                    QuestionRow.answer.is_not(None),
                    QuestionRow.heard_at.is_(None),
                )
                .values(heard_at=now)
            )

    async def _where(self, *conditions: ColumnElement[bool]) -> tuple[Question, ...]:
        query = select(QuestionRow).where(*conditions).order_by(QuestionRow.seq)
        async with self._sessions() as session:
            return tuple(row_to_question(row) for row in await session.scalars(query))
