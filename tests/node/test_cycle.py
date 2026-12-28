"""The seven answers of dec. D, and what a node does about each (M12.3; ADR 0039 §7).

The table in the ADR is the specification and this file is it, answer by answer. Two properties run
through all of them. **A node decides nothing**: every branch here is a reaction to something the
Core said, and the one thing a node is allowed to hold on to is an envelope it has not managed to
deliver (M12.1 D7). And **a node never decides the time**: it reads the deadline the order carries,
asks for more before it passes, and at the cap stops asking instead of taking what it was refused.
"""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from ela.composition import build_node
from ela.composition.node import ACL_SINCE
from ela.domain import CapabilityId
from ela.node import (
    CoreUnreachable,
    NodeError,
    NodeRevoked,
    Reply,
    TwinNode,
    declaration,
    envelope_of,
    forever,
)
from ela.ports import WireCode
from ela.testing.fakes import FakeClock, FakeSpeech
from ela.tools import ToolRegistry
from ela.tools.settings import VoiceSettings
from tests.node.support import (
    CORE,
    SlowEcho,
    config,
    costly,
    dropped,
    node_of,
    ok,
    order,
    refused,
    replies,
    slowly,
    status,
    world,
)
from tests.tools.support import allowed

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
SOON = NOW + timedelta(seconds=120)


def decision() -> dict[str, Any]:
    return allowed(CapabilityId("core.echo")).model_dump(mode="json")


# ----------------------------------------------------------------------------------------
# Coming up: read the revision, announce against it, say you are here
# ----------------------------------------------------------------------------------------


async def test_a_node_that_came_back_reads_the_revision_it_must_announce_against(
    tmp_path: Path,
) -> None:
    """Dec. L: the file has two fields, so the revision is asked for — and the answer carries it
    where the announcement already looks, in the ``ETag``."""
    script = replies(ok({}, ETag='"7"'), ok({}, ETag='"8"'))
    node, _ = node_of(world(tmp_path), script)

    await node.refresh()
    assert node.revision == 7

    await node.announce()
    assert node.revision == 8
    assert script.seen == [("GET", "/nodes/me"), ("PUT", "/nodes/me")]
    # The round trip, which is the only property the node actually depends on: what came out of
    # the read goes back in as the condition of the write. Without this the node could read 7 and
    # announce against anything at all.
    assert script.sent[-1] == '"7"'


async def test_a_412_is_read_again_once_and_the_second_one_is_a_twin(tmp_path: Path) -> None:
    """Dec. D and ADR 0035 §5, in one test because the two halves are one decision.

    Once is a revision that moved while this node was not looking. Twice, straight after reading
    it, is somebody else writing — and a node that announced harder instead would take from
    ADR 0035 §5 its only proof: two processes chasing each other for ever, neither telling anyone.
    """
    twice = replies(
        status(412), ok({}, ETag='"4"'), status(412), status(412), ok({}, ETag='"9"'), status(412)
    )
    node, _ = node_of(world(tmp_path), twice)

    with pytest.raises(TwinNode, match="second process"):
        await node.announce()

    assert [method for method, _ in twice.seen] == ["PUT", "GET", "PUT"]


async def test_a_412_that_the_reread_repairs_is_not_a_twin(tmp_path: Path) -> None:
    script = replies(status(412), ok({}, ETag='"4"'), ok({}, ETag='"5"'))
    node, _ = node_of(world(tmp_path), script)

    await node.announce()

    assert node.revision == 5


@pytest.mark.parametrize("act", ["refresh", "announce", "report"])
async def test_a_401_stops_the_node_wherever_it_arrives(tmp_path: Path, act: str) -> None:
    """M12.1 D13: a revoked node has nothing to retry, and one that kept asking would write a
    ``DEVICE_REJECTED`` on every cycle — an audit log filled by a process nobody told to stop."""
    node, _ = node_of(world(tmp_path), replies(status(401), status(401)))

    with pytest.raises(NodeRevoked, match="revoked"):
        await getattr(node, act)()


# ----------------------------------------------------------------------------------------
# One turn of the work
# ----------------------------------------------------------------------------------------


async def test_no_work_is_the_normal_answer_and_the_node_simply_asks_again(
    tmp_path: Path,
) -> None:
    """A clean shutdown answers ``204`` at once instead of holding the request, and it is the
    **same** ``204``: the node does not have to tell the two apart."""
    node, _ = node_of(world(tmp_path), replies(status(204)))

    assert await node.turn() is False
    assert node.held is None


async def test_a_401_on_the_ask_stops_the_node(tmp_path: Path) -> None:
    node, _ = node_of(world(tmp_path), replies(status(401)))

    with pytest.raises(NodeRevoked):
        await node.turn()


async def test_work_is_run_here_and_the_envelope_goes_back(tmp_path: Path) -> None:
    given = order(expires_at=SOON, decision=decision())
    script = replies(status(200, given), ok({"state": "DELIVERED", "step": "COMPLETED"}))
    node, _ = node_of(world(tmp_path), script)

    assert await node.turn() is True

    assert node.held is None
    assert script.seen == [("POST", "/nodes/work"), ("POST", "/nodes/work/result")]


# ----------------------------------------------------------------------------------------
# The envelope: kept on a "not now", let go on a decision (D7)
# ----------------------------------------------------------------------------------------


async def test_the_envelope_is_kept_when_the_core_says_not_now(tmp_path: Path) -> None:
    """``409 already_running``: the Core is busy with that task and wrote nothing. This is the
    case D7 exists for, and the node comes back with the same envelope."""
    given = order(expires_at=SOON, decision=decision())
    script = replies(
        status(200, given),
        refused(WireCode.ALREADY_RUNNING),
        ok({"state": "DELIVERED", "step": "COMPLETED"}),
    )
    node, _ = node_of(world(tmp_path), script)

    await node.turn()
    assert node.held is not None

    assert await node.turn() is True
    assert node.held is None
    assert [path for _, path in script.seen].count("/nodes/work/result") == 2


@pytest.mark.parametrize(
    "error",
    [
        WireCode.DELIVERY_CONFLICT,
        WireCode.NOT_ASSIGNED,
        WireCode.ASSIGNMENT_EXPIRED,
        WireCode.ASSIGNMENT_VOID,
    ],
    ids=str,
)
async def test_the_envelope_is_let_go_when_the_core_has_already_decided(
    tmp_path: Path, error: WireCode
) -> None:
    """Holding it would be holding the user's content for no reason: the Core is not going to
    change its mind, and the two ``409`` are told apart by ``error.code`` and never by the status.

    Every decision a delivery can be refused with, and not a sample of them: until M12.4 this list
    had ``(410, "too_late")`` standing for the two ``410`` of ADR 0038 §12 — ``assignment.expired``
    and ``assignment.void`` — and it was neither.
    """
    given = order(expires_at=SOON, decision=decision())
    node, _ = node_of(world(tmp_path), replies(status(200, given), refused(error)))

    await node.turn()

    assert node.held is None


async def test_a_401_on_the_delivery_stops_the_node(tmp_path: Path) -> None:
    given = order(expires_at=SOON, decision=decision())
    node, _ = node_of(world(tmp_path), replies(status(200, given), status(401)))

    with pytest.raises(NodeRevoked):
        await node.turn()


# ----------------------------------------------------------------------------------------
# The time: asked for, never taken
# ----------------------------------------------------------------------------------------


async def test_more_time_is_asked_for_before_the_deadline_and_read_back_from_the_answer(
    tmp_path: Path,
) -> None:
    """M12.2 dec. K. The clock is stopped on the deadline, so the wait is zero and the renewal is
    the only way forward — which is what makes this a test of the asking and not of the waiting."""
    given = order(expires_at=NOW, decision=decision())
    script = replies(
        status(200, given),
        ok({}),  # "sono qui, e sto lavorando": the beat that keeps it available while it works
        ok({"assignment_id": given["assignment_id"], "expires_at": SOON.isoformat()}),
        ok({"state": "DELIVERED", "step": "COMPLETED"}),
    )
    node, _ = node_of(slowly(world(tmp_path, clock=FakeClock(NOW)), script), script)

    await node.turn()

    assert [path for _, path in script.seen] == [
        "/nodes/work",
        "/nodes/heartbeat",
        "/nodes/work/renew",
        "/nodes/work/result",
    ]
    assert node.held is None


async def test_at_the_cap_the_node_stops_asking_instead_of_taking_the_time(
    tmp_path: Path,
) -> None:
    """``409`` on a renewal is the ceiling (ADR 0038 §13). A node that kept asking would be
    arguing with the one thing that is allowed to decide when its work is over."""
    given = order(expires_at=NOW, decision=decision())
    script = replies(
        status(200, given),
        ok({}),  # the beat that goes with every renewal
        refused(WireCode.ASSIGNMENT_AT_CAP),
        ok({"state": "DELIVERED", "step": "COMPLETED"}),
    )
    node, _ = node_of(slowly(world(tmp_path, clock=FakeClock(NOW)), script), script)

    await node.turn()

    assert [path for _, path in script.seen].count("/nodes/work/renew") == 1


# ----------------------------------------------------------------------------------------
# The three forms of an envelope (ADR 0038 §4)
# ----------------------------------------------------------------------------------------


async def test_a_tool_that_answers_becomes_a_result(tmp_path: Path) -> None:
    built = world(tmp_path)

    envelope = await envelope_of(built, order(expires_at=SOON, decision=decision()))

    assert envelope["form"] == "result"
    assert envelope["output"]["message"] == "ciao"
    assert "ran_at" in envelope["node"]


async def test_a_decision_this_node_will_not_act_on_becomes_a_refusal(tmp_path: Path) -> None:
    """``check_decision`` runs against **this** node's clock, which is why that clock is a declared
    parameter: an expired decision is a refusal and not an exception."""
    stale = allowed(CapabilityId("core.echo"), expires_at=NOW - timedelta(hours=1))
    built = world(tmp_path, clock=FakeClock(NOW))

    envelope = await envelope_of(
        built, order(expires_at=SOON, decision=stale.model_dump(mode="json"))
    )

    assert envelope == {"form": "refused"}


async def test_an_order_for_a_capability_this_node_does_not_have_is_not_executed(
    tmp_path: Path,
) -> None:
    """Criterion 7, and §57 in the same line.

    Only the type's **name** travels, never the message, because a message can carry the user's
    content off the machine. The order here is for ``workspace.write_note`` — one of the four that
    do not travel (M12.1 D15) — and the point is what does *not* happen: the node does not build a
    tool, does not touch a workspace it has none of, and does not stop its cycle. In production the
    hard filter removes this node before the question is asked; this is the tool refusing to trust
    a caller that is now on another machine (§28).
    """
    built = world(tmp_path)

    envelope = await envelope_of(
        built,
        order(
            capability="workspace.write_note",
            expires_at=SOON,
            decision=decision(),
            arguments={"path": "segreto.md", "content": "niente"},
        ),
    )

    assert envelope["form"] == "exception"
    assert envelope["exception"] == "ToolNotFound"
    assert "segreto" not in str(envelope)
    assert not list(tmp_path.rglob("segreto.md"))


# ----------------------------------------------------------------------------------------
# Nobody at the address
# ----------------------------------------------------------------------------------------


async def test_a_dropped_connection_is_waited_out_and_the_count_resets_on_an_answer(
    tmp_path: Path,
) -> None:
    """A Core that is not there yet is not a reason to stop, and not a reason to re-enrol.

    Five drops against a ceiling of three, and the node survives them all — because they never
    come three **in a row**. A node that counted cumulatively instead would give up on a Core that
    is answering, which is the opposite of what the ceiling is for: a node that forgot it was ever
    away is the point.
    """
    script = replies(
        dropped(),  # the coming-up itself: the Core is not listening yet
        dropped(),
        ok({}, ETag='"1"'),  # it answers: read the revision, announce, say I am here
        ok({}, ETag='"2"'),
        ok({}),  # answered: the count goes back to zero
        status(204),
        dropped(),
        dropped(),
        ok({}),  # answered again
        status(204),
        dropped(),
        ok({}),
        status(204),
        ok({}),  # the pass that is cut short: it says "I am here" before it asks
    )
    node, _ = node_of(world(tmp_path), script)

    with pytest.raises(TimeoutError):
        await _turns(node, 3, ceiling=3)

    assert len([one for one in script.seen if one == ("POST", "/nodes/work")]) == 3


async def _turns(node: Any, many: int, *, ceiling: int = 10, sleeper: Any = None) -> None:
    """``many`` passes of the loop and then out: ``forever`` has no other way to end."""
    turns = 0
    original = node.turn

    async def counted() -> bool:
        nonlocal turns
        turns += 1
        if turns > many:
            raise TimeoutError
        return await original()

    node.turn = counted
    if sleeper is None:
        await forever(node, wait=0, ceiling=ceiling)
        return
    with patch_sleep(sleeper):
        await forever(node, wait=0.5, ceiling=ceiling)


@contextmanager
def patch_sleep(sleeper: Any) -> Any:
    """Replace the cycle's wait, so a test can read *how long* instead of waiting it out."""
    import ela.node.runner as module

    was = module.asyncio.sleep
    module.asyncio.sleep = sleeper  # type: ignore[assignment]
    try:
        yield
    finally:
        module.asyncio.sleep = was  # type: ignore[assignment]


async def test_a_ceiling_stops_a_node_whose_core_is_never_coming_back(tmp_path: Path) -> None:
    """A ceiling and not an infinite wait (ADR 0023 §3's argument about TTLs): a process that
    never gives up on a Core that is never coming back is a process nobody notices is useless."""
    node, _ = node_of(world(tmp_path), replies(dropped(), dropped(), dropped()))

    with pytest.raises(CoreUnreachable, match="3 tries"):
        await forever(node, wait=0, ceiling=3)


# ----------------------------------------------------------------------------------------
# What the node says about itself
# ----------------------------------------------------------------------------------------


async def test_what_a_node_declares_comes_from_the_objects_it_actually_built(
    tmp_path: Path,
) -> None:
    """Dec. F: a declaration written by hand is a promise. And ``capabilities`` is empty on
    purpose — M12.1 D9 keeps ``MISSING_TRAIT`` out of production until some path can produce it.

    ``MACOS`` because the world names Darwin, not because a literal says so: until M12.4 it did."""
    built = world(tmp_path, node_name="il-mac")

    said = await declaration(built)

    assert said["name"] == "il-mac"
    assert said["os"] == "MACOS"
    assert said["capabilities"] == []
    assert said["performance"] == "UNKNOWN"
    assert set(said["available_tools"]) == {
        "core-echo",
        "model-complete",
        "voice-speak",
        "voice-speak-online",
    }


async def test_a_node_with_a_root_declares_the_filesystem_and_one_without_does_not(
    tmp_path: Path,
) -> None:
    """M13.3, form A: a node that has a root builds ``fs.read`` and ``fs.write`` and declares them;
    one without builds neither, so it has nothing to declare — the Core filters by name and never
    places a file on a machine that has no root for it."""
    (tmp_path / "files").mkdir()
    rooted = world(tmp_path / "a", fs_root=tmp_path / "files")
    bare = world(tmp_path / "b")

    assert {"fs-read", "fs-write"} <= set((await declaration(rooted))["available_tools"])
    assert not {"fs-read", "fs-write"} & set((await declaration(bare))["available_tools"])


async def test_a_voice_this_machine_cannot_use_is_built_but_not_declared(tmp_path: Path) -> None:
    """M12.4 dec. F. Until M12.4 a node declared every tool it had built, so a machine with no
    ``say`` and no player promised both voices: the orchestrator filters by name, and a step could
    be placed there only for the machine to refuse it. The tools are still built — an order that
    reaches one answers as it always did — and what changes is what the node promises."""
    built = build_node(
        config(tmp_path),
        clock=FakeClock(),
        speech=FakeSpeech(there=False),
        speech_online=FakeSpeech(there=False),
        system="Darwin",
    )

    said = await declaration(built)

    assert said["available_tools"] == ["core-echo", "model-complete"]
    assert len(built.tools.tools()) == 4


@pytest.mark.parametrize(
    ("system", "local", "declared"),
    [
        ("Windows", FakeSpeech(), ["core-echo", "model-complete", "voice-speak"]),
        ("Linux", None, ["core-echo", "model-complete"]),
    ],
    ids=["Windows", "Linux"],
)
async def test_a_node_declares_what_the_named_system_can_use_on_every_runner(
    tmp_path: Path, system: str, local: FakeSpeech | None, declared: list[str]
) -> None:
    """M12.4 criterion 14, the table of dec. F. Windows with its local voice available: three
    tools, because it has no player for the online voice (dec. E) — its local voice is a fake that
    answers yes, since ``powershell.exe`` is not on the runner. Linux: two, with nothing faked — no
    voice and no player.

    **Without the online seam**, and that is the test: the player of a named system that is not
    Darwin is nobody on every runner. Until M12.4 it read ``/usr/bin/afplay``, which this Mac has
    and the Ubuntu job has not, so the same world declared a tool more here than there.
    """
    built = build_node(
        config(tmp_path),
        clock=FakeClock(),
        speech=local,
        system=system,
        python_version=ACL_SINCE,
    )

    said = await declaration(built)

    assert said["available_tools"] == declared
    assert len(built.tools.tools()) == 4


async def test_a_local_voice_that_says_no_is_not_declared_while_the_online_one_is(
    tmp_path: Path,
) -> None:
    """M12.4 criterion 14: each voice answers for itself."""
    built = build_node(
        config(tmp_path),
        clock=FakeClock(),
        speech=FakeSpeech(there=False),
        speech_online=FakeSpeech(),
        system="Darwin",
    )

    said = await declaration(built)

    assert said["available_tools"] == ["core-echo", "model-complete", "voice-speak-online"]


async def test_a_voice_the_user_switched_off_is_still_declared(tmp_path: Path) -> None:
    """A switch of the user is not a fact of the machine, so it does not change what is declared.

    ``available()`` answers for the machine; ``ELA_VOICE_ENABLED=false`` is a choice. Declared, the
    tool arrives and refuses with ``voice.disabled`` — an actionable diagnosis that names the switch
    (ADR 0033 §9). Not declared, the step would get "no eligible node", which hides the switch
    behind what reads like a machine that is missing."""
    off = config(tmp_path).model_copy(update={"voice": VoiceSettings(voice_enabled=False)})
    built = build_node(
        off, clock=FakeClock(), speech=FakeSpeech(), speech_online=FakeSpeech(), system="Darwin"
    )

    said = await declaration(built)

    assert set(said["available_tools"]) == {
        "core-echo",
        "model-complete",
        "voice-speak",
        "voice-speak-online",
    }


async def test_an_envelope_carries_what_a_failure_cost_when_there_was_a_cost(
    tmp_path: Path,
) -> None:
    """``error`` and ``usage`` are in the envelope only when the tool produced them (ADR 0038 §4).

    A provider call that failed after spending tokens produces both, and the Core needs both: it
    has a bill to record for something that did not work, and it never sees the call itself.
    """
    envelope = await envelope_of(
        costly(world(tmp_path)), order(expires_at=SOON, decision=decision())
    )

    assert envelope["form"] == "result"
    assert envelope["error"]["code"] == "provider.overloaded"
    assert envelope["usage"]["input_tokens"] == 11


async def test_a_working_tool_sends_neither_an_error_nor_a_bill(tmp_path: Path) -> None:
    """The other arm, and it is worth a line: an envelope with an empty ``error`` key would make
    the Core record a failure that never happened."""
    envelope = await envelope_of(world(tmp_path), order(expires_at=SOON, decision=decision()))

    assert "error" not in envelope
    assert "usage" not in envelope


async def test_an_answer_without_an_etag_leaves_the_revision_where_it_was(tmp_path: Path) -> None:
    """Neither read nor announcement invents a number when the Core did not send one.

    A node that defaulted to zero here would announce against a revision nobody gave it, which is
    the ``412``-for-ever this whole decision exists to avoid (dec. L).
    """
    node, _ = node_of(world(tmp_path), replies(ok({}, ETag='"7"'), ok({}), ok({})))

    await node.refresh()
    assert node.revision == 7  # it was told 7, so 7 is what a later silence must leave behind

    await node.announce()
    await node.refresh()

    assert node.revision == 7


def test_an_answer_that_is_not_a_refusal_has_no_error_code() -> None:
    """``Reply.code`` is how the node tells the two ``409`` apart, so it has to be silent — and
    not guess — on every answer that carries no error at all."""
    assert Reply(200, {}).code is None
    assert Reply(200, {"error": "una stringa"}).code is None
    assert Reply(409, {"error": {"message": "senza codice"}}).code is None
    running = WireCode.ALREADY_RUNNING
    assert Reply(409, {"error": {"code": running.value}}).code == running


def test_a_refusal_no_core_sends_cannot_be_scripted() -> None:
    """M12.4. These tests once scripted ``renewal.capped`` and ``too_late``, and ``test_run.py``
    ``code_reused``: three codes no Core has ever sent, and the node — which branches on the status
    — passed on all three. A script now takes a member of the wire's vocabulary and the status the
    API's own table gives it, so an invented code raises at the line that invents it, and a real one
    cannot arrive with a status the Core never pairs it with."""
    with pytest.raises(ValueError, match="too_late"):
        refused("too_late")  # type: ignore[arg-type]

    answered = refused(WireCode.NOT_ASSIGNED)(httpx.Request("POST", f"{CORE}/nodes/work/result"))

    assert answered.status_code == 404
    assert answered.json() == {"error": {"code": "not_assigned", "message": "not_assigned"}}


async def test_the_node_says_it_is_here_on_every_pass_and_not_only_at_start_up(
    tmp_path: Path,
) -> None:
    """Found by hand, with two real processes, on 2026-09-12 — and then written down here.

    A node is available only while the Core has heard from it inside the heartbeat TTL
    (ADR 0016 §3). The first version of this cycle reported once, at start-up, and then asked for
    work for ever: a minute later the registry called it UNAVAILABLE, the orchestrator picked it
    and immediately refused it — ``is no longer eligible: UNAVAILABLE`` — and the step went
    nowhere. The process was up, the connection was fine, and nothing anywhere said so.

    The conformance suite could not catch it: its stories report once and act at once, on a clock
    that does not move by itself. This is the test that would have.
    """
    script = replies(
        ok({}, ETag='"1"'),  # the coming-up: read the revision, announce against it
        ok({}, ETag='"2"'),
        ok({}),
        status(204),
        ok({}),
        status(204),
        ok({}),
        status(204),
        ok({}),
    )
    node, _ = node_of(world(tmp_path), script)

    with pytest.raises(TimeoutError):
        await _turns(node, 3)

    # The interleaving is the claim, not the count: a beat **before** each ask. A node that sent
    # them all at start-up would satisfy a count and still go stale an hour later.
    assert [path for _, path in script.seen] == [
        "/nodes/me",
        "/nodes/me",
        "/nodes/heartbeat",
        "/nodes/work",
        "/nodes/heartbeat",
        "/nodes/work",
        "/nodes/heartbeat",
        "/nodes/work",
        "/nodes/heartbeat",
    ]


async def test_an_announcement_without_a_condition_is_the_node_s_own_defect(
    tmp_path: Path,
) -> None:
    """``428``, dec. D's fifth row. The Core refuses an unconditional announcement, and a node
    that walked on from here would enter the work loop believing it had announced.

    Unreachable through the client, which always sends an ``If-Match`` — which is exactly why the
    branch is worth having and worth naming: it is the shape of a future bug, not of today's.
    """
    node, _ = node_of(world(tmp_path), replies(status(428)))

    with pytest.raises(NodeError, match="defect in the node"):
        await node.announce()


async def test_a_revocation_arriving_on_a_renewal_stops_the_node(tmp_path: Path) -> None:
    """A ``401`` is a revocation wherever it lands (M12.1 D13), and the renewal is a place it can
    land: the user revokes the node while its tool is running. The first version read every
    non-``200`` here as "the cap", so a revoked node finished the work and only noticed at the
    delivery."""
    given = order(expires_at=NOW, decision=decision())
    script = replies(status(200, given), ok({}), status(401))
    node, _ = node_of(slowly(world(tmp_path, clock=FakeClock(NOW)), script), script)

    with pytest.raises(NodeRevoked):
        await node.turn()


async def test_an_answer_the_core_did_not_decide_keeps_the_envelope(tmp_path: Path) -> None:
    """D7 is about whether the Core **decided**, not about which status it is.

    The first version let the envelope go on everything that was not ``409 already_running``,
    which quietly included the ``503`` of a busy database and the ``500`` of a Core having a bad
    day — cases where nothing was written at all. Throwing away a paid model call for one of those
    would be the user's money.
    """
    given = order(expires_at=SOON, decision=decision())
    node, _ = node_of(
        world(tmp_path), replies(status(200, given), refused(WireCode.DATABASE_UNAVAILABLE))
    )

    await node.turn()

    assert node.held is not None


async def test_a_core_that_answers_with_something_that_is_not_json_does_not_kill_the_node(
    tmp_path: Path,
) -> None:
    """An unhandled exception in the Core is ``text/plain`` by the time it reaches here.

    A node that let a decoder error out of the client would die of the Core's bad day — the
    opposite of what a node is for, which is to be the process still there when the Core is back.
    """
    node, _ = node_of(
        world(tmp_path),
        replies(lambda _: httpx.Response(500, text="Internal Server Error"), status(204)),
    )

    assert await node.turn() is False


def test_a_tag_that_is_not_a_number_is_ignored_rather_than_died_of() -> None:
    """The tag is the Core's to write, so one that is not a number is a Core that changed its mind
    about the format — a thing to ignore and ask again about, not a thing to crash on."""
    assert Reply(200, {}, etag='"12"').revision == 12
    assert Reply(200, {}, etag="12").revision == 12
    assert Reply(200, {}, etag='W/"abc"').revision is None
    assert Reply(200, {}, etag=None).revision is None


async def test_a_deferred_delivery_comes_back_but_not_at_the_speed_of_the_socket(
    tmp_path: Path,
) -> None:
    """dec. K.2's interval of resumption, and the reason it has to exist.

    On ``409 already_running`` the envelope stays and the pass ends with it still in hand. Coming
    straight back would be a loop as tight as the socket allows, for as long as the Core holds the
    task's lock — which is the whole of a synchronous ``ela task run`` by the user. So the node
    waits the same interval it waits for a Core that is not answering.
    """
    given = order(expires_at=SOON, decision=decision())
    script = replies(
        ok({}, ETag='"1"'),
        ok({}, ETag='"2"'),
        ok({}),
        status(200, given),
        refused(WireCode.ALREADY_RUNNING),  # the envelope stays here
        ok({}),
        ok({"state": "DELIVERED", "step": "COMPLETED"}),  # the pass that delivers it
        ok({}),
    )
    node, _ = node_of(world(tmp_path), script)
    waited: list[float] = []

    async def counted(seconds: float) -> None:
        waited.append(seconds)

    with pytest.raises(TimeoutError):
        await _turns(node, 2, sleeper=counted)

    assert waited == [0.5], "one wait, between the refusal and the second attempt"
    assert node.held is None


# ----------------------------------------------------------------------------------------
# The cycle does not leave a tool running alone (M13.11, the stop; 301 (f); the adversary, 4)
# ----------------------------------------------------------------------------------------


class GatedEcho(SlowEcho):
    """``core.echo`` that answers when the test opens its gate: the order of the events, never a
    time — the renewal of the cycle happens while the tool is still running, for sure."""

    def __init__(self, clock: Any, ids: Any, gate: asyncio.Event) -> None:
        super().__init__(clock, ids, 0.0)
        self._gate = gate

    async def _run(self, arguments: Any, stop: Any) -> Any:
        await self._gate.wait()
        return await super()._run(arguments, stop)


def gated(built: Any, gate: asyncio.Event) -> Any:
    return replace(built, tools=ToolRegistry((GatedEcho(built.clock, built.ids, gate),)))


def opening(gate: asyncio.Event, answer: Any) -> Any:
    """An answer of the script that opens the gate of the tool as it answers."""

    def _answer(request: httpx.Request) -> httpx.Response:
        gate.set()
        return answer(request)

    return _answer


async def test_a_beat_lost_after_the_expiry_it_read_waits_for_the_tool_and_keeps_the_envelope(
    tmp_path: Path,
) -> None:
    """The Core gone halfway through a step (301 (f)): the beat of the cycle meets no Core. Past the
    expiry the cycle read there is no more time to be had — as at the cap —: the cycle stops
    asking, waits for its tool, and the envelope is the node's to deliver. Until M13.11 the error
    left ``_run`` with the tool still running, and its envelope was lost."""
    gate = asyncio.Event()
    given = order(expires_at=NOW, decision=decision())
    script = replies(
        status(200, given),
        opening(gate, dropped()),  # the beat of the cycle: nobody there
        ok({"state": "DELIVERED", "step": "COMPLETED"}),
    )
    node, _ = node_of(gated(world(tmp_path, clock=FakeClock(NOW)), gate), script)

    await node.turn()

    assert [path for _, path in script.seen] == [
        "/nodes/work",
        "/nodes/heartbeat",
        "/nodes/work/result",
    ]
    assert node.held is None


async def test_a_renewal_lost_before_the_expiry_is_asked_again_at_the_next_renewal(
    tmp_path: Path,
) -> None:
    """Before the expiry it read, a renewal that meets no Core is asked again at the next renewal,
    by the rule of today on that expiry; the Core that comes back answers, and the work goes on."""
    gate = asyncio.Event()
    given = order(expires_at=NOW + timedelta(milliseconds=2), decision=decision())
    script = replies(
        status(200, given),
        ok({}),  # the beat
        dropped(),  # the renewal: nobody there
        ok({}),  # the beat again, at the next renewal
        opening(
            gate, ok({"assignment_id": given["assignment_id"], "expires_at": SOON.isoformat()})
        ),
        ok({"state": "DELIVERED", "step": "COMPLETED"}),
    )
    node, _ = node_of(gated(world(tmp_path, clock=FakeClock(NOW)), gate), script)

    await node.turn()

    assert [path for _, path in script.seen] == [
        "/nodes/work",
        "/nodes/heartbeat",
        "/nodes/work/renew",
        "/nodes/heartbeat",
        "/nodes/work/renew",
        "/nodes/work/result",
    ]
    assert node.held is None


async def test_the_cycle_reads_the_expiry_alone_and_a_key_it_does_not_know_changes_nothing(
    tmp_path: Path,
) -> None:
    """F.4 (ADR 0080 §1): the cycle's renewal reads ``expires_at`` and nothing else — as the code of
    before did —, so the ``stopped`` of M13.11, and any key after it, leaves a node of before as it
    was. The other half: the same answer without the key is the same turn."""
    for answered in (
        {"expires_at": SOON.isoformat(), "stopped": False, "a key of tomorrow": [1, 2]},
        {"expires_at": SOON.isoformat()},
    ):
        gate = asyncio.Event()
        given = order(expires_at=NOW, decision=decision())
        script = replies(
            status(200, given),
            ok({}),
            opening(gate, ok({"assignment_id": given["assignment_id"], **answered})),
            ok({"state": "DELIVERED", "step": "COMPLETED"}),
        )
        node, _ = node_of(gated(world(tmp_path, clock=FakeClock(NOW)), gate), script)

        await node.turn()

        assert [path for _, path in script.seen] == [
            "/nodes/work",
            "/nodes/heartbeat",
            "/nodes/work/renew",
            "/nodes/work/result",
        ]
