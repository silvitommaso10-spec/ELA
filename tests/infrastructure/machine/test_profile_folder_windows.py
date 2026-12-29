"""What Windows says of the folder of ELA's profile, read by the node (M13.11, S2, 2–3; ADR 0079).

On the job of Windows of the CI: the readers of ``SystemLook``, with ``ctypes`` in this process. A
folder made by ``mkdir(0o700)`` has the protected DACL of the three entries — **its owner is read
as it is**: on a runner with an elevated token it may be ``BA`` and not the user (S2, 3: *from
knowledge, not verified*) —; a junction made with ``mklink /J`` is a reparse point, and its final
path is its target; a folder of the runner's disk is not of the network.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from ela.infrastructure.machine.profile_folder import (
    ADMINISTRATORS,
    CHROME_DATA,
    MADE,
    SystemLook,
    descriptor_of,
    kept_as_made,
    refusal,
)
from tests import machines
from tests.the_machine_s_folders import a_folder_of_the_user, the_user_s_folders

pytestmark = machines.needs(machines.WINDOWS, why="the readers of the folder are Windows's")

CMD = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "cmd.exe"


def test_the_user_is_the_sid_of_this_process() -> None:
    user = SystemLook().user()

    assert user.startswith("S-1-5-"), user


def test_whether_this_process_runs_elevated_is_read_from_its_token() -> None:
    """Answer 321: ``TokenElevation``, and the shell's own reading of the same token agrees — an
    administrator's token is elevated exactly when the shell says the user is an administrator."""
    import ctypes
    from ctypes import wintypes

    shell32 = ctypes.WinDLL("shell32")  # type: ignore[attr-defined]
    shell32.IsUserAnAdmin.restype = wintypes.BOOL
    shell32.IsUserAnAdmin.argtypes = []

    assert SystemLook().elevated() is bool(shell32.IsUserAnAdmin())


def test_a_folder_of_the_user_is_the_one_the_node_makes_on_a_pc(tmp_path: Path) -> None:
    """The condition the tests of the profile build (answer 321): the descriptor of a PC of a normal
    user, which the refusal lets through."""
    folder = a_folder_of_the_user(tmp_path / "profile")
    look = SystemLook(folders=the_user_s_folders)

    assert kept_as_made(look.descriptor(folder), look.user()) is None
    assert refusal(folder, look) is None


def test_a_folder_made_by_mkdir_0700_has_the_protected_dacl_of_the_three(tmp_path: Path) -> None:
    folder = tmp_path / "profile"
    folder.mkdir(mode=0o700)
    look = SystemLook()

    read = descriptor_of(look.descriptor(folder))

    assert read.flags == "P", read
    assert set(read.entries) == MADE and len(read.entries) == len(MADE), read
    assert read.owner in {look.user(), ADMINISTRATORS}, read


def test_the_owner_of_a_folder_is_said_by_its_sid_never_by_an_alias(tmp_path: Path) -> None:
    """The giro 48660817584: the user of the runner is the built-in Administrator, which SDDL calls
    ``LA``; read by its SID, a folder of the user is the user's (``a_folder_of_the_user``)."""
    look = SystemLook()
    folder = a_folder_of_the_user(tmp_path / "profile")

    owner = descriptor_of(look.descriptor(folder)).owner

    assert owner == look.user() and owner.startswith("S-1-"), owner


def test_a_folder_is_not_a_reparse_point_and_a_junction_is(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    junction = tmp_path / "junction"
    subprocess.run(
        [str(CMD), "/c", "mklink", "/J", str(junction), str(target)],
        check=True,
        capture_output=True,
    )
    look = SystemLook()

    assert look.reparse(target) is False
    assert look.reparse(junction) is True
    assert look.final(junction) == look.final(target)


def test_a_folder_of_this_disk_is_not_of_the_network(tmp_path: Path) -> None:
    assert SystemLook().remote(tmp_path) is False
    assert SystemLook().remote(Path(r"\\server\share\ela")) is True


def test_the_data_folder_of_chrome_is_below_the_local_data_of_the_user() -> None:
    found = SystemLook(folders=the_user_s_folders).chrome_data()

    assert found is not None and found.parts[-2:] == CHROME_DATA
    assert found.parent.parent.name == "Local", found
