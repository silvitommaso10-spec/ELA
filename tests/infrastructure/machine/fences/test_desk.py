"""What a session hands over with ELA's tools, trade by trade (M14.7, ADR 0084 §3)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from uuid import uuid4

import pytest

from ela.domain import (
    LINE_CHARS,
    LOOKS_MOST,
    TO_GITHUB,
    LegTrade,
    ProjectId,
    ProjectPlan,
    ProjectStage,
    QuestionCause,
    SessionChoice,
)
from ela.infrastructure.machine.fences import desk as module
from ela.infrastructure.machine.fences.desk import (
    NOT_RECORDED,
    RECORDED,
    Desk,
    chosen,
    judged,
)
from ela.infrastructure.machine.fences.gestures import Shown
from ela.ports import AskedQuestion, ProjectLeg, Verdict

STAGE = {"title": "The page", "does": "It writes the page.", "criterion": "The page opens."}
PLAN = {"goal": "A page.", "stages": [STAGE]}
FIRST = ProjectStage(title="Before", does="It began.", criterion="There is a repository.")


class Table:
    def __init__(
        self,
        trade: LegTrade,
        *kept: ProjectStage,
        left: str = "",
        pages: tuple[str, ...] = (),
    ) -> None:
        self.asked: list[AskedQuestion] = []
        self.left = left
        leg = ProjectLeg(
            ProjectId(uuid4()), "begin", "", "opus", trade=trade, kept=kept, pages=pages
        )
        self.asked_to_see: list[tuple[str, ...]] = []
        self.sees: Shown | str = Shown(("index.html",), None)
        self.desk = Desk(leg, self.keep, self.uncommitted, self.shows)
        self.desk.named("s-1")

    async def keep(self, session: str, one: AskedQuestion) -> None:
        if one.text == "lose it":
            raise OSError
        self.asked.append(one)

    async def uncommitted(self) -> str:
        return self.left

    async def shows(self, looks: Sequence[str]) -> Shown | str:
        self.asked_to_see.append(tuple(looks))
        return self.sees

    async def take(self, name: str, **arguments: Any) -> str:
        return await self.desk.take(name, arguments)


def test_every_trade_has_its_own_tools_and_no_other() -> None:
    of_a_session = set(LegTrade) - TO_GITHUB
    names = {trade: [one.name for one in Table(trade).desk.tools] for trade in of_a_session}
    assert names == {
        LegTrade.PLAN: ["ask", "propose"],
        LegTrade.WORK: ["ask", "chose", "done"],
        LegTrade.CHECK: ["verdict"],
    }


# --- the goal and the roadmap ------------------------------------------------------------------


async def test_a_roadmap_is_handed_over_and_the_turn_ends() -> None:
    table = Table(LegTrade.PLAN)
    assert not table.desk.over()
    stages = [
        {**STAGE, "tests": " npm test ", "pages": ["the\nhome"], "after": []},
        {**STAGE, "title": "Two\u200b\nlines", "tests": " ", "after": [1]},
    ]
    said = await table.take("propose", goal="A page.\x1b", stages=stages, managers=["npm", "npm"])
    assert said.startswith("Handed over")
    assert table.desk.over()
    assert table.desk.plan == ProjectPlan(
        goal="A page.",
        managers=("npm",),
        stages=(
            ProjectStage(**{**STAGE, "tests": "npm test", "pages": ("the home",)}),
            ProjectStage(**{**STAGE, "title": "Two lines", "after": (1,)}),
        ),
    )


NOT_A_ROADMAP = {
    "no criterion": ({"stages": [STAGE, {**STAGE, "criterion": " "}]}, "stage 2, criterion:"),
    "no goal": ({"goal": ""}, "goal:"),
    "no stage": ({"stages": []}, "stages:"),
    "stages that are none": ({"stages": "one"}, "stages:"),
    "a stage that is a word": ({"stages": ["one"]}, "stage 1:"),
    "it needs what comes after": ({"stages": [{**STAGE, "after": [1]}]}, "does not come before"),
    "too long": ({"stages": [{**STAGE, "does": "x" * 9_000}]}, "stage 1, does:"),
    "another manager": ({"managers": ["brew"]}, "`managers` are among npm, pip, and not brew"),
}


@pytest.mark.parametrize("name", NOT_A_ROADMAP)
async def test_what_is_not_a_roadmap_is_refused_with_its_reason(name: str) -> None:
    changed, why = NOT_A_ROADMAP[name]
    table = Table(LegTrade.PLAN)
    said = await table.take("propose", **{**PLAN, **changed})
    assert said.startswith("not proposed: ") and why in said
    assert "xxx" not in said and table.desk.plan is None and not table.desk.over()


async def test_the_stages_that_are_done_stay_as_they_are_and_come_first() -> None:
    table = Table(LegTrade.PLAN, FIRST)
    await table.take("propose", goal="A page.", stages=[{**STAGE, "after": [1]}])
    plan = table.desk.plan
    assert plan is not None
    assert plan.stages == (FIRST, ProjectStage(**{**STAGE, "after": (1,)}))
    await table.take("propose", goal="It is enough.", stages=[])
    assert table.desk.plan == ProjectPlan(goal="It is enough.", stages=(FIRST,))


async def test_what_is_proposed_beside_a_question_waits_for_the_answer() -> None:
    table = Table(LegTrade.PLAN)
    await table.take("propose", **PLAN)
    assert await table.take("ask", question="For whom?") == RECORDED
    assert table.asked == [AskedQuestion(QuestionCause.TO_BEGIN, "For whom?", ())]
    assert table.desk.over() and table.desk.plan is None


# --- the work ----------------------------------------------------------------------------------


async def test_what_a_session_chose_is_written_and_its_work_goes_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(module, "CHOICES_KEPT", 1)
    table = Table(LegTrade.WORK)
    assert await table.take("chose", what="A\nlist", why="It is short.") == "written"
    assert await table.take("chose", what="Another", why="") == "not written: there are enough"
    assert table.desk.choices == [SessionChoice(what="A list", why="It is short.")]
    assert not table.desk.over()
    assert str(chosen({"why": "because"})).startswith("not written: what:")


async def test_a_stage_is_done_when_everything_is_in_a_commit() -> None:
    table = Table(LegTrade.WORK, left="exit 0\n?? a.txt")
    assert (await table.take("done", did="I wrote it.")).endswith("?? a.txt")
    assert await table.take("done", did=" ") == "not done: say what you did"
    assert table.desk.did is None and not table.desk.over()
    table.left = ""
    assert await table.take("done", did="I wrote it.") == "Heard. ELA checks it now."
    assert table.desk.did == "I wrote it." and table.desk.over()


async def test_a_stage_with_something_to_look_at_is_done_when_it_says_where() -> None:
    """ELA takes the pictures there: what does not lead anywhere is said now, to who wrote it."""
    table = Table(LegTrade.WORK, pages=("the\u200b home", "the list"))
    for nothing in ({}, {"look": []}, {"look": " "}, {"look": ["", "\n"]}):
        said = await table.take("done", did="I wrote it.", **nothing)
        assert said.startswith("not done yet: this stage has something one looks at, and `look` ")
        assert said.endswith("What one looks at in this stage: the\u200b home, the list")
    many = {"look": [f"{one}.html" for one in range(LOOKS_MOST + 1)]}
    for too_much in (many, {"look": ["x" * (LINE_CHARS + 1)]}):
        assert "places at most" in await table.take("done", did="I wrote it.", **too_much)
    assert table.asked_to_see == [] and not table.desk.over()
    table.sees = "gone.html is not a file of your last commit"
    said = await table.take("done", did="I wrote it.", look=["gone.html"])
    assert said.startswith("not done yet: gone.html is not a file of your last commit. What one")
    assert table.desk.did is None and table.desk.shown == Shown((), None)
    table.sees = Shown(("/", "a.html"), "npm start")
    said = await table.take("done", did="I wrote it.", look=[" / ", "a.html\n", "/"])
    assert said == "Heard. ELA checks it now."
    assert table.asked_to_see[-1] == ("/", "a.html")
    assert table.desk.shown == table.sees and table.desk.over()


async def test_a_stage_with_nothing_to_look_at_is_not_asked_where() -> None:
    table = Table(LegTrade.WORK)
    assert (
        await table.take("done", did="It counts.", look=["a.html"]) == "Heard. ELA checks it now."
    )
    assert table.asked_to_see == [] and table.desk.shown == Shown((), None)


@pytest.mark.parametrize(("question", "said"), [("A key?", RECORDED), ("lose it", NOT_RECORDED)])
async def test_a_stage_with_a_question_is_not_done(question: str, said: str) -> None:
    table = Table(LegTrade.WORK)
    await table.take("done", did="I wrote it.")
    assert await table.take("ask", cause="outside_needed", question=question) == said
    assert table.desk.did is None and table.desk.over()


# --- the check ---------------------------------------------------------------------------------


@pytest.mark.parametrize("passed", [None, False, "true", 1, "yes"])
def test_only_the_word_true_is_a_yes(passed: object) -> None:
    assert judged({"passed": passed, "why": "It does."}) == Verdict(False, "It does.")


@pytest.mark.parametrize("broken", [[2], [True], ["two"], 2])
def test_a_stage_of_before_that_is_broken_is_a_no(broken: object) -> None:
    verdict = judged({"passed": True, "why": "It does.", "broken": broken})
    assert isinstance(verdict, Verdict) and not verdict.passed
    assert verdict.broken == ((2,) if broken == [2] else ())


async def test_a_no_is_not_taken_back() -> None:
    table = Table(LegTrade.CHECK)
    assert await table.take("verdict", passed=True) == "not heard: say why"
    assert not table.desk.over()
    await table.take("verdict", passed=True, why="It does.", broken=[])
    assert table.desk.verdict == Verdict(True, "It does.") and table.desk.over()
    await table.take("verdict", passed=False, why="It does not.")
    await table.take("verdict", passed=True, why="It does.")
    assert table.desk.verdict == Verdict(False, "It does not.")
