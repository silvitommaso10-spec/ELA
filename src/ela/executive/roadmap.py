"""The two files of a project: what it is for, and how it gets there (M14.7, ADR 0084 §2).

Pure: a plan goes in, and two texts come out, always the same ones for the same plan. The words are
the session's; the files are ELA's to write, so that a stage without its criterion cannot come into
the world. Their **fingerprint** is what the user says yes to, and what ELA compares on the commit,
before every stage, to know that they are still the ones.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Final

from ela.domain import ProjectPlan, ProjectStage

__all__ = ["GOAL_FILE", "PLAN_FILES", "ROADMAP_FILE", "all_seen_at_the_end", "fingerprint", "files"]

GOAL_FILE: Final = "ela/OBIETTIVO.md"
ROADMAP_FILE: Final = "ela/ROADMAP.md"
PLAN_FILES: Final = (GOAL_FILE, ROADMAP_FILE)


def files(plan: ProjectPlan) -> dict[str, bytes]:
    """The two files of ``plan``, by name, byte by byte."""
    managers = ", ".join(plan.managers) or "nessuno"
    goal = (
        f"# Obiettivo\n\n{_quoted(plan.goal)}\n\nPacchetti che si possono scaricare: {managers}\n"
    )
    stages = "\n".join(_stage(number, one) for number, one in enumerate(plan.stages, 1))
    roadmap = f"# Roadmap\n\n{stages}"
    return {GOAL_FILE: goal.encode(), ROADMAP_FILE: roadmap.encode()}


def _stage(number: int, stage: ProjectStage) -> str:
    lines = [
        f"## Tappa {number} — {stage.title}",
        _quoted(stage.does),
        f"**Come si vede che è riuscita**:\n\n{_quoted(stage.criterion)}",
        "**I suoi test**:"
        + (" non ne ha" if stage.tests is None else f"\n\n{_indented(stage.tests)}"),
    ]
    if stage.pages:
        lines.append("**Si vede qui**: " + ", ".join(stage.pages))
    if stage.after:
        lines.append("**Vuole prima**: " + ", ".join(f"tappa {one}" for one in stage.after))
    return "\n\n".join(lines) + "\n"


def _quoted(words: str) -> str:
    """The session's words, every line marked as theirs: one that looks like a heading of ELA's
    would be a stage the user reads and ELA knows nothing of."""
    return "\n".join(f"> {line}".rstrip() for line in words.strip().splitlines())


def _indented(command: str) -> str:
    return "\n".join(f"    {line}" for line in command.strip().splitlines())


def fingerprint(named: Mapping[str, bytes]) -> str:
    """Of files, names and bytes together: each length comes first, so that nothing of one can be
    taken for the beginning of another."""
    whole = hashlib.sha256()
    for name in sorted(named):
        for part in (name.encode(), named[name]):
            whole.update(len(part).to_bytes(8, "big") + part)
    return whole.hexdigest()


def all_seen_at_the_end(plan: ProjectPlan) -> bool:
    """Whether the parts one can look at are all at the end: the user would see something only when
    everything is done, and the page of the yes says so."""
    seen = [bool(stage.pages) for stage in plan.stages]
    return len(seen) > 2 and any(seen) and not any(seen[: len(seen) // 2 + 1])
