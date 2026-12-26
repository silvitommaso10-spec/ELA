"""Immutability is deep: fields cannot be reassigned and their contents cannot be mutated."""

from __future__ import annotations

from collections.abc import Mapping

import pytest
from pydantic import BaseModel, ValidationError

from ela.domain import CapabilitySpec, Device, TaskPlan
from tests.domain.examples import EXAMPLES
from tests.domain.projects import PROJECT_MODELS

MODELS = sorted(EXAMPLES, key=lambda model: model.__name__)


@pytest.mark.parametrize("model", MODELS, ids=lambda model: model.__name__)
def test_assignment_is_rejected(model: type[BaseModel]) -> None:
    example = EXAMPLES[model]
    for name in model.model_fields:
        with pytest.raises(ValidationError, match="frozen"):
            setattr(example, name, getattr(example, name))


@pytest.mark.parametrize("model", MODELS, ids=lambda model: model.__name__)
def test_sequences_are_tuples(model: type[BaseModel]) -> None:
    example = EXAMPLES[model]
    for name in model.model_fields:
        value = getattr(example, name)
        assert not isinstance(value, list | set | dict), f"{model.__name__}.{name}"


def _payloads(model: type[BaseModel]) -> list[Mapping[str, object]]:
    example = EXAMPLES[model]
    return [
        value for name in model.model_fields if isinstance(value := getattr(example, name), Mapping)
    ]


MODELS_WITH_PAYLOAD = [model for model in MODELS if _payloads(model)]


@pytest.mark.parametrize("model", MODELS_WITH_PAYLOAD, ids=lambda model: model.__name__)
def test_json_payloads_cannot_be_mutated(model: type[BaseModel]) -> None:
    for payload in _payloads(model):
        with pytest.raises(TypeError):
            payload["intruder"] = "no"  # type: ignore[index]


def test_models_without_a_json_payload_are_the_expected_ones() -> None:
    """A payload is opt-in, and every model here is fully typed and needs none.

    ``TaskStep`` left this list in M6.3: ``arguments`` is a JSON payload (ADR 0018), and it is
    frozen like every other one — a plan that could be edited in place after the Guardian read
    it would be a plan nobody decided about. ``ModelRoute`` joined it in M7.3: a route is four
    declared values, and a metadata bag on a routing decision would be a place to smuggle in a
    choice the policy did not make (ADR 0022 §2).

    Three of the four perception models joined in M10.1, and for them it is a §57 property
    rather than a preference: a free-form bag on an observation is exactly where a window
    title, a filename or a transcript would eventually be put "just for context". What ELA
    perceives is the declared fields and nothing else, and the milestone that first reads
    content will have to add a typed field and argue for it.

    ``Observation`` is **not** here, and that is the point rather than an exception: its
    ``permissions`` is a mapping, so it is checked by the test above like every other
    payload — which is how the frozen permissions map gets proved instead of assumed.

    The context models joined in M10.4, all eleven of them, and for the same §57 reason: a
    free-form bag on a snapshot is where a window title or a fragment of recognised text would
    be put "just for context". ``ContextActivity`` and ``ContextWork`` are **not** in this list
    and that is again the point — their ``permissions`` and ``states`` are mappings, so both are
    proved frozen by the test above rather than promised to be.

    ``Enrollment`` joined in M12.1 without a bag, and for the reason rule 46 exists: a free-form
    mapping on the one entity that stands for a secret is where the code itself would one day be
    kept "for debugging". What it holds is the hash, the level the user imposed, and the node it
    gave birth to.

    ``Assignment`` joined in M12.2 without a bag, and for the reason its arguments are not copied
    into it (ADR 0038): it is the first entity that crosses to a machine that is not this one, and
    a free-form mapping on it is where the user's content would one day be put "for the node's
    convenience". The call is the decision it carries and the step's arguments, read by reference.
    The decision's own ``metadata`` is the Guardian's, and is checked where the decision is.

    ``CommandOutput`` joined in M13.2 without a bag: it holds what a program printed, and a mapping
    beside it would be a second place for the output to go. Its numbers are typed and checked
    against each other; the text is the head and the tail, and nothing else.

    ``WorstCase`` and ``Ledger`` joined in M14.1 without a bag: they are amounts and counts, and a
    mapping beside them would be where the call's input or the answer would one day be put next to
    what it cost — the money says why a call was denied, never what it said (§57; ADR 0057).

    ``PlanAuthor`` joined in M14.2 without a bag: who wrote a plan is three names, a result and a
    model, and a mapping beside them would be where the answer of the model would one day be put
    next to its author (ADR 0021 §7; ADR 0058).

    ``Reservation`` and ``Admission`` joined in M14.3 without a bag: they are the two passes of the
    cap, amounts and counts and a model's name, and a mapping beside them would be where a call's
    body would one day be put next to what it may cost (§57; ADR 0060).

    ``PolicyTerms`` joined in M13.12 without a bag: it is the declaration of what a policy must
    bound, names of arguments and two names, and a mapping beside it would be where a limit nobody
    declared would one day be put (§59; ADR 0062). ``PolicyBounds`` carries one — the limits, by
    name — and is checked where the others are.

    ``Question`` joined in M14.7 without a bag: what a session asked and what the user answered are
    typed fields of the store, and a mapping beside them would be where the words of either would
    one day go on to the audit (ADR 0083 §9).

    ``PolicyWords`` joined in M13.14 without a bag: two sentences a preview shows, and a mapping
    beside them would be where a third, undeclared promise would one day be put (ADR 0068).

    A project and its facts joined in M14.7 without a bag, all of them (ADR 0084 §1): what can
    happen to a project is a closed list of facts, and a mapping in one would be a fact nobody
    declared.
    """
    without = sorted(model.__name__ for model in MODELS if not _payloads(model))
    assert [name for name in without if name not in PROJECT_MODELS] == [
        "Actor",
        "Admission",
        "Assignment",
        "CommandOutput",
        "ContextApproval",
        "ContextDeadline",
        "ContextDeadlines",
        "ContextDevice",
        "ContextEvent",
        "ContextQuestionStatus",
        "ContextRecent",
        "ContextSnapshot",
        "ContextTask",
        "Enrollment",
        "Ledger",
        "ModelRoute",
        "PerceptionChange",
        "PlanAuthor",
        "PolicyTerms",
        "PolicyWords",
        "ProviderUsage",
        "Question",
        "RawCapture",
        "RawHeardSegment",
        "RawHeardToken",
        "RawObservation",
        "RawRecognition",
        "RawSpeech",
        "RawTextLine",
        "RawTranscript",
        "Reservation",
        "SensorStatus",
        "SessionCover",
        "WorstCase",
    ]
    assert set(without) >= PROJECT_MODELS


def test_nested_mapping_is_frozen_too() -> None:
    """A dict inside a payload is frozen as well: shallow immutability would be a lie."""
    properties = EXAMPLES[CapabilitySpec].input_schema["properties"]
    assert isinstance(properties, Mapping)
    with pytest.raises(TypeError):
        properties["path"] = "no"  # type: ignore[index]


def test_nested_array_becomes_a_tuple() -> None:
    device = EXAMPLES[Device]
    families = device.capabilities[0].attributes["families"]
    assert families == ("ada", "hopper")
    assert isinstance(families, tuple)


def test_nested_models_are_frozen() -> None:
    step = EXAMPLES[TaskPlan].steps[0]
    with pytest.raises(ValidationError, match="frozen"):
        step.goal = "other"


def test_model_copy_produces_a_new_frozen_model() -> None:
    """Changing an entity means building another one, which is again immutable."""
    device = EXAMPLES[Device]
    renamed = device.model_copy(update={"name": "Windows"})
    assert renamed.name == "Windows"
    assert device.name == "MacBook"
    with pytest.raises(ValidationError, match="frozen"):
        renamed.name = "again"
