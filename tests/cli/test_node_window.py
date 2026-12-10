"""``ela node window``: a local command, whose life is the window's (M13.11, S2, 7; ADR 0079 §6).

The function under it is replaced: what is under test is the command — the address passed, what
it says at the end, and its exits: ``0`` when the window was closed, or at a ``Ctrl-C``; ``1`` when
the window was refused, with the reason.
"""

from __future__ import annotations

from typing import Any

import pytest
from typer.testing import CliRunner

from ela.cli import node as command
from ela.cli.app import app
from ela.cli.errors import OK, REFUSED
from ela.node import WindowRefused

runner = CliRunner()


def opening(
    monkeypatch: pytest.MonkeyPatch,
    *,
    killed: tuple[str, ...] = (),
    raises: BaseException | None = None,
) -> list[Any]:
    asked: list[Any] = []

    async def instead(config: Any, address: str | None, **_: Any) -> tuple[str, ...]:
        asked.append(address)
        if raises is not None:
            raise raises
        return killed

    monkeypatch.setattr(command, "window", instead)
    monkeypatch.setattr(command.NodeConfig, "load", staticmethod(lambda: object()))
    return asked


def test_the_window_opens_on_the_address_given(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = opening(monkeypatch)

    result = runner.invoke(app, ["node", "window", "https://example.com/"])

    assert result.exit_code == OK and asked == ["https://example.com/"]
    assert result.output == ""


def test_without_an_address_the_window_opens_on_none(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = opening(monkeypatch)

    assert runner.invoke(app, ["node", "window"]).exit_code == OK
    assert asked == [None]


def test_what_was_still_alive_at_the_end_is_said(monkeypatch: pytest.MonkeyPatch) -> None:
    opening(monkeypatch, killed=("chrome.exe", "chrome.exe"))

    result = runner.invoke(app, ["node", "window"])

    assert result.exit_code == OK
    assert "Still alive at the end of the window, and closed: chrome.exe, chrome.exe." in (
        result.output
    )


def test_a_refused_window_is_a_refusal_with_its_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    opening(monkeypatch, raises=WindowRefused("the profile of ELA's browser is held (process)"))

    result = runner.invoke(app, ["node", "window"])

    assert result.exit_code == REFUSED
    assert "is held (process)" in result.output


def test_ctrl_c_closes_the_window_and_is_a_success(monkeypatch: pytest.MonkeyPatch) -> None:
    opening(monkeypatch, raises=KeyboardInterrupt())

    assert runner.invoke(app, ["node", "window"]).exit_code == OK
