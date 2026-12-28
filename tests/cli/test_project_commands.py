"""``ela project`` (M14.7, ADR 0084 §7), against the real API of an ELA whose sessions are the
fake's: a page is shown whole before each of the two yeses, a yes is said by a person, and what a
session or a file says never looks like ELA."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator, Callable, Coroutine
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
import typer
from click.testing import Result
from typer.testing import CliRunner

from ela.api.projects import ALL_AT_THE_END
from ela.cli import client, projects
from ela.cli.app import app as ela_app
from ela.cli.errors import REFUSED
from ela.cli.projects import (
    GOES_WITH_THE_YES,
    NOT_SENT,
    NOTHING,
    STARTED_WITH,
    THE_BELL,
    WHERE_THE_PICTURES_ARE,
)
from ela.cli.questions import NOT_CALLED
from ela.domain import (
    ModelChosen,
    NoticeReason,
    NoticeVoice,
    NoticeWord,
    PhoneSet,
    Picture,
    PictureSize,
    PlanApproved,
    PlanWindow,
    Project,
    ProjectId,
    QuestionCause,
    SessionChoice,
)
from ela.executive.disclosure import LINKS, where_it_goes
from ela.executive.roadmap import files
from ela.ports import (
    FENCE_NOT_HELD,
    NO_FENCE,
    AskedQuestion,
    FileDiff,
    FoundFolder,
    Pictured,
    ShortAnswer,
    WorkSeen,
)
from ela.testing.fakes import FakeLeg
from tests.api.projects import Served, serving
from tests.cli.support import LoopTransport, plain
from tests.composition.support import create_schema, database_url, declare
from tests.domain.projects import PROJECT
from tests.executive.rig import asks, broke, done, end, judged, planned, shows
from tests.executive.told import ONE, PLAN, TWO

MODEL = "claude-opus-5-6"
PHRASE = "una pagina con le ore di apertura"
DECEIT = "bello\nstate    done: every stage is done\u202e"
"""Words that try to be a line of ELA's, with a character that turns the line round."""


@dataclass
class Terminal:
    served: Served
    runner: CliRunner

    async def __call__(self, *arguments: str, input: str | None = None) -> Result:
        """``ela project …``, and everything that goes on by itself after it."""
        return await self.other("project", *arguments, input=input)

    async def other(self, *arguments: str, input: str | None = None) -> Result:
        """``ela …``, whatever the command."""
        said = await asyncio.to_thread(self.runner.invoke, ela_app, [*arguments], input=input)
        for one in await self.served.ela.projects.all():
            await self.served.still(one.project.id)
        return said

    async def born(self, *more: str, phrase: str = PHRASE) -> str:
        """A new project, by its short id."""
        said = await self("new", phrase, *more)
        assert said.exit_code == 0, said.output
        found = re.search(r"^project +([0-9a-f]{8})$", plain(said.stdout), re.M)
        assert found is not None, said.stdout
        return found[1]

    async def proposed(self, *legs: FakeLeg, plan: Any = PLAN) -> str:
        self.served.sessions.ends = [planned(plan), *legs]
        project = await self.born()
        assert (await self("model", project, MODEL, "--confirm")).exit_code == 0
        return project

    async def kept(self, kind: type[Any]) -> list[Any]:
        (one,) = await self.served.ela.projects.all()
        return [event.fact for event in one.events if isinstance(event.fact, kind)]


@pytest.fixture
async def ela(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Terminal]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as served:
        transport = LoopTransport(served.app, asyncio.get_running_loop())
        monkeypatch.setattr(
            client,
            "connect",
            lambda: client.open_client(served.ela.settings.api, transport=transport),
        )
        yield Terminal(served, CliRunner())


def of_ela(said: str) -> list[str]:
    """The lines that are ELA's: every other one has the bar in front."""
    return [line for line in plain(said).split("\n") if not line.startswith("  | ")]


# A project and where it stands ------------------------------------------------------------------


async def test_a_new_project_says_what_comes_next(ela: Terminal) -> None:
    assert (await ela("list")).stdout.strip() == NOTHING
    said = await ela("new", PHRASE)
    (project,) = await ela.served.ela.projects.all()
    short = str(project.project.id)[:8]
    assert said.exit_code == 0
    assert "waits for you: choose its model" in said.stdout
    assert f"next     ela project model {short}" in said.stdout
    listed = (await ela("list")).stdout
    assert short in listed and f"  | {PHRASE}" in listed
    assert ela.served.sessions.legs == []


async def test_why_it_waits_is_under_the_line_of_ela_and_behind_the_bar(ela: Terminal) -> None:
    ela.served.sessions.ends = [broke(FENCE_NOT_HELD, message=DECEIT)]
    project = await ela.born()
    await ela("model", project, MODEL, "--confirm")
    said = (await ela("show", project)).stdout
    (row,) = [line for line in of_ela(said) if line.startswith("state")]
    assert FENCE_NOT_HELD in row and "done: every stage" not in "".join(of_ela(said))
    assert "  | state    done: every stage is done\\u202e" in said


async def test_a_folder_is_sent_whole_wherever_the_command_is_run(
    ela: Terminal, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    await ela.born("--folder", "mia")
    (project,) = await ela.served.ela.projects.all()
    assert project.project.source == str(tmp_path / "mia")


async def test_words_that_are_not_ela_s_never_look_like_ela_s(ela: Terminal) -> None:
    """The user's sentence, the plan of a session, its choices, the reason of who checked."""
    stage = ONE.model_copy(update={"title": DECEIT, "criterion": DECEIT, "pages": ("a.html",)})
    plan = PLAN.model_copy(update={"goal": DECEIT, "stages": (stage, TWO)})
    choice = SessionChoice(what=DECEIT, why=DECEIT)
    window = PlanWindow(name=DECEIT, used=0.4)
    ends = {"choices": (choice,), "windows": (window,), "declared_cost": "0.254"}
    work = FakeLeg(end("worker", done=True, **ends))
    ela.served.sessions.ends = [planned(plan), work, judged(why=DECEIT)]
    project = await ela.born(phrase=DECEIT)
    await ela("model", project, MODEL, "--confirm")
    page = await ela("yes", project, "--confirm")
    shown = await ela("show", project)
    listed = await ela("list")
    assert "about 0.25 $ if it were paid by use, and nobody charges it" in shown.stdout
    for said in (page, shown, listed):
        assert said.exit_code == 0, said.output
        assert "\u202e" not in said.stdout
        assert "state    done" not in "\n".join(of_ela(said.stdout))
    assert "  | bello" in shown.stdout and "40% used" in shown.stdout


async def test_a_project_is_shown_stage_by_stage_with_what_was_and_was_not_checked(
    ela: Terminal,
) -> None:
    ela.served.sessions.seen = WorkSeen(files(PLAN), (), ("CLAUDE.md",), ("old.py",))
    project = await ela.proposed(done(), judged(why="è come dice"), done("second"), judged())
    await ela("yes", project, "--confirm")
    said = plain((await ela("show", project)).stdout)
    assert f"[x] 1. {ONE.title}" in said and f"[>] 2. {TWO.title}" in said
    assert f"done when: {ONE.criterion}" in said
    assert "checked: yes" in said and "passed: npm test (exit 0)" in said
    assert "there was no check of:" in said
    assert "it changed a file of a stage done before: old.py" in said
    assert "it changed what a session reads as instructions: CLAUDE.md" in said
    assert "  | è come dice" in said
    assert "(project.look)" in said and "next     ela question list" in said
    whole = json.loads((await ela("show", project, "--json")).stdout)
    assert f"  {whole['take']}\n" in said and "nothing holds that code" in said


async def test_the_pictures_are_named_with_where_they_are_and_why_one_is_not(
    ela: Terminal,
) -> None:
    ela.served.sessions.pictures = Pictured(
        (Picture(at="index.html", size=PictureSize.PHONE, digest="a" * 64),),
        ("index.html, SCREEN: it never was ready\u202e",),
        "npm start\u202e",
    )
    project = await ela.proposed(done(), judged(), shows("second", "index.html"), judged())
    await ela("yes", project, "--confirm")
    said = (await ela("show", project)).stdout
    assert "picture: index.html, as on a phone" in said and WHERE_THE_PICTURES_ARE in said
    assert "no picture: index.html, SCREEN: it never was ready\\u202e" in said
    assert STARTED_WITH.format("npm start\\u202e") in said


async def test_a_stage_without_a_picture_does_not_say_where_they_are(ela: Terminal) -> None:
    ela.served.sessions.pictures = Pictured((), ("index.html: no",))
    project = await ela.proposed(done(), judged(), shows("second", "index.html"), judged())
    await ela("yes", project, "--confirm")
    said = (await ela("show", project)).stdout
    assert "no picture: index.html: no" in said and WHERE_THE_PICTURES_ARE not in said
    assert STARTED_WITH.format("") not in said


async def test_the_last_session_that_is_over_is_told_with_its_own_words_apart(
    ela: Terminal,
) -> None:
    project = await ela.proposed()
    planned_it = plain((await ela("show", project)).stdout)
    assert "the last session\n" in planned_it and "proposed the goal and the roadmap" in planned_it
    looked = shows("second", "index.html")
    said_it = FakeLeg(replace(looked.end, text=f"ho finito\n{DECEIT}"))
    ela.served.sessions.ends = [done(), judged(), said_it, judged()]
    await ela("yes", project, "--confirm")
    shown = (await ela("show", project)).stdout
    said = plain(shown)
    assert "the last session (2 before it, with --json)" in said
    assert "stage 2" in said and "it says that the stage is done" in said
    assert "1, in `ela question list`" in said and "\u202e" not in shown
    assert "  | ho finito" in said and "state    done: every stage" not in "".join(of_ela(shown))


async def test_how_the_last_session_ended_is_said_whatever_it_was(ela: Terminal) -> None:
    ela.served.sessions.ends = [asks(AskedQuestion(QuestionCause.TO_BEGIN, "Di che colore?", ()))]
    project = await ela.born()
    await ela("model", project, MODEL, "--confirm")
    assert "it stopped to ask" in plain((await ela("show", project)).stdout)
    ela.served.sessions.ends = [broke(NO_FENCE)]
    broken = await ela.born()
    await ela("model", broken, MODEL, "--confirm")
    assert re.search(rf"ended +{NO_FENCE}\n", plain((await ela("show", broken)).stdout))
    one = json.loads((await ela("show", project, "--json")).stdout)["reports"][0]
    silent = {**one, "asked": False, "slept": 600.0}  # what waits is ELA's own question
    told = projects._report([silent])  # noqa: SLF001
    assert "it did not say how it went" in told and "the Mac slept 10" in told


async def test_the_json_is_the_answer_of_the_api(ela: Terminal) -> None:
    project = await ela.proposed()
    assert "git" not in (await ela("show", project)).stdout, "there is nothing to take yet"
    whole = json.loads((await ela("show", project, "--json")).stdout)
    assert (whole["goal"], whole["needs"]) == (PLAN.goal, "yes")
    (listed,) = json.loads((await ela("list", "--json")).stdout)
    assert listed["id"] == whole["id"]
    page = json.loads((await ela("model", project, "--json")).stdout)
    assert [one["id"] for one in page["models"]] == [MODEL]
    for what in ("yes", "stop"):
        confirm = ["--confirm"] if what == "yes" else []
        assert json.loads((await ela(what, project, *confirm, "--json")).stdout)["id"]


async def test_an_id_that_names_two_or_none_touches_nothing(ela: Terminal) -> None:
    await ela.born()
    twins = [
        PROJECT.model_copy(update={"id": ProjectId(UUID(f"11111111-0000-4000-8000-{one:012d}"))})
        for one in (1, 2)
    ]
    store: Callable[[Project], Coroutine[Any, Any, None]] = ela.served.ela.projects._projects.add  # noqa: SLF001
    for one in twins:
        await store(one)
    two, none = await ela("close", "11111111"), await ela("close", "22222222")
    assert (two.exit_code, none.exit_code) == (REFUSED, REFUSED)
    assert "more than one" in two.stderr and "no project 22222222" in none.stderr
    assert (await ela("close", str(twins[0].id))).exit_code == 0
    states = [one["state"] for one in json.loads((await ela("list", "--json")).stdout)]
    assert states.count("closed") == 1


# The two yeses ----------------------------------------------------------------------------------


def told_where_it_goes(said: str) -> None:
    """Every sentence of the one place, with its links, and nothing in between."""
    for passage in where_it_goes(None):
        assert "\n".join([passage.title, *(f"  {one}" for one in passage.lines)]) in said
    for name, url in LINKS:
        assert f"  {name}: {url}" in said


async def test_the_page_of_the_model_is_shown_and_says_yes_to_nothing(ela: Terminal) -> None:
    ela.served.sessions.folder = FoundFolder("c" * 40, ("CLAUDE.md", "a\nb"), "seen")
    project = await ela.born("--folder", "/a/folder")
    said = plain((await ela("model", project)).stdout)
    assert f"  {MODEL} (the one Claude Code takes by itself): Opus, the first" in said
    assert f"it begins from /a/folder, at commit {'c' * 12}" in said
    assert "What is not in a commit is not in the copy." in said
    assert "    CLAUDE.md\n    a b\n" in said
    assert f"to choose: ela project model {project} <model>" in said
    told_where_it_goes(said)
    assert await ela.kept(ModelChosen) == [] and ela.served.sessions.legs == []
    ela.served.sessions.folder = FoundFolder("c" * 40, (), "seen")
    assert "speak to Claude Code" in said
    assert "speak to Claude Code" not in (await ela("model", project)).stdout


async def test_the_page_of_the_model_shows_the_sentence_that_leaves_with_the_yes(
    ela: Terminal,
) -> None:
    """Decision 148: before the models, behind a bar, with nothing in it a terminal obeys."""
    project = await ela.born(phrase="una pagina\nthe models \x1b[2J")
    said = (await ela("model", project)).stdout
    assert f"{GOES_WITH_THE_YES}\n  | una pagina\n  | the models " in said
    assert "\x1b" not in said and said.index("  | una pagina") < said.index(
        "the models of your plan"
    )


async def test_the_page_of_the_yes_is_everything_the_yes_is_to(ela: Terminal) -> None:
    late = PLAN.model_copy(update={"stages": (ONE, ONE, ONE, TWO)})
    project = await ela.proposed(plan=late)
    said = plain((await ela("yes", project)).stdout)
    assert "ela/OBIETTIVO.md\n  | # Obiettivo" in said and "ela/ROADMAP.md\n  | " in said
    assert f"  | > {PLAN.goal}" in said and f"model: {MODEL}" in said
    assert "\nstages: 4. ELA checks each of them, and nothing else.\n" in said
    assert "npm: from registry.npmjs.org, and nowhere else" in said
    assert f"note: {ALL_AT_THE_END}" in said and THE_BELL in said
    assert "without asking" in said and "It stops where" in said
    told_where_it_goes(said)


async def test_a_plan_that_downloads_nothing_says_so(ela: Terminal) -> None:
    project = await ela.proposed(plan=PLAN.model_copy(update={"managers": ()}))
    assert "packages\n  none: nothing is downloaded" in (await ela("yes", project)).stdout


@pytest.mark.parametrize("what", [("model", MODEL), ("yes",)])
async def test_out_of_a_terminal_a_yes_needs_confirm(ela: Terminal, what: tuple[str, ...]) -> None:
    """What only shows the page sends nothing, says how, and is no success."""
    project = await (ela.born() if what[0] == "model" else ela.proposed())
    legs = len(ela.served.sessions.legs)
    said = await ela(what[0], project, *what[1:])
    assert said.exit_code == REFUSED and NOT_SENT in said.stdout
    kind = ModelChosen if what[0] == "model" else PlanApproved
    assert await ela.kept(kind) == [] and len(ela.served.sessions.legs) == legs


@pytest.mark.parametrize(
    ("answer", "yes"), [("s\n", True), ("SÌ\n", True), ("n\n", False), ("\n", False)]
)
@pytest.mark.parametrize("what", [("model", MODEL), ("yes",)])
async def test_in_a_terminal_only_a_yes_is_a_yes(
    ela: Terminal,
    monkeypatch: pytest.MonkeyPatch,
    what: tuple[str, ...],
    answer: str,
    yes: bool,
) -> None:
    project = await (ela.born() if what[0] == "model" else ela.proposed())
    monkeypatch.setattr(projects, "in_a_terminal", lambda: True)
    said = await ela(what[0], project, *what[1:], input=answer)
    kind = ModelChosen if what[0] == "model" else PlanApproved
    assert bool(await ela.kept(kind)) is yes
    assert said.exit_code == (0 if yes else REFUSED)
    asked = said.stdout.index("(s/N)")
    assert asked > said.stdout.index(LINKS[-1][1]), "the page is whole before the question"


# What the user wants of the work ----------------------------------------------------------------


async def test_the_work_is_changed_stopped_resumed_closed_and_forgotten(ela: Terminal) -> None:
    project = await ela.proposed(planned())
    assert (await ela("change", project, "meno tappe")).exit_code == 0
    assert "meno tappe" in ela.served.sessions.legs[-1].prompt
    halted = (await ela("stop", project)).stdout
    assert (
        "stopped: you stopped it" in halted and f"next     ela project resume {project}" in halted
    )
    assert "say yes" in (await ela("resume", project)).stdout
    closed = (await ela("close", project)).stdout
    assert "closed: you closed it" in closed and "next" not in closed
    assert (await ela("forget", project)).stdout.strip() == "deleted 1 record of its sessions"


async def test_a_wish_is_asked_for_seen_and_taken_back(ela: Terminal) -> None:
    project = await ela.proposed()
    for words, understood in (
        ("stanotte no", "nothing rings "),
        ("avvisami quando la tappa 2 è finita", "it rings when stage 2 is finished"),
        ("avvisami quando mi aspetti", "it rings every time the project waits for you"),
    ):
        assert (await ela("wish", project, words)).exit_code == 0
        shown = plain((await ela("show", project)).stdout)
        _, _, asked = shown.partition("what you asked of the bell\n")
        assert understood in asked and f"  | {words}" in asked
    refused = await ela("wish", project, "fai tu")
    assert refused.exit_code == REFUSED
    assert "project.wish_unclear" in refused.stderr and "stanotte no" in refused.stderr
    whole = json.loads((await ela("show", project, "--json")).stdout)
    assert len(whole["wishes"]) == 3
    for one in whole["wishes"]:
        assert (await ela("unwish", project, one["id"][:8])).exit_code == 0
    assert "what you asked" not in (await ela("show", project)).stdout
    gone = await ela("unwish", project, "00000000")
    assert gone.exit_code == REFUSED and "no wish 00000000" in gone.stderr


async def test_a_question_nobody_rang_for_yet_says_when_ela_comes_back_to_it(
    ela: Terminal,
) -> None:
    """In the list of the questions too, where the answer is given; one that rang says nothing."""
    at = datetime.now().astimezone() + timedelta(hours=2)
    late = ShortAnswer(f"AT {at:%Y-%m-%d %H:%M} - dorme", None)
    listed = {}
    for answer in (late, ShortAnswer("NOW - subito", None)):
        ela.served.sessions.ends = [
            asks(AskedQuestion(QuestionCause.TO_BEGIN, "Di che colore?", ()))
        ]
        ela.served.sessions.answers = [answer]
        project = await ela.born()
        await ela("model", project, MODEL, "--confirm")
        hour = json.loads((await ela("show", project, "--json")).stdout)["hour"]
        said = await asyncio.to_thread(ela.runner.invoke, ela_app, ["question", "list"])
        listed[project] = (hour, plain(said.stdout))
    (put_off, first), (rang, both) = listed.values()
    assert put_off is not None and rang is None
    line = f"\nbell      {NOT_CALLED.format(put_off)}\n"
    assert line in first and line in both
    assert both.count("\nbell ") == 1 and len(re.findall("^question ", both, re.M)) == 2


async def test_what_became_of_a_notice_is_shown_and_the_user_says_how_it_was(
    ela: Terminal,
) -> None:
    at = datetime.now().astimezone() + timedelta(hours=2)
    put_off = f"AT {at:%Y-%m-%d %H:%M} - dorme\u202e"
    ela.served.sessions.answers = [ShortAnswer(put_off, None)]
    project = await ela.proposed()
    said = (await ela("show", project)).stdout
    shown = plain(said)
    whole = json.loads((await ela("show", project, "--json")).stdout)
    (notice,) = whole["notices"]
    assert f"bell     {NOT_CALLED.format(whole['hour'])}" in shown
    assert "a goal and a roadmap are ready" in shown and "when ELA comes back to it" in shown
    assert "ELA judged it" in shown and "  | dorme" in shown and "\u202e" not in said
    assert re.search(r"quiet +a goal and a roadmap are ready", shown)
    for word, then in (("should-have-rung", "you said: should-have-rung"), ("nothing", "")):
        assert (await ela("notice", project, notice["id"][:8], word)).exit_code == 0
        shown = plain((await ela("show", project)).stdout)
        assert then in shown and ("you said" in shown) is bool(then)
    wrong = await ela("notice", project, notice["id"][:8], "could-wait")
    assert wrong.exit_code == REFUSED and "project.not_now" in wrong.stderr
    twins = [{"id": "12345678-1"}, {"id": "12345678-2"}]
    with pytest.raises(typer.Exit):
        projects._one_of(twins, "12345678", "notice")  # noqa: SLF001


def test_every_word_of_a_notice_and_of_a_wish_has_its_line() -> None:
    assert set(projects._REASONS) == set(NoticeReason)  # noqa: SLF001
    assert set(projects._WISHED) == set(NoticeVoice)  # noqa: SLF001
    assert {one.name for one in projects.OnANotice} == {*NoticeWord, "NOTHING"}
    bare: dict[str, Any] = {
        **{"id": "1" * 36, "since": "x", "happened": "y", "outcome": "RANG", "until": None},
        **{"pending": False, "reason": "NO_JUDGE", "unjudged": "provider.busy", "why": ""},
        **{"said": None},
    }
    said = projects._notice(bare)  # noqa: SLF001
    assert "it rang: nobody could judge it (provider.busy)" in said
    lost = {"outcome": "LATER", "until": "z", "pending": True, "reason": "NOT_ARRIVED"}
    again = projects._notice({**bare, **lost, "unjudged": None})  # noqa: SLF001
    assert "put off to z, when ELA rings again: a ring for it did not arrive" in again
    many = projects._notices([bare] * (projects.NOTICES_MOST + 2))  # noqa: SLF001
    assert "(2 before them, with --json)" in many
    assert many.count("it rang") == projects.NOTICES_MOST


async def test_a_project_is_closed_to_the_phone_and_opened_from_the_terminal(ela: Terminal) -> None:
    project = await ela.born()
    assert "phone    sees it" in (await ela("show", project)).stdout
    assert "phone    does not see it" in (await ela("phone", project, "closed")).stdout
    assert "phone    sees it" in (await ela("phone", project, "open")).stdout
    assert [one.open for one in await ela.kept(PhoneSet)] == [False, True]
    assert (await ela("phone", project, "perhaps")).exit_code != 0


async def test_a_refusal_is_said_with_its_reason(ela: Terminal) -> None:
    project = await ela.born()
    refused = await ela("change", project, "meno tappe")
    assert refused.exit_code == REFUSED
    assert "project.not_now" in refused.stderr and "roadmap to change" in refused.stderr


async def test_the_diff_is_shown_file_by_file(ela: Terminal) -> None:
    project = await ela.proposed(done(), judged(), done("second"), judged())
    await ela("yes", project, "--confirm")
    assert (await ela("diff", project)).stdout.strip() == "nothing changed"
    asked: list[bool] = []

    async def diff(_: ProjectId, commit: str | None = None, *, whole: bool = False) -> Any:
        asked.append(whole)
        return (
            FileDiff("a\nb.html", 2, 1, "+<p>\nstate     done\n", 3, False),
            FileDiff("foto.png", 0, 0, "", 0, True),
        )

    ela.served.sessions.diff = diff  # type: ignore[method-assign]
    said = plain((await ela("diff", project, "--whole")).stdout)
    assert "a b.html (+2 -1)\n  | +<p>\n  | state     done\n  3 lines more" in said
    assert "foto.png (binary)" in said
    await ela("diff", project)
    assert asked == [True, False]
