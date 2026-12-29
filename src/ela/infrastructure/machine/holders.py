"""Who holds the folder of ELA's profile on a Windows node, and the lock between two processes
(M13.11, S2, 4 and 7; answer 284; ADR 0079).

On a Mac the browser leaves ``SingletonLock``, a link that names its process, and ``ps`` says what
that process is. On Windows there is no such link (A4 (ii)), no ``ps`` and no ``getuid``: **the node
asks the Restart Manager who holds** ``lockfile`` — the file the main process of the browser keeps
open on the folder, and nobody after a healthy close (C3; E3 with the installed Chrome) —, before
every launch. Nothing is restarted or closed: the session only asks. **A doubt is busy**: a session
that cannot be started, a list that cannot be read.

**And the look is not enough between two processes** (the adversary of S2 of the third part, 1):
between it and the moment the browser holds ``lockfile`` there are the start of the driver, that of
Chrome and the preparation — which takes the history's downloads away because «the folder is free».
:class:`FolderLock` is held **from the look until the browser holds** ``lockfile``: a file of the
folder's, opened and locked in exclusion — by the node and by ``ela node window`` alike; a second
taker finds it taken and is refused at once, never waits.

***Since 2026-12-11*** (M13.11, answer 328 of the review): **one question to the Restart Manager at
a time in a process** (:data:`ASKING`). Measured on the runner of Windows in the giro 48761239757:
while the window's own wait asked who holds ``lockfile``, a second question from the same process
was told that **the process itself** held it — beside Chrome —; alone, a question never names who
asks it (C3, E3; the reading after, in the same giro). The node asks before a launch and when it is
asked whether the folder is free, and nothing else keeps those two apart: **the node must never find
itself among the holders of its folder**, and with two questions at once it could.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from typing import Final, Protocol

__all__ = ["ASKING", "LOCKFILE", "ELA_LOCK", "FolderLock", "Holders", "RestartManager"]

LOCKFILE: Final = "lockfile"
"""What the main process of Chrome keeps open in the folder of its profile, on Windows."""
ELA_LOCK: Final = "ELA.lock"
"""The file of the folder that :class:`FolderLock` locks: ELA's, never the browser's."""
ERROR_MORE_DATA: Final = 234
ASKING: Final = threading.Lock()
"""The questions of this process to the Restart Manager, one at a time (answer 328): a question
asked while another is open is told that this process holds the file."""


class Holders(Protocol):
    """Who holds a file, as the system says it: number and name of each process."""

    def holders(self, path: Path) -> tuple[tuple[int, str], ...]:
        """:raises OSError: a doubt — the session or the list could not be had."""


class RestartManager:
    """:class:`Holders` as the Restart Manager of Windows answers it (measured on the PC, C3 and
    E3), with ``ctypes`` in this process, **one question at a time** (:data:`ASKING`). Held by the
    tests of the job of Windows."""

    def holders(self, path: Path) -> tuple[tuple[int, str], ...]:
        with ASKING:
            return asked(path)


def asked(path: Path) -> tuple[tuple[int, str], ...]:
    """One question to the Restart Manager, **with nothing that keeps it apart from another**: the
    test of :data:`ASKING` asks this way to show what the lock is for. ELA asks through
    :class:`RestartManager`."""
    import ctypes
    from ctypes import wintypes as w

    rm = ctypes.WinDLL("rstrtmgr")  # type: ignore[attr-defined]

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

    session = w.DWORD()
    key = ctypes.create_unicode_buffer(33)
    said = rm.RmStartSession(ctypes.byref(session), 0, key)
    if said:
        raise OSError(said, "RmStartSession")
    try:
        names = (w.LPCWSTR * 1)(str(path))
        said = rm.RmRegisterResources(session, 1, names, 0, None, 0, None)
        if said:
            raise OSError(said, "RmRegisterResources")
        needed, count, reasons = w.UINT(0), w.UINT(0), w.DWORD(0)
        said = rm.RmGetList(
            session, ctypes.byref(needed), ctypes.byref(count), None, ctypes.byref(reasons)
        )
        if said == 0:
            return ()
        if said != ERROR_MORE_DATA:
            raise OSError(said, "RmGetList")
        found = (Info * needed.value)()
        count = w.UINT(needed.value)
        said = rm.RmGetList(
            session, ctypes.byref(needed), ctypes.byref(count), found, ctypes.byref(reasons)
        )
        if said:
            raise OSError(said, "RmGetList")
        return tuple(
            (int(found[index].Process.dwProcessId), str(found[index].strAppName))
            for index in range(count.value)
        )
    finally:
        rm.RmEndSession(session)


class FolderLock:
    """The lock of the folder between two processes of ELA's (answer 284): :data:`ELA_LOCK` opened
    and locked in exclusion, never waited for — a second taker is refused at once."""

    def __init__(self, folder: Path) -> None:
        self._path = folder / ELA_LOCK
        self._descriptor: int | None = None

    def take(self) -> bool:
        """Whether this process has the lock now; ``False`` when another has it.

        :raises OSError: when the file cannot be opened at all.
        """
        descriptor = os.open(self._path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            _locked(descriptor)
        except OSError:
            os.close(descriptor)
            return False
        self._descriptor = descriptor
        return True

    def release(self) -> None:
        descriptor, self._descriptor = self._descriptor, None
        if descriptor is not None:
            os.close(descriptor)


def _locked(descriptor: int) -> None:
    """Lock ``descriptor`` in exclusion, without waiting: ``msvcrt`` on Windows, ``fcntl``
    elsewhere. A statement on ``sys.platform``, which is what the type checker reads (rule 37)."""
    if sys.platform == "win32":
        import msvcrt

        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        return
    import fcntl

    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
