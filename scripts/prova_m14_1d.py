"""La prova a mano di M14.1d: il caso peggiore vero (la sezione 42 di ``docs/GETTING_STARTED.md``).

    uv run python scripts/prova_m14_1d.py --solo-il-mac  # i passi 1-3, sul branch, prima del merge
    uv run python scripts/prova_m14_1d.py --solo-il-pc   # i passi 1 e 4, dal 6 gennaio 2027
    uv run python scripts/prova_m14_1d.py                # tutto insieme, sul branch
    uv run python scripts/prova_m14_1d.py --out FILE

**La prova è divisa in due giorni**, come quella di M14.8 (decisione 58): ognuna delle due corse
dice che cosa le manca, e la prova è fatta dei due file insieme.

**La guida è la fonte di verità.** Lo script legge dalla sezione 42 i blocchi con il marcatore
sopra, ``<!-- prova: N.tipo -->``, con il lettore di ``scripts/prova_m6_3c.py``;
``tests/docs/test_prova_m14_1d.py`` tiene allineati la sezione e lo script, e ne cammina i passi
con un'ELA di prova. Dei tipi, ``mano``, ``atteso``, ``guarda``, ``chiamata``, ``spesa`` e
``occhio`` sono quelli di ``scripts/prova_m14_8.py``. I suoi:

* ``richiede``: come lì, con il vocabolario di :data:`REQUIRED`;
* ``comando``: come lì, e un ``ela task run`` ha :data:`RUN_LIMIT` secondi;
* ``scrivi``: ciò che Tommaso legge e lo script non può leggere, scritto da Tommaso. Non è un
  giudizio: va nel file, e in fondo;
* ``mostra``: l'uscita di una riga, intera, prima di una domanda all'occhio;
* ``sessione``: la sessione guidata, con i controlli di ``scripts/prova_m14_3.py``, e il suo costo
  sotto il più che la domanda le lascia;
* ``conto``: i token fatturati contro quelli contati, e i byte mandati contro quelli pesati. Di una
  sessione, chiamata per chiamata, lo dice ``input_minus_weighed_max`` del suo risultato.

**I sì li dà lo script**, che lancia Tommaso: sono le chiamate della sezione, e nessun'altra. Un
FALLITO prima del sì ferma la prova. Lo script non tocca ``ela serve``, e il database lo guarda
soltanto ``alembic current``, al passo 1.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

sys.path.insert(0, str(Path(__file__).resolve().parent))

import prova_m6_3c as base  # noqa: E402 — a sibling in scripts/, which is not a package
import prova_m14_3 as guided  # noqa: E402 — the same
import prova_m14_8 as models  # noqa: E402 — the same

from ela.executive.spending import dollars  # noqa: E402
from ela.permissions.capabilities import BROWSER_GUIDED  # noqa: E402
from ela.providers.anthropic.counting import MARGIN_TOKENS  # noqa: E402

GUIDE = base.GUIDE
HEADING = "## 42. "
KINDS: Final = (
    "mano",
    "scrivi",
    "richiede",
    "comando",
    "atteso",
    "mostra",
    "occhio",
    "chiamata",
    "sessione",
    "conto",
    "guarda",
    "spesa",
)
LOOKS: Final[Mapping[str, str]] = {
    "scrivi": "ciò che Tommaso legge nella console, e scrive",
    "occhio": "una domanda all'occhio di Tommaso, su ciò che ha davanti",
}
"""The kinds of block that ask Tommaso's eye, each with its reason (M13.10b): before each of them,
in its step, ``tests/docs/test_prova_eyes.py`` wants a block of a kind of :data:`SHOWS`."""
SHOWS: Final[Mapping[str, str]] = {
    "mano": "dice quale pagina aprire, che cosa cercarci e che cosa non toccare",
    "mostra": "stampa per intero l'uscita di ela approvals, con la domanda della sessione",
}
"""The kinds of block that put in front of Tommaso what a question to his eye then asks, each with
its reason (M13.10b)."""
BRANCH: Final = "origin/m14.1d-il-caso-peggiore-vero"
MAIN: Final = models.MAIN
CURRENCY: Final = models.CURRENCY
SITE: Final = "example.com"
"""The site of the session of step 3."""
RUN_LIMIT: Final = 120
"""The limit of every ``ela task run``, in seconds (decision 58): a call has the 60 of the adapter,
and the session of step 3 the 100 its plan gives it."""
RUN: Final = " task run "
ON_THE_PC: Final = 4
"""The step of the call from the PC, made after the merge."""
IN_ITS_COUNT: Final = re.compile(r"al più (\d+) token d'ingresso")
"""The line of ``conto`` for a call: the number is the one the question of the step says."""
EVERY_CALL: Final = "ogni chiamata della sessione sta nel suo conto"
"""The line of ``conto`` for a session."""
WORST: Final = re.compile(rf"^worst case\s+(\d+(?:\.\d+)?) {models.CURRENCY}\b", re.MULTILINE)
"""How an ``atteso`` of the section says what a question reserves."""
AFTER_THE_MAC: Final = (
    "Alla fine, comunque sia andata: se questa parte non è passata niente si rilancia, e si torna "
    "dal revisore con questo file"
)
AFTER: Final = (
    "Alla fine, comunque sia andata: riattacca il Mac alla corrente. Se la prova non è passata "
    "niente si rilancia: si torna dal revisore con questo file"
)
"""The last line of a run that has the PC in it, whatever the proof said."""
ONLY_THE_MAC: Final = (
    f"Questa corsa fa i passi 1, 2 e 3: manca la chiamata dal PC, il passo {ON_THE_PC}, che si fa "
    "dal 6 gennaio 2027 con --solo-il-pc. La prova è fatta dei due file insieme."
)
"""What a run with ``--solo-il-mac`` says, at the top and under the verdict."""
ONLY_THE_PC: Final = (
    f"Questa corsa fa i passi 1 e {ON_THE_PC}: la chiamata dal Mac e la sessione, i passi 2 e 3, "
    "stanno nel file della corsa di prima, e senza quel file la prova non è intera."
)
"""What a run with ``--solo-il-pc`` says, at the top and under the verdict."""
THE_WHOLE: Final = models.Run((1, 2, 3, ON_THE_PC), AFTER)
THE_MAC: Final = models.Run((1, 2, 3), AFTER_THE_MAC, ONLY_THE_MAC)
THE_PC: Final = models.Run((1, ON_THE_PC), AFTER, ONLY_THE_PC, after_the_merge=True)


@dataclass
class Proof(models.Proof):
    needed: Decimal = Decimal(0)
    """What the questions of this run reserve, one after the other."""
    limit: str = ""
    """What Tommaso read in the console, as he wrote it."""


def reserved_by(todo: Mapping[int, Sequence[base.Block]]) -> Decimal:
    """The sum of the worst cases the questions of these steps say: from the guide, never a number
    written here. Each call closes its reservation before the next one asks: it is more than the
    run ever holds at once."""
    return sum(
        (
            Decimal(found)
            for blocks in todo.values()
            for block in blocks
            if block.kind == "atteso"
            for found in WORST.findall(block.body)
        ),
        Decimal(0),
    )


# ----------------------------------------------------------------------------------------
# What a step requires of the world
# ----------------------------------------------------------------------------------------


def another_code() -> str | None:
    """The Core that answers runs this code when ``GET /spend`` has the field M14.1d gives it."""
    return None if "overrun" in models.asked("/spend") else "GET /spend non ha overrun: riavviala"


def too_little_left(proof: Proof) -> str | None:
    left = models.asked("/spend")["left"]
    if left is None or Decimal(left) < proof.needed:
        return f"restano {left} {CURRENCY}, e la corsa ne prenota {dollars(proof.needed)}"
    return None


def past_the_count() -> str | None:
    found = models.asked("/spend")["overrun"]
    if found is None:
        return None
    return f"ELA è tornata alla finestra il {found['since']}: lo dice ela spend, riga window"


def without_the_site() -> str | None:
    declared = models.asked("/diagnostics")["scopes"].get(BROWSER_GUIDED, ())
    return None if SITE in declared else "ELA_BROWSER_SITES non lo ha"


def without_the_binary() -> str | None:
    return None if guided.binary_ready() else "non c'è, o non si può lanciare: uv sync --locked"


REQUIRED: Final[Mapping[str, Callable[[Proof], str | None]]] = {
    models.COMMIT: lambda proof: models.off_the_branch(proof, BRANCH),
    "l'albero è pulito": lambda _: models.dirty(),
    "uv run alembic current dice (head)": lambda _: models.off_the_head(),
    "ELA risponde": lambda _: models.silent(),
    "ELA gira dal codice di M14.1d": lambda _: another_code(),
    "nessun nodo è disponibile": lambda _: models.a_node(),
    "il provider del modello ha una chiave": lambda _: models.without_a_key(),
    "il tetto è dichiarato": lambda _: models.without_a_cap(),
    "nel mese resta ciò che questa corsa prenota": too_little_left,
    "nessuna chiamata ha passato il suo conto": lambda _: past_the_count(),
    f"{SITE} è fra i siti che ELA può aprire": lambda _: without_the_site(),
    "il binario di Claude Code c'è, e si può lanciare": lambda _: without_the_binary(),
    "il Mac è a batteria": lambda _: models.plugged_in(),
    "un nodo disponibile dichiara il tool del modello": lambda _: models.no_node_with_the_model(),
}
"""The vocabulary of ``richiede``: the line of the guide, and the check that says what is wrong."""


# ----------------------------------------------------------------------------------------
# The count: pure, so that each comparison has its negative case in the suite
# ----------------------------------------------------------------------------------------


def ratio(tokens: int, sent: int) -> str:
    """The number the measure of ADR 0091 §5 is made of, for the file."""
    return f"{Decimal(tokens) / Decimal(sent):.4f}" if sent else "?"


def count_failures(counted: int, tokens: int, sent: int | None) -> list[str]:
    """What is wrong with a call against its count: more tokens billed than counted — ELA goes back
    to the window —, or more bytes sent than the bytes weighed (ADR 0091 §2)."""
    if sent is None:
        return ["il risultato non ha i byte della richiesta"]
    failures: list[str] = []
    if tokens > counted:
        failures.append(f"fatturati {tokens} token d'ingresso, contati {counted}")
    if sent > counted - MARGIN_TOKENS:
        failures.append(f"mandati {sent} byte, pesati {counted - MARGIN_TOKENS}")
    return failures


def session_count_failures(output: Mapping[str, Any]) -> list[str]:
    """The same of a session, call by call: the room wrote how far the most billed one went past
    its weight, and it must be at most zero (ADR 0091 §7)."""
    most = output.get("input_minus_weighed_max")
    if most is None:
        return ["il risultato della sessione non ha input_minus_weighed_max"]
    return [f"una chiamata ha passato il suo conto di {most} token"] if int(most) > 0 else []


# ----------------------------------------------------------------------------------------
# The kinds
# ----------------------------------------------------------------------------------------


def requirements(number: int, block: base.Block, turn: models.Turn, proof: Proof) -> None:
    models.requirements(number, block, proof, REQUIRED)


def commands(number: int, block: base.Block, turn: models.Turn, proof: Proof) -> None:
    models.commands(number, block.lines, turn, proof, RUN_LIMIT)


def written_by_hand(number: int, block: base.Block, turn: models.Turn, proof: Proof) -> None:
    """``scrivi``: asked until there is something written. A fact, and neither a yes nor a no."""
    question = " ".join(block.lines)
    while not (said := proof.ask(f"[{number}] {question}: ").strip()):
        pass
    proof.limit = said
    proof.report.say(f"[{number}] SCRITTO: {question}")
    proof.report.say(f"    risposta di Tommaso: {said}")


def a_screen(number: int, block: base.Block, turn: models.Turn, proof: Proof) -> None:
    """``mostra``: the output of the line, whole, on the screen and in the file."""
    proof.report.say(f"[{number}] LA DOMANDA DI ELA, per intero:")
    commands(number, block, turn, proof)


def a_session(number: int, block: base.Block, turn: models.Turn, proof: Proof) -> None:
    """``sessione``: closed, with its true cost, at most what its question said."""
    (line,) = block.lines
    results = models.asked(f"/tasks/{turn.task_id}/results")
    found = guided.the_session(results)
    if found is not None:
        guided.written_session(proof.report, found)
        call = models.call_of(results)
        assert call is not None, "a result ended"
        models.counted(call, turn, proof)
    now = models.spending.Ledger.of(models.asked("/spend"))
    failures = guided.session_failures(line, results, turn.start.open, now.open)
    (step,) = models.asked(f"/tasks/{turn.task_id}")["steps"]
    cost, most = guided.cost_of(found), Decimal(step["arguments"]["max_cost_usd"])
    if cost is not None and cost > most:
        failures.append(f"è costata {dollars(cost)}, più dei {dollars(most)} che poteva")
    if failures:
        models.failed(number, "; ".join(failures), proof)
    proof.report.passed(number, f"la sessione {line}, chiusa, costo {cost} {CURRENCY}")


def a_count(number: int, block: base.Block, turn: models.Turn, proof: Proof) -> None:
    """``conto``: the last call of the step, or every call of its session."""
    (line,) = block.lines
    results = models.asked(f"/tasks/{turn.task_id}/results")
    call = models.call_of(results)
    if call is None:
        models.failed(number, "nessuna chiamata è finita", proof)
        return
    if line == EVERY_CALL:
        output: Mapping[str, Any] = (guided.the_session(results) or {}).get("output") or {}
        for index, (_, tokens, _, sent) in enumerate(output.get("per_call") or [], start=1):
            proof.report.say(f"    chiamata {index}: {ratio(tokens, sent)} token per byte")
        proof.report.say(
            f"    token fatturati meno contati, al più: {output.get('input_minus_weighed_max')}"
        )
        failures = session_count_failures(output)
    else:
        found = IN_ITS_COUNT.fullmatch(line)
        if found is None:
            raise ValueError(f"step {number}: {line!r} is not in the vocabulary of conto")
        sent = models.usage_of(results).get("request_bytes")
        proof.report.say(
            f"    {call.tokens_in} token d'ingresso su {sent} byte: "
            f"{ratio(call.tokens_in, int(sent or 0))} token per byte, contati {found.group(1)}"
        )
        failures = count_failures(int(found.group(1)), call.tokens_in, sent)
    if failures:
        proof.report.failure(number, "; ".join(failures))
    else:
        proof.report.passed(number, line)


DO: Final[Mapping[str, Callable[[int, base.Block, models.Turn, Any], None]]] = {
    "mano": models.a_hand,
    "scrivi": written_by_hand,
    "richiede": requirements,
    "comando": commands,
    "atteso": models.an_expectation,
    "mostra": a_screen,
    "occhio": models.an_eye,
    "chiamata": models.a_call,
    "sessione": a_session,
    "conto": a_count,
    "guarda": models.a_look,
    "spesa": models.a_ledger,
}
"""What each of :data:`KINDS` does."""


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


def default_out() -> Path:
    return Path.home() / "Downloads" / f"prova-m14.1d-{datetime.now():%Y%m%d-%H%M%S}.txt"


def main(argv: Sequence[str] | None = None, ask: base.Ask = input) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="il file dell'uscita")
    parts = parser.add_mutually_exclusive_group()
    for option, run_, words in (
        ("--solo-il-mac", THE_MAC, "i passi 1-3, sul branch, prima del merge"),
        ("--solo-il-pc", THE_PC, f"i passi 1 e {ON_THE_PC}, da main, dopo il merge"),
    ):
        parts.add_argument(option, action="store_const", dest="run", const=run_, help=words)
    arguments = parser.parse_args(argv)
    run: models.Run = arguments.run or THE_WHOLE
    out = arguments.out or default_out()
    todo = base.steps(base.blocks(GUIDE.read_text(encoding="utf-8"), HEADING))
    todo = {number: its for number, its in todo.items() if number in run.steps}
    with out.open("w", encoding="utf-8") as written:
        report = base.Report(written)
        report.say(f"La prova a mano di M14.1d, {datetime.now():%Y-%m-%d %H:%M:%S}")
        report.say(f"il file: {out}")
        if run.lacks is not None:
            report.say(run.lacks)
        proof = Proof(report, ask, "", run, needed=reserved_by(todo))
        report.say(f"questa corsa può costare al più {dollars(proof.needed)} {CURRENCY}")
        base.walk(report, todo, lambda number, its: models.a_step(number, its, proof, DO))
        report.say()
        models.the_measure(proof)
        if proof.limit:
            report.say(f"Il limite dell'organizzazione, letto nella console: {proof.limit}")
        report.verdict()
        if run.lacks is not None:
            report.say(run.lacks)
        report.say(run.after)
        report.say(f"Il file: {out}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
