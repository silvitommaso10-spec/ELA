"""Between two steps of ELA's (M15.4 §1; ADR 0087 §3, §4): a file renamed, cut or taken away, a
folder that goes, a disk that can again — each at every moment, or at the one where it hurts.

What is asked at the end is always the same: what the person did last is what there is, and nothing
of theirs is without a name they see.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from datetime import timedelta
from pathlib import Path

import pytest

from ela.memory import OUT_FOR, WAIT, MemoryRefused, Refusal, book
from ela.memory.state import STATE, State
from ela.ports import FileStamp, MemoryFiles
from tests.memory.support import GUSTI, NOON, World
from tests.memory.test_nothing_of_the_person_s_is_lost import CannotNow
from tests.memory.test_the_exchange import HERS, THEN, Interrupted, _left, _world
from tests.memory.test_what_can_go_wrong import Meanwhile, _saved_in_what_came_out

OTHERS = tuple(f"Gli piace la cosa numero {one}." for one in ("uno", "due", "tre", "sei", "sette"))
NOW = "Adora il coriandolo."


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def _looks_again(world: World) -> None:
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())


def _every_moment(root: Path, does: Callable[[World], None]) -> int:
    """How many moments ``does`` has, on a memory with :data:`HERS` and the others."""
    world, hand = _world(root)
    world.remember(HERS, *OTHERS)
    hand.arm(-1, lambda: None)
    does(world)
    return hand.moment + 1


# What the person does while ELA writes ------------------------------------------------------------


def test_a_block_cut_while_ela_writes_is_cut(tmp_path: Path) -> None:
    """The person had what there is before their eyes: at every moment of the writing of something
    else, a block they take away is taken away, and not put back as if their editor were old."""

    def writes(world: World) -> None:
        world.add(f"- {THEN}")
        world.look()

    for at in range(_every_moment(tmp_path / "count", writes)):
        world, hand = _world(tmp_path / str(at))
        world.remember(HERS, *OTHERS)
        _looks_again(world)
        world.add(f"- {THEN}")
        hand.arm(at, lambda world=world: world.take_away(HERS))  # type: ignore[misc]
        world.look()
        hand.arm(-1, lambda: None)
        assert set(world.used()) == {*OTHERS, THEN}, at
        assert HERS not in world.text(), at
        assert [one.phrase for one in world.book.overview(NOON).absent] == [HERS], at


def test_a_cut_whose_file_is_taken_away_just_when_it_goes_back_is_cut(tmp_path: Path) -> None:
    world, hand = _world(tmp_path)
    world.remember(HERS, *OTHERS)
    _looks_again(world)
    world.add(f"- {THEN}")
    files = Meanwhile(world.book._files, hand)
    files.steps = (lambda: world.take_away(HERS), lambda: (world.folder / GUSTI).unlink())
    world.book._files = files
    world.look()
    assert files.steps == ()
    assert set(world.used()) == {*OTHERS, THEN}
    assert HERS not in world.text()


def test_a_file_renamed_at_any_moment_of_a_correction_has_the_correction(tmp_path: Path) -> None:
    def corrects(world: World) -> None:
        world.book.correct(world.used()[HERS].id, NOW, NOON)

    for at in range(_every_moment(tmp_path / "count", corrects)):
        world, hand = _world(tmp_path / str(at))
        identifier = world.remember(HERS, *OTHERS)[HERS].id

        def renames(world: World = world) -> None:
            with contextlib.suppress(FileNotFoundError):  # between the two there is none
                (world.folder / GUSTI).rename(world.folder / "cibo.md")

        hand.arm(at, renames)
        world.book.correct(identifier, NOW, NOON)
        hand.arm(-1, lambda: None)
        _looks_again(world)
        used = world.used()
        assert set(used) == {NOW, *OTHERS}, at
        assert used[NOW].id == identifier, at
        if (world.folder / "cibo.md").exists():
            assert NOW in world.text("cibo.md"), at
            assert not (world.folder / GUSTI).exists(), at
        assert _left(world) == [], at


def test_a_file_that_goes_between_the_look_and_the_reading_is_not_one_ela_cannot_read(
    tmp_path: Path,
) -> None:
    class Goes(Interrupted):
        def read(self, name: str) -> bytes | None:
            if name == GUSTI:
                (world.folder / GUSTI).unlink()
            return super().read(name)

    world, hand = _world(tmp_path)
    world.remember(HERS)
    world.add(f"- {THEN}")
    world.book._files = Goes(world.book._files, hand)
    world.look()
    held = world.book.held()
    assert GUSTI not in held.pages
    assert held.settled is not None
    assert held.settled.elsewhere == ()
    assert [one.phrase for one in held.settled.absent] == [HERS]


def test_a_file_ela_could_not_open_that_is_taken_away_is_not_there_any_more(tmp_path: Path) -> None:
    """While it is there nobody can look, and nothing is said to be missing; then it is asked."""

    class Shut(Interrupted):
        def read(self, name: str) -> bytes | None:
            return None if name == GUSTI else super().read(name)

    world, hand = _world(tmp_path)
    memories = world.remember(HERS, *OTHERS)
    world.book._files = Shut(world.book._files, hand)
    world.add(f"- {THEN}")
    seen = world.book.overview(NOON)
    assert seen.absent == () and len(seen.elsewhere) == len(memories)
    (world.folder / GUSTI).unlink()
    seen = world.book.overview(NOON)
    assert seen.elsewhere == ()
    assert {one.phrase for one in seen.absent} == set(memories)


# The last save of an editor opened before ---------------------------------------------------------


def test_a_late_save_goes_in_its_file_under_the_name_it_has_now(world: World) -> None:
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    (world.folder / GUSTI).rename(world.folder / "cibo.md")
    _looks_again(world)
    assert set(world.used()) == {HERS, THEN}
    assert THEN in world.text("cibo.md")
    assert not (world.folder / GUSTI).exists()
    assert _left(world) == []


def test_a_late_save_without_its_first_line_goes_in_the_file_it_came_from(world: World) -> None:
    world.remember(HERS)
    (out,) = _left(world)
    (world.folder / out).write_text(f"- {HERS}\n\n- {THEN}\n", encoding="utf-8")
    _looks_again(world)
    assert set(world.used()) == {HERS, THEN}
    assert _left(world) == []


def test_a_line_ela_does_not_understand_is_not_lost_with_a_late_save(world: World) -> None:
    """There is nothing in it for ELA to write: it is written all the same."""
    world.remember(HERS)
    (out,) = _left(world)
    path = world.folder / out
    path.write_text(f"{world.text()}\n> Una nota mia.\n", encoding="utf-8")
    _looks_again(world)
    assert "\n> Una nota mia.\n" in world.text()
    assert _left(world) == []


@pytest.mark.parametrize("then", ["renamed", "saved, and taken away"])
def test_a_late_save_whose_file_changes_just_then_is_tried_again(tmp_path: Path, then: str) -> None:
    """ELA goes to put the two together, and what it had read is not there: nothing of the late save
    is said to be done, or what ELA does not understand of it would be nowhere."""
    world, hand = _world(tmp_path)
    world.remember(HERS)
    (out,) = _left(world)
    with (world.folder / out).open("a", encoding="utf-8") as opened:  # what it had, and a line
        opened.write("\n> Una nota mia.\n")
    path, cibo = world.folder / GUSTI, world.folder / "cibo.md"
    files = Meanwhile(world.book._files, hand)
    files.steps = {
        "renamed": (lambda: path.rename(cibo),),
        "saved, and taken away": (lambda: world.add(f"- {THEN}"), path.unlink),
    }[then]
    world.book._files = files
    _looks_again(world)
    assert files.steps == ()
    assert set(world.used()) == ({HERS} if then == "renamed" else {HERS, THEN})
    assert path.exists() is (then != "renamed")
    assert "\n> Una nota mia.\n" in world.text(cibo.name if then == "renamed" else GUSTI)
    assert _left(world) == []


def test_a_correction_waits_for_a_file_that_has_to_change_its_name(tmp_path: Path) -> None:
    """The name had a word of something forgotten, and the file comes back just then: first the
    name, and then the correction all the same."""

    class Back(Interrupted):
        looks = 0

        def look(self) -> Mapping[str, FileStamp] | None:
            self.looks -= 1
            if self.looks == 0:
                away.rename(world.folder / "dialisi.md")
            return super().look()

    world, hand = _world(tmp_path)
    world.save(f"- {OTHERS[0]}\n\n- {OTHERS[1]}\n", "dialisi.md")
    memories = world.remember(HERS, THEN, "Va in dialisi il martedì.")
    away = (world.folder / "dialisi.md").rename(tmp_path / "dialisi.md")
    world.look()
    world.book.forget([memories["Va in dialisi il martedì."].id], NOON)
    files = Back(world.book._files, hand)
    world.book._files = files
    files.looks = 2
    world.book.correct(memories[HERS].id, NOW, NOON)
    assert not away.exists()
    assert set(world.used()) == {NOW, THEN, *OTHERS[:2]}
    _looks_again(world)
    assert world.holding(["dialisi"]) == []


def test_the_folder_goes_at_any_moment_of_the_second_look(tmp_path: Path) -> None:
    """With what had come out in it: when it is back, the last save of the editor is a save."""
    for at in range(60):
        world, hand = _world(tmp_path / str(at))
        away = tmp_path / str(at) / "altrove"
        world.remember(HERS)
        _saved_in_what_came_out(world, THEN)
        hand.arm(at, lambda world=world, away=away: world.folder.rename(away) and None)  # type: ignore[misc]
        with contextlib.suppress(OSError):  # the disk says no to who writes in a folder that went
            world.later(seconds=OUT_FOR.total_seconds())
        hand.arm(-1, lambda: None)
        if not away.exists():
            assert at > 20  # it was over before
            break
        assert not world.folder.exists(), at
        with contextlib.suppress(OSError):
            world.look()
        away.rename(world.folder)
        _looks_again(world)
        assert set(world.used()) == {HERS, THEN}, at
        assert _left(world) == [], at
    else:
        pytest.fail("the second look has more moments than were tried")


def test_what_waits_is_what_there_is_beside_the_files(world: World) -> None:
    """The keeper wakes for these: one that is not there any more would wake it for ever."""
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.book.held().outs) == set(_left(world)) != set()
    _looks_again(world)
    assert world.book.last_look_due() is None
    world.remember("Una riga in più.")
    (out,) = _left(world)
    (world.folder / out).write_bytes(b"\xff\xfe")  # nothing ELA can do anything with
    _looks_again(world)
    assert (world.folder / f"{GUSTI}.non-letto").exists()
    assert world.book.last_look_due() is None


def test_another_file_in_the_place_leaves_nothing_without_a_name(tmp_path: Path) -> None:
    """ELA puts a save back, its file is taken away, and another arrives just then."""

    class Takes(Meanwhile):
        def swap(self, name: str, other: str) -> bool:
            done = super().swap(name, other)
            if not done:
                (world.folder / GUSTI).write_text(f"- {OTHERS[0]}\n", encoding="utf-8")
            return done

    world, hand = _world(tmp_path)
    world.add(f"- {HERS}")
    files = Takes(world.book._files, hand)
    files.steps = (
        lambda: world.save(f"{world.text()}\n- {THEN}\n"),
        lambda: (world.folder / GUSTI).unlink(),
    )
    world.book._files = files
    world.look()
    _looks_again(world)
    assert set(world.used()) == {OTHERS[0]}
    assert _left(world) == []


# A disk that could not, and can -------------------------------------------------------------------


@pytest.mark.parametrize("gesture", ["correct", "forget", "put back"])
def test_a_gesture_asks_the_disk_again(tmp_path: Path, gesture: str) -> None:
    """Who does something from a page that is open does not look first."""
    world, hand = _world(tmp_path)
    identifier = world.remember(HERS, *OTHERS)[HERS].id
    files: list[CannotNow] = []

    def through(inner: MemoryFiles) -> MemoryFiles:
        files.append(CannotNow(inner, hand))
        return files[-1]

    world._through = through
    world.restart()
    if gesture == "put back":
        world.take_away(HERS)
        world.look()
    does: Callable[[], object] = {
        "correct": lambda: world.book.correct(identifier, NOW, NOON),
        "forget": lambda: world.book.forget([identifier], NOON),
        "put back": lambda: world.book.put_back([identifier], NOON),
    }[gesture]
    before = world.text()
    with pytest.raises(MemoryRefused) as refused:
        does()
    assert refused.value.code is Refusal.CANNOT_WRITE
    assert world.text() == before
    files[-1].can = True
    does()
    first = {"correct": [NOW], "forget": [], "put back": [HERS]}[gesture]
    assert set(world.used()) == {*first, *OTHERS}


def test_a_file_as_long_as_ela_reads_is_read(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.remember(HERS)
    monkeypatch.setattr(book, "MOST_READ", (world.folder / GUSTI).stat().st_size)
    world.restart()
    assert set(world.used()) == {HERS}
    world.save(world.text() + "\n")
    assert world.used() == {}


# What is missing, and what is forgotten -----------------------------------------------------------


def test_forgetting_one_leaves_the_others_their_ten_minutes(world: World) -> None:
    """Each from when it was taken away: also with a restart just after."""
    memories = world.remember(HERS, THEN, *OTHERS, "E un'altra ancora.")
    world.take_away(HERS)
    world.look()
    world.clock.advance(timedelta(minutes=4))
    world.take_away(THEN)
    world.look()
    world.clock.advance(timedelta(minutes=2))
    world.book.forget([memories[THEN].id], world.clock.now())
    for _ in range(2):
        (absent,) = world.book.overview(world.clock.now()).absent
        assert (absent.id, absent.forgets_at) == (memories[HERS].id, NOON + WAIT)
        assert list(world.book.held().state.missing) == [memories[HERS].id]
        world.restart()


def test_a_file_that_is_not_there_keeps_its_name_when_something_else_is_forgotten(
    world: World,
) -> None:
    """Its name has no word of what is forgotten: it goes back with the one it had, first line and
    all, and what was forgotten of it is nowhere in ELA."""
    world.save(f"# In treno\n\n- {THEN}\n\n- {OTHERS[0]}\n", "viaggi.md")
    memories = world.remember(HERS)
    (world.folder / "viaggi.md").unlink()
    world.look()
    world.book.forget([memories[THEN].id], NOON)
    assert THEN not in repr(world.book.held())
    world.book.forget([memories[HERS].id], NOON)
    world.book.put_back([memories[OTHERS[0]].id], NOON)
    assert world.text("viaggi.md").startswith("# In treno · ")
    assert set(world.used()) == {OTHERS[0]}
    _looks_again(world)
    assert world.holding([THEN, HERS]) == []


def test_a_copy_ela_does_not_read_that_is_taken_away_is_not_there_any_more(world: World) -> None:
    """While it is there its memory is not missing; and then it is."""
    memories = world.remember(HERS, THEN, *OTHERS)
    text = world.text()
    world.take_away(HERS)
    copy = world.folder / "copia.txt"
    copy.write_text(text, encoding="utf-8")
    seen = world.book.overview(NOON)
    assert [(one.id, one.file) for one in seen.elsewhere] == [(memories[HERS].id, "copia.txt")]
    assert seen.absent == ()
    assert world.book.forget([memories[THEN].id], NOON).left_in == ("copia.txt",)
    copy.unlink()
    seen = world.book.overview(NOON)
    assert seen.elsewhere == ()
    assert [one.phrase for one in seen.absent] == [HERS]


def test_what_is_forgotten_is_on_the_disk_before_anything_else(tmp_path: Path) -> None:
    """Also where the state was taken away just then: from there a fall gives nothing back."""

    class Taken(Interrupted):
        taken = False
        after: State | None = None

        def exchange(self, name: str, data: bytes, mark: str) -> str | None:
            if name == STATE and not self.taken:
                self.taken = True
                (world.folder / STATE).unlink()
            return super().exchange(name, data, mark)

        def look(self):  # type: ignore[no-untyped-def]
            if self.taken and self.after is None:
                self.after = State.of((world.folder / STATE).read_bytes())
            return super().look()

    world, hand = _world(tmp_path)
    identifier = world.remember(HERS)[HERS].id
    files = Taken(world.book._files, hand)
    world.book._files = files
    world.book.forget([identifier], NOON)
    assert files.after is not None
    assert identifier in files.after.forgotten


def test_a_correction_given_again_keeps_the_words_of_its_memory(world: World) -> None:
    """The block of before came back while ELA was off: of that one, and not of the first there
    is."""
    line = "detto da te il 2026-12-20 · per sempre · lo so"
    world.add(f"- {THEN}\n  {line}\n  trovalo con: spiaggia · b3x8q1zd")
    world.add(f"- {HERS}\n  {line}\n  trovalo con: cena, erba · c4y9r2ae")
    world.look()
    old = world.text()
    world.book.correct("c4y9r2ae", NOW, NOON)
    world.save(old)
    world.restart()
    assert set(world.used()) == {THEN}
    world.book.correct("c4y9r2ae", NOW, NOON)
    assert world.used()[NOW].words == ("cena", "erba")
