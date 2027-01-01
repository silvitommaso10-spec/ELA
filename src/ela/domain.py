"""Domain model of ELA: pure entities, no I/O, no infrastructure imports (spec §49).

Every entity is an immutable pydantic model (``frozen=True``, ``extra="forbid"``) with a typed
id and an explicit UTC ``created_at``: the domain never reads the clock, so the caller decides
what "now" means (spec §51; the ``Clock`` port arrives with M1.3). Immutability is deep, not
only at field level: sequences are tuples and free-form JSON payloads are frozen mappings.

The module holds data and nothing else. Task transitions (§14) belong to the Task Engine and
permission outcomes (§27, §33) to the Guardian: a model here never decides anything.

One pair of functions lives beside the data, and says why at its definition: :func:`visible` and
:func:`listed`, the one rendering that keeps a surface from being rewritten by what it shows
(M13.2 dec. 13). Pure, no I/O, and here because this is the leaf the command line and the pages
both import — rule 28 keeps ``ela.api`` out of the command line. And one more, :func:`ela_home`
(M13.14, ADR 0068): where ELA's home is, the default of the four places that wrote ``~/.ela`` by
themselves and one of the places no policy reaches — here because this is the one leaf the tools,
the persistence and the composition all import. It reads the user's home and touches no disk.

Two shapes live side by side:

* **Entities** have identity and a life cycle, hence an id and a ``created_at``.
* **Value objects** (:class:`DeviceCapability`, :class:`ProviderUsage`, :class:`ErrorMetadata`)
  are defined entirely by their values and live inside the entity that holds them: no id.

See ``docs/adr/0003-domain-model.md`` for the decisions behind these rules.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import (
    Annotated,
    Any,
    ClassVar,
    Final,
    Literal,
    NewType,
    cast,
)
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    JsonValue,
    PlainSerializer,
    model_validator,
)

__all__ = [
    "ANSWER_CHARS",
    "Actor",
    "ActorKind",
    "Admission",
    "Approval",
    "ApprovalId",
    "ApprovalStatus",
    "Assignment",
    "AssignmentId",
    "AssignmentState",
    "AuditEvent",
    "AuditEventId",
    "AuditEventType",
    "Authorization",
    "AuthorizationId",
    "BESIDE_THE_WORK",
    "CAPABILITY_ID_PATTERN",
    "CAUSES_OF_ELA",
    "CapabilityId",
    "CapabilitySpec",
    "ChangeAsked",
    "CommandOutput",
    "ContextActivity",
    "ContextApproval",
    "ContextDeadline",
    "ContextDeadlines",
    "ContextDevice",
    "ContextEvent",
    "ContextQuestion",
    "ContextQuestionStatus",
    "ContextRecent",
    "ContextSnapshot",
    "ContextSource",
    "ContextTask",
    "ContextWork",
    "CopyMade",
    "Covered",
    "DEVICE_CAPABILITY_NAME_PATTERN",
    "DecisionId",
    "Device",
    "DeviceAvailability",
    "DeviceCapability",
    "DeviceCapabilityName",
    "DeviceId",
    "DeviceRole",
    "DeviceStatus",
    "ELAIdentity",
    "ELA_FIRST_COMMIT",
    "Enrollment",
    "ErrorMetadata",
    "ExecutionId",
    "ExecutionResult",
    "ExecutionStatus",
    "FAMILY_FIELDS",
    "GITHUB",
    "Halt",
    "IdentityId",
    "IntentChannel",
    "IntentId",
    "JsonMapping",
    "JsonValue",
    "LINE_CHARS",
    "LOOKS_MOST",
    "Ledger",
    "LegBegan",
    "LegEnded",
    "LegNamed",
    "LegTrade",
    "ModelChosen",
    "ModelRoute",
    "NAME_MAX_LENGTH",
    "NODE_NAME_PATTERN",
    "NO_PROJECT",
    "NetworkKind",
    "NoticeBefore",
    "NoticeCard",
    "NoticeOutcome",
    "NoticeReason",
    "NoticeSaid",
    "NoticeVoice",
    "NoticeWhat",
    "NoticeWish",
    "NoticeWishDropped",
    "NoticeWished",
    "NoticeWord",
    "Noticed",
    "OF_THE_BELL",
    "Observation",
    "OperatingSystem",
    "PHRASE_CHARS",
    "PerceptionChange",
    "PerformanceClass",
    "PermissionDecision",
    "PermissionOutcome",
    "PermissionState",
    "PhoneSet",
    "Picture",
    "PictureSize",
    "PlanApproved",
    "PlanAuthor",
    "PlanAuthorKind",
    "PlanId",
    "PlanProposed",
    "PlanWindow",
    "PlanWritten",
    "PolicyBounds",
    "PolicyTerms",
    "PolicyWords",
    "PowerSource",
    "PrivacyLevel",
    "ProbeFamily",
    "Project",
    "ProjectClosed",
    "ProjectEvent",
    "ProjectEventId",
    "ProjectFact",
    "ProjectHalted",
    "ProjectId",
    "ProjectPlan",
    "ProjectResumed",
    "ProjectStage",
    "ProviderRequest",
    "ProviderRequestId",
    "ProviderResult",
    "ProviderResultId",
    "ProviderStatus",
    "ProviderUsage",
    "PullRequestSet",
    "QUESTION_SOURCES",
    "Question",
    "QuestionCause",
    "QuestionId",
    "REPOSITORY_PATTERN",
    "RawCapture",
    "RawHeardSegment",
    "RawHeardToken",
    "RawObservation",
    "RawRecognition",
    "RawSpeech",
    "RawTextLine",
    "RawTranscript",
    "RecordsForgotten",
    "RemoteChecked",
    "RemoteSays",
    "RepositoryNamed",
    "Reservation",
    "RiskLevel",
    "SAID_CHARS",
    "SILENT",
    "SOURCE_CHARS",
    "SOURCE_FIELDS",
    "STAGES_MOST",
    "STAGE_CHARS",
    "SendingAsked",
    "SendingRefused",
    "SensorCause",
    "SensorName",
    "SensorState",
    "SensorStatus",
    "SessionChoice",
    "SessionCover",
    "StageChecked",
    "StageClosed",
    "StagePictured",
    "StageStopped",
    "StepId",
    "StepState",
    "SystemPermission",
    "TO_GITHUB",
    "Task",
    "TaskEvent",
    "TaskEventId",
    "TaskEventType",
    "TaskId",
    "TaskPlan",
    "TaskState",
    "TaskStep",
    "TestsRan",
    "UserIntent",
    "UtcDatetime",
    "WholeApproved",
    "WorkPushed",
    "WorstCase",
    "amount",
    "ela_home",
    "is_text",
    "listed",
    "noun",
    "visible",
]


# --------------------------------------------------------------------------------------
# Typed ids (§49)
# --------------------------------------------------------------------------------------

IdentityId = NewType("IdentityId", UUID)
IntentId = NewType("IntentId", UUID)
TaskId = NewType("TaskId", UUID)
StepId = NewType("StepId", UUID)
PlanId = NewType("PlanId", UUID)
TaskEventId = NewType("TaskEventId", UUID)
DeviceId = NewType("DeviceId", UUID)
DecisionId = NewType("DecisionId", UUID)
AuthorizationId = NewType("AuthorizationId", UUID)
ApprovalId = NewType("ApprovalId", UUID)
AuditEventId = NewType("AuditEventId", UUID)
ProviderRequestId = NewType("ProviderRequestId", UUID)
ProviderResultId = NewType("ProviderResultId", UUID)
ExecutionId = NewType("ExecutionId", UUID)
AssignmentId = NewType("AssignmentId", UUID)
ProjectId = NewType("ProjectId", UUID)
ProjectEventId = NewType("ProjectEventId", UUID)
QuestionId = NewType("QuestionId", UUID)

CAPABILITY_ID_PATTERN: Final = r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$"
"""Dotted capability name, at least two segments: ``core.echo``, ``workspace.write_note`` (§29)."""

NAME_MAX_LENGTH: Final = 255
"""Longest capability id or grantor name the domain accepts (review M2.1).

A bound lives in one place, the domain: the database columns that store these values are sized
from it, so persistence can never refuse what the domain accepted.
"""

DEVICE_CAPABILITY_NAME_PATTERN: Final = r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$"
"""Device trait name, one segment or more: ``camera``, ``gpu.cuda`` (§16)."""

CapabilityId = NewType("CapabilityId", str)
"""Id of a :class:`CapabilitySpec`.

The only id that is not a UUID: §29 fixes stable dotted names (``core.echo``), which *are* the
identity of a capability. See ADR 0003.
"""

DeviceCapabilityName = NewType("DeviceCapabilityName", str)
"""Name of a :class:`DeviceCapability`, the hardware/software trait of a node (§16)."""

_CapabilityIdField = Annotated[
    CapabilityId, Field(pattern=CAPABILITY_ID_PATTERN, max_length=NAME_MAX_LENGTH)
]
_DeviceCapabilityNameField = Annotated[
    DeviceCapabilityName, Field(pattern=DEVICE_CAPABILITY_NAME_PATTERN)
]


# --------------------------------------------------------------------------------------
# Field types: UTC time and frozen JSON payloads
# --------------------------------------------------------------------------------------


def _to_utc(value: datetime) -> datetime:
    """Reject naive datetimes and normalise aware ones to UTC (§49)."""
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError("datetime must be timezone-aware; the domain stores instants in UTC")
    return value.astimezone(UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_to_utc)]
"""An instant, always timezone-aware and stored in UTC."""


def _freeze(value: Any) -> Any:
    """Recursively turn JSON data into immutable data: mappings freeze, sequences become tuples."""
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_freeze(item) for item in value)
    return value


def _thaw(value: Any) -> Any:
    """Inverse of :func:`_freeze`, used to serialise back to plain JSON containers."""
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


def _freeze_mapping(value: Mapping[str, JsonValue]) -> Mapping[str, JsonValue]:
    return cast(Mapping[str, JsonValue], _freeze(dict(value)))


def _thaw_mapping(value: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], _thaw(dict(value)))


def _thawed_input(value: Any) -> Any:
    """What a payload arrives as, turned back into plain JSON containers before it is validated.

    ``JsonValue`` knows lists and dicts, and a payload the domain has already frozen holds tuples
    and ``MappingProxyType``: without this, a frozen payload could not be handed to another model —
    found in M13.2, when ``args`` became the first plan argument that is an array, and the step the
    API parsed could not become the domain's ``TaskStep``.
    """
    return _thaw(value) if isinstance(value, Mapping) else value


JsonMapping = Annotated[
    Mapping[str, JsonValue],
    BeforeValidator(_thawed_input),
    AfterValidator(_freeze_mapping),
    PlainSerializer(_thaw_mapping, return_type=dict[str, JsonValue]),
]
"""Free-form JSON payload, deeply immutable.

``frozen=True`` protects the field, not what the field points at: a plain ``dict`` would still
be mutable. Values validate as JSON, are stored frozen (mappings become ``MappingProxyType``,
arrays become tuples) and serialise back to plain JSON containers — and a payload already frozen
is accepted as it is, so the domain can hand its own values from one model to another.
"""

_METADATA_DESCRIPTION: Final = (
    "Free-form context; never a place for something the domain should name explicitly."
)


def _json_payload(description: str) -> Any:
    """A :data:`JsonMapping` field: empty by default, and frozen like any other value."""
    return Field(default={}, validate_default=True, description=description)


# --------------------------------------------------------------------------------------
# Enums
# --------------------------------------------------------------------------------------


class TaskState(StrEnum):
    """Life cycle of a :class:`Task` (§14, verbatim).

    The legal transitions between these states are the Task Engine's business (M1.2), not the
    model's.
    """

    CREATED = "CREATED"
    PLANNING = "PLANNING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    QUEUED = "QUEUED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    DENIED = "DENIED"
    EXPIRED = "EXPIRED"


class RiskLevel(StrEnum):
    """How dangerous an action is (§29, verbatim), ordered SAFE < LOW < MEDIUM < HIGH < CRITICAL.

    The order is part of the domain: "at most MEDIUM" is a statement about risk, not about
    strings. ``StrEnum`` would otherwise compare alphabetically — CRITICAL < HIGH < LOW —
    which is both wrong and dangerous, so the comparisons are defined explicitly and refuse
    anything that is not a :class:`RiskLevel`.
    """

    SAFE = "SAFE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @property
    def severity(self) -> int:
        """Position in the SAFE → CRITICAL order."""
        return _RISK_ORDER.index(self)

    def _other_severity(self, other: object) -> int:
        if not isinstance(other, RiskLevel):
            raise TypeError(
                f"RiskLevel is ordered only against RiskLevel, not {type(other).__name__}"
            )
        return other.severity

    def __lt__(self, other: object) -> bool:
        return self.severity < self._other_severity(other)

    def __le__(self, other: object) -> bool:
        return self.severity <= self._other_severity(other)

    def __gt__(self, other: object) -> bool:
        return self.severity > self._other_severity(other)

    def __ge__(self, other: object) -> bool:
        return self.severity >= self._other_severity(other)


_RISK_ORDER: Final[tuple[RiskLevel, ...]] = (
    RiskLevel.SAFE,
    RiskLevel.LOW,
    RiskLevel.MEDIUM,
    RiskLevel.HIGH,
    RiskLevel.CRITICAL,
)


class StepState(StrEnum):
    """Where one :class:`TaskStep` of a plan stands (§13, §15; M3.2, ADR 0009).

    Data only, like :class:`TaskState`: which moves are legal is the Task Graph's business
    (``ela.tasks.graph``). The state is not stored: it is folded from the ``STEP_*`` events of
    the task's trail, which is what makes it independent of any device (§15).
    """

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class Halt(StrEnum):
    """What the step in progress had done when its task was stopped (§65; M6.3c, ADR 0054 §7).

    A projection, folded from the trail, the audit and the position of a node's claim — never
    stored. It says what the verification did, **never that an effect happened**: a verifier says
    what it verified (ADR 0047 §9, ADR 0052 §9). No value for a stop that found no step in progress.
    """

    NOT_ACTED = "NOT_ACTED"
    """The step closed without its tool passing its point of no return."""
    ACTED_VERIFIED = "ACTED_VERIFIED"
    """The tool had passed its point, and the step's verification passed."""
    ACTED = "ACTED"
    """The tool had passed its point; the tool failed afterwards, or its verification did."""
    UNKNOWN = "UNKNOWN"
    """Whether the tool acted is not known: started and never reported, or a node's claim lapsed."""
    FINISHING = "FINISHING"
    """The step is still open: a tool past its point on this machine, or a node holds the work."""


class PermissionOutcome(StrEnum):
    """What the Guardian decided about one capability call (§27, §33)."""

    ALLOWED = "ALLOWED"
    DENIED = "DENIED"
    REQUIRES_APPROVAL = "REQUIRES_APPROVAL"


class ApprovalStatus(StrEnum):
    """Where a request for the user's consent stands (§14 WAITING_APPROVAL, §30)."""

    PENDING = "PENDING"
    GRANTED = "GRANTED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class ExecutionStatus(StrEnum):
    """How an execution ended (§63). Ending is not succeeding: the status says which.

    ``STARTED`` is the one value that says nothing about an ending: it records that a tool was
    *about* to act (M7.2, ADR 0021 §1). Only a tool that cannot be run twice writes one, and it
    exists so that a crash between the action and the insert of its outcome is a fact ELA can
    read — "this may have happened" — instead of an invitation to do it again (ADR 0015 §8).
    """

    STARTED = "STARTED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    CANCELLED = "CANCELLED"
    SKIPPED = "SKIPPED"


class AssignmentState(StrEnum):
    """Where a piece of work handed to a remote node stands (M12.2, ADR 0038).

    ``state`` and not ``status``: it is a machine of transitions, like :class:`TaskState` and
    :class:`StepState`. ``OFFERED`` and not ``PENDING``, which is a step's word — releasing a step
    puts "the step is PENDING again" and "the assignment expired" in one sentence, and two objects
    in one sentence must not share a word. ``DELIVERED`` and not ``SETTLED``: in the executor, to
    settle already means an outcome that settles a STARTED record.
    """

    OFFERED = "OFFERED"
    """Handed to a node that has not taken it yet."""
    CLAIMED = "CLAIMED"
    """Taken: the order went out as the answer to the node's own request."""
    DELIVERED = "DELIVERED"
    """The node's envelope was accepted: its outcome is in the store, or the step is closed."""
    EXPIRED = "EXPIRED"
    """Its expiry passed and whoever acted on it said so: the step was released or closed."""
    WITHDRAWN = "WITHDRAWN"
    """Offered, and taken back before any node took it, because its task ended (M6.3c, ADR 0054
    §9). Not ``EXPIRED``: nobody's time ran out — the work stopped being wanted, and the word says
    which."""


class TaskEventType(StrEnum):
    """What a :class:`TaskEvent` records (§14)."""

    STATE_CHANGED = "STATE_CHANGED"
    STEP_STARTED = "STEP_STARTED"
    STEP_COMPLETED = "STEP_COMPLETED"
    STEP_FAILED = "STEP_FAILED"
    STEP_CANCELLED = "STEP_CANCELLED"
    """A step that will not run, or whose tool did not act: cancelled because a step it depends on
    failed (M3.2, ADR 0009), or closed because its task ended before the tool passed its point of no
    return (M6.3c, ADR 0054 §4)."""
    STEP_RELEASED = "STEP_RELEASED"
    """A RUNNING step put back to PENDING because the work handed to a node expired with nothing
    in the store: without a STARTED record nothing ran (M12.1, D14; ADR 0038 §8)."""
    PLAN_ATTACHED = "PLAN_ATTACHED"
    HEARTBEAT = "HEARTBEAT"
    """A sign of life from whoever executes the task (M3.1): a trail entry, never an audit one."""
    NOTE = "NOTE"


class AuditEventType(StrEnum):
    """What an :class:`AuditEvent` records (§32).

    One type per operation of the Task Engine (M3.1, ADR 0008): a log queried by type — every
    denial, every approval — is worth more than one filtered on its payload.

    **Every member has a writer**, and ``tests/docs/test_adr_nodes.py`` asserts it for all of them.
    ``PROVIDER_CALLED`` and ``ERROR_RECORDED`` were here until M12.1 and nothing ever wrote either:
    a call to a provider is already in the audit, inside ``TOOL_EXECUTED`` with its ``usage``, and
    an error inside ``TASK_FAILED`` and ``STEP_FAILED``. A type nothing can produce is worse than
    an absent one (ADR 0026 §7), so they left (M12.1, D11) — the dated debt of ADR 0036 §12, charged
    to whoever added the next type of event, and paid by the milestone that did (ADR 0037).
    """

    TASK_CREATED = "TASK_CREATED"
    TASK_PLANNING_STARTED = "TASK_PLANNING_STARTED"
    PLAN_CREATED = "PLAN_CREATED"
    TASK_QUEUED = "TASK_QUEUED"
    TASK_STARTED = "TASK_STARTED"
    TASK_COMPLETED = "TASK_COMPLETED"
    TASK_FAILED = "TASK_FAILED"
    TASK_CANCELLED = "TASK_CANCELLED"
    TASK_EXPIRED = "TASK_EXPIRED"
    TASK_DENIED = "TASK_DENIED"
    STEP_STARTED = "STEP_STARTED"
    STEP_COMPLETED = "STEP_COMPLETED"
    STEP_FAILED = "STEP_FAILED"
    STEP_CANCELLED = "STEP_CANCELLED"
    STEP_RELEASED = "STEP_RELEASED"
    """A step handed to a node went back in play when its assignment expired untouched (ADR 0038
    §8). The key and the node are in the reason; nothing of the arguments (rule 23)."""
    DEVICE_REGISTERED = "DEVICE_REGISTERED"
    """A node ELA did not know is now in the registry (§16, §32; M6.1b, ADR 0035 §3).

    The debt ADR 0016 §6 declared on 2026-09-07: registering a node is a configuration change —
    which machines ELA may use, with which tools — and it had no event because in v0.1 the only
    node was ``local``, written by the Core on its own machine, so the type would have had no real
    writer. An automatic write at start-up is that writer.
    """
    DEVICE_REFRESHED = "DEVICE_REFRESHED"
    """A node ELA already used can now do different things (§16, §32; M6.1b, ADR 0035 §3).

    A distinct type and not a payload of :attr:`DEVICE_REGISTERED`, for the reason ADR 0008 gives
    for the engine: "a machine entered ELA's world" and "a machine ELA was already using changed"
    are two questions the log must answer by type. The summary carries the whole difference and
    not a count — *which* capability was gained or lost is the diagnosis.
    """
    DEVICE_SELECTED = "DEVICE_SELECTED"
    """The Device Orchestrator chose the node a step runs on (§17; M6.2, ADR 0017)."""
    DEVICE_UNAVAILABLE = "DEVICE_UNAVAILABLE"
    """No node was eligible for a step, so the task waits (§17, §33; M6.2, ADR 0017 §6).

    A distinct type and not a payload of :attr:`DEVICE_SELECTED`: "every time ELA had nowhere to
    run something" is a question the log must answer by type, as ADR 0008 argues for the engine.
    """
    DEVICE_ENROLLED = "DEVICE_ENROLLED"
    """A node entered ELA's world from the network, with a code the user issued (ADR 0037 §13).

    Signed ``USER`` — the identity that issued the code (D12) — because the admission is the
    user's: the code carries their decision, and the ``privacy`` it imposes is theirs. Not
    :attr:`DEVICE_REGISTERED`, which the registry signs for the machine it runs on (ADR 0035 §3).
    """
    DEVICE_ANNOUNCED = "DEVICE_ANNOUNCED"
    """A node rewrote the half it declares of itself, and something changed (ADR 0037 §13).

    The first writer of ``ActorKind.DEVICE``: the node that announces itself signs its own row
    (ADR 0035 §3). Nothing changed means nothing written, as for :attr:`DEVICE_REFRESHED`.
    """
    DEVICE_IDENTITY_CONFLICT = "DEVICE_IDENTITY_CONFLICT"
    """An announcement at a revision the row is no longer at: two processes claim one node.

    ADR 0035 §5, «rilevati, nominati e rifiutati», made an instruction by ADR 0037 §9. Signed
    ``DEVICE``: whoever wrote holds the secret, and that is precisely the conflict.
    """
    PROJECT_CHANGED = "PROJECT_CHANGED"
    """Something happened to a project (M14.7, ADR 0084 §1): which fact, who it is of, and the ids
    it names. Never a word of the project, of a session or of the user."""
    PROJECT_SESSION_ENDED = "PROJECT_SESSION_ENDED"
    """A session that worked on a project ended, and how (M14.7, ADR 0083 §9): ids, codes, how long
    and the cost Claude Code declares — nobody charges it, and it is not in the month's ledger —,
    and never a word of the project."""
    QUESTION_ASKED = "QUESTION_ASKED"
    """A session stopped to ask the user (M14.7, ADR 0083 §9): the ids and the cause."""
    QUESTION_ANSWERED = "QUESTION_ANSWERED"
    """The user answered a question of a session (M14.7, ADR 0083 §9): the id, and who."""
    DEVICE_REJECTED = "DEVICE_REJECTED"
    """A request that named a node that exists was refused, and why (ADR 0037 §13).

    Signed ``SYSTEM``: the Core decides the refusal, and an identity that did not prove itself does
    not sign — the node the request named is in the payload, as its claim. Anonymous refusals are
    not written: anyone on the tailnet could otherwise write into the chain of §32 at will.
    """
    DEVICE_REVOKED = "DEVICE_REVOKED"
    """The user revoked a node: its row stays, and its secret opens nothing (ADR 0037 §12)."""
    BELL_RUNG = "BELL_RUNG"
    """ELA asked for the user's attention on a device of theirs (§57; M12.5 dec. E).

    A bell is data leaving for a third party — that a question waits, and when — so it is written:
    the risk, the provider, the request it was about, and whether it was delivered. Never the topic
    of the provider, which is a credential, and never the URL. No field for *which* voice rang:
    that would have one value, and what rang is already said by the request it names.
    """
    SENSOR_ACTIVATED = "SENSOR_ACTIVATED"
    """ELA opened one of the sensors of §11 — today the microphone (M11.2, ADR 0036 §11).

    The type ADR 0028 §10 promised: *the audit records what ELA decides, not what the world does*,
    and turning a device on is a decision. Not ``DEVICE_*``: in this repository that prefix is the
    vocabulary of the **nodes** of §16, and a ``DEVICE_ACTIVATED`` next to ``DEVICE_SELECTED``
    would say something else entirely.

    **Written when ELA opens the device, not when it has finished** — and it is the first event in
    ELA written *before* the thing it records. An event written at the end would describe better
    (it would know the real duration) and would be missing in exactly the worst case: ELA opens
    the microphone, something dies, and nothing in the audit says it was ever opened. The real
    duration is not lost — it is ``seconds_recorded`` in the result. The audit says *ELA decided
    to open your microphone, for this long*; the result says *and it stayed open for this long*.

    No second type when it closes: closing is not a decision, and an event written by the process
    that is dying is precisely the event that would be missing in the case that matters.
    """
    PERMISSION_DECIDED = "PERMISSION_DECIDED"
    AUTHORIZATION_GRANTED = "AUTHORIZATION_GRANTED"
    AUTHORIZATION_REVOKED = "AUTHORIZATION_REVOKED"
    """The user revoked a policy of §59 (M13.12, ADR 0062; decision 5).

    Signed ``USER`` with the identity the middleware resolved — the name and the role are read from
    the registry by whoever lists, as for a no (ADR 0059 §3). Written by the one route that revokes
    (architecture rule 66). A revocation stops no session already running: the grant was spent
    before it, and the stop of a task is the «ferma»."""
    VAULT_OPENED = "VAULT_OPENED"
    """ELA was handed the session key of the vault, and it opens (M13.9, ADR 0063).

    Written by the one route that receives a key, signed ``USER``: who, when, and until when ELA
    keeps it. **Nothing of the vault** — not the key, not the account, not an entry."""
    VAULT_CLOSED = "VAULT_CLOSED"
    """ELA stopped holding the key of the vault, or locked it on a command (M13.9, ADR 0063).

    Written by the keeper of the key, which is who sees every closing — a command, the hour, the
    stop of ELA, a key ended elsewhere: a closing no route asked for would otherwise have no row.
    Signed by who asked, and by ELA when nobody did; the payload says why, whether the vault's
    program was asked to lock and did, and the code when it was not."""
    BROWSER_WINDOW_OPENED = "BROWSER_WINDOW_OPENED"
    """ELA opened the window where the user signs in to a site by hand (M13.9, ADR 0063 §8).

    Written by the one route that opens it, signed ``USER``: who, when, and the site if one was
    named. **Nothing of what happens in the window** — ELA does not read it."""
    BROWSER_WINDOW_CLOSED = "BROWSER_WINDOW_CLOSED"
    """The window where the user signs in by hand ended (M13.9, ADR 0063 §8).

    Written by who waits for its process, which is who sees every end — the user closed it, ELA
    stopped — and signed ``ELA``: no route asks for it. The site if one was named, and how long
    the window stayed open, in whole seconds."""
    BROWSER_CLOSE_ASKED = "BROWSER_CLOSE_ASKED"
    """The user had ELA end the browser a hand may be on (M13.9, ADR 0063 §8; decision 80).

    Written by the one route that asks, signed ``USER``, **only when a process was told**: who,
    when, and whether it quit when told or was killed at the grace. For the window ELA started
    the end itself is one more row, written by who waits for it; for a browser ELA did not start
    this is the only row there is."""
    APPROVAL_REQUESTED = "APPROVAL_REQUESTED"
    APPROVAL_RESOLVED = "APPROVAL_RESOLVED"
    TOOL_EXECUTED = "TOOL_EXECUTED"
    EXECUTION_VERIFIED = "EXECUTION_VERIFIED"
    """The verifier checked a SUCCEEDED result against the step's success conditions (§63,
    M5.2, ADR 0014): written whether it passed or failed."""


class ActorKind(StrEnum):
    """Who acted, in the only four shapes an audited action can have (§32).

    ``SYSTEM`` is for what no one asked for: schedulers, retries, expiries.
    """

    ELA = "ELA"
    USER = "USER"
    DEVICE = "DEVICE"
    SYSTEM = "SYSTEM"


class IntentChannel(StrEnum):
    """How a :class:`UserIntent` reached ELA (§7, §9, §34)."""

    TEXT = "TEXT"
    VOICE = "VOICE"
    PHONE = "PHONE"
    PROACTIVE = "PROACTIVE"
    API = "API"


class OperatingSystem(StrEnum):
    """Operating system of a node (§4–§6, §16).

    No ``UNKNOWN``: a node whose OS is unknown is not a node ELA can register.
    """

    MACOS = "MACOS"
    WINDOWS = "WINDOWS"
    IOS = "IOS"
    LINUX = "LINUX"


class DeviceAvailability(StrEnum):
    """Whether a node can be reached right now (§16, "disponibilità")."""

    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    UNREACHABLE = "UNREACHABLE"
    UNKNOWN = "UNKNOWN"


class DeviceStatus(StrEnum):
    """What a node is doing (§16, "stato"). A node can be reachable and still busy."""

    IDLE = "IDLE"
    BUSY = "BUSY"
    DEGRADED = "DEGRADED"
    UNKNOWN = "UNKNOWN"


class PerformanceClass(StrEnum):
    """Rough compute power of a node (§16, "potenza")."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    UNKNOWN = "UNKNOWN"


class NetworkKind(StrEnum):
    """How a node is connected (§16, "rete")."""

    LOCAL = "LOCAL"
    REMOTE = "REMOTE"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"


class PowerSource(StrEnum):
    """What a node runs on (§16, "alimentazione")."""

    AC = "AC"
    BATTERY = "BATTERY"
    UNKNOWN = "UNKNOWN"


class ProviderStatus(StrEnum):
    """Whether a model provider can be called at all (§25 "disponibilità", §26; ADR 0020 §2).

    Two values and no ``UNKNOWN``: a provider that cannot say it is usable is not usable, and
    ELA does not send the user's content to something it is unsure about (§33). The status is
    a property of the *configuration* — credentials present or absent — not of the network:
    a provider that is AVAILABLE can still fail a call, and says so in the result.
    """

    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class DeviceRole(StrEnum):
    """What an identity in the registry *is*, and therefore how it may speak (M12.5 dec. A).

    Of the same species as :class:`PrivacyLevel`: the user imposes it when they mint the enrolment
    code, the node never declares it, and it is not rewritten afterwards — ``PUT /nodes/me`` writes
    the declared half, and this is not in it (ADR 0037 §5, §9).

    The role carries **the bearer of the credential** and **the routes**, which is why it is one
    word and not two flags: a worker proves itself with the ``Authorization`` header on the node's
    routes, a browser with the cookie of its own surface on that surface's pages, and each of them
    is refused on the others' ground. No ``UNKNOWN``: an identity whose role nobody knows would be
    an identity nobody can place (§33).
    """

    WORKER = "WORKER"
    """A node that takes work: every node of today, and ``local``."""
    COMPANION = "COMPANION"
    """An iPhone that looks and answers, and takes no work (spec §6, «Companion Node»)."""
    CONSOLE = "CONSOLE"
    """A browser the user watches ELA from: the Command Center (M17.2 dec. A; ADR 0044).

    A third role and not a wider ``COMPANION``: the companion is a **restriction** — see and
    answer, not command — and a console that grew at every milestone would make that restriction
    a fiction, handing the phone whatever the Command Center learns next. One identity per
    browser, as for the phone, with its own code, its own cookie and its own ground.
    """


class PlanAuthorKind(StrEnum):
    """Who wrote a plan (M14.2, ADR 0058; decision 5 of the review).

    ``HAND`` is a person, through the route a plan written by hand is sent to. ``PLANNER`` is the
    Planner's own code: the plan of one ``model.complete`` step it gives the task that asks the
    model. ``MODEL`` is the model, through the Planner — the plan that came out of that call.
    ``SESSION`` is the model of a guided session of the browser (M14.3, ADR 0060): the plan of one
    gesture it asked for, which ELA turned into a child task of the session. ``ROOM`` is the room of
    the projects (M14.7, ADR 0084): the plan of one leg, which ELA writes from what the project's
    facts say comes next. ``ERRAND`` is ELA's own code for a task nobody asked for (M15.4, ADR
    0088): one step of one capability, and in its arguments nothing but ids.
    """

    HAND = "HAND"
    PLANNER = "PLANNER"
    MODEL = "MODEL"
    SESSION = "SESSION"
    ROOM = "ROOM"
    ERRAND = "ERRAND"


class PrivacyLevel(StrEnum):
    """What data may leave a node (§16, §57).

    No ``UNKNOWN``: an unknown privacy level must never be mistaken for permission (§33), so
    the level is always declared.
    """

    LOCAL_ONLY = "LOCAL_ONLY"
    TRUSTED = "TRUSTED"
    CLOUD_ALLOWED = "CLOUD_ALLOWED"


# --------------------------------------------------------------------------------------
# Base model
# --------------------------------------------------------------------------------------


class _DomainModel(BaseModel):
    """Immutable, closed model: no mutation after construction, no unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# --------------------------------------------------------------------------------------
# Value objects
# --------------------------------------------------------------------------------------


class DeviceCapability(_DomainModel):
    """A hardware/software trait a node offers: ``camera``, ``gpu.cuda`` (§16, "capacità").

    Not to be confused with :class:`CapabilitySpec`, which describes an *action* the Guardian
    can authorise. A trait is a property of a node; a capability spec is a thing ELA may do.
    """

    name: _DeviceCapabilityNameField
    available: bool
    attributes: JsonMapping = _json_payload(
        "Extra facts about the trait, for instance how much memory a GPU has."
    )


class ProviderUsage(_DomainModel):
    """What one provider call consumed (§32, "provider usage metadata").

    ``cost`` is ``None`` when nobody knows it: a model with no price, and — since M14.1 — a call
    that left this machine and failed in a way that does not say whether the provider ran it (a
    timeout, a dropped connection, a ``5xx`` that is not a ``529``, an answer that cannot be read).
    The zero tokens such a call reports are the tokens it *reported*; the zero dollars would have
    been a number nobody measured (ADR 0057).
    """

    input_tokens: Annotated[int, Field(ge=0)]
    output_tokens: Annotated[int, Field(ge=0)]
    cached_input_tokens: Annotated[int, Field(ge=0)] | None = None
    cost: Annotated[Decimal, Field(ge=0)] | None = None
    currency: str | None = None
    latency_ms: Annotated[int, Field(ge=0)] | None = None
    sent: bool = True
    """Whether the request left this machine (M14.1, ADR 0057; review decision 14).

    Written by whoever knows: the adapter says ``False`` for the failures it finds before the
    network and for a connection never made (M14.1d, ADR 0091 §11), and a node that refuses to
    spend beyond what the Core reserved says ``False`` too.
    The default is ``True``, so a writer that does not say counts as one that sent (§33): the
    month's ledger reads this fact, never a list of codes.
    """
    request_bytes: Annotated[int, Field(ge=0)] | None = None
    """The bytes of the body of the request **as it left**, or ``None`` when none did: not built, or
    its connection never made (M14.6, ADR 0061; review of M14.3, decision 26; ADR 0091 §11). ADR
    0057 §2 is to be revised by a month of usage — the true input tokens beside the bytes that made
    them —, and that month exists only if the bytes are written next to the tokens. A number, never
    the body: the body is content (§57).
    """


class WorstCase(_DomainModel):
    """The most one call can cost, worked out before it is made (§30; M14.1, ADR 0057).

    An upper bound and never an average: ``output_tokens`` is the ``max_tokens`` the payload
    carries, and ``input_tokens`` is what the call carries, counted, or the rest of the model's
    context window — input and output billed together fit in the window, and the API refuses an
    input that alone does not. **The gate of the Core chose which** (M14.1d, ADR 0091), and a call
    billed for more than the first was says that the count was wrong.
    ``amount`` is always there (M14.1c, ADR 0077): every model ELA can call has a price, and a call
    does not leave without a bound **by its type**. ``model`` is the provider's name for the model,
    as the result will report it.
    """

    amount: Annotated[Decimal, Field(ge=0)]
    currency: str | None = None
    model: str
    input_tokens: Annotated[int, Field(ge=0)]
    output_tokens: Annotated[int, Field(ge=0)]
    per_call: bool = False
    """``True`` for a session of many calls (M14.3, ADR 0060): ``amount`` is the session's, the most
    it may spend, and the tokens are **one call's** — what each call of the session is held to."""


class Reservation(_DomainModel):
    """What the cap gives a ``STARTED`` record it reserved (M14.3, ADR 0060): the amount held for
    the step, and the model and the tokens of one call under it.

    **Minted by** ``ela.executive.spending`` **and by nobody else** (architecture rule 65): whoever
    holds one holds a reservation the month admitted, and a method that receives one — the launch of
    a session — can only be called with money already set aside.
    """

    task_id: TaskId
    step_id: StepId
    started_id: ExecutionId
    amount: Annotated[Decimal, Field(ge=0)]
    currency: str
    model: str
    input_tokens: Annotated[int, Field(ge=0)]
    output_tokens: Annotated[int, Field(ge=0)]


class Admission(_DomainModel):
    """What the budget of a session gives one call it admitted (M14.3, ADR 0060): the call, its
    model and ``max_tokens``, its worst case, the input it was weighed with (M14.1d, ADR 0091),
    and the bytes of its body.

    **Minted by** ``ela.executive.spending`` **and by nobody else** (architecture rule 65): the
    gateway forwards only a call that carries one, so a call of the session cannot leave the
    machine without having been weighed against the reservation.
    """

    session: StepId
    call: Annotated[int, Field(ge=1)]
    model: str
    max_tokens: Annotated[int, Field(ge=1)]
    worst: Annotated[Decimal, Field(ge=0)]
    input_tokens: Annotated[int, Field(ge=0)]
    request_bytes: Annotated[int, Field(ge=0)]


class Ledger(_DomainModel):
    """The month's spending, derived from the written facts at the moment it is read (ADR 0057).

    ``spent`` is the cost of the calls that closed with one; ``reserved`` is the worst case of
    the calls that did not. ``open`` counts the reservations nothing closed — in flight, or ended
    without an outcome, which stay open until the month turns —, ``unknown`` the ones closed by an
    outcome that left this machine and has no cost. Never a counter: the same rows give the same
    ledger, and nothing updates it.
    """

    spent: Annotated[Decimal, Field(ge=0)]
    reserved: Annotated[Decimal, Field(ge=0)]
    open: Annotated[int, Field(ge=0)] = 0
    unknown: Annotated[int, Field(ge=0)] = 0


class ErrorMetadata(_DomainModel):
    """A failure turned into information (§64).

    Records what happened, why, which tool, model and device were involved, what was tried and
    what worked — so that a failure can feed future decisions instead of just reading FAILED.
    """

    code: str
    message: str
    cause: str | None = None
    tool_name: str | None = None
    model: str | None = None
    device_id: DeviceId | None = None
    attempted_fix: str | None = None
    successful_fix: str | None = None
    retryable: bool = False
    details: JsonMapping = _json_payload("Everything else worth keeping about the failure (§64).")


class Actor(_DomainModel):
    """Who performed an audited action (§32).

    A free-form string would let "ela", "ELA" and "ela@macbook" mean the same actor and none of
    them be queryable: the kind says what sort of actor it is, the id says which one — an
    :class:`ELAIdentity` id, a user name, a :class:`DeviceId`, or the name of the system process
    that acted on its own.
    """

    kind: ActorKind
    id: Annotated[str, Field(min_length=1)]


# --------------------------------------------------------------------------------------
# Entities
# --------------------------------------------------------------------------------------


class ELAIdentity(_DomainModel):
    """The single logical identity of ELA (§2.1).

    Windows, macOS and iPhone are nodes ELA operates through; the identity does not belong to
    any of them.
    """

    id: IdentityId
    created_at: UtcDatetime
    name: str = "ELA"
    version: str
    owner: str
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class UserIntent(_DomainModel):
    """What the user asked, as it arrived (§12, §60).

    ``text`` is raw: interpreting it into a goal is the Executive Core's job, not the model's.
    """

    id: IntentId
    created_at: UtcDatetime
    text: str
    channel: IntentChannel
    device_id: DeviceId | None = None
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class TaskStep(_DomainModel):
    """One step of a :class:`TaskPlan` (§13, field by field).

    Device independence is the point of §13: a step says which *capabilities* it needs and, at
    most, which device *traits* it would prefer. Which node runs it is the Device Orchestrator's
    decision (§17), so no ``DeviceId`` and no ``OperatingSystem`` appear here. See ADR 0003.

    ``arguments`` is how the step says *what* the capability is called with (ADR 0018). It holds
    data, not a schema: that the arguments match ``CapabilitySpec.input_schema`` is the Guardian's
    check at decision time (§27), never the model's — validating twice would put the catalogue
    inside the domain.
    """

    id: StepId
    created_at: UtcDatetime
    goal: str
    required_capabilities: tuple[_CapabilityIdField, ...] = ()
    arguments: JsonMapping = _json_payload(
        "The arguments of the capability this step requires (§27; ADR 0018): what the Guardian "
        "validates against ``input_schema`` and what the scope constrains. They belong to the "
        "plan, not to the caller, so a retry runs with the arguments the run used and the "
        "targets an approval was given for stay the targets that are executed. Never in the "
        "audit (§57, architecture rule 23)."
    )
    preferred_device_traits: tuple[_DeviceCapabilityNameField, ...] = ()
    dependencies: tuple[StepId, ...] = ()
    risk: RiskLevel
    expected_result: str
    success_conditions: tuple[str, ...] = ()
    requires_authorization: bool
    within: tuple[str, ...] | None = None
    """A narrowing of the capability's scope for this step, or ``None`` for none (M14.3, ADR 0060).

    It **can only narrow**: the Guardian denies with ``Rule.SCOPE`` a target the capability's scope
    does not cover **or** this does not — the property of ADR 0026 §7, that a step may tighten and
    never loosen, extended to the scope. The plan of a gesture of a guided session carries the
    session's sites here; the route of a plan written by hand does not carry it."""


class PlanAuthor(_DomainModel):
    """Who wrote a :class:`TaskPlan`, written by whoever attaches it and never by the payload.

    ``result_id`` and ``model`` say **which call** wrote a plan of ``MODEL``: the
    :class:`ExecutionResult` of the planning task the plan came from, and the model the answer
    declared. They are **required for ``MODEL`` and refused for the other two** (decision 5): a
    value that meant «the code» or «the model» according to whether another field were there is a
    reading that goes wrong — and what ``browser.read`` stays ``LOW`` on is a fact about ``MODEL``
    (ADR 0058).

    ``session`` and ``model`` say **which session** wrote a plan of ``SESSION`` (M14.3, ADR 0060):
    the step of the guided session whose model asked for the gesture, and that model. Required for
    ``SESSION`` and refused for the others, in the same form: the ``STARTED`` record of the session
    does not reach its tool, so the step names the session instead of a result.
    """

    by: PlanAuthorKind
    result_id: ExecutionId | None = None
    session: StepId | None = None
    model: str | None = None

    @model_validator(mode="after")
    def _only_the_model_names_a_call(self) -> PlanAuthor:
        by_model = self.by is PlanAuthorKind.MODEL
        by_session = self.by is PlanAuthorKind.SESSION
        if self.result_id is not None and not by_model:
            raise ValueError(
                f"only a plan the model wrote names a result, and this one was written by "
                f"{self.by.value} (ADR 0058)"
            )
        if self.session is not None and not by_session:
            raise ValueError(
                f"only a plan a guided session wrote names a session, and this one was written by "
                f"{self.by.value} (ADR 0060)"
            )
        if self.model is not None and not (by_model or by_session):
            raise ValueError(
                f"only a plan a model wrote names a model, and this one was written by "
                f"{self.by.value} (ADR 0058)"
            )
        if by_model and (self.result_id is None or not self.model):
            raise ValueError(
                "a plan the model wrote names the result it came from and the model that wrote "
                "it (ADR 0058)"
            )
        if by_session and (self.session is None or not self.model):
            raise ValueError(
                "a plan a guided session wrote names the step of the session and its model "
                "(ADR 0060)"
            )
        return self


class TaskPlan(_DomainModel):
    """A goal turned into steps (§13). Independent of any device, like its steps."""

    id: PlanId
    created_at: UtcDatetime
    task_id: TaskId
    goal: str
    steps: tuple[TaskStep, ...] = ()
    author: PlanAuthor
    """Who wrote the plan (M14.2, ADR 0058), with **no default**: whoever builds a plan says who
    wrote it — the route ``HAND``, the Planner ``PLANNER`` for its own step and ``MODEL`` for the
    plan the model wrote. A default would let a plan written by a model pass for one written by
    hand."""
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class Task(_DomainModel):
    """A unit of work owned by ELA, not by a device (§14, §15).

    ``state`` is data here: which transitions are legal is the Task Engine's business (M1.2).
    """

    id: TaskId
    created_at: UtcDatetime
    goal: str
    state: TaskState
    intent_id: IntentId | None = None
    plan_id: PlanId | None = None
    parent_id: TaskId | None = None
    deadline: UtcDatetime | None = None
    max_privacy: PrivacyLevel = PrivacyLevel.LOCAL_ONLY
    """How far the content of this task may travel (M12.2, D18, D20; ADR 0038 §16).

    **Declared at creation and immutable**, like ``deadline``: one level, written by whoever creates
    the task, read by every placement of it. The default is the strictest — a task whose sensitivity
    nobody declared stays on this machine (§33, §57), which is what every task did before M12.2; the
    defect was that nobody *could* declare it.

    Not an argument of a call: the same task judged with two levels by two runs is what a caller's
    argument allows, and a step placed under ``TRUSTED`` would be confirmed under ``LOCAL_ONLY``
    by a later run that passed nothing. Not a field of the plan either: a plan will be written by
    a model, and the policy of §57 is the user's. Widening a task that exists does not exist — a
    new task does.
    """
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)
    finished_at: UtcDatetime | None = None
    """When the task reached its final state (M17.2b, ADR 0049): ``None`` while it is alive.

    Written by :func:`~ela.tasks.state_machine.transition` alone, with the instant of the event,
    and saved by the same ``save`` that saves the state — the two are one write, so a final state
    without its hour cannot be born (architecture rule 5 watches this field as it watches
    ``state``). It is what «the last outcomes» are ordered by on the homes. A task that finished
    before the column existed took its hour from its final event, and has none where that event
    was lost (ADR 0015 §8): declared, never made up.
    """
    errand: _CapabilityIdField | None = None
    """The capability ELA gave itself this task for, and ``None`` for what a person asked (M15.4,
    ADR 0088 §1).

    Written at the birth by :meth:`~ela.tasks.engine.TaskEngine.create_errand` alone — no route
    takes it, and an architecture rule watches it — and never changed. It is what the executor
    compares with the capability of the step before running one that only ELA may ask for, and what
    who lists the tasks says it wants or not: an errand is not a task of the person's.
    """


class TaskEvent(_DomainModel):
    """Something that happened to a task (§14): what changed, when, and from which state."""

    id: TaskEventId
    created_at: UtcDatetime
    task_id: TaskId
    event_type: TaskEventType
    step_id: StepId | None = None
    previous_state: TaskState | None = None
    new_state: TaskState | None = None
    message: str = ""
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


NODE_NAME_PATTERN: Final = r"^[\w .'()-]{1,64}$"
"""**The name a node declares** (M13.11, ADR 0075 §6; S1, 7): letters, digits, a space, the dot,
the hyphen, the underscore, the apostrophe and the parentheses, at most 64 characters. It is **the
only «where» of the question** of a step placed on that node, so it carries no control character,
no mark that turns the direction of the text and no line of its own — a node chooses it, and a
question is not the node's to write."""


class Device(_DomainModel):
    """A node ELA can operate through (§16).

    ``availability`` and ``status`` are different questions — a node can be reachable and busy —
    and so are ``capabilities`` (hardware/software traits) and ``available_tools`` (what is
    installed on it).
    """

    id: DeviceId
    created_at: UtcDatetime
    name: str
    os: OperatingSystem
    role: DeviceRole
    """What this identity is, imposed by the code it was born from (M12.5 dec. A).

    Beside ``privacy`` and read like it: never declared by the node, never rewritten. A
    ``COMPANION`` derives ``UNAVAILABLE`` whatever its last contact says (M12.5 dec. B), so the
    orchestrator cannot place work on something that takes none.
    """
    availability: DeviceAvailability
    status: DeviceStatus
    capabilities: tuple[DeviceCapability, ...] = ()
    available_tools: tuple[str, ...] = ()
    performance: PerformanceClass = PerformanceClass.UNKNOWN
    network: NetworkKind = NetworkKind.UNKNOWN
    power_source: PowerSource = PowerSource.UNKNOWN
    privacy: PrivacyLevel
    current_workload: Annotated[float, Field(ge=0.0, le=1.0)] | None = None
    last_seen_at: UtcDatetime | None = None
    revision: Annotated[int, Field(ge=0)] = 0
    """How many times the node has announced its declared half (M12.1 dec. H; ADR 0037 §9).

    The row's version, not a fact about the machine: an announcement is written only if the row is
    still at the revision the node last saw, so two processes that claim to be the same node do not
    overwrite each other by order of arrival — the second is told it believed something false about
    the row (ADR 0035 §5). ``0`` for ``local``, which the Core writes for itself and which stays out
    of the revision (ADR 0037 §9).
    """
    revoked_at: UtcDatetime | None = None
    """When the user revoked the node, or ``None`` (M12.1 dec. K; ADR 0037 §12).

    The row stays — whoever investigates an action must be able to tell which nodes existed then
    (ADR 0016 §6) — and this is the mark every reader judges it by: the middleware refuses it, the
    orchestrator diagnoses it ``REVOKED``, ``available()`` leaves it out. Never the hash of the
    node's secret, which is not a field of this entity (architecture rule 46).
    """
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class Enrollment(_DomainModel):
    """A one-shot enrollment code, as ELA keeps it: the hash of the code, never the code (M12.1).

    The user asks for it (``ela node enroll``), the node presents it once, and the node that is born
    from it gets the ``privacy`` the user imposed here — never one it declares for itself (D3, D18;
    ADR 0037 §5). The code is ``secrets.token_urlsafe(32)``: 256 bits, so its SHA-256 cannot be
    inverted by a dictionary (ADR 0014, alternativa F), and the hash is all the store holds.

    ``consumed_at`` and ``device_id`` are written together, by the conditional ``UPDATE`` that
    spends the code: a code is consumed *by* a node, and a code presented again names the node it
    gave birth to (``DEVICE_REJECTED`` ``code_reused``, ADR 0037 §13).
    """

    code_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    created_at: UtcDatetime
    expires_at: UtcDatetime
    privacy: PrivacyLevel
    role: DeviceRole
    """What the node born from this code will be, and which enrolment route may spend it (M12.5).

    The condition is in the statement that spends the code, not before it: a code presented on the
    route of another role changes nothing and stays spendable (dec. C.5).
    """
    consumed_at: UtcDatetime | None = None
    device_id: DeviceId | None = None

    @model_validator(mode="after")
    def _remote_consumed_by_one_node_and_short_lived(self) -> Enrollment:
        """``LOCAL_ONLY`` stays ``local``'s; a code expires after issue; one node consumes it.

        ``LOCAL_ONLY`` is refused by the type and not only by the route (D18): with today's
        comparison (``devices/orchestrator.py``, F2) a node at that level receives every task,
        including the ones whose sensitivity nobody declared — and «a task nobody declared stays at
        home» is true only if no remote node can be ``LOCAL_ONLY``.
        """
        if self.privacy is PrivacyLevel.LOCAL_ONLY:
            raise ValueError(
                "LOCAL_ONLY is this machine's level: a remote node at it would receive every task, "
                "including those whose sensitivity nobody declared (D18)"
            )
        if self.expires_at <= self.created_at:
            raise ValueError("an enrollment code must expire after it is issued")
        if (self.consumed_at is None) != (self.device_id is None):
            raise ValueError("a code is consumed by a node: consumed_at and device_id go together")
        return self


class PolicyTerms(_DomainModel):
    """What a standing policy of §59 must bound to cover a capability (M13.12, ADR 0062, dec. 1).

    **It classifies every argument of the capability's schema**, and the catalogue refuses a
    declaration that does not: ``limits`` — what a policy bounds per call, every one of them, no
    more and no less —, ``uncovered`` — what a policy never covers: a call that carries one asks —,
    ``free`` — what a policy leaves free, the point of it —, and the arguments with the scope, which
    are the capability's ``scoped_arguments``. A closed world is what lets an old policy stop
    covering by itself the day the schema grows: an argument added tomorrow has to say where it
    stands, and the terms change.

    ``route`` is the task type of the default route of a capability that calls a model, and
    ``model`` the model that route reads today, written by the composition root as the sites are
    (decisions 3c and 16): a policy names one model. Both ``None`` for a capability that calls none.

    ``on_the_core`` says a policy covers only a step placed on the Core (M13.14, ADR 0068; decision
    10): ``fs.write``'s scope is a folder **of the Core**, and the same path on a node is another
    file. A term and not a word, because it changes what a policy covers — a capability that
    stopped declaring it would stop its policies covering by themselves. ``False`` by default,
    which is what every row saved before M13.14 reads as, and what the two guided sessions declare.
    """

    limits: tuple[str, ...]
    uncovered: tuple[str, ...] = ()
    free: tuple[str, ...] = ()
    route: str | None = None
    model: str | None = None
    on_the_core: bool = False
    by_value: str | None = None
    """The argument a policy names **by value** beside its scope (M13.15, ADR 0071; decision 6): the
    site of a file from the browser, the entry of the vault of a login. A fifth class of the closed
    world, and a term — it changes what a policy covers: a call is covered only if its value is one
    of those the policy names (:attr:`PolicyBounds.values`). ``None`` for every row saved before
    M13.15, and for every capability whose policies name their scope only."""
    may_be_beyond: bool = False
    """Whether the tool may say of a call that a policy is not enough for it, as it is now (M14.7,
    ADR 0085 §4): the executor asks the tool before it spends a use, whatever the level, and then
    asks the user. ``False`` for every row saved before M14.7."""


class PolicyWords(_DomainModel):
    """What the preview of a policy says ELA will do without asking, in the capability's words
    (M13.14, ADR 0068; decision 8).

    ``does`` is the act — «writes and overwrites any file in these folders, on the Core» —, and
    ``goes`` where what it makes goes. **Words, outside** :class:`PolicyTerms`: a sentence corrected
    must not revoke the user's policies, and what really changes what a call does is the schema,
    which the closed world of the terms already watches. The catalogue requires both on a ``HIGH``
    that declares terms: a preview that does not say what ELA will do without asking is not shown.
    """

    does: str
    goes: str
    together: str | None = None
    """The product a policy with a second dimension covers, in the capability's words (M13.15,
    ADR 0071; decision 6) — «every one of these folders with every one of these sites». The
    catalogue wants it on a capability whose terms name an argument :attr:`PolicyTerms.by_value`,
    and refuses it on one whose terms do not."""


class Covered(_DomainModel):
    """What the capability of a session declares its reads are (M13.9, ADR 0063; decision 29).

    A guided session with the profile reads with a ``MEDIUM`` capability, and what covers those
    reads is the session itself — the yes or the policy it was started with. The capability of the
    session says **which** capability that is, here, **outside** :class:`PolicyTerms`: the terms of
    ``browser.guided`` stay what a policy born with M13.12 copied.

    ``input_schema`` is **a copy of the covered capability's schema**, which the catalogue holds
    equal to the original. It is what extends the closed world of ADR 0062 §1 to the cover: a
    policy carries the declaration of the day it was born (:attr:`PolicyBounds.covers`), and the
    day the covered capability's arguments change the declaration is another one — the policy
    stops covering by itself.
    """

    capability_id: _CapabilityIdField
    input_schema: JsonMapping = _json_payload(
        "A copy of the JSON Schema of the capability a session covers."
    )


class PolicyBounds(_DomainModel):
    """The limits of a policy and the terms they were born under (M13.12, ADR 0062; decision 3).

    ``limits`` maps every declared limit to a value **in words** — ``"1.10"``, ``"10"`` — read as a
    ``Decimal``, never a float. The values are not validated here, on purpose (proposal 15): a row
    the type refused would stop every grant of its capability at the read, and a step would end in
    an error instead of a question. A value that is not a number is the predicate's «does not
    cover» (``ela.permissions.policies``). ``terms`` is a copy of the declaration of the day: when
    today's differs, the policy stops covering by itself (decision 4).
    """

    terms: PolicyTerms
    limits: JsonMapping = _json_payload("Every declared limit, its value in words.")
    covers: Covered | None = None
    """A copy of what the capability's sessions covered the day the policy was born, or ``None``
    — as for every policy born before M13.9, whose stored rows carry no such field. Compared with
    today's declaration beside the terms (M13.9, decision 29)."""
    values: tuple[str, ...] = ()
    """The values of the argument the terms name :attr:`~PolicyTerms.by_value` that the policy
    covers (M13.15, ADR 0071; decisions 6 and 10): sites, or the ids of entries of the vault.
    **Never shown**: an id of an entry is the plan's (ADR 0063 §9), and no route, page or event of
    the audit shows or serializes this field — the birth reads it, to ask the tool about each
    value, and what it showed of them is in the grant's metadata. Empty for
    every row saved before M13.15, whose terms name no such argument: no migration."""


class CapabilitySpec(_DomainModel):
    """What an action can do, and under which conditions (§28).

    A capability is a specification the Guardian reasons about; the Tool is the implementation.
    Keeping them apart is what stops a tool from bypassing the permission system. Not to be
    confused with :class:`DeviceCapability`, which is a trait of a node.
    """

    id: _CapabilityIdField
    created_at: UtcDatetime
    description: str
    risk: RiskLevel
    input_schema: JsonMapping = _json_payload(
        "JSON Schema of the arguments the capability accepts (§28)."
    )
    scope: tuple[str, ...] = ()
    scoped_arguments: tuple[str, ...] = ()
    """Names of the arguments the scope constrains (M4.1): ``("path",)`` for a note writer.

    Data, like ``scope``: that each name is a string property of ``input_schema`` and that scope
    and scoped arguments come together is the catalogue's check (ADR 0010), not the model's.
    """
    prompt_arguments: tuple[str, ...] = ()
    """Names of the arguments whose values belong in the question the user is asked (M10.2, §30).

    Empty by default, and the default is the defence: ``model.complete`` takes ``input``, which is
    the user's content, and a prompt that showed it would write it into a stored
    :class:`Approval`. **An argument is not shown unless the capability declares it.**

    What the declaration is for is the other half of §30: "un semplice 'Sì' fuori contesto non
    deve automaticamente autorizzare" — generalised, *a yes is only worth something if the
    question was complete*. ``perception.capture_screen`` declares ``purpose`` because "ELA wants
    to photograph your screen" is not a question anybody can answer; "…in order to read the
    failing test output" is.

    Data, like ``scope``: that each name is a **required** ``string`` property of ``input_schema``
    is the catalogue's check (ADR 0010, ADR 0029 §6), not the model's.
    """
    activates_sensor: SensorName | None = None
    """Which sensor of §11 executing this capability turns on, if any (M11.2, ADR 0036 §11).

    **Declared here so that the event is written by whoever runs the capability, and before it
    runs.** The alternative was for the tool to append to the audit itself, which no tool in ELA
    does: the audit is written by the Guardian, the engine and the executor, and making a tool the
    fourth kind of writer is a structural fact that a capability declaring what it turns on does
    not need. It is the shape ``prompt_arguments`` already has — the capability says what is true
    of it, and a generic mechanism acts.

    The event carries **which** sensor and never for how long: ``seconds`` is an argument, and
    architecture rule 23 keeps arguments out of the audit. How long the microphone was really open
    is in the result, which is where a measurement belongs.
    """
    policy_terms: PolicyTerms | None = None
    """What a standing policy of §59 must bound to cover this capability, or ``None``: no policy
    covers it (M13.12, ADR 0062; decision 1). Declared here, as ``prompt_arguments`` is, on a row
    that asks unless authorized or, since M13.14, on a ``HIGH`` that does not launch a program —
    whose row it turns into «approval unless policy» (ADR 0068); the catalogue refuses it anywhere
    else."""
    covers: Covered | None = None
    """The capability the reads of this capability's sessions are, or ``None``: its sessions cover
    nothing (M13.9, ADR 0063; decision 29). Declared by the capability of a guided session, and
    only towards a row that asks unless authorized — the catalogue refuses any other, and the
    Guardian denies one all the same."""
    policy_words: PolicyWords | None = None
    """What the preview of a policy of this capability says it does and where it goes (M13.14, ADR
    0068), or ``None``. Required by the catalogue beside the terms of a ``HIGH``."""
    requires_authorization: bool
    references: JsonMapping = _json_payload(
        "JSON Schema of what the plan carries instead of the arguments: ids, and nothing else."
    )
    """What a plan writes for this capability, when it is **not** what the tool receives (M15.4,
    ADR 0088 §2): ids, which become words before the Guardian decides and are written nowhere as
    words. Empty for every other, whose plan carries ``input_schema`` itself.

    **It is also the sign that only ELA may ask for it**: neither the Planner nor a plan written by
    hand can, and the executor runs it only in a task whose ``errand`` is this capability. What a
    capability with it may not have — a question, a scope, a policy, a risk that is not ``LOW`` —
    is the catalogue's check: each is a way by which an argument ends where it stays.
    """
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class SessionCover(_DomainModel):
    """The room's word about one open guided session, for the step being decided (M13.9, ADR 0063).

    What covers a ``MEDIUM`` read a session's model wrote is not a grant: it is **this fact, read
    from the room at the moment of the decision** — the session of ``session`` is open, in the
    task ``task_id``, it is a session of ``capability_id``, on ``sites``. A session is open in
    the room only while its own step runs, and that step ran because it was permitted. Built by
    the room and handed to the Guardian by the executor; no tool builds one (architecture rule
    67), and a copy kept from an earlier decision is not one.
    """

    session: StepId
    task_id: TaskId
    capability_id: _CapabilityIdField
    sites: tuple[str, ...]


class PermissionDecision(_DomainModel):
    """The Guardian's answer about one capability call (§27).

    ``outcome`` has no default on purpose: the fail-safe "when in doubt, DENIED" (§33) is the
    Guardian's responsibility (M1.3). A silent default here would hide a caller's bug.
    """

    id: DecisionId
    created_at: UtcDatetime
    capability_id: _CapabilityIdField
    outcome: PermissionOutcome
    risk: RiskLevel
    reason: str
    task_id: TaskId | None = None
    step_id: StepId | None = None
    authorization_id: AuthorizationId | None = None
    approval_id: ApprovalId | None = None
    expires_at: UtcDatetime | None = None
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class Approval(_DomainModel):
    """The user's consent for one specific action (§30).

    Bound to a task, a step and a capability: an out-of-context "yes" must never authorise
    something else. ``targets`` are the paths the consent is about — the targets of the
    ``REQUIRES_APPROVAL`` decision that asked for it (M4.3, ADR 0012): "yes to writing this note"
    authorises that note, not the folder. Empty when the capability has no targets.
    """

    id: ApprovalId
    created_at: UtcDatetime
    task_id: TaskId
    step_id: StepId
    capability_id: _CapabilityIdField
    targets: tuple[str, ...] = ()
    prompt: str
    status: ApprovalStatus
    decision_id: DecisionId | None = None
    responded_at: UtcDatetime | None = None
    responded_by: str | None = None
    expires_at: UtcDatetime | None = None
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class QuestionCause(StrEnum):
    """Why the work on a project stops and asks (M14.7, ADR 0083 §9; ADR 0084 §5). A session that
    works may ask for two things and no third: everything else it decides by itself, and says that
    it did. The one that brings a project into the world asks freely. The others are ELA's."""

    PLAN_MUST_CHANGE = "PLAN_MUST_CHANGE"
    """The goal or the roadmap the user said yes to cannot be kept as they are."""
    OUTSIDE_NEEDED = "OUTSIDE_NEEDED"
    """It takes money, an account, a credential: something outside the fence."""
    TO_BEGIN = "TO_BEGIN"
    """What the session that brings a project into the world must know to write its goal and its
    roadmap."""
    PLAN_TOUCHED = "PLAN_TOUCHED"
    """ELA's: the two files are not the ones the user said yes to any more."""
    LOOK = "LOOK"
    """ELA's: the stage has a part that is seen, and only the user can say whether it is right."""
    STUCK = "STUCK"
    """ELA's: the same stage did not get to its end after its tries."""
    CHECK_FAILED = "CHECK_FAILED"
    """ELA's: a check said no twice, or the work touches what something else starts by itself."""
    BRANCH_MOVED = "BRANCH_MOVED"
    """ELA's: its branch on GitHub is not where it left it (ADR 0085 §6)."""
    CHECKS_SILENT = "CHECKS_SILENT"
    """ELA's: the checks on GitHub said neither yes nor no (ADR 0085 §8)."""


CAUSES_OF_ELA: Final = frozenset(
    {
        QuestionCause.PLAN_TOUCHED,
        QuestionCause.LOOK,
        QuestionCause.STUCK,
        QuestionCause.CHECK_FAILED,
        QuestionCause.BRANCH_MOVED,
        QuestionCause.CHECKS_SILENT,
    }
)
"""The questions ELA asks in its own words. The words of every other are a session's."""


QUESTION_CHARS: Final = 2_000
CHOICE_CHARS: Final = 200
ANSWER_CHARS: Final = 4_000
CHOICES_MOST: Final = 6


class Question(_DomainModel):
    """What a session working on a project asks the user (M14.7, ADR 0083 §9).

    **It never expires**, and it becomes neither a yes nor a no by being left alone: the session's
    process is gone, nothing waits, and the answer starts a new one that goes on from
    ``session_id`` with the same ``model``. It is answered once, for ever. ``text`` and ``choices``
    are the session's words — content from outside, shown inert and never obeyed —; ``answer`` is
    the user's, one of the choices or their own words. It authorises nothing: an
    :class:`Approval` does.
    """

    id: QuestionId
    created_at: UtcDatetime
    project_id: ProjectId
    session_id: Annotated[str, Field(min_length=1, max_length=NAME_MAX_LENGTH)]
    model: Annotated[str, Field(min_length=1, max_length=NAME_MAX_LENGTH)]
    cause: QuestionCause
    text: Annotated[str, Field(min_length=1, max_length=QUESTION_CHARS)]
    choices: Annotated[
        tuple[Annotated[str, Field(min_length=1, max_length=CHOICE_CHARS)], ...],
        Field(max_length=CHOICES_MOST),
    ] = ()
    answer: Annotated[str, Field(min_length=1, max_length=ANSWER_CHARS)] | None = None
    answered_at: UtcDatetime | None = None
    answered_by: str | None = None
    heard_at: UtcDatetime | None = None
    """When the leg that carried the answer to the session ended by itself. Until then the answer
    is still to be heard, and a start-up of ELA sends it again: an answer is never lost, and may
    be told twice."""

    @model_validator(mode="after")
    def _an_answer_is_whole(self) -> Question:
        given = (self.answer, self.answered_at, self.answered_by)
        if any(one is None for one in given) and any(one is not None for one in given):
            raise ValueError("an answer has its words, its time and who gave it, or none of them")
        if self.heard_at is not None and self.answer is None:
            raise ValueError("a question without an answer cannot have been heard")
        return self


STAGES_MOST: Final = 40
PHRASE_CHARS: Final = 4_000
SOURCE_CHARS: Final = 4_096
STAGE_CHARS: Final = 2_000
LINE_CHARS: Final = 300
SAID_CHARS: Final = 8_000
"""The caps of what a project keeps: the user's words, a stage, one line, what a session says."""
LOOKS_MOST: Final = 8
"""How many places of a stage ELA takes pictures of."""

_Name = Annotated[str, Field(min_length=1, max_length=NAME_MAX_LENGTH)]
_Line = Annotated[str, Field(min_length=1, max_length=LINE_CHARS)]
_Said = Annotated[str, Field(max_length=SAID_CHARS)]
_Commit = Annotated[str, Field(pattern=r"^[0-9a-f]{40}([0-9a-f]{24})?$")]
ELA_FIRST_COMMIT: Final = "d42e51c8f63eb76b2d29d0364c7b47fbc643c211"  # pragma: allowlist secret
"""ELA's own first commit: a repository that has it is ELA, whatever it is called, on this Mac and
on GitHub (M14.7, ADR 0084 §2, ADR 0085 §1)."""
REPOSITORY_PATTERN: Final = r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[.]?[A-Za-z0-9_-][A-Za-z0-9._-]{0,98}$"
"""``owner/name``, as GitHub writes them. Never an address: the host is always the same one, and ELA
writes it (M14.7, ADR 0085 §1)."""
GITHUB: Final = "https://github.com"
"""That host: where a repository is for git and for whoever opens a page of it."""
_Repository = Annotated[str, Field(pattern=REPOSITORY_PATTERN)]


class ProjectStage(_DomainModel):
    """One stage of a roadmap (M14.7, ADR 0084 §2). **Without a criterion there is no stage**:
    ``criterion`` is a sentence one answers with yes or no, and it is what the stage is checked
    against. ``tests`` is the one command that proves it, or ``None`` when it has none, and then the
    check says so. ``pages`` are the parts that are seen: with one of them the stage always stops
    for the user. ``after`` are the stages it needs, by number, and all of them come before."""

    title: _Line
    does: Annotated[str, Field(min_length=1, max_length=STAGE_CHARS)]
    criterion: Annotated[str, Field(min_length=1, max_length=STAGE_CHARS)]
    tests: Annotated[str, Field(min_length=1, max_length=STAGE_CHARS)] | None = None
    pages: Annotated[tuple[_Line, ...], Field(max_length=20)] = ()
    after: tuple[Annotated[int, Field(ge=1)], ...] = ()


class ProjectPlan(_DomainModel):
    """What a project is for and how it gets there: the session's words, that the user says yes to
    (M14.7, ADR 0084 §2). ``managers`` are who may download packages for it, by name: the yes opens
    their sites and no other."""

    goal: Annotated[str, Field(min_length=1, max_length=SAID_CHARS)]
    stages: Annotated[tuple[ProjectStage, ...], Field(min_length=1, max_length=STAGES_MOST)]
    managers: tuple[_Name, ...] = ()

    @model_validator(mode="after")
    def _a_stage_needs_only_what_comes_before(self) -> ProjectPlan:
        for number, stage in enumerate(self.stages, 1):
            if any(one >= number for one in stage.after):
                raise ValueError(f"stage {number} needs one that does not come before it")
        return self


class Project(_DomainModel):
    """A project ELA works on (M14.7, ADR 0084 §1): the user's sentence, and the folder of theirs it
    starts from, if any. What became of it is in its facts (:class:`ProjectEvent`): nothing here
    ever changes, and no state is kept anywhere."""

    id: ProjectId
    created_at: UtcDatetime
    phrase: Annotated[str, Field(min_length=1, max_length=PHRASE_CHARS)]
    source: Annotated[str, Field(min_length=1, max_length=SOURCE_CHARS)] | None = None
    task_id: TaskId
    """The task it was born in: every leg of its sessions is a child of it."""


NO_PROJECT: Final = ProjectId(UUID(int=1))
"""What is asked of Claude Code for no project of all — which models there are, whether there is a
login — is asked in a folder of its own, with this name. **Not the zero**: that is the mark of a
login that is going, which nothing but its own command ends."""
OF_THE_BELL: Final = ProjectId(UUID(int=2))
"""And the session that judges whether to ring has a folder of its own as well: it sees no project,
and nobody who asks for the models waits for it."""


class LegTrade(StrEnum):
    """What a leg of a session is for, and so which tools it has (M14.7, ADR 0084 §3)."""

    PLAN = "PLAN"
    """It reads, asks, and proposes the goal and the roadmap. It writes nothing."""
    WORK = "WORK"
    """It works on one stage, in the copy."""
    CHECK = "CHECK"
    """The check of a stage: its tests, and a session that did not write the code, which reads and
    says yes or no. It writes nothing."""
    PUSH = "PUSH"
    """ELA sends its branch to the repository the user named (ADR 0085). No session is in this one,
    nor in the two after."""
    PULL_REQUEST = "PULL_REQUEST"
    """ELA opens the pull request of that branch, or changes the words of its own on it."""
    CHECKS = "CHECKS"
    """ELA waits for what the checks on GitHub say of a commit, and reads it."""


TO_GITHUB: Final = frozenset({LegTrade.PUSH, LegTrade.PULL_REQUEST, LegTrade.CHECKS})
"""The trades of what is done on GitHub, by ELA alone."""


class PlanWindow(_DomainModel):
    """Where one of the windows of the user's plan stood, as the provider said it: its name, how
    much of it was used up, from 0 to 1, and when it comes back."""

    name: _Name
    used: Annotated[float, Field(ge=0)] | None = None
    returns_at: UtcDatetime | None = None


class SessionChoice(_DomainModel):
    """Something a session decided by itself, and says so (T1): what, why, and what it left."""

    what: _Line
    why: Annotated[str, Field(max_length=STAGE_CHARS)] = ""
    instead_of: Annotated[str, Field(max_length=STAGE_CHARS)] = ""


class _Fact(_DomainModel):
    """One thing that happened to a project. Facts are added and never changed."""


class ModelChosen(_Fact):
    """The user chose the model — a yes, with who gave it —, having read where what the session
    reads goes. ``seen`` is the mark of what in their folder speaks to Claude Code, as ELA showed
    it: if it changed by the time ELA copies the folder, ELA asks again."""

    kind: Literal["MODEL_CHOSEN"] = "MODEL_CHOSEN"
    model: _Name
    by: _Name
    seen: _Name | None = None


class CopyMade(_Fact):
    """ELA has a copy of the project to work in, from ``commit``."""

    kind: Literal["COPY_MADE"] = "COPY_MADE"
    commit: _Commit


class PlanProposed(_Fact):
    """A session proposed the goal and the roadmap; ``fingerprint`` is of the two files as ELA
    would write them, byte by byte."""

    kind: Literal["PLAN_PROPOSED"] = "PLAN_PROPOSED"
    plan: ProjectPlan
    fingerprint: _Name


class PlanApproved(_Fact):
    """**The user's yes to the two files**, and to everything the page that showed them says: with
    it the work begins, and without it none does."""

    kind: Literal["PLAN_APPROVED"] = "PLAN_APPROVED"
    fingerprint: _Name
    by: _Name


class PlanWritten(_Fact):
    """ELA wrote the two files into the project, in ``commit``."""

    kind: Literal["PLAN_WRITTEN"] = "PLAN_WRITTEN"
    fingerprint: _Name
    commit: _Commit


class ChangeAsked(_Fact):
    """The user wrote what to change of the goal or of the roadmap: a session proposes them again,
    and they wait for another yes."""

    kind: Literal["CHANGE_ASKED"] = "CHANGE_ASKED"
    words: Annotated[str, Field(min_length=1, max_length=PHRASE_CHARS)]
    by: _Name


class LegBegan(_Fact):
    """A leg began: the ``number`` of the project's legs, one after the other. Without a
    ``session`` it is ELA alone, and nobody of Claude's is asked anything."""

    kind: Literal["LEG_BEGAN"] = "LEG_BEGAN"
    number: Annotated[int, Field(ge=1)]
    trade: LegTrade
    stage: Annotated[int, Field(ge=1)] | None = None
    resumed: _Name | None = None
    session: bool = True


class LegNamed(_Fact):
    """The session said its name: what comes after a crash goes on from it."""

    kind: Literal["LEG_NAMED"] = "LEG_NAMED"
    number: Annotated[int, Field(ge=1)]
    session_id: _Name


class LegEnded(_Fact):
    """How a leg ended. ``code`` is why it did not go as it must, ``None`` when the session ended
    its turn; ``done`` is the session's own word that the stage is finished, and proves nothing.
    ``text`` and ``choices`` are its words; ``cost`` is what Claude Code declares, charged to
    nobody; ``slept`` is how long the Mac was asleep meanwhile. ``looks`` is where it says that one
    sees what the stage has to be looked at — files of the project, or paths of the server that the
    line ``serves`` starts —, and ELA takes the pictures there."""

    kind: Literal["LEG_ENDED"] = "LEG_ENDED"
    number: Annotated[int, Field(ge=1)]
    session_id: _Name | None = None
    code: _Name | None = None
    message: _Said = ""
    done: bool = False
    text: _Said = ""
    choices: tuple[SessionChoice, ...] = ()
    asked: tuple[QuestionId, ...] = ()
    commit: _Commit | None = None
    looks: Annotated[tuple[_Line, ...], Field(max_length=LOOKS_MOST)] = ()
    serves: Annotated[str, Field(min_length=1, max_length=STAGE_CHARS)] | None = None
    returns_at: UtcDatetime | None = None
    windows: tuple[PlanWindow, ...] = ()
    cost: _Name | None = None
    seconds: Annotated[float, Field(ge=0)] = 0.0
    slept: Annotated[float, Field(ge=0)] = 0.0


class TestsRan(_DomainModel):
    """One command of tests as ELA ran it on a new copy of the commit, and how it ended; ``said``
    is the end of what it wrote."""

    __test__: ClassVar[bool] = False
    """For pytest, which would take its name for that of a test."""

    command: Annotated[str, Field(min_length=1, max_length=STAGE_CHARS)]
    passed: bool
    how: _Line
    said: _Said = ""


class StageChecked(_Fact):
    """What the check of a stage said of ``commit``. ``why`` is the reason of a no; ``judged`` is
    what the session that did not write the code says of a yes; ``absent`` names each check there
    was none of; ``touched`` are the files of stages done before that this one changed, and
    ``shown`` the texts a session of tomorrow would read as instructions, both read from git.

    A no goes back to the session. With ``stops`` it does not, and the work stops at once: the two
    files are not the ones the user said yes to, or ``starts`` names what this stage changed that
    something else starts by itself, and nothing was run."""

    kind: Literal["STAGE_CHECKED"] = "STAGE_CHECKED"
    number: Annotated[int, Field(ge=1)]
    stage: Annotated[int, Field(ge=1)]
    commit: _Commit
    passed: bool
    why: _Said = ""
    judged: _Said = ""
    tests: tuple[TestsRan, ...] = ()
    absent: tuple[_Line, ...] = ()
    touched: tuple[str, ...] = ()
    shown: tuple[str, ...] = ()
    starts: tuple[str, ...] = ()
    stops: QuestionCause | None = None

    @model_validator(mode="after")
    def _a_no_has_its_reason(self) -> StageChecked:
        if not self.passed and not self.why:
            raise ValueError("a check that says no says why")
        if self.passed and (self.stops is not None or any(not one.passed for one in self.tests)):
            raise ValueError("a check with a no in it did not pass")
        return self


class PictureSize(StrEnum):
    """How wide a page was when ELA took its picture."""

    PHONE = "PHONE"
    SCREEN = "SCREEN"


class Picture(_DomainModel):
    """One picture of a page of the project: where the page is, how wide it was, and ``digest``,
    the sha256 of the picture. It is the name of its file: what is shown is what was taken."""

    at: _Line
    size: PictureSize
    digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class StagePictured(_Fact):
    """What there is to see of ``commit``, which passed its check: the pictures ELA took on a new
    copy of it, and ``missing``, each one it could not take and why. **Neither a yes nor a no**:
    the user looks, with them or without. ``serves`` is the line of a session's that ELA started
    there, if it did: it is in no commit, and whoever looks at the pictures sees it."""

    kind: Literal["STAGE_PICTURED"] = "STAGE_PICTURED"
    stage: Annotated[int, Field(ge=1)]
    commit: _Commit
    pictures: tuple[Picture, ...] = ()
    missing: tuple[_Line, ...] = ()
    serves: Annotated[str, Field(min_length=1, max_length=STAGE_CHARS)] | None = None

    @model_validator(mode="after")
    def _says_something(self) -> StagePictured:
        if not self.pictures and not self.missing:
            raise ValueError("no picture, and nothing that says why")
        return self


class StageStopped(_Fact):
    """ELA stopped at a stage and asked the user ``question_id``."""

    kind: Literal["STAGE_STOPPED"] = "STAGE_STOPPED"
    cause: QuestionCause
    question_id: QuestionId
    stage: Annotated[int, Field(ge=1)] | None = None
    commit: _Commit | None = None


class StageClosed(_Fact):
    """The stage is done: every check that there is passed on ``commit``, and the user said yes to
    what is seen of it. What comes after goes on from there."""

    kind: Literal["STAGE_CLOSED"] = "STAGE_CLOSED"
    stage: Annotated[int, Field(ge=1)]
    commit: _Commit


class RepositoryNamed(_Fact):
    """The user said which repository of GitHub the work goes to, or — with ``None`` — that it goes
    to none (M14.7, ADR 0085 §1). From one of these on, what was asked and refused before is
    over."""

    kind: Literal["REPOSITORY_NAMED"] = "REPOSITORY_NAMED"
    repository: _Repository | None
    by: _Name


class SendingAsked(_Fact):
    """What goes to GitHub waits for the user's yes: the question is ``approval_id``, of the task
    ``task_id``, and the work of the project waits with it. **A task can ask twice**: a yes that was
    over before it was used is asked again, and that is another question."""

    kind: Literal["SENDING_ASKED"] = "SENDING_ASKED"
    trade: LegTrade
    task_id: TaskId
    approval_id: ApprovalId


class SendingRefused(_Fact):
    """The user said no to it. ELA does not ask again by itself: it does when they name the
    repository again."""

    kind: Literal["SENDING_REFUSED"] = "SENDING_REFUSED"
    trade: LegTrade
    by: _Name


class WorkPushed(_Fact):
    """``commit`` is on GitHub, at the end of ELA's branch. ``private`` is how the repository was
    when it left, ``yours`` how many commits of the user's own went out with it, and
    ``pull_request`` the number of the open one of that branch, if there was one: with ``ready``
    its title does not say that the work goes on, and without ``by_ela`` somebody else opened it."""

    kind: Literal["WORK_PUSHED"] = "WORK_PUSHED"
    repository: _Repository
    branch: _Name
    commit: _Commit
    private: bool
    yours: Annotated[int, Field(ge=0)] = 0
    pull_request: Annotated[int, Field(ge=1)] | None = None
    ready: bool = False
    by_ela: bool = True
    key_until: UtcDatetime | None = None


class PullRequestSet(_Fact):
    """The pull request of ELA's branch: ``opened`` by this leg, or found; with ``ready`` its title
    does not say any more that the work goes on. ``before`` is the number of the one that was closed
    or merged, when this took its place. **With** ``open`` **false it is not open any more, and
    with** ``by_ela`` **false somebody else opened it**: then nothing was changed of it."""

    kind: Literal["PULL_REQUEST_SET"] = "PULL_REQUEST_SET"
    repository: _Repository
    pull_request: Annotated[int, Field(ge=1)]
    opened: bool
    ready: bool
    before: Annotated[int, Field(ge=1)] | None = None
    open: bool = True
    by_ela: bool = True


class RemoteSays(StrEnum):
    """What the checks on GitHub said of a commit (ADR 0085 §8). **The first is the only yes, and
    the second the only no.**"""

    PASSED = "PASSED"
    FAILED = "FAILED"
    ABSENT = "ABSENT"
    """There are none: no workflow of the commit starts there, or none of them did anything."""
    NOT_STARTED = "NOT_STARTED"
    """There is a workflow that starts there, and no run of it appeared in the time ELA waits."""
    NOT_FINISHED = "NOT_FINISHED"
    """They were still going when the hour was over."""
    UNDECIDED = "UNDECIDED"
    """They ended without a yes and without a no: cancelled, or waiting for somebody."""


SILENT: Final = frozenset({RemoteSays.NOT_STARTED, RemoteSays.NOT_FINISHED, RemoteSays.UNDECIDED})
"""Neither a yes nor a no: ELA stops, and the user says."""


class RemoteChecked(_Fact):
    """What the checks on GitHub said of ``commit``, read from the runs of that very commit. ``why``
    is ELA's sentence; ``failed`` names, for a no, each job and step that did not pass: words of the
    project's. ``absent`` says what did not start, and why."""

    kind: Literal["REMOTE_CHECKED"] = "REMOTE_CHECKED"
    commit: _Commit
    says: RemoteSays
    why: Annotated[str, Field(min_length=1, max_length=STAGE_CHARS)]
    failed: tuple[_Line, ...] = ()
    absent: tuple[_Line, ...] = ()


class WholeApproved(_Fact):
    """The user said yes to all the work of the project up to ``commit``: **to that commit, and to
    nothing after it**. It is said under the whole diff; that they read all of it ELA does not know,
    and of a long file or of one that is not text the diff does not show everything (ADR 0085 §9).
    The merge is theirs, on GitHub."""

    kind: Literal["WHOLE_APPROVED"] = "WHOLE_APPROVED"
    commit: _Commit
    by: _Name


class RecordsForgotten(_Fact):
    """ELA deleted what Claude Code had written of the project's sessions: the project was closed
    thirty days before, or the user asked."""

    kind: Literal["RECORDS_FORGOTTEN"] = "RECORDS_FORGOTTEN"
    records: Annotated[int, Field(ge=0)]


class ProjectHalted(_Fact):
    """The user stopped the work: nothing goes on by itself until they say so."""

    kind: Literal["PROJECT_HALTED"] = "PROJECT_HALTED"
    by: _Name


class ProjectResumed(_Fact):
    """The user said to go on."""

    kind: Literal["PROJECT_RESUMED"] = "PROJECT_RESUMED"
    by: _Name


class ProjectClosed(_Fact):
    """The user closed the project: nothing of it goes on any more."""

    kind: Literal["PROJECT_CLOSED"] = "PROJECT_CLOSED"
    by: _Name


class PhoneSet(_Fact):
    """The user said whether their phone sees this project: with ``open`` false it is not there, in
    no list, no question, no picture and no count of what waits. Until they say, it is."""

    kind: Literal["PHONE_SET"] = "PHONE_SET"
    open: bool
    by: _Name


class NoticeVoice(StrEnum):
    """What the bell can say of a project (M14.7, ADR 0084 §10): each is a method of the bell."""

    STAGE_FINISHED = "STAGE_FINISHED"
    WAITS_FOR_YOU = "WAITS_FOR_YOU"
    ON_HOLD = "ON_HOLD"


class NoticeWhat(StrEnum):
    """What happened, of which the user may be told: a closed list, and no word of a project."""

    STAGE = "STAGE"
    """A stage passed its check, and the user's word where it needed one."""
    QUESTION = "QUESTION"
    LOOK = "LOOK"
    """There is something to look at, and to say yes to."""
    STUCK = "STUCK"
    """ELA stopped by itself, and asks: the tries or the noes are too many, or what a session wrote
    is not for ELA to let through."""
    ROADMAP = "ROADMAP"
    """A goal and a roadmap wait for a yes."""
    SENDING = "SENDING"
    """What would go to GitHub waits for a yes or a no."""
    MODEL = "MODEL"
    """The model has to be chosen again."""
    MEND = "MEND"
    """Something does not let the work go on, and time does not mend it."""
    LIMITS = "LIMITS"
    LOGIN = "LOGIN"
    NETWORK = "NETWORK"
    MACHINE = "MACHINE"
    """The Mac cannot go on now: the battery, the disk, something of before that is still alive."""

    @property
    def voice(self) -> NoticeVoice:
        if self is NoticeWhat.STAGE:
            return NoticeVoice.STAGE_FINISHED
        held = (NoticeWhat.LIMITS, NoticeWhat.LOGIN, NoticeWhat.NETWORK, NoticeWhat.MACHINE)
        return NoticeVoice.ON_HOLD if self in held else NoticeVoice.WAITS_FOR_YOU


class NoticeOutcome(StrEnum):
    """What became of it."""

    RANG = "RANG"
    LATER = "LATER"
    """It is looked at again at an hour that is written."""
    KEPT = "KEPT"
    """It did not ring: it is in the report, with why."""


class NoticeReason(StrEnum):
    """Why, in a word of ELA's. The sentence there may be is of the one who judged, and stays with
    what became of the judgement."""

    JUDGED = "JUDGED"
    ASKED = "ASKED"
    """The user asked for it: nobody judges that."""
    HOUR = "HOUR"
    """It was put off twice, and this is the hour."""
    LOGIN = "LOGIN"
    """Only the user can do the login, and without one nobody can judge."""
    NO_JUDGE = "NO_JUDGE"
    """The one who judges did not answer, or not in the form."""
    NO_PHONE = "NO_PHONE"
    """The user's phone does not see this project."""
    NO_BELL = "NO_BELL"
    """There is nothing to ring."""
    ANOTHER = "ANOTHER"
    """A stage that came after is finished too."""
    YOURS = "YOURS"
    """The user closed the stage, with their own yes to what they saw."""
    OVER = "OVER"
    """It was over before who judged it had answered."""
    NOT_ARRIVED = "NOT_ARRIVED"
    """It was rung for, and the ring did not arrive: it is rung for again."""


class NoticeWord(StrEnum):
    """What the user said of a notice."""

    COULD_WAIT = "COULD_WAIT"
    SHOULD_HAVE_RUNG = "SHOULD_HAVE_RUNG"


class NoticeBefore(_DomainModel):
    """One notice of before, as the card of a later one names it."""

    at: UtcDatetime
    what: NoticeWhat
    outcome: NoticeOutcome
    here: bool
    said: NoticeWord | None = None


class NoticeCard(_DomainModel):
    """What ELA knows when it decides whether to ring (T8, T9): **the whole of what the session that
    judges is told**, and what stays written with what the user says of it after. No field of it can
    hold a sentence, so no word of a project is ever in it: numbers, moments, and words of closed
    lists; the names in ``windows`` are the provider's. ``others`` is how many other projects can go
    on meanwhile, ``offset`` the minutes of the Mac's clock from UTC, ``seen_at`` when the user last
    did something with ELA since it started."""

    what: NoticeWhat
    since: UtcDatetime
    stage: Annotated[int, Field(ge=1)] | None
    stages: Annotated[int, Field(ge=0)]
    closed: Annotated[int, Field(ge=0)]
    stops: bool
    others: Annotated[int, Field(ge=0)]
    windows: tuple[PlanWindow, ...]
    now: UtcDatetime
    offset: int
    seen_at: UtcDatetime | None
    here: bool
    put_off: Annotated[int, Field(ge=0)]
    before: tuple[NoticeBefore, ...]


class Noticed(_Fact):
    """What ELA did about something the user may want to be told: ``about`` is the fact it is of.
    **One that rang arrived**: a ring that did not is put off, and ``until`` is the hour of the next
    look. ``why`` is the sentence of the one who judged — a session's words, content from outside
    —, and ``unjudged`` the code of why nobody did."""

    kind: Literal["NOTICED"] = "NOTICED"
    about: ProjectEventId
    what: NoticeWhat
    outcome: NoticeOutcome
    reason: NoticeReason
    card: NoticeCard
    until: UtcDatetime | None = None
    why: Annotated[str, Field(max_length=LINE_CHARS)] = ""
    unjudged: _Name | None = None
    cost: _Name | None = None

    @model_validator(mode="after")
    def _an_hour_is_of_what_was_put_off(self) -> Noticed:
        if (self.until is not None) != (self.outcome is NoticeOutcome.LATER):
            raise ValueError("what is put off has its hour, and nothing else has one")
        return self


class NoticeSaid(_Fact):
    """What the user said of a notice — it could wait, it should have rung —, or, with no word, that
    they take back what they had said."""

    kind: Literal["NOTICE_SAID"] = "NOTICE_SAID"
    notice: ProjectEventId
    word: NoticeWord | None
    by: _Name


class NoticeWish(_DomainModel):
    """What the user wants of the bell, as ELA understood it: that a voice rings — of one ``stage``
    only, when it is said —, or that nothing rings until an hour, from now or from a moment."""

    rings: NoticeVoice | None
    stage: Annotated[int, Field(ge=1)] | None = None
    quiet_from: UtcDatetime | None = None
    quiet_until: UtcDatetime | None = None

    @model_validator(mode="after")
    def _one_thing(self) -> NoticeWish:
        if (self.rings is None) == (self.quiet_until is None):
            raise ValueError("a wish is that something rings, or that nothing does until an hour")
        if self.stage is not None and self.rings is not NoticeVoice.STAGE_FINISHED:
            raise ValueError("only the end of a stage is of a stage")
        if self.quiet_from is not None and (
            self.quiet_until is None or self.quiet_from >= self.quiet_until
        ):
            raise ValueError("a quiet that begins later ends later still")
        return self


class NoticeWished(_Fact):
    """The user asked for it, in ``words``: it is applied as it is, and nobody judges it."""

    kind: Literal["NOTICE_WISHED"] = "NOTICE_WISHED"
    words: _Line
    wish: NoticeWish
    by: _Name


class NoticeWishDropped(_Fact):
    """The user took back what they had asked for."""

    kind: Literal["NOTICE_WISH_DROPPED"] = "NOTICE_WISH_DROPPED"
    wished: ProjectEventId
    by: _Name


ProjectFact = Annotated[
    ModelChosen
    | CopyMade
    | PlanProposed
    | PlanApproved
    | PlanWritten
    | ChangeAsked
    | LegBegan
    | LegNamed
    | LegEnded
    | StageChecked
    | StagePictured
    | StageStopped
    | StageClosed
    | ProjectHalted
    | ProjectResumed
    | ProjectClosed
    | PhoneSet
    | Noticed
    | NoticeSaid
    | NoticeWished
    | NoticeWishDropped
    | RepositoryNamed
    | SendingAsked
    | SendingRefused
    | WorkPushed
    | PullRequestSet
    | RemoteChecked
    | WholeApproved
    | RecordsForgotten,
    Field(discriminator="kind"),
]
"""Everything that can happen to a project: a closed list."""
BESIDE_THE_WORK: Final = (PhoneSet, Noticed, NoticeSaid, NoticeWished, NoticeWishDropped)
"""The facts that say nothing of the work: they come while it goes, and what comes next is the same
with them and without."""


class ProjectEvent(_DomainModel):
    """A fact of a project, with its moment. Where the project stands is read from these, every
    time, and kept nowhere (M14.7, ADR 0084 §1)."""

    id: ProjectEventId
    project_id: ProjectId
    at: UtcDatetime
    fact: ProjectFact


class Authorization(_DomainModel):
    """The grant the Guardian consumes. It is born in one of two ways (§30, §59).

    * From an :class:`Approval`: single use, ``max_uses=1``, ``approval_id`` set, bound to the
      ``task_id``/``step_id`` it was granted for, and no ``bounds``.
    * From a standing policy (§59): reusable, ``approval_id`` is ``None``, the scope says how far
      it reaches, ``bounds`` what it limits per call, and **it always ends** — ``expires_at`` is
      required (M13.12, ADR 0062; decision 3d). The user creates it, and only the route of its
      creation does (architecture rule 66); it is revoked, never modified.
    """

    id: AuthorizationId
    created_at: UtcDatetime
    capability_id: _CapabilityIdField
    scope: tuple[str, ...] = ()
    granted_by: Annotated[str, Field(min_length=1, max_length=NAME_MAX_LENGTH)]
    approval_id: ApprovalId | None = None
    task_id: TaskId | None = None
    step_id: StepId | None = None
    expires_at: UtcDatetime | None = None
    max_uses: Annotated[int, Field(gt=0)] | None = None
    bounds: PolicyBounds | None = None
    """The limits of a policy and the terms it was born under (M13.12); ``None`` for a yes."""
    revoked_at: UtcDatetime | None = None
    """When the policy was revoked (M13.12, decision 5): written once, by the store's ``revoke``."""
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)

    @model_validator(mode="after")
    def _approval_born_grants_are_single_use_and_bound(self) -> Authorization:
        """A grant with ``approval_id`` is single use and bound to its task and step (§30), and
        has no bounds; a grant without one always ends (M13.12, decision 3d).

        The invariants of the docstring, enforced (M4.3, ADR 0012 §1; M13.12, ADR 0062): a
        hand-built or tampered grant that claims an approval but is reusable or unbound is refused
        by the type, and so is a standing policy without an end — a permission nobody rereads stops
        being a choice.
        """
        if self.approval_id is None:
            if self.expires_at is None:
                raise ValueError(
                    "a standing authorization (§59) always expires: expires_at is required"
                )
            return self
        if self.bounds is not None:
            raise ValueError("an authorization born from an approval has no policy bounds")
        for name in ("task_id", "step_id"):
            if getattr(self, name) is None:
                raise ValueError(f"an authorization born from an approval needs {name}")
        if self.max_uses != 1:
            raise ValueError(
                f"an authorization born from an approval is single use (max_uses=1), "
                f"not {self.max_uses}"
            )
        return self


class AuditEvent(_DomainModel):
    """One significant event in the append-only audit trail (§32).

    Records what ELA did, why, under which authorization and with what result. This model is the
    shape of an entry; the append-only log itself is infrastructure.
    """

    id: AuditEventId
    created_at: UtcDatetime
    event_type: AuditEventType
    actor: Actor
    summary: str
    task_id: TaskId | None = None
    step_id: StepId | None = None
    capability_id: _CapabilityIdField | None = None
    decision_id: DecisionId | None = None
    authorization_id: AuthorizationId | None = None
    device_id: DeviceId | None = None
    tool_name: str | None = None
    usage: ProviderUsage | None = None
    error: ErrorMetadata | None = None
    payload: JsonMapping = _json_payload(
        "What the event carried, in the detail the audit trail needs (§32)."
    )


class ModelRoute(_DomainModel):
    """Which provider answers a model call, and with what profile (§25; ADR 0022).

    The decision of the Model Router, as data — the shape the Guardian's decision already has:
    the router chooses, the route *is* the choice, and the tool executes it. A datum can be
    compared, written into a result and **recomputed**, which an object cannot, and recomputing
    it from the arguments is exactly what the verifier of ``model.routed_as_asked`` does.

    ``provider`` is the **name** the :class:`~ela.ports.ProviderRegistryPort` knows, never the
    provider itself: the domain names things, it does not hold them. ``profile`` is a
    ``model_hint`` of §25 — ``quality``, ``balanced``, ``cheap``… — and never a vendor's model
    id, which only an adapter may know (§26, ADR 0020 §5). ``skipped`` are the providers of the
    route that were passed over because they were not usable, in the order the route names them:
    a choice that jumped over somebody says so (§33).
    """

    task_type: str | None
    provider: str
    profile: str
    skipped: tuple[str, ...] = ()


class ProviderRequest(_DomainModel):
    """A request to a model provider, in vendor-independent terms (§26, §50).

    Single text in, no provider-specific message format: the Core talks to an abstraction, and a
    multi-turn shape can be added later without changing what exists.
    """

    id: ProviderRequestId
    created_at: UtcDatetime
    purpose: str
    input: str
    instructions: str | None = None
    task_id: TaskId | None = None
    model_hint: str | None = None
    parameters: JsonMapping = _json_payload(
        "Provider-independent knobs, for instance the output budget (§50)."
    )
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class ProviderResult(_DomainModel):
    """What a model provider answered, plus what the call cost (§32, §50)."""

    id: ProviderResultId
    created_at: UtcDatetime
    request_id: ProviderRequestId
    provider: str
    model: str
    output: str
    usage: ProviderUsage
    finish_reason: str | None = None
    error: ErrorMetadata | None = None
    workspace: str | None = None
    """Where the provider says the call was billed, when it says it (M14.1, ADR 0057): for Anthropic
    the workspace the key belongs to, which holds ELA's two keys together — the second cap is the
    organization's monthly limit (ADR 0057 §1, revised on 2026-10-07). It is kept in the execution
    result and never in an audit event."""
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)


class ExecutionResult(_DomainModel):
    """The outcome of running one capability through a tool on a device (§63).

    Execution is not proof of success: ``status`` says how it ended and ``error`` says why.
    ``decision_id`` and ``authorization_id`` say under which decision the tool ran and which
    grant that run spent (§32; M5.3, ADR 0015): a result knows where it comes from, as an
    :class:`AuditEvent` does. Both are ``None`` for a result no executor produced.

    **A result that did not succeed says why** (§64; M13.1c, ADR 0055): every status but
    ``SUCCEEDED`` and ``STARTED`` — which has not ended — carries its ``error``, or the result is
    not built. Until M13.1c the executor minted one from the status, and that was the one reason
    nobody had given. A copy (``model_copy``) is not validated: the stores refuse it, at the one
    door every result passes.
    """

    id: ExecutionId
    created_at: UtcDatetime
    capability_id: _CapabilityIdField
    status: ExecutionStatus
    task_id: TaskId | None = None
    step_id: StepId | None = None
    tool_name: str | None = None
    device_id: DeviceId | None = None
    decision_id: DecisionId | None = None
    authorization_id: AuthorizationId | None = None
    output: JsonMapping = _json_payload("What the execution produced, if anything (§63).")
    error: ErrorMetadata | None = None
    usage: ProviderUsage | None = None
    """What a provider call inside this execution consumed (§32; M7.2, ADR 0021 §3).

    ``None`` for a tool that calls no provider, which is not the same as zero: zero tokens is a
    call that cost nothing, ``None`` is a tool that never made one. It is the only route by which
    "provider usage metadata" reaches the audit trail, the executor copying it into
    :attr:`AuditEvent.usage`.
    """
    duration_ms: Annotated[int, Field(ge=0)] | None = None
    worst_case: WorstCase | None = None
    """The reservation of a call that spends (§30; M14.1, ADR 0057): the most it can cost, on its
    ``STARTED`` record and on nothing else. The record is written only if the month's cap admits
    it, and it stays counted at this amount until an outcome closes it with a known cost."""
    metadata: JsonMapping = _json_payload(_METADATA_DESCRIPTION)

    @model_validator(mode="after")
    def _a_reservation_is_a_started_record(self) -> ExecutionResult:
        if self.worst_case is None:
            return self
        if self.status is not ExecutionStatus.STARTED:
            raise ValueError(
                f"a worst case is the reservation of a call about to be made, and a result that "
                f"ended {self.status.value} is not one (ADR 0057)"
            )
        return self

    @model_validator(mode="after")
    def _a_failure_says_why(self) -> ExecutionResult:
        if self.status not in _EXPLAINED and self.error is None:
            raise ValueError(
                f"a result that ended {self.status.value} says why, and this one has no error: "
                "a failure turned into information, not just FAILED (§64)"
            )
        return self


_EXPLAINED: Final = frozenset({ExecutionStatus.SUCCEEDED, ExecutionStatus.STARTED})
"""The statuses of a result that need no error: the one that succeeded, and the one that has not
ended (ADR 0021 §1)."""


# --------------------------------------------------------------------------------------
# Perception (§10, §11; M10.1, ADR 0028)
# --------------------------------------------------------------------------------------


class Assignment(_DomainModel):
    """A call to ``Tool.execute`` handed to a node that is not this process (M12.2, ADR 0038).

    The first entity of ELA that names a node and outlives the process that wrote it. It carries
    the half of the call the Core decided — the :class:`PermissionDecision`, once, with its id
    inside — and **not the arguments**: those are the step's (``TaskStep.arguments``, ADR 0018),
    and the plan is immutable, so ``(decision, step.arguments)`` *is* the call, read by reference
    when the node takes it (M12.1, D1). Copying them would add a place where the user's content
    lives (§57) without adding a fact.

    ``id`` is the key of a redelivery (M12.1, D7), minted by the Core and never derived: a step
    placed again gets a new one, so a late delivery for the old one stays distinguishable.
    ``device_id`` is the node the work was handed to — the fact, not the judgement: the placement
    is not persisted (ADR 0026 §2). ``authorization_id`` is the grant ``consume`` **spent**, which
    the STARTED record and the outcome will name.

    ``expires_at`` is the one expiry, whatever the state: every statement that decides — the
    claim, the expiry, "one per node", the gate of a delivery — asks "has it expired?" with one
    meaning. The deadline is closed (ADR 0005 §2-bis). Until a node takes the work it cannot
    outlive its decision, which the tool re-checks at the start of the call and not during it;
    after the claim what counts is the expiry of the work, renewable up to a cap.

    Built only by :mod:`ela.executive.assignments`, and rebuilt from a row by the mapper and by the
    fake of ``ela.testing`` (architecture rule 49): an assignment names a node and carries a bearer
    title, and one built by hand would skip every check that stands before it.
    """

    id: AssignmentId
    created_at: UtcDatetime
    task_id: TaskId
    step_id: StepId
    device_id: DeviceId
    decision: PermissionDecision
    authorization_id: AuthorizationId | None = None
    state: AssignmentState
    expires_at: UtcDatetime
    claimed_at: UtcDatetime | None = None
    delivered_at: UtcDatetime | None = None
    delivery_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    """The SHA-256 of the envelope the node delivered: what tells an identical replay from a
    conflict. In the private database only — never in an audit event, never in an error message:
    two digests side by side are two fingerprints of the user's content."""

    @model_validator(mode="after")
    def _the_call_it_carries_and_where_it_stands(self) -> Assignment:
        """An ALLOWED decision about this very step, with an expiry; the fields of each state."""
        decision = self.decision
        if decision.outcome is not PermissionOutcome.ALLOWED:
            raise ValueError(
                f"an assignment carries an ALLOWED decision, not {decision.outcome.value}: "
                "nothing the Guardian did not allow leaves the Core"
            )
        if decision.task_id != self.task_id or decision.step_id != self.step_id:
            raise ValueError("the decision is about another step: a decision is not transferable")
        if decision.expires_at is None:
            raise ValueError(
                "the decision never expires: a bearer title with no expiry is not handed to a "
                "node (ADR 0011 §9)"
            )
        if self.state in (AssignmentState.OFFERED, AssignmentState.WITHDRAWN):
            if self.claimed_at is not None:
                raise ValueError("an offer nobody took has no claimed_at")
            if self.expires_at > decision.expires_at:
                raise ValueError(
                    "an offer nobody took cannot outlive its decision: the tool checks the "
                    "decision when the call starts, not during it"
                )
        elif self.claimed_at is None and self.state is not AssignmentState.EXPIRED:
            raise ValueError(f"work that is {self.state.value} was claimed at some instant")
        if (self.delivered_at is None) != (self.delivery_digest is None):
            raise ValueError(
                "a delivery is an instant and a digest: delivered_at and "
                "delivery_digest go together"
            )
        if (self.state is AssignmentState.DELIVERED) != (self.delivered_at is not None):
            raise ValueError("delivered_at and delivery_digest belong to a DELIVERED assignment")
        return self


class SensorState(StrEnum):
    """The three states of §11, verbatim, for the microphone and the webcam.

    ``ACTIVE`` means **the device is in use by somebody**, not "ELA is capturing": §11 exists so
    the user knows whether their webcam is on, and ELA is only one of the programs that could have
    turned it on. Nothing widens this enum — it is the spec's, and it has three values.

    A state is never read alone. It travels inside a :class:`SensorStatus`, next to the
    :class:`SensorCause` that says whether it is an observation or a fail-safe default.
    """

    OFF = "OFF"
    AVAILABLE = "AVAILABLE"
    """Present, and not in use. *Not* "ELA may use it": whether ELA may is a permission, and
    permissions are reported separately (:class:`SystemPermission`)."""
    ACTIVE = "ACTIVE"


class SensorName(StrEnum):
    """The sensors of §11 by name — what a capability can declare that it turns on.

    Only what exists: §11 names the microphone and the webcam, and ELA can open one of them. A
    member for the other would be a value nothing can produce, which is the thing ADR 0026 §7
    calls worse than an absent defence; it arrives with the milestone that opens it.
    """

    MICROPHONE = "MICROPHONE"


class SensorCause(StrEnum):
    """Why a :class:`SensorState` is what it is (M10.1, decisions 3 and 4).

    The reason this exists instead of a fourth state: §11 declares three states and they are the
    spec's, while "ELA could not look" is a different fact from "the device is off". An enum that
    absorbs two different facts and a defence that cannot fire are the same mistake.

    **Anything other than** :attr:`OBSERVED` **means the state is the fail-safe default and not a
    claim about the world.** ``OFF`` alone does not exist: there is ``OFF because there is no
    hardware`` and ``OFF because nobody looked``, and neither of them says "it is switched off".

    ``DENIED_BY_SYSTEM`` is deliberately **not** here. Under §11-as-decided no state depends on a
    permission — the microphone is observed through CoreAudio, which asks nobody, and cameras are
    enumerated without TCC — so a "the system refuses" cause would be a value that can never fire.
    It is born in the milestone where ELA first tries to *make* a device ``ACTIVE``: there
    "macOS refuses me" will explain a state instead of being a separate fact. Until then the
    refusal is a :class:`PermissionState` on the permissions map, where it fires today.
    """

    OBSERVED = "OBSERVED"
    """ELA looked, and this is what it saw. The only cause that makes the state a fact."""
    NO_HARDWARE = "NO_HARDWARE"
    """``OFF`` because the device does not exist: a Mac with no camera, or a CI runner."""
    NOT_OBSERVABLE = "NOT_OBSERVABLE"
    """The question has no answer here: the webcam's "in use by anyone" (no public API), any
    operating system that is not macOS, or a probe that timed out, died or spoke nonsense."""
    NOT_LOOKING = "NOT_LOOKING"
    """ELA has not looked — either because it is configured not to (``ELA_PERCEPTION_ENABLED``)
    or because it has not looked *yet*. Both are the absence of an observation, not an
    observation of absence."""


class SystemPermission(StrEnum):
    """An operating-system permission ELA needs somebody to grant it (§10, §11, §57).

    Accessibility is not here: it gates Computer Control (§20), which is a different section and
    a different milestone. These three are the ones §10 and §11 need.
    """

    CAMERA = "CAMERA"
    MICROPHONE = "MICROPHONE"
    SCREEN_RECORDING = "SCREEN_RECORDING"


class PermissionState(StrEnum):
    """What the operating system answers about a :class:`SystemPermission`.

    Asking is not requesting: every one of these is read without showing the user anything and
    without ever raising a prompt. That is what makes "the permission is missing" a question with
    an answer rather than a failure to catch.

    :attr:`NOT_DETERMINED` is not :attr:`DENIED`. It means nobody has ever asked — and, for a
    process that is not a bundled application, nobody can: the prompt would have to be raised by
    the responsible process, and a daemon has none. The grant comes from the user in System
    Settings, or it does not come.
    """

    GRANTED = "GRANTED"
    DENIED = "DENIED"
    RESTRICTED = "RESTRICTED"
    """Refused by a policy the user cannot lift here: managed device, parental controls."""
    NOT_DETERMINED = "NOT_DETERMINED"
    NOT_OBSERVABLE = "NOT_OBSERVABLE"
    """Not read at all, or read as something this version does not understand (fail-safe: an
    unknown answer is never optimistically mapped to ``GRANTED``)."""


class ProbeFamily(StrEnum):
    """A group of readings that share a cadence (M10.1, decision 6).

    The families are not a taxonomy, they are measured cost classes and frequencies of change: the
    microphone goes on while you watch, a permission changes when a human clicks in System
    Settings. Each has its own ``ELA_PERCEPTION_*_INTERVAL_SECONDS``.

    The declaration order is the measurement, cheapest and fastest first, and a test asserts that
    the default intervals ascend along it — so a family added tomorrow has to say where it belongs
    rather than landing at the end by accident.

    ``APPLICATIONS`` joined in M10.3 and is the cheapest of the four — 0,26 ms for the window
    list, 0,001 ms for the frontmost application — and, like the rest of this ring, it costs **no
    permission at all**: measured from a process that was its own TCC responsible process, the
    owners, PIDs and geometry of every on-screen window come back in full. What does *not* come
    back there is the window **title**, which needs the same Screen Recording grant a screenshot
    needs and is content rather than state — so it is not here, and architecture rule 36 keeps it
    out.
    """

    SENSORS = "SENSORS"
    APPLICATIONS = "APPLICATIONS"
    SESSION = "SESSION"
    PERMISSIONS = "PERMISSIONS"


class SensorStatus(_DomainModel):
    """A §11 state and the reason it says what it says — the two never separate (M10.1).

    Nothing anywhere holds a bare :class:`SensorState`: not a field, not an API schema, not a line
    of the CLI. ``OFF (NOT_OBSERVABLE)`` and ``OFF (NO_HARDWARE)`` are different answers, and a
    reader shown only ``OFF`` has been told something ELA does not know.

    Same trade as :attr:`Device.privacy` starting at ``LOCAL_ONLY``: an undeclared value must never
    be read as a permission — here, an unobserved value must never be read as an observation.
    """

    state: SensorState
    cause: SensorCause


class RawObservation(_DomainModel):
    """What the operating system answered, in primitives — no domain vocabulary (M10.1, dec. 1).

    This is what crosses the boundary out of ELA's process, and it deliberately carries **no
    decision**: an ``int`` for an ``AVAuthorizationStatus``, a ``bool`` for "in use", ``None`` for
    "not read". Turning any of it into a :class:`SensorState` or a :class:`PermissionState` is
    :func:`ela.perception.interpret`, inside the package the coverage gate covers — which is what
    lets the adapter stay outside it honestly (architecture rule 34).

    ``None`` is the only way absence is expressed, and it means exactly one thing: *this was not
    read*. Whether that is because there is no hardware, because the probe timed out, or because
    this family was not due, the answer is the same shape and the core decides what it means.
    """

    camera_count: Annotated[int, Field(ge=0)] | None = None
    microphone_count: Annotated[int, Field(ge=0)] | None = None
    microphone_in_use: bool | None = None
    display_count: Annotated[int, Field(ge=0)] | None = None
    display_asleep: bool | None = None
    screen_locked: bool | None = None
    on_console: bool | None = None
    idle_seconds: Annotated[float, Field(ge=0)] | None = None
    running_bundle_ids: tuple[str, ...] | None = None
    """Bundle identifiers of the applications with a user interface, sorted.

    The identifier and not ``localizedName``, which is a string to *show*: on an Italian system it
    answers ``Terminale`` and ``Impostazioni di Sistema``, so comparing two observations on it
    would mean a change detector that fires when the system language changes. An application with
    no bundle identifier — it happens, the property is nullable — is not carried, because there is
    nothing to name it by.
    """
    frontmost_bundle_id: str | None = None
    window_count: Annotated[int, Field(ge=0)] | None = None
    """How many windows are on screen. A count, and nothing about any one of them: no title (rule
    36), and no geometry, because nothing in this milestone reads one."""
    camera_permission: int | None = None
    """``AVAuthorizationStatus`': 0 not determined, 1 restricted, 2 denied, 3 authorized. Kept as
    the integer the framework returned — naming it is the core's job, and an integer this version
    does not know becomes :attr:`PermissionState.NOT_OBSERVABLE` rather than a guess."""
    microphone_permission: int | None = None
    screen_recording_permission: bool | None = None


FAMILY_FIELDS: Final[Mapping[ProbeFamily, tuple[str, ...]]] = MappingProxyType(
    {
        ProbeFamily.SENSORS: ("camera_count", "microphone_count", "microphone_in_use"),
        ProbeFamily.SESSION: (
            "display_count",
            "display_asleep",
            "screen_locked",
            "on_console",
            "idle_seconds",
        ),
        ProbeFamily.PERMISSIONS: (
            "camera_permission",
            "microphone_permission",
            "screen_recording_permission",
        ),
        ProbeFamily.APPLICATIONS: (
            "running_bundle_ids",
            "frontmost_bundle_id",
            "window_count",
        ),
    }
)
"""Which field of :class:`RawObservation` belongs to which family.

One table, read by both sides: the probe to know what to read, the core to know what a refresh of
one family may overwrite. Two tables would drift, and the drift would show up as a phantom change
— a permission "changing" because the tick that refreshed the microphone did not read it.

A test asserts that this partitions :attr:`RawObservation.model_fields` **exactly**, so a field
added tomorrow cannot quietly belong to no family.
"""


def _freeze_permissions(
    value: Mapping[SystemPermission, PermissionState],
) -> Mapping[SystemPermission, PermissionState]:
    return MappingProxyType(dict(value))


def _thaw_permissions(
    value: Mapping[SystemPermission, PermissionState],
) -> dict[str, str]:
    return {permission.value: state.value for permission, state in value.items()}


_PermissionMap = Annotated[
    Mapping[SystemPermission, PermissionState],
    AfterValidator(_freeze_permissions),
    PlainSerializer(_thaw_permissions, return_type=dict[str, str]),
]
"""The permissions map, deeply immutable, serialising to plain strings like every other payload."""


class Observation(_DomainModel):
    """What ELA believes about this machine at one instant (§10, first ring; M10.1).

    Not a snapshot of the user's world: no screen content, no window titles, no audio, no image.
    Device states, operating-system permissions, the shape of the session and which applications
    are running — the things §10 calls "local detection", and nothing that needs a permission.

    **Why the window titles are still not here, now that the windows are counted** (M10.3): a
    title is content — a browser title carries a URL or an email subject — and it costs the same
    Screen Recording grant a screenshot costs, measured. So the count is state and comes free, the
    title is content and goes through the Guardian; architecture rule 36 is what keeps the line
    from being an intention.

    ``idle_seconds`` is the one behavioural datum, and it is carried **as a number**: turning it
    into "present" or "away" is a threshold, and a threshold is a decision that belongs to whoever
    decides (§45), not to whoever observes. It is also the one continuous field, so it is excluded
    from the fingerprint the change detector compares — see :func:`ela.perception.fingerprint`.
    """

    observed_at: UtcDatetime
    """When ELA formed this view. On the very first one, before any probe has run, this is the
    instant of the belief and not of an observation — every cause says so."""
    microphone: SensorStatus
    camera: SensorStatus
    permissions: _PermissionMap
    display_count: Annotated[int, Field(ge=0)] | None = None
    display_asleep: bool | None = None
    screen_locked: bool | None = None
    on_console: bool | None = None
    idle_seconds: Annotated[float, Field(ge=0)] | None = None
    running_bundle_ids: tuple[str, ...] | None = None
    """Which applications with a user interface are running, by bundle identifier (M10.3).

    State, not content: it says *that* Mail is open, never what is in it. It costs no permission,
    it does not leave the machine, and — like the rest of this model — it is not memory: ELA holds
    this observation and the previous one, so a restart forgets it (ADR 0028 §10)."""
    frontmost_bundle_id: str | None = None
    window_count: Annotated[int, Field(ge=0)] | None = None


class PerceptionChange(_DomainModel):
    """One thing that is no longer what it was, between two observations (§10; M10.1).

    Deliberately flat and stringly-typed: a change is something to *show*, and the observation
    next to it is where the values live with their types. It is not an audit event, and the
    distinction is the criterion of ADR 0028 — the audit records what ELA decides, not what the
    world does.
    """

    field: str
    """The fingerprint key, e.g. ``microphone`` or ``permissions.CAMERA``."""
    before: str
    after: str


class RawTextLine(_DomainModel):
    """One line the recognition helper read, and how sure it was (M10.3, ADR 0030).

    Primitives, like everything that crosses out of ELA's process: a string and a number. What a
    confidence of 0,5 *means* is not the adapter's to say — nothing is filtered on it, because a
    threshold is a decision and belongs to whoever decides (§45).
    """

    text: str
    confidence: Annotated[float, Field(ge=0, le=1)]


class RawRecognition(_DomainModel):
    """What the text-recognition helper did, in primitives — no verdict (M10.3, ADR 0030).

    The sibling of :class:`RawCapture` on the reading side, with one difference that was argued
    rather than assumed: **the payload travels here**, where the image's never did.

    ADR 0029 §4 kept the pixels out of the pipe because a helper killed at the timeout leaves a
    truncated base64 string that *decodes into a partial image* — a shorter answer shaped like an
    answer. JSON Lines is self-delimiting, so the same truncation is a parse error instead, and
    the failure mode that decided the image's direction does not exist here. The direction also
    gains something the image had to declare as a limit: the parent writes the file itself, so it
    is ``0o600`` from its first byte and never briefly carries the process umask.

    ``unsupported_languages`` is the reason a caller can tell "this screen has no text" from "ELA
    was configured with a language that does not exist" — measured, those two are the same answer
    from Vision, and a reading that can mean both must be split before it is handed on (ADR 0030
    §8).
    """

    exit_code: int | None = None
    killed: bool = False
    lines: tuple[RawTextLine, ...] = ()
    unsupported_languages: tuple[str, ...] = ()


class RawCapture(_DomainModel):
    """What the screen-capture helper did, in primitives — no verdict (M10.2, ADR 0029 §11).

    The mirror of :class:`RawObservation` on the acting side: it crosses the boundary out of ELA's
    process and carries **no decision**. Whether "exit code 1" means the permission is gone or the
    disk is full is not something the adapter may answer, and whether an answer is a success is
    read from the artefact, never from this.

    Deliberately without a ``bytes`` field, and without a path: the image never travels through
    this model, because the caller already owns the destination it asked the helper to write
    (ADR 0029 §4). What comes back is only how the helper ended.
    """

    exit_code: int | None = None
    """The helper's exit status; ``None`` when it never ran — no such operating system, or the
    process could not be started at all."""
    timed_out: bool = False
    """Whether the helper was killed for overstaying. Separate from ``exit_code`` because "it did
    not answer" and "it answered badly" are different facts, and only the first says nothing at
    all about the machine."""


class RawSpeech(_DomainModel):
    """What the speech helper did, in primitives — no verdict (M11.1, ADR 0033).

    The third of its kind, after :class:`RawCapture` and :class:`RawRecognition`, and the first
    on a channel that leaves no artefact at all: a spoken sentence is not a file, not a record and
    not a thing anybody can go back and look at. What comes back is only how the helper ended.

    **No text field, and that is the decision.** Architecture rule 40 keeps what ELA says off the
    disk; a model that carried the sentence back would put it into an ``ExecutionResult`` that is
    persisted, which is the same accumulation by another route (M11.1 dec. 7). What the tool
    reports about the words is their length and their digest, never the words.

    ``spoken_seconds`` is how long the helper ran. It is a **measurement and not a verdict**: it
    says the process was alive that long, never that a human heard anything — the distinction the
    verifier is built to state out loud (M11.1 dec. C).
    """

    exit_code: int | None = None
    """The helper's exit status; ``None`` when it never ran — no such operating system, or the
    process could not be started at all."""
    timed_out: bool = False
    """Whether the helper was killed for overstaying. Separate from ``exit_code`` for the reason
    :class:`RawCapture` separates them: "it did not answer" and "it answered badly" are different
    facts."""
    spoken_seconds: float | None = None
    """Wall-clock time the **sound** was being made; ``None`` when nothing was ever played.

    For the local voice that is the whole of the helper's life. For the online voice it is the
    playback alone, and never the synthesis (:attr:`synthesis_seconds`) — the verifier compares
    it against the time those words take to say, and a number that included a round-trip would
    make a sentence that was never played look like one that was (ADR 0034 §6).
    """
    synthesis_seconds: float | None = None
    """How long the audio took to arrive, when it came from somewhere. ``None`` for a voice that
    is this machine's own: there is nothing to wait for and nothing to report."""
    error: str | None = None
    """Which of :data:`~ela.ports.SPEECH_ERROR_CODES` this was, when the sound did not happen.

    The adapter names the failure and never decides what it means for the task — the same split
    ADR 0020 §7 made for the model provider, and for the same reason: whoever receives a failure
    must be able to tell a refused credential from an overload **without knowing who produced
    it**. A second implementation of :class:`~ela.ports.SpeechPort` reports these codes or it is
    not interchangeable with the first.
    """
    credits: int | None = None
    """What the provider says the sentence cost, from its own header — never an estimate.

    ADR 0020 §6 had to estimate a call's cost from a dated table, with a test that expires after
    180 days because no test notices a vendor changing its prices. This provider states the cost
    of every request, so ELA reports the number it was given (ADR 0034 §10). In credits, which
    the provider asserts; never in currency, which would depend on a plan ELA would have to keep
    up with.
    """
    history_item_id: str | None = None
    """The receipt: where the copy the provider kept can be found (ADR 0034 §10).

    Not the text and not content — an address. The retention is a cost the user accepted, and a
    cost accepted that nobody can then find again is a cost that was described rather than shown.
    """
    retryable: bool = False
    """Whether :attr:`error` is worth trying again. The **nature** of the failure and not the
    attempts left (ADR 0020 §7): a rate limit can succeed a minute later, a refused key cannot.
    ``False`` by default because a doubt is not a yes (§33)."""
    audio_bytes: int | None = None
    """How much audio arrived. ``None`` when none did, or when there was never a file to count —
    the local voice plays as it synthesises and no byte is ever ELA's to hold."""


class RawHeardToken(_DomainModel):
    """One token the transcriber produced, and how sure its decoder was (M11.2, ADR 0036).

    Primitives, like everything that crosses out of ELA's process. The probability is reported and
    never acted on: **no threshold lives anywhere in the perception**, because a threshold is a
    decision and belongs to whoever decides (§45) — the same line :class:`RawTextLine` holds for
    the OCR's confidences.

    Per **token** and not per segment, which is a fact about the engine and worth keeping: it says
    *which word* it was unsure of. Measured on 2026-09-09, the low ones land exactly on the word
    that is wrong or hard — ``Ela`` at 0,54 inside a sentence whose median is 0,998 — and a clean
    utterance has none below 0,69.
    """

    text: str
    probability: Annotated[float, Field(ge=0, le=1)]


class RawHeardSegment(_DomainModel):
    """One stretch of speech the transcriber returned, with where it sat in the audio."""

    text: str
    start_ms: Annotated[int, Field(ge=0)]
    end_ms: Annotated[int, Field(ge=0)]
    tokens: tuple[RawHeardToken, ...] = ()


class RawTranscript(_DomainModel):
    """What the listening did, in primitives — no verdict (M11.2, ADR 0036).

    The fourth of its kind, and the first that comes **in** from the room rather than out of ELA.
    Like :class:`RawRecognition` it carries its payload, for the same reason: a transcript is
    self-delimiting text, so a helper killed halfway is a parse error and not a shorter answer
    shaped like an answer (ADR 0029 §4).

    **No audio field, and no path to one.** The raw material is not kept (M11.2 dec. E): it lives
    on an anonymous inode for as long as the transcriber needs it and the kernel frees it when the
    descriptor closes, even if ELA dies mid-recording. What the caller gets is the derived datum.
    """

    exit_code: int | None = None
    """The helper's exit status; ``None`` when it never ran."""
    timed_out: bool = False
    """Whether a helper was killed for overstaying — "it did not answer" against "it answered
    badly", which :class:`RawCapture` separates for the same reason."""
    recorded_seconds: float | None = None
    """How long the microphone was actually open. A measurement, never a verdict: it does not say
    anybody spoke."""
    peak: int | None = None
    """The loudest sample in the whole recording, or ``None`` if nothing was ever recorded.

    **The one number that stands between a refused microphone and an invented sentence**, and it
    is here because of a measurement rather than a worry (2026-09-09). With the permission denied,
    opening the device *succeeds*: ``AudioQueueNewInput``, ``AudioQueueStart`` and every callback
    return exactly what they return when it is granted, and the buffers are full of zeros. Handed
    to a transcriber, thirty seconds of zeros come back as «Grazie a tutti.» — words nobody said,
    inside a result shaped like a success.

    A transcriber has no way to say "I heard nothing": the absence of signal reaches it *as*
    signal, and it answers with language. So whether there was a signal is decided **before** the
    thing that interprets it, and here is where that decision reads from. ``peak == 0`` is not a
    threshold — it is the fact that no sample differed from silence.
    """
    language: str | None = None
    """Which language the transcriber worked in. Reported so that "no words" can be told apart
    from "ELA was configured with a language this engine does not have" (ADR 0030 §8)."""
    segments: tuple[RawHeardSegment, ...] = ()
    """What was heard. Empty is a true answer — *nobody spoke in those seconds* — but only once
    :attr:`peak` and :attr:`error` have ruled out the other two ways of arriving empty."""
    error: str | None = None
    """Which of :data:`~ela.ports.LISTEN_ERROR_CODES` this was, when there is no transcript.

    The adapter names the failure and never decides what it means for the task (ADR 0020 §7): a
    second implementation reports these codes or it is not interchangeable with the first.
    """
    retryable: bool = False
    """Whether :attr:`error` is worth trying again. ``False`` by default, because a doubt is not a
    yes (§33)."""


# --------------------------------------------------------------------------------------
# Context (§44, §45; M10.4, ADR 0032)
# --------------------------------------------------------------------------------------


class ContextQuestion(StrEnum):
    """The seven things §44 says ELA must try to understand, one member each, in §44's order.

    They are an enum and not a docstring because the snapshot carries **all seven, always** —
    including the ones this ELA cannot answer. A question that does not appear is a question
    nobody notices ELA is not answering, and §44 is a list of what must be understood, not of
    what happens to be available.

    ``tests/docs/test_spec_context.py`` reads §44 out of the specification and binds it to this
    enum: a bullet added there fails until a member is added here, and the other way round.
    """

    CURRENT_ACTIVITY = "CURRENT_ACTIVITY"
    """"cosa sta facendo l'utente"."""
    PREVIOUS_ACTIVITY = "PREVIOUS_ACTIVITY"
    """"cosa stava facendo prima"."""
    TASKS_IN_FLIGHT = "TASKS_IN_FLIGHT"
    """"quali task sono in corso"."""
    DEADLINES = "DEADLINES"
    """"quali scadenze esistono"."""
    DEVICE_IN_USE = "DEVICE_IN_USE"
    """"quale dispositivo sta usando"."""
    RELEVANT_INFORMATION = "RELEVANT_INFORMATION"
    """"quali informazioni sono rilevanti"."""
    PROJECT_ACTIVITY = "PROJECT_ACTIVITY"
    """"cosa sta accadendo nei progetti"."""


class ContextSource(StrEnum):
    """A place a context answer could come from — the ones ELA has, and the ones it has not.

    The five that do not exist are members with the same standing as the five that do, because
    naming an absence is the only way it can be reported. Which is which is **never written
    down**: it is derived from :data:`SOURCE_FIELDS` against the fields
    :class:`ContextSnapshot` actually has (ADR 0032 §3), so a source whose field arrives stops
    being missing in the same commit that adds it.
    """

    PERCEPTION = "PERCEPTION"
    """What ELA sees of this machine (§10, §11): the first ring."""
    CHANGES = "CHANGES"
    """What changed since the previous observation, and how far back that reaches."""
    TASKS = "TASKS"
    """The tasks ELA owns (§14, §15), their state and the step under way."""
    TASK_DEADLINES = "TASK_DEADLINES"
    """The deadlines of those tasks — the ones ELA holds, never every deadline there is."""
    DEVICES = "DEVICES"
    """The registry of nodes (§16)."""
    CALENDAR = "CALENDAR"
    """**Absent.** §44's own worked example starts here. Belongs with §39."""
    MAIL = "MAIL"
    """**Absent.** §39."""
    DOCUMENTS = "DOCUMENTS"
    """**Absent.** §23."""
    PROJECTS = "PROJECTS"
    """**Absent.** No Project entity exists; §21 lists projects among the kinds of memory."""
    RELEVANCE = "RELEVANCE"
    """**Absent.** Relevance is a judgement: §45, or §21's importance. Not composable."""


SOURCE_FIELDS: Final[Mapping[ContextSource, str]] = MappingProxyType(
    {
        ContextSource.PERCEPTION: "activity",
        ContextSource.CHANGES: "recent",
        ContextSource.TASKS: "work",
        ContextSource.TASK_DEADLINES: "deadlines",
        ContextSource.DEVICES: "device",
        ContextSource.CALENDAR: "calendar",
        ContextSource.MAIL: "mail",
        ContextSource.DOCUMENTS: "documents",
        ContextSource.PROJECTS: "projects",
        ContextSource.RELEVANCE: "relevance",
    }
)
"""Which field of :class:`ContextSnapshot` carries each source — including the ones with none.

This is the whole mechanism of ADR 0032 §3. A source is *held* exactly when the field it names
is a field of the snapshot, so the day somebody adds ``calendar`` the absence disappears by
construction and there is no second list to remember. The direction is the fail-safe one: a
source whose field does not exist is **missing**, never quietly answered.
"""

QUESTION_SOURCES: Final[Mapping[ContextQuestion, tuple[ContextSource, ...]]] = MappingProxyType(
    {
        ContextQuestion.CURRENT_ACTIVITY: (ContextSource.PERCEPTION,),
        ContextQuestion.PREVIOUS_ACTIVITY: (ContextSource.CHANGES,),
        ContextQuestion.TASKS_IN_FLIGHT: (ContextSource.TASKS,),
        ContextQuestion.DEADLINES: (ContextSource.TASK_DEADLINES, ContextSource.CALENDAR),
        ContextQuestion.DEVICE_IN_USE: (ContextSource.DEVICES,),
        ContextQuestion.RELEVANT_INFORMATION: (
            ContextSource.RELEVANCE,
            ContextSource.MAIL,
            ContextSource.DOCUMENTS,
        ),
        ContextQuestion.PROJECT_ACTIVITY: (
            ContextSource.PROJECTS,
            ContextSource.MAIL,
            ContextSource.DOCUMENTS,
        ),
    }
)
"""What would answer each question of §44 — everything, not only what exists.

``DEADLINES`` is the row that decided the shape: ELA knows the deadlines of its own tasks and
not the ones in a calendar, so the question is answered *and* incomplete at once. A partition
into answered/unanswered would have had to pick one, and either pick is a lie.
"""


def _freeze_state_counts(value: Mapping[TaskState, int]) -> Mapping[TaskState, int]:
    return MappingProxyType(dict(value))


def _thaw_state_counts(value: Mapping[TaskState, int]) -> dict[str, int]:
    return {state.value: total for state, total in value.items()}


_StateCounts = Annotated[
    Mapping[TaskState, int],
    AfterValidator(_freeze_state_counts),
    PlainSerializer(_thaw_state_counts, return_type=dict[str, int]),
]
"""How many live tasks are in each state — frozen like every mapping in the domain."""


class ContextQuestionStatus(_DomainModel):
    """One question of §44, what answers it here, and what is missing from the answer.

    Both lists can be empty; never both at once, and never overlapping — the two are the halves
    of one partition computed by ``ela.context.held``. A question with sources and missing
    sources at the same time is not a defect: it is ``DEADLINES``.
    """

    question: ContextQuestion
    answered_by: tuple[ContextSource, ...] = ()
    missing: tuple[ContextSource, ...] = ()


class ContextActivity(_DomainModel):
    """What the user is doing, as far as state can say it (§44, first line).

    Straight from :class:`Observation`, and stopping exactly where it stops: which applications
    are running, which is frontmost, how many windows, how long since an input. No window title
    (rule 36), no screen text, no pixel — answering "what is the user doing" by reading the
    screen costs a capability, and what costs a capability is not context (rule 38).

    ``observed_at`` is the one age that differs from the snapshot's ``at``: the cadence means a
    family inside its interval answers with what it last saw (ADR 0028 §6).
    """

    observed_at: UtcDatetime
    microphone: SensorStatus
    camera: SensorStatus
    permissions: _PermissionMap
    display_count: Annotated[int, Field(ge=0)] | None = None
    display_asleep: bool | None = None
    screen_locked: bool | None = None
    on_console: bool | None = None
    idle_seconds: Annotated[float, Field(ge=0)] | None = None
    running_bundle_ids: tuple[str, ...] | None = None
    frontmost_bundle_id: str | None = None
    window_count: Annotated[int, Field(ge=0)] | None = None


class ContextDevice(_DomainModel):
    """The node ELA is running on (§44, "quale dispositivo sta usando").

    One node in v0.1, and ``is_local`` says which one rather than leaving it implied.

    ``available`` is a **boolean and not a** :class:`DeviceAvailability`, and that is architecture
    rule 20 rather than a preference: availability is derived from the heartbeat by the registry,
    and nobody outside ``ela.devices`` may read the field. What a composer is entitled to is the
    registry's answer, which is what this carries — the same shape ``/diagnostics`` already uses.
    """

    device_id: DeviceId
    name: str
    os: OperatingSystem
    available: bool
    status: DeviceStatus
    is_local: bool
    last_seen_at: UtcDatetime | None = None


class ContextTask(_DomainModel):
    """One live task, and the step under way if there is one (§44, "quali task sono in corso").

    ``goal`` is the user's own words, and it is here by decision (ADR 0032 §5): ``GET /tasks``
    already returns it to the same reader under the same token, and "three tasks" without saying
    which does not answer §44. It is the only user content in the whole snapshot, and rule 39 is
    what keeps it out of an audit event and out of a provider request.
    """

    task_id: TaskId
    goal: str
    state: TaskState
    deadline: UtcDatetime | None = None
    current_step_id: StepId | None = None
    current_step_goal: str | None = None


class ContextApproval(_DomainModel):
    """A request waiting for the user's answer (§30) — that it waits, and for what.

    No ``prompt``: it may carry a declared ``purpose`` (ADR 0029 §6), and an argument is shown
    where the capability declares it, for the question it declares it for. A composed picture is
    not that question.
    """

    approval_id: ApprovalId
    task_id: TaskId
    capability_id: _CapabilityIdField
    expires_at: UtcDatetime | None = None


class ContextWork(_DomainModel):
    """What ELA has under way (§44, third line), and how much of it is being shown.

    ``shown`` and ``total`` are the criterion of ADR 0032 §9-bis: a live task outside the limit
    must not vanish quietly, because "there are no more" and "I am not showing you the rest" are
    different facts. ``total`` comes from ``TaskRepository.count``, never from loading.
    """

    shown: Annotated[int, Field(ge=0)]
    """How many live tasks this section carries."""
    total: Annotated[int, Field(ge=0)]
    """How many there are. ``shown < total`` is a truncation, and it is said out loud."""
    tasks: tuple[ContextTask, ...] = ()
    states: _StateCounts = Field(default_factory=dict)
    pending_approvals: tuple[ContextApproval, ...] = ()

    @model_validator(mode="after")
    def _shown_is_what_is_shown(self) -> ContextWork:
        if self.shown != len(self.tasks):
            raise ValueError("shown must be the number of tasks carried")
        if self.total < self.shown:
            raise ValueError("total cannot be smaller than what is shown")
        return self


class ContextDeadline(_DomainModel):
    """One deadline ELA holds — the instant, and nothing derived from it.

    No ``overdue``: comparing the instant with the snapshot's ``at`` is the reader's, and a
    derived judgement here would be deciding for whoever decides (§45; ADR 0028 §5 did the same
    for ``idle_seconds``).
    """

    task_id: TaskId
    goal: str
    state: TaskState
    deadline: UtcDatetime


class ContextDeadlines(_DomainModel):
    """The deadlines ELA holds, and how many of them are being shown (ADR 0032 §9-bis)."""

    shown: Annotated[int, Field(ge=0)]
    total: Annotated[int, Field(ge=0)]
    deadlines: tuple[ContextDeadline, ...] = ()

    @model_validator(mode="after")
    def _shown_is_what_is_shown(self) -> ContextDeadlines:
        if self.shown != len(self.deadlines):
            raise ValueError("shown must be the number of deadlines carried")
        if self.total < self.shown:
            raise ValueError("total cannot be smaller than what is shown")
        return self


class ContextEvent(_DomainModel):
    """One state change of a live task, for "cosa stava facendo prima" (§44, second line).

    A task event and never an audit event: the audit is the trail of what **ELA decided** (§32),
    and reading it back into a composed picture is a second use of the log that deserves its own
    decision rather than a side effect (ADR 0032 §11). Rule 39 makes that structural.
    """

    task_id: TaskId
    event_type: TaskEventType
    at: UtcDatetime
    previous_state: TaskState | None = None
    new_state: TaskState | None = None


class ContextRecent(_DomainModel):
    """How far back ELA can see, and what changed in that window (§44, second line).

    ``since`` is not decoration. Without it "what was the user doing before" means two things at
    once — *little happened* and *I have not been looking long* — which is the ambiguity ADR 0030
    §8 says to split before handing a reading on. With it, the horizon is a fact: here it is
    seconds, because ELA keeps the current observation and the previous one and nothing else
    (ADR 0028 §10). On the very first tick ``since`` equals the observation's own instant and
    ``changes`` is empty, which is a true answer and not a missing one.
    """

    since: UtcDatetime
    changes: tuple[PerceptionChange, ...] = ()
    events: tuple[ContextEvent, ...] = ()


class ContextSnapshot(_DomainModel):
    """The answer to §44 at one instant: what ELA can say, and what it cannot (M10.4, ADR 0032).

    Composed on read and never stored. It is context and not memory, and the line is the test of
    ADR 0032 §4: **if the fact can be recomputed it is context; if losing it loses information it
    is memory.** So there is no importance here, no confidence, no expiry and no privacy level —
    those four fields of §21 govern something that is *kept*, and this keeps nothing. A restart
    loses nothing because there was nothing to lose.

    No ``JsonMapping`` on this model or on any of its sections, for the reason ADR 0028 §11 gives
    the perception models: a free-form bag is exactly where a window title, a file name or a
    fragment of recognised text would end up "just for context".

    ``questions`` carries all seven of §44 — see :class:`ContextQuestion`.
    """

    at: UtcDatetime
    """The one instant. Every age in the snapshot is relative to this; four routes joined by a
    caller would be four instants, which is one of the four things this model adds."""
    activity: ContextActivity
    device: ContextDevice | None = None
    """``None`` only when the registry does not hold the local node — a composition ELA can be
    in, and one that must be visible rather than guessed at."""
    work: ContextWork
    deadlines: ContextDeadlines
    recent: ContextRecent
    questions: tuple[ContextQuestionStatus, ...] = ()


# --------------------------------------------------------------------------------------
# What a command printed, and how a surface shows it (M13.2, ADR 0047)
# --------------------------------------------------------------------------------------


class CommandOutput(_DomainModel):
    """One stream of a command, kept as a head and a tail, and **where** it was cut (M13.2 dec. 8).

    The first time ELA keeps a part of something and declares it: a model truncated its answer and
    said so only in ``finish_reason``, a capture over its ceiling was refused. Here the output of a
    program is kept — its beginning **and** its end, because the beginning of ``git log`` and the
    end of ``pytest`` are each the part that matters — and the numbers say what is missing, so that
    «there is no more» and «I am not showing you the rest» stay two facts (ADR 0032 §9-bis).

    **Every number counts raw bytes**, counted before any decoding: ``cut_after`` is the length of
    the head, ``shown`` the bytes of the head and of the tail, ``missing`` what is between them,
    ``total`` what the program wrote. ``replaced`` is how many sequences were not UTF-8 and became
    U+FFFD. The relations are stated here, as ``ContextWork`` states its own, rather than trusted to
    the tool that fills them in: numbers that contradict each other are not a stream.
    """

    head: str
    tail: str
    cut_after: Annotated[int, Field(ge=0)]
    missing: Annotated[int, Field(ge=0)]
    shown: Annotated[int, Field(ge=0)]
    total: Annotated[int, Field(ge=0)]
    replaced: Annotated[int, Field(ge=0)]

    @model_validator(mode="after")
    def _the_numbers_agree(self) -> CommandOutput:
        if self.total != self.shown + self.missing:
            raise ValueError("total is what is shown plus what is missing")
        if self.cut_after > self.shown:
            raise ValueError("the cut falls after the head, inside what is shown")
        if self.missing == 0 and (self.tail or self.cut_after != self.shown):
            raise ValueError("without a cut everything is in the head and the tail is empty")
        if self.replaced == 0 and (
            len(self.head.encode()) != self.cut_after
            or len(self.tail.encode()) != self.shown - self.cut_after
        ):
            # With a replacement one character stands for one to four bytes, and the lengths of
            # the text can no longer be compared with the raw counts; without one they must match.
            raise ValueError(
                "the head is cut_after bytes and the tail is the rest of what is shown"
            )
        return self


_ESCAPED: Final[dict[int, str]] = {
    **{code: f"\\x{code:02x}" for code in (*range(0x20), 0x7F, *range(0x80, 0xA0))},
    **{code: f"\\u{code:04x}" for code in (*range(0x2028, 0x202F), *range(0x2066, 0x206A))},
    **{code: f"\\u{code:04x}" for code in (0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF)},
    ord("\\"): "\\\\",
    # Three controls by the name a reader already knows them by.
    ord("\n"): "\\n",
    ord("\t"): "\\t",
    ord("\r"): "\\r",
}
"""Every character that deceives a reader, and how it is written instead.

The C0 controls, DEL and the C1 controls — an ESC or a CSI is a sequence a terminal obeys; the
bidirectional controls, which reorder a line in a page; the separators of lines and of paragraphs,
which begin a line where nobody sees one begin (M14.7); the zero-width characters, which hide a
difference inside a word that looks the same; and the backslash, or ``\\x1b`` written by a program
and the ESC character would read the same."""

_IN_A_QUESTION: Final = str.maketrans(_ESCAPED)
_IN_AN_OUTPUT: Final = str.maketrans(
    {code: seen for code, seen in _ESCAPED.items() if chr(code) not in "\n\t"}
)


def visible(text: str, *, lines: bool) -> str:
    """``text`` with every character that deceives a reader made into one they can see.

    ``lines`` keeps newline and tab: in the output of a result they are the text. In a question they
    are made visible too — an argument ``"status\\n--force"`` would read as two — and a carriage
    return never survives, because it rewrites the line it is on.

    **The one rendering of the three surfaces** (M13.2 dec. 13): the command line, the Command
    Center and the companion call this, and ``tests/architecture/test_terminal_rules.py`` refuses a
    surface that does not and a module that holds a copy of the table.
    """
    return text.translate(_IN_AN_OUTPUT if lines else _IN_A_QUESTION)


def is_text(value: object) -> bool:
    """Whether every string in ``value`` — a JSON value, however nested — is text.

    A lone surrogate (``"\\ud800"``) is a string for the JSON parser FastAPI uses and text for
    nobody else: it does not encode, so no file, program, database or page takes it. **The one
    definition** (M13.3, ADR 0048): the plan reads it where arguments are born, and the executor
    where a result is kept, whichever machine produced it (ADR 0047 §16).
    """
    if isinstance(value, str):
        try:
            value.encode()
        except UnicodeEncodeError:
            return False
        return True
    if isinstance(value, Mapping):
        return all(is_text(key) and is_text(one) for key, one in value.items())
    if isinstance(value, tuple | list):
        return all(is_text(one) for one in value)
    return True


def amount(how_many: int, one: str, many: str) -> str:
    """``how_many`` and its noun, singular for one and plural for any other number (M13.15, ADR
    0071; decision 21): «1 use», «2 uses», «1 giorno», «0 giorni».

    **The one place the singular is decided**: the API and the command line call it with English
    words, the Command Center with Italian ones, and :func:`ela.api.companion.counted` asks
    :func:`noun` for its own. A number never wears a hand-written «(s)» on a surface of the
    policies.
    """
    return f"{how_many} {noun(how_many, one, many)}"


def noun(how_many: int, one: str, many: str) -> str:
    """The noun for ``how_many``: ``one`` for one, ``many`` for any other number — **the decision
    itself** (M13.15, ADR 0071; decision 21), which :func:`amount` and the companion's ``counted``
    read and nobody writes again."""
    return one if how_many == 1 else many


def listed(items: tuple[str, ...] | list[str]) -> str:
    """Arguments as a list whose borders are visible (M13.2 dec. 12).

    Never recomposed into a line of shell and never joined with a comma: ``git status --short`` and
    ``["git status --short"]`` are two commands, ``["a, b"]`` and ``["a", "b"]`` two lists. Each
    item in quotes, rendered as a question renders, with a quote inside escaped after the
    backslashes are: so ``\\"`` can only ever be a quote of the argument.
    """
    quoted = (visible(item, lines=False).replace('"', '\\"') for item in items)
    return "[" + ", ".join(f'"{item}"' for item in quoted) + "]"


def ela_home() -> Path:
    """``<home>/.ela``: ELA's home — beside each other the database, the workspace, the captures
    and the folder a node keeps its secret in, when nobody declared them elsewhere (M13.14, ADR
    0068; decision 9).

    **One definition**: the four defaults that wrote ``~/.ela`` by themselves read it here, and the
    list of the places no policy reaches names it whatever those four say — a database moved
    elsewhere leaves the home where it is. Computed when asked, never at import time: the user's
    home is read at the call, so a test that moves it moves this. A path and not a folder: nothing
    is created and nothing is looked at.
    """
    return Path.home() / ".ela"
