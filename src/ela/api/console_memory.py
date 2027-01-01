"""The memory in the Command Center (M15.4, ADR 0087 §8): the eighth view of
:mod:`ela.api.console`, in a module of its own.

A page like the others, composed of what the routes of the memory answer (architecture rule 55).
Everything a memory is can be seen, looked for, corrected and forgotten from every console; **the
folder is opened from the Mac alone**, which the socket says, and elsewhere there is no button.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from ela.api import memory_parts as parts
from ela.api import memory_words, pages
from ela.api.companion import form
from ela.api.console import HERE, WHERE, the_nav
from ela.api.deps import ElaDep
from ela.api.memory import (
    answer_the_absent,
    correct,
    forget,
    one_memory,
    open_the_folder,
    search,
    start_over,
    the_memory,
    topic_page,
)
from ela.api.project_parts import NOTHING
from ela.api.security import from_this_machine
from ela.memory import Standing

__all__ = ["router"]

router = APIRouter(prefix="/console", tags=["console"])


def _to(address: str) -> Response:
    return RedirectResponse(address, status_code=303)


async def _fields(request: Request) -> dict[str, str]:
    return form(await request.body())


@router.get("/memory")
async def memory_view(request: Request, ela: ElaDep) -> Response:
    """What ELA remembers, in numbers; what waits for the person; the topics."""
    found = await the_memory(ela)
    return pages.page(
        HERE,
        "memory",
        sheets=WHERE,
        nav=the_nav(),
        **parts.whole(HERE, found),
        folder=_folder(found.standing)
        if from_this_machine(request)
        else pages.fragment(HERE, "notice", text=memory_words.AT_THE_MAC),
    )


def _folder(standing: Standing) -> pages.Markup:
    """What there is to do of the folder, for who is at the machine it is on."""
    if standing in (Standing.OPEN, Standing.NOT_YET):
        return pages.fragment(HERE, "memory-open", change=memory_words.WHOSE_CHANGE)
    if standing is Standing.GONE:
        return pages.fragment(HERE, "memory-start-over")
    return NOTHING


@router.get("/memory/topic")
async def memory_topic(ela: ElaDep, id: Annotated[str, Query()]) -> Response:
    found = await topic_page(id, ela)
    return pages.page(
        HERE, "memory-topic", sheets=WHERE, nav=the_nav(), **parts.of_a_topic(HERE, found)
    )


@router.post("/memory/search")
async def memory_search(request: Request, ela: ElaDep) -> Response:
    """The words are in the body of a form: a history keeps the addresses of the pages."""
    asked = parts.searching(await _fields(request))
    found = await search(asked, ela)
    return pages.page(
        HERE,
        "memory-found",
        sheets=WHERE,
        nav=the_nav(),
        **parts.found_by(HERE, asked.words, found),
    )


@router.get("/memory/one")
async def memory_one(ela: ElaDep, id: Annotated[str, Query()]) -> Response:
    found = await one_memory(id, ela)
    return pages.page(HERE, "memory-one", sheets=WHERE, nav=the_nav(), **parts.one(HERE, found))


@router.post("/memory/correct")
async def memory_correct(request: Request, ela: ElaDep) -> Response:
    fields = await _fields(request)
    done = await correct(fields.get("id", ""), parts.correcting(fields), ela)
    return _to(f"/console/memory/one?id={done.id}")


@router.post("/memory/forget")
async def memory_forget(request: Request, ela: ElaDep) -> Response:
    fields = await _fields(request)
    return _done((await forget(fields.get("id", ""), parts.forgetting(fields), ela)).left_in)


@router.post("/memory/back")
async def memory_back(request: Request, ela: ElaDep) -> Response:
    """What is missing: put back, or forgotten."""
    asked = parts.answering(await _fields(request))
    return _done((await answer_the_absent(asked, ela)).left_in)


def _done(left: tuple[str, ...]) -> Response:
    """Back to the memory; or, where a file ELA does not read still has the block, which."""
    if not left:
        return _to("/console/memory")
    return pages.page(
        HERE,
        "memory-left",
        sheets=WHERE,
        nav=the_nav(),
        files=parts.left_behind(HERE, left),
    )


@router.post("/memory/open")
async def memory_open(request: Request, ela: ElaDep) -> Response:
    await open_the_folder(request, ela)
    return _to("/console/memory")


@router.post("/memory/anew")
async def memory_start_over(request: Request, ela: ElaDep) -> Response:
    await start_over(request, ela)
    return _to("/console/memory")
