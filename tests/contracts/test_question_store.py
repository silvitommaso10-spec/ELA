"""Contract of ``QuestionStore`` (spec §62; M14.7, ADR 0083 §9): a question is added open, read
back as stored, answered once and for ever, and heard once — and time does nothing to it."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

import pytest

from ela.domain import ProjectId, QuestionId
from ela.ports import (
    AlreadyExistsError,
    NotFoundError,
    QuestionAlreadyAnsweredError,
    QuestionStore,
)
from tests.domain.examples import LATER, MUCH_LATER, NOW, QUESTION

OPEN = QUESTION.model_copy(
    update={"answer": None, "answered_at": None, "answered_by": None, "heard_at": None}
)
OTHER = OPEN.model_copy(update={"id": QuestionId(UUID(int=901)), "text": "E il titolo?"})
ELSEWHERE = OPEN.model_copy(
    update={
        "id": QuestionId(UUID(int=902)),
        "project_id": ProjectId(UUID(int=903)),
        "session_id": "another",
    }
)
UNKNOWN = QuestionId(UUID(int=999))


async def answered(store: QuestionStore, one: QuestionId, answer: str = "verde") -> None:
    await store.record_answer(one, answer=answer, answered_by="tommaso", now=LATER)


async def test_a_question_comes_back_as_it_was_added(question_store: QuestionStore) -> None:
    await question_store.add(OPEN)
    assert await question_store.get(OPEN.id) == OPEN
    with pytest.raises(AlreadyExistsError):
        await question_store.add(OPEN.model_copy(update={"text": "another"}))
    assert await question_store.get(OPEN.id) == OPEN
    with pytest.raises(NotFoundError):
        await question_store.get(UNKNOWN)


async def test_an_answer_does_not_come_in_with_the_question(question_store: QuestionStore) -> None:
    """An answer enters the store only through ``record_answer`` (architecture rule 79)."""
    with pytest.raises(ValueError, match="without an answer"):
        await question_store.add(QUESTION)
    with pytest.raises(NotFoundError):
        await question_store.get(QUESTION.id)


async def test_a_question_is_answered_once_and_for_ever(question_store: QuestionStore) -> None:
    await question_store.add(OPEN)
    kept = await question_store.record_answer(
        OPEN.id, answer="verde", answered_by="tommaso", now=LATER
    )
    assert kept == OPEN.model_copy(
        update={"answer": "verde", "answered_by": "tommaso", "answered_at": LATER}
    )
    for again in ("verde", "rosso"):
        with pytest.raises(QuestionAlreadyAnsweredError):
            await question_store.record_answer(
                OPEN.id, answer=again, answered_by="somebody", now=MUCH_LATER
            )
    assert await question_store.get(OPEN.id) == kept
    with pytest.raises(NotFoundError):
        await answered(question_store, UNKNOWN)


async def test_a_question_of_years_ago_is_still_open(question_store: QuestionStore) -> None:
    old = OPEN.model_copy(update={"created_at": NOW - timedelta(days=4_000)})
    await question_store.add(old)
    assert await question_store.open() == (old,)
    await answered(question_store, old.id)
    assert await question_store.open() == ()


async def test_the_open_ones_the_ones_of_a_session_and_the_unheard(
    question_store: QuestionStore,
) -> None:
    for one in (OTHER, OPEN, ELSEWHERE):
        await question_store.add(one)
    assert await question_store.open() == (OTHER, OPEN, ELSEWHERE)
    assert await question_store.unheard() == ()
    await answered(question_store, OPEN.id)
    await answered(question_store, ELSEWHERE.id)
    assert await question_store.open() == (OTHER,)
    assert [one.id for one in await question_store.unheard()] == [OPEN.id, ELSEWHERE.id]
    assert [one.id for one in await question_store.of_session(OPEN.session_id)] == [
        OTHER.id,
        OPEN.id,
    ]
    assert await question_store.of_session("nobody") == ()


async def test_only_what_was_answered_is_heard_and_once(question_store: QuestionStore) -> None:
    """And only what is named: of two answered questions, the one not told stays unheard."""
    for one in (OTHER, OPEN, ELSEWHERE):
        await question_store.add(one)
    await answered(question_store, OPEN.id)
    await answered(question_store, ELSEWHERE.id)
    await question_store.mark_heard((OPEN.id, OTHER.id), now=LATER)
    assert (await question_store.get(OPEN.id)).heard_at == LATER
    assert (await question_store.get(OTHER.id)).heard_at is None
    assert [one.id for one in await question_store.unheard()] == [ELSEWHERE.id]
    await question_store.mark_heard((), now=MUCH_LATER)
    assert [one.id for one in await question_store.unheard()] == [ELSEWHERE.id]
    await question_store.mark_heard([OPEN.id], now=MUCH_LATER)
    assert (await question_store.get(OPEN.id)).heard_at == LATER
