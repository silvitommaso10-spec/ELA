"""What Claude Code writes of the sessions of a project, and how ELA takes it away (M14.7, decision
46; ADR 0084 §7).

The folder is one for every project, and the login is in it. The records of a project are those of
the folder its sessions start in, that has the project's id in its name: Claude Code calls theirs
after it. **A name with that id is of this project and of no other**, and nothing else is touched.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from ela.infrastructure.machine.fences.workshop import Places

__all__ = ["forgotten"]


def forgotten(places: Places) -> int:
    """Delete the records of the sessions of this project. How many files there were."""
    root = places.configuration / "projects"
    if root.is_symlink() or not root.is_dir():
        return 0
    mine = [one for one in root.iterdir() if places.project.name in one.name]
    sessions = {file.stem for one in mine if one.is_dir() for file in one.glob("*.jsonl")}
    others = [
        one
        for folder in places.configuration.iterdir()
        if folder != root and folder.is_dir() and not folder.is_symlink()
        for one in folder.iterdir()
        if any(session in one.name for session in sessions)
    ]
    return sum(_gone(one) for one in (*mine, *others))


def _gone(one: Path) -> int:
    if one.is_dir() and not one.is_symlink():
        files = sum(1 for file in one.rglob("*") if not file.is_dir())
        shutil.rmtree(one)
        return files
    one.unlink()
    return 1
