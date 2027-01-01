"""**No test lets time pass in silence** (M9.12, ADR 0097). What is time let pass, when it is right
and what the rule does not see are in ``tests/passing_time.py``; the cases it is held to are in
``passing_time_cases.py``.

It is a rule on ``tests/``, and not one of the numbered ones of ``rules.py``, which are on ``src/``.
"""

from __future__ import annotations

import ast
import textwrap
from pathlib import Path

import pytest

from tests.architecture import passing_time_cases
from tests.architecture.passing_time_cases import GREEN, RED, WITH_A_LINE, WITH_A_NAME
from tests.awaited import CEILING
from tests.passing_time import NEVER, Found, Module, every

pytestmark = pytest.mark.no_cover
"""It reads sources and never enters ``ela``. Under the tracer the whole of ``tests/`` is read in 9
or 10 seconds, and in 3 without (M9.12: five runs of each, inside xdist); the measure learns
nothing. ``test_no_cover_only_where_ela_is_not_imported.py`` holds that."""


def found(source: str) -> list[Found]:
    return list(Module(textwrap.dedent(source)).found())


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(source, one, id=name)
        for one, these in RED.items()
        for name, source in these.items()
    ],
)
def test_time_let_pass_is_red_and_says_why(source: str, expected: tuple[str, str]) -> None:
    assert [(one.kind, one.wrong) for one in found(source) if one.wrong] == [expected]


@pytest.mark.parametrize(
    ("source", "kind"),
    [
        pytest.param(source, kind, id=name)
        for kind, these in GREEN.items()
        for name, source in these.items()
    ],
)
def test_what_says_what_it_is_for_is_not(source: str, kind: str | None) -> None:
    expected = [] if kind is None else [(kind, "")]
    assert [(one.kind, one.wrong) for one in found(source)] == expected


def test_a_found_time_has_its_line_and_its_text() -> None:
    (one,) = found(WITH_A_LINE)
    assert (one.line, one.text) == (5, "time.sleep(0.2)")


def _reds(root: Path, **sources: str) -> list[str]:
    """The modules of a suite of these, with the lines that are red."""
    folder = root / "tests"
    folder.mkdir()
    for name, source in sources.items():
        (folder / f"{name}.py").write_text(source, encoding="utf-8")
    return [f"{path}:{one.line}" for path, one in every(folder) if one.wrong]


@pytest.mark.parametrize(
    ("taken", "name", "red"),
    [
        ("from tests.long import TURNS", "TURNS", False),
        ("from tests.little import TURNS", "TURNS", True),
        ("from tests.little import TURNS as LONG", "LONG", True),
        ("from tests.long import TURNS as MANY", "MANY", False),
        ("from tests import long", "long.TURNS", True),  # two modules, two values: not known
        ("from tests import long", "long.ONLY_THERE", False),
        ("from tests import long", "long.NOWHERE", True),
    ],
)
def test_a_name_is_worth_what_it_is_worth_where_it_is_written(
    tmp_path: Path, taken: str, name: str, red: bool
) -> None:
    source = WITH_A_NAME.format(taken=taken, name=name)
    long = "TURNS: int = 2000\nONLY_THERE = 60\n"
    reds = _reds(tmp_path, long=long, little="TURNS = 1\n", test_a=source)
    assert reds == (["test_a.py:4"] if red else [])


def test_no_test_lets_time_pass_in_silence() -> None:
    """The whole of ``tests/``, but the module whose texts are the cases of this rule."""
    cases = Path(passing_time_cases.__file__)
    root = cases.parents[1]
    of_the_cases = cases.relative_to(root).as_posix()
    these = [(path, one) for path, one in every(root) if path != of_the_cases]

    assert {one.kind for _, one in these} >= {"sleep", "program"}, "it reads the suite"
    wrong = [
        f"tests/{path}:{one.line}: {one.text} — {one.wrong}" for path, one in these if one.wrong
    ]
    assert wrong == [], (
        "wait for the event; or, where there is none, say why with tests.awaited.lasts"
    )


def test_never_is_as_long_as_the_longest_wait() -> None:
    assert NEVER == CEILING


def test_the_cases_are_sources_and_nothing_else() -> None:
    """The one module the rule does not read has no room for a wait: names, texts and no call."""
    tree = ast.parse(Path(passing_time_cases.__file__).read_text(encoding="utf-8"))
    written = (one for one in ast.walk(tree) if isinstance(one, ast.stmt | ast.Call | ast.Lambda))
    assert {type(one) for one in written} == {ast.Expr, ast.ImportFrom, ast.AnnAssign}
