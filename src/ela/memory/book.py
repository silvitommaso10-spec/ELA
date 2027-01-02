"""The memory, and the one hand of ELA's on its files (M15.4, ADR 0087 §4, §5).

:class:`Book` is the only caller of :class:`~ela.ports.MemoryFiles`, and every reading and every
gesture goes through one road, :meth:`Book.look`: what changed is read, :func:`~ela.memory.hand.
settle` says what to write, it is written, and then it is looked at again **until there is nothing
left to write**. So what the person is shown is never a plan: it is what is on the disk.

It is synchronous, and of one thread at a time: :class:`~ela.memory.room.MemoryRoom` holds the lock.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import PurePosixPath
from typing import Final

from ela.memory.forms import form_of_a_secret
from ela.memory.hand import (
    FIXED,
    Absent,
    Correction,
    Item,
    Lesson,
    Newborn,
    Page,
    Place,
    Settled,
    Shown,
    Stopped,
    TopicSeen,
    has_a_long_name,
    has_an_odd_name,
    ids_in,
    is_a_page,
    named_by,
    page_of,
    said_of,
    settle,
)
from ela.memory.index import Index, terms
from ela.memory.learning import Answer, Fell, read_answer, read_over
from ela.memory.model import OUT_FOR, Memory, MemoryRefused, Presence, Refusal, Source, Told, Use
from ela.memory.sources import Said, Sources
from ela.memory.state import (
    MEMORY_ID,
    STATE,
    TOPIC_ID,
    Known,
    State,
    StateTooNew,
    StateUnreadable,
    Topic,
    new_id,
    print_of,
    seal_of,
)
from ela.memory.written import Entry, Strange, block, first_line, is_a_phrase
from ela.ports import MOST_READ, FileStamp, IdGenerator, MemoryFiles

__all__ = [
    "Beside",
    "Book",
    "Forgotten",
    "Found",
    "Held",
    "Learnt",
    "Near",
    "One",
    "Overview",
    "TakenOver",
    "born",
    "seen_of",
]

FRESH_FOR: Final = timedelta(days=7)
MOST_FOUND: Final = 20
MOST_ALIKE: Final = 8
"""How many a search shows, and how many the page of a memory: of the ones in use, and as many of
the archive's. What is left out is counted."""
MOST_NEAR: Final = 8
"""How many older memories a new one is put beside: what was measured."""
_TRIES: Final = 50
"""How many times a look starts again because somebody was writing: more, and it is not a race."""
_A_WORD: Final = re.compile(r"\w+")
_CAME_OUT: Final = ".uscito."
_GOING_IN: Final = ".nuovo."
_INSIDE: Final = re.compile(r"\.nuovo\.[0-9]+\..+", re.DOTALL)
_OUTSIDE: Final = re.compile(
    r"\.uscito\.(?P<read>[0-9a-f]*)-(?P<wrote>[0-9a-f]*)(?:-(?P<version>[0-9]+))?"
    r"\.(?P<rest>[0-9]+\.(?P<file>.+))",
    re.DOTALL,
)
"""The name of what came out: what ELA had read in that file, what it wrote there, and the version
it had. **No version where what ELA wrote was a late save**, which may have what the file had not:
after a fall nothing says what was in it."""
_ASIDE: Final = ".non-letto"
_WHY_ASIDE: Final = (
    "è un salvataggio che ELA ha messo da parte: riprendi ciò che ti serve, e poi togli il file"
)
_WHY_LATE: Final = (
    "ha un salvataggio che ELA non ha ancora potuto unire: guarda se il file è bloccato, o se il "
    "disco è pieno"
)
_WHY_LONG: Final = "ha un nome troppo lungo perché ELA possa scriverci: accorcialo"
_WHY_ODD: Final = "ha un nome che non è un testo, e ELA non può scriverlo: cambialo"


@dataclass(frozen=True, slots=True)
class Out:
    """A file that came out: whose place it had, what was in it, and when to look again."""

    file: str
    seal: str | None
    """``None`` while it is the only copy of what a person saved: until it is back in its place."""
    due: datetime
    version: int = 0
    """The one its first line had: a save of an older one is of a window that never saw it."""
    strange: frozenset[str] = frozenset()
    """The seals of what was in it and ELA does not use. **A save that arrives there without them
    has taken them away**, or was still being written: it is not what ELA has to keep from it."""
    doubt: str | None = None
    """The seal of a save that could not be put in its place, the last time it was looked at."""


@dataclass(frozen=True, slots=True)
class Overview:
    """The memory from above: how many, and what waits for the person."""

    topics: tuple[TopicSeen, ...]
    counts: Mapping[str, int]
    """How many are in use in each topic that has some."""
    total: int
    fresh: int
    by_file: int
    strange: tuple[Shown, ...]
    stopped: tuple[Shown, ...]
    absent: tuple[Absent, ...]
    elsewhere: tuple[Place, ...]
    refuses: Refusal | None
    """Why ELA does not write in the files now, where it does not."""
    waiting: int = 0
    """How many things the person said ELA has still to learn from."""
    lost: int = 0
    """How many taught it nothing, since the memory was opened, because something went wrong."""
    thrown: int = 0
    """How many a «dimentica» threw away, since then."""
    kept_out: int = 0
    """How many memories it would have learned had the form of a secret, since it was born."""

    @property
    def writes(self) -> bool:
        return self.refuses is None


@dataclass(frozen=True, slots=True)
class Found:
    """What has the words: what is in use and then what is in the archive, the first of each, and
    how many more there are."""

    items: tuple[Item, ...]
    more: int
    more_archived: int


@dataclass(frozen=True, slots=True)
class One:
    """One memory, and the others that have its words."""

    item: Item
    others: Found
    named: tuple[str, ...]
    """The files whose name has a word of it, or the name of whose topic has: a «dimentica» leaves
    them as they are."""
    writes: bool
    """Whether it can be corrected or forgotten now."""

    @property
    def memory(self) -> Memory:
        return self.item.memory

    @property
    def seen(self) -> str:
        return seen_of(self.item.memory)


@dataclass(frozen=True, slots=True)
class Forgotten:
    """What a «dimentica» did not reach — the files that still have the block, and that ELA does not
    read —, and what it took with it: how many things the person had said that ELA was still to
    learn from."""

    left_in: tuple[str, ...]
    thrown: int = 0


@dataclass(frozen=True, slots=True)
class Learnt:
    """What came of one thing that was said: ids, codes and numbers."""

    born: tuple[str, ...]
    fallen: tuple[Fell, ...]
    unlisted: int
    """How many were said to fill something that is not one of the things their topic has."""


@dataclass(frozen=True, slots=True)
class Beside:
    """A memory as it leaves to be put beside another, and what tells whether it is still that."""

    id: str
    phrase: str
    day: date
    seen: str


@dataclass(frozen=True, slots=True)
class Near:
    """What ELA has just learned, and the older ones it could take the place of."""

    new: Beside
    older: tuple[Beside, ...]


@dataclass(frozen=True, slots=True)
class TakenOver:
    """What a model said is over, and ELA has set aside: ids and numbers."""

    over: tuple[str, ...]
    unlisted: int
    """How many numbers were of none of the older ones."""
    changed: int
    """How many of them were not what they were any more, and stay as they are."""


@dataclass(slots=True)
class Held:
    """Everything a memory is in the process: what a «dimentica» has to go through."""

    state: State
    pages: dict[str, Page] = field(default_factory=dict)
    others: dict[str, frozenset[str] | None] = field(default_factory=dict)
    stamps: dict[str, FileStamp] = field(default_factory=dict)
    last: dict[str, Memory] = field(default_factory=dict)
    """The words of each memory, as the state has their print: what a file says now is judged over
    them."""
    seen: dict[str, Memory] = field(default_factory=dict)
    """The ones that were read last: what is missing when its block goes away, and what goes back.
    They are others only where ELA could not write."""
    gone: dict[str, Known] = field(default_factory=dict)
    """What ELA knew of the ones forgotten since it opened the memory: a key and prints, no word,
    and only here. With it a new phrase somebody writes over one is told from the one of before."""
    leaves: dict[str, Page] = field(default_factory=dict)
    settled: Settled | None = None
    used: Index = field(default_factory=Index)
    archive: Index = field(default_factory=Index)
    outs: dict[str, Out] = field(default_factory=dict)
    removed: dict[str, Out] = field(default_factory=dict)
    """The ones that are not there any more: an editor may save there again, and make one."""
    sources: Sources = field(default_factory=Sources)


def _words_of(quote: str | None) -> str:
    """The words of a quote one after the other, with a space at each end; nothing, when they say
    nothing."""
    if quote is None or not terms(quote):
        return ""
    return f" {' '.join(_A_WORD.findall(unicodedata.normalize('NFC', quote).casefold()))} "


def _one_in_the_other(quote: str, others: Collection[str]) -> bool:
    return bool(quote) and any(quote in one or one in quote for one in others)


def seen_of(memory: Memory) -> str:
    """What tells whether a memory is still the one somebody read."""
    return sha256(block(memory).encode(errors="surrogatepass")).hexdigest()[:16]


def _beside(memory: Memory) -> Beside:
    return Beside(memory.id, memory.phrase, memory.day, seen_of(memory))


def born(files: MemoryFiles, ela_id: str, *, ids: IdGenerator) -> None:
    """The folder, the seven topics and the state, which comes last: without it the folder is not a
    memory yet, and doing this again finishes it."""
    files.make()
    if not files.can_exchange():
        raise MemoryRefused(Refusal.CANNOT_WRITE)
    topics: dict[str, Topic] = {}
    for file, name in FIXED.items():
        topic = new_id(ids, topics.__contains__, TOPIC_ID)
        data = first_line(name, topic, 1).encode()
        if files.put(file, data):
            topics[topic] = Topic(file, 1, seal_of(data), role=file)
    if not files.put(STATE, State(ela_id, topics=topics).data):
        _state_of(files, ela_id)


def _state_of(files: MemoryFiles, ela_id: str) -> State:
    """The state of this ELA's folder, or why it is not opened."""
    data = files.read(STATE)
    try:
        state = State.of(data or b"")
    except StateTooNew as wrong:
        raise MemoryRefused(Refusal.NEWER_STATE) from wrong
    except StateUnreadable as wrong:
        raise MemoryRefused(Refusal.UNREADABLE_STATE) from wrong
    if state.ela != ela_id:
        raise MemoryRefused(Refusal.ANOTHER_S_FOLDER)
    return state


class Book:
    """The memory of one person, on one folder."""

    def __init__(
        self,
        files: MemoryFiles,
        state: State,
        *,
        ids: IdGenerator,
        has_a_key: Callable[[bytes], bool],
        writes: bool,
    ) -> None:
        self._files = files
        self._ids = ids
        self._has_a_key = has_a_key
        self._refuses = None if writes else Refusal.CANNOT_WRITE
        """Why ELA does not write in the files, until it is asked again; ``None`` where it does."""
        self._held = Held(state)
        self._gone = False
        self._taken_up = False
        """Whether what a fall had left beside the files was looked at."""
        self._still = False
        """Whether the last look ended with nothing to do, on the stamps that are held."""
        self._day: date | None = None

    @classmethod
    def opened(
        cls,
        files: MemoryFiles,
        ela_id: str,
        *,
        ids: IdGenerator,
        has_a_key: Callable[[bytes], bool],
        now: datetime,
    ) -> Book:
        """The memory that is in the folder, with what a fall had left half done taken up."""
        if files.look() is None:
            raise MemoryRefused(Refusal.FOLDER_GONE)
        state = _state_of(files, ela_id)
        book = cls(files, state, ids=ids, has_a_key=has_a_key, writes=files.can_exchange())
        book.look(now)
        return book

    # What there is -------------------------------------------------------------------------------

    @property
    def _writes(self) -> bool:
        return self._refuses is None

    @property
    def gone(self) -> bool:
        """Whether the folder was not there at the last look."""
        return self._gone

    def held(self) -> Held:
        return self._held

    def in_use(self) -> tuple[Item, ...]:
        return tuple(one for one in self._items() if not one.archived)

    def in_the_archive(self) -> tuple[Item, ...]:
        return tuple(one for one in self._items() if one.archived)

    def forgotten(self, identifier: str) -> bool:
        return identifier in self._held.state.forgotten

    def were_cut(self, sources: Collection[str]) -> None:
        """What ELA was learning from when it was closed is lost, **but for the ones it had learned
        from already**: the state says where a memory comes from."""
        learned = {one.source for one in self._held.state.known.values()}
        self._held.sources.lost += len({*sources} - learned)

    def presence(self, identifier: str, now: datetime) -> Presence:
        """What there is of it, whatever it says: one whose block is missing is there, because
        nothing is decided yet."""
        self.look(now)
        if self.forgotten(identifier):
            return Presence.TAKEN
        if identifier not in self._held.state.known:
            return Presence.NEVER
        over = any(one.memory.id == identifier for one in self.in_the_archive())
        return Presence.OVER if over else Presence.THERE

    def overview(self, now: datetime) -> Overview:
        self._ask_the_disk()
        self.look(now)
        settled, used = self._settled, self.in_use()
        return Overview(
            topics=tuple(one for one in settled.topics if not one.archived),
            counts=Counter(one.topic for one in used),
            total=len(used),
            fresh=sum(_day_of(now) - one.born < FRESH_FOR for one in used),
            by_file=sum(one.by_file for one in used),
            strange=(*settled.strange, *self._beside()),
            stopped=settled.stopped,
            absent=settled.absent,
            elsewhere=settled.elsewhere,
            refuses=Refusal.FOLDER_GONE if self._gone else self._refuses,
            waiting=len(self._held.sources.waiting),
            lost=self._held.sources.lost,
            thrown=self._held.sources.thrown,
            kept_out=self._held.state.kept_out,
        )

    def topic(self, identifier: str, now: datetime) -> tuple[TopicSeen, tuple[Item, ...]]:
        """What is in one file, the archive's too."""
        self._ask_the_disk()
        self.look(now)
        for topic in self._settled.topics:
            if topic.id == identifier:
                return topic, tuple(one for one in self._items() if one.topic == identifier)
        raise MemoryRefused(Refusal.UNKNOWN)

    def one(self, identifier: str, now: datetime) -> One:
        """A memory, with the others that have its words: what a person looks at before they
        forget."""
        self._ask_the_disk()
        self.look(now)
        item = self._item(identifier)
        others = self._found(item.memory.phrase, MOST_ALIKE, archive=True, but=identifier)
        topics = (*self._settled.topics, *self._settled.away)
        return One(item, others, named_by(item.memory, topics), self._writes)

    def search(self, words: str, *, archive: bool) -> Found:
        """What has one of the words, as of the last look; the archive only when it is asked."""
        return self._found(words, MOST_FOUND, archive=archive)

    def _found(self, words: str, most: int, *, archive: bool, but: str | None = None) -> Found:
        used = [one.id for one in self._held.used.find(words) if one.id != but]
        over = [one.id for one in self._held.archive.find(words) if one.id != but and archive]
        where = {one.memory.id: one for one in self._items()}
        return Found(
            tuple(where[one] for one in (*used[:most], *over[:most])),
            more=len(used[most:]),
            more_archived=len(over[most:]),
        )

    # The gestures --------------------------------------------------------------------------------

    def correct(
        self, identifier: str, phrase: str, now: datetime, *, seen: str | None = None
    ) -> None:
        """The person says it now, in these words: whatever it was, it is theirs. **Over the phrase
        they had before their eyes, and no other**: one that changed since is shown to them."""
        self._ask_the_disk()
        self.look(now)
        self._can_write()
        phrase = phrase.strip()
        if not is_a_phrase(phrase):
            raise MemoryRefused(Refusal.NOT_A_PHRASE)
        if form_of_a_secret(phrase, self._has_a_key) is not None:
            raise MemoryRefused(Refusal.KEPT_OUT)
        known = self._held.state.known.get(identifier)
        if known is None or known.lost is None:
            was = before = self._item(identifier).memory
            self._is_the_one(before, seen)
        else:
            was, before = None, self._lost_one(identifier, known)
        said = before.said_now(phrase, _day_of(now))
        self._settle(now, change={identifier: Correction(was, said)})
        if self._item(identifier).memory != said:
            raise MemoryRefused(Refusal.CHANGED)

    def forget(
        self,
        ids: Collection[str],
        now: datetime,
        *,
        seen: str | None = None,
        missing: bool = False,
    ) -> Forgotten:
        """**The id first, and on the disk**: from there no reading gives it back, and whatever
        happens next, every look takes away a block that has it. ``missing``: only the ones whose
        block is not there, because one that came back is not missing."""
        thrown = self._held.sources.thrown
        self._ask_the_disk()
        self.look(now)
        self._can_write()
        if missing:
            ids = {one.id for one in self._settled.absent} & {*ids}
        unknown = [one for one in ids if one not in self._held.state.known]
        if unknown:
            raise MemoryRefused(Refusal.UNKNOWN)
        if seen is not None:
            for one in ids:
                self._is_the_one(self._item(one).memory, seen)
        self._forget(ids)
        self.look(now)
        held = self._held
        there = {**held.others, **{file: page.ids for file, page in held.pages.items()}}
        left = (said_of(file) for file, of in there.items() if of and of & {*ids})
        return Forgotten(tuple(sorted(left)), held.sources.thrown - thrown)

    def put_back(self, ids: Collection[str], now: datetime) -> None:
        """The blocks that are missing, where they were."""
        self._ask_the_disk()
        self.look(now)
        absent = {one.id: one for one in self._settled.absent}
        for one in ids:
            if one not in absent:
                raise MemoryRefused(Refusal.UNKNOWN)
            if not absent[one].kept:
                raise MemoryRefused(Refusal.WORDS_GONE)
        if self._gone:
            self._files.make()
            self._refuses, self._gone = Refusal.CANNOT_WRITE, False
            self._ask_the_disk()
        self._can_write()
        self._settle(now, back=ids)

    # Learning ------------------------------------------------------------------------------------

    def hears(self, text: str, now: datetime) -> str:
        """Keep what the person said until ELA has learned from it; who it is from now on is an id.
        Not where what comes of it could not be written."""
        self._ask_the_disk()
        self.look(now)
        self._can_write()
        sources = self._held.sources
        said = Said(str(self._ids.new_uuid()), text, _day_of(now), sources.next_turn())
        sources.arrives(said)
        return said.id

    def said(self, source: str, now: datetime) -> Said:
        """The words behind an id, **after a look at the files**: the person may have taken
        something away, and then there are none."""
        self.look(now)
        return self._held.sources.one(source)

    def learn(self, source: str, output: str, finish: str | None, now: datetime) -> Learnt | None:
        """What a model answered of a source becomes memories, all at once; ``None`` when nobody can
        read it. From here the source is spent, whatever happens: it was sent, and it is not sent
        again."""
        self._ask_the_disk()
        self.look(now)
        said, sources = self._held.sources.one(source), self._held.sources
        try:
            self._can_write()
            answer = read_answer(
                output, finish, said=said.text, day=said.day, has_a_key=self._has_a_key
            )
            found = None if answer is None else self._are_born(said, answer, now)
            if found is not None:
                sources.is_learned(source)
            return found
        finally:
            sources.loses(source)

    def _are_born(self, said: Said, answer: Answer, now: datetime) -> Learnt:
        """**If the person took something away while ELA was writing, none of these is born**: what
        was written already is forgotten at once, like anything else."""
        held, source = self._held, said.id
        taken = {*held.state.known, *held.state.forgotten}
        taken.update(*(page.ids or () for page in held.pages.values()))
        taken.update(*(ids or () for ids in held.others.values()))
        newborn = []
        for one in answer.born:
            identifier = new_id(self._ids, taken.__contains__, MEMORY_ID)
            taken.add(identifier)
            memory = one.memory(identifier)
            newborn.append(Newborn(one.role, memory, self._sharing(memory)))
        lesson = Lesson(source, tuple(newborn), answer.fallen.count(Fell.SECRET))
        try:
            self._settle(now, lesson=lesson)
        except (OSError, MemoryRefused):  # all at once, or none: some may be in a file already
            self._forget([one.memory.id for one in newborn], undone=True)
            raise
        ids = [one.memory.id for one in newborn if one.memory.id in held.state.known]
        if source not in held.sources.waiting:
            self._forget(ids, undone=True)
            self.look(now)
            raise MemoryRefused(Refusal.NOT_WAITING)
        for memory in (one.memory for one in newborn):
            there = held.seen.get(memory.id)  # it may not be «sempre davanti» as it was to be
            if there is not None and replace(there, use=memory.use) == memory:
                held.sources.was_learned(memory.id, said.turn)
        nowhere = (Fell.PLACE,) * (len(newborn) - len(ids))
        unlisted = sum(one.unlisted for one in answer.born)
        return Learnt(tuple(ids), (*answer.fallen, *nowhere), unlisted)

    def near(self, identifier: str, now: datetime) -> Near:
        """What one ELA has just learned could take the place of (ADR 0088 §5): what the person
        said, that is in use, and that nobody touched since they said this. **None that ELA is surer
        of**: a belief decides nothing, and both stay. First the ones that say the same words; then,
        in the places that are left, the ones that answer the same thing, the last ones first."""
        self.look(now)
        turn = self._held.sources.learned.get(identifier)
        used = self._used()
        if turn is None or identifier not in used:
            raise MemoryRefused(Refusal.CHANGED)
        new, touched = used[identifier], self._held.sources.touched
        older = {
            one.id: one
            for one in used.values()
            if one.source is Source.SAID
            and touched[one.id] < turn
            and not one.sure.is_above(new.sure)
        }
        alike = [one.id for one in self._held.used.find(new.phrase) if one.id in older]
        fills = new.use.fills
        same = [one.id for one in older.values() if fills and one.use.fills == fills]
        same.sort(key=lambda one: (-older[one].day.toordinal(), one))
        if not (near := [*dict.fromkeys((*alike[:MOST_NEAR], *same))][:MOST_NEAR]):
            raise MemoryRefused(Refusal.NOTHING_NEAR)
        return Near(_beside(new), tuple(_beside(older[one]) for one in near))

    def stand(self, these: Mapping[str, str]) -> None:
        """Whether each is in use and is still what somebody saw: of what is in the process, with no
        look at the files. One may be forgotten and still in its file, where the disk said no."""
        used, forgotten = self._used(), self._held.state.forgotten
        for one, seen in these.items():
            if one in forgotten or one not in used or seen_of(used[one]) != seen:
                raise MemoryRefused(Refusal.CHANGED)

    def takes_over(
        self,
        new: tuple[str, str],
        older: Sequence[tuple[str, str]],
        output: str,
        finish: str | None,
        now: datetime,
    ) -> TakenOver | None:
        """What a model answered of a new memory and the ones near it, in the order they were
        numbered: the ones that are over end the day before the new one was said, and go to the
        archive. ``None`` when nobody can read it. **Only what is still what it was when it left**,
        and nothing at all where the new one is not, or is not new any more: the yes was taken back
        in the meantime."""
        self._ask_the_disk()
        self.look(now)
        self._can_write()
        self.stand({new[0]: new[1]})
        if new[0] not in self._held.sources.learned:
            raise MemoryRefused(Refusal.CHANGED)
        if (numbers := read_over(output, finish)) is None:
            return None
        used = self._used()
        listed = [older[one - 1] for one in numbers if 0 < one <= len(older)]
        still = [one for one, seen in listed if one in used and seen_of(used[one]) == seen]
        beside = used[new[0]]
        last = beside.day - timedelta(days=1)
        if still:
            over = {one: Correction(used[one], replace(used[one], lasts=last)) for one in still}
            self._settle(now, change=over, beside=beside)
        gone = {one.memory.id for one in self.in_the_archive()}
        done = tuple(one for one in still if one in gone)
        return TakenOver(done, len(numbers) - len(listed), len(listed) - len(done))

    def _used(self) -> dict[str, Memory]:
        return {one.memory.id: one.memory for one in self.in_use()}

    def _ask_the_disk(self) -> None:
        """A disk that could not exchange two files may only have been full: who looks at the memory
        or does something is told how it is now."""
        if not (self._writes or self._gone) and self._files.can_exchange():
            self._refuses, self._held.stamps = None, {}

    def _can_write(self) -> None:
        if self._gone:
            raise MemoryRefused(Refusal.FOLDER_GONE)
        if self._refuses is not None:
            raise MemoryRefused(self._refuses)

    @staticmethod
    def _is_the_one(memory: Memory, seen: str | None) -> None:
        if seen is not None and seen != seen_of(memory):
            raise MemoryRefused(Refusal.CHANGED)

    # Time ----------------------------------------------------------------------------------------

    def next_due(self) -> datetime | None:
        """When there is something to do even if nobody asks anything."""
        due = [one.due for one in self._held.outs.values()]
        due += [one.forgets_at for one in self._settled.absent if one.forgets_at]
        return min(due, default=None)

    def last_look_due(self) -> datetime | None:
        """When everything that came out can go: what a close waits for."""
        return max((one.due for one in self._held.outs.values()), default=None)

    def tend(self, now: datetime) -> None:
        """The second look at what came out, and the end of the ten minutes."""
        if any(one.due <= now for one in self._held.outs.values()):
            self._look_again(now)
        self.look(now)

    # Looking -------------------------------------------------------------------------------------

    def look(self, now: datetime) -> None:
        """Bring everything up to the files: the one road (see the module). What a fall had left
        half done is taken up when the folder is opened, and when it is back; and so is a file that
        came out, was removed and is there again, because somebody has saved in it since."""
        after_a_fall = self._writes and not self._taken_up
        if after_a_fall:
            self._take_up(now)
        self._settle(now)
        if self._writes and self._taken_up and not after_a_fall and self._is_out_again():
            self._take_up(now, saved=True)
            after_a_fall = True
        if after_a_fall:
            self._look_again(now)
            self._settle(now)

    def _is_out_again(self) -> bool:
        """Whether there is a file that came out and that ELA does not wait for."""
        held = self._held
        return any(
            _OUTSIDE.fullmatch(PurePosixPath(one).name) and one not in held.outs
            for one in held.stamps
        )

    def _settle(
        self,
        now: datetime,
        *,
        change: Mapping[str, Correction] | None = None,
        back: Collection[str] = (),
        late: Page | None = None,
        lesson: Lesson | None = None,
        beside: Memory | None = None,
    ) -> bool:
        """``late`` is a save that came after ELA had written, read in the place of the file that is
        there: the two become one in the bytes that are written, and a fall finds the one or the
        other. ``False`` when it could not be: what is there now has to be read first. ``change``
        is made only as long as ``beside`` is in use, as it is here."""
        today = _day_of(now)
        occupied: set[str] = set()
        for _ in range(_TRIES):
            if not self._read():
                self._without_a_folder()
                return False
            nothing = not (change or back or late or lesson or _due(self._settled, now))
            if self._still and self._day == today and nothing:
                return True
            held = self._held
            pages = held.pages if late is None else {**held.pages, late.file: late}
            plan = settle(
                held.state,
                list(pages.values()),
                held.others,
                last=held.last,
                seen=held.seen,
                gone=held.gone,
                leaves=held.leaves,
                now=now,
                today=today,
                ids=self._ids,
                writes=self._writes,
                change=change or {},
                back=back,
                lesson=lesson,
                occupied=occupied,
            )
            self._still = False
            if self._one_left(plan, today):
                held.sources.are_thrown()
            if lesson is not None and lesson.source not in held.sources.waiting:
                lesson = None
                continue
            if beside is not None and not any(
                one.memory == beside and not one.archived for one in plan.items
            ):
                change = beside = None
                continue
            if plan.writes or plan.state != held.state:
                if self._written(plan, now, occupied, late=late is not None):
                    self._remember(plan)  # what it says next may be an old save, over this one
                    change, back, late, lesson = None, (), None, None
                elif late is not None:
                    return False
                continue
            self._is(plan)
            if due := _due(plan, now):
                self._forget(due)
                continue
            self._still, self._day = True, today
            return True
        raise MemoryRefused(Refusal.BUSY)

    def _one_left(self, plan: Settled, today: date) -> bool:
        """Whether a memory that was in use is not any more, **for whatever reason but its time**:
        the hand of the person in a file counts at once, without the ten minutes. Who only moves a
        block loses the sources for nothing, and that is the right mistake of the two. One that is
        in the archive counts too, when it is nowhere any more."""
        now = {one.memory.id: one for one in plan.items}
        for before in self.in_use():
            there = now.get(before.memory.id, before)
            in_use = before.memory.id in now and not there.archived
            if not in_use and not there.memory.is_over(today):
                return True
        return any(one.memory.id not in now for one in self.in_the_archive())

    def _read(self) -> bool:
        """Read what changed since the last look, and nothing else; ``False`` with no folder."""
        held = self._held
        for _ in range(_TRIES):
            stamps = self._files.look()
            if stamps is None:
                return False
            if self._gone:
                self._gone = self._still = False
                held.stamps = {}
            away = [one for one in (*held.pages, *held.others) if one not in stamps]
            if stamps == held.stamps and STATE in stamps and not away:
                return True
            self._still = False
            for gone in away:  # one that could not be opened has no stamp to miss
                held.pages.pop(gone, None)
                held.others.pop(gone, None)
            closed: set[str] = set()
            for name, stamp in stamps.items():
                if held.stamps.get(name) == stamp or (_is_ela_s(name) and name != STATE):
                    continue
                data = None
                if stamp.size <= MOST_READ and (data := self._files.read(name)) is None:
                    closed.add(name)  # now: a permission that is given back changes no stamp
                if name == STATE:
                    self._is_ours(data)
                elif is_a_page(name):
                    held.pages[name] = self._page(name, data)
                else:
                    held.others[name] = None if data is None else ids_in(data)
            held.stamps = {name: stamp for name, stamp in stamps.items() if name not in closed}
            if STATE not in stamps and self._writes:
                self._files.put(STATE, held.state.data)
                continue
            if not closed or self._files.look() == stamps:
                return True
        raise MemoryRefused(Refusal.BUSY)

    def _page(self, file: str, data: bytes | None) -> Page:
        return page_of(file, data, self._has_a_key, self._had)

    def _had(self, entry: Entry) -> bool:
        """Whether the phrase is one that memory had, also if it is forgotten since."""
        held = self._held
        known = held.state.known.get(entry.id or "") or held.gone.get(entry.id or "")
        return known is not None and known.had(entry.phrase)

    def _is_ours(self, data: bytes | None) -> None:
        """The state on the disk is the one ELA wrote last. Somebody who put an older one back does
        not bring back what was forgotten; another ELA's closes the memory."""
        ours = self._held.state
        if data == ours.data:
            return
        try:
            theirs = State.of(data or b"")
        except StateTooNew as wrong:
            raise MemoryRefused(Refusal.NEWER_STATE) from wrong
        except StateUnreadable:
            theirs = ours
        if theirs.ela != ours.ela:
            raise MemoryRefused(Refusal.ANOTHER_S_FOLDER)
        if self._writes:
            self._forget(theirs.forgotten - ours.forgotten)

    def _without_a_folder(self) -> None:
        """Nothing is used and nothing is decided: every memory is asked about."""
        held = self._held
        if self._gone:
            return
        held.sources.are_thrown()
        self._gone, self._still, self._taken_up = True, False, False
        held.pages, held.others, held.stamps, held.outs = {}, {}, {}, {}
        absent = tuple(
            Absent(one, held.seen[one].phrase if one in held.seen else None, True, None)
            for one in sorted(held.state.known)
        )
        held.settled = Settled((), held.state, absent=absent)
        self._find_again()

    def _is(self, plan: Settled) -> None:
        """What the files say is what ELA knows."""
        held = self._held
        held.settled = plan
        self._remember(plan)
        by_file = {one.file: topic for topic, one in held.state.topics.items()}
        for page in held.pages.values():
            if page.file in by_file and page.parts is not None:
                held.leaves[by_file[page.file]] = page
        held.leaves = {one: page for one, page in held.leaves.items() if one in held.state.topics}
        self._find_again()

    def _remember(self, plan: Settled) -> None:
        """The words ELA has of each memory. Where it does not write, only of the ones its state has
        the print of: a correction is judged again, over what it corrected, until it is written."""
        known, writes = self._held.state.known, self._writes
        for memory in (one.memory for one in plan.items):
            if self._held.seen.get(memory.id) != memory:
                self._held.sources.is_touched(memory.id)
            self._held.seen[memory.id] = memory
            mine = known.get(memory.id)
            if writes or (mine and print_of(mine.key, memory.phrase) == mine.phrase):
                self._held.last[memory.id] = memory

    def _find_again(self) -> None:
        self._held.used.follow({one.memory.id: one.memory for one in self.in_use()})
        self._held.archive.follow({one.memory.id: one.memory for one in self.in_the_archive()})

    # Writing -------------------------------------------------------------------------------------

    def _written(self, plan: Settled, now: datetime, occupied: set[str], *, late: bool) -> bool:
        """Do what the plan says, the state last; ``False`` when somebody was writing too, and it
        starts again from what there is. A name that was taken goes in ``occupied``: if what has it
        is not a file ELA sees there, the next plan does without."""
        for one in plan.writes:
            if one.over is not None:
                if not self._put_in_place(one.file, one.data, one.over, now, late):
                    return False
            elif not self._files.put(one.file, one.data):
                occupied.add(one.file)
                return False
        self._write_state(plan.state)
        return True

    def _put_in_place(self, file: str, data: bytes, over: str, now: datetime, late: bool) -> bool:
        """Exchange, and look at what came out. **If it is not what was read, it is a save of the
        person's: the very file goes back to its place**, and what was decided without it is decided
        again."""
        in_place = seal_of(data)
        version = None if late else _version(self._held.pages[file])
        out = self._files.exchange(file, data, _mark(over, in_place, version))
        if out is None:
            return False
        came = self._came_out(out, file, over, now)
        if came is None or came == over:
            return came is not None
        outs = self._held.outs
        for _ in range(_TRIES):
            outs[out] = replace(outs[out], seal=None)
            if not self._files.swap(out, file):
                if self._files.rename(out, file):
                    del outs[out]
                    return False
                continue  # the file was taken away, and there is another since
            outs[out] = replace(outs[out], seal=in_place)
            again = self._came_out(out, file, in_place, now)
            if again is None or again == in_place:
                return False
            in_place, came = came, again  # saved once more in between: that is the last
        outs[out] = replace(outs[out], seal=None)
        raise MemoryRefused(Refusal.BUSY)

    def _came_out(self, out: str, file: str, seal: str, now: datetime) -> str | None:
        """The seal of what was in the place of ELA's file, which is looked at again before it is
        removed; until it is read, ``seal`` is what it should be."""
        self._held.outs[out] = Out(file, seal, now + OUT_FOR)
        data = self._files.read(out)
        if data is None:
            self._aside(out, file)
            return None
        self._held.outs[out] = self._as_it_came(file, data, now + OUT_FOR)
        return seal_of(data)

    def _as_it_came(self, file: str, data: bytes, due: datetime) -> Out:
        page = self._page(file, data)
        return Out(file, page.seal, due, _version(page), _not_used(page))

    def _write_state(self, state: State) -> None:
        """No editor has this one open: what comes out goes at once, or at the next look."""
        out = self._files.exchange(STATE, state.data, _mark("", ""))
        if out is None:
            self._files.put(STATE, state.data)
        self._held.state = state
        if out is not None:
            try:
                self._files.remove(out)
            except OSError:
                self._taken_up = False

    def _forget(self, ids: Collection[str], *, undone: bool = False) -> None:
        """The one place where an id is marked as forgotten. **The sources go first**, before
        anything is written: also if the disk then says no. And the ones that came from the same
        words lose their quote, by the same writing. ``undone``: of the ones that were being born.
        Nobody took them away, so nothing is thrown and nobody loses their words; and where the disk
        says no here too, it is in the process, and the next look that can write writes it."""
        held = self._held
        gone = set(ids)
        if gone and not undone:
            held.sources.are_thrown()
        state = held.state
        quoting = frozenset[str]() if undone else self._quoting(gone)
        held.gone |= {one: known for one, known in state.known.items() if one in gone}
        state = replace(
            state,
            forgotten=state.forgotten | gone,
            known={
                one: replace(known, unquoted=True) if one in quoting else known
                for one, known in state.known.items()
                if one not in gone
            },
            missing={one: left for one, left in state.missing.items() if one not in gone},
        )
        try:
            self._write_state(state)
        except OSError:
            if not undone:
                raise
            held.state = state
        held.sources.are_forgotten(gone)
        for one in gone:
            held.last.pop(one, None)
            held.seen.pop(one, None)
        for words in (held.last, held.seen):
            words.update({one: replace(words[one], quote=None) for one in quoting & words.keys()})
        for topic, page in held.leaves.items():
            kept = tuple(
                Entry("", one.line, "", id=one.id)  # its place, for what is around it
                if isinstance(one, Entry) and one.id in gone | quoting
                else one
                for one in page.parts or ()
            )
            held.leaves[topic] = replace(page, parts=kept)
        self._still = False

    def _quoting(self, gone: Collection[str]) -> frozenset[str]:
        """Who has the words these had: the ones learned from the same source, and the ones whose
        quote is in theirs or has it inside. Of one whose words ELA has no more — it was taken away
        before the last start — its state says who they were."""
        held, known = self._held, self._held.state.known
        sources = {known[one].source for one in gone if one in known} - {None}
        quotes = {quote for one in gone if (quote := self._quote_of(one))}
        unsaid = {one for one in gone if one in known and one not in held.seen}
        shared = {other for one in unsaid for other in known[one].shares}
        return frozenset(
            one
            for one, its in known.items()
            if one not in gone
            and (
                its.source in sources
                or one in shared
                or not unsaid.isdisjoint(its.shares)
                or _one_in_the_other(self._quote_of(one), quotes)
            )
        )

    def _sharing(self, memory: Memory) -> tuple[str, ...]:
        """The ids of the ones whose quote is in this one's, or has it inside."""
        its = {_words_of(memory.quote)}
        known = self._held.state.known
        return tuple(one for one in known if _one_in_the_other(self._quote_of(one), its))

    def _quote_of(self, identifier: str) -> str:
        memory = self._held.seen.get(identifier) or self._held.last.get(identifier)
        return _words_of(memory.quote if memory is not None else None)

    # What came out -------------------------------------------------------------------------------

    def _look_again(self, now: datetime) -> None:
        """A second after: a file nobody wrote on since is removed; one somebody did is their last
        save, and goes back as the save of an editor opened before."""
        outs = self._held.outs
        for name, out in list(outs.items()):
            if out.due > now:
                continue
            data = self._files.read(name)
            if data is None:
                self._aside(name, out.file)
            elif seal_of(data) == out.seal:
                self._files.remove(name)
                self._held.removed[name] = outs.pop(name)
            else:
                outs[name] = replace(out, seal=None, due=now + OUT_FOR)
                self._saved_late(name, out, data, now)

    def _saved_late(self, name: str, out: Out, data: bytes, now: datetime) -> None:
        """Put it in the place of its file; aside, where that cannot be done and nothing lost: with
        something in that file that ELA does not use, that the save has not, and that did not come
        out with the file it is in. **Aside only what is the same at two looks**: what somebody is
        still writing may have no first line yet, or half a letter. With no folder it is with the
        folder."""
        file = out.file
        page = self._page(file, data)
        its_own = _not_used(page)
        if _version(page) >= out.version:
            its_own |= out.strange
        for _ in range(_TRIES if page.parts is not None else 0):
            self._settle(now)
            if self._gone:
                return
            topic = self._held.state.topics.get(page.head.id) if page.head else None
            there = topic.file if topic else file
            before = self._held.pages.get(there)
            if before is not None and (before.parts is None or _not_used(before) - its_own):
                break  # of two that cannot be one, both stay
            if (
                self._files.put(there, data) and self._settle(now)
                if before is None
                else self._settle(now, late=replace(page, file=there, seal=before.seal, late=True))
            ):
                now_there = self._held.pages.get(there, page)
                self._is_read(name, page, now_there.seal, now)
                return
        if out.doubt == page.seal:
            self._aside(name, file)
        else:
            self._held.outs[name] = replace(self._held.outs[name], doubt=page.seal)

    def _is_read(self, name: str, page: Page, wrote: str, now: datetime) -> None:
        """Say in its name that there is nothing more in what came out, for after a fall; and what
        ELA wrote in its place, for who goes on saving there."""
        said = _OUTSIDE.sub(rf".uscito.{_mark(page.seal, wrote, _version(page))}.\g<rest>", name)
        self._held.outs.pop(name, None)
        self._held.outs[said if self._files.rename(name, said) else name] = Out(
            page.file, page.seal, now + OUT_FOR, _version(page), _not_used(page)
        )

    def _aside(self, name: str, file: str) -> None:
        """Give a file ELA can do nothing with a name the person sees, next to its own."""
        for number in range(1, _TRIES):
            if self._files.rename(name, f"{file}{_ASIDE}{f'-{number}' if number > 1 else ''}"):
                break
        self._held.outs.pop(name, None)

    def _take_up(self, now: datetime, *, saved: bool = False) -> None:
        """What a fall left beside the files. **The name of what came out says whose bytes it should
        have**: the ones ELA had read, or its own that never had their place, and there is nothing
        more in them. Anything else is a save nobody has looked at: it goes back to its place, or
        aside where somebody has written there since, and which of the two is the last nobody knows.

        ``saved``: ELA had removed it, and it is there again. Somebody has saved it now, whatever it
        says: it is the last.

        After a fall, what was in the one that came out and ELA does not use is what is in the place
        of it, **if that is still as ELA wrote it**; if it is not, nobody knows, and nothing of what
        is there now is taken away."""
        if not self._read():  # and whose folder it is, before anything of it is touched
            return
        outs = self._held.outs
        for name in self._files.look() or ():
            folder, _, base = name.rpartition("/")
            if _INSIDE.fullmatch(base):
                self._files.remove(name)
            came = _OUTSIDE.fullmatch(base)
            if came is None or name in outs:
                continue
            file = f"{folder}/{came['file']}".removeprefix("/")
            if file == STATE:
                self._files.remove(name)
            elif (data := self._files.read(name)) is None:
                self._aside(name, file)
            else:
                seal, there = seal_of(data), self._files.read(file) or b""
                as_written = _short(seal_of(there)) == came["wrote"]
                nothing = not saved and _short(seal) in (came["read"], came["wrote"])
                if nothing or data == there:
                    outs[name] = self._as_it_came(file, data, now + OUT_FOR)
                elif saved or as_written:
                    out = self._held.removed.get(name)
                    if out is None and as_written and came["version"]:
                        out = self._as_it_came(file, there, now)
                        out = replace(out, version=int(came["version"]))
                    # its turn is at the end of this very look
                    outs[name] = replace(out or Out(file, None, now), seal=None, due=now)
                else:
                    self._aside(name, file)
        self._taken_up = True

    # Finding -------------------------------------------------------------------------------------

    def _beside(self) -> Iterator[Shown]:
        """What waits beside the files ELA reads: for the person, or for a disk that denies."""
        for out in self._held.outs.values():
            if out.seal is None:
                yield Shown(said_of(out.file), 1, _WHY_LATE)
        for one in sorted(self._held.others):
            if _ASIDE in one:
                yield Shown(said_of(one), 1, _WHY_ASIDE)
            elif has_an_odd_name(one):
                yield Shown(said_of(one), 1, _WHY_ODD)
            elif has_a_long_name(one):
                yield Shown(one, 1, _WHY_LONG)

    @property
    def _settled(self) -> Settled:
        return self._held.settled or Settled((), self._held.state)

    def _items(self) -> Sequence[Item]:
        return self._settled.items

    def _item(self, identifier: str) -> Item:
        for one in self._items():
            if one.memory.id == identifier:
                return one
        raise MemoryRefused(Refusal.UNKNOWN)

    def _lost_one(self, identifier: str, known: Known) -> Memory:
        """A memory whose correction was lost, as its old block still says it."""
        for page in self._held.pages.values():
            for one in page.parts or ():
                if isinstance(one, Entry) and print_of(known.key, one.phrase) == known.lost:
                    told = one.told or Told.today(known.born)
                    return Memory.of(identifier, one.phrase, told, one.use or Use())
        raise MemoryRefused(Refusal.UNKNOWN)


def _not_used(page: Page) -> frozenset[str]:
    """What ELA does not understand in a file, or stops: the person's, and it cannot write it. Each
    by its seal, which holds no word, and the same with or without the end of its line. A dash with
    nothing after it is not one: ELA leaves some itself, and there is nothing to lose in it."""
    raws = (one.raw.strip() for one in page.parts or () if isinstance(one, Strange | Stopped))
    return frozenset(seal_of(one.encode()) for one in raws if one != "-")


def _version(page: Page) -> int:
    return page.head.version if page.head else 0


def _due(settled: Settled, now: datetime) -> list[str]:
    """The memories whose ten minutes are over."""
    return [one.id for one in settled.absent if one.forgets_at and one.forgets_at <= now]


def _day_of(now: datetime) -> date:
    """The day it is for the person: the one of this machine's clock."""
    return now.astimezone().date()


def _is_ela_s(name: str) -> bool:
    """The files ELA puts beside the ones of the person: nothing is looked for in them."""
    base = PurePosixPath(name).name
    return name == STATE or base.startswith((_CAME_OUT, _GOING_IN))


def _short(seal: str) -> str:
    return seal[:8]


def _mark(read: str, wrote: str, version: int | None = None) -> str:
    """What the name of a file that comes out says of it: see :data:`_OUTSIDE`."""
    return f"{_short(read)}-{_short(wrote)}" + ("" if version is None else f"-{version}")
