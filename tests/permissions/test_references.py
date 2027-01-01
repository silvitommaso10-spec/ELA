"""A capability whose plan carries ids in place of words (M15.4, ADR 0088 §2): what the catalogue
refuses at start-up. Each refusal is one way by which a word of the person's would be kept, or asked
about, where a memory may not be."""

from __future__ import annotations

import re
from typing import Any

import pytest

from ela.domain import CapabilityId, CapabilitySpec, Covered, RiskLevel
from ela.memory import written
from ela.permissions.capabilities import (
    ID_PATTERNS,
    MEMORY_PATTERN,
    UUID_PATTERN,
    InvalidCapabilityError,
    check_capability,
)
from tests.domain.examples import NOW

WORDS: dict[str, Any] = {
    "type": "object",
    "properties": {"said": {"type": "string"}, "secret": {"type": "boolean"}},
    "required": ["said"],
    "additionalProperties": False,
}


def _ids(**properties: str) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            name: {"type": "string", "pattern": pattern} for name, pattern in properties.items()
        },
        "required": list(properties),
        "additionalProperties": False,
    }


SPEC = CapabilitySpec(
    id=CapabilityId("test.learns"),
    created_at=NOW,
    description="d",
    risk=RiskLevel.LOW,
    input_schema=WORDS,
    references=_ids(source=UUID_PATTERN),
    requires_authorization=False,
)


def _with(**changes: Any) -> CapabilitySpec:
    return SPEC.model_copy(update=changes)


def test_a_plan_of_ids_is_taken() -> None:
    check_capability(SPEC)
    check_capability(_with(references=_ids(source=UUID_PATTERN, memory=MEMORY_PATTERN)))


def test_every_other_capability_has_none() -> None:
    check_capability(_with(references={}, risk=RiskLevel.MEDIUM, prompt_arguments=("said",)))


ONE = _ids(source=UUID_PATTERN)
NOT_IDS: dict[str, dict[str, Any]] = {
    "a word": _ids(said="^.*$"),
    "any string": {**ONE, "properties": {"source": {"type": "string"}}},
    "a number": {**ONE, "properties": {"source": {"type": "integer"}}},
    "one that may be anything": {**ONE, "properties": {"source": True}},
    "one of a word beside": {
        **ONE,
        "properties": {**ONE["properties"], "said": {"type": "string"}},
        "required": ["source", "said"],
    },
    "one that may be missing": {**ONE, "required": []},
    "others beside": {**ONE, "additionalProperties": True},
    "others not spoken of": {k: v for k, v in ONE.items() if k != "additionalProperties"},
    "a word at the side": {**ONE, "patternProperties": {"^s": {"type": "string"}}},
    "nothing at all": _ids(),
    "an id that says more": {
        **ONE,
        "properties": {"source": {"type": "string", "pattern": UUID_PATTERN, "default": "x"}},
    },
}


@pytest.mark.parametrize("references", NOT_IDS.values(), ids=NOT_IDS)
def test_what_is_not_only_ids_is_refused(references: dict[str, Any]) -> None:
    with pytest.raises(InvalidCapabilityError, match="references are ids") as refused:
        check_capability(_with(references=references))
    assert refused.value.capability_id == SPEC.id


def test_what_is_not_a_schema_is_refused_by_its_name() -> None:
    with pytest.raises(InvalidCapabilityError, match="references is not a valid JSON Schema"):
        check_capability(_with(references={"type": "nope"}))


WAYS: dict[str, dict[str, Any]] = {
    "prompt arguments": {"prompt_arguments": ("said",)},
    "scoped arguments": {"scoped_arguments": ("said",), "scope": ("notes/**",)},
    "a cover of its sessions": {
        "covers": (Covered(capability_id=CapabilityId("test.echo"), input_schema={}),)
    },
    "a sensor": {"activates_sensor": True},
    "an authorization": {"requires_authorization": True},
    "a MEDIUM risk": {"risk": RiskLevel.MEDIUM},
    "a SAFE risk": {"risk": RiskLevel.SAFE},
}


@pytest.mark.parametrize(("name", "changes"), WAYS.items(), ids=WAYS)
def test_no_way_out_for_the_words(name: str, changes: dict[str, Any]) -> None:
    with pytest.raises(InvalidCapabilityError, match=f"references may not have {name}$"):
        check_capability(_with(**changes))


def test_the_form_of_an_id_is_the_one_ela_makes() -> None:
    """The id of a memory is written by the memory, which the catalogue may not import."""
    assert {UUID_PATTERN, MEMORY_PATTERN} == ID_PATTERNS
    assert f"^{written._ID}$" == MEMORY_PATTERN
    assert re.search(MEMORY_PATTERN, "abcd2345") and not re.search(MEMORY_PATTERN, "ciabatte")
