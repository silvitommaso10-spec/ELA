"""ADR 0087: the memory is in files of the person's (M15.4).

Born «Proposta» with the code it describes. The tables are the code's; the totals are today's, and
every ADR before it keeps the ones it saw; the numbers it writes are the ones ELA uses; and what the
view says of the one place is not in any text a person says yes to.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Final

import pytest

from tests.docs.test_adr_a_closing_has_a_limit import (
    revised_by_the_list,
    revised_by_their_state,
    status_of,
)

ROOT: Final = Path(__file__).resolve().parents[2]
ADRS: Final = ROOT / "docs" / "adr"
ADR_PATH: Final = ADRS / "0087-the-memory-in-the-files-of-the-person.md"
MILESTONE: Final = ROOT / "docs" / "milestones" / "M15.4.md"
SRC: Final = ROOT / "src" / "ela"
REVISED_MARK: Final = "**Rivista da ADR 0087 (M15.4)**"

CODE_ROW: Final = re.compile(r"^\| `(memory\.\w+)` \| `(\w+)` \| ([^|]+) \|$", re.M)
FAILURE_ROW: Final = re.compile(r"^\| ([^|]+) \| `(\w+)` \| `(\d{3})` \|$", re.M)


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int) -> str:
    """The text of §``number``, up to the next heading, on one line."""
    return " ".join(adr_text().split(f"\n### {number}. ", 1)[1].split("\n#", 1)[0].split())


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    assert status_of(adr_text()).strip().startswith("**Proposta** dal 2026-12-28")


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        f"| [0087]({ADR_PATH.name}) | La memoria sta in file della persona: chi li scrive è uno "
        "solo, la sua mano vince, e ciò che dimentica non torna | Proposta |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == {"0043", "0044"}
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_every_section_the_code_names_is_there() -> None:
    there = {int(number) for number in re.findall(r"^### (\d+)\. ", adr_text(), re.M)}
    named: set[int] = set()
    for folder in (SRC, ROOT / "tests"):
        for path in folder.rglob("*.py"):
            text = " ".join(path.read_text("utf-8").split())
            for said in re.findall(r"ADR 0087 (§\d+(?:(?:, | and )§\d+)*)", text):
                named |= {int(one) for one in re.findall(r"\d+", said)}

    assert named == there == set(range(1, 9))


def test_the_code_it_adds_is_the_wire_s_and_the_failures_are_the_api_s() -> None:
    from ela.api.app import FAILURES
    from ela.ports import WireCode

    text = adr_text().split("\n### 8. ", 1)[1].split("\n## ", 1)[0]
    ((code, member, _),) = CODE_ROW.findall(text)
    mine = {
        failure.exception.__name__: str(failure.status)
        for failure in FAILURES
        if failure.code is WireCode.MEMORY_REFUSED
    }

    assert WireCode[member] == code == "memory.refused"
    assert {error: status for _, error, status in FAILURE_ROW.findall(text)} == mine
    assert mine == {"MemoryRefused": "409", "MemoryNotLocalError": "403"}


def test_the_numbers_it_writes_are_the_ones_of_the_code() -> None:
    from ela.memory import FIXED, OUT_FOR, WAIT, hand

    assert WAIT.total_seconds() == 600 and "«dimentica» dopo dieci minuti" in section(3)
    assert hand.MOST_AT_ONCE == 3 and "Più di tre insieme" in section(3)
    assert OUT_FOR.total_seconds() == 1 and "Resta un secondo, si riguarda" in section(4)
    assert len(FIXED) == 7 and "tranne i sette che ELA fa nascere" in section(5)
    sets = sorted((ROOT / "tests" / "memory").glob("sentences_*.json"))
    assert len(sets) == 2 and "Due corpi" in section(6)
    each = [len(json.loads(one.read_text(encoding="utf-8"))) for one in sets]
    assert each == [160, 160] and "Due corpi di 160 frasi" in section(6)


def test_what_it_says_of_the_folder_is_what_the_configuration_does() -> None:
    from ela.composition.settings import MemorySettings

    assert "memory_dir" in MemorySettings.model_fields
    assert "`~/.ela/memoria`, o `ELA_MEMORY_DIR`: `0700`, file `0600`" in section(1)


@pytest.mark.parametrize("name", ["ONE_PLACE", "FOR_NOW"])
def test_what_will_change_is_said_outside_every_text_with_a_yes(name: str) -> None:
    """57b, c, and 164: the day the memory is in two places, and the day ELA looks at it, those
    sentences change, and nobody has to say yes again for it. In this block no text of the memory
    carries a yes; each sentence is a constant of its own, and no other module of ELA's writes
    it."""
    from ela.api import memory_words

    begins = " ".join(getattr(memory_words, name).split()[:6])
    writers = [
        path.relative_to(SRC).as_posix()
        for path in sorted(SRC.rglob("*.py"))
        if begins in " ".join(path.read_text("utf-8").split())
    ]

    assert writers == ["api/memory_words.py"]


def test_the_documents_quote_what_the_pages_say_for_now() -> None:
    """Decision 164: the sentence is a promise about ELA, and who reads a document reads the one
    who uses ELA reads."""
    from ela.api.memory_words import FOR_NOW

    for document in (ADR_PATH, MILESTONE):
        assert f"«{FOR_NOW}»" in " ".join(document.read_text("utf-8").split()), document.name


def test_the_totals_are_the_ones_of_the_tree() -> None:
    """The pin on today's totals, taken over from ADR 0085: it moves to the ADR that changes
    them. The rules are the ones of ADR 0088, since the same milestone."""
    from ela.api.security import Kind
    from ela.permissions import production_catalogue
    from tests.architecture.rules import RULES
    from tests.contracts.protocols import port_protocols
    from tests.docs.test_adr_cli import coded_commands
    from tests.docs.test_adr_composition import coded_routes
    from tests.docs.test_adr_placement import _rules_up_to

    conseguenze = " ".join(adr_text().split("## Conseguenze", 1)[1].split())
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    assert "**ottantotto**" in conseguenze and len(_rules_up_to(88)) == 88 <= len(RULES)
    mine = set(_rules_up_to(88)) - set(_rules_up_to(84))
    assert mine == {
        "the-memory-has-named-readers",
        "the-memory-asks-nobody",
        "one-hand-writes-the-memory",
        "the-memory-leaves-no-word-elsewhere",
    }
    for name in mine:
        assert f"`{name}`" in adr_text(), name
    assert "**quarantatré**" in conseguenze and len(tuple(port_protocols())) == 43
    assert "**centoquarantasette**" in conseguenze and len(coded_routes()) == 147
    assert "**sessantanove**" in conseguenze and len(coded_commands()) == 69
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**ventotto**" in conseguenze and len(production_catalogue().specs()) == 28
    assert "**sei**" in conseguenze and len(Kind) == 6
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    packages = makefile.split("CRITICAL_PACKAGES = ", 1)[1].split("\n\n", 1)[0]
    critical = packages.replace("\\\n", " ").split()
    assert critical[-1] == "ela.memory" and len(critical) == 18
    assert "**`ela.memory` è il diciottesimo di `CRITICAL_PACKAGES`**" in conseguenze


def test_the_rule_of_the_one_hand_knows_every_call_that_writes() -> None:
    """A call added to the port and not to the rule would be one anybody may make."""
    from ela.ports import MemoryFiles
    from tests.architecture.rules import MEMORY_WRITES

    calls = {one for one in vars(MemoryFiles) if not one.startswith("_")}
    assert calls - {"look", "read", "can_exchange"} == MEMORY_WRITES
