"""The kill is the opening's that made it (M13.11, ADR 0075 §7; answers 239 and 253).

The tool names the opening before it asks the browser — the step's id —, and reads what the
closings of that opening killed, **and takes it away**, in a ``finally``: cancelled or not, and two
steps never share it. The names enter the result under ``killed``, each with how many, in their
grammar; a kill at the tool's time is in its ``browser.timeout``.
"""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

import pytest

from ela.domain import ExecutionStatus, PermissionDecision, StepId, TaskId
from ela.permissions import BROWSER_ACT, BROWSER_READ
from ela.ports import KILLED, UNNAMED, Opened, TaskStop, killed_counted, killed_of
from ela.testing.fakes import FakeBrowser, FakeStop
from ela.tools.browser import TIMEOUT, Browsing
from tests.results import why_not
from tests.tools.test_browser_tools import ACT, READ, act, decision, read

TASK = TaskId(UUID("00000000-0000-4000-8000-00000000a001"))
STEP = StepId(UUID("00000000-0000-4000-8000-00000000a002"))
OTHER = StepId(UUID("00000000-0000-4000-8000-00000000a003"))


def of_a_step(capability: str, step: StepId = STEP) -> PermissionDecision:
    return decision(capability).model_copy(update={"task_id": TASK, "step_id": step})


@pytest.mark.parametrize(
    ("capability", "arguments", "tool"),
    [(BROWSER_READ, READ, read), (BROWSER_ACT, ACT, act)],
    ids=["read", "act"],
)
async def test_the_opening_is_the_step_s_and_its_kills_enter_the_result_once(
    capability: str, arguments: dict[str, Any], tool: Any
) -> None:
    browser = FakeBrowser()
    browser.kills[str(STEP)] = ("chrome.exe", "chrome.exe", "node")

    result = await tool(browser).execute(of_a_step(capability), arguments, FakeStop())

    assert browser.openings == [str(STEP)]
    assert result.status is ExecutionStatus.SUCCEEDED, why_not(result)
    assert result.output[KILLED] == {"chrome.exe": 2, "node": 1}
    assert browser.kills == {}, "read and taken away"


async def test_two_steps_never_share_their_kills() -> None:
    browser = FakeBrowser()
    browser.kills[str(OTHER)] = ("chrome.exe",)

    result = await read(browser).execute(of_a_step(BROWSER_READ), READ, FakeStop())

    assert KILLED not in result.output
    assert browser.kills == {str(OTHER): ("chrome.exe",)}


async def test_a_call_with_no_step_names_no_opening_and_reads_nothing() -> None:
    browser = FakeBrowser()
    browser.kills[""] = ("chrome.exe",)

    result = await read(browser).execute(decision(BROWSER_READ), READ, FakeStop())

    assert browser.openings == [""] and KILLED not in result.output
    assert browser.kills == {"": ("chrome.exe",)}


class Hanging(FakeBrowser):
    """A browser whose opening never ends: what the tool's time, or a cancellation, cuts."""

    async def open(self, address: str, allowed: Any, stop: TaskStop, opening: str = "") -> Opened:
        self.openings.append(opening)
        await asyncio.Event().wait()
        raise AssertionError("never reached")


async def test_a_kill_at_the_tool_s_time_is_in_its_timeout() -> None:
    browser = Hanging()
    browser.kills[str(STEP)] = ("chrome.exe", "node")

    result = await read(browser, Browsing(sites=("example.com",), timeout_seconds=0)).execute(
        of_a_step(BROWSER_READ), READ, FakeStop()
    )

    assert result.status is ExecutionStatus.FAILED
    assert result.error is not None and result.error.code == TIMEOUT
    assert result.output[KILLED] == {"chrome.exe": 1, "node": 1}


async def test_a_cancelled_call_still_takes_its_kills_away() -> None:
    browser = Hanging()
    browser.kills[str(STEP)] = ("chrome.exe",)
    running = asyncio.ensure_future(
        read(browser).execute(of_a_step(BROWSER_READ), READ, FakeStop())
    )
    while not browser.openings:
        await asyncio.sleep(0)

    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    assert browser.kills == {}


def test_the_names_are_counted_in_their_grammar() -> None:
    assert killed_counted(("node", "chrome.exe", "chrome.exe")) == {"chrome.exe": 2, "node": 1}
    assert killed_counted(("Google Chrome Helper (Renderer)",)) == {
        "Google Chrome Helper (Renderer)": 1
    }
    assert killed_counted(("a‮b", "x" * 65)) == {UNNAMED: 2}


@pytest.mark.parametrize(
    "said",
    [[["chrome.exe", 1]], {}, {"a\nb": 1}, {"chrome.exe": 0}, {"chrome.exe": True}, {"x": "1"}],
    ids=["a-list", "empty", "a-line", "zero", "a-boolean", "a-string"],
)
def test_what_is_said_killed_outside_its_grammar_is_refused(said: object) -> None:
    with pytest.raises(ValueError, match="killed"):
        killed_of({KILLED: said})  # type: ignore[dict-item]


def test_what_is_said_killed_in_its_grammar_is_read() -> None:
    assert killed_of({}) == {}
    assert killed_of({KILLED: {"chrome.exe": 8, "node": 1}}) == {"chrome.exe": 8, "node": 1}
