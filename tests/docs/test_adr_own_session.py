"""ADR 0076 — the suite runs in a session of its own (M9.5b) — held to the tree: a proposal until
the verification of the decisions 162 and 151, in the index with its state, the command it writes
the launcher's, the files and the tests it names there, and the point it puts in the account of
M17.3.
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


def test_it_is_a_proposal_until_the_verification_and_says_so() -> None:
    said = " ".join(status_of(text()).split())

    assert said.startswith("**Proposta**")
    assert "162" in said and "151" in said
    assert "nessuna prova a mano" in said.lower()


def test_the_index_names_it_with_its_state() -> None:
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert (
        "| [0076](0076-the-suite-in-its-own-session.md) | La suite gira in una sessione sua | "
        "Proposta |" in index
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
