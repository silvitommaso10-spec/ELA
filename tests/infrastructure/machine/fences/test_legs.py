"""What a leg says of itself, named (M14.7, ADR 0083 §7). The fields are the ones the measure saw
with Claude Code 2.1.358 (``misure/cc-2.1.358/m5-*.txt`` of the workshop)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from ela.domain import CHOICE_CHARS, CHOICES_MOST, QUESTION_CHARS, PlanWindow, QuestionCause
from ela.infrastructure.machine.fences.legs import (
    Said,
    asked,
    error_of,
    listed,
    refused_account,
    refused_model,
    windows_of,
)
from ela.ports import (
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    NO_NETWORK,
    NOT_ON_SUBSCRIPTION,
    PLAN_UNKNOWN,
    PROVIDER_BUSY,
    SESSION_BROKE,
    SESSION_SILENT,
    AskedQuestion,
    PlanModel,
)

MODELS = (
    {"value": "opus", "resolvedModel": "claude-opus-5-6", "displayName": "Opus"},
    {"value": "haiku", "displayName": "Haiku"},
)
OF_YESTERDAY = {
    "value": "claude-of-yesterday",
    "resolvedModel": "claude-of-yesterday",
    "displayName": "claude-of-yesterday",
    "description": "Custom model",
}
"""What Claude Code 2.1.358 lists when it is started with a model it does not know."""
PLAN = {"subscriptionType": "Claude Max", "apiProvider": "firstParty", "email": "nobody@example"}


def test_a_subscription_with_the_chosen_model_may_begin() -> None:
    assert refused_account(PLAN) is None
    assert refused_model(MODELS, "opus") is refused_model(MODELS, "claude-opus-5-6") is None


@pytest.mark.parametrize(
    "account",
    [
        {},
        {**PLAN, "subscriptionType": None},
        {**PLAN, "subscriptionType": ""},
        {**PLAN, "subscriptionType": "Claude API"},
        {**PLAN, "subscriptionType": ["Claude Max"]},
        {**PLAN, "apiProvider": "bedrock"},
        {**PLAN, "subscriptionType": "Claude Ultra", "apiProvider": "bedrock"},
        {"subscriptionType": "Claude Max"},
    ],
)
def test_anything_that_is_not_a_plan_stops_and_never_goes_on_with_a_key(
    account: dict[str, Any],
) -> None:
    error = refused_account(account)
    assert error is not None and error.code == NOT_ON_SUBSCRIPTION
    assert "nobody@example" not in error.message


@pytest.mark.parametrize(
    "plan", ["Claude Ultra", "Claude Team", "Claude Enterprise", "Claude subscription"]
)
def test_a_plan_ela_does_not_know_is_said_with_the_name_it_read(plan: str) -> None:
    """«It is not a subscription» would be false of the plan that comes after these: what is true is
    what Claude Code called it, and that ELA does not know it. It stops all the same."""
    error = refused_account({**PLAN, "subscriptionType": plan})
    assert error is not None and error.code == PLAN_UNKNOWN
    assert f"«{plan}»" in error.message and "nobody@example" not in error.message


def test_the_name_of_a_plan_is_shown_in_one_line_and_cut() -> None:
    odd = "Claude\x1b[2J\nUltra" + "a" * 500
    error = refused_account({**PLAN, "subscriptionType": odd})
    assert error is not None and error.code == PLAN_UNKNOWN
    assert error.message.isprintable() and "Ultra" in error.message and len(error.message) < 200
    for nothing in ("\n", "\x1b"):
        error = refused_account({**PLAN, "subscriptionType": nothing})
        assert error is not None and error.code == NOT_ON_SUBSCRIPTION


def test_a_model_that_is_gone_is_said_and_no_other_is_taken() -> None:
    error = refused_model(MODELS, "sonnet")
    assert error is not None and error.code == MODEL_GONE
    assert refused_model((), "opus") is not None
    echoed = refused_model((*MODELS, OF_YESTERDAY), "claude-of-yesterday")
    assert echoed is not None and echoed.code == MODEL_GONE


def test_a_leg_that_did_not_fail_has_no_error() -> None:
    assert error_of(Said(failed=False)) == (None, None)


BACK = {"status": "rejected", "resetsAt": 1_798_165_949, "rateLimitType": "five_hour"}


@pytest.mark.parametrize(
    ("said", "code"),
    [
        (Said(trouble="rate_limit", status=429, limits=BACK), LIMITS_REACHED),
        (Said(trouble="rate_limit", status=429), LIMITS_REACHED),
        (Said(limits=BACK), LIMITS_REACHED),
        (Said(trouble="authentication_failed", status=401), LOGIN_EXPIRED),
        (Said(trouble="model_not_found", status=404), MODEL_GONE),
        (Said(trouble="server_error", status=529), PROVIDER_BUSY),
        (Said(trouble="overloaded", status=503), PROVIDER_BUSY),
        (Said(trouble="server_error"), NO_NETWORK),
        (Said(trouble="invalid_request", status=400), SESSION_BROKE),
        (Said(), SESSION_BROKE),
    ],
)
def test_four_troubles_four_words(said: Said, code: str) -> None:
    error, _ = error_of(said)
    assert error is not None and error.code == code


def test_a_window_that_is_used_up_says_when_it_comes_back() -> None:
    _, back = error_of(Said(trouble="rate_limit", limits=BACK))
    assert back == datetime.fromtimestamp(1_798_165_949, UTC)
    for not_a_moment in (10**18, -(10**18), 1_800_000_000_000_000):
        error, back = error_of(Said(trouble="rate_limit", limits={"resetsAt": not_a_moment}))
        assert error is not None and (error.code, back) == (LIMITS_REACHED, None)
    odd = error_of(Said(status="529"))[0]  # type: ignore[arg-type]
    assert odd is not None and odd.code == SESSION_BROKE
    _, back = error_of(Said(trouble="rate_limit", limits={"resetsAt": "soon"}))
    assert back is None


def question(**changed: object) -> AskedQuestion | str:
    return asked({"cause": "outside_needed", "question": "Which domain?", **changed})


def test_a_question_keeps_its_cause_its_words_and_its_choices() -> None:
    assert question(choices=["a.example", "b.example"]) == AskedQuestion(
        QuestionCause.OUTSIDE_NEEDED, "Which domain?", ("a.example", "b.example")
    )
    changed = question(cause="plan_must_change")
    assert isinstance(changed, AskedQuestion)
    assert changed.cause is QuestionCause.PLAN_MUST_CHANGE


@pytest.mark.parametrize("cause", ["", "curiosity", None, "project.look"])
def test_a_question_for_another_reason_is_not_one(cause: object) -> None:
    said = question(cause=cause)
    assert isinstance(said, str) and "the cause is one of" in said


@pytest.mark.parametrize("text", ["", "  \n", "\u200b\u202e"])
def test_an_empty_question_is_not_one(text: str) -> None:
    assert question(question=text) == "not asked: the question is empty"


def test_what_is_not_seen_does_not_reach_whoever_answers() -> None:
    """A direction mark turns a line round; an escape colours a terminal; a zero-width space hides
    one word in another."""
    made = question(question="pay\u202e now\x1b[31m \u200bplease\nyes", choices=["a\u200b", "a"])
    assert isinstance(made, AskedQuestion)
    assert made.text == "pay now[31m please\nyes"
    assert made.choices == ("a",)


def test_a_question_is_cut_to_what_one_holds() -> None:
    many = [f"{at}" + "x" * CHOICE_CHARS for at in range(CHOICES_MOST + 3)]
    made = question(question="q" * (QUESTION_CHARS + 9), choices=many)
    assert isinstance(made, AskedQuestion)
    assert len(made.text) == QUESTION_CHARS
    assert len(made.choices) == CHOICES_MOST
    assert max(map(len, made.choices)) == CHOICE_CHARS


@pytest.mark.parametrize("choices", ["yes", 7, None])
def test_choices_that_are_not_a_list_are_none(choices: object) -> None:
    made = question(choices=choices)
    assert isinstance(made, AskedQuestion) and made.choices == ()


def test_the_models_are_said_once_each_and_the_first_is_the_one_it_would_take() -> None:
    """Claude Code lists the one it takes by itself twice: as «default», and by its name."""
    default = {
        **{"value": "default", "resolvedModel": "claude-opus-5-6"},
        **{"displayName": "Default (recommended)", "description": "Opus, for hard work"},
    }
    assert listed((*MODELS, default, OF_YESTERDAY)) == (
        PlanModel("claude-opus-5-6", "Opus", "", True),
        PlanModel("haiku", "Haiku", "", False),
    )
    alone = PlanModel("claude-opus-5-6", "Default (recommended)", "Opus, for hard work", True)
    assert listed((default,)) == (alone,)
    assert listed(({"value": "default", "displayName": "Default"}, {})) == ()


def test_a_window_is_said_as_the_provider_said_it() -> None:
    back = datetime.fromtimestamp(1_800_000_000, UTC)
    whole = {"utilization": 0.02, "resetsAt": 1_800_000_000}
    told: dict[str, object] = {
        "five_hour": whole,
        "seven_day": {"resetsAt": "soon"},
        "seven_day_opus": {"utilization": -1},
        "\u200b": {},
        "": whole,
        "more": 0.5,
    }
    assert windows_of({"unifiedWindows": told}) == (
        PlanWindow(name="five_hour", used=0.02, returns_at=back),
        PlanWindow(name="seven_day"),
        PlanWindow(name="seven_day_opus"),
        PlanWindow(name="?"),
    )
    assert windows_of({}) == windows_of({"unifiedWindows": "x"}) == ()


def test_a_session_that_gave_no_sign_is_said_so_whatever_it_left() -> None:
    for said in (
        Said(silent=True),
        Said(silent=True, failed=False),
        Said(silent=True, limits=BACK),
    ):
        error, _ = error_of(said)
        assert error is not None and error.code == SESSION_SILENT


def test_a_session_that_brings_a_project_into_the_world_asks_what_it_likes() -> None:
    question = asked({"question": "For whom?", "choices": ["me"]}, QuestionCause.TO_BEGIN)
    assert question == AskedQuestion(QuestionCause.TO_BEGIN, "For whom?", ("me",))
    assert asked({"question": " "}, QuestionCause.TO_BEGIN) == "not asked: the question is empty"
