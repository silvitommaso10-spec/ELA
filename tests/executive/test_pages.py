"""The room of the pages a task keeps between two of its steps (M13.10, ADR 0065 §3).

One page per task, kept only when the step right after the one that leaves it continues, handed
to that step on the same browser, and closed by the room alone: when the task ends, when the same
task opens another page, when what the task waits for is over — the question, then the grant —,
and never by the room at ELA's stop, where the browsers close their own pages.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Final
from uuid import UUID

import pytest

from ela.domain import (
    Approval,
    ApprovalId,
    ApprovalStatus,
    AssignmentId,
    Authorization,
    AuthorizationId,
    CapabilityId,
    DeviceId,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    RiskLevel,
    StepId,
    Task,
    TaskId,
    TaskPlan,
    TaskState,
    TaskStep,
)
from ela.executive.pages import TENURE_CAP, WATCH_SECONDS, PageRoom
from ela.ports import CONTINUES, WaitingPage
from ela.testing.fakes import (
    FakeApprovalStore,
    FakeAuthorizationStore,
    FakeBrowser,
    FakeClock,
    FakeStop,
    FakeTaskRepository,
)

ACT = CapabilityId("browser.act")
READ = CapabilityId("browser.read")
FIRST, SECOND, THIRD = (StepId(UUID(int=n)) for n in (101, 102, 103))
YES: Final = timedelta(minutes=25)
"""How long a yes lasts from its answer here: not the default hour, so that a room that read a
duration of its own is seen."""
INSTANT: Final = timedelta(microseconds=1)


def step(number: StepId, capability: CapabilityId, *, continues: bool = False) -> TaskStep:
    arguments: dict[str, object] = {"site": "sito.example", "purpose": "una prova"}
    if continues:
        arguments[CONTINUES] = True
    else:
        arguments["path"] = "/"
    return TaskStep(
        id=number,
        created_at=FakeClock().now(),
        goal="un passo",
        required_capabilities=(capability,),
        arguments=arguments,
        risk=RiskLevel.HIGH if capability == ACT else RiskLevel.LOW,
        expected_result="fatto",
        requires_authorization=capability == ACT,
    )


@dataclass
class World:
    """The room over the fakes of the three stores it reads, a browser, and the two stops."""

    clock: FakeClock = field(default_factory=FakeClock)
    repository: FakeTaskRepository = field(default_factory=FakeTaskRepository)
    approvals: FakeApprovalStore = field(default_factory=FakeApprovalStore)
    authorizations: FakeAuthorizationStore = field(default_factory=FakeAuthorizationStore)
    browser: FakeBrowser = field(default_factory=FakeBrowser)
    ends: dict[TaskId, asyncio.Event] = field(default_factory=dict)
    stopping: asyncio.Event = field(default_factory=asyncio.Event)
    waited: list[float] = field(default_factory=list)
    ticking: bool = False
    """``False``: a wait is over when the test sets :attr:`minute`, and the clock does not move by
    itself. ``True``: every wait is over at once, and the clock has moved by what was waited."""
    minute: asyncio.Event = field(default_factory=asyncio.Event)
    room: PageRoom = field(init=False)

    def __post_init__(self) -> None:
        self.room = PageRoom(
            repository=self.repository,
            approvals=self.approvals,
            authorizations=self.authorizations,
            ends=lambda task: self.ends.setdefault(task, asyncio.Event()),
            stopping=self.stopping,
            clock=self.clock,
            authorization_ttl=YES,
            wait=self.wait,
        )

    async def wait(self, seconds: float) -> None:
        self.waited.append(seconds)
        if not self.ticking:
            await self.minute.wait()
            self.minute.clear()
            return
        self.clock.advance(timedelta(seconds=seconds))
        await asyncio.sleep(0)

    async def task(self, number: int, *steps: TaskStep) -> TaskId:
        task = Task(
            id=TaskId(UUID(int=number)),
            created_at=self.clock.now(),
            goal="una prova",
            state=TaskState.EXECUTING,
        )
        await self.repository.add(task)
        await self.repository.add_plan(
            TaskPlan(
                id=PlanId(UUID(int=1000 + number)),
                created_at=self.clock.now(),
                task_id=task.id,
                goal=task.goal,
                steps=steps,
                author=PlanAuthor(by=PlanAuthorKind.HAND),
            )
        )
        return task.id

    async def page(self) -> str:
        return (await self.browser.open("https://sito.example/", lambda url: True, FakeStop())).page

    async def asked(
        self, task: TaskId, number: StepId, status: ApprovalStatus, *, seconds: int = 3600
    ) -> Approval:
        approval = Approval(
            id=ApprovalId(UUID(int=500 + len(await self.approvals.for_task(task)))),
            created_at=self.clock.now(),
            task_id=task,
            step_id=number,
            capability_id=ACT,
            prompt="posso?",
            status=ApprovalStatus.PENDING,
            expires_at=self.clock.now() + timedelta(seconds=seconds),
        )
        await self.approvals.add(approval)
        if status is ApprovalStatus.PENDING:
            return approval
        return await self.approvals.respond(
            approval.id, status=status, responded_by="tommaso", now=self.clock.now()
        )

    async def yes(self, approval: Approval) -> datetime:
        """Tommaso's yes to ``approval``, now: the instant of the answer."""
        now = self.clock.now()
        await self.approvals.respond(
            approval.id, status=ApprovalStatus.GRANTED, responded_by="tommaso", now=now
        )
        return now

    async def granted(
        self, task: TaskId, number: StepId, *, seconds: int, approval: Approval | None = None
    ) -> Authorization:
        """The grant of a yes — of ``approval``, or of the last question of the step —, as the
        executor writes it at the run after the yes: its ``approval_id`` is the question's
        (M13.10c: the room reads the grant of the question, and no other)."""
        if approval is None:
            asked = [one for one in await self.approvals.for_task(task) if one.step_id == number]
            approval = max(asked, key=lambda one: one.created_at)
        grant = Authorization(
            id=AuthorizationId(UUID(int=900 + len(await self.authorizations.for_capability(ACT)))),
            created_at=self.clock.now(),
            capability_id=ACT,
            granted_by="tommaso",
            task_id=task,
            step_id=number,
            approval_id=approval.id,
            expires_at=self.clock.now() + timedelta(seconds=seconds),
            max_uses=1,
        )
        await self.authorizations.grant(grant)
        return grant


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.stopping.set()


async def settled() -> None:
    """Let the room's own watch run what it can, with no clock involved."""
    for _ in range(20):
        await asyncio.sleep(0)


# ----------------------------------------------------------------------------------------
# What is kept, and for whom
# ----------------------------------------------------------------------------------------


async def test_a_page_is_kept_when_the_step_right_after_continues_and_held_on_its_browser(
    world: World,
) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    page = await world.page()

    kept = await world.room.leave(task, FIRST, page, world.browser, profile=False)

    assert kept is True
    assert world.browser.holding == [page]
    assert world.browser.closed == []


@pytest.mark.parametrize(
    "steps",
    [
        (step(FIRST, READ), step(SECOND, ACT)),
        (step(FIRST, READ),),
        (step(FIRST, READ), step(SECOND, READ), step(THIRD, ACT, continues=True)),
    ],
    ids=["the-next-opens-its-own", "the-last-step", "a-later-step-continues"],
)
async def test_a_page_is_not_kept_unless_the_step_right_after_continues(
    world: World, steps: tuple[TaskStep, ...]
) -> None:
    """The page goes to the step right after, and to no later one: a step in between that opens
    its own page would find the profile held by a page nobody will take."""
    task = await world.task(1, *steps)
    page = await world.page()

    assert await world.room.leave(task, FIRST, page, world.browser, profile=False) is False
    assert world.browser.holding == []
    assert await world.room.waiting() == ()


async def test_the_page_is_handed_to_the_step_that_continues_once_and_no_longer_kept(
    world: World,
) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)

    assert await world.room.take(task, world.browser) == page
    assert await world.room.take(task, world.browser) is None
    assert await world.room.waiting() == ()
    assert world.browser.closed == [], "the step that took it uses it, and closes it"


async def test_a_page_of_the_other_browser_is_closed_and_not_handed_over(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)

    assert await world.room.take(task, FakeBrowser()) is None
    assert world.browser.closed == [page]


async def test_where_says_the_address_of_the_page_kept_on_that_browser_and_nothing_else(
    world: World,
) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    world.browser.moves["resume"] = "https://sito.example/dopo?segreto=1"
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)

    assert await world.room.where(task, world.browser) == "https://sito.example/"
    assert await world.room.where(task, FakeBrowser()) is None
    assert await world.room.where(TaskId(UUID(int=2)), world.browser) is None
    assert world.browser.holding == [page] and world.browser.closed == []


async def test_the_same_task_opening_another_page_closes_the_one_it_keeps(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)

    await world.room.release(task)

    assert world.browser.closed == [page]
    assert await world.room.take(task, world.browser) is None


async def test_a_task_keeps_one_page_and_a_second_one_closes_the_first(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    first, second = await world.page(), await world.page()
    await world.room.leave(task, FIRST, first, world.browser, profile=False)

    await world.room.leave(task, FIRST, second, world.browser, profile=False)

    assert world.browser.closed == [first]
    assert await world.room.take(task, world.browser) == second


async def test_two_tasks_with_the_same_plan_never_have_the_same_page(world: World) -> None:
    """The key is the task: two tasks whose plans have the same steps — the same ids, written by
    the same hand — each find their own page, and one that kept none finds none."""
    plan = (step(FIRST, READ), step(SECOND, ACT, continues=True))
    one, other, third = (
        await world.task(1, *plan),
        await world.task(2, *plan),
        await world.task(3, *plan),
    )
    mine, yours = await world.page(), await world.page()
    await world.room.leave(one, FIRST, mine, world.browser, profile=False)
    await world.room.leave(other, FIRST, yours, world.browser, profile=False)

    assert await world.room.take(third, world.browser) is None
    assert await world.room.take(other, world.browser) == yours
    assert await world.room.take(one, world.browser) == mine


# ----------------------------------------------------------------------------------------
# Who closes it, and when
# ----------------------------------------------------------------------------------------


async def test_the_end_of_the_task_closes_the_page_with_nobody_calling(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()
    assert world.browser.closed == []

    world.ends[task].set()
    await settled()

    assert world.browser.closed == [page]
    assert await world.room.waiting() == ()


async def test_at_ela_s_stop_the_room_closes_nothing_and_forgets(world: World) -> None:
    """The browsers close every page at the stop (ADR 0038 §11): a room that closed them too
    would be a second closer of the same page."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)

    world.stopping.set()
    await settled()
    await world.room.stopped()

    assert world.browser.closed == []
    assert await world.room.waiting() == ()
    assert await world.room.take(task, world.browser) is None


async def test_a_question_that_expires_closes_the_page_at_its_time_and_not_before(
    world: World,
) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    asked = await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=90)
    page = await world.page()
    world.ticking = True

    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    assert world.browser.closed == [page]
    assert asked.expires_at is not None and world.clock.now() >= asked.expires_at
    assert world.waited == [WATCH_SECONDS, 30], "a minute at a time, then what was left"


async def test_the_clock_says_when_and_not_the_time_of_the_loop(world: World) -> None:
    """A machine that slept: the clock moved by a night while the loop waited one minute. The
    page is closed at the end of that minute, whatever the loop counted."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=3600)
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()
    assert world.waited == [WATCH_SECONDS] and world.browser.closed == []

    world.clock.advance(timedelta(hours=8))
    world.minute.set()
    await settled()

    assert world.browser.closed == [page]
    assert world.waited == [WATCH_SECONDS], "one minute of the loop, and a night of the clock"


async def test_after_the_yes_the_page_lives_as_long_as_the_grant(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.asked(task, SECOND, ApprovalStatus.GRANTED, seconds=60)
    grant = await world.granted(task, SECOND, seconds=600)
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)

    assert await world.room.waiting() == (
        WaitingPage(task=task, profile=False, until=grant.expires_at),
    )


async def test_a_grant_that_expires_closes_the_page(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.asked(task, SECOND, ApprovalStatus.GRANTED)
    grant = await world.granted(task, SECOND, seconds=120)
    page = await world.page()
    world.ticking = True

    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    assert world.browser.closed == [page]
    assert grant.expires_at is not None and world.clock.now() >= grant.expires_at


async def test_a_no_closes_the_page_at_once(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.asked(task, SECOND, ApprovalStatus.REJECTED)
    page = await world.page()

    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    assert world.browser.closed == [page]
    assert world.waited == [], "nothing is waited for"


async def test_a_yes_not_spent_yet_keeps_the_page_until_the_yes_ends(world: World) -> None:
    """**M13.10c** (answer 319; the adversary of S4 rewritten, 2): the grant of a yes is born at
    the run after the yes, and between ``ela task approve`` and ``ela task run`` there is none.
    Until M13.10c the room read that as «the grant is gone» and closed the page — the test of this
    name said ``test_a_yes_whose_grant_is_gone_closes_the_page`` and asserted it as wanted, against
    ADR 0065 §3 («after the yes, the grant until the step runs»).

    **Rewritten on 2026-12-28** (decision 377): it said «until its question expires», a day, and
    since M4.3b (ADR 0090) the yes lasts :data:`YES` from the answer, whenever the run comes."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    asked = await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=86_400)
    world.clock.advance(timedelta(minutes=10))  # it is the answer that starts it, not the question
    answered = await world.yes(asked)
    page = await world.page()

    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    assert world.browser.closed == []
    assert await world.room.waiting() == (
        WaitingPage(task=task, profile=False, until=answered + YES),
    )


async def test_a_yes_not_spent_closes_the_page_at_its_last_instant_and_not_before(
    world: World,
) -> None:
    """The bound is the Guardian's, closed: an instant before the end the yes is good and the page
    is there, at the end the yes is over and the page is closed — a day before its question would
    have expired (rewritten on 2026-12-28, decision 377)."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.yes(await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=86_400))
    page = await world.page()
    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    world.clock.advance(YES - INSTANT)
    world.minute.set()
    await settled()
    before = list(world.browser.closed)
    world.clock.advance(INSTANT)
    world.minute.set()
    await settled()

    assert before == []
    assert world.waited == [WATCH_SECONDS, INSTANT.total_seconds()]
    assert world.browser.closed == [page]


async def test_a_yes_in_the_last_minute_of_its_question_keeps_the_page_past_the_question(
    world: World,
) -> None:
    """The other way round: the yes lasts from its answer, and a question about to expire does not
    shorten it — the step may still run, on the page it was asked about."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    asked = await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=600)
    world.clock.advance(timedelta(seconds=599))
    answered = await world.yes(asked)
    page = await world.page()

    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    assert asked.expires_at is not None and answered + YES > asked.expires_at
    assert await world.room.waiting() == (
        WaitingPage(task=task, profile=False, until=answered + YES),
    )


async def test_a_yes_whose_grant_is_revoked_closes_the_page(world: World) -> None:
    """The other half: a grant that is there and revoked is over — «not born» is a question with
    no grant at all, never one whose grant was taken back."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.asked(task, SECOND, ApprovalStatus.GRANTED, seconds=600)
    grant = await world.granted(task, SECOND, seconds=600)
    await world.authorizations.revoke(grant.id, at=world.clock.now())
    page = await world.page()

    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    assert world.browser.closed == [page]


async def test_a_second_question_counts_its_own_grant_and_not_the_first_one_s(
    world: World,
) -> None:
    """The grant of the last question, never the grant of the step: a first yes whose grant was
    spent and is near its end does not close the page a second yes, not spent yet, keeps."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    first = await world.asked(task, SECOND, ApprovalStatus.GRANTED, seconds=600)
    await world.granted(task, SECOND, seconds=30, approval=first)
    world.clock.advance(timedelta(seconds=1))
    second = await world.asked(task, SECOND, ApprovalStatus.GRANTED, seconds=3600)
    page = await world.page()

    await world.room.leave(task, FIRST, page, world.browser, profile=False)
    await settled()

    assert second.responded_at is not None
    assert await world.room.waiting() == (
        WaitingPage(task=task, profile=False, until=second.responded_at + YES),
    )


async def test_a_task_that_waits_for_nothing_that_ends_keeps_its_page_until_it_ends(
    world: World,
) -> None:
    """No question asked yet — the step that continues asks none, or the run has not reached it
    —: nothing ends but the task, and the status says so with ``None``."""
    task = await world.task(1, step(FIRST, ACT), step(SECOND, READ, continues=True))
    page = await world.page()

    await world.room.leave(task, FIRST, page, world.browser, profile=True)
    await settled()

    assert await world.room.waiting() == (WaitingPage(task=task, profile=True, until=None),)
    assert world.waited == [WATCH_SECONDS] and world.browser.closed == []


def test_the_watch_looks_once_a_minute() -> None:
    assert WATCH_SECONDS == 60


async def test_a_step_the_plan_does_not_have_leaves_nothing_kept(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    page = await world.page()

    assert await world.room.leave(task, THIRD, page, world.browser, profile=False) is False
    assert world.browser.holding == []


async def test_a_grant_that_never_expires_keeps_the_page_until_the_task_ends(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    answered = await world.asked(task, SECOND, ApprovalStatus.GRANTED)
    lasting = Authorization(
        id=AuthorizationId(UUID(int=901)),
        created_at=world.clock.now(),
        capability_id=ACT,
        granted_by="tommaso",
        approval_id=answered.id,
        task_id=task,
        step_id=SECOND,
        expires_at=None,
        max_uses=1,
    )
    await world.authorizations.grant(lasting)
    page = await world.page()

    await world.room.leave(task, FIRST, page, world.browser, profile=False)

    assert await world.room.waiting() == (WaitingPage(task=task, profile=False, until=None),)


# ----------------------------------------------------------------------------------------
# The pages held on a node (M13.11, S4; ADR 0082)
# ----------------------------------------------------------------------------------------

PC = DeviceId(UUID(int=7001))
OTHER = DeviceId(UUID(int=7002))
LEFT = AssignmentId(UUID(int=8001))
PLACE = "sito.example/modulo"


async def held(world: World, task: TaskId, *, profile: bool = False) -> datetime | None:
    return await world.room.hold(
        task, FIRST, machine=PC, assignment=LEFT, place=PLACE, profile=profile
    )


async def test_a_page_held_on_a_node_is_kept_when_the_step_after_continues(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))

    end = await held(world, task)

    assert end == world.clock.now() + TENURE_CAP, "no question yet: the cap from the acceptance"
    assert await world.room.keeps(task) and await world.room.machine_of(task) == PC
    assert await world.room.place_on(task, PC) == PLACE
    assert await world.room.place_on(task, OTHER) is None
    assert await world.room.tenure(LEFT) == end
    assert await world.room.waiting() == (
        WaitingPage(task=task, profile=False, until=end, machine=PC),
    )


async def test_a_page_held_on_a_node_is_not_kept_unless_the_step_after_continues(
    world: World,
) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT))

    assert await held(world, task) is None
    assert not await world.room.keeps(task) and await world.room.tenure(LEFT) is None


async def test_the_end_named_is_the_question_s_when_it_comes_first(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    asked = await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=600)

    assert await held(world, task) == asked.expires_at


async def test_the_end_named_never_passes_the_cap(world: World) -> None:
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await held(world, task)
    world.clock.advance(TENURE_CAP - timedelta(seconds=10))
    await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=3600)

    assert await world.room.tenure(LEFT) == world.clock.now() + timedelta(seconds=10)


async def test_the_take_lets_the_tenure_go_and_hands_the_place(world: World) -> None:
    """Answer 318, the fifth end: the machine that holds the page takes the assignment of the step
    that continues, and the room lets it go — with no question, the place it held."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, READ, continues=True))
    await held(world, task)

    assert await world.room.taken(task, OTHER, None) is None, "another machine takes nothing"
    assert await world.room.taken(task, PC, None) == PLACE
    assert not await world.room.keeps(task) and await world.room.tenure(LEFT) is None


async def test_the_take_hands_what_the_question_showed(world: World) -> None:
    """Answer 320: the place of the order is what the question whose grant the assignment spent
    showed — ``ASKED``'s address —, read by the room."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await held(world, task)
    approval = Approval(
        id=ApprovalId(UUID(int=600)),
        created_at=world.clock.now(),
        task_id=task,
        step_id=SECOND,
        capability_id=ACT,
        prompt="posso?",
        status=ApprovalStatus.PENDING,
        expires_at=world.clock.now() + timedelta(hours=1),
        metadata={"asked": {"address": "sito.example/mostrato"}},
    )
    await world.approvals.add(approval)
    grant = await world.granted(task, SECOND, seconds=600, approval=approval)

    assert await world.room.taken(task, PC, grant.id) == "sito.example/mostrato"


async def test_the_announcement_of_a_node_forgets_its_pages_and_no_other(world: World) -> None:
    one = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    two = await world.task(2, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await held(world, one)
    await world.room.hold(
        two,
        FIRST,
        machine=OTHER,
        assignment=AssignmentId(UUID(int=8002)),
        place=PLACE,
        profile=False,
    )

    await world.room.forget(PC)

    assert not await world.room.keeps(one) and await world.room.machine_of(two) == OTHER


async def test_a_page_held_on_a_node_is_forgotten_and_never_closed_by_the_core(
    world: World,
) -> None:
    """The Core's browser does not hold the node's page: the end forgets it, a take by the Core's
    browser finds none, and a release closes nothing."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.asked(task, SECOND, ApprovalStatus.REJECTED)
    await held(world, task)
    await settled()

    assert not await world.room.keeps(task)
    assert world.browser.closed == []
    await held(world, task)
    assert await world.room.take(task, world.browser) is None
    await held(world, task)
    await world.room.release(task)
    assert world.browser.closed == []


async def test_the_end_of_the_task_forgets_a_page_held_on_a_node_and_closes_nothing(
    world: World,
) -> None:
    """**Rule 9 of the review** (answer 333), the end of the task — which is also where a step that
    continues ends up when it leaves ``PENDING`` for a final state before any take (296): a failed
    or cancelled step ends its task. The room forgets the tenure on the node, and the Core closes
    nothing: the node closes its page at the renewal's no."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await held(world, task)
    await settled()
    assert await world.room.machine_of(task) == PC

    world.ends[task].set()
    await settled()

    assert not await world.room.keeps(task)
    assert world.browser.closed == []
    assert await world.room.waiting() == ()


async def test_at_ela_s_stop_a_page_held_on_a_node_is_forgotten(world: World) -> None:
    """Rule 9, ELA's stop: the room forgets the node's tenure — the sign of the Core that stops
    tells the node to close its pages (``tests/node/test_held_pages.py``) —, and closes nothing."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await held(world, task)
    await settled()

    world.stopping.set()
    await settled()
    await world.room.stopped()

    assert not await world.room.keeps(task)
    assert world.browser.closed == []
    assert await world.room.waiting() == ()


async def test_a_tenure_whose_end_passed_is_over_at_the_renewal(world: World) -> None:
    """The renewal reads the end now, and does not wait for the watch's next minute."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=60)
    await held(world, task)
    world.clock.advance(timedelta(seconds=61))

    assert await world.room.tenure(LEFT) is None
    assert not await world.room.keeps(task)


async def test_after_the_yes_the_end_named_to_a_node_is_the_end_of_the_yes(world: World) -> None:
    """The same end on a node (M4.3b; decision 377): the renewal names it up to the last instant,
    and at the last instant the tenure is over."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    asked = await world.asked(task, SECOND, ApprovalStatus.PENDING, seconds=86_400)
    assert await held(world, task) == asked.expires_at
    answered = await world.yes(asked)

    world.clock.advance(YES - INSTANT)
    before = await world.room.tenure(LEFT), await world.room.ends_on(task, PC)
    world.clock.advance(INSTANT)

    assert before == (answered + YES, answered + YES)
    assert await world.room.ends_on(task, PC) is None
    assert await world.room.tenure(LEFT) is None
    assert not await world.room.keeps(task)


async def test_leaves_is_the_function_of_the_room(world: World) -> None:
    task = await world.task(
        1, step(FIRST, READ), step(SECOND, ACT, continues=True), step(THIRD, READ)
    )

    assert await world.room.leaves(task, FIRST)
    assert not await world.room.leaves(task, SECOND)


async def test_the_take_falls_back_on_the_place_held_when_no_question_showed_one(
    world: World,
) -> None:
    """A grant the room cannot find, a grant of a policy, a question that is gone: the place the
    room held — the same value by construction (the adversary after 322, 11)."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    policy = Authorization(
        id=AuthorizationId(UUID(int=950)),
        created_at=world.clock.now(),
        capability_id=ACT,
        granted_by="tommaso",
        expires_at=world.clock.now() + timedelta(hours=1),
    )
    await world.authorizations.grant(policy)
    orphan = Authorization(
        id=AuthorizationId(UUID(int=951)),
        created_at=world.clock.now(),
        capability_id=ACT,
        granted_by="tommaso",
        task_id=task,
        step_id=SECOND,
        approval_id=ApprovalId(UUID(int=699)),
        expires_at=world.clock.now() + timedelta(hours=1),
        max_uses=1,
    )
    await world.authorizations.grant(orphan)

    for authorization in (AuthorizationId(UUID(int=949)), policy.id, orphan.id):
        await held(world, task)
        assert await world.room.taken(task, PC, authorization) == PLACE


async def test_the_end_of_a_page_held_on_a_node_is_read_for_that_machine(world: World) -> None:
    """Point 3: the question of the step that continues there expires no later than this — and a
    task holding nothing, or on another machine, or past its end, has none."""
    task = await world.task(1, step(FIRST, READ), step(SECOND, ACT, continues=True))
    nothing = await world.task(2, step(FIRST, READ))

    end = await held(world, task)

    assert await world.room.ends_on(task, PC) == end
    assert await world.room.ends_on(task, OTHER) is None
    assert await world.room.ends_on(nothing, PC) is None
    world.clock.advance(TENURE_CAP)
    assert await world.room.ends_on(task, PC) is None
