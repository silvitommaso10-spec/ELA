"""The installed Chrome of a Windows node (M13.11, ADR 0075 §4): where it is looked for, what is
looked at, and the version read from it.

The decision — which file, and the sentence when there is none — is :func:`looked_up`, pure: it
runs here on any system with the folders and the readings given. The readings themselves —
``SHGetKnownFolderPath``, ``GetFileVersionInfoW``, the attribute of a reparse point — are held on
the job of Windows, against the runner's Chrome (answer 277: its absence is red there, never a
skip on Windows).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from ela.infrastructure.machine.chrome import (
    CHROME_IN_THE_PROGRAMS,
    InstalledChrome,
    NoInstalledChrome,
    WindowsFolders,
    installed_chrome,
    launchable,
    looked_up,
)
from tests import machines
from tests.the_machine_s_folders import the_user_s_folders, the_user_s_profile


def folders(tmp_path: Path, *, thirty_two_bits: bool = False) -> WindowsFolders:
    return WindowsFolders(
        programs=tmp_path / "Program Files",
        local=tmp_path / "AppData" / "Local",
        thirty_two_bits=thirty_two_bits,
    )


def chrome_in(folder: Path) -> Path:
    path = folder.joinpath(*CHROME_IN_THE_PROGRAMS)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"MZ")
    return path


def test_the_chrome_of_the_programs_is_found_with_the_version_read_from_it(tmp_path: Path) -> None:
    path = chrome_in(tmp_path / "Program Files")
    asked: list[Path] = []

    def version_of(found: Path) -> str:
        asked.append(found)
        return "158.0.8127.108"

    assert looked_up(folders(tmp_path), version_of=version_of) == InstalledChrome(
        path, "158.0.8127.108"
    )
    assert asked == [path]


def test_a_32_bit_python_is_carried_with_what_it_found(tmp_path: Path) -> None:
    chrome_in(tmp_path / "Program Files")

    found = looked_up(folders(tmp_path, thirty_two_bits=True), version_of=lambda _: "1.2.3.4")

    assert isinstance(found, InstalledChrome) and found.thirty_two_bits


def test_a_version_that_does_not_read_is_no_browser(tmp_path: Path) -> None:
    path = chrome_in(tmp_path / "Program Files")

    found = looked_up(folders(tmp_path), version_of=lambda _: None)

    assert found == NoInstalledChrome(f"the version of {path} cannot be read")


def test_no_chrome_in_the_programs_is_no_browser_and_says_where_it_looked(tmp_path: Path) -> None:
    found = looked_up(folders(tmp_path), version_of=lambda _: "1.2.3.4")

    path = (tmp_path / "Program Files").joinpath(*CHROME_IN_THE_PROGRAMS)
    assert found == NoInstalledChrome(f"no Chrome at {path}: it is not there")


def test_a_chrome_installed_for_one_user_only_is_no_browser_and_says_why(tmp_path: Path) -> None:
    chrome_in(tmp_path / "AppData" / "Local")

    found = looked_up(folders(tmp_path), version_of=lambda _: "1.2.3.4")

    assert isinstance(found, NoInstalledChrome)
    assert found.reason == (
        f"Chrome is installed for this user only, under {tmp_path / 'AppData' / 'Local'}: ELA uses "
        f"only the one in {tmp_path / 'Program Files'}, which only an administrator writes"
    )


def test_a_32_bit_python_says_which_folder_the_system_gave_it(tmp_path: Path) -> None:
    found = looked_up(folders(tmp_path, thirty_two_bits=True), version_of=lambda _: None)

    assert isinstance(found, NoInstalledChrome)
    assert found.reason.endswith(
        f"(this Python is a 32-bit one, and the folder of the programs the system gives it is "
        f"{tmp_path / 'Program Files'})"
    )


def test_what_launchable_refuses(tmp_path: Path) -> None:
    (tmp_path / "file").write_bytes(b"MZ")
    (tmp_path / "folder").mkdir()

    assert launchable(tmp_path / "file") is None
    assert launchable(tmp_path / "missing") == "it is not there"
    assert launchable(tmp_path / "folder") == "it is not a file"


@machines.needs(machines.POSIX, why="a symbolic link a user makes without a privilege")
def test_a_link_is_never_launched(tmp_path: Path) -> None:
    (tmp_path / "file").write_bytes(b"MZ")
    os.symlink(tmp_path / "file", tmp_path / "link")

    assert launchable(tmp_path / "link") == "it is a link"


@machines.needs(machines.WINDOWS, why="the folders and the version are asked of Windows")
def test_the_runner_s_chrome_is_found_by_the_system_and_its_version_read() -> None:
    """Answer 277: the Chrome of the image of the runner, in the folder of the programs; a step of
    the job verifies it is there before the tests, and its absence is red. **With the reader of the
    machine's folders** (answer 308 (6)): inside the suite the home is the test's."""
    found = installed_chrome(folders=the_user_s_folders)

    assert isinstance(found, InstalledChrome), found
    assert found.path.parts[-4:] == CHROME_IN_THE_PROGRAMS
    assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", found.version), found.version
    assert launchable(found.path) is None


def the_reader_in_a_process_of_its_own(home: Path) -> subprocess.CompletedProcess[str]:
    """The system's reader of the folders asked **in a new process** whose ``USERPROFILE`` is
    ``home``. Not in the suite's own: the shell keeps a known folder it resolved for the life of the
    process, so a reading there depends on the tests before it — the giro 48660817584 found the
    negative below green alone and red after the positive."""
    reading = (
        "from ela.infrastructure.machine.chrome import windows_folders\n"
        "folders = windows_folders()\n"
        "print(folders.local)\n"
        "print(folders.programs)\n"
    )
    return subprocess.run(
        [sys.executable, "-c", reading],
        env={**os.environ, "USERPROFILE": str(home)},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@machines.needs(machines.WINDOWS, why="the known folders are asked of Windows")
def test_the_system_s_reader_answers_under_the_user_s_own_home() -> None:
    """Answer 308 (6): **the condition of the product, built** — ``USERPROFILE`` the user's own
    profile, as on the PC —, and the system's reader answers with the user's local data."""
    asked = the_reader_in_a_process_of_its_own(the_user_s_profile())

    assert asked.returncode == 0, asked.stderr
    assert asked.stdout.splitlines() == [
        os.environ["LOCALAPPDATA"],
        str(the_user_s_folders().programs),
    ]


@machines.needs(machines.WINDOWS, why="the known folders are asked of Windows")
def test_under_a_home_without_its_local_data_the_system_s_reader_says_so(tmp_path: Path) -> None:
    """The negative of the one above, and the fact of the giro 48616003386: a home with no
    ``AppData\\Local`` — the test's — and ``SHGetKnownFolderPath`` answers an error."""
    asked = the_reader_in_a_process_of_its_own(tmp_path)

    assert asked.returncode != 0
    assert "SHGetKnownFolderPath" in asked.stderr, asked.stderr
