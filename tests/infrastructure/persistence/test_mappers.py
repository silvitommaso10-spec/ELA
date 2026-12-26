"""The mapper is a bijection, and it forgets no field (ADR 0006 §5)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest
from hypothesis import given, settings
from pydantic import BaseModel
from sqlalchemy import Table

from ela.domain import (
    Approval,
    Assignment,
    AuditEvent,
    Authorization,
    Device,
    Enrollment,
    ExecutionResult,
    PlanAuthor,
    PlanAuthorKind,
    Project,
    ProjectEvent,
    ProjectEventId,
    ProjectFact,
    Question,
    Task,
    TaskEvent,
    TaskPlan,
)
from ela.infrastructure.persistence.mappers import (
    approval_to_row,
    approval_values,
    assignment_to_row,
    assignment_values,
    audit_event_to_row,
    audit_event_values,
    authorization_to_row,
    authorization_values,
    device_to_row,
    device_values,
    enrollment_to_row,
    event_to_row,
    plan_to_row,
    plan_values,
    project_event_to_row,
    project_event_values,
    project_to_row,
    project_values,
    question_to_row,
    question_values,
    result_to_row,
    result_values,
    row_to_approval,
    row_to_assignment,
    row_to_audit_event,
    row_to_authorization,
    row_to_device,
    row_to_enrollment,
    row_to_event,
    row_to_plan,
    row_to_project,
    row_to_project_event,
    row_to_question,
    row_to_result,
    row_to_task,
    task_to_row,
    task_values,
)
from ela.infrastructure.persistence.orm import (
    ApprovalRow,
    AssignmentRow,
    AuditEventRow,
    AuthorizationRow,
    DeviceRow,
    ExecutionResultRow,
    ProjectEventRow,
    ProjectRow,
    QuestionRow,
    TaskEventRow,
    TaskPlanRow,
    TaskRow,
)
from tests.contracts.test_approval_store import PENDING
from tests.contracts.test_execution_result_store import BARE as BARE_RESULT
from tests.contracts.test_question_store import OPEN as OPEN_QUESTION
from tests.contracts.test_task_repository import CHILD
from tests.domain.examples import (
    APPROVAL,
    ASSIGNMENT,
    AUDIT_EVENT,
    DEVICE,
    ENROLLMENT,
    ERROR_METADATA,
    EXECUTION_RESULT,
    MODEL_AUTHOR,
    POLICY_AUTHORIZATION,
    QUESTION,
    SINGLE_USE_AUTHORIZATION,
    TASK,
    TASK_EVENT,
    TASK_PLAN,
    WAITING_ENROLLMENT,
)
from tests.domain.projects import FACTS, PROJECT
from tests.domain.strategies import MODEL_STRATEGIES

BARE_TASK = Task(id=TASK.id, created_at=TASK.created_at, goal="bare", state=TASK.state)
BARE_EVENT = TaskEvent(
    id=TASK_EVENT.id,
    created_at=TASK_EVENT.created_at,
    task_id=TASK.id,
    event_type=TASK_EVENT.event_type,
)
BARE_DEVICE = Device(
    id=DEVICE.id,
    created_at=DEVICE.created_at,
    name="bare",
    os=DEVICE.os,
    role=DEVICE.role,
    availability=DEVICE.availability,
    status=DEVICE.status,
    privacy=DEVICE.privacy,
)
BARE_PLAN = TaskPlan(
    id=TASK_PLAN.id,
    created_at=TASK_PLAN.created_at,
    task_id=TASK.id,
    goal="bare",
    author=PlanAuthor(by=PlanAuthorKind.HAND),
)
MODEL_PLAN = TASK_PLAN.model_copy(update={"author": MODEL_AUTHOR})
FAILED_AUDIT_EVENT = AUDIT_EVENT.model_copy(update={"error": ERROR_METADATA, "usage": None})
BARE_AUDIT_EVENT = AuditEvent(
    id=AUDIT_EVENT.id,
    created_at=AUDIT_EVENT.created_at,
    event_type=AUDIT_EVENT.event_type,
    actor=AUDIT_EVENT.actor,
    summary="bare",
)

# ----------------------------------------------------------------------------------------
# Round trips
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("task", [TASK, CHILD, BARE_TASK], ids=["full", "child", "bare"])
def test_task_round_trip(task: Task) -> None:
    assert row_to_task(task_to_row(task)) == task


@pytest.mark.parametrize("event", [TASK_EVENT, BARE_EVENT], ids=["full", "bare"])
def test_event_round_trip(event: TaskEvent) -> None:
    assert row_to_event(event_to_row(event)) == event


@pytest.mark.parametrize(
    "plan", [TASK_PLAN, BARE_PLAN, MODEL_PLAN], ids=["with-steps", "bare", "by-the-model"]
)
def test_plan_round_trip(plan: TaskPlan) -> None:
    assert row_to_plan(plan_to_row(plan)) == plan


def test_a_plan_by_hand_is_stored_as_the_column_s_default() -> None:
    """The author of a plan written by hand is the ``server_default`` of ``0014``, byte for byte in
    JSON: a row the mapper wrote and a row written before the column read the same."""
    assert plan_to_row(BARE_PLAN).author == {"by": "HAND"}


@pytest.mark.parametrize(
    "authorization",
    [SINGLE_USE_AUTHORIZATION, POLICY_AUTHORIZATION],
    ids=["single-use", "policy"],
)
def test_authorization_round_trip(authorization: Authorization) -> None:
    assert row_to_authorization(authorization_to_row(authorization)) == authorization


@pytest.mark.parametrize(
    "event",
    [AUDIT_EVENT, FAILED_AUDIT_EVENT, BARE_AUDIT_EVENT],
    ids=["with-usage", "with-error", "bare"],
)
def test_audit_event_round_trip(event: AuditEvent) -> None:
    assert row_to_audit_event(audit_event_to_row(event)) == event


@pytest.mark.parametrize("approval", [APPROVAL, PENDING], ids=["answered", "pending"])
def test_approval_round_trip(approval: Approval) -> None:
    assert row_to_approval(approval_to_row(approval)) == approval


@pytest.mark.parametrize("question", [QUESTION, OPEN_QUESTION], ids=["heard", "open"])
def test_question_round_trip(question: Question) -> None:
    assert row_to_question(question_to_row(question)) == question


@pytest.mark.parametrize("result", [EXECUTION_RESULT, BARE_RESULT], ids=["full", "bare"])
def test_result_round_trip(result: ExecutionResult) -> None:
    assert row_to_result(result_to_row(result)) == result


@pytest.mark.parametrize("device", [DEVICE, BARE_DEVICE], ids=["full", "bare"])
def test_device_round_trip(device: Device) -> None:
    assert row_to_device(device_to_row(device)) == device


# ``deadline=None`` as in the other property tests: Hypothesis fails an example that takes
# longer than 200ms, and a runner under load is not a bug in the code under test.
@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[Device])
def test_any_device_round_trips(device: BaseModel) -> None:
    assert isinstance(device, Device)
    assert row_to_device(device_to_row(device)) == device


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[Approval])
def test_any_approval_round_trips(approval: BaseModel) -> None:
    assert isinstance(approval, Approval)
    assert row_to_approval(approval_to_row(approval)) == approval


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[ExecutionResult])
def test_any_result_round_trips(result: BaseModel) -> None:
    assert isinstance(result, ExecutionResult)
    assert row_to_result(result_to_row(result)) == result


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[Task])
def test_any_task_round_trips(task: BaseModel) -> None:
    assert isinstance(task, Task)
    assert row_to_task(task_to_row(task)) == task


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[TaskEvent])
def test_any_event_round_trips(event: BaseModel) -> None:
    assert isinstance(event, TaskEvent)
    assert row_to_event(event_to_row(event)) == event


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[TaskPlan])
def test_any_plan_round_trips(plan: BaseModel) -> None:
    assert isinstance(plan, TaskPlan)
    assert row_to_plan(plan_to_row(plan)) == plan


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[Authorization])
def test_any_authorization_round_trips(authorization: BaseModel) -> None:
    assert isinstance(authorization, Authorization)
    assert row_to_authorization(authorization_to_row(authorization)) == authorization


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[AuditEvent])
def test_any_audit_event_round_trips(event: BaseModel) -> None:
    assert isinstance(event, AuditEvent)
    assert row_to_audit_event(audit_event_to_row(event)) == event


# ----------------------------------------------------------------------------------------
# What a row holds
# ----------------------------------------------------------------------------------------


def test_rows_store_enum_values_and_plain_json() -> None:
    row = task_to_row(TASK)
    assert row.state == "PLANNING"
    assert type(row.metadata_) is dict
    assert isinstance(row.id, UUID)
    event = event_to_row(TASK_EVENT)
    assert (event.previous_state, event.new_state) == ("CREATED", "PLANNING")
    assert type(authorization_to_row(SINGLE_USE_AUTHORIZATION).scope) is list


def test_a_plan_row_stores_the_steps_as_one_json_array() -> None:
    row = plan_to_row(TASK_PLAN)
    assert type(row.steps) is list and len(row.steps) == len(TASK_PLAN.steps) == 2
    assert row.steps[1]["id"] == str(TASK_PLAN.steps[1].id)
    assert row.steps[1]["dependencies"] == [str(TASK_PLAN.steps[1].dependencies[0])]
    assert row.steps[0]["dependencies"] == []


def test_a_new_authorization_row_has_no_uses_yet() -> None:
    assert "uses" not in authorization_values(SINGLE_USE_AUTHORIZATION)


def test_an_audit_row_stores_the_actor_in_two_columns_and_value_objects_as_json() -> None:
    row = audit_event_to_row(AUDIT_EVENT)
    assert (row.actor_kind, row.actor_id) == ("ELA", "ela")
    assert row.event_type == "TOOL_EXECUTED"
    assert type(row.usage) is dict and row.usage["cost"] == "0.0123"  # Decimal as a string
    assert row.error is None
    assert type(row.payload) is dict
    failed = audit_event_to_row(FAILED_AUDIT_EVENT)
    assert type(failed.error) is dict and failed.error["device_id"] == str(ERROR_METADATA.device_id)


def test_a_new_audit_row_has_no_hashes_yet() -> None:
    """The chain columns belong to the log, which sets them under the write lock."""
    values = audit_event_values(AUDIT_EVENT)
    assert "prev_hash" not in values and "row_hash" not in values


# ----------------------------------------------------------------------------------------
# No forgotten field: model fields == columns the mapper writes (minus the store's own)
# ----------------------------------------------------------------------------------------

#: Columns the store keeps on its own behalf and no entity carries. ``secret_hash`` is the
#: registry's (M12.1): a node's hash is a column, never a field of ``Device`` (rule 46).
STORE_OWNED = {"seq", "uses", "prev_hash", "row_hash", "secret_hash"}
#: A domain field stored as more than one column (the actor, ADR 0003: "who" stays queryable).
SPLIT_FIELDS = {"actor": {"actor_kind", "actor_id"}}


def _column_names(table: Table) -> set[str]:
    return {column.name for column in table.columns} - STORE_OWNED


def unmapped(model: type[BaseModel], values: dict[str, Any], table: Table) -> set[str]:
    """Fields of ``model`` that the mapper does not write, plus columns it writes that the
    model does not have. Empty means the mapper and the model agree."""
    written = {"metadata" if key == "metadata_" else key for key in values}
    fields: set[str] = set()
    for field in model.model_fields:
        fields |= SPLIT_FIELDS.get(field, {field})
    return (fields ^ written) | (written ^ _column_names(table))


def test_task_mapper_covers_every_field() -> None:
    assert unmapped(Task, task_values(TASK), TaskRow.__table__) == set()


def test_event_mapper_covers_every_field() -> None:
    row = event_to_row(TASK_EVENT)
    values = {c.key: getattr(row, c.key) for c in TaskEventRow.__mapper__.column_attrs}
    values.pop("seq")
    assert unmapped(TaskEvent, values, TaskEventRow.__table__) == set()


def test_plan_mapper_covers_every_field() -> None:
    assert unmapped(TaskPlan, plan_values(TASK_PLAN), TaskPlanRow.__table__) == set()


def test_authorization_mapper_covers_every_field() -> None:
    table = AuthorizationRow.__table__
    assert unmapped(Authorization, authorization_values(SINGLE_USE_AUTHORIZATION), table) == set()


def test_audit_event_mapper_covers_every_field() -> None:
    table = AuditEventRow.__table__
    assert unmapped(AuditEvent, audit_event_values(AUDIT_EVENT), table) == set()


def test_approval_mapper_covers_every_field() -> None:
    assert unmapped(Approval, approval_values(APPROVAL), ApprovalRow.__table__) == set()


EVENT = ProjectEventId(UUID(int=77))


def test_project_round_trip() -> None:
    for project in (PROJECT, PROJECT.model_copy(update={"source": None})):
        assert row_to_project(project_to_row(project)) == project


@pytest.mark.parametrize("fact", FACTS, ids=lambda one: str(one.kind))
def test_project_event_round_trip(fact: ProjectFact) -> None:
    event = ProjectEvent(id=EVENT, project_id=PROJECT.id, at=PROJECT.created_at, fact=fact)
    assert row_to_project_event(project_event_to_row(event)) == event


def test_project_mappers_cover_every_field() -> None:
    assert unmapped(Project, project_values(PROJECT), ProjectRow.__table__) == set()
    event = ProjectEvent(id=EVENT, project_id=PROJECT.id, at=PROJECT.created_at, fact=FACTS[0])
    kept = project_event_values(event)
    assert unmapped(ProjectEvent, kept, ProjectEventRow.__table__) == set()


def test_question_mapper_covers_every_field() -> None:
    assert unmapped(Question, question_values(QUESTION), QuestionRow.__table__) == set()


def test_result_mapper_covers_every_field() -> None:
    table = ExecutionResultRow.__table__
    assert unmapped(ExecutionResult, result_values(EXECUTION_RESULT), table) == set()


def test_approval_and_result_rows_store_enum_values_and_plain_json() -> None:
    approval = approval_to_row(APPROVAL)
    assert approval.status == "GRANTED" and type(approval.targets) is list
    result = result_to_row(EXECUTION_RESULT)
    assert result.status == "FAILED"
    assert type(result.output) is dict and type(result.error) is dict
    assert result.error["code"] == ERROR_METADATA.code
    assert result.decision_id == EXECUTION_RESULT.decision_id


def test_device_mapper_covers_every_field() -> None:
    assert unmapped(Device, device_values(DEVICE), DeviceRow.__table__) == set()


def test_a_device_row_stores_enum_values_and_json_arrays() -> None:
    row = device_to_row(DEVICE)
    assert (row.os, row.availability, row.status) == ("MACOS", "ONLINE", "BUSY")
    assert (row.performance, row.network, row.power_source, row.privacy) == (
        "HIGH",
        "LOCAL",
        "AC",
        "TRUSTED",
    )
    assert type(row.available_tools) is list and row.available_tools == [
        "workspace_notes",
        "browser",
    ]
    assert type(row.capabilities) is list and row.capabilities[0]["name"] == "gpu.cuda"
    assert row.capabilities[0]["attributes"] == {"vram_gb": 24, "families": ["ada", "hopper"]}


def test_a_new_domain_field_is_detected() -> None:
    """Negative case: a model with one more field than the mapper writes."""

    class TaskWithColour(Task):
        colour: str = "blue"

    assert unmapped(TaskWithColour, task_values(TASK), TaskRow.__table__) == {"colour"}


def test_a_column_the_model_lacks_is_detected() -> None:
    values = {**task_values(TASK), "colour": "blue"}
    assert unmapped(Task, values, TaskRow.__table__) == {"colour"}


@pytest.mark.parametrize(
    "assignment",
    [ASSIGNMENT, ASSIGNMENT.model_copy(update={"authorization_id": None})],
    ids=["claimed", "without-a-grant"],
)
def test_assignment_round_trip(assignment: Assignment) -> None:
    assert row_to_assignment(assignment_to_row(assignment)) == assignment


@settings(max_examples=100, deadline=None)
@given(MODEL_STRATEGIES[Assignment])
def test_any_assignment_round_trips(assignment: BaseModel) -> None:
    assert isinstance(assignment, Assignment)
    assert row_to_assignment(assignment_to_row(assignment)) == assignment


def test_assignment_mapper_covers_every_field() -> None:
    assert unmapped(Assignment, assignment_values(ASSIGNMENT), AssignmentRow.__table__) == set()


def test_an_assignment_row_keeps_the_decision_whole_and_no_arguments() -> None:
    """ADR 0038: the decision is one JSON document with its id inside, and nothing of the step's
    arguments reaches the row — they are read by reference when the node takes the work."""
    values = assignment_values(ASSIGNMENT)

    assert values["decision"] == ASSIGNMENT.decision.model_dump(mode="json")
    assert "arguments" not in values
    assert "arguments" not in {column.name for column in AssignmentRow.__table__.columns}


@pytest.mark.parametrize("enrollment", [ENROLLMENT, WAITING_ENROLLMENT], ids=["spent", "waiting"])
def test_enrollment_round_trip(enrollment: Enrollment) -> None:
    assert row_to_enrollment(enrollment_to_row(enrollment)) == enrollment


@given(MODEL_STRATEGIES[Enrollment])
def test_any_enrollment_round_trips(enrollment: BaseModel) -> None:
    assert isinstance(enrollment, Enrollment)
    assert row_to_enrollment(enrollment_to_row(enrollment)) == enrollment
