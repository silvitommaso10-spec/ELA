"""Behaviour of ``scripts/generate_stato.py`` on synthetic repositories.

``STATO.md`` is the restart point, and the whole reason it is generated is that a restart point
which has quietly gone stale is worse than none: the reader has no reason to doubt it. So what is
checked here is the negative case — a milestone added, a phase named, a debt declared and nobody
paying it — on trees built for the purpose, so that these tests say something about the generator
and not about today's shape of ELA. That the real document is in step with the real repository is
the last test, and it is the one ``make check`` fails on.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType

import pytest

from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "generate_stato.py"

MILESTONE = "# {identifier} — {title}\n\n- **Stato:** **{state}**\n\n{body}\n"


@pytest.fixture(scope="module")
def generate_stato() -> ModuleType:
    spec = importlib.util.spec_from_file_location("generate_stato", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Registered before it is executed: the script's dataclasses resolve their annotations
    # through ``sys.modules``, and a module loaded by path alone is not in there.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def milestone(root: Path, identifier: str, *, state: str = "Implementata", body: str = "") -> Path:
    return write(
        root / "docs" / "milestones" / f"{identifier}.md",
        MILESTONE.format(
            identifier=identifier, title=f"titolo di {identifier}", state=state, body=body
        ),
    )


# ----------------------------------------------------------------------------------------
# The milestones
# ----------------------------------------------------------------------------------------


def test_the_letter_of_a_repair_sorts_between_the_two_milestones(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """M6.1b belongs where somebody looking for the defect will look — after M6.1, before M6.2."""
    for identifier in ("M6.2", "M6.1b", "M6.1", "M10.1"):
        milestone(tmp_path, identifier)

    found = [entry.identifier for entry in generate_stato.milestones(tmp_path)]

    assert found == ["M6.1", "M6.1b", "M6.2", "M10.1"]


def test_a_milestone_without_a_state_is_refused(tmp_path: Path, generate_stato: ModuleType) -> None:
    """The state is the column: a document that does not declare one cannot be rendered as one."""
    write(tmp_path / "docs" / "milestones" / "M1.1.md", "# M1.1 — senza stato\n\ncorpo\n")

    with pytest.raises(ValueError, match="Stato"):
        generate_stato.milestones(tmp_path)


@pytest.mark.parametrize(
    "line",
    ["In corso", "In corso** dal 2026-12-28, senza la prova sul PC**", "In corso**, e **poi"],
)
def test_a_state_of_two_words_is_read_whole(
    tmp_path: Path, generate_stato: ModuleType, line: str
) -> None:
    """The template has always offered «In corso», and M13.11 is the first to enter ``main`` with
    it: the table would have said «In» (decision 374, 2026-12-28)."""
    milestone(tmp_path, "M13.11", state=line)
    write(tmp_path / "docs" / "CHANGELOG.md", "### Fase 13 — Il permesso\n")

    found = generate_stato.milestones(tmp_path)

    assert [entry.state for entry in found] == ["In corso"]
    assert "| 13 — Il permesso | `M13.11` | In corso | titolo di M13.11 |" in (
        generate_stato.render_milestones(found, generate_stato.phase_names(tmp_path))
    )


def test_a_state_nobody_declared_is_not_taken_for_the_one_of_two_words(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """«In corsa» is no state: read as the one word it was, and the changelog refuses it."""
    milestone(tmp_path, "M1.1", state="In corsa")

    assert [entry.state for entry in generate_stato.milestones(tmp_path)] == ["In"]


def test_a_phase_the_changelog_has_not_named_is_shown_as_such(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """A phase gets its name when it delivers; until then the table says so instead of guessing."""
    milestone(tmp_path, "M12.1", state="Proposta")
    write(tmp_path / "docs" / "CHANGELOG.md", "### Fase 11 — La voce\n")

    rendered = generate_stato.render_milestones(
        generate_stato.milestones(tmp_path), generate_stato.phase_names(tmp_path)
    )

    assert "| 12 — *senza nome* | `M12.1` | Proposta |" in rendered


# ----------------------------------------------------------------------------------------
# The phases nobody has started yet
# ----------------------------------------------------------------------------------------


def test_a_phase_that_has_delivered_a_milestone_is_not_counted(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    milestone(tmp_path, "M1.1")
    write(tmp_path / "docs" / "adr" / "0001-uno.md", "rimandato alla Fase 2 e alla Fase 1\n")
    write(tmp_path / "docs" / "CHANGELOG.md", "anche qui la Fase 2, e la Fase 5\n")

    assert generate_stato.future_phases(tmp_path) == [(2, 2), (5, 1)]


def test_a_higher_phase_with_only_proposals_does_not_hide_a_lower_one(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """The number of a phase is not its order.

    Found on 2026-09-18: Fase 17 was registered to start before M12.5, and the criterion of the day
    — "past the last phase with a milestone" — made 17 the last one and emptied the block, with
    Fase 13 and Fase 15 still named by documents and still not started.
    """
    milestone(tmp_path, "M12.4")
    milestone(tmp_path, "M17.1", state="Proposta", body="la Fase 17 viene prima della Fase 13")
    write(tmp_path / "docs" / "adr" / "0001-uno.md", "rimandato alla Fase 15, dopo la Fase 12\n")

    assert generate_stato.future_phases(tmp_path) == [(13, 1), (15, 1), (17, 1)]


def test_a_phase_leaves_the_list_when_its_first_milestone_leaves_proposta(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """The same fact that gives a phase its name in the changelog, and not the file existing."""
    write(tmp_path / "docs" / "adr" / "0001-uno.md", "la Fase 17\n")
    milestone(tmp_path, "M17.1", state="Proposta")

    assert generate_stato.future_phases(tmp_path) == [(17, 1)]

    milestone(tmp_path, "M17.1", state="Implementata")

    assert generate_stato.future_phases(tmp_path) == []


def test_the_document_this_script_writes_is_not_evidence_about_itself(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """``STATO.md`` names Fase 12 in its own prose; counting itself would describe the block."""
    milestone(tmp_path, "M1.1")
    write(tmp_path / "docs" / "STATO.md", "la Fase 2 e la Fase 3\n")
    write(tmp_path / "docs" / "adr" / "0001-uno.md", "la Fase 2\n")

    assert generate_stato.future_phases(tmp_path) == [(2, 1)]


# ----------------------------------------------------------------------------------------
# The dated debts
# ----------------------------------------------------------------------------------------


DEBT = """# ADR

## 3. Un debito datato: qualcosa non torna

Trovato lavorando qui.

**Debito a carico di chi passerà di qui**, dichiarato il **2026-09-09**.

## 4. Altro
"""


def test_a_debt_nobody_has_paid_is_open(tmp_path: Path, generate_stato: ModuleType) -> None:
    write(tmp_path / "docs" / "adr" / "0001-uno.md", DEBT)

    (debt,) = generate_stato.dated_debts(tmp_path)

    assert (debt.adr, debt.section, debt.declared) == ("0001", "3", "2026-09-09")
    assert debt.charged == "di chi passerà di qui"
    assert debt.open and debt.paid_by is None


def test_a_debt_another_document_declares_paid_names_who_paid_it(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """The payment is read from whoever wrote it down, with the section: a debt that does not know
    it has been paid is the same species of lie as the numbers it describes (ADR 0035 §7)."""
    write(tmp_path / "docs" / "adr" / "0001-uno.md", DEBT)
    write(
        tmp_path / "docs" / "adr" / "0002-due.md",
        "# ADR\n\n## 10. Il debito di ADR 0001 §3, saldato\n\nEcco.\n",
    )

    (debt,) = generate_stato.dated_debts(tmp_path)

    assert not debt.open
    assert debt.paid_by == "ADR 0002 §10"


def test_an_adr_cannot_declare_its_own_debt_paid(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """Otherwise the cheapest way to close a debt would be to write that it is closed."""
    write(tmp_path / "docs" / "adr" / "0001-uno.md", DEBT + "\nIl debito di ADR 0001 §3, saldato\n")

    (debt,) = generate_stato.dated_debts(tmp_path)

    assert debt.open


def test_a_debt_that_says_neither_who_pays_nor_when_is_refused(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """A dated debt without a date and a payer is a complaint, and the form is the point."""
    write(
        tmp_path / "docs" / "adr" / "0001-uno.md",
        "# ADR\n\n## 3. Un debito datato: qualcosa non torna\n\nTrovato e basta.\n",
    )

    with pytest.raises(ValueError, match="charged to"):
        generate_stato.dated_debts(tmp_path)


def test_the_line_of_the_debt_below_is_not_borrowed_by_the_one_above(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """Two debts in one ADR: each carries its own date, or the first inherits the second's."""
    write(
        tmp_path / "docs" / "adr" / "0001-uno.md",
        "# ADR\n\n## 3. Un debito datato: il primo\n\nnulla\n\n"
        "## 4. Un debito datato: il secondo\n\n"
        "**Debito a carico di qualcuno**, dichiarato il **2026-09-09**.\n",
    )

    with pytest.raises(ValueError, match="§3"):
        generate_stato.dated_debts(tmp_path)


REDECLARING = """# ADR

## 10. Un debito datato: il debito di ADR 0001 §3, ridichiarato — qualcosa non torna ancora

**Debito a carico di chi viene dopo**, dichiarato il **2026-11-10**.
"""


def test_a_debt_another_adr_redeclares_is_neither_open_nor_paid_and_names_where(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """Decisions 21 and 52 of M13.13: the third state, born with the redeclaration it is for. A
    debt whose owner ended without paying it is charged to somebody else **in a dated debt of
    another ADR**, whose heading says so: the old row stops being open — its owner is done — and
    names the section that carries it now, and the new row is the open one."""
    write(tmp_path / "docs" / "adr" / "0001-uno.md", DEBT)
    write(tmp_path / "docs" / "adr" / "0002-due.md", REDECLARING)

    old, new = sorted(generate_stato.dated_debts(tmp_path), key=lambda debt: debt.adr)

    assert not old.open and old.paid_by is None
    assert old.redeclared_in == "ADR 0002 §10"
    assert new.open and (new.adr, new.section, new.charged) == ("0002", "10", "di chi viene dopo")
    rendered = generate_stato.render_debts(generate_stato.dated_debts(tmp_path))
    first, second = rendered.splitlines()[2:]
    assert first.startswith("| ADR 0002 §10 ") and first.endswith("| **aperto** |")
    assert second.startswith("| ADR 0001 §3 ")
    assert second.endswith("| ridichiarato in ADR 0002 §10 |")


def test_a_sentence_that_says_redeclared_outside_the_heading_of_a_dated_debt_redeclares_nothing(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """The cheapest way to close a debt would be to write that somebody else has it: the
    redeclaration counts only as the heading of a section that **is** a dated debt — with its own
    payer and its own date, or the generator refuses it. Not as a sentence in a section that is not
    one, nor as a sentence in the body of one that is: the ADR that writes it here has a dated debt
    of its own, about something else."""
    write(tmp_path / "docs" / "adr" / "0001-uno.md", DEBT)
    write(
        tmp_path / "docs" / "adr" / "0002-due.md",
        "# ADR\n\n## 5. Un debito datato: un'altra cosa\n\n"
        "**Debito a carico di qualcuno**, dichiarato il **2026-11-10**.\n\n"
        "Il debito di ADR 0001 §3, ridichiarato a carico di qualcuno.\n\n"
        "## 10. Altro\n\nIl debito di ADR 0001 §3, ridichiarato a carico di qualcuno.\n",
    )

    debts = {(debt.adr, debt.section): debt for debt in generate_stato.dated_debts(tmp_path)}

    assert set(debts) == {("0001", "3"), ("0002", "5")}
    assert debts["0001", "3"].open and debts["0001", "3"].redeclared_in is None


def test_an_adr_cannot_redeclare_its_own_debt(tmp_path: Path, generate_stato: ModuleType) -> None:
    """As for a payment: an ADR that moved its own debt further down its own page would have
    closed it by writing."""
    own = DEBT.replace(
        "## 4. Altro\n",
        "## 4. Un debito datato: il debito di ADR 0001 §3, ridichiarato\n\n"
        "**Debito a carico di un altro**, dichiarato il **2026-11-10**.\n",
    )
    write(tmp_path / "docs" / "adr" / "0001-uno.md", own)

    first, second = generate_stato.dated_debts(tmp_path)

    assert first.open and second.open
    assert first.redeclared_in is None and second.redeclared_in is None


def test_a_debt_redeclared_and_then_paid_is_paid(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """The payment is the last word: the row says who paid, not where the debt had moved."""
    write(tmp_path / "docs" / "adr" / "0001-uno.md", DEBT)
    write(tmp_path / "docs" / "adr" / "0002-due.md", REDECLARING)
    write(
        tmp_path / "docs" / "adr" / "0003-tre.md",
        "# ADR\n\n## 2. Il debito di ADR 0001 §3, saldato\n\nEcco.\n",
    )

    old = next(debt for debt in generate_stato.dated_debts(tmp_path) if debt.adr == "0001")

    assert not old.open and old.paid_by == "ADR 0003 §2"
    assert "| saldato da ADR 0003 §2 |" in generate_stato.render_debts([old])


# ----------------------------------------------------------------------------------------
# The spec nobody has cited yet
# ----------------------------------------------------------------------------------------


def test_a_section_no_milestone_has_named_is_the_one_reported(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    write(
        tmp_path / "docs" / "spec" / "ELA_spec.md",
        "# spec\n\n## 1. Prima\n\ntesto\n\n## 2. Seconda\n\ntesto\n",
    )
    milestone(tmp_path, "M1.1", body="questa milestone costruisce §1, e non nomina l'altra")

    assert generate_stato.unnamed_sections(tmp_path) == [(2, "Seconda")]


SPEC_WITH_TWO_AND_TWENTY_FOUR = (
    "# spec\n\n## 2. Filosofia\n\ntesto\n\n## 24. Agent System\n\ntesto\n"
)


def test_a_section_of_the_design_is_not_a_citation_of_the_spec(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """«§N del design» is ``ELA_design.md`` (``CLAUDE.md``), and the two numberings overlap.

    §24 of the design is Motion Design; §24 of the spec is the Agent System, which no milestone has
    named. Nor may the number be shortened to escape the suffix: ``§24 del design`` is not §2.
    """
    write(tmp_path / "docs" / "spec" / "ELA_spec.md", SPEC_WITH_TWO_AND_TWENTY_FOUR)
    milestone(tmp_path, "M17.1", state="Proposta", body="il movimento di §24 del design")

    assert generate_stato.unnamed_sections(tmp_path) == [(2, "Filosofia"), (24, "Agent System")]


def test_the_suffix_of_the_design_belongs_to_the_one_section_it_follows(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """A bare «§N» next to it still cites the spec, and a line break does not split the suffix."""
    write(tmp_path / "docs" / "spec" / "ELA_spec.md", SPEC_WITH_TWO_AND_TWENTY_FOUR)
    milestone(tmp_path, "M17.1", state="Proposta", body="§24 del\n  design, accanto a §2")

    assert generate_stato.unnamed_sections(tmp_path) == [(24, "Agent System")]


SPEC_WITH_TWO_AND_THREE = "# spec\n\n## 2. Filosofia\n\ntesto\n\n## 3. Obiettivo\n\ntesto\n"


def test_a_section_of_an_adr_is_not_a_citation_of_the_spec(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """«ADR NNNN §N» is that ADR (``CLAUDE.md``): §2 of ADR 0024 is the CLI as a client, and says
    nothing about whether any milestone has named §2 of the spec."""
    write(tmp_path / "docs" / "spec" / "ELA_spec.md", SPEC_WITH_TWO_AND_THREE)
    milestone(tmp_path, "M8.2", body="la CLI è un client (ADR 0024 §2)")

    assert generate_stato.unnamed_sections(tmp_path) == [(2, "Filosofia"), (3, "Obiettivo")]


@pytest.mark.parametrize(
    "citation",
    [
        "ADR 0024 §2, §3",
        "ADR 0024 §2 e\n  §3",
        "ADR\n  0024 §2–§3",
        "ADR 0024 (§2, §3)",
        "ADR 0024 §2.1, §3.4",
    ],
)
def test_the_sections_listed_after_an_adr_belong_to_that_adr(
    tmp_path: Path, generate_stato: ModuleType, citation: str
) -> None:
    """A list, a range, a subsection, a line break: the forms the milestones of this repository use
    when they cite more than one section of the same ADR."""
    write(tmp_path / "docs" / "spec" / "ELA_spec.md", SPEC_WITH_TWO_AND_THREE)
    milestone(tmp_path, "M8.2", body=f"vedi {citation}.")

    assert generate_stato.unnamed_sections(tmp_path) == [(2, "Filosofia"), (3, "Obiettivo")]


def test_a_section_of_the_spec_after_an_adr_is_still_the_spec(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """The list ends where the words begin: «e la spec §3» is not a section of ADR 0024."""
    write(tmp_path / "docs" / "spec" / "ELA_spec.md", SPEC_WITH_TWO_AND_THREE)
    milestone(tmp_path, "M8.2", body="ADR 0024 §2 e la spec §3")

    assert generate_stato.unnamed_sections(tmp_path) == [(2, "Filosofia")]


def test_a_section_written_before_its_adr_is_read_as_the_spec(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """A declared limit, not a feature: the convention is «ADR NNNN §N», and the other order is not
    recognised. On 2026-09-18 the milestones used it in «§13 di ADR 0006» (M9.1) and «§3 dell'ADR»
    (M11.3), and both sections were cited elsewhere as well. The day the rule learns this order,
    this fails and says so."""
    write(tmp_path / "docs" / "spec" / "ELA_spec.md", SPEC_WITH_TWO_AND_THREE)
    milestone(tmp_path, "M9.1", body="§3 di ADR 0006")

    assert generate_stato.unnamed_sections(tmp_path) == [(2, "Filosofia")]


# ----------------------------------------------------------------------------------------
# The markers, and the real document
# ----------------------------------------------------------------------------------------


def test_a_document_without_the_markers_is_refused(generate_stato: ModuleType) -> None:
    """Rewriting a document that never asked to be generated would be worse than failing."""
    with pytest.raises(ValueError, match="marcatori|markers|missing"):
        generate_stato.replace("# niente marcatori\n", generate_stato.NUMBERS, "corpo")


def test_the_repository_document_is_up_to_date(generate_stato: ModuleType) -> None:
    """``main --check`` is the form ``make check`` would use, exit code and all."""
    assert generate_stato.main(["generate_stato.py", "--check"]) == 0


def test_a_milestone_that_promises_a_payment_does_not_close_the_debt(
    tmp_path: Path, generate_stato: ModuleType
) -> None:
    """Only a decision record pays a debt; a proposal that describes the payment has promised it.

    Found on 2026-09-11: ``STATO.md`` said «saldato da M12.1» of ADR 0036 §12 while M12.1 was still
    a ``Proposta``, because its spec names the section title its ADR *will* carry. A restart point
    that closes a debt nobody has paid is the lie this document exists to prevent.
    """
    write(tmp_path / "docs" / "adr" / "0001-uno.md", DEBT)
    milestone(
        tmp_path,
        "M2.1",
        state="Proposta",
        body="l'ADR di questa milestone avrà una sezione «Il debito di ADR 0001 §3, saldato»",
    )

    (debt,) = generate_stato.dated_debts(tmp_path)

    assert debt.open


# ----------------------------------------------------------------------------------------
# What may change after the proof (decision 43 of the review after the red CI of 0bc3278)
# ----------------------------------------------------------------------------------------

GENERATOR = "generate_stato"
LOADERS = frozenset({"import_module", "spec_from_file_location", "__import__", "run_path"})
"""The calls that load a module by a name or a path written as a string."""


def importers(paths: Iterable[Path]) -> list[Path]:
    """The files among ``paths`` that load the generator of STATO: an ``import`` or a ``from …
    import`` that names it, or a call that loads a module by a string that names it. A word in a
    docstring is no import."""
    found: list[Path] = []
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                named = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                named = [node.module or "", *(alias.name for alias in node.names)]
            elif (
                isinstance(node, ast.Call)
                and getattr(node.func, "attr", getattr(node.func, "id", "")) in LOADERS
            ):
                named = [
                    argument.value
                    for argument in node.args
                    if isinstance(argument, ast.Constant) and isinstance(argument.value, str)
                ]
            else:
                continue
            if any(GENERATOR in name for name in named):
                found.append(path)
                break
    return found


def what_the_proof_runs(root: Path) -> list[Path]:
    """The code a proof by hand sees: every module of ``src/``, and every script of a proof."""
    return [*sorted((root / "src").rglob("*.py")), *sorted((root / "scripts").glob("prova_*.py"))]


def test_nothing_a_proof_runs_imports_the_generator_of_stato() -> None:
    """Decision 43, which revises decision 87 of M13.10 openly in one point only: after the proof
    of a branch only ``docs/`` and ``tests/`` change — **and ``scripts/generate_stato.py``**,
    because nothing the proof ran loads it, so what the proof saw cannot change with it. The rest of
    ``scripts/`` does not: a script of a proof imports its siblings."""
    root = SCRIPT.parents[1]
    looked = what_the_proof_runs(root)

    assert len(looked) > 100 and any(path.name.startswith("prova_") for path in looked)
    assert importers(looked) == []


@pytest.mark.parametrize(
    ("where", "written"),
    [
        ("scripts/prova_m99.py", "import generate_stato\n"),
        ("scripts/prova_m99.py", "import generate_stato as stato\n"),
        ("scripts/prova_m99.py", "from generate_stato import dated_debts\n"),
        (
            "src/ela/uno.py",
            "import importlib\nimportlib.import_module('generate_stato')\n",
        ),
        (
            "src/ela/uno.py",
            "import importlib.util\n"
            "importlib.util.spec_from_file_location('x', 'scripts/generate_stato.py')\n",
        ),
    ],
)
def test_a_module_or_a_script_of_a_proof_that_imports_it_is_found(
    tmp_path: Path, where: str, written: str
) -> None:
    write(tmp_path / where, written)
    write(tmp_path / "src" / "ela" / "due.py", '"""Read ``scripts/generate_stato.py``."""\n')

    assert importers(what_the_proof_runs(tmp_path)) == [tmp_path / where]
