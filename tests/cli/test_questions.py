"""``ela question`` (M14.7, ADR 0083 §9): what a session asks, in ELA's own frame, and one answer —
against the real API."""

from __future__ import annotations

import json
from uuid import UUID

from ela.cli.questions import FRAME, GIVEN, NOTHING

from ela.cli.errors import REFUSED
from ela.composition import Ela
from ela.domain import Question, QuestionId
from tests.cli.support import Cli
from tests.contracts.test_question_store import OPEN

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
