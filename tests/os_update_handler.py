"""**An instrument, not a defence** (M13.11, answer 324 of the review): ``os_update_handler.exe``,
the process of Chrome alive in the node's job after a healthy closing in the giro 48671698434
(``test_the_installed_chrome_reads_a_page_in_its_job_with_every_renderer_sandboxed``).

It reads, and it never fails: every reading that raises is written as such, and the step that runs
it never makes the job red. **It goes when the cause is found.**

Four launches in a row of the runner's installed Chrome, through Playwright's driver as the node
launches it — (A1, A2) outside a job of ours, (B1, B2) with the driver in a job of the node's before
the launch — and, around them, a watcher of the process table every :data:`EVERY` seconds. For each
``os_update_handler.exe`` it sees: when it is born, against the launch and the closing; its parent,
with the parent's command line, and the grandparent; its own command line; whether it is in a job;
and **whether it ends by itself**, when and with which code — waited for up to :data:`WAITED`
seconds after the driver ended, the job of a B launch kept open meanwhile, then closed. In a B
launch, the members of the job once the driver ended: what the adapter would kill. And before and
after the launches, the files of the Platform Experience Helper under Google's folders: the
browser launches the handler while that helper is not installed (the source of Chromium, read and
not measured: ``fonti/chromium-os-update-handler/`` in the workshop).

Outside the suite: ``uv run python -I tests/os_update_handler.py``.

***The second version, 2026-12-11*** (the giro 48687338529): in the first, four launches of a few
seconds each, no handler was born — and in the suite, in the same giro, the test of the installed
Chrome saw one again. The source says the browser starts it from a task of the background,
``BEST_EFFORT``, after its start-up (``chrome_browser_main_win.cc``): **each browser now stays
open** :data:`KEPT_OPEN` **seconds with its page** before it is closed, as the test's does while it
reads the renderers. That is the hypothesis this version measures — not a fact yet.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import sys
import tempfile
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HANDLER = "os_update_handler.exe"
EVERY = 0.1
WAITED = 60.0
SECONDS = 30.0
KEPT_OPEN = 30.0
"""How long each browser stays open with its page before it is closed (the second version)."""
BORN_AFTER = 5.0
"""How long after a closing a handler not seen yet is still waited for."""
LAUNCHES: tuple[tuple[str, bool], ...] = (
    ("A1 — outside a job of ours", False),
    ("A2 — outside a job of ours, again", False),
    ("B1 — the driver in a job of the node's", True),
    ("B2 — the driver in a job of the node's, again", True),
)
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000
TH32CS_SNAPPROCESS = 0x00000002
COMMAND_LINE_CLASS = 60
"""``ProcessCommandLineInformation`` of ``NtQueryInformationProcess``."""
LENGTH_MISMATCH = 0xC0000004
STILL_ACTIVE = 259
EPOCH_OF_FILETIME = 11644473600


def _clock(instant: float) -> str:
    return datetime.fromtimestamp(instant, UTC).strftime("%H:%M:%S.%f")[:-3]


class _System:
    """The calls of Windows this instrument makes, each with its whole signature."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.c = ctypes
        self.w = wintypes
        k32: Any = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        nt: Any = ctypes.WinDLL("ntdll")  # type: ignore[attr-defined]
        handle, dword, boolean = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL

        class Entry(ctypes.Structure):
            _fields_ = (
                ("dwSize", dword),
                ("cntUsage", dword),
                ("th32ProcessID", dword),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", dword),
                ("cntThreads", dword),
                ("th32ParentProcessID", dword),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", dword),
                ("szExeFile", ctypes.c_wchar * 260),
            )

        self.Entry = Entry
        for library, name, restype, argtypes in (
            (k32, "CreateToolhelp32Snapshot", ctypes.c_void_p, [dword, dword]),
            (k32, "Process32FirstW", boolean, [ctypes.c_void_p, ctypes.POINTER(Entry)]),
            (k32, "Process32NextW", boolean, [ctypes.c_void_p, ctypes.POINTER(Entry)]),
            (k32, "OpenProcess", handle, [dword, boolean, dword]),
            (k32, "CloseHandle", boolean, [handle]),
            (
                k32,
                "GetProcessTimes",
                boolean,
                [handle] + [ctypes.POINTER(wintypes.FILETIME)] * 4,
            ),
            (k32, "GetExitCodeProcess", boolean, [handle, ctypes.POINTER(dword)]),
            (k32, "IsProcessInJob", boolean, [handle, handle, ctypes.POINTER(boolean)]),
            (
                k32,
                "QueryFullProcessImageNameW",
                boolean,
                [handle, dword, wintypes.LPWSTR, ctypes.POINTER(dword)],
            ),
            (
                nt,
                "NtQueryInformationProcess",
                ctypes.c_ulong,
                [
                    handle,
                    ctypes.c_int,
                    ctypes.c_void_p,
                    ctypes.c_ulong,
                    ctypes.POINTER(ctypes.c_ulong),
                ],
            ),
        ):
            function = getattr(library, name)
            function.restype = restype
            function.argtypes = argtypes
        self.k32 = k32
        self.nt = nt

    def table(self) -> dict[int, tuple[int, str]]:
        """Every process now: its number, its parent's, the name of its image."""
        c = self.c
        snapshot = self.k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snapshot is None or snapshot == c.c_void_p(-1).value:
            raise OSError(c.get_last_error(), "CreateToolhelp32Snapshot")  # type: ignore[attr-defined]
        found: dict[int, tuple[int, str]] = {}
        try:
            entry = self.Entry()
            entry.dwSize = c.sizeof(self.Entry)
            more = self.k32.Process32FirstW(snapshot, c.byref(entry))
            while more:
                found[int(entry.th32ProcessID)] = (int(entry.th32ParentProcessID), entry.szExeFile)
                more = self.k32.Process32NextW(snapshot, c.byref(entry))
        finally:
            self.k32.CloseHandle(snapshot)
        return found

    def open(self, pid: int) -> Any:
        return self.k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, False, pid)

    def times(self, process: Any) -> tuple[float | None, float | None]:
        """Its birth and, once it ended, its end — as instants of the wall clock."""
        times = [self.w.FILETIME() for _ in range(4)]
        if not self.k32.GetProcessTimes(process, *[self.c.byref(one) for one in times]):
            return None, None

        def instant(one: Any) -> float | None:
            value = (one.dwHighDateTime << 32) | one.dwLowDateTime
            return None if value == 0 else value / 1e7 - EPOCH_OF_FILETIME

        return instant(times[0]), instant(times[1])

    def exit_code(self, process: Any) -> int | None:
        code = self.w.DWORD()
        if not self.k32.GetExitCodeProcess(process, self.c.byref(code)):
            return None
        return None if code.value == STILL_ACTIVE else int(code.value)

    def in_a_job(self, process: Any) -> bool | None:
        answer = self.w.BOOL()
        if not self.k32.IsProcessInJob(process, None, self.c.byref(answer)):
            return None
        return bool(answer.value)

    def image(self, process: Any) -> str:
        size = self.w.DWORD(32768)
        buffer = self.c.create_unicode_buffer(size.value)
        if not self.k32.QueryFullProcessImageNameW(process, 0, buffer, self.c.byref(size)):
            return f"(the image could not be read: {self.c.get_last_error()})"  # type: ignore[attr-defined]
        return buffer.value

    def command_line(self, process: Any) -> str:
        c = self.c
        needed = c.c_ulong(0)
        self.nt.NtQueryInformationProcess(process, COMMAND_LINE_CLASS, None, 0, c.byref(needed))
        if needed.value == 0:
            return "(the command line could not be measured)"
        buffer = c.create_string_buffer(needed.value)
        status = self.nt.NtQueryInformationProcess(
            process, COMMAND_LINE_CLASS, buffer, needed.value, c.byref(needed)
        )
        if status != 0:
            return f"(NtQueryInformationProcess said {status:#x})"

        class Unicode(c.Structure):
            _fields_ = (
                ("Length", c.c_ushort),
                ("MaximumLength", c.c_ushort),
                ("Buffer", c.c_void_p),
            )

        text = Unicode.from_buffer(buffer)
        if not text.Buffer:
            return ""
        return c.wstring_at(text.Buffer, text.Length // 2)

    def close(self, process: Any) -> None:
        self.k32.CloseHandle(process)


@dataclass
class Seen:
    """One ``os_update_handler.exe``, as the watcher saw it."""

    pid: int
    parent: int
    seen: float
    handle: Any = None
    born: float | None = None
    ended: float | None = None
    code: int | None = None
    gone_seen: float | None = None
    facts: list[str] = field(default_factory=list)


class Watcher:
    """The process table every :data:`EVERY` seconds, in a thread of its own."""

    def __init__(self, system: _System) -> None:
        self._system = system
        self.seen: dict[int, Seen] = {}
        self.errors: list[str] = []
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join()

    def alive(self) -> list[Seen]:
        with self._lock:
            return [one for one in self.seen.values() if one.gone_seen is None]

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._look()
            except Exception as error:  # noqa: BLE001 — an instrument says what it could not read
                if len(self.errors) < 20:
                    self.errors.append(f"{_clock(time.time())} {type(error).__name__}: {error}")
            self._stop.wait(EVERY)

    def _look(self) -> None:
        system = self._system
        table = system.table()
        now = time.time()
        with self._lock:
            for pid, (parent, name) in table.items():
                if name.lower() != HANDLER or pid in self.seen:
                    continue
                one = Seen(pid, parent, now)
                one.handle = system.open(pid)
                one.facts.extend(self._facts(one, table))
                self.seen[pid] = one
            for one in self.seen.values():
                if one.gone_seen is not None:
                    continue
                if one.handle:
                    code = system.exit_code(one.handle)
                    if code is not None:
                        one.code = code
                        one.born, one.ended = system.times(one.handle)
                        one.gone_seen = now
                elif one.pid not in table:
                    one.gone_seen = now

    def _facts(self, one: Seen, table: dict[int, tuple[int, str]]) -> list[str]:
        system = self._system
        facts: list[str] = []
        if not one.handle:
            facts.append(f"its handle could not be opened: {system.c.get_last_error()}")  # type: ignore[attr-defined]
        else:
            one.born, _ = system.times(one.handle)
            facts.append(f"image: {system.image(one.handle)}")
            facts.append(f"command line: {system.command_line(one.handle)}")
            facts.append(f"in a job: {system.in_a_job(one.handle)}")
        ancestor, depth = one.parent, 0
        while depth < 3:
            entry = table.get(ancestor)
            if entry is None:
                facts.append(f"ancestor {depth + 1}: pid {ancestor}, not alive in the table")
                break
            parent_of, name = entry
            line = f"ancestor {depth + 1}: pid {ancestor}, {name}"
            process = system.open(ancestor)
            if process:
                try:
                    born, _ = system.times(process)
                    if born is not None:
                        line += f", born {_clock(born)}"
                    line += f", command line: {system.command_line(process)}"
                finally:
                    system.close(process)
            facts.append(line)
            ancestor, depth = parent_of, depth + 1
        return facts


def installed_chrome() -> Path:
    """The installed Chrome of the runner, asked of the system as the node asks."""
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


def helper_files() -> list[str]:
    """The files of the Platform Experience Helper and of the handler under Google's folders."""
    roots = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Google",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Google",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google",
    ]
    found: list[str] = []
    for root in roots:
        if not root.is_dir():
            found.append(f"{root}: not a folder")
            continue
        try:
            for path in root.rglob("*"):
                name = path.name.lower()
                if "platform_experience" in name or "os_update_handler" in name:
                    found.append(str(path))
        except OSError as error:
            found.append(f"{root}: the walk raised {type(error).__name__}: {error}")
    return found or ["none"]


async def launched(label: str, jobbed: bool, chrome: Path, watcher: Watcher) -> list[str]:
    """One launch, its page, its closing, and the wait for the handlers it left."""
    from playwright.async_api import async_playwright

    from ela.infrastructure.machine.browser import _a_job_for, _process_of

    start = time.time()
    said = [f"--- {label}: {chrome}", f"launch started at {_clock(start)}"]

    def at(event: str) -> None:
        now = time.time()
        said.append(f"+{now - start:7.3f} s {event} ({_clock(now)})")

    before = set(watcher.seen)
    closed_env = {
        "PATH": "",
        "HOME": str(Path.home()),
        "TMPDIR": tempfile.gettempdir(),
        "LANG": "C.UTF-8",
    }
    manager = async_playwright()
    job = None
    driver = None
    try:
        playwright = await manager.start()
        driver = _process_of(manager)
        if jobbed:
            if driver is None:
                said.append("the driver's process cannot be read: no job")
            else:
                job = _a_job_for(driver.pid)
                said.append(f"the driver, pid {driver.pid}, in a job of its own")
        try:
            async with asyncio.timeout(SECONDS * 2 + KEPT_OPEN):
                browser = await playwright.chromium.launch(
                    executable_path=str(chrome),
                    headless=True,
                    chromium_sandbox=True,
                    timeout=SECONDS * 1000,
                    handle_sigint=False,
                    handle_sigterm=False,
                    handle_sighup=False,
                    env=closed_env,
                )
                at(f"launched: version {browser.version}")
                context = await browser.new_context()
                page = await context.new_page()
                await page.goto("data:text/html,<p>ELA</p>")
                at(f"a page: {await page.inner_text('p')!r}")
                if job is not None:
                    at(f"members of the job: {[m.name for m in job.members()]}")
                await asyncio.sleep(KEPT_OPEN)
                at(f"kept open {KEPT_OPEN:g} s; handlers alive: {[o.pid for o in watcher.alive()]}")
                if job is not None:
                    at(f"members of the job: {[m.name for m in job.members()]}")
                at("closing")
                await browser.close()
                at("closed")
        except BaseException as error:  # noqa: BLE001 — written whole, never raised
            said.append(f"RAISED {type(error).__name__}:")
            said.extend(
                "    " + line
                for line in "".join(traceback.format_exception_only(error)).splitlines()
            )
        finally:
            with contextlib.suppress(Exception):
                await playwright.stop()
            if driver is not None:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(driver.wait(), 5.0)
            at(f"the driver ended (code {None if driver is None else driver.returncode})")
        ended = time.time()
        if job is not None:
            with contextlib.suppress(Exception):
                members = [(m.pid, m.name) for m in job.members()]
                at(f"members of the job after the driver: {members}")
        # A handler born at the closing is waited for a little; one alive, up to WAITED seconds.
        while time.time() - ended < BORN_AFTER and not watcher.alive():
            await asyncio.sleep(EVERY)
        while watcher.alive() and time.time() - ended < WAITED:
            await asyncio.sleep(EVERY)
        alive = watcher.alive()
        at(f"after the wait: {len(alive)} handler(s) alive {[one.pid for one in alive]}")
        if job is not None:
            with contextlib.suppress(Exception):
                members = [(m.pid, m.name) for m in job.members()]
                at(f"members of the job before its closing: {members}")
    except BaseException as error:  # noqa: BLE001
        said.append(f"the driver: RAISED {type(error).__name__}: {error}")
        ended = time.time()
    finally:
        if job is not None:
            with contextlib.suppress(Exception):
                job.close()
            at("the job closed")
    await asyncio.sleep(1.0)
    for pid in sorted(set(watcher.seen) - before):
        one = watcher.seen[pid]
        said.append(f"  {HANDLER} pid {pid}, parent {one.parent}")
        said.append(f"    seen at +{one.seen - start:7.3f} s")
        if one.born is not None:
            said.append(f"    born at +{one.born - start:7.3f} s ({_clock(one.born)})")
        if one.ended is not None:
            said.append(
                f"    ended at +{one.ended - start:7.3f} s ({_clock(one.ended)}), "
                f"{one.ended - ended:+.3f} s from the driver's end, code {one.code}"
            )
        elif one.gone_seen is not None:
            said.append(f"    gone, seen at +{one.gone_seen - start:7.3f} s, code {one.code}")
        else:
            said.append("    STILL ALIVE when the launch was over")
        said.extend(f"    {fact}" for fact in one.facts)
    if not set(watcher.seen) - before:
        said.append(f"  no {HANDLER} was born")
    return said


async def every_launch(watcher: Watcher) -> list[str]:
    try:
        chrome = installed_chrome()
    except Exception as error:  # noqa: BLE001
        return [f"the installed Chrome could not be found: {type(error).__name__}: {error}"]
    said: list[str] = []
    for label, jobbed in LAUNCHES:
        said.extend(await launched(label, jobbed, chrome, watcher))
    return said


def readings() -> list[str]:
    said = [f"the instrument of answer 324, at {_clock(time.time())}"]
    try:
        system = _System()
    except Exception as error:  # noqa: BLE001
        return [
            *said,
            f"the calls of Windows could not be declared: {type(error).__name__}: {error}",
        ]
    said.append("the files of the helper, before:")
    said.extend(f"  {line}" for line in helper_files())
    watcher = Watcher(system)
    watcher.start()
    time.sleep(EVERY * 3)
    already = sorted(watcher.seen)
    said.append(f"{HANDLER} alive before any launch: {already or 'none'}")
    try:
        said.extend(asyncio.run(every_launch(watcher)))
    except BaseException as error:  # noqa: BLE001
        said.append(f"the launches raised {type(error).__name__}: {error}")
    finally:
        watcher.stop()
    said.append("the files of the helper, after:")
    said.extend(f"  {line}" for line in helper_files())
    said.extend(f"the watcher could not read: {line}" for line in watcher.errors)
    return said


if __name__ == "__main__":
    try:
        for line in readings():
            print(line, flush=True)
    except BaseException as error:  # noqa: BLE001 — an instrument never makes the job red
        print(f"the instrument raised {type(error).__name__}: {error}", flush=True)
