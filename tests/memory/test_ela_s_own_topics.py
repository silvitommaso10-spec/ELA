"""Which file is each of ELA's own topics, whatever the person calls it (ADR 0088 §8).

ELA puts a new memory where it belongs: about tastes, in the file that was born ``gusti.md``. The
person may have renamed it, and the state remembers; "Altro" is not born with the others, and is a
file like them from the day it is there.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ela.memory.hand import FIXED, ROLES
from ela.memory.state import STATE, State
from tests.memory.support import GUSTI, NOON, World
from tests.memory.test_what_is_said_becomes_a_memory import SAID, TASTE


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def _roles(world: World) -> dict[str, str | None]:
    """The role of each file, as the state on the disk says it after a look."""
    world.look()
    topics = State.of((world.folder / STATE).read_bytes()).topics
    return {one.file: one.role for one in topics.values() if one.file not in FIXED or one.role}


OF_A_BIRTH = {one: one for one in FIXED}


def _but(without: str, **more: str | None) -> dict[str, str | None]:
    kept = {file: role for file, role in OF_A_BIRTH.items() if file != without}
    return kept | {f"{name}.md": role for name, role in more.items()}


def test_the_seven_are_born_with_theirs_and_the_eighth_is_not_there(world: World) -> None:
    assert _roles(world) == OF_A_BIRTH
    assert [*ROLES] == [*FIXED, "altro.md"] and len(FIXED) == 7
    assert not (world.folder / "altro.md").exists()


def test_a_topic_that_is_ela_s_says_so_and_one_of_the_person_s_does_not(world: World) -> None:
    (world.folder / "barche.md").write_text("# Barche\n\n- Ama la vela.\n", encoding="utf-8")
    world.look()
    topics = world.book.overview(NOON).topics
    assert {one.name for one in topics if one.fixed} == {*FIXED.values()}
    assert {one.name for one in topics if not one.fixed} == {"Barche"}


def test_a_file_the_person_renames_is_still_the_one_it_was(world: World) -> None:
    world.remember("Odia il finocchio.")
    (world.folder / GUSTI).rename(world.folder / "cibi.md")
    assert _roles(world) == _but(GUSTI, cibi=GUSTI)
    world.change("# Gusti e ciò che non sopporti", "# Cibi", "cibi.md")
    world.restart()
    assert _roles(world) == _but(GUSTI, cibi=GUSTI)


def test_another_file_with_the_name_of_before_does_not_take_its_place(world: World) -> None:
    """One file for each, and it is the one that was; the new one is a topic of the person's."""
    (world.folder / GUSTI).rename(world.folder / "cibi.md")
    assert _roles(world) == _but(GUSTI, cibi=GUSTI)
    (world.folder / GUSTI).write_text("- Odia il sedano.\n", encoding="utf-8")
    assert _roles(world) == _but(GUSTI, cibi=GUSTI)
    (world.folder / "cibi.md").unlink()
    assert _roles(world) == OF_A_BIRTH


def test_a_file_that_goes_away_and_comes_back_is_the_one_it_was(world: World) -> None:
    world.remember("Odia il finocchio.")
    world.change("# Gusti e ciò che non sopporti", "# Cibi")
    (world.folder / GUSTI).rename(world.folder / "cibi.md")
    world.look()
    (world.folder / "cibi.md").rename(world.folder.parent / "cibi.md")
    world.look()
    (world.folder.parent / "cibi.md").rename(world.folder / "cibi.md")
    assert _roles(world) == _but(GUSTI, cibi=GUSTI)


def test_while_ela_asks_about_a_file_what_it_learns_goes_elsewhere(world: World) -> None:
    """Who puts the file back has it back as it was: a file born in its place would be without the
    notes of the person, and the one of before is nowhere any more."""
    world.save(f"{world.text()}\nUna nota mia\n- Odia il finocchio.\n")
    world.look()
    (world.folder / GUSTI).unlink()
    absent = world.book.overview(NOON).absent
    found = world.learns(world.says(SAID), TASTE)
    assert found is not None and len(found.born) == 1
    assert TASTE["phrase"] in world.text("altro.md")
    assert not (world.folder / GUSTI).exists()
    world.book.put_back([one.id for one in absent], NOON)
    assert "\nUna nota mia\n" in world.text()
    assert set(world.used()) == {"Odia il finocchio.", TASTE["phrase"]}


def test_once_ela_asks_no_more_the_file_is_born_again(world: World) -> None:
    world.remember("Odia il finocchio.")
    (world.folder / GUSTI).unlink()
    world.book.forget([one.id for one in world.book.overview(NOON).absent], NOON)
    world.learns(world.says(SAID), TASTE)
    assert TASTE["phrase"] in world.text()
    assert _roles(world) == OF_A_BIRTH


def test_a_file_in_the_archive_is_none_of_them(world: World) -> None:
    """Nothing is born in the archive: the topic is free, and the next one with its name has it."""
    (world.folder / GUSTI).rename(world.folder / "archivio" / GUSTI)
    assert _roles(world) == {**_but(GUSTI), f"archivio/{GUSTI}": None}
    (world.folder / GUSTI).write_text("- Odia il sedano.\n", encoding="utf-8")
    assert _roles(world)[GUSTI] == GUSTI


def test_the_one_for_the_rest_is_the_person_s_where_they_made_it(world: World) -> None:
    (world.folder / "altro.md").write_text("- Ha due chiavi della cantina.\n", encoding="utf-8")
    assert _roles(world) == OF_A_BIRTH | {"altro.md": "altro.md"}
    assert world.text("altro.md").startswith("# Altro · ")


@pytest.mark.parametrize("named", ["Gusti e ciò che non sopporti", "Cibi"])
def test_a_state_of_the_first_block_says_it_by_the_first_line(world: World, named: str) -> None:
    """It remembers no role: where the file was renamed, what is left is the name of the topic; and
    where that was changed too nobody can tell, and the file is a topic of the person's."""
    world.change("# Gusti e ciò che non sopporti", f"# {named}")
    (world.folder / GUSTI).rename(world.folder / "cibi.md")
    world.look()
    written = json.loads((world.folder / STATE).read_bytes())
    del written["format"]
    for one in written["topics"].values():
        del one["role"]
    (world.folder / STATE).write_text(json.dumps(written), encoding="utf-8")
    world.restart()
    assert _roles(world) == _but(GUSTI, cibi=GUSTI if named != "Cibi" else None)
