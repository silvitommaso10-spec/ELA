"""The Job Object of a node's browser, on Windows (M13.11, ADR 0075 §8; S1, 3 and 6).

On the job of Windows of the CI, with ``cmd.exe`` and ``PING.EXE`` — programs of the system — in
place of a browser: the handle closed ends everything; a grandchild born after the assignment is
inside; a child that asks to leave stays inside; the names are read from the members. What the
measure said on the PC (C4, D2, E4, E7), held here by a test that runs at every push.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from ela.infrastructure.machine.job import CREATE_SUSPENDED, WindowsJob, resumed
from tests import machines

pytestmark = machines.needs(machines.WINDOWS, why="a Job Object is of Windows")

CMD = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "cmd.exe"
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def a_waiting_tree(job: WindowsJob, pings: int = 30) -> subprocess.Popen[bytes]:
    """``cmd.exe`` that starts ``PING.EXE`` for ``pings`` seconds, about — after it entered the
    job."""
    started = subprocess.Popen(
        [str(CMD), "/c", "ping", "-n", str(pings), "127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_SUSPENDED,
    )
    job.assign(started.pid)
    resumed(started.pid)
    return started


def names_within(job: WindowsJob, wanted: set[str], seconds: float = 10.0) -> set[str]:
    deadline = time.monotonic() + seconds
    names: set[str] = set()
    while time.monotonic() < deadline:
        names = {member.name.lower() for member in job.members()}
        if wanted <= names:
            break
        time.sleep(0.1)
    return names


def gone_within(job: WindowsJob, seconds: float = 5.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if job.active() == 0:
            return True
        time.sleep(0.05)
    return False


def test_a_grandchild_born_after_the_assignment_is_in_the_job_and_named() -> None:
    job = WindowsJob()
    tree = a_waiting_tree(job)
    try:
        assert {"cmd.exe", "ping.exe"} <= names_within(job, {"cmd.exe", "ping.exe"})
        assert all(member.birth > 0 for member in job.members())
    finally:
        job.terminate()
        tree.wait(10)
        job.close()


def test_terminating_the_job_leaves_nothing() -> None:
    job = WindowsJob()
    tree = a_waiting_tree(job)
    names_within(job, {"cmd.exe", "ping.exe"})

    job.terminate()

    assert gone_within(job)
    assert tree.wait(10) is not None
    job.close()


def test_the_handle_closed_ends_everything_in_the_job() -> None:
    job = WindowsJob()
    tree = a_waiting_tree(job)
    pids = {member.pid for member in job.members()}
    names_within(job, {"ping.exe"})
    pids |= {member.pid for member in job.members()}

    job.close()

    assert tree.wait(10) is not None
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    deadline = time.monotonic() + 5.0
    alive = pids
    while alive and time.monotonic() < deadline:
        alive = {pid for pid in alive if _running(kernel32, pid)}
        time.sleep(0.05)
    assert not alive


def _running(kernel32: object, pid: int) -> bool:
    handle = kernel32.OpenProcess(0x1000, False, pid)  # type: ignore[attr-defined]
    if not handle:
        return False
    try:
        import ctypes

        code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))  # type: ignore[attr-defined]
        return code.value == 259
    finally:
        kernel32.CloseHandle(handle)  # type: ignore[attr-defined]


def test_a_child_that_asks_to_leave_the_job_stays_inside(tmp_path: Path) -> None:
    """No ``BREAKAWAY_OK``: a process of the job that asks a child out of it is refused."""
    asking = tmp_path / "asks.py"
    asking.write_text(
        "import subprocess, sys\n"
        "try:\n"
        "    subprocess.Popen(\n"
        f"        [sys.executable, '-c', 'pass'], creationflags={CREATE_BREAKAWAY_FROM_JOB}\n"
        "    )\n"
        "    print('left')\n"
        "except OSError:\n"
        "    print('refused')\n",
        encoding="utf-8",
    )
    job = WindowsJob()
    # The base interpreter and not ``sys.executable``: in a venv of Windows that is a launcher,
    # which starts the real Python as its child in a job of its own (giro 48616003386).
    child = subprocess.Popen(
        [getattr(sys, "_base_executable", sys.executable), str(asking)],
        stdout=subprocess.PIPE,
        creationflags=CREATE_SUSPENDED,
    )
    try:
        job.assign(child.pid)
        resumed(child.pid)
        said, _ = child.communicate(timeout=30)
        assert said.decode().strip() == "refused"
    finally:
        job.terminate()
        job.close()


async def test_what_leaves_the_job_by_itself_within_the_grace_is_waited_for() -> None:
    """The 324 (c) (ADR 0075 §8, revised on 2026-12-11): the healthy closing waits the grace for
    what Chrome started on its own — here a ``PING.EXE`` of about one second —, and the job is
    empty by itself, with nothing to kill."""
    from ela.infrastructure.machine.browser import emptied_by_itself

    job = WindowsJob()
    tree = a_waiting_tree(job, pings=2)
    try:
        started = time.monotonic()
        await emptied_by_itself(job, 10.0)

        assert job.active() == 0
        assert time.monotonic() - started < 10.0, "it returned when the job emptied, not at the end"
    finally:
        tree.wait(10)
        job.close()


async def test_what_is_still_in_the_job_past_the_grace_is_left_to_the_kill() -> None:
    """And past the grace the wait ends with the member still there: the kill is the closing's."""
    from ela.infrastructure.machine.browser import emptied_by_itself

    job = WindowsJob()
    tree = a_waiting_tree(job)
    try:
        names_within(job, {"ping.exe"})
        await emptied_by_itself(job, 0.5)

        assert job.active() > 0
    finally:
        job.terminate()
        tree.wait(10)
        job.close()
