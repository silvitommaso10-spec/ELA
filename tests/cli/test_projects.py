"""``ela project login``: a local command, whose life is that of Claude Code in the fence of a login
(M14.7, ADR 0083 §8). The function under it is replaced: what is under test is the command — that
somebody is there, what is shown, what is said of each ending, and how it leaves."""

from __future__ import annotations

import asyncio
import os
import signal
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from ela.cli import projects as command
from ela.cli.app import app
from ela.cli.errors import CONFIGURATION, OK, REFUSED
from ela.composition.fences import LoginEnd, Outcome
from tests.machines import POSIX, needs

runner = CliRunner()


def logging_in(
    monkeypatch: pytest.MonkeyPatch, end: LoginEnd, *, shown: bytes = b""
) -> list[dict[str, Any]]:
    asked: list[dict[str, Any]] = []

    async def instead(settings: Any, **given: Any) -> LoginEnd:
        asked.append({"settings": settings, **given})
        given["show"](shown)
        return end

    monkeypatch.setattr(command, "claude_login", instead)
    monkeypatch.setattr(command, "on_a_terminal", lambda: True)
    monkeypatch.setattr(command.Settings, "load", staticmethod(lambda: "the settings"))
    monkeypatch.setattr(command, "keyboard", lambda: 42)  # the runner's own stdin has no number
    return asked


@pytest.fixture
def _a_keyboard(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Any]:
    def run(end: LoginEnd, shown: bytes = b"") -> tuple[Any, list[dict[str, Any]]]:
        asked = logging_in(monkeypatch, end, shown=shown)
        return runner.invoke(app, ["project", "login"]), asked

    return run


def test_a_login_that_is_kept_is_said_and_is_a_success(_a_keyboard: Any) -> None:
    result, asked = _a_keyboard(LoginEnd(Outcome.KEPT), b"Open https://claude.example\r\n")

    assert result.exit_code == OK
    assert "Ctrl-C leaves without doing it" in result.output
    assert "Open https://claude.example" in result.output  # what Claude Code prints, as it is
    assert "the login is done, and it is kept" in result.output
    assert asked[0]["settings"] == "the settings" and asked[0]["keyboard"] == 42


@pytest.mark.parametrize("outcome", [one for one in Outcome if one is not Outcome.KEPT])
def test_every_other_ending_is_a_refusal_and_never_says_that_it_is_done(
    _a_keyboard: Any, outcome: Outcome
) -> None:
    result, _ = _a_keyboard(LoginEnd(outcome))

    assert result.exit_code == REFUSED
    assert "it is kept" not in result.output
    assert command._ENDINGS[outcome] in " ".join(result.output.split())


def test_the_keyboard_is_the_terminal_the_command_is_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with (tmp_path / "terminal").open("w+", encoding="utf-8") as terminal:
        monkeypatch.setattr("sys.stdin", terminal)
        assert command.keyboard() == terminal.fileno()


def test_every_ending_has_its_sentence_and_no_two_have_the_same() -> None:
    assert set(command._ENDINGS) == set(Outcome)
    assert len(set(command._ENDINGS.values())) == len(Outcome)


def test_what_helps_whoever_helps_is_said(_a_keyboard: Any) -> None:
    ended = LoginEnd(
        Outcome.NOT_FINISHED, "it was listening beyond this Mac", ("Login failed: …",), ("a.com",)
    )
    result, _ = _a_keyboard(ended)

    said = " ".join(result.output.split())
    assert "why: it was listening beyond this Mac" in said
    assert "Claude Code wrote: Login failed: …" in said
    assert "it asked for hosts a login does not need: a.com" in said


def test_nobody_there_is_a_wrong_invocation_and_nothing_begins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = logging_in(monkeypatch, LoginEnd(Outcome.KEPT))
    monkeypatch.undo()  # the runner's own stdin is not a terminal: the real question is asked
    result = runner.invoke(app, ["project", "login"], input="a-code\n")

    assert result.exit_code == CONFIGURATION and "run this command in a terminal" in result.output
    assert asked == []


@needs(POSIX)
def test_ctrl_c_ends_the_login_and_not_the_command(monkeypatch: pytest.MonkeyPatch) -> None:
    """The interrupt reaches the one who puts the terminal back, and the command says how it
    ended."""

    async def waits(settings: Any, *, interrupted: asyncio.Event, **_: Any) -> LoginEnd:
        os.kill(os.getpid(), signal.SIGINT)
        await asyncio.wait_for(interrupted.wait(), 10)
        return LoginEnd(Outcome.NOT_FINISHED, "you interrupted it")

    logging_in(monkeypatch, LoginEnd(Outcome.KEPT))
    monkeypatch.setattr(command, "claude_login", waits)
    # Built, and not found: a shell starts what it runs in the background with SIGINT ignored.
    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        result = runner.invoke(app, ["project", "login"])
        after = signal.getsignal(signal.SIGINT)
    finally:
        signal.signal(signal.SIGINT, before)

    assert result.exit_code == REFUSED and "why: you interrupted it" in result.output
    assert after is signal.default_int_handler


def test_where_there_is_no_signal_to_hear_the_login_still_says_why(
    monkeypatch: pytest.MonkeyPatch, _a_keyboard: Any
) -> None:
    """On Windows a loop hears no signal, and there is no fence: the reason is the fence's."""

    def no_signal(*_: Any) -> None:
        raise NotImplementedError

    monkeypatch.setattr(asyncio.SelectorEventLoop, "add_signal_handler", no_signal)
    result, _ = _a_keyboard(LoginEnd(Outcome.NOT_STARTED, "this machine has no fence"))
    assert result.exit_code == REFUSED and "why: this machine has no fence" in result.output
