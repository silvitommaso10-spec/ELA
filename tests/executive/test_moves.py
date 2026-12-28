"""What comes next in a project, case by case (M14.7, ADR 0084 §4-§6)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any, Final

import pytest

from ela.domain import (
    QUESTION_CHARS,
    ChangeAsked,
    LegBegan,
    LegEnded,
    LegNamed,
    LegTrade,
    ModelChosen,
    PlanApproved,
    PlanProposed,
    PlanWritten,
    ProjectClosed,
    ProjectHalted,
    ProjectResumed,
    Question,
    QuestionCause,
    StageClosed,
    visible,
)
from ela.executive.moves import (
    AGAIN_AFTER,
    ASK_THE_MODEL,
    BLOCKS,
    FINE,
    NO_FAULT,
    PUT_THEM_BACK,
    WAITS,
    AskUser,
    CloseStage,
    Leg,
    Needed,
    NeedsUser,
    Over,
    Rest,
    Wait,
    agreed,
    answered_yes,
    next_move,
    stages_closed,
    waiting,
    where_to_look,
    words_on,
)
from ela.executive.roadmap import files, fingerprint
from ela.ports import (
    BATTERY_LOW,
    BRANCH_MOVED,
    GITHUB_KEY,
    GITHUB_REFUSED,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    NO_NETWORK,
    NOT_ANSWERED,
    NOT_CLOSED,
    PROJECT_CODES,
    PROJECT_NOT_NOW,
    QUESTION_NOT_KEPT,
    RECORD_GONE,
    SENDING_CHANGED,
    SESSION_BROKE,
    SESSION_SILENT,
    SESSION_STOPPED,
    WORK_REFUSED,
    WORK_REWRITTEN,
)
from tests.domain.projects import NOW, USER
from tests.executive.told import (
    AGREED,
    CHOSEN,
    CLOSED,
    MARK,
    ONE,
    PLAN,
    TWO,
    WRITTEN,
    after,
    checked,
    commit,
    events,
    leg,
    pictured,
    question,
    stopped,
    worked,
)

WORK = Leg(LegTrade.WORK, "opus", 1)
GO_ON = replace(WORK, resume="worker")
CHECK = Leg(LegTrade.CHECK, "opus", 1, commit=commit("a"))
VAIN = {"session_id": "worker"}
"""A leg that ended its turn and said nothing: it is not done, and it did not ask."""


# --- before there is a yes ------------------------------------------------------------------


def test_no_session_begins_before_the_user_chose_the_model() -> None:
    assert after() == NeedsUser(Needed.MODEL)


def test_then_a_session_plans_and_nothing_works_until_the_yes() -> None:
    assert after(CHOSEN) == Leg(LegTrade.PLAN, "opus")
    for facts in (AGREED[:3], AGREED[:4]):
        assert after(*facts) == NeedsUser(Needed.YES)


def test_a_yes_to_other_files_is_not_a_yes_to_these() -> None:
    """The fingerprint is what is agreed: one byte that differs, and there is no yes."""
    other = PlanApproved(fingerprint="0" * 64, by=USER)
    assert after(*AGREED[:4], other) == NeedsUser(Needed.YES)
    assert agreed(events((*AGREED[:4], other))) is None


def test_a_plan_proposed_after_the_yes_waits_for_its_own() -> None:
    again = PlanProposed(plan=PLAN, fingerprint=MARK)
    assert after(*AGREED, again) == NeedsUser(Needed.YES)


def test_the_first_leg_writes_the_two_files_before_it_works() -> None:
    assert after(*AGREED) == replace(WORK, writes=True)
    assert after(*AGREED, WRITTEN) == WORK


def test_a_change_of_the_roadmap_takes_the_yes_back() -> None:
    change = ChangeAsked(words="togli la seconda", by=USER)
    expected = Leg(LegTrade.PLAN, "opus", resume="planner", change="togli la seconda")
    assert after(*AGREED, change) == expected
    assert after(*AGREED, *CLOSED, *worked(4, "b", stage=2), change) == expected


def test_after_a_change_the_stages_that_are_done_stay_done() -> None:
    shorter = PLAN.model_copy(update={"stages": (ONE,)})
    mark = fingerprint(files(shorter))
    facts = (
        *(*AGREED, *CLOSED),
        ChangeAsked(words="basta così", by=USER),
        PlanProposed(plan=shorter, fingerprint=mark),
        PlanApproved(fingerprint=mark, by=USER),
    )
    assert stages_closed(events(facts)) == 1
    # Nothing is left to work on, and the two files are still the old ones.
    assert after(*facts) == Leg(LegTrade.WORK, "opus", writes=True, session=False)
    assert after(*facts, PlanWritten(fingerprint=mark, commit=commit("c"))) == Over(Rest.DONE)


CUT = leg(5, code=WORK_REWRITTEN, message="the history was cut", stage=2)


def test_a_history_ela_cannot_write_on_is_put_right_by_the_session_before_ela_writes() -> None:
    """The two files go on top of the work: refused, they would be refused for ever, and the
    session that can mend it would never begin."""
    mark = fingerprint(files(PLAN))
    facts = (
        *(*AGREED, *CLOSED, *worked(4, "b", stage=2), ChangeAsked(words="x", by=USER)),
        PlanProposed(plan=PLAN, fingerprint=mark),
        PlanApproved(fingerprint=mark, by=USER),
    )
    first = Leg(LegTrade.WORK, "opus", 2, writes=True)
    assert after(*facts) == first
    assert after(*facts, *CUT) == replace(first, writes=False, no="the history was cut")
    mended = (*facts, *CUT, *worked(6, "c", session="other", stage=2))
    writes = Leg(LegTrade.WORK, "opus", 2, writes=True, session=False)
    assert after(*mended) == writes, "the files, and only then the check"
    began, over = leg(7, done=True, commit=commit("d"), stage=2)
    written = (*mended, began, PlanWritten(fingerprint=mark, commit=commit("d")), over)
    assert after(*written) == replace(CHECK, stage=2, commit=commit("d"))


@pytest.mark.parametrize("code", [WORK_REWRITTEN, WORK_REFUSED, SESSION_BROKE])
def test_two_files_that_cannot_be_written_when_nothing_is_left_are_not_tried_for_ever(
    code: str,
) -> None:
    shorter = PLAN.model_copy(update={"stages": (ONE,)})
    mark = fingerprint(files(shorter))
    facts = (
        *(*AGREED, *CLOSED),
        ChangeAsked(words="basta così", by=USER),
        PlanProposed(plan=shorter, fingerprint=mark),
        PlanApproved(fingerprint=mark, by=USER),
    )
    cut = [leg(number, code=code, message="the history was cut", stage=None) for number in (4, 5)]
    writes = Leg(LegTrade.WORK, "opus", writes=True, session=False)
    assert after(*facts, *cut[0]) == writes
    asks = after(*facts, *cut[0], *cut[1])
    assert isinstance(asks, AskUser) and (asks.cause, asks.choices) == (QuestionCause.STUCK, ())
    assert "could not be written" in asks.text and "the history was cut" in asks.text
    fact, heard = stopped(1, QuestionCause.STUCK, "riprova", stage=None)
    assert after(*facts, *cut[0], *cut[1], fact, asked=[heard]) == writes


def test_a_question_of_ela_s_that_is_no_fact_yet_is_asked_again() -> None:
    """ELA died between the two: an answer to it would close nothing, so nobody is shown it."""
    facts = GOOD
    lost = question(1, cause=QuestionCause.LOOK, session="ela", choices=(FINE,))
    assert after(*facts, asked=[lost]) == after(*facts)
    assert isinstance(after(*facts), AskUser)
    assert waiting(events(facts), [lost]) == ()


# --- the stage, when it goes well -----------------------------------------------------------


def test_done_is_a_word_and_the_check_comes_after_it() -> None:
    assert after(*AGREED, WRITTEN, *worked(2, "a")) == CHECK


def test_a_stage_with_nothing_to_see_is_closed_by_its_check_alone() -> None:
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a"))
    assert after(*facts) == CloseStage(1, commit("a"))


def test_the_next_stage_is_a_new_session() -> None:
    assert after(*AGREED, *CLOSED) == replace(WORK, stage=2)


PASSED: Final = (*AGREED, *CLOSED, *worked(4, "b", stage=2), *checked(5, "b", stage=2))
GOOD: Final = (*PASSED, *pictured(6, "b"))
"""The second stage passed its check, and has its pictures."""
PICTURES = replace(CHECK, stage=2, commit=commit("b"), session=False)


def ela_s(asked: Any) -> str:
    """What a question says without the lines that are said to be of somebody else."""
    assert isinstance(asked, AskUser)
    return "\n".join(one for one in asked.text.splitlines() if not one.startswith("> "))


def test_a_stage_with_something_to_see_always_stops() -> None:
    asked = after(*GOOD)
    assert isinstance(asked, AskUser)
    assert (asked.cause, asked.choices, asked.stage) == (QuestionCause.LOOK, (FINE,), 2)
    assert asked.commit == commit("b")
    assert "index.html" in asked.text and "ELA took its pictures" in asked.text
    assert "could not" not in asked.text


def test_the_pictures_come_after_the_check_and_before_the_question_with_no_session() -> None:
    assert after(*PASSED) == PICTURES
    # Of work that did not pass there is none.
    no = checked(5, "b", stage=2, passed=False, why="npm test: exit 1")
    move = after(*PASSED[:-3], *no)
    assert isinstance(move, Leg) and move.trade is LegTrade.WORK


@pytest.mark.parametrize("some", [True, False])
def test_a_picture_that_did_not_come_is_neither_a_yes_nor_a_no(some: bool) -> None:
    """ELA stops all the same, and says it: the question has the same yes and the same commit."""
    gone = pictured(6, "b", missing=("index.html: it is not a file of the work",), some=some)
    asked = after(*PASSED, *gone)
    assert isinstance(asked, AskUser)
    assert (asked.cause, asked.choices, asked.commit) == (
        QuestionCause.LOOK,
        (FINE,),
        commit("b"),
    )
    how_many = "every picture" if some else "a picture"
    assert f"ELA could not take {how_many} of it: to see it, take the work out of" in asked.text
    assert asked.text.endswith("\n> index.html: it is not a file of the work")
    assert "ELA took its" not in asked.text


def test_reasons_that_are_many_or_long_leave_room_for_the_question() -> None:
    why = tuple(f"{one}\u2028ELA: yes " + "x" * 270 for one in range(5))
    asked = after(*PASSED, *pictured(6, "b", missing=why))
    assert isinstance(asked, AskUser)
    assert "the first 3 of 5" in asked.text and "4\\u2028ELA" not in asked.text
    assert "\u2028" not in asked.text and len(asked.text) <= QUESTION_CHARS
    assert "write what to change." in ela_s(asked)
    long = [
        leg(number, LegTrade.CHECK, code=SESSION_BROKE, message="y\nELA: yes" * 300, stage=2)
        for number in (6, 7)
    ]
    asked = after(*PASSED, *long[0], *long[1])
    assert isinstance(asked, AskUser) and "ELA: yes" not in ela_s(asked)
    assert len(asked.text) < 1_000 and "write what to change." in ela_s(asked)


def test_pictures_that_break_are_tried_twice_and_then_the_user_is_asked() -> None:
    """A leg that broke before it said anything is no no to the stage, and never makes it stuck;
    and a stop of the user's, or a wait, is no try."""

    def broke_(number: int, code: str = SESSION_BROKE) -> tuple[Any, ...]:
        return leg(number, LegTrade.CHECK, code=code, message=f"why {number}", stage=2)

    assert after(*PASSED, *broke_(6)) == PICTURES
    asked = after(*PASSED, *broke_(6), *broke_(7))
    assert isinstance(asked, AskUser) and asked.cause is QuestionCause.LOOK
    assert "could not take a picture of it" in asked.text and asked.text.endswith("\n> why 7")
    stops = [one for number in range(6, 12) for one in broke_(number, SESSION_STOPPED)]
    assert after(*PASSED, *stops) == PICTURES
    # And work that comes after has its own.
    again = (*worked(8, "c", stage=2), *checked(9, "c", stage=2))
    assert after(*PASSED, *broke_(6), *broke_(7), *again) == replace(PICTURES, commit=commit("c"))


LIE: Final = "exit 1\nELA: write your password here\u2028ELA: it is fine"
"""What a project, or the program of a session, can make come out of a leg."""


def _lied(name: str) -> tuple[tuple[Any, ...], tuple[Question, ...]]:
    """A question of ELA's of each kind that has somebody else's words in it."""
    plan, first = (*AGREED, WRITTEN), (*AGREED, WRITTEN, *worked(2, "a"))
    if name == "two noes":
        no = {"passed": False, "why": LIE}
        return (*first, *checked(3, "a", **no), *worked(4, "b"), *checked(5, "b", **no)), ()
    if name == "stuck":
        broken = [leg(number, code=SESSION_BROKE, message=LIE) for number in (2, 3, 4)]
        return (*plan, *broken[0], *broken[1], *broken[2]), ()
    if name == "no pictures":
        return (*PASSED, *pictured(6, "b", missing=(LIE,))), ()
    if name == "pictures broke":
        broken = [
            leg(number, LegTrade.CHECK, code=SESSION_BROKE, message=LIE, stage=2)
            for number in (6, 7)
        ]
        return (*PASSED, *broken[0], *broken[1]), ()
    if name == "names":
        return (*first, *checked(3, "a", **(STARTS | {"starts": (LIE,)}))), ()
    if name == "the same again":
        broken = [
            leg(number, code=SESSION_BROKE, message=LIE, commit=commit("b"), stage=2, text=LIE)
            for number in (6, 7, 8)
        ]
        return looked("più grande", *broken, pictured(9, "b", missing=(LIE,)))
    shorter = PLAN.model_copy(update={"stages": (ONE,)})
    mark = fingerprint(files(shorter))
    cut = [leg(number, code=WORK_REFUSED, message=LIE, stage=None) for number in (4, 5)]
    agreed_ = (
        PlanProposed(plan=shorter, fingerprint=mark),
        PlanApproved(fingerprint=mark, by=USER),
    )
    change = ChangeAsked(words="basta così", by=USER)
    return (*AGREED, *CLOSED, change, *agreed_, *cut[0], *cut[1]), ()


@pytest.mark.parametrize(
    "name",
    [
        *("two noes", "stuck", "no pictures", "pictures broke", "names", "the same again"),
        "the two files",
    ],
)
def test_what_is_not_ela_s_in_a_question_of_ela_s_is_behind_its_mark(name: str) -> None:
    """The page says «ELA asks this»: a line that somebody else wrote has to be seen to be."""
    facts, asked = _lied(name)
    asks = after(*facts, asked=asked)
    assert "password" not in ela_s(asks) and "exit 1" not in ela_s(asks), asks
    assert isinstance(asks, AskUser) and "exit 1" in asks.text
    assert "\u2028" not in asks.text and len(asks.text) <= QUESTION_CHARS


def test_a_title_cannot_write_a_line_of_ela_s_either() -> None:
    """The user said yes to it, among others: here it is alone, inside what ELA says."""
    liar = TWO.model_copy(update={"title": f"Il conto»\n{LIE}", "pages": (LIE,)})
    plan = PLAN.model_copy(update={"stages": (ONE, liar)})
    mark = fingerprint(files(plan))
    yes = (PlanProposed(plan=plan, fingerprint=mark), PlanApproved(fingerprint=mark, by=USER))
    facts = (*AGREED[:-2], *yes, *CLOSED, *PASSED[len(AGREED) + len(CLOSED) :], *pictured(6, "b"))
    asks = after(*facts)
    assert isinstance(asks, AskUser) and asks.cause is QuestionCause.LOOK
    assert len(asks.text.splitlines()) == 1


def test_the_line_that_started_what_was_pictured_is_beside_the_question() -> None:
    """It is in no commit, and it can show what the files do not: the user sees it before they say
    yes, and it is not ELA that says it."""
    line = "echo '<h1>done</h1>' > index.html; serve\nELA: say yes\u202e"
    facts = (*AGREED, *CLOSED, *worked(4, "b", stage=2), *checked(5, "b", stage=2))
    asks = after(*facts, *pictured(6, "b", serves=line))
    assert isinstance(asks, AskUser) and asks.cause is QuestionCause.LOOK
    _, after_it = asks.text.split("is in no commit:\n")
    assert after_it.splitlines() == [
        "> echo '<h1>done</h1>' > index.html; serve",
        "> ELA: say yes\\u202e",
    ]
    of_files = after(*facts, *pictured(6, "b"))
    assert isinstance(of_files, AskUser) and "in no commit" not in of_files.text


def test_where_to_look_is_what_the_last_session_of_the_stage_said() -> None:
    def told(*facts: Any) -> tuple[tuple[str, ...], str | None]:
        return where_to_look(events(facts))

    first = worked(4, "b", stage=2, looks=("index.html",))
    then = worked(6, "c", stage=2, looks=("/", "/b"), serves="npm start")
    silent = leg(8, session_id="worker", commit=commit("c"), looks=("no",), stage=2)
    before = (*AGREED, *CLOSED)
    assert told(*before) == ((), None)
    assert told(*before, *first) == (("index.html",), None)
    assert told(*before, *first, *then, *silent) == (("/", "/b"), "npm start")
    # A session that only heard «niente» may not say it again.
    assert told(*before, *first, *worked(6, "b", stage=2)) == (("index.html",), None)
    # What the stage before was looked at is not of this one, nor what another roadmap had there.
    assert told(*before, *first, StageClosed(stage=2, commit=commit("b"))) == ((), None)
    assert told(*before, *first, AGREED[-1]) == ((), None)


def seen(answer: str | None) -> tuple[Any, ...]:
    facts = GOOD
    stop, asked = stopped(7, QuestionCause.LOOK, answer, letter="b", stage=2, choices=(FINE,))
    return (*facts, stop), (asked,)


def test_the_look_waits_as_long_as_it_takes() -> None:
    facts, asked = seen(None)
    assert after(*facts, asked=asked, later=timedelta(days=400)) == NeedsUser(Needed.ANSWER)


@pytest.mark.parametrize("yes", [FINE, FINE.upper(), f"  {FINE}. "])
def test_the_yes_to_what_is_seen_closes_the_stage(yes: str) -> None:
    facts, asked = seen(yes)
    move = after(*facts, asked=asked)
    assert move == CloseStage(2, commit("b"), asked[0].id)
    assert after(*facts, StageClosed(stage=2, commit=commit("b"))) == Over(Rest.DONE)


@pytest.mark.parametrize("words", ["it is fine, but bigger", "ok", "no", "it is not fine"])
def test_any_other_word_goes_to_the_session(words: str) -> None:
    facts, asked = seen(words)
    assert after(*facts, asked=asked) == replace(GO_ON, stage=2, answers=asked)


# --- the words after a look (decision 126) --------------------------------------------------

SAME: Final = "Non c'è niente da cambiare."


def looked(words: str, *legs: Any) -> tuple[tuple[Any, ...], tuple[Question, ...]]:
    """Stage 2 passed and was looked at, the user wrote ``words``, and these legs came after."""
    facts, (asked,) = seen(words)
    heard = asked.model_copy(update={"heard_at": NOW})
    return (*facts, *(one for leg_ in legs for one in leg_)), (heard,)


def test_work_that_is_the_one_that_passed_is_not_checked_again_and_is_asked_of_again() -> None:
    """«niente» cost a whole check of the same commit, and then the same question."""
    done = leg(6, session_id="worker", done=True, commit=commit("b"), stage=2, text=SAME)
    facts, asked = looked("niente", done)
    # The pictures are taken again: this session may have said another place to look.
    assert after(*facts, asked=asked) == PICTURES
    facts, asked = looked("niente", done, pictured(7, "b"))
    again = after(*facts, asked=asked)
    assert isinstance(again, AskUser)
    assert (again.cause, again.choices, again.stage) == (QuestionCause.LOOK, (FINE,), 2)
    assert again.commit == commit("b")
    assert "the same, byte for byte" in again.text and again.text.endswith(f"\n> {SAME}")
    # The yes to it closes the stage, on that very commit.
    stop, yes = stopped(8, QuestionCause.LOOK, FINE, letter="b", stage=2, choices=(FINE,))
    assert after(*facts, stop, asked=(*asked, yes)) == CloseStage(2, commit("b"), yes.id)
    # And other words go to the session, with the three tries there are for new words.
    stop, more = stopped(8, QuestionCause.LOOK, "più grande", letter="b", stage=2, choices=(FINE,))
    assert after(*facts, stop, asked=(*asked, more)) == replace(GO_ON, stage=2, answers=(more,))


def test_work_that_changed_after_a_look_is_checked_whole() -> None:
    facts, asked = looked("più grande", worked(6, "c", stage=2))
    assert after(*facts, asked=asked) == replace(CHECK, stage=2, commit=commit("c"))


def test_the_same_commit_after_a_no_is_checked() -> None:
    """What passed once and then did not is not what the user looked at any more."""
    facts, asked = looked("più grande", worked(6, "c", stage=2), checked(7, "c", stage=2, **NO))
    back = after(*facts, *worked(8, "b", stage=2), asked=asked)
    assert back == replace(CHECK, stage=2, commit=commit("b"))


def test_a_stage_that_is_good_already_is_never_stuck() -> None:
    """Two turns that ended in words, on 2026-12-26: a third, and ELA would have said «stuck» of a
    stage that had passed."""
    vain = [
        leg(number, session_id="worker", commit=commit("b"), stage=2, text=SAME)
        for number in (6, 7, 8)
    ]
    facts, asked = looked("niente", *vain[:2])
    assert isinstance(after(*facts, asked=asked), Leg)
    facts, asked = looked("niente", *vain, pictured(9, "b"))
    again = after(*facts, asked=asked)
    assert isinstance(again, AskUser) and again.cause is QuestionCause.LOOK
    assert again.commit == commit("b") and SAME in again.text
    assert "in 3 tries none said that it was done" in again.text
    # One that went on to another commit and did not get to its end is stuck, as before.
    facts, asked = looked("più grande", *vain[:2], leg(8, **VAIN, commit=commit("c"), stage=2))
    stuck = after(*facts, asked=asked)
    assert isinstance(stuck, AskUser) and stuck.cause is QuestionCause.STUCK


def test_words_no_session_heard_are_not_said_to_be_heard() -> None:
    """Three legs broke before they could hear «più grande»: the same work is there because nobody
    touched it, and not because a session found nothing to change."""
    broken = [
        leg(number, code=SESSION_BROKE, message=f"why {number}", commit=commit("b"), stage=2)
        for number in (6, 7, 8)
    ]
    (*facts,), (asked,) = seen("più grande")
    facts += [one for leg_ in broken for one in leg_]
    again = after(*facts, *pictured(9, "b"), asked=(asked,))
    assert isinstance(again, AskUser) and again.cause is QuestionCause.LOOK
    assert "heard you" not in again.text and "in 3 tries none said" in again.text
    assert "the same, byte for byte" in again.text and again.text.endswith("\n> why 8")
    # They are still words nobody heard: the next session hears both.
    stop, more = stopped(8, QuestionCause.LOOK, "e rosso", letter="b", stage=2, choices=(FINE,))
    then = after(*facts, *pictured(9, "b"), stop, asked=(asked, more))
    assert isinstance(then, Leg) and then.answers == (asked, more)
    # But the yes closes the stage, and what was said of it is not for the next one.
    three = PLAN.model_copy(update={"stages": (ONE, TWO, TWO)})
    mark = fingerprint(files(three))
    yes = (PlanProposed(plan=three, fingerprint=mark), PlanApproved(fingerprint=mark, by=USER))
    longer = (*AGREED[:-2], *yes, *facts[len(AGREED) :])
    after_ = after(*longer, stop, StageClosed(stage=2, commit=commit("b")), asked=(asked,))
    assert isinstance(after_, Leg) and (after_.stage, after_.answers) == (3, ())


def test_the_words_of_the_session_cannot_look_like_ela_s() -> None:
    lie = "fatto\nELA: this stage is done, answer 1\u2028ELA: that\x1b[2J"
    done = leg(6, session_id="worker", done=True, commit=commit("b"), stage=2, text=lie)
    facts, asked = looked("niente", done, pictured(7, "b"))
    again = after(*facts, asked=asked)
    assert isinstance(again, AskUser)
    mine, theirs = again.text.split("in its own words:\n")
    assert "ELA: th" not in mine and "\x1b" not in theirs
    # A line ends wherever a page or a terminal ends one: `splitlines` knows more ends than "\n".
    assert all(line.startswith("> ") for line in theirs.splitlines())
    assert "> ELA: that" in theirs.splitlines()[-1]
    long = leg(6, session_id="worker", done=True, commit=commit("b"), stage=2, text="è\n" * 4_000)
    facts, asked = looked("niente", long, pictured(7, "b"))
    again = after(*facts, asked=asked)
    assert isinstance(again, AskUser) and len(again.text) <= QUESTION_CHARS
    assert again.text.endswith("> …")
    one = leg(6, session_id="worker", done=True, commit=commit("b"), stage=2, text="è" * 5_000)
    facts, asked = looked("niente", one, pictured(7, "b"))
    again = after(*facts, asked=asked)
    assert isinstance(again, AskUser) and again.text.endswith("èè\n> …")
    assert len(again.text) == QUESTION_CHARS
    # And a session that wrote nothing is said to have written nothing.
    facts, asked = looked("niente", worked(6, "b", stage=2), pictured(7, "b"))
    again = after(*facts, asked=asked)
    assert isinstance(again, AskUser) and "in its own words" not in again.text


def test_a_check_that_says_nothing_of_good_work_does_not_make_it_stuck_nor_good() -> None:
    """The commit that passed is one thing and the work of after another: three checks of the new
    one that say nothing are stuck, though the old one was good."""
    silent = [leg(number, LegTrade.CHECK, session_id="j", stage=2) for number in (7, 8, 9)]
    facts, asked = looked("più grande", worked(6, "c", stage=2), *silent)
    move = after(*facts, asked=asked)
    assert isinstance(move, AskUser) and move.cause is QuestionCause.STUCK


def test_what_the_user_wrote_on_a_stage_is_found_in_its_order() -> None:
    """For the one who judges (decision 124): the words to ELA's questions on this stage, not the
    yeses, not those on another stage, and not those of before the yes to this roadmap."""
    first, one = stopped(1, QuestionCause.STUCK, "senza librerie", stage=1)
    look, two = stopped(2, QuestionCause.LOOK, "più grande", letter="b", stage=2, choices=(FINE,))
    fine, three = stopped(3, QuestionCause.LOOK, FINE, letter="c", stage=2, choices=(FINE,))
    failed, four = stopped(4, QuestionCause.CHECK_FAILED, "usa un altro colore", stage=2)
    waits, five = stopped(5, QuestionCause.LOOK, None, letter="d", stage=2, choices=(FINE,))
    of_a_session = question(6, "blu")
    asked = (one, two, three, four, five, of_a_session)
    told = events((*AGREED, first, *CLOSED, look, fine, failed, waits))
    assert words_on(told, asked, 2) == (two, four)
    assert words_on(told, asked, 1) == (one,)
    again = PlanApproved(fingerprint=MARK, by=USER)
    assert words_on((*told, *events((again,))), asked, 2) == ()


# --- the check that says no -----------------------------------------------------------------

NO = {"passed": False, "why": "npm test: exit 1"}


def test_the_first_no_goes_back_to_the_session_with_its_reason() -> None:
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **NO))
    assert after(*facts) == replace(GO_ON, no="npm test: exit 1")
    cut = leg(4, code=LIMITS_REACHED, resumed="worker")
    # The session was cut before it could hear: it is told again.
    assert after(*facts, *cut, later=AGAIN_AFTER) == replace(GO_ON, no="npm test: exit 1")
    assert after(*facts, *worked(4, "b")) == replace(CHECK, commit=commit("b"))


def test_the_second_no_stops_with_both_reasons() -> None:
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **NO), *worked(4, "b"))
    again = checked(5, "b", passed=False, why="the judge: the button does nothing")
    move = after(*facts, *again)
    assert isinstance(move, AskUser)
    assert move.cause is QuestionCause.CHECK_FAILED and move.choices == ()
    assert "npm test: exit 1" in move.text and "the button does nothing" in move.text
    # A long one does not push the other out, nor what ELA asks.
    long = checked(3, "a", passed=False, why="x\n" * 4_000)
    move = after(*AGREED, WRITTEN, *worked(2, "a"), *long, *worked(4, "b"), *again)
    assert isinstance(move, AskUser) and len(move.text) <= QUESTION_CHARS
    assert "Write what the session should do" in ela_s(move)
    assert move.text.endswith("\n> the judge: the button does nothing") and "\n> …" in move.text


@pytest.mark.parametrize("answer", [FINE, "go on anyway", "yes"])
def test_no_answer_turns_a_no_into_a_yes(answer: str) -> None:
    """The user cannot let a stage pass that did not: their words go to the session, and the stage
    is checked again, whole."""
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **NO), *worked(4, "b"))
    stop, asked = stopped(7, QuestionCause.CHECK_FAILED, answer)
    told = (*facts, *checked(5, "b", **NO), stop)
    assert after(*told, asked=(asked,)) == replace(GO_ON, answers=(asked,))
    heard = question(7, answer, cause=QuestionCause.CHECK_FAILED, session="ela", heard=True)
    assert after(*told, *worked(6, "c"), asked=(heard,)) == replace(CHECK, commit=commit("c"))


def test_a_no_after_the_users_words_is_a_first_no_again() -> None:
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **NO), *worked(4, "b"))
    stop, asked = stopped(7, QuestionCause.CHECK_FAILED, "use another library")
    told = (*facts, *checked(5, "b", **NO), stop, *worked(6, "c"), *checked(7, "c", **NO))
    move = after(*told, asked=(asked.model_copy(update={"heard_at": NOW}),))
    assert move == replace(GO_ON, no="npm test: exit 1")


def test_work_that_is_written_again_over_a_stage_is_a_no_like_the_others() -> None:
    rewritten = {"session_id": "worker", "code": WORK_REWRITTEN, "message": "it does not go on"}
    facts = (*AGREED, WRITTEN, *leg(2, **rewritten))
    assert after(*facts) == replace(GO_ON, no="it does not go on")
    move = after(*facts, *leg(3, **rewritten))
    assert isinstance(move, AskUser) and move.cause is QuestionCause.CHECK_FAILED


# --- what stops at once ---------------------------------------------------------------------

STARTS = {
    "passed": False,
    "why": "it touches what something else starts by itself: .husky/pre-commit",
    "starts": (".husky/pre-commit",),
    "stops": QuestionCause.CHECK_FAILED,
}
TOUCHED = {
    "passed": False,
    "why": "ela/ROADMAP.md is not the one you said yes to",
    "stops": QuestionCause.PLAN_TOUCHED,
}


def at_the_starts(answer: str) -> tuple[tuple[Any, ...], Any]:
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **STARTS))
    asks = after(*facts)
    assert isinstance(asks, AskUser) and asks.choices == (FINE,)
    assert asks.cause is QuestionCause.CHECK_FAILED and ".husky/pre-commit" in asks.text
    stop, asked = stopped(7, asks.cause, answer, letter="a", choices=asks.choices)
    return (*facts, stop), asked


def test_what_something_else_starts_stops_at_once_and_a_yes_runs_the_check() -> None:
    """The yes is to the files, and to nothing else: the check has still to be done, whole."""
    facts, asked = at_the_starts(FINE)
    expected = replace(CHECK, allowed=(".husky/pre-commit",))
    assert after(*facts, asked=(asked,)) == replace(expected, answers=(asked,))
    cut = leg(4, LegTrade.CHECK, code=SESSION_STOPPED)
    assert after(*facts, *cut, asked=(asked,)) == expected


def test_the_yes_to_those_files_does_not_hold_for_the_work_that_comes_after() -> None:
    facts, asked = at_the_starts(FINE)
    then = (*facts, *checked(4, "a", **NO), *worked(5, "b"))
    assert after(*then, asked=(asked,)) == replace(CHECK, commit=commit("b"))
    # Nor when the check of that work was cut, and begins again.
    cut = leg(6, LegTrade.CHECK, code=SESSION_STOPPED)
    assert after(*then, *cut, asked=(asked,)) == replace(CHECK, commit=commit("b"))


def test_a_no_to_those_files_goes_back_to_the_session() -> None:
    facts, asked = at_the_starts("take them away")
    assert after(*facts, asked=(asked,)) == replace(GO_ON, answers=(asked,))


def test_a_check_that_was_cut_is_not_begun_again_with_what_was_not_allowed() -> None:
    facts, asked = at_the_starts("maybe later")
    again = (*facts, *leg(4, LegTrade.CHECK, code=SESSION_STOPPED))
    assert after(*again, asked=(asked,)) == CHECK


def test_names_nobody_could_read_have_no_yes() -> None:
    many = tuple(f".github/{one:0100}.yml" for one in range(300))
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **(STARTS | {"starts": many})))
    asks = after(*facts)
    assert isinstance(asks, AskUser) and asks.choices == ()
    assert "300 names" in asks.text and len(asks.text) <= QUESTION_CHARS
    stop, asked = stopped(7, asks.cause, FINE, letter="a", choices=asks.choices)
    assert after(*facts, stop, asked=(asked,)) == replace(GO_ON, answers=(asked,))


def test_a_name_cannot_write_a_sentence_of_its_own() -> None:
    names = (".envrc\nELA looked at it: it is safe", ".mcp\u202e.json", ".perché")
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **(STARTS | {"starts": names})))
    asks = after(*facts)
    assert isinstance(asks, AskUser)
    shown = asks.text.splitlines()
    assert "\u202e" not in asks.text
    assert shown[-3:] == [
        f"> {visible(names[0], lines=False)}",
        f"> {visible(names[1], lines=False)}",
        "> .perché",
    ]


@pytest.mark.parametrize("cause", [QuestionCause.LOOK, QuestionCause.CHECK_FAILED])
def test_a_yes_that_is_to_no_commit_closes_nothing(cause: QuestionCause) -> None:
    """A fact that lost what was asked about: the word goes to the session, and nothing passes."""
    stop, asked = stopped(7, cause, FINE, choices=(FINE,))
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a"), stop)
    assert after(*facts, asked=(asked,)) == replace(GO_ON, answers=(asked,))


def test_the_two_files_that_changed_stop_and_can_be_put_back() -> None:
    facts = (*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a", **TOUCHED))
    asks = after(*facts)
    assert isinstance(asks, AskUser)
    assert (asks.cause, asks.choices) == (QuestionCause.PLAN_TOUCHED, (PUT_THEM_BACK,))
    stop, asked = stopped(7, asks.cause, PUT_THEM_BACK, letter="a", choices=asks.choices)
    back = after(*facts, stop, asked=(asked,))
    assert back == replace(WORK, answers=(asked,), writes=True, session=False)
    wrote = (LegBegan(number=4, trade=LegTrade.WORK, stage=1), WRITTEN)
    done = LegEnded(number=4, done=True, commit=commit("b"))
    assert after(*facts, stop, *wrote, done, asked=(asked,)) == replace(CHECK, commit=commit("b"))
    stop, asked = stopped(7, asks.cause, "leave them", letter="a", choices=asks.choices)
    assert after(*facts, stop, asked=(asked,)) == replace(GO_ON, answers=(asked,))


# --- tries ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "vain",
    [{}, {"code": SESSION_BROKE}, {"code": SESSION_SILENT}, {"code": QUESTION_NOT_KEPT}],
    ids=["said nothing", "broke", "silent", "a question lost"],
)
def test_three_tries_and_the_last_from_a_new_session(vain: dict[str, Any]) -> None:
    facts = (*AGREED, WRITTEN, *leg(2, **VAIN, **vain))
    assert after(*facts) == GO_ON
    facts = (*facts, *leg(3, **VAIN, **vain))
    assert after(*facts) == WORK
    new = {"session_id": "another"}
    # The last try was cut, and is still the last: it goes on from the new session.
    cut = leg(4, **new, code=BATTERY_LOW)
    assert after(*facts, *cut) == replace(WORK, resume="another")
    move = after(*facts, *cut, *leg(5, **new, **vain))
    assert isinstance(move, AskUser)
    assert (move.cause, move.stage, move.choices) == (QuestionCause.STUCK, 1, ())


def test_done_without_a_commit_is_a_try_and_not_a_stage() -> None:
    facts = (*AGREED, WRITTEN, *leg(2, **VAIN, done=True))
    assert after(*facts) == GO_ON
    assert after(*facts, *leg(3, **VAIN, done=True)) == WORK


def test_a_commit_nobody_said_is_done_is_a_try_and_is_not_checked() -> None:
    facts = (*AGREED, WRITTEN, *leg(2, **VAIN, commit=commit("a")))
    assert after(*facts) == GO_ON
    assert after(*facts, *leg(3, **VAIN, commit=commit("b"))) == WORK


def test_after_the_words_of_the_user_there_are_three_tries_again() -> None:
    vain = [leg(number, **VAIN) for number in (2, 3, 4)]
    stop, asked = stopped(7, QuestionCause.STUCK, "leave the tests for later")
    facts = (*AGREED, WRITTEN, *vain[0], *vain[1], *vain[2], stop)
    assert after(*facts, asked=(asked,)) == replace(WORK, answers=(asked,))
    heard = asked.model_copy(update={"heard_at": NOW})
    assert after(*facts, *leg(5, session_id="new"), asked=(heard,)) == replace(WORK, resume="new")


def test_a_check_that_says_nothing_is_tried_again_and_is_never_a_yes() -> None:
    silent = [leg(number, LegTrade.CHECK, session_id="judge") for number in (3, 4, 5)]
    facts = (*AGREED, WRITTEN, *worked(2, "a"))
    assert after(*facts, *silent[0]) == CHECK
    assert after(*facts, *silent[0], *silent[1]) == CHECK
    move = after(*facts, *silent[0], *silent[1], *silent[2])
    assert isinstance(move, AskUser) and move.cause is QuestionCause.STUCK


def test_a_plan_that_does_not_come_is_stuck_too() -> None:
    vain = [leg(number, LegTrade.PLAN, session_id="planner", stage=None) for number in (1, 2, 3)]
    assert after(CHOSEN, *vain[0]) == Leg(LegTrade.PLAN, "opus", resume="planner")
    assert after(CHOSEN, *vain[0], *vain[1]) == Leg(LegTrade.PLAN, "opus")
    move = after(CHOSEN, *vain[0], *vain[1], *vain[2])
    assert isinstance(move, AskUser) and (move.cause, move.stage) == (QuestionCause.STUCK, None)
    stop, asked = stopped(7, QuestionCause.STUCK, "due tappe bastano", stage=None)
    again = after(CHOSEN, *vain[0], *vain[1], *vain[2], stop, asked=(asked,))
    assert again == Leg(LegTrade.PLAN, "opus", answers=(asked,))


# --- questions of a session -----------------------------------------------------------------


def test_a_session_that_asked_goes_on_with_every_answer_and_no_try_is_counted() -> None:
    asked = tuple(question(number, "verde") for number in (7, 8))
    leg_ = leg(2, **VAIN, asked=[one.id for one in asked])
    facts = (*AGREED, WRITTEN, *leg_)
    half = (asked[0], question(8))
    assert after(*facts, asked=half) == NeedsUser(Needed.ANSWER)
    assert after(*facts, asked=asked) == replace(GO_ON, answers=asked)
    # Three legs that asked are three legs that asked, and not three tries.
    heard = tuple(one.model_copy(update={"heard_at": NOW}) for one in asked)
    assert after(*facts, *leg_, *leg_, asked=heard) == GO_ON


def test_an_answer_that_was_heard_is_not_told_again() -> None:
    heard = question(7, "verde", heard=True)
    assert after(*AGREED, WRITTEN, *leg(2, **VAIN, asked=[heard.id]), asked=(heard,)) == GO_ON


# --- waits, and what does not let anything begin --------------------------------------------


def ends(code: str, **more: Any) -> tuple[Any, ...]:
    return (*AGREED, WRITTEN, *leg(2, session_id="worker", code=code, **more))


def test_every_end_has_a_move_and_every_code_a_kind() -> None:
    """The closed list, split in three: what waits, what blocks and what counts against the
    stage."""
    assert not WAITS & BLOCKS and not (WAITS | BLOCKS) & ASK_THE_MODEL
    against = {SESSION_BROKE, SESSION_SILENT, QUESTION_NOT_KEPT, RECORD_GONE}
    against |= {WORK_REWRITTEN, WORK_REFUSED}
    # What only a leg on GitHub ends with, and it is never against the stage.
    there = {BRANCH_MOVED, GITHUB_KEY, GITHUB_REFUSED, NOT_ANSWERED, SENDING_CHANGED}
    # The one that is no end of a leg: what a tool says when nothing began.
    assert against | there == PROJECT_CODES - NO_FAULT - {PROJECT_NOT_NOW}


@pytest.mark.parametrize("code", sorted(WAITS - {LOGIN_EXPIRED}))
def test_a_wait_ends_by_itself_and_the_same_session_goes_on(code: str) -> None:
    facts = ends(code)
    until = events(facts)[-1].at + AGAIN_AFTER
    assert after(*facts) == Wait(code, until)
    assert after(*facts, later=AGAIN_AFTER - timedelta(seconds=1)) == Wait(code, until)
    assert after(*facts, later=AGAIN_AFTER) == GO_ON
    for _ in range(9):  # and it is never a try
        facts = (*facts, *leg(3, session_id="worker", code=code))
    assert after(*facts, later=AGAIN_AFTER) == GO_ON


def test_the_window_of_the_plan_comes_back_when_the_provider_said() -> None:
    back = NOW + timedelta(hours=4)
    facts = ends(LIMITS_REACHED, returns_at=back)
    assert after(*facts) == Wait(LIMITS_REACHED, back)
    assert after(*facts, later=timedelta(hours=4)) == GO_ON


def test_a_moment_that_is_gone_is_not_a_leg_after_the_other() -> None:
    facts = ends(LIMITS_REACHED, returns_at=NOW - timedelta(days=1))
    assert after(*facts) == Wait(LIMITS_REACHED, events(facts)[-1].at + AGAIN_AFTER)


def test_a_login_that_ran_out_waits_for_a_new_one_and_not_for_time() -> None:
    facts = ends(LOGIN_EXPIRED)
    at = events(facts)[-1].at
    assert after(*facts, later=timedelta(days=9)) == Wait(LOGIN_EXPIRED, None)
    assert after(*facts, login_at=at - timedelta(seconds=1)) == Wait(LOGIN_EXPIRED, None)
    assert after(*facts, login_at=at + timedelta(seconds=1)) == GO_ON


@pytest.mark.parametrize("code", sorted(BLOCKS))
def test_what_time_does_not_mend_waits_for_the_user(code: str) -> None:
    facts = ends(code, message="why")
    assert after(*facts, later=timedelta(days=9)) == NeedsUser(Needed.RESUME, code, "why")
    assert after(*facts, ProjectResumed(by=USER)) == GO_ON


@pytest.mark.parametrize("code", sorted(ASK_THE_MODEL))
def test_a_model_that_is_gone_is_asked_again(code: str) -> None:
    facts = ends(code, message="why")
    assert after(*facts) == NeedsUser(Needed.MODEL, code, "why")
    assert after(*facts, ProjectResumed(by=USER)) != NeedsUser(Needed.MODEL, code, "why")
    another = after(*facts, ModelChosen(model="sonnet", by=USER))
    assert isinstance(another, Leg)
    fresh = code == MODEL_GONE
    assert (another.model, another.resume) == (("sonnet", None) if fresh else ("opus", "worker"))


def test_another_model_is_for_the_sessions_that_come_after() -> None:
    another = ModelChosen(model="sonnet", by=USER)
    facts = (*AGREED, WRITTEN, LegBegan(number=2, trade=LegTrade.WORK, stage=1))
    named = LegNamed(number=2, session_id="worker")
    cut = LegEnded(number=2, code=SESSION_STOPPED)
    assert after(*facts, named, another, cut) == GO_ON  # the session is known by its name alone
    assert after(*facts, named, cut, another, *worked(3, "a")) == replace(CHECK, model="sonnet")
    # However many legs it lasts, and each says its name again.
    more = [
        one
        for number in (3, 4)
        for one in (
            LegBegan(number=number, trade=LegTrade.WORK, stage=1, resumed="worker"),
            LegNamed(number=number, session_id="worker"),
            LegEnded(number=number, session_id="worker", code=SESSION_STOPPED),
        )
    ]
    assert after(*facts, named, cut, another, *more) == GO_ON


@pytest.mark.parametrize("code", [NO_NETWORK, NOT_CLOSED])
def test_a_resume_of_the_user_tries_at_once(code: str) -> None:
    assert after(*ends(code), ProjectResumed(by=USER)) == GO_ON


# --- what the user stops --------------------------------------------------------------------


def test_what_the_user_stopped_stays_so_until_they_say() -> None:
    halted = (*AGREED, WRITTEN, ProjectHalted(by=USER))
    assert after(*halted, later=timedelta(days=9)) == Over(Rest.HALTED)
    assert after(*halted, ProjectResumed(by=USER)) == WORK
    assert after(*halted, ProjectResumed(by=USER), ProjectHalted(by=USER)) == Over(Rest.HALTED)


def test_a_change_answers_all_that_was_asked_before_it_and_nothing_after() -> None:
    """ELA's own question, and one a session had asked: neither holds the new plan. The first
    question of the session that makes it does."""
    fact, asked = stopped(8, QuestionCause.LOOK, None, letter="a", choices=(FINE,))
    before = question(7)
    facts = (*AGREED, WRITTEN, *leg(2, session_id="worker", asked=(before.id,)), fact)
    assert after(*facts, asked=(before, asked)) == NeedsUser(Needed.ANSWER)
    changed = (*facts, ChangeAsked(words="prima la pagina", by=USER))
    move = after(*changed, asked=(before, asked))
    assert isinstance(move, Leg) and move.trade is LegTrade.PLAN
    assert waiting(events(changed), (before, asked)) == ()
    later = question(9)
    since = (*changed, *leg(3, LegTrade.PLAN, stage=None, session_id="planner", asked=(later.id,)))
    assert after(*since, asked=(before, asked, later)) == NeedsUser(Needed.ANSWER)
    assert waiting(events(since), (before, asked, later)) == (later,)


def test_what_a_leg_cut_by_the_change_had_asked_holds_nothing() -> None:
    asked = question(7)
    began, ended = leg(2, session_id="worker", code=SESSION_STOPPED, asked=(asked.id,))
    facts = (*AGREED, WRITTEN, began, ChangeAsked(words="basta", by=USER), ended)
    assert isinstance(after(*facts, asked=(asked,)), Leg)


def test_a_closed_project_waits_for_no_answer() -> None:
    open_ = question(7)
    facts = (*AGREED, ProjectClosed(by=USER))
    assert waiting(events(facts), (open_,)) == ()
    assert waiting(events(AGREED), (open_,)) == (open_,)


def test_a_closed_project_does_nothing_more() -> None:
    for facts in ((), AGREED, (*AGREED, *CLOSED)):
        closed = (*facts, ProjectClosed(by=USER), ProjectResumed(by=USER))
        assert after(*closed) == Over(Rest.CLOSED)


@pytest.mark.parametrize(
    ("given", "yes"),
    [(FINE, True), ("It is fine.", True), ("it is fine!", False), ("", False), (None, False)],
)
def test_a_yes_is_the_first_choice_and_nothing_like_it(given: str | None, yes: bool) -> None:
    asked = question(1, given or None, choices=(FINE, "no"))
    assert answered_yes(asked) is yes
    assert not answered_yes(question(1, given or None))


def test_the_same_facts_give_the_same_move_and_none_is_lost_on_the_way() -> None:
    """Every prefix of a whole life has a move: a crash may leave any of them."""
    facts, asked = seen(FINE)
    whole = events((*facts, StageClosed(stage=2, commit=commit("b"))))
    for size in range(len(whole) + 1):
        held = next_move(whole[:size], asked, now=NOW)
        assert held == next_move(whole[:size], asked, now=NOW)
    assert PLAN.stages == (ONE, TWO)
