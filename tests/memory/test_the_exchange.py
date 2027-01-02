"""ELA and an editor write the same file (M15.4 §1, criterion 7; ADR 0087 §4).

The save of the person falls **at every step** of ELA's writing, one step at a time and with no
clock: a port that lets the person save just before or just after the call it is told. Then the same
thing for real, two processes at once: here some runs; the 2000 of criterion 7 are run once, on a
free Mac, from the same function (``races``).
"""

from __future__ import annotations

import os
import select
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Final

import pytest

from ela.infrastructure.machine import DiskMemoryFiles
from ela.memory import OUT_FOR
from ela.ports import FileStamp, MemoryFiles
from tests.awaited import CEILING
from tests.memory.support import GUSTI, NOON, World

HERS = "Odia il coriandolo."
THEN = "Ama il mare."


class Interrupted:
    """The folder, and what happens at the ``at``-th call of it: before the call, or after.

    **An ``OSError`` after a call that went is a world harder than the real one.** ``swap`` and
    ``rename`` of ``DiskMemoryFiles`` are one call of the kernel with nothing after it: it is done,
    or it answers an error and it is not. So what is wrong only there is nothing to repair: a block
    the person took away comes back when ``swap`` went and then the disk says no. At that point
    there can be a fall, and the next start takes it up (``_take_up``)."""

    def __init__(self, files: MemoryFiles, hand: Hand) -> None:
        self._files = files
        self._hand = hand

    def _do[T](self, call: Callable[[], T]) -> T:
        self._hand.before()
        done = call()
        self._hand.after()
        return done

    def look(self) -> Mapping[str, FileStamp] | None:
        return self._do(self._files.look)

    def read(self, name: str) -> bytes | None:
        return self._do(lambda: self._files.read(name))

    def can_exchange(self) -> bool:
        return self._files.can_exchange()

    def make(self) -> None:
        self._files.make()

    def put(self, name: str, data: bytes) -> bool:
        return self._do(lambda: self._files.put(name, data))

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        return self._do(lambda: self._files.exchange(name, data, mark))

    def swap(self, name: str, other: str) -> bool:
        return self._do(lambda: self._files.swap(name, other))

    def rename(self, name: str, new: str) -> bool:
        return self._do(lambda: self._files.rename(name, new))

    def remove(self, name: str) -> None:
        self._do(lambda: self._files.remove(name))


class Hand:
    """What is done at one moment, and how many moments there were."""

    def __init__(self) -> None:
        self.moment = -1
        self.at: int | None = None
        self.does: Callable[[], None] = lambda: None

    def arm(self, at: int, does: Callable[[], None]) -> None:
        self.moment, self.at, self.does = -1, at, does

    def before(self) -> None:
        self._now()

    def after(self) -> None:
        self._now()

    def _now(self) -> None:
        self.moment += 1
        if self.moment == self.at:
            self.does()


def _world(root: Path) -> tuple[World, Hand]:
    hand = Hand()
    return World(root, through=lambda files: Interrupted(files, hand)), hand


def _moments(root: Path) -> int:
    """How many moments one look that writes has: the tests below try every one of them."""
    world, hand = _world(root)
    world.add(f"- {HERS}")
    hand.arm(-1, lambda: None)
    hand.moment = -1
    world.look()
    return hand.moment + 1


@pytest.mark.parametrize("in_place", [False, True], ids=["rename", "in place"])
def test_a_save_at_any_moment_of_ela_s_writing_is_not_lost(tmp_path: Path, in_place: bool) -> None:
    """The person saves once more while ELA completes their first line: at the end both phrases are
    there, each once, whichever file the save fell on."""
    for at in range(_moments(tmp_path / "count")):
        world, hand = _world(tmp_path / str(at))
        world.add(f"- {HERS}")
        editor = world.text() + f"\n- {THEN}\n"
        path = world.folder / GUSTI
        opened = path.open("r+", encoding="utf-8", newline="") if in_place else None

        def save(editor: str = editor, opened: Any = opened, world: World = world) -> None:
            if opened is None:
                world.save(editor)
                return
            opened.write(editor)  # the file it had opened, wherever ELA put it since
            opened.truncate()
            opened.close()

        hand.arm(at, save)
        world.look()
        hand.arm(-1, lambda: None)
        world.later(seconds=OUT_FOR.total_seconds())
        world.look()
        assert set(world.used()) == {HERS, THEN}, at
        assert world.text().count(HERS) == 1, at
        assert world.text().count(THEN) == 1, at
        world.later(seconds=OUT_FOR.total_seconds())
        assert _left(world) == [], at


def _left(world: World) -> list[str]:
    return [one.name for one in world.folder.iterdir() if one.name.startswith(".uscito")]


def test_the_file_that_came_out_is_looked_at_again_and_removed(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(HERS)
    assert _left(world)
    assert world.book.next_due() == NOON + OUT_FOR
    world.later(seconds=0.9)
    assert _left(world)
    world.later(seconds=0.2)
    assert _left(world) == []
    assert world.book.next_due() is None


def test_a_file_that_came_out_and_was_left_by_a_fall_is_taken_back(tmp_path: Path) -> None:
    """ELA falls between the exchange and the second look, and in between an editor wrote on the
    file that had come out: the start finds it, keeps the correction and removes the file."""
    world = World(tmp_path)
    world.remember(HERS, "Vive a Milano.")
    (out,) = _left(world)
    old = (world.folder / out).read_text(encoding="utf-8")
    (world.folder / out).write_text(old + f"\n- {THEN}\n", encoding="utf-8")
    world.restart()
    assert set(world.used()) == {HERS, "Vive a Milano.", THEN}
    assert (
        world.book.overview(NOON).absent == ()
    )  # what an old file does not have is not taken away
    world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []


def test_where_there_is_no_exchange_ela_does_not_write_and_says_so(tmp_path: Path) -> None:
    class NoExchange(Interrupted):
        def can_exchange(self) -> bool:
            return False

    world = World(tmp_path)
    world.remember(HERS)
    world._through = lambda files: NoExchange(files, Hand())
    world.restart()
    world.add(f"- {THEN}")
    before = {one.name: one.read_bytes() for one in world.folder.iterdir() if one.is_file()}
    assert set(world.used()) == {HERS}  # the new line has no id yet, and nothing can give it one
    seen = world.book.overview(NOON)
    assert not seen.writes
    assert [one.why for one in seen.strange]
    for refused in (
        lambda: world.book.correct(world.used()[HERS].id, THEN, NOON),
        lambda: world.book.forget([world.used()[HERS].id], NOON),
    ):
        with pytest.raises(Exception, match="non può scrivere"):
            refused()
    world.later(hours=1)
    after = {one.name: one.read_bytes() for one in world.folder.iterdir() if one.is_file()}
    assert after == before


# For real, two processes ------------------------------------------------------------------------


AN_EDITOR = Path(__file__).with_name("an_editor_that_saves.py")
ENOUGH: Final = 5
"""The meetings a proof asks for."""
MOST: Final = 400
"""The races it may take to have them."""
BY_CHANCE: Final = 8
"""The races in a row in which the two are only started together. Whether they meet is for the
machine to say: 40 of them on Linux, with ELA 5 ms late, never did, and 400 on a Mac busy with the
whole suite did twice. So after them come two **by appointment**, one for each way the editor has of
saving, and the proof has its meetings whatever the machine does."""


class Meetings:
    """How many times ELA and an editor wrote on the same file at once, in the two ways there are.
    Races that never meet lose nothing, whatever ELA does with what it finds."""

    def __init__(self) -> None:
        self.came_out = 0
        """An exchange brought out something else than what ELA had read there."""
        self.came_late = 0
        """A save arrived on a file that was already out."""
        self.there: dict[str, bytes | None] = {}
        self.out: dict[str, bytes | None] = {}
        self.due: Callable[[], None] | None = None
        """What the person does the next time ELA has read the file and is about to write it."""

    def appoint(self, does: Callable[[], None]) -> None:
        self.due = does

    @property
    def times(self) -> int:
        return self.came_out + self.came_late

    def watch(self, files: MemoryFiles) -> MemoryFiles:
        return Watched(files, self)


class Watched(Interrupted):
    """The folder, and what ELA knows of the file of the races each time it touches it."""

    def __init__(self, files: MemoryFiles, met: Meetings) -> None:
        super().__init__(files, Hand())
        self._met = met

    def read(self, name: str) -> bytes | None:
        data = super().read(name)
        if name in self._met.out:
            self._met.came_late += data != self._met.out[name]
            self._met.out[name] = data
        else:
            self._met.there[name] = data
        return data

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        due, self._met.due = self._met.due, None
        if due is not None:
            due()
        out = super().exchange(name, data, mark)
        if out is not None and name == GUSTI:
            self._came(out, name, data)
        return out

    def swap(self, name: str, other: str) -> bool:
        done = super().swap(name, other)
        if done:
            self._came(name, other, self._met.out[name])
        return done

    def _came(self, out: str, name: str, now_there: bytes | None) -> None:
        came = super().read(out)
        self._met.came_out += came != self._met.there[name]
        self._met.out[out], self._met.there[name] = came, now_there


def races(
    root: Path,
    runs: int,
    through: Callable[[MemoryFiles], MemoryFiles] | None = None,
    *,
    enough: Callable[[], bool] = lambda: False,
    in_turn: bool = False,
    appoint: Callable[[Callable[[], None]], None] | None = None,
) -> list[int]:
    """``runs`` times a save of the person and a correction of ELA at once, **on the same file**:
    the runs in which one of the two is not in the memory at the end. ``through`` is another way of
    writing: with a look and then a rename the same races do lose (``docs/milestones/M15.4.md`` §1).
    They stop before ``runs`` when ``enough`` says so. ``in_turn``: ELA begins when the person has
    done, and by chance they cannot meet. ``appoint`` is given the save of the races by
    appointment, to do it in the middle of ELA's writing."""
    lost = []
    world = World(root, through=through)
    ela_s = world.remember("La frase di ELA.")["La frase di ELA."].id
    world.later(seconds=2)
    person = subprocess.Popen(
        [sys.executable, str(AN_EDITOR), str(world.folder / GUSTI)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        bufsize=0,
    )
    ask = person.stdin
    assert ask is not None and person.stdout is not None

    def saves() -> None:
        ask.write(b".")
        _saved(person)

    try:
        for run in range(runs):
            if enough():
                break
            theirs = f"La frase {run} della persona."
            ela_said = f"La frase {run} di ELA."
            arranged = appoint is not None and run % (BY_CHANCE + 2) >= BY_CHANCE
            if appoint is not None and arranged:
                appoint(saves)
            elif in_turn:
                saves()
            else:
                ask.write(b".")
            time.sleep((run % 23) * 40e-6)
            world.book.correct(ela_s, ela_said, world.clock.now())
            if not arranged and not in_turn:
                _saved(person)
            for _ in range(3):
                world.later(seconds=2)
            now = world.used()
            if set(now) != {theirs, ela_said}:
                lost.append(run)
            world.book.forget([one.id for one in now.values() if one.id != ela_s], NOON)
            world.later(seconds=2)
    finally:
        person.kill()  # at the end it waits for one more save that nobody will ask for
        person.communicate()
    return lost


def _saved(person: subprocess.Popen[bytes]) -> None:
    """Wait until the person says they did."""
    assert person.stdout is not None
    assert select.select([person.stdout], [], [], CEILING)[0], "the person never saved"
    assert person.stdout.read(1) == b".", "the person is not there any more"


def _children() -> set[tuple[str, ...]]:
    """What this process has started and is still there, but for the ``ps`` that says it."""
    table = subprocess.run(
        ["/bin/ps", "-A", "-o", "ppid=,pid=,comm="], capture_output=True, text=True, check=True
    )
    found = (tuple(line.split(None, 2)) for line in table.stdout.splitlines())
    return {one for one in found if one[0] == str(os.getpid()) and not one[2].endswith("ps")}


def _raced(root: Path, most: int, *, in_turn: bool = False) -> None:
    """The proof: nothing is lost, in races known to have met. **Not** that another way of writing
    would have lost: 40 races of the one that does lost nothing 10 times out of 40."""
    met = Meetings()
    lost = races(
        root,
        most,
        met.watch,
        enough=lambda: met.times >= ENOUGH,
        in_turn=in_turn,
        appoint=met.appoint,
    )
    assert lost == []
    assert met.times >= ENOUGH, (
        f"ELA and the editor never met, or hardly: {met.times} times in {most} races"
    )


def test_two_processes_at_once_lose_nothing(tmp_path: Path) -> None:
    """And neither is left behind: a test of the browser on the same worker would find it before it
    begins, and be red for it."""
    before = _children()
    _raced(tmp_path, MOST)
    assert _children() <= before


@pytest.mark.parametrize(
    ("in_place", "ways"),
    [(False, {(0, 0), (1, 0)}), (True, {(0, 0), (1, 0), (0, 1)})],
    ids=["rename", "in place"],
)
def test_a_meeting_is_counted_in_each_of_its_two_ways(
    tmp_path: Path, in_place: bool, ways: set[tuple[int, int]]
) -> None:
    """The same save at every moment of the same writing: before ELA reads they do not meet; before
    the exchange it comes out; after it, an editor that had the file open writes on the one that is
    out."""
    seen = set()
    for at in range(_moments(tmp_path / "count")):
        met, hand = Meetings(), Hand()
        world = World(
            tmp_path / str(at),
            through=lambda files, met=met, hand=hand: Interrupted(met.watch(files), hand),
        )
        world.add(f"- {HERS}")
        path, text = world.folder / GUSTI, f"{world.text()}\n- {THEN}\n"
        opened = path.open("r+", encoding="utf-8", newline="") if in_place else None

        def save(text: str = text, opened: Any = opened, world: World = world) -> None:
            if opened is None:
                world.save(text)
                return
            opened.write(text)
            opened.truncate()
            opened.close()

        hand.arm(at, save)
        world.look()
        hand.arm(-1, lambda: None)
        world.later(seconds=2)
        world.later(seconds=2)
        seen.add((met.came_out, met.came_late))
    assert seen == ways


def test_a_meeting_is_counted_once_and_only_on_the_file_of_the_races(tmp_path: Path) -> None:
    met = Meetings()
    files = met.watch(DiskMemoryFiles(tmp_path))
    for name in (GUSTI, "altro.md"):
        assert files.put(name, b"one")
        assert files.read(name) == b"one"
        (tmp_path / name).write_bytes(b"theirs")
        out = files.exchange(name, b"two", "mark")
        assert out is not None
        (tmp_path / out).write_bytes(b"theirs, later")
        assert files.read(out) == files.read(out) == b"theirs, later"
        assert (met.came_out, met.came_late, met.times) == (1, 1, 2), name


def test_the_races_stop_when_it_is_enough(tmp_path: Path) -> None:
    asked: list[int] = []

    def enough() -> bool:
        asked.append(len(asked))
        return len(asked) == 3

    assert races(tmp_path, MOST, enough=enough) == []
    assert len(asked) == 3


def test_races_in_which_ela_and_the_editor_never_meet_prove_nothing(tmp_path: Path) -> None:
    with pytest.raises(AssertionError, match="never met, or hardly: 0 times"):
        _raced(tmp_path, BY_CHANCE, in_turn=True)


def test_they_meet_by_appointment_where_chance_never_brings_them_together(tmp_path: Path) -> None:
    """The machine on which every save left to chance is over before ELA begins: the proof has its
    meetings all the same, and in no more races than it takes to arrange them."""
    _raced(tmp_path, 30, in_turn=True)


def test_the_real_folder_is_a_memory_files() -> None:
    assert isinstance(DiskMemoryFiles(Path("/nowhere")), MemoryFiles)
