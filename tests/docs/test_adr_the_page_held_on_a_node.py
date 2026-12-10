"""ADR 0082: the page held on a node between two steps (M13.11, S4; and M13.10c, its first section).

Born «Proposta» with the code of S4 (217), its sections arriving with the code they describe; the
ADRs it revises say so on their state line, and no other does; the names it writes are the code's.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from tests.docs.test_adr_a_closing_has_a_limit import (
    revised_by_the_list,
    revised_by_their_state,
    status_of,
)

ROOT: Final = Path(__file__).resolve().parents[2]
ADRS: Final = ROOT / "docs" / "adr"
ADR_PATH: Final = ADRS / "0082-the-page-held-on-a-node.md"
REVISED_MARK: Final = "**Rivista da ADR 0082 (M13.11)**"
REVISED: Final[frozenset[str]] = frozenset({"0065"})


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    assert status_of(adr_text()).strip().startswith("**Proposta** il **2026-12-10**")


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0082](0082-the-page-held-on-a-node.md) | La pagina tenuta su un nodo fra due step "
        "| Proposta |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_its_first_section_is_the_repair_of_m13_10c() -> None:
    """§1: the grant of the question, by its ``approval_id``; a yes not spent yet lasts until the
    question expires — the room's own code says the same words."""
    source = (ROOT / "src" / "ela" / "executive" / "pages.py").read_text(encoding="utf-8")
    milestone = (ROOT / "docs" / "milestones" / "M13.10c.md").read_text(encoding="utf-8")

    assert "`approval_id`" in adr_text() and "one.approval_id == last.id" in source
    assert "M13.10c" in adr_text() and "ADR 0082" in milestone
