"""The three routes of the work, through the real application (M12.2; ADR 0038 §11, §12).

Every status is **observed**, never declared: a node enrolled through the routes of M12.1 asks
for work, brings it back, asks for more time, and what comes back is read off the response and
out of the audit. The id of the assignment travels in the **body** on purpose (dec. I):
``NODE_ROUTES`` is a set of literal pairs, so with the id in the path a node would have been
refused by the middleware while the Core's token reached the handler.

The work is reached the way a person reaches it: a task **declared** ``TRUSTED`` at creation and
``POST /tasks/{id}/run``. Before the sensitivity of a task existed this could only be driven by
calling the runner with an argument nobody could send — which was the defect, not the default
(criterion 32, dec. O). The ``409`` of the renewal's cap is observed in
``tests/api/test_failures.py``, against an ELA whose settings that file chooses; whether a whole
turn works end to end is ``tests/conformance``.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from ela.api.app import NOT_YOUR_WORK
from ela.api.nodes import work_order
from ela.api.schemas import WorkResultIn
from ela.composition import Ela
from ela.domain import (
    AuditEventType,
    DeviceId,
    ExecutionStatus,
    TaskId,
)
from ela.executive import Claimed, RunOutcome, Verdict, WorkRejection
from tests.api.support import echo_plan, queued
from tests.api.test_nodes import enrolled, written
from tests.domain.examples import PERMISSION_DECISION

ENVELOPE: dict[str, Any] = {
    "form": "result",
    "status": "SUCCEEDED",
    "output": {"message": "ciao"},
    "duration_ms": 12,
    "node": {"finished_at": "2026-09-11T08:00:02Z"},
}
"""What a node delivers when its tool answered: its half of the run, and nothing the Core knows."""


async def a_node(client: AsyncClient, ela: Ela) -> tuple[str, dict[str, str]]:
    """A node enrolled, beating and built to win: every tool of this ELA, on power, idle."""
    device_id, headers = await enrolled(
        client, "TRUSTED", available_tools=[tool.name for tool in ela.tools.tools()]
    )
    await client.post(
        "/nodes/heartbeat", json={"status": "IDLE", "power_source": "AC"}, headers=headers
    )
    return device_id, headers


async def work_for(client: AsyncClient, ela: Ela) -> tuple[str, str, dict[str, str]]:
    """A task whose one step is handed to that node: the task id, the node id, its header.

    Through ``POST /tasks/{id}/run``, as a person would: the task is **declared** ``TRUSTED`` at
    creation (M12.2, D18), so the walk of production hands its step to the node that won it. Before
    the sensitivity existed this could only be driven by calling the runner with an argument nobody
    could send — which was the defect, not the default.
    """
    device_id, headers = await a_node(client, ela)
    task_id = await queued(client, echo_plan(), privacy="TRUSTED")

    walked = await client.post(f"/tasks/{task_id}/run")

    assert walked.status_code == 200, walked.text
    assert walked.json()["outcome"] == RunOutcome.ASSIGNED.value, walked.text
    return task_id, device_id, headers


async def taken(
    client: AsyncClient, ela: Ela
) -> tuple[str, dict[str, Any], dict[str, str], DeviceId]:
    """Work asked for and taken: the task id, the order, the node's header and its id.

    The id comes from the enrollment and not from the order: a decision is about a capability, and
    which node runs it is the assignment's — the order carries the call, and nothing else.
    """
    task_id, device_id, headers = await work_for(client, ela)
    answered = await client.post("/nodes/work", headers=headers)
    assert answered.status_code == 200, answered.text
    return task_id, dict(answered.json()), headers, DeviceId(UUID(device_id))


async def rejections(ela: Ela) -> list[dict[str, Any]]:
    return [dict(event.payload) for event in await written(ela, AuditEventType.DEVICE_REJECTED)]


# ----------------------------------------------------------------------------------------
# Asking for work: the order, and nothing else (criterion 6)
# ----------------------------------------------------------------------------------------


async def test_the_order_carries_the_call_and_nothing_else(client: AsyncClient, ela: Ela) -> None:
    """Criterion 6, a closed world on the keys: an order that carried the success conditions or the
    name of the verifier — the verification, which happens here — is not this set."""
    task_id, order, _, _ = await taken(client, ela)

    assert set(order) == {
        "assignment_id",
        "capability_id",
        "tool_name",
        "decision",
        "arguments",
        "expires_at",
    }
    assert order["capability_id"] == "core.echo"
    assert order["arguments"] == {"message": "ciao"}
    assert order["decision"]["outcome"] == "ALLOWED"
    assert order["decision"]["task_id"] == task_id


async def test_a_node_with_nothing_waiting_is_told_so(client: AsyncClient, ela: Ela) -> None:
    """``204`` and no body: the window is held and then the node asks again, which is what makes
    the long-poll degrade into polling by itself."""
    _, headers = await a_node(client, ela)

    answered = await client.post("/nodes/work", headers=headers)

    assert answered.status_code == 204
    assert answered.content == b""


async def test_a_second_request_while_the_work_is_in_hand_gets_nothing(
    client: AsyncClient, ela: Ela
) -> None:
    """One assignment taken per node (D16): the offer of another task waits until this one is back,
    and the node is told "nothing" rather than handed a second piece of work."""
    _, _, headers, _ = await taken(client, ela)
    second = await queued(client, echo_plan(), privacy="TRUSTED")
    assert (await client.post(f"/tasks/{second}/run")).json()["outcome"] == "assigned"

    answered = await client.post("/nodes/work", headers=headers)

    assert answered.status_code == 204


async def test_the_work_of_one_node_never_comes_out_for_another(
    client: AsyncClient, ela: Ela
) -> None:
    """The offer is for the node the Core chose, and another node asking gets nothing — not an
    error, because there is nothing to tell it about somebody else's work."""
    await work_for(client, ela)
    _, other = await enrolled(client, "TRUSTED", available_tools=["core-echo"])

    answered = await client.post("/nodes/work", headers=other)

    assert answered.status_code == 204


def test_the_composer_refuses_an_order_for_another_node() -> None:
    """Criterion 21, the half an AST cannot see: the composer compares the identity that asked with
    the one the assignment names, and raises instead of composing."""

    class _Assignment:
        id = uuid4()
        device_id = DeviceId(uuid4())

    claimed = Claimed(_Assignment(), "core-echo", {})  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="belongs to another node"):
        work_order(claimed, DeviceId(uuid4()))


def test_the_order_of_work_the_node_verifies_has_a_seventh_key_and_no_other_does() -> None:
    """M13.3, form B: «e nient'altro» with one line beside it. The conditions travel only for a
    capability the node verifies on its own machine; for every other the key is absent, not null."""

    class _Assignment:
        id = uuid4()
        device_id = DeviceId(uuid4())
        decision = PERMISSION_DECISION
        expires_at = PERMISSION_DECISION.created_at

    node = _Assignment.device_id
    verified = work_order(Claimed(_Assignment(), "fs-read", {}, ("fs.file_exists",)), node)  # type: ignore[arg-type]
    plain = work_order(Claimed(_Assignment(), "core-echo", {}), node)  # type: ignore[arg-type]

    assert verified.model_dump(mode="json")["success_conditions"] == ["fs.file_exists"]
    assert "success_conditions" not in plain.model_dump(mode="json")
    assert len(plain.model_dump(mode="json")) == 6


def test_the_order_of_a_read_carries_its_sites_and_no_other_order_does() -> None:
    """M13.11, answer 273 (ADR 0075 §5): the order of ``browser.read`` carries ``sites``, the host
    names of ``ELA_BROWSER_SITES`` — the boundary of the read, which a node does not read —; for
    every other the key is absent, not null. **The closed world of the keys, widened openly**: the
    six of ADR 0038 §11, the conditions of M13.3, the reservation of M14.1, and these. The negative
    case: an order with no sites carries no key."""

    class _Assignment:
        id = uuid4()
        device_id = DeviceId(uuid4())
        decision = PERMISSION_DECISION
        expires_at = PERMISSION_DECISION.created_at

    node = _Assignment.device_id
    read = work_order(
        Claimed(
            _Assignment(), "browser-read", {}, ("browser.text_matches",), None, ("a.it", "b.it")
        ),  # type: ignore[arg-type]
        node,
    )
    plain = work_order(Claimed(_Assignment(), "browser-act", {}, ("browser.text_matches",)), node)  # type: ignore[arg-type]

    assert read.model_dump(mode="json")["sites"] == ["a.it", "b.it"]
    assert "sites" not in plain.model_dump(mode="json")
    assert set(read.model_dump(mode="json")) == {
        "assignment_id",
        "capability_id",
        "tool_name",
        "decision",
        "arguments",
        "expires_at",
        "success_conditions",
        "sites",
    }


def test_a_delivery_carries_the_verdict_as_codes_and_refuses_anything_else_in_it() -> None:
    body = {
        "assignment_id": str(uuid4()),
        "form": "result",
        "status": "SUCCEEDED",
        "verdict": {
            "conditions": ["fs.file_exists"],
            "failed": [["fs.file_exists", "path.missing"]],
        },
    }

    envelope = WorkResultIn.model_validate(body).envelope()

    assert envelope.verdict == Verdict(("fs.file_exists",), (("fs.file_exists", "path.missing"),))
    with pytest.raises(ValidationError):
        WorkResultIn.model_validate(
            {**body, "verdict": {**body["verdict"], "message": "a sentence of the node's"}}  # type: ignore[dict-item]
        )


# ----------------------------------------------------------------------------------------
# Bringing it back: the seven cases (criterion 16)
# ----------------------------------------------------------------------------------------


async def test_a_delivery_closes_the_step_and_says_where_everything_stands(
    client: AsyncClient, ela: Ela
) -> None:
    task_id, order, headers, device_id = await taken(client, ela)

    delivered = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )

    assert delivered.status_code == 200, delivered.text
    assert delivered.json() == {
        "assignment_id": order["assignment_id"],
        "state": "DELIVERED",
        "step": "COMPLETED",
    }
    assert (await client.post(f"/tasks/{task_id}/run")).json()["outcome"] == "completed"


async def test_the_same_delivery_twice_is_the_same_answer_and_nothing_new(
    client: AsyncClient, ela: Ela
) -> None:
    """A network that retries is not an action (ADR 0016 §6): one stored result, no new event."""
    task_id, order, headers, device_id = await taken(client, ela)
    body = {"assignment_id": order["assignment_id"], **ENVELOPE}
    first = await client.post("/nodes/work/result", json=body, headers=headers)
    events = len(await ela.audit.read())

    again = await client.post("/nodes/work/result", json=body, headers=headers)

    assert again.status_code == 200
    assert again.json() == first.json()
    assert len(await ela.audit.read()) == events
    stored = (await client.get(f"/tasks/{task_id}/results")).json()
    assert len([one for one in stored if one["status"] != "STARTED"]) == 1


async def test_a_second_envelope_is_a_conflict_and_the_first_one_stands(
    client: AsyncClient, ela: Ela
) -> None:
    _, order, headers, device_id = await taken(client, ela)
    await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )

    other = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE, "output": {"message": "altro"}},
        headers=headers,
    )

    assert other.status_code == 409
    assert other.json()["error"]["code"] == "delivery.conflict"
    assert (await rejections(ela))[-1]["reason"] == WorkRejection.DELIVERY_CONFLICT.value


async def test_work_this_node_does_not_hold_is_the_same_404_for_both_reasons(
    client: AsyncClient, ela: Ela
) -> None:
    """One answer for an id the Core never minted and for another node's work — a node is told
    nothing about work that is not its own — and two reasons in the audit, which criterion 16 asks
    for because the two facts are different."""
    _, order, headers, device_id = await taken(client, ela)
    _, other = await enrolled(client, "TRUSTED", available_tools=["core-echo"])

    unknown = await client.post(
        "/nodes/work/result", json={"assignment_id": str(uuid4()), **ENVELOPE}, headers=headers
    )
    not_mine = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=other,
    )

    assert unknown.status_code == not_mine.status_code == 404
    assert unknown.json() == not_mine.json()  # the same sentence, or the difference is the answer
    assert order["assignment_id"] not in str(unknown.json())
    reasons = [one for one in await rejections(ela) if one["reason"] == "not_assigned"]
    assert [one["assignment_known"] for one in reasons] == [False, True]


async def test_a_late_delivery_is_refused_and_the_audit_keeps_what_it_reported(
    client: AsyncClient, ela: Ela
) -> None:
    """The revocation brings the expiry to ``now`` (D17), which is how a late delivery is built here
    without waiting: the work is over, the node does not know it yet, and what it reports is kept as
    its word — the status, never the output."""
    task_id, order, headers, device_id = await taken(client, ela)
    await ela.assignments.cut_short(device_id)

    late = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )

    assert late.status_code == 410
    assert late.json()["error"]["code"] == "assignment.expired"
    refusal = (await rejections(ela))[-1]
    assert refusal["reason"] == WorkRejection.LATE.value
    assert refusal["reported_status"] == ExecutionStatus.SUCCEEDED.value
    assert "ciao" not in str(refusal)


async def test_a_delivery_for_a_task_the_user_stopped_after_the_claim_is_accepted(
    client: AsyncClient, ela: Ela
) -> None:
    """The envelope was the point of no return: the node's work is written, and its step closes as a
    normal one (M6.3c, ADR 0054 §9). Until M6.3c this was ``410 assignment.void``, and the effect
    the node had produced was written nowhere."""
    task_id, order, headers, device_id = await taken(client, ela)
    await client.post(f"/tasks/{task_id}/cancel", json={"reason": "non mi serve più"})

    delivered = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )

    assert delivered.status_code == 200, delivered.text
    assert delivered.json()["step"] == "COMPLETED"
    assert await rejections(ela) == []


async def test_a_delivery_from_a_revoked_node_is_refused_before_the_work_path_sees_it(
    client: AsyncClient, ela: Ela
) -> None:
    """The seventh case of criterion 16: a revoked node delivering gets the ``401`` of nothing.

    And **no second** ``DEVICE_REJECTED`` from the way of the work: the middleware refuses before
    the handler, so the registry's ``revoked`` is the only refusal written — one fact, one row. The
    assignment was already cut by the revocation (D17), which is why nothing of the step changes.
    """
    task_id, order, headers, device_id = await taken(client, ela)
    await client.post(f"/nodes/{device_id}/revoke")
    before = {one.payload["reason"] for one in await written(ela, AuditEventType.DEVICE_REJECTED)}

    refused = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )

    assert refused.status_code == 401
    reasons = [one.payload["reason"] for one in await written(ela, AuditEventType.DEVICE_REJECTED)]
    assert reasons == ["revoked"]  # written by M12.1, and not once more by the work path
    assert before <= {"revoked"}
    assert (await client.get(f"/tasks/{task_id}")).json()["steps"][0]["state"] == "RUNNING"


async def test_a_delivery_while_the_task_is_being_walked_is_not_now(
    client: AsyncClient, ela: Ela, app: Any
) -> None:
    """The lock of the task, the ``set`` of ``app.state.running``: a claim, a delivery and a ``run``
    are three callers of the executor on one step, and it has no lock of its own. The answer is the
    ``409`` of a refused ``run`` and **nothing is written** — a "not now", which is why the node
    keeps the envelope (D7)."""
    task_id, order, headers, device_id = await taken(client, ela)
    app.state.running.add(TaskId(UUID(task_id)))
    events = len(await ela.audit.read())

    busy = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )

    assert busy.status_code == 409
    assert busy.json()["error"]["code"] == "already_running"
    assert len(await ela.audit.read()) == events


async def test_a_decision_the_node_made_up_has_nowhere_to_go(client: AsyncClient, ela: Ela) -> None:
    """Criterion 17. A node can run a tool on its own machine whenever it likes — the machine is
    its own. What it cannot do is have the Core record an effect the Core did not assign: the
    envelope carries no decision, and a body that brings one is refused rather than trimmed."""
    _, order, headers, device_id = await taken(client, ela)

    forged = await client.post(
        "/nodes/work/result",
        json={
            "assignment_id": order["assignment_id"],
            **ENVELOPE,
            "decision": {"outcome": "ALLOWED"},
        },
        headers=headers,
    )

    assert forged.status_code == 422
    assert forged.json()["error"]["code"] == "invalid"


@pytest.mark.parametrize(
    "envelope",
    [
        {"form": "result"},
        {"form": "result", "status": "STARTED"},
        {"form": "refused", "status": "SUCCEEDED"},
        {"form": "exception"},
        {"form": "exception", "exception": "not an identifier"},
        {"form": "nonsense"},
        {"form": "result", "status": "FAILED", "verdict": {"conditions": ["echo.message_matches"]}},
        {**ENVELOPE, "verdict": {"conditions": ["echo.message_matches"]}},
        {**ENVELOPE, "unanswered": {"why": "timeout", "before": "the navigation", "waited_ms": 2}},
        {
            "form": "unanswered",
            "unanswered": {"why": "timeout", "before": "the navigation", "waited_ms": 2, "x": 1},
        },
    ],
    ids=[
        "no-status",
        "started",
        "a-refusal-with-a-status",
        "no-name",
        "not-a-name",
        "no-such-form",
        # M13.3 (ADR 0048 §7; the review of the implementation, decision 4): no node of ELA sends
        # these two, and the Core refuses them before any write — a verdict about a result that
        # did not succeed, and a verdict about work the Core verifies itself (the echo).
        "a-verdict-about-a-failure",
        "a-verdict-the-core-did-not-ask-for",
        # M13.11, 340 (ADR 0080): the why of a question is only the form unanswered's, and its
        # shape is closed.
        "unanswered-details-on-a-result",
        "unanswered-details-with-a-key-more",
    ],
)
async def test_an_envelope_that_tells_two_stories_is_refused(
    client: AsyncClient, ela: Ela, envelope: dict[str, Any]
) -> None:
    _, order, headers, device_id = await taken(client, ela)

    answered = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **envelope},
        headers=headers,
    )

    assert answered.status_code == 422


async def test_a_tool_that_refused_on_the_node_fails_the_step(
    client: AsyncClient, ela: Ela
) -> None:
    _, order, headers, device_id = await taken(client, ela)

    refused = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], "form": "refused"},
        headers=headers,
    )

    assert refused.status_code == 200
    assert refused.json()["step"] == "FAILED"


# ----------------------------------------------------------------------------------------
# Asking for more time (ADR 0038 §13)
# ----------------------------------------------------------------------------------------


async def test_a_renewal_moves_the_deadline_and_writes_no_event(
    client: AsyncClient, ela: Ela
) -> None:
    """A sign of life is not an action (ADR 0016 §6): the deadline moves, the audit does not grow,
    and the task's own trail keeps the ``HEARTBEAT`` that makes ``recover()`` safe."""
    _, order, headers, device_id = await taken(client, ela)
    events = len(await ela.audit.read())

    renewed = await client.post(
        "/nodes/work/renew", json={"assignment_id": order["assignment_id"]}, headers=headers
    )

    assert renewed.status_code == 200, renewed.text
    assert renewed.json()["assignment_id"] == order["assignment_id"]
    assert renewed.json()["expires_at"] > order["expires_at"]
    assert len(await ela.audit.read()) == events


async def test_renewing_work_that_is_not_yours_is_the_same_404(
    client: AsyncClient, ela: Ela
) -> None:
    """M12.2b: the delivery's oracle, closed on the renewal too (ADR 0038 §12).

    An id the Core never minted and another node's work get one status, one code and **one
    sentence**. Until M12.2b the first came back ``not_found`` with its own words, and the
    difference was the answer. This test asserted the status alone, which is the weak assertion
    that let the divergence through — so it asserts the whole body now.
    ***Rewritten openly on 2026-12-10*** (M13.11, S4; ADR 0082): **work this node delivered** is no
    longer a third way of «not yours»: its renewal is the reading of a tenure — a ``200`` with
    ``held`` false, and nothing written in the audit, because the «no» of a tenure is not a refusal
    at every normal end. Of the two others nothing changes, and the oracle stays closed: a node
    learns only of its own delivered work.
    """
    _, order, headers, device_id = await taken(client, ela)
    _, other = await enrolled(client, "TRUSTED", available_tools=["core-echo"])

    unknown = await client.post(
        "/nodes/work/renew", json={"assignment_id": str(uuid4())}, headers=headers
    )
    not_mine = await client.post(
        "/nodes/work/renew", json={"assignment_id": order["assignment_id"]}, headers=other
    )
    delivered = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )
    assert delivered.status_code == 200, delivered.text
    no_longer = await client.post(
        "/nodes/work/renew", json={"assignment_id": order["assignment_id"]}, headers=headers
    )

    for answered in (unknown, not_mine):
        assert answered.status_code == 404, answered.text
        assert answered.json() == {"error": {"code": "not_assigned", "message": NOT_YOUR_WORK}}
    assert no_longer.status_code == 200, no_longer.text
    assert no_longer.json() == {
        "assignment_id": order["assignment_id"],
        "held": False,
        "seconds": None,
        "ends_in": None,
    }
    reasons = [one for one in await rejections(ela) if one["reason"] == "not_assigned"]
    assert [one["assignment_known"] for one in reasons] == [False, True]


async def test_renewing_work_that_is_over_is_gone(client: AsyncClient, ela: Ela) -> None:
    _, order, headers, device_id = await taken(client, ela)
    await ela.assignments.cut_short(device_id)

    renewed = await client.post(
        "/nodes/work/renew", json={"assignment_id": order["assignment_id"]}, headers=headers
    )

    assert renewed.status_code == 410
    assert renewed.json()["error"]["code"] == "assignment.expired"


# ----------------------------------------------------------------------------------------
# The three routes are a node's, and only a node's (criterion 23)
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path", ["/nodes/work", "/nodes/work/result", "/nodes/work/renew"], ids=lambda p: p
)
async def test_the_core_is_not_a_node_on_the_work_routes(client: AsyncClient, path: str) -> None:
    """The Core's token is refused here exactly as nothing is: it is not a node, and there is no
    work for it to take. The matrix of every identity against every route is in test_security.py."""
    assert (await client.post(path, json={})).status_code == 401


# ----------------------------------------------------------------------------------------
# ADR 0047 §16 — the dated debt of M13.3, and the smallest defence it has
# ----------------------------------------------------------------------------------------


async def test_a_failure_the_node_does_not_explain_fails_the_step_with_an_error_naming_the_node(
    client: AsyncClient, ela: Ela
) -> None:
    """Decision 4 of the review of M13.1c (ADR 0055): a ``FAILED`` with no error — which no node of
    this code sends, since ``Tool.execute`` ties a failure to its error — is accepted, and the
    result the Core mints carries an error of the Core's that says what it knows: the node reported
    a failure and did not say why. **The code names the node as the source**: not ``tool.failed``,
    nor any code of a tool. A ``422`` instead would have the node deliver again until the ``410``.
    """
    task_id, order, headers, _ = await taken(client, ela)
    body = {
        "assignment_id": order["assignment_id"],
        "form": "result",
        "status": "FAILED",
        "duration_ms": 12,
        "node": {"finished_at": "2026-10-02T08:00:02Z"},
    }

    delivered = await client.post("/nodes/work/result", json=body, headers=headers)

    assert delivered.status_code == 200, delivered.text
    assert delivered.json()["step"] == "FAILED"
    (result,) = [
        one
        for one in (await client.get(f"/tasks/{task_id}/results")).json()
        if one["status"] != "STARTED"
    ]
    assert result["status"] == "FAILED"
    assert result["error"]["code"] == "node.unexplained_failure"
    assert "did not say why" in result["error"]["message"]
    ran = (await client.post(f"/tasks/{task_id}/run")).json()
    assert ran["outcome"] == "failed"
    assert "node.unexplained_failure: " in ran["reason"]


async def test_a_delivery_holding_a_lone_surrogate_fails_the_step_with_a_name_of_its_own(
    client: AsyncClient, ela: Ela
) -> None:
    """ADR 0047 §16, paid (M13.3, form I): a lone surrogate is a string for the JSON parser and text
    for nobody else. Until M13.3 the delivery was a ``422`` born of the encoder — its message
    carrying the character —, the node kept the envelope, and the step went back to a node at the
    expiry to be refused again: the task never ended.

    Now the Core decides and writes: the result it mints is ``FAILED`` with ``result.not_text``, no
    output, a message that names the fields and never the content; the node is told ``200`` and
    lets the envelope go; and the task fails at the next ``run`` instead of waiting forever.
    """
    task_id, order, headers, _ = await taken(client, ela)
    body = {"assignment_id": order["assignment_id"], **ENVELOPE, "output": {"message": "x\ud800y"}}

    delivered = await client.post(
        "/nodes/work/result",
        content=json.dumps(body),  # ``ensure_ascii``: the escape travels, as a node would send it
        headers={**headers, "content-type": "application/json"},
    )

    assert delivered.status_code == 200, delivered.text
    assert delivered.json()["step"] == "FAILED"
    (result,) = [
        one
        for one in (await client.get(f"/tasks/{task_id}/results")).json()
        if one["status"] != "STARTED"
    ]
    assert result["status"] == "FAILED"
    assert result["error"]["code"] == "result.not_text"
    assert result["output"] == {}
    assert "output" in result["error"]["message"]
    assert "\ud800" not in result["error"]["message"]
    assert "\\ud800" not in result["error"]["message"]
    assert (await client.post(f"/tasks/{task_id}/run")).json()["outcome"] == "failed"


# ----------------------------------------------------------------------------------------
# The question of a node before the point of its tool (M13.11, the stop; 301, 305; ADR 0080)
# ----------------------------------------------------------------------------------------

ANSWER_KEYS = {"assignment_id", "expires_at", "stopped"}
"""The keys of the answer to a renewal, a closed world: a key more would be something every node
receives and nobody decided to send (F.4)."""


async def test_the_answer_of_a_renewal_has_its_keys_and_no_other(
    client: AsyncClient, ela: Ela
) -> None:
    _, order, headers, _ = await taken(client, ela)

    renewed = await client.post(
        "/nodes/work/renew", json={"assignment_id": order["assignment_id"]}, headers=headers
    )

    assert renewed.status_code == 200, renewed.text
    assert set(renewed.json()) == ANSWER_KEYS
    assert renewed.json()["stopped"] is False


async def test_a_question_with_time_left_moves_nothing_and_says_whether_to_stop(
    client: AsyncClient, ela: Ela
) -> None:
    task_id, order, headers, _ = await taken(client, ela)
    trail = len(await ela.repository.events(TaskId(UUID(task_id))))

    asked = await client.post(
        "/nodes/work/renew",
        json={"assignment_id": order["assignment_id"], "question": True},
        headers=headers,
    )

    assert asked.status_code == 200, asked.text
    assert asked.json()["expires_at"] == order["expires_at"]
    assert asked.json()["stopped"] is False
    assert len(await ela.repository.events(TaskId(UUID(task_id)))) == trail


async def test_a_question_after_the_user_s_stop_is_told_to_stop(
    client: AsyncClient, ela: Ela
) -> None:
    """257: ``stopped`` from the audit of the task the user stopped through the API."""
    task_id, order, headers, _ = await taken(client, ela)
    await client.post(f"/tasks/{task_id}/cancel", json={"reason": "non mi serve più"})

    asked = await client.post(
        "/nodes/work/renew",
        json={"assignment_id": order["assignment_id"], "question": True},
        headers=headers,
    )

    assert asked.status_code == 200, asked.text
    assert asked.json()["stopped"] is True


# ----------------------------------------------------------------------------------------
# The page held on a node between two steps (M13.11, S4; ADR 0082)
# ----------------------------------------------------------------------------------------


def test_the_order_of_a_chain_carries_leaves_and_place_and_no_other_order_does() -> None:
    """**The closed world of the keys, widened openly once more** (S4, 9; rule 51): ``leaves`` for
    a step that leaves its page, ``place`` for one that continues — absent, not null, otherwise."""

    class _Assignment:
        id = uuid4()
        device_id = DeviceId(uuid4())
        decision = PERMISSION_DECISION
        expires_at = PERMISSION_DECISION.created_at

    node = _Assignment.device_id
    leaving = work_order(Claimed(_Assignment(), "browser-read", {}, leaves=True), node)  # type: ignore[arg-type]
    continuing = work_order(
        Claimed(_Assignment(), "browser-act", {"continues": True}, place="a.it/x"),  # type: ignore[arg-type]
        node,
    )
    plain = work_order(Claimed(_Assignment(), "core-echo", {}), node)  # type: ignore[arg-type]

    assert leaving.model_dump(mode="json")["leaves"] is True
    assert "place" not in leaving.model_dump(mode="json")
    assert continuing.model_dump(mode="json")["place"] == "a.it/x"
    assert "leaves" not in continuing.model_dump(mode="json")
    assert not {"leaves", "place"} & set(plain.model_dump(mode="json"))


async def test_the_answer_of_a_delivery_that_left_a_page_held_names_its_end(
    client: AsyncClient, ela: Ela, monkeypatch: pytest.MonkeyPatch
) -> None:
    """292: ``held``, ``seconds`` — the TTL of an assignment — and ``ends_in``, a duration from now;
    the answer of every other delivery is the one it was (the negative case, above)."""
    from datetime import timedelta

    from ela.executive.executor import Delivered

    _, order, headers, _ = await taken(client, ela)
    real = ela.executor.deliver

    instant = ela.clock.now()

    async def held(*arguments: Any, **named: Any) -> Delivered:
        delivered = await real(*arguments, **named)
        monkeypatch.setattr(type(ela.clock), "now", lambda _: instant)
        return delivered._replace(held=instant + timedelta(seconds=600))

    monkeypatch.setattr(ela.executor, "deliver", held)
    answered = await client.post(
        "/nodes/work/result",
        json={"assignment_id": order["assignment_id"], **ENVELOPE},
        headers=headers,
    )

    assert answered.status_code == 200, answered.text
    body = answered.json()
    assert body["held"] is True and body["ends_in"] == 600
    assert body["seconds"] == int(ela.settings.core.assignment_ttl.total_seconds())


async def test_the_renewal_of_a_delivered_assignment_is_the_room_s_reading(
    client: AsyncClient, ela: Ela, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``200`` with ``held`` and the end as a duration, and nothing written in the audit."""
    from datetime import timedelta

    from ela.executive.executor import Holding

    _, order, headers, _ = await taken(client, ela)
    # One instant for the test and for the route: the giro 48671698434 read the clock twice, a
    # second apart on the runner of ubuntu, and the duration came out one second short.
    instant = ela.clock.now()
    monkeypatch.setattr(type(ela.clock), "now", lambda _: instant)
    until = instant + timedelta(seconds=300)

    async def holding(*arguments: Any) -> Holding:
        return Holding(held=True, until=until)

    monkeypatch.setattr(ela.executor, "holding", holding)
    events = len(await ela.audit.read())
    answered = await client.post(
        "/nodes/work/renew", json={"assignment_id": order["assignment_id"]}, headers=headers
    )

    assert answered.status_code == 200, answered.text
    assert answered.json() == {
        "assignment_id": order["assignment_id"],
        "held": True,
        "seconds": int(ela.settings.core.assignment_ttl.total_seconds()),
        "ends_in": 300,
    }
    assert len(await ela.audit.read()) == events


async def test_the_announcement_of_a_node_makes_the_room_forget_its_pages(
    client: AsyncClient, ela: Ela, monkeypatch: pytest.MonkeyPatch
) -> None:
    """295: at ``PUT /nodes/me`` the Core forgets the pages held on that machine."""
    forgotten: list[Any] = []

    async def forget(machine: Any) -> None:
        forgotten.append(machine)

    monkeypatch.setattr(ela.pages, "forget", forget)
    device_id, headers = await a_node(client, ela)
    seen = await client.get("/nodes/me", headers=headers)
    from tests.api.test_nodes import DECLARATION

    announced = await client.put(
        "/nodes/me", json=DECLARATION, headers={**headers, "If-Match": seen.headers["ETag"]}
    )

    assert announced.status_code == 200, announced.text
    assert [str(one) for one in forgotten] == [device_id]


# ----------------------------------------------------------------------------------------
# Where the page of a task is, on the surfaces (M13.11, S4; ADR 0082; point 13)
# ----------------------------------------------------------------------------------------


async def test_the_task_says_on_which_node_its_page_is_and_until_when(
    client: AsyncClient, ela: Ela, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``GET /tasks/{id}``: the node by its name and the start of its id, and the end the room
    names; then «in use», with no end; and nothing for a task that holds no page."""
    from datetime import timedelta

    from ela.executive import PageOf

    task_id, _, _, node = await taken(client, ela)
    device = await ela.devices.get(node)
    until = ela.clock.now() + timedelta(seconds=300)
    said: list[PageOf | None] = [PageOf(node, until), PageOf(node, None, in_use=True), None]

    async def page_of(task: Any) -> PageOf | None:
        return said.pop(0)

    monkeypatch.setattr(ela.executor, "page_of", page_of)
    held = (await client.get(f"/tasks/{task_id}")).json()["page"]
    in_use = (await client.get(f"/tasks/{task_id}")).json()["page"]
    nothing = (await client.get(f"/tasks/{task_id}")).json()["page"]

    machine = f"{device.name} ({str(node)[:8]})"
    assert held == {
        "machine": machine,
        "until": until.isoformat().replace("+00:00", "Z"),
        "in_use": False,
    }
    assert in_use == {"machine": machine, "until": None, "in_use": True}
    assert nothing is None


async def test_a_node_is_said_by_its_name_or_by_the_start_of_its_id(
    client: AsyncClient, ela: Ela
) -> None:
    """The words of the question's ``machine``; the start of the id alone for a node the registry
    no longer knows; ``None`` for the Core."""
    from ela.api.devices import machine_said

    _, _, _, node = await taken(client, ela)
    device = await ela.devices.get(node)
    stranger = DeviceId(uuid4())

    assert await machine_said(ela, node) == f"{device.name} ({str(node)[:8]})"
    assert await machine_said(ela, stranger) == str(stranger)[:8]
    assert await machine_said(ela, None) is None


async def test_the_status_of_the_browser_says_on_which_node_a_page_waits(
    client: AsyncClient, ela: Ela, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``GET /browser``: a page held on a node names the node; one of the Core names none."""
    from ela.ports import WaitingPage

    task_id, _, _, node = await taken(client, ela)
    device = await ela.devices.get(node)

    async def waiting() -> tuple[WaitingPage, ...]:
        return (
            WaitingPage(task=TaskId(UUID(task_id)), profile=False, until=None, machine=node),
            WaitingPage(task=TaskId(UUID(task_id)), profile=True, until=None),
        )

    monkeypatch.setattr(ela.pages, "waiting", waiting)
    pages = (await client.get("/browser")).json()["waiting"]

    assert [one["machine"] for one in pages] == [f"{device.name} ({str(node)[:8]})", None]
