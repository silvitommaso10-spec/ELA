"""The tracer stands still while pytest rewrites a file, and measures the rest (M9.10, repair 5).

``the_rewriting_is_not_measured`` of ``tests/conftest.py`` leans on a private name of pytest, and
stops the measure of the suite for an instant hundreds of times. What could go wrong: the name is
gone and nobody notices, a pause that never ends, a line of the product that is no longer counted.
The last one is shown on a project of the test's, measured with the repair and without.

**And a pause is a pause where the suite runs, in a worker of xdist** (112). Until 2026-12-30 this
file ran its project with xdist turned off, and was green on a repair that did nothing: in a worker
pytest-cov has two measures open, a pause closes one, and coverage takes the other up again. The
project runs both ways now. **And with the measure turned off** (111) a marked test finds no measure
to pause, and passes: ``--no-cov`` had been red on every test of the four marked files.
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
MARKED = """
import pytest

from watch import told


def test_before():
    told("before the mark")


@pytest.mark.no_cover
def test_marked():
    told("in the mark")


def test_after():
    told("after the mark")
"""
WATCH = """
import os
import sys


def told(what):
    with open(os.environ["WATCHED"], "a", encoding="utf-8") as out:
        out.write(f"{what}: {'on' if sys.gettrace() is not None else 'still'}\\n")
"""
CONFTEST = """
import os

from _pytest.assertion import rewrite

from watch import told

real = rewrite._rewrite_test
REPAIRED = os.environ["REPAIRED"] == "yes"


def watched(fn, config):
    if fn.name.startswith("test_"):
        told(f"rewriting {fn.name}")
    return real(fn, config)


rewrite._rewrite_test = watched

if REPAIRED:
    from tests.conftest import pytest_sessionstart


def pytest_configure(config):
    if REPAIRED:
        from tests.conftest import a_pause_finds_a_measure, the_rewriting_is_not_measured

        a_pause_finds_a_measure(config)
        the_rewriting_is_not_measured(config)
"""
CLEAN = ("COV_CORE", "SUITE_LOG", "PYTEST_XDIST")
"""What a run inside a run must not inherit."""


def the_environment() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.startswith(CLEAN)}


def measured(folder: Path, *, repaired: bool, workers: int) -> tuple[dict[str, Any], list[str]]:
    """The project measured from nothing: what coverage says of ``app``, and, in order, whether the
    tracer was on while pytest rewrote each file, and before, in and after a marked test."""
    (folder / "app").mkdir(parents=True)
    (folder / "app" / "__init__.py").write_text("", encoding="utf-8")
    (folder / "app" / "decide.py").write_text(DECIDE, encoding="utf-8")
    (folder / "watch.py").write_text(WATCH, encoding="utf-8")
    (folder / "test_at_the_import.py").write_text(AT_THE_IMPORT, encoding="utf-8")
    (folder / "test_in_the_test.py").write_text(IN_THE_TEST, encoding="utf-8")
    (folder / "test_marked.py").write_text(MARKED, encoding="utf-8")
    (folder / "conftest.py").write_text(CONFTEST, encoding="utf-8")
    (folder / "pytest.ini").write_text("[pytest]\naddopts =\n", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", f"-n{workers}"]
        + ["--cov=app", "--cov-branch", "--cov-report=json"],
        cwd=folder,
        capture_output=True,
        text=True,
        env={
            **the_environment(),
            "PYTHONPATH": os.pathsep.join([str(folder), str(ROOT)]),
            "PYTHONDONTWRITEBYTECODE": "1",
            "REPAIRED": "yes" if repaired else "no",
            "WATCHED": str(folder / "watched.txt"),
        },
    )
    assert done.returncode == 0, done.stdout + done.stderr
    files = json.loads((folder / "coverage.json").read_text(encoding="utf-8"))["files"]
    return files, (folder / "watched.txt").read_text(encoding="utf-8").splitlines()


def told(*, rewriting: str, in_the_mark: str) -> list[str]:
    names = ("test_at_the_import.py", "test_in_the_test.py", "test_marked.py")
    return [
        *(f"rewriting {name}: {rewriting}" for name in names),
        "before the mark: on",
        f"in the mark: {in_the_mark}",
        "after the mark: on",
    ]


@pytest.mark.parametrize("workers", [0, 1], ids=["in-one-process", "in-a-worker-of-xdist"])
def test_what_is_measured_is_the_same_and_the_rewriting_is_not_in_it(
    tmp_path: Path, workers: int
) -> None:
    """A line of the product run while a file of tests is imported, and one run inside a test:
    both counted, with the same branches, and a function nobody calls is still missing. The tracer
    is on in a test and still in a marked one and for the rewriting — where the suite runs, too.

    **The first half is the defect**, and the day pytest-cov does not have it any more it is red:
    then ``pytest_sessionstart`` of ``tests/conftest.py`` can go."""
    before, watched_before = measured(tmp_path / "before", repaired=False, workers=workers)
    after, watched_after = measured(tmp_path / "after", repaired=True, workers=workers)

    unrepaired = told(rewriting="on", in_the_mark="on" if workers else "still")
    assert watched_before == unrepaired, "the precondition"
    assert watched_after == told(rewriting="still", in_the_mark="still")
    assert after == before
    (decide,) = [one for name, one in after.items() if name.endswith("decide.py")]
    assert decide["summary"]["covered_branches"] == 2
    assert decide["missing_lines"] == [9]


A_MARKED_TEST = (
    "tests/architecture/test_skips_are_written_in_one_place.py"
    "::test_the_kit_s_declaration_is_exempt_and_another_condition_beside_it_is_not"
)


@pytest.mark.parametrize("workers", [0, 1], ids=["in-one-process", "in-a-worker-of-xdist"])
def test_a_marked_test_of_this_suite_passes_with_the_measure_turned_off(workers: int) -> None:
    """``--no-cov`` beside ``--cov``, as whoever wants one quick test types it: ``addopts`` has the
    second. pytest-cov then has the mark and no controller, and its pause fell on ``None``."""
    done = subprocess.run(
        [sys.executable, "-m", "pytest", A_MARKED_TEST, "-p", "no:cacheprovider"]
        + ["--cov=ela", "--no-cov", f"-n{workers}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=the_environment(),
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert "1 passed" in done.stdout
