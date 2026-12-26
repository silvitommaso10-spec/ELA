"""What the user reads when a session is over (M14.7, ADR 0084 §7; T2, decision 134): the facts
are read from the story of the project, and the prose is kept apart, as somebody else's."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from ela.domain import (
    ChangeAsked,
    LegBegan,
    LegNamed,
    LegTrade,
    PlanWindow,
    ProjectFact,
    Question,
    QuestionCause,
    QuestionId,
    SessionChoice,
    StageClosed,
    StageStopped,
)
from ela.executive.reports import Report, reports_of
from ela.executive.standing import cost_of
from tests.domain.projects import USER
from tests.executive.test_standing import standing
from tests.executive.told import (
    AGREED,
    CLOSED,
    ONE,
    TWO,
    WRITTEN,
    checked,
    commit,
    leg,
    pictured,
    question,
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


def test_a_question_that_a_change_answered_waits_no_more() -> None:
    asks = leg(2, session_id="worker", asked=(question(9).id,))
    change = ChangeAsked(words="cambia", by=USER)
    waits, _ = reports(*AGREED, WRITTEN, *asks, asked=[question(9)])
    gone, _ = reports(*AGREED, WRITTEN, *asks, change, asked=[question(9)])
    assert (len(waits.to_choose), waits.answered) == (1, 0)
    assert (gone.to_choose, gone.answered) == ((), 1)
