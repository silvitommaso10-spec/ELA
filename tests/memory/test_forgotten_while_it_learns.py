"""«Dimentica» while ELA is learning, and a fall at every step of it (M15.4, criterion 3; ADR 0088
§9).

The person said it again, in other words, and ELA is still learning from it: whatever happens next,
**what was forgotten does not come back**, neither the memory nor the words it was taken from. The
moments are built one at a time, with no clock, and each cell of the table of the ADR has its test
(``test_every_moment_has_its_test.py``); beside them there are days made at random.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from collections.abc import Callable
from itertools import product
from pathlib import Path
from typing import Final

import pytest

from ela.memory import OUT_FOR, WAIT, MemoryRefused, Near, Refusal
from ela.memory.state import STATE
from ela.ports import FileStamp, MemoryFiles
from tests.awaited import first
from tests.memory.support import GUSTI, NOON, World, answer, proposed
from tests.memory.test_forgotten_stays_forgotten import A_BLOCK, FORGETS, ID, WORD
from tests.memory.test_the_exchange import Hand, Interrupted
from tests.memory.test_without_a_yes import house

HAS: Final = f"Non sopporta lo {WORD}."
SAID = f"Te l'ho detto: lo {WORD} non lo posso vedere, e il martedì ho ceramica."
OTHER: Final = f"Non mangia lo {WORD}."
AGAIN = proposed(f"Detesta lo {WORD}.", f"lo {WORD} non lo posso vedere")
CLASS = proposed("Il martedì ha ceramica.", "il martedì ho ceramica", topic="Le giornate")
GOALS, DAYS = "obiettivi.md", "giornate.md"


class Noted(Interrupted):
    """Knows the last moment at which ELA looked at the folder, or read the file ``where``."""

    def __init__(self, files: MemoryFiles, hand: Hand, where: str) -> None:
        super().__init__(files, hand)
        self.last_look = self.wrote = -1
        self._where = where

    def look(self) -> dict[str, FileStamp] | None:
        self.last_look = self._hand.moment + 1
        found = super().look()
        return None if found is None else dict(found)

    def read(self, name: str) -> bytes | None:
        if name == self._where:
            self.last_look = self._hand.moment + 1
        return super().read(name)

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        self.wrote = self._hand.moment + 1
        return super().exchange(name, data, mark)


def _learning(root: Path, where: str = GUSTI) -> tuple[World, Hand, Noted, str]:
    """A memory in use, and ELA that is learning from something that says the same."""
    hand = Hand()
    made: list[Noted] = []

    def through(files: MemoryFiles) -> Noted:
        made.append(Noted(files, hand, where))
        return made[-1]

    world = World(root, through=through)
    world.remember("Una cosa, la uno.", "Una cosa, la due.", "Una cosa, la tre.")
    world.add(A_BLOCK, where)
    world.look()
    world.later(seconds=OUT_FOR.total_seconds())
    assert HAS in world.used()
    return world, hand, made[-1], world.says(SAID)


def _is_gone(world: World) -> None:
    """Neither in the files, nor in the process, nor after a start."""
    for _ in range(2):
        world.later(seconds=WAIT.total_seconds())
        world.later(seconds=OUT_FOR.total_seconds())
        assert world.holding([WORD]) == []
        assert WORD not in repr(world.book.held()) + repr(world.book.overview(NOON))
        world.restart()


def _learns_nothing(world: World, source: str) -> None:
    with pytest.raises(MemoryRefused) as refused:
        world.learns(source, AGAIN, CLASS)
    assert refused.value.code is Refusal.NOT_WAITING


# A fall ----------------------------------------------------------------------------------------


def test_a_fall_while_it_waits_leaves_nothing_of_it(tmp_path: Path) -> None:
    world, _, _, source = _learning(tmp_path)
    world.take_away(HAS)
    world.restart()
    assert world.book.overview(NOON).waiting == 0
    _learns_nothing(world, source)
    _is_gone(world)


class Falls(BaseException):
    """ELA stops here."""


def _falls() -> None:
    raise Falls


def _moments(root: Path, does: Callable[[World, str], object], where: str = GUSTI) -> int:
    world, hand, _, source = _learning(root, where)
    hand.arm(-1, lambda: None)
    hand.moment = -1
    does(world, source)
    return hand.moment + 1


def test_a_fall_while_it_is_written_leaves_memories_like_the_others(tmp_path: Path) -> None:
    """Whole or not there, and whoever forgets them forgets them."""
    moments = _moments(tmp_path / "count", lambda world, source: world.learns(source, AGAIN, CLASS))
    for at in range(moments):
        world, hand, _, source = _learning(tmp_path / str(at))
        hand.arm(at, _falls)
        with pytest.raises(Falls):
            world.learns(source, AGAIN, CLASS)
        hand.arm(-1, lambda: None)
        world.restart()
        _learns_nothing(world, source)
        used = world.used()
        assert used[HAS].id == ID, at
        world.book.forget(
            [one.id for one in used.values() if WORD in one.phrase], world.clock.now()
        )
        _is_gone(world)


def test_a_fall_after_it_was_written_loses_nothing(tmp_path: Path) -> None:
    """The result was not written down; the state says where they come from."""
    world, _, _, source = _learning(tmp_path)
    found = world.learns(source, AGAIN, CLASS)
    assert found is not None
    world.restart()
    assert [world.book.held().state.known[one].source for one in found.born] == [source] * 2


def test_a_fall_in_the_middle_of_forgetting_is_finished_at_the_start(tmp_path: Path) -> None:
    """Either nothing was written, and it is all as it was, or the id is forgotten and with it the
    words of the ones of the same source."""

    def learned(world: World, source: str) -> str:
        found = world.learns(source, AGAIN, CLASS)
        assert found is not None
        world.later(seconds=OUT_FOR.total_seconds())
        return found.born[0]

    counted, hand, _, source = _learning(tmp_path / "count")
    gone = learned(counted, source)
    hand.arm(-1, lambda: None)
    hand.moment = -1
    counted.book.forget([gone], counted.clock.now())
    seen = set()
    for at in range(hand.moment + 1):
        world, hand, _, source = _learning(tmp_path / str(at))
        gone = learned(world, source)
        hand.arm(at, _falls)
        with pytest.raises(Falls):
            world.book.forget([gone], world.clock.now())
        hand.arm(-1, lambda: None)
        world.restart()
        world.later(seconds=OUT_FOR.total_seconds())
        done = world.book.forgotten(gone)
        sibling = world.used()[CLASS["phrase"]]
        assert (sibling.quote is None) is done, at
        assert bool(world.holding(["non lo posso vedere", "ho ceramica"])) is not done, at
        seen.add(done)
    assert seen == {False, True}


# «Dimentica» ------------------------------------------------------------------------------------


@pytest.mark.parametrize("sent", [False, True], ids=["it waits", "it was sent"])
def test_forgetting_throws_away_what_still_waits(tmp_path: Path, sent: bool) -> None:
    """Whatever it says, and every one: no rule on words knows the same thing in other words."""
    world, _, _, source = _learning(tmp_path)
    other = world.says("Domani piove.")
    if sent:
        assert world.book.said(source, NOON).text == SAID
    done = world.book.forget([ID], world.clock.now())
    assert done.thrown == 2
    above = world.book.overview(NOON)
    assert (above.waiting, above.lost, above.thrown) == (0, 0, 2)
    for one in (source, other):
        _learns_nothing(world, one)
        with pytest.raises(MemoryRefused):
            world.book.said(one, NOON)
    _is_gone(world)


@pytest.mark.parametrize("way", FORGETS)
def test_every_way_of_forgetting_throws_them_away(tmp_path: Path, way: str) -> None:
    """The gesture, the ten minutes, and a state somebody puts in its place."""
    world, _, _, source = _learning(tmp_path)
    before = world.book.overview(NOON).thrown
    FORGETS[way](world)
    assert world.book.forgotten(ID)
    _learns_nothing(world, source)
    started = way == "a state that forgets"  # a start had already lost them
    assert world.book.overview(NOON).thrown - before == (0 if started else 1)


def test_a_state_that_has_forgotten_throws_them_away(tmp_path: Path) -> None:
    world, _, _, _ = _learning(tmp_path)
    before = {one: one.read_bytes() for one in world.folder.iterdir() if one.is_file()}
    world.book.forget([ID], world.clock.now())
    after = (world.folder / STATE).read_bytes()
    for path, data in before.items():
        path.write_bytes(data)
    world.restart()
    source = world.says(SAID)
    (world.folder / STATE).write_bytes(after)
    world.look()
    assert world.book.overview(NOON).thrown == 1
    _learns_nothing(world, source)
    _is_gone(world)


def test_it_throws_them_away_also_if_the_disk_says_no(tmp_path: Path) -> None:
    """Who asked is told that it is not forgotten, and the sources are gone all the same."""

    def full() -> None:
        raise OSError("disk full")

    seen = set()
    for at in range(_moments(tmp_path / "count", lambda w, _: w.book.forget([ID], w.clock.now()))):
        world, hand, _, source = _learning(tmp_path / f"no-{at}")
        hand.arm(at, full)
        try:
            world.book.forget([ID], world.clock.now())
            said = "done"
        except OSError:
            said = "the disk said no"
        hand.arm(-1, lambda: None)
        thrown = world.book.overview(NOON).thrown == 1
        seen.add((said, thrown))
        if thrown:
            _learns_nothing(world, source)
        else:
            assert not world.book.forgotten(ID), at
            assert HAS in world.used(), at
    assert seen == {("done", True), ("the disk said no", True), ("the disk said no", False)}


class NoState(Interrupted):
    """A disk that has no room for the state, when the test says so."""

    full = False

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        if self.full and name == STATE:
            raise OSError("disk full")
        return super().exchange(name, data, mark)


def test_who_is_told_no_has_forgotten_nothing_and_what_waited_is_gone(tmp_path: Path) -> None:
    """The id could not be written: who asked knows it, and the memory is there as it was."""
    files: list[NoState] = []

    def through(inner: MemoryFiles) -> NoState:
        files.append(NoState(inner, Hand()))
        return files[-1]

    world = World(tmp_path, through=through)
    world.add(A_BLOCK)
    world.look()
    world.says(SAID)
    files[-1].full = True
    with pytest.raises(OSError, match="disk full"):
        world.book.forget([ID], world.clock.now())
    assert world.book.held().sources.waiting == {}
    files[-1].full = False
    assert not world.book.forgotten(ID) and HAS in world.used()


def _asks_for_the_words(world: World, source: str) -> object:
    return world.book.said(source, world.clock.now())


def _brings_what_nobody_can_read(world: World, source: str) -> object:
    return world.book.learn(source, "Ecco!", "end_turn", world.clock.now())


@pytest.mark.parametrize("asks", [_asks_for_the_words, _brings_what_nobody_can_read])
def test_the_files_are_looked_at_before_anything_is_said_of_it(
    tmp_path: Path, asks: Callable[[World, str], object]
) -> None:
    """The person took something away a moment ago, and nobody has looked since."""
    world, _, _, source = _learning(tmp_path)
    world.take_away(HAS)
    with pytest.raises(MemoryRefused) as refused:
        asks(world, source)
    assert refused.value.code is Refusal.NOT_WAITING


async def test_a_gesture_comes_before_a_birth_or_after_it(tmp_path: Path) -> None:
    """The lock is one. After it, the new one is there like any other, and the page of the forgotten
    one shows it: «others with the same words»."""
    for gesture_first in (True, False):
        async with house(tmp_path / str(gesture_first)) as one:
            await one.says_yes()
            source = await one.learning.hears(SAID)
            found = await one.learning.learns(source, answer(AGAIN), "end_turn")
            assert found is not None
            (mine,) = found.born
            source = await one.learning.hears(SAID)
            learns = one.learning.learns(source, answer(AGAIN | {"phrase": OTHER}), "end_turn")
            both = [one.room.forget(mine), learns]
            done = await asyncio.gather(
                *(both if gesture_first else reversed(both)), return_exceptions=True
            )
            seen = await one.room.overview()
            assert seen is not None
            if gesture_first:
                assert isinstance(done[1], MemoryRefused)
                assert done[1].code is Refusal.NOT_WAITING
                assert (seen.total, seen.thrown) == (0, 1)
                continue
            assert seen.total == 1
            (item,) = (await one.room.search(WORD, archive=False)).items
            assert item.memory.phrase == OTHER


async def _is_locked(lock: asyncio.Lock) -> None:
    while not lock.locked():
        await asyncio.sleep(0)


async def test_who_stops_waiting_leaves_neither_half_a_birth_nor_its_source(tmp_path: Path) -> None:
    async with house(tmp_path) as one:
        await one.says_yes()
        source = await one.learning.hears(SAID)
        task = asyncio.create_task(
            one.learning.learns(source, answer(AGAIN, CLASS), "end_turn")  # type: ignore[arg-type]
        )
        await first(_is_locked(one.room._lock), "the birth has the lock of the memory", task)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        seen = await one.room.overview()
        assert seen is not None
        assert (seen.waiting, seen.lost, seen.total) in ((0, 0, 2), (1, 0, 0))


# The hand in a file -----------------------------------------------------------------------------


@pytest.mark.parametrize("where", [GUSTI, GOALS], ids=["the same file", "another file"])
def test_a_hand_that_takes_it_away_while_it_is_written_wins(tmp_path: Path, where: str) -> None:
    """**At every moment up to the last look nothing is born.** After that one the birth is over,
    and what the person does comes after it."""
    counted, hand, noted, source = _learning(tmp_path / "count", where)
    hand.arm(-1, lambda: None)
    hand.moment = -1
    counted.learns(source, AGAIN, CLASS)
    moments, last_look = hand.moment + 1, noted.last_look
    assert last_look > noted.wrote, "the last thing ELA does is look"
    for at in range(moments):
        world, hand, _, source = _learning(tmp_path / str(at), where)
        editor = world.text(where).replace(f"\n{A_BLOCK}\n", "")
        assert WORD not in editor
        hand.arm(at, lambda world=world, editor=editor: world.save(editor, where))  # type: ignore[misc]
        if at > last_look:
            found = world.learns(source, AGAIN, CLASS)
            assert found is not None and len(found.born) == 2, at
            continue
        _learns_nothing(world, source)
        hand.arm(-1, lambda: None)
        assert CLASS["phrase"] not in world.used(), at
        _is_gone(world)


@pytest.mark.parametrize("again", [False, True], ids=["once", "until it is asked again"])
def test_a_hand_that_takes_it_away_and_then_a_disk_that_says_no(
    tmp_path: Path, again: bool
) -> None:
    """Some of the new ones are in a file already, and ELA cannot take them out now: it does at the
    next look that can write."""
    counted, hand, noted, source = _learning(tmp_path / "count")
    hand.arm(-1, lambda: None)
    hand.moment = -1
    counted.learns(source, AGAIN, CLASS)
    for at, after in product(range(noted.last_look), (1, 3, 5)):
        world, hand, _, source = _learning(tmp_path / f"{at}-{after}")
        editor = world.text().replace(f"\n{A_BLOCK}\n", "")

        def full(hand: Hand = hand) -> None:
            if again:
                hand.at = hand.moment + 1
            raise OSError("disk full")

        def takes(
            world: World = world,
            hand: Hand = hand,
            editor: str = editor,
            full: Callable[[], None] = full,
            after: int = after,
        ) -> None:
            world.save(editor)
            hand.at, hand.does = hand.moment + after, full

        hand.arm(at, takes)
        with pytest.raises((MemoryRefused, OSError)):
            world.learns(source, AGAIN, CLASS)
        hand.arm(-1, lambda: None)
        for _ in range(2):
            assert not {AGAIN["phrase"], CLASS["phrase"]} & set(world.used()), (at, after)
            world.later(seconds=OUT_FOR.total_seconds())
            world.later(seconds=OUT_FOR.total_seconds())
            assert world.holding(["Detesta", "ceramica"]) == [], (at, after)
            world.restart()


def test_a_birth_that_is_undone_takes_its_words_from_nobody(tmp_path: Path) -> None:
    """Nobody forgot anything: an older one with the same quote keeps it, and what waits goes on
    waiting."""

    def full() -> None:
        raise OSError("disk full")

    def again(root: Path) -> tuple[World, Hand, str, str]:
        world, hand, _, source = _learning(root)
        found = world.learns(source, AGAIN)
        assert found is not None and len(found.born) == 1
        world.later(seconds=OUT_FOR.total_seconds())
        return world, hand, world.says(SAID), world.says("E il giovedì nuoto.")

    world, hand, source, _ = again(tmp_path / "count")
    hand.arm(-1, lambda: None)
    hand.moment = -1
    world.learns(source, AGAIN | {"phrase": OTHER}, CLASS)
    for at in range(hand.moment + 1):
        world, hand, source, waits = again(tmp_path / str(at))
        before = world.used()
        hand.arm(at, full)
        try:
            world.learns(source, AGAIN | {"phrase": OTHER}, CLASS)
        except OSError:
            hand.arm(-1, lambda: None)
            assert world.used() == before, at
            assert list(world.book.held().sources.waiting) in ([waits], [source, waits]), at
        world.restart()
        assert world.used()[AGAIN["phrase"]].quote == AGAIN["quote"], at


def test_a_hand_that_undoes_a_birth_takes_the_words_of_nobody_else(tmp_path: Path) -> None:
    """The person takes away a line of theirs while another of the same words is being born: it is
    not born, and the one that was there keeps its quote. What was written of it goes at once, and
    not at the next look."""
    hers = "Ama il mare."

    def again(root: Path) -> tuple[World, Hand, str]:
        world, hand, _, source = _learning(root)
        world.add(f"- {hers}", DAYS)
        assert world.learns(source, AGAIN) is not None
        world.later(seconds=OUT_FOR.total_seconds())
        return world, hand, world.says(SAID)

    world, hand, source = again(tmp_path / "count")
    hand.arm(-1, lambda: None)
    hand.moment = -1
    world.learns(source, AGAIN | {"phrase": OTHER}, CLASS)
    undone = 0
    for at in range(hand.moment + 1):
        world, hand, source = again(tmp_path / str(at))
        hand.arm(at, lambda world=world: world.take_away(hers, name=DAYS))  # type: ignore[misc]
        try:
            world.learns(source, AGAIN | {"phrase": OTHER}, CLASS)
        except MemoryRefused as refused:
            assert refused.code is Refusal.NOT_WAITING, at
            hand.arm(-1, lambda: None)
            there = [one for one in world.holding([OTHER, "ceramica"]) if not one.startswith(".")]
            assert there == [], at
            undone += 1
        assert world.used()[AGAIN["phrase"]].quote == AGAIN["quote"], at
    assert undone > 1


def test_who_has_another_quote_now_takes_the_one_of_before_from_nobody(tmp_path: Path) -> None:
    """Two that had the same, and the person has written another in the first."""
    world, _, _, source = _learning(tmp_path)
    found = world.learns(source, AGAIN)
    assert found is not None
    world.learns(world.says(SAID), AGAIN | {"phrase": OTHER, "topic": "Le giornate"})
    world.change(f": «{AGAIN['quote']}»", ": «mai più, grazie»")
    world.book.forget(found.born, world.clock.now())
    assert world.used()[OTHER].quote == AGAIN["quote"]


def test_what_ela_keeps_to_put_a_file_back_has_nothing_of_who_was_forgotten(
    tmp_path: Path,
) -> None:
    """The whole file is gone, and of what was in it the person forgets one: its words are in the
    process no more, and another that had the same quote goes back without it, where it was."""
    world, _, _, source = _learning(tmp_path, GOALS)
    first = world.learns(source, AGAIN)
    other = world.learns(world.says(SAID), AGAIN | {"phrase": OTHER})
    assert first is not None and other is not None
    (world.folder / GUSTI).unlink()
    world.look()
    assert AGAIN["quote"] in repr(world.book.held())
    world.book.forget(first.born, world.clock.now(), missing=True)
    for gone in (AGAIN["phrase"], AGAIN["quote"]):
        assert gone not in repr(world.book.held())
    world.book.put_back(other.born, world.clock.now())
    assert world.used()[OTHER].quote is None
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding([AGAIN["phrase"], AGAIN["quote"]]) == []


NOT_ONE_OF_ELA_S = b"\xff\xfe\x00"


def _taken(world: World) -> None:
    world.take_away(HAS)


def _not_understood(world: World) -> None:
    world.change(f"  detto da te il 2026-12-28: «mai {WORD}»", "  chissà quando")


def _not_read(world: World) -> None:
    (world.folder / GUSTI).write_bytes(NOT_ONE_OF_ELA_S)


def _in_the_archive(world: World) -> None:
    world.take_away(HAS)
    (world.folder / "archivio").mkdir(exist_ok=True)
    (world.folder / "archivio" / GUSTI).write_text(f"{A_BLOCK}\n", encoding="utf-8")


def _no_folder(world: World) -> None:
    world.folder.rename(world.folder.with_name("altrove"))


TAKES = {
    "it took the block away": _taken,
    "ela does not understand the block any more": _not_understood,
    "ela cannot read the file any more": _not_read,
    "it put it in the archive": _in_the_archive,
    "the folder is not there": _no_folder,
}


@pytest.mark.parametrize("what", TAKES)
def test_a_memory_that_is_not_in_use_any_more_throws_them_away(tmp_path: Path, what: str) -> None:
    """At once, and without the ten minutes."""
    world, _, _, source = _learning(tmp_path)
    TAKES[what](world)
    world.look()
    assert world.book.overview(NOON).thrown == 1
    with pytest.raises(MemoryRefused) as refused:
        world.learns(source, AGAIN)
    assert refused.value.code is Refusal.NOT_WAITING


def test_the_hand_that_takes_one_out_of_the_archive_throws_them_away(tmp_path: Path) -> None:
    """It is over, and taken away all the same: what waits may say it again."""
    world, _, _, source = _learning(tmp_path)
    world.change(f": «mai {WORD}» · per sempre", " · fino al 2026-12-27")
    assert HAS in world.archived()
    assert world.book.overview(NOON).thrown == 0
    world.take_away(HAS, name=f"archivio/{GUSTI}")
    world.look()
    assert world.book.overview(NOON).thrown == 1
    _learns_nothing(world, source)
    _is_gone(world)


def test_what_takes_nothing_away_throws_nothing_away(tmp_path: Path) -> None:
    """A correction, a line of theirs, a file of another name, a memory whose time is over."""
    world, _, _, source = _learning(tmp_path)
    world.change(HAS, f"Odia lo {WORD}.")
    world.add("Una nota mia.")
    world.add("- Ama il mare.")
    world.look()
    world.add(
        "- Parte per Lisbona.\n"
        "  detto da te il 2026-12-28: «parto» · fino al 2026-12-29 · lo so\n"
        "  trovalo con: parto · l1sb0na2"
    )
    assert "Parte per Lisbona." in world.used()
    world.later(days=2)
    assert "Parte per Lisbona." in world.archived()
    text = world.text()
    world.save(text, "a-tavola.md")
    (world.folder / GUSTI).unlink()
    world.look()
    above = world.book.overview(world.clock.now())
    assert (above.waiting, above.thrown) == (1, 0)
    found = world.learns(source, CLASS)
    assert found is not None and len(found.born) == 1


def test_a_new_memory_has_none_of_the_sources_of_the_old(tmp_path: Path) -> None:
    """They are in the book of theirs: to start over is to open another."""
    world, _, _, source = _learning(tmp_path / "old")
    another = World(tmp_path / "new")
    with pytest.raises(MemoryRefused) as refused:
        another.book.learn(source, answer(AGAIN), "end_turn", NOON)
    assert refused.value.code is Refusal.NOT_WAITING
    assert world.book.overview(NOON).waiting == 1


# The words of the others ------------------------------------------------------------------------


def _siblings(root: Path) -> tuple[World, str, str]:
    """Two memories of the same words, one of them forgotten; the text an editor still has."""
    world = World(root)
    found = world.learns(world.says(SAID), AGAIN, CLASS)
    assert found is not None
    editor = world.text(DAYS)
    assert "«il martedì ho ceramica»" in editor
    world.book.forget([found.born[0]], world.clock.now())
    return world, found.born[1], editor


def _without_words(world: World, identifier: str) -> None:
    for _ in range(2):
        world.later(seconds=OUT_FOR.total_seconds())
        world.later(seconds=OUT_FOR.total_seconds())
        assert world.used()[CLASS["phrase"]].id == identifier
        assert world.used()[CLASS["phrase"]].quote is None
        assert world.holding([WORD, "ho ceramica"]) == []
        assert "ho ceramica" not in repr(world.book.held())
        world.restart()


def test_the_others_of_the_same_words_lose_them(tmp_path: Path) -> None:
    """Also where the words are not the same: they were said together."""
    world, sibling, _ = _siblings(tmp_path)
    assert "  detto da te il 2026-12-28 · finché non cambia · lo so\n" in world.text(DAYS)
    _without_words(world, sibling)


def test_an_editor_left_open_does_not_give_them_back(tmp_path: Path) -> None:
    world, sibling, editor = _siblings(tmp_path)
    for _ in range(2):
        world.save(editor, DAYS)
        _without_words(world, sibling)


def test_neither_does_the_hand_that_puts_the_block_back(tmp_path: Path) -> None:
    world, sibling, editor = _siblings(tmp_path)
    world.save(editor.split("\n\n- Il martedì")[0] + "\n", DAYS)
    world.look()
    world.book.put_back([sibling], world.clock.now())
    _without_words(world, sibling)
    world.save(editor.split("\n\n- Il martedì")[0] + "\n", DAYS)
    world.look()
    world.save(editor, DAYS)
    _without_words(world, sibling)


def test_neither_does_a_second_line_mended_months_later(tmp_path: Path) -> None:
    world, sibling, editor = _siblings(tmp_path)
    world.save(editor.replace("detto da te", "ditto da te"), DAYS)
    world.look()
    assert world.used() == {}
    world.restart()
    world.later(days=90)
    world.save(editor, DAYS)
    _without_words(world, sibling)


def test_neither_does_a_copy_of_its_block(tmp_path: Path) -> None:
    """Two blocks with its id: ELA uses one, and in neither are the words."""
    world, sibling, editor = _siblings(tmp_path)
    block = "- " + editor.split("\n- ")[1].rstrip("\n")
    world.add(block, GOALS)
    world.add(block, DAYS)
    world.look()
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding(["ho ceramica"]) == []
    assert {one.memory.id for one in world.book.in_use()} >= {sibling}


@pytest.mark.parametrize(
    ("said", "loses"),
    [
        ("non lo posso vedere", True),
        (f"lo {WORD} non lo posso vedere, e poi", True),
        (f"Lo {WORD.upper()} non lo posso vedere", True),
        ("lo posso vedere domani", False),
        ("non lo posso vederea", False),
        ("io parto", False),
        ("che non", False),
    ],
)
def test_a_quote_that_is_in_the_forgotten_one_goes_too(
    tmp_path: Path, said: str, loses: bool
) -> None:
    """Said another time: in theirs, or with theirs inside, word by word. One that says nothing by
    itself is in no quote."""
    world = World(tmp_path)
    found = world.learns(world.says(SAID), AGAIN)
    other = world.learns(world.says(f"Ecco: {said}."), proposed("Un'altra cosa.", said))
    assert found is not None
    if said == "che non":
        assert other is not None and other.born == ()
        return
    world.book.forget([found.born[0]], world.clock.now())
    (left,) = world.used().values()
    assert (left.quote is None) is loses


@pytest.mark.parametrize("when", ["before the fall", "while ela is not there"])
def test_a_quote_of_another_time_goes_too_after_a_fall(tmp_path: Path, when: str) -> None:
    """ELA has not the words of the one that was taken away any more, and knows all the same who
    has them: ids, which its state keeps."""
    world = World(tmp_path)
    found = world.learns(world.says(SAID), AGAIN)
    for phrase, quote in (
        (CLASS["phrase"], f"lo {WORD} non lo posso vedere, e poi"),
        ("Un'altra cosa.", "compro il pane"),
    ):
        other = world.learns(world.says(f"Ecco: {quote}."), proposed(phrase, quote))
        assert found is not None and other is not None
    if when == "before the fall":
        world.take_away(AGAIN["phrase"])
        world.look()
        world.restart()
    else:
        world.restart()
        world.take_away(AGAIN["phrase"])
        world.restart()
    world.later(seconds=WAIT.total_seconds())
    for one in world.book.overview(world.clock.now()).absent:
        world.book.forget([one.id], world.clock.now())
    world.later(seconds=OUT_FOR.total_seconds())
    used = world.used()
    assert used[CLASS["phrase"]].quote is None and used["Un'altra cosa."].quote == "compro il pane"
    assert world.holding([WORD]) == []


# Days at random ---------------------------------------------------------------------------------


class Days:
    """A person who says, corrects, takes away and forgets; a model that answers late, of what was
    said and of what is over by now; falls.

    Everything said has a word of its own, in its quote and in its phrases: what is forgotten can
    be looked for."""

    def __init__(self, root: Path, seed: int) -> None:
        self.dice = random.Random(seed)
        self.hand = Hand()
        self.world = World(root, through=lambda files: Interrupted(files, self.hand))
        self.said = 0
        self.flying: list[tuple[str, int]] = []
        self.beside: list[Near] = []
        """What was asked of a memory that was born, and is not answered yet."""
        self.never: set[str] = set()
        """Words that are nowhere, from here on."""
        self.forgotten: set[str] = set()
        self.rootless: set[str] = set()
        """What ELA fell while it was writing: of the memories that are there nobody knows any more
        that they come from the same words (ADR 0088 §3)."""
        self.aside: set[str] = set()
        """Who was set aside, in every day there was."""

    def says(self) -> None:
        self.said += 1
        source = self.world.says(f"Ti dico la cosa q{self.said}q, e poi la cosa r{self.said}r.")
        self.flying.append((source, self.said))

    def answers(self) -> None:
        if not self.flying:
            return
        source, n = self.flying.pop(self.dice.randrange(len(self.flying)))
        self.writes = f"{n}"
        topic = self.dice.choice(["Le giornate", "altro", "Gusti e ciò che non sopporti"])
        given = [
            proposed(f"Il viaggio p{n}p.", f"la cosa q{n}q"),
            proposed(f"Il viaggio s{n}s.", f"la cosa r{n}r", topic=topic),
        ]
        try:
            found = self.world.learns(source, *given[: self.dice.choice([1, 2])])
        except MemoryRefused as refused:
            assert refused.code is Refusal.NOT_WAITING
            return
        for born in found.born if found is not None else ():
            try:
                self.beside.append(self.world.book.near(born, self.world.clock.now()))
            except MemoryRefused as refused:
                assert refused.code is Refusal.NOTHING_NEAR

    def is_over(self) -> None:
        """A number, any number: the model is wrong, too."""
        if not self.beside:
            return
        near = self.beside.pop(self.dice.randrange(len(self.beside)))
        older = [(one.id, one.seen) for one in near.older]
        said = json.dumps({"over": [self.dice.randrange(len(older) + 2)]})
        new, now = (near.new.id, near.new.seen), self.world.clock.now()
        try:
            done = self.world.book.takes_over(new, older, said, "end_turn", now)
        except MemoryRefused as refused:
            assert refused.code is Refusal.CHANGED
        else:
            assert done is not None and near.new.phrase in self.world.used()
            self.aside |= {*done.over}

    def _one(self, *, archive: bool = False) -> tuple[str, str, str] | None:
        used = self.world.used() | (self.world.archived() if archive else {})
        phrases = sorted(one for one in used if re.fullmatch(r"Il viaggio \w+\.( Già\.)*", one))
        if not phrases:
            return None
        phrase = self.dice.choice(phrases)
        return used[phrase].id, phrase, re.findall(r"([ps]\d+)[ps]", phrase)[0]

    def corrects(self) -> None:
        if one := self._one():
            self.world.book.correct(one[0], f"{one[1]} Già.", self.world.clock.now())

    def forgets(self) -> None:
        if one := self._one(archive=True):
            waited = {n for source, n in self.flying if source in self._waiting()}
            self.world.book.forget([one[0]], self.world.clock.now())
            self._is_forgotten(one[0], one[2], waited)

    def _waiting(self) -> set[str]:
        return set(self.world.book.held().sources.waiting)

    def _is_forgotten(self, identifier: str, its: str, waited: set[int]) -> None:
        """Its quote is nowhere, and the one of the other of the same words."""
        self.forgotten.add(identifier)
        quote, n = {"p": "q", "s": "r"}[its[0]], its[1:]
        self.never |= {f"{one}{n}{one}" for one in (quote if n in self.rootless else "qr")}
        self.never |= {f"{letter}{one}{letter}" for one in waited for letter in "pqrs"}

    def takes_away(self) -> None:
        """With the hand, and ten minutes go by."""
        if one := self._one():
            waited = {n for source, n in self.flying if source in self._waiting()}
            (item,) = [i for i in self.world.book.in_use() if i.memory.id == one[0]]
            self.world.take_away(one[1], name=item.file)
            self.world.look()
            self.world.later(seconds=WAIT.total_seconds())
            if absent := [i.id for i in self.world.book.overview(NOON).absent if i.asks]:
                self.world.book.forget(absent, self.world.clock.now(), missing=True)
            assert self.world.book.forgotten(one[0])
            self._is_forgotten(one[0], one[2], waited)

    def falls(self) -> None:
        """In the middle of something, or of nothing."""
        does = self.dice.choice(
            [self.answers, self.forgets, self.corrects, self.is_over, lambda: None]
        )
        there = self.world.used() | self.world.archived()
        was = {one.id: one.phrase for one in there.values()}
        self.hand.arm(self.dice.randrange(40), _falls)
        waited = {n for source, n in self.flying if source in self._waiting()}
        try:
            does()
        except Falls:
            self.hand.arm(-1, lambda: None)
            if does == self.answers:
                self.rootless.add(self.writes)
            for one, phrase in was.items():
                if self.world.book.forgotten(one) and (its := re.findall(r"([ps]\d+)[ps]", phrase)):
                    self._is_forgotten(one, its[0], waited)
        self.hand.arm(-1, lambda: None)
        self.world.restart()

    def an_old_editor(self) -> None:
        """What was there a while ago is saved over what there is."""
        file = self.dice.choice([GUSTI, DAYS])
        text = self.world.text(file)
        self.dice.choice([self.forgets, self.answers, self.corrects, self.is_over])()
        self.world.save(text, file)
        self.world.look()

    def holds(self) -> None:
        there = [*self.world.used().values(), *self.world.archived().values()]
        assert not self.forgotten & {one.id for one in there}
        sources = self.world.book.held().sources
        kept = {*sources.touched, *sources.learned}
        assert not self.forgotten & kept, "what nobody asks for any more would grow for ever"
        self.world.later(seconds=OUT_FOR.total_seconds())
        self.world.later(seconds=OUT_FOR.total_seconds())
        everywhere = [
            path.read_bytes() for path in self.world.folder.rglob("*") if path.is_file()
        ] + [repr(self.world.book.held()).encode()]
        for word in self.never:
            assert not any(word.encode() in one for one in everywhere), word


@pytest.mark.parametrize("seed", range(12))
def test_what_was_forgotten_is_nowhere_whatever_happens(tmp_path: Path, seed: int) -> None:
    days = Days(tmp_path, seed)
    steps = [days.says] * 8 + [days.answers] * 8 + [days.is_over] * 6
    steps += [days.corrects, days.forgets, days.takes_away, days.falls, days.an_old_editor]
    for _ in range(100):
        days.dice.choice(steps)()
        days.holds()
    assert days.forgotten and days.never
    assert bool(days.aside) is (seed != 9), "in that one nobody is set aside"
