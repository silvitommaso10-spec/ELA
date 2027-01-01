"""The registries of tools and verifiers (spec §28, §63; ADR 0013 §10, ADR 0014 §2).

:class:`ToolRegistry` implements :class:`~ela.ports.ToolRegistryPort` and
:class:`VerifierRegistry` implements :class:`~ela.ports.VerifierRegistryPort`: one entry per
capability, fixed at construction. Like the capability catalogue (ADR 0010 §1) neither has a
way to change after it is built: what ELA can *execute* and what it can *verify* are decided
when the registries are, and every entry is keyed by its own ``capability_id`` — there is no
argument through which a tool or a verifier could claim another capability.
:func:`tools_v01` and :func:`verifiers_v01` build the pairs of v0.1, mirrors of
``catalogue_v01``; :func:`production_tools` and :func:`production_verifiers` build what the
composition root runs, mirrors of ``production_catalogue``. Every tool has its verifier, and a
capability without both is not executable.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Final

from ela.domain import CapabilityId
from ela.permissions import BROWSER_ACT, BROWSER_ACT_AS_YOU, BROWSER_READ, BROWSER_READ_AS_YOU
from ela.ports import (
    AccountBrowser,
    AgentSession,
    AlreadyExistsError,
    AuditLog,
    Browser,
    Clock,
    CommandLauncher,
    Gestures,
    IdGenerator,
    ListeningPort,
    ModelRouterPort,
    PerceptionProbe,
    ProjectWork,
    ProviderRegistryPort,
    ScreenCapturePort,
    SpeechPort,
    StopPoint,
    TaskPages,
    TextRecognitionPort,
    ToolPort,
    VerifierPort,
)
from ela.tools.account import (
    AccountActTool,
    AccountActVerifier,
    AccountReadTool,
    AccountReadVerifier,
    LoginTool,
    LoginVerifier,
)
from ela.tools.base import NotNow
from ela.tools.browser import (
    BROWSER_TIMEOUT_SECONDS,
    BrowserActTool,
    BrowserReadTool,
    Browsing,
    https_origin,
)
from ela.tools.browser_files import (
    AccountDownloadTool,
    AccountFileDownloadedVerifier,
    AccountUploadTool,
    AccountUploadVerifier,
    BrowserDownloadTool,
    BrowserUploadTool,
    FileDownloadedVerifier,
    UploadVerifier,
)
from ela.tools.disk import Disk
from ela.tools.echo import EchoTool
from ela.tools.errors import (
    NotIdempotentError,
    RelocationError,
    SilentRootError,
    SilentStopPointError,
    SilentVerifierError,
    ToolNotFound,
    UndeclaredNumbersError,
    VerifierNotFound,
)
from ela.tools.fs import FS_READ, FS_WRITE, FsReadTool, FsWriteTool
from ela.tools.github import GITHUB_TRADES, GitHubTool
from ela.tools.guided import SESSION_AS_YOU, BrowserGuidedTool, BrowserGuidedVerifier
from ela.tools.listen import ListenTool
from ela.tools.memory import MemoryTool, MemoryVerifier
from ela.tools.model import ModelCompleteTool
from ela.tools.notes import WriteNoteTool
from ela.tools.programs import Programs
from ela.tools.projects import PROJECT_TRADES, ProjectTool, ProjectVerifier
from ela.tools.screen import CaptureScreenTool, CaptureStore
from ela.tools.screen_text import ReadScreenTextTool
from ela.tools.terminal import Terminal, TerminalRunTool
from ela.tools.vault import VaultDoor
from ela.tools.verifiers import (
    ONLINE_SPEECH_VERIFIER_NAME,
    BrowserActVerifier,
    BrowserReadVerifier,
    CaptureScreenVerifier,
    EchoVerifier,
    FsReadVerifier,
    FsWriteVerifier,
    ListenVerifier,
    ModelCompleteVerifier,
    ReadScreenTextVerifier,
    SpeakVerifier,
    TerminalRunVerifier,
    WriteNoteVerifier,
)
from ela.tools.voice import SpeakTool
from ela.tools.voice_online import VOICE_SPEAK_ONLINE, SpeakOnlineTool

VERIFIED_ON_THE_NODE: Final[frozenset[CapabilityId]] = frozenset(
    {FS_READ, FS_WRITE, BROWSER_READ, BROWSER_ACT, BROWSER_READ_AS_YOU, BROWSER_ACT_AS_YOU}
)
"""The capabilities a node verifies on its own machine (M13.3, ADR 0048): their verifier reads the
machine, and a node that has a root carries it with the tool. **And since M13.11 the browser
without accounts** (ADR 0075 §3): ``browser.read`` and ``browser.act``, whose verifier looks at the
page in the browser that opened it — on a node, the node's —, carried by a node that built them.
**And since S2 the two «with your accounts»** (ADR 0079): ``browser.read_as_you`` and
``browser.act_as_you``, on the node's own profile; ``browser.login`` stays on the Core (M13.21).

**A constant, and the one source**: :func:`node_verifiers` builds these verifiers on the node's
root, and the composition hands this set to the orchestrator, whose filter F7 lets them go to a node
— «the verifier reads the machine, and no node carries it» is what stays on the Core. The Core knows
which verifiers a node carries because it is the same code, as it knows the names of its tools."""

__all__ = [
    "VERIFIED_ON_THE_NODE",
    "ToolRegistry",
    "VerifierRegistry",
    "node_tools",
    "node_verifiers",
    "production_tools",
    "production_verifiers",
    "tools_v01",
    "verifiers_v01",
]


class ToolRegistry:
    """Tools by capability id, frozen at construction (port ``ToolRegistryPort``).

    **Every tool declares whether it is idempotent, and none may stay silent** (M5.3, then M7.2).
    Since M13.2 it also declares which numbers of its result enter the audit (``audit_numbers``),
    and the same silence is refused the same way; since M13.3 whether a node's expired claim of it
    may be placed again (``relocatable``), refused silent and refused ``True`` beside an
    ``idempotent`` ``False``.
    Until M7.2 the registry accepted only ``True``, because crash window 7a was repaired by
    running the tool again and that repair is safe only while twice is once. ADR 0021 §1 brings
    the STARTED protocol the guard was waiting for, so ``False`` is now a legal answer: the
    executor writes a STARTED record before such a tool acts and never runs it twice for one
    step. What is still refused is a tool that declares *nothing*, or something that is not a
    boolean — the executor reads this flag to choose between repeating a run and refusing to,
    and a doubt is not a yes (§33).
    """

    __slots__ = ("_tools",)

    def __init__(self, tools: Iterable[ToolPort]) -> None:
        table: dict[CapabilityId, ToolPort] = {}
        for tool in tools:
            declared = getattr(tool, "idempotent", None)
            if not isinstance(declared, bool):
                raise NotIdempotentError(tool.capability_id, tool.name, declared)
            _relocation_of(tool, idempotent=declared)
            _numbers_of(tool)
            _stop_point_of(tool)
            _root_of(tool)
            if tool.capability_id in table:
                raise AlreadyExistsError("tool", tool.capability_id)
            table[tool.capability_id] = tool
        self._tools: Mapping[CapabilityId, ToolPort] = MappingProxyType(table)

    def get(self, capability_id: CapabilityId) -> ToolPort:
        """The tool for this capability; :class:`ToolNotFound` if there is none."""
        try:
            return self._tools[capability_id]
        except KeyError:
            raise ToolNotFound(capability_id) from None

    def tools(self) -> tuple[ToolPort, ...]:
        """Every tool, in construction order."""
        return tuple(self._tools.values())


def _relocation_of(tool: ToolPort, *, idempotent: bool) -> None:
    """Refuse a tool that does not say whether its claimed work may move, or says it can move what
    cannot be repeated (M13.3, ADR 0048)."""
    declared = getattr(tool, "relocatable", None)
    if not isinstance(declared, bool):
        raise RelocationError(
            tool.capability_id,
            tool.name,
            f"declares no boolean relocatable (it says {declared!r}): whether a node's expired "
            "claim is placed again or closed interrupted is unknown",
        )
    if declared and not idempotent:
        raise RelocationError(
            tool.capability_id,
            tool.name,
            "declares relocatable True and idempotent False: what cannot be done again here is "
            "not done again elsewhere",
        )


def _root_of(one: ToolPort | VerifierPort) -> None:
    """Refuse a tool or a verifier that does not say whether it looks under ``ELA_FS_ROOT``
    (M13.17, ADR 0074): silence would read as «it does not», and the closed worlds of the guard of
    the disk and of ELA's own places are derived from the ones that say it does."""
    declared = getattr(one, "under_the_root", None)
    if not isinstance(declared, bool):
        raise SilentRootError(one.capability_id, one.name, declared)


def _stop_point_of(tool: ToolPort) -> None:
    """Refuse a tool that does not say where it listens for the stop of its task (M6.3c, ADR 0054
    §3): silence would read as «it listens», and a doubt is not a yes (§33)."""
    declared = getattr(tool, "stop_point", None)
    if not isinstance(declared, StopPoint):
        raise SilentStopPointError(
            tool.capability_id,
            tool.name,
            f"declares no StopPoint as stop_point (it says {declared!r}): where the stop of its "
            "task reaches it is unknown",
        )
    for half in (declared.here, declared.on_a_node):
        if half is not None and (not isinstance(half, str) or not half.strip()):
            raise SilentStopPointError(
                tool.capability_id,
                tool.name,
                f"declares a stop_point half that is neither a sentence nor None: {half!r}",
            )


def _numbers_of(tool: ToolPort) -> None:
    """Refuse a tool whose numbers for the audit are silent, or read outside its result (M13.2).

    The same doubt as an undeclared ``idempotent`` (§33): the executor writes into
    ``TOOL_EXECUTED`` what these keys point at, and a key that does not start in the tool's own
    ``output_keys`` points at something nobody declared the tool produces.
    """
    declared = getattr(tool, "audit_numbers", None)
    if not isinstance(declared, frozenset) or not all(isinstance(key, str) for key in declared):
        raise UndeclaredNumbersError(
            tool.capability_id,
            tool.name,
            f"declares no frozenset of keys as audit_numbers (it says {declared!r}): which numbers "
            "of its result enter the audit is unknown",
        )
    keys: frozenset[str] = getattr(tool, "output_keys", frozenset())
    outside = sorted(key for key in declared if key.partition(".")[0] not in keys)
    if outside:
        raise UndeclaredNumbersError(
            tool.capability_id,
            tool.name,
            f"declares audit_numbers {outside} outside its output_keys: only what its result "
            "holds may enter the audit",
        )


class VerifierRegistry:
    """Verifiers by capability id, frozen at construction (port ``VerifierRegistryPort``).

    **Every verifier declares whether it reads the machine it runs on, and none may stay silent**
    (M12.2, ADR 0038 §14) — the rule :class:`ToolRegistry` applies to ``idempotent``. The
    orchestrator reads the flag to keep on this machine a capability whose verifier reads this
    machine's disk, and a verifier that forgot to say must not read as one that may travel.
    """

    __slots__ = ("_verifiers",)

    def __init__(self, verifiers: Iterable[VerifierPort]) -> None:
        table: dict[CapabilityId, VerifierPort] = {}
        for verifier in verifiers:
            declared = getattr(verifier, "reads_the_machine", None)
            if not isinstance(declared, bool):
                raise SilentVerifierError(verifier.capability_id, verifier.name, declared)
            _root_of(verifier)
            if verifier.capability_id in table:
                raise AlreadyExistsError("verifier", verifier.capability_id)
            table[verifier.capability_id] = verifier
        self._verifiers: Mapping[CapabilityId, VerifierPort] = MappingProxyType(table)

    def get(self, capability_id: CapabilityId) -> VerifierPort:
        """The verifier of this capability; :class:`VerifierNotFound` if there is none."""
        try:
            return self._verifiers[capability_id]
        except KeyError:
            raise VerifierNotFound(capability_id) from None

    def verifiers(self) -> tuple[VerifierPort, ...]:
        """Every verifier, in construction order."""
        return tuple(self._verifiers.values())


def tools_v01(
    *,
    root: Path | str,
    clock: Clock,
    ids: IdGenerator,
    router: ModelRouterPort,
    providers: ProviderRegistryPort,
) -> ToolRegistry:
    """The three tools of v0.1, in the order of the catalogue (§29).

    ``router`` decides which provider answers ``model.complete`` and with which profile (§25,
    ADR 0022), and ``providers`` is where the name it chose is resolved. Both are mandatory: a
    registry that quietly dropped the third tool when nobody passed them would make a capability
    disappear from what ELA can do, and a provider with no credentials already has a way to say
    so — it registers ``UNAVAILABLE``, the router skips it, and if there is nothing else the call
    fails with ``provider.unavailable`` without touching the network (ADR 0020 §2).
    """
    return ToolRegistry(
        (
            EchoTool(clock, ids),
            WriteNoteTool(root, clock, ids),
            ModelCompleteTool(router, providers, clock, ids),
        )
    )


def production_tools(
    *,
    root: Path | str,
    clock: Clock,
    ids: IdGenerator,
    router: ModelRouterPort,
    providers: ProviderRegistryPort,
    captures: CaptureStore,
    screen: ScreenCapturePort,
    probe: PerceptionProbe,
    recognition: TextRecognitionPort,
    languages: tuple[str, ...],
    listening: ListeningPort,
    listen_enabled: bool,
    speech: SpeechPort,
    voice: str,
    voice_enabled: bool,
    speech_online: SpeechPort,
    voice_id: str | None,
    model: str,
    fs_root: Path | str,
    terminal: Terminal,
    launcher: CommandLauncher,
    browsing: Browsing,
    browser: Browser,
    gestures: Gestures,
    sessions: AgentSession,
    projects: ProjectWork,
    gateway: str,
    accounts: AccountBrowser,
    vault: VaultDoor,
    not_now: NotNow,
    pages: TaskPages,
    protected: Mapping[str, Path],
    learn: Sequence[MemoryTool],
    disk: Disk | None = None,
) -> ToolRegistry:
    """What the composition root builds: v0.1's three, plus what the phases after it added.

    ``production_`` says **when** it is used; :func:`tools_v01` says **what it contains**. Both
    exist and neither is redundant — ADR 0029 §13: *v0.1 does not get folded into, it gets stood
    beside*, and the precedent is M10.1's, where ``/perception`` was left out of the v0.1 route
    count rather than quietly folded in.

    ``not_now`` is the one question the tools that look at the screen or listen are handed
    (M13.9, ADR 0063 §7): mandatory, like the browser — whoever builds this registry says when
    ELA must not look, and a registry built without an answer would look always.

    ``pages`` is the room of the pages a task keeps between two of its steps (M13.10, ADR 0065
    §3): mandatory, and the same room for the five tools of the two browsers — one page per task,
    whichever browser it is on.

    ``protected`` is what ELA uses to exist, named and resolved (M13.14, ADR 0068): the tools that
    write under ``fs_root`` — ``fs.write`` and the two downloads — never reach it, and since M13.15
    (ADR 0071) the ones that read there — ``fs.read`` and the two uploads — never read it; since
    M13.17 (ADR 0074) ``terminal.run`` never starts a command from a folder that is, or lies
    inside, one of those places.
    Mandatory, like ``pages``: a registry built without it would write anywhere under the root.

    ``learn`` are the two tools of the memory, and they come already made (M15.4, ADR 0088): who
    walks the tasks ELA gives itself asks the same objects what they can cost.

    ``disk`` is the guard every look, read and write under ``fs_root`` passes (M13.17, ADR 0074):
    **one per process**, the composition's, so that the waits it abandons are counted together; a
    registry built without it makes one of its own, shared by its tools.
    """
    disk = Disk() if disk is None else disk
    return ToolRegistry(
        (
            *tools_v01(root=root, clock=clock, ids=ids, router=router, providers=providers).tools(),
            CaptureScreenTool(captures, screen, probe, clock, ids, not_now=not_now),
            ListenTool(
                captures, listening, probe, clock, ids, enabled=listen_enabled, not_now=not_now
            ),
            ReadScreenTextTool(
                captures, recognition, clock, ids, languages=languages, not_now=not_now
            ),
            SpeakTool(speech, clock, ids, voice=voice, enabled=voice_enabled),
            SpeakOnlineTool(
                speech_online, clock, ids, voice_id=voice_id, model=model, enabled=voice_enabled
            ),
            # The filesystem outside the workspace (M13.1). ``fs_root`` is not ``root``: the
            # workspace is ELA's own folder, this is the one the user declared with
            # ``ELA_FS_ROOT``, and neither tool ever creates it.
            FsReadTool(fs_root, clock, ids, protected=protected, disk=disk),
            FsWriteTool(fs_root, clock, ids, protected=protected, disk=disk),
            # The terminal (M13.2): the programs with the identity of the start-up, the scope of
            # M13.1 for the folder, and the launcher the composition built around the stop signal.
            TerminalRunTool(terminal, launcher, clock, ids, protected=protected, disk=disk),
            # The browser (M13.4): the declared sites and their origins, and one browser of ELA's
            # own, empty for every page. Not in :func:`node_tools`: it does not travel (form A).
            BrowserReadTool(browsing, browser, clock, ids, pages=pages),
            BrowserActTool(browsing, browser, clock, ids, pages=pages),
            # The browser guided by a model (M14.3, ADR 0060): the room of the sessions, where
            # every gesture becomes a child task, and a session of Claude Code with no tools of its
            # own. The same router and providers as ``model.complete``: one route for the model.
            BrowserGuidedTool(gestures, sessions, router, providers, clock, ids, gateway=gateway),
            # The browser with the user's accounts (M13.9, ADR 0063): **another browser**, and the
            # same declared sites. The two tools of the empty browser are handed ``browser`` and
            # these ``accounts`` — never the other way: no tool of the empty browser can open the
            # folder of the profile, and a test of the composition holds it both ways. The login
            # is the one tool that holds the door of the vault.
            AccountReadTool(browsing, accounts, clock, ids, pages=pages),
            AccountActTool(browsing, accounts, clock, ids, pages=pages),
            LoginTool(browsing, accounts, vault, clock, ids, pages=pages),
            # The same session, with the profile (M13.9): the same room, the same gateway, and its
            # gestures are the two tools above — never the empty browser's.
            BrowserGuidedTool(
                gestures,
                sessions,
                router,
                providers,
                clock,
                ids,
                gateway=gateway,
                kind=SESSION_AS_YOU,
            ),
            # The files from the browser (M13.13, ADR 0066): the declared root of ``fs.*`` — a
            # download is judged as a write under it, an upload as a read —, the declared sites,
            # and each browser for its own two. None of the four is a gesture of a guided session.
            BrowserDownloadTool(
                fs_root, browsing, browser, clock, ids, protected=protected, pages=pages, disk=disk
            ),
            AccountDownloadTool(
                fs_root, browsing, accounts, clock, ids, protected=protected, pages=pages, disk=disk
            ),
            BrowserUploadTool(
                fs_root, browsing, browser, clock, ids, protected=protected, pages=pages, disk=disk
            ),
            AccountUploadTool(
                fs_root, browsing, accounts, clock, ids, protected=protected, pages=pages, disk=disk
            ),
            # The work on a project (M14.7, ADR 0084): three trades of one tool, which says which
            # project and nothing else. The room reads what comes next, and the yes it is under.
            *(ProjectTool(one, projects, clock, ids) for one in PROJECT_TRADES),
            # And what of it goes to GitHub (ADR 0085): three trades that name three places. None
            # of them merges.
            *(GitHubTool(one, projects, clock, ids) for one in GITHUB_TRADES),
            # What ELA learns from what the person says (M15.4, ADR 0088).
            *learn,
        )
    )


def verifiers_v01(*, root: Path | str, router: ModelRouterPort) -> VerifierRegistry:
    """The verifiers of the tools of :func:`tools_v01`, on the same workspace ``root``.

    No clock and no id source: a verifier creates no entity. ``router`` is the **same** port the
    tools were given, and it is asked the same question again: a verifier that read the route out
    of the result would be checking the tool's word, and a verifier that had a policy of its own
    would be checking a second opinion (ADR 0022 §10). No provider: the verifier of
    ``model.complete`` reads the result of the call and never makes another one.
    """
    return VerifierRegistry(
        (EchoVerifier(), WriteNoteVerifier(root), ModelCompleteVerifier(router))
    )


def node_tools(
    *,
    clock: Clock,
    ids: IdGenerator,
    router: ModelRouterPort,
    providers: ProviderRegistryPort,
    speech: SpeechPort,
    voice: str,
    voice_enabled: bool,
    speech_online: SpeechPort,
    voice_id: str | None,
    model: str,
    fs_root: Path | None,
    protected: Mapping[str, Path],
    disk: Disk | None = None,
    browser: Browser | None = None,
    pages: TaskPages | None = None,
    origin: Callable[[str], str] = https_origin,
    accounts: AccountBrowser | None = None,
) -> ToolRegistry:
    """What a node runs: the four capabilities that travel (M12.1 D15, M12.2 dec. L, M12.3 dec. F),
    ``fs.read`` and ``fs.write`` on a node that has a root (M13.3, ADR 0048), and ``browser.read``
    and ``browser.act`` on a node that has a browser (M13.11, ADR 0075 §3).

    Three families — the echo, the model, the voice — and four classes, because the voice has two
    implementations and both are a voice. Beside :func:`production_tools` and :func:`tools_v01`
    rather than derived from either, for the reason ADR 0029 §13 gives and this milestone needs
    twice over: a list is something a reader can see and a test can pin, and a subset computed at
    run time would make **a capability added to the Core start travelling by itself** — which is
    exactly the decision D15 reserves for a person.

    What is missing is the point. ``workspace.write_note``, the screen and the microphone stay on
    the Core because their verifiers read *this* machine, and the first of the three is the one
    that matters: its verifier rereads the Core's workspace and its sha256, so a note written on a
    node would be checked against a folder the node never touched — and could come back **true**,
    for a note the Core had of its own. A false yes is worse than a failure, which is why the
    filter refuses that node before the question is asked (M12.2 dec. L).

    No workspace root and no capture store among the arguments, and that is the shape of the
    claim: a node has nothing to write them to. **A root of the user's is another matter** (M13.3):
    ``fs_root`` is ``ELA_FS_ROOT`` in the node's ``.env``, optional there, and with it the node
    builds the two tools of the filesystem, whose verifiers it carries (:func:`node_verifiers`) —
    they read *this* machine, which on a node is the right one. ``None`` builds neither: without a
    root the tool has nothing to act on, and the node does not declare what it does not have.
    ``protected`` is what the node uses to exist (M13.14, ADR 0068): no write of ``fs.write``
    reaches it, and since M13.15 (ADR 0071) no read of ``fs.read``.

    ``browser`` is the node's browser, built by the composition only with the line of the
    ``.env`` that asks for it and the browser found at start-up (answer 275); ``pages`` the room of
    a node, which keeps no page between two steps — a chain that continues does not go to a node
    until S4 (M13.11, S1, 11). **The node does not read** ``ELA_BROWSER_SITES``: the boundary of a
    read arrives with each order (answer 273), and the tools are built with none. ``origin`` is
    ``https`` in production, and the seam a test of the real browser names (S1, 8).
    """
    tools: list[ToolPort] = [
        EchoTool(clock, ids),
        ModelCompleteTool(router, providers, clock, ids),
        SpeakTool(speech, clock, ids, voice=voice, enabled=voice_enabled),
        SpeakOnlineTool(
            speech_online, clock, ids, voice_id=voice_id, model=model, enabled=voice_enabled
        ),
    ]
    if fs_root is not None:
        disk = Disk() if disk is None else disk
        tools.extend(
            (
                FsReadTool(fs_root, clock, ids, protected=protected, disk=disk),
                FsWriteTool(fs_root, clock, ids, protected=protected, disk=disk),
            )
        )
    if browser is not None and pages is not None:
        browsing = Browsing(sites=(), origin=origin)
        tools.extend(
            (
                BrowserReadTool(browsing, browser, clock, ids, pages=pages),
                BrowserActTool(browsing, browser, clock, ids, pages=pages),
            )
        )
    # The two «with your accounts» on the node's own profile (M13.11, S2, 8; ADR 0079): their
    # boundary is the one site each names, never a list; the login stays on the Core (M13.21).
    if accounts is not None and pages is not None:
        browsing = Browsing(sites=(), origin=origin)
        tools.extend(
            (
                AccountReadTool(browsing, accounts, clock, ids, pages=pages),
                AccountActTool(browsing, accounts, clock, ids, pages=pages),
            )
        )
    return ToolRegistry(tools)


def node_verifiers(
    fs_root: Path | None,
    protected: Mapping[str, Path],
    disk: Disk | None = None,
    browser: Browser | None = None,
    browser_seconds: float = float(BROWSER_TIMEOUT_SECONDS),
    accounts: AccountBrowser | None = None,
) -> VerifierRegistry:
    """What a node verifies on its own machine: :data:`VERIFIED_ON_THE_NODE`, on its root (M13.3),
    and on its browser (M13.11, ADR 0075 §3).

    Beside :func:`node_tools` and for its reason — a list that is read and pinned, not a subset
    computed. The verifiers read the node's disk, which is where the effect happened: the one
    place from which a verifier that reads the machine proves anything (ADR 0038 §14). Empty with
    no root, as the tools are; and the browser's look at the page in the browser that opened it,
    with the tool's own time, only with the browser.
    """
    verifiers: list[VerifierPort] = []
    if fs_root is not None:
        disk = Disk() if disk is None else disk
        verifiers.extend(
            (
                FsReadVerifier(fs_root, protected=protected, disk=disk),
                FsWriteVerifier(fs_root, protected=protected, disk=disk),
            )
        )
    if browser is not None:
        verifiers.extend(
            (
                BrowserReadVerifier(browser, browser_seconds),
                BrowserActVerifier(browser, browser_seconds),
            )
        )
    if accounts is not None:
        verifiers.extend(
            (
                AccountReadVerifier(accounts, browser_seconds),
                AccountActVerifier(accounts, browser_seconds),
            )
        )
    return VerifierRegistry(verifiers)


def production_verifiers(
    *,
    root: Path | str,
    router: ModelRouterPort,
    captures: CaptureStore,
    fs_root: Path | str,
    programs: Programs,
    browser: Browser,
    browser_seconds: float,
    gestures: Gestures,
    sessions: AgentSession,
    projects: ProjectWork,
    audit: AuditLog,
    accounts: AccountBrowser,
    learned: Sequence[MemoryVerifier],
    protected: Mapping[str, Path],
    disk: Disk | None = None,
) -> VerifierRegistry:
    """The verifiers of :func:`production_tools`, one per capability.

    ``captures`` is the same store the tool writes into, and only its *directory* and its TTL are
    taken: the verifier reaches the read-only classification of :mod:`ela.tools.captures` and
    never the store's writing side (architecture rule 18). See :func:`production_tools` for why
    this and :func:`verifiers_v01` both exist. ``disk`` is :func:`production_tools`'s guard.
    """
    disk = Disk() if disk is None else disk
    return VerifierRegistry(
        (
            *verifiers_v01(root=root, router=router).verifiers(),
            CaptureScreenVerifier(captures.directory, captures.settings.capture_ttl),
            ListenVerifier(captures.directory, captures.settings.capture_ttl),
            ReadScreenTextVerifier(captures.directory, captures.settings.capture_ttl),
            SpeakVerifier(),
            # The same class, a second capability: two permissions over one act, verified by the
            # same two conditions (ADR 0034 §6). What differs is which grant was spent.
            SpeakVerifier(VOICE_SPEAK_ONLINE, name=ONLINE_SPEECH_VERIFIER_NAME),
            FsReadVerifier(fs_root, protected=protected, disk=disk),
            FsWriteVerifier(fs_root, protected=protected, disk=disk),
            # The same identities the tool compares with: one table, fixed once (M13.2 dec. 4).
            TerminalRunVerifier(programs),
            # The same browser the tools opened the page in: the verifier looks at that page, and
            # never at the tool's report of it (M13.4 form I).
            BrowserReadVerifier(browser, browser_seconds),
            BrowserActVerifier(browser, browser_seconds),
            # What a guided session left behind: its processes, its calls, its gestures' tasks.
            BrowserGuidedVerifier(gestures, sessions, audit),
            # The page a tool with the profile opened is looked at in the browser that opened it.
            AccountReadVerifier(accounts, browser_seconds),
            AccountActVerifier(accounts, browser_seconds),
            LoginVerifier(accounts, browser_seconds),
            BrowserGuidedVerifier(gestures, sessions, audit, kind=SESSION_AS_YOU),
            # A download is verified on the disk it was written to; an upload on the page that
            # received the file, in the browser that opened it.
            FileDownloadedVerifier(fs_root, protected=protected, disk=disk),
            AccountFileDownloadedVerifier(fs_root, protected=protected, disk=disk),
            UploadVerifier(browser, browser_seconds),
            AccountUploadVerifier(accounts, browser_seconds),
            *(ProjectVerifier(one, projects) for one in (*PROJECT_TRADES, *GITHUB_TRADES)),
            # What ELA learned is looked for in the memory, by who is told no word of it.
            *learned,
        )
    )
