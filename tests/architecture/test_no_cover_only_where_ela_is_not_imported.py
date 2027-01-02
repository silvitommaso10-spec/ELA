"""**``no_cover`` is only for a module that does not import ``ela``** (M9.10, repair 2).

``no_cover``, of pytest-cov, stops the tracer while the body of a test runs. The files of
:data:`READ_SOURCES` read sources — thousands of trees — and never enter a function of ``ela``:
under the tracer they cost two or three times as much, and the measure learns nothing from them.
They carry the mark, on the whole module.

**On a test that does enter ``ela`` the same mark takes lines out of the measure**, and only the
packages of the critical gate would say so, red; of any other the number would go down and nobody
would be told. So the rule, by exclusion. A module of ``tests/`` that names ``no_cover`` — the
mark, the fixture asked by name or through ``usefixtures`` — is red if it, or a module of ``tests``
it imports, and so on, at the top or inside a function,

- imports ``ela`` or a module of it, with an ``import`` or by a constant name;
- loads a module **by a name the rule cannot read** (``import_module(name)``), or **by its path**
  (``spec_from_file_location``, ``SourceFileLoader``, ``run_path``): many tests load a script so,
  and the script imports ``ela``. The path is not read: any of the three is red, and so is a loader
  of the two lists that is given another name (``import_module as load``).

**What it does not see**: a loader that is not in the two lists, taken from
``test_every_way_a_test_runs_a_script.py``, or one taken with ``getattr``; code run by ``exec``; a
fixture of a ``conftest.py`` or of a plugin, which nobody imports; and what a package that is not
of ``tests`` does. A child process is outside: the tracer never followed it.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.scripts.test_every_way_a_test_runs_a_script import BY_NAME, BY_PATH

ROOT = Path(__file__).resolve().parents[2]
MARK = "_".join(("no", "cover"))
"""The name, written so that this file does not say it of itself."""
READ_SOURCES = {
    "tests/architecture/test_exemptions.py",
    "tests/architecture/test_no_time_is_let_pass.py",
    "tests/architecture/test_nobody_is_left_out_by_the_name_ps.py",
    "tests/architecture/test_rules_detect_violations.py",
    "tests/architecture/test_skips_are_written_in_one_place.py",
    "tests/scripts/test_every_way_a_test_runs_a_script.py",
}
"""Those of the measure of M9.10, the rule of M9.12 on the time a test lets pass, which the tracer
made 6 or 7 seconds longer, and the one of M9.14 on the name of ``ps``, 2 seconds: a new one is
measured first, and then written here."""


def names_the_mark(tree: ast.Module) -> bool:
    return any(
        (isinstance(node, ast.Attribute) and node.attr == MARK)
        or (isinstance(node, ast.arg) and node.arg == MARK)
        or (isinstance(node, ast.Constant) and node.value == MARK)
        or (isinstance(node, ast.alias) and MARK in (node.name, node.asname))
        for node in ast.walk(tree)
    )


def imported(tree: ast.Module) -> Iterator[str]:
    """Every module ``tree`` imports, wherever it is written, by an ``import`` or by a constant
    given to one of ``BY_NAME``."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            base = node.module or ""
            yield base
            yield from (f"{base}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Call) and _name(node.func) in BY_NAME and _read(node):
            yield node.args[0].value  # type: ignore[attr-defined]


def not_followed(tree: ast.Module) -> Iterator[str]:
    """Every load of ``tree`` that does not say which module it loads: one of ``BY_PATH`` wherever
    it is named, one of ``BY_NAME`` anywhere but in a call with a constant — a name that is not
    one, the loader given another name or handed to somebody —, and a relative import."""
    followed = {
        id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call) and _read(node)
    }
    for node in ast.walk(tree):
        name = _name(node)
        if name in BY_PATH:
            yield f"loads a module by its path, with {name}"
        elif name in BY_NAME and id(node) not in followed:
            yield f"loads a module by a name the rule cannot read, with {name}"
        elif isinstance(node, ast.ImportFrom) and node.level:
            yield "imports a module by a relative name"


def _name(node: ast.AST) -> str | None:
    """The name ``node`` uses; of an ``import``, only one it changes: the others are used later."""
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return node.name if isinstance(node, ast.alias) and node.asname else None


def _read(call: ast.Call) -> bool:
    first = call.args[0] if call.args else None
    return isinstance(first, ast.Constant) and isinstance(first.value, str)


def file_of(root: Path, module: str) -> Path | None:
    """The file of a module of ``tests``, or ``None`` for a name that is not one."""
    path = root.joinpath(*module.split("."))
    return next(
        (one for one in (path.with_suffix(".py"), path / "__init__.py") if one.is_file()), None
    )


def the_way_to_ela(root: Path, path: Path) -> str | None:
    """How ``path`` reaches ``ela``, or a load the rule does not follow — or ``None``."""
    seen: set[Path] = set()
    todo = [path]
    while todo:
        here = todo.pop()
        if here in seen:
            continue
        seen.add(here)
        tree, name = ast.parse(here.read_text(encoding="utf-8")), here.relative_to(root).as_posix()
        for load in not_followed(tree):
            return f"{name} {load}"
        for module in imported(tree):
            top = module.split(".")[0]
            if top == "ela":
                return f"{name} imports {module}"
            if top == "tests" and (further := file_of(root, module)) is not None:
                todo.append(further)
    return None


def with_the_mark(root: Path) -> list[Path]:
    """The modules of ``tests`` that name the mark: only one whose text holds the word is parsed."""
    texts = {
        path: path.read_text(encoding="utf-8") for path in sorted((root / "tests").rglob("*.py"))
    }
    return [
        path for path, text in texts.items() if MARK in text and names_the_mark(ast.parse(text))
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
            "tests/test_one.py loads a module by a name the rule cannot read, with import_module",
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
        (
            WITH_THE_MARK + "from importlib import util\ndef test_it(path):\n"
            "    util.module_from_spec(util.spec_from_file_location('one', path))\n",
            "",
            "tests/test_one.py loads a module by its path, with spec_from_file_location",
        ),
        (
            WITH_THE_MARK + "from importlib.machinery import SourceFileLoader\n"
            "SourceFileLoader('one', 'scripts/one.py').load_module()\n",
            "",
            "tests/test_one.py loads a module by its path, with SourceFileLoader",
        ),
        (
            WITH_THE_MARK + "import runpy\nrunpy.run_path('scripts/one.py')\n",
            "",
            "tests/test_one.py loads a module by its path, with run_path",
        ),
        (
            WITH_THE_MARK + "from tests.a_helper import load\n",
            "import runpy\ndef load(path):\n    return runpy.run_path(path)\n",
            "tests/a_helper.py loads a module by its path, with run_path",
        ),
        (
            WITH_THE_MARK + "from importlib import import_module as load\ndef test_it(name):\n"
            "    load(name)\n",
            "",
            "tests/test_one.py loads a module by a name the rule cannot read, with import_module",
        ),
        (
            WITH_THE_MARK + "from runpy import run_path as go\ngo('scripts/one.py')\n",
            "",
            "tests/test_one.py loads a module by its path, with run_path",
        ),
        (
            WITH_THE_MARK + "import importlib\nload = importlib.import_module\nload('ela')\n",
            "",
            "tests/test_one.py loads a module by a name the rule cannot read, with import_module",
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
        "by a path, from a spec",
        "by a path, with a loader",
        "by a path, run",
        "by a path, through a helper",
        "by a name, with a loader renamed",
        "by a path, with a loader renamed",
        "by a name, with a loader bound to another name",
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
        WITH_THE_MARK + "import importlib\nimportlib.import_module('tests.a_helper')\n"
        "LOADERS = ('run_path', 'import_module')\n",
    ],
    ids=("the mark without ela", "ela without the mark", "another package", "a name it reads"),
)
def test_the_mark_alone_and_ela_alone_are_fine(tmp_path: Path, source: str) -> None:
    assert broken(suite(tmp_path, source, "import ast\n")) == []
