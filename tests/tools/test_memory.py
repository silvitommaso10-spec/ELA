"""The tools of the memory, asked for what nobody should ask them (M15.4, ADR 0088 §6).

What they do when they are asked well is in ``tests/executive/test_learning_is_a_task.py`` and
``test_a_new_one_takes_the_place.py``, with a memory on its folder.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from ela.domain import CapabilityId, ErrorMetadata
from ela.memory import Learning, MemoryRoom
from ela.memory.book import MOST_NEAR
from ela.permissions import memory_supersede
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeModelProvider, FakeStop
from ela.tools.base import ARGUMENTS_INVALID
from ela.tools.memory import MEMORY_LEARN, MEMORY_SUPERSEDE, LearnTool, SupersedeTool
from tests.permissions.catalogue_calls import CALLS
from tests.routing.support import routing_for
from tests.tools.support import allowed

TOOLS = {MEMORY_LEARN: LearnTool, MEMORY_SUPERSEDE: SupersedeTool}
OLDER = cast(dict[str, Any], CALLS[MEMORY_SUPERSEDE])["older"][0]


@pytest.mark.parametrize(
    ("capability", "wrong"),
    [
        (MEMORY_LEARN, {"text": 3}),
        (MEMORY_LEARN, {"day": None}),
        (MEMORY_LEARN, {"source": ["a"]}),
        (MEMORY_LEARN, {"day": "2027-02-30"}),
        (MEMORY_LEARN, {"day": "ieri"}),
        (MEMORY_SUPERSEDE, {"phrase": 3}),
        (MEMORY_SUPERSEDE, {"day": "ieri"}),
        (MEMORY_SUPERSEDE, {"older": [{"phrase": "Vive a Torino."}]}),
        (MEMORY_SUPERSEDE, {"older": ["Vive a Torino."]}),
        (MEMORY_SUPERSEDE, {"older": [OLDER | {"day": "2027-02-30"}]}),
    ],
    ids=str,
)
async def test_arguments_that_are_not_what_it_takes_go_nowhere(
    capability: CapabilityId, wrong: dict[str, Any]
) -> None:
    """The Guardian's schema is before it, and a day of the calendar is not in a schema."""
    provider = FakeModelProvider(FakeClock(), FakeIdGenerator())
    router, providers = routing_for(provider)
    door = Learning(cast(MemoryRoom, None))
    tool = TOOLS[capability](door, router, providers, FakeClock(), FakeIdGenerator())
    given = {**CALLS[capability], **wrong}

    result = await tool.execute(allowed(capability), given, FakeStop())
    worst = await tool.worst_case(given)

    assert result.error is not None and result.error.code == ARGUMENTS_INVALID
    assert isinstance(worst, ErrorMetadata) and worst.code == ARGUMENTS_INVALID
    assert provider.requests == ()


def test_the_guardian_lets_through_as_many_as_the_memory_puts_beside_one() -> None:
    older = cast(dict[str, Any], memory_supersede().input_schema["properties"])["older"]
    assert (older["minItems"], older["maxItems"]) == (1, MOST_NEAR)
