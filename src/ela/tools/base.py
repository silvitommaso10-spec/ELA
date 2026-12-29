"""What every tool of ELA shares (spec §27, §28; ADR 0005 §5, ADR 0013 §7).

A tool implements :class:`~ela.ports.ToolPort`: it receives a
:class:`~ela.domain.PermissionDecision` as data and, before doing anything, refuses one that
does not allow — not ``ALLOWED``, about another capability, or expired at the tool's own clock
(closed bound: expiring now is expired). That check is the same for every tool and lives here
once, in :meth:`Tool.execute`; a subclass writes only :meth:`Tool._run`, which acts on the
arguments and answers with an :class:`Outcome`.

A failure while acting is an :class:`Outcome` with an error code, turned into a FAILED
:class:`~ela.domain.ExecutionResult`: a result, never an exception, so the executor can always
record that the tool ran (§32, §63 "eseguire non è riuscire"). A tool owns its clock and its id
source (ADR 0005 §7) and never holds the Guardian or a store (contract of ``test_tool.py``).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import ClassVar

from ela.domain import (
    CapabilityId,
    DeviceId,
    ErrorMetadata,
    ExecutionId,
    ExecutionResult,
    ExecutionStatus,
    JsonMapping,
    PermissionDecision,
    PermissionOutcome,
    ProviderUsage,
    TaskId,
)
from ela.ports import (
    Clock,
    IdGenerator,
    NotAllowedError,
    Prospect,
    StopPoint,
    TaskStop,
    WorstCases,
)

__all__ = [
    "ARGUMENTS_INVALID",
    "FIRST_WRITE",
    "PLACE_UNSEEN",
    "NotNow",
    "Outcome",
    "Perceiving",
    "Tool",
    "any_moment",
    "check_decision",
    "under_a_policy",
]

FIRST_WRITE = "the first write to the disk"
"""The point of no return of a tool that writes a file (M6.3c, ADR 0054 §3): the first ``mkdir``
of a missing folder, before the file is opened — an existing file is truncated when it is
opened."""

PLACE_UNSEEN = "tool.place_unseen"
"""A tool asked whether a call could start in a place, and it cannot look at one (M13.14, ADR
0068): the default answer of :meth:`Tool.prospect_place`, a refusal and never a «yes»."""

ARGUMENTS_INVALID = "arguments.invalid"
"""An argument is missing or of the wrong type. The Guardian validated the schema already
(ADR 0011 §3); a tool checks again because it never trusts its caller (§28)."""


@dataclass(frozen=True, slots=True)
class Outcome:
    """What :meth:`Tool._run` produced: an output, or an error code with a reason.

    ``code`` set means FAILED; the ``message`` names what went wrong in words that may enter the
    audit trail — a path, a type name, an OS error — never the content of an argument (§57).

    ``retryable`` is the **nature** of the failure, not the attempts left (ADR 0020 §7): a rate
    limit can succeed later, a rejected argument cannot. It defaults to ``False`` because a doubt
    is not a yes (§33), and it exists because without it every failure of every tool reached the
    audit trail as final — including the ones a provider had just described as temporary
    (ADR 0021 §4). ``usage`` is what a provider call inside the tool consumed (§32); ``None`` for
    a tool that calls no provider.
    """

    output: JsonMapping
    code: str | None = None
    message: str = ""
    retryable: bool = False
    usage: ProviderUsage | None = None
    details: JsonMapping = field(default_factory=dict)
    """What of the failure a machine reads, for ``error.details`` (M13.11, 354): the closed words of
    the code, never the user's content. Empty for every code that has none."""

    @property
    def succeeded(self) -> bool:
        return self.code is None


NotNow = Callable[[], Awaitable[str | None]]
"""A question the composition answers for a tool that looks at the screen or listens (M13.9,
ADR 0063 §7; decision 41): «is this a moment in which ELA must not?» — the reason, in words, or
``None``. Asked at every call and never remembered: what makes a moment wrong opens and closes."""


async def any_moment() -> str | None:
    """The answer for a tool nobody handed a question to: there is no wrong moment."""
    return None


def under_a_policy(decision: PermissionDecision) -> bool:
    """Whether ``decision`` rests on a standing policy of §59 and on nothing else (M13.15, ADR 0071;
    answer 38 of the review of its SPEC): an authorization, and no approval behind it.

    **Only then.** The Guardian copies :attr:`~ela.domain.Authorization.approval_id` into every
    decision it allows on a grant, so a yes always carries it; any other decision — a yes, a
    session's word, a decision with no grant at all — takes the road of a yes, which refuses
    without what its question named: a mistake here falls on the safe side.
    """
    return decision.authorization_id is not None and decision.approval_id is None


def check_decision(
    decision: PermissionDecision, capability_id: CapabilityId, now: datetime
) -> None:
    """The contract of ADR 0005 §5: :class:`~ela.ports.NotAllowedError` unless ``decision``
    allows *this* capability *now*; ``None`` if it does."""
    if decision.capability_id != capability_id:
        raise NotAllowedError(capability_id, f"the decision is about {decision.capability_id}")
    if decision.outcome is not PermissionOutcome.ALLOWED:
        raise NotAllowedError(capability_id, f"outcome is {decision.outcome.value}")
    if decision.expires_at is not None and decision.expires_at <= now:
        raise NotAllowedError(
            capability_id, f"decision expired at {decision.expires_at.isoformat()}"
        )


class Tool(ABC):
    """A tool: the decision check, the timing and the result shape, once for all (ADR 0013 §7).

    ``error_codes`` and ``output_keys`` declare what a subclass can produce; ADR 0013 documents
    them per tool and ``tests/docs/test_adr_executor.py`` compares.

    ``idempotent`` says whether running the tool twice with the same arguments leaves the world
    as running it once does. It has **no default**: a subclass declares it, because the answer is
    the tool's alone and forgetting it must not read as a yes (§33), and
    :class:`~ela.tools.registry.ToolRegistry` refuses a tool that declares nothing. It is what
    crash window 7a rests on (ADR 0015 §8) — the instant between the tool's effect and the insert
    of its result. A tool that declares ``True`` is repaired by running it again; a tool that
    declares ``False`` is run under the STARTED protocol of ADR 0021 §1 and never run twice for
    one step. Both answers are now legal; only silence is not.
    """

    error_codes: ClassVar[frozenset[str]] = frozenset({ARGUMENTS_INVALID})
    output_keys: ClassVar[frozenset[str]] = frozenset()
    idempotent: ClassVar[bool]
    relocatable: ClassVar[bool]
    """Whether a node's silent claim may be done again on another machine (M13.3, ADR 0048) —
    **no default**, like :attr:`idempotent`, and never ``True`` where that is ``False``: the
    registry refuses both silence and the impossible pair."""
    audit_numbers: ClassVar[frozenset[str]]
    """The keys of the result whose integers enter ``TOOL_EXECUTED`` — **no default**, like
    :attr:`idempotent` (M13.2 dec. 10, ADR 0047): a tool that says nothing is refused by the
    registry, and a tool that has nothing to count says ``frozenset()`` in so many words."""
    stop_point: ClassVar[StopPoint]
    """Where the tool listens for the stop of its task, in two halves (M6.3c, ADR 0054 §3) — **no
    default**, like :attr:`relocatable`: the registry refuses silence. ``here`` is the point the
    tool passes to :meth:`~ela.ports.TaskStop.listen` with no ``await`` between it and the effect,
    or ``None`` when the point is the call itself."""
    under_the_root: ClassVar[bool]
    """Whether the tool looks at, reads or writes a file under ``ELA_FS_ROOT`` (M13.17, ADR 0074)
    — **no default**, like :attr:`stop_point`: the registry refuses silence. The tools that say
    ``True`` are the ones the closed worlds of the guard of the disk and of ELA's own places are
    derived from; one that said nothing could be one of them."""

    def __init__(
        self, capability_id: CapabilityId, clock: Clock, ids: IdGenerator, *, name: str
    ) -> None:
        self._capability_id = capability_id
        self._clock = clock
        self._ids = ids
        self._name = name

    @property
    def capability_id(self) -> CapabilityId:
        return self._capability_id

    @property
    def name(self) -> str:
        return self._name

    async def execute(
        self,
        decision: PermissionDecision,
        arguments: JsonMapping,
        stop: TaskStop,
        named: JsonMapping | None = None,
        sites: tuple[str, ...] | None = None,
    ) -> ExecutionResult:
        """Check the decision, act, and answer with a result whose status says how it went.

        ``stop`` reaches :meth:`_run`; a :class:`~ela.ports.ToolStopped` it raises at the tool's
        point leaves here as it is, because the tool did not act (M6.3c). ``named`` reaches
        :meth:`_decided` (M13.10, ADR 0065): what the question of this call named, with the yes."""
        started = self._clock.now()
        check_decision(decision, self._capability_id, started)
        outcome = await self._decided(
            decision, arguments, stop, {} if named is None else named, sites
        )
        finished = self._clock.now()
        error = (
            None
            if outcome.code is None
            else ErrorMetadata(
                code=outcome.code,
                message=outcome.message,
                tool_name=self._name,
                retryable=outcome.retryable,
                details=outcome.details,
            )
        )
        return ExecutionResult(
            id=ExecutionId(self._ids.new_uuid()),
            created_at=finished,
            capability_id=self._capability_id,
            status=ExecutionStatus.SUCCEEDED if outcome.succeeded else ExecutionStatus.FAILED,
            task_id=decision.task_id,
            step_id=decision.step_id,
            tool_name=self._name,
            output=outcome.output,
            error=error,
            usage=outcome.usage,
            duration_ms=max(0, int((finished - started).total_seconds() * 1000)),
        )

    async def prospect(self, arguments: JsonMapping, task: TaskId | None = None) -> Prospect:
        """Nothing to show and nothing to refuse, unless a tool works on a path (dec. G).

        The default is empty and not an abstract method, unlike :attr:`idempotent`: silence here
        cannot be mistaken for a permission — a capability that touches no file has nothing to
        say about one, and refusing nothing in advance is what every tool did before M13.1. The
        two that do touch a file override it.
        """
        return Prospect()

    async def asserted(
        self,
        arguments: JsonMapping,
        task: TaskId | None = None,
        machine: DeviceId | None = None,
    ) -> Prospect:
        """What the call asserts, without looking at a machine (M13.3): nothing, unless a tool
        works on a path — the default of :meth:`prospect`, for its reason."""
        return Prospect()

    async def prospect_covered(
        self, arguments: JsonMapping, task: TaskId | None = None
    ) -> Prospect:
        """**This tool's :meth:`prospect`** (M13.15, ADR 0071; answer 39): what a call a policy
        covers would meet now. A tool whose question reads more than what could refuse the call —
        an upload, which reads and measures the file — overrides it, with the same refusals from
        the same function."""
        return await self.prospect(arguments, task)

    async def prospect_place(self, place: str, values: tuple[str, ...] = ()) -> Prospect:
        """**A refusal**, unlike :meth:`prospect` (M13.14, ADR 0068): a tool that has not said how
        to look at a place has no policy that names one, and a default «it would start» would be
        a defence that only looks active. The tools a policy of a ``HIGH`` covers override it."""
        return Prospect(
            refusal=ErrorMetadata(
                code=PLACE_UNSEEN,
                message=f"{self.capability_id} cannot say whether a call could start in a place",
                tool_name=self.name,
            )
        )

    async def worst_case(self, arguments: JsonMapping) -> WorstCases | ErrorMetadata | None:
        """``None``: this tool spends nothing (M14.1, ADR 0057).

        A default, unlike :attr:`idempotent`, and on purpose: the tools that call a paid provider
        are the ones rule 25 lets call ``.complete(``, and an architecture rule obliges every tool
        of those modules to override this — the gate cannot be forgotten by one of them.
        """
        return None

    async def _decided(
        self,
        decision: PermissionDecision,
        arguments: JsonMapping,
        stop: TaskStop,
        named: JsonMapping,
        sites: tuple[str, ...] | None = None,
    ) -> Outcome:
        """The hook with the decision (M14.3, ADR 0060): the task and the step the call is for —
        and, since M13.10, what the question of the call named (ADR 0065).

        Every tool acts on its arguments alone, and this hands them to :meth:`_run`. The ones that
        need more are ``browser.guided``, whose gestures are child tasks of the task of its step —
        it reads the two ids from the decision it was handed, the one source of them a tool has,
        never an argument, which a plan writes —, and ``browser.login``, which types the entry the
        question named and not one it would find again."""
        return await self._run(arguments, stop)

    @abstractmethod
    async def _run(self, arguments: JsonMapping, stop: TaskStop) -> Outcome:
        """Act on already-allowed ``arguments``; a failure is an :class:`Outcome` with a code.

        A tool with a point calls ``stop.listen(self.stop_point.here)`` there, with no ``await``
        between the call and the effect (M6.3c, ADR 0054 §3)."""


class Perceiving(Tool):
    """A tool that looks at the screen or listens, and so can be told «not now» (M13.9, ADR 0063
    §7; decision 41).

    ELA opens a window for the user to sign in by hand and reads nothing of it through the
    browser; the screen and the microphone are another road to the same password. So the
    composition hands each of these tools one question (:data:`NotNow`), and the tool refuses
    with **a code of its own** (:attr:`not_now_code`), saying the reason as it was given and what
    it does not do meanwhile — **in two places**:

    * :meth:`prospect`, before the question: a yes to a call that cannot start is a yes wasted
      (ADR 0045 §6-bis);
    * the run, through :meth:`_withheld`, which a subclass asks once its arguments are a call: a
      decision a grant or a policy allowed never passes through the question.

    The tool does not learn what the reason is about. Retryable: what makes the moment wrong
    ends.
    """

    not_now_code: ClassVar[str]
    """The code this tool refuses with while the moment is wrong, among its :attr:`error_codes`."""
    meanwhile: ClassVar[str]
    """What the tool does not do meanwhile, in the words the user reads after the reason."""

    def __init__(
        self,
        capability_id: CapabilityId,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str,
        not_now: NotNow,
    ) -> None:
        super().__init__(capability_id, clock, ids, name=name)
        self._not_now = not_now

    async def prospect(self, arguments: JsonMapping, task: TaskId | None = None) -> Prospect:
        """«It would start», unless this is a moment in which ELA must not: nothing else is
        looked at here — the permission and the store are the run's, as they were."""
        refused = await self._withheld()
        if refused is None:
            return Prospect()
        return Prospect(
            refusal=ErrorMetadata(
                code=self.not_now_code,
                message=refused.message,
                tool_name=self.name,
                retryable=refused.retryable,
            )
        )

    async def _withheld(self) -> Outcome | None:
        reason = await self._not_now()
        if reason is None:
            return None
        return Outcome({}, self.not_now_code, f"{reason}: {self.meanwhile}", retryable=True)
