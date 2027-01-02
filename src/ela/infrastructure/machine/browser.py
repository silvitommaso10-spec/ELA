"""The browser of ELA's own, with Playwright (§19; M13.4, ADR 0052): the one module that imports it.

**Here because it starts processes** — Playwright's Node driver, and the Chromium it launches — and
ELA reaches the operating system in one place (rule 32, ADR 0028 §1): «the door, not the word»
(ADR 0029 §3). ``playwright`` is one of the names rule 32 looks for, and outside this folder it is a
violation.

**A mechanism, not a policy** (M13.4 form K). Every decision reaches this module as data: the
address, the function that says which navigations of the main frame may be sent, the selector, the
value, the closed environment, the deadline of a page nobody looks at. What stays here is what only
the engine can do, and the branches of it — the translation of the engine's errors into the port's,
the session that stops a request, the deadline that closes — are proved by the real browser
(``tests/infrastructure/machine/test_browser.py`` and ``test_the_boundary.py``), not by the
coverage gate: this folder is outside it.

What every page gets, measured before it was decided (M13.4, «Le misure»):

* **a driver and a browser of its own**, started for the page and closed with it (M3: 226 ms cold);
  the profile is Playwright's temporary one — empty, and gone with the browser (form C): the
  browser takes its folder away when it closes, and **the adapter takes it away when it had to
  kill the browser** (M13.4e) — a killed browser leaves it, with what the page had put in it;
* **the Chrome Headless Shell of the version the lock names** (``headless=True``), which opened no
  connection of its own in thirty seconds, where the full Chromium and the installed Chrome talked
  to Google (M4);
* **the closed environment** the composition computes (M6), and ``handle_sigint``,
  ``handle_sigterm`` and ``handle_sighup`` **off** (M5-bis): Playwright starts its driver in ELA's
  process group, and with its handlers on a Ctrl-C closes the browser before ELA decides anything.
  The stop is ELA's, through the event of ADR 0038 §11;
* **a closing that runs to its end whoever waits for it** (M13.4b): the three closings of a page,
  and the stop of a driver whose opening was cancelled while it started, run in tasks of the
  adapter's own, shielded and held until they end — a caller cancelled halfway gets its
  cancellation, and the processes still go. Measured: cancelled in the caller's task, a close left
  five processes outside the table, where not even ELA's stop found them. **And within a limit**
  (M13.9d, ADR 0072): a closing that has not ended within the limit the composition gives kills
  the driver of its opening with what it started — never the folder of a profile —, and so does a
  member of the port whose caller was cancelled (:func:`_guarded`);
* **ELA's stop, whenever it is raised** (M13.4c): from that moment no navigation and no gesture
  is handed to the driver, and the gate lets no request through — so what can still reach a site
  does not depend on how long the closing of the pages takes. An opening looks at the stop again
  the instant its page is in the table, and closes it itself: the task that closes every page may
  have come and gone while the browser was starting (measured: a form was sent after the stop);
* **what ELA's close waits for** (M13.4e): :meth:`PlaywrightBrowser.settle` waits for the task the
  stop wakes — which ends when no page, no closing and no opening of this adapter is in flight —
  and, past the grace the composition gives, **kills what the adapter started**: its drivers, read
  where Playwright keeps their process, and whatever they started. Measured: torn down with a call
  of Playwright's in flight, the loop never ends — the cancelled call waits for an answer the
  cancelled reader of the pipe does not deliver —, and ELA does not exit;
* no downloads, no service workers, no timeout of Playwright's — the tool's deadline is the one,
  and after it the limit of a closing (ADR 0072);
* **a browser that ended by itself is heard** (M13.9d): its context closes, the waits for its
  events wake, and the step says it at once, not at the tool's time.

**The gate looks at the browser's requests, and makes none** (M13.4f, ADR 0064; :class:`_Gate`).
Until M13.4f it was a route of Playwright's that fetched the document of the main frame from the
driver's process and handed it to the page. Measured on 2026-10-12: it was called for one hop of a
chain of redirects, so the second left the boundary; the driver chose the cookies of that request
beside the browser, and answered by itself a question the browser asks another site; the site saw
a client that bore the browser's name without being it; and the certificate was judged by Node,
which reads its environment. Now a session of the browser's own protocol is told of **every
request of every page before it leaves**, and answers each: let go as it is, or made to fail.
Every request, every cookie and every certificate is the browser's. No route is left in this
folder, and a rule of the architecture holds it (rule 70).

**And every use of a page asks the boundary where the page is** (ADR 0064 §4): before the use,
which then does not take place, and once it is made, when what was read is thrown away —
:class:`~ela.ports.LeftSite`. A second look, behind the gate: what keeps a page from being
elsewhere is the gate, and this is what stops ELA if the gate has missed.
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import functools
import json
import logging
import os
import re
import shutil
import signal
import tempfile
import weakref
from collections.abc import Awaitable, Callable, Coroutine, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Concatenate, Final, Literal, TypeVar
from uuid import uuid4

import playwright
from playwright.async_api import Browser as Chromium
from playwright.async_api import (
    BrowserContext,
    CDPSession,
    Frame,
    Page,
    Playwright,
    Request,
    Response,
    async_playwright,
)
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout

from ela.infrastructure.machine.chrome import REPARSE_POINT, launchable
from ela.infrastructure.machine.job import WindowsJob
from ela.infrastructure.machine.windows import POWERSHELL, encoded, spawn_powershell
from ela.ports import (
    DOWNLOAD_GESTURE,
    NAVIGATION,
    AnotherPage,
    BrowserError,
    BrowserFailed,
    BrowserNotInstalled,
    BrowserStopped,
    BrowserUnsupported,
    Downloaded,
    DownloadNotStarted,
    Field,
    GivenFile,
    Glanced,
    LeftSite,
    Opened,
    PageGone,
    SiteUnreachable,
    TaskStop,
    at_a_site,
    tried,
)

__all__ = [
    "MISSING_EXECUTABLE",
    "PlaywrightBrowser",
    "registry_folder",
    "shell_folder",
    "shell_in",
]

MISSING_EXECUTABLE = "Executable doesn't exist"
"""What Playwright says when the browser the lock names was never installed (M2): the one message
of the engine this module reads, and a test with an empty browsers folder holds it."""

SHELL: Final = "chromium-headless-shell"
"""The name Playwright's registry gives the Chrome Headless Shell, in its ``browsers.json``."""

PS: Final = "/bin/ps"
GONE_SECONDS: Final = 2.0
"""How long the kernel is asked whether what was killed is gone: a ``SIGKILL`` is not refused, and
what is left after it is an entry nobody has collected yet."""
LOOK_SECONDS: Final = 0.01
TEMPORARY_PROFILE: Final = "playwright_chromiumdev_profile-"
"""How Playwright names the folder of the profile it makes for a browser of one page."""
PROFILE_ARGUMENT: Final = re.compile(r"--user-data-dir=(.+?)(?= --|$)")
ALERT: Final[Mapping[str, Any]] = {"patterns": [{"urlPattern": "*", "requestStage": "Request"}]}
"""What the gate asks the browser to be told of (ADR 0064 §2): **every request of every page**,
before it leaves. On the browser and not on a page: a page that was just opened has nothing to
turn on, and nobody has to get to it first."""
CHECK: Final = "http://127.0.0.1:9/ela-gate-check"
"""The address every page asks for before its first navigation (ADR 0064 §3): one the browser
itself refuses to open — the port is one it never connects to —, so that with the alert off no
request can reach anybody, not even on this machine. With the alert on the gate is told of it,
and that is how an opening knows the gate is there before the address of a site is asked for."""
PAGE: Final = "page"
"""What the browser calls a page among the things it announces; a frame that runs by itself is
an ``iframe``, and a worker has a name of its own."""
REFUSED: Final = "Aborted"
DOWNLOAD_STARTING: Final = "Download is starting"
"""What Playwright says of a navigation that became a download (measured on 2026-11-10,
``.git/m13.13-reference/m13.13/h-door.txt``): the second message of the engine this module reads,
held by the test of a download from an address that is the file."""
FILE_FIELD: Final = "el => el instanceof HTMLInputElement && el.type === 'file'"
"""Whether an element is what a file is given to. Asked of the page, because the engine gives a
file to an ``input`` of type ``text`` without a word (measured on 2026-11-10)."""
DOOR_ENDED: Final = "completed"
"""How a request the gate does not let go fails: as one somebody gave up — the page stays where
it is, and shows no error of the browser's in its place (measured)."""
GUARDED: Final = "__ela_guarded__"
"""The mark the guard leaves on a member it holds (M13.9d, decision 93): what the rule of the
architecture reads, member by member of the ports."""
ENDED: Final = "the browser ended by itself"
"""What a step says of a browser that ended while ELA was waiting for it (M13.9d, decision 81):
its context closed, and nobody of ELA's had closed it."""
LEFT: Final = "closing left unfinished"
"""What the line of a kill names beside the processes, for a closing that had not ended even once
what it waited for was killed: left to the loop, and nothing of ELA's close waits for it (M13.9d,
decision 93)."""
UNREAD: Final = "members not read"
"""What the line of a kill on Windows names when the members of the job could not be read in time:
the kill goes on, and says it does not know whom (M13.11, ADR 0075 §8)."""
MEMBERS_SECONDS: Final = 2.0
"""How long the members of a job are read before the kill goes on without their names: inside the
limit of ADR 0072 §1."""
FOLDERS_SECONDS: Final = 10.0
"""How long the reading of the browser's temporary folder may take: a script of PowerShell."""
TEMPORARY_FOLDER: Final = r"""$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
try {
  Get-CimInstance Win32_Process -Filter "ParentProcessId={driver}" | ForEach-Object {
    if ($_.Name -eq 'chrome.exe' -and $_.CommandLine -match '--user-data-dir=(?:"([^"]+)"|(\S+))') {
      $folder = if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
      [Console]::Out.WriteLine("$($_.ProcessId)`t$folder")
    }
  }
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
"""
"""**The browser's temporary folder, read from its main process alone** (M13.11, ADR 0075 §8; the
adversary of S1 of the third part, 6): the process the driver started — parentage —, named
``chrome.exe``, and only its folder and its number leave PowerShell: never a command line, never
in a log. A renderer that rewrote its own line points nowhere: it is not the driver's child."""
KILLS_KEPT: Final = 64
"""How many openings' kills the adapter keeps for whoever has not read them yet (M13.11, ADR 0075
§7): a bound, so a kill nobody reads — the verifier's look on the Core — does not stay forever."""
DRIVER: Final = "node"
"""What a driver is called when ELA says it killed one: the binary Playwright starts it with. Said
by the adapter, which started it, and **not read from** ``ps``: a Linux kernel calls that process
by the name of its main thread — ``MainThread`` —, which names nothing to whoever reads the line
(seen on the ubuntu runner on 2026-10-10)."""


def shell_folder(environment: Mapping[str, str], system: str) -> Path | None:
    """The folder Playwright installs the shell of the lock's version into: :func:`registry_folder`
    for the shell."""
    return registry_folder(SHELL, environment, system)


def shell_in(folder: Path) -> Path | None:
    """The shell's executable in the folder :func:`shell_folder` found, if it is installed there: a
    look at a file, and nothing started."""
    found = folder.glob("chrome-headless-shell-*/chrome-headless-shell")
    return next((one for one in found if one.is_file()), None)


def registry_folder(name: str, environment: Mapping[str, str], system: str) -> Path | None:
    """The folder Playwright installs the browser ``name`` of the lock's version into — found as
    its registry finds it, never by launching anything (decision 2 of the review of 2026-09-30).

    ``PLAYWRIGHT_BROWSERS_PATH`` first — ``0`` for the folder inside the package, anything else a
    folder of its own —, then the cache folder of ``system``, named as ``platform.system()`` names
    it: the two systems the Core runs on, and ``None`` on any other — where ELA does not know where
    to look, which is not «not installed» (review of the summary, 2026-09-30, decision 1). The
    revision is the one of the ``browsers.json`` Playwright ships. The day Playwright moves the
    shell, the test of the real browser that asks Playwright where it launches from fails.
    """
    package = Path(playwright.__file__).parent / "driver" / "package"
    declared = environment.get("PLAYWRIGHT_BROWSERS_PATH")
    if declared == "0":
        registry = package / ".local-browsers"
    elif declared:
        registry = Path(declared)
    elif system == "Darwin":
        registry = Path.home() / "Library" / "Caches" / "ms-playwright"
    elif system == "Linux":
        registry = (
            Path(environment.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ms-playwright"
        )
    else:
        return None
    browsers = json.loads((package / "browsers.json").read_text(encoding="utf-8"))["browsers"]
    (revision,) = [entry["revision"] for entry in browsers if entry["name"] == name]
    return registry.absolute() / f"{name.replace('-', '_')}-{revision}"


_T = TypeVar("_T")
_LOG = logging.getLogger(__name__)


def _nobody_is_told_of_a_kill(names: tuple[str, ...]) -> None:
    """Whoever builds this adapter without saying who is told that a closing passed its limit."""


@dataclass
class _Run:
    """What one member of the port has asked of the drivers (M13.9d, ADR 0072): the processes of
    the drivers it started or used — what the guard kills when that member, cancelled, has not
    ended within the limit."""

    drivers: list[asyncio.subprocess.Process] = field(default_factory=list)
    opening: str = ""
    """The name of the opening this member is part of, when it is one (M13.11, ADR 0075 §7): what
    its limit kills is written under it."""


_RUN: contextvars.ContextVar[_Run | None] = contextvars.ContextVar("ela_browser_run", default=None)
"""The member of the port the code running now is part of: set by the guard for the task it runs
the member in, and inherited by what that task starts."""


def _used(process: asyncio.subprocess.Process | None) -> None:
    """The driver ``process`` is used by the member running now: if that member, cancelled, has
    not ended within the limit, the guard kills it."""
    run = _RUN.get()
    if run is not None and process is not None and process not in run.drivers:
        run.drivers.append(process)


def _outside_any_run(work: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
    """A task that is part of no member of the port: what lasts beyond the member that starts it
    — the task ELA's stop wakes, the deadline of a page handed to the verifier."""
    token = _RUN.set(None)
    try:
        return asyncio.create_task(work)
    finally:
        _RUN.reset(token)


def _guarded[B: PlaywrightBrowser, **P, T](
    member: Callable[Concatenate[B, P], Coroutine[Any, Any, T]],
) -> Callable[Concatenate[B, P], Coroutine[Any, Any, T]]:
    """**The guard** (M13.9d, ADR 0072): ``member`` runs in a task of its own, and a cancellation
    of whoever waits for it has a limit (:meth:`PlaywrightBrowser._within_the_limit`). A member
    called from inside another runs as it is: the outer one holds the guard. The mark it leaves,
    :data:`GUARDED`, is what the rule of the architecture reads."""

    @functools.wraps(member)
    async def guarded(self: B, /, *args: P.args, **kwargs: P.kwargs) -> T:
        if _RUN.get() is not None:
            return await member(self, *args, **kwargs)
        return await self._within_the_limit(member(self, *args, **kwargs))

    setattr(guarded, GUARDED, True)
    return guarded


def _collected(task: asyncio.Future[Any]) -> None:
    """What a task ELA stopped waiting for ended with, retrieved: nobody is told of it later."""
    if not task.cancelled():
        task.exception()


async def _whichever(*waits: Awaitable[Any]) -> None:
    """Wait for the first of ``waits`` to end, and stop waiting for the others."""
    pending = [asyncio.ensure_future(one) for one in waits]
    try:
        await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for one in pending:
            one.cancel()


@dataclass
class _Open:
    """One page, and everything that runs for it: closed together."""

    playwright: Playwright
    browser: Chromium | None
    """``None`` for a context that **is** its browser — the one of a profile that lasts (M13.9):
    closing it closes the browser."""
    context: BrowserContext
    page: Page
    refused: list[str]
    gate: _Gate
    allowed: Callable[[str], bool]
    """The boundary of the page: the function its tool handed to :meth:`PlaywrightBrowser.open`,
    asked by the gate about a request and by every use of the page about where the page is."""
    door: _Door
    """The door of the downloads of the page: closed, and telling what knocks (M13.13)."""
    driver: asyncio.subprocess.Process
    """The process of the driver of the page: what the limit of a closing kills (M13.9d)."""
    ended: asyncio.Event
    """Set when the context of the page has closed — ELA closed it, or **the browser ended by
    itself** (M13.9d, decision 81)."""
    documents: list[int | None] = field(default_factory=list)
    """The status of every document the main frame asked for, in the order they were asked: the
    last is the page's own, and ``None`` for one that never came (M13.9, decision 106)."""
    kept: asyncio.Task[None] | None = None
    looking: bool = False
    held: bool = False
    """Held by a task between two of its steps (M13.10, ADR 0065 §3): the look does not close it,
    and no deadline of this adapter's does — whoever holds it closes it."""
    tasks: set[asyncio.Task[None]] = field(default_factory=set)
    opening: str = ""
    """The name the tool chose for this opening (M13.11, ADR 0075 §7): what its closings kill is
    written under it."""
    navigation: asyncio.Event | None = None
    """The last navigation the main frame asked for (``Page.frameRequestedNavigation``), set when
    the main frame stops loading (``Page.frameStoppedLoading``): measured on 2026-11-03 on the two
    browsers, 60 navigations of 60, with the address already the last one (M13.9b)."""
    clicked: asyncio.Event | None = None
    """The navigation the last click started — asked for before the click returned, in 60 rounds
    of 60 —, ``None`` for a click that started none: what :meth:`AccountChrome.landed` waits
    for (answer 15 of the review of M13.9b's SPEC)."""
    committed: asyncio.Event = field(default_factory=asyncio.Event)
    """Set when the main frame commits a document (``Page.frameNavigated``): a navigation that
    becomes a download never does (measured on 2026-11-10) — so after the gesture of a download
    this is «it led to a page» (M13.13)."""


class PlaywrightBrowser:
    """The port :class:`~ela.ports.Browser`, with Playwright and the Chrome Headless Shell.

    ``stopping`` is ELA's stop signal (ADR 0038 §11): when it is raised every page is closed, and
    what was running raises :class:`~ela.ports.BrowserStopped` — and **from then on nothing is
    started or sent**, whenever it was raised (M13.4c). ``environment`` is what the browser
    receives, and nothing else (M6). ``kept`` is how long a page handed to the verifier may wait for
    its look — a function the composition gives, awaited once per page kept.

    ``closing`` is **the limit of a closing**, in seconds (M13.9d, ADR 0072): the composition gives
    ``BROWSER_CLOSE_GRACE_SECONDS``, and no number of its own lives here. ``killed`` is told the
    names of what a closing that passed it killed — the composition says them where ELA's close
    says its own.

    ``executable`` is **the installed Chrome of a Windows node** (M13.11, ADR 0075 §2): launched by
    ``executable_path`` — exactly the file the node looked at, never a ``channel`` —, with
    ``chromium_sandbox`` (answer 272: measured by «E2 senza account» and «E7 S1 tutto insieme»), and
    :meth:`installed` is the look at that file. ``None`` — the Core, and a node that is not
    Windows — is the Chrome Headless Shell of the lock, as before. ``ignore_default_args`` is never
    passed: it would take away the ``--user-data-dir`` Playwright gives every launch.
    """

    def __init__(
        self,
        stopping: asyncio.Event,
        *,
        environment: Mapping[str, str],
        kept: Callable[[], Awaitable[None]],
        system: str,
        closing: float,
        killed: Callable[[tuple[str, ...]], None] = _nobody_is_told_of_a_kill,
        executable: Path | None = None,
    ) -> None:
        self._stopping = stopping
        self._system = system
        self._chrome = executable
        self._environment: dict[str, str | float | bool] = dict(environment)
        self._kept = kept
        self._limit = closing
        self._told = killed
        self._pages: dict[str, _Open] = {}
        self._watching: asyncio.Task[None] | None = None
        self._closing: set[asyncio.Task[None]] = set()
        self._opening = 0
        self._settled = asyncio.Event()
        self._settled.set()
        self._drivers: weakref.WeakSet[Any] = weakref.WeakSet()
        # The question the kill asks the kernel of what it killed — «is it still there?».
        self._known: Callable[[int], bool] = _alive
        self._limits: set[asyncio.Task[None]] = set()
        """The waits that give a closing, or a cancelled member, its limit (M13.9d): apart from
        :attr:`_closing`, which holds what closes something — a close of the profile waits for
        that, and a wait for a limit is not a closing."""
        self._jobs: dict[int, WindowsJob] = {}
        """**The job of each driver, on Windows** (M13.11, ADR 0075 §8): made when the driver
        starts and before the browser is launched, so every process of the browser is born
        inside; closed only once the driver has ended."""
        self._kills: dict[str, list[str]] = {}
        """**What the closings of each opening killed, under its name** (M13.11, ADR 0075 §7):
        the tool that chose the name reads it, and takes it away, with :meth:`killed_under` — the
        names of the processes, never a command line nor a path."""
        self._doomed: dict[int, asyncio.Future[None]] = {}
        """The drivers a kill of this adapter is ending now, by pid: a second kill waits for the
        first, and never kills or names them twice."""
        self._settling = False
        """Whether ELA's close of this browser has begun (:meth:`settle`): from then on the kill is
        the grace's. The stop alone is not enough to say it (M13.4g, ADR 0098): between the two ELA
        waits for what is in flight, and a closing may be in it."""

    def _launch(self) -> dict[str, Any]:
        launched: dict[str, Any] = {
            "headless": True,
            "env": self._environment,
            "handle_sigint": False,
            "handle_sigterm": False,
            "handle_sighup": False,
        }
        if self._chrome is not None:
            launched["executable_path"] = str(self._chrome)
            launched["chromium_sandbox"] = True
        return launched

    def _refuse_if_stopping(self) -> None:
        if self._stopping.is_set():
            raise BrowserStopped("ELA is stopping: no browser is started")

    def _watch(self) -> None:
        """Close every page the moment the stop signal is raised: once per browser adapter."""
        if self._watching is None or self._watching.done():
            self._watching = _outside_any_run(self._close_all_on_stop())

    async def _close_all_on_stop(self) -> None:
        """Close every page once the stop is raised, and **do not end while anything of this
        adapter is still running** (M13.4b, decision 26): the pages in the table; the closings
        nobody waits for any more, because their caller was cancelled; and what an opening that
        was in flight when the stop was raised will close when it gets to look at the stop — it
        puts nothing in the table and no closing in the set until then, so the stop waits for it.
        No opening begins after the stop, so this ends.

        **And the waits that give a closing its limit** (M13.9d): each ends within its limit, the
        kill and the limit again. Waited for one at a time and read again after each, so that a
        closing the limit has left — out of :attr:`_closing` by then — is not waited for."""
        await self._stopping.wait()
        while self._pages or self._closing or self._opening or self._limits:
            for page in list(self._pages):
                await self.close(page)
            pending = {*self._closing, *self._limits}
            if pending:
                await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            else:
                await self._settled.wait()

    def _carried(self, work: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        """Run a closing in a task of the adapter's own, held until it ends (M13.4b): whoever
        waits for it may be cancelled — and cancelled again while it waits —, and what was
        running is closed all the same."""
        task = asyncio.create_task(work)
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)
        return task

    def _closed(
        self,
        work: Coroutine[Any, Any, None],
        drivers: Callable[[], Sequence[asyncio.subprocess.Process]],
        swept: Callable[[], None] | None = None,
        opening: str | None = None,
    ) -> asyncio.Task[None]:
        """**A closing with its limit** (M13.9d, ADR 0072): ``work`` carried (:meth:`_carried`),
        and the wait that gives it its limit **from its start** — a closing nobody cancels has one
        too. Past the limit ``drivers`` are killed with what they started, and ``swept`` takes away
        from the disk what the closing would have. Returns that wait: it ends when the closing
        does, or when the limit has done its part. ``opening`` is the name its kills are written
        under — by default the opening of the member running now, if it is one (M13.11)."""
        if opening is None:
            run = _RUN.get()
            opening = "" if run is None else run.opening
        return self._limited_by(self._carried(work), drivers, swept, opening)

    def _limited_by(
        self,
        task: asyncio.Task[Any],
        drivers: Callable[[], Sequence[asyncio.subprocess.Process]],
        swept: Callable[[], None] | None = None,
        opening: str = "",
    ) -> asyncio.Task[None]:
        waiting = _outside_any_run(self._limited(task, drivers, swept, opening))
        self._limits.add(waiting)
        waiting.add_done_callback(self._limits.discard)
        return waiting

    async def _within_the_limit(self, work: Coroutine[Any, Any, _T]) -> _T:
        """The guard's own part (M13.9d, ADR 0072): ``work`` in a task of its own, the drivers it
        starts or uses written as it goes (:func:`_used`). **When whoever waits for it is
        cancelled** — the tool's time, the stop of a task, a cancelled run —, the task is cancelled
        and given its limit (:meth:`_limited`), and the cancellation goes on as what it is: turned
        into anything else, the tool's deadline would not fire. A task already done when the
        cancellation came answers with what it did."""
        run = _Run()
        token = _RUN.set(run)
        try:
            task = asyncio.ensure_future(work)
        finally:
            _RUN.reset(token)
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            if task.done() and not task.cancelled():
                return task.result()
            task.cancel()
            await asyncio.shield(self._limited_by(task, lambda: run.drivers, opening=run.opening))
            raise

    async def _limited(
        self,
        task: asyncio.Future[Any],
        drivers: Callable[[], Sequence[asyncio.subprocess.Process]],
        swept: Callable[[], None] | None,
        opening: str = "",
    ) -> None:
        """**The limit** (M13.9d, ADR 0072). ``task`` is waited for at most the limit; past it:

        1. ``drivers`` are killed with whatever they started, by parentage (:meth:`_kill_these`) —
           and with the driver dead, every call of Playwright's in flight fails;
        2. ``swept``, disk work, once the kernel knows none of them;
        3. ``task`` is waited for at most the limit again — and past that it is **left**:
           cancelled, out of :attr:`_closing`, and named beside what was killed (:data:`LEFT`).

        What was killed, and what was left, is told — once; and **written under** ``opening``,
        when the closing is of one (M13.11, ADR 0075 §7), for the tool that chose the name."""
        await asyncio.wait({task}, timeout=self._limit)
        if not task.done() and self._settling:
            # ELA's own close kills what is left, past its grace, and says it as its own (M13.4e,
            # :meth:`settle`). The limit of a closing does not race it — **once it has begun**: ELA
            # closes its browsers after the requests in flight, and a closing that gave up its limit
            # at the stop, inside one of them, would wait for a close that waits for it (M13.4g).
            await asyncio.wait({task})
        if task.done():
            _collected(task)
            if self._system == "Windows":
                # The jobs of a healthy closing, closed once their drivers ended (S1, 3); what is
                # still alive in them is a kill, said with the others below.
                left = await self._healthy_end(drivers())
                if left:
                    self._say_killed(left)
                    if opening:
                        self._kills.setdefault(opening, []).extend(left)
            return
        killed = await self._kill_these(drivers())
        if swept is not None:
            swept()
        await asyncio.wait({task}, timeout=self._limit)
        if task.done():
            _collected(task)
        else:
            task.cancel()
            task.add_done_callback(_collected)
            if isinstance(task, asyncio.Task):
                self._closing.discard(task)
            killed = (*killed, LEFT)
        if killed:
            self._say_killed(killed)
            if opening:
                self._kills.setdefault(opening, []).extend(killed)
                # Bounded (M13.11): the kill of the verifier's look comes after the tool has read
                # its own, and on the Core nobody reads that one again — it is said on the error
                # stream as every kill of a closing. The oldest names go first.
                while len(self._kills) > KILLS_KEPT:
                    del self._kills[next(iter(self._kills))]

    async def killed_under(self, opening: str) -> tuple[str, ...]:
        """What the closings of the opening named ``opening`` killed — and taken away: the tool
        reads it once, in a ``finally``, cancelled or not (M13.11, ADR 0075 §7). Two openings never
        share it: each reads its own name."""
        return tuple(self._kills.pop(opening, ()))

    def _say_killed(self, names: tuple[str, ...]) -> None:
        """Tell who the composition said what a closing that passed its limit killed. **A
        failure of the telling is not the closing's**: said here by its type, and the closing
        ends all the same."""
        try:
            self._told(names)
        except Exception as error:  # noqa: BLE001 — whatever it raised, the kill is done
            _LOG.error(
                "a kill of a closing of the browser could not be told (%s)", type(error).__name__
            )

    async def _driver(self) -> tuple[Playwright, asyncio.subprocess.Process]:
        """Playwright's driver, started in a task of its own (M13.4b), and its process — the
        member running now uses it (:func:`_used`). An opening cancelled while the driver starts
        has nothing in its hands to stop — the process is nobody's yet —, so the start is left to
        end, and what it started is stopped then: **a closing with its limit** (M13.9d), which
        kills the process the start had begun, if it is there."""
        manager = async_playwright()
        self._drivers.add(manager)
        starting = asyncio.create_task(manager.start())
        try:
            playwright = await asyncio.shield(starting)
        except asyncio.CancelledError:
            self._closed(_stopped_once_started(starting), lambda: _running(manager))
            raise
        process = _process_of(manager)
        if process is None:
            # Where Playwright keeps the process of its driver is the one thing of its insides,
            # beside a message, this adapter reads (M13.4e): without it ELA's close could not kill
            # what was started here — so nothing is started.
            await _quietly(playwright.stop)
            raise BrowserFailed("the process of the browser's driver cannot be read")
        _used(process)
        if self._system == "Windows":
            await self._jobbed(process, playwright)
        return playwright, process

    async def _jobbed(self, process: asyncio.subprocess.Process, playwright: Playwright) -> None:
        """The driver into a job of its own, before the browser is launched (S1, 3): what the
        browser starts is born inside, and nothing leaves it. A driver that cannot be put there is
        ended — ``TerminateProcess`` on the handle asyncio holds — and nothing is launched."""
        try:
            job = await asyncio.to_thread(_a_job_for, process.pid)
        except OSError as refused:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await _quietly(playwright.stop)
            raise BrowserFailed(
                f"the browser's driver could not be put in a job of its own ({refused})"
            ) from None
        self._jobs[process.pid] = job

    def _driver_pids(self) -> list[int]:
        """The drivers this adapter started that have not ended, by pid."""
        return sorted(process.pid for process in self._running_drivers())

    def _running_drivers(self) -> list[asyncio.subprocess.Process]:
        found = (_process_of(manager) for manager in list(self._drivers))
        return [process for process in found if process is not None and process.returncode is None]

    async def settle(self, grace: Callable[[], Awaitable[None]]) -> tuple[str, ...]:
        """What ELA's close waits for (M13.4e) — the composition's contract, beside the port:
        after the stop, nothing of this adapter runs when this returns. Past ``grace`` what the
        adapter started is killed, and named. **From here on** no limit of a closing kills."""
        if not self._stopping.is_set():
            raise RuntimeError(
                "a browser is settled after ELA's stop: the stop is what closes its pages"
            )
        self._settling = True
        watching = self._watching
        if watching is None or watching.done():
            return ()
        waited = asyncio.ensure_future(grace())
        try:
            await asyncio.wait({watching, waited}, return_when=asyncio.FIRST_COMPLETED)
            if watching.done():
                return ()
            # The grace is over and something of this adapter is still in flight: a browser that
            # was told to close — the stop is the telling — and did not. Never SIGTERM first (the
            # form of ADR 0060 §7). With the pipes closed every call of Playwright's in flight
            # fails, so the task the stop woke ends, and is waited for.
            killed = await self._kill()
            await watching
            return killed
        finally:
            waited.cancel()

    async def _kill(self) -> tuple[str, ...]:
        """``SIGKILL`` to every driver this adapter started and to whatever each of them started,
        and their names: :meth:`_kill_these` of every driver that runs."""
        return await self._kill_these(self._running_drivers())

    async def _kill_these(self, drivers: Sequence[asyncio.subprocess.Process]) -> tuple[str, ...]:
        """``SIGKILL`` to ``drivers`` and to whatever each of them started, by parentage, and their
        names (M13.4e; since M13.9d of the drivers it is given, not only of all). Returns when the
        kernel knows none of them. **A driver another kill of this adapter is ending is waited
        for, and neither killed nor named again**: two limits that expire together say one kill."""
        theirs = [self._doomed[one.pid] for one in drivers if one.pid in self._doomed]
        mine = [one for one in drivers if one.returncode is None and one.pid not in self._doomed]
        ending: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        for one in mine:
            self._doomed[one.pid] = ending
        try:
            names = await self._killing(mine) if mine else ()
        finally:
            for one in mine:
                self._doomed.pop(one.pid, None)
            ending.set_result(None)
        if theirs:
            await asyncio.wait(theirs)
        return names

    async def _killing(self, drivers: Sequence[asyncio.subprocess.Process]) -> tuple[str, ...]:
        """The kill itself: a driver is ELA's child and its end is an event; a browser is its
        driver's, and is asked of the kernel. **On Windows, the job** (S1, 3)."""
        if self._system == "Windows":
            return await self._killing_the_jobs(drivers)
        table = await _processes()
        doomed: list[tuple[int, str]] = []
        for driver in drivers:
            doomed.extend(_descendants(driver.pid, table))
            doomed.append((driver.pid, DRIVER))
        # Read before the kill, from the browsers' own arguments: where each keeps its profile. A
        # browser that closes takes that folder away; one that is killed leaves it.
        profiles = await _profiles([pid for pid, _ in doomed])
        for pid, _ in doomed:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        for driver in drivers:
            await driver.wait()
        # Only once the kernel has none of what was killed is its profile taken away: a browser
        # killed a moment ago may still be writing in it (decision 58 — held by a test that asks
        # the question itself).
        await _gone([pid for pid, _ in doomed], self._known)
        for folder in profiles:
            if folder.is_dir() and not folder.is_symlink():
                await asyncio.to_thread(shutil.rmtree, folder, True)
        return tuple(name for _, name in doomed)

    async def _killing_the_jobs(
        self, drivers: Sequence[asyncio.subprocess.Process]
    ) -> tuple[str, ...]:
        """**The kill on Windows** (M13.11, ADR 0075 §8): for each driver, its members read by
        name — within :data:`MEMBERS_SECONDS`, and a reading that does not come back says
        :data:`UNREAD` and does not stop the kill —, the browser's temporary folder read from its
        main process, then ``TerminateJobObject``; a driver that never entered its job — an
        abandoned start — is ended on the handle asyncio holds. Returns once the jobs are empty, or
        :data:`GONE_SECONDS` passed; the folders go then, and the handles once each driver ended."""
        names: list[str] = []
        folders: list[Path] = []
        for driver in drivers:
            job = self._jobs.get(driver.pid)
            if job is None:
                with contextlib.suppress(ProcessLookupError):
                    driver.kill()
                names.append(DRIVER)
                continue
            members: tuple[Any, ...] = ()
            try:
                members = await asyncio.wait_for(asyncio.to_thread(job.members), MEMBERS_SECONDS)
                names.extend(member.name for member in members)
            except (OSError, TimeoutError):
                names.append(UNREAD)
            folders.extend(await _temporary_of(driver.pid, {member.pid for member in members}))
            with contextlib.suppress(OSError):
                job.terminate()
        for driver in drivers:
            await driver.wait()
        await self._emptied([self._jobs[one.pid] for one in drivers if one.pid in self._jobs])
        for driver in drivers:
            self._release(driver)
        for folder in folders:
            await asyncio.to_thread(shutil.rmtree, folder, True)
        return tuple(names)

    async def _emptied(self, jobs: Sequence[WindowsJob]) -> None:
        """Wait until no process of ``jobs`` is alive, for no longer than :data:`GONE_SECONDS`."""
        deadline = asyncio.get_running_loop().time() + GONE_SECONDS
        while asyncio.get_running_loop().time() < deadline:
            try:
                if all(job.active() == 0 for job in jobs):
                    return
            except OSError:
                return
            await asyncio.sleep(LOOK_SECONDS)

    def _release(self, driver: asyncio.subprocess.Process) -> None:
        """Close the job of an ended driver: **never before the driver's end** — closing it after
        ``_shut`` and before the driver left would turn a healthy closing into a kill (ADR 0070
        §4: the driver alive 20.5–37.6 ms after ``_shut``)."""
        job = self._jobs.pop(driver.pid, None)
        if job is not None:
            job.close()

    async def _healthy_end(self, drivers: Sequence[asyncio.subprocess.Process]) -> tuple[str, ...]:
        """**After a healthy closing on Windows** (S1, 3): each driver awaited to its end, its job
        read — a member still alive after a healthy closing **is a kill**, said as the others
        (ADR 0072 §5) —, then closed."""
        names: list[str] = []
        for driver in drivers:
            job = self._jobs.get(driver.pid)
            if job is None:
                continue
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(driver.wait(), GONE_SECONDS)
            # **What leaves by itself within the grace is no kill** (M13.11, answer 324 (c); ADR
            # 0075 §8, revised): Chrome starts programs of its own, and the job waits the grace of
            # the adapter for them before it reads who is left.
            await emptied_by_itself(job, self._limit)
            try:
                left = await asyncio.wait_for(asyncio.to_thread(job.members), MEMBERS_SECONDS)
            except (OSError, TimeoutError):
                left = ()
            if left or driver.returncode is None:
                names.extend(member.name for member in left)
                if driver.returncode is None:
                    names.append(DRIVER)
                with contextlib.suppress(OSError):
                    job.terminate()
                await driver.wait()
                await self._emptied([job])
            self._release(driver)
        return tuple(names)

    async def _dropped(self, token: str, playwright: Playwright) -> None:
        """What an opening started and will not hand over: the page, if it reached the table, and
        the driver in any case."""
        await self.close(token)
        await _quietly(playwright.stop)

    def _translated(self, error: BaseException) -> BaseException:
        if isinstance(error, BrowserError):
            return error
        if self._stopping.is_set():
            return BrowserStopped("ELA is stopping: the browser was closed")
        if isinstance(error, PlaywrightError):
            return BrowserFailed(type(error).__name__)
        return error

    async def installed(self) -> bool:
        """Whether the shell's executable is where Playwright would launch it from: a look at a
        file, and nothing started — the launch that does the work says the rest. **With an
        installed Chrome** (M13.11), the look at that file: there, a file, neither a link nor a
        reparse point (:func:`~ela.infrastructure.machine.chrome.launchable`)."""
        self._refuse_if_stopping()
        if self._chrome is not None:
            return await asyncio.to_thread(launchable, self._chrome) is None
        folder = shell_folder(os.environ, self._system)
        if folder is None:
            raise BrowserUnsupported(self._system)
        return shell_in(folder) is not None

    @_guarded
    async def open(
        self,
        address: str,
        allowed: Callable[[str], bool],
        stop: TaskStop,
        opening: str = "",
    ) -> Opened:
        run = _RUN.get()
        if run is not None:
            run.opening = opening
        self._refuse_if_stopping()
        self._watch()
        # In flight from here to its end, whatever the end: the stop does not call itself done
        # with the browser while an opening may still have something to close (decision 26).
        self._opening += 1
        self._settled.clear()
        try:
            return await self._opened(address, allowed, stop, opening)
        finally:
            self._opening -= 1
            if not self._opening:
                self._settled.set()

    async def _made(
        self,
        playwright: Playwright,
        driver: asyncio.subprocess.Process,
        token: str,
        allowed: Callable[[str], bool],
        opening: str = "",
    ) -> _Open:
        """A page of a browser just started, in the table under ``token``, **and nothing asked of
        any site yet**: its gate on and proved, the door of its downloads closed and telling, the
        words of its navigations heard. What :meth:`open` navigates, and what a download from an
        address navigates with the door open (M13.13)."""
        try:
            browser, context = await self._begun(playwright)
        except PlaywrightError as error:
            if MISSING_EXECUTABLE in str(error):
                raise BrowserNotInstalled("the browser ELA uses is not installed") from None
            raise
        context.set_default_timeout(0)
        context.set_default_navigation_timeout(0)
        # The end of the browser, heard (M13.9d, decision 81): its context closes when the browser
        # dies, on the two browsers — measured, a few milliseconds after a SIGKILL, with a call of
        # the door still without an answer. And when ELA closes it, which is the same to whoever
        # waits.
        ended = asyncio.Event()
        context.on("close", lambda _closed: ended.set())
        refused: list[str] = []
        page = await self._paged(context)
        try:
            gate = await self._gated(context, page, allowed, refused)
            door = await self._doored(context, gate, ended)
        except BrowserError:
            raise
        except Exception as error:
            if self._stopping.is_set():
                raise  # said by the caller as what it is: ELA was stopping
            # Whatever it was, the gate is not there: nothing is asked of any site, and the
            # step says which part of the browser failed.
            raise BrowserFailed(
                f"the gate of the browser could not be turned on ({type(error).__name__})"
            ) from None
        await self._proved(page, gate)
        documents: list[int | None] = []
        page.on("request", lambda request: _asked(documents, request, page))
        page.on("response", lambda response: _answered(documents, response, page))
        made = _Open(
            playwright,
            browser,
            context,
            page,
            refused,
            gate,
            allowed,
            door,
            driver,
            ended,
            documents,
            opening=opening,
        )
        self._pages[token] = made
        await self._navigations_of(made)
        return made

    async def _opened(
        self, address: str, allowed: Callable[[str], bool], stop: TaskStop, opening: str = ""
    ) -> Opened:
        playwright, driver = await self._driver()
        token = uuid4().hex
        try:
            made = await self._made(playwright, driver, token, allowed, opening)
            page, gate, refused = made.page, made.gate, made.refused
            # The last instant before the site sees anything (M6.3c, ADR 0054 §3): a stopped task
            # leaves here with ToolStopped, and the page and its browser are closed below. **No
            # use of the page stands between the check of the gate and this navigation**
            # (ADR 0064 §3). **Asked right before it** (M13.11, the stop; ADR 0080): on the Core
            # the wait is already done, on a node it is the question to the Core — here and not in
            # the tool, so that no await of ELA's stands between the answer and the listening.
            await stop.asked(NAVIGATION)
            stop.listen(NAVIGATION)
            # And ELA's own stop, looked at again now that the page is in the table (M13.4c): a
            # stop raised while the browser was starting woke the task that closes every page
            # before this page was there to be closed. Whoever puts a page in the table after the
            # stop closes it — below. No wait stands between this look and the navigation.
            self._refuse_if_stopping()
            try:
                response = await page.goto(address, wait_until="load")
            except PlaywrightError as error:
                if refused:
                    return Opened(page=token, status=None, address=page.url, left=refused[0])
                if self._stopping.is_set():
                    raise
                if gate.broken:
                    raise BrowserFailed(UNJUDGED) from None
                raise SiteUnreachable(type(error).__name__) from None
            # The page that was opened is asked where it is, like every use of it after
            # (ADR 0064 §4): what this returns — its address, the status of its document — is
            # said of a page inside the boundary, or not said.
            address, _ = await self._within(self._pages[token])
            return Opened(
                page=token,
                status=None if response is None else response.status,
                address=address,
                left=refused[0] if refused else None,
            )
        except asyncio.CancelledError:
            # The tool's deadline, or a cancelled run: close what was started, and let the
            # cancellation be what it is — turned into anything else, the deadline would not fire.
            await asyncio.shield(self._closed(self._dropped(token, playwright), lambda: [driver]))
            raise
        except Exception as error:
            await asyncio.shield(self._closed(self._dropped(token, playwright), lambda: [driver]))
            raise self._translated(error) from None

    async def _begun(self, playwright: Playwright) -> tuple[Chromium | None, BrowserContext]:
        """The browser of one page and its context: the shell, launched, and an empty context of
        its own. The seam of the adapter of the profile (M13.9), which launches another binary on
        a folder that lasts."""
        browser = await playwright.chromium.launch(**self._launch())
        context = await browser.new_context(accept_downloads=False, service_workers="block")
        return browser, context

    async def _paged(self, context: BrowserContext) -> Page:
        """The page of a context that has none yet."""
        return await context.new_page()

    async def _attached(self, context: BrowserContext) -> CDPSession:
        """A session of the browser's own, beside Playwright's: where the gate is told of every
        request. Not a page's: a page that is opened later would have none."""
        browser = context.browser
        if browser is None:
            raise BrowserFailed("the browser of the page cannot be reached: no gate, no page")
        return await browser.new_browser_cdp_session()

    async def _gated(
        self,
        context: BrowserContext,
        page: Page,
        allowed: Callable[[str], bool],
        refused: list[str],
    ) -> _Gate:
        """The gate of ``page``, turned on: from here every request of every page of this
        browser waits for it."""
        session = await self._attached(context)
        own = await context.new_cdp_session(page)
        main = _frames_in((await own.send("Page.getFrameTree"))["frameTree"])[0]
        gate = _Gate(session, own, context, page, main, allowed, self._stopping, refused)
        await gate.on()
        return gate

    async def _doored(self, context: BrowserContext, gate: _Gate, ended: asyncio.Event) -> _Door:
        """The door of the downloads of the page, **closed and telling** (M13.13, ADR 0066): a
        session of the browser's own beside the gate's, as the door was measured, told which
        context the page is in by the browser itself."""
        session = await self._attached(context)
        targets = (await session.send("Target.getTargets"))["targetInfos"]
        (inside,) = [one["browserContextId"] for one in targets if one["targetId"] == gate.main]
        door = _Door(session, str(inside), ended)
        await door.shut()
        return door

    async def _proved(self, page: Page, gate: _Gate) -> None:
        """Ask for :data:`CHECK`, which the browser itself would refuse, and see that the gate
        was told of it (ADR 0064 §3): a gate that is told of nothing would be told of nothing of
        the site either, and the opening fails closed before any address of the site is asked
        for. With the alert on and nobody told, the request stays paused and this does not
        return: the tool's own time ends the step, and the page is closed like any other."""
        gate.proving = True
        try:
            with contextlib.suppress(PlaywrightError):
                await page.goto(CHECK, wait_until="commit")
        finally:
            gate.proving = False
        if not gate.checked:
            raise BrowserFailed(
                "the gate of the browser is not told of its requests: no address was asked for"
            )

    async def _looked(
        self, opened: _Open, selector: str | None, expect: str | None, seconds: float
    ) -> Glanced:
        """The verifier's one look: what this browser says of a page — and whether the page is
        the browser's own, for an address the site did not answer at (M13.9b)."""
        glanced = await _look(opened, selector, expect, seconds)
        _, unanswered = await self._place(opened)
        return replace(glanced, unanswered=unanswered)

    def _page(self, page: str) -> _Open:
        """The page, to be used. **Not once ELA is stopping** (M13.4c): a page the stop has not
        closed yet is in the table still, and a gesture asked of it then would leave."""
        if self._stopping.is_set():
            raise BrowserStopped("ELA is stopping: the browser was closed")
        found = self._pages.get(page)
        if found is None:
            raise PageGone("no page of ELA's has this identifier any more")
        _used(found.driver)
        return found

    async def _within(self, opened: _Open, *, made: bool = False) -> tuple[str, str | None]:
        """**The one predicate** (ADR 0064 §4): the boundary of the page, asked where the page is.
        Before a use, which then does not take place; and once it is made — ``made`` —, when what
        was read is thrown away. A gate whose judge raised has let nothing go, and says so here
        — **before a use, never after one**: a gesture whose own request the judge raised on was
        made, returns as made, and it is the next use that says the browser failed, with that
        gesture counted.

        **Where the page is, is where the browser tried to go** when the page is its own (M13.9b,
        ADR 0066): :meth:`_place`. What it returns — the address asked about, and the address the
        site did not answer at — is said of a page inside the boundary."""
        if opened.gate.broken and not made:
            raise BrowserFailed(UNJUDGED)
        address, unanswered = await self._place(opened)
        if not opened.allowed(address):
            raise LeftSite(address, made=made)
        return address, unanswered

    async def _place(self, opened: _Open) -> tuple[str, str | None]:
        """Where the page is, as the boundary is asked about it, and the address the site did not
        answer at — ``None`` for a page that is not the browser's own (M13.9b, ADR 0066).

        A page of a site costs nothing more: its address as this adapter knows it. **A page at no
        site** — the browser's own page, ``about:blank``, a ``blob:`` — costs one call: the main
        frame as the browser says it now, and its ``unreachableUrl``, which only the browser's own
        page carries (measured on 2026-11-02, :func:`~ela.ports.tried`). A browser that cannot say
        is a browser that failed: **in doubt nothing of the page is told**."""
        address = _where(opened.page)
        if at_a_site(address):
            return address, None
        try:
            tree = await opened.gate.frame_tree()
        except Exception:  # noqa: BLE001 — whatever it was, where the page is was not said
            if self._stopping.is_set():
                raise BrowserStopped("ELA is stopping: the browser was closed") from None
            raise BrowserFailed("the browser could not say where its page is") from None
        unreachable = tree["frameTree"]["frame"].get("unreachableUrl") or None
        placed = tried(address, unreachable)
        return placed, (placed if placed != address else None)

    async def _navigations_of(self, opened: _Open) -> None:
        """Listen, on the session of the page the gate keeps, for the two words of the main frame
        that tell a navigation (answer 15 of the review of M13.9b's SPEC; measured on
        2026-11-03): its start, asked for, and its end, the main frame stopped loading — committed
        or failed."""

        def requested(event: Mapping[str, Any]) -> None:
            if event.get("frameId") == opened.gate.main:
                opened.navigation = asyncio.Event()

        def stopped(event: Mapping[str, Any]) -> None:
            if event.get("frameId") == opened.gate.main and opened.navigation is not None:
                opened.navigation.set()

        def committed(event: Mapping[str, Any]) -> None:
            frame = event.get("frame", {})
            if frame.get("id") == opened.gate.main and "parentId" not in frame:
                opened.committed.set()

        await opened.gate.listen(
            {
                "Page.frameRequestedNavigation": requested,
                "Page.frameStoppedLoading": stopped,
                "Page.frameNavigated": committed,
            }
        )

    async def _on(self, page: str, action: Callable[[_Open], Awaitable[_T]]) -> _T:
        """A use of a page: the predicate, the use, the predicate again."""
        opened = self._page(page)
        await self._within(opened)
        try:
            done = await action(opened)
        except PlaywrightError as error:
            if page not in self._pages and not self._stopping.is_set():
                raise PageGone("the page was closed while ELA was using it") from None
            raise self._translated(error) from None
        await self._within(opened, made=True)
        return done

    @_guarded
    async def count(self, page: str, selector: str) -> int:
        return await self._on(page, lambda opened: opened.page.locator(selector).count())

    @_guarded
    async def appeared(self, page: str, selector: str) -> int:
        """The engine's own wait, **strict**, on the selector itself (M13.10, measures (a) and (g)
        of its SPEC): it ends when the selector finds one visible element, and raises at once when
        it finds several — then the count says how many. It looks at the page at intervals of its
        own, up to half a second: an element is seen at most about half a second after it is
        there. No timeout here: the tool's time is the one."""

        async def wait(opened: _Open) -> int:
            element = opened.page.locator(selector)
            try:
                await element.wait_for(state="visible", timeout=0)
            except PlaywrightError:
                found = await element.count()
                if found > 1:
                    return found
                raise
            return await element.count()

        return await self._on(page, wait)

    @_guarded
    async def field(self, page: str, selector: str) -> Field:
        async def read(opened: _Open) -> Field:
            element = opened.page.locator(selector)
            declared = await element.get_attribute("type") or ""
            autocomplete = await element.get_attribute("autocomplete") or ""
            return Field(type=declared.lower(), autocomplete=autocomplete.lower())

        return await self._on(page, read)

    @_guarded
    async def fill(self, page: str, selector: str, value: str) -> None:
        await self._on(page, lambda opened: opened.page.locator(selector).fill(value))

    @_guarded
    async def click(self, page: str, selector: str) -> None:
        """The click, and **which navigation it started**: the one the main frame asked for
        before the click returned — measured, 60 rounds of 60 —, or none (M13.9b)."""

        async def clicked(opened: _Open) -> None:
            opened.navigation = None
            await opened.page.locator(selector).click()
            opened.clicked = opened.navigation

        await self._on(page, clicked)

    @_guarded
    async def text(self, page: str, selector: str | None) -> str:
        return await self._on(
            page, lambda opened: opened.page.locator(selector or "body").inner_text()
        )

    @_guarded
    async def title(self, page: str) -> str:
        return await self._on(page, lambda opened: opened.page.title())

    @_guarded
    async def left(self, page: str) -> str | None:
        opened = self._page(page)
        await self._within(opened)
        return opened.refused[-1] if opened.refused else None

    @_guarded
    async def unanswered(self, page: str) -> str | None:
        """The address the site did not answer at, when the page is the browser's own (M13.9b):
        the boundary asked before, and nothing of the page read."""
        opened = self._page(page)
        _, unanswered = await self._within(opened)
        return unanswered

    async def another(self, page: str) -> AnotherPage | None:
        opened = self._pages.get(page)
        return None if opened is None else opened.gate.another

    async def refused_download(self, page: str) -> str | None:
        opened = self._pages.get(page)
        return None if opened is None else opened.door.refused

    @_guarded
    async def give(self, page: str, selector: str, file: GivenFile) -> None:
        """The bytes and the name, to an ``input`` of type ``file`` and to nothing else — asked
        of the page, because the engine would give a file to a text field without a word. **From
        the instant before the file is given the page holds a file**: its gate lets it ask
        nothing of another origin (:meth:`_Gate.holds_a_file`)."""

        async def given(opened: _Open) -> None:
            element = opened.page.locator(selector)
            if not await element.evaluate(FILE_FIELD):
                raise BrowserFailed("not an input of type file: nothing was given to the page")
            opened.gate.holds_a_file()
            await element.set_input_files(
                {"name": file.name, "mimeType": file.type, "buffer": file.data}
            )

        await self._on(page, given)

    @_guarded
    async def download(self, page: str, selector: str, stop: TaskStop, into: str) -> Downloaded:
        """A use of the page: the boundary asked before, and again once the download ended —
        and **what was downloaded on a page that ended elsewhere meanwhile is thrown away**, as
        what was read there is (ADR 0064 §4)."""
        written: list[Path] = []

        async def clicked(opened: _Open) -> Downloaded | _NotStarted:
            async def click() -> bool:
                await opened.page.locator(selector).click()
                return True

            got = await self._downloaded(opened, click, stop, into, _nobody_waits_for_the_arrival)
            if isinstance(got, Downloaded):
                written.append(Path(into) / got.name)
            return got

        try:
            got = await self._on(page, clicked)
        except BaseException:
            for left in written:
                with contextlib.suppress(OSError):
                    left.unlink()
            raise
        if isinstance(got, _NotStarted):
            raise DownloadNotStarted("the click started no download", left=got.left)
        return got

    @_guarded
    async def downloaded_from(
        self,
        address: str,
        allowed: Callable[[str], bool],
        stop: TaskStop,
        into: str,
        arrived: Callable[[], None],
    ) -> Downloaded:
        self._refuse_if_stopping()
        self._watch()
        self._opening += 1
        self._settled.clear()
        try:
            return await self._fetched(address, allowed, stop, into, arrived)
        finally:
            self._opening -= 1
            if not self._opening:
                self._settled.set()

    async def _fetched(
        self,
        address: str,
        allowed: Callable[[str], bool],
        stop: TaskStop,
        into: str,
        arrived: Callable[[], None],
    ) -> Downloaded:
        """A page of its own, the navigation to ``address`` made with the door open, and the
        page closed before this returns — whatever it returns or raises, **and once** (M13.4g, ADR
        0098): whoever is cancelled while it closes waits for that closing. A second one, on the
        profile, would wait for the first and be waited for by it (criterion 28)."""
        playwright, driver = await self._driver()
        token = uuid4().hex
        got: Downloaded | _NotStarted | None = None
        closing: asyncio.Task[None] | None = None

        def closed() -> asyncio.Future[None]:
            nonlocal closing
            if closing is None:
                closing = self._closed(self._dropped(token, playwright), lambda: [driver])
            return asyncio.shield(closing)

        try:
            made = await self._made(playwright, driver, token, allowed)

            async def navigate() -> bool:
                try:
                    await made.page.goto(address, wait_until="commit")
                except PlaywrightError as error:
                    if made.refused or DOWNLOAD_STARTING in str(error):
                        return True  # the gate refused, or a download begins: said by the wait
                    if self._stopping.is_set():
                        raise
                    if made.gate.broken:
                        raise BrowserFailed(UNJUDGED) from None
                    raise SiteUnreachable(type(error).__name__) from None
                return False  # a document was committed: the address answered a page

            got = await self._downloaded(made, navigate, stop, into, arrived)
            if isinstance(got, _NotStarted):
                raise DownloadNotStarted("the address answered a page, not a file", left=got.left)
            # A download that succeeded stays so, whatever its closing meets: within the limit,
            # or past it with the driver killed — and said (M13.9d, decision 93).
            await closed()
            return got
        except asyncio.CancelledError:
            if isinstance(got, Downloaded):
                _nobody_takes(Path(into) / got.name)
            await closed()
            raise
        except Exception as error:
            await closed()
            raise self._translated(error) from None

    async def _downloaded(
        self,
        opened: _Open,
        gesture: Callable[[], Awaitable[bool]],
        stop: TaskStop,
        into: str,
        arrived: Callable[[], None],
    ) -> Downloaded | _NotStarted:
        """**The door, open for one gesture** (M13.13, ADR 0066; measures (c) and (g) of M13.10).

        Opened on ``into`` — the browser writes there under a name of its own —, then the stop is
        listened to and the gesture made, with no wait between the two; the door closes itself at
        the first word of progress of the first download the browser announces, and that download
        is awaited to its end as an event. **No time of this adapter's**: the tool's is the one —
        and the closing of the door after it has the limit of a closing (M13.9d, ADR 0072).

        What the gesture led to is told by what the browser says next (measured on 2026-11-10): a
        download is announced after the gesture returns, and a navigation that becomes one never
        commits a document — so the main frame committing one is «a page, not a file»; and a
        document the gate refused is the site sending the browser elsewhere. Whatever way this
        ends, the door is closed again; and a download that did not end completed is cancelled,
        and what carries its name in the folder taken away — that, and nothing by resemblance.

        ``arrived`` is called with the file whole and the door still to close (M13.4g, ADR 0098).
        **Cancelled while the door closes**, the file goes too: nobody will know its name."""
        door, gate = opened.door, opened.gate
        opened.committed.clear()
        gate.turned_away.clear()
        seen = len(opened.refused)
        await door.open_on(into)
        ended = False
        try:
            # The tool's point (M6.3c, ADR 0054 §3): a task stopped by now leaves here with
            # ToolStopped, the door closed below and nothing clicked. No wait between this look,
            # the look at ELA's own stop, and the gesture.
            stop.listen(DOWNLOAD_GESTURE)
            self._refuse_if_stopping()
            if not await gesture():
                return _NotStarted(None)
            await self._first_of(opened, door.begun, opened.committed, gate.turned_away)
            if not door.begun.is_set():
                left = opened.refused[seen] if len(opened.refused) > seen else None
                return _NotStarted(left)
            state = await self._stopped_or(opened, door.ended)
            if state != DOOR_ENDED:
                raise BrowserFailed("the download was interrupted before its end")
            arrived()  # before ``ended``: one that raised leaves a download nobody has
            ended = True
            return Downloaded(door.asked)
        finally:
            # The door's closing has its limit (M13.9d): past it the driver of the page is killed,
            # and what the browser had announced for the gesture is taken away from the disk all
            # the same, by identifier (decision 91).
            closing = self._closed(
                door.done(Path(into), kept=ended), lambda: [opened.driver], door.swept
            )
            try:
                await asyncio.shield(closing)
            except asyncio.CancelledError:
                if ended:
                    _nobody_takes(Path(into) / door.asked)
                raise

    async def _first_of(self, opened: _Open, *events: asyncio.Event) -> None:
        """Wait for the first of ``events`` — or for ELA's stop, or for **the end of the browser**
        (M13.9d, decision 81), each said as what it is: a browser that died sends no event any
        more, and the step ends now, not at the tool's time."""
        waits = [
            asyncio.ensure_future(one.wait()) for one in (*events, self._stopping, opened.ended)
        ]
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for one in waits:
                one.cancel()
        if self._stopping.is_set():
            raise BrowserStopped("ELA is stopping: the browser was closed")
        if not any(one.is_set() for one in events):
            raise BrowserFailed(ENDED)

    async def _stopped_or(self, opened: _Open, ended: asyncio.Future[str]) -> str:
        """How a download ended — or ELA's stop, or the end of the browser, said as what it is."""
        halted = asyncio.ensure_future(self._stopping.wait())
        gone = asyncio.ensure_future(opened.ended.wait())
        either: set[asyncio.Future[Any]] = {ended, halted, gone}
        try:
            await asyncio.wait(either, return_when=asyncio.FIRST_COMPLETED)
        finally:
            halted.cancel()
            gone.cancel()
        if not ended.done():
            if self._stopping.is_set():
                raise BrowserStopped("ELA is stopping: the browser was closed")
            raise BrowserFailed(ENDED)
        return ended.result()

    async def keep(self, page: str) -> None:
        opened = self._pages.get(page)
        if opened is not None:
            opened.kept = _outside_any_run(self._expire(page))

    async def _expire(self, page: str) -> None:
        """The last defence: a page handed to the verifier and never looked at is closed."""
        await self._kept()
        opened = self._pages.get(page)
        if opened is not None and not opened.looking:
            # This task is the deadline: the close, which runs in a task of the guard's, is not
            # to cancel it (M13.9d).
            opened.kept = None
            await self.close(page)

    @_guarded
    async def glance(
        self,
        page: str,
        *,
        selector: str | None,
        expect: str | None,
        seconds: float,
        looked: Callable[[], None],
    ) -> Glanced:
        opened = self._page(page)
        opened.looking = True
        if opened.kept is not None:
            opened.kept.cancel()
        try:
            return await self._on(
                page, lambda found: self._looked(found, selector, expect, seconds)
            )
        finally:
            try:
                looked()
            finally:
                opened.looking = False
                if not opened.held:
                    await self.close(page)

    async def hold(self, page: str) -> None:
        """The page is a task's between two of its steps (M13.10, ADR 0065 §3): the deadline a
        :meth:`keep` started stops, and the look will not close it."""
        opened = self._pages.get(page)
        if opened is None:
            return
        opened.held = True
        if opened.kept is not None:
            opened.kept.cancel()
            opened.kept = None

    @_guarded
    async def resume(self, page: str, allowed: Callable[[str], bool]) -> Opened:
        """A held page, taken back with the boundary of the step that continues — in the gate,
        which judges every request of the browser from now on, and in every use after —, and
        asked where it is (measure (g) of M13.10's SPEC: a navigation toward the new site leaves,
        one toward the old does not). What the gate refused while nobody used the page is handed
        over once, as :attr:`Opened.waited`, and is not the step's: :meth:`left` starts again."""
        opened = self._page(page)
        opened.held = False
        opened.allowed = allowed
        opened.gate.rebound(allowed)
        waited = opened.refused[-1] if opened.refused else None
        del opened.refused[:]
        address, _ = await self._within(opened)
        return Opened(
            page=page,
            status=opened.documents[-1] if opened.documents else None,
            address=address,
            left=None,
            waited=waited,
        )

    @_guarded
    async def where(self, page: str) -> str | None:
        opened = self._pages.get(page)
        if opened is None:
            return None
        _used(opened.driver)
        try:
            address, _ = await self._place(opened)
        except BrowserError:
            return _where(opened.page)
        return address

    @_guarded
    async def close(self, page: str) -> None:
        opened = self._pages.pop(page, None)
        if opened is None:
            return
        if opened.kept is not None and opened.kept is not asyncio.current_task():
            opened.kept.cancel()
        _used(opened.driver)
        await asyncio.shield(
            self._closed(_shut(opened), lambda: [opened.driver], opening=opened.opening)
        )


def _nobody_waits_for_the_arrival() -> None:
    """With a click the page is the tool's to close, outside its time (M13.4g, ADR 0098): the word
    of the arrival has nobody to reach. The door still closes inside it: one that never answers is
    the tool's ``browser.timeout``, and the file goes (:func:`_nobody_takes`)."""


def _nobody_takes(file: Path) -> None:
    """A download that is whole, and whose name nobody will know: whoever asked for it was
    cancelled while the door or the page closed. Taken away — by the name the browser gave it, as
    everything ELA takes away of a download (M13.4g, ADR 0098)."""
    with contextlib.suppress(OSError):
        file.unlink()


UNJUDGED: Final = "the boundary could not be asked about a request of the page: nothing was sent"
"""What a step says when whoever judges a request raised: the request was made to fail."""


def _where(page: Page) -> str:
    """Where the page is: the address of its main frame **as this adapter knows it** — the last
    the driver told it, with no call more. It can be an instant behind the browser, and the
    page can move between this and the use: it is the second look (ADR 0064 §4)."""
    return page.url


def _frames_in(tree: Mapping[str, Any]) -> list[str]:
    """The ids of the frames of a tree as the browser gives it, the root first."""
    found = [str(tree["frame"]["id"])]
    for child in tree.get("childFrames", ()):
        found.extend(_frames_in(child))
    return found


@dataclass(frozen=True, slots=True)
class _NotStarted:
    """The gesture led to no download: to a page — or, with ``left``, to a document the gate
    refused."""

    left: str | None


_DoorState = Literal["open", "closing", "closed"]


class _Door:
    """The door of the downloads of one page (M13.13, ADR 0066): **closed, and telling**.

    A session of the browser's own protocol beside the gate's, as the door was measured (M13.10,
    measures (c) and (g)), tells the browser what to do with a download of the page's context —
    and only two things are ever said (architecture rule 73):

    * ``deny``, from the opening of the page and at every other instant: nothing is written, and
      the browser still **announces** what knocked — its address is kept (:attr:`refused`);
    * ``allowAndName`` on one folder, for one gesture (:meth:`open_on`): the browser writes there
      under a name of its own, which the site does not choose. Never ``allow``, which uses the
      site's name and overwrites in silence (measured).

    **It closes itself at the first word of progress of the first download announced while it is
    open**: the one instant that was usable — closed at the announcement the download asked for is
    cancelled, closed later a second one the site starts is written too (measured, 80 of 80 and 20
    of 20). What is announced beside the first while the door is open is not the step's: it is
    kept apart, cancelled and taken away with what carries its name.

    **It says itself closed at the browser's answer to its deny, not when it sends it** (M13.13b,
    ADR 0070): open, closing, closed. The browser can write a file before the door has heard its
    announcement (measured), and what it announced before it was told to deny is heard before
    that answer — the messages of a session come in the order the browser sends them. While the
    deny travels the door is closing, and what is announced then is still the gesture's, or beside
    it, and is taken away; what is announced after the answer is refused. **One deny for one
    closing**: a closing on its way is awaited, never told again.

    **The end of the browser ends its wait** (M13.9d, ADR 0072): ``ended`` is the end of its
    context. Playwright 1.63.0 leaves without an answer a call in flight on a session of the
    browser when the browser dies (measured), so the door stops waiting for its deny then; a call
    sent after the end fails at once (measured), and is not waited for. **What it takes away it
    takes from the disk alone** (:meth:`swept`), which the limit of a closing does too once it has
    killed the browser.
    """

    def __init__(self, session: CDPSession, context: str, ended: asyncio.Event) -> None:
        self._session = session
        self._context = context
        self._ended = ended
        self._folder: Path | None = None
        self._kept = False
        self._state: _DoorState = "closed"
        self._shutting: set[asyncio.Future[None]] = set()
        self._others: list[str] = []
        self.refused: str | None = None
        """The address of the first download the page started that no step asked for."""
        self.asked = ""
        """The name the browser gave the download the gesture started — its file in the folder."""
        self.begun = asyncio.Event()
        self.ended: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        session.on("Browser.downloadWillBegin", self._announced)
        session.on("Browser.downloadProgress", self._progressed)

    async def shut(self) -> None:
        """Closed: nothing is written, and what knocks is announced."""
        await self._session.send(
            "Browser.setDownloadBehavior",
            {"behavior": "deny", "browserContextId": self._context, "eventsEnabled": True},
        )

    def _close(self) -> None:
        """Close the door if it is open: closing now, one deny on its way, closed at its answer."""
        if self._state != "open":
            return
        self._state = "closing"
        shutting = asyncio.ensure_future(self._closed())
        self._shutting.add(shutting)
        shutting.add_done_callback(self._shutting.discard)

    async def _closed(self) -> None:
        try:
            await _quietly(self.shut)
        finally:
            self._state = "closed"

    async def open_on(self, into: str) -> None:
        """Open on ``into``, for the gesture that follows."""
        self.asked, self._others = "", []
        self._folder, self._kept = Path(into), False
        self.begun = asyncio.Event()
        self.ended = asyncio.get_running_loop().create_future()
        await self._session.send(
            "Browser.setDownloadBehavior",
            {
                "behavior": "allowAndName",
                "browserContextId": self._context,
                "downloadPath": into,
                "eventsEnabled": True,
            },
        )
        self._state = "open"

    def _announced(self, event: Mapping[str, Any]) -> None:
        name = str(event.get("guid", ""))
        if self._state != "closed" and not self.asked:
            self.asked = name
            self.begun.set()
            return
        if self._state != "closed":
            self._others.append(name)
        self.refused = self.refused or str(event.get("url", ""))

    def _progressed(self, event: Mapping[str, Any]) -> None:
        if not self.asked or event.get("guid") != self.asked:
            return
        # The first word of progress of the download the gesture started: the door closes now.
        self._close()
        state = str(event.get("state", ""))
        if state != "inProgress" and not self.ended.done():
            self.ended.set_result(state)

    async def done(self, folder: Path, *, kept: bool) -> None:
        """The gesture is over, whatever way: the door closed — at the browser's answer —, what
        was announced beside the download cancelled and taken away, and the download itself too
        unless it is ``kept``. **With a browser that ended** the answer is not waited for: what was
        announced is taken from the disk all the same (M13.9d)."""
        self._folder, self._kept = folder, kept
        self._close()
        if self._shutting:
            await _whichever(asyncio.wait(self._shutting), self._ended.wait())
        for name in self._gone():
            await _quietly(functools.partial(self._cancelled, name))
        self.swept()

    def _gone(self) -> list[str]:
        """What the browser announced for the gesture that does not stay: what was announced
        beside it, and the download itself unless it is kept."""
        return [*self._others, *(() if self._kept or not self.asked else (self.asked,))]

    def swept(self) -> None:
        """What the browser announced for the gesture and does not stay, taken away from the
        folder **by identifier** — the name the browser gave it, and that name while it arrives —
        and **never by resemblance**: a file of somebody else's that ends as the browser's do
        stays. Disk work, and nothing asked of the browser (M13.9d, decision 91): what
        :meth:`done` ends with, and what the limit of a closing does once it has killed the
        browser, whatever ``done`` was waiting for. What the browser had not announced is not
        known here, and stays declared (ADR 0070 §2)."""
        if self._folder is None:
            return
        for name in self._gone():
            for left in (self._folder / name, self._folder / f"{name}.crdownload"):
                with contextlib.suppress(OSError):
                    left.unlink()

    async def _cancelled(self, name: str) -> None:
        await self._session.send(
            "Browser.cancelDownload", {"guid": name, "browserContextId": self._context}
        )


class _Gate:
    """The gate of one page (M13.4f, ADR 0064 §2): **it looks, and makes no request**.

    A session of the browser's own protocol, beside Playwright's, asks to be told of every
    request of every page before it leaves (:data:`ALERT`), and answers each one:

    * **a document of the main frame of the page ELA works on** — the first address of a
      navigation or the hop of a redirect, whatever its method, a link that downloads too — is
      judged by the boundary: refused, it fails here and its address is kept; admitted, it
      leaves **as the browser made it**;
    * **everything else that page loads**, and the documents of the frames inside it, leave:
      the boundary is not what a page may load;
    * **a request whose frame is no frame of that page fails**, whatever it is: another page's,
      a shared worker's, a service worker's. ELA works on one page, and nobody would look at
      another. The session is told of a request with its frame and nothing of its page: a frame
      is the page's when the tree of the page has it, or the tree of a frame that has a session
      of its own — the frames inside a frame of another site are only there (measured) —,
      **and a frame that is found nowhere is refused**. What a dedicated worker of the page
      asks for is told with the frame of the page, and leaves (measured);
    * **what the browser has announced as something else is refused without asking the page**:
      a page, a worker. The browser says so before that thing makes its first request
      (measured), and the page cannot always be asked — while a worker answers a navigation
      of the page, the page's own session answers nothing, and a gate that waited for it
      would wait for the navigation that waits for the worker that waits for the gate
      (measured: a test stopped there);
    * **from ELA's stop on, every request fails** (M13.4c) — looked at last, right before a
      request would be let go;
    * **whoever judges raises, and the request fails**: in doubt nothing leaves, and the next
      use of the page says the browser failed.

    The alert is never turned off and the session is never let go of while the browser lives:
    a request that is paused leaves when its alert goes (measured). When the driver dies the
    browser dies with it, and what was paused never left.

    **What it does not do**, and why (ADR 0064 §5): what the first page has loaded in an empty
    page it opened is told to this session with the frame of the first page — it is the first
    page that loads it, as it would in its own document —, and leaves like everything a page
    loads. Every document of that other page has a frame of its own, and fails.
    """

    def __init__(
        self,
        session: CDPSession,
        own: CDPSession,
        context: BrowserContext,
        page: Page,
        main: str,
        allowed: Callable[[str], bool],
        stopping: asyncio.Event,
        refused: list[str],
    ) -> None:
        self._session = session
        self._own = own
        self._context = context
        self._page = page
        self._target = main
        """The id the browser knows the page by: that of its main frame when the page was made."""
        self._main = main
        self._allowed = allowed
        self._stopping = stopping
        self.refused = refused
        self.another: AnotherPage | None = None
        """The page the first page opened, once the browser has said so — before anything
        written in it is asked for (measured) —, with its first request once it has made one."""
        self.proving = False
        """Whether the opening is asking for :data:`CHECK` now: only then is that address the
        check, and not something a page asks for — which the boundary judges like the rest."""
        self.checked = False
        self.broken = False
        self._holds = False
        self.turned_away = asyncio.Event()
        """Set when a document of the main frame is refused: the site sent the browser outside
        the boundary. What a download waits for beside its announcement (M13.13)."""
        self._strangers: dict[str, str] = {}
        """What the browser announced that is not this page and is no frame — another page, a
        worker —, with what kind of thing it said it was. A request that names one of them as
        its frame is nobody's of this page."""
        self._inside: set[str] = set()
        self._of_frames: dict[Frame, CDPSession] = {}
        self._judging: set[asyncio.Task[None]] = set()
        session.on("Fetch.requestPaused", self._told)
        session.on("Target.targetCreated", self._born)

    def holds_a_file(self) -> None:
        """From now on, and for as long as the page lives, **every request of the page that goes
        to a site outside the boundary fails** — not only the documents of its main frame
        (M13.13, ADR 0066; the question 23 of M13.10, decided (a)): a page that was given a file
        can send it wherever its script says, and the boundary of ADR 0064 §1 looked at where the
        page goes, never at where it sends."""
        self._holds = True

    def rebound(self, allowed: Callable[[str], bool]) -> None:
        """Judge from now on with ``allowed``: the boundary of the step that continues on this
        page (M13.10, ADR 0065 §3). The requests already judged were judged with the old one."""
        self._allowed = allowed

    @property
    def main(self) -> str:
        """The id of the main frame of the page, as this gate knows it now."""
        return self._main

    async def frame_tree(self) -> Mapping[str, Any]:
        """The frames of the page as the browser says them now, on the page's own session: where
        the main frame is, and the address it tried when it shows the browser's own page (M13.9b).
        A question, never a request of the page's."""
        found: Mapping[str, Any] = await self._own.send("Page.getFrameTree")
        return found

    async def listen(self, handlers: Mapping[str, Callable[[Mapping[str, Any]], None]]) -> None:
        """Hear ``handlers``' words of the page's own session (M13.9b): the words a navigation
        of the main frame is told with. The session is the page's, and is never let go of."""
        for name, handler in handlers.items():
            self._own.on(name, handler)
        await self._own.send("Page.enable")

    async def on(self) -> None:
        """Ask to be told of every page that is opened, and of every request."""
        await self._session.send("Target.setDiscoverTargets", {"discover": True})
        await self._session.send("Fetch.enable", dict(ALERT))

    def _born(self, event: Mapping[str, Any]) -> None:
        """The browser announces something: a page, a worker, a frame that runs by itself.

        A page the page ELA works on opened is said, even if it never asks for anything. And
        whatever is not this page and not a frame is kept as a stranger — a frame is not one:
        a frame of another site inside the page is announced too, and is the page's."""
        born = event.get("targetInfo", {})
        kind, target = born.get("type"), str(born.get("targetId", ""))
        if kind == PAGE and born.get("openerId") == self._target:
            self.another = self.another or AnotherPage(method=None, address=None)
        if target != self._target and kind != "iframe":
            self._strangers[target] = str(kind)

    def _told(self, event: Mapping[str, Any]) -> None:
        """A request is paused, and waits for this gate: answered in a task of the gate's own,
        held until it ends."""
        judging = asyncio.ensure_future(self._answered(event))
        self._judging.add(judging)
        judging.add_done_callback(self._judging.discard)

    async def _answered(self, event: Mapping[str, Any]) -> None:
        try:
            leaves = await self._leaves(event)
        except Exception:  # noqa: BLE001 — whoever judges could not say: in doubt it stays
            self.broken = True
            leaves = False
        # ELA's stop, looked at last (M13.4c): the answer is written to the driver in this same
        # turn of the loop, so a request let go here is one the stop had not reached.
        if leaves and self._stopping.is_set():
            leaves = False
        answer: dict[str, Any] = {"requestId": event["requestId"]}
        if not leaves:
            answer["errorReason"] = REFUSED
        # A request that is gone by now — its page closed, its frame gone elsewhere — cannot be
        # answered, and has not left: the browser says so, and that is not a failure. Nor is a
        # driver that died meanwhile — the browser closed at the end of a step, of a task, at
        # ELA's stop —, which Playwright says with a plain ``Exception``, not one of its own
        # (found by ``make check`` of M13.10): **an answer not written is a request that stays
        # paused, and a paused request never leaves**. Quietly, not silently (decision 53 of the
        # review of M13.10's implementation): a line says the type and the answer, never the
        # address. A cancellation is not an ``Exception``, and goes on as what it is.
        try:
            await self._session.send(
                "Fetch.continueRequest" if leaves else "Fetch.failRequest", answer
            )
        except Exception as error:  # noqa: BLE001 — not written is not let go: said, and safe
            _LOG.warning(
                "an answer of the gate could not be written (%s): the request was to be %s",
                type(error).__name__,
                "let go" if leaves else "refused",
            )

    async def _leaves(self, event: Mapping[str, Any]) -> bool:
        """Whether the request the gate was told of may leave."""
        request = event["request"]
        address = str(request["url"])
        if self.proving and address == CHECK:
            self.checked = True
            return False
        if self._stopping.is_set():
            return False
        frame = str(event.get("frameId", ""))
        if frame in self._strangers or not await self._of_the_page(frame):
            # The first thing the page that was opened asked for — its own request or a frame's
            # written in it, never a worker's, which is no page.
            of_a_page = self._strangers.get(frame, PAGE) == PAGE
            if self.another is not None and self.another.address is None and of_a_page:
                self.another = AnotherPage(method=str(request["method"]), address=address)
            return False
        of_the_main_frame = frame == self._main and event.get("resourceType") == "Document"
        if of_the_main_frame and not self._allowed(address):
            self.refused.append(address)
            self.turned_away.set()
            return False
        # A page that holds a file asks nothing of another site (M13.13): whatever it loads or
        # sends there fails, and is no navigation of the page — nothing is kept of it.
        return not (self._holds and at_a_site(address) and not self._allowed(address))

    async def _of_the_page(self, frame: str) -> bool:
        """Whether ``frame`` is a frame of the page ELA works on. Asked of the browser only for
        a frame not seen before; whatever cannot be asked is not the page's."""
        if frame == self._main or frame in self._inside:
            return True
        try:
            tree = _frames_in((await self._own.send("Page.getFrameTree"))["frameTree"])
        except PlaywrightError:
            return False
        self._main = tree[0]
        self._inside.update(tree)
        for one in self._page.frames:
            if frame in self._inside:
                break
            if one is self._page.main_frame:
                continue
            try:
                self._inside.update(await self._frames_under(one))
            except PlaywrightError:
                # A frame with no session of its own is in the tree of the one above it; one
                # that is gone has no request to make.
                continue
        return frame in self._inside

    async def _frames_under(self, frame: Frame) -> list[str]:
        """The frames in the tree of a frame that has a session of its own. The session is kept
        for the next time — and made again when it answers no more: a frame that went to
        another site has another one."""
        kept = self._of_frames.pop(frame, None)
        if kept is not None:
            with contextlib.suppress(PlaywrightError):
                found = _frames_in((await kept.send("Page.getFrameTree"))["frameTree"])
                self._of_frames[frame] = kept
                return found
        session = await self._context.new_cdp_session(frame)
        found = _frames_in((await session.send("Page.getFrameTree"))["frameTree"])
        self._of_frames[frame] = session
        return found


def _of_the_page(request: Request, page: Page) -> bool:
    """Whether ``request`` asks for **a document of the main frame** — and not for anything else
    the page loads: an image, a script, the document of a frame inside it."""
    return request.is_navigation_request() and request.frame is page.main_frame


def _asked(documents: list[int | None], request: Request, page: Page) -> None:
    """A document of the main frame was asked for: it has no status until it comes (M13.9,
    decision 106). The one of the page before it is not its own — a site that takes a login and
    answers nothing would be told with the ``200`` of its form."""
    if _of_the_page(request, page):
        documents.append(None)


def _answered(documents: list[int | None], response: Response, page: Page) -> None:
    """A document of the main frame came: a redirect's, and then the page's own."""
    if not _of_the_page(response.request, page):
        return
    if documents and documents[-1] is None:
        documents[-1] = response.status
    else:
        documents.append(response.status)


async def _look(opened: _Open, selector: str | None, expect: str | None, seconds: float) -> Glanced:
    """What the verifier asked about, on the page as it is now."""
    text: str | None = None
    found: int | None = None
    if selector is not None or expect is None:
        element = opened.page.locator(selector or "body")
        counted = await element.count()
        found = counted if selector is not None else None
        if counted == 1:
            text = await element.inner_text()
    shown: bool | None = None
    if expect is not None:
        try:
            await opened.page.get_by_text(expect).first.wait_for(
                state="visible", timeout=seconds * 1000
            )
            shown = True
        except PlaywrightTimeout:
            shown = False
    return Glanced(
        text=text,
        shown=shown,
        left=opened.refused[-1] if opened.refused else None,
        another=opened.gate.another,
        found=found,
        status=opened.documents[-1] if opened.documents else None,
    )


async def _shut(opened: _Open) -> None:
    """The three closings of a page, in their order: its context, its browser, its driver."""
    await _quietly(opened.context.close)
    if opened.browser is not None:
        await _quietly(opened.browser.close)
    await _quietly(opened.playwright.stop)


def _a_job_for(pid: int) -> WindowsJob:
    """A job of its own for the process ``pid``, which enters it: the driver of an opening."""
    job = WindowsJob()
    try:
        job.assign(pid)
    except OSError:
        job.close()
        raise
    return job


async def _temporary_of(driver: int, members: set[int]) -> list[Path]:
    """The temporary folder of the browser the driver ``driver`` launched, read from **its main
    process alone** — the driver's child named ``chrome.exe`` (:data:`TEMPORARY_FOLDER`), and a
    member of the job read just before —, **kept only if** it is one of Playwright's temporary
    profiles, a folder and not a reparse point, **whose parent is the driver's** ``TEMP``. Nothing
    is ever taken away that somebody chose (M13.11, ADR 0075 §8)."""
    argv = [POWERSHELL, "-NoProfile", "-NonInteractive", "-EncodedCommand"]
    argv.append(encoded(TEMPORARY_FOLDER.replace("{driver}", str(int(driver)))))
    try:
        code, said = await spawn_powershell(argv, FOLDERS_SECONDS)
    except OSError:
        return []
    if code != 0:
        return []
    temporary = Path(tempfile.gettempdir()).resolve()
    found: list[Path] = []
    for line in said.splitlines():
        pid, _, folder = line.partition("\t")
        if not pid.strip().isdigit() or int(pid) not in members or not folder:
            continue
        path = Path(folder.strip())
        try:
            seen = os.lstat(path)
        except OSError:
            continue
        if getattr(seen, "st_file_attributes", 0) & REPARSE_POINT or not path.is_dir():
            continue
        if path.name.startswith(TEMPORARY_PROFILE) and path.parent.resolve() == temporary:
            found.append(path)
    return found


async def _stopped_once_started(starting: asyncio.Task[Playwright]) -> None:
    """Stop the driver an abandoned opening was starting, once its start has ended."""
    try:
        playwright = await starting
    except Exception:  # noqa: BLE001 — a start that failed started nothing to stop
        return
    await _quietly(playwright.stop)


def _running(manager: object) -> list[asyncio.subprocess.Process]:
    """The process of the driver of ``manager``, if it has one that runs: what the limit of an
    abandoned start kills."""
    process = _process_of(manager)
    return [] if process is None or process.returncode is not None else [process]


def _process_of(manager: object) -> asyncio.subprocess.Process | None:
    """The process of a driver, read where Playwright keeps it (pinned in the lock) — the manager
    of ``async_playwright()``, its connection, its transport. ``None`` before the driver is
    started, and the day Playwright keeps it elsewhere: a test of the real browser holds it."""
    connection = getattr(manager, "_connection", None)
    process = getattr(getattr(connection, "_transport", None), "_proc", None)
    return process if isinstance(process, asyncio.subprocess.Process) else None


async def _processes() -> dict[int, tuple[int, str]]:
    """Every process the kernel knows — its parent and its name —, as ``ps`` says it. Empty when
    ``ps`` cannot be asked: then a driver is killed alone, and its browser goes with its pipe."""
    try:
        asking = await asyncio.create_subprocess_exec(
            PS,
            "-A",
            "-o",
            "pid=,ppid=,comm=",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        return {}
    said, _ = await asking.communicate()
    return _listed(said.decode(errors="replace"))


def _listed(said: str) -> dict[int, tuple[int, str]]:
    """What ``ps -o pid=,ppid=,comm=`` printed, by pid: the parent, and the name without its path.
    A line that is not «pid, parent, name» is not a process this can place: left out, and never an
    error in the middle of ELA's close."""
    table: dict[int, tuple[int, str]] = {}
    # Split where ``ps`` ends a line and nowhere else: a name is whatever its process says it is,
    # and one that carried a line separator of Unicode's would otherwise write a row of its own —
    # a process that is nobody's, listed as started by a driver, and killed with it.
    for line in said.split("\n"):
        fields = line.split(None, 2)
        if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
            table[int(fields[0])] = (int(fields[1]), fields[2].rsplit("/", 1)[-1])
    return table


def _descendants(of: int, table: Mapping[int, tuple[int, str]]) -> list[tuple[int, str]]:
    """What ``of`` started, and what that started: pids and names, the nearest first. Each once,
    and never ``of`` itself: a table that loops — which a kernel does not say — is walked once."""
    found: list[tuple[int, str]] = []
    seen = {of}
    todo = [of]
    while todo:
        parent = todo.pop()
        for pid, (above, name) in table.items():
            if above == parent and pid not in seen:
                seen.add(pid)
                found.append((pid, name))
                todo.append(pid)
    return found


async def _profiles(pids: Sequence[int]) -> list[Path]:
    """The temporary profiles of the browsers among ``pids``, read from their own arguments."""
    if not pids:
        return []
    try:
        asking = await asyncio.create_subprocess_exec(
            PS,
            "-ww",
            "-o",
            "args=",
            "-p",
            ",".join(str(pid) for pid in pids),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        return []
    said, _ = await asking.communicate()
    return _temporary_profiles(said.decode(errors="replace"))


def _temporary_profiles(said: str) -> list[Path]:
    """The folders ``--user-data-dir=`` names in what ``ps -o args=`` printed, **kept only if they
    are Playwright's temporary profiles** — an absolute path whose last part begins as Playwright
    names them. What is taken away after a kill is never a folder somebody chose."""
    named = {Path(folder) for line in said.split("\n") for folder in PROFILE_ARGUMENT.findall(line)}
    return sorted(
        folder
        for folder in named
        if folder.is_absolute() and folder.name.startswith(TEMPORARY_PROFILE)
    )


async def _gone(pids: list[int], known: Callable[[int], bool]) -> None:
    """Wait until the kernel knows none of ``pids`` — ``known`` is the question —, asked every
    :data:`LOOK_SECONDS` and for no longer than :data:`GONE_SECONDS`: a deadline on the loop's
    clock, as the launcher's."""
    deadline = asyncio.get_running_loop().time() + GONE_SECONDS
    left = list(pids)
    while left:
        left = [pid for pid in left if known(pid)]
        if not left or asyncio.get_running_loop().time() >= deadline:
            return
        await asyncio.sleep(LOOK_SECONDS)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


async def _quietly(close: Callable[[], Awaitable[None]]) -> None:
    """Close something that may be closed already: a driver that died took its browser with it
    (M5), and what cannot be closed any more is closed."""
    with contextlib.suppress(Exception):  # noqa: BLE001 — whatever it raises, it is not running
        await close()


async def emptied_by_itself(job: Any, seconds: float) -> None:
    """**Wait until** ``job`` **is empty by itself**, for no longer than ``seconds`` — the grace of
    a closing (M13.11, answer 324 (c); ADR 0075 §8, revised on 2026-12-11). Measured on the runner
    (giro 48697107648): at the first launch of the installed Chrome its main process starts
    ``os_update_handler.exe --force-install`` on its own, about fifteen seconds after the launch,
    and it ends by itself 0.39 s later, code 0; a healthy closing that came in between read it
    alive, and killed it. **What is still there past the grace is a kill**, said with its name. A
    reading that fails ends the wait: the kill reads the members again."""
    deadline = asyncio.get_running_loop().time() + seconds
    while asyncio.get_running_loop().time() < deadline:
        try:
            if job.active() == 0:
                return
        except OSError:
            return
        await asyncio.sleep(LOOK_SECONDS)
