"""ADR 0052 and the running code describe the same browser, the same rows and the same totals.

This is where the **pin on today's totals** lives since M13.4: an ADR is immutable, so each older
one keeps saying the number it saw, and the ADR that last changed a number carries the assertion
about the tree as it is now — the capabilities (thirteen), the ones that travel (four) and stay
(nine), the rules (unchanged), the ports (a twenty-ninth: the browser) and the routes (unchanged).
"""

from __future__ import annotations

import re
from pathlib import Path

from ela.permissions import BROWSER_ACT, BROWSER_READ, production_catalogue
from ela.ports import Browser
from ela.testing.fakes import FakeBrowser
from ela.tools.browser import BrowserActTool, BrowserReadTool
from ela.tools.verifiers import BrowserActVerifier, BrowserReadVerifier
from tests.architecture.rules import MACHINE_LIBRARIES
from tests.contracts.protocols import members, port_protocols
from tests.docs.boundary_additions import added_codes, added_members
from tests.docs.files_additions import added_members as files_members
from tests.docs.guided_ports import (
    ACCOUNT_CAPABILITIES,
    ACCOUNT_PORTS,
    FILE_CAPABILITIES,
    GUIDED_PORTS,
    PROJECT_CAPABILITIES,
    PROJECT_PORTS,
    STEPS_PORTS,
)
from tests.docs.node_additions import added_members as node_members
from tests.docs.steps_additions import added_members as steps_members
from tests.docs.steps_additions import rewritten_rows
from tests.docs.test_adr_composition import coded_routes, routes_after_0056
from tests.docs.test_adr_filesystem import verifiers_today
from tests.docs.test_adr_placement import _rules_up_to

AFTER_0052 = (
    frozenset({"browser.guided"}) | ACCOUNT_CAPABILITIES | FILE_CAPABILITIES | PROJECT_CAPABILITIES
)
"""What ADR 0060 added after this one, ADR 0063 after that, ADR 0066 after that, and ADR 0084 and
ADR 0085 after that: each pinned by its own test."""

ROOT = Path(__file__).resolve().parents[2]
ADR_PATH = ROOT / "docs" / "adr" / "0052-browser.md"
SPEC_PATH = ROOT / "docs" / "milestones" / "M13.4.md"
TOOL_ROW = re.compile(
    r"^\| `(browser\.\w+)` \| `(\w+)` \| `([\w-]+)` \| (sì|no) \| (.+?) \| (.+?) \|$"
)
VERIFIER_ROW = re.compile(r"^\| `(browser\.\w+)` \| `(\w+)` \| `([\w-]+)` \| (.+?) \| (.+?) \|$")
CODE = re.compile(r"`([^`]+)`")


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def conseguenze() -> str:
    return adr_text().split("## Conseguenze", 1)[1]


def codes(cell: str) -> frozenset[str]:
    return frozenset(CODE.findall(cell))


# ----------------------------------------------------------------------------------------
# The totals of today, pinned here because this ADR is the one that changed them
# ----------------------------------------------------------------------------------------


def test_the_capabilities_of_today_are_thirteen_and_four_of_them_travel(tmp_path: Path) -> None:
    catalogue = [spec.id for spec in production_catalogue().specs() if spec.id not in AFTER_0052]
    declared = [
        v.reads_the_machine
        for v in verifiers_today(tmp_path).verifiers()
        if v.capability_id not in AFTER_0052
    ]

    assert len(catalogue) == 13
    assert catalogue[-2:] == [BROWSER_READ, BROWSER_ACT]
    assert sorted(declared) == [False] * 4 + [True] * 9
    assert "**tredici**" in conseguenze()
    assert "**quattro viaggiano, nove no**" in conseguenze()


def test_the_conseguenze_count_the_rules_the_ports_and_the_routes_of_today() -> None:
    text = conseguenze()

    assert "**cinquantasette**" in text
    assert len(_rules_up_to(57)) == 57, (
        "no rule is new: rule 32 names playwright among its ways out"
    )
    assert "**ventinove**" in text
    later = {
        "TaskStop",
        *GUIDED_PORTS,
        *ACCOUNT_PORTS,
        *STEPS_PORTS,
        *PROJECT_PORTS,
    }  # ADR 0054, ADR 0060 and ADR 0063
    assert len(tuple(p for p in port_protocols() if p.__name__ not in later)) == 29
    assert "**quarantanove**" in text
    assert len(coded_routes() - routes_after_0056()) == 49  # ADR 0057's is later


# ----------------------------------------------------------------------------------------
# The rows this ADR writes
# ----------------------------------------------------------------------------------------


def test_the_tool_rows_are_the_running_tools() -> None:
    """The rows of this ADR — and, where ADR 0065 (M13.10) wrote a row again, that row: an
    accepted ADR is not rewritten, and the rewritten row wins."""
    rows = {
        match.group(1): match.groups()
        for line in adr_text().splitlines()
        if (match := TOOL_ROW.match(line))
    }

    assert set(rows) == {BROWSER_READ, BROWSER_ACT}
    rows |= {capability: row for capability, row in rewritten_rows().items() if capability in rows}
    # And the codes ADR 0080 §4 adds (M13.11, the stop): the rows stay as they were written.
    from tests.docs.test_adr_the_page_held_on_a_node import added_codes as added_by_0082
    from tests.docs.test_adr_the_stop_on_a_node import added_codes as added_by_0080
    from tests.docs.test_adr_the_stop_on_a_node import added_numbers

    added = {
        name: added_by_0080().get(name, frozenset()) | added_by_0082().get(name, frozenset())
        for name in {*added_by_0080(), *added_by_0082()}
    }
    for tool in (BrowserReadTool, BrowserActTool):
        capability = BROWSER_READ if tool is BrowserReadTool else BROWSER_ACT
        _, class_name, name, idempotent, errors, numbers = rows[capability]
        assert class_name == tool.__name__
        assert name == ("browser-read" if tool is BrowserReadTool else "browser-act")
        assert (idempotent == "sì") is tool.idempotent
        assert codes(errors) | added.get(capability, frozenset()) == tool.error_codes
        # And the numbers it adds (354), only for the tools that ask on a node.
        assert codes(numbers) | added_numbers().get(capability, frozenset()) == tool.audit_numbers


def test_the_verifier_rows_are_the_running_verifiers() -> None:
    rows = {
        match.group(1): match.groups()
        for line in adr_text().splitlines()
        if (match := VERIFIER_ROW.match(line)) and match.group(2).endswith("Verifier")
    }

    for verifier in (
        BrowserReadVerifier(FakeBrowser(), 30.0),
        BrowserActVerifier(FakeBrowser(), 30.0),
    ):
        _, class_name, name, conditions, failures = rows[verifier.capability_id]
        assert class_name == type(verifier).__name__
        assert name == verifier.name
        assert codes(conditions) == verifier.conditions
        # The codes of this ADR, and the ones ADR 0064 (M13.4f) added after it — read from its
        # own table: an accepted ADR is not rewritten, and a code added later lives where it
        # was added. Never the same code in both.
        whose, later = added_codes()[verifier.capability_id]
        assert whose == class_name and not codes(failures) & later
        assert codes(failures) | later == {
            code for code in verifier.failure_codes if not code.startswith("verification.")
        }


def test_the_port_row_is_the_running_port() -> None:
    """The members of this ADR's row, the one ADR 0064 (M13.4f) added after it, and those ADR
    0065 (M13.10) and ADR 0066 (M13.13) added after that."""
    line = next(line for line in adr_text().splitlines() if line.startswith("| `Browser` |"))
    here, later = frozenset(CODE.findall(line.split("|")[4])), added_members()["Browser"]
    # And since M13.11, ADR 0075's (rewritten openly on 2026-12-10).
    latest = steps_members()["Browser"] | files_members()["Browser"] | node_members()["Browser"]

    assert not here & later and not (here | later) & latest
    assert here | later | latest == frozenset(members(Browser))


def test_playwright_is_one_of_the_ways_out_of_rule_32() -> None:
    assert "playwright" in MACHINE_LIBRARIES
    assert "MACHINE_LIBRARIES" in adr_text()


# ----------------------------------------------------------------------------------------
# What the ADR declares, and where it points
# ----------------------------------------------------------------------------------------


def test_the_debt_of_the_stop_given_halfway_has_an_owner_a_day_and_its_defence() -> None:
    text = adr_text()
    section = text.split("### 15. Un debito datato:", 1)[1].split("\n### ", 1)[0]

    assert "**Debito a carico di M6.3c**, dichiarato il **2026-09-29**" in section
    assert "prima milestone dopo M13.4" in section
    defence = "tests/api/test_browser_stopped_midway.py"
    test = "test_a_browser_step_stopped_midway_is_the_defect_of_m6_3c"
    assert f"`{defence}::{test}`" in section.replace("\n", "")
    # Turned by M6.3c, which paid the debt (ADR 0054 §11): the ADR is immutable and keeps the name
    # of the defence it wrote; the file now holds the behaviour, under the names the payment gives.
    written = (ROOT / defence).read_text(encoding="utf-8")
    assert f"def {test}(" not in written
    payment = (ROOT / "docs" / "adr" / "0054-stopped-midway.md").read_text(encoding="utf-8")
    assert "### 11. Il debito di ADR 0052 §15, saldato" in payment
    turned = re.findall(r"def (test_[a-z0-9_]+)\(", written)
    assert turned
    assert all(f"`{name}`" in payment for name in turned)


def test_the_answer_to_the_fingerprint_is_written_in_the_milestone_before_regenerating() -> None:
    spec = SPEC_PATH.read_text(encoding="utf-8")

    assert "La risposta all'impronta di ADR 0044 §6, scritta qui come il file esige:" in spec
    assert "`browser.read` e\n`browser.act` non hanno una vista propria" in spec


def test_it_writes_no_constraint_heading_and_no_table_of_consumption() -> None:
    """Census C10: either would break a count that is not this milestone's."""
    text = adr_text()

    assert "### Vincoli dichiarati" not in text
    assert "| Regola | Consuma |" not in text
