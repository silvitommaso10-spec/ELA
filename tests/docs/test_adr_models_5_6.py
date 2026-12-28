"""ADR 0086 (M14.8): Opus 5.6 and Sonnet 5.6 in the place of the two 5.5, held to the code.

The price list, the profiles, the default, the date and the column ``effort`` are read by
``test_adr_provider``, which reads them from this ADR since M14.8; the day the re-reading is due by
is derived by ``tests/composition/test_policy_wiring.py``. This file holds what is only this ADR's:
the table of today's worst cases — one row for every model of the list and for each of the two
outputs, and the numbers the function gives —, the other amounts it writes, the refusal it quotes of
the composition, what it says of the provider's policy next to ADR 0063 §6, the ADRs it revises and
their marks, and the dated notes where a row of theirs is no longer the one read.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest

from ela.composition import ConfigurationError
from ela.composition.routes import every_route_names_a_model
from ela.executive.planner import PLANNING_OUTPUT_TOKENS, PLANNING_TASK_TYPE
from ela.providers.anthropic.models import MODELS, OPUS_5_6, SONNET_5_6
from ela.providers.anthropic.pricing import PRICES, worst_cost
from ela.providers.anthropic.settings import DEFAULT_MAX_OUTPUT_TOKENS
from ela.routing import DEFAULT_ROUTES, Route, RoutePolicy
from tests.domain.examples import OPUS_5_5_ID, SONNET_5_5_ID

ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = ROOT / "docs" / "adr"
ADR_PATH = ADR_DIR / "0086-opus-5-6-and-sonnet-5-6.md"
INDEX_ROW = re.compile(
    r"^\| \[0086\]\(0086-opus-5-6-and-sonnet-5-6\.md\) \| (.+?) \| (.+?) \|$", re.MULTILINE
)
WORST_ROW = re.compile(r"^\| `([\w.-]+)` \| (\d+) \| ([\d,]+) \$ \|$", re.MULTILINE)
"""A row of §2: the model as its id — no dictionary of names by hand —, an output, a cost."""
OUTPUTS = (4096, 8192)
"""The default output, and the output of the long plan of the guide's section 23."""
REVISED_MARK = "**Rivista da ADR 0086 (M14.8)**"
REVISED_ROW = re.compile(r"^- \*\*ADR (\d{4})\b")
NOTE = "*Dal 2026-12-28 (M14.8"


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def status_of(text: str) -> str:
    return text.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


def section(text: str, number: int) -> str:
    return text.split(f"\n### {number}.", 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]


def comma(amount: Decimal) -> str:
    """An amount as the ADRs write it: a comma, and no zeros at the end."""
    return f"{amount.normalize():f}".replace(".", ",")


def worst_rows(text: str) -> set[tuple[str, int]]:
    return {(model, int(output)) for model, output, _ in WORST_ROW.findall(section(text, 2))}


def every_model_at_both_outputs() -> set[tuple[str, int]]:
    return {(model, output) for model in MODELS for output in OUTPUTS}


# ----------------------------------------------------------------------------------------
# §2, §3 — today's worst cases, and the amounts written in words
# ----------------------------------------------------------------------------------------


def test_today_s_worst_cases_have_a_row_for_every_model_and_both_outputs() -> None:
    """No filter «if the model is still there» (M14.6b, decision 4): a row of a model that is not in
    the list is a red, and so is a model without its row."""
    assert worst_rows(adr_text()) == every_model_at_both_outputs()


def test_a_row_of_a_model_that_left_or_a_model_without_its_row_is_found() -> None:
    text = adr_text()
    last = "| `claude-haiku-5-5` | 8192 | 0,516384 $ |"
    gone = text.replace(last, f"{last}\n| `{OPUS_5_5_ID}` | 4096 | 4,065536 $ |", 1)
    missing = text.replace("| `claude-sonnet-5-6` | 8192 | 2,065536 $ |\n", "", 1)

    assert worst_rows(gone) - every_model_at_both_outputs() == {(OPUS_5_5_ID, 4096)}
    assert every_model_at_both_outputs() - worst_rows(missing) == {(SONNET_5_6, 8192)}


def test_each_worst_case_is_the_function_s() -> None:
    """The numbers are computed by ``worst_cost``, never by hand."""
    for model, output, amount in WORST_ROW.findall(section(adr_text(), 2)):
        expected = Decimal(amount.replace(",", "."))
        assert worst_cost(MODELS[model], output_tokens=int(output)) == expected, (model, output)


def test_the_amounts_are_those_of_the_two_5_5_to_the_cent() -> None:
    """Criterion 7: the same table as ADR 0067 §2, with two names changed and no amount."""
    before = (ADR_DIR / "0067-three-models.md").read_text(encoding="utf-8")
    renamed = section(before, 2).replace(OPUS_5_5_ID, OPUS_5_6).replace(SONNET_5_5_ID, SONNET_5_6)

    assert WORST_ROW.findall(section(adr_text(), 2)) == WORST_ROW.findall(renamed)


def test_the_amounts_it_writes_in_words_are_the_code_s() -> None:
    planning = worst_cost(MODELS[OPUS_5_6], output_tokens=PLANNING_OUTPUT_TOKENS)
    assert f"token d'uscita (ADR 0058 §2), prenota ancora **{comma(planning)} $**" in section(
        adr_text(), 2
    )
    assert f"con i suoi {PLANNING_OUTPUT_TOKENS} token" in section(adr_text(), 2)

    chosen = " ".join(section(adr_text(), 3).split())
    expired = worst_cost(MODELS[SONNET_5_6], output_tokens=DEFAULT_MAX_OUTPUT_TOKENS)
    assert f"una chiamata di Sonnet scaduta lascia {comma(expired)} $ prenotati nel mese" in chosen
    all_out = PRICES[SONNET_5_6].output * DEFAULT_MAX_OUTPUT_TOKENS / 1_000_000
    assert f"con {DEFAULT_MAX_OUTPUT_TOKENS} token d'uscita al massimo di {comma(all_out)} $" in (
        chosen
    )


# ----------------------------------------------------------------------------------------
# §4, §5 — the refusal it quotes, and the provider's policy
# ----------------------------------------------------------------------------------------


def test_the_startup_refusal_it_quotes_is_the_composition_s() -> None:
    pinned = Route(providers=("anthropic",), profile=OPUS_5_5_ID)
    quoted = "\n".join(
        line.removeprefix("> ")
        for line in section(adr_text(), 4).splitlines()
        if line.startswith("> ")
    )

    with pytest.raises(ConfigurationError) as stopped:
        every_route_names_a_model(RoutePolicy({**DEFAULT_ROUTES, PLANNING_TASK_TYPE: pinned}))

    assert " ".join(quoted.split()) == str(stopped.value)


def test_the_policy_was_read_again_the_day_of_the_price_list_for_the_new_models() -> None:
    """ADR 0063 §6 wants the provider's policy read again by whoever changes the model of a route:
    the note of that day is there, with the three articles, and says which model is «covered»."""
    accounts = (ADR_DIR / "0063-browser-with-your-accounts.md").read_text(encoding="utf-8")
    day = re.search(r"\*\*Listino verificato il:\*\* ([\d-]+)", adr_text())
    assert day is not None
    note = section(accounts, 6).split(f"***Riletta il {day.group(1)}***", 1)[1]
    note = note.split("**La frase sull'addestramento non sta più dove", 1)[0]

    for article in ("7996866", "15425996", "7996868"):
        assert f"`privacy.claude.com/en/articles/{article}`" in note, article
    assert "**Opus 5.6 è «covered», Sonnet 5.6 e Haiku 5.5 no**" in note
    assert "la pagina nomina Claude Opus 5.6" in " ".join(section(adr_text(), 5).split())


# ----------------------------------------------------------------------------------------
# The state, the revised rows, the dated notes
# ----------------------------------------------------------------------------------------


def test_it_is_proposed_until_the_proof_of_its_section_has_passed() -> None:
    (row,) = INDEX_ROW.findall((ADR_DIR / "README.md").read_text(encoding="utf-8"))
    said = " ".join(status_of(adr_text()).split())

    assert row[1] == "Proposta"
    assert said.startswith("Proposta il **2026-12-28**")
    assert "la prova a mano della sezione 39 di `docs/GETTING_STARTED.md`" in said


def revised_by_the_list() -> set[str]:
    """The numbers of the ADRs the list «Righe riviste» of this ADR names, one bullet each."""
    block = adr_text().split("## Conseguenze", 1)[1].split("**Righe riviste**", 1)[1]
    rows = block.split("\n\n", 2)[1]
    return {match.group(1) for line in rows.splitlines() if (match := REVISED_ROW.match(line))}


def written() -> dict[str, str]:
    return {
        path.name[:4]: path.read_text(encoding="utf-8")
        for path in ADR_DIR.glob("[0-9]*.md")
        if path != ADR_PATH
    }


def revised_by_their_state(texts: dict[str, str]) -> set[str]:
    return {number for number, text in texts.items() if REVISED_MARK in status_of(text)}


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    """ADR 0063 is not among them: its note is a re-reading's, which leaves no mark. ADR 0061 is
    not either: since M14.6b it points to ADR 0067, which points here."""
    listed = revised_by_the_list()

    assert listed == {"0020", "0057", "0058", "0067"}
    assert listed == revised_by_their_state(written())


def test_a_revised_adr_that_does_not_say_so_is_found() -> None:
    texts, listed = written(), revised_by_the_list()
    silent = min(listed)
    texts[silent] = texts[silent].replace(REVISED_MARK, "", 1)

    assert revised_by_their_state(texts) == listed - {silent}


def test_each_mark_names_a_section_of_this_adr_that_is_there() -> None:
    sections = set(re.findall(r"^### (\d+)\. ", adr_text(), re.MULTILINE))
    for number in revised_by_the_list():
        said = " ".join(status_of(written()[number]).split(REVISED_MARK, 1)[1].split())
        named = set(re.findall(r"ADR 0086 §(\d+)", said))
        assert named and named <= sections, number


def test_a_dated_note_stands_where_a_row_is_no_longer_the_one_read() -> None:
    texts = written()
    for number, where in (("0020", (4, 5)), ("0057", (3,)), ("0058", (2,)), ("0067", (1, 2, 4))):
        for at in where:
            assert NOTE in section(texts[number], at), (number, at)
