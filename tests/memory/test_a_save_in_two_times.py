"""An editor writes in place, and ELA looks while the file is half written (M15.4 §1, criterion 7;
ADR 0087 §4).

The file is cut to nothing and written up to a byte; ELA reads it, completes it and exchanges it;
then the rest arrives, **on the file that has come out**. What the cut left there that ELA does not
understand was in that file when it came out: it is the same save that goes on, and the last one
wins. Only what came in the file from somewhere else is not the late save's to take away.

A line under a phrase that is the beginning of the one the memory has is never taken for what the
person says, so it does not matter who puts it back, nor whether anybody does. Where ELA has not
the words the line is cut from — it started just then, or the window is older than their correction
— it may keep the cut one, and in the doubt the memory is delicate: ADR 0087 says so, among what it
does not solve.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import replace
from functools import partial
from itertools import groupby, pairwise
from pathlib import Path

import pytest

from ela.memory import OUT_FOR, Memory
from ela.memory.state import STATE
from ela.memory.written import Entry, Strange, block, read
from tests.memory.support import GUSTI, World
from tests.memory.test_the_exchange import HERS, THEN, Interrupted, _left, _world

PHRASES = ("Non sopporta il coriandolo.", "Vive a Milano, in via dei Gelsi.", "Ama il tè.")
LAST = "Adora il mare d'inverno."
NOTE = "Telefono di Marta:\n  333 1234567\n"


def _written(root: Path, how_many: int, *, again: bool = False) -> tuple[World, bytes]:
    """A memory at rest, and what its person is about to save: the same file and a new line.
    ``again``: from a window that has saved already, and does not see what ELA wrote since."""
    world = World(root)
    world.remember(*PHRASES[: how_many - again])
    _at_rest(world)
    window = world.text()
    if again:
        window = f"{window}\n- {PHRASES[how_many - 1]}\n"
        world.save(window, in_place=True)
        world.look()
        _at_rest(world)
    return world, f"{window}\n- {LAST}\n".encode()


def _at_rest(world: World) -> None:
    for _ in range(3):
        world.later(seconds=OUT_FOR.total_seconds())
    assert _left(world) == []


def _cuts(data: bytes) -> Iterator[int]:
    """Where a save can stop, from the form of the file: at the edge of every line and inside it,
    just after what it begins with, in the middle, and just before its end."""
    edges = [0, *(at + 1 for at, one in enumerate(data) if one == ord("\n"))]
    for start, end in pairwise(edges):
        yield from sorted(
            {start, start + 1, start + 2, (start + end) // 2, end - 1} & {*range(end)}
        )


def _in_two_times(world: World, data: bytes, cut: int, between: Callable[[], None]) -> None:
    with (world.folder / GUSTI).open("r+b", buffering=0) as opened:
        opened.truncate(0)
        opened.write(data[:cut])
        world.look()
        between()
        opened.write(data[cut:])


def _is_whole(world: World, *phrases: str) -> None:
    """Every phrase is in use, and neither a file nor a half phrase is left of what was cut."""
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {*phrases}
    seen = world.book.overview(world.clock.now())
    assert (seen.strange, seen.stopped) == ((), ())
    assert [one.phrase for one in seen.absent if one.asks] == []  # a half goes away by itself
    points = [one for one in world.text().splitlines() if one.startswith("-")]
    assert sorted(points) == sorted(f"- {one}" for one in phrases)
    names = {one.name for one in world.folder.iterdir()}
    assert {one for one in names if one.startswith(("gusti", "."))} == {GUSTI, STATE}


def _nothing(_world: World) -> None:
    """Two tenths of a second, and nobody does anything."""


def _another_start(world: World) -> None:
    world.restart()
    world.look()


@pytest.mark.parametrize("between", [_nothing, _another_start], ids=["alive", "another start"])
@pytest.mark.parametrize("how_many", [1, 2, 3])
def test_a_save_in_two_times_is_one_save(
    tmp_path: Path, how_many: int, between: Callable[[World], None]
) -> None:
    _, data = _written(tmp_path / "count", how_many)
    for cut in _cuts(data):
        world, data = _written(tmp_path / str(cut), how_many)
        _in_two_times(world, data, cut, lambda world=world: between(world))  # type: ignore[misc]
        _is_whole(world, *PHRASES[:how_many], LAST)


@pytest.mark.parametrize("again", [False, True], ids=["the first save", "the second"])
@pytest.mark.parametrize("how_many", [1, 3])
def test_a_save_that_ends_while_ela_is_down_is_one_save(
    tmp_path: Path, how_many: int, again: bool
) -> None:
    """ELA fell between the two times, and what it knew of the file that came out fell with it: the
    file it wrote is still as it wrote it, and nobody has saved since. The window may be older than
    ELA's last writing: what counts is the version of the file that came out."""
    _, data = _written(tmp_path / "count", how_many, again=again)
    for cut in _cuts(data):
        world, data = _written(tmp_path / str(cut), how_many, again=again)
        _in_two_times(world, data, cut, lambda: None)
        world.restart()
        _is_whole(world, *PHRASES[:how_many], LAST)


@pytest.mark.parametrize("cut_in", ["lo so", "coriandolo"], ids=["a line of ELA's", "a phrase"])
def test_a_fall_at_any_step_of_the_writing_in_between_loses_nothing(
    tmp_path: Path, cut_in: str
) -> None:
    """Of a line ELA did not understand nothing is left. **A half phrase is, where ELA fell between
    the file and its state**: it had given it an id, and at the start it finds a memory nobody has
    told it of. Which of the two the person wants they see, and it is not taken away for them."""

    class Falls(Interrupted):
        def _do[T](self, call: Callable[[], T]) -> T:
            done = super()._do(call)
            if self._hand.moment >= (self._hand.at or 0) >= 0:
                raise KeyboardInterrupt
            return done

    at = halves = 0
    while True:
        world, data = _written(tmp_path / str(at), 2)
        cut = data.index(cut_in.encode()) + 2
        still, hand = world.book._files, _world(tmp_path / f"hand-{at}")[1]
        with (world.folder / GUSTI).open("r+b", buffering=0) as opened:
            opened.truncate(0)
            opened.write(data[:cut])
            world.book._files = Falls(still, hand)
            hand.arm(at, lambda: None)
            fell = False
            try:
                world.look()
            except KeyboardInterrupt:
                fell = True
            opened.write(data[cut:])
        world.restart()
        world.look()
        half = {"Non sopporta il co"} & set(world.used()) if fell else set()
        _is_whole(world, *PHRASES[:2], LAST, *half)
        halves += len(half)
        if not fell:
            break
        at += 1
    assert at > 4
    assert (halves > 0) is (cut_in == "coriandolo")


@pytest.mark.parametrize("falls", [False, True], ids=["alive", "after a fall"])
def test_a_save_in_three_times_is_one_save(tmp_path: Path, falls: bool) -> None:
    """The second piece ends inside a line too, and ELA has put it in its place: after a fall the
    name of the file says of that piece what it said of the first."""
    world, data = _written(tmp_path, 3)
    first, second = data.index(b"lo so") + 2, data.rindex(b"detto da te") + 5
    with (world.folder / GUSTI).open("r+b", buffering=0) as opened:
        opened.truncate(0)
        opened.write(data[:first])
        world.look()
        opened.write(data[first:second])
        world.later(seconds=OUT_FOR.total_seconds())
        assert _left(world) != []
        opened.write(data[second:])
    if falls:
        world.restart()
    _is_whole(world, *PHRASES, LAST)


@pytest.mark.parametrize("removed", [False, True], ids=["within a second", "after it"])
def test_a_file_that_is_out_is_not_judged_while_it_is_being_written(
    tmp_path: Path, removed: bool
) -> None:
    """A window that follows the file that came out saves there, and ELA looks when all there is of
    it is nothing, a piece of the first line, or half a letter: none of them says whose it is, and
    the note that is in the file since before is no reason to put it aside."""
    letter = "caffè".encode()[:-1]
    for what in (
        "nothing",
        "a piece of the first line",
        "a piece and then another",
        "half a letter",
    ):
        world, _ = _written(tmp_path / what, 2)
        window = f"{world.text()}\n{NOTE}\n- Gli piace il caffè.\n"
        world.save(window)
        world.look()
        (out,) = _left(world)
        if removed:
            _at_rest(world)
        data = f"{window}\n- {LAST}\n".encode()
        cut = {"nothing": 0, "half a letter": data.index(letter) + len(letter)}.get(what, 9)
        with (world.folder / out).open("wb", buffering=0) as opened:
            opened.write(data[: cut // 2])
            if "another" in what:
                world.later(seconds=OUT_FOR.total_seconds())
            opened.write(data[cut // 2 : cut])
            world.later(seconds=OUT_FOR.total_seconds())
            opened.write(data[cut:])
        for _ in range(4):
            world.later(seconds=OUT_FOR.total_seconds())
        assert world.holding([LAST]) == [GUSTI], what
        assert set(world.used()) == {*PHRASES[:2], "Gli piace il caffè.", LAST}, what
        assert world.text().count(NOTE) == 1, what


@pytest.mark.parametrize("gesture", ["forget", "the day after"])
def test_the_dash_ela_leaves_under_a_title_is_not_a_note(tmp_path: Path, gesture: str) -> None:
    """It is ELA's, and holds nothing: a save that lacks it is not put aside, with a phrase that was
    forgotten since inside it."""
    world = World(tmp_path)
    until = "detto da te il 2026-12-28 · fino al 2026-12-28 · lo so"
    world.add(f"Cose da mangiare\n- Il riso.\n  {until}")
    rice = world.used()["Il riso."]
    _at_rest(world)
    window = world.text()
    world.save(f"{window}\n- {HERS}\n")
    world.look()
    (out,) = _left(world)
    if gesture == "forget":
        world.book.forget([rice.id], world.clock.now())
    else:
        world.later(days=1)
    assert "Cose da mangiare\n-\n" in world.text()
    _saves(world, out, f"{window}\n- {THEN}\n")
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())
    assert THEN in world.used() and "Il riso." not in world.used()
    assert world.holding([THEN]) == [GUSTI]
    assert world.holding(["Il riso."]) == ([] if gesture == "forget" else ["archivio/gusti.md"])


def test_what_ela_wrote_in_between_is_there_too(tmp_path: Path) -> None:
    """The person says something to ELA between the two times: the file is written once more, and
    what the cut left in it is on a line that has an end now."""
    world, data = _written(tmp_path, 2)
    (milan,) = [one for one in world.used().values() if "Milano" in one.phrase]
    cut = data.index(milan.id.encode()) + 3

    def says() -> None:
        assert world.text().endswith(milan.id[:3])
        world.save("- Vive a Roma.\n", "chi-sei.md")
        world.save(f"{world.text()}\n\n- {HERS}\n")
        world.look()

    _in_two_times(world, data, cut, says)
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())
    assert set(world.used()) == {*PHRASES[:2], LAST, HERS, "Vive a Roma."}
    assert world.holding([".non-letto"]) == []


# What came from somewhere else ------------------------------------------------------------------


def _saves(world: World, name: str, text: str) -> None:
    (world.folder / name).write_text(text, encoding="utf-8")


def _both_stay(world: World, *aside: str) -> None:
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())
    assert NOTE in world.text()
    assert world.holding(aside) == [f"{GUSTI}.non-letto"]


@pytest.mark.parametrize("falls", [False, True], ids=["alive", "after a fall"])
def test_a_window_of_before_does_not_take_away_a_note_it_never_had(
    tmp_path: Path, falls: bool
) -> None:
    """The note was in the file that came out, and the save that arrives there is of a window opened
    before it: the version of its first line is an older one, and it is not that window that took
    the note away."""
    world, _ = _written(tmp_path, 1)
    before = world.text()
    world.remember(HERS)
    _at_rest(world)
    world.save(f"{world.text()}\n{NOTE}")
    world.look()
    (out,) = _left(world)
    _saves(world, out, f"{before}\n- {THEN}\n")
    if falls:
        world.restart()
    _both_stay(world, THEN)


@pytest.mark.parametrize("falls", [False, True], ids=["alive", "after a fall"])
def test_a_note_that_was_saved_late_is_not_of_a_window_of_before(
    tmp_path: Path, falls: bool
) -> None:
    """The same, and the note came in the file that was already out."""
    world, _ = _written(tmp_path, 1)
    before = world.text()
    world.remember(HERS)
    _at_rest(world)
    window = world.text()
    world.add("- Vive a Roma.")
    world.look()
    (out,) = _left(world)
    _saves(world, out, f"{window}\n{NOTE}")
    world.later(seconds=OUT_FOR.total_seconds())
    assert NOTE in world.text()
    (out,) = [one for one in _left(world) if NOTE in (world.folder / one).read_text("utf-8")]
    _saves(world, out, f"{before}\n- {THEN}\n")
    if falls:
        world.restart()
    _both_stay(world, THEN)


def test_a_window_of_before_takes_away_the_note_it_wrote(tmp_path: Path) -> None:
    """It is older than what ELA had written, and not than the file it saved with the note."""
    world, _ = _written(tmp_path, 1)
    window = world.text()
    world.book.correct(world.used()[PHRASES[0]].id, HERS, world.clock.now())
    _at_rest(world)
    world.save(f"{window}\n{NOTE}")
    world.look()
    (out,) = _left(world)
    _at_rest(world)
    _saves(world, out, f"{window}\n- {THEN}\n")
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding(["Telefono di Marta"]) == []
    assert set(world.used()) == {HERS, THEN}


def test_a_late_save_without_its_first_line_does_not_take_a_note_away(tmp_path: Path) -> None:
    """How old it is, nobody can tell: it may be of a window that never had the note, also where the
    file that came out was the first ELA made."""
    world = World(tmp_path)
    first = world.text()
    assert world.version() == 1
    world.save(f"{first}\n{NOTE}")
    world.look()
    (out,) = _left(world)
    _saves(world, out, f"- {THEN}\n")
    _both_stay(world, THEN)


@pytest.mark.parametrize("when", ["within a second", "after it", "ela wrote again", "a restart"])
def test_a_note_its_own_window_takes_away_goes(tmp_path: Path, when: str) -> None:
    """The window had the note before its eyes and saves without it: that is a gesture, whether the
    file it saves in is still there or ELA has removed it since."""
    world, _ = _written(tmp_path, 1)
    window = world.text()
    world.save(f"{window}\n{NOTE}")
    world.look()
    (out,) = _left(world)
    if when == "after it":
        _at_rest(world)
    elif when == "ela wrote again":
        _at_rest(world)
        world.book.correct(world.used()[PHRASES[0]].id, "Odia il coriandolo.", world.clock.now())
        _at_rest(world)
    elif when == "a restart":
        world.restart()
    _saves(world, out, f"{window}\n- {THEN}\n")
    for _ in range(4):
        world.later(seconds=OUT_FOR.total_seconds())
    assert NOTE not in world.text()
    assert world.holding(["Telefono di Marta"]) == []
    first = "Odia il coriandolo." if when == "ela wrote again" else PHRASES[0]
    assert set(world.used()) == {first, THEN}


def test_after_another_start_a_note_that_came_since_is_not_taken_away(tmp_path: Path) -> None:
    """ELA has started again, and the note came in the file after ELA wrote it. Then a window saves
    in the file that had come out: its name says what ELA wrote, and that is not what is there."""
    world, _ = _written(tmp_path, 1)
    window = world.text()
    world.save(f"{window}\n- {HERS}\n")
    world.look()
    (out,) = _left(world)
    _at_rest(world)
    world.restart()
    world.look()
    world.add(NOTE)
    world.look()
    _saves(world, out, f"{window}\n- {THEN}\n")
    _both_stay(world, THEN)


@pytest.mark.parametrize("falls", [False, True], ids=["alive", "after a fall"])
@pytest.mark.parametrize("removed", [False, True], ids=["within a second", "after it"])
def test_a_note_that_came_with_a_late_save_is_not_of_the_file_it_took_the_place_of(
    tmp_path: Path, falls: bool, removed: bool
) -> None:
    """Two windows: one saves late, with a note, and ELA puts it in the place of the file the other
    has open. That one never had the note, and its save does not take it away — also when ELA fell
    in between and all it has is the name of the file that came out."""
    world, _ = _written(tmp_path, 1)
    world.add(f"- {HERS}")
    world.look()
    (first,) = _left(world)
    other = world.text()
    _saves(world, first, f"{(world.folder / first).read_text(encoding='utf-8')}\n{NOTE}")
    world.later(seconds=OUT_FOR.total_seconds())
    assert NOTE in world.text()
    (second,) = [one for one in _left(world) if (world.folder / one).read_text("utf-8") == other]
    if removed:
        _at_rest(world)
    if falls:
        world.restart()
    _saves(world, second, f"{other}\n- {THEN}\n")
    _both_stay(world, THEN)


# The lines under a phrase -----------------------------------------------------------------------


CORIANDER = "Non sopporta il coriandolo."
UNDER = (
    "  detto da te il 2026-12-20: «mai, nemmeno a Natale» · per sempre · lo so · delicato\n"
    "  trovalo con: cena, inverno · b3x8q1zd\n"
)
FOUND = UNDER.splitlines()[1]
CUT = (
    " · lo so",
    " · lo so ",
    "trovalo con: c",
    "trovalo con: cena",
    "trovalo con: cena, inv",
    "trovalo con: cena, inverno ",
)
"""Where a line that is cut still has the form of one of ELA's."""


def _cuts_under() -> Iterator[int]:
    """Where a save can stop inside the two lines under a phrase. **Every byte where what is there
    is still ELA's lines**, since each says another thing; and of the bytes that one after the other
    are read the same way, the first, the one in the middle and the last."""
    above, under = f"- {CORIANDER}\n".encode(), UNDER.encode()

    def reads(cut: int) -> tuple[object, ...]:
        try:
            last = read((above + under[:cut]).decode()).parts[-1]
        except UnicodeDecodeError:
            return ("half a letter",)
        if isinstance(last, Entry):
            return (Entry, last.told, last.use, last.id)
        return (type(last), last.why if isinstance(last, Strange) else None)

    for _, run in groupby(range(len(under)), key=reads):
        same = [*run]
        yield from sorted({same[0], same[len(same) // 2], same[-1]})


def _with_lines(root: Path) -> tuple[World, Memory]:
    """A memory with all it can have under its phrase, at rest."""
    world = World(root)
    world.add(f"- {CORIANDER}\n{UNDER}".rstrip("\n"))
    memory = world.used()[CORIANDER]
    assert block(memory) == f"- {CORIANDER}\n{UNDER}"
    _at_rest(world)
    return world, memory


def _said_again(world: World, memory: Memory) -> Memory:
    """The phrase is another since, and with it the second line."""
    world.book.correct(memory.id, "Odia il coriandolo.", world.clock.now())
    return world.used()["Odia il coriandolo."]


def _another_second_line(world: World, memory: Memory) -> Memory:
    world.change("per sempre · lo so", "finché non cambia · credo che sia così")
    return world.used()[memory.phrase]


def _other_lines(world: World, memory: Memory) -> Memory:
    """Both the lines under the phrase are others since."""
    world.change("cena, inverno", "mare")
    return _another_second_line(world, memory)


def _the_same(_world: World, memory: Memory) -> Memory:
    return memory


@pytest.mark.parametrize(
    ("since", "between"),
    [
        (_the_same, _nothing),
        (_the_same, _another_start),
        (_said_again, _nothing),
        (_another_second_line, _nothing),
    ],
    ids=["alive", "another start", "another phrase since", "another second line since"],
)
def test_a_line_that_is_cut_under_a_phrase_is_not_a_correction(
    tmp_path: Path,
    since: Callable[[World, Memory], Memory],
    between: Callable[[World], None],
) -> None:
    """Wherever the two lines are cut, from a window of now and from one older than a correction."""
    for cut in _cuts_under():
        world, before = _with_lines(tmp_path / str(cut))
        window = f"{world.text()}\n- {LAST}\n".encode()
        memory = since(world, before)
        _at_rest(world)
        at = window.index(UNDER.encode()) + cut
        _in_two_times(world, window, at, partial(between, world))
        for _ in range(4):
            world.later(seconds=OUT_FOR.total_seconds())
        assert world.used()[memory.phrase] == memory, window[:at].decode(errors="replace")
        assert LAST in world.used()
        assert world.holding(["non-letto"]) == []


def test_words_cut_in_a_window_older_than_their_correction_may_be_taken_for_new_ones(
    tmp_path: Path,
) -> None:
    """What this does not solve (ADR 0087): ELA has not the words of before, and a third line that
    is not the beginning of the one of now is the person's. Of the memory only those are lost."""
    lost = 0
    for cut in _cuts_under():
        world, before = _with_lines(tmp_path / str(cut))
        window = f"{world.text()}\n- {LAST}\n".encode()
        memory = _other_lines(world, before)
        _at_rest(world)
        at = window.index(UNDER.encode()) + cut
        _in_two_times(world, window, at, lambda: None)
        for _ in range(4):
            world.later(seconds=OUT_FOR.total_seconds())
        now = world.used()[CORIANDER]
        assert (now.id, now.told) == (memory.id, memory.told), window[:at].decode(errors="replace")
        if now.words != memory.words:
            assert ", ".join(before.words).startswith(", ".join(now.words)), now.words
            lost += 1
    assert lost > 0  # when it is none, the ADR has a limit too many


@pytest.mark.parametrize("end", CUT)
def test_a_line_that_is_cut_and_never_ends_is_the_one_it_was(tmp_path: Path, end: str) -> None:
    """The editor fell: there is no rest to put the line back, and ELA writes the one it has."""
    world, memory = _with_lines(tmp_path)
    text = world.text()
    world.save(text[: text.index(end) + len(end)], in_place=True)
    for _ in range(2):
        assert world.used() == {CORIANDER: memory}
        assert block(memory) in world.text()
        world.restart()


def test_in_the_doubt_a_memory_ela_has_not_the_words_of_is_delicate(tmp_path: Path) -> None:
    """ELA starts while the file is half written: what the last lines were it cannot say, and the
    ones that are there may be cut. Some words may be lost, and never that it is delicate."""
    for cut in _cuts_under():
        world, memory = _with_lines(tmp_path / str(cut))
        window = f"{world.text()}\n- {LAST}\n".encode()
        at = window.index(UNDER.encode()) + cut
        with (world.folder / GUSTI).open("r+b", buffering=0) as opened:
            opened.truncate(0)
            opened.write(window[:at])
            world.restart()
            now = world.used().get(CORIANDER)
            assert now is None or now.delicate, window[:at].decode(errors="replace")
            opened.write(window[at:])
        for _ in range(4):
            world.later(seconds=OUT_FOR.total_seconds())
        now = world.used()[CORIANDER]
        assert now.id == memory.id and now.delicate, window[:at].decode(errors="replace")


@pytest.mark.parametrize(
    ("old", "new", "delicate", "words"),
    [
        (f" · delicato\n{FOUND}\n", f"\n{FOUND}", False, ("cena", "inverno")),
        ("cena, inverno · b3x8q1zd\n", "cena · b3x8q1zd", True, ("cena",)),
        ("cena, inverno · b3x8q1zd\n", "cena\n", True, ("cena",)),
        ("cena, inverno · b3x8q1zd\n", "mare", True, ("mare",)),
        (
            " · delicato\n  trovalo con: cena, inverno · b3x8q1zd\n",
            "\n",
            False,
            ("cena", "inverno"),
        ),
        (
            ": «mai, nemmeno a Natale» · per sempre · lo so · delicato\n"
            "  trovalo con: cena, inverno · b3x8q1zd\n",
            " · per sempre · lo so",
            False,
            ("cena", "inverno"),
        ),
    ],
    ids=[
        "delicate, with the id",
        "a word, with the id",
        "a word, and the line ends",
        "another word",
        "delicate, and the line ends",
        "another second line",
    ],
)
@pytest.mark.parametrize("ends", [False, True], ids=["no line after", "a line after"])
def test_what_the_person_takes_away_under_a_phrase_is_a_correction(
    tmp_path: Path, old: str, new: str, delicate: bool, words: tuple[str, ...], ends: bool
) -> None:
    """A line that is shorter than it was is what they say now, when it has its id under it or
    after it, or something more after it, or is not the beginning of the one that was there."""
    world, _ = _with_lines(tmp_path)
    text = world.text()
    assert text.endswith(old)
    text = text.removesuffix(old) + new
    world.save(f"{text}\n" if ends else text)
    now = world.used()[CORIANDER]
    assert (now.delicate, now.words, now.id) == (delicate, words, "b3x8q1zd")


def test_what_is_above_a_line_that_is_cut_is_what_the_person_says(tmp_path: Path) -> None:
    """Only the last line may be half written: the one above it ends, and says what it says."""
    world, memory = _with_lines(tmp_path)
    text = world.text().replace(" · delicato", "")
    world.save(text[: text.index("erno · b3x8q1zd")])
    now = world.used()[CORIANDER]
    assert (now.delicate, now.words, now.quote) == (False, memory.words, memory.quote)


@pytest.mark.parametrize("ends", [False, True], ids=["no line after", "a line after"])
def test_a_new_line_at_the_end_of_an_old_window_is_not_a_cut_one(
    tmp_path: Path, ends: bool
) -> None:
    """The person writes a phrase, saves, and writes under it in the same window, with nothing after
    it: ELA has written since, and this is not the beginning of the line it has."""
    world = World(tmp_path)
    window = f"{world.text()}\n- {HERS}"
    world.save(window)
    assert world.used()[HERS].words == ()
    world.save(f"{window}\n  trovalo con: Rialto, cena" + ("\n" if ends else ""))
    assert world.used()[HERS].words == ("Rialto", "cena")


SAID = f"- {HERS}\n  detto da te il 2026-12-20 · finché non cambia · lo so"


@pytest.mark.parametrize("falls", [False, True], ids=["alive", "another start"])
@pytest.mark.parametrize(
    ("saves", "delicate", "words"),
    [
        ((f"- {HERS}", SAID, f"{SAID} · delicato"), True, ()),
        (
            (
                f"{SAID}\n  trovalo con: Rialto",
                f"{SAID}\n  trovalo con: Rialto, cena",
                f"{SAID}\n  trovalo con: Rialto, cena, mare",
            ),
            False,
            ("Rialto", "cena", "mare"),
        ),
    ],
    ids=["delicate", "one more word"],
)
def test_what_a_window_adds_to_its_last_line_at_every_save_is_what_it_says(
    tmp_path: Path, saves: tuple[str, ...], delicate: bool, words: tuple[str, ...], falls: bool
) -> None:
    """The same window saves again and again, with nothing after what it writes: ELA has written
    since, and the lines of the saves before are lines of before. What is there now is the beginning
    of nothing the memory has, and it is never taken away with nobody told."""
    world = World(tmp_path)
    window = world.text()
    for saved in saves:
        world.save(f"{window}\n{saved}")
        world.look()
        if falls:
            _another_start(world)
    now = world.used()[HERS]
    assert (now.delicate, now.words) == (delicate, words)


def test_where_ela_has_every_line_of_before_there_is_no_doubt(tmp_path: Path) -> None:
    """The words it has came since, and before them there were none: this second line is the
    beginning of none of them, and it is the person's as it is."""
    world = World(tmp_path)
    window = world.text()
    world.save(f"{window}\n- {HERS}")
    identifier = world.used()[HERS].id
    world.change(identifier, f"trovalo con: mare · {identifier}")
    assert world.used()[HERS].words == ("mare",)
    world.save(f"{window}\n{SAID}")
    now = world.used()[HERS]
    assert (now.day.isoformat(), now.delicate, now.words) == ("2026-12-20", False, ("mare",))


@pytest.mark.parametrize("old", [False, True], ids=["a window of now", "one of before"])
def test_only_a_window_of_before_may_have_cut_a_line_of_before(tmp_path: Path, old: bool) -> None:
    """The same line, one that was there without its last word: from the window of now the person
    has written it again and taken « · delicato» away, from one of before it is only half saved."""
    world, memory = _with_lines(tmp_path)
    window = world.text()
    since = _another_second_line(world, memory)
    window = window if old else world.text()
    before = UNDER.splitlines()[0].removesuffix(" · delicato")
    world.save(f"{window[: window.index('  detto da te')]}{before}")
    now = world.used()[CORIANDER]
    assert now.told == (since.told if old else replace(memory.told, delicate=False))


@pytest.mark.parametrize("ends", [False, True], ids=["no line after", "a line after"])
@pytest.mark.parametrize("old", [False, True], ids=["a window of now", "one of before"])
def test_a_second_line_the_memory_never_had_is_what_the_person_says_and_no_more(
    tmp_path: Path, old: bool, ends: bool
) -> None:
    """It counts as it is written, and nobody makes it delicate for them. A second line ELA can read
    may lack only that at its end, and with it this one would be none of before either."""
    world, memory = _with_lines(tmp_path)
    window = world.text()
    _other_lines(world, memory)
    window = window if old else world.text()
    said = "  detto da te il 2026-12-21 · per sempre · credo che sia così"
    above = window[: window.index("  detto da te")]
    world.save(f"{above}{said}" + ("\n" if ends else ""))
    now = world.used()[CORIANDER]
    assert (now.day.isoformat(), now.quote, now.words) == ("2026-12-21", None, ("mare",))
    assert not now.delicate
