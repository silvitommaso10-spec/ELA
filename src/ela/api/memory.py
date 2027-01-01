"""The memory: what ELA remembers of the user, and what they do of it (M15.4, ADR 0087 §8).

Every device asks here, and nobody keeps a copy: that is why each knows the same thing at the same
time. The words searched and the phrase corrected travel **in a body**, never in an address, which
a log writes down. Nothing here writes a word anywhere: not in the audit, not in the database, not
in a log — the files are the only place, and only :mod:`ela.memory` writes them.

**What is only for who is at the machine is said by the socket** (:func:`~ela.api.security.
from_this_machine`) and not by the level of who asks: the Core's token, the one of the command
line, has none (decision 57b, b).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Path, Request

from ela.api import memory_words
from ela.api.deps import ElaDep
from ela.api.errors import ApiError
from ela.api.schemas import (
    MemoryAbsentIn,
    MemoryAbsentOut,
    MemoryCorrectIn,
    MemoryFolderOut,
    MemoryForgetIn,
    MemoryForgottenOut,
    MemoryFoundOut,
    MemoryItemOut,
    MemoryOneOut,
    MemoryOut,
    MemoryPlaceOut,
    MemorySearchIn,
    MemoryShownOut,
    MemoryTopicOut,
    MemoryTopicPage,
    MemoryWhereOut,
)
from ela.api.security import from_this_machine
from ela.memory import Forgotten, Found, Item, MemoryRefused, Refusal, Shown, TopicSeen
from ela.ports import NotFoundError

__all__ = [
    "MemoryNotLocalError",
    "answer_the_absent",
    "correct",
    "forget",
    "one_memory",
    "open_the_folder",
    "router",
    "search",
    "start_over",
    "the_memory",
    "topic_page",
]

router = APIRouter(tags=["memory"])

MemoryId = Annotated[str, Path(max_length=64)]


class MemoryNotLocalError(ApiError):
    """The folder, asked from anywhere but the machine it is on."""

    def __init__(self) -> None:
        super().__init__(memory_words.AT_THE_MAC)


@contextmanager
def _asked(identifier: str) -> Iterator[None]:
    """An id of nothing is what it is on every other route, also where there is no memory yet."""
    try:
        yield
    except MemoryRefused as refused:
        if refused.code in (Refusal.UNKNOWN, Refusal.NOT_YET):
            raise NotFoundError("memory", identifier) from refused
        raise


def _only_here(request: Request) -> None:
    if not from_this_machine(request):
        raise MemoryNotLocalError


# What there is ----------------------------------------------------------------------------------


@router.get("/memory")
async def the_memory(ela: ElaDep) -> MemoryOut:
    """The memory from above; and, where it is not open or ELA only reads it, why."""
    found = await ela.memory.overview()
    standing, why = ela.memory.standing, ela.memory.why
    if found is None:
        return MemoryOut(standing=standing, why=why, one_place=memory_words.ONE_PLACE)
    if why is None and found.refuses is not None:
        why = str(MemoryRefused(found.refuses))
    return MemoryOut(
        standing=standing,
        why=why,
        one_place=memory_words.ONE_PLACE,
        writes=found.writes,
        topics=tuple(_topic(one, found.counts.get(one.id, 0)) for one in found.topics),
        total=found.total,
        fresh=found.fresh,
        by_file=found.by_file,
        strange=tuple(_shown(one) for one in found.strange),
        stopped=tuple(_shown(one) for one in found.stopped),
        absent=tuple(
            MemoryAbsentOut(
                id=one.id,
                phrase=one.phrase,
                asks=one.asks,
                forgets_at=one.forgets_at,
                named=one.named,
            )
            for one in found.absent
        ),
        elsewhere=tuple(MemoryPlaceOut(id=one.id, file=one.file) for one in found.elsewhere),
        waiting=found.waiting,
        lost=found.lost,
        thrown=found.thrown,
        kept_out=found.kept_out,
    )


@router.get("/memory/topics/{topic}")
async def topic_page(topic: MemoryId, ela: ElaDep) -> MemoryTopicPage:
    """What is in one file."""
    with _asked(topic):
        seen, items = await ela.memory.topic(topic)
    return MemoryTopicPage(topic=_topic(seen, len(items)), items=tuple(map(_item, items)))


@router.get("/memory/items/{memory}")
async def one_memory(memory: MemoryId, ela: ElaDep) -> MemoryOneOut:
    """One memory, and the others with its words: what a person looks at before they forget it."""
    with _asked(memory):
        found = await ela.memory.one(memory)
    return MemoryOneOut(
        **dict(_item(found.item)),
        seen=found.seen,
        others=_found(found.others),
        named=found.named,
        writes=found.writes,
    )


@router.post("/memory/search")
async def search(body: MemorySearchIn, ela: ElaDep) -> MemoryFoundOut:
    """What has one of the words; the archive only when it is asked."""
    return _found(await ela.memory.search(body.words, archive=body.archive))


# The gestures -----------------------------------------------------------------------------------


@router.post("/memory/items/{memory}/correct")
async def correct(memory: MemoryId, body: MemoryCorrectIn, ela: ElaDep) -> MemoryOneOut:
    """The person says it now, in these words."""
    with _asked(memory):
        await ela.memory.correct(memory, body.phrase, seen=body.seen)
    return await one_memory(memory, ela)


@router.post("/memory/items/{memory}/forget")
async def forget(memory: MemoryId, body: MemoryForgetIn, ela: ElaDep) -> MemoryForgottenOut:
    with _asked(memory):
        return _forgotten(await ela.memory.forget(memory, seen=body.seen))


@router.post("/memory/absent")
async def answer_the_absent(body: MemoryAbsentIn, ela: ElaDep) -> MemoryForgottenOut:
    """What was shown as missing from the files: taken away on purpose, or by mistake."""
    if body.do == memory_words.FORGET:
        return _forgotten(await ela.memory.forget_absent(body.ids))
    await ela.memory.put_back_absent(body.ids)
    return MemoryForgottenOut(left_in=())


@router.post("/memory/open")
async def open_the_folder(request: Request, ela: ElaDep) -> MemoryFolderOut:
    """Show the folder on the screen of this machine; the first time, make it."""
    _only_here(request)
    return MemoryFolderOut(folder=str(await ela.memory.open()))


@router.post("/memory/anew")
async def start_over(request: Request, ela: ElaDep) -> MemoryFolderOut:
    """A new memory, where the folder of the old one is not there any more."""
    _only_here(request)
    return MemoryFolderOut(folder=str(await ela.memory.start_over()))


# On the wire ------------------------------------------------------------------------------------


def _topic(topic: TopicSeen, total: int) -> MemoryTopicOut:
    return MemoryTopicOut(id=topic.id, name=topic.name, file=topic.file, total=total)


def _shown(one: Shown) -> MemoryShownOut:
    return MemoryShownOut(file=one.file, line=one.line, why=one.why, id=one.id)


def _item(one: Item) -> MemoryItemOut:
    memory = one.memory
    return MemoryItemOut(
        id=memory.id,
        phrase=memory.phrase,
        source=memory_words.source_said(memory),
        quote=memory.quote,
        sure=memory.sure.value,
        day=memory.day,
        lasts=memory_words.lasts_said(memory.lasts),
        delicate=memory.delicate,
        by_file=one.by_file,
        archived=one.archived,
        topic=MemoryWhereOut(id=one.topic, name=one.name, file=one.file),
    )


def _found(found: Found) -> MemoryFoundOut:
    return MemoryFoundOut(
        items=tuple(map(_item, found.items)), more=found.more, more_archived=found.more_archived
    )


def _forgotten(done: Forgotten) -> MemoryForgottenOut:
    return MemoryForgottenOut(left_in=done.left_in, thrown=done.thrown)
