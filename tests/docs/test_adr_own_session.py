"""ADR 0076 — the suite runs in a session of its own (M9.5b) — held to the tree: accepted after
the verification of the decisions 162 and 151, with the runs that hold it by id and what it still
only read; in the index with its state; the command it writes the launcher's; the files and the
tests it names there; and the point it puts in the account of M17.3.

***Accepted on 2026-12-01*** (decision 181 of the branch ``m13.11-il-browser-sul-pc``): until then
it was a proposal, and this file held that it said so and named the 162 and the 151.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests import own_session

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs" / "adr"
ADR_PATH = ADRS / "0076-the-suite-in-its-own-session.md"
M17_3 = ROOT / "docs" / "milestones" / "M17.3.md"
CITED_FILE = re.compile(r"`((?:tests|src|scripts|\.github)/[\w./-]+\.(?:py|yml|sh))`")
CITED_TEST = re.compile(r"`(test_[a-z0-9_]+)`")


def text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def status_of(adr: str) -> str:
    return adr.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


HELD_BY = (
    "46539894003",
    "`dd33ead`",
    "46545932958",
    "46545932967",
    "46545933002",
    "46545933831",
    "46545934094",
    "46539909244",
    "142296523143",
)
"""The runs that hold it, by id: the CI of the branch at ``dd33ead``, the five ``diag-verifica``,
the cuts, and the job with the red test that is not M9.5b's (decision 181)."""

STILL_READ = ("l'annullamento di un job", "`DYLD_INSERT_LIBRARIES`", "Linux")
"""What it read and did not measure (decision 177 (d))."""


def test_it_is_accepted_without_a_proof_by_hand_and_names_the_runs_that_hold_it() -> None:
    said = " ".join(status_of(text()).split())

    assert said.startswith("**Accettata** il **2026-12-01**")
    assert "nessuna prova a mano" in said.lower() and "`src/` e `apps/`" in said
    assert [run for run in HELD_BY if run not in said] == []
    assert "sei job macOS su sei senza un runner perso" in said and "17 persi su 24" in said
    assert "da 40 a 50" in said


def test_it_says_what_it_still_only_read() -> None:
    said = " ".join(status_of(text()).split())
    still = said.split("**Resta letto, non misurato**", 1)

    assert len(still) == 2, "the state line says what is still only read"
    assert [what for what in STILL_READ if what not in still[1]] == []


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0076](0076-the-suite-in-its-own-session.md) | La suite gira in una sessione sua | "
        "Accettata |" in index
    )


def test_it_says_it_comes_before_0075_and_what_main_would_have() -> None:
    said = " ".join(text().split())

    assert "prima dello 0075" in said
    assert "main avrebbe lo 0076 senza lo 0075" in said


def test_the_command_it_writes_is_the_launcher_s() -> None:
    assert f"`exec {own_session.COMMAND}`" in text()


def test_every_file_and_test_it_names_is_there() -> None:
    adr = text()
    files = set(CITED_FILE.findall(adr))
    tests = set(CITED_TEST.findall(adr))
    sources = "\n".join(
        path.read_text(encoding="utf-8") for path in (ROOT / "tests").rglob("test_*.py")
    )

    assert files and tests, "the ADR names the files and the tests that hold it"
    assert sorted(name for name in files if not (ROOT / name).exists()) == []
    assert sorted(name for name in tests if f"def {name}(" not in sources) == []


def test_why_a_session_of_its_own_is_enough_is_the_reading_and_the_runs() -> None:
    """Decision 163: the reading of the source, and the runs by id that measure it."""
    said = " ".join(text().split())

    assert "hissess == mysession" in said
    assert "45929738560" in said and "45929738415" in said


def test_what_it_declares_includes_the_point_in_the_account_of_m17_3_which_is_written_there() -> (
    None
):
    said = " ".join(text().split())
    point = " ".join(M17_3.read_text(encoding="utf-8").split())

    assert "M17.3" in said and "in conto" in said
    assert "ADR 0076" in point and "una sessione sua" in point
    for declared in ("Il lanciatore non uccide", "aspetta il figlio", "Linux"):
        assert declared in said, declared
