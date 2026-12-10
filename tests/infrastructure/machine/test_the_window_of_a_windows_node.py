"""The profile of ELA and the window of the login on a Windows node, with the installed Chrome
of the runner (M13.11, S2.3, S2.4; ADR 0079 §3, §6).

On the job of Windows of the CI. **The window** (``window_alone``): launched on ELA's folder, it
holds ``lockfile`` — the Restart Manager names a member of its job —; **the node is refused**
while it holds the folder; **the test closes it**, member by member, and the window ends with
nothing of its job left. **The profile's renderers** are closed in the sandbox, read from their
tokens as for the empty browser (S2.4). The folders of the machine are the user's
(``tests/the_machine_s_folders.py``): inside the suite the home is the test's.
"""

from __future__ import annotations

import asyncio
import ctypes
import os
from pathlib import Path

import pytest

from ela.composition.node import NodeBrowser, the_node_s_browser
from ela.composition.settings import (
    NodeConfig,
    NodeFilesystemSettings,
    NodeProfileSettings,
    NodeSettings,
)
from ela.infrastructure.machine.account import AccountChrome
from ela.infrastructure.machine.holders import LOCKFILE, RestartManager
from ela.ports import PROFILE_PROCESS, PROFILE_WINDOW, ProfileBusy
from ela.providers.anthropic import AnthropicSettings
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.routing import RoutingSettings
from ela.testing.fakes import FakeStop
from ela.tools.settings import VoiceSettings
from tests import machines
from tests.infrastructure.machine.test_the_browser_of_a_windows_node import (
    UNTRUSTED,
    _running,
    renderers,
    sandboxed,
    server,  # noqa: F401, F811 — the fixture, taken by name
)
from tests.the_machine_s_folders import a_folder_of_the_user, the_user_s_folders, the_user_s_home

pytestmark = machines.needs(machines.WINDOWS, why="the installed Chrome, a Job Object, the RM")

HOLDS_WITHIN = 60.0


def config(directory: Path) -> NodeConfig:
    return NodeConfig(
        node=NodeSettings(node_state_dir=directory, node_browser=True),
        anthropic=AnthropicSettings(),
        routing=RoutingSettings(),
        voice=VoiceSettings(),
        elevenlabs=ElevenLabsSettings(),
        filesystem=NodeFilesystemSettings(fs_root=None),
        profile=NodeProfileSettings(browser_profile_dir=directory / "ela-profile"),
    )


async def started(directory: Path) -> NodeBrowser:
    """The node's browser on ``directory``, **with ELA's folder as a PC of a normal user has it**
    (answer 321): the suite runs elevated on the runner, and the folder the node would make there
    belongs to the administrators — refused, rightly."""
    profile = directory / "ela-profile"
    if not profile.exists():
        a_folder_of_the_user(profile)
    found = await the_node_s_browser(
        config(directory),
        said=lambda _: None,
        system="Windows",
        environment=dict(os.environ),
        folders=the_user_s_folders,
    )
    assert found.accounts is not None, found.said
    return found


async def held_by_the_window(profile: Path) -> tuple[tuple[int, str], ...]:
    """Who holds ``lockfile`` of ``profile``, once somebody does — within :data:`HOLDS_WITHIN`."""
    deadline = asyncio.get_running_loop().time() + HOLDS_WITHIN
    while asyncio.get_running_loop().time() < deadline:
        held = await asyncio.to_thread(RestartManager().holders, profile / LOCKFILE)
        if held:
            return held
        await asyncio.sleep(0.25)
    raise AssertionError("the window did not hold the folder")


def terminated(pid: int) -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    handle = kernel32.OpenProcess(0x0001, False, pid)
    if handle:
        kernel32.TerminateProcess(ctypes.c_void_p(handle), 1)
        kernel32.CloseHandle(ctypes.c_void_p(handle))


async def test_the_window_holds_ela_s_folder_refuses_the_node_and_ends_when_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    the_user_s_home(monkeypatch)
    found = await started(tmp_path)
    accounts = found.accounts
    assert isinstance(accounts, AccountChrome)
    profile = tmp_path / "ela-profile"
    window = asyncio.create_task(accounts.window_alone(None, found.window_environment))
    try:
        held = await held_by_the_window(profile)
        assert {name.lower() for _, name in held} & {"google chrome", "chrome.exe"}, held

        # The node, another adapter on the same folder: refused while the window holds it — by
        # the lock while the window starts, by the Restart Manager once it holds ``lockfile``.
        node = await started(tmp_path)
        node_accounts = node.accounts
        assert isinstance(node_accounts, AccountChrome)
        with pytest.raises(ProfileBusy) as busy:
            await node_accounts._free()
        assert busy.value.by in {PROFILE_PROCESS, PROFILE_WINDOW}

        for pid, _ in held:
            await asyncio.to_thread(terminated, pid)
        await asyncio.wait_for(window, HOLDS_WITHIN)
    finally:
        if not window.done():
            window.cancel()
            await asyncio.gather(window, return_exceptions=True)
        await found.closed()

    assert await asyncio.to_thread(RestartManager().holders, profile / LOCKFILE) == ()
    kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    assert not any(_running(kernel32, pid) for pid, _ in held)


async def test_the_renderers_of_the_profile_are_closed_in_the_sandbox(
    tmp_path: Path,
    server: str,  # noqa: F811 — the fixture imported above
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S2.4: the browser of the profile, headless on ELA's folder, with every renderer of its job
    ``Untrusted`` and restricted — as the empty browser's (S1.12)."""
    the_user_s_home(monkeypatch)
    found = await started(tmp_path)
    accounts = found.accounts
    assert isinstance(accounts, AccountChrome)
    try:
        opened = await accounts.open(f"{server}/", lambda a: a.startswith(server), FakeStop(), "p")
        (job,) = accounts._jobs.values()
        pids = {member.pid for member in await asyncio.to_thread(job.members)}
        found_renderers = await asyncio.to_thread(renderers, pids)
        assert found_renderers, "no renderer in the job"
        for pid in found_renderers:
            assert await asyncio.to_thread(sandboxed, pid) == (UNTRUSTED, True), pid
        await accounts.close(opened.page)
    finally:
        await found.closed()
