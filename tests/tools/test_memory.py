"""The tools of the memory, asked for what nobody should ask them (M15.4, ADR 0088 §6).

What they do when they are asked well is in ``tests/executive/test_learning_is_a_task.py`` and
``test_a_new_one_takes_the_place.py``, with a memory on its folder.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
)
from ela.memory import Learning, MemoryRoom, Presence, Presences
from ela.memory.book import MOST_NEAR
from ela.permissions import memory_learn, memory_supersede
from ela.permissions.capabilities import validate_arguments
from ela.permissions.errors import InvalidArgumentsError
from ela.ports import UnresolvedError
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeModelProvider, FakeStop
from ela.tools.base import ARGUMENTS_INVALID
from ela.tools.memory import (
    MEMORY_AS_MEASURED,
    MEMORY_LEARN,
    MEMORY_NOT_AS_MEASURED,
    MEMORY_NOT_WRITTEN,
    MEMORY_SUPERSEDE,
    MEMORY_WRITTEN,
    LearnTool,
    LearnVerifier,
    MemoryReferences,
    MemoryVerifier,
    SupersedeTool,
    SupersedeVerifier,
)
from ela.tools.verify import VERIFICATION_ARGUMENTS_INVALID
from tests.permissions.catalogue_calls import CALLS
from tests.routing.support import routing_for
from tests.tools.support import allowed

TOOLS = {MEMORY_LEARN: LearnTool, MEMORY_SUPERSEDE: SupersedeTool}
SPECS = {MEMORY_LEARN: memory_learn(), MEMORY_SUPERSEDE: memory_supersede()}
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


async def test_of_another_capability_it_has_no_words() -> None:
    with pytest.raises(UnresolvedError) as refused:
        await MemoryReferences(cast(Learning, None)).resolve(CapabilityId("fs.read"), {"id": "a"})
    assert refused.value.code == ARGUMENTS_INVALID


class Says:
    """What there is of a memory, where its own id is what the memory would answer."""

    async def of(self, identifier: str) -> Presence:
        return Presence(identifier)


FALSE: dict[str, tuple[str, str]] = {
    "an id that is not so": (MEMORY_WRITTEN, MEMORY_NOT_WRITTEN),
    "no ids": (MEMORY_WRITTEN, VERIFICATION_ARGUMENTS_INVALID),
    "another profile": (MEMORY_AS_MEASURED, MEMORY_NOT_AS_MEASURED),
}


@pytest.mark.parametrize("what", FALSE)
@pytest.mark.parametrize(
    ("kind", "never"), [(LearnVerifier, Presence.NEVER), (SupersedeVerifier, Presence.THERE)]
)
async def test_what_is_not_so_is_said_by_the_condition_it_is_of(
    kind: type[LearnVerifier | SupersedeVerifier], never: Presence, what: str
) -> None:
    """Of the two conditions only one is not met: that one says so, with its code, and the other
    says nothing. Nobody tries again: what was written is written."""
    verifier: MemoryVerifier = kind(cast(Presences, Says()))
    so = [one.value for one in Presence if one is not never]
    true: dict[str, Any] = {kind.says: so, "profile": kind.profile}
    wrong = {
        "an id that is not so": {kind.says: [*so, never.value]},
        "no ids": {kind.says: None},
        "another profile": {"profile": "reasoning"},
    }[what]
    condition, code = FALSE[what]

    async def said(asked: tuple[str, ...], output: dict[str, Any]) -> list[tuple[object, ...]]:
        result = ExecutionResult(
            id=ExecutionId(FakeIdGenerator().new_uuid()),
            created_at=FakeClock().now(),
            capability_id=verifier.capability_id,
            status=ExecutionStatus.SUCCEEDED,
            output=output,
        )
        found = await verifier.verify(asked, {}, result)
        return [(one.details["condition"], one.code, one.retryable) for one in found]

    both = (MEMORY_WRITTEN, MEMORY_AS_MEASURED)
    for asked in (both, *((one,) for one in both)):
        assert await said(asked, true) == []
        expected = [(condition, code, False)] if condition in asked else []
        assert await said(asked, true | wrong) == expected


@pytest.mark.parametrize(
    ("capability", "wrong"),
    [
        (MEMORY_LEARN, {"text": ""}),
        (MEMORY_LEARN, {"who": "me"}),
        (MEMORY_SUPERSEDE, {"phrase": ""}),
        (MEMORY_SUPERSEDE, {"who": "me"}),
        (MEMORY_SUPERSEDE, {"older": [OLDER | {"phrase": ""}]}),
        (MEMORY_SUPERSEDE, {"older": [OLDER | {"who": "me"}]}),
    ],
    ids=str,
)
def test_the_guardian_stops_what_says_nothing_and_what_nobody_declared(
    capability: CapabilityId, wrong: dict[str, Any]
) -> None:
    """What the Guardian does not know of would reach the tool, and nobody would have decided on
    it."""
    with pytest.raises(InvalidArgumentsError):
        validate_arguments(SPECS[capability], {**CALLS[capability], **wrong})


@pytest.mark.parametrize(
    ("capability", "short"),
    [
        (MEMORY_LEARN, {"text": "a"}),
        (MEMORY_SUPERSEDE, {"phrase": "a", "older": [OLDER | {"phrase": "a"}]}),
    ],
    ids=str,
)
def test_the_guardian_lets_through_what_is_short(
    capability: CapabilityId, short: dict[str, Any]
) -> None:
    validate_arguments(SPECS[capability], {**CALLS[capability], **short})


def test_the_guardian_lets_through_as_many_as_the_memory_puts_beside_one() -> None:
    older = cast(dict[str, Any], memory_supersede().input_schema["properties"])["older"]
    assert (older["minItems"], older["maxItems"]) == (1, MOST_NEAR)
