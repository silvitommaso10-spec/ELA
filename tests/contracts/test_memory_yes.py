"""Contract of ``MemoryYesStore`` (spec §57; M15.4, ADR 0088 §7): only added to, and the last one
counts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ela.ports import MemoryYes, MemoryYesStore

NOON = datetime(2027, 1, 1, 11, 0, 7, 123456, tzinfo=UTC)
GIVEN = MemoryYes(given=True, text="0123456789abcdef", by="mac", at=NOON)


async def test_before_anybody_says_anything_there_is_no_yes(memory_yeses: MemoryYesStore) -> None:
    assert await memory_yeses.last() is None


async def test_the_last_thing_said_is_the_one_that_counts(memory_yeses: MemoryYesStore) -> None:
    """Of the order they were said in, and not of the clock: one may have been put back."""
    await memory_yeses.add(GIVEN)
    assert await memory_yeses.last() == GIVEN
    taken_back = MemoryYes(given=False, text=GIVEN.text, by="phone", at=NOON - timedelta(days=1))
    await memory_yeses.add(taken_back)
    assert await memory_yeses.last() == taken_back
    await memory_yeses.add(GIVEN)
    assert await memory_yeses.last() == GIVEN
