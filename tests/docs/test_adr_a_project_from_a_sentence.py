"""ADR 0084: a project, from the sentence to its last stage (M14.7).

Born «Proposta» with the code it describes, and accepted on 2026-12-29 with the proof by hand.

The tables are the code's, both ways, with what ADR 0085
added after them; the totals are the ones it saw; what it does not do yet is written, and is true
of the code.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Final, get_args

import pytest

from tests.docs.test_adr_a_closing_has_a_limit import (
    revised_by_the_list,
    revised_by_their_state,
    status_of,
)

ROOT: Final = Path(__file__).resolve().parents[2]
ADRS: Final = ROOT / "docs" / "adr"
ADR_PATH: Final = ADRS / "0084-a-project-from-a-sentence-to-its-last-stage.md"
SRC: Final = ROOT / "src" / "ela"
REVISED_MARK: Final = "**Rivista da ADR 0084 (M14.7)**"
REVISED: Final[frozenset[str]] = frozenset({"0043", "0044", "0049", "0058"})

FACT_ROW: Final = re.compile(r"^\| `([A-Z_]+)` \| ([^|]+) \| [^|]+ \|$", re.M)
DESK_ROW: Final = re.compile(r"^\| `(PLAN|WORK|CHECK)` \| `(\w+)` \| [^|]+ \|$", re.M)
CAUSE_ROW: Final = re.compile(r"^\| `([A-Z_]+)` \| ([^|]+) \| `(project\.\w+)` \| [^|]+ \|$", re.M)
CODE_ROW: Final = re.compile(r"^\| `(project\.\w+)` \| [^|]+ \|$", re.M)
TOOL_ROW: Final = re.compile(r"^\| `(project\.\w+)` \| `(\w+)` \| `([\w-]+)` \| (sì|no) \| ", re.M)


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int, text: str | None = None) -> str:
    """The text of §``number``, up to the next heading."""
    return (text or adr_text()).split(f"\n### {number}. ", 1)[1].split("\n#", 1)[0]


def prose(text: str) -> str:
    return " ".join(text.split())


def facts(text: str | None = None) -> dict[str, str]:
    return dict(FACT_ROW.findall(section(1, text)))


def desk(text: str | None = None) -> set[tuple[str, str]]:
    return set(DESK_ROW.findall(section(3, text)))


def causes(text: str | None = None) -> dict[str, tuple[str, str]]:
    return {cause: (who, code) for cause, who, code in CAUSE_ROW.findall(section(5, text))}


def codes(text: str | None = None) -> set[str]:
    return set(CODE_ROW.findall(section(6, text)))


# ----------------------------------------------------------------------------------------
# Its state, and its place among the others
# ----------------------------------------------------------------------------------------


def test_it_is_accepted_with_the_proof_by_hand_and_says_when_it_was_proposed() -> None:
    said = " ".join(status_of(adr_text()).split())

    assert said.startswith("**Accettata** il **2026-12-29**")
    assert "Proposta dal **2026-12-26**" in said


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0084](0084-a-project-from-a-sentence-to-its-last-stage.md) | Un progetto, dalla frase "
        "all'ultima tappa: i fatti, i due sì, il controllo | Accettata |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_every_section_the_code_names_is_there() -> None:
    there = {int(number) for number in re.findall(r"^### (\d+)\. ", adr_text(), re.M)}
    named = {
        int(number)
        for folder in (SRC, ROOT / "tests", ROOT / "migrations")
        for path in folder.rglob("*.py")
        for said in re.findall(r"ADR 0084 (§\d+(?:(?:-|, | and )§\d+)*)", path.read_text("utf-8"))
        for number in re.findall(r"\d+", said)
    }

    assert named == there == set(range(1, 11))


# ----------------------------------------------------------------------------------------
# The tables, and the code
# ----------------------------------------------------------------------------------------


def test_the_facts_are_the_closed_list_of_the_domain() -> None:
    from ela.domain import ProjectFact
    from tests.architecture.rules import KINDS_OF_THOSE_WORDS
    from tests.docs.test_adr_the_work_goes_to_github import facts as facts_after

    kinds = {one.model_fields["kind"].default for one in get_args(get_args(ProjectFact)[0])}
    all_of_them = facts() | facts_after()

    assert set(all_of_them) == kinds and not set(facts()) & set(facts_after())
    said = {kind for kind, who in all_of_them.items() if who == "dell'utente"}
    assert said == KINDS_OF_THOSE_WORDS


def test_what_each_trade_hands_over_is_what_its_desk_has() -> None:
    from ela.domain import TO_GITHUB, LegTrade
    from ela.infrastructure.machine.fences.desk import _OF_THE_TRADE

    assert set(_OF_THE_TRADE) == set(LegTrade) - TO_GITHUB, "no session goes to GitHub"
    assert desk() == {
        (trade.value, tool.name) for trade, tools in _OF_THE_TRADE.items() for tool in tools
    }


def test_the_causes_are_the_ones_of_the_code_with_who_asks_and_the_code_the_user_reads() -> None:
    from ela.domain import CAUSES_OF_ELA, QuestionCause
    from ela.executive.standing import CAUSES
    from tests.docs.test_adr_the_work_goes_to_github import causes as causes_after

    all_of_them = causes() | causes_after()

    assert not set(causes()) & set(causes_after())
    assert {cause: code for cause, (_, code) in all_of_them.items()} == {
        cause.value: CAUSES[cause] for cause in QuestionCause
    }
    assert {cause for cause, (who, _) in all_of_them.items() if who == "ELA"} == {
        cause.value for cause in CAUSES_OF_ELA
    }


def test_the_tools_are_the_ones_of_production() -> None:
    from ela.tools.projects import TOOL_NAMES, ProjectTool

    written = {row[0]: row[1:] for row in TOOL_ROW.findall(section(6))}

    assert not ProjectTool.idempotent
    assert written == {
        str(capability): (ProjectTool.__name__, name, "no")
        for capability, name in TOOL_NAMES.items()
    }


def test_the_verifier_has_the_two_conditions_it_says() -> None:
    from ela.tools.projects import ProjectVerifier

    said = prose(section(6)).split("**Il verifier ha due condizioni, e mai una terza**:", 1)[1]
    two = said.split(". **Non dice mai", 1)[0]

    assert set(re.findall(r"`(project\.\w+)`", two)) == ProjectVerifier.conditions
    assert len(ProjectVerifier.conditions) == 2


def test_what_starts_by_itself_is_what_the_look_knows() -> None:
    from ela.infrastructure.machine.fences.looks import FILES_THAT_START, FOLDERS_THAT_START

    said = (
        prose(section(4)).split("avvia da sé**, senza che", 1)[1].split("un altro repository", 1)[0]
    )

    assert {one.lower() for one in re.findall(r"`([^`]+)`", said)} == (
        FILES_THAT_START | FOLDERS_THAT_START
    )


def test_the_two_files_and_the_sites_are_the_ones_of_the_code() -> None:
    from ela.composition.fences import PACKAGE_SITES
    from ela.executive.roadmap import PLAN_FILES

    born = prose(section(2))

    assert "**I due file sono " + " e ".join(f"`{one}`" for one in PLAN_FILES) + "**" in born
    assert set(PACKAGE_SITES) == {"pip", "npm"}
    for manager, sites in PACKAGE_SITES.items():
        said = born.split(f"per `{manager}` (", 1)[1].split(")", 1)[0]
        assert tuple(re.findall(r"`([^`]+)`", said)) == sites


def test_the_words_a_person_reads_are_the_closed_list() -> None:
    from ela.executive.standing import State

    said = section(7).split("**Una parola, e la frase di ELA**:", 1)[1].split(".", 1)[0]

    assert re.findall(r"`([^`]+)`", said) == [one.value for one in State]


def test_the_numbers_it_writes_are_the_ones_of_the_code() -> None:
    from ela.executive import ground, moves, projects
    from ela.infrastructure.machine.fences import measure, signs
    from ela.infrastructure.machine.fences.copies import AWAY_SECONDS
    from ela.infrastructure.machine.fences.kernel import CLOSE_SECONDS

    stops, goes, needs = prose(section(5)), prose(section(6)), prose(section(8))

    assert moves.TRIES == 3 and "in tre tentativi" in stops
    assert moves.AGAIN_AFTER.total_seconds() == 300 and "riprova dopo cinque minuti" in goes
    assert projects.LOOK_AGAIN.total_seconds() == 60 and "almeno ogni minuto" in goes
    assert signs.SILENCE_SECONDS == 3_600 and "un'ora senza un segno" in goes
    assert projects.RECORDS_KEPT.days == 30 and "trenta giorni dopo" in prose(section(7))
    assert ground.CHARGE_LEAST == 10 and "Al dieci per cento o sotto" in needs
    # The rule of the charge: twice what is used from a reading to the end of the gesture, and the
    # point where macOS goes off by itself, which nobody measured, in what is left.
    minutes = (projects.LOOK_AGAIN.total_seconds() + CLOSE_SECONDS + AWAY_SECONDS) / 60
    assert AWAY_SECONDS == 60 and "**Quel gesto dura al più un minuto**" in needs
    assert round(2 * 0.9 * minutes) == 4 and "il doppio è il quattro per cento" in needs
    assert ground.DISK_LEAST == 10**9 and "sotto un gigabyte" in needs
    assert (measure.MEMORY_SPEED, "50,2 GB al secondo" in needs) == (50.2e9, True)
    assert (measure.DISK_SPEED, "12,1 GB al secondo" in needs) == (12.1e9, True)
    assert (measure.PROCESS_SPEED, "5.600 al secondo" in needs) == (5_600, True)
    assert measure.MOST_SECONDS == 1 and "mai più di un secondo" in needs
    # The Mac it was measured on: 16 GB, and 2,666 processes for each user.
    assert round(measure.every(16 * 2**30, 2_666), 2) == 0.07 and "**settanta millesimi**" in needs


@pytest.mark.parametrize(
    ("read", "old", "new"),
    [
        (facts, "| `COPY_MADE` | di ELA |", "| `COPY_TAKEN` | di ELA |"),
        (desk, "| `WORK` | `chose` |", "| `CHECK` | `chose` |"),
        (causes, "| `STUCK` | ELA |", "| `STUCK` | la sessione |"),
        (codes, "| `project.silent` |", "| `project.quiet` |"),
    ],
)
def test_a_row_that_is_not_the_code_s_is_found(
    read: Callable[..., object], old: str, new: str
) -> None:
    """The negative case of the four tables: one word changed, and they differ."""
    assert old in adr_text()
    assert read(adr_text().replace(old, new)) != read()


# ----------------------------------------------------------------------------------------
# The totals
# ----------------------------------------------------------------------------------------


def test_the_totals_are_the_ones_it_saw() -> None:
    """The ones it saw: the pin on today's moved on to ADR 0085."""
    from ela.api.security import Kind
    from tests.docs.guided_ports import GITHUB_PORTS, before_github, ports_without
    from tests.docs.test_adr_cli import coded_commands, commands_after_0084
    from tests.docs.test_adr_composition import coded_routes, routes_after_0084
    from tests.docs.test_adr_placement import _rules_up_to

    conseguenze = adr_text().split("## Conseguenze", 1)[1]
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    assert "**ottanta**" in conseguenze and len(_rules_up_to(80)) == 80
    assert set(_rules_up_to(80)) - set(_rules_up_to(79)) == {
        "the-user-s-words-are-said-at-one-door"
    }
    assert "**Regola di architettura 80**, `the-user-s-words-are-said-at-one-door`" in adr_text()
    assert "**quaranta**" in conseguenze and len(ports_without(GITHUB_PORTS)) == 40
    assert "**centosedici**" in conseguenze and len(coded_routes() - routes_after_0084()) == 116
    assert (
        "**cinquantanove**" in conseguenze and len(coded_commands() - commands_after_0084()) == 59
    )
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**venticinque**" in conseguenze and len(before_github()) == 25
    assert "**sei**" in conseguenze and len(Kind) == 6


# ----------------------------------------------------------------------------------------
# What it says is not there yet
# ----------------------------------------------------------------------------------------


def test_nothing_says_any_more_that_the_bell_is_silent() -> None:
    """While it was, the command line said so wherever ELA began to work alone; now it rings, and
    the sentence would be false."""
    assert "La metà B non c'è tutta" not in adr_text()
    assert "does not ring for your projects" not in (SRC / "cli" / "projects.py").read_text("utf-8")
    declared = adr_text().split("### Ciò che questo ADR dichiara e non risolve", 1)[1]
    assert "Che ELA giudichi bene quando suonare nessun test lo prova" in declared
