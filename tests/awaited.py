"""What a test waits for is an event, never a duration (M9.8, ADR 0094 §1; ADR 0006 §13).

A duration that decides a verdict lies one way or the other: on a slow machine a right product is
red, or a wrong one green. So a test waits for the thing itself — a grace that begins, a lock that
is asked for, a request that is answered —, and three things go with it:

* :func:`first`: the event, or **what happened instead**. Every wait has a ceiling and a message,
  because a wrong product may never send its event, and a test that hangs says nothing;
* :func:`much_later`: «and nothing happens, however long» without waiting for it — the clock of the
  loop is the test's, and :func:`clock_in_hand` moves it by as much as a test needs;
* :func:`ended`: what a test began is over before the test is, fallen or not, and what does not end
  is let go (:func:`let_go`) and named.

**Where a duration is the subject**, and no event can take its place, it says why: :func:`lasts`,
in the place of the number. ``tests/passing_time.py`` reads every sleep, timer and stopwatch of the
suite, and a duration that says nothing is red (M9.12, ADR 0097).

**What the clock of the loop does not move**: a time measured by another clock — ``time``, a thread,
the kernel, a program. Where a wrong product could take its time there, the test counts what it asks
of the system instead (``test_account_window.py``).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, Final

__all__ = [
    "AN_HOUR",
    "CEILING",
    "OF_THE_MACHINE",
    "TURNS",
    "WITH_A_BROWSER",
    "clock_in_hand",
    "ended",
    "first",
    "lasts",
    "let_go",
    "much_later",
    "turns",
]

CEILING: Final = 20.0
"""How long an event is waited for: a deadline for a test that is red, never a time a green one
takes."""
WITH_A_BROWSER: Final = 90
"""The same, **where the browser is a real one** (M9.13). One and wide: what is waited for most
often comes after a launch, and it measures nothing. The slowest launch that ever arrived took 22.53
seconds — of 35,023 in 139 runs, on 2027-01-01, in the macOS job of the giro 53188532930 —: this is
four of them, and half of what a whole test has, so that two in a row still say what never came. And
a test that is still is looked at before it falls (``tests/launch_log.py``). That no wait has
another is a rule (``tests/browser_ceilings.py``)."""
TURNS: Final = 2000
"""The turns of the loop :func:`much_later` lets go by: a product that gives up by small steps, each
with a time of its own, has gone through some hundreds of them."""
AN_HOUR: Final = 3600.0


def lasts(seconds: float, why: str) -> float:
    """``seconds``, and **why a test lets them pass**: what they are, and what a slow machine does
    with them. If a slow machine changes the verdict the reason is an excuse, and the test waits
    for an event instead. A reason where the form of the wait already says it is red too."""
    del why  # it is for who reads, and for the rule
    return seconds


async def first[T](
    event: Awaitable[T], what: str, *against: asyncio.Future[Any], ceiling: float = CEILING
) -> T:
    """Wait for ``event``, and give what it gives. **Whoever of** ``against`` **ends before it is
    the defect itself**, and the message says what it answered; past ``ceiling`` it says ``what``
    never came. An event that came in the same turn as an answer came."""
    waiting = asyncio.ensure_future(event)
    try:
        await asyncio.wait(
            {waiting, *against}, timeout=ceiling, return_when=asyncio.FIRST_COMPLETED
        )
        if waiting.done():
            return waiting.result()
    finally:
        waiting.cancel()
    answered = [one for one in against if one.done()]
    if answered:
        raise AssertionError(f"{answered} came before this did: {what}")
    raise AssertionError(f"this never came, within {ceiling:g} s: {what}")


OF_THE_MACHINE: Final[set[asyncio.Timeout]] = set()
"""The bounds of a whole test, which stay **the seconds that really go by**: a clock in the hand of
the test moves them on with it, and a test that lets two limits go by is not at its own end."""


def clock_in_hand() -> Callable[[float], None]:
    """What moves the clock of this loop on, by so many seconds: a limit that is measured on it is
    over when the test says so, and not when the machine gets there. The real seconds go by under
    it as ever, and it is never moved back. The bound of the whole test is no nearer
    (:data:`OF_THE_MACHINE`)."""
    loop = asyncio.get_running_loop()
    real, ahead = loop.time, 0.0

    def moves_on(seconds: float) -> None:
        nonlocal ahead
        ahead += seconds
        for bound in OF_THE_MACHINE:
            bound.reschedule((bound.when() or 0.0) + seconds)

    loop.time = lambda: real() + ahead  # type: ignore[method-assign]
    return moves_on


async def turns() -> None:
    """Whoever in this loop has something to do has done it: what begins without waiting for
    anybody outside has begun."""
    for _ in range(TURNS):
        await asyncio.sleep(0)


async def much_later() -> None:
    """An hour later, at each of :data:`TURNS` turns of the loop: every timer of asyncio is due, and
    so is the next one a product sets when it gives up by steps. What still waits, waits for an
    event.

    **The clock stays ahead**: it is the loop of this test, which ends with it. A ceiling set before
    is over; the ones set after count as ever."""
    moves_on = clock_in_hand()
    for _ in range(TURNS):
        moves_on(AN_HOUR)
        await asyncio.sleep(0)


async def let_go(task: asyncio.Task[Any], *, ceiling: float = CEILING) -> bool:
    """Cancel ``task`` and wait for its end: whether it ended.

    **One that does not is taken off the list of the loop.** The loop, closing, waits for every
    task of it: one that swallows its cancellation would hold the test for ever, and the message
    that says who would never leave it. ``asyncio._unregister_task`` has an underscore and is
    documented — «Extending», *Task lifetime support*."""
    task.cancel()
    done, _ = await asyncio.wait({task}, timeout=ceiling)
    if not done:
        asyncio._unregister_task(task)  # noqa: SLF001 — documented, see above
    return bool(done)


async def ended(what: str, *tasks: asyncio.Task[Any], ceiling: float = CEILING) -> None:
    """Every one of ``tasks`` is over, waited for one at a time; one that is not is let go, and
    said. How each ended is its own: who began it reads it."""
    late = []
    for task in tasks:
        done, _ = await asyncio.wait({task}, timeout=ceiling)
        if not done:
            late.append(repr(task))
            await let_go(task, ceiling=ceiling)
    if late:
        raise AssertionError(f"{what} did not end within {ceiling:g} s: {late}")
