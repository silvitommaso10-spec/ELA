"""What the person says becomes a memory in their files (M15.4, criterion 2; ADR 0088 §3, §8).

A model answers what the test tells it to; the files, the exchange and the state are real.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest

from ela.memory import OUT_FOR, MemoryRefused, Presence, Refusal, Source, Sure, Use
from ela.memory.hand import MOST_ALWAYS, ROLES
from ela.memory.learning import TOPICS_SAID, Fell
from ela.memory.sources import MOST_WAITING
from ela.memory.state import MEMORY_ID, new_id
from ela.testing.fakes import FakeIdGenerator
from tests.memory.support import GUSTI, NOON, World, proposed
from tests.memory.test_nothing_of_the_person_s_is_lost import CannotNow
from tests.memory.test_the_exchange import Hand, Interrupted

SAID = "Ciao! Da un po' non sopporto più il coriandolo, e il martedì ho ceramica."
TASTE = proposed("Non sopporta il coriandolo.", "non sopporto più il coriandolo")
CLASS = proposed("Il martedì ha ceramica.", "il martedì ho ceramica", topic="Le giornate")
OTHER = proposed("Ha un gatto di nome Mirto.", "un gatto", topic="altro")
BLOCK = (
    "- Non sopporta il coriandolo.\n"
    "  detto da te il 2026-12-28: «non sopporto più il coriandolo» · finché non cambia · lo so\n"
    "  trovalo con: cena, erba · riempie «cibo» · "
)


def test_it_is_written_in_the_file_of_its_topic_with_where_it_comes_from(tmp_path: Path) -> None:
    world = World(tmp_path)
    source = world.says(SAID)
    found = world.learns(source, TASTE | {"fills": "cibo", "words": ["cena", "erba"]})
    assert found is not None
    (identifier,) = found.born
    assert (found.fallen, found.unlisted) == ((), 0)
    assert world.text().endswith(f"\n{BLOCK}{identifier}\n")
    memory = world.used()["Non sopporta il coriandolo."]
    assert (memory.id, memory.source, memory.sure) == (identifier, Source.SAID, Sure.KNOWN)
    assert memory.use == Use(("cena", "erba"), "cibo")
    above = world.book.overview(NOON)
    assert (above.total, above.fresh, above.by_file, above.waiting) == (1, 1, 0, 0)
    for _ in range(2):  # and after a start it is the same memory, from the same source
        known = world.book.held().state.known[identifier]
        assert (known.source, known.by_file, known.unquoted) == (source, False, False)
        before = world.text()
        world.later(seconds=OUT_FOR.total_seconds())
        assert world.text() == before
        world.restart()
        assert world.used()["Non sopporta il coriandolo."] == memory


def test_its_day_is_the_one_they_said_it(tmp_path: Path) -> None:
    """And not the one ELA learned it: with the month full there are days between."""
    world = World(tmp_path)
    source = world.says(SAID)
    world.clock.advance(timedelta(days=3))
    world.learns(source, TASTE)
    (item,) = world.book.in_use()
    assert (item.memory.day, item.born) == (NOON.date(), NOON.date() + timedelta(days=3))


def test_an_answer_goes_in_as_many_files_as_it_has_topics(tmp_path: Path) -> None:
    """And who falls does not take the others with it."""
    world = World(tmp_path)
    wrong = proposed("Odia il mare.", "odio il mare")
    found = world.learns(world.says(SAID), TASTE, wrong, CLASS | {"fills": "cibo"})
    assert found is not None and len(found.born) == 2
    assert (found.fallen, found.unlisted) == ((Fell.QUOTE,), 1)
    where = {one.memory.phrase: one.file for one in world.book.in_use()}
    assert where == {TASTE["phrase"]: GUSTI, CLASS["phrase"]: "giornate.md"}
    assert world.book.overview(NOON).lost == 0


def test_what_is_of_no_topic_goes_in_one_that_appears_then(tmp_path: Path) -> None:
    world = World(tmp_path)
    assert not (world.folder / "altro.md").exists()
    said = "Ho un gatto, e una bici."
    world.learns(world.says(said), OTHER)
    first = world.text("altro.md").split("\n", 1)[0]
    assert first.startswith("# Altro · ") and first.endswith(" · 1"), "its first version"
    world.learns(world.says(said), proposed("Ha una bici.", "una bici", topic="altro"))
    assert {one.file for one in world.book.in_use()} == {"altro.md"}
    assert world.book.overview(NOON).total == 2


def test_every_topic_it_is_told_has_its_file(tmp_path: Path) -> None:
    world = World(tmp_path)
    given = [proposed(f"Una cosa, la {n}.", "Ciao", topic=one) for n, one in enumerate(TOPICS_SAID)]
    world.learns(world.says(SAID), *given)
    where = {one.memory.phrase: one.file for one in world.book.in_use()}
    assert [where[f"Una cosa, la {n}."] for n in range(len(ROLES))] == [*ROLES]


def test_a_topic_the_person_has_renamed_is_still_the_one(tmp_path: Path) -> None:
    world = World(tmp_path)
    text = world.text().replace("# Gusti e ciò che non sopporti · ", "# A tavola · ")
    world.save(text, "a-tavola.md")
    (world.folder / GUSTI).unlink()
    world.look()
    world.learns(world.says(SAID), TASTE)
    (item,) = world.book.in_use()
    assert (item.file, item.name) == ("a-tavola.md", "A tavola")
    assert not (world.folder / GUSTI).exists()


def test_a_file_that_is_not_there_is_made_again_without_its_notes(tmp_path: Path) -> None:
    """Who threw it away threw the notes too."""
    world = World(tmp_path)
    world.add("Una nota mia\n- Odia il finocchio.")
    world.look()
    world.book.forget([world.used()["Odia il finocchio."].id], NOON)
    assert "\nUna nota mia\n" in world.text()
    (world.folder / GUSTI).unlink()
    world.look()
    world.learns(world.says(SAID), TASTE)
    (item,) = world.book.in_use()
    assert (item.file, item.name) == (GUSTI, ROLES[GUSTI])
    assert "nota" not in world.text()


NOT_TEXT = b"\xff\xfe\x00 di un altro programma"


def test_where_its_file_cannot_be_read_it_goes_in_the_last(tmp_path: Path) -> None:
    world = World(tmp_path)
    (world.folder / GUSTI).write_bytes(NOT_TEXT)
    found = world.learns(world.says(SAID), TASTE)
    assert found is not None and len(found.born) == 1
    (item,) = world.book.in_use()
    assert item.file == "altro.md"
    (world.folder / "altro.md").write_bytes(NOT_TEXT)
    world.look()
    source = world.says(SAID)
    found = world.learns(source, TASTE | {"phrase": "Non vuole coriandolo."}, CLASS)
    assert found is not None and len(found.born) == 1, "the other has its place"
    assert found.fallen == (Fell.PLACE,)
    assert (world.folder / GUSTI).read_bytes() == NOT_TEXT
    assert world.book.overview(NOON).waiting == 0


def test_a_name_that_is_taken_is_not_written_over(tmp_path: Path) -> None:
    world = World(tmp_path)
    (world.folder / "altro.md").mkdir()
    for phrase in ("Ha un gatto.", "Ha un gatto vecchio."):
        world.learns(world.says("un gatto"), OTHER | {"phrase": phrase})
    (file,) = {one.file for one in world.book.in_use()}
    assert file.startswith("argomento-")
    assert {one.name for one in world.book.in_use()} == {"Altro"}


def test_ela_puts_always_in_front_of_it_eight_and_no_more(tmp_path: Path) -> None:
    world = World(tmp_path)
    given = [TASTE | {"phrase": f"La cosa {n}.", "always": True} for n in range(MOST_ALWAYS + 2)]
    world.learns(world.says(SAID), *given[:5])
    world.learns(world.says(SAID), *given[5:])
    always = [one.memory.phrase for one in world.book.in_use() if one.memory.use.always]
    assert always == [one["phrase"] for one in given[:MOST_ALWAYS]]
    (world.folder / GUSTI).write_text(
        world.text().replace("trovalo con: · ", "").replace("sempre davanti · ", "", 1)
    )
    world.look()
    world.learns(world.says(SAID), given[-1] | {"phrase": "Ancora una."})
    assert world.used()["Ancora una."].use.always, "one was taken away: there is room"


def test_how_many_had_the_form_of_a_secret_is_counted_and_nothing_else(tmp_path: Path) -> None:
    world = World(tmp_path)
    said = "la password è Girasole_77"  # pragma: allowlist secret
    for total in (2, 4):
        secret = proposed("Ne ha una.", said)
        found = world.learns(world.says(f"Allora, {said}."), secret, secret)
        assert found is not None and found.fallen == (Fell.SECRET,) * 2
        world.restart()
        assert world.book.overview(NOON).kept_out == total
    assert world.holding(["Girasole"]) == []
    assert "Girasole" not in repr(world.book.held())


def test_one_that_is_over_already_is_in_the_archive(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.learns(world.says(SAID), TASTE | {"lasts": "2026-12-01"})
    assert world.used() == {}
    assert set(world.archived()) == {TASTE["phrase"]}


def test_an_answer_nobody_can_read_teaches_nothing_and_says_so(tmp_path: Path) -> None:
    world = World(tmp_path)
    before = world.text()
    for output, finish in (("Ecco!", "end_turn"), ('{"memories": []}', "max_tokens")):
        source = world.says(SAID)
        assert world.book.learn(source, output, finish, world.clock.now()) is None
        with pytest.raises(MemoryRefused) as refused:
            world.learns(source, TASTE)  # it was sent: it is not tried again
        assert refused.value.code is Refusal.NOT_WAITING
    above = world.book.overview(NOON)
    assert (above.waiting, above.lost, above.total) == (0, 2, 0)
    assert world.text() == before


def test_nothing_to_learn_is_learned_and_lost_is_something_else(tmp_path: Path) -> None:
    world = World(tmp_path)
    found = world.learns(world.says("Grazie!"))
    assert found is not None and (found.born, found.fallen) == ((), ())
    above = world.book.overview(NOON)
    assert (above.waiting, above.lost, above.kept_out) == (0, 0, 0)


def test_the_oldest_of_too_many_is_lost(tmp_path: Path) -> None:
    world = World(tmp_path)
    first, *others = [world.says(f"La cosa {n}.") for n in range(MOST_WAITING + 1)]
    above = world.book.overview(NOON)
    assert (above.waiting, above.lost) == (MOST_WAITING, 1)
    with pytest.raises(MemoryRefused) as refused:
        world.book.said(first, NOON)
    assert refused.value.code is Refusal.NOT_WAITING
    assert [world.book.said(one, NOON).text for one in others][0] == "La cosa 1."


def test_where_ela_cannot_write_it_hears_nothing_and_loses_what_it_had(tmp_path: Path) -> None:
    files: list[CannotNow] = []

    def through(inner: object) -> CannotNow:
        files.append(CannotNow(inner, Hand()))  # type: ignore[arg-type]
        files[-1].can = True
        return files[-1]

    world = World(tmp_path, through=through)
    source = world.says(SAID)
    world.look()
    files[-1].can = False
    world.book._refuses = Refusal.CANNOT_WRITE
    for refuses in (lambda: world.says(SAID), lambda: world.learns(source, TASTE)):
        with pytest.raises(MemoryRefused) as refused:
            refuses()
        assert refused.value.code is Refusal.CANNOT_WRITE
    above = world.book.overview(NOON)
    assert (above.waiting, above.lost, above.total) == (0, 1, 0)


class Repeats(FakeIdGenerator):
    """Gives ``again`` first, and then everything twice."""

    def __init__(self, again: UUID) -> None:
        super().__init__()
        self._left = [again]

    def new_uuid(self) -> UUID:
        if not self._left:
            self._left = [super().new_uuid()] * 2
        return self._left.pop()


@pytest.mark.parametrize("where", ["in a line that is stopped", "in a file ela does not read"])
def test_each_one_that_is_born_has_an_id_nobody_has(tmp_path: Path, where: str) -> None:
    """Neither the one beside it, nor what is written where ELA uses nothing of it: the person may
    put it right one day, and there would be two."""
    world = World(tmp_path)
    again = FakeIdGenerator().new_uuid()
    taken = new_id(Repeats(again), lambda _: False, MEMORY_ID)
    if where == "in a line that is stopped":
        world.add(f"- Il PIN della cantina è 4821.\n  detto da te il 2026-12-28\n  {taken}")
    else:
        (world.folder / "vecchio.txt").write_text(f"- Una riga.\n  {taken}\n", encoding="utf-8")
    assert world.used() == {} and taken not in world.book.held().state.known
    source = world.says(SAID)
    world.book._ids = Repeats(again)
    found = world.learns(source, TASTE, CLASS)
    assert found is not None
    assert len({*found.born, taken}) == 3


def test_what_there_is_of_it_is_said_by_its_id(tmp_path: Path) -> None:
    """For who checks what was written: as the files are now, and with no word of it."""
    world = World(tmp_path)
    found = world.learns(world.says(SAID), TASTE)
    assert found is not None
    (one,) = found.born

    def there() -> Presence:
        return world.book.presence(one, world.clock.now())

    assert world.book.presence("k7m2p4qd", world.clock.now()) is Presence.NEVER
    assert there() is Presence.THERE
    as_it_was = world.text()
    world.take_away(TASTE["phrase"])
    assert there() is Presence.THERE, "nothing is decided yet"
    world.save(as_it_was)
    world.change("finché non cambia", "fino al 2026-12-27")
    assert there() is Presence.OVER
    world.book.forget([one], world.clock.now())
    assert there() is Presence.TAKEN


def test_a_disk_that_had_no_room_is_asked_again_before_saying_no(tmp_path: Path) -> None:
    """Who says something, and who brings what a model answered."""
    world = World(tmp_path)
    world.book._refuses = Refusal.CANNOT_WRITE
    source = world.says(SAID)
    world.book._refuses = Refusal.CANNOT_WRITE
    found = world.learns(source, TASTE)
    assert found is not None and set(world.used()) == {TASTE["phrase"]}


def _moments(root: Path) -> int:
    """How many moments the birth of two memories in two files has."""
    hand = Hand()
    world = World(root, through=lambda files: Interrupted(files, hand))
    source = world.says(SAID)
    hand.arm(-1, lambda: None)
    hand.moment = -1
    world.learns(source, TASTE, CLASS)
    return hand.moment + 1


def test_a_line_saved_while_it_is_born_stays_and_it_is_born_once(tmp_path: Path) -> None:
    """At every moment of it, in the file of the first and in the one of the second."""
    for at in range(_moments(tmp_path / "count")):
        for name in (GUSTI, "giornate.md"):
            hand = Hand()
            world = World(
                tmp_path / f"{at}-{name}",
                through=lambda files, hand=hand: Interrupted(files, hand),  # type: ignore[misc]
            )
            source = world.says(SAID)
            editor = f"{world.text(name)}\n- Ama il mare.\n"
            hand.arm(at, lambda world=world, editor=editor, name=name: world.save(editor, name))  # type: ignore[misc]
            found = world.learns(source, TASTE, CLASS)
            hand.arm(-1, lambda: None)
            assert found is not None and len(found.born) == 2, (at, name)
            world.later(seconds=OUT_FOR.total_seconds())
            mine = {TASTE["phrase"], CLASS["phrase"]}
            assert set(world.used()) == {"Ama il mare.", *mine}, (at, name)
            sources = {one: known.source for one, known in world.book.held().state.known.items()}
            assert [sources[one] for one in found.born] == [source] * 2, (at, name)


class Fell_(BaseException):
    """ELA stops here."""


def test_a_fall_at_any_moment_leaves_a_whole_memory_or_none(tmp_path: Path) -> None:
    """Where it was written and ELA did not write down that it was, it comes back as one of the
    files: every word is there, and only the source is not known."""

    def falls() -> None:
        raise Fell_

    seen = set()
    for at in range(_moments(tmp_path / "count")):
        hand = Hand()
        world = World(
            tmp_path / str(at),
            through=lambda files, hand=hand: Interrupted(files, hand),  # type: ignore[misc]
        )
        source = world.says(SAID)
        hand.arm(at, falls)
        with pytest.raises(Fell_):
            world.learns(source, TASTE, CLASS)
        hand.arm(-1, lambda: None)
        world.restart()
        world.later(seconds=OUT_FOR.total_seconds())
        used = world.used()
        assert set(used) <= {TASTE["phrase"], CLASS["phrase"]}, at
        assert all(one.quote in SAID for one in used.values() if one.quote), at
        assert all(one.quote for one in used.values()), at
        known = world.book.held().state.known.values()
        seen.add((len(used), *sorted({one.source == source for one in known})))
        assert world.book.overview(NOON).waiting == 0, at
    assert seen == {(0,), (1, False), (2, False), (2, True)}
