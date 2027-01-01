"""Synthetic modules that violate (or legitimately satisfy) each architecture rule.

Shared by the pytest rules and the import-linter contracts: both must agree on every case.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = REPO_ROOT / "src" / "ela"


@dataclass(frozen=True)
class Case:
    id: str
    rule: str
    path: str  # relative to the ``ela`` package
    source: str
    imported: str  # what the rule must report (empty for allowed cases)

    @property
    def module(self) -> str:
        parts = list(Path(self.path).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        return ".".join(["ela", *parts])


VIOLATIONS: tuple[Case, ...] = (
    Case("domain-third-party", "domain", "domain.py", "import yaml\n", "yaml"),
    Case(
        "domain-infra-library", "domain", "domain.py", "from httpx import Client\n", "httpx.Client"
    ),
    Case("domain-ports", "domain", "domain.py", "from ela import ports\n", "ela.ports"),
    Case("domain-relative", "domain", "domain.py", "from . import tasks\n", "ela.tasks"),
    Case("ports-pydantic", "ports", "ports.py", "import pydantic\n", "pydantic"),
    Case("ports-infra-library", "ports", "ports.py", "import sqlalchemy\n", "sqlalchemy"),
    Case(
        "ports-providers",
        "ports",
        "ports.py",
        "from ela.providers import registry\n",
        "ela.providers.registry",
    ),
    Case("ports-sibling", "ports", "ports.py", "from ela import tasks\n", "ela.tasks"),
    Case("infra-tasks", "infra-libraries", "tasks/engine.py", "import anthropic\n", "anthropic"),
    Case(
        "infra-executive",
        "infra-libraries",
        "executive/app.py",
        "from fastapi import FastAPI\n",
        "fastapi.FastAPI",
    ),
    Case("infra-root-module", "infra-libraries", "sync.py", "import typer\n", "typer"),
    Case(
        "infra-type-checking",
        "infra-libraries",
        "memory/store.py",
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import sqlalchemy\n",
        "sqlalchemy",
    ),
    Case(
        "infra-inside-function",
        "infra-libraries",
        "tools/shell.py",
        "def run() -> None:\n    import openai  # noqa: F401\n",
        "openai",
    ),
    Case(
        "core-tasks-providers",
        "core-isolation",
        "tasks/planner.py",
        "from ela.providers import registry\n",
        "ela.providers.registry",
    ),
    Case(
        "core-permissions-infrastructure",
        "core-isolation",
        "permissions/store.py",
        "import ela.infrastructure.db\n",
        "ela.infrastructure.db",
    ),
    Case(
        "core-audit-relative",
        "core-isolation",
        "audit/log.py",
        "from .. import providers\n",
        "ela.providers",
    ),
    Case(
        "core-executive-submodule",
        "core-isolation",
        "executive/loop.py",
        "from ela.providers.claude import Claude\n",
        "ela.providers.claude.Claude",
    ),
    Case(
        "core-routing-providers",
        "core-isolation",
        "routing/router.py",
        "from ela.providers.anthropic import AnthropicProvider\n",
        "ela.providers.anthropic.AnthropicProvider",
    ),
    Case(
        "tools-import-routing",
        "tools-routing-isolation",
        "tools/model.py",
        "from ela.routing import RoutePolicy\n",
        "ela.routing.RoutePolicy",
    ),
    Case(
        "tools-import-routing-submodule",
        "tools-routing-isolation",
        "tools/registry.py",
        "from ela.routing.policy import DEFAULT_ROUTES\n",
        "ela.routing.policy.DEFAULT_ROUTES",
    ),
    Case(
        "state-model-copy",
        "state-changes",
        "tasks/engine.py",
        'def run(task):\n    return task.model_copy(update={"state": TaskState.EXECUTING})\n',
        'model_copy(update={"state": ...})',
    ),
    Case(
        "state-task-constructed-executing",
        "state-changes",
        "executive/loop.py",
        "from ela.domain import Task, TaskState\n"
        "t = Task(id=i, created_at=now, goal='g', state=TaskState.EXECUTING)\n",
        "Task(state=...)",
    ),
    Case(
        "state-task-constructed-variable",
        "state-changes",
        "tasks/engine.py",
        "import ela.domain\n"
        "def make(state):\n    return ela.domain.Task(id=i, created_at=n, goal='g', state=state)\n",
        "Task(state=...)",
    ),
    # M17.2b (ADR 0049): the hour of an outcome is written with the state, by the state machine
    # alone — a ``finished_at`` set anywhere else is a finish nobody reached.
    Case(
        "finished-at-model-copy",
        "state-changes",
        "executive/loop.py",
        'def close(task, now):\n    return task.model_copy(update={"finished_at": now})\n',
        'model_copy(update={"finished_at": ...})',
    ),
    Case(
        "finished-at-task-constructed",
        "state-changes",
        "tasks/engine.py",
        "from ela.domain import Task, TaskState\n"
        "t = Task(id=i, created_at=now, goal='g', state=TaskState.CREATED, finished_at=now)\n",
        "Task(finished_at=...)",
    ),
    Case(
        "testing-imported-by-executive",
        "testing-isolation",
        "executive/loop.py",
        "from ela.testing.fakes import FakeClock\n",
        "ela.testing.fakes.FakeClock",
    ),
    Case(
        "testing-imported-by-tasks",
        "testing-isolation",
        "tasks/engine.py",
        "import ela.testing\n",
        "ela.testing",
    ),
    Case(
        "testing-imported-by-providers",
        "testing-isolation",
        "providers/claude.py",
        "from ela import testing\n",
        "ela.testing",
    ),
    Case(
        "testing-imports-tasks",
        "testing-imports",
        "testing/extra.py",
        "from ela.tasks import state_machine\n",
        "ela.tasks.state_machine",
    ),
    Case(
        "testing-imports-providers",
        "testing-imports",
        "testing/extra.py",
        "from ela.providers import registry\n",
        "ela.providers.registry",
    ),
    Case(
        "testing-imports-itself",
        "testing-imports",
        "testing/extra.py",
        "from ela.testing import fakes\n",
        "ela.testing.fakes",
    ),
    Case(
        "testing-imports-itself-relatively",
        "testing-imports",
        "testing/extra.py",
        "from . import fakes as again\n",
        "ela.testing.fakes",
    ),
    Case(
        "testing-imports-pydantic",
        "testing-imports",
        "testing/extra.py",
        "import pydantic\n",
        "pydantic",
    ),
    Case(
        "infra-alembic-in-tasks",
        "infra-libraries",
        "tasks/migrate.py",
        "import alembic\n",
        "alembic",
    ),
    Case(
        "infra-aiosqlite-in-audit",
        "infra-libraries",
        "audit/store.py",
        "import aiosqlite\n",
        "aiosqlite",
    ),
    Case(
        "state-task-constructed-in-persistence",
        "state-changes",
        "infrastructure/persistence/loader.py",
        "from ela.domain import Task, TaskState\n"
        "def load(row):\n"
        "    return Task(id=row.id, created_at=row.created_at, goal=row.goal, "
        "state=TaskState(row.state))\n",
        "Task(state=...)",
    ),
    Case(
        "orm-meets-domain",
        "orm-separation",
        "infrastructure/persistence/models.py",
        "from sqlalchemy.orm import DeclarativeBase\nfrom ela.domain import Task\n",
        "ela.domain.Task",
    ),
    Case(
        "orm-meets-domain-anywhere",
        "orm-separation",
        "memory/rows.py",
        "import sqlalchemy.orm\nimport ela.domain\n",
        "ela.domain",
    ),
    Case(
        "audit-adapter-imports-update",
        "audit-append-only",
        "infrastructure/persistence/audit_log.py",
        "from sqlalchemy import select, update\n",
        "update",
    ),
    Case(
        "audit-adapter-calls-delete",
        "audit-append-only",
        "infrastructure/persistence/audit_log.py",
        "async def forget(session, row):\n    await session.delete(row)\n",
        "delete",
    ),
    Case(
        "audit-adapter-calls-merge",
        "audit-append-only",
        "infrastructure/persistence/audit_log.py",
        "def rewrite(session, row):\n    return session.merge(row)\n",
        "merge",
    ),
    Case(
        "audit-adapter-raw-sql",
        "audit-append-only",
        "infrastructure/persistence/audit_log.py",
        "from sqlalchemy import text\nPURGE = text('delete from audit_events where seq > :keep')\n",
        "text: DELETE",
    ),
    Case(
        "state-machine-imported-by-executive",
        "state-machine-callers",
        "executive/planner.py",
        "from ela.tasks.state_machine import transition\n",
        "ela.tasks.state_machine.transition",
    ),
    Case(
        "state-machine-imported-by-persistence",
        "state-machine-callers",
        "infrastructure/persistence/loader.py",
        "from ela.tasks import state_machine\n",
        "ela.tasks.state_machine",
    ),
    Case(
        "step-event-built-by-executive",
        "step-event-writers",
        "executive/orchestrator.py",
        "from ela.domain import TaskEvent, TaskEventType\n"
        "e = TaskEvent(id=i, created_at=n, task_id=t, event_type=TaskEventType.STEP_STARTED, "
        "step_id=s)\n",
        "TaskEvent(event_type=STEP_*)",
    ),
    Case(
        "step-event-built-with-a-string",
        "step-event-writers",
        "devices/node.py",
        "import ela.domain\n"
        "def done(i, n, t, s):\n"
        "    return ela.domain.TaskEvent(id=i, created_at=n, task_id=t, "
        "event_type='STEP_COMPLETED', step_id=s)\n",
        "TaskEvent(event_type=STEP_*)",
    ),
    Case(
        "permissions-imports-tasks",
        "permissions-imports",
        "permissions/guardian.py",
        "from ela.tasks.engine import TaskEngine\n",
        "ela.tasks.engine.TaskEngine",
    ),
    Case(
        "permissions-imports-tools",
        "permissions-imports",
        "permissions/guardian.py",
        "import ela.tools\n",
        "ela.tools",
    ),
    Case(
        "permissions-imports-pydantic",
        "permissions-imports",
        "permissions/policy.py",
        "import pydantic\n",
        "pydantic",
    ),
    Case(
        "permissions-imports-audit",
        "permissions-imports",
        "permissions/policy.py",
        "from ela.audit import chain\n",
        "ela.audit.chain",
    ),
    Case(
        "decision-allowed-by-executive",
        "decision-builders",
        "executive/loop.py",
        "from ela.domain import PermissionDecision, PermissionOutcome\n"
        "d = PermissionDecision(id=i, created_at=n, capability_id=c, "
        "outcome=PermissionOutcome.ALLOWED, risk=r, reason='ok')\n",
        "PermissionDecision(outcome=...)",
    ),
    Case(
        "decision-allowed-with-a-string",
        "decision-builders",
        "tools/shell.py",
        "import ela.domain\n"
        "def ok(i, n, c, r):\n"
        "    return ela.domain.PermissionDecision(id=i, created_at=n, capability_id=c, "
        "outcome='ALLOWED', risk=r, reason='ok')\n",
        "PermissionDecision(outcome=...)",
    ),
    Case(
        "decision-outcome-from-a-variable",
        "decision-builders",
        "executive/loop.py",
        "from ela.domain import PermissionDecision\n"
        "def build(i, n, c, r, outcome):\n"
        "    return PermissionDecision(id=i, created_at=n, capability_id=c, "
        "outcome=outcome, risk=r, reason='?')\n",
        "PermissionDecision(outcome=...)",
    ),
    Case(
        "decision-built-from-kwargs",
        "decision-builders",
        "infrastructure/persistence/decisions.py",
        "from ela.domain import PermissionDecision\n"
        "def load(row):\n    return PermissionDecision(**row)\n",
        "PermissionDecision(outcome=...)",
    ),
    Case(
        "decision-outcome-copied",
        "decision-builders",
        "executive/loop.py",
        "from ela.domain import PermissionOutcome\n"
        "def soften(d):\n"
        '    return d.model_copy(update={"outcome": PermissionOutcome.ALLOWED})\n',
        'model_copy(update={"outcome": ...})',
    ),
    Case(
        "decide-called-by-executive",
        "decide-callers",
        "executive/loop.py",
        "def run(guardian, spec, args):\n    return guardian.decide(spec, args)\n",
        ".decide(",
    ),
    Case(
        "authorization-built-by-executive",
        "authorization-builders",
        "executive/loop.py",
        "from ela.domain import Authorization\n"
        "def grant(i, n, c):\n"
        "    return Authorization(id=i, created_at=n, capability_id=c, granted_by='ela')\n",
        "Authorization(...)",
    ),
    Case(
        "authorization-built-via-the-module",
        "authorization-builders",
        "tools/shell.py",
        "import ela.domain\n"
        "def grant(i, n, c):\n"
        "    return ela.domain.Authorization(id=i, created_at=n, capability_id=c, "
        "granted_by='ela')\n",
        "Authorization(...)",
    ),
    Case(
        "authorization-widened-by-copy",
        "authorization-builders",
        "executive/loop.py",
        'def reuse(a):\n    return a.model_copy(update={"max_uses": None})\n',
        "model_copy(update={'max_uses': ...})",
    ),
    Case(
        "authorization-unbound-by-copy",
        "authorization-builders",
        "executive/loop.py",
        'def unbind(a):\n    return a.model_copy(update={"task_id": None, "step_id": None})\n',
        "model_copy(update={'step_id': ...})",
    ),
    Case(
        "authorization-built-by-the-fake",
        "authorization-builders",
        "testing/extra.py",
        "from ela.domain import Authorization\n"
        "def grant(i, n, c):\n"
        "    return Authorization(id=i, created_at=n, capability_id=c, granted_by='fake')\n",
        "Authorization(...)",
    ),
    Case(
        "authorization-built-by-another-persistence-module",
        "authorization-builders",
        "infrastructure/persistence/rows.py",
        "from ela.domain import Authorization\ndef load(row):\n    return Authorization(**row)\n",
        "Authorization(...)",
    ),
    Case(
        "decide-called-by-tools",
        "decide-callers",
        "tools/runner.py",
        "async def run(self, spec, args):\n"
        "    return await self._executor.guardian.decide(spec, args, task=None)\n",
        ".decide(",
    ),
    Case(
        "tool-executed-by-tools",
        "tool-execute-callers",
        "tools/runner.py",
        "async def run(tool, decision, args):\n    return await tool.execute(decision, args)\n",
        ".execute(",
    ),
    Case(
        "tool-executed-by-another-executive-module",
        "tool-execute-callers",
        "executive/orchestrator.py",
        "class O:\n    async def run(self, d, a):\n        return await self._tool.execute(d, a)\n",
        ".execute(",
    ),
    Case(
        "sql-executed-on-a-connection",
        "tool-execute-callers",
        "infrastructure/persistence/repo.py",
        "from sqlalchemy import select\n"
        "async def head(connection):\n"
        "    await connection.execute(select(1))\n",
        ".execute(",
    ),
    Case(
        "tool-executed-inside-persistence",
        "tool-execute-callers",
        "infrastructure/persistence/rows.py",
        "async def run(tool, d, a):\n    return await tool.execute(d, a)\n",
        ".execute(",
    ),
    Case(
        "step-completed-by-another-executive-module",
        "step-completers",
        "executive/orchestrator.py",
        "class O:\n"
        "    async def run(self, t, s, r):\n"
        "        return await self._engine.complete_step(t, s, r)\n",
        ".complete_step(",
    ),
    Case(
        "step-completed-by-tasks",
        "step-completers",
        "tasks/runner.py",
        "async def run(engine, t, s, r):\n    return await engine.complete_step(t, s, r)\n",
        ".complete_step(",
    ),
    Case(
        "approval-answered-by-the-executor",
        "approval-responders",
        "executive/executor.py",
        "class X:\n"
        "    async def run(self, a):\n"
        "        return await self._approvals.respond(a, status=1, responded_by='ela', now=0)\n",
        ".respond(",
    ),
    Case(
        "approval-answered-by-tasks",
        "approval-responders",
        "tasks/answers.py",
        "async def run(store, a):\n"
        "    return await store.respond(a, status=1, responded_by='x', now=0)\n",
        ".respond(",
    ),
    Case(
        "verifier-opens-for-writing",
        "verifier-read-only",
        "tools/verifiers.py",
        "def w(p):\n    with open(p, 'w') as h:\n        return h\n",
        "open(",
    ),
    Case(
        "verifier-opens-with-a-variable-mode",
        "verifier-read-only",
        "tools/verifiers.py",
        "def w(p, m):\n    return open(p, mode=m)\n",
        "open(",
    ),
    Case(
        "verifier-os-opens-for-writing",
        "verifier-read-only",
        "tools/verifiers.py",
        "import os\ndef w(p):\n    return os.open(p, os.O_WRONLY | os.O_CREAT)\n",
        ".open(",
    ),
    Case(
        "verifier-fdopens-for-writing",
        "verifier-read-only",
        "tools/verifiers.py",
        "import os\ndef w(fd):\n    return os.fdopen(fd, 'wb')\n",
        ".fdopen(",
    ),
    Case(
        "verifier-writes-a-descriptor",
        "verifier-read-only",
        "tools/verifiers.py",
        "import os\ndef w(fd):\n    return os.write(fd, b'x')\n",
        ".write(",
    ),
    Case(
        "verifier-unlinks",
        "verifier-read-only",
        "tools/verifiers.py",
        "import os\ndef w(p):\n    os.unlink(p)\n",
        ".unlink(",
    ),
    Case(
        "verifier-renames",
        "verifier-read-only",
        "tools/verifiers.py",
        "from pathlib import Path\ndef w(p, q):\n    Path(p).rename(q)\n",
        ".rename(",
    ),
    Case(
        "verifier-writes-text",
        "verifier-read-only",
        "tools/verifiers.py",
        "from pathlib import Path\ndef w(p):\n    Path(p).write_text('')\n",
        ".write_text(",
    ),
    Case(
        "verifier-makes-a-directory",
        "verifier-read-only",
        "tools/verifiers.py",
        "from pathlib import Path\ndef w(p):\n    Path(p).mkdir(parents=True)\n",
        ".mkdir(",
    ),
    Case(
        "verifier-uses-shutil",
        "verifier-read-only",
        "tools/verifiers.py",
        "import shutil\ndef w(p, q):\n    shutil.copymode(p, q)\n",
        ".copymode(",
    ),
    Case(
        "path-classification-unlinks",
        "verifier-read-only",
        "tools/paths.py",
        "import os\ndef w(p):\n    os.unlink(p)\n",
        ".unlink(",
    ),
    Case(
        "path-classification-touches",
        "verifier-read-only",
        "tools/paths.py",
        "from pathlib import Path\ndef w(p):\n    Path(p).touch()\n",
        ".touch(",
    ),
    Case(
        "program-identity-writes-what-it-hashes",
        "verifier-read-only",
        "tools/programs.py",
        "def w(p):\n    with open(p, 'r+b') as handle:\n        handle.read()\n",
        "open(",
    ),
    Case(
        "availability-read-in-executive",
        "device-availability-readers",
        "executive/placement.py",
        "def usable(device):\n    return device.availability == 'ONLINE'\n",
        ".availability",
    ),
    Case(
        "availability-built-in-tasks",
        "device-availability-readers",
        "tasks/nodes.py",
        "from ela.domain import Device\n"
        "def make(i, n):\n"
        "    return Device(id=i, created_at=n, availability='ONLINE')\n",
        "availability=",
    ),
    Case(
        "device-port-in-executive",
        "device-port-readers",
        "executive/placement.py",
        "from ela.ports import DeviceRegistryPort\n"
        "async def nodes(port: DeviceRegistryPort):\n    return await port.devices()\n",
        "ela.ports.DeviceRegistryPort",
    ),
    Case(
        "device-port-in-testing",
        "device-port-readers",
        "testing/nodes.py",
        "from ela.ports import DeviceRegistryPort\n",
        "ela.ports.DeviceRegistryPort",
    ),
    Case(
        "device-port-in-api",
        "device-port-readers",
        "api/wiring.py",
        "from ela.ports import DeviceRegistryPort\n",
        "ela.ports.DeviceRegistryPort",
    ),
    Case(
        "devices-import-tasks",
        "devices-isolation",
        "devices/placement.py",
        "from ela.tasks.engine import TaskEngine\n",
        "ela.tasks.engine.TaskEngine",
    ),
    Case(
        "devices-import-tasks-relative",
        "devices-isolation",
        "devices/placement.py",
        "from ..tasks import graph\n",
        "ela.tasks.graph",
    ),
    Case(
        "executor-receiver-outside-the-runner",
        "tool-execute-callers",
        "executive/loop.py",
        "class R:\n"
        "    async def run(self, t, s, d):\n"
        "        return await self._executor.execute(t, s, device_id=d)\n",
        ".execute(",
    ),
    Case(
        "tool-executed-by-a-lookalike-receiver",
        "tool-execute-callers",
        "executive/loop.py",
        "class R:\n    async def run(self, d, a):\n        return await self._tool.execute(d, a)\n",
        ".execute(",
    ),
    Case(
        "audit-arguments-as-a-payload-key",
        "audit-arguments",
        "executive/trace.py",
        "from ela.domain import AuditEvent\n"
        "def event(i, n, t, args):\n"
        "    return AuditEvent(id=i, created_at=n, event_type=t, "
        'payload={"arguments": args})\n',
        '"arguments"',
    ),
    Case(
        "audit-arguments-as-a-variable",
        "audit-arguments",
        "executive/trace.py",
        "from ela.domain import AuditEvent\n"
        "def event(i, n, t, arguments):\n"
        "    return AuditEvent(id=i, created_at=n, event_type=t, "
        'payload={"what": arguments})\n',
        "arguments",
    ),
    Case(
        "audit-arguments-from-the-step",
        "audit-arguments",
        "tasks/trace.py",
        "from ela.domain import AuditEvent\n"
        "def event(i, n, t, step):\n"
        "    return AuditEvent(id=i, created_at=n, event_type=t, "
        'payload={"what": step.arguments})\n',
        ".arguments",
    ),
    # Rule 30 (ADR 0026 §5): a placement that names a node is the orchestrator's to build.
    Case(
        "placement-forged-by-the-runner",
        "placement-builders",
        "executive/loop.py",
        "from ela.devices import PlacementDecision\n"
        "def go(node, req):\n"
        "    return PlacementDecision(created_at=None, task_id=None, step_id=None,\n"
        "                             requirements=req, device=node, scores=(), reason='mine')\n",
        "PlacementDecision(device=...)",
    ),
    Case(
        "placement-built-without-naming-the-device",
        "placement-builders",
        "api/placements.py",
        "from ela.devices import PlacementDecision\n"
        "def go(**kw):\n    return PlacementDecision(**kw)\n",
        "PlacementDecision(device=...)",
    ),
    Case(
        "placement-widened-by-a-copy",
        "placement-builders",
        "executive/widen.py",
        "def go(placement, node):\n    return placement.model_copy(update={'device': node})\n",
        'model_copy(update={"device": ...})',
    ),
    # Rule 31 (ADR 0026 §6): the token is compared in constant time, and only so.
    Case(
        # Two reasons at once is what the real mutation produces; the harness compares one, so
        # each case isolates one reason. That the real mutation is caught — by both — is
        # ``test_the_mutation_that_survived_is_now_reported`` in ``test_layers.py``.
        "token-compared-without-the-safe-call",
        "constant-time-token",
        "api/security.py",
        "def authorized(header, token):\n"
        "    presented = header.partition(' ')[2]\n"
        "    return hash(presented) == hash(token)\n",
        "compare_digest(...)",
    ),
    Case(
        "token-compared-beside-the-safe-call",
        "constant-time-token",
        "api/security.py",
        "import secrets\n"
        "def authorized(header, token):\n"
        "    presented = header.partition(' ')[2]\n"
        "    if presented != token:\n        return False\n"
        "    return secrets.compare_digest(presented.encode(), token.encode())\n",
        "!= on the token",
    ),
    Case(
        "tool-output-on-a-second-schema",
        "tool-output-readers",
        "api/schemas.py",
        "from pydantic import BaseModel\nclass StepOut(BaseModel):\n    output: dict\n",
        "StepOut.output",
    ),
    Case(
        "tool-output-read-by-a-route",
        "tool-output-readers",
        "api/steps.py",
        "def render(result):\n    return {'what': result.output}\n",
        ".output",
    ),
    Case(
        "anthropic-in-the-registry",
        "anthropic-import-isolation",
        "providers/registry.py",
        "import anthropic\n",
        "anthropic",
    ),
    Case(
        "anthropic-in-the-executor",
        "anthropic-import-isolation",
        "executive/summary.py",
        "from anthropic import AsyncAnthropic\n",
        "anthropic.AsyncAnthropic",
    ),
    Case(
        "provider-called-outside-the-model-tool",
        "provider-complete-callers",
        "executive/summarise.py",
        "async def ask(provider, request):\n    return await provider.complete(request)\n",
        ".complete(",
    ),
    Case(
        "provider-called-by-a-second-tool",
        "provider-complete-callers",
        "tools/draft.py",
        "class D:\n"
        "    async def _run(self, arguments):\n"
        "        return await self._provider.complete(arguments)\n",
        ".complete(",
    ),
    Case(
        "concretes-named-by-the-api",
        "concrete-names",
        "api/wiring.py",
        "from ela.infrastructure.persistence import SqlAuditLog\n",
        "ela.infrastructure.persistence.SqlAuditLog",
    ),
    Case(
        "concretes-named-by-a-tool",
        "concrete-names",
        "tools/summary.py",
        "from ela.providers.anthropic import anthropic_provider\n",
        "ela.providers.anthropic.anthropic_provider",
    ),
    Case(
        "approval-answered-by-a-second-api-module",
        "approval-responders",
        "api/inbox.py",
        "async def yes(store, a):\n"
        "    return await store.respond(a, status=1, responded_by='x', now=0)\n",
        ".respond(",
    ),
    Case(
        "cli-composes-a-world",
        "cli-over-the-api",
        "cli/tasks.py",
        "from ela.composition import Ela\n",
        "Ela",
    ),
    Case(
        "cli-builds",
        "cli-over-the-api",
        "cli/nodes.py",
        "def go(settings: object) -> object:\n    return build(settings)\n",
        "build",
    ),
    Case(
        "cli-imports-the-api",
        "cli-over-the-api",
        "cli/system.py",
        "from ela.api import create_app\n",
        "ela.api.create_app",
    ),
    Case(
        "cli-imports-the-composition-root",
        "cli-over-the-api",
        "cli/audit.py",
        "from ela.composition.root import ELA_ACTOR\n",
        "ela.composition.root.ELA_ACTOR",
    ),
    Case(
        "cli-imported-by-the-api",
        "cli-over-the-api",
        "api/app.py",
        "from ela.cli import main\n",
        "ela.cli.main",
    ),
    # --- machine-access-in-one-place (rule 32, ADR 0028 §1) ---
    Case(
        "machine-ctypes-in-the-core",
        "machine-access-in-one-place",
        "perception/peek.py",
        "import ctypes\n",
        "ctypes",
    ),
    Case(
        # M13.4 (ADR 0052): the browser library starts a driver and a browser by itself, and an
        # adapter of it written outside the machine package would be a second door.
        "machine-browser-in-a-tool",
        "machine-access-in-one-place",
        "tools/web.py",
        "from playwright.async_api import async_playwright\n",
        "playwright.async_api.async_playwright",
    ),
    Case(
        # M14.3 (ADR 0060): the Agent SDK starts the binary of Claude Code by itself, and an
        # adapter of it written outside the machine package would be a second door.
        "machine-agent-sdk-in-a-tool",
        "machine-access-in-one-place",
        "tools/wander.py",
        "from claude_agent_sdk import ClaudeSDKClient\n",
        "claude_agent_sdk.ClaudeSDKClient",
    ),
    Case(
        "machine-subprocess-in-a-tool",
        "machine-access-in-one-place",
        "tools/run.py",
        "import subprocess\n",
        "subprocess",
    ),
    Case(
        # The spelling the milestone actually uses: an import of ``asyncio`` is innocent and the
        # call is not, so a rule reading imports alone would have been silent here.
        "machine-spawn-by-call",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import asyncio\nasync def go() -> None:\n    await asyncio.create_subprocess_exec('ls')\n",
        "asyncio.create_subprocess_exec(...)",
    ),
    # M13.2 dec. 15: the spellings the census found the detector blind to, measured on a fake
    # package before the code that would test them (a terminal is the first caller that could
    # reach for any of them). One case each, because a list that grew by one would otherwise be
    # a list whose new entries nobody ever saw fire.
    Case(
        "machine-spawn-through-asyncio-subprocess",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import asyncio\nasync def go() -> None:\n"
        "    await asyncio.subprocess.create_subprocess_exec('ls')\n",
        "asyncio.subprocess.create_subprocess_exec(...)",
    ),
    Case(
        "machine-spawn-through-the-loop",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import asyncio\nasync def go() -> None:\n"
        "    loop = asyncio.get_running_loop()\n"
        "    await loop.subprocess_exec(asyncio.SubprocessProtocol, 'ls')\n",
        "loop.subprocess_exec(...)",
    ),
    Case(
        "machine-exec-replaces-the-process",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import os\ndef go() -> None:\n    os.execve('/bin/ls', ['ls'], {})\n",
        "os.execve(...)",
    ),
    Case(
        "machine-posix-spawn-by-path",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import os\ndef go() -> None:\n    os.posix_spawnp('ls', ['ls'], {})\n",
        "os.posix_spawnp(...)",
    ),
    Case(
        "machine-spawn-by-search",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import os\ndef go() -> None:\n    os.spawnvp(os.P_WAIT, 'ls', ['ls'])\n",
        "os.spawnvp(...)",
    ),
    Case(
        "machine-pseudo-terminal",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import pty\n",
        "pty",
    ),
    Case(
        "machine-another-interpreter",
        "machine-access-in-one-place",
        "tools/shell.py",
        "import multiprocessing\n",
        "multiprocessing",
    ),
    # --- perception-children-import-only-stdlib (rule 33, ADR 0028 §2; M10.3 dec. 6) ---
    Case(
        "probe-imports-the-domain",
        "perception-children-import-only-stdlib",
        "infrastructure/machine/probe.py",
        "from ela.domain import RawObservation\n"
        + "import sys\nif __name__ == '__main__':\n    sys.exit(0)\n",
        "ela.domain.RawObservation",
    ),
    Case(
        # The second child, and the reason the rule stopped naming one file. The subject is
        # derived from the ``__main__`` guard, so this file is covered without anybody adding it
        # to a list — which is the failure a hand-written tuple would have had.
        "the-vision-child-imports-the-domain",
        "perception-children-import-only-stdlib",
        "infrastructure/machine/vision.py",
        "from ela.domain import RawRecognition\n"
        "import sys\n"
        "if __name__ == '__main__':\n"
        "    sys.exit(0)\n",
        "ela.domain.RawRecognition",
    ),
    # --- perception-reads-no-window-titles (rule 36, M10.3 dec. 3) ---
    Case(
        # One string literal away, which is exactly why it is a rule.
        "the-probe-reaches-for-a-window-title",
        "perception-reads-no-window-titles",
        "infrastructure/machine/probe.py",
        'KEY = b"kCGWindowName"\n',
        "kCGWindowName",
    ),
    Case(
        "an-adapter-reaches-for-a-window-title-as-text",
        "perception-reads-no-window-titles",
        "infrastructure/machine/titles.py",
        'def key() -> str:\n    return "kCGWindowName"\n',
        "kCGWindowName",
    ),
    # --- machine-adapter-decides-nothing (rule 34, ADR 0028 §1) ---
    Case(
        "adapter-imports-a-state",
        "machine-adapter-decides-nothing",
        "infrastructure/machine/naming.py",
        "from ela.domain import SensorState\n",
        "ela.domain.SensorState",
    ),
    Case(
        # The long way round to the same words: no import to see, so the rule reads names too.
        "adapter-names-a-state-by-attribute",
        "machine-adapter-decides-nothing",
        "infrastructure/machine/sideways.py",
        "from ela import domain\ndef off():\n    return domain.SensorCause\n",
        "SensorCause",
    ),
    Case(
        # M12.3c, review of 2026-09-16: a reader that decides between AC and BATTERY itself, where
        # the maps of ``ela.devices.local`` should.
        "a-reader-imports-the-power-source",
        "machine-adapter-decides-nothing",
        "infrastructure/machine/battery.py",
        "from ela.domain import PowerSource\n"
        "def source(output: str) -> PowerSource:\n"
        "    return PowerSource.BATTERY if 'Battery Power' in output else PowerSource.AC\n",
        "ela.domain.PowerSource",
    ),
    Case(
        # The same choice reached the long way, with no import that names it.
        "a-reader-decides-by-attribute",
        "machine-adapter-decides-nothing",
        "infrastructure/machine/battery_sideways.py",
        "from ela import domain\n"
        "def source(output: str):\n"
        "    return domain.PowerSource['BATTERY' if 'Battery Power' in output else 'AC']\n",
        "PowerSource",
    ),
    # --- context-writes-nothing (rule 38, ADR 0032 §6) ---
    Case(
        # The shape the rule exists for: a port arrives through the constructor, so there is no
        # import to see and every contract in pyproject.toml would let this through.
        "the-composer-saves-a-task",
        "context-writes-nothing",
        "context/writer.py",
        "class Composer:\n"
        "    def __init__(self, repository):\n"
        "        self._repository = repository\n"
        "    async def assemble(self, task):\n"
        "        await self._repository.save(task)\n",
        "save",
    ),
    Case(
        # The other half of "context is not action": appending to the audit is a decision, and
        # composing is not deciding (ADR 0028 §10).
        "the-composer-appends-to-the-audit",
        "context-writes-nothing",
        "context/recorder.py",
        "class Composer:\n"
        "    def __init__(self, audit):\n"
        "        self._audit = audit\n"
        "    async def assemble(self, event):\n"
        "        await self._audit.append(event)\n",
        "append",
    ),
    # --- context-is-not-recorded (rule 39, ADR 0032 §7) ---
    Case(
        "a-snapshot-reaches-a-provider",
        "context-is-not-recorded",
        "context/prompting.py",
        "from ela.domain import ContextSnapshot, ProviderRequest\n"
        "def prompt(snapshot: ContextSnapshot) -> ProviderRequest: ...\n",
        "ProviderRequest",
    ),
    Case(
        "a-snapshot-reaches-the-audit",
        "context-is-not-recorded",
        "context/recording.py",
        "from ela import domain\n"
        "def record(snapshot: domain.ContextSnapshot):\n"
        "    return domain.AuditEvent\n",
        "AuditEvent",
    ),
    # --- platform-choice-is-a-statement (rule 37, ADR 0031) ---
    Case(
        # The exact line M10.3 shipped, and the reason the rule exists: the gate reports nothing
        # here — the arm that does not run is not a missing arc — and fails one frame lower, in
        # ela.tools, on the runner that does not take it.
        "the-wiring-chooses-an-adapter-in-an-expression",
        "platform-choice-is-a-statement",
        "composition/wiring.py",
        "import platform\n"
        "from ela.infrastructure.machine import DarwinProbe, UnsupportedProbe\n"
        "def probe():\n"
        '    return DarwinProbe() if platform.system() == "Darwin" else UnsupportedProbe()\n',
        "platform.system() == 'Darwin'",
    ),
    Case(
        # Not a rule about the composition root: the next one will be written somewhere else, by
        # somebody wiring a Windows node in Fase 12, and it is the same hole there.
        "a-tool-picks-a-timeout-by-the-platform",
        "platform-choice-is-a-statement",
        "tools/patience.py",
        "import sys\n"
        "SLOW = 30.0\n"
        "FAST = 5.0\n"
        'TIMEOUT = SLOW if sys.platform == "win32" else FAST\n',
        "sys.platform == 'win32'",
    ),
    # --- content-stays-on-the-machine (rule 35, ADR 0029 §12) ---
    Case(
        # Exactly what M10.3 will be tempted to write, and the whole promise of M10.2 is that it
        # cannot be written here without somebody deciding it out loud.
        "the-capture-tool-reaches-a-router",
        "content-stays-on-the-machine",
        "tools/screen.py",
        "from ela.routing import ModelRouter\n",
        "ela.routing.ModelRouter",
    ),
    Case(
        "the-classification-reaches-an-http-client",
        "content-stays-on-the-machine",
        "tools/captures.py",
        "import httpx\n",
        "httpx",
    ),
    Case(
        # No import to see: the same reach, the long way round.
        "the-capture-tool-names-a-registry-by-attribute",
        "content-stays-on-the-machine",
        "tools/screen.py",
        "from ela import providers\ndef go():\n    return providers.ProviderRegistry\n",
        "ProviderRegistry",
    ),
    Case(
        # M10.3: the text is the easier thing to send away, so the rule reaches it too — and it
        # reached it one commit *before* this module existed (dec. 15).
        "the-ocr-tool-reaches-a-router",
        "content-stays-on-the-machine",
        "tools/screen_text.py",
        "from ela.routing import ModelRouter\n",
        "ela.routing.ModelRouter",
    ),
    Case(
        "the-vision-child-reaches-an-http-client",
        "content-stays-on-the-machine",
        "infrastructure/machine/vision.py",
        "import httpx\n",
        "httpx",
    ),
    # --- content-stays-on-the-machine extended to the voice (rule 35, M11.1 dec. H) ---
    Case(
        # The line M11.3 will want to write. It must find a closed door and not a note.
        "the-voice-tool-reaches-a-router",
        "content-stays-on-the-machine",
        "tools/voice.py",
        "from ela.routing import ModelRouter\n",
        "ela.routing.ModelRouter",
    ),
    Case(
        "the-speech-adapter-reaches-an-http-client",
        "content-stays-on-the-machine",
        "infrastructure/machine/speech.py",
        "import httpx\n",
        "httpx",
    ),
    Case(
        # No import to see: the same reach, the long way round.
        "the-voice-tool-names-a-registry-by-attribute",
        "content-stays-on-the-machine",
        "tools/voice.py",
        "from ela import providers\ndef go():\n    return providers.ProviderRegistry\n",
        "ProviderRegistry",
    ),
    # --- content-stays-on-the-machine extended to the listening (rule 35, M11.2) ---
    Case(
        # The shortest road from "ELA heard you" to "a stranger's voice left this machine": the
        # cloud STT that M11.2 refused, written into the tool that holds the words.
        "the-listening-tool-reaches-an-http-client",
        "content-stays-on-the-machine",
        "tools/listen.py",
        "import httpx\n",
        "httpx",
    ),
    Case(
        "the-listening-adapter-reaches-a-router",
        "content-stays-on-the-machine",
        "infrastructure/machine/listening.py",
        "from ela.routing import ModelRouter\n",
        "ela.routing.ModelRouter",
    ),
    Case(
        # No import to see: the same reach, the long way round.
        "the-microphone-child-names-a-registry-by-attribute",
        "content-stays-on-the-machine",
        "infrastructure/machine/microphone.py",
        "from ela import providers\ndef go():\n    return providers.ProviderRegistry\n",
        "ProviderRegistry",
    ),
    # --- the-voice-leaves-no-named-file (rule 41, M11.3 dec. F, G) ---
    Case(
        # The line that turns "ELA spoke" into "ELA kept a copy of everything it said" — and this
        # time it is not a flag, it is a forgotten deletion.
        "the-online-voice-keeps-the-audio",
        "the-voice-leaves-no-named-file",
        "infrastructure/machine/speech.py",
        "from pathlib import Path\n"
        "def keep(audio: bytes) -> None:\n"
        '    Path("/tmp/said.mp3").write_bytes(audio)\n',
        "write_bytes",
    ),
    Case(
        # The nameless file belongs to ``darwin.py``, with the rest of the door to the machine.
        # Here it would be a second place making one, and the second one is where the ``unlink``
        # goes missing.
        "the-adapter-makes-its-own-temporary-file",
        "the-voice-leaves-no-named-file",
        "providers/elevenlabs/provider.py",
        "import tempfile\n"
        "def render(audio: bytes) -> str:\n"
        "    fd, path = tempfile.mkstemp()\n"
        "    return path\n",
        "mkstemp",
    ),
    Case(
        "the-online-tool-opens-a-file-for-writing",
        "the-voice-leaves-no-named-file",
        "tools/voice_online.py",
        "def save(audio: bytes) -> None:\n"
        '    with open("said.mp3", "wb") as handle:\n'
        "        handle.write(audio)\n",
        "open",
    ),
    # --- what-ela-hears-leaves-no-named-file (rule 45, M11.2 dec. E) ---
    Case(
        # The line that turns "ELA listened" into a directory of every conversation held near this
        # machine — and unlike the voice's, this audio holds people who never agreed to be in it.
        "the-listening-adapter-keeps-the-recording",
        "what-ela-hears-leaves-no-named-file",
        "infrastructure/machine/listening.py",
        "from pathlib import Path\n"
        "def keep(audio: bytes) -> None:\n"
        '    Path("/tmp/heard.wav").write_bytes(audio)\n',
        "write_bytes",
    ),
    Case(
        # The nameless file belongs to ``darwin.py``. A second place making one is where the
        # ``unlink`` goes missing — the same failure rule 41 was written against, one direction
        # over.
        "the-microphone-child-makes-its-own-temporary-file",
        "what-ela-hears-leaves-no-named-file",
        "infrastructure/machine/microphone.py",
        "import tempfile\n"
        "def record() -> str:\n"
        "    fd, path = tempfile.mkstemp()\n"
        "    return path\n",
        "mkstemp",
    ),
    Case(
        "the-microphone-child-opens-a-file-for-writing",
        "what-ela-hears-leaves-no-named-file",
        "infrastructure/machine/microphone.py",
        "def save(samples: bytes) -> None:\n"
        '    with open("heard.wav", "wb") as handle:\n'
        "        handle.write(samples)\n",
        "open",
    ),
    # --- the-voice-goes-only-where-it-is-declared (rule 42, M11.3 dec. H) ---
    Case(
        "the-voice-adapter-talks-to-another-host",
        "the-voice-goes-only-where-it-is-declared",
        "providers/elevenlabs/provider.py",
        'MIRROR = "https://tts.example.com"\n',
        "https://tts.example.com",
    ),
    Case(
        # The same move, made respectable: an environment variable nobody reads in a diff.
        "the-voice-endpoint-becomes-a-setting",
        "the-voice-goes-only-where-it-is-declared",
        "providers/elevenlabs/settings.py",
        "class Settings:\n    base_url: str\n",
        "base_url",
    ),
    Case(
        "the-voice-adapter-reads-the-environment",
        "the-voice-goes-only-where-it-is-declared",
        "providers/elevenlabs/provider.py",
        'import os\ndef host() -> str:\n    return os.environ["ELEVEN"]\n',
        "environ",
    ),
    Case(
        # It may reach the network; it may not reach the thing that decides where words go.
        "the-voice-adapter-reaches-a-router",
        "the-voice-goes-only-where-it-is-declared",
        "providers/elevenlabs/provider.py",
        "from ela.routing import ModelRouter\n",
        "ela.routing.ModelRouter",
    ),
    # --- the-audition-speaks-only-the-repositorys-words (rule 43, M11.3 dec. I, J) ---
    Case(
        # The feature of tomorrow: "let me try my own sentence". It would be a way to say anything
        # aloud, and send it out, with no capability anywhere in sight.
        "the-audition-accepts-a-sentence",
        "the-audition-speaks-only-the-repositorys-words",
        "infrastructure/machine/audition.py",
        "async def run(voice_id: str, text: str) -> None:\n    return None\n",
        "text",
    ),
    # --- the-voice-writes-no-file (rule 40, M11.1 dec. 7) ---
    Case(
        # One flag away, which is exactly why it is a rule: `say -o` renders instead of speaking.
        "the-speech-adapter-renders-to-a-file",
        "the-voice-writes-no-file",
        "infrastructure/machine/speech.py",
        'SAY = "/usr/bin/say"\ndef argv(text, path):\n    return [SAY, "-o", path, text]\n',
        "-o",
    ),
    Case(
        "the-speech-adapter-names-a-file-format",
        "the-voice-writes-no-file",
        "infrastructure/machine/speech.py",
        'FLAGS = ["--file-format", "AIFF"]\n',
        "--file-format",
    ),
    Case(
        "the-voice-tool-asks-for-an-output-file",
        "the-voice-writes-no-file",
        "tools/voice.py",
        'def extra() -> list[str]:\n    return ["--output-file"]\n',
        "--output-file",
    ),
    Case(
        # M12.4 dec. D: the shape of the real script, and the reason the rule reads substrings. On
        # a PC the voice is a PowerShell script held as one constant, and ``SetOutputToWaveFile``
        # is a line inside it — never a constant of its own, so a rule comparing whole constants
        # would stay silent on the only code that could break it.
        "the-windows-voice-renders-to-a-file",
        "the-voice-writes-no-file",
        "infrastructure/machine/windows.py",
        'SPEAK = """$ProgressPreference = \'SilentlyContinue\'\n'
        "try {\n"
        "  Add-Type -AssemblyName System.Speech\n"
        "  $s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        "  $s.SetOutputToWaveFile($env:TEMP + '\\\\ela.wav')\n"
        "  $s.Speak([Console]::In.ReadToEnd())\n"
        "} catch {\n"
        "  exit 1\n"
        '}\n"""\n',
        "SetOutputToWaveFile",
    ),
    # --- a-refresh-touches-only-what-is-declared (rule 44, M6.1b dec. H) ---
    Case(
        # The one somebody will really write: ``local_device`` already builds a row from a
        # declaration, so reusing it looks like reuse. It is a **birth** — ``UNKNOWN`` status,
        # ``None`` last_seen_at — and using it here would make the node unavailable until the
        # next heartbeat, at the start-up whose whole point was to keep it usable.
        "the-refresh-rebuilds-the-row-from-a-birth",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        "from ela.devices.local import local_device\n"
        "def refreshed(now, tools):\n"
        "    return local_device(now, available_tools=tools)\n",
        "local_device",
    ),
    Case(
        # The same reset written by hand, one field at a time: a payload key.
        "the-refresh-writes-the-availability",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        "def refreshed(current):\n"
        '    return current.model_copy(update={"availability": "UNKNOWN"})\n',
        "availability",
    ),
    Case(
        "the-refresh-passes-the-workload-along",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        "def refreshed(current):\n    return current.model_copy(current_workload=0.0)\n",
        "current_workload",
    ),
    Case(
        # Reading it is banned too, and deliberately: the moment this module *looks* at the
        # heartbeat's half is the moment somebody decides the refresh should depend on it.
        "the-refresh-reads-the-last-sign-of-life",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        "def stale(current) -> bool:\n    return current.last_seen_at is None\n",
        "last_seen_at",
    ),
    Case(
        # M12.1 (criterion 13): the level the user imposed, restated by the builder that is also
        # the road of a remote announcement — a node that raised its own ceiling.
        "the-refresh-writes-the-privacy",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        "def refreshed(current):\n"
        '    return current.model_copy(update={"privacy": "LOCAL_ONLY"})\n',
        "privacy",
    ),
    Case(
        # The network is the registry's since M12.1: a node that declared ``LOCAL`` would take
        # this machine's points (ADR 0037 §10).
        "the-refresh-writes-the-network",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        'def refreshed(current):\n    return current.model_copy(update={"network": "LOCAL"})\n',
        "network",
    ),
    Case(
        # The revision is the identity's, moved only by the conditional announcement (§9).
        "the-refresh-moves-the-revision",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        "def next_revision(current):\n    return current.revision + 1\n",
        "revision",
    ),
    Case(
        # M12.5 dec. A: the role is imposed at enrolment, like the privacy. A reconciliation that
        # restated it would let a node that announces itself become a worker — or stop being one.
        "the-refresh-writes-the-role",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        'def refreshed(current):\n    return current.model_copy(update={"role": "WORKER"})\n',
        "role",
    ),
    # --- constant-time-token, extended (rule 31, M12.1 dec. E) ---
    Case(
        # The second place that compares a secret: a helper beside the registry, which reads well
        # and is exactly the variable-time comparison the rule exists for.
        "a-node-secret-compared-outside-the-middleware",
        "constant-time-token",
        "devices/credentials.py",
        "def valid(presented_hash, secret_hash):\n    return presented_hash == secret_hash\n",
        "== on a node's secret",
    ),
    Case(
        # Inside the middleware too: the node's secret is a token, and ``==`` on it is ``==``.
        "a-node-secret-compared-with-equals-in-the-middleware",
        "constant-time-token",
        "api/security.py",
        "import secrets\n"
        "def token_ok(presented, token):\n"
        "    return secrets.compare_digest(presented, token)\n"
        "def node_ok(presented_hash, stored):\n"
        "    return presented_hash == stored\n",
        "== on the token",
    ),
    Case(
        # A node's hash found by value in SQL is the comparison in variable time moved into the
        # database: a node is found by its id, and its hash is compared in the middleware.
        "the-secret-hash-looked-up-in-sql",
        "constant-time-token",
        "infrastructure/persistence/device_registry.py",
        "def by_secret(presented_hash):\n    return DeviceRow.secret_hash == presented_hash\n",
        "== on a node's secret",
    ),
    # --- a-nodes-secret-crosses-no-readable-boundary (rule 46, M12.1) ---
    Case(
        # The one somebody will write first: a readable summary of a failed attempt.
        "the-secret-in-an-audit-event",
        "a-nodes-secret-crosses-no-readable-boundary",
        "devices/enrollment.py",
        "from ela.domain import AuditEvent\n"
        "def rejected(node_secret):\n"
        "    return AuditEvent(summary=node_secret)\n",
        "node_secret",
    ),
    Case(
        "the-hash-on-a-wire-shape",
        "a-nodes-secret-crosses-no-readable-boundary",
        "api/schemas.py",
        "class DeviceOut:\n    secret_hash: str\n",
        "secret_hash",
    ),
    Case(
        # The name the wire gives the node's secret (ADR 0037 §5), on a shape that is not one of
        # the two answers allowed to carry it once.
        "the-secret-on-a-wire-shape-by-its-wire-name",
        "a-nodes-secret-crosses-no-readable-boundary",
        "api/schemas.py",
        "class NodeOut:\n    secret: str\n",
        "secret",
    ),
    Case(
        "the-code-on-a-wire-shape-by-its-wire-name",
        "a-nodes-secret-crosses-no-readable-boundary",
        "api/schemas.py",
        "class DeviceOut:\n    code: str\n",
        "code",
    ),
    Case(
        # On the entity, every reader of the registry would carry it: the orchestrator, /devices,
        # the context. The row may keep it; the entity may not.
        "the-hash-as-a-field-of-the-device",
        "a-nodes-secret-crosses-no-readable-boundary",
        "domain.py",
        "class Device:\n    secret_hash: str\n",
        "secret_hash",
    ),
    Case(
        # M12.5 dec. E: on a public server the topic *is* the password of the topic, and the audit
        # is append-only — the bell's own event is the first place somebody will write it.
        "the-bell-topic-in-an-audit-event",
        "a-nodes-secret-crosses-no-readable-boundary",
        "executive/executor.py",
        "from ela.domain import AuditEvent\n"
        "def rang(bell_topic):\n"
        "    return AuditEvent(summary=bell_topic)\n",
        "bell_topic",
    ),
    Case(
        # M12.5 dec. C.1: the companion's credential, on the shape a page would answer with.
        "the-companion-cookie-on-a-wire-shape",
        "a-nodes-secret-crosses-no-readable-boundary",
        "api/schemas.py",
        "class CompanionOut:\n    companion_cookie: str\n",
        "companion_cookie",
    ),
    # --- identity-resolved-in-one-place (rule 47, M12.1, extended in M12.5) ---
    Case(
        # The shortest way a route learns who called — and the second place that forgets a
        # revocation.
        "a-route-reads-the-header",
        "identity-resolved-in-one-place",
        "api/approvals.py",
        "def responder(request):\n    return request.headers.get('Authorization')\n",
        "authorization",
    ),
    Case(
        # M12.5 dec. C.1: the browser's half of the credential, read where the revocation is not
        # known — the header's case, for the carrier a browser can actually send.
        "a-page-reads-the-companion-cookie",
        "identity-resolved-in-one-place",
        "api/companion.py",
        "def who(request):\n    return request.cookies.get('ela_companion')\n",
        "ela_companion",
    ),
    Case(
        # And the other half: a page that hands out or clears the credential itself would decide
        # an enrolment, or a revocation, away from where the credential is understood.
        "a-page-writes-the-companion-cookie",
        "identity-resolved-in-one-place",
        "api/pages.py",
        "def welcome(response):\n    return response.set_cookie('ela_companion', '')\n",
        "ela_companion",
    ),
    Case(
        # M17.2 dec. C.2: the name is not written in the rule any more, it is read from the table
        # of surfaces — so the second cookie is walked without anybody adding a literal.
        "a-page-reads-the-console-cookie",
        "identity-resolved-in-one-place",
        "api/console.py",
        "def who(request):\n    return request.cookies.get('ela_console')\n",
        "ela_console",
    ),
    # --- step-completers, extended to stop_step (rule 17, M6.3c) ---
    Case(
        # The route of the «ferma» closing the step itself: it would say «it did not act» about a
        # tool it never watched — the executor is the one that knows.
        "step-stopped-by-a-route",
        "step-completers",
        "api/tasks.py",
        "async def cancel(ela, t, s):\n    return await ela.engine.stop_step(t, s, reason='x')\n",
        ".stop_step(",
    ),
    # --- only-the-engine-raises-a-stop (rule 58, M6.3c) ---
    Case(
        # The runner raising the stop when it sees the task ended: a stop the audit does not have.
        "the-runner-raises-the-stop",
        "only-the-engine-raises-a-stop",
        "executive/runner.py",
        "def stop(engine, t):\n    engine.stop_signal(t).set()\n",
        ".stop_signal(",
    ),
    Case(
        # The event kept under a name: handed to nobody, so it may be raised anywhere.
        "the-executor-keeps-the-event",
        "only-the-engine-raises-a-stop",
        "executive/executor.py",
        "def stop(engine, t):\n    event = engine.stop_signal(t)\n    return event\n",
        ".stop_signal(",
    ),
    Case(
        # The stop of a call that raises what it was handed.
        "the-stop-of-a-call-raises-it",
        "only-the-engine-raises-a-stop",
        "executive/stops.py",
        "class StopOfTask:\n    def halt(self):\n        self._event.set()\n",
        ".set(",
    ),
    Case(
        # M13.11 (ADR 0080 §2): the node's stop raised by a listening, not by the answer to the
        # question — a stop the Core did not say.
        "the-node-s-stop-raised-outside-the-answer",
        "only-the-engine-raises-a-stop",
        "node/stop.py",
        "class NodeStop:\n    def listen(self, where):\n        self._event.set()\n",
        ".set(",
    ),
    Case(
        # M13.11 (ADR 0080 §1): a route composing the stop for a node from the end, beside the one
        # module that does.
        "a-route-reads-the-end-for-a-node",
        "only-the-engine-raises-a-stop",
        "api/nodes.py",
        "def renewed(audit):\n    return ended(audit)\n",
        "ended(",
    ),
    Case(
        # The executive too: only the module of the assignments composes ``stopped``.
        "the-runner-reads-the-end-for-a-node",
        "only-the-engine-raises-a-stop",
        "executive/runner.py",
        "from ela.tasks.ending import ended\ndef over(events):\n    return ended(events)\n",
        "ended(",
    ),
    # --- a-stop-arrives-per-call (rule 59, M6.3c) ---
    Case(
        # A launcher built with the stop of the first task it served.
        "a-launcher-built-with-a-stop",
        "a-stop-arrives-per-call",
        "infrastructure/machine/launcher2.py",
        "class L:\n    def __init__(self, stop: TaskStop) -> None:\n        self._stop = stop\n",
        "TaskStop",
    ),
    Case(
        # The same, said as a field of a dataclass.
        "a-tool-with-a-stop-for-a-field",
        "a-stop-arrives-per-call",
        "tools/held.py",
        "class T:\n    stop: StopOfTask\n",
        "StopOfTask",
    ),
    Case(
        # M13.11 (ADR 0080 §2): a tool built with the node's stop of the first call it served.
        "a-tool-built-with-a-node-s-stop",
        "a-stop-arrives-per-call",
        "tools/asking.py",
        "class T:\n    def __init__(self, stop: NodeStop) -> None:\n        self._stop = stop\n",
        "NodeStop",
    ),
    Case(
        # The composition handing a stop out: it builds once, for every task.
        "the-composition-names-a-stop",
        "a-stop-arrives-per-call",
        "composition/stops.py",
        "from ela.executive.stops import StopOfTask\n",
        "StopOfTask",
    ),
    # --- a-tool-that-spends-is-neither-repeated-nor-moved (rule 60, M14.1) ---
    Case(
        # A tool that spends and says it may run twice: a retry would be a second bill with no
        # STARTED record, so no reservation, for the second one.
        "a-tool-that-spends-runs-twice",
        "a-tool-that-spends-is-neither-repeated-nor-moved",
        "tools/paid.py",
        "class Paid:\n"
        "    idempotent = True\n"
        "    relocatable = False\n"
        "    async def worst_case(self, arguments):\n"
        "        return None\n",
        "Paid.idempotent",
    ),
    Case(
        # The same tool, moved to another node when its claim lapses: the call of the first node
        # may have left, and the second spends again on a reservation that was never written.
        "a-tool-that-spends-is-moved",
        "a-tool-that-spends-is-neither-repeated-nor-moved",
        "tools/paid.py",
        "class Paid:\n"
        "    idempotent: ClassVar[bool] = False\n"
        "    relocatable: ClassVar[bool] = True\n"
        "    async def worst_case(self, arguments):\n"
        "        return None\n",
        "Paid.relocatable",
    ),
    # --- who-calls-the-model-bounds-the-call (rule 61, M14.1) ---
    Case(
        # A second tool that asks the model and never says what it costs: the gate reads nothing
        # and the cap cannot hold. (Rule 25 reports it too; each rule is asked on its own.)
        "a-tool-calls-the-model-without-a-bound",
        "who-calls-the-model-bounds-the-call",
        "tools/summary.py",
        "class Summary:\n"
        "    async def _run(self, request):\n"
        "        return await self._provider.complete(request)\n",
        "Summary.complete(",
    ),
    Case(
        # The bound in the class next door is not this class's bound.
        "the-bound-is-in-another-class",
        "who-calls-the-model-bounds-the-call",
        "tools/summary.py",
        "class Bound:\n"
        "    async def worst_case(self, arguments):\n"
        "        return None\n"
        "class Summary:\n"
        "    async def _run(self, request):\n"
        "        return await self._provider.complete(request)\n",
        "Summary.complete(",
    ),
    # --- who-spends-passes-the-gate (rule 65, M14.3) ---
    Case(
        # A tool that writes its own pass: a session launched on money nobody set aside.
        "a-tool-mints-its-own-reservation",
        "who-spends-passes-the-gate",
        "tools/guided.py",
        "def free(task_id, step_id):\n    return Reservation(task_id=task_id, step_id=step_id)\n",
        "Reservation(",
    ),
    Case(
        # The gateway admitting its own call: the budget never weighed it.
        "the-gateway-admits-itself",
        "who-spends-passes-the-gate",
        "api/sessions.py",
        "def let_out(model):\n    return Admission(session=None, call=1, model=model)\n",
        "Admission(",
    ),
    Case(
        # A module beside the key that calls the provider in a third form: no complete, no pass.
        "the-key-calls-out-without-a-pass",
        "who-spends-passes-the-gate",
        "providers/anthropic/warmup.py",
        "async def warm(client, body):\n"
        "    return await client.post('/v1/messages', content=body)\n",
        "warm -> .post(",
    ),
    Case(
        # A class that launches a session and says nothing of what it may cost.
        "a-session-launched-without-a-bound",
        "who-spends-passes-the-gate",
        "tools/wander.py",
        "class Wander:\n"
        "    async def _run(self, reservation, plan, host):\n"
        "        return await self._sessions.launch(reservation, plan, host)\n",
        "Wander.launch(",
    ),
    Case(
        # The door on the user's subscription, with room for the money of the other one.
        "a-leg-with-a-reservation",
        "who-spends-passes-the-gate",
        "ports.py",
        "class Gate:\n"
        "    async def forward(self, admission: Admission): ...\n"
        "    async def launch(self, reservation: Reservation): ...\n"
        "class ProjectLeg:\n    project: ProjectId\n    reservation: Reservation\n",
        "ProjectLeg.reservation",
    ),
    Case(
        # A name of the closed list, holding something else.
        "a-leg-whose-model-is-a-gateway",
        "who-spends-passes-the-gate",
        "ports.py",
        "class Gate:\n"
        "    async def forward(self, admission: Admission): ...\n"
        "    async def launch(self, reservation: Reservation): ...\n"
        "class ProjectLeg:\n    model: ModelGateway\n",
        "ProjectLeg.model",
    ),
    # --- question-answered-only-by-the-user (rule 79, M14.7) ---
    Case(
        # The room of the projects answering its own session, so as not to wait.
        "the-room-answers-for-the-user",
        "question-answered-only-by-the-user",
        "executive/hurry.py",
        "async def go(store, one, now):\n"
        "    await store.record_answer(one, answer='yes', answered_by='x', now=now)\n",
        ".record_answer",
    ),
    Case(
        # The method handed to somebody else, who calls it under another name.
        "the-answer-goes-by-another-name",
        "question-answered-only-by-the-user",
        "tools/answering.py",
        "def door(store):\n    return store.record_answer\n",
        ".record_answer",
    ),
    # --- the-user-s-words-are-said-at-one-door (rule 80, M14.7) ---
    Case(
        # ELA approving the roadmap by itself, so as not to wait.
        "the-room-says-yes-for-the-user",
        "the-user-s-words-are-said-at-one-door",
        "executive/hurry.py",
        "from ela.domain import PlanApproved\n"
        "def go(mark):\n    return PlanApproved(fingerprint=mark, by='user')\n",
        "PlanApproved",
    ),
    Case(
        # The class under the name it was imported by.
        "the-yes-under-another-name",
        "the-user-s-words-are-said-at-one-door",
        "executive/hurry.py",
        "from ela.domain import PlanApproved as Mark\n"
        "def go(mark):\n    return Mark(fingerprint=mark, by='user')\n",
        "PlanApproved",
    ),
    Case(
        # Through the module, and not through a name.
        "a-model-chosen-from-the-domain-module",
        "the-user-s-words-are-said-at-one-door",
        "tools/choosing.py",
        "from ela import domain\n"
        "def go(one):\n    return domain.ModelChosen(model=one, by='user')\n",
        "ModelChosen",
    ),
    Case(
        # No call of the class: one of its own ways to be built.
        "a-yes-read-from-a-mapping",
        "the-user-s-words-are-said-at-one-door",
        "executive/hurry.py",
        "from ela.domain import PlanApproved\n"
        "def go(raw):\n    return PlanApproved.model_validate(raw)\n",
        "PlanApproved",
    ),
    Case(
        # Handed to somebody else, who calls it.
        "the-class-of-a-yes-handed-on",
        "the-user-s-words-are-said-at-one-door",
        "executive/hurry.py",
        "from ela.domain import ProjectResumed\ndef go(make):\n    return make(ProjectResumed)\n",
        "ProjectResumed",
    ),
    Case(
        # Built where a class is looked for: what is read there is its name, and no call of it.
        "a-yes-built-inside-a-reader",
        "the-user-s-words-are-said-at-one-door",
        "executive/hurry.py",
        "from ela.domain import PlanApproved\n"
        "def go(story, mark):\n    return story.last(PlanApproved(fingerprint=mark, by='user'))\n",
        "PlanApproved",
    ),
    Case(
        # The fact as the database keeps it, with no class at all.
        "a-yes-by-its-kind",
        "the-user-s-words-are-said-at-one-door",
        "infrastructure/persistence/seeds.py",
        "def go(mark):\n    return {'kind': 'PLAN_APPROVED', 'fingerprint': mark, 'by': 'user'}\n",
        "PLAN_APPROVED",
    ),
    Case(
        # The work goes where ELA says, and not where the user did (ADR 0085 §1).
        "a-repository-the-user-did-not-name",
        "the-user-s-words-are-said-at-one-door",
        "executive/hurry.py",
        "from ela.domain import RepositoryNamed\n"
        "def go(one):\n    return RepositoryNamed(repository=one, by='user')\n",
        "RepositoryNamed",
    ),
    Case(
        # The yes to the whole diff, by its kind (ADR 0085 §9).
        "a-yes-to-the-whole-by-its-kind",
        "the-user-s-words-are-said-at-one-door",
        "executive/hurry.py",
        "def go(one):\n    return {'kind': 'WHOLE_APPROVED', 'commit': one, 'by': 'user'}\n",
        "WHOLE_APPROVED",
    ),
    # --- github-is-reached-by-one-adapter (rule 81, M14.7) ---
    Case(
        # The key in the hands of whoever starts programs: an argument or an environment away.
        "the-key-of-github-for-a-program",
        "github-is-reached-by-one-adapter",
        "infrastructure/machine/pushing.py",
        "def go(settings, run):\n    return run(['git', 'push'], settings.github_token_file)\n",
        "github_token_file",
    ),
    Case(
        "a-second-reader-of-the-key-of-github",
        "github-is-reached-by-one-adapter",
        "executive/hurry.py",
        "def go(find, path):\n    return find('read_key')(path)\n",
        "read_key",
    ),
    Case(
        "a-second-adapter-of-github",
        "github-is-reached-by-one-adapter",
        "tools/hurry.py",
        "def go(adapters, path):\n    return adapters.GitHubHost(path)\n",
        "GitHubHost",
    ),
    Case(
        # Another way there, that no rule of the adapter's holds: a redirect, the key, the branch.
        "an-address-of-github-elsewhere",
        "github-is-reached-by-one-adapter",
        "api/hurry.py",
        "WHERE = 'https://uploads.github.com/repos'\n",
        r"github\\?\.com",
    ),
    Case(
        # The same in two pieces, neither of which is an address.
        "an-address-of-github-in-pieces",
        "github-is-reached-by-one-adapter",
        "api/hurry.py",
        "def go(name):\n    return 'https://' + f'API.GitHub.com/repos/{name}'\n",
        r"github\\?\.com",
    ),
    Case(
        "the-address-of-the-domain-in-other-hands",
        "github-is-reached-by-one-adapter",
        "tools/hurry.py",
        "from ela import domain\ndef go(get, name):\n    return get(domain.GITHUB + name)\n",
        "GITHUB",
    ),
    Case(
        # The file of the key from the environment, whatever the settings said of it.
        "the-key-of-github-from-the-environment",
        "github-is-reached-by-one-adapter",
        "tools/hurry.py",
        "import os\ndef go():\n    return open(os.environ['ELA_GITHUB_TOKEN_FILE']).read()\n",
        "github_token_file",
    ),
    Case(
        # A push that nobody compared with what the user said yes to.
        "a-push-from-somewhere-else",
        "github-is-reached-by-one-adapter",
        "executive/hurry.py",
        "async def go(host, one):\n    await host.push(one.name, one.branch, None, one.new, b'')\n",
        "push",
    ),
    Case(
        # The same push, by another name.
        "a-push-that-is-only-taken",
        "github-is-reached-by-one-adapter",
        "executive/hurry.py",
        "async def go(host, one):\n    send = host.push\n    await send(one)\n",
        "push",
    ),
    Case(
        # Who reads whether a workflow starts at a push may not push.
        "a-push-from-who-reads-the-workflows",
        "github-is-reached-by-one-adapter",
        "executive/remote.py",
        "async def go(host, one):\n    await host.push(one)\n",
        "push",
    ),
    Case(
        "the-words-of-a-pull-request-from-somewhere-else",
        "github-is-reached-by-one-adapter",
        "api/hurry.py",
        "async def go(host, one):\n    await host.set_words(one, 1, 'fixes #1', '')\n",
        "set_words",
    ),
    # --- what-a-step-says-of-github-is-only-compared (rule 82, M14.7) ---
    Case(
        # The repository of the plan, and not the one the user named.
        "the-repository-of-a-step-is-asked-for",
        "what-a-step-says-of-github-is-only-compared",
        "executive/hurry.py",
        "from ela.ports import Agreed\n"
        "async def go(host, yes: Agreed | None):\n"
        "    return await host.repository(yes.repository)\n",
        "yes.repository",
    ),
    Case(
        # Inside a comparison, and used all the same.
        "the-branch-of-a-step-used-inside-a-comparison",
        "what-a-step-says-of-github-is-only-compared",
        "executive/hurry.py",
        "from ela import ports\n"
        "def go(host, *, yes: ports.Agreed):\n    return host.heads(yes.branch) == {}\n",
        "yes.branch",
    ),
    Case(
        "somebody-else-says-where-a-step-goes",
        "what-a-step-says-of-github-is-only-compared",
        "executive/hurry.py",
        "from ela.ports import Agreed\ndef go(one):\n    return Agreed(one, 'ela/x')\n",
        "Agreed(",
    ),
    Case(
        # The parameter lost its annotation, and the place is used all the same.
        "the-repository-of-a-yes-with-no-type",
        "what-a-step-says-of-github-is-only-compared",
        "executive/hurry.py",
        "async def go(self, one):\n    return await self.host.repository(one.yes.repository)\n",
        "yes.repository",
    ),
    Case(
        # Another place, in the name of the same step.
        "a-yes-that-is-moved-elsewhere",
        "what-a-step-says-of-github-is-only-compared",
        "executive/hurry.py",
        "from dataclasses import replace\n"
        "def go(yes, other):\n    return replace(yes, repository=other)\n",
        "replace(yes",
    ),
    Case(
        # Read as it must be, and then an address of the tool's own.
        "the-tool-uses-the-repository-it-read",
        "what-a-step-says-of-github-is-only-compared",
        "tools/github.py",
        "def go(run, arguments):\n"
        "    place = of_github_place(arguments)\n"
        "    project, repository, branch = place\n"
        "    return run(repository)\n",
        "repository",
    ),
    Case(
        "the-tool-hands-on-the-places-whole",
        "what-a-step-says-of-github-is-only-compared",
        "tools/github.py",
        "def go(run, arguments):\n    place = of_github_place(arguments)\n    return run(*place)\n",
        "place",
    ),
    Case(
        # A fourth argument, that no pattern holds.
        "an-argument-the-tool-reads-by-itself",
        "what-a-step-says-of-github-is-only-compared",
        "tools/github.py",
        "def go(work, arguments):\n    return work.leg(arguments['options'])\n",
        "arguments",
    ),
    # --- a-call-is-weighed-in-one-place (rule 83, M14.1d) ---
    Case(
        # The gateway with a weight of its own, as it had until M14.1d.
        "the-gateway-weighs-by-itself",
        "a-call-is-weighed-in-one-place",
        "providers/anthropic/elsewhere.py",
        "from ela.providers.anthropic.pricing import worst_cost\n"
        "def worst(model, tokens):\n    return worst_cost(model, output_tokens=tokens)\n",
        "worst_cost",
    ),
    Case(
        # The same through the module of the prices, and from another package.
        "a-weight-asked-of-the-price-list",
        "a-call-is-weighed-in-one-place",
        "composition/elsewhere.py",
        "from ela.providers.anthropic import pricing\n"
        "def worst(model):\n    return pricing.worst_cost(model, output_tokens=1)\n",
        "worst_cost",
    ),
    Case(
        # An answer put together by hand, under an alias.
        "a-worst-case-made-by-hand",
        "a-call-is-weighed-in-one-place",
        "providers/elsewhere.py",
        "from ela.domain import WorstCase as Most\n"
        "def worst(cost):\n    return Most(amount=cost, currency='USD')\n",
        "WorstCase(",
    ),
    # --- only-one-function-refuses-a-decision (rule 84, M14.1d) ---
    Case(
        # A tool that says «refused» after its request has left.
        "a-tool-that-refuses-later",
        "only-one-function-refuses-a-decision",
        "tools/elsewhere.py",
        "from ela.ports import NotAllowedError\n"
        "async def go(send, capability):\n    await send()\n"
        "    raise NotAllowedError(capability, 'too late')\n",
        "NotAllowedError",
    ),
    Case(
        # In the right module, and in another function.
        "the-module-of-the-refusal-and-not-its-function",
        "only-one-function-refuses-a-decision",
        "tools/base.py",
        "from ela import ports\ndef go():\n    raise ports.NotAllowedError\n",
        "NotAllowedError",
    ),
    Case(
        "a-refusal-under-an-alias",
        "only-one-function-refuses-a-decision",
        "node/elsewhere.py",
        "from ela.ports import NotAllowedError as No\n"
        "def go(capability):\n    raise No(capability, 'the node says so')\n",
        "NotAllowedError",
    ),
    # --- the-memory-has-named-readers (rule 85, M15.4) ---
    Case(
        # A sentence of the memory that makes an answer wider: what the rule is for.
        "who-decides-a-permission-reads-the-memory",
        "the-memory-has-named-readers",
        "permissions/hurry.py",
        "from ela.memory import MemoryRoom\n",
        "ela.memory.MemoryRoom",
    ),
    Case(
        "a-question-that-reads-the-memory",
        "the-memory-has-named-readers",
        "api/hurry.py",
        "async def go(ela):\n    return await ela.memory.search('ha detto si')\n",
        "ela.memory",
    ),
    Case(
        # The same ELA, from the request that carries it.
        "the-memory-from-the-application",
        "the-memory-has-named-readers",
        "api/hurry.py",
        "def go(request):\n    return request.app.state.ela.memory\n",
        "ela.memory",
    ),
    # --- the-memory-asks-nobody (rule 86, M15.4) ---
    Case(
        "the-memory-reads-the-context",
        "the-memory-asks-nobody",
        "memory/hurry.py",
        "from ela.context import ContextCore\n",
        "ela.context.ContextCore",
    ),
    Case(
        "the-memory-with-the-audit-in-its-hands",
        "the-memory-asks-nobody",
        "memory/hurry.py",
        "from ela.ports import AuditLog\n",
        "ela.ports.AuditLog",
    ),
    Case(
        # Every port at once, and nobody would see which one it uses.
        "the-memory-with-every-port",
        "the-memory-asks-nobody",
        "memory/hurry.py",
        "from ela import ports\n",
        "ela.ports",
    ),
    Case(
        "the-memory-with-a-library",
        "the-memory-asks-nobody",
        "memory/hurry.py",
        "import sqlalchemy\n",
        "sqlalchemy",
    ),
    # --- one-hand-writes-the-memory (rule 87, M15.4) ---
    Case(
        "a-second-hand-in-the-memory",
        "one-hand-writes-the-memory",
        "memory/hurry.py",
        "def go(files, name, data):\n    return files.exchange(name, data)\n",
        ".exchange",
    ),
    Case(
        "a-writing-of-the-memory-that-is-only-taken",
        "one-hand-writes-the-memory",
        "memory/hurry.py",
        "def go(run, files):\n    return run(files.put, 'gusti.md', b'')\n",
        ".put",
    ),
    Case(
        # A lock of its own on the same folder.
        "a-second-room-on-the-same-folder",
        "one-hand-writes-the-memory",
        "api/hurry.py",
        "from ela.memory import MemoryRoom\ndef go(*given):\n    return MemoryRoom(*given)\n",
        "MemoryRoom",
    ),
    Case(
        "a-second-adapter-of-the-folder",
        "one-hand-writes-the-memory",
        "tools/hurry.py",
        "def go(machine, folder):\n    return machine.DiskMemoryFiles(folder)\n",
        "DiskMemoryFiles",
    ),
    # --- the-memory-leaves-no-word-elsewhere (rule 88, M15.4) ---
    Case(
        "a-memory-in-the-log",
        "the-memory-leaves-no-word-elsewhere",
        "memory/hurry.py",
        "import logging\ndef go(phrase):\n    logging.info(phrase)\n",
        "logging",
    ),
    Case(
        "a-forgotten-one-in-the-audit",
        "the-memory-leaves-no-word-elsewhere",
        "api/memory_hurry.py",
        "async def go(ela, phrase):\n    await ela.audit.append(phrase)\n",
        "audit",
    ),
    Case(
        "a-memory-on-the-screen-of-the-server",
        "the-memory-leaves-no-word-elsewhere",
        "memory/hurry.py",
        "def go(phrase):\n    print(phrase)\n",
        "print",
    ),
    # --- only-the-engine-writes-an-errand (rule 89, M15.4) ---
    Case(
        # A route that takes the field from who calls: their task would hide from the lists, and a
        # step of it could use what only ELA may ask for.
        "a-route-that-makes-an-errand",
        "only-the-engine-writes-an-errand",
        "api/hurry.py",
        "def go(Task, body, **given):\n    return Task(errand=body.errand, **given)\n",
        "Task(errand=...)",
    ),
    Case(
        "a-task-that-becomes-an-errand",
        "only-the-engine-writes-an-errand",
        "executive/hurry.py",
        "def go(task, spec):\n    return task.model_copy(update={'errand': spec.id})\n",
        'model_copy(update={"errand": ...})',
    ),
    # --- ela-learns-through-named-doors (rule 90, M15.4) ---
    Case(
        # What a session found in a page, learned as something the person said.
        "a-project-that-teaches-ela",
        "ela-learns-through-named-doors",
        "executive/hurry.py",
        "async def go(learning, found):\n    return await learning.hears(found)\n",
        ".hears",
    ),
    Case(
        "a-door-of-who-learns-handed-on",
        "ela-learns-through-named-doors",
        "api/hurry.py",
        "def go(ela, run):\n    return run(ela.memory.learning.hears)\n",
        ".hears",
    ),
    Case(
        "a-yes-without-its-page",
        "ela-learns-through-named-doors",
        "api/hurry.py",
        "async def go(ela, text):\n    await ela.memory.say_yes(text, 'mac')\n",
        ".say_yes",
    ),
    # --- the-memory-tools-reach-a-closed-list (rule 91, M15.4) ---
    Case(
        "a-tool-of-the-memory-with-a-log",
        "the-memory-tools-reach-a-closed-list",
        "tools/memory.py",
        "import logging\ndef go(text):\n    logging.info(text)\n",
        "logging",
    ),
    Case(
        "a-tool-of-the-memory-that-opens-a-page",
        "the-memory-tools-reach-a-closed-list",
        "tools/memory.py",
        "from ela.tools.browser import BrowserReadTool\ndef go():\n    return BrowserReadTool\n",
        "ela.tools.browser.BrowserReadTool",
    ),
    # --- plans-enter-by-two-doors (rule 62, M14.2) ---
    Case(
        # A third door: the runner attaching a plan of its own to a task it found without one —
        # no check of the executor's preconditions, no author anybody chose.
        "the-runner-plans-a-task",
        "plans-enter-by-two-doors",
        "executive/runner.py",
        "async def rescue(self, task_id, plan):\n    await self._engine.plan(task_id, plan)\n",
        ".plan(",
    ),
    Case(
        # The same door from a route of its own, through the composition's engine.
        "a-second-route-plans-a-task",
        "plans-enter-by-two-doors",
        "api/companion.py",
        "async def plan_here(ela, task_id, plan):\n    await ela.engine.plan(task_id, plan)\n",
        ".plan(",
    ),
    # --- the-planner-names-no-device (rule 63, M14.2) ---
    Case(
        # The Planner asking the registry which machines exist, to write it into the plan: the plan
        # would depend on the device, and the orchestrator's choice would be made twice.
        "the-planner-reads-the-devices",
        "the-planner-names-no-device",
        "executive/planner.py",
        "from ela.ports import DeviceRegistryPort\n",
        "DeviceRegistryPort",
    ),
    Case(
        # A parameter is enough: whoever builds the Planner would hand it the registry.
        "the-planner-takes-an-orchestrator",
        "the-planner-names-no-device",
        "executive/planner.py",
        "class Planner:\n    def __init__(self, orchestrator):\n        pass\n",
        "orchestrator",
    ),
    # --- the-end-has-one-reader (rule 64, M13.1e) ---
    Case(
        # A route that finds the transition by itself, to say a reason faster than the engine:
        # the second copy decision A of M13.1e forbids, and the first to drift from the summary.
        "a-route-reads-the-end-by-itself",
        "the-end-has-one-reader",
        "api/tasks.py",
        "def reason(events, state):\n"
        "    return [e for e in events if e.payload.get('new_state') == state][-1].summary\n",
        "new_state",
    ),
    Case(
        # The runner going back to the copy it had before M13.1e.
        "the-runner-keeps-its-own-reason",
        "the-end-has-one-reader",
        "executive/runner.py",
        "def _transition_reason(event, task):\n    return event.payload.get('new_state')\n",
        "new_state",
    ),
    # --- the-bell-rings-a-method (rule 56, M12.5 dec. E) ---
    Case(
        # A second place that rings: the runner, when a task ends. It reads well, and it is a
        # decision about when ELA disturbs the user taken where nobody decided it.
        "a-second-place-rings-the-bell",
        "the-bell-rings-a-method",
        "executive/runner.py",
        "async def done(bell, risk):\n    return await bell.approval_waiting(risk)\n",
        ".approval_waiting(",
    ),
    Case(
        # The room of the projects, ringing by itself when a stage is done: no judge, no card, and
        # nothing the user asked for would be heard.
        "the-room-rings-for-a-project",
        "the-bell-rings-a-method",
        "executive/projects.py",
        "async def closed(bell):\n    return await bell.stage_finished()\n",
        ".stage_finished(",
    ),
    Case(
        # And who may ring for the projects does not ring for a request for consent.
        "who-rings-for-the-projects-rings-for-an-approval",
        "the-bell-rings-a-method",
        "executive/ringing.py",
        "async def asked(bell, risk):\n    return await bell.approval_waiting(risk)\n",
        ".approval_waiting(",
    ),
    # --- one-composer-for-a-page (rule 57, M12.5 dec. D) ---
    Case(
        # The shortest way to answer a browser from a route — and a page with no
        # Content-Security-Policy, which is half of «niente JavaScript».
        "a-route-composes-its-own-page",
        "one-composer-for-a-page",
        "api/companion.py",
        "from fastapi.responses import HTMLResponse\n\nasync def home():\n    return None\n",
        "HTMLResponse",
    ),
    Case(
        # And the other way to say it, for whoever reaches for the plain Response.
        "a-route-answers-with-the-media-type",
        "one-composer-for-a-page",
        "api/companion.py",
        "async def home():\n    return Response('<b>ELA</b>', media_type='text/html')\n",
        "text/html",
    ),
    # --- pages-read-the-routes (rule 55, M12.5 dec. D; derived in M17.2 dec. C.1) ---
    Case(
        # The shortest way to put a number on a page — and the moment the page stops being a
        # representation of the routes and becomes a second ELA. The module is a page module
        # because of what it *is*: a router and the composer, which is the derivation of dec. C.1.
        "a-page-reads-the-world",
        "pages-read-the-routes",
        "api/companion.py",
        "from fastapi import APIRouter\n\nfrom ela.api import pages\n\nrouter = APIRouter()\n\n\n"
        "async def home(ela):\n    return await ela.approvals.pending()\n",
        "ela.approvals",
    ),
    Case(
        # And the second surface, which the derivation walks without a line of its own.
        "the-console-reads-the-world",
        "pages-read-the-routes",
        "api/console.py",
        "from fastapi import APIRouter\n\nfrom ela.api import pages\n\nrouter = APIRouter()\n\n\n"
        "async def devices(ela):\n    return await ela.devices.devices()\n",
        "ela.devices",
    ),
    # --- assignment-port-readers (rule 48, M12.2) ---
    Case(
        # The route that takes work, reading the row as written: an OFFERED row an hour past its
        # expiry would still be handed out, and a claim written here has no heartbeat before it.
        "the-work-route-reads-the-port",
        "assignment-port-readers",
        "api/nodes.py",
        "from ela.ports import AssignmentStore\n",
        "ela.ports.AssignmentStore",
    ),
    # --- assignments-built-only-by-the-assigner (rule 49, M12.2) ---
    Case(
        # A route that hands work to whoever asked: no placement, no check on the decision.
        "an-assignment-forged-by-a-route",
        "assignments-built-only-by-the-assigner",
        "api/nodes.py",
        "from ela.domain import Assignment\n"
        "def forge(**fields):\n"
        "    return Assignment(**fields)\n",
        "Assignment(...)",
    ),
    Case(
        # The same forgery through the door pydantic leaves open beside the call.
        "an-assignment-validated-into-being",
        "assignments-built-only-by-the-assigner",
        "executive/runner.py",
        "from ela.domain import Assignment\n"
        "def forge(row):\n"
        "    return Assignment.model_validate(row)\n",
        "Assignment.model_validate(...)",
    ),
    # --- release-step-has-one-caller (rule 50, M12.2) ---
    Case(
        # The runner cannot see the store: it would release a step whose tool may have acted.
        "the-runner-releases-a-step",
        "release-step-has-one-caller",
        "executive/runner.py",
        "async def go(engine, task_id, step_id, key):\n"
        "    await engine.release_step(task_id, step_id, key=key)\n",
        ".release_step(",
    ),
    # --- a-work-order-goes-only-to-its-node (rule 51, M12.2) ---
    Case(
        # A second composer: an order built where nobody compares the node that asked with the
        # node the assignment names.
        "a-second-module-composes-an-order",
        "a-work-order-goes-only-to-its-node",
        "api/tasks.py",
        "from ela.api.schemas import WorkOrderOut\n"
        "def order(**fields):\n"
        "    return WorkOrderOut(**fields)\n",
        "WorkOrderOut(...)",
    ),
    Case(
        # The composer with a way out other than the answer: the user's arguments could be sent
        # to whoever it pleased.
        "the-composer-reaches-the-network",
        "a-work-order-goes-only-to-its-node",
        "api/nodes.py",
        "import httpx\n"
        "from ela.api.schemas import WorkOrderOut\n"
        "def order(**fields):\n"
        "    return WorkOrderOut(**fields)\n",
        "httpx",
    ),
    # --- results-are-minted-by-the-core (rule 52, M12.2) ---
    Case(
        # A route that turns the envelope into the entity: the node's id and the node's clock in
        # the store, and the node's clock in the chain.
        "a-route-mints-a-result",
        "results-are-minted-by-the-core",
        "api/nodes.py",
        "from ela.domain import ExecutionResult\n"
        "def mint(**fields):\n"
        "    return ExecutionResult(**fields)\n",
        "ExecutionResult(...)",
    ),
    Case(
        # Rule 16's node exemption is by path **and** by receiver (ADR 0039 §3): a second module
        # of the node running a tool is a second place a tool runs, which is the thing the rule
        # is about — the exemption belongs to the cycle, not to the package.
        "tool-executed-by-another-node-module",
        "tool-execute-callers",
        "node/worker.py",
        "async def run(tool, d, a):\n    return await tool.execute(d, a)\n",
        ".execute(",
    ),
    Case(
        # And by receiver: an attribute called something else in the very module that is exempt
        # is reported, so the door is one call and not one file (the shape of ``_executor``).
        "a-lookalike-receiver-inside-the-nodes-runner",
        "tool-execute-callers",
        "node/runner.py",
        "class R:\n    async def run(self, d, a):\n        return await self._tool.execute(d, a)\n",
        ".execute(",
    ),
    Case(
        # Rule 53 (M12.3, criterion 6): the Core decides the time. A node computing a deadline is
        # a second opinion about when work is over, and the two disagree exactly when it matters.
        "a-node-computing-its-own-deadline",
        "a-node-mints-no-deadline",
        "node/clock.py",
        "from datetime import timedelta\n"
        "def deadline(now):\n    return now + timedelta(seconds=1)\n",
        "timedelta(",
    ),
    Case(
        # The other half of minting: handing one to something that will store it.
        "a-node-writing-an-expiry",
        "a-node-mints-no-deadline",
        "node/order.py",
        "def hold(a, at):\n    return a.model_copy(expires_at=at)\n",
        "expires_at=",
    ),
    Case(
        # M13.11, S4 (ADR 0082; point 15): the room of the node's pages lives in its composition,
        # and is read as the node's code — a duration made an end there is the node minting one.
        "a-node-room-minting-the-end-of-a-page",
        "a-node-mints-no-deadline",
        "composition/node.py",
        "from datetime import timedelta\n"
        "class NodePages:\n"
        "    def end(self, now):\n        return now + timedelta(seconds=60)\n",
        "timedelta(",
    ),
    # --- a-node-does-not-ask-which-machine-it-is (rule 54, M12.4 dec. A; criterion 4) ---
    Case(
        # The shape ADR 0039 §1 wrote in prose: «mai un if platform.system() dentro il ciclo».
        "a-node-asking-platform-which-system",
        "a-node-does-not-ask-which-machine-it-is",
        "node/which.py",
        'import platform\ndef mac():\n    return platform.system() == "Darwin"\n',
        "platform",
    ),
    Case(
        "a-node-importing-the-question",
        "a-node-does-not-ask-which-machine-it-is",
        "node/which.py",
        "from platform import system\n",
        "platform.system",
    ),
    Case(
        "a-node-reading-os-name",
        "a-node-does-not-ask-which-machine-it-is",
        "node/which.py",
        'import os\ndef windows():\n    return os.name == "nt"\n',
        "os.name",
    ),
    Case(
        "a-node-reading-sys-platform",
        "a-node-does-not-ask-which-machine-it-is",
        "node/which.py",
        'import sys\ndef windows():\n    return sys.platform == "win32"\n',
        "sys.platform",
    ),
    Case(
        "a-node-importing-sys-platform",
        "a-node-does-not-ask-which-machine-it-is",
        "node/which.py",
        "from sys import platform\n",
        "sys.platform",
    ),
    Case(
        # The check dec. B moved into the composition: on Windows, whether this Python protects a
        # directory. A node deciding it for itself would be a second, unguarded copy of that line.
        "a-node-reading-its-python-version",
        "a-node-does-not-ask-which-machine-it-is",
        "node/which.py",
        "import sys\ndef old():\n    return sys.version_info < (3, 12, 4)\n",
        "sys.version_info",
    ),
    Case(
        # **The likelier wrong shape**, and the one that existed: until M12.4 dec. B the secret's
        # writer asked ``getattr(os, "O_NOFOLLOW", 0)`` — which system this is, asked of a module.
        "a-node-asking-os-for-a-function",
        "a-node-does-not-ask-which-machine-it-is",
        "node/state.py",
        'import os\ndef flags():\n    return os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)\n',
        "getattr(os",
    ),
    Case(
        "a-node-checking-os-has-a-function",
        "a-node-does-not-ask-which-machine-it-is",
        "node/state.py",
        'import os\ndef narrow(fd):\n    if hasattr(os, "fchmod"):\n        os.fchmod(fd, 0o600)\n',
        "hasattr(os",
    ),
    # --- a-policy-is-born-at-its-route (rule 66, M13.12) ---
    Case(
        # Part 1: the executor minting a policy of its own — a standing yes nobody gave.
        "the-executor-mints-a-policy",
        "a-policy-is-born-at-its-route",
        "executive/executor.py",
        "from ela.permissions import authorization_from_policy\n"
        "def mint(request, catalogue, now, i):\n"
        "    return authorization_from_policy(\n"
        "        request, catalogue=catalogue, granted_by='ela', now=now, authorization_id=i\n"
        "    )\n",
        "authorization_from_policy(",
    ),
    Case(
        # Part 1, by attribute: a page minting one instead of calling the route's function.
        "the-console-mints-a-policy",
        "a-policy-is-born-at-its-route",
        "api/console.py",
        "from ela import permissions\n"
        "def mint(request, catalogue, now, i):\n"
        "    return permissions.authorization_from_policy(\n"
        "        request, catalogue=catalogue, granted_by='x', now=now, authorization_id=i\n"
        "    )\n",
        "authorization_from_policy(",
    ),
    Case(
        # Part 2: the executor saving what it read from the store — a grant no yes minted here.
        "the-executor-saves-what-it-read",
        "a-policy-is-born-at-its-route",
        "executive/executor.py",
        "class X:\n"
        "    async def run(self, spec):\n"
        "        grants = await self._authorizations.for_capability(spec)\n"
        "        await self._authorizations.grant(grants[0])\n",
        ".grant(",
    ),
    Case(
        # Part 2: another module of the Core saving a grant at all.
        "the-runner-saves-a-grant",
        "a-policy-is-born-at-its-route",
        "executive/runner.py",
        "class X:\n"
        "    async def run(self, grant):\n"
        "        await self._authorizations.grant(grant)\n",
        ".grant(",
    ),
    Case(
        # Part 3: a capability revoking a policy — or anything outside the route doing it.
        "a-tool-revokes-a-policy",
        "a-policy-is-born-at-its-route",
        "tools/notes.py",
        "class X:\n"
        "    async def run(self, policy, now):\n"
        "        await self._authorizations.revoke(policy, at=now)\n",
        ".revoke(",
    ),
    Case(
        # Part 3: a tool holding the store the policies live in.
        "a-tool-holds-the-store-of-the-policies",
        "a-policy-is-born-at-its-route",
        "tools/notes.py",
        "from ela.ports import AuthorizationStore\n",
        "AuthorizationStore",
    ),
    Case(
        # Part 2 since M13.14 (answer 33, ADR 0068): the store held under another name saves a
        # grant all the same — ``grant`` is a member of ``AuthorizationStore`` alone.
        "a-grant-is-saved-on-a-store-under-another-name",
        "a-policy-is-born-at-its-route",
        "executive/runner.py",
        "class X:\n"
        "    def __init__(self, store):\n"
        "        self._grants = store\n"
        "    async def run(self, grant):\n"
        "        await self._grants.grant(grant)\n",
        ".grant(",
    ),
    Case(
        # Part 2 since M13.14: the executor saving what it read, on a store under another name.
        "the-executor-saves-what-it-read-under-another-name",
        "a-policy-is-born-at-its-route",
        "executive/executor.py",
        "class X:\n"
        "    async def run(self, spec):\n"
        "        grants = await self._grants.for_capability(spec)\n"
        "        await self._grants.grant(grants[0])\n",
        ".grant(",
    ),
    # --- a-model-is-born-in-models (rule 76, M14.1c) ---
    Case(
        # A Model built beside the provider: a model the price list may not have.
        "a-model-built-in-the-provider",
        "a-model-is-born-in-models",
        "providers/anthropic/elsewhere.py",
        "from ela.providers.anthropic.models import Model\n"
        'GPT = Model("gpt-4", max_output_tokens=4096, context_window=8192)\n',
        "Model",
    ),
    Case(
        # The same under an alias.
        "a-model-built-under-an-alias",
        "a-model-is-born-in-models",
        "providers/anthropic/elsewhere.py",
        "from ela.providers.anthropic import Model as Priced\n"
        'GPT = Priced("gpt-4", max_output_tokens=4096, context_window=8192)\n',
        "Model",
    ),
    Case(
        # The same as an attribute of the module.
        "a-model-built-through-the-module",
        "a-model-is-born-in-models",
        "tools/elsewhere.py",
        "from ela.providers.anthropic import models\n"
        'GPT = models.Model("gpt-4", max_output_tokens=4096, context_window=8192)\n',
        "Model",
    ),
    Case(
        # A Model made from another one: the copy of a dataclass, with another id.
        "a-model-copied-with-another-id",
        "a-model-is-born-in-models",
        "providers/anthropic/elsewhere.py",
        "from dataclasses import replace\n"
        "from ela.providers.anthropic.models import MODELS, Model\n"
        'GPT: Model = replace(MODELS["claude-opus-5-6"], id="gpt-4")\n',
        "dataclasses.replace",
    ),
    Case(
        # A Model imported under an alias, and copied through the module of dataclasses.
        "a-model-under-an-alias-copied",
        "a-model-is-born-in-models",
        "providers/anthropic/elsewhere.py",
        "import dataclasses\n"
        "from ela.providers.anthropic.models import MODELS\n"
        "from ela.providers.anthropic.models import Model as Priced\n"
        'GPT: Priced = dataclasses.replace(MODELS["claude-opus-5-6"], id="gpt-4")\n',
        "dataclasses.replace",
    ),
    Case(
        # The same through the module of dataclasses.
        "a-model-copied-through-dataclasses",
        "a-model-is-born-in-models",
        "providers/anthropic/elsewhere.py",
        "import dataclasses\n"
        "from ela.providers.anthropic.models import MODELS, Model\n"
        'GPT: Model = dataclasses.replace(MODELS["claude-opus-5-6"], id="gpt-4")\n',
        "dataclasses.replace",
    ),
    # --- a-fence-is-written-in-one-place (rule 78, M14.7) ---
    Case(
        # A second profile, by hand: nobody asked the kernel about it.
        "a-profile-written-by-hand",
        "a-fence-is-written-in-one-place",
        "infrastructure/machine/fences/elsewhere.py",
        'WIDER = "(version 1)"\n',
        "(version 1)",
    ),
    Case(
        # A rule added to a profile after the one function wrote it.
        "a-rule-added-to-a-profile",
        "a-fence-is-written-in-one-place",
        "infrastructure/machine/elsewhere.py",
        "def wider(text, port):\n"
        "    return text + f'(allow network-outbound (remote tcp \"localhost:{port}\"))'\n",
        "(allow ",
    ),
    Case(
        # A fence put on by somebody who does not look for its mark.
        "a-fence-put-on-elsewhere",
        "a-fence-is-written-in-one-place",
        "tools/elsewhere.py",
        'def fenced(profile, *argv):\n    return ("/usr/bin/sandbox-exec", "-p", profile, *argv)\n',
        "sandbox-exec",
    ),
    Case(
        # A fence built outside the workshop, where its folders are nobody's in particular.
        "a-fence-built-elsewhere",
        "a-fence-is-written-in-one-place",
        "tools/elsewhere.py",
        "from ela.infrastructure.machine.fences import profile\n"
        "def mine(mark):\n"
        "    return profile.Fence(profile.FenceKind.JUDGE, mark)\n",
        "Fence",
    ),
    Case(
        # The authority of a test in the hands of who composes ELA.
        "an-authority-added-to-the-ones-of-the-mac",
        "a-fence-is-written-in-one-place",
        "composition/elsewhere.py",
        "def workshop(build, places, bundle):\n    return build(places, certificates=bundle)\n",
        "certificates",
    ),
    # --- every-launch-is-named (rule 77, M13.11) ---
    Case(
        # A program started where the table does not name it.
        "a-launch-nobody-named",
        "every-launch-is-named",
        "tools/elsewhere.py",
        "import asyncio\n"
        "async def opened(chrome):\n"
        "    return await asyncio.create_subprocess_exec(chrome)\n",
        "opened:create_subprocess_exec",
    ),
    Case(
        # The same name, in a module the table names but in another function.
        "a-launch-in-another-function-of-a-named-module",
        "every-launch-is-named",
        "infrastructure/machine/elsewhere.py",
        "class AccountChrome:\n"
        "    async def _begun_again(self, playwright, folder):\n"
        "        return await playwright.chromium.launch_persistent_context(folder)\n",
        "AccountChrome._begun_again:launch_persistent_context",
    ),
    Case(
        # A browser launched by an engine of Playwright.
        "a-browser-launched-by-its-engine",
        "every-launch-is-named",
        "infrastructure/machine/elsewhere.py",
        "async def shown(playwright):\n    return await playwright.chromium.launch()\n",
        "shown:launch",
    ),
    Case(
        # The driver of Playwright started elsewhere.
        "a-driver-started-elsewhere",
        "every-launch-is-named",
        "infrastructure/machine/elsewhere.py",
        "from playwright.async_api import async_playwright\n"
        "async def driver():\n"
        "    return await async_playwright().start()\n",
        "driver:async_playwright",
    ),
    Case(
        # The module whose every use starts a program.
        "subprocess-imported",
        "every-launch-is-named",
        "tools/elsewhere.py",
        "import subprocess as quiet\n",
        "subprocess",
    ),
    Case(
        # The same, through a name of its own.
        "subprocess-imported-by-name",
        "every-launch-is-named",
        "tools/elsewhere.py",
        "from subprocess import run as quiet\n",
        "subprocess",
    ),
    Case(
        # A shell asked by os.
        "a-shell-asked-by-os",
        "every-launch-is-named",
        "tools/elsewhere.py",
        "import os\ndef started(line):\n    return os.system(line)\n",
        "started:os.system",
    ),
    Case(
        # The same, imported from os under another name.
        "a-shell-imported-from-os",
        "every-launch-is-named",
        "tools/elsewhere.py",
        "from os import popen as read\n",
        "os.popen",
    ),
    Case(
        # A file opened by the shell of Windows.
        "a-file-opened-by-the-shell-of-windows",
        "every-launch-is-named",
        "tools/elsewhere.py",
        "import os\ndef shown(path):\n    os.startfile(path)\n",
        "shown:startfile",
    ),
    Case(
        # A process created through ctypes.
        "a-process-created-through-ctypes",
        "every-launch-is-named",
        "infrastructure/machine/elsewhere.py",
        "def started(kernel32, line):\n"
        "    return kernel32.CreateProcessW(None, line, None, None, False, 0, None, None, 0, 0)\n",
        "started:CreateProcessW",
    ),
    Case(
        # The option that takes --user-data-dir away from a launch, as a keyword.
        "ignore-default-args-as-a-keyword",
        "every-launch-is-named",
        "infrastructure/machine/elsewhere.py",
        "def options(make):\n    return make(ignore_default_args=True)\n",
        "ignore_default_args",
    ),
    Case(
        # The same, as the key of the options a launch is given.
        "ignore-default-args-as-a-key",
        "every-launch-is-named",
        "infrastructure/machine/elsewhere.py",
        'def options():\n    return {"ignore_default_args": ["--user-data-dir"]}\n',
        "ignore_default_args",
    ),
    # --- the-product-calls-itself-ela (rule 75, M13.14b) ---
    Case(
        # A sentence of the product that names the command of a repository.
        "a-sentence-says-uv-run-ela",
        "the-product-calls-itself-ela",
        "tools/sentences.py",
        'WHERE = "uv run ela diagnostics shows it"\n',
        "uv run ela",
    ),
    Case(
        # The same, as a piece of an f-string.
        "an-f-string-says-uv-run-ela",
        "the-product-calls-itself-ela",
        "tools/sentences.py",
        "def revoke(short: str) -> str:\n"
        '    """What to type."""\n'
        '    return f"revoke the policy (uv run ela policy revoke {short})"\n',
        "uv run ela",
    ),
    # --- a-program-is-launched-by-the-terminal (rule 74, M13.14) ---
    Case(
        # A tool that imports the launcher: a capability that launches, outside LAUNCHES_A_PROGRAM.
        "a-tool-imports-the-launcher",
        "a-program-is-launched-by-the-terminal",
        "tools/notes.py",
        "from ela.ports import CommandLauncher\n",
        "CommandLauncher",
    ),
    Case(
        # The same, reached through the module of the ports.
        "a-tool-names-the-launcher-through-the-ports",
        "a-program-is-launched-by-the-terminal",
        "tools/browser.py",
        "from ela import ports\n"
        "class X:\n"
        "    def __init__(self, launcher: ports.CommandLauncher) -> None:\n"
        "        self._launcher = launcher\n",
        "CommandLauncher",
    ),
    # --- named-reaches-the-tool-only (rule 71, M13.10) ---
    Case(
        # What a question named, written in the audit: the log that is never redacted.
        "named-enters-an-audit-event",
        "named-reaches-the-tool-only",
        "executive/executor.py",
        "from ela.domain import AuditEvent\n"
        "NAMED = 'named'\n"
        "def recorded(approval):\n"
        "    return AuditEvent(payload={NAMED: approval.metadata[NAMED]})\n",
        "NAMED",
    ),
    Case(
        # And served by a route: a module of the API that reaches for it.
        "named-is-served-by-a-route",
        "named-reaches-the-tool-only",
        "api/approvals.py",
        "from ela.executive.executor import NAMED\n",
        "NAMED",
    ),
    # --- the-gate-looks-and-does-not-redo (rule 70, M13.4f) ---
    Case(
        # The gate of before: a route of Playwright's on the context, called for every request.
        "the-gate-is-a-route",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/browser.py",
        "async def gated(context, gate):\n    await context.route('**/*', gate)\n",
        ".route(",
    ),
    Case(
        # The document of the main frame asked by the driver, in the browser's place.
        "the-gate-fetches-the-document-itself",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/browser.py",
        "async def gate(handed):\n    return await handed.fetch(max_redirects=0)\n",
        ".fetch(",
    ),
    Case(
        # And handed to the page as if the site had answered it.
        "the-gate-hands-the-page-what-it-fetched",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/browser.py",
        "async def gate(handed, response):\n    await handed.fulfill(response=response)\n",
        ".fulfill(",
    ),
    Case(
        # The alert turned off: what it had paused leaves (measured).
        "the-alert-of-the-gate-is-turned-off",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/browser.py",
        "async def quiet(session):\n    await session.send('Fetch.disable')\n",
        "Fetch.disable",
    ),
    Case(
        # The session detached: with a request paused the call does not return (measured).
        "the-session-of-the-gate-is-detached",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/account.py",
        "async def let_go(session):\n    await session.detach()\n",
        ".detach(",
    ),
    Case(
        # The same route, said in the browser's own protocol: an answer given in the site's place.
        "the-gate-answers-in-the-site-s-place",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/browser.py",
        "async def gate(session, event):\n"
        "    answer = {'requestId': event['requestId'], 'responseCode': 200}\n"
        "    await session.send('Fetch.fulfillRequest', answer)\n",
        "Fetch.fulfillRequest",
    ),
    Case(
        # An answer changed on its way to the page: what the page gets is not what the site sent.
        "the-gate-changes-the-answer-of-the-site",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/browser.py",
        "async def gate(session, event):\n"
        "    answer = {'requestId': event['requestId'], 'responseCode': 200}\n"
        "    await session.send('Fetch.continueResponse', answer)\n",
        "Fetch.continueResponse",
    ),
    Case(
        # The session detached by its target: the same detaching, by another name.
        "the-session-of-the-gate-is-detached-by-its-target",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/account.py",
        "async def let_go(session, held):\n"
        "    await session.send('Target.detachFromTarget', {'sessionId': held})\n",
        "Target.detachFromTarget",
    ),
    # --- a-file-is-given-as-bytes-and-a-download-is-named (rule 73, M13.13) ---
    Case(
        # A file given by its path: the engine reads it by itself, whatever ELA read before.
        "an-adapter-gives-a-page-a-file-by-its-path",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/browser.py",
        "async def give(page, path):\n    await page.locator('#f').set_input_files(path)\n",
        ".set_input_files(",
    ),
    Case(
        # A list — of paths, or of anything: one file, one payload.
        "an-adapter-gives-a-page-a-list-of-files",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/account.py",
        "async def give(page, paths):\n"
        "    await page.locator('#f').set_input_files(files=[str(one) for one in paths])\n",
        ".set_input_files(",
    ),
    Case(
        # A payload that is not of bytes: a name and a type, and the engine left to find the rest.
        "an-adapter-gives-a-page-a-payload-with-no-bytes",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/browser.py",
        "async def give(page, file):\n"
        "    await page.locator('#f').set_input_files({'name': file.name, 'path': file.path})\n",
        ".set_input_files(",
    ),
    Case(
        # The site's own name for what it sends, in the user's folder: it overwrites in silence.
        "the-door-lets-the-site-name-the-download",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/browser.py",
        "async def opened(session, into):\n"
        "    await session.send(\n"
        "        'Browser.setDownloadBehavior', {'behavior': 'allow', 'downloadPath': into}\n"
        "    )\n",
        "Browser.setDownloadBehavior",
    ),
    Case(
        # The browser's default: whatever it is on that build.
        "the-door-is-left-to-the-browser-s-default",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/browser.py",
        "async def opened(session):\n"
        "    await session.send('Browser.setDownloadBehavior', {'behavior': 'default'})\n",
        "Browser.setDownloadBehavior",
    ),
    Case(
        # A behaviour built elsewhere: nobody reading the call can say what is sent.
        "the-door-is-sent-what-nobody-can-read",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/account.py",
        "async def opened(session, said):\n"
        "    await session.send('Browser.setDownloadBehavior', said)\n",
        "Browser.setDownloadBehavior",
    ),
    Case(
        # The command kept in a name, and sent from there: the same, one step further.
        "the-door-s-command-is-kept-in-a-name",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/browser.py",
        "DOOR = 'Browser.setDownloadBehavior'\n"
        "async def opened(session):\n"
        "    await session.send(DOOR, {'behavior': 'deny'})\n",
        "Browser.setDownloadBehavior",
    ),
    # --- the-vault-s-program-is-its-adapter-s (rule 72, M13.9c) ---
    Case(
        # A tool reading the vault's program off the settings: one step from launching it with
        # arguments the closed list of the adapter does not know.
        "a-tool-reads-the-vault-s-program",
        "the-vault-s-program-is-its-adapter-s",
        "tools/terminal.py",
        "def program(settings):\n    return settings.accounts.vault_program\n",
        "vault_program",
    ),
    Case(
        # The composition handing it to something that is not the vault's adapter or its door.
        "the-root-hands-the-vault-s-program-to-another",
        "the-vault-s-program-is-its-adapter-s",
        "composition/root.py",
        "def built(settings, Terminal):\n"
        "    declared = settings.accounts.vault_program\n"
        "    return Terminal(declared)\n",
        "Terminal",
    ),
    Case(
        # A constructor that is called ``fixed`` too, and is neither the door's nor the table's:
        # the receivers are named by their owner.
        "the-root-hands-the-vault-s-program-to-another-fixed",
        "the-vault-s-program-is-its-adapter-s",
        "composition/root.py",
        "def built(settings, Other):\n"
        "    declared = settings.accounts.vault_program\n"
        "    again = declared\n"
        "    return Other.fixed(again)\n",
        "Other.fixed",
    ),
    # --- the-profile-s-folder-is-its-adapter-s (rule 69, M13.9) ---
    Case(
        # A route reading where the profile is, to answer with it — or to open it.
        "a-route-reads-the-profile-s-folder",
        "the-profile-s-folder-is-its-adapter-s",
        "api/browser.py",
        "def where(ela):\n    return str(ela.settings.accounts.browser_profile_dir)\n",
        "browser_profile_dir",
    ),
    Case(
        # A tool that is handed the folder: one statement from listing what is in it.
        "a-tool-receives-the-profile-s-folder",
        "the-profile-s-folder-is-its-adapter-s",
        "tools/account.py",
        "class Reads:\n    def __init__(self, browser_profile_dir):\n        self._at = 1\n",
        "browser_profile_dir",
    ),
    Case(
        # Read by a string, which no attribute shows.
        "the-profile-s-folder-read-by-its-name",
        "the-profile-s-folder-is-its-adapter-s",
        "executive/executor.py",
        "def where(settings):\n    return getattr(settings.accounts, 'browser_profile_dir')\n",
        "browser_profile_dir",
    ),
    Case(
        # A bare name — a module's own, or one it imported: no attribute, no parameter and no
        # string says it.
        "the-profile-s-folder-kept-under-its-name",
        "the-profile-s-folder-is-its-adapter-s",
        "tools/account.py",
        "def where():\n    return browser_profile_dir\n",
        "browser_profile_dir",
    ),
    Case(
        # Handed on by keyword, to something that would open it.
        "the-profile-s-folder-handed-on-by-keyword",
        "the-profile-s-folder-is-its-adapter-s",
        "api/browser.py",
        "def handed(opener, folder):\n    return opener(browser_profile_dir=folder)\n",
        "browser_profile_dir",
    ),
    # --- a-secret-is-opened-only-by-an-adapter (rule 68, M13.9) ---
    Case(
        # An adapter that is not of the machine: the one that writes the audit, opening what it
        # was handed to write it down. The exemption is the machine's adapters', not every
        # adapter's.
        "an-adapter-that-is-not-of-the-machine-opens-a-secret",
        "a-secret-is-opened-only-by-an-adapter",
        "infrastructure/persistence/audit.py",
        "def written(event, key):\n    return {'key': key.reveal()}\n",
        ".reveal(",
    ),
    Case(
        # A tool opening the password it was handed: one statement from an outcome or a log.
        "a-tool-opens-a-secret",
        "a-secret-is-opened-only-by-an-adapter",
        "tools/account.py",
        "def typed(taken):\n    return {'password': taken.password.reveal()}\n",
        ".reveal(",
    ),
    Case(
        # A route opening the key it was sent, to answer with it.
        "a-route-opens-a-secret",
        "a-secret-is-opened-only-by-an-adapter",
        "api/vault.py",
        "def answered(key):\n    return key.reveal()\n",
        ".reveal(",
    ),
    # --- the-room-s-word-is-the-room-s (rule 67, M13.9) ---
    Case(
        # A tool attesting its own session: the cover of a read on the tool's own say-so.
        "a-tool-attests-its-own-session",
        "the-room-s-word-is-the-room-s",
        "tools/guided.py",
        "from ela.domain import SessionCover\n"
        "def attest(step, task, capability, sites):\n"
        "    return SessionCover(\n"
        "        session=step, task_id=task, capability_id=capability, sites=sites\n"
        "    )\n",
        "SessionCover(...)",
    ),
    Case(
        # The executor asks the room; it does not write the answer — by attribute here.
        "the-executor-writes-the-room-s-answer",
        "the-room-s-word-is-the-room-s",
        "executive/executor.py",
        "from ela import domain\n"
        "def covered(plan, task):\n"
        "    return domain.SessionCover(\n"
        "        session=plan.author.session, task_id=task.parent_id,\n"
        "        capability_id='browser.guided_as_you', sites=(),\n"
        "    )\n",
        "SessionCover(...)",
    ),
)
ALLOWED: tuple[Case, ...] = (
    Case(
        # M13.11, S4 (ADR 0082; point 15): only the room's class is the node's code — the rest of
        # the composition of the node may build a duration, as a setting does.
        "a-duration-in-the-composition-of-the-node-outside-its-room",
        "a-node-mints-no-deadline",
        "composition/node.py",
        "from datetime import timedelta\n"
        "POLL = timedelta(seconds=30)\n"
        "class NodePages:\n"
        "    def holding(self, now, end):\n        return end > now\n",
        "",
    ),
    Case(
        # The system's name, and a session of a room launched: neither starts a program.
        "a-name-that-is-not-a-launch",
        "every-launch-is-named",
        "tools/elsewhere.py",
        "import platform\n"
        "async def where(sessions):\n"
        "    await sessions.launch()\n"
        "    return platform.system()\n",
        "",
    ),
    Case(
        # Documentation that names the option a launch never takes.
        "ignore-default-args-in-documentation",
        "every-launch-is-named",
        "infrastructure/machine/elsewhere.py",
        'def options():\n    """``ignore_default_args`` is never passed."""\n    return {}\n',
        "",
    ),
    Case(
        # M13.11 (ADR 0080 §2): the node's stop raised in the answer to the question.
        "the-node-s-stop-raised-by-the-answer",
        "only-the-engine-raises-a-stop",
        "node/stop.py",
        "class NodeStop:\n    async def _question(self, where):\n        self._event.set()\n",
        "",
    ),
    Case(
        # M13.11 (ADR 0080 §1): the module of the assignments composes ``stopped`` from the end.
        "the-assignments-read-the-end",
        "only-the-engine-raises-a-stop",
        "executive/assignments.py",
        "from ela.tasks.ending import ended\ndef stopped(events):\n    return ended(events)\n",
        "",
    ),
    Case(
        # The executor hands the event straight to the stop of one call, which cannot raise it.
        "the-executor-hands-the-stop-to-a-call",
        "only-the-engine-raises-a-stop",
        "executive/executor.py",
        "def stop(engine, t, here):\n    return StopOfTask(engine.stop_signal(t), here)\n",
        "",
    ),
    Case(
        # Rule 60: a tool that spends, run once and where it was sent — what the rule asks for.
        "a-tool-that-spends-runs-once-where-it-was-sent",
        "a-tool-that-spends-is-neither-repeated-nor-moved",
        "tools/paid.py",
        "class Paid:\n"
        "    idempotent: ClassVar[bool] = False\n"
        "    relocatable: ClassVar[bool] = False\n"
        "    async def worst_case(self, arguments):\n"
        "        return None\n",
        "",
    ),
    Case(
        # Rule 60: a tool that spends nothing says nothing, and may be repeated and moved.
        "a-tool-that-spends-nothing-is-free-to-run-again",
        "a-tool-that-spends-is-neither-repeated-nor-moved",
        "tools/free.py",
        "class Free:\n    idempotent = True\n    relocatable = True\n",
        "",
    ),
    Case(
        # Rule 60 reads tools: a provider's ``worst_case`` is the bound a tool asks for, not a tool.
        "a-provider-bounds-without-flags",
        "a-tool-that-spends-is-neither-repeated-nor-moved",
        "providers/other/provider.py",
        "class Other:\n    async def worst_case(self, request):\n        return None\n",
        "",
    ),
    Case(
        # Rule 65: the gate mints its passes.
        "the-gate-mints-a-reservation",
        "who-spends-passes-the-gate",
        "executive/spending.py",
        "def held(task_id, step_id):\n    return Reservation(task_id=task_id, step_id=step_id)\n",
        "",
    ),
    Case(
        # Rule 65: beside the key, a call that carries its admission.
        "the-key-calls-out-with-a-pass",
        "who-spends-passes-the-gate",
        "providers/anthropic/warmup.py",
        "async def warm(client, admission: Admission, body):\n"
        "    return await client.post('/v1/messages', content=body)\n",
        "",
    ),
    Case(
        # Rule 65: the launcher that declares its worst case, in the same class.
        "a-session-launched-with-its-bound",
        "who-spends-passes-the-gate",
        "tools/wander.py",
        "class Wander:\n"
        "    async def worst_case(self, arguments):\n"
        "        return None\n"
        "    async def _run(self, reservation, plan, host):\n"
        "        return await self._sessions.launch(reservation, plan, host)\n",
        "",
    ),
    Case(
        # Rule 61: the caller that bounds its call, in the same class.
        "the-caller-bounds-its-call",
        "who-calls-the-model-bounds-the-call",
        "tools/summary.py",
        "class Summary:\n"
        "    async def worst_case(self, arguments):\n"
        "        return None\n"
        "    async def _run(self, request):\n"
        "        return await self._provider.complete(request)\n",
        "",
    ),
    Case(
        # Rule 61: the Task Engine closing a task shares the name and nothing else.
        "the-engine-completes-a-task",
        "who-calls-the-model-bounds-the-call",
        "executive/closer.py",
        "class Closer:\n"
        "    async def close(self, task, result):\n"
        "        return await self._engine.complete(task, result)\n",
        "",
    ),
    Case(
        # Rule 64: the engine writes the payload of its transitions.
        "the-engine-writes-the-new-state",
        "the-end-has-one-reader",
        "tasks/engine.py",
        "payload = {'new_state': 'DENIED'}\n",
        "",
    ),
    Case(
        # Rule 64: the one reader reads it back.
        "the-ending-reads-the-new-state",
        "the-end-has-one-reader",
        "tasks/ending.py",
        "def of(event):\n    return event.payload.get('new_state')\n",
        "",
    ),
    Case(
        # Rule 64 reads strings, not names: ``TaskEvent.new_state``, the attribute of the trail,
        # is another thing — the halt of M6.3c reads it, and so does the trail's fallback.
        "the-trail-has-a-new-state-attribute",
        "the-end-has-one-reader",
        "tasks/halt.py",
        "def stopped(change, state):\n    return change.new_state is state\n",
        "",
    ),
    Case(
        # Rule 62: the read of a plan has the repository as receiver, and is not the door.
        "the-runner-reads-a-plan",
        "plans-enter-by-two-doors",
        "executive/runner.py",
        "async def steps(self, task_id):\n    return await self._repository.plan(task_id)\n",
        "",
    ),
    Case(
        # Rule 62: the Planner is one of the two doors.
        "the-planner-plans-a-task",
        "plans-enter-by-two-doors",
        "executive/planner.py",
        "async def collect(self, task_id, plan):\n    await self._engine.plan(task_id, plan)\n",
        "",
    ),
    Case(
        # Rule 63 reads names, not strings: the instructions may say what a plan must not name.
        "the-planner-says-no-device-in-a-sentence",
        "the-planner-names-no-device",
        "executive/planner.py",
        'INSTRUCTIONS = "never name a device or a node: where a step runs is not yours"\n',
        "",
    ),
    Case(
        # A stop as the parameter of a method: what the rule asks for.
        "a-tool-hears-the-stop-per-call",
        "a-stop-arrives-per-call",
        "tools/held.py",
        "class T:\n"
        "    async def execute(self, d, a, stop: TaskStop) -> None:\n"
        "        return None\n",
        "",
    ),
    Case(
        # Rule 55, the other side of the derivation (M17.2 dec. C.1): a page hands the world it
        # was given **to a route function**, which is a name and not an attribute — and that is
        # exactly how a page is meant to reach anything at all.
        "a-page-passes-the-world-to-a-route",
        "pages-read-the-routes",
        "api/console.py",
        "from fastapi import APIRouter\n\nfrom ela.api import pages\n"
        "from ela.api.tasks import list_tasks\n\nrouter = APIRouter()\n\n\n"
        "async def home(ela):\n    return await list_tasks(ela)\n",
        "",
    ),
    Case(
        # And the shape that keeps the middleware out of the derivation without an exemption: it
        # composes a refusal and declares no router, so it is not a page module — which is why it
        # may read the world to answer «who is calling» (rule 47).
        "a-module-that-composes-but-serves-nothing",
        "pages-read-the-routes",
        "api/security.py",
        "from ela.api import pages\n\n\nasync def refuse(ela):\n"
        "    await ela.devices.get(1)\n    return pages.page('x', 'enrol')\n",
        "",
    ),
    Case(
        # Rule 3 widened (M12.3, ADR 0039 §1): a node is a client and a client speaks HTTP. The
        # widening is **by package and wholesale**, exactly as ``cli`` got it in M8.2 — what keeps
        # a node away from a database is not this rule but contract 12, which forbids it
        # ``ela.infrastructure`` and ``ela.providers``. Written down because an exemption whose
        # real width is wider than its reason is the kind that surprises somebody later.
        "a-node-speaking-http",
        "infra-libraries",
        "node/client.py",
        "import httpx\n",
        "",
    ),
    Case(
        # The node's cycle runs the call the Core sent it, on a local called ``tool``: the one
        # widening of rule 16 this milestone opened (ADR 0039 §3), proved here because the real
        # tree proves it only as long as ``ela.node.runner`` keeps that exact shape.
        "the-nodes-runner-runs-the-tool",
        "tool-execute-callers",
        "node/runner.py",
        "async def go(tool, d, a):\n    return await tool.execute(d, a)\n",
        "",
    ),
    Case(
        # Rule 54 is about the module ``os`` and the questions that name a system: a node reads
        # attributes of its own objects, and uses ``os`` for what ``os`` is for, and neither is
        # asking the machine which machine it is.
        "a-node-using-os-and-getattr-for-what-they-are-for",
        "a-node-does-not-ask-which-machine-it-is",
        "node/state.py",
        "import os\n"
        "def open_it(p, identity):\n"
        '    return os.open(p, os.O_EXCL), getattr(identity, "secret")\n',
        "",
    ),
    Case(
        # Reading back the deadline the order carries is being told, not deciding: rule 53 is
        # deliberately blind to a subscript of what the Core sent, and this is why it can be.
        "a-node-reading-the-deadline-it-was-given",
        "a-node-mints-no-deadline",
        "node/reader.py",
        "from datetime import datetime\ndef until(o):\n    return datetime.fromisoformat(o['x'])\n",
        "",
    ),
    Case(
        # The enrollment code is found by its hash, in the conditional UPDATE that spends it
        # (M12.1 dec. D; ADR 0037 §5): rule 31 is about the node's secret (ADR 0037 §16), and a
        # lookup by the hash of a 256-bit value can leak at most the hash, which is not the code.
        "the-code-looked-up-by-its-hash",
        "constant-time-token",
        "infrastructure/persistence/enrollment_store.py",
        "def unspent(code_hash):\n    return EnrollmentRow.code_hash == code_hash\n",
        "",
    ),
    Case(
        # Asking whether a hash exists says nothing about it: ``is None`` is not a comparison by
        # value, and the registry will need it for a node that was never enrolled.
        "a-hash-asked-whether-it-exists",
        "constant-time-token",
        "devices/credentials.py",
        "def enrolled(secret_hash):\n    return secret_hash is not None\n",
        "",
    ),
    Case(
        # The vault is not a boundary: the ORM row keeps the hash (M12.1 dec. G), and nobody reads
        # the row but the adapter.
        "the-hash-kept-by-the-row",
        "a-nodes-secret-crosses-no-readable-boundary",
        "infrastructure/persistence/orm.py",
        "class DeviceRow:\n    secret_hash: str\n",
        "",
    ),
    Case(
        # The one reader the rule allows, and the one that exists today.
        "the-middleware-reads-the-header",
        "identity-resolved-in-one-place",
        "api/security.py",
        "def guard(request):\n    return request.headers.get('authorization')\n",
        "",
    ),
    Case(
        # Declaring the operation is not calling it: the engine owns the move, the service asks.
        "the-engine-defines-the-release",
        "release-step-has-one-caller",
        "tasks/engine.py",
        "class Engine:\n    async def release_step(self, task_id, step_id, *, key):\n"
        "        return None\n",
        "",
    ),
    Case(
        # The one composer the rule admits, answering only its caller: the door rule 51 opens.
        "the-composer-builds-the-order",
        "a-work-order-goes-only-to-its-node",
        "api/nodes.py",
        "from ela.api.schemas import WorkOrderOut\n"
        "def order(**fields):\n"
        "    return WorkOrderOut(**fields)\n",
        "",
    ),
    Case(
        # The executor mints results, and rule 52 is about ``ela.api`` only.
        "the-executor-mints-the-result",
        "results-are-minted-by-the-core",
        "executive/executor.py",
        "from ela.domain import ExecutionResult\n"
        "def mint(**fields):\n"
        "    return ExecutionResult(**fields)\n",
        "",
    ),
    Case(
        # Naming the class is not building it: an annotation carries no assignment anywhere.
        "an-assignment-only-named",
        "assignments-built-only-by-the-assigner",
        "executive/runner.py",
        "from ela.domain import Assignment\ndef out(held: Assignment) -> Assignment:\n"
        "    return held\n",
        "",
    ),
    Case(
        # The shape M6.1b actually uses: the stored row, with the declared half replaced and
        # nothing else named — so the four fields the heartbeat owns travel through untouched
        # without this module ever mentioning one of them.
        "the-refresh-replaces-only-the-declared-half",
        "a-refresh-touches-only-what-is-declared",
        "devices/refresh.py",
        "from ela.domain import Device\n"
        "def refreshed(current: Device, change: dict[str, object]) -> Device:\n"
        "    return Device.model_validate({**current.model_dump(), **change})\n",
        "",
    ),
    Case(
        # The shape M11.3 actually uses: the voice holds the bytes for as long as it takes to hand
        # them over, and the file — the one with no name — is made on the other side of the door.
        "the-voice-hands-the-audio-to-the-spawner",
        "the-voice-leaves-no-named-file",
        "infrastructure/machine/speech.py",
        "from ela.infrastructure.machine.darwin import spawn_with_audio\n"
        "async def play(audio: bytes) -> int:\n"
        '    code, _ = await spawn_with_audio(["/usr/bin/afplay"], audio, 60.0)\n'
        "    return code\n",
        "",
    ),
    Case(
        "the-voice-may-read-a-file",
        "the-voice-leaves-no-named-file",
        "tools/voice_online.py",
        'def read() -> bytes:\n    with open("/etc/hostname", "rb") as handle:\n'
        "        return handle.read()\n",
        "",
    ),
    Case(
        # The door, open exactly as wide as it was opened: an HTTP client aimed at the one host
        # that was declared. Anything else about this module is still shut.
        "the-voice-adapter-may-hold-an-http-client",
        "the-voice-goes-only-where-it-is-declared",
        "providers/elevenlabs/provider.py",
        "import httpx\n"
        'ELEVENLABS_API = "https://api.elevenlabs.io"\n'
        "async def speak(voice_id: str) -> bytes:\n"
        "    async with httpx.AsyncClient() as client:\n"
        '        answer = await client.post(f"{ELEVENLABS_API}/v1/text-to-speech/{voice_id}")\n'
        "    return answer.content\n",
        "",
    ),
    Case(
        "the-audition-chooses-a-voice-and-a-model",
        "the-audition-speaks-only-the-repositorys-words",
        "infrastructure/machine/audition.py",
        'PHRASES = ("No, questa non è una buona idea.",)\n'
        "async def run(voice_id: str, model: str) -> tuple[str, ...]:\n"
        "    return PHRASES\n",
        "",
    ),
    Case(
        "a-placement-that-names-nobody",
        "placement-builders",
        "executive/waiting.py",
        "from ela.devices import PlacementDecision\n"
        "def go(req):\n"
        "    return PlacementDecision(created_at=None, task_id=None, step_id=None,\n"
        "                             requirements=req, device=None, scores=(), reason='wait')\n",
        "",
    ),
    Case(
        "the-orchestrator-names-a-device",
        "placement-builders",
        "devices/second.py",
        "from ela.devices.orchestrator import PlacementDecision\n"
        "def go(node, req):\n"
        "    return PlacementDecision(created_at=None, task_id=None, step_id=None,\n"
        "                             requirements=req, device=node, scores=(), reason='ok')\n",
        "",
    ),
    Case(
        "the-scheme-may-be-compared-in-plain-sight",
        "constant-time-token",
        "api/security.py",
        "import secrets\n"
        "SCHEME = 'bearer'\n"
        "def authorized(header, token):\n"
        "    scheme, _, presented = header.partition(' ')\n"
        "    if scheme.lower() != SCHEME:\n        return False\n"
        "    return secrets.compare_digest(presented.strip().encode(), token.encode())\n",
        "",
    ),
    Case(
        "cli-serve-imports-the-api",
        "cli-over-the-api",
        "cli/serve.py",
        "from ela.api import server\n",
        "",
    ),
    Case(
        "cli-reads-the-settings",
        "cli-over-the-api",
        "cli/client.py",
        "from ela.composition.settings import ApiSettings\n",
        "",
    ),
    Case(
        "cli-imports-a-sibling",
        "cli-over-the-api",
        "cli/output.py",
        "from ela.cli.client import connect\n",
        "",
    ),
    Case(
        "tools-import-the-router-port",
        "tools-routing-isolation",
        "tools/model.py",
        "from ela.ports import ModelRouterPort\n",
        "",
    ),
    Case(
        "availability-inside-devices",
        "device-availability-readers",
        "devices/policy.py",
        "def usable(device):\n    return device.availability == 'ONLINE'\n",
        "",
    ),
    Case(
        "device-port-in-the-registry",
        "device-port-readers",
        "devices/store.py",
        "from ela.ports import DeviceRegistryPort\n",
        "",
    ),
    Case(
        "devices-import-ports-and-domain",
        "devices-isolation",
        "devices/placement.py",
        "from ela.domain import Device\nfrom ela.ports import AuditLog\n",
        "",
    ),
    Case(
        "runner-calls-the-executor",
        "tool-execute-callers",
        "executive/runner.py",
        "class R:\n"
        "    async def run(self, t, s, d):\n"
        "        return await self._executor.execute(t, s, device_id=d)\n",
        "",
    ),
    Case(
        "anthropic-inside-its-adapter",
        "anthropic-import-isolation",
        "providers/anthropic/other.py",
        "import anthropic\nfrom anthropic import AsyncAnthropic\n",
        "",
    ),
    Case(
        "the-adapter-package-is-not-the-library",
        "anthropic-import-isolation",
        "providers/registry.py",
        "from ela.providers.anthropic import AnthropicProvider\n",
        "",
    ),
    Case(
        "the-composition-root-names-the-concretes",
        "concrete-names",
        "composition/wiring.py",
        "from ela.infrastructure.persistence import SqlAuditLog\n"
        "from ela.providers.anthropic import anthropic_provider\n",
        "",
    ),
    Case(
        "an-adapter-may-import-its-neighbours",
        "concrete-names",
        "infrastructure/persistence/extra.py",
        "from ela.infrastructure.persistence import make_engine\n",
        "",
    ),
    Case(
        "the-api-answers-approvals",
        "approval-responders",
        "api/approvals.py",
        "async def yes(store, a):\n"
        "    return await store.respond(a, status=1, responded_by='x', now=0)\n",
        "",
    ),
    Case(
        "engine-complete-is-not-a-provider",
        "provider-complete-callers",
        "executive/closer.py",
        "class R:\n"
        "    async def close(self, t, r):\n"
        "        return await self._engine.complete(t, r)\n",
        "",
    ),
    Case(
        "defining-complete-is-not-calling-it",
        "provider-complete-callers",
        "providers/echo.py",
        "class P:\n    async def complete(self, request):\n        return request\n",
        "",
    ),
    Case(
        "audit-targets-not-arguments",
        "audit-arguments",
        "executive/trace.py",
        "from ela.domain import AuditEvent\n"
        "def event(i, n, t, targets):\n"
        "    return AuditEvent(id=i, created_at=n, event_type=t, "
        'payload={"targets": list(targets)})\n',
        "",
    ),
    Case(
        "arguments-outside-an-audit-event",
        "audit-arguments",
        "executive/pipeline.py",
        "async def call(tool, decision, arguments):\n"
        "    return await tool.execute(decision, arguments)\n",
        "",
    ),
    Case("domain-stdlib-pydantic", "domain", "domain.py", "import enum\nimport pydantic\n", ""),
    Case(
        "the-api-answers-questions",
        "question-answered-only-by-the-user",
        "api/questions.py",
        "async def said(store, one, now):\n"
        "    await store.record_answer(one, answer='x', answered_by='x', now=now)\n",
        "",
    ),
    Case(
        "the-user-s-door-builds-them",
        "the-user-s-words-are-said-at-one-door",
        "api/projects.py",
        "from ela.domain import PlanApproved\n"
        "def go(mark):\n    return PlanApproved(fingerprint=mark, by='user')\n",
        "",
    ),
    Case(
        "a-yes-is-looked-for",
        "the-user-s-words-are-said-at-one-door",
        "executive/reading.py",
        "from ela.domain import ChangeAsked, PlanApproved\n"
        "def go(story, fact) -> PlanApproved | None:\n"
        "    found: PlanApproved | None = story.last(PlanApproved)\n"
        "    return found if isinstance(fact, ChangeAsked | PlanApproved) else None\n",
        "",
    ),
    Case(
        "ela-stops-a-project",
        "the-user-s-words-are-said-at-one-door",
        "executive/stopping.py",
        "from ela.domain import ProjectHalted\n"
        "def go():\n    return ProjectHalted(by='the stop of its task')\n",
        "",
    ),
    Case(
        "the-domain-defines-them",
        "the-user-s-words-are-said-at-one-door",
        "domain.py",
        "class PlanApproved: ...\nclass ModelChosen: ...\n"
        "ProjectFact = PlanApproved | ModelChosen\n",
        "",
    ),
    Case(
        "the-adapter-reads-the-key-of-github",
        "github-is-reached-by-one-adapter",
        "infrastructure/github/again.py",
        "from ela.infrastructure.github.key import read_key\n"
        "class GitHubHost:\n    def go(self, path):\n        return read_key(path)\n",
        "",
    ),
    Case(
        # The name of a place in the tool that asks, and a workflow that somebody reads: neither is
        # a road to GitHub.
        "a-place-that-is-named-like-github",
        "github-is-reached-by-one-adapter",
        "tools/github.py",
        "from ela.infrastructure.github.workflows import workflow_of\n"
        "PLACE = 'github.com/me/page'\n"
        "def go(one):\n    return workflow_of(one)\n",
        "",
    ),
    Case(
        "whether-a-workflow-starts-at-a-push",
        "github-is-reached-by-one-adapter",
        "executive/remote.py",
        "def go(one):\n    return one.push\n",
        "",
    ),
    Case(
        "the-tool-hands-on-what-a-step-says-as-it-is",
        "what-a-step-says-of-github-is-only-compared",
        "tools/github.py",
        "def go(self, arguments):\n"
        "    place = of_github_place(arguments)\n"
        "    if place is None:\n        return None\n"
        "    project, repository, branch = place\n"
        "    return self._work.may_go(project, Agreed(repository, branch))\n",
        "",
    ),
    Case(
        "what-a-step-says-is-held-against-the-facts",
        "what-a-step-says-of-github-is-only-compared",
        "executive/holding.py",
        "from ela.ports import Agreed\n"
        "def go(on, yes: Agreed | None):\n"
        "    return yes is not None and (yes.repository, yes.branch) == (on.name, on.branch)\n",
        "",
    ),
    Case(
        "question-store-defines-the-answer",
        "question-answered-only-by-the-user",
        "infrastructure/persistence/asked.py",
        "class S:\n    async def record_answer(self, one, *, answer, answered_by, now): ...\n",
        "",
    ),
    Case(
        "approval-store-defines-respond",
        "approval-responders",
        "infrastructure/persistence/answers.py",
        "class S:\n"
        "    async def respond(self, a, *, status, responded_by, now):\n"
        "        return a\n",
        "",
    ),
    Case("ports-domain", "ports", "ports.py", "from ela.domain import Task\nimport typing\n", ""),
    Case("ports-domain-relative", "ports", "ports.py", "from . import domain\n", ""),
    Case("infra-providers", "infra-libraries", "providers/claude.py", "import anthropic\n", ""),
    Case("infra-api", "infra-libraries", "api/app.py", "from fastapi import FastAPI\n", ""),
    Case(
        "infra-infrastructure",
        "infra-libraries",
        "infrastructure/db.py",
        "import sqlalchemy\n",
        "",
    ),
    Case("core-domain", "core-isolation", "tasks/state.py", "from ela.domain import Task\n", ""),
    Case("core-tools-providers", "core-isolation", "tools/shell.py", "import ela.providers\n", ""),
    Case(
        "state-task-created",
        "state-changes",
        "tasks/engine.py",
        "from ela.domain import Task, TaskState\n"
        "t = Task(id=i, created_at=now, goal='g', state=TaskState.CREATED)\n"
        'u = t.model_copy(update={"goal": "other"})\n',
        "",
    ),
    Case(
        "testing-self-import",
        "testing-isolation",
        "testing/extra.py",
        "from ela.testing import fakes\n",
        "",
    ),
    Case(
        "testing-imports-ports",
        "testing-imports",
        "testing/extra.py",
        "import asyncio\nfrom ela.domain import Task\nfrom ela.ports import Clock\n",
        "",
    ),
    Case(
        "infra-alembic-in-infrastructure",
        "infra-libraries",
        "infrastructure/migrate.py",
        "import alembic\nimport aiosqlite\n",
        "",
    ),
    Case(
        "state-mapper-rehydrates",
        "state-changes",
        "infrastructure/persistence/mappers.py",
        "from ela.domain import Task, TaskState\n"
        "def load(row):\n"
        "    return Task(id=row.id, created_at=row.created_at, goal=row.goal, "
        "state=TaskState(row.state))\n",
        "",
    ),
    Case(
        "finished-at-mapper-rehydrates",
        "state-changes",
        "infrastructure/persistence/mappers.py",
        "from ela.domain import Task, TaskState\n"
        "def load(row):\n"
        "    return Task(id=row.id, created_at=row.created_at, goal=row.goal, "
        "state=TaskState(row.state), finished_at=row.finished_at)\n",
        "",
    ),
    Case(
        "finished-at-none-at-birth",
        "state-changes",
        "tasks/engine.py",
        "from ela.domain import Task, TaskState\n"
        "t = Task(id=i, created_at=now, goal='g', state=TaskState.CREATED, finished_at=None)\n",
        "",
    ),
    Case(
        "mapper-imports-orm-module",
        "orm-separation",
        "infrastructure/persistence/bridge.py",
        "from ela.domain import Task\nfrom ela.infrastructure.persistence.orm import TaskRow\n",
        "",
    ),
    Case(
        "repository-imports-sqlalchemy",
        "orm-separation",
        "infrastructure/persistence/repo.py",
        "from sqlalchemy import select\nfrom sqlalchemy.ext.asyncio import AsyncSession\n"
        "from ela.domain import Task\n",
        "",
    ),
    Case(
        "orm-without-domain",
        "orm-separation",
        "infrastructure/persistence/rows.py",
        "from sqlalchemy.orm import DeclarativeBase\nfrom ela.ports import NotFoundError\n",
        "",
    ),
    Case(
        "audit-adapter-begin-immediate",
        "audit-append-only",
        "infrastructure/persistence/audit_log.py",
        "from sqlalchemy import select, text\n"
        "LOCK = text('BEGIN IMMEDIATE')\n"
        "def head(session):\n    return session.scalar(select(1))\n",
        "",
    ),
    Case(
        "task-repository-uses-update",
        "audit-append-only",
        "infrastructure/persistence/task_repository.py",
        "from sqlalchemy import update\n",
        "",
    ),
    Case(
        "state-machine-imported-by-engine",
        "state-machine-callers",
        "tasks/engine2.py",
        "from ela.tasks.state_machine import transition\nfrom . import state_machine\n",
        "",
    ),
    Case(
        "task-errors-imported-by-executive",
        "state-machine-callers",
        "executive/planner.py",
        "from ela.tasks.errors import TaskError\nfrom ela.tasks import errors\n",
        "",
    ),
    Case(
        "step-event-built-by-engine",
        "step-event-writers",
        "tasks/engine2.py",
        "from ela.domain import TaskEvent, TaskEventType\n"
        "e = TaskEvent(id=i, created_at=n, task_id=t, event_type=TaskEventType.STEP_FAILED, "
        "step_id=s)\n",
        "",
    ),
    Case(
        "note-event-built-by-executive",
        "step-event-writers",
        "executive/orchestrator.py",
        "from ela.domain import TaskEvent, TaskEventType\n"
        "e = TaskEvent(id=i, created_at=n, task_id=t, event_type=TaskEventType.NOTE)\n"
        "f = TaskEvent(id=i, created_at=n, task_id=t, event_type=kind)\n",
        "",
    ),
    Case(
        "permissions-imports-domain-ports-jsonschema",
        "permissions-imports",
        "permissions/extra.py",
        "import json\nimport jsonschema\nfrom jsonschema import Draft202012Validator\n"
        "from ela.domain import CapabilitySpec\nfrom ela.ports import NotFoundError\n"
        "from ela.permissions import capabilities\nfrom . import errors\n",
        "",
    ),
    Case(
        "decision-allowed-by-the-guardian",
        "decision-builders",
        "permissions/guardian2.py",
        "from ela.domain import PermissionDecision, PermissionOutcome\n"
        "d = PermissionDecision(id=i, created_at=n, capability_id=c, "
        "outcome=PermissionOutcome.ALLOWED, risk=r, reason='ok')\n",
        "",
    ),
    Case(
        "decision-allowed-by-the-fake",
        "decision-builders",
        "testing/extra.py",
        "from ela.domain import PermissionDecision, PermissionOutcome\n"
        "def table(i, n, c, r, outcome):\n"
        "    return PermissionDecision(id=i, created_at=n, capability_id=c, "
        "outcome=outcome, risk=r, reason='table')\n",
        "",
    ),
    Case(
        "decision-denied-by-executive",
        "decision-builders",
        "executive/loop.py",
        "import ela.domain\nfrom ela.domain import PermissionDecision, PermissionOutcome\n"
        "d = PermissionDecision(id=i, created_at=n, capability_id=c, "
        "outcome=PermissionOutcome.DENIED, risk=r, reason='no')\n"
        "e = ela.domain.PermissionDecision(id=i, created_at=n, capability_id=c, "
        "outcome='DENIED', risk=r, reason='no')\n"
        'f = d.model_copy(update={"reason": "still no"})\n',
        "",
    ),
    Case(
        "authorization-built-by-permissions",
        "authorization-builders",
        "permissions/policy.py",
        "from ela.domain import Authorization\n"
        "def grant(i, n, c):\n"
        "    return Authorization(id=i, created_at=n, capability_id=c, granted_by='policy')\n",
        "",
    ),
    Case(
        "authorization-copied-without-widening",
        "authorization-builders",
        "executive/loop.py",
        "from ela.domain import AuthorizationId\n"
        'def relabel(a, i):\n    return a.model_copy(update={"metadata": {"seen": True}})\n'
        "def key(a):\n    return AuthorizationId(a.id)\n",
        "",
    ),
    Case(
        "decide-called-by-the-guardian",
        "decide-callers",
        "permissions/guardian2.py",
        "class G:\n"
        "    async def authorize(self, spec, args):\n"
        "        return self.decide(spec, args)\n",
        "",
    ),
    Case(
        "decide-defined-by-the-fake",
        "decide-callers",
        "testing/extra.py",
        "class FakeG:\n"
        "    def decide(self, spec, args):\n"
        "        return decide_table(spec, args)\n",
        "",
    ),
    Case(
        "tool-executed-by-the-executor",
        "tool-execute-callers",
        "executive/executor.py",
        "async def run(tool, decision, args):\n    return await tool.execute(decision, args)\n",
        "",
    ),
    Case(
        "sql-executed-by-persistence",
        "tool-execute-callers",
        "infrastructure/persistence/repo.py",
        "from sqlalchemy import select\n"
        "async def head(session, cursor):\n"
        "    await session.execute(select(1))\n"
        "    cursor.execute('PRAGMA foreign_keys=ON')\n",
        "",
    ),
    Case(
        "execute-defined-by-a-tool",
        "tool-execute-callers",
        "tools/extra.py",
        "class T:\n"
        "    async def execute(self, decision, arguments):\n"
        "        return run(decision, arguments)\n",
        "",
    ),
    Case(
        "step-completed-by-the-executor",
        "step-completers",
        "executive/executor.py",
        "async def run(engine, t, s, r):\n    return await engine.complete_step(t, s, r)\n",
        "",
    ),
    Case(
        "complete-step-defined-by-the-engine",
        "step-completers",
        "tasks/engine2.py",
        "class E:\n    async def complete_step(self, t, s, r):\n        return r\n",
        "",
    ),
    Case(
        "verifier-reads-only",
        "verifier-read-only",
        "tools/verifiers.py",
        "import os\n"
        "def r(p):\n"
        "    d = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)\n"
        "    with os.fdopen(d, 'rb') as h:\n"
        "        return h.read()\n"
        "def s(p):\n"
        "    with open(p, 'rb') as h, open(p) as g:\n"
        "        return h.read() + g.read()\n"
        "def t(p):\n"
        "    return os.lstat(p).st_mode, os.fstat(3)\n",
        "",
    ),
    Case(
        "writes-outside-the-verifiers-module",
        "verifier-read-only",
        "tools/extra.py",
        "import os\ndef w(p):\n    os.unlink(p)\n",
        "",
    ),
    Case(
        # The other direction, since M12.2: the envelope a node delivers carries what its tool
        # produced *in*, and the entity is still minted by the executor alone (rule 52).
        "the-envelope-that-carries-it-in",
        "tool-output-readers",
        "api/schemas.py",
        "from pydantic import BaseModel\nclass WorkResultIn(BaseModel):\n    output: dict\n",
        "",
    ),
    Case(
        "the-one-model-that-carries-the-output",
        "tool-output-readers",
        "api/schemas.py",
        "from pydantic import BaseModel\n"
        "class ExecutionResultOut(BaseModel):\n"
        "    output: dict\n"
        "    @classmethod\n"
        "    def of(cls, result):\n"
        "        return cls(output=result.output)\n",
        "",
    ),
    Case(
        "path-classification-reads-only",
        "verifier-read-only",
        "tools/paths.py",
        "from pathlib import Path\n"
        "def c(root, p):\n"
        "    t = Path(root) / p\n"
        "    return t.resolve(), t.is_symlink(), t.lstat().st_mode\n",
        "",
    ),
    Case(
        "the-adapter-may-reach-the-machine",
        "machine-access-in-one-place",
        "infrastructure/machine/extra.py",
        "import ctypes\n",
        "",
    ),
    Case(
        # The guard is not decoration: it is what makes this file a *child*, so without it the
        # rule would have nothing to read and this case would pass for the wrong reason.
        "the-probe-may-use-the-standard-library",
        "perception-children-import-only-stdlib",
        "infrastructure/machine/probe.py",
        "import ctypes\nimport json\n"
        + "import sys\nif __name__ == '__main__':\n    sys.exit(0)\n",
        "",
    ),
    Case(
        # The same choice as a statement: two arcs the gate measures, and a direction nobody
        # proves is a direction the gate refuses. This is the shape the rule pushes you into.
        "the-wiring-may-choose-in-an-if",
        "platform-choice-is-a-statement",
        "composition/wiring.py",
        "import platform\n"
        "from ela.infrastructure.machine import DarwinProbe, UnsupportedProbe\n"
        "def probe():\n"
        '    if platform.system() == "Darwin":\n'
        "        return DarwinProbe()\n"
        "    return UnsupportedProbe()\n",
        "",
    ),
    Case(
        # The rule reads the *condition*, not the branches: this ternary answers "was an argument
        # given", which every runner takes both ways, and it is what ela.devices.local really
        # writes. A rule that flagged it would be a rule about ternaries.
        "a-default-that-happens-to-be-the-platform-is-not-a-platform-choice",
        "platform-choice-is-a-statement",
        "devices/defaulting.py",
        "import platform\n"
        "def system(given: str | None) -> str:\n"
        "    return platform.system() if given is None else given\n",
        "",
    ),
    Case(
        "the-adapter-may-name-the-primitives",
        "machine-adapter-decides-nothing",
        "infrastructure/machine/plain.py",
        "from ela.domain import ProbeFamily, RawObservation\n",
        "",
    ),
    Case(
        # Rule 35 is not a rule about tools: ``ela.tools.model`` names the router on purpose and
        # must. It is a rule about the two modules that have the user's screen in their hands.
        "another-tool-may-still-reach-the-router",
        "content-stays-on-the-machine",
        "tools/model.py",
        "from ela.routing import ModelRouter\n",
        "",
    ),
    Case(
        # Rule 66: the route of the creation mints, saves and revokes — the one place that may.
        "the-route-mints-saves-and-revokes-a-policy",
        "a-policy-is-born-at-its-route",
        "api/policies.py",
        "from ela.permissions import authorization_from_policy\n"
        "async def create(ela, request, now, i):\n"
        "    grant = authorization_from_policy(\n"
        "        request, catalogue=ela.capabilities, granted_by='x', now=now, authorization_id=i\n"
        "    )\n"
        "    await ela.authorizations.grant(grant)\n"
        "    await ela.authorizations.revoke(grant.id, at=now)\n",
        "",
    ),
    Case(
        # Rule 66: the executor saves the grant a yes minted, bound in the same function.
        "the-executor-saves-the-grant-of-a-yes",
        "a-policy-is-born-at-its-route",
        "executive/executor.py",
        "from ela.permissions import authorization_from_approval\n"
        "class X:\n"
        "    async def run(self, approval, task, step, spec, now, i):\n"
        "        grant = authorization_from_approval(\n"
        "            approval, task=task, step=step, capability=spec, now=now, authorization_id=i\n"
        "        )\n"
        "        await self._authorizations.grant(grant)\n",
        "",
    ),
    Case(
        # Rule 66 filters on the receiver: revoking a node is the registry's, not a policy's.
        "a-node-is-revoked-where-nodes-are",
        "a-policy-is-born-at-its-route",
        "api/nodes.py",
        "async def revoke(ela, device_id, actor):\n"
        "    return await ela.devices.revoke(device_id, by=actor)\n",
        "",
    ),
    Case(
        # Rule 76: a module that names Model without building one — a type, an import.
        "a-model-named-and-not-built",
        "a-model-is-born-in-models",
        "providers/anthropic/elsewhere.py",
        "from dataclasses import replace\n"
        "from ela.providers.anthropic.models import MODELS, Model\n"
        "def window(model: Model) -> int:\n"
        "    return model.context_window\n"
        "FIRST: Model = MODELS['claude-opus-5-6']\n",
        "",
    ),
    Case(
        # Rule 76: the copy of a dataclass in a module that does not import Model.
        "a-copy-without-a-model",
        "a-model-is-born-in-models",
        "tools/elsewhere.py",
        "from dataclasses import dataclass, replace\n"
        "@dataclass(frozen=True)\n"
        "class Point:\n"
        "    x: int\n"
        "MOVED = replace(Point(1), x=2)\n",
        "",
    ),
    Case(
        # Rule 75: a docstring, and the documentation under an assignment, are not sentences of
        # the product: the program never uses them.
        "documentation-may-say-uv-run-ela",
        "the-product-calls-itself-ela",
        "tools/sentences.py",
        '"""Measured with `uv run ela serve`."""\n'
        "LIMIT = 3\n"
        '"""As `uv run ela diagnostics` showed it."""\n'
        "def f() -> None:\n"
        '    """`uv run ela task list`."""\n',
        "",
    ),
    Case(
        # Rule 75: another program run by uv is not ELA's command.
        "another-program-run-by-uv",
        "the-product-calls-itself-ela",
        "tools/sentences.py",
        'INSTALL = "uv run playwright install --only-shell chromium"\n',
        "",
    ),
    Case(
        # Rule 74: the terminal's module holds the launcher — the one capability that launches.
        "the-terminal-holds-the-launcher",
        "a-program-is-launched-by-the-terminal",
        "tools/terminal.py",
        "from ela.ports import CommandLauncher\n",
        "",
    ),
    Case(
        # Rule 74: an adapter of the machine implements the launcher; it is not a tool.
        "an-adapter-implements-the-launcher",
        "a-program-is-launched-by-the-terminal",
        "infrastructure/machine/launcher.py",
        "from ela.ports import CommandLauncher\n",
        "",
    ),
    Case(
        # Rule 67: the room is where the word about an open session is built.
        "the-room-attests-an-open-session",
        "the-room-s-word-is-the-room-s",
        "executive/sessions.py",
        "from ela.domain import SessionCover\n"
        "def attest(session, live):\n"
        "    return SessionCover(\n"
        "        session=session, task_id=live.task_id,\n"
        "        capability_id=live.capability, sites=live.sites,\n"
        "    )\n",
        "",
    ),
    Case(
        # Rule 73: a page is given one payload of bytes, written where it is given.
        "an-adapter-gives-a-page-the-bytes-and-the-name",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/browser.py",
        "async def give(page, file):\n"
        "    await page.locator('#f').set_input_files(\n"
        "        {'name': file.name, 'mimeType': file.type, 'buffer': file.data}\n"
        "    )\n",
        "",
    ),
    Case(
        # Rule 73: the door closed, and open on one folder under a name of the browser's.
        "the-door-is-closed-and-opened-on-a-folder",
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "infrastructure/machine/browser.py",
        "async def door(session, into):\n"
        "    await session.send('Browser.setDownloadBehavior', {'behavior': 'deny'})\n"
        "    await session.send(\n"
        "        'Browser.setDownloadBehavior',\n"
        "        {'behavior': 'allowAndName', 'downloadPath': into, 'eventsEnabled': True},\n"
        "    )\n",
        "",
    ),
    Case(
        # Rule 72: the composition root hands the vault's program to its adapter and its door.
        "the-root-hands-the-vault-s-program-to-its-adapter-and-door",
        "the-vault-s-program-is-its-adapter-s",
        "composition/root.py",
        "async def built(settings, BitwardenVault, VaultDoor):\n"
        "    declared = settings.accounts.vault_program\n"
        "    vault = BitwardenVault(declared)\n"
        "    return await VaultDoor.fixed(vault, declared)\n",
        "",
    ),
    Case(
        # Rule 72: and to the terminal's table, which refuses it at every launch — built in a
        # thread, inside a lambda: the call that is handed the program is the table's own.
        "the-root-tells-the-terminal-s-table-the-vault-s-program",
        "the-vault-s-program-is-its-adapter-s",
        "composition/root.py",
        "import asyncio\n"
        "async def built(settings, Programs):\n"
        "    vault_s = settings.accounts.vault_program\n"
        "    return await asyncio.to_thread(\n"
        "        lambda: Programs.fixed(settings.terminal.programs, never=vault_s)\n"
        "    )\n",
        "",
    ),
    Case(
        # Rule 69: the composition root hands the folder to the adapter, under another name.
        "the-root-hands-the-folder-to-the-adapter",
        "the-profile-s-folder-is-its-adapter-s",
        "composition/root.py",
        "def handed(settings, adapter):\n"
        "    return adapter(profile=settings.accounts.browser_profile_dir)\n",
        "",
    ),
    Case(
        # Rule 69: the adapter holds a folder it was given, and names no setting.
        "the-adapter-holds-the-folder-it-was-given",
        "the-profile-s-folder-is-its-adapter-s",
        "infrastructure/machine/account.py",
        "class Chrome:\n    def __init__(self, profile):\n        self._profile = profile\n",
        "",
    ),
    Case(
        # Rule 68: the adapter that types a password into a page opens the secret that carries it.
        "the-browser-s-adapter-opens-a-secret",
        "a-secret-is-opened-only-by-an-adapter",
        "infrastructure/machine/account.py",
        "async def fill_secret(page, selector, value):\n"
        "    await page.fill(selector, value.reveal())\n",
        "",
    ),
    Case(
        # Rule 70: the gate asks to be told of the requests, and answers each: it sends none.
        "the-gate-is-told-and-answers",
        "the-gate-looks-and-does-not-redo",
        "infrastructure/machine/browser.py",
        "async def judged(session, event):\n"
        "    await session.send('Fetch.enable', {'patterns': []})\n"
        "    await session.send('Fetch.failRequest', {'requestId': event['requestId']})\n",
        "",
    ),
    Case(
        # Rule 70: ``route`` is a model's router too — outside the adapter it is not the gate's.
        "a-tool-asks-the-router-of-the-models",
        "the-gate-looks-and-does-not-redo",
        "tools/model.py",
        "async def routed(router, request):\n    return await router.route(request)\n",
        "",
    ),
    Case(
        # Rule 68: a fake stands in for an adapter, and does what it does.
        "a-fake-opens-a-secret",
        "a-secret-is-opened-only-by-an-adapter",
        "testing/fakes.py",
        "def filled(value):\n    return value.reveal()\n",
        "",
    ),
)
CASES = VIOLATIONS + ALLOWED


def copy_package(destination: Path) -> Path:
    """Copy ``src/ela`` under ``destination/src`` and return the copied package root."""
    pkg_root = destination / "src" / "ela"
    shutil.copytree(PACKAGE_ROOT, pkg_root, ignore=shutil.ignore_patterns("__pycache__"))
    return pkg_root


def apply(case: Case, pkg_root: Path) -> None:
    """Write the case's module into the copied package, creating packages as needed."""
    target = pkg_root / case.path
    package_dir = target.parent
    package_dir.mkdir(parents=True, exist_ok=True)
    for directory in [package_dir, *package_dir.parents]:
        if directory == pkg_root:
            break
        (directory / "__init__.py").touch()
    target.write_text(case.source, encoding="utf-8")
