"""What ADR 0075 (M13.11, the browser on a node) adds to the browser's ports, **read from its own
table** and never listed by hand — the form of ``files_additions.py`` for ADR 0066.

An ADR is not rewritten: the tests of the older rows of a port read this beside theirs.
"""

from __future__ import annotations

import re
from pathlib import Path

ADR_0075 = Path(__file__).resolve().parents[2] / "docs" / "adr" / "0075-the-browser-on-a-node.md"
EXTENDED = "Port estesi:"
PORT_ROW = re.compile(r"^\| `(\w+)` \| ([^|]+) \| (sync|async) \| (.+) \|$")
NAME = re.compile(r"`([^`]+)`")


def added_members() -> dict[str, frozenset[str]]:
    """The members ADR 0075 adds to each port it extends."""
    lines = ADR_0075.read_text(encoding="utf-8").splitlines()
    assert EXTENDED in lines, f"ADR 0075 must carry the label {EXTENDED!r}"
    kept: list[str] = []
    for line in lines[lines.index(EXTENDED) + 1 :]:
        if line.startswith("|"):
            kept.append(line)
        elif kept:
            break
    return {
        match.group(1): frozenset(NAME.findall(match.group(4)))
        for line in kept
        if (match := PORT_ROW.match(line))
    }
