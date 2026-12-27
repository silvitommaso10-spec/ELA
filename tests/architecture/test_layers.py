"""The architecture rules hold on the real source tree (CLAUDE.md "Architettura", spec §52)."""

import ast
import importlib
import sys
from collections.abc import Iterable
from dataclasses import fields
from functools import cache
from pathlib import Path
from types import SimpleNamespace

import mypy
import pytest
from pydantic import BaseModel

from ela import ports
from ela.domain import TaskEventType
from ela.infrastructure.persistence.orm import Base
from ela.tasks.graph import STEP_EVENTS
from tests.architecture.rules import (
    APPROVAL_FACTORY,
    AUDIT_ADAPTER,
    AUTHORIZATION_BUILDERS_EXEMPT,
    AUTHORIZATION_MODEL,
    AUTHORIZATION_READER,
    AVAILABILITY_FIELD,
    COMPLETE_STEP_METHOD,
    CORE_PACKAGES,
    DECIDE_METHOD,
    DECISION_MODEL,
    DEVICE_REGISTRY_PORT,
    DEVICES_DIR,
    EXECUTE_METHOD,
    EXECUTOR_MODULE,
    GRANT_METHOD,
    LAUNCHER_HOLDERS,
    LAUNCHER_PORT,
    LEG_CLASS,
    LEG_FIELDS,
    ORM_PACKAGE,
    PATHS_MODULE,
    PERMISSIONS_ALLOWED_EXTERNAL,
    PERMISSIONS_DIR,
    PERSISTENCE_MAPPERS,
    PLAN_DOORS,
    PLAN_METHOD,
    PLANNER_MODULE,
    POLICY_FACTORY,
    POLICY_ROUTE,
    PORTS_ALLOWED_INTERNAL,
    RESPOND_METHOD,
    REVOKE_METHOD,
    RULES,
    SECURITY_MODULE,
    STATE_MACHINE_MODULE,
    STEP_EVENT_PREFIX,
    TESTING_DIR,
    VERIFIERS_MODULE,
    Rule,
    cookie_names,
    imported_modules,
    page_modules,
)
from tests.architecture.violations import PACKAGE_ROOT, copy_package

ORCHESTRATOR_MODULE = "orchestrator.py"


def test_required_modules_exist() -> None:
    """A rule about a file that does not exist would hold vacuously."""
    assert (PACKAGE_ROOT / "domain.py").is_file()
    assert (PACKAGE_ROOT / "ports.py").is_file()
    for name in CORE_PACKAGES:
        assert (PACKAGE_ROOT / name / "__init__.py").is_file(), f"missing package ela.{name}"
    assert (PACKAGE_ROOT / TESTING_DIR / "fakes.py").is_file()
    assert (PACKAGE_ROOT / PERSISTENCE_MAPPERS).is_file()
    assert (PACKAGE_ROOT / AUDIT_ADAPTER).is_file()
    assert (PACKAGE_ROOT / PERMISSIONS_DIR / "capabilities.py").is_file()
    assert (PACKAGE_ROOT / PERMISSIONS_DIR / "guardian.py").is_file()
    assert (PACKAGE_ROOT / EXECUTOR_MODULE).is_file()
    assert (PACKAGE_ROOT / DEVICES_DIR / "registry.py").is_file()
    assert (PACKAGE_ROOT / DEVICES_DIR / ORCHESTRATOR_MODULE).is_file()


def test_ports_really_import_the_domain() -> None:
    """Rule 2 held vacuously while ports.py was empty; now it has something to check."""
    imported = [name for name, _ in imported_modules(PACKAGE_ROOT / "ports.py", PACKAGE_ROOT)]
    assert any(name.startswith(PORTS_ALLOWED_INTERNAL) for name in imported)
    assert any(name.startswith("typing") for name in imported)


@pytest.mark.parametrize("rule", RULES.values(), ids=list(RULES))
def test_rule_holds(rule: Rule) -> None:
    violations = rule(PACKAGE_ROOT)
    assert not violations, "\n".join(str(v) for v in violations)


@pytest.mark.parametrize(
    "module",
    [
        "ela.domain",
        "ela.ports",
        "ela.testing.fakes",
        "ela.infrastructure.persistence",
        "ela.audit.chain",
        "ela.tasks.engine",
        "ela.tasks.graph",
        "ela.permissions.capabilities",
        "ela.permissions.guardian",
        "ela.executive.executor",
        "ela.tools.registry",
    ],
)
def test_module_is_importable(module: str) -> None:
    importlib.import_module(module)


POSIX_ONLY = frozenset(
    {"curses", "fcntl", "grp", "posix", "pty", "pwd", "readline", "resource", "syslog", "termios"}
    | {"tty"}
)
"""The modules of the standard library Windows does not have."""

STUBS = Path(mypy.__file__).parent / "typeshed" / "stdlib"


@cache
def not_on_windows(module: str) -> frozenset[str]:
    """The names of ``module`` that Windows does not have, as the stubs of mypy say it."""
    there: set[str] = set()
    elsewhere: set[str] = set()

    def read(body: Iterable[ast.stmt], here: bool) -> None:
        for node in body:
            if isinstance(node, ast.If):
                on = {"sys": SimpleNamespace(platform="win32", version_info=sys.version_info)}
                asks = ast.unparse(node.test)
                holds = bool(eval(asks, on)) if "sys." in asks else True  # noqa: S307
                read(node.body, here and holds)
                read(node.orelse, here and not holds)
            elif isinstance(node, ast.FunctionDef | ast.ClassDef):
                (there if here else elsewhere).add(node.name)
            elif isinstance(node, ast.AnnAssign | ast.Assign):
                named = [node.target] if isinstance(node, ast.AnnAssign) else node.targets
                (there if here else elsewhere).update(
                    one.id for one in named if isinstance(one, ast.Name)
                )

    whole = STUBS / module / "__init__.pyi"
    file = whole if whole.exists() else STUBS / f"{module}.pyi"
    read(ast.parse(file.read_text(encoding="utf-8")).body, True)
    return frozenset(elsewhere - there)


HALF_THERE = ("os", "select", "signal", "socket", "time")
"""The modules Windows has, with less in them."""


def needed_at_import(text: str) -> set[str]:
    """What ``text`` needs while it is being imported itself, and Windows does not have: a module
    of :data:`POSIX_ONLY`, or a name of one of :data:`HALF_THERE`. Outside every function, but for
    its defaults and what decorates it. A node on Windows imports the composition, and through it
    nearly every module of ELA."""
    found: set[str] = set()
    called: dict[str, str] = {}
    names: list[tuple[str, str]] = []
    waiting: list[ast.AST] = [ast.parse(text)]
    while waiting:
        node = waiting.pop()
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
            waiting += [*node.args.defaults, *(one for one in node.args.kw_defaults if one)]
            waiting += [] if isinstance(node, ast.Lambda) else node.decorator_list
            continue
        if isinstance(node, ast.Import):
            found |= {one.name.split(".")[0] for one in node.names} & POSIX_ONLY
            called |= {one.asname or one.name: one.name for one in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None and node.level == 0:
            found |= {node.module.split(".")[0]} & POSIX_ONLY
            names += [(node.module, one.name) for one in node.names]
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            names.append((node.value.id, node.attr))
        waiting.extend(ast.iter_child_nodes(node))
    for whose, name in names:
        module = called.get(whose, whose)
        if module in HALF_THERE and name in not_on_windows(module):
            found.add(f"{module}.{name}")
    return found


def test_every_module_of_ela_is_importable_where_there_is_no_posix() -> None:
    """On 2026-12-25 the login of the projects imported ``termios`` at its top, and on Windows ELA
    did not start at all: the job of the node said so, and nothing on a Mac did. On 2026-12-27 it
    happened again, with ``os.O_NOFOLLOW`` in the key of GitHub, and this looked at modules
    alone."""
    found = {
        str(path.relative_to(PACKAGE_ROOT)): needed
        for path in sorted(PACKAGE_ROOT.rglob("*.py"))
        if (needed := needed_at_import(path.read_text(encoding="utf-8")))
    }
    assert found == {}


@pytest.mark.parametrize(
    ("text", "needed"),
    [
        ("import termios\n", {"termios"}),
        ("import os, pwd as who\n", {"pwd"}),
        ("from fcntl import flock\n", {"fcntl"}),
        ("try:\n    import pty\nexcept ImportError:\n    pty = None\n", {"pty"}),
        ("class A:\n    import resource\n", {"resource"}),
        ("def one():\n    import fcntl\n", set()),
        ("async def one():\n    import termios\n", set()),
        ("from .tty import one\nimport ttyrec\n", set()),
        ("import os\nREADS = os.O_RDONLY | os.O_NOFOLLOW\n", {"os.O_NOFOLLOW"}),
        ("import os as it\nclass A:\n    who = it.getuid()\n", {"os.getuid"}),
        ("from signal import SIGINT, SIGKILL\n", {"signal.SIGKILL"}),
        ("import socket\ndef one(of=socket.AF_UNIX):\n    pass\n", {"socket.AF_UNIX"}),
        ("import os\ndef one(*, of=os.O_NONBLOCK):\n    pass\n", {"os.O_NONBLOCK"}),
        ("import os\n@os.register_at_fork\ndef one():\n    pass\n", {"os.register_at_fork"}),
        ("import os\ndef one():\n    return os.getuid()\n", set()),
        ("import os\nREADS = getattr(os, 'O_NOFOLLOW', 0)\n", set()),
        ("import os\nHERE = os.path.join(os.sep, os.getcwd())\n", set()),
    ],
)
def test_and_one_that_is_not_is_seen(text: str, needed: set[str]) -> None:
    assert needed_at_import(text) == needed


def test_orm_module_really_imports_sqlalchemy_orm() -> None:
    """Rule 8 would hold vacuously if no module imported ``sqlalchemy.orm``."""
    orm = PACKAGE_ROOT / "infrastructure" / "persistence" / "orm.py"
    imported = [name for name, _ in imported_modules(orm, PACKAGE_ROOT)]
    assert any(name.startswith(ORM_PACKAGE) for name in imported)
    assert not any(name.startswith("ela.domain") for name in imported)


def test_mapped_rows_are_not_domain_models() -> None:
    """The static rule 8 at runtime: no ORM class is (or derives from) a pydantic model."""
    mapped = [mapper.class_ for mapper in Base.registry.mappers]
    assert len(mapped) == 13
    assert not any(issubclass(cls, BaseModel) for cls in mapped)


def test_the_leg_of_a_project_is_the_one_rule_65_reads() -> None:
    """The fourth part of rule 65 would hold vacuously if the class had another name."""
    held = {(one.name, one.type) for one in fields(getattr(ports, LEG_CLASS))}
    assert held == LEG_FIELDS


def test_the_audit_adapter_really_talks_to_the_database() -> None:
    """Rule 9 would hold vacuously on a module that issues no SQL at all."""
    imported = [name for name, _ in imported_modules(PACKAGE_ROOT / AUDIT_ADAPTER, PACKAGE_ROOT)]
    assert any(name.startswith("sqlalchemy") for name in imported)
    assert any(name.startswith("ela.audit.chain") for name in imported)


def test_the_engine_really_imports_the_state_machine() -> None:
    """Rule 10 would hold vacuously if nothing in ``ela.tasks`` used the state machine."""
    engine = PACKAGE_ROOT / "tasks" / "engine.py"
    imported = [name for name, _ in imported_modules(engine, PACKAGE_ROOT)]
    assert any(name.startswith(STATE_MACHINE_MODULE) for name in imported)


def test_rule_11_names_exactly_the_event_types_that_move_a_step() -> None:
    """Rule 11 matches on the ``STEP_`` prefix: it must be the fold's set, no more, no less."""
    assert {t for t in TaskEventType if t.name.startswith(STEP_EVENT_PREFIX)} == set(STEP_EVENTS)
    engine = PACKAGE_ROOT / "tasks" / "engine.py"
    imported = [name for name, _ in imported_modules(engine, PACKAGE_ROOT)]
    assert any(name.startswith("ela.tasks.graph") for name in imported)


def test_the_catalogue_really_imports_jsonschema_and_the_domain() -> None:
    """Rule 13 would hold vacuously on a permissions package that imported nothing."""
    catalogue = PACKAGE_ROOT / PERMISSIONS_DIR / "capabilities.py"
    imported = [name for name, _ in imported_modules(catalogue, PACKAGE_ROOT)]
    assert any(name.partition(".")[0] in PERMISSIONS_ALLOWED_EXTERNAL for name in imported)
    assert any(name.startswith("ela.domain") for name in imported)
    assert any(name.startswith("ela.ports") for name in imported)


def test_the_guardian_really_builds_decisions_and_calls_decide() -> None:
    """Rules 12 and 14 would hold vacuously if nothing built a decision or called ``decide``.

    The Guardian does both, inside the package the rules exempt: it constructs every
    ``PermissionDecision`` and ``authorize`` calls ``self.decide``.
    """
    source = (PACKAGE_ROOT / PERMISSIONS_DIR / "guardian.py").read_text(encoding="utf-8")
    assert f"{DECISION_MODEL}(" in source
    assert f"self.{DECIDE_METHOD}(" in source


def test_the_authorizations_module_really_builds_grants_and_the_mapper_really_reads_them() -> None:
    """Rule 15 would hold vacuously if nothing built an ``Authorization``; two places do, both
    exempt: the factory in ``permissions`` and the persistence mapper (read side).

    ``ela.testing`` was a third exemption and never used it — the fakes name ``Authorization`` as
    a type and coin none — so ADR 0027 withdrew it, and this is where a fake that started coining
    grants would be noticed."""
    factory = (PACKAGE_ROOT / PERMISSIONS_DIR / "authorizations.py").read_text(encoding="utf-8")
    assert f"{AUTHORIZATION_MODEL}(" in factory
    mapper = (PACKAGE_ROOT / AUTHORIZATION_READER).read_text(encoding="utf-8")
    assert f"{AUTHORIZATION_MODEL}(" in mapper
    assert {PERMISSIONS_DIR} == AUTHORIZATION_BUILDERS_EXEMPT
    fakes = (PACKAGE_ROOT / TESTING_DIR / "fakes.py").read_text(encoding="utf-8")
    assert f"{AUTHORIZATION_MODEL}(" not in fakes


def test_the_executor_really_calls_a_tool_and_never_imports_the_tools() -> None:
    """Rule 16 would hold vacuously if the executor called no ``execute``; and the executor
    depends on ``ToolRegistryPort``, never on ``ela.tools`` (ADR 0013 §10): the day a tool imports
    a provider, contract 4 must not break through the executive package."""
    source = (PACKAGE_ROOT / EXECUTOR_MODULE).read_text(encoding="utf-8")
    assert f".{EXECUTE_METHOD}(" in source
    for path in sorted((PACKAGE_ROOT / "executive").rglob("*.py")):
        imported = [name for name, _ in imported_modules(path, PACKAGE_ROOT)]
        assert not any(name.startswith("ela.tools") for name in imported), path.name


def test_the_executor_really_completes_steps_and_the_verifiers_really_read() -> None:
    """Rule 17 would hold vacuously if the executor never called ``complete_step``; rule 18 if
    the verifiers' module did not exist or never opened a file (ADR 0014 §9, §10)."""
    executor = (PACKAGE_ROOT / EXECUTOR_MODULE).read_text(encoding="utf-8")
    assert f".{COMPLETE_STEP_METHOD}(" in executor
    verifiers = PACKAGE_ROOT / VERIFIERS_MODULE
    assert verifiers.is_file()
    source = verifiers.read_text(encoding="utf-8")
    assert "os.open(" in source
    assert "O_RDONLY" in source
    assert "O_NOFOLLOW" in source
    paths = PACKAGE_ROOT / PATHS_MODULE
    assert paths.is_file()
    classification = paths.read_text(encoding="utf-8")
    assert ".resolve()" in classification
    assert ".lstat()" in classification
    assert ".is_symlink()" in classification


def test_the_ports_and_the_store_really_define_respond_and_the_executor_never_calls_it() -> None:
    """Rule 19 would hold vacuously if nothing defined ``respond``; the executor, the one Core
    module that handles requests for approval, must not answer them (ADR 0015 §9)."""
    definers = ("ports.py", "infrastructure/persistence/approval_store.py", "testing/fakes.py")
    for relative in definers:
        source = (PACKAGE_ROOT / relative).read_text(encoding="utf-8")
        assert f"def {RESPOND_METHOD}(" in source, relative
    executor = (PACKAGE_ROOT / EXECUTOR_MODULE).read_text(encoding="utf-8")
    assert f".{RESPOND_METHOD}(" not in executor
    assert "_approvals.add(" in executor and "_results.add(" in executor


def test_the_devices_package_really_derives_availability_and_holds_the_port() -> None:
    """Rules 20 and 21 would hold vacuously if nothing read the field or named the port.

    Both happen inside ``ela.devices``, which the rules exempt: the registry imports the port and
    derives ``availability`` from the heartbeat, and the orchestrator reads the derived field. If
    one day neither did, the rules would be guarding an empty room (ADR 0016 §3, ADR 0017 §9).
    """
    registry = PACKAGE_ROOT / DEVICES_DIR / "registry.py"
    imported = [name for name, _ in imported_modules(registry, PACKAGE_ROOT)]
    assert DEVICE_REGISTRY_PORT in imported
    assert f'"{AVAILABILITY_FIELD}"' in registry.read_text(encoding="utf-8")
    orchestrator = PACKAGE_ROOT / DEVICES_DIR / ORCHESTRATOR_MODULE
    assert f".{AVAILABILITY_FIELD}" in orchestrator.read_text(encoding="utf-8")


def test_the_orchestrator_really_has_no_way_to_reach_the_task_engine() -> None:
    """Rule 22 at the level of the one module it is about (ADR 0017 §6): the orchestrator holds
    ports and the registry, and nothing that could move — or fail — a task."""
    orchestrator = PACKAGE_ROOT / DEVICES_DIR / ORCHESTRATOR_MODULE
    imported = [name for name, _ in imported_modules(orchestrator, PACKAGE_ROOT)]
    assert any(name.startswith("ela.ports") for name in imported)
    assert not any(name.startswith("ela.tasks") for name in imported)
    assert not any(name.startswith("ela.executive") for name in imported)


def test_every_door_of_a_plan_really_opens_it() -> None:
    """Rule 62 would hold vacuously if a door did not call ``engine.plan``: every one does."""
    for door in sorted(PLAN_DOORS):
        text = (PACKAGE_ROOT / door).read_text(encoding="utf-8")
        assert f"engine.{PLAN_METHOD}(" in text, door


def test_the_route_of_the_policies_and_the_executor_really_do_what_rule_66_watches() -> None:
    """Rule 66 would hold vacuously if nothing minted, saved or revoked a policy: the route does
    all three, and the executor saves the grant of a yes, bound from its factory (M13.12)."""
    route = (PACKAGE_ROOT / POLICY_ROUTE).read_text(encoding="utf-8")
    assert f"{POLICY_FACTORY}(" in route
    assert f"authorizations.{GRANT_METHOD}(" in route
    assert f"authorizations.{REVOKE_METHOD}(" in route
    executor = (PACKAGE_ROOT / EXECUTOR_MODULE).read_text(encoding="utf-8")
    assert f"_authorizations.{GRANT_METHOD}(" in executor
    assert f"{APPROVAL_FACTORY}(" in executor


def test_the_terminal_and_the_registry_really_hold_what_rule_74_watches() -> None:
    """Rule 74 would hold vacuously if nobody in ``ela.tools`` named the launcher: the terminal's
    module takes it in its tool's constructor, and the registry hands it over (M13.14, ADR 0068)."""
    for holder in sorted(LAUNCHER_HOLDERS):
        text = (PACKAGE_ROOT / holder).read_text(encoding="utf-8")
        assert f"launcher: {LAUNCHER_PORT}" in text, holder


def test_the_planner_rule_63_reads_is_a_module_with_names() -> None:
    """Rule 63 returns nothing for a module that is not there: it is, and it imports the runner —
    the road by which the orchestrator is one import away, which is why the rule reads names."""
    planner = PACKAGE_ROOT / PLANNER_MODULE
    imported = [name for name, _ in imported_modules(planner, PACKAGE_ROOT)]
    assert any(name.startswith("ela.executive.runner") for name in imported)


def test_the_mutation_that_survived_is_now_reported(tmp_path: Path) -> None:
    """Rule 31 against the exact mutation that passed 3551 tests (ADR 0026 §6).

    ``secrets.compare_digest(presented.strip().encode(), token.encode())`` replaced by ``==`` on
    the same two operands: functionally identical, and no assertion in the suite could see the
    difference, because the difference is how long it takes. Since M12.1 the module compares two
    credentials — the Core's token and a node's secret, as its hash (ADR 0037 §6) — so the
    mutation replaces both: the safe call is gone *and* each is compared, three violations where
    any one alone would be enough.

    Two comparisons and not three since M12.5: the cookie of the companion carries the same
    credential in another envelope, and it is proved by the same helper — so the surface rule 31
    watches did not grow with the bearer.

    **Four since M14.3** (ADR 0060): a guided session presents its token on its own paths, and the
    middleware compares it twice — with the Core's token, which is refused there, and with the
    session's. Both are replaced, and both are reported.
    """
    package = copy_package(tmp_path)
    module = package / SECURITY_MODULE
    source = module.read_text(encoding="utf-8")
    mutated = (
        source.replace(
            "return secrets.compare_digest(credential.encode(), token.encode())",
            "return credential.encode() == token.encode()",
        )
        .replace(
            'secrets.compare_digest(presented_hash.encode(), (secret_hash or "").encode())',
            'presented_hash.encode() == (secret_hash or "").encode()',
        )
        .replace(
            "secrets.compare_digest(presented.encode(), token.encode())",
            "presented.encode() == token.encode()",
        )
        .replace(
            "secrets.compare_digest(presented.encode(), expected.encode())",
            "presented.encode() == expected.encode()",
        )
    )
    assert source.count("secrets.compare_digest(") == 4
    assert "secrets.compare_digest(" not in mutated, "a line rule 31 defends has moved"
    module.write_text(mutated, encoding="utf-8")

    reported = RULES["constant-time-token"](package)

    assert [violation.imported for violation in reported] == [
        "compare_digest(...)",
        "== on the token",
        "== on the token",
        "== on the token",
        "== on the token",
    ]


# --------------------------------------------------------------------------------------
# The two derivations of M17.2, and the alarm when one stops deriving
# --------------------------------------------------------------------------------------


def test_the_page_modules_are_derived_and_there_are_some() -> None:
    """Rule 55 walks what it finds (M17.2 dec. C.1), and what it finds is the surfaces' pages.

    The alarm dec. C asks for: a derivation that answered nothing would make the rule pass for
    ever, green and blind. And two exclusions are asserted because they are the reason the
    derivation has the shape it has — the composer serves nothing, and the middleware is the one
    module that must read the world to say who is calling (rule 47).
    """
    found = {path.name for path in page_modules(PACKAGE_ROOT)}

    assert found, "rule 55 walks no module: it would pass whatever anybody wrote"
    assert {"companion.py", "console.py"} <= found
    assert "security.py" not in found and "pages.py" not in found


def test_a_tree_with_no_page_module_is_what_the_alarm_is_about(tmp_path: Path) -> None:
    """The negative case of the alarm: with the routers gone the derivation is empty and the rule
    is silent — which is exactly the state the assertion above exists to refuse."""
    package = copy_package(tmp_path)
    for path in page_modules(package):
        path.write_text("from ela.api import pages\n", encoding="utf-8")

    assert page_modules(package) == []
    assert RULES["pages-read-the-routes"](package) == []


def test_the_cookie_names_are_derived_from_the_table_of_surfaces() -> None:
    """Rule 47 forbids every cookie the middleware declares, and learns them from it."""
    found = cookie_names(PACKAGE_ROOT)

    assert found == {"ela_companion", "ela_console"}


def test_a_middleware_with_no_surface_is_what_that_alarm_is_about(tmp_path: Path) -> None:
    """With no table there is no cookie to watch, and rule 47 falls back to the header alone."""
    package = copy_package(tmp_path)
    module = package / SECURITY_MODULE
    source = module.read_text(encoding="utf-8")
    module.write_text(source.replace("Surface(", "Anything("), encoding="utf-8")

    assert cookie_names(package) == set()
