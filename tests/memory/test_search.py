"""Finding a memory, and not reading again a file nobody changed (M15.4 §7, §12; ADR 0087 §7)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path

import pytest

from ela.memory.index import terms
from ela.ports import FileStamp, MemoryFiles
from tests.memory.support import GUSTI, NOON, World

PLANTED = (
    (
        "Non sopporta il coriandolo nei piatti.",
        "cena, ristorante, erba",
        "che cosa cucino per cena",
    ),
    ("La sorella si chiama Marta.", "famiglia, parenti", "chi ho in famiglia"),
    ("Lavora meglio la mattina presto.", "orario, concentrazione", "quando mi concentro di più"),
    ("Il cane si chiama Argo.", "animale, veterinario", "come si chiama il mio animale"),
)


@pytest.fixture
def world(tmp_path: Path) -> World:
    world = World(tmp_path)
    for at, (phrase, words, _) in enumerate(PLANTED):
        world.add(
            f"- {phrase}\n  detto da te il 2026-12-28 · per sempre · lo so\n"
            f"  trovalo con: {words} · m3m0r1a{at}"
        )
    world.look()
    return world


@pytest.mark.parametrize("at", range(len(PLANTED)))
def test_it_is_found_by_other_words(world: World, at: int) -> None:
    found = world.book.search(PLANTED[at][2], archive=False).items
    assert found[0].memory.phrase == PLANTED[at][0]


@pytest.mark.parametrize("asked", ["CORIANDOLO", "coriandoli", "  coriandolo?  "])
def test_a_word_is_found_in_another_form(world: World, asked: str) -> None:
    found = world.book.search(asked, archive=False).items
    assert [one.memory.phrase for one in found] == [PLANTED[0][0]]


@pytest.mark.parametrize("asked", ["", "   ", "il la di", "automobile"])
def test_nothing_is_found_for_nothing(world: World, asked: str) -> None:
    assert world.book.search(asked, archive=True).items == ()


def test_the_search_follows_the_files(world: World) -> None:
    world.change("Non sopporta il coriandolo nei piatti.", "Adora il prezzemolo.")
    world.look()
    assert [one.memory.phrase for one in world.book.search("prezzemolo", archive=False).items] == [
        "Adora il prezzemolo."
    ]
    assert world.book.search("coriandolo", archive=False).items == ()


def test_the_words_that_count(world: World) -> None:
    """One letter says nothing, two do; and a word of five has the root of its plural."""
    assert terms("La C in TV, e il tè") == ("tv", "te")
    assert terms("gatto gatti") == ("gatt", "gatt")


def test_one_that_goes_leaves_the_others_with_its_words(world: World) -> None:
    world.remember("Il coriandolo cresce sul balcone.")
    world.change("Non sopporta il coriandolo nei piatti.", "Adora il prezzemolo.")
    world.look()
    assert [one.memory.phrase for one in world.book.search("coriandolo", archive=False).items] == [
        "Il coriandolo cresce sul balcone."
    ]


def test_with_no_folder_nothing_is_found(world: World) -> None:
    world.folder.rename(world.folder.with_name("altrove"))
    world.look()
    assert world.book.search("coriandolo", archive=True).items == ()


class Counted:
    """The folder, how many times each file was read, and how many the folder was looked at."""

    looks = 0

    def __init__(self, files: MemoryFiles, reads: Counter[str]) -> None:
        self._files, self._reads = files, reads

    def read(self, name: str) -> bytes | None:
        self._reads[name] += 1
        return self._files.read(name)

    def look(self) -> Mapping[str, FileStamp] | None:
        self.looks += 1
        return self._files.look()

    def __getattr__(self, name: str) -> object:
        return getattr(self._files, name)


def test_a_file_nobody_changed_is_not_read_again(tmp_path: Path) -> None:
    """No threshold of time: what a use costs is the files it reads, and here they are counted."""
    reads: Counter[str] = Counter()
    world = World(tmp_path, through=lambda files: Counted(files, reads))  # type: ignore[arg-type, return-value]
    world.remember("Odia il coriandolo.")
    world.later(seconds=2)
    reads.clear()
    for _ in range(5):
        world.used()
        world.book.search("coriandolo", archive=True)
        world.book.overview(NOON)
    assert reads == {}
    world.add("- Ama il mare.", "obiettivi.md")
    world.used()
    assert {one for one in reads if one.endswith(".md") and not one.startswith(".")} == {
        "obiettivi.md"
    }
    assert GUSTI not in reads


def test_a_look_with_nothing_new_does_nothing(tmp_path: Path) -> None:
    """One look at the folder, and the accounts of before are the accounts."""
    world = World(tmp_path, through=lambda files: Counted(files, Counter()))  # type: ignore[arg-type, return-value]
    world.remember("Odia il coriandolo.")
    world.later(seconds=2)
    world.look()
    files, before = world.book._files, world.book.held().settled
    assert isinstance(files, Counted)
    files.looks = 0
    world.look()
    assert files.looks == 1
    assert world.book.held().settled is before
