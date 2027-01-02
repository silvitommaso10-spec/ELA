"""**Who waits for who is ending is named here** (M9.14, decision 11).

``tests/browser_leftovers.py`` has two looks at what this process has started. ``started()`` is who
is there **now**, and it is what a test of a product asks. ``remained()`` lets who is ending end: it
gives way to the loop, and a product that returns while its child is still there would be right —
the loop collects it while the test waits —, and a closing just asked for would be over before the
test has it in flight. **The test stays green in both**, which is why this is a rule and not a line
of a docstring: with ``remained()`` in the place of ``started()`` in ``closing.py``, no test fell.

So the functions that wait are a list, and the two ways are red: one more that waits, and one of
these that waits no more — a ``ps`` of somebody else's would be «left» again.

It reads the name, in any use of it: a call, an argument, an import under another name. It does not
see one taken with ``getattr``, nor who calls a function that waits.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Final

import pytest

from tests.architecture.test_nobody_is_left_out_by_the_name_ps import Where, walked

TESTS: Final = Path(__file__).parents[1]
WAITS: Final = "remained"
THEY_ASK_FOR_THE_TEST_AFTER: Final[frozenset[Where]] = frozenset(
    {
        ("infrastructure/machine/test_browser.py", "found_before"),
        ("memory/test_the_exchange.py", "test_two_processes_at_once_lose_nothing"),
    }
)
"""The guard, before every test of the real browser; and a test that leaves nothing to it."""
ITS_OWN_TESTS: Final = "test_browser_leftovers.py"


def who_waits(root: Path) -> set[Where]:
    """Under ``root``, the functions that name it — but for the ones that are its tests."""
    found: set[Where] = set()
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if WAITS not in text or path.name == ITS_OWN_TESTS:
            continue
        for where, one, _ in walked(ast.parse(text)):
            if (
                (isinstance(one, ast.Name) and one.id == WAITS)
                or (isinstance(one, ast.Attribute) and one.attr == WAITS)
                or (isinstance(one, ast.alias) and one.name == WAITS and one.asname)
            ):
                found.add((path.relative_to(root).as_posix(), where))
    return found


@pytest.mark.parametrize(
    ("source", "where"),
    [
        pytest.param("async def f():\n    return await remained()", {"f"}, id="a call"),
        pytest.param("async def f():\n    return await shell.remained()", {"f"}, id="of a module"),
        pytest.param("def f():\n    return asyncio.run(until(remained))", {"f"}, id="an argument"),
        pytest.param("from a import remained as left\n", {""}, id="another name"),
        pytest.param("from a import remained\n", set(), id="an import, and no use"),
        pytest.param("def f():\n    return started()", set(), id="the photograph"),
    ],
)
def test_who_names_it_waits(tmp_path: Path, source: str, where: set[str]) -> None:
    (tmp_path / "test_a.py").write_text(source, encoding="utf-8")

    assert who_waits(tmp_path) == {("test_a.py", one) for one in where}


def test_only_who_asks_for_the_test_after_waits_for_who_is_ending() -> None:
    found = who_waits(TESTS)

    assert found - THEY_ASK_FOR_THE_TEST_AFTER == set(), "ask who is there now: started()"
    assert THEY_ASK_FOR_THE_TEST_AFTER - found == set(), "these wait no more"
