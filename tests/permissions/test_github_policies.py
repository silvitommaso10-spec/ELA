"""A policy for the work on GitHub (M14.7, ADR 0085 §2, §4): it names one project, its repository
and its branch, each whole, and no other call is under it."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

from ela.domain import (
    Authorization,
    AuthorizationId,
    CapabilityId,
    CapabilitySpec,
    PolicyTerms,
    ProjectId,
)
from ela.permissions import (
    InvalidCapabilityError,
    PolicyRefusedError,
    authorization_from_policy,
    check_capability,
    github_place,
    one_of_each,
)
from ela.permissions.capabilities import GITHUB_CHECKS, GITHUB_PULL_REQUEST, GITHUB_PUSH
from ela.permissions.policies import (
    Gap,
    PolicyCheck,
    PolicyRequest,
    never_covered,
    short_id,
    shortfall,
    why_lines,
)
from ela.testing.fakes import FakeClock, FakeIdGenerator
from tests.permissions.catalogue_calls import CALLS, CATALOGUE

PROJECT = ProjectId(UUID("0c10e830-1f75-4a97-9d94-405d2c5f1ec5"))
OTHER = ProjectId(UUID("7d2b1c44-9f0a-4f5e-8c1d-1a2b3c4d5e6f"))
PLACE = tuple(str(one) for one in github_place(PROJECT, "me/page", f"ela/{PROJECT}").values())
WRITES = (GITHUB_PUSH, GITHUB_PULL_REQUEST)
PUSH = CATALOGUE.get(GITHUB_PUSH)


def born(capability: CapabilityId, scope: tuple[str, ...]) -> Authorization:
    return authorization_from_policy(
        PolicyRequest(capability, scope, {}, 30),
        catalogue=CATALOGUE,
        granted_by="local",
        now=FakeClock().now(),
        authorization_id=AuthorizationId(FakeIdGenerator().new_uuid()),
    )


@pytest.mark.parametrize("capability", WRITES)
def test_a_policy_names_one_project_one_repository_and_one_branch(
    capability: CapabilityId,
) -> None:
    assert born(capability, PLACE).scope == PLACE
    assert set(born(capability, tuple(reversed(PLACE))).scope) == set(PLACE)


@pytest.mark.parametrize(
    "scope",
    [
        ("projects", "github.com", "ela"),
        ("projects",),
        PLACE[:2],
        (*PLACE, "github.com/me/other"),
        (*PLACE, f"projects/{OTHER}"),
        (PLACE[0], "github.com/me", PLACE[2]),
        (PLACE[0], PLACE[1], "ela"),
        (PLACE[0], PLACE[1], "main"),
        (PLACE[0], PLACE[0], PLACE[1], PLACE[2]),
    ],
    ids=str,
)
@pytest.mark.parametrize("capability", WRITES)
def test_whatever_would_open_more_than_one_place_is_not_born(
    capability: CapabilityId, scope: tuple[str, ...]
) -> None:
    with pytest.raises(PolicyRefusedError) as refused:
        born(capability, scope)
    assert refused.value.check is PolicyCheck.SCOPE


def test_there_is_no_policy_for_what_asks_nobody() -> None:
    with pytest.raises(PolicyRefusedError):
        born(GITHUB_CHECKS, PLACE)


def test_each_value_is_found_by_its_shape_and_none_stands_for_another() -> None:
    named = dict(zip(("project", "repository", "branch"), PLACE, strict=True))
    assert one_of_each(PUSH, PLACE) == named
    assert one_of_each(PUSH, tuple(reversed(PLACE))) == named
    assert one_of_each(PUSH, (*PLACE, "x")) is None and one_of_each(PUSH, PLACE[1:]) is None


@pytest.mark.parametrize(
    "arguments",
    [
        github_place(OTHER, "me/page", f"ela/{PROJECT}"),
        github_place(PROJECT, "me/other", f"ela/{PROJECT}"),
        github_place(PROJECT, "me/page", f"ela/{OTHER}"),
        github_place(PROJECT, "me/page-two", f"ela/{PROJECT}"),
    ],
    ids=["another project", "another repository", "another branch", "a longer name"],
)
def test_a_change_of_one_of_the_three_is_outside_the_policy(arguments: dict[str, Any]) -> None:
    """Decision 154: a policy that named two would hold after a change of the third."""
    policy, now = born(GITHUB_PUSH, PLACE), FakeClock().now()
    assert shortfall(policy, PUSH, CALLS[GITHUB_PUSH], now=now, on_the_core=True) is None
    found = shortfall(policy, PUSH, arguments, now=now, on_the_core=True)
    assert found is not None and found.gap is Gap.SITE


def test_the_question_says_why_the_policy_that_covers_it_was_not_enough() -> None:
    policy, now = born(GITHUB_PUSH, PLACE), FakeClock().now() + timedelta(hours=1)
    (line,) = why_lines(
        [(policy, 0)],
        PUSH,
        CALLS[GITHUB_PUSH],
        now=now,
        on_the_core=True,
        beyond="the repository is public",
    )
    said = "is not enough for this call: the repository is public"
    assert line == f"policy {short_id(policy.id)} {said}"


def test_what_a_policy_never_covers_says_that_some_calls_ask_all_the_same() -> None:
    def said(capability: CapabilityId) -> str:
        return " ".join(never_covered(CATALOGUE.get(capability), CATALOGUE.specs()))

    assert all("no policy is enough for" in said(one) for one in WRITES)
    assert "no policy is enough for" not in said(CapabilityId("fs.write"))


def test_two_scoped_arguments_with_no_shape_are_refused_by_the_catalogue() -> None:
    schema: Any = {
        "type": "object",
        "properties": {"one": {"type": "string"}, "two": {"type": "string"}},
        "required": ["one", "two"],
        "additionalProperties": False,
    }
    loose: CapabilitySpec = PUSH.model_copy(
        update={
            "id": CapabilityId("test.loose"),
            "input_schema": schema,
            "scoped_arguments": ("one", "two"),
            "policy_terms": PolicyTerms(limits=()),
        }
    )
    with pytest.raises(InvalidCapabilityError, match="cannot be told apart"):
        check_capability(loose)


def test_no_capability_merges() -> None:
    """Decision 163: nothing in the catalogue says it merges, nor could it: of the pull request
    there is one capability, whose arguments have no room for it."""
    for spec in CATALOGUE.specs():
        assert "merge" not in spec.id
        said = f"{spec.description} {'' if spec.policy_words is None else spec.policy_words}"
        assert "merge" not in said.replace("It merges and closes nothing.", ""), spec.id
    of_github = [spec for spec in CATALOGUE.specs() if spec.id.startswith("github.")]
    assert [spec.id for spec in of_github] == [GITHUB_PUSH, GITHUB_PULL_REQUEST, GITHUB_CHECKS]
    for spec in of_github:
        assert set(spec.input_schema["properties"]) == {"project", "repository", "branch"}
        assert spec.input_schema["additionalProperties"] is False
