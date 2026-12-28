"""The fences of this machine, wired from the settings (M14.7, ADR 0083 §2, §8).

Two things are built on them: the sessions that work on a project, for the ELA that serves, and the
login those sessions are on, which the user does — and leaves — by hand, with two commands of their
own. The login has a folder beside those of the projects, and a mark of its own: a start-up of ELA
ends what a crash left of the projects, each in a folder named with its id, and never a login that
is going.
"""

from __future__ import annotations

import asyncio
import os
import platform
import shutil
from collections.abc import Callable, Iterator
from contextlib import suppress
from pathlib import Path
from typing import Final
from uuid import UUID

from ela.composition.settings import Settings
from ela.composition.system import ChargeReading
from ela.domain import (
    GITHUB,
    ErrorMetadata,
    ProjectId,
)
from ela.executive.ground import (
    DISK_LEAST,
    wanting,
)
from ela.executive.projects import Ground
from ela.executive.roadmap import PLAN_FILES
from ela.infrastructure.machine.agent import bundled_binary
from ela.infrastructure.machine.browser import shell_folder, shell_in
from ela.infrastructure.machine.fences.copies import to_begin, to_take
from ela.infrastructure.machine.fences.fetcher import SITES as PACKAGE_SITES
from ela.infrastructure.machine.fences.fetcher import toolchain
from ela.infrastructure.machine.fences.kernel import loaded
from ela.infrastructure.machine.fences.login import (
    LoginEnd,
    LogoutEnd,
    LogoutOutcome,
    Outcome,
    log_in,
    log_out,
)
from ela.infrastructure.machine.fences.measure import this_mac
from ela.infrastructure.machine.fences.session import FencedProjectSession, NoProjects
from ela.infrastructure.machine.fences.starter import FencedLauncher
from ela.infrastructure.machine.fences.way_out import PROVIDER_HOSTS, way_out
from ela.infrastructure.machine.fences.workshop import Places, Workshop
from ela.ports import ProjectSession

__all__ = [
    "LOGIN_FOLDER",
    "LoginEnd",
    "LogoutEnd",
    "LogoutOutcome",
    "Outcome",
    "PACKAGE_SITES",
    "claude_login",
    "claude_logout",
    "project_ground",
    "no_projects",
    "project_sessions",
    "beginning",
    "taking",
]

LOGIN_FOLDER: Final = "login"
_OF_THE_LOGIN: Final = UUID(int=0).hex
"""What the fence of a login is marked with, in the place of a project's id."""

Workshops = Callable[[str, str], Workshop]
"""The workshop in the folder of this name, marked with this identity."""


def _workshops(settings: Settings, stopping: asyncio.Event) -> Workshops | str:
    """What makes the fences of this machine, or why it has none. Every place of ELA's is shut in
    every fence, and what a fence needs of them is opened by name after."""
    kernel, claude = loaded(), bundled_binary()
    if kernel is None:
        return "this machine has no fence of the kernel to put a session in"
    if not claude.is_file():
        return "the Claude Code of the lock is not installed here"
    launcher, programs, mac = FencedLauncher(kernel, stopping), toolchain(), this_mac()
    own = tuple(settings.ela_s_own().values())

    def workshop(folder: str, identity: str) -> Workshop:
        return Workshop(
            Places(settings.projects_dir / folder, settings.claude_config_dir, settings.tools_dir),
            identity=identity,
            kernel=kernel,
            launcher=launcher,
            claude=claude,
            toolchain=programs,
            home=Path.home(),
            closed=own,
            mac=mac,
            disk_least=DISK_LEAST,
            browser=_browser_of_the_pictures,
        )

    return workshop


def _browser_of_the_pictures() -> Path | None:
    """The empty browser of the lock, by its real path, if it is installed: looked for when it is
    needed, because it may be installed after ELA was started."""
    folder = shell_folder(os.environ, platform.system())
    found = None if folder is None else shell_in(folder)
    return None if found is None else found.resolve()


def project_ground(settings: Settings, charge: ChargeReading) -> Ground:
    """What this Mac must have for a leg to go: the battery and the disk of the projects, read when
    it is asked and never remembered."""

    async def ground() -> ErrorMetadata | None:
        source, left = await charge()
        return wanting(source, left, _free(settings.projects_dir))

    return ground


def _free(folder: Path) -> int | None:
    """The bytes free where the projects are, or will be; ``None`` when nobody can say it."""
    try:
        there = next(one for one in (folder, *folder.parents) if one.is_dir())
        return shutil.disk_usage(there).free
    except OSError:
        return None


def taking(settings: Settings) -> Callable[[ProjectId, str], str]:
    """The command with which the user takes a commit of a project out of ELA, in a folder that is
    of that commit alone."""

    def command(project: ProjectId, commit: str) -> str:
        folder = f"ela-{project.hex[:8]}-{commit[:7]}"
        return to_take(_archive(settings, project), commit, folder)

    return command


def beginning(settings: Settings) -> Callable[[ProjectId, str, str, str], str]:
    """The command with which the user puts the commit a project began from on a branch of a
    repository of GitHub that has none of it (ADR 0085 §1)."""

    def command(project: ProjectId, commit: str, repository: str, branch: str) -> str:
        address = f"{GITHUB}/{repository}.git"
        return to_begin(_archive(settings, project), commit, address, branch)

    return command


def _archive(settings: Settings, project: ProjectId) -> Path:
    whole = settings.projects_dir / project.hex
    return Places(whole, settings.claude_config_dir, settings.tools_dir).archive


def project_sessions(settings: Settings, stopping: asyncio.Event) -> ProjectSession:
    """The sessions that work on a project: in the fences of this Mac's kernel, or nowhere. The
    sites of the packages are known here, and a leg opens those of the managers it names and no
    other: they are the ones the user said yes to."""
    made = _workshops(settings, stopping)
    if isinstance(made, str):
        return NoProjects(made)

    def of(project: ProjectId) -> Workshop:
        return made(project.hex, project.hex)

    return FencedProjectSession(settings.projects_dir, of, PACKAGE_SITES, names=PLAN_FILES)


def no_projects(sessions: ProjectSession) -> ErrorMetadata | None:
    """Why no session works on a project on this machine, or ``None``: it is known when ELA is
    composed, and does not change."""
    return sessions.why if isinstance(sessions, NoProjects) else None


async def claude_login(
    settings: Settings,
    *,
    keyboard: int,
    show: Callable[[bytes], None],
    interrupted: asyncio.Event,
) -> LoginEnd:
    """The login of ELA's sessions, on the terminal of ``keyboard``. One that is going already is
    ended first: the last who asks is the one who is there."""
    made = _workshops(settings, asyncio.Event())
    if isinstance(made, str):
        return LoginEnd(Outcome.NOT_STARTED, made)
    shop = made(LOGIN_FOLDER, _OF_THE_LOGIN)
    if not await shop.close():
        return LoginEnd(Outcome.NOT_STARTED, "a login of before is still alive")
    wrong = shop.prepare()
    if wrong is not None:
        return LoginEnd(Outcome.NOT_STARTED, wrong)
    try:
        async with way_out(PROVIDER_HOSTS) as proxy:
            wrong = await shop.stand_in_answers(shop.head(proxy.port))
            if wrong is not None:
                return LoginEnd(Outcome.NOT_STARTED, wrong)
            return await log_in(shop, proxy, keyboard=keyboard, show=show, interrupted=interrupted)
    except OSError as error:
        return LoginEnd(Outcome.NOT_STARTED, f"it could not begin: {error}")
    finally:
        await shop.close()


async def claude_logout(settings: Settings) -> LogoutEnd:
    """Leave the login of ELA's sessions. **Not while one of them is going, or a login is**: the
    kernel is asked, and not an ELA, which may be off and may not be the only one."""
    made = _workshops(settings, asyncio.Event())
    if isinstance(made, str):
        return LogoutEnd(LogoutOutcome.NOT_DONE, made)
    if any(shop.lives() for shop in _every_shop(settings, made)):
        return LogoutEnd(LogoutOutcome.IN_USE)
    shop = made(LOGIN_FOLDER, _OF_THE_LOGIN)
    wrong = shop.prepare()
    if wrong is not None:
        return LogoutEnd(LogoutOutcome.NOT_DONE, wrong)
    try:
        async with way_out(PROVIDER_HOSTS) as proxy:
            wrong = await shop.stand_in_answers(shop.head(proxy.port))
            if wrong is not None:
                return LogoutEnd(LogoutOutcome.NOT_DONE, wrong)
            return await log_out(shop, proxy)
    except OSError as error:
        return LogoutEnd(LogoutOutcome.NOT_DONE, f"it could not begin: {error}")
    finally:
        await shop.close()


def _every_shop(settings: Settings, made: Workshops) -> Iterator[Workshop]:
    """The one of the login, and the one of each project there is a folder of."""
    yield made(LOGIN_FOLDER, _OF_THE_LOGIN)
    folders = settings.projects_dir
    for folder in sorted(folders.iterdir()) if folders.is_dir() else ():
        with suppress(ValueError):
            yield made(folder.name, UUID(folder.name).hex)
