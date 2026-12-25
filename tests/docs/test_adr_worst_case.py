"""ADR 0077 (M14.1c): the worst case always has an amount — held to the tree.

The branch it takes away is gone from the code: the type of ``WorstCase.amount``, the codes of the
cap, the two rules the fail-safe now stands on, named with their numbers; the marks it writes on the
«Stato:» lines of the ADRs it revises; its row in the index; and the totals of today — the pin moves
here from ADR 0068, because this ADR changes them. The sentences of a denial of today, its §4, are
held by ``tests/docs/test_adr_spending.py``, beside the ones of ADR 0057 they replace.
"""

from __future__ import annotations

import re
import tomllib
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from ela.domain import WorstCase

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs" / "adr"
ADR_PATH = ADRS / "0077-the-worst-case-always-has-an-amount.md"
INDEX_ROW = re.compile(
    r"^\| \[0077\]\(0077-the-worst-case-always-has-an-amount\.md\) \| (.+?) \| (.+?) \|$",
    re.MULTILINE,
)
REVISED = {
    "0057-spending-cap.md": "**Rivista da ADR 0077 (M14.1c)** il 2026-12-02",
    "0060-guided-browser.md": "**Rivista da ADR 0077 (M14.1c)** il 2026-12-02",
}


def text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def status_of(adr: str) -> str:
    return adr.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


CI_RUN = "46903637027"
JOBS = ("143539701572", "143539701130", "143550873220", "143539701674")
"""Ubuntu, Windows, macOS at its second attempt, and the macOS job of the first attempt that never
started."""


def test_it_is_accepted_after_the_proof_of_its_branch() -> None:
    """Decisions 30 and 39: a proposal with the code, accepted after the proof of the branch passed,
    in a commit of its own; its state line says the hand of the proof saw nothing of it, which runs
    hold it, by id, and what changed after them."""
    said = " ".join(status_of(text()).split())

    assert said.startswith("**Accettata** il **2026-12-02**")
    assert "`~/Downloads/prova-m13.14b-20261202-183441.txt`: 6 PASSATI al primo giro" in said
    assert "**La mano della prova non ha visto niente di lui**" in said
    assert f"CI {CI_RUN} a `3386bd0`" in said
    for job in JOBS:
        assert job in said, job
    assert "dopo quei giri sono cambiati solo `docs/` e `tests/`" in said
    found = INDEX_ROW.search((ADRS / "README.md").read_text(encoding="utf-8"))
    assert found is not None and found.group(2) == "Accettata"


def test_the_branch_it_takes_away_is_gone_from_the_code() -> None:
    from ela.executive.spending import SpendingCode

    with pytest.raises(ValidationError):
        WorstCase.model_validate(
            {"amount": None, "model": "m", "input_tokens": 1, "output_tokens": 1}
        )
    assert WorstCase(amount=Decimal(0), model="m", input_tokens=1, output_tokens=1).amount == 0
    assert "UNPRICED" not in SpendingCode.__members__


def test_the_rules_it_stands_on_are_registered_with_their_numbers() -> None:
    from tests.architecture.rules import RULES
    from tests.docs.test_adr_placement import _rules_up_to

    said = " ".join(text().split())
    assert "la regola di architettura **76**, `a-model-is-born-in-models`" in said
    assert "**Regola di architettura 76**, `a-model-is-born-in-models`" in said
    assert set(_rules_up_to(76)) - set(_rules_up_to(75)) == {"a-model-is-born-in-models"}
    assert set(_rules_up_to(75)) - set(_rules_up_to(74)) == {"the-product-calls-itself-ela"}
    assert "la 75, `the-product-calls-itself-ela`, è di M13.14b" in said
    assert len(RULES) >= 76


def test_the_adrs_it_revises_carry_the_mark() -> None:
    for name, mark in REVISED.items():
        assert mark in status_of((ADRS / name).read_text(encoding="utf-8")), name


def test_the_conseguenze_count_the_totals_of_today() -> None:
    """The pin on today's totals, taken over from ADR 0068 (M13.14b adds the seventy-fifth rule
    without an ADR, and M14.1c the seventy-sixth), moved on to ADR 0075 (M13.11, the seventy-
    seventh): what this ADR saw, counted without what came after it."""
    from ela.api.security import Kind
    from ela.permissions import production_catalogue
    from tests.architecture.rules import RULES
    from tests.docs.guided_ports import PROJECT_PORTS, ports_without
    from tests.docs.test_adr_cli import coded_commands, commands_after_0063
    from tests.docs.test_adr_composition import coded_routes, routes_after_0063

    conseguenze = text().split("## Conseguenze", 1)[1]
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    from tests.docs.test_adr_placement import _rules_up_to

    assert "**settantasei**" in conseguenze and len(_rules_up_to(76)) == 76 < len(RULES)
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**trentasei**" in conseguenze and len(ports_without(PROJECT_PORTS)) == 36
    assert "**settantadue**" in conseguenze and len(coded_routes() - routes_after_0063()) == 72
    assert "**trentanove**" in conseguenze and len(coded_commands() - commands_after_0063()) == 39
    assert "**ventidue**" in conseguenze and len(production_catalogue().specs()) == 22
    assert "**sei**" in conseguenze and len(Kind) == 6
