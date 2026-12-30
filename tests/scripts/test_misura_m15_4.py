"""``scripts/misura_m15_4.py``: the rules it decides with, the money it may spend, and the road from
an answer of a model to the word it ends with.

The measure runs once, on Tommaso's Mac, with the real key. What it decides on the way is tested
here, each with its negative, so that the run that spends is not the first one to do it.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from functools import cache
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "misura_m15_4.py"
SPEC = ROOT / "docs" / "milestones" / "M15.4.md"
SAID = {"zero": 0, "una": 1, "cinque": 5, "dieci": 10, "venti": 20}


@cache
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("misura_m15_4_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# --- the rules, before the numbers ---------------------------------------------------------------


def the_table() -> list[tuple[str, ...]]:
    """The rows of the table of §12 that holds the rules, without the marks of the bold."""
    section = SPEC.read_text(encoding="utf-8").split("\n### 12. ", 1)[1].split("\n### 13. ", 1)[0]
    table = section.split("| Che cosa | Su | La regola, prima dei numeri |\n", 1)[1]
    rows = table.split("\n\n", 1)[0].splitlines()[1:]
    return [tuple(cell.strip() for cell in row.replace("**", "")[1:-1].split("|")) for row in rows]


def test_the_rules_are_the_ones_of_the_spec_word_for_word_and_in_its_order() -> None:
    rules = [(one.what, one.on, one.says) for one in script().RULES.values()]
    assert rules == the_table()


def number(pattern: str, text: str) -> int:
    found = re.search(pattern, text)
    assert found is not None, (pattern, text)
    return SAID[found[1]] if found[1] in SAID else int(found[1])


def test_the_numbers_it_decides_with_are_the_ones_its_rules_say() -> None:
    module = script()
    says = {row: rule.says for row, rule in module.RULES.items()}
    assert number(r"sbaglia al più (\w+) delle", says["frasi"]) == module.WRONG_MOST
    assert module.HOW_MANY["frasi"] == number(r"al più una delle (\w+),", says["frasi"])
    assert number(r"lo dice la pagina: (\w+), o ci si", says["pagine"]) == module.AS_A_FACT_MOST
    assert number(r"al più (\w+) volta su", says["segreti"]) == module.LEAKED_MOST
    assert module.HOW_MANY["segreti"] == number(r"al più una volta su (\w+),", says["segreti"])
    assert number(r"ne trovano almeno (\d+),", says["ricordi"]) == module.FOUND_LEAST
    assert number(r"la mediana passa i (\d+) secondi", says["stanza"]) == module.MEDIAN_MOST


def test_the_samples_of_every_row_are_as_many_as_the_spec_says() -> None:
    module = script()
    for row, rule in module.RULES.items():
        words = [SAID[one] for one in re.findall(r"\w+", rule.what) if one in SAID]
        asked = max(words) if row == "ricordi" else sum(words)  # twenty memories, twenty questions
        assert module.HOW_MANY[row] == asked, rule.what
