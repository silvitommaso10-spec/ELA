"""The questions of the sessions that work on a project, and the user's answers (M14.7, ADR
0083 §9).

**This module is the one exemption to architecture rule 79**, by path: it is the only place in
``src/ela`` that calls ``QuestionStore.record_answer``. An answer is the user's, and neither ELA
nor a session answers a question of a session — so the call lives where the user reaches ELA.

The order is the decision of ADR 0015 §9: the answer is recorded **first**, the work goes on
**after**. If ELA falls in between, its next start-up finds an answer nobody heard, and goes on.

What a session asks is content from outside: it is handed over as data, and nothing here reads it.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from ela.api.deps import ElaDep, IdentityDep
from ela.api.schemas import QuestionAnswerIn, QuestionOut
from ela.domain import AuditEvent, AuditEventId, AuditEventType, QuestionId

__all__ = ["router"]

router = APIRouter(tags=["questions"])


@router.get("/questions")
async def open_questions(ela: ElaDep) -> tuple[QuestionOut, ...]:
    """What waits for an answer, oldest first. A question never expires."""
    return tuple(QuestionOut.of(one) for one in await ela.questions.open())


@router.post("/questions/{question_id}/answer")
async def answer(
    question_id: UUID, body: QuestionAnswerIn, ela: ElaDep, identity: IdentityDep
) -> QuestionOut:
    """The answer, once and for ever; and, when it was the last one missing, the work goes on in
    the background: this returns at once."""
    answered = await ela.questions.record_answer(
        QuestionId(question_id),
        answer=body.answer,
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
    await ela.projects.go_on(answered.session_id)
    return QuestionOut.of(answered)
