"""**Every script that takes something from** ``scripts/prova_m14_2.py`` **still loads** (M14.8,
decision 24).

The proof of the Planner is a record of 2026-10-08, and other proofs live over it: they take its
model, its currency, its migration, the check of the commit. When its model left ELA's list
(M14.8, ADR 0086) the import at its top would have fallen, and with it every one of them — proofs
of Tommaso's that still run. So it carries its day by itself, stops in ``main()`` and **never when
it is imported**, and here each of them is loaded for real, by its path and with its siblings.

**The list is derived from the sources**, at any distance: who imports ``prova_m14_2``, and who
imports one of those. A new proof is here the day it is there.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from ela.providers.anthropic import models
from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
ORIGIN = "prova_m14_2"
STEMS = frozenset(path.stem for path in SCRIPTS.glob("*.py"))


def siblings(source: str) -> set[str]:
    """The scripts ``source`` imports, at any depth of the file."""
    named: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            named.update(one.name for one in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module is not None:
            named.add(node.module)
    return named & STEMS


def over(origin: str, imports: dict[str, set[str]]) -> set[str]:
    """Who takes something from ``origin``, by itself or through another."""
    found: set[str] = set()
    grown = {origin}
    while grown:
        grown = {name for name, taken in imports.items() if taken & grown} - found - {origin}
        found |= grown
    return found


IMPORTS = {path.stem: siblings(path.read_text(encoding="utf-8")) for path in SCRIPTS.glob("*.py")}
OVER = over(ORIGIN, IMPORTS)


def loaded(path: Path) -> ModuleType:
    """The script as ``python scripts/<name>.py`` loads it, its siblings imported anew, and
    ``sys.modules`` and ``sys.path`` given back as they were."""
    before = {name: sys.modules.pop(name) for name in STEMS if name in sys.modules}
    folders = list(sys.path)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        for name in STEMS:
            sys.modules.pop(name, None)
        sys.modules.update(before)
        sys.path[:] = folders
    return module


def test_the_proofs_over_the_planner_s_are_found_from_their_sources() -> None:
    """The ones that take its model, through ``planning.MODEL``, and one at a distance of two."""
    assert "prova_m13_13" in OVER
    assert "prova_m13_11" in OVER
    assert ORIGIN not in OVER and "prova_m14_1" not in OVER


@pytest.mark.parametrize(
    "path",
    [path for path in sorted(SCRIPTS.glob("*.py")) if path.stem in OVER | {ORIGIN}],
    ids=lambda path: path.stem,
)
def test_it_loads_and_nothing_stops_at_the_import(path: Path) -> None:
    module = loaded(path)

    assert callable(module.main)


def test_a_script_that_takes_it_through_another_is_found_and_one_that_does_not_is_not() -> None:
    """The negative case, on imports written here."""
    imports = {"b": {"a"}, "c": {"b"}, "d": {"e"}, "e": set(), "a": {"e"}}

    assert over("a", imports) == {"b", "c"}


def test_a_script_whose_import_fell_is_seen(monkeypatch: pytest.MonkeyPatch) -> None:
    """The negative case of the load: a name the top of the script takes from ELA, taken away as
    the two 5.5 were — the load falls, and what it had put in ``sys.modules`` is not left there."""
    monkeypatch.delattr(models, "MODELS")
    before = dict(sys.modules)

    with pytest.raises(ImportError, match="MODELS"):
        loaded(SCRIPTS / "prova_m14_2.py")

    assert {name for name in STEMS if name in sys.modules} == STEMS & before.keys()
