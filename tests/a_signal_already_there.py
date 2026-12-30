"""A program told **before its wait begins** (M9.8b): it starts with the signal already there.

A program of the tests says «I am ready» and then waits to be told. With a Python function on the
signal there is an instant — after its last instruction, before the wait — in which the signal is
taken by the interpreter and seen by nobody until the wait is over. Whoever waits with
``signal.sigwait``, on a signal it has blocked, has no such instant.

**What this builds**: a process that blocks the signal, sends it to itself, and then becomes the
program (``runpy``, as ``__main__``). The signal has arrived, for certain, when the wait begins, and
nothing has been waited for to get there.

**What it does not build**: that instant itself, which takes compiled code to hold open. A program
with a function on the signal stays here because the signal is blocked, not because it fell in the
instant; and one that woke by small steps to look at a flag would be right, and would stay too. So
what is held is the form — who waits for a signal blocks it and takes it —, not the count of the
signals lost: that is measured with a probe (``docs/milestones/M9.8b.md``).

**And the other half of the form**, that the program blocks the signal by itself, before it says it
is ready: :func:`told_at_the_door` blocks nothing for it, and sends the signal when the program goes
to wait, as the last thing before ``signal.sigwait``. One that has not blocked it dies of it.
"""

from __future__ import annotations

import asyncio
import contextlib
import signal
import sys
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from pathlib import Path

__all__ = ["told_at_the_door", "told_before_it_waits"]

HARNESS = """
import os, runpy, signal, sys, time
number = int(sys.argv[1])
signal.pthread_sigmask(signal.SIG_BLOCK, {number})
signal.signal(number, signal.SIG_DFL)
os.kill(os.getpid(), number)
sys.argv = sys.argv[2:]
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    print(time.time(), flush=True)
"""
"""``SIG_DFL`` first: a worker of the suite may ignore a signal, a child inherits that, and an
ignored signal does not stay there. The line it prints is when the program ended."""
AT_THE_DOOR = """
import os, runpy, signal, sys
number, born, wait = int(sys.argv[1]), sys.argv[2], signal.sigwait
def told(numbers):
    os.kill(os.getpid(), number)
    return wait(numbers)
signal.signal(number, signal.SIG_IGN if born == "ignoring" else signal.SIG_DFL)
signal.sigwait = told
sys.argv = sys.argv[3:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
"""Nothing is blocked for the program. ``ignoring``: what a parent ignored is inherited, and macOS
throws such a signal away even where it is blocked, so the program has to take it back."""


def told_before_it_waits(
    program: Path, number: signal.Signals, *arguments: str
) -> AbstractAsyncContextManager[asyncio.subprocess.Process]:
    """``program``, with ``number`` already there."""
    return _started(HARNESS, str(int(number)), str(program), *arguments)


def told_at_the_door(
    program: Path, number: signal.Signals, *arguments: str, born: str = "ignoring"
) -> AbstractAsyncContextManager[asyncio.subprocess.Process]:
    """``program``, told ``number`` as it goes to wait for it, and born ``ignoring`` it or not."""
    return _started(AT_THE_DOOR, str(int(number)), born, str(program), *arguments)


@contextlib.asynccontextmanager
async def _started(harness: str, *arguments: str) -> AsyncIterator[asyncio.subprocess.Process]:
    """It is killed, and waited for, if it is still here when the test is over."""
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        harness,
        *arguments,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
    )
    try:
        yield process
    finally:
        if process.returncode is None:
            process.kill()
        await process.wait()
