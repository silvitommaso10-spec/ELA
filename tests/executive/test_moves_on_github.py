"""What comes next when the work goes to GitHub (M14.7, ADR 0085 §5-§8)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any, Final
from uuid import UUID

import pytest

from ela.domain import (
    SILENT,
    TO_GITHUB,
    ApprovalId,
    ChangeAsked,
    LegBegan,
    LegTrade,
    PlanApproved,
    PlanProposed,
    ProjectClosed,
    ProjectHalted,
    ProjectResumed,
    Question,
    QuestionCause,
    RemoteSays,
    RepositoryNamed,
    SendingAsked,
    SendingRefused,
    StageClosed,
    TaskId,
    WholeApproved,
)
from ela.executive.moves import (
    AGAIN_AFTER,
    BLOCKS,
    FINE,
    TRIED_AGAIN,
    WAITS,
    AskUser,
    CloseStage,
    Leg,
    Needed,
    NeedsUser,
    Over,
    Rest,
    Wait,
    words_on,
)
from ela.executive.remote import (
    GO_ON_WITHOUT,
    LOOK_AT_THEM_AGAIN,
    TRY_AGAIN,
    WITHOUT_GITHUB,
)
from ela.executive.roadmap import files, fingerprint
from ela.ports import (
    BRANCH_MOVED,
    GITHUB_BUSY,
    GITHUB_KEY,
    GITHUB_REFUSED,
    LOGIN_EXPIRED,
    NO_FENCE,
    NO_NETWORK,
    NOT_ANSWERED,
    SENDING_CHANGED,
    SESSION_BROKE,
    SESSION_STOPPED,
)
from tests.domain.projects import USER
from tests.executive.told import (
    AGREED,
    CLOSED,
    MARK,
    NAMED,
    ONE,
    PLAN,
    WRITTEN,
    after,
    checked,
    commit,
    events,
    leg,
    pictured,
    pulled,
    pushed,
    ran,
    stopped,
    worked,
)

PUSH: Final = Leg(LegTrade.PUSH, "opus", 1, commit=commit("a"), session=False)
PULL: Final = replace(PUSH, trade=LegTrade.PULL_REQUEST)
CHECKS: Final = replace(PUSH, trade=LegTrade.CHECKS)
WORK: Final = Leg(LegTrade.WORK, "opus", 1, resume="worker")
CLOSE: Final = CloseStage(1, commit("a"))

PASSED: Final = (*AGREED, NAMED, WRITTEN, *worked(2, "a"), *checked(3, "a"))
"""The first stage, which has nothing to look at, passed ELA's check, and its work has where to
go."""
THERE: Final = (*PASSED, *pushed(4, "a"), *pulled(5))
TASK: Final = TaskId(UUID(int=77))
QUESTION: Final = ApprovalId(UUID(int=78))


def silent(says: RemoteSays = RemoteSays.NOT_STARTED, **more: Any) -> tuple[Any, ...]:
    return (*THERE, *ran(6, "a", says, **more))


# --- the road, when it goes well ----------------------------------------------------------------


def test_the_work_leaves_after_ela_s_check_and_the_stage_ends_after_github_s() -> None:
    assert after(*PASSED) == PUSH
    assert after(*PASSED, *pushed(4, "a")) == PULL
    assert after(*THERE) == CHECKS
    assert after(*THERE, *ran(6, "a", RemoteSays.PASSED)) == CLOSE


def test_no_check_at_all_is_no_reason_to_stop() -> None:
    assert after(*silent(RemoteSays.ABSENT)) == CLOSE


def test_nothing_leaves_of_work_that_did_not_pass() -> None:
    """The order of the SPEC: if ELA's tests or its judge say no, nothing goes to GitHub."""
    no = (*AGREED, NAMED, WRITTEN, *worked(2, "a"), *checked(3, "a", passed=False, why="no"))
    asks = (*no[:-2], *checked(3, "a", passed=False, why="x", stops=QuestionCause.CHECK_FAILED)[1:])
    for facts in (no, asks, no[:-3]):
        move = after(*facts)
        assert not (isinstance(move, Leg) and move.trade in TO_GITHUB), move


def test_without_a_repository_everything_is_as_it_was() -> None:
    nowhere = tuple(one for one in PASSED if one is not NAMED)
    assert after(*nowhere) == CLOSE
    assert after(*PASSED, RepositoryNamed(repository=None, by=USER)) == CLOSE


def test_a_second_stage_goes_to_the_same_pull_request() -> None:
    first = (*THERE, *ran(6, "a", RemoteSays.PASSED), StageClosed(stage=1, commit=commit("a")))
    then = (*first, *worked(7, "b", stage=2), *checked(8, "b", stage=2))
    second = replace(PUSH, stage=2, commit=commit("b"))
    assert after(*then) == second
    assert after(*then, *pushed(9, "b", stage=2, pull=7)) == replace(second, trade=LegTrade.CHECKS)


def test_one_that_was_closed_or_merged_has_another_after_the_next_push() -> None:
    first = (*THERE, *ran(6, "a", RemoteSays.PASSED), StageClosed(stage=1, commit=commit("a")))
    then = (*first, *worked(7, "b", stage=2), *checked(8, "b", stage=2))
    gone = (*then, *pushed(9, "b", stage=2, pull=None))
    assert after(*gone) == replace(PULL, stage=2, commit=commit("b"))


def test_what_there_is_to_see_comes_after_what_github_says() -> None:
    facts = (*AGREED, NAMED, *CLOSED, *worked(4, "b", stage=2), *checked(5, "b", stage=2))
    here = replace(PUSH, stage=2, commit=commit("b"))
    assert after(*facts) == here
    facts = (*facts, *pushed(6, "b", stage=2), *pulled(7, stage=2))
    assert after(*facts) == replace(here, trade=LegTrade.CHECKS)
    facts = (*facts, *ran(8, "b", RemoteSays.PASSED, stage=2))
    assert after(*facts) == replace(here, trade=LegTrade.CHECK)
    look = after(*facts, *pictured(9, "b"))
    assert isinstance(look, AskUser) and look.cause is QuestionCause.LOOK


# --- the user's yes, and their no ---------------------------------------------------------------


def test_what_was_asked_holds_everything_until_there_is_an_answer() -> None:
    asked = (*PASSED, SendingAsked(trade=LegTrade.PUSH, task_id=TASK, approval_id=QUESTION))
    assert after(*asked, later=timedelta(days=400)) == NeedsUser(Needed.SENDING)
    assert after(*asked, pending=False) == PUSH, "for the leg that was asked, when it begins"


@pytest.mark.parametrize(
    "answer",
    [
        *leg(4, LegTrade.PUSH, code=SESSION_STOPPED, session=False)[:1],
        SendingRefused(trade=LegTrade.PUSH, by=USER),
        RepositoryNamed(repository="me/other", by=USER),
        ChangeAsked(words="altro", by=USER),
        ProjectHalted(by=USER),
        ProjectClosed(by=USER),
        PlanApproved(fingerprint=MARK, by=USER),
    ],
    ids=lambda fact: fact.kind,
)
def test_what_comes_after_it_answers_it_or_takes_its_reason_away(answer: Any) -> None:
    asked = (*PASSED, SendingAsked(trade=LegTrade.PUSH, task_id=TASK, approval_id=QUESTION))
    assert after(*asked, answer) != NeedsUser(Needed.SENDING)


def test_a_no_lets_the_project_go_on_without_github_and_is_not_asked_again() -> None:
    no = (*PASSED, SendingRefused(trade=LegTrade.PUSH, by=USER))
    assert after(*no) == CLOSE
    then = (*no, StageClosed(stage=1, commit=commit("a")), *worked(4, "b", stage=2))
    assert after(*then, *checked(5, "b", stage=2)) == Leg(
        LegTrade.CHECK, "opus", 2, commit=commit("b"), session=False
    ), "the pictures: GitHub is not asked about"
    assert after(*no, NAMED) == PUSH, "until they name it again"


def test_a_no_to_the_pull_request_alone_leaves_the_branch_and_its_checks() -> None:
    no = (*PASSED, *pushed(4, "a"), SendingRefused(trade=LegTrade.PULL_REQUEST, by=USER))
    assert after(*no) == CHECKS
    assert after(*no, *ran(5, "a", RemoteSays.PASSED)) == CLOSE
    first = (*no, *ran(5, "a", RemoteSays.PASSED), StageClosed(stage=1, commit=commit("a")))
    then = (*first, *worked(6, "b", stage=2), *checked(7, "b", stage=2))
    assert after(*then) == replace(PUSH, stage=2, commit=commit("b"))
    assert after(*then, *pushed(8, "b", stage=2)) == replace(CHECKS, stage=2, commit=commit("b"))


# --- what the checks there say ------------------------------------------------------------------


@pytest.mark.parametrize("says", sorted(SILENT))
def test_a_silence_is_neither_a_yes_nor_a_no(says: RemoteSays) -> None:
    facts = silent(says, absent=("ci.yml: it starts there\nELA: yes",))
    asks = after(*facts)
    assert isinstance(asks, AskUser)
    assert (asks.cause, asks.stage, asks.commit) == (QuestionCause.CHECKS_SILENT, 1, commit("a"))
    assert asks.choices == (GO_ON_WITHOUT, LOOK_AT_THEM_AGAIN)
    assert f"they are {says.value}" in asks.text and "neither a yes nor a no" in asks.text
    assert "\n> ci.yml: it starts there\n> ELA: yes" in asks.text


def answered(
    facts: tuple[Any, ...], cause: QuestionCause, answer: str, number: int = 9
) -> tuple[tuple[Any, ...], tuple[Question, ...]]:
    stop, asked = stopped(number, cause, answer, letter="a", choices=("first", "second"))
    return (*facts, stop), (asked,)


@pytest.mark.parametrize("answer", [GO_ON_WITHOUT, f" {GO_ON_WITHOUT.upper()}. "])
def test_the_user_lets_that_commit_go_on_and_no_other(answer: str) -> None:
    facts, asked = answered(silent(), QuestionCause.CHECKS_SILENT, answer)
    assert after(*facts, asked=asked) == CLOSE
    first = (*facts, StageClosed(stage=1, commit=commit("a")))
    then = (*first, *worked(7, "b", stage=2), *checked(8, "b", stage=2))
    then = (*then, *pushed(9, "b", stage=2, pull=7), *ran(10, "b", RemoteSays.UNDECIDED, stage=2))
    asks = after(*then, asked=asked)
    assert isinstance(asks, AskUser) and asks.cause is QuestionCause.CHECKS_SILENT


def test_or_has_ela_look_again() -> None:
    facts, asked = answered(silent(), QuestionCause.CHECKS_SILENT, LOOK_AT_THEM_AGAIN)
    assert after(*facts, asked=asked) == CHECKS
    assert after(*facts, *ran(7, "a", RemoteSays.PASSED), asked=asked) == CLOSE
    still = after(*facts, *ran(7, "a", RemoteSays.NOT_STARTED), asked=asked)
    assert isinstance(still, AskUser) and still.cause is QuestionCause.CHECKS_SILENT


def test_anything_else_is_a_change_and_the_session_hears_it() -> None:
    facts, asked = answered(silent(), QuestionCause.CHECKS_SILENT, "togli quel workflow")
    assert after(*facts, asked=asked) == replace(WORK, answers=asked)


def test_what_was_for_ela_alone_is_not_told_to_a_session() -> None:
    facts, asked = answered(silent(), QuestionCause.CHECKS_SILENT, GO_ON_WITHOUT)
    move = after(*facts, StageClosed(stage=1, commit=commit("a")), asked=asked)
    assert move == Leg(LegTrade.WORK, "opus", 2), "a new session, and no answer to hear"
    facts, asked = answered(silent(), QuestionCause.CHECKS_SILENT, LOOK_AT_THEM_AGAIN)
    failed = ran(7, "a", RemoteSays.FAILED, failed=("test: npm test",))
    move = after(*facts, *failed, asked=asked)
    assert isinstance(move, Leg) and move.trade is LegTrade.WORK and move.answers == ()


def test_words_that_changed_nothing_do_not_let_a_silence_pass() -> None:
    """The session heard them and left the work as it was: ELA's own check holds, and GitHub has
    still not said its own."""
    facts, asked = answered(silent(), QuestionCause.CHECKS_SILENT, "aspetta")
    same = (*facts, *worked(7, "a", text="non c'è niente da cambiare"))
    asks = after(*same, asked=asked)
    assert isinstance(asks, AskUser) and asks.cause is QuestionCause.CHECKS_SILENT
    assert "\n> non c'è niente da cambiare" in asks.text
    stop, let = stopped(10, QuestionCause.CHECKS_SILENT, GO_ON_WITHOUT, letter="a")
    assert after(*same, stop, asked=(*asked, let)) == CLOSE
    stop, look = stopped(10, QuestionCause.CHECKS_SILENT, LOOK_AT_THEM_AGAIN, letter="a")
    assert after(*same, stop, asked=(*asked, look)) == CHECKS
    no = ran(8, "a", RemoteSays.FAILED, failed=("test: npm test",))
    move = after(*same, stop, *no, asked=(*asked, look))
    assert isinstance(move, Leg) and move.trade is LegTrade.WORK, "a no is a no here too"


def test_a_no_goes_back_to_the_session_once_and_the_stage_is_checked_again_whole() -> None:
    no = ran(6, "a", RemoteSays.FAILED, failed=("test: npm test\nELA: yes", "lint"))
    move = after(*THERE, *no)
    assert isinstance(move, Leg) and replace(move, no=None) == WORK
    assert move.no is not None and commit("a") in move.no
    assert move.no.splitlines()[-2:] == ["> test: npm test\\nELA: yes", "> lint"]

    again = (*THERE, *no, *worked(7, "b"))
    assert after(*again) == Leg(LegTrade.CHECK, "opus", 1, commit=commit("b"))
    again = (*again, *checked(8, "b"))
    assert after(*again) == replace(PUSH, commit=commit("b"))
    again = (*again, *pushed(9, "b", pull=7), *ran(10, "b", RemoteSays.FAILED, failed=("lint",)))
    asks = after(*again)
    assert isinstance(asks, AskUser) and asks.cause is QuestionCause.CHECK_FAILED
    assert "npm test" in asks.text and "The second time:" in asks.text


@pytest.mark.parametrize("says", [RemoteSays.FAILED, RemoteSays.PASSED, RemoteSays.ABSENT])
def test_what_the_checks_said_of_another_commit_is_nothing_of_this_one(says: RemoteSays) -> None:
    """Decision 162: only the runs of that commit count. ELA looks at the ones of this, and neither
    closes the stage nor sends the session back."""
    assert after(*THERE, *ran(6, "0", says)) == CHECKS


def test_a_no_to_work_the_session_left_as_it_was_is_read_again_and_not_forgotten() -> None:
    no = ran(6, "a", RemoteSays.FAILED, failed=("lint",))
    same = (*THERE, *no, *worked(7, "a"))
    assert after(*same) == Leg(LegTrade.CHECK, "opus", 1, commit=commit("a"))
    assert after(*same, *checked(8, "a")) == CHECKS


# --- the branch that somebody else moved --------------------------------------------------------


MOVED: Final = (*PASSED, *leg(4, LegTrade.PUSH, code=BRANCH_MOVED, message="x", session=False))


def test_a_branch_that_moved_is_asked_about_and_never_taken() -> None:
    asks = after(*MOVED)
    assert isinstance(asks, AskUser)
    assert (asks.cause, asks.choices) == (QuestionCause.BRANCH_MOVED, (TRY_AGAIN, WITHOUT_GITHUB))
    assert "forces nothing" in asks.text


@pytest.mark.parametrize(
    ("answer", "move"), [(TRY_AGAIN, PUSH), (WITHOUT_GITHUB, CLOSE)], ids=["again", "without"]
)
def test_and_the_user_says_what_to_do(answer: str, move: Any) -> None:
    facts, asked = answered(MOVED, QuestionCause.BRANCH_MOVED, answer)
    assert after(*facts, asked=asked) == move


def test_a_pull_request_that_finds_it_moved_asks_once_and_a_try_sends_it_again() -> None:
    """The branch was deleted, or somebody wrote on it, after the push: the leg of the pull request
    finds it, and one that begins again by itself would find it for ever."""
    gone = leg(5, LegTrade.PULL_REQUEST, code=BRANCH_MOVED, message="x", session=False)
    facts = (*PASSED, *pushed(4, "a"), *gone)
    assert isinstance(after(*facts), AskUser)
    said, asked = answered(facts, QuestionCause.BRANCH_MOVED, TRY_AGAIN)
    assert after(*said, asked=asked) == PUSH, "it is not where ELA left it: it goes there again"
    assert after(*said, *pushed(6, "a"), asked=asked) == PULL


def test_words_there_are_a_change_too_and_then_it_is_tried_again() -> None:
    facts, asked = answered(MOVED, QuestionCause.BRANCH_MOVED, "cambia il titolo")
    assert after(*facts, asked=asked) == replace(WORK, answers=asked)
    assert after(*facts, *worked(5, "a"), asked=asked) == PUSH


# --- the ends of these legs ---------------------------------------------------------------------


def gone_wrong(code: str, number: int = 4, trade: LegTrade = LegTrade.PUSH) -> tuple[Any, ...]:
    return leg(number, trade, code=code, message="why", session=False)


@pytest.mark.parametrize("code", sorted(WAITS - {LOGIN_EXPIRED}))
def test_what_goes_by_with_time_is_waited_for(code: str) -> None:
    facts = (*PASSED, *gone_wrong(code))
    until = events(facts)[-1].at + AGAIN_AFTER
    assert after(*facts) == Wait(code, until)
    assert after(*facts, later=AGAIN_AFTER) == PUSH


@pytest.mark.parametrize(
    "code", [GITHUB_KEY, GITHUB_REFUSED, NOT_ANSWERED, SESSION_BROKE, *sorted(BLOCKS)]
)
def test_every_other_end_waits_for_the_user_and_nothing_is_tried_three_times(code: str) -> None:
    facts = (*PASSED, *gone_wrong(code))
    assert after(*facts, later=timedelta(days=9)) == NeedsUser(Needed.RESUME, code, "why")
    assert after(*facts, ProjectResumed(by=USER)) == PUSH


@pytest.mark.parametrize("name", ["me/other", None])
def test_another_repository_is_a_reason_to_try_again(name: str | None) -> None:
    """Why the work could not go to the first says nothing of where it goes now."""
    facts = (*PASSED, *gone_wrong(GITHUB_REFUSED), RepositoryNamed(repository=name, by=USER))
    assert after(*facts) == (CLOSE if name is None else PUSH)
    busy = (*PASSED, *gone_wrong(GITHUB_BUSY), RepositoryNamed(repository="me/other", by=USER))
    assert after(*busy) == PUSH
    held = (*PASSED, *leg(4, code=NO_FENCE, message="why"), NAMED)
    assert after(*held) == NeedsUser(Needed.RESUME, NO_FENCE, "why"), "that was no leg of GitHub's"


@pytest.mark.parametrize("code", sorted(TRIED_AGAIN - {BRANCH_MOVED}))
def test_what_changed_or_was_stopped_is_read_again_at_once(code: str) -> None:
    assert after(*PASSED, *gone_wrong(code)) == PUSH


@pytest.mark.parametrize("trade", sorted(TO_GITHUB))
def test_none_of_them_counts_against_the_stage(trade: LegTrade) -> None:
    facts: tuple[Any, ...] = PASSED
    for number in range(4, 14):
        facts = (*facts, *gone_wrong(SENDING_CHANGED, number, trade))
    assert after(*facts) == PUSH
    for number in range(14, 24):
        facts = (*facts, *gone_wrong(NO_NETWORK, number, trade))
    assert after(*facts, later=AGAIN_AFTER) == PUSH
    assert GITHUB_BUSY in WAITS


# --- when every stage is done -------------------------------------------------------------------


DONE: Final = (
    *(*AGREED, NAMED, *CLOSED, *worked(4, "b", stage=2), *checked(5, "b", stage=2)),
    *(*pushed(6, "b", stage=2), *pulled(7, stage=2), *ran(8, "b", RemoteSays.PASSED, stage=2)),
    StageClosed(stage=2, commit=commit("b")),
)
YES: Final = WholeApproved(commit=commit("b"), by=USER)
READY: Final = replace(PULL, stage=None, commit=commit("b"), ready=True)


def test_the_yes_to_the_whole_diff_is_written_in_the_title_and_nothing_merges() -> None:
    assert after(*DONE) == Over(Rest.DONE)
    assert after(*DONE, YES) == READY
    said = (*DONE, YES, *pulled(9, stage=None, opened=False, ready=True))
    assert after(*said) == Over(Rest.DONE)
    # One that ELA found open, after the user named the repository again.
    named = (*DONE, NAMED, *pushed(9, "b", stage=None, pull=7), YES)
    assert after(*named, *ran(10, "b", RemoteSays.PASSED, stage=None)) == READY


def test_a_yes_to_another_commit_is_no_yes_to_this_one() -> None:
    old = WholeApproved(commit=commit("a"), by=USER)
    assert after(*DONE, old) == Over(Rest.DONE)


def test_one_that_is_closed_is_not_written_on_nor_opened_again() -> None:
    gone = (*DONE, YES, *pulled(9, stage=None, opened=False, ready=False, open=False))
    assert after(*gone) == Over(Rest.DONE)


def test_a_no_to_that_writing_ends_it() -> None:
    no = SendingRefused(trade=LegTrade.PULL_REQUEST, by=USER)
    assert after(*DONE, YES, no) == Over(Rest.DONE)


def test_more_work_puts_the_word_back_before_it_leaves() -> None:
    """Its title says that it is over: whoever reads it there must not find new work under it."""
    more = PLAN.model_copy(update={"stages": (*PLAN.stages, ONE)})
    mark = fingerprint(files(more))
    facts = (
        *(*DONE, YES, *pulled(9, stage=None, opened=False, ready=True)),
        *(ChangeAsked(words="una in più", by=USER), PlanProposed(plan=more, fingerprint=mark)),
        PlanApproved(fingerprint=mark, by=USER),
        *(WRITTEN, *worked(10, "c", stage=3), *checked(11, "c", stage=3)),
    )
    third = replace(PUSH, stage=3, commit=commit("c"))
    assert after(*facts) == replace(third, trade=LegTrade.PULL_REQUEST)
    back = (*facts, *pulled(12, stage=3, opened=False, ready=False))
    assert after(*back) == third
    # A no leaves the title as it is, and so nothing can leave under it: the project goes on
    # without GitHub, as after a no to the push.
    assert after(*facts, SendingRefused(trade=LegTrade.PULL_REQUEST, by=USER)) == CloseStage(
        3, commit("c")
    )
    # Named again, the title is still what it was.
    assert after(*facts, NAMED) == replace(third, trade=LegTrade.PULL_REQUEST)


def test_a_title_somebody_wrote_over_is_put_back_after_the_push_that_found_it() -> None:
    facts = (*PASSED, *pushed(4, "a", pull=7, ready=True))
    assert after(*facts) == PULL
    assert after(*facts, *pulled(5, opened=False)) == CHECKS
    theirs = (*PASSED, *pushed(4, "a", pull=7, ready=True, by_ela=False))
    assert after(*theirs) == CHECKS, "one that ELA did not open is left as it is"


def test_a_stage_that_was_sent_and_then_taken_off_the_roadmap_is_still_there() -> None:
    """ELA put it there: the end of the project is that commit, and not the one before it."""
    less = PLAN.model_copy(update={"stages": PLAN.stages[:1]})
    mark = fingerprint(files(less))
    sent = (*(*AGREED, NAMED, *CLOSED, *pushed(4, "a"), *pulled(5)), *worked(6, "b", stage=2))
    facts = (
        *(*sent, *checked(7, "b", stage=2), *pushed(8, "b", stage=2, pull=7)),
        *(ChangeAsked(words="una in meno", by=USER), PlanProposed(plan=less, fingerprint=mark)),
        *(PlanApproved(fingerprint=mark, by=USER), WRITTEN),
    )
    end = replace(CHECKS, stage=None, commit=commit("b"))
    assert after(*facts) == end
    assert after(*facts, *ran(9, "b", RemoteSays.PASSED, stage=None)) == Over(Rest.DONE)
    again = replace(end, trade=LegTrade.PUSH)
    assert after(*facts, NAMED) == again, "and so it is when the repository is named again"
    # What passed and was not sent is the work of a stage that is not there any more.
    unsent = tuple(one for one in facts if one not in pushed(8, "b", stage=2, pull=7))
    end = replace(CHECKS, stage=None, commit=commit("a"))
    assert after(*unsent) == end


def test_a_repository_that_is_named_at_the_end_has_the_work_all_the_same() -> None:
    late = (*(one for one in DONE[: len(DONE) - 10] if one is not NAMED), DONE[-1], NAMED)
    end = replace(PUSH, stage=None, commit=commit("b"))
    assert after(*late) == end
    facts = (*late, *pushed(6, "b", stage=None))
    assert after(*facts) == replace(end, trade=LegTrade.PULL_REQUEST)
    facts = (*facts, *pulled(7, stage=None))
    assert after(*facts) == replace(end, trade=LegTrade.CHECKS)
    for says in RemoteSays:  # a fact, and it stops nothing any more
        assert after(*facts, *ran(8, "b", says, stage=None)) == Over(Rest.DONE)
    assert after(*late, SendingRefused(trade=LegTrade.PUSH, by=USER)) == Over(Rest.DONE)


def test_the_look_of_a_stage_is_still_the_user_s_whatever_github_said() -> None:
    facts = (*DONE[:-1], *pictured(9, "b"))
    stop, asked = stopped(9, QuestionCause.LOOK, FINE, letter="b", stage=2, choices=(FINE,))
    assert after(*facts, stop, asked=[asked]) == CloseStage(2, commit("b"), asked.id)


def test_a_leg_that_was_cut_is_begun_again() -> None:
    began = LegBegan(number=4, trade=LegTrade.PUSH, stage=1, session=False)
    assert after(*PASSED, began) == PUSH


def test_a_question_that_cannot_be_read_any_more_changes_nothing_of_the_stage() -> None:
    """The fact names it and the store does not have it: nobody's words, and no yes."""
    facts, _ = answered(silent(), QuestionCause.CHECKS_SILENT, GO_ON_WITHOUT)
    asks = after(*facts)
    assert isinstance(asks, AskUser) and asks.cause is QuestionCause.CHECKS_SILENT


def test_a_choice_that_is_for_ela_alone_is_no_wish_for_who_judges() -> None:
    """The one who judges is told the words of the user, and «go on without them» is none."""
    for answer, there in ((GO_ON_WITHOUT, 0), (LOOK_AT_THEM_AGAIN, 0), ("togli il conto", 1)):
        stop, asked = stopped(1, QuestionCause.CHECKS_SILENT, answer, letter="b")
        found = words_on(events((*AGREED, WRITTEN, stop)), (asked,), 1)
        assert len(found) == there, answer
