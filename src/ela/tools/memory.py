"""``memory.learn`` (M15.4, ADR 0088): what the person said goes to a model, and what it answers
becomes memories in their files.

**No word passes this module and stays.** What was said is in the process, behind
:class:`~ela.memory.Learning`, and a plan names it with an id: :class:`MemoryReferences` turns the
id into words just before the Guardian decides, and the executor hands them to this tool and writes
them nowhere. The answer goes to the memory as it came; what a result has is ids, numbers and codes.

**The yes of the person is looked at three times** (ADR 0088 §7): when the ids become words, right
before the sending — where nothing can be waited for —, and when the answer comes back. Each look is
the door's own, and not of this module: there is no method of it that does without.

The instructions, the profile and the output are the ones that were measured
(``ela.memory.learning``) and they belong to the capability: the routing table is of who uses ELA,
and another model is not the one that was measured.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import ClassVar, Final

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    ExecutionResult,
    JsonMapping,
    ModelRoute,
    ProviderResult,
    ProviderUsage,
)
from ela.memory import Learning, MemoryRefused, Presence, Presences, Refusal
from ela.memory.learning import LEARN_TOKENS, SAID, said_text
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
    "MEMORY_UNREADABLE",
    "MEMORY_WRITTEN",
    "LearnTool",
    "LearnVerifier",
    "MemoryReferences",
]

MEMORY_LEARN: Final = CapabilityId("memory.learn")
LEARN_TOOL_NAME: Final = "memory-learn"
LEARN_VERIFIER_NAME: Final = "memory-learn-verifier"
LEARN_PROFILE: Final = "balanced"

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
        if capability_id != MEMORY_LEARN:
            raise UnresolvedError(ARGUMENTS_INVALID, f"no words behind the ids of {capability_id}")
        try:
            said = await self._learning.said(str(ids["source"]))
        except MemoryRefused as refused:
            raise UnresolvedError(MEMORY_CODES[refused.code], str(refused)) from None
        return {"source": said.id, "text": said.text, "day": said.day.isoformat()}


class LearnTool(ModelTool):
    """Asks a model what is worth remembering of what the person said, and has the memory write
    it."""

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
            "born",
            "fallen",
            "unlisted",
        }
    )
    """``born`` is ids, ``fallen`` why each of the others is not a memory, one code for each, and
    ``unlisted`` how many were said to fill something that is not there. **The answer is not in
    it**: who wants to know what ELA learned reads the files."""

    stop_point: ClassVar[StopPoint] = StopPoint(here=PROVIDER_REQUEST, on_a_node=None)
    """It never travels: what it is given is behind a door of this machine."""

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
        super().__init__(MEMORY_LEARN, router, providers, clock, ids, name=name)
        self._learning = learning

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

    def _may_leave(self, arguments: JsonMapping) -> Outcome | None:
        """The yes may have been taken back, and the source thrown away, since the words were asked
        for. **Nothing was sent, and it says so**: the reservation closes at zero."""
        try:
            self._learning.still(str(arguments["source"]))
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
            learnt = await self._learning.learns(
                str(arguments["source"]), str(answered.output), answered.finish_reason
            )
        except MemoryRefused as refused:
            return Outcome(provided, MEMORY_CODES[refused.code], str(refused), usage=answered.usage)
        if learnt is None:
            said = "the answer is not the one object that was asked for, or it was cut"
            return Outcome(provided, MEMORY_UNREADABLE, said, usage=answered.usage)
        return Outcome(
            {
                **provided,
                "born": list(learnt.born),
                "fallen": [one.value for one in learnt.fallen],
                "unlisted": learnt.unlisted,
            },
            usage=answered.usage,
        )

    # For who walks the tasks of ELA's own (``ela.executive.errands``), and has only an id --------

    async def weighs(self, source: str) -> WorstCases | ErrorMetadata:
        """The most it can cost to learn from ``source``; why, where there is nothing to weigh."""
        try:
            words = await MemoryReferences(self._learning).resolve(MEMORY_LEARN, {"source": source})
        except UnresolvedError as gone:
            return ErrorMetadata(code=gone.code, message=gone.message, tool_name=self.name)
        return await self.worst_case(words)

    async def loses(self, source: str) -> None:
        """Nobody will learn from ``source`` any more."""
        await self._learning.loses(source)


class LearnVerifier(Verifier):
    """Every memory the result says was born is there, and the call was the one that was measured.

    **It never says that a memory is true.** It asks the memory one thing, of an id, and is
    answered with no word of it; and it asks without the yes of the person, because one that is
    taken back between the birth and here did not undo what was learned.
    """

    under_the_root: ClassVar[bool] = False
    reads_the_machine: ClassVar[bool] = True
    """The memory is a folder of this machine."""
    conditions: ClassVar[frozenset[str]] = frozenset({MEMORY_WRITTEN, MEMORY_AS_MEASURED})
    failure_codes: ClassVar[frozenset[str]] = COMMON_FAILURE_CODES | {
        MEMORY_NOT_WRITTEN,
        MEMORY_NOT_AS_MEASURED,
    }

    def __init__(self, presences: Presences, *, name: str = LEARN_VERIFIER_NAME) -> None:
        super().__init__(MEMORY_LEARN, name=name)
        self._presences = presences

    async def _check(
        self, condition: str, arguments: JsonMapping, result: ExecutionResult
    ) -> ErrorMetadata | None:
        if condition == MEMORY_AS_MEASURED:
            if result.output.get("profile") == LEARN_PROFILE:
                return None
            return self._failure(
                condition,
                MEMORY_NOT_AS_MEASURED,
                f"it did not go to the profile that was measured, {LEARN_PROFILE}",
                retryable=False,
            )
        born = result.output.get("born")
        if not isinstance(born, list | tuple) or not all(isinstance(one, str) for one in born):
            return self._failure(
                condition, VERIFICATION_ARGUMENTS_INVALID, "born must be ids", retryable=False
            )
        gone = [one for one in born if await self._presences.of(str(one)) is Presence.NEVER]
        if not gone:
            return None
        return self._failure(
            condition,
            MEMORY_NOT_WRITTEN,
            f"{len(gone)} of the {len(born)} memories it says were born are not in the memory",
            retryable=False,
        )
