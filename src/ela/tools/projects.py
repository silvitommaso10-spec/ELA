"""``project.plan``, ``project.work`` and ``project.check`` (§24, LOW; M14.7, ADR 0084).

The work on a project is done by sessions of Claude Code, one leg at a time, and every leg is a step
with its own decision of the Guardian. **A tool here says which project and nothing else**: what the
leg is of, with which model, on which commit and under which yes is read by the room of the projects
in the facts of that project (:class:`~ela.ports.ProjectWork`), and a leg that does not come next is
refused. So a plan nobody should have written starts nothing.

How a leg ended is a fact of the project, with its reason; the result names the project, the leg and
how many questions it left, and the audit gets the numbers only: never a word of a session.
"""

from __future__ import annotations

from typing import ClassVar, Final
from uuid import UUID

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    ExecutionResult,
    JsonMapping,
    LegEnded,
    PermissionDecision,
    ProjectId,
)
from ela.permissions.capabilities import PROJECT_CHECK, PROJECT_PLAN, PROJECT_WORK
from ela.ports import PROJECT_CODES, Clock, IdGenerator, ProjectWork, StopPoint, TaskStop
from ela.tools.base import ARGUMENTS_INVALID, Outcome, Tool
from ela.tools.verify import COMMON_FAILURE_CODES, VERIFICATION_ARGUMENTS_INVALID, Verifier

__all__ = [
    "BEGINS",
    "PROJECT_ALIVE",
    "PROJECT_NOT_WRITTEN",
    "PROJECT_NOTHING_LEFT",
    "PROJECT_WRITTEN",
    "TOOL_NAMES",
    "VERIFIER_NAMES",
    "ProjectTool",
    "ProjectVerifier",
    "PROJECT_TRADES",
]

BEGINS: Final = "the beginning of the leg"

PROJECT_WRITTEN: Final = "project.written"
"""What the result says happened is a fact of the project: the project itself, or how the leg
ended."""
PROJECT_NOTHING_LEFT: Final = "project.nothing_left"
"""The kernel knows of no process of the project."""
PROJECT_NOT_WRITTEN: Final = "project.not_written"
PROJECT_ALIVE: Final = "project.left_running"

PROJECT_TRADES: Final = (PROJECT_PLAN, PROJECT_WORK, PROJECT_CHECK)
"""The three capabilities, in the order a project meets them."""
TOOL_NAMES: Final = {
    PROJECT_PLAN: "project-plan",
    PROJECT_WORK: "project-work",
    PROJECT_CHECK: "project-check",
}
VERIFIER_NAMES: Final = {one: f"{name}-verifier" for one, name in TOOL_NAMES.items()}


class ProjectTool(Tool):
    """One leg of the work on a project; or, for ``project.plan``, a project from a sentence."""

    error_codes: ClassVar[frozenset[str]] = frozenset({ARGUMENTS_INVALID}) | PROJECT_CODES
    output_keys: ClassVar[frozenset[str]] = frozenset({"project", "leg", "asked"})
    audit_numbers: ClassVar[frozenset[str]] = frozenset({"leg", "asked"})
    idempotent: ClassVar[bool] = False
    """A leg run twice is two legs, and each consumes the user's plan."""
    relocatable: ClassVar[bool] = False
    """The copy, the fence and the login are of this Mac."""
    under_the_root: ClassVar[bool] = False
    stop_point: ClassVar[StopPoint] = StopPoint(here=BEGINS, on_a_node=None)

    def __init__(
        self, capability: CapabilityId, work: ProjectWork, clock: Clock, ids: IdGenerator
    ) -> None:
        super().__init__(capability, clock, ids, name=TOOL_NAMES[capability])
        self._work = work

    async def _run(self, arguments: JsonMapping, stop: TaskStop) -> Outcome:
        """Never the way in: a project is born of a step, which only the decision names."""
        return Outcome({}, ARGUMENTS_INVALID, "a project goes on only with its decision")

    async def _decided(
        self,
        decision: PermissionDecision,
        arguments: JsonMapping,
        stop: TaskStop,
        named: JsonMapping,
        sites: tuple[str, ...] | None = None,
    ) -> Outcome:
        project = _project(arguments.get("project"))
        await stop.asked(BEGINS)
        if project is None:
            return await self._born(decision, arguments, stop)
        stop.listen(BEGINS)
        ended = await self._work.leg(project, self.capability_id, stop)
        if isinstance(ended, ErrorMetadata):
            return Outcome({}, ended.code, ended.message)
        output = _output(project, ended)
        if ended.code is not None:
            # Why is a fact of the project, and may name what is in it: it does not go where the
            # audit does.
            said = f"leg {ended.number} ended with {ended.code}: the project says why"
            return Outcome(output, ended.code, said)
        return Outcome(output)

    async def _born(
        self, decision: PermissionDecision, arguments: JsonMapping, stop: TaskStop
    ) -> Outcome:
        phrase, folder = arguments.get("phrase"), arguments.get("folder")
        task, step = decision.task_id, decision.step_id
        if (
            self.capability_id != PROJECT_PLAN
            or "project" in arguments
            or not isinstance(phrase, str)
            or not phrase
            or not isinstance(folder, str | None)
            or task is None
            or step is None
        ):
            return Outcome(
                {}, ARGUMENTS_INVALID, f"the arguments of {self.capability_id} are not valid"
            )
        stop.listen(BEGINS)
        project = await self._work.born(task, step, phrase, folder)
        return Outcome({"project": str(project), "leg": None, "asked": None})


class ProjectVerifier(Verifier):
    """What a leg left behind, checked against the facts and the kernel (§20, §63).

    **It never says the work is good**: that is what ``project.check`` is for, and its answer is a
    fact of the project."""

    under_the_root: ClassVar[bool] = False
    reads_the_machine: ClassVar[bool] = True
    """The kernel's list of processes."""
    conditions: ClassVar[frozenset[str]] = frozenset({PROJECT_WRITTEN, PROJECT_NOTHING_LEFT})
    failure_codes: ClassVar[frozenset[str]] = COMMON_FAILURE_CODES | {
        PROJECT_NOT_WRITTEN,
        PROJECT_ALIVE,
    }

    def __init__(self, capability: CapabilityId, work: ProjectWork) -> None:
        super().__init__(capability, name=VERIFIER_NAMES[capability])
        self._work = work

    async def _check(
        self, condition: str, arguments: JsonMapping, result: ExecutionResult
    ) -> ErrorMetadata | None:
        output = result.output or {}
        project, leg = _project(output.get("project")), output.get("leg")
        if project is None or not (leg is None or type(leg) is int):
            message = "the result names no project"
            return self._failure(
                condition, VERIFICATION_ARGUMENTS_INVALID, message, retryable=False
            )
        if condition == PROJECT_WRITTEN:
            if await self._work.written(project, leg):
                return None
            message = "what the result says happened is not a fact of the project"
            return self._failure(condition, PROJECT_NOT_WRITTEN, message, retryable=False)
        if not await self._work.running(project):
            return None
        message = "a process of the project is still running"
        return self._failure(condition, PROJECT_ALIVE, message, retryable=False)


def _project(named: object) -> ProjectId | None:
    """The project a value names, or ``None``: a value that is not an id names none."""
    try:
        return ProjectId(UUID(named)) if isinstance(named, str) else None
    except ValueError:
        return None


def _output(project: ProjectId, ended: LegEnded) -> JsonMapping:
    return {"project": str(project), "leg": ended.number, "asked": len(ended.asked)}
