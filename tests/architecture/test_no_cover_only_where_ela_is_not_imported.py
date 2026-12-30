"""**``no_cover`` is only for a module that does not import ``ela``** (M9.10, repair 2).

``no_cover``, of pytest-cov, stops the tracer while the body of a test runs. Four files of this
suite read sources — thousands of trees — and never enter a function of ``ela``: under the tracer
they cost two or three times as much, and the measure learns nothing from them. Those four carry
the mark, on the whole module.

**On a test that does enter ``ela`` the same mark takes lines out of the measure**, and only the
packages of the critical gate would say so, red; of any other the number would go down and nobody
would be told. So the rule, by exclusion: a module of ``tests/`` that names ``no_cover`` — the
mark, the fixture asked by name or through ``usefixtures`` — imports nothing of ``ela``, at the top
or inside a function, by itself or through the modules of ``tests`` it imports; and it loads no
module by a name this file cannot read (``import_module(name)``), because it could be one.

**What it does not follow, by name**: a ``conftest.py``, whose fixtures run in the set-up and in
the teardown, where the mark stops nothing; and a child process, which the tracer never followed.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MARK = "_".join(("no", "cover"))
"""The name, written so that this file does not say it of itself."""
BY_NAME = frozenset({"import_module", "__import__", "run_module"})
READ_SOURCES = {
    "tests/architecture/test_exemptions.py",
    "tests/architecture/test_rules_detect_violations.py",
    "tests/architecture/test_skips_are_written_in_one_place.py",
    "tests/scripts/test_every_way_a_test_runs_a_script.py",
}
"""The four of the measure of M9.10: a new one is measured first, and then written here."""


def names_the_mark(tree: ast.Module) -> bool:
    return any(
        (isinstance(node, ast.Attribute) and node.attr == MARK)
        or (isinstance(node, ast.arg) and node.arg == MARK)
        or (isinstance(node, ast.Constant) and node.value == MARK)
        or (isinstance(node, ast.alias) and MARK in (node.name, node.asname))
        for node in ast.walk(tree)
    )


def imported(tree: ast.Module) -> Iterator[str]:
    """Every module ``tree`` imports, wherever it is written; ``?`` for one loaded by a name that
    is not a constant."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            yield "?" if node.level else base
            yield from (f"{base}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Call):
            called = node.func.attr if isinstance(node.func, ast.Attribute) else None
            called = node.func.id if isinstance(node.func, ast.Name) else called
            if called in BY_NAME:
                first = node.args[0] if node.args else None
                named = isinstance(first, ast.Constant) and isinstance(first.value, str)
                yield str(first.value) if named else "?"  # type: ignore[union-attr]


def file_of(root: Path, module: str) -> Path | None:
    """The file of a module of ``tests``, or ``None`` for a name that is not one."""
    path = root.joinpath(*module.split("."))
    return next(
        (one for one in (path.with_suffix(".py"), path / "__init__.py") if one.is_file()), None
    )


def the_way_to_ela(root: Path, path: Path) -> str | None:
    """How ``path`` reaches ``ela``, or a load nobody can read — or ``None``."""
    seen: set[Path] = set()
    todo = [path]
    while todo:
        here = todo.pop()
        if here in seen:
            continue
        seen.add(here)
        for module in imported(ast.parse(here.read_text(encoding="utf-8"))):
            top = module.split(".")[0]
            if top in ("ela", "?"):
                said = "a module by a name the rule cannot read" if top == "?" else module
                return f"{here.relative_to(root).as_posix()} imports {said}"
            if top == "tests" and (further := file_of(root, module)) is not None:
                todo.append(further)
    return None


def with_the_mark(root: Path) -> list[Path]:
    return [
        path
        for path in sorted((root / "tests").rglob("*.py"))
        if names_the_mark(ast.parse(path.read_text(encoding="utf-8")))
    ]


def broken(root: Path) -> list[str]:
    """Every module that names the mark and reaches ``ela``, with the way it does."""
    found = ((path, the_way_to_ela(root, path)) for path in with_the_mark(root))
    return [f"{path.relative_to(root).as_posix()}: {way}" for path, way in found if way]


def test_no_module_with_the_mark_reaches_ela() -> None:
    assert broken(ROOT) == [], f"{MARK} on a module that imports ela takes lines out of the measure"


def test_the_modules_with_the_mark_are_the_ones_that_were_measured() -> None:
    assert {path.relative_to(ROOT).as_posix() for path in with_the_mark(ROOT)} == READ_SOURCES


WITH_THE_MARK = "import pytest\n\npytestmark = pytest.mark.{mark}\n"
HELPER = "tests/a_helper.py"


def suite(tmp_path: Path, source: str, helper: str = "") -> Path:
    """A suite of two modules: a test, and a module of ``tests`` it may import."""
    (tmp_path / "tests").mkdir()
    (tmp_path / HELPER).write_text(helper, encoding="utf-8")
    (tmp_path / "tests" / "test_one.py").write_text(source.format(mark=MARK), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize(
    ("source", "helper", "way"),
    [
        (
            WITH_THE_MARK + "from ela.domain import Task\n",
            "",
            "tests/test_one.py imports ela.domain",
        ),
        (WITH_THE_MARK + "import ela\n", "", "tests/test_one.py imports ela"),
        (
            WITH_THE_MARK + "def test_it():\n    from ela import ports\n",
            "",
            "tests/test_one.py imports ela",
        ),
        (
            "import ela.ports\ndef test_it({mark}):\n    pass\n",
            "",
            "tests/test_one.py imports ela.ports",
        ),
        (
            "import pytest, ela.ports\n@pytest.mark.usefixtures('{mark}')\n"
            "def test_it():\n    pass\n",
            "",
            "tests/test_one.py imports ela.ports",
        ),
        (
            WITH_THE_MARK + "import importlib\nimportlib.import_module('ela.tools.registry')\n",
            "",
            "tests/test_one.py imports ela.tools.registry",
        ),
        (
            WITH_THE_MARK + "from importlib import import_module\ndef test_it(name):\n"
            "    import_module(name)\n",
            "",
            "tests/test_one.py imports a module by a name the rule cannot read",
        ),
        (
            WITH_THE_MARK + "from tests.a_helper import build\n",
            "def build():\n    from ela.composition import build\n",
            "tests/a_helper.py imports ela.composition",
        ),
        (
            WITH_THE_MARK + "from tests import a_helper\n",
            "import ela.composition\n",
            "tests/a_helper.py imports ela.composition",
        ),
    ],
    ids=(
        "from the top",
        "the package",
        "inside a function",
        "the fixture",
        "usefixtures",
        "by a constant name",
        "by an unreadable name",
        "through a helper",
        "through a helper taken from its package",
    ),
)
def test_the_mark_on_a_module_that_reaches_ela_is_found(
    tmp_path: Path, source: str, helper: str, way: str
) -> None:
    assert broken(suite(tmp_path, source, helper)) == [f"tests/test_one.py: {way}"]


@pytest.mark.parametrize(
    "source",
    [
        WITH_THE_MARK + "from tests import a_helper\nELA = 'ela.domain'\n",
        "import ela.domain\nfrom tests import a_helper\n",
        "import elastic\n" + WITH_THE_MARK,
    ],
    ids=("the mark without ela", "ela without the mark", "another package"),
)
def test_the_mark_alone_and_ela_alone_are_fine(tmp_path: Path, source: str) -> None:
    assert broken(suite(tmp_path, source, "import ast\n")) == []
