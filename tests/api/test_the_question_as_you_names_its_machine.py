"""The question of a step «with your accounts» names its machine — on the Core too (M13.11, 342
and 353).

The SPEC, part three, «Ciò che vale per tutti», 9, and S2, 9: **every capability «with your
accounts» asks, and the question names the machine, also on the Core** — with two profiles, «your
accounts» are a machine's. On 2026-12-15, at step 9 of the proof by hand, the question of a
``browser.read_as_you`` placed on the Mac had no ``machine``: the bag named a machine only for a
node that verifies on its own (``there``). The name of the Core is the one ELA already uses where it
says on which machine a page is (S4): :data:`~ela.ports.THE_CORE`, the words of ``ela task show``.

**Every one of them, since the 353**: until 2026-12-23 a set of two ids in the executor said which,
and the other four with the profile — the login, the guided session, the two files — named no
machine. No list says it now: the tool says of its own call whether its browser is the one with the
profile (``Visit.with_your_accounts``, ``Guided.with_your_accounts``), and here the world is closed
from the other side — the tools of production that are **handed that browser**, or whose session's
gestures are.

One ELA as ``build`` makes it, with the account browser of ``ela.testing``; and the three surfaces
that answer — ``ela approvals``, the Command Center and the companion — each shown the question.
"""

from __future__ import annotations

import stat
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Final

import pytest

from ela.domain import CapabilityId
from ela.ports import ToolPort
from ela.testing.fakes import FakeAccountBrowser, FakePage, FakeVault, FakeVaultEntry
from ela.tools.guided import BrowserGuidedTool
from tests.api.guided import Guided, Script, guided, question, run
from tests.api.test_task_pages import planned
from tests.permissions.catalogue_calls import CALLS, CATALOGUE, SITE

STEP = "c4c2d7e1-5a3f-4b69-8d20-0000000000b1"
ENTRY: Final = FakeVaultEntry(
    CALLS["browser.login"]["entry"],
    "La prova",
    (f"https://{SITE}/login",),
    "mario.rossi@example.com",
    "-".join(("SENTINEL", "of", "the", "word")),
    "m…@example.com",
)
WITH_YOUR_ACCOUNTS: Final = (
    "browser.read_as_you",
    "browser.act_as_you",
    "browser.login",
    "browser.guided_as_you",
    "browser.download_as_you",
    "browser.upload_as_you",
)
"""The capabilities this file asks a question of. **Held to the tools of production** by
:func:`test_no_capability_with_your_accounts_is_left_out_of_this_file`."""
WITHOUT: Final = (
    "browser.act",
    "browser.guided",
    "browser.download",
    "browser.upload",
)
"""Their twins on the empty browser that ask a question: the negative cases. ``browser.read`` is
``LOW``, and asks none."""
CONDITIONS: Final[dict[str, list[str]]] = {
    "read": ["browser.text_matches"],
    "act": ["browser.expect_visible"],
    "login": ["browser.login_form_gone"],
    "guided": ["guided.closed", "guided.gestures_audited", "guided.reservations_closed"],
    "download": ["browser.file_downloaded"],
    "upload": ["browser.expect_visible"],
}


def a_step(capability: str) -> dict[str, Any]:
    """One step of ``capability``, with the call the closed world of the catalogue holds for it."""
    spec = CATALOGUE.get(CapabilityId(capability))
    return {
        "id": STEP,
        "goal": "il modulo",
        "required_capabilities": [capability],
        "arguments": CALLS[capability],
        "risk": spec.risk.value,
        "expected_result": "il modulo",
        "success_conditions": CONDITIONS[capability.removeprefix("browser.").split("_as_you")[0]],
        "requires_authorization": spec.requires_authorization,
    }


@asynccontextmanager
async def an_ela(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Guided]:
    """The Mac alone, no node: the browser of the profile a fake, a vault open on one entry, and
    the file an upload names under the declared root."""
    program = tmp_path / "bw"
    program.write_bytes(b"\xcf\xfa\xed\xfe a native program")
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    given = tmp_path / "files" / CALLS["browser.upload"]["file"]
    given.parent.mkdir(parents=True, exist_ok=True)
    given.write_bytes(b"il file della prova\n")
    async with guided(
        monkeypatch,
        tmp_path,
        Script([]),
        accounts=FakeAccountBrowser(FakePage()),
        vault=FakeVault([ENTRY]),
        ELA_VAULT_PROGRAM=str(program),
    ) as g:
        yield g


async def asked(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capability: str) -> Any:
    """The question of one step of ``capability``, on the Core."""
    async with an_ela(monkeypatch, tmp_path) as g:
        task = await planned(g, a_step(capability))
        ran = await run(g, task)
        assert ran["outcome"] == "waiting_approval", ran
        return await question(g, task)


def on_the_profile(tools: tuple[ToolPort, ...], accounts: object) -> set[str]:
    """The capabilities whose tool is **handed the browser with the profile** — whatever the tool
    says of itself —, or whose guided session makes its gestures with one of those."""
    handed = {
        str(tool.capability_id)
        for tool in tools
        if any(value is accounts for value in vars(tool).values())
    }
    sessions = {
        str(tool.capability_id)
        for tool in tools
        if isinstance(tool, BrowserGuidedTool)
        and {str(tool._kind.gestures.read), str(tool._kind.gestures.act)} & handed
    }
    return handed | sessions


async def test_no_capability_with_your_accounts_is_left_out_of_this_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """**The closed world of the 353**: a new tool on the browser with the profile makes this red
    until its question is asked below."""
    async with an_ela(monkeypatch, tmp_path) as g:
        found = on_the_profile(g.ela.tools.tools(), g.ela.accounts)

    assert found == set(WITH_YOUR_ACCOUNTS)


def test_a_tool_handed_the_profile_is_found_whatever_it_says_of_itself() -> None:
    """The negative case of the closed world, on tools built here: one that holds the browser is
    found though it says nothing, one that holds another is not."""

    class Holding:
        capability_id = "browser.nuova_as_you"

        def __init__(self, browser: object) -> None:
            self._browser = browser

    accounts = object()

    assert on_the_profile((Holding(accounts),), accounts) == {"browser.nuova_as_you"}  # type: ignore[arg-type]
    assert on_the_profile((Holding(object()),), accounts) == set()  # type: ignore[arg-type]


@pytest.mark.parametrize("capability", WITH_YOUR_ACCOUNTS)
async def test_the_question_of_a_step_with_your_accounts_on_the_core_names_the_core(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capability: str
) -> None:
    """The 342 and the 353: «la domanda di uno step "as you" sul Mac nomina il Mac» — by the name
    ELA gives the Core where it says on which machine a page is."""
    from ela.ports import THE_CORE

    found = await asked(monkeypatch, tmp_path, capability)

    assert found["machine"] == THE_CORE


@pytest.mark.parametrize("capability", WITHOUT)
async def test_the_question_of_a_step_without_your_accounts_on_the_core_is_the_one_it_was(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capability: str
) -> None:
    """The negative case: the twins on the Core in ELA's empty browser name no machine — the
    question about this machine is the one it always was (M13.3)."""
    found = await asked(monkeypatch, tmp_path, capability)

    assert found["machine"] == ""


@pytest.mark.parametrize("capability", WITH_YOUR_ACCOUNTS)
async def test_every_surface_that_answers_shows_the_machine_of_a_step_with_your_accounts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capability: str
) -> None:
    """The 342 and the 353 on every surface that offers the yes
    (``tests/api/test_answering_surfaces.py``): ``ela approvals``, the Command Center, the
    companion."""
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
