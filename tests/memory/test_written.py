"""How a memory is written, and read again (M15.4 §1; ADR 0087 §2)."""

from __future__ import annotations

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ela.memory import Lasts, Memory, Source, Sure
from ela.memory.written import MOST_WORDS, PHRASE_MOST, Entry, Strange, block, is_a_phrase, read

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
    phrase=st.lists(_words, min_size=1, max_size=10).map(" ".join).filter(is_a_phrase),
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


# What is not a phrase, and why --------------------------------------------------------------------


@pytest.mark.parametrize("line", ["-", "- ", "  -", "\t-", "- -", "- - -", "---", "- --"])
def test_a_dash_by_itself_is_not_a_phrase(line: str) -> None:
    """The point of a list that is still to be written, indented as an editor leaves it, or a line
    drawn across the page."""
    assert [type(one) for one in read(f"{line}\n").parts] == [Strange]
    if line != "---":
        above, alone = read(f"- Una frase.\n{line}\n").parts
        assert isinstance(above, Entry) and above.phrase == "Una frase."
        assert isinstance(alone, Strange) and alone.line == 2
    assert not is_a_phrase(line.strip())


@pytest.mark.parametrize(
    ("text", "why", "line"),
    [
        ("\nUna riga.\nE un'altra.\n", "sono più righe attaccate", 2),
        ("\n> Una citazione.\n", "non è scritto come un ricordo", 2),
        ("\nUn titolo\n- Una frase.\n", "non è scritto come un ricordo", 2),
        ("\n- Una frase.\ndetto da te il 2026-12-20 · per sempre · lo so\n", "le righe sotto", 2),
        ("\n\n```\ncodice\n```\n", "è un riquadro di codice", 3),
        ("\n```\ncodice mai chiuso\n", "è un riquadro di codice", 2),
    ],
)
def test_what_is_not_understood_is_said_with_its_line(text: str, why: str, line: int) -> None:
    (strange,) = (one for one in read(text).parts if isinstance(one, Strange))
    assert why in strange.why
    assert strange.line == line


SAID = "  detto da te il 2026-12-29 · finché non cambia · lo so · delicato\n"
FOUND = "  8p02demw\n"


@pytest.mark.parametrize(
    ("broken", "phrase"),
    [
        ("- Odia il finocchio\n.\n", "Odia il finocchio."),  # TextEdit, 2026-12-29
        ("- Odia il\n  finocchio\n  crudo.\n", "Odia il finocchio crudo."),
        ("- Odia il\nfinocchio.\n", "Odia il finocchio."),
        ("- Odia il  \n\t finocchio. \n", "Odia il finocchio."),
        ("-\n  Odia il finocchio.\n", "Odia il finocchio."),
        *((f"- Odia\n{sign} e poi\n", f"Odia{sign} e poi") for sign in ".,;:!?)»…"),
        ("- Odia\n(il finocchio)\n", "Odia (il finocchio)"),
        ("- Il treno è\n  av9500xy1 o quello dopo.\n", "Il treno è av9500xy1 o quello dopo."),
    ],
)
@pytest.mark.parametrize("found", [FOUND, "  trovalo con: cena, erba · 8p02demw\n"])
@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_a_line_broken_inside_a_phrase_is_the_phrase(
    broken: str, phrase: str, found: str, ending: str
) -> None:
    """The block still ends with the two lines ELA wrote: what is between is the phrase that goes
    on."""
    text = f"- Una.\n\n{broken}{SAID}{found}\n- Un'altra.\n".replace("\n", ending)
    first, _, entry, _, last = read(text).parts
    assert isinstance(first, Entry) and isinstance(last, Entry)
    assert isinstance(entry, Entry), entry
    assert (entry.phrase, entry.id, entry.line) == (phrase, "8p02demw", 3)
    assert entry.told is not None and entry.told.delicate
    assert entry.words == (("cena", "erba") if "trovalo" in found else ())
    assert read(text).text == text


@pytest.mark.parametrize(
    "block_",
    [
        f"- Odia il\nfinocchio.\n{SAID}",
        f"- Odia il\nfinocchio.\n{SAID}  trovalo con: cena\n",
        f"- Odia il\nfinocchio.\n{FOUND}",
        f"- Odia il\nfinocchio.\n{SAID}{FOUND}  una nota\n",
        f"- {'a' * PHRASE_MOST}\nfinocchio.\n{SAID}  una nota\n",
        f"- Odia il\nfinocchio.\n{SAID.strip()}\n{FOUND}",
        f"- Odia il\nfinocchio.\n{SAID}{FOUND.strip()}\n",
        f"- Odia il\nfinocchio.\n{SAID.replace('12-29', '13-45')}{FOUND}",
        f"- Odia il\nfinocchio.\n{SAID.replace('lo so', 'forse')}{FOUND}",
        *(
            f"- Odia\n  {one}\n{SAID}{FOUND}"
            for one in (
                *("- il finocchio", "* il finocchio", "+ il finocchio", "1. il finocchio"),
                *("2) il finocchio", "> il finocchio", "# Finocchi", "| a | b |", "<br>"),
                *("k7m2q9xa", "trovalo con: cena", "detto da te il 2026-12-20", SAID.strip()),
                "letto il 2026-12-20 su example.com",
                *("• il finocchio", "\u2013 il finocchio", "\u2014 il finocchio", "· il finocchio"),
                *("a) il finocchio", "B. il finocchio", "[ ] il finocchio", "[x] il finocchio"),
                "Cose che non sopporta:",
            )
        ),
    ],
)
def test_a_line_in_the_middle_that_may_be_something_else_is_not_guessed(block_: str) -> None:
    """A point, a title, a line of ELA's own; or a block that does not end as ELA ends it."""
    (strange,) = read(block_).parts
    assert isinstance(strange, Strange)
    assert strange.raw == block_
    assert strange.why.startswith("le righe sotto la frase non sono quelle che ELA conosce")


def test_a_point_put_in_the_middle_of_a_phrase_is_a_point() -> None:
    above, below = read(f"- Odia il\n- finocchio.\n{SAID}{FOUND}").parts
    assert isinstance(above, Entry) and isinstance(below, Entry)
    assert (above.phrase, above.id) == ("Odia il", None)
    assert (below.phrase, below.id) == ("finocchio.", "8p02demw")


def test_a_broken_phrase_is_judged_whole() -> None:
    half = "a" * (PHRASE_MOST // 2)
    (whole,) = read(f"- {half}\n{half[1:]}\n{SAID}{FOUND}").parts
    assert isinstance(whole, Entry) and len(whole.phrase) == PHRASE_MOST
    for more, why in ((half, "è più lunga di 240"), ("a\u200b", "non si vede")):
        (part,) = read(f"- {half}\n{more}\n{SAID}{FOUND}").parts
        assert isinstance(part, Strange) and why in part.why


@pytest.mark.parametrize("after", ["Una frase.\n", "- Una frase.\n"])
def test_a_block_of_code_ends_where_it_is_closed(after: str) -> None:
    """What comes right after is not a part of it, and what is inside is not read."""
    code, phrase = read(f"```\n- Non è una frase.\n```\n{after}").parts
    assert isinstance(code, Strange) and code.raw == "```\n- Non è una frase.\n```\n"
    assert isinstance(phrase, Entry) and phrase.phrase == "Una frase."


@pytest.mark.parametrize("before", [" ", "\t", "      "])
def test_the_lines_under_a_phrase_are_the_ones_with_a_space_before(before: str) -> None:
    under = ("detto da te il 2026-12-20 · per sempre · lo so", "r7k2m9qa")
    (entry,) = read("- Una frase.\n" + "".join(f"{before}{one}\n" for one in under)).parts
    assert isinstance(entry, Entry)
    assert entry.memory is not None and entry.memory.id == "r7k2m9qa"


def test_eight_words_to_find_it_and_not_nine() -> None:
    words = [f"parola{one}" for one in range(MOST_WORDS)]
    (entry,) = read(f"- Una frase.\n  trovalo con: {', '.join(words)}\n").parts
    assert isinstance(entry, Entry) and entry.words == tuple(words)
    (strange,) = read(f"- Una frase.\n  trovalo con: {', '.join((*words, 'una'))}\n").parts
    assert isinstance(strange, Strange)


UNSEEN = (
    *("\u034f", "\u115f", "\u1160", "\u17b4", "\u17b5", "\u2800", "\u3164", "\uffa0"),
    *("\u180b", "\u180f", "\ufe00", "\ufe0f", "\U000e0100", "\U000e01ef", "\u200b", "\u202e"),
)


@pytest.mark.parametrize("sign", UNSEEN, ids=[f"U+{ord(one):04X}" for one in UNSEEN])
def test_a_sign_nobody_sees_is_said(sign: str) -> None:
    """A text can be hidden in them whole: also in the lines under a phrase."""
    for text in (f"- Una{sign} frase.\n", f"- Una frase.\n  trovalo con: ce{sign}na\n"):
        (strange,) = read(text).parts
        assert isinstance(strange, Strange)
        assert "non si vede" in strange.why


@pytest.mark.parametrize("sign", ["\u0350", "\u1161", "\u17b6", "\u1810", "\ufe10", "\uffa1"])
def test_the_signs_beside_them_are_seen(sign: str) -> None:
    assert is_a_phrase(f"Una{sign} frase.")
