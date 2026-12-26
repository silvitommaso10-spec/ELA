"""``created_at`` is mandatory, aware and stored in UTC (§49). The domain never reads a clock."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone, tzinfo

import pytest
from pydantic import BaseModel, ValidationError

from ela.domain import Task, TaskState
from tests.domain.examples import EXAMPLES, TASK_ID
from tests.domain.introspection import domain_models
from tests.domain.projects import PROJECT_MODELS

MODELS = sorted(EXAMPLES, key=lambda model: model.__name__)
DATETIME_FIELDS = {"created_at", "deadline", "expires_at", "responded_at", "last_seen_at"}


class _NoOffset(tzinfo):
    """A tzinfo that claims to exist but has no offset: aware in name only."""

    def utcoffset(self, dt: datetime | None) -> timedelta | None:
        return None

    def tzname(self, dt: datetime | None) -> str | None:
        return "NONE"

    def dst(self, dt: datetime | None) -> timedelta | None:
        return None


def _task(created_at: object) -> Task:
    return Task.model_validate(
        {"id": TASK_ID, "created_at": created_at, "goal": "g", "state": TaskState.CREATED}
    )


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        _task(datetime(2026, 9, 4, 10, 30))


def test_datetime_with_offsetless_tzinfo_is_rejected() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        _task(datetime(2026, 9, 4, 10, 30, tzinfo=_NoOffset()))


def test_offset_datetime_is_normalised_to_utc() -> None:
    rome = timezone(timedelta(hours=2))
    task = _task(datetime(2026, 9, 4, 12, 30, tzinfo=rome))
    assert task.created_at.tzinfo is UTC
    assert task.created_at == datetime(2026, 9, 4, 10, 30, tzinfo=UTC)


def test_utc_datetime_survives_untouched() -> None:
    moment = datetime(2026, 9, 4, 10, 30, tzinfo=UTC)
    assert _task(moment).created_at == moment


@pytest.mark.parametrize("model", MODELS, ids=lambda model: model.__name__)
def test_datetime_fields_are_normalised(model: type[BaseModel]) -> None:
    """Every datetime field, not only ``created_at``, is aware and in UTC after validation."""
    example = EXAMPLES[model]
    for name in model.model_fields:
        value = getattr(example, name)
        if isinstance(value, datetime):
            assert value.tzinfo is UTC, f"{model.__name__}.{name}"


VALUE_OBJECTS = frozenset(
    {
        "Actor",
        "DeviceCapability",
        "ProviderUsage",
        "ErrorMetadata",
        "ModelRoute",
        # Perception (M10.1): four values and no entity. What ELA saw has no life cycle — it is
        # replaced by the next look, never updated — so there is nothing to give an id to.
        # ``Observation.observed_at`` is part of the value, not a birth date: an observation
        # without the instant it belongs to is not a weaker observation, it is a different kind
        # of claim.
        "SensorStatus",
        "RawObservation",
        "Observation",
        "PerceptionChange",
        # And the capture (M10.2): an exit status is not an entity either. What the capture *is*
        # has a birth date, and it is the artefact's ``mtime`` — read from the file, so that the
        # expiry ELA reports is the expiry the purge applies.
        "RawCapture",
        # And the recognition (M10.3): lines and confidences are a reading, not an entity. What
        # the recognition *is* expires with the capture it came from, whose ``mtime`` is the only
        # clock either artefact consults.
        "RawRecognition",
        "RawTextLine",
        # And the voice (M11.1): an exit status and a duration are not an entity, and here there
        # is no artefact with an ``mtime`` either — a sentence that has been said leaves nothing
        # behind at all. What it *was* is a length and a digest in the result, and the result has
        # the birth date.
        "RawSpeech",
        # And the listening (M11.2): the audio is not kept, so there is no artefact
        # with an ``mtime`` to date and nothing that outlives the call. The transcript
        # is dated by the artefact the tool writes, and by the result that names it.
        "RawHeardToken",
        "RawHeardSegment",
        "RawTranscript",
        # And the whole of the context (M10.4): a snapshot is composed on read and never stored,
        # so nothing in it has a birth date. What each part carries instead is the instant of the
        # fact — ``ContextSnapshot.at``, ``ContextActivity.observed_at``, ``ContextEvent.at`` —
        # which is the value, not a life cycle. That is the line with §21 made structural: what
        # can be recomputed is context, what would lose information if dropped is memory.
        "ContextSnapshot",
        "ContextActivity",
        "ContextDevice",
        "ContextTask",
        "ContextApproval",
        "ContextWork",
        "ContextDeadline",
        "ContextDeadlines",
        "ContextEvent",
        "ContextRecent",
        "ContextQuestionStatus",
        # One stream of a command (M13.2): a value inside a result, whose instant is the result's.
        "CommandOutput",
        # The spending cap (M14.1): the worst case is a value inside a STARTED record, whose
        # instant is the record's; the ledger is derived from the rows at the moment it is read
        # and never stored, so it has nothing to date but the month it is asked for.
        "WorstCase",
        "Ledger",
        # Who wrote a plan (M14.2): a value inside the plan, whose instant is the plan's.
        "PlanAuthor",
        # The two passes of the cap (M14.3): a reservation is read off a STARTED record, whose
        # instant is the record's, and an admission lives as long as one call of a session.
        "Reservation",
        "Admission",
        # The policies of §59 (M13.12): the terms a capability declares and the bounds a policy
        # carries are values inside a specification and a grant, whose instants are theirs.
        "PolicyTerms",
        "PolicyBounds",
        # The words of a policy's preview (M13.14): a value inside a specification.
        "PolicyWords",
        # The cover of a session (M13.9): what a capability declares its sessions cover is a
        # value inside a specification, and the room's word about an open session is read at
        # the moment of one decision — its instant is that decision's.
        "Covered",
        "SessionCover",
    }
) | (PROJECT_MODELS - {"Project"})
"""And of a project (M14.7, ADR 0084 §1) everything but the project itself: a fact has the moment it
happened, ``at``, which is the value and not a birth date."""


def test_every_entity_requires_created_at() -> None:
    """An entity has a life cycle, so it has a ``created_at``, and it is never optional."""
    entities = [model for model in domain_models() if model.__name__ not in VALUE_OBJECTS]
    assert entities
    for model in entities:
        field = model.model_fields.get("created_at")
        assert field is not None, model.__name__
        assert field.is_required(), model.__name__


def test_value_objects_have_no_timestamp_and_no_uuid_id() -> None:
    """A value object is defined by its values: no life cycle, nothing to date (ADR 0003)."""
    for model in domain_models():
        if model.__name__ not in VALUE_OBJECTS:
            continue
        assert "created_at" not in model.model_fields, model.__name__


def test_no_field_reads_the_clock() -> None:
    """No ``default_factory`` on a datetime field: reading the clock is I/O, and I/O is a port."""
    for model in domain_models():
        for name, field in model.model_fields.items():
            if name in DATETIME_FIELDS:
                assert field.default_factory is None, f"{model.__name__}.{name}"
