"""What the closings of an opening killed, written under its name (M13.11, ADR 0075 §7).

The limit of a closing (ADR 0072) kills what the opening had started; since M13.11 it also writes
the names under the opening the tool chose, and ``killed_under`` hands them over once. Built here
with a closing that never ends and no driver — the limit leaves it, and says so —, so no browser
is started.
"""

from __future__ import annotations

import asyncio

from ela.infrastructure.machine.browser import KILLS_KEPT, LEFT, PlaywrightBrowser


async def nothing() -> None:
    return None


def an_adapter(told: list[tuple[str, ...]]) -> PlaywrightBrowser:
    return PlaywrightBrowser(
        asyncio.Event(),
        environment={},
        kept=nothing,
        system="Darwin",
        closing=0.001,
        killed=told.append,
    )


async def test_a_closing_past_its_limit_writes_what_it_left_under_its_opening() -> None:
    told: list[tuple[str, ...]] = []
    browser = an_adapter(told)
    never = asyncio.ensure_future(asyncio.Event().wait())

    await browser._limited(never, lambda: [], None, "apertura")

    assert await browser.killed_under("apertura") == (LEFT,)
    assert await browser.killed_under("apertura") == (), "handed over once"
    assert told == [(LEFT,)], "and said where ELA says every kill of a closing, as before"


async def test_a_closing_of_nobody_s_opening_writes_under_no_name() -> None:
    told: list[tuple[str, ...]] = []
    browser = an_adapter(told)
    never = asyncio.ensure_future(asyncio.Event().wait())

    await browser._limited(never, lambda: [], None, "")

    assert browser._kills == {}
    assert told == [(LEFT,)]


async def test_the_adapter_keeps_the_kills_of_a_bounded_number_of_openings() -> None:
    browser = an_adapter([])
    for index in range(KILLS_KEPT + 1):
        never = asyncio.ensure_future(asyncio.Event().wait())
        await browser._limited(never, lambda: [], None, f"apertura-{index}")

    assert len(browser._kills) == KILLS_KEPT
    assert await browser.killed_under("apertura-0") == (), "the oldest went first"
    assert await browser.killed_under(f"apertura-{KILLS_KEPT}") == (LEFT,)
