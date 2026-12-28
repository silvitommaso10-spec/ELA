"""What the person wrote stays, whoever writes over it and whenever ELA falls (M15.4 §1, ADR 0087
§3, §4, §5).

Every test here is a sequence that lost something once: a block that took the next one with it, a
save that came out and was thrown away, an old editor that undid what came after it.
"""

from __future__ import annotations

import errno
import os
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine import memory_files
from ela.memory import OUT_FOR, WAIT, MemoryRefused, Refusal, Source, Sure
from ela.ports import MemoryFiles
from tests.memory.support import GUSTI, NOON, World
from tests.memory.test_the_exchange import Hand, Interrupted, _left, _world

HERS = "Odia il coriandolo."
SEA = "Ama il mare."
MILAN = "Vive a Milano."
NOW = "Adora il coriandolo."
ROWS = tuple(f"Gli piace la cosa numero {one}." for one in ("uno", "due", "tre", "quattro", "sei"))
FLIGHT = (
    "- Il volo parte alle 9:40.\n"
    "  letto il 2026-12-01 su mail.example.com · finché non cambia · da una fonte poco affidabile\n"
    "  trovalo con: aereo · b3x8q1zd"
)


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def _settles(world: World) -> None:
    """Time enough for every second look there is to take."""
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())


# What is next to a block that goes ---------------------------------------------------------------


@pytest.mark.parametrize(
    "after",
    ["## Una nota mia", "> una citazione", "---", "due righe\nattaccate", "```\ncodice\n```"],
)
@pytest.mark.parametrize("how", ["forgotten", "over"])
def test_a_block_that_goes_does_not_join_the_ones_around_it(
    world: World, after: str, how: str
) -> None:
    """A list without empty lines, and then something else: the empty line after the last one was
    the only one between the first and what follows."""
    until = "\n  detto da te il 2026-12-28 · fino al 2026-12-28 · lo so" if how == "over" else ""
    world.save(f"{world.text()}\n- {HERS}\n- {SEA}{until}\n\n{after}\n\n- {MILAN}\n")
    memories = world.used()
    if how == "forgotten":
        world.book.forget([memories[SEA].id], NOON)
    else:
        world.clock.advance(timedelta(days=1))
    assert set(world.used()) == {HERS, MILAN}
    assert f"\n\n{after}\n\n- {MILAN}\n" in world.text()
    assert len(world.book.overview(world.clock.now()).strange) == len(
        [one for one in after.split("\n\n") if one]
    )


@pytest.mark.parametrize("title", ["Cose che odio:", "Cibo"])
@pytest.mark.parametrize("after", [f"\n- {MILAN}\n", "```\ncodice\n```\n", ""])
def test_a_title_left_alone_is_not_a_memory(world: World, title: str, after: str) -> None:
    """With nothing under it any more it is still the title it was: a gesture of ELA's does not make
    a memory of a line that was none. Its words stay as they were."""
    world.save(f"{world.text()}\n{title}\n- {HERS}\n- {SEA}\n{after}")
    memories = world.used()
    world.book.forget([memories[HERS].id], NOON)
    world.book.forget([memories[SEA].id], NOON)
    for _ in range(2):
        assert set(world.used()) == ({MILAN} if MILAN in after else set())
        assert f"\n{title}\n" in world.text()
        world.restart()


# An id is looked for everywhere ------------------------------------------------------------------


@pytest.mark.parametrize("encoding", ["latin-1", "utf-16", "utf-16-be", "utf-32"])
@pytest.mark.parametrize("where", ["obiettivi.md", "spostati.md", "spostati.txt"])
def test_an_id_in_a_page_ela_cannot_read_is_not_missing(
    world: World, where: str, encoding: str
) -> None:
    """The block was moved in a file saved in another encoding: it is there, and the view says so.
    Saved again in a way ELA reads, it is used again."""
    memories = world.remember(*ROWS)
    text = world.text()
    at = text.index(f"- {ROWS[0]}")
    block = text[at : text.index(f"- {ROWS[1]}")]
    page = "# È altrove\n\n" + block
    (world.folder / where).write_bytes(page.encode(encoding))
    world.save(text.replace(block, ""))
    assert set(world.used()) == set(ROWS[1:])
    seen = world.book.overview(NOON)
    assert seen.absent == ()
    assert [(one.id, one.file) for one in seen.elsewhere] == [(memories[ROWS[0]].id, where)]
    world.later(seconds=2 * WAIT.total_seconds())
    (world.folder / where).write_text(page, encoding="utf-8")
    assert set(world.used()) == set(ROWS[1:] if where.endswith(".txt") else ROWS)


@pytest.mark.parametrize("target", ["an old editor", "without its first line", "a copy over it"])
def test_what_is_pasted_first_and_cut_after_is_moved(world: World, target: str) -> None:
    """Pasted in a file whose editor had not seen ELA's last writing: the same block is in two
    files, one is used and the other is said. ELA takes neither away, so the cut leaves one."""
    memories = world.remember(*ROWS)
    world.remember(SEA, name="obiettivi.md")
    text, there = world.text(), world.text("obiettivi.md")
    block = text[text.index(f"- {ROWS[0]}") : text.index(f"- {ROWS[1]}")]
    world.add(f"- {MILAN}", "obiettivi.md")
    world.look()
    if target == "an old editor":
        world.save(f"{there}\n{block}", "obiettivi.md")
    elif target == "without its first line":
        world.save(f"{world.text('obiettivi.md').split(chr(10), 1)[1]}\n{block}", "obiettivi.md")
    else:
        world.save(text, "obiettivi.md")
    world.look()
    assert "obiettivi.md" in [one.file for one in world.book.overview(NOON).strange]
    world.take_away(ROWS[0])
    assert world.used()[ROWS[0]] == memories[ROWS[0]]
    world.later(seconds=2 * WAIT.total_seconds())
    assert ROWS[0] in world.used()


def test_what_is_taken_away_while_a_page_cannot_be_read_at_all_is_asked(world: World) -> None:
    """Nobody can look in it: the block may have been moved there."""
    world.remember(*ROWS)
    with (world.folder / "spostati.md").open("wb") as opened:
        opened.truncate(memory_files.MOST_READ + 1)
    world.take_away(ROWS[0])
    world.look()
    assert [(one.phrase, one.asks) for one in world.book.overview(NOON).absent] == [(ROWS[0], True)]


@pytest.mark.parametrize("what", ["a block ELA does not understand", "not a text"])
def test_forgetting_says_where_a_page_still_has_it(world: World, what: str) -> None:
    identifier = world.remember(*ROWS)[ROWS[0]].id
    text = world.text()
    block = text[text.index(f"- {ROWS[0]}") : text.index(f"- {ROWS[1]}")]
    if what == "not a text":
        (world.folder / "copia.md").write_bytes(b"\xff\n" + block.encode())
    else:
        world.save(f"{block.rstrip()}\n  una riga in più\n", "copia.md")
    world.look()
    assert world.book.forget([identifier], NOON).left_in == ("copia.md",)
    assert set(world.used()) == set(ROWS[1:])


def test_a_file_that_could_not_be_opened_once_is_tried_again(tmp_path: Path) -> None:
    """A permission put back changes nothing a look sees: ELA does not take the answer of a moment
    for the one of the file."""

    class Closed(Interrupted):
        closed = False

        def read(self, name: str) -> bytes | None:
            return None if self.closed and name == GUSTI else super().read(name)

    world, hand = _world(tmp_path)
    world.remember(HERS, SEA)
    files = Closed(world.book._files, hand)
    world.book._files = files
    files.closed = True
    world.save(world.text() + "\n")
    assert world.used() == {}
    assert world.book.overview(NOON).absent == ()
    files.closed = False
    assert set(world.used()) == {HERS, SEA}


# A fall, and the save that had come out ----------------------------------------------------------


class Falls(Exception):
    """ELA, killed."""


class FallsAfter(Interrupted):
    """The person saves just before ELA's first exchange of their file, and ELA dies just after."""

    saves: Callable[[], object] | None = None

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        if name != GUSTI or self.saves is None:
            return super().exchange(name, data, mark)
        self.saves()
        self.saves = None
        super().exchange(name, data, mark)
        raise Falls


def _falls_on_a_save(world: World, hand: Hand, save: Callable[[], object]) -> None:
    files = FallsAfter(world.book._files, hand)
    files.saves = save
    world.book._files = files
    with pytest.raises(Falls):
        world.look()


def test_a_save_that_came_out_just_before_a_fall_is_the_file(tmp_path: Path) -> None:
    """Whole: a note, two lines together, a changed second line, and a read one that stays read."""
    world, hand = _world(tmp_path)
    world.add(FLIGHT)
    memories = world.remember(HERS)
    world.add(f"- {SEA}")

    def save() -> None:
        text = (
            world.text()
            .replace("9:40", "10:40")
            .replace("finché non cambia · lo so · delicato", "per sempre · credo che sia così")
        )
        world.save(f"{text}\n> una nota mia\n\ndue righe\nattaccate\n\n- {MILAN}\n")

    _falls_on_a_save(world, hand, save)
    world.restart()
    used = world.used()
    assert set(used) == {"Il volo parte alle 10:40.", HERS, SEA, MILAN}
    flight = used["Il volo parte alle 10:40."]
    assert (flight.source, flight.where, flight.sure) == (
        Source.READ,
        "mail.example.com",
        Sure.UNRELIABLE,
    )
    assert (used[HERS].id, used[HERS].sure) == (memories[HERS].id, Sure.THINK)
    assert "\n> una nota mia\n\ndue righe\nattaccate\n" in world.text()
    _settles(world)
    assert _left(world) == []


def test_a_save_ela_cannot_read_that_came_out_just_before_a_fall_is_there(tmp_path: Path) -> None:
    world, hand = _world(tmp_path)
    world.add(f"- {HERS}")
    said = "- È già l'ora.\n".encode("latin-1")
    _falls_on_a_save(world, hand, lambda: (world.folder / GUSTI).write_bytes(said))
    world.restart()
    _settles(world)
    held = [one.read_bytes() for one in world.folder.iterdir() if one.is_file()]
    assert said in held


def test_a_fall_while_a_late_save_goes_back_loses_neither(tmp_path: Path) -> None:
    """The late save has just taken the place of ELA's file, with a correction and a line born after
    it; ELA falls before it has worked out the two together."""
    world, hand = _world(tmp_path)
    identifier = world.remember(HERS, SEA)[HERS].id
    (out, *_) = sorted(_left(world), reverse=True)
    late = (world.folder / GUSTI).read_text(encoding="utf-8")
    world.book.correct(identifier, "Adora il coriandolo.", NOON)
    world.remember(MILAN)
    (world.folder / out).write_text(f"{late}\n- {ROWS[0]}\n", encoding="utf-8")
    files = FallsAfter(world.book._files, hand)
    files.saves = lambda: None
    world.book._files = files
    with pytest.raises(Falls):
        world.later(seconds=OUT_FOR.total_seconds())
    assert ROWS[0] in world.text()
    world.restart()
    _settles(world)
    used = world.used()
    assert set(used) == {"Adora il coriandolo.", SEA, MILAN, ROWS[0]}
    assert used["Adora il coriandolo."].id == identifier
    assert _left(world) == []


def test_what_the_person_wrote_after_a_fall_wins_over_what_had_come_out(tmp_path: Path) -> None:
    """They do not know that a save of theirs is aside, and write it again another way: the last one
    is used, and the other is there to be looked at."""
    world, hand = _world(tmp_path)
    identifier = world.remember(HERS, SEA)[HERS].id
    world.add(f"- {MILAN}")
    _falls_on_a_save(
        world, hand, lambda: world.save(world.text().replace(HERS, "Adora il coriandolo."))
    )
    world.change(HERS, "Tollera il coriandolo.")
    world.restart()
    _settles(world)
    used = world.used()
    assert set(used) == {"Tollera il coriandolo.", SEA, MILAN}
    assert used["Tollera il coriandolo."].id == identifier
    aside = f"{GUSTI}.non-letto"
    assert "Adora il coriandolo." in world.text(aside)
    assert aside in [one.file for one in world.book.overview(world.clock.now()).strange]


@pytest.mark.parametrize("how", ["a fall", "a folder that is back", "a disk that says no"])
def test_a_line_forgotten_does_not_come_back_from_what_had_come_out(
    tmp_path: Path, how: str
) -> None:
    """The person wrote a line, ELA gave it an id, and beside the file is still the one without."""
    world, _ = _world(tmp_path)
    identifier = world.remember(HERS, SEA)[HERS].id
    assert _left(world)
    world.book.forget([identifier], NOON)
    if how == "a fall":
        world.restart()
    elif how == "a folder that is back":
        away = world.folder.rename(tmp_path / "altrove")
        world.look()
        away.rename(world.folder)
    else:
        files = world.book._files

        class Refuses(Interrupted):
            def remove(self, name: str) -> None:
                raise OSError(errno.EIO, "no")

        world.book._files = Refuses(files, Hand())
        with pytest.raises(OSError, match="no"):
            world.later(seconds=OUT_FOR.total_seconds())
        world.restart()
    _settles(world)
    assert set(world.used()) == {SEA}
    assert world.holding(["coriandolo"]) == []


@pytest.mark.parametrize("call", ["write", "fsync"])
def test_a_disk_that_is_full_leaves_no_word_beside_the_files(
    world: World, monkeypatch: pytest.MonkeyPatch, call: str
) -> None:
    world.add(f"- {HERS}")
    before = {one.name for one in world.folder.iterdir()}

    def full(*_: object) -> None:
        raise OSError(errno.ENOSPC, "no room")

    with monkeypatch.context() as patched:
        if call == "fsync":
            patched.setattr(memory_files.os, "fsync", full)
        else:
            real = os.fdopen

            def opened(*args: Any, **kwargs: Any) -> Any:
                file = real(*args, **kwargs)
                if "w" in args[1]:
                    file.write = full
                return file

            patched.setattr(memory_files.os, "fdopen", opened)
        with pytest.raises(OSError, match="no room"):
            world.look()
    assert {one.name for one in world.folder.iterdir()} == before
    assert set(world.used()) == {HERS}


# An editor opened before -------------------------------------------------------------------------


def test_an_editor_without_the_first_line_undoes_nothing(world: World) -> None:
    """The person writes the first line again their way, and their editor does not see that ELA put
    hers back: what it saves next has no version, and nobody can say how old it is."""
    memories = world.remember(*ROWS)
    editor = "# I miei gusti\n" + world.text().split("\n", 1)[1]
    world.save(editor)
    world.look()
    world.book.correct(memories[ROWS[0]].id, "Gli piace il mare.", NOON)
    world.add(f"- {MILAN}")
    world.look()
    world.save(f"{editor}\n- {SEA}\n")
    assert set(world.used()) == {"Gli piace il mare.", *ROWS[1:], SEA}
    absent = world.book.overview(NOON).absent
    assert [(one.phrase, one.asks) for one in absent] == [(MILAN, True)]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("lo so", "lo so · delicato"),
        ("finché non cambia", "fino al 2027-03-04"),
        ("letto il 2026-12-28 su example.com", "detto da te il 2026-12-28"),
    ],
)
def test_an_old_editor_does_not_undo_the_second_line(world: World, before: str, after: str) -> None:
    line = "detto da te il 2026-12-28 · finché non cambia · lo so"
    if before.startswith("letto"):
        line = f"{before} · finché non cambia · da una fonte poco affidabile"
    world.add(f"- {HERS}\n  {line}\n  b3x8q1zd")
    world.look()
    editor = world.text()
    changed = line.replace(before, after).replace("da una fonte poco affidabile", "lo so")
    world.change(line, changed)
    memory = world.used()[HERS]
    world.save(f"{editor}\n- {SEA}\n")
    assert world.used()[HERS] == memory
    assert set(world.used()) == {HERS, SEA}


def test_an_old_second_line_that_comes_back_with_ela_off_is_delicate(world: World) -> None:
    """ELA knows that it is old and has not the words of the last: what it can say for sure is that
    it does not know whether the person had said it was delicate."""
    line = "detto da te il 2026-12-28 · finché non cambia · lo so"
    world.add(f"- {HERS}\n  {line}\n  b3x8q1zd")
    world.look()
    editor = world.text()
    world.change(line, f"{line} · delicato")
    world.look()
    world.save(editor)
    world.restart()
    assert world.used()[HERS].delicate
    world.change(" · delicato", "")
    assert not world.used()[HERS].delicate  # and now the person says it


def test_a_correction_from_the_view_does_not_cover_a_newer_one(tmp_path: Path) -> None:
    """The person saves another phrase after ELA looked and before it writes: they are shown it, and
    say again."""
    world, _ = _world(tmp_path)
    identifier = world.remember(HERS, SEA)[HERS].id
    files = world.book._files

    class Meanwhile(Interrupted):
        done = False

        def exchange(self, name: str, data: bytes, mark: str) -> str | None:
            if name == GUSTI and not self.done:
                self.done = True
                world.change(HERS, "Tollera il coriandolo.")
            return super().exchange(name, data, mark)

    world.book._files = Meanwhile(files, Hand())
    with pytest.raises(MemoryRefused) as refused:
        world.book.correct(identifier, "Adora il coriandolo.", NOON)
    assert refused.value.code is Refusal.CHANGED
    assert set(world.used()) == {"Tollera il coriandolo.", SEA}


# Names -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("title", ["Viaggi · 2026", "Gite · 2026 · 12", "Squadra · Juve"])
def test_a_title_of_the_person_s_is_kept_whole(world: World, title: str) -> None:
    """Four signs after a dot are an id only when they are one of ELA's."""
    world.save(f"# {title}\n\n- {HERS}\n", "viaggi.md")
    assert set(world.used()) == {HERS}
    assert world.text("viaggi.md").startswith(f"# {title} · ")
    assert "viaggi.md" in {one.file for one in world.book.overview(NOON).topics}
    before = world.text("viaggi.md")
    world.restart()
    world.look()
    assert world.text("viaggi.md") == before


@pytest.mark.parametrize("broken", ["{id}", "{id} · due", "{ID} · 7"])
def test_a_first_line_that_was_broken_is_mended(world: World, broken: str) -> None:
    """What is left of ELA's part of it does not become part of the name."""
    world.remember(HERS)
    name, topic, _ = world.text().split("\n", 1)[0].rsplit(" · ", 2)
    rest = world.text().split("\n", 1)[1]
    world.save(f"{name} · {broken.format(id=topic, ID=topic.upper())}\n{rest}")
    assert set(world.used()) == {HERS}
    assert world.text().startswith(f"{name} · {topic} · ")


@pytest.mark.parametrize(("length", "read"), [(200, True), (201, False), (255, False)])
def test_a_name_too_long_to_write_beside_is_said(world: World, length: int, read: bool) -> None:
    """The names ELA gives a file while it writes are longer: the disk would refuse them, and with
    them every use of the memory."""
    name = "è" * 98 + "e" * (length - 199) + ".md"
    assert len(name.encode()) == length
    world.save(f"- {SEA}\n", "breve.md")
    (world.folder / "breve.md").rename(world.folder / name)
    world.remember(HERS)
    assert set(world.used()) == ({HERS, SEA} if read else {HERS})
    shown = [one for one in world.book.overview(NOON).strange if one.file == name]
    assert [("accorcialo" in one.why, one.line) for one in shown] == ([] if read else [(True, 1)])


def test_a_name_with_another_capital_is_the_same_place(world: World) -> None:
    """On a disk where ``gusti.md`` and ``Gusti.md`` are one name, as the one of a Mac, its archive
    is one too; where they are two, it is the one that is there."""
    world.add(f"- {HERS}\n  detto da te il 2026-12-28 · fino al 2026-12-28 · lo so")
    world.look()
    world.clock.advance(timedelta(days=1))
    world.look()
    world.add(f"- {SEA}\n  detto da te il 2026-12-28 · fino al 2026-12-29 · lo so")
    world.look()
    (world.folder / GUSTI).rename(world.folder / "Gusti.md")
    world.look()
    world.clock.advance(timedelta(days=1))
    assert world.used() == {}
    assert set(world.archived()) == {HERS, SEA}


def test_an_archive_that_has_no_place_does_not_close_the_memory(world: World) -> None:
    """Where the archive goes there is something ELA does not see: what is over is not used, stays
    where it is, and the rest works."""
    world.add(f"- {HERS}\n  detto da te il 2026-12-28 · fino al 2026-12-28 · lo so")
    world.remember(SEA)
    place = world.folder / "archivio" / GUSTI
    place.mkdir()
    world.clock.advance(timedelta(days=1))
    world.add(f"- {MILAN}")
    assert set(world.used()) == {SEA, MILAN}
    assert HERS in world.text()
    place.rmdir()
    world.add("- Un'altra.")
    assert set(world.archived()) == {HERS}


# A disk that cannot, for a while ------------------------------------------------------------------


class CannotNow(Interrupted):
    """No exchange until ``can`` says so."""

    can = False

    def can_exchange(self) -> bool:
        return self.can


def test_a_disk_that_could_not_write_at_the_start_is_asked_again(tmp_path: Path) -> None:
    world, hand = _world(tmp_path)
    identifier = world.remember(HERS, SEA)[HERS].id
    files: list[CannotNow] = []

    def through(inner: MemoryFiles) -> MemoryFiles:
        files.append(CannotNow(inner, hand))
        return files[-1]

    world._through = through
    world.restart()
    world.add(f"- {MILAN}")
    assert not world.book.overview(NOON).writes
    files[-1].can = True
    seen = world.book.overview(NOON)  # who looks is told how it is now
    assert seen.writes
    assert set(world.used()) == {HERS, SEA, MILAN}
    world.book.forget([identifier], NOON)
    assert set(world.used()) == {SEA, MILAN}


def test_the_ten_minutes_do_not_end_where_ela_cannot_write(tmp_path: Path) -> None:
    """Forgetting is written; where it cannot be, the memory is still read."""
    world, hand = _world(tmp_path)
    world.remember(*ROWS)
    world.take_away(ROWS[0])
    world.look()
    assert world.book.next_due() is not None
    world._through = lambda files: CannotNow(files, hand)
    world.restart()
    world.clock.advance(2 * WAIT)
    assert set(world.used()) == set(ROWS[1:])
    (absent,) = world.book.overview(world.clock.now()).absent
    assert absent.forgets_at is None
    assert world.book.next_due() is None
    world._through = lambda files: files
    world.restart()
    world.look()
    assert world.book.overview(world.clock.now()).absent == ()


@pytest.mark.parametrize("looks", [1, 3])
def test_a_correction_by_hand_is_one_until_it_is_written(tmp_path: Path, looks: int) -> None:
    """Said today, and delicate, from the first look to the one that writes it: a look that writes
    nothing is not what the person corrected."""
    world, hand = _world(tmp_path)
    memory = world.remember(HERS, SEA)[HERS]
    today = f"  detto da te il {NOON.date().isoformat()} · finché non cambia · lo so · delicato\n"
    before = "  detto da te il 2026-01-02: «mai il coriandolo» · per sempre · lo so\n"
    world.change(f"- {HERS}\n{today}", f"- {HERS}\n{before}")
    assert world.used()[HERS].quote == "mai il coriandolo"
    files: list[CannotNow] = []

    def through(inner: MemoryFiles) -> MemoryFiles:
        files.append(CannotNow(inner, hand))
        return files[-1]

    world._through = through
    world.restart()
    world.look()
    world.change(f"- {HERS}\n", f"- {MILAN}\n")
    seen = []
    for number in range(looks):
        world.save(f"> Una nota, la {number}.\n", f"nota-{number}.md")  # and it settles again
        seen.append(world.used()[MILAN])
    files[-1].can = True
    assert world.book.overview(NOON).writes
    seen.append(world.used()[MILAN])
    assert {(one.id, one.day, one.delicate, one.quote) for one in seen} == {
        (memory.id, NOON.date(), True, None)
    }


@pytest.mark.parametrize("corrected", ["while ELA only reads", "before it starts"])
def test_what_is_put_back_is_what_the_person_had_written_last(
    tmp_path: Path, corrected: str
) -> None:
    """ELA could not write the correction, and used it: when its block goes away, that is the phrase
    that is missing and the one that goes back."""
    world, hand = _world(tmp_path)
    memory = world.remember(HERS, SEA, MILAN)[HERS]
    files: list[CannotNow] = []

    def through(inner: MemoryFiles) -> MemoryFiles:
        files.append(CannotNow(inner, hand))
        return files[-1]

    world._through = through
    if corrected == "before it starts":
        world.change(HERS, NOW)
    world.restart()
    world.look()
    if corrected == "while ELA only reads":
        world.change(HERS, NOW)
    assert set(world.used()) == {NOW, SEA, MILAN}
    world.take_away(NOW)
    for can in (False, True):
        files[-1].can = can
        (absent,) = world.book.overview(NOON).absent
        assert (absent.id, absent.phrase, absent.kept) == (memory.id, NOW, True)
    world.book.put_back([memory.id], NOON)
    used = world.used()
    assert set(used) == {NOW, SEA, MILAN}
    assert used[NOW].id == memory.id
    world.book.forget([memory.id], NOON)
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding(["coriandolo"]) == []
    assert NOW not in str(world.book.held())


@pytest.mark.parametrize("looks", ["at a memory", "at a topic"])
def test_every_page_asks_the_disk_again(tmp_path: Path, looks: str) -> None:
    world, hand = _world(tmp_path)
    memory = world.remember(HERS)[HERS]
    files: list[CannotNow] = []

    def through(inner: MemoryFiles) -> MemoryFiles:
        files.append(CannotNow(inner, hand))
        return files[-1]

    world._through = through
    world.restart()
    world.add(f"- {SEA}")
    assert not world.book.one(memory.id, NOON).writes
    files[-1].can = True
    if looks == "at a memory":
        assert world.book.one(memory.id, NOON).writes
    else:
        (topic,) = {one.topic for one in world.book.in_use()}
        _, items = world.book.topic(topic, NOON)
        assert {one.memory.phrase for one in items} == {HERS, SEA}
    assert set(world.used()) == {HERS, SEA}


# What is put aside --------------------------------------------------------------------------------


def test_a_title_left_alone_in_a_file_that_goes_back_is_not_a_memory(world: World) -> None:
    """The file is taken away, one of its memories is forgotten, and the rest goes back."""
    world.save(f"{world.text()}\nCibo\n- {HERS}\n\n- {SEA}\n")
    memories = world.used()
    (world.folder / GUSTI).unlink()
    world.look()
    world.book.forget([memories[HERS].id], NOON)
    world.book.put_back([memories[SEA].id], NOON)
    for _ in range(2):
        assert set(world.used()) == {SEA}
        assert "\nCibo\n" in world.text()
        assert HERS not in world.text()
        world.restart()


def test_the_empty_lines_of_the_person_stay(world: World) -> None:
    world.save(f"{world.text()}\n- {HERS}\n\n\n\n- {SEA}\n\n\n")
    world.look()
    first, _, rest = world.text().partition(f"- {SEA}")
    assert "\n\n\n\n" in first
    assert rest.endswith("\n\n\n")


def test_every_file_put_aside_has_a_name_the_person_sees(world: World) -> None:
    """And the view says which, and why."""
    for one in ("1", "2", "3"):
        with (world.folder / f".uscito.0-0.{one}.{GUSTI}").open("wb") as opened:
            opened.truncate(memory_files.MOST_READ + 1)
    world.restart()
    assert _left(world) == []
    aside = sorted(one.name for one in world.folder.iterdir() if "non-letto" in one.name)
    assert len(aside) == 3
    strange = world.book.overview(NOON).strange
    assert sorted(one.file for one in strange) == aside
    assert all("da parte" in one.why for one in strange)


def test_the_last_save_of_who_never_stops_is_not_lost(tmp_path: Path) -> None:
    world, hand = _world(tmp_path)
    world.remember(HERS)
    _settles(world)

    class Restless(Interrupted):
        saves = 0

        def exchange(self, name: str, data: bytes, mark: str) -> str | None:
            self._saves(name)
            return super().exchange(name, data, mark)

        def swap(self, name: str, other: str) -> bool:
            self._saves(other)
            return super().swap(name, other)

        def _saves(self, name: str) -> None:
            if name == GUSTI and self.saves >= 0:
                self.saves += 1
                world.save(f"{editor}\n- La volta {self.saves}.\n")

    files = Restless(world.book._files, hand)
    world.book._files = files
    world.add(f"- {SEA}")
    editor = world.text()
    with pytest.raises(MemoryRefused) as refused:
        world.look()
    assert refused.value.code is Refusal.BUSY
    last, files.saves = files.saves, -1
    _settles(world)
    assert set(world.used()) == {HERS, SEA, f"La volta {last}."}
