"""The browser of ELA's profile on a Windows node, as the adapter is built there (M13.11, S2, 1–4;
ADR 0079).

**Named, never being it** (ADR 0031 §3): the system is a parameter and the look at the folder a
fake, so a Mac proves the branch of Windows; nothing is launched here. The installed Chrome by its
path and never by a channel; the folder made by ``mkdir(0o700)`` and refused in the forms Windows
has; the preferences written where Python has no ``O_NOFOLLOW``. The readers of the system are
held by the job of Windows.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from ela.composition.root import BROWSER_CLOSE_GRACE_SECONDS as CLOSING
from ela.infrastructure.machine.account import (
    LAUNCH_ARGUMENTS,
    MEASURED,
    PREFERENCES_FILE,
    AccountChrome,
    _prepared,
    reports_in,
)
from ela.ports import BrowserUnsupported, ProfileUnsafe
from tests.infrastructure.machine.test_profile_folder import AS_MADE, Look


async def _never() -> None:
    raise AssertionError("no page is kept here")


def chrome(
    profile: Path,
    *,
    look: Look | None = None,
    executable: Path | None = None,
    system: str = "Windows",
) -> AccountChrome:
    """The adapter of a Windows node on ``profile``, as the composition builds it — and nothing
    started."""
    return AccountChrome(
        asyncio.Event(),
        environment={"PATH": "", "HOME": str(Path.home()), "LANG": "C.UTF-8"},
        kept=_never,
        system=system,
        profile=profile,
        shown=lambda: False,
        closing=CLOSING,
        executable=executable,
        look=Look() if look is None else look,
    )


@pytest.fixture
def installed(tmp_path: Path) -> Path:
    made = tmp_path / "Program Files" / "Google" / "Chrome" / "Application" / "chrome.exe"
    made.parent.mkdir(parents=True)
    made.write_bytes(b"MZ")
    return made


def test_the_systems_measured_are_the_mac_and_windows() -> None:
    assert frozenset({"Darwin", "Windows"}) == MEASURED


async def test_a_system_nobody_measured_is_said_at_its_first_use(tmp_path: Path) -> None:
    made = chrome(tmp_path / "profile", system="Linux")

    with pytest.raises(BrowserUnsupported):
        await made.installed()
    with pytest.raises(BrowserUnsupported):
        await made.occupied()


async def test_on_windows_the_installed_chrome_is_launched_by_its_path_never_by_a_channel(
    tmp_path: Path, installed: Path
) -> None:
    profile = tmp_path / "profile"
    made = chrome(profile, executable=installed)

    launched = made._launch()

    assert await made.installed() is True
    assert launched["executable_path"] == str(installed)
    assert "channel" not in launched and "ignore_default_args" not in launched
    assert launched["chromium_sandbox"] is True
    assert launched["args"] == [*LAUNCH_ARGUMENTS, reports_in(profile)]


async def test_on_windows_without_the_installed_chrome_there_is_none(tmp_path: Path) -> None:
    assert await chrome(tmp_path / "profile").installed() is False
    assert await chrome(tmp_path / "profile", executable=tmp_path / "gone.exe").installed() is False


def test_on_windows_the_folder_is_made_and_looked_at(tmp_path: Path) -> None:
    profile = tmp_path / "profile"

    assert chrome(profile)._usable() == profile
    assert profile.is_dir()


def test_on_windows_the_mode_of_the_folder_says_nothing(tmp_path: Path) -> None:
    """``st_mode`` is ``0o777`` on Windows: the DACL decides, not the mode."""
    profile = tmp_path / "profile"
    profile.mkdir(mode=0o755)

    assert chrome(profile)._usable() == profile


@pytest.mark.parametrize(
    ("look", "said"),
    [
        (Look(sddl=AS_MADE + "(A;OICI;FA;;;WD)"), "permissions"),
        (Look(who="S-1-5-21-9-9-9-9"), "another user"),
    ],
    ids=["dacl", "owner"],
)
def test_on_windows_the_folder_is_refused_with_what_the_look_says(
    tmp_path: Path, look: Look, said: str
) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()

    with pytest.raises(ProfileUnsafe) as refused:
        chrome(profile, look=look)._usable()

    assert said in str(refused.value)


def test_on_windows_a_junction_is_refused_before_anything_else(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()

    with pytest.raises(ProfileUnsafe, match="junction"):
        chrome(profile, look=Look(junctions={profile}))._usable()


def test_on_windows_a_file_is_not_a_folder(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.write_text("", encoding="utf-8")

    with pytest.raises(ProfileUnsafe, match="not a folder"):
        chrome(profile)._usable()


def test_the_preferences_are_written_where_python_has_no_o_nofollow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S2, 4: the Python of Windows has no ``os.O_NOFOLLOW``; ``_prepared`` writes all the same."""
    monkeypatch.delattr(os, "O_NOFOLLOW", raising=False)
    profile = tmp_path / "profile"
    profile.mkdir()

    _prepared(profile, driven=False)

    assert profile.joinpath(*PREFERENCES_FILE).is_file()
