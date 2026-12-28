"""Why a question comes back when the yes its step was given has expired (M4.3b, ADR 0090).

``expired_yes`` is the one sentence, and it is pure: the grant, the instant of the answer, the
instant of the decision. It is silent inside the hour, and speaks **at** its last instant — the
closed bound of the Guardian (ADR 0005 §2-bis), so the sentence is there exactly when the Guardian
says «expired». The length it says is **the grant's**, its end less the answer: a configuration
changed since does not make it false.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from ela.domain import Authorization
from ela.permissions import DEFAULT_AUTHORIZATION_TTL, MAX_AUTHORIZATION_TTL, expired_yes
from tests.domain.examples import LATER, SINGLE_USE_AUTHORIZATION

ANSWERED = LATER
INSTANT = timedelta(microseconds=1)


def a_grant(lasting: timedelta) -> Authorization:
    """The grant of a yes given at :data:`ANSWERED`, as ``authorization_from_approval`` ends it."""
    return SINGLE_USE_AUTHORIZATION.model_copy(update={"expires_at": ANSWERED + lasting})


def said(lasting: timedelta, at: datetime) -> str | None:
    return expired_yes(a_grant(lasting), ANSWERED, now=at)


@pytest.mark.parametrize(
    "since", [timedelta(0), timedelta(minutes=59), timedelta(hours=1) - INSTANT]
)
def test_inside_the_hour_it_says_nothing(since: timedelta) -> None:
    assert said(DEFAULT_AUTHORIZATION_TTL, ANSWERED + since) is None


@pytest.mark.parametrize(
    "since", [timedelta(hours=1), timedelta(hours=1) + INSTANT, timedelta(days=3)]
)
def test_at_the_last_instant_and_after_it_says_that_the_yes_has_expired(since: timedelta) -> None:
    assert said(DEFAULT_AUTHORIZATION_TTL, ANSWERED + since) == (
        "you said yes to this step, and that yes has expired: it lasted 60 minutes from your answer"
    )


@pytest.mark.parametrize(
    ("lasting", "words"),
    [
        (timedelta(minutes=1), "1 minute"),
        (timedelta(minutes=2), "2 minutes"),
        (MAX_AUTHORIZATION_TTL, "1440 minutes"),
        (timedelta(seconds=90), "90 seconds"),
        (timedelta(seconds=1), "1 second"),
        (timedelta(minutes=61, microseconds=250), "61 minutes"),
        (timedelta(minutes=61, seconds=7, microseconds=250), "3667 seconds"),
    ],
    ids=[
        "one-minute",
        "two",
        "a-day",
        "90-seconds",
        "one-second",
        "a-grant-of-before-by-chance",
        "a-grant-of-before",
    ],
)
def test_the_length_is_the_grant_s_in_whole_minutes_or_in_seconds(
    lasting: timedelta, words: str
) -> None:
    """The last two rows are grants of before M4.3b, whose end was counted from the ``run``: their
    length from the answer is whatever it was, and the sentence says it to the second."""
    assert said(lasting, ANSWERED + timedelta(days=2)) == (
        f"you said yes to this step, and that yes has expired: it lasted {words} from your answer"
    )


def test_a_grant_with_no_end_never_expired() -> None:
    """The type leaves the end of a yes optional; the function that builds it never does."""
    endless = SINGLE_USE_AUTHORIZATION.model_copy(update={"expires_at": None})

    assert expired_yes(endless, ANSWERED, now=ANSWERED + timedelta(days=365)) is None


def test_the_sentence_carries_no_instant_and_never_says_the_yes_was_not_used() -> None:
    """True of a yes spent and then expired as well: it says only that the yes is over. And no
    instant, no id: it stands above the ceiling of every page."""
    sentence = said(DEFAULT_AUTHORIZATION_TTL, ANSWERED + timedelta(days=3))

    assert sentence is not None
    assert "used" not in sentence and "spent" not in sentence
    assert "2026" not in sentence and str(SINGLE_USE_AUTHORIZATION.id)[:8] not in sentence
