"""``stop_point``: where a tool listens for the stop of its task (M6.3c, ADR 0054 §3).

Declared by every tool, in two halves and with no default — the form of ``relocatable`` (ADR 0048
§6) —, and proven **tool by tool, on both sides of the point** (decision 2, precisazione C):

* **before the point**: the tool called directly with its task already stopped, and — where the
  tool has a wait before its point — stopped **while a fake port waits at that ``await``**. The
  tool raises ``ToolStopped`` and the port sees no effect. A tool that declares a point and does
  not listen there fails here: its port sees the effect.
* **after the point**: the stop raised the instant after the tool listened there. The effect
  happens, and the result is the tool's own — never ``ToolStopped``.

The set of tools with a ``here`` is read from ``production_tools`` and compared with the set of
tools these tests cover, both ways; ``on_a_node`` is derived from what the orchestrator lets go to a
node, and its three wrong promises are built here with a fake each.
"""

from __future__ import annotations

import asyncio
import hashlib
import threading
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest

from ela.domain import (
    CapabilityId,
    ExecutionResult,
    ExecutionStatus,
    PermissionDecision,
    RawObservation,
    RawRecognition,
    RawTextLine,
)
from ela.executive import StopOfTask
from ela.memory import Learning, Learnt, MemoryRoom, TakenOver
from ela.permissions import (
    BROWSER_ACT,
    BROWSER_ACT_AS_YOU,
    BROWSER_DOWNLOAD,
    BROWSER_DOWNLOAD_AS_YOU,
    BROWSER_GUIDED,
    BROWSER_GUIDED_AS_YOU,
    BROWSER_LOGIN,
    BROWSER_READ,
    BROWSER_READ_AS_YOU,
    BROWSER_UPLOAD,
    BROWSER_UPLOAD_AS_YOU,
)
from ela.ports import (
    DOWNLOAD_GESTURE,
    ENVELOPE,
    GUIDED_STOPPED,
    NAVIGATION,
    QUESTION,
    Field,
    ProbeFamily,
    StopPoint,
    ToolPort,
    ToolStopped,
)
from ela.testing.fakes import (
    FakeAccountBrowser,
    FakeBrowser,
    FakeClock,
    FakeIdGenerator,
    FakeLauncher,
    FakeListening,
    FakeModelProvider,
    FakePage,
    FakeProbe,
    FakeProjectWork,
    FakeScreenCapture,
    FakeSpeech,
    FakeStop,
    FakeTaskPages,
    FakeTextRecognition,
    FakeTool,
    FakeVault,
    FakeVaultEntry,
    FakeVerifier,
)
from ela.tools import (
    CORE_ECHO,
    FS_READ,
    FS_WRITE,
    MODEL_COMPLETE,
    PERCEPTION_CAPTURE_SCREEN,
    PERCEPTION_LISTEN,
    PERCEPTION_READ_SCREEN_TEXT,
    TERMINAL_RUN,
    VOICE_SPEAK,
    VOICE_SPEAK_ONLINE,
    WORKSPACE_WRITE_NOTE,
    CaptureScreenTool,
    CaptureSettings,
    CaptureStore,
    EchoTool,
    EchoVerifier,
    FsReadTool,
    FsWriteTool,
    ListenTool,
    ReadScreenTextTool,
    SilentStopPointError,
    SpeakOnlineTool,
    SpeakTool,
    Tool,
    ToolRegistry,
    VerifierRegistry,
    WriteNoteTool,
)
from ela.tools.account import AccountActTool, AccountReadTool, LoginTool
from ela.tools.browser import STOPPED as BROWSER_STOPPED
from ela.tools.browser import BrowserActTool, BrowserReadTool, _BrowserTool
from ela.tools.browser_files import (
    AccountDownloadTool,
    AccountUploadTool,
    BrowserDownloadTool,
    BrowserUploadTool,
)
from ela.tools.captures import name_for, text_name_for
from ela.tools.github import GITHUB_TRADES, GitHubTool
from ela.tools.guided import SESSION_AS_YOU
from ela.tools.memory import MEMORY_LEARN, MEMORY_SUPERSEDE, LearnTool, SupersedeTool
from ela.tools.model import ModelCompleteTool
from ela.tools.programs import ProgramProblem, Programs, identity_of
from ela.tools.projects import BEGINS, PROJECT_TRADES, ProjectTool
from ela.tools.terminal import STOPPED as TERMINAL_STOPPED
from ela.tools.terminal import TerminalRunTool
from ela.tools.vault import VaultDoor
from tests.docs.test_adr_travel import travelling
from tests.permissions.catalogue_calls import CALLS
from tests.routing.support import routing_for
from tests.tools.guided import guided_world
from tests.tools.support import allowed
from tests.tools.test_browser_tools import ACT, READ, SITES
from tests.tools.test_browser_tools import decision as browser_decision
from tests.tools.test_captures import png
from tests.tools.test_fs import NOW as FS_NOW
from tests.tools.test_fs import decision as fs_decision
from tests.tools.test_registry import _production
from tests.tools.test_terminal import decision as terminal_decision
from tests.tools.test_terminal import entry, executable, terminal

NOW = datetime(2026, 9, 24, 10, 0, tzinfo=UTC)
CAPTURE_ID = "3f2504e0-4f89-41d3-9a0c-0305e82c3301"


@dataclass
class Subject:
    """One tool on its fakes, the call that makes it act, and how to see that it did."""

    tool: ToolPort
    decision: PermissionDecision
    arguments: dict[str, Any]
    acted: Callable[[], bool]
    """Whether the port saw the effect the call was approved for."""
    hold: Callable[[], Held] | None = None
    """Where the tool waits before its point, held until the test lets it go; ``None`` for a
    tool with no wait of its own before it."""
    named: dict[str, Any] | None = None
    """What the question of the call named, handed back with the yes (ADR 0065 §2); ``None`` for
    a tool whose question names nothing it has to use after."""


@dataclass
class Held:
    reached: Callable[[], Awaitable[object]]
    release: Callable[[], None]


class _Gate:
    """A port call held until the test lets it go: shut at first, nothing held."""

    def __init__(self) -> None:
        self.reached: asyncio.Event | None = None
        self.released: asyncio.Event | None = None

    def held(self) -> Held:
        self.reached, self.released = asyncio.Event(), asyncio.Event()
        return Held(self.reached.wait, self.released.set)

    async def passed(self) -> None:
        if self.reached is not None and self.released is not None:
            self.reached.set()
            await self.released.wait()


class _HeldProbe(FakeProbe):
    def __init__(self, answers: list[RawObservation]) -> None:
        super().__init__(answers)
        self.gate = _Gate()

    async def read(self, families: frozenset[ProbeFamily]) -> RawObservation:
        await self.gate.passed()
        return await super().read(families)


class _HeldRecognition(FakeTextRecognition):
    def __init__(self, report: RawRecognition) -> None:
        super().__init__(report=report)
        self.gate = _Gate()

    async def recognise(
        self, source: str, *, languages: tuple[str, ...], region: tuple[float, ...] | None
    ) -> RawRecognition:
        await self.gate.passed()
        return await super().recognise(source, languages=languages, region=region)


# ----------------------------------------------------------------------------------------
# The subjects: every tool with a point, on its fakes
# ----------------------------------------------------------------------------------------


def _note(tmp_path: Path) -> Subject:
    root = tmp_path / "workspace"
    tool = WriteNoteTool(root, FakeClock(), FakeIdGenerator())
    note = "workspace/notes/briefing.md"
    return Subject(
        tool,
        allowed(WORKSPACE_WRITE_NOTE),
        {"path": note, "body": "# Briefing\n"},
        lambda: (root / note).exists(),
    )


def _model(tmp_path: Path) -> Subject:
    provider = FakeModelProvider(FakeClock(), FakeIdGenerator(), reply="una sintesi")
    router, providers = routing_for(provider)
    tool = ModelCompleteTool(router, providers, FakeClock(), FakeIdGenerator())
    return Subject(
        tool,
        allowed(MODEL_COMPLETE),
        {"input": "Riassumi le email della riunione."},
        lambda: bool(provider.requests),
    )


class _Heard(Learning):
    """The door of who learns with one thing that was said, and a yes: the tool asks it nothing
    before the point, and asks it again right after."""

    def still(self, source: str) -> None:
        return None

    async def learns(self, source: str, output: str, finish: str | None) -> Learnt | None:
        return Learnt((), (), 0)

    def stand(self, these: Mapping[str, str]) -> None:
        return None

    async def takes_over(self, *_: object) -> TakenOver | None:
        return TakenOver((), 0, 0)


def _of_the_memory(capability: CapabilityId) -> Callable[[Path], Subject]:
    def build(tmp_path: Path) -> Subject:
        provider = FakeModelProvider(FakeClock(), FakeIdGenerator(), reply="{}")
        router, providers = routing_for(provider)
        kind = LearnTool if capability == MEMORY_LEARN else SupersedeTool
        learning = _Heard(cast(MemoryRoom, None))
        return Subject(
            kind(learning, router, providers, FakeClock(), FakeIdGenerator()),
            allowed(capability),
            CALLS[capability],
            lambda: bool(provider.requests),
        )

    return build


def _store(tmp_path: Path) -> CaptureStore:
    return CaptureStore(CaptureSettings(capture_dir=tmp_path / "captures"))


def _screen(tmp_path: Path) -> Subject:
    helper = FakeScreenCapture(payload=png())
    probe = _HeldProbe([RawObservation(screen_recording_permission=True)])
    tool = CaptureScreenTool(
        _store(tmp_path), helper, probe, FakeClock(datetime.now(tz=UTC)), FakeIdGenerator()
    )
    return Subject(
        tool,
        allowed(PERCEPTION_CAPTURE_SCREEN),
        {"purpose": "reading the failing test output"},
        lambda: bool(helper.calls),
        hold=probe.gate.held,
    )


def _listen(tmp_path: Path) -> Subject:
    listening = FakeListening()
    probe = _HeldProbe([RawObservation(microphone_permission=3)])
    tool = ListenTool(
        _store(tmp_path), listening, probe, FakeClock(), FakeIdGenerator(), enabled=True
    )
    return Subject(
        tool,
        allowed(PERCEPTION_LISTEN),
        {"purpose": "prendere una nota", "seconds": 3},
        lambda: bool(listening.asked),
        hold=probe.gate.held,
    )


def _screen_text(tmp_path: Path) -> Subject:
    store = _store(tmp_path)
    (store.directory / name_for(CAPTURE_ID)).write_bytes(png())
    recognition = _HeldRecognition(
        RawRecognition(
            exit_code=0,
            lines=(RawTextLine(text="riga", confidence=0.9),),
        )
    )
    tool = ReadScreenTextTool(
        store, recognition, FakeClock(), FakeIdGenerator(), languages=("it-IT",)
    )
    return Subject(
        tool,
        allowed(PERCEPTION_READ_SCREEN_TEXT),
        {"capture_id": CAPTURE_ID, "purpose": "x"},
        lambda: (store.directory / text_name_for(CAPTURE_ID)).exists(),
        hold=recognition.gate.held,
    )


def _voice(tmp_path: Path) -> Subject:
    speech = FakeSpeech()
    tool = SpeakTool(speech, FakeClock(), FakeIdGenerator(), voice="Alice", enabled=True)
    return Subject(
        tool,
        allowed(VOICE_SPEAK),
        {"text": "Ho spostato la riunione.", "purpose": "dire l'esito"},
        lambda: bool(speech.said),
    )


def _voice_online(tmp_path: Path) -> Subject:
    speech = FakeSpeech()
    tool = SpeakOnlineTool(
        speech,
        FakeClock(),
        FakeIdGenerator(),
        voice_id="VZOd9FMXDnXRZpGn0thg",
        model="eleven_flash_v2_5",
        enabled=True,
    )
    return Subject(
        tool,
        allowed(VOICE_SPEAK_ONLINE),
        {"text": "No, questa non è una buona idea.", "purpose": "dire l'esito"},
        lambda: bool(speech.said),
    )


def _fs_write(tmp_path: Path) -> Subject:
    root = tmp_path / "files"
    root.mkdir()
    tool = FsWriteTool(root, FakeClock(FS_NOW), FakeIdGenerator(), protected={})
    return Subject(
        tool,
        fs_decision(FS_WRITE),
        {"path": "note.md", "body": "Giovedì.\n", "overwrite": False},
        lambda: (root / "note.md").exists(),
    )


class _HeldPrograms(Programs):
    """Programs whose comparison — off the loop, in a thread — waits until the test lets it go."""

    def __init__(self, entries: tuple[str, ...]) -> None:
        super().__init__({one: identity_of(one) for one in entries})
        self.reached = threading.Event()
        self.released = threading.Event()

    def problem(self, entry: str) -> ProgramProblem | None:
        self.reached.set()
        if not self.released.wait(5.0):
            raise AssertionError("nobody released the comparison")
        return super().problem(entry)


def _terminal(tmp_path: Path) -> Subject:
    place = tmp_path.resolve()
    root = place / "files"
    (root / "ELA").mkdir(parents=True)
    program = executable(place / "bin" / "eco")
    settings = terminal(root, program)
    launcher = FakeLauncher()
    tool = TerminalRunTool(settings, launcher, FakeClock(NOW), FakeIdGenerator(), protected={})
    subject = Subject(
        tool,
        terminal_decision(),
        {"program": entry(program), "args": [], "purpose": "la prova"},
        lambda: bool(launcher.commands),
    )

    def hold() -> Held:
        held = _HeldPrograms((entry(program),))
        subject.tool = TerminalRunTool(
            replace(settings, programs=held),
            launcher,
            FakeClock(NOW),
            FakeIdGenerator(),
            protected={},
        )
        return Held(lambda: asyncio.to_thread(held.reached.wait), held.released.set)

    subject.hold = hold
    return subject


def _browser_read(tmp_path: Path) -> Subject:
    browser = FakeBrowser()
    return Subject(
        BrowserReadTool(SITES, browser, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages()),
        browser_decision(BROWSER_READ),
        dict(READ),
        lambda: bool(browser.opened),
        hold=lambda: _launch(browser),
    )


def _browser_act(tmp_path: Path) -> Subject:
    browser = FakeBrowser()
    return Subject(
        BrowserActTool(SITES, browser, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages()),
        browser_decision(BROWSER_ACT),
        dict(ACT),
        lambda: bool(browser.fills or browser.clicks),
        hold=lambda: _launch(browser),
    )


def _read_as_you(tmp_path: Path) -> Subject:
    browser = FakeAccountBrowser()
    return Subject(
        AccountReadTool(SITES, browser, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages()),
        browser_decision(BROWSER_READ_AS_YOU),
        dict(READ),
        lambda: bool(browser.opened),
        hold=lambda: _launch(browser),
    )


def _act_as_you(tmp_path: Path) -> Subject:
    browser = FakeAccountBrowser()
    return Subject(
        AccountActTool(SITES, browser, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages()),
        browser_decision(BROWSER_ACT_AS_YOU),
        dict(ACT),
        lambda: bool(browser.fills or browser.clicks),
        hold=lambda: _launch(browser),
    )


def _login(tmp_path: Path) -> Subject:
    """A login whose plan names its entry, on a vault that is open: what the port sees of it is
    a secret typed, or a click."""
    at = tmp_path / "bw"
    at.write_bytes(b"\xcf\xfa\xed\xfe a native program")
    at.chmod(0o700)
    form = {
        "#user": Field("text", "username", "post"),
        "#word": Field("password", "current-password", "post"),
        "#go": Field("submit", "", "post"),
    }
    browser = FakeAccountBrowser(FakePage(fields=form))
    vault = FakeVault(
        [FakeVaultEntry("an-id", "Il sito", (f"https://{ACT['site']}/",), "u", "w", "u")]
    )
    door = VaultDoor(vault, str(at), identity_of(str(at)[1:]), clock=FakeClock())
    arguments = {
        "site": ACT["site"],
        "path": "/login",
        "username_field": "#user",
        "password_field": "#word",
        "click": "#go",
        "expect_text": "Benvenuto",
        "purpose": "la prova",
        "entry": "an-id",
    }
    return Subject(
        LoginTool(SITES, browser, door, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages()),
        browser_decision(BROWSER_LOGIN),
        arguments,
        lambda: bool(browser.secrets or browser.clicks),
        hold=lambda: _launch(browser),
    )


GIVEN = b"il file della prova, con un testo neutro\n"
"""The file an upload of these tests gives a page, as it is when the question is composed."""


def _a_download(tmp_path: Path, *, profile: bool) -> Subject:
    """A download from an address that is the file: what the port sees of it is the gesture."""
    root = tmp_path / "files"
    (root / "ELA").mkdir(parents=True)
    browser = (FakeAccountBrowser if profile else FakeBrowser)(FakePage(download=GIVEN))
    made = AccountDownloadTool if profile else BrowserDownloadTool
    return Subject(
        made(  # type: ignore[arg-type]
            root,
            SITES,
            browser,
            FakeClock(),
            FakeIdGenerator(),
            protected={},
            pages=FakeTaskPages(),
        ),
        browser_decision(BROWSER_DOWNLOAD_AS_YOU if profile else BROWSER_DOWNLOAD),
        {
            "site": ACT["site"],
            "path": "/file.bin",
            "file": "ELA/scaricato.bin",
            "overwrite": False,
            "purpose": "la prova",
        },
        lambda: bool(browser.downloads),
        hold=lambda: _launch(browser),
    )


def _download(tmp_path: Path) -> Subject:
    return _a_download(tmp_path, profile=False)


def _download_as_you(tmp_path: Path) -> Subject:
    return _a_download(tmp_path, profile=True)


def _an_upload(tmp_path: Path, *, profile: bool) -> Subject:
    """An upload with a click after the file: what the port sees of it is the file given — and
    the yes carries what the question named of the file, as the executor hands it back."""
    root = tmp_path / "files"
    (root / "ELA").mkdir(parents=True)
    (root / "ELA" / "da-caricare.txt").write_bytes(GIVEN)
    browser = (FakeAccountBrowser if profile else FakeBrowser)(
        FakePage(fields={"#file": Field("file", "")})
    )
    made = AccountUploadTool if profile else BrowserUploadTool
    return Subject(
        made(  # type: ignore[arg-type]
            root,
            SITES,
            browser,
            FakeClock(),
            FakeIdGenerator(),
            protected={},
            pages=FakeTaskPages(),
        ),
        browser_decision(BROWSER_UPLOAD_AS_YOU if profile else BROWSER_UPLOAD),
        {
            "site": ACT["site"],
            "path": "/form",
            "file": "ELA/da-caricare.txt",
            "file_field": "#file",
            "click": "#go",
            "expect_text": "Ricevuto",
            "purpose": "la prova",
        },
        lambda: bool(browser.given),
        hold=lambda: _launch(browser),
        named={"size": len(GIVEN), "digest": hashlib.sha256(GIVEN).hexdigest()},
    )


def _upload(tmp_path: Path) -> Subject:
    return _an_upload(tmp_path, profile=False)


def _upload_as_you(tmp_path: Path) -> Subject:
    return _an_upload(tmp_path, profile=True)


def _guided(tmp_path: Path) -> Subject:
    world = guided_world()
    return Subject(
        world.tool,
        world.decision,
        world.arguments,
        lambda: bool(world.session.launched),
        named=world.named,
    )


def _guided_as_you(tmp_path: Path) -> Subject:
    world = guided_world(kind=SESSION_AS_YOU)
    return Subject(
        world.tool,
        world.decision,
        world.arguments,
        lambda: bool(world.session.launched),
        named=world.named,
    )


def _launch(browser: FakeBrowser) -> Held:
    browser.launch_reached, browser.launch_released = asyncio.Event(), asyncio.Event()
    return Held(browser.launch_reached.wait, browser.launch_released.set)


def _leg(capability: CapabilityId) -> Callable[[Path], Subject]:
    """One leg of a project: what the point keeps from beginning is the leg (M14.7)."""

    def build(tmp_path: Path) -> Subject:
        work = FakeProjectWork()
        return Subject(
            tool=ProjectTool(capability, work, FakeClock(), FakeIdGenerator()),
            decision=allowed(capability),
            arguments={"project": "0c10e830-1f75-4a97-9d94-405d2c5f1ec5"},
            acted=lambda: bool(work.legs),
        )

    return build


def _on_github(capability: CapabilityId) -> Callable[[Path], Subject]:
    """One leg of a project on GitHub: what must not begin is the same thing."""

    def build(tmp_path: Path) -> Subject:
        work = FakeProjectWork()
        return Subject(
            tool=GitHubTool(capability, work, FakeClock(), FakeIdGenerator()),
            decision=allowed(capability),
            arguments=CALLS[capability],
            acted=lambda: bool(work.legs),
        )

    return build


SUBJECTS: dict[CapabilityId, Callable[[Path], Subject]] = {
    WORKSPACE_WRITE_NOTE: _note,
    MODEL_COMPLETE: _model,
    **{one: _of_the_memory(one) for one in (MEMORY_LEARN, MEMORY_SUPERSEDE)},
    PERCEPTION_CAPTURE_SCREEN: _screen,
    PERCEPTION_LISTEN: _listen,
    PERCEPTION_READ_SCREEN_TEXT: _screen_text,
    VOICE_SPEAK: _voice,
    VOICE_SPEAK_ONLINE: _voice_online,
    FS_WRITE: _fs_write,
    TERMINAL_RUN: _terminal,
    BROWSER_READ: _browser_read,
    BROWSER_ACT: _browser_act,
    BROWSER_GUIDED: _guided,
    BROWSER_READ_AS_YOU: _read_as_you,
    BROWSER_ACT_AS_YOU: _act_as_you,
    BROWSER_LOGIN: _login,
    BROWSER_GUIDED_AS_YOU: _guided_as_you,
    BROWSER_DOWNLOAD: _download,
    BROWSER_DOWNLOAD_AS_YOU: _download_as_you,
    BROWSER_UPLOAD: _upload,
    BROWSER_UPLOAD_AS_YOU: _upload_as_you,
    **{one: _leg(one) for one in PROJECT_TRADES},
    **{one: _on_github(one) for one in GITHUB_TRADES},
}
WITH_A_WAIT = sorted(
    capability
    for capability, build in SUBJECTS.items()
    if build
    in {
        _screen,
        _listen,
        _screen_text,
        _terminal,
        _browser_read,
        _browser_act,
        _read_as_you,
        _act_as_you,
        _login,
        _download,
        _download_as_you,
        _upload,
        _upload_as_you,
    }
)
"""The tools with a wait of their own before the point (proposal 2): the hash of the program, the
probe of the capture and of the microphone, the recognition, the start of the browser."""


# ----------------------------------------------------------------------------------------
# The declaration: no default, silence refused, the values of production
# ----------------------------------------------------------------------------------------


def test_no_tool_inherits_a_stop_point() -> None:
    assert not hasattr(Tool, "stop_point"), "the base gives no default to inherit by mistake"
    assert EchoTool.stop_point == StopPoint(here=None, on_a_node=ENVELOPE)


def test_a_tool_that_says_nothing_is_refused() -> None:
    class _Silent:
        capability_id = CORE_ECHO
        name = "silent"
        idempotent = True
        relocatable = True
        audit_numbers: frozenset[str] = frozenset()

    with pytest.raises(SilentStopPointError) as caught:
        ToolRegistry((_Silent(),))  # type: ignore[arg-type]

    assert "stop_point" in str(caught.value)


@pytest.mark.parametrize(
    "declared",
    [
        ("the envelope", None),
        StopPoint(here="", on_a_node=None),
        StopPoint(here="   ", on_a_node=None),
        StopPoint(here=None, on_a_node=""),
        StopPoint(here=7, on_a_node=None),  # type: ignore[arg-type]
        StopPoint(here=None, on_a_node=True),  # type: ignore[arg-type]
    ],
    ids=repr,
)
def test_a_malformed_stop_point_is_refused_like_silence(declared: object) -> None:
    tool = FakeTool(CORE_ECHO, FakeClock(), FakeIdGenerator())
    tool.stop_point = declared  # type: ignore[assignment]

    with pytest.raises(SilentStopPointError):
        ToolRegistry((tool,))


@pytest.mark.parametrize(
    "declared",
    [StopPoint(None, None), StopPoint("the call", None), StopPoint(None, ENVELOPE)],
    ids=repr,
)
def test_a_sentence_or_none_in_each_half_is_accepted(declared: StopPoint) -> None:
    tool = FakeTool(CORE_ECHO, FakeClock(), FakeIdGenerator(), stop_point=declared)

    assert ToolRegistry((tool,)).get(CORE_ECHO).stop_point == declared


PRODUCTION: dict[str, tuple[str | None, str | None]] = {
    "core.echo": (None, ENVELOPE),
    "workspace.write_note": ("the first write to the disk", None),
    "model.complete": ("the request to the provider", ENVELOPE),
    "perception.capture_screen": ("the capture", None),
    "perception.listen": ("opening the microphone", None),
    "perception.read_screen_text": ("writing the text", None),
    "voice.speak": ("the sound", ENVELOPE),
    "voice.speak_online": ("the request for the synthesis", ENVELOPE),
    "fs.read": (None, ENVELOPE),
    "fs.write": ("the first write to the disk", ENVELOPE),
    "terminal.run": ("the exec of the program", None),
    "browser.read": ("the navigation", QUESTION),  # M13.11, ADR 0075 §2 and ADR 0080 §3: it asks
    "browser.act": ("the first gesture", QUESTION),  # M13.11, ADR 0075 §2 and ADR 0080 §3: it asks
    "browser.guided": ("the launch of the session", None),
    "browser.read_as_you": (
        "the navigation",
        QUESTION,
    ),  # M13.11, ADR 0079 and ADR 0080 §3: it asks
    "browser.act_as_you": (
        "the first gesture",
        QUESTION,
    ),  # M13.11, ADR 0079 and ADR 0080 §3: it asks
    "browser.login": ("the first gesture", None),
    "browser.guided_as_you": ("the launch of the session", None),
    "browser.download": ("the gesture that starts the download", None),
    "browser.download_as_you": ("the gesture that starts the download", None),
    "browser.upload": ("the first gesture", None),
    "browser.upload_as_you": ("the first gesture", None),
    "project.plan": (BEGINS, None),
    "project.work": (BEGINS, None),
    "project.check": (BEGINS, None),
    "github.push": (BEGINS, None),
    "github.pull_request": (BEGINS, None),
    "github.checks": (BEGINS, None),
    "memory.learn": ("the request to the provider", None),
    "memory.supersede": ("the request to the provider", None),
}
"""The table of proposal 2 of the SPEC, and of ADR 0054 §3 — since M14.3 the launch of a guided
session (ADR 0060), and since M13.13 the files from the browser (ADR 0066): a download listens
right before the gesture that starts it, an upload before its first gesture, which gives the
file. And since M14.7 the legs of a project (ADR 0084): they listen before they begin,
and so do those on GitHub (ADR 0085). And since M15.4 what ELA learns is a call of a model like
``model.complete`` (ADR 0088 §6), and it never leaves this machine for a node."""


def test_the_two_halves_of_production_are_the_table(tmp_path: Path) -> None:
    tools, _, _ = _production(tmp_path)

    declared = {
        str(tool.capability_id): (tool.stop_point.here, tool.stop_point.on_a_node)
        for tool in tools.tools()
    }

    assert declared == PRODUCTION
    assert PRODUCTION["browser.read"][0] == NAVIGATION
    assert PRODUCTION["browser.download"][0] == DOWNLOAD_GESTURE


# ----------------------------------------------------------------------------------------
# on_a_node: derived from what the orchestrator lets go, never promised
# ----------------------------------------------------------------------------------------


def half_on_a_node(tool: ToolPort, travels: set[str]) -> str | None:
    """**The half a tool must declare on a node, derived** (M13.11, the stop; 307; ADR 0080 §3):
    ``None`` for one that does not travel; **the question** for one that travels, is of the
    browser — its class descends from the tools of the browser — and has a point; the envelope for
    every other that travels. Never a list by hand."""
    if tool.name not in travels:
        return None
    if isinstance(tool, _BrowserTool) and tool.stop_point.here is not None:
        return QUESTION
    return ENVELOPE


def wrong_promises(tools: ToolRegistry, verifiers: VerifierRegistry) -> list[str]:
    """The tools whose ``on_a_node`` does not say what the orchestrator does with them."""
    travels = travelling(tools, verifiers)
    return sorted(
        tool.name
        for tool in tools.tools()
        if tool.stop_point.on_a_node != half_on_a_node(tool, travels)
    )


def test_on_a_node_says_the_envelope_for_exactly_what_travels(tmp_path: Path) -> None:
    """A closed world: every tool of production, and the half the predicate gives it."""
    tools, verifiers, _ = _production(tmp_path)

    assert wrong_promises(tools, verifiers) == []
    assert {name for name, (_, node) in PRODUCTION.items() if node} != set()
    assert {name for name, (_, node) in PRODUCTION.items() if node == QUESTION} == {
        "browser.read",
        "browser.act",
        "browser.read_as_you",
        "browser.act_as_you",
    }


def _fake_world(stop_point: StopPoint, *, travels: bool) -> tuple[ToolRegistry, VerifierRegistry]:
    clock, ids = FakeClock(), FakeIdGenerator()
    tools = ToolRegistry(
        (
            EchoTool(clock, ids),
            FakeTool(MODEL_COMPLETE, clock, ids, name="promising", stop_point=stop_point),
        )
    )
    verifiers = VerifierRegistry(
        (EchoVerifier(), FakeVerifier(MODEL_COMPLETE, reads_the_machine=not travels))
    )
    return tools, verifiers


@pytest.mark.parametrize(
    ("stop_point", "travels"),
    [
        (StopPoint(here=None, on_a_node=None), True),
        (StopPoint(here=None, on_a_node=ENVELOPE), False),
        (StopPoint(here=None, on_a_node="listening on the node"), True),
    ],
    ids=["travels-and-says-nothing", "stays-and-says-the-envelope", "promises-to-listen-there"],
)
def test_a_wrong_promise_about_the_node_is_seen(stop_point: StopPoint, travels: bool) -> None:
    tools, verifiers = _fake_world(stop_point, travels=travels)

    assert wrong_promises(tools, verifiers) == ["promising"]


def test_the_right_promise_of_a_fake_is_not_reported() -> None:
    tools, verifiers = _fake_world(StopPoint(here=None, on_a_node=ENVELOPE), travels=True)

    assert wrong_promises(tools, verifiers) == []


# ----------------------------------------------------------------------------------------
# The two sides of the point, tool by tool
# ----------------------------------------------------------------------------------------


def test_every_tool_with_a_point_has_its_two_sides_and_no_other_does(tmp_path: Path) -> None:
    """The derived closure, both ways: a tool that gains a point without its tests fails here, and
    so does a subject left behind by a tool that lost it."""
    tools, _, _ = _production(tmp_path)

    with_a_point = {tool.capability_id for tool in tools.tools() if tool.stop_point.here}

    assert with_a_point == set(SUBJECTS)


@pytest.mark.parametrize("capability", sorted(SUBJECTS))
async def test_before_the_point_the_tool_raises_and_the_port_sees_nothing(
    tmp_path: Path, capability: CapabilityId
) -> None:
    subject = SUBJECTS[capability](tmp_path)
    stop = FakeStop(stopped=True)

    with pytest.raises(ToolStopped):
        await subject.tool.execute(subject.decision, subject.arguments, stop, subject.named)

    assert not subject.acted()
    assert stop.listened, "it raised without listening"


@pytest.mark.parametrize("capability", WITH_A_WAIT)
async def test_stopped_during_the_wait_before_the_point_the_port_sees_nothing(
    tmp_path: Path, capability: CapabilityId
) -> None:
    """The stop raised while a fake port waits at an ``await`` before the listening: the tool
    did not yet listen when the stop arrived, and it listens after."""
    subject = SUBJECTS[capability](tmp_path)
    assert subject.hold is not None
    held = subject.hold()
    stop = FakeStop()

    running = asyncio.create_task(
        subject.tool.execute(subject.decision, subject.arguments, stop, subject.named)
    )
    await held.reached()
    assert stop.listened == []
    stop.event.set()
    held.release()

    with pytest.raises(ToolStopped):
        await running
    assert not subject.acted()


@pytest.mark.parametrize("capability", sorted(SUBJECTS))
async def test_after_the_point_the_effect_happens_and_the_result_is_the_tools(
    tmp_path: Path, capability: CapabilityId
) -> None:
    subject = SUBJECTS[capability](tmp_path)
    here = subject.tool.stop_point.here
    assert here is not None
    stop = FakeStop(after=here)

    result = await subject.tool.execute(subject.decision, subject.arguments, stop, subject.named)

    assert isinstance(result, ExecutionResult)
    assert subject.acted()
    assert stop.is_set() and here in stop.listened
    assert result.status is not ExecutionStatus.CANCELLED
    assert ok_after_the_point(capability, result)


def ok_after_the_point(capability: CapabilityId, result: ExecutionResult) -> bool:
    """What the tool says when its task stopped right after its point.

    Most tools have nothing between the point and their end, and succeed. ``terminal.run`` runs the
    program and stops it with the task (``ended: stopped_with_the_task``); ``browser.act`` made its
    first gesture and makes no other.
    """
    code = None if result.error is None else result.error.code
    if capability == TERMINAL_RUN:
        return code == TERMINAL_STOPPED and result.output["ended"] == "stopped_with_the_task"
    if capability in {
        BROWSER_ACT,
        BROWSER_ACT_AS_YOU,
        BROWSER_LOGIN,
        BROWSER_UPLOAD,
        BROWSER_UPLOAD_AS_YOU,
    }:
        return code == BROWSER_STOPPED and result.output["gestures"] == 1
    if capability in {BROWSER_GUIDED, BROWSER_GUIDED_AS_YOU}:
        return code == GUIDED_STOPPED and result.usage is not None
    return result.status is ExecutionStatus.SUCCEEDED


async def test_browser_act_closes_its_page_when_stopped_before_its_first_gesture(
    tmp_path: Path,
) -> None:
    """B-R10 of the re-read: the stop raised in ``_work`` closes the page it opened."""
    browser = FakeBrowser()
    tool = BrowserActTool(SITES, browser, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages())
    stop = FakeStop()
    counting = browser.appeared

    async def stopped_while_counting(page: str, selector: str) -> int:
        stop.event.set()
        return await counting(page, selector)

    browser.appeared = stopped_while_counting  # type: ignore[method-assign]

    with pytest.raises(ToolStopped):
        await tool.execute(browser_decision(BROWSER_ACT), dict(ACT), stop)

    assert stop.listened == [NAVIGATION, "the first gesture"]
    assert browser.fills == [] and browser.clicks == []
    assert browser.closed == ["page-1"]


async def test_browser_act_opens_through_the_navigation_without_passing_its_point(
    tmp_path: Path,
) -> None:
    """The same stop serves a listening that is not the point (B-R9): the navigation of
    ``browser.act`` is listened to, and does not count as the tool having acted."""
    browser = FakeBrowser()
    tool = BrowserActTool(SITES, browser, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages())
    stop = StopOfTask(asyncio.Event(), tool.stop_point.here)
    seen: list[bool] = []
    counting = browser.appeared

    async def looking(page: str, selector: str) -> int:
        seen.append(stop.passed)
        return await counting(page, selector)

    browser.appeared = looking  # type: ignore[method-assign]

    result = await tool.execute(browser_decision(BROWSER_ACT), dict(ACT), stop)

    assert result.status is ExecutionStatus.SUCCEEDED
    # The first element is awaited after the navigation and before the first gesture: the point
    # is not passed there. The second is awaited after the first gesture (M13.10): it is.
    assert seen == [False, True], "the navigation was taken for the first gesture"
    assert stop.passed


# ----------------------------------------------------------------------------------------
# The tools whose point is the call: they never listen
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("capability", [CORE_ECHO, FS_READ])
async def test_a_tool_without_a_point_never_listens(tmp_path: Path, capability: str) -> None:
    """For them the point is the call itself (decision 1 of the review): the one listening is the
    executor's, before the grant. Called, they act — whatever the stop says by then."""
    root = tmp_path / "files"
    root.mkdir()
    (root / "a.md").write_text("ciao\n", encoding="utf-8")
    tool: ToolPort
    if capability == CORE_ECHO:
        tool = EchoTool(FakeClock(), FakeIdGenerator())
        decision, arguments = allowed(CORE_ECHO), {"message": "ciao"}
    else:
        tool = FsReadTool(root, FakeClock(FS_NOW), FakeIdGenerator(), protected={})
        decision, arguments = fs_decision(FS_READ), {"path": "a.md"}
    stop = FakeStop(stopped=True)

    result = await tool.execute(decision, arguments, stop)

    assert tool.stop_point.here is None
    assert result.status is ExecutionStatus.SUCCEEDED
    assert stop.listened == []


# ----------------------------------------------------------------------------------------
# StopOfTask: the stop the executor hands to a call
# ----------------------------------------------------------------------------------------


def test_listen_raises_once_the_task_is_stopped() -> None:
    event = asyncio.Event()
    stop = StopOfTask(event, "the capture")
    event.set()

    with pytest.raises(ToolStopped) as caught:
        stop.listen("the capture")

    assert caught.value.where == "the capture"
    assert not stop.passed
    assert stop.is_set()


def test_listen_records_the_point_only_where_it_was_declared() -> None:
    stop = StopOfTask(asyncio.Event(), "the first gesture")

    stop.listen(NAVIGATION)
    assert not stop.passed
    stop.listen("the first gesture")
    assert stop.passed
    assert not stop.is_set()


def test_a_tool_whose_point_is_the_call_has_passed_it_when_called() -> None:
    assert StopOfTask(asyncio.Event(), None).passed


async def test_stopped_resolves_when_the_task_is_stopped() -> None:
    event = asyncio.Event()
    stop = StopOfTask(event, None)
    waiting = stop.stopped()

    event.set()

    await waiting
    assert stop.is_set()


async def test_browser_act_makes_no_gesture_after_the_stop_between_two_fields(
    tmp_path: Path,
) -> None:
    """Past its point, ``browser.act`` looks at the stop before every gesture (decision 5): the
    first field is filled, the second is not, and the result says one gesture was made."""
    browser = FakeBrowser()
    tool = BrowserActTool(SITES, browser, FakeClock(), FakeIdGenerator(), pages=FakeTaskPages())
    two = {**ACT, "fill": [*ACT["fill"], ["input[name=custtel]", "0123"]]}
    stop = FakeStop(after="the first gesture")

    result = await tool.execute(browser_decision(BROWSER_ACT), two, stop)

    assert result.error is not None and result.error.code == BROWSER_STOPPED
    assert result.output["gestures"] == 1
    assert len(browser.fills) == 1 and browser.clicks == []
