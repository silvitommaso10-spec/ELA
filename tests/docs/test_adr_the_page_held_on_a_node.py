"""ADR 0082: the page held on a node between two steps (M13.11, S4; and M13.10c, its first section).

Born «Proposta» with the code of S4 (217), its sections arriving with the code they describe; the
ADRs it revises say so on their state line, and no other does; the names it writes are the code's.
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
ADR_PATH: Final = ADRS / "0082-the-page-held-on-a-node.md"
REVISED_MARK: Final = "**Rivista da ADR 0082 (M13.11)**"
REVISED: Final[frozenset[str]] = frozenset({"0017", "0019", "0038", "0039", "0065", "0075", "0090"})
TOOLS_TABLE: Final = "I codici che i tool aggiungono a quelli che gli ADR di prima scrivono:"
ADDED_ROW: Final = re.compile(r"^\| `([a-z_.]+)` \| (.+) \|$", re.M)


def added_codes() -> dict[str, frozenset[str]]:
    """The codes a tool adds to those the ADRs before wrote (§2), by capability."""
    table = adr_text().split(TOOLS_TABLE, 1)[1].split("\n\n", 2)[1]
    return {
        name: frozenset(re.findall(r"`([\w.]+)`", cells))
        for name, cells in ADDED_ROW.findall(table)
    }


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
    """§1: the grant of the question, by its ``approval_id``; a yes not spent yet lasts what its
    grant will, from the answer (377; ADR 0090), by the duration the composition gives the two —
    the room's own code says the same words."""
    source = (ROOT / "src" / "ela" / "executive" / "pages.py").read_text(encoding="utf-8")
    root = (ROOT / "src" / "ela" / "composition" / "root.py").read_text(encoding="utf-8")
    milestone = (ROOT / "docs" / "milestones" / "M13.10c.md").read_text(encoding="utf-8")

    assert "`approval_id`" in adr_text() and "one.approval_id == last.id" in source
    assert "`responded_at + ttl`" in adr_text()
    assert "return end_of_a_yes(last.responded_at, self._authorization_ttl)" in source
    assert "`settings.core.authorization_ttl`" in adr_text()
    # The room of the pages, the executor, and the room of the projects (M14.7, decision 215).
    assert root.count("authorization_ttl=settings.core.authorization_ttl,") == 3
    assert "M13.10c" in adr_text() and "ADR 0082" in milestone


def test_the_codes_it_adds_are_the_tools_that_give_them(tmp_path: Path) -> None:
    """Every tool of production that gives ``browser.page_moved`` has its row, and no other."""
    from ela.tools.browser import PAGE_MOVED
    from tests.tools.test_stop_points import _production

    tools, _, _ = _production(tmp_path)
    giving = {str(tool.capability_id) for tool in tools.tools() if PAGE_MOVED in tool.error_codes}

    assert added_codes() == {name: frozenset({PAGE_MOVED}) for name in giving}
    assert giving == {
        "browser.read",
        "browser.act",
        "browser.read_as_you",
        "browser.act_as_you",
    }


def test_the_stories_it_names_are_the_seven_of_s4() -> None:
    from tests.conformance.driver import STORIES

    assert len(STORIES) == 23
    for story in STORIES[16:23]:
        assert f"`{story}`" in adr_text(), story
