"""``github.push``, ``github.pull_request`` and ``github.checks`` (§24, §29; M14.7, ADR 0085).

**A tool here says three places and nothing else**: which project, which repository, which branch.
What leaves, and whether anything does, is read by the room of the projects from the facts of that
project and from GitHub (:class:`~ela.ports.ProjectWork`); a step that names another place than the
one the work goes to is refused, before a question and after a yes.

**The yes is to what the question said**: the room is handed what was named, and does nothing if it
finds something else. Under a policy nobody was asked, and the room refuses what no policy is enough
for: the executor asked the same thing before it spent the use, and this is the second defence.
"""

from __future__ import annotations

from typing import ClassVar, Final

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    JsonMapping,
    PermissionDecision,
    TaskId,
)
from ela.permissions.capabilities import (
    GITHUB_CHECKS,
    GITHUB_PULL_REQUEST,
    GITHUB_PUSH,
    of_github_place,
)
from ela.ports import (
    PROJECT_CODES,
    Agreed,
    Clock,
    IdGenerator,
    ProjectWork,
    Prospect,
    StopPoint,
    Target,
    TaskStop,
)
from ela.tools.base import ARGUMENTS_INVALID, Outcome, Tool, under_a_policy
from ela.tools.projects import BEGINS, ended_as

__all__ = ["GITHUB_TRADES", "REPOSITORY", "TOOL_NAMES", "GitHubTool"]

GITHUB_TRADES: Final = (GITHUB_PUSH, GITHUB_PULL_REQUEST, GITHUB_CHECKS)
"""The three capabilities, in the order a stage meets them. There is none that merges."""
TOOL_NAMES: Final = {
    GITHUB_PUSH: "github-push",
    GITHUB_PULL_REQUEST: "github-pull-request",
    GITHUB_CHECKS: "github-checks",
}
REPOSITORY: Final = "repository"
"""What the tool calls the target of its question."""


class GitHubTool(Tool):
    """One gesture of ELA's on GitHub, which is one leg of a project."""

    error_codes: ClassVar[frozenset[str]] = frozenset({ARGUMENTS_INVALID}) | PROJECT_CODES
    output_keys: ClassVar[frozenset[str]] = frozenset({"project", "leg", "asked"})
    audit_numbers: ClassVar[frozenset[str]] = frozenset({"leg", "asked"})
    idempotent: ClassVar[bool] = False
    """A leg run twice is two legs."""
    relocatable: ClassVar[bool] = False
    """The archive and the key are of this Mac."""
    under_the_root: ClassVar[bool] = False
    stop_point: ClassVar[StopPoint] = StopPoint(here=BEGINS, on_a_node=None)

    def __init__(
        self, capability: CapabilityId, work: ProjectWork, clock: Clock, ids: IdGenerator
    ) -> None:
        super().__init__(capability, clock, ids, name=TOOL_NAMES[capability])
        self._work = work

    async def prospect(self, arguments: JsonMapping, task: TaskId | None = None) -> Prospect:
        """What would leave, and for where: read of the archive and of GitHub, now."""
        place = of_github_place(arguments)
        if place is None:
            return Prospect(refusal=self._invalid())
        if self.capability_id == GITHUB_CHECKS:
            return Prospect()  # it reads, and nobody is asked
        project, repository, branch = place
        yes = Agreed(repository, branch, task=task)
        found = await self._work.sending(project, self.capability_id, yes)
        if isinstance(found, ErrorMetadata):
            return Prospect(refusal=self._of(found))
        there = f"github.com/{found.repository}, the branch {found.branch}"
        return Prospect(
            target=Target(resolved=there, exists=True, does=found.does, label=REPOSITORY),
            beyond=found.beyond,
            named=found.bound(),
        )

    async def prospect_place(self, place: str, values: tuple[str, ...] = ()) -> Prospect:
        """Whether the work of a project may go where a policy says: ``place`` is the project, and
        ``values`` its repository and its branch, because none of the three is without the rest."""
        named = dict(zip(("project", "repository", "branch"), (place, *values), strict=False))
        found = of_github_place(named) if len(values) == 2 else None
        if found is None:
            return Prospect(refusal=self._invalid())
        project, repository, branch = found
        wrong = await self._work.may_go(project, Agreed(repository, branch))
        return Prospect(refusal=None if wrong is None else self._of(wrong))

    async def _run(self, arguments: JsonMapping, stop: TaskStop) -> Outcome:
        """Never the way in: what the user was asked comes with the decision."""
        return Outcome({}, ARGUMENTS_INVALID, "nothing goes to GitHub without its decision")

    async def _decided(
        self,
        decision: PermissionDecision,
        arguments: JsonMapping,
        stop: TaskStop,
        named: JsonMapping,
        sites: tuple[str, ...] | None = None,
    ) -> Outcome:
        place = of_github_place(arguments)
        await stop.asked(BEGINS)
        if place is None:
            return Outcome({}, ARGUMENTS_INVALID, self._invalid().message)
        project, repository, branch = place
        asked = not (under_a_policy(decision) or self.capability_id == GITHUB_CHECKS)
        stop.listen(BEGINS)
        yes = Agreed(repository, branch, named if asked else None, decision.task_id)
        return ended_as(project, await self._work.leg(project, self.capability_id, stop, yes))

    def _invalid(self) -> ErrorMetadata:
        return ErrorMetadata(
            code=ARGUMENTS_INVALID,
            message=f"the arguments of {self.capability_id} are not a project, its repository and "
            "its branch",
            tool_name=self.name,
        )

    def _of(self, error: ErrorMetadata) -> ErrorMetadata:
        return error.model_copy(update={"tool_name": self.name})
