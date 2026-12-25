"""«The session is closed» can fail (M14.3b): ``guided.closed`` with the real launcher.

The condition asks the port whether a process of the session is still running. Until 2026-12-25
the launcher answered from the sessions it holds, and it had let this one go a moment before: the
answer was «no» whatever the kernel said. Here the end of the session is the real one of
:class:`~ela.infrastructure.machine.agent.ClaudeAgentSession`, over a process that is real too;
only the SDK's client is a fake, because no program outlives ``SIGKILL`` by being asked to.

The fake of the port is held to the same promise: the same two endings, the same two answers.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from ela.domain import ErrorMetadata, StepId
from ela.infrastructure.machine import agent
from ela.infrastructure.machine.agent import ClaudeAgentSession
from ela.ports import AgentSession, SessionEnd, SessionHandle
from ela.testing.fakes import FakeAgentSession, FakeAuditLog
from ela.tools.guided import GUIDED_CLOSED, GUIDED_LEFT_RUNNING, BrowserGuidedVerifier
from tests.infrastructure.machine.test_agent_session import RESERVATION, plan
from tests.tools.guided import guided_world
from tests.tools.test_browser_guided import a_result

ASLEEP = Path("/bin/sleep")


class _SilentHost:
    """A host of a session that ends without a word."""

    async def started(self, tools: tuple[str, ...]) -> ErrorMetadata | None:
        return None

    async def gesture(self, name: str, arguments: Mapping[str, Any]) -> str:
        raise AssertionError("no gesture is made here")

    async def asked(self) -> None:
        raise AssertionError("no permission is asked here")


class _ClientOverAProgram:
    """The SDK's client over a real process that does not speak: the turn ends at once, and what
    is left of the session is its process. Closing it waits for the process, as the SDK does,
    unless it is one that does not end."""

    def __init__(self, process: asyncio.subprocess.Process, *, ends: bool) -> None:
        self._transport = type("T", (), {"_process": process})()
        self._ends = process.wait if ends else None

    async def connect(self) -> None: ...

    async def query(self, prompt: str) -> None: ...

    async def receive_response(self) -> AsyncIterator[object]:
        for nothing in ():
            yield nothing

    async def disconnect(self) -> None:
        if self._ends is not None:
            await self._ends()


@dataclass(frozen=True)
class Ended:
    """A session that ended, the port that ran it, and how to end what is left of it."""

    port: AgentSession
    step: StepId
    end: SessionEnd


async def _ended(port: AgentSession) -> Ended:
    planned = plan()
    launched = await port.launch(RESERVATION, planned, _SilentHost())
    assert isinstance(launched, SessionHandle), launched
    return Ended(port, planned.session, await launched.ended)


@asynccontextmanager
async def real(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, survives: bool
) -> AsyncIterator[tuple[Ended, asyncio.subprocess.Process]]:
    """The real launcher over ``sleep``. With ``survives`` the ``SIGKILL`` of the launcher does not
    reach the process: the one way a process outlives it that a test can build."""
    process = await asyncio.create_subprocess_exec(str(ASLEEP), "60")
    kill = os.kill

    def reaches(pid: int, number: int) -> None:
        if number == 0 or not survives:
            kill(pid, number)

    monkeypatch.setattr(agent.os, "kill", reaches)
    monkeypatch.setattr(
        agent,
        "ClaudeSDKClient",
        lambda options: _ClientOverAProgram(process, ends=not survives),
    )
    port = ClaudeAgentSession(tmp_path / "sessions", binary=ASLEEP, grace=0.1)
    try:
        yield await _ended(port), process
    finally:
        with contextlib.suppress(ProcessLookupError):
            kill(process.pid, signal.SIGKILL)
        await process.wait()


async def closed(ended: Ended) -> list[str]:
    """What the verifier's own condition says of the session: ``guided.closed`` and its failure."""
    world = guided_world()
    result = (await a_result(world)).model_copy(update={"step_id": ended.step})
    verifier = BrowserGuidedVerifier(world.room, ended.port, FakeAuditLog())
    failures = await verifier.verify((GUIDED_CLOSED,), world.arguments, result)
    return [failure.code for failure in failures]


async def test_a_process_that_outlives_its_session_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with real(tmp_path, monkeypatch, survives=True) as (ended, process):
        assert process.returncode is None and ended.end.closed is False, "alive, and ELA saw it"
        assert await ended.port.running(ended.step)
        assert await closed(ended) == [GUIDED_LEFT_RUNNING]


async def test_a_session_that_closed_for_real_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with real(tmp_path, monkeypatch, survives=False) as (ended, _):
        assert ended.end.closed is True
        assert not await ended.port.running(ended.step)
        assert await closed(ended) == []


async def test_a_process_that_ends_later_is_not_said_to_be_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer is the kernel's of now: what outlived the session and then ended has ended."""
    async with real(tmp_path, monkeypatch, survives=True) as (ended, process):
        assert await ended.port.running(ended.step)
        # Not ``process.kill()``: it goes through the ``os.kill`` this test has blunted, and the
        # test would wait for the program to end by itself — it did, a minute at a time.
        killing = await asyncio.create_subprocess_exec("/bin/kill", "-9", str(process.pid))
        assert await killing.wait() == 0
        await process.wait()
        assert not await ended.port.running(ended.step)
        assert await closed(ended) == []


async def test_a_pid_given_to_another_program_is_not_the_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pid is a number the kernel gives again: the process is the session's if it also started
    when the session's did."""
    async with real(tmp_path, monkeypatch, survives=True) as (ended, _):

        async def later(pid: int) -> str | None:
            return "Fri Jan  1 00:00:00 2100"

        monkeypatch.setattr(agent, "_started_at", later, raising=False)
        assert not await ended.port.running(ended.step)


async def test_a_process_nobody_can_date_is_not_said_to_be_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``ps`` that does not answer is not a process that ended: the pid is alive."""
    async with real(tmp_path, monkeypatch, survives=True) as (ended, _):

        async def nothing(pid: int) -> str | None:
            return None

        monkeypatch.setattr(agent, "_started_at", nothing)
        assert await ended.port.running(ended.step)


async def test_the_hour_of_a_process_does_not_move_with_the_hour_of_the_mac(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TZ", "UTC")
    here = await agent._started_at(os.getpid())
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    assert here is not None and await agent._started_at(os.getpid()) == here


@pytest.mark.parametrize("survives", [True, False], ids=["left running", "closed"])
async def test_the_fake_and_the_launcher_answer_the_same(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, survives: bool
) -> None:
    async with real(tmp_path, monkeypatch, survives=survives) as (launcher, _):
        fake = await _ended(FakeAgentSession(left_running=survives))
        for ended in (launcher, fake):
            assert ended.end.closed is not survives
            assert await ended.port.running(ended.step) is survives
