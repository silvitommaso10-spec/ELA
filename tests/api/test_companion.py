"""The pages of the iPhone (M12.5; ADR 0043): who gets in, what they see, and what a "yes" does.

What is proved here is not "the page renders": it is the four rules of dec. C.3, the ceiling of
dec. F.2, and the order of dec. H1 — the three places where a page of ELA could quietly become
something the user did not agree to. The browser itself is not here (ADR 0038 §18): a cookie in
``httpx`` is not Safari, and the hand test on the iPhone is what says the rest.
"""

from __future__ import annotations

import dataclasses
import html
import re
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ela.api import create_app
from ela.api.companion import (
    HALT_PHRASES,
    IDLE,
    SHOWN,
    WAITING_APPROVAL,
    WORKING,
    _pairs,
    may_see,
    presence,
    terms,
)
from ela.api.pages import CONTENT_SECURITY_POLICY, STYLESHEETS
from ela.api.schemas import ApprovalOut
from ela.api.security import COMPANION_COOKIE, COMPANION_HOME, COMPANION_ROUTES, Identity, Kind
from ela.composition import Ela
from ela.devices import NodeEnrollment
from ela.domain import (
    Approval,
    ApprovalId,
    ApprovalStatus,
    AuditEventType,
    DeviceRole,
    Halt,
    PrivacyLevel,
    StepId,
    TaskId,
    TaskState,
)
from ela.executive import UNSEEN
from ela.executive.standing import State
from ela.permissions import SINGLE_USE
from ela.ports import EnrollmentExpiredError
from ela.tasks.ending import REASONED
from ela.tasks.state_machine import TERMINAL_STATES
from ela.tools import ASSERTED_CREATES, OVERWRITES, READS
from tests.api.support import (
    BASE,
    Clocked,
    NoListOfEveryTask,
    echo_plan,
    ended,
    note_plan,
    outside_the_block,
    queued,
)

ORIGIN = {"Origin": BASE}
"""What a browser sends on a ``POST``, and what every page of ELA answers to (dec. C.1)."""
DECLARED = {"name": "iPhone", "os": "IOS"}
OTHER_ORIGIN = {"Origin": "http://altrove"}


async def code_for(client: AsyncClient, role: str = "COMPANION") -> str:
    """A one-shot code minted by the Core, for the role the user chose (dec. C.5)."""
    minted = await client.post("/nodes/enrollments", json={"privacy": "TRUSTED", "role": role})
    assert minted.status_code == 201, minted.text
    code: str = minted.json()["code"]
    return code


@pytest.fixture
async def browser(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A browser: no header, and whatever cookies ELA gave it."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as opened:
        yield opened


@pytest.fixture
async def phone(browser: AsyncClient, client: AsyncClient) -> AsyncClient:
    """A browser that enrolled: from here on it carries the cookie, as Safari would."""
    answered = await browser.post(
        "/companion/enroll",
        data={"code": await code_for(client), **DECLARED},
        headers=ORIGIN,
    )
    assert answered.status_code == 303, answered.text
    return browser


# ----------------------------------------------------------------------------------------
# C.5 — a code is worth one route, and a refused code is not spent
# ----------------------------------------------------------------------------------------


async def test_the_browser_enrols_and_leaves_with_a_cookie_that_says_lax(
    browser: AsyncClient, client: AsyncClient
) -> None:
    """Dec. C.1, measured: ``Lax`` and not ``Strict``, ``HttpOnly``, the path of the pages, 400
    days, and no ``Secure`` — which Safari would accept on ``http`` only for the loopback."""
    answered = await browser.post(
        "/companion/enroll", data={"code": await code_for(client), **DECLARED}, headers=ORIGIN
    )

    assert answered.status_code == 303
    assert answered.headers["Location"] == "/companion/"
    cookie = answered.headers["set-cookie"]
    assert cookie.startswith(f"{COMPANION_COOKIE}=")
    assert "SameSite=Lax" in cookie and "Strict" not in cookie
    assert "HttpOnly" in cookie and "Secure" not in cookie
    assert "Path=/companion;" in cookie and "Max-Age=34560000" in cookie
    assert "Path=/companion/" not in cookie, "a cookie at /companion/ never reaches /companion"


async def test_the_row_of_a_companion_says_what_it_is_and_declares_nothing_else(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """Dec. A: the role is the code's, the declared half is a name and ``IOS``, and no tool."""
    rows = (await client.get("/devices")).json()
    companion = next(one for one in rows if one["role"] == DeviceRole.COMPANION.value)

    assert (companion["name"], companion["os"]) == ("iPhone", "IOS")
    assert companion["available_tools"] == [] and companion["capabilities"] == []
    assert companion["available"] is False


@pytest.mark.parametrize(
    ("role", "route", "status"),
    [
        ("WORKER", "/nodes/enroll", 201),
        ("COMPANION", "/nodes/enroll", 422),
        ("COMPANION", "/companion/enroll", 303),
        ("WORKER", "/companion/enroll", 422),
    ],
    ids=["a worker where nodes enrol", "a companion there", "a companion here", "a worker here"],
)
async def test_the_table_of_c5_is_what_the_two_routes_answer(
    role: str, route: str, status: int, browser: AsyncClient, client: AsyncClient
) -> None:
    """One code, one route, and the two refusals are ``422``: whoever holds a code that exists
    already knows they hold it, so what they are told is the thing they can act on."""
    code = await code_for(client, role)

    if route == "/nodes/enroll":
        answered = await client.post(
            route, json={"name": "pc", "os": "WINDOWS"}, headers={"Authorization": f"Bearer {code}"}
        )
    else:
        answered = await browser.post(route, data={"code": code, **DECLARED}, headers=ORIGIN)

    assert answered.status_code == status, answered.text


async def test_a_code_refused_for_its_role_is_not_spent(
    browser: AsyncClient, client: AsyncClient
) -> None:
    """Dec. C.5: the role is a condition of the statement that spends the code, so the user who
    pasted it in the wrong place has lost nothing — the same code still works where it belongs."""
    code = await code_for(client)

    refused = await client.post(
        "/nodes/enroll",
        json={"name": "pc", "os": "WINDOWS"},
        headers={"Authorization": f"Bearer {code}"},
    )
    assert refused.status_code == 422

    answered = await browser.post(
        "/companion/enroll", data={"code": code, **DECLARED}, headers=ORIGIN
    )
    assert answered.status_code == 303


@pytest.mark.parametrize(
    ("fields", "status"),
    [
        ({"code": "x" * 43, "name": "iPhone", "os": "IOS"}, 401),
        ({"name": "iPhone", "os": "IOS"}, 401),
        ({"code": "", "name": "iPhone", "os": "IOS"}, 401),
    ],
    ids=["a code nobody issued", "no code at all", "an empty code"],
)
async def test_an_enrolment_that_fails_is_the_same_page_again(
    fields: dict[str, str], status: int, browser: AsyncClient
) -> None:
    """The form comes back with the sentence that says what to do — and the command that mints
    the right code, so the user never has to go looking for it."""
    answered = await browser.post("/companion/enroll", data=fields, headers=ORIGIN)

    assert answered.status_code == status
    assert "<form" in answered.text
    assert "--role companion" in answered.text
    assert "set-cookie" not in answered.headers


@pytest.mark.parametrize(
    "os", ["WINDOWS", "FROBOZZ", ""], ids=["another system", "no system at all", "nothing"]
)
async def test_an_enrolment_that_is_not_an_iphone_is_refused(
    os: str, browser: AsyncClient, client: AsyncClient
) -> None:
    """Dec. A: a companion declares a name and ``IOS``; anything else is a row that would lie,
    and the declared half is never rewritten — so the lie would outlive the mistake."""
    answered = await browser.post(
        "/companion/enroll",
        data={"code": await code_for(client), "name": "iPhone", "os": os},
        headers=ORIGIN,
    )

    assert answered.status_code == 422
    assert "IOS" in answered.text


async def test_a_code_presented_twice_is_told_so(browser: AsyncClient, client: AsyncClient) -> None:
    """One code, one identity: the second presentation is refused, and the page says which of the
    reasons it is — the user has to know whether to mint another one."""
    code = await code_for(client)
    assert (
        await browser.post("/companion/enroll", data={"code": code, **DECLARED}, headers=ORIGIN)
    ).status_code == 303

    again = await browser.post("/companion/enroll", data={"code": code, **DECLARED}, headers=ORIGIN)

    assert again.status_code == 401
    assert "già" in again.text


async def test_a_code_past_its_expiry_is_told_so(
    browser: AsyncClient, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ten minutes, and the page says so instead of the same sentence for every refusal.

    The expiry is moved below the route, as ``tests/api/test_security.py`` does for the nodes':
    what is being proved is the answer, not the arithmetic of the clock.
    """

    async def expired(self: NodeEnrollment, code: str, **declared: Any) -> Any:
        raise EnrollmentExpiredError(datetime.now(UTC))

    monkeypatch.setattr(NodeEnrollment, "enroll", expired)

    answered = await browser.post(
        "/companion/enroll", data={"code": "x" * 43, **DECLARED}, headers=ORIGIN
    )

    assert answered.status_code == 401
    assert "scaduto" in answered.text
    assert (await client.get("/diagnostics")).json()["refused"] == {"expired_code": 1}


# ----------------------------------------------------------------------------------------
# C.3 — the three cases of rule 3, one test each
# ----------------------------------------------------------------------------------------


async def test_a_request_with_no_cookie_gets_the_form_and_nothing_is_cleared(
    browser: AsyncClient,
) -> None:
    """The second case of rule 3, decided on the measures: P1 showed a browser can hold a good
    cookie back, so clearing on nothing would destroy a credential that works."""
    answered = await browser.get("/companion/")

    assert answered.status_code == 401
    assert "<form" in answered.text
    assert "set-cookie" not in answered.headers


@pytest.mark.parametrize(
    "cookie",
    ["not-a-credential", "not-a-uuid.secret", f"{uuid.uuid4()}.wrong-secret"],
    ids=["a cookie of the wrong shape", "an id that is no id", "an id nobody enrolled"],
)
async def test_a_cookie_that_fails_gets_the_form_and_is_cleared(
    cookie: str, browser: AsyncClient
) -> None:
    """The first case of rule 3: what was presented and is worth nothing is taken away."""
    browser.cookies.set(COMPANION_COOKIE, cookie)

    answered = await browser.get("/companion/")

    assert answered.status_code == 401
    assert f"{COMPANION_COOKIE}=;" in answered.headers["set-cookie"]
    assert "Max-Age=0" in answered.headers["set-cookie"]


async def test_a_cookie_with_the_right_id_and_the_wrong_secret_is_written_as_bad_secret(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """The first case of rule 3 for a credential that **names somebody**: the registry writes a
    ``DEVICE_REJECTED`` — that is what ADR 0037 §13 reserves for a refusal naming a node that
    exists — and the cookie is taken away, because it is worth nothing."""
    device_id, _, _ = phone.cookies[COMPANION_COOKIE].partition(".")
    phone.cookies.set(COMPANION_COOKIE, f"{device_id}.{'w' * 43}")

    answered = await phone.get("/companion/")

    assert answered.status_code == 401
    assert "Max-Age=0" in answered.headers["set-cookie"]
    written = (await client.get("/audit")).json()
    assert any(
        one["event_type"] == AuditEventType.DEVICE_REJECTED.value and "bad_secret" in one["summary"]
        for one in written
    )


async def test_a_revoked_companion_is_told_to_enrol_again_and_the_audit_says_why(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """C6 of the contract: the revocation reaches the browser at its next request."""
    rows = (await client.get("/devices")).json()
    companion = next(one for one in rows if one["role"] == DeviceRole.COMPANION.value)
    assert (await client.post(f"/nodes/{companion['id']}/revoke")).status_code == 200

    answered = await phone.get("/companion/")

    assert answered.status_code == 401
    assert "Max-Age=0" in answered.headers["set-cookie"]
    written = (await client.get("/audit")).json()
    assert any(
        one["event_type"] == AuditEventType.DEVICE_REJECTED.value and "revoked" in one["summary"]
        for one in written
    )


async def test_a_nodes_credential_in_the_cookie_is_not_a_companion(
    browser: AsyncClient, client: AsyncClient
) -> None:
    """The bearer is part of the role (dec. A): a node's secret in a cookie opens no page."""
    code = await code_for(client, "WORKER")
    born = (
        await client.post(
            "/nodes/enroll",
            json={"name": "pc", "os": "WINDOWS"},
            headers={"Authorization": f"Bearer {code}"},
        )
    ).json()
    browser.cookies.set(COMPANION_COOKIE, f"{born['device_id']}.{born['secret']}")

    answered = await browser.get("/companion/")

    assert answered.status_code == 401
    assert "Max-Age=0" in answered.headers["set-cookie"]


async def test_a_good_companion_on_a_path_that_is_not_a_route_gets_the_404_and_keeps_its_cookie(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """The third case of rule 3 (the review of 2026-09-19): whoever presents a credential that
    works already knows they have one — the form would invite them to leave the old identity
    alive in the registry with a secret nobody holds any more."""
    answered = await phone.get("/companion/qualcosa")

    assert answered.status_code == 404
    assert "non esiste" in answered.text
    assert "set-cookie" not in answered.headers
    written = (await client.get("/audit")).json()
    assert any("route_not_allowed" in one["summary"] for one in written)
    assert (await phone.get("/companion/")).status_code == 200


async def test_a_companions_secret_in_a_header_opens_nothing(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """C7: the other half of "the bearer is part of the role", with the **real** credential —
    taken out of the browser's jar, which is the one place it exists — so the refusal happens on
    the role and not on the secret. The ``401`` is the JSON one: a header is what a machine sends.
    """
    header = {"Authorization": f"Bearer {phone.cookies[COMPANION_COOKIE]}"}

    for path in ("/nodes/heartbeat", "/nodes/me", "/companion/"):
        answered = await client.request(
            "POST" if "heartbeat" in path else "GET", path, headers=header, json={}
        )
        assert answered.status_code == 401, path
        assert answered.json()["error"]["code"] == "unauthorized"
    written = (await client.get("/audit")).json()
    assert any("route_not_allowed" in one["summary"] for one in written)


async def test_the_core_is_not_a_browser(client: AsyncClient) -> None:
    """Rule 2: the Core's token on a page is refused with a reason of its own (dec. C.3)."""
    answered = await client.get("/companion/")

    assert answered.status_code == 401
    assert answered.json()["error"]["code"] == "unauthorized"
    assert (await client.get("/diagnostics")).json()["refused"] == {"core_on_a_page": 1}


# ----------------------------------------------------------------------------------------
# C.1 — a form comes from a page of ELA
# ----------------------------------------------------------------------------------------


async def test_a_form_from_another_site_is_refused(phone: AsyncClient) -> None:
    """``Lax`` keeps the cookie off a ``POST`` born elsewhere; this is the half that does not
    depend on the browser's default (dec. C.1), and it is measured — every browser sent it."""
    answered = await phone.post(
        "/companion/answer", data={"id": str(uuid.uuid4()), "answer": "yes"}, headers=OTHER_ORIGIN
    )

    assert answered.status_code == 403
    assert "ELA" in outside_the_block(answered.text), "the sheets say «ELA» too (M17.2c, D8)"


async def test_a_form_with_no_origin_is_refused(phone: AsyncClient) -> None:
    """An absent ``Origin`` is a no: the measures saw it present from Safari, from the web app of
    the home screen and from Chrome, so refusing costs nothing and guessing would."""
    answered = await phone.post("/companion/answer", data={"id": str(uuid.uuid4())})

    assert answered.status_code == 403


# ----------------------------------------------------------------------------------------
# D — what a page is: the policy, the escape, the sheets
# ----------------------------------------------------------------------------------------


async def test_every_page_carries_the_policy_that_forbids_a_script(phone: AsyncClient) -> None:
    """Dec. D, the second of the two defences: even the pages served before anybody is known."""
    for answered in (await phone.get("/companion/"), await phone.get("/companion/qualcosa")):
        assert answered.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
        assert "<script" not in answered.text
        assert answered.headers["cache-control"] == "no-store"


async def test_the_pages_of_the_enrolment_carry_it_too(browser: AsyncClient) -> None:
    """M17.2c (ADR 0050): the policy of the page that carries its sheet inside is derived from that
    sheet, and it still forbids a script; the sheets are still behind the middleware — no link."""
    from ela.api.pages import inside_policy

    answered = await browser.get("/companion/")

    block = re.search(r"<style>(.*?)</style>", answered.text, flags=re.DOTALL)
    assert block is not None
    assert answered.headers["content-security-policy"] == inside_policy(block.group(1))
    assert "<link" not in outside_the_block(answered.text)


async def test_what_the_user_wrote_is_escaped_and_never_markup(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """The escape is by construction: a goal with a tag in it is text on the page, and the policy
    would refuse it even if it were not."""
    await queued(client, echo_plan(), text="<script>alert('x')</script>", privacy="TRUSTED")

    answered = await phone.get("/companion/")

    assert "<script>" not in answered.text
    assert "&lt;script&gt;" in answered.text


async def test_the_two_sheets_are_served_and_nothing_else_of_apps(phone: AsyncClient) -> None:
    """Dec. D: ``ela.api`` serves the two derived sheets of the design system, read only, and the
    request chooses **between two files** instead of describing one."""
    for sheet in STYLESHEETS:
        answered = await phone.get(f"/companion/{sheet}")
        assert answered.status_code == 200
        assert answered.headers["content-type"].startswith("text/css")
        assert "--ela-" in answered.text
    assert (await phone.get("/companion/specimen.css")).status_code == 404


# ----------------------------------------------------------------------------------------
# D — the presence is a projection, and B — the last contact
# ----------------------------------------------------------------------------------------


def test_the_presence_is_the_three_states_in_their_order() -> None:
    """Dec. D: a question that waits comes first, then work, then rest."""
    waiting = (object(),)
    executing = (_task(TaskState.EXECUTING),)

    assert presence(waiting, executing, ()) == WAITING_APPROVAL  # type: ignore[arg-type]
    assert presence((), executing, ()) == WORKING
    assert presence((), (_task(TaskState.QUEUED),), ()) == IDLE
    assert presence((), (), ()) == IDLE


def test_a_project_that_waits_for_the_user_is_a_question_that_waits() -> None:
    """M14.7, ADR 0084 §9: and only one that waits for them; the others have a leg that works, or
    nothing that is theirs to give."""
    executing = (_task(TaskState.EXECUTING),)
    for state in State:
        waits = state is State.WAITS_FOR_YOU
        projects: Any = (SimpleNamespace(state=state),)
        assert presence((), executing, projects) == (WAITING_APPROVAL if waits else WORKING)


def _task(state: TaskState) -> Any:
    class _Out:
        def __init__(self) -> None:
            self.state = state

    return _Out()


async def test_a_page_writes_the_last_contact_and_not_the_availability(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """Dec. B2: opening a page is contact, and contact is not a heartbeat — the iPhone reads
    ``available: false`` with an hour of contact nobody can mistake for a claim."""
    await phone.get("/companion/")

    rows = (await client.get("/devices")).json()
    companion = next(one for one in rows if one["role"] == DeviceRole.COMPANION.value)
    assert companion["last_seen_at"] is not None
    assert companion["available"] is False


# ----------------------------------------------------------------------------------------
# F and H — the question, its ceiling, and the "yes" that runs the task
# ----------------------------------------------------------------------------------------


async def waiting_question(client: AsyncClient, *, privacy: str) -> tuple[str, str]:
    """A task whose run stopped on a question, at the level the caller asked for."""
    task_id = await queued(client, note_plan(), privacy=privacy)
    ran = await client.post(f"/tasks/{task_id}/run")
    assert ran.status_code == 200, ran.text
    approval = (await client.get("/approvals")).json()
    assert approval, ran.text
    return task_id, approval[0]["id"]


async def test_the_question_shows_the_parts_of_itself(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """Dec. F: the description of the catalogue, the risk the Guardian used, how far the content
    may go, the goal of the step, the declared arguments and the terms of the grant."""
    _, approval_id = await waiting_question(client, privacy="TRUSTED")

    answered = await phone.get(f"/companion/approval?id={approval_id}")

    assert answered.status_code == 200
    assert "workspace.write_note" in answered.text
    assert "LOW" in answered.text
    assert "TRUSTED" in answered.text
    assert "uso" in answered.text and "ora dal tuo sì" in answered.text
    assert "write" in answered.text, "the goal of the step"


async def test_the_question_of_a_local_only_task_keeps_its_content_on_the_mac(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """Dec. F2-a: the ceiling of the companion decides what it sees, and what it does not see it
    cannot answer — the page shows the facts that are not content, and no buttons."""
    _, approval_id = await waiting_question(client, privacy="LOCAL_ONLY")

    answered = await phone.get(f"/companion/approval?id={approval_id}")

    assert answered.status_code == 200
    assert "resta sul Mac" in answered.text
    assert "<form" not in answered.text
    assert "briefing.md" not in answered.text, "the targets are content"
    assert "workspace.write_note" in answered.text, "the capability is not"


async def test_a_yes_to_a_local_only_task_is_refused_even_by_hand(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """The page hides the buttons and the route refuses the answer: one does not approve what one
    cannot see (§30), and a form typed by hand is answered the same way."""
    _, approval_id = await waiting_question(client, privacy="LOCAL_ONLY")

    answered = await phone.post(
        "/companion/answer", data={"id": approval_id, "answer": "yes"}, headers=ORIGIN
    )

    assert answered.status_code == 409
    assert "not_answerable" in answered.text or "Mac" in answered.text
    assert (await client.get("/approvals")).json(), "the question is still waiting"


async def test_a_yes_answers_and_runs_the_task_in_the_same_request(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """Dec. H1: the two things the user does at the Mac, from the page, in one request — and the
    page it lands on is the home, where the task it just answered is the first outcome (M17.2b
    dec. 4: the remedy of ``?task=`` gave way to the rule that covers every task)."""
    task_id, approval_id = await waiting_question(client, privacy="TRUSTED")

    answered = await phone.post(
        "/companion/answer", data={"id": approval_id, "answer": "yes"}, headers=ORIGIN
    )

    assert answered.status_code == 303
    assert answered.headers["Location"] == "/companion/"
    task = (await client.get(f"/tasks/{task_id}")).json()
    assert task["state"] == TaskState.COMPLETED.value, task
    first = group((await phone.get("/companion/")).text, "Finiti").split('class="ela-row"')[1]
    assert f">{TaskState.COMPLETED.value}<" in first


async def test_the_yes_is_signed_by_the_iphone(phone: AsyncClient, client: AsyncClient) -> None:
    """C4 of the contract, and the fixed point 2: every "yes" leaves the iPhone's identity in
    ``responded_by`` — the authorisation that follows is granted by it too."""
    _, approval_id = await waiting_question(client, privacy="TRUSTED")
    rows = (await client.get("/devices")).json()
    companion = next(one for one in rows if one["role"] == DeviceRole.COMPANION.value)

    await phone.post("/companion/answer", data={"id": approval_id, "answer": "yes"}, headers=ORIGIN)

    written = (await client.get("/audit")).json()
    resolved = next(
        one for one in written if one["event_type"] == AuditEventType.APPROVAL_RESOLVED.value
    )
    assert resolved["actor"]["id"] == companion["id"]
    granted = next(
        one for one in written if one["event_type"] == AuditEventType.AUTHORIZATION_GRANTED.value
    )
    assert granted["actor"]["id"] == companion["id"]


async def test_a_no_answers_and_runs_nothing(phone: AsyncClient, client: AsyncClient) -> None:
    """A refusal is an answer (§62), and the task is DENIED: nothing was run."""
    task_id, approval_id = await waiting_question(client, privacy="TRUSTED")

    answered = await phone.post(
        "/companion/answer", data={"id": approval_id, "answer": "no"}, headers=ORIGIN
    )

    assert answered.status_code == 303
    task = (await client.get(f"/tasks/{task_id}")).json()
    assert task["state"] == TaskState.DENIED.value


async def test_the_home_page_lists_what_waits_and_says_so_when_nothing_does(
    phone: AsyncClient, client: AsyncClient
) -> None:
    empty = await phone.get("/companion/")
    assert "altro ti aspetta" in empty.text, "and the apostrophe is escaped, like every value"

    _, approval_id = await waiting_question(client, privacy="TRUSTED")

    full = await phone.get("/companion/")
    assert f"/companion/approval?id={approval_id}" in full.text
    assert WAITING_APPROVAL in full.text


async def test_a_question_that_is_not_waiting_is_not_a_page(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """The page reads the route, and the route already leaves out what expired and what belongs
    to a task that moved on: a page must not offer an answer ELA would refuse (§33)."""
    answered = await phone.get(f"/companion/approval?id={uuid.uuid4()}")

    assert answered.status_code == 404


# ----------------------------------------------------------------------------------------
# I — stopping a task takes two pages, because a confirmation without JavaScript is a page
# ----------------------------------------------------------------------------------------


async def test_a_list_that_cuts_says_how_much_it_is_showing(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """A phone is not a dashboard, so the list stops at :data:`SHOWN` — and the title carries the
    cut, because six rows under «I task» with nine alive is a page that lies quietly."""
    for number in range(SHOWN + 2):
        await queued(client, echo_plan(), text=f"task {number}", privacy="TRUSTED")

    answered = await phone.get("/companion/")

    assert f"Vivi · {SHOWN} di {SHOWN + 2}</p>" in answered.text
    assert group(answered.text, "Vivi").count('class="ela-row"') == SHOWN


async def test_a_list_that_fits_says_nothing_about_a_cut(
    phone: AsyncClient, client: AsyncClient
) -> None:
    await queued(client, echo_plan(), privacy="TRUSTED")

    answered = await phone.get("/companion/")

    assert "I task</p>" in answered.text or ">I task<" in answered.text
    assert " di " not in answered.text.split("ela-eyebrow")[-1][:60]


async def test_the_home_page_offers_to_stop_a_live_task(
    phone: AsyncClient, client: AsyncClient
) -> None:
    task_id = await queued(client, echo_plan(), privacy="TRUSTED")

    answered = await phone.get("/companion/")

    assert f"/companion/cancel?id={task_id}" in answered.text


async def test_the_confirmation_says_what_stops_and_that_it_cannot_be_undone(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """Dec. I: the second page is the confirmation, and it says the price before the button."""
    task_id = await queued(client, echo_plan(), text="un lavoro", privacy="TRUSTED")

    answered = await phone.get(f"/companion/cancel?id={task_id}")

    assert answered.status_code == 200
    assert "un lavoro" in answered.text
    assert "non si può annullare" in answered.text
    assert f'value="{task_id}"' in answered.text


async def test_stopping_is_signed_user_with_the_id_of_the_iphone(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """C8: the actor is ``USER`` — an iPhone is where the person is — and the id is the phone's,
    so the audit says where the act came from. The negative can fail: a ``DEVICE`` here would be
    ELA saying a machine stopped the user's task."""
    task_id = await queued(client, echo_plan(), privacy="TRUSTED")
    rows = (await client.get("/devices")).json()
    companion = next(one for one in rows if one["role"] == DeviceRole.COMPANION.value)

    answered = await phone.post("/companion/cancel", data={"id": task_id}, headers=ORIGIN)

    assert answered.status_code == 303
    assert answered.headers["Location"] == "/companion/"
    task = (await client.get(f"/tasks/{task_id}")).json()
    assert task["state"] == TaskState.CANCELLED.value
    written = (await client.get("/audit")).json()
    cancelled = next(
        one for one in written if one["event_type"] == AuditEventType.TASK_CANCELLED.value
    )
    assert cancelled["actor"] == {"kind": "USER", "id": companion["id"]}


async def test_a_local_only_task_can_be_stopped_without_being_shown(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """Dec. I: stopping does not ask to see — what is being asked for is less, not more."""
    task_id = await queued(client, echo_plan(), text="quello che resta sul Mac")

    confirmation = await phone.get(f"/companion/cancel?id={task_id}")
    assert confirmation.status_code == 200
    assert "resta sul Mac" not in confirmation.text, "the goal is content"
    assert task_id in confirmation.text

    answered = await phone.post("/companion/cancel", data={"id": task_id}, headers=ORIGIN)
    assert answered.status_code == 303
    assert (await client.get(f"/tasks/{task_id}")).json()["state"] == TaskState.CANCELLED.value


async def test_a_task_that_is_not_live_is_not_offered_to_be_stopped(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """A page must not offer what ELA would refuse (§33): the state machine would say no, and the
    page says nothing at all."""
    task_id = await queued(client, echo_plan(), privacy="TRUSTED")
    await phone.post("/companion/cancel", data={"id": task_id}, headers=ORIGIN)

    assert (await phone.get(f"/companion/cancel?id={task_id}")).status_code == 404
    again = await phone.post("/companion/cancel", data={"id": task_id}, headers=ORIGIN)
    assert again.status_code == 404


def test_a_question_asked_before_m12_5_shows_what_it_has() -> None:
    """The bag of dec. F has defaults, and this is why: a request stored before M12.5 carries
    none of them, and a page that refused to open would be a page that lost a question.

    What it shows then is what it has — the risk, with no level beside it — and never a label
    with nothing after it.
    """
    bare = ApprovalOut.of(
        Approval(
            id=ApprovalId(uuid.uuid4()),
            created_at=datetime.now(UTC),
            task_id=TaskId(uuid.uuid4()),
            step_id=StepId(uuid.uuid4()),
            capability_id="workspace.write_note",
            prompt="una domanda di prima",
            status=ApprovalStatus.PENDING,
        )
    )

    pairs = _pairs(bare, seen=True)

    assert "Rischio" in pairs
    assert "Dove può andare" not in pairs
    assert "Durata" not in pairs
    assert "Scade" not in pairs


@pytest.mark.parametrize(
    ("uses", "seconds", "said"),
    [
        (1, 1800, "un uso, entro 30 minuti dal tuo sì"),
        (1, 3600, "un uso, entro un'ora dal tuo sì"),
        (1, 7200, "un uso, entro 2 ore dal tuo sì"),
        (1, 5400, "un uso, entro un'ora e 30 minuti dal tuo sì"),
        (3, 3600, "3 usi, entro un'ora dal tuo sì"),
        (1, 45, "un uso, entro 45 secondi dal tuo sì"),
    ],
    ids=["half an hour", "an hour", "two hours", "an hour and a half", "three uses", "seconds"],
)
def test_the_terms_of_the_grant_are_derived_from_the_numbers(
    uses: int, seconds: int, said: str
) -> None:
    """``ELA_AUTHORIZATION_TTL_SECONDS`` is the user's setting, so the phrase is derived and not
    written: with the hours divided out, half an hour read «entro 0 ora» and two hours «2 ora».

    The assertion is the sentence and not the presence of the row: this is the page where consent
    is given, and what is approved has to name what it is.
    """
    assert terms(uses, seconds) == said


async def test_the_page_of_a_question_says_the_terms_it_was_asked_with(
    phone: AsyncClient, client: AsyncClient, ela: Ela
) -> None:
    """And the page shows exactly that sentence, for the TTL this ELA is configured with."""
    _, approval_id = await waiting_question(client, privacy="TRUSTED")
    said = terms(SINGLE_USE, int(ela.settings.core.authorization_ttl.total_seconds()))

    answered = await phone.get(f"/companion/approval?id={approval_id}")

    assert html.escape(said) in answered.text


# ----------------------------------------------------------------------------------------
# The address a person types
# ----------------------------------------------------------------------------------------


async def test_the_prefix_without_its_slash_is_the_companions_ground(browser: AsyncClient) -> None:
    """The review of 2026-09-20: ``/companion`` is what a person types, and before this it fell
    outside the prefix — so a browser with no cookie got JSON instead of the form."""
    answered = await browser.get(COMPANION_HOME)

    assert answered.status_code == 401
    assert "<form" in answered.text
    assert "set-cookie" not in answered.headers


async def test_the_address_a_person_types_lands_on_the_page(phone: AsyncClient) -> None:
    """With a credential that works it is let through to the router, which redirects it to the
    page: the redirect is the router's job, and the middleware only decides who may be there."""
    answered = await phone.get(COMPANION_HOME)

    assert answered.status_code in {307, 308}
    assert answered.headers["Location"].endswith("/companion/")
    landed = await phone.get(COMPANION_HOME, follow_redirects=True)
    assert landed.status_code == 200
    assert IDLE in landed.text


async def test_an_address_that_is_really_wrong_still_says_it_does_not_exist(
    phone: AsyncClient,
) -> None:
    """The third case of rule 3 is untouched: what is let through is **that one** address."""
    assert (await phone.get("/companionqualcosa")).status_code == 401
    assert (await phone.get("/companion/qualcosa")).status_code == 404


# ----------------------------------------------------------------------------------------
# The ceiling, as a function
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ceiling", "task", "seen"),
    [
        (PrivacyLevel.TRUSTED, PrivacyLevel.TRUSTED, True),
        (PrivacyLevel.TRUSTED, PrivacyLevel.CLOUD_ALLOWED, True),
        (PrivacyLevel.TRUSTED, PrivacyLevel.LOCAL_ONLY, False),
        (PrivacyLevel.CLOUD_ALLOWED, PrivacyLevel.TRUSTED, False),
        (PrivacyLevel.TRUSTED, None, False),
    ],
    ids=["the same level", "a wider task", "the Mac's own", "a narrower task", "nothing declared"],
)
def test_the_ceiling_is_the_comparison_the_orchestrator_already_makes(
    ceiling: PrivacyLevel, task: PrivacyLevel | None, seen: bool
) -> None:
    identity = Identity(Kind.COMPANION, privacy=ceiling)

    assert may_see(identity, task) is seen


def test_the_pages_a_cookie_may_call_are_the_ones_the_router_serves(app: FastAPI) -> None:
    """The closed list of the middleware against the application: a page added without a row in
    ``COMPANION_ROUTES`` answers ``404`` to the iPhone, which is the safe direction and a
    surprise nobody would explain."""
    served = {
        (method, path)
        for method, path in _served(app)
        if path.startswith("/companion/") and (method, path) != ("POST", "/companion/enroll")
    }

    assert served == COMPANION_ROUTES


def _served(app: FastAPI) -> list[tuple[str, str]]:
    from tests.api.support import served_paths

    return served_paths(app)


def test_no_page_puts_an_id_in_its_path(app: FastAPI) -> None:
    """Dec. D: an id travels in the query or in the body, for the reason of ADR 0038 §11 — a
    template taught to the middleware would be a defence that looks active."""
    for _, path in _served(app):
        if path.startswith("/companion/"):
            assert not re.search(r"\{", path), path


def an_approval(**changed: Any) -> ApprovalOut:
    """A question as the route returns it, with the parts of dec. F defaulted away."""
    bare = ApprovalOut.of(
        Approval(
            id=ApprovalId(uuid.uuid4()),
            created_at=datetime.now(UTC),
            task_id=TaskId(uuid.uuid4()),
            step_id=StepId(uuid.uuid4()),
            capability_id="workspace.write_note",
            prompt="una domanda",
            status=ApprovalStatus.PENDING,
        )
    )
    return bare.model_copy(update=changed)


def test_a_question_about_a_file_names_the_resolved_target_and_renders_its_sentence() -> None:
    """M13.1 dec. G: two facts of the machine, and the sentence comes from the capability.

    The page renders ``does`` as it stands. It owns no phrase of its own — that is blocker 2 of
    the proof by hand, where a read was told it «overwrites a file that is already there».
    """
    writing = an_approval(target="/Users/tommaso/Documenti/ELA/nota.md", does=OVERWRITES)
    reading = an_approval(target="/Users/tommaso/Documenti/ELA/nota.md", does=READS)

    written = _pairs(writing, seen=True)
    read = _pairs(reading, seen=True)

    assert "/Users/tommaso/Documenti/ELA/nota.md" in written
    assert "sovrascrive" in written or "overwrites" in written
    assert "overwrite" not in read.lower(), "a read is not told it overwrites anything"


def test_a_question_about_a_node_s_disk_names_the_machine_and_what_ela_did_not_do() -> None:
    """M13.3, criterion 6: the machine by its name and the start of its id, and the executor's
    sentence about the disk ELA has not looked at, rendered as it stands — and neither pair on a
    question about this machine, which is the one it always was."""
    there = an_approval(
        target="ELA/prova.md", does=ASSERTED_CREATES, machine="pc-casa (3f2b1a00)", unseen=UNSEEN
    )

    pairs = _pairs(there, seen=True)

    assert "Su quale macchina" in pairs and "pc-casa (3f2b1a00)" in pairs
    assert "Il disco" in pairs and "ELA has not looked at that disk" in pairs
    here = _pairs(an_approval(target="/Users/tu/ELA/prova.md", does=OVERWRITES), seen=True)
    assert "Su quale macchina" not in here and "Il disco" not in here


def test_a_question_about_a_page_on_a_node_names_the_page_and_not_a_disk() -> None:
    """M13.11 (ADR 0075 §6): a call of the browser on a node — it has an address — renders the
    executor's sentence about the page ELA has not opened, labelled as a page."""
    from ela.executive import UNSEEN_PAGE

    there = an_approval(
        target="httpbin.org",
        address="https://httpbin.org/forms/post",
        machine="pc-casa (3f2b1a00)",
        unseen=UNSEEN_PAGE,
    )

    pairs = _pairs(there, seen=True)

    assert "La pagina" in pairs and "ELA has not opened that page on that machine" in pairs
    assert "Il disco" not in pairs


def test_a_question_about_no_file_says_nothing_about_one() -> None:
    """Eight capabilities of ten touch no file, and their question must not invent one."""
    pairs = _pairs(an_approval(), seen=True)

    assert "Il file" not in pairs and "Che cosa fa" not in pairs


def test_the_two_facts_of_a_file_go_where_the_goal_goes() -> None:
    """A resolved path is the user's own filesystem: the ceiling keeps it on the Mac (§57)."""
    question = an_approval(target="/Users/tommaso/Documenti/ELA/nota.md", does=OVERWRITES)

    assert "Il file" not in _pairs(question, seen=False)
    assert "Che cosa fa" not in _pairs(question, seen=False)


def test_a_question_that_spends_shows_its_worst_case_and_what_the_month_has_left() -> None:
    """M14.1, decision H: what a yes may cost and what the month has left, as the executor wrote
    them — amounts and a model's name, not the user's content, so whatever the ceiling."""
    question = an_approval(
        worst_case="4.065536 USD, claude-opus-5-6, up to 995904 tokens in and 4096 out",
        left="40.8 of 45 USD left in 2026-10",
    )

    for seen in (True, False):
        pairs = _pairs(question, seen=seen)
        assert "Costo massimo" in pairs and "4.065536 USD, claude-opus-5-6" in pairs
        assert "Resta nel mese" in pairs and "40.8 of 45 USD left in 2026-10" in pairs
    nothing = _pairs(an_approval(), seen=True)
    assert "Costo massimo" not in nothing and "Resta nel mese" not in nothing


def test_a_guided_session_shows_its_numbers_whatever_the_ceiling_and_its_sentence_behind_it() -> (
    None
):
    """M14.3, decision 4: the model, the most it may spend, the looks and what leaves the machine
    are ELA's numbers and words; the sentence and the sites are the plan's, behind the ceiling."""
    question = an_approval(
        phrase="Apri YouTube e cerca il canale di MrBeast.",
        sites=("www.youtube.com",),
        model="claude-haiku-5-5",
        max_cost="0.6 USD",
        looks=8,
        sends="the text of every page read in the session goes to anthropic",
    )

    behind = _pairs(question, seen=False)
    shown = _pairs(question, seen=True)

    for pairs in (behind, shown):
        assert "Modello" in pairs and "claude-haiku-5-5" in pairs
        assert "Spesa massima" in pairs and "0.6 USD" in pairs
        assert "Gesti massimi" in pairs and "Che cosa esce" in pairs
    assert "MrBeast" not in behind and "www.youtube.com" not in behind
    assert "La frase" in shown and "MrBeast" in shown and "Siti" in shown
    nothing = _pairs(an_approval(), seen=True)
    assert "Modello" not in nothing and "La frase" not in nothing


def test_why_it_asks_is_shown_whatever_the_ceiling() -> None:
    """M13.12, decision 8: the line «why I ask» names a policy by its short id and by numbers,
    never a site — above the ceiling, so the yes is offered with it or not at all (ADR 0045 §11)."""
    question = an_approval(why=("max_cost_usd 2.00 is above the 1.10 of policy 3f2a1b2c",))

    for seen in (True, False):
        pairs = _pairs(question, seen=seen)
        assert "Perché te lo chiedo" in pairs and "above the 1.10 of policy 3f2a1b2c" in pairs
    assert "Perché te lo chiedo" not in _pairs(an_approval(), seen=True)


# ----------------------------------------------------------------------------------------
# M17.2b (ADR 0049): an outcome stays on the phone — the last to finish first, among the last N
# ----------------------------------------------------------------------------------------


def group(page: str, title: str) -> str:
    """What a group of the tasks section holds: from its title to the next group or panel.

    The next group starts with its title, a ``<p class="ela-caption">``; a row's own captions —
    the halt, the why (M13.1e) — are ``<span>``s inside it, and stay in the group.
    """
    after = page.split(f">{title}", 1)[1]
    return re.split(r'<p class="ela-caption"|class="ela-panel', after, maxsplit=1)[0]


def first_row(page: str, title: str) -> str:
    return group(page, title).split('class="ela-row"')[1]


@pytest.mark.parametrize("state", sorted(REASONED), ids=lambda state: state.value)
async def test_the_finished_group_holds_its_rows_whole(
    state: TaskState, phone: AsyncClient, client: AsyncClient, ela: Ela
) -> None:
    """The cut reads a group up to the next group, not up to the first caption: a row's own
    captions — the halt of M6.3c, the why of M13.1e — are inside the row, and an absence asserted
    on the group would otherwise be asserted on half a row."""
    task = await ended(state, client, ela, text=f"intera {state.value}")
    operation = (await client.get(f"/tasks/{task}")).json()["end"]["operation"]

    finished = group((await phone.get("/companion/")).text, "Finiti")

    assert operation in finished
    assert finished.count('class="ela-row"') == 1


@pytest.mark.parametrize("state", sorted(TERMINAL_STATES), ids=lambda state: state.value)
async def test_a_finished_task_stays_on_the_phone(
    state: TaskState, phone: AsyncClient, client: AsyncClient, ela: Ela
) -> None:
    """For every final state: the outcome is on the page with its state, and it is not a link —
    the phone has no summary (M17.2b dec. 3). The task is ``LOCAL_ONLY``, so the row carries its id
    and not its goal: the ceiling holds for an outcome too."""
    task = await ended(state, client, ela, text=f"esito {state.value}")

    finished = group((await phone.get("/companion/")).text, "Finiti")

    assert f">{state.value}<" in finished
    assert f'<span class="ela-row__title">{task}</span>' in finished
    assert f"esito {state.value}" not in finished
    assert "href" not in finished


async def test_on_the_phone_the_last_to_finish_comes_first(clocked: Clocked) -> None:
    """On an ELA whose clock the test moves between the two runs: on the real clock the two
    outcomes may share an instant, and the tie, broken by insertion, gives the opposite order."""
    client = clocked.client
    born_first = await queued(client, echo_plan(), text="nata prima", privacy="TRUSTED")
    later = await queued(client, echo_plan(), text="nata dopo", privacy="TRUSTED")
    await client.post(f"/tasks/{later}/run")
    clocked.clock.advance(timedelta(seconds=1))
    await client.post(f"/tasks/{born_first}/run")

    async with AsyncClient(transport=ASGITransport(app=clocked.app), base_url=BASE) as browser:
        enrolled = await browser.post(
            "/companion/enroll", data={"code": await code_for(client), **DECLARED}, headers=ORIGIN
        )
        assert enrolled.status_code == 303, enrolled.text
        finished = group((await browser.get("/companion/")).text, "Finiti")

    assert finished.index("nata prima") < finished.index("nata dopo")


async def test_on_the_phone_the_finished_group_declares_its_limit(
    phone: AsyncClient, client: AsyncClient
) -> None:
    for number in range(SHOWN + 2):
        await client.post(f"/tasks/{await queued(client, echo_plan(), text=f'n{number}')}/run")

    home = (await phone.get("/companion/")).text

    assert f"Finiti · gli ultimi {SHOWN} di {SHOWN + 2}</p>" in home
    assert group(home, "Finiti").count('class="ela-row"') == SHOWN


async def test_a_no_puts_the_task_first_among_the_finished(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """The remedy of ``?task=`` fired after a no too (C5); the rule that replaces it covers it."""
    task_id, approval_id = await waiting_question(client, privacy="TRUSTED")

    answered = await phone.post(
        "/companion/answer", data={"id": approval_id, "answer": "no"}, headers=ORIGIN
    )

    assert answered.headers["Location"] == "/companion/"
    assert (await client.get(f"/tasks/{task_id}")).json()["state"] == TaskState.DENIED.value
    assert f">{TaskState.DENIED.value}<" in first_row(
        (await phone.get("/companion/")).text, "Finiti"
    )


async def test_a_task_stopped_from_the_phone_stays_on_the_phone(
    phone: AsyncClient, client: AsyncClient
) -> None:
    """C5: until M17.2b a task stopped here vanished from here in the same instant."""
    task_id = await queued(client, echo_plan(), text="da fermare", privacy="TRUSTED")

    await phone.post("/companion/cancel", data={"id": task_id}, headers=ORIGIN)

    first = first_row((await phone.get("/companion/")).text, "Finiti")
    assert "da fermare" in first
    assert f">{TaskState.CANCELLED.value}<" in first


async def test_an_empty_phone_says_both_of_its_empties(phone: AsyncClient) -> None:
    home = (await phone.get("/companion/")).text

    assert "Nessun task vivo." in group(home, "Vivi")
    assert "Nessun task finito." in group(home, "Finiti")


async def test_the_phone_asks_for_no_list_of_every_task(
    phone: AsyncClient, client: AsyncClient, ela: Ela
) -> None:
    """C6, for the home and for the confirmation to stop, which loaded every task to find one."""
    live = await queued(client, echo_plan(), privacy="TRUSTED")
    await client.post(f"/tasks/{await queued(client, echo_plan())}/run")

    guarded = create_app(dataclasses.replace(ela, repository=NoListOfEveryTask(ela.repository)))
    async with AsyncClient(transport=ASGITransport(app=guarded), base_url=BASE) as browser:
        browser.cookies.set(COMPANION_COOKIE, phone.cookies[COMPANION_COOKIE])
        home = await browser.get("/companion/")
        confirmation = await browser.get(f"/companion/cancel?id={live}")

    assert home.status_code == 200, home.text
    assert confirmation.status_code == 200, confirmation.text


# ----------------------------------------------------------------------------------------
# What the step in progress had done when the task was stopped (M6.3c, ADR 0054 §8)
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("halt", list(Halt), ids=str)
async def test_the_row_of_a_finished_task_says_what_the_step_in_progress_had_done(
    phone: AsyncClient,
    client: AsyncClient,
    ela: Ela,
    monkeypatch: pytest.MonkeyPatch,
    halt: Halt,
) -> None:
    """The phone has no page of a task: the row among the finished is the one place it says it,
    under every ceiling — ``halt`` is a fact of the execution, like the state (C-R25)."""
    task = await queued(client, echo_plan())
    await client.post(f"/tasks/{task}/cancel", json={"reason": "ferma"})

    async def said(task_id: object) -> Halt:
        return halt

    monkeypatch.setattr(ela.executor, "halt", said)

    assert html.escape(HALT_PHRASES[halt]) in (await phone.get("/companion/")).text


async def test_a_row_whose_stop_found_no_step_at_work_says_nothing_of_one(
    phone: AsyncClient, client: AsyncClient
) -> None:
    task = await queued(client, echo_plan())
    await client.post(f"/tasks/{task}/cancel", json={"reason": "ferma"})

    home = (await phone.get("/companion/")).text

    assert not any(html.escape(phrase) in home for phrase in HALT_PHRASES.values())


async def test_the_confirmation_of_the_stop_says_where_the_phone_will_say_how_it_went(
    phone: AsyncClient, client: AsyncClient
) -> None:
    task = await queued(client, echo_plan(), privacy="TRUSTED")

    confirm = (await phone.get(f"/companion/cancel?id={task}")).text

    assert html.escape(PHONE_CONFIRMATION) in confirm
    assert "non farà più niente" not in confirm


PHONE_CONFIRMATION = (
    "Nessuno step nuovo partirà. Uno step che ha già agito può finire ciò che ha cominciato: la "
    "riga del task, fra i finiti, dirà se aveva agito."
)
"""The sentence of proposal 6 of M6.3c's SPEC: the phone has no page of the task."""


def test_every_value_has_its_sentence_and_none_says_an_effect_happened() -> None:
    """ADR 0047 §9 and ADR 0052 §9: a verifier says what it verified, never that the effect
    happened — and neither does a sentence built on it (decision 12 of the review)."""
    assert set(HALT_PHRASES) == set(Halt)
    assert len(set(HALT_PHRASES.values())) == len(Halt)
    assert not any("è avvenut" in phrase for phrase in HALT_PHRASES.values())
