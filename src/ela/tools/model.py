"""``model.complete`` (spec §29, MEDIUM): the capability that sends the user's content out.

The first tool of ELA that talks to something outside this machine, and the first that cannot be
run twice: a second call costs money, sends the user's content across the network a second time
(§57) and answers something else. So ``idempotent = False``, and the executor runs it under the
STARTED protocol of ADR 0021 §1.

The tool is thin on purpose. It validates its arguments again (§28: a tool never trusts its
caller), **asks the router where the call goes** (§25, ADR 0022), builds a
:class:`~ela.domain.ProviderRequest` — the vendor-independent shape of a request — hands it to
the provider the route named, and turns the :class:`~ela.domain.ProviderResult` back into an
:class:`~ela.tools.base.Outcome`. It still chooses **nothing**: the choice is the router's, and
what the tool adds is that the choice is now made by a policy instead of by whoever typed the
arguments (M7.3; until M7.2 it was the ``model_hint`` or the provider's own default).

Everything the tool does before the call is done **without touching the network**: a task type
the policy does not know, or a route whose providers are all unusable, is a failed outcome and
not a request — which is the whole reason the router reads a declared ``ProviderStatus`` instead
of trying (ADR 0020 §2, ADR 0022 §7).

A provider failure is a failed :class:`~ela.tools.base.Outcome` carrying the provider's **own**
code and its **own** ``retryable`` (ADR 0020 §7): a rate limit reaches the audit trail as
temporary and a rejected argument as final, because that distinction is the one §64 needs and
the tool is not entitled to flatten it. An answer with no text is the one failure this module
*names* rather than relays — :data:`~ela.ports.PROVIDER_NO_OUTPUT` — and it is named from the
shared vocabulary in ``ela.ports``, never from a constant of its own: a code outside the closed
vocabulary is what the vocabulary exists to forbid (review of M7.2).

What comes back from the model is the user's content. It goes in ``output["output"]``, which
lives in the execution result and in the private database, and in no audit event (§57, rule 23).

**The road to the network is one, and it is a base** (:class:`ModelTool`; M15.4, ADR 0088 §4): the
route, the worst case, the point where a stop is listened to and the call. A tool of ELA's that asks
a model something of its own — ``ela.tools.memory`` — says what to ask and what to do with the
answer, and cannot go round the rest.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Mapping
from typing import ClassVar, Final
from uuid import UUID

from ela.domain import (
    CapabilityId,
    ErrorMetadata,
    JsonMapping,
    JsonValue,
    ModelRoute,
    ProviderRequest,
    ProviderRequestId,
    ProviderResult,
)
from ela.ports import (
    ENVELOPE,
    PROVIDER_ERROR_CODES,
    PROVIDER_NO_OUTPUT,
    PROVIDER_UNAVAILABLE,
    PROVIDER_UNKNOWN_MODEL_HINT,
    ROUTING_ERROR_CODES,
    Clock,
    IdGenerator,
    ModelProvider,
    ModelRouterPort,
    NotFoundError,
    ProviderRegistryPort,
    RoutingError,
    StopPoint,
    TaskStop,
    WorstCases,
)
from ela.tools.base import ARGUMENTS_INVALID, Outcome, Tool

__all__ = [
    "MODEL_COMPLETE",
    "PROVIDER_REQUEST",
    "MODEL_TOOL_NAME",
    "ROUTING_ARGUMENTS",
    "ModelCompleteTool",
    "ModelTool",
    "placed",
    "routing_arguments",
]

MODEL_COMPLETE: Final = CapabilityId("model.complete")
MODEL_TOOL_NAME: Final = "model-complete"

TEXT_ARGUMENTS: Final = ("input", "purpose", "instructions", "task_type", "model_hint")
"""The arguments that must be strings when present; ``input`` must also be there."""

ROUTING_ARGUMENTS: Final = ("task_type", "model_hint")
"""The two arguments the route is computed from, and nothing else (ADR 0022 §2).

Named here, once, because two modules read them the same way: this tool before the call, and
``ModelCompleteVerifier`` afterwards when it recomputes the route it was supposed to take. Two
readings of "what did the caller ask for" that could drift apart would make
``model.routed_as_asked`` verify the verifier's opinion instead of the policy.
"""


def _text_arguments(arguments: JsonMapping) -> dict[str, str] | None:
    """The string arguments that are there, or ``None`` if one is not a string or ``input`` is
    missing. Checked here a second time after the Guardian's schema (§28)."""
    values: dict[str, str] = {}
    for key in TEXT_ARGUMENTS:
        given = arguments.get(key)
        if given is None:
            continue
        if not isinstance(given, str):
            return None
        values[key] = given
    return values if "input" in values else None


def routing_arguments(arguments: JsonMapping) -> tuple[str | None, str | None] | None:
    """``(task_type, model_hint)`` as strings, or ``None`` if either is present and not one.

    Absent is not invalid: both arguments are optional in the schema (ADR 0010 §5). Present and
    of the wrong type is invalid, and is refused here rather than passed to the router, which
    would then have to have an opinion about a type the Guardian already excluded (§28).
    """
    values: list[str | None] = []
    for key in ROUTING_ARGUMENTS:
        given = arguments.get(key)
        if given is not None and not isinstance(given, str):
            return None
        values.append(given)
    task_type, model_hint = values
    return task_type, model_hint


ROUTES_VARIABLE: Final = "ELA_MODEL_ROUTES"
DEFAULT_ROUTE_VARIABLE: Final = "ELA_MODEL_DEFAULT_ROUTE"
"""Where a route's profile is written: the two variables of the routing table (ADR 0022 §8). Named
here and not imported, because ``ela.tools`` does not import ``ela.routing`` (ADR 0022 §2)."""


def placed(error: ErrorMetadata, task_type: str | None, model_hint: str | None) -> ErrorMetadata:
    """``error`` with where its hint is written, when the provider says it names no model.

    The provider knows the hint and not where it came from; the tool knows both (M14.6b, decisions
    6 and 7). The router chose the step's ``model_hint`` when there was one, else the profile of
    the route of ``task_type``, else the profile of the default route (ADR 0022 §3) — and the
    message says which, after the provider's words. Same code, same ``retryable``, same
    ``tool_name``: nobody decides by reading the message (ADR 0023 §10). Every other error passes
    as it came.
    """
    if error.code != PROVIDER_UNKNOWN_MODEL_HINT:
        return error
    if model_hint:
        where = "it is the step's model_hint"
    elif task_type is not None:
        where = f"it is the profile of the route of task type {task_type!r} ({ROUTES_VARIABLE})"
    else:
        where = f"it is the profile of the default route ({DEFAULT_ROUTE_VARIABLE})"
    return error.model_copy(update={"message": f"{error.message}: {where}"})


QUOTED_REQUEST_ID: Final = UUID(int=0)
"""The id of the request a worst case is computed for: it is never sent, so it needs no id of its
own, and it takes none from the generator — a quote is not an event (M14.1)."""

PROVIDER_REQUEST: Final = "the request to the provider"
"""The point of no return of ``model.complete`` (M6.3c, ADR 0054 §3): the user's content leaves, and
the call is charged. Listened to before the first send; the provider's own retries come after it."""


class ModelTool(Tool):
    """A tool that asks a model, through the router and one provider (§25, §29).

    ``router`` and ``providers`` are held as data, like a clock: the tool does not know which
    vendor is behind a name, only the ports. It is the sole caller of ``complete`` in ELA
    (architecture rule 25), which is what makes "the user's content leaves this machine only
    under a decision of the Guardian" a property of the code and not of a habit.

    The registry is here and not inside the router because a :class:`~ela.domain.ModelRoute`
    names a provider rather than holding one: a decision that is data can be written into a
    result and recomputed by a verifier, which is what ``model.routed_as_asked`` needs.

    **What a subclass says**: what is asked (:meth:`_asks`, the arguments of a
    :class:`~ela.domain.ProviderRequest`), whether it may leave now (:meth:`_may_leave`) and what
    the answer is (:meth:`_told`). The request that is weighed and the one that leaves are built by
    the same function from the same arguments.
    """

    idempotent: ClassVar[bool] = False
    """A second call is charged, sends the user's content out again (§57) and answers something
    else. The executor runs this tool under the STARTED protocol of ADR 0021 §1."""
    relocatable: ClassVar[bool] = False
    audit_numbers: ClassVar[frozenset[str]] = frozenset()
    under_the_root: ClassVar[bool] = False

    def __init__(
        self,
        capability_id: CapabilityId,
        router: ModelRouterPort,
        providers: ProviderRegistryPort,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str,
    ) -> None:
        super().__init__(capability_id, clock, ids, name=name)
        self._router = router
        self._providers = providers

    @abstractmethod
    def _asks(self, arguments: JsonMapping) -> JsonMapping | Outcome:
        """What of the arguments goes in the request, in the form of :meth:`_prepared`; or why
        nothing can be asked."""

    def _may_leave(self, arguments: JsonMapping) -> Outcome | None:
        """Asked **after the point of no return and before the sending, with no ``await`` in
        between**: why it may not leave any more, or ``None``. Nothing to say by default."""
        return None

    @abstractmethod
    async def _told(
        self, arguments: JsonMapping, answered: ProviderResult, route: ModelRoute
    ) -> Outcome:
        """What the answer is worth."""

    async def _run(self, arguments: JsonMapping, stop: TaskStop) -> Outcome:
        """Validate, route, call. Only the last step leaves this machine.

        The order is not incidental: arguments that do not typecheck are refused before the
        router is asked anything, so a routing failure always means the arguments were fine and
        the *policy* said no.
        """
        prepared = self._prepared(self._asks(arguments), self._ids.new_uuid())
        if isinstance(prepared, Outcome):
            return prepared
        provider, request, route = prepared
        stop.listen(PROVIDER_REQUEST)
        refused = self._may_leave(arguments)
        if refused is not None:
            return refused
        return await self._told(arguments, await provider.complete(request), route)

    async def worst_case(self, arguments: JsonMapping) -> WorstCases | ErrorMetadata:
        """The most this call can cost: the steps of :meth:`_run` up to the network, then the
        provider's bound instead of its answer (M14.1, ADR 0057).

        A refusal on the way — arguments, route, provider — is an error with the code the run
        would fail with: a call that cannot be bounded is a call that is not made. A hint that
        names no model is refused here and only here — :meth:`_run` never meets one, because the
        gate asks this first (M14.6b) — and the refusal says where the hint is written.
        """
        asked = self._asks(arguments)
        prepared = self._prepared(asked, QUOTED_REQUEST_ID)
        if isinstance(prepared, Outcome):
            return ErrorMetadata(
                code=prepared.code or ARGUMENTS_INVALID,
                message=prepared.message,
                tool_name=self.name,
            )
        provider, request, _ = prepared
        bound = await provider.worst_case(request)
        routing = None if isinstance(asked, Outcome) else routing_arguments(asked)
        if isinstance(bound, ErrorMetadata) and routing is not None:
            return placed(bound, *routing)
        return bound

    def _prepared(
        self, asked: JsonMapping | Outcome, request_id: UUID
    ) -> tuple[ModelProvider, ProviderRequest, ModelRoute] | Outcome:
        """Everything before the network: the arguments, the route, the provider, the request —
        or the failed :class:`Outcome` of the first one that refuses."""
        if isinstance(asked, Outcome):
            return asked
        routing = routing_arguments(asked)
        texts = _text_arguments(asked)
        parameters = asked.get("parameters", {})
        if routing is None or texts is None or not isinstance(parameters, Mapping):
            return Outcome({}, ARGUMENTS_INVALID, "input must be a string; so must every other")
        try:
            route = self._router.route(*routing)
        except RoutingError as error:
            return Outcome({}, error.code, error.message)
        try:
            provider = self._providers.get(route.provider)
        except NotFoundError:
            return Outcome({}, PROVIDER_UNAVAILABLE, f"no provider named {route.provider!r}")
        return provider, self._request(texts, parameters, route, request_id), route

    def _request(
        self,
        texts: Mapping[str, str],
        parameters: JsonMapping,
        route: ModelRoute,
        request_id: UUID,
    ) -> ProviderRequest:
        """The arguments and the route as a :class:`~ela.domain.ProviderRequest`.

        ``parameters`` travels as it came — what a provider accepts in it is the provider's
        closed list (ADR 0020 §5), not this tool's business. ``model_hint`` is the **route's**
        profile: what goes out is what the router chose, which is the caller's hint when there
        was one and the table's profile when there was not (ADR 0022 §3). Without a ``purpose``,
        which the domain requires and the schema does not, it is the capability that asked:
        describing the *content* would be worse.
        """
        return ProviderRequest(
            id=ProviderRequestId(request_id),
            created_at=self._clock.now(),
            purpose=texts.get("purpose", self.capability_id),
            input=texts["input"],
            instructions=texts.get("instructions"),
            model_hint=route.profile,
            parameters=parameters,
        )

    @staticmethod
    def _outcome(answered: ProviderResult, route: ModelRoute) -> Outcome:
        """The provider's result as an outcome: its code, its ``retryable``, its usage, its route.

        The usage travels on **both** branches. A failed call still costs latency, and a refusal
        still costs tokens (ADR 0020 §9, outcome 7): an audit trail that recorded the cost only
        of the calls that worked would under-report exactly the calls worth looking at. So does
        the route: a fallback that ended in a failure is the fallback worth seeing.
        """
        provided: dict[str, JsonValue] = {
            "provider": answered.provider,
            "model": answered.model,
            "finish_reason": answered.finish_reason,
            "profile": route.profile,
            "skipped": list(route.skipped),
            "workspace": answered.workspace,
        }
        if answered.error is not None:
            return Outcome(
                provided,
                answered.error.code,
                answered.error.message,
                retryable=answered.error.retryable,
                usage=answered.usage,
            )
        if not answered.output:
            return Outcome(
                provided,
                PROVIDER_NO_OUTPUT,
                f"{answered.provider} answered {answered.model!r} with no text",
                usage=answered.usage,
            )
        return Outcome({**provided, "output": answered.output}, usage=answered.usage)


class ModelCompleteTool(ModelTool):
    """Completes ``input`` with a model: the arguments are the request, and the answer is the
    result."""

    error_codes: ClassVar[frozenset[str]] = (
        frozenset({ARGUMENTS_INVALID}) | PROVIDER_ERROR_CODES | ROUTING_ERROR_CODES
    )
    """Its own argument check, the whole shared vocabulary of ``ela.ports`` — including
    :data:`~ela.ports.PROVIDER_NO_OUTPUT`, which lives there and not here (review of M7.2) — and
    the routing codes, which are reported with the code the router raised."""
    output_keys: ClassVar[frozenset[str]] = frozenset(
        {"output", "provider", "model", "finish_reason", "profile", "skipped", "workspace"}
    )
    """``profile`` and ``skipped`` are the route the call took: which profile was asked for, and
    which providers were passed over because they were not usable. They live in the execution
    result — never in an audit event (§57, rule 23) — and they are what makes a fallback a thing
    somebody can see afterwards instead of a silent substitution (§33). ``workspace`` is where the
    provider says the call was billed (M14.1, review decision 12): the workspace that holds ELA's
    keys together, whose spend in the console is ELA's, and two machines whose answers name the same
    one are ELA's two keys. The second cap is the organization's monthly limit, over every key."""

    stop_point: ClassVar[StopPoint] = StopPoint(here=PROVIDER_REQUEST, on_a_node=ENVELOPE)

    def __init__(
        self,
        router: ModelRouterPort,
        providers: ProviderRegistryPort,
        clock: Clock,
        ids: IdGenerator,
        *,
        name: str = MODEL_TOOL_NAME,
    ) -> None:
        super().__init__(MODEL_COMPLETE, router, providers, clock, ids, name=name)

    def _asks(self, arguments: JsonMapping) -> JsonMapping:
        return arguments

    async def _told(
        self, arguments: JsonMapping, answered: ProviderResult, route: ModelRoute
    ) -> Outcome:
        return self._outcome(answered, route)
