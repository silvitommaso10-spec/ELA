"""ADR 0083: a session works on a project, in the fences of the kernel (M14.7).

Born «Proposta» with the code it describes, and accepted on 2026-12-29 with the proof by hand.

The tables are the code's, both ways; the totals are the
ones it saw, counted without what ADR 0084 added; what it does not do yet is written, and is true of
the code.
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


def test_it_is_accepted_with_the_proof_by_hand_and_says_when_it_was_proposed() -> None:
    said = " ".join(status_of(adr_text()).split())

    assert said.startswith("**Accettata** il **2026-12-29**")
    assert "Proposta dal **2026-12-25**" in said


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0083](0083-a-session-works-on-a-project.md) | Una sessione lavora su un progetto, "
        "dentro i recinti del kernel | Accettata |" in index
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
    elsewhere = {name: where for name, where in written.items() if where != "`hands`"}
    assert elsewhere == {"start": "`server`", "fetch": "`fetch`", "ask": "nessun processo"}


def test_the_codes_are_the_ones_of_the_port() -> None:
    """And the ones ADR 0084 and ADR 0085 add after them, each in one table only."""
    from ela.ports import PROJECT_CODES
    from tests.docs.test_adr_a_project_from_a_sentence import codes as codes_after
    from tests.docs.test_adr_the_work_goes_to_github import codes as codes_of_github

    assert codes() | codes_after() | codes_of_github() == PROJECT_CODES
    assert len(codes()) + len(codes_after()) + len(codes_of_github()) == len(PROJECT_CODES)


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
# The totals
# ----------------------------------------------------------------------------------------


def test_the_totals_are_the_ones_it_saw() -> None:
    """The ones it saw: the pin on today's moved on to ADR 0084."""
    from ela.api.security import Kind
    from tests.docs.guided_ports import STAGES_PORTS, before_the_projects, ports_without
    from tests.docs.test_adr_cli import coded_commands, commands_after_0083
    from tests.docs.test_adr_composition import coded_routes, routes_after_0083
    from tests.docs.test_adr_placement import _rules_up_to

    conseguenze = adr_text().split("## Conseguenze", 1)[1]
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    packages = makefile.split("CRITICAL_PACKAGES = ", 1)[1].split("\n\n", 1)[0]

    assert "**settantanove**" in conseguenze and len(_rules_up_to(79)) == 79
    assert set(_rules_up_to(79)) - set(_rules_up_to(77)) == {
        "a-fence-is-written-in-one-place",
        "question-answered-only-by-the-user",
    }
    assert "**Regola di architettura 78**, `a-fence-is-written-in-one-place`" in adr_text()
    assert "**Regola di architettura 79**, `question-answered-only-by-the-user`" in adr_text()
    assert "**trentotto**" in conseguenze and len(ports_without(STAGES_PORTS)) == 38
    assert "**settantaquattro**" in conseguenze and len(coded_routes() - routes_after_0083()) == 74
    assert (
        "**quarantaquattro**" in conseguenze and len(coded_commands() - commands_after_0083()) == 44
    )
    assert "**sedici**" in conseguenze and len(contracts) == 16
    assert "**ventidue**" in conseguenze and len(before_the_projects()) == 22
    assert "**sei**" in conseguenze and len(Kind) == 6
    assert "il sedicesimo di `CRITICAL_PACKAGES`" in prose(conseguenze)
    # The sixteenth as it saw them: the adapter of GitHub came after, with ADR 0085.
    assert packages.replace("\\\n", " ").split()[15] == "ela.infrastructure.machine.fences"


# ----------------------------------------------------------------------------------------
# What it says is not there yet
# ----------------------------------------------------------------------------------------


def test_only_the_server_and_the_login_listen_as_it_says() -> None:
    """Read in the profiles themselves: a fence that may listen has the rule, and no other has."""
    from ela.infrastructure.machine.fences.profile import FenceKind, profile
    from tests.infrastructure.machine.fences.test_profile import fence

    allowed = "(allow network-bind network-inbound (local "
    listens = {kind.value for kind in FenceKind if allowed in profile(fence(kind))}

    assert listens == {"login", "server"}
    assert "**Il server ha un recinto e un marchio suoi, e solo lui ascolta**" in prose(section(1))


def test_the_login_is_done_by_a_command_and_by_no_route() -> None:
    """Nobody logs in from a page: what is pasted goes from a terminal to Claude Code."""
    assert "| `ela project login` | *(locale: " in section(8)
    assert callers("claude_login") == {"cli/projects.py", "composition/fences.py"}


def test_the_logout_is_a_command_too_and_each_of_its_ends_is_in_the_table() -> None:
    from ela.cli.errors import OK
    from ela.cli.projects import _LEFT
    from ela.infrastructure.machine.fences.login import LogoutOutcome

    rows = re.findall(r"^\| `(\w+)` \| [^|]+ \| `(\d)` \|$", section(8), re.MULTILINE)
    worked = {LogoutOutcome.CONFIRMED, LogoutOutcome.NOT_CONFIRMED}

    assert "| `ela project logout` | *(locale: " in section(8)
    assert callers("claude_logout") == {"cli/projects.py", "composition/fences.py"}
    assert [name for name, _ in rows] == [one.value for one in LogoutOutcome]
    assert {name for name, code in rows if int(code) == OK} == {one.value for one in worked}
    assert set(_LEFT) == set(LogoutOutcome)
