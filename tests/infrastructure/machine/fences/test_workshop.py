"""The folders and the fences of one project (M14.7, ADR 0083 §1-§3), with a kernel that answers
from a table."""

from __future__ import annotations

import asyncio
import os
import stat
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine.fences import standin
from ela.infrastructure.machine.fences.fetcher import Toolchain
from ela.infrastructure.machine.fences.profile import Fence, FenceKind
from ela.infrastructure.machine.fences.starter import NOT_HELD
from ela.infrastructure.machine.fences.way_out import WayOut
from ela.infrastructure.machine.fences.workshop import GIT
from ela.infrastructure.machine.launcher import Halt
from ela.ports import Command, Ending, Ran
from tests.awaited import lasts
from tests.infrastructure.machine.fences.support import (
    NEVER,
    Bench,
    ScriptedKernel,
    a_git,
    bench,
    every_place,
    no_fence,
    script,
    until,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)


def scripted(tmp_path: Path, **changed: object) -> tuple[Bench, ScriptedKernel]:
    kernel = ScriptedKernel()
    made = bench(tmp_path, kernel, sandbox=no_fence(tmp_path / "bin"), **changed)  # type: ignore[arg-type]
    return made, kernel


def answering(made: Bench, text: str) -> None:
    """A stand-in of the test's that says ``text``: on Linux the real one does not start."""
    program = made.shop.stand_in
    program.chmod(0o700)
    script(program, text)


@pytest.fixture
def taken_for_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(standin, "whole", lambda program: True)


def test_the_folders_are_ela_s_and_closed_to_others(tmp_path: Path) -> None:
    made, _ = scripted(tmp_path)
    assert made.shop.prepare() is None
    for folder in made.places.every():
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert standin.whole(made.shop.stand_in)
    # Another version of ELA's is another folder: it is not taken for one that somebody changed.
    assert made.shop.stand_in.parent.name == standin.FINGERPRINT[:16]
    assert made.shop.prepare() is None


@pytest.mark.parametrize("name", ["copy", "scratch", "void", "archive", "head"])
def test_a_link_in_the_place_of_a_folder_stops_everything(tmp_path: Path, name: str) -> None:
    made, _ = scripted(tmp_path)
    made.places.project.mkdir(parents=True)
    (made.places.project / name).symlink_to(made.home / ".ssh")
    assert made.shop.prepare() == f"{name} is not a folder of yours"


def test_and_so_does_a_link_above_it(tmp_path: Path) -> None:
    made, _ = scripted(tmp_path)
    (tmp_path / "elsewhere").mkdir()
    (made.home / ".ela/projects").symlink_to(tmp_path / "elsewhere")
    assert "is reached through a link" in str(made.shop.prepare())


def test_a_folder_that_cannot_be_made_is_said(tmp_path: Path) -> None:
    made, _ = scripted(tmp_path)
    (made.home / ".ela/projects").write_text("", encoding="utf-8")
    assert "cannot be prepared" in str(made.shop.prepare())


def test_a_folder_of_somebody_else_is_not_ela_s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made, _ = scripted(tmp_path)
    monkeypatch.setattr(os, "getuid", lambda: 12345)
    assert "is not a folder of yours" in str(made.shop.prepare())


def test_a_stand_in_that_is_not_whole_stops_everything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made, _ = scripted(tmp_path)
    monkeypatch.setattr(standin, "install", lambda folder: None)
    assert "the stand-in" in str(made.shop.prepare())


def test_every_fence_of_a_project_carries_its_id_and_shuts_ela_s_places(tmp_path: Path) -> None:
    made, _ = scripted(tmp_path)
    shop, places = made.shop, made.places
    preview = shop.preview(Path("/b/browser"), 9)
    fences = (shop.hands(), shop.server(9), shop.archive(), shop.fetching(9), shop.head(9), preview)
    login = shop.head(9, terminal=Path("/dev/ttys001"))
    for fence in (*fences, login):
        assert fence.mark == f"ela.fence.{fence.kind}.{made.identity}"
        assert fence.closed == every_place(made.places)
        assert made.home in fence.homes
    assert login.kind is FenceKind.LOGIN
    for fence in fences:
        sees = {*fence.writes, *fence.reads}
        assert (places.copy in sees) is (fence.kind in (FenceKind.HANDS, FenceKind.SERVER))
        assert (places.configuration in sees) is (fence.kind is FenceKind.HEAD)
        assert places.pictures not in sees
    # The browser reads the copy where there is no server to reach, and one of the two alone.
    alone = shop.preview(Path("/b/browser"), None)
    assert places.copy in alone.reads and alone.trial_ports == ()
    assert preview.trial_ports == (9,) and preview.writes == alone.writes == (places.preview,)


def test_the_world_of_each_fence_is_closed() -> None:
    """Every name, one by one: a new one is a decision, and turns this red."""
    from ela.infrastructure.machine.fences.workshop import Places, head_environment

    places = Places(Path("/p"), Path("/c"), Path("/t"))
    head = head_environment(places, Path("/t/security"), WayOut(9), "dumb")
    assert set(head) == {
        *("PATH", "HOME", "TMPDIR", "CLAUDE_CODE_TMPDIR", "LANG", "TERM", "CLAUDE_CONFIG_DIR"),
        *("HTTPS_PROXY", "HTTP_PROXY", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"),
        *("CLAUDE_CODE_DISABLE_AUTO_MEMORY", "CLAUDE_CODE_DISABLE_TERMINAL_TITLE"),
        *("CLAUDE_CODE_MAX_RETRIES", "DISABLE_AUTOUPDATER", "DISABLE_ERROR_REPORTING"),
        *("DISABLE_TELEMETRY", "ENABLE_CLAUDEAI_MCP_SERVERS"),
    }
    assert head["PATH"].split(":")[0] == "/t"
    assert head["HOME"] == "/p/void"


def test_the_world_of_the_hands_and_of_the_archive_is_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("ANTHROPIC_API_KEY", "ELA_API_TOKEN", "GH_TOKEN", "SSH_AUTH_SOCK"):
        monkeypatch.setenv(name, "of whoever runs ELA")
    made, _ = scripted(tmp_path)
    assert set(made.shop.environment(FenceKind.HANDS)) == {
        *("PATH", "HOME", "TMPDIR", "LANG", "SHELL", "GIT_CONFIG_NOSYSTEM", "GIT_TERMINAL_PROMPT"),
        *("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"),
        *("npm_config_cache", "npm_config_offline", "PIP_NO_INDEX", "PIP_FIND_LINKS"),
    }
    assert set(made.shop.environment(FenceKind.ARCHIVE)) == {
        *("PATH", "HOME", "TMPDIR", "LANG"),
        *("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_TERMINAL_PROMPT"),
    }
    assert "NODE_EXTRA_CA_CERTS" not in made.shop.head_environment(WayOut(9))
    # The browser of the pictures has a home of its own, which is emptied, and knows of no other.
    alone = str(made.places.preview)
    assert made.shop.environment(FenceKind.PREVIEW) == {
        **made.shop.environment(FenceKind.JUDGE),
        **{"HOME": alone, "TMPDIR": alone},
    }


def test_the_certificates_of_a_test_are_a_file_of_the_fence(tmp_path: Path) -> None:
    made, _ = scripted(tmp_path, certificates=Path("/ca.pem"))
    assert made.shop.head(9).files == (Path("/ca.pem"),)
    assert made.shop.head_environment(WayOut(9))["NODE_EXTRA_CA_CERTS"] == "/ca.pem"


async def test_a_session_may_start_when_every_fence_holds(
    tmp_path: Path, taken_for_whole: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    git = a_git(tmp_path / "bin")
    monkeypatch.setattr("ela.infrastructure.machine.fences.workshop.GIT", git)
    made, kernel = scripted(tmp_path)
    assert made.shop.prepare() is None
    answering(made, "exit 44")
    assert await made.shop.holds(9) is None
    kernel.wrong = {"/usr/bin/security"}
    assert await made.shop.holds(9) == (
        "hands: process-exec* /usr/bin/security is open in the fence"
    )
    kernel.wrong = {str(made.places.archive)}
    assert str(await made.shop.holds(9)).startswith("archive: ")


@pytest.mark.parametrize(
    ("does", "says"),
    [
        ("exit 0", "answers exited 0"),
        ("exit 44; :", None),
        ("echo found; exit 44", "answers exited 44"),
        (
            f"sleep {lasts(1.2, 'slower than the second it has, and so refused')}; exit 44",
            "answers exited 44",
        ),
        ("kill -9 $$", "answers signalled None"),
    ],
)
async def test_the_stand_in_answers_that_it_is_not_there_in_silence_and_at_once(
    tmp_path: Path, taken_for_whole: None, does: str, says: str | None
) -> None:
    made, _ = scripted(tmp_path)
    for folder in made.places.every():
        folder.mkdir(parents=True, exist_ok=True)
    script(made.shop.stand_in, does)
    why = await made.shop.stand_in_answers(made.shop.head(9))
    assert why is None if says is None else says in str(why)


async def test_a_stand_in_that_changed_is_not_even_started(tmp_path: Path) -> None:
    made, _ = scripted(tmp_path)
    assert made.shop.prepare() is None
    sign = tmp_path / "sign"
    answering(made, f"touch {sign}; exit 44")
    why = await made.shop.stand_in_answers(made.shop.head(9))
    assert why == "the stand-in of security changed"
    assert not sign.exists()


async def test_claude_code_is_asked_about_until_it_is_in_its_fence(tmp_path: Path) -> None:
    made, kernel = scripted(tmp_path)
    kernel.after = 2
    fence = made.shop.head(9)
    assert await made.shop.is_held(os.getpid(), fence) is None
    kernel.wrong = {"com.apple.SecurityServer"}
    assert "com.apple.SecurityServer is open" in str(await made.shop.is_held(os.getpid(), fence))


async def test_and_not_for_ever(tmp_path: Path) -> None:
    made, kernel = scripted(tmp_path, held=0.02)
    kernel.lost = True
    assert await made.shop.is_held(os.getpid(), made.shop.head(9)) == NOT_HELD


async def test_closing_looks_for_every_fence_of_the_project(tmp_path: Path) -> None:
    made, kernel = scripted(tmp_path)
    assert await made.shop.close() is True
    assert kernel.closed == [tuple(f"ela.fence.{kind}.{made.identity}" for kind in FenceKind)]
    kernel.closes = False
    assert await made.shop.close() is False


@pytest.mark.parametrize("kind", FenceKind)
def test_a_process_of_any_fence_of_the_project_is_alive_and_of_another_is_not(
    tmp_path: Path, kind: FenceKind
) -> None:
    made, kernel = scripted(tmp_path)
    kernel.alive = {f"ela.fence.{kind}.{'0' * 32}"}
    assert made.shop.lives() is False
    kernel.alive = {f"ela.fence.{kind}.{made.identity}"}
    assert made.shop.lives() is True


async def test_a_mac_with_no_manager_downloads_nothing(tmp_path: Path) -> None:
    made, _ = scripted(tmp_path)
    assert await made.shop.download("npm", ["react"], WayOut(9), NEVER) is None


def test_the_git_of_ela_is_not_the_door_that_looks_for_one() -> None:
    assert GIT.startswith("/Library/Developer/CommandLineTools/")


async def test_the_git_of_ela_runs_no_hook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Not even one of its own repository, where nobody but ELA writes: the vectors of git are
    tried in the copy, and this is the lock behind that one."""
    git = str(script(tmp_path / "bin" / "git", 'echo "$@"'))
    monkeypatch.setattr("ela.infrastructure.machine.fences.workshop.GIT", git)
    made, _ = scripted(tmp_path)
    assert made.shop.prepare() is None
    ran = await made.shop.git(("fetch", "a.bundle"), NEVER)
    assert ran.stdout.head == (
        b"-c core.hooksPath=/dev/null -c gc.auto=0 -c maintenance.auto=0 fetch a.bundle\n"
    )


async def test_what_downloads_runs_with_its_own_world_and_its_own_folders(tmp_path: Path) -> None:
    node = script(
        tmp_path / "bin/node",
        '[ "$1" = - ] && exec cat; env | cut -d= -f1 | sort | tr "\\n" " "; pwd',
    )
    tools = Toolchain(python=None, node=node, npm=tmp_path / "npm-cli.js")
    made, kernel = scripted(tmp_path, toolchain=tools)
    assert made.shop.prepare() is None
    assert node in made.shop.fetching(9).programs
    kernel.wrong = {"com.apple.SecurityServer"}  # and first its fence is proved, like the others
    ran = await made.shop.download("npm", ["react"], WayOut(9), NEVER)
    assert ran is not None and ran.ending is Ending.NOT_STARTED
    assert ran.failure == "fetch: mach-lookup com.apple.SecurityServer is open in the fence"
    kernel.wrong = set()
    ran = await made.shop.download("npm", ["react"], WayOut(9), NEVER)
    assert ran is not None and ran.code == 0
    said = ran.stdout.head.decode()
    assert "HTTPS_PROXY" in said and "ELA_" not in said
    assert said.rstrip().endswith(str(made.places.fetching))


async def test_two_downloads_are_one_after_the_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The end of the first ends whoever is in the fence, and there would be the program the kernel
    is asked about for the second: measured on macOS, the second did not start."""
    go = tmp_path / "go"
    node = script(
        tmp_path / "bin/node",
        f'[ "$1" = - ] && exec cat; while [ ! -f "{go}" ]; do sleep 0.01; done',
    )
    made, _ = scripted(
        tmp_path, toolchain=Toolchain(python=None, node=node, npm=tmp_path / "npm-cli.js")
    )
    assert made.shop.prepare() is None
    asked, launcher = list[Any](), type(made.launcher)
    proved = launcher.proved

    async def proves(*given: Any) -> str | None:
        asked.append(given)
        return await proved(*given)

    monkeypatch.setattr(launcher, "proved", proves)
    mark = made.shop.fetching(9).mark
    first = asyncio.ensure_future(made.shop.download("npm", ["react"], WayOut(9), NEVER))
    await until(lambda: made.shop._going[mark] == 1, "the first download")
    second = asyncio.ensure_future(made.shop.download("npm", ["vue"], WayOut(9), NEVER))
    for _ in range(10):
        await asyncio.sleep(0)
    meanwhile = len(asked)
    go.touch()
    ran = await asyncio.gather(first, second)
    assert [None if one is None else one.code for one in ran] == [0, 0]
    assert meanwhile == 1, "the first was still going"


async def test_a_server_is_started_in_its_fence_and_told_where_to_listen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Never in the hands, whose mark is of every command; and not at all where its fence does not
    hold."""
    made, kernel = scripted(tmp_path)
    shop = made.shop
    made.places.copy.mkdir(parents=True, exist_ok=True)
    ran: list[tuple[Fence, Command]] = []

    async def measured(fence: Fence, command: Command, stop: Halt, typed: bytes = b"") -> Ran:
        ran.append((fence, command))
        return Ran(Ending.EXITED, code=0)

    monkeypatch.setattr(shop, "_measured", measured)
    assert (await shop.serve("npm start", NEVER, 47_600, seconds=9, tail=70)).code == 0
    ((fence, command),) = ran
    assert (fence.kind, fence.trial_ports) == (FenceKind.SERVER, (47_600,))
    assert command.argv[-1] == "npm start" and command.folder == str(made.places.copy)
    environment = dict(command.environment)
    assert (environment.pop("PORT"), environment.pop("HOST")) == ("47600", "127.0.0.1")
    assert environment == shop.environment(FenceKind.SERVER) == shop.environment(FenceKind.HANDS)
    kernel.lost = True
    lost = await shop.serve("npm start", NEVER, 47_600, seconds=9, tail=70)
    assert lost.ending is Ending.NOT_STARTED and str(lost.failure).startswith("server: ")
    assert len(ran) == 1
    assert not shop.is_the_server(1)
    kernel.lost = False
    assert shop.is_the_server(1) and kernel._marks[1] == shop.mark(FenceKind.SERVER)  # noqa: SLF001


async def test_the_browser_of_the_pictures_has_its_fence_its_folder_and_its_world(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made, _ = scripted(tmp_path)
    ran: list[tuple[Fence, Command]] = []

    async def measured(fence: Fence, command: Command, stop: Halt, typed: bytes = b"") -> Ran:
        ran.append((fence, command))
        return Ran(Ending.EXITED, code=0)

    monkeypatch.setattr(made.shop, "_measured", measured)
    browser = Path("/b/browser")
    await made.shop.look(browser, ("/b/browser", "x"), NEVER, 47_600, 3)
    ((fence, command),) = ran
    assert fence == made.shop.preview(browser, 47_600)
    assert (command.argv, command.folder) == (("/b/browser", "x"), str(made.places.preview))
    assert dict(command.environment) == made.shop.environment(FenceKind.PREVIEW)
