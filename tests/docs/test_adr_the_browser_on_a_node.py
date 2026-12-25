"""ADR 0075 — the browser of ELA on a node (M13.11, stratum S1) — held to the tree: a proposal until
the proof by hand of its branch, the table of the gaps of today and the version of the Guardian,
the ADRs it revises saying so on their state line and no other, and its row in the index.

**The table of today's gaps moves here from ADR 0071** (answer 281): ``ON_A_NODE`` is a gap of
M13.11's, and ADR 0071's test keeps the table of its day.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from ela.permissions import GAPS, POLICY_VERSION
from tests.docs.test_adr_a_closing_has_a_limit import (
    revised_by_the_list,
    revised_by_their_state,
    status_of,
)
from tests.docs.test_adr_policies import documented_gaps

ROOT: Final = Path(__file__).resolve().parents[2]
ADRS: Final = ROOT / "docs" / "adr"
ADR_PATH: Final = ADRS / "0075-the-browser-on-a-node.md"
REVISED_MARK: Final = "**Rivista da ADR 0075 (M13.11)**"
REVISED: Final[frozenset[str]] = frozenset(
    {
        "0017",
        "0019",
        "0038",
        "0040",
        "0048",
        "0052",
        "0054",
        "0062",
        "0066",
        "0068",
        "0070",
        "0071",
        "0072",
        "0074",
    }
)
"""What the commits of S1 revise so far: each section that arrives with its code brings its own."""


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    """217: born «Proposta» with the code of its stratum, «Accettata» with a commit of its own after
    the proof passed on the last commit of the branch."""
    assert status_of(adr_text()).strip().startswith("**Proposta** il **2026-12-10**")


def test_the_gaps_of_today_are_the_code_s_in_their_order() -> None:
    """The table of the predicate, taken over from ADR 0071: ``ON_A_NODE`` beside ``ELSEWHERE``."""
    assert documented_gaps(adr_text()) == [gap.value for gap in GAPS]
    assert "| 6 | `ON_A_NODE` |" in adr_text()


def test_the_version_is_the_code_s() -> None:
    assert POLICY_VERSION == "v0.6"
    assert f"**`POLICY_VERSION` passa da `v0.5` a `{POLICY_VERSION}`**" in adr_text()


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0075](0075-the-browser-on-a-node.md) | Il browser di ELA su un nodo: il Chrome "
        "installato di un PC Windows, senza account, con il verifier sul nodo | Proposta |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_a_revised_adr_that_does_not_say_so_is_found() -> None:
    """The negative case: a mark nobody wrote is not found on a state line."""
    assert revised_by_their_state("**Rivista da ADR 9999 (M0.0)**", ADR_PATH) == set()


def test_what_it_costs_is_said_aloud() -> None:
    """Answer 281: on the PC a gesture asks also where on the Mac a policy covers it, and the owner
    is M13.8."""
    text = " ".join(adr_text().split())

    assert (
        "**Il costo, a voce alta**: sul PC un gesto chiede anche dove sul Mac una policy lo copre"
        in text
    )
    assert "[M13.8](../milestones/M13.8.md)" in text


def test_the_boundary_of_a_read_and_its_refusal_are_the_code_s() -> None:
    """§5 (answer 273): the key of the order, the code of its refusal, the diagnostics row."""
    from ela.api.schemas import WorkOrderOut
    from ela.ports import NO_SITES

    text = " ".join(adr_text().split())

    assert "sites" in WorkOrderOut.model_fields
    assert NO_SITES == "node.no_sites" and f"`{NO_SITES}`" in text
    assert "«a read on a node stays within»" in text
    assert "**`browser.read_as_you` non si mescola**" in text


def test_the_question_of_a_gesture_on_a_node_and_the_chain_of_pages_are_the_code_s() -> None:
    """§6: the sentence of the page, the grammar of the name, the eighth filter."""
    from ela.devices import Refusal
    from ela.domain import NODE_NAME_PATTERN
    from ela.executive import UNSEEN_PAGE

    text = " ".join(adr_text().split())

    assert f"«{UNSEEN_PAGE}» (`UNSEEN_PAGE`)" in text
    assert "`NODE_NAME_PATTERN`" in text and "al più 64" in text and "{1,64}" in NODE_NAME_PATTERN
    assert f"`{Refusal.NO_PAGE_TO_CONTINUE.value}`" in text
    from ela.composition.settings import NODE_NAME_MOST, UNNAMED_MACHINE

    assert "`machine_name`" in text and f"una macchina senza nome è `{UNNAMED_MACHINE}`" in text
    assert NODE_NAME_MOST == 64 and "{1,64}" in NODE_NAME_PATTERN


def test_the_remembered_version_is_written_with_its_code_and_its_file() -> None:
    from ela.composition.node import CHROME_VERSION_FILE
    from ela.ports import CHROME_CHANGED

    text = ADR_PATH.read_text(encoding="utf-8")
    assert CHROME_CHANGED == "browser.chrome_changed" and f"`{CHROME_CHANGED}`" in text
    assert f"`{CHROME_VERSION_FILE}`" in text


def test_the_conseguenze_count_the_totals_of_today() -> None:
    """The pin on today's totals, taken over from ADR 0077 (M13.11 adds the seventy-seventh rule),
    moved on to ADR 0079 (its S2, the fortieth command): what this ADR saw, counted without what
    came after it."""
    import tomllib

    from ela.api.security import Kind
    from ela.permissions import production_catalogue
    from tests.architecture.rules import RULES
    from tests.docs.guided_ports import PROJECT_PORTS, ports_without
    from tests.docs.test_adr_cli import coded_commands, commands_after_0063
    from tests.docs.test_adr_composition import coded_routes, routes_after_0063
    from tests.docs.test_adr_placement import _rules_up_to

    conseguenze = ADR_PATH.read_text(encoding="utf-8").split("## Conseguenze", 1)[1]
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    assert "**settantasette**" in conseguenze and len(_rules_up_to(77)) == 77 < len(RULES)
    assert set(_rules_up_to(77)) - set(_rules_up_to(76)) == {"every-launch-is-named"}
    assert "**Regola di architettura 77**, `every-launch-is-named`" in conseguenze
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**trentasei**" in conseguenze and len(ports_without(PROJECT_PORTS)) == 36
    assert "**settantadue**" in conseguenze and len(coded_routes() - routes_after_0063()) == 72
    assert "**trentanove**" in conseguenze and len(coded_commands() - commands_after_0063()) == 39
    assert "**ventidue**" in conseguenze and len(production_catalogue().specs()) == 22
    assert "**sei**" in conseguenze and len(Kind) == 6


def test_the_debt_of_adr_0066_is_paid_where_stato_reads_it() -> None:
    """§9: the heading STATO reads a payment from (``PAID`` of ``scripts/generate_stato.py``)."""
    text = ADR_PATH.read_text(encoding="utf-8")

    assert "### 9. Il debito di ADR 0066 §10, saldato" in text
    assert "saldato da ADR 0075 §9" in (ROOT / "docs" / "STATO.md").read_text(encoding="utf-8")


def test_the_story_of_the_conformance_is_named_by_its_key() -> None:
    """§2: the fifteenth story, by the key the driver holds."""
    from tests.conformance.driver import STORIES

    story = "what_the_browser_reads_on_the_node_is_verified_there"
    assert story in STORIES and f"`{story}`" in ADR_PATH.read_text(encoding="utf-8")
