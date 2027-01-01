"""ADR 0098 — the time of whoever waits ends with the answer, not with the closing (M13.4g) — held
to the tree: its state and the index, the two ADRs it revises saying so on their state line and no
other, the sentences it dates written beside the ones they revise, and its words, its constant and
its tests the code's.
"""

from __future__ import annotations

import ast
import inspect
import re
from pathlib import Path

from ela.infrastructure.machine import browser as adapter
from ela.ports import Browser
from ela.tools import browser_files
from ela.tools.verifiers import LOOK_GRACE_SECONDS
from tests.architecture.test_every_browser_says_when_it_has_its_answer import WORDS
from tests.docs.test_adr_a_closing_has_a_limit import (
    revised_by_the_list,
    revised_by_their_state,
    status_of,
)

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs" / "adr"
ADR_PATH = ADRS / "0098-the-callers-time-ends-with-the-answer.md"
MILESTONE = ROOT / "docs" / "milestones" / "M13.4g.md"
REVISED_MARK = "**Rivista da ADR 0098 (M13.4g)**"
DATED = "***Rivista da ADR 0098 (M13.4g), il 2027-01-01.***"
REVISED: dict[str, tuple[str, ...]] = {"0052": ("9",), "0072": ("1", "8", "10")}
"""The ADRs it revises, and the sections of each."""


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def text_of(number: str) -> str:
    (path,) = ADRS.glob(f"{number}-*.md")
    return path.read_text(encoding="utf-8")


def section(text: str, number: str) -> str:
    return re.split(r"(?m)^#{2,3} ", text.split(f"\n### {number}. ", 1)[1], maxsplit=1)[0]


def test_its_state_is_the_index_s_and_it_says_why_no_hand_tries_it() -> None:
    said = " ".join(status_of(adr_text()).split())
    title = adr_text().splitlines()[0].removeprefix("# 0098. ")
    (state,) = re.findall(r"^\*\*(\w+)\*\*", said)

    assert f"| [0098]({ADR_PATH.name}) | {title} | {state} |" in text_of_the_index()
    assert "**Nessuna prova a mano** (decisione 172)" in said


def text_of_the_index() -> str:
    return (ADRS / "README.md").read_text(encoding="utf-8")


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(adr_text())

    assert listed == set(REVISED)
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_the_list_and_the_marks_name_the_same_sections_and_they_are_there() -> None:
    listed = adr_text().split("**Righe riviste**", 1)[1].split("\n\n", 2)[1]
    for number, sections in REVISED.items():
        text = text_of(number)
        (mark,) = [one for one in status_of(text).splitlines() if REVISED_MARK in one]
        (row,) = [one for one in listed.splitlines() if one.startswith(f"- **ADR {number}**")]
        for one in sections:
            assert f"§{one}" in mark and f"§{one}" in row, (number, one)
            assert section(text, one)


def test_each_dated_line_stands_in_the_section_it_revises() -> None:
    """ADR 0072 §10 says it in the item that stopped being true, and not in a paragraph."""
    assert DATED in section(text_of("0052"), "9")
    assert DATED in section(text_of("0072"), "1") and DATED in section(text_of("0072"), "8")
    assert "***Dal 2027-01-01*** (ADR 0098 §4)" in section(text_of("0072"), "10")
    assert DATED not in section(text_of("0052"), "10"), "the control: a section it leaves alone"


def test_the_old_sentences_are_still_there() -> None:
    """An accepted ADR is not rewritten: what it said is read beside what it says now."""
    assert "per contare, leggere e chiudere" in section(text_of("0052"), "9")
    assert "una chiusura che passa il suo limite non uccide" in section(text_of("0072"), "8")


def test_its_words_are_the_port_s_and_its_constant_is_the_verifier_s() -> None:
    decided = section(adr_text(), "1")
    for member, word in WORDS.items():
        assert f"**`{word}`**, in `{member}`" in decided
        assert word in inspect.signature(getattr(Browser, member)).parameters
    assert "`LOOK_GRACE_SECONDS`, copre contare e leggere, e non più chiudere" in decided
    assert LOOK_GRACE_SECONDS == 5.0, "ADR 0052 §9 says five seconds, and this ADR does not widen"


def test_every_test_it_names_is_there_and_so_is_every_file_of_the_milestone() -> None:
    for text in (adr_text(), MILESTONE.read_text(encoding="utf-8")):
        named = set(re.findall(r"`(tests/[\w/]+\.py)`", text))
        assert named, "it names no test at all"
        assert [one for one in sorted(named) if not (ROOT / one).is_file()] == []


def test_what_it_leaves_open_has_its_owner() -> None:
    """The bell's question, the second signal and the file the disk does not let go have a milestone
    each (answers 184, 192 and 221), and its document is there; what nobody repairs is said so
    (answer 191)."""
    declared = adr_text().split("## Ciò che questo ADR dichiara e non risolve", 1)[1]
    declared = declared.split("\n## ", 1)[0]

    for owner in ("M14.7c", "M13.9g", "M13.13f"):
        assert f"[{owner}](../milestones/{owner}.md)" in declared, owner
        assert (ROOT / "docs" / "milestones" / f"{owner}.md").is_file(), owner
    (nobody,) = [one for one in declared.splitlines() if "uccisione di `settle`" in one]
    assert "**Non lo ripara nessuno**" in nobody


def test_every_place_that_takes_a_download_away_in_silence_is_named() -> None:
    """Answer 196: the places that swallow what the disk says when a download is taken away, and
    the list is the code's — one more, or one that stops, and this says which."""
    (said,) = [one for one in adr_text().split("\n- ") if "il disco non lascia togliere" in one]
    named = set(re.findall(r"`([\w.]+)`", said))

    silent: set[str] = set()
    for module in (adapter, browser_files):
        tree = ast.parse(inspect.getsource(module))
        for owner in [tree, *(one for one in tree.body if isinstance(one, ast.ClassDef))]:
            for one in owner.body:
                if isinstance(one, ast.FunctionDef | ast.AsyncFunctionDef) and _takes_away(one):
                    silent.add(f"{owner.name}.{one.name}" if owner is not tree else one.name)
    assert named == silent


def _takes_away(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Whether ``function`` unlinks a file inside a block that swallows an ``OSError``."""
    for block in ast.walk(function):
        swallows = (
            isinstance(block, ast.With)
            and any("suppress(OSError)" in ast.unparse(item) for item in block.items)
        ) or (
            isinstance(block, ast.Try)
            and any(
                "OSError" in ast.unparse(one.type or ast.Constant("")) for one in block.handlers
            )
            and not any(isinstance(two, ast.Raise) for two in ast.walk(block))
        )
        if swallows and any(
            isinstance(call, ast.Call) and ast.unparse(call.func).endswith("unlink")
            for one in block.body
            for call in ast.walk(one)
        ):
            return True
    return False
