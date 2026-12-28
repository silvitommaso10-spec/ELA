"""ADR 0069 — the discipline of the suite (M9.5) — held to the tree.

It is accepted with no proof by hand of its own (decision 112 of the last review of the branch);
the ADRs it revises say so on their state lines; and **the dated debt it writes**, the
waits no list knew, charged to M9.8, had the smallest defence there is, in the form of ADR 0035 §7:
each of the twenty-two waits was still in its function. **Turned round by M9.8** (ADR 0094 §1): none
of them is there any more, and one that came back would be seen. The other three things of that
debt, and the debt of the cost (§4), changed hands: ADR 0094 §3 and §4, charged to M9.12.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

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
    "| 2026-12-28 | di M9.12 | **aperto** |",
    "| ADR 0094 §4 — il debito di ADR 0069 §5, ridichiarato — la regola, le letture dell'uscita e "
    "il criterio per tutta la suite | 2026-12-28 | di M9.12 | **aperto** |",
    "| ADR 0069 §4 — il debito di ADR 0063 §12, ridichiarato — la parte di M13.9 senza binario, "
    "sopra la soglia | 2026-11-17 | di M9.8 | ridichiarato in ADR 0094 §3 |",
    "| ADR 0069 §5 — le attese che nessun elenco conosceva | 2026-11-17 | di M9.8 "
    "| ridichiarato in ADR 0094 §4 |",
)
"""What STATO says of the four: the two new ones open and of M9.12, the two old ones changed hands.
**«Saldato» would be false of ADR 0069 §5**, and a payment is the last word in STATO: twenty-two
waits are paid, and three things of that debt are not."""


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


def test_stato_says_the_two_new_debts_open_and_the_two_old_ones_changed_hands() -> None:
    stato = (ROOT / "docs" / "STATO.md").read_text(encoding="utf-8")

    assert [row for row in ROWS_OF_STATO if row not in stato] == []


def test_the_adr_that_pays_marks_the_one_adr_it_revises_and_no_other() -> None:
    listed = revised_by_the_list(THE_PAYER.read_text(encoding="utf-8"))

    assert listed == {"0069"}
    assert listed == revised_by_their_state(ITS_MARK, THE_PAYER)


WAITS_OF_M9_8 = (
    (
        "tests/api/test_server.py",
        "test_a_signal_that_arrives_while_the_loop_sleeps_wakes_it",
        "threading.Timer(0.05, send)",
    ),
    (
        "tests/api/test_server.py",
        "test_a_signal_the_system_hands_to_another_thread_wakes_the_loop_too",
        "threading.Timer(0.05, send)",
    ),
    (
        "tests/composition/test_account_wiring.py",
        "test_a_browser_that_fails_does_not_end_the_close_while_the_other_is_still_settling",
        "timeout=0.5",
    ),
    ("tests/docs/test_prova_m13_10.py", "walked", "time.sleep(0.5)"),
    (
        "tests/infrastructure/machine/test_account_browser.py",
        "test_a_window_that_does_not_close_is_killed_at_the_grace_and_never_left_on_the_folder",
        "asyncio.sleep(0.2)",
    ),
    (
        "tests/infrastructure/machine/test_account_login.py",
        "test_a_page_that_is_still_arriving_is_waited_for_before_it_is_asked_about",
        "call_later(0.2, web.rest.set)",
    ),
    (
        "tests/infrastructure/machine/test_account_window.py",
        "test_a_window_that_does_not_quit_when_told_is_killed_only_once_the_grace_is_over",
        "asyncio.sleep(0.3)",
    ),
    (
        "tests/infrastructure/machine/test_account_window.py",
        "test_the_window_is_told_once_however_many_ask",
        "asyncio.sleep(0.2)",
    ),
    (
        "tests/infrastructure/machine/test_account_window.py",
        "test_a_window_the_command_told_is_not_told_again_by_ela_s_stop",
        "asyncio.sleep(0.2)",
    ),
    (
        "tests/infrastructure/machine/test_account_window.py",
        "test_a_browser_that_dropped_its_lock_and_stays_is_still_the_one_that_was_told",
        "asyncio.sleep(0.2)",
    ),
    (
        "tests/infrastructure/machine/test_account_window.py",
        "test_a_browser_ela_did_not_start_is_not_killed_while_the_grace_lasts",
        "asyncio.sleep(0.4)",
    ),
    (
        "tests/infrastructure/machine/test_account_window.py",
        "test_a_browser_ela_did_not_start_is_told_once_too",
        "asyncio.sleep(0.2)",
    ),
    (
        "tests/infrastructure/machine/test_account_window.py",
        "test_a_stop_during_the_grace_of_a_browser_ela_did_not_start_kills_nobody",
        "asyncio.sleep(0.2)",
    ),
    ("tests/infrastructure/machine/test_browser.py", "appeared", "call_later(0.3, runs_out)"),
    (
        "tests/infrastructure/machine/test_launcher.py",
        "test_a_cancelled_run_kills_the_group_and_goes_away",
        "asyncio.sleep(1.5)",
    ),
    (
        "tests/infrastructure/machine/test_nothing_left_behind.py",
        "test_a_child_that_ends_a_moment_later_is_collected_once_it_has_ended",
        '"0.3"',
    ),
    (
        "tests/infrastructure/machine/test_task_pages.py",
        "test_a_held_page_outlives_the_look_and_the_deadline_of_a_page_nobody_looks_at",
        "asyncio.sleep(0.1)",
    ),
    (
        "tests/infrastructure/machine/test_task_pages.py",
        "test_what_the_gate_refused_while_the_page_waited_is_said_once_and_is_not_the_step_s",
        "300)",
    ),
    (
        "tests/infrastructure/machine/test_task_pages.py",
        "test_the_end_of_the_task_closes_the_page_and_leaves_no_process",
        "asyncio.sleep(0.05)",
    ),
    ("tests/infrastructure/machine/test_the_files_of_a_page.py", "<module>", "}, 4000)"),
    ("tests/node/support.py", "_run", "asyncio.sleep(self._delay)"),
    (
        "tests/tools/test_vault.py",
        "test_whatever_arrives_while_the_vault_is_closing_waits_for_the_closing_to_be_over",
        "asyncio.sleep(0.2)",
    ),
)
"""Each wait of the census outside ADR 0041 §5 — the file, the function, what it **waited** by — as
the census found them on 2026-11-14 at ``8220b20``: until M9.8 (ADR 0094 §1) the verdict of each was
decided by that duration. ``<module>`` is a page of the test, written at the top of its file."""

THE_PAGE = WAITS_OF_M9_8[19]
"""The one whose words are still there: the four seconds are the site's, and the script of the page
is the one of the site. What was the test's is the clock they were counted by."""
STOPS_THE_CLOCK = (
    "test_a_page_that_uploads_when_the_file_is_given_and_shows_its_text_for_four_seconds",
    "clock.pause_at(",
)
"""Where the clock of that page is the test's: the function, and how it stops it."""


def where(source: str, function: str) -> str:
    """The source of ``function`` in a module — every function of that name —, or the module."""
    if function == "<module>":
        return source
    found = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == function
    ]
    return "\n".join(ast.get_source_segment(source, node) or "" for node in found)


def gone(sources: dict[str, str]) -> list[tuple[str, str, str]]:
    """The waits of the list that are no longer in their function."""
    return [
        (path, function, wait)
        for path, function, wait in WAITS_OF_M9_8
        if wait not in where(sources[path], function)
    ]


def of_today() -> dict[str, str]:
    return {path: (ROOT / path).read_text(encoding="utf-8") for path, _, _ in WAITS_OF_M9_8}


def test_the_waits_no_list_knew_wait_for_an_event() -> None:
    """ADR 0069 §5, turned round by M9.8 (ADR 0094 §1): the smallest defence of a payment.
    Twenty-one are gone from their functions — **which are still there by their names**: a test
    renamed or taken away is not a wait repaired —, and of the twenty-second the page is the same,
    on a clock the test stops before the gesture."""
    sources = of_today()

    assert len({(path, function) for path, function, _ in WAITS_OF_M9_8}) == 22
    assert [one for one in WAITS_OF_M9_8 if not where(sources[one[0]], one[1])] == []
    assert gone(sources) == [one for one in WAITS_OF_M9_8 if one != THE_PAGE]
    function, stops = STOPS_THE_CLOCK
    assert stops in where(sources[THE_PAGE[0]], function)


def test_a_wait_that_came_back_is_seen() -> None:
    """The negative case: the duration of one function, written into it again."""
    path, function, wait = WAITS_OF_M9_8[-1]
    sources = of_today()
    assert (path, function, wait) in gone(sources)
    sources[path] += f"\n\nasync def {function}() -> None:\n    await {wait}\n"

    assert (path, function, wait) not in gone(sources)
