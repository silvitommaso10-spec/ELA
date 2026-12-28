"""The memory, and the one hand of ELA's on its files (M15.4, ADR 0087 §4, §5).

:class:`Book` is the only caller of :class:`~ela.ports.MemoryFiles`, and every reading and every
gesture goes through one road, :meth:`Book.look`: what changed is read, :func:`~ela.memory.hand.
settle` says what to write, it is written, and then it is looked at again **until there is nothing
left to write**. So what the person is shown is never a plan: it is what is on the disk.

It is synchronous, and of one thread at a time: :class:`~ela.memory.room.MemoryRoom` holds the lock.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import PurePosixPath
from typing import Final

from ela.memory.forms import form_of_a_secret
from ela.memory.hand import (
    FIXED,
    Absent,
    Item,
    Page,
    Place,
    Settled,
    Shown,
    TopicSeen,
    Write,
    ids_in,
    is_a_page,
    page_of,
    settle,
    topics_named_by,
)
from ela.memory.index import Index
from ela.memory.model import OUT_FOR, Memory, MemoryRefused, Refusal, Told
from ela.memory.state import (
    STATE,
    TOPIC_ID,
    Known,
    State,
    StateUnreadable,
    Topic,
    new_id,
    print_of,
    seal_of,
)
from ela.memory.written import Entry, block, first_line, is_a_phrase
from ela.ports import FileStamp, IdGenerator, MemoryFiles

__all__ = ["Book", "Forgotten", "Held", "One", "Overview", "born", "seen_of"]

FRESH_FOR: Final = timedelta(days=7)
MOST_FOUND: Final = 20
MOST_ALIKE: Final = 8
_TRIES: Final = 50
"""How many times a look starts again because somebody was writing: more, and it is not a race."""
_CAME_OUT: Final = ".uscito."
_GOING_IN: Final = ".nuovo."
_LEFT: Final = ".non-letto"


@dataclass(frozen=True, slots=True)
class Out:
    """A file that came out: whose place it had, what was in it, and when to look again."""

    file: str
    seal: str | None
    due: datetime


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
    writes: bool


@dataclass(frozen=True, slots=True)
class One:
    """One memory, and the others that have its words."""

    item: Item
    others: tuple[Item, ...]

    @property
    def memory(self) -> Memory:
        return self.item.memory

    @property
    def seen(self) -> str:
        return seen_of(self.item.memory)


@dataclass(frozen=True, slots=True)
class Forgotten:
    """What a «dimentica» did not reach: the files that still have the block, and that ELA does not
    read."""

    left_in: tuple[str, ...]


@dataclass(slots=True)
class Held:
    """Everything a memory is in the process: what a «dimentica» has to go through."""

    state: State
    pages: dict[str, Page] = field(default_factory=dict)
    others: dict[str, frozenset[str] | None] = field(default_factory=dict)
    stamps: dict[str, FileStamp] = field(default_factory=dict)
    last: dict[str, Memory] = field(default_factory=dict)
    leaves: dict[str, Page] = field(default_factory=dict)
    settled: Settled | None = None
    used: Index = field(default_factory=Index)
    archive: Index = field(default_factory=Index)
    outs: dict[str, Out] = field(default_factory=dict)


def seen_of(memory: Memory) -> str:
    """What tells whether a memory is still the one somebody read."""
    return sha256(block(memory).encode(errors="surrogatepass")).hexdigest()[:16]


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
            topics[topic] = Topic(file, 1, seal_of(data))
    if not files.put(STATE, State(ela_id, topics=topics).data):
        _state_of(files, ela_id)


def _state_of(files: MemoryFiles, ela_id: str) -> State:
    """The state of this ELA's folder, or why it is not opened."""
    data = files.read(STATE)
    try:
        state = State.of(data or b"")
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
        self._writes = writes
        self._held = Held(state)
        self._gone = False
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
        stamps = files.look()
        if stamps is None:
            raise MemoryRefused(Refusal.FOLDER_GONE)
        state = _state_of(files, ela_id)
        book = cls(files, state, ids=ids, has_a_key=has_a_key, writes=files.can_exchange())
        book.look(now)
        if book._writes:
            book._leftovers(stamps, now)
        return book

    # What there is -------------------------------------------------------------------------------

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

    def overview(self, now: datetime) -> Overview:
        self.look(now)
        settled, used = self._settled, self.in_use()
        return Overview(
            topics=tuple(one for one in settled.topics if not one.archived),
            counts=Counter(one.topic for one in used),
            total=len(used),
            fresh=sum(_day_of(now) - one.born < FRESH_FOR for one in used),
            by_file=sum(one.by_file for one in used),
            strange=settled.strange,
            stopped=settled.stopped,
            absent=settled.absent,
            elsewhere=settled.elsewhere,
            writes=self._writes,
        )

    def topic(self, identifier: str, now: datetime) -> tuple[TopicSeen, tuple[Item, ...]]:
        """What is in one file, the archive's too."""
        self.look(now)
        for topic in self._settled.topics:
            if topic.id == identifier:
                return topic, tuple(one for one in self._items() if one.topic == identifier)
        raise MemoryRefused(Refusal.UNKNOWN)

    def one(self, identifier: str, now: datetime) -> One:
        """A memory, with the others that have its words: what a person looks at before they
        forget."""
        self.look(now)
        item = self._item(identifier)
        alike = self.search(item.memory.phrase, archive=True, most=MOST_ALIKE + 1)
        return One(item, tuple(one for one in alike if one != item)[:MOST_ALIKE])

    def search(self, words: str, *, archive: bool, most: int = MOST_FOUND) -> tuple[Item, ...]:
        """What has one of the words, as of the last look; the archive only when it is asked."""
        where = {one.memory.id: one for one in self._items()}
        found = list(self._held.used.find(words, most))
        if archive:
            found += self._held.archive.find(words, most)
        return tuple(where[one.id] for one in found[:most])

    # The gestures --------------------------------------------------------------------------------

    def correct(
        self, identifier: str, phrase: str, now: datetime, *, seen: str | None = None
    ) -> None:
        """The person says it now, in these words: whatever it was, it is theirs."""
        self.look(now)
        self._can_write()
        phrase = phrase.strip()
        if not is_a_phrase(phrase):
            raise MemoryRefused(Refusal.NOT_A_PHRASE)
        if form_of_a_secret(phrase, self._has_a_key) is not None:
            raise MemoryRefused(Refusal.KEPT_OUT)
        known = self._held.state.known.get(identifier)
        if known is None or known.lost is None:
            before = self._item(identifier).memory
            self._is_the_one(before, seen)
        else:
            before = self._lost_one(identifier, known)
        said = before.said_now(phrase, _day_of(now))
        self._settle(now, change={identifier: said})
        if self._item(identifier).memory != said:
            raise MemoryRefused(Refusal.CHANGED)

    def forget(self, ids: Collection[str], now: datetime, *, seen: str | None = None) -> Forgotten:
        """**The id first, and on the disk**: from there no reading gives it back, and whatever
        happens next, every look takes away a block that has it."""
        self.look(now)
        self._can_write()
        unknown = [one for one in ids if one not in self._held.state.known]
        if unknown:
            raise MemoryRefused(Refusal.UNKNOWN)
        if seen is not None:
            for one in ids:
                self._is_the_one(self._item(one).memory, seen)
        self._forget(ids)
        self.look(now)
        others = self._held.others.items()
        return Forgotten(tuple(sorted(file for file, there in others if there and there & {*ids})))

    def put_back(self, ids: Collection[str], now: datetime) -> None:
        """The blocks that are missing, where they were."""
        self.look(now)
        absent = {one.id: one for one in self._settled.absent}
        for one in ids:
            if one not in absent:
                raise MemoryRefused(Refusal.UNKNOWN)
            if not absent[one].kept:
                raise MemoryRefused(Refusal.WORDS_GONE)
        if self._gone:
            self._files.make()
            self._writes, self._gone = self._files.can_exchange(), False
        self._can_write()
        self._settle(now, back=ids)

    def _can_write(self) -> None:
        if self._gone:
            raise MemoryRefused(Refusal.FOLDER_GONE)
        if not self._writes:
            raise MemoryRefused(Refusal.CANNOT_WRITE)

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
        """Bring everything up to the files: the one road (see the module)."""
        self._settle(now)

    def _settle(
        self,
        now: datetime,
        *,
        change: Mapping[str, Memory] | None = None,
        back: Collection[str] = (),
    ) -> None:
        today = _day_of(now)
        for _ in range(_TRIES):
            if not self._read():
                self._without_a_folder()
                return
            nothing = not (change or back or _due(self._settled, now))
            if self._still and self._day == today and nothing:
                return
            held = self._held
            plan = settle(
                held.state,
                list(held.pages.values()),
                held.others,
                last=held.last,
                leaves=held.leaves,
                now=now,
                today=today,
                ids=self._ids,
                writes=self._writes,
                change=change,
                back=back,
            )
            self._still = False
            if plan.renames or plan.writes or plan.state != held.state:
                if self._written(plan, now):
                    change, back = None, ()
                continue
            self._is(plan)
            if due := _due(plan, now):
                self._forget(due)
                continue
            self._still, self._day = True, today
            return
        raise MemoryRefused(Refusal.BUSY)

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
            if stamps == held.stamps and STATE in stamps:
                return True
            self._still = False
            vanished = False
            for name, stamp in stamps.items():
                if held.stamps.get(name) == stamp:
                    continue
                data = None if _is_ela_s(name) and name != STATE else self._files.read(name)
                if name == STATE:
                    self._is_ours(data)
                elif is_a_page(name):
                    held.pages[name] = page_of(name, data, self._has_a_key)
                elif not _is_ela_s(name):
                    held.others[name] = None if data is None else ids_in(data)
                vanished |= data is None
            held.stamps = dict(stamps)
            for gone in [one for one in (*held.pages, *held.others) if one not in stamps]:
                held.pages.pop(gone, None)
                held.others.pop(gone, None)
            if STATE not in stamps and self._writes:
                self._files.put(STATE, held.state.data)
                continue
            if not vanished or self._files.look() == stamps:
                return True
        raise MemoryRefused(Refusal.BUSY)

    def _is_ours(self, data: bytes | None) -> None:
        """The state on the disk is the one ELA wrote last. Somebody who put an older one back does
        not bring back what was forgotten; another ELA's closes the memory."""
        ours = self._held.state
        if data == ours.data:
            return
        try:
            theirs = State.of(data or b"")
        except StateUnreadable:
            theirs = ours
        if theirs.ela != ours.ela:
            raise MemoryRefused(Refusal.ANOTHER_S_FOLDER)
        if self._writes:
            self._write_state(replace(ours, forgotten=ours.forgotten | theirs.forgotten))

    def _without_a_folder(self) -> None:
        """Nothing is used and nothing is decided: every memory is asked about."""
        held = self._held
        if self._gone:
            return
        self._gone, self._still = True, False
        held.pages, held.others, held.stamps = {}, {}, {}
        absent = tuple(
            Absent(one, held.last[one].phrase if one in held.last else None, True, None)
            for one in sorted(held.state.known)
        )
        held.settled = Settled((), (), held.state, absent=absent)
        self._find_again()

    def _is(self, plan: Settled) -> None:
        """What the files say is what ELA knows."""
        held = self._held
        held.settled = plan
        for item in plan.items:
            held.last[item.memory.id] = item.memory
        by_file = {one.file: topic for topic, one in held.state.topics.items()}
        for page in held.pages.values():
            if page.file in by_file and page.parts is not None:
                held.leaves[by_file[page.file]] = page
        held.leaves = {one: page for one, page in held.leaves.items() if one in held.state.topics}
        self._find_again()

    def _find_again(self) -> None:
        self._held.used.follow({one.memory.id: one.memory for one in self.in_use()})
        self._held.archive.follow({one.memory.id: one.memory for one in self.in_the_archive()})

    # Writing -------------------------------------------------------------------------------------

    def _written(self, plan: Settled, now: datetime) -> bool:
        """Do what the plan says, the state last; ``False`` when somebody was writing too, and it
        starts again from what there is."""
        if plan.renames:
            for old, new in plan.renames:
                self._files.rename(old, new)
            return False
        for one in plan.writes:
            if not self._write(one, now):
                return False
        if plan.state != self._held.state:
            self._write_state(plan.state)
        return True

    def _write(self, one: Write, now: datetime) -> bool:
        if one.over is None:
            return self._files.put(one.file, one.data)
        return self._put_in_place(one.file, one.data, one.over, now)

    def _put_in_place(self, file: str, data: bytes, over: str, now: datetime) -> bool:
        """Exchange, and look at what came out. **If it is not what was read, it is a correction of
        the person's: it goes back to its place**, and what was decided without it is decided
        again."""
        out = self._files.exchange(file, data)
        if out is None:
            return False
        came = self._came_out(out, file, now)
        if came is None or seal_of(came) == over:
            return came is not None
        mine = data
        while True:
            out = self._files.exchange(file, came)
            if out is None:  # and then the file was taken away
                if self._files.put(file, came):
                    return False
                continue
            again = self._came_out(out, file, now)
            if again is None or again == mine:
                return False
            mine, came = came, again  # they saved once more in between: theirs is the last

    def _came_out(self, out: str, file: str, now: datetime) -> bytes | None:
        """What was in the place of ELA's file, which is looked at again before it is removed."""
        data = self._files.read(out)
        if data is None:
            self._files.rename(out, _seen_name(file))
        else:
            self._held.outs[out] = Out(file, seal_of(data), now + OUT_FOR)
        return data

    def _write_state(self, state: State) -> None:
        """No editor has this one open: what comes out goes at once."""
        out = self._files.exchange(STATE, state.data)
        if out is not None:
            self._files.remove(out)
        else:
            self._files.put(STATE, state.data)
        self._held.state = state

    def _forget(self, ids: Collection[str]) -> None:
        held = self._held
        gone = set(ids)
        names: dict[str, None] = dict.fromkeys(held.state.to_rename)
        for one in ids:
            if one in held.last:
                names |= dict.fromkeys(topics_named_by(held.last[one], self._settled.topics))
            if one in held.state.missing:
                names |= dict.fromkeys(held.state.missing[one].names)
        state = held.state
        self._write_state(
            replace(
                state,
                forgotten=state.forgotten | gone,
                known={one: known for one, known in state.known.items() if one not in gone},
                missing={one: left for one, left in state.missing.items() if one not in gone},
                to_rename=tuple(names),
            )
        )
        for one in ids:
            held.last.pop(one, None)
        for topic, page in held.leaves.items():
            if page.parts is not None and page.ids and page.ids & gone:
                kept = (
                    one for one in page.parts if not (isinstance(one, Entry) and one.id in gone)
                )
                held.leaves[topic] = replace(page, parts=tuple(kept))
        self._still = False

    # What came out -------------------------------------------------------------------------------

    def _look_again(self, now: datetime) -> None:
        """A second after: a file nobody wrote on since is removed; one somebody did is their last
        save, and goes back as the save of an editor opened before."""
        held = self._held
        for name, out in list(held.outs.items()):
            if out.due > now:
                continue
            data = self._files.read(name)
            if data is None:
                self._files.rename(name, _seen_name(out.file))
                del held.outs[name]
            elif seal_of(data) == out.seal:
                self._files.remove(name)
                del held.outs[name]
            else:
                held.outs[name] = Out(out.file, seal_of(data), now + OUT_FOR)
                self._saved_late(out.file, data, now)

    def _saved_late(self, file: str, data: bytes, now: datetime) -> None:
        for _ in range(_TRIES):
            self.look(now)
            if self._gone:
                return
            head = page_of(file, data, self._has_a_key).head
            topic = self._held.state.topics.get(head.id) if head else None
            there = topic.file if topic else file
            page = self._held.pages.get(there)
            if page is None:
                if self._files.put(there, data):
                    return
            elif self._put_in_place(there, data, page.seal, now):
                return
        raise MemoryRefused(Refusal.BUSY)

    def _leftovers(self, stamps: Mapping[str, FileStamp], now: datetime) -> None:
        """What a fall left beside the files. From a file that had come out only new lines and
        corrections are taken: **it is old, and what it lacks was not taken away**."""
        for name in stamps:
            folder, _, base = name.rpartition("/")
            if base.startswith(_GOING_IN):
                self._files.remove(name)
            elif base.startswith(_CAME_OUT):
                file = f"{folder}/{base.split('.', 3)[-1]}".removeprefix("/")
                data = self._files.read(name)
                if file == STATE:
                    self._files.remove(name)
                    continue
                if data is None:
                    self._files.rename(name, _seen_name(file))
                    continue
                self._held.outs[name] = Out(file, seal_of(data), now + OUT_FOR)
                self._taken_from(page_of(file, data, self._has_a_key), now)

    def _taken_from(self, old: Page, now: datetime) -> None:
        state = self._held.state
        there = next(
            (one for topic, one in state.topics.items() if old.head and old.head.id == topic),
            next((one for one in state.topics.values() if one.file == old.file), None),
        )
        if there is None or (old.head is not None and old.head.version > there.version):
            return  # nobody's place, or ELA's own writing, that never had its place
        new: list[str] = []
        corrected: dict[str, Memory] = {}
        for entry in (one for one in old.parts or () if isinstance(one, Entry)):
            known = state.known.get(entry.id or "")
            if entry.id in state.forgotten or self._is_there(entry, state):
                continue
            if known is None:
                new.append(entry.raw)
            elif entry.id in self._held.last:
                last = self._held.last[entry.id or ""]
                corrected[entry.id or ""] = last.said_now(entry.phrase, _day_of(now))
        if corrected:
            self._settle(now, change=corrected)
        while new:
            page = self._held.pages.get(there.file)
            data = self._files.read(there.file)
            if page is None or data is None:
                return
            more = "".join(f"\n{one.rstrip()}\n" for one in new).encode(errors="surrogatepass")
            if self._put_in_place(
                there.file, data.rstrip(b"\n") + b"\n" + more, seal_of(data), now
            ):
                break
        self.look(now)

    @staticmethod
    def _is_there(entry: Entry, state: State) -> bool:
        """Whether a phrase is one ELA knows, now or from before."""
        known = state.known.get(entry.id) if entry.id else None
        return any(
            print_of(one.key, entry.phrase) in (one.phrase, *one.before)
            for one in ((known,) if known else state.known.values())
        )

    # Finding -------------------------------------------------------------------------------------

    @property
    def _settled(self) -> Settled:
        return self._held.settled or Settled((), (), self._held.state)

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
                    return Memory.of(identifier, one.phrase, told, one.words or ())
        raise MemoryRefused(Refusal.UNKNOWN)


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


def _seen_name(file: str) -> str:
    """Where a file ELA cannot read goes when it was about to be covered: beside the others, with a
    name the person sees."""
    return f"{file}{_LEFT}"
