"""An ELA served with the projects of a test (M14.7): everything is the real one, and only the
sessions of Claude Code are the fake's."""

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
from ela.domain import ProjectId
from ela.testing.fakes import FakeProjectSession
from tests.api.support import AUTHORIZED, BASE


@dataclass
class Served:
    ela: Ela
    app: FastAPI
    client: AsyncClient
    sessions: FakeProjectSession

    async def still(self, project: ProjectId, then: Callable[[], bool] = lambda: True) -> None:
        """Until nothing of the project goes on by itself."""
        async with asyncio.timeout(5):
            while project in self.ela.projects._walks or not then():  # noqa: SLF001
                await asyncio.sleep(0.01)


@asynccontextmanager
async def serving(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Served]:
    """An ELA over the database already there, its start-up run, its sessions the fake's."""
    sessions = FakeProjectSession()
    monkeypatch.setattr(root, "project_sessions", lambda *_: sessions)
    monkeypatch.setattr(root, "charge_reading", lambda _: charge_nobody_reads)
    ela = await build(Settings.load())
    app = create_app(ela)
    try:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url=BASE, headers=AUTHORIZED
            ) as client,
        ):
            yield Served(ela, app, client, sessions)
    finally:
        await ela.aclose()
