"""A memory on a real folder, and a person who edits it (M15.4, ADR 0087).

The folder, the exchange of two files and the clock's steps are real or the test's: nothing here
reads the memory of whoever runs the suite. ``Person`` saves the way editors do — a new file beside
the old one and a rename, or the same file rewritten in place — and never through ELA.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

from ela.infrastructure.machine import DiskMemoryFiles
from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import Book, Learnt, Memory, born
from ela.ports import MemoryFiles
from ela.testing.fakes import FakeClock, FakeIdGenerator

__all__ = ["ELA", "GUSTI", "NOON", "World", "answer", "line_of", "proposed"]

ELA: Final = "11111111-1111-4111-8111-111111111111"
NOON: Final = datetime(2026, 12, 28, 11, 0, tzinfo=UTC)
"""A day that is the same day on every clock of a machine that runs the suite."""
GUSTI: Final = "gusti.md"


class World:
    """One memory: its folder, its book, and the hand of its person."""

    def __init__(
        self, root: Path, *, through: Callable[[MemoryFiles], MemoryFiles] | None = None
    ) -> None:
        self.folder = root / "memoria"
        self.clock = FakeClock(NOON)
        self.ids = FakeIdGenerator()
        self._through = through or (lambda files: files)
        born(self.files(), ELA, ids=self.ids)
        self.book = self.opened()

    def files(self) -> MemoryFiles:
        return self._through(DiskMemoryFiles(self.folder))

    def opened(self, ela_id: str = ELA) -> Book:
        """The memory as a start of ELA opens it."""
        return Book.opened(
            self.files(), ela_id, ids=self.ids, has_a_key=has_a_key, now=self.clock.now()
        )

    def restart(self) -> None:
        self.book = self.opened()

    # What ELA does ---------------------------------------------------------------------------

    def look(self) -> None:
        self.book.look(self.clock.now())

    def later(self, **how_long: float) -> None:
        """Time goes by, and the keeper of the memory does what is due."""
        self.clock.advance(timedelta(**how_long))
        self.book.tend(self.clock.now())

    def used(self) -> dict[str, Memory]:
        """What ELA would use now, by its phrase."""
        self.look()
        return {one.memory.phrase: one.memory for one in self.book.in_use()}

    def archived(self) -> dict[str, Memory]:
        self.look()
        return {one.memory.phrase: one.memory for one in self.book.in_the_archive()}

    # What the person does --------------------------------------------------------------------

    def text(self, name: str = GUSTI) -> str:
        return (self.folder / name).read_text(encoding="utf-8")

    def save(self, text: str, name: str = GUSTI, *, in_place: bool = False) -> None:
        """Save as an editor does."""
        path = self.folder / name
        if in_place:
            with path.open("r+", encoding="utf-8", newline="") as opened:
                opened.write(text)
                opened.truncate()
            return
        beside = self.folder / f"{name}.editor~"
        beside.write_text(text, encoding="utf-8", newline="")
        os.replace(beside, path)

    def add(self, line: str, name: str = GUSTI) -> None:
        self.save(f"{self.text(name)}\n{line}\n", name)

    def change(self, old: str, new: str, name: str = GUSTI) -> None:
        before = self.text(name)
        assert before.count(old) == 1, (old, before)
        self.save(before.replace(old, new), name)

    def take_away(self, *phrases: str, name: str = GUSTI) -> None:
        """Take whole blocks out of a file, the way a person selects and deletes."""
        kept = [
            one
            for one in self.text(name).split("\n\n")
            if not any(f"- {phrase}\n" in f"{one}\n" for phrase in phrases)
        ]
        self.save("\n\n".join(kept).rstrip("\n") + "\n", name)

    def remember(self, *phrases: str, name: str = GUSTI) -> dict[str, Memory]:
        """Write lines by hand, and let ELA complete them."""
        for phrase in phrases:
            self.add(f"- {phrase}", name)
        return self.used()

    def says(self, text: str) -> str:
        """Something is said to ELA, which has still to learn from it: its id."""
        return self.book.hears(text, self.clock.now())

    def learns(self, source: str, *given: dict[str, Any]) -> Learnt | None:
        """The model answers with these."""
        return self.book.learn(source, answer(*given), "end_turn", self.clock.now())

    # What is on the disk ---------------------------------------------------------------------

    def version(self, name: str = GUSTI) -> int:
        return int(self.text(name).split("\n", 1)[0].rsplit(" · ", 1)[1])

    def holding(self, words: Iterable[str]) -> list[str]:
        """Every file of the folder, hidden ones too, whose bytes or name hold one of ``words``."""
        wanted = [one.encode() for one in words]
        return [
            str(path.relative_to(self.folder))
            for path in sorted(self.folder.rglob("*"))
            if any(one in os.fsencode(path.name) for one in wanted)
            or (path.is_file() and any(one in path.read_bytes() for one in wanted))
        ]


def proposed(phrase: str, quote: str, **more: Any) -> dict[str, Any]:
    """A memory as a model proposes it, about tastes if nothing else is said."""
    given = {
        "phrase": phrase,
        "quote": quote,
        "topic": "Gusti e ciò che non sopporti",
        "fills": "",
        "lasts": "finché non cambia",
        "sure": "lo so",
        "delicate": False,
        "always": False,
        "words": [],
    }
    assert more.keys() <= given.keys()
    return given | more


def answer(*given: dict[str, Any]) -> str:
    return json.dumps({"memories": given}, ensure_ascii=False)


def line_of(text: str, phrase: str) -> str:
    """The second line of the block of ``phrase``: where it comes from, how long, how sure."""
    lines = text.split("\n")
    return lines[lines.index(f"- {phrase}") + 1].strip()
