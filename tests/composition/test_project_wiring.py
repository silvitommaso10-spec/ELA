"""How ``build`` wires the work on a project (M14.7, ADR 0083 §2, §3, §9): the two folders, the
fences or their absence, and the order of the closing."""

from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import UUID

import pytest

from ela.composition import ConfigurationError, Ela, Settings, build, root
from ela.domain import AuditEventType, ProjectId
from ela.infrastructure.machine.fences.session import FencedProjectSession, NoProjects
from ela.infrastructure.machine.fences.starter import profile_text
from ela.ports import NO_FENCE, ProjectSession
from ela.testing.fakes import FakeProjectSession
from tests.composition.support import create_schema, database_url, declare
from tests.infrastructure.machine.fences.support import ScriptedKernel
from tests.machines import POSIX, needs

PROJECTS = "ELA_PROJECTS_DIR"
CLAUDE = "ELA_CLAUDE_CONFIG_DIR"
PROJECT = ProjectId(UUID(int=7))
FOLDERS = ("the folders of the projects", "the login of the sessions on a project")


def test_with_no_line_the_folders_are_beside_the_captures(settings: Settings) -> None:
    beside = settings.captures.capture_dir.parent
    assert settings.projects_dir == beside / "projects"
    assert settings.claude_config_dir == beside / "claude"
    assert settings.tools_dir == beside / "tools"


def test_the_folders_are_among_the_places_no_tool_of_ela_touches(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    chosen = {PROJECTS: str(tmp_path / "p"), CLAUDE: str(tmp_path / "c")}
    declare(monkeypatch, tmp_path, **chosen)
    settings = Settings.load()
    own = settings.ela_s_own()
    assert [str(own[name]) for name in FOLDERS] == list(chosen.values())
    assert own["the programs ELA carries for them"] == settings.tools_dir


@pytest.mark.parametrize("variable", [PROJECTS, CLAUDE])
@pytest.mark.parametrize(
    ("line", "why"),
    [
        ("projects", "not an absolute path"),
        ("~/projects", "not an absolute path"),
        ("{tmp}/repository/.git/projects", "inside a .git"),
        ("{tmp}/repository/.GIT/projects", "inside a .git"),
    ],
)
def test_a_folder_that_cannot_be_ela_s_stops_the_start_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, variable: str, line: str, why: str
) -> None:
    declare(monkeypatch, tmp_path, **{variable: line.format(tmp=tmp_path)})
    with pytest.raises(ConfigurationError, match=why):
        Settings.load()


@pytest.mark.parametrize("where", [".claude", ".Claude", ".claude/ela", ".CLAUDE/ela", "."])
def test_the_user_s_own_configuration_is_never_that_of_ela_s_sessions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, where: str
) -> None:
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: home)
    declare(monkeypatch, tmp_path, **{CLAUDE: str(home / where)})
    with pytest.raises(ConfigurationError, match="your own ~/.claude"):
        Settings.load()
    declare(monkeypatch, tmp_path, **{CLAUDE: str(home / ".ela" / "claude")})
    assert Settings.load().claude_config_dir == home / ".ela" / "claude"  # the control


def _port(settings: Settings) -> ProjectSession:
    return root._project_sessions(settings, asyncio.Event())  # noqa: SLF001


async def test_without_a_fence_or_a_program_no_session_works_on_a_project(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(root, "loaded", lambda: None)
    no_kernel = _port(settings)
    monkeypatch.setattr(root, "loaded", ScriptedKernel)
    monkeypatch.setattr(root, "bundled_binary", lambda: tmp_path / "claude")
    no_program = _port(settings)
    for port, why in ((no_kernel, "no fence"), (no_program, "not installed")):
        assert isinstance(port, NoProjects)
        error = await port.open(PROJECT, None)
        assert error is not None and error.code == NO_FENCE and why in error.message


@needs(POSIX)
async def test_each_project_has_a_workshop_of_its_own_and_shares_the_login(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(root, "loaded", ScriptedKernel)
    monkeypatch.setattr(root, "bundled_binary", lambda: Path("/bin/ls"))
    port = _port(settings)
    assert isinstance(port, FencedProjectSession)
    mine, other = (port._workshop(ProjectId(UUID(int=one))) for one in (7, 8))  # noqa: SLF001
    assert mine.places.project == settings.projects_dir / PROJECT.hex
    assert mine.places.project != other.places.project
    assert mine.places.configuration == other.places.configuration == settings.claude_config_dir
    assert mine.places.tools == settings.tools_dir
    text = profile_text(mine.head(9))
    for place in settings.ela_s_own().values():
        assert str(place) in text, f"{place} is not named by the fence"


async def test_ela_closing_ends_the_work_while_there_is_a_database_to_write_it_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    sessions = FakeProjectSession(held=asyncio.Event())
    monkeypatch.setattr(root, "_project_sessions", lambda *_: sessions)
    ela = await build(Settings.load())
    await ela.projects.begin(PROJECT, None, "make a page", "opus")
    async with asyncio.timeout(5):
        while not sessions.legs:
            await asyncio.sleep(0)
    await ela.aclose()
    assert sessions.stopped == [PROJECT]

    after = await build(Settings.load())
    try:
        kinds = [one.event_type for one in await after.audit.read()]
    finally:
        await after.aclose()
    assert AuditEventType.PROJECT_SESSION_ENDED in kinds


async def test_a_start_up_ends_what_a_crash_left_of_the_projects(ela: Ela) -> None:
    """On the real port: no folder of a project, nothing to end, nothing to go on from."""
    assert await ela.projects.at_start() == 0
