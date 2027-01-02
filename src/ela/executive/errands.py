"""The tasks ELA gives itself, and who walks them (M15.4, ADR 0088 §1).

Something the person said is waiting to be learned from: here is its task, a plan of one step that
ELA's own code writes, and the one thing in ELA that walks it. **No word passes here.** A source is
an id, and so is a memory; what the memory is asked about them is a number or nothing, and an error
is kept by its name.

**One at a time**, and only when the month has room for the worst this call can cost **and** for the
worst of a plan: what ELA spends for itself comes after what the person asks. What the month has no
room for stays queued.

**Another task for the same source is born after two ends and no other**, and who walked the first
knows it in that moment: the connection was never made, and then ELA tries three times and not one
after the other; or the month was full, which is a race between the look at it and the reservation,
and is not one of the three. A call whose end nobody knows may have been paid, and is not made
again.

**What was learned may take the place of something older**, and that is another task, one for each
memory that was born and has others near it (ADR 0088 §5). It waits for nothing and is never done
again: where the month has no room, or it does not come back, the two stay as they are, and both are
good.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Any, Final, Protocol
from uuid import UUID, uuid5

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    JsonMapping,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    StepId,
    Task,
    TaskId,
    TaskPlan,
    TaskState,
    TaskStep,
)
from ela.executive.runner import Run, RunOutcome, TaskRunner
from ela.executive.spending import Refusal, SpendingCode, SpendingGate
from ela.permissions import MEMORY_LEARN, MEMORY_SUPERSEDE, are_references
from ela.ports import (
    PROVIDER_TIMEOUT,
    PROVIDER_UNREACHABLE,
    CapabilityRegistryPort,
    Clock,
    NotFoundError,
    TaskRepository,
    VerifierRegistryPort,
    WorstCases,
)
from ela.tasks.engine import TERMINAL_STATES, TaskEngine

__all__ = ["AGAIN_AFTER", "CUT", "LEARNING", "LOOKS_AGAIN", "OVERS", "Errands", "Lessons", "Weighs"]

_NAMESPACE: Final = UUID("5c0f4f0d-64a5-4a39-9c9f-9a0d5e0c7b18")
"""Of the plans and the steps written here: one for each task, and fixed for ever."""

LEARNING: Final = "Learn from something the user said"
OVERS: Final = "See whether something just learned takes the place of something older"
"""What every task says of itself: a sentence of the code's, and the same for all."""
_EXPECTED: Final = {
    LEARNING: "memories in the user's own files, or none",
    OVERS: "older memories that are not true any more in the archive, or none",
}
CUT: Final = "ELA was closed before it was done"

AGAIN_AFTER: Final = (timedelta(minutes=1), timedelta(minutes=10))
"""How long after a connection that was never made ELA tries again. After the last, it does not."""
_NOBODY_THERE: Final = frozenset({PROVIDER_UNREACHABLE, PROVIDER_TIMEOUT})
"""How a connection that was never made ends, where the request says that nothing was sent."""
LOOKS_AGAIN: Final = timedelta(hours=1)
"""How often, at the least, ELA looks whether the month has room."""
_SLEEPS: Final = 60.0
"""Seconds. Then it reads the clock of the wall again: a Mac that slept for hours is a minute
late."""


class Weighs(Protocol):
    """What who walks these tasks may ask the memory: of an id, and with no word in the answer."""

    async def weighs(self, one: str) -> WorstCases | ErrorMetadata:
        """The most it can cost to ask a model of ``one``; or why it cannot be said, and there may
        be nothing to ask."""


class Lessons(Weighs, Protocol):
    """The same, of what was said and ELA has to learn from."""

    async def loses(self, source: str) -> None:
        """Nobody will learn from ``source`` any more; nothing where it was learned."""


class _Room(Enum):
    """What the month has for a call, before it is asked."""

    YES = auto()
    NOT_NOW = auto()
    NOBODY_KNOWS = auto()
    """It cannot be bounded: its task is walked all the same, and ends saying why."""


@dataclass(slots=True)
class _Errand:
    """One thing to learn from, and where ELA is with it."""

    source: str
    task: TaskId
    attempt: int = 1
    """Which task this is: a source has one for each time it could be tried."""
    cut_off: int = 0
    """How many times the connection was never made."""
    after: datetime | None = None
    """Not before then; ``None`` when it can go now."""


def _born_of(run: Run) -> tuple[str, ...]:
    """The memories a walk that came to its end has learned: their ids, out of its result."""
    result = run.executions[-1].result
    assert result is not None  # its one step ran, and was verified
    born: Any = result.output["born"]
    return tuple(born)


class Errands:
    """Who makes the tasks of ELA's own, one for each source, and walks them one at a time."""

    def __init__(
        self,
        *,
        engine: TaskEngine,
        runner: TaskRunner,
        repository: TaskRepository,
        capabilities: CapabilityRegistryPort,
        verifiers: VerifierRegistryPort,
        spending: SpendingGate,
        lessons: Lessons,
        overs: Weighs,
        a_plan: Callable[[], Awaitable[WorstCases | ErrorMetadata]],
        running: set[TaskId],
        clock: Clock,
    ) -> None:
        """``a_plan`` is the most a plan of the person's can cost; ``running`` is the lock of
        ``run``, the same one the routes look at."""
        self._engine = engine
        self._runner = runner
        self._repository = repository
        self._capabilities = capabilities
        self._verifiers = verifiers
        self._spending = spending
        self._lessons = lessons
        self._overs = overs
        self._a_plan = a_plan
        self._running = running
        self._clock = clock
        self._waiting: list[_Errand] = []
        self._woken = asyncio.Event()
        self._going: asyncio.Task[None] | None = None
        self._closing = False

    async def learn(self, source: str) -> TaskId:
        """Something the person said is there to learn from: when this returns its task is in the
        database, and it goes when it can. Where the task could not be made, nobody will learn from
        it, and who asked is told. **What is not an id goes nowhere**: a plan is for ever, and who
        calls this by mistake with what was said would write it there."""
        if not are_references(self._capabilities.get(MEMORY_LEARN), {"source": source}):
            raise ValueError("what was said is known by its id, and this is not one")
        try:
            one = _Errand(source, await self._learns(source, 1))
        except BaseException:
            await self._loses(source)
            raise
        self._waiting.append(one)
        self._wakes()
        return one.task

    async def close_orphans(self) -> tuple[str, ...]:
        """At a start, **before the engine recovers what it finds**: every task ELA gave itself and
        did not end is ended, and what each was to learn from is said, because it was in a process
        that is not there any more. The caller closes the steps they left open."""
        alive = frozenset(TaskState) - TERMINAL_STATES
        about = []
        for task in await self._repository.tasks(states=alive, errands=True):
            if task.errand is None:
                continue
            if task.errand == MEMORY_LEARN:
                about.append(await self._about(task))
            await self._engine.cancel(task.id, reason=CUT)
        return tuple(about)

    async def stopped(self) -> None:
        """ELA is closing, and this before the memory does: nothing begins any more, and what goes
        is left where it is, for the next start to end. A call that went out may have been paid."""
        self._closing = True
        if self._going is not None:
            self._going.cancel()
            await asyncio.wait([self._going])

    # The one that walks --------------------------------------------------------------------------

    def _wakes(self) -> None:
        self._woken.set()
        if not self._closing and (self._going is None or self._going.done()):
            self._going = asyncio.create_task(self._goes(), name="what ELA is learning from")

    async def _goes(self) -> None:
        """One after another, until nobody waits."""
        while self._waiting:
            self._woken.clear()
            now = self._clock.now()
            one = next(
                (one for one in self._waiting if one.after is None or one.after <= now), None
            )
            if one is not None:
                await self._does(one)
                continue
            soonest = min(one.after for one in self._waiting if one.after is not None)
            with contextlib.suppress(TimeoutError):
                left = (soonest - now).total_seconds()
                await asyncio.wait_for(self._woken.wait(), min(left, _SLEEPS))

    async def _does(self, one: _Errand) -> None:
        """Try one: then it goes again at an hour that is said, or it waits no more. **Whatever
        breaks here breaks this one alone**, and its name is all that is kept of it: what it says
        may have a word of the person's."""
        task, born = one.task, tuple[str, ...]()
        self._running.add(task)
        try:
            stopped = (await self._repository.get(task)).state in TERMINAL_STATES
            weighed = await self._lessons.weighs(one.source)
            if not stopped and await self._room(weighed) is _Room.NOT_NOW:
                one.after = self._clock.now() + LOOKS_AGAIN
                return
            run = await self._runner.run(task)
            again = self._goes_again(one, run)
            if again is not None:
                one.task = await self._learns(one.source, one.attempt + 1)
                one.attempt, one.after = one.attempt + 1, self._clock.now() + again
                return
            await self._ends(run)
            if run.outcome is RunOutcome.COMPLETED:
                born = _born_of(run)
        except Exception as error:
            await self._left(task, type(error).__name__)
        finally:
            self._running.discard(task)
        self._waiting.remove(one)
        await self._loses(one.source)
        for memory in born:
            await self._looks_over(memory)

    async def _looks_over(self, memory: str) -> None:
        """What was just learned, beside the older ones near it. No task is born where there are
        none, or where the month has no room **now**."""
        try:
            if await self._room(await self._overs.weighs(memory)) is not _Room.YES:
                return
            task = await self._born(MEMORY_SUPERSEDE, memory, 1, {"memory": memory}, OVERS)
        except Exception:
            return  # both stay, as if nobody had looked; a start ends what was half born
        self._running.add(task)
        try:
            await self._ends(await self._runner.run(task))
        except Exception as error:
            await self._left(task, type(error).__name__)
        finally:
            self._running.discard(task)

    async def _ends(self, run: Run) -> None:
        """A walk is over: it did what it had to, or its task is ended here."""
        if run.outcome is RunOutcome.COMPLETED:
            self._a_call_went()
        elif run.task.state not in TERMINAL_STATES:
            await self._left(run.task.id, run.outcome.value)

    def _goes_again(self, one: _Errand, run: Run) -> timedelta | None:
        """After how long another task is born for the same source; ``None`` when none is."""
        last = run.executions[-1] if run.executions else None
        if last is None:
            return None
        if last.refused is not None and last.refused.code is SpendingCode.OVER_CAP:
            return AGAIN_AFTER[0]  # the month filled up between the look and the reservation
        result = last.result
        never_left = (
            result is not None
            and result.error is not None
            and result.error.code in _NOBODY_THERE
            and result.usage is not None
            and not result.usage.sent
        )
        if not never_left or one.cut_off == len(AGAIN_AFTER):
            return None
        one.cut_off += 1
        return AGAIN_AFTER[one.cut_off - 1]

    def _a_call_went(self) -> None:
        """There is a connection: who waits for one does not wait for its minutes."""
        for one in self._waiting:
            if one.cut_off:
                one.after = None

    async def _left(self, task: TaskId, broke: str) -> None:
        """A walk that did not come to an end: its task is ended, and the step it left open is
        closed. Where not even that can be done, the next start does it."""
        with contextlib.suppress(Exception):
            if (await self._repository.get(task)).state not in TERMINAL_STATES:
                await self._engine.cancel(task, reason=f"ELA could not go on: {broke}")
            await self._runner.run(task)

    async def _loses(self, source: str) -> None:
        """Where not even this can be done, a start has none of the words all the same."""
        with contextlib.suppress(Exception):
            await self._lessons.loses(source)

    async def _room(self, weighed: WorstCases | ErrorMetadata) -> _Room:
        """Whether the month has room for this **and for a plan of the person's after it**. A call
        nobody can bound is let out by no gate: of this one the task says so, and a plan like that
        is none to leave room for."""
        now = self._clock.now()
        mine = await self._spending.foresee(weighed, now)
        if isinstance(mine, Refusal):
            unbounded = mine.code is SpendingCode.UNBOUNDED
            return _Room.NOBODY_KNOWS if unbounded else _Room.NOT_NOW
        plan = await self._spending.foresee(await self._a_plan(), now)
        if isinstance(plan, Refusal):
            return _Room.YES if plan.code is SpendingCode.UNBOUNDED else _Room.NOT_NOW
        fits = mine.worst.amount + plan.worst.amount <= plan.left
        return _Room.YES if fits else _Room.NOT_NOW

    # The task -------------------------------------------------------------------------------------

    async def _learns(self, source: str, attempt: int) -> TaskId:
        return await self._born(MEMORY_LEARN, source, attempt, {"source": source}, LEARNING)

    async def _born(
        self, capability: CapabilityId, about: str, attempt: int, ids: JsonMapping, goal: str
    ) -> TaskId:
        """The task of one time, with its plan: one step, one id in it, and every condition its
        verifier has."""
        spec = self._capabilities.get(capability)
        task = await self._engine.create_errand(spec.id, about=about, attempt=attempt, goal=goal)
        await self._engine.start_planning(task.id)
        step = TaskStep(
            id=StepId(uuid5(_NAMESPACE, f"{task.id}/step")),
            created_at=task.created_at,
            goal=goal,
            required_capabilities=(spec.id,),
            arguments=ids,
            risk=spec.risk,
            expected_result=_EXPECTED[goal],
            success_conditions=tuple(sorted(self._verifiers.get(spec.id).conditions)),
            requires_authorization=spec.requires_authorization,
        )
        plan = TaskPlan(
            id=PlanId(uuid5(_NAMESPACE, f"{task.id}/plan")),
            created_at=task.created_at,
            task_id=task.id,
            goal=goal,
            steps=(step,),
            author=PlanAuthor(by=PlanAuthorKind.ERRAND),
        )
        await self._engine.plan(task.id, plan)
        await self._engine.queue(task.id, reason="it waits for its turn")
        return task.id

    async def _about(self, task: Task) -> str:
        """The source of a task. One with no plan was cut at its birth: nobody learned from what it
        was about, and its own id says so."""
        try:
            plan = await self._repository.plan(task.id)
        except NotFoundError:
            return str(task.id)
        return str(plan.steps[0].arguments["source"])
