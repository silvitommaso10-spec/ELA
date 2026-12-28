"""The program that stands where the window's binary would be (``fake_window.py``), told to end
before its wait begins (M9.8b).

Told in the instant between «I am ready» and its sleep, it slept: a green test of the window became
twenty seconds of nothing and a red, once in the CI — the best explanation of that red, not a proof
of it (``docs/milestones/M9.8b.md``). What is built here, and what is not, is in
``tests/a_signal_already_there.py``.
"""

from __future__ import annotations

import json
import signal
from pathlib import Path

import pytest

from tests import machines
from tests.a_signal_already_there import told_at_the_door, told_before_it_waits
from tests.awaited import first

pytestmark = machines.needs(machines.POSIX, why="a signal that is blocked and taken is POSIX's")

SOURCE = Path(__file__).with_name("fake_window.py")


def copied(folder: Path, *, stays: int | None = None, **behaviour: bool) -> Path:
    """The program in ``folder``, as the tests of the window copy it; ``stays`` in the place of how
    long it stays when nobody ends it."""
    source = SOURCE.read_text(encoding="utf-8")
    if stays is not None:
        assert source.count("\nSTAYS = 120\n") == 1
        source = source.replace("\nSTAYS = 120\n", f"\nSTAYS = {stays}\n")
    (folder / "behaviour.json").write_text(json.dumps(behaviour), encoding="utf-8")
    program = folder / "fake_window.py"
    program.write_text(source, encoding="utf-8")
    return program


async def test_told_to_end_before_its_wait_begins_it_ends(tmp_path: Path) -> None:
    async with told_before_it_waits(copied(tmp_path), signal.SIGTERM) as process:
        code = await first(process.wait(), "the end of a window told before its wait began")

    assert code == 0
    assert (tmp_path / "launched.jsonl").exists(), "it had said it was ready"


@pytest.mark.parametrize("born", ["ignoring", "with the default"])
async def test_told_at_the_door_of_its_wait_it_ends_whatever_its_parent_ignored(
    tmp_path: Path, born: str
) -> None:
    """It blocks the signal by itself, and takes back one its parent ignored."""
    async with told_at_the_door(copied(tmp_path), signal.SIGTERM, born=born) as process:
        code = await first(process.wait(), "the end of a window told at the door of its wait")

    assert code == 0


async def test_the_end_by_itself_is_taken_at_the_door_too(tmp_path: Path) -> None:
    """The alarm is a signal like the other: one that has not blocked it dies of it."""
    program = copied(tmp_path, deaf=True)
    async with told_at_the_door(program, signal.SIGALRM, born="with the default") as process:
        code = await first(process.wait(), "the end of a deaf window at its alarm")

    assert code == 0


async def test_a_deaf_one_told_before_its_wait_begins_stays(tmp_path: Path) -> None:
    """It stays its whole time, here a second, and then ends by itself. What is read is the time
    from the line that says it is ready to its end: a slow machine makes it longer, never shorter,
    so a right program is never red; and a wrong one has there only what comes before its wait."""
    program = copied(tmp_path, stays=1, deaf=True)
    async with told_before_it_waits(program, signal.SIGTERM) as process:
        said, _ = await first(process.communicate(), "the end of a deaf window by itself")

    ready = (tmp_path / "launched.jsonl").stat().st_mtime
    assert process.returncode == 0
    assert float(said) - ready > 0.5, "it was told, and it ended"
