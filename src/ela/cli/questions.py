"""``ela question``: what the sessions that work on a project ask, or ELA about their work, and your
answers (M14.7, ADR 0083 §9).

The question is the session's words, and ELA's own words stand around them: who asks, and that a
password is never what is being asked for here. One of ELA's may carry words of a session too. Any
answer in your own words is as good as one of the choices. An answer is given once.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Any, Final

import typer

from ela.cli import client
from ela.cli.errors import REFUSED, fail, handled
from ela.cli.output import Json, emit, fields
from ela.cli.policies import SHORT, Ambiguous, resolved
from ela.domain import visible

__all__ = ["app"]

app = typer.Typer(no_args_is_help=True, help="What a session on a project asks you (ADR 0083).")

FRAME: Final = "the session that works on this project asks. ELA never asks for a password here"
OF_ELA: Final = "ELA asks, about the work on this project. It never asks for a password here"
NOTHING: Final = "no question is waiting"
GIVEN: Final = "the work goes on when every question of its session has an answer"


def _block(question: Mapping[str, Any]) -> str:
    """One question. Every line of the session's has a bar before it, every choice is one line, and
    nothing in either moves the terminal: what a session writes cannot look like what ELA says."""
    asked = fields(
        [
            ("question", str(question["id"])[:SHORT]),
            ("project", question["project_id"]),
            ("asked", question["created_at"]),
        ]
    )
    text = "\n".join(f"  | {line}" for line in visible(question["text"], lines=True).split("\n"))
    choices = "".join(
        f"\n  - {visible(' '.join(one.split()), lines=False)}" for one in question["choices"]
    )
    return f"{asked}\n{OF_ELA if question['by_ela'] else FRAME}:\n\n{text}{choices}"


@app.command("list")
@handled
def questions(as_json: Json = False) -> None:
    """The questions that wait for you, oldest first. None of them expires."""
    with client.connect() as api:
        payload = api.get("/questions")
    emit(payload, as_json, "\n\n".join(_block(one) for one in payload) or NOTHING)


@app.command("answer")
@handled
def answer(
    question: Annotated[
        str, typer.Argument(help="The question's id, or its first eight characters.")
    ],
    words: Annotated[str, typer.Argument(help="One of its choices, or your own words.")],
    as_json: Json = False,
) -> None:
    """Answer a question, once and for ever."""
    with client.connect() as api:
        try:
            found = resolved(question, api.get("/questions"))
        except Ambiguous:
            fail(REFUSED, f"{question} names more than one question: give the whole id")
        if found is None:
            fail(REFUSED, f"no question {question} is waiting for an answer")
        payload = api.post(f"/questions/{found}/answer", {"answer": words})
    emit(payload, as_json, f"answered question {found[:SHORT]}: {GIVEN}")
