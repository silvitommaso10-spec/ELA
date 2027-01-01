"""``build`` (ADR 0023 §5): ELA put together once, and the configurations it refuses.

The test builds the real thing — the SQL adapters, the catalogue, the Guardian, the router, the
tools, the runner — on a database in a temporary directory. What is under test is the wiring
itself: that ELA starts, that what the ADR promises about the order actually happened, and that
a configuration ELA cannot honour stops it with a message instead of a stack trace.
"""

from __future__ import annotations

import json
import platform
import stat
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest

from ela.composition import ELA_ACTOR, ConfigurationError, Ela, Settings, build
from ela.devices.local import LOCAL_DEVICE_ID, LOCAL_DEVICE_NAME
from ela.domain import (
    ActorKind,
    Authorization,
    AuthorizationId,
    DeviceId,
    PermissionOutcome,
    PolicyBounds,
    ProviderStatus,
)
from ela.infrastructure.machine import UnsupportedScreenCapture
from ela.permissions import (
    CORE_ECHO,
    DEFAULT_DECISION_TTL,
    DEFAULT_NOTES_SCOPE,
    FS_READ,
    FS_WRITE,
    MODEL_COMPLETE,
    PERCEPTION_CAPTURE_SCREEN,
    UNDECLARED_FS_SCOPE,
    WORKSPACE_WRITE_NOTE,
    catalogue_v01,
    production_catalogue,
)
from ela.ports import ROUTING_EMPTY_ROUTES, ROUTING_UNKNOWN_PROVIDER
from ela.providers.anthropic import PROVIDER_NAME
from ela.providers.anthropic.models import HAIKU_5_5, MODELS, PROFILES
from tests.composition.support import TOKEN, create_schema, database_url, declare
from tests.domain.examples import HAIKU_4_5_ID, OPUS_5_5_ID, SONNET_5_5_ID

ROUTER = "_router"
"""Where the tool and the verifier keep the router they were given.

Read here on purpose: ADR 0022 §10 asks for the **same object**, and no behavioural check can
tell one router from a second one with an equal table — until the day one of the two tables
changes, which is exactly the accident the rule exists to prevent.
"""


async def built(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, **extra: str) -> Ela:
    declare(monkeypatch, tmp_path, **extra)
    settings = Settings.load()
    await create_schema(settings.persistence.db_url)
    return await build(settings)


# ----------------------------------------------------------------------------------------
# What was built
# ----------------------------------------------------------------------------------------


async def test_every_piece_of_the_pipeline_is_there(ela: Ela) -> None:
    """The root builds the **production** catalogue, not v0.1's (ADR 0029 §13).

    ``catalogue_v01()`` says what it contains and keeps containing it; ``production_catalogue()``
    says when it is used. The root uses the second, and this is the test that would catch the two
    drifting apart — a fourth capability with no tool, or a tool with no verifier.
    """
    assert [spec.id for spec in ela.capabilities.specs()] == [
        spec.id for spec in production_catalogue().specs()
    ]
    assert [spec.id for spec in catalogue_v01().specs()] == [
        spec.id for spec in production_catalogue().specs()
    ][:3]
    # Derived from the catalogue rather than written down: a capability added with a tool but no
    # verifier is the drift this catches, and a hard-coded count would only catch it by accident.
    assert (
        len(ela.tools.tools())
        == len(ela.verifiers.verifiers())
        == len(production_catalogue().specs())
    )
    assert ela.providers.names() == (PROVIDER_NAME,)
    assert ela.runner is not None and ela.executor is not None


async def test_the_tools_and_the_verifiers_share_one_router(ela: Ela) -> None:
    """ADR 0022 §10: the verifier of ``model.routed_as_asked`` recomputes the route, and two
    routers with two tables would fail every verification."""
    tool = ela.tools.get(MODEL_COMPLETE)
    verifier = ela.verifiers.get(MODEL_COMPLETE)

    assert getattr(tool, ROUTER) is ela.router
    assert getattr(verifier, ROUTER) is ela.router


async def test_the_local_node_knows_which_tools_it_has(ela: Ela) -> None:
    """ADR 0016 §4: without the names no node is ever eligible and every task waits."""
    local = await ela.devices.get(LOCAL_DEVICE_ID)

    assert local.available_tools == tuple(tool.name for tool in ela.tools.tools())


async def test_the_local_node_is_alive_because_it_is_this_process(ela: Ela) -> None:
    """ADR 0023 §5-bis: a node registered and never heard from is UNAVAILABLE, and nothing
    would ever be placed on it."""
    assert [device.name for device in await ela.devices.available()] == [LOCAL_DEVICE_NAME]


async def test_the_workspace_is_created_and_is_the_user_s_alone(ela: Ela) -> None:
    workspace = ela.settings.workspace.workspace_dir

    assert workspace.is_dir()
    assert stat.S_IMODE(workspace.stat().st_mode) == 0o700  # §57


async def test_the_durations_of_the_settings_reach_the_engine_and_the_executor(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The proof that they are *used* is in the API tests, where an approval expires when the
    setting says; here it is that they are read at all."""
    # The TTL of an assignment below the orphan threshold, as ADR 0038 §9 requires since M12.2.
    ela = await built(
        monkeypatch,
        tmp_path,
        ELA_TASK_ORPHAN_AFTER_SECONDS="60",
        ELA_ASSIGNMENT_TTL_SECONDS="30",
    )
    try:
        assert ela.settings.core.orphan_after.total_seconds() == 60
        assert await ela.engine.recover() == ((), (), ())  # an engine that works
    finally:
        await ela.aclose()


async def test_a_page_kept_for_a_yes_and_the_grant_of_that_yes_end_with_the_same_setting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``ELA_AUTHORIZATION_TTL_SECONDS`` reaches the room of the pages and the executor (M4.3b,
    ADR 0090; decision 377): the page a yes keeps ends when the grant of that yes will."""
    ela = await built(monkeypatch, tmp_path, ELA_AUTHORIZATION_TTL_SECONDS="90")
    try:
        assert ela.settings.core.authorization_ttl == timedelta(seconds=90)
        assert ela.pages._authorization_ttl == timedelta(seconds=90)  # noqa: SLF001
        assert ela.executor._authorization_ttl == timedelta(seconds=90)  # noqa: SLF001
    finally:
        await ela.aclose()


async def test_the_notes_scope_of_the_settings_reaches_the_catalogue(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ADR 0025 §5: ``catalogue_v01`` always took the parameter — this line is what M8.1 left.

    And it is a **behavioural** check, not a field read: the Guardian denies a note outside the
    configured scope and allows one inside it, which is what the variable is for.
    """
    ela = await built(monkeypatch, tmp_path, ELA_NOTES_SCOPE="appunti")
    try:
        spec = ela.capabilities.get(WORKSPACE_WRITE_NOTE)
        assert spec.scope == ("appunti",)

        inside = ela.guardian.decide(spec, {"path": "appunti/x.md", "body": "b"})
        outside = ela.guardian.decide(spec, {"path": "workspace/notes/x.md", "body": "b"})

        assert inside.outcome is PermissionOutcome.ALLOWED
        assert outside.outcome is PermissionOutcome.DENIED
    finally:
        await ela.aclose()


async def test_the_default_scope_is_still_the_one_the_catalogue_declares(ela: Ela) -> None:
    """Negative case for the one above: with nothing set, nothing moved."""
    assert ela.capabilities.get(WORKSPACE_WRITE_NOTE).scope == (DEFAULT_NOTES_SCOPE,)


async def test_the_decision_ttl_of_the_settings_reaches_the_guardian(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ADR 0025 §6, checked on a decision and not on a field: an ``ALLOWED`` expires when the
    variable says it does."""
    # An offer never outlives its decision, so its TTL comes down with it (ADR 0038 §5).
    ela = await built(
        monkeypatch, tmp_path, ELA_DECISION_TTL_SECONDS="60", ELA_ASSIGNMENT_TTL_SECONDS="60"
    )
    try:
        spec = ela.capabilities.get(CORE_ECHO)
        decision = ela.guardian.decide(spec, {"message": "ciao"})

        assert decision.expires_at is not None
        assert decision.expires_at - decision.created_at == timedelta(seconds=60)
    finally:
        await ela.aclose()


async def test_without_the_variable_a_decision_lives_as_long_as_it_always_did(ela: Ela) -> None:
    decision = ela.guardian.decide(ela.capabilities.get(CORE_ECHO), {"message": "ciao"})

    assert decision.expires_at is not None
    assert decision.expires_at - decision.created_at == DEFAULT_DECISION_TTL


async def test_ela_acts_as_itself(ela: Ela) -> None:
    assert ELA_ACTOR.kind is ActorKind.ELA


async def test_closing_twice_is_allowed(ela: Ela) -> None:
    await ela.aclose()
    await ela.aclose()


# ----------------------------------------------------------------------------------------
# A machine with no key still runs ELA (ADR 0020 §2)
# ----------------------------------------------------------------------------------------


async def test_without_a_key_the_provider_is_unavailable_and_ela_starts(ela: Ela) -> None:
    assert ela.providers.get(PROVIDER_NAME).status is ProviderStatus.UNAVAILABLE


async def test_with_a_key_the_provider_is_available(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ela = await built(monkeypatch, tmp_path, ELA_ANTHROPIC_API_KEY=TOKEN)
    try:
        assert ela.providers.get(PROVIDER_NAME).status is ProviderStatus.AVAILABLE
    finally:
        await ela.aclose()


# ----------------------------------------------------------------------------------------
# What stops the start-up (ADR 0023 §5)
# ----------------------------------------------------------------------------------------


async def test_a_database_nobody_migrated_stops_ela(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ADR 0006 refused automatic migration; ADR 0023 §5 refuses silence about it."""
    declare(monkeypatch, tmp_path)

    with pytest.raises(ConfigurationError) as raised:
        await build(Settings.load())

    message = str(raised.value)
    assert "alembic upgrade head" in message
    assert "tasks" in message and "audit_events" in message


async def test_a_database_left_before_a_new_column_stops_ela_naming_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M17.2b decisione 6: the guide promises that a forgotten migration stops the start-up with the
    command to run, and until M17.2b that was true of a table and false of a column — a database
    left at ``0011`` started, and failed at the first read of ``tasks``.

    The precondition is built as it happens: ``alembic`` takes the database to ``0011``.
    """
    from alembic import command

    from tests.infrastructure.persistence.test_migrations import config_for

    declare(monkeypatch, tmp_path)
    command.upgrade(config_for(tmp_path / "ela.db"), "0011")

    with pytest.raises(ConfigurationError) as raised:
        await build(Settings.load())

    message = str(raised.value)
    assert "tasks.finished_at" in message
    assert (
        "the tables memory_identity, memory_yes, project_events, projects, questions and the "
        "columns " in message
    )  # both kinds
    assert "alembic upgrade head" in message


async def test_a_route_naming_an_unknown_provider_stops_ela(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ADR 0022 §7: a typo in ``ELA_MODEL_ROUTES`` stops ELA before it works, not a step later."""
    table = json.dumps({"coding": {"providers": ["openai"], "profile": "quality"}})
    declare(monkeypatch, tmp_path, ELA_MODEL_ROUTES=table)
    await create_schema(database_url(tmp_path))

    with pytest.raises(ConfigurationError) as raised:
        await build(Settings.load())

    assert ROUTING_UNKNOWN_PROVIDER in str(raised.value)
    assert "ELA_MODEL_ROUTES" in str(raised.value)


async def test_an_empty_routing_table_stops_ela(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    declare(monkeypatch, tmp_path, ELA_MODEL_ROUTES="{}")
    await create_schema(database_url(tmp_path))

    with pytest.raises(ConfigurationError) as raised:
        await build(Settings.load())

    assert ROUTING_EMPTY_ROUTES in str(raised.value)


def what_exists(message: str) -> bool:
    """Whether a refusal names every profile and every model id there is, read from the provider's
    tables and sorted — never written by hand (M14.6b, decision 7)."""
    return (
        f"The profiles are {', '.join(sorted(PROFILES))}; "
        f"the model ids are {', '.join(sorted(MODELS))}." in message
    )


GONE = pytest.mark.parametrize("gone", [HAIKU_4_5_ID, OPUS_5_5_ID, SONNET_5_5_ID])
"""The ids a real ``.env`` may still pin: Haiku 4.5's (M14.6b) and the two 5.5's (M14.8)."""


@GONE
async def test_a_route_whose_profile_no_model_answers_stops_ela_naming_what_exists(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, gone: str
) -> None:
    """M14.6b, decision 7, at startup: a ``.env`` that still pins the id of a model that left stops
    ELA with the variable, the task type and the profile it wrote, and what it could write instead.
    A belief, not the defence: the defence is the refusal at the call (``tests/tools/``)."""
    table = json.dumps({"routine": {"providers": [PROVIDER_NAME], "profile": gone}})
    declare(monkeypatch, tmp_path, ELA_MODEL_ROUTES=table)
    await create_schema(database_url(tmp_path))

    with pytest.raises(ConfigurationError) as raised:
        await build(Settings.load())

    message = str(raised.value)
    assert message.startswith(
        f"ELA_MODEL_ROUTES cannot be used: the route of task type 'routine' names the profile "
        f"{gone!r}, which no model answers."
    )
    assert what_exists(message)


@GONE
async def test_a_default_route_whose_profile_no_model_answers_stops_ela_the_same_way(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, gone: str
) -> None:
    route = json.dumps({"providers": [PROVIDER_NAME], "profile": gone})
    declare(monkeypatch, tmp_path, ELA_MODEL_DEFAULT_ROUTE=route)
    await create_schema(database_url(tmp_path))

    with pytest.raises(ConfigurationError) as raised:
        await build(Settings.load())

    message = str(raised.value)
    assert message.startswith(
        f"ELA_MODEL_DEFAULT_ROUTE cannot be used: the default route names the profile "
        f"{gone!r}, which no model answers."
    )
    assert what_exists(message)


async def test_a_route_that_pins_a_model_of_the_list_starts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The negative case: the same two variables with the id of Haiku 5.5 build ELA."""
    route = {"providers": [PROVIDER_NAME], "profile": HAIKU_5_5}
    declare(
        monkeypatch,
        tmp_path,
        ELA_MODEL_ROUTES=json.dumps({"routine": route}),
        ELA_MODEL_DEFAULT_ROUTE=json.dumps(route),
    )
    await create_schema(database_url(tmp_path))

    ela = await build(Settings.load())
    await ela.aclose()


async def test_a_refused_configuration_leaves_no_connection_open(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``build`` opens the engine before it can know the rest is wrong; it releases it either way,
    and the proof is that the very next ``build`` succeeds on the same file."""
    declare(monkeypatch, tmp_path, ELA_MODEL_ROUTES="{}")
    await create_schema(database_url(tmp_path))
    with pytest.raises(ConfigurationError):
        await build(Settings.load())

    monkeypatch.delenv("ELA_MODEL_ROUTES")
    ela = await build(Settings.load())
    try:
        assert await ela.repository.tasks(errands=True) == ()
    finally:
        await ela.aclose()


# --------------------------------------------------------------------------------------
# The capture store (M10.2, ADR 0029 §1)
# --------------------------------------------------------------------------------------


async def test_the_capture_store_is_built_beside_the_database_and_never_in_the_workspace(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A permanent constraint, not this milestone's convenience: the workspace is what §23 calls
    synchronised, and content in a folder something may one day sync leaves the machine without
    anybody having decided it."""
    ela = await built(monkeypatch, tmp_path)
    try:
        assert ela.captures.directory == (tmp_path / "captures").resolve()
        assert not ela.captures.directory.is_relative_to(
            ela.settings.workspace.workspace_dir.resolve()
        )
    finally:
        await ela.aclose()


async def test_the_capture_store_is_created_private(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ela = await built(monkeypatch, tmp_path)
    try:
        assert stat.S_IMODE(ela.captures.directory.stat().st_mode) == 0o700
    finally:
        await ela.aclose()


async def test_the_capture_tool_and_its_verifier_share_the_one_store(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """One directory and one retention: two would mean a verifier looking for a capture
    somewhere else, or thinking one still there had expired."""
    ela = await built(monkeypatch, tmp_path)
    try:
        tool = ela.tools.get(PERCEPTION_CAPTURE_SCREEN)
        verifier = ela.verifiers.get(PERCEPTION_CAPTURE_SCREEN)

        assert getattr(tool, "_store") is ela.captures  # noqa: B009
        assert getattr(verifier, "_directory") == ela.captures.directory  # noqa: B009
    finally:
        await ela.aclose()


async def test_the_capture_tool_preflights_with_the_probe_the_perception_core_uses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """One reader of this machine, so "what ELA believes" and "what ELA checks before acting"
    cannot come from two places that disagree. They stay two *reads*: a periodic belief never
    decides an action (ADR 0029 §7)."""
    ela = await built(monkeypatch, tmp_path)
    try:
        tool = ela.tools.get(PERCEPTION_CAPTURE_SCREEN)

        assert getattr(tool, "_probe") is getattr(ela.perception, "_probe")  # noqa: B009
    finally:
        await ela.aclose()


async def test_on_a_machine_without_a_capture_helper_ela_still_starts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Linux in CI, Windows nodes later (§4): the capability exists, and the tool says why it
    cannot be used, rather than the composition failing or the capability vanishing."""
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    ela = await built(monkeypatch, tmp_path)
    try:
        assert PERCEPTION_CAPTURE_SCREEN in {spec.id for spec in ela.capabilities.specs()}
        assert isinstance(
            getattr(ela.tools.get(PERCEPTION_CAPTURE_SCREEN), "_capture"),  # noqa: B009
            UnsupportedScreenCapture,
        )
    finally:
        await ela.aclose()


def test_the_declared_scope_reaches_the_catalogue_and_the_placeholder_never_does(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M13.1 dec. A-bis: the convenience value exists, and production never runs under it.

    ``production_catalogue()`` keeps a default so the catalogue is constructible without an
    environment — the tests and ``scripts/generate_stato.py`` build it that way. The boundary,
    though, is the pair ``ELA_FS_ROOT`` + ``ELA_FS_SCOPE``, and neither has one: **a default that
    became the real boundary without anybody writing it is exactly what dec. A refuses.** This is
    the test that says the two never meet.
    """
    (tmp_path / "files" / "documenti" / "ela").mkdir(parents=True)
    declare(monkeypatch, tmp_path, ELA_FS_SCOPE='["documenti/ela"]')
    settings = Settings.load()

    catalogue = production_catalogue(
        notes_scope=settings.core.notes_scope, fs_scope=settings.filesystem.scope
    )

    for capability in (FS_READ, FS_WRITE):
        assert catalogue.get(capability).scope == ("documenti/ela",)
        assert UNDECLARED_FS_SCOPE not in catalogue.get(capability).scope


async def test_the_guardian_knows_which_device_is_the_core(ela: Ela) -> None:
    """M13.14, ADR 0068 (decision 10): ``ela.permissions`` cannot import ``ela.devices``, so the
    composition hands the Guardian the id of ``local`` — and a policy of ``fs.write`` covers a step
    placed there, and not one placed on a node. Checked on decisions, not on a field."""
    spec = ela.capabilities.get(FS_WRITE)
    policy = Authorization(
        id=AuthorizationId(UUID("00000000-0000-4000-8000-000000000901")),
        created_at=ela.clock.now(),
        capability_id=FS_WRITE,
        scope=("ELA/prova",),
        granted_by="local",
        expires_at=ela.clock.now() + timedelta(days=1),
        bounds=PolicyBounds(terms=spec.policy_terms, limits={}),  # type: ignore[arg-type]
    )
    arguments = {"path": "ELA/prova/x.md", "body": "b", "overwrite": False, "purpose": "la prova"}
    node = DeviceId(UUID("00000000-0000-4000-8000-00000000d0e0"))

    here = ela.guardian.decide(spec, arguments, authorization=policy, device_id=LOCAL_DEVICE_ID)
    there = ela.guardian.decide(spec, arguments, authorization=policy, device_id=node)

    assert here.outcome is PermissionOutcome.ALLOWED
    assert there.outcome is PermissionOutcome.DENIED
