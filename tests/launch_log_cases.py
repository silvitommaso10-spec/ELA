"""What the tests of the log of the launches run **in a pytest of their own** (M9.9,
``tests/launch_log.py``) — never collected by the suite: the name of this file is not a test
module's. A program of the test's in the place of the browser (``PROGRAMS``, a folder); no browser.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from playwright.async_api import BrowserType, async_playwright
from playwright.async_api._context_manager import PlaywrightContextManager

PROGRAMS = Path(os.environ["PROGRAMS"])


async def test_the_functions_of_playwright_are_its_own() -> None:
    """Passes only where nothing wrapped them."""
    for one in (
        PlaywrightContextManager.__aenter__,
        BrowserType.launch,
        BrowserType.launch_persistent_context,
    ):
        assert not hasattr(one, "_ela_launch_log")
        assert "playwright" in one.__code__.co_filename


async def test_passes() -> None:
    async with async_playwright() as playwright:
        assert playwright.chromium.name == "chromium"


async def test_fails_for_a_launch() -> None:
    async with async_playwright() as playwright:
        await playwright.chromium.launch(executable_path=PROGRAMS / "ends")


async def test_its_launch_is_cancelled(tmp_path: Path) -> None:
    async with async_playwright() as playwright:
        launching = asyncio.create_task(
            playwright.chromium.launch_persistent_context(
                tmp_path / "profile", executable_path=PROGRAMS / "silent"
            )
        )
        while not (PROGRAMS / "silent.born").exists():  # noqa: ASYNC110 — a file, no event
            await asyncio.sleep(0.02)
        launching.cancel()
        await launching
