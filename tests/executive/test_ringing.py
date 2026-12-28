"""ELA tells the user of the projects (M14.7, ADR 0084 §10), with a whole room and a bell that rings
nowhere: what rings, what does not and why, and that the work waits for none of it."""

from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest

from ela.domain import (
    AuditEventType,
    ErrorMetadata,
    LegBegan,
    ModelChosen,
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
    ProjectEvent,
    ProjectId,
    QuestionCause,
)
from ela.executive.notices import OUT_OF_FORM, RING_OR_NOT
from ela.executive.standing import State, said_of
from ela.ports import (
    BATTERY_LOW,
    FENCE_NOT_HELD,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    AskedQuestion,
    ShortAnswer,
)
from ela.testing.fakes import FakeBell
from tests.executive.rig import SAID, TOMMASO, Rig, asks, broke, done, judged, planned, rig

RANG, LATER, KEPT = NoticeOutcome.RANG, NoticeOutcome.LATER, NoticeOutcome.KEPT
YOU, STAGE, HOLD = "project_waits_for_you", "stage_finished", "project_on_hold"
ASKS = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "La parola segreta?", ())


async def told(ela: Rig, project: ProjectId) -> list[Noticed]:
    return [one for one in await ela.facts(project) if isinstance(one, Noticed)]


def at(ela: Rig, **later: float) -> str:
    """An answer that puts it off to so much later, on the clock of the card."""
    return f"AT {(ela.w.now + timedelta(**later)).astimezone():%Y-%m-%d %H:%M} - dorme"


async def test_the_session_that_judges_hears_the_card_alone_and_the_phone_rings() -> None:
    ela = rig(planned())
    ela.sessions.answers = [ShortAnswer("NOW - aspetta il suo sì", "0.01")]
    project = await ela.chosen()
    ((model, instructions, card),) = ela.sessions.questioned
    assert (model, instructions) == ("opus", RING_OR_NOT)
    assert "a goal and a roadmap are ready" in card
    for word in ("pagina", SAID, str(project), "npm"):
        assert word not in card
    (one,) = await told(ela, project)
    assert (one.what, one.outcome, one.reason) == (NoticeWhat.ROADMAP, RANG, NoticeReason.JUDGED)
    assert (one.why, one.cost) == ("aspetta il suo sì", "0.01")
    assert ela.bell.said == [YOU]


async def test_the_audit_says_that_it_rang_and_no_word_of_who_judged() -> None:
    ela = rig(planned())
    ela.sessions.answers = [ShortAnswer("NOW - la pagina aspetta")]
    project = await ela.chosen()
    (rung,) = await ela.rows(AuditEventType.BELL_RUNG)
    assert rung.payload == {
        "project_id": str(project),
        "voice": "WAITS_FOR_YOU",
        "provider": "fake",
        "delivered": True,
    }
    rows = await ela.w.audit.read()
    assert all("la pagina aspetta" not in one.model_dump_json() for one in rows)
    noted = rows[-1].payload
    assert (noted["fact"], noted["outcome"], noted["reason"]) == ("NOTICED", "RANG", "JUDGED")


async def test_a_ring_that_does_not_arrive_is_rung_again_until_one_does() -> None:
    """The network was down, or the provider was: a question that rang nowhere has not rung."""
    ela = rig(planned())
    ela.sessions.answers = [ShortAnswer("NOW - aspetta il suo sì", "0.01")]
    ela.bell.delivers = False
    project = await ela.chosen()
    (lost,) = await told(ela, project)
    assert (lost.outcome, lost.reason, lost.why) == (
        LATER,
        NoticeReason.NOT_ARRIVED,
        "aspetta il suo sì",
    )
    assert lost.until == ela.w.now + timedelta(minutes=5)
    await ela.later(minutes=5)
    ela.bell.delivers = True
    await ela.later(minutes=10)
    first, second, last = await told(ela, project)
    assert (first, second.reason) == (lost, NoticeReason.NOT_ARRIVED)
    assert (last.outcome, last.reason) == (RANG, NoticeReason.NOT_ARRIVED)
    assert ela.bell.said == [YOU] * 3 and len(ela.sessions.questioned) == 1, "judged once"
    rows = await ela.rows(AuditEventType.BELL_RUNG)
    assert [one.payload["delivered"] for one in rows] == [False, False, True]
    await ela.later(hours=12)
    assert len(ela.bell.said) == 3


async def test_what_cannot_be_written_is_not_rung_nor_judged_again() -> None:
    """The disk was full: the bell had rung, and it is the fact that is tried again."""
    ela = rig(planned())
    ela.sessions.answers = [ShortAnswer("NOW - subito", "0.01")]
    kept, full = ela.projects.note, [True]

    async def note(event: ProjectEvent) -> None:
        if isinstance(event.fact, Noticed) and full:
            raise OSError("no space left on the device")
        await kept(event)

    ela.projects.note = note  # type: ignore[method-assign]
    project = await ela.chosen()
    for _ in range(3):
        await ela.later(minutes=1)
    assert ela.bell.said == [YOU] and await told(ela, project) == []
    full.clear()
    await ela.later(minutes=1)
    (one,) = await told(ela, project)
    assert (one.outcome, one.why, one.cost) == (RANG, "subito", "0.01")
    assert ela.bell.said == [YOU] and len(ela.sessions.questioned) == 1
    assert len(await ela.rows(AuditEventType.BELL_RUNG)) == 1


async def test_the_work_does_not_wait_for_who_judges() -> None:
    """The first stage is finished, and while somebody thinks of the bell the second is done."""
    ela = rig(planned(), done(), judged(), done("second"))
    project = await ela.chosen()
    ela.sessions.answering = asyncio.Event()
    await ela.yes(project)
    assert {1, 2} <= {one.stage for one in await ela.facts(project) if isinstance(one, LegBegan)}
    assert ela.bell.said == [YOU]  # the roadmap, before


async def test_a_stage_that_does_not_ring_is_written_with_why() -> None:
    ela = rig(planned(), done(), judged(), asks(ASKS))
    ela.sessions.answers = [
        ShortAnswer("NOW - il sì"),
        ShortAnswer("REPORT - il lavoro va avanti da sé"),
        ShortAnswer("NOW - è fermo"),
    ]
    project = await ela.agreed()
    roadmap, stage, question = await told(ela, project)
    assert (stage.what, stage.outcome, stage.why) == (
        NoticeWhat.STAGE,
        KEPT,
        "il lavoro va avanti da sé",
    )
    assert (question.what, question.outcome) == (NoticeWhat.QUESTION, RANG)
    assert ela.bell.said == [YOU, YOU]
    assert [one.what for one in question.card.before] == [NoticeWhat.ROADMAP]


async def test_how_many_other_projects_go_on_does_not_count_its_own_work() -> None:
    """The first stage is told while the session of the second is at work, and waits."""
    ela = rig(planned(), done(), judged(), asks(ASKS))
    ela.sessions.asked = asyncio.Event()
    project = await ela.agreed()
    assert (await ela.room.standing(project)).going is not None
    stage = next(one for one in await told(ela, project) if one.what is NoticeWhat.STAGE)
    assert stage.card.others == 0
    ela.sessions.ends = [planned()]
    another = await ela.chosen()
    assert (await told(ela, another))[0].card.others == 1
    ela.sessions.asked.set()
    await ela.quiet()


async def test_a_question_that_is_put_off_is_judged_again_at_its_hour_and_then_rings() -> None:
    ela = rig(planned())
    ela.sessions.answers = [ShortAnswer(at(ela, hours=2))]
    project = await ela.chosen()
    (first,) = await told(ela, project)
    assert first.outcome is LATER and ela.bell.said == []
    await ela.later(hours=1)
    assert len(ela.sessions.questioned) == 1
    ela.sessions.answers = [ShortAnswer(at(ela, hours=3))]
    await ela.later(hours=1)
    assert "it was put off already" in ela.sessions.questioned[1][2]
    await ela.later(hours=2)
    _, second, last = await told(ela, project)
    assert second.outcome is LATER
    assert (last.outcome, last.reason) == (RANG, NoticeReason.HOUR)
    assert len(ela.sessions.questioned) == 2 and ela.bell.said == [YOU]


async def test_an_hour_is_kept_over_a_restart_and_an_answer_ends_it() -> None:
    ela = rig(planned())
    ela.sessions.answers = [ShortAnswer(at(ela, hours=2))]
    project = await ela.chosen()
    await ela.room.stopped()
    again = ela.reborn()
    await again.room.at_start()
    await again.quiet()
    assert again.sessions.questioned == [] and len(await told(again, project)) == 1
    await again.yes(project)
    await again.later(hours=3)
    assert [one.what for one in await told(again, project)].count(NoticeWhat.ROADMAP) == 1


async def test_without_an_answer_in_the_form_a_question_rings_and_a_stage_does_not() -> None:
    ela = rig(planned(), done(), judged(), asks(ASKS))
    ela.sessions.answers = [ShortAnswer("I would ring"), ShortAnswer("I would not")]
    project = await ela.agreed()
    roadmap, stage, question = await told(ela, project)
    assert (roadmap.outcome, roadmap.reason, roadmap.unjudged) == (
        RANG,
        NoticeReason.NO_JUDGE,
        OUT_OF_FORM,
    )
    assert (stage.outcome, stage.unjudged) == (KEPT, OUT_OF_FORM)
    assert (question.outcome, question.unjudged) == (RANG, "project.provider_busy")


async def test_nobody_is_asked_while_the_plan_the_login_or_the_mac_cannot_go() -> None:
    limits = rig(broke(LIMITS_REACHED))
    project = await limits.chosen()
    (one,) = await told(limits, project)
    assert (one.outcome, one.unjudged) == (KEPT, LIMITS_REACHED)
    login = rig(broke(LOGIN_EXPIRED))
    project = await login.chosen()
    (one,) = await told(login, project)
    assert (one.outcome, one.reason) == (RANG, NoticeReason.LOGIN)
    assert login.bell.said == [HOLD] and limits.bell.said == []
    flat = rig(planned())
    flat.wanting = ErrorMetadata(code=BATTERY_LOW, message="low")
    project = await flat.chosen()
    (one,) = await told(flat, project)
    assert (one.what, one.outcome, one.unjudged) == (NoticeWhat.MACHINE, KEPT, BATTERY_LOW)
    for ela in (limits, login, flat):
        assert ela.sessions.questioned == []


async def test_what_the_user_asked_for_is_done_and_nobody_judges_it() -> None:
    ela = rig(planned(), done(), judged(), asks(ASKS))
    project = await ela.chosen()
    ela.sessions.questioned.clear()
    first = NoticeWish(rings=NoticeVoice.STAGE_FINISHED, stage=1)
    await ela.says(project, NoticeWished(words="la prima", wish=first, by=TOMMASO.id))
    quiet = NoticeWish(rings=None, quiet_until=ela.w.now + timedelta(hours=8))
    await ela.yes(project)
    assert ela.bell.said == [YOU, STAGE, YOU]
    assert len(ela.sessions.questioned) == 1  # the question; the stage was asked for
    await ela.says(project, NoticeWished(words="stanotte no", wish=quiet, by=TOMMASO.id))
    ela.sessions.ends = [asks(ASKS)]
    await ela.answer("una risposta")
    last = (await told(ela, project))[-1]
    assert (last.outcome, last.reason, last.until) == (LATER, NoticeReason.ASKED, quiet.quiet_until)
    assert said_of(await ela.room.standing(project)).state is State.WAITS_FOR_YOU  # T4 as it was
    ela.sessions.answers = [ShortAnswer("NOW - è mattina")]
    await ela.later(hours=8)
    assert ela.bell.said == [YOU, STAGE, YOU, YOU]


async def test_a_quiet_night_does_not_make_the_work_wait_for_the_morning() -> None:
    """The limits come back in an hour, and the bell is quiet for eight: the project wakes at the
    first of the two."""
    back = timedelta(hours=1)
    ela = rig(broke(LIMITS_REACHED), planned())
    ela.sessions.ends[0] = broke(LIMITS_REACHED, returns_at=ela.w.now + back)
    project = await ela.born()
    quiet = NoticeWish(rings=None, quiet_until=ela.w.now + timedelta(hours=8))
    await ela.says(project, NoticeWished(words="stanotte no", wish=quiet, by=TOMMASO.id))
    await ela.says(project, ModelChosen(model="opus", by=TOMMASO.id, seen=None))
    (one,) = await told(ela, project)
    assert (one.what, one.outcome, one.until) == (NoticeWhat.LIMITS, LATER, quiet.quiet_until)
    await ela.later(hours=1, minutes=1)
    assert "PLAN_PROPOSED" in await ela.kinds(project)


async def test_a_wish_that_comes_while_somebody_judges_wins() -> None:
    ela = rig(planned())
    ela.sessions.answering = asyncio.Event()
    ela.sessions.answers = [ShortAnswer("NOW - subito")]
    project = await ela.chosen()
    quiet = NoticeWish(rings=None, quiet_until=ela.w.now + timedelta(hours=8))
    await ela.says(project, NoticeWished(words="stanotte no", wish=quiet, by=TOMMASO.id))
    ela.sessions.answering.set()
    await ela.quiet()
    (one,) = await told(ela, project)
    assert (one.outcome, one.reason) == (LATER, NoticeReason.ASKED) and ela.bell.said == []


async def test_an_hour_asked_for_again_while_somebody_judges_holds_and_the_cost_is_written() -> (
    None
):
    """«Not tonight», taken back, and asked for again before who judges has answered: the hour is
    the one that was written already, and what the judge cost is of the project all the same."""
    ela = rig(planned())
    quiet = NoticeWish(rings=None, quiet_until=ela.w.now + timedelta(hours=8))
    tonight = NoticeWished(words="stanotte no", wish=quiet, by=TOMMASO.id)
    project = await ela.born()
    await ela.says(project, tonight)
    await ela.says(project, ModelChosen(model="opus", by=TOMMASO.id))
    assert [one.reason for one in await told(ela, project)] == [NoticeReason.ASKED]
    ela.sessions.answering = asyncio.Event()
    ela.sessions.answers = [ShortAnswer("NOW - subito", "0.01")]
    wished = next(
        one.id for one in await ela.projects.events(project) if isinstance(one.fact, NoticeWished)
    )
    await ela.says(project, NoticeWishDropped(wished=wished, by=TOMMASO.id))
    assert len(ela.sessions.questioned) == 1
    await ela.says(project, tonight)
    ela.sessions.answering.set()
    await ela.quiet()
    last = (await told(ela, project))[-1]
    assert (last.outcome, last.reason, last.until) == (LATER, NoticeReason.ASKED, quiet.quiet_until)
    assert last.cost == "0.01" and ela.bell.said == []


async def test_the_hour_of_a_stage_comes_while_the_next_one_is_worked_on() -> None:
    """The page says at which hour ELA decides again: a leg that takes the whole night does not
    keep it from doing it."""
    ela = rig(planned(), done(), judged(), asks(ASKS))
    ela.sessions.asked = asyncio.Event()
    ela.sessions.answers = [ShortAnswer("NOW - il sì"), ShortAnswer(at(ela, hours=2))]
    project = await ela.agreed()
    assert (await told(ela, project))[-1].outcome is LATER and ela.bell.said == [YOU]
    ela.sessions.answers = [ShortAnswer("NOW - è mattina")]
    await ela.later(hours=2)
    assert (await ela.room.standing(project)).going is not None
    last = (await told(ela, project))[-1]
    assert (last.what, last.outcome, last.why) == (NoticeWhat.STAGE, RANG, "è mattina")
    assert ela.bell.said == [YOU, STAGE]


async def test_what_the_user_asks_of_the_bell_holds_while_a_leg_goes() -> None:
    ela = rig(planned(), done(), judged(), asks(ASKS))
    ela.sessions.asked = asyncio.Event()
    ela.sessions.answers = [ShortAnswer("NOW - il sì"), ShortAnswer(at(ela, hours=2))]
    project = await ela.agreed()
    always = NoticeWished(
        words="avvisami quando una tappa è finita",
        wish=NoticeWish(rings=NoticeVoice.STAGE_FINISHED),
        by=TOMMASO.id,
    )
    await ela.says(project, always)
    last = (await told(ela, project))[-1]
    assert (last.what, last.outcome, last.reason) == (NoticeWhat.STAGE, RANG, NoticeReason.ASKED)


async def test_a_question_that_is_answered_while_somebody_judges_does_not_ring() -> None:
    ela = rig(planned())
    ela.sessions.answering = asyncio.Event()
    ela.sessions.answers = [ShortAnswer("NOW - subito", "0.01")]
    project = await ela.chosen()
    await ela.yes(project)
    ela.sessions.answering.set()
    await ela.quiet()
    assert YOU not in ela.bell.said or ela.sessions.questioned[1:]
    (one,) = [one for one in await told(ela, project) if one.what is NoticeWhat.ROADMAP]
    # What the judgement cost was spent all the same, and it is in what the project costs.
    assert (one.outcome, one.reason, one.cost) == (KEPT, NoticeReason.OVER, "0.01")


async def test_a_project_closed_to_the_phone_does_not_ring_and_nobody_judges() -> None:
    ela = rig(planned())
    project = await ela.born()
    await ela.says(project, PhoneSet(open=False, by=TOMMASO.id))
    await ela.says(project, ModelChosen(model="opus", by=TOMMASO.id, seen=None))
    (one,) = await told(ela, project)
    assert (one.outcome, one.reason) == (KEPT, NoticeReason.NO_PHONE)
    assert ela.bell.said == [] and ela.sessions.questioned == []


async def test_with_no_bell_nothing_is_judged_and_it_is_written_once() -> None:
    ela = Rig(bell=FakeBell(ready=False))
    ela.sessions.ends = [planned()]
    project = await ela.chosen()
    await ela.later(hours=1)
    (one,) = await told(ela, project)
    assert (one.outcome, one.reason) == (KEPT, NoticeReason.NO_BELL)
    assert ela.sessions.questioned == [] and await ela.rows(AuditEventType.BELL_RUNG) == []


async def test_what_the_user_said_of_a_notice_is_in_the_next_card_of_every_project() -> None:
    ela = rig(planned(), planned())
    ela.seen.at = ela.w.now
    project = await ela.chosen()
    events = await ela.projects.events(project)
    notice = next(one.id for one in events if isinstance(one.fact, Noticed))
    await ela.says(project, NoticeSaid(notice=notice, word=NoticeWord.COULD_WAIT, by=TOMMASO.id))
    other = await ela.chosen()
    (one,) = await told(ela, other)
    card: NoticeCard = one.card
    assert [before.said for before in card.before] == [NoticeWord.COULD_WAIT]
    assert card.here and card.before[0].here and card.others == 0
    assert "could have waited" in ela.sessions.questioned[-1][2]


async def test_a_project_closed_to_the_phone_is_not_in_the_card_of_another() -> None:
    """What who judges writes is read on the phone: it must not hear of a project that is not
    there, nor how many there are."""
    ela = rig(planned(), done(), judged(), asks(ASKS))
    ela.sessions.asked = asyncio.Event()
    hidden = await ela.agreed()
    events = await ela.projects.events(hidden)
    notice = next(one.id for one in events if isinstance(one.fact, Noticed))
    await ela.says(hidden, NoticeSaid(notice=notice, word=NoticeWord.COULD_WAIT, by=TOMMASO.id))
    assert (await ela.room.standing(hidden)).going is not None
    ela.sessions.ends = [planned(), planned()]
    seen = (await told(ela, await ela.chosen()))[0].card
    assert seen.others == 1 and [one.said for one in seen.before] != []  # the control
    await ela.says(hidden, PhoneSet(open=False, by=TOMMASO.id))
    card = (await told(ela, await ela.chosen()))[0].card
    assert card.others == 0 and NoticeWord.COULD_WAIT not in [one.said for one in card.before]
    ela.sessions.asked.set()
    await ela.quiet()


@pytest.mark.parametrize("how", ["the room is told", "the signal comes first"])
async def test_an_ela_that_closes_asks_nobody_of_the_next_project_and_rings_nothing(
    how: str,
) -> None:
    """The one who judges is stopped, and there is another project in the queue: what cannot be
    asked any more was not decided by anybody, and is told at the next start."""
    ela = rig(planned(), planned())
    ela.sessions.answering = asyncio.Event()
    one, two = await ela.chosen(), await ela.chosen()
    assert len(ela.sessions.questioned) == 1
    if how == "the signal comes first":
        ela.stopping.set()
        ela.sessions.answers = [ErrorMetadata(code=FENCE_NOT_HELD, message="stopped 137")]
        ela.sessions.answering.set()
        await ela.quiet()
    await ela.room.stopped()
    assert ela.bell.said == [] and len(ela.sessions.questioned) == 1
    assert await told(ela, one) == await told(ela, two) == []
    again = ela.reborn()
    await again.room.at_start()
    await again.quiet()
    assert again.bell.said == [YOU, YOU]


async def test_an_ela_that_closes_while_somebody_judges_rings_nothing_and_tells_it_after() -> None:
    ela = rig(planned())
    ela.sessions.answering = asyncio.Event()
    project = await ela.chosen()
    await ela.room.stopped()
    assert ela.bell.said == [] and await told(ela, project) == []
    again = ela.reborn()
    await again.room.at_start()
    await again.quiet()
    assert again.bell.said == [YOU]


async def test_a_bell_that_breaks_is_tried_again_and_the_work_knows_nothing_of_it() -> None:
    ela = rig(planned())
    rings, broken = ela.bell.project_waits_for_you, [True]

    async def breaks() -> bool:
        if broken.pop() if broken else False:
            raise RuntimeError("the bell is broken")
        return await rings()

    ela.bell.project_waits_for_you = breaks  # type: ignore[method-assign]
    project = await ela.chosen()
    (one,) = await told(ela, project)
    assert (one.outcome, one.reason) == (LATER, NoticeReason.NOT_ARRIVED)
    assert said_of(await ela.room.standing(project)).state is State.WAITS_FOR_YOU
    await ela.later(minutes=5)
    assert ela.bell.said == [YOU] and (await told(ela, project))[-1].outcome is RANG
