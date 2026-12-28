"""``browser.read`` and ``browser.act`` (spec §19): one page of a declared site, in ELA's own empty
browser (M13.4, ADR 0052).

**Every decision is here, and the adapter executes it to the letter** (M13.4 form K). The address is
composed — the origin of the site, then the path — and never read from a string of the plan, so the
target the Guardian judged and the host the browser goes to cannot be two. Where the main frame may
go is a function of this module, handed to the adapter (:func:`boundary`): the declared sites for a
read, **the site of the question and no other** for an action (decision 13). Which element, which
value, and every refusal are decided here, in the gate.

**What can be known without opening the page is refused before the question** (form G, decision 5):
the grammar of the site, of the path and of the selectors, the shape of the gestures and their
limits, and whether the browser the lock names is installed. Opening the page would be a visit the
audit does not record, so everything else is found after the yes — and never with an effect other
than the one approved. **Every element is awaited when it is needed** (M13.10, ADR 0065, revising
decision 7 of M13.4): each gesture waits for its own element — there, alone, visible — together
with the stop of its task, within the time of the tool and with no deadline of its own; a field is
refused if it declares itself secret right before the gesture that would fill it; and a read with
a selector waits for its element the same way. An element that comes after a gesture — a menu, a
second field, the button a message's text makes appear — is the reason.

**A secret field is refused, and the refusal does not protect the secret** (decision 6): it comes
after the yes, when the value is already in the plan, in the question and on the phone. It protects
the truth of this module's sentence — «the site sees a visitor, not your account» — and, for a card,
§30 until M14.1. Both recognitions are partial: a password in an ordinary text field passes.

**A page read is kept for the verifier**, under an opaque identifier in the result: the tool's word
about *which* page, never about what it shows (form I). Every other ending closes the browser —
**every one** (M13.4b): a result that did not succeed, the task stopped before its point, a
cancellation, an error this module does not name. Once ``open`` has returned, the page leaves
:meth:`_BrowserTool._run` handed over or closed.
"""

from __future__ import annotations

import asyncio
import re
from abc import abstractmethod
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any, ClassVar, Final
from urllib.parse import urlsplit

from ela.domain import (
    CapabilityId,
    DeviceId,
    ErrorMetadata,
    JsonMapping,
    JsonValue,
    PermissionDecision,
    StepId,
    TaskId,
)
from ela.permissions import (
    BROWSER_ACT,
    BROWSER_READ,
    EXPECT_MAX_LENGTH,
    FILLS_MAX,
    PATH_MAX_LENGTH,
    PATH_PATTERN,
    SELECTOR_MAX_LENGTH,
    SITE_PATTERN,
    VALUE_MAX_LENGTH,
)
from ela.ports import (
    CONTINUES,
    FIRST_GESTURE,
    KILLED,
    NAVIGATION,
    NO_PAGE_TO_CONTINUE,
    NODE_NUMBERS,
    NODE_UNANSWERED,
    QUESTION,
    Browser,
    BrowserFailed,
    BrowserNotInstalled,
    BrowserStopped,
    BrowserUnsupported,
    Clock,
    CoreUnanswered,
    IdGenerator,
    LeftSite,
    Opened,
    PageGone,
    Prospect,
    SiteUnreachable,
    StopPoint,
    TaskPages,
    TaskStop,
    Unanswered,
    Visit,
    killed_counted,
)
from ela.tools.base import ARGUMENTS_INVALID, Outcome, Tool

__all__ = [
    "ACTS",
    "ACTS_ON",
    "ANOTHER_PAGE",
    "DOWNLOAD_REFUSED",
    "UNANSWERED",
    "ASKED_FOR_NOTHING",
    "BROWSER_ACT_TOOL_NAME",
    "BROWSER_CODES",
    "BROWSER_READ_TOOL_NAME",
    "BROWSER_TIMEOUT_SECONDS",
    "ELEMENT_AMBIGUOUS",
    "ELEMENT_MISSING",
    "FAILED",
    "HTTP_STATUS",
    "LEFT_SITE",
    "LEFT_WHILE_WAITING",
    "NOT_INSTALLED",
    "NO_PAGE_TO_CONTINUE",
    "OPENS",
    "READS_ON",
    "SECRET_AUTOCOMPLETE",
    "SELECTOR_EXAMPLES",
    "SELECTOR_GRAMMAR",
    "SITE",
    "SECRET_FIELD",
    "STOPPED",
    "STOPPED_AT",
    "TEXT_MAX_BYTES",
    "TIMEOUT",
    "UNREACHABLE",
    "UNSUPPORTED_SYSTEM",
    "BrowserActTool",
    "BrowserReadTool",
    "Browsing",
    "boundary",
    "cut",
    "https_origin",
    "origin_of",
    "place_of",
]

BROWSER_READ_TOOL_NAME: Final = "browser-read"
BROWSER_ACT_TOOL_NAME: Final = "browser-act"

BROWSER_TIMEOUT_SECONDS: Final = 30
"""How long a browser step has to open, look and act — and the verifier to see its text appear
(decision 8). **A decision, not a median**: a local page is read in 18 ms and ``example.com`` in 119
(M3), and the real time is the site's, as a program decides a command's (ADR 0047 §7). Thirty
seconds are a hundred times the slowest cold read measured over the network (333 ms), and a ceiling
to how
long a run stays hanging. The question shows it; no argument changes it."""

TEXT_MAX_BYTES: Final = 65536
"""How much of a page's text a read keeps: **the beginning**, cut on a character (form I). A
decision — the terminal's ceiling per stream (ADR 0047 §8) —, not a measure."""

NOT_INSTALLED: Final = "browser.not_installed"
"""The browser the lock names is not on this machine: refused before the question, from its
executable; and in the run, from the launch that does the work."""
UNSUPPORTED_SYSTEM: Final = "browser.unsupported_system"
"""ELA does not know where the browser would be on this system: refused before the question, like
:data:`NOT_INSTALLED`, and not called that — installing would not change the answer."""
NOT_INSTALLED_MESSAGE: Final = (
    "the browser ELA uses is not installed on this machine: run "
    "`uv run playwright install --only-shell chromium`"
)
UNREACHABLE: Final = "browser.unreachable"
"""The page did not answer."""
HTTP_STATUS: Final = "browser.http_status"
"""The page answered with a status of 400 or more: an error page is not the information asked, and
not the form to fill."""
LEFT_SITE: Final = "browser.left_site"
"""A navigation of the main frame went outside the boundary, and was not sent (form F) — or
**the page is outside it**, and ELA read nothing of it and did nothing on it (M13.4f, ADR 0064
§4). Two sentences, never one for both: in the first nothing left; in the second the page is
somewhere ELA does not work."""
ELEMENT_MISSING: Final = "browser.element_missing"
"""A selector finds no element on the page."""
ELEMENT_AMBIGUOUS: Final = "browser.element_ambiguous"
"""A selector finds more than one element: which one would be a guess."""
SECRET_FIELD: Final = "browser.secret_field"
"""A field to fill declares itself a password, a one-time code or a card (decision 6)."""
TIMEOUT: Final = "browser.timeout"
"""The step was still at work after :data:`BROWSER_TIMEOUT_SECONDS`, and ELA closed the browser."""
STOPPED: Final = "browser.stopped"
"""ELA was stopping, and closed the browser. Not :data:`TIMEOUT`: the time had not run out."""
FAILED: Final = "browser.failed"
"""Anything else the engine raised, by its type's name: poor, and said (form J)."""
PAGE_MOVED: Final = "browser.page_moved"
"""**The page a step continues on moved since the question showed it** (M13.11, S4; ADR 0082; answer
297): on a node, before the point; nothing was done on it. Not retryable: the plan asks again."""
MOVED_TO: Final = "moved_to"
"""The key of the output of :data:`PAGE_MOVED`: where the page is now, host and path — in the
output, because a path is never in the sentence of an error (ADR 0052 §12)."""
NO_PAGE: Final = (
    "the task of this step keeps no page on {browser} — a step continues only on the page the "
    "step right before it in the same task left, on the same browser, and that page is closed "
    "when the task ends, when the task opens another, when what it waited for ran out, and when "
    "ELA stops"
)

BROWSER_CODES: Final[frozenset[str]] = frozenset(
    {
        NOT_INSTALLED,
        UNSUPPORTED_SYSTEM,
        UNREACHABLE,
        HTTP_STATUS,
        LEFT_SITE,
        ELEMENT_MISSING,
        ELEMENT_AMBIGUOUS,
        SECRET_FIELD,
        TIMEOUT,
        STOPPED,
        FAILED,
    }
)

ANOTHER_PAGE: Final = "another_page"
"""The key of a result that says its page opened another page, which was stopped (M13.4f,
ADR 0064 §5): the origin of what that page first asked for — never the rest of the address —,
or :data:`ASKED_FOR_NOTHING`. Absent when the page opened none. A step does not fail for it: a
site that opens a window by itself would fail a read that worked."""
ASKED_FOR_NOTHING: Final = "a page that had asked for nothing"
"""What :data:`ANOTHER_PAGE` says of a page that was opened and had made no request by then."""

SITE: Final = "site"
"""What the target of the two capabilities is called, in the tools' own word (M13.2 dec. 12)."""
LEFT_WHILE_WAITING: Final = "left_while_waiting"
"""The key of the result of a step that continued on a page (M13.10, ADR 0065 §3): the origin of
the last navigation the boundary refused **while the page waited between two steps** — never the
rest of the address. Absent when nothing was refused meanwhile. The step does not fail for it:
nobody's step was running, as for :data:`ANOTHER_PAGE`."""
DOWNLOAD_REFUSED: Final = "download_refused"
"""The key of a result whose page started **a download nobody's step asked for** while the door of
the downloads was closed (M13.13, ADR 0066): the origin of its address — never the rest —, and
nothing of it was written. Absent when there was none. The step does not fail for it, as for
:data:`ANOTHER_PAGE`."""
UNANSWERED: Final = "unanswered"
"""The key of a result whose page is **the browser's own page**: the site did not answer at the
address asked, and the browser shows a page of its own (M13.9b, ADR 0066; answer 16 of the review
of its SPEC). The place of that address — host and path, never the query (:func:`place_of`) —,
inside the boundary: outside it the page is another site's, ``browser.left_site``. Absent for a
page that answered. The step does not fail for it; the verifier, which finds the browser's page in
its look, does."""
STOPPED_AT: Final = "stopped_at"
"""The key of a result that says at which gesture a sequence stopped, counted from 1 (M13.10): the
first gesture that was not made. Absent when every gesture was made."""

OPENS: Final = (
    "opens this address in ELA's own browser, which is empty — no cookies, no logins: the site "
    "sees a visitor, not you — and reads the page; it fills in nothing and clicks nothing"
)
"""What a yes to a read does, said by the capability (ADR 0045 §6): asked only when a step asks."""
ACTS: Final = (
    "fills in and clicks on this site, in ELA's own browser, which is empty — no cookies, no "
    "logins: the site sees a visitor, not your account —; what it sends (a form, a message, an "
    "order) ELA cannot know before it happens, nor take back after"
)
"""What a yes to an action does (form G): it **can** send, always — said of the capability, never
guessed from the argument —, and the browser holds nothing of the user's (form C)."""
READS_ON: Final = (
    "opens no page: it reads the page the step right before it in this task left open, where that "
    "page is now, in ELA's own browser, which is empty — the site sees the visitor of that step, "
    "with what the site gave it then, not you —; it fills in nothing and clicks nothing"
)
"""What a yes to a read that continues does (M13.10, ADR 0065 §3): «a visitor, not you» stays
true of whose the browser is, and the visitor of step 2 carries the cookies of step 1."""
ACTS_ON: Final = (
    "opens no page: it fills in and clicks on the page the step right before it in this task left "
    "open, where that page is now, in ELA's own browser, which is empty — the site sees the "
    "visitor of that step, not your account —; what it sends (a form, a message, an order) ELA "
    "cannot know before it happens, nor take back after"
)
"""What a yes to an action that continues does."""

SECRET_AUTOCOMPLETE: Final[frozenset[str]] = frozenset(
    {"current-password", "new-password", "one-time-code", "cc-number", "cc-csc"}
)
"""The ``autocomplete`` tokens a field declares itself secret with (decision 6), beside
``type="password"`` and every ``cc-exp`` token. A site that does not declare its fields passes:
the recognition is partial, and the question — which shows the values — is what remains."""

SELECTOR_EXAMPLES: Final = ('input[name="custname"]', 'button:has-text("Submit order")')
"""Two selectors as the grammar wants them: an attribute, and a text that Playwright's CSS finds."""

SELECTOR_GRAMMAR: Final = (
    "a selector is CSS as Playwright reads it, pseudo-classes included — "
    f"{SELECTOR_EXAMPLES[0]}, {SELECTOR_EXAMPLES[1]} —, with no prefix such as text= or xpath=, "
    "no '>>' and no quotes at its start; it must name exactly one element on the page"
)
"""The grammar of a selector, written once (decision 44 of the review of M14.3's second round): the
refusal of :func:`_selector` says it, and so do the tools of a guided session to their model — who
chooses writes, and who gives the tool says the grammar."""

_ENGINE_SWITCH: Final = re.compile(r"^\s*(?:[\"']|//|\.\.|[\w-]+(?::[\w-]+)*=)")
"""The start of a selector that would make Playwright choose another engine (form H): quotes are
text, ``//`` and ``..`` are XPath, ``name=`` is the engine ``name``. ``>>`` chains engines and is
refused apart."""


def origin_of(url: str) -> str:
    """``scheme://host[:port]`` of ``url``, lower-cased: what the boundary compares, and what a
    refusal names — never the path, and never a user or a password written before the host."""
    parts = urlsplit(url)
    try:
        port = parts.port
    except ValueError:  # a port that is not a number: the origin is what can be said of it
        port = None
    host = parts.hostname or ""
    return f"{parts.scheme.lower()}://{host}" + ("" if port is None else f":{port}")


UNREADABLE: Final = "an address that cannot be read"
"""What :func:`place_of` says of a text no address can be read from."""


def place_of(address: str) -> str:
    """``host[:port]/path`` of ``address``: where a page is, as a result may say it (M13.9,
    decision 106).

    **Never the query or the fragment**, where a site writes what it was asked with; never a
    user or a password written before the host; never what a site writes after a semicolon in
    a step of the path, which is where some keep the id of a session. A page that is not a
    site's is told by its scheme — and by its host when it has one, as the browser's own pages
    do —, and **never by what follows**: for a page that is its own address, that is the page.

    For a result, which is the user's own content coming back to the user: a path is in no
    sentence of an error, because that goes to the audit (ADR 0052 §12)."""
    try:
        parts = urlsplit(address)
    except ValueError:
        return UNREADABLE
    scheme, host = parts.scheme.lower(), parts.hostname or ""
    path = "/".join(step.partition(";")[0] for step in parts.path.split("/")) or "/"
    if scheme not in {"http", "https"}:
        if host:
            return f"{scheme}://{host}{path}"
        return f"{scheme}:{parts.path}" if scheme == "about" else f"{scheme}:"
    if not host:
        return UNREADABLE
    try:
        port = parts.port
    except ValueError:  # a port that is not a number: the place is what can be said of it
        port = None
    if ":" in host:
        host = f"[{host}]"
    return host + ("" if port is None else f":{port}") + path


def https_origin(site: str) -> str:
    """The origin of a site in production: ``https`` and the site, nothing else (form E)."""
    return f"https://{site}"


def boundary(origins: frozenset[str]) -> Callable[[str], bool]:
    """Whether a navigation of the main frame to ``url`` may be sent: its origin is one of these
    (form F). ``http`` against ``https`` is another origin, and so is another port."""

    def allowed(url: str) -> bool:
        return origin_of(url) in origins

    return allowed


def cut(text: str) -> tuple[str, int, int]:
    """The beginning of ``text`` that fits :data:`TEXT_MAX_BYTES`, on a character, with the bytes
    kept and the bytes there were."""
    data = text.encode()
    kept = data[:TEXT_MAX_BYTES].decode(errors="ignore")
    return kept, len(kept.encode()), len(data)


@dataclass(frozen=True, slots=True)
class Browsing:
    """What the composition hands the two tools, once (M13.4).

    ``sites`` is ``ELA_BROWSER_SITES`` — the same tuple the catalogue's scope is —; ``origin`` gives
    the origin of a site, ``https`` in production (:func:`https_origin`) and a local server in the
    tests of the real browser: the seam is here, in the gate, and ``build()`` is held to ``https``
    by a test of its wiring (form E).
    """

    sites: tuple[str, ...]
    origin: Callable[[str], str] = https_origin
    timeout_seconds: int = BROWSER_TIMEOUT_SECONDS


@dataclass(slots=True)
class _Done:
    """What a step has done by now (M13.10): how many gestures were made, of how many, which one is
    waiting for its element — in the words its refusal would use —, and whether a login has asked
    for its click. What a time that runs out, a stop or a refusal says is read from here."""

    made: int = 0
    total: int = 0
    waiting: str | None = None
    click_asked: bool = False


FELL: Final = (
    TimeoutError,
    BrowserNotInstalled,
    SiteUnreachable,
    BrowserStopped,
    LeftSite,
    BrowserFailed,
    PageGone,
)
"""What the run of a browser tool can fall with and turn into a result (:meth:`_BrowserTool._fell`).
``ToolStopped`` is not here: a task stopped at the tool's point leaves as it is."""


def _retrieved(task: asyncio.Future[Any]) -> None:
    """Retrieve what a wait that was abandoned ended with, so that nobody is told of it later."""
    if not task.cancelled():
        task.exception()


@dataclass(frozen=True, slots=True)
class _Call:
    """A browser call that would start: the facts of the question, and what the page needs."""

    visit: Visit
    fills: tuple[tuple[str, str], ...]
    click: str | None
    selector: str | None
    allowed: Callable[[str], bool]
    continues: bool = False
    """The call continues on the page its task keeps, and opens none (M13.10, ADR 0065 §3)."""
    task: TaskId | None = None
    step: StepId | None = None
    """The task and the step of the call, from its decision: whose page it continues on, and
    whose page it leaves."""


class _BrowserTool(Tool):
    """What the two browser tools share: the checks before the question, and the page's life."""

    relocatable: ClassVar[bool] = False
    """**Not relocatable** (form A): a page opened from another machine is another visit — another
    address, another hour. Since M13.11 ``browser.read`` and ``browser.act`` travel to a node with
    a browser (ADR 0075 §2), and a step placed there runs there: placed, never moved."""
    does: ClassVar[str]
    acts: ClassVar[bool]
    continuing: ClassVar[str] = ""
    """What a yes to a call that continues does, in the question's place of :attr:`does`; empty
    for a tool that never continues (M13.10, ADR 0065 §3)."""
    profile: ClassVar[bool] = False
    """Whether the browser is the one with the user's accounts: what the room of the pages says of
    a page it keeps — and what makes the question of the call name its machine, on the Core too
    (M13.11, 353)."""

    def __init__(
        self,
        capability_id: CapabilityId,
        browsing: Browsing,
        browser: Browser,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str,
        pages: TaskPages,
    ) -> None:
        super().__init__(capability_id, clock, ids, name=name)
        self._browsing = browsing
        self._browser = browser
        self._pages = pages

    async def prospect(self, arguments: JsonMapping, task: TaskId | None = None) -> Prospect:
        """What this call would do, and what the question names (form G): the shape and the
        grammar, then whether the shell is there — asked here, before the question, and **not in
        the run**, where the launch that does the work says it (decision 2 of the review of
        2026-09-30: asking there cost a browser more at every step).

        A call that continues (M13.10, ADR 0065 §3) asks the room whether ``task`` keeps a page
        on this browser — without one nobody is asked a yes that cannot help — and the question
        names **where that page is now**, by its host and path, never its query."""
        looked = self._shaped(arguments)
        if not isinstance(looked, Outcome) and looked.continues:
            looked = await self._where(looked, task)
        if not isinstance(looked, Outcome):
            missing = await self._installed(task)
            if missing is not None:
                looked = missing
        if isinstance(looked, Outcome):
            return Prospect(
                refusal=ErrorMetadata(
                    code=looked.code or ARGUMENTS_INVALID,
                    message=looked.message,
                    tool_name=self.name,
                    retryable=looked.retryable,
                )
            )
        return Prospect(visit=looked.visit)

    async def asserted(
        self,
        arguments: JsonMapping,
        task: TaskId | None = None,
        machine: DeviceId | None = None,
    ) -> Prospect:
        """What a call placed on a node asserts (M13.11, ADR 0075 §6), **without looking at a
        browser**: the browser is the node's, and ELA has not opened anything there. The shape and
        the grammar — the question names the address in full, the fields and the click.

        ***Since S4*** (ADR 0082; the adversary after 322, 8; point 13): **a call that continues
        names where the page of its task is held on** ``machine`` — host and path, as the node
        said them at the end of the step before, read from the room of the Core — and is refused
        here, before any question, with ``browser.no_page_to_continue`` when the room holds no page
        of the task on that machine: the second door, beside the placement. Until S4 every call
        that continues was refused here."""
        looked = self._shaped(arguments)
        if not isinstance(looked, Outcome) and looked.continues:
            looked = await self._held_on(looked, task, machine)
        if isinstance(looked, Outcome):
            return Prospect(
                refusal=ErrorMetadata(
                    code=looked.code or ARGUMENTS_INVALID,
                    message=looked.message,
                    tool_name=self.name,
                    retryable=looked.retryable,
                )
            )
        return Prospect(visit=looked.visit)

    async def _held_on(
        self, call: _Call, task: TaskId | None, machine: DeviceId | None
    ) -> _Call | Outcome:
        """The call that continues on a node, with where the page of its task is held there — or
        the refusal."""
        place = (
            None if task is None or machine is None else await self._pages.place_on(task, machine)
        )
        if place is None:
            return Outcome(
                {},
                NO_PAGE_TO_CONTINUE,
                f"{self._no_page()} on that machine: no question is asked",
            )
        return replace(call, visit=replace(call.visit, address=place))

    async def _where(self, call: _Call, task: TaskId | None) -> _Call | Outcome:
        """The call that continues, with where the page of its task is now — or the refusal."""
        where = None if task is None else await self._pages.where(task, self._browser)
        if where is None:
            return Outcome({}, NO_PAGE_TO_CONTINUE, f"{self._no_page()}: no question is asked")
        return replace(call, visit=replace(call.visit, address=place_of(where)))

    def _no_page(self) -> str:
        return NO_PAGE.format(
            browser="ELA's browser with your accounts" if self.profile else "ELA's empty browser"
        )

    async def _installed(self, task: TaskId | None = None) -> Outcome | None:
        """Whether the shell is there, from its executable and without starting it (form G)."""
        try:
            async with asyncio.timeout(self._browsing.timeout_seconds):
                installed = await self._browser.installed()
        except TimeoutError:
            return Outcome(
                {},
                FAILED,
                "the browser did not say whether it is installed within "
                f"{self._browsing.timeout_seconds} s",
            )
        except BrowserStopped:
            return Outcome({}, STOPPED, "ELA was stopping: no browser was started")
        except BrowserUnsupported as system:
            return Outcome(
                {},
                UNSUPPORTED_SYSTEM,
                f"ELA does not know where the browser would be on this system ({system}), so it "
                "cannot say whether it is there: no question is asked",
            )
        except BrowserFailed as failed:
            return Outcome(
                {}, FAILED, f"whether the browser is installed could not be read: {failed}"
            )
        if not installed:
            return Outcome({}, NOT_INSTALLED, NOT_INSTALLED_MESSAGE)
        return None

    def _shaped(self, arguments: JsonMapping) -> Outcome | _Call:
        site, path, continues = (
            arguments.get("site"),
            arguments.get("path"),
            arguments.get(CONTINUES),
        )
        if not isinstance(site, str) or re.fullmatch(SITE_PATTERN, site) is None:
            return Outcome({}, ARGUMENTS_INVALID, "site must be a host name, such as example.com")
        if continues is not None:
            return self._continuing(arguments, site, path, continues)
        if (
            not isinstance(path, str)
            or len(path) > PATH_MAX_LENGTH
            or re.fullmatch(PATH_PATTERN, path) is None
        ):
            return Outcome(
                {},
                ARGUMENTS_INVALID,
                "path must begin with / and hold only the characters of a URL",
            )
        address = self._browsing.origin(site) + path
        return self._gestures(arguments, site, address)

    def _continuing(
        self, arguments: JsonMapping, site: str, path: object, continues: object
    ) -> Outcome | _Call:
        """A call that continues on the page its task keeps (M13.10, ADR 0065 §3): ``continues``
        is ``true``, and there is **no** ``path`` — the call does not navigate —; ``site`` stays,
        the target of the Guardian and the boundary the page is taken back with."""
        if not self.continuing:
            return Outcome(
                {},
                ARGUMENTS_INVALID,
                f"{self.name} never continues on a page: it opens its own",
            )
        if continues is not True or path is not None:
            return Outcome(
                {},
                ARGUMENTS_INVALID,
                "a step either opens a page (path) or continues on the one its task keeps "
                "(continues: true) — exactly one of the two",
            )
        looked = self._gestures(arguments, site, "")
        if isinstance(looked, Outcome):
            return looked
        return replace(looked, continues=True, visit=replace(looked.visit, does=self.continuing))

    @abstractmethod
    def _gestures(self, arguments: JsonMapping, site: str, address: str) -> Outcome | _Call:
        """The part of the call only one of the two capabilities has."""

    def _visit(self, site: str, address: str, gestures: tuple[str, ...], expect: str) -> Visit:
        return Visit(
            site=site,
            label=SITE,
            does=self.does,
            address=address,
            gestures=gestures,
            expect=expect,
            timeout_seconds=self._browsing.timeout_seconds,
            with_your_accounts=self.profile,
        )

    async def _run(self, arguments: JsonMapping, stop: TaskStop) -> Outcome:
        """Never the way in (M13.10): a call of the browser is a step of a task — what it
        continues on and what it leaves are its task's —, and the task is in its decision
        alone (:meth:`_decided`), never in an argument a plan writes."""
        return Outcome({}, ARGUMENTS_INVALID, "a call of the browser runs only with its decision")

    async def _decided(
        self,
        decision: PermissionDecision,
        arguments: JsonMapping,
        stop: TaskStop,
        named: JsonMapping,
        sites: tuple[str, ...] | None = None,
    ) -> Outcome:
        """The call, with the task and the step its decision is for (M13.10, ADR 0065 §3) — and,
        on a node, with the boundary its order carried (M13.11, ADR 0075 §5; answer 273)."""
        looked = self._shaped(arguments)
        if isinstance(looked, Outcome):
            return looked
        if sites is not None:
            looked = self._bounded(looked, sites)
        return await self._ran(self._of(looked, decision), stop)

    def _bounded(self, call: _Call, sites: tuple[str, ...]) -> _Call:
        """The call within the boundary a node's order carried: unchanged for a tool whose boundary
        is the one site of its question — ``browser.act``, ADR 0052 §6 —; ``browser.read``'s is the
        whole list of the declared sites, and it overrides this."""
        return call

    def _of(self, call: _Call, decision: PermissionDecision) -> _Call:
        return replace(call, task=decision.task_id, step=decision.step_id)

    async def _ran(self, looked: _Call, stop: TaskStop) -> Outcome:
        """The run of a call already shaped, **and what its closings killed** (M13.11, ADR 0075
        §7): the opening is named before the browser is asked — the step's id —, and what the
        closings of that opening killed is read, and taken away, in a ``finally``: cancelled or
        not, two steps never share it. A kill at the tool's time is in its ``browser.timeout``."""
        opening = "" if looked.step is None else str(looked.step)
        try:
            outcome = await self._ran_on(looked, stop, opening)
        finally:
            # Awaited, and it never suspends: a cancelled caller still reads its own names.
            killed = await self._browser.killed_under(opening) if opening else ()
        if killed:
            said: dict[str, JsonValue] = dict(killed_counted(killed).items())
            outcome = replace(outcome, output={**outcome.output, KILLED: said})
        return outcome

    async def _ran_on(self, looked: _Call, stop: TaskStop, opening: str) -> Outcome:
        """The run itself: the page opened — or taken back from the room, for a call that
        continues —, the work, every way out."""
        site = looked.visit.site
        done = _Done()
        opened: Opened | None = None
        taken: str | None = None
        handed_over = False
        try:
            try:
                async with asyncio.timeout(self._browsing.timeout_seconds):
                    if looked.continues:
                        taken = await self._taken(looked)
                        if taken is None:
                            return self._without_a_page()
                        moved = await self._moved(looked, taken)
                        if moved is not None:
                            return moved
                        if not self.acts:
                            # The point of a read, right before the first use of the page (M6.3c):
                            # a stopped task leaves the page unread — asked first, on a node the
                            # question (M13.11, ADR 0080).
                            await stop.asked(NAVIGATION)
                            stop.listen(NAVIGATION)
                        opened = await self._browser.resume(taken, looked.allowed)
                    else:
                        if looked.task is not None:
                            # The same task opens another page: the one it keeps is closed first.
                            await self._pages.release(looked.task)
                        opened = await self._opened(looked, stop, opening)
                    outcome = await self._on_the_page(looked, opened, done, stop)
            except FELL as fell:
                outcome = self._fell(fell, site, done, opened)
            if opened is not None:
                outcome = await self._with_another_page(opened, outcome)
                if opened.waited is not None:
                    outcome = replace(
                        outcome,
                        output={**outcome.output, LEFT_WHILE_WAITING: origin_of(opened.waited)},
                    )
            if opened is not None and outcome.succeeded:
                await self._handed_over(looked, opened.page)
                handed_over = True
            return outcome
        finally:
            # Every way out (M13.4b): the page is handed over, or it is closed — once. A result
            # that did not succeed; the task stopped before its point (M6.3c), which leaves with
            # ``ToolStopped``; a cancellation, which leaves as the cancellation it is — turned into
            # a result it would not cancel —; an error this method does not name. A page taken
            # back from the room is this step's from then on, and goes the same way.
            page = opened.page if opened is not None else taken
            if page is not None and not handed_over:
                await self._browser.close(page)

    def _fell(self, fell: BaseException, site: str, done: _Done, opened: Opened | None) -> Outcome:
        """What a run says of what it fell with — one of :data:`FELL`, in the order a browser
        can fall: its time, the browser that is not there, the site that does not answer, ELA
        stopping, the page outside the boundary, and the browser itself. In one place because a
        download that opens no page of its own falls in the same ways (M13.13)."""
        if isinstance(fell, TimeoutError):
            return self._timed_out(site, done)
        if isinstance(fell, BrowserNotInstalled):
            return Outcome({}, NOT_INSTALLED, NOT_INSTALLED_MESSAGE)
        if isinstance(fell, SiteUnreachable):
            return Outcome({}, UNREACHABLE, f"the page of {site} did not answer: {fell}")
        if isinstance(fell, BrowserStopped):
            return Outcome(
                self._partial(done),
                STOPPED,
                f"ELA stopped while the page of {site} was open{self._after(done)}",
            )
        if isinstance(fell, LeftSite):
            # The one predicate, asked by whoever holds the page at every use of it
            # (ADR 0064 §4): nothing of that page is in this result, whatever had been read.
            return self._elsewhere(site, fell.address, done, opened)
        return Outcome(
            self._partial(done),
            FAILED,
            f"the browser failed on the page of {site}: {type(fell).__name__}"
            f"{': ' + str(fell) if str(fell) else ''}{self._after(done)}",
        )

    async def _taken(self, call: _Call) -> str | None:
        """The page the task of a call that continues keeps on this browser, now the step's."""
        if call.task is None:
            return None
        return await self._pages.take(call.task, self._browser)

    async def _moved(self, call: _Call, page: str) -> Outcome | None:
        """**The page moved since the question showed it** (M13.11, S4; answer 297; the adversary
        after 322, 2): on a node the order says where the page must be, and the step verifies it
        right after the take, before its point — host and path only. Where it is now goes in the
        output, never in the sentence, which reaches the audit (ADR 0052 §12). The page is this
        step's: it is closed on the way out. ``None`` where nobody says (the Core), or where the
        page is."""
        expected = None if call.task is None else await self._pages.expected(call.task)
        if expected is None:
            return None
        where = await self._browser.where(page)
        if where is None:
            # Gone between the take and this look: no page to continue on.
            return self._without_a_page()
        now = place_of(where)
        if now == expected:
            return None
        return Outcome(
            {**self._partial(_Done()), MOVED_TO: now},
            PAGE_MOVED,
            "the page this step continues on is no longer where the question showed it: nothing "
            "was done on it",
        )

    def _without_a_page(self) -> Outcome:
        """The task keeps no page on this browser after the yes: ELA restarted meanwhile, or what
        the task waited for ran out. Nothing was done."""
        after = "; the yes was spent, and nothing was done" if self.acts else ": nothing was read"
        return Outcome(self._partial(_Done()), NO_PAGE_TO_CONTINUE, f"{self._no_page()}{after}")

    async def _handed_over(self, call: _Call, page: str) -> None:
        """A page that worked goes to the room, when the step right after this one continues on
        it — the room holds it, and the verifier's look leaves it open —, or to the verifier,
        which closes it with its look."""
        if call.task is not None and call.step is not None:
            kept = await self._pages.leave(
                call.task, call.step, page, self._browser, profile=self.profile
            )
            if kept:
                return
        await self._browser.keep(page)

    async def _opened(self, call: _Call, stop: TaskStop, opening: str = "") -> Opened:
        """The page of the call, opened: as the browser opens any page, under ``opening``."""
        return await self._browser.open(call.visit.address, call.allowed, stop, opening)

    async def _awaited(
        self, page: str, selector: str, stop: TaskStop, done: _Done, words: str
    ) -> int | None:
        """How many elements ``selector`` finds once one of them is visible — or ``None`` when the
        stop of the task came first (M13.10). **The engine waits, and the stop is listened to
        while it does**: no deadline of its own, the tool's is the one, and while the wait lasts
        ``done`` says which element is awaited, in ``words``, for the refusal of a time that runs
        out there."""
        done.waiting = words
        waiting = asyncio.ensure_future(self._browser.appeared(page, selector))
        halted = asyncio.ensure_future(stop.stopped())
        try:
            await asyncio.wait({waiting, halted}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            halted.cancel()
            if not waiting.done():
                waiting.cancel()
                waiting.add_done_callback(_retrieved)
        if not waiting.done() or waiting.cancelled():
            return None
        found = waiting.result()
        done.waiting = None
        return found

    def _timed_out(self, site: str, done: _Done) -> Outcome:
        """The time of the step ran out: while an element was awaited it is that element that is
        missing, and the refusal says which; at any other moment the page was still at work."""
        if done.waiting is not None:
            return Outcome(
                self._partial(done),
                ELEMENT_MISSING,
                f"{done.waiting} names no visible element on the page of {site} within the "
                f"{self._browsing.timeout_seconds} s of the step{self._after(done)}",
            )
        return Outcome(self._partial(done), TIMEOUT, self._still_at_work(site, done))

    async def _on_the_page(
        self, call: _Call, opened: Opened, done: _Done, stop: TaskStop
    ) -> Outcome:
        """What happens once the page is open: the refusals of the page, then the work."""
        site = call.visit.site
        if opened.left is not None:
            return Outcome({}, LEFT_SITE, self._left(site, origin_of(opened.left)))
        if opened.status is None:
            return Outcome({}, UNREACHABLE, f"the page of {site} gave no answer")
        if opened.status >= 400:
            return Outcome(
                {"status": opened.status},
                HTTP_STATUS,
                f"the page of {site} answered {opened.status}",
            )
        return await self._work(call, opened, done, stop)

    @abstractmethod
    async def _work(self, call: _Call, opened: Opened, done: _Done, stop: TaskStop) -> Outcome:
        """What the capability does on a page that answered, on its own site."""

    def _inside(self) -> str:
        """What the boundary of this tool is, in the words of its refusals."""
        return "a declared site" if not self.acts else "the site the question named"

    def _left(self, site: str, left: str) -> str:
        return (
            f"the page of {site} went to {left}, which is not {self._inside()}: the browser did "
            "not follow, and nothing was sent there"
        )

    def _elsewhere(self, site: str, address: str, done: _Done, opened: Opened | None) -> Outcome:
        """The page is outside the boundary: said by its origin alone, with what had been done
        by then — and nothing of the page, which is not handed to the verifier either."""
        made: dict[str, JsonValue] = self._partial(done)
        if done.made and opened is not None:
            made = {"status": opened.status, **made}
        return Outcome(
            made,
            LEFT_SITE,
            f"the page of {site} is at {origin_of(address)}, which is not {self._inside()}: ELA "
            f"read nothing of that page and does nothing more on it{self._after(done)}",
        )

    async def _with_another_page(self, opened: Opened, outcome: Outcome) -> Outcome:
        """The outcome, saying that the page opened another page when it did (decision 123), and
        that it started a download nobody asked for (M13.13): always — whatever the step did —,
        and with the origin alone."""
        more: dict[str, JsonValue] = {}
        another = await self._browser.another(opened.page)
        if another is not None:
            more[ANOTHER_PAGE] = (
                ASKED_FOR_NOTHING if another.address is None else origin_of(another.address)
            )
        refused = await self._browser.refused_download(opened.page)
        if refused is not None:
            more[DOWNLOAD_REFUSED] = origin_of(refused)
        if not more:
            return outcome
        return replace(outcome, output={**outcome.output, **more})

    async def _gesture(self, done: _Done, gesture: Awaitable[None]) -> None:
        """A gesture, counted when it was made — **also when the page was found elsewhere once
        it was**: a gesture that happened is not reported as one that did not, or an action
        would be asked again on that word."""
        try:
            await gesture
        except LeftSite as elsewhere:
            if elsewhere.made:
                done.made += 1
            raise
        done.made += 1

    def _still_at_work(self, site: str, done: _Done) -> str:
        """What the step says when its time ran out, with what had been done by then."""
        return (
            f"the page of {site} was still at work after {self._browsing.timeout_seconds} s: "
            f"ELA closed the browser{self._after(done)}"
        )

    def _partial(self, done: _Done) -> dict[str, JsonValue]:
        return {"gestures": done.made} if self.acts else {}

    def _after(self, done: _Done) -> str:
        if not self.acts:
            return ""
        if done.made == 0:
            return "; no gesture was made"
        return "; 1 gesture was made" if done.made == 1 else f"; {done.made} gestures were made"


class BrowserReadTool(_BrowserTool):
    """Opens one page of a declared site and reads its text (§19, **LOW**)."""

    error_codes: ClassVar[frozenset[str]] = frozenset(
        {ARGUMENTS_INVALID, NO_PAGE_TO_CONTINUE, PAGE_MOVED, *BROWSER_CODES}
    ) - {SECRET_FIELD}
    output_keys: ClassVar[frozenset[str]] = frozenset(
        {
            MOVED_TO,
            "address",
            "status",
            "title",
            "text",
            "shown",
            "total",
            "page",
            ANOTHER_PAGE,
            LEFT_WHILE_WAITING,
            DOWNLOAD_REFUSED,
            KILLED,
            *NODE_NUMBERS,
        }
    )
    audit_numbers: ClassVar[frozenset[str]] = frozenset({"status", "shown", "total", *NODE_NUMBERS})
    """Numbers, and only numbers (ADR 0047 §10): never the address, the title or the text. The two
    of :data:`~ela.ports.NODE_NUMBERS` a node writes, and on the Core they are absent (M13.11, 354;
    ADR 0080 §4)."""
    idempotent: ClassVar[bool] = True
    """**Idempotent**: reading again leaves the world as reading once — a declared limit, since a
    page with a token in its query may act on a GET (decision 4). A read killed halfway is repaired
    by reading again, and a grant is not at stake: the row is LOW."""
    does: ClassVar[str] = OPENS
    continuing: ClassVar[str] = READS_ON
    acts: ClassVar[bool] = False
    under_the_root: ClassVar[bool] = False
    # The question on a node since 2026-12-10 (M13.11, the stop; ADR 0080).
    stop_point: ClassVar[StopPoint] = StopPoint(here=NAVIGATION, on_a_node=QUESTION)
    """The visit is the effect: the adapter listens right before the navigation (M6.3c). **On a
    node, since M13.11** (ADR 0075 §3), the point is the order sent — :data:`ENVELOPE` —: the stop
    of the task reaches the node with the stratum of the stop (ADR 0080), and until then it does
    not."""

    def __init__(
        self,
        browsing: Browsing,
        browser: Browser,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str = BROWSER_READ_TOOL_NAME,
        pages: TaskPages,
    ) -> None:
        super().__init__(BROWSER_READ, browsing, browser, clock, ids, name=name, pages=pages)

    def _gestures(self, arguments: JsonMapping, site: str, address: str) -> Outcome | _Call:
        selector = arguments.get("selector")
        if selector is not None:
            refused = _selector(selector, "selector")
            if refused is not None:
                return refused
        return _Call(
            visit=self._visit(site, address, (), ""),
            fills=(),
            click=None,
            selector=selector if isinstance(selector, str) else None,
            allowed=self._within(self._browsing.sites),
        )

    def _within(self, sites: tuple[str, ...]) -> Callable[[str], bool]:
        """The boundary of a read: the ``https`` origin of every declared site, derived here from
        the host names — a redirect between two of them is followed, as on the Core."""
        return boundary(frozenset(self._browsing.origin(one) for one in sites))

    def _bounded(self, call: _Call, sites: tuple[str, ...]) -> _Call:
        """**The sites the order of a node carried** (M13.11, ADR 0075 §5; answer 273): the node
        does not read ``ELA_BROWSER_SITES``, and its tool was built with none; the boundary of this
        call is theirs."""
        return replace(call, allowed=self._within(sites))

    async def _work(self, call: _Call, opened: Opened, done: _Done, stop: TaskStop) -> Outcome:
        """The text of the page, or of the one element the selector names — **awaited** when it
        is not there yet (M13.10): the read has made its visit, and a stop that comes while it
        waits ends it with nothing read."""
        site = call.visit.site
        if call.selector is not None:
            found = await self._awaited(opened.page, call.selector, stop, done, "the selector")
            if found is None:
                return Outcome(
                    {},
                    STOPPED,
                    f"the task was stopped while the selector waited for its element on the page "
                    f"of {site}: ELA read nothing of it",
                )
            if found > 1:
                return Outcome(
                    {},
                    ELEMENT_AMBIGUOUS,
                    f"the selector names {found} elements on the page of {site}",
                )
        text, shown, total = cut(await self._browser.text(opened.page, call.selector))
        return Outcome(
            {
                "address": opened.address,
                "status": opened.status,
                "title": await self._browser.title(opened.page),
                "text": text,
                "shown": shown,
                "total": total,
                "page": opened.page,
            }
        )


class BrowserActTool(_BrowserTool):
    """Fills fields on one page of a declared site and clicks (§19, **HIGH**)."""

    error_codes: ClassVar[frozenset[str]] = frozenset(
        {ARGUMENTS_INVALID, NO_PAGE_TO_CONTINUE, NODE_UNANSWERED, PAGE_MOVED, *BROWSER_CODES}
    )
    output_keys: ClassVar[frozenset[str]] = frozenset(
        {
            MOVED_TO,
            "status",
            "gestures",
            STOPPED_AT,
            "page",
            ANOTHER_PAGE,
            LEFT_WHILE_WAITING,
            UNANSWERED,
            DOWNLOAD_REFUSED,
            KILLED,
            *NODE_NUMBERS,
        }
    )
    audit_numbers: ClassVar[frozenset[str]] = frozenset(
        {"status", "gestures", STOPPED_AT, *NODE_NUMBERS}
    )
    """The status of the page of the form, how many gestures were made, and — when the sequence did
    not reach its end — the number of the gesture it stopped at (M13.10): never a selector, a value
    or the page (ADR 0047 §10). The two of :data:`~ela.ports.NODE_NUMBERS` a node writes, and on the
    Core they are absent (M13.11, 354; ADR 0080 §4)."""
    idempotent: ClassVar[bool] = False
    """**Not idempotent**: a submission sent twice is sent twice. The executor writes a STARTED
    record before the first gesture, and a retry that finds it without an outcome closes the step as
    interrupted and **never clicks again** (ADR 0021 §2)."""
    does: ClassVar[str] = ACTS
    continuing: ClassVar[str] = ACTS_ON
    acts: ClassVar[bool] = True
    under_the_root: ClassVar[bool] = False
    # The question on a node since 2026-12-10 (M13.11, the stop; ADR 0080).
    stop_point: ClassVar[StopPoint] = StopPoint(here=FIRST_GESTURE, on_a_node=QUESTION)
    """Before the first gesture (decision 2 of M6.3c); the navigation before it is listened to
    without being this tool's point, and after it no gesture follows a stop (decision 5). **One
    point declared, and the stop heard before every gesture and inside every wait** (M13.10,
    decision 41 of its review): once a gesture is made the tool ends the step itself, with
    ``browser.stopped`` and the gestures counted — never the executor's «stopped before it
    acted», which would be false. **On a node** (M13.11, ADR 0075 §3) the point is the order sent,
    :data:`ENVELOPE`, until the stratum of the stop (ADR 0080)."""

    async def prospect_place(self, place: str, values: tuple[str, ...] = ()) -> Prospect:
        """Whether a gesture on the site ``place`` could start now — asked by the birth of a policy,
        site by site (M13.14, ADR 0068): the browser is there, on a system it runs on, and for the
        browser with your accounts the folder is declared, safe and free. The site itself was
        judged by the birth against the declared ones, and ELA resolves no name: nothing to show
        beside it. **A gesture names nothing by value** (M13.15, ADR 0071): a value is refused."""
        if values:
            return Prospect(
                refusal=ErrorMetadata(
                    code=ARGUMENTS_INVALID,
                    message=f"{self.capability_id} names nothing by value",
                    tool_name=self.name,
                )
            )
        missing = await self._installed()
        if missing is None:
            return Prospect()
        return Prospect(
            refusal=ErrorMetadata(
                code=missing.code or ARGUMENTS_INVALID,
                message=missing.message,
                tool_name=self.name,
                retryable=missing.retryable,
            )
        )

    def __init__(
        self,
        browsing: Browsing,
        browser: Browser,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str = BROWSER_ACT_TOOL_NAME,
        pages: TaskPages,
    ) -> None:
        super().__init__(BROWSER_ACT, browsing, browser, clock, ids, name=name, pages=pages)

    def _gestures(self, arguments: JsonMapping, site: str, address: str) -> Outcome | _Call:
        fill, click, expect = (
            arguments.get("fill"),
            arguments.get("click"),
            arguments.get("expect_text"),
        )
        fills = _pairs(fill)
        if isinstance(fills, Outcome):
            return fills
        refused = _selector(click, "click") or _expected(expect)
        if refused is not None:
            return refused
        assert isinstance(click, str) and isinstance(expect, str)  # noqa: S101 — said above
        gestures = (*_filling(fills), f"clicks {click}")
        return _Call(
            visit=self._visit(site, address, gestures, expect),
            fills=fills,
            click=click,
            selector=None,
            allowed=boundary(frozenset({self._browsing.origin(site)})),
        )

    async def _work(self, call: _Call, opened: Opened, done: _Done, stop: TaskStop) -> Outcome:
        """The gestures, in order, **each awaiting its own element** (M13.10, ADR 0065).

        For each: its element — there, alone, visible — awaited together with the stop of the
        task; a field that declares itself secret refused right before the gesture that would
        fill it; the stop looked at; and the gesture, with no wait between that look and it. At
        the first gesture the look is the tool's point (M6.3c): a task stopped there leaves with
        ``ToolStopped``, and nothing was done. After it the tool ends the step itself."""
        assert call.click is not None  # noqa: S101 — an action always clicks
        steps: list[tuple[str, str | None]] = [*call.fills, (call.click, None)]
        done.total = len(steps)
        refused = await self._sequence(opened, done, stop, steps, call.visit.site)
        if refused is not None:
            return refused
        return await self._after_the_gestures(opened, done, call.visit.site)

    async def _sequence(
        self,
        opened: Opened,
        done: _Done,
        stop: TaskStop,
        steps: Sequence[tuple[str, str | None]],
        site: str,
    ) -> Outcome | None:
        """The gestures of ``steps`` in order, each awaiting its element, counted after those
        ``done`` has made already — ``None`` when every one was made, or the outcome that ended the
        sequence (M13.10; a file given first, M13.13)."""
        page = opened.page
        for index, (selector, value) in enumerate(steps, start=done.made + 1):
            which = f"gesture {index} of {done.total}"
            found = await self._awaited(page, selector, stop, done, which)
            if found is None:
                if not done.made:
                    stop.listen(FIRST_GESTURE)
                return self._stopped(opened, done, site)
            if found > 1:
                return self._refused_at(
                    opened,
                    done,
                    ELEMENT_AMBIGUOUS,
                    f"{which} names {found} elements on the page of {site}",
                )
            if value is not None:
                declared = await self._browser.field(page, selector)
                if _secret(declared.type, declared.autocomplete):
                    return self._refused_at(
                        opened,
                        done,
                        SECRET_FIELD,
                        f"{which} names a field that declares itself a password, a one-time code "
                        f"or a card, on the page of {site}: ELA does not fill it",
                    )
            # **Asked right before every gesture** (M13.11, the stop; 301 (a); ADR 0080): on the
            # Core the wait is already done; on a node it is the question, and the stop it raises
            # is heard by the look right after, with no await of ELA's between the two. No answer
            # before the first gesture leaves the tool as it is — nothing was done —; after one,
            # the tool ends the step itself, with the gestures counted.
            try:
                await stop.asked(FIRST_GESTURE if not done.made else which)
            except CoreUnanswered as lost:
                if not done.made:
                    raise
                return self._unanswered(opened, done, site, lost.asked)
            if not done.made:
                stop.listen(FIRST_GESTURE)
            elif stop.is_set():
                return self._stopped(opened, done, site)
            if value is None:
                await self._gesture(done, self._browser.click(page, selector))
            else:
                await self._gesture(done, self._browser.fill(page, selector, value))
        return None

    async def _after_the_gestures(self, opened: Opened, done: _Done, site: str) -> Outcome:
        """What a sequence that reached its end says: where the page went, or what it is."""
        page = opened.page
        left = await self._browser.left(page)
        if left is not None:
            return Outcome(
                {"status": opened.status, "gestures": done.made},
                LEFT_SITE,
                self._left(site, origin_of(left)) + self._after(done),
            )
        made: dict[str, JsonValue] = {"status": opened.status, "gestures": done.made, "page": page}
        # The browser's own page, inside the boundary (M13.9b): the site did not answer, and the
        # result says where — the verifier, which looks at the page, fails on it.
        unanswered = await self._browser.unanswered(page)
        if unanswered is not None:
            made[UNANSWERED] = place_of(unanswered)
        return Outcome(made)

    def _partial(self, done: _Done) -> dict[str, JsonValue]:
        """How many gestures were made — and, of a sequence that did not reach its end, the number
        of the gesture it stopped at (M13.10)."""
        made: dict[str, JsonValue] = {"gestures": done.made}
        if done.made < done.total:
            made[STOPPED_AT] = done.made + 1
        return made

    def _refused_at(self, opened: Opened, done: _Done, code: str, message: str) -> Outcome:
        """A gesture refused before it was made: what was made by then, and where it stopped."""
        made = self._partial(done)
        if done.made:
            made = {"status": opened.status, **made}
        return Outcome(made, code, message + self._after(done))

    def _unanswered(
        self, opened: Opened, done: _Done, site: str, asked: Unanswered | None
    ) -> Outcome:
        """**On a node, the Core gave no answer that can be read before a gesture after the first**
        (M13.11, the stop; 301 (c); ADR 0080): no other gesture is made, and it is not a stop. Why,
        before which gesture and how long, in the words of the form ``unanswered`` (354)."""
        return Outcome(
            {"status": opened.status, **self._partial(done)},
            NODE_UNANSWERED,
            f"the Core gave no answer that can be read before the next gesture on the page of "
            f"{site}{self._after(done)}, and no other gesture followed",
            retryable=True,
            details={} if asked is None else asked.as_json(),
        )

    def _stopped(self, opened: Opened, done: _Done, site: str) -> Outcome:
        """The task was stopped after the first gesture: no other one is made (M6.3c)."""
        return Outcome(
            {"status": opened.status, **self._partial(done)},
            STOPPED,
            f"the task was stopped on the page of {site}{self._after(done)}, and no other gesture "
            "followed",
        )


def _pairs(fill: object) -> Outcome | tuple[tuple[str, str], ...]:
    """The pairs of a ``fill`` as the tool hands them to the browser, or the refusal: a list of
    at most :data:`FILLS_MAX` pairs, each a selector the question can show and a value of a
    bounded length. ``browser.act``'s, and an upload's (M13.13)."""
    if not isinstance(fill, list | tuple) or len(fill) > FILLS_MAX:
        return Outcome({}, ARGUMENTS_INVALID, f"fill must be a list of at most {FILLS_MAX} pairs")
    fills: list[tuple[str, str]] = []
    for index, pair in enumerate(fill, start=1):
        if (
            not isinstance(pair, list | tuple)
            or len(pair) != 2
            or not all(isinstance(one, str) for one in pair)
        ):
            return Outcome({}, ARGUMENTS_INVALID, f"fill {index} must be a pair [selector, value]")
        selector, value = str(pair[0]), str(pair[1])
        refused = _selector(selector, f"the selector of fill {index}")
        if refused is not None:
            return refused
        if len(value) > VALUE_MAX_LENGTH:
            return Outcome(
                {},
                ARGUMENTS_INVALID,
                f"the value of fill {index} is longer than {VALUE_MAX_LENGTH} characters",
            )
        fills.append((selector, value))
    return tuple(fills)


def _filling(fills: Sequence[tuple[str, str]]) -> tuple[str, ...]:
    """The fills of a call, one line each, in the words the question shows."""
    return tuple(f"fills {selector} with “{value}”" for selector, value in fills)


def _expected(expect: object) -> Outcome | None:
    """``None`` for a text the verifier can wait for; the refusal otherwise."""
    if not isinstance(expect, str) or not 0 < len(expect) <= EXPECT_MAX_LENGTH:
        return Outcome(
            {},
            ARGUMENTS_INVALID,
            f"expect_text must be a text of 1 to {EXPECT_MAX_LENGTH} characters",
        )
    return None


def _selector(selector: object, which: str) -> Outcome | None:
    """``None`` for a selector the tool hands to the browser as it stands; the refusal otherwise.

    A selector is Playwright's, pseudo-classes included, and the question shows it as it is; what
    would make Playwright choose another engine is refused (form H).
    """
    if not isinstance(selector, str) or not 0 < len(selector) <= SELECTOR_MAX_LENGTH:
        return Outcome(
            {},
            ARGUMENTS_INVALID,
            f"{which} must be a text of 1 to {SELECTOR_MAX_LENGTH} characters",
        )
    if ">>" in selector or _ENGINE_SWITCH.match(selector) is not None or "\n" in selector:
        return Outcome(
            {},
            ARGUMENTS_INVALID,
            f"{which} would choose another engine than the one the question shows: "
            f"{SELECTOR_GRAMMAR}",
        )
    return None


def _secret(declared_type: str, autocomplete: str) -> bool:
    """Whether a field declares itself secret: a password, a one-time code, a card (decision 6)."""
    if declared_type == "password":
        return True
    tokens = set(autocomplete.split())
    return bool(tokens & SECRET_AUTOCOMPLETE) or any(one.startswith("cc-exp") for one in tokens)
