"""A guided session weighed on what its calls carry, through the API (M14.1d, ADR 0091).

The whole road, with a fake session that writes to the gateway what Claude Code 2.1.358 writes: a
session of two cents is reserved and runs, where until M14.1d fifty-two were needed; the question
says what it can cost **in all**; and the day a call passes its counted limit the session, and then
every other call of ELA's, goes back to the window — and ``ela spend`` and the refusal say why.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from ela.domain import ExecutionStatus
from ela.ports import GUIDED_CAP_BELOW_ONE_CALL, GUIDED_COST, INPUT_MINUS_WEIGHED_MAX
from ela.providers.anthropic.counting import longest_bytes
from ela.providers.anthropic.models import HAIKU_5_5
from tests.api.guided import (
    Guided,
    Script,
    approve,
    approved_and_run,
    call,
    events,
    guided,
    known_body,
    known_call,
    planned,
    question,
    run,
)
from tests.api.test_guided_limits import outcome_of, tid

CHEAP = "0.02"
PAGE = "ﷺ" * 800
"""A page of one character that takes three bytes, and thirty-three in its longest form."""


async def spend(g: Guided) -> dict[str, Any]:
    body: dict[str, Any] = (await g.client.get("/spend")).json()
    return body


async def test_a_session_of_two_cents_is_reserved_asked_and_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    script = Script([known_call(), known_call()])
    async with guided(monkeypatch, tmp_path, script) as g:
        task = await planned(g, max_cost_usd=CHEAP)
        assert (await run(g, task))["outcome"] == "waiting_approval"
        asked = await question(g, task)
        await approve(g, task)
        ended = await run(g, task)
        outcome = await outcome_of(g, task)

    assert asked["worst_case"] == (
        f"{CHEAP} USD for the whole session, {HAIKU_5_5}, up to 8192 tokens out per call; a call "
        "leaves only if the most it can cost fits in what is left"
    )
    assert ended["outcome"] == "completed", ended
    assert [status for status, _ in script.answered] == [200, 200]
    assert outcome.output["calls"] == 2


async def test_the_reservation_of_a_session_still_holds_the_window_of_one_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with guided(monkeypatch, tmp_path, Script([known_call()])) as g:
        task = await planned(g, max_cost_usd=CHEAP)
        await approved_and_run(g, task)
        plan = await g.ela.repository.plan(tid(task))
        started = (await g.ela.results.for_step(tid(task), plan.steps[0].id))[0]

    assert started.status is ExecutionStatus.STARTED and started.worst_case is not None
    assert started.worst_case.per_call
    assert started.worst_case.input_tokens == 1_000_000 - 8_192


async def test_a_page_whose_text_grows_sets_off_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Criterion 2: more tokens than bytes is not more than the limit — the limit is on the
    longest form of the text, and ``input_minus_bytes_max`` would have cried wolf."""
    asked = [{"role": "user", "content": PAGE}]
    script = Script([known_call(messages=asked)])
    async with guided(monkeypatch, tmp_path, script) as g:
        task = await planned(g, max_cost_usd="0.05")
        g.anthropic.answer = events(input_tokens=longest_bytes({"messages": asked}))
        await approved_and_run(g, task)
        outcome, month = await outcome_of(g, task), await spend(g)

    assert outcome.output["input_minus_bytes_max"] > 0, "over the bytes that arrived"
    assert outcome.output[INPUT_MINUS_WEIGHED_MAX] < 0, "and under the limit"
    assert month["overrun"] is None


async def test_a_call_over_its_limit_brings_the_session_and_then_ela_back_to_the_window(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Criterion 2 inside a session: the next call of the same one is weighed on the window — and
    does not fit in five cents —; the row carries by how much; the month says it; the next session
    is refused before its question, and the refusal says why."""
    script = Script([known_call(), known_call()])
    async with guided(monkeypatch, tmp_path, script) as g:
        g.anthropic.answer = events(input_tokens=60_000)
        task = await planned(g, max_cost_usd="0.05")
        await approved_and_run(g, task)
        outcome = await outcome_of(g, task)
        month = await spend(g)
        after = await planned(g, max_cost_usd="0.05")
        refused = await run(g, after)
    async with guided(monkeypatch, tmp_path, Script([])) as g:
        again = await spend(g)

    weighed = longest_bytes(known_body(script.plans[0])) + 1024
    assert outcome.error is not None and outcome.error.code == GUIDED_COST
    assert outcome.output["calls"] == 1, "the second one never left"
    assert outcome.output[INPUT_MINUS_WEIGHED_MAX] == 60_000 - weighed
    assert month["overrun"] == {
        "at": outcome.created_at.isoformat().replace("+00:00", "Z"),
        "model": HAIKU_5_5,
        "tokens": 60_000 - weighed,
    }
    assert again["overrun"] == month["overrun"], "after a restart, the same"
    assert refused["outcome"] == "failed"
    assert GUIDED_CAP_BELOW_ONE_CALL in refused["reason"]
    assert "0.05 USD is below the worst case of one call, 0.516384 USD" in refused["reason"]
    assert f"a call to {HAIKU_5_5} took {60_000 - weighed} input tokens more" in refused["reason"]


async def test_a_form_ela_does_not_know_is_weighed_on_the_window(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A binary that writes something new does not pass for less than it can cost."""
    script = Script([call()])
    async with guided(monkeypatch, tmp_path, script) as g:
        task = await planned(g, max_cost_usd="0.05")
        await approved_and_run(g, task)
        outcome = await outcome_of(g, task)

    assert outcome.error is not None and outcome.error.code == GUIDED_COST
    assert outcome.output["calls"] == 0


async def test_what_a_session_wrote_weighs_on_its_next_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    script = Script([known_call(), known_call()])
    async with guided(monkeypatch, tmp_path, script) as g:
        g.anthropic.answer = events(input_tokens=1_000, output_tokens=5_000)
        task = await planned(g, max_cost_usd="0.05")
        await approved_and_run(g, task)
        outcome = await outcome_of(g, task)

    weighed = longest_bytes(known_body(script.plans[0])) + 1024
    assert outcome.output["calls"] == 2
    assert outcome.output[INPUT_MINUS_WEIGHED_MAX] == 1_000 - weighed, (
        "the first: the second had more"
    )
