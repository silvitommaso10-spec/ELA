"""What is forgotten does not come back (M15.4 §3, criteria 3 and 4; ADR 0087 §5).

One word that nothing else has is in the phrase, in the quote, in the words to find it and in the
name of a topic. After a «dimentica» it is looked for **in every byte of the folder**, names of
files included, and in what ELA holds in its process — and after a fall at every step of the way.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from ela.memory import OUT_FOR, WAIT
from ela.ports import FileStamp, MemoryFiles
from tests.memory.support import NOON, World

WORD = "zafferanone"
STAYS = "Gli piace il mare."
TOPIC = f"Il {WORD}.md"
A_BLOCK = (
    f"- Non sopporta lo {WORD}.\n"
    f"  detto da te il 2026-12-28: «mai {WORD}» · per sempre · lo so\n"
    f"  trovalo con: {WORD}, cena · z4ff3r4n"
)
ID = "z4ff3r4n"


def _taught(root: Path, **more: Callable[[MemoryFiles], MemoryFiles]) -> World:
    world = World(root, **more)
    (world.folder / TOPIC).write_text(f"- {STAYS}\n", encoding="utf-8")
    world.look()
    world.add(A_BLOCK)
    world.look()
    world.clock.advance(OUT_FOR)
    world.book.tend(world.clock.now())
    assert world.holding([WORD])
    return world


def _all_of(world: World) -> str:
    """What the process holds: the book, whole."""
    return repr(world.book.held()) + repr(world.book.overview(NOON))


def _is_gone(world: World) -> None:
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding([WORD]) == []
    assert WORD not in _all_of(world)
    assert set(world.used()) == {STAYS}
    assert world.archived() == {}
    assert world.book.search(WORD, archive=True) == ()
    assert world.book.forgotten(ID)


def test_the_gesture_takes_every_word_away(tmp_path: Path) -> None:
    world = _taught(tmp_path)
    world.book.forget([ID], world.clock.now())
    _is_gone(world)
    world.restart()
    _is_gone(world)


def test_a_block_taken_away_by_hand_leaves_no_word_either(tmp_path: Path) -> None:
    world = _taught(tmp_path)
    for one in ("uno", "due", "tre"):
        world.remember(f"Una cosa, la {one}.")
    world.take_away(f"Non sopporta lo {WORD}.")
    world.look()
    world.later(seconds=WAIT.total_seconds())
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding([WORD]) == []
    assert WORD not in _all_of(world)


def test_a_restart_in_the_ten_minutes_does_not_forget_what_to_do(tmp_path: Path) -> None:
    """The words are gone with the process, and the topic that has one in its name still changes
    it: which topics is written with the wait, the word is not."""
    world = _taught(tmp_path)
    for one in ("uno", "due", "tre"):
        world.remember(f"Una cosa, la {one}.")
    world.take_away(f"Non sopporta lo {WORD}.")
    world.look()
    assert WORD not in (world.folder / ".stato.json").read_text(encoding="utf-8").replace(TOPIC, "")
    world.restart()
    world.later(seconds=WAIT.total_seconds())
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding([WORD]) == []


def test_an_editor_left_open_does_not_bring_it_back(tmp_path: Path) -> None:
    world = _taught(tmp_path)
    editor = world.text()
    world.book.forget([ID], world.clock.now())
    world.save(editor)
    world.look()
    _is_gone(world)
    # and neither does a copy of the block, id and all, in another file, however late
    world.later(days=30)
    world.add(A_BLOCK, "obiettivi.md")
    assert set(world.used()) == {STAYS}


def test_the_topics_every_memory_has_keep_their_names(tmp_path: Path) -> None:
    """«Gusti e ciò che non sopporti» has a word of «Non sopporta lo …», and is a name of ELA's."""
    world = _taught(tmp_path)
    before = {one.name for one in world.book.overview(NOON).topics if one.fixed}
    world.book.forget([ID], world.clock.now())
    after = world.book.overview(NOON).topics
    assert {one.name for one in after if one.fixed} == before
    assert len(after) == 8


class Falls(Exception):
    """ELA, killed."""


class FallsAt:
    """The folder of an ELA that dies at the ``at``-th call that changes something: before it, or
    just after."""

    def __init__(self, files: MemoryFiles, at: int, after: bool) -> None:
        self._files, self._left, self._after = files, at, after
        self.changes = 0

    def _change[T](self, call: Callable[[], T]) -> T:
        self.changes += 1
        mine = self.changes == self._left
        if mine and not self._after:
            raise Falls
        done = call()
        if mine:
            raise Falls
        return done

    def look(self) -> Mapping[str, FileStamp] | None:
        return self._files.look()

    def read(self, name: str) -> bytes | None:
        return self._files.read(name)

    def can_exchange(self) -> bool:
        return self._files.can_exchange()

    def make(self) -> None:
        self._files.make()

    def put(self, name: str, data: bytes) -> bool:
        return self._change(lambda: self._files.put(name, data))

    def exchange(self, name: str, data: bytes) -> str | None:
        return self._change(lambda: self._files.exchange(name, data))

    def rename(self, name: str, new: str) -> bool:
        return self._change(lambda: self._files.rename(name, new))

    def remove(self, name: str) -> None:
        self._change(lambda: self._files.remove(name))


@pytest.mark.parametrize("after", [False, True], ids=["before the step", "after the step"])
def test_a_fall_at_every_step_and_the_start_finishes_the_work(tmp_path: Path, after: bool) -> None:
    fell = 0
    for at in range(1, 40):
        world = _taught(tmp_path / f"{at}")
        dying = FallsAt(world.files(), at, after)
        world._through = lambda _, dying=dying: dying  # type: ignore[misc]
        world.restart()
        dying.changes = 0
        try:
            world.book.forget([ID], world.clock.now())
            world.later(seconds=OUT_FOR.total_seconds())
        except Falls:
            fell += 1
        else:
            break
        written = (world.folder / ".stato.json").read_text(encoding="utf-8")
        world._through = lambda files: files
        world.restart()
        if at == 1 and not after:
            assert ID not in world.book.held().state.forgotten  # nothing had been written yet
            world.book.forget([ID], world.clock.now())
        else:
            assert ID in written or world.book.forgotten(ID)
        _is_gone(world)
    assert fell > 4


# Ids --------------------------------------------------------------------------------------------


def test_a_new_id_is_never_one_that_was_forgotten(tmp_path: Path) -> None:
    """The generator gives again the ids of a memory that was forgotten: the new one has another."""
    world = World(tmp_path)
    memory = world.remember("Odia il coriandolo.")["Odia il coriandolo."]
    world.book.forget([memory.id], world.clock.now())
    world.ids.__init__()  # type: ignore[misc] — from the first again
    again = world.remember("Odia il coriandolo.")["Odia il coriandolo."]
    assert again.id != memory.id
    assert world.book.forgotten(memory.id)


def test_the_forgotten_are_never_thinned_out(tmp_path: Path) -> None:
    world = World(tmp_path)
    for turn in range(12):
        ids = [
            one.id for one in world.remember(*(f"Una cosa {turn} {n}." for n in range(3))).values()
        ]
        world.book.forget(ids, world.clock.now())
        world.later(days=400)
    world.restart()
    assert len(world.book.held().state.forgotten) == 36


# What the person sees before --------------------------------------------------------------------


def test_the_others_with_the_same_words_are_shown_and_stay(tmp_path: Path) -> None:
    world = World(tmp_path)
    ids = world.remember("Non sopporta il coriandolo.", "Il coriandolo cresce sul balcone.", STAYS)
    shown = world.book.one(ids["Non sopporta il coriandolo."].id, NOON)
    assert [one.memory.phrase for one in shown.others] == ["Il coriandolo cresce sul balcone."]
    world.book.forget([shown.memory.id], NOON)
    assert set(world.used()) == {"Il coriandolo cresce sul balcone.", STAYS}


def test_what_is_left_in_a_file_ela_does_not_read_is_said(tmp_path: Path) -> None:
    world = World(tmp_path)
    memory = world.remember("Odia il coriandolo.", STAYS, "Vive a Milano.")["Odia il coriandolo."]
    (world.folder / "copia.txt").write_text(world.text(), encoding="utf-8")
    assert world.book.forget([memory.id], NOON).left_in == ("copia.txt",)
    assert "coriandolo" in (world.folder / "copia.txt").read_text(encoding="utf-8")
