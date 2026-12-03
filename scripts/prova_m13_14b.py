"""La prova a mano di M13.14b: le parole del prodotto — la prova di tutto il branch
``riparazioni-piccole-di-dicembre``.

La sezione 36 di ``GETTING_STARTED.md``.

    uv run python scripts/prova_m13_14b.py               # contro l'ELA che gira
    uv run python scripts/prova_m13_14b.py --out FILE

**La guida è la fonte di verità.** Lo script legge dalla sezione 36 i blocchi con il marcatore
sopra, ``<!-- prova: N.tipo -->``, con il lettore di ``scripts/prova_m6_3c.py``, e ne usa il
confronto «a parole intere e in ordine», il rapporto e i comandi; il suo passo 2 è la prima corsa
del passo 2 della sezione 22, letta con la riga ``reason`` di
``scripts/prova_m13_1c_m13_1d_m9_6.py``. I suoi tipi:

* ``conteggio``: il conteggio di M10.3b sul ``.env`` di Tommaso, che lo fa lui — lo script stampa
  il comando, :data:`COUNT`, e aspetta Invio: non legge il ``.env``;
* ``occhio``: una domanda all'occhio di Tommaso — il numero che il conteggio stampa —, sì o no;
* ``mano``: ciò che Tommaso fa a mano — il riavvio di ELA dal branch —, detto, e poi Invio;
* ``comando`` e ``atteso``, come nella sezione 22;
* ``assente``: parole che l'uscita dell'ultimo comando non deve avere.

**In più fa un confronto suo** (il passo 1 della bozza della SPEC, che qui è il passo 2): **la
frase dice da quale codice gira ELA**. Una riga ``reason`` con la frase di prima del branch —
«(uv run ela diagnostics shows it)» — è un ELA acceso da un codice di prima: il passo è FALLITO con
quella ragione, «riavvia ELA dal branch», e la prova si ferma, invece di un difetto.

**Il passo 1** controlla ciò che la prova richiede al mondo — il commit, ELA che risponde,
``example.org`` fuori dai siti di ``browser.read``, letto nella riga ``scopes`` di
``GET /diagnostics`` —, con il lettore del passo 1 di M6.3c: la prima cosa che manca fa il passo 1
SALTATO, e lo script si ferma lì.

**Lo script non legge né scrive il** ``.env`` **e non apre il database**: parla con ELA solo dalla
CLI e dall'API. Tutto va anche nel file, in ``~/Downloads``.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Final

sys.path.insert(0, str(Path(__file__).resolve().parent))

import prova_m6_3c as base  # noqa: E402 — a sibling in scripts/, which is not a package
import prova_m13_1c_m13_1d_m9_6 as s22  # noqa: E402 — the same
import prova_m14_2 as planning  # noqa: E402 — the same

ROOT = base.ROOT
GUIDE = base.GUIDE
HEADING = "## 36. "
KINDS: Final = ("conteggio", "occhio", "mano", "comando", "atteso", "assente")
LOOKS: Final[Mapping[str, str]] = {
    "occhio": "una domanda all'occhio di Tommaso, sul numero che il conteggio ha stampato",
}
"""The kinds of block that ask Tommaso's eye (M13.10b): before each, in its step, a block of
:data:`SHOWS` (``tests/docs/test_prova_eyes.py``). The one question of this proof: the number of the
count, which the script does not read — the draft of the SPEC had none, and the count's answer was
Tommaso's alone."""
SHOWS: Final[Mapping[str, str]] = {
    "conteggio": "ti fa lanciare il conteggio, che stampa il numero sullo schermo",
}
COUNT: Final = (
    "grep -cE '^ELA_(OCR_LANGUAGES=[^[]|MODEL_ROUTES=the |MODEL_DEFAULT_ROUTE=the |NODE_NAME=the "
    "|(DB_URL|WORKSPACE_DIR|CAPTURE_DIR|NODE_STATE_DIR)=.*<home>)' .env"
)
"""The count of the SPEC of M10.3b («Ciò che si chiede a Tommaso»), character by character — held to
it, and to §36, by ``tests/docs/test_prova_m13_14b.py``: it prints a number and nothing of the
file."""
OUTSIDE_SITE: Final = "example.org"
"""The site of the plan of step 2: not a site of ``browser.read``, or step 2 means nothing."""
READ: Final = "browser.read"
BEFORE_THE_BRANCH: Final = "(uv run ela diagnostics shows it)"
"""The sentence of a denial of the rule ``SCOPE`` before M13.14b: said by an ELA started from a code
of before the branch."""
RESTART: Final = (
    "ELA gira da un codice di prima del branch — la frase dice «uv run ela diagnostics» —: "
    "riavvia ELA dal branch, e rilancia la prova"
)


# ----------------------------------------------------------------------------------------
# Step 1: what the proof requires of the world
# ----------------------------------------------------------------------------------------


def sites_of_read(diagnostics: Mapping[str, Any]) -> tuple[str, ...]:
    """The scope of ``browser.read``, as ``GET /diagnostics`` says it in ``scopes``."""
    scopes: Mapping[str, Sequence[str]] = diagnostics.get("scopes") or {}
    return tuple(scopes.get(READ, ()))


def outside(diagnostics: Mapping[str, Any]) -> bool:
    return OUTSIDE_SITE not in sites_of_read(diagnostics)


def preconditions(report: base.Report) -> bool:
    checks: list[tuple[str, base.Check]] = [
        (
            "il Mac è sull'ultimo commit del branch su origin, con l'albero pulito",
            lambda: planning.on_origin() is None,
        ),
        ("ELA risponde", lambda: base.Api().get("/health") is not None),
        (
            f"{OUTSIDE_SITE} non è fra i siti di {READ} (la riga scopes di GET /diagnostics)",
            lambda: outside(base.Api().get("/diagnostics")),
        ),
    ]
    return base.required(report, checks)


# ----------------------------------------------------------------------------------------
# Steps 2 and 3
# ----------------------------------------------------------------------------------------


@dataclass
class Proof:
    report: base.Report
    ask: base.Ask


@dataclass
class Turn:
    """What a step has done so far: its task, and the output of its last command."""

    task_id: str | None = None
    last: str = ""


def a_hand(number: int, block: base.Block, proof: Proof) -> None:
    proof.report.say(f"[{number}] A TE: {' '.join(block.lines)}")
    proof.ask(f"[{number}] Premi Invio quando hai fatto. ")


def a_count(number: int, block: base.Block, proof: Proof) -> None:
    proof.report.say(f"[{number}] A TE: {' '.join(block.lines)}")
    proof.report.say(f"    {COUNT}")
    proof.ask(f"[{number}] Premi Invio quando hai contato. ")


def an_eye(number: int, block: base.Block, proof: Proof) -> None:
    question = " ".join(block.lines)
    proof.report.looked(
        number, question, base.yes_or_no(proof.ask, f"[{number}] {question} (s/n) ")
    )


def a_command(number: int, line: str, turn: Turn, proof: Proof) -> None:
    """One line of the guide, run as it is from the repository; ``<id>`` the task of the step."""
    report = proof.report
    report.say(f"    $ {line}")
    done = base.heard(line, base.run(line))
    turn.last = done.stdout + done.stderr
    for printed in turn.last.rstrip("\n").splitlines():
        report.say(f"    | {printed}")
    if s22.CREATE in f" {line} ":
        turn.task_id = base.created_id(done.stdout)
        report.say(f"    il task: {turn.task_id}")


def before_the_branch(output: str) -> bool:
    """Whether the ``reason`` of ``ela task run`` is the sentence of before M13.14b."""
    reason = s22.run_row(output, "reason") or ""
    return BEFORE_THE_BRANCH in reason


def an_expectation(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    report = proof.report
    if before_the_branch(turn.last):
        report.failure(number, RESTART, turn.last)
        raise base.Stop(RESTART)
    wanted = [line.replace(base.ID, turn.task_id or base.ID) for line in block.lines]
    absent = base.missing(wanted, turn.last)
    if absent:
        report.failure(number, f"mancano {absent}", turn.last)
    else:
        report.passed(number, "l'uscita è quella attesa")


def an_absence(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    said = [line for line in block.lines if line in turn.last]
    if said:
        proof.report.failure(number, f"l'uscita dice {said}", turn.last)
    else:
        proof.report.passed(number, f"l'uscita non dice {block.lines}")


def a_step(number: int, todo: Sequence[base.Block], proof: Proof) -> None:
    report = proof.report
    report.say()
    report.say(f"—— passo {number} ——")
    turn = Turn()
    for block in todo:
        if block.kind == "conteggio":
            a_count(number, block, proof)
        elif block.kind == "occhio":
            an_eye(number, block, proof)
        elif block.kind == "mano":
            a_hand(number, block, proof)
        elif block.kind == "comando":
            for line in block.lines:
                a_command(number, line.replace(base.ID, turn.task_id or base.ID), turn, proof)
        elif block.kind == "atteso":
            an_expectation(number, block, turn, proof)
        elif block.kind == "assente":
            an_absence(number, block, turn, proof)


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


def default_out() -> Path:
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    return Path.home() / "Downloads" / f"prova-m13.14b-{stamp}.txt"


def main(argv: Sequence[str] | None = None, ask: base.Ask = input) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="il file dell'uscita")
    arguments = parser.parse_args(argv)
    out = arguments.out or default_out()
    todo = base.steps(base.blocks(GUIDE.read_text(encoding="utf-8"), HEADING))
    with out.open("w", encoding="utf-8") as written:
        report = base.Report(written)
        report.say(f"La prova a mano di M13.14b, {datetime.now():%Y-%m-%d %H:%M:%S}")
        report.say(f"il file: {out}")
        proof = Proof(report, ask)

        def step(number: int, its: list[base.Block]) -> None:
            a_step(number, its, proof)

        base.walk(report, {1: todo[1]}, step)
        if report.lost_at is None and report.stopped is None and preconditions(report):
            base.walk(report, {n: its for n, its in todo.items() if n != 1}, step)
        report.say()
        report.verdict()
        report.say(f"Il file: {out}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
