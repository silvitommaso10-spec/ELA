"""A Job Object of Windows, for the browser of a node (M13.11, ADR 0075 §8; S1, 3).

**One job per opening**, made by the adapter that starts the driver — whoever kills a process is
whoever started it —, with ``JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`` and **no** ``BREAKAWAY_OK`` nor
``SILENT_BREAKAWAY_OK``: the driver enters it between its start and the launch of the browser, and
every process of the browser is born inside. At the limit the job is terminated; when the node dies
— closed with the X too — the kernel closes the handle and the job dies with it. **Measured on the
PC** before this code: «C4 nel job» 9 of 9, nested in ``uv``'s job too; «C4 appeso, il job chiuso»
leaves nothing; «il job muore con chi lo tiene» (D2); and with the installed Chrome, E4 and «E7 S1
tutto insieme» — ``crashpad-handler`` stays in a job that grants no exit (E:302).

**The names**: ``TerminateJobObject`` does not say what it killed, so before it the members are read
(``JobObjectBasicProcessIdList``), each name confirmed on its own handle — the image's name and the
instant of its birth. Nothing here decides: the adapter does. Here because it reaches the system
(rule 32); held by the tests of the job of Windows.
"""

from __future__ import annotations

import ntpath
from dataclasses import dataclass
from typing import Any, Final

__all__ = ["CREATE_SUSPENDED", "JobMember", "WindowsJob", "resumed"]

KILL_ON_JOB_CLOSE: Final = 0x2000
JOB_EXTENDED_LIMITS: Final = 9
JOB_BASIC_ACCOUNTING: Final = 1
JOB_BASIC_PROCESS_IDS: Final = 3
PROCESS_TERMINATE: Final = 0x0001
PROCESS_SET_QUOTA: Final = 0x0100
PROCESS_QUERY_LIMITED_INFORMATION: Final = 0x1000
MEMBERS_MOST: Final = 1024
"""How many members one reading asks for: a browser has a dozen."""


@dataclass(frozen=True, slots=True)
class JobMember:
    """One process of the job, as its own handle says it: its number, the name of its image —
    never a path —, and its birth, in hundreds of nanoseconds since 1601."""

    pid: int
    name: str
    birth: int


class WindowsJob:
    """A job that kills what is in it when its last handle closes, and nothing leaves it."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self._k32: Any = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        handle, dword, boolean = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
        for name, restype, argtypes in (
            ("CreateJobObjectW", handle, [ctypes.c_void_p, wintypes.LPCWSTR]),
            ("SetInformationJobObject", boolean, [handle, ctypes.c_int, ctypes.c_void_p, dword]),
            (
                "QueryInformationJobObject",
                boolean,
                [handle, ctypes.c_int, ctypes.c_void_p, dword, ctypes.POINTER(dword)],
            ),
            ("AssignProcessToJobObject", boolean, [handle, handle]),
            ("TerminateJobObject", boolean, [handle, wintypes.UINT]),
            ("OpenProcess", handle, [dword, boolean, dword]),
            ("CloseHandle", boolean, [handle]),
            ("GetProcessTimes", boolean, [handle, *[ctypes.POINTER(wintypes.FILETIME)] * 4]),
            (
                "QueryFullProcessImageNameW",
                boolean,
                [handle, dword, wintypes.LPWSTR, ctypes.POINTER(dword)],
            ),
        ):
            function = getattr(self._k32, name)
            function.restype = restype
            function.argtypes = argtypes
        self._handle = self._k32.CreateJobObjectW(None, None)
        if not self._handle:
            raise OSError(_last_error(), "CreateJobObjectW")
        self._limited()

    def _limited(self) -> None:
        import ctypes as c
        from ctypes import wintypes as w

        class Basic(c.Structure):
            _fields_ = (
                ("PerProcessUserTimeLimit", w.LARGE_INTEGER),
                ("PerJobUserTimeLimit", w.LARGE_INTEGER),
                ("LimitFlags", w.DWORD),
                ("MinimumWorkingSetSize", c.c_size_t),
                ("MaximumWorkingSetSize", c.c_size_t),
                ("ActiveProcessLimit", w.DWORD),
                ("Affinity", c.c_size_t),
                ("PriorityClass", w.DWORD),
                ("SchedulingClass", w.DWORD),
            )

        class Counters(c.Structure):
            _fields_ = tuple(
                (name, c.c_ulonglong)
                for name in ("Read", "Write", "Other", "ReadBytes", "WriteBytes", "OtherBytes")
            )

        class Extended(c.Structure):
            _fields_ = (
                ("BasicLimitInformation", Basic),
                ("IoInfo", Counters),
                ("ProcessMemoryLimit", c.c_size_t),
                ("JobMemoryLimit", c.c_size_t),
                ("PeakProcessMemoryUsed", c.c_size_t),
                ("PeakJobMemoryUsed", c.c_size_t),
            )

        limits = Extended()
        # Kill on close, and nothing else: no flag that lets a process leave (S1, 3).
        limits.BasicLimitInformation.LimitFlags = KILL_ON_JOB_CLOSE
        if not self._k32.SetInformationJobObject(
            self._handle, JOB_EXTENDED_LIMITS, c.byref(limits), c.sizeof(limits)
        ):
            error = _last_error()
            self.close()
            raise OSError(error, "SetInformationJobObject")

    def assign(self, pid: int) -> None:
        """Put the process ``pid`` in the job; what it starts from now is born inside.

        :raises OSError: with the number of the system, when it cannot be put there.
        """
        process = self._k32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid)
        if not process:
            raise OSError(_last_error(), "OpenProcess")
        try:
            if not self._k32.AssignProcessToJobObject(self._handle, process):
                raise OSError(_last_error(), "AssignProcessToJobObject")
        finally:
            self._k32.CloseHandle(process)

    def members(self) -> tuple[JobMember, ...]:
        """The processes in the job now, each confirmed on its own handle: one that ended between
        the list and its handle is not a member any more, and is left out.

        :raises OSError: when the list cannot be read.
        """
        import ctypes as c
        from ctypes import wintypes as w

        class Listed(c.Structure):
            _fields_ = (
                ("NumberOfAssignedProcesses", w.DWORD),
                ("NumberOfProcessIdsInList", w.DWORD),
                ("ProcessIdList", c.c_size_t * MEMBERS_MOST),
            )

        listed = Listed()
        if not self._k32.QueryInformationJobObject(
            self._handle, JOB_BASIC_PROCESS_IDS, c.byref(listed), c.sizeof(listed), None
        ):
            raise OSError(_last_error(), "QueryInformationJobObject")
        found: list[JobMember] = []
        for index in range(listed.NumberOfProcessIdsInList):
            member = self._member(int(listed.ProcessIdList[index]))
            if member is not None:
                found.append(member)
        return tuple(found)

    def _member(self, pid: int) -> JobMember | None:
        import ctypes as c
        from ctypes import wintypes as w

        process = self._k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not process:
            return None
        try:
            times = [w.FILETIME() for _ in range(4)]
            if not self._k32.GetProcessTimes(process, *[c.byref(one) for one in times]):
                return None
            size = w.DWORD(32768)
            image = c.create_unicode_buffer(size.value)
            if not self._k32.QueryFullProcessImageNameW(process, 0, image, c.byref(size)):
                return None
            birth = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            return JobMember(pid, ntpath.basename(image.value), birth)
        finally:
            self._k32.CloseHandle(process)

    def active(self) -> int:
        """How many processes of the job are alive now.

        :raises OSError: when the count cannot be read.
        """
        import ctypes as c
        from ctypes import wintypes as w

        class Accounting(c.Structure):
            _fields_ = (
                ("TotalUserTime", w.LARGE_INTEGER),
                ("TotalKernelTime", w.LARGE_INTEGER),
                ("ThisPeriodTotalUserTime", w.LARGE_INTEGER),
                ("ThisPeriodTotalKernelTime", w.LARGE_INTEGER),
                ("TotalPageFaultCount", w.DWORD),
                ("TotalProcesses", w.DWORD),
                ("ActiveProcesses", w.DWORD),
                ("TotalTerminatedProcesses", w.DWORD),
            )

        counted = Accounting()
        if not self._k32.QueryInformationJobObject(
            self._handle, JOB_BASIC_ACCOUNTING, c.byref(counted), c.sizeof(counted), None
        ):
            raise OSError(_last_error(), "QueryInformationJobObject")
        return int(counted.ActiveProcesses)

    def terminate(self) -> None:
        """End every process of the job, whatever it is doing.

        :raises OSError: when the system refuses.
        """
        if not self._k32.TerminateJobObject(self._handle, 1):
            raise OSError(_last_error(), "TerminateJobObject")

    def close(self) -> None:
        """Close the handle: with ``KILL_ON_JOB_CLOSE`` what is still in the job ends with it."""
        if self._handle:
            self._k32.CloseHandle(self._handle)
            self._handle = None


PROCESS_SUSPEND_RESUME: Final = 0x0800
CREATE_SUSPENDED: Final = 0x00000004
"""The flag a process is created with so that it enters its job **before it starts anything**: the
window of the login (M13.11, S2, 7) is created suspended, put in its job, and resumed."""


def resumed(pid: int) -> None:
    """Let the process ``pid``, created suspended, run.

    :raises OSError: when it cannot be opened or resumed.
    """
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    ntdll = ctypes.WinDLL("ntdll")  # type: ignore[attr-defined]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    process = kernel32.OpenProcess(PROCESS_SUSPEND_RESUME, False, pid)
    if not process:
        raise OSError(_last_error(), "OpenProcess")
    try:
        status = int(ntdll.NtResumeProcess(ctypes.c_void_p(process)))
        if status != 0:
            raise OSError(status, "NtResumeProcess")
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(process))


def _last_error() -> int:
    """The last error of the system, as ``ctypes`` keeps it for a library loaded with
    ``use_last_error``."""
    import ctypes

    error: int = ctypes.get_last_error()  # type: ignore[attr-defined]
    return error
