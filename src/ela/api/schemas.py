"""What the API accepts and returns, written out (ADR 0023 §6).

The wire shape is a **decision**, so it is declared here instead of being ``model_dump()`` of a
domain entity: a field added to the domain tomorrow must not leave the machine because nobody
noticed. The names follow the domain's — ``required_capabilities``, ``dependencies`` — because a
second vocabulary for the same things would be a translation table nobody asked for.

Two leaf values are reused as they are: :class:`~ela.domain.ProviderUsage` and
:class:`~ela.domain.ErrorMetadata`. They are values and not entities, and what an
:class:`~ela.domain.AuditEvent` carries in them *is* their shape.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import (
    Annotated,
    Any,
    Final,
    Literal,
    Self,
    TypedDict,
    cast,
)
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    SerializerFunctionWrapHandler,
    StrictBool,
    StrictInt,
    StringConstraints,
    field_validator,
    model_serializer,
    model_validator,
)

from ela.audit.chain import ChainSummary
from ela.domain import (
    ANSWER_CHARS,
    GITHUB,
    LINE_CHARS,
    NODE_NAME_PATTERN,
    PHRASE_CHARS,
    REPOSITORY_PATTERN,
    SOURCE_CHARS,
    Actor,
    Approval,
    ApprovalStatus,
    AuditEvent,
    AuditEventType,
    CapabilityId,
    ContextActivity,
    ContextDeadlines,
    ContextDevice,
    ContextQuestionStatus,
    ContextRecent,
    ContextWork,
    Device,
    DeviceCapability,
    DeviceCapabilityName,
    DeviceId,
    DeviceRole,
    DeviceStatus,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    Halt,
    JsonMapping,
    LegTrade,
    NetworkKind,
    NoticeOutcome,
    NoticeReason,
    NoticeVoice,
    NoticeWhat,
    NoticeWished,
    NoticeWord,
    OperatingSystem,
    PerceptionChange,
    PerformanceClass,
    PermissionDecision,
    PermissionState,
    PictureSize,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    PlanWindow,
    PowerSource,
    PrivacyLevel,
    ProjectEvent,
    ProjectEventId,
    ProjectId,
    ProviderUsage,
    Question,
    QuestionCause,
    RemoteSays,
    RiskLevel,
    SensorStatus,
    SessionChoice,
    StepId,
    StepState,
    SystemPermission,
    Task,
    TaskId,
    TaskPlan,
    TaskState,
    TaskStep,
    TestsRan,
    WorstCase,
    is_text,
)
from ela.executive import ASKED, REPORTABLE, Delivery, Envelope, Verdict, check_envelope
from ela.executive.answers import AnswerGesture, As, Taken, has_a_yes
from ela.executive.moves import (
    ELA_ASKS,
    Needed,
    plan_of,
    waiting,
)
from ela.executive.notices import (
    HAPPENED,
    Told,
    put_off,
    still_waits,
    told_of,
    wishes_of,
    word_for,
)
from ela.executive.remote import branch_of, on_github, sending_asked
from ela.executive.reports import Report, SentThere, reports_of
from ela.executive.sending import WhereItGoes, words_of
from ela.executive.standing import (
    ProjectStanding,
    StageNow,
    StageState,
    State,
    Unreadable,
    Waiting,
    Yes,
    choices_of,
    cost_of,
    model_of,
    needed_of,
    on_the_phone,
    passed_last,
    said_of,
    stages_of,
    whole_to_approve,
    windows_of,
)
from ela.memory import Standing
from ela.ports import (
    PROJECT_UNREADABLE,
    Starts,
    Unanswered,
)
from ela.tasks.graph import GraphState

__all__ = [
    "ActionOut",
    "AnswerIn",
    "AnswererOut",
    "AnswererRole",
    "ApprovalOut",
    "AuditEventOut",
    "CancelIn",
    "CaptureStoreOut",
    "ChainOut",
    "ChangeIn",
    "CheckOut",
    "ContextOut",
    "DeliveredOut",
    "DeviceOut",
    "DiagnosticsOut",
    "EndOut",
    "ExecutionResultOut",
    "FileDiffOut",
    "FinishedOut",
    "FolderOut",
    "ForgottenOut",
    "HealthOut",
    "LinkOut",
    "MemoryAbsentIn",
    "MemoryAbsentOut",
    "MemoryCorrectIn",
    "MemoryFolderOut",
    "MemoryForgetIn",
    "MemoryForgottenOut",
    "MemoryItemOut",
    "MemoryOneOut",
    "MemoryOut",
    "MemoryPlaceOut",
    "MemorySearchIn",
    "MemoryShownOut",
    "MemoryTopicOut",
    "MemoryTopicPage",
    "MemoryWhereOut",
    "ModelIn",
    "ModelPage",
    "PassageOut",
    "PerceptionOut",
    "PerceptionSummaryOut",
    "PlanIn",
    "PlanModelOut",
    "PlanPage",
    "ProjectDetail",
    "ProjectIn",
    "ProjectOut",
    "ReadFirst",
    "RenewedOut",
    "RunOut",
    "SitesOut",
    "StageOut",
    "StepIn",
    "StepOut",
    "TaskCreate",
    "TaskDetail",
    "TaskOut",
    "TraitOut",
    "WorkOrderOut",
    "WorkRenewIn",
    "WorkResultIn",
    "YesIn",
    "YesOut",
]


def _plain(entity: BaseModel, field: str) -> JsonMapping:
    """A frozen JSON field as plain JSON containers again.

    The domain stores free-form JSON deeply immutable — mappings become ``MappingProxyType``,
    arrays become tuples — and a tuple is not a JSON value: handing one straight to a response
    model would be refused by the very type that describes it. The domain's own serializer is
    what turns it back, so the API does not keep a second opinion about what JSON is.
    """
    return cast(JsonMapping, entity.model_dump()[field])


PLAN_EXTRA = ConfigDict(extra="ignore")
"""An unknown key in a plan is **ignored**, and that is a decision (M8.3, ADR 0025 §8).

JSON has no comments, and the example plans in ``docs/examples/`` are sent to this endpoint byte
for byte by a test, so the only way one of them can explain itself is a key that survives the
trip and means nothing. ``"_nota"`` is that key. Pydantic would ignore it anyway — this says so
on purpose, because behaviour that a file on disk relies on must not be a default somebody else
can change.
"""


NOT_TEXT: Final = "holds a lone surrogate, which is not text: no file, program or page takes it"
"""Why a plan is refused when a string in it cannot be encoded — said without the string (§57)."""


def _text_only(value: object) -> object:
    """Refuse a plan whose strings are not all text (review of M13.2).

    The parser FastAPI uses reads ``"\\ud800"`` as a string, and nothing after it can encode one:
    not the path a tool looks at, not the argument a process receives, not the page that shows
    the task. Accepted, a lone surrogate in an argument left the task ``RUNNING`` for ever — every
    ``run`` a 422 from the tool's first ``encode`` — and the task unreadable. Here is where the
    arguments are born, so here is where it stops: before anything is written.
    """
    if not is_text(value):
        raise ValueError(NOT_TEXT)
    return value


class TaskCreate(BaseModel):
    """What the user asked. The plan comes separately: written by hand (ADR 0023 §6), or by ELA's
    Planner when asked (M14.2, ADR 0058)."""

    text: Annotated[str, Field(min_length=1)]
    goal: str | None = None
    deadline: datetime | None = None
    max_privacy: PrivacyLevel = PrivacyLevel.LOCAL_ONLY
    """How far this task's content may travel (M12.2, D18; ADR 0038 §16).

    The default is the strictest level, so a caller that says nothing creates a task that stays on
    this machine. Only the user's own identity reaches this route (M12.1), which is what makes the
    field the user's policy and not a client's preference; and it is **immutable** afterwards, so
    there is no route that widens a task that already exists.
    """


class StepIn(BaseModel):
    """One step of a plan written by the caller — the route of a plan by hand, which stays beside
    the Planner's (§13; M14.2, ADR 0058).

    ``id`` is the caller's: ``dependencies`` name the other steps by id, and a step id minted here
    would leave the caller with no way to express the shape of its own plan.

    :data:`PLAN_EXTRA` applies here too: an unknown key is ignored, so a step can carry a note.
    """

    model_config = PLAN_EXTRA

    id: UUID
    goal: str
    required_capabilities: tuple[CapabilityId, ...] = ()
    arguments: JsonMapping = Field(default_factory=dict)
    preferred_device_traits: tuple[DeviceCapabilityName, ...] = ()
    dependencies: tuple[UUID, ...] = ()
    risk: RiskLevel
    expected_result: str
    success_conditions: tuple[str, ...] = ()
    requires_authorization: bool = False

    _text = field_validator("goal", "arguments", "expected_result", "success_conditions")(
        _text_only
    )

    def to_domain(self, created_at: datetime) -> TaskStep:
        return TaskStep(
            id=StepId(self.id),
            created_at=created_at,
            goal=self.goal,
            required_capabilities=self.required_capabilities,
            arguments=self.arguments,
            preferred_device_traits=self.preferred_device_traits,
            dependencies=tuple(StepId(one) for one in self.dependencies),
            risk=self.risk,
            expected_result=self.expected_result,
            success_conditions=self.success_conditions,
            requires_authorization=self.requires_authorization,
        )


class PlanIn(BaseModel):
    """A plan for a task that has none. That it is a DAG is checked where every plan is."""

    model_config = PLAN_EXTRA

    goal: str
    steps: Annotated[tuple[StepIn, ...], Field(min_length=1)]

    _text = field_validator("goal")(_text_only)

    def to_domain(self, task_id: UUID, plan_id: UUID, created_at: datetime) -> TaskPlan:
        return TaskPlan(
            id=PlanId(plan_id),
            created_at=created_at,
            task_id=task_id,  # type: ignore[arg-type]  # TaskId is a NewType over UUID
            goal=self.goal,
            steps=tuple(step.to_domain(created_at) for step in self.steps),
            # The route writes who wrote it, never the payload (M14.2, ADR 0058).
            author=PlanAuthor(by=PlanAuthorKind.HAND),
        )


class AnswerIn(BaseModel):
    """Which request is being answered. *Who* answers is never the body.

    It is the identity the API resolved for the call (ADR 0023 §8, ADR 0037 §15).
    """

    approval_id: UUID


class QuestionAnswerIn(BaseModel):
    """The answer to a question of a session: one of its choices, or the user's own words. *Who*
    answers is never the body (M14.7, ADR 0083 §9). ``gesture`` is what the user did, where a page
    has a place for the yes and one for the words: a yes has no words with it, and words have some
    (ADR 0084 §5)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    answer: Annotated[str, Field(min_length=1, max_length=ANSWER_CHARS)] | None = None
    gesture: AnswerGesture | None = None

    @model_validator(mode="after")
    def _a_yes_has_no_words(self) -> Self:
        if (self.answer is None) is not (self.gesture is AnswerGesture.YES):
            raise ValueError("a yes is sent without words, and any other answer with them")
        return self


class QuestionOut(BaseModel):
    """A question about a project (M14.7, ADR 0083 §9). ``text`` and ``choices`` are the session's
    words, or carry some: content from outside, to be shown inert. ``by_ela`` is whether ELA asks,
    and no session; ``has_a_yes`` whether the first choice is a yes, and not one of two ways on."""

    id: UUID
    created_at: datetime
    project_id: UUID
    by_ela: bool
    has_a_yes: bool
    cause: QuestionCause
    text: str
    choices: tuple[str, ...]
    answer: str | None
    answered_at: datetime | None

    @classmethod
    def of(cls, question: Question) -> QuestionOut:
        return cls(
            id=question.id,
            created_at=question.created_at,
            project_id=question.project_id,
            by_ela=question.session_id == ELA_ASKS,
            has_a_yes=has_a_yes(question),
            cause=question.cause,
            text=question.text,
            choices=question.choices,
            answer=question.answer,
            answered_at=question.answered_at,
        )


class AnsweredOut(QuestionOut):
    """A question with its answer, and what ELA took it for (M14.7, ADR 0084 §5): ``what`` is
    ELA's sentence, and ``taken`` is ``yes`` only where the work goes on by it."""

    taken: As
    what: str

    @classmethod
    def after(cls, question: Question, as_what: Taken) -> AnsweredOut:
        of_it = QuestionOut.of(question).model_dump()
        return cls(**of_it, taken=as_what.how, what=as_what.what)


class UnreadableOut(BaseModel):
    """A project this ELA cannot read, and what is wrong (M14.7, ADR 0084 §7)."""

    project_id: UUID
    why: str


class QuestionsOut(BaseModel):
    """The questions that wait for the user, and the projects of which nobody can say whether they
    ask something."""

    questions: tuple[QuestionOut, ...]
    unreadable: tuple[UnreadableOut, ...]
    hours: dict[UUID, datetime]
    """By project, when ELA looks again at whether to ring for what it asks."""

    @classmethod
    def of(cls, found: Waiting) -> QuestionsOut:
        return cls(
            questions=tuple(QuestionOut.of(one) for one in found.questions),
            unreadable=tuple(
                UnreadableOut(project_id=one.project.id, why=one.why) for one in found.unreadable
            ),
            hours={project: hour for project, hour in found.hours.items()},
        )


class ProjectIn(BaseModel):
    """A new project: what the user wants, in their words, and the folder it begins from, if there
    is one, by its whole path (M14.7, ADR 0084 §7)."""

    model_config = ConfigDict(extra="forbid")

    phrase: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = Field(
        max_length=PHRASE_CHARS
    )
    folder: str | None = Field(default=None, min_length=1, max_length=SOURCE_CHARS)


class ModelIn(BaseModel):
    """The user's choice of the model, with ``seen``, the mark of the folder the page showed."""

    model_config = ConfigDict(extra="forbid")

    model: str = Field(min_length=1, max_length=200)
    seen: str | None = Field(default=None, min_length=1, max_length=200)


class YesIn(BaseModel):
    """**The user's yes**, to the two files whose fingerprint the page showed and to no others."""

    model_config = ConfigDict(extra="forbid")

    fingerprint: str = Field(min_length=1, max_length=200)


class RepositoryIn(BaseModel):
    """To which repository of GitHub the work goes, as ``owner/name``; ``None`` for no one. It is
    never an address: the host is always the same."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    repository: Annotated[str, Field(pattern=REPOSITORY_PATTERN)] | None


class WholeIn(BaseModel):
    """**The user's yes to the whole diff**, up to the commit the page showed and to no other."""

    model_config = ConfigDict(extra="forbid")

    commit: str = Field(min_length=1, max_length=64)


class ChangeIn(BaseModel):
    """What to change of the goal or of the roadmap, in the user's words."""

    model_config = ConfigDict(extra="forbid")

    words: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = Field(
        max_length=PHRASE_CHARS
    )


class PhoneIn(BaseModel):
    """Whether the user's phone sees the project."""

    model_config = ConfigDict(extra="forbid", strict=True)

    open: bool


class WishIn(BaseModel):
    """What the user wants of the bell, in their words: ELA reads them whole, or asks."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    words: Annotated[str, Field(min_length=1, max_length=LINE_CHARS)]


class UnwishIn(BaseModel):
    """What the user does not want any more: the wish, by its id."""

    model_config = ConfigDict(extra="forbid")

    wish: UUID


class NoticeWordIn(BaseModel):
    """What the user says of a notice; ``None`` takes back what they had said."""

    model_config = ConfigDict(extra="forbid")

    notice: UUID
    word: NoticeWord | None


class GoingOut(BaseModel):
    """What goes now: whose trade the leg is, of which stage, and whether it is a ``session`` or ELA
    alone, who takes the pictures of work that passed, or writes the two files down."""

    trade: LegTrade
    stage: int | None
    session: bool

    @classmethod
    def of(cls, standing: ProjectStanding) -> GoingOut | None:
        leg = standing.going
        if leg is None:
            return None
        return cls(trade=leg.trade, stage=leg.stage, session=leg.session)


class YesOut(BaseModel):
    """The yes of the user's to what would go to GitHub, while the Mac holds the work: when they
    ``given`` it, ``until`` when it lasts, and whether that is ``over`` — then ELA asks again, as
    soon as the Mac can go on (decision 215)."""

    given: datetime
    until: datetime
    over: bool

    @classmethod
    def of(cls, yes: Yes | None) -> YesOut | None:
        return None if yes is None else cls(given=yes.given, until=yes.until, over=yes.over)


class ProjectOut(BaseModel):
    """Where a project stands (T6). ``what`` is ELA's sentence; ``phrase`` is the user's, and
    ``why`` may hold words of Claude Code or of the project: content, to be shown inert.
    ``reason`` is the code of what happened, if something did, and ``going`` the leg that runs, for
    who says it in other words than ``what``. ``yes`` is the one the user gave already and the work
    waits with. ``phone`` is whether the user's phone sees it, and ``task`` the task it was born in,
    whose children are its legs."""

    id: UUID
    created_at: datetime
    phrase: str
    folder: str | None
    model: str | None
    state: State
    what: str
    reason: str | None
    why: str
    until: datetime | None
    needs: Needed | None
    yes: YesOut | None
    going: GoingOut | None
    phone: bool
    task: UUID
    stages: int
    done: int

    @classmethod
    def of(cls, standing: ProjectStanding | Unreadable) -> ProjectOut:
        if isinstance(standing, Unreadable):
            return cls._unread(standing)
        said, stages = said_of(standing), stages_of(standing)
        return cls(
            id=standing.project.id,
            created_at=standing.project.created_at,
            phrase=standing.project.phrase,
            folder=standing.project.source,
            model=model_of(standing.events),
            state=said.state,
            what=said.what,
            reason=said.reason,
            why=said.why,
            until=said.until,
            needs=said.needs,
            yes=YesOut.of(said.yes),
            going=GoingOut.of(standing) if said.state is State.WORKING else None,
            phone=on_the_phone(standing.events),
            task=standing.project.task_id,
            stages=len(stages),
            done=sum(one.state is StageState.DONE for one in stages),
        )

    @classmethod
    def _unread(cls, lost: Unreadable) -> ProjectOut:
        """One that cannot be read is stopped, and what is known of it is only how it was born. If
        the user closed it to their phone nobody can say, so their phone does not see it."""
        return cls(
            id=lost.project.id,
            created_at=lost.project.created_at,
            phrase=lost.project.phrase,
            folder=lost.project.source,
            model=None,
            state=State.STOPPED,
            what="ELA cannot read it, and touches nothing of it",
            reason=PROJECT_UNREADABLE,
            why=lost.why,
            until=None,
            needs=None,
            yes=None,
            going=None,
            phone=False,
            task=lost.project.task_id,
            stages=0,
            done=0,
        )


class CheckOut(BaseModel):
    """The last check of a stage. ``absent`` names each check there was none of, never as one that
    passed; ``touched`` the files of stages done before that this one changed, read from git."""

    commit: str
    passed: bool
    why: str
    judged: str
    tests: tuple[TestsRan, ...]
    absent: tuple[str, ...]
    touched: tuple[str, ...]
    shown: tuple[str, ...]


class PictureOut(BaseModel):
    """A picture of a page of the project: where the page is, in the session's words, how wide it
    was, and the sha256 it is asked for by."""

    at: str
    size: PictureSize
    digest: str


class PicturedOut(BaseModel):
    """The pictures ELA took of ``commit``, the one the last check passed; and ``missing``, each it
    could not take and why. Neither says that the stage is good. ``serves`` is the line of a
    session's that ELA started to take them, which is in no commit."""

    commit: str
    pictures: tuple[PictureOut, ...]
    missing: tuple[str, ...]
    serves: str | None


class StageOut(BaseModel):
    """A stage of the roadmap, in the session's words, and where it stands."""

    number: int
    title: str
    does: str
    criterion: str
    tests: str | None
    pages: tuple[str, ...]
    after: tuple[int, ...]
    state: StageState
    checked: CheckOut | None
    pictured: PicturedOut | None

    @classmethod
    def of(cls, now: StageNow) -> StageOut:
        checked, pictured = now.checked, now.pictured
        return cls(
            number=now.number,
            state=now.state,
            checked=None if checked is None else CheckOut(**_named(CheckOut, checked)),
            pictured=None
            if pictured is None
            else PicturedOut.model_validate(pictured, from_attributes=True),
            **_named(StageOut, now.stage),
        )


def _named(model: type[BaseModel], entity: BaseModel) -> dict[str, Any]:
    """The fields of ``entity`` that ``model`` names, and no other: one added to the domain
    tomorrow does not go out because nobody noticed."""
    fields = type(entity).model_fields
    return {one: getattr(entity, one) for one in model.model_fields if one in fields}


class NoticeOut(BaseModel):
    """What ELA did about something there was to tell (ADR 0084 §10): ``happened`` is ELA's
    sentence, ``why`` the sentence of the session that judged it — content, to be shown inert —,
    ``unjudged`` the code of why nobody did. ``until`` is the hour of one that was put off, and
    ``pending`` whether it still waits for it; ``said`` what the user said of it, and ``may_say``
    what they can."""

    id: UUID
    at: datetime
    what: NoticeWhat
    happened: str
    since: datetime
    stage: int | None
    outcome: NoticeOutcome
    reason: NoticeReason
    until: datetime | None
    pending: bool
    why: str
    unjudged: str | None
    said: NoticeWord | None
    may_say: NoticeWord

    @classmethod
    def of(cls, told: Told, pending: frozenset[ProjectEventId]) -> NoticeOut:
        fact = told.fact
        return cls(
            id=told.event.id,
            at=told.event.at,
            what=fact.what,
            happened=HAPPENED[fact.what],
            since=fact.card.since,
            stage=fact.card.stage,
            outcome=fact.outcome,
            reason=fact.reason,
            until=fact.until,
            pending=told.event.id in pending,
            why=fact.why,
            unjudged=fact.unjudged,
            said=told.word,
            may_say=word_for(fact.outcome),
        )


class WishOut(BaseModel):
    """What the user asked of the bell and still holds: their words, and what ELA understood."""

    id: UUID
    at: datetime
    words: str
    rings: NoticeVoice | None
    stage: int | None
    quiet_from: datetime | None
    quiet_until: datetime | None

    @classmethod
    def of(cls, event: ProjectEvent, fact: NoticeWished) -> WishOut:
        return cls(id=event.id, at=event.at, words=fact.words, **fact.wish.model_dump())


class SentOut(BaseModel):
    """What went to GitHub of the work of a session (ADR 0085 §5): numbers, names of ELA's own
    branch and of the user's repository, and closed lists. ``before`` is the number of the pull
    request the one that was ``opened`` took the place of, and ``theirs`` is that somebody else
    opened it; ``says`` is only of ``commit``, and what is not a yes is never told as one.
    ``absent`` names what said nothing there, beside a yes too: names of the project's, to be shown
    inert."""

    repository: str | None
    commit: str | None
    private: bool | None
    yours: int
    pull_request: int | None
    opened: bool
    before: int | None
    pull_open: bool
    ready: bool
    theirs: bool
    says: RemoteSays | None
    why: str
    absent: tuple[str, ...]
    refused: LegTrade | None

    @classmethod
    def of(cls, sent: SentThere) -> SentOut:
        pushed, pull, checked = sent.pushed, sent.pull, sent.checked
        there = pushed or pull
        return cls(
            repository=None if there is None else there.repository,
            commit=None if pushed is None else pushed.commit,
            private=None if pushed is None else pushed.private,
            yours=0 if pushed is None else pushed.yours,
            pull_request=None if pull is None else pull.pull_request,
            opened=sent.opened is not None,
            before=None if sent.opened is None else sent.opened.before,
            pull_open=pull is not None and pull.open,
            ready=pull is not None and pull.ready and pull.by_ela,
            theirs=pull is not None and not pull.by_ela,
            says=None if checked is None else checked.says,
            why="" if checked is None else checked.why,
            absent=() if checked is None else checked.absent,
            refused=sent.refused,
        )


class ReportOut(BaseModel):
    """A session that is over (T2). Everything is ELA's, read from what happened, but ``says``,
    ``choices`` and the titles in ``done`` and ``left``: those are a session's words, content to be
    shown inert. ``reason`` is the code of why it did not go as it must, and ``checked`` what the
    check said of its work, ``None`` while there is none; ``cost`` what the project cost more with
    it, the ones who checked it included; ``worked`` and ``slept`` are seconds; ``there`` is what
    went to GitHub, ``None`` when nothing was for it. ``yes`` is, of the last alone, the one of the
    user's its work waits with now: the same the project says."""

    trade: LegTrade
    stage: int | None
    began: datetime
    ended: datetime
    reason: str | None
    proposed: bool
    finished: bool
    commit: str | None
    checked: bool | None
    done: tuple[str, ...]
    left: tuple[str, ...]
    asked: bool
    to_choose: tuple[UUID, ...]
    answered: int
    choices: tuple[SessionChoice, ...]
    windows: tuple[PlanWindow, ...]
    cost: Decimal | None
    worked: float
    slept: float
    says: str
    quiet: tuple[NoticeOut, ...]
    there: SentOut | None
    yes: YesOut | None

    @classmethod
    def of(cls, report: Report, pending: frozenset[ProjectEventId]) -> ReportOut:
        given = {one: getattr(report, one) for one in cls.model_fields}
        checked = None if report.checked is None else report.checked.passed
        waits = tuple(one.id for one in report.to_choose)
        quiet = tuple(NoticeOut.of(one, pending) for one in report.quiet)
        there = None if report.there is None else SentOut.of(report.there)
        told = {"checked": checked, "to_choose": waits, "quiet": quiet, "there": there}
        return cls(**{**given, **told, "yes": YesOut.of(report.yes)})


class GitHubOut(BaseModel):
    """Where the work of a project goes on GitHub, and what became of it there (ADR 0085). Every
    sentence of it is ELA's, but the names in ``failed`` and ``absent``: those are the project's,
    content to be shown inert.

    ``off`` is that nothing goes there any more, because the user said no. ``ready`` is that the
    title of the pull request does not say that the work goes on, ``approved`` that the user's yes
    is to the very commit that is there, and ``theirs`` that somebody else opened it: ELA writes
    nothing on that one. ``private`` is how the
    repository was when the work was ``pushed``, and ``key_until`` when the key is over. ``says`` is
    what its checks said of that commit: only one of them is a yes. ``asks`` is the task whose
    question waits for the user, only while they can answer it, and ``approve`` the commit whose
    whole diff waits for their yes: ``approve_title`` and ``approve_text`` are what ELA would write
    on the pull request with that yes, word for word but for the hour."""

    repository: str
    branch: str
    off: bool
    private: bool | None
    pushed: str | None
    pull_request: int | None
    pull_address: str | None
    pull_open: bool
    ready: bool
    approved: bool
    theirs: bool
    says: RemoteSays | None
    why: str
    failed: tuple[str, ...]
    absent: tuple[str, ...]
    key_until: datetime | None
    asks: UUID | None
    approve: str | None
    approve_title: str | None
    approve_text: str | None

    @classmethod
    def of(cls, standing: ProjectStanding) -> GitHubOut | None:
        on = on_github(standing.events, {one.id: one for one in standing.questions})
        if on is None:
            return None
        pushed, pull, checked = on.pushed, on.pull, on.checked
        asks = needed_of(standing) is Needed.SENDING
        asked = sending_asked(standing.events) if asks else None
        number = pull.pull_request if pull else pushed.pull_request if pushed else None
        approve = whole_to_approve(standing)
        words = (None, None) if approve is None else words_of(standing.events, approve)
        return cls(
            repository=on.repository,
            branch=branch_of(standing.project.id),
            off=on.off,
            private=None if pushed is None else pushed.private,
            pushed=None if pushed is None else pushed.commit,
            pull_request=number,
            pull_address=None if number is None else f"{GITHUB}/{on.repository}/pull/{number}",
            pull_open=on.pull_is_open,
            ready=on.pull_is_open and on.over,
            approved=pushed is not None and on.approved == pushed.commit,
            theirs=on.theirs,
            says=None if checked is None else checked.says,
            why="" if checked is None else checked.why,
            failed=() if checked is None else checked.failed,
            absent=() if checked is None else checked.absent,
            key_until=None if pushed is None else pushed.key_until,
            asks=None if asked is None else asked.task_id,
            approve=approve,
            approve_title=words[0],
            approve_text=words[1],
        )


class ProjectDetail(ProjectOut):
    """A project, whole: its goal and its roadmap as they were proposed last, what the sessions
    chose by themselves, where the windows of the user's plan were, what the sessions cost as Claude
    Code declares it — nobody charges it —, what waits for an answer, and a report for each session
    that is over, the last first.
    ``hour`` is when ELA looks again at whether to ring for what it waits for, where it did not yet;
    ``notices`` what it did about each thing there was to tell, the last first, and ``wishes`` what
    the user asked of the bell.
    ``take`` is the command that takes the last work that passed its check out of ELA, into a new
    folder: outside ELA nothing holds that code, but what went to ``github``, if the user named a
    repository there."""

    goal: str | None
    roadmap: tuple[StageOut, ...]
    choices: tuple[SessionChoice, ...]
    windows: tuple[PlanWindow, ...]
    cost: Decimal | None
    questions: tuple[QuestionOut, ...]
    hour: datetime | None
    notices: tuple[NoticeOut, ...]
    wishes: tuple[WishOut, ...]
    reports: tuple[ReportOut, ...]
    take: str | None
    github: GitHubOut | None

    @classmethod
    def whole(
        cls, standing: ProjectStanding, taking: Callable[[ProjectId, str], str], now: datetime
    ) -> ProjectDetail:
        later, pending = put_off(standing), still_waits(standing)
        passed = passed_last(standing.events)
        proposed = plan_of(standing.events)
        waits = waiting(standing.events, standing.questions)
        return cls(
            **ProjectOut.of(standing).model_dump(),
            goal=None if proposed is None else proposed.plan.goal,
            roadmap=tuple(StageOut.of(one) for one in stages_of(standing)),
            choices=choices_of(standing.events),
            windows=windows_of(standing.events),
            cost=cost_of(standing.events),
            questions=tuple(QuestionOut.of(one) for one in waits),
            hour=None if later is None else later.until,
            notices=tuple(NoticeOut.of(one, pending) for one in reversed(told_of(standing.events))),
            wishes=tuple(WishOut.of(*one) for one in wishes_of(standing.events, now)),
            reports=tuple(ReportOut.of(one, pending) for one in reports_of(standing)),
            take=None if passed is None else taking(standing.project.id, passed),
            github=GitHubOut.of(standing),
        )


class PassageOut(BaseModel):
    """A few sentences of ELA's under a title."""

    title: str
    lines: tuple[str, ...]


class LinkOut(BaseModel):
    """An address of the provider's, and what one reads there."""

    name: str
    url: str


class ReadFirst(BaseModel):
    """What the user reads before a yes, on both pages: where what the session reads goes."""

    where_it_goes: tuple[PassageOut, ...]
    links: tuple[LinkOut, ...]


class WorkflowOut(BaseModel):
    """A workflow of the project, whether GitHub starts it when ELA's branch arrives and at its pull
    request, and the names of the secrets it is given — ``*`` for all of them. Its names are the
    project's: content, to be shown inert."""

    path: str
    push: Starts
    pull_request: Starts
    secrets: tuple[str, ...]


class RepositoryPage(BaseModel):
    """What the user reads when they say to which repository the work goes (ADR 0085 §1). The host
    is always GitHub. ``proposed`` is what the folder calls its origin, and no more; ``named``
    the one they said last. The rest is of ``repository``, as GitHub says it now, or ``reason`` and
    ``why`` say why the work cannot go there. ``workflows`` is nothing before there is work to read
    them in; ``begin`` is the command that puts the commit the work began from there, when it is not
    there yet: the user runs it, with their own key, and ``yours`` commits of theirs leave with it,
    from ``first`` to ``last``."""

    branch: str
    proposed: str | None
    named: str | None
    repository: str | None
    private: bool | None
    into: str | None
    key_until: datetime | None
    workflows: tuple[WorkflowOut, ...] | None
    begin: str | None
    yours: int
    first: str | None
    last: str | None
    reason: str | None
    why: str

    @classmethod
    def of(cls, seen: WhereItGoes, begin: str | None) -> RepositoryPage:
        there, starts = seen.repository, seen.workflows
        return cls(
            branch=seen.branch,
            proposed=seen.proposed,
            named=seen.named,
            repository=None if there is None else there.name,
            private=None if there is None else there.private,
            into=None if there is None else there.default_branch,
            key_until=None if there is None else there.key_until,
            workflows=None
            if starts is None
            else tuple(WorkflowOut.model_validate(one, from_attributes=True) for one in starts),
            begin=begin,
            yours=seen.yours,
            first=seen.first,
            last=seen.last,
            reason=seen.reason,
            why=seen.why,
        )


class PlanModelOut(BaseModel):
    """A model of the user's plan, in the words of Claude Code; ``first`` is the one it would take
    by itself, and what ELA proposes."""

    id: str
    name: str
    says: str
    first: bool


class FolderOut(BaseModel):
    """The folder the project begins from: its last commit — what is not in one is not copied —, and
    the files in it that speak to Claude Code."""

    path: str
    commit: str
    speaks: tuple[str, ...]


class ModelPage(ReadFirst):
    """The page where the user chooses the model. ``seen`` goes back with the choice, and
    ``phrase`` is the user's own sentence, which leaves with it: content, to be shown inert."""

    phrase: str
    models: tuple[PlanModelOut, ...]
    folder: FolderOut | None
    seen: str | None


class SitesOut(BaseModel):
    """Who downloads packages for the project, and from which sites and no others."""

    manager: str
    sites: tuple[str, ...]


class PlanPage(ReadFirst):
    """The page of the yes. ``fingerprint`` is of ``files``, byte by byte, and goes back with the
    yes; ``stages`` is how many ELA will check, and ``notes`` are its own words about the
    roadmap."""

    fingerprint: str
    stages: int
    model: str | None
    files: dict[str, str]
    packages: tuple[SitesOut, ...]
    notes: tuple[str, ...]


class FileDiffOut(BaseModel):
    """What changed in one file. ``text`` obeys no attribute of the project's; ``left_out`` counts
    the lines of it that are not here."""

    path: str
    added: int
    removed: int
    text: str
    left_out: int
    binary: bool


class ForgottenOut(BaseModel):
    """How many records of Claude Code were deleted."""

    records: int


class CancelIn(BaseModel):
    """Why the user stopped the task (§65). It reaches the audit trail as the reason."""

    reason: str = ""


AnswererRole = Literal["LOCAL", "CONSOLE", "COMPANION"]
"""Who answered a question, as the route resolves it (M13.1e, ADR 0059): ``LOCAL`` for the Core's
token, ``CONSOLE`` and ``COMPANION`` for a row of the device registry with that role."""


class AnswererOut(BaseModel):
    """Who said no (M13.1e, ADR 0059; decision D, and decision 2 of the review).

    ``identity`` is what the approval recorded, ``responded_by`` — the audit stays as it is.
    ``name`` and ``role`` are what the route found for it at the read: for the Core's token — the
    command line, the scripts of the hand tests, whoever holds it — a fixed name, ``the command line
    on the Core``, because that is where a person answers from, and ``LOCAL``; for a row of the
    registry its name, which the user typed at enrolment and which may be personal, and its role,
    revoked rows included; for an id the registry does not know, or a value that is not an id — an
    end written before M12.1 —, neither. The name is not unique: the id stays beside it.
    """

    identity: str
    name: str | None = None
    role: AnswererRole | None = None


class EndOut(BaseModel):
    """Why a task ended, for every end but ``COMPLETED`` (M13.1e, ADR 0059).

    ``reason`` is the summary of the transition that ended the task — the reason ``run`` gives
    (M13.1c, ADR 0055), from the same reading. ``operation`` is the operation that ended it, who
    ended it; ``reason_code`` the code its payload carries, when it carries one — a failure's, the
    orphan's, the cap's ``spending.*`` —, named so on the wire because architecture rule 46 keeps
    the bare word for the code a node enrols with. ``answered_by`` is who said no, for a no and for
    a task denied by its planning. Under the ceiling of a page only words of ELA are shown — the
    operation, the code, the role —, never words somebody wrote: the message, the words of a stop,
    the name of a device.
    """

    reason: str
    operation: str | None = None
    reason_code: str | None = None
    answered_by: AnswererOut | None = None


class TaskOut(BaseModel):
    id: UUID
    created_at: datetime
    goal: str
    state: TaskState
    intent_id: UUID | None
    plan_id: UUID | None
    parent_id: UUID | None
    deadline: datetime | None
    max_privacy: PrivacyLevel
    """What the user declared about where this task may run (ADR 0038 §16): shown, because a policy
    that decides where content goes and cannot be read back is a policy nobody can check."""
    finished_at: datetime | None = None
    """When the task reached its final state (M17.2b, ADR 0049), ``None`` while it is alive: the
    order ``GET /tasks/finished`` declares, readable in what it answers."""
    end: EndOut | None = None
    """Why the task ended: ``denied``, ``failed``, ``cancelled`` and ``expired`` always carry their
    why — the words of the transition that ended the task, the same ``run`` gives —, and a no says
    who answered (M13.1e, ADR 0059). ``None`` for a task that has not ended, and for ``COMPLETED``.
    """

    @classmethod
    def of(cls, task: Task, end: EndOut | None) -> TaskOut:
        """``end`` has no default: every route that answers with a task says why it ended, and a
        constructor that forgot it would be a route that stopped saying it (M13.1e)."""
        return cls(
            id=task.id,
            created_at=task.created_at,
            goal=task.goal,
            state=task.state,
            intent_id=task.intent_id,
            plan_id=task.plan_id,
            parent_id=task.parent_id,
            deadline=task.deadline,
            max_privacy=task.max_privacy,
            finished_at=task.finished_at,
            end=end,
        )


class FinishedTaskOut(TaskOut):
    """A task that reached a final state, and — for one that was stopped — what the step in
    progress had done (M6.3c, ADR 0054 §8): what the homes show beside the state."""

    halt: Halt | None = None


class FinishedOut(BaseModel):
    """The last tasks to reach a final state, the last first, and how many finished in all.

    ``total`` is what lets a list that cuts say so — «gli ultimi 8 di 23» — without loading the
    twenty-three (ADR 0025 §2), and what a home adds to its live tasks to count them all.
    """

    tasks: tuple[FinishedTaskOut, ...]
    total: int


class StepOut(BaseModel):
    """A step and where it stands.

    ``arguments`` are here: they are the user's own content coming back to the user, on loopback,
    behind the user's token — and a task whose steps show no arguments does not say what it does.
    The audit log is another matter, and architecture rule 23 keeps them out of it (ADR 0023 §6).
    """

    id: UUID
    goal: str
    state: StepState
    required_capabilities: tuple[CapabilityId, ...]
    arguments: JsonMapping
    preferred_device_traits: tuple[DeviceCapabilityName, ...]
    dependencies: tuple[UUID, ...]
    risk: RiskLevel
    expected_result: str
    success_conditions: tuple[str, ...]
    requires_authorization: bool
    within: tuple[str, ...] | None = None
    """The step's narrowing of its capability's scope (M14.3, ADR 0060): the sites of the guided
    session, on the plan of one of its gestures; ``None`` for every other step. Read here, written
    only by the room of the sessions — the route of a plan written by hand does not carry it."""
    policy: UUID | None = None
    """The policy of §59 that covered the step (M13.12, ADR 0062; decision 9): read from the
    ``authorization_id`` of its result when that grant has no ``approval_id`` — never composed.
    ``None`` for a step a yes covered, one nothing covered, and one whose grant is gone."""

    @classmethod
    def of(cls, step: TaskStep, state: StepState, policy: UUID | None = None) -> StepOut:
        return cls(
            id=step.id,
            goal=step.goal,
            state=state,
            required_capabilities=step.required_capabilities,
            arguments=_plain(step, "arguments"),
            preferred_device_traits=step.preferred_device_traits,
            dependencies=tuple(step.dependencies),
            risk=step.risk,
            expected_result=step.expected_result,
            success_conditions=step.success_conditions,
            requires_authorization=step.requires_authorization,
            within=step.within,
            policy=policy,
        )


class PlanAuthorOut(BaseModel):
    """Who wrote the plan (M14.2, ADR 0058): ``HAND``, ``PLANNER``, ``MODEL`` or ``SESSION``, for
    the model the result the plan came from and the model that wrote it, and for a guided session
    (M14.3, ADR 0060) the step of the session and its model."""

    by: PlanAuthorKind
    result_id: UUID | None = None
    session: UUID | None = None
    model: str | None = None

    @classmethod
    def of(cls, author: PlanAuthor) -> PlanAuthorOut:
        return cls(
            by=author.by, result_id=author.result_id, session=author.session, model=author.model
        )


class TaskDetail(TaskOut):
    """A task with its plan, in topological order. Empty steps means: no plan yet."""

    steps: tuple[StepOut, ...] = ()
    halt: Halt | None = None
    """For a stopped task, what the step in progress had done when it was stopped (M6.3c, ADR 0054
    §7); ``None`` otherwise, and for a stop that found no step in progress."""
    plan_author: PlanAuthorOut | None = None
    """Who wrote the plan (M14.2, ADR 0058); ``None`` with no plan. A plan the model wrote is
    started by the user after seeing it (decision I): this, the steps and their arguments are what
    is seen."""
    planning_task_id: UUID | None = None
    """The planning task of this task, when ELA was asked for its plan (M14.2)."""
    no_plan: str | None = None
    """The model's reason for writing no plan, read from the planning task's result — the private
    store, never the audit (ADR 0021 §7)."""
    page: TaskPageOut | None = None
    """The page the task keeps between two of its steps, or uses (M13.11, S4); ``None``: none."""

    @classmethod
    def of_graph(
        cls,
        task: Task,
        graph: GraphState | None,
        halt: Halt | None = None,
        *,
        end: EndOut | None,
        author: PlanAuthor | None = None,
        planning_task_id: UUID | None = None,
        no_plan: str | None = None,
        policies: Mapping[UUID, UUID] | None = None,
        page: TaskPageOut | None = None,
    ) -> TaskDetail:
        detail = cls(
            **TaskOut.of(task, end).model_dump(),
            halt=halt,
            plan_author=None if author is None else PlanAuthorOut.of(author),
            planning_task_id=planning_task_id,
            no_plan=no_plan,
            page=page,
        )
        if graph is None:
            return detail
        covered = {} if policies is None else policies
        steps = tuple(
            StepOut.of(graph.graph.step(step_id), graph.states[step_id], covered.get(step_id))
            for step_id in graph.graph.order
        )
        return detail.model_copy(update={"steps": steps})


class RunOut(BaseModel):
    """What one call of ``run`` did: where the task is now, the steps it handled, and why it stopped
    when the outcome alone does not say.

    A step is handled when the executor gave its answer about it in this call: it ran; it was closed
    from what a node delivered or a crash left; it failed — before the act, after it, or without
    knowing whether the act happened —; the Guardian denied it; or ELA stopped on it to ask for
    consent. A step handed to a node is not handled: the node will answer, and ``reason`` names it.
    A step waiting for a node is not handled: the executor did not see it in this call. After
    ``waiting_approval``, ``denied`` and ``failed`` the last step listed is the one the call stopped
    on. The list is empty when the call handled no step, which does not say who closed the task
    (M6.3b, ADR 0051).

    ``denied``, ``failed``, ``cancelled`` and ``expired`` always carry their why in ``reason``: the
    words of the transition that ended the task — the Guardian's reason, the user's no, the error as
    ``code: message``, the words of the stop, the expiry —, the same at the run that ended it and at
    every run after (M13.1c, ADR 0055)."""

    task: TaskOut
    outcome: str
    steps: tuple[UUID, ...]
    reason: str | None = None
    """Why the run stopped where it did, when the outcome alone does not say.

    ``waiting_device`` used to arrive as a bare word while the audit already held the sentence —
    which nodes were considered, why each was refused, and for a missing tool its name — and that
    sentence travels with the answer now (M6.1b dec. F). ``assigned`` carries the assignment's own:
    the node, the work and the deadline it is due by (M12.2, ADR 0038 §10), which is what a person
    deciding whether to wait has to read.

    ``denied``, ``failed``, ``cancelled`` and ``expired`` always carry one: the summary of the audit
    event of the transition that ended the task (M13.1c, ADR 0055; the form of ADR 0054 §7) — for a
    failure written since M13.1c with the error's ``code: message`` —, the same for the run that
    ended the task and for every run after it, which finds it at the door. The name of the
    operation says who ended it: ``deny_by_decision`` the Guardian, ``deny_by_approval`` the user,
    ``recover`` the start-up.

    ``null`` for every other outcome: those explain themselves.
    """
    halt: Halt | None = None
    """For ``cancelled``, what the step in progress had done when the task was stopped — not acted,
    acted and verified, acted, unknown, still finishing (M6.3c, ADR 0054 §7); ``null`` otherwise."""


class Asked(BaseModel):
    """The facts of a question, as the executor wrote them beside it (M12.5 dec. F; ``ASKED``).

    Read from ``Approval.metadata`` and **never recomposed**: the risk is the catalogue's at the
    moment of asking, the ceiling is the task's, the terms are the ones a "yes" will mint. Every
    field has a default because a question asked before M12.5 has no bag, and a page shows what
    it has rather than refusing to open.

    ``extra="ignore"``: whoever writes the bag may keep something of their own there, and a key
    this shape does not know is not a reason to fail a page. That what the executor writes is held
    inside these fields, and these inside ``ApprovalOut``, is a test of its own since M13.2
    (``tests/api/test_terminal_surfaces.py``); until then this pointed at a test that never read
    them.
    """

    model_config = ConfigDict(extra="ignore")

    description: str = ""
    """What the capability does, in the catalogue's words."""
    risk: RiskLevel | None = None
    """The risk of the catalogue — the one the Guardian used, not the one a plan declares."""
    max_privacy: PrivacyLevel | None = None
    """How far this task's content may travel: a level, never a node (ADR 0038 §16)."""
    goal: str = ""
    """The goal of the step that asked."""
    stated: tuple[str, ...] = ()
    """The declared arguments, as pairs — the same ones the phrase already carries."""
    grant_uses: int | None = None
    grant_seconds: int | None = None
    """The terms of the grant a "yes" mints: how many uses, and for how long."""
    target: str = ""
    """The **resolved** path the call would touch, when it touches one (M13.1 dec. G).

    Not the argument the plan wrote: where it really lands, read from the machine with the
    classification the tool and the verifier share. Empty when the capability touches no file.
    **On a machine ELA has not looked at** (M13.3, :attr:`machine`) it is the path as the plan
    writes it, under that machine's root: nothing was resolved, and :attr:`unseen` says so."""
    does: str = ""
    """What saying yes would do to that file, **in the capability's own words** (dec. G).

    Not a phrase a surface owns: «overwrites a file that is already there» is true of a write and
    false of a read, and an advisory that says the wrong thing teaches the reader to stop reading
    it. The tool writes the sentence and it travels with the question; a surface renders it and
    never composes one. Empty when the question is not about a file."""
    label: str = ""
    """What the target is called, **in the tool's own word** (M13.2 dec. 12): ``file`` for
    ``fs.*``, ``program`` for ``terminal.run``. No surface owns a word another capability could
    inherit false; empty for a question asked before M13.2, or about no target."""
    runs: str = ""
    """The file a program leads to, read from the machine when the question was composed."""
    arguments: tuple[str, ...] | None = None
    """The arguments of a command **as a list**, exactly as the process will receive them.
    ``None`` when the question is not about a command, which is not the same as no argument."""
    folder: str = ""
    """The folder a command starts from, resolved."""
    timeout_seconds: int | None = None
    """How long ELA waits for the command before it stops its group."""
    expect_exit: int | None = None
    """The code the plan expects the program to end with (M13.2 dec. 9)."""
    machine: str = ""
    """The machine the call is placed on, when ELA has not looked at its disk (M13.3, ADR 0048):
    the name the node chose — it may change and is not unique — and the start of the id the Core
    minted. Empty for a question about this machine, which is the question it always was.
    ***Since 2026-12-15*** (M13.11, 342): **a question «with your accounts» names the Core too**,
    :data:`~ela.ports.THE_CORE`: with two profiles, «your accounts» are a machine's. ***Since
    2026-12-23*** (353): whatever the capability — the tool says whether its browser is that one."""
    unseen: str = ""
    """What ELA did not do, in the executor's sentence (M13.3): it did not look at that disk, and
    the node refuses before acting if the disk says otherwise. Rendered as it stands, like
    :attr:`does`; empty for a question about this machine."""
    address: str = ""
    """The address a browser call opens, in full (M13.4, ADR 0052): the origin of the site and the
    path, as the tool composed them. Empty when the question is not about a page."""
    gestures: tuple[str, ...] | None = None
    """What an action does on the page, one line per gesture in the tool's words — each field with
    its value, then the click. ``None`` when the question is not about a page; empty for a read."""
    expect: str = ""
    """The text an action waits for on the page after the click (M13.4): what the verifier looks
    for. Empty for a read, and when the question is not about a page."""
    entry: str = ""
    """The entry of the vault a login would read, by its name (M13.9, ADR 0063 §9): what the yes
    covers. The user's content, like the goal. Empty when the question is not a login."""
    username: str = ""
    """The username of that entry, **masked** — the whole one never leaves the vault's adapter.
    Empty when the entry has none, and when the question is not a login."""
    site: str = ""
    """The site a file comes from, or is given to, when the question is about a file from the
    browser (M13.13, ADR 0066): then :attr:`target` is the file, resolved, and the site has this
    field of its own. Empty for every other question — for a page the site is the target."""
    visits: str = ""
    """What saying yes does on that site, in the capability's own sentence (M13.13) — beside
    :attr:`does`, which says what happens to the file. Rendered as it stands; empty when the
    question is not about a file from the browser."""
    size: int | None = None
    """The size in bytes of a file that would leave, read when the question was composed
    (M13.13): after the yes ELA reads the file again, and one of another size does not leave. Since
    M13.17 (ADR 0074) also of a file ``fs.read`` would read, as the disk said it at the question.
    ``None`` when the question is about no file of either kind."""
    digest: str = ""
    """The sha256 of that file, in hexadecimal, read with :attr:`size`: what the yes covers is
    this content. On the surfaces that answer and never in the audit. Empty when no file
    leaves."""
    worst_case: str = ""
    """The most the call can cost, in the executor's line — amount, model, tokens — when the call
    spends (M14.1, ADR 0057; decision H). Empty for a call that spends nothing."""
    left: str = ""
    """What the month had left under the cap **when the question was asked** (decision H): the
    gate reads the month again after the yes. Empty for a call that spends nothing."""
    phrase: str = ""
    """The sentence a guided session of the browser starts from (M14.3, ADR 0060; decision 4).
    Empty when the question is not about a session."""
    sites: tuple[str, ...] | None = None
    """The sites of a guided session: its scope, and the boundary of every gesture. ``None`` when
    the question is not about a session."""
    model: str = ""
    """The model the router chose for the session — the one that runs, or the step fails."""
    max_cost: str = ""
    """The most the session may spend, with its currency: what the yes reserves."""
    looks: int | None = None
    """How many gestures the session's model may ask for, a denied one included."""
    sends: str = ""
    """What leaves the machine, in the tool's sentence: the text of the pages goes to the model's
    provider (§57). Empty when the question is not about a session."""
    why: tuple[str, ...] | None = None
    """Why ELA asks. First, for any capability, that the yes this step was given has expired, and
    how long it lasted (M4.3b, ADR 0090 §2); then policy by policy, for a capability a policy of
    §59 can cover (M13.12, ADR 0062; decision 8): the first reason of the one predicate, or «no
    policy of yours for …». Short ids and numbers, never a site: above the ceiling of every surface.
    ``None`` when neither is there to say."""
    beyond: str | None = None
    """Why no policy of the user's is enough for this call, in the tool's sentence, or nothing if
    one would be (M14.7, ADR 0085 §2, §4). **It decides who may answer**: what a policy could cover
    is said from the phone too, and the rest at the Mac alone. ``None`` for every call that is not
    of a project on GitHub, and for one asked before ELA wrote it: that one is for the Mac."""


class ApprovalOut(BaseModel):
    """A request for the user's consent (§30). ``prompt`` is what the user is asked.

    Since M12.5 it also carries the **parts** of that question (dec. F): the phrase is one
    sentence, and a page has to show what it is made of. One route, two surfaces, nothing
    recomposed on either.
    """

    id: UUID
    created_at: datetime
    task_id: UUID
    step_id: UUID
    capability_id: CapabilityId
    targets: tuple[str, ...]
    prompt: str
    status: ApprovalStatus
    expires_at: datetime | None
    responded_at: datetime | None
    responded_by: str | None
    description: str
    risk: RiskLevel | None
    max_privacy: PrivacyLevel | None
    goal: str
    stated: tuple[str, ...]
    grant_uses: int | None
    grant_seconds: int | None
    target: str
    does: str
    label: str
    runs: str
    arguments: tuple[str, ...] | None
    folder: str
    timeout_seconds: int | None
    expect_exit: int | None
    machine: str
    unseen: str
    address: str
    gestures: tuple[str, ...] | None
    expect: str
    entry: str
    username: str
    site: str
    visits: str
    size: int | None
    digest: str
    worst_case: str
    left: str
    phrase: str
    sites: tuple[str, ...] | None
    model: str
    max_cost: str
    looks: int | None
    sends: str
    why: tuple[str, ...] | None
    beyond: str | None

    @classmethod
    def of(cls, approval: Approval) -> ApprovalOut:
        asked = Asked.model_validate(approval.metadata.get(ASKED) or {})
        return cls(
            id=approval.id,
            created_at=approval.created_at,
            task_id=approval.task_id,
            step_id=approval.step_id,
            capability_id=approval.capability_id,
            targets=approval.targets,
            prompt=approval.prompt,
            status=approval.status,
            expires_at=approval.expires_at,
            responded_at=approval.responded_at,
            responded_by=approval.responded_by,
            **asked.model_dump(),
        )


class PlanningOut(BaseModel):
    """Where the planning of a task stands (M14.2, ADR 0058): what ``POST /tasks/{id}/planning``
    answers, as far as the planning went.

    ``task`` is the task with its plan and who wrote it, once there is one; ``planning_task`` the
    task that asks for the call; ``approval`` its question while it waits for the yes. ``no_plan``
    is the model's own reason and ``problems`` the constraints a refused plan broke — words that
    come back to the user and never go to the audit.
    """

    task: TaskDetail
    planning_task: TaskOut | None
    outcome: str
    reason: str | None = None
    approval: ApprovalOut | None = None
    no_plan: str | None = None
    problems: tuple[str, ...] = ()


class OverrunOut(BaseModel):
    """The first call billed for more input than was counted (M14.1d, ADR 0091): when, on which
    model, by how many tokens. From there every call is weighed on the window of its model."""

    at: datetime
    model: str
    tokens: int


class SpendOut(BaseModel):
    """The month under the spending cap (M14.1, ADR 0057), as the gate reads it (decision I).

    ``cap`` and ``left`` are ``None`` without a cap — and then no call that spends goes out, which
    ``cap_setting`` lets a client say with the name of the line. The amounts are strings, written by
    the gate's own formatting: exact, never rounded. ``open`` counts the reservations nothing closed
    — in flight, or ended without an outcome, held until the month turns —, ``unknown`` the ones an
    outcome closed without a known cost: both are inside ``reserved``. ``overrun`` is ``None`` while
    no call has passed its counted limit.
    """

    month: str
    resets_at: datetime
    cap: str | None
    cap_setting: str
    currency: str
    spent: str
    reserved: str
    open: int
    unknown: int
    left: str | None
    overrun: OverrunOut | None


class AuditEventOut(BaseModel):
    """One entry of the append-only trail (§32), as it is stored.

    It carries no arguments and no output, and not because this schema leaves them out: an
    ``AuditEvent`` never holds them (§57, architecture rule 23).
    """

    id: UUID
    created_at: datetime
    event_type: AuditEventType
    actor: Actor
    summary: str
    task_id: UUID | None
    step_id: UUID | None
    capability_id: CapabilityId | None
    decision_id: UUID | None
    authorization_id: UUID | None
    device_id: DeviceId | None
    tool_name: str | None
    usage: ProviderUsage | None
    error: ErrorMetadata | None
    payload: JsonMapping

    @classmethod
    def of(cls, event: AuditEvent) -> AuditEventOut:
        return cls(
            id=event.id,
            created_at=event.created_at,
            event_type=event.event_type,
            actor=event.actor,
            summary=event.summary,
            task_id=event.task_id,
            step_id=event.step_id,
            capability_id=event.capability_id,
            decision_id=event.decision_id,
            authorization_id=event.authorization_id,
            device_id=event.device_id,
            tool_name=event.tool_name,
            usage=event.usage,
            error=event.error,
            payload=_plain(event, "payload"),
        )


class TraitOut(BaseModel):
    """A hardware or software trait of a node (§16), not a capability the Guardian rules on."""

    name: DeviceCapabilityName
    available: bool

    @classmethod
    def of(cls, trait: DeviceCapability) -> TraitOut:
        return cls(name=trait.name, available=trait.available)


class DeviceOut(BaseModel):
    """A node as the registry judges it right now (§16; ADR 0024 §5).

    ``available`` is the **derived** answer — whether the last heartbeat is still worth
    something — and never the stored column, which keeps saying what was true when someone wrote
    it (architecture rule 20). Which is why it arrives as an argument rather than being read off
    the entity.
    """

    id: DeviceId
    created_at: datetime
    name: str
    os: OperatingSystem
    role: DeviceRole
    """What this identity is (M12.5 dec. A): beside ``available``, which for a ``COMPANION`` is
    always ``false`` — it answers pages, it does not send heartbeats (dec. B)."""
    available: bool
    status: DeviceStatus
    capabilities: tuple[TraitOut, ...]
    available_tools: tuple[str, ...]
    performance: PerformanceClass
    network: NetworkKind
    power_source: PowerSource
    privacy: PrivacyLevel
    current_workload: float | None
    last_seen_at: datetime | None
    revoked_at: datetime | None
    """When the user revoked the node, beside ``available``: two facts, two names (ADR 0037 §12)."""

    @classmethod
    def of(cls, device: Device, *, available: bool) -> DeviceOut:
        return cls(
            id=device.id,
            created_at=device.created_at,
            name=device.name,
            os=device.os,
            role=device.role,
            available=available,
            status=device.status,
            capabilities=tuple(TraitOut.of(trait) for trait in device.capabilities),
            available_tools=device.available_tools,
            performance=device.performance,
            network=device.network,
            power_source=device.power_source,
            privacy=device.privacy,
            current_workload=device.current_workload,
            last_seen_at=device.last_seen_at,
            revoked_at=device.revoked_at,
        )


NODE_BODY = ConfigDict(extra="forbid")
"""What a node sends is refused, not trimmed, if it carries a field it may not write (dec. D §3).

The DTOs of ``ela.api`` ignore unknown fields (the default of pydantic, and :data:`PLAN_EXTRA`);
a node that tries to write ``privacy``, ``network``, ``revision`` or ``revoked_at`` is broken or
hostile, and either way it must be seen: ``422``, and the row does not change (criterion 13).
"""


class EnrollmentIn(BaseModel):
    """What the user imposes on the identity a code will create: ``privacy`` and ``role``.

    The two halves nobody may declare about themselves (ADR 0037 §5; M12.5 dec. A). ``role``
    defaults to ``WORKER``, which is what this route created before roles existed and what every
    caller that does not know about them still means.
    """

    model_config = NODE_BODY

    privacy: PrivacyLevel
    role: DeviceRole = DeviceRole.WORKER

    @field_validator("privacy")
    @classmethod
    def _a_remote_level(cls, value: PrivacyLevel) -> PrivacyLevel:
        """``LOCAL_ONLY`` is refused here, in the server, and not only in the CLI (D18)."""
        if value is PrivacyLevel.LOCAL_ONLY:
            raise ValueError(
                "LOCAL_ONLY is this machine's level: a remote node at it would receive every "
                "task, including those whose sensitivity nobody declared (D18)"
            )
        return value


class EnrollmentCodeOut(BaseModel):
    """A code, handed out once, with what it will impose and until when (ADR 0037 §5).

    One of the two answers of ELA allowed to carry a secret, and only once: kept as its hash, it
    cannot be asked for again (architecture rule 46, ``ONCE_SECRET_SHAPES``).
    """

    code: str
    privacy: PrivacyLevel
    role: DeviceRole
    expires_at: datetime


class Declared(TypedDict):
    """The five fields of the declared half, by the names the registry takes (ADR 0037 §10)."""

    name: str
    os: OperatingSystem
    capabilities: tuple[DeviceCapability, ...]
    available_tools: tuple[str, ...]
    performance: PerformanceClass


class DeclarationIn(BaseModel):
    """The half a node declares about itself, and nothing else (ADR 0037 §10)."""

    model_config = NODE_BODY

    name: Annotated[str, Field(pattern=NODE_NAME_PATTERN)]
    """The only «where» of the question of a step placed on this node (M13.11, ADR 0075 §6):
    limited in its characters and in its length, and a name outside them is a ``422``."""
    os: OperatingSystem
    capabilities: tuple[DeviceCapability, ...] = ()
    available_tools: tuple[str, ...] = ()
    performance: PerformanceClass = PerformanceClass.UNKNOWN

    def declared(self) -> Declared:
        """The five fields as the registry takes them: ``DECLARED_FIELDS``, by keyword."""
        return {
            "name": self.name,
            "os": self.os,
            "capabilities": self.capabilities,
            "available_tools": self.available_tools,
            "performance": self.performance,
        }


class EnrolledOut(BaseModel):
    """The node a code gave birth to — its id, its secret, its revision — once (ADR 0037 §5).

    The only answer of ELA that contains a node's secret (architecture rule 46,
    ``ONCE_SECRET_SHAPES``): it goes from here into the node's keeping, and ELA keeps its hash.
    """

    device_id: DeviceId
    secret: str
    revision: int


class HeartbeatIn(BaseModel):
    """What a node reports of itself with a sign of life — observed, not guaranteed (§10)."""

    model_config = NODE_BODY

    status: DeviceStatus | None = None
    current_workload: Annotated[float | None, Field(ge=0.0, le=1.0)] = None
    power_source: PowerSource | None = None


class WorkOrderOut(BaseModel):
    """The call a node is given, and nothing else (ADR 0038 §11; D1, «e nient'altro»).

    Six keys. No success conditions and no verifier: what the node produced is verified **here**,
    by the Core, and an order that carried the conditions would read as an invitation to check its
    own work. No placement either — the node does not need to know it won.

    **«E nient'altro» is read with one line beside it since M13.3** (ADR 0048): for a capability
    the node verifies on its own machine — ``fs.read``, ``fs.write``, whose verifier reads the
    machine — the order carries a seventh key, ``success_conditions``, and the node sends back its
    verdict on exactly those. For every other capability the key is **absent**, not empty: the order
    of an echo is the six keys it always was.

    ``decision`` is the :class:`~ela.domain.PermissionDecision` the Core made, whole, because that
    is what a tool checks before acting (``check_decision``); ``arguments`` are the step's, read
    from the plan. Composed in one place, which imports no network client: architecture rule 51.

    **And one more since M14.1** (ADR 0057): the order of a call that spends carries
    ``worst_case``, the reservation the Core wrote under the month's cap, and the node does not
    spend beyond it. Absent, not ``null``, for every call that spends nothing.
    """

    assignment_id: UUID
    capability_id: CapabilityId
    tool_name: str
    decision: PermissionDecision
    arguments: JsonMapping
    expires_at: datetime
    success_conditions: tuple[str, ...] | None = None
    worst_case: WorstCase | None = None
    sites: tuple[str, ...] | None = None
    """**And one more since M13.11** (ADR 0075 §5; answer 273): the order of ``browser.read``
    carries ``sites``, the host names of ``ELA_BROWSER_SITES`` — never a path, never a query —, the
    boundary of that read; the node does not read the line, revalidates each name, derives the
    ``https`` origins itself, and refuses an order of a read that comes without. Absent for every
    other capability: the boundary of ``browser.act`` is the one site of its question, and
    ``browser.read_as_you`` is not mixed. **Content of** ``LOCAL_ONLY`` **that goes to an enrolled
    node**, one order of a read at a time (ADR 0062, ADR 0074 §10, revised openly)."""

    leaves: bool = False
    """**And two more since M13.11, S4** (ADR 0082): the step leaves its page to the step right
    after it, which continues — the node keeps it and says so in its envelope. Absent when false."""
    place: str | None = None
    """For a step that continues: **where its page is**, what the question showed (320) — the node
    verifies it at the take, and refuses an order that continues without it. Absent otherwise."""

    @model_serializer(mode="wrap")
    def _six_keys_unless_verified_there(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        """The seventh, eighth and ninth keys only when there is something in them: absent, not
        ``null``, otherwise."""
        dumped = cast(dict[str, object], handler(self))
        if self.success_conditions is None:
            dumped.pop("success_conditions", None)
        if self.worst_case is None:
            dumped.pop("worst_case", None)
        if self.sites is None:
            dumped.pop("sites", None)
        if not self.leaves:
            dumped.pop("leaves", None)
        if self.place is None:
            dumped.pop("place", None)
        return dumped


class VerdictIn(BaseModel):
    """What a node's verifier said (M13.3, ADR 0048): codes and names, never a message (§57)."""

    model_config = NODE_BODY

    conditions: tuple[str, ...]
    failed: tuple[tuple[str | None, str], ...] = ()
    """One pair per condition that did not hold: the condition, and what the verifier reported —
    a pair and not an object, the shape of :attr:`~ela.executive.Verdict.failed`."""
    exception: str | None = None


class UnansweredIn(BaseModel):
    """**Why a question of a node had no answer** (M13.11, 340; ADR 0080), as the node sends it: the
    shape here, the vocabulary in :func:`~ela.executive.check_envelope`, where every envelope is
    held to its form."""

    model_config = NODE_BODY

    why: str
    before: str
    waited_ms: int
    transport: str | None = None
    status: int | None = None


class WorkResultIn(BaseModel):
    """The envelope a node delivers (ADR 0038 §4): what its tool said, and the id of the work.

    ``extra="forbid"``, so a field the node may not write is a ``422`` and not something trimmed in
    silence: the Core knows the task, the step, the capability, the tool and the node already, and a
    node that sent them would be claiming to have decided something. A ``status`` no tool produces —
    ``STARTED``, which is the Core's own — is refused here too.
    """

    model_config = NODE_BODY

    assignment_id: UUID
    form: Delivery
    status: ExecutionStatus | None = None
    output: JsonMapping = {}
    error: ErrorMetadata | None = None
    usage: ProviderUsage | None = None
    duration_ms: Annotated[int, Field(ge=0)] | None = None
    exception: str | None = None
    node: JsonMapping = {}
    """The node's own instants, by its own clock: reported data, never an instant of the chain."""
    verdict: VerdictIn | None = None
    """For a capability the node verifies on its own machine (M13.3): what its verifier said."""
    held: Annotated[str, Field(min_length=1, max_length=2048)] | None = None
    """**The page the node held at the end of the step** (M13.11, S4): its place, host and path."""
    unanswered: UnansweredIn | None = None
    """**Why the question had no answer, before what, how long** (M13.11, 340; ADR 0080)."""

    @field_validator("status")
    @classmethod
    def _only_what_a_tool_reports(cls, value: ExecutionStatus | None) -> ExecutionStatus | None:
        if value is not None and value not in REPORTABLE:
            raise ValueError(
                f"a node reports {', '.join(sorted(s.value for s in REPORTABLE))}: "
                f"{value.value} is not an outcome of a tool"
            )
        return value

    def envelope(self) -> Envelope:
        """The envelope the executor takes; coherence between form and fields is checked there."""
        envelope = Envelope(
            form=self.form,
            status=self.status,
            output=self.output,
            error=self.error,
            usage=self.usage,
            duration_ms=self.duration_ms,
            exception=self.exception,
            node=self.node,
            verdict=None
            if self.verdict is None
            else Verdict(
                conditions=self.verdict.conditions,
                failed=self.verdict.failed,
                exception=self.verdict.exception,
            ),
            held=self.held,
            unanswered=None
            if self.unanswered is None
            else Unanswered(
                why=self.unanswered.why,
                before=self.unanswered.before,
                waited_ms=self.unanswered.waited_ms,
                transport=self.unanswered.transport,
                status=self.unanswered.status,
            ),
        )
        check_envelope(envelope)
        return envelope


class WorkRenewIn(BaseModel):
    """A node asking for more time on the work it holds (ADR 0038 §13) — **or a question**
    (M13.11, the stop; ADR 0080): right before the point of a tool, whether to pass it."""

    model_config = NODE_BODY

    assignment_id: UUID
    question: bool = False
    """**Who asks** (305): a question writes nothing while more than half of the TTL is left; the
    cycle's renewal — and a node with the code of before, which sends no such key — writes as
    always."""


class DeliveredOut(BaseModel):
    """What the Core did with an envelope: where the work stands, and where the step does."""

    assignment_id: UUID
    state: str
    step: str
    held: bool = False
    """**Whether the room holds the page this delivery left on the node** (M13.11, S4; ADR 0082):
    false, and the node closes it. A node with the code of before reads none of these keys."""
    seconds: int | None = None
    """With ``held``: the time the answer names, the TTL of an assignment — the node renews the
    tenure at half of it, as the work in hand (292)."""
    ends_in: int | None = None
    """With ``held``: **the end the room names, as a duration from now**, in seconds — never an
    instant of the Core's wall clock: the node does not compare two wall clocks (292)."""

    @model_serializer(mode="wrap")
    def _three_keys_unless_held(self, handler: SerializerFunctionWrapHandler) -> dict[str, object]:
        """The three keys of a tenure only when the room holds the page: absent otherwise — the
        answer of every delivery that held nothing is the one it was, and an absent ``held`` is,
        for the node, a page to close."""
        dumped = cast(dict[str, object], handler(self))
        if not self.held:
            for key in ("held", "seconds", "ends_in"):
                dumped.pop(key, None)
        return dumped


class TenureOut(BaseModel):
    """**The answer to the renewal of a delivered assignment** (M13.11, S4; ADR 0082): a reading of
    the room — ``held`` and, while it is, ``seconds`` and ``ends_in`` as in :class:`DeliveredOut`. A
    ``200`` either way: a no is not a refusal written in the audit. It has no ``stopped``, and the
    question of a tool reads it as no answer."""

    assignment_id: UUID
    held: bool
    seconds: int | None = None
    ends_in: int | None = None


class RenewedOut(BaseModel):
    """The new deadline of work in hand. At its cap the answer is ``409``, not a later date — with
    ``stopped`` inside its ``error`` (ADR 0080)."""

    assignment_id: UUID
    expires_at: datetime
    stopped: bool
    """**Whether the task has ended, read from the audit** (M13.11, the stop; 257, ADR 0080): a node
    asking before the point of its tool does not pass it when this is true. A node with the code of
    before reads ``expires_at`` alone, and is not told anything it does not read."""


class ChainOut(BaseModel):
    """A verified audit chain in the two numbers worth keeping outside the log (ADR 0007).

    Anchor them somewhere the log cannot reach and a truncated tail becomes detectable too: the
    chain alone cannot prove that its own end is still there.
    """

    length: int
    head_hash: str

    @classmethod
    def of(cls, summary: ChainSummary) -> ChainOut:
        return cls(length=summary.length, head_hash=summary.head_hash)


class HealthOut(BaseModel):
    """Alive, and the database answered: ``/health`` reads through the port to say so."""

    status: str
    database: str
    now: datetime


class ExecutionResultOut(BaseModel):
    """What a tool produced (§63; M8.3, ADR 0025 §4).

    ``output`` is the user's own content coming back to the user, on loopback, behind the user's
    token — the answer of a model, the note that was written — and it is the reason this schema
    exists: until M8.3 it left the machine nowhere, so a plan could complete and show nothing.
    Architecture rule 29 keeps it to one module of ``ela.api``, which is the route that serves
    this schema; the audit trail still never carries it (§57, rule 23).
    """

    id: ExecutionId
    created_at: datetime
    capability_id: CapabilityId
    status: ExecutionStatus
    task_id: UUID | None
    step_id: UUID | None
    tool_name: str | None
    device_id: DeviceId | None
    decision_id: UUID | None
    authorization_id: UUID | None
    output: JsonMapping
    error: ErrorMetadata | None
    usage: ProviderUsage | None
    duration_ms: int | None

    @classmethod
    def of(cls, result: ExecutionResult) -> ExecutionResultOut:
        return cls(
            id=result.id,
            created_at=result.created_at,
            capability_id=result.capability_id,
            status=result.status,
            task_id=result.task_id,
            step_id=result.step_id,
            tool_name=result.tool_name,
            device_id=result.device_id,
            decision_id=result.decision_id,
            authorization_id=result.authorization_id,
            output=_plain(result, "output"),
            error=result.error,
            usage=result.usage,
            duration_ms=result.duration_ms,
        )


class CaptureStoreOut(BaseModel):
    """What content ELA is holding right now, and under which limits (M10.2, ADR 0029 §15).

    In ``/diagnostics`` because §57 makes "what are you keeping of mine, at this moment" a
    question the user must be able to ask, and a store of screenshots that only the filesystem
    knows about is exactly what must not exist. It is ELA's own state and not the world, which is
    why it is here and not on ``/perception`` — the line of ADR 0028 §8.

    ``retained`` and ``bytes`` are a listing of at most ``max_count`` entries, so ``/diagnostics``
    keeps its promise of not observing the world: it reads what ELA holds, the way it already
    counts providers and tasks.
    """

    retained: int
    bytes: int
    ttl_seconds: float
    max_count: int
    max_bytes: int


class PerceptionSummaryOut(BaseModel):
    """The composition-shaped half of perception: what ELA *can* see on this machine (§10, §57).

    In ``/diagnostics`` and not only in ``/perception`` because a missing permission is not the
    world, it is the wiring: "Screen Recording denied" belongs next to ``providers`` and
    ``tools`` — it says what ELA is able to do here. The state of the microphone is the world,
    and lives on the other route.

    ``observed_at`` travels with it because these permissions are as old as the last look, and a
    reader who is not told the age of an answer will read it as current.
    """

    enabled: bool
    watching: bool
    """Whether the continuous loop is on. Off by default: ELA answers when asked, and does not
    observe on its own until somebody turns it on (ADR 0028 §7)."""
    observed_at: datetime
    permissions: dict[SystemPermission, PermissionState]
    captures: CaptureStoreOut


class VoiceOut(BaseModel):
    """Whether ELA has a voice on this machine, and which one (§9; M11.1).

    In ``/diagnostics`` and nowhere else, for the line ADR 0028 §8 drew: this route says *what
    ELA is connected to*, not *what ELA is doing*. Whether ELA can speak here is composition — it
    sits next to ``providers`` and ``tools``. There is no route that says whether ELA **is**
    speaking, and there is not meant to be one in M11.1: a sentence lasts as long as a sentence,
    and a status that is true for thirty seconds is a status nobody can act on.

    ``max_characters`` is here because it is the only thing a caller can get wrong before the
    Guardian ever sees the step, and a limit nobody can read is a limit somebody discovers.
    """

    enabled: bool
    """The user's switch, ``ELA_VOICE_ENABLED``. Separate from ``available`` because "you turned
    it off" and "this machine has no voice" are different facts (M10.3's lesson, ADR 0030 §8)."""
    available: bool
    """Whether this operating system has a speech helper ELA knows about."""
    voice: str
    """Which voice ELA speaks with locally. **Not the voice §9 asks for** — see M11.1 dec. D."""
    max_characters: int
    timeout_seconds: float
    online: VoiceOnlineOut
    """The voice of §9 and what it costs to have it (M11.3, ADR 0034 §11)."""


class VoiceOnlineOut(BaseModel):
    """The online voice: whether it is there, which one it is, and what the provider keeps.

    ``text_retained_by_provider`` is here because the user chose this knowingly and **the choice
    has to stay visible** (ADR 0034 §11). Not a warning before every sentence — one that repeats
    is one people learn to skip — but a fact stated where somebody looks at which voice ELA is
    using, which is here and in ``ela voice``.
    """

    configured: bool
    """Whether there is both a key and a voice. Which of the two is missing is a question the
    tool answers with two different codes; here what matters is whether ELA can use it at all."""
    available: bool
    """Whether this machine can play audio (``afplay``). Separate from ``configured`` for the
    reason every pair in this file is separate: they are two facts and one of them is yours."""
    voice_id: str | None
    model: str
    text_retained_by_provider: bool
    """**What ELA says with this voice is kept by the provider**, and can be read back in the
    account's own history. Measured, not quoted (ADR 0034 §1.2)."""
    timeout_seconds: float


class VoiceCandidateOut(BaseModel):
    """One voice offered for listening (ADR 0034 §9)."""

    voice_id: str
    name: str
    chosen: bool


class HeardOut(BaseModel):
    """One thing that was played during an audition, and what it cost.

    ``phrase`` is echoed back because it is a **constant of the repository** — §9's own words —
    and showing what was said is the point of an audition. It is not an argument: there is no
    field anywhere in this route for a caller to put words in (ADR 0034 §9).
    """

    voice_id: str
    model: str
    phrase: str
    spoken_seconds: float | None = None
    synthesis_seconds: float | None = None
    credits: int | None = None
    history_item_id: str | None = None
    error: str | None = None


class AuditionOut(BaseModel):
    """What an audition played, in order, and what the whole of it cost."""

    heard: tuple[HeardOut, ...]
    credits: int | None
    """The sum of what the provider charged, or ``None`` when it charged nothing it stated."""


class AuditionIn(BaseModel):
    """Which voice to hear, and whether to hear it on both models. **No field for text.**

    The absence is the design (ADR 0034 §9): an audition that accepted a sentence would be a way
    to say anything out loud, and send it to a provider, with no capability anywhere in sight.
    Architecture rule 43 says the same thing about the code; this says it about the wire.
    """

    voice_id: str = Field(min_length=1)
    both_models: bool = False


class PreviewIn(BaseModel):
    """Which voice's own sample to play. Nothing is synthesised and nothing is sent."""

    voice_id: str = Field(min_length=1)


class OpenFolderOut(BaseModel):
    """One entry of ``ELA_FS_SCOPE`` as written, and the folder it is on this disk (M13.17)."""

    entry: str
    folder: str


class ElaSPlaceOut(BaseModel):
    """A place ELA uses to exist that lies under the root, with its name (M13.17, ADR 0074)."""

    what: str
    place: str


class FilesOut(BaseModel):
    """What ``fs.read`` and ``fs.write`` may touch, as the start-up resolved it (M13.17, ADR 0074;
    decision 7): the state of ELA, never a new look at the disk. Behind the Core's token, as
    ``GET /policies`` is."""

    root: str
    folders: tuple[OpenFolderOut, ...]
    commands_from: str
    """The first folder: where a command of the terminal starts (answer 41)."""
    inside: tuple[ElaSPlaceOut, ...]
    """ELA's places under the root: no read and no write of ``fs.*`` or of a file of the browser
    reaches them — a program of the terminal does (ADR 0047 §6)."""
    overlaps: tuple[str, ...]
    waiting: int
    """How many abandoned waits on the disk are standing now (answer 40): they end when the disk
    answers, and past four nothing new is asked of it."""


class BellOut(BaseModel):
    """Whether ELA can ring the user's phone, and through whom (M12.5 dec. E; ADR 0043 §8).

    Two facts and not one, for the reason ADR 0030 §8 gives: a topic nobody configured and an ELA
    that never bound an address a phone can open are different things with different answers, and
    a single ``false`` would send somebody looking in the wrong place.
    """

    configured: bool
    """A topic is set: without it ELA is silent, and that is a configuration, not a failure."""
    ready: bool
    """And an address a phone can open was bound — the tailnet's, not loopback (ADR 0037 §2)."""
    provider: str
    """Who would ring. Never the topic, which is the credential on this provider."""


class ListeningOut(BaseModel):
    """What ELA can hear with, right now (M11.2, ADR 0036).

    The line of ADR 0028 §8: it says *what ELA is connected to*, never *what ELA is doing*. There
    is no field for "is the microphone open now" and there must not be — a recording lasts
    seconds, and a status that is true for three of them is a status nobody can act on. That the
    microphone was opened is in the audit, where a decision belongs.
    """

    enabled: bool
    """The user's switch, ``ELA_LISTEN_ENABLED``. Separate from ``available`` because "you turned
    it off" and "this machine cannot listen" are different facts (ADR 0030 §8)."""
    available: bool
    """Whether there is a transcriber where ELA was told, **and it is the one it was told to
    expect**: an empty or wrong digest answers ``false``, because what decides what ELA believes
    was said is not a name resolved at runtime (ADR 0029 §3)."""
    language: str
    max_seconds: int
    """The ceiling on one recording, and the only thing a caller can get wrong before the Guardian
    ever sees the step — a limit nobody can read is a limit somebody discovers."""
    timeout_seconds: float


class VoiceStatusOut(BaseModel):
    """What ``ela voice`` shows: the two voices, and the ones worth listening to."""

    voice: VoiceOut
    candidates: tuple[VoiceCandidateOut, ...]
    """The user's catalogue in its order, and the configured voice first when it is not in it."""
    empty_catalogue_setting: str | None
    """The setting that fills the catalogue, ``ELA_ELEVENLABS_CANDIDATES``, when the catalogue
    lists no voice; ``None`` otherwise (M9.6, decision K). A field and not the length of
    ``candidates``, which carries the configured voice even when the catalogue is empty."""
    phrases: tuple[str, ...]
    """What an audition would say — the two sentences of §9, from the repository."""


class ContextOut(BaseModel):
    """The answer to §44 at one instant — and what this ELA cannot answer (M10.4, ADR 0032).

    The sections are the domain's own values and are **not** transcribed into a second set of
    models here, which is a deliberate exception to this module's rule and not an oversight. The
    rule exists so that a field added to the domain cannot leave the machine because nobody
    noticed; this model has exactly one reader and the domain shape *is* the wire shape, so a
    transcription would be the translation table this file's docstring warns about — two places
    to keep in step. The guarantee is kept by ``tests/api/test_context.py``, which asserts the
    exact key set of every section: a field added to the domain fails that test until somebody
    decides it may leave. Derived, rather than copied.

    ``questions`` carries **all seven** questions of §44, including the ones with no source at
    all: each says what answers it here and what is missing by name. A question that vanished
    when ELA could not answer it would be a question nobody notices ELA is not answering.
    """

    at: datetime
    """The one instant every age in this response is relative to."""
    activity: ContextActivity
    device: ContextDevice | None
    work: ContextWork
    deadlines: ContextDeadlines
    recent: ContextRecent
    questions: tuple[ContextQuestionStatus, ...]


class PerceptionOut(BaseModel):
    """What ELA believes about this machine, and what changed when it last looked (§10, §11).

    Every sensor arrives as a :class:`~ela.domain.SensorStatus` — state **and** cause — because
    the two are one fact: ``OFF`` alone would tell a reader something ELA does not know
    (ADR 0028 §3). ``idle_seconds`` is a number and stays one: turning it into "present" or
    "away" is a threshold, and a threshold belongs to whoever decides, not to whoever observes.

    ``changes`` is the last look only. There is no history here on purpose — the perception is
    not the memory, and structured memory is §21, with rules this route does not have.

    The application fields (M10.3) are **state and not content**: which applications are running
    and which is in front, by bundle identifier, and how many windows there are. No window title
    appears here or anywhere else in ELA — a title costs the same permission a screenshot costs
    and carries a URL or a document name, so it goes through the Guardian if it ever goes
    anywhere (architecture rule 36).
    """

    enabled: bool
    watching: bool
    observed_at: datetime
    microphone: SensorStatus
    camera: SensorStatus
    permissions: dict[SystemPermission, PermissionState]
    display_count: int | None
    display_asleep: bool | None
    screen_locked: bool | None
    on_console: bool | None
    idle_seconds: float | None
    running_bundle_ids: tuple[str, ...] | None
    frontmost_bundle_id: str | None
    window_count: int | None
    changes: tuple[PerceptionChange, ...]


class DiagnosticsOut(BaseModel):
    """How ELA is composed right now — never a secret, never the user's content (ADR 0023 §6)."""

    version: str
    database: str
    workspace: str
    providers: dict[str, str]
    task_types: tuple[str, ...]
    default_profile: str
    no_projects: str | None
    """Why no session can work on a project here, with its code, or ``None``: this machine has no
    fence to put one in, or no Claude Code to start in it (M14.7, ADR 0083 §2)."""
    capabilities: tuple[CapabilityId, ...]
    tools: tuple[str, ...]
    devices: dict[str, str]
    undeclared_tools: tuple[str, ...]
    """Tools this process has that the ``local`` row does not list — empty almost always.

    After M6.1b the row cannot be behind, *almost*: it can if the write failed (a read-only
    database) or if two ELAs with different code share one database. So the comparison has
    somebody behind it and is worth making (ADR 0026 §7) — and when it is not empty it says
    exactly which capability the orchestrator will refuse to place (ADR 0035 §6).
    """
    tasks: dict[str, int]
    pending_approvals: int
    recovered: dict[str, int]
    addresses: tuple[str, ...]
    """Where this process listens: loopback, and the tailnet when it is declared and up
    (ADR 0037 §2). Empty when nothing was bound — the in-process transport of a test."""
    refused: dict[str, int]
    """Anonymous refusals since this process started, by reason (ADR 0037 §13).

    Counted and not written: anyone on the tailnet could otherwise write into the chain of §32 at
    will. In the memory of the process, reset at every start — a fact to see, not to engrave.
    """
    bell: BellOut
    """Whether ELA can reach the user on their phone, and through whom (M12.5 dec. E)."""
    files: FilesOut
    """What the scope of the files opens (M13.17, ADR 0074; decision 7)."""
    scopes: dict[str, tuple[str, ...]]
    """The scope every capability declares, derived from the catalogue (answer 37): the one place
    where the scope a denial no longer prints is read."""
    node_reads_within: tuple[str, ...]
    """**The boundary of a read on a node is the Core's** (M13.11, ADR 0075 §5; answer 273): the
    sites of ``ELA_BROWSER_SITES``, which the order of every ``browser.read`` sent to a node
    carries — said once, here, because the node itself does not read the line."""
    perception: PerceptionSummaryOut
    voice: VoiceOut
    listening: ListeningOut


# --------------------------------------------------------------------------------------
# The policies of §59 (M13.12, ADR 0062)
# --------------------------------------------------------------------------------------


class VaultOut(BaseModel):
    """What the vault is now, asked of its program at every request (M13.9, ADR 0063; 16e).

    ``state`` is one of ``undeclared``, ``no_program``, ``changed``, ``gone``, ``is_a_script``,
    ``unauthenticated``, ``locked``, ``unlocked`` — or ``timeout`` and ``failed`` for a program
    that did not say. ``forgets_at`` is when ELA forgets the key it holds, ``None`` when it holds
    none. ``program`` is the declared path. ``opens_with`` is **the whole line to paste** in a
    terminal, for a locked vault and for no other (decision 32) — the declared program piped into
    ELA's own command, each by its absolute path; ``None`` for a locked vault too, when ELA
    cannot name its own command (decision 98) —; ``message`` what there is to do,
    empty for a vault that is open. **Nothing of the vault**: the account's address, which its
    program prints with the state, never leaves the adapter.
    """

    state: str
    forgets_at: datetime | None
    program: str | None
    opens_with: str | None
    message: str


class VaultKeyIn(BaseModel):
    """The session key of the vault, as ``bw unlock --raw`` prints it — and nothing else: no
    field here could carry the master password, which never enters ELA (16a)."""

    model_config = ConfigDict(extra="forbid")

    key: SecretStr = Field(min_length=1, max_length=4096)


class VaultOpenedOut(BaseModel):
    """The key opens and is kept: until when. The key itself is not said back."""

    forgets_at: datetime


class VaultLockedOut(BaseModel):
    """The vault's program was asked to lock, and did; ELA holds no key."""

    locked: bool


# --------------------------------------------------------------------------------------
# The memory (M15.4)
# --------------------------------------------------------------------------------------


class MemoryWhereOut(BaseModel):
    """A topic: its id, its name as its file says it, and the file."""

    id: str
    name: str
    file: str


class MemoryTopicOut(MemoryWhereOut):
    """A topic in the list, and how many memories are in it."""

    total: int


class MemoryShownOut(BaseModel):
    """A place in a file ELA does not use, and why: the file and the line, never the words."""

    file: str
    line: int
    why: str
    id: str | None
    """The memory it is, where saying it again puts it back in use: ``correct`` takes it."""


class MemoryAbsentOut(BaseModel):
    """A memory whose block is not in the files any more. ``asks`` where it may be a mistake, and
    ELA waits to be told; else ``forgets_at`` is when it is forgotten. ``phrase`` is ``None`` for
    one ELA has not the words of any more; ``named`` are the files whose name has a word of it."""

    id: str
    phrase: str | None
    asks: bool
    forgets_at: datetime | None
    named: tuple[str, ...]


class MemoryPlaceOut(BaseModel):
    """A memory whose block is in a file ELA does not read."""

    id: str
    file: str


class MemoryOut(BaseModel):
    """The memory from above (M15.4 §11). ``why`` says why it is not open, where it is not; and,
    where it is and ELA only reads — ``writes`` is ``False`` —, why it does not write."""

    standing: Standing
    why: str | None
    one_place: str
    writes: bool = False
    topics: tuple[MemoryTopicOut, ...] = ()
    total: int = 0
    fresh: int = 0
    """How many were born in the last seven days."""
    by_file: int = 0
    """How many were born or changed in a file."""
    strange: tuple[MemoryShownOut, ...] = ()
    """What ELA did not understand."""
    stopped: tuple[MemoryShownOut, ...] = ()
    """What has the form of a secret, and is not used."""
    absent: tuple[MemoryAbsentOut, ...] = ()
    elsewhere: tuple[MemoryPlaceOut, ...] = ()
    waiting: int = 0
    """How many things the user said ELA has still to learn from (ADR 0088 §1)."""
    lost: int = 0
    """How many taught it nothing since it started, because something went wrong."""
    thrown: int = 0
    """How many a «dimentica» threw away since then: each may have said the same thing."""
    kept_out: int = 0
    """How many memories it would have learned, and had the form of a secret."""


class MemoryItemOut(BaseModel):
    """One memory, with what §21 of the spec asks to know of it — in the words of its file."""

    id: str
    phrase: str
    source: str
    quote: str | None
    """The words of the person it comes from, where the file has them."""
    sure: str
    day: date
    lasts: str
    delicate: bool
    by_file: bool
    archived: bool
    topic: MemoryWhereOut


class MemoryFoundOut(BaseModel):
    """What has the words: the first of what is in use, then the first of what is in the archive,
    and how many more there are of each."""

    items: tuple[MemoryItemOut, ...]
    more: int
    more_archived: int


class MemoryOneOut(MemoryItemOut):
    """One memory by itself: ``seen`` is what a gesture on it gives back, ``others`` are those with
    its words, ``named`` the files whose name has one of them — the person gave it, and it stays —,
    and ``writes`` whether ELA can correct it or forget it now."""

    seen: str
    others: MemoryFoundOut
    named: tuple[str, ...]
    writes: bool


class MemoryTopicPage(BaseModel):
    topic: MemoryTopicOut
    items: tuple[MemoryItemOut, ...]


class MemorySearchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    words: str = Field(max_length=PHRASE_CHARS)
    archive: bool = False


class MemoryForgetIn(BaseModel):
    """Whoever forgets names what they read: a memory that changed in between is shown again."""

    model_config = ConfigDict(extra="forbid")

    seen: str


class MemoryCorrectIn(MemoryForgetIn):
    """The phrase as the person says it now. ``seen`` is empty for a correction ELA had not the
    words of: there was no memory to read."""

    phrase: str = Field(max_length=PHRASE_CHARS)


class MemoryAbsentIn(BaseModel):
    """What to do of what is missing: ``ids`` is what was shown to who answers, and nothing else is
    touched."""

    model_config = ConfigDict(extra="forbid")

    do: Literal["forget", "put back"]
    ids: Annotated[tuple[str, ...], Field(min_length=1)]


class MemoryForgottenOut(BaseModel):
    """The files that still have it, and that ELA does not read: only the person can look there. And
    how many things they had said, that ELA was still to learn from, went with it."""

    left_in: tuple[str, ...]
    thrown: int = 0


class MemoryFolderOut(BaseModel):
    folder: str


class WaitingPageOut(BaseModel):
    """A page a task keeps between two of its steps (M13.10, ADR 0065 §3): **which task**, whether
    it is on the browser with the user's accounts or on the empty one, **until when** — ``None``
    while the task waits for nothing that ends, and then the page lasts until the task ends —, and
    **the command that ends it**: stopping the task. ***Since S4*** (M13.11, ADR 0082; point 13):
    **on which machine** — a node by its name and the start of its id, ``None`` for the Core."""

    task: TaskId
    profile: bool
    until: datetime | None
    stop: str
    machine: str | None = None


class TaskPageOut(BaseModel):
    """**Where the page of a task is, and until when** (M13.11, S4; ADR 0082; point 13; 293, 318):
    ``machine`` — a node by its name and the start of its id, ``None`` for the Core —; ``until``,
    the end the room names, ``None`` while the task waits for nothing that ends; and ``in_use``
    once the machine took the step that continues: then the page is not held, it is in use by a
    step that runs, and nothing names its end."""

    machine: str | None
    until: datetime | None
    in_use: bool = False


class BrowserOut(BaseModel):
    """What the profile of ELA's browser is now, looked at through its port at every request
    (M13.9, ADR 0063 §8; decision 35).

    ``state`` is ``free``; or who holds the folder — ``step``, ``task``, ``window``, ``process``
    —; or why
    no browser can start on it, in the tools' own code without its prefix:
    ``unsupported_system``, ``profile_undeclared``, ``profile_unsafe``, ``not_installed``,
    ``failed``, ``stopped``. ``message`` is the sentence of that state, empty for a free profile.
    ``window`` is the user's switch. ``linked`` is whether the browser knows an account of its
    maker's, and ``saved`` how many passwords its own manager holds — **in every profile of the
    browser's that the folder holds**, which ``profiles`` counts: ELA prepares and uses one, and
    a second is one the user added from inside the window (decision 79). Read again each time,
    and ``None`` where the folder could not be read. ``sites`` are the declared ones, where the
    window may be opened. **Nothing of the folder**: not its path, not a file of it.

    ``login_window`` is beside the switch and not in its place (decision 143 of the review of
    2026-10-13): a login is started in a window whatever the switch says, and this is whether
    one can be had **now** — asked of the port at every request, ``None`` where it could not be
    asked.
    """

    state: str
    message: str
    window: bool
    login_window: bool | None
    linked: bool | None
    saved: int | None
    profiles: int | None
    sites: tuple[str, ...]
    waiting: tuple[WaitingPageOut, ...] = ()
    """The pages tasks keep between two of their steps, on either browser (M13.10, ADR 0065 §3;
    decision 26 of the review of its SPEC): which task, until when, and what ends it."""


class BrowserWindowIn(BaseModel):
    """The user's switch: with a window, or without."""

    model_config = ConfigDict(extra="forbid")

    shown: StrictBool


class BrowserWindowOut(BaseModel):
    """What the switch says now."""

    shown: bool


class BrowserOpenIn(BaseModel):
    """Where the window opens: a declared site, or nowhere — the browser's own first page."""

    model_config = ConfigDict(extra="forbid")

    site: str | None = Field(default=None, min_length=1, max_length=253)


class BrowserOpenedOut(BaseModel):
    """The window is open, on that site or on none. Nothing of what happens in it is ELA's."""

    site: str | None


class BrowserClosedOut(BaseModel):
    """What became of the browser a hand may be on (decision 80): ``quit`` — told, it ended —,
    ``killed`` — it did not, and was killed once the grace was over —, ``told`` — it was told,
    and ELA cannot say it ended: it was not killed, and the profile may still be held —, or
    ``nothing``: no browser held the profile, and nobody was told."""

    outcome: str


class PolicyIn(BaseModel):
    """What the user asks for: a capability, the scope — the sites, the folders —, every declared
    limit in words, the days, **with no default** (decision 3d), and the uses, ``None`` for no
    limit (M13.14, ADR 0068) — a whole number and never a ``true``, which is a word."""

    model_config = ConfigDict(extra="forbid")

    capability: CapabilityId
    scope: tuple[str, ...]
    limits: dict[str, str] = Field(default_factory=dict)
    days: int
    uses: StrictInt | None = None
    values: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    """The values of the argument the capability names by value, under its name (M13.15, ADR
    0071): ``{"site": [...]}`` for a file from the browser, ``{"entry": [...]}`` for a login — the
    ids of the entries, written by the user after reading them in the vault's own app: **the field
    of the creation**, the one place an id comes in, and none goes out."""


class PolicyConfirmIn(PolicyIn):
    """The creation: what the preview showed, with the model it named (decision 9) — ``None``, or
    an empty text, for a capability that calls none (M13.14: the CLI sends what the preview showed,
    and a ``None`` there was a ``422``). A prospect that now names another model refuses it — what
    is saved is what was approved."""

    model: str | None


class LimitOut(BaseModel):
    """A limit a policy must carry, with the bounds of its argument's schema: what the console's
    form and the CLI's help are derived from."""

    name: str
    type: str
    minimum: int | None = None
    maximum: int | None = None
    pattern: str | None = None


class TermsOut(BaseModel):
    """A capability that admits a policy, and what a policy of it must bound (decision 1); since
    M13.14 its level, what it does and where it goes, and whether it covers only the Core."""

    capability: CapabilityId
    description: str
    risk: str
    does: str | None
    goes: str | None
    on_the_core: bool
    scope: tuple[str, ...]
    by_value: str | None
    """The argument a policy of it names by value beside the scope (M13.15, ADR 0071): ``site``,
    ``entry``, or ``None``."""
    choices: tuple[str, ...]
    """What the form offers for that argument: the declared sites for ``site``; nothing for
    ``entry``, whose ids the user writes — ELA lists no entry of the vault for anybody."""
    limits: tuple[LimitOut, ...]
    uncovered: tuple[str, ...]
    free: tuple[str, ...]
    model: str | None
    days_min: int
    days_max: int


class ActionOut(BaseModel):
    """One action done under a policy, read from its ``TOOL_EXECUTED`` (M13.14, ADR 0068; decision
    13): when, which task — its short id — and step, which capability, how it ended, and its
    targets, which are ``LOCAL_ONLY`` content like the sites."""

    at: datetime
    task: str | None
    step: str | None
    capability: CapabilityId | None
    status: str
    targets: tuple[str | None, ...]


class PolicyOut(BaseModel):
    """A policy as a person reads it (decision 9): its capability, its sites, its limits, its end,
    its uses, who created it and when — the name and the role read from the registry at the read,
    never written into the audit (ADR 0059 §3). Since M13.14 (ADR 0068) also its level, what it
    does without asking, its uses with what is left, and its last actions: **derived, never
    stored**."""

    id: UUID
    short: str
    capability: CapabilityId
    risk: str
    does: str | None
    goes: str | None
    scope: tuple[str, ...]
    resolved: tuple[str | None, ...] | None
    """Each entry of the scope as its birth resolved it on the Core's disk (M13.15, ADR 0071;
    answer 43), ``None`` for a policy born before M13.15 or whose scope is not one value per call
    — a guided session's, whose scope is its sites. ``LOCAL_ONLY``."""
    by_value: str | None
    """The argument the policy names by value, or ``None``."""
    values: tuple[str, ...] | None
    """What its birth showed of the values of that argument: the sites; the entries of the vault
    by their name and their username masked — **never an id** (decision 10). ``None`` for a
    policy born before M13.15 or that names nothing by value. ``LOCAL_ONLY``."""
    limits: dict[str, str]
    uncovered: tuple[str, ...]
    model: str | None
    state: str
    created_at: datetime
    created_by: AnswererOut
    expires_at: datetime
    revoked_at: datetime | None
    uses: int
    """How many times the policy covered a decision and was spent: counted before a session
    starts, so a session refused after the spend — the month's cap — counts too."""
    max_uses: int | None
    """How many uses the user gave it, ``None`` for no limit."""
    remaining: int | None
    """How many are left, ``None`` for no limit."""
    recent: tuple[ActionOut, ...]
    """Its last actions, at most five, the most recent first."""


class PoliciesOut(BaseModel):
    """The policies — the live ones, or every one with ``all`` — and what can be created."""

    policies: tuple[PolicyOut, ...]
    admitting: tuple[TermsOut, ...]


class PreviewOut(BaseModel):
    """What the creation would approve, named and not saved (decision 9): it is a question, and
    a surface that cannot show all of it does not create (ADR 0045 §11)."""

    capability: CapabilityId
    description: str
    risk: str
    """The level of the capability (M13.14, ADR 0068): ``HIGH`` is said before anything else."""
    does: str | None
    """What ELA will do without asking, in the capability's words; ``None`` where it declares
    none."""
    goes: str | None
    """Where what it makes goes."""
    scope: tuple[str, ...]
    resolved: tuple[str | None, ...]
    """For each entry of the scope, the place as the Core's disk names it, whole — the folder of
    a policy that touches a file —, or ``None`` where the tool resolves nothing (answer 20 of the
    review of the SPEC of M13.14): what is approved names what counts. ``LOCAL_ONLY``."""
    by_value: str | None
    """The argument the policy names by value beside the scope (M13.15, ADR 0071), or ``None``."""
    values: tuple[str, ...]
    """Each value of that argument as a surface may show it: a site as itself; an entry of the
    vault by its name and its username masked — **never its id** (decision 10). ``LOCAL_ONLY``."""
    together: str
    """The product the policy covers, in the capability's words — «every one of these folders
    with every one of these sites» —; empty for a policy that names nothing by value."""
    limits: dict[str, str]
    days: int
    expires_at: datetime
    uses: str
    """«at most 1 use», «at most N uses», or «no limit of uses»."""
    on_the_core: str
    """For a policy that covers only the Core, the sentence that says so; empty otherwise."""
    model: str | None
    sends: str
    cost: str
    """That the limit of cost is on the reservation, not on the real spend, and what keeps a session
    under it: since M14.1d (ADR 0091) no one amount is «one call»'s."""
    never: tuple[str, ...]
    """What the policy never covers, derived from the catalogue and the declaration."""


class RevokedOut(BaseModel):
    """A policy revoked, and — only for the policy of a guided session — what goes on (M13.15, ADR
    0071; decision 20, answer 40): the sentence of the session, derived from the model's route its
    declaration names, and the one of the reads, derived from what it ``covers``. ``None`` for
    every other policy: a revocation of a write or of a login has no session that goes on."""

    policy: PolicyOut
    running: str | None
