"""La prova a mano di M13.11: il browser sul PC — S1, S2, la fermata e S4.

La sezione 37 di ``GETTING_STARTED.md``.

    uv run python scripts/prova_m13_11.py               # contro l'ELA che gira, dal Mac
    uv run python scripts/prova_m13_11.py --out FILE
    uv run python scripts/prova_m13_11.py --dal-passo 7 # di nuovo, da un passo (347)

**La guida è la fonte di verità.** Lo script legge dalla sezione 37 i blocchi con il marcatore
sopra, ``<!-- prova: N.tipo -->``, con il lettore di ``scripts/prova_m6_3c.py``, e ne usa il
confronto «a parole intere e in ordine», il rapporto e i comandi; il passo 1 controlla ciò che la
prova richiede al mondo con il lettore del passo 1 di M6.3c. **La prova non la fa un agente.** I
suoi tipi:

* ``pc``: un comando che Tommaso lancia **sul PC**, in PowerShell — lo script lo stampa e aspetta
  Invio: dal Mac non raggiunge il PC;
* ``mano``: ciò che Tommaso fa a mano — staccare il Mac, chiudere il coperchio —, detto, e poi
  Invio;
* ``occhio``: una domanda all'occhio di Tommaso, sì o no;
* ``sì`` e ``no`` (346, dal 2026-12-15): **il sì e il no restano di Tommaso** — lo script non li
  dà. Legge da ``GET /approvals`` la domanda del task, una sola; stampa il comando del blocco con i
  due id veri, da copiare così com'è; aspetta Invio, e rilegge da ELA: **una domanda ancora in
  attesa lo dice e richiede**, senza lanciare il blocco dopo; poi il task deve essere ``QUEUED``
  dopo il sì, ``DENIED`` dopo il no;
* ``comando`` e ``atteso``, come nella sezione 22; ``<id>`` è il task del passo, ``<dalle>`` l'ora
  in cui il passo è cominciato (350);
* ``schermo`` (349): i comandi, e la loro uscita **sullo schermo e non nel file** — il testo letto
  come Tommaso —; un comando finito in errore è FALLITO, con nel file la riga di ELA che dice il
  codice;
* ``batteria``: il Mac a batteria — ``pmset -g batt`` — e la batteria almeno al 50 %
  (:data:`LEAST_BATTERY`): con il Mac a batteria i pesi mandano lo step sul PC; altrimenti il passo
  è SALTATO, e la prova si ferma;
* ``aspetta``: lo script aspetta che lo step del task si chiuda sul nodo — nessuno step ``RUNNING``
  — entro :data:`RUN_LIMIT`;
* ``ferma``: ``ela task run`` in sfondo; **appena il PC ha preso lo step** — il record ``STARTED``
  della presa, nei risultati del task: ``browser.act`` non si ripete da sé —, lo script manda lui il
  «ferma»; poi legge il risultato dello step: ``CANCELLED``, ``execution.stopped``, e il nodo
  dell'errore quello della presa (344: il punto non raggiunto ELA lo scrive nei metadati del
  risultato, che l'API non serve). Uno step che ha agito prima del «ferma» fa il passo DA RIPETERE:
  il «ferma» è arrivato tardi;
* ``pagina`` (S4, ADR 0082): lo script legge da ``GET /tasks/{id}`` la pagina del task — **tenuta
  su un nodo**, non sul Core e non «in uso», con la sua fine —; altrimenti il passo è FALLITO, e la
  prova si ferma;
* ``sonno`` (358, dal 2026-12-23): quanto ha dormito il Mac, **letto dallo script dalle righe di**
  ``pmset -g log`` che il comando prima ha stampato, e non dall'occhio: il coperchio chiuso più di
  :data:`LID_CLOSED` in tutto, e **almeno un tratto di sonno sopra** :data:`NODE_GIVES_UP`, il tempo
  dopo il quale un nodo che non tiene niente è uscito di sicuro; altrimenti il passo è DA RIPETERE
  — la condizione che voleva non c'è stata, e del prodotto non dice niente;
* ``uccisi`` (la 324 (b)): lo script legge ``killed`` nell'esito dello step: nessuno, PASSATO; dei
  nomi, FALLITO con i nomi — una chiusura sana sul PC non uccide niente (E2 ed E7, il 10 dicembre).

**Dopo un FALLITO o un DA RIPETERE** (345, dal 2026-12-15) lo script non comincia il passo dopo:
chiede a Tommaso se ripetere il passo con un task nuovo — fino al terzo giro, e i PASSATO del
secondo e del terzo si contano lì — o fermare la prova. Il FALLITO resta contato. **Ogni chiave che
lo script legge da una risposta dell'API** è in :data:`READS`, con la rotta e il percorso nello
schema che la rotta serve — la guardia a mondo chiuso è ``tests/docs/test_prova_m13_11.py`` (344).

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
from dataclasses import dataclass, field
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
    "sì",
    "no",
    "schermo",
    "sonno",
)
LOOKS: Final[Mapping[str, str]] = {
    "occhio": "una domanda all'occhio di Tommaso, su ciò che ha davanti sul Mac o sul PC",
}
"""The kinds of block that ask Tommaso's eye (M13.10b): before each, in its step, a block of
:data:`SHOWS` (``tests/docs/test_prova_eyes.py``)."""
SHOWS: Final[Mapping[str, str]] = {
    "pc": "ti fa lanciare sul PC il comando la cui uscita la domanda chiede",
    "comando": "stampa sullo schermo l'uscita dei suoi comandi, la domanda compresa",
    "schermo": "stampa sullo schermo, e non nel file, l'uscita dei suoi comandi: il testo letto",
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
KILLED: Final = "killed"
"""The key of an outcome that names what the closings of its step killed (ADR 0075 §7)."""
CANCEL_REASON: Final = "la prova a mano di M13.11, la fermata sul PC"
PAUSE: Final = 0.2
PERCENT: Final = re.compile(r"(\d+)%")
APPROVAL_ID: Final = "<approval-id>"
"""The question of the task in a ``sì`` or a ``no``: read from ``GET /approvals`` (346)."""
SINCE: Final = "<dalle>"
"""The instant the step began, as ``pmset -g log`` writes it (350)."""
NODE_GIVES_UP: Final = 890
"""**The longest a node that holds nothing goes on without the Core**, in seconds (358 (a)): the Mac
fell asleep with the node's long poll in flight. Derived from the node's constants, and proved on
its cycle, by ``tests/docs/test_prova_m13_11.py``: a constant that moves makes that test red."""
LID_CLOSED: Final = 20 * 60
"""How long the lid stays closed in all, more than (358): the twenty minutes of the step."""
SLEEP_ROW: Final = re.compile(
    r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}) (Sleep|DarkWake|Wake)\s+(?!Requests)", re.M
)
"""A line of ``pmset -g log`` that says the Mac fell asleep or woke, in the dark or not."""
AFTER: Final[Mapping[str, str]] = {"sì": "QUEUED", "no": "DENIED"}
"""The state of the task once its question had the answer: a yes queues it, a no denies it."""
REPEAT: Final = "r"
STOP: Final = "f"
CHOICES: Final[Mapping[str, bool]] = {REPEAT: True, "ripeti": True, STOP: False, "ferma": False}
"""The answers after a FALLITO or a DA RIPETERE (345): repeat the step with a new task, or stop the
proof. Anything else is asked again."""
READS: Final[Mapping[str, tuple[str, tuple[str, ...]]]] = {
    "a_node_with_the_browser": ("/devices", ("[].name", "[].available_tools")),
    "live_browser_policies": (
        "/policies",
        ("policies", "policies[].short", "policies[].capability"),
    ),
    "running": ("/tasks/{task_id}", ("steps", "steps[].state")),
    "state_of": ("/tasks/{task_id}", ("state",)),
    "outcome_of": ("/tasks/{task_id}/results", ("[].status",)),
    "claim_of": ("/tasks/{task_id}/results", ("[].status",)),
    "stopped_without_acting": (
        "/tasks/{task_id}/results",
        ("[].status", "[].error", "[].error.code", "[].error.device_id", "[].device_id"),
    ),
    "a_stop": ("/tasks/{task_id}/results", ("[].status",)),
    "a_page": ("/tasks/{task_id}", ("page", "page.machine", "page.until")),
    "held_on_a_node": ("/tasks/{task_id}", ("page.machine", "page.in_use")),
    "killed_by_the_closing": ("/tasks/{task_id}/results", ("[].output", "[].output.killed")),
    "questions_of": ("/approvals", ("[].id", "[].task_id")),
}
"""**Every key the script reads from an answer of the API** (344, dal 2026-12-15), by the function
that reads it: the route, and the path of each key in what the route serves — ``[]`` an element of
a list. ``tests/docs/test_prova_m13_11.py`` holds it at closed world: every key a function of the
script reads is here, and every path is in the schema of its route. Until 2026-12-15
``stopped_without_acting`` read ``metadata.point``, which the API never served: on the real ELA it
could never be true."""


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
    round: int = 1
    """The round of the step being walked (345): a PASSATO is counted at it."""

    def passed(self, number: int, what: str) -> None:
        self.report.passed(number, what, self.round)


@dataclass
class Turn:
    """What a step has done so far: its task, the output of its last command, when it began, and why
    it is to be repeated if it is."""

    task_id: str | None = None
    last: str = ""
    began: datetime = field(default_factory=datetime.now)
    again: str | None = None
    """The DA RIPETERE of the round, if it had one: the stop came late (345)."""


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
    proof.passed(number, f"il Mac a batteria, al {percent} %")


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


def filled(line: str, turn: Turn) -> str:
    """``<id>``, the task of the step; ``<dalle>``, the instant the step began (350)."""
    return line.replace(base.ID, turn.task_id or base.ID).replace(
        SINCE, f"{turn.began:%Y-%m-%d %H:%M:%S}"
    )


def on_the_screen(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    """``schermo`` (349): the commands, their output on the screen alone; the file says which
    command. One that ended in an error is FAILED, with ELA's line that says the code."""
    for written in block.lines:
        line = filled(written, turn)
        done = base.heard(line, base.run(line, RUN_LIMIT))
        print(f"    $ {line}", flush=True)
        for printed in (done.stdout + done.stderr).rstrip("\n").splitlines():
            print(f"    | {printed}", flush=True)
        proof.report.say(f"    $ {line} — l'uscita è sullo schermo, non in questo file")
        base.screen_failed(number, done, proof.report, str)


def questions_of(approvals: Sequence[Mapping[str, Any]], task_id: str | None) -> list[str]:
    """The questions of ``task_id`` still waiting, by their id: ``GET /approvals`` lists only
    those."""
    return [str(one.get("id")) for one in approvals if one.get("task_id") == task_id]


def state_of(detail: Mapping[str, Any]) -> str:
    return str(detail.get("state"))


def an_answer(number: int, block: base.Block, turn: Turn, proof: Proof, api: Any = None) -> None:
    """``sì`` and ``no`` (346): **the answer stays Tommaso's** — the script prints the command with
    the two ids and never runs it —, and it is read back from ELA: a question still waiting is said
    and asked again, and nothing after it is launched until it has its answer. On 2026-12-15 an
    Enter before the yes lost the first run of the proof."""
    api = base.Api() if api is None else api
    report = proof.report
    word = "il sì" if block.kind == "sì" else "il no"
    waiting = questions_of(api.get("/approvals"), turn.task_id)
    if len(waiting) != 1:
        why = f"il task {turn.task_id} ha {len(waiting)} domande in attesa, e {word} ne vuole una"
        report.failure(number, why)
        raise base.Stop(why)
    (approval,) = waiting
    report.say(f"[{number}] A TE: dai {word}, con questo comando — copialo così com'è:")
    for line in block.lines:
        report.say(f"    {filled(line, turn).replace(APPROVAL_ID, approval)}")
    proof.ask(f"[{number}] Premi Invio quando l'hai lanciato. ")
    while approval in questions_of(api.get("/approvals"), turn.task_id):
        report.say(
            f"[{number}] la domanda {approval} è ancora in attesa: {word} non è arrivato. "
            "Lancia il comando qui sopra; lo script non va avanti senza."
        )
        proof.ask(f"[{number}] Premi Invio quando l'hai lanciato. ")
    state = state_of(api.get(f"/tasks/{turn.task_id}"))
    if state == AFTER[block.kind]:
        proof.passed(number, f"la domanda {approval} ha avuto {word}: il task è {state}")
    else:
        report.failure(number, f"dopo {word} il task è {state}, non {AFTER[block.kind]}")


def an_expectation(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    wanted = [line.replace(base.ID, turn.task_id or base.ID) for line in block.lines]
    absent = base.missing(wanted, turn.last)
    if absent:
        proof.report.failure(number, f"mancano {absent}", turn.last)
    else:
        proof.passed(number, "l'uscita è quella attesa")


def running(detail: Mapping[str, Any]) -> bool:
    return any(step.get("state") == "RUNNING" for step in detail.get("steps") or ())


def a_wait(number: int, turn: Turn, proof: Proof, api: Any = None) -> None:
    """The step of the task closed on the node, within :data:`RUN_LIMIT`."""
    api = base.Api() if api is None else api
    deadline = time.monotonic() + RUN_LIMIT
    while time.monotonic() < deadline:
        if not running(api.get(f"/tasks/{turn.task_id}")):
            proof.passed(number, "lo step si è chiuso sul nodo")
            return
        time.sleep(PAUSE)
    why = f"lo step è ancora RUNNING dopo {RUN_LIMIT} s"
    proof.report.failure(number, why)
    raise base.Stop(why)


def outcome_of(results: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The outcome of the step — the result that is not the record of the claim."""
    found = [one for one in results if one.get("status") != "STARTED"]
    return found[-1] if found else None


def claim_of(results: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The record of the claim — ``STARTED`` —, or ``None`` before it."""
    found = [one for one in results if one.get("status") == "STARTED"]
    return found[0] if found else None


def claimed(results: Sequence[Mapping[str, Any]]) -> bool:
    return claim_of(results) is not None


def stopped_without_acting(
    outcome: Mapping[str, Any] | None, claim: Mapping[str, Any] | None
) -> bool:
    """The step stopped before it acted, on the node that took it — read from what
    ``GET /tasks/{id}/results`` serves (344): ``CANCELLED``, ``execution.stopped``, and the node of
    the error the one of the claim. Until 2026-12-15 this read ``metadata.point``, which the API
    does not serve: the Core writes the point in the metadata of the result, and
    ``ExecutionResultOut`` has none."""
    if outcome is None or claim is None:
        return False
    error = outcome.get("error") or {}
    node = claim.get("device_id")
    return (
        outcome.get("status") == "CANCELLED"
        and error.get("code") == STOPPED
        and node is not None
        and error.get("device_id") == node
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
    results = api.get(f"/tasks/{turn.task_id}/results")
    outcome = outcome_of(results)
    report.say(f"    il risultato: {outcome}")
    if stopped_without_acting(outcome, claim_of(results)):
        proof.passed(number, "lo step è fermato senza aver agito, sul nodo che l'ha preso")
    elif outcome is not None and outcome.get("status") == "SUCCEEDED":
        turn.again = "il PC ha agito prima del «ferma»: il «ferma» è arrivato tardi"
        report.to_repeat(number, turn.again)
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
        proof.passed(number, f"la pagina è tenuta su {page['machine']}, fino a {until}")
        return
    why = f"la pagina del task non è tenuta su un nodo: {page}"
    proof.report.failure(number, why)
    raise base.Stop(why)


@dataclass(frozen=True)
class Slept:
    """What the lines of ``pmset -g log`` say of a step, in seconds (358)."""

    closed: int
    """How long the lid was closed **in all**: from a Sleep to the Wake that ends it — a DarkWake
    is the Mac awake in the dark, with the lid closed —, summed over the closings."""
    stretches: tuple[int, ...]
    """Each stretch asleep: from a Sleep to the DarkWake or the Wake that follows it."""


def slept_in(printed: str) -> Slept:
    """The sleep of the Mac in ``printed``. A Sleep with nothing after it has no length yet, and a
    lid never opened again is not a closing that ended: neither is counted."""
    closed = 0
    stretches: list[int] = []
    since: datetime | None = None
    asleep: datetime | None = None
    for at, kind in SLEEP_ROW.findall(printed):
        now = datetime.strptime(at, "%Y-%m-%d %H:%M:%S %z")
        if kind == "Sleep":
            asleep = now if asleep is None else asleep
            since = now if since is None else since
            continue
        if asleep is not None:
            stretches.append(round((now - asleep).total_seconds()))
            asleep = None
        if kind == "Wake" and since is not None:
            closed += round((now - since).total_seconds())
            since = None
    return Slept(closed, tuple(stretches))


def long_enough(slept: Slept) -> bool:
    """The criterion of step 13 (358): the lid closed more than :data:`LID_CLOSED` in all, and at
    least one stretch asleep above :data:`NODE_GIVES_UP`."""
    return slept.closed > LID_CLOSED and max(slept.stretches, default=0) > NODE_GIVES_UP


def lasted(seconds: int) -> str:
    return f"{seconds // 60}m{seconds % 60:02}s"


def the_sleep(number: int, turn: Turn, proof: Proof) -> None:
    """The 358: how long the Mac slept, from the lines the command before it printed."""
    slept = slept_in(turn.last)
    longest = max(slept.stretches, default=0)
    said = (
        f"il coperchio chiuso {lasted(slept.closed)} in tutto, il tratto di sonno più lungo "
        f"{lasted(longest)}"
    )
    if long_enough(slept):
        proof.passed(number, said)
        return
    turn.again = (
        f"{said}: il passo vuole più di {lasted(LID_CLOSED)} in tutto e almeno un tratto sopra "
        f"{lasted(NODE_GIVES_UP)}"
    )
    proof.report.to_repeat(number, turn.again)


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
        proof.passed(number, "la chiusura sul PC non ha ucciso niente")


def a_step(number: int, todo: Sequence[base.Block], proof: Proof) -> None:
    """The step, in rounds (345): **after a FALLITO or a DA RIPETERE the script does not begin the
    next step in silence** — it asks whether to repeat this one with a new task, up to the third
    round, or to stop the proof. The FALLITO stays counted; a PASSATO of a round after the first is
    counted at it. A stop with no failure — a step SKIPPED — stops the proof as before."""
    report = proof.report
    report.say()
    report.say(f"—— passo {number} ——")
    for round_ in range(1, base.ROUNDS + 1):
        proof.round = round_
        failures = report.failures
        turn = Turn()
        try:
            a_round(number, todo, turn, proof)
        except base.Stop as stopped:
            if report.failures == failures:
                raise
            why = str(stopped)
        else:
            if report.failures == failures and turn.again is None:
                return
            why = turn.again or "il passo è FALLITO"
        if round_ == base.ROUNDS:
            raise base.Stop(f"{why}, anche al terzo giro")
        if not repeated(number, why, round_, proof):
            raise base.Stop(f"{why}; Tommaso ha scelto di fermare la prova")
        report.say(f"[{number}] lo ripeto con un task nuovo: giro {round_ + 1}")


def repeated(number: int, why: str, round_: int, proof: Proof) -> bool:
    """Tommaso's choice after a FALLITO or a DA RIPETERE (345): ``r`` repeats, ``f`` stops."""
    question = (
        f"[{number}] {why} (giro {round_} di {base.ROUNDS}). Lo ripeto con un task nuovo "
        f"({REPEAT}) o fermo la prova ({STOP})? "
    )
    while True:
        answer = proof.ask(question).strip().lower()
        if answer in CHOICES:
            return CHOICES[answer]


def a_round(number: int, todo: Sequence[base.Block], turn: Turn, proof: Proof) -> None:
    for block in todo:
        a_block(number, block, turn, proof)


def a_block(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    """One block of the step, by its kind."""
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
            a_command(number, filled(line, turn), turn, proof)
    elif block.kind == "atteso":
        an_expectation(number, block, turn, proof)
    elif block.kind == "aspetta":
        a_wait(number, turn, proof)
    elif block.kind == "ferma":
        a_stop(number, turn, proof)
    elif block.kind == "pagina":
        a_page(number, turn, proof)
    elif block.kind == "sonno":
        the_sleep(number, turn, proof)
    elif block.kind == "uccisi":
        the_killed(number, turn, proof)
    elif block.kind in AFTER:
        an_answer(number, block, turn, proof)
    elif block.kind == "schermo":
        on_the_screen(number, block, turn, proof)


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


def default_out() -> Path:
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    return Path.home() / "Downloads" / f"prova-m13.11-{stamp}.txt"


def main(argv: Sequence[str] | None = None, ask: base.Ask = input) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="il file dell'uscita")
    parser.add_argument(
        "--dal-passo",
        type=int,
        default=1,
        dest="start",
        metavar="N",
        help="riparte dal passo N: del passo 1 girano solo i controlli a macchina (347)",
    )
    arguments = parser.parse_args(argv)
    todo = base.steps(base.blocks(GUIDE.read_text(encoding="utf-8"), HEADING))
    start: int = arguments.start
    if start not in todo:
        parser.error(f"--dal-passo vuole un passo da 1 a {max(todo)}, non {start}")
    out = arguments.out or default_out()
    with out.open("w", encoding="utf-8") as written:
        report = base.Report(written)
        report.say(f"La prova a mano di M13.11, {datetime.now():%Y-%m-%d %H:%M:%S}")
        report.say(f"il file: {out}")
        proof = Proof(report, ask)

        def step(number: int, its: list[base.Block]) -> None:
            a_step(number, its, proof)

        if start > 1:
            report.say(partial(start))
            report.say()
            report.say("—— passo 1, solo i controlli a macchina ——")
        else:
            base.walk(report, {1: todo[1]}, step)
        if report.lost_at is None and report.stopped is None and preconditions(report):
            base.walk(report, {n: its for n, its in todo.items() if n != 1 and n >= start}, step)
        report.say()
        report.verdict()
        if start > 1:
            report.say(partial(start))
        report.say(f"Il file: {out}")
    return 0 if report.ok else 1


def partial(start: int) -> str:
    """What a run from a step says, at the top and under the verdict (347)."""
    return (
        f"Questa corsa è partita dal passo {start}: i passi da 1 a {start - 1} non ci sono in "
        "questo file — del passo 1 solo i controlli a macchina."
    )


if __name__ == "__main__":
    sys.exit(main())
