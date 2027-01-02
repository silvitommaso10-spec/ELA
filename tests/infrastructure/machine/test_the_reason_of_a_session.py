"""A field more in an answer of the provider's, with the real binary (M14.1e, criterion 2).

Claude Code writes back what it received: a key nobody has seen in the block of text of the first
answer is in the body of the second call, and ELA, which does not know it, weighs that call on the
window of its model. Until M14.1e the session stopped and the reason said only that it was dear.

The whole road, and nothing of it leaves the machine: the Claude Code of the lock calls ELA on a
port of loopback, and the gateway of ELA hands the call to a model made here.
"""

from __future__ import annotations

import asyncio
import json
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import httpx
import pytest
import uvicorn

from ela.infrastructure.machine import ClaudeAgentSession
from ela.ports import GUIDED_COST
from tests import machines
from tests.api import guided as world
from tests.api.guided import Anthropic, Guided, Script, approved_and_run, guided, planned
from tests.api.test_guided_limits import outcome_of
from tests.awaited import ended, first
from tests.executive.money import ON_THE_WINDOW
from tests.infrastructure.machine.test_agent_session import THOUGHT, _events

WIDE: Final = 120.0
"""How long a session of the real binary is waited for: half a second on the Mac. A deadline for a
test that is red already, as in ``test_agent_session.py``."""


@dataclass
class AModel(Anthropic):
    """The model behind the gateway: it reads the page, and then says what it read. ``more`` is
    what the block of text of its first answer has beside its text."""

    more: dict[str, Any] = field(default_factory=dict)

    async def handler(self, request: httpx.Request) -> httpx.Response:
        self.received.append(request)
        body = json.loads(request.content)
        contents = [THOUGHT, {"type": "text", "text": "Il titolo è Example Domain."}]
        stop = "end_turn"
        if len(self.received) == 1:
            name = next(tool["name"] for tool in body["tools"] if tool["name"].endswith("read"))
            call = {"site": "example.com", "path": "/"}
            read = {"type": "tool_use", "id": "toolu_the_first_read", "name": name}
            contents = [THOUGHT, {"type": "text", "text": "Apro.", **self.more}]
            contents, stop = [*contents, {**read, "input": call}], "tool_use"
        said = [one async for one in _events(body["model"], contents, stop)]
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=b"".join(said)
        )


@asynccontextmanager
async def ela_on_loopback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, more: dict[str, Any]
) -> AsyncIterator[tuple[Guided, asyncio.Future[Any]]]:
    """ELA with the real sessions, served on a port that is **taken here and never let go**: the
    socket is open before ELA knows its number, and it is the one uvicorn is given."""
    monkeypatch.setattr(world, "Anthropic", lambda: AModel(more=more))
    with socket.create_server(("127.0.0.1", 0)) as listening:
        port = str(listening.getsockname()[1])
        sessions: Any = ClaudeAgentSession(tmp_path / "sessions")
        async with guided(
            monkeypatch, tmp_path, Script([]), session=sessions, ELA_API_PORT=port
        ) as g:
            server = uvicorn.Server(uvicorn.Config(g.app, lifespan="off", log_level="error"))
            serving = asyncio.ensure_future(server.serve(sockets=[listening]))
            try:
                yield g, serving
            finally:
                server.should_exit = True
                await ended("the server", serving)


@machines.needs(machines.CLAUDE_CODE)
@pytest.mark.parametrize(
    ("more", "name"),
    [({"zz_new_field": "a value"}, "zz_new_field"), ({"citations": None}, "citations"), ({}, None)],
    ids=["never-seen", "citations-that-is-null", "the-answer-of-today"],
)
async def test_a_field_more_in_an_answer_stops_the_session_with_its_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, more: dict[str, Any], name: str | None
) -> None:
    async with ela_on_loopback(monkeypatch, tmp_path, more) as (g, serving):
        task = await planned(
            g,
            goal="Leggi example.com e dimmi il titolo.",
            sites=["example.com"],
            max_cost_usd="0.05",
        )
        whole = asyncio.ensure_future(approved_and_run(g, task))
        found = await first(whole, "the end of the session", serving, ceiling=WIDE)
        outcome = await outcome_of(g, task)

    if name is None:
        assert (found["outcome"], outcome.error) == ("completed", None), found
        assert len(g.anthropic.received) == outcome.output["calls"] == 2
        return
    assert found["outcome"] == "failed", found
    assert outcome.error is not None and outcome.error.code == GUIDED_COST
    assert len(g.anthropic.received) == outcome.output["calls"] == 1, "the second never left"
    assert outcome.error.message.startswith("the call does not fit: spent 0.0")
    assert outcome.error.message.endswith(
        f' USD; {ON_THE_WINDOW}ELA does not know the key "{name}" of a "text" block'
    )
