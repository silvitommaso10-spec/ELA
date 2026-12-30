"""La prova a mano di M4.3b: un sì che scade davvero (la sezione 41 di ``docs/GETTING_STARTED.md``).

    uv run python scripts/prova_m4_3b.py               # dalla cartella di ELA, con ELA spenta
    uv run python scripts/prova_m4_3b.py --out FILE

**La guida è la fonte di verità.** Lo script legge dalla sezione 41 i blocchi con il marcatore
sopra, ``<!-- prova: N.tipo -->``, con il lettore di ``scripts/prova_m6_3c.py``, e ne usa il
confronto «a parole intere e in ordine», il rapporto, i comandi con il loro limite e il client
dell'API. ``tests/docs/test_prova_m4_3b.py`` tiene allineati la sezione e lo script. I suoi tipi:

* ``richiede``: ciò che la prova vuole dal mondo, una riga per cosa, nel vocabolario di
  :data:`REQUIRED`. La prima che manca **ferma la prova** — FERMATO, con che cosa ha trovato —: il
  resto misurerebbe un'altra cosa, e non è un difetto di ELA;
* ``mano``: ciò che Tommaso fa a mano, detto, e poi Invio;
* ``comando``, ``atteso`` e ``assente``, come nella sezione 36; ogni ``ela task run`` ha un limite,
  :data:`RUN_LIMIT` secondi;
* ``sì``: lo script chiede a Tommaso se risponde sì alla domanda che ha appena stampato, e con un
  sì lancia le righe del blocco; con un no la prova si ferma;
* ``aspetta``: i secondi del blocco;
* ``occhio``: una domanda all'occhio di Tommaso, sì o no.

**Un passo FALLITO ferma la prova**: ogni passo parte da ciò che il passo prima ha lasciato. Il task
è uno solo, quello del passo 3, e ``<id>`` è il suo; ``<approval-id>`` è la domanda che aspetta,
letta dall'API quando serve.

**Il commit si confronta con** :data:`BRANCH` **per nome**, dopo un ``git fetch``: la prova si fa
con ``git checkout --detach``, e una testa staccata non ha un ramo a monte da chiedere a git.

Lo script non apre il ``.env`` né il database: l'indirizzo e il token li legge il client di ``ela``,
come in ogni comando, e il database lo guarda soltanto ``alembic current``, al passo 1, che legge a
che migrazione è. Nessuna chiamata a un modello. Tutto va anche nel file, in ``~/Downloads``.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Final

sys.path.insert(0, str(Path(__file__).resolve().parent))

import prova_m6_3c as base  # noqa: E402 — a sibling in scripts/, which is not a package

ROOT = base.ROOT
GUIDE = base.GUIDE
HEADING = "## 41. "
KINDS: Final = ("richiede", "mano", "comando", "atteso", "assente", "sì", "aspetta", "occhio")
LOOKS: Final[Mapping[str, str]] = {
    "occhio": "una domanda all'occhio di Tommaso, sulla domanda che ELA gli rifà",
}
"""The kinds of block that ask Tommaso's eye (M13.10b): before each, in its step, a block of
:data:`SHOWS` (``tests/docs/test_prova_eyes.py``)."""
SHOWS: Final[Mapping[str, str]] = {
    "comando": (
        "stampa la domanda com'è in ela approvals, con la riga why I ask: la stessa frase che il "
        "telefono mostra sotto «Perché te lo chiedo»"
    ),
}
BRANCH: Final = "origin/m4.3b-un-si-che-scade"
SECONDS: Final = 60
"""What ``ELA_AUTHORIZATION_TTL_SECONDS`` is set to for this proof, as the question must say it."""
RUN: Final = " task run "
RUN_LIMIT: Final = 120
"""The guard of every ``ela task run`` of the proof, in seconds: a guard, and not a measure."""
CREATE: Final = " task create "
APPROVAL_ID: Final = "<approval-id>"
AT_THE_HEAD: Final = "(head)"
"""What ``alembic current`` writes beside a revision this code has no migration after."""
COMPANION: Final = "COMPANION"
SAID_NO: Final = "hai risposto no: il resto della prova non avrebbe niente da misurare"
AFTER: Final = (
    "Alla fine, comunque sia andata: spegni ELA, se l'hai accesa con "
    "ELA_AUTHORIZATION_TTL_SECONDS=60; torna al branch di prima, con git checkout - e "
    "uv sync --locked; e riaccendila, se prima era accesa, senza la variabile: uv run ela serve"
)
"""The last line, whatever the proof said: the variable must not outlive it."""


# ----------------------------------------------------------------------------------------
# What the proof requires of the world: each check says what is wrong, or nothing
# ----------------------------------------------------------------------------------------


@dataclass
class Proof:
    """What every step shares: the report, Tommaso's answers, the one task, and the output of the
    last block of commands."""

    report: base.Report
    ask: base.Ask
    task_id: str | None = None
    last: str = ""


def asked(question: Callable[[base.Api], Any]) -> Any:
    """What ELA's API answers, through a client opened and closed for it."""
    api = base.Api()
    try:
        return question(api)
    finally:
        api.close()


def git(*arguments: str) -> str:
    done = subprocess.run(
        ["git", *arguments], cwd=ROOT, capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(arguments)}: {done.stderr.strip()}")
    return done.stdout.strip()


def off_the_branch(proof: Proof) -> str | None:
    """The commit checked out against the branch on ``origin``, by its name: a detached head has no
    upstream to ask git for."""
    git("fetch", "--quiet", "origin")
    head, wanted = git("rev-parse", "HEAD"), git("rev-parse", f"refs/remotes/{BRANCH}")
    return None if head == wanted else f"qui c'è {head[:7]}, e {BRANCH} è a {wanted[:7]}"


def dirty(proof: Proof) -> str | None:
    changed = git("status", "--porcelain")
    return f"git status --porcelain dice: {'; '.join(changed.splitlines())}" if changed else None


def off_the_head(proof: Proof) -> str | None:
    """A database behind this code's migrations, or ahead of them: ELA starts with one ahead, and
    nothing else would say it."""
    done = base.run("uv run alembic current")
    if done.returncode == 0 and AT_THE_HEAD in done.stdout:
        return None
    said = (done.stdout + done.stderr).strip().splitlines()
    return f"dice «{said[-1].strip() if said else 'niente'}»"


def silent(proof: Proof) -> str | None:
    return None if asked(lambda api: api.get("/health")) is not None else "non risponde"


def a_node(proof: Proof) -> str | None:
    return "un nodo è disponibile: spegnilo" if asked(base.node_available) else None


def no_phone(proof: Proof) -> str | None:
    phones = [
        one
        for one in asked(lambda api: api.get("/devices"))
        if one["role"] == COMPANION and one["revoked_at"] is None
    ]
    return None if phones else "nel registro non c'è un telefono: arruolalo (§13)"


def questions(proof: Proof) -> str | None:
    waiting = asked(lambda api: api.get("/approvals"))
    return f"ne aspettano {len(waiting)}: rispondi, e rilancia la prova" if waiting else None


def another_duration(proof: Proof) -> str | None:
    """The duration the ELA that answers gives a yes, read from its own question."""
    seconds = the_question(proof)["grant_seconds"]
    if seconds == SECONDS:
        return None
    return f"dice {seconds} secondi: riaccendi ELA con la riga del passo 2, e rilancia la prova"


REQUIRED: Final[Mapping[str, Callable[[Proof], str | None]]] = {
    f"il commit è quello di {BRANCH}": off_the_branch,
    "l'albero è pulito": dirty,
    "uv run alembic current dice (head)": off_the_head,
    "ELA risponde": silent,
    "nessun nodo è disponibile": a_node,
    "un telefono è arruolato": no_phone,
    "nessuna domanda aspetta": questions,
    f"la domanda dice che un sì vale {SECONDS} secondi": another_duration,
}
"""The vocabulary of ``richiede``: the line of the guide, and the check that says what is wrong."""


def requirements(number: int, block: base.Block, proof: Proof) -> None:
    """Each line of the block, in order. The first one missing stops the proof; a check that raises
    is missing too, with what it said."""
    for what in block.lines:
        if what not in REQUIRED:
            raise ValueError(f"step {number}: {what!r} is not in the vocabulary of richiede")
        try:
            wrong = REQUIRED[what](proof)
        except Exception as error:  # noqa: BLE001 — every miss is reported with what it said
            wrong = f"{type(error).__name__}: {error}"
        if wrong is not None:
            raise base.Stop(f"la prova richiede «{what}», e non è così — {wrong}")
        proof.report.passed(number, what)


# ----------------------------------------------------------------------------------------
# The steps
# ----------------------------------------------------------------------------------------


def the_question(proof: Proof) -> Mapping[str, Any]:
    """The question of the proof's task that waits for an answer now."""
    for one in asked(lambda api: api.get("/approvals")):
        if one["task_id"] == proof.task_id:
            return dict(one)
    raise base.Stop(f"il task {proof.task_id} non ha una domanda")


def filled(line: str, proof: Proof) -> str:
    line = line.replace(base.ID, proof.task_id or base.ID)
    if APPROVAL_ID in line:
        line = line.replace(APPROVAL_ID, str(the_question(proof)["id"]))
    return line


def failed(number: int, what: str, proof: Proof, output: str = "") -> None:
    """FALLITO, and the end of the proof: the steps after would start from another place."""
    proof.report.failure(number, what, output)
    raise base.Stop(what)


def commands(number: int, block: base.Block, proof: Proof) -> None:
    """The lines of the block, run as they are from the repository: ``proof.last`` is what they all
    printed."""
    report, proof.last = proof.report, ""
    for written in block.lines:
        line = filled(written, proof)
        report.say(f"    $ {line}")
        try:
            done = base.heard(line, base.run(line, RUN_LIMIT if RUN in line else None))
        except base.Overdue as late:
            failed(number, str(late), proof)
        printed = done.stdout + done.stderr
        proof.last += printed
        for one in printed.rstrip("\n").splitlines():
            report.say(f"    | {one}")
        if done.returncode != 0:
            failed(number, f"«{line}» esce con {done.returncode}", proof)
        if CREATE in line:
            proof.task_id = base.created_id(done.stdout)
            report.say(f"    il task: {proof.task_id}")


def a_hand(number: int, block: base.Block, proof: Proof) -> None:
    proof.report.say(f"[{number}] A TE:")
    for line in block.lines:
        proof.report.say(f"    {line}")
    proof.ask(f"[{number}] Premi Invio quando hai fatto. ")


def an_expectation(number: int, block: base.Block, proof: Proof) -> None:
    absent = base.missing([filled(line, proof) for line in block.lines], proof.last)
    if absent:
        failed(number, f"mancano {absent}", proof, proof.last)
    proof.report.passed(number, "l'uscita è quella attesa")


def an_absence(number: int, block: base.Block, proof: Proof) -> None:
    said = [line for line in block.lines if line in proof.last]
    if said:
        failed(number, f"l'uscita dice {said}", proof, proof.last)
    proof.report.passed(number, f"l'uscita non dice {block.lines}")


def a_yes(number: int, block: base.Block, proof: Proof) -> None:
    if not base.yes_or_no(proof.ask, f"[{number}] Rispondi sì alla domanda qui sopra? (s/n) "):
        raise base.Stop(SAID_NO)
    commands(number, block, proof)


def a_wait(number: int, block: base.Block, proof: Proof) -> None:
    (seconds,) = block.lines
    proof.report.say(f"[{number}] aspetto {seconds} secondi: il sì scade")
    time.sleep(int(seconds))


def an_eye(number: int, block: base.Block, proof: Proof) -> None:
    question = " ".join(block.lines)
    proof.report.looked(
        number, question, base.yes_or_no(proof.ask, f"[{number}] {question} (s/n) ")
    )


DO: Final[Mapping[str, Callable[[int, base.Block, Proof], None]]] = {
    "richiede": requirements,
    "mano": a_hand,
    "comando": commands,
    "atteso": an_expectation,
    "assente": an_absence,
    "sì": a_yes,
    "aspetta": a_wait,
    "occhio": an_eye,
}
"""What each of :data:`KINDS` does."""


def a_step(number: int, todo: Sequence[base.Block], proof: Proof) -> None:
    proof.report.say()
    proof.report.say(f"—— passo {number} ——")
    for block in todo:
        DO[block.kind](number, block, proof)


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


def default_out() -> Path:
    return Path.home() / "Downloads" / f"prova-m4.3b-{datetime.now():%Y%m%d-%H%M%S}.txt"


def main(argv: Sequence[str] | None = None, ask: base.Ask = input) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="il file dell'uscita")
    arguments = parser.parse_args(argv)
    out = arguments.out or default_out()
    todo = base.steps(base.blocks(GUIDE.read_text(encoding="utf-8"), HEADING))
    with out.open("w", encoding="utf-8") as written:
        report = base.Report(written)
        report.say(f"La prova a mano di M4.3b, {datetime.now():%Y-%m-%d %H:%M:%S}")
        report.say(f"il file: {out}")
        proof = Proof(report, ask)
        base.walk(report, todo, lambda number, its: a_step(number, its, proof))
        report.say()
        report.verdict()
        report.say(AFTER)
        report.say(f"Il file: {out}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
