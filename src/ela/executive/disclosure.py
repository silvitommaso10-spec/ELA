"""Where what a session reads goes, and what is done of it there: **the one place it is written**
(M14.7, ADR 0084 §7). The pages where the user chooses the model and says yes show these words, on
every surface, and nobody else writes them again.

ELA says both cases of the switch of the user's account, the one where it is on first, and **never
which one it is now**: it cannot see it. What it can say is what the user told it they saw, with its
day. The facts are the ones of the pages in :data:`LINKS`, as they were at the end of December 2026:
the pages are linked because they are what counts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

__all__ = ["LINKS", "SWITCH", "Passage", "SwitchSeen", "where_it_goes"]

SWITCH: Final = "https://claude.ai/settings/data-privacy-controls"
"""Where the user sees the switch, and turns it."""
LINKS: Final[tuple[tuple[str, str], ...]] = (
    ("the switch of your account", SWITCH),
    ("how Claude Code uses what it sends", "https://code.claude.com/docs/en/data-usage"),
    ("how long it is kept", "https://privacy.claude.com/en/articles/10023548"),
    ("whether models are trained on it", "https://privacy.claude.com/en/articles/10023580"),
)
_WRITTEN: Final = "The pages below are what counts: ELA wrote this as they were in December 2026."


@dataclass(frozen=True, slots=True)
class SwitchSeen:
    """What the user saw the last time they looked at the switch."""

    on: bool
    day: date

    @classmethod
    def read(cls, written: str) -> SwitchSeen:
        """``on 2026-01-31`` or ``off 2026-01-31``; anything else is refused with the form."""
        word, _, day = written.strip().partition(" ")
        try:
            if word in ("on", "off"):
                return cls(word == "on", date.fromisoformat(day.strip()))
        except ValueError:
            pass
        raise ValueError(
            f"{written!r} is not what you saw and when: write on or off, a space and the day, as "
            "in «on 2026-01-31»"
        )


@dataclass(frozen=True, slots=True)
class Passage:
    """A few sentences under a title."""

    title: str
    lines: tuple[str, ...]


def where_it_goes(last_seen: SwitchSeen | None) -> tuple[Passage, ...]:
    """What the user reads before each of the two yeses, in this order."""
    return (
        Passage(
            "What goes out",
            (
                "The session runs at Anthropic, under your own plan of Claude. It is sent your "
                "words and your answers, the files the session opens, and what its commands print. "
                "The one that checks a stage is sent all that changed in it, and what its tests "
                "print.",
                "Claude Code also says by itself the e-mail address of your account and the "
                "folder it works in. ELA cannot take that away.",
                "To decide whether to ring your phone, ELA asks a short session that sees no "
                "project. It is sent what happened — a stage is finished, something waits for "
                "you —, how far the work is and how many other projects go on, the day and the "
                "hour, the windows of your plan, when you last did something with ELA, when ELA "
                "rang before, and what you said of it: no word of the project, and none of yours.",
                "Nothing else that ELA knows of you goes out with this work.",
            ),
        ),
        Passage(
            "If the switch of your account is on",
            (
                "Chats and sessions of Claude Code on a personal plan — Free, Pro, Max, Ultra — "
                "may be used to train models, and are kept up to five years, de-identified.",
            ),
        ),
        Passage(
            "If it is off",
            (
                "They are not used to train new models, and are kept 30 days. One thing is apart "
                "from the switch: what is flagged as a violation may be used all the same, for "
                "the models that keep Claude safe.",
            ),
        ),
        Passage(
            "On or off",
            (
                "What is flagged as a violation may be kept up to two years, and its scores up to "
                "seven, and it may be used for the models that keep Claude safe.",
                "Turning the switch off does not take back what was used already.",
            ),
        ),
        Passage("Which one is yours", (_yours(last_seen), _WRITTEN)),
    )


def _yours(last_seen: SwitchSeen | None) -> str:
    if last_seen is None:
        return "ELA cannot see it: look at it yourself, at the first address below."
    word, day = "on" if last_seen.on else "off", last_seen.day
    when = f"{day.day} {_MONTHS[day.month - 1]} {day.year}"
    return f"The last time you looked, on {when}, it was {word}; ELA cannot see it."


_MONTHS: Final = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
