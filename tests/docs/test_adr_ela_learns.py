"""ADR 0088: ELA learns from what is said (M15.4, the second block).

Born «Proposta» before its code, which comes in pieces; what it writes is held from the piece that
makes it true. The totals are the code's of today, where this ADR changed them.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from tests.docs.test_adr_a_closing_has_a_limit import (
    revised_by_the_list,
    revised_by_their_state,
    status_of,
)

ROOT: Final = Path(__file__).resolve().parents[2]
ADRS: Final = ROOT / "docs" / "adr"
ADR_PATH: Final = ADRS / "0088-ela-learns-from-what-is-said.md"


REVISED_MARK: Final = "**Rivista da ADR 0088 (M15.4)**"
REVISED: Final[frozenset[str]] = frozenset({"0018", "0049", "0054", "0058", "0084", "0087"})


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int) -> str:
    """The text of §``number``, up to the next heading, on one line."""
    return " ".join(adr_text().split(f"\n### {number}. ", 1)[1].split("\n#", 1)[0].split())


def conseguenze() -> str:
    return " ".join(adr_text().split("## Conseguenze", 1)[1].split())


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    assert status_of(adr_text()).strip().startswith("**Proposta**")


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_every_section_the_code_names_is_there() -> None:
    there = {int(number) for number in re.findall(r"^### (\d+)\. ", adr_text(), re.M)}
    named: set[int] = set()
    for folder in (ROOT / "src" / "ela", ROOT / "tests"):
        for path in folder.rglob("*.py"):
            text = " ".join(path.read_text("utf-8").split())
            for said in re.findall(r"ADR 0088 (§\d+(?:(?:, | and )§\d+)*)", text):
                named |= {int(one) for one in re.findall(r"\d+", said)}

    assert named <= there == set(range(1, 11))


def test_the_numbers_it_writes_are_the_ones_of_the_code() -> None:
    from ela.executive import errands
    from ela.memory import book, hand, sources

    again = [one.total_seconds() for one in errands.AGAIN_AFTER]
    assert again == [60, 600] and "la seconda dopo un minuto, la terza dopo dieci" in section(1)
    assert errands.LOOKS_AGAIN.total_seconds() == 3600 and "lo riguarda ogni ora" in section(1)
    assert book.MOST_NEAR == 8 and "sono i primi otto che l'indice trova" in section(5)
    assert hand.MOST_ALWAYS == 8 and "non lo dà a più di otto" in section(8)
    assert sources.MOST_WAITING == 20 and "ne aspettano anche venti" in section(9)


def test_its_day_is_the_one_its_capabilities_are_born_on() -> None:
    from ela.permissions import memory_learn, memory_supersede

    (day,) = re.findall(r"^- \*\*Data:\*\* (\S+)", adr_text(), re.M)
    for born in (memory_learn(), memory_supersede()):
        assert born.created_at == datetime.fromisoformat(day).replace(tzinfo=UTC)


def test_its_rules_bring_them_to_the_ones_of_today() -> None:
    from tests.architecture.rules import RULES
    from tests.docs.test_adr_placement import _rules_up_to

    assert "**novantuno**" in conseguenze() and len(RULES) == 91
    mine = set(RULES) - set(_rules_up_to(88))
    assert mine == {
        "only-the-engine-writes-an-errand",
        "ela-learns-through-named-doors",
        "the-memory-tools-reach-a-closed-list",
    }
    for name in mine:
        assert f"`{name}`" in adr_text(), name


def test_its_ports_bring_them_to_the_ones_of_today() -> None:
    from tests.contracts.protocols import port_protocols

    assert "**quarantacinque**" in conseguenze() and len(tuple(port_protocols())) == 45


def test_its_capability_brings_them_to_the_ones_of_today() -> None:
    from ela.permissions import MEMORY_LEARN, MEMORY_SUPERSEDE, production_catalogue

    specs = production_catalogue().specs()
    assert "**trenta**" in conseguenze() and len(specs) == 30
    assert [one.id for one in specs if one.references] == [MEMORY_LEARN, MEMORY_SUPERSEDE]


def test_nobody_gives_ela_a_source_and_nobody_says_yes_in_block_2a() -> None:
    """§4 and §7 say that the two lists are empty, and rule 90 has no door but the memory's own: the
    day it has one, they are written again."""
    from tests.architecture.rules import CONSTANTS, EXEMPTION

    doors = [
        one.name
        for one in CONSTANTS
        if one.rule == "ela-learns-through-named-doors" and one.kind == EXEMPTION
    ]

    assert "nella 2A è vuoto" in section(4) and "**vuoti nella 2A**" in conseguenze()
    assert doors == ["MEMORY_DIR"]


LOW: Final = {
    "c'è il sì della persona": {
        "tests/memory/test_without_a_yes.py": (
            "test_without_a_yes_to_the_words_of_today_every_method_refuses",
        ),
        "tests/composition/test_learning_leaves_no_word.py": (
            "test_without_the_yes_the_composed_ela_makes_nothing_of_it",
        ),
        "tests/executive/test_learning_is_a_task.py": (
            "test_before_the_words_are_asked_for_nothing_is_decided",
            "test_before_the_sending_nothing_leaves_and_nothing_is_paid",
            "test_when_it_comes_back_it_teaches_nothing",
        ),
    },
    "esce solo verso il fornitore del modello": {
        "tests/architecture/rules.py": ("check_the_memory_tools_reach_a_closed_list",),
        "tests/executive/test_learning_and_the_month.py": (
            "test_without_room_it_waits_and_nothing_is_reserved",
        ),
    },
    "scrive solo nella memoria": {
        "tests/composition/test_learning_leaves_no_word.py": (
            "test_what_ela_learns_changes_its_memory_and_its_database_and_nothing_else",
        ),
    },
}
"""What makes the two capabilities LOW (§6), and what proves each: a row with no proof is a word."""


def test_each_of_the_three_things_that_make_it_low_has_its_proofs() -> None:
    rows = re.findall(r"^\| ((?:c'è|esce|scrive) [^|]*) \|", adr_text(), re.M)
    assert len(rows) == len(LOW) == 3
    for said, proofs in LOW.items():
        assert [row for row in rows if row.startswith(said)], said
        for file, names in proofs.items():
            text = (ROOT / file).read_text(encoding="utf-8")
            for name in names:
                assert re.search(rf"^(?:async )?def {name}\(", text, re.M), f"{file}: {name}"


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
