"""Every implementation of every port that the contract tests must run on.

The fakes are registered here today; a real adapter (SQLite repository, the capability catalogue,
the Guardian, a Claude provider) is registered here the day it exists, and from then on it passes
the same contract tests as the fake or ``make check`` fails. ``tests/contracts/test_protocols.py``
also checks that every port has at least one implementation.
"""

from __future__ import annotations

import asyncio
import platform
import shutil
import tempfile
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import cast
from weakref import WeakKeyDictionary

from anthropic import AsyncAnthropic
from sqlalchemy.ext.asyncio import AsyncEngine

from ela.composition import SystemClock, UuidGenerator
from ela.composition.root import BROWSER_CLOSE_GRACE_SECONDS as CLOSING
from ela.devices import DeviceRegistry, LocalHeartbeat, period_of
from ela.domain import Actor, ActorKind, CapabilityId, ProjectId, RiskLevel
from ela.executive import StopOfTask
from ela.executive.pages import PageRoom
from ela.executive.projects import ProjectRoom
from ela.executive.ringing import UserSeen
from ela.executive.sessions import SessionRoom
from ela.executive.spending import SpendingGate
from ela.infrastructure.github import GitHubHost
from ela.infrastructure.machine import (
    AccountChrome,
    BitwardenVault,
    ClaudeAgentSession,
    DarwinListening,
    DarwinProbe,
    DiskMemoryFiles,
    PlaywrightBrowser,
    ProcessGroupLauncher,
    SaySpeechCommand,
    ScreenCaptureCommand,
    UnsupportedListening,
    UnsupportedProbe,
    UnsupportedScreenCapture,
    UnsupportedSpeech,
    UnsupportedTextRecognition,
    VisionTextRecognition,
)
from ela.infrastructure.machine.fences.looks import has_a_key
from ela.infrastructure.machine.fences.session import FencedProjectSession
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.infrastructure.persistence import (
    SqlApprovalStore,
    SqlAssignmentStore,
    SqlAuditLog,
    SqlAuthorizationStore,
    SqlDeviceRegistry,
    SqlEnrollmentStore,
    SqlExecutionResultStore,
    SqlMemoryIdentity,
    SqlMemoryYesStore,
    SqlProjectStore,
    SqlQuestionStore,
    SqlTaskRepository,
    make_engine,
)
from ela.infrastructure.persistence.orm import Base
from ela.memory import MemoryRoom
from ela.node.runner import NEVER_STOPPED
from ela.permissions import CapabilityRegistry, PermissionGuardian
from ela.ports import (
    AccountBrowser,
    AgentSession,
    ApprovalStore,
    AssignmentStore,
    AuditLog,
    AuthorizationStore,
    AuthorizingGuardianPort,
    Bell,
    Browser,
    CapabilityRegistryPort,
    Clock,
    CodeHost,
    CommandLauncher,
    DeviceRegistryPort,
    EnrollmentStore,
    ExecutionResultStore,
    Gestures,
    IdGenerator,
    ListeningPort,
    LocalBeat,
    MemoryFiles,
    MemoryIdentity,
    MemoryYesStore,
    ModelGateway,
    ModelProvider,
    ModelRouterPort,
    PerceptionProbe,
    PermissionGuardianPort,
    ProjectSession,
    ProjectStore,
    ProjectWork,
    ProviderRegistryPort,
    QuestionStore,
    References,
    ScreenCapturePort,
    SpeechPort,
    TaskPages,
    TaskRepository,
    TaskStop,
    TextRecognitionPort,
    ToolPort,
    ToolRegistryPort,
    Vault,
    VerifierPort,
    VerifierRegistryPort,
)
from ela.providers import ProviderRegistry
from ela.providers.anthropic import (
    AnthropicGateway,
    AnthropicProvider,
    AnthropicSettings,
    anthropic_provider,
)
from ela.providers.ntfy import BELL_TIMEOUT_SECONDS, DEFAULT_NTFY_URL, NtfyBell
from ela.routing import ModelRouter
from ela.tasks.engine import TaskEngine
from ela.testing.fakes import (
    FakeAccountBrowser,
    FakeAgentSession,
    FakeApprovalStore,
    FakeAssignmentStore,
    FakeAuditLog,
    FakeAuthorizationStore,
    FakeBell,
    FakeBrowser,
    FakeCapabilityRegistry,
    FakeClock,
    FakeCodeHost,
    FakeDeviceRegistry,
    FakeEnrollmentStore,
    FakeExecutionResultStore,
    FakeIdGenerator,
    FakeLauncher,
    FakeListening,
    FakeLocalBeat,
    FakeMemoryIdentity,
    FakeMemoryYesStore,
    FakeModelGateway,
    FakeModelProvider,
    FakeModelRouter,
    FakePermissionGuardian,
    FakePower,
    FakeProbe,
    FakeProjectSession,
    FakeProjectStore,
    FakeProjectWork,
    FakeProviderRegistry,
    FakeQuestionStore,
    FakeScreenCapture,
    FakeSpeech,
    FakeStop,
    FakeTaskPages,
    FakeTaskRepository,
    FakeTextRecognition,
    FakeTool,
    FakeToolRegistry,
    FakeVault,
    FakeVerifier,
    FakeVerifierRegistry,
)
from ela.tools import (
    EchoTool,
    EchoVerifier,
    ToolRegistry,
    VerifierRegistry,
    tools_v01,
    verifiers_v01,
)
from ela.tools.memory import MemoryReferences
from tests.domain.examples import CAPABILITY_SPEC, MODEL_COMPLETE, WRITE_NOTE
from tests.providers.support import FakeAnthropic, answer, settings
from tests.routing.support import policy_for, routing_for

Hook = Callable[[object], Awaitable[None]]


@dataclass(frozen=True)
class Implementation:
    """How to build one implementation, plus what to do around it inside the event loop.

    ``make`` is synchronous because ``test_protocols.py`` calls it outside any loop; an adapter
    that needs I/O before use (a schema) or after (closing an engine) gets ``setup``/``teardown``.
    """

    name: str
    make: Callable[[], object]
    setup: Hook | None = None
    teardown: Hook | None = None

    def __str__(self) -> str:
        return self.name


MEMORY_URL = "sqlite:///:memory:"


def _sql_task_repository() -> SqlTaskRepository:
    return SqlTaskRepository(make_engine(MEMORY_URL))


def _sql_authorization_store() -> SqlAuthorizationStore:
    return SqlAuthorizationStore(make_engine(MEMORY_URL))


def _sql_device_registry() -> SqlDeviceRegistry:
    return SqlDeviceRegistry(make_engine(MEMORY_URL))


def _sql_enrollment_store() -> SqlEnrollmentStore:
    return SqlEnrollmentStore(make_engine(MEMORY_URL))


def _sql_approval_store() -> SqlApprovalStore:
    return SqlApprovalStore(make_engine(MEMORY_URL))


def _sql_question_store() -> SqlQuestionStore:
    return SqlQuestionStore(make_engine(MEMORY_URL))


def _sql_project_store() -> SqlProjectStore:
    return SqlProjectStore(make_engine(MEMORY_URL))


def _sql_memory_identity() -> SqlMemoryIdentity:
    return SqlMemoryIdentity(make_engine(MEMORY_URL))


async def _shows_no_folder(folder: Path) -> bool:
    return False


def _memory_references() -> MemoryReferences:
    """Of a memory nobody has begun and nobody has said yes to: there is nothing behind any id."""
    folder = Path(tempfile.gettempdir()) / "ela-contract-memory"
    room = MemoryRoom(
        folder,
        DiskMemoryFiles(folder),
        FakeMemoryIdentity(),
        FakeMemoryYesStore(),
        clock=FakeClock(),
        ids=FakeIdGenerator(),
        has_a_key=has_a_key,
        show=_shows_no_folder,
    )
    return MemoryReferences(room.learning)


def _sql_memory_yes_store() -> SqlMemoryYesStore:
    return SqlMemoryYesStore(make_engine(MEMORY_URL))


def _sql_assignment_store() -> SqlAssignmentStore:
    return SqlAssignmentStore(make_engine(MEMORY_URL))


def _sql_execution_result_store() -> SqlExecutionResultStore:
    return SqlExecutionResultStore(make_engine(MEMORY_URL))


SQL_STORES = (
    SqlTaskRepository,
    SqlAuthorizationStore,
    SqlApprovalStore,
    SqlProjectStore,
    SqlQuestionStore,
    SqlExecutionResultStore,
    SqlDeviceRegistry,
    SqlEnrollmentStore,
    SqlAssignmentStore,
    SqlMemoryIdentity,
    SqlMemoryYesStore,
)
"""The adapters that expose their engine, so the schema can be created and the engine disposed."""


async def _create_all(engine: AsyncEngine) -> None:
    """``create_all`` on the in-memory engine; ``test_migrations.py`` proves it equals ``head``."""
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


def _ntfy_bell() -> NtfyBell:
    """The real adapter, unconfigured: it touches no network until a topic and an address exist."""
    return NtfyBell(topic=None, url=DEFAULT_NTFY_URL, timeout=BELL_TIMEOUT_SECONDS)


async def _create_schema(instance: object) -> None:
    assert isinstance(instance, SQL_STORES)
    await _create_all(instance.engine)


async def _dispose(instance: object) -> None:
    assert isinstance(instance, SQL_STORES)
    await instance.engine.dispose()


class SqlAuditLogHarness:
    """Builds ``SqlAuditLog`` instances and keeps their engines on their behalf.

    The log exposes exactly ``append`` and ``read`` — no ``engine`` property, by contract — so
    the harness remembers which engine each log was built on, to create the schema before the
    test and dispose it after.
    """

    def __init__(self) -> None:
        self._engines: WeakKeyDictionary[SqlAuditLog, AsyncEngine] = WeakKeyDictionary()

    def make(self) -> SqlAuditLog:
        engine = make_engine(MEMORY_URL)
        log = SqlAuditLog(engine)
        self._engines[log] = engine
        return log

    async def setup(self, instance: object) -> None:
        assert isinstance(instance, SqlAuditLog)
        await _create_all(self._engines[instance])

    async def teardown(self, instance: object) -> None:
        assert isinstance(instance, SqlAuditLog)
        await self._engines.pop(instance).dispose()


_audit_logs = SqlAuditLogHarness()


REGISTRY_CATALOGUE = (
    CAPABILITY_SPEC,
    CAPABILITY_SPEC.model_copy(update={"id": MODEL_COMPLETE, "risk": RiskLevel.MEDIUM}),
)
"""What every ``CapabilityRegistryPort`` implementation under contract is built with (ADR 0010)."""


def _fake_registry() -> FakeCapabilityRegistry:
    return FakeCapabilityRegistry(REGISTRY_CATALOGUE)


def _registry() -> CapabilityRegistry:
    return CapabilityRegistry(REGISTRY_CATALOGUE)


def _fake_guardian() -> FakePermissionGuardian:
    return FakePermissionGuardian(FakeClock(), FakeIdGenerator())


def _guardian() -> PermissionGuardian:
    """The real Guardian on the real catalogue class, with fakes for what it does not own."""
    return PermissionGuardian(_registry(), FakeClock(), FakeIdGenerator(), FakeAuditLog())


def _tool() -> FakeTool:
    return FakeTool(WRITE_NOTE, FakeClock(), FakeIdGenerator())


def _echo_tool() -> EchoTool:
    return EchoTool(FakeClock(), FakeIdGenerator())


REGISTRY_TOOLS = (FakeTool(WRITE_NOTE, FakeClock(), FakeIdGenerator()), _echo_tool())
"""What every ``ToolRegistryPort`` implementation under contract is built with (ADR 0013)."""


def _fake_tool_registry() -> FakeToolRegistry:
    return FakeToolRegistry(REGISTRY_TOOLS)


def _tool_registry() -> ToolRegistry:
    return ToolRegistry(REGISTRY_TOOLS)


def _fake_verifier() -> FakeVerifier:
    return FakeVerifier(WRITE_NOTE)


def _echo_verifier() -> EchoVerifier:
    return EchoVerifier()


REGISTRY_VERIFIERS = (FakeVerifier(WRITE_NOTE), _echo_verifier())
"""What every ``VerifierRegistryPort`` implementation under contract is built with (ADR 0014)."""


def _fake_verifier_registry() -> FakeVerifierRegistry:
    return FakeVerifierRegistry(REGISTRY_VERIFIERS)


def _verifier_registry() -> VerifierRegistry:
    return VerifierRegistry(REGISTRY_VERIFIERS)


def _provider() -> FakeModelProvider:
    return FakeModelProvider(FakeClock(), FakeIdGenerator())


def _fake_router() -> FakeModelRouter:
    return FakeModelRouter(provider="fake")


def _router() -> ModelRouter:
    """The real router over a registry that has the provider its table names (ADR 0022 §7)."""
    provider = _provider()
    return ModelRouter(policy_for(provider.name), ProviderRegistry((provider,)))


def _unconfigured_anthropic() -> AnthropicProvider:
    """The real adapter with no credentials: UNAVAILABLE, and still under the same contract."""
    return anthropic_provider(
        FakeClock(),
        FakeIdGenerator(),
        settings=AnthropicSettings(_env_file=None, anthropic_api_key=None),
    )


def _anthropic_on_a_double() -> AnthropicProvider:
    """The real adapter on a client double: the contract holds on the answering path too.

    No network: ``tests/conftest.py`` makes the transports of ``httpx`` and ``httpx2`` unusable for
    every test and every fixture.
    """
    return AnthropicProvider(
        cast(AsyncAnthropic, FakeAnthropic(answer(), repeat=True)),
        clock=FakeClock(),
        ids=FakeIdGenerator(),
        settings=settings(),
    )


class ToolsV01Harness:
    """One implementation per tool of ``tools_v01``, derived instead of listed (ADR 0026 §8).

    Until M9.1 this table named ``EchoTool`` and ``WriteNoteTool`` by hand, and
    ``ModelCompleteTool`` — the tool that carries the user's content off this machine (§57) — was
    simply missing: the one tool whose "no execution without an ``ALLOWED`` decision" had never
    been checked. Listing it too would have fixed today and left the fourth tool to be forgotten
    the same way, so the list is now read from ``tools_v01``.

    Each instance gets its own temporary workspace, as the hand-written harness did: the registry
    builds all three tools at once, so a fresh registry per instance is the cheapest way to hand
    out one tool that owns its root.
    """

    def __init__(self) -> None:
        self._roots: WeakKeyDictionary[object, Path] = WeakKeyDictionary()

    def _registry(self, root: Path) -> ToolRegistry:
        router, providers = routing_for(_provider())
        return tools_v01(
            root=root,
            clock=FakeClock(),
            ids=FakeIdGenerator(),
            router=router,
            providers=providers,
        )

    def capabilities(self) -> tuple[CapabilityId, ...]:
        root = Path(tempfile.mkdtemp(prefix="ela-workspace-"))
        try:
            return tuple(tool.capability_id for tool in self._registry(root).tools())
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def maker(self, capability_id: CapabilityId) -> Callable[[], object]:
        def make() -> object:
            root = Path(tempfile.mkdtemp(prefix="ela-workspace-"))
            tool = self._registry(root).get(capability_id)
            self._roots[tool] = root
            return tool

        return make

    async def teardown(self, instance: object) -> None:
        shutil.rmtree(self._roots.pop(instance, Path(tempfile.gettempdir())), ignore_errors=True)


class VerifiersV01Harness:
    """The mirror of :class:`ToolsV01Harness` for ``verifiers_v01`` (ADR 0026 §8).

    A verifier never creates its root (ADR 0014 §2), so the harness does, as the tool would.
    """

    def __init__(self) -> None:
        self._roots: WeakKeyDictionary[object, Path] = WeakKeyDictionary()

    def capabilities(self) -> tuple[CapabilityId, ...]:
        root = Path(tempfile.mkdtemp(prefix="ela-workspace-"))
        try:
            router, _ = routing_for(_provider())
            return tuple(
                v.capability_id for v in verifiers_v01(root=root, router=router).verifiers()
            )
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def maker(self, capability_id: CapabilityId) -> Callable[[], object]:
        def make() -> object:
            root = Path(tempfile.mkdtemp(prefix="ela-workspace-"))
            router, _ = routing_for(_provider())
            verifier = verifiers_v01(root=root, router=router).get(capability_id)
            self._roots[verifier] = root
            return verifier

        return make

    async def teardown(self, instance: object) -> None:
        shutil.rmtree(self._roots.pop(instance, Path(tempfile.gettempdir())), ignore_errors=True)


_v01_tools = ToolsV01Harness()
_v01_verifiers = VerifiersV01Harness()


def _derived(harness: ToolsV01Harness | VerifiersV01Harness) -> tuple[Implementation, ...]:
    """One :class:`Implementation` per member of the real v0.1 registry, named by its class."""
    built: list[Implementation] = []
    for capability_id in harness.capabilities():
        make = harness.maker(capability_id)
        probe = make()
        built.append(Implementation(type(probe).__name__, make, None, harness.teardown))
    return tuple(built)


TOOLS_V01 = _derived(_v01_tools)
"""Every tool of ``tools_v01`` under the ``ToolPort`` contract, derived from the registry."""
VERIFIERS_V01 = _derived(_v01_verifiers)
"""Every verifier of ``verifiers_v01`` under the ``VerifierPort`` contract."""


def _darwin_probe() -> DarwinProbe:
    """The real macOS adapter, with a spawn that answers instead of starting anything.

    Registered on every runner, Ubuntu included, and that is the point: the contract this port
    must keep — *it does not fail, it reports* — is about what the adapter does with a bad answer,
    and a bad answer costs no hardware to produce. What the helper process reads on a real Mac is
    the smoke test's business (``tests/infrastructure/machine/test_probe_smoke.py``).
    """
    return DarwinProbe(timeout=timedelta(seconds=1), runner=_no_helper)


async def _no_helper(argv: Sequence[str], timeout: float) -> tuple[int, str]:
    del argv, timeout
    return 0, "{}"


def _text_recognition() -> VisionTextRecognition:
    """The real Vision adapter, with a spawn that answers instead of starting anything.

    Registered on every runner for the same reason as the other two: the contract is that it
    reports instead of failing, and reporting costs no framework, no image and — Vision needing
    no TCC grant at all — no permission either.
    """
    return VisionTextRecognition(timeout=timedelta(seconds=1), runner=_no_helper)


def _listening() -> DarwinListening:
    """Built with paths that do not exist: the contract is about shape, not about a microphone."""
    return DarwinListening(
        binary=Path("/nowhere/whisper-cli"),
        model=Path("/nowhere/model.bin"),
        expected=("", ""),
        language="it",
        transcribe_timeout=1.0,
    )


def _speech() -> SaySpeechCommand:
    """The real macOS speech adapter, with a spawn that answers instead of starting anything.

    Registered on every runner for the same reason as :func:`_screen_capture`: the contract is
    that it reports instead of failing, and reporting costs no permission and makes no sound.
    """
    return SaySpeechCommand(timeout=timedelta(seconds=1), voice="Alice", runner=_no_helper)


def _screen_capture() -> ScreenCaptureCommand:
    """The real macOS capture adapter, with a spawn that answers instead of starting anything.

    Registered on every runner for the same reason as :func:`_darwin_probe`: the contract is that
    it reports instead of failing, and reporting costs no permission and no screen.
    """
    return ScreenCaptureCommand(timeout=timedelta(seconds=1), runner=_no_helper)


def _vault() -> BitwardenVault:
    """The vault of the Core, built as the composition builds it: nothing is launched until
    something is asked of it (M13.9)."""
    return BitwardenVault("/nowhere/bw", environment={})


def _account_browser() -> AccountChrome:
    """The browser with the profile, built as the composition builds it — on no folder: nothing
    starts until a page is asked for, and without a folder nothing ever does (M13.9)."""
    return AccountChrome(
        asyncio.Event(),
        environment={},
        kept=_never,
        system=platform.system(),
        profile=None,
        shown=lambda: False,
        closing=CLOSING,
    )


def _browser() -> PlaywrightBrowser:
    """The browser of the Core, built as the composition builds it: nothing starts until a page
    is asked for (M13.4)."""
    return PlaywrightBrowser(
        asyncio.Event(), environment={}, kept=_never, system=platform.system(), closing=CLOSING
    )


async def _never() -> None:
    """A deadline that never comes: the contract test opens no page."""
    await asyncio.Event().wait()


def _launcher() -> ProcessGroupLauncher:
    """The launcher of the terminal, with the stop signal of ADR 0038 §11 it waits on (M13.2)."""
    return ProcessGroupLauncher(asyncio.Event())


def _heartbeat() -> LocalHeartbeat:
    """The Core's heartbeat of ``local`` (M13.3), over a registry of fakes and a power reading."""
    registry = DeviceRegistry(
        FakeDeviceRegistry(),
        FakeClock(),
        FakeAuditLog(),
        FakeIdGenerator(),
        heartbeat_ttl=timedelta(seconds=60),
    )
    return LocalHeartbeat(
        registry, FakePower(), busy=nothing_runs, period=period_of(timedelta(seconds=60))
    )


def _pages() -> PageRoom:
    """The room of the pages a task keeps between two of its steps (M13.10), over fakes."""
    return PageRoom(
        repository=FakeTaskRepository(),
        approvals=FakeApprovalStore(),
        authorizations=FakeAuthorizationStore(),
        ends=lambda task: asyncio.Event(),
        stopping=asyncio.Event(),
        clock=FakeClock(),
        authorization_ttl=timedelta(hours=1),
    )


def _room() -> SessionRoom:
    """The room of the guided sessions (M14.3), over the fakes of every store it reads."""
    repository, audit, results = FakeTaskRepository(), FakeAuditLog(), FakeExecutionResultStore()
    engine = TaskEngine(
        repository,
        audit,
        FakeClock(),
        FakeIdGenerator(),
        approvals=FakeApprovalStore(),
        actor=Actor(kind=ActorKind.ELA, id="ela"),
        orphan_after=timedelta(minutes=15),
    )
    return SessionRoom(
        engine=engine,
        repository=repository,
        results=results,
        capabilities=_registry(),
        spending=SpendingGate(results, None),
        gateway=FakeModelGateway(),
        running=set(),
        audit=audit,
    )


def _agent_session() -> ClaudeAgentSession:
    """The session of Claude Code, built as the composition builds it: nothing starts until a
    session is launched, and the contract test launches none (M14.3)."""
    return ClaudeAgentSession(Path(tempfile.gettempdir()) / "ela-contract-sessions")


def _project_session() -> FencedProjectSession:
    """The session on a project, built as the composition builds it: no workshop is made until a
    project is named, and the contract test names none (M14.7)."""

    def none(project: ProjectId) -> Workshop:
        raise AssertionError(f"nobody asked for {project}")

    return FencedProjectSession(Path(tempfile.gettempdir()) / "ela-contract-projects", none, {})


def _project_room() -> ProjectRoom:
    """The room of the projects (M14.7), over the fakes of every store it reads."""
    repository, audit = FakeTaskRepository(), FakeAuditLog()

    async def solid() -> None:
        return None

    return ProjectRoom(
        sessions=FakeProjectSession(),
        projects=FakeProjectStore(),
        questions=FakeQuestionStore(),
        engine=TaskEngine(
            repository,
            audit,
            FakeClock(),
            FakeIdGenerator(),
            approvals=FakeApprovalStore(),
            actor=Actor(kind=ActorKind.ELA, id="ela"),
            orphan_after=timedelta(minutes=15),
        ),
        approvals=FakeApprovalStore(),
        host=FakeCodeHost(),
        repository=repository,
        capabilities=_registry(),
        audit=audit,
        clock=FakeClock(),
        ids=FakeIdGenerator(),
        running=set(),
        ground=solid,
        bell=FakeBell(),
        seen=UserSeen(),
        authorization_ttl=timedelta(hours=1),
    )


def nothing_runs() -> bool:
    """A Core with no tool running on ``local``: the heartbeat's question, answered."""
    return False


IMPLEMENTATIONS: dict[type, tuple[Implementation, ...]] = {
    Clock: (
        Implementation("FakeClock", FakeClock),
        Implementation("SystemClock", SystemClock),
    ),
    IdGenerator: (
        Implementation("FakeIdGenerator", FakeIdGenerator),
        Implementation("UuidGenerator", UuidGenerator),
    ),
    TaskRepository: (
        Implementation("FakeTaskRepository", FakeTaskRepository),
        Implementation("SqlTaskRepository", _sql_task_repository, _create_schema, _dispose),
    ),
    AuditLog: (
        Implementation("FakeAuditLog", FakeAuditLog),
        Implementation("SqlAuditLog", _audit_logs.make, _audit_logs.setup, _audit_logs.teardown),
    ),
    DeviceRegistryPort: (
        Implementation("FakeDeviceRegistry", FakeDeviceRegistry),
        Implementation("SqlDeviceRegistry", _sql_device_registry, _create_schema, _dispose),
    ),
    EnrollmentStore: (
        Implementation("FakeEnrollmentStore", FakeEnrollmentStore),
        Implementation("SqlEnrollmentStore", _sql_enrollment_store, _create_schema, _dispose),
    ),
    AssignmentStore: (
        Implementation("FakeAssignmentStore", FakeAssignmentStore),
        Implementation("SqlAssignmentStore", _sql_assignment_store, _create_schema, _dispose),
    ),
    Bell: (
        Implementation("FakeBell", FakeBell),
        Implementation("NtfyBell", _ntfy_bell),
    ),
    CapabilityRegistryPort: (
        Implementation("FakeCapabilityRegistry", _fake_registry),
        Implementation("CapabilityRegistry", _registry),
    ),
    AuthorizationStore: (
        Implementation("FakeAuthorizationStore", FakeAuthorizationStore),
        Implementation("SqlAuthorizationStore", _sql_authorization_store, _create_schema, _dispose),
    ),
    ApprovalStore: (
        Implementation("FakeApprovalStore", FakeApprovalStore),
        Implementation("SqlApprovalStore", _sql_approval_store, _create_schema, _dispose),
    ),
    ExecutionResultStore: (
        Implementation("FakeExecutionResultStore", FakeExecutionResultStore),
        Implementation(
            "SqlExecutionResultStore", _sql_execution_result_store, _create_schema, _dispose
        ),
    ),
    PermissionGuardianPort: (
        Implementation("FakePermissionGuardian", _fake_guardian),
        Implementation("PermissionGuardian", _guardian),
    ),
    AuthorizingGuardianPort: (Implementation("PermissionGuardian", _guardian),),
    ToolPort: (Implementation("FakeTool", _tool), *TOOLS_V01),
    ToolRegistryPort: (
        Implementation("FakeToolRegistry", _fake_tool_registry),
        Implementation("ToolRegistry", _tool_registry),
    ),
    VerifierPort: (Implementation("FakeVerifier", _fake_verifier), *VERIFIERS_V01),
    VerifierRegistryPort: (
        Implementation("FakeVerifierRegistry", _fake_verifier_registry),
        Implementation("VerifierRegistry", _verifier_registry),
    ),
    ModelProvider: (
        Implementation("FakeModelProvider", _provider),
        Implementation("AnthropicProvider(no key)", _unconfigured_anthropic),
        Implementation("AnthropicProvider", _anthropic_on_a_double),
    ),
    ProviderRegistryPort: (
        Implementation("FakeProviderRegistry", FakeProviderRegistry),
        Implementation("ProviderRegistry", ProviderRegistry),
    ),
    PerceptionProbe: (
        Implementation("FakeProbe", FakeProbe),
        Implementation("UnsupportedProbe", UnsupportedProbe),
        Implementation("DarwinProbe", _darwin_probe),
    ),
    ListeningPort: (
        Implementation("FakeListening", FakeListening),
        Implementation("UnsupportedListening", UnsupportedListening),
        Implementation("DarwinListening", _listening),
    ),
    ScreenCapturePort: (
        Implementation("FakeScreenCapture", FakeScreenCapture),
        Implementation("UnsupportedScreenCapture", UnsupportedScreenCapture),
        Implementation("ScreenCaptureCommand", _screen_capture),
    ),
    SpeechPort: (
        Implementation("FakeSpeech", FakeSpeech),
        Implementation("UnsupportedSpeech", UnsupportedSpeech),
        Implementation("SaySpeechCommand", _speech),
    ),
    TextRecognitionPort: (
        Implementation("FakeTextRecognition", FakeTextRecognition),
        Implementation("UnsupportedTextRecognition", UnsupportedTextRecognition),
        Implementation("VisionTextRecognition", _text_recognition),
    ),
    ModelRouterPort: (
        Implementation("FakeModelRouter", _fake_router),
        Implementation("ModelRouter", _router),
    ),
    Browser: (
        Implementation("FakeBrowser", FakeBrowser),
        Implementation("PlaywrightBrowser", _browser),
    ),
    AccountBrowser: (
        Implementation("FakeAccountBrowser", FakeAccountBrowser),
        Implementation("AccountChrome", _account_browser),
    ),
    Vault: (
        Implementation("FakeVault", FakeVault),
        Implementation("BitwardenVault", _vault),
    ),
    CommandLauncher: (
        Implementation("FakeLauncher", FakeLauncher),
        Implementation("ProcessGroupLauncher", _launcher),
    ),
    LocalBeat: (
        Implementation("FakeLocalBeat", FakeLocalBeat),
        Implementation("LocalHeartbeat", _heartbeat),
    ),
    ModelGateway: (
        Implementation("FakeModelGateway", FakeModelGateway),
        Implementation("AnthropicGateway(no key)", lambda: AnthropicGateway(None, timeout=1.0)),
    ),
    Gestures: (Implementation("SessionRoom", _room),),
    CodeHost: (
        Implementation("FakeCodeHost", FakeCodeHost),
        Implementation("GitHubHost(no key)", lambda: GitHubHost(None)),
    ),
    ProjectWork: (
        Implementation("FakeProjectWork", FakeProjectWork),
        Implementation("ProjectRoom", _project_room),
    ),
    TaskPages: (
        Implementation("FakeTaskPages", FakeTaskPages),
        Implementation("PageRoom", _pages),
    ),
    AgentSession: (
        Implementation("FakeAgentSession", FakeAgentSession),
        Implementation("ClaudeAgentSession", _agent_session),
    ),
    ProjectStore: (
        Implementation("FakeProjectStore", FakeProjectStore),
        Implementation("SqlProjectStore", _sql_project_store, _create_schema, _dispose),
    ),
    QuestionStore: (
        Implementation("FakeQuestionStore", FakeQuestionStore),
        Implementation("SqlQuestionStore", _sql_question_store, _create_schema, _dispose),
    ),
    MemoryFiles: (
        Implementation(
            "DiskMemoryFiles",
            lambda: DiskMemoryFiles(Path(tempfile.gettempdir()) / "ela-contract-memory"),
        ),
    ),
    MemoryIdentity: (
        Implementation("FakeMemoryIdentity", FakeMemoryIdentity),
        Implementation("SqlMemoryIdentity", _sql_memory_identity, _create_schema, _dispose),
    ),
    MemoryYesStore: (
        Implementation("FakeMemoryYesStore", FakeMemoryYesStore),
        Implementation("SqlMemoryYesStore", _sql_memory_yes_store, _create_schema, _dispose),
    ),
    References: (Implementation("MemoryReferences", _memory_references),),
    ProjectSession: (
        Implementation("FakeProjectSession", FakeProjectSession),
        Implementation("FencedProjectSession", _project_session),
    ),
    TaskStop: (
        Implementation("FakeStop", FakeStop),
        Implementation("StopOfTask", lambda: StopOfTask(asyncio.Event(), None)),
        Implementation("NeverStopped", lambda: NEVER_STOPPED),
    ),
}


def implementations_of(port: type) -> list[Implementation]:
    return list(IMPLEMENTATIONS.get(port, ()))
