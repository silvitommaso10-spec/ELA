"""The instructions that were measured are the ones ELA sends, word for word (ADR 0088 §10).

The measure is worth something for those words, that model and that output, and for nothing else.
Its script takes them from the product; here the prints of its requests are the ones of the round
that was paid. If one falls, either the words go back or the measure is done again: **the print is
never changed by itself**.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Final

import pytest

from ela.memory import learning

ROOT: Final = Path(__file__).resolve().parents[2]
ADR: Final = ROOT / "docs" / "adr" / "0088-ela-learns-from-what-is-said.md"
ROW: Final = re.compile(r"^\| (\w+) \| `([0-9a-f]{16})` \| (\d{4}-\d{2}-\d{2}) \|$", re.M)
PRINTS: Final = {
    "segreti": "bf6fdedf3d652475",  # pragma: allowlist secret
    "frasi": "10610408feec7b83",  # pragma: allowlist secret
    "ricordi": "4af72dd635756d95",  # pragma: allowlist secret
    "superare": "cd1273b042dabe26",  # pragma: allowlist secret
}


@cache
def script() -> ModuleType:
    file = ROOT / "scripts" / "misura_m15_4.py"
    spec = importlib.util.spec_from_file_location("the_measure_of_m15_4", file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_adr_has_the_same_prints() -> None:
    assert {row: mark for row, mark, _ in ROW.findall(ADR.read_text(encoding="utf-8"))} == PRINTS


@pytest.mark.parametrize("row", PRINTS)
def test_what_is_sent_is_what_was_measured(row: str) -> None:
    assert script().mark_of(row, script().texts()) == PRINTS[row]


@pytest.mark.parametrize("name", ["SAID", "OVER_NOW", "WORDS_SAID", "LEARN_TOKENS"])
def test_the_script_takes_them_from_the_product(name: str) -> None:
    """Not a copy that happens to be the same: with a copy, a word changed here would leave the
    print as it was."""
    assert getattr(script(), name) is getattr(learning, name)
    lines = Path(script().__file__ or "").read_text(encoding="utf-8").splitlines()
    assert not [one for one in lines if one.startswith((f"{name}:", f"{name} ="))]
