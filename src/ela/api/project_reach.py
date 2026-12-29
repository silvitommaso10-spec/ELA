"""Which projects are there for who looks at a page (M14.7, ADR 0084 §9; decision 132).

The user closes a project to their phone, and from then on it **is not there**: in no list, no
question, no picture and no count, and asked for by its id it is what an id of nothing is. The
work of a project is also a task and its children, and they go with it: a home that hid the
project and listed its legs would say that it is there, and when it works.

The Mac sees every project. That is a fact of the request and not of a row: ``LOCAL_ONLY`` is what
the middleware gives a console with both ends of its socket on this machine, and no identity can
be enrolled with it. A console anywhere else is away from the Mac as the phone is, and sees what
the phone sees.

Everything here is composed of what a route answers, as the pages themselves are, and every page of
the two surfaces asks here.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from ela.api.approvals import pending_approvals
from ela.api.deps import ElaDep
from ela.api.projects import every_project, one_project
from ela.api.questions import open_questions
from ela.api.schemas import (
    ApprovalOut,
    FinishedOut,
    PolicyOut,
    ProjectDetail,
    ProjectOut,
    TaskDetail,
    TaskOut,
)
from ela.api.security import Identity
from ela.api.tasks import finished_but, list_tasks, read_task
from ela.domain import PrivacyLevel, ProjectId
from ela.permissions import github_place
from ela.ports import NotFoundError
from ela.tasks.engine import LIVE_STATES

__all__ = [
    "Home",
    "approval_there",
    "approvals_there",
    "asked_there",
    "at_the_mac",
    "live_there",
    "policies_there",
    "project_there",
    "projects_there",
    "question_there",
    "task_there",
    "the_home",
]


@dataclass(frozen=True, slots=True)
class Home:
    """What the first page of a surface is made of, without what is not there for who looks."""

    approvals: tuple[ApprovalOut, ...]
    alive: tuple[TaskOut, ...]
    finished: FinishedOut
    projects: tuple[ProjectOut, ...]


def at_the_mac(identity: Identity) -> bool:
    """Whether who asks is at the machine ELA runs on: the middleware said so, of this request."""
    return identity.privacy is PrivacyLevel.LOCAL_ONLY


def _there(project: ProjectOut, identity: Identity) -> bool:
    return project.phone or at_the_mac(identity)


async def projects_there(ela: ElaDep, identity: Identity) -> tuple[ProjectOut, ...]:
    """The projects there are for who looks, in the order they were born."""
    return tuple(one for one in await every_project(ela) if _there(one, identity))


def _apart(every: tuple[ProjectOut, ...], identity: Identity) -> frozenset[UUID]:
    """The tasks the projects that are not there were born in."""
    return frozenset(one.task for one in every if not _there(one, identity))


def _works_for(task: TaskOut, apart: frozenset[UUID]) -> bool:
    """Whether a task is the one of a project that is not there, or one of its children."""
    return task.id in apart or task.parent_id in apart


async def _alive(ela: ElaDep, apart: frozenset[UUID]) -> tuple[TaskOut, ...]:
    alive = await list_tasks(ela, state=sorted(LIVE_STATES))
    return tuple(one for one in alive if not _works_for(one, apart))


async def live_there(ela: ElaDep, identity: Identity) -> tuple[TaskOut, ...]:
    """The tasks that are alive, without the work of a project that is not there."""
    return await _alive(ela, _apart(await every_project(ela), identity))


async def task_there(ela: ElaDep, identity: Identity, task: UUID) -> TaskDetail:
    """A task, whole: one that works for a project that is not there is not there either."""
    found = await read_task(task, ela)
    if _works_for(found, _apart(await every_project(ela), identity)):
        raise NotFoundError("task", task)
    return found


def _of_the_alive(
    waiting: tuple[ApprovalOut, ...], alive: tuple[TaskOut, ...]
) -> tuple[ApprovalOut, ...]:
    """The permissions asked by these tasks: one of a task that is not there is not there."""
    there = {one.id for one in alive}
    return tuple(one for one in waiting if one.task_id in there)


async def approvals_there(ela: ElaDep, identity: Identity) -> tuple[ApprovalOut, ...]:
    """The permissions that wait for a yes, without those of a project that is not there."""
    return _of_the_alive(await pending_approvals(ela), await live_there(ela, identity))


async def approval_there(ela: ElaDep, identity: Identity, task: UUID | None) -> UUID | None:
    """The permission a task waits for, if it is there for who asks and can still be answered."""
    if task is None:
        return None
    waits = await approvals_there(ela, identity)
    return next((one.id for one in waits if one.task_id == task), None)


async def asked_there(ela: ElaDep, identity: Identity, approval: UUID) -> tuple[ApprovalOut, bool]:
    """A permission that can still be answered, and whether the work of a project asks for it. One
    that is not there for who looks is an id of nothing, and **the projects are read once**: of one
    that was closed between two readings the answer would say that it had been there."""
    waiting = await pending_approvals(ela)
    every = await every_project(ela)
    alive = await _alive(ela, _apart(every, identity))
    found = next((one for one in _of_the_alive(waiting, alive) if one.id == approval), None)
    if found is None:
        raise NotFoundError("approval", str(approval))
    asks = next(one for one in alive if one.id == found.task_id)
    return found, _works_for(asks, frozenset(one.task for one in every))


async def policies_there(
    ela: ElaDep, identity: Identity, policies: tuple[PolicyOut, ...]
) -> tuple[PolicyOut, ...]:
    """The policies, without those of a project that is not there: what one did, and when, says that
    the project is there and when it works (ADR 0084 §9)."""
    apart = {
        github_place(ProjectId(one.id), "", "")["project"]
        for one in await every_project(ela)
        if not _there(one, identity)
    }
    return tuple(one for one in policies if apart.isdisjoint(one.scope))


async def the_home(ela: ElaDep, identity: Identity, limit: int) -> Home:
    """Everything the first page shows: the finished are the last ``limit``, counted without the
    ones that are not there."""
    waiting = await pending_approvals(ela)
    every = await every_project(ela)
    apart = _apart(every, identity)
    alive = await _alive(ela, apart)
    return Home(
        approvals=_of_the_alive(waiting, alive),
        alive=alive,
        finished=await finished_but(ela, limit=limit, apart=apart),
        projects=tuple(one for one in every if _there(one, identity)),
    )


async def project_there(ela: ElaDep, identity: Identity, project: UUID) -> ProjectDetail:
    """A project, whole, or what an id of nothing gets. Whether it is there is asked first: of one
    that cannot be read nothing else can be said, and saying that would say that it is there."""
    if not at_the_mac(identity) and all(
        one.id != project for one in await projects_there(ela, identity)
    ):
        raise NotFoundError("project", project)
    return await one_project(project, ela)


async def question_there(ela: ElaDep, identity: Identity, question: UUID) -> None:
    """Refuse the answer to a question that is not there for who looks: of a project that is not,
    or that waits no more. At the Mac the answer itself says which."""
    if at_the_mac(identity):
        return
    there = {one.id for one in await projects_there(ela, identity)}
    if not any(
        one.id == question and one.project_id in there
        for one in (await open_questions(ela)).questions
    ):
        raise NotFoundError("question", question)
