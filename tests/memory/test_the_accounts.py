"""The accounts with the hand of the person, one case at a time (M15.4 §1; ADR 0087 §3).

``test_the_hand_of_the_person.py`` has the rows of the table; here is what each of them hangs on:
which of two blocks is the memory, what a phrase that comes back means, when a save is half of one.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest

from ela.memory import OUT_FOR, WAIT, MemoryRefused, Refusal, Source, seen_of
from ela.memory.state import new_id
from ela.testing.fakes import FakeIdGenerator
from tests.memory.support import GUSTI, NOON, World

SIX = tuple(f"Gli piace la cosa numero {one}." for one in ("uno", "due", "tre", "sette", "otto"))
SIX = (*SIX, "Odia il coriandolo.")
HERS = SIX[-1]
NOW = "Adora il coriandolo."
FLIGHT = "Il volo parte alle 9:40."
A_FLIGHT = f"- {FLIGHT}\n  detto da te il 2026-12-20 · fino al 2026-12-28 · lo so\n  b3x8q1zd"
READ = (
    f"- {FLIGHT}\n"
    "  letto il 2026-12-01 su mail.example.com · finché non cambia · da una fonte poco affidabile\n"
    "  c4y9r2ae"
)


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def _block(world: World, phrase: str, name: str = GUSTI) -> str:
    return next(one for one in world.text(name).split("\n\n") if one.startswith(f"- {phrase}"))


# A phrase of before ------------------------------------------------------------------------------


def test_a_phrase_the_person_puts_back_on_purpose_is_their_correction(world: World) -> None:
    """The editor has the last version before its eyes: the old phrase is not old, it is chosen."""
    identifier = world.remember(HERS)[HERS].id
    world.change(HERS, "Adora il coriandolo.")
    world.look()
    world.change("Adora il coriandolo.", HERS)
    assert world.used()[HERS].id == identifier


@pytest.mark.parametrize("line", ["with its id", "alone"])
def test_an_old_phrase_ela_has_no_correction_for_waits_for_the_person(
    world: World, line: str
) -> None:
    """It comes back while ELA is off, and stays what it is look after look: not a new memory, not
    one that is missing, and the phrase that is said over it is the memory."""
    memories = world.remember(*SIX)
    old = world.text()
    world.book.correct(memories[HERS].id, "Adora il coriandolo.", NOON)
    if line == "alone":
        old = old.replace(_block(world, "Adora il").replace("Adora il", "Odia il"), f"- {HERS}\n")
        assert old.endswith(f"- {HERS}\n")
    world.save(old)
    world.restart()
    for _ in range(3):
        assert set(world.used()) == set(SIX[:-1])
        seen = world.book.overview(NOON)
        assert [one.id for one in seen.strange] == [memories[HERS].id]
        assert seen.absent == ()
        world.save(world.text() + "\n")
    world.book.correct(memories[HERS].id, "Tollera il coriandolo.", NOON)
    used = world.used()
    assert used["Tollera il coriandolo."].id == memories[HERS].id
    assert len(used) == len(SIX)
    assert world.book.overview(NOON).strange == ()


def test_a_new_phrase_is_delicate_unless_the_person_says_it_is_not(world: World) -> None:
    """Said in the same save, on the line that says it."""
    world.remember(HERS, SIX[0])
    world.save(world.text().replace(" · delicato", ""))
    assert not any(one.delicate for one in world.used().values())
    world.change(HERS, "Adora il coriandolo.")
    assert world.used()["Adora il coriandolo."].delicate
    block = _block(world, "Adora il coriandolo.")
    after = block.replace("Adora il", "Tollera il").replace(" · delicato", "")
    world.save(world.text().replace(block, after))
    assert not world.used()["Tollera il coriandolo."].delicate


def test_a_phrase_and_its_line_changed_while_ela_was_off_are_delicate(world: World) -> None:
    identifier = world.remember(HERS)[HERS].id
    line = "detto da te il 2026-12-20 · per sempre · credo che sia così"
    block = f"- Adora il coriandolo.\n  {line}\n  {identifier}\n"
    world.save(world.text().replace(_block(world, HERS), block))
    world.restart()
    (now,) = world.used().values()
    assert (now.day.isoformat(), now.delicate) == ("2026-12-20", True)


# Which block is the memory -----------------------------------------------------------------------


@pytest.mark.parametrize("restarts", [False, True])
@pytest.mark.parametrize("where", ["obiettivi.md", "archivio/gusti.md"])
def test_an_old_editor_does_not_bring_back_a_block_that_was_moved(
    world: World, where: str, restarts: bool
) -> None:
    """Also when what was moved was corrected since: the block it has is of before the move, in the
    file it was moved out of, and nobody pasted it there."""
    identifier = world.remember(*SIX)[HERS].id
    editor, block = world.text(), _block(world, HERS)
    world.take_away(HERS)
    if where.startswith("archivio"):
        world.save(block, where)
    else:
        world.add(block.rstrip(), where)
    world.look()
    world.change(HERS, NOW, where)
    world.look()
    world.save(f"{editor}\n- Una riga in più.\n")
    if restarts:
        world.restart()
    for _ in range(2):
        assert set(world.used()) == {
            *SIX[:-1],
            "Una riga in più.",
            *(() if where.startswith("archivio") else (NOW,)),
        }
        assert HERS not in world.text()
        assert NOW in world.text(where)
        assert world.book.overview(NOON).strange == ()
    there = world.folder / where
    there.rename(world.folder.parent / "via")
    world.look()
    assert not {HERS, NOW} & set(world.used())
    (world.folder.parent / "via").rename(there)
    kept = world.archived() if where.startswith("archivio") else world.used()
    assert kept[NOW].id == identifier
    assert kept[NOW].delicate


@pytest.mark.parametrize("editor", ["opened after", "without its first line"])
def test_a_block_that_goes_back_where_it_was_is_not_an_old_one(world: World, editor: str) -> None:
    """Moved, and moved back from an editor that had the file open since: the block it has was
    pasted there now. Pasted first and cut after, it is where the person put it."""
    memories = world.remember(*SIX)
    block = _block(world, HERS)
    world.take_away(HERS)
    world.add(block.rstrip(), "obiettivi.md")
    world.look()
    text = world.text()
    world.remember("Una riga in più.")
    if editor == "without its first line":
        text = text.split("\n", 1)[1]
    world.save(f"{text}\n{block}")
    world.look()
    assert HERS in world.text()
    world.take_away(HERS, name="obiettivi.md")
    assert world.used()[HERS] == memories[HERS]
    world.later(seconds=2 * WAIT.total_seconds())
    assert HERS in world.used()


@pytest.mark.parametrize("restarts", [False, True])
def test_a_copy_with_the_phrase_of_before_does_not_become_the_memory(
    world: World, restarts: bool
) -> None:
    """The person pasted an old copy in another file, and ELA showed it. When the file of the right
    one cannot be read for a moment nobody has written that phrase again."""
    identifier = world.remember(HERS, *SIX[:-1])[HERS].id
    block = _block(world, HERS)
    world.change(HERS, NOW)
    world.look()
    world.add(block.rstrip(), "obiettivi.md")
    assert set(world.used()) == {NOW, *SIX[:-1]}
    (world.folder / GUSTI).rename(world.folder.parent / "via")
    if restarts:
        world.restart()
    assert set(world.used()) == (set() if restarts else {NOW})
    if restarts:
        (shown,) = world.book.overview(NOON).strange
        assert shown.file == "obiettivi.md"
    (world.folder.parent / "via").rename(world.folder / GUSTI)
    used = world.used()
    assert set(used) == {NOW, *SIX[:-1]}
    assert used[NOW].id == identifier
    assert used[NOW].delicate


def test_a_fall_between_the_archive_and_the_file_leaves_one_block(world: World) -> None:
    world.add(A_FLIGHT)
    world.remember(HERS)
    before = world.text()
    state = (world.folder / ".stato.json").read_bytes()
    world.clock.advance(timedelta(days=1))
    world.look()
    world.save(before)  # as it was: the archive is written first, and ELA fell there
    (world.folder / ".stato.json").write_bytes(state)
    world.restart()
    assert set(world.used()) == {HERS}
    assert set(world.archived()) == {FLIGHT}
    assert FLIGHT not in world.text()
    assert world.book.overview(world.clock.now()).strange == ()


def test_on_its_last_day_the_block_in_the_archive_is_the_copy(world: World) -> None:
    world.add(A_FLIGHT)
    world.look()
    world.save(f"{A_FLIGHT}\n", f"archivio/{GUSTI}")
    assert set(world.used()) == {FLIGHT}
    assert world.archived() == {}
    (shown,) = world.book.overview(NOON).strange
    assert shown.file == f"archivio/{GUSTI}"


def test_a_copy_of_a_read_one_with_another_phrase_stays_read(world: World) -> None:
    """With ELA off, which has not the words of the first any more."""
    world.add(READ)
    world.look()
    other = READ.replace("9:40", "10:40").split("\n")
    world.add("\n".join((other[0], other[2])))
    world.restart()
    used = world.used()
    assert set(used) == {FLIGHT, "Il volo parte alle 10:40."}
    assert {one.source for one in used.values()} == {Source.READ}
    assert len({one.id for one in used.values()}) == 2


def test_the_same_phrase_in_two_files_is_the_memory_of_each(world: World) -> None:
    here = world.remember(HERS)[HERS].id
    world.save(f"- {HERS}\n", "obiettivi.md")
    world.look()
    where = {one.file: one.memory.id for one in world.book.in_use()}
    assert where[GUSTI] == here
    for name in ("obiettivi.md", GUSTI):
        world.save(f"{world.text(name).split(chr(10))[0]}\n\n- {HERS}\n", name)
    world.look()
    assert {one.file: one.memory.id for one in world.book.in_use()} == where


class Repeats(FakeIdGenerator):
    """The same one ten times, and then the others."""

    ten: tuple[UUID, ...] = (UUID(int=7),) * 10

    def new_uuid(self) -> UUID:
        if not self.ten:
            return super().new_uuid()
        given, *rest = self.ten
        self.ten = tuple(rest)
        return given


def test_two_lines_never_have_the_same_id(tmp_path: Path) -> None:
    """Whatever the generator gives: two that are born together, and one that comes with its own."""
    world = World(tmp_path)
    world.book._ids = Repeats()
    world.add(f"- {HERS}\n\n- {SIX[0]}")
    ids = {one.id for one in world.used().values()}
    assert len(ids) == 2
    other = World(tmp_path / "other")
    other.book._ids = Repeats()
    first = new_id(Repeats(), lambda _: False, 8)
    assert first in ids
    other.add(f"- {HERS}\n\n- {SIX[0]}\n  {first}")
    used = other.used()
    assert used[SIX[0]].id == first != used[HERS].id


def test_a_block_with_only_its_id_beside_the_one_in_the_archive_is_said(world: World) -> None:
    world.add(A_FLIGHT)
    world.look()
    world.clock.advance(timedelta(days=1))
    world.look()
    world.add(f"- {FLIGHT}\n  b3x8q1zd")
    assert set(world.archived()) == {FLIGHT}
    assert world.used() == {}
    assert [one.file for one in world.book.overview(world.clock.now()).strange] == [GUSTI]


# What is not there -------------------------------------------------------------------------------


def test_a_block_ela_does_not_understand_any_more_is_not_missing(world: World) -> None:
    """The person adds a line under it: it is there, it is shown, and it is not forgotten."""
    memories = world.remember(*SIX)
    block = _block(world, SIX[1])
    world.save(world.text().replace(block, f"{block}\n  una riga in più"))
    assert set(world.used()) == {*SIX} - {SIX[1]}
    seen = world.book.overview(NOON)
    assert (len(seen.strange), seen.absent) == (1, ())
    world.later(seconds=2 * WAIT.total_seconds())
    assert not world.book.forgotten(memories[SIX[1]].id)
    world.change("\n  una riga in più", "")
    assert world.used() == memories


def test_what_was_put_back_is_not_taken_away_by_an_editor_opened_before(world: World) -> None:
    """The person took a block away, and then wanted it back: the editor in which they had taken it
    away saves once more."""
    memories = world.remember(*SIX)
    world.take_away(SIX[0])
    world.look()
    editor = world.text()
    (absent,) = world.book.overview(NOON).absent
    world.book.put_back([absent.id], NOON)
    assert world.used() == memories
    world.save(f"{editor}\n- Una riga in più.\n")
    assert set(world.used()) == {*SIX, "Una riga in più."}
    assert world.book.overview(NOON).absent == ()


@pytest.mark.parametrize("there", ["nothing", "another file"])
def test_only_what_is_asked_goes_back_in_a_file_that_is_gone(world: World, there: str) -> None:
    memories = world.remember(*SIX)
    (world.folder / GUSTI).unlink()
    world.look()
    if there == "another file":
        (world.folder / GUSTI).mkdir()
    world.book.put_back([memories[SIX[0]].id, memories[SIX[3]].id], NOON)
    assert world.used() == {one: memories[one] for one in (SIX[0], SIX[3])}
    (file,) = {one.file for one in world.book.in_use()}
    assert (file == GUSTI) is (there == "nothing")
    assert sum(one in world.text(file) for one in SIX) == 2
    assert {one.phrase for one in world.book.overview(NOON).absent} == {
        *SIX[1:3],
        *SIX[4:],
    }


def test_half_of_what_is_left_asks_too(world: World) -> None:
    """Two of six, and then two of the four that are still there."""
    world.remember(*SIX)
    world.take_away(*SIX[:2])
    world.look()
    world.take_away(*SIX[2:4])
    world.look()
    asks = {one.phrase: one.asks for one in world.book.overview(NOON).absent}
    assert asks == {SIX[0]: False, SIX[1]: False, SIX[2]: True, SIX[3]: True}


def test_three_of_seven_are_less_than_half(world: World) -> None:
    seven = (*SIX, "Vive a Milano.")
    world.remember(*seven)
    world.take_away(*seven[:3])
    world.look()
    assert [one.asks for one in world.book.overview(NOON).absent] == [False] * 3


@pytest.mark.parametrize(
    ("of", "gone", "asks"),
    [(1, 1, False), (2, 1, False), (2, 2, True), (4, 2, True), (5, 2, False)],
)
def test_half_a_file_counts_from_two_blocks_taken_together(
    world: World, of: int, gone: int, asks: bool
) -> None:
    """One block is a gesture, also where it was the only one of its file: at the beginning every
    topic is small, and the question would come nearly every time."""
    memories = world.remember(*SIX[:of])
    world.take_away(*SIX[:gone])
    world.look()
    absent = world.book.overview(NOON).absent
    assert [(one.asks, one.forgets_at is None) for one in absent] == [(asks, asks)] * gone
    world.later(seconds=WAIT.total_seconds())
    done = [world.book.forgotten(memories[one].id) for one in SIX[:gone]]
    assert done == [not asks] * gone


# Names -------------------------------------------------------------------------------------------


def test_the_first_line_a_person_takes_away_comes_back_with_its_name(world: World) -> None:
    world.save(f"# I miei viaggi\n\n- {HERS}\n", "viaggi.md")
    world.look()
    world.save(world.text("viaggi.md").split("\n", 1)[1], "viaggi.md")
    world.look()
    assert world.text("viaggi.md").startswith("# I miei viaggi · ")


def test_a_title_with_a_line_under_it_is_not_the_name(world: World) -> None:
    """Two lines together: whose name it is, ELA does not say, and nothing of them goes away."""
    world.save(f"# Viaggi\nattaccata\n\n- {HERS}\n", "estate.md")
    world.look()
    assert world.text("estate.md").startswith("# estate · ")
    assert "\n# Viaggi\nattaccata\n\n- " in world.text("estate.md")


def test_a_title_becomes_the_first_line_and_the_rest_stays(world: World) -> None:
    world.save(f"# Viaggi\n\n- {HERS}\n", "estate.md")
    world.look()
    first, empty, phrase, *_ = world.text("estate.md").split("\n")
    assert (first.rsplit(" · ", 2)[0], empty, phrase) == ("# Viaggi", "", f"- {HERS}")


# The book ----------------------------------------------------------------------------------------


def test_every_reading_sees_what_was_saved_just_now(world: World) -> None:
    """Whichever it is, and nobody has to look first."""
    memories = world.remember(HERS, SIX[0])
    book, topic = world.book, next(one for one in world.book.in_use()).topic
    world.add(f"- {SIX[1]}")
    assert book.overview(NOON).total == 3
    world.add(f"- {SIX[2]}")
    assert len(book.topic(topic, NOON)[1]) == 4
    world.change(HERS, "Adora il coriandolo.")
    assert book.one(memories[HERS].id, NOON).memory.phrase == "Adora il coriandolo."
    world.change("Adora il coriandolo.", "Mangia il coriandolo.")
    book.correct(memories[HERS].id, "Tollera il coriandolo.", NOON)
    world.add(f"- {SIX[3]}\n  k7m2p4xa")
    book.forget(["k7m2p4xa"], NOON)
    assert SIX[3] not in world.text()
    world.take_away(SIX[0])
    book.put_back([memories[SIX[0]].id], NOON)
    assert set(world.used()) == {"Tollera il coriandolo.", *SIX[:3]}


def test_a_topic_has_its_own_and_no_other(world: World) -> None:
    world.remember(HERS)
    world.remember(SIX[0], name="obiettivi.md")
    topics = {one.file: one.id for one in world.book.overview(NOON).topics}
    topic, items = world.book.topic(topics["obiettivi.md"], NOON)
    assert (topic.file, [one.memory.phrase for one in items]) == ("obiettivi.md", [SIX[0]])
    with pytest.raises(MemoryRefused) as refused:
        world.book.topic("zz99", NOON)
    assert refused.value.code is Refusal.UNKNOWN


def test_a_gesture_is_for_what_the_person_read(world: World) -> None:
    memory = world.remember(HERS, SIX[0])[HERS]
    world.change(HERS, "Adora il coriandolo.")
    for gesture in (
        lambda: world.book.correct(memory.id, "Mangia il coriandolo.", NOON, seen=seen_of(memory)),
        lambda: world.book.forget([memory.id], NOON, seen=seen_of(memory)),
    ):
        with pytest.raises(MemoryRefused) as refused:
            gesture()
        assert refused.value.code is Refusal.CHANGED
    now = world.used()["Adora il coriandolo."]
    world.book.correct(memory.id, "Mangia il coriandolo.", NOON, seen=seen_of(now))
    now = world.used()["Mangia il coriandolo."]
    world.book.forget([memory.id], NOON, seen=seen_of(now))
    assert set(world.used()) == {SIX[0]}


@pytest.mark.parametrize(
    ("phrase", "why"),
    [
        ("La password del wifi è Girasole_77.", Refusal.KEPT_OUT),  # pragma: allowlist secret
        ("due\nrighe", Refusal.NOT_A_PHRASE),
        ("   ", Refusal.NOT_A_PHRASE),
    ],
)
def test_a_correction_that_cannot_be_a_memory_is_refused(
    world: World, phrase: str, why: Refusal
) -> None:
    identifier = world.remember(HERS)[HERS].id
    with pytest.raises(MemoryRefused) as refused:
        world.book.correct(identifier, phrase, NOON)
    assert refused.value.code is why
    assert set(world.used()) == {HERS}


def test_a_correction_from_the_view_is_not_from_the_files(world: World) -> None:
    identifier = world.remember(HERS, SIX[0])[HERS].id
    assert world.book.overview(NOON).by_file == 2
    world.book.correct(identifier, "Adora il coriandolo.", NOON)
    assert world.book.overview(NOON).by_file == 1
    world.restart()
    assert world.book.overview(NOON).by_file == 1
    world.change("Adora il coriandolo.", HERS)
    assert world.book.overview(NOON).by_file == 2


def test_a_week_is_what_new_means(world: World) -> None:
    world.remember(HERS)
    for days, fresh in ((6, 1), (1, 0)):
        world.clock.advance(timedelta(days=days))
        assert world.book.overview(world.clock.now()).fresh == fresh


def test_what_is_shown_of_a_search_has_an_end_and_says_how_many_are_left_out(world: World) -> None:
    """The archive that was asked for has a place of its own: what is in use does not take it."""
    many = [f"Il giardino numero {one}." for one in range(25)]
    before = "detto da te il 2026-12-20 · fino al 2026-12-21 · lo so"
    world.save("".join(f"- {one}\n\n" for one in many))
    world.add("\n".join(f"- Il giardino di prima {one}.\n  {before}\n" for one in range(23)))
    used = world.used()
    assert (len(used), len(world.archived())) == (25, 23)
    for archive, shown, more in ((False, [20, 0], (5, 0)), (True, [20, 20], (5, 3))):
        found = world.book.search("giardino", archive=archive)
        there = [one.archived for one in found.items]
        assert ([there.count(False), there.count(True)], there) == (shown, sorted(there))
        assert (found.more, found.more_archived) == more
    one = world.book.one(used[many[0]].id, NOON)
    there = [one.archived for one in one.others.items]
    assert [there.count(False), there.count(True)] == [8, 8]
    assert (one.others.more, one.others.more_archived) == (25 - 1 - 8, 23 - 8)
    assert one.item not in one.others.items


def test_a_search_that_shows_everything_leaves_nothing_out(world: World) -> None:
    world.remember(HERS)
    found = world.book.search("coriandolo", archive=True)
    assert (len(found.items), found.more, found.more_archived) == (1, 0, 0)


def test_the_others_with_its_words_are_the_archive_s_too(world: World) -> None:
    world.add("- Il giardino di prima.\n  detto da te il 2026-12-20 · fino al 2026-12-21 · lo so")
    identifier = world.remember("Il giardino di adesso.")["Il giardino di adesso."].id
    others = world.book.one(identifier, NOON).others.items
    assert [one.memory.phrase for one in others] == ["Il giardino di prima."]


def test_a_file_that_came_out_is_not_looked_at_before_its_time(world: World) -> None:
    world.remember(HERS)
    due = world.book.next_due()
    assert due == NOON + OUT_FOR == world.book.last_look_due()
    world.book.tend(NOON)
    assert world.book.next_due() == due
