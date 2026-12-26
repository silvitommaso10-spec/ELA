"""The room of the projects (M14.7, ADR 0083 §9): what a leg leaves behind, when an answer is told,
and what a restart finds. No process: the sessions are the fake's, one end a leg."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    AuditEvent,
    AuditEventType,
    ErrorMetadata,
    ProjectId,
    Question,
    QuestionCause,
    QuestionId,
)
from ela.executive.projects import INSTRUCTIONS, ProjectRoom, answers_told
from ela.ports import (
    COPY_NOT_MADE,
    LIMITS_REACHED,
    NOT_CLOSED,
    QUESTION_NOT_KEPT,
    RECORD_GONE,
    SESSION_BROKE,
    SESSION_STOPPED,
    AskedQuestion,
    KeepsQuestion,
    LegEnd,
    ProjectLeg,
    TakenWork,
)
from ela.testing.fakes import (
    FakeAuditLog,
    FakeClock,
    FakeIdGenerator,
    FakeLeg,
    FakeProjectSession,
    FakeQuestionStore,
)

PROJECT = ProjectId(UUID(int=700))
OTHER = ProjectId(UUID(int=701))
SECRET_WORDS = ("Di che colore?", "verde come il prato", "ho finito la pagina")
"""The question, the answer and the session's own words: none of them reaches the audit."""
COLOUR = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, SECRET_WORDS[0], ("rosso", "verde"))
TITLE = AskedQuestion(QuestionCause.PLAN_MUST_CHANGE, "E il titolo?", ())


def ended(
    *questions: AskedQuestion,
    session: str | None = "s-1",
    code: str | None = None,
    closed: bool = True,
) -> FakeLeg:
    error = None if code is None else ErrorMetadata(code=code, message="why")
    end = LegEnd(session, SECRET_WORDS[2], error, closed=closed, declared_cost="0.25")
    return FakeLeg(end, questions)


@dataclass
class Room:
    """A room over a store and an audit that outlive it, as the database outlives ELA."""

    sessions: FakeProjectSession = field(default_factory=FakeProjectSession)
    questions: FakeQuestionStore = field(default_factory=FakeQuestionStore)
    audit: FakeAuditLog = field(default_factory=FakeAuditLog)
    clock: FakeClock = field(default_factory=FakeClock)
    ids: FakeIdGenerator = field(default_factory=FakeIdGenerator)

    def __post_init__(self) -> None:
        self.room = ProjectRoom(
            sessions=self.sessions,
            questions=self.questions,
            audit=self.audit,
            clock=self.clock,
            ids=self.ids,
        )

    def again(self, *ends: FakeLeg) -> Room:
        """ELA after a restart: another room and other processes, the same database."""
        return Room(FakeProjectSession(ends), self.questions, self.audit, self.clock, self.ids)

    async def answer(self, one: Question, words: str = SECRET_WORDS[1]) -> bool:
        await self.questions.record_answer(
            one.id, answer=words, answered_by="tommaso", now=self.clock.now()
        )
        return await self.room.go_on(one.session_id)

    async def rows(self, kind: AuditEventType) -> list[AuditEvent]:
        return [one for one in await self.audit.read() if one.event_type is kind]

    async def legs_done(self, how_many: int) -> list[AuditEvent]:
        """The rows of the legs, once that many have been written."""
        async with asyncio.timeout(5):
            while len(rows := await self.rows(AuditEventType.PROJECT_SESSION_ENDED)) < how_many:
                await asyncio.sleep(0)
        for _ in range(5):  # what a leg does after its row, and a leg too many, would show here
            await asyncio.sleep(0)
        return rows


def room(*ends: FakeLeg, **how: Any) -> Room:
    return Room(FakeProjectSession(ends, **how))


async def begun(this: Room, project: ProjectId = PROJECT) -> None:
    assert await this.room.begin(project, "/a/repository", "make the page", "opus") is None


async def answered(this: Room, session_id: str, project: ProjectId = PROJECT) -> None:
    """A session of ``project`` whose question has its answer: a leg that starts. Two sessions of
    one project are what a record that is gone leaves."""
    one = _question("A?", "a").model_copy(
        update={
            **{"id": QuestionId(this.ids.new_uuid()), "session_id": session_id},
            **{"project_id": project, "answer": None, "answered_at": None, "answered_by": None},
        }
    )
    await this.questions.add(one)
    assert await this.answer(one) is True


async def test_a_project_begins_with_its_copy_and_then_its_first_leg() -> None:
    this = room(ended())
    await begun(this)
    (row,) = await this.legs_done(1)

    assert this.sessions.opened == [(PROJECT, "/a/repository")]
    assert this.sessions.legs == [ProjectLeg(PROJECT, "make the page", INSTRUCTIONS, "opus")]
    assert this.sessions.taken == [PROJECT]
    assert row.error is None and row.payload == {
        "project_id": str(PROJECT),
        "session_id": "s-1",
        "resumed": False,
        "record_gone": False,
        "questions": (),
        "closed": True,
        "seconds": 0.0,
        "declared_cost": "0.25",
        "commit": "0" * 40,
    }


async def test_a_copy_that_is_not_made_starts_nothing() -> None:
    wrong = ErrorMetadata(code=COPY_NOT_MADE, message="why")
    this = room(unopened=wrong)
    assert await this.room.begin(PROJECT, None, "x", "opus") == wrong
    for _ in range(5):
        await asyncio.sleep(0)
    assert this.sessions.legs == [] and await this.audit.read() == ()


async def test_a_question_waits_and_its_answer_starts_the_leg_that_goes_on() -> None:
    this = room(ended(COLOUR), ended())
    await begun(this)
    await this.legs_done(1)
    (question,) = await this.questions.open()

    assert (question.project_id, question.session_id, question.model) == (PROJECT, "s-1", "opus")
    assert (question.cause, question.text) == (COLOUR.cause, COLOUR.text)
    assert question.choices == COLOUR.choices
    (asked,) = await this.rows(AuditEventType.QUESTION_ASKED)
    assert asked.payload == {
        "question_id": str(question.id),
        "project_id": str(PROJECT),
        "session_id": "s-1",
        "cause": "OUTSIDE_NEEDED",
    }
    this.clock.advance(timedelta(days=400))
    assert not await this.room.go_on("s-1"), "time is not an answer"
    assert len(this.sessions.legs) == 1

    assert await this.answer(question)
    rows = await this.legs_done(2)

    leg = this.sessions.legs[1]
    assert (leg.project, leg.model, leg.resume) == (PROJECT, "opus", "s-1")
    assert leg.instructions == INSTRUCTIONS
    assert leg.prompt == answers_told([await this.questions.get(question.id)])
    assert SECRET_WORDS[0] in leg.prompt and SECRET_WORDS[1] in leg.prompt
    assert rows[1].payload["resumed"] is True
    assert (await this.questions.get(question.id)).heard_at == this.clock.now()
    assert not await this.room.go_on("s-1"), "what was heard is not told twice"


async def test_a_question_is_there_while_the_session_that_asked_it_is_still_going() -> None:
    """Written in the gesture: a crash of ELA between the question and the end of the leg leaves
    it. And its answer waits for the leg to be over."""
    this = room(ended(COLOUR), ended(), asked=asyncio.Event())
    await begun(this)
    async with asyncio.timeout(5):
        while not await this.questions.open():
            await asyncio.sleep(0)
    assert await this.rows(AuditEventType.PROJECT_SESSION_ENDED) == []
    assert len(await this.rows(AuditEventType.QUESTION_ASKED)) == 1
    (question,) = await this.questions.open()
    assert await this.answer(question) is False and len(this.sessions.legs) == 1
    assert this.sessions.asked is not None
    this.sessions.asked.set()
    await this.legs_done(2)
    assert SECRET_WORDS[1] in this.sessions.legs[1].prompt


class _Full(FakeQuestionStore):
    """A store with no room: for the first question, or for every one."""

    def __init__(self, room_after: int) -> None:
        super().__init__()
        self.left = room_after

    async def add(self, question: Question) -> None:
        self.left -= 1
        if self.left >= 0:
            raise OSError("the disk is full")
        await super().add(question)


async def test_a_question_that_cannot_be_written_is_not_one_and_the_leg_says_so() -> None:
    this = Room(FakeProjectSession((ended(COLOUR, TITLE),)), questions=_Full(1))
    await begun(this)
    (row,) = await this.legs_done(1)
    assert this.sessions.unkept == [COLOUR]
    assert row.error is not None and row.error.code == QUESTION_NOT_KEPT
    (kept,) = await this.questions.open()
    assert kept.text == TITLE.text and row.payload["questions"] == (str(kept.id),)
    assert len(await this.rows(AuditEventType.QUESTION_ASKED)) == 1


async def test_a_question_whose_row_in_the_audit_was_late_has_it_before_the_end() -> None:
    """The question is written, and so it is what the session hears: the row of the audit comes as
    soon as it can, and never after the one of the leg."""

    class _OnceFull(FakeAuditLog):
        full = True

        async def append(self, event: AuditEvent) -> None:
            if self.full:
                self.full = False
                raise OSError("the disk is full")
            await super().append(event)

    this = Room(FakeProjectSession((ended(COLOUR),)), audit=_OnceFull())
    await begun(this)
    await this.legs_done(1)
    assert this.sessions.unkept == [] and len(await this.questions.open()) == 1
    assert [one.event_type for one in await this.audit.read()] == [
        AuditEventType.QUESTION_ASKED,
        AuditEventType.PROJECT_SESSION_ENDED,
    ]


async def test_ela_closing_ends_a_copy_that_is_being_made_and_begins_no_other() -> None:
    this = room(making=asyncio.Event())
    going = asyncio.ensure_future(this.room.begin(PROJECT, None, "x", "opus"))
    async with asyncio.timeout(5):
        while not this.sessions.opened:
            await asyncio.sleep(0)
        await this.room.stopped()
        assert this.sessions.stopped == [PROJECT]
        wrong = await going
        after = await this.room.begin(OTHER, None, "x", "opus")
    for one in (wrong, after):
        assert one is not None and one.code == SESSION_STOPPED
    assert [one for one, _ in this.sessions.opened] == [PROJECT]
    for _ in range(5):
        await asyncio.sleep(0)
    assert this.sessions.legs == [] and await this.audit.read() == ()


async def test_a_copy_made_while_ela_was_closing_starts_no_leg() -> None:
    """It was at its last git when the stop came, and there is a copy: the work begins at the next
    start, and not over a database that is closing."""

    class _Finishes(FakeProjectSession):
        async def open(self, project: ProjectId, source: str | None) -> ErrorMetadata | None:
            await super().open(project, source)
            return None

    this = Room(_Finishes(making=asyncio.Event()))
    going = asyncio.ensure_future(this.room.begin(PROJECT, None, "x", "opus"))
    async with asyncio.timeout(5):
        while not this.sessions.opened:
            await asyncio.sleep(0)
        await this.room.stopped()
        wrong = await going
    assert wrong is not None and wrong.code == SESSION_STOPPED
    for _ in range(5):
        await asyncio.sleep(0)
    assert this.sessions.legs == [] and await this.audit.read() == ()


async def test_the_audit_has_ids_and_codes_and_none_of_the_words() -> None:
    this = room(ended(COLOUR), ended(code=SESSION_BROKE))
    await begun(this)
    await this.legs_done(1)
    (question,) = await this.questions.open()
    await this.answer(question)
    await this.legs_done(2)

    written = json.dumps([one.model_dump(mode="json") for one in await this.audit.read()])
    assert "s-1" in written, "the control: the audit is what is being read"
    for words in (*SECRET_WORDS, "make the page"):
        assert words not in written


async def test_the_work_waits_for_the_last_of_the_answers() -> None:
    this = room(ended(COLOUR, TITLE), ended())
    await begun(this)
    await this.legs_done(1)
    first, second = await this.questions.open()

    assert not await this.answer(first)
    assert len(this.sessions.legs) == 1
    assert await this.answer(second, "Prove")
    await this.legs_done(2)

    told = this.sessions.legs[1].prompt
    assert told.index(SECRET_WORDS[1]) < told.index("Prove")


async def test_two_answers_at_once_start_one_leg() -> None:
    this = room(ended(COLOUR, TITLE), ended())
    await begun(this)
    await this.legs_done(1)
    first, second = await this.questions.open()
    for one in (first, second):
        await this.questions.record_answer(
            one.id, answer="sì", answered_by="tommaso", now=this.clock.now()
        )

    started = await asyncio.gather(this.room.go_on("s-1"), this.room.go_on("s-1"))

    assert sorted(started) == [False, True]
    await this.legs_done(2)
    assert len(this.sessions.legs) == 2


class _AnswersAtOnce(FakeAuditLog):
    """A user who answers each question the moment its row is written, while its leg still has its
    own rows to write."""

    this: Room

    async def append(self, event: AuditEvent) -> None:
        await super().append(event)
        if event.event_type is AuditEventType.QUESTION_ASKED:
            for one in await self.this.questions.open():
                await self.this.answer(one)


async def test_an_answer_given_before_the_leg_that_asked_has_written_its_end_is_told() -> None:
    """The second leg asks too, and is answered while it still marks what it had been told: that
    answer is not taken for one it heard, and a third leg carries it."""
    audit = _AnswersAtOnce()
    this = Room(FakeProjectSession((ended(COLOUR), ended(TITLE), ended())), audit=audit)
    audit.this = this
    await begun(this)
    await this.legs_done(3)

    told = [leg.prompt for leg in this.sessions.legs]
    assert len(told) == 3
    assert COLOUR.text in told[1] and TITLE.text in told[2] and COLOUR.text not in told[2]
    assert await this.questions.unheard() == ()


async def test_a_question_answered_at_once_waits_for_the_one_written_after_it() -> None:
    """Two questions of one leg are two rows, and for a moment only the first is there. Answered in
    that moment, it does not go without the other."""
    this = room(ended(COLOUR, TITLE), ended())
    started: list[bool] = []

    class _TheFirstAtOnce(FakeAuditLog):
        async def append(self, event: AuditEvent) -> None:
            await super().append(event)
            if event.event_type is AuditEventType.QUESTION_ASKED and not started:
                (one,) = await this.questions.open()
                started.append(await this.answer(one))

    this.audit = _TheFirstAtOnce()
    this.__post_init__()
    await begun(this)
    await this.legs_done(1)
    assert started == [False] and len(this.sessions.legs) == 1
    (other,) = await this.questions.open()
    assert await this.answer(other) is True
    await this.legs_done(2)
    told = this.sessions.legs[1].prompt
    assert COLOUR.text in told and TITLE.text in told
    assert await this.questions.unheard() == ()


async def test_a_leg_that_heard_nothing_does_not_start_again_by_itself() -> None:
    """The plan is used up: the answers are still to be told, and trying at once would be trying
    for ever."""
    this = room(ended(COLOUR), ended(code=LIMITS_REACHED), ended())
    await begun(this)
    await this.legs_done(1)
    (one,) = await this.questions.open()
    assert await this.answer(one) is True
    await this.legs_done(2)
    assert len(this.sessions.legs) == 2
    assert [left.id for left in await this.questions.unheard()] == [one.id]


async def test_a_copy_is_not_looked_for_while_a_leg_of_the_project_is_going() -> None:
    """And there is one already: a second beginning starts nothing."""
    held = asyncio.Event()
    this = Room(FakeProjectSession(held=held))
    await begun(this)
    await asyncio.sleep(0)
    again = asyncio.ensure_future(this.room.begin(PROJECT, None, "again", "opus"))
    for _ in range(10):
        await asyncio.sleep(0)
    assert len(this.sessions.opened) == 1 and not again.done()
    held.set()
    wrong = await again
    assert wrong is not None and wrong.code == COPY_NOT_MADE
    assert len(this.sessions.opened) == 2
    await this.legs_done(1)
    assert len(this.sessions.legs) == 1


async def test_an_answer_given_while_ela_was_off_is_told_at_the_start() -> None:
    this = room(ended(COLOUR))
    await begun(this)
    await this.legs_done(1)
    (question,) = await this.questions.open()
    await this.questions.record_answer(
        question.id, answer=SECRET_WORDS[1], answered_by="tommaso", now=this.clock.now()
    )

    later = this.again(ended())
    assert await later.room.at_start() == 0
    await later.legs_done(2)

    assert later.sessions.swept == 1
    (leg,) = later.sessions.legs
    assert leg.resume == "s-1" and SECRET_WORDS[1] in leg.prompt
    assert await later.questions.unheard() == ()


async def test_a_question_nobody_answered_starts_nothing_at_the_start() -> None:
    this = room(ended(COLOUR))
    await begun(this)
    await this.legs_done(1)
    later = this.again()
    await later.room.at_start()
    for _ in range(5):
        await asyncio.sleep(0)
    assert later.sessions.legs == [] and len(await later.questions.open()) == 1


@pytest.mark.parametrize("code", [LIMITS_REACHED, SESSION_BROKE, SESSION_STOPPED])
async def test_an_answer_carried_by_a_leg_cut_short_is_told_again(code: str) -> None:
    this = room(ended(COLOUR), ended(session=None, code=code))
    await begun(this)
    await this.legs_done(1)
    (question,) = await this.questions.open()
    await this.answer(question)
    rows = await this.legs_done(2)

    assert rows[1].error is not None and rows[1].error.code == code
    assert [one.id for one in await this.questions.unheard()] == [question.id]
    later = this.again(ended())
    await later.room.at_start()
    await later.legs_done(3)
    assert SECRET_WORDS[1] in later.sessions.legs[0].prompt
    assert await later.questions.unheard() == ()


async def test_a_record_that_is_gone_starts_one_new_session_with_question_and_answer() -> None:
    this = room(ended(COLOUR), ended(session=None, code=RECORD_GONE), ended(TITLE, session="s-2"))
    await begun(this)
    await this.legs_done(1)
    (question,) = await this.questions.open()
    await this.answer(question)
    rows = await this.legs_done(2)

    _, resumed, fresh = this.sessions.legs
    assert (resumed.resume, fresh.resume) == ("s-1", None)
    assert resumed.prompt in fresh.prompt and "record is gone" in fresh.prompt
    assert rows[1].payload["record_gone"] is True and rows[1].payload["session_id"] == "s-2"
    assert await this.questions.unheard() == ()
    (asked,) = await this.questions.open()
    assert asked.session_id == "s-2"


async def test_a_record_that_is_gone_twice_is_not_tried_a_third_time() -> None:
    gone = ended(session=None, code=RECORD_GONE)
    this = room(ended(COLOUR), gone, gone)
    await begun(this)
    await this.legs_done(1)
    (question,) = await this.questions.open()
    await this.answer(question)
    await this.legs_done(2)
    assert len(this.sessions.legs) == 3
    assert len(await this.questions.unheard()) == 1


async def test_a_first_leg_that_says_the_record_is_gone_is_not_started_again() -> None:
    this = room(ended(session=None, code=RECORD_GONE))
    await begun(this)
    (row,) = await this.legs_done(1)
    assert len(this.sessions.legs) == 1 and row.payload["record_gone"] is False


async def test_the_questions_of_a_leg_that_ended_badly_are_kept() -> None:
    this = room(ended(COLOUR, code=SESSION_BROKE))
    await begun(this)
    await this.legs_done(1)
    assert [one.text for one in await this.questions.open()] == [COLOUR.text]


async def test_the_legs_of_a_project_go_one_at_a_time_and_two_projects_together() -> None:
    held = asyncio.Event()
    this = room(held=held)
    for session_id, one in (("s-1", PROJECT), ("s-2", PROJECT), ("s-3", OTHER)):
        await answered(this, session_id, one)
    for _ in range(10):
        await asyncio.sleep(0)
    assert [one.project for one in this.sessions.legs] == [PROJECT, OTHER]
    held.set()
    await this.legs_done(3)
    assert [one.project for one in this.sessions.legs] == [PROJECT, OTHER, PROJECT]


async def test_ela_closing_ends_the_legs_and_writes_what_they_left() -> None:
    this = room(held=asyncio.Event())
    await answered(this, "s-1")
    await answered(this, "s-2")  # waits for its turn, and never has it
    await answered(this, "s-3", OTHER)
    for _ in range(10):
        await asyncio.sleep(0)

    await this.room.stopped()

    rows = await this.rows(AuditEventType.PROJECT_SESSION_ENDED)
    assert [one.error.code for one in rows if one.error] == [SESSION_STOPPED] * 3
    assert len(this.sessions.legs) == 2 and sorted(map(str, this.sessions.stopped)) == sorted(
        (str(PROJECT), str(OTHER))
    )
    assert this.sessions.taken == [], "closing does not begin another piece of work"


async def test_an_answer_given_while_ela_closes_waits_for_the_next_start() -> None:
    this = room(ended(COLOUR))
    await begun(this)
    await this.legs_done(1)
    (question,) = await this.questions.open()
    await this.room.stopped()
    assert not await this.answer(question)
    assert len(this.sessions.legs) == 1 and len(await this.questions.unheard()) == 1


class _Breaks(FakeProjectSession):
    async def work(self, leg: ProjectLeg, keep: KeepsQuestion, named: Any) -> LegEnd:
        await super().work(leg, keep, named)
        raise RuntimeError(SECRET_WORDS[1])


async def test_a_leg_that_raises_is_stopped_and_written_by_its_name_alone() -> None:
    this = Room(_Breaks())
    await begun(this)
    (row,) = await this.legs_done(1)
    assert row.error == ErrorMetadata(code=SESSION_BROKE, message="RuntimeError")
    assert this.sessions.stopped == [PROJECT]
    assert this.sessions.taken == []


async def test_what_is_still_alive_is_written_and_its_work_is_not_taken_out() -> None:
    this = room(ended(code=NOT_CLOSED, closed=False))
    await begun(this)
    (row,) = await this.legs_done(1)
    assert row.payload["closed"] is False and "commit" not in row.payload
    assert this.sessions.taken == []


class _KeepsItsWork(FakeProjectSession):
    async def take_out(self, project: ProjectId) -> TakenWork | ErrorMetadata:
        return ErrorMetadata(code=COPY_NOT_MADE, message=SECRET_WORDS[1])


async def test_work_that_does_not_come_out_is_written_by_its_code() -> None:
    this = Room(_KeepsItsWork())
    await begun(this)
    (row,) = await this.legs_done(1)
    assert row.payload["not_taken_out"] == COPY_NOT_MADE and "commit" not in row.payload


class _NoAudit(FakeAuditLog):
    async def append(self, event: AuditEvent) -> None:
        raise OSError("the disk is full")


async def test_a_leg_that_cannot_be_written_is_said_by_whoever_closes_ela() -> None:
    """Every project is stopped first: one that went wrong does not leave another at work."""
    this = Room(FakeProjectSession(held=asyncio.Event()), audit=_NoAudit())
    await begun(this)
    await begun(this, OTHER)
    for _ in range(10):
        await asyncio.sleep(0)
    with pytest.raises(OSError, match="the disk is full"):
        await this.room.stopped()
    assert sorted(map(str, this.sessions.stopped)) == sorted((str(PROJECT), str(OTHER)))


def _question(text: str, answer: str) -> Question:
    now = FakeClock().now()
    return Question(
        id=QuestionId(FakeIdGenerator().new_uuid()),
        created_at=now,
        project_id=PROJECT,
        session_id="s",
        model="opus",
        cause=QuestionCause.OUTSIDE_NEEDED,
        text=text,
        choices=(),
        answer=answer,
        answered_at=now,
        answered_by="tommaso",
    )


@pytest.mark.parametrize("answers", [[("A?", "a")], [("A?", "a"), ("B?", "b")]])
def test_a_session_reads_its_own_question_beside_each_answer(
    answers: Sequence[tuple[str, str]],
) -> None:
    told = answers_told([_question(*one) for one in answers])
    for asked, answer in answers:
        assert f"You asked: {asked}\nThe answer: {answer}" in told
