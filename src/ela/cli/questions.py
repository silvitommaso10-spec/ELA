"""``ela question``: what the sessions that work on a project ask, or ELA about their work, and your
answers (M14.7, ADR 0083 §9).

The question is the session's words, and ELA's own words stand around them: who asks, and that a
password is never what is being asked for here. One of ELA's may carry words of a session too. Any
answer in your own words is as good as one of the choices. An answer is given once: so in a
terminal, words to a question that has a yes are asked about before they go (decision 126 of M14.7).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Any, Final

import typer

from ela.cli import client
from ela.cli.errors import REFUSED, fail, handled
from ela.cli.output import Json, emit, fields
from ela.cli.policies import SHORT, YES, Ambiguous, in_a_terminal, resolved
from ela.domain import visible

__all__ = ["app"]

app = typer.Typer(no_args_is_help=True, help="What a session on a project asks you (ADR 0083).")

FRAME: Final = "the session that works on this project asks. ELA never asks for a password here"
OF_ELA: Final = (
    "ELA asks, about the work on this project. A line with > is not its own: it comes from the "
    "project, or from a session. ELA never asks for a password here"
)
NOTHING: Final = "no question is waiting"
GIVEN: Final = "the work goes on when every question of its session has an answer"
ONLY_YES: Final = ". Number 1 is the yes, and nothing else is: any other answer is work to do again"
"""Under what ELA asks: a yes that is not one costs the user a session and the same question."""
TWO_WAYS: Final = ". What is not one of the two goes to the session, as a change to make"
"""Under a question where ELA offers two ways on, and neither is a yes."""
NOT_THE_YES: Final = (
    "these words are not the yes: they go to a session as something to do, and a question has one "
    "answer. The yes is `ela question answer {} 1`"
)
NOT_SENT: Final = "nothing was sent, and the question still waits"
NOT_CALLED: Final = "no ring for this has reached you yet: ELA comes back to it at {}"
"""Beside a question the user was not called for yet: when ELA looks at it again."""


def _block(question: Mapping[str, Any], hours: Mapping[str, str]) -> str:
    """One question. Every line of the session's has a bar before it, every choice is one line, and
    nothing in either moves the terminal: what a session writes cannot look like what ELA says."""
    rows = [
        ("question", str(question["id"])[:SHORT]),
        ("project", question["project_id"]),
        ("asked", question["created_at"]),
    ]
    if question["project_id"] in hours:
        rows.append(("bell", NOT_CALLED.format(hours[question["project_id"]])))
    asked = fields(rows)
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
    if question["has_a_yes"]:
        return f"\n\n{line}{ONLY_YES}"
    return f"\n\n{line}{TWO_WAYS if question['by_ela'] else ''}"


def _said(question: Mapping[str, Any], words: str) -> dict[str, str]:
    """What goes to ELA. Where the question has a yes and somebody is there, the two gestures are
    told apart here: the yes goes as one, and words are asked about first and go as words, so that
    ELA takes neither for the other."""
    if not question["has_a_yes"] or not in_a_terminal():
        return {"answer": words}
    bare = words.strip()
    if bare.rstrip(".)") == "1" or bare.strip(".").casefold() == question["choices"][0].casefold():
        return {"gesture": "yes"}
    typer.echo(NOT_THE_YES.format(str(question["id"])[:SHORT]))
    sure = typer.prompt("Send them? (s/N)", default="", show_default=False)
    if sure.strip().casefold() not in YES:
        typer.echo(NOT_SENT)
        raise typer.Exit(REFUSED)
    return {"answer": words, "gesture": "words"}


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
    waiting = [_block(one, payload["hours"]) for one in payload["questions"]] or [NOTHING]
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
        there = api.get("/questions")["questions"]
        try:
            found = resolved(question, there)
        except Ambiguous:
            fail(REFUSED, f"{question} names more than one question: give the whole id")
        if found is None:
            fail(REFUSED, f"no question {question} is waiting for an answer")
        (asked,) = [one for one in there if one["id"] == found]
        payload = api.post(f"/questions/{found}/answer", _said(asked, words))
    given = "\n".join(f"  | {one}" for one in visible(payload["answer"], lines=True).split("\n"))
    then = "" if payload["by_ela"] else f"\n{GIVEN}"
    said = f"question {found[:SHORT]} was answered:\n{given}\ntaken as {payload['what']}{then}"
    emit(payload, as_json, said)
