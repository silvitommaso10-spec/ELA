"""The sentence «for now ELA does not look at it» is held by who looks at the memory (M15.4,
decision 164), in its two directions, each with one reader more."""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import get_type_hints

import pytest

from ela.memory import Presence, Presences
from tests.architecture.rules import MEMORY_READERS
from tests.architecture.violations import PACKAGE_ROOT, copy_package
from tests.memory.who_looks import (
    APP,
    LEARNER,
    NO_WORD,
    ROOT,
    who_can_say_yes,
    who_looks,
    wrong_with,
)

PLANNER = Path("planner") / "planner.py"


def test_today_only_who_shows_it_and_who_composes_ela_have_it() -> None:
    assert who_looks(PACKAGE_ROOT) == ()


def test_one_reader_more_makes_the_sentence_false() -> None:
    """The list of rule 85 with the Planner in it: the day of block 2."""
    looking = who_looks(PACKAGE_ROOT, MEMORY_READERS | {PLANNER})
    assert looking == (PLANNER.as_posix(),)
    wrong = wrong_with(True, looking)
    assert wrong is not None
    assert PLANNER.as_posix() in wrong and "not true any more" in wrong and "Change" in wrong
    assert wrong_with(False, looking) is None  # taken away, as it has to be


def test_with_nobody_else_the_sentence_has_to_be_there() -> None:
    assert wrong_with(True, ()) is None
    missing = wrong_with(False, ())
    assert missing is not None and "nothing says so" in missing


@pytest.mark.parametrize(
    "line",
    [
        "planner = Planner(memory=memory)",
        "ela = Ela(remembers=memory)",
        "ask = memory.search",
        "other = memory",
        "planner = Planner(MemoryRoom(folder))",
        "search = memory.room.search",
    ],
)
def test_who_composes_ela_can_hand_it_to_nobody_unseen(tmp_path: Path, line: str) -> None:
    """``composition/root.py`` is in the list already: the list would not change that day."""
    pkg_root = copy_package(tmp_path)
    root = pkg_root / ROOT
    text, here = root.read_text(encoding="utf-8"), "        # The bell of the companion: built"
    assert text.count(here) == 1
    root.write_text(text.replace(here, f"        {line}\n{here}"), encoding="utf-8")

    at = text[: text.index(here)].count("\n") + 1
    assert who_looks(pkg_root) == (f"{ROOT.as_posix()}:{at}",)


@pytest.mark.parametrize(
    "line", ["talk = Talk(ela.memory)", "talk = Talk(ela.memory.search)", "await ela.memory.one(1)"]
)
def test_who_starts_ela_can_hand_it_to_nobody_unseen(tmp_path: Path, line: str) -> None:
    pkg_root = copy_package(tmp_path)
    app = pkg_root / APP
    text, here = app.read_text(encoding="utf-8"), "    await ela.memory.begin(cut)\n"
    assert text.count(here) == 1
    app.write_text(text.replace(here, f"{here}    {line}\n"), encoding="utf-8")

    at = text[: text.index(here)].count("\n") + 2
    assert who_looks(pkg_root) == (f"{APP.as_posix()}:{at}",)


def test_who_asks_the_routes_of_the_memory_is_seen(tmp_path: Path) -> None:
    """It names no memory, so rule 85 does not see it."""
    pkg_root = copy_package(tmp_path)
    (pkg_root / "api" / "talk.py").write_text(
        "from ela.api.memory import search\n\n\nasync def answer(ela, words):\n"
        "    return await search(words, ela)\n",
        encoding="utf-8",
    )

    assert who_looks(pkg_root) == ("api/talk.py",)


def test_nobody_can_say_yes_yet_and_so_who_learns_looks_at_nothing() -> None:
    """The page where the yes is said comes with block 2B: that day this falls, with the sentence of
    the surfaces and with what README and STATO say."""
    assert who_can_say_yes(PACKAGE_ROOT) == ()
    assert LEARNER in MEMORY_READERS


def test_the_day_a_yes_can_be_said_who_learns_looks_at_the_memory(tmp_path: Path) -> None:
    pkg_root = copy_package(tmp_path)
    page = pkg_root / "api" / "memory.py"
    page.write_text(
        f"{page.read_text(encoding='utf-8')}\n\nasync def agree(ela, text):\n"
        "    await ela.memory.say_yes(text, 'mac')\n",
        encoding="utf-8",
    )
    lines = (pkg_root / ROOT).read_text(encoding="utf-8").split("\n")
    handed = {
        f"{ROOT.as_posix()}:{at}" for at, one in enumerate(lines, 1) if "memory.learning" in one
    }

    assert who_can_say_yes(pkg_root) == ("api/memory.py",)
    assert len(handed) == 2
    assert set(who_looks(pkg_root)) == {LEARNER.as_posix(), *handed}
    wrong = wrong_with(True, who_looks(pkg_root))
    assert wrong is not None and "not true any more" in wrong


def test_who_only_asks_whether_it_is_there_is_told_no_word() -> None:
    """Every public method of the door the verifier has: what it returns is one of four names."""
    assert Presences.__name__.lower() == NO_WORD
    methods = [
        one for name, one in inspect.getmembers(Presences, callable) if not name.startswith("_")
    ]
    assert methods
    assert {get_type_hints(one)["return"] for one in methods} == {Presence}
    assert {one.value for one in Presence} == {"there", "over", "taken", "never"}
