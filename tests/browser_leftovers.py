"""What a test that starts a real browser may leave behind, and how it is taken away (M13.4e,
decisions 60 and 71).

**A test that freezes or kills a browser leaves neither a process nor a folder, even when it
fails.** Two facts made that a criterion and not a habit (2026-10-10):

* a browser killed instead of closed **leaves the temporary profile** Playwright made for it —
  ``playwright_chromiumdev_profile-*``, in the temporary folder of whoever started the driver;
* a browser that is **stopped** (``SIGSTOP``) when its driver dies is nobody's descendant any more,
  and stays stopped for ever: a cleanup that walks the test's own descendants cannot see it.

So a test of the real browser gives the driver **a temporary folder of its own** — :func:`scratch`,
through ``TMPDIR`` —, and what it may leave is found **by that folder**: the profiles are in it,
and **the browser's main process** names it in its arguments, whoever its parent is now.
:func:`sweep` takes both away, and :func:`left` says what is still there — which is what a fixture
asserts is nothing.

**What the folder does not find, measured** (the review of the repair): the processes a browser
starts for itself — the GPU's, the network's, a renderer — do not name the profile. They end with
the main process when they run; **stopped**, they stay. *(Since M13.9's decision 74 one of them
does name it, for the browser with the user's accounts: its collector of crashes keeps its
database inside the profile's folder. It is a child of the system's and ends by itself a moment
after its browser — so it is found by the folder, and taken away with it.)* So whoever stops
them — one test does —
hands their pids to :func:`sweep` as ``also``, and a test with the browser in a process of its own
hands over every pid that process said it had started.

The folder is short on purpose, under ``/tmp``: a profile of Chrome holds a socket, and a long
path does not fit in one.

**And what a process found before a test is named with, and what is done with it once named**
(decision 86 of the review of M13.10): :data:`RAN_LAST` is the test the worker ran last, of any
module; :func:`collected` collects what of it is the worker's own child and has ended — which only
the worker can do, and which on ubuntu nobody did for eighty-six tests.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

__all__ = [
    "PROFILE",
    "RAN_LAST",
    "Left",
    "collected",
    "left",
    "named",
    "remained",
    "running",
    "scratch",
    "started",
    "sweep",
]

PS = "/bin/ps"
PROFILE = "playwright_chromiumdev_profile-"
"""How Playwright names the folder of the profile it makes for a browser of one page."""
GONE_SECONDS = 10.0
LOOK_SECONDS = 0.02
RAN_LAST: list[str] = [""]
"""The test this worker ran last, of any module, written as each test ends by
``tests/conftest.py``: who a process found before a test began was left by (decision 86 (a) of
the review of M13.10). Empty before the first test of the worker."""


def scratch() -> Path:
    """A new, short folder for a driver's ``TMPDIR``: where its browsers' profiles will be."""
    return Path(tempfile.mkdtemp(prefix="ela-pw-", dir="/tmp")).resolve()  # noqa: S108 — short on purpose


def _table() -> list[tuple[int, str, str]]:
    """Every process the kernel knows: its pid, its state, its whole command line."""
    out = subprocess.run(
        [PS, "-A", "-ww", "-o", "pid=,stat=,args="], capture_output=True, text=True, check=True
    ).stdout
    rows: list[tuple[int, str, str]] = []
    for line in out.split("\n"):
        fields = line.split(None, 2)
        if len(fields) == 3 and fields[0].isdigit():
            rows.append((int(fields[0]), fields[1], fields[2]))
    return rows


def started(*, children: bool = False) -> list[tuple[int, str]]:
    """What this process has started and the kernel still knows — ``ps`` itself aside."""
    out = subprocess.run(
        [PS, "-A", "-o", "pid=,ppid=,stat=,comm="], capture_output=True, text=True, check=True
    ).stdout
    below: dict[int, list[tuple[int, str]]] = {}
    for line in out.split("\n"):
        fields = line.split(None, 3)
        if len(fields) == 4 and fields[0].isdigit() and fields[1].isdigit():
            name = fields[3].rsplit("/", 1)[-1]
            below.setdefault(int(fields[1]), []).append((int(fields[0]), name))
    found: list[tuple[int, str]] = []
    todo = [os.getpid()]
    while todo:
        for pid, name in below.get(todo.pop(), []):
            if name != "ps":
                found.append((pid, name))
                todo += [] if children else [pid]
    return found


async def remained() -> list[tuple[int, str]]:
    """What this process has started and is left to the test after."""
    return started()


def running(pid: int) -> bool:
    """Whether the kernel knows ``pid`` as a process **that has not ended** — running or stopped.
    One that ended and nobody has collected yet runs nothing: it is its parent's to collect, in
    its own time, and how long that takes is the machine's."""
    return any(known == pid and not state.startswith("Z") for known, state, _ in _table())


def named(folder: Path) -> list[int]:
    """The processes that name ``folder`` in their arguments: the main process of a browser
    started with its profile there — whoever its parent is now, running or stopped. Not the
    processes that browser started for itself, which name no profile. **Nor one that has ended
    and waits to be collected**: the kernel keeps its entry and not its arguments, so it names
    nothing — measured, and held by a test, which is why no line here looks at its state."""
    inside = f"{folder}{os.sep}"
    return [pid for pid, _, args in _table() if inside in args]


@dataclass(frozen=True)
class Left:
    """What is still there of the browsers that used a folder."""

    processes: tuple[int, ...]
    profiles: tuple[Path, ...]

    def __bool__(self) -> bool:
        return bool(self.processes or self.profiles)


def left(folder: Path) -> Left:
    """What a test left of the browsers whose driver had ``folder`` as its ``TMPDIR``."""
    profiles = sorted(folder.glob(f"{PROFILE}*")) if folder.is_dir() else []
    return Left(tuple(named(folder)), tuple(profiles))


def sweep(folder: Path, also: tuple[int, ...] = ()) -> None:
    """Kill what still names ``folder`` — and ``also``, by pid: a driver names nothing, and
    neither do the processes a browser starts for itself —, wait until the kernel has none of
    them running or stopped, and take the profiles away. By pid and by this folder, and nothing
    else of the machine."""
    doomed = sorted({*named(folder), *also})
    for pid in doomed:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:  # gone on its own in between
            continue
    deadline = time.monotonic() + GONE_SECONDS
    while doomed and named(folder) and time.monotonic() < deadline:
        time.sleep(LOOK_SECONDS)
    for profile in folder.glob(f"{PROFILE}*"):
        if profile.is_symlink():
            profile.unlink()  # the link, never what it points at
        else:
            shutil.rmtree(profile, ignore_errors=True)


def collected(found: list[int]) -> None:
    """Collect what of ``found`` is the worker's own child, once it has ended, with ``waitpid`` and
    ``WNOHANG``: a process is its parent's to collect, and when the parent is the worker nobody
    else will (decision 86 (b) of the review of M13.10). Found again before every test after, one
    such process failed eighty-six tests on ubuntu, and hid the one that left it. **Only its own
    children, and the kernel is what makes it so**: for any other pid ``waitpid`` answers
    ``ECHILD``, and that pid is left alone. Within a bound: a child just killed may take a moment
    to end."""
    waiting = list(found)
    deadline = time.monotonic() + GONE_SECONDS
    while waiting:
        for pid in list(waiting):
            try:
                ended, _ = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:  # not the worker's child, or collected in between
                ended = pid
            if ended == pid:
                waiting.remove(pid)
        if not waiting or time.monotonic() > deadline:
            return
        time.sleep(LOOK_SECONDS)
