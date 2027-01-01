"""What the person said and ELA is still learning from (M15.4, ADR 0088 §1, §9).

**In the process and nowhere else**: the database has no way to forget, and a source that is lost
can be said again. They are in the book of their memory, so a memory that is opened again, or a new
one, has none; and whoever forgets anything throws them all away, whatever they say, because the
same thing can be said in other words.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Final

from ela.memory.model import MemoryRefused, Refusal

__all__ = ["MOST_WAITING", "Said", "Sources"]

MOST_WAITING: Final = 20
"""With the month full they wait for days: then the oldest is lost, and ELA says so."""


@dataclass(frozen=True, slots=True)
class Said:
    """What the person said at one time."""

    id: str
    text: str
    day: date
    """When they said it, which is not when ELA learns it."""


@dataclass(slots=True)
class Sources:
    waiting: dict[str, Said] = field(default_factory=dict)
    """In the order they came."""
    lost: int = 0
    """How many taught nothing because something went wrong."""
    thrown: int = 0
    """How many a «dimentica» threw away."""

    def arrives(self, one: Said) -> None:
        self.waiting[one.id] = one
        if len(self.waiting) > MOST_WAITING:
            self.loses(next(iter(self.waiting)))

    def one(self, identifier: str) -> Said:
        try:
            return self.waiting[identifier]
        except KeyError:
            raise MemoryRefused(Refusal.NOT_WAITING) from None

    def is_learned(self, identifier: str) -> None:
        self.waiting.pop(identifier, None)

    def loses(self, identifier: str) -> None:
        if self.waiting.pop(identifier, None) is not None:
            self.lost += 1

    def are_thrown(self) -> None:
        self.thrown += len(self.waiting)
        self.waiting.clear()
