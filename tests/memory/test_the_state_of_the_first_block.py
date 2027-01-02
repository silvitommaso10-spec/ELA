"""A memory the first block of M15.4 left is opened as it is (ADR 0088 §8).

``of_the_first_block`` was made with the code at ``8ef64b7`` and is copied here byte for byte: every
word in it is invented. Its state is kept as text, with the mark of a false alarm on each line that
has a print, because the scanner takes a print for a secret; here the marks come off, and the seal
says that what is left is the file that code wrote.

What this ELA adds to a file it adds without taking a memory for corrected, and **a state of a later
ELA is not touched**: what this one does not know it would throw away.
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import pytest

from ela.infrastructure.machine import DiskMemoryFiles
from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import WAIT, Book, MemoryRefused
from ela.memory.model import Refusal
from ela.memory.state import FORMAT, STATE, State, seal_of
from ela.testing.fakes import FakeIdGenerator
from tests.memory.support import ELA

LEFT: Final = Path(__file__).parent / "of_the_first_block"
KEPT: Final = "stato.json.txt"
SEAL: Final = "64fd4508a2a57ed5"  # pragma: allowlist secret
MARK: Final = "  # pragma: allowlist secret"
THEN: Final = datetime(2027, 1, 1, 10, 0, 37, tzinfo=UTC)
"""When the ELA of the first block looked at it last."""
WAITS: Final = "scwattw5"
"""The one taken away from a file, three seconds before."""
WENT: Final = THEN - timedelta(seconds=3)
FORGOTTEN: Final = "vwk2m4dt"
DELICATE: Final = {
    "Ama le albicocche secche.": True,
    "Beve il caffè d'orzo.": True,
    "Coltiva pomodori gialli.": True,
    "Deve rispondere in due frasi al massimo.": True,
    "Il museo delle barche chiude il lunedì.": False,
    "Il venerdì va in piscina.": True,
    "Prepara la gara di aquiloni.": False,
    "Si chiama Ottavia Quercialunga.": False,
    "Studia le maree della laguna.": True,
    "Sua sorella Berenice suona l'oboe.": True,
}
"""What was in use, and whether it is delicate, as the ELA of then said."""


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    made = Path(shutil.copytree(LEFT, tmp_path / "memoria"))
    kept = made / KEPT
    state = kept.read_text(encoding="utf-8").replace(MARK, "").removesuffix("\n").encode()
    assert seal_of(state).startswith(SEAL)
    (made / STATE).write_bytes(state)
    kept.unlink()
    return made


def _opened(folder: Path, now: datetime = THEN) -> Book:
    return Book.opened(
        DiskMemoryFiles(folder), ELA, ids=FakeIdGenerator(), has_a_key=has_a_key, now=now
    )


def _bytes(folder: Path) -> dict[str, bytes]:
    return {
        one.relative_to(folder).as_posix(): one.read_bytes()
        for one in folder.rglob("*")
        if one.is_file() and one.name != STATE
    }


def _state(folder: Path) -> State:
    return State.of((folder / STATE).read_bytes())


def _edited(folder: Path, **fields: Any) -> bytes:
    written = json.loads((folder / STATE).read_bytes()) | fields
    (folder / STATE).write_text(json.dumps(written), encoding="utf-8")
    return (folder / STATE).read_bytes()


def test_it_says_nothing_of_its_form_and_is_read(folder: Path) -> None:
    written = json.loads((folder / STATE).read_bytes())
    assert "format" not in written and all("role" not in one for one in written["topics"].values())

    book = _opened(folder)
    assert {one.memory.phrase: one.memory.delicate for one in book.in_use()} == DELICATE
    assert [one.memory.phrase for one in book.in_the_archive()] == ["Cerca casa a Collefiorito."]
    seen = book.overview(THEN)
    assert [(one.line, one.file) for one in seen.strange] == [(7, "obiettivi.md")]
    assert [one.id for one in seen.absent] == [WAITS]
    assert seen.kept_out == 0, "that ELA learned from nothing, and counted nothing"


def test_opening_it_changes_no_file_and_takes_no_memory_for_corrected(folder: Path) -> None:
    files, before = _bytes(folder), _state(folder)
    _opened(folder)

    assert _bytes(folder) == files
    after = _state(folder)
    assert (after.known, after.missing, after.forgotten) == (
        before.known,
        before.missing,
        before.forgotten,
    )
    assert json.loads((folder / STATE).read_bytes())["format"] == FORMAT == 2
    assert {one.file: one.role for one in after.topics.values()} == {
        "chi-sei.md": "chi-sei.md",
        "persone-importanti.md": "persone-importanti.md",
        "giornate.md": "giornate.md",
        "gusti.md": "gusti.md",
        "lavoro-e-studio.md": "lavoro-e-studio.md",
        "obiettivi.md": "obiettivi.md",
        "come-deve-comportarsi-ela.md": "come-deve-comportarsi-ela.md",
        "orto.md": None,
        "archivio/obiettivi.md": None,
    }


def test_the_one_that_waited_is_forgotten_at_its_hour(folder: Path) -> None:
    """The ten minutes are the ones of its state, not ten more since this ELA opened it."""
    book = _opened(folder)
    book.tend(WENT + WAIT - timedelta(seconds=1))
    assert _state(folder).forgotten == frozenset({FORGOTTEN})
    book.tend(WENT + WAIT)
    assert _state(folder).forgotten == frozenset({FORGOTTEN, WAITS})


def test_a_state_of_a_later_ela_is_not_touched(folder: Path) -> None:
    written = _edited(folder, format=FORMAT + 1)
    files = _bytes(folder)
    with pytest.raises(MemoryRefused) as refused:
        _opened(folder)
    assert refused.value.code is Refusal.NEWER_STATE
    assert "più nuova" in str(refused.value)
    assert ((folder / STATE).read_bytes(), _bytes(folder)) == (written, files)


def test_a_state_a_later_ela_writes_while_this_one_is_open_stops_this_one(folder: Path) -> None:
    """Two ELAs on one folder, or a backup put back: this one does not write over it."""
    book = _opened(folder)
    written = _edited(folder, format=FORMAT + 1)
    (folder / "gusti.md").write_text("# Gusti · g1bu · 6\n\n- Odia il sedano.\n", encoding="utf-8")
    with pytest.raises(MemoryRefused) as refused:
        book.look(THEN + timedelta(seconds=1))
    assert refused.value.code is Refusal.NEWER_STATE
    assert (folder / STATE).read_bytes() == written


@pytest.mark.parametrize("wrong", ["2", None, 2.5, True])
def test_a_form_that_is_not_a_number_is_a_state_that_cannot_be_read(
    folder: Path, wrong: object
) -> None:
    _edited(folder, format=wrong)
    with pytest.raises(MemoryRefused) as refused:
        _opened(folder)
    assert refused.value.code is Refusal.UNREADABLE_STATE
