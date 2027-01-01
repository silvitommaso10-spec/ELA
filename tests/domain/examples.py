"""One readable, fully populated instance of every domain model, shared by the tests.

The instances are hand-written on purpose: they are the "identity card" of each entity and make
a failing round-trip readable, where a generated value would not. The property tests in
``test_properties.py`` cover the rest of the value space.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from typing import Final
from uuid import UUID

from pydantic import BaseModel

from ela.domain import (
    Actor,
    ActorKind,
    Admission,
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
    CapabilityId,
    CapabilitySpec,
    CommandOutput,
    ContextActivity,
    ContextApproval,
    ContextDeadline,
    ContextDeadlines,
    ContextDevice,
    ContextEvent,
    ContextQuestion,
    ContextQuestionStatus,
    ContextRecent,
    ContextSnapshot,
    ContextSource,
    ContextTask,
    ContextWork,
    Covered,
    DecisionId,
    Device,
    DeviceAvailability,
    DeviceCapability,
    DeviceCapabilityName,
    DeviceId,
    DeviceRole,
    DeviceStatus,
    ELAIdentity,
    Enrollment,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    IdentityId,
    IntentChannel,
    IntentId,
    Ledger,
    ModelRoute,
    NetworkKind,
    Observation,
    OperatingSystem,
    PerceptionChange,
    PerformanceClass,
    PermissionDecision,
    PermissionOutcome,
    PermissionState,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    PolicyBounds,
    PolicyTerms,
    PolicyWords,
    PowerSource,
    PrivacyLevel,
    ProjectId,
    ProviderRequest,
    ProviderRequestId,
    ProviderResult,
    ProviderResultId,
    ProviderUsage,
    Question,
    QuestionCause,
    QuestionId,
    RawCapture,
    RawHeardSegment,
    RawHeardToken,
    RawObservation,
    RawRecognition,
    RawSpeech,
    RawTextLine,
    RawTranscript,
    Reservation,
    RiskLevel,
    SensorCause,
    SensorState,
    SensorStatus,
    SessionCover,
    StepId,
    SystemPermission,
    Task,
    TaskEvent,
    TaskEventId,
    TaskEventType,
    TaskId,
    TaskPlan,
    TaskState,
    TaskStep,
    UserIntent,
    WorstCase,
)
from tests.domain.projects import PROJECT_EXAMPLES


def _uuid(tail: int) -> UUID:
    return UUID(f"00000000-0000-4000-8000-{tail:012d}")


NOW: Final = datetime(2026, 9, 4, 10, 30, tzinfo=UTC)
LATER: Final = datetime(2026, 9, 4, 11, 0, tzinfo=UTC)
MUCH_LATER: Final = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)

IDENTITY_ID: Final = IdentityId(_uuid(1))
INTENT_ID: Final = IntentId(_uuid(2))
TASK_ID: Final = TaskId(_uuid(3))
STEP_ID: Final = StepId(_uuid(4))
OTHER_STEP_ID: Final = StepId(_uuid(5))
PLAN_ID: Final = PlanId(_uuid(6))
TASK_EVENT_ID: Final = TaskEventId(_uuid(7))
DEVICE_ID: Final = DeviceId(_uuid(8))
DECISION_ID: Final = DecisionId(_uuid(9))
AUTHORIZATION_ID: Final = AuthorizationId(_uuid(10))
APPROVAL_ID: Final = ApprovalId(_uuid(11))
AUDIT_EVENT_ID: Final = AuditEventId(_uuid(12))
PROVIDER_REQUEST_ID: Final = ProviderRequestId(_uuid(13))
PROVIDER_RESULT_ID: Final = ProviderResultId(_uuid(14))
EXECUTION_ID: Final = ExecutionId(_uuid(15))

MODEL_AUTHOR: Final = PlanAuthor(
    by=PlanAuthorKind.MODEL, result_id=EXECUTION_ID, model="claude-opus-5-6"
)
"""A plan the model wrote through the Planner: the result it came from, the model that wrote it
(M14.2, ADR 0058; decision 5)."""

WRITE_NOTE: Final = CapabilityId("workspace.write_note")
MODEL_COMPLETE: Final = CapabilityId("model.complete")

DEVICE_CAPABILITY: Final = DeviceCapability(
    name=DeviceCapabilityName("gpu.cuda"),
    available=True,
    attributes={"vram_gb": 24, "families": ["ada", "hopper"]},
)

ELA_ACTOR: Final = Actor(kind=ActorKind.ELA, id="ela")

PROVIDER_USAGE: Final = ProviderUsage(
    input_tokens=1_200,
    output_tokens=340,
    cached_input_tokens=800,
    cost=Decimal("0.0123"),
    currency="EUR",
    latency_ms=1_450,
)

WORST_CASE: Final = WorstCase(
    amount=Decimal("0.508192"),
    currency="USD",
    model="claude-haiku-5-5",
    input_tokens=995_904,
    output_tokens=4_096,
)
"""The most one call to Haiku 5.5 can cost with 4096 tokens out: the window less the output in,
the output out, at the tier the window reaches (M14.1, ADR 0057 §2; ADR 0086 §2). It was Haiku 4.5's
until M14.6b, which took that model out of the list."""

HAIKU_4_5_ID: Final = "claude-haiku-4-5-20251001"
"""The id of Haiku 4.5 as the world still writes it — a row of October in a real database, a route
somebody pinned in a real ``.env`` — and, since M14.6b (2026-11-11), no model of ELA's list: to ELA
it is a hint that names nothing, like any other. Written here once, as a fact of the world and not
as a model of the list; ``tests/providers/test_pricing.py`` asserts that it is not in the list."""

OPUS_5_5_ID: Final = "claude-opus-5-5"
SONNET_5_5_ID: Final = "claude-sonnet-5-5"
"""The ids of Opus 5.5 and Sonnet 5.5 as the world still writes them, and since M14.8 (2026-12-28,
ADR 0086) no models of ELA's list: like the id of Haiku 4.5 above, written here once."""

RESERVATION: Final = Reservation(
    task_id=TASK_ID,
    step_id=STEP_ID,
    started_id=EXECUTION_ID,
    amount=Decimal("0.60"),
    currency="USD",
    model="claude-haiku-5-5",
    input_tokens=991_808,
    output_tokens=8_192,
)
"""What the cap set aside for a guided session of the browser: its most, and the model and the
tokens of one of its calls (M14.3, ADR 0060)."""

ADMISSION: Final = Admission(
    session=STEP_ID,
    call=1,
    model="claude-haiku-5-5",
    max_tokens=8_192,
    worst=Decimal("0.004608"),
    input_tokens=5_120,
    request_bytes=4_096,
)
"""One call of that session, let out by its budget: the call, its worst case on what it carries
(M14.1d, ADR 0091), and its bytes."""

SESSION_AUTHOR: Final = PlanAuthor(
    by=PlanAuthorKind.SESSION, session=STEP_ID, model="claude-haiku-5-5"
)
"""A plan of a gesture, written by the model of a guided session (M14.3, ADR 0060)."""

LEDGER: Final = Ledger(spent=Decimal("3.21"), reserved=Decimal("0.216384"), open=1, unknown=1)
"""A month with a cost written and a reservation held — the ``ela spend`` of M14.1 §8."""

ERROR_METADATA: Final = ErrorMetadata(
    code="tool.timeout",
    message="the note was not written",
    cause="the workspace was locked by another process",
    tool_name="workspace_notes",
    model="model-large",
    device_id=DEVICE_ID,
    attempted_fix="retry after 2s",
    successful_fix="retry after releasing the lock",
    retryable=True,
    details={"attempts": 2},
)

ELA_IDENTITY: Final = ELAIdentity(
    id=IDENTITY_ID,
    created_at=NOW,
    version="0.1.0",
    owner="tommaso",
    metadata={"note": "una sola identità logica"},
)

USER_INTENT: Final = UserIntent(
    id=INTENT_ID,
    created_at=NOW,
    text="Preparami tutto per la riunione di domani.",
    channel=IntentChannel.VOICE,
    device_id=DEVICE_ID,
    metadata={"locale": "it-IT"},
)

OTHER_STEP: Final = TaskStep(
    id=OTHER_STEP_ID,
    created_at=NOW,
    goal="raccogliere l'agenda e i partecipanti",
    required_capabilities=(MODEL_COMPLETE,),
    risk=RiskLevel.SAFE,
    expected_result="agenda e lista dei partecipanti",
    requires_authorization=False,
)

TASK_STEP: Final = TaskStep(
    id=STEP_ID,
    created_at=NOW,
    goal="scrivere il briefing della riunione",
    required_capabilities=(WRITE_NOTE, MODEL_COMPLETE),
    preferred_device_traits=(DeviceCapabilityName("gpu.cuda"), DeviceCapabilityName("keyboard")),
    dependencies=(OTHER_STEP_ID,),
    risk=RiskLevel.LOW,
    expected_result="una nota con i punti principali",
    success_conditions=("la nota esiste", "contiene i partecipanti"),
    requires_authorization=False,
)

TASK_PLAN: Final = TaskPlan(
    id=PLAN_ID,
    created_at=NOW,
    task_id=TASK_ID,
    goal="preparare la riunione di domani",
    steps=(OTHER_STEP, TASK_STEP),  # a valid DAG: TASK_STEP depends on OTHER_STEP (M3.2)
    author=PlanAuthor(by=PlanAuthorKind.HAND),
    metadata={"planner": "executive-core"},
)

TASK: Final = Task(
    id=TASK_ID,
    created_at=NOW,
    goal="preparare la riunione di domani",
    state=TaskState.PLANNING,
    intent_id=INTENT_ID,
    plan_id=PLAN_ID,
    parent_id=None,
    deadline=LATER,
    metadata={"priority": "high"},
)

TASK_EVENT: Final = TaskEvent(
    id=TASK_EVENT_ID,
    created_at=NOW,
    task_id=TASK_ID,
    event_type=TaskEventType.STATE_CHANGED,
    step_id=STEP_ID,
    previous_state=TaskState.CREATED,
    new_state=TaskState.PLANNING,
    message="il planner ha preso in carico il task",
    metadata={"source": "task-engine"},
)

DEVICE: Final = Device(
    id=DEVICE_ID,
    created_at=NOW,
    name="MacBook",
    os=OperatingSystem.MACOS,
    role=DeviceRole.WORKER,
    availability=DeviceAvailability.ONLINE,
    status=DeviceStatus.BUSY,
    capabilities=(DEVICE_CAPABILITY,),
    available_tools=("workspace_notes", "browser"),
    performance=PerformanceClass.HIGH,
    network=NetworkKind.LOCAL,
    power_source=PowerSource.AC,
    privacy=PrivacyLevel.TRUSTED,
    current_workload=0.35,
    last_seen_at=LATER,
    metadata={"role": "work node"},
)

ENROLLMENT: Final = Enrollment(
    code_hash=sha256(b"un codice d'esempio, mai un codice vero").hexdigest(),
    created_at=NOW,
    expires_at=MUCH_LATER,
    privacy=PrivacyLevel.TRUSTED,
    role=DeviceRole.WORKER,
    consumed_at=LATER,
    device_id=DEVICE_ID,
)

WAITING_ENROLLMENT: Final = ENROLLMENT.model_copy(update={"consumed_at": None, "device_id": None})
"""The same code before a node presents it: what ``ela node enroll`` leaves in the store."""

ENROLLED_DEVICE: Final = DEVICE.model_copy(update={"id": DeviceId(_uuid(17)), "revision": 1})
"""A node born from a code: revision 1, its first announcement (ADR 0037 §5)."""

SECRET_HASH: Final = sha256(b"the secret of a node, never a real one").hexdigest()
"""The SHA-256 of a node's secret, as the registry keeps it (ADR 0037 §6)."""

CAPABILITY_SPEC: Final = CapabilitySpec(
    id=WRITE_NOTE,
    created_at=NOW,
    description="scrive una nota dentro uno scope autorizzato",
    risk=RiskLevel.LOW,
    input_schema={
        "type": "object",
        "properties": {"path": {"type": "string"}, "body": {"type": "string"}},
        "required": ["path", "body"],
    },
    scope=("workspace/notes",),
    scoped_arguments=("path",),
    requires_authorization=True,
    metadata={"introduced_in": "0.1"},
)

PERMISSION_DECISION: Final = PermissionDecision(
    id=DECISION_ID,
    created_at=NOW,
    capability_id=WRITE_NOTE,
    outcome=PermissionOutcome.REQUIRES_APPROVAL,
    risk=RiskLevel.LOW,
    reason="lo scope richiesto non è coperto da nessuna autorizzazione attiva",
    task_id=TASK_ID,
    step_id=STEP_ID,
    authorization_id=None,
    approval_id=APPROVAL_ID,
    expires_at=LATER,
    metadata={"guardian": "v0"},
)

ALLOWED_DECISION: Final = PERMISSION_DECISION.model_copy(
    update={"outcome": PermissionOutcome.ALLOWED, "approval_id": None, "reason": "permesso"}
)
"""What an assignment carries: ALLOWED, about its step, with an expiry (M12.2, ADR 0038)."""

ASSIGNMENT_ID: Final = AssignmentId(_uuid(18))

ASSIGNMENT: Final = Assignment(
    id=ASSIGNMENT_ID,
    created_at=NOW,
    task_id=TASK_ID,
    step_id=STEP_ID,
    device_id=ENROLLED_DEVICE.id,
    decision=ALLOWED_DECISION,
    authorization_id=AUTHORIZATION_ID,
    state=AssignmentState.CLAIMED,
    expires_at=MUCH_LATER,
    claimed_at=LATER,
)
"""Work a remote node has taken: claimed, with the grant the ``consume`` spent."""

APPROVAL: Final = Approval(
    id=APPROVAL_ID,
    created_at=NOW,
    task_id=TASK_ID,
    step_id=STEP_ID,
    capability_id=WRITE_NOTE,
    targets=("workspace/notes/briefing.md",),
    prompt="Posso scrivere il briefing in workspace/notes?",
    status=ApprovalStatus.GRANTED,
    decision_id=DECISION_ID,
    responded_at=LATER,
    responded_by="tommaso",
    expires_at=MUCH_LATER,
    metadata={"channel": "phone"},
)

QUESTION: Final = Question(
    id=QuestionId(_uuid(19)),
    created_at=NOW,
    project_id=ProjectId(_uuid(20)),
    session_id="0c10e830-1f75-4a97-9d94-405d2c5f1ec5",
    model="opus",
    cause=QuestionCause.OUTSIDE_NEEDED,
    text="Di che colore è il pulsante?",
    choices=("rosso", "verde"),
    answer="verde",
    answered_at=LATER,
    answered_by="tommaso",
    heard_at=MUCH_LATER,
)

SINGLE_USE_AUTHORIZATION: Final = Authorization(
    id=AUTHORIZATION_ID,
    created_at=NOW,
    capability_id=WRITE_NOTE,
    scope=("workspace/notes",),
    granted_by="tommaso",
    approval_id=APPROVAL_ID,
    task_id=TASK_ID,
    step_id=STEP_ID,
    expires_at=LATER,
    max_uses=1,
    metadata={"origin": "approval"},
)

POLICY_TERMS: Final = PolicyTerms(
    limits=("budget",), uncovered=("route",), free=("text",), route="browsing", model="m"
)
"""What a policy of §59 must bound for a capability that admits one (M13.12, ADR 0062)."""

POLICY_BOUNDS: Final = PolicyBounds(terms=POLICY_TERMS, limits={"budget": "1.10"})
"""The limits of a policy and the terms they were born under (M13.12)."""

POLICY_WORDS: Final = PolicyWords(
    does="writes any file in these folders", goes="into these folders, and is not taken back"
)
"""What the preview of a policy says it does and where it goes (M13.14, ADR 0068)."""

COVERED: Final = Covered(
    capability_id=CapabilityId("browser.read_as_you"),
    input_schema={"type": "object", "properties": {"site": {"type": "string"}}},
)
"""What the capability of a session declares its reads are (M13.9, ADR 0063)."""

SESSION_COVER: Final = SessionCover(
    session=STEP_ID,
    task_id=TASK_ID,
    capability_id=CapabilityId("browser.guided_as_you"),
    sites=("www.youtube.com",),
)
"""The room's word about an open guided session (M13.9, ADR 0063)."""

POLICY_AUTHORIZATION: Final = Authorization(
    id=AuthorizationId(_uuid(16)),
    created_at=NOW,
    capability_id=WRITE_NOTE,
    scope=("workspace/notes",),
    granted_by="tommaso",
    approval_id=None,
    expires_at=LATER,
    metadata={"origin": "policy"},
)
"""A grant without ``approval_id``: since M13.12 it always expires (decision 3d)."""

AUDIT_EVENT: Final = AuditEvent(
    id=AUDIT_EVENT_ID,
    created_at=NOW,
    event_type=AuditEventType.TOOL_EXECUTED,
    actor=ELA_ACTOR,
    summary="nota scritta in workspace/notes/briefing.md",
    task_id=TASK_ID,
    step_id=STEP_ID,
    capability_id=WRITE_NOTE,
    decision_id=DECISION_ID,
    authorization_id=AUTHORIZATION_ID,
    device_id=DEVICE_ID,
    tool_name="workspace_notes",
    usage=PROVIDER_USAGE,
    error=None,
    payload={"path": "workspace/notes/briefing.md", "bytes": 2048},
)

MODEL_ROUTE: Final = ModelRoute(
    task_type="reasoning",
    provider="provider-a",
    profile="quality",
    skipped=("provider-b",),
)

PROVIDER_REQUEST: Final = ProviderRequest(
    id=PROVIDER_REQUEST_ID,
    created_at=NOW,
    purpose="briefing",
    input="Riassumi le email correlate alla riunione di domani.",
    instructions="Rispondi in italiano, per punti.",
    task_id=TASK_ID,
    model_hint="reasoning",
    parameters={"max_output_tokens": 800},
    metadata={"router": "quality"},
)

PROVIDER_RESULT: Final = ProviderResult(
    id=PROVIDER_RESULT_ID,
    created_at=LATER,
    request_id=PROVIDER_REQUEST_ID,
    provider="provider-a",
    model="model-large",
    output="Tre punti principali: ...",
    usage=PROVIDER_USAGE,
    finish_reason="end_turn",
    error=None,
    metadata={"attempt": 1},
)

EXECUTION_RESULT: Final = ExecutionResult(
    id=EXECUTION_ID,
    created_at=LATER,
    capability_id=WRITE_NOTE,
    status=ExecutionStatus.FAILED,
    task_id=TASK_ID,
    step_id=STEP_ID,
    tool_name="workspace_notes",
    device_id=DEVICE_ID,
    decision_id=DECISION_ID,
    authorization_id=AUTHORIZATION_ID,
    output={"written": False},
    error=ERROR_METADATA,
    usage=PROVIDER_USAGE,
    duration_ms=2_400,
    metadata={"verified": False},
)

# Perception (M10.1): what this Mac looked like while M10.1 was written — a webcam present but
# never observable as in use, a microphone observed idle, and Screen Recording denied. The
# example of a milestone about missing permissions should show one missing.
SENSOR_STATUS: Final = SensorStatus(state=SensorState.AVAILABLE, cause=SensorCause.OBSERVED)

RAW_OBSERVATION: Final = RawObservation(
    camera_count=2,
    microphone_count=2,
    microphone_in_use=False,
    display_count=1,
    display_asleep=False,
    screen_locked=False,
    on_console=True,
    idle_seconds=0.2,
    camera_permission=0,
    microphone_permission=0,
    screen_recording_permission=False,
)

# The helper ran and came back cleanly. The interesting values of this model are the other two —
# a non-zero code and ``timed_out`` — and they are what the tool's tests exercise; the example is
# the ordinary one, as every example here is.
RAW_CAPTURE: Final = RawCapture(exit_code=0)

# The helper spoke and came back cleanly. ``spoken_seconds`` is the measured duration of an
# ordinary sentence at ``say``'s default rate on this machine — 1,65 s for 33 characters, and the
# ratio is what the verifier's floor is set ten times below (M11.1 dec. C).
RAW_SPEECH: Final = RawSpeech(exit_code=0, spoken_seconds=1.65)

RAW_HEARD_TOKEN: Final = RawHeardToken(text=" Ela", probability=0.543607)
"""The measured one: the word the decoder was least sure of, inside a sentence it got right."""
RAW_HEARD_SEGMENT: Final = RawHeardSegment(
    text=" Ela, sposta la call di domani.", start_ms=0, end_ms=1840, tokens=(RAW_HEARD_TOKEN,)
)
RAW_TRANSCRIPT: Final = RawTranscript(
    exit_code=0,
    recorded_seconds=3.21,
    peak=3330,
    language="it",
    segments=(RAW_HEARD_SEGMENT,),
)
"""A peak of 3330 is what a granted microphone measured on 2026-09-09; zero is what a refused one
measured, with every return code saying success."""

# One line of Italian read perfectly, which is what the accurate level does: measured on a known
# image, every line correct down to nine-point type, confidence 1,00.
RAW_TEXT_LINE: Final = RawTextLine(text="Riunione trimestrale", confidence=1.0)

# The helper read one line and had every language it was asked for. ``unsupported_languages`` is
# the interesting value and the tool's tests exercise it: it is what keeps "this screen has no
# text" apart from "ELA was configured with a language macOS does not have" (ADR 0030 §8).
RAW_RECOGNITION: Final = RawRecognition(exit_code=0, lines=(RAW_TEXT_LINE,))

OBSERVATION: Final = Observation(
    observed_at=datetime(2026, 9, 8, 15, 0, tzinfo=UTC),
    microphone=SENSOR_STATUS,
    camera=SensorStatus(state=SensorState.AVAILABLE, cause=SensorCause.NOT_OBSERVABLE),
    permissions={
        SystemPermission.CAMERA: PermissionState.NOT_DETERMINED,
        SystemPermission.MICROPHONE: PermissionState.NOT_DETERMINED,
        SystemPermission.SCREEN_RECORDING: PermissionState.DENIED,
    },
    display_count=1,
    display_asleep=False,
    screen_locked=False,
    on_console=True,
    idle_seconds=0.2,
)

PERCEPTION_CHANGE: Final = PerceptionChange(
    field="microphone", before="AVAILABLE (OBSERVED)", after="ACTIVE (OBSERVED)"
)

# --- Context (M10.4, ADR 0032) -------------------------------------------------------------
# One snapshot, of the kind ``GET /context`` really answers with: a machine somebody is using,
# one live task with a step under way, one deadline, and the two questions §44 asks that this
# ELA has no source for at all.

CONTEXT_ACTIVITY: Final = ContextActivity(
    observed_at=datetime(2026, 9, 8, 15, 0, tzinfo=UTC),
    microphone=SENSOR_STATUS,
    camera=SensorStatus(state=SensorState.AVAILABLE, cause=SensorCause.NOT_OBSERVABLE),
    permissions={
        SystemPermission.CAMERA: PermissionState.NOT_DETERMINED,
        SystemPermission.MICROPHONE: PermissionState.NOT_DETERMINED,
        SystemPermission.SCREEN_RECORDING: PermissionState.DENIED,
    },
    display_count=1,
    display_asleep=False,
    screen_locked=False,
    on_console=True,
    idle_seconds=0.2,
    running_bundle_ids=("com.apple.Terminal", "com.apple.mail"),
    frontmost_bundle_id="com.apple.Terminal",
    window_count=4,
)

CONTEXT_DEVICE: Final = ContextDevice(
    device_id=DEVICE.id,
    name=DEVICE.name,
    os=DEVICE.os,
    available=True,
    status=DeviceStatus.IDLE,
    is_local=True,
    last_seen_at=datetime(2026, 9, 8, 14, 59, tzinfo=UTC),
)

CONTEXT_TASK: Final = ContextTask(
    task_id=TASK.id,
    goal=TASK.goal,
    state=TaskState.EXECUTING,
    deadline=datetime(2026, 9, 9, 9, 0, tzinfo=UTC),
    current_step_id=TASK_STEP.id,
    current_step_goal=TASK_STEP.goal,
)

CONTEXT_APPROVAL: Final = ContextApproval(
    approval_id=APPROVAL.id,
    task_id=APPROVAL.task_id,
    capability_id=APPROVAL.capability_id,
    expires_at=datetime(2026, 9, 8, 15, 30, tzinfo=UTC),
)

CONTEXT_WORK: Final = ContextWork(
    tasks=(CONTEXT_TASK,),
    shown=1,
    total=1,
    states={TaskState.EXECUTING: 1},
    pending_approvals=(CONTEXT_APPROVAL,),
)

COMMAND_OUTPUT: Final = CommandOutput(
    head="1\n2\n",
    tail="99\n100\n",
    cut_after=4,
    missing=280,
    shown=11,
    total=291,
    replaced=0,
)
"""A stream of ``seq 1 100`` kept as four bytes of head and seven of tail (M13.2 dec. 8)."""

CONTEXT_DEADLINE: Final = ContextDeadline(
    task_id=TASK.id,
    goal=TASK.goal,
    state=TaskState.EXECUTING,
    deadline=datetime(2026, 9, 9, 9, 0, tzinfo=UTC),
)

CONTEXT_DEADLINES: Final = ContextDeadlines(deadlines=(CONTEXT_DEADLINE,), shown=1, total=1)

CONTEXT_EVENT: Final = ContextEvent(
    task_id=TASK.id,
    event_type=TaskEventType.STATE_CHANGED,
    at=datetime(2026, 9, 8, 14, 58, tzinfo=UTC),
    previous_state=TaskState.QUEUED,
    new_state=TaskState.EXECUTING,
)

CONTEXT_RECENT: Final = ContextRecent(
    since=datetime(2026, 9, 8, 14, 59, 58, tzinfo=UTC),
    changes=(PERCEPTION_CHANGE,),
    events=(CONTEXT_EVENT,),
)

CONTEXT_QUESTION_STATUS: Final = ContextQuestionStatus(
    question=ContextQuestion.DEADLINES,
    answered_by=(ContextSource.TASK_DEADLINES,),
    missing=(ContextSource.CALENDAR,),
)
"""The row that decided the shape: answered **and** incomplete at the same time (ADR 0032 §3)."""

CONTEXT_SNAPSHOT: Final = ContextSnapshot(
    at=datetime(2026, 9, 8, 15, 0, tzinfo=UTC),
    activity=CONTEXT_ACTIVITY,
    device=CONTEXT_DEVICE,
    work=CONTEXT_WORK,
    deadlines=CONTEXT_DEADLINES,
    recent=CONTEXT_RECENT,
    questions=(CONTEXT_QUESTION_STATUS,),
)

EXAMPLES: Final[dict[type[BaseModel], BaseModel]] = {
    type(example): example
    for example in (
        COMMAND_OUTPUT,
        QUESTION,
        ELA_ACTOR,
        DEVICE_CAPABILITY,
        PROVIDER_USAGE,
        WORST_CASE,
        RESERVATION,
        ADMISSION,
        LEDGER,
        MODEL_AUTHOR,
        ERROR_METADATA,
        ELA_IDENTITY,
        USER_INTENT,
        TASK_STEP,
        TASK_PLAN,
        TASK,
        TASK_EVENT,
        DEVICE,
        ENROLLMENT,
        CAPABILITY_SPEC,
        PERMISSION_DECISION,
        APPROVAL,
        SINGLE_USE_AUTHORIZATION,
        POLICY_TERMS,
        POLICY_BOUNDS,
        POLICY_WORDS,
        COVERED,
        SESSION_COVER,
        AUDIT_EVENT,
        MODEL_ROUTE,
        PROVIDER_REQUEST,
        PROVIDER_RESULT,
        EXECUTION_RESULT,
        ASSIGNMENT,
        SENSOR_STATUS,
        RAW_OBSERVATION,
        RAW_CAPTURE,
        RAW_SPEECH,
        RAW_HEARD_TOKEN,
        RAW_HEARD_SEGMENT,
        RAW_TRANSCRIPT,
        OBSERVATION,
        PERCEPTION_CHANGE,
        RAW_TEXT_LINE,
        RAW_RECOGNITION,
        CONTEXT_ACTIVITY,
        CONTEXT_DEVICE,
        CONTEXT_TASK,
        CONTEXT_APPROVAL,
        CONTEXT_WORK,
        CONTEXT_DEADLINE,
        CONTEXT_DEADLINES,
        CONTEXT_EVENT,
        CONTEXT_RECENT,
        CONTEXT_QUESTION_STATUS,
        CONTEXT_SNAPSHOT,
        *PROJECT_EXAMPLES,
    )
}
"""One example per model, keyed by class: the parametrisation used by most tests."""
