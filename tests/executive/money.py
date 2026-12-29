"""The two amounts of a call, for the tests of the cap (M14.1d, ADR 0091)."""

from __future__ import annotations

from ela.domain import WorstCase
from ela.ports import WorstCases


def both(counted: WorstCase, window: WorstCase | None = None) -> WorstCases:
    """What a tool that spends says of a call: its counted worst case and the window's — the same
    one where the test does not look at which of the two the gate chooses."""
    return WorstCases(counted=counted, window=counted if window is None else window)
