"""The tables of ADR 0024 and the CLI say the same thing.

Four tables, four shapes: §3 (the commands and the route each one calls, seventeen here and an
eighteenth in ADR 0025 §10), §4 (the
protocol that ``audit verify`` needs and why it is not a port), §6 (the four exit codes) and §7
(the rule that lets the CLI import typer, extended from ADR 0002). The routes ADR 0024 adds and
the failure it adds are checked in ``test_adr_composition.py``, with the tables they extend.

The list of variables ``ela init`` writes is here too: it is documentation of another kind —
``.env.example`` — and the two must not drift, because a variable added to one and not the other
is a variable nobody discovers.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from functools import cache
from pathlib import Path
from types import ModuleType

from ela.api.security import (
    CODE_ROUTES,
    NODE_ROUTES,
    SURFACES,
)
from ela.audit.verifier import AuditVerifier
from ela.cli import setup
from ela.cli.app import app
from ela.cli.errors import CONFIGURATION, OK, REFUSED, UNREACHABLE
from ela.cli.setup import TOKEN_VARIABLE, VARIABLES
from ela.infrastructure.persistence import SqlAuditLog
from ela.tombstones import (
    RETIRED_SETTINGS,
)
from tests.architecture.rules import INFRA_PACKAGES, RULES
from tests.contracts.protocols import method_names, port_protocols

REPO_ROOT = Path(__file__).resolve().parents[2]
ADR_PATH = REPO_ROOT / "docs" / "adr" / "0024-cli.md"
DEBTS_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0025-phase-8-debts.md"
PERCEPTION_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0028-perception-core.md"
CONTEXT_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0032-context-core.md"
VOICE_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0034-voice-online.md"
NODES_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0037-node-identity.md"
NODE_MACOS_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0039-node-macos.md"
FINISHED_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0049-finished-on-the-homes.md"
SPENDING_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0057-spending-cap.md"
PLANNER_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0058-planner.md"
POLICIES_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0062-policies.md"
ACCOUNTS_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0063-browser-with-your-accounts.md"
PROFILE_ON_A_NODE_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0079-the-profile-on-a-node.md"
PROJECTS_ADR_PATH = REPO_ROOT / "docs" / "adr" / "0083-a-session-works-on-a-project.md"
STAGES_ADR_PATH = PROJECTS_ADR_PATH.with_name("0084-a-project-from-a-sentence-to-its-last-stage.md")
GITHUB_ADR_PATH = PROJECTS_ADR_PATH.with_name("0085-the-work-goes-to-github.md")
MEMORY_ADR_PATH = PROJECTS_ADR_PATH.with_name("0087-the-memory-in-the-files-of-the-person.md")
ENV_EXAMPLE = REPO_ROOT / ".env.example"

COMMAND_ROW = re.compile(
    r"^\| `ela ([\w ]+)` \| (?:`(GET|POST) (/[\w{}/]*)`|\*\(([^)]*)\)\*) \| ((?:`\d` ?)+) \|$"
)
EXIT_ROW = re.compile(r"^\| `(\d)` \| ([^|]+) \|$")
PROTOCOL_ROW = re.compile(r"^\| `(\w+)` \| `(\w+)\(\)` \| `([\w.]+)` \| ([^|]+) \|$")
RULE_ROW = re.compile(r"^\| (\d+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$")
ENV_VARIABLE = re.compile(r"^#?\s*(ELA_\w+)\s*=", re.MULTILINE)
RULE_NAME = "cli-talks-over-the-api"
RETIRED = frozenset(RETIRED_SETTINGS)
"""Every retired variable (ADR 0022 §8, ADR 0037 §15): declared as a tombstone, never offered."""
"""Declared to be refused, never to be set (ADR 0022 §8): a field ELA reads only to say no."""


def adr_text() -> str:
    """ADR 0024, ADR 0025, ADR 0028 and ADR 0032, read together.

    An ADR is immutable, so a command a later milestone adds is documented in *its* ADR, in the
    row shape of this table (ADR 0025 §10, ADR 0028 §12). The table of commands is therefore the
    union of the documents, exactly as the table of ports is (``test_adr_ports.py``).
    """
    return "\n".join(
        path.read_text(encoding="utf-8")
        for path in (
            ADR_PATH,
            DEBTS_ADR_PATH,
            PERCEPTION_ADR_PATH,
            CONTEXT_ADR_PATH,
            VOICE_ADR_PATH,
            NODES_ADR_PATH,
            NODE_MACOS_ADR_PATH,
            FINISHED_ADR_PATH,
            SPENDING_ADR_PATH,
            PLANNER_ADR_PATH,
            POLICIES_ADR_PATH,
            ACCOUNTS_ADR_PATH,
            PROFILE_ON_A_NODE_ADR_PATH,
            PROJECTS_ADR_PATH,
            STAGES_ADR_PATH,
            GITHUB_ADR_PATH,
            MEMORY_ADR_PATH,
        )
    )


def commands_after_0048() -> set[str]:
    """The commands the ADRs after ADR 0048 added, read from them: what the test of an earlier ADR
    takes away to keep counting what that ADR saw (the shape of ``routes_after_0048``)."""
    found = set(documented_commands_of(FINISHED_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0049 documents a command"
    return found | commands_after_0056()


def commands_after_0056() -> set[str]:
    """The commands the ADRs after ADR 0056 added, read from them: ADR 0057's (M14.1), and ADR
    0062's since M13.12."""
    found = set(documented_commands_of(SPENDING_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0057 documents a command"
    return found | commands_after_0061()


def commands_after_0061() -> set[str]:
    """The commands the ADRs after ADR 0061 added, read from them: what the tests of ADR 0057 to
    ADR 0060 take away to keep counting the twenty-eight they saw — ADR 0062's (M13.12)."""
    found = set(documented_commands_of(POLICIES_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0062 documents a command"
    return found | commands_after_0062()


def commands_after_0062() -> set[str]:
    """The commands the ADRs after ADR 0062 added, read from them: what the test of ADR 0062 takes
    away to keep counting the thirty-one it saw — ADR 0063's (M13.9), and the ones after it."""
    found = set(documented_commands_of(ACCOUNTS_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0063 documents a command"
    return found | commands_after_0063()


def commands_after_0063() -> set[str]:
    """The commands the ADRs after ADR 0063 added, read from them: what the tests of ADR 0063 to
    ADR 0077 take away to keep counting the thirty-nine they saw — ADR 0079's (M13.11, S2), and
    the ones after it."""
    found = set(documented_commands_of(PROFILE_ON_A_NODE_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0079 documents a command"
    return found | commands_after_0079()


def commands_after_0079() -> set[str]:
    """The commands the ADRs after ADR 0079 added, read from them: what the test of ADR 0079 takes
    away to keep counting the forty it saw — ADR 0083's (M14.7), and the ones after it."""
    found = set(documented_commands_of(PROJECTS_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0083 documents a command"
    return found | commands_after_0083()


def commands_after_0083() -> set[str]:
    """The commands the ADRs after ADR 0083 added, read from them: what its test takes away to keep
    counting the forty-four it saw — ADR 0084's (M14.7), and the ones after it."""
    found = set(documented_commands_of(STAGES_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0084 documents a command"
    return found | commands_after_0084()


def commands_after_0084() -> set[str]:
    """The commands the ADRs after ADR 0084 added, read from them: what its test takes away to keep
    counting the fifty-nine it saw — ADR 0085's (M14.7), and the ones after it."""
    found = set(documented_commands_of(GITHUB_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0085 documents a command"
    return found | commands_after_0085()


def commands_after_0085() -> set[str]:
    """The commands the ADRs after ADR 0085 added, read from them: what its test takes away to keep
    counting the sixty-one it saw — ADR 0087's (M15.4)."""
    found = set(documented_commands_of(MEMORY_ADR_PATH.read_text(encoding="utf-8")))
    assert found, "ADR 0087 documents a command"
    return found


def node_macos_adr_text() -> str:
    """ADR 0039 alone, for the table that is only its own: the fifth edge of rule 3."""
    return NODE_MACOS_ADR_PATH.read_text(encoding="utf-8")


def cli_adr_text() -> str:
    """ADR 0024 alone, for the tables that are only its own: the exit codes and rule 28."""
    return ADR_PATH.read_text(encoding="utf-8")


# ----------------------------------------------------------------------------------------
# §3 — the commands, and the route each one calls
# ----------------------------------------------------------------------------------------


CALLER = "chiamante"
LOCAL = "locale"
RESIDENT = "residente"
SPECIES = frozenset({CALLER, LOCAL, RESIDENT})
"""The three kinds of command (ADR 0024 §2, ADR 0039 §4), named in the middle column of the table.

A **caller**'s life *is* one request and it names the route; a **local** opens no client at all; a
**resident** opens one and then stays, because its life is not one request. Until M12.3 the second
column had two shapes and the parenthetical's *text* was captured and read by nobody — so the third
species cost a word and not a regex.
"""


def documented_commands() -> dict[str, tuple[str, str] | None]:
    """command → the (method, path) it calls, or ``None`` for the ones that name no route."""
    return documented_commands_of(adr_text())


def documented_command_routes() -> set[tuple[str, str]]:
    """Every route a row of the table names, **all of them**: since ADR 0058 §8 one command calls
    two — ``ela task plan`` sends a plan written by hand with ``--file``, and asks the Planner
    without — and a dictionary by command would keep only the last row it read."""
    found = {
        (match.group(2), match.group(3))
        for line in adr_text().splitlines()
        if (match := COMMAND_ROW.match(line)) is not None and match.group(2) is not None
    }
    assert found, "the table of the commands names routes"
    return found


def documented_species() -> dict[str, str]:
    """command → which of the three kinds its row declares it to be.

    A row that names a route is a caller; one with a parenthetical says its kind in the word before
    the colon. Reading that word is what keeps ``local`` meaning what its reason says — "opens no
    client" — instead of quietly becoming "has no route", which is not the same claim and stopped
    being true the day a node arrived.
    """
    kinds: dict[str, str] = {}
    for line in adr_text().splitlines():
        if (match := COMMAND_ROW.match(line)) is None:
            continue
        parenthetical = match.group(4)
        kinds[match.group(1)] = (
            CALLER if parenthetical is None else parenthetical.split(":")[0].strip()
        )
    assert kinds, "ADR 0024 §3 must contain the table of the commands"
    return kinds


def commands_of_species(kind: str) -> set[str]:
    return {name for name, declared in documented_species().items() if declared == kind}


def documented_commands_of(text: str) -> dict[str, tuple[str, str] | None]:
    rows: dict[str, tuple[str, str] | None] = {}
    for line in text.splitlines():
        if (match := COMMAND_ROW.match(line)) is not None:
            method, path = match.group(2), match.group(3)
            rows[match.group(1)] = None if method is None else (method, path)
    assert rows, "ADR 0024 §3 must contain the table of the commands"
    return rows


def documented_command_exits() -> dict[str, frozenset[int]]:
    """command → the exit codes its row promises. Read by ``tests/cli/test_exit_codes.py``,
    which drives every command in the three ways that fail and checks it comes back with one."""
    rows = {
        match.group(1): frozenset(int(code) for code in re.findall(r"\d", match.group(5)))
        for line in adr_text().splitlines()
        if (match := COMMAND_ROW.match(line)) is not None
    }
    assert rows, "ADR 0024 §3 must give each command its exit codes"
    return rows


STATO_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "generate_stato.py"


@cache
def stato() -> ModuleType:
    """``scripts/generate_stato.py``, loaded by path under a name of its own: its ``command_paths``
    is the one definition of what the CLI offers (M12.1b), and a name of its own keeps this copy
    from replacing the one ``tests/docs/test_stato.py`` loads."""
    spec = importlib.util.spec_from_file_location("generate_stato_commands", STATO_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def coded_commands() -> set[str]:
    """Every command the app serves, a sub-command written as its group and its name.

    A **group that answers on its own** counts as one of them (M11.3): ``ela voice`` is a group
    with a callback and ``invoke_without_command``, so it is something a person types and gets an
    answer from, not a help screen — and the table of ADR 0024 §3 is about what can be typed.
    Counted by the generator of STATO, with the one definition both use since M12.1b: until then
    this function and the generator had a rule each, and STATO said one command less.
    """
    paths: list[str] = stato().command_paths(app)
    return set(paths)


def test_the_commands_of_the_adr_are_the_commands_of_the_code() -> None:
    assert set(documented_commands()) == coded_commands()


def test_there_are_thirty_nine_of_them() -> None:
    """Twenty-six until ADR 0049 added ``ela task finished``, the client of its one route,
    twenty-seven until ADR 0057 added ``ela spend``, the client of its, twenty-eight until ADR
    0062 added the three of ``ela policy``, and thirty-one until ADR 0063 added the three of
    ``ela vault`` and the five of ``ela browser``."""
    assert len(coded_commands() - commands_after_0063()) == 39  # ADR 0079's are later


def test_the_commands_after_adr_0024_are_the_ones_the_later_adrs_add() -> None:
    """``task results`` (ADR 0025 §4), ``perception`` (ADR 0028 §12), ``context`` (ADR 0032 §13).

    Each is the client of the one route its milestone introduced, and each is documented in the
    ADR that introduced it rather than back-written into ADR 0024.
    """
    added = set(documented_commands()) - set(documented_commands_of(cli_adr_text()))

    assert added == {
        "task results",
        "node enroll",
        "node revoke",
        "perception",
        "context",
        "voice",
        "voice preview",
        "voice audition",
        "node run",
        "task finished",
        "spend",
        "policy create",
        "policy list",
        "policy revoke",
        "vault status",
        "vault open",
        "vault close",
        "browser status",
        "browser window show",
        "browser window hide",
        "browser open",
        "browser close",
        "node window",
        "question list",
        "question answer",
        "project repository",
        "project whole",
        "project login",
        "project logout",
        "project new",
        "project list",
        "project show",
        "project diff",
        "project model",
        "project yes",
        "project change",
        "project phone",
        "project wish",
        "project unwish",
        "project notice",
        "project stop",
        "project resume",
        "project close",
        "project forget",
        "memory anew",
        "memory correct",
        "memory forget",
        "memory list",
        "memory missing",
        "memory open",
        "memory search",
        "memory show",
    }


def test_the_local_commands_are_the_ones_that_open_no_client() -> None:
    """``serve`` starts the process, ``init`` runs before there is one (ADR 0024 §2).

    Two until M12.3, and that was the point of M12.3 having grown a species instead of widening
    this: the reason is a claim about opening a client, and ``ela node run`` opens one. **Rewritten
    openly in M13.11** (S2, 7; ADR 0079 §6): ``ela node window`` is the third, and for the same
    reason — it opens no client: the window of the login runs on the PC, in the command's process.
    ``ela project login`` is the fourth (M14.7, ADR 0083 §8): Claude Code runs in this terminal;
    and ``ela project logout`` the fifth, where it runs in the fence of a session.
    """
    assert commands_of_species(LOCAL) == {
        "init",
        "serve",
        "node window",
        "project login",
        "project logout",
    }


def test_one_command_is_resident_and_it_is_the_one_whose_life_is_not_one_request() -> None:
    """ADR 0039 §4: it opens a client, so it can be refused and can find nobody there — but no
    answer makes it return, which is what neither of the other two kinds describes."""
    assert commands_of_species(RESIDENT) == {"node run"}


def test_every_command_declares_one_of_the_three_species() -> None:
    """A parenthetical misspelled — ``*(nodo: …)*`` — would otherwise fall in with the locals in
    silence, and inherit a promise of two exit codes that is false of it."""
    declared = set(documented_species().values())

    assert declared <= SPECIES, declared - SPECIES


def test_every_other_command_names_a_route_the_application_serves() -> None:
    from tests.docs.test_adr_composition import coded_routes

    assert documented_command_routes() <= coded_routes()


def test_every_route_is_reachable_from_the_command_line() -> None:
    """The point of the perimeter (decision 2a): a whole turn of ELA without ``curl``.

    Fourteen routes, fourteen commands that call them — ``diagnostics`` and ``provider list``
    share one — so a route added tomorrow without a command fails here.
    """
    from tests.docs.test_adr_composition import coded_routes

    assert documented_command_routes() == coded_routes() - NODE_CALLED


def _pages_of_every_surface() -> frozenset[tuple[str, str]]:
    """Every route of every browser, **derived** from the middleware's table (M17.2 dec. 15).

    Not a second name per surface: with the console there would have been one more literal here,
    and at the fourth surface somebody would forget it. Empty would mean this set no longer
    excuses any page, and the assertion above would start asking for a command for each — so it
    refuses to be.
    """
    found = frozenset(route for one in SURFACES for route in one.routes | one.code_routes)
    assert found, "no surface serves a page: every page would be asked for an ela command"
    return found


def _the_gateway_of_every_session() -> frozenset[tuple[str, str]]:
    """The routes a guided session calls (M14.3, ADR 0060), **derived** from the router of
    ``ela.api.sessions``: a session's gateway is called by Claude Code, from loopback, with the
    session's token — never by a person, and so never by an ``ela`` command. Empty would mean this
    set excuses nothing any more, so it refuses to be."""
    from ela.api import sessions
    from tests.api.routers import routes_of

    found = frozenset(routes_of([sessions.router]))
    assert found, "the gateway of a session has no route: nothing to excuse"
    return found


NODE_CALLED = (
    NODE_ROUTES | CODE_ROUTES | _pages_of_every_surface() | _the_gateway_of_every_session()
)
"""The routes no command calls, classified by name the way ``LATER_ROUTERS`` classifies, so a route
added tomorrow without a command still fails above.

The node's (ADR 0037 §4) are called by a node; a session's gateway (ADR 0060) by a guided session;
a surface's (ADR 0043 §5, ADR 0044) are called by a browser, and a browser is not a terminal: there
is no ``ela`` command for a page, and there is no page for a command. The perimeter of ADR 0024
§2 — a whole turn of ELA without ``curl`` — is about what a **person at this machine** can do, and
it is untouched: everything the pages do, ``ela task approve``, ``ela task run`` and ``ela task
cancel`` already did."""


def test_a_command_that_talks_to_ela_can_end_in_any_of_the_four_ways() -> None:
    """It can work, be refused, be misconfigured, or find nobody there."""
    exits = documented_command_exits()
    calling = [name for name, route in documented_commands().items() if route is not None]

    assert calling
    assert all(exits[name] == {OK, REFUSED, CONFIGURATION, UNREACHABLE} for name in calling)


def test_a_local_command_can_only_work_or_be_misconfigured() -> None:
    """``init`` and ``serve`` open no client, so nothing can refuse them and no port can be
    closed to them: the two codes that belong to a client are not theirs to produce. **Rewritten
    openly in M13.11** (ADR 0079 §6, revising ADR 0024 §2 and §6): ``ela node window`` opens no
    client either, and **the machine it runs on can refuse it** — a folder of the profile held, or
    unfit —, with ``1``; ``3`` stays a client's alone. So can the login of a session,
    and leaving it (M14.7)."""
    exits = documented_command_exits()
    locals_ = commands_of_species(LOCAL)
    by_hand = {"node window", "project login", "project logout"}

    assert all(exits[name] == {OK, CONFIGURATION} for name in locals_ - by_hand)
    assert all(exits[name] == {OK, REFUSED, CONFIGURATION} for name in by_hand)
    assert all(UNREACHABLE not in exits[name] for name in locals_)


def test_a_resident_command_can_end_in_any_of_the_four_ways() -> None:
    """It opens a client, so both codes that belong to one are its to produce: a revoked node is
    refused (``1``) and a Core that is not there cannot be reached (``3``). A row promising two
    would be a table that lies, and the table of exits is a contract for whoever writes a script
    (ADR 0024 §6)."""
    exits = documented_command_exits()
    resident = commands_of_species(RESIDENT)

    assert resident
    assert all(exits[name] == {OK, REFUSED, CONFIGURATION, UNREACHABLE} for name in resident)


# ----------------------------------------------------------------------------------------
# §4 — the protocol that is deliberately not a port
# ----------------------------------------------------------------------------------------


def documented_protocol() -> tuple[str, str, str]:
    rows = [
        (match.group(1), match.group(2), match.group(3))
        for line in cli_adr_text().splitlines()
        if (match := PROTOCOL_ROW.match(line)) is not None
    ]
    assert len(rows) == 1, "ADR 0024 §4 must document exactly one protocol"
    return rows[0]


def test_the_protocol_is_the_one_the_code_declares() -> None:
    name, member, module = documented_protocol()

    assert name == AuditVerifier.__name__
    assert module == AuditVerifier.__module__
    assert method_names(AuditVerifier) == frozenset({member})


def test_it_is_not_a_port_and_the_audit_log_still_has_two_members() -> None:
    """A port that returned ``ChainSummary`` would drag the chain into ``ela.ports``; and whoever
    receives ``AuditLog`` must not gain a third way to write."""
    ports = {protocol.__name__: protocol for protocol in port_protocols()}

    assert AuditVerifier.__name__ not in ports
    assert method_names(ports["AuditLog"]) == frozenset({"append", "read"})
    assert issubclass(SqlAuditLog, AuditVerifier)  # the adapter is the implementation


# ----------------------------------------------------------------------------------------
# §6 — the four exit codes, which are a contract for whoever writes a script
# ----------------------------------------------------------------------------------------


def documented_exits() -> dict[int, str]:
    rows = {
        int(match.group(1)): match.group(2).strip()
        for line in cli_adr_text().splitlines()
        if (match := EXIT_ROW.match(line)) is not None
    }
    assert rows, "ADR 0024 §6 must contain the table of the exit codes"
    return rows


def test_the_exit_codes_of_the_adr_are_the_ones_the_cli_uses() -> None:
    assert set(documented_exits()) == {OK, REFUSED, CONFIGURATION, UNREACHABLE}


def test_each_code_says_which_of_the_four_situations_it_is() -> None:
    documented = documented_exits()

    assert "ELA ha risposto" in documented[REFUSED]
    assert "configurazione" in documented[CONFIGURATION]
    assert "nessuno risponde" in documented[UNREACHABLE]


# ----------------------------------------------------------------------------------------
# §7 — the rule this ADR introduces, and the one it extends
# ----------------------------------------------------------------------------------------


def test_rule_28_is_registered_under_the_name_the_adr_gives_it() -> None:
    assert RULE_NAME in cli_adr_text()
    assert "cli-over-the-api" in RULES


def test_the_extended_rule_3_names_the_fourth_edge() -> None:
    """ADR 0002's row is repeated whole under "Regole estese:", with ``cli/`` in it."""
    rows = [line for line in cli_adr_text().splitlines() if RULE_ROW.match(line)]

    assert len(rows) == 1
    assert rows[0].startswith("| 3 |")
    assert "`cli/`" in rows[0]


def test_the_extended_rule_3_names_the_fifth_edge_in_the_adr_that_opened_it() -> None:
    """M12.3: ``node`` is the fifth, and it is written down where it was added, not back here.

    ADR 0024 is immutable and keeps naming four, which is what it saw. The list itself is pinned
    against the ADR that last changed it — so widening it in silence fails, and widening it with a
    reason is one row in one document.
    """
    rows = [line for line in node_macos_adr_text().splitlines() if RULE_ROW.match(line)]
    rule_three = [row for row in rows if row.startswith("| 3 |")]

    assert len(rule_three) == 1
    assert "`node/`" in rule_three[0]
    assert "`cli/`" in rule_three[0]
    assert set(INFRA_PACKAGES) == {"providers", "infrastructure", "api", "cli", "node"}


# ----------------------------------------------------------------------------------------
# §8 — what ``ela init`` writes, and ``.env.example``
# ----------------------------------------------------------------------------------------


def documented_variables() -> list[str]:
    """The ``ELA_`` variables ``.env.example`` names in an assignment, commented or not.

    ``ELA_ANTHROPIC_MODEL`` is named there in a sentence and not in an assignment, because it was
    retired (ADR 0022 §8): it is not one to suggest, and this is why the pattern reads ``=``.
    """
    return ENV_VARIABLE.findall(ENV_EXAMPLE.read_text(encoding="utf-8"))


def written_by_init() -> list[str]:
    """Every variable ``ela init`` writes: the token, the lines ELA cannot start without, and the
    optional ones — three lists since M13.1b, read here as one."""
    return [
        TOKEN_VARIABLE,
        *(name for name, _ in setup.REQUIRED),
        *(name for name, _ in VARIABLES),
    ]


def test_init_writes_the_variables_the_example_documents() -> None:
    assert sorted(documented_variables()) == sorted(written_by_init())


def test_the_list_of_variables_is_every_variable_ela_actually_reads() -> None:
    """Derived, so "a variable nobody discovers" stops being a promise (M10.1).

    ``VARIABLES`` and ``.env.example`` have always been kept in step with each other; what nobody
    checked is that either of them is in step with the **settings**. A knob added to a
    ``BaseSettings`` and to neither list works perfectly and is invisible, which is the quietest
    way a configurable system stops being configurable.
    """
    from ela.composition.settings import Settings

    declared = {
        f"ELA_{field.upper()}"
        for group in Settings.model_fields.values()
        for field in group.annotation.model_fields  # type: ignore[union-attr]
    }

    assert declared - RETIRED == set(written_by_init())


def test_the_retired_variable_is_not_among_them() -> None:
    """Suggesting it would stop ELA at start-up (ADR 0022 §8).

    It is the one field the settings declare and the lists must not offer, which is why the
    derivation above subtracts it by name instead of quietly allowing a difference.
    """
    assert not RETIRED & set(documented_variables())
    assert not RETIRED & set(written_by_init())
