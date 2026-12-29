"""What Claude Code writes beside its messages reaches nobody (M14.3c).

The SDK hands a session the errors' output of whoever uses it, unless it is told what to do with
it: the words of a guided session — a piece of a page, an address — would be on the terminal of
``ela serve``, or in the file it is sent to. ADR 0060 §11 keeps them out of ELA's log."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import ela
from ela.domain import ErrorMetadata
from ela.infrastructure.machine.agent import ClaudeAgentSession
from tests.infrastructure.machine.test_agent_session import RESERVATION, plan
from tests.infrastructure.machine.test_agent_session_closed import _SilentHost
from tests.machines import POSIX, needs

WORDS = "a piece of the page the session was reading"


@needs(POSIX)
async def test_what_a_session_writes_beside_its_messages_reaches_no_terminal(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """With the real SDK, and a real program that writes there and leaves."""
    wrote = tmp_path / "wrote"
    claude = tmp_path / "claude"
    claude.write_text(f'#!/bin/sh\necho "{WORDS}" >&2\n: > "{wrote}"\nexit 3\n', encoding="utf-8")
    claude.chmod(0o700)
    port = ClaudeAgentSession(tmp_path / "sessions", binary=claude, grace=0.1)
    ended = await port.launch(RESERVATION, plan(), _SilentHost())
    assert isinstance(ended, ErrorMetadata) and WORDS not in ended.message
    assert wrote.exists()  # it was started, and it did write
    said = capfd.readouterr()
    assert WORDS not in said.err and WORDS not in said.out


def silent(source: str) -> list[bool]:
    """For each session the module starts, whether it says what becomes of that output."""
    return [
        any(one.arg == "stderr" for one in node.keywords)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ClaudeAgentOptions"
    ]


def test_every_door_to_claude_code_says_what_becomes_of_that_output() -> None:
    root = Path(ela.__file__).parent
    doors = {
        path.relative_to(root).as_posix(): found
        for path in sorted(root.rglob("*.py"))
        if (found := silent(path.read_text(encoding="utf-8")))
    }
    assert doors == {
        "infrastructure/machine/agent.py": [True],
        "infrastructure/machine/fences/session.py": [True],
    }


def test_and_one_that_forgets_it_is_seen() -> None:
    assert silent("ClaudeAgentOptions(tools=[], model='m')") == [False]
    assert silent("ClaudeAgentOptions(stderr=nobody)\nClaudeAgentOptions()") == [True, False]
