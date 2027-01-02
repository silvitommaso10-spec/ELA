"""To learn from something the person said is a task like the others (M15.4, criteria 1 and 9; ADR
0088 §1-§3, §6): the Guardian, the cap of the month, the tool, the verifier, the audit — and only
ELA may ask for it."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from ela.domain import (
    AuditEventType,
    CapabilityId,
    ErrorMetadata,
    ExecutionStatus,
    PermissionOutcome,
    PlanAuthorKind,
    RiskLevel,
    StepState,
    TaskState,
)
from ela.executive.errands import CUT, LEARNING
from ela.executive.errors import ExecutorError
from ela.executive.executor import REFERENCES_INVALID
from ela.executive.planner import catalogue
from ela.memory import Presence, Refusal
from ela.memory.learning import LEARN_TOKENS, said_text
from ela.memory.learning import SAID as INSTRUCTIONS
from ela.memory.the_yes import TEXT, mark_of
from ela.permissions import MEMORY_LEARN
from ela.ports import PROVIDER_RATE_LIMITED, PROVIDER_UNREACHABLE
from ela.tasks.engine import errand_id
from ela.tools.memory import (
    LEARN_PROFILE,
    MEMORY_AS_MEASURED,
    MEMORY_CODES,
    MEMORY_NOT_AS_MEASURED,
    MEMORY_NOT_WRITTEN,
    MEMORY_UNREADABLE,
    MEMORY_WRITTEN,
)
from tests.awaited import first
from tests.executive.learning import COST, HERS, SAID, Learner, learner
from tests.memory.support import answer, proposed

NO_YES, NOT_WAITING = MEMORY_CODES[Refusal.NO_YES], MEMORY_CODES[Refusal.NOT_WAITING]


async def _the_only_result(one: Learner):  # type: ignore[no-untyped-def]
    (task,) = await one.tasks()
    (step,) = (await one.repository.plan(task.id)).steps
    rows = await one.results.for_step(task.id, step.id)
    return task, step, rows


async def _why(one: Learner) -> ErrorMetadata:
    """Of the last step that failed: the audit is where it stands."""
    *_, failed = [
        event
        for event in await one.world.audit.read()
        if event.event_type is AuditEventType.STEP_FAILED
    ]
    assert failed.error is not None
    return failed.error


async def test_what_is_said_becomes_a_task_and_then_a_memory(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        source = await one.learns()
        task, step, rows = await _the_only_result(one)

        assert (task.state, task.errand, task.goal) == (
            TaskState.COMPLETED,
            MEMORY_LEARN,
            LEARNING,
        )
        assert task.id == errand_id(MEMORY_LEARN, source, 1)
        plan = await one.repository.plan(task.id)
        assert plan.author is not None and plan.author.by is PlanAuthorKind.ERRAND
        assert dict(step.arguments) == {"source": source}
        assert set(step.success_conditions) == {MEMORY_WRITTEN, MEMORY_AS_MEASURED}
        begun, done = sorted(rows, key=lambda row: row.status is not ExecutionStatus.STARTED)
        assert begun.worst_case is not None and begun.worst_case.amount == COST
        assert done.status is ExecutionStatus.SUCCEEDED
        (born,) = done.output["born"]
        found = (await one.home.room.one(born)).item.memory
        assert (found.phrase, found.quote) == (HERS["phrase"], HERS["quote"])
        assert (done.output["fallen"], done.output["unlisted"]) == ((), 0)
        assert await one.home.numbers() == (1, 0, 0, 0)
        kinds = [event.event_type for event in await one.world.audit.read()]
        for kind in (
            AuditEventType.PERMISSION_DECIDED,
            AuditEventType.TOOL_EXECUTED,
            AuditEventType.EXECUTION_VERIFIED,
            AuditEventType.TASK_COMPLETED,
        ):
            assert kinds.count(kind) == 1, kind
        assert one.running == set()


async def test_it_asks_the_model_what_was_measured_and_nothing_else(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.home.room.search("mare", archive=False)
        await one.learns()
        (asked,) = one.model.requests
        day = one.clock.now().astimezone().date()
        assert asked.input == said_text(day, SAID)
        assert asked.instructions == INSTRUCTIONS
        assert asked.model_hint == LEARN_PROFILE
        assert dict(asked.parameters) == {"max_output_tokens": LEARN_TOKENS}
        assert asked.purpose == MEMORY_LEARN


async def test_two_things_said_are_learned_one_at_a_time(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        going: list[int] = []

        async def look() -> None:
            states = await one.states()
            going.append(states.count(TaskState.EXECUTING))
            going.append(states.count(TaskState.QUEUED))

        one.model.waits_then(look, answer(HERS))
        one.model.waits_then(look, answer(proposed("Ha un gatto.", "un gatto")))
        await one.says()
        await one.says("Ho un gatto.")
        await one.rests()
        assert going == [1, 1, 1, 0]
        assert await one.home.numbers() == (2, 0, 0, 0)


# Only ELA may ask for it ------------------------------------------------------------------------


async def test_the_planner_is_not_told_of_it(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        world = one.world
        known = catalogue(capabilities=world.registry, tools=world.tools, verifiers=world.verifiers)
        assert [str(entry.spec.id) for entry in known] == ["model.complete"]


@pytest.mark.parametrize("whose", ["a person's", "another errand of ELA's"])
async def test_a_plan_that_got_past_the_doors_finds_the_executor_shut(
    tmp_path: Path, whose: str
) -> None:
    """A task a person asked for, and one ELA gave itself for something else."""
    async with learner(tmp_path) as one:
        source = await one.home.learning.hears(SAID)
        engine = one.world.engine
        task = (
            await engine.create(one.world.intent())
            if whose == "a person's"
            else await engine.create_errand(
                CapabilityId("memory.supersede"), about=source, attempt=1, goal="Something else"
            )
        )
        real = engine.create_errand

        async def another(*_: object, **__: object):  # type: ignore[no-untyped-def]
            return task

        engine.create_errand = another  # type: ignore[method-assign]
        await one.errands._learns(source, 1)
        engine.create_errand = real  # type: ignore[method-assign]
        with pytest.raises(ExecutorError, match="only ELA may use memory.learn"):
            await one.world.runner.run(task.id)
        assert one.model.requests == []
        kinds = {event.event_type for event in await one.world.audit.read()}
        assert AuditEventType.PERMISSION_DECIDED not in kinds


async def test_it_is_low_and_asks_nobody(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.learns()
        (decided,) = [
            event
            for event in await one.world.audit.read()
            if event.event_type is AuditEventType.PERMISSION_DECIDED
        ]
        said = decided.payload["outcome"], decided.payload["risk"]
        assert said == (PermissionOutcome.ALLOWED, RiskLevel.LOW)


# The yes, and what is forgotten, at the three points ----------------------------------------------


async def _takes_back(one: Learner) -> None:
    await one.home.room.take_back_the_yes(mark_of(TEXT), "mac")


async def _forgets(one: Learner) -> None:
    (item,) = (await one.home.room.search("mare", archive=False)).items
    await one.home.room.forget(item.memory.id)


async def _with_a_memory(one: Learner) -> None:
    await one.learns("Amo il mare.", proposed("Ama il mare.", "Amo il mare"))
    one.model.requests.clear()


WAYS = {
    "the yes is taken back": (_takes_back, NO_YES),
    "something is forgotten": (_forgets, NOT_WAITING),
}


@pytest.mark.parametrize("way", WAYS)
async def test_before_the_words_are_asked_for_nothing_is_decided(tmp_path: Path, way: str) -> None:
    does, code = WAYS[way]
    async with learner(tmp_path) as one:
        await _with_a_memory(one)
        source = await one.home.learning.hears(SAID)
        before = len(await one.world.audit.read())
        task = await one.errands._learns(source, 1)
        await does(one)
        await one.world.runner.run(task)
        after = (await one.world.audit.read())[before:]
        assert AuditEventType.PERMISSION_DECIDED not in {event.event_type for event in after}
        (step,) = (await one.repository.plan(task)).steps
        assert await one.results.for_step(task, step.id) == ()
        assert (await _why(one)).code == code
        assert one.model.requests == []


@pytest.mark.parametrize("way", WAYS)
async def test_before_the_sending_nothing_leaves_and_nothing_is_paid(
    tmp_path: Path, way: str
) -> None:
    """The words were there when the Guardian judged them, and the month was reserved."""
    does, code = WAYS[way]
    async with learner(tmp_path) as one:
        await _with_a_memory(one)
        reserve = one.results.reserve

        async def reserves(*given: object):  # type: ignore[no-untyped-def]
            done = await reserve(*given)  # type: ignore[arg-type]
            await does(one)
            return done

        one.results.reserve = reserves  # type: ignore[method-assign]
        await one.says()
        await one.rests()
        assert one.model.requests == []
        task = (await one.tasks())[-1]
        assert task.state is TaskState.FAILED
        (step,) = (await one.repository.plan(task.id)).steps
        done = (await one.results.for_step(task.id, step.id))[-1]
        assert done.error is not None and done.error.code == code
        assert done.usage is not None and not done.usage.sent
        _, held = await one.errands._spending.ledger(one.clock.now())
        assert (held.reserved, held.spent) == (0, COST / 2), "only the first one was paid"


@pytest.mark.parametrize("way", WAYS)
async def test_when_it_comes_back_it_teaches_nothing(tmp_path: Path, way: str) -> None:
    does, code = WAYS[way]
    async with learner(tmp_path) as one:
        await _with_a_memory(one)
        one.model.waits_then(lambda: does(one), answer(HERS))
        await one.says()
        await one.rests()
        assert len(one.model.requests) == 1
        task = (await one.tasks())[-1]
        (step,) = (await one.repository.plan(task.id)).steps
        done = (await one.results.for_step(task.id, step.id))[-1]
        assert done.error is not None and done.error.code == code
        assert done.usage is not None and done.usage.cost == COST / 2, "it was paid all the same"
        seen = await one.home.room.search("zafferanone", archive=True)
        assert seen.items == ()


async def test_without_a_yes_no_task_is_born(tmp_path: Path) -> None:
    async with learner(tmp_path, yes=False) as one:
        for source in (str(uuid4()), str(uuid4())):
            await one.errands.learn(source)
        await one.rests()
        assert one.model.requests == []
        assert set(await one.states()) == {TaskState.FAILED}
        assert await one.results.spending(*_ever()) == ()


def _ever():  # type: ignore[no-untyped-def]
    from datetime import UTC, datetime

    return datetime(2000, 1, 1, tzinfo=UTC), datetime(2100, 1, 1, tzinfo=UTC)


# The ids ----------------------------------------------------------------------------------------


async def test_what_is_not_an_id_is_never_asked_for(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        with pytest.raises(ValueError, match="is not one") as refused:
            await one.errands.learn("non sopporto lo zafferanone")
        assert "zafferanone" not in str(refused.value)
        assert await one.tasks() == []

        await one.world.runner.run(await one.errands._learns("lo zafferanone", 1))
        _, _, rows = await _the_only_result(one)
        assert rows == ()
        error = await _why(one)
        assert error.code == REFERENCES_INVALID
        assert "zafferanone" not in error.message


async def test_an_ela_that_knows_no_words_runs_nothing_that_needs_them(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        one.world.executor._references = None
        await one.learns()
        _, _, rows = await _the_only_result(one)
        assert rows == () and (await _why(one)).code == REFERENCES_INVALID
        assert one.model.requests == []


# What goes wrong, and is not done again ---------------------------------------------------------


@pytest.mark.parametrize(
    "gives",
    [
        lambda model: model.fails(PROVIDER_RATE_LIMITED),
        lambda model: model.fails(PROVIDER_UNREACHABLE),
        lambda model: model.says("I learned nothing."),
        lambda model: model.says(answer(HERS), finish_reason="max_tokens"),
        lambda model: model.says(""),
    ],
    ids=["it says no", "nobody knows if it arrived", "not one object", "cut", "no text"],
)
async def test_what_goes_wrong_is_lost_and_not_asked_again(
    tmp_path: Path, gives: Callable[[object], None]
) -> None:
    """A call whose end nobody knows may have been paid."""
    async with learner(tmp_path) as one:
        gives(one.model)
        await one.says()
        await one.rests()
        assert len(one.model.requests) == 1
        assert await one.states() == [TaskState.FAILED]
        assert await one.home.numbers() == (0, 0, 1, 0)
        assert one.errands._waiting == []


async def test_a_disk_that_says_no_leaves_no_word_that_waits(tmp_path: Path) -> None:
    """The memory cannot be looked at, and what was said goes out of the process all the same."""
    async with learner(tmp_path) as one:

        def denies() -> None:
            raise OSError("no")

        source = await one.home.learning.hears(SAID)
        files: Any = one.home.room._files
        look, files.look = files.look, denies
        await one.errands.learn(source)
        await one.rests()
        assert await one.states() == [TaskState.FAILED]
        assert one.errands._waiting == []
        assert "zafferanone" not in repr(one.home.room._book)
        files.look = look
        assert await one.home.numbers() == (0, 0, 1, 0)


async def test_an_answer_nobody_can_read_says_so_and_quotes_nothing(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        one.model.says(f"Ecco: {SAID}")
        await one.says()
        await one.rests()
        _, _, rows = await _the_only_result(one)
        assert rows[-1].error is not None and rows[-1].error.code == MEMORY_UNREADABLE
        assert "zafferanone" not in repr(rows)


async def test_a_task_the_person_stops_is_not_done_again(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:

        async def stops() -> None:
            (task,) = await one.tasks()
            assert task.id in one.running, "whoever holds the lock of run closes the step"
            await one.world.engine.cancel(task.id, reason="the person said so")

        one.model.waits_then(stops, answer(HERS))
        await one.says()
        await one.rests()
        task, step, _ = await _the_only_result(one)
        assert task.state is TaskState.CANCELLED
        states = (await one.world.engine.graph(task.id)).states
        assert states[step.id] is not StepState.RUNNING
        assert len(await one.tasks()) == 1 and one.errands._waiting == []
        assert (await one.home.numbers())[1] == 0


async def test_a_walk_that_breaks_ends_its_task_and_keeps_the_name_alone(tmp_path: Path) -> None:
    """Whatever it says may have a word of the person's; and the next one goes."""
    async with learner(tmp_path) as one:
        reads, broke = one.repository.plan, []

        async def plan(task):  # type: ignore[no-untyped-def]
            if not broke and task in one.running:
                broke.append(task)
                raise RuntimeError(SAID)
            return await reads(task)

        one.repository.plan = plan  # type: ignore[method-assign]
        await one.says()
        await one.learns("Amo il mare.", proposed("Ama il mare.", "Amo il mare"))
        assert await one.states() == [TaskState.CANCELLED, TaskState.COMPLETED]
        said = [event.summary for event in await one.world.audit.read()]
        assert any("RuntimeError" in line for line in said)
        assert not any("zafferanone" in line for line in said)
        assert await one.home.numbers() == (1, 0, 1, 0)


async def test_a_walk_that_breaks_closes_the_step_it_left_open(tmp_path: Path) -> None:
    """At once, and not at the next start."""
    async with learner(tmp_path) as one:
        complete, broke = one.world.engine.complete_step, []

        async def breaks(*given: Any) -> object:
            if not broke:
                broke.append(True)
                raise RuntimeError("the database does not answer")
            return await complete(*given)

        one.world.engine.complete_step = breaks  # type: ignore[assignment, method-assign]
        await one.learns()
        task, step, _ = await _the_only_result(one)
        assert task.state is TaskState.CANCELLED
        states = (await one.world.engine.graph(task.id)).states
        assert broke and states[step.id] is not StepState.RUNNING
        assert one.errands._waiting == [] and one.running == set()


async def test_a_call_nobody_could_weigh_is_not_made_and_is_not_asked_again(tmp_path: Path) -> None:
    """It could be weighed a moment before. **It is not a full month**, and the two look alike: the
    task is denied. What broke may have a word of the person's, and its name is all that is said."""
    async with learner(tmp_path) as one:
        weighs, asked = one.model.worst_case, []

        async def breaks(request):  # type: ignore[no-untyped-def]
            asked.append(request)
            if len(asked) == 2:
                raise RuntimeError(SAID)
            return await weighs(request)

        one.model.worst_case = breaks  # type: ignore[method-assign]
        await one.says()
        await one.rests()
        assert len(asked) == 2 and one.model.requests == []
        assert await one.states() == [TaskState.CANCELLED]
        assert await one.home.numbers() == (0, 0, 1, 0)
        said = [event.summary for event in await one.world.audit.read()]
        assert any("RuntimeError" in line for line in said)
        assert not any("zafferanone" in line for line in said)


async def test_where_another_task_cannot_be_born_the_ended_one_stays_as_it_is(
    tmp_path: Path,
) -> None:
    async with learner(tmp_path) as one:
        one.model.has_no_network()
        await one.says()

        async def full(*_: object, **__: object) -> None:
            raise OSError("disk full")

        one.world.engine.create_errand = full  # type: ignore[method-assign]
        await one.rests()
        assert await one.states() == [TaskState.FAILED]
        assert await one.home.numbers() == (0, 0, 1, 0)


async def test_a_walk_that_did_not_end_is_ended(tmp_path: Path) -> None:
    """No node could take it: the task would wait for ever, and nobody would look at it again."""
    async with learner(tmp_path) as one:
        device = one.world.node
        await one.world.device_port.update(device.model_copy(update={"available_tools": ()}))
        await one.says()
        await one.rests()
        assert await one.states() == [TaskState.CANCELLED]
        assert await one.home.numbers() == (0, 0, 1, 0)


async def test_what_could_not_begin_is_lost_and_who_asked_is_told(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:

        async def full(*_: object, **__: object) -> None:
            raise OSError("disk full")

        one.world.engine.create_errand = full  # type: ignore[method-assign]
        with pytest.raises(OSError, match="disk full"):
            await one.says()
        assert await one.home.numbers() == (0, 0, 1, 0)
        assert one.errands._going is None


# A stop, and a start ------------------------------------------------------------------------------


async def test_a_stop_leaves_what_goes_to_the_next_start(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        arrived, never = asyncio.Event(), asyncio.Event()

        async def hangs() -> None:
            arrived.set()
            await never.wait()

        one.model.waits_then(hangs, answer(HERS))
        sent = await one.says()
        waits = await one.says("Amo il mare.")
        await first(arrived.wait(), "the call has left")
        await one.stops()
        assert await one.states() == [TaskState.EXECUTING, TaskState.QUEUED]
        assert one.running == set()

        cut = await one.errands.close_orphans()
        assert set(cut) == {sent, waits}
        assert await one.states() == [TaskState.CANCELLED] * 2
        for task in await one.tasks():
            ending = await one.world.engine.ending(task)
            assert ending is not None and CUT in ending.reason
        await one.home.restart()
        await one.home.room.close()
        await one.home.room.begin(cut)
        assert await one.home.numbers() == (0, 0, 2, 0)


async def test_after_a_stop_nothing_begins(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.stops()
        await one.says()
        assert one.errands._going is None
        assert await one.states() == [TaskState.QUEUED]


async def test_what_was_learned_before_the_fall_is_not_lost(tmp_path: Path) -> None:
    """ELA stopped after the files and before the result: the state says where they come from."""
    async with learner(tmp_path) as one:
        source = await one.says()
        await one.home.learning.learns(source, answer(HERS), "end_turn")
        await one.home.room.close()
        await one.home.room.begin([source, "another"])
        assert await one.home.numbers() == (1, 0, 1, 0)


async def test_a_task_cut_at_its_birth_counts_as_one(tmp_path: Path) -> None:
    """No plan, so nobody knows what it was about: nobody learned from it, either."""
    async with learner(tmp_path) as one:
        engine = one.world.engine
        source = await one.home.learning.hears(SAID)
        born = await engine.create_errand(MEMORY_LEARN, about=source, attempt=1, goal=LEARNING)
        hers = await engine.create(one.world.intent())
        assert await one.errands.close_orphans() == (str(born.id),)
        assert (await one.repository.get(hers.id)).state is TaskState.CREATED


# The verifier -------------------------------------------------------------------------------------


async def test_the_verifier_looks_in_the_memory_and_not_at_the_report(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.learns()
        task, step, rows = await _the_only_result(one)
        done, verifier = rows[-1], one.world.verifiers.get(MEMORY_LEARN)
        (born,) = done.output["born"]

        async def said(output: dict[str, object]) -> list[str]:
            claimed = done.model_copy(update={"output": {**done.output, **output}})
            asked = (MEMORY_WRITTEN, MEMORY_AS_MEASURED)
            return [one.code for one in await verifier.verify(asked, step.arguments, claimed)]

        assert await said({}) == []
        assert await said({"born": [born, "abcd2345"]}) == [MEMORY_NOT_WRITTEN]
        assert await said({"profile": "reasoning"}) == [MEMORY_NOT_AS_MEASURED]
        assert await said({"born": None}) == ["verification.arguments_invalid"]
        assert await one.home.room.presences.of(born) is Presence.THERE
        await _takes_back(one)
        assert await said({}) == [], "a yes taken back does not undo what was learned"
        await one.home.room.forget(born)
        assert await one.home.room.presences.of(born) is Presence.TAKEN
        assert await said({}) == [], "the person took it away since"
