"""The boundary of a read on a node arrives in its order (M13.11, ADR 0075 §5; answer 273).

The node does not read ``ELA_BROWSER_SITES``: the order of ``browser.read`` carries the declared
host names, the node revalidates each with the Core's grammar of a host name, and hands them to the
tool **per call**, beside the stop. An order of a read that comes without them — or with a name that
is not one — is not run: nothing is opened. Every other order carries none, and its tool is handed
none.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from ela.composition.node import NodeWorld
from ela.domain import CapabilityId, ExecutionStatus
from ela.node import envelope_of
from ela.node.runner import sites_of
from ela.permissions import BROWSER_ACT, BROWSER_READ
from ela.ports import NO_SITES
from ela.testing.fakes import FakeTool
from ela.tools import ToolRegistry
from tests.node.support import order, world
from tests.tools.support import allowed

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
SOON = NOW + timedelta(seconds=120)


def browsing(tmp_path: Path, capability: CapabilityId) -> tuple[NodeWorld, FakeTool]:
    built = world(tmp_path)
    tool = FakeTool(capability, built.clock, built.ids, output={"text": "una pagina"})
    return replace(built, tools=ToolRegistry((tool,))), tool


def an_order(capability: CapabilityId, sites: Any = None) -> dict[str, Any]:
    given = order(
        capability=str(capability),
        expires_at=SOON,
        decision=allowed(capability).model_dump(mode="json"),
        arguments={"site": "a.it", "path": "/"},
    )
    if sites is not None:
        given["sites"] = sites
    return given


async def test_a_read_is_handed_the_sites_its_order_carried(tmp_path: Path) -> None:
    built, tool = browsing(tmp_path, BROWSER_READ)

    envelope = await envelope_of(built, an_order(BROWSER_READ, ["a.it", "b.it"]))

    assert envelope["status"] == ExecutionStatus.SUCCEEDED.value
    assert tool.sites == (("a.it", "b.it"),)


@pytest.mark.parametrize(
    "sites",
    [None, [], ["https://a.it"], ["a.it/percorso"], ["a.it", 3], "a.it"],
    ids=["absent", "empty", "an-origin", "a-path", "not-a-name", "not-a-list"],
)
async def test_a_read_whose_order_has_no_boundary_is_not_run(tmp_path: Path, sites: Any) -> None:
    built, tool = browsing(tmp_path, BROWSER_READ)

    envelope = await envelope_of(built, an_order(BROWSER_READ, sites))

    assert tool.calls == ()
    assert envelope["form"] == "result"
    assert envelope["status"] == ExecutionStatus.FAILED.value
    assert envelope["error"]["code"] == NO_SITES
    assert envelope["output"] == {}


async def test_an_act_carries_no_sites_and_is_handed_none(tmp_path: Path) -> None:
    """``browser.act``'s boundary is the one site of its question (ADR 0052 §6): its order carries
    no key, and a key that came anyway is not read."""
    built, tool = browsing(tmp_path, BROWSER_ACT)

    envelope = await envelope_of(built, an_order(BROWSER_ACT, ["a.it", "b.it"]))

    assert envelope["status"] == ExecutionStatus.SUCCEEDED.value
    assert tool.sites == (None,)


def test_the_sites_are_revalidated_with_the_core_s_grammar() -> None:
    assert sites_of({"sites": ["a.it", "www.b.example"]}) == ("a.it", "www.b.example")
    assert sites_of({"sites": ("a.it",)}) == ("a.it",)
    assert sites_of({"sites": ["a..it"]}) is None
    assert sites_of({}) is None


async def test_what_the_verifier_s_look_killed_is_carried_after_the_verdict(tmp_path: Path) -> None:
    """M13.11, ADR 0075 §7: on a node the verifier's look comes after ``execute``; what its closing
    killed is written under the step's opening, and the envelope reads it after the verdict,
    beside what the tool's own closings killed."""
    from ela.composition.node import NodeBrowser
    from ela.ports import KILLED
    from ela.testing.fakes import FakeBrowser

    built, _ = browsing(tmp_path, BROWSER_ACT)
    tool = FakeTool(
        BROWSER_ACT, built.clock, built.ids, output={"status": 200, KILLED: {"chrome.exe": 1}}
    )
    browser = FakeBrowser()
    built = replace(
        built,
        tools=ToolRegistry((tool,)),
        browser=NodeBrowser("found", browser),  # type: ignore[arg-type]
    )
    given = an_order(BROWSER_ACT)
    step = given["decision"]["step_id"]
    browser.kills[str(step)] = ("chrome.exe", "node")

    envelope = await envelope_of(built, given)

    assert envelope["output"][KILLED] == {"chrome.exe": 2, "node": 1}
    assert browser.kills == {}


async def test_a_step_whose_look_killed_nothing_carries_only_its_own(tmp_path: Path) -> None:
    from ela.composition.node import NodeBrowser
    from ela.testing.fakes import FakeBrowser

    built, _ = browsing(tmp_path, BROWSER_ACT)
    built = replace(built, browser=NodeBrowser("found", FakeBrowser()))  # type: ignore[arg-type]

    envelope = await envelope_of(built, an_order(BROWSER_ACT))

    assert "killed" not in envelope["output"]
