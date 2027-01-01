"""ELA stops at the first signal even with a closing of the browser that never answers **inside a
request in flight** (M13.4g, ADR 0098), on the two real browsers.

The order of ``ela serve`` is this: the signal raises ELA's stop and tells the server to exit; the
server waits for the requests in flight; **only then** ELA's close asks the browsers to settle, and
what is left past the grace is killed. Until M13.4g a closing that met the stop gave up its own
limit and waited for that kill, whoever had begun it: inside a step, the closing waited for ELA's
close, ELA's close for the server, and the server for the step. A tool and a download never ended —
a look did, because its verifier gave it up —, and **not even a second signal** ended them: the
server had been told not to wait, and ``asyncio`` waits for the connections all the same.

So the limit of a closing holds **until ELA's close of the browser has begun**, and from then on
the kill is the grace's, and said as the grace's (ADR 0072 §8).

The server is ELA's own class, with one route of the test's: no ELA is built, and nothing is asked
of ``ela serve``. The clock of the loop is the test's.
"""

from __future__ import annotations

import asyncio
import contextlib
import signal
import socket
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Final

import pytest
import uvicorn

from ela.api.server import Stopping
from ela.composition.node import NodeBrowser
from ela.infrastructure.machine import browser as adapter
from ela.permissions import BROWSER_ACT
from ela.testing.fakes import FakeStop
from ela.tools.verifiers import BROWSER_EXPECT_MISSING, BROWSER_EXPECT_VISIBLE, BrowserActVerifier
from tests.awaited import TURNS, WITH_A_BROWSER, clock_in_hand, first
from tests.infrastructure.machine import test_a_closing_has_a_limit as limits
from tests.infrastructure.machine import test_account_browser as account
from tests.infrastructure.machine import test_the_boundary as bounds
from tests.infrastructure.machine import test_what_is_known_before_the_closing as known
from tests.tools.test_verifiers import succeeded

served = bounds.served
nothing_left_behind = bounds.nothing_left_behind
judged = bounds.judged
profile = limits.profile
made = limits.made
Made, LIMIT = limits.Made, limits.LIMIT
ended_within, until = limits.ended_within, bounds.until

OF_A_TOOL = "the page a tool closes"
OF_A_LOOK = "the look of a verifier"
OF_A_DOWNLOAD = "a download from an address"
Work = Callable[[], Awaitable[str]]


async def a_page(made: Made, served: list[Any]) -> str:
    a, _ = bounds.two(served)
    a.pages[("GET", "/")] = (200, bounds.HTML, "<p>prima</p>")
    opened = await made.browser.open(a.origin + "/", bounds.only(a), FakeStop())
    return str(opened.page)


async def work_of(made: Made, served: list[Any], tmp_path: Path, closing: str) -> Work:
    """What the request does: a closing of the browser is in it, and it says how it went."""
    if closing == OF_A_DOWNLOAD:

        async def downloads() -> str:
            step, _ = await known.begun(made, served, tmp_path, known.THE_ADDRESS, FakeStop())
            return str((await step).status.value)

        return downloads
    page = await a_page(made, served)
    if closing == OF_A_TOOL:

        async def closes() -> str:
            await made.browser.close(page)
            return "closed"

        return closes
    await made.browser.keep(page)
    verifier = BrowserActVerifier(made.browser, known.LOOK, grace=known.GRACE)

    async def looks() -> str:
        (failure,) = await verifier.verify(
            [BROWSER_EXPECT_VISIBLE],
            {"expect_text": "Grazie"},
            succeeded(BROWSER_ACT, output={"gestures": 1, "page": page}),
        )
        return str(failure.code)

    return looks


SAYS: Final = {
    OF_A_TOOL: "closed",
    OF_A_LOOK: BROWSER_EXPECT_MISSING,
    OF_A_DOWNLOAD: "SUCCEEDED",
}


def one_route(work: Work, said: list[str]) -> Any:
    """An application whose one request does ``work``, and is answered when it is done."""

    async def app(scope: Any, receive: Any, send: Any) -> None:
        said.append(await work())
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": said[-1].encode()})

    return app


async def asked(port: int) -> bytes:
    reading, writing = await asyncio.open_connection("127.0.0.1", port)
    writing.write(b"POST / HTTP/1.1\r\nHost: ela\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
    try:
        return await reading.read()
    finally:
        writing.close()


@pytest.mark.parametrize("closing", [OF_A_TOOL, OF_A_LOOK, OF_A_DOWNLOAD])
async def test_ela_stops_at_the_first_signal_with_a_closing_of_a_step_in_flight(
    made: Made,
    served: list[Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    closing: str,
) -> None:
    """The driver answers no more, the stop is raised while the page closes inside a request: the
    closing ends **at its own limit**, the request is answered with what it knew, the server exits
    — at the first signal —, and ELA's close finds nothing left to kill. The kill was of a closing
    of a step, and it is said as that one."""
    browser, said = made.browser, []
    stopping: asyncio.Event = browser._stopping
    work = await work_of(made, served, tmp_path, closing)
    frozen = known.frozen_as_the_page_closes(monkeypatch)
    listening = socket.create_server(("127.0.0.1", 0))
    server = Stopping(uvicorn.Config(one_route(work, said), lifespan="off", log_level="error"))
    serving = asyncio.ensure_future(server.serve(sockets=[listening]))
    await until(lambda: server.started, "the server")
    asking = asyncio.ensure_future(asked(listening.getsockname()[1]))
    try:
        await until(lambda: frozen or said, "the closing of the page, which has begun")
        assert frozen, "the closing did not begin: the precondition was not built"

        stopping.set()
        server.should_exit = True
        clock_in_hand()(LIMIT)
        await first(asyncio.shield(serving), "the server, which has exited", ceiling=WITH_A_BROWSER)

        assert said == [SAYS[closing]]
        assert await browser.settle(asyncio.Event().wait) == ()
        assert limits.left_running(frozen) == []
        assert len(made.killed) == 1 and adapter.DRIVER in made.killed[0], made.killed
    finally:
        limits.signalled(frozen, signal.SIGKILL)
        for one in (asking, serving):
            one.cancel()
            with contextlib.suppress(BaseException):
                await one


async def test_once_ela_s_close_has_begun_the_kill_is_the_grace_s(
    made: Made, served: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR 0072 §8, whole: from when ELA's close asks the browser to settle, the limit of a closing
    does not race the grace. The limit goes by and nothing is killed; the grace ends, and what it
    killed is named by the close — once, and never as the kill of a step."""
    browser = made.browser
    page = await a_page(made, served)
    killing, kills = browser._kill_these, []

    async def seen(drivers: Any) -> Any:
        kills.append(len(drivers))
        return await killing(drivers)

    monkeypatch.setattr(browser, "_kill_these", seen)
    frozen = known.frozen_as_the_page_closes(monkeypatch)
    closing = asyncio.ensure_future(browser.close(page))
    await until(lambda: frozen, "the closing of the page, which has begun")

    over = asyncio.Event()
    browser._stopping.set()
    settling = asyncio.ensure_future(browser.settle(over.wait))
    await turns()
    clock_in_hand()(LIMIT)
    await turns()

    assert kills == [], "the limit of the closing went by, and raced the grace"
    over.set()
    await ended_within(settling, WITH_A_BROWSER, frozen, "ELA's close of the browser")
    await closing

    assert settling.result().count(adapter.DRIVER) == 1
    assert kills == [1] and made.killed == []
    assert limits.left_running(frozen) == []


async def test_ela_s_close_ends_though_a_download_is_cancelled_while_it_closes_a_healthy_browser(
    made: Made, served: list[Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ELA's close has begun with a step still at work — a node's, which nobody cancels first — and
    the page of its download is closing when the step is cancelled. From there no limit ends a
    closing: until M13.4g, on the profile, a second one and the first waited for each other **for
    ever**, with nothing wrong with the browser, and the kill of the grace did not wake them. Here
    the grace never ends, and the close ends by itself, with nobody to kill."""
    began = known.heard_as_the_page_closes(monkeypatch)
    step, _ = await known.begun(made, served, tmp_path, known.THE_ADDRESS, FakeStop())
    await known.as_it_closes(began, step)

    made.browser._stopping.set()
    settling = asyncio.ensure_future(made.browser.settle(asyncio.Event().wait))
    await asyncio.sleep(0)  # its first turn, and the closing has heard no answer yet
    assert made.browser._settling and not step.done(), "the precondition was not built"
    step.cancel()
    await ended_within(settling, WITH_A_BROWSER, [], "ELA's close of the browser")
    await ended_within(step, WITH_A_BROWSER, [], "the download that was cancelled")

    assert settling.result() == ()
    assert step.cancelled()
    assert made.killed == []


async def turns() -> None:
    """Whoever in this loop has something to do has done it: a limit that has gone by has woken who
    waited for it. The other tests of this file are the control — there it kills."""
    for _ in range(TURNS):
        await asyncio.sleep(0)


@pytest.mark.parametrize(
    "second", [bounds.EMPTY, pytest.param(bounds.PROFILE, marks=bounds.ON_A_MAC)]
)
async def test_the_two_browsers_of_a_node_are_each_named_once_as_the_node_ends(
    request: pytest.FixtureRequest, nothing_left_behind: None, served: list[Any], second: str
) -> None:
    """A node settles its two browsers **one after the other** (``NodeBrowser.closed``). The second
    waits its turn with its limit still holding: a closing of its own that does not answer is killed
    there, and said as a closing's, while the first is still within its grace. Whoever reads the
    node's error stream finds **every process that was killed, once**: the names of the two lines
    are as many as the processes. By parentage, as on this system: on a node of Windows, the only
    one with the browser of the profile, the kill is the Job Object's."""
    stopping = asyncio.Event()
    said: list[tuple[str, ...]] = []
    of_the_first: list[tuple[str, ...]] = []
    first_one: Any = bounds.empty(stopping, closing=LIMIT, killed=of_the_first.append)
    other: Any = (
        bounds.empty(stopping, closing=LIMIT, killed=said.append)
        if second == bounds.EMPTY
        else account.chrome(
            request.getfixturevalue("profile"), stopping, closing=LIMIT, killed=said.append
        )
    )
    browsers = (first_one, other)
    frozen: list[int] = []
    for browser in browsers:
        await a_page(Made(browser), served)
        frozen.extend(limits.tree(browser._driver_pids()))
    limits.signalled(frozen, signal.SIGSTOP)
    node = NodeBrowser("found", first_one, stopping=stopping, accounts=other)

    over = asyncio.Event()
    closing = asyncio.ensure_future(node.closed(over.wait))
    await until(lambda: all(browser._limits for browser in browsers), "the two closings")
    clock_in_hand()(LIMIT)
    await first(
        _told(said),
        "the kill of the second browser, said by its closing",
        closing,
        ceiling=WITH_A_BROWSER,
    )
    over.set()
    await ended_within(closing, WITH_A_BROWSER, frozen, "the end of the node's browsers")

    (by_its_limit,) = said
    assert of_the_first == [], "the first is killed by its grace, and named by the node's end"
    assert by_its_limit.count(adapter.DRIVER) == 1
    assert closing.result().count(adapter.DRIVER) == 1
    assert len(by_its_limit) + len(closing.result()) == len(frozen)
    assert limits.left_running(frozen) == []


async def _told(said: list[tuple[str, ...]]) -> None:
    while not said:
        await asyncio.sleep(0.02)


for _name, _test in list(globals().items()):
    if _name.startswith("test_") and asyncio.iscoroutinefunction(_test):
        globals()[_name] = bounds.bounded(_test)
