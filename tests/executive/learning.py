"""A memory, the ELA that learns from what its person says, and a provider the test holds (M15.4,
ADR 0088).

The engine, the executor, the runner, the gate of the month, the tool and the memory on its folder
are the real ones; the provider, the stores and the clock are the test's. Nothing waits for real
time: the walker is asked to look again, and the test goes on when it has nothing to do. **Every
wait has a ceiling and a message** (``tests/awaited.py``), and so has a walker that never lets go of
the loop, which no ceiling of the loop's could see.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

from ela.domain import (
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    ProviderRequest,
    ProviderResult,
    ProviderResultId,
    ProviderStatus,
    ProviderUsage,
    Task,
    TaskId,
    TaskState,
    WorstCase,
)
from ela.executive.errands import Errands
from ela.executive.planner import Planner
from ela.executive.spending import SpendingGate
from ela.permissions import memory_learn, memory_supersede, model_complete
from ela.ports import PROVIDER_UNREACHABLE, WorstCases
from ela.routing import DEFAULT_ROUTES
from ela.testing.fakes import FakeClock, FakeExecutionResultStore, FakeTaskRepository
from ela.tools import MODEL_COMPLETE, ModelCompleteTool, ModelCompleteVerifier
from ela.tools.memory import (
    LearnTool,
    LearnVerifier,
    MemoryReferences,
    SupersedeTool,
    SupersedeVerifier,
)
from tests.awaited import first
from tests.executive.money import both
from tests.executive.support import world
from tests.memory.support import answer, proposed
from tests.memory.test_without_a_yes import House, house
from tests.routing.support import routing_for

__all__ = ["CAP", "COST", "HERS", "SAID", "Learner", "Model", "learner"]

SAID: Final = "Non sopporto lo zafferanone, e il martedì ho ceramica."
HERS: Final = proposed("Non vuole lo zafferanone.", "Non sopporto lo zafferanone")
CAP: Final = Decimal("10")
COST: Final = Decimal("0.01")
"""The worst a call of this model can cost: one to learn, and one to plan."""


class Model:
    """Implements :class:`~ela.ports.ModelProvider`: answers what the test gave it, in order, and
    then that there is nothing to remember."""

    name = "fake"
    status = ProviderStatus.AVAILABLE

    def __init__(self, home: House) -> None:
        self._home = home
        self.requests: list[ProviderRequest] = []
        self.gives: list[Callable[[ProviderRequest], Awaitable[ProviderResult]]] = []
        self.worst: WorstCases | ErrorMetadata = both(
            WorstCase(
                amount=COST, currency="USD", model="fake", input_tokens=1000, output_tokens=100
            )
        )

    async def worst_case(self, request: ProviderRequest) -> WorstCases | ErrorMetadata:
        return self.worst

    async def complete(self, request: ProviderRequest) -> ProviderResult:
        self.requests.append(request)
        if self.gives:
            return await self.gives.pop(0)(request)
        return self.result(request, answer())

    def result(
        self, request: ProviderRequest, output: str = "", *, sent: bool = True, **more: Any
    ) -> ProviderResult:
        spent = COST / 2 if sent else None
        return ProviderResult(
            id=ProviderResultId(self._home.ids.new_uuid()),
            created_at=self._home.clock.now(),
            request_id=request.id,
            provider=self.name,
            model="fake-model",
            output=output,
            usage=ProviderUsage(
                input_tokens=900 if sent else 0,
                output_tokens=50 if sent else 0,
                cost=spent,
                currency=None if spent is None else "USD",
                sent=sent,
            ),
            **({"finish_reason": "end_turn"} | more),
        )

    # What the test gives it ---------------------------------------------------------------------

    def says(self, output: str, **more: Any) -> None:
        async def give(request: ProviderRequest) -> ProviderResult:
            return self.result(request, output, **more)

        self.gives.append(give)

    def fails(self, code: str, message: str = "it says no", *, sent: bool = True) -> None:
        error = ErrorMetadata(code=code, message=message)
        self.says("", sent=sent, error=error, finish_reason="error")

    def has_no_network(self, times: int = 1, code: str = PROVIDER_UNREACHABLE) -> None:
        for _ in range(times):
            self.fails(code, sent=False)

    def waits_then(self, does: Callable[[], Awaitable[object]], output: str) -> None:
        """Before it answers, something else happens."""

        async def give(request: ProviderRequest) -> ProviderResult:
            await does()
            return self.result(request, output)

        self.gives.append(give)


class _Patient:
    """The clock of the walker, which reads it once at every turn of its own. **One that reads it
    again and again, and never lets the loop turn**, would hold the test for ever: here it falls,
    and says so."""

    MOST: Final = 1000

    def __init__(self, clock: FakeClock) -> None:
        self._clock, self._read = clock, 0

    def now(self) -> datetime:
        if self._read == 0:
            asyncio.get_running_loop().call_soon(self._turned)
        self._read += 1
        assert self._read < self.MOST, "who walks the tasks never lets go of the loop"
        return self._clock.now()

    def _turned(self) -> None:
        self._read = 0


class Learner:
    """One ELA, with the memory of ``home``."""

    def __init__(self, home: House, cap: Decimal | None, **stores: Any) -> None:
        self.home, self.clock = home, home.clock
        self.model = Model(home)
        router, providers = routing_for(self.model)
        self.results = stores.get("results") or FakeExecutionResultStore()
        self.repository = stores.get("repository") or FakeTaskRepository()
        given = (router, providers, home.clock, home.ids)
        self.learn = LearnTool(home.learning, *given)
        self.supersede = SupersedeTool(home.learning, *given)
        self.world = world(
            catalogue=(memory_learn(), memory_supersede(), model_complete()),
            tools=(ModelCompleteTool(*given), self.learn, self.supersede),
            verifiers=(
                ModelCompleteVerifier(router),
                LearnVerifier(home.room.presences),
                SupersedeVerifier(home.room.presences),
            ),
            results=self.results,
            repository=self.repository,
            clock=home.clock,
            ids=home.ids,
            spending=SpendingGate(self.results, cap),
            references=MemoryReferences(home.learning),
        )
        self.planner = Planner(
            engine=self.world.engine,
            runner=self.world.runner,
            repository=self.repository,
            results=self.results,
            approvals=self.world.approvals,
            capabilities=self.world.registry,
            tools=self.world.tools,
            verifiers=self.world.verifiers,
            router=router,
            task_types=tuple(sorted(DEFAULT_ROUTES)),
        )
        self.running: set[TaskId] = set()
        self.errands = Errands(
            engine=self.world.engine,
            runner=self.world.runner,
            repository=self.repository,
            capabilities=self.world.registry,
            verifiers=self.world.verifiers,
            spending=SpendingGate(self.results, cap),
            lessons=self.learn,
            overs=self.supersede,
            a_plan=self.planner.worst_case,
            running=self.running,
            clock=_Patient(home.clock),
        )

    async def says(self, text: str = SAID) -> str:
        """The person says it, and ELA begins to learn from it: the id of what was said."""
        source = await self.home.learning.hears(text)
        await self.errands.learn(source)
        return source

    async def until(self, what: str, seen: Callable[[], object]) -> None:
        """Until ``seen`` is true, which the message calls ``what``."""

        async def comes() -> None:
            while not seen():
                await asyncio.sleep(0)

        await first(comes(), what)

    async def rests(self) -> None:
        """Until the walker has nothing it can do now. One that broke says what broke it."""

        def nothing_to_do() -> bool:
            going = self.errands._going
            return (
                going is None
                or going.done()
                or any(not one.done() for one in self.errands._woken._waiters)
            )

        await self.until("who walks the tasks of ELA's own has nothing it can do", nothing_to_do)
        going = self.errands._going
        if going is not None and going.done() and not going.cancelled():
            going.result()

    async def stops(self) -> None:
        """ELA is closing."""
        await first(self.errands.stopped(), "who walks the tasks of ELA's own has stopped")

    async def later(self, by: timedelta) -> None:
        """Time goes by, and the walker looks at the clock."""
        self.clock.advance(by)
        self.errands._wakes()
        await self.rests()

    async def learns(self, text: str = SAID, *given: dict[str, Any]) -> str:
        """Say it, and wait for the end of it."""
        self.model.says(answer(*given or (HERS,)))
        source = await self.says(text)
        await self.rests()
        return source

    async def spends(self, amount: Decimal) -> None:
        """Another call of this month has its place in it."""
        worst = WorstCase(
            amount=amount, currency="USD", model="other", input_tokens=1, output_tokens=1
        )
        await self.results.add(
            ExecutionResult(
                id=ExecutionId(self.home.ids.new_uuid()),
                created_at=self.clock.now(),
                capability_id=MODEL_COMPLETE,
                status=ExecutionStatus.STARTED,
                worst_case=worst,
            )
        )

    async def tasks(self) -> list[Task]:
        """Those ELA gave itself, in the order they were born."""
        every = await self.repository.tasks(errands=True)
        return sorted((one for one in every if one.errand), key=lambda one: one.created_at)

    async def states(self) -> list[TaskState]:
        return [one.state for one in await self.tasks()]


@asynccontextmanager
async def learner(
    root: Path, *, cap: Decimal | None = CAP, yes: bool = True, **stores: Any
) -> AsyncIterator[Learner]:
    async with house(root) as home:
        if yes:
            await home.says_yes()
        one = Learner(home, cap, **stores)
        try:
            yield one
        finally:
            await one.stops()
