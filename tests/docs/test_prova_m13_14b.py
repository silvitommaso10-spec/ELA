"""The proof by hand of M13.14b (``docs/GETTING_STARTED.md`` §36) and its script, kept together.

``scripts/prova_m13_14b.py`` reads §36 with the reader of M6.3c; here the same reader reads it, and
**the same script** walks its steps 2 and 3 against an ELA built by ``build`` in this process, with
the one thing replaced that ``tests/cli/test_section_22_on_the_cli.py`` replaces: how a line reaches
``ela`` — through Typer, not a shell. Step 1 is Tommaso's hand and the world of the Mac: it is not
walked. What §36 expects is what the CLI prints, and the sentence of before the branch is seen for
what it says: an ELA started from an older code.
"""

from __future__ import annotations

import asyncio
import importlib.util
import io
import re
import sys
from functools import cache
from pathlib import Path
from types import ModuleType

import pytest

from ela.permissions.scope import SCOPE_IS_SHOWN
from tests.api.reasons import opened
from tests.cli.test_section_22_on_the_cli import in_this_process
from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prova_m13_14b.py"
M10_3B = ROOT / "docs" / "milestones" / "M10.3b.md"
COUNT = re.compile(r"^(grep -cE '\^ELA_\(.+\)' \.env)$", re.MULTILINE)
"""The count of the SPEC of M10.3b, as it stands in its document."""


@cache
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("prova_m13_14b", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def todo() -> dict[int, list[object]]:
    module = script()
    found: dict[int, list[object]] = module.base.steps(
        module.base.blocks(module.GUIDE.read_text(encoding="utf-8"), module.HEADING)
    )
    return found


def test_section_36_has_the_steps_and_the_kinds_of_the_script() -> None:
    steps = todo()
    assert list(steps) == [1, 2, 3]
    kinds = {block.kind for blocks in steps.values() for block in blocks}  # type: ignore[attr-defined]
    assert kinds <= set(script().KINDS)
    assert [block.kind for block in steps[1]] == ["conteggio", "occhio", "mano"]  # type: ignore[attr-defined]
    assert [block.kind for block in steps[2]] == ["comando", "atteso", "assente"]  # type: ignore[attr-defined]
    assert [block.kind for block in steps[3]] == ["comando", "atteso"]  # type: ignore[attr-defined]


def test_the_hand_counts_with_the_command_of_m10_3b() -> None:
    """The count Tommaso makes by hand is the one the SPEC of M10.3b wrote, character by
    character: in the script, which prints it, and in §36, which says it."""
    found = COUNT.search(M10_3B.read_text(encoding="utf-8"))
    assert found is not None
    assert found.group(1) == script().COUNT
    section = script().base.section(script().GUIDE.read_text(encoding="utf-8"), script().HEADING)
    assert f"`{found.group(1)}`" in section


def test_the_reason_step_2_expects_is_the_one_the_guardian_writes() -> None:
    expected = todo()[2][1].body  # type: ignore[attr-defined]
    assert f"({SCOPE_IS_SHOWN})" in expected
    assert script().BEFORE_THE_BRANCH not in expected
    assert (ROOT / "docs" / "examples" / "browser-read-outside.json").is_file()


def test_the_sentence_of_before_the_branch_stops_the_proof_and_says_to_restart() -> None:
    """The negative case of the check of its own: the sentence of before M13.14b."""
    module = script()
    report = module.base.Report(io.StringIO())
    proof = module.Proof(report, lambda question: "")
    turn = module.Turn(
        task_id="t",
        last="outcome        denied\nreason         deny_by_decision: EXECUTING -> DENIED "
        "(targets ['example.org'] of browser.read are not within its scope "
        f"{module.BEFORE_THE_BRANCH})\nstate          DENIED\n",
    )

    with pytest.raises(module.base.Stop):
        module.an_expectation(2, todo()[2][1], turn, proof)

    assert report.failures == 1
    assert any("riavvia ELA dal branch" in line for line in report.lines)


def test_example_org_among_the_sites_of_read_is_seen() -> None:
    module = script()
    assert module.outside({"scopes": {"browser.read": ["example.com"]}})
    assert not module.outside({"scopes": {"browser.read": ["example.com", "example.org"]}})
    assert module.outside({})


async def test_steps_2_and_3_pass_with_what_the_cli_prints(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    monkeypatch.setattr(module.base, "run", in_this_process)
    report = module.base.Report(io.StringIO())

    def never_asked(question: str) -> str:
        raise AssertionError(f"steps 2 and 3 ask nothing, and this asked {question!r}")

    proof = module.Proof(report, never_asked)
    steps = todo()
    async with opened(monkeypatch, tmp_path):

        def walk() -> None:
            for number in (2, 3):
                module.a_step(number, steps[number], proof)

        await asyncio.to_thread(walk)

    lines = list(report.lines)
    assert not [line for line in lines if "FALLITO" in line], "\n".join(lines)
    assert "[2] PASSATO: l'uscita è quella attesa" in lines
    assert "[2] PASSATO: l'uscita non dice ['uv run']" in lines
    assert "[3] PASSATO: l'uscita è quella attesa" in lines
