"""Settling with the hand of the person (M15.4 §1, ADR 0087 §3).

One pure function, :func:`settle`. It is given what ELA knew, what the files say now and the time,
and says what to write; it writes nothing. **Two things are not enough to understand a save** — a
memory that is not in it was taken away by the person, or was born after they opened the editor —,
so there are three: the file, the version on its first line, and the version from which each memory
is in that file.

Doing it twice gives nothing to do the second time, and doing it again after a fall is doing it the
first time: what was decided is known only when the state is written, and that comes last.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import PurePosixPath
from typing import Final

from ela.memory.forms import form_of_a_secret
from ela.memory.index import terms
from ela.memory.model import WAIT, Lasts, Memory, Source, Sure, Told, Use
from ela.memory.state import (
    MEMORY_ID,
    TOPIC_ID,
    Known,
    Missing,
    State,
    Topic,
    new_id,
    print_of,
    print_of_told,
    print_of_use,
    seal_of,
)
from ela.memory.written import (
    Entry,
    Gap,
    Head,
    Strange,
    block,
    first_line,
    id_at_the_end,
    points,
    read,
    told_line,
    use_line,
    whole,
)
from ela.ports import IdGenerator

__all__ = [
    "ARCHIVE",
    "FIXED",
    "ROLES",
    "Absent",
    "Correction",
    "Item",
    "Lesson",
    "Newborn",
    "Page",
    "Place",
    "Settled",
    "Shown",
    "Stopped",
    "TopicSeen",
    "Write",
    "has_a_long_name",
    "has_an_odd_name",
    "ids_in",
    "is_a_page",
    "named_by",
    "page_of",
    "said_of",
    "settle",
]

ARCHIVE: Final = "archivio/"
FIXED: Final[Mapping[str, str]] = {
    "chi-sei.md": "Chi sei",
    "giornate.md": "Le giornate",
    "lavoro-e-studio.md": "Lavoro e studio",
    "obiettivi.md": "Obiettivi",
    "persone-importanti.md": "Persone importanti",
    "gusti.md": "Gusti e ciò che non sopporti",
    "come-deve-comportarsi-ela.md": "Come deve comportarsi ELA",
}
"""The topics every memory is born with. Their names are ELA's, and say nothing of anybody."""
ROLES: Final[Mapping[str, str]] = {**FIXED, "altro.md": "Altro"}
"""The topics that are ELA's own. The last is not there at a birth: it appears the first time a
memory belongs to none of the others (ADR 0088 §8)."""
MOST_ALWAYS: Final = 8
"""How many ELA marks by itself as always before it. The person can mark as many as they like."""
MOST_AT_ONCE: Final = 3
"""More blocks than these taken away together may be a mistake: ELA asks. A choice, not a measure,
and so is half of a file — **from two blocks**: one alone is a gesture, also where it was the only
one of its file, because at the beginning every topic is small."""
MOST_NAME: Final = 200
"""Bytes. On the disks ELA knows a name has at most 255."""
_NEUTRAL: Final = "argomento-"
"""How ELA calls a file when it needs a name of its own: with the id of the topic, and no word."""
_IDS: Final = re.compile(
    rb"(?<![A-Za-z0-9])(?=[a-z]*[0-9])(?=[0-9]*[a-z])[a-z0-9]{8}(?![A-Za-z0-9])"
)
_ALMOST_A_HEAD: Final = re.compile(r"(.+?) · ([A-Za-z0-9]{4})(?: · \S*)?")
_NO_TEXT: Final = re.compile("[\ud800-\udfff]")
"""What stands in a name for the bytes that are no text."""
_NOWHERE: Final = "una fonte che ELA non sa più dire"

_NOT_TEXT: Final = "non è un testo che ELA sa leggere, o è troppo lungo"
_LOST: Final = "c'è una correzione più recente, e ELA non ne ha più le parole: dimmi qual è giusto"
_ONE_OF_TWO: Final = "è già in {file}: se ne usa uno solo"
_IS_OVER: Final = "è già in {file}, fra gli scaduti: per usare questo toglilo da lì"
_CANNOT: Final = "ELA non può scrivere in questa cartella, e questa riga non è ancora un ricordo"
_NO_PLACE: Final = "è scaduto, e ELA non può scrivere il file dell'archivio dove andrebbe"
_ONE_THERE: Final = "; lì c'è un ricordo che ELA conosce, e intanto non è in uso"
_MORE_THERE: Final = "; lì ci sono ricordi che ELA conosce, e intanto non sono in uso"
"""After the reason ELA does not use a place, where that takes a memory away from use: it is in the
file, so it is not missing, and nothing else would say it."""
_REST_THERE: Final = (
    "; se è il resto di una frase spezzata, riscrivila qui intera, su una riga sola che comincia "
    "con «- », subito sopra le righe di ELA, e togli il pezzo rimasto più su"
)
"""After that, where all that is wrong may be an empty line in the middle of a phrase."""
_GONE_THERE: Final = (
    "lì c'è ancora un ricordo che hai dimenticato: ELA non lo toglie da sé, toglilo tu"
)
"""In the place of how a line is put right, which would bring that memory back."""


@dataclass(frozen=True, slots=True)
class Stopped:
    """A block that has the form of a secret: it stays the person's, and ELA does not use it."""

    raw: str
    line: int
    why: str


@dataclass(frozen=True, slots=True)
class Page:
    """A file of memories as it is now."""

    file: str
    seal: str
    parts: tuple[Head | Gap | Strange | Entry | Stopped, ...] | None
    """``None`` when ELA cannot read it."""
    ids: frozenset[str] | None
    """Every id that is in its bytes, whatever is around it; ``None`` when nobody could look."""
    late: bool = False
    """Whether it is a save to write over the bytes of ``seal``, the ones that are there."""

    @property
    def head(self) -> Head | None:
        first = self.parts[0] if self.parts else None
        return first if isinstance(first, Head) else None


@dataclass(frozen=True, slots=True)
class Write:
    """A file to write: over the bytes that have this seal, or a new one."""

    file: str
    data: bytes
    over: str | None


@dataclass(frozen=True, slots=True)
class Correction:
    """What the person said over what they had before their eyes; ``was`` is ``None`` where ELA had
    not the words of it."""

    was: Memory | None
    now: Memory


@dataclass(frozen=True, slots=True)
class Newborn:
    """A memory ELA has learned, and the topic of its own it goes in, by the name its file was born
    with."""

    role: str
    memory: Memory
    shares: tuple[str, ...]
    """The ids of the ones that have its quote, or a part of it."""


@dataclass(frozen=True, slots=True)
class Lesson:
    """What ELA has learned from one thing that was said."""

    source: str
    born: tuple[Newborn, ...]
    kept_out: int
    """How many more there were, with the form of a secret."""


@dataclass(frozen=True, slots=True)
class Item:
    """A memory where it is."""

    memory: Memory
    topic: str
    name: str
    """The name of the topic, as its file says it."""
    file: str
    by_file: bool
    born: date

    @property
    def archived(self) -> bool:
        return self.file.startswith(ARCHIVE)


@dataclass(frozen=True, slots=True)
class Shown:
    """A place in a file, and why ELA does not use what is there. The words are not here."""

    file: str
    line: int
    why: str
    id: str | None = None
    """The memory it is, where the person can say it again and it is in use: a correction ELA has
    not the words of."""


@dataclass(frozen=True, slots=True)
class Absent:
    """A memory whose block is nowhere."""

    id: str
    phrase: str | None
    asks: bool
    forgets_at: datetime | None
    named: tuple[str, ...] = ()
    """See :func:`named_by`; nothing, for one ELA has not the words of."""

    @property
    def kept(self) -> bool:
        """Whether ELA still has its words, and can put it back."""
        return self.phrase is not None


@dataclass(frozen=True, slots=True)
class Place:
    """A memory that is in a file ELA does not read."""

    id: str
    file: str


@dataclass(frozen=True, slots=True)
class TopicSeen:
    id: str
    name: str
    file: str

    @property
    def fixed(self) -> bool:
        return self.file in ROLES

    @property
    def archived(self) -> bool:
        return self.file.startswith(ARCHIVE)


@dataclass(frozen=True, slots=True)
class Settled:
    """What there is to do, and what there is once it is done."""

    writes: tuple[Write, ...]
    state: State
    items: tuple[Item, ...] = ()
    topics: tuple[TopicSeen, ...] = ()
    away: tuple[TopicSeen, ...] = ()
    """The topics whose file is not there now: a name is a word there too."""
    strange: tuple[Shown, ...] = ()
    stopped: tuple[Shown, ...] = ()
    absent: tuple[Absent, ...] = ()
    elsewhere: tuple[Place, ...] = ()


# Reading ----------------------------------------------------------------------------------------


def is_a_page(file: str) -> bool:
    """Whether memories are read there: a ``.md`` of the folder, or of the archive."""
    return _would_be_a_page(file) and not (has_a_long_name(file) or has_an_odd_name(file))


def has_a_long_name(file: str) -> bool:
    """A ``.md`` ELA could not write: the names it gives a file while it writes are longer than its
    own, and a disk has a limit."""
    long = len(PurePosixPath(file).name.encode(errors="surrogatepass")) > MOST_NAME
    return long and _would_be_a_page(file)


def has_an_odd_name(file: str) -> bool:
    """A ``.md`` whose name is bytes that are no text, which a disk may let be: ELA could not write
    it in its state, nor on a page."""
    return _would_be_a_page(file) and _NO_TEXT.search(file) is not None


def said_of(file: str) -> str:
    """The name of a file as it can be said: a sign stands for each that is no text."""
    return _NO_TEXT.sub("\N{REPLACEMENT CHARACTER}", file)


def _would_be_a_page(file: str) -> bool:
    name = file.removeprefix(ARCHIVE)
    return "/" not in name and name.lower().endswith(".md") and not name.startswith(".")


def ids_in(data: bytes) -> frozenset[str]:
    """Every id in there, also where a sign takes two bytes or four."""
    return frozenset(
        one.decode() for text in (data, data.replace(b"\0", b"")) for one in _IDS.findall(text)
    )


def page_of(
    file: str,
    data: bytes | None,
    has_a_key: Callable[[bytes], bool],
    had: Callable[[Entry], bool],
) -> Page:
    """What a file says, with what has the form of a secret set apart before anybody uses it.
    ``had`` says whether the phrase of an entry is one that memory had."""
    if data is None:
        return Page(file, "", None, None)
    try:
        leaf = read(data.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return Page(file, seal_of(data), None, ids_in(data))
    parts = tuple(
        _looked_at(one, has_a_key) for part in leaf.parts for one in _on_one_line(part, had)
    )
    return Page(file, seal_of(data), parts, ids_in(data))


def _on_one_line(
    part: Head | Gap | Strange | Entry, had: Callable[[Entry], bool]
) -> Iterable[Head | Gap | Strange | Entry]:
    """**A phrase an editor has broken is the one its memory had**, as if it were on one line: what
    ELA has no print of may be a note, or a correction still to be put right, and is not guessed.
    Then, and not before, a dash without its space begins a point."""
    if not isinstance(part, Strange):
        return (part,)
    was = next((one for one in whole(part) if had(one)), None)
    return points(part) if was is None else (was,)


def _looked_at(
    part: Head | Gap | Strange | Entry, has_a_key: Callable[[bytes], bool]
) -> Head | Gap | Strange | Entry | Stopped:
    if not isinstance(part, Entry):
        return part
    told = part.told
    fields = (
        part.phrase,
        ", ".join(part.use.words if part.use else ()),
        (part.use.fills or "") if part.use else "",
        (told.quote or told.where or "") if told else "",
    )
    for one in fields:
        if form := form_of_a_secret(one, has_a_key):
            why = f"ha la forma di un segreto ({form}): la memoria non ne tiene, mettilo nel vault"
            return Stopped(part.raw, part.line, why)
    return part


def named_by(memory: Memory, topics: Iterable[TopicSeen]) -> tuple[str, ...]:
    """The files that have a word of ``memory`` in their name or in the name of their topic. **The
    person gave it, and it stays**: the word may be a common one, and an editor may have the file
    open under that name. So it is said, and no «dimentica» changes it."""
    words = set(terms(" ".join((memory.phrase, memory.quote or "", *memory.words))))
    return tuple(
        one.file for one in topics if words & set(terms(" ".join(_names_of_the_person(one))))
    )


def _names_of_the_person(topic: TopicSeen) -> Iterator[str]:
    base = PurePosixPath(topic.file)
    of_ela = base.stem.startswith(f"{_NEUTRAL}{topic.id}")
    if base.name not in ROLES and not of_ela:
        yield base.stem
    if topic.name not in (*ROLES.values(), _unnamed(topic.id), base.stem):
        yield topic.name


def _unnamed(topic: str) -> str:
    return f"Argomento {topic}"


# Settling ---------------------------------------------------------------------------------------


def settle(
    state: State,
    pages: Collection[Page],
    others: Mapping[str, frozenset[str] | None],
    *,
    last: Mapping[str, Memory],
    seen: Mapping[str, Memory],
    gone: Mapping[str, Known],
    leaves: Mapping[str, Page],
    now: datetime,
    today: date,
    ids: IdGenerator,
    writes: bool,
    change: Mapping[str, Correction],
    back: Collection[str],
    lesson: Lesson | None,
    occupied: Collection[str],
) -> Settled:
    """What to write, given what ELA knew and what there is.

    ``others`` are the files ELA does not read, with the ids found in each; ``last`` the words ELA
    still has in its process of what its state says, ``seen`` the ones it has read since, which it
    may not have been able to write, and ``leaves`` the files, by topic, as it last read them.
    ``gone`` is what it knew of the ones forgotten since it opened the memory: prints, and no word.
    ``change`` and ``back`` are what the person asked for now: these phrases, and these blocks back;
    ``lesson`` what ELA has learned.
    ``occupied`` are names a new file cannot have, taken by something that is not a file.
    """
    return _Settling(
        state,
        others,
        last,
        seen,
        gone,
        leaves,
        now,
        today,
        ids,
        writes,
        change,
        frozenset(back),
        lesson,
        frozenset(map(_place, occupied)),
    ).run(pages)


@dataclass(slots=True, eq=False)
class _Slot:
    """An entry on its sheet, and what becomes of it."""

    sheet: _Sheet
    entry: Entry | None
    memory: Memory | None = None
    why: str | None = None
    gone: bool = False
    lost: str | None = None
    """The memory it is, when its last correction is one ELA has not the words of."""
    since: int | None = None
    by_gesture: bool = False

    def text(self, ending: str) -> str:
        entry, memory = self.entry, self.memory
        if entry is not None and (memory is None or memory == entry.memory):
            return entry.raw
        assert memory is not None  # a slot without an entry is made for a memory
        return block(memory, ending)


type _Part = Gap | Strange | Stopped | _Slot


@dataclass(slots=True, eq=False)
class _Sheet:
    """A file while it is being settled."""

    file: str
    topic: str
    name: str
    parts: list[_Part]
    seal: str | None
    base: int
    """The version ELA gave it last."""
    had: int
    """The version its save started from."""
    ending: str
    touched: bool = False
    dirty: bool = False
    blind: bool = False
    undated: bool = False
    """Without the first line ELA had given it: how old what it says is, nobody can tell."""

    @property
    def stale(self) -> bool:
        """Saved by an editor opened before ELA's last writing, or by one that may have been."""
        return self.had < self.base or self.undated

    @property
    def next(self) -> int:
        return max(self.base, self.had) + 1

    @property
    def archived(self) -> bool:
        return self.file.startswith(ARCHIVE)

    @property
    def slots(self) -> Iterator[_Slot]:
        return (one for one in self.parts if isinstance(one, _Slot) and not one.gone)

    def add(self, memory: Memory) -> _Slot:
        """A block at the end, with an empty line before it."""
        if self.parts:
            last = self.parts[-1]
            raw = last.text(self.ending) if isinstance(last, _Slot) else last.raw
            missing = "" if raw.endswith("\n") else self.ending
            if not isinstance(last, Gap) or missing:
                self.parts.append(Gap(missing + self.ending))
        else:
            self.parts.append(Gap(self.ending))
        slot = _Slot(self, None, memory, since=self.next)
        self.parts.append(slot)
        return slot

    def text(self, version: int) -> str:
        """An empty line goes with a block that goes, **when there is another**: where the block was
        the last of a list written close, it is the only one between the list and what follows. And
        a title keeps the dash of its list: alone, it would be a phrase."""
        kept: list[_Part] = []
        after_one = False
        for part in self.parts:
            if isinstance(part, _Slot) and part.gone:
                after_one = True
                continue
            if after_one:
                if isinstance(part, Gap) and _ends_empty(kept):
                    continue
                kept += self._dash_under(kept, part)
            after_one = False
            kept.append(part)
        if after_one:
            if kept and _ends_empty(kept):
                kept.pop()
            kept += self._dash_under(kept, None)
        return first_line(self.name, self.topic, version, self.ending) + "".join(
            one.text(self.ending) if isinstance(one, _Slot) else one.raw for one in kept
        )

    def _dash_under(self, kept: list[_Part], then: _Part | None) -> Iterator[Strange]:
        title = kept[-1] if kept else None
        if isinstance(then, _Slot) or (then is not None and then.raw.startswith("-")):
            return  # another of its list
        if isinstance(title, Strange) and isinstance(read(title.raw).parts[0], Entry):
            yield Strange(f"-{self.ending}", 0, "")


def _ends_empty(parts: list[_Part]) -> bool:
    """Whether the next part would have nothing to be joined to."""
    return not parts or isinstance(parts[-1], Gap)


@dataclass(slots=True)
class _Settling:
    state: State
    others: Mapping[str, frozenset[str] | None]
    last: Mapping[str, Memory]
    seen: Mapping[str, Memory]
    gone: Mapping[str, Known]
    leaves: Mapping[str, Page]
    now: datetime
    today: date
    ids: IdGenerator
    writes: bool
    change: Mapping[str, Correction]
    back: frozenset[str]
    lesson: Lesson | None
    occupied: frozenset[str]
    sheets: dict[str, _Sheet] = field(default_factory=dict)
    """By topic."""
    unread: dict[str, frozenset[str] | None] = field(default_factory=dict)
    """The ids in each file whose words ELA does not read, a page's too; ``None`` where nobody could
    look."""
    known: dict[str, Known] = field(default_factory=dict)
    owned: dict[str, _Slot] = field(default_factory=dict)
    held: set[str] = field(default_factory=set)
    """Known ids that are on a page, in a block ELA does not use."""
    missing: dict[str, Missing] = field(default_factory=dict)
    elsewhere: dict[str, str] = field(default_factory=dict)
    taken: set[str] = field(default_factory=set)
    """Every id there is and there was."""

    def run(self, pages: Collection[Page]) -> Settled:
        self.known = dict(self.state.known)
        self._open(pages)
        self.taken = {*self.state.known, *self.state.forgotten}
        self.taken.update(*(ids or () for ids in self.unread.values()))
        self.taken.update(one.entry.id for one in self._slots() if one.entry and one.entry.id)
        newborn = self._owners()
        newborn += self._without_an_id()
        for slot, before in newborn:
            self._is_born(slot, before)
        self._corrections()
        self._learns()
        self._over()
        self._unseen()
        self._without_their_quotes()
        return self._settled()

    # The files, and which topic each is ----------------------------------------------------------

    def _open(self, pages: Collection[Page]) -> None:
        found = {one.file: one for one in sorted(pages, key=_archive_last)}
        self.unread = {
            **self.others,
            **{file: page.ids for file, page in found.items() if page.parts is None},
        }
        given = self._topics(found)
        for file, page in found.items():
            topic = given.get(file)
            if topic is None:
                topic = self._new_topic(page, set(given.values()))
                given[file] = topic
            self.sheets[topic] = self._sheet(page, topic)

    def _topics(self, found: Mapping[str, Page]) -> dict[str, str]:
        """Which file is which topic: the one it was, unless it says that it is another whose file
        is not there any more — which is how a file is renamed, also over another."""
        given: dict[str, str] = {}
        away: list[str] = []
        for topic, known in self.state.topics.items():
            page = found.get(known.file)
            if page is not None and (page.head is None or page.head.id == topic):
                given[known.file] = topic
            else:
                away.append(topic)
        for topic in away:
            for file, page in found.items():
                if file not in given and page.head is not None and page.head.id == topic:
                    given[file] = topic
                    break
        for topic in away:
            file = self.state.topics[topic].file
            if topic not in given.values() and file in found and file not in given:
                given[file] = topic
        return given

    def _new_topic(self, page: Page, taken: set[str]) -> str:
        """The id its first line has, when it is of nobody: a copy of a file is another topic."""
        taken = taken | set(self.state.topics)
        if page.head is not None and page.head.id not in taken:
            return page.head.id
        return new_id(self.ids, taken.__contains__, TOPIC_ID)

    def _sheet(self, page: Page, topic: str) -> _Sheet:
        known = self.state.topics.get(topic)
        base = known.version if known else 0
        head = page.head
        mine = head if head is not None and head.id == topic else None
        parts = list(page.parts or ())
        name, parts = self._name(page, topic, parts)
        sheet = _Sheet(
            file=page.file,
            topic=topic,
            name=name,
            parts=[],
            seal=page.seal,
            base=base,
            had=mine.version if mine else base,
            ending="\r\n" if parts and _raw(parts[0]).endswith("\r\n") else "\n",
            touched=known is None or known.seal != page.seal,
            dirty=page.late or head is None or head.name != name or head.id != topic,
            blind=page.parts is None,
            undated=known is not None and mine is None and page.parts is not None,
        )
        sheet.parts = [
            self._read_on(sheet, one) if isinstance(one, Entry) else one
            for one in parts
            if not isinstance(one, Head)
        ]
        return sheet

    def _read_on(self, sheet: _Sheet, entry: Entry) -> _Slot:
        """What an entry is on its sheet. A block with a forgotten id goes away. **A phrase nothing
        forgotten ever had is a new line of the person's**, written over it in an editor that was
        open: it stays, and what is under it does not, because it has the words of the one before.
        Where ELA has not the prints any more it cannot tell, and forgotten is forgotten."""
        slot = _Slot(sheet, entry)
        if entry.id not in self.state.forgotten:
            return slot
        if entry.id not in self.gone or any(one.had(entry.phrase) for one in self.gone.values()):
            slot.gone = sheet.dirty = True
        else:
            slot.entry = Entry(entry.raw, entry.line, entry.phrase)
        return slot

    def _name(
        self, page: Page, topic: str, parts: list[Head | Gap | Strange | Entry | Stopped]
    ) -> tuple[str, list[Head | Gap | Strange | Entry | Stopped]]:
        """The name of a topic, and its page without the line it was read from."""
        base = PurePosixPath(page.file)
        if page.head is not None:
            return page.head.name, parts
        first = parts[0] if parts else None
        if isinstance(first, Strange) and first.raw.startswith("# ") and first.raw.count("\n") < 2:
            title = first.raw[2:].strip()
            almost = _ALMOST_A_HEAD.fullmatch(title)
            if almost and almost[2].lower() in {topic, *self.state.topics}:
                title = almost[1].strip()
            if title:
                return title, parts[1:]
        before = self.leaves.get(topic)
        if before is not None and before.head is not None:
            return before.head.name, parts
        stem = "".join(one if one.isprintable() else " " for one in base.stem).strip()
        return ROLES.get(base.name, stem or _unnamed(topic)), parts

    def _files(self) -> Iterator[str]:
        return (one.file for one in self.sheets.values())

    # Whose each block is -------------------------------------------------------------------------

    def _slots(self) -> Iterator[_Slot]:
        for sheet in self.sheets.values():
            yield from sheet.slots

    def _owners(self) -> list[tuple[_Slot, Told | None]]:
        """One block for each id; what the others are. Returns the ones that are new memories, each
        with what its second line said before somebody copied it and changed the phrase."""
        newborn: list[tuple[_Slot, Told | None]] = []
        having: defaultdict[str, list[_Slot]] = defaultdict(list)
        for slot in self._slots():
            if slot.entry is not None and slot.entry.id is not None:
                having[slot.entry.id].append(slot)
        for identifier, slots in having.items():
            known = self.state.known.get(identifier)
            if known is None:
                own, prints = slots[0], frozenset({_plain(slots[0])})
                newborn.append((own, None))
                left: Mapping[str, int] = {}
                same = _plain
            else:
                own = min(slots, key=lambda one: self._distance(one, known))
                over = next((one for one in slots if self._is_half_gone(own, one, known)), None)
                if over is not None:
                    own.gone = own.sheet.dirty = True
                    own = over
                prints = frozenset({known.phrase, *known.before})
                left = known.left
                self._is_known(own, identifier, known)

                def same(slot: _Slot, key: str = known.key) -> str:
                    return print_of(key, _phrase(slot))

            for slot in slots:
                if slot is own or slot.gone:
                    continue
                if same(slot) not in prints:
                    newborn.append((slot, self._told_before(identifier, own)))
                elif self._says_more(slot, own, known):
                    why = _IS_OVER if own.sheet.archived else _ONE_OF_TWO
                    slot.why = why.format(file=own.sheet.file)
                elif self._is_moving(slot, own) or slot.sheet.had < left.get(slot.sheet.topic, 0):
                    slot.gone = slot.sheet.dirty = True
                else:
                    slot.why = _ONE_OF_TWO.format(file=own.sheet.file)
        return newborn

    def _distance(self, slot: _Slot, known: Known) -> tuple[bool, ...]:
        """How far a block is from being the one of a memory: the first of the smallest is."""
        over = self._is_over(slot.entry.told.lasts if slot.entry and slot.entry.told else None)
        return (
            print_of(known.key, _phrase(slot)) != known.phrase,
            slot.sheet.stale,
            slot.sheet.archived is not over,
            slot.sheet.topic != known.topic,
        )

    @staticmethod
    def _says_more(slot: _Slot, own: _Slot, known: Known | None) -> bool:
        """Whether a line under its phrase is neither what the one that is used says nor what ELA
        has known the memory by: somebody has written it, and it does not go away unread."""
        mine, used = slot.entry, own.entry
        assert mine is not None and used is not None  # they have an id
        key, under = (known.key, known.under) if known else ("", ())
        lines = set()
        if mine.told not in (None, used.told):
            lines.add(print_of_told(key, mine.told))
        if mine.use not in (None, used.use):
            lines.add(print_of_use(key, mine.use))
        return not lines <= {*under}

    def _is_moving(self, slot: _Slot, own: _Slot) -> bool:
        """ELA fell between writing the archive and taking the block out of its file."""
        told = slot.entry.told if slot.entry else None
        over = told is not None and self._is_over(told.lasts)
        return over and own.sheet.archived and not slot.sheet.archived

    def _is_half_gone(self, slot: _Slot, there: _Slot, known: Known) -> bool:
        """The same, of one that something newer has set aside: the block in its file is as ELA left
        it, without the end that the one in the archive says."""
        told = slot.entry.told if slot.entry else None
        over = there.entry.told if there.entry else None
        return (
            told is not None
            and over is not None
            and there.sheet.archived
            and not slot.sheet.archived
            and self._is_over(over.lasts)
            and replace(told, lasts=over.lasts) == over
            and print_of_told(known.key, told) == known.told
            and _phrase(there) == _phrase(slot)
        )

    def _is_over(self, lasts: Lasts | date | None) -> bool:
        return isinstance(lasts, date) and lasts < self.today

    def _told_before(self, identifier: str, own: _Slot) -> Told | None:
        before = self.last.get(identifier)
        return before.told if before else own.entry.told if own.entry else None

    def _without_an_id(self) -> list[tuple[_Slot, Told | None]]:
        """Lines that have no id: one ELA had given it to, and the editor never saw it, or a new
        one."""
        newborn: list[tuple[_Slot, Told | None]] = []
        free = {one: known for one, known in self.state.known.items() if one not in self.owned}
        for slot in self._slots():
            if slot.entry is None or slot.entry.id is not None:
                continue
            for identifier, known in sorted(
                free.items(), key=lambda one: one[1].topic != slot.sheet.topic
            ):
                told = print_of(known.key, slot.entry.phrase)
                old = told in known.before and (slot.sheet.stale or told == known.lost)
                if told == known.phrase or old:
                    self._is_known(slot, identifier, known)
                    del free[identifier]
                    break
            else:
                newborn.append((slot, None))
        return newborn

    def _is_known(self, slot: _Slot, identifier: str, known: Known) -> None:
        """This block is that memory: what it says now. **What it says of before, in a save of an
        editor opened before or in a file nobody has touched since, is not said now**: neither a
        phrase nor a line under it."""
        entry = slot.entry
        assert entry is not None  # only what is read has an id to be known by
        self.owned[identifier] = slot
        printed = print_of(known.key, entry.phrase)
        before = self.last.get(identifier)
        told, use = entry.told, entry.use
        not_now = slot.sheet.stale or not slot.sheet.touched
        old = known.under if not_now else ()
        half = entry.id is None and not entry.raw.endswith("\n")
        if before is not None:
            if half:
                told, use = self._without_a_cut_line(slot, known, before)
            if told is None or print_of_told(known.key, told) in old:
                told = before.told
            if use is None or print_of_use(known.key, use) in old:
                use = before.use
        elif told is not None and (half or print_of_told(known.key, told) in old):
            told = self._not_the_last(told, known)
        use = use or Use()
        if printed == known.phrase:
            slot.memory = Memory.of(identifier, entry.phrase, told or self._untold(known), use)
        elif printed in known.before and (not_now or printed == known.lost):
            if before is not None and print_of(known.key, before.phrase) == known.phrase:
                slot.memory = Memory.of(identifier, before.phrase, told or before.told, use)
            else:
                slot.why, slot.lost = _LOST, identifier
                self.known[identifier] = replace(known, topic=slot.sheet.topic, lost=printed)
                del self.owned[identifier]
                self.held.add(identifier)
        else:
            was = before.told if before else None
            if was is None and told is not None and print_of_told(known.key, told) == known.told:
                was = told
            told = self._rephrased(told or self._untold(known), was)
            slot.memory = Memory.of(identifier, entry.phrase, told, use)

    @staticmethod
    def _without_a_cut_line(
        slot: _Slot, known: Known, before: Memory
    ) -> tuple[Told | None, Use | None]:
        """What there is under a phrase **where the file ends there, with neither an end of line nor
        the id**: an editor may still be writing it. The last line is not a correction if it is the
        beginning of the one the memory has; if it is not, it is what the person says. **In an older
        save a second line may be the beginning of one of before**, of which ELA has only the print:
        a line it can read may lack only that it is delicate, and the print says whether it did."""
        assert slot.entry is not None  # who calls has read it
        told, use = slot.entry.told, slot.entry.use
        if use is not None:
            if use_line(before.use).startswith(use_line(use)):
                use = None
        elif told is not None:
            if told_line(before.told).startswith(told_line(told)):
                told = None
            elif slot.sheet.stale:
                whole = print_of_told(known.key, replace(told, delicate=True))
                told = None if whole in known.under else told
        return told, use

    def _not_the_last(self, told: Told, known: Known) -> Told:
        """A second line of before, or of a block that may be half written, when ELA has not the
        words of the last one: what the person had changed nobody can say, and in the doubt it is
        delicate."""
        last = print_of_told(known.key, told) == known.told
        return told if last else replace(told, delicate=True)

    def _untold(self, known: Known) -> Told:
        """What a line alone is worth, when it is of a memory ELA has only the prints of."""
        told = Told.today(self.today)
        if not known.read:
            return told
        return replace(told, source=Source.READ, sure=Sure.UNRELIABLE, where=_NOWHERE)

    def _rephrased(self, told: Told, was: Told | None) -> Told:
        """The second line of a phrase that is not the one it was written for: what the person
        changed of it is what they wrote, and the rest is today's (ADR 0087 §3)."""
        delicate = told.delicate or was is None or not was.delicate
        if told.source is Source.READ or was is None:
            return replace(told, delicate=delicate)
        return Told(
            source=Source.SAID,
            day=told.day if told.day != was.day else self.today,
            lasts=told.lasts,
            sure=told.sure if told.sure is not was.sure else Sure.KNOWN,
            delicate=delicate,
            quote=told.quote if told.quote != was.quote else None,
        )

    def _is_born(self, slot: _Slot, before: Told | None) -> None:
        entry = slot.entry
        assert entry is not None  # only what is read is born here
        if not self.writes:
            slot.why = _CANNOT
            return
        identifier = entry.id
        if identifier is None or identifier in self.known:
            identifier = new_id(self.ids, self.taken.__contains__, MEMORY_ID)
            self.taken.add(identifier)
        told = entry.told or before or Told.today(self.today)
        if before is not None:
            told = self._rephrased(told, before)
        slot.memory = Memory.of(identifier, entry.phrase, told, entry.use or Use())
        self._is_new(identifier, slot, slot.sheet.had)

    def _is_new(self, identifier: str, slot: _Slot, since: int) -> None:
        """Its prints are written when everything is settled."""
        self.owned[identifier] = slot
        self.known[identifier] = Known(
            topic=slot.sheet.topic,
            since=since,
            key=self.ids.new_uuid().hex,
            phrase="",
            told="",
            born=self.today,
        )

    # What ELA has learned ------------------------------------------------------------------------

    def _learns(self) -> None:
        """Each at the end of the file of its topic, or of the last of ELA's own where that one
        cannot be read. **One that is there already was written by a round that was cut**: it is
        the same memory, and has the words its file says."""
        if self.lesson is None or not self.writes:
            return
        in_use = [one.memory for one in self.owned.values() if not one.sheet.archived]
        always = sum(one.use.always for one in in_use if one is not None)
        for one in self.lesson.born:
            memory = one.memory
            slot = self.owned.get(memory.id)
            if slot is None:
                sheet = self._sheet_of(one.role) or self._sheet_of([*ROLES][-1])
                if sheet is None:
                    continue
                if memory.use.always and always >= MOST_ALWAYS:
                    memory = replace(memory, use=replace(memory.use, always=False))
                always += memory.use.always
                slot = sheet.add(memory)
                self._is_new(memory.id, slot, sheet.next)
            slot.by_gesture = True
            self.known[memory.id] = replace(
                self.known[memory.id], source=self.lesson.source, shares=one.shares
            )

    def _sheet_of(self, role: str) -> _Sheet | None:
        """The file of one of ELA's own topics, whatever it is called now; a new one where there is
        none. ``None`` where it is there and ELA cannot read it, and where it is not and the state
        remembers it: ELA is asking about what was in it, and who puts that back has the file as it
        was, notes too."""
        topic = next((one for one, its in self.state.topics.items() if its.role == role), None)
        sheet = self.sheets.get(topic or "") or next(
            (one for one in self.sheets.values() if one.file == role), None
        )
        if sheet is not None:
            return None if sheet.blind else sheet
        if topic is not None:
            return None
        taken = {*self.sheets, *self.state.topics}
        topic = new_id(self.ids, taken.__contains__, TOPIC_ID)
        file = f"{_NEUTRAL}{topic}.md" if self._is_taken(role) else role
        self.sheets[topic] = _Sheet(file, topic, ROLES[role], [], None, 0, 0, "\n")
        return self.sheets[topic]

    def _is_taken(self, file: str) -> bool:
        return _place(file) in {_place(one) for one in self._files()} | self.occupied

    def _without_their_quotes(self) -> None:
        """Where the quote was taken away it is taken away again, whoever brought it back: also from
        a block that has the id and is not the one ELA uses, or that is another memory now."""
        for slot in self._slots():
            identifier = slot.entry.id if slot.entry and slot.entry.id else None
            identifier = identifier or (slot.memory.id if slot.memory else "")
            known = self.state.known.get(identifier)
            memory = slot.memory or (slot.entry.memory if slot.entry else None)
            if known is not None and known.unquoted and memory is not None and memory.quote:
                slot.memory = replace(memory, quote=None)

    # What the person asks, and what the day brings -----------------------------------------------

    def _corrections(self) -> None:
        """A phrase said over another is written only over that one: whoever wrote a third in the
        meantime has not been read by who said it."""
        for identifier, said in self.change.items():
            slot = self.owned.get(identifier) or self._lost(identifier)
            if slot is not None and slot.memory == said.was:
                slot.memory, slot.why, slot.lost, slot.by_gesture = said.now, None, None, True
                self.owned[identifier] = slot

    def _lost(self, identifier: str) -> _Slot | None:
        """The block of a memory whose correction ELA has no words of."""
        return next((one for one in self._slots() if one.lost == identifier), None)

    def _over(self) -> None:
        """From the day after its last a memory is in the archive: written there first."""
        if not self.writes:
            return
        for identifier, slot in list(self.owned.items()):
            memory, sheet = slot.memory, slot.sheet
            if memory is None or sheet.archived or not memory.is_over(self.today):
                continue
            archive = self._archive_of(sheet)
            if archive is None or archive.blind:
                slot.why = _NO_PLACE
                continue
            slot.gone = sheet.dirty = True
            self.owned[identifier] = archive.add(memory)

    def _archive_of(self, sheet: _Sheet) -> _Sheet | None:
        file = ARCHIVE + sheet.file
        for one in self.sheets.values():
            if _place(one.file) == _place(file):
                return one
        if _place(file) in self.occupied:
            return None
        taken = {*self.sheets, *self.state.topics}
        topic = new_id(self.ids, taken.__contains__, TOPIC_ID)
        self.sheets[topic] = _Sheet(file, topic, sheet.name, [], None, 0, 0, sheet.ending)
        return self.sheets[topic]

    # What is not there ---------------------------------------------------------------------------

    def _unseen(self) -> None:
        """The memories that are on no page. **Before one is said to be missing its id is looked
        for in every file**, the ones ELA does not read too."""
        self._look_everywhere()
        newly: list[str] = []
        for identifier in sorted(self.state.known):
            if identifier in self.owned or identifier in self.held or identifier in self.elsewhere:
                continue
            sheet = self.sheets.get(self.state.known[identifier].topic)
            if self.writes and self._comes_back(identifier, sheet):
                self._put_back(identifier, sheet)
            elif identifier in self.state.missing:
                self.missing[identifier] = self.state.missing[identifier]
            else:
                newly.append(identifier)
        if newly:
            self._are_missing(newly)

    def _look_everywhere(self) -> None:
        for sheet in self.sheets.values():
            for part in sheet.parts:
                if isinstance(part, Strange | Stopped):
                    self.held.update(_ids_of(part))
        unseen = {one for one in self.state.known if one not in self.owned} - self.held
        for sheet in self.sheets.values():
            if sheet.blind:
                for identifier in unseen:
                    if self.state.known[identifier].topic == sheet.topic:
                        self.elsewhere[identifier] = sheet.file
        for file, ids in self.unread.items():
            for identifier in unseen & (ids or frozenset()):
                self.elsewhere.setdefault(identifier, file)

    def _comes_back(self, identifier: str, sheet: _Sheet | None) -> bool:
        """Whether its block goes back: the person asks for it, or the editor that saved the file
        without it was opened before it was there."""
        if identifier not in self.seen:
            return False
        if identifier in self.back:
            return True
        later = sheet is not None and self.state.known[identifier].since > sheet.had
        return later and identifier not in self.state.missing

    def _put_back(self, identifier: str, sheet: _Sheet | None) -> None:
        asked = identifier in self.back
        known = self.state.known[identifier]
        if sheet is None:
            sheet = self.sheets.get(known.topic) or self._file_again(known.topic)
        slot = next((one for one in sheet.slots if one.entry and one.entry.id == identifier), None)
        if slot is None:
            slot = sheet.add(self.seen[identifier])
        slot.memory = self.seen[identifier]
        slot.since = sheet.next if asked else known.since
        self.owned[identifier] = slot

    def _file_again(self, topic: str) -> _Sheet:
        """A file that is not there any more, as ELA last read it, with only the blocks that go
        back."""
        known = self.state.topics[topic]
        page = self.leaves.get(topic, Page(known.file, "", (), frozenset()))
        sheet = self._sheet(page, topic)
        if self._is_taken(known.file):
            sheet.file = str(PurePosixPath(known.file).with_name(f"{_NEUTRAL}{topic}.md"))
        else:
            sheet.file = known.file
        sheet.seal, sheet.had = None, sheet.base
        for slot in sheet.slots:
            slot.gone = not (slot.entry and slot.entry.id in self.back)
        self.sheets[topic] = sheet
        return sheet

    def _are_missing(self, newly: list[str]) -> None:
        """What a save took away: a gesture of the person's, or a mistake to ask about."""
        blind = any(ids is None for ids in self.unread.values()) or not self.writes
        by_topic = Counter(self.state.known[one].topic for one in newly)
        sizes = Counter(
            known.topic
            for one, known in self.state.known.items()
            if one not in self.state.missing and one not in self.elsewhere
        )
        for identifier in newly:
            known = self.state.known[identifier]
            sheet = self.sheets.get(known.topic)
            asks = (
                blind
                or sheet is None
                or sheet.undated
                or known.since > sheet.had  # taken away by nobody, and ELA has not its words
                or len(newly) > MOST_AT_ONCE
                or (by_topic[known.topic] > 1 and by_topic[known.topic] * 2 >= sizes[known.topic])
            )
            self.missing[identifier] = Missing(self.now, asks)

    # What to write -------------------------------------------------------------------------------

    def _settled(self) -> Settled:
        writes = []
        topics: dict[str, Topic] = {}
        for sheet in sorted(self.sheets.values(), key=lambda one: not one.archived):
            known = self.state.topics.get(sheet.topic)
            if sheet.blind:
                if known is not None:
                    topics[sheet.topic] = replace(known, file=sheet.file)
                continue
            changed = any(one.entry is None or one.text("") != one.entry.raw for one in sheet.slots)
            if self.writes and (sheet.touched or sheet.dirty or changed or sheet.seal is None):
                data = sheet.text(sheet.next).encode(errors="surrogatepass")
                writes.append(Write(sheet.file, data, sheet.seal))
                role = known.role if known is not None else None
                topics[sheet.topic] = Topic(sheet.file, sheet.next, seal_of(data), role)
            elif known is not None:
                topics[sheet.topic] = replace(known, file=sheet.file)
        for identifier, slot in self.owned.items():
            self._record(identifier, slot, topics)
        gone = {one.topic for one in self.known.values()} - set(topics)
        topics |= {one: self.state.topics[one] for one in gone if one in self.state.topics}
        topics = self._with_roles(topics)
        state = replace(
            self.state,
            known=self.known,
            topics=topics,
            missing=self.missing,
            kept_out=self.state.kept_out + (self.lesson.kept_out if self.lesson else 0),
        )
        return Settled(
            writes=tuple(writes),
            state=state if self.writes else self.state,
            items=tuple(self._items()),
            topics=tuple(self._topics_seen()),
            away=tuple(self._topics_away()),
            strange=tuple(self._strange()),
            stopped=tuple(
                self._not_used(sheet, one)
                for sheet in self.sheets.values()
                for one in sheet.parts
                if isinstance(one, Stopped)
            ),
            absent=tuple(self._absent()),
            elsewhere=tuple(
                Place(one, said_of(file)) for one, file in sorted(self.elsewhere.items())
            ),
        )

    def _with_roles(self, topics: Mapping[str, Topic]) -> dict[str, Topic]:
        """Which file is each of ELA's own topics: the one it was, or else the one with its name,
        or the one that says it in its first line — a state of the first block does not say which.
        One file each, and none in the archive, where nothing is born. A file that is not there
        now is still the one it was, until another is."""
        here = sorted(
            (one for one in self.sheets.values() if one.topic in topics and not one.archived),
            key=lambda one: one.file,
        )
        mine: dict[str, str] = {}
        by_name = {name: role for role, name in ROLES.items()}
        for role_of in (
            lambda one: topics[one.topic].role,
            lambda one: one.file if one.file in ROLES else None,
            lambda one: by_name.get(one.name),
        ):
            for sheet in here:
                role = role_of(sheet)
                if role is not None and sheet.topic not in mine and role not in mine.values():
                    mine[sheet.topic] = role
        away = {
            topic: one.role
            for topic, one in topics.items()
            if topic not in self.sheets and one.role not in mine.values()
        }
        return {
            topic: replace(one, role=mine.get(topic, away.get(topic)))
            for topic, one in topics.items()
        }

    def _record(self, identifier: str, slot: _Slot, topics: Mapping[str, Topic]) -> None:
        """What the state keeps of a memory: where it is, since when, and the prints."""
        known, memory = self.known[identifier], slot.memory
        assert memory is not None  # who has no words is not among the owned
        phrase = print_of(known.key, memory.phrase)
        changed = phrase != known.phrase
        old = dict.fromkeys((*known.before, known.phrase))
        topic = slot.sheet.topic
        moved = known.topic != topic
        left = dict(known.left)
        if moved and known.topic in topics:
            left[known.topic] = topics[known.topic].version
        since = slot.since if slot.since is not None else slot.sheet.had if moved else known.since
        told = print_of_told(known.key, memory.told)
        under = (*known.under, told, print_of_use(known.key, memory.use))
        self.known[identifier] = replace(
            known,
            topic=topic,
            left={one: version for one, version in left.items() if one != topic},
            since=since,
            phrase=phrase,
            told=told,
            before=tuple(one for one in old if one not in {"", phrase}),
            under=tuple(dict.fromkeys(under)),
            by_file=not slot.by_gesture if changed else known.by_file,
            read=memory.source is Source.READ,
            lost=None,
        )

    # What there is to see ------------------------------------------------------------------------

    def _items(self) -> Iterator[Item]:
        for identifier, slot in self.owned.items():
            if slot.memory is None or (slot.memory.is_over(self.today) and not slot.sheet.archived):
                continue
            known, sheet = self.known[identifier], slot.sheet
            yield Item(slot.memory, sheet.topic, sheet.name, sheet.file, known.by_file, known.born)

    def _topics_seen(self) -> Iterator[TopicSeen]:
        order = list(ROLES)
        for sheet in sorted(
            self.sheets.values(),
            key=lambda one: (
                order.index(one.file) if one.file in ROLES else len(order),
                one.name.casefold(),
                one.file,
            ),
        ):
            yield TopicSeen(sheet.topic, sheet.name, sheet.file)

    def _topics_away(self) -> Iterator[TopicSeen]:
        for topic, known in self.state.topics.items():
            if topic not in self.sheets:
                page = self.leaves.get(topic)
                head = page.head if page is not None else None
                yield TopicSeen(topic, head.name if head else "", known.file)

    def _strange(self) -> Iterator[Shown]:
        for sheet in self.sheets.values():
            if sheet.blind:
                yield Shown(sheet.file, 1, _NOT_TEXT)
            for part in sheet.parts:
                if isinstance(part, Strange):
                    yield self._not_used(sheet, part)
                elif isinstance(part, _Slot) and part.entry:
                    if part.why:
                        yield Shown(sheet.file, part.entry.line, part.why, part.lost)
                    elif part.entry.id in self.state.forgotten:  # there still: ELA cannot write
                        yield Shown(sheet.file, part.entry.line, _GONE_THERE)

    def _not_used(self, sheet: _Sheet, part: Strange | Stopped) -> Shown:
        """Why ELA does not use a place, and which memories are there: one that was forgotten, one
        it knows and is nowhere else."""
        ids, why = _ids_of(part), part.why
        there = ids & self.state.known.keys() - self.owned.keys()
        more = (_MORE_THERE if len(there) > 1 else _ONE_THERE) if there else ""
        if ids & self.state.forgotten:
            why = _GONE_THERE if isinstance(part, Strange) else f"{why}; {_GONE_THERE}"
        elif not part.raw.startswith("- ") and there == {id_at_the_end(part.raw)}:
            more += _REST_THERE
        return Shown(sheet.file, part.line, why + more)

    def _absent(self) -> Iterator[Absent]:
        """Where ELA cannot write it cannot forget either, and the ten minutes have no end."""
        topics = [*self._topics_seen(), *self._topics_away()]
        for identifier, missing in sorted(self.missing.items()):
            words = self.seen.get(identifier)
            asks = missing.asks or not self.writes
            yield Absent(
                id=identifier,
                phrase=words.phrase if words else None,
                asks=asks,
                forgets_at=None if asks else missing.since + WAIT,
                named=named_by(words, topics) if words else (),
            )


def _place(file: str) -> str:
    """A name as a disk that does not tell ``Gusti.md`` from ``gusti.md`` takes it."""
    return unicodedata.normalize("NFC", file).casefold()


def _archive_last(page: Page) -> tuple[bool, str]:
    return page.file.startswith(ARCHIVE), page.file


def _ids_of(part: Strange | Stopped) -> frozenset[str]:
    return ids_in(part.raw.encode(errors="surrogatepass"))


def _raw(part: Head | Gap | Strange | Entry | Stopped) -> str:
    return part.raw


def _phrase(slot: _Slot) -> str:
    return slot.entry.phrase if slot.entry else ""


def _plain(slot: _Slot) -> str:
    return " ".join(_phrase(slot).split())
