"""ADR 0085: the work of a project goes to GitHub (M14.7).

Born «Proposta» with the code it describes, and accepted on 2026-12-29 with the proof by hand.

The tables are the code's, both ways; the totals are
today's, and every ADR before it keeps the ones it saw; what it does not do is written, and is true
of the code.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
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
ADR_PATH: Final = ADRS / "0085-the-work-goes-to-github.md"
SRC: Final = ROOT / "src" / "ela"
REVISED_MARK: Final = "**Rivista da ADR 0085 (M14.7)**"
REVISED: Final[frozenset[str]] = frozenset({"0043", "0062", "0071"})

FACT_ROW: Final = re.compile(r"^\| `([A-Z_]+)` \| ([^|]+) \| [^|]+ \|$", re.M)
CAUSE_ROW: Final = re.compile(r"^\| `([A-Z_]+)` \| ([^|]+) \| `(project\.\w+)` \| [^|]+ \|$", re.M)
CODE_ROW: Final = re.compile(r"^\| `(project\.\w+)` \| [^|]+ \| [^|]+ \|$", re.M)
TOOL_ROW: Final = re.compile(r"^\| `(github\.\w+)` \| `(\w+)` \| `([\w-]+)` \| (sì|no) \| ", re.M)


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int, text: str | None = None) -> str:
    """The text of §``number``, up to the next heading."""
    return (text or adr_text()).split(f"\n### {number}. ", 1)[1].split("\n#", 1)[0]


def prose(text: str) -> str:
    return " ".join(text.split())


def facts(text: str | None = None) -> dict[str, str]:
    """The facts it adds. The test of ADR 0084 holds the two tables together to the domain's."""
    return dict(FACT_ROW.findall(section(5, text)))


def causes(text: str | None = None) -> dict[str, tuple[str, str]]:
    return {cause: (who, code) for cause, who, code in CAUSE_ROW.findall(section(6, text))}


def codes(text: str | None = None) -> set[str]:
    return set(CODE_ROW.findall(section(5, text)))


def says(text: str | None = None) -> list[str]:
    return [said for said, _ in FACT_ROW.findall(section(8, text))]


# ----------------------------------------------------------------------------------------
# Its state, and its place among the others
# ----------------------------------------------------------------------------------------


def test_it_is_accepted_with_the_proof_by_hand_and_says_when_it_was_proposed() -> None:
    said = " ".join(status_of(adr_text()).split())

    assert said.startswith("**Accettata** il **2026-12-29**")
    assert "Proposta dal **2026-12-27**" in said


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0085](0085-the-work-goes-to-github.md) | Il lavoro di un progetto va su GitHub: una "
        "chiave, un branch, e un sì | Accettata |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_every_section_the_code_names_is_there() -> None:
    there = {int(number) for number in re.findall(r"^### (\d+)\. ", adr_text(), re.M)}
    named: set[int] = set()
    for folder in (SRC, ROOT / "tests"):
        for path in folder.rglob("*.py"):
            text = " ".join(path.read_text("utf-8").split())
            for said in re.findall(r"ADR 0085 (§\d+(?:(?:-|, | and )§\d+)*)", text):
                numbers = [int(one) for one in re.findall(r"\d+", said)]
                named |= set(range(numbers[0], numbers[-1] + 1)) if "-" in said else set(numbers)

    assert named == there == set(range(1, 10))


# ----------------------------------------------------------------------------------------
# The tables, and the code
# ----------------------------------------------------------------------------------------


def test_the_tools_are_the_ones_of_production() -> None:
    from ela.tools.github import TOOL_NAMES, GitHubTool

    assert not GitHubTool.idempotent and not GitHubTool.relocatable
    assert {row[0]: row[1:] for row in TOOL_ROW.findall(section(2))} == {
        str(capability): (GitHubTool.__name__, name, "no")
        for capability, name in TOOL_NAMES.items()
    }


def test_what_the_checks_say_is_the_closed_list_with_one_yes_and_one_no() -> None:
    from ela.domain import SILENT, RemoteSays

    assert says() == [one.value for one in RemoteSays]
    asked = {said for said, _ in FACT_ROW.findall(section(8)) if f"| `{said}` |" in section(8)} - {
        "PASSED",
        "FAILED",
        "ABSENT",
    }
    assert asked == {one.value for one in SILENT}


def test_the_numbers_it_writes_are_the_ones_of_the_code() -> None:
    from ela.executive import moves, remote, sending
    from ela.infrastructure.github import host

    checks, key = prose(section(8)), prose(section(3))

    assert remote.START_IN.total_seconds() == 600 and "in **dieci minuti**" in checks
    assert remote.FINISH_IN.total_seconds() == 3_600 and "dopo **un'ora**" in checks
    assert sending.LOOK_EVERY == 20 and "ogni venti secondi" in checks
    assert sending._FAILED_MOST == 20 and "al più venti" in checks  # noqa: SLF001
    # The rule of the ten minutes: ten times the longest that was measured, up to five minutes.
    assert "quarantotto push" in checks and "al più dopo trentuno secondi" in checks
    assert remote.START_IN.total_seconds() == -(-31 * 10 // 300) * 300
    assert moves.AGAIN_AFTER.total_seconds() == 300 and "riprova dopo cinque minuti" in section(5)
    assert host._SECONDS == 30 and "Una richiesta ha trenta secondi" in key  # noqa: SLF001
    assert host._PACK_SECONDS == 600 and "un pacco dieci minuti" in key  # noqa: SLF001
    assert host._READ_MOST == 20_000_000 and "oltre venti milioni di byte" in key  # noqa: SLF001


def test_the_words_of_the_title_are_the_ones_it_writes() -> None:
    from ela.executive.remote import IN_PROGRESS

    assert f"«{IN_PROGRESS.strip()}»" in section(6) and f"«{IN_PROGRESS.strip()}»" in section(9)


def test_when_a_policy_is_not_enough_has_a_row_for_each_reason_of_the_code() -> None:
    from ela.executive.sending import _beyond
    from ela.ports import RemoteRepository, ToSend

    private, public = (RemoteRepository("me/page", one, "main") for one in (True, False))
    rows = [one for one in section(4).splitlines() if one.startswith(("| il ", "| là ", "| un "))]

    assert _beyond(private, None) is None and _beyond(private, ToSend(1)) is None
    reasons = {
        _beyond(public, None),
        _beyond(private, ToSend(1, yours=1)),
        _beyond(private, ToSend(1, with_keys=("a" * 40,))),
    }
    assert None not in reasons and len(rows) == len(reasons) == 3


@pytest.mark.parametrize(
    ("read", "old", "new"),
    [
        (facts, "| `WORK_PUSHED` | di ELA |", "| `WORK_SENT` | di ELA |"),
        (causes, "| `BRANCH_MOVED` | ELA |", "| `BRANCH_MOVED` | la sessione |"),
        (codes, "| `project.github_busy` |", "| `project.github_tired` |"),
        (says, "| `ABSENT` |", "| `MISSING` |"),
    ],
)
def test_a_row_that_is_not_the_code_s_is_found(
    read: Callable[..., object], old: str, new: str
) -> None:
    """The negative case of the tables: one word changed, and they differ."""
    assert old in adr_text()
    assert read(adr_text().replace(old, new)) != read()


# ----------------------------------------------------------------------------------------
# The totals of today
# ----------------------------------------------------------------------------------------


def test_the_totals_are_the_ones_of_the_tree() -> None:
    """The pin on today's totals, taken over from ADR 0084: it moves to the ADR that changes
    them."""
    from ela.api.security import Kind
    from ela.permissions import production_catalogue
    from tests.architecture.rules import RULES
    from tests.contracts.protocols import port_protocols
    from tests.docs.test_adr_cli import coded_commands
    from tests.docs.test_adr_composition import coded_routes
    from tests.docs.test_adr_placement import _rules_up_to

    conseguenze = adr_text().split("## Conseguenze", 1)[1]
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    assert "**ottantadue**" in conseguenze and len(_rules_up_to(82)) == 82 <= len(RULES)
    mine = {"github-is-reached-by-one-adapter", "what-a-step-says-of-github-is-only-compared"}
    assert set(_rules_up_to(82)) - set(_rules_up_to(80)) == mine
    assert "**Regola di architettura 81**, `github-is-reached-by-one-adapter`" in adr_text()
    assert (
        "**Regola di architettura 82**, `what-a-step-says-of-github-is-only-compared`" in adr_text()
    )
    assert "**quarantuno**" in conseguenze and len(tuple(port_protocols())) == 41
    assert "**centoventidue**" in conseguenze and len(coded_routes()) == 122
    assert "**sessantuno**" in conseguenze and len(coded_commands()) == 61
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**ventotto**" in conseguenze and len(production_catalogue().specs()) == 28
    assert "**sei**" in conseguenze and len(Kind) == 6
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    packages = makefile.split("CRITICAL_PACKAGES = ", 1)[1].split("\n\n", 1)[0]
    assert "ela.infrastructure.github" in packages.replace("\\\n", " ").split()
    assert "**`ela.infrastructure.github` è il diciassettesimo di `CRITICAL_PACKAGES`**" in prose(
        conseguenze
    )
