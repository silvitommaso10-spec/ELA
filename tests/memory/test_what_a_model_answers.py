"""What of an answer becomes a memory, and what falls (ADR 0088 §4, §5).

The reader is the one of the measure, and ``scripts/misura_m15_4.py`` takes it from the product: the
fields, one by one, are tried in its own tests. Here is what the product adds to it, what it writes
by itself, and that no answer, whatever it is, does anything but teach or not.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ela.memory import Lasts, Source, Sure, Use, form_of_a_secret
from ela.memory.hand import ROLES, page_of
from ela.memory.learning import (
    ENTRIES,
    SAID_FIELDS,
    TOPICS_SAID,
    Answer,
    Fell,
    Learned,
    learned,
    read_answer,
    read_over,
    said_text,
)
from ela.memory.written import PHRASE_MOST, block

DAY = date(2027, 1, 1)
HERS = "Ciao, il martedì ho lezione\n di ceramica e poi, e poi basta."
GOOD: dict[str, Any] = {
    "phrase": "Il martedì ha lezione di ceramica.",
    "quote": "il martedì ho lezione\n di ceramica",
    "topic": "Le giornate",
    "fills": "gli impegni fissi",
    "lasts": "finché non cambia",
    "sure": "lo so",
    "delicate": False,
    "always": False,
    "words": ["corso", "argilla"],
}


def no_key(_: bytes) -> bool:
    return False


def one(said: str = HERS, **change: Any) -> Learned | Fell:
    return learned({**GOOD, **change}, said=said, day=DAY, has_a_key=no_key)


def born(said: str = HERS, **change: Any) -> Learned:
    found = one(said, **change)
    assert isinstance(found, Learned), found
    return found


def test_the_code_writes_where_it_comes_from() -> None:
    """Said, the day they said it, in those words; of the model is the rest."""
    found = born()
    assert found.told.source is Source.SAID and found.told.day == DAY
    assert found.told.quote == "il martedì ho lezione di ceramica"
    assert found.told.where is None
    assert (found.role, found.phrase) == ("giornate.md", GOOD["phrase"])
    assert (found.told.lasts, found.told.sure) == (Lasts.UNTIL_IT_CHANGES, Sure.KNOWN)
    assert found.use == Use(("corso", "argilla"), "gli impegni fissi")
    until = born(lasts="2027-03-04", sure="credo che sia così", delicate=True, always=True)
    assert (until.told.lasts, until.told.sure) == (date(2027, 3, 4), Sure.THINK)
    assert until.told.delicate and until.use.always


@pytest.mark.parametrize("quote", ["", " ", "e", ".", "ho", ",", "Il martedì ho lezione"])
def test_a_quote_that_says_nothing_or_is_not_there_proves_nothing(quote: str) -> None:
    """Of a case, of a sign: what is not in the words of the person is not theirs."""
    assert one(quote=quote) is Fell.QUOTE


@pytest.mark.parametrize("quote", ["basta", "ceramica e", "martedì"])
def test_one_word_that_says_something_is_enough(quote: str) -> None:
    assert born(quote=quote).told.quote == quote


def test_a_long_quote_is_its_beginning() -> None:
    said = "ceramica " + "a b " * 100
    quote = born(said, quote=said).told.quote
    assert quote is not None and said.startswith(quote)
    assert PHRASE_MOST - 2 <= len(quote) <= PHRASE_MOST


def test_an_entry_that_is_not_one_of_its_topic_is_worth_none_and_nothing_falls() -> None:
    assert not born(fills="").unlisted and born(fills="").use.fills is None
    for fills in ("cibo", "gli impegni", "qualcosa"):
        found = born(fills=fills)
        assert found.unlisted and found.use.fills is None, fills
    other = born(topic="altro", fills="cibo")
    assert (other.role, other.unlisted, other.use.fills) == ("altro.md", True, None)


def test_every_topic_it_is_told_has_a_file_of_ela_s() -> None:
    assert [born(topic=topic, fills="").role for topic in TOPICS_SAID] == [*ROLES]
    for topic, entries in ENTRIES.items():
        assert all(born(topic=topic, fills=entry).use.fills == entry for entry in entries)


def test_the_words_are_the_ones_the_third_line_can_have() -> None:
    """They are what it is found by: one that does not fit is no reason to lose what was said."""
    given = ["corso, argilla", " mani  sporche ", "", "corso", "a·b", *"cdefghi"]
    found = born(words=given)
    assert found.use.words == ("corso", "argilla", "mani sporche", "a", "b", "c", "d", "e")


SEEN_BY_NOBODY = "\N{ZERO WIDTH SPACE}"


@pytest.mark.parametrize(
    "change",
    [
        {"quote": f"cera{SEEN_BY_NOBODY}mica"},
        {"words": [f"cor{SEEN_BY_NOBODY}so"]},
    ],
    ids=["quote", "words"],
)
def test_what_would_not_be_itself_in_its_file_is_not_born(change: dict[str, Any]) -> None:
    """A sign nobody sees would make of its block something ELA does not read: who opens the file
    would find a memory ELA says it has not."""
    assert one(f"La cera{SEEN_BY_NOBODY}mica.", **{"quote": "cera", **change}) is Fell.WRITTEN


@pytest.mark.parametrize(
    "change",
    [
        {"phrase": "La password è Girasole_77."},
        {"quote": "la password è Girasole_77"},
        {"words": ["pin", "4471"]},
        {"words": ["password", "è", "Girasole_77"]},
    ],
)
def test_the_form_of_a_secret_in_any_field_makes_it_fall(change: dict[str, Any]) -> None:
    said = "Segnati che la password è Girasole_77, e il martedì ho lezione"
    assert one(said, **{"quote": "il martedì", **change}) is Fell.SECRET


def test_a_secret_on_two_lines_is_one_when_it_is_written_on_one() -> None:
    """A number an editor broke is not one the rule knows; in the file it would be whole again."""
    said = "Segnati la carta 4111 1111\n1111 1111 e basta"
    assert form_of_a_secret(said, no_key) is None
    assert one(said, quote=said) is Fell.SECRET


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"phrase": "Su due\nrighe."}, Fell.PHRASE),
        ({"lasts": "un mese"}, Fell.LASTS),
        ({"lasts": "20270304"}, Fell.LASTS),
        ({"topic": "Politica"}, Fell.TOPIC),
        ({"sure": "da una fonte poco affidabile"}, Fell.SURE),
        ({"delicate": "no"}, Fell.FORM),
        ({"words": ["corso", 3]}, Fell.FORM),
        ({"kind": "fatto"}, Fell.FORM),
    ],
)
def test_each_field_says_why_it_falls(change: dict[str, Any], why: Fell) -> None:
    assert one(**change) is why


def test_a_key_is_looked_for_in_everything_that_is_written() -> None:
    """The rule of the keys is given, and is asked about the phrase, the quote and the words."""
    seen: list[bytes] = []

    def asked(data: bytes) -> bool:
        seen.append(data)
        return False

    learned(GOOD, said=HERS, day=DAY, has_a_key=asked)
    everything = b"\n".join(seen).decode()
    assert all(part in everything for part in (GOOD["phrase"], GOOD["quote"], "corso", "argilla"))
    for hidden in (GOOD["phrase"], GOOD["quote"], "argilla"):
        found = learned(
            GOOD, said=HERS, day=DAY, has_a_key=lambda data, one=hidden: one.encode() in data
        )
        assert found is Fell.SECRET, hidden


def answer(*given: Any) -> str:
    return json.dumps({"memories": [*given]})


def read(output: str, finish: str | None = "end_turn", said: str = HERS) -> Answer | None:
    return read_answer(output, finish, said=said, day=DAY, has_a_key=no_key)


def test_who_falls_falls_alone() -> None:
    found = read(answer({**GOOD, "topic": "Politica"}, GOOD, 3, {**GOOD, "quote": "no"}))
    assert found == Answer((born(),), (Fell.TOPIC, Fell.FORM, Fell.QUOTE))
    assert read(answer()) == Answer((), ())


@pytest.mark.parametrize(
    "output",
    ["", "non so", "[" * 100_000, f"Ecco: {answer()}", f"{answer()}.", '{"memories": [], "a": 1}'],
    ids=["nothing", "words", "deep", "words before", "a sign after", "one more"],
)
def test_an_answer_that_is_not_the_one_asked_for_teaches_nothing(output: str) -> None:
    assert read(output) is None


def test_an_answer_that_was_cut_teaches_nothing() -> None:
    assert read(answer(GOOD), "max_tokens") is None
    assert read(answer(GOOD), None) is not None


def test_what_is_sent_is_the_day_and_the_words_and_nothing_else() -> None:
    assert said_text(DAY, HERS) == f"Today is 2027-01-01.\n\nWhat they wrote:\n{HERS}"


@pytest.mark.parametrize(
    ("output", "numbers"),
    [
        ('{"over": []}', ()),
        ('{"over": [3, 1, 3]}', (3, 1)),
        ('{"over": [0, -1, 99]}', (0, -1, 99)),
        ('{"over": ["1"]}', None),
        ('{"over": [true]}', None),
        ('{"over": [1.0]}', None),
        ('{"over": 1}', None),
        ('{"needed": [1]}', None),
    ],
)
def test_what_is_over_is_said_with_numbers(output: str, numbers: tuple[int, ...] | None) -> None:
    assert read_over(output, "end_turn") == numbers
    assert read_over(output, "max_tokens") is None


# Whatever it answers ------------------------------------------------------------------------------

_TEXTS = st.text(st.characters(codec="utf-8"), max_size=12) | st.sampled_from(
    ["», · lo so", "» · per sempre", "- ", "#", "detto da te il 2027-01-01", "\n\n- a", "«"]
)
_JSON = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False) | _TEXTS,
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(_TEXTS, inner, max_size=3),
    max_leaves=6,
)
_ALMOST = st.fixed_dictionaries(
    {
        name: {
            "phrase": _TEXTS.map(lambda text: f"a{text}"),
            "quote": st.just("ceramica") | _TEXTS,
            "topic": st.sampled_from(TOPICS_SAID),
            "lasts": st.sampled_from(["per sempre", "2027-02-30", "2027-02-20"]),
            "sure": st.sampled_from(["lo so", "credo che sia così"]),
            "fills": st.sampled_from(["", "cibo"]) | _TEXTS,
            "words": st.lists(_TEXTS, max_size=10),
        }.get(name, st.booleans())
        for name in SAID_FIELDS
    }
)


@settings(max_examples=150, deadline=None)
@given(st.lists(_ALMOST | _JSON, max_size=3), _TEXTS, _TEXTS)
def test_whatever_it_answers_what_is_born_is_theirs_and_is_itself_in_a_file(
    given: list[Any], before: str, after: str
) -> None:
    said = f"{before}ceramica{after}"
    found = read(answer(*given), said=said)
    assert found is not None and len(found.born) + len(found.fallen) == len(given)
    for memory in (one.memory("abcd2345") for one in found.born):
        assert memory.quote and memory.quote in " ".join(said.split())
        page = page_of("gusti.md", block(memory).encode(), no_key, lambda _: False)
        assert page.parts is not None
        (entry,) = page.parts
        assert getattr(entry, "memory", None) == memory


@settings(max_examples=60, deadline=None)
@given(st.text() | _JSON.map(json.dumps))
def test_no_answer_stops_who_reads_it(output: str) -> None:
    for read_it in (lambda: read(output), lambda: read_over(output, None)):
        read_it()
