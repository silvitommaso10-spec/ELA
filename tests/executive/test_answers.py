"""What ELA took an answer for (M14.7, ADR 0084 §5; decision 115): the number of a choice is the
choice, a number that is not there answers nothing, and whoever answers hears whether it was a yes.
"""

from __future__ import annotations

import pytest

from ela.domain import Question, QuestionCause, StageStopped
from ela.executive.answers import AnswerGesture, As, chosen, given_as, has_a_yes, taken
from ela.executive.moves import ELA_ASKS, FINE, PUT_THEM_BACK, answered_yes
from ela.executive.remote import CHOICES
from tests.contracts.test_question_store import OPEN

COLOURS = ("rosso", "verde", "blu")


def asked(*choices: str, **more: object) -> Question:
    return OPEN.model_copy(update={"choices": choices, **more})


def of_ela(cause: QuestionCause, *choices: str) -> Question:
    return asked(*choices, session_id=ELA_ASKS, cause=cause)


def stopped(question: Question, stage: int | None) -> StageStopped:
    """The fact of ELA's that asked it."""
    return StageStopped(cause=question.cause, question_id=question.id, stage=stage)


def answered(question: Question, words: str) -> Question:
    return question.model_copy(update={"answer": words})


@pytest.mark.parametrize(
    ("given", "words"),
    [
        ("1", "rosso"),
        ("3", "blu"),
        (" 2 ", "verde"),
        ("2.", "verde"),
        ("2)", "verde"),
        ("02", "verde"),
    ],
)
def test_the_number_of_a_choice_is_the_choice(given: str, words: str) -> None:
    assert chosen(asked(*COLOURS), given) == words


@pytest.mark.parametrize("given", ["0", "4", "00", "99999999999999999999"])
def test_a_number_that_is_not_there_answers_nothing(given: str) -> None:
    with pytest.raises(ValueError, match="nothing was answered") as wrong:
        chosen(asked(*COLOURS), given)
    assert "from 1 to 3" in str(wrong.value)
    with pytest.raises(ValueError, match="only 1"):
        chosen(asked(FINE), given)


@pytest.mark.parametrize(
    "given", ["verde", "10 bicchieri", "il 2", "-1", "1,5", "2 e 3", "²", "٢", ".", ")"]
)
def test_everything_else_is_the_user_s_own_words(given: str) -> None:
    assert chosen(asked(*COLOURS), given) == given


def test_where_there_is_no_choice_a_number_is_an_answer() -> None:
    """«How many glasses?» has no choices, and 8 is what the user says."""
    assert chosen(asked(), "8") == "8"


def test_a_choice_that_is_a_number_is_never_guessed() -> None:
    """Of «4, 6, 8», 8 is only one thing; of «2, 4, 8», 2 is two: the first, and the second one."""
    assert chosen(asked("4", "6", "8"), "8") == "8"
    assert chosen(asked("1", "2"), "2") == "2"
    with pytest.raises(ValueError, match="nothing was answered"):
        chosen(asked("2", "4", "8"), "2")


@pytest.mark.parametrize("given", ["1", "it is fine", "It is fine."])
def test_the_yes_to_ela_says_what_it_is_to(given: str) -> None:
    look = of_ela(QuestionCause.LOOK, FINE)
    kept = answered(look, chosen(look, given))
    assert answered_yes(kept)
    said = taken(kept, stopped(look, 2))
    assert said.how is As.YES and "stage 2" in said.what and "as you want it" in said.what

    files = of_ela(QuestionCause.CHECK_FAILED, FINE)
    said = taken(
        answered(files, FINE), StageStopped(cause=files.cause, question_id=files.id, stage=3)
    )
    assert said.how is As.YES and "stage 3" in said.what and "named" in said.what

    back = of_ela(QuestionCause.PLAN_TOUCHED, PUT_THEM_BACK)
    said = taken(answered(back, PUT_THEM_BACK), stopped(back, 1))
    assert said.how is As.YES and "the goal and the roadmap" in said.what


@pytest.mark.parametrize("given", ["va bene", "ok", "sì", "it is fine, but the title is wrong"])
def test_what_looks_like_a_yes_is_said_to_be_words(given: str) -> None:
    """No list of synonyms: a yes that is guessed is worse than one that is not understood."""
    look = of_ela(QuestionCause.LOOK, FINE)
    said = taken(answered(look, chosen(look, given)), stopped(look, 2))
    assert said.how is As.WORDS and "not as a yes" in said.what
    assert "stage 2" in said.what and "checked again" in said.what and "answer 1" in said.what


def test_where_there_is_no_yes_to_say_none_is_spoken_of() -> None:
    for cause in (QuestionCause.STUCK, QuestionCause.CHECK_FAILED):
        question = of_ela(cause)
        said = taken(answered(question, "ok"), stopped(question, None))
        assert said.how is As.WORDS and "yes" not in said.what


def test_a_session_hears_a_choice_or_words_and_never_a_yes() -> None:
    question = asked(*COLOURS)
    choice = taken(answered(question, "verde"), None)
    assert choice.how is As.CHOICE and "number 2" in choice.what
    words = taken(answered(question, "viola"), None)
    assert words.how is As.WORDS and "your own words" in words.what
    fine = taken(answered(asked(FINE), FINE), None)
    assert fine.how is As.CHOICE, "a session that writes ELA's yes gets a choice of its own"


@pytest.mark.parametrize("cause", list(CHOICES))
def test_two_ways_on_are_two_choices_and_neither_is_a_yes(cause: QuestionCause) -> None:
    """What ELA asks about GitHub: whoever answers hears which way it took, and what is written in
    the place for words is never one of them (decision 126)."""
    question = of_ela(cause, *CHOICES[cause])
    assert not has_a_yes(question) and has_a_yes(of_ela(QuestionCause.LOOK, FINE))
    heard = set()
    for number, way in enumerate(CHOICES[cause], 1):
        for given in (str(number), way, f" {way.upper()}."):
            said = taken(answered(question, chosen(question, given)), stopped(question, 2))
            assert said.how is As.CHOICE and "your choice" in said.what
            heard.add(said.what)
            with pytest.raises(ValueError, match="nothing was answered"):
                given_as(question, given, AnswerGesture.WORDS)
    assert len(heard) == 2, "two ways on, and one sentence for both"
    with pytest.raises(ValueError, match="no yes to say"):
        given_as(question, None, AnswerGesture.YES)
    for how in (AnswerGesture.WORDS, None):
        with pytest.raises(ValueError, match="ask for a change"):
            given_as(question, "metti il lint", how, to_a_session=False)
        assert given_as(question, "2", None, to_a_session=False) == CHOICES[cause][1]
    words = given_as(question, "metti il lint", AnswerGesture.WORDS)
    said = taken(answered(question, words), stopped(question, 2))
    assert said.how is As.WORDS and "checked again, whole" in said.what and "stage 2" in said.what


def test_a_session_that_writes_ela_s_ways_on_gets_a_choice_of_its_own() -> None:
    for ways in CHOICES.values():
        question = asked(*ways, cause=QuestionCause.OUTSIDE_NEEDED)
        assert not has_a_yes(question)
        assert "the session hears it" in taken(answered(question, ways[0]), None).what
        assert given_as(question, ways[0], AnswerGesture.WORDS) == ways[0]


def test_a_way_on_is_ela_s_alone_whatever_a_question_of_a_session_says_it_is_for() -> None:
    """The cause and the words are of whoever asked; whose it is, is what ELA wrote herself."""
    for cause, ways in CHOICES.items():
        question = asked(*ways, cause=cause)
        assert "the session hears it" in taken(answered(question, ways[0]), None).what
        assert given_as(question, ways[0], AnswerGesture.WORDS) == ways[0]


def test_a_yes_and_a_change_are_two_gestures() -> None:
    """Decision 126: nobody writes a yes in the field of the changes, and nobody's change is taken
    for one."""
    look, yes, words = of_ela(QuestionCause.LOOK, FINE), AnswerGesture.YES, AnswerGesture.WORDS
    assert given_as(look, None, yes) == FINE
    assert given_as(look, "va bene", words) == "va bene"
    assert given_as(look, "1", None) == FINE, "who says no gesture is understood as before"
    for one in ("1", "1.", " it is fine", "It is fine."):
        with pytest.raises(ValueError, match="nothing was answered"):
            given_as(look, one, words)
    for one in (asked(*COLOURS), of_ela(QuestionCause.STUCK)):
        with pytest.raises(ValueError, match="nothing was answered"):
            given_as(one, None, yes)
    assert given_as(asked(*COLOURS), "2", words) == "verde"
