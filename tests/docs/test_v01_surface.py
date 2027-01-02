"""What v0.1 exposes, counted: no route, capability, tool or command more than today.

M9.4 is a release milestone — documents, derivations and observations — and its first promise is
that it adds nothing. A promise like that is worth exactly as much as the test that holds it, so
here are the four numbers, each read from the thing itself and not from a list kept beside it: the
application's own routes, the catalogue the composition root builds, the registry of tools, the
Typer tree of the CLI.

These numbers are meant to change — a capability is the whole point of the next phase. When one
does, this test fails and somebody writes down what was added, which is the only thing it is for.
"""

from __future__ import annotations

from pathlib import Path

from typer import Typer

from ela.cli.app import app as cli_app
from ela.permissions import catalogue_v01
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeModelProvider
from ela.tools import tools_v01, verifiers_v01
from tests.api.routers import api_routers, routes_of
from tests.docs.test_adr_cli import stato
from tests.routing.support import routing_for

V01_ROUTERS = ("approvals", "audit", "devices", "results", "system", "tasks")
"""The six modules of ``ela.api`` whose routes are v0.1's fifteen (ADR 0023 §6, ADR 0024 §5,
ADR 0025 §4) — named, and found in the package rather than imported by hand."""

LATER_ROUTERS = (
    "browser",
    "companion",
    "console",
    "companion_memory",
    "companion_projects",
    "console_memory",
    "console_projects",
    "context",
    "memory",
    "nodes",
    "perception",
    "policies",
    "projects",
    "questions",
    "sessions",
    "spend",
    "vault",
    "voice",
)
"""The router modules the phases after v0.1 added, kept beside the six rather than folded into
them (ADR 0029 §13) — the shape ``LATER_COMMANDS`` already has below."""

CAPABILITIES = ("core.echo", "workspace.write_note", "model.complete")
TOOLS = ("core-echo", "workspace-notes", "model-complete")
COMMANDS = (
    "approvals",
    "audit tail",
    "audit verify",
    "context",
    "device list",
    "diagnostics",
    "health",
    "init",
    "perception",
    "provider list",
    "serve",
    "task approve",
    "task cancel",
    "task create",
    "task deny",
    "task list",
    "task plan",
    "task results",
    "task run",
    "task show",
)


def commands_of(app: Typer) -> list[str]:
    """The commands of ``app``, with the one definition of the generator of STATO (M12.1b)."""
    paths: list[str] = stato().command_paths(app)
    return paths


def test_every_router_of_the_api_is_v01s_or_came_after() -> None:
    """A closed world over the package, not over a list (M12.1, first commit).

    The old tuple imported six modules and counted what it had imported, so a seventh module
    stayed invisible and the count stayed green. Now the modules are found by walking
    ``ela.api``: a router module that is neither v0.1's nor in ``LATER_ROUTERS`` fails here **by
    name**, and so does a classified one that has disappeared.
    """
    found = set(api_routers())
    classified = {*V01_ROUTERS, *LATER_ROUTERS}

    assert found - classified == set(), "router modules nobody classified"
    assert classified - found == set(), "classified router modules that no longer exist"


def test_the_routers_carry_the_fifteen_routes_of_v01_and_no_others() -> None:
    """Fifteen written routes (ADR 0023 §6); ``/openapi.json`` is FastAPI's, and behind the token
    like the rest (``tests/api/test_security.py`` counts what the app really serves)."""
    from tests.docs.test_adr_composition import routes_after_0048

    routers = api_routers()

    # ``GET /tasks/finished`` (ADR 0049) lives in the tasks router, one of v0.1's: the fifteen are
    # what v0.1 wrote, and a route a later ADR adds to one of its modules is not one of them.
    assert len(routes_of(routers[name] for name in V01_ROUTERS) - routes_after_0048()) == 15


def test_the_catalogue_holds_the_three_capabilities_of_v01() -> None:
    assert tuple(str(spec.id) for spec in catalogue_v01().specs()) == CAPABILITIES


def test_the_registry_holds_one_tool_and_one_verifier_per_capability(tmp_path: Path) -> None:
    clock, ids = FakeClock(), FakeIdGenerator()
    router, providers = routing_for(FakeModelProvider(clock, ids))
    tools = tools_v01(root=tmp_path, clock=clock, ids=ids, router=router, providers=providers)
    verifiers = verifiers_v01(root=tmp_path, router=router)

    assert tuple(sorted(tool.name for tool in tools.tools())) == tuple(sorted(TOOLS))
    assert {tool.capability_id for tool in tools.tools()} == {
        verifier.capability_id for verifier in verifiers.verifiers()
    }


LATER_COMMANDS = (
    "browser close",
    "browser open",
    "browser status",
    "browser window hide",
    "browser window show",
    "memory anew",
    "memory correct",
    "memory forget",
    "memory list",
    "memory missing",
    "memory open",
    "memory search",
    "memory show",
    "node enroll",
    "node revoke",
    "node run",
    "node window",
    "policy create",
    "policy list",
    "policy revoke",
    "project change",
    "project close",
    "project diff",
    "project forget",
    "project list",
    "project login",
    "project logout",
    "project model",
    "project new",
    "project notice",
    "project repository",
    "project resume",
    "project show",
    "project phone",
    "project stop",
    "project unwish",
    "project whole",
    "project wish",
    "project yes",
    "question answer",
    "question list",
    "spend",
    "task finished",
    "vault close",
    "vault open",
    "vault status",
    "voice",
    "voice audition",
    "voice preview",
)
"""What the phases after v0.1 added, kept beside the twenty rather than folded into them
(ADR 0029 §13). ``ela voice`` is the group's own callback, which is what makes the bare ``ela
voice`` answer instead of printing help, and since M12.1b it is counted here as everywhere else:
it is something a person types and gets an answer from (ADR 0034 §9)."""


def test_the_cli_offers_the_twenty_commands_of_v01_plus_what_came_after() -> None:
    assert tuple(commands_of(cli_app)) == tuple(sorted((*COMMANDS, *LATER_COMMANDS)))
