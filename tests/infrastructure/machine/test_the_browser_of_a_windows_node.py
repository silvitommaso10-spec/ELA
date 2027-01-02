"""The browser of a Windows node with the installed Chrome of the runner (M13.11, ADR 0075 §4, §8;
S1.6 and S1.12).

On the job of Windows of the CI (answer 277: the Chrome of the image, its absence red): the node's
browser, as :func:`~ela.composition.node.the_node_s_browser` builds it, opens a page of a server of
this test on ``127.0.0.1``; **every process of its tree is in the job**; **every renderer is closed
in the sandbox** — integrity ``Untrusted`` and a restricted token, read from the system as the
measure read them (E2, E7) —; a healthy close leaves the job empty; and **a kill leaves nothing**,
named from the members.
"""

from __future__ import annotations

import asyncio
import ctypes
import http.server
import json
import subprocess
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from ela.composition.node import the_node_s_browser
from ela.composition.settings import NodeConfig, NodeFilesystemSettings, NodeSettings
from ela.infrastructure.machine.chrome import installed_chrome
from ela.providers.anthropic import AnthropicSettings
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.routing import RoutingSettings
from ela.testing.fakes import FakeStop
from ela.tools.settings import VoiceSettings
from tests import machines
from tests.awaited import WITH_A_BROWSER
from tests.the_machine_s_folders import the_user_s_folders, the_user_s_home

pytestmark = machines.needs(machines.WINDOWS, why="the installed Chrome and a Job Object")

PAGE = b"<html><head><title>ELA prova</title></head><body><h1>una pagina</h1></body></html>"
UNTRUSTED = 0x0000


class _Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 — the name http.server calls
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return None


@pytest.fixture
def server() -> Iterator[str]:
    serving = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Page)
    thread = threading.Thread(target=serving.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{serving.server_address[1]}"
    finally:
        serving.shutdown()


def config(directory: Path) -> NodeConfig:
    return NodeConfig(
        node=NodeSettings(node_state_dir=directory, node_browser=True),
        anthropic=AnthropicSettings(),
        routing=RoutingSettings(),
        voice=VoiceSettings(),
        elevenlabs=ElevenLabsSettings(),
        filesystem=NodeFilesystemSettings(fs_root=None),
    )


def renderers(pids: set[int]) -> set[int]:
    """The members of ``pids`` that are renderers, by their command line — read by the test, of
    its own processes."""
    script = (
        "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
        'ForEach-Object { [Console]::Out.WriteLine("$($_.ProcessId)`t$($_.CommandLine)") }'
    )
    said = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        timeout=WITH_A_BROWSER,
        check=True,
    ).stdout
    found: set[int] = set()
    for line in said.splitlines():
        pid, _, command = line.partition("\t")
        if pid.isdigit() and int(pid) in pids and "--type=renderer" in command:
            found.add(int(pid))
    return found


def sandboxed(pid: int) -> tuple[int, bool]:
    """The integrity of the token of ``pid`` and whether it is restricted."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    process = kernel32.OpenProcess(0x1000, False, pid)
    token = ctypes.c_void_p()
    advapi32.OpenProcessToken(ctypes.c_void_p(process), 0x0008, ctypes.byref(token))
    try:
        size = ctypes.c_ulong()
        advapi32.GetTokenInformation(token, 25, None, 0, ctypes.byref(size))
        buffer = ctypes.create_string_buffer(size.value)
        advapi32.GetTokenInformation(token, 25, buffer, size, ctypes.byref(size))
        sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
        advapi32.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
        advapi32.GetSidSubAuthority.restype = ctypes.POINTER(ctypes.c_ulong)
        count = advapi32.GetSidSubAuthorityCount(ctypes.c_void_p(sid))[0]
        level = advapi32.GetSidSubAuthority(ctypes.c_void_p(sid), count - 1)[0]
        return int(level), bool(advapi32.IsTokenRestricted(token))
    finally:
        kernel32.CloseHandle(token)
        kernel32.CloseHandle(ctypes.c_void_p(process))


async def test_the_installed_chrome_reads_a_page_in_its_job_with_every_renderer_sandboxed(
    tmp_path: Path, server: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    the_user_s_home(monkeypatch)
    said: list[str] = []
    found = await the_node_s_browser(
        config(tmp_path),
        said=said.append,
        system="Windows",
        environment={},
        chrome=lambda: installed_chrome(folders=the_user_s_folders),
    )
    assert found.browser is not None, found.said
    browser = found.browser
    browser._limit = WITH_A_BROWSER  # the node gives ELA's: a healthy closing takes what it takes
    try:
        opened = await browser.open(
            f"{server}/", lambda address: address.startswith(server), FakeStop(), "una-prova"
        )
        assert await browser.title(opened.page) == "ELA prova"
        (job,) = browser._jobs.values()
        members = await asyncio.to_thread(job.members)
        names = {member.name.lower() for member in members}
        assert {"node.exe", "chrome.exe"} <= names, names
        pids = {member.pid for member in members}
        found_renderers = await asyncio.to_thread(renderers, pids)
        assert found_renderers, "no renderer in the job"
        for pid in found_renderers:
            assert await asyncio.to_thread(sandboxed, pid) == (UNTRUSTED, True), pid

        await browser.close(opened.page)

        assert browser._jobs == {}, "the job of a healthy closing is closed once its driver ended"
        assert await browser.killed_under("una-prova") == ()
    finally:
        await found.closed()


async def test_a_kill_of_the_installed_chrome_leaves_nothing_and_names_the_members(
    tmp_path: Path, server: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    the_user_s_home(monkeypatch)
    found = await the_node_s_browser(
        config(tmp_path),
        said=lambda _: None,
        system="Windows",
        environment={},
        chrome=lambda: installed_chrome(folders=the_user_s_folders),
    )
    assert found.browser is not None, found.said
    browser = found.browser
    try:
        await browser.open(f"{server}/", lambda address: address.startswith(server), FakeStop())
        (job,) = browser._jobs.values()
        pids = {member.pid for member in await asyncio.to_thread(job.members)}

        killed = await browser._kill()

        assert "chrome.exe" in {name.lower() for name in killed}, killed
        assert browser._jobs == {}
        kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        alive = {pid for pid in pids if _running(kernel32, pid)}
        assert not alive, json.dumps(sorted(alive))
    finally:
        await found.closed()


def _running(kernel32: object, pid: int) -> bool:
    handle = kernel32.OpenProcess(0x1000, False, pid)  # type: ignore[attr-defined]
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))  # type: ignore[attr-defined]
        return code.value == 259
    finally:
        kernel32.CloseHandle(handle)  # type: ignore[attr-defined]
