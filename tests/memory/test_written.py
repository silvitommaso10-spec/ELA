"""How a memory is written, and read again (M15.4 §1; ADR 0087 §2)."""

from __future__ import annotations

from datetime import date

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from ela.memory import Lasts, Memory, Source, Sure, Use
from ela.memory.written import (
    MOST_WORDS,
    PHRASE_MOST,
    Entry,
    Strange,
    block,
    is_a_phrase,
    points,
    read,
    use_line,
)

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
    use=Use(("cena", "cucina", "ristorante", "erba")),
)
FLIGHT = Memory(
    id="b3x8q1zd",
    phrase="Il volo per Lisbona parte alle 9:40.",
    source=Source.READ,
    day=date(2026, 12, 26),
    where="mail.example.com",
    lasts=date(2027, 3, 4),
    sure=Sure.UNRELIABLE,
    use=Use(("aereo", "viaggio", "partenza")),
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
_word = _words.filter(lambda one: not {*one} & {",", "·"})
"""One that can stand in the third line, where a comma and a point in the middle divide."""


# ``too_slow`` adds up the seconds it takes to make the first examples, and over one it fails: they
# are of the machine and not of ELA, 0.06 on a free one, and it has failed once on a full one.
@settings(suppress_health_check=[HealthCheck.too_slow])
@given(
    phrase=st.lists(_words, min_size=1, max_size=10).map(" ".join).filter(is_a_phrase),
    quote=st.none() | st.lists(_words, min_size=1, max_size=10).map(" ".join),
    delicate=st.booleans(),
    lasts=st.sampled_from(Lasts) | st.dates(),
    sure=st.sampled_from(Sure),
    day=st.dates(),
    use=st.builds(
        Use,
        words=st.lists(_word, max_size=MOST_WORDS).map(tuple),
        fills=st.none() | st.lists(_word, min_size=1, max_size=3).map(" ".join),
        always=st.booleans(),
    ),
)
def test_what_ela_writes_is_what_ela_reads(  # type: ignore[no-untyped-def]
    phrase, quote, delicate, lasts, sure, day, use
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
        use=use,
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
    "block_",
    [
        f"- Odia il finocchio\n.\n{SAID}{FOUND}",  # TextEdit, 2026-12-29
        f"- Odia il finocchio.\n  E anche il sedano.\n{SAID}{FOUND}",
        f"- Odia il\nfinocchio.\n{SAID}  trovalo con: cena · 8p02demw\n",
        f"- Odia il\nfinocchio.\n{SAID}",
        f"- Odia il\nfinocchio.\n{FOUND}",
        f"- Odia il finocchio.\n{SAID}{FOUND}  una nota\n",
    ],
)
@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_a_line_more_than_ela_s_is_not_guessed(block_: str, ending: str) -> None:
    """Who reads a page alone cannot tell the rest of a phrase from a note: the block is kept to the
    byte, and shown with what to do."""
    block_ = block_.replace("\n", ending)
    (strange,) = read(block_).parts
    assert isinstance(strange, Strange)
    assert strange.raw == block_
    assert strange.why.startswith("le righe sotto la frase non sono quelle che ELA conosce")


def test_a_point_put_in_the_middle_of_a_phrase_is_a_point() -> None:
    above, below = read(f"- Odia il\n- finocchio.\n{SAID}{FOUND}").parts
    assert isinstance(above, Entry) and isinstance(below, Entry)
    assert (above.phrase, above.id) == ("Odia il", None)
    assert (below.phrase, below.id) == ("finocchio.", "8p02demw")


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
    assert isinstance(entry, Entry) and entry.use == Use(tuple(words))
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


# The third line, and what it has besides the words (ADR 0088 §8) ----------------------------------

WORDS = ("cena", "erba")


@pytest.mark.parametrize(
    ("line", "use"),
    [
        ("r7k2m9qa", None),
        ("trovalo con: cena, erba", Use(WORDS)),
        ("trovalo con: cena, erba · riempie «cibo»", Use(WORDS, "cibo")),
        ("trovalo con: cena, erba · sempre davanti", Use(WORDS, None, True)),
        ("trovalo con: cena, erba · riempie «cibo» · sempre davanti", Use(WORDS, "cibo", True)),
        ("riempie «cibo»", Use((), "cibo")),
        ("riempie «come si chiama» · sempre davanti", Use((), "come si chiama", True)),
        ("sempre davanti", Use((), None, True)),
    ],
)
def test_the_third_line_has_what_it_is_for_and_any_of_it_may_be_missing(
    line: str, use: Use | None
) -> None:
    """Written by the person too, without the id; and read, it is written the same."""
    above = f"- Una frase.\n{SAID}"
    for third, identifier in ((f"{line} · r7k2m9qa", "r7k2m9qa"), (line, None)):
        if use is None:
            third, identifier = line, line
        (entry,) = read(f"{above}  {third}\n").parts
        assert isinstance(entry, Entry), third
        assert (entry.use or Use(), entry.id) == (use or Use(), identifier)
        if identifier:
            assert entry.memory is not None
            assert block(entry.memory) == f"{above}  {third}\n"


@pytest.mark.parametrize(
    "line",
    [
        "sempre davanti · riempie «cibo»",  # the order is one
        "riempie «cibo» · trovalo con: cena",
        "riempie cibo",
        "riempie «»",
        "trovalo con: cena · riempie",  # a line an editor is still writing
        "trovalo con: cena · sempre",
        "trovalo con: cena ·",
        "sempre davantir7k2m9qa",
        "davanti",
    ],
)
def test_a_third_line_that_is_another_one_is_kept_and_shown(line: str) -> None:
    (strange,) = read(f"- Una frase.\n{SAID}  {line}\n").parts
    assert isinstance(strange, Strange)
    assert strange.raw.endswith(f"  {line}\n")


def test_with_words_alone_the_third_line_is_the_one_of_before() -> None:
    """Its print is in the state of the first block: another line would be a correction nobody
    made, of every memory at once."""
    assert use_line(Use(WORDS)) == "trovalo con: cena, erba"
    assert use_line(Use()) == "trovalo con: "


# A dash without its space (ADR 0088 §8) -----------------------------------------------------------


def _pointed(text: str) -> list[Entry | Strange]:
    """What a page has where no phrase was known to be broken."""
    parts = read(text).parts
    return [
        one
        for part in parts
        for one in (points(part) if isinstance(part, Strange) else (part,))
        if isinstance(one, Entry | Strange)
    ]


@pytest.mark.parametrize(
    "phrase", ["Gli piace il tè.", "è allergico alle noci", "Øystein è suo zio"]
)
def test_a_dash_right_before_a_letter_is_a_point(phrase: str) -> None:
    assert _pointed(f"-{phrase}\n") == [Entry(f"-{phrase}\n", 1, phrase)]


@pytest.mark.parametrize(
    "line",
    ["-5 gradi", "-", "--", "-> di là", "-- un inciso", "-_nota_", "-«Una frase.»", "  -Una."],
)
def test_a_dash_before_anything_else_is_what_it_was(line: str) -> None:
    (strange,) = _pointed(f"{line}\n")
    assert isinstance(strange, Strange) and strange.raw == f"{line}\n"
    assert [strange] == list(read(f"{line}\n").parts)


def test_a_list_written_in_a_hurry_is_a_list() -> None:
    listed = _pointed("-Gli piace il tè.\n- Odia il caffè.\n-Ha un gatto.\n")
    assert [(type(one), one.line) for one in listed] == [(Entry, 1), (Entry, 2), (Entry, 3)]
    assert [one.phrase for one in listed if isinstance(one, Entry)] == [
        "Gli piace il tè.",
        "Odia il caffè.",
        "Ha un gatto.",
    ]


def test_what_is_before_such_a_point_is_shown_as_before_any() -> None:
    above, point = _pointed("Un titolo\n-Una frase.\n")
    assert isinstance(above, Strange) and (above.raw, above.line) == ("Un titolo\n", 1)
    assert isinstance(point, Entry) and (point.phrase, point.line) == ("Una frase.", 2)


@pytest.mark.parametrize(
    "under",
    [f"{SAID}{FOUND}", SAID, f"{SAID}  trovalo con: cena\n", f"  boh\n{SAID}{FOUND}"],
)
def test_the_lines_of_ela_do_not_pass_to_a_dash_without_its_space(under: str) -> None:
    """A phrase an editor broke before a dash, and that ELA has not the print of: whose the lines
    are nobody can say, and the block is shown as it is."""
    block_ = f"- Odia il finocchio\n-senza sale.\n{under}"
    (strange,) = _pointed(block_)
    assert isinstance(strange, Strange) and strange.raw == block_


def test_a_block_with_its_own_lines_is_a_point_with_them() -> None:
    """Above, one with its lines; or nothing at all above: there is no doubt whose they are."""
    both = _pointed(f"- Odia il finocchio.\n{SAID}{FOUND}-Ama il mare.\n{SAID}  b3x8q1zd\n")
    assert [one.id for one in both if isinstance(one, Entry)] == ["8p02demw", "b3x8q1zd"]
    (alone,) = _pointed(f"-Ama il mare.\n{SAID}  b3x8q1zd\n")
    assert isinstance(alone, Entry) and alone.id == "b3x8q1zd"


def test_a_dash_in_a_block_of_code_is_code() -> None:
    (code,) = _pointed("```\n-Non è una frase.\n```\n")
    assert isinstance(code, Strange) and "codice" in code.why
