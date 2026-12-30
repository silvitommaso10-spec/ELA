"""The tree of ELA's commands is built once in a process, and it is ELA's (M9.10, repair 3).

``CliRunner.invoke`` builds the tree at every call; ``tests/cli/support.py`` keeps the first one.
What could go wrong: the tree of another application, a tree kept while the registrations changed,
a tree an invocation left different from the one the product builds. Each is built here.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from typer import Typer
from typer.models import CommandInfo
from typer.testing import CliRunner

import ela.cli
from ela.cli.app import app
from tests.cli import support


@pytest.fixture
def built(monkeypatch: pytest.MonkeyPatch) -> list[Typer]:
    """The applications a tree is built for from here on, with a memory that starts empty."""
    asked: list[Typer] = []
    build = support.BUILD

    def watched(application: Typer) -> Any:
        asked.append(application)
        return build(application)

    monkeypatch.setattr(support, "BUILD", watched)
    monkeypatch.setattr(support, "_kept", [])
    return asked


def invoked(application: Typer, *arguments: str) -> tuple[int, str]:
    done = CliRunner().invoke(application, list(arguments))
    return done.exit_code, done.output


ELSEWHERE = ("commands", "params", "_help_option")
"""The fields :func:`described` does not write among a command's: the first two it follows, and the
last is click's (:func:`helps`)."""


def described(command: Any) -> Any:
    """A tree as words: every command with its fields and its parameters', group by group. An
    address in the words of an object is taken out: two trees have two of each."""

    def fields(one: Any) -> dict[str, str]:
        return {
            name: re.sub(r" at 0x[0-9a-fA-F]+", "", repr(value))
            for name, value in vars(one).items()
            if name not in ELSEWHERE
        }

    return (
        type(command).__name__,
        fields(command),
        [(type(one).__name__, fields(one)) for one in command.params],
        {name: described(one) for name, one in getattr(command, "commands", {}).items()},
    )


def helps(command: Any) -> Iterator[Any]:
    """The ``--help`` click makes for a command the first time it is asked for it, and keeps on the
    command by itself: the one thing an invocation leaves in a tree. ``None`` until then."""
    yield command._help_option
    for one in getattr(command, "commands", {}).values():
        yield from helps(one)


def test_many_invocations_build_one_tree(built: list[Typer]) -> None:
    """The help, a usage error and a command that does not exist: one tree for the three."""
    assert invoked(app, "--help")[0] == 0
    assert invoked(app, "task", "approve", "x")[0] == 2
    assert invoked(app, "nonesuch")[0] == 2

    assert built == [app]


def test_another_application_has_its_own_tree(built: list[Typer]) -> None:
    other, another = Typer(), Typer()
    other.command()(lambda: print("other"))
    another.command()(lambda: print("another"))

    assert invoked(app, "nonesuch")[0] == 2
    assert [invoked(one) for one in (other, another)] == [(0, "other\n"), (0, "another\n")]
    assert invoked(app, "nonesuch")[0] == 2
    assert built == [app, other, another]


def test_a_command_added_is_there_and_taken_away_is_not(built: list[Typer]) -> None:
    """The registrations changed in place — what ``@app.command`` does — and put back."""
    assert invoked(app, "nonesuch")[0] == 2
    added = CommandInfo(name="nonesuch", callback=lambda: print("here"))
    app.registered_commands.append(added)
    try:
        assert invoked(app, "nonesuch") == (0, "here\n")
    finally:
        app.registered_commands.remove(added)
    assert invoked(app, "nonesuch")[0] == 2
    assert built == [app] * 3


def test_a_command_of_a_group_replaced_is_the_one_that_runs(
    built: list[Typer], monkeypatch: pytest.MonkeyPatch
) -> None:
    (task,) = [group for group in app.registered_groups if group.name == "task"]
    assert task.typer_instance is not None
    first = task.typer_instance.registered_commands[0]
    assert first.callback is not None
    name = first.name or first.callback.__name__

    assert "replaced" not in invoked(app, "task", name)[1]
    with monkeypatch.context() as changed:
        changed.setattr(first, "callback", lambda: print("replaced"))
        changed.setattr(first, "name", name)
        assert invoked(app, "task", name) == (0, "replaced\n")
    assert "replaced" not in invoked(app, "task", name)[1]


def test_a_tree_that_was_used_is_the_tree_the_product_builds(built: list[Typer]) -> None:
    """Whole, but for the ``--help`` of :func:`helps`, which is always the same one."""
    for arguments in (("--help",), ("task", "create"), ("nonesuch",), ("task", "list", "--help")):
        invoked(app, *arguments)

    used = support.the_tree(app)
    assert built == [app]
    assert described(used) == described(support.BUILD(app))
    assert "task" in described(used)[-1], "the description must reach the commands"
    kept = [one for one in helps(used) if one is not None]
    assert {(tuple(one.opts), one.is_eager, one.expose_value) for one in kept} == {
        (("--help",), True, False)
    }
    assert not any(helps(support.BUILD(app)))


# What a kept tree would hide -------------------------------------------------------------
#
# Two things of typer make the memory safe **only for a CLI written like this one**. The function
# typer puts around a command keeps the arguments of the call before in a dictionary of its own,
# and parsing writes them all again; a command that reached another command's function, or wrote on
# ``ctx.command``, would find what an earlier test left there, where the product starts empty. And
# the annotations of a signature are read again at every build: one that asks the environment for a
# number is asked once here. ELA's commands do neither; the day one does, this is red, and the tree
# is built every time again (the read-only review of M9.10, answer 56).

ASKED_OF_A_CONTEXT = frozenset({"invoked_subcommand"})
THE_TREE_BY_HAND = frozenset({"get_command", "get_group", "get_current_context", "click"})
DECLARES = frozenset({"typer.Option", "typer.Argument"})


def would_be_hidden(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom | ast.Import):
            asked = {part for one in node.names for part in one.name.split(".")}
            asked |= set((getattr(node, "module", None) or "").split("."))
            found += [f"imports {name}" for name in sorted(asked & THE_TREE_BY_HAND)]
        if isinstance(node, ast.Attribute) and node.attr in THE_TREE_BY_HAND:
            found.append(f"asks for {node.attr}")
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for one in ast.walk(node.args):
            if not isinstance(one, ast.arg) or one.annotation is None:
                continue
            words = one.annotation
            called = {
                ast.unparse(part.func) for part in ast.walk(words) if isinstance(part, ast.Call)
            }
            found += [f"the signature of {node.name} calls {name}" for name in called - DECLARES]
            if "environ" in ast.unparse(words):
                found.append(f"the signature of {node.name} reads the environment")
            if "Context" in ast.unparse(words):
                read = {
                    part.attr if isinstance(part, ast.Attribute) else "itself"
                    for part in uses_of(one.arg, node)
                }
                found += [f"{node.name} reads {name}" for name in sorted(read - ASKED_OF_A_CONTEXT)]
    return found


def uses_of(name: str, function: ast.AST) -> Iterator[ast.AST]:
    """Every use of the argument ``name``: the attribute it is asked for, or the name alone."""
    asked = {
        id(node.value): node
        for node in ast.walk(function)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
    }
    for node in ast.walk(function):
        if isinstance(node, ast.Name) and node.id == name:
            yield asked.get(id(node), node)


def test_ela_s_commands_leave_nothing_in_the_tree_and_read_nothing_while_it_is_built() -> None:
    sources = sorted((Path(ela.cli.__file__).parent).rglob("*.py"))
    assert any("typer.Context" in one.read_text(encoding="utf-8") for one in sources), "vacuous"
    hidden = {
        one.name: found
        for one in sources
        if (found := would_be_hidden(one.read_text(encoding="utf-8")))
    }
    assert hidden == {}


@pytest.mark.parametrize(
    ("source", "said"),
    [
        ("def x(ctx: typer.Context):\n    ctx.command.seen = 1", "x reads command"),
        ("def x(ctx: typer.Context):\n    other(ctx)", "x reads itself"),
        ("def x(ctx: typer.Context):\n    ctx.invoke(other)", "x reads invoke"),
        ("from typer.main import get_command", "imports get_command"),
        ("import click", "imports click"),
        ("from click import pass_context", "imports click"),
        ("def x():\n    typer.main.get_command(app)", "asks for get_command"),
        (
            "def x(n: Annotated[int, typer.Option(max=most())] = 1): ...",
            "the signature of x calls most",
        ),
        (
            "def x(n: Annotated[str, typer.Option(help=os.environ['ELA_X'])] = ''): ...",
            "the signature of x reads the environment",
        ),
    ],
)
def test_a_command_the_memory_would_hide_something_of_is_seen(source: str, said: str) -> None:
    assert said in would_be_hidden(source)
