"""The two amounts of a call, for the tests of the cap (M14.1d, ADR 0091)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import patch

from ela.domain import WorstCase
from ela.executive.spending import SpendingGate
from ela.ports import WorstCases


def both(counted: WorstCase, window: WorstCase | None = None) -> WorstCases:
    """What a tool that spends says of a call: its counted worst case and the window's — the same
    one where the test does not look at which of the two the gate chooses."""
    return WorstCases(counted=counted, window=counted if window is None else window)


@contextmanager
def weighed_on_the_window() -> Iterator[None]:
    """An ELA of before M14.1d, or one a call has already proved wrong: every call reserves the
    window. The questions of a proof by hand that was made then show those amounts, and its section
    of the guide keeps them: the script walks it on the ELA of its day."""

    def choose(self: SpendingGate, worst: WorstCases, *, over: bool = False) -> WorstCase:
        return worst.window

    with patch.object(SpendingGate, "choose", choose):
        yield
