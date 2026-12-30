"""The git some tests of the fences write, which refuses one thing and is the real one for the rest,
finds the real one wherever it is (M14.7b).

The real one is found on the machine the suite runs on, and its folder may have any name. Here it
is made by the test, in a folder with a name no shell reads as one word.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests.infrastructure.machine.fences.support import a_git_that, script
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)


def ran(program: Path, *arguments: str) -> tuple[int, str, str]:
    done = subprocess.run([str(program), *arguments], capture_output=True, text=True, timeout=30)
    return done.returncode, done.stdout, done.stderr


@pytest.mark.parametrize("folder", ["bin", "a folder", "it's $HOME; exit 9"])
def test_the_git_behind_it_is_found_in_a_folder_of_any_name(tmp_path: Path, folder: str) -> None:
    real = script(tmp_path / folder / "git", "printf '%s\\n' \"$@\"; exit 5")
    refuses = a_git_that(
        tmp_path / "made" / "git", asked="*checkout*", does="echo no >&2; exit 1", git=str(real)
    )

    assert ran(refuses, "status", "two words") == (5, "status\ntwo words\n", "")
    assert ran(refuses, "-c", "x=y", "checkout", "main") == (1, "", "no\n")
