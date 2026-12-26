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
ONLY_YES: Final = ". Number 1 is the yes, and nothing else is: any other answer is work to do again"
"""Under what ELA asks: a yes that is not one costs the user a session and the same question."""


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
        f"\n  {number}. {visible(' '.join(one.split()), lines=False)}"
        for number, one in enumerate(question["choices"], 1)
    )
    return f"{asked}\n{OF_ELA if question['by_ela'] else FRAME}:\n\n{text}{choices}{_how(question)}"


def _how(question: Mapping[str, Any]) -> str:
    """How it is answered, under a question that has choices."""
    if not question["choices"]:
        return ""
    line = f"by its number, `ela question answer {str(question['id'])[:SHORT]} 1`, or in your words"
    return f"\n\n{line}{ONLY_YES if question['by_ela'] else ''}"


@app.command("list")
@handled
def questions(as_json: Json = False) -> None:
    """The questions that wait for you, oldest first. None of them expires."""
    with client.connect() as api:
        payload = api.get("/questions")
    lost = [
        f"project {one['project_id']}: whether it asks something is not known\n"
        f"  | {visible(one['why'], lines=False)}"
        for one in payload["unreadable"]
    ]
    waiting = [_block(one) for one in payload["questions"]] or [NOTHING]
    emit(payload, as_json, "\n\n".join([*waiting, *lost]))


@app.command("answer")
@handled
def answer(
    question: Annotated[
        str, typer.Argument(help="The question's id, or its first eight characters.")
    ],
    words: Annotated[
        str, typer.Argument(help="The number of one of its choices, or your own words.")
    ],
    as_json: Json = False,
) -> None:
    """Answer a question, once and for ever, and read what ELA took the answer for."""
    with client.connect() as api:
        try:
            found = resolved(question, api.get("/questions")["questions"])
        except Ambiguous:
            fail(REFUSED, f"{question} names more than one question: give the whole id")
        if found is None:
            fail(REFUSED, f"no question {question} is waiting for an answer")
        payload = api.post(f"/questions/{found}/answer", {"answer": words})
    given = "\n".join(f"  | {one}" for one in visible(payload["answer"], lines=True).split("\n"))
    then = "" if payload["by_ela"] else f"\n{GIVEN}"
    said = f"question {found[:SHORT]} was answered:\n{given}\ntaken as {payload['what']}{then}"
    emit(payload, as_json, said)
