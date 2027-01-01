"""``memory.learn`` and ``memory.supersede`` (M15.4, ADR 0088): what the person said goes to a
model, and what it answers becomes memories in their files; and each of them, with the older ones
near it, goes to another, that says which are not true any more.

**No word passes this module and stays.** What was said is in the process, behind
:class:`~ela.memory.Learning`, and a plan names it with an id: :class:`MemoryReferences` turns the
id into words just before the Guardian decides, and the executor hands them to the tool and writes
them nowhere. The answer goes to the memory as it came; what a result has is ids, numbers and codes.

**The yes of the person is looked at three times** (ADR 0088 §7): when the ids become words, right
before the sending — where nothing can be waited for —, and when the answer comes back. Each look is
the door's own, and not of this module: there is no method of it that does without.

The instructions, the profiles and the outputs are the ones that were measured
(``ela.memory.learning``) and they belong to the capability: the routing table is of who uses ELA,
and another model is not the one that was measured.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Mapping
from datetime import date
from typing import Any, ClassVar, Final

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    ExecutionResult,
    JsonMapping,
    JsonValue,
    ModelRoute,
    ProviderResult,
    ProviderUsage,
)
from ela.memory import Beside, Learning, MemoryRefused, Near, Presence, Presences, Refusal
from ela.memory.learning import (
    LEARN_TOKENS,
    OVER_NOW,
    OVER_TOKENS,
    SAID,
    over_text,
    said_text,
)
from ela.ports import (
    PROVIDER_ERROR_CODES,
    ROUTING_ERROR_CODES,
    Clock,
    IdGenerator,
    ModelRouterPort,
    ProviderRegistryPort,
    StopPoint,
    UnresolvedError,
    WorstCases,
)
from ela.tools.base import ARGUMENTS_INVALID, Outcome
from ela.tools.model import PROVIDER_REQUEST, ModelTool
from ela.tools.verify import COMMON_FAILURE_CODES, VERIFICATION_ARGUMENTS_INVALID, Verifier

__all__ = [
    "LEARN_PROFILE",
    "LEARN_TOOL_NAME",
    "LEARN_VERIFIER_NAME",
    "MEMORY_AS_MEASURED",
    "MEMORY_CODES",
    "MEMORY_LEARN",
    "MEMORY_NOT_AS_MEASURED",
    "MEMORY_NOT_WRITTEN",
    "MEMORY_SUPERSEDE",
    "MEMORY_UNREADABLE",
    "MEMORY_WRITTEN",
    "SUPERSEDE_PROFILE",
    "SUPERSEDE_TOOL_NAME",
    "SUPERSEDE_VERIFIER_NAME",
    "LearnTool",
    "LearnVerifier",
    "MemoryReferences",
    "MemoryTool",
    "MemoryVerifier",
    "SupersedeTool",
    "SupersedeVerifier",
]

MEMORY_LEARN: Final = CapabilityId("memory.learn")
LEARN_TOOL_NAME: Final = "memory-learn"
LEARN_VERIFIER_NAME: Final = "memory-learn-verifier"
LEARN_PROFILE: Final = "balanced"
MEMORY_SUPERSEDE: Final = CapabilityId("memory.supersede")
SUPERSEDE_TOOL_NAME: Final = "memory-supersede"
SUPERSEDE_VERIFIER_NAME: Final = "memory-supersede-verifier"
SUPERSEDE_PROFILE: Final = "extraction"

MEMORY_UNREADABLE: Final = "memory.unreadable"
"""The answer is cut, or is not the one object that was asked for: nothing is learned from it."""
MEMORY_CODES: Final[Mapping[Refusal, str]] = {one: f"memory.{one.value.lower()}" for one in Refusal}
"""Why the memory did not do it, as a result says it: a code, and never a word."""

MEMORY_WRITTEN: Final = "memory.written"
MEMORY_AS_MEASURED: Final = "memory.as_measured"
MEMORY_NOT_WRITTEN: Final = "memory.not_written"
MEMORY_NOT_AS_MEASURED: Final = "memory.not_as_measured"


class MemoryReferences:
    """Implements :class:`~ela.ports.References` for the capabilities of the memory."""

    def __init__(self, learning: Learning) -> None:
        self._learning = learning

    async def resolve(self, capability_id: CapabilityId, ids: JsonMapping) -> JsonMapping:
        """The words of ``ids``, as the tool receives them."""
        try:
            if capability_id == MEMORY_LEARN:
                said = await self._learning.said(str(ids["source"]))
                return {"source": said.id, "text": said.text, "day": said.day.isoformat()}
            if capability_id == MEMORY_SUPERSEDE:
                near = await self._learning.near(str(ids["memory"]))
                return _written(near.new) | {"older": [_written(one) for one in near.older]}
        except MemoryRefused as refused:
            raise UnresolvedError(MEMORY_CODES[refused.code], str(refused)) from None
        raise UnresolvedError(ARGUMENTS_INVALID, f"no words behind the ids of {capability_id}")


def _written(one: Beside) -> dict[str, JsonValue]:
    return {
        "memory": one.id,
        "phrase": one.phrase,
        "day": one.day.isoformat(),
        "seen": one.seen,
    }


def _read(given: Any) -> Beside:
    """What :func:`_written` wrote; :class:`ValueError` or :class:`TypeError` for anything else."""
    memory, phrase, day, seen = (given[one] for one in ("memory", "phrase", "day", "seen"))
    if not all(isinstance(one, str) for one in (memory, phrase, seen)):
        raise TypeError("the parts of a memory are strings")
    return Beside(memory, phrase, date.fromisoformat(day), seen)


class MemoryTool(ModelTool):
    """Asks a model something of the words of the person, and gives the answer to the memory."""

    error_codes: ClassVar[frozenset[str]] = (
        frozenset({ARGUMENTS_INVALID, MEMORY_UNREADABLE, *MEMORY_CODES.values()})
        | PROVIDER_ERROR_CODES
        | ROUTING_ERROR_CODES
    )
    output_keys: ClassVar[frozenset[str]] = frozenset(
        {
            "provider",
            "model",
            "finish_reason",
            "profile",
            "skipped",
            "workspace",
            "unlisted",
        }
    )
    """``unlisted`` is how many things in the answer were of none that it was given to choose from.
    **The answer is not in it**: who wants to know what ELA learned reads the files."""
    asked_of: ClassVar[str]
    """What a plan says of it: the one reference it has."""

    stop_point: ClassVar[StopPoint] = StopPoint(here=PROVIDER_REQUEST, on_a_node=None)
    """It never travels: what it is given is behind a door of this machine."""

    def __init__(
        self,
        capability_id: CapabilityId,
        learning: Learning,
        router: ModelRouterPort,
        providers: ProviderRegistryPort,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str,
    ) -> None:
        super().__init__(capability_id, router, providers, clock, ids, name=name)
        self._learning = learning

    @abstractmethod
    def _still(self, arguments: JsonMapping) -> None:
        """Nothing when these words may leave now; :class:`~ela.memory.MemoryRefused` if not."""

    @abstractmethod
    async def _keeps(
        self, arguments: JsonMapping, output: str, finish: str | None
    ) -> dict[str, JsonValue] | None:
        """What the memory did of the answer, without a word; ``None`` when nobody can read it."""

    def _may_leave(self, arguments: JsonMapping) -> Outcome | None:
        """The yes may have been taken back, and the words forgotten, since they were asked for.
        **Nothing was sent, and it says so**: the reservation closes at zero."""
        try:
            self._still(arguments)
        except MemoryRefused as refused:
            nothing = ProviderUsage(input_tokens=0, output_tokens=0, sent=False)
            return Outcome({}, MEMORY_CODES[refused.code], str(refused), usage=nothing)
        return None

    async def _told(
        self, arguments: JsonMapping, answered: ProviderResult, route: ModelRoute
    ) -> Outcome:
        """The answer goes to the memory whole, and none of it in the result: also where the
        memory says no, because what it was sent for is paid all the same."""
        found = self._outcome(answered, route)
        if not found.succeeded:
            return found
        provided = {name: one for name, one in found.output.items() if name != "output"}
        try:
            kept = await self._keeps(arguments, str(answered.output), answered.finish_reason)
        except MemoryRefused as refused:
            return Outcome(provided, MEMORY_CODES[refused.code], str(refused), usage=answered.usage)
        if kept is None:
            said = "the answer is not the one object that was asked for, or it was cut"
            return Outcome(provided, MEMORY_UNREADABLE, said, usage=answered.usage)
        return Outcome({**provided, **kept}, usage=answered.usage)

    async def weighs(self, one: str) -> WorstCases | ErrorMetadata:
        """The most it can cost to ask of ``one``; why, where there is nothing to weigh. For who
        walks the tasks of ELA's own (``ela.executive.errands``), and has only an id."""
        try:
            words = await MemoryReferences(self._learning).resolve(
                self.capability_id, {self.asked_of: one}
            )
        except UnresolvedError as gone:
            return ErrorMetadata(code=gone.code, message=gone.message, tool_name=self.name)
        return await self.worst_case(words)


class LearnTool(MemoryTool):
    """Asks a model what is worth remembering of what the person said, and has the memory write
    it."""

    output_keys: ClassVar[frozenset[str]] = MemoryTool.output_keys | {"born", "fallen"}
    """``born`` is ids, and ``fallen`` why each of the others is not a memory, one code for each."""
    asked_of: ClassVar[str] = "source"

    def __init__(
        self,
        learning: Learning,
        router: ModelRouterPort,
        providers: ProviderRegistryPort,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str = LEARN_TOOL_NAME,
    ) -> None:
        super().__init__(MEMORY_LEARN, learning, router, providers, clock, ids, name=name)

    def _asks(self, arguments: JsonMapping) -> JsonMapping | Outcome:
        text, day, source = (arguments.get(one) for one in ("text", "day", "source"))
        if not (isinstance(text, str) and isinstance(day, str) and isinstance(source, str)):
            return Outcome({}, ARGUMENTS_INVALID, "source, text and day must be strings")
        try:
            asked = said_text(date.fromisoformat(day), text)
        except ValueError:
            return Outcome({}, ARGUMENTS_INVALID, "day must be a day of the calendar")
        return {
            "input": asked,
            "instructions": SAID,
            "model_hint": LEARN_PROFILE,
            "parameters": {"max_output_tokens": LEARN_TOKENS},
        }

    def _still(self, arguments: JsonMapping) -> None:
        self._learning.still(str(arguments["source"]))

    async def _keeps(
        self, arguments: JsonMapping, output: str, finish: str | None
    ) -> dict[str, JsonValue] | None:
        learnt = await self._learning.learns(str(arguments["source"]), output, finish)
        if learnt is None:
            return None
        return {
            "born": list(learnt.born),
            "fallen": [one.value for one in learnt.fallen],
            "unlisted": learnt.unlisted,
        }

    async def loses(self, source: str) -> None:
        """Nobody will learn from ``source`` any more."""
        await self._learning.loses(source)


class SupersedeTool(MemoryTool):
    """Asks a model which of the older memories near a new one are not true any more, and has the
    memory set them aside. The answer is numbers: one that is of none of them does nothing."""

    output_keys: ClassVar[frozenset[str]] = MemoryTool.output_keys | {"over", "changed"}
    """``over`` is ids, and ``changed`` how many the model named and are not what they were any
    more: they stay as they are."""
    asked_of: ClassVar[str] = "memory"

    def __init__(
        self,
        learning: Learning,
        router: ModelRouterPort,
        providers: ProviderRegistryPort,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str = SUPERSEDE_TOOL_NAME,
    ) -> None:
        super().__init__(MEMORY_SUPERSEDE, learning, router, providers, clock, ids, name=name)

    @staticmethod
    def _near(arguments: JsonMapping) -> Near:
        older: Any = arguments["older"]
        return Near(_read(arguments), tuple(_read(one) for one in older))

    def _asks(self, arguments: JsonMapping) -> JsonMapping | Outcome:
        try:
            near = self._near(arguments)
        except (KeyError, TypeError, ValueError):
            return Outcome({}, ARGUMENTS_INVALID, "a memory and the older ones, and nothing else")
        older = [(one.day, one.phrase) for one in near.older]
        return {
            "input": over_text(near.new.day, near.new.phrase, older),
            "instructions": OVER_NOW,
            "model_hint": SUPERSEDE_PROFILE,
            "parameters": {"max_output_tokens": OVER_TOKENS},
        }

    def _still(self, arguments: JsonMapping) -> None:
        near = self._near(arguments)
        self._learning.stand({one.id: one.seen for one in (near.new, *near.older)})

    async def _keeps(
        self, arguments: JsonMapping, output: str, finish: str | None
    ) -> dict[str, JsonValue] | None:
        near = self._near(arguments)
        older = [(one.id, one.seen) for one in near.older]
        taken = await self._learning.takes_over((near.new.id, near.new.seen), older, output, finish)
        if taken is None:
            return None
        return {"over": list(taken.over), "unlisted": taken.unlisted, "changed": taken.changed}


class MemoryVerifier(Verifier):
    """What the result says of the memories is so, and the call was the one that was measured.

    **It never says that a memory is true.** It asks the memory one thing, of an id, and is
    answered with no word of it; and it asks without the yes of the person, because one that is
    taken back between the writing and here did not undo what was written.
    """

    profile: ClassVar[str]
    says: ClassVar[str]
    """Where in the result the ids are."""
    never: ClassVar[Presence]
    """What none of them can be, if the result is true."""

    under_the_root: ClassVar[bool] = False
    reads_the_machine: ClassVar[bool] = True
    """The memory is a folder of this machine."""
    conditions: ClassVar[frozenset[str]] = frozenset({MEMORY_WRITTEN, MEMORY_AS_MEASURED})
    failure_codes: ClassVar[frozenset[str]] = COMMON_FAILURE_CODES | {
        MEMORY_NOT_WRITTEN,
        MEMORY_NOT_AS_MEASURED,
    }

    def __init__(self, capability_id: CapabilityId, presences: Presences, *, name: str) -> None:
        super().__init__(capability_id, name=name)
        self._presences = presences

    async def _check(
        self, condition: str, arguments: JsonMapping, result: ExecutionResult
    ) -> ErrorMetadata | None:
        if condition == MEMORY_AS_MEASURED:
            if result.output.get("profile") == self.profile:
                return None
            return self._failure(
                condition,
                MEMORY_NOT_AS_MEASURED,
                f"it did not go to the profile that was measured, {self.profile}",
                retryable=False,
            )
        ids = result.output.get(self.says)
        if not isinstance(ids, list | tuple) or not all(isinstance(one, str) for one in ids):
            said = f"{self.says} must be ids"
            return self._failure(condition, VERIFICATION_ARGUMENTS_INVALID, said, retryable=False)
        wrong = [one for one in ids if await self._presences.of(str(one)) is self.never]
        if not wrong:
            return None
        return self._failure(
            condition,
            MEMORY_NOT_WRITTEN,
            f"{len(wrong)} of the {len(ids)} memories in {self.says}: {self.never} in the memory",
            retryable=False,
        )


class LearnVerifier(MemoryVerifier):
    """Every memory the result says was born is there, or was."""

    profile: ClassVar[str] = LEARN_PROFILE
    says: ClassVar[str] = "born"
    never: ClassVar[Presence] = Presence.NEVER

    def __init__(self, presences: Presences, *, name: str = LEARN_VERIFIER_NAME) -> None:
        super().__init__(MEMORY_LEARN, presences, name=name)


class SupersedeVerifier(MemoryVerifier):
    """No memory the result says is over is in use."""

    profile: ClassVar[str] = SUPERSEDE_PROFILE
    says: ClassVar[str] = "over"
    never: ClassVar[Presence] = Presence.THERE

    def __init__(self, presences: Presences, *, name: str = SUPERSEDE_VERIFIER_NAME) -> None:
        super().__init__(MEMORY_SUPERSEDE, presences, name=name)
