"""La prova a mano intera di M14.7: un progetto nasce da una frase, Claude ci lavora, e il lavoro va
su GitHub (``docs/GETTING_STARTED.md``, sezione 38).

    uv run python scripts/prova_m14_7.py              # l'elenco dei pezzi, e quale fare adesso
    uv run python scripts/prova_m14_7.py --pezzo 3    # quel pezzo, dall'inizio o da dove era
    uv run python scripts/prova_m14_7.py --pezzo 3 --da-capo
    uv run python scripts/prova_m14_7.py --rifare     # che cosa rifare, dopo un codice cambiato

**La guida è la fonte di verità.** Lo script legge dalla sezione 38 i blocchi con il marcatore
sopra, ``<!-- prova: N.tipo -->``, con il lettore di ``scripts/prova_m6_3c.py``. Ogni ``### N.``
è **un pezzo** (decisione 180): ha un nome, un inizio e una fine suoi, si fa in un giorno
qualunque, si riprende dalla riga a cui era, e uno fallito non obbliga a rifare gli altri. Che cosa
una riga vuol dire lo dice una frase di un vocabolario chiuso — :data:`SENTENCES`, un tipo di
blocco alla volta —: una riga che nessuna frase riconosce ferma la prova prima di cominciare, e
``tests/docs/test_prova_m14_7.py`` tiene allineati i due.

I tipi, che la sezione spiega uno per uno: ``pezzo`` (quanto dura, quante sessioni, che cosa
guarda Tommaso), ``vuole`` (ciò che serve prima: se manca il pezzo è SALTATO, con che cosa fare),
``fai`` (lo script), ``aspetta`` (ELA che lavora, senza soglia di tempo: ogni domanda che arriva
intanto è fatta a Tommaso), ``mostra``, ``tocca`` (una parola di Tommaso, scritta di suo pugno),
``mano`` (ciò che fa con le mani, qui o sul telefono), ``atteso``, ``occhio`` e ``rifare`` (i file
che, se cambiano, obbligano a rifare il pezzo).

**Lo script non dice nessun sì al posto di Tommaso**: a ogni sì mostra ciò che ELA mostra, e manda
la parola che Tommaso ha scritto. Ciò che va male è un risultato: resta scritto, e lo script non lo
riprova.

**Su un'ELA di prova** (decisione 182), in ``~/ela-prova-m14-7``: database, progetti, porta e
gettone sono suoi; del 26 dicembre riusa solo il login. Dell'ELA vera legge l'indirizzo sulla
tailnet, la campanella e la chiave del modello dal ``.env``, come li legge ELA, e non li stampa. La
campanella passa da questo script, che toglie dall'avviso l'indirizzo da toccare: i cookie valgono
per host e non per porta, e l'ELA di prova aperta in una scheda di sempre toglierebbe al telefono
l'iscrizione a quella vera. **GitHub vero solo sul repository e con la chiave della prova di
GitHub**, in ``~/ela-prova-github``.
"""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import textwrap
import threading
import time
import traceback
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Final, TextIO
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))

import prova_m6_3c as base  # noqa: E402 — a sibling in scripts/, which is not a package

ROOT = base.ROOT
GUIDE = base.GUIDE
HEADING = "## 38. "
KINDS: Final = (
    "pezzo",
    "vuole",
    "fai",
    "aspetta",
    "mostra",
    "tocca",
    "mano",
    "atteso",
    "occhio",
    "rifare",
)
LOOKS: Final[Mapping[str, str]] = {
    "occhio": "una domanda all'occhio di Tommaso, su ciò che ha davanti",
}
"""The kinds of block that ask Tommaso's eye, each with its reason (M13.10b)."""
SHOWS: Final[Mapping[str, str]] = {
    "mostra": "stampa ciò che ELA dice o mostra, com'è",
    "tocca": "mostra la domanda di ELA e ciò su cui è, prima di prendere la parola di Tommaso",
    "mano": "fa aprire a Tommaso la pagina, sul telefono o nel browser, di cui l'occhio chiede",
}
"""The kinds of block that put in front of Tommaso what a question to his eye then asks."""
PROMISES: Final = ("dura", "sessioni", "guardi")
"""The lines of a ``pezzo``, all of them and in this order (decision 180)."""

BASE = Path.home() / "ela-prova-m14-7"
"""The folder of the proof: the one of 2026-12-26, whose login is used again (decision 182)."""
GITHUB = Path.home() / "ela-prova-github"
"""What the proof of GitHub left: its key, the name of its repository, the folder it began from."""
GITHUB_PROOF: Final = "sh ~/ELA/.git/m14.7-il-lavoro-su-un-progetto-reference/prova-github/prova.sh"
OUT = Path.home() / "Downloads"
FROM = ROOT
"""Where ELA is launched from: its ``.env`` is read there, by ELA and by nobody else."""
CLI: tuple[str, ...] = (sys.executable, "-I", "-m", "ela.cli")
"""A command of ELA's as anybody gives it. The checkout is on the path of this Python alone."""
BENT: tuple[str, ...] = (sys.executable, "-I", str(Path(__file__).resolve()), "--ela")
"""The same ``ela serve`` with one of the things no setting can change (:func:`bent`)."""
ROOMS: Final = frozenset(
    {"ela", "intera", "presi", "documenti", "stato.json", "ela.log", "lucchetto", ".DS_Store"}
    | {"stato-intera.json"}
)
"""Every name the two proofs put in :data:`BASE`: with any other in it, nothing is deleted."""
SEEN: Final = "on 2026-12-26"
"""``ELA_CLAUDE_TRAINING_SEEN``, as it was when Tommaso looked at the switch of his account."""
PHONE, REMOTE, BROWSER = "il telefono", "GitHub", "il browser"
CHARGE, EFFORT = "la soglia della carica", "l'effort"
SHORT = "un sì che dura quarantacinque secondi"
EXTRAS: Final = (PHONE, REMOTE, BROWSER, CHARGE, EFFORT, SHORT)
"""What ELA may be turned on with, beside what every piece has."""
SHORT_SECONDS: Final = 45
"""How long a yes lasts in the first half of piece 5 (decision 205): under the minute after which
ELA looks again, so that the question is back at the first look after it."""
WAS_OVER: Final = "that yes has expired"
"""What the question that comes back says of the yes before it."""
AGAIN_WITH: Final = ("accendi ELA", "porta la soglia", "trattieni il lavoro", "lascia andare")
"""How the lines begin that make ELA what it is: they are done again when a piece is taken up."""
CAP: Final = "2"
"""Dollars, the most the ELA of the proof may spend on the key of the model: piece 8 alone does."""
GUIDED: Final = ROOT / "docs" / "examples" / "policy-example.json"
ACCEPTED: Final = ("sì", "si", "sí", "s", "yes", "y")
REFUSED: Final = ("no", "n")
LOOK: Final = "LOOK"
ENDS: Final = frozenset({"CHECK_FAILED", "STUCK"})
BATTERY: Final = "project.battery_low"
AWAY: Final = "refs/heads/away"
"""Where, in the copy of a project, ELA puts what a session had in no commit when the Mac cut it."""
MUST_CHANGE: Final = "PLAN_MUST_CHANGE"
"""The session says it before the second no: the stage cannot pass as the roadmap has it."""
BOTH_NOES: Final = ("The first time:", "The second time:")
"""What ELA writes above each of the two reasons, in the question it stops with."""
SESSIONS: Final = frozenset({"PLAN", "WORK", "CHECK"})
"""The trades of a leg with a session of Claude in it: the others are of ELA alone."""
SIZES: Final[Mapping[str, str]] = {"telefono": "PHONE", "schermo": "SCREEN"}
ANSWERERS: Final[Mapping[str, str]] = {"telefono": "COMPANION", "Command Center": "CONSOLE"}
CODES: Final[Mapping[str, str]] = {"il telefono": "companion", "il Command Center": "console"}
ANSWERED: Final = frozenset({"APPROVAL_RESOLVED", "QUESTION_ANSWERED"})
NO_GITHUB: Final = (
    "hai detto no, e ELA non lo chiede più: ciò che resta di questo pezzo non può succedere. Se lo "
    "rilanci comincia da capo"
)
CONFIRMED: Final = "Anthropic confirmed"
"""What ``ela project logout`` says when the login holds nowhere any more, and only then."""
NOTICES: Final = ("what became of each notice", "what you asked of the bell")
"""How the two parts of ``ela project show`` about the bell begin."""
GOES_ON: Final = frozenset({"working", "waits"})
"""The states a project leaves by itself, with a session of Tommaso's plan."""
SIGNS: Final = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
"""What asks the script to end: a Ctrl-C, and a window that is closed, which may say it twice."""
SILENCE: Final = 90.0
"""Seconds ELA has to write what it did of a stage to look at."""
PASSED, FAILED, LACKING, BEGUN = "passato", "fallito", "incompleto", "cominciato"
NEVER: Final = "mai fatto"
ORDER: Final = (2, 6, 7, 8, 3, 4, 5, 9)
"""The proof is these pieces, in two halves that may be of two days (decision 232). **Not 1**: the
sentence, the model, the roadmap and the yes come back in 2, 4 and 5, and the report is read in 2.
It can still be done, if it is asked for by its number."""
NOT_ASKED: Final = "non serve: ciò che prova torna nei pezzi 2, 4 e 5"


class Halted(Exception):
    """The piece stops here, and why: what follows would measure something else."""


class Over(Halted):
    """It stops here for good: Tommaso said no to GitHub, and ELA goes on without it. Taken up again
    it would wait for what never comes, so it begins again from nothing."""


class Missing(Exception):
    """Something the piece needs is not there: it is skipped, with what to do."""


class Back(Exception):
    """What a line shows was not used: the piece goes back to it, and shows it again. Not a halt:
    launched again the piece would go on from the check, and find the same (decision 244)."""

    def __init__(self, line: str, why: str) -> None:
        super().__init__(why)
        self.line = line


# ----------------------------------------------------------------------------------------
# The sentences a line of a block may be: closed, one kind at a time
# ----------------------------------------------------------------------------------------

Gesture = Callable[..., None]
SENTENCES: Final[dict[str, list[tuple[str, re.Pattern[str], Gesture]]]] = {
    kind: [] for kind in ("vuole", "fai", "aspetta", "mostra", "tocca", "atteso")
}


def says(kind: str, sentence: str) -> Callable[[Gesture], Gesture]:
    """What a line of ``kind`` means when it is ``sentence``: each ``«…»`` is a word of the
    guide's."""
    pattern = re.compile(re.escape(sentence).replace("«…»", "«([^»]+)»"))

    def of(gesture: Gesture) -> Gesture:
        SENTENCES[kind].append((sentence, pattern, gesture))
        return gesture

    return of


def heard(kind: str, line: str) -> tuple[Gesture, tuple[str, ...]]:
    """What a line asks for, and its words: exactly one sentence is this line, or it is a mistake of
    the guide's."""
    found = [
        (gesture, said.groups())
        for _, pattern, gesture in SENTENCES[kind]
        if (said := pattern.fullmatch(line)) is not None
    ]
    if len(found) != 1:
        raise ValueError(f"«{kind}: {line}» è una riga che {len(found)} frasi riconoscono")
    return found[0]


def pieces(text: str) -> dict[int, list[base.Block]]:
    """The pieces of the section, every line of theirs already heard: a line nobody understands is
    found before anything begins, and never in the middle of a session that costs."""
    found = base.steps(base.blocks(text, HEADING))
    for number, blocks in found.items():
        if [one.kind for one in blocks][:1] != ["pezzo"] or blocks[-1].kind != "rifare":
            raise ValueError(f"il pezzo {number} non comincia con «pezzo» e finisce con «rifare»")
        for block in blocks:
            if block.kind not in KINDS:
                raise ValueError(f"il pezzo {number} ha un blocco «{block.kind}» che non conosco")
            if block.kind in SENTENCES:
                for line in block.lines:
                    heard(block.kind, line)
        promised(blocks)
    return found


def promised(blocks: Sequence[base.Block]) -> dict[str, str]:
    """How long a piece lasts, how many sessions it takes, and what Tommaso looks at."""
    said = dict(line.split(": ", 1) for line in blocks[0].lines)
    if tuple(said) != PROMISES:
        raise ValueError(f"un pezzo dice {', '.join(PROMISES)}, e questo {', '.join(said)}")
    return said


def named(text: str, number: int) -> str:
    """The name of a piece: the title of its step in the guide."""
    found = re.search(rf"^### {number}\. (.+)$", base.section(text, HEADING), re.MULTILINE)
    if found is None:
        raise ValueError(f"il pezzo {number} non ha un titolo")
    return found[1]


def to_redo(blocks: Sequence[base.Block], changed: Iterable[str]) -> list[str]:
    """The files among ``changed`` for which a piece is to be done again (decision 183)."""
    patterns = blocks[-1].lines
    return sorted(one for one in changed if any(fnmatch.fnmatchcase(one, p) for p in patterns))


# ----------------------------------------------------------------------------------------
# What is seen, and what stays written
# ----------------------------------------------------------------------------------------


def cleaned(text: str, private: Iterable[str] = ()) -> str:
    """In the file no address of a mailbox or of a login, no key, no code, no address of the
    tailnet."""
    for one in private:
        text = text.replace(one, "<nascosto>") if one else text
    text = re.sub(r"\b(?:sk-ant-[\w-]+|github_pat_\w+|gh[pousr]_\w+)", "<chiave>", text)
    text = re.sub(r"https?://\S*(?:oauth|code=|state=)\S*", "<indirizzo di login>", text)
    return re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<posta>", text)


def wide() -> int:
    return max(40, min(100, shutil.get_terminal_size((100, 40)).columns))


def wrapped(text: str) -> str:
    """Every line within the Terminal, no word broken, each with its own margin."""
    made: list[str] = []
    for line in text.split("\n"):
        margin = line[: len(line) - len(line.lstrip(" "))]
        made += textwrap.wrap(
            line,
            wide(),
            subsequent_indent=margin,
            break_long_words=False,
            break_on_hyphens=False,
        ) or [""]
    return "\n".join(made)


class Diary(base.Report):  # type: ignore[misc]
    """The report of the other proofs, with what the screen has and the file never does."""

    def __init__(self, out: TextIO) -> None:
        super().__init__(out)
        self.private: set[str] = set()

    def say(self, text: str = "") -> None:
        self.show(text)
        self.write(text)

    def show(self, text: str = "") -> None:
        """On the screen alone. **A Terminal that was closed takes nothing any more**, and what is
        done after — ELA put away, first of all — is done all the same."""
        try:
            print(wrapped(text), flush=True)
        except OSError:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 — to the end

    def write(self, text: str) -> None:
        """In the file alone."""
        said = cleaned(text, self.private)
        self.out.write(said + "\n")
        self.out.flush()
        self.lines.append(said)


# ----------------------------------------------------------------------------------------
# What a proof done in many days remembers
# ----------------------------------------------------------------------------------------


class Memory:
    """``stato-intera.json``: the port, and for each piece how it stands, where it was, and the
    commit it began at."""

    def __init__(self, file: Path) -> None:
        self.file = file
        self.all: dict[str, Any] = {"pezzi": {}}
        if file.exists():
            self.all = json.loads(file.read_text(encoding="utf-8"))

    def save(self) -> None:
        if not self.file.parent.exists():  # the last piece took the folder away
            return
        new = self.file.with_suffix(".nuovo")
        new.write_text(json.dumps(self.all, ensure_ascii=False, indent=1), encoding="utf-8")
        new.replace(self.file)

    def piece(self, number: int) -> dict[str, Any]:
        found: dict[str, Any] = self.all["pezzi"].setdefault(str(number), {"stato": NEVER})
        return found

    def begin(self, number: int, *, anew: bool) -> None:
        """One cut in the middle goes on from its line. **A piece that is over, however it went,
        begins again from nothing**, as with ``anew``: with the project of before it would find
        every stage done, and prove nothing (decision 183)."""
        if anew or "riga" not in self.piece(number):
            self.all["pezzi"].pop(str(number), None)

    def port(self) -> int:
        """The same at every launch, so that the page the phone has open is still that one; another
        if somebody took it meanwhile."""
        for wanted in (self.all.get("porta", 0), 0):
            with socket.socket() as free:
                free.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    free.bind(("127.0.0.1", wanted))
                except OSError:
                    continue
                self.all["porta"] = free.getsockname()[1]
                break
        self.save()
        return int(self.all["porta"])


# ----------------------------------------------------------------------------------------
# The bell between ELA and ntfy
# ----------------------------------------------------------------------------------------


class Bell:
    """Where the ELA of the proof rings: it hands the notice to the real ntfy without the address to
    touch, says that it is of the proof, and counts."""

    def __init__(self, beyond: str) -> None:
        self.beyond = beyond
        self.rung: list[int] = []
        """What ntfy answered, one for each notice."""
        outer = self

        class Door(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                sent = self.rfile.read(int(self.headers.get("content-length", "0")))
                self.send_response(outer.hand_on(json.loads(sent)))
                self.end_headers()

            def log_message(self, format: str, *args: Any) -> None:
                """Nothing: the topic is a secret."""

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Door)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def hand_on(self, notice: dict[str, Any]) -> int:
        import httpx

        notice = {key: value for key, value in notice.items() if key != "click"}
        notice["title"] = f"{notice.get('title', 'ELA')} — la prova"
        try:
            with httpx.Client(trust_env=False, timeout=10) as client:
                code = client.post(self.beyond, json=notice).status_code
        except httpx.HTTPError:
            code = 502
        self.rung.append(code)
        return code

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


# ----------------------------------------------------------------------------------------
# The ELA of the proof
# ----------------------------------------------------------------------------------------


def places(folder: Path, port: int, token: str) -> dict[str, str]:
    """**Every place of ELA's, moved into the folder of the proof** (decisions 119 and 182): the
    environment wins over the ``.env``, whatever it says. An empty line is not enough where ELA
    reads it as one nobody wrote: there a folder of the proof is named."""
    house = folder / "intera"
    return {
        "ELA_DB_URL": f"sqlite:///{house / 'ela.db'}",
        "ELA_WORKSPACE_DIR": str(house / "workspace"),
        "ELA_CAPTURE_DIR": str(house / "captures"),
        "ELA_PROJECTS_DIR": str(house / "projects"),
        "ELA_CLAUDE_CONFIG_DIR": str(folder / "ela" / "claude"),
        "ELA_NODE_STATE_DIR": str(house / "nodo"),
        "ELA_BROWSER_PROFILE_DIR": str(house / "browser-profile"),
        "ELA_MEMORY_DIR": str(house / "memoria"),
        "ELA_FS_ROOT": str(folder / "documenti"),
        "ELA_FS_SCOPE": '["qui"]',
        "ELA_TERMINAL_PROGRAMS": "[]",
        "ELA_BROWSER_SITES": "[]",
        "ELA_API_HOST": "127.0.0.1",
        "ELA_API_PORT": str(port),
        "ELA_API_TOKEN": token,
        "ELA_API_TAILNET_HOST": "",
        "ELA_NTFY_TOPIC": "",
        "ELA_GITHUB_TOKEN_FILE": "",
        "ELA_SPENDING_CAP_USD": "0",
        "ELA_CLAUDE_TRAINING_SEEN": SEEN,
        "ELA_PERCEPTION_ENABLED": "false",
        "ELA_VOICE_ENABLED": "false",
        "ELA_LISTEN_ENABLED": "false",
    }


def environment(
    folder: Path, port: int, token: str, extras: Sequence[str], bell: str
) -> dict[str, str]:
    """What the ELA of the proof receives: what a program needs, its places, and what the piece
    turned it on with. For the phone the address and the topic are the real ones, which ELA reads
    from the ``.env``: here they are only not taken away."""
    kept = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "TERM", "LANG")
    world = {name: os.environ[name] for name in kept if os.environ.get(name)}
    world |= places(folder, port, token)
    if PHONE in extras:
        del world["ELA_API_TAILNET_HOST"], world["ELA_NTFY_TOPIC"]
        world["ELA_NTFY_URL"] = bell
    if REMOTE in extras:
        world["ELA_GITHUB_TOKEN_FILE"] = str(GITHUB / "chiave")
    if BROWSER in extras:
        world |= {"ELA_BROWSER_SITES": '["example.com"]', "ELA_SPENDING_CAP_USD": CAP}
    if EFFORT in extras:
        world["PROVA_EFFORT"] = str(folder / "intera" / "effort.jsonl")
    if SHORT in extras:
        world["ELA_AUTHORIZATION_TTL_SECONDS"] = str(SHORT_SECONDS)
    return world


def which_ela(extras: Sequence[str]) -> tuple[str, ...]:
    """The command of ELA, or :func:`bent` where the piece moves something no setting can."""
    return BENT if {CHARGE, EFFORT, SHORT} & set(extras) else CLI


def bent(arguments: Sequence[str]) -> None:
    """``--ela serve``: ELA as it is, but for three things no setting can change. ``SIGUSR1`` takes
    the charge under which nothing goes on to a hundred; ``SIGUSR2`` takes the room on the disk
    under which nothing goes on beyond any disk, and the next one puts it back; and the body of each
    call of a guided session is read, on its way to the provider, for the fields that say how hard
    the model is asked to think: M14.8 needs them (decision 181). It starts nowhere but in the
    folder of the proof."""
    database = os.environ.get("ELA_DB_URL", "")
    if not database.startswith(f"sqlite:///{BASE}/"):
        sys.exit("non parto: il database non è quello della prova")
    from ela.cli.app import main as ela
    from ela.executive import ground
    from ela.providers.anthropic.gateway import AnthropicGateway

    signal.signal(signal.SIGUSR1, lambda *_: setattr(ground, "CHARGE_LEAST", 100))
    least = [10**18, ground.DISK_LEAST]

    def other(*_: Any) -> None:
        ground.DISK_LEAST = least[0]  # type: ignore[misc]
        least.reverse()

    signal.signal(signal.SIGUSR2, other)
    kept = os.environ.pop("PROVA_EFFORT", None)
    if kept is not None:
        forward = AnthropicGateway.forward

        async def reading(self: Any, admission: Any, body: bytes, beta: str | None) -> Any:
            with Path(kept).open("a", encoding="utf-8") as file:
                file.write(json.dumps(how_hard(body), ensure_ascii=False) + "\n")
            return await forward(self, admission, body, beta)

        AnthropicGateway.forward = reading  # type: ignore[method-assign]
    sys.argv = ["ela", *arguments]
    ela()


def how_hard(body: bytes) -> dict[str, Any]:
    """The fields of a call that say how hard the model is asked to think, and never its words."""
    asked = json.loads(body)
    return {
        "model": asked.get("model"),
        "effort": (asked.get("output_config") or {}).get("effort"),
        "thinking": (asked.get("thinking") or {}).get("type"),
        "max_tokens": asked.get("max_tokens"),
    }


class Ela:
    """The ELA of the proof: on, off, and its commands."""

    def __init__(self, folder: Path, memory: Memory) -> None:
        self.folder, self.memory, self.port = folder, memory, memory.port()
        self.token = secrets.token_urlsafe(32)  # of this launch, and in no file
        self.extras: tuple[str, ...] = ()
        self.bell: Bell | None = None
        self.process: subprocess.Popen[bytes] | None = None

    @property
    def log(self) -> Path:
        return self.folder / "intera" / "ela.log"

    def world(self) -> dict[str, str]:
        bell = "" if self.bell is None else self.bell.url
        return environment(self.folder, self.port, self.token, self.extras, bell)

    def last_words(self) -> str:
        if not self.log.exists():
            return ""
        lines = self.log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:]
        return "\n".join(f"  | {cleaned(line)[:300]}" for line in lines)

    def migrate(self) -> None:
        """The migrations, on the database of the proof alone."""
        done = subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "alembic",
                "-c",
                str(ROOT / "alembic.ini"),
                "upgrade",
                "head",
            ],
            cwd=FROM,
            env=self.world(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if done.returncode != 0:
            raise Halted(f"il database della prova non si è fatto: {done.stderr.strip()[-600:]}")

    def on(self, extras: Sequence[str]) -> float:
        """Turned on, and how long it took: it answers, or this says its last words."""
        self.left_over()
        self.extras, self.port = tuple(extras), self.memory.port()
        if PHONE in extras and self.bell is None:
            self.bell = Bell(beyond_the_bell())
        self.migrate()
        began = time.monotonic()
        command = which_ela(extras)
        with self.log.open("ab") as log:
            self.process = subprocess.Popen(
                [*command, "serve"],
                cwd=FROM,
                env=self.world(),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        self.memory.all["accesa"] = [self.process.pid, born_at(self.process.pid)]
        self.memory.save()
        while time.monotonic() - began < 60:
            if self.process.poll() is not None:
                raise Halted(f"l'ELA della prova non si è accesa:\n{self.last_words()}")
            try:
                self.get("/health")
                return time.monotonic() - began
            except OSError:
                time.sleep(0.2)
        raise Halted(f"l'ELA della prova non risponde dopo un minuto:\n{self.last_words()}")

    def left_over(self) -> None:
        """One that this script turned on and could not turn off, because it was killed: it is found
        by its pid and by the instant it was born at, or it is somebody else's."""
        pid, born = self.memory.all.pop("accesa", (0, ""))
        if not born or born_at(pid) != born:
            return
        os.kill(pid, signal.SIGINT)
        end = time.monotonic() + 90
        while born_at(pid) == born:
            if time.monotonic() > end:
                raise Halted(f"l'ELA della prova di prima, il processo {pid}, non si spegne")
            time.sleep(0.2)

    def off(self) -> str:
        """As Tommaso would turn it off, and how it went."""
        process, self.process = self.process, None
        if process is None:
            return "non era accesa"
        began = time.monotonic()
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
        try:
            process.wait(90)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            self.memory.all.pop("accesa", None)
            return "NON SI È SPENTA in un minuto e mezzo, e l'ho uccisa"
        self.memory.all.pop("accesa", None)
        return f"spenta in {time.monotonic() - began:.1f} s"

    def get(self, path: str) -> Any:
        import httpx

        if self.process is None or self.process.poll() is not None:
            raise Halted(f"l'ELA della prova è spenta, o è caduta:\n{self.last_words()}")
        head = {"authorization": f"Bearer {self.token}"}
        with httpx.Client(trust_env=False, timeout=60) as client:
            try:
                answer = client.get(f"http://127.0.0.1:{self.port}{path}", headers=head)
            except httpx.TransportError as gone:
                raise OSError(type(gone).__name__) from None
        if answer.status_code != 200:
            raise Halted(f"ELA risponde {answer.status_code} a {path}: {answer.text[:400]}")
        return answer.json()

    def command(self, *words: str) -> subprocess.CompletedProcess[str]:
        """A command of ELA's: what it prints is what anybody who uses it sees."""
        return subprocess.run(
            [*CLI, *words],
            cwd=FROM,
            env=self.world(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=900,
        )

    def do(self, *words: str) -> Any:
        """A command that must work, and its answer. ``words`` are the command and then its
        arguments, the last ones after ``--`` when they are somebody's words."""
        said = self.command(*words[:2], "--json", *words[2:])
        if said.returncode != 0:
            why = said.stderr.strip()[-500:]
            raise Halted(f"«ela {' '.join(words[:2])}» ha detto di no ({said.returncode}): {why}")
        return json.loads(said.stdout)


def born_at(pid: int) -> str:
    """When a process was born, as ``ps`` says it, or nothing if there is none."""
    asked = ["/bin/ps", "-o", "lstart=", "-p", str(pid)]
    return subprocess.run(asked, capture_output=True, text=True, check=False).stdout.strip()


def beyond_the_bell() -> str:
    """Where the bell of the real ELA rings, as its own settings say."""
    from ela.providers.ntfy import NtfySettings

    return str(NtfySettings().ntfy_url)


def tailnet_host() -> str | None:
    """The address of this Mac on the tailnet, as the settings of the real ELA say."""
    from ela.composition.settings import ApiSettings

    return ApiSettings().api_tailnet_host


def bell_is_there() -> bool:
    from ela.providers.ntfy import NtfySettings

    return bool(NtfySettings().configured)


def true_database() -> dict[str, str]:
    """Size and hour of the database of the real ELA and of the two files beside it: looked at from
    outside, and never opened."""
    from ela.infrastructure.persistence.settings import PersistenceSettings

    where = PersistenceSettings().db_url
    if "///" not in where:
        return {}
    file = FROM / Path(where.split("///", 1)[1]).expanduser()
    if file.resolve().is_relative_to(BASE.resolve()):
        raise Halted("la configurazione dell'ELA vera nomina il database della prova")
    seen = {}
    for one in (file, *(file.with_name(file.name + tail) for tail in ("-wal", "-shm"))):
        seen[one.name] = f"{one.stat().st_size}, {one.stat().st_mtime_ns}" if one.exists() else ""
    return seen


def alive(project: str | None, kind: str | None = None) -> int:
    """How many processes of the kernel carry the mark of a fence: of the project, or of the login;
    of one trade, or of all."""
    from ela.infrastructure.machine.fences.kernel import loaded
    from ela.infrastructure.machine.fences.profile import MARK_PREFIX, FenceKind

    kernel = loaded()
    if kernel is None:
        return 0
    owners = [UUID(int=0).hex] if project is None else [UUID(project).hex]
    kinds = [one for one in FenceKind if kind is None or one.value == kind]
    marks = [f"{MARK_PREFIX}{one}.{owner}" for owner in owners for one in kinds]
    return sum(1 for pid in kernel.pids() if any(kernel.holds(pid, mark) for mark in marks))


def charge() -> tuple[str, int | None]:
    """What this Mac runs on, and how much is left, read as ELA reads it."""
    from ela.composition.system import charge_of_a_mac

    source, left = asyncio.run(charge_of_a_mac())
    return source.value, left


def there_on_github(name: str) -> dict[str, str]:
    """The branches of the repository of the proof, asked with its key."""
    from ela.domain import ErrorMetadata
    from ela.infrastructure.github import GitHubHost

    found = asyncio.run(GitHubHost(GITHUB / "chiave").heads(name))
    if isinstance(found, ErrorMetadata):
        raise Halted(f"GitHub non dice i suoi branch: {found.message}")
    return {one: at for one, at in found.items() if one.startswith("refs/heads/")}


def git(*arguments: str, cwd: Path) -> str:
    """Git in a folder of the proof: nothing of who launches it, and a name of its own."""
    who = {
        f"GIT_{who}_{what}": value
        for who in ("AUTHOR", "COMMITTER")
        for what, value in (("NAME", "La prova"), ("EMAIL", "prova@localhost"))
    }
    world = {
        "PATH": os.environ["PATH"],
        "HOME": str(cwd),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        **who,
    }
    done = subprocess.run(
        ["git", *arguments], cwd=cwd, env=world, capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise Halted(f"git {arguments[0]}: {done.stderr.strip()[-400:]}")
    return done.stdout.strip()


def opened(what: str) -> None:
    """A page, in Tommaso's browser."""
    subprocess.run(["/usr/bin/open", what], check=False)


# ----------------------------------------------------------------------------------------
# A piece, walked
# ----------------------------------------------------------------------------------------


class Walk:
    """One piece being done: the ELA of the proof, what is written, and where it was."""

    def __init__(
        self, number: int, blocks: Sequence[base.Block], memory: Memory, diary: Diary, ela: Ela
    ) -> None:
        self.number, self.blocks = number, blocks
        self.memory, self.diary, self.ela = memory, diary, ela
        self.told: str | None = None

    # what the piece remembers -----------------------------------------------------------

    @property
    def kept(self) -> dict[str, Any]:
        found: dict[str, Any] = self.memory.piece(self.number).setdefault("dati", {})
        return found

    def keep(self, **what: Any) -> None:
        self.kept.update(what)
        self.memory.save()

    @property
    def project(self) -> str:
        if "progetto" not in self.kept:
            raise Halted("il progetto di questo pezzo non è ancora nato")
        return str(self.kept["progetto"])

    def now(self) -> dict[str, Any]:
        found: dict[str, Any] = self.ela.get(f"/projects/{self.project}")
        return found

    # what is asked of Tommaso -----------------------------------------------------------

    def ask(self, question: str) -> str:
        try:
            said = input(f"\n{wrapped(question)}\n> ").strip()
        except (EOFError, OSError):
            raise KeyboardInterrupt from None
        self.diary.write(f"{question}\n> {said}")
        return said

    def enter(self, what: str) -> None:
        self.ask(f"Premi Invio {what}.")

    def yes_or_no(self, question: str) -> bool:
        while True:
            said = self.ask(f"{question} Scrivi sì o no.").casefold()
            if said in ACCEPTED or said in REFUSED:
                return said in ACCEPTED

    def pages(self, text: str) -> None:
        """A long text, one screen at a time, whole on the screen and whole in the file."""
        high = max(12, shutil.get_terminal_size((100, 40)).lines - 5)
        lines = wrapped(text.rstrip("\n")).split("\n")
        for at in range(0, len(lines), high):
            print("\n".join(lines[at : at + high]), flush=True)
            left = len(lines) - at - high
            if left > 0:
                more = input(f"\n… ancora {left} righe: Invio, o q e Invio per saltarle\n> ")
                if more.strip().casefold() == "q":
                    break
        self.diary.write(text)

    # the walk ---------------------------------------------------------------------------

    def passed(self, what: str) -> None:
        self.diary.passed(self.number, what)

    def failed(self, what: str, more: str = "") -> None:
        self.diary.failure(self.number, what, more)

    def unproven(self, why: str) -> None:
        self.diary.skipped(self.number, why)

    def claim(self, holds: bool, what: str, otherwise: str = "") -> None:
        if holds:
            self.passed(what)
        else:
            self.failed(what, otherwise)

    def through(self) -> None:
        """Every line from where the piece was: the place is written before a line is done, so that
        one cut in the middle is done again, and each of them looks first at what is there."""
        at, line = self.memory.piece(self.number).get("riga", [0, 0])
        if at:
            self.again(at, line)
        places = [
            (block_at, line_at)
            for block_at, block in enumerate(self.blocks)
            for line_at in range(len(block.lines) if block.kind in SENTENCES else 1)
        ]
        here = sum(place < (at, line) for place in places)
        while here < len(places):
            block_at, line_at = places[here]
            self.memory.piece(self.number)["riga"] = [block_at, line_at]
            self.memory.save()
            try:
                self.one(block_at, self.blocks[block_at], line_at)
            except Back as back:
                self.diary.say(f"[{self.number}] {back}")
                shown = [self.blocks[a].lines[b] == back.line for a, b in places[:here]]
                here = max(place for place, is_it in enumerate(shown) if is_it)
            else:
                here += 1

    def again(self, at: int, line: int) -> None:
        """ELA as it was where the piece goes on: the last way it was turned on, and what keeps the
        work since."""
        done = [
            one
            for place, block in enumerate(self.blocks[: at + 1])
            if block.kind == "fai"
            for one in block.lines[: line if place == at else None]
        ]
        turned = [place for place, one in enumerate(done) if one.startswith("accendi ELA")]
        self.diary.say(f"[{self.number}] riprendo da dove era")
        for one in done[turned[-1] :] if turned else ():
            if one.startswith(AGAIN_WITH):
                gesture, words = heard("fai", one)
                gesture(self, *words)
        if turned and self.kept.get("fermato"):
            the_go_on(self)
            del self.kept["fermato"]
            self.memory.save()

    def one(self, at: int, block: base.Block, line_at: int) -> None:
        if block.kind in SENTENCES:
            line = block.lines[line_at]
            self.diary.write(f"— {block.kind}: {line}")
            gesture, words = heard(block.kind, line)
            gesture(self, *words)
        elif block.kind == "mano":
            self.diary.say(f"\n[{self.number}] TOCCA A TE. {' '.join(block.lines)}")
            if self.blocks[at + 1].kind != "aspetta":
                self.enter("quando l'hai fatto")
        elif block.kind == "occhio":
            question = " ".join(block.lines)
            yes = self.yes_or_no(f"[{self.number}] GUARDA. {question}")
            self.diary.looked(self.number, question, yes)
            if not yes:
                self.ask("Che cosa vedi, invece? Una riga, con parole tue.")

    # waiting for ELA ----------------------------------------------------------------------

    def until(
        self, reached: Callable[[dict[str, Any]], bool], *, at_the_end: bool = False
    ) -> dict[str, Any]:
        """Until the project is where the piece needs it. What ELA asks in the meantime is asked of
        Tommaso, and what stops it is a result; that every stage is done stops it too, but not where
        something is waited for ``at_the_end``."""
        since = said = time.monotonic()
        while True:
            now = self.now()
            if reached(now):
                self.keep(risposta=self.last_answer())
                return now
            words = f"{now['state']}: {now['what']}"
            words += f" ({now['reason']})" if now["reason"] else ""
            if words != self.told:
                self.told, since, said = words, time.monotonic(), time.monotonic()
                self.diary.say(f"  {datetime.now():%H:%M:%S}  {words}")
            elif time.monotonic() - said > 60:
                said = time.monotonic()
                minutes = (said - since) / 60
                self.diary.show(f"  {datetime.now():%H:%M:%S}  … da {minutes:.0f} minuti")
            if now["state"] == "done" and not at_the_end:
                raise Halted("ogni tappa è fatta, e ciò che questo pezzo aspettava non è venuto")
            if not self.meanwhile(now):
                time.sleep(1)

    def meanwhile(self, now: dict[str, Any]) -> bool:
        """What ELA asks that the piece was not waiting for, asked of Tommaso; whether it did."""
        needs = now["needs"]
        if now["reason"] == "project.login_expired":
            self.diary.say("Il login di Claude è scaduto: si rifà adesso.")
            the_login(self)  # and nothing else: ELA goes on by itself after it
        elif needs == "model":
            the_model(self)
        elif needs == "yes":
            the_roadmap(self, None, None)
        elif needs == "answer":
            for question in now["questions"]:
                self.keep(chieste=[*self.kept.get("chieste", []), question["cause"]])
                self.answer(question)
        elif needs == "sending":
            self.sending(now)
        elif needs == "resume":
            the_go_on(self)
        elif now["state"] == "closed":
            raise Halted(
                f"ELA non va più avanti: {now['what']} ({now['reason']}). {now['why'][:600]}"
            )
        else:
            return False
        return True

    def answers(self) -> list[dict[str, Any]]:
        """Every answer the audit holds, the last first."""
        found = self.ela.get("/audit?newest_first=true")
        return [one for one in found if one["event_type"] in ANSWERED]

    def last_answer(self) -> str:
        return next((str(one["id"]) for one in self.answers()), "")

    def answered_by(self, answer: dict[str, Any]) -> str:
        """The role of who gave an answer, ``LOCAL`` for the Terminal of this Mac."""
        roles = {one["id"]: one["role"] for one in self.ela.get("/devices")}
        who = answer["actor"]["id"]
        return str(roles.get(who, "LOCAL"))

    # his words, taken to ELA ----------------------------------------------------------------

    def question(self, asked: dict[str, Any]) -> None:
        """A question as ``ela question list`` writes it: its own part."""
        printed = "\n" + self.ela.command("question", "list").stdout
        parts = printed.split("\nquestion  ")
        mine = next((one for one in parts if one.startswith(asked["id"][:8])), None)
        self.diary.say("\n" + (f"question  {mine.rstrip()}" if mine else asked["text"]))

    def answer(self, asked: dict[str, Any], prompt: str = "La tua risposta") -> str:
        """The question, and Tommaso's words to it, until ELA takes them; as what it took them."""
        self.question(asked)
        choices = (
            ": il numero di una scelta, o parole tue." if asked["choices"] else ", a parole tue."
        )
        if asked.get("has_a_yes"):
            choices = ": 1 è il sì, e ogni altra parola è lavoro da rifare."
        while True:
            words = self.ask(prompt + choices)
            if not words:
                continue
            if asked.get("has_a_yes") and words.casefold() in ACCEPTED:
                self.diary.say("Per ELA il sì è il numero: «sì» sarebbe una modifica. Scrivi 1.")
                continue
            said = self.ela.command("question", "answer", "--json", "--", asked["id"], words)
            if said.returncode == 0:
                taken = json.loads(said.stdout)
                self.diary.say(f"ELA l'ha presa come «{taken['taken']}»: {taken['what']}")
                return str(taken["taken"])
            self.diary.say(f"ELA non l'ha presa: {said.stderr.strip()[-400:]}")

    def alone(self) -> None:
        """A project another piece left in the middle goes on as soon as ELA is on, and would take
        of Tommaso's plan in here: it is stopped, and its piece asks before it goes on. One that
        waits for Tommaso takes nothing, and stays as it is."""
        for one in self.ela.get("/projects"):
            if one["id"] == self.kept.get("progetto") or one["state"] not in GOES_ON:
                continue
            self.ela.do("project", "stop", one["id"])
            for piece in self.memory.all["pezzi"].values():
                if piece.get("dati", {}).get("progetto") == one["id"]:
                    piece["dati"]["fermato"] = True
            self.memory.save()
            self.diary.say(f"[{self.number}] ho fermato {one['id'][:8]}, che è di un altro pezzo")

    def waiting(self, task: str | None) -> dict[str, Any] | None:
        """The approval a task waits for."""
        found = self.ela.get("/approvals")
        return next((one for one in found if one["task_id"] == task), None)

    def sending(self, now: dict[str, Any]) -> None:
        """What would go to GitHub, and Tommaso's yes or no, here."""
        asked = self.waiting(now["github"]["asks"])
        if asked is not None and not self.consent(asked):
            raise Over(NO_GITHUB)

    def consent(self, asked: dict[str, Any]) -> bool:
        self.diary.say("\n" + self.ela.command("approvals").stdout.rstrip())
        yes = self.yes_or_no("Va bene?")
        self.keep(approvata=asked["id"])
        self.ela.do(
            "task", "approve" if yes else "deny", asked["task_id"], "--approval", asked["id"]
        )
        return yes


# ----------------------------------------------------------------------------------------
# «vuole»: what a piece needs, or it is skipped with what to do
# ----------------------------------------------------------------------------------------


@says("vuole", "i recinti di questo Mac")
def fences_hold(walk: Walk) -> None:
    from ela.infrastructure.machine.fences.kernel import loaded

    if loaded() is None:
        raise Missing("su questo Mac i recinti non ci sono: qui i progetti non lavorano")
    walk.passed("i recinti di questo Mac ci sono")


@says("vuole", "il telefono: l'indirizzo sulla tailnet e la campanella dell'ELA vera")
def phone_there(walk: Walk) -> None:
    host = tailnet_host()
    if host is None:
        raise Missing("il .env non dice ELA_API_TAILNET_HOST: sezione 12 della guida")
    if not bell_is_there():
        raise Missing("il .env non dice ELA_NTFY_TOPIC: sezione 13 della guida")
    walk.diary.private.add(host)
    walk.passed("l'indirizzo sulla tailnet e la campanella ci sono")


@says("vuole", "la prova di GitHub già fatta, e non tolta")
def github_there(walk: Walk) -> None:
    lacking = [
        one for one in ("chiave", "repository.txt", "progetto") if not (GITHUB / one).exists()
    ]
    if lacking:
        raise Missing(
            f"in {GITHUB} non c'è {', '.join(lacking)}: prima lancia {GITHUB_PROOF} fino in fondo, "
            "senza --togli"
        )
    walk.keep(repository=(GITHUB / "repository.txt").read_text(encoding="utf-8").strip())
    walk.passed(
        f"la prova di GitHub ha lasciato la chiave, e il repository {walk.kept['repository']}"
    )


@says("vuole", "chi scarica i pacchetti di «…» e di «…»")
def managers_there(walk: Walk, *managers: str) -> None:
    from ela.infrastructure.machine.fences.fetcher import toolchain

    found = toolchain()
    lacking = [
        name
        for name in managers
        if (found.python if name == "pip" else found.npm if name == "npm" else None) is None
    ]
    if lacking:
        raise Missing(f"su questo Mac non trovo {', '.join(lacking)}: installalo, e rilancia")
    walk.passed(f"su questo Mac ci sono {' e '.join(managers)}")


@says("vuole", "la batteria sopra il «…» per cento")
def charged(walk: Walk, least: str) -> None:
    _, left = charge()
    if left is None or left <= int(least):
        raise Missing(f"la batteria è al {left} %: caricala sopra il {least}, e rilancia")
    walk.passed(f"la batteria è al {left} %")


@says("vuole", "la chiave del modello nel .env")
def key_there(walk: Walk) -> None:
    from ela.providers.anthropic import AnthropicSettings

    if AnthropicSettings().anthropic_api_key is None:
        raise Missing(
            "il .env non ha la chiave del modello: questo pezzo la usa, per pochi centesimi"
        )
    walk.passed("la chiave del modello c'è")


# ----------------------------------------------------------------------------------------
# «fai»: what the script does by itself
# ----------------------------------------------------------------------------------------


def turn_on(walk: Walk, *extras: str) -> None:
    unknown = set(extras) - set(EXTRAS)
    if unknown:
        raise ValueError(f"non so accendere ELA con {unknown}")
    if walk.ela.process is not None:
        walk.ela.off()
    bell = walk.ela.bell
    took = walk.ela.on(extras)
    walk.diary.say(f"[{walk.number}] l'ELA della prova è accesa in {took:.1f} s")
    if walk.ela.bell is not bell and "squilli" in walk.kept:
        walk.keep(squilli=0)  # the script was launched again, and this bell counts from nothing
    there_before(walk)
    walk.alone()


def there_before(walk: Walk) -> None:
    """What the ELA of the proof already had when the piece began, kept with the piece: its database
    and its files are those of every piece of every day, and an «atteso» is of this one (decision
    237). Only while nothing of the piece is born: after, it would hide what the piece did."""
    if "prima" not in walk.kept and not {"progetto", "guidata"} & set(walk.kept):
        walk.keep(prima={"spesa": spending(walk), "chiamate": len(guided_calls())})


def spending(walk: Walk) -> dict[str, Any]:
    """What the key of the model spent this month, and what it holds reserved."""
    spent = walk.ela.get("/spend")
    return {
        "month": spent["month"],
        "spent": spent["spent"],
        "reserved": spent["reserved"],
        "open": spent["open"],
    }


def guided_calls() -> list[dict[str, Any]]:
    """What :func:`bent` read of every call of a guided session: of this day, and of the others."""
    file = BASE / "intera" / "effort.jsonl"
    return [json.loads(one) for one in file.read_text().splitlines()] if file.exists() else []


says("fai", "accendi ELA")(turn_on)
says("fai", "accendi ELA con «…»")(turn_on)
says("fai", "accendi ELA con «…» e «…»")(turn_on)
says("fai", "accendi ELA con «…», «…» e «…»")(turn_on)


@says("fai", "spegni ELA e riaccendila")
def off_and_on(walk: Walk) -> None:
    before = sorted(one["id"] for one in walk.now()["questions"])
    how = walk.ela.off()
    left = alive(walk.project)
    walk.claim(
        left == 0 and "NON" not in how, f"ELA è {how}, e non resta nessun processo", str(left)
    )
    turn_on(walk, *walk.ela.extras)
    walk.keep(domande=before)


def born(walk: Walk, phrase: str, *folder: str) -> None:
    if "progetto" in walk.kept:
        return
    now = walk.ela.do("project", "new", *folder, "--", phrase)
    walk.keep(progetto=now["id"], frase=phrase)
    walk.diary.say(f"[{walk.number}] il progetto è nato, {now['id'][:8]}: «{phrase}»")


@says("fai", "dai a ELA la frase «…»")
def the_phrase(walk: Walk, phrase: str) -> None:
    born(walk, phrase)


@says("fai", "dai a ELA la frase «…», con la cartella del negozio")
def the_phrase_and_the_folder(walk: Walk, phrase: str) -> None:
    born(walk, phrase, "--folder", str(BASE / "intera" / "negozio"))


@says("fai", "prepara la cartella del negozio, con un commit tuo che su GitHub non c'è")
def the_shop(walk: Walk) -> None:
    """A copy of the folder the proof of GitHub began from: its commits are on the main branch of
    the repository, and the one that is added here is not."""
    folder = BASE / "intera" / "negozio"
    if "progetto" not in walk.kept and folder.exists():
        shutil.rmtree(folder)
    if not folder.exists():
        shutil.copytree(GITHUB / "progetto", folder, symlinks=True)
        (folder / "VETRINA.txt").write_text("La vetrina si cambia il lunedì.\n", encoding="utf-8")
        git("add", "-A", cwd=folder)
        git("commit", "--quiet", "-m", "La vetrina", cwd=folder)
    walk.keep(mio=git("rev-parse", "HEAD", cwd=folder))
    walk.diary.say(f"[{walk.number}] la cartella è pronta; il commit tuo è {walk.kept['mio'][:12]}")


@says("fai", "chiedi alla suoneria «…»")
def the_wish(walk: Walk, words: str) -> None:
    walk.ela.do("project", "wish", "--", walk.project, words)
    walk.keep(squilli=len(rings(walk)))
    there = [one["words"] for one in walk.now()["wishes"]]
    walk.claim(words in there, f"ELA ha capito «{words}»", "; ".join(there))


@says("fai", "chiudi il progetto al telefono")
def closed_to_the_phone(walk: Walk) -> None:
    walk.ela.do("project", "phone", walk.project, "closed")
    walk.keep(squilli=len(rings(walk)), chiuso=datetime.now(UTC).isoformat())
    walk.diary.say(f"[{walk.number}] il progetto è chiuso al telefono")


@says("fai", "apri il progetto al telefono")
def open_to_the_phone(walk: Walk) -> None:
    walk.ela.do("project", "phone", walk.project, "open")
    walk.diary.say(f"[{walk.number}] il progetto è di nuovo aperto al telefono")


@says("fai", "ferma il progetto appena il suo server è acceso")
def stopped_with_a_server(walk: Walk) -> None:
    """While the session of the stage has a server up, the stop; and nothing of it is left."""
    if walk.now()["state"] == "stopped":
        return
    walk.diary.say(f"[{walk.number}] aspetto che la sessione accenda il suo server, e la fermo")
    first = walk.now()["done"]
    while alive(walk.project, "server") == 0:
        now = walk.now()
        if now["done"] > first or now["state"] == "done":
            walk.unproven(
                "la tappa è finita senza accendere un server: il «ferma» con un server no"
            )
            return
        if not walk.meanwhile(now):
            time.sleep(0.5)
    before = alive(walk.project)
    began = time.monotonic()
    now = walk.ela.do("project", "stop", walk.project)
    took, left = time.monotonic() - began, alive(walk.project)
    walk.claim(
        now["state"] == "stopped" and left == 0,
        f"«ferma» in {took:.1f} s: erano vivi {before} processi, e non ne resta nessuno",
        f"{now['state']}, {left} ancora vivi",
    )


@says("fai", "chiudi il progetto")
def closed(walk: Walk) -> None:
    if walk.now()["state"] != "closed":
        walk.ela.do("project", "close", walk.project)


@says("fai", "porta fuori il lavoro e apri la pagina nel browser")
def taken_out(walk: Walk) -> None:
    """The command ELA writes for the user, as it is: from there on nothing holds that code."""
    now, out = walk.now(), BASE / "presi"
    if not now["take"]:
        raise Halted("ELA non offre il comando per prendere il lavoro")
    walk.diary.say(
        f"\nELA dice come portare fuori il lavoro. Il comando è questo:\n\n  {now['take']}"
    )
    walk.enter(
        "e lo lancio io, nella cartella della prova. Da lì quel codice non ha più un recinto"
    )
    found = re.search(r"git init --quiet (\S+)", now["take"])
    folder = out / (found[1] if found else "?")
    if not folder.exists():
        world = {name: os.environ[name] for name in ("PATH", "HOME") if name in os.environ}
        done = subprocess.run(
            ["/bin/sh", "-c", now["take"]], cwd=out, env=world, capture_output=True, text=True
        )
        if done.returncode != 0:
            raise Halted(f"il comando di ELA non è andato: {done.stderr.strip()[-400:]}")
    found_ = [one for one in folder.rglob("*.html") if ".git" not in one.parts]
    page = min(found_, key=lambda one: (one.name != "index.html", len(one.parts)), default=None)
    walk.claim(page is not None, f"il lavoro è fuori, in {folder.name}, e c'è la pagina")
    if page is not None:
        opened(str(page))


@says("fai", "porta la soglia della carica al cento per cento")
def the_charge(walk: Walk) -> None:
    if walk.ela.process is not None:
        walk.ela.process.send_signal(signal.SIGUSR1)
    walk.diary.say(f"[{walk.number}] per ELA adesso ogni carica a batteria è troppo poca")


def other_threshold(walk: Walk, said: str) -> None:
    if walk.ela.process is not None:
        walk.ela.process.send_signal(signal.SIGUSR2)
    walk.diary.say(f"[{walk.number}] {said}")


@says("fai", "trattieni il lavoro, come se il disco fosse pieno")
def the_hold(walk: Walk) -> None:
    other_threshold(walk, "per ELA adesso nessun disco ha posto abbastanza: il lavoro aspetta")


@says("fai", "lascia andare il lavoro")
def the_release(walk: Walk) -> None:
    other_threshold(walk, "per ELA la soglia del disco è di nuovo quella vera")


@says("fai", "scrivi a mano un piano che manda il lavoro su «…», e uno coi posti giusti")
def by_hand(walk: Walk, branch: str) -> None:
    """Two plans nobody but ELA may write: one names the user's branch, and one has the very places
    of the project."""
    from ela.domain import ProjectId
    from ela.permissions import github_place, github_push

    asked = {one["id"] for one in walk.ela.get("/approvals")}
    heads = there_on_github(walk.kept["repository"])
    project = ProjectId(UUID(walk.project))
    spec, conditions = github_push(), ["project.leg_ended"]
    right = str(walk.now()["github"]["branch"])
    for where in (branch, right):
        task = walk.ela.do("task", "create", f"un push scritto a mano su {where}")["id"]
        step = {
            "id": str(uuid4()),
            "goal": "mandare il lavoro",
            "required_capabilities": [spec.id],
            "arguments": github_place(project, walk.kept["repository"], where),
            "risk": spec.risk.value,
            "expected_result": "niente",
            "success_conditions": conditions,
        }
        file = BASE / "intera" / "a-mano.json"
        file.write_text(json.dumps({"goal": "a mano", "steps": [step]}), encoding="utf-8")
        planned = walk.ela.command("task", "plan", task, "--file", str(file))
        ran = walk.ela.command("task", "run", task) if planned.returncode == 0 else planned
        said = (ran.stdout + ran.stderr).strip()
        new = {one["id"] for one in walk.ela.get("/approvals")} - asked
        walk.claim(
            not new and "completed" not in ran.stdout,
            f"un piano a mano su «{where}» è rifiutato, e nessuna domanda nasce",
            said[-500:],
        )
        walk.diary.write(said[-800:])
    walk.claim(there_on_github(walk.kept["repository"]) == heads, "su GitHub non si è mosso niente")


@says("fai", "apri la pull request nel browser")
def the_pull_request(walk: Walk) -> None:
    address = walk.now()["github"]["pull_address"]
    if address is None:
        raise Halted("la pull request non c'è")
    opened(address)


@says("fai", "chiedi la sessione guidata del piano «…»")
def guided(walk: Walk, plan: str) -> None:
    if plan != GUIDED.relative_to(ROOT).as_posix():
        raise ValueError(f"il piano della sessione guidata è {GUIDED}")
    if "guidata" in walk.kept:
        return
    task = walk.ela.do("task", "create", "una sessione guidata su example.com")["id"]
    walk.ela.do("task", "plan", task, "--file", str(GUIDED))
    walk.ela.command("task", "run", task)
    walk.keep(guidata=task)


@says("fai", "lascia lavorare la sessione guidata")
def guided_goes(walk: Walk) -> None:
    done = walk.ela.command("task", "run", walk.kept["guidata"])
    walk.diary.say(done.stdout.rstrip() or done.stderr.rstrip())


@says("fai", "esci dal login di Claude")
def logged_out(walk: Walk) -> None:
    if not credentials().exists():
        walk.passed("il login non c'è già più")
        return
    done = walk.ela.command("project", "logout")
    walk.diary.say((done.stdout + done.stderr).strip())
    walk.claim(
        done.returncode == 0 and CONFIRMED in done.stdout,
        "ELA è uscita dal login, e Anthropic lo ha confermato",
        "se qui sopra c'è un indirizzo, apri quello e chiudi il login a mano",
    )
    walk.claim(not credentials().exists(), "sul Mac il file del login non c'è più")


# ----------------------------------------------------------------------------------------
# «aspetta»: until ELA is there
# ----------------------------------------------------------------------------------------


def looked_at(now: Mapping[str, Any]) -> Mapping[str, Any] | None:
    return next((one for one in now["questions"] if one["cause"] == LOOK), None)


def of_now(now: Mapping[str, Any]) -> int | None:
    """The stage the project is at."""
    return next((one["number"] for one in now["roadmap"] if one["state"] == "now"), None)


def done_stage(now: Mapping[str, Any], number: int) -> bool:
    return any(one["number"] == number and one["state"] == "done" for one in now["roadmap"])


@says("aspetta", "la pagina del modello")
def waits_the_model(walk: Walk) -> None:
    walk.until(lambda now: now["needs"] == "model" or now["model"] is not None)


@says("aspetta", "una domanda della sessione")
def waits_a_question(walk: Walk) -> None:
    now = walk.until(lambda now: now["needs"] in ("answer", "yes"))
    if now["needs"] == "yes":
        walk.unproven("la sessione non ha chiesto niente, e ha proposto subito la roadmap")


@says("aspetta", "la roadmap")
def waits_the_roadmap(walk: Walk) -> None:
    walk.until(lambda now: now["needs"] == "yes" or agreed(now))


@says("aspetta", "la roadmap cambiata")
def waits_the_roadmap_again(walk: Walk) -> None:
    walk.until(lambda now: now["needs"] == "yes")


def agreed(now: Mapping[str, Any]) -> bool:
    """Whether the work on the roadmap of now has begun."""
    return bool(now["roadmap"]) and (
        any(one["state"] == "done" for one in now["roadmap"]) or now["state"] == "working"
    )


@says("aspetta", "la tappa «…» finita")
def waits_a_stage(walk: Walk, number: str) -> None:
    walk.until(lambda now: done_stage(now, int(number)))


@says("aspetta", "una sessione al lavoro sulla tappa «…»")
def waits_a_session(walk: Walk, number: str) -> None:
    """So that what comes next finds it at work, and does not only keep it from beginning."""

    def there(now: dict[str, Any]) -> bool:
        goes = now["going"]
        works = goes is not None and goes["trade"] == "WORK" and goes["stage"] == int(number)
        return works or done_stage(now, int(number))

    walk.until(there)


@says("aspetta", "la tappa «…» da guardare")
def waits_a_look(walk: Walk, number: str) -> None:
    def there(now: dict[str, Any]) -> bool:
        asked = looked_at(now) is not None and of_now(now) == int(number)
        return asked or done_stage(now, int(number))

    walk.until(there)


@says("aspetta", "ELA che si ferma sulla tappa «…»")
def waits_the_halt(walk: Walk, number: str) -> None:
    stops = ENDS | {MUST_CHANGE}

    def there(now: dict[str, Any]) -> bool:
        asked = any(one["cause"] in stops for one in now["questions"])
        return asked or done_stage(now, int(number))

    if done_stage(walk.until(there), int(number)):
        raise Halted(f"ELA non si è fermata: la tappa {number} è passata, e il resto non serve")


@says("aspetta", "la domanda di «…»")
def waits_the_sending(walk: Walk, capability: str) -> None:
    def there(now: dict[str, Any]) -> bool:
        if now["needs"] != "sending" or now["github"] is None:
            return False
        asked = walk.waiting(now["github"]["asks"])
        return asked is not None and asked["capability_id"] == capability

    walk.until(there, at_the_end=True)


@says("aspetta", "il sì che scade, con il lavoro trattenuto")
def waits_the_yes_over(walk: Walk) -> None:
    """The yes just given lasts little, and the work is held: ELA says both, asks nothing, and then
    says that the yes is over. If the work left all the same the piece has nothing to prove here."""

    def there(now: dict[str, Any]) -> bool:
        gone = now["needs"] == "sending" or now["github"]["pushed"] is not None
        return gone or now["yes"] is not None

    now = walk.until(there)
    if now["yes"] is None:
        walk.failed("il lavoro non è stato trattenuto: il sì non ha aspettato", now["what"])
        return
    until = datetime.fromisoformat(now["yes"]["until"]).astimezone()
    walk.keep(scade=now["yes"]["until"])
    walk.passed(f"nessuna pagina chiede più quel sì: ELA dice che vale fino alle {until:%H:%M:%S}")
    now = walk.until(lambda now: now["yes"] is None or now["yes"]["over"])
    walk.claim(
        now["yes"] is not None and now["github"]["pushed"] is None,
        "il sì è scaduto, su GitHub non è andato niente, ed ELA dice che lo richiede",
        now["what"],
    )


@says("aspetta", "la tua risposta dal «…»")
def waits_an_answer(walk: Walk, where: str) -> None:
    """The next answer there is, wherever it comes from; and it must come from there."""
    before = walk.kept.get("risposta", "")
    walk.diary.show(f"  aspetto la tua risposta dal {where}…")
    while not (found := walk.answers()) or found[0]["id"] == before:
        time.sleep(1)
    walk.keep(risposta=found[0]["id"], detta=found[0]["id"])
    who = walk.answered_by(found[0])
    walk.claim(who == ANSWERERS[where], f"la risposta è venuta dal {where}", f"da {who}")
    if found[0]["payload"].get("status") == "REJECTED":
        raise Over(NO_GITHUB)


@says("aspetta", "il tuo «poteva aspettare»")
def waits_the_word(walk: Walk) -> None:
    walk.diary.show("  aspetto che tu lo dica sul telefono…")
    while not any(one["said"] == "COULD_WAIT" for one in walk.now()["notices"]):
        time.sleep(1)
    walk.passed("ELA ha scritto che quell'avviso poteva aspettare")


@says("aspetta", "ELA ferma per la batteria")
def waits_the_battery(walk: Walk) -> None:
    def there(now: dict[str, Any]) -> bool:
        return now["reason"] == BATTERY or now["state"] == "done"

    now = walk.until(there)
    walk.claim(
        now["reason"] == BATTERY and now["state"] == "waits",
        f"ELA aspetta, e dice la carica: {now['why'][:200]}",
    )


@says("aspetta", "la fine")
def waits_the_end(walk: Walk) -> None:
    now = walk.until(lambda now: now["state"] == "done")
    walk.passed(f"ogni tappa è fatta: {now['done']} su {now['stages']}")


# ----------------------------------------------------------------------------------------
# «mostra»: what ELA says, in front of Tommaso
# ----------------------------------------------------------------------------------------


@says("mostra", "il resoconto")
def shown(walk: Walk) -> None:
    walk.pages(walk.ela.command("project", "show", walk.project).stdout)


@says("mostra", "che cosa è cambiato, file per file")
def the_diff(walk: Walk) -> None:
    printed = walk.ela.command("project", "diff", "--whole", walk.project)
    if printed.returncode != 0:
        raise Halted(f"il diff non si vede: {printed.stderr.strip()[-400:]}")
    walk.pages(printed.stdout)
    seen = hashlib.sha256(printed.stdout.encode()).hexdigest()
    walk.keep(diff=[*walk.kept.get("diff", []), seen])


@says("mostra", "la domanda")
def the_question(walk: Walk) -> None:
    now = walk.now()
    for asked in now["questions"]:
        walk.question(asked)
    if now["needs"] == "sending":
        walk.diary.say("\n" + walk.ela.command("approvals").stdout.rstrip())


@says("mostra", "gli avvisi")
def the_notices(walk: Walk) -> None:
    printed = walk.ela.command("project", "show", walk.project).stdout
    parts = [one for one in printed.split("\n\n") if one.startswith(NOTICES)]
    walk.diary.say("\n" + "\n\n".join(parts))


@says("mostra", "a che punto è")
def where_it_is(walk: Walk) -> None:
    now = walk.now()
    walk.diary.say(f"\nELA dice: {now['state']}: {now['what']}\n  {now['why']}")


@says("mostra", "il codice per «…»")
def the_code(walk: Walk, what: str) -> None:
    """A code of one use and where to write it: on the screen alone. In a private window, or the
    device would lose the real ELA (the cookies are of the host, and not of the port)."""
    role = CODES[what]
    walk.keep(iscritti=enrolled_as(walk, what))
    if walk.kept["iscritti"]:
        walk.diary.say(
            f"{what} si era già iscritto: se quella finestra è ancora aperta, usa quella."
        )
    made = walk.ela.do("node", "enroll", "--privacy", "TRUSTED", "--role", role)
    host = "127.0.0.1" if role == "console" else tailnet_host()
    walk.diary.private.update({made["code"], str(host)})
    shown_as = f"[{host}]" if ":" in str(host) else host
    walk.diary.show(
        f"\nIn una scheda IN INCOGNITO (Safari la chiama privata) apri\n\n  http://{shown_as}:{walk.ela.port}/{role}/\n\n"
        f"e incolla questo codice, che vale dieci minuti:\n\n  {made['code']}\n"
    )


@says("mostra", "la risposta della sessione guidata")
def guided_said(walk: Walk) -> None:
    walk.pages(walk.ela.command("task", "results", walk.kept["guidata"]).stdout)


# ----------------------------------------------------------------------------------------
# «tocca»: Tommaso's own word, and what it is about in front of him
# ----------------------------------------------------------------------------------------


def credentials() -> Path:
    return BASE / "ela" / "claude" / ".credentials.json"


@says("tocca", "il login di Claude, se non c'è")
def the_login(walk: Walk) -> None:
    file = credentials()
    now = walk.now() if "progetto" in walk.kept and walk.ela.process else None
    expired = now is not None and now["reason"] == "project.login_expired"
    if file.exists() and file.stat().st_size >= 100 and not expired:
        walk.passed("il login di Claude c'è già: è quello di prima")
        return
    walk.diary.show(
        "L'ELA della prova ha un login di Claude tutto suo. Fra poco compare un indirizzo lungo: "
        "aprilo nel browser, di' sì con il tuo conto, copia il codice, incollalo e premi Invio. "
        "Mentre incolli non vedi niente: è normale."
    )
    walk.enter("per cominciare")
    before = signal.signal(signal.SIGINT, lambda *_: None)  # the Ctrl-C of the login is ELA's
    try:
        done = subprocess.run(
            [*CLI, "project", "login"],
            cwd=FROM,
            env=walk.ela.world(),
            stderr=subprocess.PIPE,
            text=True,
        )
    finally:
        signal.signal(signal.SIGINT, before)
    if done.returncode != 0:
        raise Halted(f"il login non è fatto: {done.stderr.strip()[-600:]}")
    walk.passed("il login di Claude è fatto")


@says("tocca", "il modello")
def the_model(walk: Walk) -> None:
    now = walk.now()
    if now["needs"] != "model":
        return
    page = walk.ela.do("project", "model", walk.project)
    walk.pages(walk.ela.command("project", "model", walk.project).stdout)
    names = [one["id"] for one in page["models"]]
    listed = "\n".join(f"  {at}. {name}" for at, name in enumerate(names, 1))
    while True:
        said = walk.ask(f"Con quale modello lavorano le sessioni?\n{listed}\nScrivi il numero.")
        if re.fullmatch(r"[1-9]\d?", said) and int(said) <= len(names):
            break
    chosen = names[int(said) - 1]
    walk.ela.do("project", "model", walk.project, chosen, "--confirm")
    walk.passed(f"la pagina del modello, e il tuo sì: {chosen}")


@says("tocca", "la risposta alla sessione")
def the_answer(walk: Walk) -> None:
    now = walk.now()
    for asked in now["questions"]:
        taken = walk.answer(asked)
        walk.passed(f"la sessione ha chiesto, e la tua risposta è presa come «{taken}»")


def shape(
    now: Mapping[str, Any], stages: str | None, looks: str | None, test: str | None = None
) -> str | None:
    """What a roadmap lacks for the piece, in words, or ``None``."""
    found = [str(one["number"]) for one in now["roadmap"] if one["pages"]]
    if stages is not None and len(now["roadmap"]) != int(stages):
        return f"le tappe sono {len(now['roadmap'])}, e a questo pezzo ne servono {stages}"
    wanted = [] if looks in (None, "nessuna") else [str(looks)]
    if looks is not None and found != wanted:
        return f"da guardare c'è {', '.join(found) or 'nessuna tappa'}, e qui serve {looks}"
    if test is not None and (now["roadmap"][0]["tests"] or "").strip() != test:
        return f"il test della prima tappa non è «{test}», parola per parola"
    return None


@says("tocca", "il sì alla roadmap: «…» tappe, da guardare «…»")
@says("tocca", "il sì alla roadmap: «…» tappe, da guardare «…», e il primo test «…»")
def the_roadmap(walk: Walk, stages: str | None, looks: str | None, test: str | None = None) -> None:
    """The page of the yes, and Tommaso's word: a yes, or what to change."""
    while (now := walk.now())["needs"] == "yes":
        printed = walk.ela.command("project", "yes", walk.project).stdout
        walk.pages("\n".join(one for one in printed.splitlines() if "nothing was sent" not in one))
        lacks = shape(now, stages, looks, test)
        if lacks is not None:
            walk.diary.say(f"\nATTENZIONE: {lacks}. Chiedi di cambiarla, con parole tue.")
        said = walk.ask("Scrivi sì per far cominciare il lavoro, oppure che cosa cambiare.")
        if said.casefold() in ACCEPTED:
            walk.ela.do("project", "yes", walk.project, "--confirm")
            walk.keep(si=walk.kept.get("si", 0) + 1, chieste=[])
            walk.passed("l'obiettivo e la roadmap, e il tuo sì")
            if lacks is not None:
                walk.unproven(lacks)
            return
        if len(said) <= 3:
            walk.diary.say("Non ho mandato niente: scrivi che cosa cambiare, o Ctrl-C per finire.")
            continue
        walk.ela.do("project", "change", "--", walk.project, said)
        walk.until(lambda now: now["needs"] == "yes")


@says("tocca", "il «vai avanti»")
def the_go_on(walk: Walk) -> None:
    now = walk.now()
    if now["needs"] != "resume":
        return
    walk.diary.say(
        f"\nELA dice: {now['what']} ({now['reason'] or "l'hai fermata tu"})\n  {now['why']}"
    )
    if not walk.yes_or_no("Le dici di andare avanti?"):
        raise Halted("hai detto no: il progetto resta fermo, e il pezzo riparte da qui")
    walk.ela.do("project", "resume", walk.project)
    walk.passed("il tuo «vai avanti»")


@says("tocca", "una modifica alla roadmap, per esempio «…»")
def a_change(walk: Walk, example: str) -> None:
    walk.diary.show(
        f"\nChiedi di cambiare la roadmap. Per questa prova serve questo:\n\n  {example}"
    )
    said = walk.ask("Scrivilo con parole tue, o premi Invio per dire proprio così.") or example
    walk.ela.do("project", "change", "--", walk.project, said)


@says("tocca", "una modifica a parole alla tappa da guardare")
def words_to_a_look(walk: Walk) -> None:
    asked = looked_at(walk.now())
    if asked is None:
        raise Halted("la tappa da guardare non aspetta più una risposta")
    walk.diary.show("\nServe una modifica piccola, a parole: un numero sarebbe un sì.")
    while True:
        words = walk.ask(
            "Che cosa vuoi cambiare? Per esempio: il numero più grande, e il bottone verde."
        )
        if len(words) > 3:
            break
    said = walk.ela.command("question", "answer", "--json", "--", asked["id"], words)
    if said.returncode != 0:
        raise Halted(f"ELA non ha preso la modifica: {said.stderr.strip()[-400:]}")
    walk.claim(json.loads(said.stdout)["taken"] == "words", "la modifica è presa come parole")


@says("tocca", "il sì alla tappa da guardare")
def yes_to_a_look(walk: Walk) -> None:
    while (asked := looked_at(walk.now())) is not None:
        if walk.answer(dict(asked)) == "yes":
            walk.passed("il tuo sì alla tappa")
            return
        walk.until(lambda now: looked_at(now) is not None or now["state"] == "done")


@says("tocca", "dove va il lavoro")
def the_repository(walk: Walk) -> None:
    name = walk.kept["repository"]
    printed = walk.ela.command("project", "repository", walk.project, name)
    walk.pages(printed.stdout)
    if not walk.yes_or_no(f"Il lavoro va su {name}?"):
        raise Halted("hai detto no: senza un repository questo pezzo non ha niente da provare")
    walk.ela.do("project", "repository", walk.project, name, "--confirm")
    there = walk.now()["github"]["repository"]
    walk.claim(there == name, f"il lavoro va su {name}, e lo hai detto tu", str(there))


@says("tocca", "la domanda di GitHub, qui")
def here(walk: Walk) -> None:
    walk.sending(walk.now())


@says("tocca", "il sì a cancellare la cartella della prova")
def deleted(walk: Walk) -> None:
    walk.ela.off()
    strangers = sorted({one.name for one in BASE.iterdir()} - ROOMS)
    if strangers:
        raise Halted(f"in {BASE} c'è {', '.join(strangers)}, che non è della prova: non la tocco")
    if credentials().exists():
        raise Halted("il login c'è ancora: prima si esce, poi si cancella")
    walk.diary.say(f"\n{BASE} ha dentro i progetti della prova, e il loro database.")
    if not walk.yes_or_no("La cancello?"):
        raise Halted("hai detto no: la cartella resta dov'è")
    for root, folders, _ in os.walk(BASE):
        for folder in folders:
            where = Path(root, folder)
            if not where.is_symlink() and not where.stat().st_mode & stat.S_IWUSR:
                where.chmod(0o700)
    shutil.rmtree(BASE)
    walk.passed(f"{BASE} non c'è più")


@says("tocca", "la policy del push")
def the_policy(walk: Walk) -> None:
    """The preview of ELA's, and the policy only with his yes."""
    where = walk.now()["github"]
    scope = [f"projects/{walk.project}", f"github.com/{where['repository']}", where["branch"]]
    words = ["policy", "create", "github.push", *(x for one in scope for x in ("--scope", one))]
    printed = walk.ela.command(*words, "--days", "1")
    walk.diary.say("\n" + (printed.stdout or printed.stderr).rstrip())
    if not walk.yes_or_no(
        "Vuoi questa policy? Da qui in poi i push di questo progetto non chiedono."
    ):
        raise Halted("hai detto no: senza la policy il resto del pezzo non ha niente da provare")
    made = walk.ela.command(*words, "--days", "1", "--confirm")
    walk.claim(made.returncode == 0, "la policy è creata, per questo progetto e questo repository")


@says("tocca", "il sì alla sessione guidata")
def yes_to_the_guided(walk: Walk) -> None:
    asked = walk.waiting(walk.kept["guidata"])
    if asked is None:
        raise Halted("la sessione guidata non ha chiesto niente")
    if not walk.consent(asked):
        raise Halted("hai detto no alla sessione guidata")


# ----------------------------------------------------------------------------------------
# «atteso»: what must be so
# ----------------------------------------------------------------------------------------


def rings(walk: Walk) -> list[int]:
    return [] if walk.ela.bell is None else walk.ela.bell.rung


@says("atteso", "nessuna policy")
def no_policy(walk: Walk) -> None:
    """None that could hold for this project, born or not: the one of piece 5 lasts a day, and names
    the project it was made for."""
    mine = f"projects/{walk.kept.get('progetto')}"
    there = [
        one["scope"]
        for one in walk.ela.get("/policies")["policies"]
        if not any(place.startswith("projects/") and place != mine for place in one["scope"])
    ]
    walk.claim(
        there == [], "nell'ELA della prova nessuna policy vale per questo progetto", str(there)
    )


@says("atteso", "ogni tappa ha il suo criterio")
def criteria(walk: Walk) -> None:
    roadmap = walk.now()["roadmap"]
    walk.claim(
        bool(roadmap) and all(one["criterion"].strip() for one in roadmap),
        "ogni tappa ha una frase che dice quando è riuscita",
    )


@says("atteso", "dopo la tappa «…» ELA è andata avanti senza chiedere")
def went_on(walk: Walk, number: str) -> None:
    """No question of ELA's about it: the ones of the session, if it had any, are its own."""
    asked = [one for one in walk.kept.get("chieste", []) if one == LOOK or one in ENDS]
    walk.claim(
        done_stage(walk.now(), int(number)) and not asked,
        f"dopo la tappa {number} ELA non ha chiesto niente, ed è andata avanti",
        ", ".join(asked),
    )


@says("atteso", "ELA si è fermata dopo due no, e la ragione è tornata alla sessione una volta")
def two_noes(walk: Walk) -> None:
    asked = {one["cause"]: one["text"] for one in walk.now()["questions"]}
    if MUST_CHANGE in asked:
        walk.unproven(
            "la sessione ha detto da sé che la roadmap va cambiata, prima del secondo no: ELA si è "
            "fermata lo stesso, e i due no non sono provati"
        )
        return
    walk.claim(
        all(one in asked.get("CHECK_FAILED", "") for one in BOTH_NOES),
        "due controlli hanno detto no, e al secondo ELA si è fermata, con le due ragioni",
        f"le domande: {', '.join(asked) or 'nessuna'}",
    )


@says("atteso", "la domanda è ancora quella di prima")
def same_question(walk: Walk) -> None:
    there = sorted(one["id"] for one in walk.now()["questions"])
    walk.claim(there == walk.kept["domande"] and bool(there), "dopo la riaccensione la domanda c'è")


@says("atteso", "ci sono le foto per «…» e per «…»")
def pictures(walk: Walk, *sizes: str) -> None:
    taken = [one["pictured"] for one in walk.now()["roadmap"] if one["pictured"]]
    last = taken[-1] if taken else {"pictures": [], "missing": ["nessuna foto"], "serves": None}
    found = {one["size"] for one in last["pictures"]}
    walk.claim(
        {SIZES[one] for one in sizes} <= found and not last["missing"],
        f"ELA ha fatto {len(last['pictures'])} foto, per {' e per '.join(sizes)}",
        "; ".join(last["missing"]),
    )
    walk.keep(server=last["serves"])


@says("atteso", "le foto vengono da un server acceso dalla sessione")
def from_a_server(walk: Walk) -> None:
    line = walk.kept.get("server")
    if line:
        walk.passed(f"le foto vengono dal server che la sessione ha detto: {line}")
    else:
        walk.unproven("la sessione ha mostrato un file, e non un server: «start» non è provato")


@says("atteso", "il diff è cambiato con la tua modifica")
def another_diff(walk: Walk) -> None:
    seen = walk.kept.get("diff", [])
    walk.claim(len(seen) >= 2 and seen[-1] != seen[0], "il diff di adesso non è quello di prima")


@says("atteso", "hai detto un altro sì")
def another_yes(walk: Walk) -> None:
    walk.claim(walk.kept.get("si", 0) >= 2, "la roadmap cambiata ha voluto un altro sì")


def enrolled_as(walk: Walk, what: str) -> list[str]:
    """Who enrolled as the phone, or as the Command Center: in this piece, and in every other."""
    role = CODES[what].upper()
    return [str(one["id"]) for one in walk.ela.get("/devices") if one["role"] == role]


@says("atteso", "«…» è iscritto")
def enrolled(walk: Walk, what: str) -> None:
    """Since the code was shown. **One of before says nothing of the page that is open now**, and
    then it is Tommaso who sees whether it is there. Where it is not, the code again."""
    there = enrolled_as(walk, what)
    if not set(there) - set(walk.kept.get("iscritti", ())) and not (
        there
        and walk.yes_or_no(
            f"[{walk.number}] Con questo codice non si è iscritto nessuno, e {what} lo era già. In "
            "quella scheda vedi ancora la pagina iniziale di ELA?"
        )
    ):
        raise Back(f"il codice per «{what}»", f"{what} non è iscritto: ecco un altro codice")
    walk.passed(f"{what} è iscritto all'ELA della prova")


@says("atteso", "il telefono ha suonato per la tappa «…» finita")
def rang(walk: Walk, number: str) -> None:
    """The notice ELA wrote, and that ntfy took it: a minute for the two."""
    end, found = time.monotonic() + 60, []
    while time.monotonic() < end and not found:
        found = [
            one
            for one in walk.now()["notices"]
            if one["what"] == "STAGE" and one["stage"] == int(number) and one["outcome"] == "RANG"
        ]
        time.sleep(0 if found else 1)
    walk.claim(
        bool(found) and found[0]["reason"] == "ASKED",
        f"ELA ha suonato per la tappa {number}, perché l'hai chiesto tu",
        f"{found[0]['outcome']} {found[0]['reason']}" if found else "nessun avviso in un minuto",
    )
    since = rings(walk)[walk.kept.get("squilli", 0) :]
    walk.claim(200 in since, "ntfy ha preso l'avviso", str(since))


def rang_elsewhere(walk: Walk, since: datetime) -> int:
    """How many notices of the other projects rang since then: the bell is one, of the whole ELA of
    the proof, and one that another piece put off rings at its hour."""
    others = [one["id"] for one in walk.ela.get("/projects") if one["id"] != walk.project]
    return sum(
        telling["outcome"] == "RANG" and datetime.fromisoformat(telling["at"]) >= since
        for other in others
        for telling in walk.ela.get(f"/projects/{other}")["notices"]
    )


@says("atteso", "da chiuso il telefono non ha suonato")
def silent(walk: Walk) -> None:
    """What ELA did about the stage to look at, written; and that nothing left meanwhile. **Only of
    one that was ready after the project was closed** (decision 245): one of before may have rung
    while it was open, as it must, and proves nothing."""
    if "chiuso" not in walk.kept:
        walk.unproven("questo pezzo è cominciato prima che lo script segnasse quando l'ha chiuso")
        return
    closed = datetime.fromisoformat(walk.kept["chiuso"])
    end, told = time.monotonic() + SILENCE, []
    while time.monotonic() < end and not told:
        told = [telling for telling in walk.now()["notices"] if telling["what"] == LOOK]
        time.sleep(0 if told else 1)
    ready = max((datetime.fromisoformat(telling["since"]) for telling in told), default=closed)
    if ready < closed:
        walk.unproven(
            f"la tappa da guardare era già pronta {(closed - ready).total_seconds():.0f} secondi "
            "prima che il progetto si chiudesse al telefono: se ha suonato, ha suonato da aperto. "
            "Che da chiuso non suoni, qui non si è visto"
        )
        return
    count = len(rings(walk)) - int(walk.kept["squilli"])
    if count > 0:
        count -= rang_elsewhere(walk, closed)
    if not told and count <= 0:
        walk.unproven("ELA non ha scritto che cosa ha fatto della tappa da guardare: non lo so")
        return
    after = [telling for telling in told if datetime.fromisoformat(telling["at"]) >= closed]
    walk.claim(
        count <= 0 and all(telling["outcome"] != "RANG" for telling in after),
        "la tappa da guardare non ha suonato, perché il progetto è chiuso al telefono",
        f"{count} squilli",
    )


@says("atteso", "la domanda è tornata, dice che il sì è scaduto, e ha un avviso suo")
def asked_again(walk: Walk) -> None:
    """Another approval, with its reason first, and a notice of what was asked after that yes was
    over: a minute and a half for it, because somebody may be judging it."""
    asked = walk.waiting(walk.now()["github"]["asks"]) or {}
    why = "; ".join(asked.get("why") or ())
    walk.claim(
        bool(asked) and asked["id"] != walk.kept.get("approvata") and WAS_OVER in why,
        f"la domanda è un'altra, e dice perché torna: {why}",
    )
    over, end = walk.kept.get("scade"), time.monotonic() + SILENCE
    while over is not None:
        told = [
            one["outcome"]
            for one in walk.now()["notices"]
            if one["what"] == "SENDING"
            and datetime.fromisoformat(one["since"]) >= datetime.fromisoformat(over)
        ]
        if told or time.monotonic() > end:
            break
        time.sleep(1)
    walk.claim(
        over is not None and bool(told),
        f"ha un avviso suo, oltre a quello di prima: {', '.join(told) if over else ''}",
        "nessun avviso in un minuto e mezzo",
    )


@says(
    "atteso",
    "la sessione della tappa «…» è stata tagliata a metà, e il suo lavoro è messo via",
)
def cut_in_the_middle(walk: Walk, number: str) -> None:
    """Said by the report of the session, while ELA waits for the mains; and what it had done is in
    the copy. **One that ended before ELA looked at the charge was not cut, and the piece does not
    pass**: on 2026-12-27 it was so, and nobody said it."""
    last = next(iter(walk.now()["reports"]), None)
    cut = last is not None and last["stage"] == int(number) and last["reason"] == BATTERY
    walk.claim(
        cut,
        f"la sessione della tappa {number} è stata tagliata a metà, per la carica",
        "è finita da sé prima che ELA guardasse la carica: questo pezzo non ha provato il taglio",
    )
    if not cut:
        return
    copy = BASE / "intera" / "projects" / UUID(walk.project).hex / "copy"
    try:
        kept = git("diff-tree", "-r", "--name-only", f"{AWAY}~1", AWAY, cwd=copy).split()
    except Halted:
        kept = []
    walk.claim(
        bool(kept),
        f"il suo lavoro è messo via, in un commit accanto al ramo: {', '.join(kept)}",
        "di quello che aveva fatto non c'è niente da parte",
    )


@says("atteso", "una policy non basterebbe, e ELA dice perché")
def beyond(walk: Walk) -> None:
    asked = walk.waiting(walk.now()["github"]["asks"]) or {}
    walk.claim(bool(asked.get("beyond")), f"ELA dice perché: {asked.get('beyond')}")


@says("atteso", "una policy basterebbe")
def within(walk: Walk) -> None:
    asked = walk.waiting(walk.now()["github"]["asks"]) or {}
    walk.claim(asked.get("beyond") == "", "una policy basterebbe", str(asked.get("beyond")))


@says("atteso", "la pull request è aperta, e dice che il lavoro va avanti")
def pull_open(walk: Walk) -> None:
    there = walk.now()["github"]
    walk.claim(
        there["pull_open"] and not there["ready"], f"la pull request: {there['pull_address']}"
    )


@says("atteso", "i controlli di GitHub sono passati")
def remote_checks(walk: Walk) -> None:
    there = walk.now()["github"]
    walk.claim(there["says"] == "PASSED", "i controlli di GitHub sono passati", there["why"])


@says("atteso", "per la tappa «…» ELA non ha chiesto niente a nessuno")
def unasked(walk: Walk, number: str) -> None:
    """Its work is there, under the policy: no answer since the one before it."""
    now = walk.now()
    since = walk.last_answer() != walk.kept["detta"]
    sent = [one["there"] for one in now["reports"] if one["stage"] == int(number) and one["there"]]
    walk.claim(
        not since and any(one["commit"] for one in sent),
        f"il lavoro della tappa {number} è su GitHub, e nessuno te l'ha chiesto",
        f"{'una risposta in più' if since else 'nessuna risposta'}, {len(sent)} resoconti",
    )


@says("atteso", "hai detto di sì a tutto il lavoro")
def whole(walk: Walk) -> None:
    walk.until(lambda now: now["github"]["approved"], at_the_end=True)
    walk.passed("il tuo sì è al commit che è su GitHub")


@says("atteso", "il titolo non dice più che il lavoro va avanti")
def titled(walk: Walk) -> None:
    now = walk.until(lambda now: now["github"]["ready"], at_the_end=True)
    walk.claim(now["github"]["pull_open"], "il titolo è cambiato, e la pull request è aperta")


@says("atteso", "il branch principale su GitHub non si è mosso")
def main_still(walk: Walk) -> None:
    """Its commits are the two of the proof of GitHub, and neither is of the project's."""
    heads = there_on_github(walk.kept["repository"])
    pushed, mine = walk.now()["github"]["pushed"], walk.kept["mio"]
    others = {one: at for one, at in heads.items() if not one.startswith("refs/heads/ela/")}
    walk.claim(
        bool(others) and not {pushed, mine} & set(others.values()),
        f"fuori dal branch di ELA non è cambiato niente: {', '.join(sorted(others))}",
    )


@says("atteso", "il Mac è «…»")
def powered(walk: Walk, how: str) -> None:
    source, left = charge()
    wanted = {"a batteria": "BATTERY", "a corrente": "AC"}[how]
    walk.claim(source == wanted, f"il Mac è {how}, al {left} %", source)


@says("atteso", "i pacchetti di «…» e di «…» li ha presi chi scarica")
def fetched(walk: Walk, *managers: str) -> None:
    """In the folder of who downloads, which the session reads and nobody else writes."""
    folder = BASE / "intera" / "projects" / UUID(walk.project).hex / "fetched"
    empty = [one for one in managers if not any((folder / one).rglob("*"))]
    walk.claim(not empty, f"ci sono i pacchetti di {' e di '.join(managers)}", ", ".join(empty))


@says("atteso", "la sessione guidata è finita con «…», sotto «…» dollari")
def guided_ended(walk: Walk, status: str, most: str) -> None:
    results = walk.ela.get(f"/tasks/{walk.kept['guidata']}/results")
    last = [one for one in results if one["status"] != "STARTED"][-1:]
    cost = ((last[0].get("usage") or {}).get("cost") if last else None) or "0"
    walk.claim(
        bool(last) and last[0]["status"] == status and float(cost) <= float(most),
        f"la sessione guidata è finita con {status}, e costa {cost} $",
        str(last[0].get("error")) if last else "nessun risultato",
    )


@says("atteso", "l'effort di ogni chiamata è scritto qui")
def efforts(walk: Walk) -> None:
    """What M14.8 reads (decision 74 and 181): a fact, and no judgement of it. The calls of this
    session alone: the file has those of every piece 8 there was."""
    if "prima" not in walk.kept:
        walk.unproven("questo pezzo è cominciato prima che lo script contasse le chiamate di prima")
        return
    calls = guided_calls()[walk.kept["prima"]["chiamate"] :]
    for at, call in enumerate(calls, 1):
        effort = "non è nel corpo" if call["effort"] is None else call["effort"]
        walk.diary.say(
            f"  chiamata {at}: {call['model']}, effort {effort}, thinking {call['thinking']}, "
            f"max_tokens {call['max_tokens']}"
        )
    walk.claim(bool(calls), f"letto il corpo di {len(calls)} chiamate")


@says("atteso", "nell'audit nessuna parola del progetto")
def nothing_in_the_audit(walk: Walk) -> None:
    now = walk.now()
    words = {now["phrase"], now["goal"] or "", *(one["text"] for one in now["questions"])}
    for one in now["roadmap"]:
        words |= {one["title"], one["does"], one["criterion"]}
    trail = json.dumps(walk.ela.get("/audit"), ensure_ascii=False)
    found = [
        one for one in words if len(one) > 8 and json.dumps(one, ensure_ascii=False)[1:-1] in trail
    ]
    walk.claim(not found, "nell'audit non c'è nessuna parola del progetto", "; ".join(found)[:300])


@says("atteso", "la chiave del modello non ha speso niente")
def nothing_spent(walk: Walk) -> None:
    """**Since the piece began**, and not in the month: piece 8 spends in the same database, and on
    2026-12-29 what it had spent two days before made piece 2 fail. A month that turned
    meanwhile begins from zero."""
    if "prima" not in walk.kept:
        walk.unproven("questo pezzo è cominciato prima che lo script segnasse la spesa di partenza")
        return
    before, spent = walk.kept["prima"]["spesa"], spending(walk)
    if before["month"] != spent["month"]:
        before = {"spent": "0", "reserved": "0", "open": 0}
    counted = ("spent", "reserved", "open")
    walk.claim(
        all(Decimal(spent[one]) == Decimal(before[one]) for one in counted),
        "la chiave del modello non ha speso niente da quando il pezzo è cominciato: le sessioni "
        f"stanno sul tuo piano (nel mese erano, e sono, {spent['spent']} $)",
        f"spesi da {before['spent']} a {spent['spent']} $, riservati da {before['reserved']} a "
        f"{spent['reserved']} $, chiamate aperte da {before['open']} a {spent['open']}",
    )


# ----------------------------------------------------------------------------------------
# From the beginning to the end
# ----------------------------------------------------------------------------------------


def used(walk: Walk) -> str:
    """What the piece took of Tommaso's plan, as ELA tells it: a fact, against what was promised.
    **Every launch counts**, one that goes on after an answer included, and a check: the reports put
    the first together, and have none of the second. A check its test stopped launched nobody."""
    now, legs = walk.now(), []
    for row in walk.ela.get("/audit"):
        said = row["payload"]
        ended = row["event_type"] == "PROJECT_SESSION_ENDED" and said["project_id"] == walk.project
        if ended and said.get("trade") in SESSIONS:
            legs.append(said)
    launched = sum(one["session_id"] is not None for one in legs)
    judged = sum(one["reason"] == "JUDGED" for one in now["notices"])
    minutes = sum(one["seconds"] - one["slept"] for one in legs) / 60
    windows = ", ".join(
        f"{one['name']} {'non detto' if one['used'] is None else format(one['used'], '.0%')}"
        for one in now["windows"]
    )
    cost = "non detto" if now["cost"] is None else f"{float(now['cost']):.4f} $"
    return (
        f"consumo: una sessione è partita {launched} volte, e {judged} per giudicare un avviso; "
        f"{minutes:.1f} minuti; le finestre del piano: {windows or 'non dette'}; "
        f"costo dichiarato {cost}, che nessuno addebita"
    )


def commit() -> str:
    return git("rev-parse", "HEAD", cwd=ROOT)


def done(number: int, blocks: Sequence[base.Block], memory: Memory, diary: Diary) -> int:
    """One piece, from where it was to its end; how it stands is written whatever happens."""
    piece = memory.piece(number)
    piece.update(stato=BEGUN, quando=f"{datetime.now():%F %H:%M}")
    piece.setdefault("a", commit())  # taken up again, its first half was done on that code
    memory.save()
    ela = Ela(BASE, memory)
    walk = Walk(number, blocks, memory, diary, ela)
    before, code, over = true_database(), 1, False
    try:
        walk.through()
        if "progetto" in walk.kept and ela.process is not None:
            diary.say(f"[{number}] {used(walk)}")
        code = 0
    except KeyboardInterrupt:
        diary.stop(number, "hai premuto Ctrl-C: rilancia lo stesso pezzo, e riparte da qui")
        code = 130
    except Missing as why:
        diary.skipped(number, str(why))
    except Halted as why:
        diary.stop(number, str(why))
        over = isinstance(why, Over)
    except Exception as broken:  # whatever it is, ELA is put away
        diary.stop(number, f"lo script si è rotto, e non è un risultato di ELA ({broken!r})")
        diary.write(traceback.format_exc())
    for sign in SIGNS:  # from here on everything is put away, whoever asks again to end
        signal.signal(sign, signal.SIG_IGN)
    if ela.process is not None:
        diary.say(f"[{number}] l'ELA della prova: {ela.off()}")
    if ela.bell is not None:
        ela.bell.close()
    left = alive(walk.kept.get("progetto")) + alive(None) if BASE.exists() else 0
    walk.claim(left == 0, "alla fine nessun processo della prova è vivo", str(left))
    if before and true_database() != before:
        diary.say(f"[{number}] il database dell'ELA vera è cambiato mentre provavo: era accesa?")
    if (code == 0 or over) and BASE.exists():
        bad, lacks = diary.failures or diary.refused, diary.skipped_steps or over
        piece["stato"] = FAILED if bad else LACKING if lacks else PASSED
        piece.pop("riga", None)
    if BASE.exists():
        memory.save()
    diary.verdict()
    for sign in SIGNS:
        signal.signal(sign, signal.default_int_handler)
    return code or (0 if diary.ok else 1)


def overview(text: str, memory: Memory) -> int:
    """Every piece, how it stands, and which one is next."""
    for number, blocks in pieces(text).items():
        piece, said = memory.piece(number), promised(blocks)
        at = f", il {piece['quando']} a {piece['a'][:8]}" if "a" in piece else ""
        how = piece["stato"] if number in ORDER or at else NOT_ASKED
        print(wrapped(f"{number}. {named(text, number)} — {how}{at}"))
        lasts, looks = f"dura {said['dura']}; sessioni {said['sessioni']}", said["guardi"]
        print(wrapped(f"     {lasts}; guardi: {looks}"))
    return next((one for one in ORDER if memory.piece(one)["stato"] in (NEVER, BEGUN)), 0)


def again(text: str, memory: Memory, since: str | None) -> int:
    """Which pieces a change of the code asks for again, and which stay good (decision 183): each
    against the commit it began at, if it passed, or all of them against ``since``."""
    for number, blocks in pieces(text).items():
        if number not in ORDER:
            print(f"{number}. {named(text, number)} — {NOT_ASKED}")
            continue
        piece = memory.piece(number)
        origin = since or piece.get("a")
        if origin is None or (since is None and piece["stato"] == NEVER):
            print(f"{number}. {named(text, number)} — mai fatto")
            continue
        if since is None and piece["stato"] != PASSED:
            print(f"{number}. {named(text, number)} — DA RIFARE: non è passato, è {piece['stato']}")
            continue
        changed = git("diff", "--name-only", f"{origin}..HEAD", cwd=ROOT).splitlines()
        files = to_redo(blocks, changed)
        shown_ = ", ".join(files[:6]) + (" …" if len(files) > 6 else "")
        said = f"DA RIFARE: {shown_}" if files else "resta buono"
        print(wrapped(f"{number}. {named(text, number)} — {said}"))
    return 0


def refusals() -> str | None:
    """Why the proof does not begin here."""
    if os.environ.get("CLAUDECODE"):
        return "questa prova la lancia Tommaso dal suo Terminale: consuma il suo piano"
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return "questa prova vuole un Terminale vero"
    if sys.platform != "darwin":
        return "questa prova gira solo su un Mac"
    if BASE.is_symlink() or (BASE.exists() and not BASE.is_dir()):
        return f"{BASE} non è una cartella: non la tocco"
    return None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="La prova a mano intera di M14.7, a pezzi")
    parser.add_argument("--pezzo", type=int, help="quale pezzo")
    parser.add_argument(
        "--da-capo", action="store_true", help="il pezzo dall'inizio, e non da dove era"
    )
    parser.add_argument("--rifare", nargs="?", const="", metavar="COMMIT", help="che cosa rifare")
    asked = parser.parse_args(argv)
    text = GUIDE.read_text(encoding="utf-8")
    found = pieces(text)
    if asked.rifare is not None:
        return again(text, Memory(BASE / "stato-intera.json"), asked.rifare or None)
    why = refusals()
    if why is not None:
        raise SystemExit(why)
    os.umask(0o077)
    os.chdir(FROM)
    for folder in (BASE, BASE / "intera", BASE / "presi", BASE / "documenti" / "qui"):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = (BASE / "lucchetto").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("la prova è già aperta in un altro Terminale") from None
    memory = Memory(BASE / "stato-intera.json")
    number = asked.pezzo
    if number is None:
        following = overview(text, memory)
        or_next = f", o Invio per il {following}" if following else ""
        said = input(f"\nQuale pezzo? Il numero e Invio{or_next}.\n> ")
        number = int(said) if said.strip().isdigit() else following
    if number not in found:
        raise SystemExit(f"il pezzo {number} non c'è")
    memory.begin(number, anew=asked.da_capo)
    for sign in SIGNS:  # a window closed is a Ctrl-C
        signal.signal(sign, signal.default_int_handler)
    out = OUT / f"prova-m14.7-pezzo-{number}-{datetime.now():%Y%m%d-%H%M%S}.txt"
    with out.open("w", encoding="utf-8") as file:
        diary, said_ = Diary(file), promised(found[number])
        diary.say(f"M14.7, LA PROVA INTERA — pezzo {number}: {named(text, number)}")
        diary.say(f"{datetime.now():%F %H:%M}, ELA a {commit()[:12]}")
        diary.say(f"Dura {said_['dura']}. Sessioni di Claude: {said_['sessioni']}.")
        diary.say(f"Guardi: {said_['guardi']}")
        code = done(number, found[number], memory, diary)
    print(wrapped(f"\nL'esito è in {out}: portalo al revisore."))
    return code


if __name__ == "__main__":
    if sys.argv[1:2] == ["--ela"]:
        bent(sys.argv[2:])
    else:
        sys.exit(main())
