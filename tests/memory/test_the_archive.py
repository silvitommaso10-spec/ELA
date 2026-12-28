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
    assert FLIGHT in world.text(f"archivio/{GUSTI}")


def test_the_day_is_enough_nobody_has_to_touch_the_file(world: World) -> None:
    before = world.version()
    world.clock.advance(_days(2))
    assert world.used() == {}
    assert world.version() > before


def test_it_is_found_only_when_the_archive_is_asked(world: World) -> None:
    world.clock.advance(_days(5))
    world.look()
    assert world.book.search("aereo", archive=False) == ()
    assert [one.memory.phrase for one in world.book.search("aereo", archive=True)] == [FLIGHT]
    world.restart()
    assert [one.memory.phrase for one in world.book.search("aereo", archive=True)] == [FLIGHT]


def test_a_new_day_by_hand_brings_it_back(world: World) -> None:
    """The person takes the block out of the archive and gives it another day."""
    world.clock.advance(_days(5))
    world.look()
    block = next(one for one in world.text(f"archivio/{GUSTI}").split("\n\n") if FLIGHT in one)
    world.save("", f"archivio/{GUSTI}")
    world.add(block.replace("2026-12-29", "2027-12-29"))
    assert set(world.used()) == {FLIGHT}
    assert world.archived() == {}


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


def _days(how_many: int):  # type: ignore[no-untyped-def]
    from datetime import timedelta

    return timedelta(days=how_many)
