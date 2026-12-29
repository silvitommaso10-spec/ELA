"""ADR 0090 (M4.3b): a yes that really expires — held to the tree.

The three decisions are read against the code that takes them: the end of a grant counted from the
answer, the sentence of the question that came back, the model a guided session may start with. The
edge of the hour is declared, and its fourth row — the 500 — is held to the table it says it is not
in. Then the marks on the «Stato:» lines of the ADRs it revises, and its row in the index.
"""

from __future__ import annotations

import inspect
import re
from datetime import timedelta
from pathlib import Path

from ela.api.app import FAILURES
from ela.executive import DEFAULT_ASSIGNMENT_TTL, AssignmentRefusedError
from ela.permissions import (
    CHECKS,
    DEFAULT_AUTHORIZATION_TTL,
    DEFAULT_DECISION_TTL,
    authorization_from_approval,
    end_of_a_yes,
)
from ela.permissions import expired_yes as sentence
from ela.ports import GUIDED_ROUTE_CHANGED
from ela.tools.guided import NAMED_MODEL, BrowserGuidedTool
from tests.domain.examples import LATER, SINGLE_USE_AUTHORIZATION

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs" / "adr"
ADR_PATH = ADRS / "0090-a-yes-that-really-expires.md"
INDEX_ROW = re.compile(
    r"^\| \[0090\]\(0090-a-yes-that-really-expires\.md\) \| (.+?) \| (.+?) \|$", re.MULTILINE
)
REVISED = {
    "0012-authorizations.md": "§2 — il grant scade a `responded_at + ttl`",
    "0038-work-protocol.md": "§11 — un `run` può produrre `AssignmentRefusedError`",
    "0048-travelling-action.md": "§14 — «180 s con i default» vale finché al sì restano almeno",
    "0062-policies.md": "«e ogni domanda che torna perché il sì è scaduto»",
}
"""What each revised ADR says on its «Stato:» line, beside the name of this one."""


def text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int) -> str:
    """The ``### number.`` section, on one line."""
    return " ".join(re.split(r"^### \d+\. ", text(), flags=re.MULTILINE)[number].split())


def status_of(adr: str) -> str:
    return adr.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


CI_RUN = "52175003315"
JOBS = ("161338782485", "161338782823", "161348611394", "161338782761")
"""Ubuntu, Windows, macOS at its second attempt, and the macOS job of the first attempt that never
started."""
UNSEEN = (
    "il modello di una sessione guidata (§3), il nodo spento, il bordo dell'ora (§4) e una policy"
)


def test_it_is_accepted_after_its_proof_and_says_what_the_hand_did_not_see() -> None:
    """Decisions 42 and 43: a proposal with the code, accepted after the proof passed, in a commit
    of its own; its state line says what the hand saw, what only the suite holds, in which runs, by
    id, and what changed after them."""
    said = " ".join(status_of(text()).split())

    assert said.startswith("**Accettata** il **2026-12-28**")
    assert "`scripts/prova_m4_3b.py`" in said and "sezione 41" in said
    assert "`~/Downloads/prova-m4.3b-20261228-002329.txt`" in said
    assert "15 PASSATI al primo giro, 0 FALLITI, 0 no, 0 SALTATI" in said
    assert f"**La mano non ha visto** {UNSEEN}: **li tiene la suite**" in said
    assert f"CI {CI_RUN} a `3c9735e`" in said
    for job in JOBS:
        assert job in said, job
    assert "dopo quei giri cambiano solo `docs/` e `tests/`" in said
    found = INDEX_ROW.search((ADRS / "README.md").read_text(encoding="utf-8"))
    assert found is not None and found.group(2) == "Accettata"


def test_the_length_of_a_yes_is_counted_from_its_answer_and_no_check_was_added() -> None:
    said = section(1)
    source = inspect.getsource(authorization_from_approval)

    assert "`expires_at = approval.responded_at + ttl`" in said
    assert "expires_at=end_of_a_yes(approval.responded_at, ttl)" in source
    assert end_of_a_yes(LATER, DEFAULT_AUTHORIZATION_TTL) == LATER + DEFAULT_AUTHORIZATION_TTL
    assert "Non c'è un controllo nuovo in `CHECKS`" in said
    assert len(CHECKS) == 8, "ADR 0012 §2: eight checks, in order"


def test_the_sentence_it_quotes_is_the_one_the_question_says() -> None:
    grant = SINGLE_USE_AUTHORIZATION.model_copy(
        update={"expires_at": LATER + DEFAULT_AUTHORIZATION_TTL}
    )
    composed = sentence(grant, LATER, now=LATER + timedelta(days=1))

    assert composed is not None and f"> {composed}" in text()
    assert "per ogni capability" in section(2)


def test_the_model_is_compared_with_the_question_and_never_with_the_reservation() -> None:
    said = section(3)
    decided = inspect.getsource(BrowserGuidedTool._decided)  # noqa: SLF001

    assert f"`{GUIDED_ROUTE_CHANGED}`" in said and "`Prospect.named`" in said
    assert NAMED_MODEL == "model", "the key of the questions already stored"
    assert decided.index("_another_model(") < decided.index("_gestures.open(")
    assert "reservation.model" not in decided
    assert "`browser.guided_as_you`" in said


def test_the_edge_of_the_hour_is_declared_and_has_no_row_in_the_table_of_the_answers() -> None:
    said = section(4)

    assert "**Nessun margine in più**" in said
    assert timedelta(seconds=180) == DEFAULT_DECISION_TTL - DEFAULT_ASSIGNMENT_TTL
    assert "I 180 s che i default lasciano" in said, "ADR 0048 §14, and how it ends with the hour"
    assert "**Nessuna riga in `FAILURES`** per `AssignmentRefusedError`" in said
    assert AssignmentRefusedError not in {row.exception for row in FAILURES}
    assert "**Due cose sono in conto a `M14.1d`**" in said
    assert "](../milestones/M14.1d" not in text(), "its document is not in main: named, not linked"


def test_the_adrs_it_revises_carry_the_mark_and_are_the_ones_it_lists() -> None:
    listed = text().split("**Righe riviste**", 1)[1].split("\nLe altre conseguenze:", 1)[0]

    found = re.findall(r"^- \*\*ADR (\d{4})\*\*", listed, re.MULTILINE)
    assert found == [name[:4] for name in REVISED]
    for name, revised in REVISED.items():
        status = " ".join(status_of((ADRS / name).read_text(encoding="utf-8")).split())
        assert "**Rivista da ADR 0090 (M4.3b)** il 2026-12-27" in status, name
        assert revised in status, name
