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
from typing import Any

import pytest

from ela.infrastructure.machine import DiskMemoryFiles
from ela.memory import OUT_FOR
from ela.ports import FileStamp, MemoryFiles
from tests.awaited import CEILING
from tests.memory.support import GUSTI, NOON, World

HERS = "Odia il coriandolo."
THEN = "Ama il mare."


class Interrupted:
    """The folder, and what happens at the ``at``-th call of it: before the call, or after."""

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


def races(
    root: Path,
    runs: int,
    through: Callable[[MemoryFiles], MemoryFiles] | None = None,
    *,
    in_turn: bool = False,
) -> list[int]:
    """``runs`` times a save of the person and a correction of ELA at once, **on the same file**:
    the runs in which one of the two is not in the memory at the end. ``through`` is another way of
    writing: with a look and then a rename the same races do lose, and that is how they are known to
    meet (``docs/milestones/M15.4.md`` §1). ``in_turn``: ELA begins when the person has done, and
    they cannot meet."""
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
    assert person.stdin is not None and person.stdout is not None
    try:
        for run in range(runs):
            theirs = f"La frase {run} della persona."
            ela_said = f"La frase {run} di ELA."
            person.stdin.write(b".")
            if in_turn:
                _saved(person)
            time.sleep((run % 23) * 40e-6)
            world.book.correct(ela_s, ela_said, world.clock.now())
            if not in_turn:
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
    """The proof: nothing is lost."""
    assert races(root, most, in_turn=in_turn) == []


def test_two_processes_at_once_lose_nothing(tmp_path: Path) -> None:
    """And neither is left behind: a test of the browser on the same worker would find it before it
    begins, and be red for it."""
    before = _children()
    _raced(tmp_path, 40)
    assert _children() <= before


def test_races_in_which_ela_and_the_editor_never_meet_prove_nothing(tmp_path: Path) -> None:
    with pytest.raises(AssertionError, match="never met"):
        _raced(tmp_path, 10, in_turn=True)


def test_the_real_folder_is_a_memory_files() -> None:
    assert isinstance(DiskMemoryFiles(Path("/nowhere")), MemoryFiles)
