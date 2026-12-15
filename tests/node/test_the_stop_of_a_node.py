"""The stop of a task as a tool on a node hears it: it asks (M13.11, the stop; 301, 304; ADR 0080).

The rule of the reading, fail-safe: an answer is only a ``200``, or a ``409`` of the cap, with a
boolean ``stopped`` — everything else is no answer, and a tool does not pass its point. The question
raises the stop's own event on a yes, and from there the stop behaves as on the Core. **The order
of the events, never a time**: a tool of the test asks, then listens, and what reaches the envelope
is what happened. The time of the question is a constant made short here, and what it bounds is a
question that never answers.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from ela.domain import ExecutionStatus
from ela.node import envelope_of
from ela.node import stop as node_stop
from ela.node.client import Reply
from ela.node.stop import NodeStop, stopped_in
from ela.ports import QUESTION, CoreUnanswered, StopPoint, ToolStopped, WireCode
from ela.testing.fakes import FakeTool
from ela.tools import ToolRegistry
from tests.node.support import order, world
from tests.tools.support import allowed

POINT = "the point"
AT_CAP = WireCode.ASSIGNMENT_AT_CAP.value
SOON = datetime(2026, 1, 1, 12, 2, tzinfo=UTC)


def answering(reply: Reply) -> Any:
    async def ask() -> Reply:
        return reply

    return ask


@pytest.mark.parametrize(
    ("reply", "said"),
    [
        (Reply(200, {"stopped": True}), True),
        (Reply(200, {"stopped": False}), False),
        (Reply(409, {"error": {"code": AT_CAP, "message": "x", "stopped": True}}), True),
        (Reply(409, {"error": {"code": AT_CAP, "message": "x", "stopped": False}}), False),
        (Reply(200, {}), None),
        (Reply(200, {"stopped": "yes"}), None),
        (Reply(409, {"error": {"code": "conflict", "message": "x", "stopped": False}}), None),
        (Reply(409, {"error": {"code": AT_CAP, "message": "x"}}), None),
        (Reply(404, {}), None),
        (Reply(410, {}), None),
        (Reply(401, {}), None),
        (Reply(500, {}), None),
        (Reply(302, {}), None),
        (Reply(409, {"error": "x"}), None),
        (Reply(409, ["x"]), None),
        (Reply(200, ["x"]), None),
        (Reply(409, {"error": {"code": AT_CAP, "message": "x", "stopped": 1}}), None),
    ],
    ids=[
        "ok-stopped",
        "ok-going",
        "cap-stopped",
        "cap-going",
        "ok-without",
        "ok-not-a-boolean",
        "conflict",
        "cap-without",
        "gone-404",
        "gone-410",
        "revoked",
        "server",
        "moved",
        "conflict-error-not-an-object",
        "conflict-body-not-an-object",
        "ok-body-not-an-object",
        "cap-not-a-boolean",
    ],
)
def test_only_a_200_or_the_cap_s_409_with_a_boolean_is_an_answer(reply: Reply, said: Any) -> None:
    assert stopped_in(reply) is said


async def test_a_yes_raises_the_stop_and_the_listening_says_so() -> None:
    stop = NodeStop(answering(Reply(200, {"stopped": True})), POINT)

    await stop.asked(POINT)

    assert stop.is_set() is True
    with pytest.raises(ToolStopped):
        stop.listen(POINT)
    await asyncio.wait_for(stop.stopped(), 1)


async def test_a_no_lets_the_tool_pass_its_point_and_says_it_passed() -> None:
    stop = NodeStop(answering(Reply(200, {"stopped": False})), POINT)

    await stop.asked(POINT)
    stop.listen(POINT)

    assert stop.is_set() is False and stop.passed is True


async def test_an_answer_that_cannot_be_read_is_no_answer() -> None:
    stop = NodeStop(answering(Reply(410, {})), POINT)

    with pytest.raises(CoreUnanswered):
        await stop.asked(POINT)
    assert stop.is_set() is False and stop.passed is False


async def test_a_failure_of_the_transport_is_no_answer() -> None:
    async def ask() -> Reply:
        raise httpx.ConnectError("nobody")

    with pytest.raises(CoreUnanswered, match="ConnectError"):
        await NodeStop(ask, POINT).asked(POINT)


async def test_a_question_that_never_answers_is_no_answer_within_its_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """304: the whole question bounded. The constant is made short; what is asserted is that a
    question with no answer ends as no answer, not how long it took."""
    monkeypatch.setattr(node_stop, "QUESTION_SECONDS", 0.01)
    never = asyncio.Event()

    async def ask() -> Reply:
        await never.wait()
        raise AssertionError("never answered")

    with pytest.raises(CoreUnanswered, match="TimeoutError"):
        await NodeStop(ask, POINT).asked(POINT)


# ----------------------------------------------------------------------------------------
# The envelope of a tool that asks
# ----------------------------------------------------------------------------------------


def asking_world(tmp_path: Path) -> tuple[Any, FakeTool]:
    built = world(tmp_path)
    tool = FakeTool(
        "core.echo",  # type: ignore[arg-type]
        built.clock,
        built.ids,
        stop_point=StopPoint(here=POINT, on_a_node=QUESTION),
    )
    return replace(built, tools=ToolRegistry((tool,))), tool


def given() -> dict[str, Any]:
    from ela.permissions import CORE_ECHO

    return order(
        capability=str(CORE_ECHO),
        expires_at=SOON + timedelta(days=36500),
        decision=allowed(CORE_ECHO).model_dump(mode="json"),
    )


async def test_a_tool_stopped_before_its_point_is_the_form_stopped(tmp_path: Path) -> None:
    built, tool = asking_world(tmp_path)

    envelope = await envelope_of(built, given(), ask=answering(Reply(200, {"stopped": True})))

    assert envelope == {"form": "stopped"}
    assert tool.calls == (), "the tool did not act"


async def test_a_question_with_no_answer_is_the_form_unanswered(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """***Widened openly on 2026-12-15*** (340): the form says why, before what and how long —
    until then it was ``{"form": "unanswered"}`` alone, and the node threw the reason away."""
    built, tool = asking_world(tmp_path)

    envelope = await envelope_of(built, given(), ask=answering(Reply(500, {})))

    assert envelope["form"] == "unanswered" and set(envelope) == {"form", "unanswered"}
    said = dict(envelope["unanswered"])
    assert type(said.pop("waited_ms")) is int
    assert said == {"why": "status", "before": POINT, "status": 500}
    assert tool.calls == ()
    line = capsys.readouterr().err
    assert "before the point" in line and "status 500" in line and " ms" in line


async def test_a_question_nobody_measured_is_the_form_alone_and_no_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """340, the other side: a ``CoreUnanswered`` with no ``asked`` — raised where nobody measured
    the question — travels as the form alone, the shape of a node with the code of before, which
    the Core takes with empty details; and the node writes no line it could not fill."""
    built, tool = asking_world(tmp_path)

    async def unmeasured(*args: Any, **kwargs: Any) -> Any:
        raise CoreUnanswered("the Core did not answer before the point")

    monkeypatch.setattr(tool, "execute", unmeasured)

    envelope = await envelope_of(built, given(), ask=answering(Reply(200, {"stopped": False})))

    assert envelope == {"form": "unanswered"}
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("why", ["status", "transport", "timeout"])
async def test_a_question_with_no_answer_says_why_before_what_and_how_long(
    monkeypatch: pytest.MonkeyPatch, why: str
) -> None:
    """340: the closed vocabulary of why — ``timeout``; ``transport`` with the name of the type;
    ``status`` with the status —, the point in the tool's words, the milliseconds waited."""
    monkeypatch.setattr(node_stop, "QUESTION_SECONDS", 0.05)
    never = asyncio.Event()

    async def ask() -> Reply:
        if why == "transport":
            raise httpx.ReadError("the Core went away")
        if why == "timeout":
            await never.wait()
        return Reply(503, {})

    with pytest.raises(CoreUnanswered) as unanswered:
        await NodeStop(ask, POINT).asked(POINT)

    asked = unanswered.value.asked
    assert asked is not None
    assert (asked.why, asked.before) == (why, POINT)
    assert asked.transport == ("ReadError" if why == "transport" else None)
    assert asked.status == (503 if why == "status" else None)
    assert type(asked.waited_ms) is int and asked.waited_ms >= 0
    if why == "timeout":
        assert asked.waited_ms >= 50, "the time of a question, made short"


def test_every_tool_that_asks_on_a_node_asks_before_a_point_the_core_knows() -> None:
    """340, at closed world: the Core takes ``before`` only from :data:`UNANSWERED_BEFORE`, so every
    tool of ELA whose half on a node is the question has its point there."""
    import ela.tools  # noqa: F401 — every tool class of ELA, loaded
    from ela.ports import UNANSWERED_BEFORE
    from ela.tools.base import Tool

    def every(kind: type) -> list[type]:
        return [kind, *(one for sub in kind.__subclasses__() for one in every(sub))]

    asking = {
        one.__name__: one.stop_point.here
        for one in every(Tool)
        if getattr(getattr(one, "stop_point", None), "on_a_node", None) == QUESTION
    }

    assert asking, "no tool asks: the rule would hold of nothing"
    assert {name: here for name, here in asking.items() if here not in UNANSWERED_BEFORE} == {}


async def test_a_no_lets_the_tool_act_and_its_result_travels(tmp_path: Path) -> None:
    built, tool = asking_world(tmp_path)

    envelope = await envelope_of(built, given(), ask=answering(Reply(200, {"stopped": False})))

    assert envelope["form"] == "result"
    assert envelope["status"] == ExecutionStatus.SUCCEEDED.value
    assert len(tool.calls) == 1


async def test_without_a_question_the_tool_hears_the_stop_that_is_never_raised(
    tmp_path: Path,
) -> None:
    built, tool = asking_world(tmp_path)

    envelope = await envelope_of(built, given())

    assert envelope["form"] == "result" and len(tool.calls) == 1


async def test_a_tool_of_the_envelope_is_not_asked(tmp_path: Path) -> None:
    """Only a tool whose half on a node is the question hears the question."""
    built = world(tmp_path)
    tool = FakeTool(
        "core.echo",  # type: ignore[arg-type]
        built.clock,
        built.ids,
        stop_point=StopPoint(here=POINT, on_a_node="the envelope"),
    )
    built = replace(built, tools=ToolRegistry((tool,)))
    asked: list[bool] = []

    async def ask() -> Reply:
        asked.append(True)
        return Reply(200, {"stopped": True})

    envelope = await envelope_of(built, given(), ask=ask)

    assert envelope["form"] == "result" and asked == []


async def test_the_client_asks_with_the_key_of_a_question() -> None:
    """The question is the renewal with ``question`` (305): the key goes only with a question."""
    import json

    from ela.node import open_node_client
    from ela.node.state import NodeIdentity

    seen: list[dict[str, Any]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"stopped": False})

    client = open_node_client(
        "http://core.test",
        NodeIdentity(device_id="d", secret="s"),  # type: ignore[arg-type]
        transport=httpx.MockTransport(answer),
    )
    try:
        await client.renew("a", question=True)
        await client.renew("a")
    finally:
        await client.aclose()

    assert seen == [{"assignment_id": "a", "question": True}, {"assignment_id": "a"}]


async def test_a_listening_that_is_not_the_point_does_not_pass_it() -> None:
    """``browser.act`` listens at the navigation too, which is not its point (ADR 0054 §3)."""
    stop = NodeStop(answering(Reply(200, {"stopped": False})), POINT)

    await stop.asked("the navigation")
    stop.listen("the navigation")

    assert stop.passed is False


async def test_a_stop_written_on_the_core_between_two_questions_is_heard_only_at_the_next() -> None:
    """**What the node loses against the Core** (ADR 0080 §7; 301 (g); the duties 1 and 10; rule
    13 of the review, 333): on a node nothing raises the stop between two questions. A stop the
    Core writes **after** it answered no does not stop that point — the window of a question —;
    the wait the tool makes meanwhile, a navigation that hangs or an element awaited, is not
    interrupted by it, because :meth:`NodeStop.stopped` ends only when a question hears a yes; **the
    next question hears it**, and the tool stops there, before its next gesture."""
    written: list[bool] = [False]

    async def ask() -> Reply:
        return Reply(200, {"stopped": written[0]})

    stop = NodeStop(ask, POINT)
    await stop.asked(POINT)
    written[0] = True  # the Core writes the stop after its answer

    stop.listen(POINT)
    waiting = asyncio.ensure_future(stop.stopped())
    for _ in range(5):
        await asyncio.sleep(0)

    assert stop.passed is True, "the point the no answered is passed"
    assert not waiting.done() and stop.is_set() is False, "nothing between two questions"

    await stop.asked("gesture 2 of 2")

    assert stop.is_set() is True
    await asyncio.wait_for(waiting, 1)
    with pytest.raises(ToolStopped):
        stop.listen("gesture 2 of 2")
