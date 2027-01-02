"""The profile of ELA and the window of the login on a Windows node, with the installed Chrome
of the runner (M13.11, S2.3, S2.4; ADR 0079 §3, §6).

On the job of Windows of the CI. **The window** (``window_alone``): launched on ELA's folder, it
holds ``lockfile`` — the Restart Manager names a member of its job —; **the node is refused**
while it holds the folder; **the test closes it**, member by member, and the window ends with
nothing of its job left. **The profile's renderers** are closed in the sandbox, read from their
tokens as for the empty browser (S2.4). The folders of the machine are the user's
(``tests/the_machine_s_folders.py``): inside the suite the home is the test's.

***Since 2026-12-11*** (answer 328 of the review): **the test acts only on what it verified**.
It terminated whoever the Restart Manager named, and in the giro 48697107648 the worker of pytest
ended during it, with no line of the faulthandler. Now a holder outside the window's job is red,
said, and left alone; a member is terminated only verified on its own handle — the image and the
birth read again on the handle that terminates it, equal to the job's reading (the 230, for a
test). In the giro 48761239757 the red said who: **the worker itself**, named beside Chrome while
the test and the window's wait asked at the same time — the cause, repaired in the product with
one question at a time (``ASKING``, ``holders.py``).
"""

from __future__ import annotations

import asyncio
import ctypes
import ntpath
import os
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ela.composition.node import NodeBrowser, the_node_s_browser
from ela.composition.settings import (
    NodeConfig,
    NodeFilesystemSettings,
    NodeProfileSettings,
    NodeSettings,
)
from ela.infrastructure.machine import account as the_account
from ela.infrastructure.machine.account import AccountChrome
from ela.infrastructure.machine.holders import LOCKFILE, FolderLock, RestartManager
from ela.infrastructure.machine.job import CREATE_SUSPENDED, JobMember, WindowsJob, resumed
from ela.ports import PROFILE_PROCESS, PROFILE_WINDOW, ProfileBusy
from ela.providers.anthropic import AnthropicSettings
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.routing import RoutingSettings
from ela.testing.fakes import FakeStop
from ela.tools.settings import VoiceSettings
from tests import machines
from tests.awaited import WITH_A_BROWSER
from tests.infrastructure.machine.test_the_browser_of_a_windows_node import (
    UNTRUSTED,
    _running,
    renderers,
    sandboxed,
    server,  # noqa: F401, F811 — the fixture, taken by name
)
from tests.the_machine_s_folders import a_folder_of_the_user, the_user_s_folders, the_user_s_home

pytestmark = machines.needs(machines.WINDOWS, why="the installed Chrome, a Job Object, the RM")

PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PING = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "PING.EXE"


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
    """Who holds ``lockfile`` of ``profile``, once somebody does — within ``WITH_A_BROWSER``."""
    deadline = asyncio.get_running_loop().time() + WITH_A_BROWSER
    while asyncio.get_running_loop().time() < deadline:
        held = await asyncio.to_thread(RestartManager().holders, profile / LOCKFILE)
        if held:
            return held
        await asyncio.sleep(0.25)
    raise AssertionError("the window did not hold the folder")


async def let_go_by_the_window(profile: Path) -> None:
    """Until **the window's own wait has seen it hold** the folder — it lets go of ELA's lock only
    then (``window_alone``) —, within ``WITH_A_BROWSER``. In the giro 48782751318 the test saw the
    holder first and terminated Chrome while the window was still waiting: the window said «ended at
    once (code 1)», the code of the test's ``TerminateProcess``. The test acts after the window's
    wait, never in the middle of it."""
    deadline = asyncio.get_running_loop().time() + WITH_A_BROWSER
    while asyncio.get_running_loop().time() < deadline:
        lock = FolderLock(profile)
        if await asyncio.to_thread(lock.take):
            lock.release()
            return
        await asyncio.sleep(0.25)
    raise AssertionError("the window did not let go of ELA's lock")


def the_window_s_jobs(monkeypatch: pytest.MonkeyPatch) -> list[WindowsJob]:
    """The jobs the window is put in, as the adapter makes them: the processes the test may act
    on are their members, and no other."""
    jobs: list[WindowsJob] = []
    made = the_account._a_job_for

    def recorded(pid: int) -> WindowsJob:
        job = made(pid)
        jobs.append(job)
        return job

    monkeypatch.setattr(the_account, "_a_job_for", recorded)
    return jobs


def outside(
    held: tuple[tuple[int, str], ...], members: tuple[JobMember, ...]
) -> tuple[tuple[int, str], ...]:
    """The holders the Restart Manager names that are not members of the window's job."""
    pids = {member.pid for member in members}
    return tuple(one for one in held if one[0] not in pids)


def terminated_as_a_member(pid: int, members: tuple[JobMember, ...]) -> bool:
    """**The 230, for a test** (answer 328 of the review): ``pid`` is terminated only as a member
    of the window's job, **verified on the handle** — the name of the image and the birth read
    again on the very handle that terminates it, equal to the job's reading. Whether it was."""
    from ctypes import wintypes as w

    wanted = next((member for member in members if member.pid == pid), None)
    if wanted is None:
        return False
    k32: Any = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    for name, restype, argtypes in (
        ("OpenProcess", w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]),
        ("GetProcessTimes", w.BOOL, [w.HANDLE, *[ctypes.POINTER(w.FILETIME)] * 4]),
        (
            "QueryFullProcessImageNameW",
            w.BOOL,
            [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)],
        ),
        ("TerminateProcess", w.BOOL, [w.HANDLE, w.UINT]),
        ("CloseHandle", w.BOOL, [w.HANDLE]),
    ):
        function = getattr(k32, name)
        function.restype = restype
        function.argtypes = argtypes
    handle = k32.OpenProcess(PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        times = [w.FILETIME() for _ in range(4)]
        if not k32.GetProcessTimes(handle, *[ctypes.byref(one) for one in times]):
            return False
        size = w.DWORD(32768)
        image = ctypes.create_unicode_buffer(size.value)
        if not k32.QueryFullProcessImageNameW(handle, 0, image, ctypes.byref(size)):
            return False
        birth = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
        if (ntpath.basename(image.value), birth) != (wanted.name, wanted.birth):
            return False
        return bool(k32.TerminateProcess(handle, 1))
    finally:
        k32.CloseHandle(handle)


async def test_the_window_holds_ela_s_folder_refuses_the_node_and_ends_when_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    the_user_s_home(monkeypatch)
    jobs = the_window_s_jobs(monkeypatch)
    found = await started(tmp_path)
    accounts = found.accounts
    assert isinstance(accounts, AccountChrome)
    profile = tmp_path / "ela-profile"
    window = asyncio.create_task(accounts.window_alone(None, found.window_environment))
    try:
        held = await held_by_the_window(profile)
        (job,) = jobs
        members = await asyncio.to_thread(job.members)
        # **Never whoever the Restart Manager names** (answer 328): a holder outside the window's
        # job is red, said, and left alone.
        assert not outside(held, members), (
            f"the Restart Manager names, outside the window's job, {outside(held, members)}; "
            f"this worker is {os.getpid()}, its parent {os.getppid()}; the job: {members}"
        )
        assert {name.lower() for _, name in held} & {"google chrome", "chrome.exe"}, held
        await let_go_by_the_window(profile)

        # The node, another adapter on the same folder: refused while the window holds it — by
        # the lock while the window starts, by the Restart Manager once it holds ``lockfile``.
        node = await started(tmp_path)
        node_accounts = node.accounts
        assert isinstance(node_accounts, AccountChrome)
        with pytest.raises(ProfileBusy) as busy:
            await node_accounts._free()
        assert busy.value.by in {PROFILE_PROCESS, PROFILE_WINDOW}

        for pid, _ in held:
            if window.done():
                break
            members = await asyncio.to_thread(job.members)
            assert await asyncio.to_thread(terminated_as_a_member, pid, members), (pid, members)
        await asyncio.wait_for(window, WITH_A_BROWSER)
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
    accounts._limit = WITH_A_BROWSER  # the node gives ELA's: a healthy closing takes what it takes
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


def test_a_holder_outside_the_window_s_job_is_said() -> None:
    members = (JobMember(10, "chrome.exe", 1),)

    assert outside(((10, "Google Chrome"),), members) == ()
    assert outside(((10, "Google Chrome"), (20, "python.exe")), members) == ((20, "python.exe"),)
    assert outside(((20, "python.exe"),), ()) == ((20, "python.exe"),)


def test_only_a_member_of_the_job_verified_on_its_handle_is_terminated() -> None:
    """The 230, for a test (answer 328): not a member, a member of another birth or of another
    image — left alone; the member as the job read it — terminated."""
    job = WindowsJob()
    started = subprocess.Popen(
        [str(PING), "-n", "30", "127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_SUSPENDED,
    )
    try:
        job.assign(started.pid)
        resumed(started.pid)
        (member,) = job.members()

        assert not terminated_as_a_member(member.pid, ())
        assert not terminated_as_a_member(member.pid, (replace(member, birth=member.birth + 1),))
        assert not terminated_as_a_member(member.pid, (replace(member, name="chrome.exe"),))
        assert started.poll() is None

        assert terminated_as_a_member(member.pid, (member,))
        assert started.wait(WITH_A_BROWSER) == 1
    finally:
        job.terminate()
        started.wait(WITH_A_BROWSER)
        job.close()
