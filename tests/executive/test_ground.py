"""What this Mac must have for a leg to go (M14.7, ADR 0084 §8)."""

from __future__ import annotations

import pytest

from ela.domain import PowerSource
from ela.executive.ground import CHARGE_LEAST, DISK_LEAST, wanting
from ela.ports import BATTERY_LOW, DISK_FULL

AC, BATTERY, UNKNOWN = PowerSource.AC, PowerSource.BATTERY, PowerSource.UNKNOWN


@pytest.mark.parametrize(
    ("source", "charge", "free", "code"),
    [
        (BATTERY, CHARGE_LEAST, None, BATTERY_LOW),
        (BATTERY, 0, DISK_LEAST, BATTERY_LOW),
        (BATTERY, CHARGE_LEAST + 1, DISK_LEAST, None),
        (AC, 1, DISK_LEAST, None),
        (AC, 100, DISK_LEAST - 1, DISK_FULL),
        (AC, 100, 0, DISK_FULL),
        (BATTERY, None, None, None),
        (UNKNOWN, None, None, None),
    ],
)
def test_a_leg_goes_unless_a_reading_says_it_cannot(
    source: PowerSource, charge: int | None, free: int | None, code: str | None
) -> None:
    said = wanting(source, charge, free)
    assert (None if said is None else said.code) == code


def test_the_words_say_what_there_is_and_what_to_do() -> None:
    low, full = wanting(BATTERY, 7, None), wanting(AC, None, 412_000_000)
    assert low is not None and "at 7 %" in low.message and "plug the Mac in" in low.message
    assert full is not None and "412 MB" in full.message and "make room" in full.message
