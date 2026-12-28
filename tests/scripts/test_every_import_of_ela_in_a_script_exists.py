"""**Every name a script takes from** ``ela`` **is there** — the imports inside a function too.

An import at the top of a file falls the moment a test loads the script; one inside a function
falls the day the function runs. On 2026-12-23 part F of ``scripts/misura_m13_11.py`` was found to
take ``BROWSER_TIMEOUT_SECONDS`` from ``ela.permissions``, where it never was: the block nearest to
the fault it looks for would have fallen at its first launch, on the PC, in the only run there was —
no test ran that function, because it launches a browser, and mypy reads ``src/`` alone.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def taken_from_ela(source: str) -> list[tuple[int, str, str | None]]:
    """The line, the module and the name of every import of ``ela`` in ``source``, at any depth —
    the name ``None`` for an ``import ela.x``."""
    found: list[tuple[int, str, str | None]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module is not None:
            if node.module.split(".")[0] == "ela":
                found.extend((node.lineno, node.module, one.name) for one in node.names)
        elif isinstance(node, ast.Import):
            found.extend(
                (node.lineno, one.name, None)
                for one in node.names
                if one.name.split(".")[0] == "ela"
            )
    return sorted(found, key=lambda one: (one[0], one[1], one[2] or ""))


def missing(source: str) -> list[str]:
    absent = []
    for line, module, name in taken_from_ela(source):
        assert not module.endswith("__main__"), "importing it starts ELA"
        try:
            there = importlib.import_module(module)
            if name is not None and not hasattr(there, name):
                importlib.import_module(f"{module}.{name}")
        except ImportError:
            absent.append(f"{line}: {name or '—'} from {module}")
    return absent


@pytest.mark.parametrize("path", sorted(SCRIPTS.glob("*.py")), ids=lambda path: path.name)
def test_every_name_a_script_takes_from_ela_exists(path: Path) -> None:
    assert missing(path.read_text(encoding="utf-8")) == []


def test_the_rule_sees_an_import_inside_a_function_and_a_module_that_is_not_there() -> None:
    """The negative case, with the line that was in the script."""
    source = (
        "from ela.tools import BROWSER_TIMEOUT_SECONDS\n"
        "import ela.domain\n"
        "from ela.node import runner\n"
        "async def f4():\n"
        "    from ela.permissions import BROWSER_TIMEOUT_SECONDS\n"
        "    import ela.nowhere\n"
        "    from pathlib import Nothing\n"
    )

    assert missing(source) == [
        "5: BROWSER_TIMEOUT_SECONDS from ela.permissions",
        "6: — from ela.nowhere",
    ]
