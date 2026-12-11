"""**An instrument, not a defence** (M13.11, answer 328 of the review): who the Restart Manager
names on ``lockfile`` of the window's folder, before each act of the test of the window
(``tests/infrastructure/machine/test_the_window_of_a_windows_node.py``).

In the giro 48697107648, at ``cebd455``, the worker ``gw1`` of pytest ended during that test —
«node down: Not properly terminated», and no line of the faulthandler —, and the test terminated
then whoever the Restart Manager named. Before each act the test now writes here: **the holders the
Restart Manager names** — the number, the name of the image read on the process's own handle, the
name and the type the Restart Manager gives —; **the number of the worker and of its parent**; **the
members of the window's job**.

It writes, and it never fails the test: a reading that raises is written as such, a record that
cannot be written is lost and nothing else. The folder is :data:`VARIABLE`, which the job of Windows
sets on the step of the node's suite and which a step that always runs, and never turns the job red,
carries away; without it nothing is written. **Each record is flushed and synced at once**: a worker
that ends leaves what it wrote. **It goes when the cause is found.**
"""

from __future__ import annotations

import contextlib
import json
import ntpath
import os
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from ela.infrastructure.machine.job import JobMember

VARIABLE: Final = "WINDOW_HOLDERS_LOG"
"""The folder the records go in, when it is set — the job of Windows sets it."""
KINDS: Final = {
    0: "RmUnknownApp",
    1: "RmMainWindow",
    2: "RmOtherWindow",
    3: "RmService",
    4: "RmExplorer",
    5: "RmConsole",
    1000: "RmCritical",
}
"""``RM_APP_TYPE``, the type the Restart Manager gives each holder."""
ERROR_MORE_DATA: Final = 234
PROCESS_QUERY_LIMITED_INFORMATION: Final = 0x1000


def written(moment: str, path: Path, members: Iterable[JobMember]) -> None:
    """One record, before an act: ``moment`` says which. Never raises."""
    named = os.environ.get(VARIABLE, "")
    if not named:
        return
    record: dict[str, Any] = {
        "at": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "moment": moment,
        "worker": os.getpid(),
        "parent": os.getppid(),
        "holders": said(path),
        "members": [
            {"pid": member.pid, "name": member.name, "birth": member.birth} for member in members
        ],
    }
    with contextlib.suppress(OSError):
        folder = Path(named)
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / f"holders-{os.getpid()}.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")
            file.flush()
            os.fsync(file.fileno())


def said(path: Path) -> list[dict[str, Any]] | str:
    """What the Restart Manager says of ``path``, each holder with the image its handle names — or
    what stopped the reading, as text."""
    try:
        listed = _listed(path)
    except Exception as error:  # noqa: BLE001 — an instrument: what stopped it is written
        return f"{type(error).__name__}: {error}"
    return [
        {
            "pid": pid,
            "image": _image(pid),
            "name": name,
            "type": KINDS.get(kind, str(kind)),
            "service": service,
        }
        for pid, name, kind, service in listed
    ]


def _listed(path: Path) -> tuple[tuple[int, str, int, str], ...]:
    """Number, name, type and service of each holder of ``path``, as ``RmGetList`` gives them."""
    import ctypes
    from ctypes import wintypes as w

    class Unique(ctypes.Structure):
        _fields_ = (("dwProcessId", w.DWORD), ("ProcessStartTime", w.FILETIME))

    class Info(ctypes.Structure):
        _fields_ = (
            ("Process", Unique),
            ("strAppName", w.WCHAR * 256),
            ("strServiceShortName", w.WCHAR * 64),
            ("ApplicationType", ctypes.c_int),
            ("AppStatus", w.ULONG),
            ("TSSessionId", w.DWORD),
            ("bRestartable", w.BOOL),
        )

    rm: Any = ctypes.WinDLL("rstrtmgr")  # type: ignore[attr-defined]
    rm.RmStartSession.restype = w.DWORD
    rm.RmStartSession.argtypes = [ctypes.POINTER(w.DWORD), w.DWORD, w.LPWSTR]
    rm.RmRegisterResources.restype = w.DWORD
    rm.RmRegisterResources.argtypes = [
        w.DWORD,
        w.UINT,
        ctypes.POINTER(w.LPCWSTR),
        w.UINT,
        ctypes.c_void_p,
        w.UINT,
        ctypes.c_void_p,
    ]
    rm.RmGetList.restype = w.DWORD
    rm.RmGetList.argtypes = [
        w.DWORD,
        ctypes.POINTER(w.UINT),
        ctypes.POINTER(w.UINT),
        ctypes.c_void_p,
        ctypes.POINTER(w.DWORD),
    ]
    rm.RmEndSession.restype = w.DWORD
    rm.RmEndSession.argtypes = [w.DWORD]
    session = w.DWORD()
    key = ctypes.create_unicode_buffer(33)
    status = rm.RmStartSession(ctypes.byref(session), 0, key)
    if status:
        raise OSError(status, "RmStartSession")
    try:
        names = (w.LPCWSTR * 1)(str(path))
        status = rm.RmRegisterResources(session, 1, names, 0, None, 0, None)
        if status:
            raise OSError(status, "RmRegisterResources")
        for _ in range(5):
            needed, count, reasons = w.UINT(0), w.UINT(0), w.DWORD(0)
            status = rm.RmGetList(
                session, ctypes.byref(needed), ctypes.byref(count), None, ctypes.byref(reasons)
            )
            if status == 0:
                return ()
            if status != ERROR_MORE_DATA:
                raise OSError(status, "RmGetList")
            found = (Info * needed.value)()
            count = w.UINT(needed.value)
            status = rm.RmGetList(
                session, ctypes.byref(needed), ctypes.byref(count), found, ctypes.byref(reasons)
            )
            if status == ERROR_MORE_DATA:
                continue
            if status:
                raise OSError(status, "RmGetList")
            return tuple(
                (
                    int(found[index].Process.dwProcessId),
                    str(found[index].strAppName),
                    int(found[index].ApplicationType),
                    str(found[index].strServiceShortName),
                )
                for index in range(count.value)
            )
        raise OSError(ERROR_MORE_DATA, "RmGetList, five times")
    finally:
        rm.RmEndSession(session)


def _image(pid: int) -> str:
    """The name of the image of ``pid``, read on its own handle — or why it was not."""
    import ctypes
    from ctypes import wintypes as w

    k32: Any = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    k32.OpenProcess.restype = w.HANDLE
    k32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k32.QueryFullProcessImageNameW.restype = w.BOOL
    k32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    k32.CloseHandle.restype = w.BOOL
    k32.CloseHandle.argtypes = [w.HANDLE]
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return f"not opened (error {ctypes.get_last_error()})"  # type: ignore[attr-defined]
    try:
        size = w.DWORD(32768)
        image = ctypes.create_unicode_buffer(size.value)
        if not k32.QueryFullProcessImageNameW(handle, 0, image, ctypes.byref(size)):
            return f"not read (error {ctypes.get_last_error()})"  # type: ignore[attr-defined]
        return ntpath.basename(image.value)
    finally:
        k32.CloseHandle(handle)
