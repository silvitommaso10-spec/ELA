"""ADR 0083: a session works on a project, in the fences of the kernel (M14.7).

Born «Proposta» with the code it describes. The tables are the code's, both ways; the totals are
today's, and every ADR before it keeps the ones it saw; what it does not do yet is written, and is
true of the code.
"""

from __future__ import annotations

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
ADR_PATH: Final = ADRS / "0083-a-session-works-on-a-project.md"
SRC: Final = ROOT / "src" / "ela"
REVISED_MARK: Final = "**Rivista da ADR 0083 (M14.7)**"
REVISED: Final[frozenset[str]] = frozenset({"0024", "0060"})

FENCE_ROW: Final = re.compile(r"^\| `(\w+)` \| [^|]+ \| [^|]+ \|$", re.M)
TOOL_ROW: Final = re.compile(r"^\| `(\w+)` \| (`\w+`|nessun processo) \| [^|]+ \|$", re.M)
CODE_ROW: Final = re.compile(r"^\| `(project\.\w+)` \| [^|]+ \|$", re.M)


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int, text: str | None = None) -> str:
    """The text of §``number``, up to the next heading."""
    return (text or adr_text()).split(f"\n### {number}. ", 1)[1].split("\n#", 1)[0]


def prose(text: str) -> str:
    return " ".join(text.split())


def fences(text: str | None = None) -> set[str]:
    return set(FENCE_ROW.findall(section(1, text)))


def tools(text: str | None = None) -> dict[str, str]:
    return dict(TOOL_ROW.findall(section(7, text)))


def codes(text: str | None = None) -> set[str]:
    return set(CODE_ROW.findall(section(7, text)))


def callers(name: str) -> set[str]:
    """The modules of ``src`` that name ``name``, as they are under ``src/ela``."""
    word = re.compile(rf"\b{re.escape(name)}\b")
    return {
        str(path.relative_to(SRC))
        for path in SRC.rglob("*.py")
        if word.search(path.read_text(encoding="utf-8"))
    }


# ----------------------------------------------------------------------------------------
# Its state, and its place among the others
# ----------------------------------------------------------------------------------------


def test_it_is_a_proposal_until_the_proof_by_hand() -> None:
    assert status_of(adr_text()).strip().startswith("**Proposta** il **2026-12-25**")


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0083](0083-a-session-works-on-a-project.md) | Una sessione lavora su un progetto, "
        "dentro i recinti del kernel | Proposta |" in index
    )


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == REVISED
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_every_section_the_code_names_is_there() -> None:
    """The docstrings of ``src`` and the tests point here by section: each one exists."""
    there = {int(number) for number in re.findall(r"^### (\d+)\. ", adr_text(), re.M)}
    named = {
        int(number)
        for folder in (SRC, ROOT / "tests", ROOT / "migrations")
        for path in folder.rglob("*.py")
        for number in re.findall(r"ADR 0083 §(\d+)", path.read_text(encoding="utf-8"))
    }

    assert named and named <= there


# ----------------------------------------------------------------------------------------
# The tables, and the code
# ----------------------------------------------------------------------------------------


def test_the_fences_are_the_ones_of_the_code() -> None:
    from ela.infrastructure.machine.fences.profile import FenceKind

    assert fences() == {kind.value for kind in FenceKind}


def test_the_tools_are_the_ones_a_session_has() -> None:
    from ela.infrastructure.machine.fences.gestures import GESTURES
    from ela.infrastructure.machine.fences.legs import ASK

    written = tools()

    assert set(written) == {gesture.name for gesture in (*GESTURES, ASK)}
    assert {name for name, where in written.items() if where != "`hands`"} == {"fetch", "ask"}
    assert written["fetch"] == "`fetch`"


def test_the_codes_are_the_ones_of_the_port() -> None:
    from ela.ports import PROJECT_CODES

    assert codes() == PROJECT_CODES


def test_the_names_of_the_plans_are_the_ones_elа_takes() -> None:
    from ela.infrastructure.machine.fences.legs import PLANS

    said = prose(section(7))
    named = re.search(r"\*\*I piani ammessi sono due, (.+?)\*\*", said)

    assert named is not None
    assert set(re.findall(r"`([^`]+)`", named.group(1))) == PLANS


def test_the_numbers_it_writes_are_the_ones_of_the_code() -> None:
    from ela.infrastructure.machine.fences import kernel, legs, profile, standin

    marks, folders = prose(section(2)), prose(section(3))

    assert kernel.QUIET_ROUNDS == 25 and "venticinque giri di fila" in marks
    assert kernel.CLOSE_SECONDS == 10 and "dopo dieci secondi" in marks
    assert profile.PATH_MOST == 500 and "al più cinquecento" in marks
    assert standin.ANSWER == 44 and "(44)" in folders
    assert legs.QUESTIONS_MOST == 4 and "Al più quattro per gamba" in prose(section(9))
    assert "`.git`, `.claude`, `.mcp.json` e `HEAD`" in prose(section(6))
    assert set(profile.FORBIDDEN_NAMES) == {".git", ".claude", ".mcp.json", "HEAD"}


def test_the_hosts_of_a_session_are_three_as_it_says() -> None:
    from ela.infrastructure.machine.fences.way_out import PROVIDER_HOSTS

    assert "gli host sono tre" in prose(section(4)) and len(PROVIDER_HOSTS) == 3


def test_the_vectors_of_git_are_as_many_as_it_says() -> None:
    from tests.infrastructure.machine.fences.test_git_vectors import VECTORS

    assert "**Ventiquattro vettori di git**" in prose(section(6)) and len(VECTORS) == 24


@pytest.mark.parametrize(
    ("read", "old", "new"),
    [
        (fences, "| `preview` |", "| `window` |"),
        (tools, "| `search` | `hands` |", "| `find` | `hands` |"),
        (codes, "| `project.record_gone` |", "| `project.lost` |"),
    ],
)
def test_a_row_that_is_not_the_code_s_is_found(read, old: str, new: str) -> None:  # type: ignore[no-untyped-def]
    """The negative case of the three tables: one word changed, and they differ."""
    assert old in adr_text()
    assert read(adr_text().replace(old, new)) != read()


# ----------------------------------------------------------------------------------------
# The totals of today
# ----------------------------------------------------------------------------------------


def test_the_totals_are_the_ones_of_the_tree() -> None:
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
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    packages = makefile.split("CRITICAL_PACKAGES = ", 1)[1].split("\n\n", 1)[0]

    assert "**settantanove**" in conseguenze and len(RULES) == 79
    assert set(_rules_up_to(79)) - set(_rules_up_to(77)) == {
        "a-fence-is-written-in-one-place",
        "question-answered-only-by-the-user",
    }
    assert "**Regola di architettura 78**, `a-fence-is-written-in-one-place`" in adr_text()
    assert "**Regola di architettura 79**, `question-answered-only-by-the-user`" in adr_text()
    assert "**trentotto**" in conseguenze and len(tuple(port_protocols())) == 38
    assert "**settantaquattro**" in conseguenze and len(coded_routes()) == 74
    assert "**quarantatré**" in conseguenze and len(coded_commands()) == 43
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**ventidue**" in conseguenze and len(production_catalogue().specs()) == 22
    assert "**sei**" in conseguenze and len(Kind) == 6
    assert "il sedicesimo di `CRITICAL_PACKAGES`" in prose(conseguenze)
    assert len(packages.replace("\\\n", " ").split()) == 16


# ----------------------------------------------------------------------------------------
# What it says is not there yet
# ----------------------------------------------------------------------------------------


def test_no_sentence_starts_a_session_yet() -> None:
    """``begin`` has no caller but its own module: the day the second block gives it one, this ADR
    says so."""
    began = {
        str(path.relative_to(SRC))
        for path in SRC.rglob("*.py")
        if re.search(r"\bprojects?\.begin\(", path.read_text(encoding="utf-8"))
    }

    assert "`ProjectRoom.begin` non ha un chiamante in produzione" in prose(adr_text())
    assert began == set()


def test_the_judge_and_the_browser_of_the_pictures_have_a_fence_and_no_caller() -> None:
    fenced = {
        str(path.relative_to(SRC))
        for path in SRC.rglob("*.py")
        if re.search(r"FenceKind\.(JUDGE|PREVIEW)\b", path.read_text(encoding="utf-8"))
    }

    assert "**nessun chiamante fino al secondo blocco**" in prose(section(1))
    # The two that say what a fence is; whoever asks for one of a project asks the workshop.
    assert fenced == {
        "infrastructure/machine/fences/profile.py",
        "infrastructure/machine/fences/starter.py",
    }


def test_no_site_of_packages_is_open_yet() -> None:
    root = (SRC / "composition" / "fences.py").read_text(encoding="utf-8")

    assert "**Oggi nessun sito è aperto**" in prose(section(5))
    assert "FencedProjectSession(settings.projects_dir, of, {})" in root


def test_the_login_is_done_by_a_command_and_by_no_route() -> None:
    """Nobody logs in from a page: what is pasted goes from a terminal to Claude Code."""
    assert "| `ela project login` | *(locale: " in section(8)
    assert callers("claude_login") == {"cli/projects.py", "composition/fences.py"}
