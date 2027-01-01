"""The composition root: the one place that builds ELA (spec §46, §54; ADR 0023 §1, §5).

Every piece of §27 has existed for milestones — catalogue, Guardian, authorizations, executor,
tools, verifiers, device registry, orchestrator, runner, provider, router, the SQL adapters — and
nothing put them in a row: each test built its own world by hand, and outside the tests ELA did
not exist as a process. :func:`build` is that row, written once.

It is the only module in ``src/ela`` that names concrete implementations (architecture rule 27):
everybody else receives a port. That is what makes "provider abstraction" (§50) a property of the
code rather than a habit — there is exactly one file to read to know what ELA is wired to.
"""

from __future__ import annotations

import asyncio
import os
import platform
import tempfile
from collections import Counter
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Protocol
from urllib.parse import urlsplit

from ela.audit.verifier import AuditVerifier
from ela.composition.errors import ConfigurationError
from ela.composition.fences import (
    PACKAGE_SITES,
    beginning,
    no_projects,
    project_ground,
    project_sessions,
    taking,
)
from ela.composition.files import OpenFolders, open_folders, refuse_the_moved_policies
from ela.composition.routes import default_route_model, every_route_names_a_model
from ela.composition.settings import Settings, env_file
from ela.composition.system import (
    FolderShower,
    PowerReading,
    SystemClock,
    UuidGenerator,
    WindowSwitch,
    a_session_of_the_screen,
    argument_limits,
    charge_reading,
    folder_shower,
    own_command,
    power_reading,
    while_the_user_signs_in,
    without_node_variables,
)
from ela.context import ContextCore
from ela.devices import (
    DeviceOrchestrator,
    DeviceRegistry,
    LocalHeartbeat,
    NodeEnrollment,
    period_of,
)
from ela.devices.local import LOCAL_DEVICE_ID
from ela.domain import (
    Actor,
    ActorKind,
    AuditEvent,
    AuditEventId,
    AuditEventType,
    ErrorMetadata,
    ProjectId,
    RawSpeech,
    TaskId,
)
from ela.executive import MAX_APPROVAL_TTL, Assignments, Executor, TaskRunner
from ela.executive.errands import Errands
from ela.executive.pages import PageRoom
from ela.executive.planner import Planner
from ela.executive.projects import ProjectRoom
from ela.executive.ringing import UserSeen
from ela.executive.sessions import SessionRoom
from ela.executive.spending import SpendingGate
from ela.infrastructure.github import GitHubHost
from ela.infrastructure.machine import (
    AccountChrome,
    Audition,
    BitwardenVault,
    ClaudeAgentSession,
    DarwinListening,
    DarwinProbe,
    DiskMemoryFiles,
    OnlineSpeechCommand,
    Play,
    PlaywrightBrowser,
    ProcessGroupLauncher,
    SaySpeechCommand,
    ScreenCaptureCommand,
    Speak,
    UnsupportedListening,
    UnsupportedProbe,
    UnsupportedScreenCapture,
    UnsupportedSpeech,
    UnsupportedTextRecognition,
    VisionTextRecognition,
    sweep_speech_files,
)
from ela.infrastructure.machine.fences.looks import has_a_key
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
    missing_columns,
    missing_tables,
)
from ela.memory import MemoryRoom
from ela.perception import PerceptionCore
from ela.permissions import (
    GUIDED_ROUTE,
    PermissionGuardian,
    production_catalogue,
)
from ela.ports import (
    SPEECH_NO_KEY,
    SPEECH_NO_PLAYER,
    AccountBrowser,
    AgentSession,
    ApprovalStore,
    AuditLog,
    AuthorizationStore,
    Bell,
    Browser,
    CapabilityRegistryPort,
    Clock,
    ExecutionResultStore,
    IdGenerator,
    ListeningPort,
    PerceptionProbe,
    QuestionStore,
    RoutingError,
    ScreenCapturePort,
    SpeechPort,
    TaskRepository,
    TextRecognitionPort,
    Vault,
)
from ela.providers.anthropic import anthropic_gateway, anthropic_provider
from ela.providers.elevenlabs import ElevenLabsVoice
from ela.providers.ntfy import NtfyBell
from ela.providers.registry import ProviderRegistry
from ela.routing import ModelRouter
from ela.tasks.engine import LIVE_STATES, TaskEngine
from ela.tools import (
    BROWSER_TIMEOUT_SECONDS,
    DIRECTORY_MODE,
    VERIFIED_ON_THE_NODE,
    Browsing,
    CaptureStore,
    Programs,
    Terminal,
    ToolRegistry,
    VerifierRegistry,
    https_origin,
    production_tools,
    production_verifiers,
)
from ela.tools.disk import Disk
from ela.tools.memory import (
    LearnTool,
    LearnVerifier,
    MemoryReferences,
    SupersedeTool,
    SupersedeVerifier,
)
from ela.tools.settings import sessions_dir_beside, speech_dir_beside
from ela.tools.terminal import CLOSED_PATH, LANGUAGE
from ela.tools.vault import VAULT_TIMEOUT_SECONDS, VaultClosing, VaultDoor

__all__ = [
    "BROWSER_CLOSE_GRACE_SECONDS",
    "ELA_ACTOR",
    "KILLED",
    "WORKSPACE_MODE",
    "Database",
    "Ela",
    "Resting",
    "build",
]

ELA_ACTOR = Actor(kind=ActorKind.ELA, id="ela")
"""Who ELA says it is in the audit trail when it acts on its own (§32)."""
WORKSPACE_MODE = 0o700
"""The workspace holds the user's notes (§57): nobody else on the machine reads them."""
BROWSER_CLOSE_GRACE_SECONDS: Final = 5
"""How long ELA's close waits for its browser to be at rest before the browser's adapter kills what
it had started (M13.4e). The form of ADR 0060 §7, and its five seconds: a declared grace, then
``SIGKILL`` — against 26 ms measured for closing a page. **Not the shutdown timeout ADR 0038 §11
refused**: that one interrupts a handler that can be told; this closes a child that was told — the
stop is the telling — and did not leave.

***Since 2026-11-18*** (M13.9d, ADR 0072) **it is also the limit of a closing**: the composition
gives it to the two browsers, and a closing of theirs that has not ended within it — after the
tool's time, after the stop of a task, or by itself — kills what that opening had started. One
number for the two, never a second one (decision 83)."""
KILLED: Final = "ELA killed what it had started"
"""The phrase of a kill of ELA's browser, **in one place** (M13.9d, decision 80): the line of ELA's
close (``ela.api.server.killed``) and the line of a closing that passed its limit
(:func:`killed_at_a_closing`) say it, and the tests compare it."""


class Database(Protocol):
    """The one thing the composition root does about the database engine: close it.

    A ``Protocol`` and not ``AsyncEngine`` because this package may not import SQLAlchemy
    (architecture rule 3): the engine arrives from :mod:`ela.infrastructure.persistence` already
    built, and what is left here is its lifetime.
    """

    async def dispose(self) -> None: ...


class Resting(Browser, Protocol):
    """A browser that can also be brought to rest when ELA closes (M13.4e, decision 51).

    Two things and not one port, as :class:`Ringing` is: what a browser **does** — open, read,
    act, hand a page over — is the port, and every tool and verifier needs only that; **settling
    is done once, by whoever built it**, when ELA closes. So it is a contract of the composition,
    not a member of :class:`~ela.ports.Browser` — whose members the tables of the ADRs hold one by
    one. **It stays so** (decision 57 of the review of M13.4e, written in ADR 0063).
    """

    async def settle(self, grace: Callable[[], Awaitable[None]]) -> tuple[str, ...]:
        """After ELA's stop, bring this browser to rest: **nothing of it runs when this returns**
        — no page, no closing, no opening in flight, no process of a driver or of a browser.

        Called by ELA's own close, once the stop is raised: the stop is what closes the pages, and
        this waits for that to be over. ``grace`` is how long the close waits — a function of the
        composition's, awaited once. Past it the implementation **kills what it had started** and
        returns the names of what it killed — the names of processes, never a command line — for
        ELA to say; ``()`` when nothing had to be killed.
        """
        ...


class RestingAccounts(AccountBrowser, Protocol):
    """The browser with the user's accounts, which is brought to rest like the empty one (M13.9,
    criterion 29): the same contract of the composition, on the other port — and what it settles
    includes the window it opened for the user."""

    async def settle(self, grace: Callable[[], Awaitable[None]]) -> tuple[str, ...]:
        """As :meth:`Resting.settle`; when this returns nothing holds the folder of the profile."""
        ...


class Ringing(Bell, Protocol):
    """A bell that can also be told where this ELA is listening (M12.5 dec. E).

    Two things and not one port: what a bell **does** is ring, and every reader of ``Ela.bell``
    needs only that; what it has to be *told* is where the page it opens lives, and that is a fact
    of the composition — told once by ``api/server.py`` after the bind, through the callable on
    ``Ela``. Keeping it out of :class:`~ela.ports.Bell` keeps the port all-async, which is the
    shape ADR 0005's table asks of every port.
    """

    def serving_at(self, addresses: Sequence[str]) -> None: ...


@dataclass(frozen=True, slots=True)
class Ela:
    """ELA, built: every port bound to an implementation, ready to be used or served.

    Frozen, because the wiring of a running assistant is not something a request should be able
    to change. What holds state is behind the ports — the database, the workspace — not here.
    """

    settings: Settings
    clock: Clock
    ids: IdGenerator
    database: Database
    audit: AuditLog
    audit_verifier: AuditVerifier
    """The same log, asked a different question (ADR 0024 §4).

    A second name and not a second object: the adapter that appends is the only one that can say
    whether what was appended still hangs together. Kept apart from ``audit`` because the port a
    caller receives says what that caller may do, and whoever verifies must not gain an
    ``append``.
    """
    repository: TaskRepository
    authorizations: AuthorizationStore
    approvals: ApprovalStore
    results: ExecutionResultStore
    capabilities: CapabilityRegistryPort
    guardian: PermissionGuardian
    providers: ProviderRegistry
    router: ModelRouter
    tools: ToolRegistry
    verifiers: VerifierRegistry
    devices: DeviceRegistry
    enrollment: NodeEnrollment
    """How a node gets an identity: codes issued, and spent by the nodes they create (M12.1)."""
    power: PowerReading
    """What this machine runs on, read at every heartbeat of ``local`` (M12.3c).

    The callable the heartbeat reads, kept on ``Ela`` so a test can say what the machine runs on.
    Until M12.3c ``local`` was ``UNKNOWN`` whatever the machine did, and ``POWER_POINTS`` weighed a
    field nobody could produce.
    """
    heartbeat: LocalHeartbeat
    """The one writer of ``local``'s heartbeat (M13.3, ADR 0048 §2): before every placement, on the
    runner's request, and on a period, in the loop the application's lifespan runs."""
    engine: TaskEngine
    orchestrator: DeviceOrchestrator
    executor: Executor
    runner: TaskRunner
    running: set[TaskId]
    """The lock of ``run``: the tasks a walk is in right now (ADR 0023 §9). **ELA's since M14.3**
    (ADR 0060), and no longer the application's alone: the room of the guided sessions walks a
    gesture's child task under it, and the routes and the room must hold the same set."""
    sessions: SessionRoom
    """The room of the guided sessions (M14.3, ADR 0060): every gesture a child task, each
    session's budget and token — what the gateway's route reads, and the cancel route stops."""
    questions: QuestionStore
    """What the sessions that work on a project ask the user (M14.7, ADR 0083 §9)."""
    projects: ProjectRoom
    """The room of the projects (M14.7, ADR 0083 §9): the legs of their sessions, one at a time for
    each, in the background — on ``Ela`` for the start-up, the route of the answers and the
    closing."""
    no_projects: ErrorMetadata | None
    """Why no session can work on a project on this machine, or ``None`` (M14.7, ADR 0083 §2)."""
    package_sites: Mapping[str, tuple[str, ...]]
    """The sites each manager of packages downloads from (M14.7, ADR 0084 §7): the same table the
    sessions are opened with, so that what the page of the yes names is what the yes opens."""
    taking: Callable[[ProjectId, str], str]
    """The command with which the user takes a commit of a project out of ELA (M14.7, ADR 0084
    §7)."""
    beginning: Callable[[ProjectId, str, str, str], str]
    """The command with which they put the commit it began from on a repository of GitHub, and on
    which branch (M14.7, ADR 0085 §1)."""
    pages: PageRoom
    """The room of the pages a task keeps between two of its steps (M13.10, ADR 0065 §3): what
    the five tools of the two browsers leave and take, and what ``GET /browser`` says waits."""
    agents: AgentSession
    """The sessions of Claude Code themselves (M14.3, ADR 0060): on ``Ela`` for the reason
    ``speech_dir`` is — the start-up sweep lives in the ``lifespan``, and ``ela.api`` reaches this
    object and :meth:`sweep_sessions`, never the adapter (architecture rule 27)."""
    planner: Planner
    """ELA's Planner (§13; M14.2, ADR 0058): one call of the model, through a planning task, writes
    the plan of a task. It holds the engine, the runner and the registries — no provider, no device
    registry, no context."""
    assignments: Assignments
    """The work handed to remote nodes, as it is now, and every write of it (M12.2, ADR 0038 §6).

    The service and never the store: the store returns rows as written, and whoever decides reads
    the expiry through the service, which also writes a heartbeat in front of every expiry it sets
    (architecture rule 48)."""
    serving_at: Callable[[Sequence[str]], None]
    """Where this process ended up listening, told once to whoever composes a link to it.

    The shape of ``sweep_speech`` and ``power``: what ``ela.api`` reaches is a callable, never an
    adapter (architecture rule 27). Called by ``api/server.py`` after the bind and before serving,
    because the address a notification opens cannot be known before the sockets exist — and an ELA
    that never serves never rings (M12.5 dec. E).
    """
    memory: MemoryRoom
    """What ELA remembers of the user, in files that are also theirs (M15.4, ADR 0087): what the
    routes ask, what the start-up opens and what the closing lets go of."""
    errands: Errands
    """Who makes the tasks ELA gives itself and walks them (M15.4, ADR 0088 §1)."""
    seen: UserSeen
    """When the user last did something with ELA: the security of the API writes it, and who judges
    whether the bell rings for a project reads it (M14.7, ADR 0084 §10)."""
    bell: Bell
    """How ELA reaches the user when they are not at the Mac (M12.5 dec. E; ADR 0043 §8).

    Held here for two reasons beside the executor's: ``/diagnostics`` has to be able to say
    whether a bell can ring at all — a topic configured, an address a phone can open — and
    ``api/server.py`` has to tell it, once, where this process ended up listening. Before the bind
    nobody knows that address, and an ELA that never serves never rings, which is the truth.
    """
    captures: CaptureStore
    """Where screen captures are kept, and for how long (M10.2, ADR 0029 §1).

    Exposed on ``Ela`` because three places must agree about it and none of them is the tool: the
    start-up purge in the ``lifespan``, ``/diagnostics``, and the tool itself. A retention nobody
    outside the tool can see is a promise that cannot be checked (§57).
    """
    context: ContextCore
    """The answer to §44, composed on read and never stored (M10.4, ADR 0032).

    It holds ports and reads them; it writes nothing, executes nothing and observes nothing by
    itself — the perception view is handed to ``assemble`` by whoever decided to look. Which
    states count as live is given to it here rather than derived by it: that knowledge is the
    state machine's (ADR 0004) and a second copy of the list is how two lists drift apart.
    """
    speech: SpeechPort
    """How ELA speaks on this machine (§9; M11.1).

    Held here, and not only inside the tool, for the reason ``captures`` is: ``/diagnostics`` has
    to be able to ask *whether ELA has a voice here* without going through a capability, an
    approval and a step. Asking is free and silent — two syscalls, no permission, no sound.
    """
    listening: ListeningPort
    """What ELA hears with (M11.2, ADR 0036).

    Held so that ``/diagnostics`` can ask it directly: whether the transcriber is there
    **and is the one ELA was told to expect** is a question with an answer, and a limit
    nobody can read is a limit somebody discovers. Asking is a stat and a digest remembered
    against the file's size and mtime, so it is cheap enough to ask on every read.
    """
    speech_online: SpeechPort
    """How ELA speaks in the voice of §9 — and the only path on which what ELA says leaves this
    machine (M11.3, ADR 0034).

    A second field and not a replacement: the local voice does not go away. It is what speaks when
    there is no network, when the provider is unusable, and for the sentences that must not leave
    — and nothing chooses between the two by itself, because the two are different permissions
    (ADR 0034 §5).
    """
    removed_from_environment: tuple[str, ...]
    """The ``NODE_`` variables ``build`` took out of ELA's environment, by name (M13.4, decision 4
    of the review of 2026-09-30): the browser's driver inherits the environment, and one of them
    turns its check of a certificate off. Kept so that the start can say which — never the values.
    """
    spending: SpendingGate
    """The month's spending cap (M14.1, ADR 0057): the gate the executor applies, held here so that
    ``GET /spend`` reads the ledger with the very function the gate judges with (decision I)."""
    audition: Audition
    """Hearing a voice before choosing it, without a task per attempt (ADR 0034 §9).

    On ``Ela`` because the routes need it and the CLI may not build it: architecture rule 27 keeps
    adapters out of everything but the composition root, and rule 28 keeps the CLI a client. What
    it can say is fixed in its own module — two sentences from §9, written in the repository; the
    voices it offers are the user's, ``ELA_ELEVENLABS_CANDIDATES`` (M9.6).
    """
    perception: PerceptionCore
    """What ELA believes about the machine it runs on (§10, §11; M10.1, ADR 0028).

    Built last and wired to nothing else: in v0.1 nobody consumes perception — no task reads it,
    no decision depends on it. That is the milestone's shape, not an omission, and it is why the
    continuous loop is off by default: an observer nobody reads should not be watching.
    """

    stopping: asyncio.Event
    """Raised when the process is asked to stop: the signal of ADR 0038 §11, one event for all.

    ``api/server.py`` raises it in the signal handler, at the instant of a Ctrl-C, because
    ``uvicorn`` waits for the requests in flight before it sends the ``lifespan``. The pages'
    long-polls answer on it, and — since M13.2 — the launcher of ``terminal.run`` stops the group
    of a running command on it: a command in a group of its own never receives that Ctrl-C, and
    without this the request would wait for it until its timeout («La ripresa» of M13.2). Built
    here, because the launcher is built before the application exists; ``create_app`` reads it.
    """
    browser: Resting
    """The browser every tool and verifier of the browser holds (M13.4), kept here for the one thing
    ELA does to it as a whole: bring it to rest when ELA closes (M13.4e). A contract and not the
    adapter — whatever browser ELA was built with is settled the same way."""
    accounts: RestingAccounts
    """The browser with the profile that lasts (M13.9, ADR 0063): Chrome for Testing on the folder
    the user declared. Here beside :attr:`browser` for the same one thing — ELA's close brings
    **every** browser it was built with to rest, a closed world a test holds."""
    window: WindowSwitch
    """Whether that browser has a window: the user's switch, off at every start (decision 34)."""
    vault: VaultDoor
    """The vault of the passwords, behind the door of the tools (M13.9, ADR 0063): the identity of
    its program fixed at the start, the key kept for an hour, every closing a row of the audit.
    On ``Ela`` for the routes that hand it the key and ask its state, and for the one thing ELA
    does to it as a whole: forget the key when it closes."""
    speech_dir: Path
    """Where the audio of a sentence exists while it plays, and where nothing should ever be.

    On ``Ela`` for the reason ``captures`` is: the start-up sweep lives in the ``lifespan``, and
    ``ela.api`` may not name an adapter (architecture rule 27) — so what the API reaches is this
    object and :meth:`sweep_speech`, not :mod:`ela.infrastructure.machine`.
    """
    disk: Disk
    """The guard every look, read and write under ``ELA_FS_ROOT`` passes (M13.17, ADR 0074): one
    for the process, handed to every tool and verifier that looks there. On ``Ela`` so that
    ``ela diagnostics`` says how many abandoned waits are standing."""
    files: OpenFolders
    """What the scope opens, resolved at the start-up (M13.17, ADR 0074; decision 7): what
    ``ela serve`` says before it serves and ``ela diagnostics`` shows — the state of ELA, not the
    world."""

    def sweep_speech(self) -> int:
        """Delete what a crash between making the audio's file and unlinking it would leave.

        Normally zero (ADR 0034 §7). It is not a retention policy — there is nothing kept to
        retain — it is a floor being swept at the one moment ELA is certain to reach.
        """
        return sweep_speech_files(self.speech_dir)

    async def sweep_sessions(self) -> int:
        """Kill a session's process a crash left running and delete every session's folder: at
        start-up no session has a right to live (decision 34 of the review of the summary of
        M14.3; ADR 0060 §6). Normally zero, like the voice's sweep."""
        return await self.agents.sweep()

    async def aclose(
        self,
        *,
        killed: Callable[[tuple[str, ...], bool], None] | None = None,
        hurry: asyncio.Event | None = None,
    ) -> None:
        """Close ELA: raise the stop, forget the key of the vault, bring the browsers to rest,
        release the database (M13.4e; the key and the second browser since M13.9).

        **When this returns nothing of a browser runs any more**, so the loop is never torn down
        with one of its calls in flight — measured, that is a process that does not exit. In this
        order: the stop, for whoever closes ELA without a signal having raised it, because closing
        is stopping and the stop is what closes the browsers' pages; the key of the vault, which is
        forgotten and launches nothing — it waits for nobody, and its row is written while there is
        a database to write it in —; **every browser ELA was built with, together and within one
        grace** — the empty one and the one with the profile, whose window is among what it
        settles —, each killing past the grace what it had started and naming it; and the
        database, as before. **Each is reached whatever the one before it raised.**

        **The grace is over at its time —** :data:`BROWSER_CLOSE_GRACE_SECONDS` **— or at the
        hurry**, whichever comes first (decision 55): ``hurry`` is the event a second signal
        raises, and whoever closes ELA with no signal has none. ``killed`` is handed the names of
        what was killed **and whether it was the hurry that ended the grace**, for whoever closes
        ELA to say which of the two happened.

        **It runs to its end whoever is cancelled** (decision 51). The work runs in a task of its
        own; this waits for it through any number of cancellations, and gives the cancellation
        back at the end. Since the second part of M13.4e a signal cancels nobody — the handlers
        are ELA's, ``ela.api.server`` —, and the care is for whoever closes ELA from a task that
        is cancelled. What the database gains: every connection of the pool is closed, and the
        write-ahead log written back; cancelled at its first wait, the release closed one
        connection and left the others (measured). Idempotent.
        """
        closing = asyncio.ensure_future(self._closed(killed, hurry))
        interrupted = False
        while not closing.done():
            try:
                await asyncio.shield(closing)
            except asyncio.CancelledError:
                interrupted = True
        closing.result()
        if interrupted:
            raise asyncio.CancelledError

    async def _closed(
        self,
        killed: Callable[[tuple[str, ...], bool], None] | None,
        hurry: asyncio.Event | None,
    ) -> None:
        self.stopping.set()
        hurried = False

        async def grace() -> None:
            nonlocal hurried
            hurried = await _over(BROWSER_CLOSE_GRACE_SECONDS, hurry)

        try:
            try:
                await self.pages.stopped()
                await self.vault.stopped()
            finally:
                # The sessions on a project (M14.7) and the browsers come to rest together: each
                # has its own time, and neither is left standing because the other failed. Before
                # the database, where the end of a leg is still to be written.
                resting = asyncio.ensure_future(self.projects.stopped())
                try:
                    names = await _settled((self.browser, self.accounts), grace)
                    if names and killed is not None:
                        killed(names, hurried)
                finally:
                    await resting
        finally:
            await self.database.dispose()


def _audition_speaker(online: ElevenLabsVoice, player: OnlineSpeechCommand) -> Speak:
    """Say one repository phrase with one voice on one model, and report (ADR 0034 §9).

    The audition is the only caller that chooses a voice, because choosing is what it is for. It
    reaches the provider directly rather than through ``voice.speak_online``: the capability
    requires an authorization, and every voice tried would be an approval — which is exactly the
    cost the user refused. What makes that safe is not this function, it is that nothing on this
    path can carry a sentence of the user's: the words are literals in
    :mod:`ela.infrastructure.machine.audition`, and architecture rule 43 keeps them so.
    """

    async def speak(phrase: str, voice_id: str, model: str) -> RawSpeech:
        # The key before the player, as everywhere else on this path: what a person can fix
        # before what the machine happens to be (see ``OnlineSpeechCommand.speak``).
        if online.api_key_missing:
            return RawSpeech(error=SPEECH_NO_KEY)
        if not await player.available():
            return RawSpeech(error=SPEECH_NO_PLAYER)
        said = await online.synthesise(phrase, voice_id=voice_id, model=model)
        if said.failure is not None:
            return RawSpeech(
                error=said.failure.code,
                retryable=said.failure.retryable,
                synthesis_seconds=said.seconds,
            )
        return await player.play(said)

    return speak


def _sample(online: ElevenLabsVoice, player: OnlineSpeechCommand) -> Play:
    """Play the sample the provider already holds — **nothing of ELA's is sent** (ADR 0034 §9).

    Two downloads and no synthesis: no characters, no credits, and no sentence on the wire. It is
    the step that lets somebody hear twenty voices before spending anything, and it is best effort
    — a library voice's metadata answers ``voice_not_found`` sometimes and ``200`` other times,
    measured on the same voice minutes apart.
    """

    async def play(voice_id: str) -> RawSpeech:
        if online.api_key_missing:
            return RawSpeech(error=SPEECH_NO_KEY)
        if not await player.available():
            return RawSpeech(error=SPEECH_NO_PLAYER)
        said = await online.preview(voice_id)
        if said.failure is not None:
            return RawSpeech(error=said.failure.code, retryable=said.failure.retryable)
        return await player.play(said)

    return play


async def _settled(
    browsers: Sequence[Resting | RestingAccounts], grace: Callable[[], Awaitable[None]]
) -> tuple[str, ...]:
    """Bring every browser to rest **together, within one grace** (M13.9, decision 59): the grace
    is counted once, from the first browser that has to wait, and whoever else waits, waits for
    the same. Every one of them is settled whatever another raised — the first failure is given
    back once all have ended —, and what they killed is named in their order."""
    counted: list[asyncio.Future[None]] = []

    def the_one_grace() -> Awaitable[None]:
        # Counted from the first that has to wait, and never while nobody does: a browser that
        # closed by itself asks for no grace, and none runs behind a close that is over.
        if not counted:
            counted.append(asyncio.ensure_future(grace()))
        return asyncio.shield(counted[0])

    try:
        ended = await asyncio.gather(
            *(browser.settle(the_one_grace) for browser in browsers), return_exceptions=True
        )
    finally:
        for waiting in counted:
            waiting.cancel()
    names: list[str] = []
    failed: list[BaseException] = []
    for one in ended:
        if isinstance(one, BaseException):
            failed.append(one)
        else:
            names.extend(one)
    if failed:
        raise failed[0]
    return tuple(names)


async def _over(seconds: int, hurry: asyncio.Event | None) -> bool:
    """Wait until the grace of ELA's close is over: its ``seconds``, or the ``hurry`` if there is
    one and it comes first (M13.4e, decision 55). ``True`` if the hurry — raised before the wait
    or during it — ended it **before the time ran out**: what whoever closes ELA says is which of
    the two. A hurry learnt of in the very turn in which the time is up did not end anything: the
    grace was waited whole, and saying otherwise would be saying a second signal was obeyed at
    once when it was not (the review of the repair)."""
    told = asyncio.ensure_future((hurry or asyncio.Event()).wait())
    timed = asyncio.ensure_future(asyncio.sleep(seconds))
    try:
        await asyncio.wait({told, timed}, return_when=asyncio.FIRST_COMPLETED)
        return not timed.done()
    finally:
        told.cancel()
        timed.cancel()


def _lasting(seconds: int) -> Callable[[], Awaitable[None]]:
    """A wait of ``seconds``, as a function the browser's adapter awaits: how long a page handed to
    the verifier waits for its look — the tool's own time (form I). The adapter is given the wait,
    never the number."""

    async def waited() -> None:
        await asyncio.sleep(seconds)

    return waited


def counted(names: Sequence[str]) -> str:
    """The names of processes ELA killed, each once and with how many of each, in the order of the
    names: never a command line, a path or an address (M13.4e). The form of every line of a kill."""
    return ", ".join(f"{count} {name}" for name, count in sorted(Counter(names).items()))


def killed_at_a_closing(names: Sequence[str]) -> str:
    """What ELA says when a closing of its browser passed its limit and the adapter killed what
    that opening had started (M13.9d, ADR 0072): **where ELA's close says its own kill, and in its
    form** — why, with :data:`KILLED`, and the names counted (decision 80)."""
    return (
        f"ela: a browser of a step did not close within {BROWSER_CLOSE_GRACE_SECONDS} s: "
        f"{KILLED} — {counted(names)}"
    )


def history_kept(kind: str) -> str:
    """What ELA says when, before a launch of the browser of the profile, the downloads of its
    history could not be forgotten (M13.13c, ADR 0073): **where and in the form of the other lines
    of the browser** — what, the type of what stopped it, and that the launch goes on. Never a path
    or a name of a file (decision 116)."""
    return (
        "ela: the downloads the browser of the profile remembers were not forgotten before a "
        f"launch ({kind}): the launch goes on"
    )


def _history_said(said: Callable[[str], None] | None) -> Callable[[str], None]:
    """Who the browser of the profile tells why the downloads of its history were not forgotten:
    the line of :func:`history_kept`, written by ``said`` — and by nobody when nobody said where."""

    def told(kind: str) -> None:
        if said is not None:
            said(history_kept(kind))

    return told


def _kills_said(said: Callable[[str], None] | None) -> Callable[[tuple[str, ...]], None]:
    """Who a browser tells the names of what a closing of its killed: the line of
    :func:`killed_at_a_closing`, written by ``said`` — and by nobody when nobody said where."""

    def told(names: tuple[str, ...]) -> None:
        if said is not None:
            said(killed_at_a_closing(names))

    return told


def _vault_trail(
    audit: AuditLog, clock: Clock, ids: IdGenerator
) -> Callable[[VaultClosing], Awaitable[None]]:
    """Who is told of every closing of the vault: the audit (M13.9, ADR 0063).

    Signed by who asked, and by ELA when nobody did — the hour, the stop, a key ended elsewhere.
    The row says why, whether the vault's program was asked to lock and did, and its code when it
    was not: nothing of the vault is in a :class:`~ela.tools.vault.VaultClosing` to begin with.
    """

    async def closed(closing: VaultClosing) -> None:
        await audit.append(
            AuditEvent(
                id=AuditEventId(ids.new_uuid()),
                created_at=clock.now(),
                event_type=AuditEventType.VAULT_CLOSED,
                actor=closing.by or ELA_ACTOR,
                summary=f"vault: closed ({closing.reason})",
                payload={
                    "reason": closing.reason,
                    "locked": closing.locked,
                    "code": closing.code,
                },
            )
        )

    return closed


def _window_trail(
    audit: AuditLog, clock: Clock, ids: IdGenerator
) -> Callable[[str | None, float], Awaitable[None]]:
    """Who is told that a sign-in window ended: the audit (M13.9, ADR 0063 §8).

    Signed by ELA — no route asks for an end: the user closes the window, or ELA stops —, with
    the site the window was opened on, if any, and how long it stayed open. **The site, never
    the address**, and nothing of what was done there: ELA holds nothing of the window but the
    wait for its end.
    """

    async def ended(address: str | None, seconds: float) -> None:
        await audit.append(
            AuditEvent(
                id=AuditEventId(ids.new_uuid()),
                created_at=clock.now(),
                event_type=AuditEventType.BROWSER_WINDOW_CLOSED,
                actor=ELA_ACTOR,
                summary="browser: the sign-in window closed",
                payload={
                    "site": None if address is None else urlsplit(address).hostname,
                    "seconds": int(seconds),
                },
            )
        )

    return ended


async def build(
    settings: Settings,
    *,
    clock: Clock | None = None,
    power: PowerReading | None = None,
    bell: Ringing | None = None,
    browser: Resting | None = None,
    vault: Vault | None = None,
    accounts: RestingAccounts | None = None,
    said: Callable[[str], None] | None = None,
    show_folder: FolderShower | None = None,
) -> Ela:
    """Build ELA from ``settings``, in one function and in the order of ADR 0023 §5.

    ``clock`` defaults to :class:`~ela.composition.system.SystemClock`, and whoever wants another
    one **names it** — the shape of ``local_device(…, system=None)`` (ADR 0031 §4: a default, not a
    choice about the machine). The conformance suite (M12.2, ADR 0038 §18) is the caller that needs
    it: its stories turn on expiries, and an hour of waiting is not a test. A declared parameter
    rather than a patched module, because a monkeypatch is invisible both to this text and to every
    architecture rule — and because the same instance must survive a second ``build`` over the same
    database, which is how "the Core dies halfway" is played.

    ``power`` is the same shape (M12.3c): it defaults to the reader of the system this machine
    answers, and a test that places a step between ``local`` and a node names it — otherwise the
    placement would depend on whether the machine running the suite is plugged in.

    ``bell`` is the third (M12.5 dec. E): it defaults to the adapter built from the
    settings, and the conformance suite names one that touches no network — because the story «the
    bell says nothing of yours» has to *see* what a provider receives, and a story that could not
    be recited would be a hole where a claim is.

    ``browser`` is the fourth (M13.4): it defaults to :class:`PlaywrightBrowser`, which starts
    nothing until a page is asked for, and a test that stops a task **while a gesture is in flight**
    names one that holds the click until the test lets it go — the precondition of form M, built
    instead of waited for, through the API as M6.3c's criterion asks.

    ``vault`` is the fifth (M13.9): it defaults to :class:`BitwardenVault` at the program of
    ``ELA_VAULT_PROGRAM`` — and to nothing at all when nobody declared one —, and a test that hands
    ELA a key names a vault of its own: the vault's real program asks for an account.

    ``accounts`` is the sixth (M13.9): it defaults to :class:`AccountChrome` on the folder of
    ``ELA_BROWSER_PROFILE_DIR`` — on none at all when nobody declared one —, which starts nothing
    until a page or the window is asked for, and a test of the tools and the routes names a fake.

    ``said`` is where ELA writes a line for whoever runs it — the standard error of ``ela serve``,
    its ``_say``, where ELA's close says what it killed. **A closing of a browser that passed its
    limit is said there**, in the form of that line (:func:`killed_at_a_closing`; M13.9d, decision
    80); ``None`` says it nowhere.

    ``show_folder`` shows the folder of the memory to who is at this machine (M15.4): it defaults to
    the window of the system this machine answers, and a test names one that opens none.

    :raises ConfigurationError: for anything that makes this configuration unusable — a schema
        nobody migrated, a routing table naming a provider that is not registered, an empty one.
        The message names what to change, and the database engine is released before it is raised.

    A provider with **no key** is not one of those: it registers ``UNAVAILABLE``, the router skips
    it, and a call fails with ``provider.unavailable`` without touching the network (ADR 0020 §2).
    ELA starts on a machine where nobody has configured a key — it just cannot call a model.

    One function rather than several: the value of a composition root is that the whole wiring is
    readable in one place, and a reader who has to jump between helpers to know what ELA is bound
    to has lost exactly what this module exists to give.
    """
    # Before anything that could start the browser's driver, which inherits this environment:
    # every NODE_ variable out, by the prefix (M13.4, decision 4 of the review of 2026-09-30).
    removed = without_node_variables(os.environ)
    clock = SystemClock() if clock is None else clock
    if power is None:
        power = power_reading(platform.system())
    if show_folder is None:
        show_folder = folder_shower(platform.system())
    ids = UuidGenerator()
    database = make_engine(settings.persistence.db_url)
    try:
        # The columns too (M17.2b decisione 6): a database left before a migration that added a
        # column would start and fail at the first read, far from the cause. Together since M14.7:
        # a database several migrations behind lacks some of each, and the message says them all.
        absent = {
            "tables": await missing_tables(database),
            "columns": await missing_columns(database),
        }
        if any(absent.values()):
            named = " and ".join(
                f"the {what} {', '.join(one)}" for what, one in absent.items() if one
            )
            raise ConfigurationError(
                f"the database at {settings.persistence.db_url} is missing {named}. ELA does not "
                "migrate on start-up (ADR 0006): run `uv run alembic upgrade head` first."
            )

        audit = SqlAuditLog(database)
        repository = SqlTaskRepository(database)
        authorizations = SqlAuthorizationStore(database)
        approvals = SqlApprovalStore(database)
        results = SqlExecutionResultStore(database)
        devices = DeviceRegistry(
            SqlDeviceRegistry(database),
            clock,
            audit,
            ids,
            heartbeat_ttl=settings.devices.heartbeat_ttl,
        )
        enrollment = NodeEnrollment(SqlEnrollmentStore(database), devices, clock, ids)

        # The order of ADR 0022 §7: a provider, a registry that holds it, a router over the two.
        provider = anthropic_provider(clock, ids, settings=settings.anthropic)
        providers = ProviderRegistry((provider,))
        try:
            policy = settings.routing.policy()
            router = ModelRouter(policy, providers)
        except RoutingError as wrong:
            raise ConfigurationError(
                f"ELA_MODEL_ROUTES cannot be used ({wrong.code}): {wrong}. Unset it to fall back "
                "to the routing table of spec §25."
            ) from wrong
        # A route whose profile no model answers stops ELA here, with the variable named — the
        # ``.env`` that pinned a model the list no longer has (M14.6b, ADR 0067). A belief: the
        # defence is the refusal at the call, which the provider gives and the gate obeys.
        every_route_names_a_model(policy)

        # The scope of ``workspace.write_note`` and the life of a decision are configuration
        # since M8.3 (ADR 0025 §5, §6): the catalogue and the Guardian have always accepted them,
        # and until now this line was the reason they were constants. Since M13.12 the catalogue
        # comes after the router: the declaration of ``browser.guided`` names the model its default
        # route reads, as it names the sites (ADR 0062; decision 16) — a policy names one model.
        capabilities = production_catalogue(
            notes_scope=settings.core.notes_scope,
            fs_scope=settings.filesystem.scope,
            programs=settings.terminal.programs,
            sites=settings.browser.sites,
            guided_model=default_route_model(policy, GUIDED_ROUTE),
        )
        # What the scope opens, resolved once, and said and shown from here (M13.17, ADR 0074):
        # ``ela diagnostics`` reads this state, never the disk again. And no live policy of a file
        # covers a folder other than the one its preview showed (answer 48): the root is read only
        # here, so the check is exact.
        files = open_folders(
            settings.filesystem.root, settings.filesystem.scope, settings.ela_s_own()
        )
        await refuse_the_moved_policies(
            authorizations,
            capabilities,
            settings.filesystem.root,
            settings.filesystem.scope,
            clock.now(),
        )
        # Which device is the Core (M13.14, ADR 0068): a policy of ``fs.write`` covers only a step
        # placed here, and ``ela.permissions`` cannot import ``ela.devices`` to know it.
        guardian = PermissionGuardian(
            capabilities,
            clock,
            ids,
            audit,
            decision_ttl=settings.core.decision_ttl,
            core=LOCAL_DEVICE_ID,
        )

        # The same router object for both (ADR 0022 §10): the verifier of ``model.routed_as_asked``
        # recomputes the route, and a second policy would fail every verification.
        root = settings.workspace.workspace_dir
        root.mkdir(mode=WORKSPACE_MODE, parents=True, exist_ok=True)

        # Beside the database and never inside the workspace, and that is a permanent constraint
        # rather than this milestone's convenience (ADR 0029 §1): the workspace is what §23 calls
        # synchronised, and content in a folder something may one day sync leaves the machine
        # without anybody having decided it.
        captures = CaptureStore(settings.captures)

        # The one place that knows which operating system this is (architecture rule 27), for the
        # capture as for the probe: on anything but macOS ELA photographs nothing, and that is a
        # named object with a test rather than a branch buried in an adapter (ADR 0028, ADR 0029).
        #
        # An ``if``, never ``X if darwin else Y`` (ADR 0031, architecture rule 37): the side a
        # conditional *expression* does not take costs the 100% branch gate nothing — no missing
        # line, no missing arc — so a wiring written that way is proved on the runner it happens
        # to run on and nowhere else. As a statement the gate measures both arcs and refuses the
        # direction no test names. Recognition has its own timeout, measured against its own work:
        # unlike the capture it runs inside ELA's process and does degrade under load (2,7x
        # measured), so it does not inherit the capture's number (ADR 0030 §14).
        darwin = platform.system() == "Darwin"
        probe: PerceptionProbe
        screen: ScreenCapturePort
        recognition: TextRecognitionPort
        speech: SpeechPort
        listening: ListeningPort
        # The provider is built on every platform and answers everywhere: without a key or
        # without a voice it reports which of the two is missing and touches no network
        # (ADR 0020 §2's shape, ADR 0034 §5's two codes).
        online = ElevenLabsVoice(settings.elevenlabs)
        scratch = speech_dir_beside(settings.captures.capture_dir)
        # **Not behind the platform branch, and this is the correction of 2026-09-09.** The online
        # voice is not a macOS adapter: it holds a callable and a runner, and it answers
        # ``available()`` by looking for the player. Wiring ``UnsupportedSpeech`` here on Linux put
        # a port that reports *nothing at all* on the path — a silence the tool would have read as
        # success — and it also forced the machine's question in front of the key's. One object,
        # every platform, and it says which of the two things is missing.
        playing = OnlineSpeechCommand(
            synthesise=online.synthesise, unconfigured=online.unconfigured, directory=scratch
        )
        # Created here, with the mode every private directory of ELA has, because ``mkstemp`` on
        # a directory that is not there raises — and the adapter would report that as a player
        # that ended badly, for a player that was never started (found on the machine, M11.3).
        scratch.mkdir(mode=DIRECTORY_MODE, parents=True, exist_ok=True)
        if darwin:
            probe = DarwinProbe(timeout=settings.perception.probe_timeout)
            screen = ScreenCaptureCommand(timeout=settings.captures.capture_timeout)
            recognition = VisionTextRecognition(timeout=settings.captures.ocr_timeout)
            speech = SaySpeechCommand(
                timeout=settings.voice.voice_timeout, voice=settings.voice.voice_name
            )
            # The transcriber is named by absolute path and checked against its digest, so an
            # unconfigured install answers "I cannot listen" instead of trusting what is there.
            listening = DarwinListening(
                binary=settings.listen.stt_binary,
                model=settings.listen.stt_model,
                expected=(settings.listen.stt_binary_sha256, settings.listen.stt_model_sha256),
                language=settings.listen.listen_language,
                transcribe_timeout=settings.listen.stt_timeout.total_seconds(),
                directory=scratch,
            )
        else:
            probe = UnsupportedProbe()
            screen = UnsupportedScreenCapture()
            recognition = UnsupportedTextRecognition()
            speech = UnsupportedSpeech()
            listening = UnsupportedListening()
        # The terminal (M13.2): the identity of every declared program fixed **now**, once, in a
        # thread because it hashes each whole program (review of M13.2, 5a); the scope of M13.1
        # for the folder a command starts from; HOME and TMPDIR computed here, once, and never
        # read from ``os.environ`` by the tool (decision 1); the limits of what ``execve`` passes;
        # and the launcher that stops a command's group on the stop signal.
        stopping = asyncio.Event()
        # The vault's program, told to the terminal's table too (M13.9c, ADR 0066 §3): the
        # settings refused a configuration that makes it a program of the terminal **today**, and
        # the table asks again at every launch, where what a path leads to is what it leads to.
        vault_s = settings.accounts.vault_program
        programs = await asyncio.to_thread(
            lambda: Programs.fixed(settings.terminal.programs, never=vault_s)
        )
        terminal = Terminal(
            programs=programs,
            root=settings.filesystem.root,
            # The first folder the scope opens (M13.17, ADR 0074; answer 41): a command starts
            # from it, or a folder under it — the order of ELA_FS_SCOPE says which.
            scope=settings.filesystem.scope[0],
            timeout_seconds=settings.terminal.timeout_seconds,
            output_max_bytes=settings.terminal.output_max_bytes,
            home=str(Path.home()),
            temporary=tempfile.gettempdir(),
            argument_limits=argument_limits(platform.system()),
        )
        # The browser (M13.4, ADR 0052): the sites of ``ELA_BROWSER_SITES`` and their ``https``
        # origins — the one seam a test of the real browser replaces, held here to ``https`` by
        # ``tests/composition/test_browser_wiring.py`` —; a browser of ELA's own for every page,
        # with the four variables a program of the terminal gets (M6), started on the stop signal;
        # and a page handed to the verifier waits for its look no longer than the tool's time.
        closed_environment = {
            "PATH": CLOSED_PATH,
            "HOME": str(Path.home()),
            "TMPDIR": tempfile.gettempdir(),
            "LANG": LANGUAGE,
        }
        if browser is None:
            browser = PlaywrightBrowser(
                stopping,
                environment=closed_environment,
                kept=_lasting(BROWSER_TIMEOUT_SECONDS),
                system=platform.system(),
                closing=BROWSER_CLOSE_GRACE_SECONDS,
                killed=_kills_said(said),
            )
        # The browser with the profile that lasts (M13.9, ADR 0063 §4): Chrome for Testing on the
        # folder of ``ELA_BROWSER_PROFILE_DIR`` — the one place that reads that line, and the one
        # module it is handed to (architecture rule 69) —, with the environment and the deadline of
        # the empty browser, and the user's switch for the window, off at every start. And the
        # one question a page asked with a window needs answered — is this process inside a
        # session of the screen —, built on the probe the perception reads this machine with.
        window = WindowSwitch()
        if accounts is None:
            accounts = AccountChrome(
                stopping,
                environment=closed_environment,
                kept=_lasting(BROWSER_TIMEOUT_SECONDS),
                system=platform.system(),
                profile=settings.accounts.browser_profile_dir,
                shown=lambda: window.shown,
                closing=BROWSER_CLOSE_GRACE_SECONDS,
                killed=_kills_said(said),
                ended=_window_trail(audit, clock, ids),
                unforgotten=_history_said(said),
                on_a_screen=a_session_of_the_screen(probe),
            )
        # The vault (M13.9, ADR 0063 §2): the program of ``ELA_VAULT_PROGRAM``, with the same four
        # variables — the adapter adds the two of ``bw`` at each launch, and takes nothing from
        # ``os.environ`` —, behind the door of the tools: the identity of the program fixed **now**,
        # in a thread, and every closing told to the audit. Without a declared program there is a
        # door and nothing behind it: every use says which line to write.
        declared = vault_s
        if vault is None and declared is not None:
            vault = BitwardenVault(
                declared, environment=closed_environment, timeout_seconds=VAULT_TIMEOUT_SECONDS
            )
        # The line a locked vault is answered with names ELA's own command by its path, and the
        # folder of the ``.env`` this ELA read: its command reads the token there (decision 98).
        command, read = own_command(), env_file()
        door = await VaultDoor.fixed(
            vault,
            declared,
            clock=clock,
            closed=_vault_trail(audit, clock, ids),
            command=None if command is None else str(command),
            folder=None if read is None else str(read.parent),
        )
        browsing = Browsing(sites=settings.browser.sites, origin=https_origin)
        # The engine and the month's cap before the tools since M14.3 (ADR 0060): the room of the
        # guided sessions needs both, and the tool of ``browser.guided`` holds the room.
        engine = TaskEngine(
            repository,
            audit,
            clock,
            ids,
            approvals=approvals,
            actor=ELA_ACTOR,
            orphan_after=settings.core.orphan_after,
        )
        # The month's cap (M14.1, ADR 0057): one gate, which the executor applies where a call that
        # spends is about to leave, and which ``GET /spend`` reads — the same function, the same
        # rows (decision I).
        spending = SpendingGate(results, settings.spending.spending_cap_usd)
        # The guided sessions (M14.3, ADR 0060): the lock of ``run``, ELA's now; the gateway that
        # holds the key; the room where every gesture becomes a child task — it receives the runner
        # and the verifiers once they exist, the one late binding of this graph —; and a session of
        # Claude Code in a folder of ELA's beside the capture store.
        running: set[TaskId] = set()
        sessions = SessionRoom(
            engine=engine,
            repository=repository,
            results=results,
            capabilities=capabilities,
            spending=spending,
            gateway=anthropic_gateway(settings=settings.anthropic),
            running=running,
            audit=audit,
        )
        agents = ClaudeAgentSession(sessions_dir_beside(settings.captures.capture_dir))
        # The sessions that work on a project (M14.7, ADR 0083): on the user's subscription, so
        # with none of what the lines above hand over — no gate, no gateway, no key.
        questions = SqlQuestionStore(database)
        of_projects = project_sessions(settings, stopping)
        # The memory (M15.4, ADR 0087): nothing is read here, and no folder is made. The start-up
        # opens the one there is, and the first gesture of the user makes it. The forms of a key are
        # those the work of a project is looked at with.
        memory = MemoryRoom(
            settings.memory_dir,
            DiskMemoryFiles(settings.memory_dir),
            SqlMemoryIdentity(database),
            SqlMemoryYesStore(database),
            clock=clock,
            ids=ids,
            has_a_key=has_a_key,
            show=show_folder,
        )
        # The bell of the companion: built always, ready only when a topic is configured **and**
        # the process has bound an address a phone can open (dec. E). Not behind a branch, so that
        # ``/diagnostics`` can say which of the two is missing. Before the
        # room of the projects, which rings it too (ADR 0084 §10).
        rings: Ringing = bell or NtfyBell(
            topic=settings.ntfy.ntfy_topic,
            url=settings.ntfy.ntfy_url,
            timeout=settings.ntfy.ntfy_timeout_seconds,
        )
        seen = UserSeen()
        github = GitHubHost(settings.projects.github_token_file)
        # Every leg is a child task (ADR 0084 §6): the room is bound late, as the one above is, and
        # it shares the lock of ``run``.
        projects = ProjectRoom(
            sessions=of_projects,
            projects=SqlProjectStore(database),
            questions=questions,
            approvals=approvals,
            # GitHub (ADR 0085): the one object that reads the key, and only the room has it.
            host=github,
            engine=engine,
            repository=repository,
            capabilities=capabilities,
            audit=audit,
            clock=clock,
            ids=ids,
            running=running,
            ground=project_ground(settings, charge_reading(platform.system())),
            bell=rings,
            seen=seen,
            # How long a yes lasts from its answer (M4.3b, ADR 0090): the executor's own, below.
            authorization_ttl=settings.core.authorization_ttl,
            stopping=stopping,
        )
        # The room of the pages a task keeps between two of its steps (M13.10, ADR 0065 §3):
        # before the tools, which are handed it, and receiving nothing after — it hears a task end
        # from the engine's stop of that task, and ELA's own from the stop of ELA.
        pages = PageRoom(
            repository=repository,
            approvals=approvals,
            authorizations=authorizations,
            ends=engine.stop_signal,
            stopping=stopping,
            clock=clock,
            # How long a yes lasts from its answer (M4.3b, ADR 0090): the executor's own, below.
            authorization_ttl=settings.core.authorization_ttl,
            # The cap of a tenure held on a node (M13.11, S4; answer 292): the cap of a question.
            cap=MAX_APPROVAL_TTL,
        )
        # One guard of the disk for the process (M13.17, ADR 0074): the tools and the verifiers that
        # look under the root share it, so the waits it abandons are counted together.
        disk = Disk()
        # What ELA learns (M15.4, ADR 0088). The tools are made here because who walks the tasks ELA
        # gives itself, below, asks them what they can cost.
        learn = LearnTool(memory.learning, router, providers, clock, ids)
        supersede = SupersedeTool(memory.learning, router, providers, clock, ids)
        tools = production_tools(
            root=root,
            clock=clock,
            ids=ids,
            router=router,
            providers=providers,
            captures=captures,
            screen=screen,
            probe=probe,
            recognition=recognition,
            languages=settings.captures.ocr_languages,
            listening=listening,
            listen_enabled=settings.listen.listen_enabled,
            speech=speech,
            voice=settings.voice.voice_name,
            voice_enabled=settings.voice.voice_enabled,
            speech_online=playing,
            voice_id=settings.elevenlabs.elevenlabs_voice_id,
            model=settings.elevenlabs.elevenlabs_model,
            fs_root=settings.filesystem.root,
            terminal=terminal,
            launcher=ProcessGroupLauncher(stopping),
            browsing=browsing,
            browser=browser,
            gestures=sessions,
            sessions=agents,
            projects=projects,
            gateway=settings.api.base_url,
            accounts=accounts,
            vault=door,
            not_now=while_the_user_signs_in(accounts),
            pages=pages,
            # What ELA uses to exist (M13.14, ADR 0068): the list the root was checked against at
            # the start-up, and no write of ELA's reaches it — under a yes or under a policy.
            protected=settings.ela_s_own(),
            learn=(learn, supersede),
            disk=disk,
        )
        verifiers = production_verifiers(
            root=root,
            router=router,
            captures=captures,
            fs_root=settings.filesystem.root,
            programs=programs,
            browser=browser,
            browser_seconds=float(BROWSER_TIMEOUT_SECONDS),
            gestures=sessions,
            sessions=agents,
            projects=projects,
            audit=audit,
            accounts=accounts,
            learned=(LearnVerifier(memory.presences), SupersedeVerifier(memory.presences)),
            # What ELA uses to exist (M13.17, ADR 0074): no verifier reads it either.
            protected=settings.ela_s_own(),
            disk=disk,
        )

        # Which tools this machine has is not something the registry can know (ADR 0016 §4), and
        # without the names no node is ever eligible and every task waits. Since M6.1b this also
        # *reconciles*: a capability added since the last start is written into the row here, and
        # one withdrawn disappears from it (ADR 0035 §2). It comes **before** the heartbeat on
        # purpose — the reconciliation writes the row it read, so it must not be able to lose the
        # sign of life ELA writes below, once the executor that says what it is doing exists.
        await devices.ensure_local(available_tools=tuple(tool.name for tool in tools.tools()))
        orchestrator = DeviceOrchestrator(
            devices,
            tools,
            audit,
            ids,
            clock,
            verifiers=verifiers,
            capabilities=capabilities,
            carried=VERIFIED_ON_THE_NODE,
        )
        assignments = Assignments(
            SqlAssignmentStore(database),
            engine=engine,
            repository=repository,
            results=results,
            devices=devices,
            audit=audit,
            clock=clock,
            ids=ids,
            ttl=settings.core.assignment_ttl,
            cap=settings.core.assignment_cap,
        )
        executor = Executor(
            registry=capabilities,
            tools=tools,
            verifiers=verifiers,
            guardian=guardian,
            engine=engine,
            repository=repository,
            authorizations=authorizations,
            approvals=approvals,
            results=results,
            audit=audit,
            clock=clock,
            ids=ids,
            actor=ELA_ACTOR,
            assignments=assignments,
            bell=rings,
            authorization_ttl=settings.core.authorization_ttl,
            approval_ttl=settings.core.approval_ttl,
            spending=spending,
            # The room of the guided sessions: asked for its word when a step a session's model
            # wrote is decided, and by nobody else (M13.9, ADR 0063 §1).
            sessions=sessions,
            # The sites a read on a node is bounded by, carried in its order (M13.11, ADR 0075 §5):
            # the same tuple the Core's own tool is built with.
            browser_sites=settings.browser.sites,
            pages=pages,
            # What a project asks is told by its own bell, which hears what the user wants of it
            # (M14.7, ADR 0085 §2): the room knows whose task it is.
            told_elsewhere=projects.tells,
            # Who has the words behind the ids of a plan of ELA's (M15.4, ADR 0088 §2).
            references=MemoryReferences(memory.learning),
        )
        # And it is alive: the local node *is* this process, so ELA can say so about itself
        # without claiming anything it does not know (§16). A node registered and never heard
        # from is UNAVAILABLE, and no step would ever be placed on it (ADR 0016 §3). Keeping it
        # alive over time is the heartbeat's own (M13.3, ADR 0048 §2): the runner asks it for a
        # beat before every placement, and the application's lifespan runs its loop.
        #
        # And what it runs on, read at every beat (M12.3c): the machine's answer, ``UNKNOWN`` where
        # nothing reads it. ``UNKNOWN`` is sent when a reading fails, too: an old belief left
        # standing would weigh in the next placement, and a periodic belief never decides an action
        # (ADR 0029 §7; the review of M12.3c, 2026-09-16).
        #
        # And what it is doing, which is the executor's to say — the one module that runs a tool
        # here —, so the heartbeat comes after the executor (M13.3, ADR 0048 §13): ``BUSY`` while
        # a tool runs on this machine, from its start to its result stored. A step waiting for the
        # user's yes occupies nothing.
        heartbeat = LocalHeartbeat(
            devices,
            power,
            busy=executor.running_here,
            period=period_of(settings.devices.heartbeat_ttl),
        )
        await heartbeat.beat()
        runner = TaskRunner(
            engine=engine,
            orchestrator=orchestrator,
            executor=executor,
            repository=repository,
            results=results,
            audit=audit,
            assignments=assignments,
            beat=heartbeat,
            pages=pages,
        )
        sessions.bind(runner=runner, verifiers=verifiers)
        projects.bind(runner=runner, verifiers=verifiers)

        # The Planner (M14.2, ADR 0058): the routing table's task types are data the root supplies,
        # like ``live_states`` below — the vocabulary the model may route a step on (ADR 0022 §6).
        planner = Planner(
            engine=engine,
            runner=runner,
            repository=repository,
            results=results,
            approvals=approvals,
            capabilities=capabilities,
            tools=tools,
            verifiers=verifiers,
            router=router,
            task_types=policy.task_types(),
        )
        # The tasks ELA gives itself (M15.4, ADR 0088 §1): one at a time, under the lock of ``run``,
        # and only with room left in the month for a plan of the person's.
        errands = Errands(
            engine=engine,
            runner=runner,
            repository=repository,
            capabilities=capabilities,
            verifiers=verifiers,
            spending=spending,
            lessons=learn,
            overs=supersede,
            a_plan=planner.worst_case,
            running=running,
            clock=clock,
        )

        # The same probe object the capture tool preflights with: one reader of this machine, so
        # "what ELA believes" and "what ELA checks before acting" cannot come from two places
        # that disagree. They are still two *reads* — a periodic belief never decides an action
        # (ADR 0029 §7).
        perception = PerceptionCore(probe, clock, settings.perception)

        # ``live_states`` is data the root supplies, not a judgement the composer makes: the
        # composer may not import the state machine (rule 10, import-linter contract 7), and
        # inventing a second copy of "which states are still alive" is how two lists drift apart.
        # ``LIVE_STATES`` is the engine's own, derived from the terminal set it already owns.
        context = ContextCore(
            repository=repository,
            approvals=approvals,
            devices=devices,
            clock=clock,
            settings=settings.context,
            live_states=LIVE_STATES,
            local_device_id=LOCAL_DEVICE_ID,
        )
    except BaseException:
        await database.dispose()
        raise

    return Ela(
        settings=settings,
        clock=clock,
        ids=ids,
        database=database,
        audit=audit,
        audit_verifier=audit,
        repository=repository,
        authorizations=authorizations,
        approvals=approvals,
        results=results,
        capabilities=capabilities,
        guardian=guardian,
        providers=providers,
        router=router,
        tools=tools,
        verifiers=verifiers,
        devices=devices,
        enrollment=enrollment,
        power=power,
        heartbeat=heartbeat,
        engine=engine,
        orchestrator=orchestrator,
        executor=executor,
        runner=runner,
        running=running,
        sessions=sessions,
        questions=questions,
        projects=projects,
        memory=memory,
        errands=errands,
        no_projects=no_projects(of_projects),
        package_sites=PACKAGE_SITES,
        taking=taking(settings),
        beginning=beginning(settings),
        pages=pages,
        agents=agents,
        planner=planner,
        assignments=assignments,
        bell=rings,
        seen=seen,
        serving_at=rings.serving_at,
        captures=captures,
        context=context,
        speech=speech,
        stopping=stopping,
        browser=browser,
        accounts=accounts,
        window=window,
        vault=door,
        speech_dir=scratch,
        disk=disk,
        files=files,
        speech_online=playing,
        listening=listening,
        removed_from_environment=removed,
        spending=spending,
        audition=Audition(
            speak=_audition_speaker(online, playing),
            play=_sample(online, playing),
            catalogue=settings.audition.catalogue,
        ),
        perception=perception,
    )
