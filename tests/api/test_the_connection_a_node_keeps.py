"""**The node leaves a still connection before the Core closes it** (M13.11, 369; ADR 0080 §2).

httpx keeps a still connection 5 s and so does uvicorn: a question that left while the Core was
closing had no answer — ``RemoteProtocolError``, measured with the node's own client. The three
numbers are read **where they live**, never copied: the client :func:`open_node_client` builds, the
limit of a question, and the server ``ela serve`` builds. No test here sleeps, and none hopes for a
race: one of the three that moves until the rule no longer holds makes this red.
"""

from __future__ import annotations

import asyncio
import functools
import socket
from collections.abc import Callable
from typing import Any

import pytest
import uvicorn

from ela.api import server
from ela.composition import Settings
from ela.node.client import open_node_client
from ela.node.stop import QUESTION_SECONDS
from tests.composition.support import create_schema


def leaves_in_time(client_keeps: float, question: float, core_closes: float) -> bool:
    """A connection still for ``client_keeps`` may be taken again, and what is sent on it arrives
    within ``question`` or is no answer anyway: both before the Core closes it."""
    return client_keeps + question < core_closes


def kept_by_the_client() -> float:
    """How long the client a node opens keeps a still connection, from the pool it was given."""
    client: Any = open_node_client("http://core.test")
    return float(client._client._transport._pool._keepalive_expiry)


def closed_by_the_core(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> float:
    """After how long the Core closes a still connection, from the server ``ela serve`` builds —
    all of it but the serving."""
    asyncio.run(create_schema(settings.persistence.db_url))
    seen: list[float] = []

    async def serve(self: Any, sockets: list[socket.socket] | None = None) -> None:
        seen.append(self.config.timeout_keep_alive)

    monkeypatch.setattr(server.Stopping, "serve", serve)
    monkeypatch.setattr(server, "listening_sockets", lambda api: [server.bound("127.0.0.1", 0)])
    server.serve(settings)
    (closes,) = seen
    return closes


def test_a_still_connection_is_left_before_the_core_closes_it(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    keeps, closes = kept_by_the_client(), closed_by_the_core(settings, monkeypatch)

    assert leaves_in_time(keeps, QUESTION_SECONDS, closes), (
        f"the node keeps a still connection {keeps} s, a question may take {QUESTION_SECONDS} s, "
        f"and the Core closes it after {closes} s: a question may leave while the Core is closing"
    )


@pytest.mark.parametrize(
    ("keeps", "question", "closes"),
    [(5.0, 2.0, 5), (2.0, 3.0, 5), (2.0, 2.0, 4)],
    ids=["httpx-s-own-as-before-the-369", "a-longer-question", "a-core-that-closes-sooner"],
)
def test_each_of_the_three_numbers_can_break_the_rule(
    keeps: float, question: float, closes: float
) -> None:
    assert leaves_in_time(2.0, 2.0, 5)
    assert not leaves_in_time(keeps, question, closes)


def test_the_core_s_number_is_the_one_it_is_started_with(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The reading is of the server that is built, not of uvicorn's default."""
    sooner: Callable[..., uvicorn.Config] = functools.partial(uvicorn.Config, timeout_keep_alive=3)
    monkeypatch.setattr(server.uvicorn, "Config", sooner)

    assert closed_by_the_core(settings, monkeypatch) == 3
