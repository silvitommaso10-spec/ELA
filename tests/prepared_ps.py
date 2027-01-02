"""**A** ``ps`` **of the test's**, which says the tables the test wrote, one look at a time (M9.14,
decision 19): what is asserted of who is ending does not race who really is. The same on macOS and
on Linux, whose real ``ps`` name who is ending in two ways.

In the place of :data:`tests.browser_leftovers.PS`. It answers as the real one: of everybody when it
is asked with ``-A``, of whom it is asked for when it is asked with ``-p``; and it names itself in
every table of everybody, as the real one does.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Coroutine, Sequence
from pathlib import Path
from typing import Any, Final

import pytest

from tests import browser_leftovers
from tests.awaited import CEILING, clock_in_hand, first

__all__ = [
    "A_PS",
    "CHILD",
    "GRANDCHILD",
    "THAT_IS_ENDING",
    "WORKER",
    "Prepared",
    "at_the_ceiling",
    "prepared",
    "program",
]

NOBODY: Final = 2**22
"""Above every pid of macOS and of Linux: a row of these is never somebody's process, whatever the
code under test does with its pid — the guard **kills** what it finds."""
CHILD: Final = NOBODY + 1
GRANDCHILD: Final = NOBODY + 2
WORKER: Final = "worker"
"""The name of this process in the tables of a test."""
A_PS: Final = "ps"
"""The name of a ``ps`` in them, and of one that is ending, as a Mac says it. **Written here alone**
(``tests/architecture/test_nobody_is_left_out_by_the_name_ps.py``)."""
THAT_IS_ENDING: Final = "(ps)"

Row = tuple[int, int, str, str]
"""A process: its pid, the one of its parent, its state, its name."""

BODY: Final = """
echo "$*" >> '{folder}/asked'
look=0
while read -r _; do look=$((look+1)); done < '{folder}/asked'
[ "$look" -le {last} ] || look={last}
while read -r pid rest; do
    [ "$pid" != reader ] || pid=$$
    case "$1 ,$2," in
        "-A "*|*",$pid,"*) echo "$pid $rest" ;;
    esac
done < "{folder}/look-$look"
"""


class Prepared:
    """The ``ps`` of a test, and what it was asked."""

    def __init__(self, folder: Path) -> None:
        self._asked = folder / "asked"

    def asked(self) -> list[list[str]]:
        """Its arguments, a look at a time."""
        if not self._asked.exists():
            return []
        return [line.split() for line in self._asked.read_text().splitlines()]


def prepared(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *looks: Sequence[Row]) -> Prepared:
    """``looks``, in their order, and the last of them from there on. The worker and the ``ps``
    that answers are in each of them, and need not be written."""
    folder = tmp_path / f"ps-{len(list(tmp_path.iterdir()))}"
    folder.mkdir()
    me = os.getpid()
    for number, rows in enumerate(looks, 1):
        lines = [f"{me} 1 S {WORKER}", f"reader {me} R ps"]
        lines += [" ".join(map(str, row)) for row in rows]
        (folder / f"look-{number}").write_text("\n".join(lines) + "\n")
    program(monkeypatch, folder, BODY.format(folder=folder, last=len(looks)))
    return Prepared(folder)


def program(monkeypatch: pytest.MonkeyPatch, folder: Path, body: str) -> None:
    """``body``, a script, in the place of ``/bin/ps``."""
    (folder / "body").write_text(f"{body}\n")
    monkeypatch.setenv("PREPARED_PS", str(folder))
    monkeypatch.setattr(browser_leftovers, "PS", str(Path(__file__).with_suffix(".sh")))


async def at_the_ceiling[T](looking: Coroutine[Any, Any, T]) -> T:
    """What ``looking`` answers once its time is over: it has begun — its first look is taken, and
    it waits —, and then the clock of the loop is past the ceiling (``tests/awaited.py``)."""
    moves_on = clock_in_hand()
    task = asyncio.ensure_future(looking)
    await asyncio.sleep(0)
    moves_on(CEILING)
    return await first(task, "an answer once the ceiling was past")
