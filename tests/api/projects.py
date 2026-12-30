"""An ELA served with the projects of a test (M14.7): everything is the real one, and only the
sessions of Claude Code, its GitHub and its bell are the fakes'."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ela.api import create_app
from ela.composition import Ela, Settings, build, root
from ela.composition.system import charge_nobody_reads
from ela.domain import PowerSource, ProjectId
from ela.testing.fakes import FakeBell, FakeClock, FakeCodeHost, FakeProjectSession
from tests.api.support import AUTHORIZED, BASE

PATIENCE = 60.0
"""How long a test waits for something that has to happen: a deadline for a test that is red, never
a time a green one takes. With the coverage on and the machine busy, a project of four sessions took
more than five seconds."""


@dataclass
class Battery:
    """The battery of the Mac: nobody can read it, until a test says how much is left."""

    left: int | None = None

    async def read(self) -> tuple[PowerSource, int | None]:
        if self.left is None:
            return await charge_nobody_reads()
        return PowerSource.BATTERY, self.left


@dataclass
class Served:
    ela: Ela
    app: FastAPI
    client: AsyncClient
    sessions: FakeProjectSession
    bell: FakeBell
    host: FakeCodeHost
    battery: Battery

    async def still(self, project: ProjectId, then: Callable[[], bool] = lambda: True) -> None:
        """Until nothing of the project goes on by itself, and nothing is told of it."""
        room = self.ela.projects
        async with asyncio.timeout(PATIENCE):
            while project in room._walks or project in room._tells or not then():  # noqa: SLF001
                await asyncio.sleep(0.01)


@asynccontextmanager
async def serving(
    monkeypatch: pytest.MonkeyPatch, *, clock: FakeClock | None = None
) -> AsyncIterator[Served]:
    """An ELA over the database already there, its start-up run, its sessions, its bell
    and its GitHub the fakes', on a ``clock`` of the test's if there is one."""
    sessions, bell, host = FakeProjectSession(), FakeBell(), FakeCodeHost()
    battery = Battery()
    monkeypatch.setattr(root, "project_sessions", lambda *_: sessions)
    monkeypatch.setattr(root, "GitHubHost", lambda _: host)
    monkeypatch.setattr(root, "charge_reading", lambda _: battery.read)
    ela = await build(Settings.load(), bell=bell, clock=clock)
    app = create_app(ela)
    try:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url=BASE, headers=AUTHORIZED
            ) as client,
        ):
            yield Served(ela, app, client, sessions, bell, host, battery)
    finally:
        await ela.aclose()
