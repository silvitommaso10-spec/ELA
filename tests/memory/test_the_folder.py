"""The folder of the memory: when it is born, whose it is, and what a start does without it (M15.4
§1, criterion 5; ADR 0087 §1).
"""

from __future__ import annotations

import json
import stat
from pathlib import Path

import pytest

from ela.infrastructure.machine import DiskMemoryFiles
from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import MemoryRefused, MemoryRoom, Refusal, Standing
from ela.testing.fakes import (
    FakeClock,
    FakeIdGenerator,
    FakeMemoryIdentity,
    FakeMemoryYesStore,
)
from tests.awaited import ended
from tests.machines import POSIX, needs
from tests.memory.support import NOON

TOPICS = {
    "chi-sei.md": "Chi sei",
    "giornate.md": "Le giornate",
    "lavoro-e-studio.md": "Lavoro e studio",
    "obiettivi.md": "Obiettivi",
    "persone-importanti.md": "Persone importanti",
    "gusti.md": "Gusti e ciò che non sopporti",
    "come-deve-comportarsi-ela.md": "Come deve comportarsi ELA",
}


class Rooms:
    """One database and one place for the folder, and as many starts of ELA as a test wants."""

    def __init__(self, root: Path) -> None:
        self.folder = root / "ela" / "memoria"
        self.identity = FakeMemoryIdentity()
        self.ids = FakeIdGenerator()
        self.clock = FakeClock(NOON)
        self.shown: list[Path] = []

    async def start(self, identity: FakeMemoryIdentity | None = None) -> MemoryRoom:
        async def show(folder: Path) -> bool:
            self.shown.append(folder)
            return True

        room = MemoryRoom(
            self.folder,
            DiskMemoryFiles(self.folder),
            identity or self.identity,
            FakeMemoryYesStore(),
            clock=self.clock,
            ids=self.ids,
            has_a_key=has_a_key,
            show=show,
        )
        await room.begin()
        return room


@pytest.fixture
def rooms(tmp_path: Path) -> Rooms:
    return Rooms(tmp_path)


async def test_a_start_makes_nothing(rooms: Rooms) -> None:
    room = await rooms.start()
    assert room.standing is Standing.NOT_YET
    assert await room.overview() is None
    assert not rooms.folder.exists()
    assert not rooms.folder.parent.exists()
    assert await rooms.identity.get() is None
    await room.close()
    assert not rooms.folder.exists()


async def test_the_first_gesture_makes_the_id_the_folder_and_the_seven_files(rooms: Rooms) -> None:
    room = await rooms.start()
    await room.open()
    assert room.standing is Standing.OPEN
    assert rooms.shown == [rooms.folder]
    known = await rooms.identity.get()
    assert known is not None
    assert known.folder_made
    assert {one.name for one in rooms.folder.iterdir()} == {*TOPICS, ".stato.json", "archivio"}
    for file, name in TOPICS.items():
        first = (rooms.folder / file).read_text(encoding="utf-8").split("\n", 1)[0]
        assert first.startswith(f"# {name} · ")
        assert first.endswith(" · 1")
    state = json.loads((rooms.folder / ".stato.json").read_text(encoding="utf-8"))
    assert state["ela"] == known.id
    await room.close()


@needs(POSIX)
async def test_nobody_else_on_the_machine_reads_it(rooms: Rooms) -> None:
    room = await rooms.start()
    await room.open()
    await room.close()
    modes = {
        one.name: stat.S_IMODE(one.stat().st_mode)
        for one in (rooms.folder, *rooms.folder.rglob("*"))
    }
    assert {mode for name, mode in modes.items() if name in {"memoria", "archivio"}} == {0o700}
    assert {mode for name, mode in modes.items() if name not in {"memoria", "archivio"}} == {0o600}


async def test_the_next_gesture_only_shows_it(rooms: Rooms) -> None:
    room = await rooms.start()
    await room.open()
    known = await rooms.identity.get()
    await room.open()
    await room.close()
    again = await rooms.start()
    assert again.standing is Standing.OPEN
    await again.open()
    assert rooms.shown == [rooms.folder] * 3
    assert await rooms.identity.get() == known
    await again.close()


async def test_a_folder_that_is_not_there_is_not_made_again_empty(rooms: Rooms) -> None:
    """The database has an id: a folder that is missing is a loss, and ELA says it and asks."""
    room = await rooms.start()
    await room.open()
    await room.close()
    rooms.folder.rename(rooms.folder.with_name("altrove"))
    again = await rooms.start()
    assert again.standing is Standing.GONE
    with pytest.raises(MemoryRefused) as refused:
        await again.open()
    assert refused.value.code is Refusal.FOLDER_GONE
    assert not rooms.folder.exists()
    # and it is whole again the moment it is back, without a restart
    rooms.folder.with_name("altrove").rename(rooms.folder)
    assert await again.overview() is not None
    assert again.standing is Standing.OPEN
    await again.close()


async def test_starting_again_is_a_gesture_and_the_folder_of_before_is_another_s(
    rooms: Rooms,
) -> None:
    room = await rooms.start()
    await room.open()
    first = await rooms.identity.get()
    old = rooms.folder.rename(rooms.folder.with_name("altrove"))
    await room.close()
    again = await rooms.start()
    await again.start_over()
    now = await rooms.identity.get()
    assert first is not None
    assert now is not None
    assert now.id != first.id
    assert again.standing is Standing.OPEN
    await again.close()
    rooms.folder.rename(rooms.folder.with_name("nuova"))
    old.rename(rooms.folder)
    assert (await rooms.start()).standing is Standing.ANOTHER_S


async def test_starting_again_over_a_memory_that_is_there_is_refused(rooms: Rooms) -> None:
    room = await rooms.start()
    await room.open()
    with pytest.raises(MemoryRefused):
        await room.start_over()
    await room.close()


async def test_the_folder_of_another_ela_is_not_opened(rooms: Rooms, tmp_path: Path) -> None:
    other = await rooms.start()
    await other.open()
    (rooms.folder / "gusti.md").write_text("Un segreto di un altro.\n", encoding="utf-8")
    await other.close()
    before = {one.name: one.read_bytes() for one in rooms.folder.iterdir() if one.is_file()}

    mine = await rooms.start(FakeMemoryIdentity())  # a database that never saw it
    assert mine.standing is Standing.ANOTHER_S
    with pytest.raises(MemoryRefused) as refused:
        await mine.open()
    assert refused.value.code is Refusal.ANOTHER_S_FOLDER
    assert await mine.overview() is None
    await mine.close()
    after = {one.name: one.read_bytes() for one in rooms.folder.iterdir() if one.is_file()}
    assert after == before


@pytest.mark.parametrize("state", [None, "", "{", "[]", '{"ela": 3}', '{"ela": "x", "files": 1}'])
async def test_a_state_that_cannot_be_read_closes_the_memory(
    rooms: Rooms, state: str | None
) -> None:
    """Without it nobody knows whose the folder is, nor what was forgotten."""
    room = await rooms.start()
    await room.open()
    await room.close()
    if state is None:
        (rooms.folder / ".stato.json").unlink()
    else:
        (rooms.folder / ".stato.json").write_text(state, encoding="utf-8")
    again = await rooms.start()
    assert again.standing is Standing.UNREADABLE
    assert await again.overview() is None
    with pytest.raises(MemoryRefused):
        await again.open()
    await again.close()


async def test_a_folder_with_something_of_the_person_s_is_not_taken(rooms: Rooms) -> None:
    rooms.folder.mkdir(parents=True)
    (rooms.folder / "tesi.txt").write_text("la mia tesi", encoding="utf-8")
    room = await rooms.start()
    with pytest.raises(MemoryRefused):
        await room.open()
    assert [one.name for one in rooms.folder.iterdir()] == ["tesi.txt"]
    assert await rooms.identity.get() is None
    await room.close()


async def test_a_birth_cut_by_a_fall_is_finished_at_the_next_gesture(rooms: Rooms) -> None:
    """The id is written first, with no folder yet: that is not a folder that got lost."""
    await rooms.identity.begin("11111111-1111-4111-8111-111111111111")
    rooms.folder.mkdir(parents=True)
    (rooms.folder / "gusti.md").write_text("# Gusti", encoding="utf-8")
    room = await rooms.start()
    assert room.standing is Standing.NOT_YET
    await room.open()
    assert room.standing is Standing.OPEN
    assert (rooms.folder / "obiettivi.md").exists()
    await room.close()


async def test_a_start_takes_up_what_was_left_to_do(rooms: Rooms) -> None:
    room = await rooms.start()
    await room.open()
    (rooms.folder / "gusti.md").write_text("Odia il coriandolo.\n", encoding="utf-8")
    seen = await room.overview()
    assert seen is not None
    assert seen.total == 1
    await room.close()  # which waits for the second look, and removes what had come out
    assert not [one for one in rooms.folder.iterdir() if one.name.startswith(".uscito")]


async def test_the_folder_that_cannot_be_reached_does_not_stop_a_start(rooms: Rooms) -> None:
    await rooms.identity.begin("11111111-1111-4111-8111-111111111111")
    await rooms.identity.made()
    rooms.folder.parent.write_text("a file where a folder should be", encoding="utf-8")
    room = await rooms.start()
    assert room.standing is Standing.GONE
    await room.close()


async def test_closing_twice_is_closing(rooms: Rooms) -> None:
    room = await rooms.start()
    await room.close()
    await room.close()
    await ended("nothing")
