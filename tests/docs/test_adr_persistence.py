"""The schema tables in the ADRs and ``Base.metadata`` describe the same tables.

Same pattern as ``test_adr_ports.py``: the ADR is the documented decision, the metadata is the
running code, and neither may drift from the other without this test noticing. An ADR is
immutable, so each ADR documents the tables it introduces (0006: tasks, task events,
authorizations; 0007: audit events; 0008: task plans; 0015: approvals, execution results;
0016: devices; 0037: enrollments) and the union is what the metadata must match. A schema row
has exactly two cells — the table and its columns — so that the other tables of an ADR (ports,
operations) are never mistaken for one.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ela.infrastructure.persistence.orm import Base

ADR_DIR = Path(__file__).resolve().parents[2] / "docs" / "adr"
ADR_PATHS = {
    "0006": ADR_DIR / "0006-persistence.md",
    "0007": ADR_DIR / "0007-audit-log.md",
    "0008": ADR_DIR / "0008-task-engine.md",
    "0015": ADR_DIR / "0015-approval-and-result-persistence.md",
    "0016": ADR_DIR / "0016-device-registry.md",
    "0037": ADR_DIR / "0037-node-identity.md",
    "0038": ADR_DIR / "0038-work-protocol.md",
    "0083": ADR_DIR / "0083-a-session-works-on-a-project.md",
    "0084": ADR_DIR / "0084-a-project-from-a-sentence-to-its-last-stage.md",
    "0087": ADR_DIR / "0087-the-memory-in-the-files-of-the-person.md",
    "0088": ADR_DIR / "0088-ela-learns-from-what-is-said.md",
}
ADDING_COLUMNS = "Colonne aggiunte:"
COLUMN_ADRS = {
    "0021": ADR_DIR / "0021-started-protocol-and-model-complete.md",
    "0037": ADR_DIR / "0037-node-identity.md",
    "0038": ADR_DIR / "0038-work-protocol.md",
    "0043": ADR_DIR / "0043-companion.md",
    "0049": ADR_DIR / "0049-finished-on-the-homes.md",
    "0057": ADR_DIR / "0057-spending-cap.md",
    "0058": ADR_DIR / "0058-planner.md",
    "0062": ADR_DIR / "0062-policies.md",
    "0088": ADR_DIR / "0088-ela-learns-from-what-is-said.md",
}
"""ADRs that add a column to a table another ADR created (ADR 0021 §11: ``execution_results``
gains ``usage``). An ADR is immutable, so the new column is documented by the ADR that decided
it, under a label, and appended to the columns the creating ADR listed — the same mechanism that
lets a later ADR extend a port. ADR 0037 §8 is the first to do both — a table of its own and
three columns on ``devices`` — so its creating text is read without the section under the label,
which :func:`added_columns` reads instead."""
ROW = re.compile(r"^\| `(\w+)` \| ([^|]+) \|$")
COLUMN = re.compile(r"`(\w+)`")


def documented_tables(text: str) -> dict[str, tuple[str, ...]]:
    """Table name -> column names, in the order the ADR lists them."""
    rows: dict[str, tuple[str, ...]] = {}
    for line in text.splitlines():
        match = ROW.match(line)
        if match is not None and match.group(1) != "Tabella":
            rows[match.group(1)] = tuple(COLUMN.findall(match.group(2)))
    assert rows, "the ADR must contain a schema table"
    return rows


def all_documented_tables(texts: dict[str, str]) -> dict[str, tuple[str, ...]]:
    """The union over every ADR; a table documented twice would be a drift of its own."""
    union: dict[str, tuple[str, ...]] = {}
    for adr, text in texts.items():
        for name, columns in documented_tables(text).items():
            assert name not in union, f"{name} is documented in more than one ADR ({adr})"
            union[name] = columns
    for adr, added in added_columns().items():
        for name, columns in added.items():
            assert name in union, f"{adr} adds columns to {name}, which no ADR creates"
            union[name] = (*union[name], *columns)
    return union


def section(path: Path, label: str) -> str:
    """The text after ``label`` in ``path``, up to the next heading: the table it introduces."""
    text = path.read_text(encoding="utf-8")
    assert label in text, f"{path.name} must carry the label {label!r}"
    return text.split(label, 1)[1].split("\n#", 1)[0]


def added_columns() -> dict[str, dict[str, tuple[str, ...]]]:
    """ADR -> table -> the columns that ADR appends to a table created elsewhere."""
    return {
        adr: documented_tables(section(path, ADDING_COLUMNS)) for adr, path in COLUMN_ADRS.items()
    }


def without_added_columns(text: str) -> str:
    """``text`` without the section under :data:`ADDING_COLUMNS`, up to the next heading."""
    if ADDING_COLUMNS not in text:
        return text
    before, after = text.split(ADDING_COLUMNS, 1)
    rest = after.split("\n#", 1)
    return before + ("\n#" + rest[1] if len(rest) == 2 else "")


def adr_texts() -> dict[str, str]:
    return {
        adr: without_added_columns(path.read_text(encoding="utf-8"))
        for adr, path in ADR_PATHS.items()
    }


def coded_tables() -> dict[str, tuple[str, ...]]:
    return {
        name: tuple(column.name for column in table.columns)
        for name, table in Base.metadata.tables.items()
    }


def test_tables_match_the_metadata() -> None:
    documented = all_documented_tables(adr_texts())
    coded = coded_tables()
    assert set(documented) == set(coded)
    for name in coded:
        assert documented[name] == coded[name], name


def test_each_adr_documents_its_own_tables() -> None:
    texts = adr_texts()
    assert set(documented_tables(texts["0006"])) == {"tasks", "task_events", "authorizations"}
    assert set(documented_tables(texts["0007"])) == {"audit_events"}
    assert set(documented_tables(texts["0008"])) == {"task_plans"}
    assert set(documented_tables(texts["0015"])) == {"approvals", "execution_results"}
    assert set(documented_tables(texts["0016"])) == {"devices"}
    assert set(documented_tables(texts["0037"])) == {"enrollments"}
    assert set(documented_tables(texts["0038"])) == {"assignments"}
    assert set(documented_tables(texts["0083"])) == {"questions"}
    assert set(documented_tables(texts["0084"])) == {"projects", "project_events"}
    assert documented_tables(texts["0087"]) == {
        "memory_identity": ("seq", "memory_id", "folder_made")
    }, "the id, and whether the folder was made: no word of a memory has a column"
    assert added_columns()["0021"] == {"execution_results": ("usage",)}
    assert added_columns()["0037"] == {"devices": ("revision", "revoked_at", "secret_hash")}
    assert added_columns()["0062"] == {"authorizations": ("bounds", "revoked_at")}
    assert added_columns()["0088"] == {"tasks": ("errand",)}
    assert documented_tables(texts["0088"]) == {
        "memory_yes": ("seq", "created_at", "given", "text", "by")
    }, "what was read has its print there, and not its words"


@pytest.mark.parametrize(
    ("adr", "table", "before", "after"),
    [
        ("0006", "authorizations", "`max_uses`, `metadata`, `uses` |", "`max_uses`, `metadata` |"),
        ("0006", "tasks", "`deadline`, `metadata` |", "`deadline`, `metadata`, `colour` |"),
        ("0007", "audit_events", "`prev_hash`, `row_hash` |", "`prev_hash` |"),
        ("0008", "task_plans", "`steps`, `metadata` |", "`metadata` |"),
        ("0015", "approvals", "`responded_by`, `expires_at`", "`responded_by`"),
        ("0015", "execution_results", "`decision_id`, `authorization_id`, ", ""),
    ],
)
def test_a_drifted_table_is_detected(adr: str, table: str, before: str, after: str) -> None:
    """Negative case: drop a column from a row, or add one, in either ADR."""
    texts = adr_texts()
    drifted = texts[adr].replace(before, after, 1)
    assert drifted != texts[adr]
    documented = all_documented_tables({**texts, adr: drifted})
    assert documented[table] != coded_tables()[table]


def test_a_table_documented_twice_is_detected() -> None:
    texts = adr_texts()
    duplicated = texts["0006"] + "\n| `audit_events` | `seq` |\n"
    with pytest.raises(AssertionError, match="more than one ADR"):
        all_documented_tables({**texts, "0006": duplicated})


def test_a_row_with_more_than_two_cells_is_not_a_schema_row() -> None:
    """The operations table of ADR 0008 has five cells per row: none of them is a table."""
    assert documented_tables(
        "| `tasks` | `seq`, `id` |\n| `queue` | PLANNING | QUEUED | x | — |"
    ) == {"tasks": ("seq", "id")}
