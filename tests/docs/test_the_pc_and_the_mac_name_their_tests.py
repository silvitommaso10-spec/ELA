"""**Every row of «what the PC does not do as the Mac» names its test, and the test is there**
(M13.11, the 269 (d); rule 13 of the review, answer 333).

The table of ``docs/milestones/M13.11.md`` says, row by row, what the PC does not do as the Mac,
why, and who owns it; since 2026-12-11 a table beneath it names, for each row, the test that turns
red if the row breaks — by file and by name, as ``tests/<file>.py::<test>`` or, after one,
``::<test>`` of the same file. Here: every row names at least one, and every one named is a
function of its file.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Final

ROOT = Path(__file__).resolve().parents[2]
SPEC: Final = ROOT / "docs" / "milestones" / "M13.11.md"
BEGINS: Final = "***Precisato il 2026-12-11*** (risposta 333, la regola 13 della review)"
ENDS: Final = "**E una differenza nell'altro verso**"
NAMED: Final = re.compile(r"`(tests/[\w/]+\.py)?::(\w+)")


def rows(text: str) -> list[str]:
    """The rows of the table of the tests, below the table of the differences."""
    start = text.index(BEGINS)
    section = text[start : text.index(ENDS, start)]
    return [
        line
        for line in section.splitlines()
        if line.startswith("| ") and not line.startswith(("| La riga", "|---"))
    ]


def named_in(row: str) -> list[tuple[str, str]]:
    """``(file, test)`` of every test ``row`` names, a bare ``::name`` of the file before it."""
    found: list[tuple[str, str]] = []
    file = ""
    for match in NAMED.finditer(row):
        file = match.group(1) or file
        found.append((file, match.group(2)))
    return found


def missing(named: list[tuple[str, str]], root: Path) -> list[str]:
    """The tests of ``named`` that are not a function of their file."""
    absent: list[str] = []
    for file, test in named:
        path = root / file
        defined: set[str] = set()
        if path.is_file():
            defined = {
                node.name
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            }
        if test not in defined:
            absent.append(f"{file}::{test}")
    return absent


def test_every_row_names_a_test_and_every_test_named_is_there() -> None:
    found = rows(SPEC.read_text(encoding="utf-8"))

    assert len(found) >= 13
    assert [row for row in found if not named_in(row)] == []
    assert missing([one for row in found for one in named_in(row)], ROOT) == []


def test_a_row_with_no_test_or_a_test_that_is_not_there_is_seen(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def test_here():\n    pass\n", "utf-8")
    text = (
        f"{BEGINS}\n\n| La riga | Il test |\n|---|---|\n"
        "| una | `tests/test_x.py::test_here`; `::test_gone` |\n"
        "| due | i test di S2 |\n\n"
        f"{ENDS}\n"
    )

    found = rows(text)

    assert [row for row in found if not named_in(row)] == ["| due | i test di S2 |"]
    assert missing([one for row in found for one in named_in(row)], tmp_path) == [
        "tests/test_x.py::test_gone"
    ]
