"""``project.plan``, ``project.work`` and ``project.check`` (M14.7, ADR 0084 §6): a tool names a
project and nothing else, and its verifier believes no word of the result."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    ExecutionResult,
    ExecutionStatus,
    LegEnded,
    ProjectId,
    QuestionId,
)
from ela.permissions import (
    InvalidArgumentsError,
    project_check,
    project_plan,
    project_work,
    validate_arguments,
)
from ela.permissions.capabilities import PROJECT_PLAN, PROJECT_WORK
from ela.ports import LIMITS_REACHED, PROJECT_NOT_NOW, ToolStopped, audited_numbers
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeProjectWork, FakeStop
from ela.tools.base import ARGUMENTS_INVALID
from ela.tools.projects import (
    BEGINS,
    PROJECT_ALIVE,
    PROJECT_NOT_WRITTEN,
    PROJECT_NOTHING_LEFT,
    PROJECT_TRADES,
    PROJECT_WRITTEN,
    ProjectTool,
    ProjectVerifier,
)
from ela.tools.verify import VERIFICATION_ARGUMENTS_INVALID
from tests.domain.examples import STEP_ID, TASK_ID
from tests.tools.support import allowed

PROJECT = ProjectId(UUID("0c10e830-1f75-4a97-9d94-405d2c5f1ec5"))
LEG = {"project": str(PROJECT)}
PHRASE = {"phrase": "una pagina con gli orari"}


async def ran(
    capability: CapabilityId, arguments: dict[str, Any], work: FakeProjectWork, stop: FakeStop
) -> ExecutionResult:
    tool = ProjectTool(capability, work, FakeClock(), FakeIdGenerator())
    return await tool.execute(allowed(capability), arguments, stop)


@pytest.mark.parametrize("capability", PROJECT_TRADES)
async def test_a_leg_is_asked_by_its_project_and_its_own_capability(
    capability: CapabilityId,
) -> None:
    asked = tuple(QuestionId(UUID(int=one)) for one in (1, 2))
    work, stop = FakeProjectWork(LegEnded(number=3, session_id="s", asked=asked)), FakeStop()
    result = await ran(capability, LEG, work, stop)
    assert result.status is ExecutionStatus.SUCCEEDED
    assert dict(result.output) == {"project": str(PROJECT), "leg": 3, "asked": 2}
    assert work.legs == [(PROJECT, capability)] and work.births == []
    assert stop.asked_at == stop.listened == [BEGINS]
    numbers = ProjectTool.audit_numbers
    assert audited_numbers(numbers, result.output) == {"leg": 3, "asked": 2}


async def test_a_project_is_born_of_the_step_the_decision_names() -> None:
    work = FakeProjectWork()
    result = await ran(PROJECT_PLAN, PHRASE | {"folder": "/a/b"}, work, FakeStop())
    assert result.status is ExecutionStatus.SUCCEEDED
    assert work.births == [(TASK_ID, STEP_ID, PHRASE["phrase"], "/a/b")] and work.legs == []
    assert dict(result.output) == {"project": str(STEP_ID), "leg": None, "asked": None}
    await ran(PROJECT_PLAN, PHRASE, work, FakeStop())
    assert work.births[1][3] is None


async def test_a_leg_that_ended_badly_is_a_failure_that_does_not_say_what_is_in_the_project() -> (
    None
):
    ended = LegEnded(number=4, session_id="s", code=LIMITS_REACHED, message="nel file dei conti")
    result = await ran(PROJECT_WORK, LEG, FakeProjectWork(ended), FakeStop())
    assert result.status is ExecutionStatus.FAILED and result.error is not None
    assert result.error.code == LIMITS_REACHED and not result.error.retryable
    assert "conti" not in result.model_dump_json() and "leg 4" in result.error.message


async def test_a_leg_that_does_not_come_next_is_refused_with_the_reason_of_the_room() -> None:
    no = ErrorMetadata(code=PROJECT_NOT_NOW, message="not its turn")
    result = await ran(PROJECT_WORK, LEG, FakeProjectWork(no), FakeStop())
    assert result.error is not None
    assert (result.error.code, result.error.message) == (PROJECT_NOT_NOW, "not its turn")


@pytest.mark.parametrize("arguments", [LEG, PHRASE])
async def test_a_task_that_was_stopped_begins_nothing(arguments: dict[str, Any]) -> None:
    work = FakeProjectWork()
    with pytest.raises(ToolStopped):
        await ran(PROJECT_PLAN, arguments, work, FakeStop(stopped=True))
    assert work.births == [] and work.legs == []


@pytest.mark.parametrize(
    ("capability", "arguments"),
    [
        (PROJECT_PLAN, {}),
        (PROJECT_PLAN, {"phrase": ""}),
        (PROJECT_PLAN, {"phrase": 3}),
        (PROJECT_PLAN, PHRASE | {"folder": 3}),
        (PROJECT_PLAN, PHRASE | {"project": "no id"}),
        (PROJECT_PLAN, {"project": 3}),
        (PROJECT_WORK, PHRASE),
        (PROJECT_WORK, {"project": "no id"}),
        (PROJECT_WORK, {}),
    ],
)
async def test_arguments_that_are_no_call_are_refused_by_the_tool_too(
    capability: CapabilityId, arguments: dict[str, Any]
) -> None:
    work = FakeProjectWork()
    result = await ran(capability, arguments, work, FakeStop())
    assert result.error is not None and result.error.code == ARGUMENTS_INVALID
    assert work.births == [] and work.legs == []


@pytest.mark.parametrize("missing", ["task_id", "step_id"])
async def test_a_project_is_not_born_of_no_step(missing: str) -> None:
    tool = ProjectTool(PROJECT_PLAN, FakeProjectWork(), FakeClock(), FakeIdGenerator())
    result = await tool.execute(allowed(PROJECT_PLAN, **{missing: None}), PHRASE, FakeStop())
    assert result.error is not None and result.error.code == ARGUMENTS_INVALID


async def test_there_is_no_way_in_without_the_decision() -> None:
    tool = ProjectTool(PROJECT_WORK, FakeProjectWork(), FakeClock(), FakeIdGenerator())
    said = await tool._run(LEG, FakeStop())  # noqa: SLF001
    assert said.code == ARGUMENTS_INVALID


# The catalogue ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("arguments", "whole"),
    [
        (PHRASE, True),
        (PHRASE | {"folder": "/a/b"}, True),
        (LEG, True),
        (LEG | PHRASE, False),
        (LEG | {"folder": "/a/b"}, False),
        ({"folder": "/a/b"}, False),
        ({}, False),
        ({"project": "../../etc"}, False),
        (PHRASE | {"model": "opus"}, False),
    ],
)
def test_a_plan_makes_a_project_or_names_one_and_never_both(
    arguments: dict[str, Any], whole: bool
) -> None:
    if whole:
        validate_arguments(project_plan(), arguments)
        return
    with pytest.raises(InvalidArgumentsError):
        validate_arguments(project_plan(), arguments)


@pytest.mark.parametrize("spec", [project_work(), project_check()], ids=lambda one: one.id)
@pytest.mark.parametrize("more", ["model", "commit", "fingerprint", "stage", "prompt"])
def test_a_plan_cannot_say_what_a_leg_is_of(spec: Any, more: str) -> None:
    validate_arguments(spec, LEG)
    with pytest.raises(InvalidArgumentsError):
        validate_arguments(spec, LEG | {more: "x"})


# The verifier -----------------------------------------------------------------------------------


async def verified(work: FakeProjectWork, output: dict[str, Any]) -> list[str]:
    result = await ran(PROJECT_WORK, LEG, FakeProjectWork(), FakeStop())
    result = result.model_copy(update={"output": output})
    conditions = (PROJECT_WRITTEN, PROJECT_NOTHING_LEFT)
    verifier = ProjectVerifier(PROJECT_WORK, work)
    return [one.code for one in await verifier.verify(conditions, LEG, result)]


async def test_a_leg_is_done_when_its_end_is_a_fact_and_nothing_is_left_of_it() -> None:
    work, said = FakeProjectWork(), {"project": str(PROJECT), "leg": 1, "asked": 0}
    assert await verified(work, said) == [PROJECT_NOT_WRITTEN]
    work.facts.add((PROJECT, 1))
    assert await verified(work, said) == []
    work.alive.add(PROJECT)
    assert await verified(work, said) == [PROJECT_ALIVE]
    assert await verified(work, said | {"leg": 2}) == [PROJECT_NOT_WRITTEN, PROJECT_ALIVE]


@pytest.mark.parametrize(
    "output", [{}, {"project": "x", "leg": 1}, {"project": str(PROJECT), "leg": True}]
)
async def test_a_result_that_names_no_leg_proves_nothing(output: dict[str, Any]) -> None:
    work = FakeProjectWork()
    work.facts.add((PROJECT, 1))
    assert await verified(work, output) == [VERIFICATION_ARGUMENTS_INVALID] * 2
