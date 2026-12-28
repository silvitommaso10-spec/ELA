"""Rule 53, the other half (M13.11, S4; ADR 0082; point 15): **where the node compares the time
with the end the Core named**, named in a closed world.

The node keeps one end — that of a page it holds between two steps —, and the Core names it as a
duration, ``ends_in``: the node never builds it (rule 53, :func:`check_a_node_mints_no_deadline`).
The places that read it are named here: a function of ``ela.node``, or of the room of the node in
its composition, that reads the attribute :data:`END` of what it holds. A new one is noticed —
a second opinion about when a page held is over would start in a place nobody named —, and one
that is gone is noticed too.
"""

from __future__ import annotations

import ast
import shutil
from pathlib import Path
from typing import Final

from tests.architecture.rules import (
    NODE_DIR,
    NODE_ROOM_CLASS,
    NODE_ROOM_MODULE,
    module_name,
    parsed,
)
from tests.architecture.violations import PACKAGE_ROOT

END: Final = "end"
"""The end a page held lasts until, on the node's monotonic clock: ``_Held.end``."""
READERS: Final = frozenset(
    {
        "ela.composition.node.NodePages.holding",
        "ela.composition.node.NodePages.lapsed",
        "ela.composition.node.NodePages._renewing",
    }
)
"""**The node does not leave while it holds a page** (point 12), **closes a page whose end passed
at the look of its loop** (the (c)), and **renews at half of the time, never past the end** (the
adversary after 322, 11)."""


def readers_of_the_end(pkg_root: Path) -> frozenset[str]:
    """Every function of ``ela.node`` and of the node's room that reads :data:`END`."""
    found: set[str] = set()
    trees: list[tuple[Path, ast.AST, str]] = [
        (path, parsed(path), "") for path in sorted((pkg_root / NODE_DIR).rglob("*.py"))
    ]
    room = pkg_root / NODE_ROOM_MODULE
    trees.extend(
        (room, node, f"{NODE_ROOM_CLASS}.")
        for node in parsed(room).body
        if isinstance(node, ast.ClassDef) and node.name == NODE_ROOM_CLASS
    )
    for path, tree, prefix in trees:
        module = module_name(path, pkg_root)
        body = tree.body if isinstance(tree, ast.ClassDef | ast.Module) else []
        found.update(f"{module}.{prefix}{name}" for name in _reading(body))
    return frozenset(found)


def _reading(body: list[ast.stmt], within: str = "") -> set[str]:
    named: set[str] = set()
    for statement in body:
        if isinstance(statement, ast.ClassDef):
            named |= _reading(statement.body, f"{within}{statement.name}.")
        elif isinstance(statement, ast.FunctionDef | ast.AsyncFunctionDef) and any(
            isinstance(node, ast.Attribute) and node.attr == END and isinstance(node.ctx, ast.Load)
            for node in ast.walk(statement)
        ):
            named.add(f"{within}{statement.name}")
    return named


def test_the_node_compares_the_time_with_the_named_end_in_these_places_only() -> None:
    assert readers_of_the_end(PACKAGE_ROOT) == READERS


def test_a_new_place_that_reads_the_end_is_noticed(tmp_path: Path) -> None:
    """The negative case: a function of ``ela.node`` that reads the end of what it holds."""
    copy = tmp_path / "ela"
    shutil.copytree(PACKAGE_ROOT, copy, ignore=shutil.ignore_patterns("__pycache__"))
    (copy / NODE_DIR / "elsewhere.py").write_text(
        "def over(held, now):\n    return held.end <= now\n", encoding="utf-8"
    )

    assert readers_of_the_end(copy) == READERS | {"ela.node.elsewhere.over"}


def test_a_place_gone_is_noticed_too(tmp_path: Path) -> None:
    """And a function of the room that stops reading it leaves the set."""
    copy = tmp_path / "ela"
    shutil.copytree(PACKAGE_ROOT, copy, ignore=shutil.ignore_patterns("__pycache__"))
    room = copy / NODE_ROOM_MODULE
    source = room.read_text(encoding="utf-8")
    start = source.index("    def holding(self) -> bool:")
    end = source.index("    async def lapsed(self) -> None:")
    room.write_text(
        source[:start] + "    def holding(self) -> bool:\n        return False\n\n" + source[end:],
        encoding="utf-8",
    )

    assert readers_of_the_end(copy) == READERS - {"ela.composition.node.NodePages.holding"}
