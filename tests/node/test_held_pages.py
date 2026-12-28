"""The node and the pages it holds between two steps (M13.11, S4; ADR 0082).

The runner of the node drives its room of the pages: the answer of a delivery accepts the page held
or closes it; the sign of a Core that stops closes every page; a «held» not accepted within the
expiry of its work is closed; a renewal that saw ``401`` stops the node; a node that holds a page
does not leave while its end has not passed; and the envelope says where the page held is. The room,
its renewal and its ends are held by ``tests/composition/test_the_pages_of_a_node.py``.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest

from ela.composition.node import NodePages, Ordered
from ela.domain import StepId, TaskId
from ela.node import envelope_of, forever
from ela.node.errors import CoreUnreachable, NodeRevoked
from ela.ports import STOPPING_HEADER
from ela.testing.fakes import FakeBrowser, FakeClock, FakeStop
from tests.node.support import dropped, node_of, ok, order, replies, status, world
from tests.node.test_cycle import NOW, decision

TASK = TaskId(UUID(int=1))
STEP = StepId(UUID(int=11))
ASSIGNMENT = "3f2b1a00-0000-4000-8000-000000000002"
PLACE = "sito.example/modulo"


async def holding(pages: NodePages, browser: FakeBrowser) -> str:
    page = (await browser.open("https://sito.example/modulo", lambda url: True, FakeStop())).page
    pages.ordered(Ordered(TASK, ASSIGNMENT, leaves=True, continues=False, place=None))
    assert await pages.leave(TASK, STEP, page, browser, profile=False)
    pages.done()
    return page


def in_hand(node: Any, *, due: datetime) -> None:
    """The envelope of the work that left the page, still to deliver."""
    node._held = {"form": "result", "status": "SUCCEEDED", "assignment_id": ASSIGNMENT}
    node._held_task = TASK
    node._held_due = due.isoformat()


async def test_a_delivery_the_core_holds_starts_the_tenure(tmp_path: Path) -> None:
    built = world(tmp_path, clock=FakeClock(NOW))
    browser = FakeBrowser()
    await holding(built.pages, browser)
    node, _ = node_of(
        built,
        replies(
            ok(
                {
                    "state": "DELIVERED",
                    "step": "COMPLETED",
                    "held": True,
                    "seconds": 120,
                    "ends_in": 600,
                }
            )
        ),
    )
    in_hand(node, due=NOW + timedelta(minutes=2))

    await node.deliver()

    assert built.pages.holding() and browser.closed == []
    await built.pages.close_all()


@pytest.mark.parametrize(
    "answer",
    [
        ok({"state": "DELIVERED", "step": "COMPLETED"}),
        status(404, {"error": {"code": "not_assigned", "message": "x"}}),
    ],
    ids=["not-held", "decided"],
)
async def test_a_delivery_the_core_does_not_hold_closes_the_page(
    tmp_path: Path, answer: Any
) -> None:
    built = world(tmp_path, clock=FakeClock(NOW))
    browser = FakeBrowser()
    page = await holding(built.pages, browser)
    node, _ = node_of(built, replies(answer))
    in_hand(node, due=NOW + timedelta(minutes=2))

    await node.deliver()

    assert browser.closed == [page]


@pytest.mark.parametrize(("past", "closed"), [(True, True), (False, False)], ids=["past", "ahead"])
async def test_a_held_page_not_accepted_past_the_expiry_of_its_work_is_closed(
    tmp_path: Path, past: bool, closed: bool
) -> None:
    """The (f): the Core says «not now» and the page waits; past the expiry the order said, it is
    closed — and the envelope stays, to be delivered."""
    built = world(tmp_path, clock=FakeClock(NOW))
    browser = FakeBrowser()
    page = await holding(built.pages, browser)
    node, _ = node_of(
        built, replies(status(409, {"error": {"code": "already_running", "message": "x"}}))
    )
    in_hand(node, due=NOW - timedelta(seconds=1) if past else NOW + timedelta(minutes=2))

    await node.deliver()

    assert (browser.closed == [page]) is closed
    assert node.held is not None, "the envelope stays"


async def test_the_sign_of_a_core_that_stops_closes_every_page(tmp_path: Path) -> None:
    built = world(tmp_path)
    browser = FakeBrowser()
    page = await holding(built.pages, browser)

    def stopping(_: httpx.Request) -> httpx.Response:
        return httpx.Response(204, headers={STOPPING_HEADER: "1"})

    node, _ = node_of(built, replies(stopping))

    assert await node.turn() is False
    assert browser.closed == [page]


async def test_a_plain_no_work_closes_nothing(tmp_path: Path) -> None:
    built = world(tmp_path)
    browser = FakeBrowser()
    await holding(built.pages, browser)
    node, _ = node_of(built, replies(status(204)))

    assert await node.turn() is False
    assert browser.closed == []


async def test_a_renewal_that_saw_401_stops_the_node(tmp_path: Path) -> None:
    built = world(tmp_path)
    built.pages.revoked = True
    node, _ = node_of(built, replies(ok({})))

    with pytest.raises(NodeRevoked):
        await node.held_pages()


async def test_a_node_that_holds_a_page_does_not_leave_until_its_end(tmp_path: Path) -> None:
    """The 282 (a): at the ceiling, with the Core unreachable, a node that holds a page the Core
    accepted stays; once its end passes, it leaves as today."""
    clock = [1000.0]
    pages = NodePages(now=lambda: clock[0])
    built = replace(world(tmp_path), pages=pages)
    browser = FakeBrowser()
    await holding(pages, browser)

    async def never() -> Any:
        raise AssertionError("no renewal in this test")

    pages.accepted(TASK, ASSIGNMENT, seconds=120, ends_in=600, renew=never)
    tries = [0]

    def counted(request: httpx.Request) -> httpx.Response:
        tries[0] += 1
        if tries[0] == 6:
            clock[0] += 601
        raise httpx.ConnectError("nobody there", request=request)

    node, _ = node_of(built, replies(*[counted] * 12))

    with pytest.raises(CoreUnreachable):
        await forever(node, wait=0, ceiling=3)

    assert tries[0] > 3, "the ceiling did not end a node that held a page"
    assert pages.holding() is False


async def test_the_envelope_says_where_the_page_held_is(tmp_path: Path) -> None:
    """A step that leaves its page: the envelope carries ``held``, host and path — and an order that
    leaves nothing carries none."""
    from ela.permissions import CORE_ECHO

    built = world(tmp_path, clock=FakeClock(NOW))
    browser = FakeBrowser()
    page = (
        await browser.open("https://sito.example/modulo?x=1", lambda url: True, FakeStop())
    ).page

    class Leaving:
        """The echo, and the page left as a tool of the browser leaves it."""

        def __init__(self, tool: Any) -> None:
            self._tool = tool

        def __getattr__(self, name: str) -> Any:
            return getattr(self._tool, name)

        async def execute(self, *arguments: Any, **named: Any) -> Any:
            await built.pages.leave(TASK, STEP, page, browser, profile=False)
            return await self._tool.execute(*arguments, **named)

    echo = built.tools.get(CORE_ECHO)
    built = replace(built, tools=_one(Leaving(echo)))
    given = {
        **order(expires_at=NOW + timedelta(days=1), decision={**decision(), "task_id": str(TASK)}),
        "leaves": True,
    }

    envelope = await envelope_of(built, given)
    await built.pages.close_all()
    plain = await envelope_of(built, {**given, "leaves": False})

    assert envelope["held"] == PLACE
    assert "held" not in plain


def _one(tool: Any) -> Any:
    from ela.tools import ToolRegistry

    class One(ToolRegistry):
        def get(self, capability_id: Any) -> Any:
            return tool

    return One(())


def test_now_is_an_instant_of_utc() -> None:
    assert NOW.tzinfo is UTC


async def test_the_renewal_of_a_tenure_says_the_answer_or_no_answer(tmp_path: Path) -> None:
    node, _ = node_of(world(tmp_path), replies(ok({"held": True}), dropped()))

    assert await node._renewal(ASSIGNMENT) == (200, {"held": True})
    assert await node._renewal(ASSIGNMENT) is None


async def test_an_envelope_with_no_task_leaves_nothing_to_hold(tmp_path: Path) -> None:
    """Work whose order named no task: no page to accept or close, whatever the answer."""
    node, _ = node_of(
        world(tmp_path), replies(status(404, {"error": {"code": "not_assigned", "message": "x"}}))
    )
    node._held = {"form": "result", "status": "SUCCEEDED", "assignment_id": ASSIGNMENT}

    await node._tenure(ASSIGNMENT, {"held": True, "seconds": 1, "ends_in": 1})
    await node.deliver()

    assert node.held is None


async def test_an_expiry_that_cannot_be_read_is_past(tmp_path: Path) -> None:
    built = world(tmp_path, clock=FakeClock(NOW))
    browser = FakeBrowser()
    page = await holding(built.pages, browser)
    node, _ = node_of(
        built, replies(status(409, {"error": {"code": "already_running", "message": "x"}}))
    )
    in_hand(node, due=NOW)
    node._held_due = "not an instant"

    await node.deliver()

    assert browser.closed == [page]


async def test_the_room_of_a_node_with_no_browser_says_no_place() -> None:
    from ela.composition.node import KeptNowhere
    from ela.domain import DeviceId

    assert await KeptNowhere().expected(TASK) is None
    assert await KeptNowhere().place_on(TASK, DeviceId(UUID(int=7))) is None
