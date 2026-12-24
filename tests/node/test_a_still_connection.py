"""**A connection older than the node's limit is not used again** (M13.11, 369; ADR 0080 §2).

The pool is the one :func:`open_node_client` gives its client — httpcore's, with ELA's limit —, over
connections of this test and **a clock the test moves**: nothing waits, and nothing is sent. The
requests enter at the pool, because the fence of the suite lets no transport of httpx through
(``tests/script_fences.py``), and the pool is what decides which connection a request takes.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import httpcore
import pytest

from ela.node.client import IDLE_CONNECTION_SECONDS, open_node_client


class Wire(httpcore.AsyncNetworkStream):
    """A connection to a Core that answers every request, and closes nothing."""

    def __init__(self) -> None:
        self.asked = False
        self.requests = 0
        self.closed = False

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        assert self.asked and not self.closed
        self.asked = False
        self.requests += 1
        return b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}"

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        self.asked = True

    async def aclose(self) -> None:
        self.closed = True

    def get_extra_info(self, info: str) -> Any:
        return None


class Wires(httpcore.AsyncNetworkBackend):
    def __init__(self) -> None:
        self.opened: list[Wire] = []

    async def connect_tcp(self, *args: Any, **named: Any) -> httpcore.AsyncNetworkStream:
        self.opened.append(Wire())
        return self.opened[-1]


async def test_a_connection_still_for_longer_than_the_limit_is_left_and_another_opened(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = {"at": 100.0}
    monkeypatch.setattr("httpcore._async.http11.time", SimpleNamespace(monotonic=lambda: now["at"]))
    client: Any = open_node_client("http://core.test")
    pool = client._client._transport._pool
    wires = pool._network_backend = Wires()

    async def ask() -> None:
        answered = await pool.request("POST", "http://core.test/nodes/work/renew", content=b"{}")
        assert answered.status == 200

    await ask()
    now["at"] += IDLE_CONNECTION_SECONDS
    await ask()
    assert [one.requests for one in wires.opened] == [2], "still for the limit: taken again"

    now["at"] += IDLE_CONNECTION_SECONDS + 0.001
    await ask()

    assert [one.requests for one in wires.opened] == [2, 1]
    assert [one.closed for one in wires.opened] == [True, False], "the node closes it, not the Core"
    await client.aclose()


def test_only_that_limit_is_the_node_s_own() -> None:
    """How many connections and how many kept are httpx's, unchanged: ``httpx.Limits`` with one
    number would have taken the other two away."""
    import httpx

    of_the_node: Any = open_node_client("http://core.test")
    of_httpx: Any = httpx.AsyncClient()
    ours, theirs = of_the_node._client._transport._pool, of_httpx._transport._pool

    assert ours._max_connections == theirs._max_connections == 100
    assert ours._max_keepalive_connections == theirs._max_keepalive_connections == 20
    assert ours._keepalive_expiry != theirs._keepalive_expiry
