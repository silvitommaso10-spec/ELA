"""How much of the Mac a command may take (M14.7, ADR 0084 §8; decision 99).

ELA looks while a command runs, and ends **that command** when it takes too much; the session is
told why, and goes on. There is no limit of the system's here: every one macOS has would hold for
all the user's programs.

**One rule, written before its numbers**: what is left to the user is always at least twice what a
command can take between a look and its end, at the highest speed measured on a Mac inside the
fence. So the programs of a command together hold at most half of the memory, and are at most half
of the processes the user still had when it began; the disk keeps the gigabyte ELA works with and
that double above it — or half of what there was above it, when there was less than twice that. How
often ELA looks follows from the other half: :func:`every`.

**All of ELA's commands share that half**, whatever project they are of: when together they hold
more, the one that holds the most is ended.

**What it does not hold**: a program that reserves the whole disk with one call. It takes a few
hundredths of a second, and no look falls inside it.
"""

from __future__ import annotations

import asyncio
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final, Protocol

__all__ = ["Mac", "Measure", "every", "this_mac"]

DISK_SPEED: Final = 12.1e9
"""Bytes a second: four programs that only write (2026-12-26, on an M4 with 16 GB, in the fence)."""
MEMORY_SPEED: Final = 50.2e9
"""Bytes a second: ten programs that only fill memory (the same day, the same Mac)."""
PROCESS_SPEED: Final = 5_600.0
"""Processes a second: eight shells that only start others (the same day, the same Mac)."""
END_SECONDS: Final = 0.016
"""From the look that sees it to the last of three hundred processes dead."""
MOST_SECONDS: Final = 1.0
LEAST_SECONDS: Final = 0.03
"""A look costs less than a hundredth of the wait before it. Where the rule asks for less than this
— a Mac with little memory, a user with few processes left — ELA looks this often, and what is left
to the user is less than the double."""


class Crowd(Protocol):
    """What is asked of the kernel: :class:`~ela.infrastructure.machine.fences.kernel.Seatbelt`."""

    def pids(self) -> list[int]:
        """Every process of this user."""

    def holds(self, pid: int, mark: str) -> bool:
        """Whether ``pid`` is in the fence of ``mark``."""

    def footprint(self, pid: int) -> int:
        """The bytes of memory ``pid`` holds."""


@dataclass(frozen=True, slots=True)
class Mac:
    """What this machine has: its memory, how many processes the user may have, and what is free on
    the disk of a folder."""

    memory: int
    processes: int
    free: Callable[[Path], int]
    taken: dict[str, tuple[int, int]] = field(default_factory=dict, compare=False)
    """What the commands that go now were last seen to hold, by their mark: how many programs, and
    how many bytes of memory."""


def this_mac() -> Mac:
    """This machine, as the system says it."""
    return Mac(
        memory=os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"),
        processes=os.sysconf("SC_CHILD_MAX"),
        free=lambda folder: shutil.disk_usage(folder).free,
    )


def every(memory: int, processes: int) -> float:
    """How long between two looks: the longest wait with which the double of what is taken in it,
    and in the end that follows, is within the other half of the ``memory`` and of the
    ``processes`` the user had left."""
    fits = min(memory / 4 / MEMORY_SPEED, processes / 4 / PROCESS_SPEED) - END_SECONDS
    return min(MOST_SECONDS, max(LEAST_SECONDS, fits))


class Measure:
    """One command, from before it begins: what its fence holds, looked at again and again."""

    def __init__(self, crowd: Crowd, mark: str, mac: Mac, folder: Path, *, disk_least: int) -> None:
        """``folder`` is on the disk it writes to, of which ``disk_least`` bytes are ELA's."""
        self._crowd = crowd
        self._mark = mark
        self._mac = mac
        self._folder = folder
        there = set(crowd.pids())
        self._own = {pid for pid in there if crowd.holds(pid, mark)}
        self._others = there - self._own
        elsewhere = sum(many for one, (many, _) in mac.taken.items() if one != mark)
        left = max(0, mac.processes - len(there) + elsewhere)
        self.wait = every(mac.memory, left)
        self._processes = left // 2
        self._memory = mac.memory // 2
        double, free = 2 * DISK_SPEED * (self.wait + END_SECONDS), mac.free(folder)
        above = int(min(double, (free - disk_least) / 2))
        # Under the gigabyte nothing begins, but the work that goes is still to be put away.
        self._free = disk_least + above if free > disk_least else free // 2

    def own(self) -> set[int]:
        """The processes of the fence, now. Who was there before the command and was in no fence is
        asked about no more, as long as it is there: a fence is born with a process, and the number
        of one that died comes back only after a hundred thousand others."""
        there = set(self._crowd.pids())
        self._others &= there
        self._own &= there
        new = there - self._others - self._own
        self._own |= {pid for pid in new if self._crowd.holds(pid, self._mark)}
        return self._own

    def too_much(self) -> str | None:
        """What the command takes that it may not, in ELA's words; ``None`` while it does not."""
        own, taken = self.own(), self._mac.taken
        taken[self._mark] = (len(own), sum(self._crowd.footprint(pid) for pid in own))
        many, held = (sum(one) for one in zip(*taken.values(), strict=True))
        was, hold, how = "it was", "it held", ","
        if len(taken) > 1:
            was, hold = "ELA's commands were", "ELA's commands held"
            how = " together, this one the most,"
        if many > self._processes and self._is_the_most(0):
            return f"{was} {many} programs at once{how} and may be {self._processes}"
        if held > self._memory and self._is_the_most(1):
            return f"{hold} {_giga(held)} of memory{how} and may hold {_giga(self._memory)}"
        free = self._mac.free(self._folder)
        if free < self._free:
            return (
                f"it left {_giga(free)} free on the disk, and must leave {_giga(self._free)}: "
                "what it wrote is still there"
            )
        return None

    def _is_the_most(self, what: int) -> bool:
        taken = self._mac.taken
        return taken[self._mark][what] == max(one[what] for one in taken.values())

    def over(self) -> None:
        """Nothing goes any more under this mark."""
        self._mac.taken.pop(self._mark, None)

    async def passed(self) -> str:
        """Look until it takes too much, and say what. What cannot be looked at is too much."""
        try:
            while (why := self.too_much()) is None:
                await asyncio.sleep(self.wait)
        except OSError as error:
            return f"ELA could not see how much it takes ({type(error).__name__})"
        return why


def _giga(size: int) -> str:
    return f"{size / 1e9:.1f} GB"
