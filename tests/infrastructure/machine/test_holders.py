"""The lock of the folder of ELA's profile between two processes (M13.11, S2, 7; answer 284).

**With two processes**, on every system — ``fcntl`` on a Mac and on ubuntu, ``msvcrt`` on the job of
Windows —: a child of the test takes the lock and holds it until the test closes its input; while
it holds it, this process is refused at once, never waits; once it let go, this process takes it.
The order of events, never a time: the child says «taken» on its output before the test asks.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from ela.infrastructure.machine.holders import ELA_LOCK, FolderLock

HOLDER = """
import sys
from pathlib import Path
from ela.infrastructure.machine.holders import FolderLock
lock = FolderLock(Path(sys.argv[1]))
print("taken" if lock.take() else "refused", flush=True)
sys.stdin.read()
lock.release()
print("released", flush=True)
"""


@pytest.fixture
def holder(tmp_path: Path) -> Iterator[subprocess.Popen[str]]:
    child = subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(tmp_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert child.stdout is not None
    assert child.stdout.readline().strip() == "taken"
    yield child
    if child.poll() is None:
        child.kill()
        child.wait(30)


def test_a_folder_locked_by_another_process_is_refused_at_once(
    tmp_path: Path, holder: subprocess.Popen[str]
) -> None:
    lock = FolderLock(tmp_path)

    assert lock.take() is False
    assert (tmp_path / ELA_LOCK).is_file()


def test_once_the_other_let_go_this_process_takes_it(
    tmp_path: Path, holder: subprocess.Popen[str]
) -> None:
    assert holder.stdin is not None and holder.stdout is not None
    holder.stdin.close()
    assert holder.stdout.readline().strip() == "released"
    holder.wait(30)
    lock = FolderLock(tmp_path)

    assert lock.take() is True
    lock.release()


def test_a_lock_released_is_taken_again_in_the_same_process(tmp_path: Path) -> None:
    first = FolderLock(tmp_path)
    assert first.take() is True
    first.release()

    second = FolderLock(tmp_path)
    assert second.take() is True
    second.release()
