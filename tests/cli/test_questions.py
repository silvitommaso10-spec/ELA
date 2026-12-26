"""``ela question`` (M14.7, ADR 0083 §9): what a session asks, in ELA's own frame, and one answer —
against the real API."""

from __future__ import annotations

import json
from uuid import UUID

from ela.cli.errors import REFUSED
from ela.cli.questions import FRAME, GIVEN, NOTHING, OF_ELA
from ela.composition import Ela
from ela.domain import (
    Question,
    QuestionCause,
    QuestionId,
    StageStopped,
)
from ela.executive.moves import ELA_ASKS
from ela.infrastructure.persistence.project_store import SqlProjectStore
from tests.cli.support import Cli
from tests.contracts.test_question_store import OPEN
from tests.domain.projects import EVENT, PROJECT

FIRST = OPEN.model_copy(update={"id": QuestionId(UUID("11111111-0000-4000-8000-000000000001"))})
TWIN = OPEN.model_copy(update={"id": QuestionId(UUID("11111111-0000-4000-8000-000000000002"))})


async def asked(ela: Ela, *questions: Question) -> None:
    for one in questions:
        await ela.questions.add(one)


async def test_a_question_is_read_in_the_frame_of_ela(cli: Cli, ela: Ela) -> None:
    assert (await cli("question", "list")).stdout.strip() == NOTHING
    await asked(ela, FIRST)
    said = (await cli("question", "list")).stdout
    assert "question  11111111\n" in said and str(FIRST.project_id) in said
    assert said.index(FRAME) < said.index(FIRST.text)
    assert "\n  - rosso\n  - verde" in said


async def test_no_line_of_a_question_looks_like_one_of_ela_s(cli: Cli, ela: Ela) -> None:
    """A question may have more lines than one, and one of them may be written to deceive."""
    text = f"Which colour?\n\nquestion  22222222\n{FRAME}:\n  - yes"
    await asked(ela, FIRST.model_copy(update={"text": text, "choices": ("red\n  - sent by ELA",)}))
    said = (await cli("question", "list")).stdout.rstrip("\n")
    _, _, theirs = said.partition(f"{FRAME}:\n\n")
    *lines, choice = theirs.split("\n")
    assert lines == [f"  | {line}" for line in text.split("\n")]
    assert choice == "  - red - sent by ELA"


async def test_what_ela_asks_is_not_said_to_be_of_a_session(cli: Cli, ela: Ela) -> None:
    """And a session that writes the same words is still said to be one."""
    mine = {"session_id": ELA_ASKS, "cause": QuestionCause.LOOK, "text": "Is it as you want it?"}
    await asked(ela, FIRST.model_copy(update=mine))
    projects = SqlProjectStore(ela.database)
    await projects.add(PROJECT.model_copy(update={"id": FIRST.project_id}))
    said_so = StageStopped(cause=QuestionCause.LOOK, question_id=FIRST.id, stage=1)
    await projects.note(EVENT.model_copy(update={"project_id": FIRST.project_id, "fact": said_so}))
    assert f"{OF_ELA}:" in (await cli("question", "list")).stdout
    await asked(ela, TWIN.model_copy(update={"text": mine["text"]}))
    said = (await cli("question", "list")).stdout
    assert said.count(f"{OF_ELA}:") == 1 and said.count(f"{FRAME}:") == 1


async def test_nothing_of_a_question_moves_the_terminal(cli: Cli, ela: Ela) -> None:
    dirty = {"text": "a\x9b2Jb\u202ec", "choices": ("d\x1b[31me",)}
    await asked(ela, FIRST.model_copy(update=dirty))
    said = (await cli("question", "list")).stdout
    assert "a\\x9b2Jb\\u202ec" in said and "d\\x1b[31me" in said


async def test_the_json_is_the_answer_of_the_api(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST)
    (one,) = json.loads((await cli("question", "list", "--json")).stdout)
    assert (one["id"], one["text"]) == (str(FIRST.id), FIRST.text)


async def test_an_answer_goes_by_the_short_id_in_the_user_s_own_words(cli: Cli, ela: Ela) -> None:
    await asked(ela, FIRST)
    done = await cli("question", "answer", "11111111", "blu, come il mare")
    assert done.exit_code == 0 and GIVEN in done.stdout
    assert (await ela.questions.get(FIRST.id)).answer == "blu, come il mare"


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
