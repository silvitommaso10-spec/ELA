"""The memory among everything else ELA does (M15.4; ADR 0087 §1, §4): the keeper that comes back to
what waits, a gesture somebody stops waiting for, and a disk that says no.
"""

from __future__ import annotations

import asyncio
import errno
import threading
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine import DiskMemoryFiles
from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import OUT_FOR, WAIT, MemoryRefused, MemoryRoom, Refusal, Standing
from ela.ports import FileStamp, MemoryFiles
from ela.testing.fakes import (
    FakeClock,
    FakeIdGenerator,
    FakeMemoryIdentity,
    FakeMemoryYesStore,
)
from tests.awaited import ended, first, much_later
from tests.memory.support import GUSTI, NOON

PHRASE = "Odia il coriandolo."


class Watched:
    """The folder, and what a test does or waits for at one of its calls."""

    def __init__(self, files: MemoryFiles) -> None:
        self._files = files
        self._loop = asyncio.get_running_loop()
        self.before: dict[str, Callable[[], None]] = {}
        self.done: dict[str, asyncio.Event] = {}

    def event(self, call: str) -> asyncio.Event:
        """Set when ``call`` has been made, from the thread that made it."""
        return self.done.setdefault(call, asyncio.Event())

    def _do[T](self, name: str, call: Callable[[], T]) -> T:
        try:
            self.before.get(name, lambda: None)()
            return call()
        finally:
            if name in self.done:
                self._loop.call_soon_threadsafe(self.done[name].set)

    def look(self) -> Mapping[str, FileStamp] | None:
        return self._do("look", self._files.look)

    def read(self, name: str) -> bytes | None:
        return self._do("read", lambda: self._files.read(name))

    def can_exchange(self) -> bool:
        return self._files.can_exchange()

    def make(self) -> None:
        self._files.make()

    def put(self, name: str, data: bytes) -> bool:
        return self._do("put", lambda: self._files.put(name, data))

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        return self._do("exchange", lambda: self._files.exchange(name, data, mark))

    def swap(self, name: str, other: str) -> bool:
        return self._do("swap", lambda: self._files.swap(name, other))

    def rename(self, name: str, new: str) -> bool:
        return self._do("rename", lambda: self._files.rename(name, new))

    def remove(self, name: str) -> None:
        self._do("remove", lambda: self._files.remove(name))


class House:
    """One room on a real folder, and the clock it lives by."""

    def __init__(self, root: Path) -> None:
        self.folder = root / "memoria"
        self.files = Watched(DiskMemoryFiles(self.folder))
        self.identity = FakeMemoryIdentity()
        self.clock = FakeClock(NOON)
        self.shows = True
        self.room = MemoryRoom(
            self.folder,
            self.files,
            self.identity,
            FakeMemoryYesStore(),
            clock=self.clock,
            ids=FakeIdGenerator(),
            has_a_key=has_a_key,
            show=self._show,
        )

    async def _show(self, folder: Path) -> bool:
        return self.shows

    def write(self, *phrases: str) -> None:
        with (self.folder / GUSTI).open("a", encoding="utf-8") as opened:
            opened.writelines(f"\n- {one}\n" for one in phrases)

    def out(self) -> list[str]:
        return [one.name for one in self.folder.iterdir() if one.name.startswith(".uscito")]

    async def total(self) -> int:
        seen = await self.room.overview()
        assert seen is not None
        return seen.total


@asynccontextmanager
async def _house(root: Path) -> AsyncIterator[House]:
    house = House(root)
    await house.room.begin()
    await house.room.open()
    try:
        yield house
    finally:
        house.files.before.clear()
        house.clock.advance(OUT_FOR)
        await house.room.close()


def _keepers() -> list[asyncio.Task[Any]]:
    return [one for one in asyncio.all_tasks() if one.get_name() == "the keeper of the memory"]


def _keeper(room: MemoryRoom) -> asyncio.Task[Any]:
    (found,) = _keepers()
    return found


def _sleeps(room: MemoryRoom, monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """How long the keeper means to sleep, each time."""
    asked: list[float] = []
    asleep = room._asleep

    async def heard(seconds: float) -> None:
        asked.append(seconds)
        await asleep(seconds)

    monkeypatch.setattr(room, "_asleep", heard)
    return asked


def _again(house: House) -> MemoryRoom:
    """The next start, on the same folder and the same database."""
    return MemoryRoom(
        house.folder,
        house.files,
        house.identity,
        FakeMemoryYesStore(),
        clock=house.clock,
        ids=FakeIdGenerator(),
        has_a_key=has_a_key,
        show=house._show,
    )


# The keeper -------------------------------------------------------------------------------------


async def test_what_came_out_is_removed_with_nobody_asking_anything(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE)
        assert await house.total() == 1
        assert house.out()
        keeper = _keeper(house.room)
        removed = house.files.event("remove")
        await much_later()  # the loop's clock: the one the memory goes by has not moved
        assert not removed.is_set()
        house.clock.advance(OUT_FOR)
        await much_later()
        await first(removed.wait(), "the file that came out is removed", keeper)
        await ended("the keeper, with nothing left to wait for", keeper)
        assert house.out() == []


async def test_the_ten_minutes_end_with_nobody_asking_anything(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE, "Ama il mare.", "Vive a Milano.")
        assert await house.total() == 3
        whole = (house.folder / GUSTI).read_text(encoding="utf-8")
        at = whole.index(f"- {PHRASE}")
        (house.folder / GUSTI).write_text(
            whole[:at] + whole[whole.index("- Ama il mare.") :], encoding="utf-8"
        )
        assert await house.total() == 2
        for _ in range(3):  # the second look at each file that came out, and then the ten minutes
            house.clock.advance(WAIT)
            await much_later()
            if not (going := [one for one in asyncio.all_tasks() if "keeper" in one.get_name()]):
                break
            await ended("the keeper", *going)
        assert PHRASE not in "".join(
            one.read_text(encoding="utf-8") for one in house.folder.rglob("*") if one.is_file()
        )
        seen = await house.room.overview()
        assert seen is not None and seen.absent == ()


async def test_a_disk_that_says_no_to_the_keeper_is_tried_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not at once, and not as long as what it waited for: in a minute."""
    async with _house(tmp_path) as house:
        asked = _sleeps(house.room, monkeypatch)
        house.write(PHRASE)
        await house.total()
        keeper, tried = _keeper(house.room), house.files.event("remove")

        def refuses() -> None:
            raise OSError(errno.EIO, "no")

        house.files.before["remove"] = refuses
        house.clock.advance(OUT_FOR)
        await much_later()
        await first(tried.wait(), "the keeper tries", keeper)
        await first(house.room._lock.acquire(), "the end of the try", keeper)
        house.room._lock.release()  # it is asleep: from the lock to there it waits for nothing
        del house.files.before["remove"]
        tried.clear()
        assert house.out()
        await much_later()
        await first(tried.wait(), "the keeper tries again", keeper)
        await ended("the keeper", keeper)
        assert house.out() == []
        assert house.room.standing is Standing.OPEN
        assert asked[0] == OUT_FOR.total_seconds()
        assert set(asked[1:]) == {60.0}  # the hour of ``much_later`` has many minutes


async def test_the_keeper_sleeps_until_what_is_next(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second look first, and then the end of the ten minutes; after a start as before it."""
    async with _house(tmp_path) as house:
        house.write(PHRASE, *(f"Gli piace la cosa numero {one}." for one in range(6)))
        assert await house.total() == 7
        blocks = (house.folder / GUSTI).read_text(encoding="utf-8").split("\n\n")
        asked = _sleeps(house.room, monkeypatch)
        (house.folder / GUSTI).write_text("\n\n".join((blocks[0], *blocks[2:])), encoding="utf-8")
        assert await house.total() == 6
        await _slept(asked, 1)
        house.clock.advance(OUT_FOR)
        await first(_nothing_out(house), "the second look", _keeper(house.room))
        await _slept(asked, 2)
        assert set(asked) == {OUT_FOR.total_seconds(), (WAIT - OUT_FOR).total_seconds()}
        await house.room.close()

        again = _again(house)
        asked = _sleeps(again, monkeypatch)
        await again.begin()  # and nobody asks anything
        await _slept(asked, 1)
        assert asked[-1] in (OUT_FOR.total_seconds(), (WAIT - OUT_FOR).total_seconds())
        house.clock.advance(WAIT)
        for _ in range(3):
            await much_later()
            if not _keepers():
                break
            house.clock.advance(OUT_FOR)
            await ended("the keeper", *_keepers())
        assert PHRASE not in (house.folder / GUSTI).read_text(encoding="utf-8")
        assert again._book is not None
        assert again._book.next_due() is None
        await again.close()


async def _slept(asked: list[float], times: int) -> None:
    async def enough() -> None:
        while len(asked) < times:
            await asyncio.sleep(0)

    await first(enough(), "the keeper goes to sleep")


async def test_the_keeper_wakes_for_what_comes_before_what_it_was_asleep_for(
    tmp_path: Path,
) -> None:
    """It sleeps for a memory that is missing, whose ten minutes are long; in the meantime a file
    comes out, and that is looked at again a second after."""
    async with _house(tmp_path) as house:
        house.write(PHRASE, *(f"Gli piace la cosa numero {one}." for one in range(6)))
        await house.total()
        house.clock.advance(OUT_FOR)
        await house.total()
        await first(_nothing_out(house), "the second look")
        text = (house.folder / GUSTI).read_text(encoding="utf-8")
        blocks = text.split("\n\n")
        (house.folder / GUSTI).write_text("\n\n".join((blocks[0], *blocks[2:])), encoding="utf-8")
        await house.total()
        house.clock.advance(OUT_FOR)
        await first(_nothing_out(house), "the second look")
        removed = house.files.event("remove")
        removed.clear()
        assert house.room._book is not None
        assert house.room._book.last_look_due() is None
        assert house.room._book.next_due() is not None  # and the keeper sleeps for a minute
        house.write("Un'altra.")
        await house.total()
        house.clock.advance(OUT_FOR)
        keeper = _keeper(house.room)
        while house.out():
            removed.clear()
            await first(removed.wait(), "the second look at what came out since", keeper)


async def _nothing_out(house: House) -> None:
    removed = house.files.event("remove")
    while house.out():
        removed.clear()
        if house.out():
            await removed.wait()
    async with house.room._lock:  # the end of the look that removed it
        pass


async def test_a_keeper_that_finds_the_folder_of_another_closes_the_memory(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE)
        await house.total()
        keeper = _keeper(house.room)
        state = house.folder / ".stato.json"
        known = await house.identity.get()
        assert known is not None
        state.write_text(state.read_text(encoding="utf-8").replace(known.id, "un'altra"))
        house.clock.advance(OUT_FOR)
        await much_later()
        await ended("the keeper", keeper)
        assert house.room.standing is Standing.ANOTHER_S


async def test_a_keeper_whose_memory_was_closed_while_it_slept_does_nothing(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE)
        await house.total()
        keeper = _keeper(house.room)
        state = house.folder / ".stato.json"
        known = await house.identity.get()
        assert known is not None
        state.write_text(state.read_text(encoding="utf-8").replace(known.id, "un'altra"))
        assert await house.room.overview() is None
        assert house.room.standing is Standing.ANOTHER_S
        left = house.out()
        house.clock.advance(OUT_FOR)
        await much_later()
        await ended("the keeper", keeper)
        assert house.out() == left != []


# Who stops waiting ------------------------------------------------------------------------------


async def test_a_gesture_nobody_waits_for_ends_before_the_next_begins(tmp_path: Path) -> None:
    """Cancelled twice, in the middle of a writing: the lock is free only when the writing is
    over."""
    async with _house(tmp_path) as house:
        house.write(PHRASE)
        writing, go = house.files.event("exchange"), threading.Event()
        reached = asyncio.Event()
        loop = asyncio.get_running_loop()

        def waits() -> None:
            loop.call_soon_threadsafe(reached.set)
            go.wait(20)

        house.files.before["exchange"] = waits
        asked = asyncio.create_task(house.room.overview())
        try:
            await first(reached.wait(), "the writing begins", asked)
            other = asyncio.create_task(house.room.overview())
            for _ in range(2):
                asked.cancel()
                await much_later()
                assert not asked.done()
                assert not other.done()
                assert not writing.is_set()
        finally:
            del house.files.before["exchange"]
            go.set()
        with pytest.raises(asyncio.CancelledError):
            await first(asked, "the end of the first")
        assert writing.is_set()
        seen = await first(other, "the answer to the second")
        assert seen is not None and seen.total == 1


async def test_a_gesture_that_fails_after_nobody_waits_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE)
        reached, go = asyncio.Event(), threading.Event()
        loop = asyncio.get_running_loop()

        def fails() -> None:
            loop.call_soon_threadsafe(reached.set)
            go.wait(20)
            raise OSError(errno.ENOSPC, "no room")

        house.files.before["exchange"] = fails
        asked = asyncio.create_task(house.room.overview())
        await first(reached.wait(), "the writing begins", asked)
        asked.cancel()
        await much_later()
        go.set()
        with pytest.raises(asyncio.CancelledError):
            await first(asked, "the end of it")
        house.files.before.clear()
        assert await house.total() == 1
    assert "never retrieved" not in caplog.text


# What a room refuses ----------------------------------------------------------------------------


async def test_a_disk_that_says_no_is_said_and_the_memory_stays(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE)

        def full() -> None:
            raise OSError(errno.ENOSPC, "no room")

        house.files.before["exchange"] = full
        for _ in range(2):
            with pytest.raises(MemoryRefused) as refused:
                await house.room.overview()
            assert refused.value.code is Refusal.DISK
            assert house.room.standing is Standing.OPEN
        house.files.before.clear()
        assert await house.total() == 1


async def test_a_disk_that_does_not_answer_at_a_start_is_asked_again(tmp_path: Path) -> None:
    house = House(tmp_path)

    def broken() -> None:
        raise OSError(errno.EIO, "no")

    house.files.before["read"] = broken
    await house.room.begin()  # nothing in the database, and nobody knows what is on the disk
    assert house.room.standing is Standing.STUCK
    assert house.room.why
    with pytest.raises(MemoryRefused) as refused:
        await house.room.open()
    assert refused.value.code is Refusal.DISK
    assert await house.identity.get() is None
    house.files.before.clear()
    await house.room.open()
    assert house.room.standing is Standing.OPEN

    house.files.before["read"] = broken
    again = _again(house)
    await again.begin()  # and one that is in the database, on a disk that does not answer now
    assert again.standing is Standing.STUCK
    house.files.before.clear()
    assert await again.overview() is not None
    assert again.standing is Standing.OPEN
    await again.close()
    await house.room.close()


async def test_what_a_start_had_cut_is_said_when_the_memory_opens(tmp_path: Path) -> None:
    """Also where the disk did not answer at the start: once, and not at every look."""

    def broken() -> None:
        raise OSError(errno.EIO, "no")

    async with _house(tmp_path) as house:
        house.files.before["read"] = broken
        again = _again(house)
        await again.begin(["one", "two"])
        assert again.standing is Standing.STUCK
        house.files.before.clear()
        for _ in range(2):
            seen = await again.overview()
            assert seen is not None and seen.lost == 2
        await again.close()
        await again.begin()
        seen = await again.overview()
        assert seen is not None and seen.lost == 0
        await again.close()


async def test_a_start_while_somebody_goes_on_saving_does_not_blame_the_disk(
    tmp_path: Path,
) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE)
        house.files.before["exchange"] = lambda: house.write("Ancora una riga.")
        again = _again(house)
        await again.begin()
        assert again.standing is Standing.STUCK
        assert again.why == str(MemoryRefused(Refusal.BUSY))
        house.files.before.clear()
        assert await again.overview() is not None
        assert again.why is None

        def broken() -> None:
            raise OSError(errno.EIO, "no")

        await again.close()
        house.files.before["read"] = broken
        after = _again(house)
        await after.begin()
        assert after.why == str(MemoryRefused(Refusal.DISK))
        await after.close()


@pytest.mark.parametrize("why", Refusal)
def test_a_refusal_says_a_kind_only_where_there_is_one(why: Refusal) -> None:
    said = str(MemoryRefused(why))
    assert "None" not in said
    assert str(MemoryRefused(why, "KeyError")) == f"{said} (KeyError)"


@pytest.mark.parametrize("born", [False, True], ids=["nothing in the database", "a memory"])
async def test_a_mistake_of_ela_s_does_not_stop_a_start(tmp_path: Path, born: bool) -> None:
    """Not the disk's, and not one of the reasons ELA knows: the memory says that it is a mistake of
    ELA's and of what kind — never its words, which may be the person's —, and the rest works. When
    it is not there any more the memory opens by itself."""
    house = House(tmp_path)
    if born:
        await house.room.begin()
        await house.room.open()
        house.write(PHRASE)
        await house.total()
        await house.room.close()

    def breaks() -> None:
        raise UnicodeEncodeError("utf-8", PHRASE, 0, 1, "zafferanone")

    house.files.before["read"] = breaks
    room = _again(house)
    await room.begin()
    assert room.standing is Standing.BROKEN
    assert await room.overview() is None
    said = [room.why or ""]
    for asked in (room.search("mare", archive=False), room.open()):
        with pytest.raises(MemoryRefused) as refused:
            await asked
        assert refused.value.code is Refusal.BROKEN
        said.append(str(refused.value))
    assert set(said) == {said[0]}
    assert "UnicodeEncodeError" in said[0] and "disco" not in said[0]
    assert "zafferanone" not in said[0] and "coriandolo" not in said[0]
    house.files.before.clear()
    seen = await room.overview()
    assert room.standing is (Standing.OPEN if born else Standing.NOT_YET)
    assert (seen.total if seen is not None else 0) == int(born)
    await room.close()


async def test_a_disk_that_says_no_does_not_hold_a_stop(tmp_path: Path) -> None:
    house = House(tmp_path)
    await house.room.begin()
    await house.room.open()
    house.write(PHRASE)
    await house.total()

    def refuses() -> None:
        raise OSError(errno.EIO, "no")

    house.files.before["remove"] = refuses
    house.clock.advance(OUT_FOR)
    await house.room.close()
    assert house.out()  # which the next start removes


async def test_a_stop_waits_a_second_and_leaves_nobody_awake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second is the one of the second look, counted from when the file came out; and who asks
    something of a memory that was closed starts nothing that nobody would stop."""
    house = House(tmp_path)
    await house.room.begin()
    await house.room.open()
    house.write(PHRASE)
    await house.total()
    keeper = _keeper(house.room)
    asked: list[float] = []
    sleep = asyncio.sleep

    async def heard(seconds: float) -> None:
        asked.append(seconds)
        await sleep(0)

    monkeypatch.setattr(asyncio, "sleep", heard)
    house.clock.advance(OUT_FOR / 4)
    await house.room.close()
    assert keeper.done()
    assert [one for one in asked if one] == [OUT_FOR.total_seconds() * 3 / 4]
    assert house.out() == []
    monkeypatch.undo()
    house.write("Ama il mare.")
    assert await house.room.overview() is None
    assert house.out() == []
    assert _keepers() == []


async def test_a_stop_ends_the_keeper_also_with_nothing_to_look_at(tmp_path: Path) -> None:
    house = House(tmp_path)
    await house.room.begin()
    await house.room.open()
    house.write(PHRASE, *(f"Gli piace la cosa numero {one}." for one in range(6)))
    await house.total()
    house.clock.advance(OUT_FOR)
    await first(_nothing_out(house), "the second look")
    blocks = (house.folder / GUSTI).read_text(encoding="utf-8").split("\n\n")
    (house.folder / GUSTI).write_text("\n\n".join((blocks[0], *blocks[2:])), encoding="utf-8")
    await house.total()
    assert house.room._book is not None
    while house.room._book.last_look_due() is not None:
        house.clock.advance(OUT_FOR)
        await house.total()
    keeper = _keeper(house.room)  # which sleeps for the ten minutes
    await house.room.close()
    assert keeper.done()


async def test_a_stop_waits_for_who_was_still_saving(tmp_path: Path) -> None:
    """An editor that writes on the file it had open, after ELA put another in its place: its line
    is in the memory, and nothing is left beside it."""
    house = House(tmp_path)
    await house.room.begin()
    await house.room.open()
    house.write(PHRASE)
    await house.total()
    (out,) = house.out()
    with (house.folder / out).open("a", encoding="utf-8") as opened:
        opened.write("\n- Ama il mare.\n")
    await house.room.close()
    assert "Ama il mare." in (house.folder / GUSTI).read_text(encoding="utf-8")
    assert house.out() == []


async def test_a_stop_does_not_wait_for_ever_for_who_never_stops_saving(tmp_path: Path) -> None:
    house = House(tmp_path)
    await house.room.begin()
    await house.room.open()
    house.write(PHRASE)
    await house.total()

    def still_saving() -> None:
        for one in house.out():
            if one.endswith(GUSTI):
                with (house.folder / one).open("a", encoding="utf-8") as opened:
                    opened.write("\n")

    still_saving()
    house.files.before["look"] = still_saving
    await first(house.room.close(), "the stop")
    assert house.out()


async def test_the_folder_that_goes_away_while_ela_is_open_is_not_shown(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.folder.rename(tmp_path / "altrove")
        with pytest.raises(MemoryRefused) as refused:
            await house.room.open()
        assert refused.value.code is Refusal.FOLDER_GONE
        assert house.room.standing is Standing.GONE
        assert not house.folder.exists()
        await house.room.start_over()
        assert house.room.standing is Standing.OPEN


async def test_a_window_that_does_not_open_is_said(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.shows = False
        with pytest.raises(MemoryRefused) as refused:
            await house.room.open()
        assert refused.value.code is Refusal.NOT_SHOWN


async def test_without_a_memory_every_gesture_says_so(tmp_path: Path) -> None:
    house = House(tmp_path)
    await house.room.begin()
    for asked in (
        house.room.topic("aaaa"),
        house.room.one("a1b2c3d4"),
        house.room.search("mare", archive=True),
        house.room.correct("a1b2c3d4", "Una frase."),
        house.room.forget("a1b2c3d4"),
        house.room.forget_absent(["a1b2c3d4"]),
        house.room.put_back_absent(["a1b2c3d4"]),
        house.room.start_over(),
    ):
        with pytest.raises(MemoryRefused) as refused:
            await asked
        assert refused.value.code is Refusal.NOT_YET
    assert not house.folder.exists()
    await house.room.close()


async def test_what_ela_has_no_words_of_is_not_put_back(tmp_path: Path) -> None:
    async with _house(tmp_path) as house:
        house.write(PHRASE)
        seen = await house.room.overview()
        assert seen is not None
        (house.folder / GUSTI).unlink()
        assert await house.total() == 0
        house.clock.advance(timedelta(seconds=2))
        await house.room.close()
        again = _again(house)
        await again.begin()
        found = await again.overview()
        assert found is not None
        missing = [one.id for one in found.absent]
        assert len(missing) == 1
        with pytest.raises(MemoryRefused) as refused:
            await again.put_back_absent(missing)
        assert refused.value.code is Refusal.WORDS_GONE
        await again.put_back_absent(["zzzzzzz1"])  # nobody has it missing: nothing to do
        await again.close()
