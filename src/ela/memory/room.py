"""The memory among everything else ELA does (M15.4, ADR 0087 §1).

:class:`~ela.memory.book.Book` is synchronous and of one thread at a time; the rest of ELA is not.
Here is the lock, the thread, the clock that brings back to the files what waits — the second look
at a file that came out, the end of the ten minutes —, and the birth: **at the first gesture of the
person and never at a start**.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence
from datetime import datetime, timedelta
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import Final

from ela.memory.book import Book, Forgotten, Found, Learnt, Near, One, Overview, TakenOver, born
from ela.memory.hand import Item, TopicSeen
from ela.memory.model import MemoryRefused, Presence, Refusal
from ela.memory.sources import Said
from ela.memory.state import STATE
from ela.memory.the_yes import is_worth
from ela.ports import (
    Clock,
    IdGenerator,
    KnownMemory,
    MemoryFiles,
    MemoryIdentity,
    MemoryYes,
    MemoryYesStore,
)

__all__ = ["Learning", "MemoryRoom", "Standing"]

_LONGEST: Final = 60.0
"""How long the keeper sleeps at most: a Mac that slept wakes up with its clock elsewhere."""
_SHORTEST: Final = 0.05
_LAST_LOOKS: Final = 3
"""How many times a stop looks again at what came out."""


class Standing(StrEnum):
    """What there is of a memory."""

    NOT_YET = "NOT_YET"
    OPEN = "OPEN"
    GONE = "GONE"
    ANOTHER_S = "ANOTHER_S"
    UNREADABLE = "UNREADABLE"
    NEWER = "NEWER"
    """A later ELA wrote it: this one does not know everything that is there."""
    STUCK = "STUCK"
    """There is one, and the disk or somebody who writes there does not let it be opened now."""
    BROKEN = "BROKEN"
    """There may be one, and ELA has a mistake of its own while it opens it."""
    CLOSED = "CLOSED"
    """ELA is stopping. It is not opened again: an answer that comes back now would be written."""


_CLOSED: Final = {
    Refusal.FOLDER_GONE: Standing.GONE,
    Refusal.ANOTHER_S_FOLDER: Standing.ANOTHER_S,
    Refusal.UNREADABLE_STATE: Standing.UNREADABLE,
    Refusal.NEWER_STATE: Standing.NEWER,
}
"""What closes a memory that was open. Anything else is refused to who asked, and it stays open."""
_REFUSED: Final = {standing: refusal for refusal, standing in _CLOSED.items()} | {
    Standing.NOT_YET: Refusal.NOT_YET,
    Standing.STUCK: Refusal.DISK,
    Standing.BROKEN: Refusal.BROKEN,
    Standing.CLOSED: Refusal.CLOSED,
}


class MemoryRoom:
    """The memory of this ELA, open or not."""

    def __init__(
        self,
        folder: Path,
        files: MemoryFiles,
        identity: MemoryIdentity,
        yeses: MemoryYesStore,
        *,
        clock: Clock,
        ids: IdGenerator,
        has_a_key: Callable[[bytes], bool],
        show: Callable[[Path], Awaitable[bool]],
    ) -> None:
        self._folder = folder
        self._files = files
        self._identity = identity
        self._yeses = yeses
        self._yes = False
        """Whether there is a yes now, as the last row says: kept here for the one moment when the
        database cannot be asked, and changed with the row under the lock."""
        self._clock = clock
        self._ids = ids
        self._has_a_key = has_a_key
        self._show = show
        self._book: Book | None = None
        self._standing = Standing.NOT_YET
        self._kind: str | None = None
        """What a mistake of ELA's is called, while the memory stands :attr:`Standing.BROKEN`."""
        self._stuck = Refusal.DISK
        """What did not let it be opened, while it stands :attr:`Standing.STUCK`."""
        self._lock = asyncio.Lock()
        self._keeper: asyncio.Task[None] | None = None
        self._sooner = asyncio.Event()
        """Something was done: what the keeper sleeps for may not be the first thing any more."""
        self._closed = False
        self._cut: Collection[str] = ()
        """What a start found cut, until there is a memory that can say how many."""
        self.learning: Final = Learning(self)
        self.presences: Final = Presences(self)

    @property
    def standing(self) -> Standing:
        """What there was at the last look."""
        return Standing.GONE if self._book is not None and self._book.gone else self._standing

    @property
    def why(self) -> str | None:
        """Why there is no memory open, in the words a person reads; ``None`` when there is."""
        return None if self.standing not in _REFUSED else str(self._refused())

    def _refused(self) -> MemoryRefused:
        """What who asks something of a memory that is not open is told."""
        if self.standing is Standing.STUCK:
            return MemoryRefused(self._stuck)
        kind = self._kind if self.standing is Standing.BROKEN else None
        return MemoryRefused(_REFUSED.get(self.standing, Refusal.STILL_THERE), kind)

    async def begin(self, cut: Collection[str] = ()) -> None:
        """Open what there is, and the one thing that opens a memory that was closed. A folder that
        cannot be opened does not stop a start: the memory says why, and the rest of ELA works.
        ``cut`` is what ELA was learning from when it was closed: nobody has those words now, and
        the memory says how many, now or when it opens."""
        async with self._lock:
            self._closed, self._cut = False, cut
            self._yes = is_worth(await self._yeses.last())
            await self._opened()

    async def close(self) -> None:
        """Wait for the second look at what came out — a second, and another where somebody was
        still saving —, so that no word that was forgotten waits on the disk for the next start.
        What the disk refuses now does wait for it: nothing holds a stop."""
        async with self._lock:
            self._closed = True
            keeper, self._keeper = self._keeper, None
            if keeper is not None:
                keeper.cancel()
                await asyncio.wait([keeper])
            book, self._book, self._standing = self._book, None, Standing.CLOSED
            if book is None:
                return
            for _ in range(_LAST_LOOKS):
                if (due := book.last_look_due()) is None:
                    return
                await asyncio.sleep(max((due - self._clock.now()).total_seconds(), 0))
                now = max(due, self._clock.now())
                try:
                    await self._apart(partial(book.tend, now))
                except MemoryRefused:
                    return

    # What there is -------------------------------------------------------------------------------

    async def overview(self) -> Overview | None:
        """The memory from above; ``None`` when it is not open."""
        async with self._lock:
            if await self._opened() is None:
                return None
            return await self._with(Book.overview)

    async def topic(self, identifier: str) -> tuple[TopicSeen, tuple[Item, ...]]:
        return await self._gesture(lambda book, now: book.topic(identifier, now))

    async def one(self, identifier: str) -> One:
        return await self._gesture(lambda book, now: book.one(identifier, now))

    async def search(self, words: str, *, archive: bool) -> Found:
        return await self._gesture(lambda book, _: book.search(words, archive=archive))

    # The gestures --------------------------------------------------------------------------------

    async def correct(self, identifier: str, phrase: str, *, seen: str | None = None) -> None:
        await self._gesture(lambda book, now: book.correct(identifier, phrase, now, seen=seen))

    async def forget(self, identifier: str, *, seen: str | None = None) -> Forgotten:
        return await self._gesture(lambda book, now: book.forget([identifier], now, seen=seen))

    async def forget_absent(self, ids: Collection[str]) -> Forgotten:
        """Yes, these were taken away on purpose. **Only what was shown as missing**: one that went
        away since then nobody has seen, and one that came back is not missing."""
        return await self._gesture(lambda book, now: book.forget(ids, now, missing=True))

    async def put_back_absent(self, ids: Collection[str]) -> None:
        """No, it was a mistake: every block of these ELA still has the words of."""

        def put_back(book: Book, now: datetime) -> None:
            absent = _absent(book, now, ids)
            kept = [one for one, words in absent.items() if words]
            if absent and not kept:
                raise MemoryRefused(Refusal.WORDS_GONE)
            book.put_back(kept, now)

        await self._gesture(put_back)

    async def open(self) -> Path:
        """Show the folder to the person who is at this machine; the first time, make it."""
        async with self._lock:
            book = await self._opened()
            if book is None:
                await self._begun()
            elif book.gone:
                raise MemoryRefused(Refusal.FOLDER_GONE)
        if not await self._show(self._folder):
            raise MemoryRefused(Refusal.NOT_SHOWN)
        return self._folder

    async def start_over(self) -> Path:
        """A new memory in the place of one whose folder is not there any more. With a new id: if
        the old folder comes back it is another's, and is not opened."""
        async with self._lock:
            book = await self._opened()
            if book is not None and book.gone:
                self._stands(None, Standing.GONE)
            if self._standing is not Standing.GONE:
                raise self._refused()
            await self._birth(None)
        return self._folder

    # The yes -------------------------------------------------------------------------------------

    async def say_yes(self, text: str, by: str) -> None:
        """Somebody has read the page and agrees. ``text`` is the print of the words they had before
        their eyes: to others than today's it is written, and is worth nothing."""
        async with self._lock:
            said = MemoryYes(given=True, text=text, by=by, at=self._clock.now())
            await self._yeses.add(said)
            self._yes = is_worth(said)

    async def take_back_the_yes(self, text: str, by: str) -> None:
        """**What waits is thrown away before anything is written**, and what left already teaches
        nothing when it comes back."""
        async with self._lock:
            self._yes = False
            if self._book is not None:
                self._book.held().sources.are_thrown()
                self._book.held().sources.learned.clear()
            await self._yeses.add(MemoryYes(given=False, text=text, by=by, at=self._clock.now()))

    # Opening -------------------------------------------------------------------------------------

    async def _opened(self) -> Book | None:
        """The book, opened now if it was not and it can be: a folder that is back in its place is a
        memory again, without a restart."""
        if self._closed:
            return None
        if self._book is not None:
            try:
                await self._with(Book.look)
            except MemoryRefused as refused:
                if refused.code not in _CLOSED:
                    raise
                self._stands(None, _CLOSED[refused.code])
            return self._book
        known = await self._identity.get()
        try:
            if known is None or not known.folder_made:
                self._stands(None, await self._unborn(known))
            else:
                self._stands(await self._apart(lambda: self._read(known.id)), Standing.OPEN)
        except MemoryRefused as refused:
            self._stuck = refused.code
            self._stands(None, _CLOSED.get(refused.code, Standing.STUCK))
        except (
            Exception
        ) as wrong:  # a mistake of ELA's here is the memory's, and stops nothing else
            self._kind = type(wrong).__name__
            self._stands(None, Standing.BROKEN)
        return self._book

    async def _unborn(self, known: KnownMemory | None) -> Standing:
        """What there is where a memory would be: nothing yet, or the folder of another ELA."""
        if known is not None:
            return Standing.NOT_YET
        state = await self._apart(lambda: self._files.read(STATE))
        return Standing.NOT_YET if state is None else Standing.ANOTHER_S

    def _read(self, identifier: str) -> Book:
        return Book.opened(
            self._files,
            identifier,
            ids=self._ids,
            has_a_key=self._has_a_key,
            now=self._clock.now(),
        )

    def _stands(self, book: Book | None, standing: Standing) -> None:
        self._book, self._standing = book, standing
        if book is not None:
            book.were_cut(self._cut)
            self._cut = ()
        self._keep()

    async def _begun(self) -> None:
        """The first gesture: the birth, or the end of one that was cut."""
        if self._standing is not Standing.NOT_YET:
            raise self._refused()
        known = await self._identity.get()
        if known is None and await self._apart(lambda: bool(self._files.look())):
            raise MemoryRefused(Refusal.NOT_EMPTY)
        await self._birth(known)

    async def _birth(self, known: KnownMemory | None) -> None:
        """**The id is in the database before anything is on the disk**: a fall in the middle leaves
        a memory to finish, and not a folder nobody knows."""
        identifier = known.id if known is not None else str(self._ids.new_uuid())
        if known is None:
            await self._identity.begin(identifier)
        await self._apart(lambda: born(self._files, identifier, ids=self._ids))
        await self._identity.made()
        self._stands(await self._apart(lambda: self._read(identifier)), Standing.OPEN)

    # The thread, and the clock -------------------------------------------------------------------

    async def _gesture[T](self, does: Callable[[Book, datetime], T], *, yes: bool = False) -> T:
        """``yes``: only if there is one **with the lock held**, because it may be taken back while
        this waits."""
        async with self._lock:
            if yes and not self._yes:
                raise MemoryRefused(Refusal.NO_YES)
            if await self._opened() is None:  # which looks at the files, too
                raise self._refused()
            return await self._with(does)

    async def _with[T](self, does: Callable[[Book, datetime], T]) -> T:
        book = self._book
        assert book is not None  # the lock is held, and who calls has opened it
        try:
            return await self._apart(lambda: does(book, self._clock.now()))
        finally:
            self._keep()

    async def _apart[T](self, does: Callable[[], T]) -> T:
        """On a thread, and to the end: who stops waiting does not leave a writing half done with
        the lock free."""
        work = asyncio.ensure_future(asyncio.to_thread(does))
        try:
            return await asyncio.shield(work)
        except asyncio.CancelledError:
            while not work.done():
                with contextlib.suppress(asyncio.CancelledError):
                    await asyncio.wait([work])
            work.exception()  # nobody else will ask
            raise
        except OSError as wrong:
            raise MemoryRefused(Refusal.DISK) from wrong

    def _keep(self) -> None:
        """Have the keeper awake only while there is something to wait for."""
        self._sooner.set()
        waits = self._book is not None and self._book.next_due() is not None
        if waits and not self._closed and (self._keeper is None or self._keeper.done()):
            self._keeper = asyncio.create_task(self._keeps(), name="the keeper of the memory")

    async def _keeps(self) -> None:
        done = True
        while (due := self._due()) is not None:
            self._sooner.clear()
            left = (due - self._clock.now()) / timedelta(seconds=1)
            await self._asleep(max(left, _SHORTEST) if done else _LONGEST)
            async with self._lock:
                done = self._clock.now() < due or await self._tended()

    async def _asleep(self, seconds: float) -> None:
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(min(seconds, _LONGEST)):
                await self._sooner.wait()

    def _due(self) -> datetime | None:
        return self._book.next_due() if self._book is not None else None

    async def _tended(self) -> bool:
        """What was due, done; ``False`` when it could not be, and it is tried again later."""
        book = self._book
        if book is None:
            return True
        try:
            await self._apart(lambda: book.tend(self._clock.now()))
        except MemoryRefused as refused:
            if refused.code not in _CLOSED:
                return False
            self._stands(None, _CLOSED[refused.code])
        return True


class Learning:
    """What has of the memory who is not a surface of it (ADR 0088 §7): what it takes to learn, and
    nothing that shows what there is. **Everything here looks at the yes before anything else.**"""

    def __init__(self, room: MemoryRoom) -> None:
        self._room = room

    async def hears(self, text: str) -> str:
        """Something the person has just said: its id, and from now on nobody else has the words."""
        return await self._room._gesture(lambda book, now: book.hears(text, now), yes=True)

    async def said(self, source: str) -> Said:
        """The words behind an id, for who decides whether they may leave and for who sends them."""
        return await self._room._gesture(lambda book, now: book.said(source, now), yes=True)

    def still(self, source: str) -> None:
        """Whether those words may leave **now**: asked between «stop» and the sending, where
        nothing can be waited for, so it looks at what is in the process."""
        self._at_hand(Refusal.NOT_WAITING).held().sources.one(source)

    async def learns(self, source: str, output: str, finish: str | None) -> Learnt | None:
        """What a model answered becomes memories; ``None`` when nobody can read it."""
        return await self._room._gesture(
            lambda book, now: book.learn(source, output, finish, now), yes=True
        )

    async def loses(self, source: str) -> None:
        """Nobody will learn from it any more. **With no look at the files**: a disk that says no
        does not keep here what a person said."""
        async with self._room._lock:
            self._at_hand(Refusal.NOT_WAITING).held().sources.loses(source)

    # What a new one takes the place of ------------------------------------------------------------

    async def near(self, memory: str) -> Near:
        """One that was just learned, and the older ones it could take the place of."""
        return await self._room._gesture(lambda book, now: book.near(memory, now), yes=True)

    def stand(self, these: Mapping[str, str]) -> None:
        """Whether the words of these may leave **now**, as :meth:`still`: each is in use, and is
        what it was when it was put beside the others."""
        self._at_hand(Refusal.CHANGED).stand(these)

    async def takes_over(
        self,
        new: tuple[str, str],
        older: Sequence[tuple[str, str]],
        output: str,
        finish: str | None,
    ) -> TakenOver | None:
        """What a model answered sets aside what is over; ``None`` when nobody can read it."""
        return await self._room._gesture(
            lambda book, now: book.takes_over(new, older, output, finish, now), yes=True
        )

    def _at_hand(self, closed: Refusal) -> Book:
        """The memory as it is in the process, for who can wait for nothing."""
        if not self._room._yes:
            raise MemoryRefused(Refusal.NO_YES)
        if self._room._book is None:
            raise MemoryRefused(closed)
        return self._room._book


class Presences:
    """What has of the memory who checks that something was written there (ADR 0088 §6): of an id,
    whether it is there. **No word, and so no yes to look at**: one that is taken back between a
    birth and its verification does not make a lie of what was learned."""

    def __init__(self, room: MemoryRoom) -> None:
        self._room = room

    async def of(self, identifier: str) -> Presence:
        return await self._room._gesture(lambda book, now: book.presence(identifier, now))


def _absent(book: Book, now: datetime, ids: Collection[str]) -> Mapping[str, bool]:
    """Which of these are missing now, and whether ELA still has the words of each."""
    return {one.id: one.kept for one in book.overview(now).absent if one.id in ids}
