"""The capability catalogue (spec §28, §29; ADR 0010, M4.1).

A capability is a specification the Guardian reasons about; a tool is its implementation
(§28). This module holds the specifications: a :class:`CapabilityRegistry` that validates and
freezes them when it is built, :func:`validate_arguments` that checks a call's arguments
against a capability's JSON Schema, :func:`catalogue_v01` — the three capabilities of §29 and
nothing else — and :func:`production_catalogue`, which is those plus what the phases after v0.1
added. The two names answer different questions and both stay (ADR 0029 §13).

Two properties of the registry are security properties, not conveniences:

* **Immutable after construction.** There is no ``register``: what ELA may do is decided when
  the registry is built, and nothing that runs later — a planner, a provider's answer, a tool —
  can widen it.
* **Bounded risk.** A specification above :data:`MAX_RISK` never enters. Until M13.1 the cap was
  MEDIUM (§29: "le capability HIGH e CRITICAL non vengono introdotte in produzione nella prima
  versione"); since M13.1 it is HIGH, revised in the open by ADR 0045, and a HIGH asks at every
  use. The Guardian denies CRITICAL anyway (M4.2); the catalogue makes sure the question never
  arises.

The JSON Schema draft is 2020-12 and the validator is ``jsonschema`` (ADR 0010 §4): a
hand-written validator for "the subset we use" is exactly the security-critical code this
project does not want to own. No ``$ref`` is ever resolved over the network — the validator is
built without a resolver, so a remote reference is an error, not a fetch.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any, Final
from uuid import UUID

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from ela.domain import (
    PHRASE_CHARS,
    REPOSITORY_PATTERN,
    SOURCE_CHARS,
    CapabilityId,
    CapabilitySpec,
    Covered,
    JsonValue,
    PolicyTerms,
    PolicyWords,
    ProjectId,
    RiskLevel,
    SensorName,
)
from ela.permissions.errors import (
    CapabilityNotFound,
    InvalidArgumentsError,
    InvalidCapabilityError,
    RiskNotAllowedError,
)
from ela.permissions.rows import no_policy_for, no_session_covers, no_session_of
from ela.ports import CONTINUES, AlreadyExistsError

__all__ = [
    "ACCOUNTS_INTRODUCED_AT",
    "BROWSER_ACT",
    "BROWSER_ACT_AS_YOU",
    "BROWSER_DOWNLOAD",
    "BROWSER_DOWNLOAD_AS_YOU",
    "BROWSER_GUIDED",
    "BROWSER_GUIDED_AS_YOU",
    "BROWSER_INTRODUCED_AT",
    "BROWSER_LOGIN",
    "BROWSER_READ",
    "BROWSER_READ_AS_YOU",
    "BROWSER_UPLOAD",
    "BROWSER_UPLOAD_AS_YOU",
    "CORE_ECHO",
    "COST_PATTERN",
    "CapabilityRegistry",
    "DECLARES_AN_EMPTY_SCOPE",
    "DEFAULT_NOTES_SCOPE",
    "ENTRY_MAX_LENGTH",
    "EXPECT_MAX_LENGTH",
    "FILES_INTRODUCED_AT",
    "FILLS_MAX",
    "FS_READ",
    "FS_WRITE",
    "GITHUB_CHECKS",
    "GITHUB_INTRODUCED_AT",
    "GITHUB_PULL_REQUEST",
    "GITHUB_PUSH",
    "GUIDED_INTRODUCED_AT",
    "GUIDED_ROUTE",
    "ID_PATTERNS",
    "LOOKS_MAX",
    "LOOKS_MIN",
    "MAX_LISTEN_SECONDS",
    "MAX_RISK",
    "LEARNING_INTRODUCED_AT",
    "MEMORY_LEARN",
    "MEMORY_SUPERSEDE",
    "MEMORY_PATTERN",
    "MODEL_COMPLETE",
    "PATH_MAX_LENGTH",
    "PATH_PATTERN",
    "PERCEPTION_CAPTURE_SCREEN",
    "PERCEPTION_LISTEN",
    "PERCEPTION_READ_SCREEN_TEXT",
    "PHASE_10_INTRODUCED_AT",
    "PHASE_13_INTRODUCED_AT",
    "PROJECTS_INTRODUCED_AT",
    "PROJECT_CHECK",
    "PROJECT_PLAN",
    "PROJECT_WORK",
    "SCHEMA_VALIDATOR",
    "SECONDS_MAX",
    "SECONDS_MIN",
    "SELECTOR_MAX_LENGTH",
    "SITE_PATTERN",
    "TERMINAL_RUN",
    "UNDECLARED_FS_SCOPE",
    "UNDECLARED_FS_SCOPES",
    "UNDECLARED_MODEL",
    "UNDECLARED_PROGRAMS",
    "UNDECLARED_SITES",
    "UUID_PATTERN",
    "V01_INTRODUCED_AT",
    "VALUE_MAX_LENGTH",
    "WORKSPACE_WRITE_NOTE",
    "are_references",
    "browser_act",
    "browser_act_as_you",
    "browser_download",
    "browser_download_as_you",
    "browser_guided",
    "browser_guided_as_you",
    "browser_login",
    "browser_read",
    "browser_read_as_you",
    "browser_upload",
    "browser_upload_as_you",
    "catalogue_v01",
    "check_capability",
    "core_echo",
    "folders",
    "fs_read",
    "fs_write",
    "github_checks",
    "github_place",
    "github_pull_request",
    "github_push",
    "is_valid_scope_entry",
    "is_valid_value",
    "memory_learn",
    "model_complete",
    "of_github_place",
    "perception_capture_screen",
    "perception_read_screen_text",
    "production_catalogue",
    "project_check",
    "project_plan",
    "project_work",
    "terminal_run",
    "validate_arguments",
    "workspace_write_note",
]

MAX_RISK: Final = RiskLevel.HIGH
"""The highest risk a specification may carry (§29, revised openly by ADR 0045).

It was ``MEDIUM`` until M13.1, because §29 said HIGH and CRITICAL were not introduced in
production "nella prima versione". v0.1 was tagged on 2026-09-07 and this work stands outside it,
so the cap moves — **in the same milestone that opens the HIGH row of the policy**, never before
it (ADR 0026 §7: a capability the Guardian would deny anyway is not a capability).

``CRITICAL`` stays above the cap, and the day it has a use it moves the same way: in the open,
with the row that admits it.
"""

SCHEMA_VALIDATOR: Final = Draft202012Validator
"""The JSON Schema draft every ``input_schema`` is read as."""

FORBIDDEN_SCOPE_PARTS: Final[frozenset[str]] = frozenset({"", ".", ".."})
"""Path segments a scope entry may not contain: empty (``a//b``, leading or trailing ``/``),
current and parent directory."""


def _plain(value: Any) -> Any:
    """Frozen JSON (``MappingProxyType``, tuples) back to plain ``dict``/``list``.

    ``jsonschema`` types an "object" as ``dict`` and an "array" as ``list``; the domain keeps
    its payloads frozen (ADR 0003). The copy is local to one validation and never escapes.
    """
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    return value


def is_valid_scope_entry(entry: str) -> bool:
    """Whether ``entry`` is a relative POSIX path with no empty, ``.`` or ``..`` segment.

    ``workspace/notes`` is; ``/workspace``, ``workspace/``, ``./notes``, ``a/../b`` and anything
    with a backslash are not. The same syntax will be applied to a call's targets when the
    Guardian compares them with the scope (M4.2).
    """
    if "\\" in entry:
        return False
    return not any(part in FORBIDDEN_SCOPE_PARTS for part in entry.split("/"))


PROMPTABLE_TYPES: Final = ("string", "integer")
"""The JSON types a ``prompt_argument`` may have (M10.2, ADR 0029 §6; M11.2 dec. G2).

An allow-list rather than "anything", because the point of the mechanism is a question a person
can read: an object or an array rendered into a sentence is not a question, it is a dump. And
deliberately without ``number`` or ``boolean`` until something needs them — a type admitted before
it has a caller is a door with nobody behind it (ADR 0026 §7)."""


def _promptable() -> str:
    return " or ".join(PROMPTABLE_TYPES)


def check_capability(spec: CapabilitySpec) -> None:
    """Refuse a specification the catalogue must not hold; return ``None`` if it may.

    In order: risk within :data:`MAX_RISK` (:class:`RiskNotAllowedError`); ``input_schema`` a
    valid schema of the draft; every scope entry well-formed; every scoped argument a ``string``
    property of the schema; scope and scoped arguments both present or both absent — a scope
    that constrains no argument, or a scoped argument with no scope, is a doubt (§33), except for
    a capability in :data:`DECLARES_AN_EMPTY_SCOPE`, whose empty scope is an answer; every
    prompt argument a property of a type in :data:`PROMPTABLE_TYPES` **and required**; and, for a
    capability whose plan carries ids in place of words, :func:`_check_references`. Each of these
    but the risk is an :class:`InvalidCapabilityError` naming the capability and the reason.

    Why a prompt argument must be required (M10.2, ADR 0029 §6): its value goes into the question
    the user is asked, and a question that may be missing half its words is not a question. §30
    is about exactly this — a "yes" out of context authorises nothing — so a capability that
    declared an optional argument here would be building a defence that sometimes says nothing.

    Why the types are an allow-list and not just ``string`` (M11.2 dec. G2): a microphone is
    opened **for a number of seconds**, and how long it stays open is half of what is being
    approved — an approval that does not name it is not informed. What the narrow rule was
    protecting is untouched: the default is still empty, and what must never appear is the user's
    *content* (``model.complete``'s ``input``, the words ELA is about to say). An integer is not
    content, so admitting one widens the question without widening what can leak into a stored
    ``Approval``.
    """
    if spec.risk > MAX_RISK:
        raise RiskNotAllowedError(spec.id, spec.risk, MAX_RISK)
    schema = _checked(spec, "input_schema", spec.input_schema)
    for entry in spec.scope:
        if not is_valid_scope_entry(entry):
            raise InvalidCapabilityError(
                spec.id, f"scope entry {entry!r} is not a relative path without '.' or '..'"
            )
    properties = schema.get("properties", {})
    for name in spec.scoped_arguments:
        if not _is_text_or_texts(properties.get(name)):
            raise InvalidCapabilityError(
                spec.id,
                f"scoped argument {name!r} is not a string or an array of strings property of "
                "input_schema",
            )
    declared_empty = spec.id in DECLARES_AN_EMPTY_SCOPE and not spec.scope
    if bool(spec.scope) != bool(spec.scoped_arguments) and not declared_empty:
        raise InvalidCapabilityError(
            spec.id, "scope and scoped_arguments must be both present or both absent"
        )
    required = schema.get("required", [])
    if spec.references:
        _check_references(spec)
    for name in spec.prompt_arguments:
        declared = properties.get(name)
        if not isinstance(declared, dict) or declared.get("type") not in PROMPTABLE_TYPES:
            raise InvalidCapabilityError(
                spec.id,
                f"prompt argument {name!r} is not a {_promptable()} property of input_schema",
            )
        if name not in required:
            raise InvalidCapabilityError(
                spec.id, f"prompt argument {name!r} is not required by input_schema"
            )
    if spec.policy_terms is not None:
        _check_policy_terms(spec, spec.policy_terms, properties, required)
    elif spec.policy_words is not None:
        raise InvalidCapabilityError(
            spec.id, "policy words without policy terms describe a policy nobody can create"
        )


def _check_references(spec: CapabilitySpec) -> None:
    """Refuse a capability whose ids become words (M15.4, ADR 0088 §2) and that could let one of
    those words out on the way, or that a person could be asked about.

    What the plan carries is ids and nothing else: each a required string with one of the
    :data:`ID_PATTERNS`, and nothing beside them. And none of the ways by which an argument ends in
    a question, in a target, in a policy or in a grant: what is kept there is where a word stays.
    """
    patterns = {
        name: one.get("pattern") if isinstance(one, dict) else None
        for name, one in _checked(spec, "references", spec.references).get("properties", {}).items()
    }
    only_ids = {
        "type": "object",
        "properties": {name: {"type": "string", "pattern": one} for name, one in patterns.items()},
        "required": [*patterns],
        "additionalProperties": False,
    }
    ids = bool(patterns) and {*patterns.values()} <= ID_PATTERNS
    if not ids or _plain(spec.references) != only_ids:
        raise InvalidCapabilityError(
            spec.id, "references are ids: required strings with the form of one, and nothing else"
        )
    ways = {
        "scoped arguments": spec.scoped_arguments,
        "prompt arguments": spec.prompt_arguments,
        "policy terms": spec.policy_terms,
        "a cover of its sessions": spec.covers,
        "a sensor": spec.activates_sensor,
        "an authorization": spec.requires_authorization,
        f"a {spec.risk.value} risk": spec.risk is not RiskLevel.LOW,
    }
    found = [name for name, there in ways.items() if there]
    if found:
        raise InvalidCapabilityError(
            spec.id, f"a capability with references may not have {' or '.join(found)}"
        )


def _checked(spec: CapabilitySpec, name: str, declared: Mapping[str, Any]) -> dict[str, Any]:
    """``declared`` as plain JSON, once it is a valid schema of the draft."""
    schema: dict[str, Any] = _plain(declared)
    try:
        SCHEMA_VALIDATOR.check_schema(schema)
    except SchemaError as error:
        raise InvalidCapabilityError(
            spec.id, f"{name} is not a valid JSON Schema: {error.message}"
        ) from error
    return schema


def _check_policy_terms(
    spec: CapabilitySpec,
    terms: PolicyTerms,
    properties: Mapping[str, Any],
    required: Sequence[str],
) -> None:
    """Refuse a declaration of ``policy_terms`` that would admit policies nobody could create, or
    that would cover what they should not (M13.12, ADR 0062; decisions 1 and 2; M13.14, ADR 0068).

    Where no policy can cover — the same reason the birth gives, :func:`no_policy_for`: a program
    launched by the plan, a row that does not ask, a row that denies —; on a capability without a
    scope, or whose scoped arguments are some lists and some single values; with an argument of
    the schema in no class, in two, or a name the schema does not have — **the closed world that
    lets an old policy stop covering by itself the day the schema grows** —; with a limit that is
    not a required number — an ``integer``, or a ``string`` with ELA's pattern of an amount of
    money —, or an ``integer`` without its ``minimum`` and ``maximum``, which the form of a policy
    shows (decision 25 of the review of the summary); with an uncovered argument a call must carry;
    for a capability whose scope is a list, with a required free argument that is not a ``string``,
    which the prospect could not fill; and on a ``HIGH`` without
    :attr:`CapabilitySpec.policy_words`, whose preview could not say what ELA will do without
    asking.

    **Since M13.14** a declaration with no limit is a policy (ADR 0068): what bounds it is its
    scope, its end, and the uses if the user sets them; and a scoped argument may be one value, a
    target per call, whose «partirebbe» is asked of the tool place by place.
    """
    refusal = no_policy_for(spec)
    if refusal is not None:
        raise InvalidCapabilityError(spec.id, refusal)
    if not spec.scoped_arguments:
        raise InvalidCapabilityError(spec.id, "a policy needs a scope, and this has none")
    lists = {dict(properties[name]).get("type") == "array" for name in spec.scoped_arguments}
    if len(lists) > 1:
        raise InvalidCapabilityError(
            spec.id,
            "the scoped arguments of a capability with policy terms are all lists or all one value",
        )
    if len(spec.scoped_arguments) > 1 and lists == {False}:
        # A policy of such a one names a value for each (M14.7, ADR 0085 §2), and it is the shape
        # that says which is whose.
        shapeless = [one for one in spec.scoped_arguments if "pattern" not in dict(properties[one])]
        if shapeless:
            raise InvalidCapabilityError(
                spec.id, f"scoped arguments with no pattern cannot be told apart: {shapeless}"
            )
    by_value = () if terms.by_value is None else (terms.by_value,)
    classes = (*terms.limits, *terms.uncovered, *terms.free, *spec.scoped_arguments, *by_value)
    unclassified = sorted(set(properties) - set(classes))
    twice = sorted({name for name in classes if classes.count(name) > 1})
    unknown = sorted(set(classes) - set(properties))
    if unclassified or twice or unknown:
        raise InvalidCapabilityError(
            spec.id,
            f"policy terms must put every argument in one class: unclassified {unclassified}, "
            f"in two {twice}, not in the schema {unknown}",
        )
    for name in terms.limits:
        declared = dict(properties[name])
        integer = declared.get("type") == "integer"
        money = declared.get("type") == "string" and declared.get("pattern") == COST_PATTERN
        if name not in required or not (integer or money):
            raise InvalidCapabilityError(
                spec.id, f"the limit {name!r} is not a required integer or amount of money"
            )
        if integer and not {"minimum", "maximum"} <= set(declared):
            raise InvalidCapabilityError(
                spec.id, f"the integer limit {name!r} has no minimum and maximum in its schema"
            )
    for name in terms.uncovered:
        if name in required:
            raise InvalidCapabilityError(
                spec.id, f"the uncovered argument {name!r} is required: no policy could cover"
            )
    if lists == {True}:
        for name in terms.free:
            if name in required and dict(properties[name]).get("type") != "string":
                raise InvalidCapabilityError(
                    spec.id, f"the free argument {name!r} is required and not a string"
                )
    if spec.risk >= RiskLevel.HIGH and spec.policy_words is None:
        raise InvalidCapabilityError(
            spec.id,
            "a HIGH that declares policy terms says what it does and where it goes: policy_words",
        )
    if terms.by_value is not None:
        if dict(properties[terms.by_value]).get("type") != "string":
            raise InvalidCapabilityError(
                spec.id, f"the argument named by value, {terms.by_value!r}, is not a string"
            )
        if lists == {True}:
            raise InvalidCapabilityError(
                spec.id,
                "a capability whose scope is a list names nothing by value: its «partirebbe» is "
                "one call",
            )
    together = None if spec.policy_words is None else spec.policy_words.together
    if (terms.by_value is None) is not (together is None):
        raise InvalidCapabilityError(
            spec.id,
            "a policy that names an argument by value says the product it covers, and only then: "
            "policy_words.together",
        )


def _is_text_or_texts(declared: object) -> bool:
    """A scoped argument is a ``string``, or since M14.3 an ``array`` of them (ADR 0060): a guided
    session's sites, each a target of its own (``ela.permissions.scope``)."""
    if not isinstance(declared, dict):
        return False
    if declared.get("type") == "string":
        return True
    items = declared.get("items")
    return (
        declared.get("type") == "array"
        and isinstance(items, dict)
        and items.get("type") == "string"
    )


def validate_arguments(spec: CapabilitySpec, arguments: Mapping[str, object]) -> None:
    """Refuse ``arguments`` that do not satisfy ``spec.input_schema``; return ``None`` if they do.

    Every violation is collected, not only the first, and reported as ``<json path>: <message>``
    in path order (:class:`InvalidArgumentsError`). Pure: no I/O, no state. The Guardian runs
    this on the *registered* specification before any other check (M4.2).
    """
    validator = SCHEMA_VALIDATOR(_plain(spec.input_schema))
    errors = sorted(validator.iter_errors(_plain(arguments)), key=lambda e: e.json_path)
    if errors:
        raise InvalidArgumentsError(
            spec.id, tuple(f"{error.json_path}: {error.message}" for error in errors)
        )


def are_references(spec: CapabilitySpec, ids: Mapping[str, object]) -> bool:
    """Whether ``ids`` are what a plan may write for ``spec``, whose words are somewhere else
    (M15.4, ADR 0088 §2)."""
    return bool(SCHEMA_VALIDATOR(_plain(spec.references)).is_valid(_plain(ids)))


def is_valid_value(schema: Mapping[str, object], value: object) -> bool:
    """Whether ``value`` satisfies one property's ``schema`` — the limit of a policy against its
    argument's schema (M13.12, decision 3b). Pure, with the draft every schema is read as."""
    return bool(SCHEMA_VALIDATOR(_plain(schema)).is_valid(_plain(value)))


def _no_cover(spec: CapabilitySpec, catalogue: Mapping[CapabilityId, CapabilitySpec]) -> str | None:
    """Why the catalogue refuses what ``spec`` declares its sessions cover, or ``None`` (M13.9, ADR
    0063; decision 29) — **the first of the two defences**, the second being the Guardian's.

    A session covers a capability that is in the catalogue and is not itself; on a row that asks
    unless authorized, and no other; with a copy of that capability's schema that is its schema —
    the copy is what a policy carries, and one that could drift would be a copy of nothing —; and
    only if the session itself is asked for.
    """
    declared = spec.covers
    if declared is None:
        return None
    if declared.capability_id == spec.id:
        return f"{spec.id} covers itself"
    covered = catalogue.get(declared.capability_id)
    if covered is None:
        return f"{spec.id} covers {declared.capability_id}, which is not in the catalogue"
    if no_session_of(spec):
        return f"{spec.id} is {spec.risk.value}: only a capability that asks may cover another"
    if no_session_covers(covered) is not None:
        return (
            f"{spec.id} covers {covered.id}, which is {covered.risk.value}: a session covers "
            "only a row that asks unless authorized"
        )
    if declared.input_schema != covered.input_schema:
        return f"{spec.id} covers {covered.id} with a schema that is not {covered.id}'s"
    return None


class CapabilityRegistry:
    """The catalogue: specifications validated and frozen at construction (§28, §29).

    Implements :class:`~ela.ports.CapabilityRegistryPort`: ``get`` and ``specs``, nothing
    else. Every specification passes :func:`check_capability`; a repeated id is an
    :class:`~ela.ports.AlreadyExistsError`. Any failure means no registry at all (§33): a
    catalogue is never half built.
    """

    __slots__ = ("_specs",)

    def __init__(self, specs: Iterable[CapabilitySpec]) -> None:
        catalogue: dict[CapabilityId, CapabilitySpec] = {}
        for spec in specs:
            check_capability(spec)
            if spec.id in catalogue:
                raise AlreadyExistsError("capability", spec.id)
            catalogue[spec.id] = spec
        # What a capability covers is judged here and not one specification at a time: it is a
        # fact about two of them (M13.9, decision 29).
        for spec in catalogue.values():
            refused = _no_cover(spec, catalogue)
            if refused is not None:
                raise InvalidCapabilityError(spec.id, refused)
        self._specs: Mapping[CapabilityId, CapabilitySpec] = MappingProxyType(catalogue)

    def get(self, capability_id: CapabilityId) -> CapabilitySpec:
        """The specification with this id; :class:`CapabilityNotFound` if there is none."""
        try:
            return self._specs[capability_id]
        except KeyError:
            raise CapabilityNotFound(capability_id) from None

    def specs(self) -> tuple[CapabilitySpec, ...]:
        """Every specification, in construction order."""
        return tuple(self._specs.values())


# --------------------------------------------------------------------------------------
# The catalogue of v0.1 (§29)
# --------------------------------------------------------------------------------------

CORE_ECHO: Final = CapabilityId("core.echo")
WORKSPACE_WRITE_NOTE: Final = CapabilityId("workspace.write_note")
MODEL_COMPLETE: Final = CapabilityId("model.complete")
PERCEPTION_CAPTURE_SCREEN: Final = CapabilityId("perception.capture_screen")
PERCEPTION_LISTEN: Final = CapabilityId("perception.listen")
PERCEPTION_READ_SCREEN_TEXT: Final = CapabilityId("perception.read_screen_text")
VOICE_SPEAK: Final = CapabilityId("voice.speak")
VOICE_SPEAK_ONLINE: Final = CapabilityId("voice.speak_online")
FS_READ: Final = CapabilityId("fs.read")
FS_WRITE: Final = CapabilityId("fs.write")
TERMINAL_RUN: Final = CapabilityId("terminal.run")
BROWSER_READ: Final = CapabilityId("browser.read")
BROWSER_ACT: Final = CapabilityId("browser.act")
BROWSER_GUIDED: Final = CapabilityId("browser.guided")
BROWSER_READ_AS_YOU: Final = CapabilityId("browser.read_as_you")
BROWSER_ACT_AS_YOU: Final = CapabilityId("browser.act_as_you")
BROWSER_LOGIN: Final = CapabilityId("browser.login")
BROWSER_GUIDED_AS_YOU: Final = CapabilityId("browser.guided_as_you")
BROWSER_DOWNLOAD: Final = CapabilityId("browser.download")
BROWSER_DOWNLOAD_AS_YOU: Final = CapabilityId("browser.download_as_you")
BROWSER_UPLOAD: Final = CapabilityId("browser.upload")
BROWSER_UPLOAD_AS_YOU: Final = CapabilityId("browser.upload_as_you")
PROJECT_PLAN: Final = CapabilityId("project.plan")
PROJECT_WORK: Final = CapabilityId("project.work")
PROJECT_CHECK: Final = CapabilityId("project.check")
GITHUB_PUSH: Final = CapabilityId("github.push")
GITHUB_PULL_REQUEST: Final = CapabilityId("github.pull_request")
GITHUB_CHECKS: Final = CapabilityId("github.checks")
MEMORY_LEARN: Final = CapabilityId("memory.learn")
MEMORY_SUPERSEDE: Final = CapabilityId("memory.supersede")

DECLARES_AN_EMPTY_SCOPE: Final[frozenset[CapabilityId]] = frozenset(
    {
        TERMINAL_RUN,
        BROWSER_READ,
        BROWSER_ACT,
        BROWSER_GUIDED,
        BROWSER_READ_AS_YOU,
        BROWSER_ACT_AS_YOU,
        BROWSER_LOGIN,
        BROWSER_GUIDED_AS_YOU,
    }
)
"""The capabilities whose empty scope is **an answer** and not a doubt (M13.2 dec. 16).

``ELA_TERMINAL_PROGRAMS=[]`` means «no program», and ELA starts with it: the capability exists and
the Guardian denies every call with ``Rule.SCOPE`` and ``[]`` in the reason — «an empty scope with
targets covers none» (``ela.permissions.scope``). Everywhere else a scoped argument with no scope
stays what :func:`check_capability` says it is, a doubt (§33), and a capability is here because it
is named, never because its scope happens to be empty. ``ELA_BROWSER_SITES=[]`` is the same answer
for the two capabilities of the browser (M13.4, ADR 0052): no site.
"""

DEFAULT_NOTES_SCOPE: Final = "workspace/notes"
"""Where ``workspace.write_note`` may write unless the caller says otherwise (ADR 0010 §5).

The **default**, and no longer a convention: since M8.3 the composition root passes
``ELA_NOTES_SCOPE`` here (ADR 0025 §5), so this is what ELA uses when nobody says otherwise.
"""

UNDECLARED_FS_SCOPE: Final = "undeclared"
"""A placeholder, and **never a boundary** (M13.1 dec. A-bis).

The catalogue must be constructible without settings — ``production_catalogue()`` is called with
no arguments by the tests and by ``scripts/generate_stato.py`` — but the boundary of ``fs.read``
and ``fs.write`` is the **pair** ``ELA_FS_ROOT`` + ``ELA_FS_SCOPE``, and neither has a default:
without them ELA does not start. So this value can never be the boundary anybody runs under, and
``tests/composition/test_root.py`` proves the production path never uses it.

**Why a placeholder rather than a real folder**: a default like ``ELA`` would let the user declare
a root and still not be able to write in it, for a value they never saw and a folder nobody
created — and a silent narrowing is worse than a refusal at start-up, because a refusal is read.
"""
UNDECLARED_FS_SCOPES: Final[tuple[str, ...]] = (UNDECLARED_FS_SCOPE,)
"""The list of comfort of the six capabilities whose scope is ``ELA_FS_SCOPE`` (M13.17, ADR 0074):
one entry, the placeholder — the form of :data:`UNDECLARED_PROGRAMS`."""


def folders(fs_scope: Sequence[str]) -> tuple[str, ...]:
    """The folders of ``ELA_FS_SCOPE`` as the scope of a capability (M13.17, ADR 0074): a list of
    entries, and **never one string** — a string is a sequence of its characters, and ``"ELA"``
    would become the scope ``('E', 'L', 'A')`` in silence. A :class:`TypeError` that says so."""
    if isinstance(fs_scope, str):
        raise TypeError(
            f"the scope of the files is a list of folders, not one string: write ({fs_scope!r},)"
        )
    return tuple(fs_scope)


UNDECLARED_PROGRAMS: Final[tuple[str, ...]] = (UNDECLARED_FS_SCOPE,)
"""The placeholder of ``terminal.run``'s factory, and **never a boundary** (M13.2 dec. 16).

Not ``()``: with ``[]`` an admitted answer, an empty default would read a forgotten wiring as a
declaration — the difference M13.1 A-bis kept for the filesystem. ``undeclared`` is ``/undeclared``,
which is not a program; ``tests/composition/test_terminal_wiring.py`` proves the production path
never runs under it.
"""

UNDECLARED_SITES: Final[tuple[str, ...]] = (UNDECLARED_FS_SCOPE,)
"""The placeholder of the browser's two factories, and **never a boundary** (M13.4, ADR 0052).

The form of :data:`UNDECLARED_PROGRAMS`, for its reason: ``[]`` is an admitted answer, so an empty
default would read a forgotten wiring as a declaration. ``undeclared`` is not a site — it has no
dot, so :data:`SITE_PATTERN` refuses it — and ``tests/composition/test_browser_wiring.py`` proves
the production path never runs under it.
"""

SITE_PATTERN: Final = (
    r"^(?!.*\n)(?=.{1,253}$)"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$"
)
"""What a site is, **in one place** (M13.4 form E, ADR 0052): a host name and nothing else.

Labels of lower-case ASCII letters, digits and hyphens, separated by dots, at least two, the last
beginning with a letter — so no IP address, no ``localhost``, no port, no scheme, no capital, no dot
at the end —; an international name is written in punycode (``xn--…``). The schema of the browser's
two capabilities reads it, so a site outside it is ``DENIED`` with ``Rule.ARGUMENTS`` before the
scope is looked at; the settings read it, so ``ELA_BROWSER_SITES`` refuses such an entry at
start-up; and the tool reads it, because it never trusts its caller (ADR 0047, Conseguenze).

**Why not the scope's grammar**: a scope is a path, and ``within_scope`` compares segments — a site
would be *inside* another as ``example.com/x`` is inside ``example.com``, and
``is_valid_scope_entry`` admits a port, a star and a space (census C1). A site is compared whole,
and a host name has no segments: ``www.example.com`` is not ``example.com``, and each is declared on
its own.

The negative look-ahead at the start refuses a line break anywhere: a schema's ``pattern`` is
searched, and ``$`` matches before a final newline.
"""

PATH_PATTERN: Final = r"^(?!.*\n)/[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]*$"
"""What follows the site in an address (M13.4 form E): it begins with ``/``, printable ASCII in the
grammar of a URL — what does not fit is written with ``%`` —, no space and no control character. Not
scoped: the question shows it, and the audit never does."""

PATH_MAX_LENGTH: Final = 2048
SELECTOR_MAX_LENGTH: Final = 512
VALUE_MAX_LENGTH: Final = 4096
EXPECT_MAX_LENGTH: Final = 256
FILLS_MAX: Final = 20
"""The limits of a browser call, **decisions and not measures** (M13.4 form H): enough for a contact
form and an address with its query, and a ceiling to what a question makes somebody read."""
CONTINUES_SCHEMA: Final[dict[str, JsonValue]] = {"type": "boolean", "const": True}
"""``continues`` (M13.10, ADR 0065 §3): ``true`` or absent — a step that continues on the page the
step right before it left says so, and nothing else does."""
OPENS_OR_CONTINUES: Final[list[JsonValue]] = [{"required": ["path"]}, {"required": [CONTINUES]}]
"""Exactly one of ``path`` and ``continues`` (decision 29 of the review of M13.10's SPEC): a step of
the browser opens a page, or continues on the one its task keeps — never both, never neither."""
ENTRY_MAX_LENGTH: Final = 64
"""How long the id of an entry of the vault may be, in ``browser.login``: an id of Bitwarden's is
thirty-six characters — a decision with room, not a measure of every vault."""

V01_INTRODUCED_AT: Final = datetime(2026, 9, 5, tzinfo=UTC)
"""``created_at`` of the three specifications: the catalogue is declared, it is not born at
runtime, so it has no clock."""

PHASE_13_INTRODUCED_AT: Final = datetime(2026, 9, 21, tzinfo=UTC)
"""``created_at`` of what phase 13 adds: the first two capabilities that touch the filesystem
outside the workspace, and the first ``HIGH`` ELA has ever had."""

BROWSER_INTRODUCED_AT: Final = datetime(2026, 9, 29, tzinfo=UTC)
"""``created_at`` of the browser's two capabilities (M13.4, ADR 0052)."""

GUIDED_INTRODUCED_AT: Final = datetime(2026, 10, 8, tzinfo=UTC)
"""``created_at`` of ``browser.guided`` (M14.3, ADR 0060)."""
ACCOUNTS_INTRODUCED_AT: Final = datetime(2026, 10, 11, tzinfo=UTC)
FILES_INTRODUCED_AT: Final = datetime(2026, 11, 3, tzinfo=UTC)
"""When the files from the browser entered the catalogue (M13.13, ADR 0066)."""
PROJECTS_INTRODUCED_AT: Final = datetime(2026, 12, 26, tzinfo=UTC)
"""When the work on a project entered the catalogue (M14.7, ADR 0084)."""
GITHUB_INTRODUCED_AT: Final = datetime(2026, 12, 27, tzinfo=UTC)
LEARNING_INTRODUCED_AT: Final = datetime(2027, 1, 1, tzinfo=UTC)
"""When ELA began to learn from what is said (M15.4, ADR 0088)."""

UUID_PATTERN: Final = "^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$"
"""The id of a project, as ELA writes it."""
MEMORY_PATTERN: Final = "^(?=[a-z]*[0-9])(?=[0-9]*[a-z])[a-z0-9]{8}$"
"""The id of a memory, as ELA writes it in the files of the person (ADR 0087 §2): a word of eight
letters is not one."""
ID_PATTERNS: Final = frozenset({UUID_PATTERN, MEMORY_PATTERN})
"""The forms of an id ELA makes: what a plan may carry of a capability with ``references``."""
"""``created_at`` of the capabilities of the browser with the user's accounts (M13.9, ADR 0063)."""

GUIDED_ROUTE: Final = "browsing"
"""The task type of a guided session when the plan names none: its default route (M14.3, decision
25). Here since M13.12, because the declaration of ``browser.guided`` names it — a policy covers
only the default route (decision 3c) —, and ``ela.tools.guided`` re-exports it."""

UNDECLARED_MODEL: Final = "undeclared"
"""The model of the default route in the catalogue built without settings, and **never a model**
(M13.12, ADR 0062; the form of :data:`UNDECLARED_SITES`). The composition root writes the real one,
read from the routing table, as it writes the sites: a policy names one model (decision 16)."""

LOOKS_MIN: Final = 1
LOOKS_MAX: Final = 30
SECONDS_MIN: Final = 30
SECONDS_MAX: Final = 1800
"""The limits of a guided session, **decisions and not measures** (M14.3, proposal 1): how many
gestures the model may ask for — a look, even a denied one —, and how long the session may last,
the wait for a yes included."""

COST_PATTERN: Final = r"^(?!.*\n)[0-9]{1,6}(?:\.[0-9]{1,8})?$"
"""The most a session may spend, in dollars: a ``Decimal`` written as a string, like the amounts of
ADR 0057 — never a float —, with at most eight decimals, the precision of the price list."""

PHASE_10_INTRODUCED_AT: Final = datetime(2026, 9, 8, tzinfo=UTC)
"""``created_at`` of what phase 10 adds. A date of its own, and not :data:`V01_INTRODUCED_AT`,
for the reason of ADR 0029 §13: v0.1 does not get folded into, it gets stood beside."""


def core_echo() -> CapabilitySpec:
    """``core.echo``, SAFE: returns its message. The capability that proves the pipeline works."""
    return CapabilitySpec(
        id=CORE_ECHO,
        created_at=V01_INTRODUCED_AT,
        description="Returns the message it receives; exists to verify the system end to end.",
        risk=RiskLevel.SAFE,
        input_schema={
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
            "additionalProperties": False,
        },
        requires_authorization=False,
        metadata={"introduced_in": "0.1"},
    )


def workspace_write_note(notes_scope: str = DEFAULT_NOTES_SCOPE) -> CapabilitySpec:
    """``workspace.write_note``, LOW: writes a note, only inside ``notes_scope`` (§29).

    The scope is what protects it, so it needs no authorization: the Guardian allows it when
    ``path`` lies within the scope and denies it otherwise (M4.2).
    """
    return CapabilitySpec(
        id=WORKSPACE_WRITE_NOTE,
        created_at=V01_INTRODUCED_AT,
        description="Writes a note at a path inside the authorised notes folder.",
        risk=RiskLevel.LOW,
        input_schema={
            "type": "object",
            "properties": {"path": {"type": "string"}, "body": {"type": "string"}},
            "required": ["path", "body"],
            "additionalProperties": False,
        },
        scope=(notes_scope,),
        scoped_arguments=("path",),
        requires_authorization=False,
        metadata={"introduced_in": "0.1"},
    )


def model_complete() -> CapabilitySpec:
    """``model.complete``, MEDIUM: sends the user's content to an external model provider (§29).

    The arguments mirror :class:`~ela.domain.ProviderRequest` so the tool builds the request
    without translating: ``input`` is mandatory; ``purpose``, ``instructions``, ``model_hint``
    and ``parameters`` are optional. Always requires an authorization: content leaves ELA.

    ``task_type`` is the key the Model Router routes on (§25, ADR 0022 §2), and it is an argument
    of its own rather than a reading of ``purpose``: ``purpose`` is documented as a human
    description that travels into the audit trail, and a description must not be able to change
    which model answers because somebody rewrote it. It carries **no ``enum``**: the vocabulary
    of task types is the routing table's, and the table is configurable (``ELA_MODEL_ROUTES``)
    while this catalogue is a constant. A type outside the table is refused by the router, with
    a name of its own (``routing.unknown_task_type``) and before any call.
    """
    return CapabilitySpec(
        id=MODEL_COMPLETE,
        created_at=V01_INTRODUCED_AT,
        description="Completes a text with an external model provider.",
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "input": {"type": "string"},
                "purpose": {"type": "string"},
                "instructions": {"type": "string"},
                "task_type": {"type": "string"},
                "model_hint": {"type": "string"},
                "parameters": {"type": "object"},
            },
            "required": ["input"],
            "additionalProperties": False,
        },
        requires_authorization=True,
        metadata={"introduced_in": "0.1"},
    )


def perception_capture_screen() -> CapabilitySpec:
    """``perception.capture_screen``, MEDIUM: photographs one display of this Mac (M10.2).

    The first capability that reads **content**, and the one ADR 0028 §9 registered as a
    constraint rather than shipping early: "la prima lettura di contenuto nasce con la propria
    capability MEDIUM, nella milestone che la introduce e non prima".

    MEDIUM for the reason §29 gives ``model.complete`` — "perché il contenuto dell'utente può
    essere inviato a un provider AI esterno" — read one step earlier: here the content does not
    leave, but it is *born*, and nobody dictated it. It always requires an authorization: the
    protection is the grant, not a scope.

    **No scope, and that is a decision** (ADR 0029 §6). The Guardian's scope is path-shaped —
    relative POSIX segments, compared with a call's targets — and the natural scope of a screen
    capture is *which display*, which is not a path. Forcing it in would produce a scope
    pretending to be one.

    ``purpose`` is **required** and is the only ``prompt_arguments`` entry in ELA: it is what the
    user reads when asked (§30). "ELA wants to photograph your screen" is not a question anybody
    can answer; the reason is what makes the yes worth something.

    ``display`` is the 1-based index ``screencapture -D`` takes. It is **not** correlated with
    the ``display_count`` of M10.1 beyond the count — two enumerations of the same hardware, and
    promising they line up is a promise ELA cannot keep.
    """
    return CapabilitySpec(
        id=PERCEPTION_CAPTURE_SCREEN,
        created_at=PHASE_10_INTRODUCED_AT,
        description="Captures one display of this machine to a private file that expires.",
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "purpose": {"type": "string", "minLength": 1},
                "display": {"type": "integer", "minimum": 1},
            },
            "required": ["purpose"],
            "additionalProperties": False,
        },
        prompt_arguments=("purpose",),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def perception_read_screen_text() -> CapabilitySpec:
    """``perception.read_screen_text``, MEDIUM: reads the text in a capture ELA already has.

    MEDIUM for the reason ADR 0029 §6 gave the capture, read one step further on. There the
    content was *born*; here it is made **legible**. A PNG in a directory with five minutes of
    life and a searchable text file in the same directory are not the same risk, and the second
    is not the smaller one: text is what fits in a prompt, in a paste, in a grep.

    **It reads no permission and takes none.** macOS's Vision framework recognises text with no
    TCC grant at all — measured from a process that was its own responsible process — and answers
    identically with the network denied. The Screen Recording grant was spent by
    ``perception.capture_screen``; this capability adds no new one.

    **No scope**, for ADR 0029 §6's reason: a capture id is a UUID and the Guardian's scope is
    path-shaped. The protection is the authorization.

    **A second ``purpose``, and it is not a doubled question.** The capture had one, and the
    tempting shortcut is to say whoever approved the photograph approved the reading. §30
    generalised says otherwise — *a "yes" is only worth something if the question was complete* —
    and "I photograph the screen to attach it to a ticket" and "I read the text of that screen to
    find a code in it" are two acts with two consequences. §57 asks *why* for both.
    """
    return CapabilitySpec(
        id=PERCEPTION_READ_SCREEN_TEXT,
        created_at=PHASE_10_INTRODUCED_AT,
        description="Reads the text in a capture ELA holds, on this machine, without sending it.",
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "capture_id": {"type": "string", "minLength": 1},
                "purpose": {"type": "string", "minLength": 1},
                "region": {
                    "type": "object",
                    "properties": {
                        "x": {"type": "number", "minimum": 0, "maximum": 1},
                        "y": {"type": "number", "minimum": 0, "maximum": 1},
                        "width": {"type": "number", "exclusiveMinimum": 0, "maximum": 1},
                        "height": {"type": "number", "exclusiveMinimum": 0, "maximum": 1},
                    },
                    "required": ["x", "y", "width", "height"],
                    "additionalProperties": False,
                },
            },
            "required": ["capture_id", "purpose"],
            "additionalProperties": False,
        },
        prompt_arguments=("purpose",),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def catalogue_v01(*, notes_scope: str = DEFAULT_NOTES_SCOPE) -> CapabilityRegistry:
    """The catalogue **of v0.1**: exactly the three capabilities of §29, in its order.

    This says *what it contains*, and it will keep containing those three: §29 enumerates them,
    ADR 0010 tabulates them, and ``tests/docs/test_v01_surface.py`` counts them. It is not the
    older version of :func:`production_catalogue` — see there for why both exist.
    """
    return CapabilityRegistry((core_echo(), workspace_write_note(notes_scope), model_complete()))


MAX_SPOKEN_CHARACTERS: Final = 600
"""The longest sentence ``voice.speak`` accepts (M11.1 dec. E).

Restated here rather than imported: ``ela.permissions`` may import nothing but the standard
library and the domain (architecture rule: ``permissions-imports``), and the catalogue is a
constant that must not depend on a settings module. ``tests/tools/test_voice.py`` asserts the two
agree, so a divergence is a failing test and not a silent disagreement about how long ELA may
talk.
"""

PHASE_11_INTRODUCED_AT: Final = datetime(2026, 9, 8, tzinfo=UTC)
"""``created_at`` of what phase 11 adds. A date of its own, and not
:data:`PHASE_10_INTRODUCED_AT`, for the reason ADR 0029 §13 gave for that one: a phase does not
get folded into the one before it."""


def voice_speak() -> CapabilitySpec:
    """``voice.speak``, MEDIUM: ELA says a sentence out loud on this machine (M11.1 dec. A).

    The first capability whose effect is **outside the screen**. Everything before it landed
    somewhere a person could go and look — a row, a file that expires, an HTTP response. A spoken
    sentence is heard, once, by whoever happens to be in the room.

    **MEDIUM**, and the argument is ADR 0029 §6's applied to a different direction. There the
    reasoning about ``perception.capture_screen`` was that §29 calls ``model.complete`` MEDIUM
    "perché il contenuto dell'utente può essere inviato a un provider AI esterno", read one step
    earlier: the content does not leave, it is *born*. Here it leaves, just not over a network —
    **it leaves into the room**, and the audience is not something ELA chooses or can even
    observe. A colleague at the next desk is a recipient ELA never decided on.

    **Always requires an authorization**, because the protection cannot be a scope. The Guardian's
    scope is path-shaped, and the natural scope of speaking is *to whom* and *when*, which is not
    a path — the same reason the capture has none (ADR 0029 §6). Forcing one in would produce a
    scope pretending to be one.

    That means, today, an approval for every sentence, and that cost is real. **The answer is not
    a lower risk level**: it is that "you may speak freely while I am at the Mac" is an
    ``Authorization`` of §59 with a TTL and a condition — a reusable grant under
    ``Rule.APPROVAL_UNLESS_AUTHORIZED``, which is already how ``model.complete`` and
    ``perception.capture_screen`` work. Registered as the road, and deliberately not built here:
    a grant written before anybody has had reason to ask for it is what ADR 0028 §4 refused.

    ``purpose`` is **required** and is what the user reads when asked (§30, ADR 0029 §6). ``text``
    is **not** in ``prompt_arguments``, and that is a decision (M11.1 dec. B): the sentence is
    ELA's words, and a prompt carrying it would write them into a persisted ``Approval``. The
    oddity of approving without reading is smaller here than anywhere else — **you hear the words
    a second later** — because the question is about ELA making a sound, not about the sound.
    """
    return CapabilitySpec(
        id=VOICE_SPEAK,
        created_at=PHASE_11_INTRODUCED_AT,
        description="Says a sentence out loud on this machine, through its own speakers.",
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_SPOKEN_CHARACTERS,
                },
                "purpose": {"type": "string", "minLength": 1},
            },
            "required": ["text", "purpose"],
            "additionalProperties": False,
        },
        prompt_arguments=("purpose",),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def voice_speak_online() -> CapabilitySpec:
    """``voice.speak_online``, MEDIUM: ELA speaks in the voice of §9, and the words leave (M11.3).

    The seventh capability, and the first outside ``model.complete`` whose execution **sends the
    user's content off this machine**. It is deliberately *not* the same capability as
    :func:`voice_speak` with a different provider behind it, and the name is deliberately not
    "cloud" — both are decisions, and the user's own words are the reason for the second:

        «cloud» dice dove sta il server, «online» dice cosa succede: **questa frase esce da questa
        macchina.** È quella la cosa che l'utente deve leggere nell'approvazione.

    And it is read literally: the prompt of an ``Approval`` is built from the capability **id**,
    the step's goal and ``purpose`` (ADR 0013 §5) — the description below never reaches it. The
    name of the capability *is* the sentence the person deciding reads, and it has to be the true
    one.

    **Two capabilities and not one, because a permission is not inherited.** The Guardian consumes
    authorizations by ``capability_id``, and the protection here cannot be a scope — speaking has
    no path-shaped scope (ADR 0033 §3). So a grant that says "you may speak" must not become "you
    may send my words to a supplier" the day somebody sets a different environment variable. With
    two ids, nobody can say yes to one by saying yes to the other.

    **MEDIUM, like its local sister, and the level is not what separates them.** §29 calls
    ``model.complete`` MEDIUM *«perché il contenuto dell'utente può essere inviato a un provider
    AI esterno»*, which is literally this. And HIGH is not a stricter MEDIUM: when this was
    decided HIGH was ``DENY`` in the Guardian's policy, so a HIGH capability would not have been
    watched more closely, it would have been unusable (ADR 0034 §4). That was the row until M13.1;
    since then HIGH asks at every use (ADR 0045 §3), and choosing it here would be a new decision,
    not this one.

    ``text`` stays out of ``prompt_arguments`` for M11.1's reason (dec. B) — the words would be
    written into a persisted ``Approval``, which is the accumulation §57 forbids reached by
    another road — and the oddity of approving without reading is no larger here than there: the
    sentence is heard a second later. What the person reads is the id, which says the words leave,
    and ``purpose``, which says what for.
    """
    return CapabilitySpec(
        id=VOICE_SPEAK_ONLINE,
        created_at=PHASE_11_INTRODUCED_AT,
        description=(
            "Says a sentence out loud in ELA's own voice; the text is sent to a speech provider, "
            "which keeps it."
        ),
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_SPOKEN_CHARACTERS,
                },
                "purpose": {"type": "string", "minLength": 1},
            },
            "required": ["text", "purpose"],
            "additionalProperties": False,
        },
        prompt_arguments=("purpose",),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


MAX_LISTEN_SECONDS: Final = 30
"""The longest the microphone may stay open in one call (M11.2).

Not a round number chosen for looking sensible: it is the voice's ceiling read back. 600
characters at the measured 18 characters a second is ≈ 33 seconds of speech (M11.1 dec. E), so
**ELA does not listen for longer than it is allowed to speak.** At 16 kHz mono that is 960 KB,
which fits in an anonymous inode without thinking about it.

And it is what bounds the worst case that has no owner: a child outlives its parent, so if ELA is
killed mid-recording the longest an orphaned microphone can live is this plus the child's margin
— a number, rather than "until somebody notices"."""


def perception_listen() -> CapabilitySpec:
    """``perception.listen``, MEDIUM: opens this machine's microphone for a stated number of
    seconds and writes down what was said.

    **The name is the surface of the consent** (ADR 0034 §3): an ``Approval``'s prompt shows the
    ``capability_id`` and never the description, so the id is the only place the right word
    reaches whoever decides. ``perception.listen`` says the thing that happens.

    MEDIUM and always authorised, for the reason ADR 0028 §9 registered: this is a reading of
    **content**, and the first that is neither a screen nor a word of ELA's. HIGH was not an
    option — in ``RISK_POLICY`` it meant ``DENY``, so it would not have made listening more
    careful, it would have made it impossible (ADR 0034 §4). That was the row until M13.1; since
    then HIGH asks at every use (ADR 0045 §3), and choosing it here would be a new decision, not
    this one.

    **No scope**, for the reason ADR 0029 §6 gave the capture: the Guardian's scope is
    path-shaped, and the natural scope of listening is *when* and *who else is in the room*,
    which are not paths.

    ``seconds`` is **required, has no default, and is named in the question** (M11.2 dec. G2). A
    capability that opened a microphone for a length written in a configuration file would be
    hiding the very thing the person answering wants to know; and §30, in the form ADR 0029 §6
    gave it, says a yes is only worth something if the question was complete.
    """
    return CapabilitySpec(
        id=PERCEPTION_LISTEN,
        created_at=PHASE_11_INTRODUCED_AT,
        description="Opens this machine's microphone for a while and writes down what it heard.",
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "purpose": {"type": "string", "minLength": 1},
                "seconds": {"type": "integer", "minimum": 1, "maximum": MAX_LISTEN_SECONDS},
            },
            "required": ["purpose", "seconds"],
            "additionalProperties": False,
        },
        prompt_arguments=("purpose", "seconds"),
        activates_sensor=SensorName.MICROPHONE,
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def fs_read(fs_scope: Sequence[str] = UNDECLARED_FS_SCOPES) -> CapabilitySpec:
    """``fs.read``, MEDIUM: reads one file under the declared root (§18, M13.1 dec. E).

    **MEDIUM and not HIGH**, and the difference is not a feeling. Today both rows ask at every use,
    because every grant is single-use; what separates them is what they promise about tomorrow:
    a standing policy of §59 will be able to cover a MEDIUM, and it will never reach a HIGH
    (dec. D) — *since M13.14 a policy reaches a HIGH that declares terms, ``fs.write`` among them
    (ADR 0068); the difference of the levels stays what a write costs*. Reading is not writing — a
    read is undone by forgetting it, a write outside the workspace is irreversible while §37 does
    not exist — so the level that can one day be widened is the honest one for reading.

    **Not LOW**, which would ask nothing inside the scope: a file outside the workspace is the
    user's own content (§57), and LOW would turn a permission into a line of configuration
    nobody is ever asked about again.

    The risk is the capability's and never the arguments': ``fs.read`` is not HIGH for some paths
    and MEDIUM for others. Where it may read at all is the scope's business. The rule is ADR 0026
    §7 — «tutto ciò che la policy legge viene dal catalogo» —; until M13.2 this line cited ADR 0038
    §16, whose «level» is the task's sensitivity and not a risk (ADR 0047 names the correction).
    """
    return CapabilitySpec(
        id=FS_READ,
        created_at=PHASE_13_INTRODUCED_AT,
        description="Reads one file inside the authorised folders, outside the workspace.",
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "purpose": {"type": "string", "minLength": 1},
            },
            "required": ["path", "purpose"],
            "additionalProperties": False,
        },
        scope=folders(fs_scope),
        scoped_arguments=("path",),
        prompt_arguments=("purpose",),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def fs_write(fs_scope: Sequence[str] = UNDECLARED_FS_SCOPES) -> CapabilitySpec:
    """``fs.write``, **HIGH**: writes one file under the declared root (§18, M13.1 dec. E).

    The first ``HIGH`` capability ELA has ever had, and it arrives in the same milestone that
    turns the ``HIGH`` row from ``DENY`` into a question at every use — because neither half
    means anything alone (ADR 0026 §7).

    **Why HIGH and not MEDIUM.** §59's own example — "puoi modificare liberamente i file dentro
    questa cartella" — is already honoured, today, by ``workspace.write_note``: LOW, inside its
    scope, no question. ``fs.write`` is the same action on a house instead of a folder, and
    outside the workspace **a write is irreversible while §37 does not exist**: there is no
    rollback to appeal to. HIGH was the row no standing policy reaches (dec. D); **since M13.14 a
    policy of yours covers it** (ADR 0068) — the level does not move, the terms turn its row into
    «approval unless policy», and a policy covers only a step on the Core (``on_the_core``): the
    folders of its scope are the Core's, and the same path on a node is another file.

    ``overwrite`` is **an assertion about the world, not a request** (dec. Q): the question shows
    what the machine answers, and the tool reads it again before writing and refuses if it has
    changed **either way** — created where an overwrite was approved, or gone where one was. A
    criterion that names one direction is half a defence, and the missing case is the one a race
    loses.
    """
    return CapabilitySpec(
        id=FS_WRITE,
        created_at=PHASE_13_INTRODUCED_AT,
        description="Writes one file inside the authorised folders, outside the workspace.",
        risk=RiskLevel.HIGH,
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "body": {"type": "string"},
                "overwrite": {"type": "boolean"},
                "purpose": {"type": "string", "minLength": 1},
            },
            "required": ["path", "body", "overwrite", "purpose"],
            "additionalProperties": False,
        },
        scope=folders(fs_scope),
        scoped_arguments=("path",),
        prompt_arguments=("purpose",),
        policy_terms=PolicyTerms(
            limits=(), free=("body", "overwrite", "purpose"), on_the_core=True
        ),
        policy_words=PolicyWords(
            does="writes and overwrites any file in these folders, on the Core",
            goes=(
                "what it writes goes into these folders, and wherever your system copies them; a "
                "file written there may be one your system runs"
            ),
        ),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def terminal_run(programs: Sequence[str] = UNDECLARED_PROGRAMS) -> CapabilitySpec:
    """``terminal.run``, **HIGH**: runs one program of those declared, and returns what it printed.

    The second capability of the Action Core of §18, and the one the ``HIGH`` row exists to
    protect. **The boundary is which programs** (M13.2 dec. 2): the scope is the list of
    ``ELA_TERMINAL_PROGRAMS``, written relative to ``/`` in the grammar every scope has — so the
    four comparisons that read a scope did not change — and the one scoped argument is ``program``.
    The arguments of each call are **not** in the scope: they are shown in the question, one by one,
    and judged by the user **at every use**, which is what the ``HIGH`` row guarantees and no policy
    of §59 will ever reach.

    Said as plainly as ADR 0047 says it: *admitting an interpreter — ``sh``, ``python``, ``env``,
    ``xargs``, ``find`` — is admitting anything, and the defence is the question at every use.*
    There is no list of interpreters or of dangerous flags: it would be incomplete on its first day,
    and it would teach that what is not on it is safe.

    ``args`` is a **list** and reaches the process as one — never a string, never a shell. ``cwd``
    is relative to the first folder of the scope of M13.1 (M13.17); ``expect_exit`` is the code the
    plan expects, and the verifier compares it (dec. 9). ``purpose`` is what the user reads (§30).
    """
    return CapabilitySpec(
        id=TERMINAL_RUN,
        created_at=PHASE_13_INTRODUCED_AT,
        description=(
            "Runs one of the programs you declared, with the arguments of this call, and returns "
            "what it printed."
        ),
        risk=RiskLevel.HIGH,
        input_schema={
            "type": "object",
            "properties": {
                "program": {"type": "string"},
                "args": {"type": "array", "items": {"type": "string"}},
                "purpose": {"type": "string", "minLength": 1},
                "cwd": {"type": "string"},
                "expect_exit": {"type": "integer", "minimum": 0, "maximum": 255},
            },
            "required": ["program", "args", "purpose"],
            "additionalProperties": False,
        },
        scope=tuple(programs),
        scoped_arguments=("program",),
        prompt_arguments=("purpose",),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def browser_read(sites: Sequence[str] = UNDECLARED_SITES) -> CapabilitySpec:
    """``browser.read``, **LOW**: opens one page of a declared site and reads it (§19; M13.4).

    **LOW, and on three facts** (decision 4 of the review of M13.4, rewritten by M14.2 — ADR 0058,
    decision I): the sites are the user's — ``ELA_BROWSER_SITES``, with no default —; **a plan the
    model wrote is started by the user after seeing it**, with its arguments, in what ``ela task
    plan`` and ``ela task show`` print; and the browser holds none of the user's credentials — its
    profile is empty for every page. **Not because a read has no effect**: a GET with a token in its
    query acts by itself, a page runs its own script, and a GET the model wrote may carry words of
    the goal to a declared site. So the level stands while the three facts do. In M14.2 no model
    reads the text of a page; M14.3 is the day that changes, and looks at it again.

    **Not MEDIUM like** ``fs.read``, whose file is the user's own content (§57); a page read with no
    cookie is not, and what the user gives away is the visit, to a site they declared. **Not SAFE**,
    which does not look at the scope. Inside the sites it is allowed without a question — unless a
    step asks for one (decision E of M4) —, and outside them it is denied with ``Rule.SCOPE``.

    ``site`` is a host name (:data:`SITE_PATTERN`) and the one scoped argument; ``path`` is the rest
    of the address; ``selector``, when present, the one element whose text is read.
    """
    return CapabilitySpec(
        id=BROWSER_READ,
        created_at=BROWSER_INTRODUCED_AT,
        description=(
            "Opens one page of a site you declared, in ELA's own empty browser, and reads its text."
        ),
        risk=RiskLevel.LOW,
        input_schema={
            "type": "object",
            "properties": {
                "site": {"type": "string", "pattern": SITE_PATTERN},
                "path": {"type": "string", "pattern": PATH_PATTERN, "maxLength": PATH_MAX_LENGTH},
                "purpose": {"type": "string", "minLength": 1},
                "selector": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": SELECTOR_MAX_LENGTH,
                },
                CONTINUES: CONTINUES_SCHEMA,
            },
            "required": ["site", "purpose"],
            "oneOf": OPENS_OR_CONTINUES,
            "additionalProperties": False,
        },
        scope=tuple(sites),
        scoped_arguments=("site",),
        prompt_arguments=("purpose",),
        requires_authorization=False,
        metadata={"introduced_in": "0.2"},
    )


_GESTURE_TERMS: Final = PolicyTerms(
    limits=(), free=("path", "fill", "click", "expect_text", "purpose", CONTINUES)
)
"""The terms of a policy of a gesture, ``browser.act``'s and ``browser.act_as_you``'s (M13.14, ADR
0068; decision 8): the site is the scope, and everything else is free — the boundaries are the
ones the user chooses. ``continues`` free means a policy covers a gesture that continues its task's
page too (ADR 0065 §3)."""


def browser_act(sites: Sequence[str] = UNDECLARED_SITES) -> CapabilitySpec:
    """``browser.act``, **HIGH**: fills fields on one page of a declared site and clicks (§19;
    M13.4).

    **HIGH**: a click or a submission can send something out of the machine — a form, a message, an
    order — and **what is sent is not taken back**. ``fs.write`` is HIGH because a write is
    irreversible while §37 does not exist; a submission is irreversible for ever, because no
    rollback reaches somebody else's server. A question at every use unless a policy of yours for
    ``browser.act`` covers the site (M13.14, ADR 0068), and the grant is spent before the first
    gesture (ADR 0046). ELA cannot know whether a click sends, so the capability says it can,
    always: the risk is the catalogue's and never the arguments' (ADR 0026 §7).

    One page, ``fill`` — pairs ``[selector, value]``, in order, possibly none —, **one** ``click``,
    and the ``expect_text`` the page must show after it: a click sent is not a click that worked
    (§20), and the verifier looks for that text on the page.
    """
    return CapabilitySpec(
        id=BROWSER_ACT,
        created_at=BROWSER_INTRODUCED_AT,
        description=(
            "Fills fields on one page of a site you declared and clicks, in ELA's own empty "
            "browser: what it sends cannot be taken back."
        ),
        risk=RiskLevel.HIGH,
        input_schema={
            "type": "object",
            "properties": {
                "site": {"type": "string", "pattern": SITE_PATTERN},
                "path": {"type": "string", "pattern": PATH_PATTERN, "maxLength": PATH_MAX_LENGTH},
                "fill": {
                    "type": "array",
                    "maxItems": FILLS_MAX,
                    "items": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 2,
                        "maxItems": 2,
                    },
                },
                "click": {"type": "string", "minLength": 1, "maxLength": SELECTOR_MAX_LENGTH},
                "expect_text": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": EXPECT_MAX_LENGTH,
                },
                "purpose": {"type": "string", "minLength": 1},
                CONTINUES: CONTINUES_SCHEMA,
            },
            "required": ["site", "fill", "click", "expect_text", "purpose"],
            "oneOf": OPENS_OR_CONTINUES,
            "additionalProperties": False,
        },
        scope=tuple(sites),
        scoped_arguments=("site",),
        prompt_arguments=("purpose",),
        policy_terms=_GESTURE_TERMS,
        policy_words=PolicyWords(
            does="makes any submission on these sites, in ELA's own empty browser",
            goes="what it sends goes to these sites, and is not taken back",
        ),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def browser_read_as_you(sites: Sequence[str] = UNDECLARED_SITES) -> CapabilitySpec:
    """``browser.read_as_you``, **MEDIUM**: opens one page of a declared site in ELA's browser
    **with the profile that lasts**, and reads its text (§19, §57; M13.9, ADR 0063).

    **MEDIUM, with a question at every use**: what it reads is the user's own content — the mail,
    the messages, what a site shows only to them —, and it leaves with their credentials. A site
    that acts when an address is opened acts **as the user**. No policy of §59 covers a single
    read (decision 29, the road C): what covers the reads a guided session's model writes is the
    session itself.

    The arguments are ``browser.read``'s, with its grammars and its limits (ADR 0052 §5): **what
    changes is the browser and the sentence**, not the shape of the call — «with the profile» is
    not an argument (ADR 0026 §7). The boundary of the navigation is narrower: the site the call
    names and no other, where ``browser.read`` follows a redirect between declared sites.
    """
    return CapabilitySpec(
        id=BROWSER_READ_AS_YOU,
        created_at=ACCOUNTS_INTRODUCED_AT,
        description=(
            "Opens one page of a site you declared in ELA's own browser, which keeps the sites you "
            "signed in to, and reads its text: where you are signed in, the site sees you."
        ),
        risk=RiskLevel.MEDIUM,
        input_schema=browser_read(sites).input_schema,
        scope=tuple(sites),
        scoped_arguments=("site",),
        prompt_arguments=("purpose",),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def browser_act_as_you(sites: Sequence[str] = UNDECLARED_SITES) -> CapabilitySpec:
    """``browser.act_as_you``, **HIGH**: fills fields and clicks on one page of a declared site,
    in ELA's browser **with the profile that lasts** (§19, §57; M13.9, ADR 0063).

    **HIGH**: where the user is signed in it acts as them, on their account there — what it sends
    is sent in their name, and is not taken back. A question at every use unless a policy of yours
    for ``browser.act_as_you`` covers the site (M13.14, ADR 0068) — a session never covers it. The
    arguments are ``browser.act``'s; a field that declares itself secret is refused as there.
    """
    return CapabilitySpec(
        id=BROWSER_ACT_AS_YOU,
        created_at=ACCOUNTS_INTRODUCED_AT,
        description=(
            "Fills fields on one page of a site you declared and clicks, in ELA's own browser, "
            "which keeps the sites you signed in to: where you are signed in it acts as you, and "
            "what it sends cannot be taken back."
        ),
        risk=RiskLevel.HIGH,
        input_schema=browser_act(sites).input_schema,
        scope=tuple(sites),
        scoped_arguments=("site",),
        prompt_arguments=("purpose",),
        policy_terms=_GESTURE_TERMS,
        policy_words=PolicyWords(
            does=(
                "makes any submission on these sites as you, in the browser that keeps your "
                "accounts"
            ),
            goes="what it sends goes to these sites in your name, and is not taken back",
        ),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def browser_login(sites: Sequence[str] = UNDECLARED_SITES) -> CapabilitySpec:
    """``browser.login``, **HIGH**: takes one password from the user's vault, types it into the
    login form of one page of a declared site, and sends the form (§19, §57; M13.9, ADR 0063).

    **HIGH**: a yes covers **taking one password and filling one login, on one site** — a grant
    born from the yes, used once, spent before the tool (ADR 0046) —, and since M13.15 a policy of
    yours covers a login on its sites **with its entries**, named by value (ADR 0071): a call
    without ``entry``, or with another, asks. **The value never comes from
    the plan**: the schema has no argument for it. It comes from the vault at the moment of the
    gesture, inside a :class:`~ela.ports.Secret`. ``entry``, when it is there, is the id of the
    entry of the vault and disambiguates; without it the entry is the only one whose host is the
    site's.

    The username and the password in the same page: a login in more pages is a sequence, and is
    not this capability. ``expect_text`` is **optional** since M13.10 (ADR 0065 §4, decision 31 of
    the review of its SPEC): without it the verifier looks for the form to be gone.
    """
    selector: dict[str, JsonValue] = {
        "type": "string",
        "minLength": 1,
        "maxLength": SELECTOR_MAX_LENGTH,
    }
    return CapabilitySpec(
        id=BROWSER_LOGIN,
        created_at=ACCOUNTS_INTRODUCED_AT,
        description=(
            "Takes one password from your vault, types it into the login form of a site you "
            "declared, in ELA's own browser, and sends the form: you are signed in there as you. "
            "ELA keeps the password nowhere."
        ),
        risk=RiskLevel.HIGH,
        input_schema={
            "type": "object",
            "properties": {
                "site": {"type": "string", "pattern": SITE_PATTERN},
                "path": {"type": "string", "pattern": PATH_PATTERN, "maxLength": PATH_MAX_LENGTH},
                "username_field": selector,
                "password_field": selector,
                "click": selector,
                "expect_text": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": EXPECT_MAX_LENGTH,
                },
                "purpose": {"type": "string", "minLength": 1},
                "entry": {"type": "string", "minLength": 1, "maxLength": ENTRY_MAX_LENGTH},
            },
            "required": [
                "site",
                "path",
                "username_field",
                "password_field",
                "click",
                "purpose",
            ],
            "additionalProperties": False,
        },
        scope=tuple(sites),
        scoped_arguments=("site",),
        prompt_arguments=("purpose",),
        policy_terms=PolicyTerms(
            limits=(),
            free=("path", "username_field", "password_field", "click", "expect_text", "purpose"),
            on_the_core=True,
            by_value="entry",
        ),
        policy_words=PolicyWords(
            does=(
                "signs in to these sites with these entries of your vault: a window of ELA's "
                "browser comes up on the screen and takes the keyboard while it types, and you "
                "may be elsewhere"
            ),
            goes=(
                "the password goes from your vault to the site; only you open the vault, and with "
                "it closed nothing is typed; a wrong password leaves the site a failed attempt"
            ),
            together="every one of these sites with every one of these entries",
        ),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def browser_guided(
    sites: Sequence[str] = UNDECLARED_SITES, model: str = UNDECLARED_MODEL
) -> CapabilitySpec:
    """``browser.guided``, **MEDIUM**: a model guides ELA's browser from a sentence, one gesture
    at a time, on the sites of the session (§19; M14.3, ADR 0060).

    **MEDIUM, with an authorization at every use**: a yes covers **one session** (ADR 0046), and it
    names the sentence, the sites, the model, the most the session may spend, the looks, the
    duration and that the text of the pages goes to the model's provider. Not idempotent and not
    relocatable (rule 60): it spends. **It lowers no level**: every gesture of the session is a task
    of its own with its own decision of the Guardian — a ``browser.read`` inside the sites is
    ``LOW`` and does not ask, a ``browser.act`` is ``HIGH`` and asks, a site outside the session is
    denied with ``Rule.SCOPE``.

    ``sites`` is the scope and the boundary of every gesture: one or more host names
    (:data:`SITE_PATTERN`), each a target of its own, each inside ``ELA_BROWSER_SITES``.

    **A policy of §59 can cover it** (M13.12, ADR 0062): the user's own standing yes for sessions on
    some of its sites, bounded per session by the most it may spend, the looks and the seconds, on
    the default route only — ``task_type`` is never covered, and ``model`` is what that route reads
    today —; the sentence is free, the point of the policy.
    """
    return CapabilitySpec(
        id=BROWSER_GUIDED,
        created_at=GUIDED_INTRODUCED_AT,
        description=(
            "A model guides ELA's own empty browser from a sentence, on sites you declared, one "
            "gesture at a time: each is decided by the Guardian, and the text of the pages goes to "
            "the model's provider."
        ),
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "goal": {"type": "string", "minLength": 1},
                "sites": {
                    "type": "array",
                    "items": {"type": "string", "pattern": SITE_PATTERN},
                    "minItems": 1,
                    "uniqueItems": True,
                },
                "max_cost_usd": {"type": "string", "pattern": COST_PATTERN},
                "looks": {"type": "integer", "minimum": LOOKS_MIN, "maximum": LOOKS_MAX},
                "seconds": {"type": "integer", "minimum": SECONDS_MIN, "maximum": SECONDS_MAX},
                "task_type": {"type": "string", "minLength": 1},
            },
            "required": ["goal", "sites", "max_cost_usd", "looks", "seconds"],
            "additionalProperties": False,
        },
        scope=tuple(sites),
        scoped_arguments=("sites",),
        policy_terms=PolicyTerms(
            limits=("max_cost_usd", "looks", "seconds"),
            uncovered=("task_type",),
            free=("goal",),
            route=GUIDED_ROUTE,
            model=model,
        ),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def browser_guided_as_you(
    sites: Sequence[str] = UNDECLARED_SITES, model: str = UNDECLARED_MODEL
) -> CapabilitySpec:
    """``browser.guided_as_you``, **MEDIUM**: a model guides ELA's browser **with the profile that
    lasts**, one gesture at a time, on **one site** (§19, §57; M13.9, ADR 0063).

    The session of ``browser.guided`` — the room, the gateway, the budget, a child task for every
    gesture —, and **another capability**: a policy of ``browser.guided`` does not cover it, and it
    names one site only. With one site, what its model reads cannot end up in the address of
    another: there is no other site the session could send anything to (decision 30). The scope of
    a policy may list several; each session chooses one.

    **Its gestures are the profile's**: a read is ``browser.read_as_you`` and an act is
    ``browser.act_as_you``. An act asks, always — it is ``HIGH``. A read is ``MEDIUM``, and would
    ask at every look: what covers the reads a session's model writes is **the session itself**,
    declared here in ``covers`` — outside :class:`~ela.domain.PolicyTerms` —, read from the room
    when each step is decided, and never a grant (decision 29). No session covers a ``HIGH``.

    Its limits are the session's, as for ``browser.guided``: the most it may spend, the looks, the
    seconds. **Inside its site a model may open any address as the user**: a site that acts when an
    address is opened — a link that confirms, cancels, unsubscribes, signs out — acts.
    """
    covered = browser_read_as_you(sites)
    return CapabilitySpec(
        id=BROWSER_GUIDED_AS_YOU,
        created_at=ACCOUNTS_INTRODUCED_AT,
        description=(
            "A model guides ELA's own browser, which keeps the sites you signed in to, from a "
            "sentence, on one site you declared, one gesture at a time: it reads as you, each "
            "act is asked, and the text of the pages — your own content — goes to the model's "
            "provider. It can open any address of that site as you."
        ),
        risk=RiskLevel.MEDIUM,
        input_schema={
            "type": "object",
            "properties": {
                "goal": {"type": "string", "minLength": 1},
                "sites": {
                    "type": "array",
                    "items": {"type": "string", "pattern": SITE_PATTERN},
                    "minItems": 1,
                    "maxItems": 1,
                    "uniqueItems": True,
                },
                "max_cost_usd": {"type": "string", "pattern": COST_PATTERN},
                "looks": {"type": "integer", "minimum": LOOKS_MIN, "maximum": LOOKS_MAX},
                "seconds": {"type": "integer", "minimum": SECONDS_MIN, "maximum": SECONDS_MAX},
                "task_type": {"type": "string", "minLength": 1},
            },
            "required": ["goal", "sites", "max_cost_usd", "looks", "seconds"],
            "additionalProperties": False,
        },
        scope=tuple(sites),
        scoped_arguments=("sites",),
        policy_terms=PolicyTerms(
            limits=("max_cost_usd", "looks", "seconds"),
            uncovered=("task_type",),
            free=("goal",),
            route=GUIDED_ROUTE,
            model=model,
        ),
        covers=Covered(capability_id=covered.id, input_schema=covered.input_schema),
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


def _download_schema() -> dict[str, Any]:
    """``site`` and ``path`` as for every page; ``file``, a path under the root as ``fs.write``
    writes it, with ``overwrite`` its assertion on the world; ``click`` when the download starts
    from a page, and without it the address of ``path`` **is** the file (M13.13)."""
    return {
        "type": "object",
        "properties": {
            "site": {"type": "string", "pattern": SITE_PATTERN},
            "path": {"type": "string", "pattern": PATH_PATTERN, "maxLength": PATH_MAX_LENGTH},
            "file": {"type": "string", "minLength": 1},
            "overwrite": {"type": "boolean"},
            "click": {"type": "string", "minLength": 1, "maxLength": SELECTOR_MAX_LENGTH},
            "purpose": {"type": "string", "minLength": 1},
        },
        "required": ["site", "path", "file", "overwrite", "purpose"],
        "additionalProperties": False,
    }


def _upload_schema() -> dict[str, Any]:
    """``site`` and ``path``; ``file``, a path under the root as ``fs.read`` reads it;
    ``file_field``, the one ``input type="file"`` that receives it; ``fill`` and ``click`` as a
    gesture's — ``click`` optional, for a page that uploads when the file is given (answer 22 of the
    review of M13.13's SPEC) —, and the ``expect_text`` the page shows after (M13.13)."""
    return {
        "type": "object",
        "properties": {
            "site": {"type": "string", "pattern": SITE_PATTERN},
            "path": {"type": "string", "pattern": PATH_PATTERN, "maxLength": PATH_MAX_LENGTH},
            "file": {"type": "string", "minLength": 1},
            "file_field": {"type": "string", "minLength": 1, "maxLength": SELECTOR_MAX_LENGTH},
            "fill": {
                "type": "array",
                "maxItems": FILLS_MAX,
                "items": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 2,
                    "maxItems": 2,
                },
            },
            "click": {"type": "string", "minLength": 1, "maxLength": SELECTOR_MAX_LENGTH},
            "expect_text": {"type": "string", "minLength": 1, "maxLength": EXPECT_MAX_LENGTH},
            "purpose": {"type": "string", "minLength": 1},
        },
        "required": ["site", "path", "file", "file_field", "expect_text", "purpose"],
        "additionalProperties": False,
    }


_FOLDERS_WITH_SITES: Final = "every one of these folders with every one of these sites"
"""The product a policy of a file from the browser covers (M13.15, ADR 0071; decision 6)."""

_DOWNLOAD_GOES: Final = (
    "what arrives is chosen by the site, not by the plan, and ELA has not looked at it: it goes "
    "into these folders, and wherever your system copies them; a file written there may be one "
    "your system runs"
)


def _a_file_capability(
    capability: CapabilityId,
    description: str,
    schema: dict[str, Any],
    fs_scope: Sequence[str],
    free: tuple[str, ...],
    words: PolicyWords,
) -> CapabilitySpec:
    """One of the four files from the browser (M13.13), with the terms of a policy (M13.15, ADR
    0071): the folder is the scope, the site is named by value, ``free`` is written out — **the
    closed world**: an argument added tomorrow says where it stands, and the policies born before
    stop covering by themselves —, and only a step on the Core is covered: the folder is the
    Core's."""
    return CapabilitySpec(
        id=capability,
        created_at=FILES_INTRODUCED_AT,
        description=description,
        risk=RiskLevel.HIGH,
        input_schema=schema,
        scope=folders(fs_scope),
        scoped_arguments=("file",),
        prompt_arguments=("purpose",),
        policy_terms=PolicyTerms(limits=(), free=free, on_the_core=True, by_value="site"),
        policy_words=words,
        requires_authorization=True,
        metadata={"introduced_in": "0.2"},
    )


_DOWNLOAD_FREE: Final = ("path", "overwrite", "click", "purpose")
"""What a policy of a download leaves free (M13.15, ADR 0071): ``overwrite`` too — the policy covers
a replacement, and ``overwrite`` stays an assertion on the world both ways."""
_UPLOAD_FREE: Final = ("path", "file_field", "fill", "click", "expect_text", "purpose")
"""What a policy of an upload leaves free (M13.15, ADR 0071)."""


def browser_download(fs_scope: Sequence[str] = UNDECLARED_FS_SCOPES) -> CapabilitySpec:
    """``browser.download``, **HIGH**: downloads one file of a declared site, in ELA's empty
    browser, into a file under the declared root (M13.13, ADR 0066).

    **A download is judged as an ``fs.write``**: the scope is ``ELA_FS_SCOPE`` on ``file``, and
    every refusal of ``fs.write`` — ``overwrite`` an assertion both ways — comes before the
    question. The site is the boundary of the tool, and one that is not declared is refused before
    the question too: a capability has one scope, and this one's is the file (X11 of M13.10).
    """
    return _a_file_capability(
        BROWSER_DOWNLOAD,
        "Downloads one file of a site you declared, in ELA's own empty browser, into a file "
        "inside the authorised folders.",
        _download_schema(),
        fs_scope,
        _DOWNLOAD_FREE,
        PolicyWords(
            does=(
                "downloads whatever these sites send into these folders, on the Core, in ELA's own "
                "empty browser, and replaces a file there when the plan says so"
            ),
            goes=_DOWNLOAD_GOES,
            together=_FOLDERS_WITH_SITES,
        ),
    )


def browser_download_as_you(fs_scope: Sequence[str] = UNDECLARED_FS_SCOPES) -> CapabilitySpec:
    """``browser.download_as_you``, **HIGH**: ``browser.download``'s, with the browser of your
    accounts — a capability of its own, because a consent is not inherited (ADR 0034): where you
    are signed in, what arrives is content of yours (M13.13)."""
    return _a_file_capability(
        BROWSER_DOWNLOAD_AS_YOU,
        "Downloads one file of a site you declared as you, with the browser of your accounts, "
        "into a file inside the authorised folders.",
        _download_schema(),
        fs_scope,
        _DOWNLOAD_FREE,
        PolicyWords(
            does=(
                "downloads whatever these sites send into these folders, on the Core, as you, in "
                "the browser that keeps your accounts, and replaces a file there when the plan "
                "says so"
            ),
            goes=f"{_DOWNLOAD_GOES}; where you are signed in, what arrives is your own content",
            together=_FOLDERS_WITH_SITES,
        ),
    )


def browser_upload(fs_scope: Sequence[str] = UNDECLARED_FS_SCOPES) -> CapabilitySpec:
    """``browser.upload``, **HIGH**: gives one page of a declared site, in ELA's empty browser,
    one file read under the declared root, and sends it (M13.13, ADR 0066).

    **An upload is judged as an ``fs.read``**, and what leaves the Mac is the content: the question
    names the file's resolved path, its size and its sha256, and a file changed between the
    question and the yes does not leave — under a policy (M13.15, ADR 0071) nobody looks at the
    file before it leaves, it is read once, and the result says what left. ELA reads the bytes
    itself and gives the page the bytes and the name, never the path; from then on the page holds
    a file, and no request of it reaches another origin.
    """
    return _a_file_capability(
        BROWSER_UPLOAD,
        "Gives one page of a site you declared, in ELA's own empty browser, one file of the "
        "authorised folders, and sends it: what it sends cannot be taken back.",
        _upload_schema(),
        fs_scope,
        _UPLOAD_FREE,
        PolicyWords(
            does=(
                "gives these sites any file of these folders, in ELA's own empty browser: nobody "
                "looks at the file before it leaves"
            ),
            goes=(
                "the content of the file leaves this machine for these sites, and is not taken "
                "back: a revocation stops only what comes after"
            ),
            together=_FOLDERS_WITH_SITES,
        ),
    )


def browser_upload_as_you(fs_scope: Sequence[str] = UNDECLARED_FS_SCOPES) -> CapabilitySpec:
    """``browser.upload_as_you``, **HIGH**: ``browser.upload``'s, with the browser of your
    accounts — its own capability, because a consent is not inherited (ADR 0034) (M13.13)."""
    return _a_file_capability(
        BROWSER_UPLOAD_AS_YOU,
        "Gives one page of a site you declared, as you, with the browser of your accounts, one "
        "file of the authorised folders, and sends it: what it sends cannot be taken back.",
        _upload_schema(),
        fs_scope,
        _UPLOAD_FREE,
        PolicyWords(
            does=(
                "gives these sites any file of these folders as you, in the browser that keeps "
                "your accounts: nobody looks at the file before it leaves"
            ),
            goes=(
                "the content of the file leaves this machine for these sites in your name, and is "
                "not taken back: a revocation stops only what comes after"
            ),
            together=_FOLDERS_WITH_SITES,
        ),
    )


def _of_a_project(capability: CapabilityId, description: str) -> CapabilitySpec:
    """A leg of the work on a project: it names the project, and nothing else can be named."""
    return CapabilitySpec(
        id=capability,
        created_at=PROJECTS_INTRODUCED_AT,
        description=description,
        risk=RiskLevel.LOW,
        input_schema={
            "type": "object",
            "properties": {"project": {"type": "string", "pattern": UUID_PATTERN}},
            "required": ["project"],
            "additionalProperties": False,
        },
        requires_authorization=False,
        metadata={"introduced_in": "0.2"},
    )


def memory_learn() -> CapabilitySpec:
    """``memory.learn``, **LOW**: what the person said goes to a model, and what is worth it becomes
    memories in their files (§21, §22; M15.4, ADR 0088).

    **LOW for three things that are true together**, and if one falls it is not any more (§6): the
    person said yes to the page that tells what leaves, and the door of the memory looks at that yes
    before anything; the words go to the provider of the model and to nobody else, under the cap of
    the month; and it writes in the memory and nowhere else.

    **Only ELA may ask for it**, and the sign is ``references``: the plan carries the id of what was
    said, and the words are behind that door until the moment they are used.
    """
    return CapabilitySpec(
        id=MEMORY_LEARN,
        created_at=LEARNING_INTRODUCED_AT,
        description=(
            "Learns from something the user has just said: a model reads it, and what is worth "
            "knowing in months becomes memories in the user's own files."
        ),
        risk=RiskLevel.LOW,
        input_schema={
            "type": "object",
            "properties": {
                "source": {"type": "string", "pattern": UUID_PATTERN},
                "text": {"type": "string", "minLength": 1},
                "day": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
            },
            "required": ["source", "text", "day"],
            "additionalProperties": False,
        },
        references={
            "type": "object",
            "properties": {"source": {"type": "string", "pattern": UUID_PATTERN}},
            "required": ["source"],
            "additionalProperties": False,
        },
        requires_authorization=False,
        metadata={"introduced_in": "0.2"},
    )


def memory_supersede() -> CapabilitySpec:
    """``memory.supersede``, **LOW**: what ELA has just learned goes to a model with the older
    memories near it, and the ones that are not true any more go to the archive (§21, §22; M15.4,
    ADR 0088 §5).

    **LOW for the three things of** :func:`memory_learn`, and only ELA may ask for it, in the same
    way. What it sets aside is not lost: it ends the day before, and the archive keeps it.
    """
    memory: dict[str, JsonValue] = {
        "memory": {"type": "string", "pattern": MEMORY_PATTERN},
        "phrase": {"type": "string", "minLength": 1},
        "day": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
        "seen": {"type": "string", "pattern": "^[0-9a-f]{16}$"},
    }
    return CapabilitySpec(
        id=MEMORY_SUPERSEDE,
        created_at=LEARNING_INTRODUCED_AT,
        description=(
            "Looks at something ELA has just learned beside the older memories near it: a model "
            "says which are not true any more, and those go to the user's archive."
        ),
        risk=RiskLevel.LOW,
        input_schema={
            "type": "object",
            "properties": {
                **memory,
                "older": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": memory,
                        "required": [*memory],
                        "additionalProperties": False,
                    },
                    "minItems": 1,
                    "maxItems": 8,
                },
            },
            "required": [*memory, "older"],
            "additionalProperties": False,
        },
        references={
            "type": "object",
            "properties": {"memory": {"type": "string", "pattern": MEMORY_PATTERN}},
            "required": ["memory"],
            "additionalProperties": False,
        },
        requires_authorization=False,
        metadata={"introduced_in": "0.2"},
    )


def project_plan() -> CapabilitySpec:
    """``project.plan``, **LOW**: makes a project of the user's sentence; or, for one that is there,
    has a session of Claude Code write its goal and its roadmap (§24; M14.7, ADR 0084).

    **LOW, and nothing leaves by it alone**: a project that was just made does nothing until a user
    chooses the model, on the page that says where what the session reads goes. That answer is the
    yes, and it is read in the facts of the project, never in the plan: a leg nobody said yes to is
    refused, whoever wrote the plan. The session only reads and asks."""
    return CapabilitySpec(
        id=PROJECT_PLAN,
        created_at=PROJECTS_INTRODUCED_AT,
        description=(
            "Begins a project from the user's own sentence, and from a folder of theirs if they "
            "name one: ELA then asks them which model to use, and a session of Claude Code writes "
            "a goal and a roadmap they say yes to before any work begins. With `project`, runs the "
            "next session that writes them."
        ),
        risk=RiskLevel.LOW,
        input_schema={
            "type": "object",
            "properties": {
                "phrase": {"type": "string", "minLength": 1, "maxLength": PHRASE_CHARS},
                "folder": {"type": "string", "minLength": 1, "maxLength": SOURCE_CHARS},
                "project": {"type": "string", "pattern": UUID_PATTERN},
            },
            "oneOf": [
                {"required": ["phrase"], "properties": {"project": False}},
                {
                    "required": ["project"],
                    "properties": {"phrase": False, "folder": False},
                },
            ],
            "additionalProperties": False,
        },
        requires_authorization=False,
        metadata={"introduced_in": "0.2"},
    )


def project_work() -> CapabilitySpec:
    """``project.work``, **LOW**: one leg of the stage that comes next in a project (§24; M14.7, ADR
    0084).

    **LOW for three things that are all true, or it is not LOW**: the user's yes to those two files
    and to the model, read in the facts of the project; the fence of the kernel around everything a
    session starts; nothing goes out but to the provider, and the names of the packages to the sites
    the user said yes to."""
    return _of_a_project(
        PROJECT_WORK,
        "Has a session of Claude Code work on the next stage of a project whose goal and roadmap "
        "the user said yes to, on ELA's own copy, inside a fence of the kernel.",
    )


def project_check() -> CapabilitySpec:
    """``project.check``, **LOW**: ELA runs the tests of a stage, and has a session that did not
    write the code judge it (§24; M14.7, ADR 0084). Under the same three conditions of
    :func:`project_work`; who judges can write nothing."""
    return _of_a_project(
        PROJECT_CHECK,
        "Checks the stage a session says is done: its tests and those of every stage before, and "
        "the judgement of a session that did not write it.",
    )


_WORKS: Final = "projects"
_HOSTS: Final = "github.com"
_WRITES: Final = "ela"
"""What a project, a repository and a branch of ELA's begin with, where one is named as a place: the
catalogue is made before any of them is, and its scope is the three (M14.7, ADR 0085 §2)."""


def github_place(project: ProjectId, repository: str, branch: str) -> dict[str, JsonValue]:
    """The arguments of a step on GitHub: **three places, each a target of its own**. A yes, or a
    policy, that named two would hold for the third whatever it is."""
    return {
        "project": f"{_WORKS}/{project}",
        "repository": f"{_HOSTS}/{repository}",
        "branch": branch,
    }


def of_github_place(arguments: Mapping[str, object]) -> tuple[ProjectId, str, str] | None:
    """The project, the repository and the branch that :func:`github_place` wrote, or ``None``."""
    project, repository, branch = (arguments.get(name) for name in _PLACES)
    for name, value in zip(_PLACES, (project, repository, branch), strict=True):
        if not isinstance(value, str) or not is_valid_value(_PLACES[name], value):
            return None
    return (
        ProjectId(UUID(str(project).removeprefix(f"{_WORKS}/"))),
        str(repository).removeprefix(f"{_HOSTS}/"),
        str(branch),
    )


def _shaped(head: str, pattern: str) -> dict[str, JsonValue]:
    """A value of ``pattern`` after its head. **Whole**: for the ``$`` of Python an end of line at
    the end is nothing, and here it would be another name."""
    return {"type": "string", "pattern": f"^(?!.*\\n){head}/{pattern[1:]}"}


_PLACES: Final[Mapping[str, dict[str, JsonValue]]] = {
    "project": _shaped(_WORKS, UUID_PATTERN),
    "repository": _shaped(_HOSTS, REPOSITORY_PATTERN),
    "branch": _shaped(_WRITES, UUID_PATTERN),
}
_ASKS_ALL_THE_SAME: Final = (
    "ELA asks all the same when the repository is public, and while commits of yours from before "
    "it began are not there"
)


def _on_github(
    capability: CapabilityId,
    risk: RiskLevel,
    description: str,
    terms: PolicyTerms | None = None,
    words: PolicyWords | None = None,
) -> CapabilitySpec:
    return CapabilitySpec(
        id=capability,
        created_at=GITHUB_INTRODUCED_AT,
        description=description,
        risk=risk,
        input_schema={
            "type": "object",
            "properties": {name: dict(schema) for name, schema in _PLACES.items()},
            "required": list(_PLACES),
            "additionalProperties": False,
        },
        scope=(_WORKS, _HOSTS, _WRITES),
        scoped_arguments=tuple(_PLACES),
        policy_terms=terms,
        policy_words=words,
        requires_authorization=terms is not None,
        metadata={"introduced_in": "0.2"},
    )


_GITHUB_TERMS: Final = PolicyTerms(limits=(), on_the_core=True, may_be_beyond=True)


def github_push() -> CapabilitySpec:
    """``github.push``, **HIGH**: sends the work of a project to ELA's own branch of a repository
    (§24, §29; M14.7, ADR 0085).

    **What leaves is not taken back**, and with the first of them may leave commits the user never
    sent: that is the ``HIGH``. The three places are ELA's, from the facts of the project; a branch
    that is not the project's own is refused by the tool, and by the adapter after it. Of the merge
    there is no capability."""
    return _on_github(
        GITHUB_PUSH,
        RiskLevel.HIGH,
        "Sends the work of a project that passed ELA's check to ELA's own branch of the "
        "repository of GitHub the user named for it, and to no other name there.",
        _GITHUB_TERMS,
        PolicyWords(
            does=(
                "sends the work of this project to its own branch of this repository, after every "
                f"check of ELA's; {_ASKS_ALL_THE_SAME}"
            ),
            goes="what it sends goes to GitHub, and is not taken back",
        ),
    )


def github_pull_request() -> CapabilitySpec:
    """``github.pull_request``, **MEDIUM**: opens the pull request of ELA's branch, or writes its
    title and its text again (§24, §29; M14.7, ADR 0085). The words are ELA's, and it is closed or
    merged by a person."""
    return _on_github(
        GITHUB_PULL_REQUEST,
        RiskLevel.MEDIUM,
        "Opens the pull request of ELA's branch of a project, or writes its title and its text "
        "again, in ELA's words alone. It merges and closes nothing.",
        _GITHUB_TERMS,
        PolicyWords(
            does=(
                "opens the pull request of this project's branch, and writes in its title and its "
                f"text where the stages are; {_ASKS_ALL_THE_SAME.partition(', and')[0]}"
            ),
            goes="the title and the text go to GitHub, which tells who follows the repository",
        ),
    )


def github_checks() -> CapabilitySpec:
    """``github.checks``, **LOW**: reads what the workflows of the project's own said of the work
    ELA pushed (§24; M14.7, ADR 0085). It starts nothing and changes nothing."""
    return _on_github(
        GITHUB_CHECKS,
        RiskLevel.LOW,
        "Reads how the workflows of a project ended on GitHub, for the commit ELA pushed.",
    )


def production_catalogue(
    *,
    notes_scope: str = DEFAULT_NOTES_SCOPE,
    fs_scope: Sequence[str] = UNDECLARED_FS_SCOPES,
    programs: Sequence[str] = UNDECLARED_PROGRAMS,
    sites: Sequence[str] = UNDECLARED_SITES,
    guided_model: str = UNDECLARED_MODEL,
) -> CapabilityRegistry:
    """What the composition root builds: v0.1's three, plus what the phases after it added.

    This says *when it is used*; :func:`catalogue_v01` says *what it contains*. Both exist and
    neither is redundant, for the reason of ADR 0029 §13: **v0.1 does not get folded into, it
    gets stood beside.** A ``catalogue_v01`` that answered four would be a function that lies,
    and the precedent is M10.1's, where ``/perception`` was left out of the v0.1 route count
    rather than quietly folded into it.
    """
    return CapabilityRegistry(
        (
            *catalogue_v01(notes_scope=notes_scope).specs(),
            perception_capture_screen(),
            perception_read_screen_text(),
            voice_speak(),
            voice_speak_online(),
            # In the order the ADRs added them, which is what the catalogue's table is checked
            # against: a capability is added with an ADR and a row, never by accident.
            perception_listen(),
            fs_read(fs_scope),
            fs_write(fs_scope),
            terminal_run(programs),
            browser_read(sites),
            browser_act(sites),
            browser_guided(sites, guided_model),
            browser_read_as_you(sites),
            browser_act_as_you(sites),
            browser_login(sites),
            browser_guided_as_you(sites, guided_model),
            browser_download(fs_scope),
            browser_download_as_you(fs_scope),
            browser_upload(fs_scope),
            browser_upload_as_you(fs_scope),
            project_plan(),
            project_work(),
            project_check(),
            github_push(),
            github_pull_request(),
            github_checks(),
            memory_learn(),
            memory_supersede(),
        )
    )
