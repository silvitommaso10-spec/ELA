"""The stories of the work protocol, once, for every driver (M12.2, dec. P; ADR 0038 §18).

Thirteen from M12.2, and a fourteenth since M13.3 (ADR 0048): what a node verifies on its own
machine is verified there, and the Core's disk neither fails it nor saves it.

Each story is a property of the **protocol**, not of an implementation: a node enrolls, announces,
asks, runs, reports back, goes quiet, comes back late, comes back twice, is revoked halfway. They
are written against :class:`~tests.conformance.driver.NodeDriver` and parametrised over the drivers,
so M12.3 and M12.4 recite these and do not copy them. **The companion of M12.5 does not**: it takes
no work, and its own nine stories are in ``test_companion_contract.py`` (ADR 0043).

**What this suite cannot prove — read this before trusting it**, in the form of
``tests/foreign_machine.py:24``. The property this repository's suite claims of itself is *"the
suite says the same thing on two machines"*; this one has to say the same thing about four
implementations, and its limits are:

* **One process, one event loop.** Two nodes here interleave at their ``await`` points. The real
  concurrency of a claim is proved elsewhere, with two SQL connections and a barrier
  (``tests/infrastructure/persistence/test_assignment_claim_race.py``).
* **No network.** The ASGI transport has no TCP, no Tailscale, no NAT, no connection cut halfway
  through a body, no intermediary closing a long-poll. "It degrades into polling" is proved by a
  driver that asks again, not by a network that makes it.
* **The clock is the Core's ``FakeClock``.** No node's real clock, no drift, no timeout of a real
  HTTP client. The expiry is proved; its tuning is not.
* **No TCC, no microphone, no screen, no keys.** ``voice.speak`` runs on a fake ``SpeechPort``; the
  wall of ADR 0029 §16 — the grant of Terminal.app, a signed executable — is not here.
* **The envelope survives a restart only as far as the driver makes it.** In the fake node that is a
  simulation; a real node proves it with its own driver.
* **Where a node keeps its secret never travels over HTTP**, so this suite cannot see it. M12.3 and
  M12.4 measured that on their own machines, and M12.5 measured the browser's cookie on the iPhone.
* **No browser and no Shortcut.** What the companion recites is in ``test_companion_contract.py``,
  and what only the iPhone could say was measured by hand (M12.5, P1–P4).
* It proves that **the Core honours the contract in front of these stories**. It does not prove that
  an implementation is right beyond the stories its driver can recite.

Green here means: the Core and this node say the same thing about the contract. Green with the
driver of a real node, on its machine, is what counts.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    ActorKind,
    AuditEvent,
    AuditEventType,
    ExecutionStatus,
    StepId,
    TaskEventType,
    TaskId,
)
from ela.ports import NODE_NUMBERS
from ela.testing.fakes import FakePage
from ela.tools.verifiers import SPEECH_TEXT_MATCHES, SPEECH_TOOK_REAL_TIME
from tests import machines
from tests.api.support import echo_plan, note_plan
from tests.conformance.conftest import CORE_PAGE_TEXT, SITE
from tests.conformance.driver import Conformance, NodeDriver, NodeKit, needs
from tests.conformance.fake_node import FAKE
from tests.conformance.real_node import MACOS, WINDOWS

E = AuditEventType
T = TaskEventType
PAST_THE_TTL = timedelta(seconds=61)
"""One second past ``ELA_ASSIGNMENT_TTL_SECONDS`` of the suite: the work is over, and so is the
Core's belief that the node is there (the heartbeat TTL is a minute too)."""

KITS: tuple[NodeKit, ...] = (FAKE, MACOS, WINDOWS)
"""Every implementation that recites the contract of the **work**: the stories
below do not change — which is the whole claim of dec. P.

Two since M12.3, and the second is the one that matters: ``macos-node`` is the code ``ela node run``
runs, not an implementation written for this file. The first thing it found was a hole — a process
that comes back has no revision to announce against, and nothing in the protocol gave it one — and
that is what ``GET /nodes/me`` and the two new lines of story 11 are (M12.3 dec. L).

Since M12.4 the second is :class:`~tests.conformance.real_node.RealNodeKit` naming ``Darwin``: the
real node's driver takes the system it builds as a name, so the composition a kit recites does not
depend on the runner the suite happens to run on (ADR 0031 §3). The third, ``windows-node``, is the
same driver naming Windows (M12.4 dec. G)."""


def with_its_needs(one: NodeKit) -> Any:
    """A kit as a parameter, with what it needs of the machine: the macos-node kit writes its secret
    with ``os.fchmod``, which only a POSIX kernel has."""
    if one is MACOS:
        return pytest.param(
            one,
            id=one.name,
            marks=machines.needs(
                machines.POSIX, why="the macos-node kit writes its secret with os.fchmod"
            ),
        )
    return pytest.param(one, id=one.name)


@pytest.fixture(params=[with_its_needs(one) for one in KITS])
def kit(request: pytest.FixtureRequest) -> NodeKit:
    """A kit, and the one kit a Windows runner cannot build, declared (M12.4 dec. G).

    ``macos-node`` writes its secret with the ``BITS`` mode, and on a PC Python 3.12 has no
    ``os.fchmod``: P1 saw its stories fall at that line. It needs a POSIX kernel, said **in the one
    place** (``tests/machines.py``, M9.5) on its parameter — not in :data:`KITS`, which
    ``test_unsupported.py`` reads by name, and not in the kit's ``unsupported`` map, which speaks
    of the protocol and not of the machine the suite runs on.
    """
    chosen: NodeKit = request.param
    return chosen


def speak_plan() -> dict[str, Any]:
    """A plan of one ``voice.speak`` step: a capability that travels and **cannot be repeated**.

    It needs the user's consent every time (the capability requires an authorization), which is what
    makes it the right tool for the stories about a node that goes quiet: the Core wrote a STARTED
    record before handing it out, so "whether it acted is unknown" is a real doubt.
    """
    return {
        "goal": "dire una frase",
        "steps": [
            {
                "id": "3f1d2c4b-5a69-4e7f-8b01-2c3d4e5f6a71",
                "goal": "speak",
                "required_capabilities": ["voice.speak"],
                "arguments": {"text": "La riunione è spostata a giovedì.", "purpose": "confermare"},
                "risk": "MEDIUM",
                "expected_result": "the sentence is spoken",
                "success_conditions": [SPEECH_TOOK_REAL_TIME, SPEECH_TEXT_MATCHES],
                "requires_authorization": True,
            }
        ],
    }


def tid(task_id: str) -> TaskId:
    return TaskId(UUID(task_id))


async def audit(world: Conformance, task_id: str) -> tuple[AuditEvent, ...]:
    return await world.ela.audit.read(task_id=tid(task_id))


async def types(world: Conformance, task_id: str) -> list[AuditEventType]:
    return [event.event_type for event in await audit(world, task_id)]


async def chosen(world: Conformance, task_id: str) -> list[AuditEvent]:
    return [one for one in await audit(world, task_id) if one.event_type is E.DEVICE_SELECTED]


async def released(world: Conformance, task_id: str) -> list[object]:
    events = await world.ela.repository.events(tid(task_id))
    return [one for one in events if one.event_type is T.STEP_RELEASED]


async def step_of(world: Conformance, task_id: str) -> StepId:
    detail = (await world.client.get(f"/tasks/{task_id}")).json()
    return StepId(UUID(detail["steps"][0]["id"]))


async def stored(world: Conformance, task_id: str) -> tuple[object, ...]:
    return await world.ela.results.for_step(tid(task_id), await step_of(world, task_id))


async def handed(
    world: Conformance,
    kit: NodeKit,
    plan: Mapping[str, Any],
    *,
    node: NodeDriver | None = None,
    privacy: str | None = "TRUSTED",
) -> tuple[str, NodeDriver]:
    """A task whose one step is handed out: the walk of production, and the user's consent if asked.

    Nothing here is a shortcut around the Core: the task is created through ``POST /tasks`` with the
    sensitivity the user declares, and the walk is ``POST /tasks/{id}/run``.
    """
    worker = await kit.node(world) if node is None else node
    task_id = await world.task(plan, privacy=privacy)
    walked = await world.walk(task_id)
    if walked.body["outcome"] == "waiting_approval":
        await world.approve(task_id)
        walked = await world.walk(task_id)
    assert walked.body["outcome"] == "assigned", walked.body
    return task_id, worker


async def taken(
    world: Conformance,
    kit: NodeKit,
    plan: Mapping[str, Any],
    *,
    node: NodeDriver | None = None,
) -> tuple[str, NodeDriver, Mapping[str, Any]]:
    """Handed out **and claimed**: the order the node received is what it will run."""
    task_id, worker = await handed(world, kit, plan, node=node)
    asked = await worker.ask()
    assert asked.status == 200, asked.body
    return task_id, worker, asked.body


# ----------------------------------------------------------------------------------------
# 1. Enrolled, announces, asks, runs, reports
# ----------------------------------------------------------------------------------------


async def test_story_enrolled_and_reports(world: Conformance, kit: NodeKit) -> None:
    """The whole turn, and who wrote each part of it: a declared task, a node that wins it, the call
    it receives, the envelope it brings back, the step that closes, the run that completes.

    **Every decision is the Core's.** Not one event of this task is written by a node: the
    permission, the execution, the verification and the closing are ELA's, and what the node
    contributed is the half of the result that is its tool's word (D7).
    """
    needs(kit, "enrolled_and_reports")
    task_id, node = await handed(world, kit, echo_plan())

    asked = await node.ask()
    envelope = await node.run(asked.body)
    delivered = await node.deliver(envelope)
    closed = await world.walk(task_id)

    assert asked.status == 200
    assert delivered.status == 200, delivered.body
    assert delivered.body["step"] == "COMPLETED"
    assert closed.body["outcome"] == "completed"
    assert [
        str(one.device_id)
        for one in await audit(world, task_id)
        if one.event_type is E.TOOL_EXECUTED
    ] == [node.device_id]
    assert E.EXECUTION_VERIFIED in await types(world, task_id)
    assert ActorKind.DEVICE not in {one.actor.kind for one in await audit(world, task_id)}


async def test_every_decision_of_the_story_is_written_by_the_core(
    world: Conformance, kit: NodeKit
) -> None:
    """Criterion 7, named event by named event: **what decides is written by the Core.**

    The plan is ``voice.speak``, so all five writes of the criterion exist — a tool that cannot be
    repeated is the only way a STARTED record is one of them. The record must be the Core's too: it
    is in the Core's store, stamped with the Core's instant, for a node that never touched it.

    "The Core" is **its own components and never the node**: the executor and the engine sign as
    ``ELA``, the Guardian signs its own decisions as ``SYSTEM/permission-guardian`` (ADR 0011), and
    the way of the work signs as ``SYSTEM/assignments``. So what is asserted of each named event is
    that it carries one of those and not the node's identity — the weaker form, "no event has a
    DEVICE actor", would pass even if one of the five stopped being written at all.
    """
    needs(kit, "enrolled_and_reports")
    task_id, node = await handed(world, kit, speak_plan())
    asked = await node.ask()
    claimed_at = world.clock.now()

    await node.deliver(await node.run(asked.body))
    await world.walk(task_id)

    written = {one.event_type: one for one in await audit(world, task_id)}
    for kind in (E.PERMISSION_DECIDED, E.TOOL_EXECUTED, E.EXECUTION_VERIFIED, E.STEP_COMPLETED):
        assert kind in written, kind
        actor = written[kind].actor
        assert actor.kind in {ActorKind.ELA, ActorKind.SYSTEM}, kind
        assert actor.id != node.device_id, kind  # never the node, whatever it delivered
    records = [one for one in await stored(world, task_id) if one.status is ExecutionStatus.STARTED]  # type: ignore[attr-defined]
    assert len(records) == 1  # the STARTED record of a tool that cannot be repeated (D14)
    assert records[0].created_at == claimed_at  # the Core's clock, at the claim
    assert records[0].device_id is not None and str(records[0].device_id) == node.device_id


async def test_the_same_plan_leaves_the_same_trail_here_and_on_the_node(
    world: Conformance, kit: NodeKit
) -> None:
    """Criterion 5, measured where the node is a real driver: the two trails are **equal**.

    The same plan twice — once undeclared, so it runs on this machine, once declared ``TRUSTED``, so
    it goes out to the node — and the sequence of audit event types is the same. The defect this
    guards against is the one ADR 0031 was written about: two paths that should say the same thing
    and drift in silence. That they are equal is a property of the design (the second half has one
    implementation) and not a coincidence: the claim writes no audit event, and ``STEP_RELEASED``
    appears only when work expires, which here it never does.

    ``tests/executive/test_local_remote_parity.py`` asserts the same property against an in-process
    node; this one asserts it against the driver a real node will implement.
    """
    needs(kit, "enrolled_and_reports")
    node = await kit.node(world)
    here = await world.task(echo_plan())
    assert (await world.walk(here)).body["outcome"] == "completed"

    there, _ = await handed(world, kit, echo_plan(), node=node)
    asked = await node.ask()
    await node.deliver(await node.run(asked.body))
    assert (await world.walk(there)).body["outcome"] == "completed"

    assert await types(world, there) == await types(world, here)


# ----------------------------------------------------------------------------------------
# 2. Never asks
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("plan", [echo_plan, speak_plan], ids=["core-echo", "voice-speak"])
async def test_story_never_asks(world: Conformance, kit: NodeKit, plan: Any) -> None:
    """An offer nobody claimed: nobody can have acted, so the step goes back in play — **whatever
    the tool** (dec. F). Choosing by idempotency here would fail a step nothing ever started."""
    needs(kit, "never_asks")
    task_id, node = await handed(world, kit, plan())

    world.clock.advance(PAST_THE_TTL)
    await node.report()  # alive, and still never asked: the expiry is about the work
    await world.walk(task_id)

    assert len(await released(world, task_id)) == 1
    assert len(await chosen(world, task_id)) == 2  # placed again, by whoever chooses (ADR 0026 §10)
    assert "execution.interrupted" not in str(await audit(world, task_id))


# ----------------------------------------------------------------------------------------
# 3. Goes quiet
# ----------------------------------------------------------------------------------------


async def test_story_goes_quiet_with_a_repeatable_tool(world: Conformance, kit: NodeKit) -> None:
    """It claimed and said nothing. ``core.echo`` can be run again, so there is no STARTED record to
    protect: the step is released and the node that is still reporting takes it."""
    needs(kit, "goes_quiet")
    task_id, gone, _ = await taken(world, kit, echo_plan())
    alive = await kit.node(world)

    world.clock.advance(PAST_THE_TTL)
    await alive.report()  # the other one stays silent, and silence is what the expiry reads
    walked = await world.walk(task_id)

    assert walked.body["outcome"] == "assigned"
    assert len(await released(world, task_id)) == 1
    assert str((await chosen(world, task_id))[-1].device_id) == alive.device_id


async def test_story_goes_quiet_with_a_tool_that_cannot_be_repeated(
    world: Conformance, kit: NodeKit
) -> None:
    """Same silence, different answer: ``voice.speak`` was started on the node, so whether it acted
    is unknown — the step is failed ``execution.interrupted`` with ``retryable``, and **no row
    claims the tool ran**. The Core does not invent an outcome, and it does not run it again."""
    needs(kit, "goes_quiet")
    task_id, gone, _ = await taken(world, kit, speak_plan())
    alive = await kit.node(world)

    world.clock.advance(PAST_THE_TTL)
    await alive.report()
    walked = await world.walk(task_id)

    assert walked.body["outcome"] == "failed"
    failed = [one for one in await audit(world, task_id) if one.event_type is E.STEP_FAILED][-1]
    assert failed.error is not None
    assert failed.error.code == "execution.interrupted"
    assert failed.error.retryable is True
    assert len(await released(world, task_id)) == 0  # it was not released: something may have run
    rows = [one.status.value for one in await stored(world, task_id)]  # type: ignore[attr-defined]
    assert set(rows) == {"STARTED"}  # the record of an intention, and no outcome beside it


# ----------------------------------------------------------------------------------------
# 4. Comes back late
# ----------------------------------------------------------------------------------------


async def test_story_comes_back_late(world: Conformance, kit: NodeKit) -> None:
    """Delivered after the expiry: ``410``, and the step is not touched by it.

    Accepting it would make the expiry of D6 a fact that depends on who passed by. What the node
    reports is kept as its **word** — the status, never the output — because for a tool that cannot
    be repeated it is the only thing that resolves "whether it acted"."""
    needs(kit, "comes_back_late")
    task_id, node, order = await taken(world, kit, echo_plan())
    envelope = await node.run(order)

    world.clock.advance(PAST_THE_TTL)
    late = await node.deliver(envelope)

    assert late.status == 410
    assert late.code == "assignment.expired"
    refusals = [one for one in await world.ela.audit.read() if one.event_type is E.DEVICE_REJECTED]
    assert refusals[-1].payload["reason"] == "late"
    assert refusals[-1].payload["reported_status"] == "SUCCEEDED"
    assert "ciao" not in str(refusals[-1].payload)
    assert await stored(world, task_id) == ()  # nothing of the delivery was written


# ----------------------------------------------------------------------------------------
# 5. Comes back in two
# ----------------------------------------------------------------------------------------


async def test_story_comes_back_twice_over(world: Conformance, kit: NodeKit) -> None:
    """Two processes claiming one identity (ADR 0035 §5, ADR 0037 §9).

    They announce at the same revision: one wins and reads the new ``ETag``, the other is told it
    believed something false about the row — ``412`` and ``DEVICE_IDENTITY_CONFLICT``. Then they ask
    together: exactly **one** order comes out, because work is taken once (D16). Then they both
    deliver: the same envelope is the same answer, and a different one is a conflict.
    """
    needs(kit, "comes_back_twice_over")
    node = await kit.node(world)
    twin = node.clone()

    first = await node.announce(name="pc-uno")
    second = await twin.announce(name="pc-due")

    assert (first.status, second.status) == (200, 412)
    assert first.etag is not None
    assert any(one.event_type is E.DEVICE_IDENTITY_CONFLICT for one in await world.ela.audit.read())

    task_id, _ = await handed(world, kit, echo_plan(), node=node)
    answers = [await node.ask(), await twin.ask()]
    assert sorted(one.status for one in answers) == [200, 204]
    winner, order = next(
        (one, got.body) for one, got in zip((node, twin), answers, strict=True) if got.status == 200
    )
    envelope = await winner.run(order)
    accepted = await winner.deliver(envelope)
    events = len(await world.ela.audit.read())

    replica = await twin.deliver(envelope, assignment_id=str(order["assignment_id"]))

    assert accepted.status == 200
    assert replica.status == 200  # the same bytes: the same answer, and nothing written twice
    assert len(await world.ela.audit.read()) == events

    other = await twin.deliver(
        {**envelope, "output": {"message": "altro"}}, assignment_id=str(order["assignment_id"])
    )

    assert other.status == 409
    assert other.code == "delivery.conflict"
    # A conflict *is* an action of the way of the work: exactly one ``DEVICE_REJECTED`` for it.
    assert len(await world.ela.audit.read()) == events + 1


# ----------------------------------------------------------------------------------------
# 6. Ask together
# ----------------------------------------------------------------------------------------


async def test_story_ask_together(world: Conformance, kit: NodeKit) -> None:
    """Two nodes ask at the same time: each receives only its own, and an offer for one **never**
    comes out for the other — the order is the answer to the request of the node the assignment
    names (regola 51, D4)."""
    needs(kit, "ask_together")
    first = await kit.node(world)
    second = await kit.node(world)
    task_id, _ = await handed(world, kit, echo_plan(), node=first)
    named = str((await chosen(world, task_id))[-1].device_id)
    mine, theirs = (first, second) if named == first.device_id else (second, first)

    stranger = await theirs.ask()
    owner = await mine.ask()

    assert stranger.status == 204
    assert owner.status == 200
    assert str(owner.body["assignment_id"])


# ----------------------------------------------------------------------------------------
# 7. Delivers twice
# ----------------------------------------------------------------------------------------


async def test_story_delivers_twice(world: Conformance, kit: NodeKit) -> None:
    """A network that retries is not an action (ADR 0016 §6): the same answer, no new row, no new
    event, and the step is not reopened."""
    needs(kit, "delivers_twice")
    task_id, node, order = await taken(world, kit, echo_plan())
    envelope = await node.run(order)
    first = await node.deliver(envelope)
    events = len(await world.ela.audit.read())
    rows = len(await stored(world, task_id))

    again = await node.deliver(envelope, assignment_id=str(order["assignment_id"]))

    assert (first.status, again.status) == (200, 200)
    assert again.body == first.body
    assert len(await world.ela.audit.read()) == events
    assert len(await stored(world, task_id)) == rows


# ----------------------------------------------------------------------------------------
# 8. Delivers what is not its own
# ----------------------------------------------------------------------------------------


async def test_story_delivers_what_is_not_its_own(world: Conformance, kit: NodeKit) -> None:
    """A node delivering on another's work is told exactly what it is told about an id the Core
    never minted: ``404``, one sentence. The other node's work is untouched, and the audit — which
    the user reads and nodes do not — keeps the difference."""
    needs(kit, "delivers_what_is_not_its_own")
    task_id, owner, order = await taken(world, kit, echo_plan())
    stranger = await kit.node(world)
    envelope = await owner.run(order)

    refused = await stranger.deliver(envelope, assignment_id=str(order["assignment_id"]))
    unknown = await stranger.deliver(envelope, assignment_id="00000000-0000-4000-8000-00000000ffff")

    assert refused.status == unknown.status == 404
    assert refused.body == unknown.body  # the same sentence: the difference is not for a node
    assert await stored(world, task_id) == ()
    assert (await owner.deliver(envelope)).status == 200  # its own work was never disturbed


# ----------------------------------------------------------------------------------------
# 9. Revoked halfway
# ----------------------------------------------------------------------------------------


async def test_story_revoked_halfway(world: Conformance, kit: NodeKit) -> None:
    """The user revokes a node that is holding work (D17): the secret opens nothing, and the work is
    over at that instant — so the next walk applies D14's answer **without waiting the TTL**."""
    needs(kit, "revoked_halfway")
    task_id, node, order = await taken(world, kit, echo_plan())
    envelope = await node.run(order)

    await world.revoke(node.device_id)
    refused = await node.deliver(envelope)
    world.clock.advance(timedelta(seconds=1))
    walked = await world.walk(task_id)

    assert refused.status == 401
    rejections = [
        one.payload for one in await world.ela.audit.read() if one.event_type is E.DEVICE_REJECTED
    ]
    # Written by M12.1's registry — and **not** a second time by the way of the work: the middleware
    # refuses before the handler, so the work path never sees this delivery at all.
    assert [one["reason"] for one in rejections] == ["revoked"]
    assert world.clock.now().isoformat() < str(order["expires_at"])  # the TTL had not passed
    assert walked.body["outcome"] == "completed"  # released, placed again, and run here
    assert len(await released(world, task_id)) == 1


# ----------------------------------------------------------------------------------------
# 10. Works longer than the TTL
# ----------------------------------------------------------------------------------------


async def test_story_works_longer_than_the_ttl(world: Conformance, kit: NodeKit) -> None:
    """A tool that takes longer than the TTL renews, and the renewal has a cap: at the cap ``409``,
    and the work expires when it says. No audit for a renewal — a sign of life is not an action."""
    needs(kit, "works_longer_than_the_ttl")
    task_id, node, order = await taken(world, kit, echo_plan())
    assignment_id = str(order["assignment_id"])
    events = len(await world.ela.audit.read())

    world.clock.advance(timedelta(seconds=30))
    first = await node.renew(assignment_id)
    world.clock.advance(timedelta(seconds=30))
    second = await node.renew(assignment_id)
    world.clock.advance(timedelta(seconds=30))
    at_cap = await node.renew(assignment_id)

    assert (first.status, second.status) == (200, 200)
    assert second.body["expires_at"] > first.body["expires_at"]
    assert at_cap.status == 409
    assert at_cap.code == "assignment.at_cap"
    assert len(await world.ela.audit.read()) == events  # no renewal is an action (ADR 0016 §6)

    delivered = await node.deliver(await node.run(order))

    assert delivered.status == 200  # still inside the cap: the work it renewed is the work it had
    assert delivered.body["step"] == "COMPLETED"


# ----------------------------------------------------------------------------------------
# 11. The Core dies halfway
# ----------------------------------------------------------------------------------------


async def test_story_the_core_dies_halfway(world: Conformance, kit: NodeKit) -> None:
    """A new process over the same database, between the claim and the delivery.

    The node reconnects and delivers, and it is accepted: nothing the Core needs for that lived in
    the memory of the process that died (M5.3, ADR 0015). And ``recover()`` — which runs in the
    lifespan of the new process — does **not** fail the task: an assignment alive is not silence
    (ADR 0038 §9), because every write that sets an expiry wrote a heartbeat first.
    """
    needs(kit, "the_core_dies_halfway")
    task_id, node, order = await taken(world, kit, echo_plan())
    envelope = await node.run(order)

    await world.reborn()
    await node.restart()  # for a node, a Core that went away is a connection to make again
    delivered = await node.deliver(envelope)

    assert delivered.status == 200, delivered.body
    assert delivered.body["step"] == "COMPLETED"
    assert (await world.client.get(f"/tasks/{task_id}")).json()["state"] != "FAILED"
    assert (await world.walk(task_id)).body["outcome"] == "completed"
    # And it can still speak about itself, which is not the same claim (M12.3 dec. L). A restart
    # keeps what is on disk — the id and the secret — and the revision is on neither, so a process
    # that came back has to ask for it. Measured by sabotage: a ``restart`` that skips the read
    # fails here with ``412 identity_conflict``, "is at revision 1, not 0".
    #
    # What this does **not** pin, and it is worth knowing which half is which: a node that wrote
    # the revision down would also pass. Only an announcement moves a revision (verified: the
    # conditional UPDATE is the one writer), so nothing in one process's story can make a stored
    # number go stale — that takes a second process, and it has a story of its own, the fifth.
    # This one pins the half that a real node meets on every single start: having nothing.
    announced = await node.announce(name="tornato")
    assert announced.status == 200, announced.body


# ----------------------------------------------------------------------------------------
# 12. An undeclared task never arrives
# ----------------------------------------------------------------------------------------


async def test_story_an_undeclared_task_never_arrives(world: Conformance, kit: NodeKit) -> None:
    """The same plan and the same node, with the sensitivity nobody declared: the step runs **here**
    and the node is offered nothing. The default is the strictest level (D18), and that is the one
    half of M12.1's criterion 8 that is still true."""
    needs(kit, "an_undeclared_task_never_arrives")
    node = await kit.node(world)
    task_id = await world.task(echo_plan())

    walked = await world.walk(task_id)
    asked = await node.ask()

    assert walked.body["outcome"] == "completed"
    assert asked.status == 204
    refusals = {
        candidate["device_id"]: candidate["refusals"]
        for candidate in (await chosen(world, task_id))[-1].payload["candidates"]
    }
    assert "PRIVACY" in refusals[node.device_id]


# ----------------------------------------------------------------------------------------
# 13. What is verified only here never arrives
# ----------------------------------------------------------------------------------------


async def test_story_what_is_verified_only_here_never_arrives(
    world: Conformance, kit: NodeKit
) -> None:
    """A ``workspace.write_note`` step of a declared task stays on this machine (D15): its verifier
    reads **this** disk, so from anywhere else it would prove nothing — and a note with the same
    path in the Core's workspace would be a false positive. The node is offered nothing, and the
    reason says ``UNVERIFIABLE``."""
    needs(kit, "what_is_verified_only_here_never_arrives")
    node = await kit.node(world)
    task_id = await world.task(note_plan(), privacy="TRUSTED")

    walked = await world.walk(task_id)
    if walked.body["outcome"] == "waiting_approval":
        await world.approve(task_id)
        walked = await world.walk(task_id)
    asked = await node.ask()

    assert walked.body["outcome"] == "completed"
    assert asked.status == 204
    refusals = {
        candidate["device_id"]: candidate["refusals"]
        for candidate in (await chosen(world, task_id))[-1].payload["candidates"]
    }
    assert "UNVERIFIABLE" in refusals[node.device_id]


# ----------------------------------------------------------------------------------------
# 14. What is verified on the node is verified there (M13.3, ADR 0048)
# ----------------------------------------------------------------------------------------

WRITTEN = "# M13.3\n\nScritto sulla radice del nodo.\n"


def write_plan() -> dict[str, Any]:
    """A plan of one ``fs.write`` step: ``HIGH``, asked every time, verified where it happens."""
    return {
        "goal": "scrivere un file su un'altra macchina",
        "steps": [
            {
                "id": "5c0e7a31-2b4d-4f6a-9e81-7d3c2b1a0f14",
                "goal": "write",
                "required_capabilities": ["fs.write"],
                "arguments": {
                    "path": "ELA/prova.md",
                    "body": WRITTEN,
                    "overwrite": False,
                    "purpose": "la storia 14 del contratto",
                },
                "risk": "HIGH",
                "expected_result": "the file is on the node's disk",
                "success_conditions": ["fs.file_exists", "fs.content_matches"],
                "requires_authorization": True,
            }
        ],
    }


async def test_story_what_is_verified_on_the_node_is_verified_there(
    world: Conformance, kit: NodeKit, tmp_path: Path
) -> None:
    """Criterion 1, the first way. The file is written on the **node's** root and not on the
    Core's: a verifier on the Core would have looked at the wrong disk and said no. The order
    carries the plan's conditions, the node's verdict closes the step, and the trail says where
    the verdict was taken."""
    needs(kit, "what_is_verified_on_the_node_is_verified_there")
    root = tmp_path / "node-files"
    root.mkdir()
    node = await kit.node(world, fs_root=root)
    task_id, _, order = await taken(world, kit, write_plan(), node=node)

    delivered = await node.deliver(await node.run(order))

    assert order["success_conditions"] == ["fs.file_exists", "fs.content_matches"]
    assert delivered.status == 200 and delivered.body["step"] == "COMPLETED"
    assert (root / "ELA" / "prova.md").read_text(encoding="utf-8") == WRITTEN
    assert not (world.ela.settings.filesystem.root / "ELA" / "prova.md").exists()
    verified = [e for e in await audit(world, task_id) if e.event_type is E.EXECUTION_VERIFIED]
    assert verified[-1].payload["passed"] is True
    assert verified[-1].payload["verified_on"] == node.device_id


async def test_story_a_node_that_lies_is_not_saved_by_the_core_s_disk(
    world: Conformance, kit: NodeKit, tmp_path: Path
) -> None:
    """Criterion 1, the other way: the false positive of ADR 0038 §14. The node's ``fs.write``
    answers ``SUCCEEDED`` and writes nothing, while the Core's root holds a file with the same path
    and the same bytes — the Core's verifier would have said yes. The node's verifier looks at the
    node's disk, and the step fails. And the question was asked although the Core's disk would have
    refused it: for a step on a node the Core does not look at its own disk."""
    needs(kit, "what_is_verified_on_the_node_is_verified_there")
    core = world.ela.settings.filesystem.root / "ELA"
    (core / "prova.md").write_text(WRITTEN, encoding="utf-8")
    root = tmp_path / "node-files"
    root.mkdir()
    node = await kit.node(world, fs_root=root, liar=True)
    task_id, _, order = await taken(world, kit, write_plan(), node=node)

    delivered = await node.deliver(await node.run(order))

    assert delivered.status == 200 and delivered.body["step"] == "FAILED"
    assert not (root / "ELA").exists()
    detail = (await world.client.get(f"/tasks/{task_id}")).json()
    assert detail["state"] == "FAILED"
    verified = [e for e in await audit(world, task_id) if e.event_type is E.EXECUTION_VERIFIED]
    assert verified[-1].payload["passed"] is False
    assert verified[-1].payload["verified_on"] == node.device_id


async def test_story_a_node_that_brings_no_verdict_is_not_believed(
    world: Conformance, kit: NodeKit, tmp_path: Path
) -> None:
    """Form B's defence at a new boundary, recited by a node of the contract: the effect is real
    on the node's root, the envelope comes back without the verdict the order asked for, and the
    Core does not verify it on its own disk to make up for it — the step fails
    ``verification.failed`` with ``verification.missing``."""
    needs(kit, "what_is_verified_on_the_node_is_verified_there")
    root = tmp_path / "node-files"
    root.mkdir()
    node = await kit.node(world, fs_root=root)
    task_id, _, order = await taken(world, kit, write_plan(), node=node)
    envelope = {key: value for key, value in (await node.run(order)).items() if key != "verdict"}

    delivered = await node.deliver(envelope)

    assert delivered.status == 200 and delivered.body["step"] == "FAILED"
    verified = [e for e in await audit(world, task_id) if e.event_type is E.EXECUTION_VERIFIED]
    error = verified[-1].error
    assert error is not None and error.code == "verification.failed"
    assert [f["code"] for f in error.details["failures"]] == ["verification.missing"]  # type: ignore[index, union-attr]


# ----------------------------------------------------------------------------------------
# 15. What the browser reads on the node is verified there (M13.11, ADR 0075)
# ----------------------------------------------------------------------------------------


def read_plan() -> dict[str, Any]:
    """A plan of one ``browser.read`` step of the declared site: ``LOW``, never asked."""
    return {
        "goal": "leggere una pagina da un'altra macchina",
        "steps": [
            {
                "id": "7d1e5a42-3c6b-4e8f-a1d2-9b0c8e7f6a15",
                "goal": "read",
                "required_capabilities": ["browser.read"],
                "arguments": {"site": SITE, "path": "/", "purpose": "la storia 15 del contratto"},
                "risk": "LOW",
                "expected_result": "the text of the page",
                "success_conditions": ["browser.text_matches"],
                "requires_authorization": False,
            }
        ],
    }


async def test_story_what_the_browser_reads_on_the_node_is_verified_there(
    browsing: Conformance, kit: NodeKit
) -> None:
    """S1 of M13.11, the first way. The order of a read carries the declared site — the node
    reads no ``ELA_BROWSER_SITES`` (answer 273) —, the node's browser reads the page, the verdict
    of the node's verifier travels in the envelope and closes the step, and the trail says where
    it was taken."""
    needs(kit, "what_the_browser_reads_on_the_node_is_verified_there")
    node = await kit.node(browsing, page=FakePage(texts={None: CORE_PAGE_TEXT}))
    task_id, _, order = await taken(browsing, kit, read_plan(), node=node)

    delivered = await node.deliver(await node.run(order))

    assert order["sites"] == [SITE]
    assert order["success_conditions"] == ["browser.text_matches"]
    assert delivered.status == 200 and delivered.body["step"] == "COMPLETED"
    verified = [e for e in await audit(browsing, task_id) if e.event_type is E.EXECUTION_VERIFIED]
    assert verified[-1].payload["passed"] is True
    assert verified[-1].payload["verified_on"] == node.device_id


async def test_story_a_page_that_changed_on_the_node_is_not_saved_by_the_core_s_page(
    browsing: Conformance, kit: NodeKit
) -> None:
    """S1 of M13.11, the other way: the node's page shows, at the verifier's look, another text
    than the one the tool read, while the Core's own browser shows the text the result carries —
    a verifier on the Core would have said yes. The node's verifier looks at the node's page, and
    the step fails."""
    needs(kit, "what_the_browser_reads_on_the_node_is_verified_there")
    node = await kit.node(
        browsing,
        page=FakePage(texts={None: CORE_PAGE_TEXT}, changes_to={None: "un altro testo"}),
    )
    task_id, _, order = await taken(browsing, kit, read_plan(), node=node)

    delivered = await node.deliver(await node.run(order))

    assert delivered.status == 200 and delivered.body["step"] == "FAILED"
    verified = [e for e in await audit(browsing, task_id) if e.event_type is E.EXECUTION_VERIFIED]
    assert verified[-1].payload["passed"] is False
    assert verified[-1].payload["verified_on"] == node.device_id


# ----------------------------------------------------------------------------------------
# 16. The stop of a task reaches the node before the point (M13.11, ADR 0080)
# ----------------------------------------------------------------------------------------


async def test_story_the_stop_reaches_the_node_before_the_point(
    browsing: Conformance, kit: NodeKit
) -> None:
    """The layer of the stop of M13.11. The task is stopped after the node took the read and before
    the tool reached its point: the tool asks, the Core says the task has ended — read from the
    audit —, and the tool does not pass. The envelope says so with its form alone, and the Core
    writes a stop that did not act. The other half is the fifteenth story: asked and not stopped,
    the read runs."""
    needs(kit, "the_stop_reaches_the_node_before_the_point")
    node = await kit.node(browsing, page=FakePage(texts={None: CORE_PAGE_TEXT}))
    task_id, _, order = await taken(browsing, kit, read_plan(), node=node)
    cancelled = await browsing.client.post(
        f"/tasks/{task_id}/cancel", json={"reason": "la storia 16 del contratto"}
    )
    assert cancelled.status_code == 200, cancelled.json()

    envelope = await node.run(order)
    delivered = await node.deliver(envelope)

    # ***Widened openly on 2026-12-23*** (354): the form alone, or with the two numbers of the
    # questions beside it. The node of the suite, written from the protocol, says none — a node
    # with the code of before —, and the Core takes both.
    said = dict(envelope)
    assert set(said.pop("output", {})) in (set(), NODE_NUMBERS)
    assert said == {"form": "stopped"}
    assert delivered.status == 200, delivered.body
    results = await browsing.ela.results.for_step(
        TaskId(UUID(task_id)), StepId(UUID(read_plan()["steps"][0]["id"]))
    )
    # The record of the claim, and the outcome the Core minted from the envelope.
    (result,) = [one for one in results if one.status is not ExecutionStatus.STARTED]
    assert result.status is ExecutionStatus.CANCELLED
    assert result.error is not None and result.error.code == "execution.stopped"
    assert result.metadata["point"] == "not_reached"


# ----------------------------------------------------------------------------------------
# 17–23. The page held on a node between two steps (M13.11, S4; ADR 0082)
# ----------------------------------------------------------------------------------------


def chain_plan() -> dict[str, Any]:
    """Two reads of the declared site: the first leaves its page, the second continues on it."""
    first = read_plan()["steps"][0]
    second = {
        **first,
        "id": "7d1e5a42-3c6b-4e8f-a1d2-9b0c8e7f6a16",
        "goal": "read again, on the same page",
        "arguments": {"site": SITE, "continues": True, "purpose": "la catena del contratto"},
        "dependencies": [first["id"]],
    }
    return {
        "goal": "leggere due volte la stessa pagina da un'altra macchina",
        "steps": [first, second],
    }


async def first_held(world: Conformance, kit: NodeKit) -> tuple[str, NodeDriver, Any, Any]:
    """The first step of the chain run on the node, its page held, and the Core's answer."""
    node = await kit.node(world, page=FakePage(texts={None: CORE_PAGE_TEXT}))
    task_id, _, order = await taken(world, kit, chain_plan(), node=node)
    envelope = await node.run(order)
    delivered = await node.deliver(envelope)
    return task_id, node, order, (envelope, delivered)


async def test_story_a_page_held_on_the_node_is_continued_on_there(
    browsing: Conformance, kit: NodeKit
) -> None:
    """S4.1 and S4.11: the order says the step leaves its page; the envelope says where it held it;
    the Core holds it and names its end as a duration; the step that continues goes to the same
    node with the place; **while it is alive, the renewal of the old tenure says held** — the
    closing does not race the take —; it reads the same page; once delivered, the old tenure is
    over."""
    needs(kit, "a_page_held_on_the_node_is_continued_on_there")
    task_id, node, order, (envelope, first) = await first_held(browsing, kit)

    assert order.get("leaves") is True
    assert first.status == 200 and first.body["held"] is True, first.body
    assert first.body["ends_in"] > 0 and first.body["seconds"] > 0
    assert (await browsing.walk(task_id)).body["outcome"] == "assigned"
    asked = await node.ask()
    assert asked.status == 200 and asked.body["place"] == envelope["held"]
    racing = await node.renew(str(order["assignment_id"]))
    second = await node.deliver(await node.run(asked.body))
    over = await node.renew(str(order["assignment_id"]))

    assert racing.status == 200 and racing.body["held"] is True, racing.body
    assert second.status == 200 and second.body["step"] == "COMPLETED", second.body
    assert over.status == 200 and over.body["held"] is False


async def test_story_the_node_lies_about_a_page_held(browsing: Conformance, kit: NodeKit) -> None:
    """S4.9: «held» on an order that left nothing is no refusal — the result is taken as any
    other, and the answer says nothing held: a node that lies keeps a page the Core does not."""
    needs(kit, "the_node_lies_about_a_page_held")
    node = await kit.node(browsing, page=FakePage(texts={None: CORE_PAGE_TEXT}))
    _, _, order = await taken(browsing, kit, read_plan(), node=node)

    delivered = await node.deliver({**(await node.run(order)), "held": f"{SITE}/"})

    assert delivered.status == 200 and delivered.body["step"] == "COMPLETED"
    assert "held" not in delivered.body


async def test_story_the_node_restarts_between_two_steps(
    browsing: Conformance, kit: NodeKit
) -> None:
    """S4.10 and S4.3: the announcement of a node that started again makes the Core forget the page
    held there; the step that continues fails with its code at the next run, before any question —
    not a wait for ever."""
    needs(kit, "the_node_restarts_between_two_steps")
    task_id, node, _, _ = await first_held(browsing, kit)

    # A new process: it reads who it is, then says what it is — ``coming_up``, the two acts.
    await node.restart()
    announced = await node.announce()
    walked = await browsing.walk(task_id)

    assert announced.status == 200, announced.body
    assert walked.body["outcome"] == "failed", walked.body
    assert "browser.no_page_to_continue" in str(walked.body.get("reason")), walked.body


async def test_story_a_delivery_after_the_task_ended_holds_no_page(
    browsing: Conformance, kit: NodeKit
) -> None:
    """296: a delivery in a task that ended is taken (ADR 0054 §9), and leaves nothing held."""
    needs(kit, "a_delivery_after_the_task_ended_holds_no_page")
    node = await kit.node(browsing, page=FakePage(texts={None: CORE_PAGE_TEXT}))
    task_id, _, order = await taken(browsing, kit, chain_plan(), node=node)
    envelope = await node.run(order)
    cancelled = await browsing.client.post(
        f"/tasks/{task_id}/cancel", json={"reason": "la storia della catena"}
    )
    assert cancelled.status_code == 200, cancelled.json()

    delivered = await node.deliver(envelope)

    assert envelope.get("held") is not None
    assert delivered.status == 200 and "held" not in delivered.body


async def test_story_the_core_restarts_with_a_page_held(
    browsing: Conformance, kit: NodeKit
) -> None:
    """S4.2: a Core that starts again has forgotten the page — in memory, and nowhere else —, and
    the next renewal of the tenure says no: the node closes it."""
    needs(kit, "the_core_restarts_with_a_page_held")
    _, node, order, _ = await first_held(browsing, kit)

    await browsing.reborn()
    await node.restart()
    renewed = await node.renew(str(order["assignment_id"]))

    assert renewed.status == 200 and renewed.body["held"] is False


async def test_story_a_page_held_past_its_end_is_let_go(
    browsing: Conformance, kit: NodeKit
) -> None:
    """S4.8 on the Core's side: with no question, the end is the first acceptance plus the cap —
    and past it, the renewal says no; the Core named it, and the node keeps to it."""
    from ela.executive import MAX_APPROVAL_TTL

    needs(kit, "a_page_held_past_its_end_is_let_go")
    _, node, order, (_, first) = await first_held(browsing, kit)
    assert first.body["ends_in"] <= MAX_APPROVAL_TTL.total_seconds()

    browsing.clock.advance(MAX_APPROVAL_TTL + timedelta(seconds=1))
    renewed = await node.renew(str(order["assignment_id"]))

    assert renewed.status == 200 and renewed.body["held"] is False


async def test_story_the_stop_of_ela_says_to_close_the_pages_held(
    browsing: Conformance, kit: NodeKit
) -> None:
    """294: the ``204`` of a Core that stops carries the sign; a ``204`` of no work does not."""
    needs(kit, "the_stop_of_ela_says_to_close_the_pages_held")
    _, node, _, _ = await first_held(browsing, kit)

    quiet = await node.ask()
    browsing.app.state.stopping.set()
    stopping = await node.ask()

    assert quiet.status == 204 and quiet.stopping is False
    assert stopping.status == 204 and stopping.stopping is True
