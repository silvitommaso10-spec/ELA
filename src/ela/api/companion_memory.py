"""The memory on the phone (M15.4, ADR 0087 §8): the same one the console shows, whole, and the same
gestures (T7). **The folder has no route here and no button**: it is on the Mac, and the page says
so.

Composed from what a route function returns (architecture rule 55), with the parts and the words of
the Command Center.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from ela.api import memory_parts as parts
from ela.api import memory_words, pages
from ela.api.companion import HERE, WHERE, form
from ela.api.deps import ElaDep
from ela.api.memory import (
    answer_the_absent,
    correct,
    forget,
    one_memory,
    search,
    the_memory,
    topic_page,
)

__all__ = ["router"]

router = APIRouter(prefix="/companion", tags=["companion"])


def _to(address: str) -> Response:
    return RedirectResponse(address, status_code=303)


async def _fields(request: Request) -> dict[str, str]:
    return form(await request.body())


@router.get("/memory")
async def memory_view(ela: ElaDep) -> Response:
    found = await the_memory(ela)
    return pages.page(
        HERE,
        "memory",
        sheets=WHERE,
        **parts.whole(HERE, found),
        folder=pages.fragment(HERE, "notice", text=memory_words.AT_THE_MAC),
    )


@router.get("/memory/topic")
async def memory_topic(ela: ElaDep, id: Annotated[str, Query()]) -> Response:
    found = await topic_page(id, ela)
    return pages.page(HERE, "memory-topic", sheets=WHERE, **parts.of_a_topic(HERE, found))


@router.post("/memory/search")
async def memory_search(request: Request, ela: ElaDep) -> Response:
    asked = parts.searching(await _fields(request))
    found = await search(asked, ela)
    return pages.page(
        HERE, "memory-found", sheets=WHERE, **parts.found_by(HERE, asked.words, found)
    )


@router.get("/memory/one")
async def memory_one(ela: ElaDep, id: Annotated[str, Query()]) -> Response:
    found = await one_memory(id, ela)
    return pages.page(HERE, "memory-one", sheets=WHERE, **parts.one(HERE, found))


@router.post("/memory/correct")
async def memory_correct(request: Request, ela: ElaDep) -> Response:
    fields = await _fields(request)
    done = await correct(fields.get("id", ""), parts.correcting(fields), ela)
    return _to(f"/companion/memory/one?id={done.id}")


@router.post("/memory/forget")
async def memory_forget(request: Request, ela: ElaDep) -> Response:
    fields = await _fields(request)
    return _done((await forget(fields.get("id", ""), parts.forgetting(fields), ela)).left_in)


@router.post("/memory/back")
async def memory_back(request: Request, ela: ElaDep) -> Response:
    asked = parts.answering(await _fields(request))
    return _done((await answer_the_absent(asked, ela)).left_in)


def _done(left: tuple[str, ...]) -> Response:
    if not left:
        return _to("/companion/memory")
    return pages.page(HERE, "memory-left", sheets=WHERE, files=parts.left_behind(HERE, left))
