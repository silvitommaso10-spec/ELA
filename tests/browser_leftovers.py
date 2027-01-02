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

**And the two looks at what this process has started** (M9.14), over one reading of the table:
:func:`started`, the photograph, for a test of a product, which asks who is there **now**; and
:func:`remained`, for who asks whether something is left **to the test after**, which lets who is
ending end. In neither is anybody left out by a name, and nobody in ``tests/`` may
(``tests/architecture/test_nobody_is_left_out_by_the_name_ps.py``).
"""

from __future__ import annotations

import asyncio
import os
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from tests.awaited import CEILING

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


@dataclass(frozen=True)
class _Seen:
    """A process, as one look at the table says it."""

    parent: int
    name: str
    ending: bool


def _seen(*which: str) -> dict[int, _Seen]:
    """One look at the table — ``-A``, or ``-p`` and the pids —, without the ``ps`` that gives it:
    **left out by its pid**, which who launched it knows, and never by its name.

    Who is ending has one of two looks: its state is ``Z``, or its name is in parentheses, which is
    how ``ps`` on a Mac says that the process was in the table and was gone when it was asked for
    its arguments. A row of three fields is a process that gave itself **no name**, and it is there
    as the others. **Who asks is in every answer, and has to be**: a ``ps`` that failed would be
    read as «nobody is there» (decision 16)."""
    asking = subprocess.Popen(
        [PS, *which, "-o", "pid=,ppid=,stat=,comm="],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    said, complaint = asking.communicate()
    table: dict[int, _Seen] = {}
    for line in said.split("\n"):
        fields = line.split(None, 3)
        if len(fields) > 2 and fields[0].isdigit() and fields[1].isdigit():
            pid, parent, state = int(fields[0]), int(fields[1]), fields[2]
            name = "".join(fields[3:]).rsplit("/", 1)[-1].strip()
            ending = state.startswith("Z") or name.startswith("(")
            table[pid] = _Seen(parent, name, ending)
    if asking.returncode or os.getpid() not in table:
        raise AssertionError(
            f"ps did not say who is there: it was asked {which} by {os.getpid()}, ended with "
            f"{asking.returncode}, and said {said!r} {complaint!r}"
        )
    table.pop(asking.pid, None)
    return table


def _below(table: dict[int, _Seen], *, children: bool = False) -> list[tuple[int, _Seen]]:
    """What this process has started, and what that started."""
    under: dict[int, list[int]] = {}
    for pid, one in table.items():
        under.setdefault(one.parent, []).append(pid)
    found: list[tuple[int, _Seen]] = []
    todo = [os.getpid()]
    while todo:
        for pid in under.get(todo.pop(), []):
            found.append((pid, table[pid]))
            if not children:
                todo.append(pid)
    return found


def started(*, children: bool = False) -> list[tuple[int, str]]:
    """**The photograph**: what this process has started and the kernel still knows, **now** — its
    own ``children`` alone, if asked —, pids and names. Whoever it is: running, ending, ended and
    not collected yet, a ``ps`` of somebody else's.

    What a test of a product asks: «when the close returns» nobody is there. **So it is no
    coroutine and waits for nobody**: a look that gave the loop a turn would let it collect the very
    child the product left, and a wrong product would be right (decision 11 of M9.14)."""
    return [(pid, one.name) for pid, one in _below(_seen("-A"), children=children)]


async def remained(*, apart_from: Collection[int] = ()) -> list[tuple[int, str]]:
    """**What is left to the test after**: the photograph, and who is ending in it let end —
    ``apart_from`` the pids that were there before, for who asks what it left itself.

    Nobody is left out by a name. Three are not told yet, and are asked for by their pid, a look at
    a time: who is **ending**, or has ended; a ``ps`` of somebody else's, which is as often seen
    alive as ending; and who has **the name of its parent**, which is what a child is called between
    its birth and its ``exec``. At the next look each is what it is: gone, or ending still, or alive
    — and then it is told, unless it is a ``ps``. Who is there when :data:`tests.awaited.CEILING` is
    over has not ended: it is told, with the name it had while it was alive, or the first.

    **Somebody alive is the answer, and ends the wait**, and everybody is told with it: a list of
    twenty seconds ago is not who is there when the guard names it and kills it.

    **Between two looks the loop turns**: a ``ps`` of the loop's own, whose pipe is full, ends only
    if it does; and on Linux it is the loop that collects its children (M9.14)."""
    table = _seen("-A")
    told: list[tuple[int, str]] = []
    doubtful: dict[int, str] = {}
    for pid, one in _below(table):
        if pid in apart_from:
            continue
        if one.ending or one.name in ("ps", table[one.parent].name):
            doubtful[pid] = one.name
        else:
            told.append((pid, one.name))
    loop = asyncio.get_running_loop()
    over = loop.time() + CEILING
    while doubtful and not told and loop.time() < over:
        await asyncio.sleep(LOOK_SECONDS)
        table = _seen("-p", ",".join(map(str, (os.getpid(), *doubtful))))
        for pid in list(doubtful):
            if pid not in table:
                del doubtful[pid]
            elif not table[pid].ending:
                doubtful[pid] = table[pid].name
                if doubtful[pid] != "ps":
                    told.append((pid, doubtful.pop(pid)))
    return told + list(doubtful.items())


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
