"""Every row of ``FAILURES`` raised through the real application (ADR 0023 §10).

``tests/docs/test_adr_composition.py`` proves the **table**: that the exceptions the app installs
are the ones the ADR documents, that every code is a code, that a base never sits above its own
subclass. It cannot prove the **response**, because a table is not an answer to a request. Until
M9.4 nothing did: a probe over every request ``tests/api`` and ``tests/cli`` make saw seven of the
eight codes come back and never ``already_exists``, and — worse — two of the codes are shared, so
seeing ``conflict`` said nothing about *which* of the three exceptions had produced it.

So each row gets a scenario **only that exception can reach**, driven through a real HTTP request
against a real ELA, and the assertion covers the status, the code and a fragment of the message
that no other exception writes. Where a scenario needs a state a caller cannot ask for, it is
prepared through ELA's own ports — the precedent is ``tamper_with_the_trail`` — never by mounting
a route that exists only here: a route invented for a test would prove that the test works.

Two rows cannot be reached and are declared instead of faked — :data:`ALREADY_EXISTS` since M9.4,
and :data:`NOT_USABLE` since M12.2b, which only a race reaches. Each says why today and what would
open it, and :data:`DECLARED` is what keeps the census closed.

M12.2 briefly had two more, and neither survived review. The cap of a renewal turned out to be
reachable with **settings a test chooses** rather than an hour of real seconds (below); and
``AssignmentRefusedError`` left ``FAILURES`` altogether — a refusal raised inside the walk, which
since M4.3b one ``run`` can produce, when the hour of a yes ends between its spend and the offer to
a node: declared in ADR 0090 §4, a 500 with nothing done, and no row. A declared row is an open door
until a test goes through it.
"""

from __future__ import annotations

import dataclasses
import html
import re
import tempfile
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any, Final

import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import text

from ela.api import create_app
from ela.api.app import FAILURES, NOT_YOUR_WORK
from ela.api.browser import BrowserRefusedError
from ela.api.console import BrowserOutOfReachError, PolicyOutOfReachError
from ela.api.console_projects import ProjectOutOfReachError
from ela.api.errors import (
    DatabaseUnavailableError,
    RevisionRequiredError,
    TaskAlreadyRunningError,
)
from ela.api.memory import MemoryNotLocalError
from ela.api.policies import (
    PolicyNotLiveError,
    PolicyPreviewChangedError,
    PolicyWouldNotStartError,
)
from ela.api.projects import ProjectRefusedError
from ela.api.security import surface_of
from ela.api.vault import VaultKeyNotLocalError, VaultRefusedError
from ela.audit.chain import AuditChainError
from ela.composition import Ela, build
from ela.devices import (
    LOCAL_DEVICE_ID,
    LOCAL_USER,
    LocalDeviceNotRevocableError,
)
from ela.domain import (
    AuthorizationId,
    CapabilityId,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    ProjectClosed,
    StepId,
    TaskId,
)
from ela.executive import (
    AssignmentAtCapError,
    AssignmentVoidError,
    DeliveryConflictError,
    ExecutorError,
    RunnerError,
    WorkNotYoursError,
)
from ela.memory import MemoryRefused
from ela.permissions import PolicyRefusedError, PolicyRequest, authorization_from_policy
from ela.ports import (
    AlreadyExistsError,
    ApprovalNotAnswerableError,
    AssignmentExpiredError,
    AssignmentNotUsableError,
    AuthorizationAlreadyRevokedError,
    EnrollmentRoleError,
    IdentityConflictError,
    NotFoundError,
    ProjectUnreadableError,
    QuestionAlreadyAnsweredError,
    QuestionWaitsNoMoreError,
    WireCode,
)
from ela.tasks.errors import GraphError, TaskError
from tests.api.guided import MAX_COST, Guided, Script, guided
from tests.api.support import (
    AUTHORIZED,
    BASE,
    BrokenRepository,
    echo_plan,
    note_plan,
    queued,
    served_paths,
    tamper_with_the_trail,
)
from tests.api.test_console_policies import FIELDS, a_console, posted
from tests.api.test_nodes import enrolled
from tests.api.test_nodes_work import ENVELOPE, taken
from tests.contracts.test_question_store import OPEN as OPEN_QUESTION


@dataclass(frozen=True, slots=True)
class Live:
    """A running ELA and a client that talks to it: what a scenario is handed."""

    client: AsyncClient
    ela: Ela
    app: FastAPI


Scenario = Callable[[Live], Awaitable[Response]]


@dataclass(frozen=True, slots=True)
class Raised:
    """One row of ``FAILURES``, and the scenario that makes the application raise it."""

    exception: type[Exception]
    method: str
    route: str
    status: int
    code: str
    message: str
    """A fragment of the message **only this exception** writes: the discriminator for the two
    codes three exceptions share."""
    scenario: Scenario


@dataclass(frozen=True, slots=True)
class Missing:
    """One ``(method, route, status)`` the probe of M9.4 found no test produced."""

    method: str
    route: str
    status: int
    scenario: Scenario


ALREADY_EXISTS = """
``AlreadyExistsError`` (409 ``already_exists``) cannot be reached through v0.1, and this says why
and what would change it — the row is declared, not faked (decision 3 of M9.4).

**Why not today.** Every id that can collide is minted by the server's ``IdGenerator``: task,
plan, task event, approval, authorization, execution result, audit event, device. The one id a
caller does choose is ``StepIn.id``, and a step is not a row with a key of its own — it lives
inside the plan it belongs to — so two steps with the same id are a plan that is not a graph
(422 ``invalid``), never a duplicate insert. There is therefore no request a client can make
twice and be told the second time that the thing already exists.

**What would open it.** A route that accepts an id **proposed by the caller**. The classic shape
is idempotency over an unreliable network: whoever calls generates the id of the request so that
repeating it cannot duplicate the effect, and the second call is answered ``409 already_exists``
instead of acting again. The day such a route exists, this row becomes observable and this
deferral expires.
"""

NOT_USABLE = """
``AssignmentNotUsableError`` (404 ``not_assigned``) is reached only by a race between two requests,
and no single request of this suite can build one.

**Why not today.** Until M12.2b its scenario was the renewal of an offer. Since M12.2b every way
work is not a node's — an id never minted, another node's, one no longer taken — passes one door,
``Assignments.mine``, which reads the row and refuses with ``WorkNotYoursError`` before anything is
written, for a delivery and a renewal alike; the renewal of an offer is that error now. What is left
for this row is the store's own refusal: the conditional ``UPDATE`` of a renewal touching no row
because the row moved *between* the door's read and the statement — a delivery of the same work,
which takes the task's lock that a renewal does not take (ADR 0038 §11). The answer is still the one
code and the one sentence; what the race skips is the door's ``DEVICE_REJECTED``. The statement and
the read that names the refusal are under contract in ``tests/contracts/test_assignment_store.py``.

**What would open it.** A seam between the door's read and the store's statement — a store a test
composes into a real ELA — or a renewal that takes the task's lock, which would turn the race into
a ``409 already_running`` and retire this row instead of observing it.
"""


# ----------------------------------------------------------------------------------------
# The scenarios: one per row, named for the reason it can only be that exception
# ----------------------------------------------------------------------------------------


async def a_task_that_was_never_created(live: Live) -> Response:
    return await live.client.get(f"/tasks/{uuid.uuid4()}")


async def an_answer_that_contradicts_the_one_already_recorded(live: Live) -> Response:
    task_id, approval_id = await waiting(live)
    await live.client.post(f"/tasks/{task_id}/approve", json={"approval_id": approval_id})
    return await live.client.post(f"/tasks/{task_id}/deny", json={"approval_id": approval_id})


async def a_second_answer_to_a_question_of_a_session(live: Live) -> Response:
    """The first is given by hand, in the store: the route would start the session."""
    project = await live.ela.projects.begin("una pagina", None)
    assert not isinstance(project, ErrorMetadata), project
    question = OPEN_QUESTION.model_copy(update={"project_id": project})
    await live.ela.questions.add(question)
    now = live.ela.clock.now()
    await live.ela.questions.record_answer(question.id, answer="a", answered_by="b", now=now)
    return await live.client.post(f"/questions/{question.id}/answer", json={"answer": "c"})


async def an_answer_to_a_question_of_a_project_that_is_closed(live: Live) -> Response:
    """The user closed the project while the question was open: it waits no more."""
    question = OPEN_QUESTION
    project = await live.ela.projects.begin("una pagina", None)
    assert not isinstance(project, ErrorMetadata), project
    await live.ela.questions.add(question.model_copy(update={"project_id": project}))
    await live.ela.projects.take(project, ProjectClosed(by=str(LOCAL_USER.id)), LOCAL_USER)
    return await live.client.post(f"/questions/{question.id}/answer", json={"answer": "c"})


async def a_trail_somebody_rewrote_under_the_triggers(live: Live) -> Response:
    await queued(live.client, echo_plan())
    await tamper_with_the_trail(live.ela)
    return await live.client.get("/audit/verify")


async def a_plan_whose_step_depends_on_itself(live: Live) -> Response:
    """Not a DAG, so not a plan: the caller has to change *what* it sent, not *when* (§10)."""
    plan = echo_plan()
    plan["steps"][0]["dependencies"] = [plan["steps"][0]["id"]]
    created = await live.client.post("/tasks", json={"text": "un piano circolare"})
    return await live.client.post(f"/tasks/{created.json()['id']}/plan", json=plan)


async def a_second_plan_for_a_task_that_already_has_one(live: Live) -> Response:
    """A state the task is not in: ``IllegalTransitionError``, which is a ``TaskError``."""
    task_id = await queued(live.client, echo_plan())
    return await live.client.post(f"/tasks/{task_id}/plan", json=echo_plan())


async def a_step_that_already_carries_two_results(live: Live) -> Response:
    """Only the executor counts the results of a step, and only it refuses a step that ran twice.

    The state is prepared through ``ela.results`` because no caller can ask for it: two settled
    results for one step is what a crash in the wrong place would leave, and the refusal is the
    executor's alone — the runner never looks, and the engine has no opinion about it.
    """
    task_id, _ = await waiting(live)
    step_id = (await live.client.get(f"/tasks/{task_id}")).json()["steps"][0]["id"]
    for _ in range(2):
        await live.ela.results.add(
            ExecutionResult(
                id=ExecutionId(live.ela.ids.new_uuid()),
                created_at=live.ela.clock.now(),
                capability_id=CapabilityId("workspace.write_note"),
                status=ExecutionStatus.SUCCEEDED,
                task_id=TaskId(uuid.UUID(task_id)),
                step_id=StepId(uuid.UUID(step_id)),
                tool_name="workspace-notes",
            )
        )
    approvals = (await live.client.get("/approvals")).json()
    await live.client.post(f"/tasks/{task_id}/approve", json={"approval_id": approvals[0]["id"]})
    return await live.client.post(f"/tasks/{task_id}/run")


async def a_run_of_a_task_that_has_no_plan_to_walk(live: Live) -> Response:
    """The runner refuses before the executor is ever called: the state, not the step."""
    created = await live.client.post("/tasks", json={"text": "senza piano"})
    return await live.client.post(f"/tasks/{created.json()['id']}/run")


async def a_second_run_while_the_first_is_still_walking(live: Live) -> Response:
    task_id = await queued(live.client, echo_plan())
    live.app.state.running.add(TaskId(uuid.UUID(task_id)))
    return await live.client.post(f"/tasks/{task_id}/run")


async def a_database_that_does_not_answer_health(live: Live) -> Response:
    """The only row that is not about a task at all, and the only 503."""
    broken = dataclasses.replace(live.ela, repository=BrokenRepository())  # type: ignore[arg-type]
    app = create_app(broken)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url=BASE, headers=AUTHORIZED
    ) as client:
        return await client.get("/health")


async def a_query_parameter_the_route_itself_refuses(live: Live) -> Response:
    """``limit=0`` never reaches the port: ``Query(ge=1)`` stops it at the edge of the route."""
    return await live.client.get("/audit", params={"limit": 0})


async def a_deadline_with_no_timezone_at_all(live: Live) -> Response:
    """``TaskCreate`` takes a naive datetime; the domain does not (ADR 0003 §4).

    The refusal is a pydantic ``ValidationError`` — a ``ValueError`` — raised while building the
    ``Task``, which is past the route's own validation: nothing else in v0.1 reaches that handler.
    """
    return await live.client.post(
        "/tasks", json={"text": "domani", "deadline": "2030-01-01T00:00:00"}
    )


DECLARATION = {"name": "pc", "os": "WINDOWS", "available_tools": ["core-echo"]}


async def a_node_credential(live: Live) -> dict[str, str]:
    """A node enrolled through the routes, as the header it speaks with (ADR 0037 §3)."""
    code = (await live.client.post("/nodes/enrollments", json={"privacy": "TRUSTED"})).json()
    born = (
        await live.client.post(
            "/nodes/enroll", json=DECLARATION, headers={"Authorization": f"Bearer {code['code']}"}
        )
    ).json()
    return {"Authorization": f"Bearer {born['device_id']}.{born['secret']}"}


async def a_companions_code_on_the_route_of_the_nodes(live: Live) -> Response:
    """M12.5 dec. C.5: a code minted for the iPhone, presented where nodes enrol.

    The one refusal of a code that is not the same ``401`` as a credential nobody knows: whoever
    presents it holds it already, and a companion's credential is never handed out in a body.
    """
    code = (
        await live.client.post(
            "/nodes/enrollments", json={"privacy": "TRUSTED", "role": "COMPANION"}
        )
    ).json()["code"]
    return await live.client.post(
        "/nodes/enroll", json=DECLARATION, headers={"Authorization": f"Bearer {code}"}
    )


async def an_announcement_at_a_revision_the_row_left(live: Live) -> Response:
    node = await a_node_credential(live)
    return await live.client.put("/nodes/me", json=DECLARATION, headers={**node, "If-Match": "0"})


async def an_announcement_that_names_no_revision(live: Live) -> Response:
    node = await a_node_credential(live)
    return await live.client.put("/nodes/me", json=DECLARATION, headers=node)


async def a_revocation_of_this_machine(live: Live) -> Response:
    return await live.client.post(f"/nodes/{LOCAL_DEVICE_ID}/revoke")


async def _delivery(
    live: Live, assignment_id: str, headers: dict[str, str], **envelope: object
) -> Response:
    return await live.client.post(
        "/nodes/work/result",
        json={"assignment_id": assignment_id, **ENVELOPE, **envelope},
        headers=headers,
    )


async def a_delivery_after_the_work_was_cut_short(live: Live) -> Response:
    """The revocation brings the expiry to ``now`` (D17), so a late delivery needs no waiting."""
    _, order, headers, device_id = await taken(live.client, live.ela)
    await live.ela.assignments.cut_short(device_id)
    return await _delivery(live, order["assignment_id"], headers)


async def a_delivery_for_a_step_no_longer_running(live: Live) -> Response:
    """The node was working while its step was closed: what it brings has nowhere to go (§12).

    Until M6.3c a task the user stopped was enough. Since then the delivery of work taken before
    the stop is accepted — the envelope was the point of no return (ADR 0054 §9) —, and the void
    is for a step that is no longer RUNNING."""
    task_id, order, headers, _ = await taken(live.client, live.ela)
    await live.client.post(f"/tasks/{task_id}/cancel", json={"reason": "non mi serve più"})
    step = order["decision"]["step_id"]
    await live.ela.engine.stop_step(TaskId(uuid.UUID(task_id)), StepId(uuid.UUID(step)), reason="x")
    return await _delivery(live, order["assignment_id"], headers)


async def a_delivery_of_work_the_core_never_minted(live: Live) -> Response:
    """An id nobody handed out — answered exactly as another node's work is (``NOT_YOUR_WORK``)."""
    _, _, headers, _ = await taken(live.client, live.ela)
    return await _delivery(live, str(uuid.uuid4()), headers)


async def a_renewal_of_work_already_at_its_cap(live: Live) -> Response:
    """The cap of a renewal, reached by **settings this test chose** rather than by waiting an hour.

    ``min(now + ttl, claimed_at + max)`` cannot move the deadline when the cap equals the TTL, so
    the *first* renewal is already at it. The scenario builds a second ELA over the same database
    with those settings — the thing M12.2 first declared unreachable and then found it was not. A
    patched clock was the other road and the wrong one: the point of this file is that a real
    request gets a real answer.
    """
    core = live.ela.settings.core.model_copy(
        update={"assignment_ttl_seconds": 120, "assignment_max_seconds": 120}
    )
    capped = await build(live.ela.settings.model_copy(update={"core": core}), power=live.ela.power)
    try:
        app = create_app(capped)
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=BASE, headers=AUTHORIZED
        ) as client:
            tools = [tool.name for tool in capped.tools.tools()]
            _, node = await enrolled(client, "TRUSTED", available_tools=tools)
            await client.post(
                "/nodes/heartbeat", json={"status": "IDLE", "power_source": "AC"}, headers=node
            )
            task_id = await queued(client, echo_plan(), privacy="TRUSTED")
            walked = await client.post(f"/tasks/{task_id}/run")
            assert walked.json()["outcome"] == "assigned", walked.text
            order = (await client.post("/nodes/work", headers=node)).json()
            return await client.post(
                "/nodes/work/renew",
                json={"assignment_id": order["assignment_id"]},
                headers=node,
            )
    finally:
        await capped.aclose()


async def a_second_envelope_for_work_already_delivered(live: Live) -> Response:
    """Two different claims about what happened: the first one stands (§12)."""
    _, order, headers, _ = await taken(live.client, live.ela)
    await _delivery(live, order["assignment_id"], headers)
    return await _delivery(live, order["assignment_id"], headers, output={"message": "altro"})


# ----------------------------------------------------------------------------------------
# The policies of §59 (M13.12, ADR 0062)
# ----------------------------------------------------------------------------------------

POLICY: Final[dict[str, Any]] = {
    "capability": "browser.guided",
    "scope": ["www.youtube.com"],
    "limits": {"max_cost_usd": MAX_COST, "looks": "10", "seconds": "600"},
    "days": 1,
}


@asynccontextmanager
async def a_guided_ela() -> AsyncIterator[Guided]:
    """The ELA of ``tests/api/guided.py``, with **settings this file chooses**, as the cap of a
    renewal's: the birth of a policy passes through the tool's prospect, which needs the cap, the
    key and the sites — and the ELA a scenario is handed declares none of the three."""
    with pytest.MonkeyPatch.context() as monkeypatch, tempfile.TemporaryDirectory() as tmp:
        async with guided(monkeypatch, Path(tmp), Script([])) as g:
            yield g


async def a_policy_on_a_site_nobody_declared(live: Live) -> Response:
    """The pure checks refuse before the tool is asked: the ELA handed here declares no site."""
    return await live.client.post(
        "/policies/preview", json={**POLICY, "scope": ["www.youtube.com"]}
    )


async def a_policy_that_could_not_pay_one_call(live: Live) -> Response:
    """«Partirebbe» (decision 7): the tool's own refusal, with its code first."""
    async with a_guided_ela() as g:
        return await g.client.post(
            "/policies/preview",
            json={**POLICY, "limits": {**POLICY["limits"], "max_cost_usd": "0.004"}},
        )


async def a_confirmation_that_names_another_model(live: Live) -> Response:
    async with a_guided_ela() as g:
        return await g.client.post("/policies", json={**POLICY, "model": "claude-sonnet-5-6"})


async def a_revocation_of_a_policy_that_expired(live: Live) -> Response:
    """A policy born two days ago for one day, prepared through ELA's own port — the clock of a
    request cannot be asked to wait a day."""
    async with a_guided_ela() as g:
        ended = authorization_from_policy(
            PolicyRequest(
                capability_id=POLICY["capability"],
                scope=tuple(POLICY["scope"]),
                limits=POLICY["limits"],
                days=1,
            ),
            catalogue=g.ela.capabilities,
            granted_by="tommaso",
            now=g.ela.clock.now() - timedelta(days=2),
            authorization_id=AuthorizationId(g.ela.ids.new_uuid()),
        )
        await g.ela.authorizations.grant(ended)
        return await g.client.post(f"/policies/{ended.id}/revoke")


async def a_second_revocation_of_the_same_policy(live: Live) -> Response:
    """Written once: the second is the store's own answer, with the instant of the first."""
    async with a_guided_ela() as g:
        shown = (await g.client.post("/policies/preview", json=POLICY)).json()
        made = (await g.client.post("/policies", json={**POLICY, "model": shown["model"]})).json()
        await g.client.post(f"/policies/{made['id']}/revoke")
        return await g.client.post(f"/policies/{made['id']}/revoke")


async def a_creation_from_a_console_that_cannot_see_the_sites(live: Live) -> Response:
    """Decision 18: a console on the tailnet, under ``TRUSTED``, does not create."""
    async with a_guided_ela() as g, a_console(g, away=True) as console:
        return await posted(console, "/console/policies/preview", FIELDS)


async def a_window_asked_from_a_console_that_is_not_at_the_mac(live: Live) -> Response:
    """M13.9: what opens on the Mac's screen is asked at the Mac — a console on the tailnet turns
    no switch."""
    async with a_guided_ela() as g, a_console(g, away=True) as console:
        return await posted(console, "/console/browser/window", [("shown", "1")])


async def a_project_begun_from_a_console_that_is_not_at_the_mac(live: Live) -> Response:
    """M14.7: a work is begun where ELA is — a console on the tailnet sees, answers and stops."""
    async with a_guided_ela() as g, a_console(g, away=True) as console:
        return await posted(console, "/console/projects", [("phrase", "una pagina")])


async def a_lock_of_a_vault_whose_program_nobody_declared(live: Live) -> Response:
    """The door's own refusal, through the route: nothing to launch, and the route says that the
    key — had there been one — is not held."""
    return await live.client.post("/vault/lock")


async def a_key_of_the_vault_from_a_socket_that_is_not_this_machine_s(live: Live) -> Response:
    """The client of this suite dials a name, not loopback: the key is refused and never tried."""
    return await live.client.post("/vault/session", json={"key": "a key nobody tries"})


async def a_window_on_a_site_nobody_declared(live: Live) -> Response:
    """Refused before the profile is looked at, so on every machine: where ELA opens the window
    is a declared site, or nowhere."""
    return await live.client.post("/browser/open", json={"site": "altrove.example"})


async def a_project_written_by_a_newer_ela(live: Live) -> Response:
    """One of its facts is of a kind this ELA does not know."""
    born = (await live.client.post("/projects", json={"phrase": "una pagina"})).json()["id"]
    assert (await live.client.post(f"/projects/{born}/stop")).status_code == 200
    async with live.ela.database.begin() as raw:
        await raw.execute(text('UPDATE project_events SET fact = \'{"kind": "BELL_RANG"}\''))
    return await live.client.get(f"/projects/{born}")


async def a_stop_of_a_project_that_is_stopped(live: Live) -> Response:
    """No model was chosen, so no session of it ever begins on any machine."""
    born = await live.client.post("/projects", json={"phrase": "una pagina"})
    path = f"/projects/{born.json()['id']}/stop"
    assert (await live.client.post(path)).status_code == 200
    return await live.client.post(path)


async def a_search_in_a_memory_that_is_not_born_yet(live: Live) -> Response:
    """It is born at the first gesture of the person, and this is not one."""
    return await live.client.post("/memory/search", json={"words": "mare"})


async def a_folder_opened_from_a_socket_that_is_not_this_machine_s(live: Live) -> Response:
    """The client of this suite dials a name, not loopback: the folder is on another screen."""
    return await live.client.post("/memory/open")


RAISED: tuple[Raised, ...] = (
    Raised(
        NotFoundError,
        "GET",
        "/tasks/{task_id}",
        404,
        "not_found",
        "task",
        a_task_that_was_never_created,
    ),
    Raised(
        ApprovalNotAnswerableError,
        "POST",
        "/tasks/{task_id}/deny",
        409,
        "not_answerable",
        "already GRANTED",
        an_answer_that_contradicts_the_one_already_recorded,
    ),
    Raised(
        QuestionAlreadyAnsweredError,
        "POST",
        "/questions/{question_id}/answer",
        409,
        "not_answerable",
        "already has its answer",
        a_second_answer_to_a_question_of_a_session,
    ),
    Raised(
        QuestionWaitsNoMoreError,
        "POST",
        "/questions/{question_id}/answer",
        409,
        "not_answerable",
        "waits no more",
        an_answer_to_a_question_of_a_project_that_is_closed,
    ),
    Raised(
        AuditChainError,
        "GET",
        "/audit/verify",
        409,
        "tampered",
        "ALTERED_ROW",
        a_trail_somebody_rewrote_under_the_triggers,
    ),
    Raised(
        EnrollmentRoleError,
        "POST",
        "/nodes/enroll",
        422,
        "invalid",
        "issued for a COMPANION",
        a_companions_code_on_the_route_of_the_nodes,
    ),
    Raised(
        GraphError,
        "POST",
        "/tasks/{task_id}/plan",
        422,
        "invalid",
        "cyclic dependency between steps",
        a_plan_whose_step_depends_on_itself,
    ),
    Raised(
        TaskError,
        "POST",
        "/tasks/{task_id}/plan",
        409,
        "conflict",
        "the task already has plan",
        a_second_plan_for_a_task_that_already_has_one,
    ),
    Raised(
        ExecutorError,
        "POST",
        "/tasks/{task_id}/run",
        409,
        "conflict",
        "a step runs once",
        a_step_that_already_carries_two_results,
    ),
    Raised(
        RunnerError,
        "POST",
        "/tasks/{task_id}/run",
        409,
        "conflict",
        "a plan is walked from QUEUED or EXECUTING",
        a_run_of_a_task_that_has_no_plan_to_walk,
    ),
    Raised(
        TaskAlreadyRunningError,
        "POST",
        "/tasks/{task_id}/run",
        409,
        "already_running",
        "already running",
        a_second_run_while_the_first_is_still_walking,
    ),
    Raised(
        DatabaseUnavailableError,
        "GET",
        "/health",
        503,
        "database_unavailable",
        "database",
        a_database_that_does_not_answer_health,
    ),
    Raised(
        RequestValidationError,
        "GET",
        "/audit",
        422,
        "invalid",
        "query.limit: Input should be greater than or equal to 1",
        a_query_parameter_the_route_itself_refuses,
    ),
    Raised(
        ValueError,
        "POST",
        "/tasks",
        422,
        "invalid",
        "timezone-aware",
        a_deadline_with_no_timezone_at_all,
    ),
    Raised(
        IdentityConflictError,
        "PUT",
        "/nodes/me",
        412,
        "identity_conflict",
        "two processes claim to be it",
        an_announcement_at_a_revision_the_row_left,
    ),
    Raised(
        LocalDeviceNotRevocableError,
        "POST",
        "/nodes/{device_id}/revoke",
        409,
        "not_revocable",
        "cannot be revoked",
        a_revocation_of_this_machine,
    ),
    Raised(
        RevisionRequiredError,
        "PUT",
        "/nodes/me",
        428,
        "revision_required",
        "If-Match",
        an_announcement_that_names_no_revision,
    ),
    Raised(
        AssignmentExpiredError,
        "POST",
        "/nodes/work/result",
        410,
        "assignment.expired",
        "it expired at",
        a_delivery_after_the_work_was_cut_short,
    ),
    Raised(
        AssignmentVoidError,
        "POST",
        "/nodes/work/result",
        410,
        "assignment.void",
        "nothing left to deliver into",
        a_delivery_for_a_step_no_longer_running,
    ),
    Raised(
        WorkNotYoursError,
        "POST",
        "/nodes/work/result",
        404,
        "not_assigned",
        NOT_YOUR_WORK,
        a_delivery_of_work_the_core_never_minted,
    ),
    Raised(
        DeliveryConflictError,
        "POST",
        "/nodes/work/result",
        409,
        "delivery.conflict",
        "already delivered with another envelope",
        a_second_envelope_for_work_already_delivered,
    ),
    Raised(
        AssignmentAtCapError,
        "POST",
        "/nodes/work/renew",
        409,
        "assignment.at_cap",
        "is at its cap",
        a_renewal_of_work_already_at_its_cap,
    ),
    Raised(
        PolicyRefusedError,
        "POST",
        "/policies/preview",
        422,
        "policy.refused",
        "the scope of a policy of",
        a_policy_on_a_site_nobody_declared,
    ),
    Raised(
        PolicyWouldNotStartError,
        "POST",
        "/policies/preview",
        422,
        "policy.would_not_start",
        "0.004 USD is below the worst case of one call",
        a_policy_that_could_not_pay_one_call,
    ),
    Raised(
        PolicyPreviewChangedError,
        "POST",
        "/policies",
        409,
        "policy.preview_changed",
        "the preview named",
        a_confirmation_that_names_another_model,
    ),
    Raised(
        PolicyNotLiveError,
        "POST",
        "/policies/{policy_id}/revoke",
        409,
        "policy.not_live",
        "expired at",
        a_revocation_of_a_policy_that_expired,
    ),
    Raised(
        AuthorizationAlreadyRevokedError,
        "POST",
        "/policies/{policy_id}/revoke",
        409,
        "policy.not_live",
        "was already revoked at",
        a_second_revocation_of_the_same_policy,
    ),
    Raised(
        PolicyOutOfReachError,
        "POST",
        "/console/policies/preview",
        409,
        "not_answerable",
        "restano sul Mac",
        a_creation_from_a_console_that_cannot_see_the_sites,
    ),
    Raised(
        BrowserOutOfReachError,
        "POST",
        "/console/browser/window",
        409,
        "not_answerable",
        "si usano dal Mac",
        a_window_asked_from_a_console_that_is_not_at_the_mac,
    ),
    Raised(
        ProjectOutOfReachError,
        "POST",
        "/console/projects",
        409,
        "not_answerable",
        "si danno dal Mac",
        a_project_begun_from_a_console_that_is_not_at_the_mac,
    ),
    Raised(
        VaultRefusedError,
        "POST",
        "/vault/lock",
        409,
        "vault.refused",
        "ELA forgot the key",
        a_lock_of_a_vault_whose_program_nobody_declared,
    ),
    Raised(
        VaultKeyNotLocalError,
        "POST",
        "/vault/session",
        403,
        "vault.refused",
        "only from this machine",
        a_key_of_the_vault_from_a_socket_that_is_not_this_machine_s,
    ),
    Raised(
        BrowserRefusedError,
        "POST",
        "/browser/open",
        409,
        "browser.refused",
        "browser.site_undeclared",
        a_window_on_a_site_nobody_declared,
    ),
    Raised(
        ProjectRefusedError,
        "POST",
        "/projects/{project}/stop",
        409,
        "project.refused",
        "project.not_now",
        a_stop_of_a_project_that_is_stopped,
    ),
    Raised(
        ProjectUnreadableError,
        "GET",
        "/projects/{project}",
        409,
        "project.refused",
        "project.unreadable",
        a_project_written_by_a_newer_ela,
    ),
    Raised(
        MemoryRefused,
        "POST",
        "/memory/search",
        409,
        "memory.refused",
        "non ha ancora una memoria",
        a_search_in_a_memory_that_is_not_born_yet,
    ),
    Raised(
        MemoryNotLocalError,
        "POST",
        "/memory/open",
        403,
        "memory.refused",
        "si apre dal Mac",
        a_folder_opened_from_a_socket_that_is_not_this_machine_s,
    ),
)


async def waiting(live: Live) -> tuple[str, str]:
    """A task stopped on a request for consent, and the id of the request."""
    task_id = await queued(live.client, note_plan())
    await live.client.post(f"/tasks/{task_id}/run")
    pending = (await live.client.get("/approvals")).json()
    assert len(pending) == 1
    return task_id, pending[0]["id"]


@pytest.fixture
def live(client: AsyncClient, ela: Ela, app: FastAPI) -> Live:
    return Live(client, ela, app)


@pytest.mark.parametrize("row", RAISED, ids=lambda row: row.exception.__name__)
async def test_every_failure_of_the_table_is_answered_that_way_by_the_application(
    row: Raised, live: Live
) -> None:
    response = await row.scenario(live)

    assert response.status_code == row.status, response.text
    code, message = told(response)
    assert code == row.code
    assert row.message in message, message


REFUSED_PAGE: Final = re.compile(
    r'<p class="ela-eyebrow">(?P<code>[^<]*)</p>\s*<p class="ela-body">(?P<message>[^<]*)</p>'
)
"""The two lines of ``refused.html`` that carry the failure: the code, then the sentence."""


def told(response: Response) -> tuple[str, str]:
    """The code and the sentence of a refusal, as its ground writes them: the JSON of the API, or —
    under the prefix of a surface — the page the same failure becomes, with the same status and the
    same sentence (dec. D of ``_handler``). M13.12 brought the first row only a page reaches: a
    console that cannot see the sites of a policy."""
    if surface_of(response.request.url.path) is None:
        body = response.json()
        # The one third key (M13.11, ADR 0080, revising ADR 0023 §10): the cap's ``409`` says
        # whether the task has ended — rewritten openly from «two keys, always».
        keys = {"code", "message"}
        if body.get("error", {}).get("code") == WireCode.ASSIGNMENT_AT_CAP.value:
            keys = {"code", "message", "stopped"}
            assert isinstance(body["error"]["stopped"], bool)
        assert set(body) == {"error"} and set(body["error"]) == keys
        return body["error"]["code"], body["error"]["message"]
    found = REFUSED_PAGE.search(response.text)
    assert found is not None, response.text
    return html.unescape(found["code"]), html.unescape(found["message"])


DECLARED: dict[type[Exception], str] = {
    AlreadyExistsError: ALREADY_EXISTS,
    AssignmentNotUsableError: NOT_USABLE,
}
"""The rows no request of this suite can reach, each with its own reason and its own expiry.

One from M9.4 to M12.2b. M12.2 added two and then took them back: the cap of a renewal is observed
below, against an ELA whose settings this file chooses, and the refusal of ``assign`` left
``FAILURES`` instead of being declared — a row **nothing** can reach is not a defence.

M12.2b adds one, and it is not that case: a race reaches it in production — a renewal, which takes
no lock, against a delivery of the same work — and without the row the answer to that race would
not be the one sentence of work that is not yours. It is declared because one request cannot
interleave with another, not because nothing can.
"""


def test_every_row_of_failures_is_observed_or_declared() -> None:
    """The closed world: a row added to ``FAILURES`` without a scenario or a reason fails here."""
    observed = {row.exception for row in RAISED}
    assert observed | set(DECLARED) == {failure.exception for failure in FAILURES}
    assert not observed & set(DECLARED)
    assert len(RAISED) == len(FAILURES) - len(DECLARED)


@pytest.mark.parametrize("declared", list(DECLARED), ids=lambda one: one.__name__)
def test_every_unreachable_row_says_why_today_and_what_would_open_it_tomorrow(
    declared: type[Exception],
) -> None:
    """Declared, not faked (decision 3): every deferral carries its own expiry condition, and
    names where the behaviour *is* tested so the row is not an excuse for a hole."""
    reason = DECLARED[declared]

    assert "**Why not today.**" in reason and "**What would open it.**" in reason
    assert "tests/" in reason or "IdGenerator" in reason


def test_the_row_that_was_unreachable_before_the_work_protocol_still_says_its_own_why() -> None:
    assert "IdGenerator" in ALREADY_EXISTS
    assert "StepIn.id" in ALREADY_EXISTS  # the one id a caller chooses, and why it does not count
    assert "idempotency" in ALREADY_EXISTS


def test_the_row_only_a_race_reaches_names_the_door_and_the_race() -> None:
    """M12.2b: the reason stays true only while the door exists and the renewal takes no lock."""
    assert "Assignments.mine" in NOT_USABLE
    assert "lock" in NOT_USABLE
    assert "tests/contracts/test_assignment_store.py" in NOT_USABLE


# ----------------------------------------------------------------------------------------
# The seven statuses no test produced (the probe of M9.4)
# ----------------------------------------------------------------------------------------


async def a_plan_sent_to_a_task_that_does_not_exist(live: Live) -> Response:
    return await live.client.post(f"/tasks/{uuid.uuid4()}/plan", json=echo_plan())


async def a_run_asked_of_a_task_that_does_not_exist(live: Live) -> Response:
    return await live.client.post(f"/tasks/{uuid.uuid4()}/run")


async def a_no_to_a_request_that_does_not_exist(live: Live) -> Response:
    return await live.client.post(
        f"/tasks/{uuid.uuid4()}/deny", json={"approval_id": str(uuid.uuid4())}
    )


async def a_stop_asked_of_a_task_that_does_not_exist(live: Live) -> Response:
    return await live.client.post(f"/tasks/{uuid.uuid4()}/cancel", json={})


async def a_stop_asked_of_a_task_that_has_already_finished(live: Live) -> Response:
    """Stopping is the user's (§65), and a task that is done cannot be stopped.

    Not a *second* cancel: that one is idempotent and answers 200 with the task as it stands —
    asking twice for something that already happened is not a conflict. What has no answer is
    stopping something that finished on its own.
    """
    task_id = await queued(live.client, echo_plan())
    walked = await live.client.post(f"/tasks/{task_id}/run")
    assert walked.json()["task"]["state"] == "COMPLETED", walked.text
    return await live.client.post(f"/tasks/{task_id}/cancel", json={"reason": "troppo tardi"})


async def a_task_id_that_is_not_a_uuid(live: Live) -> Response:
    return await live.client.get("/tasks/non-e-un-uuid")


async def results_asked_for_an_id_that_is_not_a_uuid(live: Live) -> Response:
    return await live.client.get("/tasks/non-e-un-uuid/results")


MISSING: tuple[Missing, ...] = (
    Missing("POST", "/tasks/{task_id}/plan", 404, a_plan_sent_to_a_task_that_does_not_exist),
    Missing("POST", "/tasks/{task_id}/run", 404, a_run_asked_of_a_task_that_does_not_exist),
    Missing("POST", "/tasks/{task_id}/deny", 404, a_no_to_a_request_that_does_not_exist),
    Missing("POST", "/tasks/{task_id}/cancel", 404, a_stop_asked_of_a_task_that_does_not_exist),
    Missing(
        "POST", "/tasks/{task_id}/cancel", 409, a_stop_asked_of_a_task_that_has_already_finished
    ),
    Missing("GET", "/tasks/{task_id}", 422, a_task_id_that_is_not_a_uuid),
    Missing("GET", "/tasks/{task_id}/results", 422, results_asked_for_an_id_that_is_not_a_uuid),
)
"""The seven ``(method, route, status)`` a probe over every request ``tests/api`` and
``tests/cli`` make found nobody producing (M9.4). Four routes answered no 404 at all, ``cancel``
answered nothing but 200, and the two routes that take an id in the path had never been given a
malformed one — the shape of hole a suite grown by feature leaves: the happy path of each route
and the refusals somebody happened to think of."""


@pytest.mark.parametrize(
    "hole", MISSING, ids=lambda hole: f"{hole.method} {hole.route} -> {hole.status}"
)
async def test_the_statuses_no_test_used_to_produce(hole: Missing, live: Live) -> None:
    response = await hole.scenario(live)

    assert response.status_code == hole.status, response.text
    assert set(response.json()["error"]) == {"code", "message"}


def test_every_route_the_two_tables_name_is_a_route_the_application_serves(app: FastAPI) -> None:
    """A renamed route leaves the tables naming something nobody serves: caught here.

    Both tables carry the ``(method, route)`` they exercise, and neither can go stale quietly —
    which is the difference between a list of expectations and a list of intentions.
    """
    served = set(served_paths(app))
    named = {(row.method, row.route) for row in RAISED} | {
        (hole.method, hole.route) for hole in MISSING
    }
    assert named <= served, named - served


TOLD_APART = (
    "conflict",
    "invalid",
    "memory.refused",
    "not_answerable",
    "policy.not_live",
    "project.refused",
    "vault.refused",
)
"""The shared codes whose rows must be distinguishable by their message. M13.12 adds two: a
console that cannot see the sites of a policy does not answer its preview, as one that cannot see
a task does not answer its question; and a policy no longer live is either ended or revoked
already, the store's own refusal. M13.9 adds one: the vault that refused, and the key that was
never tried because it did not come from this machine. M14.7 adds one: what cannot be asked of a
project now, and a project this ELA cannot read, each with its own code as the first word. M15.4
adds one: what the memory refuses, and its folder asked from another machine."""
SAID_THE_SAME_WAY = ("not_assigned",)
"""And the one whose rows must **not** be (M12.2, ADR 0038 §12).

Work the Core never minted, work of another node and work no longer taken share the status *and the
sentence*, because a node that could tell them apart could map the assignments of the others — the
reason ADR 0023 §7 answers ``401`` and not ``404`` to a path that does not exist. The audit keeps
the difference, where the user reads and nodes do not.
"""


def test_the_shared_codes_are_told_apart_by_something_other_than_the_code() -> None:
    """``conflict`` is three exceptions and ``invalid`` is three others (ADR 0023 §10).

    A caller branches on the code, and that is the point of the code — but a *test* that only
    checked status and code would pass with the wrong exception raised, and would go on passing
    if two of the three stopped happening entirely. So every row of a shared code carries a
    fragment of the message that only it writes, and this is what keeps those fragments from
    quietly becoming the same string.

    Counted on the table and not on the scenarios since M12.2b: a code is shared by the rows that
    answer with it, observed or declared — ``not_assigned`` has one row a request reaches and one
    only a race does. Every row of a code told apart must still be observed.
    """
    shared = [code for code in {failure.code for failure in FAILURES} if _rows_with(code) > 1]
    assert sorted(shared) == sorted(TOLD_APART + SAID_THE_SAME_WAY)
    for code in TOLD_APART:
        fragments = [row.message for row in RAISED if row.code == code]
        assert len(fragments) == _rows_with(code), code
        assert len(set(fragments)) == len(fragments), code
        for one in fragments:
            assert sum(one in other for other in fragments) == 1, one


def test_the_refusals_of_the_work_are_said_the_same_way_on_purpose() -> None:
    """The exception to the rule above, and the only one: a node learns nothing from *which* way
    the work is not its own. Both rows carry the overriding sentence of ``FAILURES`` itself, so the
    day somebody gives one of them a message of its own, this fails. The row a request reaches is
    observed saying it here; the three ways of a delivery and of a renewal are observed saying it
    in ``tests/api/test_nodes_work.py`` (M12.2b)."""
    for code in SAID_THE_SAME_WAY:
        assert _rows_with(code) > 1
        assert {row.message for row in RAISED if row.code == code} == {NOT_YOUR_WORK}
        overriding = {failure.message for failure in FAILURES if failure.code == code}
        assert overriding == {NOT_YOUR_WORK}


def _rows_with(code: str) -> int:
    return sum(failure.code == code for failure in FAILURES)
