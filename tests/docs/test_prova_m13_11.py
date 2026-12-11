"""The proof by hand of M13.11 (``docs/GETTING_STARTED.md`` §37) and its script, kept together.

``scripts/prova_m13_11.py`` reads §37 with the reader of M6.3c; here the same reader reads it. The
proof is on two machines, and the PC is Tommaso's hand: no step is walked against a node here. What
is held: the steps and their kinds; the plans the steps give, which exist; the readings of the
script — the battery, the node that declares the browser, the live policies, the outcome of a stop —
with their negative cases; and that **nothing of the PC is run from the Mac**.
"""

from __future__ import annotations

import importlib.util
import io
import re
import sys
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prova_m13_11.py"
PLAN = re.compile(r"--file (docs/examples/[\w.-]+\.json)")


@cache
def script() -> ModuleType:
    sys.path.insert(0, str(SCRIPT.parent))
    try:
        spec = importlib.util.spec_from_file_location("prova_m13_11", SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(SCRIPT.parent))


def todo() -> dict[int, list[Any]]:
    module = script()
    found: dict[int, list[Any]] = module.base.steps(
        module.base.blocks(module.GUIDE.read_text(encoding="utf-8"), module.HEADING)
    )
    return found


def test_section_37_has_thirteen_steps_with_the_kinds_of_the_script() -> None:
    """Ten until 2026-12-11; the three of S4 since (327.2)."""
    steps = todo()

    assert list(steps) == list(range(1, 14))
    kinds = {block.kind for blocks in steps.values() for block in blocks}
    assert kinds == set(script().KINDS)


def test_the_312_comes_before_the_pull_of_the_pc() -> None:
    """Answer 312: the count of ``ELA_NODE_NAME`` on the PC, before ``git fetch``."""
    lines = [line for block in todo()[1] if block.kind == "pc" for line in block.lines]

    assert "ELA_NODE_NAME" in lines[0]
    assert lines.index("git fetch origin") > 0
    assert lines.index("git checkout --detach origin/m13.11-il-browser-sul-pc") > lines.index(
        "git fetch origin"
    )


def test_every_command_of_the_pc_is_shown_and_none_is_run_from_the_mac(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = script()

    def never(line: str, limit: float | None = None) -> Any:
        raise AssertionError(f"the Mac ran a line of the PC: {line}")

    monkeypatch.setattr(module.base, "run", never)
    report = module.base.Report(io.StringIO())
    asked: list[str] = []
    proof = module.Proof(report, asked.append)
    block = next(block for block in todo()[1] if block.kind == "pc")

    module.on_the_pc(1, block, proof)

    assert any("PS> " in line and "ELA_NODE_NAME" in line for line in report.lines)
    assert len(asked) == 1


def test_the_plans_the_steps_give_exist() -> None:
    commands = [
        line
        for blocks in todo().values()
        for block in blocks
        if block.kind == "comando"
        for line in block.lines
    ]
    plans = {found.group(1) for line in commands if (found := PLAN.search(line)) is not None}

    assert plans
    assert all((ROOT / plan).is_file() for plan in plans), plans


def test_a_step_that_must_go_to_the_pc_is_created_trusted() -> None:
    """The SPEC of the proof: `--privacy TRUSTED` where a step must be able to go to the PC."""
    for number in (2, 4, 5, 7, 8, 10, 11, 12, 13):
        creates = [
            line
            for block in todo()[number]
            if block.kind == "comando"
            for line in block.lines
            if " task create " in line
        ]
        assert creates and all("--privacy TRUSTED" in line for line in creates), number
    nine = [line for block in todo()[9] for line in block.lines if " task create " in line]
    assert nine and "--privacy" not in nine[0], "the step on the Mac stays on the Mac"


@pytest.mark.parametrize(
    ("unplugged", "percent", "said"),
    [(True, 80, "passed"), (False, 80, "skipped"), (True, 49, "skipped"), (True, None, "skipped")],
    ids=["on-battery", "on-the-wall", "low", "unread"],
)
def test_the_battery_wants_the_mac_unplugged_and_at_least_half(
    unplugged: bool, percent: int | None, said: str
) -> None:
    module = script()
    report = module.base.Report(io.StringIO())
    proof = module.Proof(report, lambda _: "", battery=lambda: (unplugged, percent))

    if said == "passed":
        module.a_battery(2, proof)
        assert report.failures == 0 and any("PASSATO" in line for line in report.lines)
    else:
        with pytest.raises(module.base.Stop):
            module.a_battery(2, proof)
        assert any("SALTATO" in line for line in report.lines)


def test_the_battery_is_read_from_pmset() -> None:
    printed = (
        "Now drawing from 'Battery Power'\n"
        " -InternalBattery-0 (id=1)\t73%; discharging; 4:10 remaining present: true\n"
    )

    assert script().battery_percent(printed) == 73
    assert script().battery_percent("Now drawing from 'AC Power'\n") is None


def test_a_node_that_declares_the_browser_is_seen_and_the_mac_is_not_one() -> None:
    module = script()

    assert module.a_node_with_the_browser(
        [
            {"name": "local", "available_tools": []},
            {"name": "pc", "available_tools": ["browser-read"]},
        ]
    )
    assert not module.a_node_with_the_browser(
        [
            {"name": "local", "available_tools": ["browser-read"]},
            {"name": "pc", "available_tools": []},
        ]
    )


def test_a_live_policy_of_the_browser_is_seen_and_another_is_not() -> None:
    module = script()

    assert module.live_browser_policies(
        {"policies": [{"short": "ab12cd34", "capability": "browser.act"}]}
    ) == ["ab12cd34"]
    assert (
        module.live_browser_policies({"policies": [{"short": "ef56ab78", "capability": "fs.read"}]})
        == []
    )


@pytest.mark.parametrize(
    ("outcome", "said"),
    [
        (
            {
                "status": "CANCELLED",
                "error": {"code": "execution.stopped"},
                "metadata": {"point": "not_reached"},
            },
            True,
        ),
        ({"status": "CANCELLED", "error": {"code": "execution.stopped"}, "metadata": {}}, False),
        ({"status": "SUCCEEDED", "error": None, "metadata": {}}, False),
        (None, False),
    ],
    ids=["stopped-before-the-point", "point-unsaid", "acted", "nothing"],
)
def test_a_stop_without_an_effect_is_read_from_the_outcome(
    outcome: dict[str, Any] | None, said: bool
) -> None:
    assert script().stopped_without_acting(outcome) is said


def test_the_outcome_is_not_the_record_of_the_claim() -> None:
    module = script()
    started = {"status": "STARTED"}
    cancelled = {"status": "CANCELLED"}

    assert module.claimed([started]) and not module.claimed([cancelled])
    assert module.outcome_of([started, cancelled]) == cancelled
    assert module.outcome_of([started]) is None


# ----------------------------------------------------------------------------------------
# S4 (ADR 0082) and the 324 (b)
# ----------------------------------------------------------------------------------------


class Answers:
    """The API of ELA as the script reads it: one answer per path."""

    def __init__(self, **by_path: Any) -> None:
        self.by_path = by_path

    def get(self, path: str) -> Any:
        return self.by_path[path]


TASK = "4d3f6e1a-0000-4b00-8a00-000000000001"


@pytest.mark.parametrize(
    ("page", "said"),
    [
        ({"machine": "pc (0b9d2f6e)", "until": "2026-12-11T10:00:00Z", "in_use": False}, True),
        ({"machine": None, "until": None, "in_use": False}, False),
        ({"machine": "pc (0b9d2f6e)", "until": None, "in_use": True}, False),
        (None, False),
    ],
    ids=["held-on-the-pc", "held-on-the-core", "in-use", "none"],
)
def test_a_page_held_on_a_node_is_read_from_the_task(page: Any, said: bool) -> None:
    module = script()
    report = module.base.Report(io.StringIO())
    proof = module.Proof(report, lambda _: "")
    turn = module.Turn(task_id=TASK)
    api = Answers(**{f"/tasks/{TASK}": {"page": page}})

    if said:
        module.a_page(11, turn, proof, api)
        assert report.failures == 0 and any("pc (0b9d2f6e)" in line for line in report.lines)
    else:
        with pytest.raises(module.base.Stop):
            module.a_page(11, turn, proof, api)
        assert report.failures == 1


@pytest.mark.parametrize(
    ("results", "failures"),
    [
        ([{"status": "STARTED"}, {"status": "SUCCEEDED", "output": {"text": "x"}}], 0),
        (
            [{"status": "SUCCEEDED", "output": {"killed": {"os_update_handler.exe": 1}}}],
            1,
        ),
        ([{"status": "STARTED"}], 1),
    ],
    ids=["nothing-killed", "a-kill", "no-outcome"],
)
def test_what_the_closing_on_the_pc_killed_is_read_from_the_outcome(
    results: list[dict[str, Any]], failures: int
) -> None:
    """The 324 (b): on the PC a healthy closing kills nothing (E2, E7); a kill is said by name."""
    module = script()
    report = module.base.Report(io.StringIO())
    proof = module.Proof(report, lambda _: "")
    turn = module.Turn(task_id=TASK)

    module.the_killed(2, turn, proof, Answers(**{f"/tasks/{TASK}/results": results}))

    assert report.failures == failures
    if failures and "killed" in str(results):
        assert any("os_update_handler.exe" in line for line in report.lines)


def test_the_plan_of_s4_is_one_the_catalogue_takes_and_its_second_step_continues() -> None:
    """``docs/examples/a-page-held-on-the-pc.json``: every step valid for its capability, the
    first leaving its page — the step right after it continues —, and the second opening none."""
    import json

    from ela.permissions import production_catalogue, validate_arguments

    plan = json.loads((ROOT / "docs/examples/a-page-held-on-the-pc.json").read_text("utf-8"))
    from ela.domain import CapabilityId

    catalogue = production_catalogue(sites=("httpbin.org",))
    first, second = plan["steps"]

    for one in plan["steps"]:
        (capability,) = one["required_capabilities"]
        validate_arguments(catalogue.get(CapabilityId(capability)), one["arguments"])
    assert "continues" not in first["arguments"] and "path" in first["arguments"]
    assert second["arguments"]["continues"] is True and "path" not in second["arguments"]
    assert second["dependencies"] == [first["id"]]
