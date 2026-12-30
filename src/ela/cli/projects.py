"""``ela project``: the work ELA does on your projects (M14.7, ADR 0084).

``login`` is not a call to ELA: Claude Code runs in this terminal, in the fence of a login, and
what you paste goes from the terminal to it. ELA reads only how it ended. ``logout`` leaves that
login, in the same way.

The two yeses — to the model, and to the goal with its roadmap — show their page first, whole: in a
terminal the command asks, and out of one it wants ``--confirm``. What goes with the yes is the mark
of the page that was shown, so a yes never covers something else.
"""

from __future__ import annotations

import asyncio
import contextlib
import re
import signal
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Final

import typer

from ela.cli import client
from ela.cli.errors import CONFIGURATION, REFUSED, fail, handled
from ela.cli.output import Json, emit, fields
from ela.cli.policies import SHORT, YES, Ambiguous, in_a_terminal, resolved
from ela.cli.questions import NOT_CALLED
from ela.composition.fences import (
    LoginEnd,
    LogoutEnd,
    LogoutOutcome,
    Outcome,
    claude_login,
    claude_logout,
)
from ela.composition.settings import Settings
from ela.domain import REPOSITORY_PATTERN, amount, visible
from ela.ports import PROJECT_UNREADABLE

__all__ = ["app"]

app = typer.Typer(no_args_is_help=True, help="The work ELA does on your projects (ADR 0084).")


class OnThePhone(StrEnum):
    """Whether the user's phone sees a project."""

    OPEN = "open"
    CLOSED = "closed"


class OnANotice(StrEnum):
    """What can be said of a notice, by the word of the API it is."""

    COULD_WAIT = "could-wait"
    SHOULD_HAVE_RUNG = "should-have-rung"
    NOTHING = "nothing"


NEEDS_A_TERMINAL: Final = (
    "the login is done by hand: run this command in a terminal, with nothing on a pipe"
)
BEFORE_THE_LOGIN: Final = (
    "Claude Code will print an address. Open it in your own browser, say yes there with your "
    "account of Claude, and paste here the code it gives you. The login is kept in a folder of "
    "ELA's, apart from your own Claude Code. Ctrl-C leaves without doing it."
)
_ENDINGS: Final[Mapping[Outcome, str]] = {
    Outcome.KEPT: "the login is done, and it is kept: ELA can work on your projects",
    Outcome.NOT_STARTED: "the login did not begin, and nothing was asked of your account",
    Outcome.NOT_FINISHED: "the login was not finished: do it again when you want",
    Outcome.NOT_KEPT: (
        "your account said yes and Claude Code could not keep the login: it is a fault of ELA's "
        "fence, and not of your account. Doing it again will not help"
    ),
    Outcome.NO_FILE: "Claude Code says it is done, and there is no login in its file: do it again",
}
"""One sentence for each ending. Only the first says that there is a login."""


def on_a_terminal() -> bool:
    """Whether somebody is there, at both ends."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def keyboard() -> int:
    """The terminal the login is done on."""
    return sys.stdin.fileno()


def _show(data: bytes) -> None:
    """What Claude Code prints, as it comes."""
    stdout = typer.get_binary_stream("stdout")
    stdout.write(data)
    stdout.flush()


async def _logged_in(settings: Settings) -> LoginEnd:
    """The login; ``Ctrl-C`` ends it, and the terminal is put back as it was."""
    interrupted = asyncio.Event()
    loop = asyncio.get_running_loop()
    with contextlib.suppress(NotImplementedError):  # Windows, where there is no fence either
        loop.add_signal_handler(signal.SIGINT, interrupted.set)
    return await claude_login(settings, keyboard=keyboard(), show=_show, interrupted=interrupted)


def _how(ended: LoginEnd) -> str:
    """The ending in words, and what somebody who helps would ask about."""
    said = [_ENDINGS[ended.outcome]]
    if ended.stopped is not None:
        said.append(f"why: {ended.stopped}")
    said.extend(f"Claude Code wrote: {line}" for line in ended.said)
    if ended.refused:
        said.append(f"it asked for hosts a login does not need: {', '.join(ended.refused)}")
    return "\n".join(said)


@app.command("login")
@handled
def login() -> None:
    """Log in to Claude for ELA's sessions, once, in this terminal."""
    if not on_a_terminal():
        fail(CONFIGURATION, NEEDS_A_TERMINAL)
    settings = Settings.load()
    typer.echo(f"{BEFORE_THE_LOGIN}\n")
    ended = asyncio.run(_logged_in(settings))
    typer.echo("")
    if ended.outcome is not Outcome.KEPT:
        fail(REFUSED, _how(ended))
    typer.echo(_how(ended))


REVOKE_AT: Final = "https://claude.ai/settings/claude-code"
"""Where the user ends a login of Claude Code by themselves: the address Claude Code gives."""
_LEFT: Final[Mapping[LogoutOutcome, str]] = {
    LogoutOutcome.CONFIRMED: (
        "the login of ELA's sessions is gone from this Mac, and Anthropic confirmed that it does "
        "not work any more"
    ),
    LogoutOutcome.NOT_CONFIRMED: (
        "the login of ELA's sessions is gone from this Mac, and Anthropic did not confirm that it "
        f"does not work any more: end it yourself, at {REVOKE_AT}"
    ),
    LogoutOutcome.NO_LOGIN: "there is no login of ELA's sessions to leave",
    LogoutOutcome.IN_USE: (
        "a session of yours is going, or a login is being done: nothing was touched. Stop the "
        "project first, with `ela project stop`"
    ),
    LogoutOutcome.NOT_DONE: "the login is still there",
}
"""One sentence for each ending of a logout: only the first says that the login holds nowhere."""


def _how_it_left(ended: LogoutEnd) -> str:
    why = () if ended.why is None else (f"why: {ended.why}",)
    wrote = (f"Claude Code wrote: {line}" for line in ended.said)
    return "\n".join([_LEFT[ended.outcome], *why, *wrote])


@app.command("logout")
@handled
def logout() -> None:
    """Leave the login of ELA's sessions: nothing works on your projects until you log in again."""
    ended = asyncio.run(claude_logout(Settings.load()))
    if ended.outcome not in (LogoutOutcome.CONFIRMED, LogoutOutcome.NOT_CONFIRMED):
        fail(REFUSED, _how_it_left(ended))
    typer.echo(_how_it_left(ended))


# What ELA works on ------------------------------------------------------------------------------

NOTHING: Final = "ELA works on no project"
THE_BELL: Final = (
    "ELA decides each time whether to ring your phone, and what you ask of the bell with "
    "`ela project wish` wins over it. What did not ring is in `ela project show`, with why."
)
GOES_WITH_THE_YES: Final = (
    "what you asked. With your yes these words go to Anthropic, to the model you choose"
)
NOT_SENT: Final = "nothing was sent: run it again with --confirm, or in a terminal, to say yes"
TO_TAKE: Final = (
    "to have the last work that passed its check in a new folder of yours, run this where you want "
    "the folder. Outside ELA nothing holds that code: read it before, with "
    "`ela project diff --whole`, which shows all of it"
)
COST: Final = (
    "its sessions cost about {:.2f} $ if it were paid by use, and nobody charges it: they are on "
    "your plan. It is Claude Code that says it"
)
WHERE_THE_PICTURES_ARE: Final = (
    "ELA took them on a new copy of that work: they are on the page of the project, in the Command "
    "Center"
)
STARTED_WITH: Final = "to take them ELA started this line, which is not in the work: {}"
_CHECKS_THERE: Final = {
    "PASSED": "they passed",
    "FAILED": "they did not pass",
    "ABSENT": "there are none: nothing there said a yes or a no",
    "NOT_STARTED": "they did not appear, which is neither a yes nor a no",
    "NOT_FINISHED": "they were not over in an hour, which is neither a yes nor a no",
    "UNDECIDED": "they ended with neither a yes nor a no",
}
"""What the checks on GitHub said: only the first is a yes."""
_REFUSED: Final = {"PUSH": "sending the work", "PULL_REQUEST": "the pull request"}
_STARTS: Final = {"yes": "starts", "perhaps": "may start", "no": "does not start"}
WAITS_FOR_THE_WHOLE: Final = "it waits for your yes: `ela project whole`"
WHAT_GOES_THERE: Final = (
    "ELA sends a branch of its own, and only work that passed its check. It asks before each thing "
    "it writes there, but under a policy of yours for this very project, repository and branch, "
    "and only if the repository is private. It never merges: the merge is yours. The checks of "
    "GitHub run there the code the sessions wrote, with what the workflows give it"
)
PUT_IT_THERE: Final = (
    "that repository does not have the point the work began from, and without it GitHub opens no "
    "pull request. Put it there yourself, once:"
)
YES_TO_THE_WHOLE: Final = (
    "your yes is to all the work up to commit {}, and to nothing after it. ELA takes the word that "
    "work goes on out of the title of the pull request and writes its text again, with the words "
    "below, and asks before it does. The merge is yours, on GitHub"
)
_BECAME: Final = {"RANG": "it rang", "KEPT": "it did not ring"}
_WISHED: Final = {
    "STAGE_FINISHED": "it rings every time a stage is finished",
    "WAITS_FOR_YOU": "it rings every time the project waits for you",
    "ON_HOLD": "it rings every time the project is on hold",
}
_REASONS: Final = {
    "JUDGED": "ELA judged it, with a short session",
    "ASKED": "you asked for it",
    "HOUR": "it had been put off twice",
    "LOGIN": "without a login nobody can judge, and only you can do it",
    "NO_JUDGE": "nobody could judge it",
    "NO_PHONE": "this project is closed to your phone",
    "NO_BELL": "ELA has no bell: its configuration names none",
    "ANOTHER": "a stage that comes after was finished too",
    "YOURS": "you closed it, with your own yes to what you saw",
    "OVER": "it was over while ELA had it judged",
    "NOT_ARRIVED": "a ring for it did not arrive",
}
NOTICES_MOST: Final = 10
"""How many notices are shown: the last ones."""
_WIDE: Final = {"PHONE": "as on a phone", "SCREEN": "as on a screen"}
_STATES: Final = {"done": "x", "now": ">", "to do": " "}

Which = Annotated[str, typer.Argument(help="The project's id, or its first eight characters.")]
Confirm = Annotated[bool, typer.Option("--confirm", help="Say yes without being asked again.")]


def theirs(words: str) -> str:
    """Words that are not ELA's — the user's, a session's, a file's —, with a bar before every line
    and nothing in them that a terminal would obey: they cannot look like what ELA says."""
    return "\n".join(f"  | {line}" for line in visible(words, lines=True).split("\n"))


def in_line(words: str) -> str:
    """The same, on one line."""
    return visible(" ".join(words.split()), lines=False)


def _found(api: client.ElaClient, project: str) -> str:
    """The whole id ``project`` names, or a refusal that says so."""
    try:
        found = resolved(project, api.get("/projects"))
    except Ambiguous:
        fail(REFUSED, f"{project} names more than one project: give the whole id")
    if found is None:
        fail(REFUSED, f"there is no project {project}")
    return found


_NEXT: Final = {
    "model": "ela project model {}",
    "yes": "ela project yes {}",
    "answer": "ela question list",
    "sending": "ela approvals",
    "resume": "ela project resume {}",
}
"""The command that gives what only the user can give."""


def _yes(yes: Mapping[str, Any]) -> str:
    """Until when the yes of the user's lasts, or when it was over, on the clock of this Mac."""
    until = datetime.fromisoformat(yes["until"]).astimezone().isoformat(" ", "minutes")
    return f"it was over at {until}" if yes["over"] else f"it lasts until {until}"


def _shown(project: Mapping[str, Any]) -> str:
    """Where it stands: the word, ELA's sentence, the command that comes next, and under them what
    somebody else said of it."""
    short, needs = str(project["id"])[:SHORT], project["needs"]
    reason = f" ({project['reason']})" if project["reason"] else ""
    until = f", after {project['until']}" if project["until"] else ""
    rows = [
        ("project", short),
        ("state", f"{project['state']}{reason}: {project['what']}{until}"),
    ]
    if project["reason"] != PROJECT_UNREADABLE:  # of one of those nobody knows how far it got
        rows.append(("stages", f"{project['done']} done of {project['stages']}"))
        rows.append(("model", in_line(project["model"] or "not chosen yet")))
        rows.append(("phone", "sees it" if project["phone"] else "does not see it"))
    if project["yes"] is not None:
        rows.append(("your yes", _yes(project["yes"])))
    if needs is not None:
        rows.append(("next", _NEXT[needs].format(short)))
    if project.get("hour"):  # only of one that is shown whole
        rows.append(("bell", NOT_CALLED.format(project["hour"])))
    said = fields(rows)
    return f"{said}\n{theirs(project['why'])}" if project["why"] else said


@app.command("new")
@handled
def new(
    phrase: Annotated[str, typer.Argument(help="What you want, in your own words.")],
    folder: Annotated[
        Path | None,
        typer.Option(help="A repository of yours it begins from. ELA only reads it."),
    ] = None,
    as_json: Json = False,
) -> None:
    """Begin a project from a sentence. No session starts before you choose its model."""
    whole = None if folder is None else str(folder.expanduser().absolute())
    with client.connect() as api:
        payload = api.post("/projects", {"phrase": phrase, "folder": whole})
    emit(payload, as_json, _shown(payload))


@app.command("list")
@handled
def projects(as_json: Json = False) -> None:
    """Every project and where it stands: what ELA works on, and what waits for you."""
    with client.connect() as api:
        payload = api.get("/projects")
    blocks = [f"{_shown(one)}\n{theirs(one['phrase'])}" for one in payload]
    emit(payload, as_json, "\n\n".join(blocks) or NOTHING)


def _check(checked: Mapping[str, Any]) -> list[str]:
    """The last check of a stage: what was run, what somebody who did not write it says, and what
    there was no check of — named, and never as something that passed."""
    said = [f"      checked: {'yes' if checked['passed'] else 'no'}"]
    said.extend(
        f"      {'passed' if one['passed'] else 'failed'}: {in_line(one['command'])}"
        f" ({in_line(one['how'])})"
        for one in checked["tests"]
    )
    said.extend(f"      there was no check of: {in_line(one)}" for one in checked["absent"])
    said.extend(
        f"      it changed a file of a stage done before: {in_line(one)}"
        for one in checked["touched"]
    )
    said.extend(
        f"      it changed what a session reads as instructions: {in_line(one)}"
        for one in checked["shown"]
    )
    said.extend(theirs(one) for one in (checked["why"], checked["judged"]) if one)
    return said


def _pictures(pictured: Mapping[str, Any]) -> list[str]:
    """The pictures of a stage, which a terminal does not show, and why the others are not there."""
    said = [
        f"      picture: {in_line(one['at'])}, {_WIDE[one['size']]}" for one in pictured["pictures"]
    ]
    if said:
        said.append(f"      {WHERE_THE_PICTURES_ARE}")
    if pictured["serves"] is not None:
        said.append(f"      {STARTED_WITH.format(in_line(pictured['serves']))}")
    said.extend(f"      no picture: {in_line(one)}" for one in pictured["missing"])
    return said


def _stage(stage: Mapping[str, Any]) -> str:
    lines = [f"  [{_STATES[stage['state']]}] {stage['number']}. {in_line(stage['title'])}"]
    lines.append(f"      done when: {in_line(stage['criterion'])}")
    if stage["checked"] is not None:
        lines.extend(_check(stage["checked"]))
    if stage["pictured"] is not None:
        lines.extend(_pictures(stage["pictured"]))
    return "\n".join(lines)


def _how_it_ended(report: Mapping[str, Any]) -> str:
    if report["proposed"]:
        return "it proposed the goal and the roadmap"
    if report["finished"]:
        return "it says that the stage is done"
    return "it stopped to ask" if report["asked"] else "it did not say how it went"


def _report(reports: Sequence[Mapping[str, Any]]) -> str:
    """The last session that is over: what ELA read, then what the session wrote, behind its
    mark."""
    one = reports[0]
    what = "the goal and the roadmap" if one["stage"] is None else f"stage {one['stage']}"
    minutes, slept = round(one["worked"] / 60), round(one["slept"] / 60)
    waits = len(one["to_choose"])
    rows = [
        ("about", what),
        ("worked", f"{minutes} minutes" + (f", and the Mac slept {slept}" if slept else "")),
        ("ended", one["reason"] or _how_it_ended(one)),
        ("done", "; ".join(map(in_line, one["done"])) or "nothing yet"),
        ("left", "; ".join(map(in_line, one["left"])) or "nothing"),
        ("choose", f"{waits}, in `ela question list`" if waits else "nothing"),
    ]
    if one["there"] is not None:
        rows.append(("on GitHub", _sent(one["there"])))
    if one["yes"] is not None:
        rows.append(("your yes", _yes(one["yes"])))
    if one["quiet"]:
        quiet = (f"{told['happened']}, {told['since']}" for told in one["quiet"])
        rows.append(("quiet", f"{'; '.join(quiet)}: why is under the notices"))
    if one["checked"] is not None:
        rows.insert(3, ("checked", "yes" if one["checked"] else "no"))
    earlier = f" ({len(reports) - 1} before it, with --json)" if len(reports) > 1 else ""
    said = [f"the last session{earlier}", fields(rows)]
    return "\n".join([*said, theirs(one["says"])] if one["says"] else said)


def _wish(one: Mapping[str, Any]) -> str:
    """Something the user asked of the bell, as ELA understood it, and their words."""
    if one["quiet_until"] is not None:
        begins = f"from {one['quiet_from']} " if one["quiet_from"] else ""
        said = f"nothing rings {begins}until {one['quiet_until']}"
    elif one["stage"] is not None:
        said = f"it rings when stage {one['stage']} is finished"
    else:
        said = _WISHED[one["rings"]]
    return f"  {one['id'][:SHORT]}  {said}\n{theirs(one['words'])}"


def _notice(one: Mapping[str, Any]) -> str:
    """What ELA did about something there was to tell; the sentence of who judged has the bar."""
    became = _BECAME.get(one["outcome"], f"put off to {one['until']}")
    if one["pending"]:
        again = "rings again" if one["reason"] == "NOT_ARRIVED" else "comes back to it"
        became += f", when ELA {again}"
    code = f" ({one['unjudged']})" if one["unjudged"] else ""
    said = [
        f"  {one['id'][:SHORT]}  {one['since']}  {one['happened']}",
        f"      {became}: {_REASONS[one['reason']]}{code}",
    ]
    if one["said"] is not None:
        said.append(f"      you said: {OnANotice[one['said']].value}")
    return "\n".join([*said, theirs(one["why"])] if one["why"] else said)


def _github(one: Mapping[str, Any]) -> str:
    """Where the work stands on GitHub. The names of what did not pass are the project's."""
    rows = [("repository", one["repository"]), ("branch", one["branch"])]
    if one["pushed"] is not None:
        seen = "private" if one["private"] else "PUBLIC"
        rows.append(("sent", f"up to commit {one['pushed'][:12]}; the repository was {seen}"))
    if one["off"]:
        rows.append(("now", "nothing goes there, until you name the repository again"))
    elif one["pushed"] is None:
        rows.append(("sent", "nothing yet"))
    if one["pull_request"] is not None:
        rows.append(("pull request", f"{_pull(one)}\n{one['pull_address']}"))
    if one["says"] is not None:
        rows.append(("checks there", _CHECKS_THERE[one["says"]]))
    if one["key_until"] is not None:
        rows.append(("your key", f"it is good until {one['key_until']}"))
    if one["approve"] is not None:
        rows.append(("whole diff", WAITS_FOR_THE_WHOLE))
    return "\n".join(["on GitHub", fields(rows), *_names_there(one)])


def _to_be_written(one: Mapping[str, Any]) -> str:
    """What ELA writes on the pull request with a yes to all the work, whole: ELA's own words."""
    text = str(one["approve_text"]).replace("\n\n", "\n    ")
    return f"  its title:\n    {one['approve_title']}\n  its text:\n    {text}"


def _checks(one: Mapping[str, Any]) -> str:
    """Above the yes to the whole: at the end a no of GitHub stops nothing."""
    says = "ELA did not look at them yet" if one["says"] is None else _CHECKS_THERE[one["says"]]
    return "\n".join([f"the checks of GitHub on this work: {says}", *_names_there(one)])


def _names_there(one: Mapping[str, Any]) -> list[str]:
    """What did not pass, and what said nothing: beside a yes too. The names are the project's."""
    return [
        *(theirs(f"did not pass: {name}") for name in one["failed"]),
        *(theirs(f"said nothing: {name}") for name in one["absent"]),
    ]


def _pull(one: Mapping[str, Any]) -> str:
    if not one["pull_open"]:
        return f"number {one['pull_request']}, not open any more"
    if one["theirs"]:
        how = "somebody else opened it, and ELA writes nothing on it"
    elif not one["ready"]:
        how = "it says that work goes on"
    elif one["approved"]:
        how = "you said yes, and the merge is yours"
    else:
        how = "it does not say that work goes on, and there is no yes of yours to this work"
    return f"number {one['pull_request']}, open: {how}"


def _sent(one: Mapping[str, Any]) -> str:
    """What went to GitHub of the work of a session."""
    did = []
    if one["commit"] is not None:
        yours = f", with {amount(one['yours'], 'commit', 'commits')} of yours"
        did.append(f"sent up to commit {one['commit'][:12]}{yours if one['yours'] else ''}")
    if one["opened"]:
        place = f", in the place of number {one['before']}, which was over" if one["before"] else ""
        did.append(f"opened pull request number {one['pull_request']}{place}")
    elif one["pull_request"] is not None and not one["pull_open"]:
        did.append(f"pull request number {one['pull_request']} is not open any more")
    elif one["theirs"]:
        did.append(f"somebody else opened pull request number {one['pull_request']}")
    if one["ready"]:
        did.append("its title does not say any more that work goes on")
    if one["refused"] is not None:
        did.append(f"you said no to {_REFUSED[one['refused']]}")
    if one["says"] is not None:
        did.append(f"its checks: {_CHECKS_THERE[one['says']]}")
    if one["absent"]:
        did.append(f"what said nothing there: {', '.join(map(in_line, one['absent']))}")
    return "; ".join(did)


def _notices(notices: Sequence[Mapping[str, Any]]) -> str:
    earlier = len(notices) - NOTICES_MOST
    more = f" ({earlier} before them, with --json)" if earlier > 0 else ""
    return "\n".join([f"what became of each notice{more}", *map(_notice, notices[:NOTICES_MOST])])


@app.command("show")
@handled
def show(project: Which, as_json: Json = False) -> None:
    """One project: its goal, its roadmap stage by stage, what the sessions chose by themselves."""
    with client.connect() as api:
        payload = api.get(f"/projects/{_found(api, project)}")
    parts = [f"{_shown(payload)}\n{theirs(payload['phrase'])}"]
    if payload["goal"] is not None:
        parts.append(f"goal\n{theirs(payload['goal'])}")
        parts.append("\n".join(["roadmap", *(_stage(one) for one in payload["roadmap"])]))
    if payload["choices"]:
        asked = ("what", "why", "instead_of")
        chosen = ["; ".join(in_line(one[s]) for s in asked if one[s]) for one in payload["choices"]]
        parts.append("\n".join(["what the sessions chose by themselves", *map(theirs, chosen)]))
    if payload["github"] is not None:
        parts.append(_github(payload["github"]))
    if payload["reports"]:
        parts.append(_report(payload["reports"]))
    if payload["wishes"]:
        parts.append("\n".join(["what you asked of the bell", *map(_wish, payload["wishes"])]))
    if payload["notices"]:
        parts.append(_notices(payload["notices"]))
    if payload["windows"]:
        used = (
            f"  {in_line(one['name'])}: "
            + ("not told" if one["used"] is None else f"{one['used']:.0%} used")
            for one in payload["windows"]
        )
        parts.append("\n".join(["your plan, the last time a session was told", *used]))
    if payload["cost"] is not None:
        parts.append(COST.format(float(payload["cost"])))
    if payload["take"] is not None:
        parts.append(f"{TO_TAKE}\n  {payload['take']}")
    emit(payload, as_json, "\n\n".join(parts))


@app.command("diff")
@handled
def diff(
    project: Which,
    whole: Annotated[
        bool,
        typer.Option(
            "--whole",
            help="All the work up to the last that passed its check, not only the stage of now.",
        ),
    ] = False,
    as_json: Json = False,
) -> None:
    """What the work changed, file by file."""
    with client.connect() as api:
        payload = api.get(f"/projects/{_found(api, project)}/diff", client.query(whole=whole))
    emit(payload, as_json, _changed(payload))


def _changed(payload: Sequence[Mapping[str, Any]]) -> str:
    """What changed, file by file."""
    blocks = []
    for one in payload:
        size = "binary" if one["binary"] else f"+{one['added']} -{one['removed']}"
        lines = [f"{in_line(one['path'])} ({size})"]
        if one["text"]:
            lines.append(theirs(one["text"].rstrip("\n")))
        if one["left_out"]:
            lines.append(f"  {amount(one['left_out'], 'line', 'lines')} more, not shown here")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) or "nothing changed"


# The two yeses ----------------------------------------------------------------------------------


def _read_first(page: Mapping[str, Any]) -> str:
    """Where what the session reads goes, as ELA says it everywhere."""
    parts = [
        "\n".join([one["title"], *(f"  {s}" for s in one["lines"])])
        for one in page["where_it_goes"]
    ]
    links = "\n".join(f"  {one['name']}: {one['url']}" for one in page["links"])
    return "\n\n".join([*parts, links])


def _said_yes(question: str, confirm: bool) -> bool:
    """Whether the user says yes to what is on the screen now."""
    if confirm:
        return True
    if not in_a_terminal():
        typer.echo(NOT_SENT)
        return False
    return typer.prompt(question, default="", show_default=False).strip().casefold() in YES


def _models(page: Mapping[str, Any]) -> str:
    lines = ["the models of your plan, as Claude Code lists them"]
    for one in page["models"]:
        first = " (the one Claude Code takes by itself)" if one["first"] else ""
        lines.append(
            f"  {in_line(one['id'])}{first}: {in_line(one['name'])}, {in_line(one['says'])}"
        )
    return "\n".join(lines)


def _folder(folder: Mapping[str, Any]) -> str:
    lines = [
        f"it begins from {in_line(folder['path'])}, at commit {folder['commit'][:12]}",
        "  ELA only reads it, and works in a copy. What is not in a commit is not in the copy.",
    ]
    if folder["speaks"]:
        lines.append("  these files in it speak to Claude Code, and the sessions will hear them:")
        lines.extend(f"    {in_line(one)}" for one in folder["speaks"])
    return "\n".join(lines)


@app.command("model")
@handled
def model(
    project: Which,
    chosen: Annotated[
        str | None, typer.Argument(help="The model to choose; without it, only the page.")
    ] = None,
    confirm: Confirm = False,
    as_json: Json = False,
) -> None:
    """The page of the model: your sentence, which goes to it, which ones your plan has, what is in
    the folder, where what a session reads goes. With a model, your yes to it: the session that
    writes the roadmap begins."""
    with client.connect() as api:
        found = _found(api, project)
        page = api.get(f"/projects/{found}/model")
        folder = [] if page["folder"] is None else [_folder(page["folder"])]
        phrase = f"{GOES_WITH_THE_YES}\n{theirs(page['phrase'])}"
        shown = "\n\n".join([phrase, _models(page), *folder, _read_first(page)])
        if chosen is None:
            how = f"to choose: ela project model {found[:SHORT]} <model>"
            emit(page, as_json, f"{shown}\n\n{how}")
            return
        typer.echo(f"{shown}\n", err=as_json)
        if not _said_yes(f"Work on this project with {in_line(chosen)}? (s/N)", confirm):
            raise typer.Exit(REFUSED)
        said = {"model": chosen, "seen": page["seen"]}
        payload = api.post(f"/projects/{found}/model", said)
    emit(payload, as_json, _shown(payload))


@app.command("yes")
@handled
def yes(project: Which, confirm: Confirm = False, as_json: Json = False) -> None:
    """The page of the yes: the goal and the roadmap as ELA will write them, the model, the sites of
    the packages, where what a session reads goes. With your yes the work begins."""
    with client.connect() as api:
        found = _found(api, project)
        page = api.get(f"/projects/{found}/plan")
        files = [f"{name}\n{theirs(text.rstrip())}" for name, text in page["files"].items()]
        packages = [
            f"  {one['manager']}: from {', '.join(one['sites'])}, and nowhere else"
            for one in page["packages"]
        ]
        alone = (
            "With your yes ELA works from stage to stage without asking. It stops where there is "
            "something to look at, where a check says no twice, and where it needs you."
        )
        parts = [
            *files,
            f"stages: {page['stages']}. ELA checks each of them, and nothing else.",
            f"model: {in_line(page['model'])}",
            "\n".join(["packages", *(packages or ["  none: nothing is downloaded"])]),
            *(f"note: {one}" for one in page["notes"]),
            _read_first(page),
            f"{alone}\n{THE_BELL}",
        ]
        typer.echo("\n\n".join(parts) + "\n", err=as_json)
        if not _said_yes("Begin the work on these two files? (s/N)", confirm):
            raise typer.Exit(REFUSED)
        payload = api.post(f"/projects/{found}/yes", {"fingerprint": page["fingerprint"]})
    emit(payload, as_json, _shown(payload))


# GitHub -----------------------------------------------------------------------------------------


def _workflows(page: Mapping[str, Any]) -> str:
    """The workflows that would start there. Their names are the project's."""
    if page["workflows"] is None:
        return "workflows: there is no work to read them in yet"
    if not page["workflows"]:
        return "workflows: none, so nothing starts there and there are no checks on GitHub"
    lines = [
        theirs(
            f"{one['path']}: at the push it {_STARTS[one['push']]}, at the pull request it "
            f"{_STARTS[one['pull_request']]}; its secrets: {', '.join(one['secrets']) or 'none'}"
        )
        for one in page["workflows"]
    ]
    return "\n".join(["the workflows of the project", *lines])


def _repository(page: Mapping[str, Any]) -> str:
    """What GitHub says of a repository, before the work goes there."""
    rows = [("branch", page["branch"])]
    if page["named"] is not None:
        rows.append(("you named", page["named"]))
    if page["proposed"] is not None:
        rows.append(("your folder says", in_line(page["proposed"])))
    if page["repository"] is not None:
        rows.append(("repository", page["repository"]))
        rows.append(("who reads it", "it is private" if page["private"] else "PUBLIC: everybody"))
        rows.append(("pull request into", in_line(page["into"])))
    if page["key_until"] is not None:
        rows.append(("your key", f"it is good until {page['key_until']}"))
    if page["reason"] is not None:
        rows.append(("not there", page["reason"]))
    said = [WHAT_GOES_THERE, fields(rows)]
    if page["why"]:
        said.append(theirs(page["why"]))
    if page["repository"] is not None:
        said.append(_workflows(page))
    if page["begin"] is not None:
        said.append(f"{PUT_IT_THERE}\n  {page['begin']}{_with_it(page)}")
    return "\n\n".join(said)


def _with_it(page: Mapping[str, Any]) -> str:
    """The commits of the user's that leave with that command."""
    if not page["yours"]:
        return ""
    ends = " to ".join(dict.fromkeys(page[one][:12] for one in ("first", "last")))
    many = page["yours"] > 1
    how = f"go {page['yours']} commits of yours, from" if many else "goes 1 commit of yours:"
    return f"\nwith it {how} {ends}"


@app.command("repository")
@handled
def repository(
    project: Which,
    name: Annotated[
        str | None,
        typer.Argument(help="Which one, as owner/name; without it, what is there now."),
    ] = None,
    none: Annotated[bool, typer.Option("--none", help="Send nothing to GitHub any more.")] = False,
    confirm: Confirm = False,
    as_json: Json = False,
) -> None:
    """To which repository of GitHub the work goes: what GitHub says of it, and, with a name, your
    word that it goes there. Nothing is sent by it: each push asks."""
    if name is not None and none:
        fail(REFUSED, "a repository, or --none: not both")
    if name is not None and re.fullmatch(REPOSITORY_PATTERN, name) is None:
        fail(REFUSED, "a repository is owner/name, and never an address: nothing was asked")
    with client.connect() as api:
        found = _found(api, project)
        if not none:
            page = api.get(f"/projects/{found}/repository", client.query(name=name))
            if name is None:
                how = f"to choose: ela project repository {found[:SHORT]} <owner/name>"
                emit(page, as_json, f"{_repository(page)}\n\n{how}")
                return
            typer.echo(f"{_repository(page)}\n", err=as_json)
            if page["reason"] is not None:
                fail(REFUSED, f"the work cannot go there: {page['reason']}")
            if not _said_yes(f"Does the work go to {page['repository']}? (s/N)", confirm):
                raise typer.Exit(REFUSED)
            name = page["repository"]
        payload = api.post(f"/projects/{found}/repository", {"repository": name})
    emit(payload, as_json, _shown(payload))


@app.command("whole")
@handled
def whole(project: Which, confirm: Confirm = False, as_json: Json = False) -> None:
    """The whole diff, and your yes to it, once every stage is done: ELA takes the word that work
    goes on out of the title of the pull request, and writes its text again. The merge is yours."""
    with client.connect() as api:
        found = _found(api, project)
        there = api.get(f"/projects/{found}")["github"]  # the commit first, and then what it shows
        commit = None if there is None else there["approve"]
        if commit is None:
            fail(REFUSED, "no whole diff of this project waits for your yes")
        changed = api.get(f"/projects/{found}/diff", client.query(whole=True))
        said = f"{YES_TO_THE_WHOLE.format(commit[:12])}\n  {there['pull_address']}"
        shown = f"{_changed(changed)}\n\n{said}\n{_to_be_written(there)}\n{_checks(there)}\n"
        typer.echo(shown, err=as_json)
        if not _said_yes("Yes to all this work? (s/N)", confirm):
            raise typer.Exit(REFUSED)
        payload = api.post(f"/projects/{found}/whole", {"commit": commit})
    emit(payload, as_json, _shown(payload))


# What you want of the work ----------------------------------------------------------------------


def _told(project: str, what: str, as_json: bool, body: dict[str, Any] | None = None) -> None:
    with client.connect() as api:
        payload = api.post(f"/projects/{_found(api, project)}/{what}", body)
    emit(payload, as_json, _shown(payload))


@app.command("change")
@handled
def change(
    project: Which,
    words: Annotated[str, typer.Argument(help="What to change of the goal or of the roadmap.")],
    as_json: Json = False,
) -> None:
    """Ask for another goal or another roadmap: the work stops, and waits for another yes."""
    _told(project, "change", as_json, {"words": words})


@app.command("stop")
@handled
def stop(project: Which, as_json: Json = False) -> None:
    """Stop the work. What is not in a commit yet stays in the copy."""
    _told(project, "stop", as_json)


@app.command("resume")
@handled
def resume(project: Which, as_json: Json = False) -> None:
    """Go on: after a stop, or after you mended what did not let it go on."""
    _told(project, "resume", as_json)


@app.command("phone")
@handled
def phone(
    project: Which,
    sees: Annotated[OnThePhone, typer.Argument(help="Whether your phone sees it.")],
    as_json: Json = False,
) -> None:
    """Close a project to your phone, or open it: closed, it is not there in any way."""
    _told(project, "phone", as_json, {"open": sees is OnThePhone.OPEN})


@app.command("wish")
@handled
def wish(
    project: Which,
    words: Annotated[
        str,
        typer.Argument(
            help="A plain sentence, in Italian: «avvisami quando mi aspetti», «stanotte no»."
        ),
    ],
    as_json: Json = False,
) -> None:
    """Ask something of the bell: it wins over what ELA would judge, until you take it back. What
    ELA does not understand is not guessed: the ways of saying it are named."""
    _told(project, "wish", as_json, {"words": words})


def _one_of(there: Sequence[Mapping[str, Any]], given: str, what: str) -> str:
    """The whole id of a wish or of a notice of a project, or a refusal that says so."""
    try:
        found = resolved(given, there)
    except Ambiguous:
        fail(REFUSED, f"{given} names more than one {what}: give the whole id")
    if found is None:
        fail(REFUSED, f"this project has no {what} {given}")
    return found


@app.command("unwish")
@handled
def unwish(
    project: Which,
    asked: Annotated[str, typer.Argument(help="What you asked: its id, or its first eight.")],
    as_json: Json = False,
) -> None:
    """Take back something you asked of the bell."""
    with client.connect() as api:
        found = _found(api, project)
        there = api.get(f"/projects/{found}")["wishes"]
        payload = api.post(f"/projects/{found}/unwish", {"wish": _one_of(there, asked, "wish")})
    emit(payload, as_json, _shown(payload))


@app.command("notice")
@handled
def notice(
    project: Which,
    told: Annotated[str, typer.Argument(help="The notice: its id, or its first eight.")],
    word: Annotated[OnANotice, typer.Argument(help="How it was, or nothing to take it back.")],
    as_json: Json = False,
) -> None:
    """Say of a notice that it could wait, or that it should have rung: ELA reads the last ones the
    next time it judges, and makes no rule of them."""
    with client.connect() as api:
        found = _found(api, project)
        there = api.get(f"/projects/{found}")["notices"]
        said = {
            "notice": _one_of(there, told, "notice"),
            "word": None if word is OnANotice.NOTHING else word.name,
        }
        payload = api.post(f"/projects/{found}/notice", said)
    emit(payload, as_json, _shown(payload))


@app.command("close")
@handled
def close(project: Which, as_json: Json = False) -> None:
    """Close a project, for ever. Its copy and its commits stay."""
    _told(project, "close", as_json)


@app.command("forget")
@handled
def forget(project: Which, as_json: Json = False) -> None:
    """Delete now what Claude Code wrote of its sessions: closed projects do it after thirty
    days."""
    with client.connect() as api:
        payload = api.post(f"/projects/{_found(api, project)}/forget")
    how_many = amount(payload["records"], "record", "records")
    emit(payload, as_json, f"deleted {how_many} of its sessions")
