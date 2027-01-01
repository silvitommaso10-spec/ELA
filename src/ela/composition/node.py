"""What a node is made of — and, as much to the point, what it is not (M12.3 dec. E; ADR 0039).

A node is not a small ELA. It holds the four tools that travel, a clock of its own, and the two
things needed to call a model; it holds no database, no task engine, no Guardian, no audit log, no
device registry, no orchestrator and no API. That list is the decision, not an omission: every one
of those is something that *decides*, and a node decides nothing (M12.1 D1).

Why the wiring passes through here at all, when a node could build its own tools: architecture rule
27 — only ``ela.composition`` names concrete implementations. And ADR 0024 §2 has already written
what a second process that builds a whole world does: "two processes writing the same database
would have the lock of ``run`` in one of them", and "a world built declares the node ``local``
alive" and then exits, leaving a TTL valid for a process that is no longer there. A node calling
:func:`~ela.composition.root.build` would be that bug; :func:`build_node` is the composition root
composing **less**.
"""

from __future__ import annotations

import asyncio
import functools
import os
import platform
import sys
import tempfile
import time
from collections.abc import Awaitable, Callable, Mapping, MutableMapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final
from uuid import UUID

from ela.composition.errors import ConfigurationError
from ela.composition.root import (
    BROWSER_CLOSE_GRACE_SECONDS,
    KILLED,
    _lasting,
    counted,
    killed_at_a_closing,
)
from ela.composition.routes import every_route_names_a_model
from ela.composition.settings import NodeConfig
from ela.composition.system import (
    PowerReading,
    SystemClock,
    UuidGenerator,
    power_reading,
    without_node_variables,
)
from ela.devices import UnsupportedOperatingSystemError, operating_system
from ela.domain import (
    CapabilityId,
    DeviceId,
    ErrorMetadata,
    ExecutionStatus,
    OperatingSystem,
    StepId,
    TaskId,
)
from ela.infrastructure.machine import (
    AFPLAY,
    OnlineSpeechCommand,
    SapiSpeechCommand,
    SaySpeechCommand,
    UnsupportedSpeech,
    sweep_speech_files,
)
from ela.infrastructure.machine.account import (
    PROFILE_VARIABLE,
    AccountChrome,
    window_environment,
)
from ela.infrastructure.machine.browser import PlaywrightBrowser
from ela.infrastructure.machine.chrome import (
    InstalledChrome,
    NoInstalledChrome,
    WindowsFolders,
    file_version,
    installed_chrome,
)
from ela.infrastructure.machine.profile_folder import FolderLook, SystemLook
from ela.permissions import BROWSER_ACT, BROWSER_ACT_AS_YOU, BROWSER_READ, BROWSER_READ_AS_YOU
from ela.ports import (
    CHROME_CHANGED,
    CONTINUES,
    Browser,
    BrowserError,
    BrowserUnsupported,
    Clock,
    IdGenerator,
    RoutingError,
    SpeechPort,
    WaitingPage,
)
from ela.providers.anthropic import anthropic_provider
from ela.providers.elevenlabs import ElevenLabsVoice
from ela.providers.registry import ProviderRegistry
from ela.routing import ModelRouter
from ela.tools import (
    BROWSER_TIMEOUT_SECONDS,
    DIRECTORY_MODE,
    VERIFIED_ON_THE_NODE,
    VOICE_ONLINE_TOOL_NAME,
    VOICE_TOOL_NAME,
    ToolRegistry,
    VerifierRegistry,
    https_origin,
    node_tools,
    node_verifiers,
)
from ela.tools.browser import FAILED as BROWSER_FAILED
from ela.tools.browser import NOT_INSTALLED as BROWSER_NOT_INSTALLED
from ela.tools.browser import place_of
from ela.tools.disk import Disk
from ela.tools.terminal import CLOSED_PATH, LANGUAGE

__all__ = [
    "ACL_SINCE",
    "NO_BROWSER",
    "KeptNowhere",
    "NodePages",
    "Ordered",
    "NodeBrowser",
    "NodeWorld",
    "PermissionMode",
    "build_node",
    "carried",
    "mkdir_applies_the_acl",
    "killed_at_the_end",
    "online_player",
    "removed_said",
    "the_node_s_browser",
]

NO_BROWSER: Final = (
    "No ELA_NODE_BROWSER=1 here: this node does not declare browser.read and browser.act, and the "
    "Core will not send it that work. Write ELA_NODE_BROWSER=1 in this machine's .env to have them."
)
"""The line a node without the line of the browser says at start-up (M13.11, ADR 0075 §3; answer
275): the browser on a machine is turned on there, once, by whoever uses it — and silence would
leave them wondering why a page is never read on this machine."""


class PermissionMode(StrEnum):
    """How a node's secret is protected on the machine it was built for (M12.4 dec. B).

    **Here, and not in** :mod:`ela.node.state` **which reads it**, for a reason of imports:
    ``ela.node`` imports this module, and this package's ``__init__`` imports it too, so a
    composition that imported ``ela.node.state`` would find one of the two half-initialised. The
    direction stays one: ``ela.node`` reads from the composition, never the other way.
    """

    BITS = "bits"
    """Permission bits: the file is narrowed to ``0o600`` with ``fchmod`` before its first byte, and
    ``O_NOFOLLOW`` refuses a planted link. Darwin and Linux."""

    ACL = "acl"
    """The directory's ACL: made first with ``mkdir(0o700)``, which on Windows applies a protected
    ACL — SYSTEM, Administrators, OWNER RIGHTS, nothing inherited — that the file inherits the
    moment it exists. No ``fchmod``, which Windows has only from 3.13, and no ``O_NOFOLLOW``, which
    it has not at all. Measured by P2 (M12.4, «Gli esiti, con data e macchina»)."""


ACL_SINCE: Final = (3, 12, 4)
"""The first Python whose ``os.mkdir(path, 0o700)`` protects a directory on Windows (CVE-2024-4030,
gh-118486). Before it the mode is ignored **in silence**."""


def mkdir_applies_the_acl(version: tuple[int, int, int]) -> bool:
    """Whether a Windows Python of ``version`` gives a new ``0o700`` directory the protected ACL.

    The part that decides, apart from what the world answers (ADR 0031 §5): the composition hands it
    ``sys.version_info``, and a test hands it the two versions either side of the line.
    """
    return version >= ACL_SINCE


def online_player(system: str) -> str | None:
    """The player of the online voice on the named system: ``afplay`` on Darwin, nobody elsewhere.

    One place that chooses (M12.4 dec. E, F), asked by :func:`build_node` and by whoever needs to
    know what it would build — the conformance kit, which fakes a player only where this names a
    real one. What *nobody* is, and why it is ``None``, is said once, in the docstring of
    ``OnlineSpeechCommand``.
    """
    if system == "Darwin":
        return AFPLAY
    return None


class KeptNowhere:
    """The room of a node's pages (M13.11, ADR 0075 §3; S1, 11): **it keeps nothing**.

    A step that leaves its page, and the step that continues on it, do not go to a node until a
    page is held on a node between two steps (S4): every page a step of the node opens goes to its
    verifier, which closes it with its look. The other members answer «no page» — a step that
    continues never reaches a node, refused before by the placement and by its question
    (``browser.no_page_to_continue``)."""

    async def leave(
        self, task: TaskId, step: StepId, page: str, browser: Browser, *, profile: bool
    ) -> bool:
        return False

    async def take(self, task: TaskId, browser: Browser) -> str | None:
        return None

    async def where(self, task: TaskId, browser: Browser) -> str | None:
        return None

    async def release(self, task: TaskId) -> None:
        return None

    async def waiting(self) -> tuple[WaitingPage, ...]:
        return ()

    async def expected(self, task: TaskId) -> str | None:
        return None

    async def place_on(self, task: TaskId, machine: DeviceId) -> str | None:
        return None


Renewal = Callable[[], Awaitable["tuple[int, Mapping[str, Any]] | None"]]
"""**The renewal of a tenure, as the room of a node asks it** (M13.11, S4): the status and the body
of the Core's answer, or ``None`` — no answer, the transport failed —. Written by the node's runner,
which holds the client: this module names no network library (contract 3)."""
TENURE_RENEW_AT: Final = 0.5
"""**The cadence of a tenure** (answer 292): half of the time the answer names, as the renewal of
the work in hand (``RENEW_AT`` of the node's runner) — not a cadence of its own."""


@dataclass(frozen=True, slots=True)
class Ordered:
    """**What an order says of the page of its step** (M13.11, S4; ADR 0082): its task and its
    assignment, whether the step leaves its page, whether it continues on one, and where that page
    must be (``place``) — read once from the order."""

    task: TaskId
    assignment: str
    leaves: bool
    continues: bool
    place: str | None

    @classmethod
    def of(cls, order: Mapping[str, Any]) -> Ordered | None:
        """The order read, or ``None`` for one with no task in its decision — nothing to keep."""
        decision = order.get("decision")
        task = decision.get("task_id") if isinstance(decision, Mapping) else None
        if not isinstance(task, str):
            return None
        arguments = order.get("arguments")
        place = order.get("place")
        return cls(
            task=TaskId(UUID(task)),
            assignment=str(order.get("assignment_id")),
            leaves=order.get("leaves") is True,
            continues=isinstance(arguments, Mapping) and arguments.get(CONTINUES) is True,
            place=place if isinstance(place, str) else None,
        )


@dataclass
class _Held:
    """A page this node holds between two steps: on which browser, which assignment left it,
    whether the Core accepted it, the end it named — on this node's monotonic clock — and the
    renewal that keeps asking."""

    page: str
    browser: Browser
    assignment: str
    accepted: bool = False
    end: float | None = None
    renewer: asyncio.Task[None] | None = None


class NodePages:
    """**The room of the pages of a node** (M13.11, S4; ADR 0082): implements
    :class:`~ela.ports.TaskPages` for the node's tools, one page per task, under the order of the
    moment. **Here and not in** ``ela.node``: the node's package imports this module, and the tools
    this module builds are handed the room.

    **The node executes, and closes from the safe side only**: when the answer of the delivery
    says the room of the Core holds nothing, or the delivery is refused with a decision; when a
    renewal of the tenure says no, ``404`` or ``410``; when the end the Core named passes — on this
    node's monotonic clock, counted from the last ``ends_in`` —; at the sign of a Core that stops;
    when the node stops — and its job with it —; when a «held» is not accepted within the expiry of
    its work; when the renewal dies unexpectedly. **No answer** — the network, a ``5xx`` — keeps the
    page until the end. **At the order of the step that continues** the page leaves the tenure and
    its renewal is stopped, with no ``await`` between the two (the adversary after 322, 3), and
    **the take gives it always**: the step verifies where it is.
    """

    def __init__(
        self,
        *,
        now: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        renew_at: float = TENURE_RENEW_AT,
    ) -> None:
        self._now = now
        self._sleep = sleep
        self._renew_at = renew_at
        self._held: dict[TaskId, _Held] = {}
        self._order: Ordered | None = None
        self.revoked = False
        """A renewal of a tenure answered ``401``: the node is revoked, and its loop stops."""

    # ----------------------------------------------------------------------------------
    # The order of the moment
    # ----------------------------------------------------------------------------------

    def ordered(self, order: Ordered | None) -> None:
        """The order the node runs now. **For a step that continues, the take**: the page of its
        task is no longer a tenure — its renewal stopped, in this same synchronous call."""
        self._order = order
        if order is None or not order.continues:
            return
        held = self._held.get(order.task)
        if held is not None:
            held.accepted = False
            if held.renewer is not None:
                held.renewer.cancel()
                held.renewer = None

    def done(self) -> None:
        """The order has its envelope."""
        self._order = None

    # ----------------------------------------------------------------------------------
    # TaskPages, for the node's tools
    # ----------------------------------------------------------------------------------

    async def leave(
        self, task: TaskId, step: StepId, page: str, browser: Browser, *, profile: bool
    ) -> bool:
        order = self._order
        if order is None or order.task != task or not order.leaves:
            return False
        await self.release(task)
        await browser.hold(page)
        self._held[task] = _Held(page=page, browser=browser, assignment=order.assignment)
        return True

    async def take(self, task: TaskId, browser: Browser) -> str | None:
        held = self._held.pop(task, None)
        if held is None:
            return None
        if held.renewer is not None:
            held.renewer.cancel()
        order = self._order
        if (
            order is None
            or order.task != task
            or not order.continues
            or order.place is None
            or held.browser is not browser
        ):
            # An order that continues with no place — the Core forgot it —, or a page of the
            # other browser: closed, and the step has none (the adversary after 322, 1).
            await held.browser.close(held.page)
            return None
        return held.page

    async def where(self, task: TaskId, browser: Browser) -> str | None:
        held = self._held.get(task)
        if held is None or held.browser is not browser:
            return None
        return await browser.where(held.page)

    async def release(self, task: TaskId) -> None:
        await self.close(task)

    async def waiting(self) -> tuple[WaitingPage, ...]:
        return ()

    async def place_on(self, task: TaskId, machine: DeviceId) -> str | None:
        """Never asked on a node: the question of a step that continues is composed by the Core,
        from its own room."""
        return None

    async def expected(self, task: TaskId) -> str | None:
        order = self._order
        if order is None or order.task != task or not order.continues:
            return None
        return order.place

    # ----------------------------------------------------------------------------------
    # The tenure
    # ----------------------------------------------------------------------------------

    async def held_place(self, task: TaskId) -> str | None:
        """Where the page this order left held is — host and path —, for the envelope; ``None``
        when the order held none."""
        order = self._order
        held = self._held.get(task)
        if order is None or held is None or held.assignment != order.assignment:
            return None
        where = await held.browser.where(held.page)
        return None if where is None else place_of(where)

    def pending(self, task: TaskId) -> bool:
        """Whether a page of ``task`` waits for the Core to accept it."""
        held = self._held.get(task)
        return held is not None and not held.accepted

    def accepted(
        self, task: TaskId, assignment: str, *, seconds: int, ends_in: int, renew: Renewal
    ) -> None:
        """The Core holds the page: the end it named, and the renewal that keeps asking."""
        held = self._held.get(task)
        if held is None or held.assignment != assignment:
            return
        held.accepted = True
        held.end = self._now() + ends_in
        held.renewer = asyncio.create_task(self._renewing(task, held, seconds, renew))

    async def close(self, task: TaskId, assignment: str | None = None) -> None:
        """Close the page held for ``task`` — only the one ``assignment`` left, when named: a late
        closing finds the room empty, or another tenure, and closes nothing."""
        held = self._held.get(task)
        if held is None or (assignment is not None and held.assignment != assignment):
            return
        del self._held[task]
        if held.renewer is not None and held.renewer is not asyncio.current_task():
            held.renewer.cancel()
        await held.browser.close(held.page)

    async def close_all(self) -> None:
        """The sign of a Core that stops, or the node's own end: every page held is closed."""
        for task in list(self._held):
            await self.close(task)

    def holding(self) -> bool:
        """Whether a page is held, accepted, and its end not passed: the node does not leave."""
        now = self._now()
        return any(
            held.accepted and held.end is not None and held.end > now
            for held in self._held.values()
        )

    async def lapsed(self) -> None:
        """Close every accepted page whose end passed (the (c))."""
        now = self._now()
        for task, held in list(self._held.items()):
            if held.accepted and held.end is not None and held.end <= now:
                await self.close(task, held.assignment)

    async def _renewing(self, task: TaskId, held: _Held, seconds: int, renew: Renewal) -> None:
        """Renew the tenure at half of the time the answer names — never past the end it named
        (the adversary after 322, 11) — until the Core says no, or the end passes."""
        try:
            while True:
                left = (held.end or 0.0) - self._now()
                if left <= 0:
                    await self.close(task, held.assignment)
                    return
                await self._sleep(min(seconds * self._renew_at, left))
                if (held.end or 0.0) - self._now() <= 0:
                    await self.close(task, held.assignment)
                    return
                answered = await renew()
                if answered is None:
                    continue
                status, body = answered
                if status == UNAUTHORIZED:
                    self.revoked = True
                    return
                said_end, said_seconds = body.get("ends_in"), body.get("seconds")
                if (
                    status == OK
                    and body.get("held") is True
                    and isinstance(said_end, int)
                    and isinstance(said_seconds, int)
                ):
                    held.end = self._now() + said_end
                    seconds = said_seconds
                    continue
                if status == OK or status in DECIDED_GONE:
                    await self.close(task, held.assignment)
                    return
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 — a renewal that dies unexpectedly closes (the (g))
            await self.close(task, held.assignment)


OK: Final = 200
UNAUTHORIZED: Final = 401
DECIDED_GONE: Final = frozenset({404, 410})
"""The answers of a renewal that say the work is no longer this node's: the page is closed."""


@dataclass(frozen=True, slots=True)
class NodeBrowser:
    """The browser a node found at start-up (M13.11, ADR 0075 §2–§3): the line ``ela node run``
    says; the adapter, or ``None``; the stop the node raises when it ends, which closes every page;
    and the ``NODE_`` variables taken out of the node's environment before the driver could
    inherit them (ADR 0052 §14), by name."""

    said: str
    browser: PlaywrightBrowser | None = None
    stopping: asyncio.Event = field(default_factory=asyncio.Event)
    removed: tuple[str, ...] = ()
    origin: Callable[[str], str] = https_origin
    """The origin of a site, ``https`` in production — **the named seam** a test of the real
    browser on a node replaces with a server of loopback, as ``Browsing.origin`` on the Core
    (M13.11, S1, 8); a test holds that production stays ``https``."""
    chrome: InstalledChrome | None = None
    """The installed Chrome the start-up found, on Windows: whose version is read again after a
    step (answer 274)."""
    remembered: Path | None = None
    """**Where the node remembers the last version a step of the browser succeeded with** — a file
    of its state folder, so the version outlives a restart (answer 274)."""
    version_of: Callable[[Path], str | None] = file_version
    window_environment: Mapping[str, str] = field(default_factory=dict)
    """**The environment of the window of the login** (300 (b); ADR 0079 §6): the closed one, with
    the empty ``PATH``, and the ten variables of Windows with the values of this process — **read
    once, at the start-up** (:func:`~ela.infrastructure.machine.account.window_environment`)."""
    accounts: AccountChrome | None = None
    """**The browser of ELA's profile on this node** (M13.11, S2, 8; ADR 0079): the installed
    Chrome on the folder of ``ELA_BROWSER_PROFILE_DIR``, built only on Windows, with the line of the
    browser and the Chrome found — or ``None``. It shares the stop of the browser without accounts:
    the node's end closes both."""

    def adapter_of(self, capability: CapabilityId) -> PlaywrightBrowser | None:
        """The adapter a step of ``capability`` ran on: the profile's for the two «with your
        accounts», the empty browser's for the others."""
        if capability in ACCOUNT_STEPS:
            return self.accounts
        return self.browser

    def judged(self, capability: CapabilityId, envelope: dict[str, Any]) -> dict[str, Any]:
        """**What a step of the browser says of the Chrome it ran in** (M13.11, ADR 0075 §4;
        answer 274): a step that succeeded writes its version down; **a launch or a protocol that
        failed with a version that is not the one written** is «Chrome changed», with the two
        versions — the code :data:`~ela.ports.CHROME_CHANGED` —, and nothing else of the envelope
        changes. A version that cannot be read, or nothing written yet, says nothing."""
        if self.chrome is None or self.remembered is None or capability not in BROWSER_STEPS:
            return envelope
        now = self.version_of(self.chrome.path)
        status = envelope.get("status")
        if status == ExecutionStatus.SUCCEEDED.value:
            if now is not None and now != _read(self.remembered):
                self.remembered.write_text(now, encoding="utf-8")
            return envelope
        error = envelope.get("error")
        code = error.get("code") if isinstance(error, dict) else None
        before = _read(self.remembered)
        if code not in CHROME_FAILURES or now is None or before is None or now == before:
            return envelope
        changed = ErrorMetadata(
            code=CHROME_CHANGED,
            message=(
                f"Chrome changed: the last step of the browser succeeded with {before}, and this "
                f"one ran with {now}. The sandbox measured is of the version measured: run part E "
                "of the measure again (docs/GETTING_STARTED.md)"
            ),
            tool_name=str(error.get("tool_name")) if isinstance(error, dict) else None,
        )
        return {**envelope, "error": changed.model_dump(mode="json")}

    async def closed(self, grace: Callable[[], Awaitable[None]] | None = None) -> tuple[str, ...]:
        """**The node's close of its browser, with the limit of** ``ela serve``'s (M13.4e; S1, 5):
        the stop raised — every page closes —, and past :data:`BROWSER_CLOSE_GRACE_SECONDS` what
        the adapter started is killed, and named. **One after the other**: a closing of the second
        that has not ended by its own limit while it waits its turn is killed there, and named by
        the line of a closing (:func:`killed_at_a_closing`), not here (M13.4g, ADR 0098). Called by
        the node as it ends, a ``Ctrl-C``
        included, before its loop is gone: a driver that already left on the ``Ctrl-C`` of the
        console is a closing that fails at once, and the job closes the rest."""
        adapters = [one for one in (self.browser, self.accounts) if one is not None]
        if not adapters:
            return ()
        self.stopping.set()
        named: list[str] = []
        for adapter in adapters:
            named.extend(await adapter.settle(grace or _lasting(BROWSER_CLOSE_GRACE_SECONDS)))
        return tuple(named)


def removed_said(names: tuple[str, ...]) -> str:
    """What a node says of the ``NODE_`` variables it took out of its environment before its
    browser's driver could inherit them: the names, never the values (ADR 0052 §14) — the
    sentence of ``ela serve``'s, for a node."""
    return (
        f"ela: removed {', '.join(names)} from this node's environment: the browser's driver must "
        "not inherit what turns its checks off (ADR 0052 §14)"
    )


def killed_at_the_end(names: tuple[str, ...]) -> str:
    """What a node says when, as it ended, its browser did not close within the limit of ELA's
    close and the adapter killed what it had started — in the form of ``ela serve``'s line."""
    return (
        f"ela: the browser of this node did not close within {BROWSER_CLOSE_GRACE_SECONDS} s of "
        f"its end: {KILLED} — {counted(names)}"
    )


CHROME_FAILURES: Final = frozenset({BROWSER_FAILED, BROWSER_NOT_INSTALLED})
"""The codes of a launch or of a protocol that failed: the ones a changed Chrome can explain."""
ACCOUNT_STEPS: Final = frozenset({BROWSER_READ_AS_YOU, BROWSER_ACT_AS_YOU})
"""The steps of the node's profile (S2): the two «with your accounts»; the login is the Core's."""
BROWSER_STEPS: Final = frozenset({BROWSER_READ, BROWSER_ACT}) | ACCOUNT_STEPS
"""The steps of the node's browsers: the empty one's (S1) and the profile's (S2)."""
CHROME_VERSION_FILE: Final = "chrome-version"
"""The file of the node's state folder that keeps the last version of Chrome a step succeeded
with (answer 274)."""


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


async def _the_shell_is_there(browser: PlaywrightBrowser) -> bool:
    return await browser.installed()


async def the_node_s_browser(
    config: NodeConfig,
    *,
    said: Callable[[str], None],
    system: str | None = None,
    environment: MutableMapping[str, str] | None = None,
    chrome: Callable[[], InstalledChrome | NoInstalledChrome] | None = None,
    installed: Callable[[PlaywrightBrowser], Awaitable[bool]] = _the_shell_is_there,
    folders: Callable[[], WindowsFolders] | None = None,
    look: FolderLook | None = None,
) -> NodeBrowser:
    """The browser of this node, asked at its asynchronous start-up and before :func:`build_node`
    (M13.11, ADR 0075 §2–§3; S1, 5 and 7): none without ``ELA_NODE_BROWSER=1``; on Windows the
    installed Chrome of the folder of the programs (:func:`installed_chrome`), launched by its
    path, with the sandbox; elsewhere the Chrome Headless Shell of the lock, if it is installed.

    **The closed environment of ADR 0052 §10**, with the Core's four keys and, on Windows, **the
    empty** ``PATH`` (238): through the driver, libuv adds to the browser the variables of Windows
    it lacks, from the driver's environment — the node's (the 266 (c), E:19) —, and that is the
    closed environment of a browser on Windows. **And no** ``NODE_``: taken out of the node's own
    environment, by the prefix, before the driver could inherit them (ADR 0052 §14), and said by
    name. ``killed`` writes, through ``said``, what a closing that passed its limit killed — the
    line of the Core's.

    ``system``, ``environment``, ``chrome`` and ``installed`` are the seams, and the tests'; and
    ``folders``, **the reader of the folders of Windows** (answer 308 (6)): the system's own unless
    a caller names another, handed to the finder of Chrome and to the look at the profile's folder;
    and ``look``, **that look itself** — the system's own unless a caller names another: a test on
    a Mac names its own (rule 13 of the review, answer 333).
    """
    if not config.node.node_browser:
        return NodeBrowser(NO_BROWSER)
    # A statement and not a ternary (architecture rule 37).
    if system is None:
        system = platform.system()
    if environment is None:
        environment = os.environ
    executable: Path | None = None
    the_chrome: InstalledChrome | None = None
    line = "The browser of this node: the Chrome Headless Shell of the lock."
    if system == "Windows":
        finder = chrome
        if finder is None:
            finder = functools.partial(installed_chrome, folders)
        found = await asyncio.to_thread(finder)
        if isinstance(found, NoInstalledChrome):
            return NodeBrowser(f"No browser on this node: {found.reason}.")
        executable = found.path
        the_chrome = found
        line = f"The browser of this node: Chrome {found.version}, {found.path}."
        if found.thirty_two_bits:
            line += " This Python is a 32-bit one: the system gave it Program Files (x86)."
    # The empty ``PATH`` on Windows (238), a statement and not a ternary (architecture rule 37).
    path = CLOSED_PATH
    if system == "Windows":
        path = ""
    stopping = asyncio.Event()
    closed = {
        "PATH": path,
        "HOME": str(Path.home()),
        "TMPDIR": tempfile.gettempdir(),
        "LANG": LANGUAGE,
    }
    adapter = PlaywrightBrowser(
        stopping,
        environment=closed,
        kept=_lasting(BROWSER_TIMEOUT_SECONDS),
        system=system,
        closing=BROWSER_CLOSE_GRACE_SECONDS,
        killed=lambda names: said(killed_at_a_closing(names)),
        executable=executable,
    )
    if executable is None:
        try:
            there = await installed(adapter)
        except BrowserUnsupported:
            return NodeBrowser(
                f"No browser on this node: ELA does not know where Playwright keeps its browsers "
                f"on {system}."
            )
        if not there:
            return NodeBrowser(
                "No browser on this node: the Chrome Headless Shell of the lock is not installed "
                "here (uv run playwright install --only-shell chromium)."
            )
    removed = without_node_variables(environment)
    accounts, profile_said = _the_profile(
        config,
        system,
        the_chrome,
        closed,
        stopping,
        said,
        SystemLook(folders=folders) if look is None else look,
    )
    if accounts is not None and config.profile.browser_profile_dir is not None:
        profile_said = await _what_it_holds(accounts, config.profile.browser_profile_dir)
    return NodeBrowser(
        f"{line} {profile_said}",
        adapter,
        stopping,
        removed,
        chrome=the_chrome,
        remembered=config.node.node_state_dir / CHROME_VERSION_FILE,
        window_environment=window_environment(closed, environment),
        accounts=accounts,
    )


def _the_profile(
    config: NodeConfig,
    system: str,
    chrome: InstalledChrome | None,
    closed: Mapping[str, str],
    stopping: asyncio.Event,
    said: Callable[[str], None],
    look: FolderLook,
) -> tuple[AccountChrome | None, str]:
    """**The browser of ELA's profile on this node** (M13.11, S2, 1 and 8; ADR 0079), and the
    sentence ``ela node run`` says of it: built on Windows only, with the installed Chrome the
    start-up found, on the folder of the node's ``ELA_BROWSER_PROFILE_DIR`` — never a channel,
    never the Mac's folder —, in the same closed environment and with the same stop as the empty
    browser. Without the line, or elsewhere, no tool «with your accounts»: ``MISSING_TOOL`` on the
    Core, and the sentence says why."""
    profile = config.profile.browser_profile_dir
    if profile is None:
        return None, f"No tool with your accounts: {PROFILE_VARIABLE} is not set on this node."
    if system != "Windows" or chrome is None:
        return None, (
            "No tool with your accounts: the profile of ELA on a node is the installed Chrome "
            "of a Windows node."
        )
    accounts = AccountChrome(
        stopping,
        environment=dict(closed),
        kept=_lasting(BROWSER_TIMEOUT_SECONDS),
        system=system,
        profile=profile,
        shown=_never_shown,
        closing=BROWSER_CLOSE_GRACE_SECONDS,
        killed=lambda names: said(killed_at_a_closing(names)),
        executable=chrome.path,
        look=look,
    )
    return accounts, f"The profile of ELA: {profile}."


NOT_READ: Final = "not read"
"""What the start-up says of what could not be read — the word of ``ela browser status``."""


async def _what_it_holds(accounts: AccountChrome, profile: Path) -> str:
    """**What the profile of the PC holds, said at the start-up** (M13.11, S2: the duty 6 of the
    adversary, the 269 (d); rule 13 of the review, answer 333): what ``ela browser status`` says of
    the Core's — linked to an account, the passwords saved —, read through the adapter and its
    looks at the folder, each «not read» when it cannot be. **A folder not there yet is not made
    here**: the first use makes it, and says so if it cannot."""
    if not await asyncio.to_thread(os.path.lexists, profile):
        return f"The profile of ELA: {profile}, not there yet: nothing linked, no password saved."
    try:
        linked = "yes" if await accounts.linked() else "no"
    except BrowserError:
        linked = NOT_READ
    try:
        saved = str(await accounts.saved())
    except BrowserError:
        saved = NOT_READ
    return (
        f"The profile of ELA: {profile}. Linked to an account: {linked}; saved passwords: {saved}."
    )


def _never_shown() -> bool:
    """A step of a node never shows a window: the window of the login is ``ela node window``."""
    return False


@dataclass(frozen=True, slots=True)
class NodeWorld:
    """A node, built: what it can run, the clock it runs against, and where audio waits.

    Frozen for the reason :class:`~ela.composition.root.Ela` is: the wiring of a running process is
    not something a work order should be able to change — and a work order comes from another
    machine.
    """

    config: NodeConfig
    os: OperatingSystem
    """The system this node was built for, and what it declares (M12.4 dec. A).

    The composition's answer and never the cycle's: until M12.4 the declaration said ``"MACOS"`` as
    a literal, and a node on any other machine would have told the Core it was a Mac.
    """
    clock: Clock
    """**The node's own, and it is a parameter** (M12.1 D1).

    ``Tool.execute`` compares the ``PermissionDecision`` against the clock of whoever executes, so
    this is not a convenience for the tests: it is the difference between a node that runs a call
    and a node that answers ``refused`` to every one of them. The conformance suite is the caller
    that needs to name it, its Core mints decisions on a clock stopped in 2026, and an hour of real
    waiting is not a test (ADR 0038 §18).
    """
    ids: IdGenerator
    tools: ToolRegistry
    verifiers: VerifierRegistry
    """What the node verifies on its own machine (M13.3, ADR 0048): the verifiers of
    :data:`~ela.tools.VERIFIED_ON_THE_NODE` on its root, and none without one. **Not a decision**: a
    verifier answers whether a condition holds on this disk, and the Core records the verdict."""
    voices: Mapping[str, SpeechPort]
    """The machine's half of each tool that has one, by tool name (M12.4 dec. F).

    What the declaration asks before it promises a tool. A voice whose port answers ``available()``
    false is still built — an order that reaches it answers as it always did — but it is not
    declared, because the orchestrator filters by name and would otherwise place a step on a
    machine that cannot run it. Only the voices have a half that reads the machine.
    """
    power: PowerReading
    """What this machine runs on, read on every sign of life (M12.3c).

    The composition's choice for the named system — ``pmset`` on Darwin, ``powershell.exe`` on
    Windows, nobody elsewhere — and never the cycle's: the node asks and sends, and does not know
    which machine answered. Until M12.3c no node sent a power source at all, and the orchestrator
    weighed one nobody could produce.
    """
    permissions: PermissionMode
    """How the secret is written on this machine, chosen for the named system (M12.4 dec. B).

    The composition's and never the writer's: until M12.4 ``write_identity`` asked ``os`` whether it
    had ``O_NOFOLLOW`` and called ``fchmod`` unconditionally, and on Windows every first run died
    on that line after ``O_EXCL`` had made the file and before its first byte (M12.4, P1).
    """
    speech_dir: Path
    browser: NodeBrowser = field(default_factory=lambda: NodeBrowser(NO_BROWSER))
    """The browser the start-up found, or none (M13.11, ADR 0075 §3): what the node closes as it
    ends."""
    pages: NodePages = field(default_factory=NodePages)
    """**The room of the pages the node holds between two steps** (M13.11, S4; ADR 0082): the one
    its tools were built with, which its runner drives."""

    def sweep_speech(self) -> int:
        """Delete what a crash between making the audio's file and unlinking it would leave.

        Normally zero, and the same floor :class:`~ela.composition.root.Ela` sweeps for the same
        reason: a node plays audio too, and start-up is the one moment it is certain to reach.
        """
        return sweep_speech_files(self.speech_dir)


def carried(tools: ToolRegistry, verifiers: VerifierRegistry) -> None:
    """Refuse a node that builds the tool of a capability it must verify, without the verifier.

    :data:`~ela.tools.VERIFIED_ON_THE_NODE` is what the Core lets go to a node **because the node
    verifies it**, so a node holding such a tool and not its verifier would receive work whose
    effect nobody could prove. In production the two are built together and this does not fire —
    it holds by its negative case, built with a registry of the tests' (M13.3, form E).

    :raises ConfigurationError: naming the capabilities whose verifier is missing.
    """
    have = {verifier.capability_id for verifier in verifiers.verifiers()}
    missing = sorted(
        tool.capability_id
        for tool in tools.tools()
        if tool.capability_id in VERIFIED_ON_THE_NODE and tool.capability_id not in have
    )
    if missing:
        raise ConfigurationError(
            f"this node would run {', '.join(missing)} without the verifier that proves it on this "
            "machine: the Core sends that work to a node because the node verifies it. The tool "
            "and its verifier are built together, or neither is."
        )


def build_node(
    config: NodeConfig,
    *,
    clock: Clock | None = None,
    speech: SpeechPort | None = None,
    speech_online: SpeechPort | None = None,
    system: str | None = None,
    power: PowerReading | None = None,
    python_version: tuple[int, int, int] | None = None,
    browser: NodeBrowser | None = None,
) -> NodeWorld:
    """Build a node from ``config``, in one function and with seven seams that are declared.

    ``system`` is what ``platform.system()`` answers, and it defaults to this machine's answer. It
    is a parameter so that a platform choice is proved by **naming** the system and never by being
    it (ADR 0031 §3): the conformance kit names the system it recites, and the composition it builds
    is then the same on every runner the suite happens to run on (M12.4 dec. G).

    ``clock`` and ``speech`` default to this machine's, and whoever wants another one **names it** —
    the shape :func:`~ela.composition.root.build` already has, and for the reason its docstring
    gives: "a declared parameter rather than a patched module, because a monkeypatch is invisible
    both to this text and to every architecture rule". ``speech`` is the second seam because the
    conformance suite runs ``voice.speak`` for real, and a node built from settings alone would
    speak out loud during the suite — ``ELA_VOICE_ENABLED`` is true by default and on macOS the
    voice is ``say``. The fake node has had a fake ``SpeechPort`` since M12.2 ("No TCC, no
    microphone, no screen, no keys"); this is how the real one gets the same thing without
    pretending to be something else.

    ``speech_online`` is the fourth, for the reason the declaration gave it (M12.4 dec. F): a node
    declares only the voices its machine can use, so the online voice's player — which looks for
    ``afplay`` on the filesystem — decides what a node promises, and a test asserting a declaration
    would otherwise say four tools on macOS and three on Ubuntu.

    ``power`` is the fifth, and it defaults to the reader of the named system (M12.3c). A test that
    asserts what a heartbeat carries names it, for the reason ``speech`` is named: otherwise the
    answer would depend on whether the machine running the suite is plugged in.

    ``python_version`` is the sixth, and it defaults to this interpreter's (M12.4 dec. B): on
    Windows a Python older than 3.12.4 is refused, and the refusal is proved by **naming** a
    version, never by patching the interpreter — the argument ``system`` already makes.

    ``browser`` is the seventh (M13.11, ADR 0075 §3): what :func:`the_node_s_browser` found at the
    asynchronous start-up — this function is synchronous, and asking whether a browser is there is
    not. With an adapter the node builds ``browser.read`` and ``browser.act`` and their verifiers
    on it, with the room of the pages held between two steps (:class:`NodePages`, ADR 0082);
    without, neither.

    :raises ConfigurationError: for a system no node of ELA knows (``operating_system``), before
        anything is built: a node declares what it runs on, and there it would have nothing true to
        say.

    :raises ConfigurationError: on Windows, for a Python older than :data:`ACL_SINCE`, before the
        state directory exists (M12.4 dec. B). **The only guarantee** of the directory that holds
        the secret: the project does not choose the Python of a Windows machine — ``uv`` uses the
        one it finds (M12.4, P0; ADR 0040 §2) —, and a directory made by an interpreter that
        ignores the mode would keep the profile's
        inherited ACL, because one that already exists is left as it is.

    :raises ConfigurationError: if the routing table names a provider nobody registered, or is
        empty. A provider with **no key** is not that: it registers ``UNAVAILABLE``, the router
        skips it, and ``model.complete`` fails with ``provider.unavailable`` without touching the
        network (ADR 0020 §2) — a node whose user never configured a key still runs, it just
        cannot call a model.
    """
    the_clock = SystemClock() if clock is None else clock
    ids = UuidGenerator()
    # A statement and not ``platform.system() if system is None else system``: architecture rule 37,
    # because the arm a ternary does not take costs the 100% branch gate nothing.
    if system is None:
        system = platform.system()
    # The same map the Core's ``local`` is declared with, and not a second list beside it.
    try:
        declared = operating_system(system)
    except UnsupportedOperatingSystemError as unknown:
        raise ConfigurationError(
            f"ELA has no node for this operating system ({system}): a node declares what it runs "
            "on, and here it would have nothing true to say."
        ) from unknown
    if python_version is None:
        python_version = sys.version_info[:3]
    # One statement per system that protects the secret differently, and before anything is built:
    # the refusal must come before the state directory exists (dec. B).
    permissions = PermissionMode.BITS
    if system == "Windows":
        if not mkdir_applies_the_acl(python_version):
            raise ConfigurationError(
                f"this Python is {'.'.join(map(str, python_version))}, and a node on Windows needs "
                f"{'.'.join(map(str, ACL_SINCE))} or later: before it, os.mkdir ignores the mode "
                "without saying so, and the directory that holds the node's secret would keep the "
                "ACL inherited from the profile. Install a later 3.12 and run the node again."
            )
        permissions = PermissionMode.ACL
    if power is None:
        power = power_reading(system)

    # The order of ADR 0022 §7, and the same three objects the Core builds: a provider, a registry
    # that holds it, a router over the two. The key is the **node's** — the order carries the call,
    # never the credentials (M12.1 D1) — and the routing table must be the Core's, or the verifier
    # of ``model.routed_as_asked`` recomputes a different route and refuses whatever came back
    # (M12.2 dec. L). On one machine that is one ``.env`` and invisible; on two it is the first
    # thing to break, which is why criterion 12 makes it fail with a reason.
    providers = ProviderRegistry((anthropic_provider(the_clock, ids, settings=config.anthropic),))
    try:
        policy = config.routing.policy()
        router = ModelRouter(policy, providers)
    except RoutingError as wrong:
        raise ConfigurationError(
            f"ELA_MODEL_ROUTES cannot be used ({wrong.code}): {wrong}. On a node it must be the "
            "same table the Core has, or every call the node answers fails verification."
        ) from wrong
    # The Core's check, with the Core's function (M14.6b, decision 21): a node whose ``.env`` pins
    # a model the list no longer has stops here, instead of refusing every call it is given.
    every_route_names_a_model(policy)

    # Beside the node's own state and never inside a workspace — a node has none — for the reason
    # ADR 0029 §1 gives about ``ELA_CAPTURE_DIR``: private working files of ELA go where nothing
    # syncs them. Not derived from a capture store as the Core's is, because a node has no capture
    # store either: what a test redirects here is ``ELA_NODE_STATE_DIR``.
    #
    # The state directory **first**, with its own mode (M12.3b). ``Path.mkdir(parents=True)`` makes
    # every missing parent with the default mode, so making ``speech/`` first — as this did until
    # M12.3b — left the directory that holds the node's secret ``0o755`` on any machine where the
    # Core had not made it already; ``write_identity``'s ``mkdir(0o700)`` then found it there.
    config.node.node_state_dir.mkdir(mode=DIRECTORY_MODE, parents=True, exist_ok=True)
    scratch = config.node.node_state_dir / "speech"
    scratch.mkdir(mode=DIRECTORY_MODE, exist_ok=True)

    # Built on every platform and answering everywhere: without a key or without a voice it reports
    # which of the two is missing and touches no network (ADR 0034 §5). Not behind the platform
    # branch — it is not a macOS adapter — which is the correction of 2026-09-09.
    #
    # Its **player** is the named system's, chosen in one place: :func:`online_player`.
    playing: SpeechPort
    if speech_online is not None:
        playing = speech_online
    else:
        online = ElevenLabsVoice(config.elevenlabs)
        playing = OnlineSpeechCommand(
            synthesise=online.synthesise,
            unconfigured=online.unconfigured,
            directory=scratch,
            binary=online_player(system),
        )

    # An ``if``, never ``X if darwin else Y`` (architecture rule 37): a ternary's untaken side costs
    # the 100% branch gate nothing, so a platform choice written that way is proved on the runner it
    # happens to run on and nowhere else. The Windows node's voice is System.Speech (M12.4 dec. D).
    local: SpeechPort
    if speech is not None:
        local = speech
    elif system == "Darwin":
        local = SaySpeechCommand(timeout=config.voice.voice_timeout, voice=config.voice.voice_name)
    elif system == "Windows":
        local = SapiSpeechCommand(timeout=config.voice.voice_timeout, voice=config.voice.voice_name)
    else:
        local = UnsupportedSpeech()

    # The root is the node's own, optional, and already refused by the settings if it is a link,
    # is or lies inside what the node uses to exist, or holds the node's home (M13.3; M13.17, ADR
    # 0074): since M13.17 it may hold the node's places, and the tools and verifiers refuse them at
    # every use. The tools of the filesystem and their verifiers are
    # built on it together, and ``carried`` checks that they were.
    disk = Disk()
    # The room of the pages the node holds between two steps (M13.11, S4; ADR 0082).
    pages = NodePages()
    tools = node_tools(
        clock=the_clock,
        ids=ids,
        router=router,
        providers=providers,
        speech=local,
        voice=config.voice.voice_name,
        voice_enabled=config.voice.voice_enabled,
        speech_online=playing,
        voice_id=config.elevenlabs.elevenlabs_voice_id,
        model=config.elevenlabs.elevenlabs_model,
        fs_root=config.filesystem.root,
        # What the node uses to exist (M13.14, ADR 0068): its root was checked against it, and no
        # write of the node reaches it.
        protected=config.own(),
        # One guard of the disk for the node (M13.17, ADR 0074), shared by its tools and verifiers.
        disk=disk,
        # The browser the start-up found (M13.11, ADR 0075 §3), and the room of the pages the node
        # holds between two steps (S4, ADR 0082).
        browser=None if browser is None else browser.browser,
        pages=pages,
        origin=https_origin if browser is None else browser.origin,
        # The profile of ELA on this node (M13.11, S2, 8): the two «with your accounts».
        accounts=None if browser is None else browser.accounts,
    )
    verifiers = node_verifiers(
        config.filesystem.root,
        config.own(),
        disk,
        browser=None if browser is None else browser.browser,
        browser_seconds=float(BROWSER_TIMEOUT_SECONDS),
        accounts=None if browser is None else browser.accounts,
    )
    carried(tools, verifiers)

    return NodeWorld(
        config=config,
        os=declared,
        clock=the_clock,
        ids=ids,
        tools=tools,
        verifiers=verifiers,
        voices=MappingProxyType({VOICE_TOOL_NAME: local, VOICE_ONLINE_TOOL_NAME: playing}),
        power=power,
        permissions=permissions,
        speech_dir=scratch,
        browser=NodeBrowser(NO_BROWSER) if browser is None else browser,
        pages=pages,
    )
