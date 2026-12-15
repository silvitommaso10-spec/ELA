"""The stop of a task as a tool on **this node** hears it: it asks (M13.11, the stop; ADR 0080).

Until M13.11 a node's tool listened to a stop that was never raised (``_NeverStopped``): the stop
of a task did not reach a node. Now **a tool with a point asks the Core right before it**, with a
renewal of its work that is a question, and reads ``stopped`` in the answer. **No clock and no
period**: the tool asks when it reaches the point.

**The rule of the reading, fail-safe** (the adversary of the stop, 7): an answer is only a ``200``,
or a ``409`` whose code is ``assignment.at_cap``, with ``stopped`` a boolean — inside the ``error``
of the ``409``. Everything else is no answer: a ``409`` of another code, a body that is not JSON, a
``3xx``, another ``4xx`` — ``404``, ``410``, ``401`` among them —, a ``5xx``, a ``200`` without a
boolean ``stopped``, a failure of the transport, and no answer within :data:`QUESTION_SECONDS`
for the whole question. A tool does not pass its point then: :class:`~ela.ports.CoreUnanswered`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, Final

import httpx

from ela.node.client import Reply
from ela.ports import (
    UNANSWERED_STATUS,
    UNANSWERED_TIMEOUT,
    UNANSWERED_TRANSPORT,
    CoreUnanswered,
    ToolStopped,
    Unanswered,
    WireCode,
)

__all__ = ["QUESTION_SECONDS", "NodeStop", "stopped_in"]

QUESTION_SECONDS: Final = 2.0
"""**How long a question may take, the whole of it** (answer 304): the connection and the answer
together — ``asyncio.timeout`` around the request, since httpx's own limit is per phase. The
questions spend the time of the step: up to twenty-two in a ``browser.act``, and a Core this slow
makes the step time out, on the safe side."""


def stopped_in(reply: Reply) -> bool | None:
    """``stopped`` as the answer says it — or ``None``: an answer that cannot be read as one."""
    body: Any = reply.body
    if reply.status == httpx.codes.OK:
        stopped = body.get("stopped") if isinstance(body, dict) else None
        return stopped if isinstance(stopped, bool) else None
    if reply.status == httpx.codes.CONFLICT and isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and error.get("code") == WireCode.ASSIGNMENT_AT_CAP.value:
            stopped = error.get("stopped")
            return stopped if isinstance(stopped, bool) else None
    return None


class NodeStop:
    """Implements :class:`~ela.ports.TaskStop` for one call of one tool **on a node**.

    ``ask`` is the question — a renewal of the work in hand, with ``question`` —; ``here`` the
    tool's own point. :meth:`asked` asks; on a yes it raises this stop's own event, and from there
    :meth:`listen` raises :class:`~ela.ports.ToolStopped`, :meth:`is_set` says yes and
    :meth:`stopped` is done — as on the Core.
    """

    __slots__ = ("_ask", "_event", "_here", "_passed")

    def __init__(self, ask: Callable[[], Awaitable[Reply]], here: str | None) -> None:
        self._ask = ask
        self._here = here
        self._event = asyncio.Event()
        self._passed = False

    def listen(self, where: str) -> None:
        if self._event.is_set():
            raise ToolStopped(where)
        if where == self._here:
            self._passed = True

    def is_set(self) -> bool:
        return self._event.is_set()

    def stopped(self) -> Awaitable[object]:
        return self._event.wait()

    def asked(self, where: str) -> Awaitable[object]:
        return self._question(where)

    async def _question(self, where: str) -> None:
        """**And when there is no answer, why, before what and how long** (M13.11, 340; ADR 0080):
        :class:`~ela.ports.Unanswered`, which the envelope carries and the node's line says. Until
        2026-12-15 the message knew the type and the status, and the envelope threw them away."""
        loop = asyncio.get_running_loop()
        began = loop.time()

        def waited() -> int:
            return max(0, round((loop.time() - began) * 1000))

        try:
            async with asyncio.timeout(QUESTION_SECONDS):
                reply = await self._ask()
        except TimeoutError:
            raise CoreUnanswered(
                f"the Core did not answer before {where} (TimeoutError)",
                Unanswered(UNANSWERED_TIMEOUT, where, waited()),
            ) from None
        except httpx.TransportError as failed:
            kind = type(failed).__name__
            raise CoreUnanswered(
                f"the Core did not answer before {where} ({kind})",
                Unanswered(UNANSWERED_TRANSPORT, where, waited(), transport=kind),
            ) from None
        stopped = stopped_in(reply)
        if stopped is None:
            raise CoreUnanswered(
                f"the Core gave no answer that can be read before {where} ({reply.status})",
                Unanswered(UNANSWERED_STATUS, where, waited(), status=reply.status),
            )
        if stopped:
            self._event.set()

    @property
    def passed(self) -> bool:
        """Whether the tool passed its point in this call."""
        return self._here is None or self._passed
