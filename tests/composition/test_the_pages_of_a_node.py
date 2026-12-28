"""The room of the pages a node holds between two steps (M13.11, S4; ADR 0082).

:class:`~ela.composition.node.NodePages`, with a fake browser and a renewal the test answers — the
order of the events, never a time: the monotonic clock and the sleep are the test's. What is held: a
step that leaves keeps its page only under an order that says so; the take gives the page to an
order that continues with a place, and closes it otherwise; the renewal of a tenure keeps it while
the Core says held, and closes it at a no, a ``404``, the end, a death; a ``401`` is the node's
revocation; and **the two orders of arrival** of the order and of the answer to the renewal.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any
from uuid import UUID

import pytest

from ela.composition.node import NodePages, Ordered
from ela.domain import DeviceId, StepId, TaskId
from ela.testing.fakes import FakeBrowser, FakePage, FakeStop

TASK = TaskId(UUID(int=1))
STEP = StepId(UUID(int=11))
LEFT = "assignment-1"
NEXT = "assignment-2"
PLACE = "sito.example/modulo"


class Clock:
    """A monotonic clock the test moves, and a sleep that moves it — or waits for the test."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []
        self.wake = asyncio.Event()

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        await self.wake.wait()
        self.wake.clear()


def leaving(assignment: str = LEFT) -> Ordered:
    return Ordered(task=TASK, assignment=assignment, leaves=True, continues=False, place=None)


def continuing(place: str | None = PLACE) -> Ordered:
    return Ordered(task=TASK, assignment=NEXT, leaves=False, continues=True, place=place)


async def held(pages: NodePages, browser: FakeBrowser) -> str:
    """A page left held by an order that leaves it."""
    page = (await browser.open("https://sito.example/modulo", lambda url: True, FakeStop())).page
    pages.ordered(leaving())
    assert await pages.leave(TASK, STEP, page, browser, profile=False)
    assert await pages.held_place(TASK) == PLACE
    pages.done()
    return page


class Renewals:
    """The Core, as the answers to the renewals of a tenure: each waits for the test to give it."""

    def __init__(self) -> None:
        self.asked = 0
        self.answers: asyncio.Queue[tuple[int, Mapping[str, Any]] | None | BaseException] = (
            asyncio.Queue()
        )

    async def __call__(self) -> tuple[int, Mapping[str, Any]] | None:
        self.asked += 1
        answer = await self.answers.get()
        if isinstance(answer, BaseException):
            raise answer
        return answer


async def settled() -> None:
    for _ in range(20):
        await asyncio.sleep(0)


def test_an_order_says_what_its_step_does_with_its_page() -> None:
    order = {
        "assignment_id": NEXT,
        "decision": {"task_id": str(TASK)},
        "arguments": {"continues": True},
        "place": PLACE,
    }

    assert Ordered.of(order) == continuing()
    assert Ordered.of({**order, "place": 7, "arguments": {}, "leaves": True}) == Ordered(
        task=TASK, assignment=NEXT, leaves=True, continues=False, place=None
    )
    assert Ordered.of({"assignment_id": NEXT, "decision": {}}) is None


async def test_a_page_is_kept_only_under_an_order_that_leaves_it() -> None:
    pages, browser = NodePages(), FakeBrowser()
    page = (await browser.open("https://sito.example/", lambda url: True, FakeStop())).page

    assert not await pages.leave(TASK, STEP, page, browser, profile=False), "no order"
    pages.ordered(continuing())
    assert not await pages.leave(TASK, STEP, page, browser, profile=False)
    pages.ordered(Ordered(TaskId(UUID(int=2)), LEFT, leaves=True, continues=False, place=None))
    assert not await pages.leave(TASK, STEP, page, browser, profile=False), "another task"
    assert await pages.held_place(TASK) is None


async def test_the_take_gives_the_page_to_an_order_that_continues_with_a_place() -> None:
    pages, browser = NodePages(), FakeBrowser()
    page = await held(pages, browser)
    pages.ordered(continuing())

    assert await pages.expected(TASK) == PLACE
    assert await pages.where(TASK, browser) is not None
    assert await pages.take(TASK, browser) == page
    assert browser.closed == []


@pytest.mark.parametrize("why", ["no-place", "no-order", "other-browser"])
async def test_the_take_closes_a_page_it_cannot_give(why: str) -> None:
    """The adversary after 322, 1: an order that continues with no place — the Core forgot — is
    refused before the point; the page is closed."""
    pages, browser = NodePages(), FakeBrowser()
    page = await held(pages, browser)
    if why == "no-place":
        pages.ordered(continuing(None))
    elif why == "other-browser":
        pages.ordered(continuing())

    taker = FakeBrowser() if why == "other-browser" else browser
    assert await pages.take(TASK, taker) is None
    assert browser.closed == [page]
    assert await pages.expected(TASK) == (PLACE if why == "other-browser" else None)


async def test_a_tenure_lives_while_the_core_says_held_and_ends_at_its_no() -> None:
    clock, renewals = Clock(), Renewals()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)

    pages.accepted(TASK, LEFT, seconds=120, ends_in=3600, renew=renewals)
    await settled()
    assert pages.holding() and clock.slept == [60.0], "half of the time the answer names"
    clock.wake.set()
    await renewals.answers.put((200, {"held": True, "seconds": 120, "ends_in": 30}))
    await settled()
    assert clock.slept == [60.0, 30.0], "never past the end it named"
    clock.wake.set()
    await renewals.answers.put((200, {"assignment_id": LEFT, "held": False}))
    await settled()

    assert browser.closed == [page] and not pages.holding()


@pytest.mark.parametrize(
    ("answer", "closed", "revoked"),
    [
        ((404, {}), True, False),
        ((410, {}), True, False),
        ((401, {}), False, True),
        (None, False, False),
        ((500, {}), False, False),
        (RuntimeError("a renewal that dies"), True, False),
    ],
    ids=["404", "410", "401", "no-answer", "5xx", "a-death"],
)
async def test_what_a_renewal_answers_decides_the_page(
    answer: Any, closed: bool, revoked: bool
) -> None:
    clock, renewals = Clock(), Renewals()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=3600, renew=renewals)
    await settled()
    clock.wake.set()
    await renewals.answers.put(answer)
    await settled()

    assert (browser.closed == [page]) is closed
    assert pages.revoked is revoked


async def test_no_answer_keeps_the_page_until_the_end_then_closes_it() -> None:
    clock, renewals = Clock(), Renewals()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=100, renew=renewals)
    await settled()

    clock.now += 101
    clock.wake.set()
    await settled()

    assert browser.closed == [page] and renewals.asked == 0


async def test_at_the_end_it_knows_the_node_closes_without_asking_for_a_later_one() -> None:
    """**The half of the node of a yes given in the last minute of its question** (ADR 0082 §1; the
    reading of 2026-12-28): the last renewal said fifty seconds, the yes came after it, and the
    Core would now say twenty-five minutes. The node does not ask: the page is closed."""
    clock, renewals = Clock(), Renewals()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=110, renew=renewals)
    await settled()
    clock.now += 60
    clock.wake.set()
    await renewals.answers.put((200, {"held": True, "seconds": 120, "ends_in": 50}))
    await settled()
    assert renewals.asked == 1 and clock.slept == [60.0, 50.0]

    await renewals.answers.put((200, {"held": True, "seconds": 120, "ends_in": 1500}))
    clock.now += 50
    clock.wake.set()
    await settled()

    assert renewals.asked == 1 and browser.closed == [page]


async def test_an_end_passed_is_closed_at_the_look_of_the_loop() -> None:
    clock = Clock()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=100, renew=Renewals())
    clock.now += 100

    assert not pages.holding()
    await pages.lapsed()

    assert browser.closed == [page]


async def test_the_order_first_stops_the_renewal_and_a_late_no_closes_nothing() -> None:
    """**The two orders of arrival, the first** (318; the adversary after 322, 3): the order of the
    step that continues arrives while a renewal of the old tenure waits for its answer, and the
    answer is a no — a task ended. The take came first: the renewal is stopped, the no closes
    nothing, and the step has its page. A room that did not stop the renewal would close it."""
    clock, renewals = Clock(), Renewals()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=3600, renew=renewals)
    await settled()
    clock.wake.set()
    await settled()
    assert renewals.asked == 1, "the renewal waits for its answer"

    pages.ordered(continuing())
    await renewals.answers.put((200, {"assignment_id": LEFT, "held": False}))
    await settled()

    assert browser.closed == []
    assert await pages.take(TASK, browser) == page


async def test_the_answer_first_then_the_order_gives_the_page() -> None:
    """The second order of arrival: the answer says held — the assignment of the step that
    continues is alive —, then the order: the page is the step's."""
    clock, renewals = Clock(), Renewals()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=3600, renew=renewals)
    await settled()
    clock.wake.set()
    await renewals.answers.put((200, {"held": True, "seconds": 120, "ends_in": 110}))
    await settled()

    pages.ordered(continuing())

    assert await pages.take(TASK, browser) == page
    assert browser.closed == []


async def test_the_sign_of_the_stop_closes_every_page_and_a_late_close_finds_none() -> None:
    pages, browser = NodePages(), FakeBrowser(FakePage())
    page = await held(pages, browser)

    await pages.close(TASK, "another-assignment")
    assert browser.closed == [], "a closing of another tenure closes nothing"
    await pages.close_all()

    assert browser.closed == [page]
    assert not pages.pending(TASK)
    assert await pages.waiting() == ()


async def test_a_room_with_nothing_held_gives_and_says_nothing() -> None:
    pages, browser = NodePages(), FakeBrowser()
    pages.ordered(continuing())

    assert await pages.take(TASK, browser) is None
    assert await pages.where(TASK, browser) is None
    pages.accepted(TASK, LEFT, seconds=120, ends_in=60, renew=Renewals())
    assert not pages.holding()
    # The question of a step that continues is the Core's: a node is never asked where a page is.
    assert await pages.place_on(TASK, DeviceId(UUID(int=7))) is None


async def test_a_take_stops_a_renewal_still_running() -> None:
    clock = Clock()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=3600, renew=Renewals())
    await settled()
    pages.ordered(Ordered(TASK, NEXT, leaves=False, continues=False, place=None))

    pages.ordered(continuing())
    assert await pages.take(TASK, browser) == page


async def test_a_page_not_yet_accepted_is_not_lapsed_and_an_end_already_passed_closes() -> None:
    clock = Clock()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    await pages.lapsed()
    assert browser.closed == [] and pages.pending(TASK)

    pages.accepted(TASK, LEFT, seconds=120, ends_in=0, renew=Renewals())
    await settled()

    assert browser.closed == [page]


async def test_a_take_with_no_order_that_continues_stops_the_renewal_and_closes() -> None:
    clock = Clock()
    pages, browser = NodePages(now=clock, sleep=clock.sleep), FakeBrowser()
    page = await held(pages, browser)
    pages.accepted(TASK, LEFT, seconds=120, ends_in=3600, renew=Renewals())
    await settled()

    assert await pages.take(TASK, browser) is None
    await settled()
    assert browser.closed == [page] and not pages.holding()
