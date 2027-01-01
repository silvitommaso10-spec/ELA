"""ADR 0063 against the code (M13.9): the browser with your accounts, and the session's cover.

The ADR is written with the implementation, a section at a time; what this file holds to the code
grows with it. Today: the totals of today, which this ADR is the last to change.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from ela.api.security import Kind
from ela.composition.system import SIGNING_IN
from ela.permissions import (
    BROWSER_ACT_AS_YOU,
    BROWSER_GUIDED_AS_YOU,
    BROWSER_LOGIN,
    BROWSER_READ_AS_YOU,
    production_catalogue,
)
from ela.ports import PROFILE_PROCESS, PROFILE_WINDOW, AccountBrowser
from ela.testing.fakes import FakeAccountBrowser, FakeAuditLog
from ela.tools.account import (
    AccountActTool,
    AccountActVerifier,
    AccountReadTool,
    AccountReadVerifier,
    LoginTool,
    LoginVerifier,
)
from ela.tools.base import Perceiving
from ela.tools.guided import SESSION_AS_YOU, BrowserGuidedTool, BrowserGuidedVerifier
from tests.architecture.rules import RULES
from tests.contracts.protocols import members
from tests.docs.files_additions import added_members as files_members
from tests.docs.guided_ports import (
    PROJECT_PORTS,
    STEPS_PORTS,
    before_the_files,
    ports_without,
)
from tests.docs.node_additions import added_members as node_members
from tests.docs.steps_additions import added_members as steps_members
from tests.docs.steps_additions import rewritten_rows, rewritten_verifier_rows
from tests.docs.test_adr_browser import CODE, TOOL_ROW, VERIFIER_ROW, codes
from tests.docs.test_adr_cli import coded_commands, commands_after_0063
from tests.docs.test_adr_composition import coded_routes, routes_after_0063
from tests.docs.test_adr_placement import _rules_up_to
from tests.docs.test_adr_planner import contracts_up_to
from tests.tools.guided import a_room, a_session

ROOT = Path(__file__).resolve().parents[2]
ADR_PATH = ROOT / "docs" / "adr" / "0063-browser-with-your-accounts.md"


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def conseguenze() -> str:
    return adr_text().split("## Conseguenze", 1)[1]


def test_the_conseguenze_count_the_totals_as_this_adr_saw_them() -> None:
    """The totals of the day ADR 0063 was written. The pin on **today's** totals moved to the ADR
    that changed them — ADR 0064, ``test_adr_boundary.py`` —, as it had moved here from ADR
    0062: the rules are counted up to this ADR's, and no later. *The other totals are the same
    today as then* — M13.4f added a rule and no contract, port, route, command, capability or
    identity —; the day a later ADR changes one of them, its line here takes the form of
    ``test_adr_policies.py``: what there was up to this ADR."""
    text = conseguenze()
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    assert "**sessantanove**" in text
    assert len(_rules_up_to(69)) == 69 <= len(RULES)
    assert set(_rules_up_to(69)) - set(_rules_up_to(66)) == {
        "the-room-s-word-is-the-room-s",
        "a-secret-is-opened-only-by-an-adapter",
        "the-profile-s-folder-is-its-adapter-s",
    }
    assert "**quindici**" in text and len(contracts_up_to(15)) == 15 <= len(contracts)
    assert "**trentacinque**" in text and len(ports_without(STEPS_PORTS | PROJECT_PORTS)) == 35
    assert "**settantadue**" in text and len(coded_routes() - routes_after_0063()) == 72
    assert "**trentanove**" in text.split("i port diventano", 1)[1].split("le rotte", 1)[1]
    assert len(coded_commands() - commands_after_0063()) == 39
    # Eighteen the day this ADR was written: ADR 0066 (M13.13) added the files from the browser.
    assert "**diciotto**" in text and len(before_the_files()) == 18
    assert "**sei**" in text and len(Kind) == 6


def test_the_version_of_the_policy_is_the_one_this_adr_gave_it() -> None:
    """The version of that day, written as it was: since M13.14 the constant is ADR 0068's, and its
    own test asserts it (``tests/docs/test_adr_policies_on_high.py``)."""
    assert "`POLICY_VERSION` diventa `v0.3`" in adr_text()


# ----------------------------------------------------------------------------------------
# §5 — the rows this ADR writes: the tools and the verifiers
# ----------------------------------------------------------------------------------------


def test_the_tool_rows_are_the_running_tools() -> None:
    rows = {
        match.group(1): match.groups()
        for line in adr_text().splitlines()
        if (match := TOOL_ROW.match(line))
    }
    running = {
        BROWSER_READ_AS_YOU: AccountReadTool,
        BROWSER_ACT_AS_YOU: AccountActTool,
        BROWSER_LOGIN: LoginTool,
        BROWSER_GUIDED_AS_YOU: BrowserGuidedTool,
    }

    assert set(rows) == set(running)
    # Where ADR 0065 (M13.10) wrote a row again, that row wins: an accepted ADR is not rewritten.
    rows |= {capability: row for capability, row in rewritten_rows().items() if capability in rows}
    # And the codes ADR 0080 §4 adds (M13.11, the stop): the rows stay as they were written.
    from tests.docs.test_adr_the_page_held_on_a_node import added_codes as added_by_0082
    from tests.docs.test_adr_the_stop_on_a_node import added_codes as added_by_0080
    from tests.docs.test_adr_the_stop_on_a_node import added_numbers

    added = {
        name: added_by_0080().get(name, frozenset()) | added_by_0082().get(name, frozenset())
        for name in {*added_by_0080(), *added_by_0082()}
    }
    for capability, tool in running.items():
        _, class_name, name, idempotent, errors, numbers = rows[capability]
        assert class_name == tool.__name__
        assert name == capability.replace(".", "-").replace("_", "-")
        assert (idempotent == "sì") is tool.idempotent
        assert codes(errors) | added.get(capability, frozenset()) == tool.error_codes
        # And the numbers it adds (354), only for the tools that ask on a node.
        assert codes(numbers) | added_numbers().get(capability, frozenset()) == tool.audit_numbers


def test_the_verifier_rows_are_the_running_verifiers() -> None:
    rows = {
        match.group(1): match.groups()
        for line in adr_text().splitlines()
        if (match := VERIFIER_ROW.match(line)) and match.group(2).endswith("Verifier")
    }
    running = (
        AccountReadVerifier(FakeAccountBrowser(), 30.0),
        AccountActVerifier(FakeAccountBrowser(), 30.0),
        LoginVerifier(FakeAccountBrowser(), 30.0),
        BrowserGuidedVerifier(a_room(), a_session(), FakeAuditLog(), kind=SESSION_AS_YOU),
    )

    assert set(rows) == {verifier.capability_id for verifier in running}
    # Where ADR 0065 (M13.10) wrote a row again, that row wins: an accepted ADR is not rewritten.
    rows |= rewritten_verifier_rows()
    for verifier in running:
        _, class_name, name, conditions, failures = rows[verifier.capability_id]
        assert class_name == type(verifier).__name__
        assert name == verifier.name
        assert codes(conditions) == verifier.conditions
        assert codes(failures) == {
            code for code in verifier.failure_codes if not code.startswith("verification.")
        }


def test_the_port_row_is_the_running_port() -> None:
    """This ADR's row, and what ADR 0065 (M13.10) and ADR 0066 (M13.13) added to it."""
    line = next(line for line in adr_text().splitlines() if line.startswith("| `AccountBrowser` |"))
    here = frozenset(CODE.findall(line.split("|")[4]))
    # And since M13.11, ADR 0075's (rewritten openly on 2026-12-10).
    later = (
        steps_members()["AccountBrowser"]
        | files_members()["AccountBrowser"]
        | node_members()["AccountBrowser"]
    )

    assert not here & later
    assert here | later == frozenset(members(AccountBrowser))


def test_a_tool_row_that_forgets_a_code_is_found() -> None:
    """The negative case of the comparison above: one code less in a row is one code less read."""
    row = next(line for line in adr_text().splitlines() if TOOL_ROW.match(line))
    whole, match = (
        TOOL_ROW.match(row),
        TOOL_ROW.match(row.replace("`browser.profile_busy`, ", "", 1)),
    )

    assert whole is not None and match is not None
    assert "browser.profile_busy" in codes(whole.group(5)) <= AccountReadTool.error_codes
    assert codes(match.group(5)) == codes(whole.group(5)) - {"browser.profile_busy"}


# ----------------------------------------------------------------------------------------
# §6 — the session with the profile
# ----------------------------------------------------------------------------------------


def test_the_session_with_the_profile_is_the_other_kind_and_its_gestures_are_the_profile_s() -> (
    None
):
    """The capability and the gestures of a session are a datum (ADR 0063 §6): the two kinds
    differ in every field that names a browser, and share the tool."""
    from ela.tools.guided import EMPTY_SESSION

    assert (SESSION_AS_YOU.gestures.read, SESSION_AS_YOU.gestures.act) == (
        BROWSER_READ_AS_YOU,
        BROWSER_ACT_AS_YOU,
    )
    assert (EMPTY_SESSION.gestures.read, EMPTY_SESSION.gestures.act) == (
        "browser.read",
        "browser.act",
    )
    assert SESSION_AS_YOU.one_site is True and EMPTY_SESSION.one_site is False
    assert "your own content" in SESSION_AS_YOU.sends and "your own" not in EMPTY_SESSION.sends
    assert SESSION_AS_YOU.instructions.startswith(EMPTY_SESSION.instructions)
    assert "unless the goal asks" in SESSION_AS_YOU.instructions
    covered = production_catalogue().get(BROWSER_GUIDED_AS_YOU).covers
    assert covered is not None and covered.capability_id == SESSION_AS_YOU.gestures.read


# ----------------------------------------------------------------------------------------
# §7 — while the user signs in by hand, ELA neither looks nor listens
# ----------------------------------------------------------------------------------------

NOT_NOW_ROW = re.compile(r"^\| `(perception\.[a-z_]+)` \| `(\w+)` \| `([a-z_.]+)` \| `([^`]+)` \|$")
REASON_ROW = re.compile(r"^\| `(window|process|step)` \| `([^`]+)` \|$")


def test_the_rows_of_the_tools_that_refuse_while_a_hand_is_on_the_profile_are_the_running_ones(
    tmp_path: Path,
) -> None:
    """Every tool of the production registry that can be told «not now», with its code and its
    words — a closed world: a tool that looks or listens and is not in the table is found."""
    from tests.tools.test_registry import _production

    rows = {
        match.group(1): match.groups()[1:]
        for line in adr_text().splitlines()
        if (match := NOT_NOW_ROW.match(line))
    }
    tools, _, _ = _production(tmp_path)
    running = {
        tool.capability_id: (type(tool).__name__, tool.not_now_code, tool.meanwhile)
        for tool in tools.tools()
        if isinstance(tool, Perceiving)
    }

    assert rows == running
    assert set(running) == {
        tool.capability_id
        for tool in tools.tools()
        if str(tool.capability_id).startswith("perception.")
    }, "every capability of perception is one that can be told «not now»"
    for tool in tools.tools():
        if isinstance(tool, Perceiving):
            assert tool.not_now_code in tool.error_codes


def test_the_reasons_of_the_adr_are_the_ones_the_composition_gives() -> None:
    rows = {
        match.group(1): match.group(2)
        for line in adr_text().splitlines()
        if (match := REASON_ROW.match(line))
    }

    assert rows == SIGNING_IN
    assert set(rows) == {PROFILE_WINDOW, PROFILE_PROCESS}, "a step of ELA's own refuses nothing"


# ----------------------------------------------------------------------------------------
# The ADRs this one revises say so
# ----------------------------------------------------------------------------------------

REVISED_MARK = "**Riletta da ADR 0063 (M13.9)**"
REVISED_ROW = re.compile(r"^- \*\*ADR (\d{4})\b")


def status_of(text: str) -> str:
    return text.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


def adrs() -> dict[str, Path]:
    """Every ADR of the repository but this one, by its number."""
    return {path.name[:4]: path for path in ADR_PATH.parent.glob("[0-9]*.md") if path != ADR_PATH}


def revised_by_the_list() -> set[str]:
    """The numbers of the ADRs the list «Righe riviste» of this ADR names, one bullet each."""
    block = adr_text().split("**Righe riviste**", 1)[1].split("\n\n", 2)[1]
    return {match.group(1) for line in block.splitlines() if (match := REVISED_ROW.match(line))}


def revised_by_their_state() -> set[str]:
    """The numbers of the ADRs whose «Stato:» line says this ADR is to be read beside them."""
    return {
        number
        for number, path in adrs().items()
        if REVISED_MARK in status_of(path.read_text(encoding="utf-8"))
    }


def test_the_adrs_it_revises_say_so_on_their_state_line_and_no_other_does() -> None:
    """The form of ADR 0046, ADR 0060 and ADR 0062: an ADR is not rewritten, its «Stato:» line
    points on. Closed both ways: every ADR the list names carries the mark, and every ADR that
    carries the mark is in the list."""
    listed = revised_by_the_list()

    assert listed, "the list of the revised ADRs is there, one bullet per ADR"
    assert listed == revised_by_their_state()
    assert listed <= set(adrs()), "every bullet names an ADR of the repository"


def test_a_revised_adr_that_does_not_say_so_is_found() -> None:
    path = adrs()[sorted(revised_by_the_list())[0]]
    silent = path.read_text(encoding="utf-8").replace(REVISED_MARK, "", 1)

    assert REVISED_MARK not in status_of(silent)


def test_the_mark_of_a_revised_adr_names_a_section_of_this_one() -> None:
    """A mark that pointed nowhere would send a reader to a whole ADR: each says which section."""
    for number in sorted(revised_by_their_state()):
        status = status_of(adrs()[number].read_text(encoding="utf-8"))
        after = status.split(REVISED_MARK, 1)[1]

        assert "ADR 0063 §" in after or "ADR 0063, «Conseguenze»" in after, number


# ----------------------------------------------------------------------------------------
# Accepted, by the proof by hand
# ----------------------------------------------------------------------------------------

THE_PROOF = "prova-m13.9-20261013-181603.txt"
"""The file of the proof by hand that passed (decision 159 of M13.9): the script wrote it."""
PASSED_ON = "`6d3c470`"
"""The commit the proof passed on: the last one of the branch that day."""


def test_it_is_accepted_and_its_state_names_the_proof_and_the_commit_it_passed_on() -> None:
    """Decision 160 of M13.9: accepted with a commit of its own, once the proof by hand had
    passed on the last commit and the pages of the provider that §6 quotes had been read
    whole. The state says which file and which commit: «Accettata» can be gone and looked at."""
    status = status_of(adr_text())

    assert status.strip().startswith("Accettata")
    assert THE_PROOF in status
    assert PASSED_ON in status


# ----------------------------------------------------------------------------------------
# §12 — the dated debt of the cost, and the smallest defence it has
# ----------------------------------------------------------------------------------------

THE_DEBT = "### 12. Un debito datato: il costo dei test di M13.9, sopra la soglia di ADR 0052 §16"
CHARGED_TO = (
    "**Debito a carico di M9.5, la milestone sulla disciplina della suite**, dichiarato il "
    "**2026-10-13**"
)


REDECLARED = (
    "### 4. Un debito datato: il debito di ADR 0063 §12, ridichiarato — la parte di M13.9 senza "
    "binario, sopra la soglia"
)
REDECLARED_TO = "**Debito a carico di M9.8**, dichiarato il **2026-11-17**"
OLD_ROW = (
    "| ADR 0063 §12 — il costo dei test di M13.9, sopra la soglia di ADR 0052 §16 | 2026-10-13 "
    "| di M9.5, la milestone sulla disciplina della suite | ridichiarato in ADR 0069 §4 |"
)
NEW_ROW = (
    "| ADR 0069 §4 — il debito di ADR 0063 §12, ridichiarato — la parte di M13.9 senza binario, "
    "sopra la soglia | 2026-11-17 | di M9.8 | ridichiarato in ADR 0094 §3 |"
)
PAID_ROW = (
    "| ADR 0094 §3 — il debito di ADR 0069 §4, ridichiarato — il costo dei test di M13.9 "
    "| 2026-12-28 | di M9.12 | saldato da ADR 0097 §5 |"
)
PAYS = "### 5. Il debito di ADR 0094 §3, saldato: il costo dei test di M13.9 sta sotto la soglia"
ONE_RUN = re.compile(
    r"^\| \d, C \| [\d,]+ s \| [\d,]+ s — \*\*([\d,]+) %\*\* \| [\d,]+ s — \*\*([\d,]+) %\*\* \|",
    re.MULTILINE,
)
"""A whole run of the payer, in the table of M9.12: the part without the binary, and its own."""
PART = re.compile(
    r"^\| (\d) \| [\d,]+ s \| [\d,]+ s — \*\*([\d,]+) %\*\* \| [\d,]+ s — \*\*([\d,]+) %\*\* \|",
    re.MULTILINE,
)
"""A row of the two runs of the «after»: the run, and the two parts over a ``make check`` without
M13.9 — of the binary, and without it."""


def test_the_debt_of_the_cost_changes_hands_with_its_numbers_and_who_inherits_it_says_so() -> None:
    """Decision 165 of M13.9 dated the debt and charged it to M9.5; decisions 79 and 93 of M9.5
    (the reviews at ``ad1826c`` and ``42bac98``) measured it on the two runs of the «after», with
    the rule of ADR 0069 §3 — the threshold twice, for the part of the binary and for the part
    without. **Turned on 2026-11-17**: the part without the binary stays above 10 % in both runs,
    so the debt is not paid, it changes hands. This section of ADR 0063 stays as the merge left it,
    with its numbers; the debt that carries it is ADR 0069 §4, a dated debt whose heading says which
    debt it redeclares — the form STATO reads —, charged to M9.8 — who has the lever on the part
    above the threshold, decision 108 —, with the two runs and the method of the payer written
    before its numbers; M9.8 names it among what it inherits; and STATO says it of both rows —
    the old one no longer open, the new one open.

    **Turned again on 2026-12-28** (decision 1 of M9.8): M9.8 paid the waits and not the cost, which
    is measured after what M9.8 rewrote. It changes hands once more — ADR 0094 §3, charged to M9.12,
    which names both ADRs.

    **Paid by M9.12** (ADR 0097 §5): both parts under 10 % in both whole runs, and STATO says who
    paid. The runs are not at the last commit of the milestone, and ADR 0097 says so."""
    text = adr_text()
    section = text.split(THE_DEBT, 1)[1].split("\n## ", 1)[0]
    assert CHARGED_TO in section
    for number in ("12,65 %", "16,19 %", "8,18 s"):
        assert number in section, number
    redeclared = (ADR_PATH.parent / "0069-suite-discipline.md").read_text(encoding="utf-8")
    assert REDECLARED in redeclared
    debt = redeclared.split(REDECLARED, 1)[1].split("\n### ", 1)[0]
    assert REDECLARED_TO in debt
    parts = PART.findall(debt)
    assert [run for run, _, _ in parts] == ["1", "2"]
    over = [float(rest.replace(",", ".")) for _, _, rest in parts]
    assert any(one >= 10 for one in over), "below 10 % in both parts the rule pays it: not this"
    assert "**Lo paga M9.8, con la stessa regola, e chi paga misura, non stima**" in debt
    assert "**Il metodo, scritto prima dei\nsuoi numeri**" in debt
    inherits = (ADR_PATH.parents[1] / "milestones" / "M9.8.md").read_text(encoding="utf-8")
    inherited = inherits.split("## Che cosa eredita", 1)[1].split("\n## ", 1)[0]
    assert "ADR 0069 §4" in inherited and "ADR 0063 §12" in inherited
    stato = (ADR_PATH.parents[1] / "STATO.md").read_text(encoding="utf-8")
    assert OLD_ROW in stato and NEW_ROW in stato and PAID_ROW in stato
    heir = (ADR_PATH.parents[1] / "milestones" / "M9.12.md").read_text(encoding="utf-8")
    assert "il debito di ADR 0063 §12" in heir and "ADR 0069 §4" in heir
    runs = [[float(part.replace(",", ".")) for part in run] for run in ONE_RUN.findall(heir)]
    assert len(runs) == 2 and all(part < 10 for run in runs for part in run), runs
    payer = (ADR_PATH.parent / "0097-no-time-passes-in-silence.md").read_text(encoding="utf-8")
    paid = payer.split(PAYS, 1)[1].split("\n### ", 1)[0]
    for part in (part for run in ONE_RUN.findall(heir) for part in run):
        assert f"{part} %" in paid, part
