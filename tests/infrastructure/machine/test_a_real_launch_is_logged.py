"""A real launch leaves a line that says it arrived, how long it took, and with which browser
(M9.9, ``tests/launch_log.py``): the browser of the profile and the empty one, each without a
window, through the adapters of the product.

The fixtures are those of ``test_account_browser.py``: a folder of its own under ``/tmp`` for
every test, and nothing left on the machine.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine.browser import PlaywrightBrowser
from ela.testing.fakes import FakeStop
from tests import launch_log
from tests.infrastructure.machine import test_account_browser as account
from tests.infrastructure.machine import test_browser as shell
from tests.infrastructure.machine.test_account_browser import chrome, everywhere

served = account.served
nothing_left_behind = account.nothing_left_behind
profile = account.profile
browser = shell.browser

PAGES: dict[str, tuple[int, dict[str, str], str]] = {"/": (200, {}, "<p>here</p>")}


@pytest.fixture
def log(tmp_path: Path) -> Iterator[Path]:
    folder = tmp_path / "log"
    undone = launch_log.installed(launch_log.Instrument(folder, temporary=(tmp_path,)))
    yield folder
    undone()


def lines(folder: Path) -> list[dict[str, Any]]:
    (file,) = folder.glob("*.jsonl")
    return [json.loads(one) for one in file.read_text().splitlines()]


def said(folder: Path) -> list[tuple[str, str]]:
    """What was written but the looks: a launch that took its minute has them, and is as well a
    launch that arrived."""
    return [(one["kind"], one["event"]) for one in lines(folder) if "at" not in one]


PAIRS = [("driver", "begin"), ("driver", "end"), ("launch", "begin"), ("launch", "end")]


async def test_the_browser_of_the_profile_leaves_a_line_that_it_arrived(
    log: Path, profile: Path, served: list[account.Site]
) -> None:
    web = shell.site(served, PAGES)
    browser = chrome(profile)

    started = time.monotonic()
    opened = await browser.open(web.origin + "/", everywhere, FakeStop())
    await browser.close(opened.page)
    took = time.monotonic() - started

    assert said(log) == PAIRS
    last = lines(log)[-1]
    assert (last["outcome"], last["browser"], last["window"]) == ("arrived", "profile", False)
    assert 0 < last["seconds"] <= round(took, 3) + 0.001, "the launch is inside the opening"
    assert str(profile) not in json.dumps(lines(log))


async def test_the_empty_browser_leaves_a_line_that_it_arrived(
    log: Path, browser: PlaywrightBrowser, served: list[account.Site]
) -> None:
    web = shell.site(served, PAGES)

    opened = await browser.open(web.origin + "/", everywhere, FakeStop())
    await browser.close(opened.page)

    assert said(log) == PAIRS
    last = lines(log)[-1]
    assert (last["outcome"], last["browser"], last["window"]) == ("arrived", "empty", False)
    assert last["what"] == "launch"
