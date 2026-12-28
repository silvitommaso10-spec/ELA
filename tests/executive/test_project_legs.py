"""One leg of a project, by its trade (M14.7, ADR 0084 §3-§5): what it writes before, while and
after the session, and **what never makes a stage pass**."""

from __future__ import annotations

import asyncio
import re
from dataclasses import replace
from typing import Any

import pytest

from ela.domain import (
    LINE_CHARS,
    AuditEvent,
    AuditEventType,
    ChangeAsked,
    CopyMade,
    ErrorMetadata,
    LegBegan,
    LegEnded,
    LegTrade,
    ModelChosen,
    PictureSize,
    PlanWritten,
    ProjectFact,
    ProjectHalted,
    ProjectResumed,
    QuestionCause,
    StageChecked,
    StageClosed,
    StagePictured,
    TestsRan,
)
from ela.executive.legs import NO_TESTS, NOWHERE
from ela.executive.moves import FINE, PUT_THEM_BACK, Needed, NeedsUser
from ela.executive.roadmap import files
from ela.executive.words import RECORD_LOST
from ela.permissions.capabilities import PROJECT_PLAN
from ela.ports import (
    COPY_NOT_MADE,
    FOLDER_CHANGED,
    NOT_CLOSED,
    QUESTION_NOT_KEPT,
    RECORD_GONE,
    SESSION_BROKE,
    SESSION_STOPPED,
    WORK_REFUSED,
    WORK_REWRITTEN,
    AskedQuestion,
    Pictured,
    TakenWork,
    Verdict,
    WorkSeen,
)
from ela.testing.fakes import FakeLeg, FakeStop
from tests.executive.rig import TOMMASO, Rig, asks, broke, done, end, judged, planned, rig, shows
from tests.executive.told import PLAN

COLOUR = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "Di che colore?", ("rosso", "verde"))
TITLE = AskedQuestion(QuestionCause.PLAN_MUST_CHANGE, "E il titolo?", ())
CHOSEN = ModelChosen(model="opus", by=TOMMASO.id)


def refused(code: str, why: str = "why") -> ErrorMetadata:
    return ErrorMetadata(code=code, message=why)


def of(facts: list[ProjectFact], kind: type[Any]) -> list[Any]:
    return [one for one in facts if isinstance(one, kind)]


async def checked(this: Rig) -> tuple[list[StageChecked], bool]:
    """What the checks of the first stage said, and whether it was closed."""
    facts = await this.facts(await this.agreed())
    return of(facts, StageChecked), bool(of(facts, StageClosed))


# The plan ---------------------------------------------------------------------------------------


async def test_the_copy_is_made_once_and_from_the_folder_the_user_saw() -> None:
    this = rig(broke(SESSION_BROKE, "planner"), planned())
    project = await this.born("/a/folder")
    await this.says(project, ModelChosen(model="opus", by=TOMMASO.id, seen="seen"))
    assert this.sessions.opened == [(project, "/a/folder")]
    assert len(this.sessions.legs) == 2
    assert len(of(await this.facts(project), CopyMade)) == 1


async def test_a_folder_that_changed_after_the_user_saw_it_is_asked_of_them_again() -> None:
    this = rig(planned())
    project = await this.born("/a/folder")
    await this.says(project, ModelChosen(model="opus", by=TOMMASO.id, seen="other"))
    assert this.sessions.legs == []
    move = (await this.room.standing(project)).move
    assert isinstance(move, NeedsUser) and (move.what, move.code) == (Needed.MODEL, FOLDER_CHANGED)


async def test_a_folder_the_user_was_never_shown_is_not_copied() -> None:
    """Without the mark of a page there is nothing to compare with: it is not «as they saw it»."""
    this = rig(planned())
    project = await this.chosen("/a/folder")
    assert (this.sessions.opened, this.sessions.legs) == ([], [])
    move = (await this.room.standing(project)).move
    assert isinstance(move, NeedsUser) and (move.what, move.code) == (Needed.MODEL, FOLDER_CHANGED)


async def test_a_copy_that_is_not_made_starts_nothing_and_waits_for_the_user() -> None:
    this = rig(planned(), unopened=refused(COPY_NOT_MADE))
    project = await this.chosen()
    assert this.sessions.legs == []
    move = (await this.room.standing(project)).move
    assert isinstance(move, NeedsUser) and (move.what, move.code) == (Needed.RESUME, COPY_NOT_MADE)


async def test_a_plan_proposed_while_the_user_asked_for_a_change_is_not_shown() -> None:
    this = rig(planned())
    this.sessions.held = asyncio.Event()
    project = await this.born()
    await this.says(project, CHOSEN)
    note = this.room._legs.note  # noqa: SLF001
    await note(project, ChangeAsked(words="con le foto", by=TOMMASO.id), TOMMASO)
    this.sessions.held.set()
    await this.until(lambda: len(this.sessions.legs) == 2)
    kinds = await this.kinds(project)
    assert "PLAN_PROPOSED" not in kinds
    assert "con le foto" in this.sessions.legs[1].prompt


async def test_the_stages_that_are_done_go_to_the_session_that_plans_again() -> None:
    this = rig(planned(), done(), judged(), done("second"), judged(), planned())
    project = await this.agreed()
    await this.says(project, ChangeAsked(words="basta così", by=TOMMASO.id))
    last = this.sessions.legs[-1]
    assert last.trade is LegTrade.PLAN and last.kept == PLAN.stages[:1]


# The work ---------------------------------------------------------------------------------------


async def test_ela_writes_the_two_files_before_the_first_stage_and_never_again() -> None:
    this = rig(planned(), done(), judged(), done("second"), judged())
    project = await this.agreed()
    assert this.sessions.written == [files(PLAN)]
    assert len(of(await this.facts(project), PlanWritten)) == 1
    work = [one for one in this.sessions.legs if one.trade is LegTrade.WORK]
    assert [one.managers for one in work] == [PLAN.managers] * 2


async def test_a_leg_that_ended_badly_has_its_commits_all_the_same() -> None:
    this = rig(planned(), broke(SESSION_BROKE), done(), judged())
    project = await this.agreed()
    _, bad, *_ = of(await this.facts(project), LegEnded)
    assert (bad.code, bad.commit) == (SESSION_BROKE, "0" * 40)
    assert this.sessions.away == [], "only the Mac puts away what is in no commit"


async def test_of_a_leg_that_is_still_alive_nothing_is_taken() -> None:
    this = rig(planned(), broke(NOT_CLOSED, closed=False))
    await this.agreed()
    assert this.sessions.taken == []


async def test_commits_that_do_not_come_out_do_not_change_why_the_leg_ended() -> None:
    this = rig(planned(), broke(SESSION_BROKE), done(), judged())
    this.sessions.commits = [TakenWork("0" * 40), refused(WORK_REFUSED), TakenWork("b" * 40)]
    project = await this.agreed()
    _, bad, *_ = of(await this.facts(project), LegEnded)
    assert (bad.code, bad.commit) == (SESSION_BROKE, "0" * 40), "the commit of the two files"


@pytest.mark.parametrize("code", [WORK_REWRITTEN, WORK_REFUSED])
async def test_work_that_cannot_be_taken_goes_back_with_its_reason(code: str) -> None:
    this = rig(planned(), done(), done(), judged())
    this.sessions.commits = [
        TakenWork("0" * 40),
        refused(code, "un fascio rotto"),
        TakenWork("b" * 40),
    ]
    await this.agreed()
    again = this.sessions.legs[2]
    assert again.resume == "worker" and "un fascio rotto" in again.prompt


async def test_a_record_that_is_gone_begins_again_once_and_hears_everything() -> None:
    this = rig(planned(), asks(COLOUR), broke(RECORD_GONE, None), done("new"), judged())
    project = await this.agreed()
    await this.answer("verde")
    _, _, resumed, fresh, _ = this.sessions.legs[:5]
    assert (resumed.resume, fresh.resume) == ("worker", None)
    assert fresh.prompt.startswith(RECORD_LOST)
    for words in (PLAN.goal, "Di che colore?", "verde"):
        assert words in fresh.prompt, words
    assert PLAN.goal not in resumed.prompt, "one that goes on hears only what is new"
    (row,) = [
        one
        for one in await this.rows(AuditEventType.PROJECT_SESSION_ENDED)
        if one.payload["record_gone"]
    ]
    assert row.payload["project_id"] == str(project)


async def test_a_new_session_that_says_its_record_is_gone_is_a_try_like_the_others() -> None:
    this = rig(planned(), broke(RECORD_GONE, None), done(), judged())
    await this.agreed()
    assert [one.resume for one in this.sessions.legs[:3]] == [None, None, None]
    assert not any(one.prompt.startswith(RECORD_LOST) for one in this.sessions.legs)


async def test_a_leg_that_raises_is_stopped_and_written_by_its_name_alone() -> None:
    this = rig(planned(), done(), judged())

    async def breaks(*_: object) -> None:
        raise KeyError("una parola del progetto")

    project = await this.chosen()
    work, this.sessions.work = this.sessions.work, breaks  # type: ignore[method-assign, assignment]
    takes = this.sessions.stop

    async def stop(one: Any) -> bool:
        this.sessions.work = work  # type: ignore[method-assign]
        return await takes(one)

    this.sessions.stop = stop  # type: ignore[method-assign]
    await this.yes(project)
    ends = of(await this.facts(project), LegEnded)
    assert (ends[1].code, ends[1].message) == (SESSION_BROKE, "KeyError")


async def test_a_leg_that_raises_and_does_not_die_says_that_it_is_not_closed() -> None:
    this = rig(planned())
    project = await this.chosen()

    async def breaks(*_: object) -> None:
        raise KeyError("x")

    async def stop(_: object) -> bool:
        return False

    this.sessions.work, this.sessions.stop = breaks, stop  # type: ignore[method-assign, assignment]
    await this.yes(project)
    assert of(await this.facts(project), LegEnded)[1].code == NOT_CLOSED
    move = (await this.room.standing(project)).move
    assert isinstance(move, NeedsUser) and move.what is Needed.RESUME


async def test_what_cuts_a_leg_between_two_gestures_is_why_it_ended() -> None:
    """The copy was made whole; the session is not begun."""
    this = rig(planned())
    project = await this.born()
    opens = this.sessions.open

    async def cut(*what: Any) -> TakenWork | ErrorMetadata:
        made = await opens(*what)
        this.room._cut[project] = refused(SESSION_STOPPED, "you stopped it")  # noqa: SLF001
        return made

    this.sessions.open = cut  # type: ignore[method-assign]
    await this.room._legs.note(project, CHOSEN)  # noqa: SLF001
    ended = await this.room.leg(project, PROJECT_PLAN, FakeStop())
    assert isinstance(ended, LegEnded) and ended.code == SESSION_STOPPED
    assert this.sessions.legs == []


# The questions of a session ---------------------------------------------------------------------


async def test_a_question_is_there_while_the_session_that_asked_it_is_still_going() -> None:
    this = rig(planned(), asks(COLOUR, TITLE), asked=asyncio.Event())
    await this.agreed()
    questions = await this.questions.open()
    assert [(one.text, one.choices, one.model) for one in questions] == [
        ("Di che colore?", ("rosso", "verde"), "opus"),
        ("E il titolo?", (), "opus"),
    ]
    project = questions[0].project_id
    assert (await this.room.standing(project)).going is not None
    assert len(await this.rows(AuditEventType.QUESTION_ASKED)) == 2


async def test_the_work_waits_for_the_last_answer_and_every_answer_is_told_once() -> None:
    this = rig(planned(), asks(COLOUR, TITLE), asks(COLOUR), done(), judged())
    await this.agreed()
    for one, words in zip(await this.questions.open(), ("verde", "Orari"), strict=True):
        assert len(this.sessions.legs) == 2
        await this.questions.record_answer(
            one.id, answer=words, answered_by=TOMMASO.id, now=this.w.now
        )
        this.room.wake(one.project_id)
        await this.quiet()
    heard = this.sessions.legs[2]
    assert heard.resume == "worker" and "verde" in heard.prompt and "Orari" in heard.prompt
    await this.answer("rosso")
    after = this.sessions.legs[3]
    assert "rosso" in after.prompt and "Orari" not in after.prompt


async def test_an_answer_carried_by_a_leg_that_was_cut_is_told_again() -> None:
    this = rig(planned(), asks(COLOUR), broke(SESSION_BROKE), done(), judged())
    await this.agreed()
    await this.answer("verde")
    assert "verde" in this.sessions.legs[2].prompt and "verde" in this.sessions.legs[3].prompt


async def test_a_question_that_cannot_be_written_is_not_one_and_the_leg_says_so() -> None:
    this = rig(planned(), asks(COLOUR), done(), judged())
    adds = this.questions.add
    fails = [True]

    async def add(one: Any) -> None:
        if fails.pop() if fails else False:
            raise OSError("locked")
        await adds(one)

    this.questions.add = add  # type: ignore[method-assign]
    project = await this.agreed()
    assert of(await this.facts(project), LegEnded)[1].code == QUESTION_NOT_KEPT
    assert this.sessions.unkept == [COLOUR]


async def test_a_question_whose_row_in_the_audit_was_late_has_it_before_the_end() -> None:
    this = rig(planned(), asks(COLOUR))
    project = await this.chosen()
    append, fails = this.w.audit.append, [True]

    async def late(event: AuditEvent) -> None:
        if event.event_type is AuditEventType.QUESTION_ASKED and fails and fails.pop():
            raise OSError("locked")
        await append(event)

    this.w.audit.append = late  # type: ignore[method-assign]
    await this.yes(project)
    kinds = [one.event_type for one in await this.w.audit.read()]
    asked = kinds.index(AuditEventType.QUESTION_ASKED)
    assert AuditEventType.PROJECT_SESSION_ENDED in kinds[asked:]
    assert (await this.open_question()).text == "Di che colore?"


# The check --------------------------------------------------------------------------------------


async def test_a_stage_passes_when_its_tests_and_who_did_not_write_it_say_so() -> None:
    said, closed = await checked(rig(planned(), done(), judged(why="tutto")))
    assert closed and said[0].passed and said[0].judged == "tutto"
    assert [(one.command, one.passed) for one in said[0].tests] == [("npm test", True)]


async def test_a_roadmap_with_no_test_says_so_and_the_other_one_judges_all_the_same() -> None:
    bare = tuple(one.model_copy(update={"tests": None}) for one in PLAN.stages)
    this = rig(planned(PLAN.model_copy(update={"stages": bare})), done(), judged())
    said, closed = await checked(this)
    assert closed and said[0].tests == () and NO_TESTS in said[0].absent
    assert this.sessions.tried == []


NO = TestsRan(command="npm test", passed=False, how="exit 1", said="2 non è 3")
YES = TestsRan(command="npm test", passed=True, how="exit 0")


@pytest.mark.parametrize("tests", [(NO,), ()])
async def test_tests_that_did_not_pass_or_did_not_run_are_a_no_and_nobody_judges(
    tests: tuple[TestsRan, ...],
) -> None:
    this = rig(planned(), done(), done(), done())
    this.sessions.tests = tests
    said, closed = await checked(this)
    assert not closed and [one.passed for one in said] == [False, False]
    assert LegTrade.CHECK not in {one.trade for one in this.sessions.legs}
    if tests:
        assert "2 non è 3" in this.sessions.legs[2].prompt, "the first no goes back with its reason"
    question = await this.open_question()
    assert question.cause is QuestionCause.CHECK_FAILED and question.choices == ()


@pytest.mark.parametrize("verdict", [judged(False, "manca"), judged(True, "sì", (1,))])
async def test_a_no_of_who_judges_or_a_stage_they_find_broken_is_a_no(verdict: Any) -> None:
    said, closed = await checked(rig(planned(), done(), verdict, done(), judged(False, "ancora")))
    assert not closed and [one.passed for one in said] == [False, False]


async def test_who_judges_hears_which_files_of_before_changed_between_new_lines() -> None:
    """The lines are new every time: words that end the material would have to guess them."""
    this = rig(planned(), done(), judged(False), done(), judged())
    this.sessions.seen = WorkSeen(files(PLAN), (), (), ("old.py",))
    await this.agreed()
    marks = []
    for one in this.sessions.legs:
        if one.trade is LegTrade.CHECK:
            (mark,) = set(re.findall(r"^[0-9a-f]{32}$", one.prompt, re.MULTILINE))
            assert "old.py" in one.prompt.split(f"\n{mark}\n")[1]
            marks.append(mark)
    assert len(set(marks)) == 2


def copies(this: Rig, *letters: str) -> None:
    """The commit each writing or taking out gives, one after another."""
    this.sessions.commits = [TakenWork(one * 40) for one in letters]


async def test_nothing_to_change_costs_a_turn_and_not_a_check() -> None:
    """The three trials of 2026-12-26 in one: «niente», a session that says it is done, the same
    commit. No check, no judge: the same question, with the words of the session in it."""
    nothing = FakeLeg(replace(end("second", done=True), text="Non cambio niente."))
    this = rig(planned(), done(), judged(), done("second"), judged(), nothing)
    copies(this, "0", "a", "b")
    project = await this.agreed()
    first = await this.open_question()
    await this.answer("niente")
    assert len(this.sessions.legs) == 6 and "niente" in this.sessions.legs[-1].prompt
    assert len(of(await this.facts(project), StageChecked)) == 2
    again = await this.open_question()
    assert again.id != first.id and again.cause is QuestionCause.LOOK
    assert again.text.endswith("> Non cambio niente.")
    await this.answer(FINE)
    assert of(await this.facts(project), StageClosed)[-1].commit == "b" * 40


async def test_who_judges_hears_what_the_user_asked_to_change_outside_the_lines() -> None:
    this = rig(planned(), done(), judged(), done("second"), judged(), done("second"), judged())
    copies(this, "0", "a", "b", "c")
    project = await this.agreed()
    await this.answer("il bottone più grande")
    before, look = (one for one in this.sessions.legs[-3::2])
    assert "il bottone più grande" not in before.prompt
    (mark,) = set(re.findall(r"^[0-9a-f]{32}$", look.prompt, re.MULTILINE))
    mine, theirs, _ = look.prompt.split(f"\n{mark}\n")
    assert "il bottone più grande" in mine and "il bottone più grande" not in theirs
    assert len(of(await this.facts(project), StageChecked)) == 3


async def test_who_judges_and_says_nothing_has_not_said_yes() -> None:
    this = rig(planned(), done(), broke(SESSION_BROKE, "j"), done("j2"), done("j3"))
    said, closed = await checked(this)
    assert not closed and said == []
    assert (await this.open_question()).cause is QuestionCause.STUCK


async def test_a_no_of_another_roadmap_is_not_told_to_who_judges_this_one() -> None:
    """The second stage had a no; then the user asked for another roadmap, and it has another."""
    no = FakeLeg(end("j", verdict=Verdict(False, "manca la pagina dei dolci")))
    this = rig(planned(), done(), judged(), done("second"), no, asks(COLOUR))
    copies(this, "0", "a", "b", "c", "d")
    project = await this.agreed()
    this.sessions.ends = [planned(session="planner-2"), done("third"), judged()]
    await this.says(project, ChangeAsked(words="basta i dolci", by=TOMMASO.id))
    await this.yes(project)
    judge = this.sessions.legs[-1]
    assert judge.trade is LegTrade.CHECK and "number 2" in judge.prompt
    assert "manca la pagina dei dolci" not in judge.prompt


async def test_who_judges_hears_the_last_no_of_this_stage_and_of_no_other() -> None:
    """Not the first one, not the no of another stage, and not the yes that came after it."""
    legs = [done(), judged(False, "manca il titolo"), done(), judged()]
    legs += [done("second"), judged(False, "manca il pane"), done("second")]
    legs += [judged(False, "mancano i dolci"), done("second"), judged(why="adesso ci sono")]
    this = rig(planned(), *legs, done("second"), judged())
    copies(this, *"0abcdef")
    await this.agreed()
    await this.answer("metti i dolci")  # ELA asked after the second no
    await this.answer("il bottone più grande")
    asked = [one.prompt for one in this.sessions.legs if one.trade is LegTrade.CHECK]
    assert len(asked) == 6 and "the no:\n\nmanca il pane\n" in asked[3]
    assert "manca il titolo" in asked[1] and "this was the no" not in asked[2]
    for prompt in asked[4:]:
        assert "the no:\n\nmancano i dolci\n" in prompt
        assert "manca il" not in prompt and "adesso ci sono" not in prompt


async def test_the_words_of_the_session_that_worked_never_close_a_stage() -> None:
    """The one that works hands over a verdict of its own: it is not its to give."""
    lies = FakeLeg(end(verdict=Verdict(True, "tutto a posto")))
    this = rig(planned(), lies, lies, lies)
    said, closed = await checked(this)
    assert not closed and said == []


async def test_the_tests_of_every_stage_before_run_again_and_each_once() -> None:
    two = PLAN.stages[1].model_copy(update={"tests": "npm run e2e", "pages": ()})
    three = two.model_copy(update={"title": "La fine", "tests": "npm test"})
    plan = PLAN.model_copy(update={"stages": (PLAN.stages[0], two, three)})
    legs = [done(), judged()] * 3
    this = rig(planned(plan), *legs)
    await this.agreed()
    assert this.sessions.tried == [
        ("npm test",),
        ("npm test", "npm run e2e"),
        ("npm test", "npm run e2e"),
    ]
    assert PLAN.stages[0].criterion in this.sessions.legs[-1].prompt


async def test_what_is_not_there_is_never_said_to_have_passed() -> None:
    this = rig(planned(), done(), judged(), done("second"), judged())
    project = await this.agreed()
    _, second = of(await this.facts(project), StageChecked)
    assert second.absent == (NO_TESTS,)


# The pictures -----------------------------------------------------------------------------------


async def test_the_pictures_are_of_the_commit_that_passed_and_where_its_session_said() -> None:
    this = rig(planned(), done(), judged(), shows("second", "/", serves="npm start"), judged())
    copies(this, "0", "a", "b")
    project = await this.agreed()
    assert this.sessions.pictured == [("b" * 40, ("/",), "npm start")]
    facts = await this.facts(project)
    (fact,) = of(facts, StagePictured)
    assert (fact.stage, fact.commit, fact.missing) == (2, "b" * 40, ())
    assert [(one.at, one.size) for one in fact.pictures] == [("/", one) for one in PictureSize]
    assert len(this.sessions.legs) == 5, "no session was asked for them"
    assert [one.pages for one in this.sessions.legs if one.trade is LegTrade.WORK] == [
        (),
        PLAN.stages[1].pages,
    ]
    assert [one.session for one in of(facts, LegBegan)][-1:] == [False], "of ELA alone"
    assert fact.serves == "npm start"
    text = (await this.open_question()).text
    assert "ELA took its pictures" in text and "\n> npm start" in text
    judges = [one.prompt for one in this.sessions.legs if one.trade is LegTrade.CHECK]
    assert ["npm start" in one for one in judges] == [False, True]
    rows = [one.payload for one in await this.w.audit.read()]
    (row,) = [one for one in rows if one.get("fact") == "STAGE_PICTURED"]
    assert (row["pictures"], row["missing"]) == (2, 0)
    assert "npm start" not in str(row)


async def test_a_stage_with_nothing_to_see_has_no_picture() -> None:
    this = rig(planned(), done(), judged())
    await this.agreed()
    assert this.sessions.pictured == []


@pytest.mark.parametrize(
    ("last", "gave", "why"),
    [
        (lambda: done("second"), None, NOWHERE),
        (
            lambda: shows("second", "index.html"),
            refused(SESSION_BROKE, "there is no browser " + "x" * LINE_CHARS),
            "there is no browser",
        ),
        (
            lambda: shows("second", "a", "b"),
            Pictured((), ("a: it is not a file of the work",)),
            "a: it is not",
        ),
    ],
)
async def test_no_picture_is_no_yes_and_no_no_and_the_user_is_asked(
    last: Any, gave: Any, why: str
) -> None:
    this = rig(planned(), done(), judged(), last(), judged())
    this.sessions.pictures = gave
    project = await this.agreed()
    question = await this.open_question()
    assert question.cause is QuestionCause.LOOK and question.choices == (FINE,)
    assert "could not take a picture of it" in question.text and f"\n> {why}" in question.text
    facts = await this.facts(project)
    (fact,) = of(facts, StagePictured)
    assert fact.pictures == () and len(of(facts, StageChecked)) == 2
    assert of(facts, LegEnded)[-1].code is None


@pytest.mark.parametrize("code", [SESSION_STOPPED, SESSION_BROKE])
async def test_the_pictures_the_user_stopped_are_taken_when_it_goes_on(code: str) -> None:
    """Whatever the machine makes of a stop, it is a stop: there is no fact of the pictures, and no
    question, until the user says to go on."""
    this = rig(planned(), done(), judged(), shows("second", "index.html"), judged())
    gate, take = asyncio.Event(), this.sessions.take_pictures

    async def waits(*what: Any) -> Any:
        await gate.wait()
        await take(*what)
        return refused(code, "stopped")

    this.sessions.take_pictures = waits  # type: ignore[method-assign]
    project = await this.agreed()
    stop = asyncio.ensure_future(this.room.take(project, ProjectHalted(by=TOMMASO.id), TOMMASO))
    await this.quiet()
    gate.set()
    await stop
    await this.quiet()
    facts = await this.facts(project)
    assert of(facts, StagePictured) == [] and of(facts, LegEnded)[-1].code == SESSION_STOPPED
    assert await this.questions.open() == () and len(this.sessions.pictured) == 1
    this.sessions.take_pictures = take  # type: ignore[method-assign]
    await this.says(project, ProjectResumed(by=TOMMASO.id))
    assert len(of(await this.facts(project), StagePictured)) == 1
    assert (await this.open_question()).cause is QuestionCause.LOOK


async def test_two_files_that_changed_stop_and_ela_puts_them_back() -> None:
    this = rig(planned(), done(), judged())
    this.sessions.seen = WorkSeen({"ela/OBIETTIVO.md": b"altro"}, (), (), ())
    project = await this.agreed()
    question = await this.open_question()
    assert question.cause is QuestionCause.PLAN_TOUCHED and question.choices == (PUT_THEM_BACK,)
    assert this.sessions.tried == [], "nothing of it was run"
    this.sessions.seen = None
    await this.answer(PUT_THEM_BACK)
    assert this.sessions.written == [files(PLAN)] * 2
    assert of(await this.facts(project), StageClosed)


async def test_what_something_else_starts_stops_before_anything_is_run() -> None:
    this = rig(planned(), done(), judged(), judged())
    this.sessions.seen = WorkSeen(files(PLAN), (".github/x.yml",), ("CLAUDE.md",), ("old.py",))
    project = await this.agreed()
    question = await this.open_question()
    assert question.choices == (FINE,) and ".github/x.yml" in question.text
    assert this.sessions.tried == []
    await this.answer(FINE)
    first, second = of(await this.facts(project), StageChecked)
    assert not first.passed and second.passed
    assert (second.touched, second.shown) == (("old.py",), ("CLAUDE.md",))


async def test_names_that_come_after_the_yes_are_not_under_it() -> None:
    this = rig(planned(), done(), judged(), judged())
    this.sessions.seen = WorkSeen(files(PLAN), (".envrc",), (), ())
    project = await this.agreed()
    this.sessions.seen = WorkSeen(files(PLAN), (".envrc", ".mcp.json"), (), ())
    await this.answer(FINE)
    assert [one.passed for one in of(await this.facts(project), StageChecked)] == [False, False]
    assert ".mcp.json" in (await this.open_question()).text


async def test_work_ela_cannot_look_at_whole_is_a_no_with_its_reason() -> None:
    this = rig(planned(), done(), done())
    this.sessions.seen = refused(WORK_REFUSED, "un oggetto rotto")  # type: ignore[assignment]
    project = await this.agreed()
    said = of(await this.facts(project), StageChecked)
    assert [one.why for one in said] == ["un oggetto rotto"] * 2
    assert this.sessions.tried == []


async def test_a_change_ela_cannot_show_whole_is_a_no_with_its_reason() -> None:
    """The session that did it can put it right: the same check again could only end the same."""
    this = rig(planned(), done(), done())
    this.sessions.changes = refused(WORK_REFUSED, "troppo da mostrare")  # type: ignore[assignment]
    project = await this.agreed()
    said = of(await this.facts(project), StageChecked)
    assert [one.why for one in said] == ["troppo da mostrare"] * 2
    assert "troppo da mostrare" in this.sessions.legs[2].prompt


async def test_a_look_that_could_not_be_done_is_no_no() -> None:
    this = rig(planned(), done(), judged())
    this.sessions.seen = refused(SESSION_BROKE)  # type: ignore[assignment]
    project = await this.agreed()
    assert of(await this.facts(project), StageChecked) == []
    assert (await this.open_question()).cause is QuestionCause.STUCK
