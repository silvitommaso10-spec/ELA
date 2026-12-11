"""La prova a mano di M13.11: il browser sul PC — S1, S2, la fermata e S4.

La sezione 37 di ``GETTING_STARTED.md``.

    uv run python scripts/prova_m13_11.py               # contro l'ELA che gira, dal Mac
    uv run python scripts/prova_m13_11.py --out FILE

**La guida è la fonte di verità.** Lo script legge dalla sezione 37 i blocchi con il marcatore
sopra, ``<!-- prova: N.tipo -->``, con il lettore di ``scripts/prova_m6_3c.py``, e ne usa il
confronto «a parole intere e in ordine», il rapporto e i comandi; il passo 1 controlla ciò che la
prova richiede al mondo con il lettore del passo 1 di M6.3c. **La prova non la fa un agente.** I
suoi tipi:

* ``pc``: un comando che Tommaso lancia **sul PC**, in PowerShell — lo script lo stampa e aspetta
  Invio: dal Mac non raggiunge il PC;
* ``mano``: ciò che Tommaso fa a mano — staccare il Mac, dare un sì —, detto, e poi Invio;
* ``occhio``: una domanda all'occhio di Tommaso, sì o no;
* ``comando`` e ``atteso``, come nella sezione 22; ``<id>`` è il task del passo;
* ``batteria``: il Mac a batteria — ``pmset -g batt`` — e la batteria almeno al 50 %
  (:data:`LEAST_BATTERY`): con il Mac a batteria i pesi mandano lo step sul PC; altrimenti il passo
  è SALTATO, e la prova si ferma;
* ``aspetta``: lo script aspetta che lo step del task si chiuda sul nodo — nessuno step ``RUNNING``
  — entro :data:`RUN_LIMIT`;
* ``ferma``: ``ela task run`` in sfondo; **appena il PC ha preso lo step** — il record ``STARTED``
  della presa, nei risultati del task: ``browser.act`` non si ripete da sé —, lo script manda lui il
  «ferma»; poi legge il risultato dello step: ``CANCELLED``, ``execution.stopped``, il punto non
  raggiunto. Uno step che ha agito prima del «ferma» fa il passo DA RIPETERE: il «ferma» è arrivato
  tardi;
* ``pagina`` (S4, ADR 0082): lo script legge da ``GET /tasks/{id}`` la pagina del task — **tenuta
  su un nodo**, non sul Core e non «in uso», con la sua fine —; altrimenti il passo è FALLITO, e la
  prova si ferma;
* ``uccisi`` (la 324 (b)): lo script legge ``killed`` nell'esito dello step: nessuno, PASSATO; dei
  nomi, FALLITO con i nomi — una chiusura sana sul PC non uccide niente (E2 ed E7, il 10 dicembre).

**Lo script non legge né scrive il** ``.env`` — **del Mac né del PC** — **e non apre il database**:
parla con ELA solo dalla CLI e dall'API. Tutto va anche nel file, in ``~/Downloads``.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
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
HEADING = "## 37. "
KINDS: Final = (
    "pc",
    "mano",
    "occhio",
    "comando",
    "atteso",
    "batteria",
    "aspetta",
    "ferma",
    "pagina",
    "uccisi",
)
LOOKS: Final[Mapping[str, str]] = {
    "occhio": "una domanda all'occhio di Tommaso, su ciò che ha davanti sul Mac o sul PC",
}
"""The kinds of block that ask Tommaso's eye (M13.10b): before each, in its step, a block of
:data:`SHOWS` (``tests/docs/test_prova_eyes.py``)."""
SHOWS: Final[Mapping[str, str]] = {
    "pc": "ti fa lanciare sul PC il comando la cui uscita la domanda chiede",
    "comando": "stampa sullo schermo l'uscita dei suoi comandi, la domanda compresa",
}
RUN_LIMIT: Final = 120
"""The guard of every wait of the proof, in seconds: the run of the guide, the step closed on the
node, the claim before the stop. A guard and not a measure (M13.9d, decision 84)."""
LEAST_BATTERY: Final = 50
"""The battery the steps on the PC want, at least, in per cent (the SPEC of the proof): the steps on
the PC are the ones with the Mac unplugged, and the proof does not run a Mac down."""
BROWSER: Final = "browser."
"""The capabilities of the browser: no live policy of one of them before the proof."""
NODE_TOOL: Final = "browser-read"
"""The tool a node declares only with the code of the branch (the SPEC of the proof)."""
STOPPED: Final = "execution.stopped"
NOT_REACHED: Final = "not_reached"
KILLED: Final = "killed"
"""The key of an outcome that names what the closings of its step killed (ADR 0075 §7)."""
CANCEL_REASON: Final = "la prova a mano di M13.11, la fermata sul PC"
PAUSE: Final = 0.2
PERCENT: Final = re.compile(r"(\d+)%")


# ----------------------------------------------------------------------------------------
# Step 1: what the proof requires of the world
# ----------------------------------------------------------------------------------------


def a_node_with_the_browser(devices: Sequence[Mapping[str, Any]]) -> bool:
    """Whether a node other than this machine declares :data:`NODE_TOOL`."""
    return any(
        NODE_TOOL in (device.get("available_tools") or ())
        for device in devices
        if device.get("name") != "local"
    )


def live_browser_policies(answer: Mapping[str, Any]) -> list[str]:
    """The live policies of a capability of the browser, by their short id."""
    return [
        str(policy.get("short"))
        for policy in answer.get("policies") or ()
        if str(policy.get("capability", "")).startswith(BROWSER)
    ]


def preconditions(report: base.Report) -> bool:
    checks: list[tuple[str, base.Check]] = [
        (
            "il Mac è sull'ultimo commit del branch su origin, con l'albero pulito",
            lambda: planning.on_origin() is None,
        ),
        ("ELA risponde", lambda: base.Api().get("/health") is not None),
        (
            f"un nodo che non è il Mac dichiara {NODE_TOOL} (il registro dei dispositivi)",
            lambda: a_node_with_the_browser(base.Api().get("/devices")),
        ),
        (
            "nessuna policy viva di una capability del browser",
            lambda: live_browser_policies(base.Api().get("/policies")) == [],
        ),
    ]
    return base.required(report, checks)


# ----------------------------------------------------------------------------------------
# The battery
# ----------------------------------------------------------------------------------------


def battery_percent(printed: str) -> int | None:
    """The battery of ``pmset -g batt``, in per cent, or ``None``."""
    found = PERCENT.search(printed)
    return None if found is None else int(found.group(1))


def the_battery() -> tuple[bool, int | None]:
    printed = subprocess.run(
        ["/usr/bin/pmset", "-g", "batt"], capture_output=True, text=True, check=False
    ).stdout
    return base.on_battery(), battery_percent(printed)


# ----------------------------------------------------------------------------------------
# The steps
# ----------------------------------------------------------------------------------------


@dataclass
class Proof:
    report: base.Report
    ask: base.Ask
    battery: Any = the_battery


@dataclass
class Turn:
    """What a step has done so far: its task, and the output of its last command."""

    task_id: str | None = None
    last: str = ""


def on_the_pc(number: int, block: base.Block, proof: Proof) -> None:
    proof.report.say(f"[{number}] SUL PC, in PowerShell, dalla cartella di ELA:")
    for line in block.lines:
        proof.report.say(f"    PS> {line}")
    proof.ask(f"[{number}] Premi Invio quando l'hai lanciato e hai letto la sua uscita. ")


def a_hand(number: int, block: base.Block, proof: Proof) -> None:
    proof.report.say(f"[{number}] A TE: {' '.join(block.lines)}")
    proof.ask(f"[{number}] Premi Invio quando hai fatto. ")


def an_eye(number: int, block: base.Block, proof: Proof) -> None:
    question = " ".join(block.lines)
    proof.report.looked(
        number, question, base.yes_or_no(proof.ask, f"[{number}] {question} (s/n) ")
    )


def a_battery(number: int, proof: Proof) -> None:
    unplugged, percent = proof.battery()
    if not unplugged:
        why = "il Mac è attaccato alla corrente: con la corrente i pesi tengono lo step sul Mac"
        proof.report.skipped(number, why)
        raise base.Stop(why)
    if percent is None or percent < LEAST_BATTERY:
        why = f"la batteria del Mac è al {percent} %, sotto il {LEAST_BATTERY} %"
        proof.report.skipped(number, why)
        raise base.Stop(why)
    proof.report.passed(number, f"il Mac a batteria, al {percent} %")


def a_command(number: int, line: str, turn: Turn, proof: Proof) -> None:
    """One line of the guide, run as it is from the repository; ``<id>`` the task of the step."""
    report = proof.report
    report.say(f"    $ {line}")
    done = base.heard(line, base.run(line, RUN_LIMIT))
    turn.last = done.stdout + done.stderr
    for printed in turn.last.rstrip("\n").splitlines():
        report.say(f"    | {printed}")
    if s22.CREATE in f" {line} ":
        turn.task_id = base.created_id(done.stdout)
        report.say(f"    il task: {turn.task_id}")


def an_expectation(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    wanted = [line.replace(base.ID, turn.task_id or base.ID) for line in block.lines]
    absent = base.missing(wanted, turn.last)
    if absent:
        proof.report.failure(number, f"mancano {absent}", turn.last)
    else:
        proof.report.passed(number, "l'uscita è quella attesa")


def running(detail: Mapping[str, Any]) -> bool:
    return any(step.get("state") == "RUNNING" for step in detail.get("steps") or ())


def a_wait(number: int, turn: Turn, proof: Proof, api: Any = None) -> None:
    """The step of the task closed on the node, within :data:`RUN_LIMIT`."""
    api = base.Api() if api is None else api
    deadline = time.monotonic() + RUN_LIMIT
    while time.monotonic() < deadline:
        if not running(api.get(f"/tasks/{turn.task_id}")):
            proof.report.passed(number, "lo step si è chiuso sul nodo")
            return
        time.sleep(PAUSE)
    why = f"lo step è ancora RUNNING dopo {RUN_LIMIT} s"
    proof.report.failure(number, why)
    raise base.Stop(why)


def outcome_of(results: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The outcome of the step — the result that is not the record of the claim."""
    found = [one for one in results if one.get("status") != "STARTED"]
    return found[-1] if found else None


def claimed(results: Sequence[Mapping[str, Any]]) -> bool:
    return any(one.get("status") == "STARTED" for one in results)


def stopped_without_acting(outcome: Mapping[str, Any] | None) -> bool:
    if outcome is None:
        return False
    error = outcome.get("error") or {}
    metadata = outcome.get("metadata") or {}
    return (
        outcome.get("status") == "CANCELLED"
        and error.get("code") == STOPPED
        and metadata.get("point") == NOT_REACHED
    )


def a_stop(number: int, turn: Turn, proof: Proof, api: Any = None) -> None:
    """``ela task run`` in the background; at the claim, the stop; then the outcome of the step."""
    api = base.Api() if api is None else api
    report = proof.report
    line = f"uv run ela task run {turn.task_id}"
    report.say(f"    $ {line}   (in sfondo)")
    background = base.started(line, alone=True)
    try:
        deadline = time.monotonic() + RUN_LIMIT
        while not claimed(api.get(f"/tasks/{turn.task_id}/results")):
            if time.monotonic() > deadline:
                why = f"il PC non ha preso lo step entro {RUN_LIMIT} s"
                report.failure(number, why)
                raise base.Stop(why)
            time.sleep(PAUSE)
        api.post(f"/tasks/{turn.task_id}/cancel", {"reason": CANCEL_REASON})
        report.say("    il PC ha preso lo step: il «ferma» è mandato")
        a_wait(number, turn, proof, api)
    finally:
        base.closed(background)
    outcome = outcome_of(api.get(f"/tasks/{turn.task_id}/results"))
    report.say(f"    il risultato: {outcome}")
    if stopped_without_acting(outcome):
        report.passed(number, "lo step è fermato senza aver agito, sul PC")
    elif outcome is not None and outcome.get("status") == "SUCCEEDED":
        report.to_repeat(number, "il PC ha agito prima del «ferma»: il «ferma» è arrivato tardi")
    else:
        report.failure(number, f"lo step non dice una fermata senza effetto: {outcome}")


def held_on_a_node(page: Mapping[str, Any] | None) -> bool:
    """The page of the task is held on a node — not on the Core, and not in use by a step."""
    return page is not None and page.get("machine") is not None and not page.get("in_use")


def a_page(number: int, turn: Turn, proof: Proof, api: Any = None) -> None:
    """S4: the page of the task, read from ``GET /tasks/{id}``, held on a node with its end."""
    api = base.Api() if api is None else api
    page = api.get(f"/tasks/{turn.task_id}").get("page")
    proof.report.say(f"    la pagina: {page}")
    if held_on_a_node(page):
        until = page.get("until") or "la fine del task"
        proof.report.passed(number, f"la pagina è tenuta su {page['machine']}, fino a {until}")
        return
    why = f"la pagina del task non è tenuta su un nodo: {page}"
    proof.report.failure(number, why)
    raise base.Stop(why)


def killed_by_the_closing(outcome: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    """What the closings of the step killed, as its outcome says it — ``{}`` for nothing, and
    ``None`` with no outcome to read."""
    if outcome is None:
        return None
    return dict((outcome.get("output") or {}).get(KILLED) or {})


def the_killed(number: int, turn: Turn, proof: Proof, api: Any = None) -> None:
    """The 324 (b): ``killed`` in the outcome of the step that ran on the PC."""
    api = base.Api() if api is None else api
    killed = killed_by_the_closing(outcome_of(api.get(f"/tasks/{turn.task_id}/results")))
    if killed is None:
        proof.report.failure(number, "lo step non ha un esito da leggere")
    elif killed:
        proof.report.failure(number, f"la chiusura sul PC ha ucciso: {killed}")
    else:
        proof.report.passed(number, "la chiusura sul PC non ha ucciso niente")


def a_step(number: int, todo: Sequence[base.Block], proof: Proof) -> None:
    report = proof.report
    report.say()
    report.say(f"—— passo {number} ——")
    turn = Turn()
    for block in todo:
        if block.kind == "pc":
            on_the_pc(number, block, proof)
        elif block.kind == "mano":
            a_hand(number, block, proof)
        elif block.kind == "occhio":
            an_eye(number, block, proof)
        elif block.kind == "batteria":
            a_battery(number, proof)
        elif block.kind == "comando":
            for line in block.lines:
                a_command(number, line.replace(base.ID, turn.task_id or base.ID), turn, proof)
        elif block.kind == "atteso":
            an_expectation(number, block, turn, proof)
        elif block.kind == "aspetta":
            a_wait(number, turn, proof)
        elif block.kind == "ferma":
            a_stop(number, turn, proof)
        elif block.kind == "pagina":
            a_page(number, turn, proof)
        elif block.kind == "uccisi":
            the_killed(number, turn, proof)


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


def default_out() -> Path:
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    return Path.home() / "Downloads" / f"prova-m13.11-{stamp}.txt"


def main(argv: Sequence[str] | None = None, ask: base.Ask = input) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="il file dell'uscita")
    arguments = parser.parse_args(argv)
    out = arguments.out or default_out()
    todo = base.steps(base.blocks(GUIDE.read_text(encoding="utf-8"), HEADING))
    with out.open("w", encoding="utf-8") as written:
        report = base.Report(written)
        report.say(f"La prova a mano di M13.11, {datetime.now():%Y-%m-%d %H:%M:%S}")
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
