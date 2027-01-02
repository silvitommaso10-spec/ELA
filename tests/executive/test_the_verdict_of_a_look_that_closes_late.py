"""The audit says **why** an action of the browser was not confirmed, even when its page does not
close in time (M13.4g, ADR 0098): the event carries the verifier's code, and never
``verification.exception``, which is the executor's word for a verifier that could not answer.
"""

from __future__ import annotations

import asyncio

from ela.domain import AuditEventType, TaskState
from ela.executive import VERIFICATION_EXCEPTION
from ela.permissions import BROWSER_ACT
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakePage, FakeTaskPages
from ela.tools.browser import BrowserActTool, Browsing
from ela.tools.verifiers import BROWSER_EXPECT_MISSING, BROWSER_EXPECT_VISIBLE, BrowserActVerifier
from tests.awaited import clock_in_hand, first
from tests.executive.support import world
from tests.permissions.support import ECHO
from tests.tools.test_browser_verifiers import GRACE, ClosingLate


async def test_the_event_carries_the_reason_of_the_look_though_its_page_closes_late() -> None:
    browser = ClosingLate(FakePage(shown=False))
    clock, ids = FakeClock(), FakeIdGenerator()
    tool = BrowserActTool(
        Browsing(sites=("sito.example",)), browser, clock, ids, pages=FakeTaskPages()
    )
    # The specification of the capability is not the subject: what is written of the look is.
    spec = ECHO.model_copy(update={"id": BROWSER_ACT, "input_schema": {"type": "object"}})
    w = world(
        tools=[tool],
        verifiers=[BrowserActVerifier(browser, 0.0, grace=GRACE)],
        catalogue=[spec],
        clock=clock,
        ids=ids,
    )
    arguments = {
        "site": "sito.example",
        "path": "/",
        "fill": [],
        "click": "#go",
        "expect_text": "Grazie",
        "purpose": "x",
    }
    task, step = await w.running(
        BROWSER_ACT, conditions=(BROWSER_EXPECT_VISIBLE,), arguments=arguments
    )

    executing = asyncio.ensure_future(w.execute(task.id, step.id))
    await first(browser.closing.wait(), "the look has answered, and its page closes", executing)
    clock_in_hand()(GRACE)
    await asyncio.sleep(0)
    browser.closed.set()
    done = await executing

    assert done.task.state is TaskState.FAILED
    (event,) = [
        one
        for one in await w.events(task.id)
        if one.event_type is AuditEventType.EXECUTION_VERIFIED
    ]
    written = event.model_dump_json()
    assert BROWSER_EXPECT_MISSING in written
    assert VERIFICATION_EXCEPTION not in written and "TimeoutError" not in written
