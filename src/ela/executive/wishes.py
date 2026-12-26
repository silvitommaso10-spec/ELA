"""What the user asks of the bell, in their own words (M14.7, ADR 0084 §10; T8). Pure.

ELA reads a few plain ways of saying a few plain things, **whole or not at all**: a sentence it
cannot reduce to one precise wish is no wish, and whoever took it asks which one was meant. No model
reads it, and nothing is guessed: what was understood is written beside the words, and is taken back
from the same page.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime, time, timedelta
from typing import Final

from ela.domain import NoticeVoice, NoticeWish

__all__ = ["AN_HOUR", "EVENING", "MORNING", "ways", "wish_in"]

EVENING: Final = time(22)
MORNING: Final = time(8)
"""When a night begins and when it is over, for who asked for a quiet one and named no hour. Both
are written with the wish, where the user sees them. Asked for in the night, it begins at once."""

AN_HOUR: Final = "non suonare fino alle 14:30"
"""How a wish with an hour is said: the hour is the user's to write."""

_ORDINALS: Final = (
    *("prima", "seconda", "terza", "quarta", "quinta"),
    *("sesta", "settima", "ottava", "nona", "decima"),
)
_CALL: Final = r"(?:avvisami|avvertimi|dimmelo|fammi sapere|chiamami|suona)(?: sempre| subito)?"
_STAGE: Final = rf"la (?:tappa (?:numero )?(?P<number>\d+)|(?P<nth>{'|'.join(_ORDINALS)}) tappa)"
_DONE: Final = r"(?:finita|fatta|conclusa|terminata)"
_QUIET: Final = r"non (?:suonare|disturbarmi|avvisarmi|chiamarmi|svegliarmi)"
_NIGHT: Final = r"(?:stanotte|questa notte)"

_ONE_STAGE: Final = (
    re.compile(rf"{_CALL} quando {_STAGE} (?:è|sarà) {_DONE}"),
    re.compile(rf"{_CALL} quando (?:finisce|finisci) {_STAGE}"),
)
_EVERY_STAGE: Final = re.compile(
    rf"{_CALL} (?:a|alla fine di) ogni tappa"
    rf"|{_CALL} quando (?:finisce|finisci) (?:una|ogni) tappa"
    rf"|{_CALL} quando una tappa è {_DONE}"
)
_FOR_ME: Final = re.compile(
    rf"{_CALL} quando (?:mi aspetti|hai (?:una domanda|bisogno di me)|devo rispondere"
    r"|il progetto mi aspetta)"
)
_HOLD: Final = re.compile(rf"{_CALL} quando (?:il progetto )?(?:è|resta) in attesa")
_TONIGHT: Final = re.compile(rf"{_NIGHT} no|{_QUIET} {_NIGHT}|{_NIGHT} {_QUIET}")
_UNTIL: Final = re.compile(
    rf"{_QUIET} (?:fino alle|prima delle) (?P<hour>\d\d?)(?:[:.](?P<minute>\d\d))?"
    r"(?P<tomorrow> di domani)?"
)


def wish_in(words: str, now: datetime) -> NoticeWish | None:
    """The one wish these words are, or ``None``. ``now`` is the hour of the user's own clock."""
    said = " ".join(words.casefold().replace("’", "'").split()).strip(" .!")
    for of_one in _ONE_STAGE:
        one = of_one.fullmatch(said)
        if one is not None:
            stage = int(one["number"]) if one["number"] else _ORDINALS.index(one["nth"]) + 1
            return NoticeWish(rings=NoticeVoice.STAGE_FINISHED, stage=stage) if stage else None
    for form, voice in (
        (_EVERY_STAGE, NoticeVoice.STAGE_FINISHED),
        (_FOR_ME, NoticeVoice.WAITS_FOR_YOU),
        (_HOLD, NoticeVoice.ON_HOLD),
    ):
        if form.fullmatch(said):
            return NoticeWish(rings=voice)
    if _TONIGHT.fullmatch(said):
        by_day = MORNING <= now.time() < EVENING
        return NoticeWish(
            rings=None,
            quiet_from=_on(now, EVENING) if by_day else None,
            quiet_until=_next(MORNING, now),
        )
    until = _UNTIL.fullmatch(said)
    if until is None:
        return None
    hour, minute = int(until["hour"]), int(until["minute"] or 0)
    if hour > 23 or minute > 59:
        return None
    day = now + timedelta(days=1) if until["tomorrow"] else None
    at = time(hour, minute)
    return NoticeWish(rings=None, quiet_until=_next(at, now) if day is None else _on(day, at))


def ways(stages: Iterable[int]) -> tuple[str, ...]:
    """The plain ways of saying each wish that needs no hour, for a project with these ``stages``
    left: what who asked is offered, when their words are none of them. Each is read by
    :func:`wish_in` like any other words."""
    return (
        "avvisami quando mi aspetti",
        "avvisami a ogni tappa",
        *(f"avvisami quando la tappa {number} è finita" for number in stages),
        "avvisami quando il progetto è in attesa",
        "stanotte no",
    )


def _on(day: datetime, at: time) -> datetime:
    return day.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)


def _next(at: time, now: datetime) -> datetime:
    """The next time the clock says ``at``."""
    today = _on(now, at)
    return today if today > now else _on(now + timedelta(days=1), at)
