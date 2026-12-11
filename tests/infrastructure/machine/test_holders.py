"""The lock of the folder of ELA's profile between two processes (M13.11, S2, 7; answer 284).

**With two processes**, on every system — ``fcntl`` on a Mac and on ubuntu, ``msvcrt`` on the job of
Windows —: a child of the test takes the lock and holds it until the test closes its input; while
it holds it, this process is refused at once, never waits; once it let go, this process takes it.
The order of events, never a time: the child says «taken» on its output before the test asks.
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from ela.infrastructure.machine import holders
from ela.infrastructure.machine.holders import ASKING, ELA_LOCK, FolderLock, RestartManager

SOURCE = Path(__file__).resolve().parents[3] / "src"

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


# One question at a time to the Restart Manager (M13.11, answer 328; rule 8 of the review, 333)
# ----------------------------------------------------------------------------------------


def test_the_restart_manager_of_the_product_asks_under_the_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On every system, with :func:`asked` replaced: the product's question runs with
    :data:`ASKING` taken — the measure of Windows is in ``test_restart_manager_windows.py``."""
    seen: list[bool] = []

    def recorded(path: Path) -> tuple[tuple[int, str], ...]:
        seen.append(ASKING.locked())
        return ((7, "Google Chrome"),)

    monkeypatch.setattr(holders, "asked", recorded)

    assert RestartManager().holders(Path("lockfile")) == ((7, "Google Chrome"),)
    assert seen == [True]
    assert not ASKING.locked()


def callers_of_asked() -> list[str]:
    """Every place in ``src/`` that names :func:`asked`, as ``file:function``."""
    found: list[str] = []
    for path in sorted(SOURCE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            for node in ast.walk(function):
                named = (isinstance(node, ast.Name) and node.id == "asked") or (
                    isinstance(node, ast.Attribute) and node.attr == "asked"
                )
                imported = isinstance(node, ast.ImportFrom) and any(
                    alias.name == "asked" for alias in node.names
                )
                if named or imported:
                    found.append(f"{path.relative_to(SOURCE).as_posix()}:{function.name}")
    return sorted(set(found))


def test_the_product_asks_the_restart_manager_only_through_its_lock() -> None:
    """**A world closed on** ``src/``: :func:`asked`, the question without the lock, is named only
    by :meth:`RestartManager.holders` — a second road to the Restart Manager would let the node find
    itself among the holders of its folder again (answer 328). ``stop.asked`` of a tool is another
    ``asked``, of the port ``TaskStop``, and is told apart by what it is called on."""
    callers = [
        one for one in callers_of_asked() if one.startswith("ela/infrastructure/machine/holders.py")
    ]
    elsewhere = [
        name
        for name in callers_of_asked()
        if not name.startswith("ela/infrastructure/machine/holders.py")
        and holders_asked_in(SOURCE / name.split(":")[0])
    ]

    assert callers == ["ela/infrastructure/machine/holders.py:holders"]
    assert elsewhere == []


def holders_asked_in(path: Path) -> bool:
    """Whether ``path`` reaches :func:`asked` of ``holders`` — imported by name, or through the
    module — rather than the ``asked`` of a stop."""
    text = path.read_text(encoding="utf-8")
    return bool(
        re.search(r"from ela\.infrastructure\.machine\.holders import[^\n]*\basked\b", text)
        or re.search(r"\bholders\.asked\b", text)
    )
