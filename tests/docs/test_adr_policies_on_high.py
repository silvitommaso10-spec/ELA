"""ADR 0068 against the tree (M13.14): the tables it writes — the gaps, the checks, the
declarations, the words, the reasons —, the version, the constant, the marks on the ADRs it
revises, and the limit it declares in plain words.

The shape of ``test_adr_policies.py``: since M13.14 the predicate and the birth are this ADR's, and
ADR 0062 keeps the tables of its day.
"""

from __future__ import annotations

import re
from pathlib import Path

from ela.api.policies import ON_THE_CORE, RECENT_MAX
from ela.permissions import (
    GAPS,
    LAUNCHES_A_PROGRAM,
    POLICY_CHECKS,
    POLICY_VERSION,
    PolicyCheck,
    no_policy_for,
    production_catalogue,
)
from tests.docs.test_adr_policies import documented_checks, documented_gaps, documented_terms

ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = ROOT / "docs" / "adr"
ADR_PATH = ADR_DIR / "0068-policies-on-high.md"
INDEX_ROW = re.compile(r"^\| \[0068\]\(0068-policies-on-high\.md\) \| (.+?) \| (.+?) \|$", re.M)
CORE_ROW = re.compile(r"^\| `(\w+\.[\w.]+)` \| (sì|no) \|$", re.M)
WORDS_ROW = re.compile(r"^\| `([\w.]+)` \| «([^»]+)» \| «([^»]+)» \|$", re.M)
REASON_ROW = re.compile(r"^\| [^|]+ \| «([^»]+)» \|$", re.M)
REVISED_ROW = re.compile(r"^- \*\*ADR (\d{4})\b")
ADDED_ROW = re.compile(r"^\| `([\w.]+)` \| ((?:`[\w.]+`(?:, )?)+) \|$", re.M)
REVISED_MARK = "**Rivista da ADR 0068 (M13.14)**"
OPENED = ("fs.write", "browser.act", "browser.act_as_you")


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def prose() -> str:
    """The text with its line breaks as spaces: a sentence wrapped at the margin is one sentence."""
    return " ".join(adr_text().split())


def status_of(text: str) -> str:
    return text.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


def specs() -> dict[str, object]:
    return {spec.id: spec for spec in production_catalogue().specs()}


def added_codes() -> dict[str, frozenset[str]]:
    """The codes a tool adds to those the ADRs before wrote (§7), by capability: read by the tests
    of those ADRs, whose rows stay as they were."""
    return {
        name: frozenset(re.findall(r"`([\w.]+)`", cells))
        for name, cells in ADDED_ROW.findall(adr_text())
    }


def test_the_added_codes_are_the_tools_and_a_write_refuses_with_them() -> None:
    from ela.tools.browser_files import AccountDownloadTool, BrowserDownloadTool
    from ela.tools.fs import ELA_S_OWN, HARD_LINK, FsWriteTool

    added = added_codes()

    assert added == {
        "fs.write": frozenset({ELA_S_OWN, HARD_LINK}),
        "browser.download": frozenset({ELA_S_OWN, HARD_LINK}),
        "browser.download_as_you": frozenset({ELA_S_OWN, HARD_LINK}),
    }
    for tool in (FsWriteTool, BrowserDownloadTool, AccountDownloadTool):
        assert {ELA_S_OWN, HARD_LINK} <= tool.error_codes, tool.__name__


GAPS_OF_0068 = [
    "REVOKED",
    "EXPIRED",
    "EXHAUSTED",
    "TERMS",
    "ELSEWHERE",
    "SITE",
    "LIMIT",
    "ARGUMENT",
]
CHECKS_OF_0068 = ["CATALOGUE", "ADMITS", "SCOPE", "LIMITS", "USES", "DAYS"]


def test_the_gaps_and_the_checks_are_the_ones_of_that_day_in_the_code_s_order() -> None:
    """The tables of their day (M13.14): since M13.15 ADR 0071 holds today's, with ``VALUE`` and
    ``VALUES`` — and the order of that day is still the code's, around them."""
    assert documented_gaps(adr_text()) == GAPS_OF_0068
    assert documented_checks(adr_text()) == CHECKS_OF_0068
    assert [gap.value for gap in GAPS if gap.value in GAPS_OF_0068] == GAPS_OF_0068
    assert [check.value for check in POLICY_CHECKS if check.value in CHECKS_OF_0068] == (
        CHECKS_OF_0068
    )
    assert set(CHECKS_OF_0068) <= {check.value for check in PolicyCheck}


def test_the_three_declarations_are_the_catalogue_s() -> None:
    catalogue = production_catalogue()
    declared = documented_terms(adr_text())

    assert set(declared) == set(OPENED)
    for capability, (limits, uncovered, free, route) in declared.items():
        terms = catalogue.get(capability).policy_terms  # type: ignore[arg-type]
        assert terms is not None
        assert (limits, uncovered, free, route) == (
            terms.limits,
            terms.uncovered,
            terms.free,
            (terms.route or "",),
        )


def test_on_the_core_and_the_words_are_the_catalogue_s() -> None:
    catalogue = production_catalogue()
    core = {name: said == "sì" for name, said in CORE_ROW.findall(adr_text())}
    words = {name: (does, goes) for name, does, goes in WORDS_ROW.findall(adr_text())}

    assert set(core) == set(words) == set(OPENED)
    for name in OPENED:
        spec = catalogue.get(name)  # type: ignore[arg-type]
        assert spec.policy_terms is not None and spec.policy_words is not None
        assert core[name] is spec.policy_terms.on_the_core, name
        assert words[name] == (spec.policy_words.does, spec.policy_words.goes), name


def test_the_capabilities_that_declare_terms_are_these_and_no_other_high() -> None:
    """Of its day (M13.14): the three it opened declare terms. Since M13.15 the login and the four
    of the files beside them, and the closed world is ADR 0071's test."""
    highs = {spec.id for spec in production_catalogue().specs() if spec.risk.value == "HIGH"}
    declaring = {
        spec.id for spec in production_catalogue().specs() if spec.policy_terms is not None
    }

    assert set(OPENED) <= highs & declaring
    assert highs - declaring >= LAUNCHES_A_PROGRAM


def test_the_reasons_the_adr_quotes_are_the_ones_no_policy_for_gives() -> None:
    catalogue = production_catalogue()
    quoted = set(REASON_ROW.findall(adr_text()))

    assert no_policy_for(catalogue.get("terminal.run")) in quoted  # type: ignore[arg-type]
    # The login of that day, without its terms — an example of its day, revised by ADR 0071: since
    # M13.15 the login declares them, and the reason is reached by a HIGH that declares none.
    before = catalogue.get("browser.login").model_copy(  # type: ignore[arg-type]
        update={"policy_terms": None, "policy_words": None}
    )
    assert no_policy_for(before) in quoted
    assert "and only you create one" in no_policy_for(catalogue.get("terminal.run"))  # type: ignore[arg-type,operator]


def test_the_version_and_the_constants_are_the_code_s() -> None:
    text = adr_text()

    # The version of its day: since M13.15 ``v0.5``, held by ADR 0071's test.
    assert "`POLICY_VERSION` passa da `v0.3` a `v0.4`" in text
    assert POLICY_VERSION != "v0.3"
    assert f"RECENT_MAX = {RECENT_MAX}" in text
    assert f"«{ON_THE_CORE}»" in prose()


def test_the_limit_is_declared_in_plain_words() -> None:
    """Answer 20 of the review of the SPEC: the sentence of decision 12 was false, the three roads
    stay, and the ADR says so with the user's own words for the limit."""
    text = prose()

    assert "**il limite è vero quanto le cartelle e i siti scelti**" in text
    assert "Nessuna lista dei posti che il sistema lancia" in text
    assert "**Togliere al gettone del Core la creazione di una policy**" in text


def revised_by_the_list() -> set[str]:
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
    listed = revised_by_the_list()

    assert listed == {"0019", "0045", "0047", "0048", "0060", "0062", "0063", "0066"}
    assert listed == revised_by_their_state(written())


def test_a_revised_adr_that_does_not_say_so_is_found() -> None:
    texts, listed = written(), revised_by_the_list()
    silent = min(listed)
    texts[silent] = texts[silent].replace(REVISED_MARK, "", 1)

    assert revised_by_their_state(texts) == listed - {silent}


PROOF_FILE = "`~/Downloads/prova-m13.14-20261113-131344.txt`"
PROVEN_AT = "`75d1167`"
PROOF_HEADING = "### La prova a mano, il 2026-11-13"


def proof_section() -> str:
    """The section that says how the proof went, up to the next heading, its line breaks as
    spaces."""
    after = adr_text().split(PROOF_HEADING, 1)[1]
    return " ".join(re.split(r"^#{2,3} ", after, maxsplit=1, flags=re.M)[0].split())


def test_it_is_accepted_by_the_proof_of_its_branch_with_the_file_and_the_commit() -> None:
    """Decisions 37 and 40 after the proof: Accettata with a commit of its own once the proof of
    section 32 passed on the last commit of the branch — the file of the proof and that commit on
    the state line, and who saw what. Proposta until then, and the line still says so."""
    said = " ".join(status_of(adr_text()).split())

    assert said.startswith("Accettata il **2026-11-13**")
    assert "la sezione 32 di `docs/GETTING_STARTED.md`" in said
    assert PROOF_FILE in said and PROVEN_AT in said
    assert "57 PASSATI al primo giro, 0 FALLITI, nessun no, 0 SALTATI" in said
    assert "i tre sguardi Tommaso" in said
    assert "i quattro «crei la policy?» e i cinque no Tommaso" in said
    assert "il verifier, non Tommaso" in said
    assert "il rifiuto di un posto protetto in sé solo la suite" in said
    assert "Proposta il **2026-11-12**" in said


def test_what_the_proof_saw_and_did_not_is_written_with_who_saw_it() -> None:
    """Decisions 37, 38 and 39: the section says step by step what the proof saw and who saw it,
    what only the suite proves, the ``.env`` of the Mac, that the PC has not been looked at, and
    that the three remarks of the file of the proof go to M13.15."""
    said = proof_section()

    assert "**57 PASSATI al primo giro, 0 FALLITI, 0 GUARDATI con un no, 0 SALTATI.**" in said
    for policy in ("`17ec60e7`", "`8385bdc6`", "`810e2a4e`", "`779c73cb`"):
        assert policy in said, policy
    assert "**Che cosa non si è visto**" in said
    assert "`ELA_FS_ROOT` è la cartella Documents di Tommaso" in said
    assert "**Il PC non è ancora stato guardato**" in said
    assert "[M13.15](../milestones/M13.15.md)" in said


def test_the_index_names_it_with_its_state() -> None:
    index = (ADR_DIR / "README.md").read_text(encoding="utf-8")
    found = INDEX_ROW.findall(index)
    state = status_of(adr_text()).split("**", 1)[0].strip().split()[0]

    assert len(found) == 1
    assert found[0][1] == state


def test_the_conseguenze_count_the_totals_of_today() -> None:
    """The pin on today's totals, taken over from ADR 0066 (M13.14 adds the seventy-fourth rule and
    the sixteenth contract): it moves to the ADR that changes them. **The rules, up to 74** since
    2026-12-02: M13.14b adds the seventy-fifth, ``the-product-calls-itself-ela``, and has no ADR
    (``docs/milestones/M13.14b.md``); an ADR is immutable, so this one keeps the count it wrote."""
    import tomllib

    from ela.api.security import Kind
    from tests.architecture.rules import RULES
    from tests.docs.guided_ports import PROJECT_PORTS, before_the_projects, ports_without
    from tests.docs.test_adr_cli import coded_commands, commands_after_0063
    from tests.docs.test_adr_composition import coded_routes, routes_after_0063
    from tests.docs.test_adr_placement import _rules_up_to

    text = prose().split("## Conseguenze", 1)[1]
    contracts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
        "importlinter"
    ]["contracts"]

    assert "**settantaquattro**" in text and "**Regola di architettura 74**" in text
    assert len(_rules_up_to(74)) == 74 <= len(RULES)
    assert set(_rules_up_to(74)) - set(_rules_up_to(73)) == {
        "a-program-is-launched-by-the-terminal"
    }
    assert "**Contratto di import-linter 16**" in text and "**sedici**" in text
    assert len(contracts) == 16
    assert len([one for one in contracts if str(one["name"]).startswith("16. ")]) == 1
    assert "**trentasei**" in text and len(ports_without(PROJECT_PORTS)) == 36
    assert "**settantadue**" in text and len(coded_routes() - routes_after_0063()) == 72
    assert "**trentanove**" in text and len(coded_commands() - commands_after_0063()) == 39
    assert "**ventidue**" in text and len(before_the_projects()) == 22
    assert "**sei**" in text and len(Kind) == 6
