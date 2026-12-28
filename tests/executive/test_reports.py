"""What the user reads when a session is over (M14.7, ADR 0084 §7; T2, decision 134): the facts
are read from the story of the project, and the prose is kept apart, as somebody else's."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal
from typing import Any

from ela.domain import (
    ChangeAsked,
    LegBegan,
    LegNamed,
    LegTrade,
    NoticeOutcome,
    NoticeWhat,
    PlanWindow,
    ProjectFact,
    Question,
    QuestionCause,
    QuestionId,
    RemoteSays,
    SendingRefused,
    SessionChoice,
    StageClosed,
    StageStopped,
)
from ela.executive.notices import Notice, to_tell
from ela.executive.reports import Report, reports_of
from ela.executive.standing import cost_of
from tests.domain.projects import USER
from tests.executive.test_notices import CARD, noticed
from tests.executive.test_standing import standing
from tests.executive.told import (
    AGREED,
    CLOSED,
    NAMED,
    NOW,
    ONE,
    TWO,
    WRITTEN,
    checked,
    commit,
    events,
    leg,
    pictured,
    pulled,
    pushed,
    question,
    ran,
    worked,
)

PLANNED = "planner"


def reports(*facts: ProjectFact, asked: Sequence[Question] = (), **more: Any) -> tuple[Report, ...]:
    return reports_of(standing(*facts, asked=asked, **more))


def test_nothing_happened_and_there_is_no_report() -> None:
    assert reports() == reports(*AGREED[:1]) == ()


def test_the_session_that_plans_has_its_report() -> None:
    (one,) = reports(*AGREED)
    assert (one.trade, one.stage, one.proposed, one.finished) == (LegTrade.PLAN, None, True, True)
    assert (one.done, one.left) == ((), (ONE.title, TWO.title))
    assert one.checked is None and one.cost is None and one.commit is None


def test_the_last_session_comes_first_and_each_says_what_was_done_when_it_was_over() -> None:
    second, first, plan = reports(*AGREED, *CLOSED, *worked(4, "b", session="second", stage=2))
    assert (first.stage, second.stage, plan.trade) == (1, 2, LegTrade.PLAN)
    assert (first.done, first.left) == ((ONE.title,), (TWO.title,))
    assert first.checked is not None and first.checked.passed and first.commit == commit("a")
    assert second.checked is None and second.done == first.done
    assert plan.ended < first.began <= first.ended < second.began


def test_what_ela_did_after_a_session_is_of_that_session() -> None:
    """Its check, the pictures, and the question they are for."""
    look = QuestionId(question(9).id)
    asks = question(9, cause=QuestionCause.LOOK, session="ela")
    stops = StageStopped(cause=QuestionCause.LOOK, question_id=look, stage=2, commit=commit("b"))
    facts = (
        *(*AGREED, *CLOSED, *worked(4, "b", session="second", stage=2, seconds=60)),
        *(*checked(5, "b", stage=2), *pictured(6, "b"), stops),
    )
    waits, *_ = reports(*facts, asked=[asks])
    assert waits.checked is not None and waits.checked.commit == commit("b")
    assert (waits.to_choose, waits.answered) == ((asks,), 0)
    said = question(9, "it is fine", cause=QuestionCause.LOOK, session="ela")
    closed = StageClosed(stage=2, commit=commit("b"))
    answered, *_ = reports(*facts, closed, asked=[said])
    assert (answered.to_choose, answered.answered) == ((), 1)
    assert (answered.done, answered.left) == ((ONE.title, TWO.title), ())


def test_the_check_in_a_report_is_of_the_last_work_and_of_no_work_before_it() -> None:
    """It passed, the user asked for something more, and the same session made it: that yes was of
    what was there before. The other way round it is a no that was put right already."""
    more = worked(6, "b", session="worker", resumed="worker")
    for passed in (True, False):
        first = checked(3, "a", passed=passed, why="" if passed else "no")
        (one, _) = reports(*AGREED, WRITTEN, *worked(2, "a"), *first, *more)
        assert (one.commit, one.checked) == (commit("b"), None)
        (one, _) = reports(*AGREED, WRITTEN, *worked(2, "a"), *first, *more, *checked(7, "b"))
        assert one.checked is not None and one.checked.commit == commit("b")
    # A session that was heard and changed nothing has the yes of the very same work.
    same = worked(6, "a", session="worker", resumed="worker")
    (one, _) = reports(*AGREED, WRITTEN, *worked(2, "a"), *checked(3, "a"), *same)
    assert one.checked is not None and one.checked.passed


def test_what_ela_writes_by_itself_is_no_session_and_its_check_is_of_the_one_before() -> None:
    """The two files put back, on a commit of ELA's: no session said anything there."""
    alone = leg(3, session=False, done=True, commit=commit("b"))
    (one, _) = reports(*AGREED, *worked(2, "a"), *alone, *checked(4, "b"))
    assert (one.commit, one.says) == (commit("a"), "")
    assert one.checked is not None and one.checked.commit == commit("b")
    assert len(reports(*AGREED, *alone)) == 1


def test_what_went_to_github_is_of_the_session_whose_work_it_was() -> None:
    first = (NAMED, WRITTEN, *worked(2, "a"), *checked(3, "a"), *pushed(4, "a", yours=2))
    there = (*pulled(5), *ran(6, "a", RemoteSays.PASSED), StageClosed(stage=1, commit=commit("a")))
    second = (*worked(7, "b", session="second", stage=2), *checked(8, "b", stage=2))
    again = (*pushed(9, "b", stage=2), *pulled(10, stage=2, pull=8, before=7))
    two, one, plan = reports(*AGREED, *first, *there, *second, *again)
    assert plan.there is None
    assert one.there is not None and one.there.pushed is not None and one.there.pushed.yours == 2
    assert one.there.checked is not None and one.there.checked.says is RemoteSays.PASSED
    assert one.there.opened is not None and one.there.opened.before is None
    assert two.there is not None and two.there.opened is not None and two.there.opened.before == 7
    assert two.there.checked is None and two.there.refused is None


def test_the_checks_in_a_report_are_of_what_was_sent_last() -> None:
    """The same session pushed twice: the no was of the first, and nobody read the second yet."""
    first = (NAMED, WRITTEN, *worked(2, "a"), *checked(3, "a"), *pushed(4, "a"))
    no = ran(5, "a", RemoteSays.FAILED)
    again = (*worked(6, "b", session="worker", resumed="worker"), *checked(7, "b"))
    (one, _) = reports(*AGREED, *first, *no)
    assert one.there is not None and one.there.checked is not None
    (one, _) = reports(*AGREED, *first, *no, *again, *pushed(8, "b"))
    assert one.there is not None and one.there.checked is None


def test_a_no_to_what_would_leave_is_in_the_report() -> None:
    first = (NAMED, WRITTEN, *worked(2, "a"), *checked(3, "a"))
    (one, _) = reports(*AGREED, *first, SendingRefused(trade=LegTrade.PUSH, by=USER))
    assert one.there is not None
    assert (one.there.refused, one.there.pushed, one.there.pull) == (LegTrade.PUSH, None, None)


def test_a_session_asked_only_if_it_did() -> None:
    """ELA stopped it after too many tries: the question is ELA's."""
    stuck = question(9, cause=QuestionCause.STUCK, session="ela")
    stops = StageStopped(cause=QuestionCause.STUCK, question_id=stuck.id, stage=1)
    (one, _) = reports(*AGREED, WRITTEN, *leg(2, session_id="worker"), stops, asked=[stuck])
    assert (one.asked, one.to_choose) == (False, (stuck,))
    asks = leg(2, session_id="worker", asked=(question(9).id,))
    (one, _) = reports(*AGREED, WRITTEN, *asks, asked=[question(9)])
    assert one.asked


def test_a_session_that_goes_on_is_one_and_another_is_another() -> None:
    """The same session asked, heard the answer and went on: one report. The third try begins a new
    one, on the same stage: two."""
    asks = leg(2, session_id="worker", asked=(question(9).id,), text="ho chiesto")
    goes_on = leg(3, session_id="worker", resumed="worker", text="ora so", done=True)
    (one, _) = reports(*AGREED, WRITTEN, *asks, *goes_on, asked=[question(9, "rosso")])
    assert (one.answered, one.says, one.finished) == (1, "ora so", True)
    new, old, _ = reports(*AGREED, WRITTEN, *asks, *goes_on, *leg(4, session_id="another"))
    assert (old.says, new.says) == ("ora so", "")


def test_a_leg_that_never_said_its_name_is_of_the_session_it_went_on_from() -> None:
    first = leg(2, session_id="worker")
    lost = leg(3, resumed="worker", code="project.session_broke")
    (one, _) = reports(*AGREED, WRITTEN, *first, *lost)
    assert one.reason == "project.session_broke"
    alone, before, _ = reports(*AGREED, WRITTEN, *first, *leg(3), *leg(4)[:1])[:3]
    assert alone.began > before.began


def test_a_session_that_is_still_at_work_has_no_report_yet() -> None:
    """Not even one that ended a leg before: it would say that it is over."""
    began = LegBegan(number=2, trade=LegTrade.WORK, stage=1)
    assert len(reports(*AGREED, WRITTEN, began)) == 1
    asked = leg(2, session_id="worker")
    again = LegBegan(number=3, trade=LegTrade.WORK, stage=1, resumed="worker")
    assert len(reports(*AGREED, WRITTEN, *asked)) == 2
    assert (
        len(reports(*AGREED, WRITTEN, *asked, again, LegNamed(number=3, session_id="worker"))) == 1
    )


def test_what_the_reports_cost_adds_up_to_what_the_project_does() -> None:
    """Of a session that goes on, what it says is the whole of it: a report has what was added,
    with what who checked it cost."""
    facts = (
        *(*AGREED, WRITTEN, *leg(2, session_id="worker", cost="0.50")),
        *leg(3, session_id="worker", resumed="worker", cost="0.80", done=True, commit=commit("a")),
        *(checked(4, "a")[0], checked(4, "a")[1]),
        *leg(4, LegTrade.CHECK, session_id="judge", cost="0.05", done=True)[1:],
        *leg(5, session_id="another", cost="0.30"),
        *leg(6, session_id="silent"),
        *leg(7, session_id="worker", resumed="worker", cost="0.90"),
    )
    found = reports(*facts)
    costs = [one.cost for one in found]
    assert costs == [Decimal("0.10"), None, Decimal("0.30"), Decimal("0.85"), None]
    assert sum(one for one in costs if one is not None) == cost_of(standing(*facts).events)


def test_the_sleep_of_the_mac_is_not_work_and_is_said() -> None:
    slept = leg(2, session_id="worker", seconds=600.0, slept=540.0)
    (one, _) = reports(*AGREED, WRITTEN, *slept, *leg(3, resumed="worker", seconds=30.0))
    assert (one.worked, one.slept) == (90.0, 540.0)


def test_what_a_session_chose_and_where_the_plan_was_are_of_its_report() -> None:
    choice = SessionChoice(what="ho scelto HTML", why="basta")
    window = PlanWindow(name="five_hour", used=0.4)
    did = leg(2, session_id="worker", choices=(choice,), windows=(window,), code="project.silent")
    new, one, _ = reports(*AGREED, WRITTEN, *did, *leg(3, session_id="another"))
    assert (one.choices, one.windows, one.reason) == ((choice,), (window,), "project.silent")
    assert (new.choices, new.windows) == ((), ())


def test_a_question_that_waits_no_more_was_answered_only_if_somebody_did() -> None:
    asks = leg(2, session_id="worker", asked=(question(9).id,))
    change = ChangeAsked(words="cambia", by=USER)
    waits, _ = reports(*AGREED, WRITTEN, *asks, asked=[question(9)])
    gone, _ = reports(*AGREED, WRITTEN, *asks, change, asked=[question(9)])
    assert (len(waits.to_choose), waits.answered) == (1, 0)
    assert (gone.to_choose, gone.answered) == ((), 0)
    given, _ = reports(*AGREED, WRITTEN, *asks, change, asked=[question(9, "sì")])
    assert (given.to_choose, given.answered) == ((), 1)


def test_a_question_that_waits_is_of_the_session_that_asked_it_and_of_no_other() -> None:
    asks = leg(3, session_id="another", asked=(question(9).id,))
    facts = (*AGREED, WRITTEN, *leg(2, session_id="worker"), *asks)
    last, before, plan = reports(*facts, asked=[question(9)])
    assert [len(one.to_choose) for one in (last, before, plan)] == [1, 0, 0]
    assert [one.answered for one in (last, before, plan)] == [0, 0, 0]


def test_what_did_not_ring_is_of_the_session_it_happened_in() -> None:
    """The first stage is told when the second is at work already: it is in the report of the
    first. Of one that was put off only the last word counts, and what rang is in none."""
    story = (*AGREED, *CLOSED)
    (notice,) = to_tell(standing(*story))
    card = CARD.model_copy(update={"since": notice.since})
    second = worked(4, "b", stage=2)
    quiet = noticed(notice, NoticeOutcome.KEPT, card=card)
    last, first, plan = reports(*story, *second, noticed(notice, NoticeOutcome.LATER), quiet)
    assert [one.fact for one in first.quiet] == [quiet] and last.quiet == plan.quiet == ()
    later = noticed(notice, NoticeOutcome.LATER, card=card)
    assert [one.fact for one in reports(*story, *second, later)[1].quiet] == [later]
    rang = noticed(notice, NoticeOutcome.RANG, card=card)
    assert not any(one.quiet for one in reports(*story, *second, later, rang))


def test_what_did_not_ring_before_any_session_is_of_the_first() -> None:
    """The battery was low before anything began: the first session that is over says so."""
    about = events(AGREED[:1])[0].id
    card = CARD.model_copy(update={"since": NOW - timedelta(hours=1)})
    held = Notice(NoticeWhat.MACHINE, about, card.since)
    quiet = noticed(held, NoticeOutcome.KEPT, card=card)
    assert reports(AGREED[0], quiet) == ()
    (one,) = reports(AGREED[0], quiet, *AGREED[1:])
    assert [told.fact for told in one.quiet] == [quiet]
