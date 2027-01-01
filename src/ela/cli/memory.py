"""``ela memory``: what ELA remembers of you, from the terminal (M15.4, ADR 0087 §8).

A client like every other command: it never opens the folder of the memory, which has one writer
(rule 28). What you search and what you correct travel in the body of a request, never in an
address. ``open`` is for the machine ELA runs on, and ELA says so by the socket.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Annotated, Any, Final
from urllib.parse import quote

import typer

from ela.cli import client
from ela.cli.errors import CONFIGURATION, REFUSED, fail, handled
from ela.cli.output import Json, emit, fields, table
from ela.cli.policies import YES, in_a_terminal
from ela.domain import visible

__all__ = ["app"]

app = typer.Typer(no_args_is_help=True, help="What ELA remembers of you, in files of yours.")

Identifier = Annotated[str, typer.Argument(help="the id of a memory, as the lists show it")]
Confirm = Annotated[bool, typer.Option("--confirm", help="Say yes without being asked again.")]

ONE_PLACE: Final = (
    "It is in one place, that folder on the machine ELA runs on: if its disk breaks, it is lost."
)
FOR_NOW: Final = (
    "For now ELA keeps what you write in its memory and finds it for you, and that is all. It does "
    "not look at it yet when it answers, when it makes a plan or when it works: not even at the "
    "rules on how it should behave."
)
"""What the pages say in Italian (:data:`ela.api.memory_words.FOR_NOW`), and held by the same
test."""
WHOSE_CHANGE: Final = (
    "If your editor says that the file has been changed by another application, it is ELA, which "
    'added its lines: "Save Anyway" («Salva comunque») keeps what you wrote.'
)
NOT_YET: Final = "ELA has no memory yet: `ela memory open`, on the machine it runs on, begins one."
KEPT: Final = "nothing was forgotten: run it again with --confirm, or in a terminal, to say yes"
BOTH: Final = "--forget and --put-back are two answers: give one"
OUT_OF_REACH: Final = (
    "What it does not reach: what already left ELA, the copies of the folder somebody made, and "
    "the same thing written again."
)
ANEW: Final = (
    "If the folder was only moved, put it back where it was: ELA opens it again. A new memory "
    "knows nothing of the old one, and if that folder comes back later ELA does not open it."
)
UNTOUCHED: Final = "nothing was begun: run it again with --confirm, or in a terminal, to say yes"
NOTHING_MISSING: Final = "nothing is missing"
NO_WORDS: Final = "a memory ELA has not the words of any more"
STILL: Final = "still not in the files"
LEARNING: Final = (
    ("said, and still to learn from", "waiting"),
    ("said, and not learned", "lost"),
    ("said, and thrown away by a forget", "thrown"),
    ("not written, with the form of a secret", "kept_out"),
)
"""Said only where there is some."""
READS_ONLY: Final = "ELA reads and searches, and does not write now"


def _in_line(text: str) -> str:
    """Words that are not ELA's, on one line and with nothing a reader cannot see."""
    return visible(text, lines=False)


def _at(*parts: str) -> str:
    return "/".join(("/memory", *(quote(one, safe="") for one in parts)))


def _named(files: Sequence[str]) -> str:
    """What «forget» leaves, before it is done."""
    there = ", ".join(map(_in_line, files))
    return (
        f"a word of it is in the name of a file or of its topic, you gave it, and it stays: {there}"
    )


def _rows(items: Sequence[Mapping[str, Any]]) -> str:
    return table(
        ("id", "memory", "from", "day", "sure", "file"),
        [
            (
                one["id"],
                _in_line(one["phrase"]),
                _in_line(one["source"]),
                one["day"],
                one["sure"],
                _in_line(one["topic"]["file"]),
            )
            for one in items
        ],
    )


def _found(payload: Mapping[str, Any]) -> str:
    """The rows, and how many more have the words."""
    more = [
        f"{payload[key]} more {where}"
        for key, where in (("more", "in use"), ("more_archived", "in the archive"))
        if payload[key]
    ]
    rows = _rows(payload["items"])
    return f"{rows}\n\nnot shown: {', '.join(more)}" if more else rows


# What there is ----------------------------------------------------------------------------------


def _overview(payload: Mapping[str, Any]) -> str:
    """What there is; and, whatever there is, what ELA does not do with it yet."""
    return f"{_what_there_is(payload)}\n\n{FOR_NOW}"


def _what_there_is(payload: Mapping[str, Any]) -> str:
    if payload["standing"] == "NOT_YET":
        return NOT_YET
    if payload["why"] is not None and payload["standing"] != "OPEN":
        return f"{payload['standing']}: {payload['why']}"
    said = [] if payload["why"] is None else [f"{READS_ONLY}: {payload['why']}"]
    said += [
        table(
            ("id", "topic", "memories", "file"),
            [
                (one["id"], _in_line(one["name"]), one["total"], _in_line(one["file"]))
                for one in payload["topics"]
            ],
        ),
        fields(
            [
                ("memories", payload["total"]),
                ("new in seven days", payload["fresh"]),
                ("from the files", payload["by_file"]),
                ("missing", len(payload["absent"])),
                *((what, payload[key]) for what, key in LEARNING if payload[key]),
            ]
        ),
        ONE_PLACE,
    ]
    unused = [
        f"  {_in_line(one['file'])}:{one['line']}: {one['why']}"
        for one in (*payload["strange"], *payload["stopped"])
    ]
    unused += [
        f"  {_in_line(one['file'])}: the block of a memory, in a file ELA does not read"
        for one in payload["elsewhere"]
    ]
    if unused:
        said.append("\n".join(["in the files, and not used:", *unused]))
    return "\n\n".join(said)


@app.command("list")
@handled
def list_(
    topic: Annotated[str | None, typer.Argument(help="the id of one topic, to see inside")] = None,
    as_json: Json = False,
) -> None:
    """The topics and how much is in each, or what is in one."""
    with client.connect() as api:
        payload = api.get(_at() if topic is None else _at("topics", topic))
    emit(payload, as_json, _overview(payload) if topic is None else _rows(payload["items"]))


@app.command("search")
@handled
def search(
    words: Annotated[str, typer.Argument(help="one word of it, or more")],
    archive: Annotated[bool, typer.Option("--archive", help="in the archive too")] = False,
    as_json: Json = False,
) -> None:
    """What has one of the words."""
    with client.connect() as api:
        payload = api.post(_at("search"), {"words": words, "archive": archive})
    emit(payload, as_json, _found(payload))


def _one(payload: Mapping[str, Any]) -> str:
    rows = [
        ("id", payload["id"]),
        ("from", _in_line(payload["source"])),
        ("your words", None if payload["quote"] is None else _in_line(payload["quote"])),
        ("day", payload["day"]),
        ("lasts", payload["lasts"]),
        ("sure", payload["sure"]),
        ("delicate", payload["delicate"]),
        ("file", _in_line(payload["topic"]["file"])),
        ("written in the file", payload["by_file"]),
    ]
    said = [_in_line(payload["phrase"]), fields(rows)]
    if payload["others"]["items"]:
        said.append("\n".join(["others with the same words:", _found(payload["others"])]))
    return "\n\n".join(said)


@app.command("show")
@handled
def show(memory: Identifier, as_json: Json = False) -> None:
    """One memory: what, why, when, how sure; and the others with its words."""
    with client.connect() as api:
        payload = api.get(_at("items", memory))
    emit(payload, as_json, _one(payload))


# The gestures -----------------------------------------------------------------------------------


def _said_yes(question: str, confirm: bool, otherwise: str = KEPT) -> None:
    """Go on only with a yes: whoever wrote a script is told that nothing was done."""
    if confirm:
        return
    if not in_a_terminal():
        fail(REFUSED, otherwise)
    if typer.prompt(question, default="", show_default=False).strip().casefold() not in YES:
        fail(REFUSED, otherwise)


def _seen(api: client.ElaClient, memory: str) -> str:
    """What ELA wants back with a correction: nothing, for one it had not the words of."""
    overview = api.get(_at())
    if any(one["id"] == memory for one in overview["strange"]):
        return ""
    seen: str = api.get(_at("items", memory))["seen"]
    return seen


@app.command("correct")
@handled
def correct(
    memory: Identifier,
    phrase: Annotated[str, typer.Argument(help="the whole phrase, as it should be")],
) -> None:
    """Say it again as it should be: what you write takes the place of what there is."""
    with client.connect() as api:
        body = {"phrase": phrase, "seen": _seen(api, memory)}
        payload = api.post(_at("items", memory, "correct"), body)
    typer.echo(f"{payload['id']} now says: {_in_line(payload['phrase'])}")


def _left(done: Mapping[str, Any]) -> str:
    said = "forgotten"
    if done["left_in"]:
        there = "\n".join(f"  {_in_line(one)}" for one in done["left_in"])
        said += (
            ". The same block is still in files ELA does not read, or cannot touch now:\n" + there
        )
    if done["thrown"]:
        said += (
            f"\nELA had still to learn from {done['thrown']} of the things you said, and threw "
            "them away: they might have said the same"
        )
    return said


@app.command("forget")
@handled
def forget(memory: Identifier, confirm: Confirm = False) -> None:
    """Forget it: the words leave the files, the archive and ELA. It shows it first."""
    with client.connect() as api:
        payload = api.get(_at("items", memory))
        typer.echo(f"{_one(payload)}\n\n{OUT_OF_REACH}")
        if payload["named"]:
            typer.echo(_named(payload["named"]))
        _said_yes("Forget it? (s/N)", confirm)
        done = api.post(_at("items", memory, "forget"), {"seen": payload["seen"]})
    typer.echo(_left(done))


@app.command("open")
@handled
def open_() -> None:
    """Show the folder of the memory; the first time, make it. On the machine ELA runs on."""
    with client.connect() as api:
        payload = api.post(_at("open"))
    typer.echo(f"the memory is in {payload['folder']}\n{ONE_PLACE}\n{FOR_NOW}\n{WHOSE_CHANGE}")


@app.command("anew")
@handled
def anew(confirm: Confirm = False) -> None:
    """A new memory, empty, in the place of one whose folder is not there any more."""
    typer.echo(ANEW)
    _said_yes("Begin a new one? (s/N)", confirm, UNTOUCHED)
    with client.connect() as api:
        payload = api.post(_at("anew"))
    typer.echo(f"a new memory is in {payload['folder']}\n{ONE_PLACE}\n{FOR_NOW}")


def _missing(absent: Sequence[Mapping[str, Any]]) -> str:
    if not absent:
        return NOTHING_MISSING
    said = [
        table(
            ("id", "memory", "forgotten at"),
            [
                (
                    one["id"],
                    NO_WORDS if one["phrase"] is None else _in_line(one["phrase"]),
                    "not before you say so" if one["asks"] else one["forgets_at"],
                )
                for one in absent
            ],
        )
    ]
    said += [f"{one['id']}: {_named(one['named'])}" for one in absent if one["named"]]
    return "\n\n".join(said)


@app.command("missing")
@handled
def missing(
    forget: Annotated[bool, typer.Option("--forget", help="yes, forget them all")] = False,
    put_back: Annotated[bool, typer.Option("--put-back", help="no, back in the files")] = False,
    confirm: Confirm = False,
    as_json: Json = False,
) -> None:
    """What is not in the files any more: taken away on purpose, or by mistake."""
    if forget and put_back:
        fail(CONFIGURATION, BOTH)
    with client.connect() as api:
        absent = api.get(_at())["absent"]
        emit(absent, as_json, _missing(absent))
        if not absent or not (forget or put_back):
            return
        shown = [one["id"] for one in absent]
        if forget:
            _said_yes("Forget them all? (s/N)", confirm)
            typer.echo(_left(api.post(_at("absent"), {"do": "forget", "ids": shown})))
            return
        api.post(_at("absent"), {"do": "put back", "ids": shown})
        still = [one["id"] for one in api.get(_at())["absent"] if one["id"] in shown]
    typer.echo(f"{STILL}: {', '.join(still)}" if still else "they are back in the files")
