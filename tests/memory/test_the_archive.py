"""What ends goes to the archive, and is found when it is asked for (M15.4 §1; criterion 14)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ela.memory import OUT_FOR
from tests.memory.support import GUSTI, World

FLIGHT = "Il volo per Lisbona parte alle 9:40."
A_FLIGHT = (
    f"- {FLIGHT}\n  detto da te il 2026-12-20 · fino al 2026-12-29 · lo so\n"
    "  trovalo con: aereo · b3x8q1zd"
)


@pytest.fixture
def world(tmp_path: Path) -> World:
    world = World(tmp_path)
    world.add(A_FLIGHT)
    world.look()
    return world


def test_it_is_used_until_its_day_and_not_from_the_day_after(world: World) -> None:
    world.clock.advance(_days(1))
    assert FLIGHT in world.used()
    world.clock.advance(_days(1))
    assert world.used() == {}
    assert set(world.archived()) == {FLIGHT}
    assert FLIGHT not in world.text()
    head, block = world.text(f"archivio/{GUSTI}").split("\n\n")
    assert head.startswith("# Gusti e ciò che non sopporti · ")
    assert head.endswith(" · 1")
    assert block.startswith(f"- {FLIGHT}\n")


def test_the_day_is_enough_nobody_has_to_touch_the_file(world: World) -> None:
    before = world.version()
    world.clock.advance(_days(2))
    assert world.used() == {}
    assert world.version() > before


def test_it_is_found_only_when_the_archive_is_asked(world: World) -> None:
    world.clock.advance(_days(5))
    world.look()
    assert world.book.search("aereo", archive=False).items == ()
    found = world.book.search("aereo", archive=True).items
    assert [one.memory.phrase for one in found] == [FLIGHT]
    world.restart()
    found = world.book.search("aereo", archive=True).items
    assert [one.memory.phrase for one in found] == [FLIGHT]


def test_a_new_day_by_hand_brings_it_back(world: World) -> None:
    """The person takes the block out of the archive and gives it another day."""
    world.clock.advance(_days(5))
    world.look()
    block = next(one for one in world.text(f"archivio/{GUSTI}").split("\n\n") if FLIGHT in one)
    world.save("", f"archivio/{GUSTI}")
    world.add(block.replace("2026-12-29", "2027-12-29"))
    assert set(world.used()) == {FLIGHT}
    assert world.archived() == {}


def test_a_new_day_from_an_editor_of_before_is_not_taken_away(world: World) -> None:
    """The block went to the archive under the eyes of who was changing its day: ELA uses the one it
    moved, and shows the other. Whoever wrote that day finds it, and finds why it does not count."""
    editor = world.text()
    world.clock.advance(_days(5))
    world.look()
    world.save(editor.replace("2026-12-29", "2027-12-29"))
    for _ in range(3):
        world.look()
        world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding(["2027-12-29"]) == [GUSTI]
    (shown,) = world.book.overview(world.clock.now()).strange
    assert (shown.file, shown.why) == (
        GUSTI,
        f"è già in archivio/{GUSTI}, fra gli scaduti: per usare questo toglilo da lì",
    )
    assert world.used() == {}
    world.save("", f"archivio/{GUSTI}")  # and the person says which of the two
    assert set(world.used()) == {FLIGHT}


def test_a_fall_between_the_two_files_leaves_one(world: World) -> None:
    """The archive is written first: a block that is in both is the one that was going there."""
    whole = world.text()
    world.clock.advance(_days(2))
    world.look()
    world.clock.advance(OUT_FOR)
    world.book.tend(world.clock.now())
    world.save(whole)
    world.restart()
    assert world.used() == {}
    assert set(world.archived()) == {FLIGHT}
    assert FLIGHT not in world.text()


def test_an_archived_one_is_forgotten_like_the_others(world: World) -> None:
    world.clock.advance(_days(2))
    world.look()
    world.book.forget(["b3x8q1zd"], world.clock.now())
    world.later(seconds=OUT_FOR.total_seconds())
    assert world.holding(["Lisbona", "aereo"]) == []
    assert world.archived() == {}


@pytest.mark.parametrize("end", ["", "\n", "\n\n\n"])
def test_two_that_end_on_different_days_are_in_the_same_archive(world: World, end: str) -> None:
    """And what the person wrote in it stays, the last line without its end too."""
    later = "Il treno per Torino parte alle 7."
    world.add(
        A_FLIGHT.replace(FLIGHT, later).replace("2026-12-29", "2027-01-05").replace("b3x", "k7w")
    )
    world.clock.advance(_days(2))
    world.look()
    world.save(world.text(f"archivio/{GUSTI}") + f"\n> una nota mia{end}", f"archivio/{GUSTI}")
    world.clock.advance(_days(9))
    assert world.used() == {}
    assert set(world.archived()) == {FLIGHT, later}
    assert f"\n> una nota mia{end if len(end) > 1 else chr(10) * 2}- {later}\n" in world.text(
        f"archivio/{GUSTI}"
    )


def test_an_archive_ela_cannot_read_takes_nothing_in(world: World) -> None:
    """What is over is not used all the same, and stays where it is."""
    (world.folder / "archivio" / GUSTI).write_bytes(b"\xff\xfe")
    world.clock.advance(_days(2))
    assert world.used() == {}
    assert world.archived() == {}
    assert FLIGHT in world.text()
    assert world.book.overview(world.clock.now()).absent == ()
    (world.folder / "archivio" / GUSTI).unlink()
    assert set(world.archived()) == {FLIGHT}


@pytest.mark.parametrize("taken", ["a folder", "not a text"])
def test_an_archive_that_cannot_be_written_is_said_and_nothing_is_lost(
    world: World, taken: str
) -> None:
    """What is over is not used and stays where it is, the view says it, and the rest works."""
    place = world.folder / "archivio" / GUSTI
    if taken == "a folder":
        place.mkdir()
    else:
        place.write_bytes(b"\xff")
    world.clock.advance(_days(2))
    assert FLIGHT not in world.used()
    assert FLIGHT in world.text()
    assert "Un'altra." in world.remember("Un'altra.")
    strange = world.book.overview(world.clock.now()).strange
    assert (GUSTI, True) in [(one.file, "archivio" in one.why) for one in strange]
    if taken == "a folder":
        place.rmdir()
    else:
        place.unlink()
    world.add("- E un'altra.")
    assert set(world.archived()) == {FLIGHT}


def _days(how_many: int):  # type: ignore[no-untyped-def]
    from datetime import timedelta

    return timedelta(days=how_many)
