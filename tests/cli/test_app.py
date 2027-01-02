"""The ``ela`` command itself: which sub-commands it has, and how it is invoked.

The list is asserted here and against ADR 0024 in ``tests/docs/test_adr_cli.py``: here it is the
shape (every command reachable, nothing hidden), there it is the agreement with the document.
"""

from __future__ import annotations

import runpy

import pytest

import ela.cli.app as commands
from tests.cli.support import Cli
from tests.docs.test_adr_cli import coded_commands


def command_paths() -> set[str]:
    """Every command path the app serves, ``task run`` written as ``task run``.

    A group that answers on its own is a command too (M11.3): ``ela voice`` prints the voices, not a
    help screen, because that is where somebody looks at what ELA is using. Counted with the one
    definition of the generator of STATO (M12.1b), which ``coded_commands()`` reads.
    """
    return coded_commands()


def test_every_command_of_the_milestone_is_there() -> None:
    assert command_paths() == {
        "init",
        "serve",
        "health",
        "diagnostics",
        "approvals",
        "perception",
        "context",
        "spend",
        "task create",
        "task list",
        "task finished",
        "task show",
        "task results",
        "task plan",
        "task run",
        "task approve",
        "task deny",
        "task cancel",
        "audit tail",
        "audit verify",
        "device list",
        "node enroll",
        "node revoke",
        "node run",
        "node window",
        "provider list",
        "policy create",
        "policy list",
        "policy revoke",
        "project login",
        "project logout",
        "project change",
        "project close",
        "project diff",
        "project forget",
        "memory anew",
        "memory correct",
        "memory forget",
        "memory list",
        "memory missing",
        "memory open",
        "memory search",
        "memory show",
        "project list",
        "project model",
        "project new",
        "project resume",
        "project show",
        "project phone",
        "project wish",
        "project unwish",
        "project notice",
        "project stop",
        "project yes",
        "project repository",
        "project whole",
        "question list",
        "question answer",
        "vault status",
        "vault open",
        "vault close",
        "browser status",
        "browser window show",
        "browser window hide",
        "browser open",
        "browser close",
        "voice",
        "voice preview",
        "voice audition",
    }


async def test_the_help_lists_the_groups_without_reaching_ela(cli: Cli) -> None:
    """``--help`` answers with ELA stopped: it is the app talking, not the API."""
    result = await cli("--help")

    assert result.exit_code == 0
    for group in (
        "task",
        "audit",
        "device",
        "provider",
        "policy",
        "project",
        "question",
        "vault",
        "browser",
    ):
        assert group in result.stdout


def test_main_runs_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[bool] = []
    monkeypatch.setattr(commands, "app", lambda: ran.append(True))

    commands.main()

    assert ran == [True]


def test_python_m_ela_cli_runs_main(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[bool] = []
    monkeypatch.setattr(commands, "main", lambda: ran.append(True))

    runpy.run_module("ela.cli.__main__", run_name="__main__")

    assert ran == [True]
