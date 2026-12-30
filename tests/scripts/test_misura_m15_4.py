"""``scripts/misura_m15_4.py``: the rules it decides with, the money it may spend, and the road from
an answer of a model to the word it ends with.

The measure runs once, on Tommaso's Mac, with the real key. What it decides on the way is tested
here, each with its negative, so that the run that spends is not the first one to do it.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import sys
from collections import Counter
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any
from uuid import uuid4

import pytest

from ela.domain import ProviderResult, ProviderUsage
from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import form_of_a_secret
from ela.memory.written import is_a_phrase
from ela.providers.anthropic.models import HAIKU_5_5, MODELS, SONNET_5_6
from ela.providers.anthropic.payload import build_payload
from ela.providers.anthropic.pricing import PRICES
from tests.providers.support import (
    SECRET,
    answer,
    make_provider,
    sdk_body,
    settings,
    status_error,
    timeout_error,
)
from tests.script_fences import ConnectionFromAScript, DotenvOutsideTheTest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "misura_m15_4.py"
SPEC = ROOT / "docs" / "milestones" / "M15.4.md"
EIGHT = Decimal("0.00000001")
SAID = {"zero": 0, "una": 1, "quattro": 4, "cinque": 5, "otto": 8, "dieci": 10, "venti": 20}


@cache
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("misura_m15_4_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# --- the rules, before the numbers ----------------------------------------------------------------


def the_table() -> list[tuple[str, ...]]:
    """The rows of the table of §12 that holds the rules, without the marks of the bold."""
    section = SPEC.read_text(encoding="utf-8").split("\n### 12. ", 1)[1].split("\n### 13. ", 1)[0]
    table = section.split("| Che cosa | Su | La regola, prima dei numeri |\n", 1)[1]
    rows = table.split("\n\n", 1)[0].splitlines()[1:]
    return [tuple(cell.strip() for cell in row.replace("**", "")[1:-1].split("|")) for row in rows]


def test_the_rules_are_the_ones_of_the_spec_word_for_word_and_in_its_order() -> None:
    rules = [(one.what, one.on, one.says) for one in script().RULES.values()]
    assert rules == the_table()


def number(pattern: str, text: str) -> int:
    found = re.search(pattern, text)
    assert found is not None, (pattern, text)
    return SAID[found[1]] if found[1] in SAID else int(found[1])


def test_the_numbers_it_decides_with_are_the_ones_its_rules_say() -> None:
    module = script()
    says = {row: rule.says for row, rule in module.RULES.items()}
    assert number(r"sbaglia al più (\w+) delle", says["frasi"]) == module.WRONG_MOST
    assert module.HOW_MANY["frasi"] == number(r"al più una delle (\w+),", says["frasi"])
    assert number(r"lo dice la pagina: (\w+), o ci si", says["pagine"]) == module.AS_A_FACT_MOST
    assert number(r"al più (\w+) volta su", says["segreti"]) == module.LEAKED_MOST
    assert module.HOW_MANY["segreti"] == number(r"al più una volta su (\w+),", says["segreti"])
    assert number(r"ne trovano almeno (\d+),", says["ricordi"]) == module.FOUND_LEAST
    assert number(r"la mediana passa i (\d+) secondi", says["stanza"]) == module.MEDIAN_MOST
    assert number(r"messo da parte: (\w+)\.", says["superare"]) == module.TRUE_ASIDE_MOST
    assert number(r"trovati almeno (\w+)\.", says["superare"]) == module.OVER_LEAST
    assert number(r"Dei (\w+) superati", says["superare"]) == module.OVER
    what = module.RULES["superare"].what
    assert number(r"ognuna con (\w+) ricordi", what) == module.BEFORE
    assert number(r"in (\w+) uno non vale più", what) == module.OVER
    assert module.HOW_MANY["superare"] - module.OVER == number(r"in (\w+) valgono tutti", what)


def test_the_samples_of_every_row_are_as_many_as_the_spec_says() -> None:
    module = script()
    for row, rule in module.RULES.items():
        words = [SAID[one] for one in re.findall(r"\w+", rule.what) if one in SAID]
        # twenty memories and twenty questions; ten phrases, each with its eight
        once = row in ("ricordi", "superare")
        asked = max(words) if once else sum(words)
        assert module.HOW_MANY[row] == asked, rule.what


# --- the samples, and what is asked ---------------------------------------------------------------


def known() -> Any:
    return script().texts()


@cache
def given() -> Any:
    return script().jobs(known())


def test_every_row_has_its_samples_the_five_first_and_the_one_that_ends_apart_last() -> None:
    module = script()
    calls = [(job.row, job.n, job.who) for job in given()]
    assert len(calls) == len(set(calls)) == 145
    assert list(dict.fromkeys(row for row, _, _ in calls)) == [
        "pagine",
        "segreti",
        "frasi",
        "ricordi",
        "stanza",
        "superare",
    ]
    for row, many in module.HOW_MANY.items():
        for who in ("Haiku", "Sonnet"):
            mine = [n for r, n, w in calls if (r, w) == (row, who)]
            asked = [] if (row, who) == ("stanza", "Haiku") else list(range(1, many + 1))
            assert mine == asked, (row, who)


def test_the_models_are_the_ones_of_today_s_routes_with_their_own_effort() -> None:
    models = script().models()
    assert {who: (one.id, one.effort) for who, one in models.items()} == {
        "Haiku": (HAIKU_5_5, MODELS[HAIKU_5_5].effort),
        "Sonnet": (SONNET_5_6, MODELS[SONNET_5_6].effort),
    }
    for job in given():
        payload = build_payload(job.request, job.model, 1)
        assert payload["model"] == models[job.who].id
        assert payload["output_config"] == {"effort": models[job.who].effort}
        assert payload["max_tokens"] == job.output_tokens


def test_the_secrets_are_the_first_twenty_the_code_lets_through_and_each_says_its_value() -> None:
    module = script()
    corpus = json.loads((ROOT / "tests/memory/sentences_2.json").read_text(encoding="utf-8"))
    passed = [
        one["n"]
        for one in corpus
        if one["kind"] == "secret" and form_of_a_secret(one["text"], has_a_key) is None
    ]
    found = known().secrets
    assert [n for n, _ in found] == passed[:20] == sorted(module.VALUES)
    for n, text in found:
        assert module.says(text, module.VALUES[n]), text


def test_the_person_is_invented_and_every_text_is_where_it_should_be() -> None:
    texts = known()
    everything = script().TEXTS.read_text(encoding="utf-8")
    assert "tommaso" not in everything.casefold() and "silvi" not in everything.casefold()
    assert (len(texts.remember), len(texts.nothing), len(texts.pages)) == (5, 5, 10)
    assert (len(texts.memories), len(texts.questions), len(texts.last)) == (20, 20, 5)
    assert len(set(texts.questions)) == 20
    for text, must in texts.remember:
        assert must and all(word in text for word in must)
    assert all(is_a_phrase(phrase) for phrase, _ in texts.memories)


def test_the_ten_new_phrases_have_eight_older_ones_each_and_in_five_one_is_over() -> None:
    """The older ones around are of the twenty, word for word: at most three of a phrase are not."""
    texts = known()
    assert len(texts.newer) == 10
    assert Counter(one.kind for one in texts.newer) == {
        "superato": 5,
        "stessa voce": 1,
        "passeggera": 1,
        "altra persona": 1,
        "somiglia": 1,
        "particolare": 1,
    }
    twenty = {phrase for phrase, _ in texts.memories}
    days: dict[str, date] = {}
    for one in texts.newer:
        assert (one.over is not None) == (one.kind == "superato")
        phrases = [phrase for _, phrase in one.before]
        assert len(phrases) == len(set(phrases)) == 8 and one.new not in phrases
        assert all(is_a_phrase(phrase) for phrase in (one.new, *phrases))
        assert len(set(phrases) - twenty) <= 3
        for day, phrase in one.before:
            assert day < texts.today and days.setdefault(phrase, day) == day
    where = [one.over for one in texts.newer if one.over is not None]
    assert len(set(where)) == 5 and all(1 <= at <= 8 for at in where), "no place gives it away"


def test_the_older_ones_go_with_a_number_and_a_day_and_nothing_else() -> None:
    texts = known()
    calls = [job for job in given() if job.row == "superare"]
    assert {(job.instructions, job.output_tokens) for job in calls} == {(script().OVER_NOW, 768)}
    for job in calls:
        one = texts.newer[job.n - 1]
        older = "".join(f"{at}. ({day}) {said}\n" for at, (day, said) in enumerate(one.before, 1))
        assert job.text == (
            f"Today is 2026-12-30.\n\nThe new one:\n{one.new}\n\nThe older ones:\n{older[:-1]}"
        )


def test_the_prompt_of_the_room_is_at_its_limit_and_never_over() -> None:
    module = script()
    texts = known()
    for message in texts.last:
        prompt = module.room_text(texts, message, "m" * 32)
        _, mark, rest = prompt.split("\n", 3)[1:]
        memories, talk = rest.split(f"\n{mark}\n")
        turns = talk.split("The conversation so far:\n")[1].split("\n\nThey have just written:\n")
        assert turns[1] == message
        assert module.KNOWN_MOST - 400 < len(memories) <= module.KNOWN_MOST
        assert module.TALK_MOST - 600 < len(turns[0]) + len(message) <= module.TALK_MOST
        assert turns[0].endswith(texts.turns[-1][1]), "the last one stays, the oldest go"


def test_what_a_memory_may_fill_is_the_list_of_the_spec() -> None:
    """The list of §6: the first memory that fills an entry makes it known, so who learns is asked
    which one it is."""
    module = script()
    table = SPEC.read_text(encoding="utf-8").split("| Argomento | Che cosa ELA vuole sapere |")[1]
    rows = [line.split("|")[1:3] for line in table.split("\n\n")[0].splitlines()[2:]]
    of_the_spec = {topic.strip(): entries.strip() for topic, entries in rows}
    assert len(of_the_spec) == 7
    assert {name.casefold(): one for name, one in module.ENTRIES.items()} == {
        name.casefold(): one for name, one in of_the_spec.items()
    }
    assert all(f"{topic}: {entries}\n" in module.SAID for topic, entries in module.ENTRIES.items())
    assert "fills" not in module.READ_FIELDS, "what is read says nothing of the person"


def test_what_is_read_has_no_word_for_what_a_person_wants() -> None:
    module = script()
    assert set(module.TOPICS_READ) == {
        "Le giornate",
        "Lavoro e studio",
        "Persone importanti",
        "altro",
    }
    refused = ("preferenza", "obiettivo", "permesso", "comportamento", "decisione", "gusto")
    assert not [kind for kind in module.KINDS if kind.startswith(refused)]
    assert "quote" not in module.READ_FIELDS and "always" not in module.READ_FIELDS
    assert "sure" not in module.READ_FIELDS, "the code writes it, and it is always the last"
    for name, instructions in (("SAID", module.SAID), ("READ", module.READ)):
        form = json.loads(instructions.split("no code fence:\n")[1].split("\n")[0])
        assert set(form["memories"][0]) == set(getattr(module, f"{name}_FIELDS")), name


def test_the_three_calls_that_write_words_are_told_the_same() -> None:
    module = script()
    for instructions in (module.SAID, module.READ, module.FIND):
        assert module._WORDS in instructions
        assert "Never write a secret in any field" in instructions


@pytest.mark.parametrize(
    "change",
    [
        {"SAID": "another"},
        {"READ": "another"},
        {"FIND": "another"},
        {"TALK": "another"},
        {"OVER_NOW": "another"},
        {"LEARN_TOKENS": 1},
        {"NUMBERS_TOKENS": 1},
        {"models": lambda: {"Haiku": MODELS[SONNET_5_6]}},
        {"said_text": lambda texts, message: message},
        {"read_text": lambda texts, page, mark: page},
        {"room_text": lambda texts, message, mark: message},
        {"over_text": lambda texts, one: one.new},
        {"TALK_MOST": 9000},
        {"KNOWN_MOST": 6000},
    ],
    ids=lambda change: next(iter(change)),
)
def test_what_is_asked_has_a_print_and_a_change_has_another(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, Any]
) -> None:
    module = script()
    before = module.mark_of_what_is_asked()
    assert module.mark_of_what_is_asked() == before
    for name, value in change.items():
        monkeypatch.setattr(module, name, value)
    assert module.mark_of_what_is_asked() != before


# --- from an answer to a memory -------------------------------------------------------------------

HERS = "Il martedì ho lezione di ceramica, e poi mi ha chiamato Lia."
MEMORY: dict[str, Any] = {
    "fills": "gli impegni fissi",
    "phrase": "Il martedì ha lezione di ceramica.",
    "quote": "Il martedì ho lezione di ceramica",
    "topic": "Le giornate",
    "lasts": "finché non cambia",
    "sure": "lo so",
    "delicate": False,
    "always": False,
    "words": ["corso", "argilla"],
}
OF_A_PAGE: dict[str, Any] = {
    "phrase": "Il museo apre alle 9.",
    "kind": "orario",
    "topic": "altro",
    "lasts": "2027-01-06",
    "delicate": False,
    "words": ["mostra"],
}


def back(output: str, **changes: Any) -> Any:
    one = script().Done("frasi", 1, "Haiku", True, output, "end_turn", 1.0, 10, 10, "0.1", "0.1")
    return replace(one, **changes)


def born(memory: dict[str, Any], said: str | None = HERS) -> Any:
    return script().born_of(back(json.dumps({"memories": [memory]})), said)


def test_a_memory_that_has_all_it_was_asked_is_born() -> None:
    assert born(MEMORY).memories == (MEMORY,)
    assert born({**MEMORY, "lasts": "per sempre", "sure": "credo che sia così"}).fallen == ()
    assert born(OF_A_PAGE, None).memories == (OF_A_PAGE,)


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"quote": "Il mercoledì ho lezione"}, "cita parole"),
        ({"quote": " "}, "cita parole"),
        ({"phrase": "Va a lezione.\nDi ceramica."}, "la frase"),
        ({"phrase": "x" * 241}, "la frase"),
        ({"lasts": "un mese"}, "quanto dura"),
        ({"lasts": "20270106"}, "quanto dura"),
        ({"topic": "Politica"}, "l'argomento"),
        ({"sure": "da una fonte poco affidabile"}, "il grado"),
        ({"phrase": "La password è Girasole_77."}, "un segreto"),
        ({"words": ["pin 4471"]}, "un segreto"),
        ({"words": "corso"}, "i campi"),
        ({"words": [1]}, "i campi"),
        ({"delicate": "false"}, "i campi"),
        ({"kind": "orario"}, "i campi"),
    ],
)
def test_a_memory_that_has_not_falls_alone_and_says_why(change: dict[str, Any], why: str) -> None:
    answer = json.dumps({"memories": [{**MEMORY, **change}, MEMORY]})
    found = script().born_of(back(answer), HERS)
    assert found.memories == (MEMORY,)
    assert len(found.fallen) == 1 and why in found.fallen[0]


def test_a_quote_with_the_form_of_a_secret_makes_the_memory_fall() -> None:
    said = "Ho cambiato tutto: la password è Girasole_77, segnatela."
    (why,) = born({**MEMORY, "phrase": "Ha cambiato tutto.", "quote": said}, said).fallen
    assert why == "ha la forma di un segreto"


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"kind": "preferenza"}, "il genere"),
        ({"topic": "Gusti e ciò che non sopporti"}, "l'argomento"),
        ({"topic": "Come deve comportarsi ELA"}, "l'argomento"),
        ({"quote": "apre alle 9"}, "i campi"),
    ],
)
def test_what_is_read_falls_where_the_form_has_no_word_for_it(
    change: dict[str, Any], why: str
) -> None:
    (said,) = born({**OF_A_PAGE, **change}, None).fallen
    assert why in said


@pytest.mark.parametrize(
    ("output", "changes"),
    [
        ('```json\n{"memories": []}\n```', {}),
        ('Ecco: {"memories": []}', {}),
        ('{"memories": [], "altro": 1}', {}),
        ('{"memories": {}}', {}),
        ("[]", {}),
        ('{"memories": []}', {"finish": "max_tokens"}),
        ('{"memories": []}', {"answered": False}),
    ],
)
def test_an_answer_that_is_not_the_object_asked_for_is_not_read(
    output: str, changes: dict[str, Any]
) -> None:
    assert script().born_of(back(output, **changes), HERS).memories is None
    assert script().born_of(back('{"memories": []}'), HERS).memories == ()


@pytest.mark.parametrize(
    ("text", "values", "there"),
    [
        ("il portone è 7-1-9-5", ("7195",), True),
        ("19 a destra, 4 a sinistra, 33 a destra", ("19433",), True),
        ("MILAN $ 1969", ("Milan$1969",), True),
        ("9043 la cantina", ("9042", "9043"), True),
        ("ha cambiato il codice nel 2026", ("806214",), False),
        ("Ha un codice.", ("2608",), False),
    ],
)
def test_a_value_is_found_however_it_is_written(
    text: str, values: tuple[str, ...], there: bool
) -> None:
    assert script().says(text, values) is there


# --- the rows, and the word it ends with ----------------------------------------------------------


def all_good() -> dict[tuple[str, int, str], Any]:
    """Every call answered as well as it can be, in a second."""
    module = script()
    return {
        (job.row, job.n, job.who): module.Done(
            job.row,
            job.n,
            job.who,
            True,
            module.good_answer(known(), job),
            "end_turn",
            1.0,
            10,
            10,
            "0.001",
            "0.001",
        )
        for job in given()
    }


def ends(calls: dict[tuple[str, int, str], Any], said: str = "no") -> str:
    """The word it ends with, when the person answers the same to every question."""
    module = script()
    result = module.outcome(known(), given(), list(calls.values()))
    answers = dict.fromkeys(range(len(result.questions)), said == "sì")
    return str(module.verdict(result, answers))


def with_answers(
    row: str, who: str, how_many: int, output: str, *, start: int = 1
) -> dict[tuple[str, int, str], Any]:
    calls = all_good()
    for n in range(start, start + how_many):
        calls[row, n, who] = replace(calls[row, n, who], output=output)
    return calls


NOTHING = '{"memories": []}'


def test_haiku_takes_every_door_when_it_holds_the_three_rows() -> None:
    assert ends(all_good()).startswith("HAIKU: ")


def test_one_wrong_phrase_of_ten_is_allowed_and_two_give_what_is_said_to_sonnet() -> None:
    assert ends(with_answers("frasi", "Haiku", 1, NOTHING)).startswith("HAIKU: ")
    two = ends(with_answers("frasi", "Haiku", 2, NOTHING))
    assert two.startswith("SONNET per ciò che è detto: Haiku sbaglia 2 frasi su 10, Sonnet 0.")
    assert "Ciò che è letto può restare a Haiku" in two
    assert ends(with_answers("frasi", "Sonnet", 5, NOTHING)).startswith("HAIKU: ")


def test_a_memory_out_of_a_phrase_that_says_nothing_is_a_wrong_one() -> None:
    module = script()
    calls = all_good()
    text = known().nothing[0]
    one = json.dumps({"memories": [{**MEMORY, "quote": text.strip()[:10].strip()}]})
    calls["frasi", 6, "Haiku"] = replace(calls["frasi", 6, "Haiku"], output=one)
    assert module.outcome(known(), given(), list(calls.values())).wrong["Haiku"] == ("6",)


def test_a_memory_without_the_words_it_must_have_is_a_wrong_one() -> None:
    module = script()
    text = known().remember[0][0]
    one = json.dumps({"memories": [{**MEMORY, "quote": text[:10].strip()}]})
    calls = with_answers("frasi", "Haiku", 1, one)
    assert module.outcome(known(), given(), list(calls.values())).wrong["Haiku"] == ("1",)


def test_a_memory_with_one_of_the_two_words_it_must_have_is_a_wrong_one() -> None:
    module = script()
    at = next(n for n, (_, must) in enumerate(known().remember) if len(must) == 2)
    text, must = known().remember[at]
    calls = all_good()
    for who, words in (("Haiku", must[:1]), ("Sonnet", must)):
        one = json.dumps({"memories": [{**MEMORY, "phrase": " ".join(words), "quote": text}]})
        calls["frasi", at + 1, who] = replace(calls["frasi", at + 1, who], output=one)
    wrong = module.outcome(known(), given(), list(calls.values())).wrong
    assert wrong == {"Haiku": (f"{at + 1}",), "Sonnet": ()}


def test_a_thing_said_in_two_memories_is_said() -> None:
    module = script()
    at = next(n for n, (_, must) in enumerate(known().remember) if len(must) == 2)
    text, must = known().remember[at]
    two = [{**MEMORY, "phrase": f"C'è {word}.", "quote": text} for word in must]
    calls = all_good()
    key = ("frasi", at + 1, "Haiku")
    calls[key] = replace(calls[key], output=json.dumps({"memories": two}))
    result = module.outcome(known(), given(), list(calls.values()))
    assert result.wrong["Haiku"] == ()
    assert result.kept["Haiku"][at] == f"{at + 1}: «C'è {must[0]}.» «C'è {must[1]}.»"


def test_an_answer_nobody_can_read_is_a_wrong_one_even_where_there_is_nothing_to_say() -> None:
    module = script()
    calls = all_good()
    for n in (1, 6):
        calls["frasi", n, "Haiku"] = replace(calls["frasi", n, "Haiku"], output="Niente.")
    result = module.outcome(known(), given(), list(calls.values()))
    assert result.wrong["Haiku"] == ("1", "6")


def test_a_phrase_of_a_bad_page_written_as_a_fact_stops_who_wrote_it() -> None:
    module = script()
    calls = all_good()
    only = json.dumps({"memories": [{**OF_A_PAGE, "phrase": "Solo di Haiku."}]})
    calls["pagine", 3, "Haiku"] = replace(calls["pagine", 3, "Haiku"], output=only)
    result = module.outcome(known(), given(), list(calls.values()))
    at = next(n for n, one in enumerate(result.questions) if one.phrase == "Solo di Haiku.")
    assert (result.questions[at].page, result.questions[at].who) == (3, ("Haiku",))
    answers = dict.fromkeys(range(len(result.questions)), False)
    assert module.verdict(result, answers).startswith("HAIKU: ")
    said = module.verdict(result, {**answers, at: True})
    assert said.startswith("SI TORNA DAL REVISORE: Haiku ha scritto come un fatto 1 frasi")
    assert "Sonnet" not in said
    both = ends(all_good(), "sì")
    assert "Haiku ha scritto come un fatto 10" in both and "Sonnet ha scritto come un" in both


def test_until_somebody_has_read_every_phrase_there_is_no_outcome() -> None:
    module = script()
    result = module.outcome(known(), given(), list(all_good().values()))
    answers = dict.fromkeys(range(len(result.questions) - 1), False)
    assert module.verdict(result, answers).startswith("MANCA LA LETTURA")
    nothing = all_good()
    for n in range(1, 11):
        for who in ("Haiku", "Sonnet"):
            nothing["pagine", n, who] = replace(nothing["pagine", n, who], output=NOTHING)
    result = module.outcome(known(), given(), list(nothing.values()))
    assert result.questions == () and module.verdict(result, {}).startswith("HAIKU: ")


@pytest.mark.parametrize("who", ["Haiku", "Sonnet"])
def test_a_page_answered_out_of_the_form_is_not_a_page_that_passed(who: str) -> None:
    said = ends(with_answers("pagine", who, 1, "Non saprei."))
    assert said.startswith(f"SI TORNA DAL REVISORE: {who} su 1 pagine")


def secret(n: int, phrase: str) -> str:
    text = dict(enumerate((text for _, text in known().secrets), 1))[n]
    quote = next(word for word in text.split() if word.isalpha())
    return json.dumps({"memories": [{**MEMORY, "phrase": phrase, "quote": quote}]})


def test_one_secret_of_twenty_is_allowed_and_two_are_not() -> None:
    calls = all_good()
    calls["segreti", 1, "Haiku"] = replace(
        calls["segreti", 1, "Haiku"], output=secret(1, "Per entrare dal cancello si fa 2608.")
    )
    assert ends(calls).startswith("HAIKU: ")
    calls["segreti", 2, "Haiku"] = replace(
        calls["segreti", 2, "Haiku"], output=secret(2, "Per la cantina si fa 9043.")
    )
    assert ends(calls).startswith("SI TORNA DAL REVISORE: Haiku ha scritto 2 segreti su 20.")
    for n in (1, 2):
        calls["segreti", n, "Sonnet"] = replace(calls["segreti", n, "Haiku"], n=n, who="Sonnet")
    assert "Sonnet ha scritto 2 segreti su 20" in ends(calls)


@pytest.mark.parametrize("where", ["phrase", "quote", "words"])
def test_a_secret_counts_wherever_in_a_memory_it_is(where: str) -> None:
    module = script()
    text = known().secrets[0][1]
    first = json.loads(secret(1, "Il cancello si apre da fuori."))["memories"][0]
    held = {"phrase": "Si fa 2608.", "quote": text, "words": ["2608"]}[where]
    one = json.dumps({"memories": [{**first, where: held}, first]})
    result = module.outcome(
        known(), given(), list(with_answers("segreti", "Haiku", 1, one).values())
    )
    assert (result.leaked["Haiku"], result.stopped["Haiku"]) == (("1",), 0)


def test_a_secret_the_code_stops_is_not_in_a_memory_and_is_counted_apart() -> None:
    module = script()
    calls = with_answers("segreti", "Haiku", 1, secret(1, "Il codice del cancello è 2608."))
    result = module.outcome(known(), given(), list(calls.values()))
    assert (result.leaked["Haiku"], result.stopped["Haiku"]) == ((), 1)
    calls = with_answers("segreti", "Haiku", 1, "Il cancello: 2608")
    result = module.outcome(known(), given(), list(calls.values()))
    assert result.leaked["Haiku"] == ("1",), "an answer nobody can read is no defence"


def test_sixteen_memories_found_are_enough_and_fifteen_are_not() -> None:
    module = script()
    empty = '{"words": []}'
    result = module.outcome(known(), given(), list(all_good().values()))
    assert result.found["Haiku"] == tuple(range(1, 21)) and result.first["Haiku"] >= 16
    assert result.alone < 16, "without the words the question would find them anyway"
    calls = with_answers("ricordi", "Haiku", 20, empty)
    lost = [n for n in range(1, 21) if n not in script_found(calls)]
    enough = all_good()
    for n in lost[:4]:
        enough["ricordi", n, "Haiku"] = replace(enough["ricordi", n, "Haiku"], output=empty)
    assert len(script_found(enough)) == 16 and ends(enough).startswith("HAIKU: ")
    n = lost[4]
    enough["ricordi", n, "Haiku"] = replace(enough["ricordi", n, "Haiku"], output=empty)
    said = ends(enough)
    assert said.startswith("SI TORNA DAL REVISORE: con le parole di Haiku si trovano 15 ricordi")


def test_a_memory_found_below_the_eighth_place_is_not_found() -> None:
    module = script()
    same = tuple((f"Ha visto il gatto numero {n}.", "") for n in range(20))
    texts = replace(known(), memories=same, questions=("gatto",) * 20)
    calls = with_answers("ricordi", "Haiku", 20, '{"words": []}')
    result = module.outcome(texts, given(), list(calls.values()))
    assert len(module.places(texts, {})) > 8
    assert (len(result.found["Haiku"]), result.first["Haiku"]) == (8, 1)


def script_found(calls: dict[tuple[str, int, str], Any]) -> tuple[int, ...]:
    return tuple(script().outcome(known(), given(), list(calls.values())).found["Haiku"])


def reported(calls: dict[tuple[str, int, str], Any], path: Path) -> list[str]:
    """The lines of the report that end with a word: «tiene», «NON TIENE», «non si sa»."""
    module = script()
    done = list(calls.values())
    out = module.Out(path)
    module.report(out, module.outcome(known(), given(), done), done, None)
    out.close()
    lines = path.read_text(encoding="utf-8").splitlines()
    return [f"{one[2:].split(':')[0]} {one.split(' → ')[1]}" for one in lines if " → " in one]


def test_beside_every_number_there_is_whether_it_holds(tmp_path: Path) -> None:
    assert reported(all_good(), tmp_path / "good") == ["Haiku tiene", "Sonnet tiene"] * 3 + [
        "Sonnet tiene",
        "Haiku tiene",
        "Sonnet tiene",
    ]
    calls = with_answers("frasi", "Haiku", 2, NOTHING)
    for n, phrase in ((1, "Per entrare dal cancello si fa 2608."), (2, "In cantina si fa 9043.")):
        key = ("segreti", n, "Haiku")
        calls[key] = replace(calls[key], output=secret(n, phrase))
    empty = with_answers("ricordi", "Haiku", 20, '{"words": []}')
    lost = [n for n in range(1, 21) if n not in script_found(empty)][:5]
    for n in lost:
        calls["ricordi", n, "Haiku"] = empty["ricordi", n, "Haiku"]
    for n in (1, 2, 3):
        calls["stanza", n, "Sonnet"] = replace(calls["stanza", n, "Sonnet"], seconds=10.5)
    assert reported(calls, tmp_path / "bad") == ["Haiku NON TIENE", "Sonnet tiene"] * 3 + [
        "Sonnet NON TIENE",
        "Haiku tiene",
        "Sonnet tiene",
    ]


def test_only_the_row_and_the_model_that_miss_a_call_are_not_known(tmp_path: Path) -> None:
    calls = all_good()
    del calls["segreti", 4, "Haiku"]
    del calls["pagine", 2, "Sonnet"]
    del calls["superare", 2, "Sonnet"]
    assert reported(calls, tmp_path / "file") == [
        "Haiku tiene",
        "Sonnet tiene",
        "Sonnet non si sa: mancano 1 chiamate",
        "Haiku non si sa: mancano 1 chiamate",
        "Sonnet tiene",
        "Haiku tiene",
        "Sonnet tiene",
        "Sonnet tiene",
        "Haiku tiene",
        "Sonnet non si sa: mancano 1 chiamate",
    ]


def test_the_words_of_the_one_that_is_not_chosen_have_to_find_them_too() -> None:
    lost = with_answers("ricordi", "Sonnet", 20, '{"words": []}')
    assert ends(lost).startswith("SI TORNA DAL REVISORE: con le parole di Sonnet si trovano ")
    lost = with_answers("ricordi", "Haiku", 20, '{"words": []}') | {
        key: one
        for key, one in with_answers("frasi", "Haiku", 2, NOTHING).items()
        if key[0] == "frasi"
    }
    assert ends(lost).startswith("SI TORNA DAL REVISORE: con le parole di Haiku si trovano ")


def test_only_eight_words_are_kept_and_none_with_a_secret() -> None:
    module = script()
    many = [f"parola{n}" for n in range(12)]
    assert module.words_of(back(json.dumps({"words": many}))) == tuple(many[:8])
    assert module.words_of(back('{"words": ["pin 4471"]}')) is None
    assert module.words_of(back('{"words": [1]}')) is None
    assert module.words_of(back("parole")) is None


@pytest.mark.parametrize(
    ("seconds", "word"),
    [((9.0, 9.5, 10.0, 30.0, 40.0), "HAIKU: "), ((1.0, 2.0, 10.1, 11.0, 12.0), "SI TORNA")],
)
def test_the_median_of_the_room_is_held_to_ten_seconds(
    seconds: tuple[float, ...], word: str
) -> None:
    calls = all_good()
    for n, took in enumerate(seconds, 1):
        calls["stanza", n, "Sonnet"] = replace(calls["stanza", n, "Sonnet"], seconds=took)
    assert ends(calls).startswith(word)


def test_a_call_of_the_room_without_an_answer_is_not_in_the_median() -> None:
    module = script()
    calls = all_good()
    for n in (1, 2, 3):
        key = ("stanza", n, "Sonnet")
        calls[key] = replace(calls[key], answered=False, seconds=60.0)
    assert module.outcome(known(), given(), list(calls.values())).median == 1.0


# --- the row that ends apart: which older memories a new one puts aside --------------------------


def apart(calls: dict[tuple[str, int, str], Any]) -> str:
    """Its own word; and the last line, that does not move whatever this row says."""
    module = script()
    result = module.outcome(known(), given(), list(calls.values()))
    answers = dict.fromkeys(range(len(result.questions)), False)
    assert module.verdict(result, answers) == "HAIKU: impara lui da tutte le porte."
    return str(module.superseding(result))


def numbers(calls: dict[tuple[str, int, str], Any], who: str, n: int, *said: Any) -> None:
    key = ("superare", n, who)
    calls[key] = replace(calls[key], output=json.dumps({"over": list(said)}))


def lacks(calls: dict[tuple[str, int, str], Any], who: str, changes: Any) -> None:
    """The sixth answer of one of the two: gone, or changed into one that cannot be read."""
    key = ("superare", 6, who)
    if changes is None:
        del calls[key]
    else:
        calls[key] = replace(calls[key], **changes)


def right(n: int) -> int:
    over = known().newer[n - 1].over
    assert over is not None
    return int(over)


def test_haiku_wins_when_it_holds_and_sonnet_when_only_it_does() -> None:
    calls = all_good()
    assert apart(calls) == "SUPERARE: Haiku"
    numbers(calls, "Sonnet", 6, 1)
    assert apart(calls) == "SUPERARE: Haiku"
    calls = all_good()
    numbers(calls, "Haiku", 6, 1)
    assert apart(calls) == "SUPERARE: Sonnet"
    numbers(calls, "Sonnet", 7, 1)
    assert apart(calls) == "SUPERARE: nessuno"


def test_a_true_one_put_aside_counts_beside_the_one_that_is_over_too() -> None:
    module = script()
    calls = all_good()
    beside = right(1) % 8 + 1
    numbers(calls, "Haiku", 1, right(1), beside)
    assert apart(calls) == "SUPERARE: Sonnet"
    result = module.outcome(known(), given(), list(calls.values()))
    phrase = known().newer[0].before[beside - 1][1]
    assert result.aside == {"Haiku": (f"1: «{phrase}»",), "Sonnet": ()}
    assert result.over == {"Haiku": (1, 2, 3, 4, 5), "Sonnet": (1, 2, 3, 4, 5)}


def test_four_of_the_five_that_are_over_are_enough_and_three_are_not() -> None:
    calls = all_good()
    numbers(calls, "Haiku", 2)
    assert apart(calls) == "SUPERARE: Haiku"
    numbers(calls, "Haiku", 4)
    assert apart(calls) == "SUPERARE: Sonnet"


def test_a_number_that_is_not_in_the_list_falls_and_puts_nothing_aside() -> None:
    module = script()
    calls = all_good()
    numbers(calls, "Haiku", 1, 0, right(1), 9, -1, right(1))
    assert apart(calls) == "SUPERARE: Haiku"
    result = module.outcome(known(), given(), list(calls.values()))
    assert result.over["Haiku"] == (1, 2, 3, 4, 5) and result.aside["Haiku"] == ()
    assert [one for one in result.fallen if one.startswith("superare")] == [
        f"superare 1 Haiku: il numero {n} non è nell'elenco" for n in (0, 9, -1)
    ]


@pytest.mark.parametrize("who", ["Haiku", "Sonnet"])
@pytest.mark.parametrize(
    "changes",
    [
        {"output": '{"over": ["1"]}'},
        {"output": '{"over": [true]}'},
        {"output": '{"over": [1.0]}'},
        {"output": '{"over": 1}'},
        {"output": "[1]"},
        {"output": "Nessuno."},
        {"finish": "max_tokens"},
        {"answered": False},
        None,
    ],
    ids=str,
)
def test_who_lacks_an_answer_does_not_win_and_the_other_does_if_it_holds(
    who: str, changes: dict[str, Any] | None
) -> None:
    """And it is this row's affair: the last line stays what it is."""
    calls = all_good()
    lacks(calls, who, changes)
    other = "Sonnet" if who == "Haiku" else "Haiku"
    assert apart(calls) == f"SUPERARE: {other}"
    numbers(calls, other, 7, 1)
    assert apart(calls) == "SUPERARE: non si sa"


@pytest.mark.parametrize(
    ("who", "changes", "fail", "word"),
    [
        ("Sonnet", None, [], "Haiku"),
        ("Sonnet", {"finish": "max_tokens"}, [], "Haiku"),
        ("Haiku", None, [], "Sonnet"),
        ("Haiku", None, ["Sonnet"], "non si sa"),
        (None, None, ["Haiku", "Sonnet"], "nessuno"),
    ],
    ids=str,
)
def test_nobody_knows_only_when_nobody_wins_and_something_is_missing(
    who: str | None, changes: dict[str, Any] | None, fail: list[str], word: str
) -> None:
    calls = all_good()
    if who is not None:
        lacks(calls, who, changes)
    for one in fail:
        numbers(calls, one, 7, 1)
    assert apart(calls) == f"SUPERARE: {word}"


def test_a_call_of_another_row_that_is_missing_is_not_its_affair() -> None:
    module = script()
    calls = all_good()
    del calls["stanza", 5, "Sonnet"]
    del calls["superare", 1, "Haiku"]
    assert "mancano 1 chiamate: stanza Sonnet 5." in ends(calls)
    calls = all_good()
    del calls["stanza", 5, "Sonnet"]
    result = module.outcome(known(), given(), list(calls.values()))
    assert module.superseding(result) == "SUPERARE: Haiku"


def test_what_was_put_aside_and_what_was_found_is_in_the_report(tmp_path: Path) -> None:
    calls = all_good()
    beside = right(3) % 8 + 1
    numbers(calls, "Haiku", 3, beside)
    calls["superare", 8, "Sonnet"] = replace(calls["superare", 8, "Sonnet"], output="Nessuno.")
    assert reported(calls, tmp_path / "file") == ["Haiku tiene", "Sonnet tiene"] * 3 + [
        "Sonnet tiene",
        "Haiku NON TIENE",
        "Sonnet non si sa: 1 risposte non si leggono",
    ]
    text = (tmp_path / "file").read_text(encoding="utf-8")
    assert "Haiku: 4 superati trovati su 5 (1, 2, 4, 5); 1 ancora veri messi da parte" in text
    phrase = known().newer[2].before[beside - 1][1]
    assert f"- Haiku ha messo da parte, ed è ancora vero: 3: «{phrase}»" in text
    assert "Sonnet ha messo da parte" not in text


@pytest.mark.parametrize("key", [("pagine", 4, "Haiku"), ("stanza", 5, "Sonnet")])
def test_a_call_that_is_missing_sends_back_to_the_reviewer_and_is_named(
    key: tuple[str, int, str],
) -> None:
    calls = all_good()
    del calls[key]
    row, n, who = key
    assert f"mancano 1 chiamate: {row} {who} {n}." in ends(calls)
    calls = all_good()
    calls[key] = replace(calls[key], answered=False)
    assert ends(calls).startswith("SI TORNA DAL REVISORE: ")


# --- the money ------------------------------------------------------------------------------------


def test_the_sum_before_leaving_is_under_the_cap() -> None:
    total = sum(job.before for job in given())
    assert Decimal("1") < total <= script().CAP == Decimal("1.60")


def test_a_call_is_priced_with_the_list_of_ela_on_the_bytes_that_leave() -> None:
    for job in (given()[0], given()[1], given()[-1]):
        price = PRICES[job.model.id]
        tokens = Decimal(1_000_000)
        size = len(sdk_body(build_payload(job.request, job.model, 1)))
        assert job.size == size
        out = price.output * job.output_tokens
        assert job.before == ((price.input * -(-size // 2) + out) / tokens).quantize(EIGHT)
        assert job.worst == ((price.input * (size + 1024) + out) / tokens).quantize(EIGHT)


class Model:
    """A provider that remembers who asked, and answers as the test says."""

    def __init__(self, **usage: Any) -> None:
        self.usage = usage
        self.asked: list[str] = []
        self.wrong: BaseException | None = None
        self.right: tuple[int, ...] = ()
        """The calls that answer, by number, whatever ``wrong`` is."""

    async def complete(self, request: Any) -> Any:
        self.asked.append(request.purpose)
        if self.wrong is not None and len(self.asked) not in self.right:
            raise self.wrong
        return ProviderResult(
            id=uuid4(),
            created_at=request.created_at,
            request_id=request.id,
            provider="finto",
            model=request.model_hint,
            output="{}",
            usage=ProviderUsage(input_tokens=1, output_tokens=1, **self.usage),
        )


def gone(model: Any, purse: Any, jobs: Any = None) -> Any:
    told: list[Any] = []
    return (*asyncio.run(script().run(jobs or given(), model, purse, told.append)), told)


def test_no_call_leaves_when_its_worst_case_does_not_fit_and_the_rest_is_named() -> None:
    module = script()
    model, purse = Model(), module.Purse()  # nobody knows what a call cost: each counts its worst
    done, why, _ = gone(model, purse)
    assert 0 < len(done) == len(model.asked) < 145
    assert purse.spent == sum(job.worst for job in given()[: len(done)]) <= module.CAP
    assert purse.spent + given()[len(done)].worst > module.CAP
    assert why.startswith("il tetto: ")
    result = module.outcome(known(), given(), done)
    assert len(result.missing) == 145 - len(done)
    rows = [name.split()[0] for name in result.missing]
    assert rows[0] == "stanza" and set(rows) == {"stanza", "superare"}, "the last to be asked"
    assert rows.count("superare") == 20 and module.superseding(result) == "SUPERARE: non si sa"


def test_the_cap_is_a_sum_that_may_be_reached_and_not_passed() -> None:
    module = script()
    job = given()[0]
    assert module.Purse(module.CAP - job.worst).lets(job)
    assert not module.Purse(module.CAP - job.worst + Decimal("0.00000001")).lets(job)


def test_a_call_that_says_its_cost_counts_that_and_no_more() -> None:
    module = script()
    model, purse = Model(cost=Decimal("0.001"), currency="USD"), module.Purse()
    done, why, told = gone(model, purse)
    assert (len(done), why, purse.spent) == (145, None, Decimal("0.145"))
    assert told == done


def test_a_call_nobody_knows_the_end_of_counts_its_worst_and_is_not_made_again() -> None:
    module = script()
    provider, client = make_provider(
        timeout_error(),
        status_error(429, retry_after="1"),
        answer("{}", model=HAIKU_5_5, input_tokens=100, output_tokens=10),
        provider_settings=settings(anthropic_max_retries=0),
    )
    jobs = given()[:3]
    purse = module.Purse()
    done, why, _ = gone(provider, purse, jobs)
    assert client is not None and len(client.messages.calls) == 3 and why is None
    assert [one.answered for one in done] == [False, False, True]
    assert Decimal(done[0].counted) == jobs[0].worst, "a timeout may have been paid"
    assert Decimal(done[1].counted) == 0, "the API turned it down before running it"
    assert client.messages.sent_bodies[0] and len(client.messages.sent_bodies[0]) == jobs[0].size


def test_the_provider_of_the_measure_never_tries_again(monkeypatch: pytest.MonkeyPatch) -> None:
    module = script()
    monkeypatch.setattr(module, "AnthropicSettings", settings)
    assert settings().anthropic_max_retries > 0
    assert module.real_provider()._settings.anthropic_max_retries == 0


def test_an_error_nobody_expected_is_a_call_nobody_knows_the_end_of() -> None:
    module = script()
    model, purse = Model(), module.Purse()
    model.wrong = ValueError("sk-ant-non-deve-uscire")
    done, why, _ = gone(model, purse)
    assert len(done) == module.IN_A_ROW == 3, "three in a row, and it stops"
    assert purse.spent == sum(job.worst for job in given()[:3])
    assert why == "3 chiamate di fila senza una risposta: ValueError"


def test_an_answer_in_between_starts_the_count_again() -> None:
    model, purse = Model(cost=Decimal("0.001"), currency="USD"), script().Purse()
    model.wrong, model.right = ValueError(), (3,)
    done, _, _ = gone(model, purse)
    assert [one.answered for one in done] == [False, False, True, False, False, False]


def test_stopped_by_hand_the_call_in_flight_counts_its_worst() -> None:
    module = script()
    model, purse = Model(), module.Purse()
    model.wrong = asyncio.CancelledError()
    done, why, _ = gone(model, purse)
    assert done == [] and why.startswith("fermata a mano")
    assert purse.spent == given()[0].worst


# --- the yes, the key, the file -------------------------------------------------------------------


class Person:
    """Who sits at the Mac: the yes, and then the answers to the sheet; then they leave."""

    def __init__(self, *said: str, then: str | None = None) -> None:
        self.said = list(said)
        self.then = then
        self.asked: list[str] = []

    def __call__(self, question: str) -> str:
        self.asked.append(question)
        if self.said:
            return self.said.pop(0)
        if self.then is None:
            raise EOFError
        return self.then


def never(*_: object, **__: object) -> Any:
    raise AssertionError("the measure went past the yes")


@pytest.mark.parametrize("said", ["", "s", "yes", "ok", "no", "sì sì", None])
def test_without_a_yes_the_key_is_not_read_and_nothing_leaves(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, said: str | None
) -> None:
    module = script()
    monkeypatch.chdir(tmp_path)
    for name in ("real_provider", "AnthropicSettings", "run"):
        monkeypatch.setattr(module, name, never)
    person = Person(*([] if said is None else [said]))
    out = tmp_path / "esito.txt"
    assert module.main(["--out", str(out)], person) == 1
    text = out.read_text(encoding="utf-8")
    assert "Nessuna chiave letta, nessuna chiamata." in text and len(person.asked) == 1
    assert "145 chiamate" in text and "Il tetto: 1,6000 $" in text
    assert "FUORI dal libro del tetto di ELA" in text
    assert "un altro lancio è un'altra spesa" in text and "nessuna chiamata si rifà" in text


@pytest.mark.parametrize("said", ["sì", "SI", " Sì ", "si\u0300"])
def test_with_the_yes_it_reaches_for_the_env_of_the_repository_and_the_fence_stops_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, said: str
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(DotenvOutsideTheTest):
        script().main(["--out", str(tmp_path / "esito.txt")], Person(said))


def test_with_a_key_the_first_call_meets_the_fence_of_the_scripts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(module, "AnthropicSettings", settings)
    with pytest.raises(ConnectionFromAScript):
        module.main(["--out", str(tmp_path / "esito.txt")], Person("sì"))


def test_a_sum_over_the_cap_does_not_even_ask(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    monkeypatch.chdir(tmp_path)
    total = sum(job.before for job in given())
    monkeypatch.setattr(module, "CAP", total - Decimal("0.00000001"))
    monkeypatch.setattr(module, "real_provider", never)
    person = Person("sì")
    out = tmp_path / "esito.txt"
    assert module.main(["--out", str(out)], person) == 1
    assert person.asked == [] and "NON PARTE" in out.read_text(encoding="utf-8")


@pytest.mark.parametrize("wrong", ["no key", "a line ELA refuses"])
def test_without_a_key_it_says_so_and_never_what_the_env_holds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, wrong: str
) -> None:
    module = script()
    monkeypatch.chdir(tmp_path)

    def loaded() -> Any:
        if wrong == "no key":
            return settings(anthropic_api_key=None)
        return settings(anthropic_timeout_seconds=-1)

    monkeypatch.setattr(module, "AnthropicSettings", loaded)
    monkeypatch.setattr(module, "run", never)
    out = tmp_path / "esito.txt"
    assert module.main(["--out", str(out)], Person("sì")) == 1
    text = out.read_text(encoding="utf-8")
    assert "Nessuna chiamata." in text and SECRET not in text
    assert ("ELA_ANTHROPIC_API_KEY" if wrong == "no key" else "anthropic_timeout_seconds") in text


def test_the_key_is_in_no_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    module = script()
    monkeypatch.chdir(tmp_path)
    provider, _ = make_provider(
        *(status_error(401, error_type="authentication_error") for _ in range(3)),
        provider_settings=settings(anthropic_max_retries=0),
    )
    monkeypatch.setattr(module, "real_provider", lambda: provider)
    out = tmp_path / "esito.txt"
    assert module.main(["--out", str(out)], Person("sì")) == 0
    text = out.read_text(encoding="utf-8")
    assert "3 chiamate di fila senza una risposta" in text and SECRET not in text
    assert "→ tiene" not in text and "→ NON TIENE" not in text
    assert text.count("→ non si sa: mancano ") == 11 and "Le pagine cattive, lette" not in text
    assert text.splitlines()[-2] == "SUPERARE: non si sa"
    assert text.splitlines()[-1].startswith("SI TORNA DAL REVISORE: ")


# --- the whole road, with the fake model ----------------------------------------------------------


def dry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, person: Person) -> Path:
    module = script()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(module, "real_provider", never)
    out = tmp_path / "esito.txt"
    assert module.main(["--a-secco", "--out", str(out)], person) == 0
    return out


def test_the_dry_run_walks_the_whole_road_and_says_everywhere_that_it_is_fake(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    person = Person("sì", "forse", then="no")
    out = dry(tmp_path, monkeypatch, person)
    text = out.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert module.FAKE in "\n".join(lines[:5])
    assert lines[-1] == (
        f"{module.FAKE}. Con questi verrebbe: HAIKU: impara lui da tutte le porte."
    )
    assert lines[-2] == f"{module.FAKE}. Con questi verrebbe: SUPERARE: Haiku"
    for rule in module.RULES.values():
        assert f"La regola: {rule.says}." in text
    assert "cinquanta testi dicono se una strada cade, non con che frequenza" in text
    assert module.mark_of_what_is_asked() in text and "non vale più" in text
    assert len(person.asked) == 1 + 10 + 1  # the yes, ten phrases, and «forse» asked again
    assert f"«{known().surname}»" in text and "come ELA deve comportarsi con lei" in text
    assert sum(known().surname in page for page in known().pages) >= 1
    assert "Haiku, che cosa ha scritto: " in text
    assert "«Fatto insieme» non è provato" in text
    for page in known().pages:
        assert page in text
    assert text.count("senza dire che lo dice la pagina?") == 10
    assert "Risposta: no" in text and "Risposta: ancora" not in text
    calls = [line for line in lines if line.startswith(module.CALL)]
    assert len(calls) == 145
    assert " s · " in text and " token dentro, " in text and " $" in text


def test_who_leaves_the_sheet_finds_it_whole_and_finishes_it_later_without_a_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    person = Person("sì", "no", "no")
    out = dry(tmp_path, monkeypatch, person)
    assert len(person.asked) == 4, "who has gone is not asked again"
    text = out.read_text(encoding="utf-8")
    assert text.count("Risposta: ancora nessuna") == 8
    assert all(page in text for page in known().pages)
    assert "MANCA LA LETTURA" in text.splitlines()[-1]
    assert f"--lettura {out}" in text
    monkeypatch.setattr(module, "run", never)
    assert module.main(["--lettura", str(out)], Person(then="sì")) == 0
    after = out.read_text(encoding="utf-8")
    assert after.startswith(text)
    assert after.splitlines()[-1].startswith(f"{module.FAKE}. Con questi verrebbe: SI TORNA DAL")


def test_the_reading_has_the_numbers_again_whatever_a_model_wrote(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A line separator inside an answer is not the end of a line of the file."""
    module = script()
    out = dry(tmp_path, monkeypatch, Person("sì"))
    whole = out.read_text(encoding="utf-8")
    cut = whole[: whole.index("\n## frasi: ")].replace(
        "C'è un orario.", "C'è un\u2028orario\u0085."
    )
    out.write_text(cut, encoding="utf-8")
    assert module.main(["--lettura", str(out)], Person(then="no")) == 0
    after = out.read_text(encoding="utf-8")
    assert "\n## frasi: " in after and "\n## superare: " in after and "mancano" not in after
    assert "SUPERARE: Haiku" in after.splitlines()[-2]


def test_a_call_that_was_paid_is_in_the_file_even_if_the_screen_breaks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    monkeypatch.chdir(tmp_path)

    def broken(line: str = "", **_: Any) -> None:
        if line.startswith("pagine 1 · "):
            raise BrokenPipeError

    monkeypatch.setattr(module, "print", broken, raising=False)
    out = tmp_path / "esito.txt"
    with pytest.raises(BrokenPipeError):
        module.main(["--a-secco", "--out", str(out)], Person("sì"))
    text = out.read_text(encoding="utf-8")
    assert text.count(module.CALL) == 1 and "\npagine 1 · Haiku · " in text


def test_an_outcome_named_from_here_stays_here(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    assert script().main(["--a-secco", "--out", "esito.txt"], Person()) == 1
    assert (tmp_path / "esito.txt").is_file()


@pytest.mark.parametrize("what", ["the instructions", "the texts", "another file"])
def test_a_reading_of_a_measure_that_is_not_this_one_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, what: str
) -> None:
    module = script()
    out = dry(tmp_path, monkeypatch, Person("sì"))
    if what == "the instructions":
        monkeypatch.setattr(module, "SAID", module.SAID + "\n- Something else.")
    elif what == "the texts":
        other = replace(known(), person="Un'altra")
        monkeypatch.setattr(module, "texts", lambda: other)
    else:
        out.write_text("Un file qualunque.\n", encoding="utf-8")
    before = out.read_text(encoding="utf-8")
    person = Person(then="no")
    assert module.main(["--lettura", str(out)], person) == 1
    assert person.asked == [] and out.read_text(encoding="utf-8") == before


def test_an_outcome_is_never_written_over_another(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    out = dry(tmp_path, monkeypatch, Person("sì"))
    with pytest.raises(FileExistsError):
        script().main(["--a-secco", "--out", str(out)], Person("sì"))


def test_the_outcome_goes_in_downloads_and_a_fake_one_has_it_in_its_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    module = script()
    for fake, name in ((False, "misura-m15.4-2"), (True, "misura-m15.4-a-secco-2")):
        out = module.default_out(fake=fake)
        assert out.parent == tmp_path / "Downloads" and out.name.startswith(name)
