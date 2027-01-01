"""The memory of the schemas says what the real validator says (M9.10, repair 1).

``tests/schemas_once.py`` keeps, for the life of a process, the schemas the real validator said
yes to. What could go wrong is a yes given to a schema nobody looked at — kept by name, kept
before looking, two contents taken for one — or a no that has lost what the validator said. Each
is a mutant of the milestone, and each dies here.
"""

from __future__ import annotations

from typing import Any

import pytest
from jsonschema import Draft7Validator, Draft202012Validator
from jsonschema.exceptions import SchemaError

from ela.permissions import InvalidCapabilityError, check_capability, production_catalogue
from ela.permissions.capabilities import _plain
from tests import schemas_once
from tests.domain.examples import CAPABILITY_SPEC

BROKEN = {"type": "object", "properties": {"path": {"type": "not-a-type"}}}
"""A schema the metaschema refuses, three steps down: a refusal with a path."""


def refusal(check: Any, schema: Any) -> SchemaError | None:
    try:
        check(Draft202012Validator, schema)
    except SchemaError as error:
        return error
    return None


def said(error: SchemaError | None) -> Any:
    """All a refusal says, comparable: its class, its message, its paths, its cause."""
    if error is None:
        return None
    paths = (list(error.path), list(error.schema_path))
    return type(error), error.message, *paths, error.cause, error.instance


@pytest.fixture
def looked_at(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """What the real validator is asked from here on, with a memory that starts empty."""
    asked: list[str] = []
    real = schemas_once.REAL

    def watched(cls: Any, schema: Any, *rest: Any, **named: Any) -> None:
        asked.append(repr(schema))
        real(cls, schema, *rest, **named)

    monkeypatch.setattr(schemas_once, "accepted", set())
    monkeypatch.setattr(schemas_once, "REAL", watched)
    return asked


def test_the_whole_catalogue_and_a_broken_schema_have_the_verdict_of_the_real_validator() -> None:
    schemas = [_plain(spec.input_schema) for spec in production_catalogue().specs()]
    real = said(refusal(schemas_once.REAL, BROKEN))

    assert schemas
    assert [refusal(schemas_once.REAL, one) for one in schemas] == [None] * len(schemas)
    assert real is not None
    for _ in range(2):
        assert [refusal(schemas_once.once, one) for one in schemas] == [None] * len(schemas)
        assert said(refusal(schemas_once.once, BROKEN)) == real


def test_the_suite_asks_the_real_validator_once_for_a_content(looked_at: list[str]) -> None:
    """The memory is installed, and two contents are never taken for one: the values ``==`` holds
    equal, the same keys with other values, the same words in another place."""
    each: list[Any] = [
        *({"const": value} for value in (1, True, 1.0, "1", "True", None, "None", [1], {"a": 1})),
        {"type": "object", "properties": {"path": {"type": "string"}}},
        {"type": "object", "properties": {"path": {"type": "integer"}}},
        {"type": "object", "properties": {"text": {"type": "string"}}},
    ]
    for _ in range(3):
        for one in each:
            Draft202012Validator.check_schema(one)

    assert looked_at == [repr(one) for one in each]


def test_a_refused_content_is_looked_at_every_time(looked_at: list[str]) -> None:
    for _ in range(3):
        with pytest.raises(SchemaError):
            Draft202012Validator.check_schema(BROKEN)

    assert looked_at == [repr(BROKEN)] * 3


def test_what_the_memory_does_not_read_goes_to_the_real_validator_every_time(
    looked_at: list[str],
) -> None:
    """Another draft, an argument more, a type whose ``repr`` is somebody else's: not kept."""

    class Word(str):
        def __repr__(self) -> str:
            return "'string'"

    for _ in range(2):
        Draft202012Validator.check_schema({"type": Word("string")})
        Draft202012Validator.check_schema({"type": "string"}, format_checker=None)

    assert looked_at == [repr({"type": "string"})] * 4
    assert schemas_once.accepted == set()
    with pytest.raises(SchemaError):
        Draft202012Validator.check_schema({"type": Word("not-a-type")})
    Draft7Validator.check_schema({"type": "string"})
    assert schemas_once.accepted == set()


def test_a_class_with_a_metaschema_of_its_own_is_not_answered_by_this_memory(
    looked_at: list[str],
) -> None:
    """It inherits ``check_schema``, and what it refuses this one has already accepted."""
    with pytest.warns(DeprecationWarning, match="Subclassing validator classes"):

        class Titled(Draft202012Validator):
            META_SCHEMA = {"required": ["title"]}

    Draft202012Validator.check_schema({"type": "string"})
    assert schemas_once.accepted == {repr({"type": "string"})}
    with pytest.raises(SchemaError, match="'title' is a required property"):
        Titled.check_schema({"type": "string"})


def test_a_refused_specification_keeps_its_class_its_message_and_its_cause() -> None:
    """Asked of ``check_capability``, whole, as the catalogue asks it."""
    broken = CAPABILITY_SPEC.model_copy(update={"input_schema": BROKEN})
    for _ in range(2):
        with pytest.raises(
            InvalidCapabilityError, match="is not a valid JSON Schema: 'not-a-type'"
        ) as refused:
            check_capability(broken)
        cause = refused.value.__cause__
        assert isinstance(cause, SchemaError)
        assert list(cause.path) == ["properties", "path", "type"]


def test_an_accepted_schema_does_not_spare_the_rest_of_the_specification() -> None:
    """What the memory spares is the metaschema, and nothing ``check_capability`` asks after it."""
    check_capability(CAPABILITY_SPEC)
    for changes in ({"scope": ("/absolute",)}, {"prompt_arguments": ("missing",)}):
        with pytest.raises(InvalidCapabilityError):
            check_capability(CAPABILITY_SPEC.model_copy(update=changes))
