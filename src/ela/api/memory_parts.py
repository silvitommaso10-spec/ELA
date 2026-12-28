"""The parts of the pages of the memory that the two surfaces share (M15.4, ADR 0087 §8).

The console and the phone show the same memory, whole (T7), and do the same of it: that is here,
once, and each surface keeps its own templates, with its own addresses in them. Every function
takes the surface and what a route answered; nothing here is given ELA, and nothing serves a page.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Any, Final

from ela.api import memory_words, pages
from ela.api.project_parts import NOTHING, pair, theirs
from ela.api.schemas import (
    MemoryAbsentIn,
    MemoryCorrectIn,
    MemoryForgetIn,
    MemoryItemOut,
    MemoryOneOut,
    MemoryOut,
    MemorySearchIn,
    MemoryShownOut,
    MemoryTopicPage,
)
from ela.domain import visible

__all__ = [
    "answering",
    "correcting",
    "forgetting",
    "found_by",
    "left_behind",
    "of_a_topic",
    "one",
    "rows",
    "searching",
    "whole",
]

YES: Final = "yes"


def rows(here: str, items: Iterable[MemoryItemOut], none: str) -> pages.Markup:
    """Memories in a list, each the way to its page; ``none`` where there is not one."""
    said = [
        pages.fragment(
            here,
            "row-memory",
            id=one.id,
            phrase=visible(one.phrase, lines=False),
            told=visible(memory_words.told_said(one), lines=False),
        )
        for one in items
    ]
    return pages.joined(said) if said else pages.fragment(here, "empty", text=none)


def whole(here: str, found: MemoryOut) -> Mapping[str, Any]:
    """What the first page says on both surfaces: what there is, in numbers, what waits for the
    person, what ELA does not use, and the topics."""
    return MappingProxyType(
        {
            "title": memory_words.STANDS[found.standing],
            "why": NOTHING
            if found.why is None
            else pages.fragment(here, "notice", text=_sentence(found.why)),
            "counts": pages.joined(pair(here, *one) for one in memory_words.counts(found)),
            "one_place": found.one_place,
            "absent": _absent(here, found),
            "unused": _unused(here, found),
            "topics": pages.joined(
                pages.fragment(
                    here,
                    "row-topic",
                    id=one.id,
                    name=visible(one.name, lines=False),
                    total=one.total,
                )
                for one in found.topics
            )
            if found.topics
            else pages.fragment(here, "empty", text=memory_words.NOTHING_HERE),
        }
    )


def _sentence(said: str) -> str:
    return f"{said[:1].upper()}{said[1:]}."


def _absent(here: str, found: MemoryOut) -> pages.Markup:
    """What is missing from the files, with the two answers. Nothing for none."""
    if not found.absent:
        return NOTHING
    return pages.fragment(
        here,
        "memory-absent",
        ids=" ".join(one.id for one in found.absent),
        until=memory_words.waits_until(found.absent),
        phrases=theirs(
            here,
            "Che cosa manca",
            "\n".join(one.phrase or memory_words.NO_WORDS for one in found.absent),
        ),
    )


def _unused(here: str, found: MemoryOut) -> pages.Markup:
    """The places ELA does not use, by file and by line: the words stay in the file."""
    places = [_place(here, one) for one in (*found.strange, *found.stopped)]
    places += [
        pages.fragment(
            here,
            "project-line",
            text=visible(memory_words.elsewhere_said(one), lines=False),
        )
        for one in found.elsewhere
    ]
    if not places:
        return NOTHING
    return pages.fragment(here, "memory-unused", places=pages.joined(places))


def _place(here: str, one: MemoryShownOut) -> pages.Markup:
    said = visible(memory_words.shown_said(one), lines=False)
    if one.id is None:
        return pages.fragment(here, "project-line", text=said)
    return pages.fragment(here, "memory-lost", text=said, id=one.id)


def of_a_topic(here: str, found: MemoryTopicPage) -> Mapping[str, Any]:
    return MappingProxyType(
        {
            "name": visible(found.topic.name, lines=False),
            "file": visible(found.topic.file, lines=False),
            "rows": rows(here, found.items, memory_words.NOTHING_HERE),
        }
    )


def found_by(here: str, words: str, items: Iterable[MemoryItemOut]) -> Mapping[str, Any]:
    return MappingProxyType(
        {
            "words": visible(words, lines=False),
            "rows": rows(here, items, memory_words.NOTHING_FOUND),
        }
    )


def one(here: str, found: MemoryOneOut) -> Mapping[str, Any]:
    """The page of a memory: what, why, how sure, when, how long; the others with its words; and
    the two gestures, with what «dimentica» does not reach beside the button."""
    return MappingProxyType(
        {
            "id": found.id,
            "seen": found.seen,
            "phrase": theirs(here, "Che cosa ricorda", found.phrase),
            "facts": pages.joined(
                pair(here, name, visible(said, lines=False))
                for name, said in memory_words.facts(found)
            ),
            "others": NOTHING
            if not found.others
            else pages.fragment(here, "memory-others", rows=rows(here, found.others, "")),
            "reach": pages.joined(
                pages.fragment(here, "project-line", text=one) for one in memory_words.OUT_OF_REACH
            ),
        }
    )


def left_behind(here: str, files: Iterable[str]) -> pages.Markup:
    """The files that still have what was forgotten, and that only the person can look into."""
    return theirs(here, "Lo stesso blocco è ancora in", "\n".join(files))


# What a form asks -------------------------------------------------------------------------------


def searching(fields: Mapping[str, str]) -> MemorySearchIn:
    return MemorySearchIn(words=fields.get("words", ""), archive=fields.get("archive") == YES)


def correcting(fields: Mapping[str, str]) -> MemoryCorrectIn:
    return MemoryCorrectIn(phrase=fields.get("phrase", ""), seen=fields.get("seen", ""))


def forgetting(fields: Mapping[str, str]) -> MemoryForgetIn:
    return MemoryForgetIn(seen=fields.get("seen", ""))


def answering(fields: Mapping[str, str]) -> MemoryAbsentIn:
    return MemoryAbsentIn.model_validate(
        {"do": fields.get("what"), "ids": fields.get("ids", "").split()}
    )
