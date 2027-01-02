"""What was just learned, beside the older memories near it, is another task of ELA's own (M15.4,
criteria 2 and 16; ADR 0088 §5): it waits for nothing, and whatever goes wrong the two memories
stay as they are."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest

from ela.domain import AuditEventType, ExecutionResult, PlanAuthorKind, TaskState
from ela.executive.errands import CUT, OVERS
from ela.memory import Presence, Refusal
from ela.memory.learning import OVER_NOW, OVER_TOKENS, over_text
from ela.memory.the_yes import TEXT, mark_of
from ela.permissions import MEMORY_LEARN, MEMORY_SUPERSEDE
from ela.ports import PROVIDER_RATE_LIMITED, PROVIDER_UNREACHABLE
from ela.tasks.engine import errand_id
from ela.tools.memory import (
    MEMORY_AS_MEASURED,
    MEMORY_CODES,
    MEMORY_NOT_AS_MEASURED,
    MEMORY_NOT_WRITTEN,
    MEMORY_UNREADABLE,
    MEMORY_WRITTEN,
    SUPERSEDE_PROFILE,
)
from tests.awaited import first
from tests.executive.learning import CAP, COST, Learner, learner
from tests.memory.support import answer, proposed

TURIN, MILAN = "Vive a Torino.", "Vive a Milano."
SAID: Final = "Ora vivo a Milano, e il martedì ho ceramica."
NEW: Final = proposed(MILAN, "Ora vivo a Milano")
THERE, GONE = [TURIN], []
DONE, FAILED, CANCELLED = TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED


def over(*numbers: int) -> str:
    return json.dumps({"over": numbers})


async def _with_turin(one: Learner) -> str:
    """The older one, learned some time ago: it has others near it only from now on."""
    await one.learns("Vivo a Torino.", proposed(TURIN, "Vivo a Torino"))
    one.model.requests.clear()
    return await _id_of(one, "Torino")


async def _id_of(one: Learner, word: str) -> str:
    (item,) = (await one.home.room.search(word, archive=True)).items
    return item.memory.id


async def _moves(one: Learner) -> None:
    """The person says it, and ELA goes on until it has nothing to do."""
    one.model.gives.insert(0, _says(one, answer(NEW)))
    await one.says(SAID)
    await one.rests()


def _says(one: Learner, output: str):  # type: ignore[no-untyped-def]
    async def give(request):  # type: ignore[no-untyped-def]
        return one.model.result(request, output)

    return give


async def _overs(one: Learner) -> list[TaskState]:
    return [task.state for task in await one.tasks() if task.errand == MEMORY_SUPERSEDE]


async def _in_use(one: Learner) -> list[str]:
    found = await one.home.room.search("torino", archive=False)
    return [item.memory.phrase for item in found.items]


async def _result(one: Learner) -> ExecutionResult:
    task = (await one.tasks())[-1]
    (step,) = (await one.repository.plan(task.id)).steps
    return (await one.results.for_step(task.id, step.id))[-1]


async def test_it_is_a_task_of_its_own_and_the_older_one_goes_to_the_archive(
    tmp_path: Path,
) -> None:
    async with learner(tmp_path) as one:
        old = await _with_turin(one)
        one.model.says(over(1))
        await _moves(one)

        *_, task = await one.tasks()
        new = await _id_of(one, "Milano")
        assert task.id == errand_id(MEMORY_SUPERSEDE, new, 1)
        assert (task.state, task.errand, task.goal) == (DONE, MEMORY_SUPERSEDE, OVERS)
        plan = await one.repository.plan(task.id)
        (step,) = plan.steps
        assert plan.author is not None and plan.author.by is PlanAuthorKind.ERRAND
        assert dict(step.arguments) == {"memory": new}
        assert set(step.success_conditions) == {MEMORY_WRITTEN, MEMORY_AS_MEASURED}
        done = await _result(one)
        assert (done.output["over"], done.output["unlisted"], done.output["changed"]) == (
            (old,),
            0,
            0,
        )
        assert await _in_use(one) == GONE
        assert await one.home.room.presences.of(old) is Presence.OVER
        assert await one.home.numbers() == (1, 0, 0, 0)
        assert one.running == set()
        kinds = [event.event_type for event in await one.world.audit.read()]
        assert kinds.count(AuditEventType.PERMISSION_DECIDED) == 3
        assert AuditEventType.APPROVAL_REQUESTED not in kinds


async def test_it_asks_what_was_measured_and_nothing_else(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await _with_turin(one)
        await _moves(one)
        _, asked = one.model.requests
        day = one.clock.now().astimezone().date()
        assert asked.input == over_text(day, MILAN, [(day, TURIN)])
        assert asked.instructions == OVER_NOW
        assert asked.model_hint == SUPERSEDE_PROFILE
        assert dict(asked.parameters) == {"max_output_tokens": OVER_TOKENS}
        assert asked.purpose == MEMORY_SUPERSEDE


async def test_with_nothing_near_nobody_is_asked(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await _moves(one)
        assert [task.errand for task in await one.tasks()] == [MEMORY_LEARN]
        assert len(one.model.requests) == 1


async def test_what_ela_deduces_stays_beside_what_the_person_said(tmp_path: Path) -> None:
    """«Credo che viva a Milano» does not take the place of «vive a Torino», which is known: **it is
    not lost**, both are in use, and no model is asked which of the two is over."""
    async with learner(tmp_path) as one:
        await _with_turin(one)
        one.model.says(answer(NEW | {"sure": "credo che sia così"}))
        one.model.says(over(1))
        await one.says(SAID)
        await one.rests()
        assert len(one.model.requests) == 1 and await _overs(one) == []
        used = (await one.home.room.search("vive", archive=False)).items
        assert {item.memory.phrase: str(item.memory.sure) for item in used} == {
            TURIN: "lo so",
            MILAN: "credo che sia così",
        }
        assert await one.home.numbers() == (2, 0, 0, 0)


async def test_a_line_written_by_hand_asks_nobody(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await _with_turin(one)
        gusti = one.home.folder / "gusti.md"
        gusti.write_text(f"{gusti.read_text('utf-8')}\n- {MILAN}\n", encoding="utf-8")
        assert len((await one.home.room.search("vive", archive=False)).items) == 2
        await one.rests()
        assert one.model.requests == [] and await _overs(one) == []


async def test_each_of_the_ones_that_were_born_has_its_own(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await one.learns(
            "Vivo a Torino e il lunedì nuoto.",
            proposed(TURIN, "Vivo a Torino"),
            proposed("Il lunedì nuota.", "il lunedì nuoto"),
        )
        said = "Ora vivo a Milano, e nuoto il giovedì."
        one.model.says(answer(NEW, proposed("Il giovedì nuota.", "nuoto il giovedì")))
        one.model.says(over(1))
        one.model.says(over(1))
        await one.says(said)
        await one.rests()
        assert await _overs(one) == [DONE, DONE]
        used = (await one.home.room.search("vive nuota", archive=False)).items
        assert {item.memory.phrase for item in used} == {MILAN, "Il giovedì nuota."}


# The month ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(("left", "born"), [("3", True), ("2.5", False)])
async def test_it_is_not_born_where_the_month_has_no_room_for_a_plan_too(
    tmp_path: Path, left: str, born: bool
) -> None:
    """Learning costs what it costs, and of what is left this takes its part and a plan its own. It
    does not wait for the month after."""
    async with learner(tmp_path) as one:
        await _with_turin(one)  # half of a call is spent
        one.model.says(over(1))
        await one.spends(CAP - Decimal(left) * COST)
        await _moves(one)
        assert await one.home.numbers() == ((1 if born else 2), 0, 0, 0)
        assert await _overs(one) == ([DONE] if born else [])
        assert await _in_use(one) == (GONE if born else THERE)
        await one.later(timedelta(days=40))  # another month, and nobody looks again
        assert len(await _overs(one)) == (1 if born else 0)


# What goes wrong ----------------------------------------------------------------------------------


def _no_network(one: Learner) -> None:
    one.model.has_no_network()


WRONG: Final[dict[str, tuple[Callable[[Learner], object], str]]] = {
    "no network": (_no_network, PROVIDER_UNREACHABLE),
    "too many calls": (
        lambda one: one.model.fails(PROVIDER_RATE_LIMITED),
        PROVIDER_RATE_LIMITED,
    ),
    "an answer nobody can read": (lambda one: one.model.says("Direi la prima."), MEMORY_UNREADABLE),
    "an answer that was cut": (
        lambda one: one.model.says(over(1), finish_reason="max_tokens"),
        MEMORY_UNREADABLE,
    ),
}


@pytest.mark.parametrize("what", WRONG)
async def test_whatever_goes_wrong_both_stay_and_it_is_not_done_again(
    tmp_path: Path, what: str
) -> None:
    does, code = WRONG[what]
    async with learner(tmp_path) as one:
        await _with_turin(one)
        does(one)
        await _moves(one)
        assert await _overs(one) == [FAILED]
        error = (await _result(one)).error
        assert error is not None and error.code == code
        assert "prima" not in error.message
        await one.later(timedelta(hours=3))
        assert len(one.model.requests) == 2 and await _overs(one) == [FAILED]
        assert await _in_use(one) == THERE
        assert await one.home.numbers() == (2, 0, 0, 0), "nothing of what was said is lost"


async def _takes_back(one: Learner) -> None:
    await one.home.room.take_back_the_yes(mark_of(TEXT), "mac")


async def _forgets_the_new(one: Learner) -> None:
    await one.home.room.forget(await _id_of(one, "Milano"))


async def _forgets_the_old(one: Learner) -> None:
    await one.home.room.forget(await _id_of(one, "Torino"))


NO_YES, CHANGED = MEMORY_CODES[Refusal.NO_YES], MEMORY_CODES[Refusal.CHANGED]
MEANWHILE: Final[dict[str, tuple[Callable[[Learner], Awaitable[None]], str]]] = {
    "the yes is taken back": (_takes_back, NO_YES),
    "the new one is forgotten": (_forgets_the_new, CHANGED),
    "the older one is forgotten": (_forgets_the_old, CHANGED),
}


@pytest.mark.parametrize("what", MEANWHILE)
async def test_before_it_is_born_there_is_nothing_to_ask(tmp_path: Path, what: str) -> None:
    """Between the birth of the memory and that of its task."""
    does, _ = MEANWHILE[what]
    async with learner(tmp_path) as one:
        await _with_turin(one)
        weighs = one.supersede.weighs

        async def later(memory: str):  # type: ignore[no-untyped-def]
            await does(one)
            return await weighs(memory)

        one.supersede.weighs = later  # type: ignore[method-assign]
        await _moves(one)
        assert await _overs(one) == [] and len(one.model.requests) == 1


@pytest.mark.parametrize("what", MEANWHILE)
async def test_before_the_sending_no_word_leaves_and_nothing_is_paid(
    tmp_path: Path, what: str
) -> None:
    """**Also where it is one of the older ones**: a word that was forgotten does not go out."""
    does, code = MEANWHILE[what]
    async with learner(tmp_path) as one:
        await _with_turin(one)
        reserve, reserved = one.results.reserve, []

        async def reserves(*given: object):  # type: ignore[no-untyped-def]
            done = await reserve(*given)  # type: ignore[arg-type]
            reserved.append(done)
            if len(reserved) == 2:
                await does(one)
            return done

        one.results.reserve = reserves  # type: ignore[method-assign]
        await _moves(one)
        assert len(one.model.requests) == 1
        done = await _result(one)
        assert done.error is not None and done.error.code == code
        usage = done.usage
        assert usage is not None and not usage.sent
        assert (usage.input_tokens, usage.output_tokens) == (0, 0)
        _, held = await one.errands._spending.ledger(one.clock.now())
        assert (held.reserved, held.spent) == (0, COST), "the two that taught something"


@pytest.mark.parametrize(
    ("does", "state", "stays"),
    [
        (_takes_back, FAILED, THERE),
        (_forgets_the_new, FAILED, THERE),
        (_forgets_the_old, DONE, GONE),
    ],
    ids=MEANWHILE,
)
async def test_when_it_comes_back_it_touches_only_what_is_as_it_was(
    tmp_path: Path, does: Callable[[Learner], Awaitable[None]], state: TaskState, stays: list[str]
) -> None:
    async with learner(tmp_path) as one:
        await _with_turin(one)
        one.model.waits_then(lambda: does(one), over(1))
        await _moves(one)
        assert await _overs(one) == [state]
        done = await _result(one)
        assert done.usage is not None and done.usage.cost == COST / 2, "it was paid all the same"
        if state is DONE:
            assert (done.output["over"], done.output["changed"]) == ((), 1)
        assert await _in_use(one) == stays
        found = (await one.home.room.search("torino", archive=True)).items
        assert [item.memory.phrase for item in found] == stays, "and not in the archive either"


async def test_a_task_that_cannot_be_born_leaves_both_and_the_next_one_goes(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await _with_turin(one)
        real = one.world.engine.create_errand

        async def full(capability, **more):  # type: ignore[no-untyped-def]
            if capability == MEMORY_SUPERSEDE:
                raise OSError("disk full")
            return await real(capability, **more)

        one.world.engine.create_errand = full  # type: ignore[method-assign]
        await _moves(one)
        await one.learns("Amo il mare.", proposed("Ama il mare.", "Amo il mare"))
        assert await one.states() == [DONE] * 3 and await _in_use(one) == THERE
        assert await one.home.numbers() == (3, 0, 0, 0)


async def test_a_walk_that_breaks_ends_its_task_and_keeps_the_name_alone(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        await _with_turin(one)
        reads, broke = one.repository.plan, []

        async def plan(task):  # type: ignore[no-untyped-def]
            its = (await one.repository.get(task)).errand
            if its == MEMORY_SUPERSEDE and task in one.running and not broke:
                broke.append(task)
                raise RuntimeError(TURIN)
            return await reads(task)

        one.repository.plan = plan  # type: ignore[method-assign]
        await _moves(one)
        assert await _overs(one) == [CANCELLED] and one.running == set()
        assert await _in_use(one) == THERE
        said = [event.summary for event in await one.world.audit.read()]
        assert any("RuntimeError" in line for line in said)
        assert not any("Torino" in line for line in said)


# A stop, and a start ------------------------------------------------------------------------------


async def test_cut_by_a_stop_it_is_ended_and_nothing_was_lost(tmp_path: Path) -> None:
    """What was said was learned: the next start does not count it among the ones that were lost."""
    async with learner(tmp_path) as one:
        await _with_turin(one)
        arrived, never = asyncio.Event(), asyncio.Event()

        async def hangs() -> None:
            arrived.set()
            await never.wait()

        one.model.says(answer(NEW))
        one.model.waits_then(hangs, over(1))
        await one.says(SAID)
        await first(arrived.wait(), "the call has left")
        await one.stops()
        assert await _overs(one) == [TaskState.EXECUTING] and one.running == set()

        cut = await one.errands.close_orphans()
        assert cut == () and await _overs(one) == [CANCELLED]
        ending = await one.world.engine.ending((await one.tasks())[-1])
        assert ending is not None and CUT in ending.reason
        await one.home.room.close()
        await one.home.room.begin(cut)
        assert await one.home.numbers() == (2, 0, 0, 0)
        assert await _in_use(one) == THERE


# The verifier -------------------------------------------------------------------------------------


async def test_the_verifier_looks_in_the_memory_and_not_at_the_report(tmp_path: Path) -> None:
    async with learner(tmp_path) as one:
        old = await _with_turin(one)
        one.model.says(over(1))
        await _moves(one)
        new = await _id_of(one, "Milano")
        done, verifier = await _result(one), one.world.verifiers.get(MEMORY_SUPERSEDE)

        async def said(output: dict[str, object]) -> list[str]:
            claimed = done.model_copy(update={"output": {**done.output, **output}})
            asked = (MEMORY_WRITTEN, MEMORY_AS_MEASURED)
            return [one.code for one in await verifier.verify(asked, {"memory": new}, claimed)]

        assert await said({}) == []
        assert await said({"over": [old, new]}) == [MEMORY_NOT_WRITTEN], "this one is in use"
        assert await said({"profile": "balanced"}) == [MEMORY_NOT_AS_MEASURED]
        assert await said({"over": None}) == ["verification.arguments_invalid"]
        await one.home.room.forget(old)
        assert await said({}) == [], "the person took it out of the archive, too"
