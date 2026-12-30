"""What there is to tell of a project, and what is decided without a judge (M14.7, ADR 0084 §10)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    CAUSES_OF_ELA,
    ApprovalId,
    ErrorMetadata,
    LegBegan,
    LegTrade,
    NoticeBefore,
    NoticeCard,
    Noticed,
    NoticeOutcome,
    NoticeReason,
    NoticeSaid,
    NoticeVoice,
    NoticeWhat,
    NoticeWish,
    NoticeWishDropped,
    NoticeWished,
    NoticeWord,
    PhoneSet,
    PlanProposed,
    PlanWindow,
    ProjectClosed,
    ProjectFact,
    ProjectHalted,
    QuestionCause,
    SendingAsked,
    StageClosed,
    TaskId,
)
from ela.executive import notices
from ela.executive.moves import FINE, WAITS, Needed
from ela.executive.notices import (
    HOURS_MOST,
    Decided,
    Notice,
    before_the_judge,
    card_of,
    card_said,
    judged,
    learnt,
    not_arrived,
    put_off,
    to_tell,
    told_of,
    wishes_of,
)
from ela.executive.standing import ProjectStanding, SendingQuestion, Yes, cost_of
from ela.ports import (
    BATTERY_LOW,
    GITHUB_BUSY,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    NO_FENCE,
    NO_NETWORK,
    SESSION_STOPPED,
)
from tests.domain.projects import USER
from tests.executive.holding import REASONS
from tests.executive.test_standing import PROPOSED, standing
from tests.executive.told import (
    AGREED,
    CLOSED,
    NAMED,
    NOW,
    PLAN,
    WRITTEN,
    checked,
    commit,
    leg,
    pushed,
    question,
    stopped,
    worked,
)

RANG, LATER, KEPT = NoticeOutcome.RANG, NoticeOutcome.LATER, NoticeOutcome.KEPT
JUDGED, ASKED = NoticeReason.JUDGED, NoticeReason.ASKED
CHOSEN = AGREED[0]
CLOSED_TOO = (
    *worked(4, "b", stage=2),
    *checked(5, "b", stage=2),
    StageClosed(stage=2, commit=commit("b")),
)
HOUR = NOW + timedelta(hours=3)
CARD = NoticeCard(
    what=NoticeWhat.STAGE,
    since=NOW,
    stage=1,
    stages=2,
    closed=1,
    stops=False,
    others=0,
    windows=(),
    now=NOW,
    offset=60,
    seen_at=None,
    here=False,
    put_off=0,
    before=(),
)


STAGE_ONE = NoticeWished(
    words="avvisami quando la prima tappa è finita",
    wish=NoticeWish(rings=NoticeVoice.STAGE_FINISHED, stage=1),
    by=USER,
)


def the(story: ProjectStanding) -> Notice:
    (one,) = to_tell(story)
    return one


def noticed(
    notice: Notice, outcome: NoticeOutcome, reason: NoticeReason = JUDGED, **more: Any
) -> Noticed:
    given: dict[str, Any] = {"until": HOUR} if outcome is LATER else {}
    known = {"about": notice.about, "what": notice.what, "card": CARD, "reason": reason}
    return Noticed(outcome=outcome, **{**known, **given, **more})


def wished(**wish: Any) -> NoticeWished:
    return NoticeWished(words="le parole", wish=NoticeWish(**{"rings": None, **wish}), by=USER)


def decided(
    *facts: ProjectFact,
    now: datetime = NOW,
    bell: bool = True,
    gone: str | None = None,
    **more: Any,
) -> Decided | datetime | None:
    story = standing(*facts, **more)
    return before_the_judge(to_tell(story)[-1], story, now=now, bell=bell, gone=gone)


# What there is to tell ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("facts", "more", "what", "voice"),
    [
        ((CHOSEN, PROPOSED), {}, NoticeWhat.ROADMAP, NoticeVoice.WAITS_FOR_YOU),
        ((CHOSEN, *leg(1, code=NO_FENCE)), {}, NoticeWhat.MEND, NoticeVoice.WAITS_FOR_YOU),
        (
            (CHOSEN, *leg(1, code="project.model_gone")),
            {},
            NoticeWhat.MODEL,
            NoticeVoice.WAITS_FOR_YOU,
        ),
        ((CHOSEN, *leg(1, code=LIMITS_REACHED)), {}, NoticeWhat.LIMITS, NoticeVoice.ON_HOLD),
        ((CHOSEN, *leg(1, code=LOGIN_EXPIRED)), {}, NoticeWhat.LOGIN, NoticeVoice.ON_HOLD),
        ((CHOSEN, *leg(1, code=NO_NETWORK)), {}, NoticeWhat.NETWORK, NoticeVoice.ON_HOLD),
        (
            AGREED,
            {"held": ErrorMetadata(code=BATTERY_LOW, message="low")},
            NoticeWhat.MACHINE,
            NoticeVoice.ON_HOLD,
        ),
        ((CHOSEN, *leg(1, code=GITHUB_BUSY)), {}, NoticeWhat.NETWORK, NoticeVoice.ON_HOLD),
        ((*AGREED, *CLOSED), {}, NoticeWhat.STAGE, NoticeVoice.STAGE_FINISHED),
        ((*AGREED, *CLOSED, *CLOSED_TOO), {}, NoticeWhat.STAGE, NoticeVoice.STAGE_FINISHED),
    ],
)
def test_what_stops_and_what_is_finished_is_told(
    facts: tuple[ProjectFact, ...], more: dict[str, Any], what: NoticeWhat, voice: NoticeVoice
) -> None:
    last = to_tell(standing(*facts, **more))[-1]
    assert (last.what, last.what.voice) == (what, voice)


@pytest.mark.parametrize(
    ("cause", "what"),
    [
        (QuestionCause.TO_BEGIN, NoticeWhat.QUESTION),
        (QuestionCause.LOOK, NoticeWhat.LOOK),
        (QuestionCause.STUCK, NoticeWhat.STUCK),
        (QuestionCause.CHECK_FAILED, NoticeWhat.STUCK),
        (QuestionCause.PLAN_TOUCHED, NoticeWhat.STUCK),
        (QuestionCause.BRANCH_MOVED, NoticeWhat.STUCK),
        (QuestionCause.CHECKS_SILENT, NoticeWhat.STUCK),
    ],
)
def test_a_question_is_told_by_its_cause_and_never_by_its_words(
    cause: QuestionCause, what: NoticeWhat
) -> None:
    asked = question(9, cause=cause)
    facts = (*AGREED, WRITTEN, *leg(2, session_id="worker", asked=(asked.id,)))
    assert the(standing(*facts, asked=[asked])).what is what


def test_nothing_a_project_can_wait_for_is_without_its_notice() -> None:
    """The lists of the moves, and not one of ours: a need, a cause of ELA's or a wait that nobody
    knows how to tell is a phone that never rings, and nobody would hear why."""
    needs = {Needed.ANSWER, Needed.SENDING}
    assert set(notices._OF_A_NEED) | needs == set(Needed)  # noqa: SLF001
    assert set(notices._OF_A_CAUSE) == CAUSES_OF_ELA  # noqa: SLF001
    assert set(notices._OF_A_WAIT) == WAITS  # noqa: SLF001


def test_each_thing_that_would_leave_for_github_is_a_notice_of_its_own() -> None:
    """The yes to a push and the one to its pull request are two: each is about its own fact, and
    what was told of the first says nothing of the second."""
    passed = (*AGREED, NAMED, WRITTEN, *worked(2, "a"), *checked(3, "a"))
    push = SendingAsked(
        trade=LegTrade.PUSH, task_id=TaskId(UUID(int=5)), approval_id=ApprovalId(UUID(int=7))
    )
    asks = SendingQuestion(open=True)
    story = standing(*passed, push, sending=asks)
    first = the(story)
    assert (first.what, first.about) == (NoticeWhat.SENDING, story.events[-1].id)
    pull = SendingAsked(
        trade=LegTrade.PULL_REQUEST,
        task_id=TaskId(UUID(int=6)),
        approval_id=ApprovalId(UUID(int=8)),
    )
    story = standing(*passed, push, *pushed(4, "a"), pull, sending=asks)
    second = the(story)
    assert (second.about, second.since) == (story.events[-1].id, story.events[-1].at)
    assert second.about != first.about


@pytest.mark.parametrize("why", REASONS, ids=lambda one: str(one.code))
def test_with_a_yes_in_hand_it_is_what_holds_the_mac_that_is_told_and_only_once(
    why: ErrorMetadata,
) -> None:
    """Decision 215: one notice of the Mac for the whole wait, about the very fact that asked and
    since the hour of the yes; none more when the yes is over, and none at all when nothing holds
    the work, for it is about to go."""
    push = SendingAsked(
        trade=LegTrade.PUSH, task_id=TaskId(UUID(int=5)), approval_id=ApprovalId(UUID(int=7))
    )
    facts = (*AGREED, NAMED, WRITTEN, *worked(2, "a"), *checked(3, "a"), push)
    asked = the(standing(*facts, sending=SendingQuestion(open=True), held=why))
    assert asked.what is NoticeWhat.SENDING, "what waits for the user is told first"
    given = NOW + timedelta(minutes=9)
    lasts, over = (
        SendingQuestion(open=False, yes=Yes(given, given + timedelta(hours=1), over=one))
        for one in (False, True)
    )
    for yes in (lasts, over):
        told = the(standing(*facts, sending=yes, held=why))
        assert (told.what, told.about, told.since) == (NoticeWhat.MACHINE, asked.about, given)
        assert to_tell(standing(*facts, sending=yes)) == ()
    known = noticed(the(standing(*facts, sending=lasts, held=why)), KEPT)
    assert to_tell(standing(*facts, known, sending=over, held=why)) == ()
    for closed in (SendingQuestion(open=False), SendingQuestion(open=False, late=True)):
        assert to_tell(standing(*facts, sending=closed)) == ()


def test_nothing_is_told_of_what_the_user_knows_or_of_what_goes_on() -> None:
    began = LegBegan(number=2, trade=LegTrade.WORK, stage=1)
    assert to_tell(standing()) == ()  # they have just written the sentence
    assert to_tell(standing(*AGREED)) == ()
    assert to_tell(standing(*AGREED, *CLOSED, ProjectHalted(by=USER))) == ()
    assert to_tell(standing(*AGREED, *CLOSED, ProjectClosed(by=USER))) == ()
    asked = question(9)
    facts = (*AGREED, WRITTEN, began)
    assert to_tell(standing(*facts, asked=[asked], going=began)) == ()


def test_one_stop_is_one_notice_however_many_questions_it_has() -> None:
    one, two = question(8), question(9)
    facts = (*AGREED, WRITTEN, *leg(2, session_id="worker", asked=(one.id, two.id)))
    both = the(standing(*facts, asked=[one, two]))
    assert the(standing(*facts, asked=[question(8, "sì"), two])).about == both.about
    told = noticed(both, RANG)
    assert to_tell(standing(*facts, told, asked=[question(8, "sì"), two])) == ()


def test_one_wait_is_one_notice_however_many_times_ela_tried_meanwhile() -> None:
    first = standing(*AGREED, WRITTEN, *leg(2, code=NO_NETWORK))
    told = noticed(the(first), KEPT)
    again = standing(*AGREED, WRITTEN, *leg(2, code=NO_NETWORK), told, *leg(3, code=NO_NETWORK))
    assert to_tell(again) == ()
    tried = (*AGREED, WRITTEN, *leg(2, code=NO_NETWORK), told)
    login = standing(*tried, *leg(3, code=LOGIN_EXPIRED))
    assert the(login).what is NoticeWhat.LOGIN  # another thing, and it is told
    went = standing(
        *(*AGREED, WRITTEN, *leg(2, code=NO_NETWORK), told, *leg(3, session_id="w")),
        *leg(4, code=NO_NETWORK),
    )
    assert the(went).about != the(first).about


def test_a_login_that_runs_out_again_is_told_again() -> None:
    """ELA tries again only after a new login, so each end of it is one more the user has to do."""
    once = (*AGREED, WRITTEN, *leg(2, code=LOGIN_EXPIRED))
    told = noticed(the(standing(*once)), RANG, NoticeReason.LOGIN)
    assert to_tell(standing(*once, told)) == ()
    twice = standing(*once, told, *leg(3, code=LOGIN_EXPIRED))
    again = the(twice)
    assert again.what is NoticeWhat.LOGIN and again.about != told.about
    assert again.since == twice.events[-1].at


def test_another_window_that_is_over_is_another_wait() -> None:
    """The limits came back, a session worked until they were reached again: five hours later it is
    not the wait the user was told of. A try that found the same window still shut is."""
    shut = {"code": LIMITS_REACHED, "returns_at": HOUR}
    once = (*AGREED, WRITTEN, *leg(2, **shut))
    told = noticed(the(standing(*once)), KEPT)
    assert to_tell(standing(*once, told, *leg(3, **shut))) == ()
    assert to_tell(standing(*once, told, *leg(3, code=LIMITS_REACHED))) == ()  # it did not say when
    later = {**shut, "returns_at": HOUR + timedelta(hours=5)}
    story = standing(*once, told, *leg(3, **later), *leg(4, **later))
    assert the(story).about != told.about and the(story).since == story.events[-3].at
    down = standing(*once, told, *leg(3, code=NO_NETWORK))
    assert the(down).since == down.events[-1].at, "since its own beginning"
    # The network, and then the limits of the same window: each is told once.
    other = noticed(the(standing(*once, told, *leg(3, code=NO_NETWORK))), KEPT)
    both = (*once, told, *leg(3, code=NO_NETWORK), other)
    assert to_tell(standing(*both, *leg(4, code=SESSION_STOPPED), *leg(5, code=NO_NETWORK))) == ()
    assert to_tell(standing(*both, *leg(4, **shut))) == ()


# What is not a judgement -------------------------------------------------------------------------


def test_what_is_neither_asked_for_nor_known_is_judged() -> None:
    assert decided(CHOSEN, PROPOSED) is None
    assert decided(*AGREED, *CLOSED) is None


def test_who_cannot_be_rung_is_not_judged() -> None:
    closed = PhoneSet(open=False, by=USER)
    always = wished(rings=NoticeVoice.WAITS_FOR_YOU)
    assert decided(CHOSEN, PROPOSED, always, closed) == Decided(KEPT, NoticeReason.NO_PHONE)
    assert decided(CHOSEN, PROPOSED, always, bell=False) == Decided(KEPT, NoticeReason.NO_BELL)
    opened = PhoneSet(open=True, by=USER)
    assert decided(CHOSEN, PROPOSED, always, closed, opened) == Decided(RANG, ASKED)


def test_what_the_user_asked_for_wins_and_the_last_thing_over_the_others() -> None:
    third = wished(rings=NoticeVoice.STAGE_FINISHED, stage=1)
    other = wished(rings=NoticeVoice.STAGE_FINISHED, stage=2)
    every = wished(rings=NoticeVoice.STAGE_FINISHED)
    quiet = wished(quiet_until=HOUR)
    assert decided(*AGREED, third, *CLOSED) == Decided(RANG, ASKED)
    assert decided(*AGREED, every, *CLOSED) == Decided(RANG, ASKED)
    assert decided(*AGREED, other, *CLOSED) is None
    assert decided(*AGREED, third, quiet, *CLOSED) == Decided(LATER, ASKED, HOUR)
    assert decided(*AGREED, quiet, third, *CLOSED) == Decided(RANG, ASKED)
    assert decided(*AGREED, quiet, *CLOSED, now=HOUR) is None  # the night is over
    login = (CHOSEN, *leg(1, code=LOGIN_EXPIRED))
    assert decided(*login, quiet, gone=LOGIN_EXPIRED) == Decided(LATER, ASKED, HOUR)


def test_a_night_that_has_not_begun_keeps_nothing_quiet() -> None:
    from_then = NOW + timedelta(minutes=10)
    night = wished(quiet_from=from_then, quiet_until=HOUR)
    assert decided(*AGREED, night, *CLOSED) is None
    assert decided(*AGREED, night, *CLOSED, now=from_then) == Decided(LATER, ASKED, HOUR)
    assert len(wishes_of(standing(*AGREED, night).events, NOW)) == 1  # and it is seen before it


def test_a_wish_that_was_taken_back_or_is_over_is_no_wish() -> None:
    story = standing(*AGREED, wished(quiet_until=HOUR))
    ((event, _),) = wishes_of(story.events, NOW)
    dropped = NoticeWishDropped(wished=event.id, by=USER)
    assert wishes_of(standing(*AGREED, wished(quiet_until=HOUR), dropped).events, NOW) == ()
    assert wishes_of(story.events, HOUR) == ()
    of_one = (*AGREED, wished(rings=NoticeVoice.STAGE_FINISHED, stage=1), *CLOSED)
    story = standing(*of_one)
    assert len(wishes_of(story.events, NOW)) == 1  # it is finished, and not told yet
    assert wishes_of(standing(*of_one, noticed(the(story), RANG, ASKED)).events, NOW) == ()


def test_a_wish_for_a_stage_the_roadmap_does_not_have_any_more_is_no_wish() -> None:
    """The third stage was asked for, and the user then asked for a roadmap of two."""
    three = PLAN.model_copy(update={"stages": (*PLAN.stages, PLAN.stages[1])})
    longer = PlanProposed(plan=three, fingerprint="3" * 64)
    third = wished(rings=NoticeVoice.STAGE_FINISHED, stage=3)
    assert len(wishes_of(standing(CHOSEN, longer, third).events, NOW)) == 1
    assert wishes_of(standing(CHOSEN, longer, third, PROPOSED).events, NOW) == ()
    second = wished(rings=NoticeVoice.STAGE_FINISHED, stage=2)
    assert len(wishes_of(standing(CHOSEN, longer, second, PROPOSED).events, NOW)) == 1


def test_a_ring_that_did_not_arrive_is_rung_again_and_not_judged_again() -> None:
    asked = (CHOSEN, PROPOSED)
    notice = the(standing(*asked))
    lost = noticed(notice, LATER, NoticeReason.NOT_ARRIVED, why="aspetta")
    assert decided(*asked, lost) == HOUR
    again = Decided(RANG, NoticeReason.NOT_ARRIVED)
    assert decided(*asked, lost, now=HOUR) == again
    assert decided(*asked, lost, now=HOUR, gone=NO_NETWORK) == again
    # What the user asks for wins over it too, and it was no hour of the one who judges.
    quiet = wished(quiet_until=HOUR + timedelta(hours=8))
    assert decided(*asked, lost, quiet, now=HOUR) == Decided(
        LATER, ASKED, HOUR + timedelta(hours=8)
    )


def test_a_ring_is_tried_again_less_and_less_often_and_never_too_late() -> None:
    notice = the(standing(CHOSEN, PROPOSED))
    lost = noticed(notice, LATER, NoticeReason.NOT_ARRIVED)
    waits = [
        not_arrived(notice, standing(CHOSEN, PROPOSED, *[lost] * many).events, now=NOW) - NOW
        for many in range(30)
    ]
    assert waits[:3] == [timedelta(minutes=5), timedelta(minutes=10), timedelta(minutes=20)]
    assert waits == sorted(waits) and waits[-1] == HOURS_MOST


@pytest.mark.parametrize("why", [NoticeReason.NO_PHONE, NoticeReason.NO_BELL])
def test_what_nobody_could_be_rung_for_is_told_when_somebody_can(why: NoticeReason) -> None:
    """A question that opened while the project was closed to the phone, or ELA had no bell, is a
    question still: silent for ever is what it must never be."""
    shut = PhoneSet(open=False, by=USER) if why is NoticeReason.NO_PHONE else CHOSEN
    asked = (CHOSEN, PROPOSED, shut)
    bell = why is not NoticeReason.NO_BELL
    notice = the(standing(*asked))
    kept = (*asked, noticed(notice, KEPT, why))
    assert to_tell(standing(*kept), bell=bell) == ()
    story = standing(*kept, PhoneSet(open=True, by=USER))
    assert to_tell(story, bell=True) == (notice,)
    assert before_the_judge(notice, story, now=NOW, bell=True, gone=None) is None
    # A stage that was finished then is old news, and it is in the report.
    old = standing(*AGREED, *CLOSED, shut)
    told = noticed(to_tell(old)[0], KEPT, why)
    assert to_tell(standing(*AGREED, *CLOSED, shut, told, PhoneSet(open=True, by=USER))) == ()


def test_what_was_over_and_is_there_again_is_told_again() -> None:
    notice = the(standing(CHOSEN, PROPOSED))
    over = noticed(notice, KEPT, NoticeReason.OVER)
    assert to_tell(standing(CHOSEN, PROPOSED, over)) == (notice,)
    assert to_tell(standing(CHOSEN, PROPOSED, over, noticed(notice, RANG))) == ()


def test_a_project_that_is_closed_to_the_phone_has_no_hour_to_ring_at() -> None:
    asked = (CHOSEN, PROPOSED)
    waits = (*asked, noticed(the(standing(*asked)), LATER))
    assert decided(*waits) == HOUR
    shut = Decided(KEPT, NoticeReason.NO_PHONE)
    assert decided(*waits, PhoneSet(open=False, by=USER)) == shut
    assert decided(*waits, bell=False) == Decided(KEPT, NoticeReason.NO_BELL)


def test_a_stage_the_user_closed_by_saying_yes_to_it_does_not_ring() -> None:
    """They have it in front of them: but what they asked for is done all the same."""
    stop, yes = stopped(9, QuestionCause.LOOK, FINE, letter="b", stage=2, choices=(FINE,))
    seen = (*CLOSED_TOO[:-1], stop, CLOSED_TOO[-1])
    old = [noticed(the(standing(*AGREED, *CLOSED)), KEPT)]
    yours = Decided(KEPT, NoticeReason.YOURS)
    assert decided(*AGREED, *CLOSED, *old, *seen, asked=[yes]) == yours
    wants = wished(rings=NoticeVoice.STAGE_FINISHED)
    assert decided(*AGREED, *CLOSED, *old, wants, *seen, asked=[yes]) == Decided(RANG, ASKED)
    # They looked at other work, and what they wrote made a stage that is not looked at.
    after = (*worked(6, "c", stage=2), *checked(7, "c", stage=2))
    closed = StageClosed(stage=2, commit=commit("c"))
    story = (*AGREED, *CLOSED, *old, stop, *after, closed)
    assert decided(*story, asked=[yes]) is None
    # One that its check closed is news.
    assert decided(*AGREED, *CLOSED, *old, *CLOSED_TOO) is None


def test_a_question_is_never_silent_and_the_second_hour_rings() -> None:
    asked = (CHOSEN, PROPOSED)
    notice = the(standing(*asked))
    once = (*asked, noticed(notice, LATER))
    assert decided(*once) == HOUR
    assert decided(*once, now=HOUR) is None  # judged again, once
    later = HOUR + timedelta(hours=2)
    twice = (*once, noticed(notice, LATER, until=later))
    assert decided(*twice, now=HOUR) == later
    assert decided(*twice, now=later) == Decided(RANG, NoticeReason.HOUR)


def test_a_quiet_hour_that_is_taken_back_holds_no_more_and_was_no_judgement() -> None:
    asked = (CHOSEN, PROPOSED, wished(quiet_until=HOUR))
    story = standing(*asked)
    slept = (*asked, noticed(the(story), LATER, ASKED))
    assert decided(*slept) == HOUR
    ((event, _),) = wishes_of(story.events, NOW)
    dropped = NoticeWishDropped(wished=event.id, by=USER)
    assert decided(*slept, dropped) is None
    now = wished(rings=NoticeVoice.WAITS_FOR_YOU)
    assert decided(*slept, now) == Decided(RANG, ASKED)
    put_off_once = (*slept, noticed(the(story), LATER))
    assert decided(*put_off_once, now=HOUR) is None  # the night was not one of the two


def test_what_is_asked_after_an_hour_was_given_wins_over_the_hour() -> None:
    before = wished(rings=NoticeVoice.STAGE_FINISHED)
    asked = (CHOSEN, PROPOSED, before)
    given = (*asked, noticed(the(standing(*asked)), LATER))
    assert decided(*given) == HOUR  # what was asked for is of another voice
    assert decided(*given, wished(rings=NoticeVoice.WAITS_FOR_YOU)) == Decided(RANG, ASKED)


def test_without_a_judge_a_question_rings_and_the_rest_is_in_the_report() -> None:
    code = LIMITS_REACHED
    assert decided(CHOSEN, *leg(1, code=code), gone=code) == Decided(
        KEPT, NoticeReason.NO_JUDGE, code=code
    )
    assert decided(CHOSEN, PROPOSED, gone=BATTERY_LOW) == Decided(
        RANG, NoticeReason.NO_JUDGE, code=BATTERY_LOW
    )
    login = (CHOSEN, *leg(1, code=LOGIN_EXPIRED))
    assert decided(*login, gone=LOGIN_EXPIRED) == Decided(RANG, NoticeReason.LOGIN)


def test_what_who_judged_cost_is_in_what_the_project_cost() -> None:
    notice = the(standing(CHOSEN, PROPOSED))
    facts = [CHOSEN, PROPOSED, noticed(notice, LATER, cost="0.01"), noticed(notice, RANG, cost="x")]
    assert cost_of(standing(*facts).events) == Decimal("0.01")
    assert cost_of(standing(*facts, noticed(notice, RANG, cost="0.02")).events) == Decimal("0.03")
    assert cost_of(standing(CHOSEN, PROPOSED, noticed(notice, RANG)).events) is None


def test_of_two_stages_that_are_finished_the_last_is_told() -> None:
    story = standing(*AGREED, *CLOSED, *CLOSED_TOO)
    old, last = to_tell(story)
    another = Decided(KEPT, NoticeReason.ANOTHER)
    assert before_the_judge(old, story, now=NOW, bell=True, gone=None) == another
    assert before_the_judge(last, story, now=NOW, bell=True, gone=None) is None
    wants = standing(*AGREED, STAGE_ONE, *CLOSED, *CLOSED_TOO)
    old, _ = to_tell(wants)
    assert before_the_judge(old, wants, now=NOW, bell=True, gone=None) == Decided(RANG, ASKED)


def test_the_hour_of_what_was_put_off_is_there_until_it_is_told() -> None:
    asked = (CHOSEN, PROPOSED)
    notice = the(standing(*asked))
    assert put_off(standing(*asked)) is None and put_off(standing(*AGREED)) is None
    waits = noticed(notice, LATER, why="dorme")
    assert put_off(standing(*asked, waits)) == waits
    assert put_off(standing(*asked, waits, noticed(notice, RANG))) is None


# The card ----------------------------------------------------------------------------------------


def test_the_card_can_hold_no_sentence_and_says_what_ela_knows() -> None:
    """Every field is a number, a moment or a word of a closed list; the one name in it is the
    provider's, of a window of the plan."""
    texts = {
        name
        for name, one in {**NoticeCard.model_fields, **NoticeBefore.model_fields}.items()
        if "str" in str(one.annotation)
    }
    assert texts == set()
    window = PlanWindow(name="five_hour", used=0.4, returns_at=HOUR)
    facts = (
        *(
            *AGREED,
            WRITTEN,
            *leg(2, session_id="worker", asked=(question(9).id,), windows=(window,)),
        ),
    )
    story = standing(*facts, asked=[question(9)])
    seen = NOW - timedelta(minutes=2)
    rang = NoticeBefore(
        at=NOW, what=NoticeWhat.LOOK, outcome=RANG, here=True, said=NoticeWord.COULD_WAIT
    )
    card = card_of(
        the(story),
        story,
        now=NOW,
        offset=timedelta(hours=1),
        seen_at=seen,
        others=2,
        before=(rang,),
    )
    assert (card.stages, card.closed, card.stops, card.here, card.others) == (2, 0, True, True, 2)
    said = card_said(card)
    for words in ("Una pagina", "question 9", "Conta", "Il conto", "npm"):
        assert words not in said
    local = NOW.astimezone(timezone(timedelta(hours=1)))
    for line in (
        f"now: {local:%A %Y-%m-%d %H:%M}",
        "the work waits for the user: yes, REPORT is not allowed",
        "stages finished: 0 of 2",
        "other projects that can go on meanwhile: 2",
        "window five_hour of the user's plan, 40% used, it comes back",
        "the user is using ELA now: yes",
        "it rang, while they were using ELA; the user said that it could have waited",
    ):
        assert line in said, line


def test_the_card_says_what_ela_does_not_know() -> None:
    said = card_said(CARD.model_copy(update={"windows": (PlanWindow(name="x"),), "put_off": 1}))
    assert "the user last did something with ELA: not since ELA was started" in said
    assert "times before: none" in said and "window x of the user's plan\n" in said
    assert "it was put off already: 1 time" in said and "this project stands still: no" in said


def test_the_card_of_a_stage_says_whether_the_work_goes_on_after_it() -> None:
    def said(*facts: ProjectFact, **more: Any) -> str:
        story = standing(*facts, **more)
        notice = next(one for one in reversed(to_tell(story)) if one.what is NoticeWhat.STAGE)
        known = {"now": NOW, "offset": timedelta(0), "seen_at": None, "others": 0, "before": ()}
        return card_said(card_of(notice, story, **known))  # type: ignore[arg-type]

    goes = said(*AGREED, *CLOSED)
    assert "it was the last" not in goes and "this project stands still: no" in goes
    asks = (*AGREED, *CLOSED, *leg(4, session_id="w", asked=(question(9).id,), stage=2))
    assert "this project stands still: yes" in said(*asks, asked=[question(9)])
    last = said(*AGREED, *CLOSED, *CLOSED_TOO)
    assert "it was the last: the project is done" in last and "stands still" not in last


def test_who_was_not_there_for_five_minutes_is_not_using_ela() -> None:
    story = standing(CHOSEN, PROPOSED)

    def here(seen_at: datetime | None) -> bool:
        known = {"now": NOW, "offset": timedelta(0), "others": 0, "before": ()}
        return card_of(the(story), story, seen_at=seen_at, **known).here  # type: ignore[arg-type]

    assert here(NOW - timedelta(minutes=4)) and not here(NOW - timedelta(minutes=5))
    assert not here(None)


def test_every_what_and_every_word_has_its_line() -> None:
    for what in NoticeWhat:
        assert card_said(CARD.model_copy(update={"what": what}))
    assert set(notices.HAPPENED) == set(NoticeWhat)
    assert set(notices._SAID) == {None, *NoticeWord}  # noqa: SLF001


def test_the_cards_after_learn_from_the_last_ten_words_and_the_last_five_rings() -> None:
    facts: list[ProjectFact] = [CHOSEN, PROPOSED]
    notice = the(standing(*facts))
    facts += [noticed(notice, KEPT) for _ in range(12)] + [noticed(notice, RANG) for _ in range(7)]
    story = standing(*facts)
    assert [one.outcome for one in learnt(told_of(story.events))] == [RANG] * 5
    words = [
        NoticeSaid(notice=one.event.id, word=NoticeWord.SHOULD_HAVE_RUNG, by=USER)
        for one in told_of(story.events)[:12]
    ]
    told = told_of(standing(*facts, *words).events)
    assert [one.outcome for one in learnt(told)] == [KEPT] * 10 + [RANG] * 5
    back = NoticeSaid(notice=told[11].event.id, word=None, by=USER)
    assert told_of(standing(*facts, *words, back).events)[11].word is None


# What the session says ---------------------------------------------------------------------------


def test_the_three_forms_of_an_answer() -> None:
    assert judged(" NOW - è fermo da un'ora\n", CARD) == Decided(
        RANG, JUDGED, why="è fermo da un'ora"
    )
    assert judged("REPORT - va avanti da sé", CARD) == Decided(KEPT, JUDGED, why="va avanti da sé")
    local = (NOW + timedelta(hours=5)).astimezone(timezone(timedelta(minutes=CARD.offset)))
    hour = local.replace(second=0, microsecond=0)
    assert judged(f"AT {hour:%Y-%m-%d %H:%M} - dorme", CARD) == Decided(
        LATER, JUDGED, hour, "dorme"
    )


@pytest.mark.parametrize(
    "text",
    [
        *("", "NOW", "NOW - ", "now - perché", "I think: NOW - perché", "MAYBE - perché"),
        *("NOW - perché\nREPORT - perché", "AT 08:30 - perché", "AT 2026-13-45 08:30 - perché"),
    ],
)
def test_what_is_not_in_the_form_is_no_answer(text: str) -> None:
    assert judged(text, CARD) is None


@pytest.mark.parametrize("hours", [-1.0, 0.0, 12.1, 48.0])
def test_an_hour_that_is_gone_or_too_far_is_no_answer(hours: float) -> None:
    card = CARD.model_copy(update={"now": NOW.replace(second=0, microsecond=0)})
    local = (card.now + timedelta(hours=hours)).astimezone(timezone(timedelta(minutes=60)))
    assert judged(f"AT {local:%Y-%m-%d %H:%M} - perché", card) is None
    twelve = (card.now + HOURS_MOST).astimezone(timezone(timedelta(minutes=60)))
    assert judged(f"AT {twelve:%Y-%m-%d %H:%M} - perché", card) is not None


def test_a_question_is_not_left_for_the_report() -> None:
    asks = CARD.model_copy(update={"what": NoticeWhat.LOOK})
    assert judged("REPORT - può aspettare", asks) is None
    assert judged("NOW - aspetta te", asks) is not None


def test_the_sentence_of_who_judges_is_kept_as_it_was_said_and_short() -> None:
    said = judged(f"NOW - a\u202eb{'x' * 500}", CARD)
    assert said is not None and said.why.startswith("a\u202eb") and len(said.why) == 300


def test_a_notice_that_makes_no_sense_is_refused() -> None:
    notice = the(standing(CHOSEN, PROPOSED))
    with pytest.raises(ValueError, match="has its hour"):
        noticed(notice, KEPT, until=HOUR)
    with pytest.raises(ValueError, match="only the end of a stage"):
        NoticeWish(rings=NoticeVoice.ON_HOLD, stage=1)
    for never in ({"quiet_from": HOUR}, {"quiet_from": HOUR, "quiet_until": HOUR}):
        with pytest.raises(ValueError, match="later still|a wish is"):
            NoticeWish(rings=None, **never)
    with pytest.raises(ValueError, match="later still"):
        NoticeWish(rings=NoticeVoice.ON_HOLD, quiet_from=HOUR)
    for both in ({"rings": None}, {"rings": NoticeVoice.ON_HOLD, "quiet_until": HOUR}):
        with pytest.raises(ValueError, match="a wish is"):
            NoticeWish(**both)  # type: ignore[arg-type]
