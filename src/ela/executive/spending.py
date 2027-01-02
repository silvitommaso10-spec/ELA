"""The spending cap of §30 on the model's key (M14.1, ADR 0057): the month, the ledger, the gate.

ELA reserves, before a call that spends, the most the call can cost, and lets it out only if
``spent + reserved + worst case <= cap``. Three rules make that number a fact and not a belief
(ADR 0029 §7):

* **The ledger is derived, never counted.** :func:`ledger` reads the rows of
  ``execution_results`` — the ``STARTED`` records that carry a worst case, and what closes them —
  every time it is asked, and nothing updates it. The reservation *is* the ``STARTED`` record of
  ADR 0021 §1, with an amount: written before the call, closed by the outcome, left open when the
  outcome is unknown.
* **It reads a fact, not codes** (review decision 14). The outcome that closes a reservation says
  whether the request left the machine (``usage.sent``) and what it cost (``usage.cost``), written
  by whoever knows: not sent costs nothing; sent with a cost costs the cost; sent without one, and
  wherever the fact is missing, the worst case stays — until the month turns.
* **The check and the reservation are one operation**, under the database's write lock
  (:meth:`~ela.ports.ExecutionResultStore.reserve`): two calls in parallel do not pass on the
  same margin.

The month is the calendar month in UTC, **declared** (decision F). The documentation writes that
boundary for the usage tier's cap (``00:00 UTC on the first day of the next month``); of the limit
an organization sets — the second cap — it says only that the answer states when access resumes
(correction of 2026-10-07, review of ``be7f131``). So the provider's month need not be ELA's, and
the second cap can be reached with ELA in order: :meth:`SpendingGate.counted` puts what ELA counted
beside the provider's refusal. A call counts in the month of its ``STARTED``.

**The gate also chooses what a call is weighed on** (M14.1d, ADR 0091). A tool that spends says two
worst cases — on what the call carries, and on the window of its model —, and the gate reserves the
first until a call is billed for more input than it was weighed at: from then on **every call is
weighed on its window**, because the formula is one. The fact is in the rows, like the ledger: read
once at the start, from :data:`~ela.ports.COUNTED_SINCE`, and then from each outcome before it is
written.
**And it says why, in the same answer** (M14.1e): who chooses the window is who knows the reason,
and the refusals of the cap and of a session carry it after their own sentence.

The cap is one line of the Core's ``.env``, :data:`CAP_VARIABLE`, in dollars like the price list
and the console. Without it no call that spends goes out (decision B), and every refusal names
the line. A "yes" does not raise it: only the person who wrote it does, by changing it (G).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, time
from decimal import Decimal
from enum import StrEnum
from typing import Final

from ela.domain import (
    Admission,
    ErrorMetadata,
    ExecutionResult,
    ExecutionStatus,
    Ledger,
    ProviderUsage,
    Reservation,
    StepId,
    TaskId,
    WorstCase,
)
from ela.ports import (
    COUNTED_SINCE,
    GUIDED_CACHE,
    GUIDED_COST,
    GUIDED_MAX_TOKENS,
    GUIDED_MODEL_CHANGED,
    GUIDED_TOOLS_CHANGED,
    GUIDED_UNCHECKED,
    INPUT_MINUS_WEIGHED_MAX,
    PROVIDER_SPEND_LIMIT,
    STARTED_ID,
    CallRequest,
    ExecutionResultStore,
    WorstCases,
)

__all__ = [
    "CAP_VARIABLE",
    "CURRENCY",
    "BudgetCode",
    "BudgetRefusal",
    "Cleared",
    "Foresight",
    "Month",
    "Overrun",
    "Refusal",
    "SessionBudget",
    "SettledCall",
    "SpendingCode",
    "SpendingGate",
    "crossed",
    "dollars",
    "fits",
    "judge",
    "ledger",
    "month_of",
    "overrun_of",
    "reservation_of",
    "worst_said",
]

CAP_VARIABLE: Final = "ELA_SPENDING_CAP_USD"
"""The line that sets the cap. Named here once, and in every refusal: B and G want the reason to
say where the number lives."""

CURRENCY: Final = "USD"
"""The cap's currency: the price list's and the console's. A conversion would be another belief."""


class SpendingCode(StrEnum):
    """Why a call that spends was not let out: the code in the audit payload of its denial. The
    reason is the sentence; the code is for whoever reads the audit."""

    NO_CAP = "spending.no_cap"
    OVER_CAP = "spending.over_cap"
    UNBOUNDED = "spending.unbounded"


@dataclass(frozen=True, slots=True)
class Month:
    """One calendar month in UTC: ``[since, until)``."""

    since: datetime
    until: datetime

    @property
    def label(self) -> str:
        """``YYYY-MM``: how the month is named in a reason and in ``ela spend``."""
        return f"{self.since.year:04d}-{self.since.month:02d}"


def month_of(instant: datetime) -> Month:
    """The UTC calendar month ``instant`` falls in."""
    moment = instant.astimezone(UTC)
    since = datetime(moment.year, moment.month, 1, tzinfo=UTC)
    if moment.month == 12:
        until = datetime(moment.year + 1, 1, 1, tzinfo=UTC)
    else:
        until = datetime(moment.year, moment.month + 1, 1, tzinfo=UTC)
    return Month(since, until)


def _closings(rows: Iterable[ExecutionResult]) -> dict[object, ExecutionResult]:
    """The outcome that closes each reservation of ``rows``, by the id of its ``STARTED`` record."""
    return {
        row.metadata[STARTED_ID]: row
        for row in rows
        if row.status is not ExecutionStatus.STARTED and STARTED_ID in row.metadata
    }


def ledger(rows: Iterable[ExecutionResult]) -> Ledger:
    """What the month spent and what it holds reserved, from the rows and nothing else.

    ``rows`` are the period's reservations and the outcomes that name them
    (:meth:`~ela.ports.ExecutionResultStore.spending`). A ``STARTED`` row without a worst case
    reserved nothing and is not counted; an outcome that names no reservation is not either.
    """
    held = list(rows)
    closing = _closings(held)
    spent = reserved = Decimal(0)
    unclosed = unknown = 0
    for row in held:
        if row.status is not ExecutionStatus.STARTED or row.worst_case is None:
            continue
        amount = row.worst_case.amount
        outcome = closing.get(str(row.id))
        if outcome is None:
            reserved += amount
            unclosed += 1
        elif outcome.usage is not None and not outcome.usage.sent:
            continue
        elif outcome.usage is not None and outcome.usage.cost is not None:
            spent += outcome.usage.cost
        else:
            reserved += amount
            unknown += 1
    return Ledger(spent=spent, reserved=reserved, open=unclosed, unknown=unknown)


@dataclass(frozen=True, slots=True, order=True)
class Overrun:
    """A call that was billed for more input than it was weighed with (M14.1d, ADR 0091): when, on
    which model, and by how many tokens. Its limit was false, counted or the window."""

    at: datetime
    model: str
    tokens: int


def overrun_of(started: ExecutionResult | None, outcome: ExecutionResult) -> Overrun | None:
    """What ``outcome`` says against the limit ``started`` reserved, or ``None``.

    The input as it was billed — what the cache read included — against the one of the ``STARTED``
    record. **Of a session, never its sum**: the record holds the input of one call, and the most
    its calls were over their own is a number of its result. A record of before
    :data:`~ela.ports.COUNTED_SINCE`, and one that reserved nothing, say nothing.
    """
    if (
        started is None
        or started.worst_case is None
        or started.created_at < datetime.combine(COUNTED_SINCE, time(), UTC)
    ):
        return None
    worst, usage = started.worst_case, outcome.usage
    if worst.per_call:
        over = outcome.output.get(INPUT_MINUS_WEIGHED_MAX)
    elif usage is not None and usage.sent:
        over = _billed(usage) - worst.input_tokens
    else:
        over = None
    if type(over) is not int or over <= 0:
        return None
    return Overrun(at=outcome.created_at, model=worst.model, tokens=over)


def _billed(usage: ProviderUsage) -> int:
    """Every token of the prompt: the provider reports what it read from the cache apart."""
    return usage.input_tokens + (usage.cached_input_tokens or 0)


def worst_said(worst: WorstCase) -> str:
    """A worst case in one line, as a question shows it: the amount, the model, the tokens — and of
    a session what it can cost **in all**, and what keeps it there (M14.1d, ADR 0091)."""
    amount = f"{dollars(worst.amount)} {CURRENCY}"
    if worst.per_call:
        return (
            f"{amount} for the whole session, {worst.model}, up to {worst.output_tokens} tokens "
            "out per call; a call leaves only if the most it can cost fits in what is left"
        )
    return (
        f"{amount}, {worst.model}, up to {worst.input_tokens} tokens in and "
        f"{worst.output_tokens} out"
    )


def dollars(amount: Decimal) -> str:
    """An amount as it is, without trailing zeros and without rounding: ``4.065536``, ``45``.

    A fraction of a cent is printed, never rounded to zero: a long series of cheap calls must not
    look free (ADR 0020 §6)."""
    return f"{amount.normalize():f}"


@dataclass(frozen=True, slots=True)
class Refusal:
    """A call that spends, not let out: the code, the sentence, and the numbers it was judged on."""

    code: SpendingCode
    reason: str
    month: Month
    cap: Decimal | None
    worst: WorstCase | ErrorMetadata | None
    ledger: Ledger | None

    @property
    def payload(self) -> dict[str, str | None]:
        """What the audit row of the denial keeps of it: the code and the numbers, as strings of
        ``Decimal`` — never the user's content (§57)."""
        amount = self.worst.amount if isinstance(self.worst, WorstCase) else None
        return {
            "code": self.code.value,
            "month": self.month.label,
            "cap": None if self.cap is None else dollars(self.cap),
            "spent": None if self.ledger is None else dollars(self.ledger.spent),
            "reserved": None if self.ledger is None else dollars(self.ledger.reserved),
            "worst_case": None if amount is None else dollars(amount),
            "currency": CURRENCY,
        }


@dataclass(frozen=True, slots=True)
class Cleared:
    """A call the cap lets out, as far as the cap, the bound and the price go: what the rest of the
    gate needs, typed. ``why`` is the reason it is weighed on its window, for :func:`crossed`, and
    ``None`` for a call that is not: nobody builds one without saying which (M14.1e)."""

    cap: Decimal
    worst: WorstCase
    amount: Decimal
    why: str | None


@dataclass(frozen=True, slots=True)
class Foresight:
    """A call that would fit now: its worst case, and what the month has left before it."""

    worst: WorstCase
    left: Decimal
    cap: Decimal
    month: Month


def judge(
    *,
    cap: Decimal | None,
    worst: WorstCase | ErrorMetadata,
    why: str | None,
    month: Month,
    held: Ledger | None = None,
) -> Refusal | Cleared:
    """Whether a call may go out. The order is the order of what is missing: a cap, a bound, room —
    the last only when ``held`` is given. A bound always has a price (M14.1c, ADR 0077), and
    ``why`` is what the gate that chose it said of it (:meth:`SpendingGate.choose`)."""
    if cap is None:
        reason = f"no monthly cap: {CAP_VARIABLE} in the Core's .env sets it, in {CURRENCY}"
        return Refusal(SpendingCode.NO_CAP, reason, month, None, worst, held)
    if isinstance(worst, ErrorMetadata):
        said = f"{worst.code}: {worst.message}" if worst.message else worst.code
        reason = f"this call cannot be bounded: {said}"
        return Refusal(SpendingCode.UNBOUNDED, reason, month, cap, worst, held)
    cleared = Cleared(cap=cap, worst=worst, amount=worst.amount, why=why)
    if held is not None and not fits(held, cleared):
        return crossed(cleared, month, held)
    return cleared


def fits(held: Ledger, cleared: Cleared) -> bool:
    """``spent + reserved + worst case <= cap``: the whole rule, in one place."""
    return held.spent + held.reserved + cleared.amount <= cleared.cap


def _with(said: str, why: str | None) -> str:
    """The sentence of a refusal, and why the call was weighed on its window, if it was: one that
    was counted says what it said before M14.1e, byte for byte."""
    return said if why is None else f"{said}; {why}"


def crossed(cleared: Cleared, month: Month, held: Ledger) -> Refusal:
    """The refusal of a call that would cross the cap, with the four numbers — and, for a call
    weighed on its window, why it was."""
    reason = (
        f"the monthly cap would be crossed: spent {dollars(held.spent)} + reserved "
        f"{dollars(held.reserved)} + this call's worst case {dollars(cleared.amount)} > cap "
        f"{dollars(cleared.cap)} {CURRENCY} ({CAP_VARIABLE}, {month.label})"
    )
    reason = _with(reason, cleared.why)
    return Refusal(SpendingCode.OVER_CAP, reason, month, cleared.cap, cleared.worst, held)


ON_THE_WINDOW: Final = "the call is weighed on the whole window of its model, because "
"""How every reason of the gate begins (M14.1e), here and nowhere else — but for the one that holds
for every call, :attr:`SpendingGate.window_said`. What follows is the gate's, or comes from whoever
weighed the call (:attr:`~ela.ports.WorstCases.uncounted`)."""


class SpendingGate:
    """The cap, applied where a call that spends is about to be made (ADR 0057).

    Holds the cap — ``None`` when the line is not there — and the store of results. The month of
    a reservation is the month of its ``STARTED`` record.
    """

    def __init__(self, results: ExecutionResultStore, cap: Decimal | None) -> None:
        self._results = results
        self._cap = cap
        self._read = False
        self._overrun: Overrun | None = None

    @property
    def cap(self) -> Decimal | None:
        """The cap of the Core's ``.env``, or ``None``: no call that spends goes out."""
        return self._cap

    @property
    def overrun(self) -> Overrun | None:
        """The first call, by the clock of its outcome, that took more input tokens than it was
        weighed at since :data:`~ela.ports.COUNTED_SINCE`, or ``None`` (M14.1d, ADR 0091)."""
        return self._overrun

    @property
    def window_said(self) -> str | None:
        """Why every call is weighed on its window, in a sentence; ``None`` when none is. The call
        it names may have been weighed on its window already: nobody had counted that one, and the
        sentence does not say so (M14.1e)."""
        found = self._overrun
        if found is None:
            return None
        return (
            f"since {found.at.isoformat()} every call is weighed on the whole window of its model, "
            f"because a call to {found.model} took {found.tokens} input tokens more than it "
            "was weighed at (ela spend)"
        )

    async def at_start(self, now: datetime) -> None:
        """Read whether a call took more input than it was weighed at, month by month from
        :data:`~ela.ports.COUNTED_SINCE` to ``now`` (M14.1d, ADR 0091): once, at the start-up, so
        that a reservation does not cost more with the years. Until it is done the gate reserves
        the window (§33)."""
        month = month_of(datetime.combine(COUNTED_SINCE, time(), UTC))
        while month.since <= now:
            rows = await self._results.spending(month.since, month.until)
            closing = _closings(rows)
            for row in rows:
                outcome = closing.get(str(row.id))
                if outcome is not None:
                    self._judged(row, outcome)
            month = month_of(month.until)
        self._read = True

    def _judged(self, started: ExecutionResult | None, outcome: ExecutionResult) -> None:
        """Keep the earliest overrun, so that a gate that watched the outcomes arrive and one that
        reads the same rows after a restart say the same."""
        found = overrun_of(started, outcome)
        if found is not None:
            self._overrun = found if self._overrun is None else min(self._overrun, found)

    def choose(self, worst: WorstCases, *, over: bool = False) -> tuple[WorstCase, str | None]:
        """The worst case a call is reserved with, **and why it is the window's, when it is**: the
        counted one — or the window's, when a call took more input than it was weighed at, when
        nobody has read yet whether one did, and when ``over`` says one of the same session just did
        (M14.1d, ADR 0091).

        One answer, so that what is said is what was decided (M14.1e). One reason, the first that
        holds: what the gate knows of every call, then what whoever weighed this one says of it —
        and that nobody said it, if nobody did (§33). **A whole session has none, ever**: its amount
        is the most a person lets it spend, and no window of any model (``per_call``)."""
        if worst.window.per_call:
            return worst.window, None
        if self.window_said is not None:
            return worst.window, self.window_said
        if over:
            why = "an earlier call of this session took more input tokens than it was weighed at"
        elif not self._read:
            why = (
                "ELA has not read yet whether a call took more input tokens than it was weighed at"
            )
        elif worst.counted == worst.window:
            why = worst.uncounted or "whoever weighed it did not say why"
        else:
            return worst.counted, None
        return worst.window, f"{ON_THE_WINDOW}{why}"

    async def counted(
        self, outcome: ExecutionResult, now: datetime, started: ExecutionResult | None
    ) -> ExecutionResult:
        """``outcome``, and if a provider's spend limit stopped it, how much ELA counted beside it.

        **Before it is written, the input it was billed for is held against the one** ``started``
        **reserved** (M14.1d, ADR 0091): the one place every outcome of a call that spends passes,
        on the Core and from a node.

        The provider's month need not be ELA's (review of ``be7f131``): its limit can be reached
        with ELA in order with its own cap, so the adapter's reason says only which limit, and the
        Core adds what it counted of its cap — the ledger of the month **with this outcome in it**,
        which closes its own reservation. The causes are for the guide (§23). Every other outcome
        is returned as it is.
        """
        self._judged(started, outcome)
        error = outcome.error
        if error is None or error.code != PROVIDER_SPEND_LIMIT:
            return outcome
        month = month_of(now)
        held = ledger([*await self._results.spending(month.since, month.until), outcome])
        said = f"ELA counted {dollars(held.spent)} spent and {dollars(held.reserved)} reserved"
        if self._cap is None:
            said = f"{said} in {month.label}, with no cap ({CAP_VARIABLE})"
        else:
            said = (
                f"{said} of its cap of {dollars(self._cap)} {CURRENCY} in {month.label} "
                f"({CAP_VARIABLE})"
            )
        told = error.model_copy(update={"message": f"{error.message}; {said}"})
        return outcome.model_copy(update={"error": told})

    async def ledger(self, now: datetime) -> tuple[Month, Ledger]:
        """The month of ``now`` and its ledger, read now: the same function the gate judges with,
        on the same rows — what ``ela spend`` prints and what an approval names."""
        month = month_of(now)
        return month, ledger(await self._results.spending(month.since, month.until))

    def _bound(
        self, worst: WorstCases | ErrorMetadata
    ) -> tuple[WorstCase | ErrorMetadata, str | None]:
        return (worst, None) if isinstance(worst, ErrorMetadata) else self.choose(worst)

    async def foresee(
        self, worst: WorstCases | ErrorMetadata, now: datetime
    ) -> Refusal | Foresight:
        """Would this call fit **now**? Read-only: what a question shows before anybody answers
        it, and the denial of a question a "yes" could not make pass (review decision 7)."""
        month, held = await self.ledger(now)
        bound, why = self._bound(worst)
        judged = judge(cap=self._cap, worst=bound, why=why, month=month, held=held)
        if isinstance(judged, Refusal):
            return judged
        left = judged.cap - held.spent - held.reserved
        return Foresight(worst=judged.worst, left=left, cap=judged.cap, month=month)

    async def reserve(
        self, record: ExecutionResult, worst: WorstCases | ErrorMetadata
    ) -> Refusal | ExecutionResult:
        """Write ``record`` — a ``STARTED`` record — with the worst case the gate chooses as its
        reservation, if the month admits it, and hand back **what was written**; otherwise write
        nothing and say why. The check is one operation with the read
        (:meth:`~ela.ports.ExecutionResultStore.reserve`)."""
        month = month_of(record.created_at)
        bound, why = self._bound(worst)
        judged = judge(cap=self._cap, worst=bound, why=why, month=month)
        if isinstance(judged, Refusal):
            return judged
        seen: list[Ledger] = []

        def admits(rows: tuple[ExecutionResult, ...]) -> bool:
            seen.append(ledger(rows))
            return fits(seen[-1], judged)

        reserved = record.model_copy(update={"worst_case": judged.worst})
        if await self._results.reserve(reserved, month.since, month.until, admits):
            return reserved
        return crossed(judged, month, seen[-1])

    async def reservation(self, task_id: TaskId, step_id: StepId) -> Reservation | None:
        """What this gate reserved for the step, as a :class:`~ela.domain.Reservation`, or
        ``None`` if it reserved nothing (M14.3, ADR 0060): read from the ``STARTED`` record, which
        is the reservation (ADR 0057 §4), and never from what the caller says."""
        for row in await self._results.for_step(task_id, step_id):
            reserved = reservation_of(row)
            if reserved is not None:
                return reserved
        return None


def reservation_of(record: ExecutionResult) -> Reservation | None:
    """The :class:`~ela.domain.Reservation` a ``STARTED`` record holds, or ``None`` for any other
    row and for a record that reserved nothing. **The one place one is minted** (rule 65)."""
    worst = record.worst_case
    if (
        record.status is not ExecutionStatus.STARTED
        or worst is None
        or record.task_id is None
        or record.step_id is None
    ):
        return None
    return Reservation(
        task_id=record.task_id,
        step_id=record.step_id,
        started_id=record.id,
        amount=worst.amount,
        currency=worst.currency or CURRENCY,
        model=worst.model,
        input_tokens=worst.input_tokens,
        output_tokens=worst.output_tokens,
    )


# ----------------------------------------------------------------------------------------
# The budget of a guided session (M14.3, ADR 0060)
# ----------------------------------------------------------------------------------------


class BudgetCode(StrEnum):
    """Why a call of a guided session was not let out — each refused **before the network**, and
    each the code of the step ELA fails when it stops the session for it. The values are the
    shared vocabulary of ``ela.ports``, where the tool of the session declares them."""

    UNCHECKED = GUIDED_UNCHECKED
    TOOLS = GUIDED_TOOLS_CHANGED
    MODEL = GUIDED_MODEL_CHANGED
    MAX_TOKENS = GUIDED_MAX_TOKENS
    CACHE = GUIDED_CACHE
    COST = GUIDED_COST


@dataclass(frozen=True, slots=True)
class BudgetRefusal:
    """A call of the session not let out: the code, and a sentence in ELA's words. **Of the request
    it may hold a name and never a value**, which is the user's content (§57): of a key where ELA
    knows every other, of a ``type``, of a beta — what made the call unknown (M14.1e). Nothing of
    the input of a tool, nor of its schema."""

    code: BudgetCode
    reason: str


@dataclass(frozen=True, slots=True)
class SettledCall:
    """One call of the session as it closed: numbers only. ``cost`` is ``None`` when the outcome
    is unknown — counted at its worst case (ADR 0057 §10)."""

    call: int
    model: str
    input_tokens: int
    output_tokens: int
    request_bytes: int
    cost: Decimal | None
    worst: Decimal
    written: int
    """What it may have written (M14.1d, ADR 0091): its output, or its ``max_tokens`` when nobody
    knows how it ended."""
    minus_weighed: int | None
    """The input it was billed for minus the one it was weighed with; ``None`` when it was not
    billed, or nobody knows."""

    @property
    def counted(self) -> Decimal:
        return self.worst if self.cost is None else self.cost


@dataclass(slots=True)
class SessionBudget:
    """The reservation of one guided session, spent call by call (M14.3, ADR 0060; decision 5).

    A call goes out only if ``spent + in flight + its worst case <= the reservation``, with the
    worst case of ADR 0057 §2 **on the model and the** ``max_tokens`` **of the request itself**,
    which whoever holds the price list hands to :meth:`admit` — on what its body carries, since
    M14.1d (ADR 0091), with :attr:`spoken` beside it. In memory: the reservation is
    already in the month's ledger, and a crash leaves the ``STARTED`` record open at its worst
    case, which is ADR 0057 §4. The checks are pure, and their order is the order of what is wrong
    — the start not checked, the tools, the model, the budget of output, the cache, the money.
    """

    reservation: Reservation
    tools: frozenset[str]
    checked: bool = False
    calls: int = 0
    in_flight: dict[int, Admission] = field(default_factory=dict)
    settled: list[SettledCall] = field(default_factory=list)

    @property
    def spent(self) -> Decimal:
        """What the closed calls count: their cost, or their worst case when it is unknown."""
        return sum((call.counted for call in self.settled), Decimal(0))

    @property
    def flying(self) -> Decimal:
        return sum((admission.worst for admission in self.in_flight.values()), Decimal(0))

    @property
    def spoken(self) -> int:
        """The output of every call the session has made so far (M14.1d, ADR 0091): the thinking
        among it comes back with the next one as a summary and is billed at its full length, which
        no byte of the body limits. A call in flight may write all its ``max_tokens``."""
        flying = sum(admission.max_tokens for admission in self.in_flight.values())
        return flying + sum(call.written for call in self.settled)

    @property
    def input_minus_weighed_max(self) -> int | None:
        """The most, over the calls, of the input billed minus the input weighed; ``None`` with no
        call billed (M14.1d, ADR 0091)."""
        known = [call.minus_weighed for call in self.settled if call.minus_weighed is not None]
        return max(known) if known else None

    @property
    def over(self) -> bool:
        """Whether a call of the session took more input than it was weighed at: from there the
        others are weighed on the window, before the row that tells the gate is written."""
        most = self.input_minus_weighed_max
        return most is not None and most > 0

    def start(self, tools: Iterable[str]) -> BudgetRefusal | None:
        """The tools the session's start lists, checked before any call (decision 22)."""
        refused = self._tools(tools, "the start of the session")
        if refused is None:
            self.checked = True
        return refused

    def _tools(self, tools: Iterable[str] | None, where: str) -> BudgetRefusal | None:
        offered = None if tools is None else list(tools)
        if offered is None or len(offered) != len(set(offered)) or set(offered) != self.tools:
            said = "none" if not offered else f"{len(offered)}"
            return BudgetRefusal(
                BudgetCode.TOOLS,
                f"{where} offers {said} tools, not exactly the session's {sorted(self.tools)}",
            )
        return None

    def admit(
        self, request: CallRequest, worst: WorstCase | None, why: str | None
    ) -> Admission | BudgetRefusal:
        """An :class:`~ela.domain.Admission` for this call, or why it does not go out. ``worst`` is
        the worst case of this call to the reservation's model with the request's ``max_tokens`` —
        ``None`` when the request has no ``max_tokens`` to work it out with, refused as its
        ``max_tokens``. The reservation's model always has a price (M14.1c, ADR 0077). ``why`` is
        what the gate said with ``worst`` (:meth:`SpendingGate.choose`): the refusal of a call that
        does not fit carries it."""
        if not self.checked:
            return BudgetRefusal(
                BudgetCode.UNCHECKED, "a call before the tools of the start were checked"
            )
        refused = self._tools(request.tools, "the call")
        if refused is not None:
            return refused
        if request.model != self.reservation.model:
            return BudgetRefusal(
                BudgetCode.MODEL,
                f"the call asks for another model than {self.reservation.model}, the one the "
                "router chose and the question named",
            )
        max_tokens = request.max_tokens
        # ``worst`` is ``None`` exactly when the relay had no ``max_tokens`` of at least 1 to work
        # it out with — the first two conditions: the third is the type's, not another refusal.
        if (
            max_tokens is None
            or not 1 <= max_tokens <= self.reservation.output_tokens
            or worst is None
        ):
            return BudgetRefusal(
                BudgetCode.MAX_TOKENS,
                f"the call's max_tokens is not between 1 and the "
                f"{self.reservation.output_tokens} the session declared",
            )
        if request.cached:
            return BudgetRefusal(
                BudgetCode.CACHE,
                "the call asks for the cache, whose writes the worst case does not price",
            )
        if self.spent + self.flying + worst.amount > self.reservation.amount:
            said = (
                f"the call does not fit: spent {dollars(self.spent)} + in flight "
                f"{dollars(self.flying)} + its worst case {dollars(worst.amount)} > the session's "
                f"{dollars(self.reservation.amount)} {CURRENCY}"
            )
            return BudgetRefusal(BudgetCode.COST, _with(said, why))
        self.calls += 1
        admission = Admission(
            session=self.reservation.step_id,
            call=self.calls,
            model=self.reservation.model,
            max_tokens=max_tokens,
            worst=worst.amount,
            input_tokens=worst.input_tokens,
            request_bytes=request.request_bytes,
        )
        self.in_flight[admission.call] = admission
        return admission

    def settle(self, admission: Admission, usage: ProviderUsage | None) -> None:
        """Close one call with what it consumed. ``None``, or a usage with no cost after the
        network, is an unknown outcome: the worst case stays. A call settled twice, or after the
        session closed, changes nothing."""
        if self.in_flight.pop(admission.call, None) is None:
            return
        if usage is not None and not usage.sent:
            cost: Decimal | None = Decimal(0)
        else:
            cost = None if usage is None else usage.cost
        billed = 0 if usage is None or not usage.sent else _billed(usage)
        output = 0 if usage is None else usage.output_tokens
        self.settled.append(
            SettledCall(
                call=admission.call,
                model=admission.model,
                input_tokens=0 if usage is None else usage.input_tokens,
                output_tokens=output,
                request_bytes=admission.request_bytes,
                cost=cost,
                worst=admission.worst,
                written=admission.max_tokens if cost is None else output,
                minus_weighed=billed - admission.input_tokens if billed else None,
            )
        )

    def close(self) -> None:
        """The session is over: a call still in flight has no outcome, and counts its worst
        case."""
        for admission in list(self.in_flight.values()):
            self.settle(admission, None)

    def usage(self) -> ProviderUsage:
        """The usage of the whole session, which closes its reservation: the sum of the calls,
        those with an unknown outcome at their worst case (decision 11 (a)); nothing sent when no
        call went out."""
        calls = self.settled
        return ProviderUsage(
            input_tokens=sum(call.input_tokens for call in calls),
            output_tokens=sum(call.output_tokens for call in calls),
            cost=self.spent,
            currency=CURRENCY,
            sent=bool(calls),
            request_bytes=sum(call.request_bytes for call in calls) if calls else None,
        )

    @property
    def unknown(self) -> int:
        return sum(1 for call in self.settled if call.cost is None)

    @property
    def input_minus_bytes_max(self) -> int | None:
        """The most, over the calls, of input tokens minus the bytes of the body (decision 26): the
        number ADR 0057 §2's month of usage reads. ``None`` with no call."""
        known = [
            call.input_tokens - call.request_bytes
            for call in self.settled
            if call.cost is not None and call.input_tokens
        ]
        return max(known) if known else None
