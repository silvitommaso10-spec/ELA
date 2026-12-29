"""The room of the pages a task keeps between two of its steps (M13.10, ADR 0065 §3).

Until M13.10 a step of the browser had a browser of its own, closed with the step (ADR 0052 §3, ADR
0063 §4). Since then, **inside a task**, the page one step leaves can be the page the next step
works on: the step continues (the argument ``continues``) instead of opening one. Between two tasks
nothing passes, as before — the profile's folder alone, for the browser with the accounts.

The room is the one place that holds such a page, and the one that closes it:

* **one page per task**, the key is the task: two tasks never have the same page;
* it keeps a page only when **the step right after** the one that leaves it continues — read from
  the plan, which the step does not write —, and hands it to that step, on the same browser;
* it closes it when the task ends (the engine's stop of the task, which it raises for every end,
  heard here without anybody calling), when the same task opens another page, and when what the
  task waits for is over: the question of the next step until it is answered, then the yes for as
  long as it lasts from its answer (M4.3b, ADR 0090) — before the step is run again, when there is
  no grant yet, and after, by the grant (decision 26 of the review of its SPEC). The clock is the
  one of the vault's keeper: a wait a minute at a time that asks the clock, never the time of the
  loop, which stands still while the machine sleeps;
* at ELA's stop the browsers close every page themselves (ADR 0038 §11): the room forgets.

**Since M13.11, the pages held on a node** (S4; ADR 0082): a node delivers a step with the page
held, and the room keeps, for the task, the machine, the assignment that left it, the place the node
said and the instant it was first accepted — the members below. **The room decides
when a tenure ends, and forgets it**: the page is the node's, and the node closes it when the
renewal of the tenure says no. The end it names is what the task waits for, **never beyond the first
acceptance plus the cap** (:data:`TENURE_CAP`, ``MAX_APPROVAL_TTL``): a step that continues and asks
nothing still has an end. **No end for silence**: a node that says nothing makes the room forget
nothing (answer 293). The five ends: the named one; a no decided — the task ends, what it waited for
is over —; ELA's stop; the announcement of the node; **the take** of the step that continues (318).

It is built before the tools and receives nothing after: the one late binding of the graph stays
the room of the guided sessions' (ADR 0060 §4). Not a capability: every step is judged by its own.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Final

from ela.domain import (
    ApprovalStatus,
    AssignmentId,
    AuthorizationId,
    DeviceId,
    StepId,
    TaskId,
    TaskStep,
)
from ela.permissions import end_of_a_yes
from ela.ports import (
    CONTINUES,
    ApprovalStore,
    AuthorizationStore,
    Browser,
    Clock,
    NotFoundError,
    TaskRepository,
    WaitingPage,
)

__all__ = ["SHOWN", "TENURE_CAP", "WATCH_SECONDS", "PageRoom", "following", "leaves_its_page"]

TENURE_CAP: Final = timedelta(days=7)
"""**The end a tenure never passes**, counted from its first acceptance (answer 292): the cap of a
question, ``MAX_APPROVAL_TTL`` — the composition hands the executor's own. A step that continues and
asks nothing still has an end."""
SHOWN: Final = ("asked", "address")
"""**Where the question showed the page** (answer 320): the address in what the question asked —
the key and its field. Read here, by the room, never by a module that writes the audit (M13.2,
decision 10): ``ASKED`` is read only where no ``AuditEvent`` is built."""

WATCH_SECONDS: Final = 60
"""How often the room looks at the clock, and at what the task waits for, while a page waits: the
form of the vault's keeper. A question composed while the page waits is seen within a minute, and
a question lives a day."""

Wait = Callable[[float], Awaitable[None]]


def following(steps: Sequence[TaskStep], step: StepId) -> TaskStep | None:
    """The step right after ``step`` in the plan, or ``None``: **the one function that says to which
    step a page is left** (M13.10, ADR 0065 §3; M13.11, answer 278) — the room reads it to keep a
    page, and the runner to keep a chain of pages on the Core (ADR 0075 §6)."""
    for index, one in enumerate(steps):
        if one.id == step:
            return steps[index + 1] if index + 1 < len(steps) else None
    return None


def leaves_its_page(steps: Sequence[TaskStep], step: StepId) -> bool:
    """Whether ``step`` leaves its page to the step right after it — which continues on it."""
    after = following(steps, step)
    return after is not None and after.arguments.get(CONTINUES) is True


@dataclass
class _Kept:
    """One page a task keeps: on which browser, for which step, and the room's watch over it."""

    task: TaskId
    step: StepId
    """The step that will continue on it: the one right after the step that left it."""
    page: str
    """The page on the Core's browser — or, for a page held on a node, **the place the node said**,
    host and path, kept as an opaque text."""
    browser: Browser | None
    """The Core's browser of the page; ``None`` for a page held on a node."""
    profile: bool
    machine: DeviceId | None = None
    """The node the page is held on (M13.11, S4); ``None`` on the Core."""
    assignment: AssignmentId | None = None
    """The assignment that left the page on the node."""
    first: datetime | None = None
    """When the room first accepted the page held on the node: where the cap counts from."""
    watching: asyncio.Task[None] | None = field(default=None)


class _Now:
    """What the task waits for is over: the page is closed."""


NOW: Final = _Now()


class PageRoom:
    """Implements :class:`~ela.ports.TaskPages`.

    ``ends`` is the engine's stop of a task (``TaskEngine.stop_signal``), raised when the task
    reaches a final state; ``stopping`` is ELA's. ``authorization_ttl`` is how long a yes lasts
    from its answer, **the executor's own** (``ELA_AUTHORIZATION_TTL_SECONDS``): the grant of a yes
    is born at the ``run`` after it, and until then the room counts what that grant will say. It has
    no default: one that forgot to hand it over would close a page by an hour of its own. ``wait``
    is how a minute is waited for — a sleep, and an event in a test.
    """

    def __init__(
        self,
        *,
        repository: TaskRepository,
        approvals: ApprovalStore,
        authorizations: AuthorizationStore,
        ends: Callable[[TaskId], asyncio.Event],
        stopping: asyncio.Event,
        clock: Clock,
        authorization_ttl: timedelta,
        wait: Wait = asyncio.sleep,
        cap: timedelta = TENURE_CAP,
    ) -> None:
        self._authorization_ttl = authorization_ttl
        self._cap = cap
        self._repository = repository
        self._approvals = approvals
        self._authorizations = authorizations
        self._ends = ends
        self._stopping = stopping
        self._clock = clock
        self._wait = wait
        self._kept: dict[TaskId, _Kept] = {}

    async def leave(
        self, task: TaskId, step: StepId, page: str, browser: Browser, *, profile: bool
    ) -> bool:
        following = await self._following(task, step)
        if following is None or following.arguments.get(CONTINUES) is not True:
            return False
        await self.release(task)
        await browser.hold(page)
        kept = _Kept(
            task=task,
            step=following.id,
            page=page,
            browser=browser,
            profile=profile,
        )
        self._kept[task] = kept
        kept.watching = asyncio.create_task(self._watch(kept))
        return True

    async def take(self, task: TaskId, browser: Browser) -> str | None:
        kept = self._unkept(task)
        if kept is None or kept.browser is None:
            # None kept; or a page held on a node, which the Core's browser cannot continue on —
            # forgotten, and the node's to close.
            return None
        if kept.browser is not browser:
            await kept.browser.close(kept.page)
            return None
        return kept.page

    async def where(self, task: TaskId, browser: Browser) -> str | None:
        kept = self._kept.get(task)
        if kept is None or kept.browser is not browser:
            return None
        return await browser.where(kept.page)

    async def release(self, task: TaskId) -> None:
        kept = self._unkept(task)
        if kept is not None and kept.browser is not None:
            await kept.browser.close(kept.page)

    async def waiting(self) -> tuple[WaitingPage, ...]:
        said: list[WaitingPage] = []
        for kept in list(self._kept.values()):
            until = await self._end(kept)
            said.append(
                WaitingPage(
                    task=kept.task,
                    profile=kept.profile,
                    until=self._clock.now() if isinstance(until, _Now) else until,
                    machine=kept.machine,
                )
            )
        return tuple(said)

    async def expected(self, task: TaskId) -> str | None:
        """On the Core nobody says where the page must be: the question named where it is now, read
        live (ADR 0065 §3), and nothing is verified at the take."""
        del task
        return None

    # ----------------------------------------------------------------------------------
    # The pages held on a node (M13.11, S4; ADR 0082)
    # ----------------------------------------------------------------------------------

    async def leaves(self, task: TaskId, step: StepId) -> bool:
        """Whether ``step`` of ``task`` leaves its page to the step right after it, which
        continues — **the one function** the room, the runner and ``begin`` read (answer 278)."""
        return leaves_its_page((await self._repository.plan(task)).steps, step)

    async def hold(
        self,
        task: TaskId,
        step: StepId,
        *,
        machine: DeviceId,
        assignment: AssignmentId,
        place: str,
        profile: bool,
    ) -> datetime | None:
        """A node delivered ``step`` with the page held at ``place``: **kept** when the step right
        after continues, and the end the room names returned; ``None``, not kept."""
        following = await self._following(task, step)
        if following is None or following.arguments.get(CONTINUES) is not True:
            return None
        await self.release(task)
        kept = _Kept(
            task=task,
            step=following.id,
            page=place,
            browser=None,
            profile=profile,
            machine=machine,
            assignment=assignment,
            first=self._clock.now(),
        )
        self._kept[task] = kept
        kept.watching = asyncio.create_task(self._watch(kept))
        return await self._named(kept)

    async def tenure(self, assignment: AssignmentId) -> datetime | None:
        """The end the room names for the page ``assignment`` left, read now — ``None`` once the
        room does not hold it, or what the task waited for is over."""
        kept = next((one for one in self._kept.values() if one.assignment == assignment), None)
        if kept is None:
            return None
        end = await self._named(kept)
        if end is None:
            # Over, read now — the renewal calculates on the moment, and does not wait for the
            # watch's next minute (the adversary of S4 rewritten, 5).
            self._unkept(kept.task)
        return end

    async def taken(
        self, task: TaskId, machine: DeviceId, authorization: AuthorizationId | None
    ) -> str | None:
        """**The take** (answer 318): ``machine`` took the assignment of the step that continues,
        and the room lets the tenure go — the place to hand the node, what the question showed
        (``authorization``'s question), else the place the room held; ``None`` when the room holds
        no page of ``task`` on ``machine``."""
        kept = self._kept.get(task)
        if kept is None or kept.machine != machine:
            return None
        self._unkept(task)
        shown = await self._shown(authorization)
        return kept.page if shown is None else shown

    async def keeps(self, task: TaskId) -> bool:
        """Whether the room holds a page of ``task`` anywhere: on the Core or on a node."""
        return task in self._kept

    async def machine_of(self, task: TaskId) -> DeviceId | None:
        """The node a page of ``task`` is held on, or ``None`` — none, or one of the Core's."""
        kept = self._kept.get(task)
        return None if kept is None else kept.machine

    async def place_on(self, task: TaskId, machine: DeviceId) -> str | None:
        """Where the page of ``task`` held on ``machine`` is, as the node said it — for the
        question of the step that continues there."""
        kept = self._kept.get(task)
        if kept is None or kept.machine != machine:
            return None
        return kept.page

    async def ends_on(self, task: TaskId, machine: DeviceId) -> datetime | None:
        """**The end the room names now for the page of** ``task`` **held on** ``machine`` (M13.11,
        S4; point 3): the question of the step that continues there expires no later. ``None`` when
        no page of ``task`` is held on ``machine``, or its end is past."""
        kept = self._kept.get(task)
        if kept is None or kept.machine != machine:
            return None
        return await self._named(kept)

    async def forget(self, machine: DeviceId) -> None:
        """**The announcement of a node** (answer 295): a new process has none of the pages of the
        one before; the room forgets every page held on ``machine``."""
        for kept in [one for one in self._kept.values() if one.machine == machine]:
            self._unkept(kept.task)

    async def _shown(self, authorization: AuthorizationId | None) -> str | None:
        """Where the question whose grant ``authorization`` is showed the page — :data:`SHOWN` —,
        or ``None``: no question, or one that showed no address."""
        if authorization is None:
            return None
        try:
            grant = await self._authorizations.get(authorization)
        except NotFoundError:
            return None
        if grant.approval_id is None:
            return None
        try:
            approval = await self._approvals.get(grant.approval_id)
        except NotFoundError:
            return None
        key, field_ = SHOWN
        asked = approval.metadata.get(key)
        address = asked.get(field_) if isinstance(asked, Mapping) else None
        return address if isinstance(address, str) and address else None

    async def stopped(self) -> None:
        """ELA's close: every watch ends, and the room forgets — the browsers close their pages
        at the stop, which is raised before this is asked."""
        watching = [kept.watching for kept in self._kept.values() if kept.watching is not None]
        self._kept.clear()
        for one in watching:
            one.cancel()
        for one in watching:
            with contextlib.suppress(asyncio.CancelledError):
                await one

    async def _following(self, task: TaskId, step: StepId) -> TaskStep | None:
        return following((await self._repository.plan(task)).steps, step)

    def _unkept(self, task: TaskId) -> _Kept | None:
        """The page of ``task``, no longer kept: whoever has it now closes it, or uses it."""
        kept = self._kept.pop(task, None)
        if kept is not None and kept.watching is not None:
            kept.watching.cancel()
        return kept

    async def _end(self, kept: _Kept) -> datetime | _Now | None:
        """The end the room names (answer 292): what the task waits for — and, for a page held on a
        node, **never beyond the first acceptance plus the cap**, so it always has one."""
        until = await self._until(kept)
        if kept.first is None or isinstance(until, _Now):
            return until
        cap = kept.first + self._cap
        return cap if until is None or until > cap else until

    async def _named(self, kept: _Kept) -> datetime | None:
        """The end named now, or ``None`` once it has passed or what the task waited for is
        over."""
        end = await self._end(kept)
        if isinstance(end, _Now) or (end is not None and end <= self._clock.now()):
            return None
        return end

    async def _until(self, kept: _Kept) -> datetime | _Now | None:
        """The end of what the task waits for, read now: the question of the step that continues
        until it is answered, then the yes, for as long as it lasts from the answer; :data:`NOW`
        once it is over — a no, a question that expired, a grant revoked —; ``None`` while nothing
        that ends is awaited: no question asked yet, or a step that asks none."""
        asked = [
            one for one in await self._approvals.for_task(kept.task) if one.step_id == kept.step
        ]
        if not asked:
            return None
        last = max(asked, key=lambda one: one.created_at)
        if last.status is ApprovalStatus.PENDING:
            return last.expires_at
        if last.status is not ApprovalStatus.GRANTED:
            return NOW
        # **The grant of this question, and no other** (M13.10c; answer 319; the adversary of S4
        # after 322, 5): the grant of a yes is born at the run after the yes, so a question
        # GRANTED with no grant is **a yes not spent yet**; a grant that is there and revoked, or
        # past its end, is over. «Over» is never «spent»: the uses are not read. Until M13.10c a
        # yes not spent yet closed the page.
        grants = [
            one
            for one in await self._authorizations.for_capability(last.capability_id)
            if one.approval_id == last.id
        ]
        if not grants:
            # **It lasts what its grant will** (M4.3b, ADR 0090 §1; decision 377): from the answer,
            # and never to the end of the question, which it may come before or after.
            assert last.responded_at is not None  # a store writes it with the answer
            return end_of_a_yes(last.responded_at, self._authorization_ttl)
        if any(one.revoked_at is not None for one in grants):
            return NOW
        if any(one.expires_at is None for one in grants):
            return None
        return max(one.expires_at for one in grants if one.expires_at is not None)

    async def _watch(self, kept: _Kept) -> None:
        """The room's own watch over one page: it closes it when the task ends, or when what the
        task waits for is over. It looks a minute at a time and asks the clock. At ELA's stop it
        ends and closes nothing: the browsers do."""
        ended = self._ends(kept.task)
        while not ended.is_set():
            until = await self._end(kept)
            if isinstance(until, _Now):
                break
            seconds = float(WATCH_SECONDS)
            if until is not None:
                left = (until - self._clock.now()).total_seconds()
                if left <= 0:
                    break
                seconds = min(seconds, left)
            if await self._first(ended, seconds):
                return
        # Nobody took the page or let it go meanwhile: whoever does cancels this watch first, and
        # no wait stands between the last look and here.
        del self._kept[kept.task]
        if kept.browser is not None:
            # A page of the Core's: closed. One held on a node: forgotten — the renewal of the
            # tenure says no, and the node closes it.
            await kept.browser.close(kept.page)

    async def _first(self, ended: asyncio.Event, seconds: float) -> bool:
        """Wait for the task's end, ELA's stop or ``seconds``, whichever comes first: ``True`` if
        it was ELA's stop."""
        waits = {
            asyncio.ensure_future(ended.wait()),
            asyncio.ensure_future(self._stopping.wait()),
            asyncio.ensure_future(self._wait(seconds)),
        }
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for one in waits:
                one.cancel()
        return self._stopping.is_set()
