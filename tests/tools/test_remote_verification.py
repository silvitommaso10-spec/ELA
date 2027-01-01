"""What a verifier proves when the effect happened on another machine (M12.2, D15; ADR 0038 §14).

Three groups, each the test of a sentence of ADR 0038 §14:

* every verifier *says* whether it reads the machine it runs on, and the registry refuses one that
  stays silent — the rule ``ToolRegistry`` applies to ``idempotent``: forgetting must not read as
  "it may travel";
* what a verifier that reads the machine would prove about a remote effect: nothing, and worse —
  ``WriteNoteVerifier`` passes a note the node never left behind when the Core's workspace holds
  one at the same path. The false positive, written as a test;
* what the four verifiers that travel accept on the node's word alone, one test each in the form
  of ``tests/tools/test_listen_verifier.py`` (the transcript of words nobody said) — and that a
  verifier declaring ``False`` touches no disk, with a verifier that reads in secret as the case
  proving the check can fail.
"""

from __future__ import annotations

import builtins
import io
import os
import shutil
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import FrameType
from typing import Any, ClassVar

import pytest

from ela.domain import CapabilityId, ErrorMetadata, ExecutionResult, JsonMapping, ProviderRequest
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
from ela.permissions.capabilities import (
    GITHUB_CHECKS,
    GITHUB_PULL_REQUEST,
    GITHUB_PUSH,
    PROJECT_CHECK,
    PROJECT_PLAN,
    PROJECT_WORK,
)
from ela.testing.fakes import (
    FakeAuditLog,
    FakeClock,
    FakeIdGenerator,
    FakeModelProvider,
    FakeProjectWork,
    FakeStop,
)
from ela.tools import (
    COMMON_FAILURE_CODES,
    CORE_ECHO,
    ECHO_MESSAGE_MATCHES,
    FS_READ,
    FS_WRITE,
    MODEL_ANSWERED,
    MODEL_COMPLETE,
    MODEL_ROUTED_AS_ASKED,
    NOTE_CONTENT_MATCHES,
    NOTE_EXISTS,
    PERCEPTION_CAPTURE_SCREEN,
    PERCEPTION_LISTEN,
    PERCEPTION_READ_SCREEN_TEXT,
    TERMINAL_RUN,
    VOICE_SPEAK,
    VOICE_SPEAK_ONLINE,
    WORKSPACE_WRITE_NOTE,
    CaptureSettings,
    CaptureStore,
    EchoVerifier,
    SilentVerifierError,
    Verifier,
    VerifierRegistry,
    WriteNoteTool,
    WriteNoteVerifier,
    production_verifiers,
)
from ela.tools.memory import MEMORY_LEARN, MEMORY_SUPERSEDE
from ela.tools.verifiers import SPEECH_TEXT_MATCHES, SPEECH_TOOK_REAL_TIME
from tests.routing.support import routing_for
from tests.tools.browsers import SECONDS, a_browser, an_account_browser
from tests.tools.guided import a_room, a_session
from tests.tools.support import allowed, learned_nothing
from tests.tools.terminals import no_programs
from tests.tools.test_verifiers import MODEL_ARGUMENTS, completion, succeeded
from tests.tools.test_voice_verifier import ARGUMENTS as SPEECH_ARGUMENTS
from tests.tools.test_voice_verifier import spoken

TRAVELS = frozenset({CORE_ECHO, MODEL_COMPLETE, VOICE_SPEAK, VOICE_SPEAK_ONLINE})
"""ADR 0038 §14: the four capabilities whose verifier reads no disk."""
STAYS = frozenset(
    {
        WORKSPACE_WRITE_NOTE,
        PERCEPTION_CAPTURE_SCREEN,
        PERCEPTION_READ_SCREEN_TEXT,
        PERCEPTION_LISTEN,
        FS_READ,
        FS_WRITE,
        TERMINAL_RUN,
        BROWSER_READ,
        BROWSER_ACT,
        BROWSER_GUIDED,
        BROWSER_READ_AS_YOU,
        BROWSER_ACT_AS_YOU,
        BROWSER_LOGIN,
        BROWSER_GUIDED_AS_YOU,
        BROWSER_DOWNLOAD,
        BROWSER_DOWNLOAD_AS_YOU,
        BROWSER_UPLOAD,
        BROWSER_UPLOAD_AS_YOU,
        PROJECT_PLAN,
        PROJECT_WORK,
        PROJECT_CHECK,
        GITHUB_PUSH,
        GITHUB_PULL_REQUEST,
        GITHUB_CHECKS,
        MEMORY_LEARN,
        MEMORY_SUPERSEDE,
    }
)
"""ADR 0038 §14, as ADR 0045 extends it: the ones whose verifier reads the disk or the store of
the machine it runs on. ``fs.read`` and ``fs.write`` joined them in M13.1, and **not because
nobody sends them**: their verifier reads the Core's disk, where a file with the same path may
exist — the false positive of §14, one root wider. And ``terminal.run`` in M13.2 (decision 11): its
verifier reads the identity of a program on the Core's disk — ``/usr/bin/git`` of the Core, not of
a node — and a non-travel left implied is a permission nobody wrote. And the browser's two in
M13.4 (form A): their verifier looks at a page that lives in a process of this machine, and no node
carries it. And ``browser.guided`` in M14.3 (ADR 0060): its verifier reads the processes of the
session, which runs on the Core. And the files from the browser in M13.13 (ADR 0066): the verifier
of a download reads the disk it was written to, and the one of an upload looks at the page that
received the file — both of this machine. And the three of a project in M14.7 (ADR 0084): their
verifier reads the facts of the project and asks this kernel what is left alive of it."""
NOTE = "notes/riunione.md"
NOTE_ARGUMENTS = {"path": NOTE, "body": "# Riunione\n\nGiovedì alle dieci.\n"}


def _never_called(request: ProviderRequest) -> str:
    raise AssertionError("the provider was asked: a verifier holds no provider (§57)")


@pytest.fixture
def provider() -> FakeModelProvider:
    """The one provider the router knows, and one that fails the test if anybody asks it."""
    return FakeModelProvider(FakeClock(), FakeIdGenerator(), reply=_never_called)


@pytest.fixture
def production(tmp_path: Path, provider: FakeModelProvider) -> VerifierRegistry:
    """The verifiers the Core runs, wired as :func:`production_verifiers` wires them."""
    router, _ = routing_for(provider)
    captures = CaptureStore(CaptureSettings(capture_dir=tmp_path / "captures"))
    return production_verifiers(
        root=tmp_path / "workspace",
        router=router,
        captures=captures,
        fs_root=tmp_path / "files",
        programs=no_programs(),
        browser=a_browser(),
        browser_seconds=SECONDS,
        gestures=a_room(),
        sessions=a_session(),
        projects=FakeProjectWork(),
        audit=FakeAuditLog(),
        accounts=an_account_browser(),
        learned=learned_nothing(),
        protected={},
    )


# ----------------------------------------------------------------------------------------
# Every verifier says it, and none may stay silent
# ----------------------------------------------------------------------------------------


class _Silent:
    """A verifier that forgot to say where it reads: never registered, never called."""

    capability_id = CORE_ECHO
    name = "silent"


def test_the_registry_refuses_a_verifier_that_does_not_say_where_it_reads() -> None:
    """A doubt is not a no (§33): a verifier that forgot the declaration reads as one that reads
    this machine, and the registry refuses it rather than let the orchestrator guess."""
    with pytest.raises(SilentVerifierError) as caught:
        VerifierRegistry((_Silent(),))  # type: ignore[arg-type]

    assert caught.value.declared is None
    assert caught.value.capability_id == CORE_ECHO
    assert "reads_the_machine" in str(caught.value)
    assert not hasattr(Verifier, "reads_the_machine")  # the base gives no default to inherit


@pytest.mark.parametrize("declared", ["no", 0, 1, None], ids=repr)
def test_a_declaration_that_is_not_a_bool_is_refused_like_silence(declared: object) -> None:
    """``0`` and ``1`` are not answers either: the orchestrator reads a boolean or nothing."""

    class _Vague(_Silent):
        reads_the_machine = declared

    with pytest.raises(SilentVerifierError) as caught:
        VerifierRegistry((_Vague(),))  # type: ignore[arg-type]

    assert caught.value.declared == declared


def test_the_refusal_comes_before_the_duplicate_check() -> None:
    """A silent duplicate is refused for what makes it dangerous, not for its key."""
    with pytest.raises(SilentVerifierError):
        VerifierRegistry((EchoVerifier(), _Silent()))  # type: ignore[arg-type]


def test_the_verifiers_that_read_this_machine_are_the_ones_that_say_so(
    production: VerifierRegistry,
) -> None:
    """The ones that travel and the ones that stay, each set written above with why: a verifier that
    changes side, or a new one, fails here until the set that names it says so."""
    declared = {
        verifier.capability_id: verifier.reads_the_machine for verifier in production.verifiers()
    }

    assert {capability for capability, reads in declared.items() if not reads} == TRAVELS
    assert {capability for capability, reads in declared.items() if reads} == STAYS


# ----------------------------------------------------------------------------------------
# What a verifier that reads the machine proves about another one: the false positive
# ----------------------------------------------------------------------------------------


async def test_the_note_verifier_passes_a_note_the_node_did_not_leave_behind(
    tmp_path: Path,
) -> None:
    """The reason ``workspace.write_note`` does not travel, made a test.

    A node writes the note in *its* workspace and reports the outcome; whatever it did, nothing of
    it is left to read. The Core's workspace happens to hold a note at the same path with the same
    body — yesterday's, the user's own. Verified on the Core, both conditions pass: the verifier
    read the Core's disk, which is the only disk it can read, and nobody looked at the node's.
    ``bytes == len(body)`` checked from afar would pass the same way without a file at all, which
    is why no remote verifier of coherence was written (ADR 0038 §14).
    """
    node = tmp_path / "node"
    reported = await WriteNoteTool(node, FakeClock(), FakeIdGenerator()).execute(
        allowed(WORKSPACE_WRITE_NOTE), NOTE_ARGUMENTS, FakeStop()
    )
    shutil.rmtree(node)
    core = tmp_path / "core"
    await WriteNoteTool(core, FakeClock(), FakeIdGenerator()).execute(
        allowed(WORKSPACE_WRITE_NOTE), NOTE_ARGUMENTS, FakeStop()
    )
    verifier = WriteNoteVerifier(core)

    failures = await verifier.verify((NOTE_EXISTS, NOTE_CONTENT_MATCHES), NOTE_ARGUMENTS, reported)

    assert failures == ()
    assert verifier.reads_the_machine is True


# ----------------------------------------------------------------------------------------
# The four that travel, and what each takes on the node's word
# ----------------------------------------------------------------------------------------


async def test_echo_passes_a_message_the_node_only_says_it_echoed(
    production: VerifierRegistry,
) -> None:
    """The output against the arguments, and nothing else: a node that wrote the message into the
    result without running anything is indistinguishable from one that echoed it."""
    written_by_hand = succeeded(CORE_ECHO, output={"message": "ciao"})

    failures = await production.get(CORE_ECHO).verify(
        (ECHO_MESSAGE_MATCHES,), {"message": "ciao"}, written_by_hand
    )

    assert failures == ()


async def test_the_model_verifier_passes_a_call_the_provider_never_received(
    production: VerifierRegistry, provider: FakeModelProvider
) -> None:
    """The route is recomputed by the Core's router, so the provider a node names is checked
    against the policy; that the call went there is the node's word. Here the only provider fails
    whoever asks it, and a completion naming it passes both conditions."""
    failures = await production.get(MODEL_COMPLETE).verify(
        (MODEL_ANSWERED, MODEL_ROUTED_AS_ASKED), MODEL_ARGUMENTS, completion()
    )

    assert failures == ()
    assert provider.requests == ()


@pytest.mark.parametrize("capability_id", [VOICE_SPEAK, VOICE_SPEAK_ONLINE], ids=str)
async def test_a_voice_passes_a_duration_the_node_made_up(
    production: VerifierRegistry, capability_id: CapabilityId
) -> None:
    """The clock is the only witness of a sound (M11.1 dec. C), and from afar the clock is the
    node's: an hour for one sentence is as good as a second and a half. What stops a node from
    saying it is the node, which is the limit of D1."""
    invented = spoken(spoken_seconds=3600.0).model_copy(update={"capability_id": capability_id})

    failures = await production.get(capability_id).verify(
        (SPEECH_TOOK_REAL_TIME, SPEECH_TEXT_MATCHES), SPEECH_ARGUMENTS, invented
    )

    assert failures == ()


# ----------------------------------------------------------------------------------------
# A verifier that declares False reads no disk — and the check that would see one that does
# ----------------------------------------------------------------------------------------

DISK_CALLS: tuple[tuple[object, str], ...] = (
    (os, "stat"),
    (os, "lstat"),
    (os, "open"),
    (os, "scandir"),
    (os, "listdir"),
    (os, "access"),
    (io, "open"),
    (builtins, "open"),
)
"""Where every read of a disk in Python goes through: ``pathlib`` and ``os.path`` call these by
attribute, so replacing them sees ``Path.exists``, ``Path.read_bytes`` and ``os.path.realpath``."""


TraceFunction = Callable[[FrameType, str, Any], Any]
"""What ``sys.settrace`` takes."""
IMPORTS = ("importlib._bootstrap", "_frozen_importlib", "zipimport")
"""The machinery of imports: a module found and read the first time it is asked for is no read of
whoever asked."""


def not_of_the_code(frame: FrameType | None) -> bool:
    """Whether the disk call being made from ``frame`` up is **the active trace function's** or
    **the machinery of imports'** — the two readers that are nobody's code (M9.5, decision 72 of the
    review at ``ad1826c``). The trace function is recognised by its own stack, ``sys.gettrace()``:
    a function, by its code on the stack — a fake one written in a test is one —; an object of C,
    like the coverage's ``CTracer``, by the package its type is of, whose callbacks do the reading.
    **Everything else counts**: a verifier written in a test, reading through ``pathlib``, included.

    The red of 2026-10-10 — six ``lstat`` with one command and not another — does not reproduce
    (measured on 2026-11-14 at ``8220b20``): six is what ``os.path.realpath`` of a file six folders
    deep costs, which is what the coverage's tracer does when it sees a file of ``src/ela`` for the
    first time inside the window. An inference, not a measure; what can be built is built — a
    trace function that reads the disk inside the window — and that is what this tells apart."""
    tracer = sys.gettrace()
    code = getattr(tracer, "__code__", None)
    package = None
    if tracer is not None and code is None:
        package = type(tracer).__module__.split(".")[0]
    while frame is not None:
        name = str(frame.f_globals.get("__name__", ""))
        if name.startswith(IMPORTS) or (code is not None and frame.f_code is code):
            return True
        if package is not None and (name == package or name.startswith(package + ".")):
            return True
        frame = frame.f_back
    return False


def _recording(
    touched: list[str], label: str, real: Callable[..., object]
) -> Callable[..., object]:
    def recorded(*args: object, **kwargs: object) -> object:
        if not not_of_the_code(sys._getframe(1)):
            touched.append(label)
        return real(*args, **kwargs)

    return recorded


@contextmanager
def watching_the_disk() -> Iterator[list[str]]:
    """Every disk call made inside the block, by name; each still reaches the disk."""
    touched: list[str] = []
    with pytest.MonkeyPatch.context() as patch:
        for module, name in DISK_CALLS:
            real = getattr(module, name)
            patch.setattr(module, name, _recording(touched, f"{name}", real))
        yield touched


async def disk_reads_of(
    verifier: Verifier,
    arguments: JsonMapping,
    result: ExecutionResult,
    *,
    traced_by: TraceFunction | None = None,
) -> list[str]:
    """The disk calls ``verifier`` makes answering every condition it knows — with ``traced_by``
    the trace function of the window, when the test puts one there."""
    with watching_the_disk() as touched:
        previous = sys.gettrace()
        if traced_by is not None:
            sys.settrace(traced_by)
        try:
            await verifier.verify(tuple(sorted(verifier.conditions)), arguments, result)
        finally:
            if traced_by is not None:
                sys.settrace(previous)
    return touched


TRAVELLING: dict[CapabilityId, tuple[JsonMapping, ExecutionResult]] = {
    CORE_ECHO: ({"message": "ciao"}, succeeded(CORE_ECHO, output={"message": "ciao"})),
    MODEL_COMPLETE: (MODEL_ARGUMENTS, completion()),
    VOICE_SPEAK: (SPEECH_ARGUMENTS, spoken()),
    VOICE_SPEAK_ONLINE: (
        SPEECH_ARGUMENTS,
        spoken().model_copy(update={"capability_id": VOICE_SPEAK_ONLINE}),
    ),
}
"""One plausible call per capability that travels. Keyed so that a fifth verifier declaring
``False`` tomorrow fails at the door, before anybody has checked what it reads."""


def test_every_verifier_that_travels_has_a_call_here(production: VerifierRegistry) -> None:
    travelling = {v.capability_id for v in production.verifiers() if not v.reads_the_machine}
    assert set(TRAVELLING) == travelling


@pytest.mark.parametrize("capability_id", sorted(TRAVELLING), ids=str)
async def test_a_verifier_that_declares_false_reads_no_disk(
    production: VerifierRegistry, capability_id: CapabilityId
) -> None:
    arguments, result = TRAVELLING[capability_id]
    verifier = production.get(capability_id)
    assert isinstance(verifier, Verifier)

    assert await disk_reads_of(verifier, arguments, result) == []


class _ReadsInSecret(Verifier):
    """A verifier that declares it reads nothing and reads the disk: the case the check is for."""

    reads_the_machine: ClassVar[bool] = False
    under_the_root: ClassVar[bool] = False
    conditions: ClassVar[frozenset[str]] = frozenset({ECHO_MESSAGE_MATCHES})
    failure_codes: ClassVar[frozenset[str]] = COMMON_FAILURE_CODES

    def __init__(self, root: Path) -> None:
        super().__init__(CORE_ECHO, name="reads-in-secret")
        self._root = root

    async def _check(
        self, condition: str, arguments: JsonMapping, result: ExecutionResult
    ) -> ErrorMetadata | None:
        self._root.joinpath(NOTE).exists()  # the read its declaration hides
        return None


async def test_what_the_trace_function_reads_inside_the_window_is_not_the_verifier_s(
    production: VerifierRegistry, tmp_path: Path
) -> None:
    """**The red, built** (M9.5, ADR 0069; decision 72 of the review at ``ad1826c``): a trace
    function that reads the disk at its first event inside the window, as the coverage's does when
    it first sees a file of ``src/ela``. Until 2026-11-17 its read was counted as the verifier's —
    red on that code, for a verifier that reads nothing. The fake is a function and the coverage's
    an object of C: :func:`not_of_the_code` knows both by their stack."""
    seen = tmp_path / "seen-by-the-tracer"
    seen.write_text("x", encoding="utf-8")
    read: list[os.stat_result] = []

    def tracer(frame: FrameType, event: str, arg: object) -> None:
        if not read:
            read.append(os.lstat(seen))

    arguments, result = TRAVELLING[CORE_ECHO]
    verifier = production.get(CORE_ECHO)
    assert isinstance(verifier, Verifier)

    assert await disk_reads_of(verifier, arguments, result, traced_by=tracer) == []
    assert read, "the trace function read the disk inside the window"


async def test_the_check_sees_a_verifier_that_reads_in_secret(tmp_path: Path) -> None:
    """The negative: were a verifier declaring ``False`` to read the disk, the test above fails."""
    arguments, result = TRAVELLING[CORE_ECHO]

    assert await disk_reads_of(_ReadsInSecret(tmp_path), arguments, result) != []


async def test_the_check_sees_what_the_note_verifier_reads(tmp_path: Path) -> None:
    """And it sees the reads of a verifier that declares them, which is why that one stays."""
    root = tmp_path / "workspace"
    result = await WriteNoteTool(root, FakeClock(), FakeIdGenerator()).execute(
        allowed(WORKSPACE_WRITE_NOTE), NOTE_ARGUMENTS, FakeStop()
    )

    assert await disk_reads_of(WriteNoteVerifier(root), NOTE_ARGUMENTS, result) != []
