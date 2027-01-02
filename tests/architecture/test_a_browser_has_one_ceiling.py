"""**A wait for a fact of a real browser has one ceiling** (M9.13). Which modules have a real
browser, what a ceiling is, when it is right and what the rule does not see are in
``tests/browser_ceilings.py``; here is what it is held to, and the whole of ``tests/``.

It is a rule on ``tests/``, as M9.12's, and not one of the numbered ones of ``rules.py``.
"""

from __future__ import annotations

import ast
import textwrap
from pathlib import Path

import pytest

from tests.browser_ceilings import ANOTHER, ITS_OWN, NO_REASON, every, has_a_browser

TESTS = Path(__file__).parents[1]

OF_A_BROWSER = "nothing_left_behind = shell.nothing_left_behind\n"
"""What makes a module of these one whose browser is real."""

RED: dict[str, dict[str, str]] = {
    ANOTHER: {
        "the time of a block": "async with asyncio.timeout(20): ...",
        "a wait for a task": "await asyncio.wait_for(step, 20)",
        "a wait for a task, by its name": "await asyncio.wait_for(step, timeout=20)",
        "the time of anything that has one": "page.get_by_text('a').wait_for(timeout=10_000)",
        "the time of a program": "subprocess.run(program, timeout=60)",
        "a wait for an event of a thread": "held.wait(20)",
        "a thread waited for": "serving.join(5)",
        "the ceiling of who has no browser": "await asyncio.wait({step}, timeout=CEILING)",
        "a name of the module": "await asyncio.wait({step}, timeout=LONG)",
        "a deadline by the loop's clock": "deadline = asyncio.get_running_loop().time() + 20",
        "a deadline by the clock of the machine": "deadline = LONG + time.monotonic()",
        "the time of a tool": "Browsing(sites=sites, origin=origin, timeout_seconds=30)",
        "a grace that is over by itself": "await browser.settle(lambda: asyncio.sleep(20))",
        "less than the one": "await asyncio.wait({step}, timeout=WITH_A_BROWSER - 80)",
        "a part of the one": "await asyncio.wait({step}, timeout=WITH_A_BROWSER * 0.1)",
        "what a function makes a ceiling of": """
            async def ended_within(step, seconds):
                await asyncio.wait({step}, timeout=seconds)

            async def test_a():
                await ended_within(step, 6)
        """,
        "the same, by its name": """
            async def ended_within(step, *, seconds):
                await asyncio.wait({step}, timeout=seconds)

            async def test_a():
                await ended_within(step, seconds=6)
        """,
        "what a function hands on to one that makes a ceiling of it": """
            async def ended_within(step, seconds):
                await over(step, seconds)

            async def over(step, seconds):
                await done(step, seconds)

            async def done(step, seconds):
                await asyncio.wait({step}, timeout=seconds)

            async def test_a():
                await ended_within(step, 6)
        """,
        "what a method makes a ceiling of": """
            class Site:
                def held(self, seconds):
                    self.go.wait(seconds)

            def test_a():
                site.held(6)
        """,
        "the ceiling a function has by itself": """
            async def ended_within(step, seconds=6):
                await asyncio.wait({step}, timeout=seconds)
        """,
        "the limit of a closing, short": "PlaywrightBrowser(asyncio.Event(), closing=2.0)",
        "the limit of a closing, ELA's": "AccountChrome(asyncio.Event(), closing=CLOSING)",
        "the limit a browser is asked for with": "browser = bounds.empty(closing=LIMIT)",
        "the limit a function has by itself": """
            def empty(*, closing=CLOSING):
                return PlaywrightBrowser(asyncio.Event(), closing=closing)
        """,
        "the limit a function hands on, or has by itself": """
            def chrome(**options):
                return AccountChrome(asyncio.Event(), closing=options.pop("closing", CLOSING))
        """,
        "a limit by its place, in a function that hands it on": """
            def empty(closing):
                return PlaywrightBrowser(asyncio.Event(), closing=closing)

            def made():
                return empty(2.0)
        """,
    },
    ITS_OWN: {
        "a tool left to ELA's time": "Browsing(sites=sites, origin=origin)",
        "a helper left to the ceiling of who has no browser": "await first(event, 'it came')",
        "the same, after a dot": "await awaited.ended('the step', step)",
    },
    NO_REASON: {
        "a duration without a reason": "await asyncio.wait({step}, timeout=lasts(1.0, 'short'))",
        "a reason that is not written there": "await asyncio.wait({step}, timeout=lasts(1.0, why))",
    },
}

GREEN: dict[str, str] = {
    "the one": "async with asyncio.timeout(WITH_A_BROWSER): ...",
    "its milliseconds": "page.get_by_text('a').wait_for(timeout=WITH_A_BROWSER * 1000)",
    "two of them": "holder.wait(timeout=2 * WITH_A_BROWSER)",
    "a deadline with it": "deadline = asyncio.get_running_loop().time() + WITH_A_BROWSER",
    "the bound of a whole test": "async with asyncio.timeout(bounds.NO_TEST_WAITS_FOR_EVER): ...",
    "no ceiling, said": "async with asyncio.timeout(None): ...",
    "a tool with it": "Browsing(sites=s, origin=o, timeout_seconds=WITH_A_BROWSER)",
    "a helper given it": "await first(event, 'it came', ceiling=WITH_A_BROWSER)",
    "a time that is the subject": (
        "await asyncio.wait({step}, timeout=lasts(1.0, 'who waits gives up here'))"
    ),
    "a closing with it": "PlaywrightBrowser(asyncio.Event(), closing=WITH_A_BROWSER)",
    "a closing whose time is the subject": (
        "AccountChrome(asyncio.Event(), closing=lasts(2.0, 'the formula is what is tested'))"
    ),
    "a limit somebody gives": """
        def empty(*, closing=WITH_A_BROWSER):
            return PlaywrightBrowser(asyncio.Event(), closing=closing)

        def made():
            return empty()
    """,
    "what somebody gives": """
        async def ended_within(step, seconds=WITH_A_BROWSER):
            await asyncio.wait({step}, timeout=seconds)

        async def test_a():
            await ended_within(step)
    """,
}

NOT_CEILINGS: dict[str, str] = {
    "a wait with no time": "await asyncio.wait({step}); held.wait()",
    "words put together": "','.join(names)",
    "a day": "cookie = {'expires': time.time() + 30 * 24 * 3600}",
    "what was written for all at once": "Browsing(**given)",
}


def reds(root: Path, **sources: str) -> dict[str, list[tuple[int, str]]]:
    """A suite of these modules and the helpers of this one: what the rule says of each."""
    folder = root / "tests"
    folder.mkdir()
    sources["awaited"] = (TESTS / "awaited.py").read_text(encoding="utf-8")
    for name, source in sources.items():
        (folder / f"{name}.py").write_text(source, encoding="utf-8")
    return {
        path: sorted((one.line, one.wrong) for one in these)
        for path, these in every(folder).items()
    }


def of_a_browser(source: str) -> str:
    return OF_A_BROWSER + textwrap.dedent(source)


@pytest.mark.parametrize(
    ("source", "wrong"),
    [
        pytest.param(source, wrong, id=name)
        for wrong, these in RED.items()
        for name, source in these.items()
    ],
)
def test_another_ceiling_is_red_and_says_why(tmp_path: Path, source: str, wrong: str) -> None:
    (said,) = reds(tmp_path, test_a=of_a_browser(source)).values()
    assert [one for _, one in said if one] == [wrong]


@pytest.mark.parametrize(
    "source", [pytest.param(source, id=name) for name, source in GREEN.items()]
)
def test_the_one_is_right(tmp_path: Path, source: str) -> None:
    (said,) = reds(tmp_path, test_a=of_a_browser(source)).values()
    assert said and {one for _, one in said} == {""}


@pytest.mark.parametrize(
    "source", [pytest.param(source, id=name) for name, source in NOT_CEILINGS.items()]
)
def test_what_is_no_ceiling_is_not_found(tmp_path: Path, source: str) -> None:
    assert reds(tmp_path, test_a=of_a_browser(source)) == {"test_a.py": []}


def test_a_ceiling_is_found_at_its_line_and_a_helper_in_the_module_it_is_of(tmp_path: Path) -> None:
    """``limits.ended_within(step, 6)``: the number is red where it is written, and what makes a
    ceiling of it is in another module."""
    helper = (
        "async def ended_within(step, seconds):\n    await asyncio.wait({step}, timeout=seconds)"
    )
    uses = "async def test_a():\n    await limits.ended_within(step, 6)\n"
    said = reds(tmp_path, limits=of_a_browser(helper), test_a=of_a_browser(uses))
    assert said == {"limits.py": [(3, "")], "test_a.py": [(3, ANOTHER)]}


def test_a_browser_left_to_the_limit_of_who_makes_it_is_red_where_it_is_asked_for(
    tmp_path: Path,
) -> None:
    """``bounds.empty()``: its closings have the limit ``empty`` has by itself, in another module —
    red there, and in every module that asks for one and says nothing."""
    helper = (
        "def empty(*, closing=CLOSING):\n"
        "    return PlaywrightBrowser(asyncio.Event(), closing=closing)"
    )
    uses = "browser = bounds.empty()\nother = bounds.empty(closing=WITH_A_BROWSER)\n"
    said = reds(tmp_path, bounds=of_a_browser(helper), test_a=of_a_browser(uses))
    assert said == {"bounds.py": [(2, ANOTHER), (3, "")], "test_a.py": [(2, ITS_OWN), (3, "")]}


@pytest.mark.parametrize(
    ("source", "real"),
    [
        ("nothing_left_behind = shell.nothing_left_behind", True),
        ("from tests.infrastructure.machine.test_browser import nothing_left_behind", True),
        ("async def nothing_left_behind(): ...", True),
        (
            "from ela.composition.node import the_node_s_browser\n"
            "pytestmark = machines.needs(machines.WINDOWS, why='the installed Chrome')",
            True,
        ),
        ("from ela.composition.node import the_node_s_browser", False),
        ("pytestmark = machines.needs(machines.WINDOWS, why='a Job Object')", False),
        ("from ela.testing.fakes import FakeBrowser", False),
    ],
)
def test_whose_browser_is_a_real_one(source: str, real: bool) -> None:
    assert has_a_browser(ast.parse(source)) is real


def test_every_wait_for_a_real_browser_has_the_one_ceiling() -> None:
    """The whole of ``tests/``."""
    these = every(TESTS)

    assert {"infrastructure/machine/test_browser.py", "test_profile_browser.py"} <= set(these)
    assert sum(map(len, these.values())) > len(these), "it reads the waits"
    wrong = [
        f"tests/{path}:{one.line}: {one.text} — {one.wrong}"
        for path, found in these.items()
        for one in found
        if one.wrong
    ]
    assert wrong == [], (
        "a launch may take what it takes: wait with tests.awaited.WITH_A_BROWSER; or, where the "
        "time is what the test is about, say why with tests.awaited.lasts"
    )
