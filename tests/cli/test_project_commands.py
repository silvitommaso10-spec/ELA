"""``ela project`` (M14.7, ADR 0084 §7), against the real API of an ELA whose sessions are the
fake's: a page is shown whole before each of the two yeses, a yes is said by a person, and what a
session or a file says never looks like ELA."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator, Callable, Coroutine
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from click.testing import Result
from typer.testing import CliRunner

from ela.api.projects import ALL_AT_THE_END
from ela.cli import client, projects
from ela.cli.app import app as ela_app
from ela.cli.errors import REFUSED
from ela.cli.projects import NO_BELL, NOT_SENT, NOTHING, WHERE_THE_PICTURES_ARE
from ela.domain import (
    ModelChosen,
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
        said = await asyncio.to_thread(
            self.runner.invoke, ela_app, ["project", *arguments], input=input
        )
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


async def test_a_new_project_says_what_comes_next_and_that_nothing_rings(ela: Terminal) -> None:
    assert (await ela("list")).stdout.strip() == NOTHING
    said = await ela("new", PHRASE)
    (project,) = await ela.served.ela.projects.all()
    short = str(project.project.id)[:8]
    assert said.exit_code == 0
    assert "waits for you: choose its model" in said.stdout
    assert f"next     ela project model {short}" in said.stdout
    assert NO_BELL in said.stdout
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
    )
    project = await ela.proposed(done(), judged(), shows("second", "index.html"), judged())
    await ela("yes", project, "--confirm")
    said = (await ela("show", project)).stdout
    assert "picture: index.html, as on a phone" in said and WHERE_THE_PICTURES_ARE in said
    assert "no picture: index.html, SCREEN: it never was ready\\u202e" in said


async def test_a_stage_without_a_picture_does_not_say_where_they_are(ela: Terminal) -> None:
    ela.served.sessions.pictures = Pictured((), ("index.html: no",))
    project = await ela.proposed(done(), judged(), shows("second", "index.html"), judged())
    await ela("yes", project, "--confirm")
    said = (await ela("show", project)).stdout
    assert "no picture: index.html: no" in said and WHERE_THE_PICTURES_ARE not in said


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
    silent = {**one, "to_choose": [], "slept": 600.0}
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


async def test_the_page_of_the_yes_is_everything_the_yes_is_to(ela: Terminal) -> None:
    late = PLAN.model_copy(update={"stages": (ONE, ONE, ONE, TWO)})
    project = await ela.proposed(plan=late)
    said = plain((await ela("yes", project)).stdout)
    assert "ela/OBIETTIVO.md\n  | # Obiettivo" in said and "ela/ROADMAP.md\n  | " in said
    assert f"  | > {PLAN.goal}" in said and f"model: {MODEL}" in said
    assert "\nstages: 4. ELA checks each of them, and nothing else.\n" in said
    assert "npm: from registry.npmjs.org, and nowhere else" in said
    assert f"note: {ALL_AT_THE_END}" in said and NO_BELL in said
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
    project = await ela.born()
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
