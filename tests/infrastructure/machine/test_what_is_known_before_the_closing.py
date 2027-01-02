"""What a look or a download has answered **before its page is closed** stays, whatever its closing
meets (M13.4g, ADR 0098), on the two real browsers.

A closing has a limit of its own (ADR 0072), and until M13.4g it ran inside the time of whoever
waited for the answer: the deadline of a verifier, the time of a tool. A closing that met a driver
which answers no more used that time up, and **the answer that was already there was thrown away**:
an action that had opened another page said ``TimeoutError`` in the place of its reason (the red of
the macOS runner of 2026-11-12), and a download that had arrived whole said ``browser.timeout`` —
with the file left in the folder, and a sentence saying that it had been removed.

**Every precondition is built, never hoped for**: the driver and the browser are stopped
(``SIGSTOP``) as the closing begins, and the clock of the loop is the test's
(:func:`tests.awaited.clock_in_hand`) — the time of whoever waits is over when the test says so,
with the closing still in flight, and no machine is slow enough to change it.
"""

from __future__ import annotations

import asyncio
import os
import signal
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Final

import pytest

from ela.domain import ExecutionResult, ExecutionStatus
from ela.infrastructure.machine import browser as adapter
from ela.permissions import BROWSER_ACT
from ela.testing.fakes import FakeStop
from ela.tools.browser import STOPPED, TIMEOUT
from ela.tools.verifiers import (
    BROWSER_ANOTHER_PAGE,
    BROWSER_EXPECT_MISSING,
    BROWSER_EXPECT_VISIBLE,
    BROWSER_LEFT_SITE,
    BrowserActVerifier,
)
from tests.architecture import test_every_browser_says_when_it_has_its_answer as rule
from tests.awaited import WITH_A_BROWSER, clock_in_hand
from tests.infrastructure.machine import test_a_closing_has_a_limit as limits
from tests.infrastructure.machine import test_the_boundary as bounds
from tests.infrastructure.machine.test_browser import decision
from tests.infrastructure.machine.test_the_files_of_a_page import BINARY, FILE, sites
from tests.results import why_not
from tests.tools.test_verifiers import succeeded

served = bounds.served
nothing_left_behind = bounds.nothing_left_behind
judged = bounds.judged
profile = limits.profile
made = limits.made
Made, OTHERS = limits.Made, limits.OTHERS
ended_within, past_the_limit, until = limits.ended_within, limits.past_the_limit, bounds.until

LOOK: Final = 0.2
"""How long the look waits for a text that does not appear."""
GRACE: Final = 30.0
"""What the look may take beyond it: nothing here takes it — the clock is moved past it."""
NAME: Final = "il-file.bin"
ANOTHER, MISSING, ELSEWHERE = "it opens another page", "the text never appears", "it is elsewhere"
SAYS: Final = {
    ANOTHER: BROWSER_ANOTHER_PAGE,
    MISSING: BROWSER_EXPECT_MISSING,
    ELSEWHERE: BROWSER_LEFT_SITE,
}
PAGE: Final = '<a id="go" target="_blank" href="{off}/x?k=1">Invia</a><p>prima</p>'


def frozen_as_the_page_closes(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The driver of a page, and its browser, stopped as the closing of the page begins: whom it
    stopped, once it has."""
    shut = adapter._shut
    frozen: list[int] = []

    async def stopped_first(opened: Any) -> None:
        if not frozen:
            frozen.extend(limits.tree([opened.driver.pid]))
            limits.signalled(frozen, signal.SIGSTOP)
        await shut(opened)

    monkeypatch.setattr(adapter, "_shut", stopped_first)
    return frozen


def heard_as_the_page_closes(monkeypatch: pytest.MonkeyPatch) -> asyncio.Event:
    """Raised by the closing of a page as it begins. **The browser is healthy**: nothing is stopped
    and nothing held, and the closing goes on as it would."""
    shut = adapter._shut
    began = asyncio.Event()

    async def heard(opened: Any) -> None:
        began.set()
        await shut(opened)

    monkeypatch.setattr(adapter, "_shut", heard)
    return began


async def as_it_closes(began: asyncio.Event, step: asyncio.Future[Any]) -> None:
    """Back **at the turn of the loop after the closing began**, which has three answers to wait
    for, one after another: the page's, the browser's and the driver's. The closing says it, and
    nobody looks for it: a healthy one lasts some hundredths of a second, and a look every two was
    too late for it on a slow machine (decision 215)."""
    step.add_done_callback(lambda _: began.set())  # one that fell before is told at once
    try:
        async with asyncio.timeout(WITH_A_BROWSER):
            await began.wait()
    except TimeoutError:
        pytest.fail(f"no page began to close within {WITH_A_BROWSER:g} s")
    assert not step.done(), "the step ended, and no page of it was closing"


@pytest.mark.parametrize("page", [ANOTHER, MISSING, ELSEWHERE])
async def test_an_action_says_its_reason_though_its_closing_never_answers(
    made: Made, served: list[Any], monkeypatch: pytest.MonkeyPatch, page: str
) -> None:
    """The look has answered, and the closing meets a driver that answers no more. **The deadline
    of the verifier is over while the closing is in flight**, and the verdict is the look's: its
    reason, never a ``TimeoutError``."""
    browser = made.browser
    a, off = bounds.two(served)
    a.pages[("GET", "/")] = (200, bounds.HTML, PAGE.format(off=off.origin))
    allowed = bounds.Changing()
    opened = await browser.open(a.origin + "/", allowed, FakeStop())
    if page == ANOTHER:
        await browser.click(opened.page, "#go")
        await bounds.another(browser, opened.page)
    await browser.keep(opened.page)
    allowed.closed = page == ELSEWHERE
    frozen = frozen_as_the_page_closes(monkeypatch)
    verifier = BrowserActVerifier(browser, LOOK, grace=GRACE)

    looking = asyncio.ensure_future(
        verifier.verify(
            [BROWSER_EXPECT_VISIBLE],
            {"expect_text": "Grazie"},
            succeeded(BROWSER_ACT, output={"gestures": 1, "page": opened.page}),
        )
    )
    await until(lambda: frozen or looking.done(), "the closing of the page, which has begun")
    assert frozen, "the closing did not begin: the precondition was not built"
    clock_in_hand()(LOOK + GRACE)
    await past_the_limit(browser)
    await ended_within(looking, WITH_A_BROWSER, frozen, "the look of the verifier")

    (failure,) = looking.result()
    assert failure.code == SAYS[page], failure.message
    assert limits.left_running(frozen) == []
    assert len(made.killed) == 1 and adapter.DRIVER in made.killed[0], made.killed


# ----------------------------------------------------------------------------------------------
# A download that has arrived whole
# ----------------------------------------------------------------------------------------------

TIME, STOP, OUTSIDE = "the tool's time", "the stop of the task", "a cancellation from outside"
THE_ADDRESS: Final = {**limits.ARGUMENTS, "path": "/file.bin"}
A_CLICK: Final = {**limits.ARGUMENTS, "path": "/links", "click": "#dl"}


async def begun(
    made: Made, served: list[Any], tmp_path: Path, arguments: dict[str, Any], stop: FakeStop
) -> tuple[asyncio.Future[ExecutionResult], Path]:
    """A download of the real tool, under way, and the folder its file goes to. The tool has more
    time than the closing in it, as ELA's have."""
    a, _ = sites(served)
    tool, capability, into = limits.download_tool(
        made.browser, a.origin, 2 * WITH_A_BROWSER, tmp_path
    )
    prospect = await tool.prospect(arguments)
    assert prospect.refusal is None, prospect.refusal
    step = tool.execute(decision(capability), arguments, stop, prospect.named or {})
    return asyncio.ensure_future(step), into


def interrupted(step: asyncio.Future[Any], stop: FakeStop, by: str) -> float:
    """What comes while the closing is in flight, and how long it is until **the limit of that
    closing** is over too: the time of the tool, when it is the time that comes."""
    if by == STOP:
        stop.event.set()
    elif by == OUTSIDE:
        step.cancel()
    return 2 * WITH_A_BROWSER if by == TIME else WITH_A_BROWSER


@pytest.mark.parametrize("by", [TIME, STOP])
async def test_a_download_that_arrived_whole_succeeds_whatever_comes_during_its_closing(
    made: Made, served: list[Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, by: str
) -> None:
    """The file is there, and the page does not close. The tool's time runs out then, or the task
    is stopped: **the download ended before either** (ADR 0054 §3), and the file takes the plan's
    name. Until M13.4g it was ``browser.timeout`` or ``browser.stopped``, with the whole file left
    in the folder under a name of the browser's."""
    frozen = frozen_as_the_page_closes(monkeypatch)
    stop = FakeStop()
    step, into = await begun(made, served, tmp_path, THE_ADDRESS, stop)
    await until(lambda: frozen or step.done(), "the closing of the page, which has begun")
    assert frozen, "the closing did not begin: the precondition was not built"

    await past_the_limit(made.browser, interrupted(step, stop, by))
    await ended_within(step, WITH_A_BROWSER, frozen, "the download whose closing never answers")

    result = step.result()
    assert result.status is ExecutionStatus.SUCCEEDED, why_not(result)
    assert sorted(os.listdir(into)) == sorted([OTHERS, NAME])
    assert (into / NAME).read_bytes() == FILE
    assert len(made.killed) == 1 and adapter.DRIVER in made.killed[0], made.killed


async def test_a_download_cancelled_from_outside_during_its_closing_leaves_nothing(
    made: Made, served: list[Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The step is cancelled from outside, once the file has arrived: it is cancelled, nobody takes
    the file, **and none stays**. And the page is closed once: until M13.4g the cancellation began
    a second closing, and on the profile — where a closing ends only when no other is in flight —
    the two waited for each other until the limit left them."""
    frozen = frozen_as_the_page_closes(monkeypatch)
    stop = FakeStop()
    step, into = await begun(made, served, tmp_path, THE_ADDRESS, stop)
    await until(lambda: frozen or step.done(), "the closing of the page, which has begun")
    assert frozen, "the closing did not begin: the precondition was not built"

    await past_the_limit(made.browser, interrupted(step, stop, OUTSIDE))
    await ended_within(step, WITH_A_BROWSER, frozen, "the download cancelled during its closing")

    assert step.cancelled()
    assert sorted(os.listdir(into)) == [OTHERS]
    assert len(made.killed) == 1 and adapter.LEFT not in made.killed[0], made.killed


async def test_a_healthy_browser_closes_within_its_limit_though_its_download_is_cancelled(
    made: Made, served: list[Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same cancellation, with a browser that answers: the closing under way is the one that is
    waited for, and it ends by itself — nobody is killed, and nothing is left. Until M13.4g, on the
    profile, a second closing and the first waited for each other **with nothing wrong with the
    browser**, and the limit had to leave them both."""
    began = heard_as_the_page_closes(monkeypatch)
    step, into = await begun(made, served, tmp_path, THE_ADDRESS, FakeStop())
    await as_it_closes(began, step)

    step.cancel()
    await ended_within(step, WITH_A_BROWSER, [], "the download cancelled during a healthy closing")

    assert step.cancelled()
    assert sorted(os.listdir(into)) == [OTHERS]
    assert made.killed == []


@pytest.fixture
async def deaf_door(
    nothing_left_behind: None, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[list[bool]]:
    """A door that closes at its opening as ever, and **whose** ``deny`` **after the gesture the
    browser never answers**: when it has begun to close with a file that is to stay, the list says
    so. What waits here for that answer is this fixture's, and it is let go with it."""
    began: list[bool] = []
    let_go = asyncio.Event()
    finishing, shutting = adapter._Door.done, adapter._Door.shut

    async def never(door: Any) -> None:
        if door._state != "closing":
            return await shutting(door)
        await let_go.wait()

    async def done(door: Any, place: Path, *, kept: bool) -> None:
        if kept:
            began.append(True)
        await finishing(door, place, kept=kept)

    monkeypatch.setattr(adapter._Door, "shut", never)
    monkeypatch.setattr(adapter._Door, "done", done)
    yield began
    let_go.set()


@pytest.mark.parametrize("by", [TIME, STOP, OUTSIDE])
async def test_a_click_whose_door_never_answers_leaves_no_file(
    made: Made, served: list[Any], tmp_path: Path, deaf_door: list[bool], by: str
) -> None:
    """With a click the page is the tool's to close, and only the door closes inside its time: a
    door that does not answer is still the tool's ``browser.timeout``, or the ``browser.stopped``
    of a task that is stopped — **and what the step says of the folder is true**: nothing of the
    download stays there."""
    stop = FakeStop()
    step, into = await begun(made, served, tmp_path, A_CLICK, stop)
    await until(lambda: deaf_door or step.done(), "the closing of the door, which has begun")
    assert deaf_door, "the door did not begin to close: the precondition was not built"

    seconds = interrupted(step, stop, by)
    if by == TIME:  # else the page closes, in the time it takes, and its door ends with it
        await limits.past_the_limit_twice(made.browser, seconds)
    await ended_within(step, WITH_A_BROWSER, [], "the download whose door never answers")

    if by == OUTSIDE:
        assert step.cancelled()
    else:
        error = step.result().error
        assert error is not None, why_not(step.result())
        assert error.code == (TIMEOUT if by == TIME else STOPPED), why_not(step.result())
    assert sorted(os.listdir(into)) == [OTHERS]


async def test_an_address_whose_door_never_answers_succeeds(
    made: Made, served: list[Any], tmp_path: Path, deaf_door: list[bool]
) -> None:
    """From an address the word of the arrival comes before the door closes: the time of the tool
    runs out while it does not answer, and the file is the plan's."""
    stop = FakeStop()
    step, into = await begun(made, served, tmp_path, THE_ADDRESS, stop)
    await until(lambda: deaf_door or step.done(), "the closing of the door, which has begun")
    assert deaf_door, "the door did not begin to close: the precondition was not built"

    await limits.past_the_limit_twice(made.browser, interrupted(step, stop, TIME))
    await ended_within(step, WITH_A_BROWSER, [], "the download whose door never answers")

    assert step.result().status is ExecutionStatus.SUCCEEDED, why_not(step.result())
    assert sorted(os.listdir(into)) == sorted([OTHERS, NAME])


async def test_the_real_browsers_say_when_they_have_their_answer(
    made: Made, served: list[Any], tmp_path: Path
) -> None:
    """The two walks of the rule of the closed world (``tests/architecture``), of the adapters: a
    look and a download each say their word **once, with the page still there**; a word that raises
    leaves no page and no file, **and no door open** — every door these downloads opened is read."""
    a, _ = sites(served)
    a.pages[("GET", "/whole.bin")] = (200, BINARY, rule.FILE)
    page, file = a.origin + "/other", a.origin + "/whole.bin"
    into = tmp_path / "walked"
    into.mkdir(mode=0o700)

    doors: list[Any] = []

    def pages(browser: Any) -> list[str]:
        doors.extend(one.door for one in browser._pages.values() if one.door not in doors)
        return list(browser._pages)

    looking = asyncio.ensure_future(rule.unsaid_by_a_look(made.browser, page, pages))
    await ended_within(looking, WITH_A_BROWSER, [], "the walk of the looks")
    assert looking.result() == []
    del doors[:]
    downloading = asyncio.ensure_future(
        rule.unsaid_by_a_download(
            lambda how: made.browser,
            {"arrives": file, "nothing": page, "raises": file},
            into,
            pages,
            open_then=1,
        )
    )
    await ended_within(downloading, WITH_A_BROWSER, [], "the walk of the downloads")
    assert downloading.result() == []
    assert [door._state for door in doors] == ["closed", "closed"], "of the two that arrived"
    assert made.killed == []


for _name, _test in list(globals().items()):
    if _name.startswith("test_") and asyncio.iscoroutinefunction(_test):
        globals()[_name] = bounds.bounded(_test)
