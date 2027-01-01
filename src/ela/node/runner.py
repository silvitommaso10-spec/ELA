"""The cycle of a node: enrol, read, announce, report, ask, run, deliver, renew (M12.3).

This is the one module of ``ela.node`` that calls ``Tool.execute`` — architecture rule 16, widened
by path and by caller and not by package. The reason is M12.1 D1's: the Core's executor stays the
only thing that runs a tool **on this machine**, and this is the only thing that runs one on a
machine the Core is not. Everything the Guardian decided arrives inside the order; nothing here
decides anything, and in particular nothing here decides *when*: a node never mints an expiry, it
asks for more time and is told (architecture rule 53).
"""

from __future__ import annotations

import asyncio
import functools
import re
import sys
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from typing import Any, Final

import httpx

from ela.composition.node import NodeWorld, Ordered
from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    ExecutionResult,
    ExecutionStatus,
    PermissionDecision,
    ProviderUsage,
    TaskId,
    WorstCase,
)
from ela.node.client import NodeClient, Reply
from ela.node.errors import (
    REVOKED,
    TWIN,
    UNCONDITIONAL,
    CoreUnreachable,
    NodeError,
    NodeRevoked,
    TwinNode,
)
from ela.node.stop import NodeStop
from ela.permissions import BROWSER_READ, SITE_PATTERN
from ela.ports import (
    KILLED,
    LATER_GESTURE,
    NO_SITES,
    NODE_UNANSWERED,
    QUESTION,
    SPENDING_OVER_RESERVATION,
    UNANSWERED_STATUS,
    UNANSWERED_TIMEOUT,
    UNANSWERED_TRANSPORT,
    CoreUnanswered,
    NotAllowedError,
    TaskStop,
    ToolPort,
    ToolStopped,
    Unanswered,
    VerifierPort,
    WireCode,
    killed_counted,
    killed_of,
)
from ela.tools import VERIFIED_ON_THE_NODE

__all__ = ["Node", "declaration", "envelope_of", "sites_of", "verdict_of"]

RENEW_AT: Final = 0.5
"""How much of the remaining time to let pass before asking for more.

Half, so a renewal that is refused still leaves as much time again to finish or to lose the work
cleanly. Asking at the very end would mean a slow network turns "renewed" into "expired", and
asking immediately would mean asking constantly for work that is about to finish anyway.
"""

IDLE: Final = "IDLE"
BUSY: Final = "BUSY"
"""What the node reports of itself, and the only two it can honestly tell apart."""

DECIDED: Final = frozenset({httpx.codes.NOT_FOUND, httpx.codes.GONE})
"""The statuses on which the Core has decided about this work, so the envelope is nobody's.

The two ``409`` of a delivery share a status and are told apart by ``error.code``, from the
vocabulary of the wire (:class:`~ela.ports.WireCode`): ``delivery.conflict`` is the Core having
decided, ``already_running`` is a "not now" the envelope is kept for (ADR 0038 §12). Until M12.4
both were strings written again here, and the second was never read by anything.
"""


class _NeverStopped:
    """The stop of a task as a node's tool sees it: never raised (M6.3c, ADR 0054 §3).

    The stop of a task does not reach a node, and every tool that travels says so in
    ``stop_point.on_a_node`` — the point of a step on a node is the order sent. Its tools listen
    to this, and hear nothing: a promise to listen here would be a defence that cannot fire.
    ***Since 2026-12-10*** (M13.11, the stop; ADR 0080): **for a tool whose half on a node is the
    envelope** — ``fs.write``, ``model.complete``, ``voice.*`` —, and for a call with no question
    to ask. A tool whose half is the question gets the node's stop that asks
    (:class:`~ela.node.stop.NodeStop`)."""

    def listen(self, where: str) -> None:
        del where

    def is_set(self) -> bool:
        return False

    def stopped(self) -> Awaitable[object]:
        return asyncio.Event().wait()

    def asked(self, where: str) -> Awaitable[object]:
        del where
        future: asyncio.Future[object] = asyncio.get_running_loop().create_future()
        future.set_result(None)
        return future


NEVER_STOPPED: Final = _NeverStopped()
STOPPED_FORM: Final = "stopped"
"""The form of an envelope whose tool was stopped before its point (M13.11, ADR 0080): it did not
act, and the Core mints the result of a stop."""
UNANSWERED_FORM: Final = "unanswered"
"""The form of an envelope whose question had no answer that can be read before the point (M13.11,
ADR 0080): the tool did not pass it, and the Core mints ``node.unanswered``."""


async def declaration(world: NodeWorld) -> dict[str, Any]:
    """What this node says about itself: five fields, and four of them are derived (dec. F).

    ``available_tools`` comes from the objects that were actually built, the way the fake node's
    does, and for the same reason: a declaration written by hand is a promise, and the hard filter
    drops a node that lacks a tool it claimed only after a step has already been placed on it.
    **And from what the machine answers** (M12.4 dec. F): a tool whose half of the machine says it
    is not available is left out. Until M12.4 a node declared every tool it had built, so a machine
    with no ``say`` or no player promised a voice anyway — the orchestrator filters by name, and a
    step could be placed there only to be refused by the machine. On a Mac nothing changes, because
    the Mac has both.

    **A voice the user switched off is still declared**, and that is deliberate. An ``available()``
    is a fact of the machine; ``ELA_VOICE_ENABLED=false`` is a choice of the user, and a switch is
    not a fact of the machine. Declared, the tool arrives and refuses with ``voice.disabled`` —
    a diagnosis the user can act on, which names the switch and says how to turn it back on
    (ADR 0033 §9). Left out of the declaration, the step would find no eligible node at all, and
    "no eligible node" would hide the switch behind a placement that reads like a missing machine.

    ``os`` is the composition's, for the system the node was built for — until M12.4 it was the
    literal ``"MACOS"`` here.

    ``capabilities`` is **empty and deliberately so**: a ``DeviceCapability`` is a trait, no step
    requires one today, and M12.1 D9 keeps ``MISSING_TRAIT`` out of production until some path can
    produce it. Traits arrive with the filter that reads them.
    """
    return {
        "name": world.config.node.node_name,
        "os": world.os.value,
        "capabilities": [],
        "available_tools": [
            tool.name for tool in world.tools.tools() if await _usable(world, tool.name)
        ],
        "performance": world.config.node.node_performance.value,
    }


async def _usable(world: NodeWorld, name: str) -> bool:
    """Whether this machine can run the tool called ``name``: asked of its half, if it has one.

    Read once per declaration, which is at start-up and on a ``412``: a voice that disappears while
    the node runs stays declared until the node announces again, and refuses when it is asked.
    """
    half = world.voices.get(name)
    if half is None:
        return True
    return await half.available()


async def envelope_of(
    world: NodeWorld,
    order: Mapping[str, Any],
    *,
    ask: Callable[[], Awaitable[Reply]] | None = None,
) -> dict[str, Any]:
    """:func:`_enveloped`, **under the order of the moment in the room of the pages** (M13.11, S4;
    ADR 0082): the room knows whether the step leaves its page and where the page it continues on
    must be; and a page the step left held goes in the envelope as ``held`` — host and path —, for
    the Core to accept or not."""
    ordered = Ordered.of(order)
    world.pages.ordered(ordered)
    try:
        envelope = await _enveloped(world, order, ask=ask)
        if (
            ordered is not None
            and envelope.get("form") == "result"
            and envelope.get("status") == ExecutionStatus.SUCCEEDED.value
        ):
            held = await world.pages.held_place(ordered.task)
            if held is not None:
                envelope = {**envelope, "held": held}
        return envelope
    finally:
        world.pages.done()


async def _enveloped(
    world: NodeWorld,
    order: Mapping[str, Any],
    *,
    ask: Callable[[], Awaitable[Reply]] | None = None,
) -> dict[str, Any]:
    """Run the call on **this** node and put what came back in an envelope (ADR 0038 §4).

    The three forms come from the three ways a tool ends, and this is where they are told apart: an
    answer, a refusal of the decision — ``check_decision`` against *this* node's clock, which is
    why that clock is a declared parameter — and an exception, whose type's name travels and whose
    message never does, because a message can carry the user's content off the machine (§57).

    No ``ExecutionResult`` is built here and none is sent: the Core rebuilds it from what this
    envelope reports (M12.1 D1). The node's own instants travel under ``node``, as reported data,
    and never as an instant of the chain.

    **The lookup is inside the ``try``, and that is criterion 7.** An order for a capability this
    node does not have comes back as an ``exception`` envelope instead of killing the cycle: a tool
    never trusts its caller (§28), and since M12.3 the caller is on another machine. In production
    it does not fire — the hard filter drops a node that lacks the tool before a step is placed on
    it (M12.2 dec. L) — which makes it a defence at a new boundary rather than a refusal with no
    producer in the sense of ADR 0026 §7.

    **And the verification, when the order asks for it** (M13.3, ADR 0048): an order that carries
    ``success_conditions`` is about a capability whose verifier reads the machine, and the machine
    is this one. The verifier is looked up **before** the tool acts — a node does not act on what it
    cannot verify — and runs after it, on a result that succeeded, with the order's conditions and
    arguments; its verdict travels in the envelope (:func:`verdict_of`).

    **And the reservation, when the call spends** (M14.1, ADR 0057): before acting the node asks its
    own tool the worst case — its route, its output budget, its prices — and **does not spend
    beyond what the Core reserved** (:func:`beyond_the_reservation`). Not a cap of the node's: the
    Core decided, and the node keeps to it.

    **And the question, for a tool that asks** (M13.11, the stop; ADR 0080): ``ask`` is the
    question of the work in hand, and a tool whose ``stop_point.on_a_node`` is
    :data:`~ela.ports.QUESTION` hears a :class:`~ela.node.stop.NodeStop` built on it; every other
    tool, and every call with no ``ask``, the stop that is never raised. **Two forms more**: a tool
    stopped before its point is ``stopped``; a question with no answer that can be read before the
    point is ``unanswered`` — each a form alone, with nothing of the tool's.

    **And how many questions, with the slowest** (354): whichever way a tool that asks ends, the
    node writes :data:`~ela.ports.NODE_NUMBERS` beside what the tool said (:func:`counted_with`) —
    the node's numbers, never the tool's. ``refused`` carries none: a decision is refused before
    any question; nor does an order that ends here before the tool is given its stop — a read
    without its sites, a capability this node does not have.
    """
    asked = order.get("success_conditions")
    checked: tuple[VerifierPort, tuple[str, ...]] | None = None
    stop: TaskStop = NEVER_STOPPED
    try:
        decision = PermissionDecision.model_validate(dict(order["decision"]))
        capability = CapabilityId(str(order["capability_id"]))
        tool = world.tools.get(capability)
        if asked is not None:
            checked = (world.verifiers.get(capability), tuple(str(c) for c in asked))
        beyond = await beyond_the_reservation(
            world, tool, dict(order["arguments"]), order.get("worst_case")
        )
        if beyond is not None:
            return beyond
        # The boundary of a read (M13.11, ADR 0075 §5; answer 273): the order of ``browser.read``
        # carries the declared sites — this node does not read them —, revalidated here; an order
        # of a read that comes without is not run. Every other order carries none.
        sites: tuple[str, ...] | None = None
        if capability == BROWSER_READ:
            sites = sites_of(order)
            if sites is None:
                return without_sites(world, tool)
        if ask is not None and tool.stop_point.on_a_node == QUESTION:
            stop = NodeStop(ask, tool.stop_point.here)
        result = await tool.execute(decision, dict(order["arguments"]), stop, sites=sites)
    except NotAllowedError:
        return {"form": "refused"}
    except ToolStopped:
        return counted_with({"form": STOPPED_FORM}, stop)
    except CoreUnanswered as unanswered:
        # **Why, before what, how long** (M13.11, 340; ADR 0080): in the envelope, and in a line
        # of the node's — words, a name of a type, integers; nothing of the user's.
        if unanswered.asked is None:
            return counted_with({"form": UNANSWERED_FORM}, stop)
        said = unanswered_said(str(order.get("capability_id")), unanswered.asked)
        print(said, file=sys.stderr, flush=True)
        return counted_with(
            {"form": UNANSWERED_FORM, "unanswered": unanswered.asked.as_json()}, stop
        )
    except Exception as raised:  # noqa: BLE001 — a node reports the type, never the message
        return counted_with({"form": "exception", "exception": type(raised).__name__}, stop)
    if result.error is not None and result.error.code == NODE_UNANSWERED and result.error.details:
        # A question lost after the first gesture (354): the tool ended the step, and the node
        # writes the line it writes for the form.
        lost = Unanswered(**dict(result.error.details))  # type: ignore[arg-type]
        print(unanswered_said(str(capability), lost), file=sys.stderr, flush=True)
    envelope: dict[str, Any] = {
        "form": "result",
        "status": result.status.value,
        "output": dict(result.output),
        "duration_ms": result.duration_ms,
        "node": {"ran_at": result.created_at.isoformat(), "result_id": str(result.id)},
    }
    if result.error is not None:
        envelope["error"] = result.error.model_dump(mode="json")
    if result.usage is not None:
        envelope["usage"] = result.usage.model_dump(mode="json")
    if checked is not None and result.status is ExecutionStatus.SUCCEEDED:
        verifier, conditions = checked
        envelope["verdict"] = await verdict_of(
            verifier, conditions, dict(order["arguments"]), result
        )
    # **After the verdict** (M13.11, ADR 0075 §7): the verifier's look closed the page the tool
    # handed it, and what that closing killed is written under the step's opening — read here, and
    # carried with what the tool's own closings killed.
    # The adapter the step ran on: the profile's for the two «with your accounts» (S2, 8).
    browser = world.browser.adapter_of(capability)
    if browser is not None and capability in VERIFIED_ON_THE_NODE:
        looked = await browser.killed_under(str(decision.step_id))
        if looked:
            envelope["output"] = {**envelope["output"], KILLED: _added(envelope["output"], looked)}
    envelope = counted_with(envelope, stop)
    # **The version of Chrome** (M13.11, ADR 0075 §4; answer 274): written after a step that
    # succeeded, and a launch that failed with another one is «Chrome changed».
    return await asyncio.to_thread(world.browser.judged, capability, envelope)


def counted_with(envelope: dict[str, Any], stop: TaskStop) -> dict[str, Any]:
    """``envelope`` with **the numbers of the questions this step asked** (M13.11, 354; ADR 0080
    §2) in its output — as it is for a tool that does not ask, or was handed nobody to ask."""
    if not isinstance(stop, NodeStop):
        return envelope
    return {**envelope, "output": {**envelope.get("output", {}), **stop.numbers()}}


def unanswered_said(capability: str, asked: Unanswered) -> str:
    """The node's line for a question with no answer (M13.11, 340): of which capability, before
    what, why, and how long it waited — and what followed: before the point nothing was done;
    after a gesture, no other (354)."""
    ended = (
        "The step did not pass its point."
        if re.fullmatch(LATER_GESTURE, asked.before) is None
        else "No other gesture followed."
    )
    why = {
        UNANSWERED_TIMEOUT: "no answer within the time of a question",
        UNANSWERED_TRANSPORT: f"the transport failed ({asked.transport})",
        UNANSWERED_STATUS: f"an answer that cannot be read (status {asked.status})",
    }[asked.why]
    return (
        f"The Core gave no answer before {asked.before} of {capability}: {why}, after "
        f"{asked.waited_ms} ms. {ended}"
    )


def _added(output: Mapping[str, Any], names: tuple[str, ...]) -> dict[str, int]:
    """What the tool said was killed, with ``names`` counted beside it."""
    counts = dict(killed_of(output))
    for name, count in killed_counted(names).items():
        counts[name] = counts.get(name, 0) + count
    return dict(sorted(counts.items()))


def sites_of(order: Mapping[str, Any]) -> tuple[str, ...] | None:
    """The sites an order of a read carries, **revalidated on this node** with the Core's grammar
    of a host name (``SITE_PATTERN``), or ``None`` when there is no list, an empty one, or a name
    that is not one: the node trusts a list no more than it trusts its caller (§28)."""
    found = order.get("sites")
    if not isinstance(found, list | tuple) or not found:
        return None
    if not all(isinstance(one, str) and re.fullmatch(SITE_PATTERN, one) for one in found):
        return None
    return tuple(found)


def without_sites(world: NodeWorld, tool: ToolPort) -> dict[str, Any]:
    """The envelope of a read this node does not make: its order came without its boundary
    (:data:`~ela.ports.NO_SITES`). A result that failed, before any page was opened."""
    error = ErrorMetadata(
        code=NO_SITES,
        message="the order of this read came without the sites of its boundary: nothing was opened",
        tool_name=tool.name,
    )
    return {
        "form": "result",
        "status": ExecutionStatus.FAILED.value,
        "output": {},
        "duration_ms": 0,
        "node": {"ran_at": world.clock.now().isoformat(), "result_id": str(world.ids.new_uuid())},
        "error": error.model_dump(mode="json"),
    }


async def beyond_the_reservation(
    world: NodeWorld, tool: ToolPort, arguments: dict[str, Any], reserved: object
) -> dict[str, Any] | None:
    """The envelope of a call this node does not make because it would spend beyond what the Core
    reserved, or ``None`` when it may (M14.1, ADR 0057).

    A tool that spends nothing is never stopped here. One that spends is, when the order carries
    no reservation, when this node cannot bound the call, or when its worst case is
    more than the Core's: the ``max_tokens`` that leaves this machine is this machine's, and the
    Core reserved its own. The result says the call was **not sent** — ``usage.sent`` false —,
    which is what closes the reservation at zero in the month's ledger.
    """
    both = await tool.worst_case(arguments)
    if both is None:
        return None
    # What this node would pay at most is the lower of its two: which of them the Core reserved is
    # the Core's choice, and either covers it (M14.1d, ADR 0091).
    worst = both if isinstance(both, ErrorMetadata) else both.counted
    bound = None if reserved is None else WorstCase.model_validate(reserved)
    if bound is not None and isinstance(worst, WorstCase) and worst.amount <= bound.amount:
        return None
    said = "nothing" if bound is None else f"{bound.amount.normalize():f}"
    if isinstance(worst, ErrorMetadata):
        here = f"cannot bound this call ({worst.code}: {worst.message or ''})"
    else:
        here = f"would spend up to {worst.amount.normalize():f} on this call"
    error = ErrorMetadata(
        code=SPENDING_OVER_RESERVATION,
        message=f"this node {here}, and the Core reserved {said}: not sent",
        tool_name=tool.name,
    )
    return {
        "form": "result",
        "status": ExecutionStatus.FAILED.value,
        "output": {},
        "duration_ms": 0,
        "node": {"ran_at": world.clock.now().isoformat(), "result_id": str(world.ids.new_uuid())},
        "error": error.model_dump(mode="json"),
        "usage": ProviderUsage(input_tokens=0, output_tokens=0, sent=False).model_dump(mode="json"),
    }


async def verdict_of(
    verifier: VerifierPort,
    conditions: tuple[str, ...],
    arguments: Mapping[str, Any],
    result: ExecutionResult,
) -> dict[str, Any]:
    """What this node's verifier says about ``result``: codes and names, never a message (M13.3).

    The conditions it checked, in the order's order; each failure as its condition and its code;
    or, if the verifier raised, the name of the exception's type — the form an exception already
    travels in (§57). The sentence a person reads the Core composes from the code: a failure's
    message can name a path, and a path is the user's content.
    """
    try:
        failures = await verifier.verify(conditions, arguments, result)
    except Exception as raised:  # noqa: BLE001 — a node reports the type, never the message
        return {"conditions": list(conditions), "failed": [], "exception": type(raised).__name__}
    return {
        "conditions": list(conditions),
        "failed": [
            [_condition(failure.details.get("condition")), failure.code] for failure in failures
        ],
        "exception": None,
    }


def _condition(value: object) -> str | None:
    """The condition a failure is about, or ``None`` for a failure of the contract itself."""
    return value if isinstance(value, str) else None


class Node:
    """One node, running: its identity, its tools, and the one envelope it may owe the Core."""

    def __init__(self, world: NodeWorld, client: NodeClient) -> None:
        self._world = world
        self._client = client
        self._revision = 0
        self._held_task: TaskId | None = None
        """The task of the envelope in hand, for the page it may have left held (M13.11, S4)."""
        self._held_due = ""
        """The expiry of the work of the envelope in hand, as the order said it."""
        self._held: dict[str, Any] | None = None
        """The envelope it has not delivered yet — the one thing a node keeps (M12.1 D7).

        In memory and never on disk: it holds the user's content, and writing it down would put a
        second copy of that on a remote machine, with its own life and its own deletion, to protect
        a case the protocol already closes — if the node dies the assignment expires and M12.1 D6
        decides on the tool's idempotence.
        """

    @property
    def revision(self) -> int:
        return self._revision

    def saw(self, revision: int) -> None:
        """Remember a revision the Core just reported, as an ``ETag`` carried it.

        A node is *told* its revision and never counts one: a node keeping its own counter would be
        guessing, and the guess is wrong exactly when a second process is writing (ADR 0037 §9).
        """
        self._revision = revision

    @property
    def held(self) -> Mapping[str, Any] | None:
        return self._held

    async def held_pages(self) -> None:
        """The pages held between two steps, looked at once a pass (M13.11, S4): a renewal that saw
        a ``401`` stops the node; a page whose end passed is closed."""
        if self._world.pages.revoked:
            raise NodeRevoked(REVOKED)
        await self._world.pages.lapsed()

    def holds_a_page(self) -> bool:
        """Whether the node holds a page the Core accepted, before its end."""
        return self._world.pages.holding()

    # ----------------------------------------------------------------------------------
    # Coming up: read who I am, say what I am, say I am here
    # ----------------------------------------------------------------------------------

    async def refresh(self) -> None:
        """Read the revision from the Core, because this process does not remember one (dec. L)."""
        answered = await self._client.whoami()
        if answered.status == httpx.codes.UNAUTHORIZED:
            raise NodeRevoked(REVOKED)
        seen = answered.revision
        if seen is not None:
            self.saw(seen)

    async def announce(self) -> None:
        """Rewrite the declared half at the revision just read — and read once more on a ``412``.

        Once, and the second ``412`` is a twin (dec. D, dec. L). The refresh lives here, **above**
        the act and not inside it: the contract says every act answers with what the Core said, and
        story 5 asserts that the second of two announcements is a ``412``. An ``announce`` that
        swallowed it and returned the retry's ``200`` would be the one line that breaks that story.
        """
        answered = await self._client.announce(await declaration(self._world), self._revision)
        if answered.status == httpx.codes.PRECONDITION_FAILED:
            await self.refresh()
            answered = await self._client.announce(await declaration(self._world), self._revision)
            if answered.status == httpx.codes.PRECONDITION_FAILED:
                raise TwinNode(TWIN)
        if answered.status == httpx.codes.UNAUTHORIZED:
            raise NodeRevoked(REVOKED)
        if answered.status == httpx.codes.PRECONDITION_REQUIRED:
            # The node forgot its own ``If-Match``: a defect of this code, not of the Core, and it
            # would otherwise walk on into the work loop as though it had announced (dec. D).
            raise NodeError(UNCONDITIONAL)
        seen = answered.revision
        if seen is not None:
            self.saw(seen)

    async def report(self, status: str = IDLE) -> None:
        """A sign of life, so the registry finds this node available at all (ADR 0016 §3).

        **Only what it has observed.** The first version of this line sent ``power_source="AC"``,
        and the orchestrator pays 10 points for that and 10 more for ``IDLE`` — so 20 of the 25
        points this node scored in the measurement of dec. K.3 came from two things it had never
        looked at, on a laptop that may well have been on battery. ``STATUS_POINTS``'s own
        docstring says why that is wrong: "an unknown status must score zero … so that a fact
        nobody observed is never mistaken for a good one". The status is sent because the node
        does know it: idle when it is about to ask, busy while a tool of its own is running.

        **And the power source, read from the machine on every beat** (M12.3c). Until then it was
        not sent at all — a field the orchestrator weighed and nobody produced. **It is sent even
        when the reading is** ``UNKNOWN``, and that was decided (review of 2026-09-16): leaving the
        field out would leave standing an old belief — an ``AC`` nobody has seen since, because the
        registry writes only what a heartbeat gives — and a periodic belief never decides an action
        (ADR 0029 §7). ``UNKNOWN`` scores zero, so a reading that failed can cost this node a
        placement and never win it one.
        """
        power = await self._world.power()
        answered = await self._client.report(status=status, power_source=power.value)
        if answered.status == httpx.codes.UNAUTHORIZED:
            raise NodeRevoked(REVOKED)

    # ----------------------------------------------------------------------------------
    # One turn of the work: ask, run while asking for more time, deliver
    # ----------------------------------------------------------------------------------

    async def turn(self) -> bool:
        """One pass: ask, and if there was work, run it and deliver it. ``True`` if there was.

        A ``204`` is the normal answer and also what a Core being shut down cleanly gives, at once
        instead of holding the request (``api/nodes.py``): the node does not need to tell the two
        apart — they are the same ``204`` — and in both cases it asks again.
        """
        if self._held is not None:
            await self.deliver()
            return True
        asked = await self._client.ask()
        if asked.status == httpx.codes.UNAUTHORIZED:
            raise NodeRevoked(REVOKED)
        if asked.status != httpx.codes.OK:
            if asked.stopping:
                # **The sign of a Core that stops** (M13.11, S4; answer 294): the pages held
                # between two steps are closed, as the browsers of the Core close theirs.
                await self._world.pages.close_all()
            return False
        order = asked.body
        # **The take, at the order** (the adversary after 322, 3): the page of a step that
        # continues leaves its tenure, and its renewal stops — before any ``await``.
        ordered = Ordered.of(order)
        self._world.pages.ordered(ordered)
        self._held_task = None if ordered is None else ordered.task
        self._held_due = str(order.get("expires_at", ""))
        self._held = {
            **await self._run(order),
            "assignment_id": str(order["assignment_id"]),
        }
        await self.deliver()
        return True

    async def _run(self, order: Mapping[str, Any]) -> Mapping[str, Any]:
        """Run the tool, asking for more time while it is still running (M12.2 dec. K).

        The node never decides how long it has: it reads the deadline the order declares, asks
        before it passes, and reads the new one from the answer. At the cap the Core says ``409``
        and the node stops asking — it does not take the time it was refused.
        """
        assignment_id = str(order["assignment_id"])
        running = asyncio.ensure_future(
            envelope_of(
                self._world,
                order,
                ask=functools.partial(self._client.renew, assignment_id, question=True),
            )
        )
        expires_at = datetime.fromisoformat(str(order["expires_at"]))
        while True:
            left = (expires_at - self._world.clock.now()).total_seconds()
            done, _ = await asyncio.wait({running}, timeout=max(left * RENEW_AT, 0.0))
            if done:
                return await running
            # **A heartbeat here too, and it is not a courtesy.** Renewing keeps the *assignment*
            # alive; it says nothing about the *node*, whose availability has a TTL of its own
            # (``ELA_DEVICE_HEARTBEAT_TTL_SECONDS``, 60 s by default). Without this line a tool
            # that runs longer than a minute would leave the node UNAVAILABLE **while it is
            # working** — the work in hand survives, but placement and ``ela device list`` would
            # both be wrong about it for the duration. It is the same defect the by-hand proof
            # found at start-up, one floor down, and the comment that said a turn is bounded by
            # the poll window was false exactly here: a turn that gets work lasts the window
            # **plus** the tool.
            try:
                await self.report(BUSY)
                renewed = await self._client.renew(assignment_id)
            except httpx.TransportError:
                # **The cycle does not leave its tool running alone** (M13.11, the stop; 301 (f);
                # the adversary of the stop, 4): a beat or a renewal that meets no Core — the Core
                # gone halfway through a step — is asked again at the next renewal, by the rule of
                # today on the expiry the cycle read; past that expiry there is no more time to be
                # had, as at the cap: the cycle stops asking and waits for its tool, whose envelope
                # is then the node's to deliver. Until M13.11 the error left ``_run`` here, the tool
                # ran on alone, and its envelope was lost.
                if expires_at <= self._world.clock.now():
                    return await running
                continue
            if renewed.status == httpx.codes.UNAUTHORIZED:
                raise NodeRevoked(REVOKED)
            if renewed.status != httpx.codes.OK:
                # The cap (``409``), or work that is no longer this node's (``404``, ``410``).
                # Either way there is no more time to be had: finish, and let the delivery say
                # what became of it.
                return await running
            expires_at = datetime.fromisoformat(str(renewed.body["expires_at"]))

    async def _tenure(self, assignment: str, body: Mapping[str, Any]) -> None:
        """**The answer of a delivery, for the page held** (M13.11, S4; ADR 0082): the Core holds
        it — the renewal starts —, or not, and the page is closed."""
        task = self._held_task
        if task is None:
            return
        seconds, ends_in = body.get("seconds"), body.get("ends_in")
        if body.get("held") is True and isinstance(seconds, int) and isinstance(ends_in, int):
            self._world.pages.accepted(
                task,
                assignment,
                seconds=seconds,
                ends_in=ends_in,
                renew=functools.partial(self._renewal, assignment),
            )
            return
        await self._world.pages.close(task, assignment)

    async def _renewal(self, assignment: str) -> tuple[int, Mapping[str, Any]] | None:
        """One renewal of a tenure, for the room: the answer, or ``None`` — no answer."""
        try:
            answered = await self._client.renew(assignment)
        except httpx.TransportError:
            return None
        return answered.status, answered.body

    def _unaccepted_past_due(self) -> bool:
        """Whether the page of the envelope in hand waits for the Core past the expiry its work
        had — the order's, by this node's clock, as :meth:`_run` reads it."""
        if self._held_task is None or not self._world.pages.pending(self._held_task):
            return False
        try:
            due = datetime.fromisoformat(self._held_due)
        except ValueError:
            return True
        return due <= self._world.clock.now()

    async def deliver(self) -> None:
        """Hand the envelope over, and keep it only when the Core said "not now" (D7).

        ``200`` the Core has it; ``409 already_running`` it is busy and wrote nothing, so the
        envelope stays here and goes again; anything else — ``404``, ``410``, the other ``409`` —
        is the Core having decided, and then the envelope is nobody's and holding it would be
        holding the user's content for no reason.
        """
        held = self._held
        if held is None:  # pragma: no cover - turn() never calls this with nothing in hand
            return
        answered = await self._client.deliver(held)
        if answered.status == httpx.codes.UNAUTHORIZED:
            raise NodeRevoked(REVOKED)
        assignment = str(held.get("assignment_id"))
        if answered.status == httpx.codes.OK:
            self._held = None  # the Core has it: a node keeps nothing it has been told about
            await self._tenure(assignment, answered.body)
            return
        decided = answered.status in DECIDED or answered.code == WireCode.DELIVERY_CONFLICT
        if decided:
            self._held = None
            if self._held_task is not None:
                await self._world.pages.close(self._held_task, assignment)
        elif self._held_task is not None and self._unaccepted_past_due():
            # **A «held» not accepted within the expiry of its work** (the adversary of S4 after
            # 282, 6; the (f)): the page is closed — its envelope still goes.
            await self._world.pages.close(self._held_task, assignment)
        # And on anything else the envelope **stays**. The first version let it go on every
        # answer that was not ``409 already_running``, which quietly included the ``503`` of a
        # database that was busy and the ``500`` of a Core having a bad day — cases where the Core
        # wrote nothing at all, which is precisely the case D7 exists for. The rule is not "which
        # status is it" but "did the Core decide": ``404`` and ``410`` say the work is not this
        # node's or is too late, and ``delivery.conflict`` says another envelope won. Everything
        # else is a Core that has not made up its mind, and a paid call thrown away for it would
        # be the user's money.


async def coming_up(node: Node) -> None:
    """Read who this node is, say what it is, say it is here (dec. L, dec. D).

    Three acts and not one, and they are here — inside what retries — rather than in
    :func:`~ela.node.run`, because **the ordinary way to start a node is before the Core is up**:
    a reboot brings both terminals back and nothing says which goes first. With these three above
    the loop, a Core that is not listening yet made ``httpx.ConnectError`` escape ``run`` and the
    command, past every ``except`` either of them has, and a person got a traceback and exit ``1``
    where dec. D says "wait and retry" and ADR 0039 §4 says exit ``3``.
    """
    await node.refresh()
    await node.announce()


async def forever(node: Node, *, wait: float, ceiling: int) -> None:
    """Ask, run, deliver, and keep doing it until something says to stop (dec. C, dec. D).

    A dropped connection is not a reason to stop and not a reason to re-enrol: it is a Core that is
    not there yet or not there any more, and the node's whole job is to be the one still waiting.
    It waits, tries again, and gives up only at the ceiling — the count resets on every answer, so
    a Core that comes back has a node that forgot it was ever away.

    Every pass says "I am here" before it asks for anything, because being there is not something
    the Core can infer from the asking: availability has a TTL of its own.
    """
    missed = 0
    ready = False
    while True:
        try:
            if not ready:
                await coming_up(node)
                ready = True
            # **Before every ask, and not only at start-up.** A node is available only as long as
            # the Core has heard from it inside ``ELA_DEVICE_HEARTBEAT_TTL_SECONDS`` (ADR 0016 §3),
            # and a node that reported once goes UNAVAILABLE a minute later — still running, still
            # asking, and never chosen again. Found by hand with two real processes on 2026-09-12:
            # the orchestrator picked this node and then refused it, "is no longer eligible:
            # UNAVAILABLE". The conformance suite could not see it — its stories report once and
            # act at once, on a clock that does not move on its own.
            #
            # Here rather than on a timer of its own, because a turn is bounded by the Core's own
            # poll window: one heartbeat per cycle is one per window, and a window longer than the
            # TTL is a Core whose two settings disagree with each other.
            await node.report()
            # **Here, and not in an ``else:`` after the whole pass.** The count is about "is
            # anybody there", and an answered heartbeat has already answered that. Resetting only
            # at the end of a clean pass meant a Core that answered every heartbeat but dropped
            # every long poll — an intermediary cutting a held connection is the ordinary way that
            # happens — would end the node with "nobody answered after 60 tries", which would have
            # been false sixty times.
            missed = 0
            await node.held_pages()
            await node.turn()
            if node.held is not None:
                # The Core said "not now" (``409 already_running``) and the envelope is still
                # here. Coming straight back would be a loop as tight as the socket allows, for
                # as long as the Core holds the task's lock. This is dec. K.2's interval of
                # resumption, and it is the same number the retry uses.
                await asyncio.sleep(wait)
        except httpx.TransportError:
            missed += 1
            await node.held_pages()
            if missed >= ceiling and node.holds_a_page():
                # **A node that holds a page does not leave** (the 282 (a); S4, 12): until the
                # end the Core named passes; then it leaves as today.
                missed = ceiling - 1
            elif missed >= ceiling:
                raise CoreUnreachable(
                    f"nobody answered at the Core's address after {ceiling} tries."
                ) from None
            await asyncio.sleep(wait)
