"""The seven acts a node performs over HTTP, and nothing it decides (M12.1 D4; ADR 0038 §11).

The node *pulls*: it opens no listening socket and receives no webhook, so the latency of a work
order is its own polling cycle and that is declared rather than hidden (D4). Every act answers with
what the Core said — a :class:`Reply`, status and body — instead of raising on a refusal, because
what the node does about a ``409`` is not the same thing as what it does about a ``410``, and a
layer that turned both into an exception would have thrown the difference away before the decision.

One credential on every request, ``<id>.<secret>`` after ``Bearer`` (ADR 0037 §4), and no id in any
path: the identity *is* the id, a node speaks only for itself.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

import httpx

from ela.node.state import NodeIdentity
from ela.ports import STOPPING_HEADER

__all__ = [
    "ASK_TIMEOUT_SECONDS",
    "CONNECT_TIMEOUT_SECONDS",
    "IDLE_CONNECTION_SECONDS",
    "NodeClient",
    "Reply",
    "open_node_client",
]

CONNECT_TIMEOUT_SECONDS: Final = 5.0
"""How long to wait for the Core to answer at all before calling it unreachable."""

ASK_TIMEOUT_SECONDS: Final = 300.0
"""How long a request for work may stay open before the node treats it as a dead connection.

``POST /nodes/work`` is a long poll: the Core holds it for up to ``ELA_NODE_POLL_SECONDS`` — 25 by
default — and answers ``204`` if nothing arrived. A node cannot read the Core's environment, so
this has to be a ceiling over that setting rather than equal to it, and it is deliberately far
above: a read timeout shorter than the Core's hold would turn the normal case into a dropped
connection every cycle. To be measured against a real node together with the rest of dec. K.
"""

IDLE_CONNECTION_SECONDS: Final = 2.0
"""After how long still a connection is left, and the next request opens another (M13.11, 369).

**The node leaves it before the Core closes it.** httpx keeps a still connection 5 s, and uvicorn,
which serves the Core, closes it after 5 s: a request that left at that instant met a Core that was
closing, and had no answer — 67 questions of 80 between 4.96 and 4.99 s of silence, measured with
this client (ADR 0080 §2). The rule is on three numbers: **this limit plus the time a question may
take stays under the time after which the Core closes**, 2 + 2 < 5, and
``tests/api/test_the_connection_a_node_keeps.py`` reads each of them where it lives.
"""


@dataclass(frozen=True, slots=True)
class Reply:
    """What the Core answered: the status, the body, and the ``ETag`` where there is one."""

    status: int
    body: Mapping[str, Any]
    etag: str | None = None
    stopping: bool = False
    """**The sign of a Core that stops** (M13.11, S4; answer 294): the ``204`` of the long poll
    carries :data:`~ela.ports.STOPPING_HEADER`. Read only there."""

    @property
    def revision(self) -> int | None:
        """The revision the ``ETag`` carries, or ``None`` if there was not one to read.

        Parsed here rather than at each call site, and **never** raising: the tag is the Core's to
        write, so a tag that is not a number is a Core that has changed its mind about the format
        — a thing to ignore and ask again about, not a thing to die of.
        """
        if self.etag is None:
            return None
        digits = self.etag.strip().strip('"')
        return int(digits) if digits.isdigit() else None

    @property
    def code(self) -> str | None:
        """The ``error.code`` of a refusal (ADR 0023 §10), or ``None`` if this is not one.

        The node branches on this and not on the status: ``409`` is two different answers —
        ``already_running``, which means keep the envelope and come back, and ``delivery.conflict``,
        which means the Core has already decided and the envelope is nobody's.
        """
        error = self.body.get("error")
        if isinstance(error, Mapping):
            code = error.get("code")
            if isinstance(code, str):
                return code
        return None


def _body(response: httpx.Response) -> Mapping[str, Any]:
    """The JSON of an answer, or nothing at all — and **nothing** is not an error here.

    A ``204`` carries no body by design. Everything else *should* be a JSON object, because every
    route of ELA answers with a model or with ``problem()`` — but "should" is the Core's promise
    and this runs on another machine, where the thing that answers may be an unhandled exception
    rendered as ``text/plain`` by Starlette, or a proxy's error page. A node that let a decoder
    error out of here would die of the Core's bad day, which is the opposite of what a node is
    for: it is the process that is still there when the Core comes back.
    """
    if response.status_code == httpx.codes.NO_CONTENT:
        return {}
    try:
        parsed: Any = response.json()
    except ValueError:
        return {}
    return parsed if isinstance(parsed, Mapping) else {}


class NodeClient:
    """The Core, as a node sees it: seven acts, one credential, no decisions."""

    def __init__(self, client: httpx.AsyncClient, identity: NodeIdentity | None = None) -> None:
        self._client = client
        self._identity = identity

    @property
    def identity(self) -> NodeIdentity | None:
        return self._identity

    @property
    def _bearer(self) -> dict[str, str]:
        if self._identity is None:  # pragma: no cover - the cycle enrolls before it speaks
            raise RuntimeError("this node has no identity yet")
        return {"Authorization": f"Bearer {self._identity.bearer}"}

    # ----------------------------------------------------------------------------------
    # Becoming a node, and reading what the Core knows of it
    # ----------------------------------------------------------------------------------

    async def enroll(self, code: str, declaration: Mapping[str, Any]) -> Reply:
        """Present the code once and receive the identity: id, secret, revision (ADR 0037 §5).

        The one answer of ELA that carries a node's secret, and it carries it once. On ``201`` the
        identity is kept here so the caller can write it down before anything else happens: a
        secret received and not stored is a row nobody can revoke because nobody can name it.
        """
        answered = await self._client.post(
            "/nodes/enroll", json=dict(declaration), headers={"Authorization": f"Bearer {code}"}
        )
        body = _body(answered)
        if answered.status_code == httpx.codes.CREATED:
            self._identity = NodeIdentity(
                device_id=str(body["device_id"]), secret=str(body["secret"])
            )
        return Reply(answered.status_code, body)

    async def whoami(self) -> Reply:
        """``GET /nodes/me``: the node's own row, and the revision in the ``ETag`` (M12.3 dec. L).

        What a process that came back asks first. It kept its id and its secret on disk and nothing
        else, so the revision is a thing it has to ask for — and the answer puts it exactly where
        the announcement looks for it.
        """
        answered = await self._client.get("/nodes/me", headers=self._bearer)
        return Reply(answered.status_code, _body(answered), answered.headers.get("ETag"))

    async def announce(self, declaration: Mapping[str, Any], revision: int) -> Reply:
        """``PUT /nodes/me`` at the revision last seen: ``If-Match`` in, ``ETag`` out (§9).

        Conditional and never unconditional: a node that announced without the condition would
        overwrite whatever another process claiming its identity had written, and the conflict
        ADR 0035 §5 exists to name would stop being visible to anyone.
        """
        answered = await self._client.put(
            "/nodes/me",
            json=dict(declaration),
            headers={**self._bearer, "If-Match": f'"{revision}"'},
        )
        return Reply(answered.status_code, _body(answered), answered.headers.get("ETag"))

    async def report(self, **observed: Any) -> Reply:
        """``POST /nodes/heartbeat``: a sign of life, and no event (ADR 0016 §6)."""
        answered = await self._client.post(
            "/nodes/heartbeat", json=dict(observed), headers=self._bearer
        )
        return Reply(answered.status_code, _body(answered))

    # ----------------------------------------------------------------------------------
    # The work (ADR 0038 §11)
    # ----------------------------------------------------------------------------------

    async def ask(self) -> Reply:
        """``POST /nodes/work``: ask, and wait there. ``200`` an order, ``204`` nothing."""
        answered = await self._client.post(
            "/nodes/work", headers=self._bearer, timeout=ASK_TIMEOUT_SECONDS
        )
        return Reply(
            answered.status_code,
            _body(answered),
            stopping=answered.headers.get(STOPPING_HEADER) is not None,
        )

    async def deliver(self, envelope: Mapping[str, Any]) -> Reply:
        """``POST /nodes/work/result``: the envelope, with the id of the work in the body."""
        answered = await self._client.post(
            "/nodes/work/result", json=dict(envelope), headers=self._bearer
        )
        return Reply(answered.status_code, _body(answered))

    async def renew(self, assignment_id: str, *, question: bool = False) -> Reply:
        """``POST /nodes/work/renew``: ask for more time on the work in hand, never take it —
        **or, with** ``question``, **ask whether to pass the point of a tool** (M13.11, the stop;
        ADR 0080): the same route, with the key; a question with time left writes nothing."""
        body: dict[str, Any] = {"assignment_id": assignment_id}
        if question:
            body["question"] = True
        answered = await self._client.post("/nodes/work/renew", json=body, headers=self._bearer)
        return Reply(answered.status_code, _body(answered))

    async def aclose(self) -> None:
        await self._client.aclose()


def open_node_client(
    core_url: str,
    identity: NodeIdentity | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> NodeClient:
    """A client pointed at the Core, with the identity it has if it has one.

    ``transport`` is the seam, and it is the same one ``cli/client.py`` has for the same reason:
    the conformance suite passes one that reaches the application in this process, so the stories
    are recited against the real routes without a socket — ``tests/conftest.py`` forbids the suite
    a real one, and §57 is why.

    The limits are httpx's own, written out because ``httpx.Limits`` takes away the ones it is not
    given, but for how long a still connection is kept: :data:`IDLE_CONNECTION_SECONDS`.
    """
    limits = httpx.Limits(
        max_connections=100, max_keepalive_connections=20, keepalive_expiry=IDLE_CONNECTION_SECONDS
    )
    return NodeClient(
        httpx.AsyncClient(
            base_url=core_url, transport=transport, timeout=CONNECT_TIMEOUT_SECONDS, limits=limits
        ),
        identity,
    )
