"""What the user's answer to a question is, and what ELA took it for (M14.7, ADR 0084 §5).

Pure. An answer is given once and for ever, so two things are settled when it is given. **The number
of a choice is the choice**: it is what a surface shows beside it, and nobody has to copy ELA's
words. And **whoever answers hears what it was taken for**: a yes of ELA's, and to what, or words
for a session.

**Where a surface has one place for the yes and another for what to change, it says which was used**
(:class:`AnswerGesture`; decision 126 of M14.7): a yes written where one says what to change is
refused, with nothing answered, and a button that says yes sends no words.

**Nothing is guessed.** «va bene» is not a yes, and no list of words that might mean one is kept: a
yes that is guessed lets the work go on where the user wanted a change, and one that is not
understood costs a question.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from ela.domain import Question, QuestionCause, StageStopped
from ela.executive.moves import ELA_ASKS, answered_yes
from ela.executive.remote import (
    CHOICES,
    GO_ON_WITHOUT,
    LOOK_AT_THEM_AGAIN,
    TRY_AGAIN,
    WITHOUT_GITHUB,
)
from ela.executive.remote import chosen as chosen_of_ela

__all__ = ["AnswerGesture", "As", "Taken", "chosen", "given_as", "has_a_yes", "taken"]

_NUMBER: Final = re.compile(r"(?=[0-9])0*([0-9]*)[.)]?")
"""A number and nothing else, as somebody writes the one of a line in a list."""


class AnswerGesture(StrEnum):
    """What the user did to answer, where the two are two gestures."""

    YES = "yes"
    """The yes to what ELA asks, by itself: a button, and no word beside it."""
    WORDS = "words"
    """They wrote in the place for words: what is there is never a yes."""


class As(StrEnum):
    """What an answer was taken for."""

    YES = "yes"
    """The one answer of ELA's own that lets something go on."""
    CHOICE = "choice"
    """One of the choices of a session, or of the ones ELA gives where neither is a yes."""
    WORDS = "words"


@dataclass(frozen=True, slots=True)
class Taken:
    """What an answer was taken for, and ELA's sentence about it: no word of a session is in it."""

    how: As
    what: str


def has_a_yes(question: Question) -> bool:
    """Whether the first choice of ``question`` is a yes: only ELA asks for one, and **not where it
    offers two ways on** (:data:`~ela.executive.remote.CHOICES`)."""
    ours = question.session_id == ELA_ASKS and bool(question.choices)
    return ours and question.cause not in CHOICES


def chosen(question: Question, given: str) -> str:
    """The words of the answer: those of the choice, if ``given`` is its number. ``ValueError`` for
    a number that is of no choice, or that could be two: nothing is answered then, and the user can
    still say what they meant."""
    choices, bare = question.choices, given.strip()
    number = _NUMBER.fullmatch(bare)
    if not choices or not bare or number is None:
        return given
    there = {str(place): one for place, one in enumerate(choices, 1)}.get(number[1])
    word = next((one for one in choices if one.strip() == bare), None)
    if there is None and word is None:
        which = "only 1" if len(choices) == 1 else f"from 1 to {len(choices)}"
        raise ValueError(
            f"no choice has the number {bare[:20]}: they are {which}, and nothing was answered. If "
            "the number is your answer, write it with a word beside it"
        )
    if there is not None and word is not None and there != word:
        raise ValueError(
            f"{bare[:20]} is the number of one choice and the words of another, and nothing was "
            "answered: write your answer with a word beside the number"
        )
    return there or word or given


def given_as(
    question: Question,
    words: str | None,
    gesture: AnswerGesture | None,
    *,
    to_a_session: bool = True,
) -> str:
    """The words of the answer, from what was written and from the gesture that sent it; with no
    gesture, as :func:`chosen` reads them. ``ValueError`` where the two do not agree: nothing is
    answered, because the answer is one. **Where ELA offers two ways on and there is no session**,
    because every stage is done, words are refused: nobody would read them."""
    yes = question.choices[0] if has_a_yes(question) else None
    if gesture is AnswerGesture.YES:
        if yes is None:
            raise ValueError("this question has no yes to say, and nothing was answered")
        return yes
    answer = chosen(question, words or "")
    if gesture is AnswerGesture.WORDS and yes is not None and _is_yes(question, answer):
        raise ValueError(
            "that is how one says yes, and this is where one writes what to change: nothing was "
            "answered. Say yes with its own button, or write what you want changed"
        )
    if gesture is AnswerGesture.WORDS and _way_on(question, answer) is not None:
        raise ValueError(
            "that is one of the two ways on ELA offers, and this is where one writes what to "
            "change: nothing was answered. Choose it with its own button, or by its number"
        )
    ours = question.session_id == ELA_ASKS and question.cause in CHOICES
    if ours and not to_a_session and _way_on(question, answer) is None:
        raise ValueError(
            "every stage is done, and no session is there to read words of yours: nothing was "
            "answered. Choose one of the two ways on, or ask for a change of the project"
        )
    return answer


def _way_on(question: Question, answer: str) -> str | None:
    """Which of the ways on ELA offers ``answer`` is; ``None`` for words, and of a session's."""
    if question.session_id != ELA_ASKS:
        return None
    return chosen_of_ela(question.model_copy(update={"answer": answer}), question.cause)


def _is_yes(question: Question, answer: str) -> bool:
    return answered_yes(question.model_copy(update={"answer": answer}))


def taken(question: Question, asked: StageStopped | None) -> Taken:
    """What the answer of ``question`` was taken for. ``asked`` is the fact of ELA's that asked it,
    if it was not a session."""
    if question.session_id != ELA_ASKS:
        return _by_a_session(question)
    at = "the work" if asked is None or asked.stage is None else f"stage {asked.stage}"
    way = _way_on(question, question.answer or "")
    if way is not None:
        return Taken(As.CHOICE, _WAYS[way].format(at=at))
    if question.cause in CHOICES:
        return Taken(
            As.WORDS,
            f"your words for the session: it works on {at} with them, and what it changes is "
            "checked again, whole. If you meant one of the two choices, answer its number when "
            "ELA asks again",
        )
    if answered_yes(question):
        return Taken(As.YES, _YES[question.cause].format(at=at))
    if not question.choices:
        return Taken(As.WORDS, f"your words: {at} is tried again with them, and checked again")
    return Taken(
        As.WORDS,
        f"your words for the session, and not as a yes: it works on {at} with them, and what it "
        "changes is checked again, whole. If you meant yes, answer 1 when ELA asks again",
    )


_YES: Final = {
    QuestionCause.LOOK: "your yes to {at}: it is as you want it, and it is done",
    QuestionCause.CHECK_FAILED: "your yes to the files ELA named: {at} is checked with them",
    QuestionCause.PLAN_TOUCHED: (
        "your yes to have the goal and the roadmap written again, as you agreed to them"
    ),
}
"""What each yes of ELA's lets go on: the causes ELA asks a yes for."""
_WAYS: Final = {
    GO_ON_WITHOUT: "your choice, for this work and no other: {at} goes on without those checks",
    LOOK_AT_THEM_AGAIN: "your choice: ELA looks at the checks again",
    TRY_AGAIN: "your choice: ELA tries again to send {at}",
    WITHOUT_GITHUB: (
        "your choice: nothing goes to GitHub any more, until you name the repository again"
    ),
}
"""What each way on that ELA offers does."""


def _by_a_session(question: Question) -> Taken:
    if question.answer in question.choices:
        number = question.choices.index(question.answer) + 1
        return Taken(As.CHOICE, f"number {number} of its choices, and the session hears it")
    return Taken(As.WORDS, "your own words, and the session hears them")
