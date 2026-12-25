"""ADR 0079: the profile of ELA on a Windows node (M13.11, S2).

Born «Proposta» with the code of its stratum (217), its sections arriving with the code they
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
ADR_PATH: Final = ADRS / "0079-the-profile-on-a-node.md"
REVISED_MARK: Final = "**Rivista da ADR 0079 (M13.11)**"
REVISED: Final[frozenset[str]] = frozenset({"0024", "0063", "0068", "0074"})


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    assert status_of(adr_text()).strip().startswith("**Proposta** il **2026-12-10**")


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0079](0079-the-profile-on-a-node.md) | Il profilo di ELA su un nodo Windows: la "
        "cartella, il Chrome installato, la finestra del login | Proposta |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_the_names_it_writes_are_the_code_s() -> None:
    from ela.infrastructure.machine.account import MEASURED, NOT_SAID
    from ela.infrastructure.machine.holders import ELA_LOCK, LOCKFILE
    from ela.infrastructure.machine.profile_folder import MADE
    from ela.tools import VERIFIED_ON_THE_NODE

    text = " ".join(adr_text().split())

    assert frozenset({"Darwin", "Windows"}) == MEASURED and "`MEASURED`" in text
    assert f"`{LOCKFILE}`" in text and f"`{ELA_LOCK}`" in text
    assert (
        "D:P"
        + "".join(
            sorted(MADE, key=["(A;OICI;FA;;;OW)", "(A;OICI;FA;;;SY)", "(A;OICI;FA;;;BA)"].index)
        )
        in text
    )
    assert {"browser.read_as_you", "browser.act_as_you"} <= {str(c) for c in VERIFIED_ON_THE_NODE}
    assert "`browser.login` resta sul Core" in text
    assert NOT_SAID == "the Restart Manager did not answer"


def test_the_conseguenze_count_the_totals_of_today() -> None:
    """The pin on today's totals, taken over from ADR 0075 (S2 adds the fortieth command): it moves
    to the ADR that changes them."""
    import tomllib

    from ela.api.security import Kind
    from ela.permissions import production_catalogue
    from tests.architecture.rules import RULES
    from tests.docs.guided_ports import PROJECT_PORTS, ports_without
    from tests.docs.test_adr_cli import coded_commands, commands_after_0063, commands_after_0079
    from tests.docs.test_adr_composition import coded_routes, routes_after_0063
    from tests.docs.test_adr_placement import _rules_up_to

    conseguenze = adr_text().split("## Conseguenze", 1)[1]
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    assert "**quaranta**" in conseguenze and len(coded_commands() - commands_after_0079()) == 40
    assert commands_after_0063() - commands_after_0079() == {"node window"}
    assert "**settantasette**" in conseguenze and len(_rules_up_to(77)) == 77 < len(RULES)
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**trentasei**" in conseguenze and len(ports_without(PROJECT_PORTS)) == 36
    assert "**settantadue**" in conseguenze and len(coded_routes() - routes_after_0063()) == 72
    assert "**ventidue**" in conseguenze and len(production_catalogue().specs()) == 22
    assert "**sei**" in conseguenze and len(Kind) == 6
