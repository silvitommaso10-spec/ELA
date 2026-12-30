"""The yes carries the model its question named, across a restart of ELA (M4.3b, ADR 0090; it makes
ADR 0060 §1 true: «il modello della domanda è quello dell'esecuzione»).

One ELA asks for a guided session and names its model. ELA restarts on the same database with
another route for ``browsing``, and the yes is given then. Until M4.3b the tool compared the
router's model with **the reservation's**, and the two come out of the same router in the same
``run``: they were always equal, and the session started with a model nobody had said yes to. Now
the name travels with the yes, in the row of the approval, and the session does not start.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

from ela.domain import ExecutionStatus, TaskId
from ela.providers.anthropic.models import HAIKU_5_5, SONNET_5_6
from tests.api.guided import Guided, Script, approve, guided, planned, question, run

ANOTHER_ROUTE = json.dumps({"browsing": {"providers": ["anthropic"], "profile": "balanced"}})
ENOUGH = "20"
"""A budget one call of either model fits in: the route changes, and nothing else refuses."""
ONLY_THE_CHEAPER = "0.05"
"""A budget the least call of Haiku 5.5 fits in and the one of Sonnet 5.6 does not: its output alone
costs 0.08192 (M14.1d, ADR 0091)."""


async def results(g: Guided, task: str) -> list[object]:
    plan = await g.ela.repository.plan(TaskId(UUID(task)))
    return list(await g.ela.results.for_step(TaskId(UUID(task)), plan.steps[0].id))


async def test_a_second_ela_with_another_route_launches_nothing_and_frees_the_month(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with guided(monkeypatch, tmp_path, Script([])) as first:
        task = await planned(first, max_cost_usd=ENOUGH)
        assert (await run(first, task))["outcome"] == "waiting_approval"
        assert (await question(first, task))["model"] == HAIKU_5_5

    script = Script([])
    async with guided(monkeypatch, tmp_path, script, ELA_MODEL_ROUTES=ANOTHER_ROUTE) as second:
        assert (await question(second, task))["model"] == HAIKU_5_5, "what the yes is given to"
        await approve(second, task)
        done = await run(second, task)
        rows = await results(second, task)
        _, held = await second.ela.spending.ledger(second.ela.clock.now())

    (reserved,) = [row for row in rows if row.status is ExecutionStatus.STARTED]  # type: ignore[attr-defined]
    # The comparison of before: the reservation of this very run, and the router of this very run.
    # Equal, though the question named another — that comparison let the session start.
    assert reserved.worst_case.model == SONNET_5_6  # type: ignore[attr-defined]
    assert done["outcome"] == "failed", done
    (refused,) = [row for row in rows if row.status is ExecutionStatus.FAILED]  # type: ignore[attr-defined]
    assert refused.error.code == "guided.route_changed"  # type: ignore[attr-defined]
    assert HAIKU_5_5 in refused.error.message and SONNET_5_6 in refused.error.message  # type: ignore[attr-defined]
    assert script.plans == [] and second.sessions.launched == []
    assert second.anthropic.received == []
    assert (held.spent, held.reserved, held.open) == (Decimal(0), Decimal(0), 0), "the cap is free"


async def test_a_second_ela_with_the_same_route_launches_the_model_the_question_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The other half: the name survives the restart, and a yes is not refused for nothing."""
    async with guided(monkeypatch, tmp_path, Script([])) as first:
        task = await planned(first, max_cost_usd=ENOUGH)
        await run(first, task)

    script = Script([])
    async with guided(monkeypatch, tmp_path, script) as second:
        await approve(second, task)
        await run(second, task)

    (plan,) = script.plans
    assert plan.model == HAIKU_5_5


async def test_a_model_that_does_not_fit_the_session_is_denied_before_the_names_are_compared(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ADR 0090 §3: one call of the model the router chooses now costs more than the whole session
    may — the reservation cannot be made, and the task is denied; no session starts either way."""
    async with guided(monkeypatch, tmp_path, Script([])) as first:
        task = await planned(first, max_cost_usd=ONLY_THE_CHEAPER)
        await run(first, task)

    async with guided(monkeypatch, tmp_path, Script([]), ELA_MODEL_ROUTES=ANOTHER_ROUTE) as second:
        await approve(second, task)
        done = await run(second, task)
        rows = await results(second, task)

    assert done["outcome"] == "denied", done
    assert "guided.cap_below_one_call" in done["reason"]
    assert rows == [] and second.sessions.launched == []
