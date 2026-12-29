"""La prova a mano di M14.8: Opus 5.6 e Sonnet 5.6 (la sezione 39 di ``docs/GETTING_STARTED.md``).

    uv run python scripts/prova_m14_8.py --solo-il-mac  # i passi 1-4, sul branch, prima del merge
    uv run python scripts/prova_m14_8.py --solo-il-pc   # il passo 5, dal 6 gennaio 2027, da main
    uv run python scripts/prova_m14_8.py                # tutto insieme, sul branch
    uv run python scripts/prova_m14_8.py --out FILE

**La prova è divisa in due giorni** (Tommaso, 2026-12-28): la parte del Mac decide il merge, e la
chiamata dal PC viene dopo. Ognuna delle due corse dice che cosa le manca, e la prova è fatta dei
due file insieme.

**La guida è la fonte di verità.** Lo script legge dalla sezione 39 i blocchi con il marcatore
sopra, ``<!-- prova: N.tipo -->``, con il lettore di ``scripts/prova_m6_3c.py``;
``tests/docs/test_prova_m14_8.py`` tiene allineati la sezione e lo script, e ne cammina i passi con
un'ELA di prova. I tipi:

* ``richiede``: ciò che il passo vuole dal mondo, una riga per cosa, nel vocabolario di
  :data:`REQUIRED`. La prima che manca **ferma la prova** — FERMATO —: non è un difetto di ELA. Ciò
  che dipende dalla mano di Tommaso, :data:`WAITED`, lo script lo aspetta fino a
  :data:`NODE_LIMIT` secondi: il nodo del PC si annuncia da sé, senza stampare niente;
* ``mano``: ciò che Tommaso fa a mano, detto, e poi Invio;
* ``comando`` e ``atteso``, come nella sezione 41: ciò che manca è FALLITO, **e la prova si ferma**,
  perché il comando dopo partirebbe da un altro punto, o darebbe un sì a un'altra domanda;
* ``piano``: il piano che il Planner ha scritto, stampato, e confrontato: in coda, del modello delle
  rotte del Planner, con la capability della riga e **nessuno step che spende**;
* ``domanda``: il testo del blocco va al modello di mezzo **una volta sola**, con il piano di
  :data:`BALANCED` e quel testo al posto del suo. Lo script guarda il caso peggiore e il modello
  della domanda di ELA prima di dare il sì; poi stampa la risposta, e vuole che non sia vuota, che
  finisca con ``end_turn`` e che la chiamata non sia scaduta. Una risposta che cade è FALLITO, **e
  le altre domande si fanno lo stesso**: ognuna è una misura sua, e i suoi token e il suo costo
  vanno nel file anche quando la chiamata è fallita. Nessuna si rilancia. Se invece ELA non arriva
  alla chiamata — un comando che non riesce, la domanda di un altro modello, il mese finito — la
  prova si ferma;
* ``esatta``: la risposta esatta, stampata sotto quella del modello;
* ``guarda``: il risultato della riga, scritto da un nodo e non da questo Mac, entro
  :data:`NODE_LIMIT` secondi;
* ``chiamata``: la chiamata del passo, sul modello della riga, con il costo rifatto dai token e dal
  listino;
* ``spesa``: che cosa è cambiato in ``GET /spend`` dall'inizio del passo;
* ``occhio``: una domanda all'occhio di Tommaso, sì o no; non si fa se il modello non ha risposto.

**I sì li dà lo script**, che lancia Tommaso: sono le chiamate della sezione, e nessun'altra. Lo
script non apre il ``.env`` né ``ela serve``: legge ELA dalla CLI e dall'API, e il database lo
guarda soltanto ``alembic current``, al passo 1. Tutto va anche nel file, in ``~/Downloads``, le
risposte del modello comprese: è la misura.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

sys.path.insert(0, str(Path(__file__).resolve().parent))

import prova_m4_3b as before  # noqa: E402 — a sibling in scripts/, which is not a package
import prova_m6_3c as base  # noqa: E402 — the same
import prova_m14_1 as spending  # noqa: E402 — the same

from ela.executive.planner import PLANNING_OUTPUT_TOKENS  # noqa: E402
from ela.executive.spending import dollars  # noqa: E402
from ela.permissions.capabilities import (  # noqa: E402
    BROWSER_GUIDED,
    BROWSER_GUIDED_AS_YOU,
    MODEL_COMPLETE,
)
from ela.providers.anthropic.models import MODELS, OPUS_5_6, SONNET_5_6  # noqa: E402
from ela.providers.anthropic.pricing import (  # noqa: E402
    CENTS_OF_A_MICRO_DOLLAR,
    PER_MILLION,
    PRICES,
    TIERS,
    worst_cost,
)
from ela.providers.anthropic.settings import DEFAULT_MAX_OUTPUT_TOKENS  # noqa: E402
from ela.tools.model import MODEL_TOOL_NAME  # noqa: E402

ROOT = base.ROOT
GUIDE = base.GUIDE
HEADING = "## 39. "
KINDS: Final = (
    "richiede",
    "mano",
    "comando",
    "atteso",
    "piano",
    "domanda",
    "esatta",
    "guarda",
    "chiamata",
    "spesa",
    "occhio",
)
LOOKS: Final[Mapping[str, str]] = {
    "occhio": "una domanda all'occhio di Tommaso, su ciò che ha davanti",
}
"""The kinds of block that ask Tommaso's eye, each with its reason (M13.10b): before each of them,
in its step, ``tests/docs/test_prova_eyes.py`` wants a block of a kind of :data:`SHOWS`."""
SHOWS: Final[Mapping[str, str]] = {
    "piano": "stampa il piano scritto dal modello, step per step, con gli argomenti",
    "esatta": "stampa la risposta esatta, sotto quella che il modello ha appena dato",
}
"""The kinds of block that put in front of Tommaso what a question to his eye then asks, each with
its reason (M13.10b)."""
BRANCH: Final = "origin/m14.8-opus-5.6-e-sonnet-5.6"
MAIN: Final = "origin/main"
COMMIT: Final = "il commit è quello della prova"
"""The line of ``richiede`` whose right answer depends on the run: :func:`the_branch_of`."""
ID: Final = base.ID
CHILD: Final = "<id del figlio>"
NOTE: Final = "<nota>"
APPROVAL_ID: Final = spending.APPROVAL_ID
PLACEHOLDERS: Final = (ID, CHILD, NOTE, APPROVAL_ID)
CREATE: Final = spending.CREATE
CURRENCY: Final = spending.CURRENCY
SUCCEEDED: Final = spending.SUCCEEDED
BALANCED: Final = ROOT / "docs" / "examples" / "ask-model-balanced.json"
"""The plan of a call on the default route, ``balanced``: ``domanda`` puts its own text in it, and
step 5 sends it as it is. It writes no ``effort``: the model's own goes (ADR 0086 §3)."""
MIDDLE: Final = SONNET_5_6
"""The model of the default route: what every ``domanda`` must answer."""
END_TURN: Final = "end_turn"
SPENDING_CAPABILITIES: Final = frozenset({MODEL_COMPLETE, BROWSER_GUIDED, BROWSER_GUIDED_AS_YOU})
"""The capabilities whose tool says a worst case: a plan with one would make a call the proof does
not count."""
SPENT_BY_THE_STEP: Final = "speso cresciuto dei costi del passo"
RESERVED_SAME: Final = "prenotato invariato"
LEDGER_WORDS: Final = (SPENT_BY_THE_STEP, RESERVED_SAME)
"""The vocabulary of ``spesa``."""
SEEN: Final = "risultato SUCCEEDED su un nodo"
"""The vocabulary of ``guarda``."""
ON_A_NODE: Final = base.ON_A_NODE
RUNS: Final = (" task run ", " task plan ")
RUN_LIMIT: Final = 300
"""The guard of every command that may make a call, in seconds: a guard, and not a measure — the
call itself has the 60 seconds of the adapter."""
NODE_LIMIT: Final = 120
"""How long the script waits for the PC, in seconds: for its node to be there, and to deliver."""
LOOK_EVERY: Final = 1
STARTED: Final = spending.STARTED
AFTER: Final = (
    "Alla fine, comunque sia andata: riattacca il Mac alla corrente, e lascia il Mac e il PC tutti "
    "e due su questo commit. Se la prova non è passata niente si rilancia: si torna dal revisore "
    "con questo file, e se si torna ai modelli di prima ci tornano insieme"
)
"""The last line of a run that has the PC in it, whatever the proof said."""
AFTER_THE_MAC: Final = (
    "Alla fine, comunque sia andata: il Mac resta su questo commit fino al merge, e sul PC ELA "
    "resta spenta finché non è su main. Se questa parte non è passata niente si rilancia: si torna "
    "dal revisore con questo file"
)
"""The last line of ``--solo-il-mac``: the Mac was not unplugged, and the PC has not changed."""
ON_THE_PC: Final = 5
"""The step of the call from the PC, which is made after the merge (§2 of the SPEC)."""
ONLY_THE_MAC: Final = (
    f"Questa corsa fa i passi 1, 2, 3 e 4: manca la chiamata dal PC, il passo {ON_THE_PC}, che si "
    "fa un altro giorno con --solo-il-pc. La prova è fatta dei due file insieme."
)
"""What a run with ``--solo-il-mac`` says, at the top and under the verdict."""
ONLY_THE_PC: Final = (
    f"Questa corsa fa solo il passo {ON_THE_PC}, dopo i controlli del passo 1: i passi 2, 3 e 4 "
    "stanno nel file della corsa di prima, e senza quel file la prova non è intera."
)
"""What a run with ``--solo-il-pc`` says, at the top and under the verdict."""


@dataclass(frozen=True)
class Run:
    """What one launch of the script walks, and what it says of itself."""

    steps: tuple[int, ...]
    after: str
    """The last line, whatever the proof said."""
    lacks: str | None = None
    """What is not in this file, said at the top and under the verdict."""
    after_the_merge: bool = False
    """Whether its commit may be the one of ``main``: :func:`the_branch_of`."""


THE_WHOLE: Final = Run((1, 2, 3, 4, ON_THE_PC), AFTER)
THE_MAC: Final = Run((1, 2, 3, 4), AFTER_THE_MAC, ONLY_THE_MAC)
THE_PC: Final = Run((1, ON_THE_PC), AFTER, ONLY_THE_PC, after_the_merge=True)


# ----------------------------------------------------------------------------------------
# One call, and the comparisons: pure, so that each has its negative case in the suite
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Call:
    """What a call left in ELA's results: what the proof measures of it."""

    model: str
    text: str
    finish: str | None
    tokens_in: int
    tokens_out: int
    seconds: Decimal | None
    cost: Decimal | None
    device: str | None
    error: str | None = None
    """The code and the words of a call that failed. It may have spent all the same: thinking that
    ate the whole output is ``provider.no_output``, with its tokens and its cost."""

    def said(self) -> str:
        """One line of the measure, for the file."""
        seconds = "?" if self.seconds is None else f"{self.seconds:.1f}"
        cost = "sconosciuto" if self.cost is None else f"{dollars(self.cost)} {CURRENCY}"
        return (
            f"{self.model}: {self.tokens_in} token d'ingresso, {self.tokens_out} d'uscita, "
            f"fine {self.finish}, {seconds} s, costo {cost}"
        )


def call_of(results: Sequence[Mapping[str, Any]]) -> Call | None:
    """The call among a task's results: the last that ended, whatever its end — a call that failed
    has its tokens and its cost, and the measure wants them —, or ``None`` if none ended."""
    ended = [one for one in results if one.get("status") != STARTED]
    if not ended:
        return None
    found = ended[-1]
    output: Mapping[str, Any] = found.get("output") or {}
    usage: Mapping[str, Any] = found.get("usage") or {}
    error: Mapping[str, Any] = found.get("error") or {}
    latency, cost = usage.get("latency_ms"), usage.get("cost")
    failed_ = found.get("status") != SUCCEEDED
    return Call(
        model=str(output.get("model") or error.get("model")),
        text=str(output.get("output") or ""),
        finish=output.get("finish_reason"),
        tokens_in=int(usage.get("input_tokens") or 0) + int(usage.get("cached_input_tokens") or 0),
        tokens_out=int(usage.get("output_tokens") or 0),
        seconds=None if latency is None else Decimal(latency) / 1000,
        cost=None if cost is None else Decimal(str(cost)),
        device=found.get("device_id"),
        error=f"{error.get('code')}: {error.get('message')}" if failed_ else None,
    )


def recomputed(call: Call, usage: Mapping[str, Any]) -> Decimal | str:
    """The cost of a call from its tokens and **the price list**, not from the function that wrote
    it: a model with tiers must stay in its low one, as the short prompts of this proof do."""
    if call.model not in PRICES:
        return f"{call.model!r} non è nel listino"
    for bound, _ in TIERS.get(call.model, ()):
        if call.tokens_in > bound:
            return f"{call.tokens_in} token d'ingresso, sopra la fascia bassa ({bound})"
    price = PRICES[call.model]
    cached = int(usage.get("cached_input_tokens") or 0)
    return (
        (
            price.input * (call.tokens_in - cached)
            + price.cache_read * cached
            + price.output * call.tokens_out
        )
        / PER_MILLION
    ).quantize(CENTS_OF_A_MICRO_DOLLAR)


def call_failures(call: Call, model: str, usage: Mapping[str, Any]) -> list[str]:
    """What is wrong with a call: it failed, or it answered with another model, without a cost, or
    with a cost that is not the one of its tokens."""
    if call.error is not None:
        return [f"la chiamata non è riuscita — {call.error}"]
    failures: list[str] = []
    if call.model != model:
        failures.append(f"ha risposto {call.model!r}, non {model!r}")
    if call.cost is None:
        failures.append("la chiamata non ha un costo")
        return failures
    again = recomputed(call, usage)
    if isinstance(again, str):
        failures.append(again)
    elif again != call.cost:
        failures.append(f"il libro ha scritto {dollars(call.cost)}, i token danno {dollars(again)}")
    return failures


def answer_failures(call: Call) -> list[str]:
    """The rule of the measure, written before the numbers (decision 20): not empty, and ended by
    the model — an answer cut at ``max_tokens`` says that ``medium`` ate the answer's room. Of a
    call that failed :func:`call_failures` says it all."""
    if call.error is not None:
        return []
    failures: list[str] = []
    if not call.text.strip():
        failures.append("la risposta è vuota")
    if call.finish != END_TURN:
        failures.append(f"finisce con {call.finish!r}, non con {END_TURN!r}")
    return failures


def plan_failures(task: Mapping[str, Any], wanted: Sequence[str]) -> list[str]:
    """What ``piano`` finds wrong with the plan of ``task``, one sentence each."""
    failures: list[str] = []
    if task.get("state") != "QUEUED":
        failures.append(f"il task è {task.get('state')}, non QUEUED")
    author: Mapping[str, Any] = task.get("plan_author") or {}
    if author.get("by") != "MODEL" or author.get("model") != OPUS_5_6:
        failures.append(f"l'autore è {author.get('by')} {author.get('model')}, non {OPUS_5_6}")
    named = [
        name for step in task.get("steps") or [] for name in step.get("required_capabilities") or []
    ]
    if not named:
        failures.append("il piano non ha step")
    failures.extend(f"nessuno step usa {one}" for one in wanted if one not in named)
    failures.extend(
        f"uno step usa {one}, che spende" for one in sorted(SPENDING_CAPABILITIES & set(named))
    )
    return failures


def ledger_failures(
    lines: Sequence[str],
    start: spending.Ledger,
    now: spending.Ledger,
    costs: Sequence[Decimal],
) -> list[str]:
    """What ``spesa`` says changed and did not since the step began."""
    failures: list[str] = []
    total = sum(costs, Decimal(0))
    for line in lines:
        if line not in LEDGER_WORDS:
            raise ValueError(f"{line!r} is not in the vocabulary of spesa")
        if line == SPENT_BY_THE_STEP and now.spent - start.spent != total:
            failures.append(f"lo speso è cresciuto di {now.spent - start.spent}, i costi {total}")
        if line == RESERVED_SAME and now.reserved != start.reserved:
            failures.append(f"il prenotato è passato da {start.reserved} a {now.reserved}")
    return failures


def named_in(question: Mapping[str, Any]) -> set[str]:
    """The models a waiting question names: the one of its worst case — «4.065536 USD, <model>, up
    to …» —, and the one a guided session says apart."""
    worst = str(question.get("worst_case") or "").split(", ")
    return {one for one in (*worst[1:2], str(question.get("model") or "")) if one}


# ----------------------------------------------------------------------------------------
# What a step requires of the world
# ----------------------------------------------------------------------------------------


@dataclass
class Turn:
    """What a step has done so far."""

    start: spending.Ledger
    task_id: str | None = None
    last: str = ""
    """What the commands of the last block printed, every one in order."""
    calls: list[Call] = field(default_factory=list)
    answered: bool = True
    """Whether the last ``domanda`` had an answer to look at."""


@dataclass
class Proof:
    report: base.Report
    ask: base.Ask
    note: str
    run: Run = THE_WHOLE
    calls: list[Call] = field(default_factory=list)
    """Every call the proof read, in order: the table at the end."""
    compared: str = ""
    """The branch the commit was compared with, and where it is: what :data:`COMMIT` passed on."""


def the_branch_of(run: Run, milestone: str = BRANCH) -> str:
    """The branch this run must stand on (decision 47). The branch of the milestone, always, for the
    proof that comes before the merge. For the call from the PC ``main``, once it has in it the
    last commit of the branch — git says it: their merge base is that commit —, and until then the
    branch: a ``main`` without M14.8 would send the PC to the models of before. ``milestone`` is
    the branch of the proof that asks: ``scripts/prova_m14_1d.py`` is divided the same way."""
    if not run.after_the_merge:
        return milestone
    main, branch = (f"refs/remotes/{one}" for one in (MAIN, milestone))
    inside = before.git("merge-base", main, branch) == before.git("rev-parse", branch)
    return MAIN if inside else milestone


def off_the_branch(proof: Proof, milestone: str = BRANCH) -> str | None:
    """The commit checked out against its branch on ``origin``, by name: a detached head has no
    upstream to ask git for (M4.3b)."""
    before.git("fetch", "--quiet", "origin")
    branch = the_branch_of(proof.run, milestone)
    head = before.git("rev-parse", "HEAD")
    wanted = before.git("rev-parse", f"refs/remotes/{branch}")
    proof.compared = f"{branch} a {wanted[:7]}"
    return None if head == wanted else f"qui c'è {head[:7]}, e {branch} è a {wanted[:7]}"


def dirty() -> str | None:
    changed = before.git("status", "--porcelain")
    return f"git status --porcelain dice: {'; '.join(changed.splitlines())}" if changed else None


def off_the_head() -> str | None:
    done = base.run("uv run alembic current")
    if done.returncode == 0 and before.AT_THE_HEAD in done.stdout:
        return None
    said = (done.stdout + done.stderr).strip().splitlines()
    return f"dice «{said[-1].strip() if said else 'niente'}»"


def asked(path: str) -> Any:
    """What ELA's API answers, through a client opened and closed for it."""
    return before.asked(lambda api: api.get(path))


def silent() -> str | None:
    return None if asked("/health") is not None else "non risponde"


def without_a_key() -> str | None:
    state = asked("/diagnostics")["providers"].get("anthropic")
    return None if state == "AVAILABLE" else f"è {state}"


def without_a_cap() -> str | None:
    return None if asked("/spend")["cap"] is not None else "GET /spend dice cap null"


def needed() -> Decimal:
    """The worst case of the first call, a planning: the largest of the proof. From the function the
    gate reserves with, never a number written here."""
    return worst_cost(MODELS[OPUS_5_6], output_tokens=PLANNING_OUTPUT_TOKENS)


def too_little_left() -> str | None:
    left = asked("/spend")["left"]
    if left is None or Decimal(left) < needed():
        return f"restano {left} {CURRENCY}, e una pianificazione ne prenota {dollars(needed())}"
    return None


def a_model_that_left() -> str | None:
    """A question that waits and names a model the list has not: its yes would go to another one
    (ADR 0086, the limit the procedure of the day of the change holds)."""
    found = {
        f"{one['id']} nomina {', '.join(sorted(gone))}"
        for one in asked("/approvals")
        if (gone := named_in(one) - set(MODELS))
    }
    return f"{'; '.join(sorted(found))}: rispondi no, o annulla il task" if found else None


def nodes() -> list[Mapping[str, Any]]:
    """The nodes that are not this Mac, available and not revoked."""
    here = base.this_machine()
    return [
        one
        for one in asked("/devices")
        if one["role"] == "WORKER"
        and one["id"] != here
        and one["available"]
        and one["revoked_at"] is None
    ]


def a_node() -> str | None:
    return "un nodo è disponibile: spegnilo, si accende al passo 5" if nodes() else None


def no_node_with_the_model() -> str | None:
    found = nodes()
    if any(MODEL_TOOL_NAME in one["available_tools"] for one in found):
        return None
    return f"nessuno dei nodi disponibili ({len(found)}) dichiara {MODEL_TOOL_NAME}"


def plugged_in() -> str | None:
    if base.on_battery():
        return None
    return "è attaccato alla corrente, e con la corrente i pesi tengono la chiamata sul Mac (§12)"


REQUIRED: Final[Mapping[str, Callable[[Proof], str | None]]] = {
    COMMIT: off_the_branch,
    "l'albero è pulito": lambda _: dirty(),
    "uv run alembic current dice (head)": lambda _: off_the_head(),
    "ELA risponde": lambda _: silent(),
    "nessun nodo è disponibile": lambda _: a_node(),
    "il provider del modello ha una chiave": lambda _: without_a_key(),
    "il tetto è dichiarato": lambda _: without_a_cap(),
    "nel mese resta il caso peggiore di una pianificazione": lambda _: too_little_left(),
    "nessuna domanda in attesa nomina un modello che il listino non ha": (
        lambda _: a_model_that_left()
    ),
    "un nodo disponibile dichiara il tool del modello": lambda _: no_node_with_the_model(),
    "il Mac è a batteria": lambda _: plugged_in(),
}
"""The vocabulary of ``richiede``: the line of the guide, and the check that says what is wrong."""
WAITED: Final = frozenset(
    {"un nodo disponibile dichiara il tool del modello", "il Mac è a batteria"}
)
"""What Tommaso has just done by hand, and the world may take a while to say: waited for, because a
stop here would come after seven calls already paid."""


Checks = Mapping[str, Callable[[Any], str | None]]


def wrong_with(what: str, proof: Proof, required: Checks) -> str | None:
    """What the check of ``what`` says; a check that raises is missing too, with what it said."""
    try:
        return required[what](proof)
    except Exception as error:  # noqa: BLE001 — every miss is reported with what it said
        return f"{type(error).__name__}: {error}"


def requirements(
    number: int, block: base.Block, proof: Proof, required: Checks | None = None
) -> None:
    """Each line of the block, in order. The first one missing stops the proof — one of
    :data:`WAITED`, after :data:`NODE_LIMIT` seconds. ``required`` is the vocabulary of the proof
    that asks, :data:`REQUIRED` for this one."""
    required = REQUIRED if required is None else required
    for what in block.lines:
        if what not in required:
            raise ValueError(f"step {number}: {what!r} is not in the vocabulary of richiede")
        wrong = wrong_with(what, proof, required)
        if wrong is not None and what in WAITED:
            proof.report.say(f"    aspetto «{what}», fino a {NODE_LIMIT} secondi: {wrong}")
            ends = time.monotonic() + NODE_LIMIT
            while wrong is not None and time.monotonic() < ends:
                time.sleep(LOOK_EVERY)
                wrong = wrong_with(what, proof, required)
        if wrong is not None:
            raise base.Stop(f"la prova richiede «{what}», e non è così — {wrong}")
        proof.report.passed(number, f"{what}: {proof.compared}" if what == COMMIT else what)


# ----------------------------------------------------------------------------------------
# The kinds
# ----------------------------------------------------------------------------------------


def failed(number: int, what: str, proof: Proof, output: str = "") -> None:
    """FALLITO, and the end of the proof: what comes after would start from another place."""
    proof.report.failure(number, what, output)
    raise base.Stop(what)


def its_child(turn: Turn) -> str | None:
    """The planning task of the step's task, or ``None`` if it has none."""
    found = asked(f"/tasks/{turn.task_id}").get("planning_task_id")
    return None if found is None else str(found)


def the_question(turn: Turn) -> Mapping[str, Any]:
    """The question the step waits on: its task's, or its planning task's."""
    waiting = {turn.task_id, its_child(turn)} - {None}
    for one in asked("/approvals"):
        if one["task_id"] in waiting:
            return dict(one)
    raise base.Stop(f"il task {turn.task_id} non ha una domanda")


def filled(text: str, turn: Turn, proof: Proof) -> str:
    text = text.replace(ID, turn.task_id or ID).replace(NOTE, proof.note)
    if CHILD in text:
        text = text.replace(CHILD, its_child(turn) or CHILD)
    if APPROVAL_ID in text:
        text = text.replace(APPROVAL_ID, str(the_question(turn)["id"]))
    return text


def commands(
    number: int, lines: Sequence[str], turn: Turn, proof: Proof, run_limit: int = RUN_LIMIT
) -> None:
    """The lines, run as they are from the repository: ``turn.last`` is what they all printed."""
    report, turn.last = proof.report, ""
    for written in lines:
        line = filled(written, turn, proof)
        report.say(f"    $ {line}")
        limit = run_limit if any(one in f"{line} " for one in RUNS) else None
        try:
            done = base.heard(line, base.run(line, limit))
        except base.Overdue as late:
            failed(number, str(late), proof)
        printed = done.stdout + done.stderr
        turn.last += printed
        for one in printed.rstrip("\n").splitlines():
            report.say(f"    | {one}")
        if done.returncode != 0:
            failed(number, f"«{line}» esce con {done.returncode}", proof)
        if CREATE in line:
            turn.task_id = base.created_id(done.stdout)
            report.say(f"    il task: {turn.task_id}")


def a_hand(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    proof.report.say(f"[{number}] A TE:")
    for line in block.lines:
        proof.report.say(f"    {line}")
    proof.ask(f"[{number}] Premi Invio quando hai fatto. ")


def an_expectation(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    absent = base.missing([filled(line, turn, proof) for line in block.lines], turn.last)
    if absent:
        failed(number, f"mancano {absent}", proof, turn.last)
    proof.report.passed(number, "l'uscita è quella attesa")


def a_plan(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    task = asked(f"/tasks/{turn.task_id}")
    for index, step in enumerate(task.get("steps") or [], start=1):
        capability = ", ".join(step.get("required_capabilities") or [])
        proof.report.say(f"    step {index}: {capability} — {step.get('goal')}")
        arguments = json.dumps(step.get("arguments") or {}, ensure_ascii=False)
        proof.report.say(f"      argomenti: {arguments}")
    failures = plan_failures(task, block.lines)
    if failures:
        failed(number, "; ".join(failures), proof)
    proof.report.passed(
        number, f"un piano di {OPUS_5_6}, con {', '.join(block.lines)} e nessuno step che spende"
    )


def counted(call: Call, turn: Turn, proof: Proof) -> None:
    turn.calls.append(call)
    proof.calls.append(call)


def usage_of(results: Sequence[Mapping[str, Any]]) -> Mapping[str, Any]:
    """The usage of the result :func:`call_of` read."""
    return [one for one in results if one.get("status") != STARTED][-1].get("usage") or {}


def a_call(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    """``chiamata``: the call of the step — the planning task's when it has one —, on the model of
    the line, with « su un nodo» where a node must have made it."""
    (line,) = block.lines
    model = line.removesuffix(ON_A_NODE)
    results = asked(f"/tasks/{its_child(turn) or turn.task_id}/results")
    call = call_of(results)
    if call is None:
        failed(number, "nessuna chiamata è finita", proof)
        return
    counted(call, turn, proof)
    proof.report.say(f"    {call.said()}")
    failures = call_failures(call, model, usage_of(results))
    if line.endswith(ON_A_NODE) and call.device == base.this_machine():
        failures.append("la chiamata l'ha fatta questo Mac, non un nodo")
    if failures:
        proof.report.failure(number, "; ".join(failures))
    else:
        proof.report.passed(number, f"{line}: il costo è quello dei suoi token")


def the_plan_of(text: str) -> dict[str, Any]:
    """:data:`BALANCED` with ``text`` as the input of its one step: no ``parameters``, so the
    ``effort`` is the model's."""
    plan: dict[str, Any] = json.loads(BALANCED.read_text(encoding="utf-8"))
    (step,) = plan["steps"]
    step["arguments"] = {**step["arguments"], "input": text, "purpose": "una domanda di M14.8"}
    return plan


def a_question(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    """``domanda``: one call to the model in the middle, once, with the text of the block."""
    report = proof.report
    report.say(f"[{number}] LA DOMANDA:")
    for line in block.lines:
        report.say(f"    {line}")
    with tempfile.TemporaryDirectory() as folder:
        plan = Path(folder) / "domanda.json"
        plan.write_text(json.dumps(the_plan_of(block.body)), encoding="utf-8")
        commands(
            number,
            (
                'uv run ela task create "una domanda della misura di M14.8" --json',
                f"uv run ela task plan {ID} --file {plan}",
                f"uv run ela task run {ID}",
            ),
            turn,
            proof,
        )
    worst = worst_cost(MODELS[MIDDLE], output_tokens=DEFAULT_MAX_OUTPUT_TOKENS)
    said, wanted = str(the_question(turn)["worst_case"]), f"{dollars(worst)} {CURRENCY}, {MIDDLE}, "
    if not said.startswith(wanted):
        failed(number, f"la domanda di ELA dice «{said}», e lo script non dà il sì", proof)
    commands(
        number,
        (
            f"uv run ela task approve {ID} --approval {APPROVAL_ID}",
            f"uv run ela task run {ID}",
        ),
        turn,
        proof,
    )
    results = asked(f"/tasks/{turn.task_id}/results")
    call = call_of(results)
    if call is None:
        failed(number, "nessuna chiamata è finita", proof)
        return
    counted(call, turn, proof)
    turn.answered = bool(call.text.strip())
    if turn.answered:
        report.say(f"[{number}] LA RISPOSTA DI {call.model}:")
        for line in call.text.splitlines():
            report.say(f"    {line}")
    report.say(f"    {call.said()}")
    failures = [*answer_failures(call), *call_failures(call, MIDDLE, usage_of(results))]
    if failures:
        report.failure(number, "; ".join(failures))
    else:
        report.passed(number, f"non è vuota, finisce con {END_TURN}, e il costo torna")


def the_exact(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    proof.report.say(f"[{number}] LA RISPOSTA ESATTA:")
    for line in block.lines:
        proof.report.say(f"    {line}")


def a_look(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    """``guarda``: until the node delivers, whatever it delivers, or :data:`NODE_LIMIT`."""
    if block.lines != [SEEN]:
        raise ValueError(f"step {number}: {block.lines!r} is not in the vocabulary of guarda")
    ends = time.monotonic() + NODE_LIMIT
    while True:
        results = asked(f"/tasks/{turn.task_id}/results")
        ended = [one for one in results if one["status"] != STARTED]
        if ended:
            break
        if time.monotonic() > ends:
            failed(number, f"il nodo non ha risposto in {NODE_LIMIT} secondi", proof)
        time.sleep(LOOK_EVERY)
    call = call_of(ended)
    assert call is not None, "a result ended"
    if call.device == base.this_machine():
        counted(call, turn, proof)
        failed(number, "lo step è girato sul Mac, non sul PC", proof)
    if call.error is not None:
        counted(call, turn, proof)
        failed(number, f"la chiamata non è riuscita — {call.error}", proof)
    proof.report.passed(number, f"visto: {SEEN}")


def a_ledger(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    now = spending.Ledger.of(asked("/spend"))
    costs = [call.cost for call in turn.calls if call.cost is not None]
    failures = ledger_failures(block.lines, turn.start, now, costs)
    if failures:
        proof.report.failure(number, "; ".join(failures))
    else:
        proof.report.passed(number, f"ela spend: {', '.join(block.lines)}")


def an_eye(number: int, block: base.Block, turn: Turn, proof: Proof) -> None:
    question = " ".join(block.lines)
    if not turn.answered:
        proof.report.say(f"[{number}] niente da guardare: il modello non ha dato una risposta")
        return
    proof.report.looked(
        number, question, base.yes_or_no(proof.ask, f"[{number}] {question} (s/n) ")
    )


DO: Final[Mapping[str, Callable[[int, base.Block, Turn, Proof], None]]] = {
    "richiede": lambda number, block, turn, proof: requirements(number, block, proof),
    "mano": a_hand,
    "comando": lambda number, block, turn, proof: commands(number, block.lines, turn, proof),
    "atteso": an_expectation,
    "piano": a_plan,
    "domanda": a_question,
    "esatta": the_exact,
    "guarda": a_look,
    "chiamata": a_call,
    "spesa": a_ledger,
    "occhio": an_eye,
}
"""What each of :data:`KINDS` does."""


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


NOTHING_YET: Final = spending.Ledger(None, Decimal(0), Decimal(0), 0)
"""The ledger of step 1, which has no ``spesa``: ELA is asked whether it answers inside it."""


def a_step(
    number: int,
    todo: Sequence[base.Block],
    proof: Proof,
    do: Mapping[str, Callable[[int, base.Block, Turn, Any], None]] | None = None,
) -> None:
    """The blocks of a step in order; ``do`` is what the kinds of the proof that asks do,
    :data:`DO` for this one."""
    proof.report.say()
    proof.report.say(f"—— passo {number} ——")
    spends = any(block.kind == "spesa" for block in todo)
    turn = Turn(spending.Ledger.of(asked("/spend")) if spends else NOTHING_YET)
    for block in todo:
        (DO if do is None else do)[block.kind](number, block, turn, proof)


def the_measure(proof: Proof) -> None:
    """Every call the proof read, and what they cost together."""
    if not proof.calls:
        return
    proof.report.say("Le chiamate:")
    for index, call in enumerate(proof.calls, start=1):
        proof.report.say(f"    {index}. {call.said()}")
    known = [call.cost for call in proof.calls if call.cost is not None]
    unknown = len(proof.calls) - len(known)
    more = f", e {unknown} di costo sconosciuto: il caso peggiore resta prenotato"
    total = f"{dollars(sum(known, Decimal(0)))} {CURRENCY}"
    proof.report.say(f"    in tutto: {total}{more if unknown else ''}")


def note_name(now: datetime) -> str:
    """The note of step 2, one per round: a second round never finds the first's."""
    return f"prova-m14.8-{now:%Y%m%d-%H%M%S}.md"


def default_out() -> Path:
    return Path.home() / "Downloads" / f"prova-m14.8-{datetime.now():%Y%m%d-%H%M%S}.txt"


def main(argv: Sequence[str] | None = None, ask: base.Ask = input) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="il file dell'uscita")
    parts = parser.add_mutually_exclusive_group()
    parts.add_argument(
        "--solo-il-mac",
        action="store_const",
        dest="run",
        const=THE_MAC,
        help="i passi 1-4, sul branch, prima del merge",
    )
    parts.add_argument(
        "--solo-il-pc",
        action="store_const",
        dest="run",
        const=THE_PC,
        help=f"solo il passo {ON_THE_PC}, dopo il passo 1: da main, dopo il merge",
    )
    arguments = parser.parse_args(argv)
    run: Run = arguments.run or THE_WHOLE
    out = arguments.out or default_out()
    todo = base.steps(base.blocks(GUIDE.read_text(encoding="utf-8"), HEADING))
    todo = {number: its for number, its in todo.items() if number in run.steps}
    with out.open("w", encoding="utf-8") as written:
        report = base.Report(written)
        report.say(f"La prova a mano di M14.8, {datetime.now():%Y-%m-%d %H:%M:%S}")
        report.say(f"il file: {out}")
        if run.lacks is not None:
            report.say(run.lacks)
        proof = Proof(report, ask, note_name(datetime.now()), run)
        base.walk(report, todo, lambda number, its: a_step(number, its, proof))
        report.say()
        the_measure(proof)
        report.verdict()
        if run.lacks is not None:
            report.say(run.lacks)
        report.say(run.after)
        report.say(f"Il file: {out}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
