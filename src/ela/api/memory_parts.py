"""The parts of the pages of the memory that the two surfaces share (M15.4, ADR 0087 §8).

The console and the phone show the same memory, whole (T7), and do the same of it: that is here,
once, and each surface keeps its own templates, with its own addresses in them. Every function
takes the surface and what a route answered; nothing here is given ELA, and nothing serves a page.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping
from types import MappingProxyType
from typing import Any, Final

from ela.api import memory_words, pages
from ela.api.project_parts import NOTHING, pair, theirs
from ela.api.schemas import (
    MemoryAbsentIn,
    MemoryAbsentOut,
    MemoryCorrectIn,
    MemoryForgetIn,
    MemoryFoundOut,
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
    """What the first page says on both surfaces: what there is, in numbers, what ELA does not do
    with it yet, what waits for the person, what ELA does not use, and the topics."""
    return MappingProxyType(
        {
            "title": memory_words.STANDS[found.standing],
            "why": NOTHING
            if found.why is None
            else pages.fragment(
                here, "notice", text=memory_words.why_said(found.standing, found.why)
            ),
            "for_now": memory_words.FOR_NOW,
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


def _absent(here: str, found: MemoryOut) -> pages.Markup:
    """What is missing from the files: **what ELA forgets by itself and what it asks about are two
    things**, each with its two answers. Where ELA cannot write there is no answer to give; with no
    folder there is one, which makes it again."""
    if found.standing is memory_words.NO_FOLDER:
        return _missing(here, memory_words.MAY_BE_AN_ERROR, found.absent, _only_back)
    if not found.writes:
        return _missing(here, memory_words.WAITS, found.absent, None)
    going = [one for one in found.absent if one.forgets_at is not None]
    asking = [one for one in found.absent if one.forgets_at is None]
    return pages.joined(
        (
            _missing(here, memory_words.TAKEN_AWAY, going, _back_or_forgotten),
            _missing(here, memory_words.MAY_BE_AN_ERROR, asking, _back_or_forgotten),
        )
    )


def _back_or_forgotten(here: str, ids: str) -> pages.Markup:
    return pages.fragment(here, "memory-answers", ids=ids)


def _only_back(here: str, ids: str) -> pages.Markup:
    return pages.fragment(here, "memory-answer-back", ids=ids)


def _missing(
    here: str,
    until: str,
    absent: Collection[MemoryAbsentOut],
    answers: Callable[[str, str], pages.Markup] | None,
) -> pages.Markup:
    """Some of what is missing, what happens if nobody answers, and the buttons that do. Nothing for
    none."""
    if not absent:
        return NOTHING
    ids = " ".join(one.id for one in absent)
    return pages.fragment(
        here,
        "memory-absent",
        until=until,
        gone=pages.joined(_gone(here, one) for one in absent),
        answers=answers(here, ids) if answers else NOTHING,
    )


def _gone(here: str, one: MemoryAbsentOut) -> pages.Markup:
    """One that is missing, with what is true of it and of no other: its hour, and the names that
    have a word of it."""
    said = [memory_words.ends_said(one.forgets_at)] if one.forgets_at is not None else []
    if one.named:
        said.append(memory_words.named_said(one.named))
    return pages.fragment(
        here,
        "memory-gone",
        phrase=visible(one.phrase or memory_words.NO_WORDS, lines=False),
        said=_lines(here, said),
    )


def _lines(here: str, said: Iterable[str]) -> pages.Markup:
    return pages.joined(
        pages.fragment(here, "project-line", text=visible(one, lines=False)) for one in said
    )


def _unused(here: str, found: MemoryOut) -> pages.Markup:
    """The places ELA does not use, by file and by line: the words stay in the file."""
    places = [_place(here, one, found.writes) for one in (*found.strange, *found.stopped)]
    places += [_lines(here, [memory_words.elsewhere_said(one)]) for one in found.elsewhere]
    if not places:
        return NOTHING
    return pages.fragment(here, "memory-unused", places=pages.joined(places))


def _place(here: str, one: MemoryShownOut, writes: bool) -> pages.Markup:
    """Where it is a correction ELA has not the words of, and it can write: with a place to say it
    again."""
    said = memory_words.shown_said(one)
    if one.id is None or not writes:
        return _lines(here, [said])
    return pages.fragment(here, "memory-lost", text=visible(said, lines=False), id=one.id)


def of_a_topic(here: str, found: MemoryTopicPage) -> Mapping[str, Any]:
    return MappingProxyType(
        {
            "name": visible(found.topic.name, lines=False),
            "file": visible(found.topic.file, lines=False),
            "rows": rows(here, found.items, memory_words.NOTHING_HERE),
        }
    )


def found_by(here: str, words: str, found: MemoryFoundOut) -> Mapping[str, Any]:
    return MappingProxyType(
        {
            "words": visible(words, lines=False),
            "rows": rows(here, found.items, memory_words.NOTHING_FOUND),
            "more": _more(here, found),
        }
    )


def _more(here: str, found: MemoryFoundOut) -> pages.Markup:
    """How many have the words and are not in the page. Nothing for none."""
    if not (found.more or found.more_archived):
        return NOTHING
    return _lines(here, [memory_words.more_said(found.more, found.more_archived)])


def one(here: str, found: MemoryOneOut) -> Mapping[str, Any]:
    """The page of a memory: what, why, how sure, when, how long; the others with its words; and
    the two gestures, where ELA can write."""
    return MappingProxyType(
        {
            "phrase": theirs(here, "Che cosa ricorda", found.phrase),
            "facts": pages.joined(
                pair(here, name, visible(said, lines=False))
                for name, said in memory_words.facts(found)
            ),
            "others": NOTHING
            if not found.others.items
            else pages.fragment(
                here,
                "memory-others",
                rows=rows(here, found.others.items, ""),
                more=_more(here, found.others),
            ),
            "gestures": _gestures(here, found)
            if found.writes
            else pages.fragment(here, "notice", text=memory_words.NOT_NOW),
        }
    )


def _gestures(here: str, found: MemoryOneOut) -> pages.Markup:
    """Correct and forget, with what «dimentica» does not reach beside its button: a name that has
    a word of this memory comes first."""
    named = [memory_words.named_said(found.named)] if found.named else []
    return pages.fragment(
        here,
        "memory-gestures",
        id=found.id,
        seen=found.seen,
        reach=_lines(here, (*named, *memory_words.OUT_OF_REACH)),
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
