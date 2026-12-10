"""ADR 0080: the stop on a node, the question before the point (M13.11, the layer of the stop).

Born «Proposta» with the code of its layer (217), its sections arriving with the code they
describe; the ADRs it revises say so on their state line, and no other does; the names it writes
are the code's.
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
ADR_PATH: Final = ADRS / "0080-the-stop-on-a-node.md"
REVISED_MARK: Final = "**Rivista da ADR 0080 (M13.11)**"
REVISED: Final[frozenset[str]] = frozenset({"0023"})


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    assert status_of(adr_text()).strip().startswith("**Proposta** il **2026-12-10**")


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0080](0080-the-stop-on-a-node.md) | La fermata fino al nodo: la domanda prima del "
        "punto | Proposta |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_the_names_it_writes_are_the_code_s() -> None:
    from ela.api.schemas import RenewedOut, WorkRenewIn
    from ela.ports import NODE_UNANSWERED, QUESTION, CoreUnanswered, TaskStop

    text = " ".join(adr_text().split())

    assert set(RenewedOut.model_fields) == {"assignment_id", "expires_at", "stopped"}
    assert "question" in WorkRenewIn.model_fields and "`question`" in text
    assert NODE_UNANSWERED == "node.unanswered" and f"`{NODE_UNANSWERED}`" in text
    assert QUESTION == "the question"
    assert CoreUnanswered.__name__ in text and callable(TaskStop.asked)
    assert "`tasks.ending.ended`" in text
