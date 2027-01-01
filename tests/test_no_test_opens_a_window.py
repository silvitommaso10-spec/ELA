"""**No test opens a window on the screen of whoever runs the suite** (M15.4): the fence of
``tests/script_fences.py`` in front of the one program of the Mac that opens one.

ELA shows the folder of the memory with it, and a test that walks every route of an ELA it has built
walks that one too. **Nothing here opens a window even with the fence broken**: the program is
started with no argument, and then it only says how it is used.
"""

from __future__ import annotations

import asyncio
import os
import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from ela.infrastructure.machine import spawn
from ela.infrastructure.machine.finder import OPEN
from tests import script_fences
from tests.machines import POSIX, needs


def _a_child_of_asyncio() -> None:
    asyncio.run(spawn((OPEN,), 5.0))


WAYS: dict[str, Callable[[], object]] = {
    "a process": lambda: subprocess.run([OPEN], check=False),
    "a process of asyncio's": _a_child_of_asyncio,
    "a line of the shell": lambda: subprocess.run(OPEN, shell=True, check=False),
    "the system's own": lambda: os.system(shlex.quote(OPEN)),
    "a spawn": lambda: os.posix_spawn(OPEN, [OPEN], {}),
}


@needs(POSIX)
@pytest.mark.parametrize("way", WAYS)
def test_the_program_that_opens_a_window_does_not_start(way: str) -> None:
    with pytest.raises(script_fences.WindowFromATest):
        WAYS[way]()


@needs(POSIX)
def test_a_fake_of_the_test_s_own_starts(tmp_path: Path) -> None:
    fake = tmp_path / "open"
    fake.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
    fake.chmod(0o755)
    assert subprocess.run([str(fake)], check=False).returncode == 7


def test_it_is_the_program_ela_shows_the_folder_with() -> None:
    assert script_fences.WINDOW == OPEN


def test_for_who_asked_it_is_a_program_that_may_not_start() -> None:
    """An ``OSError``, which is what the Finder of ELA takes for «nothing was shown» — as on a
    machine that has no such program (``tests/infrastructure/machine/test_finder.py``)."""
    assert issubclass(script_fences.WindowFromATest, OSError)
