"""What can go wrong with the files, one thing at a time (M15.4 §1, criteria 5 and 7; ADR 0087 §1,
§3, §4).

A person who saves twice, a file that goes away between two steps, a state put back from an old
copy, a fall with an editor still open: at the end every phrase of the person's is there once, or
ELA says why it is not used.
"""

from __future__ import annotations

import contextlib
import errno
import json
from collections.abc import Callable, Mapping
from datetime import timedelta
from itertools import combinations, product
from pathlib import Path

import pytest

from ela.memory import OUT_FOR, WAIT, MemoryRefused, Refusal, seen_of
from ela.memory.state import STATE, State, StateUnreadable, seal_of
from ela.ports import MOST_READ, FileStamp, MemoryFiles
from tests.machines import POSIX, needs
from tests.memory.support import ELA, GUSTI, NOON, World
from tests.memory.test_the_exchange import HERS, THEN, Hand, Interrupted, _left, _moments, _world

LAST = "Vive a Milano."


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


class Refuses(Interrupted):
    """A disk that says no once, at the ``at``-th moment."""

    def __init__(self, files: MemoryFiles, hand: Hand, at: int) -> None:
        super().__init__(files, hand)
        self.left = at

    def _do[T](self, call: Callable[[], T]) -> T:
        self.left -= 1
        if self.left == -1:
            raise OSError(errno.EIO, "no")
        return super()._do(call)


@pytest.mark.parametrize("how", ["the same ELA", "another start"])
def test_a_disk_that_says_no_at_any_moment_loses_no_save(tmp_path: Path, how: str) -> None:
    """The person saves at one moment and the disk refuses at another, each pair of them: a save
    that had come out and could not go back is not taken for one that is in its place."""
    moments = _moments(tmp_path / "count")
    for at, no in product(range(moments), range(moments)):
        name = f"{at}-{no}"
        world, hand = _world(tmp_path / name)
        world.add(f"- {HERS}")
        disk = Refuses(world.book._files, Hand(), no)
        world.book._files = disk

        def save(world: World = world) -> None:
            world.save(f"{world.text()}\n- {THEN}\n")

        hand.arm(at, save)
        with contextlib.suppress(OSError):
            world.look()
        if hand.moment < at:
            save()
        hand.arm(-1, lambda: None)
        disk.left = -1  # and from here it answers
        if how == "another start":
            world.restart()
        for _ in range(3):
            world.later(seconds=OUT_FOR.total_seconds())
        assert set(world.used()) == {HERS, THEN}, name
        assert [world.text().count(phrase) for phrase in (HERS, THEN)] == [1, 1], name
        assert _left(world) == [], name


# Two saves in one writing of ELA's ---------------------------------------------------------------


def test_two_saves_in_one_writing_and_the_last_wins(tmp_path: Path) -> None:
    """One step for each pair of moments: the second save has a line more than the first, and at the
    end there are all three, each once."""
    for one, two in combinations(range(_moments(tmp_path / "count")), 2):
        at = f"{one}-{two}"
        world, hand = _world(tmp_path / at)
        world.add(f"- {HERS}")
        editor = world.text()

        def again(world: World = world, editor: str = editor) -> None:
            world.save(f"{editor}\n- {THEN}\n\n- {LAST}\n")

        def first(world: World = world, editor: str = editor, two: int = two, hand=hand) -> None:  # type: ignore[no-untyped-def]
            world.save(f"{editor}\n- {THEN}\n")
            hand.at, hand.does = two, again

        hand.arm(one, first)
        world.look()
        if hand.does is again and hand.moment < two:
            again()
        hand.arm(-1, lambda: None)
        world.later(seconds=OUT_FOR.total_seconds())
        assert set(world.used()) == {HERS, THEN, LAST}, at
        assert [world.text().count(phrase) for phrase in (HERS, THEN, LAST)] == [1, 1, 1], at
        world.later(seconds=OUT_FOR.total_seconds())
        assert _left(world) == [], at


@pytest.mark.parametrize("theirs", ["another phrase", "another line", "a line in an old editor"])
def test_a_correction_from_the_view_and_a_save_together(tmp_path: Path, theirs: str) -> None:
    """At every moment of the correction the person saves something of theirs, on what is in the
    file or on what was there when they opened it. If ELA says «done», its phrase is the one there
    is, unless it was changed after. What the person wrote is never lost."""
    count, hand = _world(tmp_path / "count")
    identifier = count.remember(HERS)[HERS].id
    hand.arm(-1, lambda: None)
    count.book.correct(identifier, "Adora il coriandolo.", NOON)
    refused = 0
    for at in range(hand.moment + 1):
        world, hand = _world(tmp_path / str(at))
        memory = world.remember(HERS, LAST)[HERS]
        identifier = memory.id

        def save(world: World = world, before: str = world.text()) -> None:
            text = before if theirs == "a line in an old editor" else world.text()
            if theirs != "another phrase":
                world.save(f"{text}\n- {THEN}\n")
                return
            world.save(text.replace("Adora il", "Mangia il").replace("Odia il", "Mangia il"))

        hand.arm(at, save)
        try:
            world.book.correct(identifier, "Adora il coriandolo.", NOON, seen=seen_of(memory))
            done = True
        except MemoryRefused as wrong:
            assert wrong.code is Refusal.CHANGED
            done, refused = False, refused + 1
        hand.arm(-1, lambda: None)
        used = world.used()
        if theirs != "another phrase":
            assert done, at
            assert set(used) == {"Adora il coriandolo.", LAST, THEN}, at
        else:
            assert set(used) == {"Mangia il coriandolo.", LAST}, at  # before ELA's, or after it
        assert identifier in {one.id for one in used.values()}, at
    assert bool(refused) is (theirs == "another phrase")


def test_a_file_taken_away_at_any_moment_of_the_writing_is_asked_about(tmp_path: Path) -> None:
    """What ELA was writing does not come back as if nobody had taken it away: either it is there,
    or it is missing and ELA asks."""
    for at in range(_moments(tmp_path / "count")):
        world, hand = _world(tmp_path / str(at))
        world.remember(HERS)
        world.add(f"- {THEN}")
        hand.arm(at, lambda world=world: (world.folder / GUSTI).unlink(missing_ok=True))  # type: ignore[misc]
        world.look()
        hand.arm(-1, lambda: None)
        world.later(seconds=OUT_FOR.total_seconds())
        absent = {one.phrase for one in world.book.overview(NOON).absent}
        assert HERS in absent, at
        assert world.used() == {}, at
        assert not (world.folder / GUSTI).exists(), at


class Meanwhile(Interrupted):
    """What the person does just before each exchange of their file: the first, the second."""

    steps: tuple[Callable[[], object], ...] = ()

    def _step(self, name: str) -> None:
        if name == GUSTI and self.steps:
            now, *rest = self.steps
            self.steps = tuple(rest)
            now()

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        self._step(name)
        return super().exchange(name, data, mark)

    def swap(self, name: str, other: str) -> bool:
        self._step(other)
        return super().swap(name, other)


@pytest.mark.parametrize("again", [False, True], ids=["and nothing else", "and written again"])
def test_a_file_taken_away_just_when_a_correction_goes_back(tmp_path: Path, again: bool) -> None:
    """ELA has put its writing in, sees that what came out is a save of the person's, and goes to
    put it back: in between the file is taken away. The save has its place all the same; and where
    another file is there since, it is the last one."""
    world, hand = _world(tmp_path)

    def taken_away() -> None:
        (world.folder / GUSTI).unlink()
        if again:
            (world.folder / GUSTI).write_text(f"- {LAST}\n", encoding="utf-8")

    def through(files: MemoryFiles) -> MemoryFiles:
        done = Meanwhile(files, hand)
        done.steps = (lambda: world.save(f"{world.text()}\n- {THEN}\n"), taken_away)
        return done

    world.add(f"- {HERS}")
    world._through = through
    world.restart()
    world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == ({LAST} if again else {HERS, THEN})


def test_another_file_in_the_place_of_the_one_taken_away_is_the_last_save(tmp_path: Path) -> None:
    """The same, and the other file arrives when ELA has just seen that there was none."""

    class Takes(Meanwhile):
        def swap(self, name: str, other: str) -> bool:
            done = super().swap(name, other)
            if not done:
                (world.folder / GUSTI).write_text(f"- {LAST}\n", encoding="utf-8")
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
    world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {LAST}


def test_a_person_who_never_stops_saving_is_waited_for_and_then_said(tmp_path: Path) -> None:
    """Fifty times is not a race any more: it is said, and the next gesture finds everything. What
    each save had in it: ``test_the_last_save_of_who_never_stops_is_not_lost``."""

    class Restless(Interrupted):
        on: str | None = None

        def exchange(self, name: str, data: bytes, mark: str) -> str | None:
            if self.on == "exchange" and name == GUSTI:
                world.save(world.text() + "\n")
            return super().exchange(name, data, mark)

        def look(self) -> Mapping[str, FileStamp] | None:
            if self.on == "look":
                world.save(world.text() + "\n")
                (world.folder / "va-e-viene.md").write_text("- Ciao.\n", encoding="utf-8")
                seen = super().look()
                (world.folder / "va-e-viene.md").unlink()
                return seen
            return super().look()

    world, hand = _world(tmp_path)
    files: list[Restless] = []

    def through(inner: MemoryFiles) -> MemoryFiles:
        files.append(Restless(inner, hand))
        return files[-1]

    world._through = through
    world.restart()
    for on in ("exchange", "look"):
        world.add(f"- {on}, e basta.")
        files[-1].on = on
        with pytest.raises(MemoryRefused) as refused:
            world.look()
        assert refused.value.code is Refusal.BUSY
        files[-1].on = None
        assert f"{on}, e basta." in world.used()


def test_a_late_save_that_never_finds_its_place_is_kept_for_the_next_look(tmp_path: Path) -> None:
    """The second look finds the last save of an editor in the file that had come out, and somebody
    is writing all the time: it stays there, and goes in the next time."""

    class Crowded(Interrupted):
        crowded = False

        def exchange(self, name: str, data: bytes, mark: str) -> str | None:
            if self.crowded and name == GUSTI:
                world.save(world.text() + "\n")
            return super().exchange(name, data, mark)

    world, hand = _world(tmp_path)
    world._through = lambda files: Crowded(files, hand)
    world.restart()
    world.remember(HERS)
    (out,) = _left(world)
    late = (world.folder / out).read_text(encoding="utf-8")
    (world.folder / out).write_text(f"{late}\n- {THEN}\n", encoding="utf-8")
    files = world.book._files
    assert isinstance(files, Crowded)
    files.crowded = True
    with pytest.raises(MemoryRefused) as refused:
        world.later(seconds=OUT_FOR.total_seconds())
    assert refused.value.code is Refusal.BUSY
    files.crowded = False
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {HERS, THEN}
    assert _left(world) == []


# The second look --------------------------------------------------------------------------------


def _saved_in_what_came_out(world: World, line: str) -> None:
    (out,) = _left(world)
    path = world.folder / out
    path.write_text(f"{path.read_text(encoding='utf-8')}\n- {line}\n", encoding="utf-8")


def test_a_late_save_whose_file_is_gone_makes_it_again(world: World) -> None:
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    (world.folder / GUSTI).unlink()
    world.later(seconds=OUT_FOR.total_seconds())
    world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {HERS, THEN}
    assert _left(world) == []


NOTE = "Telefono di Marta:\n  333 1234567\n  solo la sera\n"


@pytest.mark.parametrize(
    "note", [NOTE, "- La password è Girasole_77.\n"]
)  # pragma: allowlist secret
@pytest.mark.parametrize("removed", [False, True], ids=["within a second", "after it"])
def test_a_late_save_does_not_take_away_what_ela_does_not_use(
    world: World, removed: bool, note: str
) -> None:
    """What the person wrote in the file meanwhile is not in the late save, and ELA cannot make one
    of the two: both stay, and the view says where."""
    world.remember(HERS)
    world.look()
    (out,) = _left(world)
    late = f"{(world.folder / out).read_text(encoding='utf-8')}\n- {THEN}\n"
    if removed:
        for _ in range(2):
            world.later(seconds=OUT_FOR.total_seconds())
        assert _left(world) == []
    world.save(f"{world.text()}\n{note}")
    world.look()
    (world.folder / out).write_text(late, encoding="utf-8")
    for _ in range(4):
        world.look()
        world.later(seconds=OUT_FOR.total_seconds())
    assert note in world.text()
    assert set(world.used()) == {HERS}
    assert world.holding([THEN]) == [f"{GUSTI}.non-letto"]
    assert f"{GUSTI}.non-letto" in [one.file for one in world.book.overview(NOON).strange]


def test_a_late_save_that_has_what_ela_does_not_use_goes_back(world: World) -> None:
    world.save(f"- {HERS}\n\n{NOTE}")
    world.look()
    _saved_in_what_came_out(world, THEN)
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {HERS, THEN}
    assert world.text().count(NOTE) == 1
    assert world.holding([THEN]) == [GUSTI]


def test_a_late_save_and_another_one_are_both_kept(tmp_path: Path) -> None:
    """The person saves the file just when their late line is going back in it."""
    world, hand = _world(tmp_path)
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    files = Meanwhile(world.book._files, hand)
    world.book._files = files
    files.steps = (lambda: world.save(f"{world.text()}\n- {LAST}\n"),)
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert files.steps == ()
    assert set(world.used()) == {HERS, THEN, LAST}
    assert _left(world) == []


def test_a_late_save_does_not_go_over_a_file_ela_cannot_read(world: World) -> None:
    """The person saves the file in another encoding, and an editor writes in what had come out: of
    two that cannot be one, both stay."""
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    theirs = "- Perché no: così è.\n".encode("latin-1")
    (world.folder / GUSTI).write_bytes(theirs)
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert (world.folder / GUSTI).read_bytes() == theirs
    aside = f"{GUSTI}.non-letto"
    assert THEN in world.text(aside)
    assert {GUSTI, aside} <= {one.file for one in world.book.overview(world.clock.now()).strange}
    assert _left(world) == []


def test_a_late_save_whose_place_is_taken_by_something_else_is_put_aside(world: World) -> None:
    """There is something there that is not a file: the rest of the memory works, and the save has a
    name the person sees."""
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    (world.folder / GUSTI).unlink()
    (world.folder / GUSTI).mkdir()
    world.later(seconds=OUT_FOR.total_seconds())
    assert len(_left(world)) == 1  # somebody may still be writing it: the same at two looks
    world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []
    aside = f"{GUSTI}.non-letto"
    assert THEN in world.text(aside)
    seen = world.book.overview(world.clock.now())
    assert [(one.file, one.line) for one in seen.strange] == [(aside, 1)]
    assert [(one.phrase, one.asks) for one in seen.absent] == [(HERS, True)]
    assert set(world.remember(LAST, name="chi-sei.md")) == {LAST}


def test_the_folder_goes_away_while_a_late_save_is_going_back(tmp_path: Path) -> None:
    class Moved(Interrupted):
        def read(self, name: str) -> bytes | None:
            data = super().read(name)
            if name.startswith(".uscito") and world.folder.exists():
                world.folder.rename(away)
            return data

    world, hand = _world(tmp_path)
    away = tmp_path / "altrove"
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    files = world.book._files
    world.book._files = Moved(files, hand)
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.book.gone
    world.book._files = files
    away.rename(world.folder)
    assert set(world.used()) == {HERS, THEN}  # the same ELA, without a restart
    world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []


def test_a_late_save_whose_folder_is_gone_waits_with_it(world: World) -> None:
    world.remember(HERS)
    _saved_in_what_came_out(world, THEN)
    altrove = world.folder.rename(world.folder.with_name("altrove"))
    world.later(seconds=OUT_FOR.total_seconds())
    assert not world.folder.exists()
    altrove.rename(world.folder)
    world.restart()
    assert set(world.used()) == {HERS, THEN}


def test_two_files_that_came_out_are_each_looked_at_in_their_own_time(world: World) -> None:
    world.remember(HERS)
    first = set(_left(world))
    world.clock.advance(OUT_FOR / 2)
    world.add(f"- {THEN}")
    world.look()
    assert len(_left(world)) == 2
    world.clock.advance(OUT_FOR / 2)
    world.book.tend(world.clock.now())
    (left,) = _left(world)
    assert left not in first
    world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []


def test_what_came_out_and_cannot_be_read_any_more_gets_a_name_the_person_sees(
    world: World,
) -> None:
    world.remember(HERS)
    (out,) = _left(world)
    with (world.folder / out).open("ab") as opened:
        opened.truncate(MOST_READ + 1)  # an editor wrote there more than ELA reads
    world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []
    assert (world.folder / f"{GUSTI}.non-letto").stat().st_size > MOST_READ
    assert set(world.used()) == {HERS}


def test_a_file_too_long_that_arrives_in_the_middle_is_not_covered(tmp_path: Path) -> None:
    """What ELA cannot read it does not throw away: it is beside the others, with its own name."""

    class Long(Interrupted):
        done = False

        def exchange(self, name: str, data: bytes, mark: str) -> str | None:
            if name == GUSTI and not self.done:
                self.done = True
                with (world.folder / GUSTI).open("ab") as opened:
                    opened.truncate(MOST_READ + 1)
            return super().exchange(name, data, mark)

    world, hand = _world(tmp_path)
    world.add(f"- {HERS}")
    world._through = lambda files: Long(files, hand)
    world.restart()
    assert (world.folder / f"{GUSTI}.non-letto").stat().st_size > MOST_READ
    assert HERS in world.text()


# What came out, and is there again ---------------------------------------------------------------


@pytest.mark.parametrize("saved", ["a line more", "a correction"])
def test_a_file_that_came_out_and_is_there_again_is_looked_at_at_once(
    world: World, saved: str
) -> None:
    """An editor that follows its file by its name of now, after ELA has removed it. The person does
    not see it, because it is hidden: it does not wait for the next start."""
    phrases = world.remember(HERS, LAST)
    (*_, out) = _left(world)
    there = world.text(out)
    world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []
    text = f"{there}\n- {THEN}\n" if saved == "a line more" else there.replace(LAST, THEN)
    (world.folder / out).write_text(text, encoding="utf-8")
    used = world.used()
    assert set(used) == {HERS, THEN, *([LAST] if saved == "a line more" else [])}
    assert used[HERS].id == phrases[HERS].id
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []


class Follower:
    """An editor that writes on the very file it opened, by the name that file has now — hidden,
    once ELA has put another in its place —, and by the last name it had, once there is none."""

    def __init__(self, world: World) -> None:
        self.world, self.path = world, world.folder / GUSTI
        self.file = self.path.stat().st_ino
        self.text = world.text()

    def follow(self) -> None:
        for one in self.world.folder.iterdir():
            if one.is_file() and one.stat().st_ino == self.file:
                self.path = one

    def save(self) -> None:
        self.path.write_text(self.text, encoding="utf-8")
        self.file = self.path.stat().st_ino


@pytest.mark.parametrize("seconds", [0.5, 1.0, 5.0])
def test_an_editor_that_follows_its_file_saves_as_many_times_as_it_wants(
    world: World, seconds: float
) -> None:
    """Never closed and never read again: each save has what the editor had, and one thing more."""
    memories = world.remember(HERS, LAST)
    world.later(seconds=OUT_FOR.total_seconds())
    editor, hidden = Follower(world), set()
    for change in (
        lambda text: f"{text}\n- {THEN}\n",
        lambda text: text.replace("Odia il", "Adora il"),
        lambda text: text.replace("Adora il", "Mangia il"),
        lambda text: f"{text}\n- Cena alle otto.\n",
    ):
        editor.text = change(editor.text)
        editor.save()
        world.later(seconds=0.5)
        editor.follow()
        hidden.add(editor.path.name.startswith(".uscito."))
        world.later(seconds=seconds)
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert hidden == {True}  # or this says nothing
    used = world.used()
    assert set(used) == {"Mangia il coriandolo.", LAST, THEN, "Cena alle otto."}
    assert used["Mangia il coriandolo."].id == memories[HERS].id
    assert [one.name for one in world.folder.iterdir() if "uscito" in one.name] == []
    assert not list(world.folder.glob("*.non-letto*"))


@pytest.mark.parametrize("ela", ["wrote nothing since", "wrote since"])
def test_who_undoes_and_saves_in_what_had_come_out_is_heard(world: World, ela: str) -> None:
    """The same bytes ELA had read there, and by that name: after a fall they are a copy, and here
    somebody has saved them now. A memory they took away and put back is not forgotten."""
    world.save(f"{world.text()}\n- {HERS}\n\n- {LAST}\n\n- Cena alle otto.\n")
    editor = world.text()
    world.look()
    (out,) = _left(world)
    (world.folder / out).write_text(editor.replace(f"\n- {LAST}\n", ""), encoding="utf-8")
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {HERS, "Cena alle otto."}
    if ela == "wrote since":
        world.book.correct(world.used()[HERS].id, THEN, world.clock.now())
        for _ in range(3):
            world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []
    (world.folder / out).write_text(editor, encoding="utf-8")  # they undo, and save
    uses = {HERS if ela == "wrote nothing since" else THEN, LAST, "Cena alle otto."}
    assert set(world.used()) == uses
    assert world.book.overview(world.clock.now()).absent == ()
    world.later(seconds=WAIT.total_seconds())
    world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == uses
    assert _left(world) == []
    assert not list(world.folder.glob("*.non-letto*"))


def test_a_fall_leaves_nothing_of_a_file_with_a_line_break_in_its_name(tmp_path: Path) -> None:
    """The name of what came out has the name of its file in it, whatever that is."""
    world, hand = _world(tmp_path)
    file = "due\nrighe.md"
    world.save(f"- {HERS}\n", file)
    world.look()
    (out,) = _left(world)
    late = world.text(out)
    (world.folder / out).write_text(f"{late}\n- {THEN}\n", encoding="utf-8")
    world.restart()
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {HERS, THEN}
    assert _left(world) == []


# A name that is not a text ----------------------------------------------------------------------


class Odd(Interrupted):
    """A folder with a file whose name is bytes that are no text: a disk of Linux lets it be, one of
    a Mac does not, and here it is on both."""

    names: Mapping[str, bytes] = {}

    def look(self) -> Mapping[str, FileStamp] | None:
        seen = super().look()
        if seen is None:
            return None
        return {**seen, **{one: FileStamp(1, len(data), 1) for one, data in self.names.items()}}

    def read(self, name: str) -> bytes | None:
        return self.names[name] if name in self.names else super().read(name)


def test_a_name_that_is_not_a_text_closes_nothing_and_is_shown(tmp_path: Path) -> None:
    """ELA could not write it in its state, nor say it on a page."""
    world, hand = _world(tmp_path)
    identifier = world.remember(HERS)[HERS].id
    files: list[Odd] = []

    def through(inner: MemoryFiles) -> MemoryFiles:
        files.append(Odd(inner, hand))
        files[-1].names = {
            "caff\udce8.md": "- Un caffè.\n".encode(),
            "copia\udcff.txt": identifier.encode(),
        }
        return files[-1]

    world._through = through
    world.restart()
    world.add(f"- {THEN}")
    assert set(world.used()) == {HERS, THEN}
    (shown,) = world.book.overview(NOON).strange
    assert (shown.file, shown.line, "nome" in shown.why) == ("caff\ufffd.md", 1, True)
    left = world.book.forget([identifier], NOON).left_in
    assert left == ("copia\ufffd.txt",)
    world.save("", GUSTI)
    seen = world.book.overview(NOON)
    said = [one.file for one in (*seen.strange, *seen.stopped, *seen.elsewhere)]
    assert "".join(said).encode()


# A fall, and what it leaves ----------------------------------------------------------------------


def _left_by_a_fall(
    world: World, data: str, name: str = GUSTI, *, read: str = "", wrote: str = ""
) -> Path:
    """A file that had come out when ELA fell, and what its name says of it."""
    left = world.folder / f".uscito.{read[:8]}-{wrote[:8]}.9.{name}"
    left.write_text(data, encoding="utf-8")
    return left


def _seal(world: World, name: str = GUSTI) -> str:
    return seal_of((world.folder / name).read_bytes())


def test_a_correction_in_a_file_that_had_come_out_is_kept(world: World) -> None:
    identifier = world.remember(HERS, LAST)[HERS].id
    save = world.text().replace(HERS, "Adora il coriandolo.") + f"\n- {THEN}\n"
    _left_by_a_fall(world, save, wrote=_seal(world))
    world.restart()
    used = world.used()
    assert set(used) == {"Adora il coriandolo.", LAST, THEN}
    assert used["Adora il coriandolo."].id == identifier


@pytest.mark.parametrize("there", ["nothing", "a folder", "what the person wrote since"])
def test_a_save_that_had_come_out_and_has_no_place_is_put_aside(world: World, there: str) -> None:
    """Nobody looked at it, and it is not put over what the person did after it: it has a name they
    see, and the memory opens."""
    identifier = world.remember(HERS)[HERS].id
    _left_by_a_fall(world, f"{world.text()}\n- {THEN}\n", wrote=_seal(world))
    path = world.folder / GUSTI
    if there == "what the person wrote since":
        world.add(f"- {LAST}")
    else:
        path.unlink()
        if there == "a folder":
            path.mkdir()
    world.restart()
    aside = f"{GUSTI}.non-letto"
    assert THEN in world.text(aside)
    assert _left(world) in ([], [one for one in _left(world) if THEN not in world.text(one)])
    seen = world.book.overview(NOON)
    assert aside in [one.file for one in seen.strange]
    if there == "what the person wrote since":
        assert set(world.used()) == {HERS, LAST}
    else:
        assert world.used() == {}
        assert [(one.id, one.file) for one in seen.elsewhere] == [(identifier, aside)]


def test_what_a_fall_leaves_beside_the_files_goes_away(world: World) -> None:
    """What ELA had read, what is in its place already, what it was still writing, its own."""
    world.remember(HERS)
    _left_by_a_fall(world, "- Di prima.\n", read=seal_of(b"- Di prima.\n"), wrote=_seal(world))
    _left_by_a_fall(world, world.text("chi-sei.md"), "chi-sei.md")
    _left_by_a_fall(world, "{}", STATE)
    for beside in (world.folder, world.folder / "archivio"):
        (beside / ".nuovo.3.gusti.md").write_text("a metà", encoding="utf-8")
    world.restart()
    world.later(seconds=OUT_FOR.total_seconds())
    assert [one for one in world.folder.rglob(".*") if one.name != STATE] == []
    assert [one for one in world.folder.rglob("*non-letto*")] == []
    assert set(world.used()) == {HERS}


def test_a_writing_of_ela_s_that_never_had_its_place_is_not_the_person_s(world: World) -> None:
    """ELA falls before the exchange: beside the file there is what it was going to put there."""
    identifier = world.remember(HERS)[HERS].id
    never = world.text().replace(HERS, "Adora il coriandolo.")
    _left_by_a_fall(world, never, read=_seal(world), wrote=seal_of(never.encode()))
    world.restart()
    world.later(seconds=OUT_FOR.total_seconds())
    assert {phrase: one.id for phrase, one in world.used().items()} == {HERS: identifier}
    assert world.holding(["Adora"]) == []


@pytest.mark.parametrize("name", [".uscito.dal.gruppo.md", ".nuovo.gruppo.md"])
def test_a_file_with_a_name_like_ela_s_is_not_touched(world: World, name: str) -> None:
    left = world.folder / name
    left.write_text("- Non è di ELA.\n", encoding="utf-8")
    world.restart()
    world.later(seconds=OUT_FOR.total_seconds())
    assert left.exists()
    assert world.used() == {}


# The state ---------------------------------------------------------------------------------------


def test_an_old_state_put_back_gives_nothing_back(world: World) -> None:
    """A copy of yesterday over the one of today, with ELA running: what was forgotten since stays
    forgotten, and what somebody else had forgotten is forgotten too."""
    memories = world.remember(HERS, THEN, LAST)
    old = State.of((world.folder / STATE).read_bytes())
    block = world.text()
    world.book.forget([memories[HERS].id], NOON)
    old = State(old.ela, frozenset({memories[THEN].id}), old.known, old.topics)
    (world.folder / STATE).write_bytes(old.data)
    world.save(block)
    assert set(world.used()) == {LAST}
    assert world.book.held().state.forgotten == {memories[HERS].id, memories[THEN].id}


@pytest.mark.parametrize("wrong", ["", "{", "non è uno stato"])
def test_a_state_spoiled_while_ela_runs_is_written_again(world: World, wrong: str) -> None:
    memory = world.remember(HERS, LAST)[HERS]
    world.book.forget([memory.id], NOON)
    (world.folder / STATE).write_text(wrong, encoding="utf-8")
    assert set(world.used()) == {LAST}
    world.restart()
    assert world.book.forgotten(memory.id)


WRONG = {
    "ela": 3,
    "forgotten": "a1b2c3d4",
    "known": [],
    "topics": None,
    "missing": "",
}
WRONG_OF_ONE = {
    "topic": None,
    "since": "1",
    "key": 1,
    "phrase": [],
    "told": 0,
    "born": 20261228,
    "before": "abc",
    "under": {},
    "by_file": 1,
    "read": "",
    "lost": 0,
    "left": [],
}


@pytest.mark.parametrize("one", [*WRONG, *(f"known.{one}" for one in WRONG_OF_ONE), "left.x"])
def test_a_state_whose_fields_are_something_else_is_not_one(world: World, one: str) -> None:
    """Not a guess at what it meant: with a list where there was a name, an id that was forgotten
    could be one no more."""
    identifier = world.remember(HERS)[HERS].id
    written = json.loads((world.folder / STATE).read_bytes())
    assert State.of(json.dumps(written).encode()) == world.book.held().state
    if one == "left.x":
        written["known"][identifier]["left"] = {"aaaa": True}
    elif one.startswith("known."):
        name = one.removeprefix("known.")
        written["known"][identifier][name] = WRONG_OF_ONE[name]
    else:
        written[one] = WRONG[one]
    with pytest.raises(StateUnreadable):
        State.of(json.dumps(written).encode())


def test_a_state_taken_away_at_any_moment_is_written_again(tmp_path: Path) -> None:
    for at in range(_moments(tmp_path / "count")):
        world, hand = _world(tmp_path / str(at))
        world.add(f"- {HERS}")
        hand.arm(at, lambda world=world: (world.folder / STATE).unlink(missing_ok=True))  # type: ignore[misc]
        world.look()
        hand.arm(-1, lambda: None)
        assert set(world.used()) == {HERS}, at
        assert State.of((world.folder / STATE).read_bytes()) == world.book.held().state, at


def test_the_folder_of_another_ela_is_not_touched(world: World, tmp_path: Path) -> None:
    """The folder goes away while ELA runs, and in its place there is another's, with what a fall
    had left there: nothing of it is this ELA's to tidy."""
    world.remember(HERS)
    other = World(tmp_path / "other")
    other.remember(THEN)
    other.save(other.text() + "\n- Una riga.\n")
    _left_by_a_fall(other, "- Mai guardato.\n", wrote=_seal(other))
    _left_by_a_fall(other, "{}", STATE)
    (other.folder / ".nuovo.3.gusti.md").write_text("a metà", encoding="utf-8")
    state = (other.folder / STATE).read_text(encoding="utf-8")
    (other.folder / STATE).write_text(state.replace(ELA, "un'altra"), encoding="utf-8")
    world.folder.rename(tmp_path / "altrove")
    world.look()
    assert world.book.gone
    other.folder.rename(world.folder)
    before = {one: one.read_bytes() for one in world.folder.rglob("*") if one.is_file()}
    with pytest.raises(MemoryRefused) as refused:
        world.look()
    assert refused.value.code is Refusal.ANOTHER_S_FOLDER
    assert {one: one.read_bytes() for one in world.folder.rglob("*") if one.is_file()} == before


def test_the_state_of_another_ela_closes_the_memory(world: World) -> None:
    world.remember(HERS)
    before = world.text()
    (world.folder / STATE).write_bytes(State("un'altra").data)
    for _ in range(2):
        with pytest.raises(MemoryRefused) as refused:
            world.look()
        assert refused.value.code is Refusal.ANOTHER_S_FOLDER
    assert world.text() == before


def test_a_disk_without_the_exchange_leaves_the_state_as_it_is(tmp_path: Path) -> None:
    class ReadOnly(Interrupted):
        def can_exchange(self) -> bool:
            return False

    world, hand = _world(tmp_path)
    world.remember(HERS)
    world._through = lambda files: ReadOnly(files, hand)
    world.restart()
    (world.folder / STATE).write_text("{", encoding="utf-8")
    assert set(world.used()) == {HERS}
    assert (world.folder / STATE).read_text(encoding="utf-8") == "{"
    (world.folder / STATE).unlink()
    assert set(world.used()) == {HERS}
    assert not (world.folder / STATE).exists()


# The birth ---------------------------------------------------------------------------------------


def test_no_memory_is_born_where_ela_cannot_write(tmp_path: Path) -> None:
    class ReadOnly(Interrupted):
        def can_exchange(self) -> bool:
            return False

    _, hand = _world(tmp_path / "hand")
    with pytest.raises(MemoryRefused) as refused:
        World(tmp_path / "ela", through=lambda files: ReadOnly(files, hand))
    assert refused.value.code is Refusal.CANNOT_WRITE
    assert [one.name for one in (tmp_path / "ela" / "memoria").iterdir()] == ["archivio"]


def test_a_birth_done_again_changes_nothing(tmp_path: Path) -> None:
    from ela.memory import born

    world = World(tmp_path)
    world.remember(HERS)
    before = {
        one.name: one.read_bytes()
        for one in world.folder.iterdir()
        if one.is_file() and not one.name.startswith(".uscito")
    }
    born(world.files(), ELA, ids=world.ids)
    assert {name: (world.folder / name).read_bytes() for name in before} == before
    with pytest.raises(MemoryRefused) as refused:
        born(world.files(), "un'altra", ids=world.ids)
    assert refused.value.code is Refusal.ANOTHER_S_FOLDER


# The gestures ------------------------------------------------------------------------------------


@pytest.mark.parametrize("phrase", ["", "   ", "due\nrighe", "x" * 241, "nascosta\u200b"])
def test_what_is_not_a_phrase_does_not_correct(world: World, phrase: str) -> None:
    identifier = world.remember(HERS)[HERS].id
    with pytest.raises(MemoryRefused) as refused:
        world.book.correct(identifier, phrase, NOON)
    assert refused.value.code is Refusal.NOT_A_PHRASE
    assert set(world.used()) == {HERS}


def test_a_gesture_on_nothing_is_refused(world: World) -> None:
    identifier = world.remember(HERS)[HERS].id
    for asked in (
        lambda: world.book.correct("zzzzzzz1", THEN, NOON),
        lambda: world.book.forget(["zzzzzzz1"], NOON),
        lambda: world.book.put_back([identifier], NOON),  # which is not missing
        lambda: world.book.one("zzzzzzz1", NOON),
        lambda: world.book.topic("zzzz", NOON),
    ):
        with pytest.raises(MemoryRefused) as refused:
            asked()
        assert refused.value.code is Refusal.UNKNOWN
    assert set(world.used()) == {HERS}


def test_without_the_folder_nothing_is_corrected_nor_forgotten(world: World) -> None:
    """Forgetting is written, and where to write there is not."""
    identifier = world.remember(HERS)[HERS].id
    world.folder.rename(world.folder.with_name("altrove"))
    for asked in (
        lambda: world.book.correct(identifier, THEN, NOON),
        lambda: world.book.forget([identifier], NOON),
    ):
        with pytest.raises(MemoryRefused) as refused:
            asked()
        assert refused.value.code is Refusal.FOLDER_GONE
    assert not world.folder.exists()
    world.folder.with_name("altrove").rename(world.folder)
    assert set(world.used()) == {HERS}
    assert world.book.overview(NOON).absent == ()


def test_a_correction_that_was_lost_and_whose_block_is_gone_too_is_nothing(world: World) -> None:
    identifier = world.remember(HERS, THEN, LAST)[HERS].id
    old = world.text()
    world.book.correct(identifier, "Adora il coriandolo.", NOON)
    world.save(old)
    world.restart()
    assert set(world.used()) == {THEN, LAST}
    world.take_away(HERS)
    world.look()
    with pytest.raises(MemoryRefused) as refused:
        world.book.correct(identifier, "Adora il coriandolo.", NOON)
    assert refused.value.code is Refusal.UNKNOWN


# What ELA cannot read -----------------------------------------------------------------------------


@pytest.mark.parametrize("what", ["not a text", "too long"])
def test_a_page_ela_cannot_read_is_neither_used_nor_touched_nor_forgotten(
    world: World, what: str
) -> None:
    """Its memories are not used, and not said to be taken away: they may be in there."""
    world.remember(HERS, LAST)
    path = world.folder / GUSTI
    if what == "not a text":
        path.write_bytes(path.read_bytes() + b"\xff\xfe\n")
    else:
        with path.open("ab") as opened:
            opened.truncate(MOST_READ + 1)
    before = path.stat().st_size
    assert world.used() == {}
    seen = world.book.overview(NOON)
    assert seen.absent == ()
    assert {one.file for one in seen.elsewhere} == {GUSTI}
    assert [(one.file, one.line) for one in seen.strange] == [(GUSTI, 1)]
    world.later(days=1)
    assert path.stat().st_size == before


@needs(POSIX)
def test_a_link_is_nobody_s_file_of_this_folder(world: World) -> None:
    """It is as if the file were not there: ELA does not follow it, and does not write over it."""
    world.remember(HERS, LAST)
    path, real = world.folder / GUSTI, world.folder.with_name("vero.md")
    path.rename(real)
    path.symlink_to(real)
    before = real.read_bytes()
    assert world.used() == {}
    assert [one.asks for one in world.book.overview(NOON).absent] == [True, True]
    assert path.is_symlink()
    assert real.read_bytes() == before


def test_a_file_that_goes_away_during_a_correction_refuses_it(tmp_path: Path) -> None:
    """Between what ELA saw and what it writes: there is no block to correct any more."""

    class Going(Interrupted):
        looks = -1

        def look(self) -> Mapping[str, FileStamp] | None:
            self.looks -= 1
            if self.looks == 0:
                (world.folder / GUSTI).unlink()
            return super().look()

    world, hand = _world(tmp_path)
    identifier = world.remember(HERS)[HERS].id
    files = Going(world.book._files, hand)
    world.book._files = files
    files.looks = 2
    with pytest.raises(MemoryRefused) as refused:
        world.book.correct(identifier, "Adora il coriandolo.", NOON)
    assert refused.value.code is Refusal.UNKNOWN
    assert [one.phrase for one in world.book.overview(NOON).absent] == [HERS]


def test_what_is_over_is_not_used_where_ela_cannot_write(tmp_path: Path) -> None:
    class ReadOnly(Interrupted):
        def can_exchange(self) -> bool:
            return False

    world, hand = _world(tmp_path)
    world.add(f"- {HERS}\n  detto da te il 2026-12-20 · fino al 2026-12-29 · lo so\n  b3x8q1zd")
    assert set(world.used()) == {HERS}
    world._through = lambda files: ReadOnly(files, hand)
    world.restart()
    before = world.text()
    world.save("- Una riga.\n", "nuovo.md")
    world.clock.advance(timedelta(days=3))
    assert world.used() == {}
    assert world.archived() == {}
    assert world.text() == before
    assert world.text("nuovo.md") == "- Una riga.\n"
