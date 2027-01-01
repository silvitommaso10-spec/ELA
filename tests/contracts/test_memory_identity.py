"""Contract of ``MemoryIdentity`` (spec §21; M15.4, ADR 0087 §1): nothing before the first gesture,
one id at a time, and whether its folder was made."""

from __future__ import annotations

import pytest

from ela.ports import KnownMemory, MemoryIdentity, NotFoundError

FIRST = "11111111-1111-4111-8111-111111111111"
SECOND = "22222222-2222-4222-8222-222222222222"


async def test_before_the_first_gesture_nothing_is_known(memory_identity: MemoryIdentity) -> None:
    assert await memory_identity.get() is None
    with pytest.raises(NotFoundError):
        await memory_identity.made()
    assert await memory_identity.get() is None


async def test_the_id_comes_before_the_folder(memory_identity: MemoryIdentity) -> None:
    await memory_identity.begin(FIRST)
    assert await memory_identity.get() == KnownMemory(FIRST, folder_made=False)
    await memory_identity.made()
    assert await memory_identity.get() == KnownMemory(FIRST, folder_made=True)
    await memory_identity.made()
    assert await memory_identity.get() == KnownMemory(FIRST, folder_made=True)


async def test_starting_over_has_another_id_and_a_folder_to_make(
    memory_identity: MemoryIdentity,
) -> None:
    await memory_identity.begin(FIRST)
    await memory_identity.made()
    await memory_identity.begin(SECOND)
    assert await memory_identity.get() == KnownMemory(SECOND, folder_made=False)
