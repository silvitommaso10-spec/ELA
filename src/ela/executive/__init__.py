"""Executive Core (spec §12): the executor of the pipeline of §27 (M5.1, ADR 0013; M5.2, ADR
0014; M5.3, ADR 0015).

:mod:`ela.executive.executor` runs one step of a plan through Capability → Guardian →
Authorization → Tool → Audit → **Verification**, and is the only caller of ``Tool.execute``
(rule 16) and of ``complete_step`` (rule 17) in the Core. Since M5.3 nothing it needs lives only
in memory: requests for approval and results are stored, and a retry after a crash resumes the
step from the first write that is missing instead of running the tool again.

:mod:`ela.executive.runner` is the driver above it (M6.3, ADR 0019): the loop that chooses a
ready step, asks the Device Orchestrator where it runs, executes it and closes the task. It
writes nothing of its own — every fact it produces is already an event of ``place``, of the
engine or of the executor.

:mod:`ela.executive.planner` is the Planner of §13 (M14.2, ADR 0058): it calls no provider. It
plans a task by creating its **planning task**, a child whose one step is a ``model.complete``
the runner walks like any other — the Guardian, the question, the cap, the verifier —, and it
reads the answer, validates the plan before the door, and attaches it with ``engine.plan``.
"""

from ela.executive.assignments import (
    DEFAULT_ASSIGNMENT_CAP,
    DEFAULT_ASSIGNMENT_TTL,
    MAX_ASSIGNMENT_CAP,
    WORK_ACTOR,
    Assignments,
    Lapse,
    Stand,
    Standing,
    WorkRejection,
)
from ela.executive.errors import (
    AssignmentAtCapError,
    AssignmentRefusedError,
    AssignmentVoidError,
    DeliveryConflictError,
    ExecutorError,
    RunnerError,
    WorkNotYoursError,
)
from ela.executive.executor import (
    APPROVAL_NAMESPACE,
    ASKED,
    AUDIT_NUMBER_INVALID,
    AUTHORIZATION_NAMESPACE,
    CONSUMING_RULES,
    DEFAULT_APPROVAL_TTL,
    DELIVERY_NAMESPACE,
    EXECUTION_INTERRUPTED,
    EXECUTION_STOPPED,
    GRANT_VANISHED,
    MAX_APPROVAL_TTL,
    NODE_UNEXPLAINED_FAILURE,
    NOT_ACTED_REASON,
    NOT_REACHED,
    NUMBERS,
    PASSED,
    POINT,
    RECOVERED,
    REPORTABLE,
    RESULT_NOT_TEXT,
    STARTED_ID,
    TOOL_EXCEPTION,
    TOOL_REFUSED,
    UNSEEN,
    UNSEEN_HELD_PAGE,
    UNSEEN_PAGE,
    VERDICT,
    VERIFICATION_EXCEPTION,
    VERIFICATION_FAILED,
    VERIFICATION_MISSING,
    Claimed,
    Closing,
    Delivered,
    Delivery,
    Envelope,
    Execution,
    Executor,
    PageOf,
    Verdict,
    Verification,
    approved_targets,
    check_envelope,
    select_authorization,
)
from ela.executive.runner import OUTCOMES, RUNNABLE_STATES, Run, RunOutcome, TaskRunner
from ela.executive.stops import StopOfTask

__all__ = [
    "APPROVAL_NAMESPACE",
    "ASKED",
    "AUDIT_NUMBER_INVALID",
    "AUTHORIZATION_NAMESPACE",
    "CONSUMING_RULES",
    "DEFAULT_APPROVAL_TTL",
    "DEFAULT_ASSIGNMENT_CAP",
    "DEFAULT_ASSIGNMENT_TTL",
    "DELIVERY_NAMESPACE",
    "EXECUTION_INTERRUPTED",
    "GRANT_VANISHED",
    "MAX_APPROVAL_TTL",
    "MAX_ASSIGNMENT_CAP",
    "NUMBERS",
    "WORK_ACTOR",
    "AssignmentAtCapError",
    "AssignmentRefusedError",
    "AssignmentVoidError",
    "Assignments",
    "Claimed",
    "Delivered",
    "Delivery",
    "DeliveryConflictError",
    "Envelope",
    "Lapse",
    "PageOf",
    "Stand",
    "Standing",
    "WorkRejection",
    "OUTCOMES",
    "REPORTABLE",
    "RUNNABLE_STATES",
    "RECOVERED",
    "STARTED_ID",
    "TOOL_EXCEPTION",
    "TOOL_REFUSED",
    "UNSEEN",
    "UNSEEN_HELD_PAGE",
    "UNSEEN_PAGE",
    "NODE_UNEXPLAINED_FAILURE",
    "RESULT_NOT_TEXT",
    "VERDICT",
    "VERIFICATION_EXCEPTION",
    "VERIFICATION_FAILED",
    "VERIFICATION_MISSING",
    "Execution",
    "Executor",
    "ExecutorError",
    "Run",
    "RunOutcome",
    "RunnerError",
    "TaskRunner",
    "Verdict",
    "Verification",
    "WorkNotYoursError",
    "approved_targets",
    "check_envelope",
    "select_authorization",
    "EXECUTION_STOPPED",
    "NOT_ACTED_REASON",
    "NOT_REACHED",
    "PASSED",
    "POINT",
    "Closing",
    "StopOfTask",
]
