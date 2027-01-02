"""The Finder on the folder of the memory (M15.4, ADR 0087 §8): **never launched here** — a window
would open on the screen of whoever runs the suite —, the command is looked at instead."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from ela.composition.system import folder_shower, nobody_shows
from ela.infrastructure.machine import TIMED_OUT
from ela.infrastructure.machine.finder import OPEN, shown_in_finder


@pytest.mark.parametrize(("code", "shown"), [(0, True), (1, False), (TIMED_OUT, False)])
async def test_one_folder_is_shown_by_the_finder_and_by_nothing_else(
    code: int, shown: bool
) -> None:
    said: list[tuple[str, ...]] = []

    async def run(
        argv: Sequence[str], timeout: float, *, env: Mapping[str, str] | None = None
    ) -> tuple[int, str]:
        assert timeout > 0
        said.append(tuple(argv))
        return code, ""

    assert await shown_in_finder(Path("/a folder/with.app"), run) is shown
    assert said == [(OPEN, "-b", "com.apple.finder", "/a folder/with.app")]


async def test_a_machine_without_the_program_says_that_nothing_was_shown(tmp_path: Path) -> None:
    assert await shown_in_finder(tmp_path, binary=str(tmp_path / "no-such-program")) is False


async def test_the_shower_is_the_one_of_the_system_that_is_named() -> None:
    assert folder_shower("Darwin") is shown_in_finder
    assert folder_shower("Linux") is nobody_shows
    assert await nobody_shows(Path("/")) is False
