"""The questions of the sessions that work on a project, and the user's answers (M14.7, ADR
0083 §9).

**This module is the one exemption to architecture rule 79**, by path: it is the only place in
``src/ela`` that calls ``QuestionStore.record_answer``. An answer is the user's, and neither ELA
nor a session answers a question of a session — so the call lives where the user reaches ELA.

The order is the decision of ADR 0015 §9: the answer is recorded **first**, the work goes on
**after**. If ELA falls in between, its next start-up reads the same facts, and goes on.

What a session asks is content from outside: it is handed over as data, and nothing here reads it.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from ela.api.deps import ElaDep, IdentityDep
from ela.api.schemas import AnsweredOut, QuestionAnswerIn, QuestionsOut
from ela.domain import AuditEvent, AuditEventId, AuditEventType, QuestionId, StageStopped
from ela.executive.answers import given_as, taken
from ela.executive.moves import waiting
from ela.ports import QuestionWaitsNoMoreError

__all__ = ["router"]

router = APIRouter(tags=["questions"])


@router.get("/questions")
async def open_questions(ela: ElaDep) -> QuestionsOut:
    """What waits for an answer, oldest first. A question never expires: it goes with a change of
    the roadmap, which answers it, and with its project, when it is closed. A project that cannot
    be read is named beside them."""
    return QuestionsOut.of(await ela.projects.waiting())


@router.post("/questions/{question_id}/answer")
async def answer(
    question_id: UUID, body: QuestionAnswerIn, ela: ElaDep, identity: IdentityDep
) -> AnsweredOut:
    """The answer, once and for ever, and what ELA took it for; and the project looks at what comes
    next, in the background: this returns at once. The number of a choice is the choice, and one
    that is not there answers nothing. A question that waits no more takes no answer."""
    question = await ela.questions.get(QuestionId(question_id))
    events = (await ela.projects.standing(question.project_id)).events
    asked = [one.fact for one in events if isinstance(one.fact, StageStopped)]
    by_ela = next((one for one in asked if one.question_id == question.id), None)
    words = body.answer or ""  # of one that has its answer already nothing is read: it is refused
    if question.answer is None:
        if question not in waiting(events, (question,)):
            raise QuestionWaitsNoMoreError(question.id)
        works = by_ela is None or by_ela.stage is not None
        words = given_as(question, body.answer, body.gesture, to_a_session=works)
    answered = await ela.questions.record_answer(
        QuestionId(question_id),
        answer=words,
        answered_by=identity.actor.id,
        now=ela.clock.now(),
    )
    await ela.audit.append(
        AuditEvent(
            id=AuditEventId(ela.ids.new_uuid()),
            created_at=ela.clock.now(),
            event_type=AuditEventType.QUESTION_ANSWERED,
            actor=identity.actor,
            summary="project: a question has its answer",
            payload={
                "question_id": str(answered.id),
                "project_id": str(answered.project_id),
                "session_id": answered.session_id,
            },
        )
    )
    ela.projects.wake(answered.project_id)
    return AnsweredOut.after(answered, taken(answered, by_ela))
