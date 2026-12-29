"""How a memory is written in a file, and read again (M15.4 §1, ADR 0087 §2).

A file is a row of parts, and its text is the parts one after the other: **what ELA does not
understand is a part like the others**, kept to the byte, shown with its reason and never used. What
is understood is small on purpose — a phrase, a line that says where it comes from, a line that says
how to find it —, because a line guessed wrong would be a memory nobody wrote. A phrase is one line
but in one case, :func:`_whole`.
"""

from __future__ import annotations

import codecs
import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from typing import Final

from ela.memory.model import Lasts, Memory, Source, Sure, Told

__all__ = [
    "MOST_WORDS",
    "PHRASE_MOST",
    "Entry",
    "Gap",
    "Head",
    "Leaf",
    "Part",
    "Strange",
    "block",
    "first_line",
    "is_a_phrase",
    "read",
    "told_line",
]

PHRASE_MOST: Final = 240
MOST_WORDS: Final = 8
_DATE: Final = r"\d{4}-\d{2}-\d{2}"
_ID: Final = r"(?=[a-z]*[0-9])(?=[0-9]*[a-z])[a-z0-9]{8}"
_END: Final = (
    rf" · (?P<lasts>{re.escape(Lasts.FOREVER)}|{re.escape(Lasts.UNTIL_IT_CHANGES)}"
    rf"|fino al (?P<until>{_DATE}))"
    rf" · (?P<sure>{'|'.join(re.escape(one) for one in Sure)})(?P<delicate> · delicato)?"
)
_MARK: Final = codecs.BOM_UTF8.decode()
"""What some editors put before the first line of a file."""
_HEAD: Final = re.compile(
    rf"{_MARK}?# (.+) · ((?=[a-z]*[0-9])(?=[0-9]*[a-z])[a-z0-9]{{4}}) · ([0-9]{{1,9}})"
)
_SAID: Final = re.compile(rf"detto da te il (?P<day>{_DATE})(?:: «(?P<quote>.+)»)?{_END}")
_READ: Final = re.compile(rf"letto il (?P<day>{_DATE}) su (?P<where>.+){_END}")
_FIND: Final = re.compile(rf"trovalo con: (?P<words>[^·]+?)(?: · (?P<id>{_ID}))?")
_ONLY_ID: Final = re.compile(_ID)
_MARKS: Final = ("#", ">", "|", "*", "+", "-", "=", "`", "~", "<")
"""How a line of a page begins when it is not a sentence: a title, a quote, a table, a rule."""
_CLOSES: Final = (".", ",", ";", ":", "!", "?", ")", "»", "…")
"""What goes right after a word, with no space."""
_ANOTHER: Final = re.compile(
    r"(?:[0-9]+|[A-Za-z])[.)]\s|[\u2022\u2013\u2014\u00b7]|\[.?\]\s|.+:\Z"
    rf"|(?:detto da te|letto) il [0-9]|trovalo con:|{_ID}\Z"
)
"""A line that may not be the phrase that goes on, besides :data:`_MARKS`: the point of a list as
other programs write one, a title, and what looks like a line ELA writes under a phrase."""
_FENCE: Final = "```"
_BLANK: Final = frozenset(
    map(
        chr,
        (
            *(0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0),
            *range(0x180B, 0x1810),
            *range(0xFE00, 0xFE10),
            *range(0xE0100, 0xE01F0),
        ),
    )
)
"""What Unicode calls a letter or a mark and nobody sees: a text can be hidden there whole."""

_NOT_ONE_LINE: Final = (
    "le righe sotto la frase non sono quelle che ELA conosce: scrivi la frase su una riga sola, e "
    "sotto lascia le righe di ELA com'erano; se non le hai più, togli tutto ciò che ha sotto"
)
_TOGETHER: Final = "sono più righe attaccate: ELA non sa se è una cosa o più d'una"
_NOT_A_SENTENCE: Final = (
    "non è scritto come un ricordo, che comincia con «- » oppure è una riga da sola, con una "
    "parola all'inizio e senza «:» in fondo"
)
_CODE: Final = "è un riquadro di codice"
_EMPTY: Final = "è un punto senza niente dentro"
_LONG: Final = f"è più lunga di {PHRASE_MOST} caratteri"
_HIDDEN: Final = "ha un carattere che non si vede"
_NO_DAY: Final = "ha una data che non esiste"
_READ_IS_UNRELIABLE: Final = f"ciò che è letto è sempre «{Sure.UNRELIABLE}»"
_WORDS: Final = f"le parole per trovarlo sono al più {MOST_WORDS}"


@dataclass(frozen=True, slots=True)
class Head:
    """The first line: the name of the topic, its id, and the version of the file."""

    raw: str
    name: str
    id: str
    version: int


@dataclass(frozen=True, slots=True)
class Gap:
    """Lines with nothing on them."""

    raw: str


@dataclass(frozen=True, slots=True)
class Strange:
    """Something ELA does not understand, or does not take for a memory, and why."""

    raw: str
    line: int
    why: str


@dataclass(frozen=True, slots=True)
class Entry:
    """A phrase, and as much of the rest as is written under it."""

    raw: str
    line: int
    phrase: str
    told: Told | None = None
    words: tuple[str, ...] | None = None
    id: str | None = None

    @property
    def memory(self) -> Memory | None:
        """The memory, when nothing of it is missing."""
        if self.id is None or self.told is None:
            return None
        return Memory.of(self.id, self.phrase, self.told, self.words or ())


type Part = Head | Gap | Strange | Entry


@dataclass(frozen=True, slots=True)
class Leaf:
    """A file, in parts."""

    parts: tuple[Part, ...]

    @property
    def head(self) -> Head | None:
        first = self.parts[0] if self.parts else None
        return first if isinstance(first, Head) else None

    @property
    def text(self) -> str:
        return "".join(one.raw for one in self.parts)


def is_a_phrase(text: str) -> bool:
    """Whether ``text`` can be the phrase of a memory: one line, not long, all of it visible."""
    return _wrong(text) is None


def _wrong(phrase: str) -> str | None:
    if not phrase.strip(" -") or phrase != phrase.strip():
        return _EMPTY  # dashes alone are a point still to be written, or a line across the page
    if len(phrase) > PHRASE_MOST:
        return _LONG
    return None if _is_seen(phrase) else _HIDDEN


def _is_seen(text: str) -> bool:
    return not any(
        one in _BLANK or not (one.isprintable() or unicodedata.category(one) == "Zs")
        for one in text
    )


# Reading ----------------------------------------------------------------------------------------


def read(text: str) -> Leaf:
    """``text`` in parts: nothing of it is lost, and nothing is refused."""
    lines = re.findall(r"[^\n]*\n|[^\n]+\Z", text)
    parts: list[Part] = []
    at = 0
    if lines and (head := _HEAD.fullmatch(lines[0].rstrip("\r\n"))):
        parts.append(Head(lines[0], head[1], head[2], int(head[3])))
        at = 1
    while at < len(lines):
        end = at + 1
        if not lines[at].strip():
            while end < len(lines) and not lines[end].strip():
                end += 1
            parts.append(Gap("".join(lines[at:end])))
        elif lines[at].startswith(_FENCE):
            while end < len(lines) and not lines[end].startswith(_FENCE):
                end += 1
            end = min(end + 1, len(lines))
            parts.append(Strange("".join(lines[at:end]), at + 1, _CODE))
        else:
            while end < len(lines) and lines[end].strip() and not lines[end].startswith(_FENCE):
                end += 1
            parts.extend(_paragraph(lines[at:end], at + 1))
        at = end
    return Leaf(tuple(parts))


def _paragraph(lines: list[str], line: int) -> Iterator[Entry | Strange]:
    """Lines with none empty between them: the points of a list, and what is before the first."""
    starts = [at for at, one in enumerate(lines) if one.startswith("- ") or one.strip() == "-"]
    first = starts[0] if starts else len(lines)
    if first:
        raw = "".join(lines[:first])
        yield (
            _alone(raw, line)
            if len(lines) == 1
            else Strange(raw, line, _TOGETHER if first > 1 else _NOT_A_SENTENCE)
        )
    for start, end in pairwise([*starts, len(lines)]):
        yield _point(lines[start:end], line + start)


def _alone(raw: str, line: int) -> Entry | Strange:
    """One line by itself, without the dash of a list. One that ends with a colon is the title of
    what is under it, or of what was."""
    if raw[0].isspace() or raw.startswith(_MARKS) or raw.rstrip().endswith(":"):
        return Strange(raw, line, _NOT_A_SENTENCE)
    return _entry(raw, line, raw.strip())


def _entry(raw: str, line: int, phrase: str) -> Entry | Strange:
    wrong = _wrong(phrase)
    return Strange(raw, line, wrong) if wrong else Entry(raw, line, phrase)


def _point(lines: list[str], line: int) -> Entry | Strange:
    """A point of a list: a phrase, and the lines under it."""
    raw = "".join(lines)
    phrase, below = _whole(lines)
    under = [one.strip() for one in below]
    entry = _entry(raw, line, phrase)
    if not under or isinstance(entry, Strange):
        return entry
    if any(not one[0].isspace() for one in below):
        return Strange(raw, line, _NOT_ONE_LINE)
    if not _is_seen("".join(under)):
        return Strange(raw, line, _HIDDEN)
    told: Told | str | None = _told(under[0])
    if isinstance(told, str):
        return Strange(raw, line, told)
    rest = under if told is None else under[1:]
    if not rest:
        return Entry(raw, line, entry.phrase, told)
    found = _found(rest[0]) if len(rest) == 1 else _NOT_ONE_LINE
    if isinstance(found, str):
        return Strange(raw, line, found)
    return Entry(raw, line, entry.phrase, told, *found)


def _whole(lines: list[str]) -> tuple[str, list[str]]:
    """The phrase of a point, and the lines under it. An editor may break a phrase, and what is left
    is known for one thing: **the block still ends with the two lines ELA wrote**, the whole second
    one and the one with the id. What is between is the phrase that goes on; where any of it may be
    something else, nothing is."""
    phrase, below = lines[0][1:].strip(), lines[1:]
    broken, last = [one.strip() for one in below[:-2]], below[-2:]
    if not broken or not _is_ela_s(last):
        return phrase, below
    if any(one.startswith(_MARKS) or _ANOTHER.match(one) for one in broken):
        return phrase, below
    for one in broken:
        phrase += one if one.startswith(_CLOSES) else f" {one}"
    return phrase.strip(), last


def _is_ela_s(lines: list[str]) -> bool:
    """Whether these are the two lines ELA writes under a phrase, whole."""
    told, found = (one.strip() for one in lines)
    known = _found(found)
    return isinstance(_told(told), Told) and not isinstance(known, str) and known[1] is not None


def _told(line: str) -> Told | str | None:
    """The second line; a reason when it is one and is wrong, ``None`` when it is another line."""
    said, seen = _SAID.fullmatch(line), _READ.fullmatch(line)
    match = said or seen
    if match is None:
        return None
    try:
        day = date.fromisoformat(match["day"])
        until = match["until"] and date.fromisoformat(match["until"])
    except ValueError:
        return _NO_DAY
    sure = Sure(match["sure"])
    if seen and sure is not Sure.UNRELIABLE:
        return _READ_IS_UNRELIABLE
    return Told(
        source=Source.SAID if said else Source.READ,
        day=day,
        lasts=until or Lasts(match["lasts"]),
        sure=sure,
        delicate=match["delicate"] is not None,
        quote=match["quote"] if said else None,
        where=match["where"] if seen else None,
    )


def _found(line: str) -> tuple[tuple[str, ...], str | None] | str:
    """The third line: the words to find it with, and its id; a reason when it is neither."""
    if _ONLY_ID.fullmatch(line):
        return (), line
    match = _FIND.fullmatch(line)
    if match is None:
        return _NOT_ONE_LINE
    words = tuple(one.strip() for one in match["words"].split(",") if one.strip())
    return (words, match["id"]) if len(words) <= MOST_WORDS else _WORDS


# Writing ----------------------------------------------------------------------------------------


def told_line(told: Told) -> str:
    """The second line of a block, as ELA writes it."""
    where = (
        f"detto da te il {told.day.isoformat()}" + (f": «{told.quote}»" if told.quote else "")
        if told.source is Source.SAID
        else f"letto il {told.day.isoformat()} su {told.where}"
    )
    lasts = told.lasts if isinstance(told.lasts, Lasts) else f"fino al {told.lasts.isoformat()}"
    return " · ".join((where, lasts, told.sure, *(("delicato",) if told.delicate else ())))


def block(memory: Memory, ending: str = "\n") -> str:
    """A memory as ELA writes it: the phrase, where it comes from, how it is found."""
    find = f"trovalo con: {', '.join(memory.words)} · " if memory.words else ""
    return ending.join(
        (f"- {memory.phrase}", f"  {told_line(memory.told)}", f"  {find}{memory.id}", "")
    )


def first_line(name: str, identifier: str, version: int, ending: str = "\n") -> str:
    return f"# {name} · {identifier} · {version}{ending}"
