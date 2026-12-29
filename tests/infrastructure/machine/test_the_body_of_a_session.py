"""What the real binary writes to the gateway, against what ELA counts of it (M14.1d, ADR 0091).

Criterion 3, with the Claude Code of the lock on a fake model on loopback — nothing is spent and
nothing leaves the machine. Two things only the binary can say: every body it writes is a form ELA
knows, the thought sent back included — a form it does not know is weighed on the window, and a
session of a few cents would stop at its first call —; and none is ever shorter than the least ELA
works out before the launch, or «no call could go out» would be false.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from ela.providers.anthropic.counting import counted_input, longest_bytes

from ela.domain import ProviderRequest
from ela.ports import WorstCases
from ela.providers.anthropic.models import HAIKU_5_5, MODELS
from ela.providers.anthropic.payload import build_payload
from ela.tools.guided import EMPTY_SESSION, SESSION_AS_YOU, SessionKind
from tests import machines
from tests.api.guided import CLAUDE_CODE_BETAS
from tests.infrastructure.machine.test_agent_session import a_dry_session
from tests.tools.guided import ARGUMENTS, guided_world

SITE, LOOKS, OUTPUT = "example.com", 5, 8_192
GOALS = (
    "Leggi example.com e dimmi il titolo.",
    "a",
    "  spazi intorno  \n\n",
    '«virgolette» "dritte"\ne ﷺ 🙂 é',
    "#nota",
    "!ls",
)


async def least(kind: SessionKind, goal: str) -> dict[str, Any]:
    """The body the tool weighs before the launch: the request it hands its provider, as the
    provider would write it."""
    world = guided_world(kind=kind, reserved=None)
    asked: list[ProviderRequest] = []
    answer: Callable[[ProviderRequest], Any] = world.provider.worst_case

    async def seen(request: ProviderRequest) -> Any:
        asked.append(request)
        return await answer(request)

    world.provider.worst_case = seen  # type: ignore[method-assign]
    found = await world.tool.worst_case(
        {**ARGUMENTS, "goal": goal, "sites": [SITE], "looks": LOOKS, "max_cost_usd": "0.05"}
    )
    assert isinstance(found, WorstCases)
    return build_payload(asked[0], MODELS[HAIKU_5_5], OUTPUT)


@machines.needs(machines.CLAUDE_CODE)
@pytest.mark.parametrize("goal", GOALS, ids=range(len(GOALS)))
async def test_every_body_of_a_session_is_known_and_never_shorter_than_the_least(
    tmp_path: Path, goal: str
) -> None:
    await _known_and_longer(tmp_path, EMPTY_SESSION, goal)


@machines.needs(machines.CLAUDE_CODE)
async def test_and_so_are_the_bodies_of_a_session_with_the_profile(tmp_path: Path) -> None:
    await _known_and_longer(tmp_path, SESSION_AS_YOU, GOALS[0])


async def _known_and_longer(tmp_path: Path, kind: SessionKind, goal: str) -> None:
    end, _, _, calls, _ = await a_dry_session(
        tmp_path,
        tools=kind.tools,
        goal=goal,
        instructions=kind.instructions.format(sites=SITE, looks=LOOKS),
        max_tokens=OUTPUT,
    )
    lowest = await least(kind, goal)

    assert end.subtype == "success", end
    assert len(calls) == 2, "the page, and the answer"
    bodies = [json.loads(one["raw"]) for one in calls]
    thoughts = [b for m in bodies[1]["messages"] for b in m["content"] if _is_a_thought(b)]
    assert thoughts, "the second call sends the thought of the first back"
    for one, body in zip(calls, bodies, strict=True):
        assert set(one["beta"].split(",")) == set(CLAUDE_CODE_BETAS.split(","))
        counted = counted_input(body, received=len(one["raw"]), beta=one["beta"], spoken=0)
        assert counted == max(len(one["raw"]), longest_bytes(body)) + 1024
        assert len(one["raw"]) > longest_bytes(lowest), "no call is shorter than the least"
    assert max(Decimal(len(one["raw"])) for one in calls) < 100_000, "and it is the first tier"


def _is_a_thought(block: object) -> bool:
    return isinstance(block, dict) and block.get("type") == "thinking"
