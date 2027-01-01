"""The executor (spec §27): the pipeline Capability → Guardian → Authorization → Tool → Audit.

One call of :meth:`Executor.execute` runs **one step** of a plan (ADR 0013 §1): the step declares
exactly one capability, the executor asks the Guardian about it with the arguments and the
grant that would cover it, and — only with an ``ALLOWED`` decision in hand — spends the grant,
calls the tool and records ``TOOL_EXECUTED``. This module is the only caller of ``Tool.execute``
in the Core (rule 16), and the step never stays RUNNING after a call that ran: the executor
closes it with ``complete_step`` or ``fail_step``. Which step runs next is the orchestrator's
question (M6.2), not this module's.

The outcomes of the Guardian are moves of the engine (ADR 0013 §5):

* ``DENIED`` → ``engine.deny``: the task is DENIED, nothing ran.
* ``REQUIRES_APPROVAL`` → an :class:`~ela.domain.Approval` built from the decision (its targets
  are the decision's, ADR 0012 §6) and ``engine.request_approval``: the task waits.
* ``ALLOWED`` → ``consume`` if the decision rests on the grant, then the tool, then the audit,
  then the **verifier**, then the step is closed. A grant that turns out expired or exhausted
  at ``consume`` asks again; one that vanished fails the step with :data:`GRANT_VANISHED`.

Execution is not proof of success (§63, ADR 0014): a SUCCEEDED result is what the tool *says*;
the verifier of the capability checks the world against the step's ``success_conditions`` and
only its pass completes the step (``complete_step`` has one caller, this module: rule 17). A
failed verification is a contradiction between the tool's claim and reality — a doubt (§33) —
so the step **and the task** are FAILED with one :class:`~ela.domain.ErrorMetadata` that says
what, why, which tool, which device (§64). A tool that reports its own failure is a different
fact: the step fails, the task stays EXECUTING, and who decides about the task is the
orchestrator (ADR 0013 §5). An action that cannot be verified — no verifier, no condition, a
condition outside the verifier's vocabulary — is not executed at all.

One instant serves ``authorize`` and ``consume``: ``decision.created_at`` (ADR 0012 §6, ADR 0013
§6). A grant born from an approval has a deterministic id per approval, so a retry after a crash
finds it instead of minting a second one, and writes the ``AUTHORIZATION_GRANTED`` a crash may
have skipped (ADR 0013 §3, §8). What never enters the audit trail: the arguments, the tool's
output, and the content the verifier compared (§57).

Nothing the executor needs lives only in memory (M5.3, ADR 0015). The request for approval is
stored in the :class:`~ela.ports.ApprovalStore` before the task waits on it, and the user's
answer is read from there: a retry finds the GRANTED request of the step and turns it into the
grant. The tool's result is stored in the :class:`~ela.ports.ExecutionResultStore` before
``TOOL_EXECUTED`` names it. So a retry after a crash **resumes** instead of restarting: a stored
result of a RUNNING step means the tool ran, and the call continues from the first write that is
missing — the audit, the verification, the closing of the step — without asking the Guardian,
spending a grant or running the tool again. A step FAILED by a verification whose task is still
EXECUTING is failed now (ADR 0015 §7).

Since M12.2 a step may run on a node that is not this process (ADR 0038 §2). The pipeline is the
same up to the ``consume``; there the path **divides by id** — ``local`` runs here as it always
did, and for any other node ``execute`` writes an assignment and returns, with the work out and
the step still RUNNING. The rest arrives in two later calls, each inside a request of the node:
:meth:`Executor.begin` when it takes the work (the claim, the STARTED record of a tool that cannot
be repeated, the sensor event) and :meth:`Executor.deliver` when it brings back an
:class:`Envelope` (the gate, the result the Core mints from it, and the second half).
:meth:`Executor.finish` is the second half alone, for a step whose work expired leaving something
behind or whose delivery was written while the process died.

**The second half has one implementation** (:meth:`Executor._settled`): the local path reaches it
after the tool, the delivery after rebuilding the result, and neither has a branch of its own.
Two paths that should say the same thing and drift in silence is the failure ADR 0031 was written
about; here the defence is that there is one path, plus a parity test that runs the same plan here
and on a node and compares the two trails.

The instant between the tool's effect and the insert of its result — crash window 7a — was
declared unrepairable while every tool was idempotent, because the repair was to run the tool
again. Since M7.2 a tool may say it cannot be (``ToolPort.idempotent``), and for such a tool the
executor writes an :class:`~ela.domain.ExecutionResult` with status ``STARTED`` **before** the
call (ADR 0021 §1). A retry that finds that record with no outcome does not call the tool: the
step is failed with :data:`EXECUTION_INTERRUPTED`, and nobody pays twice for a completion nobody
read. The audit trail of a run carries what the call consumed, ``AuditEvent.usage`` from
``ExecutionResult.usage`` (§32).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import datetime, timedelta
from enum import StrEnum
from types import MappingProxyType
from typing import Final, NamedTuple, Protocol, cast
from uuid import UUID, uuid5

from ela.devices import LOCAL_DEVICE_ID, PlacementDecision, ensure_placed
from ela.domain import (
    Actor,
    ActorKind,
    Approval,
    ApprovalId,
    ApprovalStatus,
    Assignment,
    AssignmentId,
    AssignmentState,
    AuditEvent,
    AuditEventId,
    AuditEventType,
    Authorization,
    AuthorizationId,
    CapabilitySpec,
    Device,
    DeviceId,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    Halt,
    JsonMapping,
    JsonValue,
    PermissionDecision,
    PermissionOutcome,
    PlanAuthor,
    PlanAuthorKind,
    PrivacyLevel,
    ProviderUsage,
    RiskLevel,
    SessionCover,
    StepId,
    StepState,
    Task,
    TaskId,
    TaskState,
    TaskStep,
    WorstCase,
    is_text,
)
from ela.executive.assignments import Assignments, Standing, WorkRejection
from ela.executive.errors import (
    AssignmentVoidError,
    DeliveryConflictError,
    ExecutorError,
)
from ela.executive.pages import PageRoom, following
from ela.executive.readiness import Unready, readiness
from ela.executive.spending import CURRENCY, Foresight, Refusal, SpendingGate, dollars, worst_said
from ela.executive.stops import StopOfTask
from ela.permissions import (
    ASKING_RULES,
    BROWSER_READ,
    DEFAULT_AUTHORIZATION_TTL,
    SINGLE_USE,
    UNUSABLE,
    Rule,
    are_references,
    asks_at_every_use,
    authorization_from_approval,
    expired_yes,
    scope_covers,
    shortfall,
    targets_of,
    why_lines,
    would_cover,
)
from ela.ports import (
    CONTINUES,
    KILLED,
    LATER_GESTURE,
    NO_PAGE_TO_CONTINUE,
    NODE_NUMBERS,
    NODE_UNANSWERED,
    QUESTION,
    STARTED_ID,
    THE_CORE,
    TYPE_NAME_MOST,
    UNANSWERED_BEFORE,
    UNANSWERED_STATUS,
    UNANSWERED_TRANSPORT,
    UNANSWERED_WHYS,
    WAITED_MOST_MS,
    AlreadyExistsError,
    ApprovalStore,
    AssignmentExpiredError,
    AssignmentStateError,
    AuditLog,
    AuthorizationNotUsableError,
    AuthorizationStore,
    AuthorizingGuardianPort,
    Bell,
    CapabilityRegistryPort,
    Clock,
    ExecutionResultStore,
    Guided,
    IdGenerator,
    Invocation,
    NotAllowedError,
    NotFoundError,
    References,
    Target,
    TaskRepository,
    TaskStop,
    ToolPort,
    ToolRegistryPort,
    ToolStopped,
    Unanswered,
    UnresolvedError,
    VerifierPort,
    VerifierRegistryPort,
    Visit,
    WorstCases,
    audited_numbers,
    killed_of,
)
from ela.tasks.engine import TERMINAL_STATES, TaskEngine
from ela.tasks.errors import TaskError
from ela.tasks.graph import STEP_EVENTS, GraphState
from ela.tasks.halt import halt_of, in_progress_at_stop

__all__ = [
    "APPROVAL_NAMESPACE",
    "ASKED",
    "AUDIT_NUMBER_INVALID",
    "AUTHORIZATION_NAMESPACE",
    "Attesting",
    "CONSUMING_RULES",
    "Claimed",
    "Closing",
    "DEFAULT_APPROVAL_TTL",
    "DELIVERY_NAMESPACE",
    "Delivered",
    "Delivery",
    "EXECUTION_INTERRUPTED",
    "EXECUTION_STOPPED",
    "Envelope",
    "Execution",
    "Executor",
    "GRANT_VANISHED",
    "HELD_MOST",
    "Holding",
    "PageOf",
    "MAX_APPROVAL_TTL",
    "NOT_ACTED_REASON",
    "NOT_REACHED",
    "NUMBERS",
    "PASSED",
    "POINT",
    "RECOVERED",
    "REFERENCES_INVALID",
    "REPORTABLE",
    "RESULT_NOT_TEXT",
    "STARTED_ID",
    "TOOL_EXCEPTION",
    "TOOL_REFUSED",
    "UNSEEN",
    "UNSEEN_HELD_PAGE",
    "UNSEEN_PAGE",
    "VERDICT",
    "VERIFICATION_EXCEPTION",
    "VERIFICATION_FAILED",
    "VERIFICATION_MISSING",
    "Verdict",
    "Verification",
    "approved_targets",
    "check_envelope",
    "select_authorization",
]

AUTHORIZATION_NAMESPACE: Final = UUID("2d9b7f61-8c4a-4e0b-9f3d-6a1e5c7b8d90")
"""The UUID namespace of approval-born grants: ``uuid5(AUTHORIZATION_NAMESPACE, str(approval.id))``.

Arbitrary and fixed forever: one approval gives one grant, however many times the call that
uses it is retried (ADR 0013 §3). Changing it would change the id of every such grant.
"""

APPROVAL_NAMESPACE: Final = UUID("7c3e1a58-2f6b-4d90-a1c4-9e8b5d2f6a71")
"""The UUID namespace of requests for approval: ``uuid5(APPROVAL_NAMESPACE, str(decision.id))``.

Arbitrary and fixed forever: one ``REQUIRES_APPROVAL`` decision gives one request, and a second
request for the same step is born only from a second decision of the Guardian (ADR 0015 §6).
"""

DELIVERY_NAMESPACE: Final = UUID("5f1c7e34-9a02-4b6d-8e17-3c5a2d4f6b98")
"""The UUID namespace of a delivered outcome: ``uuid5(DELIVERY_NAMESPACE, str(assignment.id))``.

Arbitrary and fixed forever, the form of :data:`AUTHORIZATION_NAMESPACE` (M12.2, dec. B). One
assignment gives one outcome however many times the node delivers it, so a network that retries
writes the same row instead of a second one — which is what makes a redelivery idempotent without
a second key, and what repairs crash window ``A8`` by itself. An id the node chose could collide,
or be chosen to collide.
"""

NUMBERS: Final = "numbers"
"""The payload key of ``TOOL_EXECUTED`` that carries a tool's declared numbers (M13.2, ADR 0047).

Present only for a tool that declares some — ``fs.read`` and every tool before M13.2 keep the fixed
keys they had — and always the value of :func:`~ela.ports.audited_numbers`, which lets through
integers and nothing else: the first channel through which a tool writes facts of its own into the
log that is never redacted, built narrow on purpose (decision 10)."""

AUDIT_NUMBER_INVALID: Final = "tool.audit_number_invalid"
"""Error code of a result whose declared numbers are not all integers (M13.2, ADR 0047).

The tool produced a value the audit must not hold — a string, a float, a boolean — under a key it
declared as a number. The result becomes ``FAILED`` with this code and **no output**, before it is
stored, so nothing of the value reaches the trail or a retry. A node that delivers one is refused at
the gate instead, as a ``ValueError`` — a ``422``."""

RECOVERED: Final = "recovered"
"""The payload key an audit event written on a resumed run carries, set to ``True`` (ADR 0015 §5,
decision E): the numbers it holds were read at the retry, not at the run. Absent otherwise."""

BELL_ACTOR: Final = Actor(kind=ActorKind.SYSTEM, id="bell")
"""Who rings: nobody asked for a notification, ELA decided the user should know (dec. E).

``SYSTEM`` and not the executor's own actor, for the reason ``REGISTRY_ACTOR`` exists: what this
records is not a step being run, it is ELA reaching for the user's attention.
"""

ASKED: Final = "asked"
"""The key under which an :class:`~ela.domain.Approval` keeps the facts of its own question.

M12.5 dec. F: one bag, written when the question is composed (:meth:`Executor._asked`) and read by
the shape that answers ``GET /approvals`` — so the terminal and a page show the same facts and
neither recomposes them. Namespaced because ``metadata`` belongs to whoever writes it.
"""
NAMED: Final = "named"
"""The key under which an :class:`~ela.domain.Approval` keeps **what its tool found composing the
question and must use after the yes** (M13.10, ADR 0065): :attr:`~ela.ports.Prospect.named`, written
by :meth:`Executor._ask` beside :data:`ASKED` and read by :meth:`Executor.execute` from the approval
that gave the grant, to be handed to the tool with the yes. **The second bag is never shown**: no
module that builds an audit event names it, and no route serves it (architecture rule 71) — for a
login it is the id of an entry of the vault, which no surface shows (ADR 0063 §9)."""
UNSEEN: Final = (
    "ELA has not looked at that disk: what this question says of the file is what the plan "
    "asserts, and the node refuses before acting if the disk says otherwise"
)
"""What the question of a step placed on a node that verifies on its own machine says of that
machine's disk (M13.3, ADR 0048): written here, where the question is composed, and rendered as it
stands by every surface — none composes a sentence of its own. The cost is said in ADR 0048: a
question can be born already lost, and then the yes is spent and nothing else happens."""
UNSEEN_PAGE: Final = (
    "ELA has not opened that page on that machine: what this question says of the page is what "
    "the plan asserts"
)
"""What the question of a step of the browser placed on a node says (M13.11, ADR 0075 §6; «Ciò
che vale per tutti», 9): **the words of a browser, not of a disk** — the node opens the page, and
what the question names of it is the plan's. Beside the machine, as :data:`UNSEEN` is."""
UNSEEN_HELD_PAGE: Final = (
    "ELA has not looked at that page on that machine: where it is, is what the node said at the "
    "end of the step before, and the node checks it before acting"
)
"""What the question of **a step that continues on a page held on a node** says (M13.11, S4; ADR
0082; the adversary after 322, 10): the place is not the plan's — the node said it, and the node
verifies it at the take, before the point."""
DEFAULT_APPROVAL_TTL: Final = timedelta(hours=24)
"""How long a request for approval stays answerable (ADR 0013 §5, decision E).

A setting in M8.1, within :data:`MAX_APPROVAL_TTL`. Who expires a task left WAITING_APPROVAL is
not the executor: recovery or the Proactive Core, later.
"""
MAX_APPROVAL_TTL: Final = timedelta(days=7)
"""The longest ``approval_ttl`` the executor accepts (review of M5.1): no TTL without a cap, the
rule of M4.2 and M4.3. Above it is a configuration error, ``ValueError`` at construction."""

CONSUMING_RULES: Final[frozenset[Rule]] = ASKING_RULES | {Rule.AUTHORIZATION_REQUIRED}
"""The rules under which an ``ALLOWED`` decision rests on the grant it was given (ADR 0011 §6,
§9): only then is the grant consumed. ``ALLOW`` and ``ALLOW_WITHIN_SCOPE`` ignore the grant.

**Derived, never listed** (M13.1b, ADR 0046). These are exactly the values the Guardian's
``settled_by`` can take: the rows that ask, which :data:`~ela.permissions.ASKING_RULES` names once
beside the policy table, and ``AUTHORIZATION_REQUIRED`` when the capability or the step wants a
grant (ADR 0011 §7). Until M13.1b this was a list written by hand, and it missed the one row that
asks at every use: an approved ``HIGH`` never spent its yes, and the audit could not say with
which authorization it had acted. A row that asks now spends its grant because it asks.
``tests/executive/test_consuming_rules.py`` holds the derivation to the Guardian's behaviour for
every value of :class:`~ela.permissions.Rule`, without reading it."""

REFERENCES_INVALID: Final = "references.invalid"
"""The ids a plan carries instead of words are not ids, or nobody here knows what is behind them
(M15.4, ADR 0088 §2)."""

TOOL_EXCEPTION: Final = "tool.exception"
"""Error code of a result synthesised from an exception the tool raised while acting."""
TOOL_REFUSED: Final = "tool.refused"
"""Error code of a step failed because the tool refused the decision (``NotAllowedError``)."""
NODE_UNEXPLAINED_FAILURE: Final = "node.unexplained_failure"
"""Error code of a result a node reported ``FAILED`` without saying why (M13.1c, ADR 0055, decision
4 of its review). No node of this code sends one — ``Tool.execute`` ties a failure to its error —
and a result that did not succeed says why or is not built (§64): the Core accepts the delivery and
writes what it knows, naming the node as the source. Not ``tool.failed``: the tool said nothing, the
node did; and not a ``422``, which would have the node deliver again until the ``410``."""
RESULT_NOT_TEXT: Final = "result.not_text"
"""Error code of a result whose strings are not all text — a lone surrogate — and that therefore
cannot be kept (M13.3, ADR 0048; ADR 0047 §16). The Core mints it in place of what the tool
reported, on this machine or on a node: a step that ended with what nobody can store ends, and
does not go back to a node to be refused again."""
GRANT_VANISHED: Final = "grant_vanished"
"""Error code of a step failed because the grant vanished between ``authorize`` and ``consume``."""
EXECUTION_INTERRUPTED: Final = "execution.interrupted"
"""Error code of a step whose tool was started under a STARTED record and never reported (ADR
0021 §2): a non-idempotent tool on this machine, a non-relocatable one at a node's claim (M13.3).

The STARTED record says the tool was about to act; nothing says whether it did. Running it again
is the one thing ELA must not do — it is why the record exists — so the step fails with this, and
``retryable`` is ``True``: what failed is the crash, not the request, and a *new* step may ask
again (a failed step never restarts, ADR 0009). Whether the money was spent is unknown, and the
audit says so rather than guessing.
"""
EXECUTION_STOPPED: Final = "execution.stopped"
"""Error code of a call that did not act because its task was stopped before the tool passed its
point of no return (M6.3c, ADR 0054 §4). The result is ``CANCELLED`` — the value of the domain that
had no producer until then — and the step closes ``CANCELLED`` with it."""
POINT: Final = "point"
"""Key of ``ExecutionResult.metadata`` on the result of a tool that declares a point (M6.3c, ADR
0054 §4): :data:`PASSED` or :data:`NOT_REACHED`, so that a step closed after a crash knows whether
its tool acted. A tool whose point is the call itself, and a node's result, carry nothing: called
and returned, they acted."""
PASSED: Final = "passed"
NOT_REACHED: Final = "not_reached"
NOT_ACTED_REASON: Final = "the task ended before the tool of this step acted"
"""The reason of ``stop_step``, in the trail and in the audit (M6.3c, ADR 0054 §4)."""
_NOTHING_DONE: Final = (None, None, None, None, None)
VERIFICATION_FAILED: Final = "verification.failed"
"""Error code of a step, and its task, failed because a success condition did not hold (ADR
0014 §4): the tool said SUCCEEDED and the world said otherwise."""
VERIFICATION_EXCEPTION: Final = "verification.exception"
"""Error code of a step, and its task, failed because the verifier raised: a verifier that
could not answer has not verified, and a doubt is a failure (§33)."""
VERIFICATION_MISSING: Final = "verification.missing"
"""Failure code of a verification whose verdict the node did not give as the plan asked (M13.3,
ADR 0048): none, about other conditions, or with a code outside the verifier's vocabulary. Inside
the table of ADR 0014 §4 and not beside it: the step and the task fail ``verification.failed``, and
this is the one failure that says why — so what reads ``verification.failed`` today stays true."""
VERDICT: Final = "verdict"
"""Key of ``ExecutionResult.metadata`` that keeps a node's verdict beside the result it is about
(M13.3, ADR 0048): a resume after a crash reads it, and never verifies on the Core's disk an effect
that happened on the node's."""

_CONSUMING_RULE_VALUES: Final[frozenset[str]] = frozenset(rule.value for rule in CONSUMING_RULES)

REPORTABLE: Final[frozenset[ExecutionStatus]] = frozenset(
    {ExecutionStatus.SUCCEEDED, ExecutionStatus.FAILED}
)
"""The two statuses a node may report: the only ones ``Tool.execute`` produces (ADR 0038 §4).

``STARTED`` is the Core's own — it writes it at the claim — and the others belong to nobody's
tool, so a node that reported one would be reporting about a run that did not happen here.
"""

_NOTHING: Final[JsonMapping] = MappingProxyType({})


class Delivery(StrEnum):
    """The three forms of what a node brings back (ADR 0038 §4).

    Three because ``_run_tool`` has three outcomes, and a protocol with two would confuse them:
    a tool that answered, a tool that refused the decision before acting, and a tool that fell
    over. What the Core does with each is the same thing it does here, in this process.
    """

    RESULT = "result"
    """The tool answered, ``SUCCEEDED`` or ``FAILED``: the Core rebuilds the result."""
    REFUSED = "refused"
    """The tool refused the decision — expired at the node's clock, for one — and nothing ran."""
    EXCEPTION = "exception"
    """The tool raised: the type's name, never the message (§57)."""
    STOPPED = "stopped"
    """**The tool was stopped before its point** (M13.11, the stop; ADR 0080): it asked, the Core
    said the task had ended, and it did not act. Only for a tool that asks, and only when the task
    is final at the gate of the delivery."""
    UNANSWERED = "unanswered"
    """**The question had no answer that can be read before the point** (M13.11, ADR 0080): the
    tool did not pass it. Only for a tool that asks; the Core mints ``node.unanswered``."""


class Verdict(NamedTuple):
    """What a node's verifier said about the result it delivers (M13.3, ADR 0048).

    The conditions it checked, in the order the order gave them; the ones that did not hold, each
    with its **code**; or the **name** of the type of the exception the verifier raised. Codes and
    names, never a message: the sentence that reaches ``EXECUTION_VERIFIED`` the Core composes from
    the code, so that another machine's text does not enter a log that is never redacted (§57).
    """

    conditions: tuple[str, ...]
    failed: tuple[tuple[str | None, str], ...] = ()
    """``(condition, code)`` per failure, a pair on the wire too; the condition is ``None`` for a
    failure of the contract, as the verifier's own ``details["condition"]`` is."""
    exception: str | None = None

    def as_json(self) -> dict[str, JsonValue]:
        """The verdict as it is kept in a result's metadata and fingerprinted in an envelope."""
        return {
            "conditions": list(self.conditions),
            "failed": [[condition, code] for condition, code in self.failed],
            "exception": self.exception,
        }


class Envelope(NamedTuple):
    """What a node delivers: what the tool said, and nothing the Core knows already (ADR 0038 §4).

    Not an :class:`~ela.domain.ExecutionResult`: ``id``, ``created_at`` and the whole stamp of the
    chain are the Core's (D7), and a result arriving from outside would put the order of §32 in the
    hands of another machine's clock. ``node`` is where the node's own instants live — reported
    data, not an instant of the chain — and ``duration_ms`` is reported too: the Core cannot
    measure the run, only the network.
    """

    form: Delivery
    status: ExecutionStatus | None = None
    output: JsonMapping = _NOTHING
    error: ErrorMetadata | None = None
    usage: ProviderUsage | None = None
    duration_ms: int | None = None
    exception: str | None = None
    node: JsonMapping = _NOTHING
    verdict: Verdict | None = None
    """What the node's verifier said, for a capability verified on the node (M13.3, ADR 0048)."""
    held: str | None = None
    """**The page the node held at the end of the step** (M13.11, S4; ADR 0082): its place, host
    and path as the node's ``place_of`` says it — an opaque text to the Core, of a bounded length.
    Absent when the node held none."""
    unanswered: Unanswered | None = None
    """**Why the question had no answer, before what, and how long it waited** (M13.11, 340; ADR
    0080): only with the form ``unanswered``, and absent from a node with the code of before."""

    @property
    def digest(self) -> str:
        """The fingerprint of this envelope: what tells a retry from a second claim (ADR 0038 §12).

        Canonical — sorted keys, no spacing — so that the same envelope gives the same digest
        whatever order a node's JSON arrived in. It lives in the assignment's row and nowhere else:
        never in an audit event, never in an error message (§57).

        ``surrogatepass`` since M13.3 (ADR 0048): for every envelope of text the bytes are the ones
        a strict encoding gives, and an envelope holding a lone surrogate gets a digest instead of
        an exception — the exception that, until M13.3, was the ``422`` of ADR 0047 §16.

        **The verdict is in the digest** (M13.3): two envelopes that differ only in it are a
        delivery in conflict, not a replica. Listed only when there is one, so the digest of every
        envelope without a verdict is the one it was — a replay of a delivery made before M13.3
        is still the same answer.

        **The bytes of the request are in the usage** since M14.6 (ADR 0061), and listed the same
        way: a usage without them has the digest it had before.
        """
        verdict: dict[str, JsonValue] = (
            {} if self.verdict is None else {"verdict": self.verdict.as_json()}
        )
        # **The held page in the digest, listed only when there is one** (M13.11, S4): every
        # envelope without it has the digest it had.
        if self.held is not None:
            verdict["held"] = self.held
        # **The why of a question, listed only when there is one** (M13.11, 340): every envelope
        # without it — a node with the code of before — has the digest it had.
        if self.unanswered is not None:
            verdict["unanswered"] = self.unanswered.as_json()
        usage: dict[str, JsonValue] | None = None
        if self.usage is not None:
            unsaid = {"request_bytes"} if self.usage.request_bytes is None else None
            usage = self.usage.model_dump(mode="json", exclude=unsaid)
        return hashlib.sha256(
            json.dumps(
                {
                    "form": self.form.value,
                    "status": None if self.status is None else self.status.value,
                    "output": dict(self.output),
                    "error": None if self.error is None else self.error.model_dump(mode="json"),
                    "usage": usage,
                    "duration_ms": self.duration_ms,
                    "exception": self.exception,
                    "node": dict(self.node),
                    **verdict,
                },
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8", "surrogatepass")
        ).hexdigest()


def _as_text(result: ExecutionResult, tool: ToolPort) -> ExecutionResult:
    """``result`` as it is, or — when a string in it is not text — the failure kept in its place.

    A lone surrogate is a string for the JSON parser and text for nobody else: the store cannot
    write it, and until M13.3 a node's delivery holding one was a ``422`` that left the step to go
    back to a node, which delivered it again — the task never ended (ADR 0047 §16). The check is
    **one** (``ela.domain.is_text``) and it is read **where a result is kept**, whichever machine
    produced it: the same answer on this machine and on a node (ADR 0038 §3).

    What replaces it says **which fields** held something that is not text, and never what:
    ``FAILED`` with :data:`RESULT_NOT_TEXT`, no output, no usage, and of the metadata only what the
    Core wrote (the id of a STARTED record). The tool ran — ``TOOL_EXECUTED`` will say so —, and
    what it produced is not kept.
    """
    fields = [
        name
        for name, value in (
            ("output", result.output),
            ("error", None if result.error is None else result.error.model_dump(mode="json")),
            ("usage", None if result.usage is None else result.usage.model_dump(mode="json")),
            ("node", result.metadata.get("node")),
            ("verdict", result.metadata.get(VERDICT)),
        )
        if not is_text(value)
    ]
    if not fields:
        return result
    kept: dict[str, JsonValue] = (
        {STARTED_ID: result.metadata[STARTED_ID]} if STARTED_ID in result.metadata else {}
    )
    return result.model_copy(
        update={
            "status": ExecutionStatus.FAILED,
            "output": {},
            "usage": None,
            "metadata": kept,
            "error": ErrorMetadata(
                code=RESULT_NOT_TEXT,
                message=(
                    f"the result held something that is not text (a lone surrogate) in "
                    f"{', '.join(fields)}: it cannot be kept, and none of it is shown"
                ),
                tool_name=tool.name,
            ),
        }
    )


def check_envelope(envelope: Envelope) -> None:
    """What a coherent envelope looks like (ADR 0038 §4); a ``ValueError`` is a ``422``.

    The form says which fields mean anything, and a field the form has no room for is refused
    rather than ignored: "the tool refused" plus an output is two different stories in one
    message, and ELA does not choose between them (§33).
    """
    if envelope.form is Delivery.RESULT:
        if envelope.status not in REPORTABLE:
            raise ValueError(
                f"a delivered result reports {', '.join(sorted(s.value for s in REPORTABLE))}, "
                f"not {None if envelope.status is None else envelope.status.value}"
            )
    elif envelope.status is not None:
        raise ValueError(f"an envelope of form {envelope.form.value} carries no status")
    if envelope.form is Delivery.EXCEPTION:
        if envelope.exception is None or not envelope.exception.isidentifier():
            raise ValueError(
                "an envelope of form exception carries the name of the exception's type, and a "
                "name is an identifier"
            )
    elif envelope.exception is not None:
        raise ValueError(f"an envelope of form {envelope.form.value} carries no exception")
    if envelope.form is Delivery.REFUSED and (
        envelope.output or envelope.error is not None or envelope.usage is not None
    ):
        raise ValueError("a tool that refused the decision produced nothing: the envelope is empty")
    if envelope.held is not None and (
        envelope.form is not Delivery.RESULT or not 0 < len(envelope.held) <= HELD_MOST
    ):
        raise ValueError(
            f"a page is held only by a tool that answered, and its place is 1 to {HELD_MOST} "
            "characters"
        )
    if envelope.form in NOT_ACTED and (
        set(envelope.output) - NODE_NUMBERS
        or envelope.error is not None
        or envelope.usage is not None
        or envelope.verdict is not None
    ):
        raise ValueError(
            f"a tool that did not pass its point produced nothing: an envelope of form "
            f"{envelope.form.value} carries its form alone, and the numbers of its questions"
        )
    if envelope.verdict is not None and envelope.status is not ExecutionStatus.SUCCEEDED:
        raise ValueError(
            "a verdict is about a result that succeeded: a failure, a refusal or an exception "
            "carries none, as on this machine"
        )
    if envelope.unanswered is not None:
        if envelope.form is not Delivery.UNANSWERED:
            raise ValueError(
                "why a question had no answer is carried only with the form unanswered, not "
                f"{envelope.form.value}"
            )
        if envelope.unanswered.before not in UNANSWERED_BEFORE:
            raise ValueError(f"before is one of {sorted(UNANSWERED_BEFORE)}, the tools' points")
        _check_unanswered(envelope.unanswered)
    if (
        envelope.error is not None
        and envelope.error.code == NODE_UNANSWERED
        and envelope.error.details
    ):
        # A question lost after the first gesture (354): the tool ended the step, and its why
        # enters ``error.details`` — held where the form's is. None from the code of before.
        lost = _unanswered_in(envelope.error.details)
        if re.fullmatch(LATER_GESTURE, lost.before) is None:
            raise ValueError("before, of a tool that made a gesture, is a gesture after the first")
        _check_unanswered(lost)


def _unanswered_in(details: JsonMapping) -> Unanswered:
    """The why a node wrote in ``error.details`` (M13.11, 354), read whole: its keys and its types
    are the ones :meth:`~ela.ports.Unanswered.as_json` writes, or it is a ``ValueError``."""
    why, before, waited_ms = (details.get(name) for name in ("why", "before", "waited_ms"))
    transport, status = details.get("transport"), details.get("status")
    if (
        isinstance(why, str)
        and isinstance(before, str)
        and type(waited_ms) is int
        and (transport is None or isinstance(transport, str))
        and (status is None or type(status) is int)
    ):
        lost = Unanswered(why, before, waited_ms, transport, status)
        if lost.as_json() == dict(details):
            return lost
    raise ValueError("why a question had no answer has not the shape a node gives it")


def _check_unanswered(asked: Unanswered) -> None:
    """**The closed vocabulary of why a question had no answer** (M13.11, 340; ADR 0080): a word
    of :data:`~ela.ports.UNANSWERED_WHYS`; whole milliseconds up to
    :data:`~ela.ports.WAITED_MOST_MS`; the name of a type with ``transport`` and only there; a
    status with ``status`` and only there. Words, a name, integers: a node that wrote anything else
    is a ``422``. Before what is the caller's: a point of :data:`~ela.ports.UNANSWERED_BEFORE` for
    the form, a gesture after the first for a tool that ended its step (354)."""
    if asked.why not in UNANSWERED_WHYS:
        raise ValueError(f"why a question had no answer is one of {sorted(UNANSWERED_WHYS)}")
    if type(asked.waited_ms) is not int or not 0 <= asked.waited_ms <= WAITED_MOST_MS:
        raise ValueError(f"the wait is whole milliseconds, 0 to {WAITED_MOST_MS}")
    named = asked.transport
    if (asked.why == UNANSWERED_TRANSPORT) != (named is not None) or (
        named is not None
        and (not named.isidentifier() or not named.isascii() or len(named) > TYPE_NAME_MOST)
    ):
        raise ValueError(
            f"a transport that failed carries the name of its type, up to {TYPE_NAME_MOST} "
            "characters, and no other why carries one"
        )
    code = asked.status
    if (asked.why == UNANSWERED_STATUS) != (code is not None) or (
        code is not None and (type(code) is not int or not 100 <= code <= 599)
    ):
        raise ValueError(
            "an answer that cannot be read carries its status, 100 to 599, and no other why "
            "carries one"
        )


HELD_MOST: Final = 2048
"""The longest place of a held page the Core takes (M13.11, S4; the adversary after 322): opaque,
and bounded."""
NOT_ACTED: Final = frozenset({Delivery.STOPPED, Delivery.UNANSWERED})
"""The forms of a tool that did not pass its point (M13.11, ADR 0080): each its form alone — and,
since 2026-12-23 (354), the numbers of the questions the node asked, which are not the tool's."""


class Verification(NamedTuple):
    """What the verifier said about one SUCCEEDED result (ADR 0014 §4, §8).

    ``failures`` are the verifier's, one per condition that did not hold (or the one synthesised
    from an exception); ``error`` is the :class:`~ela.domain.ErrorMetadata` the step and the task
    are failed with, ``None`` when every condition held. Not persisted: ``EXECUTION_VERIFIED`` is
    its trace.
    """

    conditions: tuple[str, ...]
    failures: tuple[ErrorMetadata, ...]
    error: ErrorMetadata | None

    @property
    def passed(self) -> bool:
        return self.error is None


class Execution(NamedTuple):
    """What one call of :meth:`Executor.execute` did (ADR 0013 §1, ADR 0014 §8, ADR 0015 §4).

    ``result`` is set if the tool ran — in this call or, on a resumed run, in the one the crash
    cut short; ``approval`` only if a request was made or completed by this call;
    ``verification`` only if the verifier's word entered this call (consulted now, or read back
    from ``EXECUTION_VERIFIED`` on a resume, with ``failures`` empty and the error carrying them
    in ``details``); ``graph`` is the state of the plan as last read or written. ``decision`` is
    ``None`` only when the call resumed a run, completed a request or failed a task the Guardian
    had already decided about in an earlier call: its id is in ``result.decision_id`` or
    ``approval.decision_id``, and the decision itself in ``PERMISSION_DECIDED``.
    """

    task: Task
    step_id: StepId
    graph: GraphState
    decision: PermissionDecision | None
    authorization: Authorization | None
    result: ExecutionResult | None
    approval: Approval | None
    verification: Verification | None
    assignment: Assignment | None = None
    """The work this call handed to a node instead of running (M12.2, ADR 0038 §2).

    Set only by the remote branch, and it is what tells the runner that the call assigned: the
    tool did not run here, the step stays RUNNING, and the run returns ``ASSIGNED``. ``None`` for
    every call that did not hand the step away — every call of a plan that runs on this machine,
    whether the tool ran, was refused, or is waiting for consent (M6.3b).
    """
    refused: Refusal | None = None
    """Why the month did not let the call out, when it is the month that denied it: who walks the
    tasks ELA gives itself tells it from every other denial (M15.4, ADR 0088 §1)."""


class Closing(NamedTuple):
    """What the start-up close of the open steps did (M6.3c, ADR 0054 §13)."""

    found: int
    """Tasks that have ended with a step still open, as the repository says."""
    closed: int
    """Steps closed: one per task that had a step still RUNNING and nobody holding it."""


class Prepared(NamedTuple):
    """A step that can be acted on, and everything one call needs to act (ADR 0013 §2).

    The rows before the node: the step, the registries' answers about its one capability, the
    arguments of the plan and the targets they name. Built by :meth:`Executor._prepared`, which
    both ``execute`` and ``finish`` go through — the second half of a remote call must ask exactly
    what the first half asked, or the two paths would drift in silence (ADR 0031's lesson).
    """

    step: TaskStep
    spec: CapabilitySpec
    tool: ToolPort
    verifier: VerifierPort
    arguments: JsonMapping
    targets: tuple[object, ...]


class Claimed(NamedTuple):
    """What a node's claim produced: the work, and the call it is about (ADR 0038 §11).

    ``tool_name`` and ``arguments`` are read here and composed into the order elsewhere — the one
    module that composes one (architecture rule 51) — because an executor that wrote the message
    would be the transport.
    """

    assignment: Assignment
    tool_name: str
    arguments: JsonMapping
    conditions: tuple[str, ...] | None = None
    """The step's success conditions, for a capability the node verifies on its own machine
    (M13.3, ADR 0048) — its verifier reads the machine, and the one that did the work is the node.
    ``None`` for every other: what the node produced is verified here, as since M12.2."""
    worst_case: WorstCase | None = None
    """The reservation of a call that spends (M14.1, ADR 0057): the most the Core let it cost. The
    node does not spend beyond it. ``None`` for every call that spends nothing."""
    sites: tuple[str, ...] | None = None
    """**The boundary of a read on a node** (M13.11, ADR 0075 §5; answer 273): the host names of
    ``ELA_BROWSER_SITES``, for ``browser.read`` alone — the node does not read the line, and a read
    follows a redirect between two declared sites as on the Core. ``None`` for every other call:
    ``browser.act``'s boundary is the one site of its question, and ``browser.read_as_you`` is not
    mixed."""
    leaves: bool = False
    """**The step leaves its page to the step right after it, which continues** (M13.11, S4): read
    from the plan by the room's own function at the claim — never a value that travels."""
    place: str | None = None
    """**For a step that continues on a node**, where its page is: what the question showed, read by
    the room at the take (answer 320). ``None`` for every other step — and for a step that continues
    on a page the room no longer holds: the node refuses that order before the point."""


class Delivered(NamedTuple):
    """What a delivery did: the work as it stands, the step's state, and the call it closed.

    ``execution`` is ``None`` for a replica that had nothing left to complete: a network that
    retries is not an action (ADR 0016 §6), and the answer is the same as the first one.
    """

    assignment: Assignment
    step_state: StepState
    execution: Execution | None
    held: datetime | None = None
    """**The end the room names for the page this delivery left held on the node** (M13.11, S4;
    ADR 0082), on the Core's wall clock; ``None`` when the room holds none of this assignment's."""


class Holding(NamedTuple):
    """**The renewal of a tenure** (M13.11, S4; answer 292): whether the page the assignment left is
    still held, and until when — on the Core's wall clock, said to the node as a duration."""

    held: bool
    until: datetime | None = None


class PageOf(NamedTuple):
    """**Where the page of a task is, and until when** (M13.11, S4; ADR 0082; point 13; 293, 318):
    ``machine`` — a node, or ``None`` for the Core —; ``until``, the end the room names, ``None``
    while the task waits for nothing that ends; and ``in_use`` once the machine took the
    assignment of the step that continues — then the page is not held, it is in use by a step that
    runs, and nothing names its end."""

    machine: DeviceId | None
    until: datetime | None
    in_use: bool = False


Candidate = tuple[Authorization, int]
"""A grant and how many times it was used, as read from the store."""


def select_authorization(
    candidates: Sequence[Candidate],
    *,
    task: Task,
    step: TaskStep,
    capability: CapabilitySpec,
    arguments: Mapping[str, object],
    targets: Sequence[object],
    now: datetime,
    on_the_core: bool | None = None,
    last_used: Mapping[AuthorizationId, datetime] | None = None,
) -> Candidate | None:
    """The grant to hand the Guardian for this call, or ``None`` (ADR 0013 §3). Pure.

    A candidate **covers** the call if it was born from a yes when the row demands one (M13.1
    dec. D), is not bound to another task or step, and its scope covers the targets — and, for a
    policy of §59, if the half of the one predicate that says *covers* finds nothing (M13.12, ADR
    0062; decision 4): the terms, the place, the sites, the limits, the arguments. It is **usable**
    if not revoked, not expired at ``now`` (closed bound) and not exhausted. ``capability`` is the
    registered specification, as the Guardian's; ``on_the_core`` whether the step is placed on the
    Core — a policy of a capability that covers only the Core is never handed over for a step
    elsewhere (M13.14, ADR 0068), and since M13.11 no policy is handed over for a step on a node
    (ADR 0075; answer 281). ``None`` is «not said», as the Guardian's: the executor always says.

    Grants bound to this step come first, then the rest, in store order. The first covering and
    usable candidate wins; failing that, a grant bound to this step; failing that, **the covering
    policy that ended last** (M13.15, ADR 0071; decision 19) — so the Guardian's reason, the one
    sentence of the request for approval, names the nearest of the reasons the lines «why I ask»
    list; failing that, nothing. When a policy ended is derived from the data, never from an order
    of the gaps written by hand: the first of its revocation, its expiry if it is past, and the
    instant of its last use if its uses are spent — ``last_used``, read by the caller from the
    audit; a policy spent with no instant there ended, at the nearest the data say, when it was
    born. A grant that does not cover is never handed over: the Guardian would read it as the
    caller's incoherence and deny (ADR 0011 §6).
    """
    covering = [
        candidate
        for candidate in candidates
        if _covers(candidate[0], task, step, targets, capability, arguments, now, on_the_core)
    ]
    covering.sort(key=lambda candidate: 0 if candidate[0].step_id == step.id else 1)
    for candidate in covering:
        if _usable(candidate, now, capability, arguments):
            return candidate
    if not covering or covering[0][0].step_id == step.id:
        return covering[0] if covering else None
    used = {} if last_used is None else last_used
    # ``max`` keeps the first of equal instants: store order among the ones that ended together.
    return max(covering, key=lambda candidate: ended_at(*candidate, now=now, last_used=used))


def ended_at(
    grant: Authorization, uses: int, *, now: datetime, last_used: Mapping[AuthorizationId, datetime]
) -> datetime:
    """When ``grant`` stopped being usable (M13.15, ADR 0071; decision 19): the first of its
    revocation, its expiry if it is past at ``now``, and the instant of its last use if its uses are
    spent — ``last_used``, or its ``created_at`` when the audit holds no instant of a use, the
    nearest the data give. A grant still usable at ``now`` has not ended: ``now``."""
    instants = []
    if grant.revoked_at is not None:
        instants.append(grant.revoked_at)
    if grant.expires_at is not None and grant.expires_at <= now:
        instants.append(grant.expires_at)
    if grant.max_uses is not None and uses >= grant.max_uses:
        instants.append(last_used.get(grant.id, grant.created_at))
    return min(instants) if instants else now


def _covers(
    grant: Authorization,
    task: Task,
    step: TaskStep,
    targets: Sequence[object],
    capability: CapabilitySpec,
    arguments: Mapping[str, object],
    now: datetime,
    on_the_core: bool | None,
) -> bool:
    if grant.task_id is not None and grant.task_id != task.id:
        return False
    if grant.step_id is not None and grant.step_id != step.id:
        return False
    if grant.approval_id is not None:
        return scope_covers(grant.scope, targets)
    if asks_at_every_use(capability):
        # A standing policy of §59 never covers a row that asks at every use (M13.1 dec. D).
        # Read here too, from the same predicate, so that the executor never hands the Guardian a
        # grant it is about to call an incoherence: that would deny the step instead of asking.
        return False
    # The half of the one predicate that says *covers* (M13.12, decision 4): the Guardian's own,
    # and — since M13.17 (decision 17) — the one judgement the lines «why I ask» read too.
    return would_cover(grant, capability, arguments, now=now, on_the_core=on_the_core)


def _usable(
    candidate: Candidate, now: datetime, capability: CapabilitySpec, arguments: Mapping[str, object]
) -> bool:
    grant, uses = candidate
    if grant.approval_id is None:
        # Revoked, expired or exhausted: the half that says *usable* (M13.12, decision 4).
        if shortfall(grant, capability, arguments, now=now, uses=uses, gaps=UNUSABLE) is not None:
            return False
    elif grant.expires_at is not None and grant.expires_at <= now:
        return False
    return grant.max_uses is None or uses < grant.max_uses


def _json_targets(targets: Sequence[object]) -> list[JsonValue]:
    return [target if isinstance(target, str) else None for target in targets]


def _declared(spec: CapabilitySpec, arguments: JsonMapping) -> tuple[str, ...]:
    """The declared arguments as pairs — what :func:`_stated` renders into the question.

    Split out in M12.5 (dec. F): the phrase is what the user reads at the terminal, and the pairs
    are what a page shows in a list of their own. One source, two renderings, so the two cannot
    say different things.
    """
    return tuple(
        f"{name}: {value}"
        for name in spec.prompt_arguments
        if (value := arguments.get(name)) is not None
    )


def _stated(spec: CapabilitySpec, arguments: JsonMapping) -> str:
    """The declared arguments of ``spec``, rendered into the question the user reads (§30).

    Empty unless the capability declares ``prompt_arguments``, and none of v0.1's three does — so
    for them the prompt is byte for byte what it was. The declaration is the whole defence: a
    prompt that rendered *every* argument would put ``model.complete``'s ``input`` — the user's
    content — into a stored :class:`~ela.domain.Approval` (§57, ADR 0029 §6).

    Why the values are there at all is the other half of §30: "un semplice 'Sì' fuori contesto non
    deve automaticamente autorizzare". A yes is only worth something if the question was complete,
    and "ELA wants to photograph your screen" is not a question anybody can answer.

    A declared argument that is missing renders nothing rather than ``None``: the Guardian has
    already refused the call for it (the catalogue requires every prompt argument to be required),
    so this cannot happen through the executor — and if it ever did, a question with a hole in it
    must not read as a question with the word "None" in it.

    Not filtered by type since M11.2 (dec. G2): the catalogue decides what may be named here, and
    it admits an integer because *how long the microphone stays open* is half of what is being
    approved. Filtering on ``str`` here as well would have been a second, silent rule — a
    capability could declare ``seconds`` legally and the question would simply not mention it.
    """
    pairs = _declared(spec, arguments)
    return f" — {'; '.join(pairs)}" if pairs else ""


def _with_your_accounts(visit: Visit | None, guided: Guided | None) -> bool:
    """Whether the question is about the browser **with the user's accounts** (M13.11, 342 and 353;
    part three of the SPEC, «Ciò che vale per tutti», 9, and S2, 9): then it names its machine, on
    the Core too — with two profiles, «your accounts» are a machine's, and a yes for the Mac's is
    not a yes for the PC's.

    **Read from the call, never from a list of ids.** The tool says it from the browser it is
    handed, so a capability on that browser names its machine from the day it exists. Until
    2026-12-23 a set of two ids said it here (``NAMES_THE_CORE``), and the login, the guided
    session, the download and the upload with the profile named none.
    """
    return (visit is not None and visit.with_your_accounts) or (
        guided is not None and guided.with_your_accounts
    )


def _may_travel(task: Task, stated: str) -> str:
    """The clause that names where a task wider than this machine may run (ADR 0038 §16).

    Empty at the default, and that is the point: ``LOCAL_ONLY`` is what every task was before M12.2,
    so the question of such a task is the question of today byte for byte — a default is not news
    (the same reason ``TASK_CREATED`` only names the level when it is not the default).

    It names the **level and not the node**: the level is immutable, the placement is not — a
    released step is placed again — and a question naming the node could be false before the grant
    it asks for is spent. It depends only on the task, so for a step whose capability cannot travel
    at all (D15) it says more than what will happen, which is the fail-safe direction: a question
    that widens the place, never one that narrows it.
    """
    if task.max_privacy is PrivacyLevel.LOCAL_ONLY:
        return ""
    joined = "; " if stated else " — "
    return f"{joined}this task may run on a {task.max_privacy.value} node"


def _named(approval: Approval) -> JsonMapping | None:
    """What the question of ``approval`` named for its tool (:data:`NAMED`), or ``None`` when it
    named nothing — a question composed before M13.10 among them."""
    found = approval.metadata.get(NAMED)
    return found if isinstance(found, Mapping) else None


def approved_targets(decision: PermissionDecision) -> tuple[str, ...]:
    """The targets of a decision as an approval carries them: the strings of
    ``metadata["targets"]`` (ADR 0011 §10), nothing if the decision has none."""
    recorded = decision.metadata.get("targets")
    if not isinstance(recorded, list | tuple):
        return ()
    return tuple(target for target in recorded if isinstance(target, str))


class Attesting(Protocol):
    """What the executor asks the room of the guided sessions: its word about one of them.

    A contract of this package and not a port: the room (:mod:`ela.executive.sessions`) and the
    executor live side by side, and the only reason this is not the room's own type is that the
    room is built on the runner, which is built on the executor. ``None`` for a session that is
    over, or that never was.
    """

    async def attest(self, session: StepId) -> SessionCover | None: ...


class Executor:
    """The unit of work across the ports for one step (ADR 0013).

    ``actor`` is who the executor says it is in ``TOOL_EXECUTED`` and ``EXECUTION_VERIFIED``
    (ELA acts); the user signs ``AUTHORIZATION_GRANTED`` through the approval.
    ``authorization_ttl`` is the life of a grant born here (ADR 0012 §2), ``approval_ttl`` the
    life of a request for approval (at most :data:`MAX_APPROVAL_TTL`). ``verifiers`` is
    mandatory: an executor that cannot verify does not exist (§63). ``approvals`` and ``results``
    are mandatory too (ADR 0015): an executor that kept them in memory could not be retried.
    """

    def __init__(
        self,
        *,
        registry: CapabilityRegistryPort,
        tools: ToolRegistryPort,
        verifiers: VerifierRegistryPort,
        guardian: AuthorizingGuardianPort,
        engine: TaskEngine,
        repository: TaskRepository,
        authorizations: AuthorizationStore,
        approvals: ApprovalStore,
        results: ExecutionResultStore,
        audit: AuditLog,
        clock: Clock,
        ids: IdGenerator,
        actor: Actor,
        assignments: Assignments,
        bell: Bell,
        authorization_ttl: timedelta = DEFAULT_AUTHORIZATION_TTL,
        approval_ttl: timedelta = DEFAULT_APPROVAL_TTL,
        spending: SpendingGate | None = None,
        sessions: Attesting | None = None,
        browser_sites: tuple[str, ...] = (),
        pages: PageRoom | None = None,
        told_elsewhere: Callable[[Task], Awaitable[bool]] | None = None,
        references: References | None = None,
    ) -> None:
        if not timedelta(0) < approval_ttl <= MAX_APPROVAL_TTL:
            raise ValueError(
                f"approval_ttl must be positive and at most {MAX_APPROVAL_TTL}, not {approval_ttl}"
            )
        self._registry = registry
        self._tools = tools
        self._verifiers = verifiers
        self._guardian = guardian
        self._engine = engine
        self._repository = repository
        self._authorizations = authorizations
        self._approvals = approvals
        self._results = results
        self._audit = audit
        self._clock = clock
        self._ids = ids
        self._actor = actor
        self._assignments = assignments
        self._bell = bell
        self._authorization_ttl = authorization_ttl
        self._approval_ttl = approval_ttl
        self._sessions = sessions
        """The room of the guided sessions, asked for its word when a step a session wrote is
        decided (M13.9, ADR 0063; decision 29). Without one — a node, a test — nothing is ever
        covered by a session: every such step asks."""
        self._spending = SpendingGate(results, None) if spending is None else spending
        """The month's cap (M14.1, ADR 0057). Without one given, no cap: no call that spends goes
        out (decision B) — the safe default for an executor composed without it."""
        self._running_here = 0
        """How many tools run on this machine now, each from its start to its result stored."""
        self._browser_sites = browser_sites
        """``ELA_BROWSER_SITES``, the host names (M13.11, ADR 0075 §5): what the order of a read
        on a node carries — composed here from the settings the Core's own tool is built with, so
        the two roads are the same (ADR 0038 §3)."""
        self._pages = pages
        """**The room of the pages** (M13.11, S4; ADR 0082): for the pages held on a node — the
        take at the claim, the tenure at the delivery and at its renewal. Without one — a node, a
        test — no page is held on a node."""

        self._told_elsewhere = told_elsewhere
        """Whether somebody else tells the user of what a task asks (M14.7, ADR 0085 §2; decision
        158): the room of the projects, for a task of a project — it hears what the user asked of
        that project's bell, and whether they closed it to their phone. Without one, the bell rings
        here for every question."""
        self._references = references
        """Who knows the words behind the ids of a capability with ``references`` (M15.4, ADR 0088
        §2). Without one, nothing that needs them runs."""

    def running_here(self) -> bool:
        """Whether a tool runs on this machine now: the status of ``local`` (M13.3, ADR 0048 §13).

        From the start of the tool to its result stored, and nothing else: a step that waits for
        the user's yes is ``RUNNING`` and occupies nothing — the node's own ``BUSY`` is the time a
        tool of its runs. In memory, because it is a fact of this process: a process that died ran
        nothing, and the next one starts at zero. The one module that runs a tool here is this one
        (rule 16), so this is the one place that can say it.
        """
        return self._running_here > 0

    async def execute(
        self, task_id: TaskId, step_id: StepId, *, placement: PlacementDecision
    ) -> Execution:
        """Run and verify the one capability of a RUNNING step of an EXECUTING task (ADR 0013
        §1–§9, ADR 0014 §3–§4), or resume what an earlier call left unfinished (ADR 0015 §5–§7).

        The arguments are the step's (``TaskStep.arguments``, ADR 0018), not the caller's: a
        retry is the *same* call and must run on the *same* arguments, or the targets an audit
        event records would not be the targets the tool acted on.

        ``placement`` is the orchestrator's decision about *this* step, and it is checked —
        once the step is known executable, before anything runs — rather than believed
        (:func:`~ela.devices.orchestrator.ensure_placed`,
        :class:`~ela.devices.errors.NotPlacedError`), ADR 0026 §2. Until M9.1 this was a bare
        ``device_id``, which said "here" without saying "for what": the executor had no way to
        tell a node the orchestrator chose from a node the caller invented, and *which node may
        see this content* (§57) was the one link in the permission chain guarded in a single
        place. The node the audit and the results record is now the one the decision names, so
        naming a node nobody chose has stopped being expressible.

        A retry is this same call again. The user's answer to a request this executor made is
        read from the :class:`~ela.ports.ApprovalStore`: the last GRANTED request of the step
        becomes the grant the call runs under. Preconditions that fail raise before anything is
        written: :class:`~ela.executive.errors.ExecutorError` (also for a request of this step
        that expired unanswered: it is never asked again, ADR 0015 §6),
        :class:`~ela.tasks.errors.UnknownStepError`, ``CapabilityNotFound``, ``ToolNotFound``,
        ``VerifierNotFound``, ``ApprovalMismatchError``.
        """
        task = await self._repository.get(task_id)
        if task.state in TERMINAL_STATES:
            # The task ended between the runner's read and this one (M6.3c, ADR 0054 §6): no tool
            # runs, and the step it was about is closed from what the stores say.
            return await self._closed_on_arrival(task, step_id)
        if task.state is not TaskState.EXECUTING:
            raise ExecutorError(task_id, f"a tool needs an EXECUTING task, not {task.state.value}")
        graph = await self._engine.graph(task_id)
        closed = await self._closed_by_unfinished_verification(task, graph, step_id)
        if closed is not None:
            return closed
        step, spec, tool, verifier, arguments, targets = self._prepared(task_id, graph, step_id)
        if spec.references and task.errand != spec.id:
            # What only ELA may ask for (M15.4, ADR 0088 §6): a plan that got past the two doors
            # finds this one shut. The task says it, and no route writes that field.
            raise ExecutorError(task_id, f"only ELA may use {spec.id}, in a task it gave itself")
        stop = StopOfTask(self._engine.stop_signal(task_id), tool.stop_point.here)
        # Where, once it is settled that there is something to run and before anything runs.
        # After the lookups, so a step with no tool still says so with its own error rather than
        # as a node that cannot host it; before the first read of the results, so a caller with
        # somebody else's placement leaves no trace (ADR 0026 §3).
        device = ensure_placed(placement, task_id, step_id)
        device_id = device.id
        # Whether a policy that covers only the Core may cover this step (M13.14, ADR 0068): the
        # same criterion as the line of D1 below, the id of ``local``.
        on_the_core = device_id == LOCAL_DEVICE_ID
        # A node that verifies on its own machine is a machine ELA has not looked at: the question
        # names it, and says what the plan asserts instead of what the Core's disk holds (M13.3).
        there: Device | None = None
        if _verified_there(verifier, device_id):
            there = device

        started, settled = await self._stored(task_id, step_id)
        if settled:  # the tool ran in an earlier call: resume from the first missing write
            return await self._resume(
                task, graph, step, tool, verifier, arguments, targets, settled[0]
            )
        if started:  # ADR 0021 §2: it was started and never reported. It is not started again.
            return await self._interrupted(task, graph, step, tool, targets, started[0])

        now = self._clock.now()
        requests = [a for a in await self._approvals.for_task(task_id) if a.step_id == step_id]
        pending = [a for a in requests if a.status is ApprovalStatus.PENDING]
        if pending:  # asked in an earlier call, the task never waited on it (ADR 0015 §6)
            request = pending[-1]
            if request.expires_at is not None and request.expires_at <= now:
                raise ExecutorError(
                    task_id,
                    f"approval {request.id} for step {step_id} expired at "
                    f"{request.expires_at.isoformat()} unanswered; it is not asked again",
                )
            task = await self._engine.request_approval(task_id, request)
            return Execution(task, step_id, graph, None, None, None, request, None)
        granted = [a for a in requests if a.status is ApprovalStatus.GRANTED]
        authorization: Authorization | None
        author: PlanAuthor | None = None
        session: SessionCover | None = None
        named: JsonMapping | None = None
        answered = granted[-1].responded_at if granted else None
        if granted:
            authorization, uses = await self._grant(granted[-1], task, step, spec, now)
            # What the question named, handed to the tool with the yes it was asked for (M13.10,
            # ADR 0065): read from the approval that gives the grant, and from nowhere else.
            named = _named(granted[-1])
        else:
            # The room's word, read now and never kept (M13.9, decision 29): a session covers
            # the reads its model wrote for as long as it is open, and a session that is over
            # covers nothing — the step asks, as it always did.
            author, session = await self._covered(task_id, spec)
            if session is None:
                authorization, uses = await self._find_authorization(
                    spec, arguments, targets, task, step, now, on_the_core
                )
            else:
                authorization, uses = None, 0

        # The ids become words here, and once: the Guardian judges the words, the worst case and the
        # tool have the same ones, and everything that is written has the ids (M15.4, ADR 0088 §2).
        words = await self._words(spec, tool, arguments) if spec.references else arguments
        if isinstance(words, ErrorMetadata):
            graph = await self._engine.fail_step(
                task_id, step_id, words, stopped_if_ended=NOT_ACTED_REASON
            )
            return Execution(task, step_id, graph, None, None, None, None, None)

        decision = await self._guardian.authorize(
            spec,
            words,
            task=task,
            step=step,
            authorization=authorization,
            authorization_uses=uses,
            author=author,
            session=session,
            device_id=device_id,
        )
        if decision.outcome is PermissionOutcome.DENIED:
            task = await self._engine.deny(task_id, decision=decision)
            # The denied step did not act: it closes CANCELLED, never left RUNNING in a task
            # that has ended (M6.3c, ADR 0054 §4).
            graph = await self._engine.stop_step(
                task_id, step_id, reason=f"denied: {decision.reason}"
            )
            return Execution(task, step_id, graph, decision, authorization, None, None, None)
        if decision.outcome is PermissionOutcome.REQUIRES_APPROVAL:
            return await self._ask(
                task,
                graph,
                step,
                spec,
                arguments,
                decision,
                authorization,
                decision.reason,
                answered=answered,
                there=there,
                on_the_core=on_the_core,
            )

        if stop.is_set():
            # The executor's own listening, before the grant (ADR 0054 §3): a task stopped before
            # its tool is called spends no yes and writes no STARTED record.
            return await self._closed_without_acting(task_id, step_id, decision, authorization)
        if (
            authorization is not None
            and authorization.approval_id is None
            and (
                decision.metadata.get("rule") == Rule.APPROVAL_UNLESS_POLICY.value
                or (spec.policy_terms is not None and spec.policy_terms.may_be_beyond)
            )
        ):
            # **A policy is spent only on what would succeed now** (M13.14, ADR 0068; decision 24
            # of the review): no question was composed, so the tool's prospect — the one ADR 0045
            # §6-bis reads before a question — is read here, before the use is spent. A refusal
            # fails the step with the tool's code: no use spent, no tool, nothing written. Only for
            # a ``HIGH`` under a policy; a guided session covered by one stays as M13.12 made it.
            # **The prospect of a covered call** (M13.15, ADR 0071; answer 39): the same refusals,
            # and nothing only a question needs — an upload reads no byte of its file here.
            # **Or it says that no policy is enough for the call as it is now** (M14.7, ADR 0085
            # §4), for a capability whose terms let it, at any level: then the user is asked.
            prospect = await (
                tool.prospect_covered(arguments, task.id)
                if there is None
                else tool.asserted(arguments, task.id, there.id)
            )
            if prospect.refusal is not None:
                return await self._fail(task, graph, decision, authorization, prospect.refusal)
            if prospect.beyond is not None:
                return await self._ask(
                    task,
                    graph,
                    step,
                    spec,
                    arguments,
                    decision,
                    authorization,
                    prospect.beyond,
                    # Of a policy, and so of no answer: nobody was asked for this step, and there
                    # is no yes that could have expired (M4.3b, ADR 0090 §2).
                    answered=None,
                    there=there,
                    on_the_core=on_the_core,
                )
        consumed: int | None = None
        if authorization is not None and decision.metadata.get("rule") in _CONSUMING_RULE_VALUES:
            try:
                consumed = await self._authorizations.consume(
                    authorization.id, now=decision.created_at
                )
            except AuthorizationNotUsableError as unusable:
                return await self._ask(
                    task,
                    graph,
                    step,
                    spec,
                    arguments,
                    decision,
                    authorization,
                    unusable.reason,
                    answered=answered,
                    there=there,
                    on_the_core=on_the_core,
                )
            except NotFoundError:
                vanished = ErrorMetadata(
                    code=GRANT_VANISHED,
                    message=f"authorization {authorization.id} vanished before it was consumed",
                    tool_name=tool.name,
                )
                return await self._fail(task, graph, decision, authorization, vanished)

        spent = None if consumed is None or authorization is None else authorization.id
        if device_id != LOCAL_DEVICE_ID:
            # The line of D1: everything after this happens on another machine (ADR 0038 §2). The
            # criterion is the id and not the network: ``local``'s is the one id of the system that
            # is deterministic *because it is this machine*, and every other one the Core minted.
            assignment = await self._assignments.assign(decision, placement, authorization_id=spent)
            return Execution(
                task,
                step_id,
                graph,
                decision,
                authorization,
                None,
                None,
                None,
                assignment=assignment,
            )
        record: ExecutionResult | None = None
        if not tool.idempotent:
            opened = await self._start_record(tool, decision, device_id, spent, words)
            if isinstance(opened, Refusal):
                return await self._denied_by_cap(task_id, step_id, decision, authorization, opened)
            record = opened
        await self._sensor_activated(spec, decision, device_id)
        result = await self._run_here(tool, decision, words, device_id, spent, record, stop, named)
        if isinstance(result, ErrorMetadata):
            return await self._fail(task, graph, decision, authorization, result)
        return await self._settled(
            task,
            graph,
            Prepared(step, spec, tool, verifier, arguments, targets),
            decision,
            authorization,
            result,
            consumed,
        )

    async def _words(
        self, spec: CapabilitySpec, tool: ToolPort, ids: JsonMapping
    ) -> JsonMapping | ErrorMetadata:
        """What the ids of a step stand for, or why there is nothing: **never what it was asked
        with, nor what somebody was told** (M15.4, ADR 0088 §2). An error nobody foresaw may quote
        what it was given, so of that one only its name is kept."""

        def error(code: str, message: str) -> ErrorMetadata:
            return ErrorMetadata(code=code, message=message, tool_name=tool.name)

        if self._references is None or not are_references(spec, ids):
            return error(REFERENCES_INVALID, f"the plan does not say which {spec.id} is about")
        try:
            return await self._references.resolve(spec.id, ids)
        except UnresolvedError as unresolved:
            return error(unresolved.code, unresolved.message)
        except Exception as wrong:
            return error(TOOL_EXCEPTION, type(wrong).__name__)

    async def _run_here(
        self,
        tool: ToolPort,
        decision: PermissionDecision,
        arguments: JsonMapping,
        device_id: DeviceId,
        spent: AuthorizationId | None,
        record: ExecutionResult | None,
        stop: StopOfTask,
        named: JsonMapping | None = None,
    ) -> ExecutionResult | ErrorMetadata:
        """The tool on this machine and its result stored: the span :meth:`running_here` counts.

        The error of the step when the tool refused the decision, and no result then: nothing ran.
        **For a call that spends its reservation is closed first** (:func:`_never_left`; M14.1d, ADR
        0091): a step that has failed is never walked again, so the other order would leave the
        month holding what never left. The result of a tool with a point says whether the tool
        passed it (:data:`POINT`, M6.3c).
        """
        self._running_here += 1
        try:
            spends = record is not None and record.worst_case is not None
            produced = await self._run_tool(
                tool, decision, arguments, stop, spends=spends, named=named
            )
            if produced is None:
                refused = _refusal(tool, decision, "the Core's clock")
                if record is not None and spends:
                    await self._results.add(
                        _never_left(
                            record,
                            refused,
                            id=ExecutionId(self._ids.new_uuid()),
                            now=self._clock.now(),
                        )
                    )
                return refused
            produced = _as_text(_counted(tool, produced), tool)
            metadata = dict(produced.metadata)
            if record is not None:
                metadata[STARTED_ID] = str(record.id)
            if tool.stop_point.here is not None:
                acted = stop.passed and produced.status is not ExecutionStatus.CANCELLED
                metadata[POINT] = PASSED if acted else NOT_REACHED
            result = produced.model_copy(
                update={
                    "device_id": device_id,
                    "decision_id": decision.id,
                    "authorization_id": spent,
                    "metadata": metadata,
                }
            )
            # A provider's spend limit that stopped the call: what ELA counted, beside the fact. And
            # the input the call was billed for, against the one it reserved (M14.1d, ADR 0091).
            result = await self._spending.counted(result, self._clock.now(), record)
            await self._results.add(result)
            return result
        finally:
            self._running_here -= 1

    # ----------------------------------------------------------------------------------
    # The three instants of a call that runs elsewhere (ADR 0038 §2)
    # ----------------------------------------------------------------------------------

    async def begin(self, assignment_id: AssignmentId, device_id: DeviceId) -> Claimed:
        """The node takes the work: the claim, then the two writes of the claim (ADR 0038 §11).

        The order is the claim **first**: a death between the two leaves work taken with no
        STARTED record — an order that never went out — and the expiry releases the step (window
        ``A4``). The other way round would leave a STARTED record with no claim, and the next claim
        would write the step's second one, against the index of migration ``0007``.

        The STARTED record is born **here and not in** ``run`` (M12.1, D14): until a node takes the
        work nothing can have acted, so a step whose offer nobody claimed is placed again whatever
        its tool. And it is born for a tool that is **not relocatable** (M13.3, ADR 0048), not for
        one that is not idempotent: a claim that expires with the record is closed ``interrupted``,
        one without it is placed again — maybe on another machine, where ``fs.read``'s path is
        another file. ``SENSOR_ACTIVATED`` is written for a capability that turns one on — none that
        travels does today (D15), and the call is here so that the day one does, it is written
        where the sensor is turned on.

        Raises what the service raises for work that cannot be taken: unknown
        (``NotFoundError``), another node's, not offered any more, expired, or a node whose hands
        are already full (``AssignmentNodeBusyError``).
        """
        offer = await self._assignments.held(assignment_id)
        if (await self._repository.get(offer.task_id)).state in TERMINAL_STATES:
            # The task ended before any node took the work (M6.3c, ADR 0054 §9): the offer is
            # withdrawn, the step closed, and the node is told there is nothing to take.
            await self.close_open_step(offer.task_id)
            raise AssignmentStateError(assignment_id, AssignmentState.WITHDRAWN)
        graph = await self._engine.graph(offer.task_id)
        step, spec, tool, verifier, arguments, _ = self._prepared(
            offer.task_id, graph, offer.step_id
        )
        worst = await tool.worst_case(arguments)
        if worst is not None:
            # The Core decides before it sends (decision B): a call the month could not let out
            # now is denied before the claim, the offer withdrawn as for a task that ended.
            seen = await self._spending.foresee(worst, self._clock.now())
            if isinstance(seen, Refusal):
                await self._engine.deny_by_cap(
                    offer.task_id, decision=offer.decision, reason=seen.reason, payload=seen.payload
                )
                await self.close_open_step(offer.task_id)
                raise AssignmentStateError(assignment_id, AssignmentState.WITHDRAWN)
        assignment = await self._assignments.claim(assignment_id, device_id)
        decision = assignment.decision
        reserved: WorstCase | None = None
        if not tool.relocatable:
            started = await self._start_record(
                tool, decision, device_id, assignment.authorization_id, arguments
            )
            if isinstance(started, Refusal):
                # Another call took the margin between the look and the claim: the task is denied
                # and no order leaves. The claim stays the node's until it lapses, with no STARTED
                # record — nothing acted, and nothing is paid (ADR 0057).
                await self._denied_by_cap(
                    assignment.task_id, assignment.step_id, decision, None, started
                )
                raise AssignmentStateError(assignment_id, AssignmentState.CLAIMED)
            reserved = started.worst_case
        await self._sensor_activated(spec, decision, device_id)
        # The boundary of a read (M13.11, ADR 0075 §5; answer 273): the declared sites, for
        # ``browser.read`` alone — a statement, so each arm is an arc of its own.
        sites: tuple[str, ...] | None = None
        if spec.id == BROWSER_READ:
            sites = self._browser_sites
        # **The chain of pages on a node** (M13.11, S4; ADR 0082), after the claim succeeded and
        # nothing refused it (the adversary after 322, 7): whether the step leaves its page, from
        # the plan by the room's function; and, for a step that continues, **the take** — the room
        # lets the tenure go, and hands the place the question showed (318, 320).
        leaves = False
        place: str | None = None
        if self._pages is not None:
            leaves = await self._pages.leaves(assignment.task_id, assignment.step_id)
            if arguments.get(CONTINUES) is True:
                place = await self._pages.taken(
                    assignment.task_id, device_id, assignment.authorization_id
                )
        # A verifier that reads the machine proves an effect only on the machine where it
        # happened, and a claim is always a node's: the node verifies, with the plan's conditions.
        return Claimed(
            assignment,
            tool.name,
            arguments,
            step.success_conditions if verifier.reads_the_machine else None,
            reserved,
            sites,
            leaves,
            place,
        )

    async def deliver(
        self, assignment_id: AssignmentId, device_id: DeviceId, envelope: Envelope
    ) -> Delivered:
        """The node brings the work back: the gate, the result the Core mints, the second half.

        One instant serves the gate and the writes (ADR 0013 §6): ``now`` is read once, so a
        delivery that passes is a delivery that was in time at the instant it was judged.

        The gate refuses, writes a ``DEVICE_REJECTED`` of the work with its reason, and raises —
        an unknown id or another node's (``not_assigned``, and the payload tells the two apart
        while the node gets one answer for both), work no longer taken, a delivery after the expiry
        (``late``), a task that closed while the node worked (``task_closed``), a second envelope
        where one was accepted (``delivery_conflict``). A *repeated* envelope is none of those: it
        is the same answer again, and what a death left unwritten is completed (window ``A9``).

        The order of the writes is the one that makes ``DELIVERED`` mean something: the outcome
        goes in the store first and the assignment is marked after, so *delivered implies the
        outcome is stored, or the step is already closed*; for a refusal the step is failed first
        and then marked. The reverse would leave a refusal a resume could not tell from an
        interruption. And before the step fails, the row that closes the reservation of a call that
        spends (M14.1d, ADR 0091).
        """
        check_envelope(envelope)
        now = self._clock.now()
        assignment = await self._gate(assignment_id, device_id, envelope, now)
        digest = envelope.digest
        if assignment.state is AssignmentState.DELIVERED:
            if assignment.delivery_digest != digest:
                await self._refuse(assignment, device_id, WorkRejection.DELIVERY_CONFLICT)
                raise DeliveryConflictError(assignment_id)
            # A replica neither registers nor renews a tenure: its answer reads the room (ADR
            # 0038 §12; the adversary of S4 rewritten, 5).
            again = await self._again(assignment)
            return again._replace(held=await self._tenure_of(assignment.id))
        task = await self._repository.get(assignment.task_id)
        graph = await self._engine.graph(assignment.task_id)
        # A task that ended while the node worked still takes the delivery of a step that is
        # RUNNING: the envelope was the point of no return, and the step closes as a normal one,
        # with its result written (M6.3c, ADR 0054 §9). A step no longer RUNNING has nothing to
        # deliver into.
        if graph.states[assignment.step_id] is not StepState.RUNNING:
            await self._refuse(
                assignment, device_id, WorkRejection.TASK_CLOSED, reported=envelope.status
            )
            raise AssignmentVoidError(assignment_id, task.state.value)
        ready = self._prepared(assignment.task_id, graph, assignment.step_id)
        # A node's numbers pass the same function a tool's do, before anything is written: a value
        # that is not an integer under a declared key is a ``ValueError``, which is a ``422``.
        audited_numbers(ready.tool.audit_numbers, envelope.output)
        # And what it says was killed, with its grammar (M13.11, ADR 0075 §7): another ``422``.
        killed_of(envelope.output)
        if envelope.verdict is not None and not ready.verifier.reads_the_machine:
            # The same door and for the same reason: a verdict about work the Core verifies here
            # is a node claiming to have decided something it was not asked (M13.3).
            raise ValueError(
                f"{ready.spec.id} is verified here, by the Core: the node was asked for no verdict"
            )
        if envelope.form in NOT_ACTED:
            # **The two forms of a tool that asks** (M13.11, ADR 0080): refused before anything is
            # written — a ``422`` — for a tool that does not ask, and «stopped» for a task that is
            # not final: a node cannot say a stop the Core did not write.
            if ready.tool.stop_point.on_a_node != QUESTION:
                raise ValueError(
                    f"{ready.spec.id} does not ask before its point: the form "
                    f"{envelope.form.value} is not one it can bring"
                )
            if envelope.form is Delivery.STOPPED and task.state not in TERMINAL_STATES:
                raise ValueError(
                    f"the task is {task.state.value}: a stop the Core did not write is not one"
                )
        if envelope.form is Delivery.REFUSED:
            return await self._refused_there(task, graph, ready, assignment, digest, now)
        started, _ = await self._stored(assignment.task_id, assignment.step_id)
        record = started[0] if started else None
        result = _as_text(self._minted(assignment, ready.tool, envelope, now, record), ready.tool)
        result = await self._spending.counted(result, now, record)
        fresh = await self._stored_once(result)
        marked = await self._assignments.deliver(assignment_id, device_id, digest=digest, now=now)
        if not fresh:  # window A8: the row was already there, so the writes after it may be missing
            again = await self._again(marked)
            return again._replace(held=await self._tenure_of(assignment_id))
        uses = (
            None
            if assignment.authorization_id is None
            else await self._authorizations.uses(assignment.authorization_id)
        )
        execution = await self._settled(task, graph, ready, None, None, result, uses)
        state = execution.graph.states[assignment.step_id]
        held = await self._held(envelope, marked, ready.tool, state)
        return Delivered(marked, state, execution, held)

    async def _held(
        self, envelope: Envelope, assignment: Assignment, tool: ToolPort, state: StepState
    ) -> datetime | None:
        """**«Held», accepted or not** (M13.11, S4; 296; the adversary of S4 rewritten, 14): only
        for a step that leaves its page — the plan says it, never the node —, **completed after its
        verdict**, in a task that is not final. A «held» not accepted is no refusal: the result is
        taken as any other, and the answer says the room holds nothing — the node closes."""
        if self._pages is None or envelope.held is None or state is not StepState.COMPLETED:
            return None
        if (await self._repository.get(assignment.task_id)).state in TERMINAL_STATES:
            return None
        if not await self._pages.leaves(assignment.task_id, assignment.step_id):
            return None
        return await self._pages.hold(
            assignment.task_id,
            assignment.step_id,
            machine=assignment.device_id,
            assignment=assignment.id,
            place=envelope.held,
            profile=getattr(tool, "profile", False) is True,
        )

    async def no_page(self, task_id: TaskId, step_id: StepId) -> Task:
        """**A step that continues on a page the room holds nowhere** (M13.11, S4; answer 291; the
        adversary of S4 rewritten, 3): failed here, the one that fails a step, with
        ``browser.no_page_to_continue`` — before any question, and with no yes spent. The moves are
        the ones the states allow: the task started if it is ``QUEUED``, the step started with no
        machine if it is ``PENDING`` — from ``PENDING`` a step goes only to ``RUNNING`` or
        ``CANCELLED`` —, then failed."""
        task = await self._repository.get(task_id)
        if task.state is TaskState.QUEUED:
            task = await self._engine.start(task_id)
        graph = await self._engine.graph(task_id)
        if graph.states[step_id] is StepState.PENDING:
            await self._engine.start_step(task_id, step_id)
        spec = self._registry.get(graph.graph.step(step_id).required_capabilities[0])
        tool = self._tools.get(spec.id)
        await self._engine.fail_step(
            task_id,
            step_id,
            ErrorMetadata(
                code=NO_PAGE_TO_CONTINUE,
                message=(
                    f"the step continues on the page its task kept, and no machine holds it any "
                    f"more: {tool.name} has nothing to continue on, and no question is asked"
                ),
                tool_name=tool.name,
            ),
        )
        return await self._repository.get(task_id)

    async def _tenure_of(self, assignment: AssignmentId) -> datetime | None:
        return None if self._pages is None else await self._pages.tenure(assignment)

    async def holding(self, assignment_id: AssignmentId, device_id: DeviceId) -> Holding | None:
        """**The renewal of a delivered assignment: a reading of the room** (M13.11, S4; ADR 0082;
        292, 318): no heartbeat, no ``UPDATE``, nothing in the audit. ``None`` for work that is not
        ``device_id``'s or not delivered — the caller's renewal of today answers that, as today.
        **Held** while the room holds the page this assignment left, until the end it names; or,
        **after the take, while the assignment of the step that continues is alive** and its task
        is not final, until that assignment's expiry — the closing does not race the take, and an
        assignment alive outlives a restart of the Core (the adversary after 322, 6)."""
        try:
            assignment = await self._assignments.held(assignment_id)
        except NotFoundError:
            return None
        if assignment.device_id != device_id or assignment.state is not AssignmentState.DELIVERED:
            return None
        if self._pages is None:
            return Holding(held=False)
        until = await self._pages.tenure(assignment.id)
        if until is not None:
            return Holding(held=True, until=until)
        task = await self._repository.get(assignment.task_id)
        after = following((await self._repository.plan(task.id)).steps, assignment.step_id)
        if after is None or task.state in TERMINAL_STATES:
            return Holding(held=False)
        stand = await self._assignments.standing(task.id, after.id)
        if stand.standing is Standing.LIVE and stand.assignment is not None:
            return Holding(held=True, until=stand.assignment.expires_at)
        return Holding(held=False)

    async def page_of(self, task_id: TaskId) -> PageOf | None:
        """**Where the page of** ``task_id`` **is, and until when** (M13.11, S4; point 13; 293):
        held by the room — on the Core or on a node — until the end it names; or, after the take,
        **in use** by the step that continues, while its assignment lives (318; the adversary after
        322, 9: «in uso» from the assignment). ``None``: no page, or no room."""
        if self._pages is None:
            return None
        for one in await self._pages.waiting():
            if one.task == task_id:
                return PageOf(one.machine, one.until)
        task = await self._repository.get(task_id)
        if task.plan_id is None or task.state in TERMINAL_STATES:
            return None
        for step in (await self._repository.plan(task_id)).steps:
            if step.arguments.get(CONTINUES) is not True:
                continue
            stand = await self._assignments.standing(task_id, step.id)
            if stand.standing is Standing.LIVE and stand.assignment is not None:
                return PageOf(stand.assignment.device_id, None, in_use=True)
        return None

    async def finish(self, task_id: TaskId, step_id: StepId) -> Execution:
        """The second half alone, for a step whose node left something behind (ADR 0038 §2).

        The rows of ``execute`` up to the targets, and the resume — **without**
        :func:`~ela.devices.ensure_placed`: that function guards *where a tool runs*, and here no
        tool runs. Called by the runner when an expiry left a STARTED record or an outcome in the
        store, and by a repeated delivery that has writes to complete.

        Neither an outcome nor a STARTED record is an :class:`ExecutorError`: the step was to be
        released, not finished, and a doubt is a failure (§33).
        """
        task = await self._repository.get(task_id)
        if task.state in TERMINAL_STATES:
            return await self._closed_on_arrival(task, step_id)
        if task.state is not TaskState.EXECUTING:
            raise ExecutorError(
                task_id, f"finishing a step needs an EXECUTING task, not {task.state.value}"
            )
        graph = await self._engine.graph(task_id)
        closed = await self._closed_by_unfinished_verification(task, graph, step_id)
        if closed is not None:
            return closed
        ready = self._prepared(task_id, graph, step_id)
        started, settled = await self._stored(task_id, step_id)
        if settled:
            return await self._resume(
                task,
                graph,
                ready.step,
                ready.tool,
                ready.verifier,
                ready.arguments,
                ready.targets,
                settled[0],
            )
        if started:
            return await self._interrupted(
                task, graph, ready.step, ready.tool, ready.targets, started[0]
            )
        raise ExecutorError(
            task_id,
            f"step {step_id} has neither an outcome nor a started record: nothing ran on it, so "
            "it was to be released and not finished",
        )

    async def close_open_step(self, task_id: TaskId) -> Execution | None:
        """Close the step a task that has **ended** left RUNNING, from what the stores say (M6.3c,
        ADR 0054 §5); ``None`` when there is none, or a node still holds it.

        The reading of :meth:`finish`: an outcome → the resume, which closes it as a normal step if
        the tool acted and ``CANCELLED`` if it did not; a STARTED record alone →
        ``execution.interrupted``; an offer nobody took → withdrawn, and ``CANCELLED``; a live claim
        → nothing, the node's delivery or expiry closes it; a lapsed one → expired, then as above;
        nothing at all → ``CANCELLED``. **The caller holds the lock of the task**: the executor has
        none of its own (ADR 0015 §8), and a second caller at the same time would write twice.
        """
        task = await self._repository.get(task_id)
        if task.state not in TERMINAL_STATES:
            raise ExecutorError(
                task_id, f"an open step is closed in a task that has ended, not {task.state.value}"
            )
        if task.plan_id is None:
            # Stopped before it had a plan — CREATED, or PLANNING while ELA planned it: no step was
            # ever open. Until M6.3d the graph was asked for, and the stop answered 404
            # (ADR 0058 §11).
            return None
        graph = await self._engine.graph(task_id)
        running = [step for step, state in graph.states.items() if state is StepState.RUNNING]
        if not running:
            return None
        step_id = running[-1]
        stand = await self._assignments.standing(task_id, step_id)
        if stand.standing is Standing.LIVE:
            assert stand.assignment is not None
            if stand.assignment.state is not AssignmentState.OFFERED:
                return None
            withdrawn = await self._assignments.withdraw(stand.assignment)
            if withdrawn.state is not AssignmentState.WITHDRAWN:
                return None
        started, settled = await self._stored(task_id, step_id)
        if settled:
            ready = self._prepared(task_id, graph, step_id)
            return await self._resume(
                task,
                graph,
                ready.step,
                ready.tool,
                ready.verifier,
                ready.arguments,
                ready.targets,
                settled[0],
            )
        if stand.standing is Standing.LAPSED:
            assert stand.assignment is not None
            await self._assignments.close_lapsed(stand.assignment)
        if started:
            ready = self._prepared(task_id, graph, step_id)
            return await self._interrupted(
                task, graph, ready.step, ready.tool, ready.targets, started[0]
            )
        graph = await self._engine.stop_step(task_id, step_id, reason=NOT_ACTED_REASON)
        return Execution(task, step_id, graph, None, None, None, None, None)

    async def close_every_open_step(self) -> Closing:
        """Close the open step of every task that has ended (M6.3c, decision 2 of the review).

        Called at start-up, after ``recover()`` and before the server takes a request: nothing else
        runs, so no lock is needed. It closes what ``recover()`` ended — the orphan, the expired
        question —, what a crash left between the end of a task and the close of its step, and the
        rows written before M6.3c. **Since M15.4 it asks the repository which tasks they are**
        (ADR 0088 §1): it read the plan and the trail of every task that had ever ended, and ELA
        gives itself tasks every day.
        """
        left = await self._repository.left_running(
            states=TERMINAL_STATES, moves=frozenset(STEP_EVENTS)
        )
        closed = [one for one in left if await self.close_open_step(one) is not None]
        return Closing(len(left), len(closed))

    async def halt(self, task_id: TaskId) -> Halt | None:
        """What the step in progress had done when the task was stopped (M6.3c, ADR 0054 §7):
        ``None`` for a task that is not CANCELLED, or that no step was in progress for.

        The trail and the audit, through the pure :func:`~ela.tasks.halt.halt_of`; and, for a step
        still open, the position of a node's claim: a lapsed one means nobody is executing the
        step, and the answer is ``UNKNOWN``, never ``FINISHING`` (decision 15 of the review).
        """
        task = await self._repository.get(task_id)
        if task.state is not TaskState.CANCELLED:
            return None
        trail = await self._repository.events(task_id)
        audit = await self._audit.read(task_id=task_id)
        found = halt_of(trail, audit, interrupted=EXECUTION_INTERRUPTED)
        if found is Halt.FINISHING:
            step = in_progress_at_stop(trail)
            assert step is not None
            if (await self._assignments.standing(task_id, step)).standing is Standing.LAPSED:
                return Halt.UNKNOWN
        return found

    async def _closed_on_arrival(self, task: Task, step_id: StepId) -> Execution:
        """A call that found its task ended: no tool runs, and the open step is closed."""
        closed = await self.close_open_step(task.id)
        if closed is not None:
            return closed
        return Execution(task, step_id, await self._engine.graph(task.id), *_NOTHING_DONE)

    async def _closed_without_acting(
        self,
        task_id: TaskId,
        step_id: StepId,
        decision: PermissionDecision,
        authorization: Authorization | None,
    ) -> Execution:
        """The task was stopped before the tool was called: the step closes CANCELLED, and the
        grant is not spent (ADR 0054 §3)."""
        graph = await self._engine.stop_step(task_id, step_id, reason=NOT_ACTED_REASON)
        task = await self._repository.get(task_id)
        return Execution(task, step_id, graph, decision, authorization, None, None, None)

    # ----------------------------------------------------------------------------------
    # The gate of a delivery, and what it refuses
    # ----------------------------------------------------------------------------------

    async def _gate(
        self,
        assignment_id: AssignmentId,
        device_id: DeviceId,
        envelope: Envelope,
        now: datetime,
    ) -> Assignment:
        """The work this delivery is about, or the refusal that says why it is not (ADR 0038 §12).

        A ``DELIVERED`` row comes back: whether it is the same envelope or another one is the
        caller's question, and the digest is the only thing that can answer it.

        The three ways work is "not this node's" — unknown, another's, not taken any more — are
        :meth:`~ela.executive.assignments.Assignments.mine`'s: one door for a delivery and a
        renewal, one error with one message, and the difference kept in the audit
        (``assignment_known``).
        """
        assignment = await self._assignments.mine(
            assignment_id,
            device_id,
            states=frozenset({AssignmentState.CLAIMED, AssignmentState.DELIVERED}),
        )
        if assignment.state is AssignmentState.DELIVERED:
            return assignment
        if assignment.expires_at <= now:
            await self._refuse(assignment, device_id, WorkRejection.LATE, reported=envelope.status)
            raise AssignmentExpiredError(assignment_id, assignment.expires_at)
        return assignment

    async def _refuse(
        self,
        assignment: Assignment,
        device_id: DeviceId,
        reason: WorkRejection,
        *,
        reported: ExecutionStatus | None = None,
    ) -> None:
        """A refusal on the way of the work, about an assignment the Core knows (ADR 0038 §12)."""
        await self._assignments.reject(
            device_id,
            reason,
            assignment_id=assignment.id,
            task_id=assignment.task_id,
            reported=reported,
        )

    async def _refused_there(
        self,
        task: Task,
        graph: GraphState,
        ready: Prepared,
        assignment: Assignment,
        digest: str,
        now: datetime,
    ) -> Delivered:
        """The tool refused the decision on the node: the step fails as it fails here (row 16) —
        and, as here, the row that closes the reservation of a call that spends comes first, with
        the deterministic id of a delivery: an envelope that comes twice writes it once (M14.1d,
        ADR 0091). The node says no reason, and the Core knows it: only a decision that expired is
        refused there (:func:`~ela.tools.base.check_decision`)."""
        refused = _refusal(
            ready.tool,
            assignment.decision,
            f"the clock of node {assignment.device_id}",
            device_id=assignment.device_id,
        )
        started, _ = await self._stored(assignment.task_id, assignment.step_id)
        if started and started[0].worst_case is not None:
            await self._stored_once(
                _never_left(started[0], refused, id=_delivered_id(assignment), now=now)
            )
        moved = await self._engine.fail_step(
            task.id, assignment.step_id, refused, stopped_if_ended=NOT_ACTED_REASON
        )
        marked = await self._assignments.deliver(
            assignment.id, assignment.device_id, digest=digest, now=now
        )
        return Delivered(
            marked,
            moved.states[assignment.step_id],
            Execution(
                task, assignment.step_id, moved, None, None, None, None, None, assignment=marked
            ),
        )

    async def _again(self, assignment: Assignment) -> Delivered:
        """The same envelope a second time: the same answer, and nothing written twice.

        A network that retries is not an action (ADR 0016 §6). What it may be is a first delivery
        whose later writes a death swallowed (windows ``A8``, ``A9``): if the step is still RUNNING
        there is something to complete, and :meth:`finish` completes it from the first write that is
        missing. Otherwise nothing happens at all.
        """
        graph = await self._engine.graph(assignment.task_id)
        state = graph.states[assignment.step_id]
        if state is not StepState.RUNNING:
            return Delivered(assignment, state, None)
        execution = await self.finish(assignment.task_id, assignment.step_id)
        return Delivered(assignment, execution.graph.states[assignment.step_id], execution)

    def _minted(
        self,
        assignment: Assignment,
        tool: ToolPort,
        envelope: Envelope,
        now: datetime,
        record: ExecutionResult | None,
    ) -> ExecutionResult:
        """The result the Core builds from what a node said (ADR 0038 §4; dec. B).

        The node's half is what its tool produced — the status, the output, the error, the usage,
        and a duration it reports because the Core could only measure the network. Everything that
        places the run in the chain of §32 is the Core's: a deterministic ``id`` per assignment,
        ``created_at`` at the gate's instant, and the stamp of the call from the assignment itself.
        The node's own instants travel in ``metadata["node"]``, as reported data and not as an
        instant of the chain.
        """
        error = envelope.error
        status = envelope.status
        metadata_point: dict[str, JsonValue] = {}
        if envelope.form is Delivery.STOPPED:
            # The result of a stop (ADR 0054 §4), stamped as every delivered result is: the
            # deterministic id, the gate's instant, the call's stamp — a repeated envelope is the
            # same result (the adversary of the stop, 4).
            status = ExecutionStatus.CANCELLED
            error = ErrorMetadata(
                code=EXECUTION_STOPPED,
                message=f"the task was stopped before {tool.name} acted, on the node",
                tool_name=tool.name,
                device_id=assignment.device_id,
            )
            metadata_point = {POINT: NOT_REACHED}
        if envelope.form is Delivery.UNANSWERED:
            status = ExecutionStatus.FAILED
            error = ErrorMetadata(
                code=NODE_UNANSWERED,
                message=(
                    f"the Core gave no answer that the node could read before the point of "
                    f"{tool.name}, and the node did not pass it"
                ),
                tool_name=tool.name,
                device_id=assignment.device_id,
                retryable=True,
                # Why, before what, how long (M13.11, 340; ADR 0080): what the node measured, in
                # the details the API serves; nothing from a node with the code of before.
                details={} if envelope.unanswered is None else envelope.unanswered.as_json(),
            )
            metadata_point = {POINT: NOT_REACHED}
        if envelope.form is Delivery.EXCEPTION:
            # The form ``_run_tool`` gives an exception here, built here for the same reason: the
            # type's name is information, its message is the user's content (§57).
            error = ErrorMetadata(
                code=TOOL_EXCEPTION, message=str(envelope.exception), tool_name=tool.name
            )
            status = ExecutionStatus.FAILED
        assert status is not None  # check_envelope: a result reports one, an exception is FAILED
        if status is not ExecutionStatus.SUCCEEDED and error is None:
            error = ErrorMetadata(
                code=NODE_UNEXPLAINED_FAILURE,
                message=(
                    f"node {assignment.device_id} reported a failure of {tool.name} and did not "
                    "say why"
                ),
                tool_name=tool.name,
                device_id=assignment.device_id,
            )
        metadata: dict[str, JsonValue] = {"node": dict(envelope.node), **metadata_point}
        if record is not None:
            metadata[STARTED_ID] = str(record.id)
        if envelope.verdict is not None:
            metadata[VERDICT] = envelope.verdict.as_json()
        return ExecutionResult(
            id=_delivered_id(assignment),
            created_at=now,
            capability_id=assignment.decision.capability_id,
            status=status,
            task_id=assignment.task_id,
            step_id=assignment.step_id,
            tool_name=tool.name,
            device_id=assignment.device_id,
            decision_id=assignment.decision.id,
            authorization_id=assignment.authorization_id,
            output=envelope.output,
            error=error,
            usage=envelope.usage,
            duration_ms=envelope.duration_ms,
            metadata=metadata,
        )

    async def _stored_once(self, result: ExecutionResult) -> bool:
        """Store ``result``; ``False`` if its deterministic id was already there (window ``A8``)."""
        try:
            await self._results.add(result)
        except AlreadyExistsError:
            return False
        return True

    # ----------------------------------------------------------------------------------
    # What both halves share
    # ----------------------------------------------------------------------------------

    async def _covered(
        self, task_id: TaskId, spec: CapabilitySpec
    ) -> tuple[PlanAuthor | None, SessionCover | None]:
        """Who wrote the plan of ``task_id`` and, if a guided session did and is open and declares
        ``spec`` as what it covers, the room's word about it (M13.9, ADR 0063; decision 29).

        **The word is the room's, read at this moment**: this is the one place it is asked for,
        and nothing here keeps it. It is handed to the Guardian only for the capability the
        session's own capability declares — an ``act`` of the session is ``HIGH``, no session
        covers it, and handing the word over for it would be an incoherence the Guardian denies:
        the act **asks**, as it always did — unless a policy of the gesture's own capability covers
        it, which the search of the grants finds (M13.14, ADR 0068 §8). The Guardian checks every
        part of the fact again.
        """
        if self._sessions is None:
            return None, None
        author = (await self._repository.plan(task_id)).author
        if author.by is not PlanAuthorKind.SESSION or author.session is None:
            return author, None
        attested = await self._sessions.attest(author.session)
        if attested is None:
            return author, None
        try:
            declared = self._registry.get(attested.capability_id).covers
        except NotFoundError:
            return author, None
        if declared is None or declared.capability_id != spec.id:
            return author, None
        return author, attested

    def _prepared(self, task_id: TaskId, graph: GraphState, step_id: StepId) -> Prepared:
        """The step and what one call needs to act on it (rows 3–5 of the pipeline).

        One implementation for the local path, the claim, the delivery and ``finish``: the half
        that runs elsewhere must ask exactly what the half that runs here asked, and a second copy
        of these checks is how the two would stop agreeing.
        """
        step = graph.graph.step(step_id)
        state = graph.states[step_id]
        if state is not StepState.RUNNING:
            raise ExecutorError(
                task_id, f"step {step_id} is {state.value}, not RUNNING: start the step first"
            )
        # The preconditions are one function since M14.2 (ADR 0058): the Planner and the hand
        # route ask it before a plan comes in, and this is where the same answer is enforced.
        ready = readiness(
            step, capabilities=self._registry, tools=self._tools, verifiers=self._verifiers
        )
        if isinstance(ready, Unready):
            if ready.error is not None:
                raise ready.error
            if ready.outside:
                # The executor quotes the conditions, as it always did: the plan is the caller's.
                checker = self._verifiers.get(step.required_capabilities[0]).name
                raise ExecutorError(
                    task_id,
                    f"step {step_id} names success conditions {checker} cannot check: "
                    f"{', '.join(ready.outside)}; an action that cannot be verified is not "
                    "executed",
                )
            raise ExecutorError(task_id, f"step {step_id} {ready.said}")
        spec, tool, verifier = ready
        return Prepared(
            step, spec, tool, verifier, step.arguments, tuple(targets_of(spec, step.arguments))
        )

    async def _stored(
        self, task_id: TaskId, step_id: StepId
    ) -> tuple[tuple[ExecutionResult, ...], tuple[ExecutionResult, ...]]:
        """The STARTED records and the outcomes of the step; more than one of either is a doubt."""
        started, settled = _split(await self._results.for_step(task_id, step_id))
        if len(settled) > 1 or len(started) > 1:
            raise ExecutorError(
                task_id,
                f"step {step_id} has {len(settled)} results and {len(started)} started records; "
                "a step runs once",
            )
        return started, settled

    async def _closed_by_unfinished_verification(
        self, task: Task, graph: GraphState, step_id: StepId
    ) -> Execution | None:
        """ADR 0015 §7: a step FAILED by a verification whose task was never failed with it."""
        if graph.states[step_id] is not StepState.FAILED:
            return None
        unfinished = await self._unfinished_verification_failure(task.id, step_id)
        if unfinished is None:
            return None
        return Execution(
            await self._engine.fail(task.id, unfinished),
            step_id,
            graph,
            None,
            None,
            None,
            None,
            None,
        )

    async def _settled(
        self,
        task: Task,
        graph: GraphState,
        ready: Prepared,
        decision: PermissionDecision | None,
        authorization: Authorization | None,
        result: ExecutionResult,
        uses: int | None,
    ) -> Execution:
        """The second half, once the outcome is in the store: audit, verify, close (rows 19–22).

        The **one** implementation of what happens after a tool ran, wherever it ran (ADR 0038 §2).
        The insert of the result is the caller's and not this method's, because a delivery has to
        mark the assignment between the two writes: *delivered* must imply *the outcome is stored*,
        and a method that did both could not be asked to stop in the middle.
        """
        await self._record_execution(ready.tool, result, ready.targets, uses)
        if result.status is not ExecutionStatus.SUCCEEDED:
            moved = await self._engine.fail_step(
                task.id,
                ready.step.id,
                _failure_of(result),
                stopped_if_ended=None if _acted(result) else NOT_ACTED_REASON,
            )
            return Execution(
                task, ready.step.id, moved, decision, authorization, result, None, None
            )
        verification = await self._verification(
            ready.verifier, ready.tool, ready.step, ready.arguments, result
        )
        await self._record_verification(ready.tool, ready.verifier, result, verification)
        return await self._close(
            task, graph, ready.step, decision, authorization, result, verification
        )

    # ----------------------------------------------------------------------------------
    # Resuming what an earlier call left unfinished (ADR 0015 §5, §7)
    # ----------------------------------------------------------------------------------

    async def _resume(
        self,
        task: Task,
        graph: GraphState,
        step: TaskStep,
        tool: ToolPort,
        verifier: VerifierPort,
        arguments: JsonMapping,
        targets: Sequence[object],
        result: ExecutionResult,
    ) -> Execution:
        """Continue from the first write the crash skipped: the audit of the run, the
        verification, the closing of the step. No Guardian, no grant, no tool.

        **The row of a refusal is no run** (M14.1d, ADR 0091): the tool did not start, so the step
        closes with ``tool.refused`` and no ``TOOL_EXECUTED`` is written for it, as before the
        crash."""
        events = await self._audit.read(task_id=task.id)
        if (
            not _is_a_refusal(result)
            and _event_about(events, AuditEventType.TOOL_EXECUTED, result.id) is None
        ):
            uses = (
                None
                if result.authorization_id is None
                else await self._authorizations.uses(result.authorization_id)
            )
            await self._record_execution(tool, result, targets, uses, recovered=True)
        if result.status is not ExecutionStatus.SUCCEEDED:
            graph = await self._engine.fail_step(
                task.id,
                step.id,
                _failure_of(result),
                stopped_if_ended=None if _acted(result) else NOT_ACTED_REASON,
            )
            return Execution(task, step.id, graph, None, None, result, None, None)
        verified = _event_about(events, AuditEventType.EXECUTION_VERIFIED, result.id)
        if verified is None:  # re-verify: the verifier only reads (rule 18)
            # Or read the node's verdict again, kept with the result: an effect verified on the
            # node is never verified on the Core's disk — the false positive of ADR 0038 §14,
            # through the back door (M13.3).
            verification = await self._verification(verifier, tool, step, arguments, result)
            await self._record_verification(tool, verifier, result, verification, recovered=True)
        else:
            verification = Verification(step.success_conditions, (), verified.error)
        return await self._close(task, graph, step, None, None, result, verification)

    async def _interrupted(
        self,
        task: Task,
        graph: GraphState,
        step: TaskStep,
        tool: ToolPort,
        targets: Sequence[object],
        record: ExecutionResult,
    ) -> Execution:
        """A tool under a STARTED record was started and never reported: the step fails (ADR
        0021 §2). On this machine the record is a non-idempotent tool's; at a node's claim, since
        M13.3, a non-relocatable one's — ``fs.read`` among them, which could be repeated on its
        machine and not on another (ADR 0048).

        The tool is **not** run again — that is the whole reason the STARTED record was written
        — and no outcome is invented: a second row claiming FAILED would say the tool ran and
        failed, when what is known is only that it was about to run. So the record stays as it
        is, ``TOOL_EXECUTED`` names it with :data:`EXECUTION_INTERRUPTED` and a payload whose
        status is STARTED, and the step is failed with the same error. The task stays EXECUTING:
        a tool's failure is the orchestrator's question, not this module's (ADR 0013 §5).

        The audit is guarded the way a resume guards it: a crash between this event and
        ``fail_step`` brings the call back here, and the event is written once.
        """
        error = ErrorMetadata(
            code=EXECUTION_INTERRUPTED,
            message=(
                f"{tool.name} was started for step {step.id} and never reported; it is not run "
                "again, here or on another machine, so whether it acted is unknown"
            ),
            tool_name=tool.name,
            device_id=record.device_id,
            retryable=True,
        )
        events = await self._audit.read(task_id=task.id)
        if _event_about(events, AuditEventType.TOOL_EXECUTED, record.id) is None:
            uses = (
                None
                if record.authorization_id is None
                else await self._authorizations.uses(record.authorization_id)
            )
            await self._record_execution(tool, record, targets, uses, recovered=True, error=error)
        graph = await self._engine.fail_step(task.id, step.id, error)
        return Execution(task, step.id, graph, None, None, record, None, None)

    async def _close(
        self,
        task: Task,
        graph: GraphState,
        step: TaskStep,
        decision: PermissionDecision | None,
        authorization: Authorization | None,
        result: ExecutionResult,
        verification: Verification,
    ) -> Execution:
        """The step is COMPLETED on a passed verification; on a failed one the step and the task
        are FAILED with the same error (ADR 0014 §4)."""
        if verification.error is None:
            graph = await self._engine.complete_step(task.id, step.id, result)
        else:
            graph = await self._engine.fail_step(task.id, step.id, verification.error)
            task = await self._failed_unless_ended(task.id, verification.error)
        return Execution(task, step.id, graph, decision, authorization, result, None, verification)

    async def _failed_unless_ended(self, task_id: TaskId, error: ErrorMetadata) -> Task:
        """The task FAILED with the verification's error — unless it has ended already: a task
        stopped while its step was verified stays stopped, and the step says how it went (M6.3c).
        The engine refuses the move from a state that has ended, and the refusal is read again: a
        refusal of a task still alive is what it was."""
        try:
            return await self._engine.fail(task_id, error)
        except TaskError:
            current = await self._repository.get(task_id)
            if current.state not in TERMINAL_STATES:
                raise
            return current

    async def _unfinished_verification_failure(
        self, task_id: TaskId, step_id: StepId
    ) -> ErrorMetadata | None:
        """The error a FAILED step's task was to be failed with, if the crash came between
        ``fail_step`` and ``fail`` (ADR 0015 §7): the ``STEP_FAILED`` of a verification."""
        for event in reversed(await self._audit.read(task_id=task_id)):
            if event.event_type is AuditEventType.STEP_FAILED and event.step_id == step_id:
                if event.error is not None and event.error.code == VERIFICATION_FAILED:
                    return event.error
                return None
        return None

    # ----------------------------------------------------------------------------------
    # Authorization: from an approval, or from the store
    # ----------------------------------------------------------------------------------

    async def _grant(
        self, approval: Approval, task: Task, step: TaskStep, spec: CapabilitySpec, now: datetime
    ) -> Candidate:
        """The grant ``approval`` authorises, stored and recorded once (ADR 0013 §3)."""
        grant = authorization_from_approval(
            approval,
            task=task,
            step=step,
            capability=spec,
            now=now,
            authorization_id=AuthorizationId(uuid5(AUTHORIZATION_NAMESPACE, str(approval.id))),
            ttl=self._authorization_ttl,
        )
        try:
            await self._authorizations.grant(grant)
        except AlreadyExistsError:
            stored = await self._authorizations.get(grant.id)
            if stored.approval_id != approval.id:
                raise ExecutorError(
                    task.id, f"authorization {grant.id} exists for another approval"
                ) from None
            if not await self._grant_recorded(task.id, grant.id):
                await self._record_grant(stored, approval)
            return stored, await self._authorizations.uses(grant.id)
        await self._record_grant(grant, approval)
        return grant, 0

    async def _grant_recorded(self, task_id: TaskId, authorization_id: AuthorizationId) -> bool:
        return any(
            event.event_type is AuditEventType.AUTHORIZATION_GRANTED
            and event.authorization_id == authorization_id
            for event in await self._audit.read(task_id=task_id)
        )

    async def _record_grant(self, grant: Authorization, approval: Approval) -> None:
        await self._audit.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=grant.created_at,
                event_type=AuditEventType.AUTHORIZATION_GRANTED,
                actor=Actor(kind=ActorKind.USER, id=grant.granted_by),
                summary=(
                    f"grant: authorization {grant.id} for {grant.capability_id} "
                    f"from approval {approval.id}"
                ),
                task_id=grant.task_id,
                step_id=grant.step_id,
                capability_id=grant.capability_id,
                decision_id=approval.decision_id,
                authorization_id=grant.id,
                payload={
                    "origin": "approval",
                    "approval_id": str(approval.id),
                    "expires_at": None
                    if grant.expires_at is None
                    else grant.expires_at.isoformat(),
                    "max_uses": grant.max_uses,
                    "targets": list(approval.targets),
                    "scope": list(grant.scope),
                },
            )
        )

    async def _find_authorization(
        self,
        spec: CapabilitySpec,
        arguments: JsonMapping,
        targets: Sequence[object],
        task: Task,
        step: TaskStep,
        now: datetime,
        on_the_core: bool,
    ) -> tuple[Authorization | None, int]:
        """The grant for this call among the capability's, policies of §59 included.

        A store that does not answer stops the run here with its error — before the Guardian and
        before any tool (M13.12, decision 20 of the review): the rule is «never an execution»."""
        candidates = [
            (grant, await self._authorizations.uses(grant.id))
            for grant in await self._authorizations.for_capability(spec.id)
        ]
        selected = select_authorization(
            candidates,
            task=task,
            step=step,
            capability=spec,
            arguments=arguments,
            targets=targets,
            now=now,
            on_the_core=on_the_core,
            last_used=await self._last_used(candidates),
        )
        return (None, 0) if selected is None else selected

    async def _last_used(self, candidates: Sequence[Candidate]) -> dict[AuthorizationId, datetime]:
        """The instant of the last use of each policy whose uses are spent (M13.15, ADR 0071;
        decision 19): its last ``TOOL_EXECUTED``, the read the views of the policies make. Only
        for those: a policy that can still be used needs no instant, and asks the audit nothing."""
        found: dict[AuthorizationId, datetime] = {}
        for grant, uses in candidates:
            if grant.approval_id is not None or grant.max_uses is None or uses < grant.max_uses:
                continue
            events = await self._audit.read(
                authorization_id=grant.id,
                event_type=AuditEventType.TOOL_EXECUTED,
                limit=1,
                newest_first=True,
            )
            if events:
                found[grant.id] = events[0].created_at
        return found

    # ----------------------------------------------------------------------------------
    # The outcomes that stop the call: ask, fail
    # ----------------------------------------------------------------------------------

    async def _ask(
        self,
        task: Task,
        graph: GraphState,
        step: TaskStep,
        spec: CapabilitySpec,
        arguments: JsonMapping,
        decision: PermissionDecision,
        authorization: Authorization | None,
        reason: str,
        *,
        answered: datetime | None,
        there: Device | None,
        on_the_core: bool,
    ) -> Execution:
        """Build the request for approval from the decision and let the task wait (ADR 0013 §5).

        **No guard against a missing tool**, and not by oversight: ``ToolNotFound`` is raised
        before the Guardian is ever asked (ADR 0014 §3), so by the time a question exists its
        tool does too. A branch that cannot fire is worse than an absent one (ADR 0026 §7).

        The question names **where this task may go** when that is wider than this machine (M12.2,
        D20): dec. G2 of M11.2 with the place instead of the time — *how long the microphone stays
        open is half of what is being approved* becomes *where the content may go is half of what is
        being approved*. It comes from ``task.max_privacy`` and not from ``prompt_arguments``: the
        sensitivity is the task's, while the declared arguments belong to the plan, and routing it
        through them would mean putting the user's policy in a document a model writes.

        ``there`` is the node of a step whose verifier reads the machine (M13.3, ADR 0048): then
        the tool is asked what the call **asserts** and not what the Core's disk holds — the
        Core's disk is the wrong one — and the question names the machine and says ELA has not
        looked at it. ``None`` for every other step, whose question is the one it always was —
        **save the machine of a step «with your accounts» on the Core** (M13.11, 342 and 353;
        :func:`_with_your_accounts`), which ``on_the_core`` lets the question name.

        ``answered`` is when the yes ``authorization`` was born of was given, read from its
        approval (M4.3b, ADR 0090); ``None`` when the step had no yes, and so for the question a
        policy leads to (M14.7, ADR 0085 §4). When that yes has expired, the question says so
        before anything else, whatever the capability.
        """
        assert decision.task_id is not None and decision.step_id is not None
        # **Before the question exists** (M13.1, ADR 0045 §6-bis): what a call would meet now, read
        # from the tool that holds the classification it will refuse with. A call that would be
        # refused this instant has no question to ask — ADR 0011 §3 keeps the denials before the
        # question for a reason, and it is the same reason here: nobody is asked to approve what
        # ELA already knows it will refuse, and nobody is woken for it either.
        tool = self._tools.get(spec.id)
        if there is None:
            # The task, for a step that continues on the page its task keeps (M13.10, ADR 0065
            # §3): only its own task's page can make that question worth asking.
            prospect = await tool.prospect(arguments, task.id)
        else:
            # The task and the node (M13.11, S4; point 13): a call that continues names where its
            # page is held there, and a page another task holds on that machine's profile refuses.
            prospect = await tool.asserted(arguments, task.id, there.id)
        if prospect.refusal is not None:
            return await self._fail(task, graph, decision, authorization, prospect.refusal)
        spending: Foresight | None = None
        worst = await tool.worst_case(arguments)
        if worst is not None:
            # A call that spends names its worst case and what the month has left (decision H);
            # one that could not go out now is denied, and nobody is asked a "yes" that cannot
            # help (review decision 7). The numbers are the moment's: after the yes the gate
            # reads the month again, where the STARTED record is born (ADR 0029 §7).
            seen = await self._spending.foresee(worst, self._clock.now())
            if isinstance(seen, Refusal):
                return await self._denied_by_cap(task.id, step.id, decision, authorization, seen)
            spending = seen
        # Why it asks, policy by policy, for a capability a policy of §59 can cover (M13.12,
        # decision 8): the predicate's first reason, composed in ``ela.permissions`` and never
        # here; read at the instant of the decision, so a policy born after it is not named.
        why: tuple[str, ...] | None = None
        if spec.policy_terms is not None:
            # Each policy with its uses, and the step with its place (M13.14, ADR 0068): the line
            # says a policy spent its uses, or covers only the Core, from the same predicate.
            why = why_lines(
                [
                    (grant, await self._authorizations.uses(grant.id))
                    for grant in await self._authorizations.for_capability(spec.id)
                ],
                spec,
                arguments,
                now=decision.created_at,
                on_the_core=on_the_core,
                # The policy the sentence of the question names, first among the lines (M13.17,
                # ADR 0074; answer 42): the two surfaces say the same.
                handed=None
                if authorization is None or authorization.approval_id is not None
                else authorization.id,
                beyond=prospect.beyond,
            )
        if authorization is not None and answered is not None:
            # At the instant of the decision, by the bound the Guardian reads: the line is there
            # when the yes was over for it too, and not for a yes that was only spent.
            expired = expired_yes(authorization, answered, now=decision.created_at)
            if expired is not None:
                why = (expired, *(why or ()))
        targets = approved_targets(decision)
        where = f" on {', '.join(targets)}" if targets else ""
        stated = _stated(spec, arguments)
        approval = Approval(
            id=ApprovalId(uuid5(APPROVAL_NAMESPACE, str(decision.id))),
            created_at=decision.created_at,
            task_id=decision.task_id,
            step_id=decision.step_id,
            capability_id=spec.id,
            targets=targets,
            prompt=f"{spec.id}{where} for step {step.id} ({step.goal}){stated}"
            f"{_may_travel(task, stated)}: {reason}",
            status=ApprovalStatus.PENDING,
            decision_id=decision.id,
            expires_at=await self._expiry(task, arguments, there, decision.created_at),
            metadata={
                ASKED: self._asked(
                    task,
                    step,
                    spec,
                    arguments,
                    prospect.target,
                    prospect.invocation,
                    there,
                    prospect.visit,
                    spending,
                    prospect.guided,
                    why,
                    beyond=prospect.beyond,
                    on_the_core=on_the_core,
                ),
                **({} if not prospect.named else {NAMED: dict(prospect.named)}),
            },
        )
        await self._approvals.add(approval)  # stored before the task waits on it (ADR 0015 §6)
        task = await self._engine.request_approval(decision.task_id, approval)
        if self._told_elsewhere is None or not await self._told_elsewhere(task):
            await self._ring(approval, spec.risk)
        return Execution(task, step.id, graph, decision, authorization, None, approval, None)

    async def _ring(self, approval: Approval, risk: RiskLevel) -> None:
        """Tell the user, on a device of theirs, that a question is waiting (M12.5 dec. E).

        **Here**, and that is the decision: the bell rings where the question is born, after it is
        stored and after the task waits on it — so a bell never announces a question that is not
        there. It is therefore **on the path of the run**, and the adapter's timeout is what bounds
        what the user waits for (``BELL_TIMEOUT_SECONDS``, measured).

        A bell that does not ring changes nothing: the question waits on the page and in the CLI
        all the same, and this writes what happened either way (§57). A death between the stored
        question and the bell leaves a question with no bell — declared, and cheap: the page shows
        it the next time the user looks.
        """
        if not self._bell.ready:
            return
        rang = await self._bell.approval_waiting(risk)
        await self._audit.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=self._clock.now(),
                event_type=AuditEventType.BELL_RUNG,
                actor=BELL_ACTOR,
                summary=(
                    f"bell: {'delivered' if rang else 'not delivered'} by {self._bell.name} "
                    f"for approval {approval.id} at {risk.value}"
                ),
                task_id=approval.task_id,
                step_id=approval.step_id,
                capability_id=approval.capability_id,
                payload={
                    "provider": self._bell.name,
                    "risk": risk.value,
                    "approval_id": str(approval.id),
                    "delivered": rang,
                },
            )
        )

    async def _expiry(
        self, task: Task, arguments: JsonMapping, there: Device | None, now: datetime
    ) -> datetime:
        """When a question expires: after the approval TTL — and **for a step that continues on a
        node, no later than the end the room names** for the page held there (M13.11, S4; point
        3): a yes the page would not wait for asks nothing of anybody."""
        expires = now + self._approval_ttl
        if there is None or self._pages is None or arguments.get(CONTINUES) is not True:
            return expires
        end = await self._pages.ends_on(task.id, there.id)
        return expires if end is None or end > expires else end

    def _asked(
        self,
        task: Task,
        step: TaskStep,
        spec: CapabilitySpec,
        arguments: JsonMapping,
        target: Target | None,
        invocation: Invocation | None = None,
        there: Device | None = None,
        visit: Visit | None = None,
        spending: Foresight | None = None,
        guided: Guided | None = None,
        why: tuple[str, ...] | None = None,
        *,
        beyond: str | None = None,
        on_the_core: bool = False,
    ) -> dict[str, JsonValue]:
        """The facts of the question, kept beside it: what a surface shows without recomposing it.

        M12.5 dec. F: the phrase the user reads is one sentence, and a page has to show its parts —
        what the capability does, the risk **the catalogue** carries (the one the Guardian used,
        not the one a plan declares), how far this task's content may go, the step's goal, the
        declared arguments, and the terms of the grant a "yes" mints. Written **here**, where the
        question is composed, and for the reason a stored question exists at all: they are the
        facts *at the moment of asking*, and a catalogue edited tomorrow must not change what was
        asked yesterday. Nothing new leaves the machine — the goal and the declared arguments are
        already inside ``prompt``, and ``prompt`` is already in the audit.

        Since M13.2 a question about a command carries what the process would receive — the file
        the program leads to, the arguments one by one, the folder, the timeout, the expected code —
        and the target carries what the tool calls it (``label``). **The arguments are here and not
        in ``prompt``**, and that is the seam that decides where they go (M13.2 dec. 10): ``prompt``
        enters the audit with ``APPROVAL_REQUESTED``, this bag stays in the table of the approvals,
        and ``tests/architecture/test_terminal_rules.py`` refuses a module that builds an audit
        event and reads it.

        ``tests/api/test_terminal_surfaces.py`` holds these keys inside the fields of ``Asked``, and
        those inside ``ApprovalOut``; ``tests/api/test_answering_surfaces.py`` holds every field to
        the three surfaces that answer. Until M13.2 this said ``tests/api/test_approvals.py`` did
        it, and it never had: a name written on one side only is a page that quietly shows nothing.

        Since M13.4 a question about a page carries the browser's :class:`~ela.ports.Visit`: the
        site as the target, with the tool's word and sentence, the address, the gestures one by one,
        the text an action waits for and the time. Not a :class:`~ela.ports.Target`, whose
        ``exists`` would be a fact about a site nobody visited (ADR 0052).

        Since M14.1 a question about a call that spends carries **its worst case and what the month
        has left** (decision H): here and not in ``prompt``, so the three surfaces show them and the
        audit of the question does not (review decision 6) — the money in the audit is the usage
        of ``TOOL_EXECUTED`` and the numbers of a ``TASK_DENIED``.

        Since M13.13 a question about a file from the browser carries **both**: the file, resolved,
        as the target, and the site with what the yes does there (``site``, ``visits``); and for a
        file that leaves, its size and its sha256 (ADR 0066). The sha256 is on the surfaces that
        answer and never in ``prompt``: it does not enter the audit.
        """
        asked: dict[str, JsonValue] = {
            "description": spec.description,
            "risk": spec.risk.value,
            "max_privacy": task.max_privacy.value,
            "goal": step.goal,
            "stated": list(_declared(spec, arguments)),
            "grant_uses": SINGLE_USE,
            "grant_seconds": int(self._authorization_ttl.total_seconds()),
        }
        if target is not None:
            asked["target"] = target.resolved
            asked["does"] = target.does
            asked["label"] = target.label
            if visit is None and target.size is not None:
                # A read (M13.17, ADR 0074; decision 11): the size of the file as the disk said it
                # when the question was composed — what is approved names what counts.
                asked["size"] = target.size
        if invocation is not None:
            asked["runs"] = invocation.runs
            asked["arguments"] = list(invocation.arguments)
            asked["folder"] = invocation.folder
            asked["timeout_seconds"] = invocation.timeout_seconds
            asked["expect_exit"] = invocation.expect_exit
        if visit is not None:
            if target is None:
                asked["target"] = visit.site
                asked["does"] = visit.does
                asked["label"] = visit.label
            else:
                # A file from the browser (M13.13, ADR 0066): **the target stays the file**, with
                # what happens to it, as for ``fs.*`` — and the site and what the yes does there
                # have fields of their own, like the entry and the username of a login. Of a file
                # that leaves, the size and the sha256 as they were when this was composed: what
                # the yes covers is that content.
                asked["site"] = visit.site
                asked["visits"] = visit.does
                if target.size is not None and target.digest is not None:
                    asked["size"] = target.size
                    asked["digest"] = target.digest
            asked["address"] = visit.address
            asked["gestures"] = list(visit.gestures)
            asked["timeout_seconds"] = visit.timeout_seconds
            if visit.expect:
                asked["expect"] = visit.expect
            if visit.entry:
                # A login (M13.9, ADR 0063 §9): which entry of the vault the yes covers, by its
                # name, and whose — the username masked, when the entry has one.
                asked["entry"] = visit.entry
                asked["username"] = visit.username
        if there is not None:
            # The name the node chose, which may change and is not unique, and the start of the id
            # the Core minted (M13.3, decision 10); and what ELA did not do (:data:`UNSEEN`).
            asked["machine"] = f"{there.name} ({str(there.id)[:8]})"
            # A browser's words for a page, a disk's for a file (M13.11, ADR 0075 §6): a call that
            # visits a site names a page the node opens, and ELA has not opened it.
            asked["unseen"] = UNSEEN
            if visit is not None:
                asked["unseen"] = UNSEEN_PAGE
                if arguments.get(CONTINUES) is True:
                    # A step that continues on the page held there (M13.11, S4; the adversary
                    # after 322, 10): where it is, the node said, and the node checks it.
                    asked["unseen"] = UNSEEN_HELD_PAGE
        elif on_the_core and _with_your_accounts(visit, guided):
            # «With your accounts» on the Core names the Core (M13.11, 342): with two profiles a
            # yes is for one machine's accounts. The rest is the question of this machine.
            asked["machine"] = THE_CORE
        if guided is not None:
            # A guided session of the browser (M14.3, ADR 0060; decision 4): the sentence, the
            # sites, the model, the most it may spend, the looks, the duration, and that the text
            # of the pages goes to the model's provider — beside the worst case and the month.
            asked["phrase"] = guided.phrase
            asked["sites"] = list(guided.sites)
            asked["model"] = guided.model
            asked["max_cost"] = f"{guided.max_cost} {CURRENCY}"
            asked["looks"] = guided.looks
            asked["timeout_seconds"] = guided.timeout_seconds
            asked["sends"] = guided.sends
        if why is not None:
            # Why it asks (M13.12, decision 8; M4.3b, a yes that expired, first and for every
            # capability): short ids and numbers, never a site — above the ceiling of every page.
            asked["why"] = list(why)
        if spec.policy_terms is not None and spec.policy_terms.may_be_beyond:
            # Said either way (M14.7, ADR 0085 §2): who may answer from away hangs on it, and a
            # question that says nothing of it is for the Mac.
            asked["beyond"] = beyond or ""
        if spending is not None:
            asked["worst_case"] = worst_said(spending.worst)
            asked["left"] = (
                f"{dollars(spending.left)} of {dollars(spending.cap)} {CURRENCY} left in "
                f"{spending.month.label}"
            )
        return asked

    async def _fail(
        self,
        task: Task,
        graph: GraphState,
        decision: PermissionDecision,
        authorization: Authorization | None,
        error: ErrorMetadata,
    ) -> Execution:
        """Nothing ran: the step is FAILED with the reason, so the task does not hang (§33) — or
        CANCELLED, if the task ended meanwhile: nothing acted (M6.3c, ADR 0054 §4). The reason is in
        the ``STEP_FAILED``, and in the transition that fails the task with it, which is what
        ``run`` reports (M13.1c, ADR 0055)."""
        assert decision.step_id is not None
        graph = await self._engine.fail_step(
            task.id, decision.step_id, error, stopped_if_ended=NOT_ACTED_REASON
        )
        return Execution(task, decision.step_id, graph, decision, authorization, None, None, None)

    # ----------------------------------------------------------------------------------
    # The tool and its audit
    # ----------------------------------------------------------------------------------

    async def _start_record(
        self,
        tool: ToolPort,
        decision: PermissionDecision,
        device_id: DeviceId,
        authorization_id: AuthorizationId | None,
        arguments: JsonMapping,
    ) -> ExecutionResult | Refusal:
        """The STARTED record of a tool that cannot be run twice (ADR 0021 §1) — and, for a call
        that spends, **the gate of the month's cap** (M14.1, ADR 0057).

        Written **before** the tool acts and stored before it is called, so that the instant
        between the action and the insert of its outcome — crash window 7a, declared unrepairable
        in ADR 0015 §8 — leaves something behind. It carries everything the outcome will carry
        except the outcome: whose decision, whose grant, which node. No audit event: nothing has
        happened yet, and ``TOOL_EXECUTED`` is written at the outcome, interrupted or not.

        A tool that spends says its worst case, and the record **is** the reservation: written with
        that amount only if ``spent + reserved + worst case <= cap``, in one operation with the
        read; otherwise nothing is written and the :class:`~ela.executive.spending.Refusal` says
        why. Here, where the record is born, on this machine and at a node's claim alike: the one
        place every call that spends passes before it leaves (decision B).
        """
        record = ExecutionResult(
            id=ExecutionId(self._ids.new_uuid()),
            created_at=self._clock.now(),
            capability_id=tool.capability_id,
            status=ExecutionStatus.STARTED,
            task_id=decision.task_id,
            step_id=decision.step_id,
            tool_name=tool.name,
            device_id=device_id,
            decision_id=decision.id,
            authorization_id=authorization_id,
        )
        worst: WorstCases | ErrorMetadata | None
        try:
            worst = await tool.worst_case(arguments)
        except Exception as error:  # it may quote what it was given (M15.4, ADR 0088 §2)
            worst = ErrorMetadata(
                code=TOOL_EXCEPTION, message=type(error).__name__, tool_name=tool.name
            )
        if worst is None:
            await self._results.add(record)
            return record
        return await self._spending.reserve(record, worst)

    async def _denied_by_cap(
        self,
        task_id: TaskId,
        step_id: StepId,
        decision: PermissionDecision,
        authorization: Authorization | None,
        refused: Refusal,
    ) -> Execution:
        """→ DENIED by the cap, with the sentence that names the line and the numbers in the audit
        (decision G); the step closes ``CANCELLED`` without acting, as after a Guardian's no."""
        task = await self._engine.deny_by_cap(
            task_id, decision=decision, reason=refused.reason, payload=refused.payload
        )
        graph = await self._engine.stop_step(task_id, step_id, reason=f"denied: {refused.reason}")
        return Execution(
            task, step_id, graph, decision, authorization, None, None, None, refused=refused
        )

    async def _sensor_activated(
        self, spec: CapabilitySpec, decision: PermissionDecision, device_id: DeviceId
    ) -> None:
        """``SENSOR_ACTIVATED``, when the capability about to run turns on a sensor of §11.

        **Written before the tool, and that is the decision** (M11.2 dec. L, ADR 0036 §11). An
        event written afterwards would describe better — it would know how long the device was
        really open — and would be missing in exactly the worst case: ELA opens the microphone,
        something dies, and nothing says it was ever opened. The duration is not lost; it is in
        the result, which is where a measurement belongs.

        The summary names the sensor and never the arguments — how long is an argument, and
        architecture rule 23 keeps those out of the audit.
        """
        if spec.activates_sensor is None:
            return
        await self._audit.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=self._clock.now(),
                event_type=AuditEventType.SENSOR_ACTIVATED,
                actor=self._actor,
                summary=f"activate: {spec.activates_sensor.value} for {spec.id}",
                task_id=decision.task_id,
                step_id=decision.step_id,
                capability_id=spec.id,
                device_id=device_id,
                decision_id=decision.id,
            )
        )

    async def _run_tool(
        self,
        tool: ToolPort,
        decision: PermissionDecision,
        arguments: JsonMapping,
        stop: TaskStop,
        *,
        spends: bool = False,
        named: JsonMapping | None = None,
    ) -> ExecutionResult | None:
        """The only call of a tool in the Core (rule 16), with an ALLOWED decision in hand — and
        what the question of the call named, when one was asked (M13.10, ADR 0065).

        ``None`` if the tool refused the decision before acting; a FAILED result if it raised
        while acting, so that the run is recorded whatever happened (§32); a ``CANCELLED`` one if
        the task was stopped before the tool passed its point — looked at once more right before
        the call, with no ``await`` in between, and listened to by the tool at its point (M6.3c).
        """
        assert decision.outcome is PermissionOutcome.ALLOWED
        assert decision.capability_id == tool.capability_id
        if stop.is_set():
            return self._stopped(tool, decision, spends=spends)
        try:
            return await tool.execute(decision, arguments, stop, named)
        except NotAllowedError:
            return None
        except ToolStopped:
            return self._stopped(tool, decision, spends=spends)
        except Exception as error:  # a tool that fell over halfway: recorded, never hidden
            return ExecutionResult(
                id=ExecutionId(self._ids.new_uuid()),
                created_at=self._clock.now(),
                capability_id=tool.capability_id,
                status=ExecutionStatus.FAILED,
                task_id=decision.task_id,
                step_id=decision.step_id,
                tool_name=tool.name,
                error=ErrorMetadata(
                    code=TOOL_EXCEPTION, message=type(error).__name__, tool_name=tool.name
                ),
            )

    def _stopped(
        self, tool: ToolPort, decision: PermissionDecision, *, spends: bool = False
    ) -> ExecutionResult:
        """The result of a call that did not act: its task was stopped first (ADR 0054 §4).

        A call that spends and did not act **sent nothing**, and says so (M14.3, decision 11): its
        reservation closes at zero instead of staying at its worst case until the month turns —
        «every open reservation closes». The fact is the one the ledger reads (ADR 0057 §4)."""
        return ExecutionResult(
            id=ExecutionId(self._ids.new_uuid()),
            created_at=self._clock.now(),
            capability_id=tool.capability_id,
            status=ExecutionStatus.CANCELLED,
            task_id=decision.task_id,
            step_id=decision.step_id,
            tool_name=tool.name,
            error=ErrorMetadata(
                code=EXECUTION_STOPPED,
                message=f"the task was stopped before {tool.name} acted",
                tool_name=tool.name,
            ),
            usage=(ProviderUsage(input_tokens=0, output_tokens=0, sent=False) if spends else None),
        )

    async def _record_execution(
        self,
        tool: ToolPort,
        result: ExecutionResult,
        targets: Sequence[object],
        uses: int | None,
        *,
        recovered: bool = False,
        error: ErrorMetadata | None = None,
    ) -> None:
        """``TOOL_EXECUTED``: the fact, the decision and the grant the result carries, the
        targets — never the arguments nor the output (§57). ``created_at`` is the result's when
        written with the run, the clock's on a resume, which also marks the payload.

        ``numbers`` are the tool's declared numbers of the result (M13.2): integers only, read by
        :func:`~ela.ports.audited_numbers` and by nothing else (``tests/architecture``).

        ``usage`` is the result's, and this is the only place ELA writes it: "provider usage
        metadata" is one of the things §32 asks the audit log to hold, and until M7.2 the field
        existed on :class:`~ela.domain.AuditEvent` with nothing to put in it. It is ``None`` for
        a tool that calls no provider — which is not zero, and must not read as free.

        ``error`` overrides the result's, and only one caller passes it: an interrupted run,
        whose STARTED record carries no error of its own but whose audit entry must say why the
        step is being failed (ADR 0021 §2).
        """
        await self._audit.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=self._clock.now() if recovered else result.created_at,
                event_type=AuditEventType.TOOL_EXECUTED,
                actor=self._actor,
                summary=f"execute: {result.status.value} {result.capability_id} by {tool.name}",
                task_id=result.task_id,
                step_id=result.step_id,
                capability_id=result.capability_id,
                device_id=result.device_id,
                decision_id=result.decision_id,
                authorization_id=result.authorization_id,
                tool_name=tool.name,
                usage=result.usage,
                error=result.error if error is None else error,
                payload={
                    "status": result.status.value,
                    "result_id": str(result.id),
                    "targets": _json_targets(targets),
                    "duration_ms": result.duration_ms,
                    "device": _device(result),
                    "uses": uses,
                    **(
                        {NUMBERS: audited_numbers(tool.audit_numbers, result.output)}
                        if tool.audit_numbers
                        else {}
                    ),
                    # What the closings of the step's opening killed (M13.11, ADR 0075 §7): the
                    # names and how many, read with their grammar — never a line nor a path.
                    **({KILLED: dict(killed_of(result.output))} if KILLED in result.output else {}),
                    **({RECOVERED: True} if recovered else {}),
                },
            )
        )

    # ----------------------------------------------------------------------------------
    # The verifier and its audit
    # ----------------------------------------------------------------------------------

    async def _verify(
        self,
        verifier: VerifierPort,
        tool: ToolPort,
        step: TaskStep,
        arguments: JsonMapping,
        result: ExecutionResult,
    ) -> Verification:
        """The verifier's word on a SUCCEEDED result (ADR 0014 §4).

        A verifier that raises has not verified: its exception becomes one failure named after
        the exception's type — never its message (§57) — and the verification fails.
        """
        conditions = step.success_conditions
        try:
            failures = tuple(await verifier.verify(conditions, arguments, result))
        except Exception as error:  # a verifier that could not answer: a doubt, recorded
            failures = (
                ErrorMetadata(
                    code=VERIFICATION_EXCEPTION,
                    message=type(error).__name__,
                    tool_name=tool.name,
                    details={"condition": None},
                ),
            )
        if not failures:
            return Verification(conditions, (), None)
        return Verification(
            conditions,
            failures,
            _verification_failure(result, tool, verifier, conditions, failures),
        )

    async def _verification(
        self,
        verifier: VerifierPort,
        tool: ToolPort,
        step: TaskStep,
        arguments: JsonMapping,
        result: ExecutionResult,
    ) -> Verification:
        """The verification of a SUCCEEDED result: the node's verdict, or the Core's verifier.

        **Where the effect happened decides** (M13.3, ADR 0048): a verifier that reads the machine
        proves an effect only on the machine it reads, so for a node's result it never runs here —
        the node ran it, and its verdict is kept with the result. Every other result is verified
        by the Core, as it always was.
        """
        if _verified_there(verifier, result.device_id):
            return _verdict(result, tool, verifier, step.success_conditions)
        return await self._verify(verifier, tool, step, arguments, result)

    async def _record_verification(
        self,
        tool: ToolPort,
        verifier: VerifierPort,
        result: ExecutionResult,
        verification: Verification,
        *,
        recovered: bool = False,
    ) -> None:
        """``EXECUTION_VERIFIED``: passed or failed, which conditions, which failed — never the
        content that was compared (§57). On a resume the payload says so."""
        outcome = "passed" if verification.error is None else "failed"
        await self._audit.append(
            AuditEvent(
                id=AuditEventId(self._ids.new_uuid()),
                created_at=self._clock.now(),
                event_type=AuditEventType.EXECUTION_VERIFIED,
                actor=self._actor,
                summary=f"verify: {outcome} {result.capability_id} by {verifier.name}",
                task_id=result.task_id,
                step_id=result.step_id,
                capability_id=result.capability_id,
                device_id=result.device_id,
                decision_id=result.decision_id,
                authorization_id=result.authorization_id,
                tool_name=tool.name,
                error=verification.error,
                payload={
                    "passed": verification.error is None,
                    "result_id": str(result.id),
                    "verifier": verifier.name,
                    "conditions": list(verification.conditions),
                    "failed": [_condition_of(failure) for failure in verification.failures],
                    "device": _device(result),
                    **(
                        {"verified_on": _device(result)}
                        if _verified_there(verifier, result.device_id)
                        else {}
                    ),
                    **({RECOVERED: True} if recovered else {}),
                },
            )
        )


def _split(
    stored: Sequence[ExecutionResult],
) -> tuple[tuple[ExecutionResult, ...], tuple[ExecutionResult, ...]]:
    """The stored results of a step as (STARTED records, outcomes) — ADR 0021 §1.

    A step runs once, so at most one of each: the split is what lets "the tool ran and its
    outcome is here" be told apart from "the tool was started and never came back", which are
    the two facts the resume path and the interrupted path rest on.
    """
    started = tuple(r for r in stored if r.status is ExecutionStatus.STARTED)
    return started, tuple(r for r in stored if r.status is not ExecutionStatus.STARTED)


def _event_about(
    events: Sequence[AuditEvent], event_type: AuditEventType, result_id: ExecutionId
) -> AuditEvent | None:
    """The last event of this type whose payload names this result, or ``None``."""
    for event in reversed(events):
        if event.event_type is event_type and event.payload.get("result_id") == str(result_id):
            return event
    return None


def _device(result: ExecutionResult) -> JsonValue:
    """The node a result ran on, as an audit payload carries it (ADR 0019 §4).

    The result is the authority, not the ``device_id`` of the call: on a resumed run the tool ran
    in an earlier call, on the node that call chose, and reporting the node of the retry would
    attribute the effect to whoever happens to pick the step up.
    """
    return None if result.device_id is None else str(result.device_id)


def _verified_there(verifier: VerifierPort, device_id: DeviceId | None) -> bool:
    """Whether an effect on ``device_id`` is verified on that node, not here (M13.3, ADR 0048).

    A verifier that reads the machine, and a machine that is a node: the filter F7 lets such a
    capability go only to a node that carries its verifier, so there is no other way for the two
    to meet — and if there were, verifying here would be the false positive of ADR 0038 §14.
    """
    return verifier.reads_the_machine and device_id not in (None, LOCAL_DEVICE_ID)


def _verdict(
    result: ExecutionResult,
    tool: ToolPort,
    verifier: VerifierPort,
    conditions: tuple[str, ...],
) -> Verification:
    """The node's verdict, kept with ``result``, as a :class:`Verification` the Core composes.

    What the Core still proves (ADR 0048): that the verdict names **exactly** the conditions of the
    plan, in order, and that its codes are in the verifier's vocabulary. Anything else — no
    verdict, other conditions, a condition out of place or failed twice, a code outside the
    vocabulary, an exception beside failures — is a doubt, and a doubt is one failure,
    :data:`VERIFICATION_MISSING`. The sentences are the Core's, composed from the codes: a node
    sends none (§57).
    """
    verdict = _kept(result)
    doubt = _doubt_about(verdict, verifier, conditions)
    if verdict is None or doubt is not None:
        failures: tuple[ErrorMetadata, ...] = (
            ErrorMetadata(
                code=VERIFICATION_MISSING,
                message=(
                    f"the node {_device(result)} {doubt or 'delivered no verdict'}: an effect "
                    "verified on the node is recorded from its verdict, and without one it is not "
                    "verified"
                ),
                tool_name=tool.name,
                details={"condition": None},
            ),
        )
    else:
        failures = _failures_in(verdict, tool, result)
    if not failures:
        return Verification(conditions, (), None)
    return Verification(
        conditions,
        failures,
        _verification_failure(result, tool, verifier, conditions, failures),
    )


def _kept(result: ExecutionResult) -> Verdict | None:
    """The verdict kept with ``result``, as :meth:`Verdict.as_json` wrote it; ``None`` if none.

    Read without checking its shape, because nothing else writes it: ``_minted`` does, from the
    typed verdict of an envelope the wire already validated. What is checked is what it says.
    """
    kept = result.metadata.get(VERDICT)
    if not isinstance(kept, Mapping):
        return None
    failed = cast(Sequence[Sequence[str | None]], kept["failed"])
    return Verdict(
        conditions=tuple(cast(Sequence[str], kept["conditions"])),
        failed=tuple((condition, str(code)) for condition, code in failed),
        exception=cast(str | None, kept["exception"]),
    )


def _doubt_about(
    verdict: Verdict | None, verifier: VerifierPort, conditions: tuple[str, ...]
) -> str | None:
    """Why a verdict cannot be read as the plan's verification, or ``None`` if it can."""
    if verdict is None:
        return "delivered no verdict"
    if verdict.conditions != conditions:
        return "delivered a verdict about other conditions than the plan's"
    if verdict.exception is not None:
        if verdict.failed:
            return "delivered a verdict of a shape the Core does not read"
        if not verdict.exception.isidentifier():
            return "delivered a verdict whose exception is not a name"
        return None
    seen: set[str | None] = set()
    for condition, code in verdict.failed:
        if condition is not None and condition not in conditions:
            return "delivered a verdict about a condition the plan did not name"
        if condition in seen:
            return "delivered a verdict that fails one condition twice"
        seen.add(condition)
        if code not in verifier.failure_codes:
            return "delivered a verdict with a code outside the verifier's vocabulary"
    return None


def _failures_in(
    verdict: Verdict, tool: ToolPort, result: ExecutionResult
) -> tuple[ErrorMetadata, ...]:
    """The failures of a verdict :func:`_doubt_about` found readable, composed by the Core from
    the codes — the message names the condition, the code and the node, and nothing the node
    wrote in words."""
    if verdict.exception is not None:
        return (
            ErrorMetadata(
                code=VERIFICATION_EXCEPTION,
                message=verdict.exception,
                tool_name=tool.name,
                details={"condition": None},
            ),
        )
    return tuple(
        ErrorMetadata(
            code=code,
            message=(
                f"{condition or 'the call'} did not hold on the node {_device(result)} ({code})"
            ),
            tool_name=tool.name,
            details={"condition": condition},
        )
        for condition, code in verdict.failed
    )


def _condition_of(failure: ErrorMetadata) -> str:
    """The condition a failure is about, or its code when it is about no condition."""
    condition = failure.details.get("condition")
    return condition if isinstance(condition, str) else failure.code


def _verification_failure(
    result: ExecutionResult,
    tool: ToolPort,
    verifier: VerifierPort,
    conditions: Sequence[str],
    failures: Sequence[ErrorMetadata],
) -> ErrorMetadata:
    """The one error a failed verification becomes (§64; ADR 0014 §7): what (``code``,
    ``message``), why (``cause``), which tool, which device; no fix attempted, retryable only
    if every failure is."""
    named = ", ".join(f"{_condition_of(f)} ({f.code})" for f in failures)
    reported = [f.model_dump(mode="json") for f in failures]
    return ErrorMetadata(
        code=VERIFICATION_FAILED,
        message=(
            f"{len(failures)} of {len(conditions)} success conditions failed for "
            f"{result.capability_id}: {named}"
        ),
        cause="; ".join(f.message for f in failures),
        tool_name=tool.name,
        device_id=result.device_id,
        retryable=all(f.retryable for f in failures),
        details={
            "conditions": list(conditions),
            "failures": [
                {
                    "condition": _condition_of(f),
                    "code": f.code,
                    "message": f.message,
                    "retryable": f.retryable,
                    "details": {k: v for k, v in r["details"].items() if k != "condition"},
                }
                for f, r in zip(failures, reported, strict=True)
            ],
            "result_id": str(result.id),
            "verifier": verifier.name,
            "device": _device(result),
        },
    )


def _counted(tool: ToolPort, result: ExecutionResult) -> ExecutionResult:
    """``result``, or a ``FAILED`` one with no output when a declared number is not an integer.

    Where a result of this machine is born, before it is stored (M13.2, ADR 0047): a value that
    fails :func:`~ela.ports.audited_numbers` never reaches the store, the trail or a retry. The
    message names the key and the type, never the value.
    """
    try:
        audited_numbers(tool.audit_numbers, result.output)
    except ValueError as refused:
        return result.model_copy(
            update={
                "status": ExecutionStatus.FAILED,
                "output": {},
                "error": ErrorMetadata(
                    code=AUDIT_NUMBER_INVALID, message=str(refused), tool_name=tool.name
                ),
            }
        )
    return result


def _refusal(
    tool: ToolPort,
    decision: PermissionDecision,
    clock: str,
    *,
    device_id: DeviceId | None = None,
) -> ErrorMetadata:
    """Why the step of a call the tool refused fails, in the words of whoever reads it (M14.1d, ADR
    0091): the permission had an end, and by the clock that counts it had passed — which clock,
    because a node's may run ahead (ADR 0048 §14). A tool refuses for nothing else that can reach
    it: the other two reasons of :func:`~ela.tools.base.check_decision` are the caller's bugs."""
    until = "no end" if decision.expires_at is None else decision.expires_at.isoformat()
    return ErrorMetadata(
        code=TOOL_REFUSED,
        message=(
            f"the permission for this call, good until {until}, had expired by {clock} before "
            f"{tool.name} started: nothing was done"
        ),
        tool_name=tool.name,
        device_id=device_id,
    )


def _never_left(
    record: ExecutionResult, refused: ErrorMetadata, *, id: ExecutionId, now: datetime
) -> ExecutionResult:
    """The row that closes the reservation of ``record`` for a call the tool refused (M14.1d, ADR
    0091): the form of a stop before the point (ADR 0054 §4), because the outcome is known —
    nothing was sent — and a reservation nobody closes is held until the month turns."""
    return ExecutionResult(
        id=id,
        created_at=now,
        capability_id=record.capability_id,
        status=ExecutionStatus.CANCELLED,
        task_id=record.task_id,
        step_id=record.step_id,
        tool_name=record.tool_name,
        device_id=record.device_id,
        decision_id=record.decision_id,
        authorization_id=record.authorization_id,
        error=refused,
        usage=ProviderUsage(input_tokens=0, output_tokens=0, sent=False),
        metadata={STARTED_ID: str(record.id), POINT: NOT_REACHED},
    )


def _is_a_refusal(result: ExecutionResult) -> bool:
    """Whether ``result`` is the row of :func:`_never_left`: a tool that did not start."""
    return (
        result.status is ExecutionStatus.CANCELLED
        and result.error is not None
        and result.error.code == TOOL_REFUSED
    )


def _delivered_id(assignment: Assignment) -> ExecutionId:
    """The one id of what a delivery of ``assignment`` writes (ADR 0038 §4)."""
    return ExecutionId(uuid5(DELIVERY_NAMESPACE, str(assignment.id)))


def _acted(result: ExecutionResult) -> bool:
    """Whether the call behind ``result`` passed its tool's point of no return (ADR 0054 §4): not
    for a call stopped before it, nor for a tool that failed before its point; yes for a tool
    whose point is the call, for a node's result, and for every result written before M6.3c."""
    return result.status is not ExecutionStatus.CANCELLED and result.metadata.get(POINT) != (
        NOT_REACHED
    )


def _failure_of(result: ExecutionResult) -> ErrorMetadata:
    """The error a step is failed with: the result's own. A result that did not succeed says why,
    or the domain does not build it (§64; M13.1c, ADR 0055): until then one was minted here from the
    status, ``tool.failed``, and it was the one reason nobody had given."""
    assert result.error is not None  # the validator of ExecutionResult
    return result.error
