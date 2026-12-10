"""**An instrument, not a defence** (M13.11, answer 321 of the review): why the installed Chrome of
the runner closes at once when it is launched in the node's job (``TargetClosedError``, the giro
48644119856, the two tests of ``test_the_browser_of_a_windows_node.py``).

It reads, and it never fails: every reading that raises is written as such, and the step that runs
it never makes the job red. **It goes when the cause is found.**

* **The process**: elevated or not, in a job or not, its session, its window station and desktop —
  and whether the station is the visible one —, its integrity level, and the variables the fence of
  the suite moves.
* **The Chrome of the runner, launched through Playwright's driver** in the modes of answer 321:
  (a) with the sandbox, outside a job of ours; (b) with the sandbox, in a job of the node's — the
  driver put there before the launch, as the product does —; (c) without the sandbox, in the job;
  and (d), to have one giro be enough, (b) with the runner's whole environment instead of the closed
  one. For each: the outcome, the exception, and **the driver's own log** (``DEBUG=pw:browser``, on
  the driver's stderr), which carries Chrome's stderr and its exit code.

Outside the suite: ``uv run python -I tests/chrome_launches.py``. Inside:
``tests/chrome_launches_probe.py``.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import sys
import tempfile
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

MODES: dict[str, tuple[bool, bool, bool]] = {
    "a — with the sandbox, outside a job of ours": (True, False, False),
    "b — with the sandbox, in the node's job": (True, True, False),
    "c — without the sandbox, in the node's job": (False, True, False),
    "d — with the sandbox, in the node's job, the runner's whole environment": (True, True, True),
}
"""Each mode: the sandbox, the job, the whole environment."""
SECONDS = 30.0
VARIABLES = (
    "USERPROFILE",
    "HOME",
    "TEMP",
    "TMP",
    "SYSTEMROOT",
    "LOCALAPPDATA",
    "APPDATA",
    "HOMEDRIVE",
    "HOMEPATH",
)


def _safely(where: str, read: Callable[[], str]) -> str:
    try:
        return f"{where}: {read()}"
    except Exception as error:  # noqa: BLE001 — an instrument says what it could not read
        return f"{where}: the reading raised {type(error).__name__}: {error}"


def process_facts(where: str) -> list[str]:
    """What this process is, on Windows, read with ``ctypes``."""
    import ctypes
    from ctypes import wintypes

    k32: Any = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    u32: Any = ctypes.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
    a32: Any = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
    handle, dword, boolean = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
    for library, name, restype, argtypes in (
        (k32, "GetCurrentProcess", handle, []),
        (k32, "GetCurrentProcessId", dword, []),
        (k32, "GetCurrentThreadId", dword, []),
        (k32, "IsProcessInJob", boolean, [handle, handle, ctypes.POINTER(boolean)]),
        (k32, "ProcessIdToSessionId", boolean, [dword, ctypes.POINTER(dword)]),
        (k32, "CloseHandle", boolean, [handle]),
        (k32, "LocalFree", ctypes.c_void_p, [ctypes.c_void_p]),
        (u32, "GetProcessWindowStation", handle, []),
        (u32, "GetThreadDesktop", handle, [dword]),
        (
            u32,
            "GetUserObjectInformationW",
            boolean,
            [handle, ctypes.c_int, ctypes.c_void_p, dword, ctypes.POINTER(dword)],
        ),
        (a32, "OpenProcessToken", boolean, [handle, dword, ctypes.POINTER(handle)]),
        (
            a32,
            "GetTokenInformation",
            boolean,
            [handle, ctypes.c_int, ctypes.c_void_p, dword, ctypes.POINTER(dword)],
        ),
        (
            a32,
            "ConvertSidToStringSidW",
            boolean,
            [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)],
        ),
    ):
        function = getattr(library, name)
        function.restype = restype
        function.argtypes = argtypes

    def elevated() -> str:
        from ela.infrastructure.machine.profile_folder import SystemLook

        return str(SystemLook().elevated())

    def in_a_job() -> str:
        answer = boolean()
        if not k32.IsProcessInJob(k32.GetCurrentProcess(), None, ctypes.byref(answer)):
            raise OSError(ctypes.get_last_error(), "IsProcessInJob")  # type: ignore[attr-defined]
        return str(bool(answer.value))

    def session() -> str:
        found = dword()
        if not k32.ProcessIdToSessionId(k32.GetCurrentProcessId(), ctypes.byref(found)):
            raise OSError(ctypes.get_last_error(), "ProcessIdToSessionId")  # type: ignore[attr-defined]
        return str(found.value)

    def named(thing: Any) -> str:
        buffer = ctypes.create_unicode_buffer(256)
        needed = dword()
        if not u32.GetUserObjectInformationW(
            thing, 2, buffer, ctypes.sizeof(buffer), ctypes.byref(needed)
        ):
            raise OSError(ctypes.get_last_error(), "GetUserObjectInformationW")  # type: ignore[attr-defined]
        return str(buffer.value)

    def station() -> str:
        winsta = u32.GetProcessWindowStation()
        flags = ctypes.create_string_buffer(12)
        needed = dword()
        visible = "unread"
        if u32.GetUserObjectInformationW(winsta, 1, flags, 12, ctypes.byref(needed)):
            visible = str(bool(int.from_bytes(flags.raw[8:12], "little") & 1))
        return f"{named(winsta)} (visible, WSF_VISIBLE: {visible})"

    def desktop() -> str:
        return named(u32.GetThreadDesktop(k32.GetCurrentThreadId()))

    def integrity() -> str:
        token = handle()
        if not a32.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
            raise OSError(ctypes.get_last_error(), "OpenProcessToken")  # type: ignore[attr-defined]
        try:
            needed = dword()
            a32.GetTokenInformation(token, 25, None, 0, ctypes.byref(needed))
            buffer = ctypes.create_string_buffer(max(needed.value, 64))
            if not a32.GetTokenInformation(token, 25, buffer, len(buffer), ctypes.byref(needed)):
                raise OSError(ctypes.get_last_error(), "GetTokenInformation")  # type: ignore[attr-defined]
            sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
            text = wintypes.LPWSTR()
            if not a32.ConvertSidToStringSidW(sid, ctypes.byref(text)):
                raise OSError(ctypes.get_last_error(), "ConvertSidToStringSidW")  # type: ignore[attr-defined]
            try:
                return str(text.value)
            finally:
                k32.LocalFree(ctypes.cast(text, ctypes.c_void_p))
        finally:
            k32.CloseHandle(token)

    said = [
        f"{where} pid={os.getpid()} executable={sys.executable}",
        _safely(f"{where} elevated (TokenElevation)", elevated),
        _safely(f"{where} in a job (IsProcessInJob)", in_a_job),
        _safely(f"{where} session", session),
        _safely(f"{where} window station", station),
        _safely(f"{where} desktop", desktop),
        _safely(f"{where} integrity (S-1-16-12288 high, 8192 medium)", integrity),
    ]
    said.extend(f"{where} {name}={os.environ.get(name, '(not set)')}" for name in VARIABLES)
    said.append(f"{where} PATH has {len(os.environ.get('PATH', ''))} characters")
    return said


def installed_chrome() -> Path:
    """The installed Chrome, found as the product finds it — the folder of the programs asked of
    the system, the local data from ``LOCALAPPDATA``, which the fence of the suite does not move."""
    from ela.infrastructure.machine.chrome import (
        PROGRAM_FILES,
        WindowsFolders,
        _known_folder,
    )
    from ela.infrastructure.machine.chrome import installed_chrome as found

    def the_runner_s() -> WindowsFolders:
        return WindowsFolders(
            programs=_known_folder(PROGRAM_FILES),
            local=Path(os.environ["LOCALAPPDATA"]),
            thirty_two_bits=sys.maxsize <= 2**32,
        )

    chrome = found(the_runner_s)
    path = getattr(chrome, "path", None)
    if path is None:
        raise RuntimeError(f"no installed Chrome: {chrome}")
    return Path(path)


async def launched(mode: str, chrome: Path) -> list[str]:
    """One launch in ``mode``, through the driver: what it gave, every exception written whole."""
    from playwright.async_api import async_playwright

    from ela.infrastructure.machine.browser import _a_job_for, _process_of

    sandbox, jobbed, whole = MODES[mode]
    said = [f"--- {mode}: {chrome}"]
    closed = {
        "PATH": "",
        "HOME": str(Path.home()),
        "TMPDIR": tempfile.gettempdir(),
        "LANG": "C.UTF-8",
    }
    before = os.environ.get("DEBUG")
    os.environ["DEBUG"] = "pw:browser*"
    manager = async_playwright()
    job = None
    try:
        playwright = await manager.start()
        try:
            if jobbed:
                driver = _process_of(manager)
                if driver is None:
                    said.append("the driver's process cannot be read: no job")
                else:
                    job = _a_job_for(driver.pid)
                    said.append(f"the driver, pid {driver.pid}, in a job of its own")
            options: dict[str, Any] = {
                "executable_path": str(chrome),
                "headless": True,
                "chromium_sandbox": sandbox,
                "timeout": SECONDS * 1000,
                "handle_sigint": False,
                "handle_sigterm": False,
                "handle_sighup": False,
            }
            if not whole:
                options["env"] = closed
            try:
                async with asyncio.timeout(SECONDS * 2):
                    browser = await playwright.chromium.launch(**options)
                    said.append(f"launched: version {browser.version}")
                    context = await browser.new_context()
                    page = await context.new_page()
                    await page.goto("data:text/html,<p>ELA</p>")
                    said.append(f"a page: {await page.inner_text('p')!r}")
                    if job is not None:
                        said.append(f"members of the job: {[m.name for m in job.members()]}")
                    await browser.close()
                    said.append("closed")
            except BaseException as error:  # noqa: BLE001 — written whole, never raised
                said.append(f"RAISED {type(error).__name__}:")
                said.extend(
                    "    " + line
                    for line in "".join(traceback.format_exception_only(error)).splitlines()
                )
        finally:
            with contextlib.suppress(Exception):
                await playwright.stop()
    except BaseException as error:  # noqa: BLE001
        said.append(f"the driver: RAISED {type(error).__name__}: {error}")
    finally:
        if job is not None:
            with contextlib.suppress(Exception):
                job.close()
        if before is None:
            os.environ.pop("DEBUG", None)
        else:
            os.environ["DEBUG"] = before
    return said


async def every_launch() -> list[str]:
    try:
        chrome = installed_chrome()
    except Exception as error:  # noqa: BLE001
        return [f"the installed Chrome could not be found: {type(error).__name__}: {error}"]
    said: list[str] = []
    for mode in MODES:
        said.extend(await launched(mode, chrome))
    return said


def readings(where: str) -> list[str]:
    """The facts of the process and the four launches, each in its turn — in a thread with a loop
    of its own, so it can be asked where a loop already runs."""
    said = process_facts(where)
    found: list[str] = []

    def run() -> None:
        try:
            found.extend(asyncio.run(every_launch()))
        except BaseException as error:  # noqa: BLE001
            found.append(f"the launches raised {type(error).__name__}: {error}")

    import threading

    thread = threading.Thread(target=run)
    thread.start()
    thread.join()
    said.extend(f"{where} {line}" for line in found)
    return said


if __name__ == "__main__":
    for line in readings("[outside the suite]"):
        print(line, flush=True)
