"""``ela spend``: the month's ledger on the terminal, the gate's own numbers (M14.1, decision I).

One request to ``GET /spend`` and nothing computed here: the amounts are printed as the API writes
them, exact. Without a cap the row says what that means and the line that changes it, and the
command still exits ``0`` — a missing cap is a configuration, not an error of the command.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from ela.cli.errors import OK
from ela.cli.output import EMPTY
from ela.cli.spend import NO_CAP
from ela.domain import (
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    ProviderUsage,
    WorstCase,
)
from ela.executive.spending import CAP_VARIABLE, Overrun, month_of
from ela.ports import STARTED_ID
from ela.tools.model import MODEL_COMPLETE
from tests.api.reasons import World, opened
from tests.cli.support import plain


def rows(output: str) -> dict[str, str]:
    """The ``name  value`` block as a mapping: names are one word, values the rest."""
    found: dict[str, str] = {}
    for line in plain(output).splitlines():
        name, _, value = line.partition(" ")
        found[name] = value.strip()
    return found


async def in_flight(w: World, amount: str) -> ExecutionResult:
    """A call weighed on the whole window of its model, and not closed."""
    started = ExecutionResult(
        id=ExecutionId(w.ela.ids.new_uuid()),
        created_at=w.ela.clock.now(),
        capability_id=MODEL_COMPLETE,
        status=ExecutionStatus.STARTED,
        worst_case=WorstCase(
            amount=Decimal(amount),
            currency="USD",
            model="claude-sonnet-5-6",
            input_tokens=995904,
            output_tokens=4096,
        ),
    )
    await w.ela.results.add(started)
    return started


async def test_with_a_cap_it_prints_the_month_the_cap_and_what_is_left(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with opened(monkeypatch, tmp_path, **{CAP_VARIABLE: "30"}) as w:
        await in_flight(w, "2.032768")
        answered = await w.cli("spend")
        month = month_of(w.ela.clock.now())

    assert answered.exit_code == OK, answered.stdout
    printed = rows(answered.stdout)
    assert list(printed) == ["month", "cap", "spent", "reserved", "left"]
    assert printed["month"].startswith(f"{month.label} (UTC), resets ")
    assert printed["cap"] == f"30 USD ({CAP_VARIABLE})"
    assert printed["spent"] == "0 USD"
    assert printed["reserved"] == "2.032768 USD (1 open, 0 without a known cost)"
    assert printed["left"] == "27.967232 USD"


async def test_without_a_cap_it_says_nothing_goes_out_names_the_line_and_exits_0(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with opened(monkeypatch, tmp_path) as w:
        answered = await w.cli("spend")

    assert answered.exit_code == OK
    printed = rows(answered.stdout)
    assert printed["cap"] == NO_CAP.format(setting=CAP_VARIABLE, currency="USD")
    assert printed["left"] == EMPTY, "no cap is not an amount left"


async def test_it_says_that_every_call_is_weighed_on_the_window_and_why(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M14.1d (ADR 0091): one row more, and only then."""
    async with opened(monkeypatch, tmp_path, **{CAP_VARIABLE: "30"}) as w:
        at = w.ela.clock.now()
        found = Overrun(at=at, model="claude-sonnet-5-6", tokens=12)
        monkeypatch.setattr(type(w.ela.spending), "overrun", property(lambda gate: found))
        answered = await w.cli("spend")

    assert answered.exit_code == OK, answered.stdout
    printed = rows(answered.stdout)
    assert list(printed) == ["month", "cap", "spent", "reserved", "left", "window"]
    said = at.isoformat().replace("+00:00", "Z")
    assert " ".join(plain(answered.stdout).split()).endswith(
        f"window every call, since {said}: one to claude-sonnet-5-6 took 12 input tokens more "
        "than it was weighed at"
    )


async def test_a_call_over_the_window_it_was_weighed_on_is_not_said_to_have_been_counted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M14.1e, and from the rows: a call nobody counted may be billed for more than the window left
    its input, because the provider takes a ``max_tokens`` beyond it (M14.1)."""
    async with opened(monkeypatch, tmp_path, **{CAP_VARIABLE: "30"}) as w:
        started = await in_flight(w, "2.032768")
        billed = ProviderUsage(
            input_tokens=995904 + 12, output_tokens=5, cost=Decimal("1.99"), currency="USD"
        )
        await w.ela.results.add(
            ExecutionResult(
                id=ExecutionId(w.ela.ids.new_uuid()),
                created_at=w.ela.clock.now(),
                capability_id=MODEL_COMPLETE,
                status=ExecutionStatus.SUCCEEDED,
                usage=billed,
                metadata={STARTED_ID: str(started.id)},
            )
        )
    async with opened(monkeypatch, tmp_path, **{CAP_VARIABLE: "30"}) as again:
        answered = await again.cli("spend")

    assert answered.exit_code == OK, answered.stdout
    row = " ".join(plain(answered.stdout).split()).partition(" window ")[2]
    assert row.endswith("took 12 input tokens more than it was weighed at")
    assert "counted" not in row


async def test_json_is_the_apis_answer_as_it_is(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with opened(monkeypatch, tmp_path, **{CAP_VARIABLE: "30"}) as w:
        answered = await w.cli("spend", "--json")
        served = (await w.client.get("/spend")).json()

    assert json.loads(answered.stdout) == served
