"""Driving the CLI in a test, against the real API, without opening a socket.

The CLI is synchronous and the application is ASGI, so the two live on different sides of a
thread: the test's event loop holds ELA and the app, ``CliRunner`` runs in a worker thread, and
:class:`LoopTransport` carries each request across — ``run_coroutine_threadsafe`` onto the loop
that owns the database, the answer back to the thread that asked.

It costs these thirty lines and it buys the thing the milestone is about: every command is
exercised against the API it will really talk to, so a CLI and an API that disagree fail here
rather than on a user's machine. And nothing here opens a socket — ``ASGITransport`` opens
nothing, and this class is not one of the transports of ``httpx`` that ``tests/conftest.py``
makes unusable for every test.

**And the tree of the commands is built once in a process** (M9.10, repair 3): :func:`the_tree`.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from click.testing import Result
from fastapi import FastAPI
from httpx import ASGITransport
from typer import Typer, rich_utils
from typer import testing as typer_testing
from typer.testing import CliRunner

from ela.api import create_app
from ela.cli import client
from ela.cli.app import app as ela_app
from ela.composition import Ela, Settings, build
from ela.testing.fakes import FakeClock, FakePower
from tests.composition.support import create_schema

__all__ = [
    "Cli",
    "LoopTransport",
    "_output_without_a_terminal",
    "cli",
    "clocked_cli",
    "plain",
    "refusing",
    "the_tree",
    "unreachable",
]

ANSI = re.compile(r"\x1b\[[0-9;]*m")
"""The colour escape sequences: the only ones Rich puts in a command's output."""

WIDTH = 100
"""One width on every machine. A panel wrapped at a different column is a different string, and
an assertion on the text would otherwise depend on the terminal the suite happens to run in."""


BUILD = typer_testing._get_command  # noqa: SLF001 — the name CliRunner builds the tree by
"""``typer.main.get_command``, as ``CliRunner.invoke`` calls it: what makes a tree."""

_kept: list[tuple[list[object], Any]] = []
"""The tree of ELA's commands and what it was built from: one, or none yet."""


def made_of(app: Typer) -> list[object]:
    """All that typer reads to build the tree of ``app``: the application, its callback, its
    commands and its groups with every field of theirs, and so on down the groups. Compared by
    identity (:func:`the_tree`): a command added, taken away or replaced, or a field put to another
    value, makes another list."""
    parts: list[object] = [app, *vars(app).values()]
    for info in (app.info, app.registered_callback, *app.registered_commands):
        parts += [info, *(vars(info).values() if info is not None else ())]
    for group in app.registered_groups:
        parts += [group, *vars(group).values()]
        if group.typer_instance is not None:
            parts += made_of(group.typer_instance)
    return parts


def the_tree(app: Typer) -> Any:
    """**The tree of ELA's commands, built once in a process** (M9.10, repair 3).

    ``CliRunner.invoke`` builds the whole tree at every call, and the suite makes thousands; the
    product builds it once, when it starts, and what an invocation changes lives in its context and
    not in the tree. Only ELA's application is kept, and only while it is made of the very same
    registrations (:func:`made_of`): any other application, and ELA's own with one command more, is
    built as before."""
    if app is not ela_app:
        return BUILD(app)
    parts = made_of(app)
    if _kept:
        before, tree = _kept[0]
        if len(before) == len(parts) and all(a is b for a, b in zip(before, parts, strict=True)):
            return tree
    tree = BUILD(app)
    _kept[:] = [(parts, tree)]
    return tree


typer_testing._get_command = the_tree  # noqa: SLF001


def plain(text: str) -> str:
    """``text`` with the colour taken out — the net under :func:`_output_without_a_terminal`.

    The fixture is what makes the output plain; this is what makes an assertion hold even if one
    day it does not, because a sequence between ``-`` and ``-approval`` breaks ``in`` silently and
    breaks ``not in`` worse: the substring is absent and the test passes for the wrong reason.
    """
    return ANSI.sub("", text)


@pytest.fixture(autouse=True)
def _output_without_a_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    """No colour and a fixed width for every CLI test, here once rather than in each assertion.

    Typer decides at **import** whether it is writing to a terminal: ``FORCE_TERMINAL`` is true
    when ``GITHUB_ACTIONS``, ``FORCE_COLOR`` or ``PY_COLORS`` is set (``typer/rich_utils.py``). On
    GitHub Actions it therefore colours a stream nobody is watching, and Rich's option highlighter
    — whose ``switch`` pattern matches ``-approval`` inside ``--approval``, because the leading
    ``-`` is a non-word character — writes the option as two styled spans. The literal
    ``--approval`` is then nowhere in the output: that is why CI failed while the machine passed.

    Unsetting the variables is not enough, since the decision was taken when the module was
    imported; the constant is replaced too, and the width with it.
    """
    for name in ("GITHUB_ACTIONS", "FORCE_COLOR", "PY_COLORS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("COLUMNS", str(WIDTH))
    monkeypatch.setattr(rich_utils, "FORCE_TERMINAL", False)
    monkeypatch.setattr(rich_utils, "MAX_WIDTH", WIDTH)


class LoopTransport(httpx.BaseTransport):
    """A synchronous transport that hands the request to an ASGI app on another event loop."""

    def __init__(self, application: FastAPI, loop: asyncio.AbstractEventLoop) -> None:
        self._asgi = ASGITransport(app=application)
        self._loop = loop
        self.requests: list[httpx.Request] = []
        """Every request that went through, so a test can assert what the CLI *asked* and not
        only what it printed (M8.3: ``audit tail`` must ask for ``n`` rows, not for all of them)."""

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        request.read()
        self.requests.append(request)

        async def call() -> httpx.Response:
            answer = await self._asgi.handle_async_request(
                httpx.Request(
                    request.method,
                    request.url,
                    headers=request.headers,
                    content=request.content,
                )
            )
            await answer.aread()
            return httpx.Response(
                answer.status_code, headers=answer.headers, content=answer.content
            )

        return asyncio.run_coroutine_threadsafe(call(), self._loop).result()


class Cli:
    """``await cli("task", "list")``: the command line, run in a thread, with its result.

    ``transport`` is the one it talks through, kept here so that a test which needs a client of
    its own — one carrying the wrong token — can reach the same application.
    """

    def __init__(self, transport: httpx.BaseTransport, application: Typer = ela_app) -> None:
        self.transport = transport
        self._runner = CliRunner()
        self._app = application

    async def __call__(self, *arguments: str, input: str | None = None) -> Result:
        """``input`` is what the command finds on its stdin — a pipe, never a terminal."""
        return await asyncio.to_thread(self._runner.invoke, self._app, list(arguments), input=input)


def unreachable(request: httpx.Request) -> httpx.Response:
    """What a transport does when nothing is listening at the other end."""
    raise httpx.ConnectError("connection refused", request=request)


def refusing(status: int, body: str, content_type: str = "text/plain") -> httpx.MockTransport:
    """A transport that answers an error whose body is not ELA's own error shape."""

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=body, headers={"content-type": content_type})

    return httpx.MockTransport(answer)


@pytest.fixture
async def cli(ela: Ela, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Cli]:
    """The CLI, pointed at a real ELA served in this process.

    ``connect`` is the seam (ADR 0024 §3): the commands call it by name, so replacing it here
    replaces the transport for every one of them and for nothing else.
    """
    application = create_app(ela)
    transport = LoopTransport(application, asyncio.get_running_loop())
    monkeypatch.setattr(
        client, "connect", lambda: client.open_client(ela.settings.api, transport=transport)
    )
    async with application.router.lifespan_context(application):
        yield Cli(transport)


@pytest.fixture
async def clocked_cli(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Cli, FakeClock]]:
    """The CLI, pointed at an ELA built on a clock the test moves (M17.2b).

    For the commands whose answer is the order of outcomes: on the real clock two runs may end in
    one instant, and a tie broken by insertion gives the opposite order — a precondition the test
    did not build. ``build(settings, clock=…)``, because ``transition`` reads the engine's clock.
    """
    await create_schema(settings.persistence.db_url)
    clock = FakeClock(datetime.now(UTC))
    built = await build(settings, clock=clock, power=FakePower())
    try:
        application = create_app(built)
        transport = LoopTransport(application, asyncio.get_running_loop())
        monkeypatch.setattr(
            client, "connect", lambda: client.open_client(built.settings.api, transport=transport)
        )
        async with application.router.lifespan_context(application):
            yield Cli(transport), clock
    finally:
        await built.aclose()
