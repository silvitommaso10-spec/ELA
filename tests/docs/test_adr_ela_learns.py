"""ADR 0088: ELA learns from what is said (M15.4, the second block).

Born «Proposta» before its code, which comes in pieces; what it writes is held from the piece that
makes it true. The totals are the code's of today, where this ADR changed them.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from tests.docs.test_adr_a_closing_has_a_limit import status_of

ROOT: Final = Path(__file__).resolve().parents[2]
ADRS: Final = ROOT / "docs" / "adr"
ADR_PATH: Final = ADRS / "0088-ela-learns-from-what-is-said.md"


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int) -> str:
    """The text of §``number``, up to the next heading, on one line."""
    return " ".join(adr_text().split(f"\n### {number}. ", 1)[1].split("\n#", 1)[0].split())


def conseguenze() -> str:
    return " ".join(adr_text().split("## Conseguenze", 1)[1].split())


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    assert status_of(adr_text()).strip().startswith("**Proposta**")


def test_every_section_the_code_names_is_there() -> None:
    there = {int(number) for number in re.findall(r"^### (\d+)\. ", adr_text(), re.M)}
    named: set[int] = set()
    for folder in (ROOT / "src" / "ela", ROOT / "tests"):
        for path in folder.rglob("*.py"):
            text = " ".join(path.read_text("utf-8").split())
            for said in re.findall(r"ADR 0088 (§\d+(?:(?:, | and )§\d+)*)", text):
                named |= {int(one) for one in re.findall(r"\d+", said)}

    assert named <= there == set(range(1, 11))


def test_its_rules_bring_them_to_the_ones_of_today() -> None:
    from tests.architecture.rules import RULES
    from tests.docs.test_adr_placement import _rules_up_to

    assert "**ottantanove**" in conseguenze() and len(RULES) == 89
    mine = set(RULES) - set(_rules_up_to(88))
    assert mine == {"only-the-engine-writes-an-errand"}
    for name in mine:
        assert f"`{name}`" in adr_text(), name


def test_its_port_brings_them_to_the_ones_of_today() -> None:
    from tests.contracts.protocols import port_protocols

    assert "**quarantaquattro**" in conseguenze() and len(tuple(port_protocols())) == 44


def test_what_makes_a_capability_ela_s_own_is_what_the_catalogue_refuses() -> None:
    """§2 lists the ways out of a plan's arguments; each is a field of the specification."""
    from ela.domain import CapabilitySpec

    said = section(2).split("**Una capability con `references` è solo di ELA**", 1)[1]
    fields = {one for one in re.findall(r"`(\w+)`", said) if one in CapabilitySpec.model_fields}
    assert fields - {"references"} == {
        "prompt_arguments",
        "scoped_arguments",
        "policy_terms",
        "covers",
        "requires_authorization",
    }
