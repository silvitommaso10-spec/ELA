"""How ``build`` wires the work on a project (M14.7, ADR 0083 §2, §3, §9): the two folders, the
fences or their absence, and the order of the closing."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, ClassVar
from uuid import UUID

import pytest
from pydantic import ValidationError

from ela.composition import ConfigurationError, Ela, Settings, build, fences, root
from ela.composition.settings import ProjectSettings
from ela.composition.system import charge_nobody_reads
from ela.devices.local import LOCAL_USER
from ela.domain import (
    AuditEventType,
    ErrorMetadata,
    ModelChosen,
    ProjectId,
)
from ela.infrastructure.machine.fences.profile import Fence, FenceKind
from ela.infrastructure.machine.fences.session import FencedProjectSession, NoProjects
from ela.infrastructure.machine.fences.starter import profile_text
from ela.infrastructure.machine.fences.voices import must_be_open, must_be_shut
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.ports import NO_FENCE, SESSION_STOPPED, ProjectSession
from ela.testing.fakes import FakeProjectSession
from tests.composition.support import create_schema, database_url, declare
from tests.infrastructure.github.false_github import a_key
from tests.infrastructure.machine.fences.support import ScriptedKernel
from tests.machines import POSIX, needs

PROJECTS = "ELA_PROJECTS_DIR"
CLAUDE = "ELA_CLAUDE_CONFIG_DIR"
KEY_FILE = "ELA_GITHUB_TOKEN_FILE"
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


def test_the_command_that_takes_the_work_names_the_repository_of_that_project(
    settings: Settings,
) -> None:
    command = fences.taking(settings)(PROJECT, "c0ffee0123456789")
    assert str(settings.projects_dir / PROJECT.hex / "archive") in command
    # A folder of its own for each project and each commit: nothing is written over.
    assert f"ela-{PROJECT.hex[:8]}-c0ffee0" in command and "c0ffee0123456789:" in command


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


def pieces() -> tuple[str, str]:
    """The two ends of the key: of a long value the library repeats those, and not the middle."""
    return a_key()[:20], a_key()[-20:]


def told_of_the_key_s_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, line: str) -> str:
    """Everything a start-up that is refused says, with what is behind the error too."""
    declare(monkeypatch, tmp_path, **{KEY_FILE: line})
    with pytest.raises(ConfigurationError) as refused:
        Settings.load()
    behind = refused.value.__cause__
    return "\n".join((str(refused.value), repr(refused.value), str(behind), repr(behind)))


def test_a_key_written_where_its_file_goes_is_repeated_nowhere(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The easiest mistake there is, and the message is what one copies to ask for help."""
    said = told_of_the_key_s_file(monkeypatch, tmp_path, a_key())

    assert not any(one in said for one in pieces()) and KEY_FILE in said
    assert "the path of the file with the key, and not the key" in said


def test_nor_by_the_section_that_reads_that_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Under what the start-up says there is what the library says, which repeats what it read."""
    declare(monkeypatch, tmp_path, **{KEY_FILE: a_key()})
    with pytest.raises(ValidationError) as refused:
        ProjectSettings()
    assert not any(one in str(refused.value) + repr(refused.value) for one in pieces())


@pytest.mark.parametrize("line", ["keys/github", "~/github"])
def test_the_file_of_the_key_is_named_by_its_whole_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, line: str
) -> None:
    said = told_of_the_key_s_file(monkeypatch, tmp_path, line)

    assert "the whole path" in said and line not in said


@pytest.mark.parametrize("letter", ['"', "^", "\\"])
def test_the_file_of_the_key_has_a_path_a_fence_can_close(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, letter: str
) -> None:
    """Every fence names it to close it: with a path no fence can say, no session would begin."""
    said = told_of_the_key_s_file(monkeypatch, tmp_path, f"{tmp_path}/a{letter}key")

    assert "no fence can name" in said


@pytest.mark.parametrize("where", [PROJECTS, CLAUDE, None])
def test_the_file_of_the_key_is_not_where_the_sessions_work(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, where: str | None
) -> None:
    folder = tmp_path / "theirs"
    if where is not None:
        monkeypatch.setenv(where, str(folder))
    else:
        declare(monkeypatch, tmp_path)
        folder = Settings.load().tools_dir

    said = told_of_the_key_s_file(monkeypatch, tmp_path, f"{folder}/one/KEY")

    assert "where the sessions of the projects work" in said


def test_the_file_of_the_key_may_be_anywhere_else(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    declare(monkeypatch, tmp_path, **{KEY_FILE: f"{tmp_path}/a key"})

    settings = Settings.load()

    assert settings.projects.github_token_file == tmp_path / "a key"
    assert settings.ela_s_own()["the key for GitHub"] == tmp_path / "a key"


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
    return fences.project_sessions(settings, asyncio.Event())


async def test_without_a_fence_or_a_program_no_session_works_on_a_project(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(fences, "loaded", lambda: None)
    no_kernel = _port(settings)
    monkeypatch.setattr(fences, "loaded", ScriptedKernel)
    monkeypatch.setattr(fences, "bundled_binary", lambda: tmp_path / "claude")
    no_program = _port(settings)
    for port, why in ((no_kernel, "no fence"), (no_program, "not installed")):
        assert isinstance(port, NoProjects)
        error = await port.open(PROJECT, None)
        assert error is not None and error.code == NO_FENCE and why in error.message
        assert fences.no_projects(port) == error
    assert fences.no_projects(FakeProjectSession()) is None


@needs(POSIX)
async def test_each_project_has_a_workshop_of_its_own_and_shares_the_login(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fences, "loaded", ScriptedKernel)
    monkeypatch.setattr(fences, "bundled_binary", lambda: Path("/bin/ls"))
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


def test_the_browser_of_the_pictures_is_the_shell_of_the_lock_looked_for_each_time(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """By its real path, which is the one a fence names; and it may be installed after ELA was
    started."""
    folder = tmp_path / "browsers"
    monkeypatch.setattr(fences, "shell_folder", lambda environment, system: folder)
    assert fences._browser_of_the_pictures() is None  # noqa: SLF001
    real = tmp_path / "real" / "chrome-headless-shell-mac" / "chrome-headless-shell"
    real.parent.mkdir(parents=True)
    real.touch()
    folder.symlink_to(real.parent.parent)
    assert fences._browser_of_the_pictures() == real.resolve()  # noqa: SLF001
    monkeypatch.setattr(fences, "shell_folder", lambda environment, system: None)
    assert fences._browser_of_the_pictures() is None  # noqa: SLF001


async def test_ela_closing_ends_the_work_while_there_is_a_database_to_write_it_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    sessions = FakeProjectSession(held=asyncio.Event())
    monkeypatch.setattr(root, "project_sessions", lambda *_: sessions)
    monkeypatch.setattr(root, "charge_reading", lambda _: charge_nobody_reads)
    ela = await build(Settings.load())
    project = await ela.projects.begin("make a page", None)
    assert not isinstance(project, ErrorMetadata), project
    chosen = ModelChosen(model="opus", by=str(LOCAL_USER.id))
    assert await ela.projects.take(project, chosen, LOCAL_USER) is None
    async with asyncio.timeout(20):
        while not sessions.legs:
            await asyncio.sleep(0)
    await ela.aclose()
    assert sessions.stopped == [project]

    after = await build(Settings.load())
    try:
        kinds = [one.event_type for one in await after.audit.read()]
    finally:
        await after.aclose()
    assert AuditEventType.PROJECT_SESSION_ENDED in kinds


async def test_the_signal_that_stops_ela_stops_the_projects_before_they_are_closed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    monkeypatch.setattr(root, "project_sessions", lambda *_: FakeProjectSession())
    ela = await build(Settings.load())
    try:
        project = await ela.projects.begin("make a page", None)
        assert not isinstance(project, ErrorMetadata), project
        assert await ela.projects.diff(project, whole=False) == ()  # the control
        ela.stopping.set()
        refused = await ela.projects.diff(project, whole=False)
        assert isinstance(refused, ErrorMetadata) and refused.code == SESSION_STOPPED
    finally:
        await ela.aclose()


async def test_a_start_up_ends_what_a_crash_left_of_the_projects(ela: Ela) -> None:
    """On the real port: no folder of a project, nothing to end, nothing to go on from."""
    assert await ela.projects.at_start() == ()


# ----------------------------------------------------------------------------------------
# The login the sessions are on (ADR 0083 §8)
# ----------------------------------------------------------------------------------------


class AWayOut:
    """The proxy of a login, that is not started."""

    port = 9
    url = "http://127.0.0.1:9"
    refused: ClassVar[list[str]] = []


@pytest.fixture
def the_login(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Callable[..., Awaitable[fences.LoginEnd]]:
    """A login where the kernel is a table and Claude Code is not started: ``log_in`` is replaced,
    and says in which workshop it was asked for."""
    kernel = ScriptedKernel()
    shops: list[Workshop] = []

    async def instead(shop: Workshop, proxy: AWayOut, **_: object) -> fences.LoginEnd:
        shops.append(shop)
        return fences.LoginEnd(fences.Outcome.KEPT)

    @asynccontextmanager
    async def leave(hosts: Sequence[str]) -> AsyncIterator[AWayOut]:
        assert hosts == fences.PROVIDER_HOSTS
        yield AWayOut()

    async def answers(shop: Workshop, fence: object) -> str | None:
        return None

    monkeypatch.setattr(fences, "loaded", lambda: kernel)
    monkeypatch.setattr(fences, "bundled_binary", lambda: Path("/bin/ls"))
    monkeypatch.setattr(fences, "log_in", instead)
    monkeypatch.setattr(fences, "way_out", leave)
    monkeypatch.setattr(Workshop, "stand_in_answers", answers)

    async def run() -> fences.LoginEnd:
        return await fences.claude_login(
            settings, keyboard=0, show=lambda _: None, interrupted=asyncio.Event()
        )

    run.kernel, run.shops = kernel, shops  # type: ignore[attr-defined]
    return run


@needs(POSIX)
async def test_the_login_is_where_the_sessions_look_for_it_and_is_no_project(
    settings: Settings, the_login: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert await the_login() == fences.LoginEnd(fences.Outcome.KEPT)
    [shop] = the_login.shops
    assert shop.places.configuration == settings.claude_config_dir
    assert shop.places.project == settings.projects_dir / "login"
    marks = set(the_login.kernel.closed[0])
    assert len(the_login.kernel.closed) == 2  # the one of before, and what this one left

    # A start-up of ELA ends what was left of the projects, and not a login that is going.
    (settings.projects_dir / PROJECT.hex).mkdir()
    assert await fences.project_sessions(settings, asyncio.Event()).sweep() == ()
    [swept] = the_login.kernel.closed[2:]
    assert not marks & set(swept) and all(PROJECT.hex in one for one in swept)


@needs(POSIX)
async def test_no_fence_is_asked_to_be_open_and_shut_in_the_same_place(the_login: Any) -> None:
    """With the settings of a whole ELA, every place of hers is shut by name: a fence that opens
    one of them is asked about the others, or it would never hold and nothing would start."""
    await the_login()
    [shop] = the_login.shops
    for fence in (
        *(shop.hands(), shop.judge(), shop.archive(), shop.fetching(9)),
        *(shop.head(9), shop.head(9, terminal=Path("/dev/null"))),
    ):
        opened = set(must_be_open(fence))
        assert opened and not opened & set(must_be_shut(fence, Path.home())), fence.kind


@needs(POSIX)
async def test_a_login_does_not_begin_where_something_is_not_as_it_must_be(
    the_login: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async def silent(shop: Workshop, fence: object) -> str | None:
        return "the stand-in changed"

    @asynccontextmanager
    async def closed(hosts: Sequence[str]) -> AsyncIterator[AWayOut]:
        raise OSError("no proxy")
        yield AWayOut()

    wrongs: tuple[tuple[str, object, str, object], ...] = (
        ("the stand-in changed", Workshop, "stand_in_answers", silent),
        ("it could not begin: no proxy", fences, "way_out", closed),
        ("a folder is a link", Workshop, "prepare", lambda _: "a folder is a link"),
        ("a login of before is still alive", the_login.kernel, "closes", False),
        ("the Claude Code of the lock", fences, "bundled_binary", lambda: tmp_path / "none"),
        ("no fence of the kernel", fences, "loaded", lambda: None),
    )
    for why, where, name, wrong in wrongs:
        with monkeypatch.context() as patched:
            patched.setattr(where, name, wrong)
            ended = await the_login()
        assert ended.outcome is fences.Outcome.NOT_STARTED and why in str(ended.stopped)
    assert the_login.shops == []
    assert (await the_login()).outcome is fences.Outcome.KEPT  # the control


@pytest.fixture
def the_logout(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, the_login: Any
) -> Callable[[], Awaitable[fences.LogoutEnd]]:
    """The same table, and a logout that is not started: it says in which workshop it was asked."""

    async def instead(shop: Workshop, proxy: AWayOut) -> fences.LogoutEnd:
        the_login.shops.append(shop)
        return fences.LogoutEnd(fences.LogoutOutcome.CONFIRMED)

    monkeypatch.setattr(fences, "log_out", instead)

    async def run() -> fences.LogoutEnd:
        return await fences.claude_logout(settings)

    run.kernel, run.shops = the_login.kernel, the_login.shops  # type: ignore[attr-defined]
    return run


@needs(POSIX)
async def test_a_logout_is_of_the_login_of_the_sessions(
    settings: Settings, the_logout: Any
) -> None:
    assert (await the_logout()).outcome is fences.LogoutOutcome.CONFIRMED
    [shop] = the_logout.shops
    assert shop.places.configuration == settings.claude_config_dir
    assert shop.places.project == settings.projects_dir / "login"


@needs(POSIX)
async def test_a_logout_asks_the_stand_in_before_claude_code_as_a_login_does(
    the_logout: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It holds the login while it runs: in a fence that does not hold, nobody starts it."""
    asked = []

    async def silent(shop: Workshop, fence: Fence) -> str | None:
        asked.append(fence.kind)
        return "the stand-in changed"

    with monkeypatch.context() as patched:
        patched.setattr(Workshop, "stand_in_answers", silent)
        ended = await the_logout()
    assert ended == fences.LogoutEnd(fences.LogoutOutcome.NOT_DONE, "the stand-in changed")
    assert asked == [FenceKind.HEAD] and the_logout.shops == []
    assert (await the_logout()).outcome is fences.LogoutOutcome.CONFIRMED  # the control


@needs(POSIX)
@pytest.mark.parametrize("kind", ["head", "hands", "judge", "login"])
async def test_a_logout_does_not_take_the_login_from_a_session_that_is_going(
    settings: Settings, the_logout: Any, kind: str
) -> None:
    """Whatever ELA it is of: it is asked of the kernel, and not of an ELA that may be off."""
    (settings.projects_dir / PROJECT.hex).mkdir(parents=True, exist_ok=True)
    (settings.projects_dir / "not a project").mkdir()
    whose = UUID(int=0).hex if kind == "login" else PROJECT.hex
    the_logout.kernel.alive = {f"ela.fence.{kind}.{whose}"}
    ended = await the_logout()
    assert ended.outcome is fences.LogoutOutcome.IN_USE and the_logout.shops == []
    the_logout.kernel.alive = set()
    assert (await the_logout()).outcome is fences.LogoutOutcome.CONFIRMED  # the control


@needs(POSIX)
async def test_a_logout_that_cannot_begin_says_why(
    the_logout: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    @asynccontextmanager
    async def closed(hosts: Sequence[str]) -> AsyncIterator[AWayOut]:
        raise OSError("no proxy")
        yield AWayOut()

    wrongs: tuple[tuple[str, object, str, object], ...] = (
        ("it could not begin: no proxy", fences, "way_out", closed),
        ("a folder is a link", Workshop, "prepare", lambda _: "a folder is a link"),
        ("no fence of the kernel", fences, "loaded", lambda: None),
    )
    for why, where, name, wrong in wrongs:
        with monkeypatch.context() as patched:
            patched.setattr(where, name, wrong)
            ended = await the_logout()
        assert ended.outcome is fences.LogoutOutcome.NOT_DONE and why in str(ended.why)
    assert the_logout.shops == []
