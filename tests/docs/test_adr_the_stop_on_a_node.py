"""ADR 0080: the stop on a node, the question before the point (M13.11, the layer of the stop).

Born «Proposta» with the code of its layer (217), its sections arriving with the code they
describe; the ADRs it revises say so on their state line, and no other does; the names it writes
are the code's.
"""

from __future__ import annotations

import re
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
REVISED: Final[frozenset[str]] = frozenset({"0023", "0038", "0054"})
TOOLS_TABLE: Final = "I codici che i tool aggiungono a quelli che gli ADR di prima scrivono:"
NUMBERS_TABLE: Final = "I numeri che i tool aggiungono a quelli che gli ADR di prima scrivono:"
ADDED_ROW: Final = re.compile(r"^\| `([a-z_.]+)` \| (.+) \|$", re.M)


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def _added(heading: str) -> dict[str, frozenset[str]]:
    table = adr_text().split(heading, 1)[1].split("\n\n", 2)[1]
    return {
        name: frozenset(re.findall(r"`([\w.]+)`", cells))
        for name, cells in ADDED_ROW.findall(table)
    }


def added_codes() -> dict[str, frozenset[str]]:
    """The codes a tool adds to those the ADRs before wrote (§4), by capability: read by the tests
    of those ADRs, whose rows stay as they were."""
    return _added(TOOLS_TABLE)


def added_numbers() -> dict[str, frozenset[str]]:
    """The numbers a tool adds to those the ADRs before wrote (§4; 354), by capability: read as the
    codes are."""
    return _added(NUMBERS_TABLE)


def test_the_numbers_it_adds_are_those_of_the_tools_that_ask(tmp_path: Path) -> None:
    """354: a row for every tool of production whose half on a node is the question, with the two
    numbers of a node, and no other row."""
    from ela.ports import NODE_NUMBERS, QUESTION
    from tests.tools.test_stop_points import _production

    tools, _, _ = _production(tmp_path)
    asking = {
        str(tool.capability_id) for tool in tools.tools() if tool.stop_point.on_a_node == QUESTION
    }

    assert added_numbers() == {name: NODE_NUMBERS for name in asking}


def test_the_codes_it_adds_are_the_tools_that_give_them(tmp_path: Path) -> None:
    """Every tool of production that gives ``node.unanswered`` has its row, and every row is such
    a tool: the two that act and ask (§3, §4) — not an upload, which acts and does not travel."""
    from ela.ports import NODE_UNANSWERED
    from tests.tools.test_stop_points import _production

    tools, _, _ = _production(tmp_path)
    giving = {
        str(tool.capability_id) for tool in tools.tools() if NODE_UNANSWERED in tool.error_codes
    }

    assert added_codes() == {name: frozenset({NODE_UNANSWERED}) for name in giving}
    assert giving == {"browser.act", "browser.act_as_you"}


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


def test_the_story_it_names_is_the_sixteenth_of_the_contract() -> None:
    from tests.conformance.driver import STORIES

    assert STORIES[15] == "the_stop_reaches_the_node_before_the_point"
    assert f"`{STORIES[15]}`" in adr_text() and "la sedicesima" in adr_text()


def test_the_rules_it_widens_are_the_code_s() -> None:
    """§6: rule 58 on the side of the node and for the reader of the end; rule 59, NodeStop."""
    from tests.architecture import rules

    text = " ".join(adr_text().split())

    assert "NodeStop" in rules.STOP_TYPES and "`NodeStop`" in text
    assert rules.THE_ANSWER == "_question" and f"`{rules.THE_ANSWER}`" in text
    assert rules.END_READER == "ended" and f"`{rules.END_READER}`" in text
    assert (
        str(rules.STOP_COMPOSER) == "executive/assignments.py"
        and "`executive/assignments.py`" in text
    )
