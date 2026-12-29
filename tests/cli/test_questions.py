"""``ela question`` (M14.7, ADR 0083 §9): what a session asks, in ELA's own frame, and one answer —
against the real API."""

from __future__ import annotations

import contextlib
import json
from uuid import UUID

import pytest
from sqlalchemy import text

from ela.cli import questions as command
from ela.cli.errors import REFUSED
from ela.cli.questions import FRAME, GIVEN, NOTHING, OF_ELA, ONLY_YES
from ela.composition import Ela
from ela.domain import (
    ProjectId,
    Question,
    QuestionCause,
    QuestionId,
    StageStopped,
)
from ela.executive.moves import ELA_ASKS, FINE
from ela.infrastructure.persistence.project_store import SqlProjectStore
from ela.ports import AlreadyExistsError
from tests.cli.support import Cli
from tests.contracts.test_question_store import OPEN
from tests.domain.projects import EVENT, PROJECT

FIRST = OPEN.model_copy(update={"id": QuestionId(UUID("11111111-0000-4000-8000-000000000001"))})
TWIN = OPEN.model_copy(update={"id": QuestionId(UUID("11111111-0000-4000-8000-000000000002"))})


async def asked(ela: Ela, *questions: Question) -> None:
    """These questions, of a project that is there."""
    for one in questions:
        with contextlib.suppress(AlreadyExistsError):
            await SqlProjectStore(ela.database).add(
                PROJECT.model_copy(update={"id": one.project_id})
            )
        await ela.questions.add(one)


async def test_a_question_is_read_in_the_frame_of_ela(cli: Cli, ela: Ela) -> None:
    assert (await cli("question", "list")).stdout.strip() == NOTHING
    await asked(ela, FIRST)
    said = (await cli("question", "list")).stdout
    assert "question  11111111\n" in said and str(FIRST.project_id) in said
    assert said.index(FRAME) < said.index(FIRST.text)
    assert "\n  1. rosso\n  2. verde" in said
    assert "ela question answer 11111111 1" in said and "is a yes" not in said


async def test_a_question_with_no_choices_offers_no_number(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST.model_copy(update={"choices": ()}))
    said = (await cli("question", "list")).stdout
    assert FIRST.text in said and "question answer" not in said and "by its number" not in said


async def test_no_line_of_a_question_looks_like_one_of_ela_s(cli: Cli, ela: Ela) -> None:
    """A question may have more lines than one, and one of them may be written to deceive."""
    text = f"Which colour?\n\nquestion  22222222\n{FRAME}:\n  - yes"
    await asked(ela, FIRST.model_copy(update={"text": text, "choices": ("red\n  - sent by ELA",)}))
    said = (await cli("question", "list")).stdout.rstrip("\n")
    _, _, theirs = said.partition(f"{FRAME}:\n\n")
    lines = theirs.split("\n")
    theirs_are = len(text.split("\n"))
    assert lines[:theirs_are] == [f"  | {line}" for line in text.split("\n")]
    one, nothing, how = lines[theirs_are:]
    assert (one, nothing) == ("  1. red - sent by ELA", "") and "ela question answer" in how


async def ela_asks(ela: Ela) -> None:
    """ELA stopped at stage 1, which is there to be looked at."""
    mine = {"session_id": ELA_ASKS, "cause": QuestionCause.LOOK, "text": "Is it as you want it?"}
    await asked(ela, FIRST.model_copy(update={**mine, "choices": (FINE,)}))
    said_so = StageStopped(cause=QuestionCause.LOOK, question_id=FIRST.id, stage=1)
    fact = EVENT.model_copy(update={"project_id": FIRST.project_id, "fact": said_so})
    await SqlProjectStore(ela.database).note(fact)


async def test_what_ela_asks_is_not_said_to_be_of_a_session(cli: Cli, ela: Ela) -> None:
    """And a session that writes the same words is still said to be one."""
    await ela_asks(ela)
    said = (await cli("question", "list")).stdout
    assert f"{OF_ELA}:" in said and ONLY_YES in said
    await asked(ela, TWIN.model_copy(update={"text": "Is it as you want it?"}))
    said = (await cli("question", "list")).stdout
    assert said.count(f"{OF_ELA}:") == 1 and said.count(f"{FRAME}:") == 1


async def test_nothing_of_a_question_moves_the_terminal(cli: Cli, ela: Ela) -> None:
    dirty = {"text": "a\x9b2Jb\u202ec", "choices": ("d\x1b[31me",)}
    await asked(ela, FIRST.model_copy(update=dirty))
    said = (await cli("question", "list")).stdout
    assert "a\\x9b2Jb\\u202ec" in said and "d\\x1b[31me" in said


async def test_the_json_is_the_answer_of_the_api(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST)
    (one,) = json.loads((await cli("question", "list", "--json")).stdout)["questions"]
    assert (one["id"], one["text"]) == (str(FIRST.id), FIRST.text)


async def test_an_answer_goes_by_the_short_id_in_the_user_s_own_words(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST)
    done = await cli("question", "answer", "11111111", "blu, come il mare")
    assert done.exit_code == 0 and GIVEN in done.stdout
    assert (await ela.questions.get(FIRST.id)).answer == "blu, come il mare"


async def test_the_number_is_enough_and_the_choice_it_was_is_said(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST)
    none = await cli("question", "answer", "11111111", "3")
    assert none.exit_code == REFUSED and "nothing was answered" in none.stderr
    done = await cli("question", "answer", "11111111", "2")
    assert done.exit_code == 0 and "number 2" in done.stdout and "  | verde" in done.stdout
    assert (await ela.questions.get(FIRST.id)).answer == "verde"


@pytest.mark.parametrize(("given", "says"), [("1", "your yes to stage 1"), ("ok", "not as a yes")])
async def test_the_command_says_what_ela_took_the_answer_for(
    cli: Cli, ela: Ela, given: str, says: str
) -> None:
    await ela_asks(ela)
    done = await cli("question", "answer", "11111111", given)
    assert done.exit_code == 0 and says in done.stdout


@pytest.mark.parametrize(
    ("typed", "goes"), [("n\n", False), ("\n", False), ("s\n", True), ("sì\n", True)]
)
async def test_in_a_terminal_words_to_ela_are_asked_about_before_they_go(
    cli: Cli, ela: Ela, monkeypatch: pytest.MonkeyPatch, typed: str, goes: bool
) -> None:
    """There is one answer, and «va bene» is not the yes: it starts a session (decision 126)."""
    await ela_asks(ela)
    monkeypatch.setattr(command, "in_a_terminal", lambda: True)
    said = await cli("question", "answer", "11111111", "va bene", input=typed)
    assert "not the yes" in said.stdout and "answer 11111111 1" in said.stdout
    kept = (await ela.questions.get(FIRST.id)).answer
    if goes:
        assert said.exit_code == 0 and kept == "va bene"
    else:
        assert said.exit_code == REFUSED and kept is None and "nothing was sent" in said.stdout


async def test_the_yes_and_an_answer_to_a_session_are_not_asked_about(
    cli: Cli, ela: Ela, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(command, "in_a_terminal", lambda: True)
    await asked(ela, TWIN)
    theirs = await cli("question", "answer", str(TWIN.id), "blu", input="")
    assert theirs.exit_code == 0 and "(s/N)" not in theirs.stdout
    await ela_asks(ela)
    yes = await cli("question", "answer", str(FIRST.id), "1.", input="")
    assert yes.exit_code == 0 and "(s/N)" not in yes.stdout and "your yes to stage 1" in yes.stdout
    assert (await ela.questions.get(FIRST.id)).answer == FINE


async def test_a_project_that_cannot_be_read_is_named_under_the_questions(
    cli: Cli, ela: Ela
) -> None:
    lost = ProjectId(UUID("22222222-0000-4000-8000-000000000001"))
    await asked(ela, FIRST, TWIN.model_copy(update={"project_id": lost}))
    fact = EVENT.model_copy(update={"project_id": lost})
    await SqlProjectStore(ela.database).note(fact)
    async with ela.database.begin() as raw:
        await raw.execute(text('UPDATE project_events SET fact = \'{"kind": "BELL_RANG"}\''))
    said = (await cli("question", "list")).stdout
    assert FIRST.text in said and "project 22222222" in said and "  | " in said
    assert "BELL_RANG" in said[said.index("project 22222222") :]
    listed = (await cli("project", "list")).stdout
    assert "project.unreadable" in listed and "BELL_RANG" in listed
    assert "0 done of 0" not in listed.split("22222222")[1], "ELA does not know how many"
    shown = await cli("project", "show", "22222222")
    assert shown.exit_code == REFUSED and "BELL_RANG" in shown.stderr


async def test_an_id_that_names_two_or_none_answers_nothing(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST, TWIN)
    two = await cli("question", "answer", "11111111", "verde")
    none = await cli("question", "answer", "22222222", "verde")
    assert (two.exit_code, none.exit_code) == (REFUSED, REFUSED)
    assert "more than one" in two.stderr and "no question 22222222" in none.stderr
    assert len(await ela.questions.open()) == 2
    whole = await cli("question", "answer", str(TWIN.id), "verde")
    assert whole.exit_code == 0
    assert [one.id for one in await ela.questions.open()] == [FIRST.id]


async def test_a_question_with_its_answer_is_not_waiting_any_more(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST)
    await cli("question", "answer", str(FIRST.id), "verde")
    again = await cli("question", "answer", str(FIRST.id), "rosso")
    assert again.exit_code == REFUSED
    assert (await ela.questions.get(FIRST.id)).answer == "verde"
