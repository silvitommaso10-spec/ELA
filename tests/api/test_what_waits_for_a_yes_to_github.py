"""What every surface says of a project that asked to send its work to GitHub (M14.7, decision 215).

**The invariant**: a surface says «say yes or no to what would go to GitHub» if and only if there is
a question somebody can answer. For every reason the Mac can hold the work — read from the code,
:mod:`tests.executive.holding` — and for every state of the question: open, a yes that lasts, a yes
that is over, a no. The project went on asking for the yes it had, for as long as the Mac was held.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient

from ela.api import project_words
from ela.cli import client
from ela.cli.projects import WAITS_FOR_THE_WHOLE
from ela.domain import ApprovalId, ApprovalStatus, ErrorMetadata, ProjectId, TaskId
from ela.ports import NOT_ANSWERED, NOT_CLOSED
from ela.testing.fakes import FakeClock
from tests.api.projects import Served
from tests.api.test_companion_projects import iphone
from tests.api.test_console_projects import console
from tests.api.test_projects import shown
from tests.api.test_projects_on_github import answers, asking, clock, question, served
from tests.cli.support import Cli, LoopTransport, _output_without_a_terminal, plain
from tests.design import markup
from tests.executive.holding import OF_THE_GROUND, OF_THE_ROOM, REASONS

__all__ = ["_output_without_a_terminal", "clock", "served"]

IN_ENGLISH = "say yes or no to what would go to GitHub"
IN_ITALIAN = "di' sì o no a ciò che andrebbe su GitHub"
assert WAITS_FOR_THE_WHOLE != IN_ENGLISH


@dataclass
class Surfaces:
    """Everything that says where a project stands, looked at one after another."""

    served: Served
    project: str
    mac: AsyncClient
    phone: AsyncClient
    ela: Cli

    async def page(self, browser: AsyncClient, path: str) -> tuple[str, str]:
        answer = await browser.get(path)
        assert answer.status_code == 200, answer.text
        return answer.text, markup.parse(answer.text).text()

    async def ask(self) -> dict[str, bool]:
        """Of each surface, whether it says that there is an answer to give."""
        said: dict[str, bool] = {}
        (row,) = (await self.served.client.get("/projects")).json()
        whole = await shown(self.served, self.project)
        for name, one in (("GET /projects", row), ("GET /projects/{id}", whole)):
            said[f"{name}: needs"] = one["needs"] == "sending"
            said[f"{name}: what"] = one["what"] == IN_ENGLISH
        said["GET /projects/{id}: github.asks"] = whole["github"]["asks"] is not None
        for name, browser, at in (("mac", self.mac, "console"), ("phone", self.phone, "companion")):
            source, text = await self.page(browser, f"/{at}/project?id={self.project}")
            said[f"{name}, the project"] = IN_ITALIAN in text
            said[f"{name}, the way to the question"] = f"/{at}/approval?id=" in source
            _, text = await self.page(browser, f"/{at}/projects")
            said[f"{name}, the projects"] = IN_ITALIAN in text
        _, text = await self.page(self.phone, "/companion/")
        said["phone, the first page"] = IN_ITALIAN in text
        for words in (("list",), ("show", self.project)):
            text = plain((await self.ela("project", *words)).stdout)
            said[f"ela project {words[0]}: what"] = IN_ENGLISH in text
            said[f"ela project {words[0]}: next"] = "ela approvals" in text
        return said

    async def texts(self) -> dict[str, str]:
        """The project on each surface, as one reads it."""
        said = {}
        for name, browser, at in (("mac", self.mac, "console"), ("phone", self.phone, "companion")):
            said[name] = (await self.page(browser, f"/{at}/project?id={self.project}"))[1]
        said["terminal"] = plain((await self.ela("project", "show", self.project)).stdout)
        return said

    async def hold(self, are: bool) -> dict[str, bool]:
        """The invariant, now: they all ask, or none does — and they ask when there is a question
        that can be answered, which is what ``GET /approvals`` lists."""
        waiting = (await self.served.client.get("/approvals")).json()
        assert bool(waiting) is are
        said = await self.ask()
        assert said == dict.fromkeys(said, are)
        return said


@pytest.fixture
async def seen(
    served: Served, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Surfaces, dict[str, Any]]]:
    """A project that asks to send its first stage, and everybody who looks at it."""
    loop = asyncio.get_running_loop()
    transport = LoopTransport(served.app, loop)
    settings = served.ela.settings.api
    monkeypatch.setattr(client, "connect", lambda: client.open_client(settings, transport))
    project, asked = await asking(served)
    async with AsyncExitStack() as those:
        mac = await those.enter_async_context(console(served))
        phone = await those.enter_async_context(iphone(served))
        yield Surfaces(served, project, mac, phone, Cli(transport)), asked


async def looks(served: Served, project: str) -> None:
    """The room looks again, as it does every minute."""
    served.ela.projects.wake(ProjectId(UUID(project)))
    await served.still(ProjectId(UUID(project)))


def held(served: Served, monkeypatch: pytest.MonkeyPatch, why: ErrorMetadata | None) -> None:
    """Hold the Mac for this reason, by the door it comes in by; or let it go."""
    room, broke = served.ela.projects, OF_THE_ROOM[-1]
    alive = why is not None and why.code == NOT_CLOSED

    async def ground() -> ErrorMetadata | None:
        if why is not None and why.code == broke.code:
            raise RuntimeError("the Mac could not be read")
        return None if alive else why

    async def stop(project: ProjectId) -> bool:
        return not alive

    monkeypatch.setattr(room, "_ground", ground)
    monkeypatch.setattr(served.sessions, "stop", stop)
    if alive:
        room._alive.update(room._turns)  # noqa: SLF001 — every project there is


@pytest.mark.parametrize("why", REASONS, ids=lambda one: str(one.code))
async def test_a_surface_asks_if_and_only_if_there_is_a_question_to_answer(
    seen: tuple[Surfaces, dict[str, Any]],
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    why: ErrorMetadata,
) -> None:
    all_of_them, asked = seen
    served, project = all_of_them.served, all_of_them.project
    await all_of_them.hold(True)
    held(served, monkeypatch, why)
    await looks(served, project)
    await all_of_them.hold(True)  # what waits for the user is not hidden by what holds the Mac
    assert (await answers(served, project, asked, "approve")).status_code == 200
    await looks(served, project)
    for after in (timedelta(0), timedelta(minutes=59), timedelta(minutes=1), timedelta(hours=9)):
        clock.advance(after)
        await looks(served, project)
        await all_of_them.hold(False)
        now = await shown(served, project)
        assert (now["state"], now["reason"]) == ("waits", why.code), after
    held(served, monkeypatch, None)
    await looks(served, project)
    await all_of_them.hold(True)  # the hour went by: it is there again
    assert served.host.did == []


@pytest.mark.parametrize("why", [None, *REASONS], ids=lambda one: getattr(one, "code", "free"))
async def test_after_a_no_no_surface_asks(
    seen: tuple[Surfaces, dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    why: ErrorMetadata | None,
) -> None:
    all_of_them, asked = seen
    served, project = all_of_them.served, all_of_them.project
    held(served, monkeypatch, why)
    assert (await answers(served, project, asked, "deny")).status_code == 200
    await looks(served, project)
    await all_of_them.hold(False)
    assert served.host.did == []


async def said_and_not_heard(served: Served, asked: dict[str, Any], status: ApprovalStatus) -> None:
    """The answer is written, and the room did not look yet: the seconds between the two."""
    one = await served.ela.approvals.respond(
        ApprovalId(UUID(asked["id"])), status=status, responded_by="t", now=served.ela.clock.now()
    )
    task = TaskId(UUID(asked["task_id"]))
    if status is ApprovalStatus.GRANTED:
        await served.ela.engine.approve(task, one)
    else:
        await served.ela.engine.deny(task, approval=one)


@pytest.mark.parametrize("status", [ApprovalStatus.GRANTED, ApprovalStatus.REJECTED])
async def test_between_the_answer_and_what_comes_of_it_the_work_is_about_to_go_on(
    seen: tuple[Surfaces, dict[str, Any]], clock: FakeClock, status: ApprovalStatus
) -> None:
    all_of_them, asked = seen
    await said_and_not_heard(all_of_them.served, asked, status)
    for after in (timedelta(0), timedelta(hours=2)):  # a Mac that slept: nobody looked for hours
        clock.advance(after)
        await all_of_them.hold(False)
        now = await shown(all_of_them.served, all_of_them.project)
        assert (now["state"], now["what"]) == ("working", "it is about to go on")
        texts = await all_of_them.texts()
        assert "it is about to go on" in texts.pop("terminal")
        assert all("sta per andare avanti" in one for one in texts.values())


async def test_a_question_nobody_answered_in_time_is_not_one_to_answer(
    seen: tuple[Surfaces, dict[str, Any]], clock: FakeClock
) -> None:
    """It is over at the instant the question said, and the room finds it within a minute."""
    all_of_them, asked = seen
    clock.advance(datetime.fromisoformat(asked["expires_at"]) - clock.now())
    await all_of_them.hold(False)
    now = await shown(all_of_them.served, all_of_them.project)
    assert (now["state"], now["reason"]) == ("waits", NOT_ANSWERED)
    assert all(
        "ha risposto in tempo" in one or "answered in time" in one
        for one in (await all_of_them.texts()).values()
    )
    await looks(all_of_them.served, all_of_them.project)
    now = await shown(all_of_them.served, all_of_them.project)
    assert (now["needs"], now["reason"]) == ("resume", NOT_ANSWERED)


async def test_the_question_of_a_task_that_was_stopped_is_not_one_to_answer(
    seen: tuple[Surfaces, dict[str, Any]],
) -> None:
    """Its approval stays as it was: what cannot be answered any more is its task (ADR 0015 §6)."""
    all_of_them, asked = seen
    task = TaskId(UUID(asked["task_id"]))
    await all_of_them.served.ela.engine.cancel(task, reason="no more")
    await all_of_them.hold(False)


# What is said ------------------------------------------------------------------------------------


@pytest.mark.parametrize("why", OF_THE_GROUND, ids=lambda one: str(one.code))
async def test_what_holds_the_yes_and_until_when_it_lasts_are_on_every_surface(
    seen: tuple[Surfaces, dict[str, Any]],
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    why: ErrorMetadata,
) -> None:
    all_of_them, asked = seen
    served, project = all_of_them.served, all_of_them.project
    held(served, monkeypatch, why)
    given = clock.now()
    assert (await answers(served, project, asked, "approve")).status_code == 200
    ends = given + timedelta(hours=1)
    whole, here = await shown(served, project), project_words.at(ends)
    (row,) = (await served.client.get("/projects")).json()
    for one in (whole, row):
        until = datetime.fromisoformat(one["yes"]["until"])
        assert (until, one["yes"]["over"]) == (ends, False)
        assert (one["why"], one["until"]) == (why.message, None)
    assert whole["reports"][0]["yes"] == whole["yes"]
    assert all(one["yes"] is None for one in whole["reports"][1:])
    in_english = f"it lasts until {ends.astimezone().isoformat(' ', 'minutes')}"
    texts = await all_of_them.texts()
    for name in ("mac", "phone"):
        now, reports = texts[name].split("I resoconti delle sessioni")
        assert f"il tuo sì vale fino al {here}" in now, name
        assert why.message in now and "aspetta altro" in now
        assert "ELA te lo richiede" not in texts[name]
        assert f"vale fino al {here}" in reports, "the report too"
    assert texts["terminal"].count(in_english) == 2, "the project, and its last report"
    assert why.message in texts["terminal"] and "asks you again" not in texts["terminal"]
    clock.advance(timedelta(hours=1))
    await looks(served, project)
    whole = await shown(served, project)
    assert whole["yes"]["over"] and whole["reports"][0]["yes"] == whole["yes"]
    texts = await all_of_them.texts()
    for name in ("mac", "phone"):
        for part in texts[name].split("I resoconti delle sessioni"):
            assert f"è scaduto il {here}" in part and "ELA te lo richiede" in part, name
        assert why.message in texts[name]
    assert "asks you again when this Mac can go on" in texts["terminal"]
    assert f"it was over at {ends.astimezone().isoformat(' ', 'minutes')}" in texts["terminal"]
    held(served, monkeypatch, None)
    await looks(served, project)
    whole = await shown(served, project)
    assert whole["yes"] is None and whole["reports"][0]["yes"] is None
    assert (await question(served))["id"] != asked["id"]
