"""The token in front of everything (spec §58; ADR 0023 §7).

The property under test is not "the token works": it is that **no route can be reached without
it**, including one added tomorrow by somebody who forgets — which is why the check is a
middleware and why this module enumerates the application's own routes instead of listing them.
"""

from __future__ import annotations

import asyncio
import re
import uuid
from collections.abc import (
    Awaitable,
    Callable,
)
from datetime import (
    UTC,
    datetime,
)
from typing import (
    Any,
    Final,
)
from urllib.parse import parse_qsl

import pytest
from fastapi import FastAPI, Request, Response
from httpx import ASGITransport, AsyncClient

from ela.api import security
from ela.api.security import (
    CODE_ROUTES,
    NODE_ROUTES,
    SESSION_KEY_HEADER,
    SURFACES,
    Anonymous,
    Call,
    Identity,
    Kind,
    authorized,
    from_this_machine,
    surface_of,
)
from ela.devices import (
    LOCAL_USER,
    NodeEnrollment,
)
from ela.domain import (
    Actor,
    ActorKind,
    DeviceId,
)
from ela.ports import (
    EnrollmentExpiredError,
)
from tests.api.routers import api_routers, routes_of
from tests.api.support import outside_the_block, served_paths
from tests.composition.support import TOKEN

OTHER = "y" * 40


def test_the_application_serves_the_routes_of_the_adrs_and_its_schema(
    app: FastAPI,
) -> None:
    """Twelve routes (ADR 0023 §6), the two of ADR 0024 §5, the one of ADR 0025 §4, the one of
    ADR 0028 §8, the one of ADR 0032 §13, the three of ADR 0034 §9, the five of ADR 0037 §4,
    the three of ADR 0038 §11, the one of ADR 0039 §2, the eight of ADR 0043 §5, the eleven of
    ADR 0044, the one of ADR 0049 (``GET /tasks/finished``), the one of ADR 0057 §9
    (``GET /spend``, M14.1), the one of ADR 0058 §8 (``POST /tasks/{task_id}/planning``,
    M14.2) and the one of ADR 0060 (``POST /sessions/{session}/v1/messages``, the gateway of a
    guided session, M14.3), the eight of ADR 0062 (the four of ``/policies`` and the four of
    ``/console/policies``, M13.12), the twelve of ADR 0063 (the vault's, the browser's and
    those of ``/console/browser``, M13.9) the two of ADR 0083 §9 (``/questions``, M14.7) and
    the ones of ADR 0084 (the thirteen of ``/projects``, §7, and those of the pages of the
    projects, §9, M14.7) and the six of ADR 0085 (three of ``/projects`` and three of their pages:
    the repository and the yes to the whole diff, M14.7) and the ones of ADR 0087 §8 (``/memory``,
    and its pages on the two surfaces, M15.4), plus ``/openapi.json``,
    which the loop below proves is behind the token like everything else — the schema of the API
    is not a page, and the pages of a surface are not in it: a browser cannot send a header,
    and what reaches them is a cookie."""
    paths = served_paths(app)

    assert ("GET", "/openapi.json") in paths
    assert ("GET", "/tasks/{task_id}/results") in paths
    assert ("GET", "/companion/") in paths
    assert ("GET", "/console/") in paths
    assert ("GET", "/tasks/finished") in paths
    assert ("GET", "/spend") in paths
    assert ("POST", "/tasks/{task_id}/planning") in paths
    assert ("POST", "/sessions/{session}/v1/messages") in paths
    assert ("POST", "/policies/{policy_id}/revoke") in paths
    assert ("GET", "/console/policies") in paths
    assert ("POST", "/vault/session") in paths
    assert ("POST", "/browser/open") in paths
    assert ("POST", "/browser/close") in paths
    assert ("GET", "/console/browser") in paths
    assert ("POST", "/console/browser/close") in paths
    assert ("GET", "/questions") in paths
    assert ("POST", "/questions/{question_id}/answer") in paths
    assert ("POST", "/projects") in paths
    assert ("POST", "/projects/{project}/yes") in paths
    assert ("GET", "/console/project") in paths
    assert ("POST", "/projects/{project}/repository") in paths
    assert ("POST", "/console/project/whole") in paths
    assert ("POST", "/memory/items/{memory}/forget") in paths
    assert ("POST", "/console/memory/open") in paths
    assert ("GET", "/companion/memory") in paths
    assert ("POST", "/companion/memory/open") not in paths  # only from the Mac
    assert len(paths) == 148
    assert not {path for _, path in paths} & {"/docs", "/redoc"}


def test_the_application_mounts_every_router_of_its_package_and_nothing_else(
    app: FastAPI,
) -> None:
    """``create_app`` declares its routers in a tuple, as production code should: a module must
    not be mounted because a file appeared. This is the census the tuple is held to — a router
    module the app forgets to mount fails here, and so does a route served from nowhere."""
    served = set(served_paths(app)) - {("GET", "/openapi.json")}

    assert served == routes_of(api_routers().values())


async def test_no_route_answers_without_the_token(app: FastAPI, anonymous: AsyncClient) -> None:
    """A route added without a thought is still protected: the guard is not per route.

    Since M12.5 the refusal has two bodies and the same meaning (dec. C.3): JSON everywhere, and
    under a surface's prefix the enrolment page — because what knocks there is a browser, and raw
    JSON in a browser is a dead end. The ``POST`` of the enrolment is the one route where a body
    is looked at before anything else (rule 1), and with no ``Origin`` it is refused as a form
    that did not come from ELA. Since M17.2 there are two surfaces and the loop walks the table
    instead of one prefix: a third would need no line here.
    """
    for method, path in served_paths(app):
        response = await anonymous.request(method, path.replace("{task_id}", str(TOKEN)))

        if surface_of(path) is None:
            assert response.status_code == 401, f"{method} {path}"
            assert response.json()["error"]["code"] == "unauthorized"
        elif method == "POST":
            assert response.status_code == 403, f"{method} {path}"
            assert "ELA" in outside_the_block(response.text)
        else:
            assert response.status_code == 401, f"{method} {path}"
            assert "<form" in response.text and "code" in response.text


async def test_the_refusal_says_how_to_authenticate(anonymous: AsyncClient) -> None:
    response = await anonymous.get("/health")

    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_a_path_that_does_not_exist_answers_401_too(anonymous: AsyncClient) -> None:
    """Not 404: whoever has no token does not learn which routes ELA has."""
    assert (await anonymous.get("/what-is-here")).status_code == 401


@pytest.mark.parametrize(
    "header",
    [
        f"Bearer {OTHER}",
        f"Basic {TOKEN}",
        TOKEN,
        "Bearer",
        "Bearer ",
        f"bearer {TOKEN[:-1]}",
    ],
)
async def test_anything_but_the_token_is_refused(anonymous: AsyncClient, header: str) -> None:
    response = await anonymous.get("/health", headers={"Authorization": header})

    assert response.status_code == 401


async def test_the_scheme_is_case_insensitive_and_the_token_is_not(
    anonymous: AsyncClient,
) -> None:
    assert (
        await anonymous.get("/health", headers={"Authorization": f"bearer {TOKEN}"})
    ).status_code == 200
    assert (
        await anonymous.get("/health", headers={"Authorization": f"Bearer {TOKEN.upper()}"})
    ).status_code == 401


async def test_with_the_token_the_door_opens(client: AsyncClient) -> None:
    assert (await client.get("/health")).status_code == 200


def test_a_token_typed_with_an_accent_is_refused_and_does_not_raise() -> None:
    """``compare_digest`` refuses non-ASCII strings: comparing bytes is what makes a wrong
    token an answer instead of a traceback."""
    assert not authorized("Bearer pàssword", TOKEN)
    assert not authorized(None, TOKEN)
    assert authorized(f"Bearer  {TOKEN} ", TOKEN)


DECLARATION = {"name": "pc", "os": "WINDOWS", "available_tools": ["core-echo"]}
PLACEHOLDER = "11111111-1111-4111-8111-111111111111"


def concrete(path: str) -> str:
    """A served path with every parameter filled in, so the request reaches its route."""
    return re.sub(r"\{[^}]+\}", PLACEHOLDER, path)


async def a_node(client: AsyncClient) -> dict[str, str]:
    """A node enrolled through the routes, as the header it speaks with."""
    code = (await client.post("/nodes/enrollments", json={"privacy": "TRUSTED"})).json()["code"]
    born = (
        await client.post(
            "/nodes/enroll", json=DECLARATION, headers={"Authorization": f"Bearer {code}"}
        )
    ).json()
    return {"Authorization": f"Bearer {born['device_id']}.{born['secret']}"}


async def test_a_node_reaches_its_six_routes_and_gets_the_same_401_everywhere_else(
    app: FastAPI, client: AsyncClient, anonymous: AsyncClient
) -> None:
    """Criterion 5 of M12.1 and criterion 23 of M12.2 (D10, I8; ADR 0037 §4, ADR 0038 §11), derived
    from the application and not listed: a route added tomorrow without a thought answers a node
    exactly as a request with nothing does — and the three of the work answer it, which is what
    extending ``NODE_ROUTES`` is for. Without the extension every node would read ``401`` there.

    ``GET /nodes/me`` is the sixth (M12.3 dec. L), and it is exercised here for the same reason the
    work routes are: it is the first thing a node that restarted calls, so a node reading ``401``
    there could never announce again."""
    node = await a_node(client)
    nothing = (await anonymous.get("/health")).json()

    for method, path in served_paths(app):
        if (method, path) in NODE_ROUTES:
            continue
        response = await client.request(method, concrete(path), headers=node)
        if any((method, path) in one.code_routes for one in SURFACES):
            # Rule 1 of M12.5 dec. C.3: on the enrolment of a surface no header is looked at at
            # all, so what refuses this request is the form's own check and not the identity's.
            # A node does not enrol there either way: what opens that route is a browser's code.
            assert response.status_code == 403, f"{method} {path}"
            continue
        assert response.status_code == 401, f"{method} {path}"
        assert response.json() == nothing, f"{method} {path}"
    assert (await client.post("/nodes/heartbeat", json={}, headers=node)).status_code == 200
    # What a node that came back asks first: its row, and the revision to announce against.
    mine = await client.get("/nodes/me", headers=node)
    assert mine.status_code == 200
    assert mine.headers["ETag"] == '"1"'
    announced = await client.put(
        "/nodes/me", json=DECLARATION, headers={**node, "If-Match": mine.headers["ETag"]}
    )
    assert announced.status_code == 200
    # The work routes: nothing is waiting for this node, so what they answer is not 401.
    assert (await client.post("/nodes/work", headers=node)).status_code == 204
    for path in ("/nodes/work/result", "/nodes/work/renew"):
        asked = await client.post(path, json={"assignment_id": str(uuid.uuid4())}, headers=node)
        assert asked.status_code in {404, 422}, path


async def test_the_core_is_not_a_node(client: AsyncClient, anonymous: AsyncClient) -> None:
    """The Core's token on a route that speaks as a node is refused like nothing at all."""
    nothing = (await anonymous.get("/health")).json()

    for method, path in sorted(NODE_ROUTES | CODE_ROUTES):
        response = await client.request(method, path, json=DECLARATION)
        assert response.status_code == 401, f"{method} {path}"
        assert response.json() == nothing


async def test_a_code_opens_only_its_route_and_stays_spendable(client: AsyncClient) -> None:
    """Criterion 4: presented anywhere else it is refused, and it is not spent by being refused."""
    code = (await client.post("/nodes/enrollments", json={"privacy": "TRUSTED"})).json()["code"]
    bearer = {"Authorization": f"Bearer {code}"}

    assert (await client.get("/devices", headers=bearer)).status_code == 401
    assert (await client.post("/nodes/heartbeat", json={}, headers=bearer)).status_code == 401
    assert (await client.post("/nodes/enroll", json=DECLARATION, headers=bearer)).status_code == 201


def test_a_node_signs_as_itself_and_the_core_is_not_a_node() -> None:
    """The actor a route reads: the user at this machine for the Core, the node for a node."""
    node = Identity(Kind.NODE, device_id=DeviceId(uuid.UUID(PLACEHOLDER)))

    assert node.actor == Actor(kind=ActorKind.DEVICE, id=PLACEHOLDER)
    assert Identity(Kind.CORE).actor == LOCAL_USER
    with pytest.raises(ValueError, match="not a node"):
        _ = Identity(Kind.CORE).node


async def test_a_node_shaped_credential_with_no_id_in_it_is_anonymous(
    client: AsyncClient, anonymous: AsyncClient
) -> None:
    """``<x>.<y>`` whose first half is no UUID names no node: counted, and not written."""
    response = await anonymous.post(
        "/nodes/heartbeat", json={}, headers={"Authorization": "Bearer not-a-uuid.secret"}
    )

    assert response.status_code == 401
    assert (await client.get("/diagnostics")).json()["refused"] == {"unknown_credential": 1}


# ----------------------------------------------------------------------------------------
# Every anonymous reason has a request that produces it (ADR 0037 §13)
# ----------------------------------------------------------------------------------------

Producer = Callable[[AsyncClient, AsyncClient, pytest.MonkeyPatch], Awaitable[object]]


async def _nothing_presented(client: AsyncClient, anonymous: AsyncClient, _: Any) -> object:
    return await anonymous.get("/health")


async def _a_credential_nobody_knows(client: AsyncClient, anonymous: AsyncClient, _: Any) -> object:
    return await anonymous.get("/health", headers={"Authorization": f"Bearer {OTHER}"})


async def _a_node_nobody_enrolled(client: AsyncClient, anonymous: AsyncClient, _: Any) -> object:
    bearer = {"Authorization": f"Bearer {uuid.uuid4()}.anything"}
    return await anonymous.post("/nodes/heartbeat", json={}, headers=bearer)


async def _a_code_nobody_issued(client: AsyncClient, anonymous: AsyncClient, _: Any) -> object:
    bearer = {"Authorization": "Bearer not-a-code"}
    return await anonymous.post("/nodes/enroll", json=DECLARATION, headers=bearer)


async def _a_code_past_its_expiry(
    client: AsyncClient, anonymous: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> object:
    """The expiry is moved in time below the route; here the store answers as it would then."""

    async def expired(self: NodeEnrollment, code: str, **declared: Any) -> Any:
        raise EnrollmentExpiredError(datetime.now(UTC))

    monkeypatch.setattr(NodeEnrollment, "enroll", expired)
    return await _a_code_nobody_issued(client, anonymous, monkeypatch)


async def _the_core_on_a_node_route(client: AsyncClient, anonymous: AsyncClient, _: Any) -> object:
    return await client.post("/nodes/heartbeat", json={})


async def _the_core_on_a_page(client: AsyncClient, anonymous: AsyncClient, _: Any) -> object:
    """The Core's token on a page: the Core is not a browser, and the reason says so (dec. C.3).

    One reason for one fact, whichever surface it knocks on (M17.2 dec. K.3): the counter is
    ``core_on_a_page`` since there are two prefixes, and a name that said «companion» would tell
    whoever reads ``/diagnostics`` something false.
    """
    return await client.get("/companion/")


SESSION_PATH: Final = f"/sessions/{uuid.UUID(int=7)}/v1/messages"
"""The gateway of a guided session nobody opened (M14.3, ADR 0060)."""


async def _a_session_from_elsewhere(client: AsyncClient, anonymous: AsyncClient, _: Any) -> object:
    """A session's path from a socket that is not loopback at both ends — the test client's host
    is ``ela``, not an address —: a session never calls from elsewhere (M14.3)."""
    return await anonymous.post(SESSION_PATH, content=b"{}", headers={SESSION_KEY_HEADER: OTHER})


async def _the_core_on_a_session(
    client: AsyncClient, anonymous: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> object:
    """The Core's token presented as a session's, from this machine: the Core is not a session."""
    monkeypatch.setattr(security, "from_this_machine", lambda request: True)
    return await anonymous.post(SESSION_PATH, content=b"{}", headers={SESSION_KEY_HEADER: TOKEN})


async def _a_form_from_somewhere_else(
    client: AsyncClient, anonymous: AsyncClient, _: Any
) -> object:
    """A ``POST`` under the prefix with no ``Origin``: ``Lax`` and this check, one each (C.1)."""
    return await anonymous.post("/companion/enroll", data={"code": "x" * 43})


PRODUCED_BY: dict[Anonymous, Producer] = {
    Anonymous.MISSING: _nothing_presented,
    Anonymous.CORE_ON_A_PAGE: _the_core_on_a_page,
    Anonymous.NOT_FROM_ELA: _a_form_from_somewhere_else,
    Anonymous.UNKNOWN_CREDENTIAL: _a_credential_nobody_knows,
    Anonymous.UNKNOWN_NODE: _a_node_nobody_enrolled,
    Anonymous.UNKNOWN_CODE: _a_code_nobody_issued,
    Anonymous.EXPIRED_CODE: _a_code_past_its_expiry,
    Anonymous.CORE_ON_A_NODE_ROUTE: _the_core_on_a_node_route,
    Anonymous.CORE_ON_A_SESSION: _the_core_on_a_session,
    Anonymous.SESSION_FROM_ELSEWHERE: _a_session_from_elsewhere,
}
"""One request per reason — the user's condition on the six (2026-09-11): a reason no request can
produce does not enter."""


REFUSED_WITH: dict[Anonymous, int] = {reason: 401 for reason in Anonymous}
REFUSED_WITH[Anonymous.NOT_FROM_ELA] = 403
"""Every anonymous refusal is a ``401``, and one is not: a form that did not come from ELA is
**authenticated or not** a separate question — nothing is being told about who is known (ADR 0023
§7), only that this request did not start on a page of ELA (M12.5 dec. C.1)."""


def test_every_anonymous_reason_has_a_request_that_produces_it() -> None:
    assert set(PRODUCED_BY) == set(Anonymous)
    assert set(REFUSED_WITH) == set(Anonymous)


@pytest.mark.parametrize("reason", list(Anonymous), ids=[reason.value for reason in Anonymous])
async def test_each_anonymous_reason_is_counted_by_its_request_and_by_nothing_else(
    reason: Anonymous,
    client: AsyncClient,
    anonymous: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = await PRODUCED_BY[reason](client, anonymous, monkeypatch)

    assert getattr(response, "status_code", None) == REFUSED_WITH[reason]
    assert (await client.get("/diagnostics")).json()["refused"] == {reason.value: 1}


# ----------------------------------------------------------------------------------------
# What M12.5 leans on: a middleware may read a field of the form (M12.5 dec. C.3, rule 1)
# ----------------------------------------------------------------------------------------

ANSWERED: Final = 5.0
"""Seconds to wait for an answer that, when the body is replayed, is there at once."""
FORM: Final = {"code": "c" * 43, "name": "iPhone", "os": "IOS"}
"""The enrolment form of the companion: the credential, and the two fields the page declares."""


def fields(body: bytes) -> dict[str, str]:
    """An ``application/x-www-form-urlencoded`` body, read with the standard library.

    Not ``request.form()``: Starlette parses a form only with ``python-multipart`` installed
    (``starlette/requests.py``, the assertion in ``_get_form``), and a third-party parser for
    file uploads is a large thing to add for three fields — and a page able to read
    ``multipart/form-data`` is a page that accepts a file. The companion's form is urlencoded,
    and this is how the middleware and the route will read it.
    """
    return dict(parse_qsl(body.decode("utf-8", "replace")))


async def test_a_middleware_reads_a_field_of_the_form_and_the_route_still_gets_the_body() -> None:
    """The platform guarantee ``POST /companion/enroll`` rests on, pinned before the code exists.

    Rule 1 of M12.5 dec. C.3 puts the companion's code where a browser can put it — a field of the
    form — and keeps the resolution of every credential inside the middleware (D10): so the
    middleware has to read ``code`` from the body, and the route has to find that same body
    afterwards, whole. Starlette makes that true by caching what a middleware consumed and
    replaying it downstream (``starlette.middleware.base._CachedRequest``); nothing in ELA does.

    It is therefore a test of somebody else's promise, which is why it is written **before** the
    code of C.3 (§«Rischi»: measured by hand on 2026-09-19 with these versions, and a test keeps
    it). The day an upgrade stops replaying the body it fails here — on a throwaway application of
    ten lines — instead of failing on the one page an iPhone has to reach.

    The wait is bounded because the negative case, tried against a middleware that eats the body
    and hands on the empty stream, is not a wrong answer but **no answer**: the route stays waiting
    for a body that never arrives. :data:`ANSWERED` is not a threshold on how fast anything is —
    with the replay the answer is already there — it is what turns a deadlock into a sentence.
    """
    seen: dict[str, str | None] = {}
    app = FastAPI()

    @app.middleware("http")
    async def read_the_code(request: Request, call_next: Call) -> Response:
        seen["code"] = fields(await request.body()).get("code")
        return await call_next(request)

    @app.post("/companion/enroll")
    async def enroll(request: Request) -> dict[str, str]:
        return fields(await request.body())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://ela.test") as client:
        try:
            response = await asyncio.wait_for(client.post("/companion/enroll", data=FORM), ANSWERED)
        except TimeoutError:  # pragma: no cover — the body was consumed and not replayed
            pytest.fail("the route is waiting for a body the middleware consumed")

    assert seen == {"code": FORM["code"]}, "the middleware could not read the field"
    assert response.json() == FORM, "the route was left without the body the middleware read"


# --------------------------------------------------------------------------------------
# The pair of addresses dec. J reads, and what is not an address at all
# --------------------------------------------------------------------------------------


def a_request(client: object, server: object) -> Request:
    """A request with the two ends of its socket set, and nothing else: what dec. J reads."""
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
            "client": client,
            "server": server,
        }
    )


@pytest.mark.parametrize(
    ("client", "server", "local"),
    [
        (("127.0.0.1", 123), ("127.0.0.1", 8130), True),
        (("::1", 123), ("::1", 8130), True),
        (("100.70.98.26", 54536), ("100.76.92.39", 8130), False),
        (("127.0.0.1", 1), ("100.76.92.39", 8130), False),
        (("100.70.98.26", 1), ("127.0.0.1", 8130), False),
        (("127.0.0.1", 123), ("ela", 80), False),
        (("127.0.0.1", 123), None, False),
        (None, ("127.0.0.1", 8130), False),
    ],
    ids=[
        "both ends loopback",
        "both ends loopback, v6",
        "the phone on the tailnet",
        "a forged source on a tailnet socket",
        "a tailnet peer on a loopback socket",
        "a host name, which is not an address",
        "a server ASGI did not set",
        "a client ASGI did not set",
    ],
)
def test_only_a_pair_of_loopback_addresses_is_this_machine(
    client: object, server: object, local: bool
) -> None:
    """M17.2 dec. J, and dec. 9 of its review: the **pair**, and nothing the caller declares.

    The fourth case is the one the pair exists for — P0 measured that a connection coming in on
    the tailnet interface carries that address as the sockname, which the caller does not choose.
    The last three are §33: a name is not an address, and an address ASGI did not set is not an
    address either, so neither is a yes.
    """
    assert from_this_machine(a_request(client, server)) is local


def test_a_code_is_not_an_identity_that_signs() -> None:
    """The exhaustive match of M17.2 dec. 6: every member of ``Kind`` has its branch, and the one
    that is not a person and not a machine says so instead of falling through to ``DEVICE``."""
    with pytest.raises(ValueError, match="not an identity that signs"):
        _ = Identity(Kind.CODE, code="x").actor


def test_a_session_is_not_an_identity_that_signs() -> None:
    """The sixth kind (M14.3): a guided session calls its gateway, and signs nothing."""
    with pytest.raises(ValueError, match="not an identity that signs"):
        _ = Identity(Kind.SESSION).actor


def test_every_kind_has_its_actor_and_none_falls_through() -> None:
    """The test half of the two defences: ``mypy`` stops whoever adds a member, this stops
    whoever gives it the wrong branch."""
    node = DeviceId(uuid.UUID(PLACEHOLDER))
    signed = {
        Kind.CORE: Identity(Kind.CORE).actor.kind,
        Kind.NODE: Identity(Kind.NODE, device_id=node).actor.kind,
        Kind.COMPANION: Identity(Kind.COMPANION, device_id=node).actor.kind,
        Kind.CONSOLE: Identity(Kind.CONSOLE, device_id=node).actor.kind,
    }

    assert set(signed) | {Kind.CODE, Kind.SESSION} == set(Kind), "a member with no branch here"
    assert signed[Kind.NODE] is ActorKind.DEVICE
    assert {signed[Kind.CORE], signed[Kind.COMPANION], signed[Kind.CONSOLE]} == {ActorKind.USER}


@pytest.mark.parametrize(
    ("path", "found"),
    [
        (f"/sessions/{uuid.UUID(int=7)}/v1/messages", uuid.UUID(int=7)),
        (f"/sessions/{uuid.UUID(int=7)}", None),
        ("/sessions/not-a-step/v1/messages", None),
        ("/tasks/sessions/x/y", None),
    ],
)
def test_a_session_s_ground_is_its_step_and_a_path_under_it(
    path: str, found: uuid.UUID | None
) -> None:
    """M14.3: ``/sessions/<step>/…``, and nothing that only looks like it."""
    assert security.session_of(path) == found


@pytest.mark.parametrize(
    ("headers", "reason"),
    [({}, "missing"), ({SESSION_KEY_HEADER: OTHER}, "unknown_credential")],
    ids=["no-token", "a-token-of-nobody"],
)
async def test_a_session_s_path_from_this_machine_wants_its_own_token(
    client: AsyncClient,
    anonymous: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    headers: dict[str, str],
    reason: str,
) -> None:
    monkeypatch.setattr(security, "from_this_machine", lambda request: True)

    answer = await anonymous.post(SESSION_PATH, content=b"{}", headers=headers)

    assert answer.status_code == 401
    assert (await client.get("/diagnostics")).json()["refused"] == {reason: 1}
