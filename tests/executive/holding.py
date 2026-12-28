"""What can keep the Mac from going on with a project (M14.7, decision 215): **read from the code,
and never listed here**. A reason that is added to :mod:`ela.executive.ground` or to the room is in
every test that asks for them the day it is written, and one that comes in by a door this module
does not know is a red test, and not a reason nobody tried."""

from __future__ import annotations

import ast
import inspect
from collections.abc import Iterator
from types import ModuleType
from typing import Final

from ela.domain import ErrorMetadata
from ela.executive import ground, projects

__all__ = ["OF_THE_GROUND", "OF_THE_ROOM", "REASONS"]


def _tree(module: ModuleType) -> ast.Module:
    return ast.parse(inspect.getsource(module))


def _codes(module: ModuleType, inside: ast.AST) -> Iterator[ErrorMetadata]:
    """Every reason that is made in this piece of the module, with its code and words of ours."""
    for node in ast.walk(inside):
        if isinstance(node, ast.Call) and ast.unparse(node.func) == ErrorMetadata.__name__:
            (code,) = [one.value for one in node.keywords if one.arg == "code"]
            assert isinstance(code, ast.Name), ast.unparse(node)
            name = str(getattr(module, code.id))
            yield ErrorMetadata(code=name, message=f"why it is held: {name}")


def _function(module: ModuleType, name: str) -> ast.AST:
    (found,) = [
        one
        for one in ast.walk(_tree(module))
        if isinstance(one, ast.FunctionDef | ast.AsyncFunctionDef) and one.name == name
    ]
    return found


def _returned(module: ModuleType, name: str) -> Iterator[str]:
    """What a function answers, branch by branch, but ``None``."""
    for node in ast.walk(_function(module, name)):
        if not isinstance(node, ast.Return) or node.value is None:
            continue
        value = node.value
        for one in (value.body, value.orelse) if isinstance(value, ast.IfExp) else (value,):
            if ast.unparse(one) != "None":
                yield ast.unparse(one)


def _of_the_ground() -> tuple[ErrorMetadata, ...]:
    return tuple(_codes(ground, _tree(ground)))


def _of_the_room() -> tuple[ErrorMetadata, ...]:
    """What the room itself finds: a reason of :meth:`_cannot` that is not the ground's, and what
    broke a walk."""
    cannot = set(_returned(projects, "_cannot")) - {"await self._ground()"}
    held = {
        ast.unparse(node.args[1])
        for node in ast.walk(_tree(projects))
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "self._holds"
    }
    # ``wrong`` is what :meth:`_cannot` said, or what kept a stage from being closed — and there
    # nothing was asked of GitHub.
    assert held == {"wrong", "_broke(error)"}, "another door: read here what comes in by it"
    named = tuple(getattr(projects, one) for one in sorted(cannot))
    return (*named, *_codes(projects, _function(projects, "_broke")))


OF_THE_GROUND: Final = _of_the_ground()
OF_THE_ROOM: Final = _of_the_room()
REASONS: Final = (*OF_THE_GROUND, *OF_THE_ROOM)
"""Every reason a yes that was given can be held for."""

assert OF_THE_GROUND and all(isinstance(one, ErrorMetadata) for one in REASONS)
