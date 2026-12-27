"""``github.push``, ``github.pull_request`` and ``github.checks`` (M14.7, ADR 0085 §2, §4): a tool
names three places and nothing else, asks before the question what would leave, and hands the room
what the user was asked."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    AuthorizationId,
    CapabilityId,
    ErrorMetadata,
    ExecutionResult,
    ExecutionStatus,
    LegEnded,
    PermissionDecision,
    ProjectId,
)
from ela.permissions import (
    InvalidArgumentsError,
    github_checks,
    github_place,
    github_pull_request,
    github_push,
    of_github_place,
    validate_arguments,
)
from ela.permissions.capabilities import GITHUB_CHECKS, GITHUB_PULL_REQUEST, GITHUB_PUSH
from ela.ports import (
    BRANCH_MOVED,
    GITHUB_REFUSED,
    PROJECT_NOT_NOW,
    Agreed,
    JsonMapping,
    Sending,
    ToolStopped,
)
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeProjectWork, FakeStop
from ela.tools.base import ARGUMENTS_INVALID
from ela.tools.github import GITHUB_TRADES, REPOSITORY, GitHubTool
from ela.tools.projects import BEGINS, PROJECT_NOT_WRITTEN, PROJECT_WRITTEN, ProjectVerifier
from tests.tools.support import allowed

PROJECT = ProjectId(UUID("0c10e830-1f75-4a97-9d94-405d2c5f1ec5"))
BRANCH = f"ela/{PROJECT}"
PLACE = github_place(PROJECT, "me/page", BRANCH)
WOULD = Sending("me/page", True, BRANCH, "a" * 40, "sends 2 commits", 2, 1, "b" * 40, "b" * 40)
SPECS = {GITHUB_PUSH: github_push, GITHUB_PULL_REQUEST: github_pull_request}
ASKS = tuple(SPECS)
TASK = allowed(GITHUB_PUSH).task_id


def tool(capability: CapabilityId, work: FakeProjectWork) -> GitHubTool:
    return GitHubTool(capability, work, FakeClock(), FakeIdGenerator())


def under(capability: CapabilityId, *, policy: bool) -> PermissionDecision:
    said = allowed(capability)
    if not policy:
        return said
    grant = AuthorizationId(UUID(int=9))
    return said.model_copy(update={"authorization_id": grant, "approval_id": None})


async def ran(
    capability: CapabilityId,
    work: FakeProjectWork,
    *,
    arguments: JsonMapping = PLACE,
    policy: bool = False,
    named: JsonMapping | None = None,
    stop: FakeStop | None = None,
) -> ExecutionResult:
    decision = under(capability, policy=policy)
    return await tool(capability, work).execute(decision, arguments, stop or FakeStop(), named)


@pytest.mark.parametrize("capability", ASKS)
async def test_the_room_is_told_what_the_user_was_asked(capability: CapabilityId) -> None:
    work, stop = FakeProjectWork(LegEnded(number=3, done=True)), FakeStop()
    result = await ran(capability, work, named=WOULD.bound(), stop=stop)
    assert result.status is ExecutionStatus.SUCCEEDED
    assert dict(result.output) == {"project": str(PROJECT), "leg": 3, "asked": 0}
    assert work.legs == [(PROJECT, capability)]
    assert work.yeses == [Agreed("me/page", BRANCH, WOULD.bound(), TASK)]
    assert stop.asked_at == stop.listened == [BEGINS]


@pytest.mark.parametrize("capability", ASKS)
async def test_a_yes_that_names_nothing_is_not_taken_for_a_policy(capability: CapabilityId) -> None:
    work = FakeProjectWork()
    await ran(capability, work, named=None)
    assert work.yeses == [Agreed("me/page", BRANCH, {}, TASK)]
    await ran(capability, work, policy=True, named=None)
    assert work.yeses[1] == Agreed("me/page", BRANCH, None, TASK)


async def test_the_checks_ask_nobody() -> None:
    work = FakeProjectWork()
    assert (await tool(GITHUB_CHECKS, work).prospect(PLACE)).refusal is None
    assert work.looked == []
    await ran(GITHUB_CHECKS, work)
    assert work.yeses == [Agreed("me/page", BRANCH, None, TASK)]


async def test_the_question_is_made_of_what_would_leave() -> None:
    work = FakeProjectWork()
    work.would = WOULD
    seen = await tool(GITHUB_PUSH, work).prospect(PLACE, TASK)
    assert work.looked == [(PROJECT, GITHUB_PUSH, Agreed("me/page", BRANCH, task=TASK))]
    assert seen.target is not None and seen.beyond is None and seen.refusal is None
    assert (seen.target.resolved, seen.target.does, seen.target.label) == (
        f"github.com/me/page, the branch {BRANCH}",
        "sends 2 commits",
        REPOSITORY,
    )
    assert seen.named == WOULD.bound()
    assert await tool(GITHUB_PUSH, work).prospect_covered(PLACE) == seen


async def test_why_a_policy_is_not_enough_is_said_and_a_refusal_wears_the_tool_s_name() -> None:
    work = FakeProjectWork()
    work.would = Sending("me/page", False, BRANCH, "a" * 40, "sends", beyond="it is public")
    assert (await tool(GITHUB_PUSH, work).prospect(PLACE)).beyond == "it is public"
    work.would = ErrorMetadata(code=BRANCH_MOVED, message="it moved")
    refusal = (await tool(GITHUB_PUSH, work).prospect(PLACE)).refusal
    assert refusal is not None
    assert (refusal.code, refusal.tool_name) == (BRANCH_MOVED, "github-push")


async def test_a_policy_is_born_for_one_place_whole() -> None:
    work, first = FakeProjectWork(), str(PLACE["project"])
    others = (str(PLACE["repository"]), BRANCH)
    this = tool(GITHUB_PUSH, work)
    assert (await this.prospect_place(first, others)).refusal is None
    assert work.looked == [(PROJECT, None, Agreed("me/page", BRANCH))]
    work.may = ErrorMetadata(code=GITHUB_REFUSED, message="it is public")
    refusal = (await this.prospect_place(first, others)).refusal
    assert refusal is not None and refusal.code == GITHUB_REFUSED
    for place, values in (
        (first, ()),
        (first, others[:1]),
        ("projects", others),
        (first, ("a",) * 3),
    ):
        refusal = (await this.prospect_place(place, values)).refusal
        assert refusal is not None and refusal.code == ARGUMENTS_INVALID
    assert len(work.looked) == 2


@pytest.mark.parametrize("capability", GITHUB_TRADES)
async def test_a_task_that_was_stopped_sends_nothing(capability: CapabilityId) -> None:
    work = FakeProjectWork()
    with pytest.raises(ToolStopped):
        await ran(capability, work, stop=FakeStop(stopped=True))
    assert work.legs == []


async def test_a_leg_that_does_not_come_next_and_one_that_ended_badly() -> None:
    no = ErrorMetadata(code=PROJECT_NOT_NOW, message="not its turn")
    result = await ran(GITHUB_PUSH, FakeProjectWork(no))
    assert result.error is not None and result.error.code == PROJECT_NOT_NOW
    bad = LegEnded(number=4, code=GITHUB_REFUSED, message="nel file dei conti")
    result = await ran(GITHUB_PUSH, FakeProjectWork(bad))
    assert result.error is not None and result.error.code == GITHUB_REFUSED
    assert "conti" not in result.model_dump_json() and "leg 4" in result.error.message


WRONG: list[dict[str, Any]] = [
    {},
    {**PLACE, "branch": "main"},
    {**PLACE, "branch": "refs/heads/main"},
    {**PLACE, "branch": f"ela/{PROJECT}/../main"},
    {**PLACE, "branch": f"{BRANCH}\n"},
    {**PLACE, "branch": f"+{BRANCH}"},
    {**PLACE, "repository": "github.com/me/page\n"},
    {**PLACE, "project": f"projects/{PROJECT}\n"},
    {**PLACE, "repository": "me/page"},
    {**PLACE, "repository": "github.com/me/page/extra"},
    {**PLACE, "repository": "github.com.evil/me/page"},
    {**PLACE, "repository": "https://github.com/me/page"},
    {**PLACE, "repository": "github.com/--upload-pack=x/page"},
    {**PLACE, "project": str(PROJECT)},
    {**PLACE, "project": 7},
    {name: value for name, value in PLACE.items() if name != "repository"},
]


@pytest.mark.parametrize("arguments", WRONG)
@pytest.mark.parametrize("capability", GITHUB_TRADES)
async def test_what_is_not_the_three_places_reaches_nobody(
    capability: CapabilityId, arguments: dict[str, Any]
) -> None:
    """The catalogue refuses it, and the tool does again: it never trusts its caller."""
    work = FakeProjectWork()
    spec = {**SPECS, GITHUB_CHECKS: github_checks}[capability]()
    with pytest.raises(InvalidArgumentsError):
        validate_arguments(spec, arguments)
    assert of_github_place(arguments) is None
    result = await ran(capability, work, arguments=arguments)
    assert result.error is not None and result.error.code == ARGUMENTS_INVALID
    refusal = (await tool(capability, work).prospect(arguments)).refusal
    assert refusal is not None and refusal.code == ARGUMENTS_INVALID
    assert work.legs == [] and work.looked == []


async def test_without_its_decision_nothing_goes() -> None:
    outcome = await tool(GITHUB_PUSH, FakeProjectWork())._run(PLACE, FakeStop())  # noqa: SLF001
    assert outcome.code == ARGUMENTS_INVALID


@pytest.mark.parametrize("capability", GITHUB_TRADES)
async def test_the_verifier_looks_for_the_fact_of_the_leg(capability: CapabilityId) -> None:
    work = FakeProjectWork(LegEnded(number=2, done=True))
    result = await ran(capability, work)
    verifier = ProjectVerifier(capability, work)
    assert await verifier.verify((PROJECT_WRITTEN,), PLACE, result) == ()
    work.facts.clear()
    (failure,) = await verifier.verify((PROJECT_WRITTEN,), PLACE, result)
    assert failure.code == PROJECT_NOT_WRITTEN
