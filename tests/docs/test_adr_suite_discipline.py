"""ADR 0069 — the discipline of the suite (M9.5) — held to the tree.

It is accepted with no proof by hand of its own (decision 112 of the last review of the branch);
the ADRs it revises say so on their state lines; and **the dated debt it writes**, the
waits no list knew, charged to M9.8, had the smallest defence there is, in the form of ADR 0035 §7:
each of the twenty-two waits was still in its function. **Turned round by M9.8** (ADR 0094 §1): none
of them was there any more. The other three things of that debt, and the debt of the cost (§4),
changed hands: ADR 0094 §3 and §4, charged to M9.12. **Since M9.12** the list of the twenty-two is
gone, and the rule of ``tests/passing_time.py`` has its place (ADR 0097 §4).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs" / "adr"
ADR_PATH = ADRS / "0069-suite-discipline.md"
REVISED_MARK = "**Rivista da ADR 0069 (M9.5)**"
REVISED_ROW = re.compile(r"^- \*\*ADR (\d{4})\b")
THE_DEBT = "### 5. Un debito datato: le attese che nessun elenco conosceva"
CHARGED_TO = "**Debito a carico di M9.8**, dichiarato il **2026-11-17**"

THE_PAYER = ADRS / "0094-the-tests-wait-for-an-event.md"
"""The ADR of M9.8: what became of the two debts charged to it."""
ITS_MARK = "**Rivista da ADR 0094 (M9.8)**"
PAID = "### 1. Le ventidue attese di ADR 0069 §5, pagate: ognuna aspetta un evento"
CHANGED_HANDS = (
    "### 3. Un debito datato: il debito di ADR 0069 §4, ridichiarato — il costo dei test di M13.9",
    "### 4. Un debito datato: il debito di ADR 0069 §5, ridichiarato — la regola, le letture "
    "dell'uscita e il criterio per tutta la suite",
)
NOW_CHARGED_TO = "**Debito a carico di M9.12**, dichiarato il **2026-12-28**"
ROWS_OF_STATO = (
    "| ADR 0094 §3 — il debito di ADR 0069 §4, ridichiarato — il costo dei test di M13.9 "
    "| 2026-12-28 | di M9.12 | saldato da ADR 0097 §5 |",
    "| ADR 0094 §4 — il debito di ADR 0069 §5, ridichiarato — la regola, le letture dell'uscita e "
    "il criterio per tutta la suite | 2026-12-28 | di M9.12 | saldato da ADR 0097 §4 |",
    "| ADR 0069 §4 — il debito di ADR 0063 §12, ridichiarato — la parte di M13.9 senza binario, "
    "sopra la soglia | 2026-11-17 | di M9.8 | ridichiarato in ADR 0094 §3 |",
    "| ADR 0069 §5 — le attese che nessun elenco conosceva | 2026-11-17 | di M9.8 "
    "| ridichiarato in ADR 0094 §4 |",
)
"""What STATO says of the four: the two of ADR 0094 are paid by ADR 0097, and the two old ones
changed hands. **«Saldato» would be false of ADR 0069 §5**, and a payment is the last word in STATO:
M9.8 paid twenty-two waits of that debt, and its other three things are paid as ADR 0094 §4."""

WHO_PAYS_THEM = ADRS / "0097-no-time-passes-in-silence.md"
"""The ADR of M9.12: the rule, and the payment of the two debts that ADR 0094 left it."""
ITS_MARK_TOO = "**Rivista da ADR 0097 (M9.12)**"


def status_of(text: str) -> str:
    return text.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


def revised_by_the_list(text: str) -> set[str]:
    """The numbers of the ADRs the list «Righe riviste» of an ADR names, one bullet each."""
    block = text.split("## Conseguenze", 1)[1].split("**Righe riviste**", 1)[1]
    rows = block.split("\n\n", 2)[1]
    return {match.group(1) for line in rows.splitlines() if (match := REVISED_ROW.match(line))}


def revised_by_their_state(mark: str, exclude: Path) -> set[str]:
    return {
        path.name[:4]
        for path in ADRS.glob("[0-9]*.md")
        if path != exclude and mark in status_of(path.read_text(encoding="utf-8"))
    }


def test_it_is_accepted_without_a_proof_by_hand_of_its_own_and_says_why() -> None:
    """Decision 112 of the last review of M9.5: accepted with a commit of its own, after the commit
    of decisions 108–110, and with no proof by hand of its own — M9.5 does not touch what ELA
    installs and serves. The state says so, with the run of the CI green on the three jobs."""
    said = " ".join(status_of(ADR_PATH.read_text(encoding="utf-8")).split())

    assert said.startswith("**Accettata** il **2026-11-17**")
    assert "**Nessuna prova a mano sua**" in said
    assert "`src/` e `apps/`" in said
    assert "giro 44077076515" in said and "`7db60f6`" in said


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    listed = revised_by_the_list(ADR_PATH.read_text(encoding="utf-8"))

    assert listed == {"0052", "0063"}
    assert listed == revised_by_their_state(REVISED_MARK, ADR_PATH)


def test_each_mark_names_a_section_of_this_adr_that_is_there() -> None:
    text = ADR_PATH.read_text(encoding="utf-8")
    sections = set(re.findall(r"^### (\d+)\. ", text, re.MULTILINE))
    for number in revised_by_the_list(text):
        said = status_of((next(ADRS.glob(f"{number}-*.md"))).read_text(encoding="utf-8"))
        named = set(re.findall(r"ADR 0069 §(\d+)", said.split(REVISED_MARK, 1)[1]))
        assert named and named <= sections, number


def test_the_debt_of_m9_8_is_dated_charged_and_its_milestone_is_registered() -> None:
    """Turned round by M9.8 (ADR 0094). The section of ADR 0069 stays as it was accepted; the
    twenty-two are paid in ADR 0094 §1, and what M9.8 did not pay is in two dated debts of the same
    ADR, charged to M9.12, whose milestone is registered and names them."""
    section = ADR_PATH.read_text(encoding="utf-8").split(THE_DEBT, 1)[1].split("\n### ", 1)[0]
    payer = (ROOT / "docs" / "milestones" / "M9.8.md").read_text(encoding="utf-8")
    heir = (ROOT / "docs" / "milestones" / "M9.12.md").read_text(encoding="utf-8")

    assert CHARGED_TO in section
    assert "ADR 0069 §5" in payer and "ADR 0094" in payer
    text = THE_PAYER.read_text(encoding="utf-8")
    assert PAID in text
    for heading in CHANGED_HANDS:
        assert NOW_CHARGED_TO in text.split(heading, 1)[1].split("\n### ", 1)[0], heading
    assert "ADR 0069 §3, §4 e §5" in heir and "ADR 0094" in heir


def test_stato_says_who_paid_the_two_debts_and_that_the_two_old_ones_changed_hands() -> None:
    stato = (ROOT / "docs" / "STATO.md").read_text(encoding="utf-8")

    assert [row for row in ROWS_OF_STATO if row not in stato] == []


def test_the_adr_that_pays_marks_the_one_adr_it_revises_and_no_other() -> None:
    listed = revised_by_the_list(THE_PAYER.read_text(encoding="utf-8"))

    assert listed == {"0069"}
    assert listed == revised_by_their_state(ITS_MARK, THE_PAYER)


def test_the_adr_of_the_rule_marks_the_two_it_revises_and_names_sections_it_has() -> None:
    text = WHO_PAYS_THEM.read_text(encoding="utf-8")
    listed = revised_by_the_list(text)
    sections = set(re.findall(r"^### (\d+)\. ", text, re.MULTILINE))

    assert listed == {"0069", "0094"}
    assert listed == revised_by_their_state(ITS_MARK_TOO, WHO_PAYS_THEM)
    for number in listed:
        said = status_of((next(ADRS.glob(f"{number}-*.md"))).read_text(encoding="utf-8"))
        named = re.findall(r"§(\d+)", " ".join(re.findall(r"\(ADR 0097[^)]*\)", said)))
        assert named and set(named) <= sections, number


THE_PAGE = (
    "tests/infrastructure/machine/test_the_files_of_a_page.py",
    "test_a_page_that_uploads_when_the_file_is_given_and_shows_its_text_for_four_seconds",
)
"""The one of the twenty-two whose duration is still there: the four seconds are the site's, and the
script of the page is the one of the site. What was the test's is the clock they were counted by."""


def stops_its_clock(source: str, function: str) -> bool:
    """Whether ``function`` is in the module, and stops the clock of its page."""
    return any(
        isinstance(node, ast.AsyncFunctionDef)
        and node.name == function
        and "clock.pause_at(" in ast.unparse(node)
        for node in ast.parse(source).body
    )


def test_the_four_seconds_of_the_page_are_on_a_clock_the_test_stops() -> None:
    """ADR 0069 §5, as M9.12 leaves it (ADR 0097 §4). The list of the twenty-two waits by hand is
    gone: each of them, as it was written before M9.8, is red for the rule of
    ``tests/passing_time.py``. This is what that rule cannot see: a page that waits says why, and
    on whose clock it waits is not in its text."""
    path, function = THE_PAGE
    assert stops_its_clock((ROOT / path).read_text(encoding="utf-8"), function)


@pytest.mark.parametrize(
    "source",
    [
        "async def page() -> None:\n    await clock.install()\n",
        "async def another() -> None:\n    await clock.pause_at(0)\n",
    ],
    ids=["a clock that runs", "a test that has another name"],
)
def test_a_page_whose_clock_runs_is_seen(source: str) -> None:
    assert not stops_its_clock(source, "page")
