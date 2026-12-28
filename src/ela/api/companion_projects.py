"""The projects on the phone (M14.7, ADR 0084 §9; decision 132): see, answer, stop, and say of a
notice how it was.

A project the user closed to their phone is not there: every page asks :mod:`ela.api.project_reach`
first, and what is not there gets what an id of nothing gets. What only the Mac can give — to begin
one, the model, the yes to the goal and the roadmap, a change, going on, closing — has no route
here and no button, and the page says so.

Like the other pages of the phone it is composed from what a route function returns (architecture
rule 55), with the parts and the words the Command Center uses (:mod:`ela.api.project_parts`).
"""

from __future__ import annotations

from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from ela.api import pages, project_words
from ela.api import project_parts as parts
from ela.api.companion import HERE, WHERE, form
from ela.api.deps import ElaDep, IdentityDep
from ela.api.project_reach import approval_there, project_there, projects_there, question_there
from ela.api.projects import changes, say_of_a_notice, stop, the_picture
from ela.api.questions import answer
from ela.api.schemas import ProjectDetail
from ela.api.security import Identity
from ela.executive.moves import Needed
from ela.executive.standing import State

__all__ = ["router"]

router = APIRouter(prefix="/companion", tags=["companion"])

ONLY_THE_MAC_GIVES: Final = frozenset({Needed.MODEL, Needed.YES, Needed.RESUME})
"""What a project may need that is not given from here."""


@router.get("/projects")
async def projects_view(ela: ElaDep, identity: IdentityDep) -> Response:
    """The projects there are for this phone, the last born first."""
    found = tuple(reversed(await projects_there(ela, identity)))
    return pages.page(
        HERE,
        "projects",
        sheets=WHERE,
        rows=parts.rows(HERE, found)
        if found
        else pages.fragment(HERE, "empty", text=project_words.NO_PROJECTS),
    )


@router.get("/project")
async def project_view(
    ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]
) -> Response:
    """One project: its word and what it does now, what it asks, its goal and its stages."""
    found = await project_there(ela, identity, id)
    from_the_mac = pages.fragment(HERE, "notice", text=project_words.AT_THE_MAC)
    needs_the_mac = found.needs in ONLY_THE_MAC_GIVES
    return pages.page(
        HERE,
        "project",
        sheets=WHERE,
        pictures=parts.has_pictures(found),
        **parts.whole(HERE, found),
        bell=parts.bell(HERE, found),
        next=from_the_mac if needs_the_mac else await _to_the_question(ela, identity, found),
        work=pages.fragment(HERE, "project-work", id=found.id) if found.roadmap else parts.NOTHING,
        stop=_stop(found),
        after=parts.NOTHING if needs_the_mac else from_the_mac,
    )


async def _to_the_question(ela: ElaDep, identity: Identity, found: ProjectDetail) -> pages.Markup:
    """The way to what would go to GitHub, if it still waits: that page says whether it is answered
    from here."""
    asked = None if found.github is None else found.github.asks
    waits = await approval_there(ela, identity, asked)
    if waits is None:
        return parts.NOTHING
    return pages.fragment(HERE, "project-to-approval", id=waits)


def _stop(found: ProjectDetail) -> pages.Markup:
    if found.state in (State.STOPPED, State.CLOSED):
        return parts.NOTHING
    return pages.fragment(HERE, "project-stop", id=found.id)


@router.post("/project/answer")
async def project_answer(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The answer, by the gesture that was made, and what ELA took it for."""
    question, said = project_words.answer_in(form(await request.body()))
    await question_there(ela, identity, question)
    given = await answer(question, said, ela, identity)
    return pages.page(
        HERE,
        "project-answered",
        sheets=WHERE,
        taken=project_words.answered(given),
        id=given.project_id,
    )


@router.get("/project/picture")
async def project_picture(
    ela: ElaDep,
    identity: IdentityDep,
    id: Annotated[UUID, Query()],
    picture: Annotated[str, Query()] = "",
) -> Response:
    """One picture of a project: of one that is not there for who asks, neither is its picture."""
    project = await project_there(ela, identity, id)
    return pages.picture(await the_picture(project.id, picture, ela))


@router.get("/project/diff")
async def project_diff(
    ela: ElaDep,
    identity: IdentityDep,
    id: Annotated[UUID, Query()],
    whole: Annotated[bool, Query()] = False,
) -> Response:
    """What changed, file by file: in the stage of now, or up to the last work that passed."""
    project = await project_there(ela, identity, id)
    found = await changes(project.id, ela, whole)
    return pages.page(
        HERE, "project-diff", sheets=WHERE, **parts.changed(HERE, found, whole), id=project.id
    )


@router.post("/project/notice")
async def project_notice(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """What the user says of a notice, with one touch: that it could wait, or that it should have
    rung, or nothing any more."""
    fields = form(await request.body())
    found = await project_there(ela, identity, UUID(fields.get("id", "")))
    said = await say_of_a_notice(found.id, parts.word_in(fields), ela, identity)
    return RedirectResponse(f"/companion/project?id={said.id}", status_code=303)


@router.post("/project/stop")
async def project_stop(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Stop the work of a project: it takes away, and what is in a commit stays."""
    asked = UUID(form(await request.body()).get("id", ""))
    found = await project_there(ela, identity, asked)
    stopped = await stop(found.id, ela, identity)
    return RedirectResponse(f"/companion/project?id={stopped.id}", status_code=303)
