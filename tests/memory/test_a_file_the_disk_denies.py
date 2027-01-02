"""One file the disk denies, and the rest of the memory (M15.4 §1; ADR 0087 §1).

A file locked in the Finder, or a disk that is full: the exchange is refused there and nowhere else.
**It closes the memory while there is something to write there** — a limit the ADR declares —, and
who asks is told where to look. What holds here is that nothing is lost for it, that nothing which
could not be written is said to be done, and that the memory is back by itself. On a Mac the file is
locked for real in ``tests/infrastructure/machine/test_memory_files.py``.
"""

from __future__ import annotations

import errno
from collections.abc import Callable
from pathlib import Path

import pytest

from ela.memory import OUT_FOR, WAIT
from ela.memory.state import STATE
from ela.ports import MemoryFiles
from tests.memory.support import GUSTI, NOON, World
from tests.memory.test_the_exchange import HERS, THEN, Hand, Interrupted, _left

HOUSE = "casa.md"
ROOF = "La casa ha il tetto rosso."
LAST = "Vive a Milano."


class Denies(Interrupted):
    """Nothing writes over ``locked``, nor moves it, nor removes it."""

    locked: str | None = HOUSE

    def _write[T](self, names: tuple[str, ...], call: Callable[[], T]) -> T:
        if self.locked in names:
            raise PermissionError(errno.EPERM, "no", self.locked)
        return call()

    def put(self, name: str, data: bytes) -> bool:
        return self._write((name,), lambda: super(Denies, self).put(name, data))

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        return self._write((name,), lambda: super(Denies, self).exchange(name, data, mark))

    def swap(self, name: str, other: str) -> bool:
        return self._write((name, other), lambda: super(Denies, self).swap(name, other))

    def rename(self, name: str, new: str) -> bool:
        return self._write((name, new), lambda: super(Denies, self).rename(name, new))

    def remove(self, name: str) -> None:
        self._write((name,), lambda: super(Denies, self).remove(name))


@pytest.fixture
def world(tmp_path: Path) -> World:
    world = World(tmp_path)
    world.remember(HERS)
    world.save(f"- {ROOF}\n", HOUSE)
    world.look()
    world.later(seconds=OUT_FOR.total_seconds())
    world._through = lambda files: Denies(files, Hand())
    world.book._files = world._through(world.book._files)
    return world


def _unlocked(world: World) -> None:
    """For the ELA that is there, and for one that has yet to start."""
    files: MemoryFiles = world.book._files
    assert isinstance(files, Denies)
    files.locked = None
    world._through = lambda files: files


def _looks_again(world: World) -> None:
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())


def _denied(does: Callable[[], object]) -> None:
    """What the room says of it is :attr:`~ela.memory.Refusal.DISK`."""
    with pytest.raises(OSError, match="no"):
        does()


def _in_use(world: World) -> set[str]:
    return {one.memory.phrase for one in world.book.in_use()}


@pytest.mark.parametrize("how", ["the same ELA", "another start"])
def test_nothing_is_lost_and_it_is_back_by_itself(world: World, how: str) -> None:
    world.add("- Una riga nuova.", HOUSE)
    before = world.text(HOUSE)
    for _ in range(3):
        _denied(world.restart if how == "another start" else world.look)
        assert world.text(HOUSE) == before
    _unlocked(world)
    assert set(world.used()) == {HERS, ROOF, "Una riga nuova."}


def test_a_file_that_is_locked_and_has_nothing_to_write_stops_nothing(world: World) -> None:
    world.add(f"- {THEN}")
    assert set(world.used()) == {HERS, ROOF, THEN}
    assert world.book.overview(NOON).writes


def test_a_gesture_that_could_not_be_written_is_refused_and_not_shown_as_done(world: World) -> None:
    identifier = world.used()[ROOF].id
    for _ in range(2):
        _denied(lambda: world.book.correct(identifier, "La casa ha il tetto verde.", NOON))
        assert set(world.used()) == {HERS, ROOF}
    _unlocked(world)
    world.book.correct(identifier, "La casa ha il tetto verde.", NOON)
    assert set(world.used()) == {HERS, "La casa ha il tetto verde."}


def test_what_is_forgotten_and_is_in_a_locked_file_does_not_come_back(world: World) -> None:
    """The id is written first, and no reading gives it back; the block goes when it can."""
    identifier = world.used()[ROOF].id
    _denied(lambda: world.book.forget([identifier], NOON))
    assert world.book.forgotten(identifier)
    _denied(world.restart)
    assert ROOF in world.text(HOUSE)
    _unlocked(world)
    assert set(world.used()) == {HERS}
    assert ROOF not in world.text(HOUSE)


@pytest.mark.parametrize("when", ["while ELA runs", "before a start"])
def test_a_state_that_is_locked_loses_nothing_either(world: World, when: str) -> None:
    files = world.book._files
    assert isinstance(files, Denies)
    files.locked = STATE
    world._through = lambda inner: files
    world.add(f"- {THEN}")
    for _ in range(2):
        _denied(world.restart if when == "before a start" else world.look)
    _unlocked(world)
    assert set(world.used()) == {HERS, ROOF, THEN}


def test_the_ten_minutes_do_not_end_on_a_disk_that_denies(world: World) -> None:
    """The wait is over, and the state cannot be written: nothing is forgotten until it is."""
    world.remember(LAST, THEN)
    memory = world.used()[THEN]
    world.take_away(THEN)
    world.look()
    files = world.book._files
    assert isinstance(files, Denies)
    files.locked = STATE
    _denied(lambda: world.later(seconds=WAIT.total_seconds()))
    (absent,) = world.book._settled.absent
    assert (absent.id, absent.phrase) == (memory.id, THEN)
    assert not world.book.forgotten(memory.id)
    _unlocked(world)
    assert world.book.overview(world.clock.now()).absent == ()
    assert world.book.forgotten(memory.id)


def test_a_late_save_waits_for_a_disk_that_denies_its_file(world: World) -> None:
    """What the person wrote in the file that had come out is not taken for done, and not put
    aside: it goes in when the file is unlocked."""
    files = world.book._files
    assert isinstance(files, Denies)
    files.locked = None
    world.add("- Una riga nuova.", HOUSE)
    world.look()
    (out,) = [one for one in _left(world) if one.endswith(HOUSE)]
    with (world.folder / out).open("a", encoding="utf-8") as opened:
        opened.write(f"\n- {THEN}\n")
    files.locked = HOUSE
    for _ in range(3):
        _denied(lambda: world.later(seconds=OUT_FOR.total_seconds()))
        assert _in_use(world) == {HERS, ROOF, "Una riga nuova."}
        assert any(THEN in world.text(one) for one in _left(world))
    _unlocked(world)
    _looks_again(world)
    assert set(world.used()) == {HERS, ROOF, "Una riga nuova.", THEN}
    assert not list(world.folder.glob("*.non-letto*"))


@pytest.mark.parametrize("again", ["by the same ELA", "after a start"])
def test_a_save_in_what_came_out_waits_for_it_too(world: World, again: str) -> None:
    files = world.book._files
    assert isinstance(files, Denies)
    files.locked = None
    world.add("- Una riga nuova.", HOUSE)
    world.look()
    (out,) = [one for one in _left(world) if one.endswith(HOUSE)]
    there = world.text(out)
    world.later(seconds=OUT_FOR.total_seconds())
    files.locked = HOUSE
    (world.folder / out).write_text(f"{there}\n- {THEN}\n", encoding="utf-8")
    for _ in range(3 if again == "after a start" else 1):
        _denied(world.restart if again == "after a start" else world.look)
        assert any(THEN in world.text(one) for one in _left(world))
    if again == "by the same ELA":  # between two tries the view opens, and says it
        (waits,) = world.book.overview(world.clock.now()).strange
        assert (waits.file, waits.line, "salvataggio" in waits.why) == (HOUSE, 1, True)
    _unlocked(world)
    _looks_again(world)
    assert set(world.used()) == {HERS, ROOF, "Una riga nuova.", THEN}
    assert world.book.overview(world.clock.now()).strange == ()


def test_a_block_that_goes_back_in_a_locked_file_is_refused(world: World) -> None:
    identifier = world.used()[HERS].id
    (world.folder / GUSTI).unlink()
    files = world.book._files
    assert isinstance(files, Denies)
    files.locked = GUSTI
    world.look()
    _denied(lambda: world.book.put_back([identifier], NOON))
    assert set(world.used()) == {ROOF}
    assert [one.phrase for one in world.book.overview(NOON).absent] == [HERS]
    _unlocked(world)
    world.book.put_back([identifier], NOON)
    assert set(world.used()) == {HERS, ROOF}


def test_a_new_phrase_on_a_forgotten_block_waits_for_its_file(world: World) -> None:
    files = world.book._files
    assert isinstance(files, Denies)
    files.locked = None
    editor = world.text(HOUSE)
    world.book.forget([world.used()[ROOF].id], world.clock.now())
    _looks_again(world)
    world.save(editor.replace(ROOF, THEN), HOUSE)
    files.locked = HOUSE
    _denied(world.look)
    _denied(world.look)
    assert THEN in world.text(HOUSE)
    _unlocked(world)
    assert set(world.used()) == {HERS, THEN}
