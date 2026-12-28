"""What a node is built out of, and what it deliberately is not (M12.3 dec. E; ADR 0039).

The list of what is missing is the decision, not an omission: every one of the Core's pieces that
is absent here is something that *decides*, and a node decides nothing (M12.1 D1).
"""

from __future__ import annotations

import os
import platform
import re
import stat
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from ela.composition import (
    ConfigurationError,
    NodeConfig,
    NodeFilesystemSettings,
    NodeSettings,
    build_node,
)
from ela.composition import settings as composition_settings
from ela.composition.node import (
    ACL_SINCE,
    NodeWorld,
    PermissionMode,
    carried,
    mkdir_applies_the_acl,
    online_player,
)
from ela.composition.settings import (
    ELA_S_HOME,
    PYTHON_ENVIRONMENT,
    PYTHON_INSTALLATION,
    NodeProfileSettings,
    _ela_source_tree,
)
from ela.domain import OperatingSystem
from ela.infrastructure.machine import (
    AFPLAY,
    AccountChrome,
    BitwardenVault,
    PlaywrightBrowser,
    SapiSpeechCommand,
    SaySpeechCommand,
    UnsupportedSpeech,
)
from ela.ports import SPEECH_NO_KEY
from ela.providers.anthropic import PROVIDER_NAME, AnthropicSettings
from ela.providers.anthropic.models import HAIKU_5_5, MODELS, PROFILES
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.routing import RoutingSettings
from ela.routing.policy import Route
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeSpeech
from ela.tools import (
    DIRECTORY_MODE,
    FS_READ,
    FS_READ_TOOL_NAME,
    FS_WRITE,
    FS_WRITE_TOOL_NAME,
    VERIFIED_ON_THE_NODE,
    VOICE_ONLINE_TOOL_NAME,
    VOICE_TOOL_NAME,
    FsReadTool,
    FsReadVerifier,
    FsWriteTool,
    ToolRegistry,
    VerifierRegistry,
)
from ela.tools.fs import ELA_S_OWN
from ela.tools.settings import VoiceSettings
from tests import machines
from tests.composition.places_at_every_use import every_use_refuses
from tests.domain.examples import HAIKU_4_5_ID, OPUS_5_5_ID, SONNET_5_5_ID


def config(directory: Path, **sections: object) -> NodeConfig:
    base = {
        "node": NodeSettings(node_state_dir=directory),
        "anthropic": AnthropicSettings(),
        "routing": RoutingSettings(),
        "voice": VoiceSettings(),
        "elevenlabs": ElevenLabsSettings(),
        "filesystem": NodeFilesystemSettings(fs_root=None),
    }
    return NodeConfig(**{**base, **sections})  # type: ignore[arg-type]


def test_it_builds_the_four_tools_that_travel_and_no_others(tmp_path: Path) -> None:
    """Three families, four classes — and what is missing is the point: ``workspace.write_note``,
    the screen and the microphone stay on the Core, because their verifiers read *that* machine."""
    built = build_node(config(tmp_path), speech=FakeSpeech())

    assert {tool.name for tool in built.tools.tools()} == {
        "core-echo",
        "model-complete",
        "voice-speak",
        "voice-speak-online",
    }


def test_it_builds_neither_the_browser_s_tools_nor_its_browser(tmp_path: Path) -> None:
    """M13.4 form A and C12: the process of the node imports the adapter — ``ela.composition`` is
    one package, and ``root.py`` sits beside ``node.py`` —, and that starts nothing. What matters is
    what
    is built, and a test on the module alone would pass while the process imports it.
    ***Since 2026-12-10*** (M13.11, ADR 0075 §2): a node builds them with the line of the browser
    and the browser its start-up found (``tests/composition/test_the_node_s_browser.py``) —
    without them, as here, still neither."""
    built = build_node(config(tmp_path), speech=FakeSpeech())

    names = {tool.name for tool in built.tools.tools()}
    names |= {verifier.name for verifier in built.verifiers.verifiers()}
    assert not any(name.startswith("browser") for name in names)
    assert not any(
        isinstance(getattr(built, name), PlaywrightBrowser)
        for name in NodeWorld.__dataclass_fields__
    )


def test_it_builds_neither_the_browser_with_the_profile_nor_the_vault(tmp_path: Path) -> None:
    """M13.9, criterion 18: the profile and the vault's key are the Core's, and a node is not
    asked for them — it has no field for either, and its settings read neither line."""
    built = build_node(config(tmp_path), speech=FakeSpeech())

    assert issubclass(AccountChrome, PlaywrightBrowser), "the test above covers it by its class"
    assert not any(
        isinstance(getattr(built, name), (AccountChrome, BitwardenVault))
        for name in NodeWorld.__dataclass_fields__
    )
    names = {tool.name for tool in built.tools.tools()}
    assert not any("account" in name or "vault" in name or "login" in name for name in names)


def test_it_builds_nothing_that_decides(tmp_path: Path) -> None:
    """No database, no engine, no Guardian, no audit log, no registry, no orchestrator, no API.

    Asserted over the object's own fields rather than by naming absences one by one: a field added
    here in a later milestone has to be looked at, which is the point of a closed list.
    """
    built = build_node(config(tmp_path), speech=FakeSpeech())

    assert {field for field in NodeWorld.__dataclass_fields__} == {
        "config",
        "os",
        "clock",
        "ids",
        "tools",
        "verifiers",
        "voices",
        "power",
        "permissions",
        "speech_dir",
        # M13.11 (ADR 0075 §2): the browser the start-up found — an adapter and its stop, which
        # run pages; nothing in it decides.
        "browser",
        # M13.11, S4 (ADR 0082): the room of the pages the node holds between two steps — it
        # executes and closes from the safe side; the room of the Core decides when a tenure ends.
        "pages",
    }
    assert not hasattr(built, "database")
    assert not hasattr(built, "guardian")
    assert not hasattr(built, "devices")


def test_a_node_needs_no_token_of_the_core_to_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Criterion 11. ``Settings.load`` refuses to start without ``ELA_API_TOKEN`` — "ELA does not
    open an unauthenticated API" — and a node opens none, so it must not be stopped by that line.

    The precedent is ``cli/client.py``'s: a command must not refuse to answer because of a line
    that is not about the question being asked. On a second machine, where nothing of the Core is
    configured, this is the normal case and not the exception.
    """
    from ela.composition import Settings

    monkeypatch.delenv("ELA_API_TOKEN", raising=False)

    with pytest.raises(ConfigurationError, match="ELA_API_TOKEN"):
        Settings.load()

    assert NodeConfig.load().node.node_core_url


def test_a_routing_table_it_cannot_use_stops_it_with_the_variable_named(tmp_path: Path) -> None:
    """And the message says the thing a node's user needs to know and the Core's does not: the
    table has to be the Core's, or every call this node answers fails verification (M12.2 dec. L).
    """
    with pytest.raises(ConfigurationError, match="ELA_MODEL_ROUTES"):
        build_node(
            config(
                tmp_path,
                routing=RoutingSettings(
                    model_routes={"planning": Route(providers=("nessuno",), profile="quality")}
                ),
            ),
            speech=FakeSpeech(),
        )


@pytest.mark.parametrize("gone", [HAIKU_4_5_ID, OPUS_5_5_ID, SONNET_5_5_ID])
def test_a_route_whose_profile_no_model_answers_stops_it_naming_what_exists(
    tmp_path: Path, gone: str
) -> None:
    """M14.6b, decisions 7 and 21, and M14.8: the same check as the Core's, with the same function —
    a node whose ``.env`` still pins the id of a model that left stops at startup, not at every
    call."""
    pinned = Route(providers=(PROVIDER_NAME,), profile=gone)
    for routing, start in (
        (
            RoutingSettings(model_routes={"routine": pinned}),
            "ELA_MODEL_ROUTES cannot be used: the route of task type 'routine' names the profile",
        ),
        (
            RoutingSettings(model_default_route=pinned),
            "ELA_MODEL_DEFAULT_ROUTE cannot be used: the default route names the profile",
        ),
    ):
        with pytest.raises(ConfigurationError) as raised:
            build_node(config(tmp_path, routing=routing), speech=FakeSpeech())

        message = str(raised.value)
        assert message.startswith(f"{start} {gone!r}, which no model answers.")
        assert (
            f"The profiles are {', '.join(sorted(PROFILES))}; "
            f"the model ids are {', '.join(sorted(MODELS))}." in message
        )


def test_a_route_that_pins_a_model_of_the_list_builds_the_node(tmp_path: Path) -> None:
    """The negative case: the id of Haiku 5.5, in both variables."""
    today = Route(providers=(PROVIDER_NAME,), profile=HAIKU_5_5)
    routing = RoutingSettings(model_routes={"routine": today}, model_default_route=today)

    built = build_node(config(tmp_path, routing=routing), speech=FakeSpeech())

    assert "model-complete" in {tool.name for tool in built.tools.tools()}


def test_a_provider_with_no_key_is_not_a_broken_configuration(tmp_path: Path) -> None:
    """ADR 0020 §2: it registers UNAVAILABLE, the router skips it, and a call fails without
    touching the network. A node whose user never configured a key still runs."""
    built = build_node(config(tmp_path), speech=FakeSpeech())

    assert built.tools.tools()


def test_the_clock_is_a_declared_parameter_and_not_a_patched_module(tmp_path: Path) -> None:
    """Dec. H. ``Tool.execute`` compares the decision against the clock of whoever executes, so
    this is the difference between a node that runs calls and one that refuses every one."""
    clock = FakeClock()

    built = build_node(config(tmp_path), clock=clock, speech=FakeSpeech())

    assert built.clock is clock


def test_the_voice_is_a_declared_parameter_too(tmp_path: Path) -> None:
    """Dec. G, and it is not a convenience: the conformance suite runs ``voice.speak`` for real,
    and a node built from settings alone would speak out loud during the suite."""
    speech = FakeSpeech()

    built = build_node(config(tmp_path), speech=speech)

    # **What was wired, not what it is called.** The first version asserted only the tool's name,
    # which is true whatever got wired — so a ``build_node`` that ignored this parameter passed,
    # and the conformance suite would then have spoken out loud on this Mac, which is the one
    # thing the parameter exists to prevent.
    assert _speech_of(built) is speech


def test_without_the_seam_the_voice_is_the_named_system_s(tmp_path: Path) -> None:
    """An ``if`` and never a ternary (architecture rule 37): both arms are measured, so the
    platform this did *not* run on is proved too, and M12.4's Windows node arrives here.

    **Named, not patched** (ADR 0031 §3, M12.4 dec. G): until M12.4 this test replaced
    ``platform.system`` for the length of a call, which is the shape ``build_node``'s own docstring
    argues against. The system is a parameter now, and each arm is asked for by name.
    """
    darwin = build_node(config(tmp_path), system="Darwin")
    windows = build_node(config(tmp_path), system="Windows", python_version=ACL_SINCE)
    elsewhere = build_node(config(tmp_path), system="Linux")

    assert isinstance(_speech_of(darwin), SaySpeechCommand)
    assert isinstance(_speech_of(windows), SapiSpeechCommand)
    assert isinstance(_speech_of(elsewhere), UnsupportedSpeech)


def test_the_system_it_is_not_told_is_the_one_this_machine_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The default, and the one place a patch is the test: what is proved is that an unnamed system
    is read from ``platform.system()`` and not from a constant — which only an answer this machine
    would not give can show."""
    monkeypatch.setattr(platform, "system", lambda: "Linux")

    built = build_node(config(tmp_path))

    assert isinstance(_speech_of(built), UnsupportedSpeech)


@pytest.mark.parametrize(
    ("system", "declared"),
    [
        ("Darwin", OperatingSystem.MACOS),
        ("Windows", OperatingSystem.WINDOWS),
        ("Linux", OperatingSystem.LINUX),
    ],
)
def test_the_operating_system_is_the_one_the_node_was_built_for(
    tmp_path: Path, system: str, declared: OperatingSystem
) -> None:
    """M12.4 dec. A. Until M12.4 a node declared ``"MACOS"`` as a literal wherever it ran. The value
    comes from the map the Core's ``local`` is declared with (``ela.devices.local``), and not from a
    second list here."""
    built = build_node(
        config(tmp_path), speech=FakeSpeech(), system=system, python_version=ACL_SINCE
    )

    assert built.os is declared


@pytest.mark.parametrize(
    ("system", "permissions"),
    [
        ("Darwin", PermissionMode.BITS),
        ("Windows", PermissionMode.ACL),
        ("Linux", PermissionMode.BITS),
    ],
)
def test_the_secret_is_protected_the_way_the_named_system_allows(
    tmp_path: Path, system: str, permissions: PermissionMode
) -> None:
    """M12.4 dec. B, criterion 15. ``BITS`` where there are permission bits to narrow; ``ACL`` on
    Windows, where ``os.fchmod`` does not exist on 3.12 and the protection is the directory's."""
    built = build_node(
        config(tmp_path), speech=FakeSpeech(), system=system, python_version=ACL_SINCE
    )

    assert built.permissions is permissions


@pytest.mark.parametrize(("version", "applies"), [((3, 12, 3), False), ((3, 12, 4), True)])
def test_before_3_12_4_mkdir_ignores_the_mode_on_windows(
    version: tuple[int, int, int], applies: bool
) -> None:
    """M12.4 dec. B, criterion 8, the pure half. CVE-2024-4030 (gh-118486): from 3.12.4
    ``os.mkdir(path, 0o700)`` on Windows applies a protected ACL; before it the mode is ignored,
    **in silence**. The version is the whole question, so it is the whole argument."""
    assert mkdir_applies_the_acl(version) is applies


def test_a_windows_python_older_than_3_12_4_is_refused_before_anything_is_built(
    tmp_path: Path,
) -> None:
    """M12.4 dec. B, criterion 8, the composition's half: **the only guarantee**, not a caution.

    The project does not choose the PC's Python — ``uv`` uses the 3.12 it finds, and P0 found a
    3.12.10 it had not installed —, so a 3.12.3 found the same way would be used the same way. And
    refused **before the state directory exists**: made by an interpreter that ignores the mode, it
    would carry the profile's inherited ACL, and a directory that already exists is left as it is.

    The version is named, never patched into the interpreter: the seam ``system`` already has.
    """
    state = tmp_path / "state"

    with pytest.raises(ConfigurationError, match=r"3\.12\.4"):
        build_node(config(state), speech=FakeSpeech(), system="Windows", python_version=(3, 12, 3))

    assert not state.exists()
    assert (
        build_node(
            config(state), speech=FakeSpeech(), system="Windows", python_version=(3, 12, 4)
        ).permissions
        is PermissionMode.ACL
    )


def test_the_refusal_is_windows_s_and_a_mac_does_not_ask_the_version(tmp_path: Path) -> None:
    """``BITS`` narrows the file itself, whatever ``mkdir`` does with its mode."""
    built = build_node(
        config(tmp_path), speech=FakeSpeech(), system="Darwin", python_version=(3, 12, 3)
    )

    assert built.permissions is PermissionMode.BITS


def test_a_system_no_node_knows_stops_it_before_anything_is_built(tmp_path: Path) -> None:
    """A node declares what it runs on, and on a system ELA has no value for it would have nothing
    true to say: refused at start-up, with the system named, as a configuration it cannot use."""
    state = tmp_path / "state"

    with pytest.raises(ConfigurationError, match="Plan 9"):
        build_node(config(state), speech=FakeSpeech(), system="Plan 9")

    assert not state.exists()


def test_the_online_voice_is_a_declared_parameter_too(tmp_path: Path) -> None:
    """M12.4 dec. F: since a node declares only the voices its machine can use, the online voice's
    player decides what a node promises, and a test must be able to name it as it names the local
    one. What was wired into the tool is what the declaration asks."""
    local, online = FakeSpeech(), FakeSpeech()

    built = build_node(config(tmp_path), speech=local, speech_online=online)

    assert _port_of(built, VOICE_ONLINE_TOOL_NAME) is online
    assert built.voices == {VOICE_TOOL_NAME: local, VOICE_ONLINE_TOOL_NAME: online}


async def test_the_online_voice_plays_through_afplay_on_darwin_and_through_nobody_elsewhere(
    tmp_path: Path,
) -> None:
    """M12.4 dec. E and F. The online voice is **built** everywhere (the correction of 2026-09-09);
    its player is ``afplay`` on Darwin and nobody on a system ELA knows no player for — on **every**
    runner, which is what makes a declaration the same on this Mac and on the Ubuntu job. Asked of
    the object and not of the filesystem: the Mac running this has ``afplay``.

    Two halves: :func:`online_player` answers for the three systems, and ``build_node`` wires what
    it answers — the conformance kit asks the same function whether to fake a player (dec. G)."""
    assert online_player("Darwin") == AFPLAY
    assert online_player("Windows") is None
    assert online_player("Linux") is None
    for system in ("Darwin", "Windows", "Linux"):
        built = build_node(
            config(tmp_path), speech=FakeSpeech(), system=system, python_version=ACL_SINCE
        )
        wired = _port_of(built, VOICE_ONLINE_TOOL_NAME)
        assert wired._binary == online_player(system), system  # type: ignore[attr-defined]  # noqa: SLF001
    elsewhere = build_node(
        config(tmp_path), speech=FakeSpeech(), system="Windows", python_version=ACL_SINCE
    )
    assert await elsewhere.voices[VOICE_ONLINE_TOOL_NAME].available() is False


async def test_a_windows_node_without_a_key_still_says_the_key_is_missing(tmp_path: Path) -> None:
    """The order of the two absences survives a system with no player: the key first (2026-09-09,
    ADR 0034 §5). Nothing is sent: there is no key to send it with."""
    unkeyed = ElevenLabsSettings(elevenlabs_api_key=None, _env_file=None)  # type: ignore[call-arg]
    built = build_node(
        config(tmp_path, elevenlabs=unkeyed),
        speech=FakeSpeech(),
        system="Windows",
        python_version=ACL_SINCE,
    )

    said = await built.voices[VOICE_ONLINE_TOOL_NAME].speak("una frase")

    assert said.error == SPEECH_NO_KEY


def test_the_voices_the_declaration_asks_are_the_ones_the_tools_speak_through(
    tmp_path: Path,
) -> None:
    """Without the seams too: a declaration that asked one port while the tool spoke through
    another would promise what nobody checked."""
    built = build_node(config(tmp_path), system="Darwin")

    assert built.voices[VOICE_TOOL_NAME] is _port_of(built, VOICE_TOOL_NAME)
    assert built.voices[VOICE_ONLINE_TOOL_NAME] is _port_of(built, VOICE_ONLINE_TOOL_NAME)


def _speech_of(built: NodeWorld) -> object:
    return _port_of(built, VOICE_TOOL_NAME)


def _port_of(built: NodeWorld, name: str) -> object:
    """The port a voice tool was built with, found by the tool's name and not by its position."""
    (tool,) = (one for one in built.tools.tools() if one.name == name)
    return tool._speech  # type: ignore[attr-defined]  # noqa: SLF001 — not on the public surface


@machines.needs(machines.POSIX, why="POSIX permission bits: Windows has no 0o700")
def test_the_state_directory_is_born_0o700_where_no_core_made_it_first(tmp_path: Path) -> None:
    """M12.3b. The directory that holds the node's secret is ``0o700`` from the moment it exists.

    On this Mac ``~/.ela`` was always ``0o700``, and not because of the node: the Core had made it
    first, as the parent of its database. On a machine that runs **only** a node nobody had, and
    ``build_node`` made ``<state>/speech`` with ``parents=True`` — which makes every missing parent
    with the default mode — so the state directory came out ``0o755`` and ``write_identity``'s own
    ``mkdir(0o700)`` found it already there. ADR 0039 §6 says "in a ``0o700`` directory".

    The ``umask`` is the test, as in ``tests/node/test_state.py``: with ``0o000`` a directory made
    with the default mode shows up as ``0o777``, whatever this machine's umask is.
    """
    state = tmp_path / "a-machine-with-no-core" / ".ela"
    was = os.umask(0o000)
    try:
        build_node(config(state), speech=FakeSpeech())
    finally:
        os.umask(was)

    assert stat.S_IMODE(state.stat().st_mode) == DIRECTORY_MODE
    assert stat.S_IMODE((state / "speech").stat().st_mode) == DIRECTORY_MODE


def test_it_sweeps_the_audio_a_crash_would_have_left(tmp_path: Path) -> None:
    """A node plays audio too, and start-up is the one moment it is certain to reach
    (ADR 0034 §7). Normally zero: the file loses its name one syscall after it is made."""
    built = build_node(config(tmp_path), speech=FakeSpeech())
    left = built.speech_dir / "ela-speech-abandoned.aiff"
    left.write_bytes(b"")

    assert built.sweep_speech() == 1
    assert not left.exists()


def test_the_speech_directory_is_beside_the_node_s_state_and_never_in_a_workspace(
    tmp_path: Path,
) -> None:
    """ADR 0029 §1, the reason ``ELA_CAPTURE_DIR`` exists: private working files of ELA go where
    nothing syncs them. A node has no workspace and no capture store, so what a test redirects
    here is ``ELA_NODE_STATE_DIR``."""
    built = build_node(config(tmp_path), speech=FakeSpeech())

    assert built.speech_dir.parent == tmp_path
    assert built.speech_dir.is_dir()


def test_a_node_variable_that_is_wrong_stops_it_naming_the_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whoever reads this wrote the ``.env``, so it is a sentence and never a ``ValidationError``
    dumped on a terminal (ADR 0023 §2)."""
    monkeypatch.setenv("ELA_NODE_RETRY_CEILING", "0")

    with pytest.raises(ConfigurationError, match="ELA_NODE_RETRY_CEILING"):
        NodeConfig.load()


def test_a_node_variable_that_cannot_be_read_stops_it_the_same_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed JSON is a ``SettingsError`` and not a ``ValidationError`` — a different exception
    on the way out, and it must not escape as a stack trace either."""
    monkeypatch.setenv("ELA_MODEL_ROUTES", "{non json")

    with pytest.raises(ConfigurationError, match="ELA_MODEL_ROUTES"):
        NodeConfig.load()


# ----------------------------------------------------------------------------------------
# The root of a node (M13.3, form F; ADR 0048)
# ----------------------------------------------------------------------------------------


def rooted(state: Path, root: Path | None) -> NodeConfig:
    return config(state, filesystem=NodeFilesystemSettings(fs_root=root))


def test_a_node_with_a_root_builds_the_filesystem_and_carries_its_verifiers(tmp_path: Path) -> None:
    """Criterion 14: the two tools of the filesystem, built on the node's root, and their two
    verifiers beside them — the set the Core lets go to a node because the node verifies it."""
    (tmp_path / "files").mkdir()
    built = build_node(rooted(tmp_path / "state", tmp_path / "files"), speech=FakeSpeech())

    assert {tool.name for tool in built.tools.tools()} >= {FS_READ_TOOL_NAME, FS_WRITE_TOOL_NAME}
    # Without a browser the node verifies the filesystem alone (M13.11: the browser's two come
    # with the browser, ``tests/composition/test_the_node_s_browser.py``).
    assert {v.capability_id for v in built.verifiers.verifiers()} == {FS_READ, FS_WRITE}
    assert {FS_READ, FS_WRITE} < VERIFIED_ON_THE_NODE


def test_a_node_without_a_root_builds_neither_tool_nor_verifier(tmp_path: Path) -> None:
    built = build_node(rooted(tmp_path, None), speech=FakeSpeech())

    assert not {FS_READ_TOOL_NAME, FS_WRITE_TOOL_NAME} & {t.name for t in built.tools.tools()}
    assert built.verifiers.verifiers() == ()


def test_a_tool_that_must_be_verified_on_the_node_without_its_verifier_is_refused(
    tmp_path: Path,
) -> None:
    """The negative case of a refusal with no producer in production (form E): the tool and its
    verifier are built together, so only a registry built here can hold one without the other."""
    tools = ToolRegistry((FsReadTool(tmp_path, FakeClock(), FakeIdGenerator(), protected={}),))

    with pytest.raises(ConfigurationError, match="fs.read"):
        carried(tools, VerifierRegistry(()))
    carried(tools, VerifierRegistry((FsReadVerifier(tmp_path, protected={}),)))


@pytest.mark.parametrize(
    ("where", "what"),
    [
        ("the root inside the state", "the folder a node keeps its secret in"),
        ("the source tree", "ELA's own source tree"),
    ],
)
def test_a_root_that_is_or_lies_inside_what_the_node_uses_to_exist_stops_it(
    tmp_path: Path, where: str, what: str
) -> None:
    """The Core's rule, with the node's own list (form F): a root that is, or lies inside, its
    secret's folder or the source tree — never the Core's database, workspace or captures, which a
    node does not have. Since M13.17 (ADR 0074) the direction «holds» is admitted: below."""
    root = {
        "the root inside the state": tmp_path / "state" / "files",
        "the source tree": _ela_source_tree(),
    }[where]
    root.mkdir(parents=True, exist_ok=True)

    with pytest.raises(ValidationError, match=re.escape(what)):
        rooted(tmp_path / "state", root)


async def test_a_root_that_holds_the_node_s_secret_is_admitted_and_every_use_refuses_it(
    tmp_path: Path,
) -> None:
    """M13.17 (ADR 0074; decisions 8 (iv) and 16): the node's root may hold what the node uses to
    exist, and the tools the node builds refuse it at every use — on Windows too, where this file
    runs in the node's job."""
    (tmp_path / "state").mkdir()

    built = rooted(tmp_path / "state", tmp_path)

    await every_use_refuses(
        tmp_path, built.own(), tmp_path / "state", "the folder a node keeps its secret in"
    )


async def test_a_root_that_holds_the_env_the_node_read_is_admitted_and_every_use_refuses_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / ".env").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path / "home")

    built = rooted(tmp_path / "state", tmp_path / "home")

    await every_use_refuses(
        tmp_path / "home", built.own(), tmp_path / "home" / ".env", "the .env ELA read"
    )


@pytest.mark.parametrize(
    ("where", "what"),
    [
        ("the home", ELA_S_HOME),
        ("prefix", PYTHON_ENVIRONMENT),
        ("base_prefix", PYTHON_INSTALLATION),
    ],
)
async def test_a_root_that_holds_the_home_or_the_python_of_the_node_is_admitted_and_refused_at_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, where: str, what: str
) -> None:
    """M13.14 (ADR 0068): ELA's home and the Python the node runs on are the node's own too —
    injected, so no place of this machine is named. Since M13.17 a root holding them is admitted,
    and every use of the node's tools refuses them."""
    chosen = tmp_path / "chosen"
    (chosen / "python").mkdir(parents=True)
    if where == "the home":
        monkeypatch.setattr(composition_settings, "ela_home", lambda: chosen / ".ela")
        place = chosen / ".ela"
    else:
        monkeypatch.setattr(sys, where, str(chosen / "python"))
        place = chosen / "python"

    built = rooted(tmp_path / "state", chosen)

    await every_use_refuses(chosen, built.own(), place, what)


def test_a_root_above_the_node_s_home_stops_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Decision 16: one rule for the Core and for a node — the root reaches at most the home of
    the node's machine, read there (``USERPROFILE`` on Windows), injected here."""
    home = tmp_path / "users" / "you"
    home.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))

    with pytest.raises(ValidationError, match="holds your home"):
        rooted(tmp_path / "state", tmp_path / "users")
    assert rooted(tmp_path / "state", home).filesystem.root == home


def test_the_node_s_list_has_no_vault_and_is_the_one_its_tool_that_writes_is_handed(
    tmp_path: Path,
) -> None:
    """A node has no vault: its list names its secret, its home, its tree, its Python — and the
    ``fs.write`` it builds refuses exactly those places."""
    (tmp_path / "files").mkdir()
    config = rooted(tmp_path / "state", tmp_path / "files")
    own = config.own()
    writer = build_node(config, speech=FakeSpeech()).tools.get(FS_WRITE)

    assert set(own) >= {
        "the folder a node keeps its secret in",
        ELA_S_HOME,
        "ELA's own source tree",
        PYTHON_ENVIRONMENT,
        PYTHON_INSTALLATION,
    }
    assert not any("vault" in what for what in own)
    assert isinstance(writer, FsWriteTool) and dict(writer.protected) == own


@pytest.mark.parametrize("which", ["the profile of ELA", "the data folder of Chrome"])
async def test_the_node_s_own_read_and_write_never_reach_the_two_profiles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, which: str
) -> None:
    """**Rule 6 of the review** (answer 333; M13.11, S2, 2): with a root that holds both, the
    ``fs.read`` and the ``fs.write`` **the node builds** — not two built by the test — refuse
    ELA's profile and the data folder of the user's Chrome, naming them, before any question."""
    root = tmp_path / "files"
    profile, local = root / "ela-profile", root / "local"
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    root.mkdir()
    configured = config(
        tmp_path / "state",
        filesystem=NodeFilesystemSettings(fs_root=root),
        profile=NodeProfileSettings(browser_profile_dir=profile),
    )
    place = {
        "the profile of ELA": profile,
        "the data folder of Chrome": local / "Google" / "Chrome",
    }[which]
    (place / "Default").mkdir(parents=True)
    (place / "Default" / "Preferences").write_text("{}", encoding="utf-8")
    tools = build_node(configured, speech=FakeSpeech()).tools
    inside = (place / "Default" / "Preferences").resolve().relative_to(root.resolve()).as_posix()

    looked = await tools.get(FS_READ).prospect({"path": inside, "purpose": "la prova"})
    wrote = await tools.get(FS_WRITE).prospect(
        {"path": inside, "body": "x", "overwrite": True, "purpose": "la prova"}
    )

    for seen in (looked, wrote):
        assert seen.refusal is not None and seen.refusal.code == ELA_S_OWN, seen.refusal
    assert (place / "Default" / "Preferences").read_text(encoding="utf-8") == "{}"


def test_a_root_that_is_a_link_or_is_not_there_stops_it(tmp_path: Path) -> None:
    (tmp_path / "real").mkdir()
    (tmp_path / "alias").symlink_to(tmp_path / "real", target_is_directory=True)

    with pytest.raises(ValidationError, match="symbolic link"):
        rooted(tmp_path / "state", tmp_path / "alias")
    with pytest.raises(ValidationError, match="does not exist"):
        rooted(tmp_path / "state", tmp_path / "nowhere")
    assert not (tmp_path / "nowhere").exists()  # ELA never creates it


def test_the_node_reads_its_root_from_elas_own_variable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``ELA_FS_ROOT``, the Core's name — and on a node alone, without ``ELA_FS_SCOPE``."""
    (tmp_path / "files").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ELA_FS_ROOT", str(tmp_path / "files"))
    monkeypatch.delenv("ELA_FS_SCOPE", raising=False)
    monkeypatch.setenv("ELA_NODE_STATE_DIR", str(tmp_path / "state"))

    assert NodeConfig.load().filesystem.root == tmp_path / "files"
