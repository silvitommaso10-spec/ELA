"""Where a project stands, in one word (M14.7, ADR 0084 §7; T6): six words, read from the facts by
the function that says what comes next."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    Approval,
    ApprovalId,
    ApprovalStatus,
    ChangeAsked,
    ErrorMetadata,
    LegBegan,
    LegTrade,
    PlanProposed,
    PlanWindow,
    ProjectClosed,
    ProjectFact,
    ProjectHalted,
    Question,
    QuestionCause,
    RemoteSays,
    SendingAsked,
    SessionChoice,
    StageClosed,
    TaskId,
    WholeApproved,
)
from ela.executive.moves import AGAIN_AFTER, Needed, next_move
from ela.executive.standing import (
    CAUSES,
    ProjectStanding,
    Said,
    SendingQuestion,
    StageState,
    State,
    Yes,
    choices_of,
    cost_of,
    model_of,
    needed_of,
    passed_last,
    said_of,
    sending_question,
    stages_of,
    whole_to_approve,
    windows_of,
)
from ela.ports import (
    BATTERY_LOW,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    NO_FENCE,
    NOT_ANSWERED,
    NOT_CLOSED,
    PROJECT_CODES,
)
from tests.domain.examples import APPROVAL
from tests.domain.projects import NOW, PROJECT, USER
from tests.executive.holding import REASONS
from tests.executive.told import (
    AGREED,
    CHOSEN,
    CLOSED,
    MARK,
    NAMED,
    PLAN,
    checked,
    commit,
    events,
    leg,
    pictured,
    pulled,
    pushed,
    question,
    ran,
    stopped,
    worked,
)

PROPOSED = PlanProposed(plan=PLAN, fingerprint=MARK)
HALTED = ProjectHalted(by=USER)


def standing(
    *facts: ProjectFact,
    asked: Sequence[Question] = (),
    going: LegBegan | None = None,
    held: ErrorMetadata | None = None,
    sending: SendingQuestion | None = None,
) -> ProjectStanding:
    told = events(facts)
    now = told[-1].at if told else NOW
    move = next_move(told, asked, now=now)
    return ProjectStanding(PROJECT, told, tuple(asked), move, going, held, sending)


def said(*facts: ProjectFact, **more: Any) -> Said:
    return said_of(standing(*facts, **more))


@pytest.mark.parametrize(
    ("facts", "state", "needs", "code"),
    [
        ((), State.WAITS_FOR_YOU, Needed.MODEL, None),
        ((CHOSEN,), State.WORKING, None, None),
        ((CHOSEN, PROPOSED), State.WAITS_FOR_YOU, Needed.YES, None),
        (AGREED, State.WORKING, None, None),
        ((*AGREED, HALTED), State.STOPPED, Needed.RESUME, None),
        ((*AGREED, ProjectClosed(by=USER)), State.CLOSED, None, None),
        ((CHOSEN, *leg(1, code=NO_FENCE)), State.WAITS_FOR_YOU, Needed.RESUME, NO_FENCE),
        ((CHOSEN, *leg(1, code=LOGIN_EXPIRED)), State.WAITS, None, LOGIN_EXPIRED),
    ],
)
def test_every_word_and_what_only_the_user_can_give(
    facts: tuple[Any, ...], state: State, needs: Needed | None, code: str | None
) -> None:
    one = said(*facts)
    assert (one.state, one.needs, one.reason) == (state, needs, code)
    assert one.what


def test_every_stage_done_is_done_and_not_before() -> None:
    second = (*worked(4, "b", stage=2), *checked(5, "b", stage=2))
    done = (*AGREED, *CLOSED, *second, StageClosed(stage=2, commit=commit("b")))
    assert said(*done).state is State.DONE
    assert said(*AGREED, *CLOSED).state is State.WORKING


def test_what_goes_now_is_said_with_its_stage() -> None:
    def doing(trade: LegTrade, stage: int | None, session: bool = True) -> str:
        leg = LegBegan(number=9, trade=trade, stage=stage, session=session)
        return said(*AGREED, going=leg).what

    assert doing(LegTrade.PLAN, None) == "a session writes the goal and the roadmap"
    assert doing(LegTrade.WORK, 1) == "a session works on stage 1 of 2"
    assert doing(LegTrade.CHECK, 2) == "ELA checks stage 2 of 2"
    # ELA alone: the pictures, and the two files — which may be of no stage, when they are all done.
    assert doing(LegTrade.CHECK, 2, False) == "ELA takes the pictures of stage 2 of 2"
    for stage in (1, None):
        assert doing(LegTrade.WORK, stage, False) == "ELA writes the goal and the roadmap down"
    for stage, of in ((1, "stage 1 of 2"), (None, "the work")):
        assert doing(LegTrade.PUSH, stage, False) == f"ELA sends to GitHub {of}"
        assert doing(LegTrade.PULL_REQUEST, stage, False) == f"ELA writes the pull request of {of}"
        assert doing(LegTrade.CHECKS, stage, False) == f"ELA reads the checks on GitHub of {of}"


def test_a_check_is_a_check_whatever_was_checked_before_it() -> None:
    """The second stage was said to be done with no new commit: what is checked is the very commit
    the first one passed on, and no picture is taken of it."""
    going, yes, _ = checked(5, "a", stage=2)
    for facts in ((), (yes,)):
        one = said(*AGREED, *CLOSED, *worked(4, "a", stage=2), going, *facts, going=going)
        assert one.what == "ELA checks stage 2 of 2"


def test_a_stage_of_a_new_roadmap_has_nothing_of_the_one_that_had_its_number() -> None:
    """The second stage passed, and was looked at; then the user asked for another roadmap."""
    second = (*worked(4, "b", stage=2), *checked(5, "b", stage=2), *pictured(6, "b"))
    before = (*AGREED, *CLOSED, *second)
    assert stages_of(standing(*before))[1].pictured is not None
    again = (ChangeAsked(words="another", by=USER), PROPOSED)
    one, two = stages_of(standing(*before, *again))
    assert (one.state, one.checked is not None) == (StageState.DONE, True)
    assert (two.state, two.checked, two.pictured) == (StageState.TO_DO, None, None)
    # Until there is another, the one on the page is the old one, with what became of it.
    assert stages_of(standing(*before, *again[:1]))[1].checked is not None
    work = LegBegan(number=8, trade=LegTrade.WORK, stage=2)
    assert stages_of(standing(*before, *again, work))[1].state is StageState.NOW


def test_the_pictures_of_a_stage_are_of_the_commit_that_passed_and_of_no_other() -> None:
    def of(*facts: ProjectFact) -> list[str | None]:
        stages = stages_of(standing(*AGREED, *CLOSED, *facts))
        return [None if one.pictured is None else one.pictured.commit for one in stages]

    good = (*worked(4, "b", stage=2), *checked(5, "b", stage=2))
    assert of(*good) == [None, None]
    assert of(*good, *pictured(6, "b")) == [None, commit("b")]
    more = (*good, *pictured(6, "b"), *worked(7, "c", stage=2))
    assert of(*more) == [None, commit("b")], "until there is a check of the new one"
    assert of(*more, *checked(8, "c", stage=2, passed=False, why="no")) == [None, None]
    assert of(*more, *checked(8, "c", stage=2)) == [None, None]
    # A check that says no of the same commit, whenever it comes, takes its pictures away with it.
    no = checked(7, "b", stage=2, passed=False, why="no")
    assert of(*good, *pictured(6, "b"), *no) == [None, None]
    # Taken twice, the last are the ones.
    twice = (*good, *pictured(6, "b"), *pictured(7, "b", missing=("later",)))
    last = stages_of(standing(*AGREED, *CLOSED, *twice))[1].pictured
    assert last is not None and last.missing == ("later",)


@pytest.mark.parametrize("cause", QuestionCause)
def test_what_waits_for_an_answer_has_the_code_of_its_reason(cause: QuestionCause) -> None:
    stop, asked = stopped(1, cause, None)
    one = said(*AGREED, stop, asked=(asked,))
    assert (one.state, one.needs, one.reason) == (State.WAITS_FOR_YOU, Needed.ANSWER, CAUSES[cause])


def test_the_codes_of_the_stops_are_none_of_the_codes_of_a_leg() -> None:
    assert set(CAUSES) == set(QuestionCause)
    assert all(one.startswith("project.") for one in CAUSES.values())
    assert not set(CAUSES.values()) & PROJECT_CODES


def test_a_question_a_change_answered_is_not_waited_for() -> None:
    asked = question(1)
    facts = (*AGREED, *leg(2, session_id="worker", asked=(asked.id,)))
    assert said(*facts, asked=(asked,)).needs is Needed.ANSWER
    assert said(*facts, ChangeAsked(words="x", by=USER), asked=(asked,)).state is State.WORKING


def test_a_wait_says_until_when() -> None:
    back = NOW + timedelta(hours=3)
    one = said(CHOSEN, *leg(1, code=LIMITS_REACHED, returns_at=back))
    assert (one.state, one.reason, one.until) == (State.WAITS, LIMITS_REACHED, back)
    soon = said(CHOSEN, *leg(1, code="project.no_network"))
    assert soon.until == NOW + timedelta(minutes=2) + AGAIN_AFTER


def test_what_holds_the_mac_is_shown_and_does_not_hide_what_waits_for_the_user() -> None:
    low = ErrorMetadata(code=BATTERY_LOW, message="the battery is at 8 %")
    one = said(*AGREED, held=low)
    assert (one.state, one.reason, one.why) == (State.WAITS, BATTERY_LOW, low.message)
    assert said(CHOSEN, PROPOSED, held=low).needs is Needed.YES


ASKS = (
    *(*AGREED, NAMED, *worked(2, "a"), *checked(3, "a")),
    SendingAsked(
        trade=LegTrade.PUSH, task_id=TaskId(UUID(int=5)), approval_id=ApprovalId(UUID(int=7))
    ),
)
HOUR = timedelta(hours=1)


def answered(status: ApprovalStatus, *, after: timedelta, waits: bool = False) -> SendingQuestion:
    """The question as it is read ``after`` this long from its answer, or from when it was asked."""
    said = None if status is ApprovalStatus.PENDING else NOW
    given: dict[str, Any] = {"status": status, "responded_at": said, "expires_at": NOW + 2 * HOUR}
    asked: Approval = APPROVAL.model_copy(update=given)
    return sending_question(asked, waits=waits, now=NOW + after, lasts=HOUR)


def test_a_question_is_open_until_somebody_answers_or_nobody_can_any_more() -> None:
    pending, moment = ApprovalStatus.PENDING, timedelta(microseconds=1)
    assert answered(pending, after=HOUR, waits=True) == SendingQuestion(open=True)
    assert answered(pending, after=2 * HOUR - moment, waits=True).open
    late = SendingQuestion(open=False, late=True)
    assert answered(pending, after=2 * HOUR, waits=True) == late, "over at the hour it said"
    assert answered(pending, after=HOUR, waits=False) == SendingQuestion(open=False), "stopped"
    ever = sending_question(
        APPROVAL.model_copy(update={"status": pending, "responded_at": None, "expires_at": None}),
        waits=True,
        now=NOW + timedelta(days=99),
        lasts=HOUR,
    )
    assert ever.open
    for no in set(ApprovalStatus) - {pending, ApprovalStatus.GRANTED}:
        assert answered(no, after=HOUR) == SendingQuestion(open=False)


def test_a_yes_is_over_at_the_instant_its_grant_would_be() -> None:
    until, moment = NOW + HOUR, timedelta(microseconds=1)
    for after, over in ((HOUR - moment, False), (HOUR, True), (3 * HOUR, True)):
        question = answered(ApprovalStatus.GRANTED, after=after)
        assert question == SendingQuestion(open=False, yes=Yes(NOW, until, over))


OPEN = answered(ApprovalStatus.PENDING, after=HOUR, waits=True)
LATE = answered(ApprovalStatus.PENDING, after=2 * HOUR, waits=True)
LASTS = answered(ApprovalStatus.GRANTED, after=timedelta(minutes=1))
OVER = answered(ApprovalStatus.GRANTED, after=HOUR)
NO = answered(ApprovalStatus.REJECTED, after=HOUR)


@pytest.mark.parametrize("held", [None, *REASONS], ids=lambda one: getattr(one, "code", "free"))
def test_the_user_is_asked_for_an_answer_only_while_there_is_one_to_give(
    held: ErrorMetadata | None,
) -> None:
    """Decision 215, in its smallest form: what comes next is the same for every one of them, and
    what is said is not."""
    asks = said(*ASKS, held=held, sending=OPEN)
    assert (asks.state, asks.needs) == (State.WAITS_FOR_YOU, Needed.SENDING)
    seen = {asks.what}
    for asked in (LASTS, OVER, LATE, NO):
        now = standing(*ASKS, held=held, sending=asked)
        assert now.move == standing(*ASKS).move and needed_of(now) is None
        one = said_of(now)
        assert one.needs is None and one.what not in seen
        if held is None:
            late = asked is LATE
            assert one.state is (State.WAITS if late else State.WORKING)
            assert (one.reason, one.yes) == (NOT_ANSWERED if late else None, None)
            continue
        assert (one.state, one.reason, one.why) == (State.WAITS, held.code, held.message)
        assert one.yes == asked.yes
        if one.yes is not None:
            seen.add(one.what)
    assert len(seen) == (1 if held is None else 3), "a yes that lasts and one that is over are two"


def test_a_session_that_goes_is_said_before_a_yes() -> None:
    going = LegBegan(number=4, trade=LegTrade.PUSH, stage=1, session=False)
    one = said(*ASKS, going=going, sending=LASTS)
    assert (one.state, one.what) == (State.WORKING, "ELA sends to GitHub stage 1 of 2")


@pytest.mark.parametrize("over", [HALTED, ProjectClosed(by=USER)])
def test_a_stop_that_left_something_alive_says_so(over: ProjectFact) -> None:
    """Never «you stopped it» alone, while a process of it goes on."""
    alive = ErrorMetadata(code=NOT_CLOSED, message="a process is still alive")
    one = said(*AGREED, over, held=alive)
    assert one.state in (State.STOPPED, State.CLOSED)
    assert (one.reason, one.why) == (NOT_CLOSED, alive.message)


def test_a_stop_is_said_even_while_the_leg_is_ending() -> None:
    going = LegBegan(number=2, trade=LegTrade.WORK, stage=1)
    assert said(*AGREED, HALTED, going=going).state is State.STOPPED


def test_a_stage_is_done_by_its_fact_and_never_by_the_word_of_a_session() -> None:
    def states(*facts: ProjectFact) -> list[StageState]:
        return [one.state for one in stages_of(standing(*facts))]

    todo, now, done = StageState.TO_DO, StageState.NOW, StageState.DONE
    assert stages_of(standing(CHOSEN)) == ()
    assert states(CHOSEN, PROPOSED) == states(*AGREED) == [todo, todo]
    assert states(*AGREED, *worked(2, "a")) == [now, todo]
    assert states(*AGREED, *CLOSED) == [done, todo]
    assert states(*AGREED, *CLOSED, *worked(4, "b", stage=2)) == [done, now]


def test_the_last_check_of_a_stage_is_shown_with_it() -> None:
    no = checked(3, "a", passed=False, why="no")
    facts = (*AGREED, *worked(2, "a"), *no, *worked(4, "b"), *checked(5, "b", judged="sì"))
    first, second = stages_of(standing(*facts))
    assert first.checked is not None and first.checked.passed and first.checked.judged == "sì"
    assert second.checked is None
    assert (first.number, first.stage) == (1, PLAN.stages[0])


def test_what_can_be_taken_is_the_last_work_that_passed_and_never_one_that_did_not() -> None:
    passed = (*AGREED, *worked(2, "a"), *checked(3, "a"))
    assert passed_last(events(AGREED)) is None
    assert passed_last(events(passed)) == commit("a")
    after = (*passed, *worked(4, "b", stage=2), *checked(5, "b", stage=2, passed=False, why="no"))
    assert passed_last(events(after)) == commit("a")


def test_the_yes_to_the_whole_waits_at_the_end_and_for_the_very_commit_that_is_there() -> None:
    """ADR 0085 §9: not while a stage is to be done, though its work and its pull request are
    there; nor twice; nor of a title that already says it is over."""
    one = (*AGREED, NAMED, *CLOSED, *pushed(4, "a"), *pulled(5))
    assert whole_to_approve(standing(*one)) is None
    two = (*worked(6, "b", stage=2), *checked(7, "b", stage=2), *pushed(8, "b", pull=7))
    looked = ran(9, "b", RemoteSays.ABSENT)
    end = (*one, *two, *looked, StageClosed(stage=2, commit=commit("b")))
    assert whole_to_approve(standing(*end)) == commit("b")
    assert whole_to_approve(standing(*end, WholeApproved(commit=commit("a"), by=USER))) is not None
    assert whole_to_approve(standing(*end, WholeApproved(commit=commit("b"), by=USER))) is None
    assert whole_to_approve(standing(*end, *pulled(10, opened=False, ready=True))) is None


def test_what_the_sessions_chose_and_the_windows_of_the_plan_are_read_from_the_legs() -> None:
    one, two = SessionChoice(what="HTML"), SessionChoice(what="niente librerie")
    window = PlanWindow(name="five_hour", used=0.4)
    facts = (*leg(2, choices=(one,), windows=(window,)), *leg(3, choices=(two,)))
    told = events((*AGREED, *facts))
    assert choices_of(told) == (one, two)
    assert windows_of(told) == (window,) and windows_of(told[:2]) == ()
    assert model_of(told) == "opus" and model_of(()) is None


def test_what_the_sessions_cost_is_counted_once_for_each_of_them() -> None:
    """Claude Code says the cost of the whole session, and says it again after each time the session
    goes on: the sum of the legs said 0.86 of what was 0.54 (decision 128)."""

    def costs(*told: tuple[str | None, str | None]) -> Decimal | None:
        legs = (
            leg(number, session_id=one, cost=cost) for number, (one, cost) in enumerate(told, 2)
        )
        return cost_of(events((*AGREED, *(fact for one in legs for fact in one))))

    twice = (("worker", "0.10"), ("worker", "0.25"), ("judge", "0.02"), ("worker", "0.40"))
    assert costs(*twice) == Decimal("0.42")
    # A leg that says nothing of it — stopped, cut — does not take back what was said.
    assert costs(*twice, ("worker", None)) == Decimal("0.42")
    # One whose session has no name is counted by itself, each time.
    assert costs((None, "0.01"), (None, "0.01")) == Decimal("0.02")
    assert costs() is None and costs(("worker", None)) is None
    assert costs(("worker", "nan"), ("judge", "0.02")) == Decimal("0.02")
    assert costs(("worker", "a lot")) is None
