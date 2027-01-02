"""**No test leaves a process out because it is called** ``ps`` (M9.14, decisions 5 and 17).

Four copies of one filter did, to leave out the ``ps`` that was asking. It was the wrong thing to
look at, in the two ways: a ``ps`` that is ending has another name — ``(ps)``, ``ps <defunct>``,
the one of its parent before its ``exec`` —, and was «a process of a test»; and a program whose
name ends in «ps», left for good, was told to nobody. Who asks knows the **pid** of the ``ps`` it
launched, and ``tests/browser_leftovers.py`` is the one place that asks.

**What is red**: a text put beside «ps», «(ps)» or «/bin/ps» — ``==``, ``!=``, ``in``, ``not in``,
``startswith``, ``endswith``, a ``case``, a set taken away from another, a ``remove`` —, written
there or through the name of a constant. **The comparison alone, whoever read the table**: a filter
cut in two, one function that reads and another that compares, is one filter, and so is one on what
``started()`` gave.

**Who may, and why, is in** :data:`MAY`, by function; **one that compares no more is red too**.

**What it does not see**: a filter by pid; one on the parentheses, or on ``<defunct>``; a regular
expression; a name put together from pieces, as the ones of this file are.

It is a rule on ``tests/``, as M9.12's and M9.13's, and not one of the numbered ones of
``rules.py``.
"""

from __future__ import annotations

import ast
import textwrap
from collections.abc import Iterator
from pathlib import Path
from typing import Final

import pytest

pytestmark = pytest.mark.no_cover
"""It reads sources and never enters ``ela``: the whole of ``tests/`` in 4.6 seconds under the
tracer, and in 2.4 without (M9.14), and the measure learns nothing.
``test_no_cover_only_where_ela_is_not_imported.py`` holds that."""

TESTS: Final = Path(__file__).parents[1]
CALLED: Final = "p" + "s"
NAMES: Final = frozenset({CALLED, f"({CALLED})", f"/bin/{CALLED}"})
"""The three, written so that this file does not say them of itself."""
MAY: Final = {
    ("browser_leftovers.py", "remained"): (
        "a live one of somebody else's is let end, and told if it does not: nobody is left out"
    ),
    ("test_launch_log.py", "test_a_fault_of_the_instrument_is_not_seen"): (
        "it is the name of a case of the test, and not of a process"
    ),
}
"""Who compares a text with one of them: the module, the function, and why nobody is left out."""

ASKS: Final = frozenset({"startswith", "endswith", "remove", "discard", "difference"})
COLLECTIONS: Final = frozenset({"set", "frozenset", "tuple", "list"})
DEFINED: Final = (ast.FunctionDef, ast.AsyncFunctionDef)


def says(node: ast.expr, known: frozenset[str]) -> bool:
    """Whether ``node`` is one of the names, a collection that holds one, or a name given to
    either."""
    if isinstance(node, ast.Constant):
        return node.value in NAMES
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        return any(says(one, known) for one in node.elts)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id in COLLECTIONS and any(says(one, known) for one in node.args)
    if isinstance(node, ast.Name):
        return node.id in known
    return isinstance(node, ast.Attribute) and node.attr in known


def given_to(body: list[ast.AST]) -> frozenset[str]:
    """The names that an assignment of ``body`` gives to one of them."""
    found: set[str] = set()
    for one in body:
        if isinstance(one, ast.Assign) and says(one.value, frozenset()):
            found |= {target.id for target in one.targets if isinstance(target, ast.Name)}
        elif isinstance(one, ast.AnnAssign) and one.value and says(one.value, frozenset()):
            found |= {one.target.id} if isinstance(one.target, ast.Name) else set()
    return frozenset(found)


def compares(node: ast.AST, known: frozenset[str]) -> bool:
    if isinstance(node, ast.Compare):
        sides = [node.left, *node.comparators]
        of_a_list = any(isinstance(one, ast.In | ast.NotIn) for one in node.ops)
        # A whole command beside a whole command is no name: ``argv == ["/bin/…", "-A"]``.
        return any(
            says(one, known) and (of_a_list or not isinstance(one, ast.List | ast.Tuple))
            for one in sides
        )
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return node.func.attr in ASKS and any(says(one, known) for one in node.args)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
        return says(node.right, known)
    return isinstance(node, ast.MatchValue) and says(node.value, known)


def compared(tree: ast.Module, known: frozenset[str]) -> Iterator[tuple[str, int]]:
    """Every comparison of ``tree`` with one of them: the function it is in — the outermost, or
    the class and the method —, and its line."""
    known |= given_to(list(ast.walk(tree)))

    def inside(node: ast.AST, where: str) -> Iterator[tuple[str, int]]:
        for one in ast.iter_child_nodes(node):
            name = where
            if isinstance(one, ast.ClassDef):
                name = f"{where}{one.name}."
            elif isinstance(one, DEFINED) and (not where or where.endswith(".")):
                name = f"{where}{one.name}"
            if compares(one, known):
                yield name, getattr(one, "lineno", 0)
            yield from inside(one, name)

    yield from inside(tree, "")


def every(root: Path) -> dict[tuple[str, str], list[int]]:
    """Under ``root``: the module and the function of every comparison, with its lines. A constant
    at the top of a module is known in all of them: it may be imported."""
    trees = {
        path.relative_to(root).as_posix(): ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(root.rglob("*.py"))
    }
    known = frozenset().union(*(given_to(list(tree.body)) for tree in trees.values()))
    found: dict[tuple[str, str], list[int]] = {}
    for path, tree in trees.items():
        for function, line in compared(tree, known):
            found.setdefault((path, function), []).append(line)
    return found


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
    "by its path": "def f():\n    return [p for p, line in rows if line.startswith('/bin/@')]",
    "one of more endings": "def f():\n    return [n for n in names if not n.endswith(('@', 'sh'))]",
    "by an equal, and a pass": """
        def f():
            for pid, name in started():
                if "@" == name:
                    continue
    """,
    "a case": """
        def f():
            match name:
                case "@":
                    return None
    """,
    "a set taken away": "def f():\n    return set(shell.descendants()) - {'@'}",
    "a set taken away, by its name": "def f():\n    return names.difference({'@'})",
    "one taken out": "def f():\n    names.remove('@')",
    "a constant of the module": "ITSELF: Final = '@'\ndef f():\n    return name != ITSELF",
    "a set of the module": """
        NOT_OURS = frozenset({"@", "sh"})
        def f():
            return [n for p, n in started() if n not in NOT_OURS]
    """,
    "a name of the function": "def f():\n    its = '@'\n    return [n for n in names if n != its]",
}
GREEN = {
    "a command, whole": "def f():\n    return argv == ['/bin/@', '-A'] or argv[:1] == ('/bin/@',)",
    "the launch of one": "def f():\n    return subprocess.run(['/bin/@', '-p', str(pid)])",
    "another name": "def f():\n    return [n for p, n in started() if n != 'pstree']",
    "by its pid": "def f():\n    return [p for p, n in started() if p != asking.pid]",
}


def suite(root: Path, **sources: str) -> dict[tuple[str, str], list[int]]:
    for name, source in sources.items():
        text = textwrap.dedent(source).replace("@", CALLED)
        (root / f"{name}.py").write_text(text, encoding="utf-8")
    return every(root)


@pytest.mark.parametrize("source", [pytest.param(one, id=name) for name, one in RED.items()])
def test_a_second_filter_is_red_where_it_compares(tmp_path: Path, source: str) -> None:
    found = suite(tmp_path, test_a=READS + textwrap.dedent(source))

    assert list(found) == [("test_a.py", "f")]


@pytest.mark.parametrize("source", [pytest.param(one, id=name) for name, one in GREEN.items()])
def test_what_compares_no_name_of_a_process_is_not(tmp_path: Path, source: str) -> None:
    assert suite(tmp_path, test_a=READS + textwrap.dedent(source)) == {}


def test_a_constant_is_known_where_it_is_imported(tmp_path: Path) -> None:
    found = suite(
        tmp_path,
        names="ITSELF = '@'\n",
        test_a="from names import ITSELF\ndef f():\n    return [n for n in all if n != ITSELF]\n",
        test_b="import names\nclass A:\n    def f(self):\n        return n != names.ITSELF\n",
    )

    assert found == {("test_a.py", "f"): [3], ("test_b.py", "A.f"): [4]}


def test_nobody_is_left_out_by_that_name() -> None:
    """Both ways: a second filter, and an exemption nobody needs any more."""
    found = every(TESTS)

    second = {where: lines for where, lines in found.items() if where not in MAY}
    assert second == {}, "a process is left out by its pid, by who launched it: see this module"
    assert set(MAY) - set(found) == set(), "these compare no more: take them off the list"
