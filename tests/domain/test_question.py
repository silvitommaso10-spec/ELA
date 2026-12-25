"""A question of a session (M14.7, ADR 0083 §9): its answer is whole or it is not there."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from ela.domain import ANSWER_CHARS, CHOICE_CHARS, CHOICES_MOST, QUESTION_CHARS, Question
from tests.domain.examples import LATER, QUESTION

ANSWER = {"answer": "verde", "answered_at": LATER, "answered_by": "tommaso"}
NOTHING: dict[str, Any] = {**dict.fromkeys(ANSWER), "heard_at": None}


def made(**changed: Any) -> Question:
    return Question.model_validate({**QUESTION.model_dump(), **NOTHING, **changed})


def test_a_question_is_open_answered_or_heard() -> None:
    assert made().answer is None
    assert made(**ANSWER).heard_at is None
    assert made(**ANSWER, heard_at=LATER).heard_at == LATER


@pytest.mark.parametrize("missing", ANSWER)
def test_half_an_answer_is_refused(missing: str) -> None:
    with pytest.raises(ValidationError, match="its words, its time and who gave it"):
        made(**{**ANSWER, missing: None})


def test_nobody_hears_an_answer_that_is_not_there() -> None:
    with pytest.raises(ValidationError, match="cannot have been heard"):
        made(heard_at=LATER)


@pytest.mark.parametrize(
    "changed",
    [
        {"text": ""},
        {"text": "x" * (QUESTION_CHARS + 1)},
        {"choices": ("x",) * (CHOICES_MOST + 1)},
        {"choices": ("x" * (CHOICE_CHARS + 1),)},
        {"choices": ("",)},
        {**ANSWER, "answer": ""},
        {**ANSWER, "answer": "x" * (ANSWER_CHARS + 1)},
        {"session_id": ""},
    ],
)
def test_what_is_empty_or_too_long_is_refused(changed: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        made(**changed)
