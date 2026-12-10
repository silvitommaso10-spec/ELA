"""The folder of ELA's profile on a Windows node, as the node looks at it (M13.11, S2, 2–3; ADR
0079).

On a fake of the system: **named, never being it** — a Mac proves the branch of Windows (ADR 0031
§3); the readers of the system themselves are held by the job of Windows
(``test_profile_folder_windows.py``). Each refusal with its case, and its negative: the folder ELA
made passes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from ela.infrastructure.machine.profile_folder import (
    ADMINISTRATORS,
    ELEVATED,
    MADE,
    descriptor_of,
    kept_as_made,
    onedrive_roots,
    refusal,
)

USER = "S-1-5-21-1111111111-2222222222-3333333333-1001"
AS_MADE = f"O:{USER}D:P(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)"
"""What ``mkdir(0o700)`` gives on Windows, the owner beside it (A4 (iv), A:106)."""


@dataclass
class Look:
    """The system as a test names it: everything ``AS_MADE`` and local unless a test says not."""

    chrome: Path | None = None
    clouds: tuple[Path, ...] = ()
    remotes: set[Path] = field(default_factory=set)
    junctions: set[Path] = field(default_factory=set)
    finals: dict[Path, Path] = field(default_factory=dict)
    sddl: str = AS_MADE
    who: str = USER
    raised: bool = False

    def final(self, path: Path) -> Path:
        return self.finals.get(path, path)

    def reparse(self, path: Path) -> bool:
        return path in self.junctions

    def remote(self, path: Path) -> bool:
        return path in self.remotes

    def descriptor(self, path: Path) -> str:
        return self.sddl

    def user(self) -> str:
        return self.who

    def elevated(self) -> bool:
        return self.raised

    def chrome_data(self) -> Path | None:
        return self.chrome

    def onedrive(self) -> tuple[Path, ...]:
        return self.clouds


@pytest.fixture
def profile(tmp_path: Path) -> Path:
    made = tmp_path / "ela-profile"
    made.mkdir()
    return made


def test_the_folder_ela_made_passes(profile: Path) -> None:
    assert refusal(profile, Look(chrome=profile.parent / "Google" / "Chrome")) is None


def test_the_descriptor_is_read_in_its_parts() -> None:
    read = descriptor_of(AS_MADE + "S:AI")

    assert read.owner == USER
    assert read.flags == "P"
    assert set(read.entries) == MADE


@pytest.mark.parametrize(
    "sddl",
    [
        f"O:{USER}D:(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)",
        f"O:{USER}D:PAI(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)",
    ],
    ids=["not-protected", "auto-inherited"],
)
def test_a_dacl_that_is_not_protected_alone_is_refused(sddl: str) -> None:
    assert kept_as_made(sddl, USER) is not None


@pytest.mark.parametrize(
    "sddl",
    [
        AS_MADE + "(A;OICI;FA;;;WD)",
        f"O:{USER}D:P(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)",
        f"O:{USER}D:P(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICIID;FA;;;BA)",
        f"O:{USER}D:P(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;BA)",
        f"O:{USER}D:P(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FR;;;BA)",
    ],
    ids=["one-more", "one-less", "inherited", "twice", "other-rights"],
)
def test_a_dacl_with_other_entries_is_refused(sddl: str) -> None:
    assert kept_as_made(sddl, USER) == (
        "its permissions are not the ones ELA makes: you, the system and the administrators"
    )


@pytest.mark.parametrize("owner", ["BA", "S-1-5-21-1111111111-2222222222-3333333333-1002", ""])
def test_another_owner_is_refused(owner: str) -> None:
    sddl = AS_MADE.replace(f"O:{USER}", f"O:{owner}" if owner else "")

    assert kept_as_made(sddl, USER) == "it belongs to another user"


def test_a_folder_of_the_administrators_on_an_elevated_node_says_the_case(profile: Path) -> None:
    """Answer 321: **a node that runs elevated makes a folder whose owner is the administrators'**,
    and «it belongs to another user» would be false to the letter. The refusal stays — the folder is
    not the one a PC of a normal user makes (A4 (iv)) — and it says why, and what to do."""
    sddl = AS_MADE.replace(f"O:{USER}", f"O:{ADMINISTRATORS}")

    said = refusal(profile, Look(sddl=sddl, raised=True))

    assert said == ELEVATED
    assert "elevated" in said and "a window of a normal user" in said


def test_a_folder_of_the_administrators_on_a_node_that_is_not_elevated_is_another_s(
    profile: Path,
) -> None:
    """The other half: not elevated, a folder of the administrators was not made by this node."""
    sddl = AS_MADE.replace(f"O:{USER}", f"O:{ADMINISTRATORS}")

    assert refusal(profile, Look(sddl=sddl, raised=False)) == "it belongs to another user"


def test_another_user_s_folder_on_an_elevated_node_is_another_s(profile: Path) -> None:
    sddl = AS_MADE.replace(f"O:{USER}", "O:S-1-5-21-1111111111-2222222222-3333333333-1002")

    assert refusal(profile, Look(sddl=sddl, raised=True)) == "it belongs to another user"


def test_inside_the_data_folder_of_chrome_is_refused(tmp_path: Path) -> None:
    chrome = tmp_path / "Google" / "Chrome"
    inside = chrome / "User Data" / "ela"
    inside.mkdir(parents=True)

    said = refusal(inside, Look(chrome=chrome))

    assert said is not None and "data folder of Chrome" in said


def test_a_folder_that_holds_the_data_folder_of_chrome_is_refused(tmp_path: Path) -> None:
    chrome = tmp_path / "Google" / "Chrome"
    chrome.mkdir(parents=True)

    said = refusal(tmp_path, Look(chrome=chrome))

    assert said is not None and "data folder of Chrome" in said


def test_the_data_folder_of_chrome_is_compared_without_the_case(tmp_path: Path) -> None:
    chrome = Path("C:/Users/you/AppData/Local/Google/Chrome")
    inside = tmp_path / "x"
    inside.mkdir()

    said = refusal(
        inside,
        Look(chrome=chrome, finals={inside: Path("c:/users/YOU/appdata/local/google/chrome/x")}),
    )

    assert said is not None and "data folder of Chrome" in said


def test_a_junction_above_the_folder_is_looked_through(tmp_path: Path) -> None:
    """The final path, not the one written: a folder whose parent is a junction into Chrome's."""
    chrome = tmp_path / "Google" / "Chrome"
    written = tmp_path / "elsewhere" / "ela"
    written.mkdir(parents=True)

    said = refusal(written, Look(chrome=chrome, finals={written: chrome / "ela"}))

    assert said is not None and "data folder of Chrome" in said


def test_under_onedrive_is_refused(profile: Path) -> None:
    said = refusal(profile, Look(clouds=(profile.parent,)))

    assert said is not None and "OneDrive" in said


def test_onedrive_is_read_in_its_three_names_and_any_spelling() -> None:
    environment = {
        "OneDrive": "C:/Users/you/OneDrive",
        "ONEDRIVECOMMERCIAL": "C:/Users/you/OneDrive - Work",
        "onedriveconsumer": "C:/Users/you/OneDrive - Home",
        "OneDriveElse": "C:/nothing",
        "PATH": "C:/Windows",
    }

    assert set(onedrive_roots(environment)) == {
        Path("C:/Users/you/OneDrive"),
        Path("C:/Users/you/OneDrive - Work"),
        Path("C:/Users/you/OneDrive - Home"),
    }


def test_a_junction_is_refused(profile: Path) -> None:
    assert refusal(profile, Look(junctions={profile})) == "it is a junction or a link"


def test_a_junction_for_default_is_refused(profile: Path) -> None:
    default = profile / "Default"
    default.mkdir()

    said = refusal(profile, Look(junctions={default}))

    assert said == "`Default`, inside it, is a junction or a link"


@pytest.mark.parametrize("final", [False, True], ids=["written", "final"])
def test_a_volume_of_the_network_is_refused(profile: Path, final: bool) -> None:
    network = Path("//server/share/ela")
    look = Look(remotes={network}, finals={profile: network}) if final else Look(remotes={profile})

    said = refusal(profile, look)

    assert said is not None and "network" in said


def test_the_permissions_are_looked_at_last(profile: Path) -> None:
    said = refusal(profile, Look(sddl=AS_MADE + "(A;OICI;FA;;;WD)"))

    assert said is not None and "permissions" in said
