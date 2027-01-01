"""``TaskRepository`` on SQLAlchemy (port in :mod:`ela.ports`, spec §14, §15; ADR 0006).

One transaction per call. Port errors come from the database, not from a check-then-act:
``AlreadyExistsError`` from the UNIQUE constraint on ``id``, ``NotFoundError`` from an empty
read or a zero row count. The two places with two possible errors — a parent in ``add``/``save``
and the task of ``append_event`` — check the referenced task first, inside the same transaction,
so that a foreign-key failure is never mistaken for a duplicate.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from ela.domain import Task, TaskEvent, TaskEventType, TaskId, TaskPlan, TaskState
from ela.infrastructure.persistence.engine import make_session_factory
from ela.infrastructure.persistence.mappers import (
    event_to_row,
    plan_to_row,
    row_to_event,
    row_to_plan,
    row_to_task,
    task_to_row,
    task_values,
)
from ela.infrastructure.persistence.orm import TaskEventRow, TaskPlanRow, TaskRow
from ela.ports import AlreadyExistsError, NotFoundError, check_limit

__all__ = ["SqlTaskRepository"]

TASK = "task"
TASK_EVENT = "task event"
TASK_PLAN = "task plan"


async def _exists(session: AsyncSession, task_id: TaskId) -> bool:
    return await session.scalar(select(TaskRow.seq).where(TaskRow.id == task_id)) is not None


async def _require_task(session: AsyncSession, task_id: TaskId) -> None:
    if not await _exists(session, task_id):
        raise NotFoundError(TASK, task_id)


async def _require_parent(session: AsyncSession, task: Task) -> None:
    if task.parent_id is not None:
        await _require_task(session, task.parent_id)


def _apart_from(tasks: frozenset[TaskId]) -> tuple[ColumnElement[bool], ...]:
    """Neither these tasks nor their children (M14.7, ADR 0084 §9); nothing to add for none."""
    if not tasks:
        return ()
    child_of_none = or_(TaskRow.parent_id.is_(None), TaskRow.parent_id.not_in(tasks))
    return TaskRow.id.not_in(tasks), child_of_none


def _and_errands(errands: bool) -> tuple[ColumnElement[bool], ...]:
    """Without the tasks ELA gave itself, unless they are wanted (M15.4, ADR 0088 §1)."""
    return () if errands else (TaskRow.errand.is_(None),)


class SqlTaskRepository:
    """Port ``TaskRepository`` on ``tasks``, ``task_events`` and ``task_plans``.

    One transaction per call, errors from the constraints (module docstring).
    """

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessions = make_session_factory(engine)

    @property
    def engine(self) -> AsyncEngine:
        """The engine this repository is bound to."""
        return self._engine

    async def add(self, task: Task) -> None:
        async with self._sessions() as session, session.begin():
            await _require_parent(session, task)
            session.add(task_to_row(task))
            try:
                await session.flush()
            except IntegrityError:
                raise AlreadyExistsError(TASK, task.id) from None

    async def save(self, task: Task) -> None:
        async with self._sessions() as session, session.begin():
            await _require_parent(session, task)
            values: dict[str, Any] = task_values(task)
            result = await session.execute(
                update(TaskRow).where(TaskRow.id == task.id).values(**values)
            )
            if cast(CursorResult[Any], result).rowcount == 0:
                raise NotFoundError(TASK, task.id)

    async def get(self, task_id: TaskId) -> Task:
        async with self._sessions() as session:
            row = await session.scalar(select(TaskRow).where(TaskRow.id == task_id))
            if row is None:
                raise NotFoundError(TASK, task_id)
            return row_to_task(row)

    async def tasks(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState] | None = None,
        limit: int | None = None,
    ) -> tuple[Task, ...]:
        check_limit(limit)
        if states is not None and not states:
            return ()
        query = select(TaskRow).where(*_and_errands(errands)).order_by(TaskRow.seq)
        if states is not None:
            query = query.where(TaskRow.state.in_([state.value for state in states]))
        if limit is not None:
            query = query.limit(limit)
        async with self._sessions() as session:
            rows = await session.scalars(query)
            return tuple(row_to_task(row) for row in rows)

    async def count(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState] | None = None,
        apart: frozenset[TaskId] = frozenset(),
    ) -> Mapping[TaskState, int]:
        """``GROUP BY state``: the database counts, and no row travels (M8.3, ADR 0025 §2).

        A state with no task produces no group, which is exactly the contract — one entry per
        state that has at least one task — so nothing has to be filtered out afterwards.
        """
        if states is not None and not states:
            return {}
        query = select(TaskRow.state, func.count()).group_by(TaskRow.state)
        if states is not None:
            query = query.where(TaskRow.state.in_([state.value for state in states]))
        query = query.where(*_and_errands(errands), *_apart_from(apart))
        async with self._sessions() as session:
            rows = await session.execute(query)
            return {TaskState(state): total for state, total in rows.all()}

    async def finished(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState],
        limit: int,
        apart: frozenset[TaskId] = frozenset(),
    ) -> tuple[Task, ...]:
        """``ORDER BY finished_at DESC NULLS LAST, seq DESC``: the database sorts (M17.2b).

        SQLite already puts ``NULL`` last in a descending order; the query says it anyway, because
        «a task without an hour is at the bottom and not missing» is the contract and not an
        accident of one engine. The hours are stored at a fixed width, so the order of the text is
        the order of the time.
        """
        check_limit(limit)
        if not states:
            return ()
        query = (
            select(TaskRow)
            .where(
                TaskRow.state.in_([state.value for state in states]),
                *_and_errands(errands),
                *_apart_from(apart),
            )
            .order_by(TaskRow.finished_at.desc().nulls_last(), TaskRow.seq.desc())
            .limit(limit)
        )
        async with self._sessions() as session:
            rows = await session.scalars(query)
            return tuple(row_to_task(row) for row in rows)

    async def due(
        self,
        *,
        errands: bool,
        states: frozenset[TaskState] | None = None,
        limit: int | None = None,
    ) -> tuple[Task, ...]:
        """``WHERE deadline IS NOT NULL ORDER BY deadline, seq``: the database sorts (M10.4).

        ``seq`` breaks ties so two tasks due at the same instant come back in a stable order,
        and the ``IS NOT NULL`` is the contract and not an optimisation: a task with no deadline
        is not a late one.
        """
        check_limit(limit)
        if states is not None and not states:
            return ()
        query = (
            select(TaskRow)
            .where(TaskRow.deadline.is_not(None), *_and_errands(errands))
            .order_by(TaskRow.deadline, TaskRow.seq)
        )
        if states is not None:
            query = query.where(TaskRow.state.in_([state.value for state in states]))
        if limit is not None:
            query = query.limit(limit)
        async with self._sessions() as session:
            rows = await session.scalars(query)
            return tuple(row_to_task(row) for row in rows)

    async def due_count(self, *, errands: bool, states: frozenset[TaskState] | None = None) -> int:
        """``COUNT(*)`` over the same filter as ``due``: no row travels (M10.4)."""
        if states is not None and not states:
            return 0
        query = (
            select(func.count())
            .select_from(TaskRow)
            .where(TaskRow.deadline.is_not(None), *_and_errands(errands))
        )
        if states is not None:
            query = query.where(TaskRow.state.in_([state.value for state in states]))
        async with self._sessions() as session:
            return int(await session.scalar(query) or 0)

    async def left_running(
        self, *, states: frozenset[TaskState], moves: frozenset[TaskEventType]
    ) -> tuple[TaskId, ...]:
        """Two ``EXISTS``: a start, and no later event of the same step. The index on the task of
        an event is what makes it a question about each task and not about the whole trail. On
        aliases of the table, from SQLAlchemy's core (rule 8)."""
        started = TaskEventRow.__table__.alias("started")
        later = TaskEventRow.__table__.alias("later")
        moved = exists().where(
            later.c.task_id == started.c.task_id,
            later.c.step_id == started.c.step_id,
            later.c.seq > started.c.seq,
            later.c.event_type.in_([move.value for move in moves]),
        )
        running = exists().where(
            started.c.task_id == TaskRow.id,
            started.c.event_type == TaskEventType.STEP_STARTED.value,
            ~moved,
        )
        query = (
            select(TaskRow.id)
            .where(TaskRow.state.in_([state.value for state in states]), running)
            .order_by(TaskRow.seq)
        )
        async with self._sessions() as session:
            return tuple(TaskId(found) for found in await session.scalars(query))

    async def append_event(self, event: TaskEvent) -> None:
        async with self._sessions() as session, session.begin():
            await _require_task(session, event.task_id)
            session.add(event_to_row(event))
            try:
                await session.flush()
            except IntegrityError:
                raise AlreadyExistsError(TASK_EVENT, event.id) from None

    async def events(self, task_id: TaskId) -> tuple[TaskEvent, ...]:
        async with self._sessions() as session:
            await _require_task(session, task_id)
            query = (
                select(TaskEventRow)
                .where(TaskEventRow.task_id == task_id)
                .order_by(TaskEventRow.seq)
            )
            rows = await session.scalars(query)
            return tuple(row_to_event(row) for row in rows)

    async def add_plan(self, plan: TaskPlan) -> None:
        async with self._sessions() as session, session.begin():
            await _require_task(session, plan.task_id)
            session.add(plan_to_row(plan))
            try:
                await session.flush()
            except IntegrityError:
                # UNIQUE on ``id`` or on ``task_id``: either way the plan is already there.
                raise AlreadyExistsError(TASK_PLAN, plan.id) from None

    async def plan(self, task_id: TaskId) -> TaskPlan:
        async with self._sessions() as session:
            await _require_task(session, task_id)
            row = await session.scalar(select(TaskPlanRow).where(TaskPlanRow.task_id == task_id))
            if row is None:
                raise NotFoundError(TASK_PLAN, task_id)
            return row_to_plan(row)
