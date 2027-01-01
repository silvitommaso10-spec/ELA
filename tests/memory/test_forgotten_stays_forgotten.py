"""What is forgotten does not come back (M15.4 §3, criteria 3 and 4; ADR 0087 §5).

One word that nothing else has is in the phrase, in the quote and in the words to find it. After a
«dimentica» it is looked for **in every byte of the folder**, names of files included, and in what
ELA holds in its process — and after a fall at every step of the way. **The name of a file is of who
gave it**: one that has the word is said before the gesture, and stays.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from ela.memory import OUT_FOR, WAIT, MemoryRefused, Refusal, seen_of
from ela.memory.state import STATE
from ela.ports import FileStamp, MemoryFiles
from tests.memory.support import GUSTI, NOON, World
from tests.memory.test_nothing_of_the_person_s_is_lost import CannotNow
from tests.memory.test_the_exchange import Hand, Interrupted

WORD = "zafferanone"
STAYS = "Gli piace il mare."
TOPIC = "Le ricette.md"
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
    assert world.book.search(WORD, archive=True).items == ()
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
    """The words are gone with the process, and the wait goes on: it is written, they are not."""
    world = _taught(tmp_path)
    for one in ("uno", "due", "tre"):
        world.remember(f"Una cosa, la {one}.")
    world.take_away(f"Non sopporta lo {WORD}.")
    world.look()
    assert WORD not in (world.folder / ".stato.json").read_text(encoding="utf-8")
    world.restart()
    (absent,) = world.book.overview(world.clock.now()).absent
    assert (absent.id, absent.asks, absent.phrase) == (ID, False, None)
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


# What the person writes over it -----------------------------------------------------------------

BEFORE = f"Non sopporta lo {WORD}."
AFTER = "Adora il prezzemolo."
STILL_THERE = "lì c'è ancora un ricordo che hai dimenticato: ELA non lo toglie da sé, toglilo tu"


def _a_gesture(world: World) -> None:
    world.book.forget([ID], world.clock.now())


def _the_ten_minutes(world: World) -> None:
    world.remember(*(f"Una cosa, la {one}." for one in ("uno", "due", "tre")))
    world.take_away(BEFORE)
    world.look()
    world.later(seconds=WAIT.total_seconds())


def _a_state_of_before(world: World) -> None:
    """The memory is forgotten, and then somebody puts back the state of when it was not."""
    state = (world.folder / STATE).read_bytes()
    _a_gesture(world)
    (world.folder / STATE).write_bytes(state)
    world.look()


def _a_state_that_forgets(world: World) -> None:
    """ELA starts on an old copy of the folder, and is then given the state of after."""
    before = {one: one.read_bytes() for one in world.folder.iterdir() if one.is_file()}
    _a_gesture(world)
    after = (world.folder / STATE).read_bytes()
    for path, data in before.items():
        path.write_bytes(data)
    world.restart()
    assert not world.book.forgotten(ID)
    (world.folder / STATE).write_bytes(after)
    world.look()


FORGETS = {
    "a gesture": _a_gesture,
    "the ten minutes": _the_ten_minutes,
    "a state of before": _a_state_of_before,
    "a state that forgets": _a_state_that_forgets,
}


@pytest.mark.parametrize("way", FORGETS)
def test_a_new_phrase_on_a_forgotten_block_is_a_new_memory(tmp_path: Path, way: str) -> None:
    """The editor was left open on it: what the person writes there now is theirs, and what was
    under it is not — it has the words of what they forgot."""
    world = _taught(tmp_path)
    editor = world.text()
    FORGETS[way](world)
    assert world.book.forgotten(ID)
    world.save(editor.replace(BEFORE, AFTER))
    new = world.used()[AFTER]
    assert new.id != ID
    assert (new.told.day, new.told.quote, new.words, new.told.delicate) == (
        NOON.date(),
        None,
        (),
        True,
    )
    world.later(seconds=OUT_FOR.total_seconds())
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding([WORD]) == []
    assert WORD not in _all_of(world)
    assert world.used()[AFTER] == new
    assert world.book.forgotten(ID)
    world.restart()
    assert world.used()[AFTER] == new


@pytest.mark.parametrize(
    "phrase", [BEFORE, f"Odia lo {WORD}.", f"Odia  lo {WORD}.", f"Detesta lo {WORD}."]
)
def test_a_phrase_it_had_goes_away_with_it_again(tmp_path: Path, phrase: str) -> None:
    """The last one, or one of before, however it is spaced."""
    world = _taught(tmp_path)
    editor = world.text()
    world.book.correct(ID, f"Odia lo {WORD}.", world.clock.now())
    world.book.correct(ID, f"Detesta lo {WORD}.", world.clock.now())
    world.book.forget([ID], world.clock.now())
    world.save(editor.replace(BEFORE, phrase))
    world.look()
    _is_gone(world)


def test_after_a_restart_a_new_phrase_goes_with_the_block(tmp_path: Path) -> None:
    """The prints it had are gone with the process: nobody can tell that it is new."""
    world = _taught(tmp_path)
    editor = world.text()
    world.book.forget([ID], world.clock.now())
    world.restart()
    world.save(editor.replace(BEFORE, AFTER))
    world.look()
    _is_gone(world)


def test_the_key_leaves_the_disk_at_once_and_the_process_when_it_ends(tmp_path: Path) -> None:
    world = _taught(tmp_path)
    key = world.book.held().state.known[ID].key
    world.book.forget([ID], world.clock.now())
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding([key]) == []
    assert key in repr(world.book.held())
    world.restart()
    assert key not in repr(world.book.held())


def test_the_same_editor_that_goes_on_writing_there_leaves_the_last(tmp_path: Path) -> None:
    """It never sees the id its line was given."""
    world = _taught(tmp_path)
    editor = world.text()
    world.book.forget([ID], world.clock.now())
    world.save(editor.replace(BEFORE, AFTER))
    first = world.used()[AFTER]
    world.save(editor.replace(BEFORE, AFTER) + "\n- Vive a Milano.\n")
    assert world.used()[AFTER] == first
    world.save(editor.replace(BEFORE, "Adora il basilico."))
    assert set(world.used()) == {STAYS, "Adora il basilico."}


def test_where_ela_cannot_write_a_new_phrase_is_shown_and_stays(tmp_path: Path) -> None:
    world = _taught(tmp_path)
    editor = world.text()
    world.book.forget([ID], world.clock.now())
    world.later(seconds=OUT_FOR.total_seconds())
    away = world.folder.rename(tmp_path / "altrove")
    world.look()
    files = CannotNow(world.book._files, Hand())
    world.book._files = files
    with pytest.raises(MemoryRefused) as refused:  # the folder is made again on a disk that cannot
        world.book.put_back([one.id for one in world.book.overview(NOON).absent], NOON)
    assert refused.value.code is Refusal.CANNOT_WRITE
    shutil.rmtree(world.folder)
    away.rename(world.folder)
    written = editor.replace(BEFORE, AFTER)
    world.save(written)
    assert AFTER not in world.used()
    (shown,) = world.book.overview(NOON).strange
    assert (shown.file, "non può scrivere" in shown.why) == (GUSTI, True)
    assert shown.line == written.splitlines().index(f"- {AFTER}") + 1
    assert world.text() == written
    files.can = True
    assert world.book.overview(NOON).strange == ()
    assert set(world.used()) == {STAYS, AFTER}


@pytest.mark.parametrize("secret", [False, True])
def test_a_forgotten_block_that_ela_does_not_use_stays_and_is_shown(
    tmp_path: Path, secret: bool
) -> None:
    """What ELA does not understand, or stops, is the person's to the byte: with a line of theirs
    under it, or a secret in its place, the block is shown, and who takes it away is them."""
    world = _taught(tmp_path)
    editor = world.text()
    world.book.forget([ID], world.clock.now())
    noted = editor.replace(f" · {ID}\n", f" · {ID}\n  una nota\n")
    stopped = editor.replace(BEFORE, "La password è Girasole_77.")  # pragma: allowlist secret
    world.save(stopped if secret else noted)
    for _ in range(2):
        assert set(world.used()) == {STAYS}
        seen = world.book.overview(NOON)
        ((shown,), nothing) = (
            (seen.stopped, seen.strange) if secret else (seen.strange, seen.stopped)
        )
        assert (shown.file, nothing) == (GUSTI, ())
        assert shown.why.endswith(STILL_THERE)
        assert ("vault" in shown.why) is secret
        assert "ELA conosce" not in shown.why  # neither how to have it back, nor that it is known
        assert WORD in world.text()
        world.restart()


def test_a_line_under_a_forgotten_phrase_does_not_bring_it_back(tmp_path: Path) -> None:
    """The phrase is the one they forgot, and what is under it is theirs: neither of the two can be
    decided for them."""
    world = _taught(tmp_path)
    editor = world.text()
    world.book.forget([ID], world.clock.now())
    written = editor.replace(f"- {BEFORE}\n", f"- {BEFORE}\n  Chiedere a Marta.\n")
    world.save(written)
    for _ in range(2):
        assert set(world.used()) == {STAYS}
        (shown,) = world.book.overview(NOON).strange
        assert (shown.file, shown.why) == (GUSTI, STILL_THERE)
        assert "Chiedere a Marta." in world.text()
        world.later(seconds=OUT_FOR.total_seconds())
    assert shown.line == written.splitlines().index(f"- {BEFORE}") + 1


def test_the_same_editor_does_not_bring_back_the_second_it_forgot(tmp_path: Path) -> None:
    """Its block has the id of the first, and the phrase of the second."""
    world = _taught(tmp_path)
    mine = world.text().replace(BEFORE, AFTER)
    world.book.forget([ID], world.clock.now())
    world.save(mine)
    world.book.forget([world.used()[AFTER].id], world.clock.now())
    world.save(f"{mine}\n- Vive a Milano.\n")
    assert set(world.used()) == {STAYS, "Vive a Milano."}
    assert AFTER not in world.text()


def test_where_ela_cannot_write_a_forgotten_block_that_is_back_is_shown(tmp_path: Path) -> None:
    world = _taught(tmp_path)
    editor = world.text()
    world.book.forget([ID], world.clock.now())
    world.later(seconds=OUT_FOR.total_seconds())
    world._through = lambda files: CannotNow(files, Hand())
    world.restart()
    world.save(editor)
    assert set(world.used()) == {STAYS}
    (shown,) = world.book.overview(NOON).strange
    assert (shown.file, shown.why) == (GUSTI, STILL_THERE)
    assert shown.line == editor.splitlines().index(f"- {BEFORE}") + 1
    world._through = lambda files: files
    world.restart()
    assert set(world.used()) == {STAYS}
    assert world.book.overview(NOON).strange == ()
    assert WORD not in world.text()


def test_where_ela_cannot_write_only_what_was_forgotten_is_said_to_be(tmp_path: Path) -> None:
    """A block that went to another file, and that an editor of before puts back where it was, would
    be taken away as well."""
    world = _taught(tmp_path)
    editor = world.text()
    block = editor[editor.index("- ") : editor.index(ID) + len(ID) + 1]
    world.save(block, "casa.md")
    world.look()
    world.save(world.text().replace(block, ""))
    world.look()
    world._through = lambda files: CannotNow(files, Hand())
    world.restart()
    world.save(editor)
    assert set(world.used()) == {STAYS, BEFORE}
    assert STILL_THERE not in [one.why for one in world.book.overview(NOON).strange]


def test_a_phrase_saved_while_ela_forgets_is_never_taken_away(tmp_path: Path) -> None:
    """At every moment of the gesture: either the person is told that it changed, or what they
    wrote is a memory."""
    at, told = 0, 0
    while True:
        world = _taught(tmp_path / str(at))
        editor, seen = world.text(), seen_of(world.used()[BEFORE])
        hand = Hand()
        world.book._files = Interrupted(world.book._files, hand)
        hand.arm(at, lambda world=world, editor=editor: world.save(editor.replace(BEFORE, AFTER)))  # type: ignore[misc]
        try:
            world.book.forget([ID], world.clock.now(), seen=seen)
        except MemoryRefused as refused:
            assert refused.code is Refusal.CHANGED
            told += 1
        reached = hand.moment >= at
        hand.arm(-1, lambda: None)
        if not reached:
            break
        assert set(world.used()) == {STAYS, AFTER}, at
        at += 1
    assert 0 < told < at


# The names -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("file", "first", "holds"),
    [
        (f"{WORD}.md", "# Ricette", [".stato.json", f"{WORD}.md"]),
        ("ricette.md", f"# Lo {WORD}", ["ricette.md"]),
        ("gusti.md", f"# Lo {WORD}", ["gusti.md"]),
    ],
    ids=["the file", "the first line", "the first line of one of ELA's"],
)
def test_a_name_the_person_gave_stays_and_is_said_before(
    tmp_path: Path, file: str, first: str, holds: list[str]
) -> None:
    """The word can be a common one, and an editor may have the file open under that name: ELA says
    where it is, and changes neither of the two names of a topic."""
    world = World(tmp_path)
    world.save(f"{first}\n\n- {STAYS}\n", file)
    world.save(f"{A_BLOCK}\n", "note.md")
    world.look()
    assert world.book.one(ID, NOON).named == (file,)
    before = world.text(file)
    world.book.forget([ID], world.clock.now())
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.text(file) == before
    assert world.holding([WORD]) == holds
    assert set(world.used()) == {STAYS}
    world.restart()
    world.look()
    assert world.text(file) == before


def test_the_name_ela_gave_to_a_topic_is_not_said_to_be_the_person_s(tmp_path: Path) -> None:
    """It stays in the first line when the person gives the file another name."""
    world = World(tmp_path)
    phrase = "Non sopporta il coriandolo."
    assert "sopport" in world.text(GUSTI).splitlines()[0]  # or this says nothing
    identifier = world.remember(phrase)[phrase].id
    (world.folder / GUSTI).rename(world.folder / "cibo.md")
    world.look()
    assert world.book.one(identifier, NOON).named == ()
    (world.folder / "cibo.md").rename(world.folder / "coriandolo.md")
    assert world.book.one(identifier, NOON).named == ("coriandolo.md",)


def test_the_name_of_a_file_that_is_not_there_now_is_said_too(tmp_path: Path) -> None:
    """ELA waits for it with that name."""
    world = World(tmp_path)
    world.save(f"- {STAYS}\n", f"{WORD}.md")
    world.save(f"{A_BLOCK}\n", "note.md")
    world.look()
    (world.folder / f"{WORD}.md").rename(tmp_path / "altrove.md")
    assert world.book.one(ID, NOON).named == (f"{WORD}.md",)


def test_beside_what_is_missing_there_is_the_name_that_has_a_word_of_it(tmp_path: Path) -> None:
    """After a restart ELA has not its words, and cannot say it."""
    world = World(tmp_path)
    others = ("Una cosa, la uno.", "Una cosa, la due.")
    world.save("".join(f"- {one}\n\n" for one in (*others, STAYS)) + A_BLOCK, f"{WORD}.md")
    world.look()
    world.take_away(f"Non sopporta lo {WORD}.", name=f"{WORD}.md")
    world.look()
    (absent,) = world.book.overview(NOON).absent
    assert (absent.id, absent.named) == (ID, (f"{WORD}.md",))
    world.restart()
    (absent,) = world.book.overview(NOON).absent
    assert (absent.id, absent.named) == (ID, ())


def test_a_forgetting_does_not_split_the_file_of_who_has_it_open(tmp_path: Path) -> None:
    """The name of the file has a common word of a memory that goes; the person has the file open
    under that name, corrects another and saves: one file, one phrase."""
    world = World(tmp_path)
    red, fish, *rest = ("La casa ha il tetto rosso.", "Odia il pesce.", STAYS, "Vive a Milano.")
    world.save("# Casa\n\n" + "".join(f"- {one}\n\n" for one in (red, fish, *rest)), "casa.md")
    forgotten = world.used()[red].id
    world.take_away(red, name="casa.md")
    world.look()
    editor = world.text("casa.md")
    world.later(seconds=WAIT.total_seconds())
    assert world.book.forgotten(forgotten)
    world.save(editor.replace(fish, "Odia il pesce crudo."), "casa.md")
    assert set(world.used()) == {"Odia il pesce crudo.", *rest}
    assert {one.file for one in world.book.in_use()} == {"casa.md"}
    assert not list(world.folder.glob("argomento-*"))


@pytest.mark.parametrize("at", [0, 1, 2])
def test_what_is_around_a_forgotten_block_is_as_it_was(tmp_path: Path, at: int) -> None:
    """Its empty line goes with it: a hundred memories forgotten do not leave a hundred lines."""
    phrases = ["Gli piace il mare.", "Vive a Milano.", "Ama il silenzio."]
    world = World(tmp_path)
    kept = world.remember(*(one for one in phrases if one != phrases[at]))
    before = world.text().split("\n", 1)[1]
    whole = f"{world.text()}".split("\n\n- ")
    whole.insert(at + 1, phrases[at])
    world.save("\n\n- ".join(whole).rstrip("\n") + "\n")
    identifier = world.used()[phrases[at]].id
    world.book.forget([identifier], world.clock.now())
    assert world.text().split("\n", 1)[1] == before
    assert world.used() == kept


def test_the_topics_every_memory_has_keep_their_names(tmp_path: Path) -> None:
    """«Gusti e ciò che non sopporti» has a word of «Non sopporta lo …», and is a name of ELA's."""
    world = _taught(tmp_path)
    before = {one.name for one in world.book.overview(NOON).topics if one.fixed}
    assert world.book.one(ID, NOON).named == ()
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

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        return self._change(lambda: self._files.exchange(name, data, mark))

    def swap(self, name: str, other: str) -> bool:
        return self._change(lambda: self._files.swap(name, other))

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


@pytest.mark.parametrize("where", ["a file ELA does not read", "a block of another day"])
def test_a_new_id_is_never_one_that_is_written_somewhere(tmp_path: Path, where: str) -> None:
    """A copy the person made has ids ELA does not know any more: a new memory does not take one."""
    first = World(tmp_path / "first")
    taken = first.remember("Odia il coriandolo.")["Odia il coriandolo."].id
    world = World(tmp_path / "second")  # whose generator would give the same
    if where == "a file ELA does not read":
        (world.folder / "copia.txt").write_text(f"trovalo con: cena · {taken}\n", encoding="utf-8")
    else:
        world.save(f"- Vive a Milano.\n  {taken}\n", "copia.md")
    memory = world.remember("Odia il coriandolo.")["Odia il coriandolo."]
    assert memory.id != taken
    if where != "a file ELA does not read":
        assert world.used()["Vive a Milano."].id == taken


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
    assert [one.memory.phrase for one in shown.others.items] == [
        "Il coriandolo cresce sul balcone."
    ]
    world.book.forget([shown.memory.id], NOON)
    assert set(world.used()) == {"Il coriandolo cresce sul balcone.", STAYS}


def test_what_is_left_in_a_file_ela_does_not_read_is_said(tmp_path: Path) -> None:
    world = World(tmp_path)
    memory = world.remember("Odia il coriandolo.", STAYS, "Vive a Milano.")["Odia il coriandolo."]
    (world.folder / "copia.txt").write_text(world.text(), encoding="utf-8")
    assert world.book.forget([memory.id], NOON).left_in == ("copia.txt",)
    assert "coriandolo" in (world.folder / "copia.txt").read_text(encoding="utf-8")
