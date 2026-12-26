"""ADR 0047 and the running code describe the same terminal, the same rows and the same totals.

This is where the **pin on today's totals** lives since M13.2 (the precedent of M13.1 dec. K): an
ADR is immutable, so each older one keeps saying the number it saw, and the ADR that last changed a
number carries the assertion about the tree as it is now — the capabilities (eleven), the ones
that travel (four) and stay (seven), the rules, the ports (a twenty-seventh: the launcher) and the
routes.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from ela.permissions import TERMINAL_RUN, production_catalogue
from ela.tools.programs import PROGRAM_CHANGED, Programs
from ela.tools.terminal import TerminalRunTool
from ela.tools.verifiers import TerminalRunVerifier
from tests.contracts.protocols import port_protocols
from tests.docs.files_additions import rewritten_rows, rewritten_verifier_rows
from tests.docs.guided_ports import (
    ACCOUNT_CAPABILITIES,
    ACCOUNT_PORTS,
    FILE_CAPABILITIES,
    GUIDED_PORTS,
    PROJECT_CAPABILITIES,
    PROJECT_PORTS,
    STEPS_PORTS,
)
from tests.docs.test_adr_composition import coded_routes, routes_after_0048
from tests.docs.test_adr_filesystem import verifiers_today
from tests.docs.test_adr_placement import _rules_up_to
from tests.tools.terminals import no_programs
from tests.windows import OUTSIDE_THE_WINDOWS_JOB

ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = ROOT / "docs" / "adr"
ADR_PATH = ADR_DIR / "0047-terminal.md"
TOOL_ROW = re.compile(
    r"^\| `(terminal\.run)` \| `(\w+)` \| `([\w-]+)` \| (sì|no) \| (.+?) \| (.+?) \|$"
)
VERIFIER_ROW = re.compile(r"^\| `(terminal\.run)` \| `(\w+)` \| `([\w-]+)` \| (.+?) \| (.+?) \|$")
CODE = re.compile(r"`([^`]+)`")


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def conseguenze() -> str:
    return adr_text().split("## Conseguenze", 1)[1]


def codes(cell: str) -> frozenset[str]:
    return frozenset(CODE.findall(cell))


# ----------------------------------------------------------------------------------------
# The totals of today, pinned here because this ADR is the one that changed them
# ----------------------------------------------------------------------------------------


AFTER_0047 = (
    frozenset({"browser.read", "browser.act", "browser.guided"})
    | ACCOUNT_CAPABILITIES
    | FILE_CAPABILITIES
    | PROJECT_CAPABILITIES
)
"""What ADR 0052 added, and the ADRs after it, each pinning itself: this ADR keeps the totals it
saw."""


def test_the_capabilities_of_today_are_eleven_and_four_of_them_travel(tmp_path: Path) -> None:
    """The totals ADR 0047 saw: the pin on today's moved to ADR 0052 (``test_adr_browser.py``)."""
    catalogue = [spec.id for spec in production_catalogue().specs() if spec.id not in AFTER_0047]
    declared = [
        v.reads_the_machine
        for v in verifiers_today(tmp_path).verifiers()
        if v.capability_id not in AFTER_0047
    ]

    assert len(catalogue) == 11
    assert sorted(declared) == [False] * 4 + [True] * 7
    assert "**undici**" in conseguenze()
    assert "**quattro viaggiano, sette no**" in conseguenze()


def test_the_conseguenze_count_the_rules_the_ports_and_the_routes_of_today() -> None:
    text = conseguenze()

    assert "**cinquantasette**" in text
    assert len(_rules_up_to(57)) == 57  # rules 58 and 59 are ADR 0054's
    assert "**ventisette**" in text
    later = {
        "LocalBeat",
        "Browser",
        "TaskStop",
        *GUIDED_PORTS,
        *ACCOUNT_PORTS,
        *STEPS_PORTS,
        *PROJECT_PORTS,
    }  # and ADR 0063
    assert len(tuple(p for p in port_protocols() if p.__name__ not in later)) == 27
    assert "CommandLauncher" in {port.__name__ for port in port_protocols()}
    assert "**quarantotto**" in text
    assert len(coded_routes() - routes_after_0048()) == 48


# ----------------------------------------------------------------------------------------
# The rows this ADR writes
# ----------------------------------------------------------------------------------------


def test_the_tool_row_is_the_running_tool() -> None:
    """This ADR's row — or the row ADR 0066 (M13.9c) wrote again, whole, which wins: the terminal
    refuses the vault's program at the launch, and an accepted ADR is not rewritten."""
    rows = [match for line in adr_text().splitlines() if (match := TOOL_ROW.match(line))]

    (row,) = rows
    assert "terminal.vault_program" not in row.group(5), "the row of then is as it was"
    from tests.docs.test_adr_filesystem_up_to_the_home import added_codes

    _, class_name, name, idempotent, errors, numbers = rewritten_rows()["terminal.run"]
    assert class_name == TerminalRunTool.__name__
    assert name == "terminal-run"
    assert (idempotent == "sì") is TerminalRunTool.idempotent
    # The two codes ADR 0074 §12 adds (M13.17): the rows of ADR 0066 stay as they were.
    assert codes(errors) | added_codes()["terminal.run"] == TerminalRunTool.error_codes
    assert codes(numbers) == TerminalRunTool.audit_numbers


def test_the_verifier_row_is_the_running_verifier() -> None:
    rows = [match for line in adr_text().splitlines() if (match := VERIFIER_ROW.match(line))]
    verifier = TerminalRunVerifier(no_programs())

    (row,) = [match for match in rows if match.group(2) == TerminalRunVerifier.__name__]
    assert "terminal.vault_program" not in row.group(5), "the row of then is as it was"
    _, _, name, conditions, failures = rewritten_verifier_rows()["terminal.run"]
    assert name == verifier.name
    assert codes(conditions) == verifier.conditions
    assert codes(failures) == verifier.failure_codes - {
        code for code in verifier.failure_codes if code.startswith("verification.")
    }


def test_the_refusal_it_quotes_is_the_one_the_tool_gives(tmp_path: Path) -> None:
    """A message quoted in a document and nowhere else drifts the first time somebody edits it."""
    program = tmp_path.resolve() / "eco"
    program.write_text("#!/bin/sh\n", encoding="utf-8")
    program.chmod(0o755)
    entry = str(program).lstrip("/")
    programs = Programs.fixed([entry])
    program.write_text("#!/bin/sh\necho altro\n", encoding="utf-8")

    problem = programs.problem(entry)

    assert problem is not None and problem.code == PROGRAM_CHANGED
    assert "changed after ELA started (an update, for instance): restart ELA to accept it" in (
        problem.message
    )
    assert "changed after ELA started (an update, for instance): restart ELA to accept it" in (
        adr_text()
    )


# ----------------------------------------------------------------------------------------
# What it revises, named where it is written
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "named",
    [
        "ADR 0045 §6-bis",
        "ADR 0029 §14",
        "ADR 0040 §5",
        "ADR 0038 §11",
        "ADR 0038 §16",
        "ADR 0026 §7",
        "`docs/adr/0045-filesystem-and-high.md:140`",
    ],
)
def test_it_names_every_line_it_revises_or_corrects(named: str) -> None:
    assert named in adr_text()


def test_the_revised_adrs_say_so_on_their_status_line() -> None:
    """The form of ADR 0046: a revised ADR is not rewritten, its «Stato:» line names who revises."""
    for revised in (
        "0029-screen-capture.md",
        "0038-work-protocol.md",
        "0040-node-windows.md",
        "0045-filesystem-and-high.md",
    ):
        text = (ADR_DIR / revised).read_text(encoding="utf-8")
        status = text.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]
        assert "ADR 0047" in status, revised


def test_it_names_the_new_channel_of_the_audit_and_says_why() -> None:
    """Domanda 2: «ADR 0047 lo nomina come canale nuovo dell'audit e dice perché»."""
    text = adr_text()

    assert "canale nuovo dell'audit" in text
    assert "solo interi" in text
    assert "fs.read" in text and "non lo adotta" in text


def test_it_writes_the_three_decided_questions_and_the_facts_found_aligning() -> None:
    text = adr_text()

    assert "un link dichiarato" in text.lower()
    assert "terminal.stopped" in text
    assert "M13.3" in text, "the debt of Windows, dated and handed on"
    assert "Misurato" in text and " ms" in text, "the time from the timeout to the empty group"


def test_the_capability_it_adds_is_the_last_of_the_catalogue() -> None:
    """The last of the catalogue it saw: the browser came after it, with ADR 0052."""
    specs = [spec.id for spec in production_catalogue().specs() if spec.id not in AFTER_0047]
    assert specs[-1] == TERMINAL_RUN


def test_the_debt_of_the_lone_surrogate_has_an_owner_a_day_and_a_milestone_that_names_it() -> None:
    """Review of M13.2, condition on decision 2: a debt no milestone takes is a hole, not a debt.
    The form of ADR 0035 §7 — the owner and the day —, and the owner's own page naming it among
    what it must close. The Windows debt of §13 has the same owner and the same need."""
    text = adr_text()
    owner = (ROOT / "docs" / "milestones" / "M13.3.md").read_text(encoding="utf-8")

    assert "### 16. Un debito datato: il surrogato isolato fuori dal piano" in text
    assert "**Debito a carico di M13.3**, dichiarato il **2026-09-24**" in text
    assert "ADR 0047 §16" in owner
    assert "ADR 0047 §13" in owner


def test_it_writes_what_the_review_decided_with_its_measures() -> None:
    """Decisions 4 and 5 of the review: the absent program has a code of its own, the hash runs in
    a thread with the measure that justifies it, and the limits of an argument are two, with the
    residual the check cannot take written down and explained."""
    text = adr_text()

    for fact in (
        "`terminal.program_gone`",
        "`asyncio.to_thread`",
        "119,5 ms",
        "1 048 412",
        "MAX_ARG_STRLEN",
        "**Il residuo**",
    ):
        assert fact in text, fact


MILESTONES = ROOT / "docs" / "milestones"
WINDOWS_ONLY = re.compile(r"machines\.WINDOWS")
"""How a test reserves itself to Windows in this suite, read as source: it needs the system Windows
of the one place, ``tests/machines.py`` (M9.5; until 2026-11-17 a ``skipif`` on
``platform.system()``). The kernel of Windows, ``WINDOWS_KERNEL``, is not the system."""


def test_the_two_debts_of_the_census_have_an_owner_a_day_and_a_page_that_names_them() -> None:
    """The review's decisions 2 and 3 on the census of skips, in the form of ADR 0035 §7. The
    second owner was named since 2026-09-09 and registered nowhere: M9.5 is its registration."""
    text = adr_text()
    owner = (MILESTONES / "M13.3.md").read_text(encoding="utf-8")
    discipline = (MILESTONES / "M9.5.md").read_text(encoding="utf-8")

    assert "### 17. Un debito datato: i test di Windows che nessun job raccoglie" in text
    assert "**Debito a carico di M13.3**, dichiarato il **2026-09-24**, dal censimento" in text
    assert (
        "### 18. Un debito datato: gli skip sul sistema che il test copre, che nessuno vede" in text
    )
    assert (
        "**Debito a carico di M9.5, la milestone sulla disciplina della suite**, dichiarato il "
        "**2026-09-24**"
    ) in " ".join(text.split())
    assert "ADR 0047 §17" in owner
    assert "- **Stato:** **Implementata**" in discipline, (
        "M9.5 took the debt, and paid it (ADR 0069 §1)"
    )
    for inherited in ("ADR 0047 §18", "ADR 0041 §5", "test_microphone_smoke.py"):
        assert inherited in discipline, inherited


def needs_windows(tree: ast.Module) -> bool:
    """Whether a module carries a mark of the one place that needs the system Windows: a call of
    ``needs`` with ``machines.WINDOWS`` among its conditions — in its code, not in a string."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        called = node.func.attr if isinstance(node.func, ast.Attribute) else ""
        if called == "needs" and any(WINDOWS_ONLY.fullmatch(ast.unparse(one)) for one in node.args):
            return True
    return False


def reserved_to_windows(root: Path) -> set[str]:
    """Every test file under ``root / "tests"`` that reserves itself to Windows, from root: a test
    of it needs the system Windows, said in the one place (``tests/machines.py``, M9.5)."""
    return {
        path.relative_to(root).as_posix()
        for path in (root / "tests").rglob("test_*.py")
        if needs_windows(ast.parse(path.read_text(encoding="utf-8")))
    }


def left_out(job: str, reserved: set[str]) -> set[str]:
    """The files reserved to Windows that the job's ``pytest`` line does not name."""
    return reserved - set(job.split())


def test_every_test_of_windows_is_in_the_job_or_says_why_not() -> None:
    """ADR 0047 §17, turned round by M13.3 (form J): the debt is paid in ADR 0048. Every file of the
    suite reserved to Windows is named on the job's ``pytest`` line or written in
    ``tests.windows.OUTSIDE_THE_WINDOWS_JOB`` with its reason — and the equality also fails for an
    entry there that is no longer reserved to Windows, or that the job now names."""
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    (job,) = [line for line in workflow.splitlines() if "pytest" in line and "tests/node" in line]
    reserved = reserved_to_windows(ROOT)

    assert reserved, "no test is reserved to Windows any more: say so in an ADR"
    assert left_out(job, reserved) == set(OUTSIDE_THE_WINDOWS_JOB)
    assert all(reason.strip() for reason in OUTSIDE_THE_WINDOWS_JOB.values())
    assert "tests/tools/test_paths_windows.py" in reserved - left_out(job, reserved)
    for path in job.split():
        assert not path.startswith("tests/") or (ROOT / path).exists(), path


def test_the_turned_defence_sees_a_file_the_job_leaves_out(tmp_path: Path) -> None:
    """The negative case, on a fabricated suite: a file reserved to Windows that the job does not
    name is left out, one that it names is not, and a file reserved to another system is neither."""
    (tmp_path / "tests" / "x").mkdir(parents=True)
    skip = 'pytestmark = machines.needs(machines.WINDOWS, why="r")\n'
    (tmp_path / "tests" / "x" / "test_in.py").write_text(skip, encoding="utf-8")
    (tmp_path / "tests" / "x" / "test_out.py").write_text(skip, encoding="utf-8")
    (tmp_path / "tests" / "x" / "test_mac.py").write_text(
        skip.replace("WINDOWS", "DARWIN"), encoding="utf-8"
    )
    (tmp_path / "tests" / "x" / "test_kernel.py").write_text(
        skip.replace("WINDOWS", "WINDOWS_KERNEL"), encoding="utf-8"
    )
    reserved = reserved_to_windows(tmp_path)

    assert reserved == {"tests/x/test_in.py", "tests/x/test_out.py"}
    assert left_out("uv run pytest tests/node tests/x/test_in.py", reserved) == {
        "tests/x/test_out.py"
    }


PAYMENT = ROOT / "docs" / "adr" / "0069-suite-discipline.md"
PAID = "### 1. Il debito di ADR 0047 §18, saldato: un posto solo per gli skip, e la guardia"


def watches(root: Path) -> list[str]:
    """The files of ``root / "tests"`` that keep a watch on skips of their own — a function named
    ``skip_problems``, the model of ADR 0047 §18 —, found from the source."""
    guard = "def " + "skip_problems("  # in two pieces, or this file would be found as a guard
    return sorted(
        path.relative_to(root).as_posix()
        for path in (root / "tests").rglob("*.py")
        if guard in path.read_text(encoding="utf-8")
    )


def test_the_watch_on_skips_is_the_guard_of_the_one_place() -> None:
    """ADR 0047 §18, turned round by M9.5 (ADR 0069 §1): the watch of ``test_terminal_limits.py``
    and its copies are gone, the guard is the hook of ``tests/conftest.py`` for every test of the
    suite, and the payment is a section of the ADR that paid."""
    conftest = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")

    assert PAID in PAYMENT.read_text(encoding="utf-8")
    assert watches(ROOT) == []
    assert "machines.guard(item)" in conftest and "def pytest_runtest_setup" in conftest


def test_a_watch_of_its_own_written_again_is_seen(tmp_path: Path) -> None:
    """The negative case, on a suite built here."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def " + "skip_problems(t): ...\n")

    assert watches(tmp_path) == ["tests/test_x.py"]
