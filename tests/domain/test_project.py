"""A project, its roadmap and its facts (M14.7, ADR 0084 §1-§2)."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from ela.domain import (
    CAUSES_OF_ELA,
    STAGES_MOST,
    ProjectFact,
    ProjectPlan,
    ProjectStage,
    QuestionCause,
    StageChecked,
    StagePictured,
)
from tests.domain.projects import (
    COMMIT,
    FACTS,
    PLAN,
    RAN,
    STAGE,
)

ANY_FACT: TypeAdapter[Any] = TypeAdapter(ProjectFact)


def stage(**changed: Any) -> ProjectStage:
    return ProjectStage.model_validate({**STAGE.model_dump(), **changed})


@pytest.mark.parametrize("missing", ["title", "does", "criterion"])
def test_without_a_criterion_there_is_no_stage(missing: str) -> None:
    for nothing in ("", None):
        with pytest.raises(ValidationError):
            stage(**{missing: nothing})
    given = STAGE.model_dump()
    del given[missing]
    with pytest.raises(ValidationError):
        ProjectStage.model_validate(given)


def test_a_stage_may_have_no_tests_and_says_so_with_none() -> None:
    assert stage(tests=None).tests is None
    with pytest.raises(ValidationError):
        stage(tests="")


@pytest.mark.parametrize("needed", [(2,), (3,), (1, 2)])
def test_a_stage_needs_only_what_comes_before_it(needed: tuple[int, ...]) -> None:
    with pytest.raises(ValidationError, match="stage 2 needs one that does not come before it"):
        ProjectPlan(goal="x", stages=(STAGE, stage(after=needed)))
    assert ProjectPlan(goal="x", stages=(STAGE, stage(after=(1,)))).stages[1].after == (1,)


def test_a_roadmap_has_a_stage_at_least_and_not_too_many() -> None:
    for stages in ((), (STAGE,) * (STAGES_MOST + 1)):
        with pytest.raises(ValidationError):
            ProjectPlan(goal="x", stages=stages)
    with pytest.raises(ValidationError):
        ProjectPlan(goal="", stages=PLAN.stages)


def test_pictures_that_are_not_there_say_why() -> None:
    assert StagePictured(stage=1, commit=COMMIT, missing=("index.html: it is gone",)).pictures == ()
    with pytest.raises(ValidationError, match="nothing that says why"):
        StagePictured(stage=1, commit=COMMIT)


def test_a_check_that_says_no_says_why() -> None:
    with pytest.raises(ValidationError, match="says why"):
        StageChecked(number=1, stage=1, commit=COMMIT, passed=False)
    assert StageChecked(number=1, stage=1, commit=COMMIT, passed=True).why == ""


@pytest.mark.parametrize(
    "no", [{"stops": QuestionCause.PLAN_TOUCHED}, {"tests": (RAN,)}], ids=["stops", "a red test"]
)
def test_a_check_with_a_no_in_it_did_not_pass(no: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="did not pass"):
        StageChecked(number=1, stage=1, commit=COMMIT, passed=True, **no)


@pytest.mark.parametrize("fact", FACTS, ids=lambda one: type(one).__name__)
def test_a_fact_is_read_back_by_its_kind(fact: BaseModel) -> None:
    assert ANY_FACT.validate_json(fact.model_dump_json()) == fact


@pytest.mark.parametrize("changed", [{"kind": "SOMETHING"}, {"kind": None}, {"more": 1}])
def test_what_is_no_fact_of_a_project_is_refused(changed: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ANY_FACT.validate_python({**FACTS[0].model_dump(), **changed})


def test_a_commit_is_a_whole_name_and_never_a_branch_or_an_option() -> None:
    for wrong in ("HEAD", "main", "a" * 39, "--upload-pack=x", COMMIT + "\n"):
        with pytest.raises(ValidationError):
            StageChecked(number=1, stage=1, commit=wrong, passed=True)


def test_the_causes_that_are_of_ela() -> None:
    assert set(QuestionCause) - CAUSES_OF_ELA == {
        QuestionCause.PLAN_MUST_CHANGE,
        QuestionCause.OUTSIDE_NEEDED,
        QuestionCause.TO_BEGIN,
    }
