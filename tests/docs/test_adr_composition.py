"""The tables of ADR 0023 — and what ADR 0024 and ADR 0025 add to them — say what the code says.

Three tables, three shapes: §3 (the variables), §6 (the routes) and §10 (which exception becomes
which status). Plus the name architecture rule 27 is registered under.

An ADR is immutable, so the two routes and the one failure that M8.2 added are repeated in
ADR 0024, and the route and the two variables that M8.3 added are repeated in ADR 0025, each
under its own label ("Rotte aggiunte", "Errori aggiunti", "Variabili aggiunte") in the same row
shapes; the tests below read all three documents, and what the application serves is the union.

What is *not* here is checked where the other tables of its kind are: the ports in
``test_adr_ports.py``, the capabilities in ``test_adr_catalogue.py``, the commands and the exit
codes of the CLI in ``test_adr_cli.py``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ela.api.app import FAILURES
from ela.api.tasks import PLAN_IS_TEMPORARY
from ela.composition.settings import ApiSettings, CoreSettings
from ela.tombstones import (
    RETIRED_SETTINGS,
)
from tests.api.routers import api_routers, routes_of
from tests.architecture.rules import RULES
from tests.architecture.violations import PACKAGE_ROOT

ADR_DIR = Path(__file__).resolve().parents[2] / "docs" / "adr"
ADR_PATH = ADR_DIR / "0023-composition-root-and-api.md"
CLI_ADR_PATH = ADR_DIR / "0024-cli.md"
DEBTS_ADR_PATH = ADR_DIR / "0025-phase-8-debts.md"
PERCEPTION_ADR_PATH = ADR_DIR / "0028-perception-core.md"
CONTEXT_ADR_PATH = ADR_DIR / "0032-context-core.md"
VOICE_ADR_PATH = ADR_DIR / "0034-voice-online.md"
SETTING_ROW = re.compile(r"^\| `(ELA_\w+)` \| `([^`]+)` \| (?:`([^`]+)`|\*\(([^)]+)\)\*) \|")
ROUTE_ROW = re.compile(r"^\| `(GET|POST)` \| `(/[\w.{}/-]*)` \| ([^|]+) \|$")
NODE_ROUTE_ROW = re.compile(r"^\| `(GET|POST|PUT)` \| `(/[\w{}/]*)` \| ([^|]+) \| ([^|]+) \|$")
"""ADR 0037 §4: the five routes of the nodes, with the identity that may call each."""
ERROR_ROW = re.compile(r"^\| ([^|]+) \| (?:`(\w+)`|\*\(([^)]+)\)\*) \| `(\d{3})` \|$")
RULE_NAME = "concretes-named-only-by-the-composition-root"


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def cli_adr_text() -> str:
    """ADR 0024, read whole: its added rows keep the shapes of the tables they extend."""
    return CLI_ADR_PATH.read_text(encoding="utf-8")


def debts_adr_text() -> str:
    """ADR 0025, read the same way: one route added, two variables added (§10 of that ADR)."""
    return DEBTS_ADR_PATH.read_text(encoding="utf-8")


def perception_adr_text() -> str:
    """ADR 0028, read the same way: one route added (§12)."""
    return PERCEPTION_ADR_PATH.read_text(encoding="utf-8")


def context_adr_text() -> str:
    """ADR 0032, read the same way: one route added (§13)."""
    return CONTEXT_ADR_PATH.read_text(encoding="utf-8")


def voice_adr_text() -> str:
    """ADR 0034, read the same way: three routes added (§9)."""
    return VOICE_ADR_PATH.read_text(encoding="utf-8")


# ----------------------------------------------------------------------------------------
# §3 — the seven variables
# ----------------------------------------------------------------------------------------


def documented_settings(text: str) -> dict[str, str | None]:
    """variable → its documented default, ``None`` where the ADR says it is required."""
    rows = {
        match.group(1): match.group(3)
        for line in text.splitlines()
        if (match := SETTING_ROW.match(line)) is not None
    }
    assert rows, "ADR 0023 §3 must contain the table of the new variables"
    return rows


def coded_settings() -> dict[str, str | None]:
    fields = {**ApiSettings.model_fields, **CoreSettings.model_fields}
    return {
        f"ELA_{name.upper()}": None if field.default is None else str(field.default)
        for name, field in fields.items()
    }


def test_the_nine_variables_are_the_ones_the_settings_declare() -> None:
    """Every variable of the two tables is declared, with its default — except a retired one,
    which stays declared as a tombstone with no default (``ELA_USER_NAME``, ADR 0037 §15)."""
    documented = (
        documented_settings(adr_text())
        | documented_settings(debts_adr_text())
        | documented_settings(nodes_adr_text())
        | documented_settings(work_adr_text())
    )
    coded = coded_settings()

    assert documented.keys() == coded.keys()
    for variable, default in documented.items():
        assert coded[variable] == (None if variable in RETIRED_SETTINGS else default), variable


def test_the_two_variables_of_m8_3_are_the_ones_adr_0025_adds() -> None:
    """Added, never replacing: the seven of ADR 0023 §3 keep their rows there."""
    added = documented_settings(debts_adr_text())

    assert set(added) == {"ELA_DECISION_TTL_SECONDS", "ELA_NOTES_SCOPE"}
    assert not set(added) & set(documented_settings(adr_text()))


def test_every_ttl_in_the_tables_names_its_ceiling() -> None:
    """No TTL without a ceiling (ADR 0012, ADR 0013, ADR 0025 §6): the constraint column says so.

    Three now: a grant, a request for consent, and a decision. The rule is the reason the test
    reads both documents instead of counting the rows of one — a fourth TTL added to a third ADR
    without a ``MAX_`` beside it is what this must catch."""
    rows = [
        line
        for text in (adr_text(), debts_adr_text())
        for line in text.splitlines()
        if SETTING_ROW.match(line)
    ]
    ttls = [row for row in rows if "TTL_SECONDS" in row]

    assert len(ttls) == 3
    assert all("MAX_" in row for row in ttls)


# ----------------------------------------------------------------------------------------
# §6 — the routes: twelve here, two more in ADR 0024 §5
# ----------------------------------------------------------------------------------------


def documented_routes(text: str) -> set[tuple[str, str]]:
    rows = {
        (match.group(1), match.group(2))
        for line in text.splitlines()
        if (match := ROUTE_ROW.match(line)) is not None
    }
    assert rows, "ADR 0023 §6 must contain the table of the routes"
    return rows


def coded_routes() -> set[tuple[str, str]]:
    """Every route of every router module of ``ela.api``, **found** and not listed (M12.1).

    This used to walk a tuple of nine imported routers, so a tenth module would have been
    invisible both to the count below and to the comparison with the ADRs — green, and false.
    """
    return routes_of(api_routers().values())


def nodes_adr_text() -> str:
    """ADR 0037, which adds the routes of the nodes in a table with one more column."""
    return ADR_PATH.with_name("0037-node-identity.md").read_text(encoding="utf-8")


def work_adr_text() -> str:
    """ADR 0038, which adds the variables of the assignments, and later the routes of the work."""
    return ADR_PATH.with_name("0038-work-protocol.md").read_text(encoding="utf-8")


def companion_adr_text() -> str:
    """ADR 0043, which adds the one refusal of a code that is not the shared 401 (dec. C.5)."""
    return ADR_PATH.with_name("0043-companion.md").read_text(encoding="utf-8")


def console_adr_text() -> str:
    """ADR 0044, which adds the eleven pages of the Command Center (M17.2 dec. G)."""
    return ADR_PATH.with_name("0044-command-center.md").read_text(encoding="utf-8")


def projects_adr_text() -> str:
    """ADR 0083, which adds the two routes of the questions (M14.7)."""
    return ADR_PATH.with_name("0083-a-session-works-on-a-project.md").read_text(encoding="utf-8")


def stages_adr_text() -> str:
    """ADR 0084, which adds the thirteen routes of the projects, and two failures (M14.7)."""
    path = ADR_PATH.with_name("0084-a-project-from-a-sentence-to-its-last-stage.md")
    return path.read_text(encoding="utf-8")


def github_adr_text() -> str:
    """ADR 0085, which adds where the work of a project goes on GitHub, and no failure (M14.7)."""
    path = ADR_PATH.with_name("0085-the-work-goes-to-github.md")
    return path.read_text(encoding="utf-8")


def memory_adr_text() -> str:
    """ADR 0087, which adds the routes of the memory and of its pages, and two failures (M15.4)."""
    path = ADR_PATH.with_name("0087-the-memory-in-the-files-of-the-person.md")
    return path.read_text(encoding="utf-8")


def node_macos_adr_text() -> str:
    """ADR 0039, which adds the one route a node that restarted reads itself with."""
    return ADR_PATH.with_name("0039-node-macos.md").read_text(encoding="utf-8")


def finished_adr_text() -> str:
    """ADR 0049, which adds the one route of the last outcomes (M17.2b)."""
    return ADR_PATH.with_name("0049-finished-on-the-homes.md").read_text(encoding="utf-8")


def spending_adr_text() -> str:
    """ADR 0057, which adds the one route of the month's spending (M14.1)."""
    return ADR_PATH.with_name("0057-spending-cap.md").read_text(encoding="utf-8")


def planner_adr_text() -> str:
    """ADR 0058, which adds the one route of the Planner (M14.2)."""
    return ADR_PATH.with_name("0058-planner.md").read_text(encoding="utf-8")


def guided_adr_text() -> str:
    """ADR 0060, which adds the one route of the gateway of a guided session (M14.3)."""
    return ADR_PATH.with_name("0060-guided-browser.md").read_text(encoding="utf-8")


def policies_adr_text() -> str:
    """ADR 0062, which adds the four routes of the policies and the four pages of their view, and
    the failures of their birth and their revocation (M13.12)."""
    return ADR_PATH.with_name("0062-policies.md").read_text(encoding="utf-8")


def accounts_adr_text() -> str:
    """ADR 0063, which adds the routes of the vault and of the browser with the user's accounts,
    and their failures (M13.9)."""
    return ADR_PATH.with_name("0063-browser-with-your-accounts.md").read_text(encoding="utf-8")


def routes_after_0048() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0048 added, **read from them**: what the tests of an earlier
    ADR take away to keep counting what that ADR saw. Derived, so a route a later ADR documents is
    subtracted without anybody writing its path a second time — and a later ADR that documented
    none would leave this empty, which is why it refuses to be. ADR 0049's, and ADR 0057's since
    M14.1."""
    found = documented_routes(finished_adr_text()) | routes_after_0056()
    assert found, "ADR 0049 documents a route"
    return found


def routes_after_0056() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0056 added, read from them: what the tests of ADR 0049 and of
    ADR 0054 take away to keep counting the forty-nine they saw (M14.1) — ADR 0057's, and ADR
    0058's since M14.2."""
    found = documented_routes(spending_adr_text()) | routes_after_0057()
    assert found, "ADR 0057 documents a route"
    return found


def routes_after_0057() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0057 added, read from them: what the test of ADR 0057 takes
    away to keep counting the fifty it saw (M14.2) — ADR 0058's, and ADR 0060's since M14.3."""
    found = documented_routes(planner_adr_text())
    assert found, "ADR 0058 documents a route"
    return found | routes_after_0059()


def routes_after_0059() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0059 added, read from them: what the tests of ADR 0058 and of
    ADR 0059 take away to keep counting the fifty-one they saw (M14.3) — ADR 0060's, and ADR
    0062's since M13.12."""
    found = documented_routes(guided_adr_text())
    assert found, "ADR 0060 documents a route"
    return found | routes_after_0061()


def routes_after_0061() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0061 added, read from them: what the test of ADR 0060 takes
    away to keep counting the fifty-two it saw (M13.12) — ADR 0062's, of the API and the console,
    and ADR 0063's since M13.9."""
    found = documented_routes(policies_adr_text())
    assert found, "ADR 0062 documents a route"
    return found | routes_after_0062()


def routes_after_0062() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0062 added, read from them: what the test of ADR 0062 takes
    away to keep counting the sixty it saw (M13.9) — ADR 0063's, and the ones after it."""
    found = documented_routes(accounts_adr_text())
    assert found, "ADR 0063 documents a route"
    return found | routes_after_0063()


def routes_after_0063() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0063 added, read from them: what the tests of ADR 0063 to ADR
    0079 take away to keep counting the seventy-two they saw — ADR 0083's (M14.7), and the ones
    after it."""
    found = documented_routes(projects_adr_text())
    assert found, "ADR 0083 documents a route"
    return found | routes_after_0083()


def routes_after_0083() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0083 added, read from them: what its test takes away to keep
    counting the seventy-four it saw — ADR 0084's (M14.7), and the ones after it."""
    found = documented_routes(stages_adr_text())
    assert found, "ADR 0084 documents a route"
    return found | routes_after_0084()


def routes_after_0084() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0084 added, read from them: what its test takes away to keep
    counting the hundred and sixteen it saw — ADR 0085's (M14.7), and the ones after it."""
    found = documented_routes(github_adr_text())
    assert found, "ADR 0085 documents a route"
    return found | routes_after_0085()


def routes_after_0085() -> set[tuple[str, str]]:
    """The routes the ADRs after ADR 0085 added, read from them: what its test takes away to keep
    counting the hundred and twenty-two it saw — ADR 0087's (M15.4)."""
    found = documented_routes(memory_adr_text())
    assert found, "ADR 0087 documents a route"
    return found


def documented_node_routes(text: str | None = None) -> set[tuple[str, str]]:
    """The routes of a node, from the ADR that documents them — ADR 0037 §4 by default.

    ADR 0038 §11 adds the three of the work in the same four-column shape, and the two are read in
    union: ADR 0037 is immutable, so a route added later lives in the ADR that added it.
    """
    rows = {
        (match.group(1), match.group(2))
        for line in (nodes_adr_text() if text is None else text).splitlines()
        if (match := NODE_ROUTE_ROW.match(line)) is not None
    }
    assert rows, "the ADR must contain the table of the routes of the nodes"
    return rows


def test_the_routes_of_the_adrs_are_the_routes_of_the_code() -> None:
    documented = (
        documented_node_routes()
        | documented_node_routes(work_adr_text())
        | documented_node_routes(node_macos_adr_text())
        | (
            documented_routes(adr_text())
            | documented_routes(cli_adr_text())
            | documented_routes(debts_adr_text())
            | documented_routes(perception_adr_text())
            | documented_routes(context_adr_text())
            | documented_routes(voice_adr_text())
            | documented_routes(companion_adr_text())
            | documented_routes(console_adr_text())
            | documented_routes(finished_adr_text())
            | documented_routes(spending_adr_text())
            | documented_routes(planner_adr_text())
            | documented_routes(guided_adr_text())
            | documented_routes(policies_adr_text())
            | documented_routes(accounts_adr_text())
            | documented_routes(projects_adr_text())
            | documented_routes(stages_adr_text())
            | documented_routes(github_adr_text())
            | documented_routes(memory_adr_text())
        )
    )
    assert documented == coded_routes()


def test_the_pages_of_m12_5_are_the_routes_adr_0043_documents() -> None:
    """Eight, and the two sheets among them: what ``ela.api`` serves of ``apps/`` is a route like
    the others, behind the identity like the others (M12.5 dec. D)."""
    added = documented_routes(companion_adr_text())

    assert added == {
        ("GET", "/companion/"),
        ("GET", "/companion/approval"),
        ("POST", "/companion/answer"),
        ("GET", "/companion/cancel"),
        ("POST", "/companion/cancel"),
        ("POST", "/companion/enroll"),
        ("GET", "/companion/tokens.css"),
        ("GET", "/companion/components.css"),
    }


def test_the_route_of_m8_3_is_the_one_adr_0025_adds() -> None:
    """The one route that returns what a tool produced (ADR 0025 §4)."""
    added = documented_routes(debts_adr_text())

    assert added == {("GET", "/tasks/{task_id}/results")}
    assert not added & (documented_routes(adr_text()) | documented_routes(cli_adr_text()))


def test_the_two_routes_of_m8_2_are_the_ones_adr_0024_adds() -> None:
    """Added, never replacing: what ADR 0023 documented is still served, unchanged."""
    added = documented_routes(cli_adr_text())

    assert added == {("GET", "/devices"), ("GET", "/audit/verify")}
    assert not added & documented_routes(adr_text())


def test_there_are_a_hundred_and_nine_of_them() -> None:
    """Twenty until ADR 0037 §4 added five, twenty-five until ADR 0038 §11 added the three of the
    work, twenty-eight until ADR 0039 §2 added the one a node that restarted reads itself with,
    twenty-nine until ADR 0043 §5 added the eight pages of the companion, thirty-seven until
    ADR 0044 added the eleven of the Command Center, forty-eight until ADR 0049 added the one
    of the last outcomes, forty-nine until ADR 0057 added the one of the month's spending, fifty
    until ADR 0058 added the one of the Planner, fifty-one until ADR 0060 added the gateway of a
    guided session, fifty-two until ADR 0062 added the four of the policies and the four pages of
    their view, and sixty until ADR 0063 added the three of the vault, the four of the browser
    and the five pages of their view, seventy-two until ADR 0083 added the two of the questions,
    seventy-four until ADR 0084 added the ones of the projects and the pages of them, on the
    Command Center and on the phone, and a hundred and sixteen until ADR 0085 added the three of
    where the work goes on GitHub and the three of their pages, and a hundred and twenty-two until
    ADR 0087 added the nine of the memory and its pages on the two surfaces;
    ``tests/api/test_security.py`` proves that every one of them is behind the middleware, and
    which identity reaches which."""
    assert len(coded_routes()) == 147


def test_the_route_of_m14_1_is_the_one_adr_0057_adds() -> None:
    assert documented_routes(spending_adr_text()) == {("GET", "/spend")}
    assert routes_after_0056() - routes_after_0057() == {("GET", "/spend")}


def test_the_route_of_m14_2_is_the_one_adr_0058_adds() -> None:
    assert routes_after_0057() - routes_after_0059() == {("POST", "/tasks/{task_id}/planning")}


def test_the_route_of_m14_3_is_the_one_adr_0060_adds() -> None:
    assert documented_routes(guided_adr_text()) == {("POST", "/sessions/{session}/v1/messages")}


def test_the_routes_of_m13_12_are_the_ones_adr_0062_adds() -> None:
    """Four of the API and four of the console: the console's are read again, against the
    middleware, by ``tests/docs/test_adr_command_center.py`` (decision 23)."""
    assert routes_after_0061() - routes_after_0062() == {
        ("GET", "/policies"),
        ("POST", "/policies/preview"),
        ("POST", "/policies"),
        ("POST", "/policies/{policy_id}/revoke"),
        ("GET", "/console/policies"),
        ("POST", "/console/policies/preview"),
        ("POST", "/console/policies"),
        ("POST", "/console/policies/revoke"),
    }


def test_the_routes_of_m13_9_are_the_ones_adr_0063_adds() -> None:
    assert routes_after_0062() - routes_after_0063() == {
        ("GET", "/vault"),
        ("POST", "/vault/session"),
        ("POST", "/vault/lock"),
        ("GET", "/browser"),
        ("POST", "/browser/window"),
        ("POST", "/browser/open"),
        ("POST", "/browser/close"),
        ("GET", "/console/browser"),
        ("POST", "/console/browser/window"),
        ("POST", "/console/browser/open"),
        ("POST", "/console/browser/close"),
        ("POST", "/console/browser/lock"),
    }
    assert not routes_after_0062() & documented_routes(policies_adr_text())


def test_the_routes_of_m14_7_are_the_ones_adr_0083_adds() -> None:
    assert routes_after_0063() - routes_after_0083() == {
        ("GET", "/questions"),
        ("POST", "/questions/{question_id}/answer"),
    }
    assert not routes_after_0063() & documented_routes(accounts_adr_text())


def test_the_one_route_of_the_restart_is_the_one_adr_0039_adds() -> None:
    """Added, never replacing (M12.3 dec. L): the five of ADR 0037 §4 and the three of ADR 0038 §11
    keep their rows where they are, and a node's routes go from five to six."""
    added = documented_node_routes(node_macos_adr_text())

    assert added == {("GET", "/nodes/me")}
    assert not added & (documented_node_routes() | documented_node_routes(work_adr_text()))


def test_the_three_routes_of_the_work_are_the_ones_adr_0038_adds() -> None:
    """Added, never replacing: the five of ADR 0037 §4 keep their rows there, and a node's routes
    go from two to five (M12.2, I8)."""
    added = documented_node_routes(work_adr_text())

    assert added == {
        ("POST", "/nodes/work"),
        ("POST", "/nodes/work/result"),
        ("POST", "/nodes/work/renew"),
    }
    assert not added & documented_node_routes()


# ----------------------------------------------------------------------------------------
# §10 — which exception becomes which status
# ----------------------------------------------------------------------------------------


def documented_errors(text: str) -> dict[str, int]:
    rows = {
        match.group(2): int(match.group(4))
        for line in text.splitlines()
        if (match := ERROR_ROW.match(line)) is not None and match.group(2) is not None
    }
    assert rows, "ADR 0023 §10 must contain the table of the failures"
    return rows


def test_the_error_table_is_the_one_the_application_installs() -> None:
    assert (
        documented_errors(adr_text())
        | documented_errors(cli_adr_text())
        | documented_errors(nodes_adr_text())
        | documented_errors(work_adr_text())
        | documented_errors(companion_adr_text())
        | documented_errors(policies_adr_text())
        | documented_errors(accounts_adr_text())
        | documented_errors(projects_adr_text())
        | documented_errors(stages_adr_text())
        | documented_errors(memory_adr_text())
    ) == {failure.exception.__name__: failure.status for failure in FAILURES}


def test_the_failure_m14_7_adds_is_the_one_adr_0083_documents() -> None:
    assert documented_errors(projects_adr_text()) == {"QuestionAlreadyAnsweredError": 409}


def test_the_failures_m14_7_adds_after_it_are_the_ones_adr_0084_documents() -> None:
    assert documented_errors(stages_adr_text()) == {
        "ProjectOutOfReachError": 409,
        "ProjectRefusedError": 409,
        "ProjectUnreadableError": 409,
        "QuestionWaitsNoMoreError": 409,
    }


def test_the_failures_m13_9_adds_are_the_ones_adr_0063_documents() -> None:
    assert documented_errors(accounts_adr_text()) == {
        "VaultRefusedError": 409,
        "VaultKeyNotLocalError": 403,
        "BrowserRefusedError": 409,
        "BrowserOutOfReachError": 409,
    }


def test_the_failures_m13_12_adds_are_the_ones_adr_0062_documents() -> None:
    assert documented_errors(policies_adr_text()) == {
        "PolicyRefusedError": 422,
        "PolicyWouldNotStartError": 422,
        "PolicyPreviewChangedError": 409,
        "PolicyNotLiveError": 409,
        "AuthorizationAlreadyRevokedError": 409,
        "PolicyOutOfReachError": 409,
    }


def test_the_failure_m12_5_adds_is_the_one_adr_0043_documents() -> None:
    """One row, and it is the one refusal of an enrolment code that is not the shared 401."""
    assert documented_errors(companion_adr_text()) == {"EnrollmentRoleError": 422}


def test_the_failure_m8_2_adds_is_the_one_adr_0024_documents() -> None:
    assert documented_errors(cli_adr_text()) == {"AuditChainError": 409}


def test_the_failures_of_the_work_are_the_ones_adr_0038_documents() -> None:
    """Added, never replacing (M12.2, ADR 0038 §12): the statuses of the way of the work, and the
    two ``404`` that must also share their *sentence* — which ``tests/api/test_failures.py`` holds,
    because a table cannot say what a body says."""
    added = documented_errors(work_adr_text())

    assert added == {
        "AssignmentExpiredError": 410,
        "AssignmentVoidError": 410,
        "WorkNotYoursError": 404,
        "AssignmentNotUsableError": 404,
        "AssignmentAtCapError": 409,
        "DeliveryConflictError": 409,
    }
    assert not set(added) & set(documented_errors(adr_text()))


def test_the_token_row_belongs_to_no_exception() -> None:
    """A 401 comes from the middleware, before any route and any handler (ADR 0023 §7)."""
    rows = [line for line in adr_text().splitlines() if (m := ERROR_ROW.match(line)) and m.group(3)]

    assert len(rows) == 1
    assert "401" in rows[0]


@pytest.mark.parametrize("failure", FAILURES, ids=lambda failure: failure.exception.__name__)
def test_every_failure_has_a_code_to_branch_on(failure: object) -> None:
    code = failure.code
    assert code and code.islower() and " " not in code


def test_the_table_reads_from_the_most_specific_to_the_least() -> None:
    """Which handler runs is decided by walking the exception's ancestry, so the most derived
    registered class wins whatever the order — the order is for whoever reads the table, and a
    base sitting above its own subclass would read as if it swallowed it."""
    for index, failure in enumerate(FAILURES):
        for later in FAILURES[index + 1 :]:
            assert not issubclass(later.exception, failure.exception), (
                f"{later.exception.__name__} must come before {failure.exception.__name__}"
            )


# ----------------------------------------------------------------------------------------
# §12 — the rule this ADR introduces
# ----------------------------------------------------------------------------------------


def test_rule_27_is_registered_under_the_name_the_adr_gives_it() -> None:
    assert RULE_NAME in adr_text()
    assert any(rule for rule in RULES if rule == "concrete-names")


# ----------------------------------------------------------------------------------------
# The declared limit that a caller must be able to read (review of M8.1)
# ----------------------------------------------------------------------------------------


def planner_modules() -> list[Path]:
    """Anything under ``src/ela`` that looks like the Planner of §13."""
    named = [path for path in PACKAGE_ROOT.rglob("*.py") if "planner" in path.stem]
    defines = [
        path
        for path in PACKAGE_ROOT.rglob("*.py")
        if re.search(r"^class Planner\b", path.read_text(encoding="utf-8"), re.MULTILINE)
    ]
    return sorted(set(named + defines))


def test_the_plan_endpoint_says_it_is_for_plans_written_by_hand_while_the_planner_is() -> None:
    """ADR 0023 kept this among the constraints to reopen; the caller reads it in the schema.

    Until M14.2 the test wanted **no** Planner, and failed on purpose the day it arrived. It
    arrived (ADR 0058, decision J), and the sentence was revisited: the route stays for the plans a
    person writes, and says so. Now the test wants the Planner **present** and the sentence naming
    its route — and fails on purpose the day the Planner disappeared, because the sentence would be
    false again.
    """
    planner = planner_modules()
    assert planner, "no Planner: PLAN_IS_TEMPORARY names a route that is not there"

    assert "POST /tasks/{task_id}/planning" in PLAN_IS_TEMPORARY
    assert "by hand" in PLAN_IS_TEMPORARY
    assert "without a version bump" in PLAN_IS_TEMPORARY
    assert "temporary" not in PLAN_IS_TEMPORARY, "the shape is a hand's, not one waiting for §13"


def test_the_route_carries_that_sentence_as_its_description() -> None:
    """``description=`` and not the docstring: what the schema says is a decision, and the
    docstring is for whoever reads the code."""
    plan = next(
        route
        for route in api_routers()["tasks"].routes
        if getattr(route, "path", None) == "/tasks/{task_id}/plan"
    )

    assert plan.description == PLAN_IS_TEMPORARY


def test_the_adr_names_the_limit_too() -> None:
    text = adr_text()
    assert "Vincoli dichiarati" in text
    assert "superficie pubblica dell'API" in text
