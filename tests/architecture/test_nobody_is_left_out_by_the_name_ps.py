"""**No test leaves a process out because it is called** ``ps`` (M9.14, decisions 5 and 17).

Four copies of one filter did, to leave out the ``ps`` that was asking. It was the wrong thing to
look at, in the two ways: a ``ps`` that is ending has another name — ``(ps)``, ``ps <defunct>``,
the one of its parent before its ``exec`` —, and was «a process of a test»; and a program whose
name ends in «ps», left for good, was told to nobody. Who asks knows the **pid** of the ``ps`` it
launched, and ``tests/browser_leftovers.py`` is the one place that asks.

**What is red**, in any function, and whatever it reads — so a filter cut in two, one function that
reads and another that compares, is one, and so is one on what ``started()`` gave:

* **the text «ps», or «(ps)», written at all**, in a comparison, a set, a dictionary, a default, a
  ``case``, an argument: the two things it may be are the program of a command, ``("ps", "-A")``,
  and the last step of a path, ``folder / "ps"``;
* «/bin/ps», or a constant that holds one of the three, **in a comparison**: ``==``, ``in``,
  ``startswith`` and their like, a set taken away from another. Written elsewhere it is a launch.

**Who may, and why, is in** :data:`MAY`, by function; **one that has no more need is red too**.

**What it does not see**: a filter by pid; one on the parentheses, or on ``<defunct>``; a regular
expression; a filter inside a command of the shell; a constant that holds the path, handed to a
function that compares; a name put together from pieces, as the ones of this file are.

It is a rule on ``tests/``, as M9.12's and M9.13's, and not one of the numbered ones of
``rules.py``.
"""

from __future__ import annotations

import ast
import textwrap
from collections.abc import Collection, Iterator, Mapping
from pathlib import Path
from typing import Final

import pytest

pytestmark = pytest.mark.no_cover
"""It reads sources and never enters ``ela``: the whole of ``tests/`` in 4.6 seconds under the
tracer, and in 2.4 without (M9.14), and the measure learns nothing.
``test_no_cover_only_where_ela_is_not_imported.py`` holds that."""

TESTS: Final = Path(__file__).parents[1]
CALLED: Final = "p" + "s"
NAMES: Final = frozenset({CALLED, f"({CALLED})"})
PATH: Final = f"/bin/{CALLED}"
"""The three, written so that this file does not say them of itself."""

Where = tuple[str, str]
"""A module, and a function of it: the outermost, or the class and the method; ``""`` is the top."""
MAY: Final[Mapping[Where, str]] = {
    ("browser_leftovers.py", "remained"): (
        "a live one of somebody else's is let end, and told if it does not: nobody is left out"
    ),
    ("prepared_ps.py", ""): "the names of the processes in the tables a test writes",
    ("test_launch_log.py", "test_a_fault_of_the_instrument_is_not_seen"): (
        "it is the name of a case of the test, and not of a process"
    ),
}
"""Who says one of them all the same, and why nobody is left out."""
ASKS: Final = frozenset({"startswith", "endswith", "remove", "discard", "difference"})
DEFINED: Final = (ast.FunctionDef, ast.AsyncFunctionDef)


def is_a_command(node: ast.AST) -> bool:
    """``["/bin/…", "-A", …]``: what follows the program is an option."""
    return (
        isinstance(node, ast.List | ast.Tuple)
        and len(node.elts) > 1
        and isinstance(node.elts[1], ast.Constant)
        and str(node.elts[1].value).startswith("-")
    )


def is_written(node: ast.AST, above: ast.AST) -> bool:
    """One of the two names, where ``above`` makes neither a program nor a path of it."""
    if not (isinstance(node, ast.Constant) and node.value in NAMES):
        return False
    if isinstance(above, ast.BinOp) and isinstance(above.op, ast.Div):
        return above.left is node
    return not (is_a_command(above) and above.elts[0] is node)  # type: ignore[attr-defined]


def says(node: ast.AST, known: Collection[str]) -> bool:
    """Whether the path, or a constant that holds one of the three, is anywhere in ``node``, but
    for a whole command: ``argv == ["/bin/…", "-A"]`` compares no name."""
    if is_a_command(node):
        return False
    if isinstance(node, ast.Constant):
        return node.value == PATH
    if isinstance(node, ast.Name | ast.Attribute):
        return (node.id if isinstance(node, ast.Name) else node.attr) in known or (
            isinstance(node, ast.Attribute) and says(node.value, known)
        )
    return any(says(one, known) for one in ast.iter_child_nodes(node))


def compares(node: ast.AST, known: Collection[str]) -> bool:
    beside: list[ast.expr] = []
    if isinstance(node, ast.Compare):
        beside = [node.left, *node.comparators]
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        beside = node.args if node.func.attr in ASKS else []
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
        beside = [node.right]
    elif (
        isinstance(node, ast.AugAssign)
        and isinstance(node.op, ast.Sub)
        or isinstance(node, ast.MatchValue)
    ):
        beside = [node.value]
    return any(says(one, known) for one in beside)


def constants(body: list[ast.stmt]) -> Iterator[str]:
    """The names ``body`` gives to one of the three."""
    for one in body:
        if isinstance(one, ast.Assign | ast.AnnAssign) and isinstance(one.value, ast.Constant):
            targets = one.targets if isinstance(one, ast.Assign) else [one.target]
            if one.value.value in {*NAMES, PATH}:
                yield from (target.id for target in targets if isinstance(target, ast.Name))


def walked(tree: ast.Module) -> Iterator[tuple[str, ast.AST, ast.AST]]:
    """Everything of ``tree``: the function it is in, itself, and what is right above it."""

    def inside(node: ast.AST, where: str) -> Iterator[tuple[str, ast.AST, ast.AST]]:
        for one in ast.iter_child_nodes(node):
            name = where
            if isinstance(one, ast.ClassDef):
                name = f"{where}{one.name}."
            elif isinstance(one, DEFINED) and (not where or where.endswith(".")):
                name = f"{where}{one.name}"
            yield name.removesuffix("."), one, node
            yield from inside(one, name)

    return inside(tree, "")


def every(root: Path) -> dict[Where, set[int]]:
    """Under ``root``: every function that says one of them, with its lines. A constant at the top
    of a module is known in all of them: it may be imported."""
    trees = {
        path.relative_to(root).as_posix(): ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(root.rglob("*.py"))
    }
    known = {name for tree in trees.values() for name in constants(tree.body)}
    found: dict[Where, set[int]] = {}
    for path, tree in trees.items():
        for function, one, above in walked(tree):
            if is_written(one, above) or compares(one, known):
                found.setdefault((path, function), set()).add(one.lineno)  # type: ignore[attr-defined]
    return found


def judged(
    found: Mapping[Where, set[int]], may: Collection[Where]
) -> tuple[dict[Where, set[int]], set[Where]]:
    """The second filters, and the exemptions that exempt nobody any more."""
    second = {where: lines for where, lines in found.items() if where not in may}
    return second, {*may} - set(found)


READS = """
def table():
    said = subprocess.run(["/bin/@", "-A", "-o", "pid=,ppid=,comm="], stdout=PIPE, text=True)
    return [line.split(None, 2) for line in said.stdout.splitlines()]
"""
RED = {
    "the filter of before": """
        def f():
            out = subprocess.run(["/bin/@", "-A", "-o", "pid=,ppid=,comm="]).stdout
            return [name for name in out.split() if name != "@"]
    """,
    "cut in two, as the function that is right is: one reads, and this compares": """
        def f():
            return [name for _, _, name in table() if name != "@"]
    """,
    "on what started() gave": "def f():\n    return [n for p, n in started() if n != '@']",
    "the other copy: whatever ends so": """
        def f():
            return {one for one in table() if not one[2].endswith("@")}
    """,
    "one that is ending": "def f():\n    return [n for p, n in started() if n != '(@)']",
    "the two of them": "def f():\n    return [n for p, n in started() if n not in ('@', '(@)')]",
    "one of more endings": "def f():\n    return [n for n in all if not n.endswith(('@', 'sh'))]",
    "a case": """
        def f():
            match name:
                case "@":
                    return None
    """,
    "a dictionary with its reasons": """
        def f():
            skipped = {"@": "it is who asks"}
            return [n for p, n in started() if n not in skipped]
    """,
    "two sets put together": "def f():\n    return set(shell.descendants()) - ({'sh'} | {'@'})",
    "a set taken away in its place": "def f():\n    names -= {'@'}",
    "one of two names at once": "def f():\n    a, b = '@', 'sh'\n    return n not in (a, b)",
    "one at a time": "def f():\n    for its in ('@', 'sh'):\n        names.remove(its)",
    "a default": "def f(its='@'):\n    return [n for n in names if n != its]",
    "an argument": "def f():\n    return [n for n in names if operator.ne(n, '@')]",
    "by its path": "def f():\n    return [p for p, line in rows if line.startswith('/bin/@')]",
    "by the name of its path": "def f():\n    return n != Path('/bin/@').name",
    "by a constant that holds the path": """
        WHO: Final = "/bin/@"
        def f():
            return [n for p, n in started() if n != Path(WHO).name]
    """,
    "a set of the paths": "def f():\n    return set(names) - {'/bin/@', '/bin/sh'}",
}
GREEN = {
    "a command, whole": "def f():\n    return argv == ['/bin/@', '-A'] or argv == ('@', '-axo')",
    "the launch of one": "def f():\n    return subprocess.run(['/bin/@', '-p', str(pid)])",
    "one of the test's, in its folder": "def f():\n    return folder / '@'",
    "another name": "def f():\n    return [n for p, n in started() if n != 'pstree']",
    "by its pid": "def f():\n    return [p for p, n in started() if p != asking.pid]",
}


def suite(root: Path, **sources: str) -> dict[Where, set[int]]:
    for name, source in sources.items():
        text = textwrap.dedent(source).replace("@", CALLED)
        (root / f"{name}.py").write_text(text, encoding="utf-8")
    return every(root)


@pytest.mark.parametrize("source", [pytest.param(one, id=name) for name, one in RED.items()])
def test_a_second_filter_is_red_in_its_function(tmp_path: Path, source: str) -> None:
    found = suite(tmp_path, test_a=READS + textwrap.dedent(source))

    assert list(found) == [("test_a.py", "f")]


@pytest.mark.parametrize("source", [pytest.param(one, id=name) for name, one in GREEN.items()])
def test_what_names_no_process_is_not(tmp_path: Path, source: str) -> None:
    assert suite(tmp_path, test_a=READS + textwrap.dedent(source)) == {}


def test_a_constant_is_red_where_it_is_written_and_where_it_is_compared(tmp_path: Path) -> None:
    """In the module that imports it too, by its name or after the one of the module."""
    found = suite(
        tmp_path,
        names="ITS_NAME = '@'\n",
        test_a="from names import ITS_NAME\ndef f():\n    return [n for n in a if n != ITS_NAME]\n",
        test_b="import names\nclass A:\n    def f(self):\n        return n != names.ITS_NAME\n",
    )

    assert found == {
        ("names.py", ""): {1},
        ("test_a.py", "f"): {3},
        ("test_b.py", "A.f"): {4},
    }


def test_an_exemption_is_of_one_function_and_says_when_it_is_of_no_use(tmp_path: Path) -> None:
    found = suite(
        tmp_path,
        test_a="def f():\n    return n == '@'\ndef g():\n    return n == '@'\n",
        test_b="def f():\n    return asking.pid\n",
    )

    second, of_no_use = judged(found, {("test_a.py", "f"), ("test_b.py", "f")})

    assert second == {("test_a.py", "g"): {4}}, "beside one that may"
    assert of_no_use == {("test_b.py", "f")}


def test_nobody_is_left_out_by_that_name() -> None:
    second, of_no_use = judged(every(TESTS), MAY)

    assert second == {}, "a process is left out by its pid, by who launched it: see this module"
    assert of_no_use == set(), "these say it no more: take them off the list"
