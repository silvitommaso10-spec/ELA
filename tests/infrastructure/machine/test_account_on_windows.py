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
    NOT_SAID,
    PREFERENCES_FILE,
    WINDOW_ARGUMENTS,
    WINDOW_VARIABLES,
    WINDOWS_WINDOW_ARGUMENTS,
    AccountChrome,
    _prepared,
    reports_in,
    window_arguments,
    window_environment,
)
from ela.infrastructure.machine.holders import LOCKFILE, FolderLock
from ela.ports import (
    PROFILE_PROCESS,
    PROFILE_WINDOW,
    BrowserFailed,
    BrowserNotInstalled,
    BrowserUnsupported,
    ProfileBusy,
    ProfileUnsafe,
)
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


# ----------------------------------------------------------------------------------------
# Who holds the folder on Windows, and the lock (S2, 4 and 7; answer 284)
# ----------------------------------------------------------------------------------------


class Holding:
    """The Restart Manager as a test names it: who holds which file, or a doubt."""

    def __init__(self, *named: str, doubt: bool = False) -> None:
        self.named = named
        self.doubt = doubt
        self.asked: list[Path] = []

    def holders(self, path: Path) -> tuple[tuple[int, str], ...]:
        self.asked.append(path)
        if self.doubt:
            raise OSError(5, "RmGetList")
        return tuple((1000 + index, name) for index, name in enumerate(self.named))


def holding(profile: Path, held: Holding) -> AccountChrome:
    made = chrome(profile)
    made._holders = held
    return made


async def test_on_windows_a_folder_nobody_holds_is_taken_and_let_go(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    held = Holding()
    made = holding(profile, held)

    assert await made._free() == profile

    assert held.asked == [profile / LOCKFILE]
    assert FolderLock(profile).take() is False, "taken from the look until the launch ended"
    made._let_go()
    other = FolderLock(profile)
    assert other.take() is True
    other.release()


async def test_on_windows_a_folder_held_is_refused_with_who_holds_it(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    made = holding(profile, Holding("Google Chrome"))

    with pytest.raises(ProfileBusy) as busy:
        await made._free()

    assert (busy.value.by, busy.value.names) == (PROFILE_PROCESS, ("Google Chrome",))
    assert FolderLock(profile).take() is True, "a refusal lets the lock go"


async def test_on_windows_a_restart_manager_that_does_not_answer_is_held(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    made = holding(profile, Holding(doubt=True))

    with pytest.raises(ProfileBusy) as busy:
        await made._free()

    assert (busy.value.by, busy.value.names) == (PROFILE_PROCESS, (NOT_SAID,))


async def test_on_windows_a_lock_another_holds_is_the_window(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    made = holding(profile, Holding())
    made._usable()
    window = FolderLock(profile)
    assert window.take() is True

    try:
        with pytest.raises(ProfileBusy) as busy:
            await made._free()
    finally:
        window.release()

    assert busy.value.by == PROFILE_WINDOW


@pytest.mark.parametrize(
    ("held", "said"),
    [
        (Holding(), None),
        (Holding("Google Chrome"), PROFILE_PROCESS),
        (Holding(doubt=True), PROFILE_PROCESS),
    ],
    ids=["nobody", "held", "doubt"],
)
async def test_on_windows_who_holds_the_folder_is_asked_of_the_restart_manager(
    tmp_path: Path, held: Holding, said: str | None
) -> None:
    assert await holding(tmp_path / "profile", held).occupied() == said


# ----------------------------------------------------------------------------------------
# The window of the login on a Windows node (S2, 7; 300 (b), (c); 298)
# ----------------------------------------------------------------------------------------


def test_the_window_s_line_has_its_folder_first_and_the_two_switches_of_the_pc(
    tmp_path: Path, installed: Path
) -> None:
    profile = tmp_path / "profile"

    argv = window_arguments(installed, profile, "https://example.com/")

    assert argv[:3] == (str(installed), f"--user-data-dir={profile}", reports_in(profile))
    assert "--disable-breakpad" in argv and "--disable-extensions" in argv
    assert argv[-1] == "https://example.com/"
    assert window_arguments(installed, profile, None)[-1] == "--disable-extensions"


def test_the_window_s_line_and_its_ten_variables_are_these_and_no_other(
    tmp_path: Path, installed: Path
) -> None:
    """**Rule 7 of the review** (answer 333): the two switches of the PC, the ten variables and the
    whole line of the window, written out — the tests above build both sides from the constants,
    and a name dropped from them, or one added, would pass there."""
    profile = tmp_path / "profile"

    assert WINDOWS_WINDOW_ARGUMENTS == ("--disable-breakpad", "--disable-extensions")
    assert WINDOW_VARIABLES == (
        "HOMEDRIVE",
        "HOMEPATH",
        "LOGONSERVER",
        "SYSTEMDRIVE",
        "SYSTEMROOT",
        "TEMP",
        "USERDOMAIN",
        "USERNAME",
        "USERPROFILE",
        "WINDIR",
    )
    assert window_arguments(installed, profile, "https://example.com/") == (
        str(installed),
        f"--user-data-dir={profile}",
        reports_in(profile),
        *WINDOW_ARGUMENTS,
        "--disable-breakpad",
        "--disable-extensions",
        "https://example.com/",
    )


def test_the_window_s_environment_is_the_closed_one_and_the_ten_of_the_node() -> None:
    node = {name: f"value of {name}" for name in WINDOW_VARIABLES}
    node.update({"Path": "C:/Windows", "ELA_API_TOKEN": "x", "NODE_OPTIONS": "--y"})

    given = window_environment({"PATH": "", "LANG": "C.UTF-8"}, node)

    assert given == {
        "PATH": "",
        "LANG": "C.UTF-8",
        **{n: f"value of {n}" for n in WINDOW_VARIABLES},
    }


def test_the_window_s_environment_takes_only_what_the_node_has() -> None:
    assert window_environment({"PATH": ""}, {"windir": "C:/Windows"}) == {
        "PATH": "",
        "WINDIR": "C:/Windows",
    }


async def test_the_window_is_refused_on_a_system_nobody_measured(tmp_path: Path) -> None:
    with pytest.raises(BrowserUnsupported):
        await chrome(tmp_path / "profile", system="Darwin").window_alone(None, {})


@pytest.mark.parametrize(
    "address", ["--remote-debugging-port=9222", "file:///C:/", "chrome://settings"]
)
async def test_the_window_opens_on_the_address_of_a_site_or_on_none(
    tmp_path: Path, installed: Path, address: str
) -> None:
    made = holding(tmp_path / "profile", Holding())
    made._chrome = installed

    with pytest.raises(BrowserFailed, match="address of a site"):
        await made.window_alone(address, {})


async def test_the_window_is_not_opened_on_a_folder_somebody_holds(
    tmp_path: Path, installed: Path
) -> None:
    made = holding(tmp_path / "profile", Holding("Google Chrome"))
    made._chrome = installed

    with pytest.raises(ProfileBusy) as busy:
        await made.window_alone(None, {})

    assert busy.value.names == ("Google Chrome",)
    assert FolderLock(tmp_path / "profile").take() is True, "and the lock is let go"


async def test_the_window_is_started_with_its_line_and_the_environment_it_is_given(
    tmp_path: Path, installed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """**Rule 1 of the review** (answer 333): the window the node opens is started with
    :func:`window_arguments` — ``--user-data-dir`` of ELA's folder first — and the environment it is
    handed, nothing else; on any system, with the start replaced at the last step before Windows."""
    profile = tmp_path / "profile"
    made = holding(profile, Holding())
    made._chrome = installed
    started: list[tuple[tuple[str, ...], dict[str, str]]] = []

    async def start(argv: tuple[str, ...], environment: dict[str, str]) -> object:
        started.append((argv, dict(environment)))
        raise BrowserFailed("started here, and no further")

    monkeypatch.setattr(made, "_started_in_a_job", start)

    with pytest.raises(BrowserFailed, match="no further"):
        await made.window_alone("https://example.com/", {"PATH": "", "WINDIR": "C:/Windows"})

    assert started == [
        (
            window_arguments(installed, profile, "https://example.com/"),
            {"PATH": "", "WINDIR": "C:/Windows"},
        )
    ]
    assert started[0][0][1] == f"--user-data-dir={profile}"
    assert FolderLock(profile).take() is True, "and the lock is let go"


async def test_the_window_without_the_installed_chrome_is_said(tmp_path: Path) -> None:
    with pytest.raises(BrowserNotInstalled):
        await holding(tmp_path / "profile", Holding()).window_alone(None, {})
