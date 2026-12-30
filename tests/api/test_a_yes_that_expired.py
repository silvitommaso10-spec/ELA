"""The question that came back because its yes expired, on the phone and on the console (M4.3b,
ADR 0090).

The two pages show ``why`` whenever a question has it (M13.12), so nothing of theirs changes: what
is proved here is that the sentence reaches them on the whole road — the question, the yes, the
hour, the ``run`` after —, for a capability no policy covers, and that the first question has no
such line.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from httpx import ASGITransport, AsyncClient

from tests.api.support import BASE, Clocked, note_plan, queued
from tests.api.test_companion import DECLARED as PHONE
from tests.api.test_companion import ORIGIN, code_for
from tests.api.test_console import DECLARED as COMPUTER
from tests.api.test_console import LOOPBACK, opened, origin
from tests.api.test_console import code_for as code_for_a_console
from tests.design import markup

HOUR = timedelta(hours=1)
EXPIRED = (
    "you said yes to this step, and that yes has expired: it lasted 60 minutes from your answer"
)
TITLE = "Perché te lo chiedo"


async def ran(client: AsyncClient, task: str) -> str:
    return str((await client.post(f"/tasks/{task}/run")).json()["outcome"])


async def the_question(client: AsyncClient) -> dict[str, Any]:
    (found,) = (await client.get("/approvals")).json()
    return dict(found)


async def the_phone(clocked: Clocked, question: str) -> str:
    async with AsyncClient(transport=ASGITransport(app=clocked.app), base_url=BASE) as browser:
        enrolled = await browser.post(
            "/companion/enroll",
            data={"code": await code_for(clocked.client), **PHONE},
            headers=ORIGIN,
        )
        assert enrolled.status_code == 303, enrolled.text
        return (await browser.get(f"/companion/approval?id={question}")).text


async def the_console(clocked: Clocked, question: str) -> str:
    async with opened(clocked.app, LOOPBACK) as browser:
        enrolled = await browser.post(
            "/console/enroll",
            data={"code": await code_for_a_console(clocked.client), **COMPUTER},
            headers=origin(LOOPBACK),
        )
        assert enrolled.status_code == 303, enrolled.text
        return (await browser.get(f"/console/approval?id={question}")).text


def told(page: str) -> dict[str, str]:
    """What a page says of a question, key by key."""
    pairs = [one for one in markup.parse(page).walk() if one.tag == "dl"]
    said = [one.text().strip() for each in pairs for one in each.walk() if one.tag in ("dt", "dd")]
    return dict(zip(said[::2], said[1::2], strict=True))


async def test_the_question_that_came_back_says_why_on_the_phone_and_on_the_console(
    clocked: Clocked,
) -> None:
    client = clocked.client
    task = await queued(client, note_plan())
    assert await ran(client, task) == "waiting_approval"
    first = await the_question(client)
    assert first.get("why") is None, "the first question is today's"
    for page in (await the_phone(clocked, first["id"]), await the_console(clocked, first["id"])):
        assert TITLE not in page

    said = await client.post(f"/tasks/{task}/approve", json={"approval_id": first["id"]})
    assert said.status_code == 200, said.text
    clocked.clock.advance(HOUR)
    assert await ran(client, task) == "waiting_approval"

    again = await the_question(client)
    assert again["id"] != first["id"]
    assert again["why"] == [EXPIRED]
    for page in (await the_phone(clocked, again["id"]), await the_console(clocked, again["id"])):
        assert TITLE in page and EXPIRED in page

    said = await client.post(f"/tasks/{task}/approve", json={"approval_id": again["id"]})
    assert said.status_code == 200, said.text
    assert await ran(client, task) == "completed"


async def test_the_line_of_an_expired_yes_says_nothing_of_a_policy_where_none_could_cover(
    clocked: Clocked,
) -> None:
    """Decision 203 of M14.7: until M4.3b a question had «why» only where a policy could cover the
    step. Now every question that came back has it, and who reads it must not think of a policy: the
    two pages say what they said the first time, and that the yes had expired — nothing else, with
    the same answer to give and the same bell."""
    client = clocked.client
    task = await queued(client, note_plan())
    await ran(client, task)
    first = await the_question(client)
    assert (first["why"], first["beyond"]) == (None, None)
    pages = [await see(clocked, first["id"]) for see in (the_phone, the_console)]
    yes = await client.post(f"/tasks/{task}/approve", json={"approval_id": first["id"]})
    assert yes.status_code == 200, yes.text
    clocked.clock.advance(HOUR)
    await ran(client, task)
    again = await the_question(client)
    assert (again["why"], again["beyond"]) == ([EXPIRED], None)
    for before, see in zip(pages, (the_phone, the_console), strict=True):
        now = await see(clocked, again["id"])
        said, then = told(now), told(before)
        assert said.pop(TITLE) == EXPIRED and said.keys() == then.keys()
        assert not [one for one in said.items() if "policy" in " ".join(one).lower()]
        assert ('value="yes"' in now) == ('value="yes"' in before)
