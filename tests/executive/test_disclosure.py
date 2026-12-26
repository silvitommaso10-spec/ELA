"""Where what a session reads goes (M14.7, ADR 0084 §7; decision 90): written once, both cases of
the switch, and never the one of now."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Final

import pytest

from ela.composition.settings import ProjectSettings
from ela.domain import NoticeCard
from ela.executive.disclosure import LINKS, SWITCH, SwitchSeen, where_it_goes

SRC: Final = Path(__file__).resolve().parents[2] / "src" / "ela"
ON = SwitchSeen(True, date(2026, 1, 31))


def said(seen: SwitchSeen | None = ON) -> str:
    return "\n".join(line for one in where_it_goes(seen) for line in (one.title, *one.lines))


def test_both_cases_are_said_and_the_one_where_it_is_on_comes_first() -> None:
    words = said()
    parts = [words.index(one) for one in ("switch of your account is on", "If it is off")]
    assert parts == sorted(parts)
    on, off = words[parts[0] : parts[1]], words[parts[1] :]
    assert "train" in on and "five years" in on and "de-identified" in on
    off = off[: off.index("On or off")]
    assert "not used to train new models" in off and "30 days" in off
    # The one exception holds with the switch off too, and is said there: never «nobody».
    assert "flagged" in off and "keep Claude safe" in off and "obody" not in words
    for always in ("two years", "seven", "keep Claude safe", "does not take back"):
        assert always in words[words.index("On or off") :], always


def test_what_goes_out_by_itself_is_said() -> None:
    words = said()
    for one in ("your words", "your answers", "files", "commands", "e-mail address", "folder"):
        assert one in words, one
    assert "checks a stage is sent all that changed in it" in words  # opened by nobody


def test_everything_on_the_card_of_the_bell_is_said() -> None:
    """The closed list: a field of tomorrow goes to Anthropic too, and is asked for here."""
    on_the_card = {
        "what happened": {"what", "since", "stops"},
        "how far the work is": {"stage", "stages", "closed"},
        "how many other projects go on": {"others"},
        "the day and the hour": {"now", "offset"},
        "the windows of your plan": {"windows"},
        "when you last did something with ELA": {"seen_at", "here"},
        "when ELA rang before, and what you said of it": {"put_off", "before"},
    }
    words = " ".join(said().split())
    assert all(one in words for one in on_the_card)
    assert set().union(*on_the_card.values()) == set(NoticeCard.model_fields)


@pytest.mark.parametrize("seen", [ON, SwitchSeen(False, ON.day), None])
def test_ela_never_says_which_one_it_is_now(seen: SwitchSeen | None) -> None:
    """What it can say is what the user saw, with its day; and that it cannot see it."""
    words = said(seen)
    assert "ELA cannot see it" in words
    assert not re.search(r"\b(it|switch|training) is (now|currently)\b|\bis on\b(?!\n)", words)
    if seen is not None:
        when = "The last time you looked, on 31 January 2026, it was "
        assert f"{when}{'on' if seen.on else 'off'};" in words
    else:
        assert "The last time you looked" not in words


def test_the_switch_and_the_three_pages_are_linked() -> None:
    """At the addresses where they were opened (decision 110)."""
    urls = [url for _, url in LINKS]
    assert urls[0] == SWITCH == "https://claude.ai/settings/data-privacy-controls"
    assert "https://code.claude.com/docs/en/data-usage" in urls
    page = "https://privacy.claude.com/en/articles/"
    assert urls[2:] == [f"{page}10023548", f"{page}10023580"]


def test_these_words_are_written_in_one_place_only() -> None:
    """A surface that wrote them again could say something else the day they change."""
    for words in ("data-privacy-controls", "10023548", "de-identified", "up to five years"):
        where = [one.name for one in SRC.rglob("*.py") if words in one.read_text("utf-8")]
        assert where == ["disclosure.py"], words


@pytest.mark.parametrize("written", ["on 2026-01-31", " off  2026-01-31 "])
def test_what_the_user_saw_is_one_word_and_a_day(
    written: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ELA_CLAUDE_TRAINING_SEEN", written)
    kept = ProjectSettings().claude_training_seen
    assert kept is not None
    assert SwitchSeen.read(kept) == SwitchSeen(written.strip().startswith("on"), ON.day)


@pytest.mark.parametrize("written", ["on", "yes 2026-01-31", "on 31/01/2026", "on 2026-13-01", "x"])
def test_anything_else_stops_ela_with_the_form_to_write(
    written: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ELA_CLAUDE_TRAINING_SEEN", written)
    with pytest.raises(ValueError, match="on 2026-01-31"):
        ProjectSettings()
