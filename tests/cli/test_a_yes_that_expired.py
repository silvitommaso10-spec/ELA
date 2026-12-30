"""From ``ela task approve`` to the row ``why I ask`` (M4.3b, ADR 0090).

The whole road of the command line: a step asks, the yes is given and the task goes back to the
queue, the hour passes, ``ela task run`` finds the yes expired and the question comes back — and
says why. The first question of a capability no policy covers has no such row, as before.
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from ela.domain import TaskState
from ela.testing.fakes import FakeClock
from tests.api.support import note_plan
from tests.cli.support import Cli, plain
from tests.cli.test_tasks import created, written

ROW = "why I ask"
EXPIRED = (
    "you said yes to this step, and that yes has expired: it lasted 60 minutes from your answer"
)


async def the_question(cli: Cli) -> dict[str, Any]:
    (found,) = json.loads((await cli("approvals", "--json")).stdout)
    return dict(found)


async def shown(cli: Cli) -> str:
    """``ela approvals`` with its spaces made one: the row wraps at the width of the terminal."""
    return " ".join(plain((await cli("approvals")).stdout).split())


async def test_the_question_that_came_back_has_the_row_why_i_ask(
    clocked_cli: tuple[Cli, FakeClock], tmp_path: Path
) -> None:
    cli, clock = clocked_cli
    task = await created(cli, "un sì che scade")
    await cli("task", "plan", task, "--file", written(tmp_path, note_plan()))
    assert TaskState.WAITING_APPROVAL.value.lower() in (await cli("task", "run", task)).stdout
    first = await the_question(cli)
    assert ROW not in await shown(cli), "the first question is today's"

    said = await cli("task", "approve", task, "--approval", first["id"])
    assert said.exit_code == 0 and TaskState.QUEUED.value in said.stdout
    clock.advance(timedelta(hours=1))
    ran = await cli("task", "run", task)

    assert ran.exit_code == 0 and TaskState.WAITING_APPROVAL.value.lower() in ran.stdout
    again = await the_question(cli)
    assert again["id"] != first["id"]
    now = await shown(cli)
    assert f"{ROW} {EXPIRED}" in now
    assert "policy" not in now, "no policy covers this step, and the row must not say one could"
