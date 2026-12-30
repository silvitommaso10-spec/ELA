"""The tracer stands still while pytest rewrites a file, and measures the rest (M9.10, repair 5).

``the_rewriting_is_not_measured`` of ``tests/conftest.py`` leans on a private name of pytest, and
stops the measure of the suite for an instant hundreds of times. What could go wrong: the name is
gone and nobody notices, a pause that never ends, a line of the product that is no longer counted.
The last one is shown on a project of the test's, measured with the repair and without.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from _pytest.assertion import rewrite

from tests.conftest import the_rewriting_is_not_measured

ROOT = Path(__file__).resolve().parents[1]
NAME = "_rewrite_test"


class Controller:
    """What pytest-cov's controller does here, and in which order."""

    def __init__(self, *, started: bool = True) -> None:
        self.started = started
        self.done: list[str] = []

    def pause(self) -> None:
        self.started = False
        self.done.append("pause")

    def resume(self) -> None:
        self.started = True
        self.done.append("resume")


def a_config(controller: Controller | None, *, plugin: bool = True) -> Any:
    found = SimpleNamespace(cov_controller=controller) if plugin else None
    return SimpleNamespace(pluginmanager=SimpleNamespace(getplugin=lambda name: found))


def test_pytest_still_rewrites_a_file_by_the_name_the_repair_replaces() -> None:
    """The day pytest renames it, the repair does nothing and says nothing: this test does."""
    assert callable(getattr(rewrite, NAME, None))
    assert NAME in rewrite.AssertionRewritingHook.exec_module.__code__.co_names


def test_the_repair_is_in_this_suite(pytestconfig: pytest.Config) -> None:
    measured = pytestconfig.pluginmanager.getplugin("_cov") is not None
    ours = getattr(rewrite, NAME).__qualname__.startswith(the_rewriting_is_not_measured.__name__)

    assert ours == measured


def test_the_measure_stops_for_the_rewriting_and_starts_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = Controller()

    def rewritten(fn: str, config: str) -> tuple[str, str, bool]:
        controller.done.append("rewrite")
        return fn, config, controller.started

    monkeypatch.setattr(rewrite, NAME, rewritten)
    the_rewriting_is_not_measured(a_config(controller))

    assert getattr(rewrite, NAME)("a file", "its config") == ("a file", "its config", False)
    assert controller.done == ["pause", "rewrite", "resume"]
    assert controller.started


def test_a_file_that_does_not_parse_starts_the_measure_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = Controller()

    def rewritten(fn: str, config: str) -> None:
        raise SyntaxError(fn)

    monkeypatch.setattr(rewrite, NAME, rewritten)
    the_rewriting_is_not_measured(a_config(controller))
    with pytest.raises(SyntaxError):
        getattr(rewrite, NAME)("a file", "its config")

    assert controller.done == ["pause", "resume"]


@pytest.mark.parametrize("controller", [None, Controller(started=False)], ids=["none", "stopped"])
def test_a_measure_that_is_not_running_is_not_started(
    monkeypatch: pytest.MonkeyPatch, controller: Controller | None
) -> None:
    """The main process of xdist, a test with ``no_cover`` that imports a module of tests: a
    ``resume`` there would start what somebody else had stopped."""
    monkeypatch.setattr(rewrite, NAME, lambda fn, config: "rewritten")
    the_rewriting_is_not_measured(a_config(controller))

    assert getattr(rewrite, NAME)("a file", "its config") == "rewritten"
    assert controller is None or (controller.done == [] and not controller.started)


def test_without_the_measure_nothing_is_replaced(monkeypatch: pytest.MonkeyPatch) -> None:
    def rewritten(fn: str, config: str) -> None: ...

    monkeypatch.setattr(rewrite, NAME, rewritten)
    the_rewriting_is_not_measured(a_config(None, plugin=False))

    assert getattr(rewrite, NAME) is rewritten


DECIDE = """
def decide(flag):
    if flag:
        return "yes"
    return "no"


def never():
    return "never"
"""
AT_THE_IMPORT = """
from app.decide import decide

SAID = decide(True)


def test_it():
    assert SAID == "yes"
"""
IN_THE_TEST = """
def test_it():
    from app.decide import decide

    assert decide(False) == "no"
"""
CONFTEST = """
import os

import coverage
from _pytest.assertion import rewrite

real = rewrite._rewrite_test


def watched(fn, config):
    if fn.name.startswith("test_"):
        with open(os.environ["WATCHED"], "a", encoding="utf-8") as out:
            out.write(f"{fn.name} {coverage.Coverage.current() is not None}\\n")
    return real(fn, config)


rewrite._rewrite_test = watched


def pytest_configure(config):
    if os.environ["REPAIRED"] == "yes":
        from tests.conftest import the_rewriting_is_not_measured

        the_rewriting_is_not_measured(config)
"""


def measured(folder: Path, *, repaired: bool) -> tuple[dict[str, Any], list[str]]:
    """The project measured from nothing: what coverage says of ``app``, and, file by file,
    whether the measure was running while pytest rewrote it."""
    (folder / "app").mkdir(parents=True)
    (folder / "app" / "__init__.py").write_text("", encoding="utf-8")
    (folder / "app" / "decide.py").write_text(DECIDE, encoding="utf-8")
    (folder / "test_at_the_import.py").write_text(AT_THE_IMPORT, encoding="utf-8")
    (folder / "test_in_the_test.py").write_text(IN_THE_TEST, encoding="utf-8")
    (folder / "conftest.py").write_text(CONFTEST, encoding="utf-8")
    (folder / "pytest.ini").write_text("[pytest]\naddopts =\n", encoding="utf-8")
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("COV_CORE", "SUITE_LOG"))}
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:xdist"]
        + ["--cov=app", "--cov-branch", "--cov-report=json"],
        cwd=folder,
        capture_output=True,
        text=True,
        env={
            **clean,
            "PYTHONPATH": os.pathsep.join([str(folder), str(ROOT)]),
            "PYTHONDONTWRITEBYTECODE": "1",
            "REPAIRED": "yes" if repaired else "no",
            "WATCHED": str(folder / "watched.txt"),
        },
    )
    assert done.returncode == 0, done.stdout + done.stderr
    files = json.loads((folder / "coverage.json").read_text(encoding="utf-8"))["files"]
    return files, (folder / "watched.txt").read_text(encoding="utf-8").splitlines()


def test_what_is_measured_is_the_same_and_the_rewriting_is_not_in_it(tmp_path: Path) -> None:
    """A line of the product run while a file of tests is imported, and one run inside a test:
    both counted, with the same branches, and a function nobody calls is still missing."""
    before, watched_before = measured(tmp_path / "before", repaired=False)
    after, watched_after = measured(tmp_path / "after", repaired=True)

    names = ("test_at_the_import.py", "test_in_the_test.py")
    assert sorted(watched_before) == [f"{name} True" for name in names], "the precondition"
    assert sorted(watched_after) == [f"{name} False" for name in names]
    assert after == before
    (decide,) = [one for name, one in after.items() if name.endswith("decide.py")]
    assert decide["summary"]["covered_branches"] == 2
    assert decide["missing_lines"] == [9]
