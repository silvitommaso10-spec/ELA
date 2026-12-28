"""How a memory is written, and read again (M15.4 §1; ADR 0087 §2)."""

from __future__ import annotations

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ela.memory import Lasts, Memory, Source, Sure
from ela.memory.written import MOST_WORDS, PHRASE_MOST, Entry, Strange, block, read

GUSTI = """# Gusti e ciò che non sopporta · g4f1 · 41

- Non sopporta il coriandolo.
  detto da te il 2026-12-26: «non mettermi mai il coriandolo» · finché non cambia · lo so
  trovalo con: cena, cucina, ristorante, erba · r7k2m9qa

- Il volo per Lisbona parte alle 9:40.
  letto il 2026-12-26 su mail.example.com · fino al 2027-03-04 · da una fonte poco affidabile
  trovalo con: aereo, viaggio, partenza · b3x8q1zd
"""
CORIANDER = Memory(
    id="r7k2m9qa",
    phrase="Non sopporta il coriandolo.",
    source=Source.SAID,
    day=date(2026, 12, 26),
    quote="non mettermi mai il coriandolo",
    lasts=Lasts.UNTIL_IT_CHANGES,
    sure=Sure.KNOWN,
    words=("cena", "cucina", "ristorante", "erba"),
)
FLIGHT = Memory(
    id="b3x8q1zd",
    phrase="Il volo per Lisbona parte alle 9:40.",
    source=Source.READ,
    day=date(2026, 12, 26),
    where="mail.example.com",
    lasts=date(2027, 3, 4),
    sure=Sure.UNRELIABLE,
    words=("aereo", "viaggio", "partenza"),
)


def test_the_example_of_the_spec_is_read_and_written_the_same() -> None:
    leaf = read(GUSTI)
    assert leaf.head is not None
    assert (leaf.head.name, leaf.head.id, leaf.head.version) == (
        "Gusti e ciò che non sopporta",
        "g4f1",
        41,
    )
    entries = [one for one in leaf.parts if isinstance(one, Entry)]
    assert [one.memory for one in entries] == [CORIANDER, FLIGHT]
    assert [one.line for one in entries] == [3, 7]
    assert [block(one.memory) for one in entries if one.memory] == [one.raw for one in entries]
    assert leaf.text == GUSTI


@given(st.text())
def test_whatever_is_in_a_file_is_kept_byte_for_byte(text: str) -> None:
    assert read(text).text == text


_words = st.text(
    st.characters(categories=("L", "N", "P"), exclude_characters="\u115f\u1160\u3164\uffa0"),
    min_size=1,
    max_size=20,
)
"""Letters, digits and signs, but for the four letters nobody sees."""


@given(
    phrase=st.lists(_words, min_size=1, max_size=10).map(" ".join),
    quote=st.none() | st.lists(_words, min_size=1, max_size=10).map(" ".join),
    delicate=st.booleans(),
    lasts=st.sampled_from(Lasts) | st.dates(),
    sure=st.sampled_from(Sure),
    day=st.dates(),
)
def test_what_ela_writes_is_what_ela_reads(  # type: ignore[no-untyped-def]
    phrase, quote, delicate, lasts, sure, day
) -> None:
    memory = Memory(
        id="r7k2m9qa",
        phrase=phrase,
        source=Source.SAID,
        day=day,
        quote=quote,
        lasts=lasts,
        sure=sure,
        delicate=delicate,
    )
    (entry,) = (one for one in read(block(memory)).parts if not isinstance(one, Strange))
    assert isinstance(entry, Entry)
    assert entry.memory == memory


def test_a_quote_that_looks_like_the_rest_of_the_line_is_a_quote() -> None:
    odd = "per sempre» · per sempre · lo so"
    written = block(
        Memory(
            id="r7k2m9qa",
            phrase="Una frase.",
            source=Source.SAID,
            day=date(2026, 1, 1),
            quote=odd,
            lasts=Lasts.FOREVER,
            sure=Sure.THINK,
        )
    )
    (entry,) = read(written).parts
    assert isinstance(entry, Entry)
    assert entry.memory is not None
    assert (entry.memory.quote, entry.memory.sure) == (odd, Sure.THINK)


@pytest.mark.parametrize("ending", ["\r\n", "\n"])
def test_the_lines_of_another_system_are_read(ending: str) -> None:
    leaf = read(GUSTI.replace("\n", ending))
    assert [one.memory for one in leaf.parts if isinstance(one, Entry)] == [CORIANDER, FLIGHT]
    assert leaf.head is not None


@pytest.mark.parametrize(
    ("head", "seen"),
    [
        ("# Gusti · g4f1 · 41", True),
        ("\ufeff# Gusti · g4f1 · 41", True),
        ("# Dischi · da comprare · g4f1 · 7", True),
        ("# Gusti", False),
        ("# Gusti · g4f1 · quarantuno", False),
        ("# Gusti · G4F1 · 41", False),
        ("#  · g4f1 · 41", False),
        ("Gusti · g4f1 · 41", False),
    ],
)
def test_the_first_line(head: str, seen: bool) -> None:
    assert (read(f"{head}\n").head is not None) is seen


def test_the_measures_are_the_ones_of_the_spec() -> None:
    assert (PHRASE_MOST, MOST_WORDS) == (240, 8)
    exact = "a" * PHRASE_MOST
    assert isinstance(read(f"- {exact}\n").parts[0], Entry)
    assert isinstance(read(f"- {exact}a\n").parts[0], Strange)
