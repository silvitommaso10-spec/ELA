"""Every browser says **when it has its answer, before it closes anything** (M13.4g, ADR 0098).

Two members of the browser's port close a page inside the time of whoever called them: ``glance``,
inside the deadline of a verifier, and ``downloaded_from``, inside the time of a tool. A closing has
a limit of its own (ADR 0072), and an answer that is already there is not thrown away for it: the
browser **says so** — ``looked``, ``arrived`` —, and the caller's time ends there. An implementation
that forgot would put the closing back inside the caller's time, and nothing but a slow day would
tell.

**A closed world.** The words are derived from the signatures of the port; the implementations from
the trees of ``src/ela``. Each is walked by calling it: here the fakes, which stand in for the
adapters in every test of a tool and of a verifier; the real adapters with the real browsers
(``tests/infrastructure/machine/test_what_is_known_before_the_closing.py``), by **the same two
functions**. An implementation nobody walks makes :func:`test_every_implementation_is_walked`
speak.
"""

from __future__ import annotations

import ast
import inspect
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any, Final

import pytest

from ela.ports import AccountBrowser, Browser, Downloaded, DownloadNotStarted, Glanced, LeftSite
from ela.testing.fakes import FakeAccountBrowser, FakeBrowser, FakePage, FakeStop
from tests.architecture.rules import parsed, walked
from tests.architecture.violations import PACKAGE_ROOT

WORDS: Final = {"glance": "looked", "downloaded_from": "arrived"}
"""The members of the port that say something while they run, and the word of each."""

FAKES: Final = {"testing.fakes.FakeBrowser": FakeBrowser}
FAKES_OF_THE_PROFILE: Final = {"testing.fakes.FakeAccountBrowser": FakeAccountBrowser}
REAL: Final = {
    "infrastructure.machine.browser.PlaywrightBrowser",
    "infrastructure.machine.account.AccountChrome",
}
"""The adapters, walked with the real browsers and not here: no architecture test launches one."""

FILE: Final = b"the bytes of a file, whole\n"


class Told(Exception):
    """What whoever is told raises, in the walks that ask what a browser does then."""


def words(port: type) -> dict[str, str]:
    """The members of ``port`` that are handed something to call with nothing to say but *now*."""
    return {
        name: parameter.name
        for name, member in inspect.getmembers(port, inspect.isfunction)
        for parameter in inspect.signature(member).parameters.values()
        if parameter.annotation == "Callable[[], None]"
    }


def implementations(root: Path) -> set[str]:
    """Every class under ``root`` that has a member of :data:`WORDS` of its own, but the port."""
    return {
        f"{'.'.join(path.relative_to(root).with_suffix('').parts)}.{one.name}"
        for path in sorted(root.rglob("*.py"))
        if path != root / "ports.py"
        for one in walked(parsed(path))
        if isinstance(one, ast.ClassDef)
        and any(isinstance(each, ast.AsyncFunctionDef) and each.name in WORDS for each in one.body)
    }


async def unsaid_by_a_look(
    browser: Any, address: str, pages: Callable[[Any], Collection[str]]
) -> list[str]:
    """What is wrong in how ``browser`` says that a look is over: a look that answers, one that
    finds the page elsewhere, one of a page a task holds, and one whose word raises. Each time the
    word comes **once, after the last question to the boundary and with the page still there**; and
    then the page is gone — or, held, it stays."""
    found: list[str] = []
    ends = {"answers": None, "elsewhere": LeftSite, "held": None, "raises": Told}
    for how, end in ends.items():
        asked, inside, said, before = [0], [True], list[tuple[bool, int]](), 0

        def allowed(url: str, asked: list[int] = asked, inside: list[bool] = inside) -> bool:
            asked[0] += 1
            return inside[0]

        opened = await browser.open(address, allowed, FakeStop())
        await (browser.hold if how == "held" else browser.keep)(opened.page)
        inside[0], before = how != "elsewhere", asked[0]

        def looked(
            page: str = opened.page, how: str = how, said: Any = said, asked: Any = asked
        ) -> None:
            said.append((page in pages(browser), asked[0]))
            if how == "raises":
                raise Told

        ended: type[BaseException] | None = None
        try:
            await browser.glance(opened.page, selector=None, expect=None, seconds=0, looked=looked)
        except (LeftSite, Told) as error:
            ended = type(error)
        if [there for there, _ in said] != [True]:
            found.append(f"glance, {how}: said {said}, and not once with the page still there")
        elif not before < said[0][1] == asked[0]:
            found.append(f"glance, {how}: said before the look was over")
        if (opened.page in pages(browser)) is not (how == "held"):
            found.append(f"glance, {how}: the page was not left as it should")
        if ended is not end:
            found.append(f"glance, {how}: ended with {ended}")
        await browser.close(opened.page)
    return found


async def unsaid_by_a_download(
    browser: Callable[[str], Any],
    addresses: dict[str, str],
    into: Path,
    pages: Callable[[Any], Collection[str]],
    *,
    open_then: int,
) -> list[str]:
    """The same of a download from an address: one that arrives, an address that is a page, and one
    whose word raises. The word comes **once, with the file whole in its folder and the page still
    there** — ``open_then`` pages: a fake opens none for a download —, never for a download that did
    not begin; and if it raises nobody has that download: no file stays, and no page."""
    found: list[str] = []
    ends = {"arrives": Downloaded, "nothing": DownloadNotStarted, "raises": Told}
    for how, end in ends.items():
        made, said = browser(how), list[bool]()

        def arrived(how: str = how, said: list[bool] = said, made: Any = made) -> None:
            whole = [one.read_bytes() for one in into.iterdir()] == [FILE]
            said.append(whole and len(pages(made)) == open_then)
            if how == "raises":
                raise Told

        ended: type | None = None
        try:
            got = await made.downloaded_from(
                addresses[how], lambda url: True, FakeStop(), str(into), arrived
            )
            ended = type(got)
        except (DownloadNotStarted, Told) as error:
            ended = type(error)
        if said != ([] if how == "nothing" else [True]):
            found.append(f"downloaded_from, {how}: said {said}")
        left = sorted(one.name for one in into.iterdir())
        if len(left) != (how == "arrives") or pages(made):
            found.append(f"downloaded_from, {how}: left {len(left)} files, and {pages(made)}")
        if ended is not end:
            found.append(f"downloaded_from, {how}: ended with {ended}")
        for one in into.iterdir():
            one.unlink()
    return found


def of_a_fake(made: Any) -> Collection[str]:
    return list(made._open)


ADDRESS: Final = "https://sito.example/"


async def unsaid(made: Callable[..., Any], into: Path) -> list[str]:
    """Both walks, of a fake."""
    return [
        *await unsaid_by_a_look(made(), ADDRESS, of_a_fake),
        *await unsaid_by_a_download(
            lambda how: made(FakePage(download=None if how == "nothing" else FILE)),
            dict.fromkeys(("arrives", "nothing", "raises"), ADDRESS),
            into,
            of_a_fake,
            open_then=0,
        ),
    ]


def test_the_words_are_the_ones_of_the_port() -> None:
    """A member of the port that gets a word of its own, and no walk here, is red."""
    assert words(Browser) == WORDS
    assert words(AccountBrowser) == WORDS


def test_no_browser_may_forget_a_word() -> None:
    """Neither has a default: a caller that gives no word, and an implementation that takes none,
    are errors of types."""
    for member, word in WORDS.items():
        parameter = inspect.signature(getattr(Browser, member)).parameters[word]
        assert parameter.default is inspect.Parameter.empty, f"{member}: {word}"


def test_every_implementation_is_walked() -> None:
    assert implementations(PACKAGE_ROOT) == {*FAKES, *FAKES_OF_THE_PROFILE, *REAL}


def test_an_implementation_nobody_walks_is_found(package_copy: Path) -> None:
    (package_copy / "infrastructure" / "another.py").write_text(
        "class Another:\n    async def glance(self, page): ...\n", encoding="utf-8"
    )

    assert "infrastructure.another.Another" in implementations(package_copy)


@pytest.mark.parametrize("made", [*FAKES.values(), *FAKES_OF_THE_PROFILE.values()])
async def test_every_fake_says_when_it_has_its_answer(
    made: Callable[..., Any], tmp_path: Path
) -> None:
    assert await unsaid(made, tmp_path) == []


# ----------------------------------------------------------------------------------------------
# The negative cases: each a fake that gets one thing wrong
# ----------------------------------------------------------------------------------------------


class Silent(FakeBrowser):
    """One that says neither."""

    async def glance(self, page: str, **asked: Any) -> Glanced:
        return await super().glance(page, **{**asked, "looked": lambda: None})

    async def downloaded_from(self, *asked: Any) -> Downloaded:
        return await super().downloaded_from(*asked[:-1], lambda: None)


class TooEarly(FakeBrowser):
    """One that says both before it has anything."""

    async def glance(self, page: str, **asked: Any) -> Glanced:
        asked["looked"]()
        return await super().glance(page, **{**asked, "looked": lambda: None})

    async def downloaded_from(self, *asked: Any) -> Downloaded:
        asked[-1]()
        return await super().downloaded_from(*asked[:-1], lambda: None)


class TooLate(FakeBrowser):
    """One that says that a look is over once the page is closed, and only if it went well."""

    async def glance(self, page: str, **asked: Any) -> Glanced:
        glanced = await super().glance(page, **{**asked, "looked": lambda: None})
        asked["looked"]()
        return glanced


class LeavingThePage(FakeBrowser):
    """One that leaves the page open when whoever is told raises."""

    async def glance(self, page: str, **asked: Any) -> Glanced:
        try:
            return await super().glance(page, **asked)
        except Told:
            self._open[page] = True
            raise


async def test_a_browser_that_says_nothing_is_found(tmp_path: Path) -> None:
    found = await unsaid(Silent, tmp_path)

    for how in ("answers", "elsewhere", "held", "raises"):
        assert f"glance, {how}: said [], and not once with the page still there" in found
    assert {"downloaded_from, arrives: said []", "downloaded_from, raises: said []"} <= set(found)


async def test_a_browser_that_speaks_too_early_is_found(tmp_path: Path) -> None:
    found = await unsaid(TooEarly, tmp_path)

    assert "glance, answers: said before the look was over" in found
    assert "downloaded_from, arrives: said [False]" in found
    assert "downloaded_from, nothing: said [False]" in found


async def test_a_browser_that_speaks_once_the_page_is_closed_is_found(tmp_path: Path) -> None:
    found = await unsaid(TooLate, tmp_path)

    assert any(one.startswith("glance, answers: said [(False") for one in found), found
    assert "glance, elsewhere: said [], and not once with the page still there" in found


async def test_a_browser_that_leaves_the_page_when_its_word_raises_is_found(
    tmp_path: Path,
) -> None:
    assert await unsaid(LeavingThePage, tmp_path) == [
        "glance, raises: the page was not left as it should"
    ]
