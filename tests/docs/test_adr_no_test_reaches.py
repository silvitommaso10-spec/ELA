"""ADR 0078 (M7.1b): no test reaches what is not its own — held to the tree.

The rule it writes is the fence's (``judge_a_test`` of ``tests/script_fences.py``), with the words
of M7.1 for the world and a closed port, with the address and M7.1b, for the loopback; the run of
diagnosis it names by id; the marks it writes on the «Stato:» lines of the four ADRs it revises;
what it says the fence does not see, said in ``tests/conftest.py`` too; and its row in the index.
"""

from __future__ import annotations

import re
import socket
from pathlib import Path

import pytest

from tests import script_fences

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs" / "adr"
ADR_PATH = ADRS / "0078-no-test-reaches-what-is-not-its-own.md"
INDEX_ROW = re.compile(
    r"^\| \[0078\]\(0078-no-test-reaches-what-is-not-its-own\.md\) \| (.+?) \| (.+?) \|$",
    re.MULTILINE,
)
REVISED = ("0020-provider-anthropic.md", "0023-composition-root-and-api.md")
REVISED_TOO = ("0025-phase-8-debts.md", "0039-node-macos.md")
NOT_SEEN = ("processi figli", "`gethostbyname`", "datagramma", "`_socket.socket`", "dominio Unix")
"""What §5 names, in the words of the ADR."""
NOT_SEEN_IN_CONFTEST = ("child processes", "``gethostbyname``", "datagram", "``_socket.socket``")


def text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def status_of(adr: str) -> str:
    return adr.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


CI_RUN = "46903637027"
JOBS = ("143539701572", "143539701130", "143550873220", "143539701674")
"""Ubuntu, Windows, macOS at its second attempt, and the macOS job of the first attempt that never
started."""


def test_it_is_accepted_after_the_proof_of_its_branch_and_names_the_runs_that_hold_it() -> None:
    """Decisions 30 and 39: accepted after the proof of the branch passed, in a commit of its own;
    the hand of the proof saw nothing of it, and the runs that hold it are named by id — the run of
    diagnosis, and R7 in the Windows job, the only one it runs in."""
    said = " ".join(status_of(text()).split())

    assert said.startswith("**Accettata** il **2026-12-02**")
    assert "`~/Downloads/prova-m13.14b-20261202-183441.txt`: 6 PASSATI al primo giro" in said
    assert "**La mano della prova non ha visto niente di lui**" in said
    assert "il giro di diagnosi 46889567870" in said
    assert f"CI {CI_RUN} a `3386bd0`" in said
    for job in JOBS:
        assert job in said, job
    assert "gira solo nel job di Windows, 143539701130" in said
    assert "dopo quei giri sono cambiati solo `docs/` e `tests/`" in said
    found = INDEX_ROW.search((ADRS / "README.md").read_text(encoding="utf-8"))
    assert found is not None and found.group(2) == "Accettata"


def test_the_adrs_it_revises_carry_the_mark() -> None:
    for name in (*REVISED, *REVISED_TOO):
        status = status_of((ADRS / name).read_text(encoding="utf-8"))
        assert "**Rivista da ADR 0078 (M7.1b)** il 2026-12-02" in status, name


def test_the_rule_it_writes_is_the_fence_s() -> None:
    said = " ".join(text().split())
    assert "`judge_a_test` di `tests/script_fences.py`" in said
    assert script_fences.judge_a_test.__module__ == "tests.script_fences"

    with socket.socket() as sock:
        with pytest.raises(AssertionError, match=script_fences.NO_NETWORK):
            script_fences.judge_a_test(sock, ("192.0.2.1", 9))
        with pytest.raises(ConnectionRefusedError, match=r"127\.0\.0\.1:9.*M7\.1b"):
            script_fences.judge_a_test(sock, ("127.0.0.1", 9))


def test_what_the_fence_does_not_see_is_said_here_and_in_the_conftest() -> None:
    section = text().split("### 5.", 1)[1].split("### 6.", 1)[0]
    conftest = " ".join((ROOT / "tests" / "conftest.py").read_text(encoding="utf-8").split())

    assert [one for one in NOT_SEEN if one not in section] == []
    assert [one for one in NOT_SEEN_IN_CONFTEST if one not in conftest] == []
    assert "non si chiama «nessun test apre un socket»" in " ".join(section.split())
