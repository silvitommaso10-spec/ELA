"""The room of the projects (M14.7, ADR 0084 §6): what makes a project go on, what stops it, and
what a restart finds. The Guardian, the runner, the tools and the verifiers are the real ones."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    NO_PROJECT,
    AuditEventType,
    CapabilityId,
    ChangeAsked,
    ErrorMetadata,
    LegBegan,
    LegEnded,
    LegNamed,
    LegTrade,
    ModelChosen,
    PlanApproved,
    PlanAuthorKind,
    PlanProposed,
    ProjectClosed,
    ProjectEvent,
    ProjectHalted,
    ProjectId,
    ProjectResumed,
    QuestionCause,
    RecordsForgotten,
    StageChecked,
    StagePictured,
    StageStopped,
    TaskId,
    TaskState,
)
from ela.executive.moves import FINE, TRIES, Needed, NeedsUser, Over, Rest, Wait
from ela.executive.notices import put_off
from ela.executive.projects import LOOK_AGAIN, RECORDS_KEPT
from ela.executive.standing import ProjectStanding, Unreadable
from ela.permissions.capabilities import PROJECT_CHECK, PROJECT_PLAN, PROJECT_WORK
from ela.ports import (
    BATTERY_LOW,
    DISK_FULL,
    FENCE_NOT_HELD,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    NOT_CLOSED,
    PROJECT_NOT_NOW,
    SESSION_BROKE,
    SESSION_STOPPED,
    AskedQuestion,
    FileDiff,
    FoundFolder,
    ProjectUnreadableError,
    Verdict,
)
from ela.testing.fakes import FakeLeg, FakeStop
from tests.executive.rig import (
    PHRASE,
    SAID,
    TOMMASO,
    Rig,
    asks,
    broke,
    done,
    end,
    judged,
    planned,
    rig,
    shows,
)
from tests.executive.told import question

LOW = ErrorMetadata(code=BATTERY_LOW, message="the battery is at 9 %")
FULL = ErrorMetadata(code=DISK_FULL, message="900 MB are free")
CLOSED = ProjectClosed(by=TOMMASO.id)
HALTED = ProjectHalted(by=TOMMASO.id)
RESUMED = ProjectResumed(by=TOMMASO.id)
ALL = (PROJECT_PLAN, PROJECT_WORK, PROJECT_CHECK)


def ended(facts: list[Any]) -> list[str | None]:
    return [one.code for one in facts if isinstance(one, LegEnded)]


# What makes it go on ----------------------------------------------------------------------------


async def test_a_project_is_born_of_a_sentence_and_does_nothing_until_the_model_is_chosen() -> None:
    this = rig()
    project = await this.born("/a/folder")
    await this.quiet()
    kept = await this.projects.get(project)
    assert (kept.phrase, kept.source) == (PHRASE, "/a/folder")
    assert await this.kinds(project) == []
    assert (await this.room.standing(project)).move == NeedsUser(Needed.MODEL)
    assert this.sessions.legs == [] and await this.legs_of(project) == []


async def test_a_planner_that_says_the_same_comes_in_by_the_same_door() -> None:
    this = rig()
    task = await this.task(PROJECT_PLAN, {"phrase": PHRASE})
    assert task.state is TaskState.COMPLETED
    (project,) = await this.projects.all()
    assert (project.phrase, project.task_id) == (PHRASE, task.id)
    await this.quiet()
    assert this.sessions.legs == []


async def test_a_project_that_is_not_born_is_said_so() -> None:
    this = rig()

    async def run(_: object) -> None:
        raise OSError("locked")

    this.room._runner = SimpleNamespace(run=run)  # type: ignore[assignment]  # noqa: SLF001
    said = await this.room.begin(PHRASE, None)
    assert isinstance(said, ErrorMetadata) and said.code == PROJECT_NOT_NOW
    assert "QUEUED, OSError" in said.message and PHRASE not in said.message
    assert await this.projects.all() == ()


async def test_the_whole_road_from_the_model_to_the_end() -> None:
    this = rig(planned(), done(), judged(), done("second"), judged())
    project = await this.chosen()
    assert await this.kinds(project) == [
        "MODEL_CHOSEN",
        "LEG_BEGAN",
        "COPY_MADE",
        "LEG_NAMED",
        "PLAN_PROPOSED",
        "LEG_ENDED",
        "NOTICED",
    ]
    assert (await this.room.standing(project)).move == NeedsUser(Needed.YES)
    await this.yes(project)
    question = await this.open_question()
    assert question.cause is QuestionCause.LOOK and "index.html" in question.text
    trades = [one.trade for one in this.sessions.legs]
    work, check = LegTrade.WORK, LegTrade.CHECK
    assert trades == [LegTrade.PLAN, work, check, work, check]
    assert len(this.sessions.checked) == 1, "a stage that is seen is not done until it is looked at"
    await this.answer(FINE)
    assert (await this.room.standing(project)).move == Over(Rest.DONE)
    assert len(this.sessions.checked) == 2
    await this.quiet()
    assert len(this.sessions.legs) == 5


async def test_every_leg_is_a_task_of_ela_s_that_names_the_project_and_nothing_else() -> None:
    this = rig(planned(), done(), judged(False), done(), judged(False))
    project = await this.agreed()
    legs = await this.legs_of(project)
    assert len(legs) == 5 and {one.state for one in legs} == {TaskState.COMPLETED}
    asked: list[CapabilityId] = []
    for one in legs:
        plan = await this.w.repository.plan(one.id)
        assert plan.author.by is PlanAuthorKind.ROOM
        (step,) = plan.steps
        assert dict(step.arguments) == {"project": str(project)}
        assert PHRASE not in f"{one.goal}{step.goal}{plan.goal}{step.expected_result}"
        asked.extend(step.required_capabilities)
    assert asked == [PROJECT_PLAN, PROJECT_WORK, PROJECT_CHECK, PROJECT_WORK, PROJECT_CHECK]
    decided = await this.rows(AuditEventType.PERMISSION_DECIDED)
    assert len(decided) == 6, "one decision of the Guardian for the birth, and one a leg"


async def test_no_row_of_the_audit_has_a_word_of_the_project() -> None:
    this = rig(planned(), broke(SESSION_BROKE, message="il file segreto"), done(), judged())
    await this.agreed()
    rows = "\n".join(one.model_dump_json() for one in await this.w.audit.read())
    for word in (PHRASE, SAID, "segreto", "Il conto", "Una pagina che conta", "criterion"):
        assert word not in rows, word


async def test_two_projects_go_together_and_each_one_thing_at_a_time() -> None:
    gate = asyncio.Event()
    this = rig(held=gate)
    one, two = await this.born(), await this.born()
    for project in (one, two, one):
        await this.says(project, ModelChosen(model="opus", by=TOMMASO.id))
    assert [leg.project for leg in this.sessions.legs] == [one, two]
    for project in (one, two):
        assert (await this.room.standing(project)).going is not None
    gate.set()
    await this.quiet()
    assert len({leg.project for leg in this.sessions.legs}) == 2


# What only the facts let begin ------------------------------------------------------------------


@pytest.mark.parametrize("capability", ALL)
async def test_no_plan_begins_a_leg_before_the_user_chose_the_model(
    capability: CapabilityId,
) -> None:
    this = rig()
    project = await this.born()
    task = await this.task(capability, {"project": str(project)})
    assert task.state is TaskState.FAILED
    assert this.sessions.legs == [] and this.sessions.opened == []
    assert await this.kinds(project) == []


async def test_no_plan_begins_the_work_before_the_yes_nor_the_check_before_the_work() -> None:
    this = rig(planned())
    project = await this.chosen()
    for capability in ALL:
        assert (await this.task(capability, {"project": str(project)})).state is TaskState.FAILED
    assert len(this.sessions.legs) == 1
    codes = [one.error and one.error.code for one in await this.rows(AuditEventType.TOOL_EXECUTED)]
    assert codes.count(PROJECT_NOT_NOW) == 3


async def test_a_plan_somebody_wrote_begins_only_the_leg_that_comes_next() -> None:
    """The positive control: the same task, when it is the turn of its trade."""
    this = rig(planned())
    this.wanting = LOW  # so that the room itself begins nothing
    project = await this.chosen()
    assert this.sessions.legs == []
    this.wanting = None
    for other in (PROJECT_WORK, PROJECT_CHECK):
        task = await this.task(other, {"project": str(project)})
        assert task.state is TaskState.FAILED and this.sessions.legs == []
    task = await this.task(PROJECT_PLAN, {"project": str(project)})
    assert task.state is TaskState.COMPLETED
    assert [one.trade for one in this.sessions.legs] == [LegTrade.PLAN]


async def test_a_yes_to_other_files_starts_no_work() -> None:
    this = rig(planned())
    project = await this.chosen()
    await this.says(project, PlanApproved(fingerprint="another", by=TOMMASO.id))
    assert (await this.task(PROJECT_WORK, {"project": str(project)})).state is TaskState.FAILED
    assert len(this.sessions.legs) == 1
    assert (await this.room.standing(project)).move == NeedsUser(Needed.YES)


async def test_a_project_nobody_made_has_no_leg() -> None:
    this = rig()
    task = await this.task(PROJECT_WORK, {"project": str(UUID(int=9))})
    assert task.state is TaskState.FAILED and this.sessions.legs == []
    assert not await this.room.written(ProjectId(UUID(int=9)), None)


# What stops it ----------------------------------------------------------------------------------


async def going() -> tuple[Rig, ProjectId]:
    """A project whose user said yes, and whose session of work waits for the test."""
    this = rig(planned(), done(), judged())
    project = await this.chosen()
    this.sessions.held = asyncio.Event()
    await this.yes(project)
    await this.until(lambda: len(this.sessions.legs) == 2)
    return this, project


async def test_the_user_stops_it_and_it_goes_on_from_the_same_session() -> None:
    this, project = await going()
    await this.says(project, HALTED)
    facts = await this.facts(project)
    assert ended(facts) == [None, SESSION_STOPPED]
    assert (await this.room.standing(project)).move == Over(Rest.HALTED)
    await this.later(hours=3)
    assert len(this.sessions.legs) == 2, "nothing begins by itself after a stop"
    this.sessions.held = None
    await this.says(project, RESUMED)
    assert this.sessions.legs[2].trade is LegTrade.WORK
    assert this.sessions.legs[2].resume == "session-1"


async def test_a_stop_of_the_task_of_a_leg_stops_the_project() -> None:
    """The task is where the user sees something going: stopping it stops what it is of."""
    this, project = await going()
    (leg,) = [one for one in await this.legs_of(project) if one.state is TaskState.EXECUTING]
    await this.w.engine.cancel(leg.id, reason="the user")
    await this.quiet()
    facts = await this.facts(project)
    assert ended(facts) == [None, SESSION_STOPPED]
    assert [type(one) for one in facts].count(ProjectHalted) == 1
    assert this.sessions.stopped[-1] == project
    assert len(this.sessions.legs) == 2


async def test_a_stop_of_the_task_of_a_leg_holds_when_ela_closes_right_after() -> None:
    """The user's word is a fact before anything is ended: a crash there does not lose it."""
    this, project = await going()
    (leg,) = [one for one in await this.legs_of(project) if one.state is TaskState.EXECUTING]
    kinds, stop = [], this.sessions.stop

    async def stopping(one: ProjectId) -> bool:
        kinds.append(await this.kinds(project))
        return await stop(one)

    this.sessions.stop = stopping  # type: ignore[method-assign]
    await this.w.engine.cancel(leg.id, reason="the user")
    await this.room.stopped()
    assert all("PROJECT_HALTED" in one for one in kinds[-1:])
    again = this.reborn(done(), judged())
    await again.room.at_start()
    await again.quiet()
    assert again.sessions.legs == []
    assert (await again.room.standing(project)).move == Over(Rest.HALTED)


async def test_a_stop_that_comes_while_the_ground_is_read_is_no_try_in_vain() -> None:
    this = rig(planned())
    project = await this.born()

    async def ground() -> None:
        if "PROJECT_HALTED" not in await this.kinds(project):
            await this.room._legs.note(project, HALTED, TOMMASO)  # noqa: SLF001

    this.room._ground = ground  # noqa: SLF001
    await this.says(project, ModelChosen(model="opus", by=TOMMASO.id))
    assert await this.kinds(project) == ["MODEL_CHOSEN", "PROJECT_HALTED"]


async def test_a_leg_whose_end_cannot_be_written_is_a_try_like_the_others() -> None:
    """Uncounted, it would begin again at once, and use up the user's plan with nobody told."""
    this = rig(*(broke(SESSION_BROKE, f"session-{one}") for one in range(TRIES + 3)))
    note = this.projects.note

    async def notes(event: ProjectEvent) -> None:
        if isinstance(event.fact, LegEnded) and event.fact.text:
            if len(this.sessions.legs) > TRIES:
                pytest.fail("it goes round for ever")
            raise ValueError("it cannot be kept")
        await note(event)

    this.projects.note = notes  # type: ignore[method-assign]
    project = await this.chosen()
    assert len(this.sessions.legs) == TRIES
    assert ended(await this.facts(project)) == [SESSION_BROKE] * TRIES
    assert (await this.open_question()).cause is QuestionCause.STUCK


async def test_a_question_of_ela_s_with_no_fact_is_asked_again_as_the_same_one() -> None:
    this = rig(planned(), done(), judged(), done("second"), judged())
    note, fails = this.projects.note, [True]

    async def notes(event: ProjectEvent) -> None:
        if isinstance(event.fact, StageStopped) and fails:
            fails.clear()
            raise ValueError("the disk is full")
        await note(event)

    this.projects.note = notes  # type: ignore[method-assign]
    project = await this.agreed()
    (lost,) = await this.questions.open()
    assert (await this.room.waiting()).questions == (), "an answer to it would close nothing"
    await this.later(minutes=1)
    (asked,) = (await this.room.waiting()).questions
    assert (asked.id, asked.cause) == (lost.id, QuestionCause.LOOK)
    await this.answer(FINE)
    assert (await this.room.standing(project)).move == Over(Rest.DONE)


async def test_where_a_project_stands_is_one_moment_of_it_though_a_fact_comes_meanwhile() -> None:
    """What it waits for and what happened to it were two reads, and between them ELA could stop
    and ask: the page of the project was then an error (the dry run of 2026-12-27)."""
    this = rig(planned(), done(), judged(), done("second"), judged())
    project = await this.agreed()
    now = await this.projects.events(project)
    (stopped,) = [at for at, one in enumerate(now) if isinstance(one.fact, StageStopped)]
    late = [now[:stopped]]

    async def events(one: ProjectId) -> tuple[ProjectEvent, ...]:
        return late.pop() if late else now

    this.projects.events = events  # type: ignore[method-assign]
    before = await this.room.standing(project)
    assert before.events == now[:stopped] and before.move != NeedsUser(Needed.ANSWER)
    assert put_off(before) is None
    after = await this.room.standing(project)
    assert after.events == now and after.move == NeedsUser(Needed.ANSWER)


async def test_a_change_ends_the_work_that_goes_and_makes_a_new_plan() -> None:
    this, project = await going()
    this.sessions.held = None
    await this.says(project, ChangeAsked(words="prima la pagina", by=TOMMASO.id))
    assert this.sessions.stopped == [project]
    last = this.sessions.legs[-1]
    assert last.trade is LegTrade.PLAN and "prima la pagina" in last.prompt


async def test_another_model_does_not_end_what_goes() -> None:
    this, project = await going()
    await this.says(project, ModelChosen(model="haiku", by=TOMMASO.id))
    assert this.sessions.stopped == [] and len(this.sessions.legs) == 2


async def test_a_closed_project_ends_and_after_thirty_days_has_no_record() -> None:
    this, project = await going()
    await this.says(project, CLOSED)
    assert (await this.room.standing(project)).move == Over(Rest.CLOSED)
    await this.later(days=29)
    assert this.sessions.forgotten == []
    await this.later(seconds=(RECORDS_KEPT - timedelta(days=29)).total_seconds())
    assert this.sessions.forgotten == [project]
    assert isinstance((await this.facts(project))[-1], RecordsForgotten)
    again = this.reborn()
    await again.room.at_start()
    await again.later(days=1)
    assert again.sessions.forgotten == [], "once"


async def test_the_user_forgets_the_records_when_they_want() -> None:
    this = rig(planned())
    project = await this.chosen()
    assert await this.room.forget(project, TOMMASO) == 1
    row = (await this.rows(AuditEventType.PROJECT_CHANGED))[-1]
    assert row.actor == TOMMASO and row.payload["fact"] == "RECORDS_FORGOTTEN"


# Where the Mac is -------------------------------------------------------------------------------


async def test_what_the_mac_wants_for_is_said_and_makes_no_task_and_goes_by_itself() -> None:
    this = rig(planned())
    this.wanting = LOW
    project = await this.chosen()
    assert (await this.room.standing(project)).held == LOW
    await this.later(minutes=1)
    assert await this.legs_of(project) == []
    assert await this.kinds(project) == ["MODEL_CHOSEN", "NOTICED"]  # once, and not every minute
    this.wanting = None
    await this.later(minutes=1)
    assert (await this.room.standing(project)).held is None
    assert len(this.sessions.legs) == 1


@pytest.mark.parametrize("wanting", [LOW, FULL], ids=["battery", "disk"])
async def test_what_goes_down_under_a_leg_ends_it_with_the_work_put_away(
    wanting: ErrorMetadata,
) -> None:
    this, project = await going()
    this.wanting = wanting
    await this.later(minutes=1)
    facts = await this.facts(project)
    assert ended(facts) == [None, wanting.code]
    # One gesture, and a short one: the rest of the charge is the user's. The next leg takes out.
    assert this.sessions.away == [project] and project not in this.sessions.taken
    this.sessions.held, this.wanting = None, None
    await this.later(minutes=1)
    assert this.sessions.legs[2].resume == "session-1"


async def test_the_ground_is_read_again_where_the_leg_begins() -> None:
    """Between the decision of the room and the tool the Mac may have changed: no try is counted,
    because nothing began and nothing went wrong."""
    this = rig(planned())
    project = await this.born()
    readings = [None, LOW, LOW]

    async def ground() -> ErrorMetadata | None:
        return readings.pop(0) if readings else None

    this.room._ground = ground  # noqa: SLF001
    await this.says(project, ModelChosen(model="opus", by=TOMMASO.id))
    await this.later(minutes=1)
    facts = await this.facts(project)
    assert [one.number for one in facts if isinstance(one, LegBegan)] == [1]
    assert ended(facts) == [None]


# The waits --------------------------------------------------------------------------------------


async def test_a_window_that_is_used_up_waits_for_its_hour_and_goes_on_alone() -> None:
    this = rig()
    back = this.w.now + timedelta(hours=2)
    this = rig(broke(LIMITS_REACHED, "planner", returns_at=back), planned())
    project = await this.chosen()
    assert (await this.room.standing(project)).move == Wait(LIMITS_REACHED, back)
    await this.later(hours=1, minutes=59)
    assert len(this.sessions.legs) == 1
    await this.later(minutes=1)
    assert [one.resume for one in this.sessions.legs] == [None, "planner"]


async def test_a_login_that_ran_out_waits_for_a_new_one_and_looks_every_minute() -> None:
    this = rig(broke(LOGIN_EXPIRED, "planner"), planned())
    project = await this.chosen()
    await this.later(days=1)
    assert (await this.room.standing(project)).move == Wait(LOGIN_EXPIRED, None)
    this.sessions.login = this.w.now
    await this.later(seconds=LOOK_AGAIN.total_seconds())
    assert len(this.sessions.legs) == 2


async def test_a_mac_that_slept_goes_on_at_its_first_minute_and_a_nearer_wait_comes_first() -> None:
    this = rig()
    now = this.w.now
    this = rig(
        broke(LIMITS_REACHED, "a", returns_at=now + timedelta(hours=9)),
        broke(LIMITS_REACHED, "b", returns_at=now + timedelta(minutes=30)),
        planned(session="b"),
        planned(session="a"),
    )
    far, near = await this.chosen(), await this.chosen()
    await this.later(minutes=31)
    assert [one.project for one in this.sessions.legs] == [far, near, near]
    await this.later(hours=20)  # the lid was closed: one look, and everything that is due
    assert [one.project for one in this.sessions.legs] == [far, near, near, far]


# What goes wrong --------------------------------------------------------------------------------


@pytest.mark.parametrize("breaks", [True, False])
async def test_a_leg_whose_task_does_not_get_to_it_is_a_try_and_after_three_ela_asks(
    breaks: bool,
) -> None:
    """A database that is locked, a runner that places nothing: the child ends without a leg, and
    unwritten it would be tried for ever."""
    this = rig()
    project = await this.born()

    async def run(_: object) -> None:
        if breaks:
            raise OSError("the database was locked")

    this.room._runner = SimpleNamespace(run=run)  # type: ignore[assignment]  # noqa: SLF001
    await this.says(project, ModelChosen(model="opus", by=TOMMASO.id))
    facts = await this.facts(project)
    assert ended(facts) == [SESSION_BROKE] * TRIES
    said = [one for one in facts if isinstance(one, LegEnded)][0].message
    assert "QUEUED" in said and ("OSError" in said) is breaks
    question = await this.open_question()
    assert question.cause is QuestionCause.STUCK
    assert {one.state for one in await this.legs_of(project)} == {TaskState.CANCELLED}
    assert this.sessions.legs == []


async def test_a_database_that_breaks_is_shown_with_the_project_and_tried_again() -> None:
    this = rig(planned())
    project = await this.born()
    events = this.projects.events
    broken: list[bool] = [False]

    async def breaks(project_id: ProjectId) -> Any:
        if broken[0]:
            raise OSError("locked")
        return await events(project_id)

    this.projects.events = breaks  # type: ignore[method-assign]
    await this.room._legs.note(project, ModelChosen(model="opus", by=TOMMASO.id))  # noqa: SLF001
    broken[0] = True
    this.room.wake(project)
    await this.quiet()
    broken[0] = False
    held = (await this.room.standing(project)).held
    assert held is not None and (held.code, held.message) == (SESSION_BROKE, "OSError")
    await this.later(minutes=1)
    assert len(this.sessions.legs) == 1


async def test_a_mark_git_does_not_take_is_said_and_the_stage_is_not_done() -> None:
    this = rig(planned(), done(), judged())
    wrong = ErrorMetadata(code=SESSION_BROKE, message="git said no")
    marks, mark = [wrong], this.sessions.mark_checked

    async def marked(*what: Any) -> ErrorMetadata | None:
        return marks.pop() if marks else await mark(*what)

    this.sessions.mark_checked = marked  # type: ignore[method-assign]
    project = await this.agreed()
    assert (await this.room.standing(project)).held == wrong
    assert "STAGE_CLOSED" not in await this.kinds(project)
    await this.later(minutes=1)
    assert "STAGE_CLOSED" in await this.kinds(project)


# What a restart finds ---------------------------------------------------------------------------


async def test_a_leg_a_crash_cut_has_its_end_and_goes_on_from_its_session() -> None:
    """Nobody stops the first ELA: it is gone, with a leg halfway and its task still running."""
    this, project = await going()
    await this.room._legs.note(project, LegNamed(number=2, session_id="worker"))  # noqa: SLF001
    again = this.reborn(done(), judged())
    (cut,) = await again.room.close_orphans()
    assert (cut.state, cut.parent_id) == (
        TaskState.CANCELLED,
        (await this.projects.get(project)).task_id,
    )
    assert await again.room.at_start() == ()
    await again.quiet()
    facts = await again.facts(project)
    assert ended(facts)[:2] == [None, SESSION_STOPPED]
    assert again.sessions.legs[0].resume == "worker"
    assert await again.room.close_orphans() == (), "once"


async def test_what_a_session_asked_before_a_crash_is_of_its_leg() -> None:
    """Or a change of the roadmap would not answer it, and the project would wait for it."""
    this, project = await going()
    await this.room._legs.note(project, LegNamed(number=2, session_id="worker"))  # noqa: SLF001
    asked = [
        question(number, session=session).model_copy(update={"project_id": project})
        for number, session in ((1, "worker"), (2, "another"))
    ]
    for one in asked:
        await this.questions.add(one)
    again = this.reborn()
    await again.room.at_start()
    (cut,) = [one for one in await again.facts(project) if isinstance(one, LegEnded) and one.code]
    assert cut.asked == (asked[0].id,)


async def test_a_project_that_cannot_be_read_does_not_keep_ela_from_starting() -> None:
    this = rig(planned())
    broken, project = await this.born(), await this.born()
    events = this.projects.events

    async def reads(one: ProjectId) -> tuple[ProjectEvent, ...]:
        if one == broken:
            raise ValueError("a fact of a later ELA")
        return await events(one)

    this.projects.events = reads  # type: ignore[method-assign]
    again = this.reborn(planned())
    assert await again.room.at_start() == ()
    await again.says(project, ModelChosen(model="opus", by=TOMMASO.id))
    assert len(again.sessions.legs) == 1


@pytest.mark.parametrize("what", ["events", "of_project"])
async def test_a_project_that_cannot_be_read_hides_none_of_the_others(what: str) -> None:
    """The lists show the others, and name that one with what is wrong (decision 116)."""
    ask = AskedQuestion(QuestionCause.TO_BEGIN, "Quanti bicchieri?", ("6", "8"))
    this = rig(asks(ask, session="planner"), asks(ask, session="planner"))
    broken, project = await this.chosen(), await this.chosen()
    store: Any = this.projects if what == "events" else this.questions
    reads = getattr(store, what)

    async def but_one(one: ProjectId) -> Any:
        if one == broken:
            raise ValueError("a word of the project: segreto")
        return await reads(one)

    setattr(store, what, but_one)
    lost, stands = await this.room.all()
    assert isinstance(lost, Unreadable) and lost.project.id == broken
    assert "a newer ELA" in lost.why and "segreto" not in lost.why
    assert isinstance(stands, ProjectStanding) and stands.project.id == project
    waits = await this.room.waiting()
    assert [one.project_id for one in waits.questions] == [project]
    assert waits.unreadable == (lost,)
    with pytest.raises(ProjectUnreadableError, match="project.unreadable"):
        await this.room.standing(broken)


async def test_the_oldest_question_comes_first_whichever_project_is_older() -> None:
    first, second = (AskedQuestion(QuestionCause.TO_BEGIN, one, ()) for one in ("Una?", "Due?"))
    again = AskedQuestion(QuestionCause.TO_BEGIN, "E poi?", ())
    this = rig(asks(first, session="one"), asks(second, session="two"), asks(again, session="one"))
    older, younger = await this.chosen(), await this.chosen()
    await this.later(seconds=5)
    (asked,) = await this.questions.of_project(older)
    await this.questions.record_answer(
        asked.id, answer="sei", answered_by=TOMMASO.id, now=this.w.clock.now()
    )
    this.room.wake(older)
    await this.quiet()
    waits = (await this.room.waiting()).questions
    assert [(one.project_id, one.text) for one in waits] == [(younger, "Due?"), (older, "E poi?")]


async def test_the_fact_this_ela_does_not_know_is_named_by_its_kind() -> None:
    this = rig(planned())
    project = await this.born()

    async def later(one: ProjectId) -> tuple[ProjectEvent, ...]:
        fact = {"kind": "BELL_RANG", "words": "segreto"}
        row = {"id": UUID(int=5), "project_id": one, "at": this.w.clock.now(), "fact": fact}
        return (ProjectEvent.model_validate(row),)

    this.projects.events = later  # type: ignore[method-assign]
    (lost,) = await this.room.all()
    assert isinstance(lost, Unreadable) and lost.project.id == project
    assert "BELL_RANG" in lost.why and "segreto" not in lost.why


async def test_a_leg_does_not_begin_where_it_cannot_go_whoever_asks() -> None:
    """A plan somebody wrote does not go through the room: the tool asks the same things."""
    this = rig(planned())
    this.wanting = LOW
    project = await this.chosen()
    task = await this.task(PROJECT_PLAN, {"project": str(project)})
    assert task.state is TaskState.FAILED and "LEG_BEGAN" not in await this.kinds(project)
    this.wanting = None
    await this.room.stopped()
    ends = await this.room.leg(project, PROJECT_PLAN, FakeStop())
    assert isinstance(ends, ErrorMetadata) and ends.code == SESSION_STOPPED
    assert this.sessions.legs == [] and "LEG_BEGAN" not in await this.kinds(project)


async def test_a_leg_stopped_before_it_began_stops_the_project() -> None:
    this = rig(planned())
    project, run = await this.born(), this.w.runner.run

    async def first_stopped(task: TaskId) -> Any:
        await this.w.engine.cancel(task, reason="the user")
        return await run(task)

    this.room._runner = SimpleNamespace(run=first_stopped)  # type: ignore[assignment]  # noqa: SLF001
    await this.says(project, ModelChosen(model="opus", by=TOMMASO.id))
    assert await this.kinds(project) == ["MODEL_CHOSEN", "PROJECT_HALTED"]
    assert (await this.room.standing(project)).move == Over(Rest.HALTED)


async def test_of_two_reasons_to_end_a_leg_the_first_is_the_one() -> None:
    this, project = await going()
    this.wanting = LOW  # so that nothing begins again meanwhile
    end = this.room._end  # noqa: SLF001
    await asyncio.gather(end(project, LOW), end(project, FULL))
    await this.quiet()
    assert ended(await this.facts(project))[-1] == BATTERY_LOW


async def test_a_task_of_somebody_else_is_no_leg_of_a_project() -> None:
    this = rig()
    project = await this.born()
    parent = (await this.projects.get(project)).task_id
    bare = await this.w.engine.create_child(parent, key="leg/unplanned", goal="cut before its plan")
    planning = await this.w.engine.create_child(parent, key="planning", goal="a plan")
    other = await this.w.engine.create(this.w.intent())
    by_hand = await this.w.engine.create_child(parent, key="by hand", goal="a plan of the user's")
    await this.planned(by_hand, PROJECT_PLAN, {"project": str(project)})
    assert [one.id for one in await this.room.close_orphans()] == [bare.id]
    for one in (planning, other, by_hand):
        assert (await this.w.repository.get(one.id)).state is not TaskState.CANCELLED


async def test_what_is_still_alive_is_shown_by_its_name_and_tried_again_every_minute() -> None:
    this = rig(planned())
    project = await this.chosen()
    again = this.reborn(done(), judged())
    again.sessions.left = (project,)
    dies = asyncio.Event()

    async def stop(_: ProjectId) -> bool:
        return dies.is_set()

    again.sessions.stop = stop  # type: ignore[method-assign]
    assert await again.room.at_start() == (project,)
    await again.quiet()
    held = (await again.room.standing(project)).held
    assert held is not None and held.code == NOT_CLOSED
    await again.yes(project)
    await again.later(minutes=1)
    assert again.sessions.legs == [], "nothing begins beside what is still alive"
    dies.set()
    await again.later(minutes=1)
    assert len(again.sessions.legs) > 0


async def test_a_restart_goes_on_with_an_answer_that_came_while_ela_was_off() -> None:
    this = rig(planned(), done(), judged(), done("second"), judged())
    project = await this.agreed()
    question = await this.open_question()
    await this.questions.record_answer(
        question.id, answer="più grande", answered_by=TOMMASO.id, now=this.w.now
    )
    again = this.reborn()
    await again.room.at_start()
    await again.quiet()
    first = again.sessions.legs[0]
    assert (first.project, first.resume) == (project, "second") and "più grande" in first.prompt


# The end of ELA ---------------------------------------------------------------------------------


async def test_ela_closing_ends_the_leg_writes_its_end_and_begins_nothing() -> None:
    this, project = await going()
    await this.room.stopped()
    facts = await this.facts(project)
    assert ended(facts) == [None, SESSION_STOPPED]
    assert not isinstance(facts[-1], ProjectHalted), "it goes on at the next start"
    this.room.wake(project)
    await this.quiet()
    assert len(this.sessions.legs) == 2
    again = this.reborn(done(), judged())
    await again.room.at_start()
    await again.quiet()
    assert again.sessions.legs[0].trade is LegTrade.WORK


async def test_a_stand_in_that_ends_with_ela_is_not_a_fence_that_does_not_hold() -> None:
    """The signal comes a while before anybody closes the room, and stops the proof of the fence
    too: the user would find, at the next start, something to mend that was never broken."""
    this, project = await going()
    this.sessions.ends = [broke(FENCE_NOT_HELD, None)]
    held = this.sessions.held
    assert held is not None
    this.stopping.set()
    held.set()
    await this.quiet()
    assert ended(await this.facts(project)) == [None, SESSION_STOPPED]
    assert len(this.sessions.legs) == 2, "nothing begins from the signal on"
    await this.room.stopped()
    again = this.reborn(done(), judged())
    await again.room.at_start()
    await again.quiet()
    assert again.sessions.legs[0].trade is LegTrade.WORK


async def test_a_wait_does_not_outlive_ela_and_none_begins_while_it_closes() -> None:
    this = rig()
    back = this.w.now + timedelta(hours=3)
    this.sessions.ends = [planned(), broke(LIMITS_REACHED, returns_at=back)]
    project = await this.agreed()
    waiting = this.room._waiting  # noqa: SLF001
    assert waiting is not None and not waiting.done()
    await this.room.stopped()
    await this.quiet()
    assert waiting.cancelled()
    this.room._wait(project, this.w.now)  # noqa: SLF001
    assert this.room._waiting is waiting  # noqa: SLF001


async def test_ela_closing_ends_what_the_user_was_waiting_for() -> None:
    this = rig()
    project = await this.born("/a/folder")
    asked = asyncio.Event()

    async def models(_: ProjectId) -> tuple[()]:
        asked.set()
        assert await this.sessions._stopped(NO_PROJECT, asyncio.Event())  # noqa: SLF001
        return ()

    this.sessions.models = models  # type: ignore[method-assign]
    waiting = asyncio.ensure_future(this.room.models(project))
    await asked.wait()
    await this.room.stopped()
    assert await waiting == ()
    gone = (this.room.models(project), this.room.look(project), this.room.diff(project, whole=True))
    for after in gone:
        refused = await after
        assert isinstance(refused, ErrorMetadata) and refused.code == SESSION_STOPPED


# What the user looks at -------------------------------------------------------------------------


async def test_the_folder_the_models_and_the_diff_are_asked_of_the_machine() -> None:
    this = rig(planned())
    empty, project = await this.born(), await this.born("/a/folder")
    assert await this.room.look(empty) is None
    assert isinstance(await this.room.look(project), FoundFolder)
    assert await this.room.models(project) == this.sessions.offered
    assert await this.room.diff(project, whole=False) == ()


async def test_the_whole_diff_is_of_the_work_the_user_can_take() -> None:
    """Read before it is taken, it must be of that very commit, and not of what came after."""
    this = rig(planned(), done(), judged(), done("second"))
    project = await this.agreed()
    this.sessions.held = asyncio.Event()
    passed = (await this.last(project, StageChecked)).commit
    await this.room.diff(project, whole=True)
    await this.room.diff(project, whole=False)
    assert this.sessions.diffed[-2:] == [(passed, True), (None, False)]


async def test_there_is_no_whole_diff_until_something_passed() -> None:
    """The page calls it «up to the last work that passed its check»: work that passed nothing
    would be shown under that name."""
    no = FakeLeg(end("judge", verdict=Verdict(False, "manca il pulsante")))
    this = rig(planned(), done(), no)
    this.sessions.changes = (FileDiff(path="app.py", added=1, removed=0, text="+ciao"),)
    project = await this.agreed()
    assert not (await this.last(project, StageChecked)).passed
    before = len(this.sessions.diffed)
    assert await this.room.diff(project, whole=True) == ()
    assert len(this.sessions.diffed) == before, "the machine is not asked"
    assert await this.room.diff(project, whole=False) == this.sessions.changes  # the control


async def test_a_picture_is_there_only_for_the_project_it_was_taken_of() -> None:
    """Asked for by what it is: another project's, and a file nobody wrote as a picture, are not
    there, even where the machine has them."""
    this = rig(planned(), done(), judged(), shows("second", "index.html"), judged())
    project = await this.agreed()
    one = (await this.last(project, StagePictured)).pictures[0]
    assert await this.room.picture(project, one.digest) == this.sessions.files[one.digest]
    this.sessions.files["f" * 64] = b"in the folder, and in no fact"
    assert await this.room.picture(project, "f" * 64) is None
    other = await this.born()
    assert await this.room.picture(other, one.digest) is None
    this.sessions.files.clear()
    assert await this.room.picture(project, one.digest) is None, "the machine has it no more"


async def test_the_folder_is_the_user_s_again_once_there_is_a_copy() -> None:
    """A model chosen later does not ask again about a folder nobody will read any more."""
    this = rig(planned())
    this.sessions.making = asyncio.Event()
    project = await this.born("/a/folder")
    await this.says(project, ModelChosen(model="opus", by=TOMMASO.id, seen="seen"))
    meanwhile = asyncio.ensure_future(this.room.look(project))
    await this.quiet()
    this.sessions.making.set()
    assert await meanwhile is None, "asked while the copy was made"
    assert await this.room.look(project) is None


async def test_every_project_is_listed_as_it_was_born() -> None:
    this = rig()
    born = [await this.born(), await this.born()]
    assert [one.project.id for one in await this.room.all()] == born


async def test_a_stop_that_leaves_something_alive_is_never_shown_as_done() -> None:
    this = rig(planned())
    project = await this.chosen()
    dies = asyncio.Event()

    async def stop(_: ProjectId) -> bool:
        return dies.is_set()

    this.sessions.stop = stop  # type: ignore[method-assign]
    await this.room.take(project, ProjectHalted(by=TOMMASO.id), TOMMASO)
    held = (await this.room.standing(project)).held
    assert held is not None and held.code == NOT_CLOSED
    dies.set()
    await this.later(minutes=1)
    assert (await this.room.standing(project)).held is None


def test_a_room_is_bound_once() -> None:
    this = rig()
    with pytest.raises(RuntimeError, match="already"):
        this.room.bind(runner=this.w.runner, verifiers=this.w.verifiers)


async def test_who_did_a_thing_is_in_its_row() -> None:
    this = rig(planned())
    project = await this.agreed()
    rows = await this.rows(AuditEventType.PROJECT_CHANGED)
    who = {str(one.payload["fact"]): one.actor for one in rows}
    assert who["MODEL_CHOSEN"] == who["PLAN_APPROVED"] == TOMMASO
    assert who["PLAN_PROPOSED"].id == "executive.projects"
    assert (await this.last(project, PlanProposed)).fingerprint
