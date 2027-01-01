"""The tools of the memory, asked for what nobody should ask them (M15.4, ADR 0088 §6).

What they do when they are asked well is in ``tests/executive/test_learning_is_a_task.py``, with a
memory on its folder.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from ela.domain import ErrorMetadata
from ela.memory import Learning, MemoryRoom
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeModelProvider, FakeStop
from ela.tools.base import ARGUMENTS_INVALID
from ela.tools.memory import MEMORY_LEARN, LearnTool
from tests.routing.support import routing_for
from tests.tools.support import allowed

GOOD = {"source": "a", "text": "Non sopporto il coriandolo.", "day": "2027-01-01"}


@pytest.mark.parametrize(
    "wrong",
    [
        {"text": 3},
        {"day": None},
        {"source": ["a"]},
        {"day": "2027-02-30"},
        {"day": "ieri"},
    ],
    ids=str,
)
async def test_arguments_that_are_not_what_was_said_go_nowhere(wrong: dict[str, Any]) -> None:
    """The Guardian's schema is before it, and a day of the calendar is not in a schema."""
    provider = FakeModelProvider(FakeClock(), FakeIdGenerator())
    router, providers = routing_for(provider)
    door = Learning(cast(MemoryRoom, None))
    tool = LearnTool(door, router, providers, FakeClock(), FakeIdGenerator())

    result = await tool.execute(allowed(MEMORY_LEARN), GOOD | wrong, FakeStop())
    worst = await tool.worst_case(GOOD | wrong)

    assert result.error is not None and result.error.code == ARGUMENTS_INVALID
    assert isinstance(worst, ErrorMetadata) and worst.code == ARGUMENTS_INVALID
    assert provider.requests == ()
