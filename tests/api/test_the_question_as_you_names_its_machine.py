"""The question of a step «with your accounts» names its machine — on the Core too (M13.11, 342).

The SPEC, part three, «Ciò che vale per tutti», 9, and S2, 9: **every capability «with your
accounts» asks, and the question names the machine, also on the Core** — with two profiles, «your
accounts» are a machine's. On 2026-12-15, at step 9 of the proof by hand, the question of a
``browser.read_as_you`` placed on the Mac had no ``machine``: the bag named a machine only for a
node that verifies on its own (``there``). The name of the Core is the one ELA already uses where it
says on which machine a page is (S4): :data:`~ela.ports.THE_CORE`, the words of ``ela task show``.

One ELA as ``build`` makes it, with the account browser of ``ela.testing``; and the three surfaces
that answer — ``ela approvals``, the Command Center and the companion — each shown the question.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from ela.testing.fakes import FakeAccountBrowser
from tests.api.guided import Script, guided, question, run
from tests.api.test_task_pages import planned

STEP = "c4c2d7e1-5a3f-4b69-8d20-0000000000b1"


def a_step(capability: str) -> dict[str, Any]:
    """One step of ``capability`` on httpbin.org: a read, or a gesture on a page it opens."""
    gesture = capability.startswith("browser.act")
    arguments: dict[str, Any] = {
        "site": "httpbin.org",
        "path": "/forms/post",
        "purpose": "la prova",
    }
    if gesture:
        arguments |= {
            "fill": [["input[name=custname]", "ELA prova"]],
            "click": "form button",
            "expect_text": "ELA prova",
        }
    return {
        "id": STEP,
        "goal": "il modulo",
        "required_capabilities": [capability],
        "arguments": arguments,
        "risk": "HIGH" if gesture else ("LOW" if capability == "browser.read" else "MEDIUM"),
        "expected_result": "il modulo",
        "success_conditions": ["browser.expect_visible" if gesture else "browser.text_matches"],
        "requires_authorization": capability != "browser.read",
    }


async def asked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capability: str) -> Any:
    """The question of one step of ``capability``, on the Core: the Mac alone, no node."""
    async with guided(monkeypatch, tmp_path, Script([]), accounts=FakeAccountBrowser()) as g:
        task = await planned(g, a_step(capability))
        assert (await run(g, task))["outcome"] == "waiting_approval"
        return await question(g, task)


@pytest.mark.parametrize("capability", ["browser.read_as_you", "browser.act_as_you"])
async def test_the_question_of_a_step_with_your_accounts_on_the_core_names_the_core(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capability: str
) -> None:
    """The 342: «la domanda di uno step "as you" sul Mac nomina il Mac» — by the name ELA gives the
    Core where it says on which machine a page is."""
    from ela.ports import THE_CORE

    found = await asked(monkeypatch, tmp_path, capability)

    assert found["machine"] == THE_CORE


async def test_the_question_of_a_step_without_your_accounts_on_the_core_is_the_one_it_was(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The negative case: ``browser.act`` on the Core, in ELA's empty browser, names no machine —
    the question about this machine is the one it always was (M13.3)."""
    found = await asked(monkeypatch, tmp_path, "browser.act")

    assert found["machine"] == ""


@pytest.mark.parametrize("capability", ["browser.read_as_you", "browser.act_as_you"])
async def test_every_surface_that_answers_shows_the_machine_of_a_step_with_your_accounts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capability: str
) -> None:
    """The 342 on every surface that offers the yes (``tests/api/test_answering_surfaces.py``):
    ``ela approvals``, the Command Center, the companion."""
    from ela.api import companion, console
    from ela.api.schemas import ApprovalOut
    from ela.cli.system import _questions
    from ela.ports import THE_CORE

    found = await asked(monkeypatch, tmp_path, capability)
    out = ApprovalOut.model_validate(found)

    printed = _questions([found])
    (row,) = [line for line in printed.splitlines() if line.startswith("machine ")]
    assert row.split(None, 1)[1].strip() == THE_CORE
    for surface in (console, companion):
        page = str(surface._pairs(out, True))
        assert "Su quale macchina" in page and THE_CORE in page, surface.__name__
