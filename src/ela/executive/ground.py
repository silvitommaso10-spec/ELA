"""What this Mac must have for a leg of a project to go (M14.7, decisions 76 and 101; ADR 0084 §8).

Pure: what the machine says goes in, why a leg cannot go comes out. Who reads the machine reads it
**again at every decision**: before a leg, and every minute while one goes.

A reading that failed says nothing, and stops nothing: a leg is not cut because a program of the
system was late. What a wrong guess costs here is a Mac that goes off with a leg halfway, and the
next start-up of ELA goes on from that.
"""

from __future__ import annotations

from typing import Final

from ela.domain import ErrorMetadata, PowerSource
from ela.ports import BATTERY_LOW, DISK_FULL

__all__ = ["CHARGE_LEAST", "DISK_LEAST", "wanting"]

CHARGE_LEAST: Final = 10
"""Percent, on battery: at or under it ELA puts the work away and waits for the mains. The rule is
in the milestone: twice what the Mac uses between a reading and the end of the commit, plus where
macOS goes off by itself, up to the next five, and never under ten. Measured (2026-12-26): with
every core at work this Mac uses 0.9 % a minute, and from a reading to the end it is a little more
than two."""
DISK_LEAST: Final = 1_000_000_000
"""Bytes: under them no leg begins, and one that goes puts the work away and ends."""


def wanting(source: PowerSource, charge: int | None, free: int | None) -> ErrorMetadata | None:
    """What is wanting for a leg to go now, or ``None``. ``charge`` and ``free`` are ``None`` when
    nobody could read them."""
    if source is PowerSource.BATTERY and charge is not None and charge <= CHARGE_LEAST:
        message = (
            f"the battery is at {charge} %, and nothing goes on at {CHARGE_LEAST} or less: "
            "plug the Mac in, and ELA goes on by itself"
        )
        return ErrorMetadata(code=BATTERY_LOW, message=message)
    if free is not None and free < DISK_LEAST:
        message = (
            f"{free // 1_000_000} MB are free on the disk of the projects, and nothing goes on "
            f"under {DISK_LEAST // 1_000_000}: make room, and ELA goes on by itself"
        )
        return ErrorMetadata(code=DISK_FULL, message=message)
    return None
