"""The bench of the tests that ask the real kernel: the fences are the product's, the home is the
test's, and the stand-in is one for all of them — macOS looks at a program it has never seen for a
couple of seconds the first time it starts."""

from __future__ import annotations

from pathlib import Path

from ela.infrastructure.machine.fences.kernel import loaded

from ela.ports import Ran
from tests.infrastructure.machine.fences.support import NEVER, Bench, bench

__all__ = ["NEVER", "Bench", "in_the_hands", "real_bench"]


def real_bench(root: Path, tools: Path, **changed: object) -> Bench:
    """A project in ``root`` under the kernel of this Mac."""
    kernel = loaded()
    assert kernel is not None, "this Mac has no Seatbelt: nothing here can be proved"
    return bench(root, kernel, tools=tools, **changed)  # type: ignore[arg-type]


async def in_the_hands(made: Bench, line: str, *, seconds: float = 20.0) -> Ran:
    """A line of ``sh`` in the hands of a project, as the product runs one."""
    argv = ("/bin/sh", "-c", line)
    return await made.shop.handle(argv, NEVER, seconds=seconds, head=100_000)
