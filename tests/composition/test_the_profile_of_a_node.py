"""The profile of ELA on a node, as its start-up finds it (M13.11, S2, 2 and 8; ADR 0079 §4).

With the line of the browser, the line of the profile and the installed Chrome found — on Windows
only —, the node builds the browser of its profile, in the closed environment and with the stop of
the empty browser, and the two «with your accounts» with their verifiers; without the line, or
elsewhere, none, and the line of ``ela node run`` says why. **Named, never being it**: the system
and the finder of Chrome are the seams, so a Mac proves the branch of Windows (ADR 0031 §3).
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from ela.composition.node import NodeBrowser, build_node, the_node_s_browser
from ela.composition.settings import (
    THE_PROFILE,
    NodeConfig,
    NodeFilesystemSettings,
    NodeProfileSettings,
    NodeSettings,
)
from ela.infrastructure.machine.account import AccountChrome
from ela.infrastructure.machine.chrome import InstalledChrome, NoInstalledChrome
from ela.permissions import BROWSER_ACT, BROWSER_ACT_AS_YOU, BROWSER_READ, BROWSER_READ_AS_YOU
from ela.providers.anthropic import AnthropicSettings
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.routing import RoutingSettings
from ela.testing.fakes import FakeSpeech
from ela.tools.settings import VoiceSettings
from tests.infrastructure.machine.test_profile_folder import Look

CHROME = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")


def config(directory: Path, profile: Path | None) -> NodeConfig:
    return NodeConfig(
        node=NodeSettings(node_state_dir=directory, node_browser=True),
        anthropic=AnthropicSettings(),
        routing=RoutingSettings(),
        voice=VoiceSettings(),
        elevenlabs=ElevenLabsSettings(),
        filesystem=NodeFilesystemSettings(fs_root=None),
        profile=NodeProfileSettings(browser_profile_dir=profile),
    )


async def _there(_: Any) -> bool:
    return True


async def found(
    tmp_path: Path, *, system: str, profile: Path | None, look: Look | None = None
) -> NodeBrowser:
    return await the_node_s_browser(
        config(tmp_path, profile),
        said=lambda _: None,
        system=system,
        environment={},
        chrome=lambda: InstalledChrome(CHROME, "158.0.8127.108"),
        installed=_there,
        look=Look() if look is None else look,
    )


async def test_on_windows_with_the_line_the_profile_is_built_on_the_installed_chrome(
    tmp_path: Path,
) -> None:
    profile = tmp_path / "ela-profile"

    browser = await found(tmp_path, system="Windows", profile=profile)

    assert isinstance(browser.accounts, AccountChrome)
    # ***Rewritten openly on 2026-12-11*** (rule 13 of the review, answer 333): the line says
    # what the folder holds too — here a folder not there yet (the duty 6 of the adversary of S2).
    assert browser.said.endswith(
        f"The profile of ELA: {profile}, not there yet: nothing linked, no password saved."
    )
    launched = browser.accounts._launch()
    assert launched["executable_path"] == str(CHROME) and "channel" not in launched
    assert launched["env"] == browser.browser._launch()["env"]  # type: ignore[union-attr]
    assert browser.adapter_of(BROWSER_READ_AS_YOU) is browser.accounts
    assert browser.adapter_of(BROWSER_ACT_AS_YOU) is browser.accounts
    assert browser.adapter_of(BROWSER_READ) is browser.browser


def linked_with_two_passwords(profile: Path) -> None:
    """A profile whose preferences name an account and whose manager holds two rows — made by the
    test, nothing of anybody's."""
    (profile / "Default").mkdir(parents=True)
    (profile / "Default" / "Preferences").write_text(
        json.dumps({"account_info": [{"account_id": "x"}]}), encoding="utf-8"
    )
    with contextlib.closing(sqlite3.connect(profile / "Default" / "Login Data")) as database:
        database.execute("create table logins (id integer)")
        database.executemany("insert into logins values (?)", [(1,), (2,)])
        database.commit()


async def test_the_start_up_says_what_the_profile_of_the_pc_holds(tmp_path: Path) -> None:
    """**The duty 6 of the adversary of S2** (the 269 (d), «three safeguards of the profile»;
    rule 13 of the review, answer 333): ``ela node run`` says of the PC's folder what ``ela browser
    status`` says of the Core's — linked to an account, the passwords saved —, read through the
    adapter and its looks at the folder."""
    profile = tmp_path / "ela-profile"
    linked_with_two_passwords(profile)

    browser = await found(tmp_path, system="Windows", profile=profile)

    assert browser.said.endswith(
        f"The profile of ELA: {profile}. Linked to an account: yes; saved passwords: 2."
    )


async def test_a_folder_not_there_yet_is_said_and_not_made_at_the_start_up(tmp_path: Path) -> None:
    profile = tmp_path / "ela-profile"

    browser = await found(tmp_path, system="Windows", profile=profile)

    assert browser.said.endswith(
        f"The profile of ELA: {profile}, not there yet: nothing linked, no password saved."
    )
    assert not profile.exists()


async def test_what_cannot_be_read_is_said_as_not_read(tmp_path: Path) -> None:
    profile = tmp_path / "ela-profile"
    (profile / "Default" / "Login Data").mkdir(parents=True)

    browser = await found(tmp_path, system="Windows", profile=profile)

    assert browser.said.endswith(
        f"The profile of ELA: {profile}. Linked to an account: no; saved passwords: not read."
    )


async def test_a_folder_the_look_refuses_is_read_by_nobody_and_said_as_not_read(
    tmp_path: Path,
) -> None:
    """A folder of another user: the adapter refuses it, and the start-up reads nothing of it —
    neither the preferences nor the passwords."""
    profile = tmp_path / "ela-profile"
    linked_with_two_passwords(profile)

    browser = await found(
        tmp_path, system="Windows", profile=profile, look=Look(who="S-1-5-21-1-2-3-1001")
    )

    assert browser.said.endswith(
        f"The profile of ELA: {profile}. Linked to an account: not read; saved passwords: not read."
    )


async def test_elsewhere_the_line_builds_no_profile_and_says_why(tmp_path: Path) -> None:
    browser = await found(tmp_path, system="Darwin", profile=tmp_path / "ela-profile")

    assert browser.accounts is None
    assert browser.said.endswith(
        "No tool with your accounts: the profile of ELA on a node is the installed Chrome of a "
        "Windows node."
    )


def _without_chrome() -> NoInstalledChrome:
    return NoInstalledChrome("no Chrome in the folder of the programs")


@pytest.mark.parametrize(
    ("browser_line", "profile_line", "chrome_found"),
    [(False, True, True), (True, True, False), (True, False, True)],
    ids=["without-the-line-of-the-browser", "without-chrome", "without-the-line-of-the-profile"],
)
async def test_without_one_of_the_three_the_node_declares_no_tool_with_your_accounts(
    tmp_path: Path, browser_line: bool, profile_line: bool, chrome_found: bool
) -> None:
    """**Rule 11 of the review** (answer 333): on Windows, the two «as you» need the line of the
    browser, the line of the profile and the installed Chrome found — without any one of them the
    node builds neither, nor their verifiers, and carries no browser of the profile."""
    configured = config(tmp_path, tmp_path / "ela-profile" if profile_line else None)
    configured = configured.model_copy(
        update={"node": configured.node.model_copy(update={"node_browser": browser_line})}
    )
    browser = await the_node_s_browser(
        configured,
        said=lambda _: None,
        system="Windows",
        environment={},
        chrome=(lambda: InstalledChrome(CHROME, "158.0.8127.108"))
        if chrome_found
        else _without_chrome,
        installed=_there,
    )

    world = build_node(
        configured,
        speech=FakeSpeech(),
        speech_online=FakeSpeech(),
        system="Windows",
        browser=browser,
    )

    assert browser.accounts is None
    built = {tool.capability_id for tool in world.tools.tools()}
    verified = {verifier.capability_id for verifier in world.verifiers.verifiers()}
    # The browser without accounts is there only with its line and Chrome: the precondition that
    # tells «no profile» apart from «no browser at all».
    assert (BROWSER_READ in built) is (browser_line and chrome_found)
    assert not {BROWSER_READ_AS_YOU, BROWSER_ACT_AS_YOU} & (built | verified)


async def test_the_node_builds_the_two_with_their_verifiers_and_carries_them(
    tmp_path: Path,
) -> None:
    browser = await found(tmp_path, system="Windows", profile=tmp_path / "ela-profile")

    world = build_node(
        config(tmp_path, tmp_path / "ela-profile"),
        speech=FakeSpeech(),
        speech_online=FakeSpeech(),
        system="Windows",
        browser=browser,
    )

    for capability in (BROWSER_READ, BROWSER_ACT, BROWSER_READ_AS_YOU, BROWSER_ACT_AS_YOU):
        assert world.tools.get(capability) is not None, capability
        assert world.verifiers.get(capability) is not None, capability


async def test_the_close_of_a_node_settles_the_profile_too(tmp_path: Path) -> None:
    browser = await found(tmp_path, system="Windows", profile=tmp_path / "ela-profile")

    assert await browser.closed() == ()
    assert browser.stopping.is_set()
    assert browser.accounts is not None and browser.accounts._stopping is browser.stopping


def test_the_places_of_a_node_hold_its_profile_and_the_data_of_chrome(
    tmp_path: Path, monkeypatch: Any
) -> None:
    local = tmp_path / "AppData" / "Local"
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    profile = tmp_path / "ela-profile"

    own = config(tmp_path, profile).own()

    assert own[THE_PROFILE] == profile.resolve()
    assert own["the data folder of the installed Chrome"] == (local / "Google" / "Chrome").resolve()


def test_without_the_line_and_the_local_data_neither_is_among_the_places(
    tmp_path: Path, monkeypatch: Any
) -> None:
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    own = config(tmp_path, None).own()

    assert THE_PROFILE not in own
    assert "the data folder of the installed Chrome" not in own


async def test_the_environment_of_the_window_is_read_once_at_the_start_up(tmp_path: Path) -> None:
    """300 (b): the closed environment with the empty ``PATH``, and the ten variables of Windows
    with the values the process had at the start-up."""
    environment = {"WINDIR": "C:\\Windows", "USERPROFILE": "C:\\Users\\you", "SECRET": "x"}
    browser = await the_node_s_browser(
        config(tmp_path, tmp_path / "ela-profile"),
        said=lambda _: None,
        system="Windows",
        environment=environment,
        chrome=lambda: InstalledChrome(CHROME, "158.0.8127.108"),
        installed=_there,
    )
    environment["WINDIR"] = "changed later"

    given = dict(browser.window_environment)

    assert given["PATH"] == "" and given["WINDIR"] == "C:\\Windows"
    assert given["USERPROFILE"] == "C:\\Users\\you" and "SECRET" not in given


async def test_the_finder_of_the_system_receives_the_reader_of_the_folders(tmp_path: Path) -> None:
    """Answer 308 (6): with no finder named, the start-up asks the system's finder, **with the
    reader of the folders it was given** — here one of the test's, where the programs hold no
    Chrome: no browser, and the line says why."""
    from ela.infrastructure.machine.chrome import WindowsFolders

    programs = tmp_path / "Program Files"
    programs.mkdir()

    browser = await the_node_s_browser(
        config(tmp_path, None),
        said=lambda _: None,
        system="Windows",
        environment={},
        folders=lambda: WindowsFolders(programs=programs, local=tmp_path, thirty_two_bits=False),
    )

    assert browser.browser is None
    assert browser.said.startswith("No browser on this node:")
