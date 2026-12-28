"""Finding a memory, and not reading again a file nobody changed (M15.4 §7, §12; ADR 0087 §7)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path

import pytest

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
    found = world.book.search(PLANTED[at][2], archive=False)
    assert found[0].memory.phrase == PLANTED[at][0]


@pytest.mark.parametrize("asked", ["CORIANDOLO", "coriandoli", "  coriandolo?  "])
def test_a_word_is_found_in_another_form(world: World, asked: str) -> None:
    assert [one.memory.phrase for one in world.book.search(asked, archive=False)] == [PLANTED[0][0]]


@pytest.mark.parametrize("asked", ["", "   ", "il la di", "automobile"])
def test_nothing_is_found_for_nothing(world: World, asked: str) -> None:
    assert world.book.search(asked, archive=True) == ()


def test_the_search_follows_the_files(world: World) -> None:
    world.change("Non sopporta il coriandolo nei piatti.", "Adora il prezzemolo.")
    world.look()
    assert [one.memory.phrase for one in world.book.search("prezzemolo", archive=False)] == [
        "Adora il prezzemolo."
    ]
    assert world.book.search("coriandolo", archive=False) == ()


class Counted:
    """The folder, and how many times each file was read."""

    def __init__(self, files: MemoryFiles, reads: Counter[str]) -> None:
        self._files, self._reads = files, reads

    def read(self, name: str) -> bytes | None:
        self._reads[name] += 1
        return self._files.read(name)

    def look(self) -> Mapping[str, FileStamp] | None:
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
