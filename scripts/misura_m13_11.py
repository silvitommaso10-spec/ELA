"""La misura di M13.11, sul PC: che cosa parte sotto lo Smart App Control, e il vault del PC.

    uv run python scripts/misura_m13_11.py A              # senza account
    uv run python scripts/misura_m13_11.py B              # con Tommaso: il vault
    uv run python scripts/misura_m13_11.py A --a-secco    # nessun browser lanciato, nessuna domanda
    uv run python scripts/misura_m13_11.py B --a-secco    # nessun account: un vault finto, suo
    uv run python scripts/misura_m13_11.py C              # con Tommaso: ciò che A e B non dicono
    uv run python scripts/misura_m13_11.py C --a-secco    # nessun browser, nessun account
    uv run python scripts/misura_m13_11.py D              # la finestra del login, il nodo che muore
    uv run python scripts/misura_m13_11.py E              # il Chrome installato, con il Chrome di
                                                          # Tommaso aperto
    uv run python scripts/misura_m13_11.py E --a-secco    # nessun browser: E0 soltanto
    uv run python scripts/misura_m13_11.py F --a-secco    # un Core finto dello script
    uv run python scripts/misura_m13_11.py F --a-secco --con-chrome   # e tre lanci del Chrome
    uv run python scripts/misura_m13_11.py F --core URL   # la domanda del nodo, con ELA sul Mac
    uv run python scripts/misura_m13_11.py F --core URL --senza-carico   # senza F3.b e F3.c
    uv run python scripts/misura_m13_11.py F --sul-mac legge|corre TASK   # il carico, sul Mac

**La lancia Tommaso sul PC, dal repository, in PowerShell, con l'interprete e mai con ``ela.exe``**
(SPEC di M13.11, parte prima, «La misura»; decisione 17). Scrive tutto in un file nei Downloads,
``misura-m13.11-<parte>-<AAAAMMGG-HHMMSS>.txt`` — a secco ``misura-m13.11-a-secco-<parte>-…``, che
il passo 7 della guida non scambia per una misura —, e lo stampa anche qui. Risponde alle righe di
«La regola della misura, riga per riga», **con le righe A3.3 e A5 (ii) e la tabella degli strati
che valgono dal 2026-11-20** (decisioni 44 e 45, «Le risposte 40–43 e le decisioni 44–48»).

**Il file va sul Mac per posta**, e non porta password, chiavi, cookie, nomi utente, nomi di voci,
indirizzi, la casa del PC — che si scrive ``~`` —, il nome della macchina né un SID: ogni riga passa
da un filtro prima di essere scritta (:class:`Filter`), e alla fine lo script rilegge il file e lo
dice. **Un file la cui rilettura è FALLITO non lascia il PC.**

Le parole dell'esito, una per significato, come in ``misura_m13_9.py``: **PASSATO** — misurato, e
la risposta lascia la premessa com'è —; **RIAPRE** — misurato, e la risposta riapre la riga che
nomina; e dice **se ferma lo strato** che la vuole o **se non lo ferma** —; **SALTATO** — non
misurato, perché il mondo non l'ha dato —; **FALLITO** — un dovere dello script non verificato: la
pulizia, il file, una recinzione che non ha tenuto. Alla fine, **la tabella degli strati S1–S4**:
quali cominciano secondo la regola recepita.

* **Parte A**, senza account: la macchina (A1); che cosa c'è, con la firma di ogni file (A2); gli
  adapter di oggi, senza lanciare niente (A3.0); che cosa parte da solo (A3.1) e come lo lancia ELA
  (A3.2); il Chrome installato, lanciato solo se Chrome for Testing non è partito (A3.3); il profilo
  che dura (A4); la chiusura sana e che cosa resta quando il driver solo è terminato (A5).
* **Parte B**, con Tommaso: ``bw.exe`` solo in ``~\\.ela\\bin``, **e firmato da Bitwarden prima
  di lanciarlo** (B1); il login e lo sblocco come K1–K3 di M13.9, con la chiave **solo in memoria**
  e ai figli **solo come** ``BW_SESSION``, mai in ``argv`` (B2); il tubo di PowerShell 5.1 e 7, con
  due programmi dello script e mai la chiave vera (B3).
* **Parte C**, con Tommaso (decisione 212, «La parte C della misura» della SPEC): i file sono quelli
  di A2 (C0); il sandbox del browser del profilo come lo lancia ELA, dal token di ogni processo e da
  ``chrome://sandbox``, e chi scrive «Sandbox cannot access executable» (C1); la chiave del vault
  non usata per un'ora e un minuto, con due controlli soli (C2); chi tiene la cartella del profilo,
  un secondo lancio e la finestra (C3); il Job Object, con un browser appeso, e il nodo che muore
  (C4); la strada della chiave fino al processo del nodo, il tubo fino a ``uv run`` e una pipe con
  nome (C5). **Più di un'ora**: C2 apre il vault all'inizio e lo controlla alla fine.
* **Parte D** (decisione 246): la finestra del login da sola su una cartella libera (D1), e il nodo
  che muore con il nodo finto riparato (D2).
* **Parte E** (decisione 270, «La parte E della misura» della SPEC): **il Chrome installato**, che
  dalla decisione 267 è il solo browser del PC: che cosa c'è (E0); la finestra del login, in due
  gradini di ambiente (E1); come lo lancia ELA, attraverso il driver, sul percorso (E2); le righe di
  C3 e di C4 con lui (E3, E4); con il Chrome di Tommaso aperto (E5); il tempo fino alla navigazione,
  che dà il periodo del rinnovo veloce (E6). **Ogni lancio del Chrome installato porta
  ``--user-data-dir`` su una cartella dello script, mai senza** (267 (b)): :data:`LAUNCHES` è il
  mondo chiuso dei lanci dello script, e un test lo tiene.
* **Parte F** (risposta 341, «La parte F» della SPEC): **la domanda del nodo**, con ELA sul Mac — il
  lavoro preso e mai eseguito (F0, F1); la domanda dopo la presa, sulla connessione tenuta e su una
  nuova (F2); le due domande di uno step dopo un lancio del Chrome installato (F4); la stessa con
  il carico del Mac, che si può lasciare fuori (F3.b, F3.c); la fine, dalla fermata del Mac (F5).

**Le recinzioni**: nessun sito vero — le pagine le serve lo script su ``127.0.0.1`` —; ogni cartella
di profilo sotto una cartella temporanea dello script, cancellata alla fine e verificata; **del
Chrome installato solo il file del programma, ai percorsi esatti di ``INSTALLED_CHROME``**, e
niente altro sotto ``%LOCALAPPDATA%\\Google\\Chrome``; **né ``_killing`` né ``_alive`` di ELA
girano sul PC** (decisione 44), salvo in F4, che fa girare la chiusura dell'adapter com'è sul nodo
(la 355): dove una chiusura di ELA passasse il suo limite, l'albero lo toglie
lo script, membro per membro, e lo dice (decisione 230, e per la parte A la risposta 233: nessun
``taskkill /T``). Il codice di ELA lo importa, non lo ricopia: gli argomenti e
le opzioni dei due adapter, le costanti, la lettura di PowerShell di
``infrastructure/machine/windows.py``.

**I suoi test usano solo finti** (``tests/scripts/test_misura_m13_11.py``): tutto ciò che legge
Windows passa da un oggetto «macchina» (:class:`Pc`), e un test ne passa uno suo.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import collections
import contextlib
import dataclasses
import functools
import getpass
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath
from typing import IO, Any, Final, NamedTuple, Protocol, TextIO
from urllib.parse import unquote, urlsplit

import httpx

from ela.composition.root import BROWSER_CLOSE_GRACE_SECONDS, _lasting
from ela.composition.system import power_reading
from ela.domain import ela_home
from ela.infrastructure.machine.account import (
    LAUNCH_ARGUMENTS,
    PREFERENCES_FILE,
    PROFILE_MODE,
    WINDOW_ARGUMENTS,
    AccountChrome,
    reports_in,
    with_preferences,
)
from ela.infrastructure.machine.browser import GONE_SECONDS, PlaywrightBrowser, _process_of
from ela.infrastructure.machine.chrome import InstalledChrome, installed_chrome
from ela.infrastructure.machine.windows import POWERSHELL, encoded, without_module_path
from ela.node.client import IDLE_CONNECTION_SECONDS, NodeClient, Reply, open_node_client
from ela.node.runner import BUSY as NODE_BUSY
from ela.node.runner import IDLE as NODE_IDLE
from ela.node.runner import RENEW_AT
from ela.node.state import NodeIdentity, read_identity
from ela.node.stop import QUESTION_SECONDS, NodeStop
from ela.ports import FIRST_GESTURE, NAVIGATION, CoreUnanswered, ToolStopped, Unanswered
from ela.tools.browser import BROWSER_TIMEOUT_SECONDS, boundary, origin_of
from ela.tools.terminal import CLOSED_PATH, LANGUAGE
from ela.tools.vault import VAULT_OPEN_SECONDS

ROOT: Final = Path(__file__).resolve().parents[1]
EMAIL: Final = re.compile(r"[A-Za-z0-9._%+-]+(?:@|%40)[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SID: Final = re.compile(r"S-1-5-21(?:-\d+)+")
"""A security identifier of a user or a machine of a domain: never written (decision 18, A4)."""
USERS_FOLDER: Final = re.compile(r"[A-Za-z]:(?:\\+|/+)Users(?:\\+|/+)[^\\/\s:*?\"<>|']+", re.I)
"""Any folder of a user of Windows — the home, and its short name of 8.3 too (``TOMMAS~1``): written
``~``, whoever's it is."""
YES: Final = frozenset({"s", "si", "sì"})
NO: Final = frozenset({"n", "no"})
WORDS: Final = ("PASSATO", "RIAPRE", "SALTATO", "FALLITO")

TITLE: Final = "ELA misura M13.11"
"""The title of the script's page on 127.0.0.1: a browser that reads it has read the page."""
COOKIE: Final = "ela_misura_m1311"
"""The name of the cookie of A4 (i): looked for by name, its value never kept."""
KEY_LINE: Final = base64.b64encode(bytes(range(64))).decode("ascii")
"""A line of the shape of a session key of ``bw`` (K1: 88 characters of base64), invented here and
the same at every run: what the first program of B3 prints in place of a key."""
NON_ASCII: Final = "àèìòù €—ß"
TIMES: Final = 10
"""How many openings and closings of each browser A5 (i) times."""
HALF: Final = BROWSER_CLOSE_GRACE_SECONDS / 2
"""Half the limit of a closing: the criterion of ADR 0072 §7 — 2,5 s."""
NAVIGATION_MS: Final = 30_000
CLOSE_WITHIN: Final = 30.0
"""How long a closing of the script's own may take before the script takes the tree away."""
BLOCKED: Final = 4551
"""What Windows says of a file an application control policy blocked (os error 4551)."""
BLOCKED_SAID: Final = re.compile(r"4551|controllo dell.applicazione|Application Control", re.I)
"""At a literal path, like ``POWERSHELL``: a binary of the system, never one the ``PATH`` chose."""
SAC_KEY: Final = r"SYSTEM\CurrentControlSet\Control\CI\Policy"
SAC_VALUE: Final = "VerifiedAndReputablePolicyState"
SHELL_NAMES: Final = frozenset({"powershell.exe", "pwsh.exe", "cmd.exe"})
PWSH: Final = ("PowerShell", "7", "pwsh.exe")
"""Where PowerShell 7 is, under ``%ProgramFiles%``: looked at there, and only then in the PATH."""
INSTALLED_CHROME: Final = (
    ("ProgramFiles", "Google", "Chrome", "Application", "chrome.exe"),
    ("ProgramFiles(x86)", "Google", "Chrome", "Application", "chrome.exe"),
    ("LOCALAPPDATA", "Google", "Chrome", "Application", "chrome.exe"),
)
"""The only places the installed Chrome is looked for, each with one «is it a file?»."""
CHROME_DATA: Final = ("Google", "Chrome")
"""Under ``%LOCALAPPDATA%``: the installed Chrome's own folder, where ``User Data`` — the profile —
is. Nothing in it is opened, read or listed but the program, at its exact path."""
PROTECTED: Final = frozenset({"(A;OICI;FA;;;SY)", "(A;OICI;FA;;;BA)", "(A;OICI;FA;;;OW)"})
"""The DACL ``mkdir(0o700)`` gives from Python 3.12.4 (ADR 0040 §2), read as
``tests/infrastructure/machine/test_acl_smoke.py`` reads it."""
EXPECTED_ADAPTERS: Final = ("False", "BrowserUnsupported", "False")
"""What A3.0 expects the code of today to answer on Windows (difference 7 of the SPEC).
***Rewritten on 2026-12-10*** (M13.11, S2, 1; ADR 0079 §1): the adapter of the profile knows
Windows now, and with no installed Chrome given it answers ``False``; it answered
``BrowserUnsupported`` when part A was measured on the PC, with the code of then — that row is
history, and this is what the code of the branch answers (the job of Windows, giro 48599713444)."""
OPENJS: Final = "OpenJS Foundation"
M8: Final[Mapping[str, tuple[str, str | None]]] = {
    "node.exe": ("Valid", OPENJS),
    "chrome-headless-shell.exe": ("NotSigned", None),
    "libEGL.dll": ("NotSigned", None),
    "libGLESv2.dll": ("NotSigned", None),
    "vk_swiftshader.dll": ("NotSigned", None),
    "vulkan-1.dll": ("NotSigned", None),
    "ffmpeg-win64.exe": ("NotSigned", None),
}
"""The rows of M8 of M13.4, read on the Mac: the status a file should have, and the organization of
who signed it. The DLLs are those beside the shell."""
SHELL_EXE: Final = "chrome-headless-shell.exe"
CFT_EXE: Final = "chrome.exe"
STRATA: Final[Mapping[str, tuple[str, ...]]] = {
    "S1": (
        "A1",
        "A2 node.exe",
        "A2 lo shell",
        "A3.1 node.exe",
        "A3.1 lo shell",
        "A3.2 lo shell",
    ),
    "S2": (
        "S1",
        "A2 Chrome for Testing",
        "A3.1 Chrome for Testing",
        "A3.2 (c) senza finestra",
        "A3.2 (c) con la finestra",
        "A4 (i)",
    ),
    "S3": ("S2", "B1", "B2", "B3"),
}
"""The table of the strata that holds from 2026-11-20 (decision 45): the rows each one wants. «A3.2
lo shell» is (a) or (b); S4 wants S1 or S2, and no row more."""
STARTS: Final = "comincia"
STOPPED: Final = "non comincia"
ELSEWHERE: Final = "si legge con il file dell'altra parte"

BITWARDEN: Final = "Bitwarden Inc."
"""The organization a ``bw.exe`` must be signed by before it is launched at all (B1). *From the
SPEC's knowledge, not verified*: a value that differs launches nothing, and the reviewer reads
it."""
INVENTED_NAME: Final = "ELA-misura-M13.11-voce-di-prova"
INVENTED_USER: Final = "utente-inventato-m1311"
SERVERS: Final = {
    "com": (None, "bitwarden.com"),
    "eu": ("https://vault.bitwarden.eu", "vault.bitwarden.eu"),
}
KNOWN: Final = {
    "You are not logged in.": "non autenticato",
    "Vault is locked.": "vault chiuso",
    "Not found.": "non trovato",
}
BW_TIMEOUT_SECONDS: Final = 60
WINDOWS_KEPT: Final = frozenset(
    {
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "TEMP",
        "TMP",
        "USERPROFILE",
        "HOMEDRIVE",
        "HOMEPATH",
        "PATHEXT",
        "COMSPEC",
        "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE",
        "OS",
    }
)
"""What a child of the vault gets of this process's environment on Windows, by name: what a program
of the system needs, and nothing of the user's — no key, no ``ELA_``, no token."""
LIBUV_REQUIRED: Final = (
    "HOMEDRIVE",
    "HOMEPATH",
    "LOGONSERVER",
    "PATH",
    "SYSTEMDRIVE",
    "SYSTEMROOT",
    "TEMP",
    "USERDOMAIN",
    "USERNAME",
    "USERPROFILE",
    "WINDIR",
)
"""The variables libuv adds to a child's environment when they are missing from the one it is given,
from the environment of the process that launches it: ``required_vars[]`` of
``deps/uv/src/win/process.c:50-61`` at node v24.21.0, the driver's node (decision 266 (c),
verified on the source). The second step of E1 adds those the closed environment lacks."""
GOOGLE: Final = "Google LLC"
"""The organization the installed Chrome must be signed by before part E launches it at all (E0)."""
PROGRAM_FILES_CHROME: Final = INSTALLED_CHROME[0]
"""The installed Chrome part E launches: ``%ProgramFiles%``, which only an administrator writes —
never the one under ``%LOCALAPPDATA%``, which the user can (decision 267 (c), the SPEC's
proposal)."""
E6_TIMES: Final = 5
E6_FLOOR: Final = 2.0
"""E6 (decision 250): the proposed period of the quick renewal, 1 s, holds if half the shortest time
from the start of the driver to the request of the navigation is at least it."""
E6_PERIOD: Final = 1.0
CLOSED_KEYS: Final = ("PATH", "HOME", "TMPDIR", "LANG")
"""The keys of the closed environment of the browser, as ``root.py:992-997`` composes it — what
:meth:`Pc._closed` gives, and what the second step of E1 does not add again."""


@dataclass(frozen=True)
class Words:
    """The words of one command of ``bw`` this script uses (as in ``misura_m13_9.py``)."""

    objects: tuple[str, ...] = ()
    options: tuple[str, ...] = ()
    values: int = 0


BW_COMMANDS: Final[Mapping[str, Words]] = {
    "status": Words(),
    "config": Words(objects=("server",), values=1),
    "login": Words(options=("--raw",)),
    "unlock": Words(options=("--raw",)),
    "lock": Words(),
    "logout": Words(),
    "get": Words(objects=("item", "uri", "username", "password"), values=1),
    "create": Words(objects=("item",)),
    "list": Words(objects=("items",), options=("--url", "--search")),
    "delete": Words(objects=("item",), options=("--permanent",), values=1),
}
"""Every command of ``bw`` this script composes, with its words: a closed list. ``login`` and
``unlock`` take **no** value: the master password is never an argument."""
VALUED: Final = frozenset({"--url", "--search"})


class Interrupted(BaseException):
    """The terminal was closed or the process told to end: cleaned up after, like a Ctrl-C."""


class FenceBroken(RuntimeError):
    """A fence of the measure did not hold: a folder that is not one of the measure's, a path under
    the installed Chrome's own folder. FALLITO, and the part stops there."""


@dataclass(frozen=True)
class Failure:
    """What a reading of the machine could not give, and why: a sentence of the script's or the
    first line of the system's."""

    said: str


@dataclass(frozen=True)
class Verdict:
    word: str
    stops: bool = False


def fine(verdict: Verdict | None) -> bool:
    """Whether a row lets a stratum start: PASSATO, or RIAPRE without stopping it."""
    return verdict is not None and (
        verdict.word == "PASSATO" or (verdict.word == "RIAPRE" and not verdict.stops)
    )


def on_signal(number: int, handler: Any) -> Any:
    try:
        return signal.signal(number, handler)
    except ValueError:
        return None


def first_line(text: str, limit: int = 300) -> str:
    lines = text.strip().splitlines()
    return lines[0][:limit] if lines else ""


# ---------------------------------------------------------------------------------------------
# Il filtro, e il rapporto
# ---------------------------------------------------------------------------------------------


def _home_pattern(home: str) -> re.Pattern[str] | None:
    parts = [part for part in re.split(r"[\\/]+", home) if part]
    if not parts:
        return None
    lead = r"[\\/]+" if home[:1] in "\\/" else ""
    return re.compile(
        lead + r"[\\/]+".join(re.escape(part) for part in parts) + r"(?![\w.-])", re.I
    )


def _word(name: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", re.I)


class Filter:
    """What a line may carry: the home is written ``~``; a line with a value the measure keeps to
    itself, an address, a name of the user, the name of the machine or a SID is withheld."""

    def __init__(self, *, home: str, users: Iterable[str], machines: Iterable[str]) -> None:
        self.home = _home_pattern(home)
        self.users = [_word(one) for one in users if len(one) >= 2]
        self.machines = [_word(one) for one in machines if len(one) >= 2]
        self.secrets: set[str] = set()

    def secret(self, value: str) -> None:
        """A value no line may carry from now on — whole, and each of its long words."""
        if len(value) >= 6:
            self.secrets.add(value)
        self.secrets.update(word for word in value.split() if len(word) >= 16)

    def shown(self, line: str) -> str:
        if self.home is not None:
            line = self.home.sub("~", line)
        return USERS_FOLDER.sub("~", line)

    def withheld(self, line: str) -> str | None:
        """Why ``line``, as :meth:`shown` writes it, may not be written — or ``None``."""
        if any(secret in line for secret in self.secrets):
            return "un valore che la misura tiene per sé"
        if EMAIL.search(line) is not None:
            return "un indirizzo"
        if any(one.search(line) for one in self.users):
            return "un nome utente"
        if any(one.search(line) for one in self.machines):
            return "il nome della macchina"
        if SID.search(line) is not None:
            return "un SID"
        return None

    def found(self, text: str) -> list[str]:
        """What ``text`` — the file, read back — carries that it must not."""
        found = [
            reason
            for reason, there in (
                ("un valore che la misura tiene per sé", any(s in text for s in self.secrets)),
                ("un indirizzo", EMAIL.search(text) is not None),
                ("un nome utente", any(one.search(text) for one in self.users)),
                ("il nome della macchina", any(one.search(text) for one in self.machines)),
                ("un SID", SID.search(text) is not None),
                (
                    "la casa del PC",
                    (self.home is not None and self.home.search(text) is not None)
                    or USERS_FOLDER.search(text) is not None,
                ),
            )
            if there
        ]
        return found


class Report:
    """What goes on the screen and in the file: the same lines, each through the filter."""

    def __init__(self, path: Path, screen: Callable[[str], None], filtered: Filter) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file: TextIO = path.open("w", encoding="utf-8")
        self._screen = screen
        self.filter = filtered
        self.number = 0
        self.counts = dict.fromkeys(WORDS, 0)
        self.rows: dict[str, Verdict] = {}
        self.withheld_lines = 0
        self.interrupted = False
        self.notes: dict[str, str] = {}
        """What a row leaves for the table of the strata: E6's period."""

    def secret(self, value: str) -> None:
        self.filter.secret(value)

    def say(self, line: str = "") -> None:
        line = self.filter.shown(line)
        reason = self.filter.withheld(line)
        if reason is not None:
            self.withheld_lines += 1
            line = f"[una riga trattenuta: portava {reason}]"
        self._screen(line)
        self._file.write(line + "\n")
        self._file.flush()

    def step(self, title: str) -> None:
        self.number += 1
        self.say(f"\n—— passo {self.number}: {title} ——")

    def _mark(self, word: str, text: str) -> None:
        self.counts[word] += 1
        self.say(f"[{self.number}] {word}: {text}")

    def row(
        self, name: str, word: str, text: str, *, stops: bool = False, stopping: str = ""
    ) -> None:
        """The answer to a row of the rule: its word, and — for a RIAPRE — whether it stops the
        stratum that wants that row, or what it names (``stopping``: D1 stops the window of the
        login, not S2)."""
        self.rows[name] = Verdict(word, stops)
        tail = ""
        if word == "RIAPRE" and stops:
            tail = f" — ferma {stopping or 'lo strato che la vuole'}"
        elif word == "RIAPRE":
            tail = " — non ferma"
        self._mark(word, f"{name} — {text}{tail}")

    def passed(self, text: str) -> None:
        self._mark("PASSATO", text)

    def skipped(self, text: str) -> None:
        self._mark("SALTATO", text)

    def failed(self, text: str) -> None:
        self._mark("FALLITO", text)

    def fact(self, text: str) -> None:
        self.say(f"    {text}")

    def looked(self, question: str, answer: bool) -> None:
        self.say(f"[{self.number}] GUARDATO: {question} — {'sì' if answer else 'no'}")

    def found_in_the_file(self) -> list[str]:
        self._file.flush()
        return self.filter.found(self.path.read_text(encoding="utf-8"))

    def verdict(self) -> None:
        counts = ", ".join(f"{count} {word}" for word, count in self.counts.items())
        ended = "INTERROTTA prima della fine; " if self.interrupted else ""
        self.say(
            f"\n## L'esito: {ended}{counts}; righe trattenute dal filtro: {self.withheld_lines}"
        )

    @property
    def ok(self) -> bool:
        return self.counts["FALLITO"] == 0 and not self.interrupted

    def close(self) -> None:
        self._file.close()


def yes_or_no(ask: Callable[[str], str], report: Report, question: str) -> bool:
    while True:
        answer = ask(f"{question} (s/n) ").strip().lower()
        if answer in YES or answer in NO:
            report.looked(question, answer in YES)
            return answer in YES


def screen(line: str) -> None:
    """A line on the terminal of the PC: one its code page cannot write is written with ``?``."""
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode("ascii", "replace").decode("ascii"), flush=True)


# ---------------------------------------------------------------------------------------------
# Ciò che la macchina dice
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Ran:
    """A child that ran: its exit, what it printed, how long it took."""

    code: int
    out: str
    err: str
    ms: int
    timed_out: bool = False

    @property
    def said(self) -> str:
        """What ``bw`` said on its stderr, as a code of this script's — never its text."""
        if self.code == 0:
            return "uscita 0"
        return f"uscita {self.code}, {KNOWN.get(self.err, f'altro, {len(self.err)} caratteri')}"


@dataclass(frozen=True)
class FileFacts:
    size: int
    sha256: str
    status: str
    subject: str
    version: str = ""


@dataclass(frozen=True)
class Attempt:
    """A page asked of a browser: the title it read, or the type of what it raised and the first
    line of its message."""

    title: str | None
    error: str = ""
    said: str = ""


def reads(attempt: Attempt) -> bool:
    return attempt.title == TITLE


def is_blocked(attempt: Attempt) -> bool:
    return BLOCKED_SAID.search(attempt.said) is not None


def shown_attempt(attempt: Attempt) -> str:
    if reads(attempt):
        return "ha letto la pagina"
    if attempt.title is not None:
        return f"ha letto un altro titolo, di {len(attempt.title)} caratteri"
    return f"ha sollevato {attempt.error}: {attempt.said}"


def attempted(work: Callable[[], Awaitable[str]]) -> Attempt:
    try:
        return Attempt(title=asyncio.run(work()))  # type: ignore[arg-type]
    except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
        return Attempt(None, type(error).__name__, first_line(str(error)))


@dataclass(frozen=True)
class Launched:
    """A program launched by its path (A3.1, A3.3): it started — with its exit and its first line —
    or the system's error as it is, its number and its sentence."""

    started: bool
    code: int | None = None
    first: str = ""
    error: int | None = None
    sentence: str = ""
    timed_out: bool = False

    @property
    def blocked(self) -> bool:
        return self.error == BLOCKED


@dataclass(frozen=True)
class Cookie:
    """A4 (i) and (ii): whether the cookie of a first launch is there in a second one, by name; the
    names of what is in the folder while the browser runs and after it closed."""

    found: bool | None
    running: tuple[str, ...] = ()
    after: tuple[str, ...] = ()
    error: Attempt | None = None


@dataclass(frozen=True)
class Closings:
    """A5 (i): how long each closing took, in seconds; what broke, if something did; and how many
    times a closing of ELA's adapter passed its limit."""

    seconds: tuple[float, ...] = ()
    error: str = ""
    limit: int = 0


@dataclass(frozen=True)
class Orphans:
    """A5 (ii): the tree of the driver before, what of it was alive at least ``GONE_SECONDS`` after
    the driver alone was terminated, and what was still alive after the script's own cleanup —
    with what :class:`Killed` says of the acts and of the readings (answer 233)."""

    tree: tuple[Member, ...] = ()
    left: tuple[Member, ...] = ()
    remaining: tuple[Member, ...] = ()
    error: str = ""
    left_out: tuple[str, ...] = ()
    alone: tuple[str, ...] = ()
    refused: str = ""
    unread_after: str = ""
    unread_final: str = ""


class Machine(Protocol):
    """What the measure asks of the PC. The real one is :class:`Pc`; a test passes its own."""

    environ: Mapping[str, str]

    def system(self) -> str: ...
    def pid(self) -> int: ...
    def home(self) -> str: ...
    def who(self) -> tuple[tuple[str, ...], tuple[str, ...]]: ...
    def commit(self) -> str: ...
    def python(self) -> tuple[int, int, int]: ...
    def windows(self) -> list[str]: ...
    def registry_sac(self) -> int | Failure: ...
    def defender_sac(self) -> str | Failure: ...
    def shells(self) -> dict[str, Path | None]: ...
    def processes(self) -> dict[int, Proc] | Failure: ...
    def is_file(self, path: Path) -> bool: ...
    def registry(self) -> tuple[Path, str]: ...
    def lock(self) -> list[tuple[str, str]]: ...
    def node(self) -> Path: ...
    def pe_files(self, folder: Path) -> list[Path]: ...
    def file_facts(self, paths: Sequence[Path]) -> dict[Path, FileFacts] | Failure: ...
    def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        stdin: bytes | None = None,
        interactive: bool = False,
        timeout: float | None = 60.0,
    ) -> Ran: ...
    def end(self, member: Member) -> str | None: ...
    def adapters_installed(self, registry: Path) -> tuple[str, str, str]: ...
    def adapter_title(self, url: str) -> Attempt: ...
    def shell_title(self, url: str, *, whole: bool) -> Attempt: ...
    def cft_title(self, url: str, folder: Path, *, window: bool, whole: bool) -> Attempt: ...
    def cookie_twice(self, origin: str, folder: Path, *, whole: bool) -> Cookie: ...
    def folder_check(self, folder: Path) -> tuple[str, str]: ...
    def sddl(self, folder: Path) -> str | Failure: ...
    def closings(self, kind: str, url: str, folder: Path, *, how: str) -> Closings: ...
    def orphans(self, kind: str, url: str, folder: Path, *, how: str) -> Orphans: ...
    def sandboxed(
        self,
        url: str,
        folder: Path,
        *,
        window: bool,
        chrome: Path | None = None,
        empty: bool = False,
    ) -> Sandboxed: ...
    def alone(self, cft: Path, folder: Path) -> Alone: ...
    def held(self, url: str, folder: Path, cft: Path, *, installed: bool = False) -> Held: ...
    def in_a_job(self, url: str, folder: Path, *, chrome: Path | None = None) -> InJob: ...
    def hung(self, url: str, folder: Path, *, how: str, chrome: Path | None = None) -> Killed: ...
    def after_kill(self, url: str, folder: Path) -> AfterKill: ...
    def window_alone(
        self,
        cft: Path,
        folder: Path,
        pages: Pages,
        *,
        extra: Mapping[str, str] | None = None,
        look: bool = False,
    ) -> Window: ...
    def foreign_chrome(self) -> bool | Failure: ...
    def window_first(
        self, chrome: Path, folder: Path, pages: Pages, extra: Mapping[str, str]
    ) -> WindowFirst: ...
    def s1_together(self, chrome: Path, folder: Path, pages: Pages) -> Together: ...
    def timed(
        self, pages: Pages, path: str, folder: Path, *, chrome: Path, profile: bool
    ) -> float | Failure: ...
    def channel(self) -> Channel: ...
    def clock(self) -> tuple[float, float]: ...
    def pause(self, seconds: float) -> None: ...
    def awake(self, on: bool) -> Failure | None: ...
    def left_alone(self) -> tuple[str, ...]: ...


# ---------------------------------------------------------------------------------------------
# PowerShell: ogni script è una costante in chiaro, nella forma di P3-bis
# ---------------------------------------------------------------------------------------------

DEFENDER_SAC: Final = """$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
try {
  $state = (Get-MpComputerStatus).SmartAppControlState
  [Console]::Out.WriteLine([System.Uri]::EscapeDataString([string]$state))
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
"""
"""``SmartAppControlState`` as ``Get-MpComputerStatus`` says it, raw."""

PROCESSES: Final = """$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
try {
  [Console]::Out.WriteLine($PID)
  foreach ($p in Get-CimInstance Win32_Process) {
    $name = [System.Uri]::EscapeDataString([string]$p.Name)
    $born = ''
    if ($p.CreationDate) { $born = $p.CreationDate.ToUniversalTime().ToFileTimeUtc() }
    $row = '{0} {1} {2} {3}' -f $p.ProcessId, $p.ParentProcessId, $name, $born
    [Console]::Out.WriteLine($row)
  }
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
"""
"""Every process of ``Win32_Process``: its number, its parent's, its name and **its birth** — the
``CreationDate`` as a number (decision 230 (a)) —, never a command line. ``ToUniversalTime``
first: ``ToFileTimeUtc`` alone takes a date whose kind is not said for one in UTC, and on a PC an
hour from UTC every birth would be an hour off the kernel's. The first line is this PowerShell's
own number, which the listing leaves out."""

FILE_FACTS: Final = """$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
try {
  $ms = New-Object System.IO.MemoryStream
  [Console]::OpenStandardInput().CopyTo($ms)
  $all = [System.Text.Encoding]::UTF8.GetString($ms.ToArray())
  foreach ($line in $all.Split("`n")) {
    $path = $line.TrimEnd("`r")
    if (-not $path) { continue }
    $status = 'Illeggibile'
    $subject = ''
    $version = ''
    try {
      $s = Get-AuthenticodeSignature -LiteralPath $path
      $status = [string]$s.Status
      if ($s.SignerCertificate) { $subject = $s.SignerCertificate.Subject }
    } catch { $status = 'Illeggibile' }
    try {
      $v = [System.Diagnostics.FileVersionInfo]::GetVersionInfo($path).ProductVersion
      if ($v) { $version = $v }
    } catch { $version = '' }
    $a = [System.Uri]::EscapeDataString($path)
    $b = [System.Uri]::EscapeDataString($subject)
    $c = [System.Uri]::EscapeDataString($version)
    [Console]::Out.WriteLine($a + ' ' + $status + ' ' + $b + ' ' + $c)
  }
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
"""
"""For each path on stdin: ``Get-AuthenticodeSignature`` — ``Status`` and
``SignerCertificate.Subject`` — and the version of the file (``VersionInfo``), nothing launched."""

READ_SDDL: Final = """$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
try {
  $ms = New-Object System.IO.MemoryStream
  [Console]::OpenStandardInput().CopyTo($ms)
  $path = [System.Text.Encoding]::UTF8.GetString($ms.ToArray())
  [Console]::Out.WriteLine((Get-Acl -LiteralPath $path).Sddl)
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
"""
"""The script of ``tests/infrastructure/machine/test_acl_smoke.py``, as it is: the path on stdin."""


def what_it_printed(printed: bytes | None) -> str:
    """What a program printed, as :meth:`Pc.run` keeps it: only the ends of the lines go, at the
    head and at the bottom. **Never the spaces** (answer 61 (a)): the lines of PowerShell are fields
    split by one space, and a field that is empty at the end of the last line is a space at the end
    of the output — on the runner of 2026-11-20 a strip took two of them away."""
    return (printed or b"").decode("utf-8", "replace").strip("\r\n")


@dataclass(frozen=True)
class Proc:
    """One row of the table of the processes as ``Win32_Process`` says it: the parent's number, the
    name, **the birth** — ``CreationDate`` as a FILETIME, hundreds of nanoseconds since 1601, given
    at the microsecond —, or ``None`` when the birth is not said; and, for part C, the type and the
    sub-type read inside PowerShell."""

    parent: int
    name: str
    birth: int | None = None
    kind: str = ""
    sub: str = ""


class Member(NamedTuple):
    """A process of a tree, as the photograph saw it: the number, the name and the birth. What is
    done to it is done only if the three are still those (decision 230 (b))."""

    pid: int
    name: str
    birth: int


def _birth(field: str) -> int | None:
    return int(field) if field.isdigit() else None


def processes_from(said: str) -> dict[int, Proc]:
    """What :data:`PROCESSES` printed, by number: the parent, the name and the birth — without the
    PowerShell that listed them. Each line is split as it is, with no strip: a process with an
    empty name keeps its row, a process with no birth keeps it as ``None``, and a row without its
    own number or its parent's has no place."""
    lines = said.splitlines()
    if not lines or not lines[0].strip().isdigit():
        return {}
    itself = int(lines[0])
    table: dict[int, Proc] = {}
    for line in lines[1:]:
        parts = line.split(" ")
        if len(parts) != 4 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue
        if int(parts[0]) != itself:
            table[int(parts[0])] = Proc(int(parts[1]), unquote(parts[2]), _birth(parts[3]))
    return table


def facts_from(said: str) -> dict[str, tuple[str, str, str]]:
    """What :data:`FILE_FACTS` printed: by path, the status, the subject and the version. Each line
    is split as it is, with no strip: a file with no signer or no version keeps its empty fields
    (answer 61 (a)), and a line that names no path is no file's."""
    found: dict[str, tuple[str, str, str]] = {}
    for line in said.splitlines():
        parts = line.split(" ")
        if len(parts) == 4 and parts[0]:
            found[unquote(parts[0])] = (parts[1], unquote(parts[2]), unquote(parts[3]))
    return found


def defender_from(said: str) -> str:
    """What :data:`DEFENDER_SAC` printed: one field, raw. Empty, it is what :func:`sac_on` reads
    as not said."""
    return unquote(said.strip())


def sddl_from(said: str) -> str | Failure:
    """What :data:`READ_SDDL` printed: the descriptor — **an empty line is not one** (answer 61
    (a)): read as a descriptor it is a DACL that is not protected, and A4 (iv) would reopen on
    nothing."""
    return said.strip() or Failure("Get-Acl ha dato una riga vuota")


def dacl(descriptor: str) -> tuple[str, list[str]]:
    """The DACL's flags and its entries, as ``dacl()`` of ``test_acl_smoke.py`` reads them."""
    body = descriptor.partition("D:")[2].partition("S:")[0]
    return body.partition("(")[0], re.findall(r"\([^)]*\)", body)


def protected(descriptor: str) -> bool:
    flags, entries = dacl(descriptor)
    return "P" in flags and len(entries) == len(PROTECTED) and set(entries) == PROTECTED


def dacl_shown(descriptor: str) -> str:
    """Only the ``D:`` part, and a SID in it masked: the owner and the group are the user's."""
    body = descriptor.partition("D:")[2].partition("S:")[0]
    return "D:" + SID.sub("S-1-5-21-…", body)


def split_dn(subject: str) -> list[str]:
    """The parts of a distinguished name, split at the commas that are not inside quotes."""
    parts: list[str] = []
    current: list[str] = []
    quoted = False
    for character in subject:
        if character == '"':
            quoted = not quoted
        if character == "," and not quoted:
            parts.append("".join(current))
            current = []
        else:
            current.append(character)
    parts.append("".join(current))
    return parts


def organization(subject: str) -> str | None:
    """The value of ``O=`` of a certificate's subject, its quotes taken away; ``None`` if none."""
    for part in split_dn(subject):
        key, equal, value = part.partition("=")
        if equal and key.strip().upper() == "O":
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] == '"':
                value = value[1:-1].replace('""', '"')
            return value
    return None


def agrees(facts: FileFacts, expected: tuple[str, str | None]) -> bool:
    status, signer = expected
    return facts.status == status and (signer is None or organization(facts.subject) == signer)


def not_of_bitwarden(facts: FileFacts) -> str | None:
    """Why a ``bw.exe`` is not launched as the CLI of Bitwarden, or ``None``: ``Status`` must be
    ``Valid`` and the organization of the signer exactly :data:`BITWARDEN`."""
    if facts.status != "Valid":
        return f"Status è {facts.status}, non Valid"
    signer = organization(facts.subject)
    if signer != BITWARDEN:
        return f"l'organizzazione di chi ha firmato è {signer!r}, non {BITWARDEN!r}"
    return None


def tree(root: int, table: Mapping[int, Proc]) -> tuple[list[Member], list[str]]:
    """``root`` and every process whose parentage leads to it **and that was born not before its
    parent in the tree** (decision 230 (a)): on Windows a number is reused, and ``ParentProcessId``
    can name a process that took the number of a dead parent — the stranger is born before the one
    whose number it carries. **Not before** ``root`` **either** follows, and is not checked twice:
    the root is the first parent, and each member is born not before a member. A process whose
    birth is not said is not in the tree: its name is in the second list, said by the row. ``root``
    without a birth has no tree."""
    head = table.get(root)
    if head is None or head.birth is None:
        return [], [head.name] if head is not None else []
    members = [Member(root, head.name, head.birth)]
    left_out: list[str] = []
    seen = {root}
    frontier = [members[0]]
    while frontier:
        parent = frontier.pop()
        for pid, row in sorted(table.items()):
            if row.parent != parent.pid or pid in seen:
                continue
            seen.add(pid)
            if row.birth is None:
                left_out.append(row.name)
            elif row.birth >= parent.birth:
                member = Member(pid, row.name, row.birth)
                members.append(member)
                frontier.append(member)
    return members, left_out


def descendants(root: int, table: Mapping[int, Proc]) -> list[Member]:
    """The tree of ``root`` (:func:`tree`) without ``root`` itself."""
    return tree(root, table)[0][1:]


def ancestry(pid: int, table: Mapping[int, Proc], depth: int = 8) -> list[str]:
    """The names from ``pid`` up through its parents: who launched whom. Only read and written,
    never acted on."""
    chain: list[str] = []
    seen: set[int] = set()
    while pid in table and pid not in seen and len(chain) < depth:
        seen.add(pid)
        chain.append(table[pid].name)
        pid = table[pid].parent
    return chain


def still(tree: Iterable[Member], table: Mapping[int, Proc]) -> tuple[Member, ...]:
    """What of ``tree`` is still in ``table``: the same number, with the same name and the same
    birth."""
    return tuple(
        one
        for one in tree
        if one.pid in table
        and table[one.pid].name == one.name
        and table[one.pid].birth == one.birth
    )


def same_process(member: Member, name: str, birth: int) -> bool:
    """Whether what a handle says of a process — its name and its birth, from the kernel, in
    hundreds of nanoseconds — is ``member`` (decision 230 (b)). ``Win32_Process`` gives the birth
    at the microsecond: the kernel's is the same if it falls in the same microsecond, cut or
    rounded."""
    microsecond = member.birth // 10
    return name.lower() == member.name.lower() and microsecond in (birth // 10, (birth + 5) // 10)


def counted(processes: Iterable[Sequence[Any]]) -> str:
    """Names with how many of each — never a number of a process, never a command line."""
    counts: dict[str, int] = {}
    for one in processes:
        name = str(one[1])
        counts[name] = counts.get(name, 0) + 1
    return ", ".join(f"{name} ×{count}" for name, count in sorted(counts.items())) or "nessuno"


def names_counted(names: Iterable[str]) -> str:
    return counted((0, name) for name in names)


def refused_by(failure: Failure | None) -> str | None:
    """What an act that failed said; ``None`` when it was done."""
    return None if failure is None else failure.said


class Actor(Protocol):
    """What acts on a process of the script's: it rereads the process through the handle it acts on,
    and acts only if it is the member (decision 230 (b)). ``None`` when done; otherwise why it was
    left alone."""

    def act(self, member: Member, how: str) -> str | None: ...


def hang_and_end(
    members: Sequence[Member],
    end: Callable[[], str | None],
    *,
    actor: Actor,
    read: Callable[[], Mapping[int, Proc] | Failure],
    wait: Callable[[float], None],
    hang: bool = True,
) -> Killed:
    """C4: suspend every member of the browser — not the driver —, then ``end``, and what it said
    when it did not act; what is alive at a reading **at least** ``GONE_SECONDS`` after; then the
    script's own cleanup, **each verified member terminated by itself**, never a tree by parentage
    (decision 230 (c)), and verified. A reading that fails says so: nothing is taken for alive or
    for gone without one. **Without** ``hang`` nothing is suspended: A5 (ii), a sound browser
    (answer 233)."""
    suspended = 0
    alone: list[str] = []
    for one in members if hang else ():
        if one.name.lower() == "node.exe":
            continue
        why = actor.act(one, "suspend")
        if why is None:
            suspended += 1
        else:
            alone.append(f"{one.name}: {why}")
    refused = end() or ""
    wait(GONE_SECONDS)
    after = read()
    unread_after = after.said if isinstance(after, Failure) else ""
    left = tuple(members) if isinstance(after, Failure) else still(members, after)
    for one in left:
        why = actor.act(one, "terminate")
        if why is not None:
            alone.append(f"{one.name}: {why}")
    remaining, unread_final = left, ""
    for _ in range(10 if left else 0):
        final = read()
        if isinstance(final, Failure):
            unread_final = final.said
            break
        remaining = still(members, final)
        if not remaining:
            break
        wait(0.5)
    return Killed(
        tuple(members),
        suspended,
        () if unread_after else left,
        () if unread_final else remaining,
        alone=tuple(alone),
        refused=refused,
        unread_after=unread_after,
        unread_final=unread_final,
    )


def the_holder(
    said: Mapping[str, Any], table: Mapping[int, Proc], script: int
) -> tuple[list[Member], list[str], Member] | str:
    """«C4 chi tiene il job muore»: the tree of the driver the fake node says, and the node, **only
    if both are in the script's own tree by parentage and birth** — numbers a child says are not
    trusted by themselves (decision 230 (b)); otherwise why they are left alone."""
    ours = {one.pid: one for one in tree(script, table)[0]}
    driver, node = int(said["driver"]), int(said["pid"])
    if driver not in ours or node not in ours:
        return "il nodo finto o il suo driver non sono nell'albero dello script: lasciati stare"
    members, left_out = tree(driver, table)
    return members, left_out, ours[node]


# ---------------------------------------------------------------------------------------------
# Il PC vero: nessuna di queste righe gira in un test
# ---------------------------------------------------------------------------------------------


async def _nothing() -> None:
    return None


def _anything(_: str) -> bool:
    return True


class _NeverStopped:
    """The stop of a task that is never raised: what a step of the measure hands the adapter."""

    def listen(self, where: str) -> None:
        del where

    def is_set(self) -> bool:
        return False

    def stopped(self) -> Awaitable[object]:
        return asyncio.Event().wait()

    def asked(self, where: str) -> Awaitable[object]:
        """Already done: nothing asks (M13.11, the stop; ADR 0080)."""
        del where
        future: asyncio.Future[object] = asyncio.get_running_loop().create_future()
        future.set_result(None)
        return future


NEVER: Final = _NeverStopped()


async def _within(close: Callable[[], Awaitable[object]], seconds: float) -> bool:
    try:
        await asyncio.wait_for(close(), seconds)  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001 — what cannot be closed any more is closed
        return False
    return True


@contextlib.contextmanager
def variable(name: str, value: str | None) -> Iterator[None]:
    """``os.environ[name]`` set — or taken away — for the time of the block, then as it was."""
    before = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    try:
        yield
    finally:
        if before is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = before


@contextlib.contextmanager
def temporary_in(folder: Path | None) -> Iterator[None]:
    """``TEMP`` and ``TMP`` in ``folder`` for the time of the block — a driver started in it makes
    there the folder it makes for a browser by itself (decision 267 (b)); nothing with ``None``."""
    if folder is None:
        yield
        return
    with variable("TEMP", str(folder)), variable("TMP", str(folder)):
        yield


def _temporary_beside(folder: Path) -> Path:
    """The temporary folder of a driver of part E: beside ``folder``, under the script's folder of
    the profiles, taken away with it at the end."""
    made = folder.with_name(f"{folder.name}-tmp")
    made.mkdir(mode=0o700, exist_ok=True)
    return made


def launching(log: Path, folders: Mapping[Path, str]) -> str:
    """The line of the browser's command as the driver logged it with ``DEBUG=pw:browser`` — its
    ``<launching>`` line —, with the script's folders written as ``folders`` says: what E2 shows
    of how the browser started; empty when the driver logged none."""
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    line = next((one for one in text.splitlines() if "<launching>" in one), "")
    for folder, said in sorted(folders.items(), key=lambda item: -len(str(item[0]))):
        line = line.replace(str(folder), said)
    return line.strip()


def window_argv(
    chrome: Path, folder: Path, url: str | None = None, *, breakpad: bool = False
) -> list[str]:
    """The arguments of a window launched alone — the window of the login by hand, as
    ``AccountChrome._launched`` launches it, with the address of a page of the script —, **with
    ``--user-data-dir`` on a folder of the script, first, always** (decision 267 (b)). A folder that
    is not one of the script's profiles, or that is under the installed Chrome's own folder, is
    refused: :class:`FenceBroken`. ``breakpad`` — part E — adds ``--disable-breakpad``: what the
    product's window will carry (decision 285); D1's stays as it was."""
    in_the_script = folder.parent.name == "profili" and folder.parent.parent.name.startswith(
        "ela-misura-m1311-"
    )
    if not in_the_script or fenced(folder, os.environ):
        raise FenceBroken("una finestra su una cartella che non è una cartella della misura")
    return [
        str(chrome),
        f"--user-data-dir={folder}",
        reports_in(folder),
        *WINDOW_ARGUMENTS,
        *(["--disable-breakpad"] if breakpad else []),
        *([url] if url else []),
    ]


def names_in(folder: Path) -> tuple[str, ...]:
    return tuple(sorted(one.name for one in folder.iterdir()))


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def head_of(root: Path) -> str:
    """The commit the clone at ``root`` is at, read from its files — no ``git`` launched, so none
    the ``PATH`` chose: ``.git/HEAD``, the branch's ref, or ``packed-refs``. ``illeggibile``
    when one of them is not there or not what it should be."""
    folder = root / ".git"
    try:
        head = (folder / "HEAD").read_text(encoding="ascii").strip()
        if not head.startswith("ref: "):
            commit = head
        else:
            ref = head.removeprefix("ref: ")
            loose = folder / ref
            if loose.is_file():
                commit = loose.read_text(encoding="ascii").strip()
            else:
                packed = (folder / "packed-refs").read_text(encoding="ascii").splitlines()
                commit = next(line.split()[0] for line in packed if line.split()[1:] == [ref])
    except (OSError, UnicodeDecodeError, StopIteration, IndexError):
        return "illeggibile"
    return commit[:7] if re.fullmatch(r"[0-9a-f]{40}", commit) else "illeggibile"


class Pc:
    """The PC: Windows read through ``winreg`` and ``powershell.exe``, programs launched by their
    path, the browsers through Playwright with the options ELA's adapters compose."""

    def __init__(self) -> None:
        self.environ: Mapping[str, str] = os.environ
        self._win: Windows | None = None
        self._unsaid: list[str] = []

    def left_alone(self) -> tuple[str, ...]:
        """What the script's own closings — of a driver, of a child that overstays — left alone or
        out of a tree since the last time this was asked (decision 230 (a) and (b)): the step it
        happened in says it, and the closing says the rest."""
        said, self._unsaid = tuple(self._unsaid), []
        return said

    def _note(self, where: str, left: Sequence[str]) -> None:
        self._unsaid.extend(f"{where} — {one}" for one in left)

    # Who and where ------------------------------------------------------------------------

    def system(self) -> str:
        return platform.system()

    def pid(self) -> int:
        return os.getpid()

    def home(self) -> str:
        return str(Path.home())

    def who(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        users = {os.environ.get("USERNAME", ""), Path.home().name}
        with contextlib.suppress(Exception):
            users.add(getpass.getuser())
        machines = {platform.node(), os.environ.get("COMPUTERNAME", "")}
        return tuple(sorted(one for one in users if one)), tuple(
            sorted(one for one in machines if one)
        )

    def commit(self) -> str:
        return head_of(ROOT)

    def python(self) -> tuple[int, int, int]:
        return (sys.version_info.major, sys.version_info.minor, sys.version_info.micro)

    def windows(self) -> list[str]:
        lines = [
            f"sistema: {platform.system()} {platform.release()}, versione {platform.version()}, "
            f"{platform.machine()}"
        ]
        edition = getattr(platform, "win32_edition", lambda: None)()
        if edition:
            lines.append(f"edizione: {edition}")
        try:
            import winreg

            with winreg.OpenKey(  # type: ignore[attr-defined]
                winreg.HKEY_LOCAL_MACHINE,  # type: ignore[attr-defined]
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            ) as key:
                read = {}
                for name in ("DisplayVersion", "CurrentBuild", "UBR"):
                    with contextlib.suppress(OSError):
                        read[name] = winreg.QueryValueEx(key, name)[0]  # type: ignore[attr-defined]
            lines.append(
                f"build: {read.get('CurrentBuild', '?')}.{read.get('UBR', '?')}, "
                f"{read.get('DisplayVersion', '?')}"
            )
        except (ImportError, OSError) as error:
            lines.append(f"build: non letta dal registro ({type(error).__name__})")
        return lines

    # Lo Smart App Control -----------------------------------------------------------------

    def registry_sac(self) -> int | Failure:
        try:
            import winreg

            with winreg.OpenKey(  # type: ignore[attr-defined]
                winreg.HKEY_LOCAL_MACHINE,  # type: ignore[attr-defined]
                SAC_KEY,
                0,
                winreg.KEY_READ,  # type: ignore[attr-defined]
            ) as key:
                value, _ = winreg.QueryValueEx(key, SAC_VALUE)  # type: ignore[attr-defined]
        except ImportError:
            return Failure("winreg non c'è: questa macchina non è Windows")
        except OSError as error:
            return Failure(f"{type(error).__name__}: {error.strerror or error}")
        if isinstance(value, int):
            return value
        return Failure(f"un valore di un altro tipo ({type(value).__name__})")

    def defender_sac(self) -> str | Failure:
        ran = self.powershell(DEFENDER_SAC)
        if isinstance(ran, Failure):
            return ran
        if ran.code != 0:
            return Failure(f"uscita {ran.code}: {first_line(ran.err)}")
        return defender_from(ran.out)

    # PowerShell e i processi -------------------------------------------------------------

    def shells(self) -> dict[str, Path | None]:
        found: dict[str, Path | None] = {
            "powershell.exe": Path(POWERSHELL) if Path(POWERSHELL).is_file() else None
        }
        programs = env_get(os.environ, "ProgramFiles")
        seven = Path(programs, *PWSH) if programs else None
        if seven is not None and seven.is_file():
            found["pwsh.exe"] = seven
        else:
            elsewhere = shutil.which("pwsh.exe") or shutil.which("pwsh")
            found["pwsh.exe"] = Path(elsewhere) if elsewhere else None
        return found

    def powershell(
        self, script: str, stdin: bytes = b"", *, shell: str = POWERSHELL, timeout: float = 300.0
    ) -> Ran | Failure:
        """``script`` through ``powershell.exe`` started as ELA starts its own: no profile, no
        interaction, the script in ``-EncodedCommand``, and no ``PSModulePath`` (M12.3d)."""
        if not Path(shell).is_file():
            return Failure(f"{Path(shell).name} non c'è al suo percorso")
        try:
            return self.run(
                [shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded(script)],
                env=without_module_path(os.environ),
                stdin=stdin,
                timeout=timeout,
                alone=True,
            )
        except OSError as error:
            return Failure(f"{Path(shell).name} non parte: {error.strerror or error}")

    def processes(self) -> dict[int, Proc] | Failure:
        ran = self.powershell(PROCESSES)
        if isinstance(ran, Failure):
            return ran
        if ran.code != 0:
            return Failure(f"uscita {ran.code}: {first_line(ran.err)}")
        table = processes_from(ran.out)
        return table or Failure("Win32_Process non ha dato una tabella che lo script legge")

    def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        stdin: bytes | None = None,
        interactive: bool = False,
        timeout: float | None = 60.0,
        alone: bool = False,
    ) -> Ran:
        """A program by its path. **What does not start raises** ``OSError`` as the system said it
        — the caller reads it. An interactive one has the terminal: stdin and stderr inherited,
        stdout read. One that overstays, or is interrupted, is ended with its tree — ``alone``, by
        itself: a reading of PowerShell, whose end does not read the processes again."""
        started = time.monotonic()
        process = subprocess.Popen(
            list(argv),
            env=None if env is None else dict(env),
            stdin=None
            if interactive
            else (subprocess.PIPE if stdin is not None else subprocess.DEVNULL),
            stdout=subprocess.PIPE,
            stderr=None if interactive else subprocess.PIPE,
        )
        timed_out = False
        try:
            out, err = process.communicate(
                input=None if interactive else stdin, timeout=None if interactive else timeout
            )
        except subprocess.TimeoutExpired:
            timed_out = True
            self._end(process, "passato il suo tempo", alone=alone)
            out, err = process.communicate()
        except BaseException:
            self._end(process, "interrotto", alone=alone)
            process.wait()
            raise
        return Ran(
            code=-1 if timed_out else process.returncode,
            out=what_it_printed(out),
            err=(err or b"").decode("utf-8", "replace").strip(),
            ms=round((time.monotonic() - started) * 1000),
            timed_out=timed_out,
        )

    def _end(self, process: subprocess.Popen[bytes], why: str, *, alone: bool) -> None:
        """A child that overstays or is interrupted: :meth:`_ended` — its tree by parentage and
        birth, each verified member terminated by itself, then the child on the handle the script
        holds (decision 230 (c)). **A reading of PowerShell** ends by itself, on its handle: its end
        does not read the processes again — and a reading of the closing cannot call itself."""
        if alone:
            with contextlib.suppress(OSError):
                process.kill()
            self._note(f"una lettura di PowerShell, {why}", ["tolta da sola, sulla maniglia"])
            return
        self._note(f"un programma {why}", self._ended(process))

    def end(self, member: Member) -> str | None:
        """``member`` terminated by itself, if the handle says it is still it (decision 230 (b))."""
        return self._windows().act(member, "terminate")

    def end_tree(self, pid: int) -> list[str]:
        """The tree of ``pid`` by parentage and birth, each verified member terminated by itself,
        the last born first: what was left alone, said (decision 230 (c))."""
        table = self.processes()
        if isinstance(table, Failure):
            return [f"i processi non si leggono: {table.said}"]
        members, left_out = tree(pid, table)
        windows = self._windows()
        left = [f"{name}: la nascita non si legge, lasciato fuori" for name in left_out]
        for one in sorted(members, key=lambda member: member.birth, reverse=True):
            why = windows.act(one, "terminate")
            if why is not None:
                left.append(f"{one.name}: {why}")
        return left

    # I file ---------------------------------------------------------------------------------

    def is_file(self, path: Path) -> bool:
        return path.is_file()

    def registry(self) -> tuple[Path, str]:
        """Where Playwright installs its browsers on this PC, as its own code says it:
        ``PLAYWRIGHT_BROWSERS_PATH``, then ``%LOCALAPPDATA%\\ms-playwright``."""
        import playwright

        declared = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
        if declared == "0":
            package = Path(playwright.__file__).parent / "driver" / "package"
            return package / ".local-browsers", "PLAYWRIGHT_BROWSERS_PATH=0: dentro il pacchetto"
        if declared:
            return Path(declared), "da PLAYWRIGHT_BROWSERS_PATH"
        local = os.environ.get("LOCALAPPDATA")
        if local:
            return Path(local) / "ms-playwright", "la cartella di Windows, %LOCALAPPDATA%"
        return Path.home() / "AppData" / "Local" / "ms-playwright", "LOCALAPPDATA non c'è"

    def lock(self) -> list[tuple[str, str]]:
        import playwright

        listed = Path(playwright.__file__).parent / "driver" / "package" / "browsers.json"
        browsers = json.loads(listed.read_text(encoding="utf-8"))["browsers"]
        return [(str(one["name"]), str(one["revision"])) for one in browsers]

    def node(self) -> Path:
        import playwright

        driver = Path(playwright.__file__).parent / "driver"
        return driver / ("node.exe" if os.name == "nt" else "node")

    def pe_files(self, folder: Path) -> list[Path]:
        if not folder.is_dir():
            return []
        return sorted(
            one
            for one in folder.rglob("*")
            if one.suffix.lower() in (".exe", ".dll") and one.is_file()
        )

    def file_facts(self, paths: Sequence[Path]) -> dict[Path, FileFacts] | Failure:
        if not paths:
            return {}
        stdin = "\n".join(str(one) for one in paths).encode("utf-8")
        ran = self.powershell(FILE_FACTS, stdin)
        if isinstance(ran, Failure):
            return ran
        if ran.code != 0:
            return Failure(f"uscita {ran.code}: {first_line(ran.err)}")
        signed = facts_from(ran.out)
        found: dict[Path, FileFacts] = {}
        for one in paths:
            status, subject, version = signed.get(str(one), ("NonLetta", "", ""))
            try:
                size, digest = one.stat().st_size, sha256_of(one)
            except OSError as error:
                size, digest = -1, f"illeggibile ({type(error).__name__})"
            found[one] = FileFacts(size, digest, status, subject, version)
        return found

    # I browser ------------------------------------------------------------------------------

    def _closed(self) -> dict[str, str]:
        """The closed environment of the browser **as root.py:992-997 composes it**: its keys,
        with the values that code gives on this PC — ``PATH`` the POSIX string, as it is."""
        return {
            "PATH": CLOSED_PATH,
            "HOME": str(Path.home()),
            "TMPDIR": tempfile.gettempdir(),
            "LANG": LANGUAGE,
        }

    def _closed_empty(self) -> dict[str, str]:
        """The closed environment with the empty ``PATH`` of answer 238: what part E gives the
        installed Chrome, alone and through the driver (D1 had it alone)."""
        return {**self._closed(), "PATH": ""}

    def _empty(self) -> tuple[PlaywrightBrowser, list[str]]:
        adapter = PlaywrightBrowser(
            asyncio.Event(),
            environment=self._closed(),
            kept=_nothing,
            system=platform.system(),
            closing=BROWSER_CLOSE_GRACE_SECONDS,
        )
        return adapter, self._without_ela_s_kill(adapter)

    def _without_ela_s_kill(self, adapter: PlaywrightBrowser) -> list[str]:
        """**Neither ``_killing`` nor ``_alive`` runs on the PC** (decision 44): if a closing of the
        adapter passes its limit, in place of ELA's kill the script takes the driver's tree away
        **as part C does** (answer 233): the tree by parentage and birth, each verified member
        terminated by itself, the last born first (:meth:`end_tree`); then the driver on the handle
        asyncio holds. The returned list says each time it happened, and the PC what was left."""
        passed: list[str] = []

        async def instead(drivers: Sequence[asyncio.subprocess.Process]) -> tuple[str, ...]:
            passed.append("il limite di chiusura è passato")
            for driver in drivers:
                left: list[str] = []
                try:
                    left = await asyncio.to_thread(self.end_tree, driver.pid)
                finally:
                    with contextlib.suppress(OSError):
                        driver.kill()
                self._note("il limite di chiusura dell'adapter", left)
                await _within(driver.wait, 10.0)
            return ()

        adapter._killing = instead  # type: ignore[method-assign]
        return passed

    def _shell_options(self, *, whole: bool) -> dict[str, Any]:
        options = PlaywrightBrowser(
            asyncio.Event(),
            environment=self._closed(),
            kept=_nothing,
            system=platform.system(),
            closing=BROWSER_CLOSE_GRACE_SECONDS,
        )._launch()
        if whole:
            options["env"] = dict(os.environ)
        return options

    def _profile_options(
        self, folder: Path, *, window: bool, whole: bool, chrome: Path | None = None
    ) -> dict[str, Any]:
        """The options and the arguments of the adapter of the profile, from its code: Chrome for
        Testing, ``LAUNCH_ARGUMENTS``, the folder of the crashes, ``chromium_sandbox``. With
        ``chrome`` — part E —, **the installed Chrome by its path**, never by ``channel`` (the rule
        of E), and the closed environment with the empty ``PATH``."""
        options = AccountChrome(
            asyncio.Event(),
            environment=self._closed() if chrome is None else self._closed_empty(),
            kept=_nothing,
            system=platform.system(),
            profile=folder,
            shown=lambda: window,
            closing=BROWSER_CLOSE_GRACE_SECONDS,
        )._launch()
        if chrome is not None:
            options.pop("channel", None)
            options["executable_path"] = str(chrome)
        if whole:
            options["env"] = dict(os.environ)
        return options

    def _empty_options(self, chrome: Path) -> dict[str, Any]:
        """E2 without an account, and E6: the options of the empty adapter, from its code, with the
        installed Chrome by its path and **the sandbox on** — the SPEC's proposal for S1 on the PC —
        and the closed environment with the empty ``PATH``. The folder is the one the driver makes
        by itself, under the ``TEMP`` the script gives that driver (:meth:`_driver`)."""
        options: dict[str, Any] = PlaywrightBrowser(
            asyncio.Event(),
            environment=self._closed_empty(),
            kept=_nothing,
            system=platform.system(),
            closing=BROWSER_CLOSE_GRACE_SECONDS,
        )._launch()
        options["executable_path"] = str(chrome)
        options["chromium_sandbox"] = True
        return options

    async def _launched(
        self, playwright: Any, kind: str, folder: Path, how: str
    ) -> tuple[Any, Any]:
        whole = how == "intero"
        if kind == "shell":
            browser = await playwright.chromium.launch(**self._shell_options(whole=whole))
            return browser, await browser.new_context()
        options = self._profile_options(folder, window=False, whole=whole)
        return None, await playwright.chromium.launch_persistent_context(str(folder), **options)

    async def _down(self, manager: Any, playwright: Any) -> None:
        """The driver stopped within its time, and its tree taken away if it is still there."""
        await _within(playwright.stop, CLOSE_WITHIN)
        process = _process_of(manager)
        if process is not None and process.returncode is None:
            self._note(
                "la chiusura del driver", await asyncio.to_thread(self.end_tree, process.pid)
            )

    @contextlib.asynccontextmanager
    async def _driver(self, temp: Path | None = None) -> AsyncIterator[tuple[Any, Any]]:
        """A driver of the script's — with ``temp``, its ``TEMP`` and ``TMP`` there, so that the
        folder it makes for a browser by itself is a folder of the script (decision 267 (b))."""
        from playwright.async_api import async_playwright

        manager = async_playwright()
        with temporary_in(temp):
            playwright = await manager.start()
        try:
            yield manager, playwright
        finally:
            await self._down(manager, playwright)

    def adapters_installed(self, registry: Path) -> tuple[str, str, str]:
        async def asked(adapter: Any) -> str:
            try:
                return str(await adapter.installed())
            except Exception as error:  # noqa: BLE001 — the type is the answer
                return type(error).__name__

        async def work() -> tuple[str, str, str]:
            profile = AccountChrome(
                asyncio.Event(),
                environment=self._closed(),
                kept=_nothing,
                system=platform.system(),
                profile=None,
                shown=lambda: False,
                closing=BROWSER_CLOSE_GRACE_SECONDS,
            )
            empty, _ = self._empty()
            first = await asked(profile)
            with variable("PLAYWRIGHT_BROWSERS_PATH", None):
                second = await asked(empty)
            with variable("PLAYWRIGHT_BROWSERS_PATH", str(registry)):
                third = await asked(empty)
            return first, second, third

        return asyncio.run(work())

    def adapter_title(self, url: str) -> Attempt:
        async def work() -> str:
            adapter, _ = self._empty()
            opened = await adapter.open(url, _anything, NEVER)
            try:
                return await adapter.title(opened.page)
            finally:
                await adapter.close(opened.page)

        return attempted(work)

    def shell_title(self, url: str, *, whole: bool) -> Attempt:
        async def work() -> str:
            async with self._driver() as (_, playwright):
                browser = await playwright.chromium.launch(**self._shell_options(whole=whole))
                try:
                    page = await (await browser.new_context()).new_page()
                    await page.goto(url, timeout=NAVIGATION_MS)
                    return str(await page.title())
                finally:
                    await _within(browser.close, CLOSE_WITHIN)

        return attempted(work)

    def cft_title(self, url: str, folder: Path, *, window: bool, whole: bool) -> Attempt:
        async def work() -> str:
            options = self._profile_options(folder, window=window, whole=whole)
            async with self._driver() as (_, playwright):
                context = await playwright.chromium.launch_persistent_context(
                    str(folder), **options
                )
                try:
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(url, timeout=NAVIGATION_MS)
                    return str(await page.title())
                finally:
                    await _within(context.close, CLOSE_WITHIN)

        return attempted(work)

    def cookie_twice(self, origin: str, folder: Path, *, whole: bool) -> Cookie:
        async def work() -> Cookie:
            options = self._profile_options(folder, window=False, whole=whole)
            async with self._driver() as (_, playwright):
                context = await playwright.chromium.launch_persistent_context(
                    str(folder), **options
                )
                try:
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(origin + "/cookie", timeout=NAVIGATION_MS)
                    running = names_in(folder)
                finally:
                    await _within(context.close, CLOSE_WITHIN)
            after = names_in(folder)
            async with self._driver() as (_, playwright):
                context = await playwright.chromium.launch_persistent_context(
                    str(folder), **options
                )
                try:
                    cookies = await context.cookies(origin)
                finally:
                    await _within(context.close, CLOSE_WITHIN)
            found = any(one.get("name") == COOKIE for one in cookies)
            return Cookie(found, running, after)

        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            return Cookie(None, error=Attempt(None, type(error).__name__, first_line(str(error))))

    def folder_check(self, folder: Path) -> tuple[str, str]:
        """The bits of ``st_mode``, and what the check of the folder of the adapter of the profile
        (``account.py:925-934``) says of it — run, not copied."""
        mode = f"{stat.S_IMODE(folder.stat().st_mode):04o}"
        adapter = AccountChrome(
            asyncio.Event(),
            environment=self._closed(),
            kept=_nothing,
            system=platform.system(),
            profile=folder,
            shown=lambda: False,
            closing=BROWSER_CLOSE_GRACE_SECONDS,
        )
        try:
            adapter._checked(folder)
        except Exception as error:  # noqa: BLE001 — what it raises is the answer
            return mode, f"{type(error).__name__}: {first_line(str(error))}"
        return mode, "accetta"

    def sddl(self, folder: Path) -> str | Failure:
        ran = self.powershell(READ_SDDL, str(folder).encode("utf-8"))
        if isinstance(ran, Failure):
            return ran
        if ran.code != 0:
            return Failure(f"uscita {ran.code}: {first_line(ran.err)}")
        return sddl_from(ran.out)

    def closings(self, kind: str, url: str, folder: Path, *, how: str) -> Closings:
        async def with_the_adapter() -> Closings:
            adapter, passed = self._empty()
            seconds: list[float] = []
            for _ in range(TIMES):
                opened = await adapter.open(url, _anything, NEVER)
                await adapter.title(opened.page)
                started = time.monotonic()
                await adapter.close(opened.page)
                seconds.append(time.monotonic() - started)
            return Closings(tuple(seconds), limit=len(passed))

        async def with_its_options() -> Closings:
            from playwright.async_api import async_playwright

            seconds: list[float] = []
            for _ in range(TIMES):
                manager = async_playwright()
                playwright = await manager.start()
                try:
                    browser, context = await self._launched(playwright, kind, folder, how)
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(url, timeout=NAVIGATION_MS)
                    await page.title()
                    started = time.monotonic()
                    await context.close()
                    if browser is not None:
                        await browser.close()
                    await playwright.stop()
                    seconds.append(time.monotonic() - started)
                finally:
                    await self._down(manager, playwright)
            return Closings(tuple(seconds))

        work = with_the_adapter if kind == "shell" and how == "adapter" else with_its_options
        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            return Closings(error=f"{type(error).__name__}: {first_line(str(error))}")

    def orphans(self, kind: str, url: str, folder: Path, *, how: str) -> Orphans:
        """A5 (ii), the row of decision 44: the tree of the driver by parentage and birth, with
        the page open; **the driver alone terminated**, as a verified member; at least
        ``GONE_SECONDS`` after, what is left of that tree; then the script's own cleanup, each
        verified member terminated by itself, and what is left after it — :func:`hang_and_end`
        without the hanging, as «C4 appeso, il driver solo» on a sound browser (answer 233)."""

        async def work() -> Orphans:
            from playwright.async_api import async_playwright

            manager = async_playwright()
            playwright = await manager.start()
            try:
                _, context = await self._launched(playwright, kind, folder, how)
                page = context.pages[0] if context.pages else await context.new_page()
                await page.goto(url, timeout=NAVIGATION_MS)
                driver = _process_of(manager)
                if driver is None:
                    return Orphans(
                        error="il processo del driver non si legge dove Playwright lo tiene"
                    )
                table = await asyncio.to_thread(self.processes)
                if isinstance(table, Failure):
                    return Orphans(error=f"i processi non si leggono: {table.said}")
                found, left_out = tree(driver.pid, table)
                if not found:
                    return Orphans(error="la nascita del driver non si legge: nessun albero")
                windows, head = self._windows(), found[0]
                killed = await asyncio.to_thread(
                    self._hang_and_end,
                    found,
                    lambda: windows.act(head, "terminate"),
                    left_out,
                    hang=False,
                )
                return Orphans(
                    killed.tree,
                    killed.left,
                    killed.remaining,
                    left_out=killed.left_out,
                    alone=killed.alone,
                    refused=killed.refused,
                    unread_after=killed.unread_after,
                    unread_final=killed.unread_final,
                )
            finally:
                await self._down(manager, playwright)

        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            return Orphans(error=f"{type(error).__name__}: {first_line(str(error))}")

    # La parte C ---------------------------------------------------------------------------------

    def _windows(self) -> Windows:
        if self._win is None:
            self._win = Windows()
        return self._win

    def _typed(self) -> dict[int, Proc] | Failure:
        ran = self.powershell(PROCESS_TYPES)
        if isinstance(ran, Failure):
            return ran
        if ran.code != 0:
            return Failure(f"uscita {ran.code}: {first_line(ran.err)}")
        return typed_from(ran.out) or Failure(
            "Win32_Process non ha dato una tabella che lo script legge"
        )

    def _seen(
        self, driver: int, whose: str = "del driver"
    ) -> tuple[tuple[Seen, ...], tuple[str, ...]] | Failure:
        """The tree of the driver — or of the window of D1 — by parentage and birth, with each
        token; and what was left out."""
        table = self._typed()
        if isinstance(table, Failure):
            return table
        windows = self._windows()
        seen, left_out = tree_of(driver, table)
        if not seen:
            return Failure(f"la nascita {whose} non si legge: nessun albero")
        return tuple(
            Seen(one.pid, one.name, one.kind, one.sub, windows.token(one.pid), one.birth)
            for one in seen
        ), tuple(left_out)

    @contextlib.asynccontextmanager
    async def _driver_logged(
        self, log: Path, temp: Path | None = None
    ) -> AsyncIterator[tuple[Any, Any]]:
        """A driver whose stderr goes to ``log``, with ``DEBUG=pw:browser``: what the browser
        writes on its own stderr, as the driver logs it. Only the driver's logging changes — and,
        with ``temp``, its ``TEMP`` and ``TMP``, as :meth:`_driver`."""
        from playwright.async_api import async_playwright

        manager = async_playwright()
        with (
            log.open("w", encoding="utf-8") as sink,
            variable("DEBUG", "pw:browser"),
            temporary_in(temp),
        ):
            before = sys.stderr
            sys.stderr = sink
            try:
                playwright = await manager.start()
            finally:
                sys.stderr = before
        try:
            yield manager, playwright
        finally:
            await self._down(manager, playwright)

    async def _sandbox_page(self, context: Any) -> tuple[str, ...] | Failure:
        try:
            page = await context.new_page()
            await page.goto(SANDBOX_PAGE, timeout=NAVIGATION_MS)
            text = ""
            started = time.monotonic()
            while time.monotonic() - started < PAGE_SECONDS:
                text = str(await page.evaluate("document.body ? document.body.innerText : ''"))
                if RENDERER in text.lower():
                    break
                await asyncio.sleep(0.5)
            lines = [line.strip()[:300] for line in text.splitlines() if line.strip()]
            return tuple(lines[:PAGE_LINES]) or Failure("la pagina è vuota")
        except Exception as error:  # noqa: BLE001 — what the browser raises is the answer
            return Failure(f"{type(error).__name__}: {first_line(str(error))}")

    def sandboxed(
        self,
        url: str,
        folder: Path,
        *,
        window: bool,
        chrome: Path | None = None,
        empty: bool = False,
    ) -> Sandboxed:
        """C1 — and E2, with ``chrome``: the installed Chrome by its path, with the profile's
        options on ``folder``, or, ``empty``, with the empty adapter's and the sandbox on, on the
        folder the driver makes under ``folder``; and the line of its command, as the driver logged
        it."""
        log = folder.with_name(f"{folder.name}-{'stderr' if chrome is None else 'driver'}.txt")
        temp = None if chrome is None else _temporary_beside(folder)

        async def work() -> Sandboxed:
            browser: Any = None
            async with self._driver_logged(log, temp) as (manager, playwright):
                if chrome is not None and empty:
                    browser = await playwright.chromium.launch(**self._empty_options(chrome))
                    context = await browser.new_context()
                else:
                    options = self._profile_options(
                        folder, window=window, whole=False, chrome=chrome
                    )
                    context = await playwright.chromium.launch_persistent_context(
                        str(folder), **options
                    )
                try:
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(url, timeout=NAVIGATION_MS)
                    title = str(await page.title())
                    driver = _process_of(manager)
                    found = (
                        await asyncio.to_thread(self._seen, driver.pid)
                        if driver
                        else Failure("il processo del driver non si legge")
                    )
                    text = await self._sandbox_page(context)
                finally:
                    await _within(context.close, CLOSE_WITHIN)
                    if browser is not None:
                        await _within(browser.close, CLOSE_WITHIN)
            command = launching(
                log, {folder: "<cartella>", **({temp: "<cartella>"} if temp else {})}
            )
            if isinstance(found, Failure):
                return Sandboxed(
                    Attempt(title), (), text, browser_lines(log), unread=found.said, command=command
                )
            seen, left_out = found
            return Sandboxed(
                Attempt(title), seen, text, browser_lines(log), left_out, command=command
            )

        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            return Sandboxed(
                Attempt(None, type(error).__name__, first_line(str(error))), log=browser_lines(log)
            )

    def alone(self, cft: Path, folder: Path) -> Alone:
        argv = [str(cft), "--headless", "--dump-dom", f"--user-data-dir={folder}", "about:blank"]
        log = folder.with_name(f"{folder.name}-stderr.txt")
        seen: dict[int, Seen] = {}
        out: set[str] = set()
        with log.open("wb") as sink:
            try:
                process = subprocess.Popen(
                    argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=sink
                )
            except OSError as error:
                number = getattr(error, "winerror", None) or error.errno
                return Alone(Launched(False, error=number, sentence=str(error.strerror or error)))
            started, ended = time.monotonic(), False
            try:
                while time.monotonic() - started < ALONE_SECONDS:
                    if process.poll() is not None:
                        ended = True
                        break
                    table = self._typed()
                    if not isinstance(table, Failure):
                        members, left_out = tree_of(process.pid, table)
                        seen.update((one.pid, one) for one in members)
                        out.update(left_out)
                    time.sleep(1.0)
            finally:
                left = [] if ended else self._ended(process)
                with contextlib.suppress(subprocess.TimeoutExpired):
                    process.wait(10.0)
        text = log.read_text(encoding="utf-8", errors="replace")
        lines = tuple(line for line in text.splitlines() if SANDBOX_SAID in line)
        first = first_line(text, 120)
        code = process.returncode if ended else -1
        return Alone(
            Launched(True, code, first, timed_out=not ended),
            lines,
            tuple(seen.values()),
            ended,
            tuple(left),
            tuple(sorted(out)),
        )

    def _ended(self, process: subprocess.Popen[bytes]) -> list[str]:
        """A child of the script's that overstays: its tree by parentage and birth, each verified
        member terminated by itself (decision 230 (c)); then the child itself on the handle the
        script holds, in case its tree could not be read."""
        try:
            return self.end_tree(process.pid)
        finally:
            with contextlib.suppress(OSError):
                process.kill()

    def _window(self, cft: Path, folder: Path, *, installed: bool = False) -> Launched:
        """The binary launched as the window of the login by hand is: its closed list of arguments,
        the folder, the folder of the crashes, no address, the closed environment — with the empty
        ``PATH`` for the installed Chrome (E3), whose arguments :func:`window_argv` builds."""
        argv = (
            window_argv(cft, folder, breakpad=True)
            if installed
            else [str(cft), f"--user-data-dir={folder}", reports_in(folder), *WINDOW_ARGUMENTS]
        )
        try:
            process = subprocess.Popen(
                argv,
                env=self._closed_empty() if installed else self._closed(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as error:
            number = getattr(error, "winerror", None) or error.errno
            return Launched(False, error=number, sentence=str(error.strerror or error))
        try:
            process.wait(WINDOW_SECONDS)
            return Launched(True, process.returncode)
        except subprocess.TimeoutExpired:
            self._note("la finestra del login", self._ended(process))
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(10.0)
            return Launched(True, -1, timed_out=True)

    def held(self, url: str, folder: Path, cft: Path, *, installed: bool = False) -> Held:
        """C3 — and E3, ``installed``: ``cft`` is then the installed Chrome, launched by its path
        through the driver and alone as the window."""
        windows = self._windows()
        chrome = cft if installed else None
        lock = folder / "lockfile"

        def opened() -> str:
            try:
                with lock.open("rb"):
                    return "aperto"
            except OSError as error:
                return f"errore {getattr(error, 'winerror', None) or error.errno}"

        async def second(options: dict[str, Any]) -> Attempt:
            async def work() -> str:
                async with self._driver() as (_, playwright):
                    context = await playwright.chromium.launch_persistent_context(
                        str(folder), **options
                    )
                    try:
                        page = context.pages[0] if context.pages else await context.new_page()
                        await page.goto(url, timeout=NAVIGATION_MS)
                        return str(await page.title())
                    finally:
                        await _within(context.close, CLOSE_WITHIN)

            try:
                return Attempt(title=await asyncio.wait_for(work(), HELD_SECONDS))
            except Exception as error:  # noqa: BLE001 — what a second launch raises is the answer
                return Attempt(None, type(error).__name__, first_line(str(error)))

        def alive(member: Member | None) -> bool | None:
            """Whether the main process is still there — by number, name and birth —; ``None``
            when it is not known or the processes are not read."""
            table = self.processes()
            if member is None or isinstance(table, Failure):
                return None
            return bool(still([member], table))

        async def work() -> Held:
            options = self._profile_options(folder, window=False, whole=False, chrome=chrome)
            async with self._driver() as (manager, playwright):
                context = await playwright.chromium.launch_persistent_context(
                    str(folder), **options
                )
                try:
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(url, timeout=NAVIGATION_MS)
                    title = str(await page.title())
                    driver = _process_of(manager)
                    table = await asyncio.to_thread(self._typed)
                    seen, left_out = (
                        tree_of(driver.pid, table)
                        if driver and not isinstance(table, Failure)
                        else ([], [])
                    )
                    main = main_of(seen)
                    pid = main.pid if main else None
                    member = (
                        Member(main.pid, main.name, main.birth)
                        if main is not None and main.birth is not None
                        else None
                    )
                    running = names_in(folder)
                    said = opened()
                    holders = await asyncio.to_thread(windows.holders, lock)
                    pages = len(context.pages)
                    started = time.monotonic()
                    other = await second(options)
                    seconds = time.monotonic() - started
                    after_second = len(context.pages)
                    alive_second = await asyncio.to_thread(alive, member)
                    window = await asyncio.to_thread(
                        functools.partial(self._window, cft, folder, installed=installed)
                    )
                    await asyncio.sleep(1.0)
                    after_window = len(context.pages)
                    alive_window = await asyncio.to_thread(alive, member)
                finally:
                    await _within(context.close, CLOSE_WITHIN)
            return Held(
                Attempt(title),
                pid,
                running,
                said,
                holders,
                other,
                seconds,
                pages,
                after_second,
                alive_second,
                window,
                after_window,
                alive_window,
                names_in(folder),
                windows.holders(lock),
                tuple(left_out),
            )

        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            return Held(Attempt(None, type(error).__name__, first_line(str(error))))

    def in_a_job(self, url: str, folder: Path, *, chrome: Path | None = None) -> InJob:
        windows = self._windows()
        itself = windows.in_any_job(os.getpid())
        job = windows.job()
        if isinstance(job, Failure):
            return InJob(itself, Attempt(None), refused=job.said)

        async def work() -> InJob:
            from playwright.async_api import async_playwright

            manager = async_playwright()
            playwright = await manager.start()
            try:
                driver = _process_of(manager)
                if driver is None:
                    return InJob(itself, Attempt(None), error="il processo del driver non si legge")
                problem = windows.assign(job, driver.pid)
                if problem is not None:
                    return InJob(itself, Attempt(None), refused=problem.said)
                options = self._profile_options(folder, window=False, whole=False, chrome=chrome)
                context = await playwright.chromium.launch_persistent_context(
                    str(folder), **options
                )
                try:
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(url, timeout=NAVIGATION_MS)
                    title = str(await page.title())
                    table = await asyncio.to_thread(self._typed)
                    if isinstance(table, Failure):
                        return InJob(itself, Attempt(title), error=table.said)
                    seen, left_out = tree_of(driver.pid, table)
                    members = tuple((one.name, windows.contains(job, one.pid)) for one in seen)
                finally:
                    await _within(context.close, CLOSE_WITHIN)
                return InJob(itself, Attempt(title), members, left_out=tuple(left_out))
            finally:
                await self._down(manager, playwright)

        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            return InJob(itself, Attempt(None, type(error).__name__, first_line(str(error))))
        finally:
            windows.end_job(job)
            windows.close(job)

    def _hang_and_end(
        self,
        members: Sequence[Member],
        end: Callable[[], str | None],
        left_out: Sequence[str],
        *,
        hang: bool = True,
    ) -> Killed:
        """:func:`hang_and_end` on this PC: the acts through :meth:`Windows.act`, verified."""
        killed = hang_and_end(
            members, end, actor=self._windows(), read=self.processes, wait=time.sleep, hang=hang
        )
        return dataclasses.replace(killed, left_out=tuple(left_out))

    def hung(self, url: str, folder: Path, *, how: str, chrome: Path | None = None) -> Killed:
        if how == "holder":
            return self._holder_died(url, folder, chrome)
        windows = self._windows()
        job = windows.job() if how == "job" else None
        if isinstance(job, Failure):
            return Killed(error=job.said)

        async def work() -> Killed:
            from playwright.async_api import async_playwright

            manager = async_playwright()
            playwright = await manager.start()
            try:
                driver = _process_of(manager)
                if driver is None:
                    return Killed(error="il processo del driver non si legge")
                if job is not None:
                    problem = windows.assign(job, driver.pid)
                    if problem is not None:
                        return Killed(error=problem.said)
                options = self._profile_options(folder, window=False, whole=False, chrome=chrome)
                context = await playwright.chromium.launch_persistent_context(
                    str(folder), **options
                )
                page = context.pages[0] if context.pages else await context.new_page()
                await page.goto(url, timeout=NAVIGATION_MS)
                table = await asyncio.to_thread(self.processes)
                if isinstance(table, Failure):
                    return Killed(error=f"i processi non si leggono: {table.said}")
                members, left_out = tree(driver.pid, table)
                if not members:
                    return Killed(error="la nascita del driver non si legge: nessun albero")
                head = members[0]
                end = (
                    (lambda: refused_by(windows.end_job(job)))
                    if job is not None
                    else (lambda: windows.act(head, "terminate"))
                )
                return await asyncio.to_thread(self._hang_and_end, members, end, left_out)
            finally:
                await self._down(manager, playwright)

        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            return Killed(error=f"{type(error).__name__}: {first_line(str(error))}")
        finally:
            if job is not None:
                windows.close(job)

    def _holder_died(self, url: str, folder: Path, chrome: Path | None = None) -> Killed:
        """«C4 chi tiene il job muore»: the fake node is a child of the script running
        :func:`holder`; the script ends **its interpreter** — the number it said of itself, not the
        launcher of the venv (ADR 0040 §5) — with ``TerminateProcess``, as a window closed with
        the X; only if it and its driver are in the script's tree (:func:`the_holder`)."""
        windows = self._windows()
        options = self._profile_options(folder, window=False, whole=False, chrome=chrome)
        asked = {"folder": str(folder), "options": options, "url": url}
        log = folder.with_name(f"{folder.name}-nodo-stderr.txt")
        child, said = holder_started(asked, log)
        try:
            if isinstance(said, str):
                return Killed(error=said)
            went = holder_went(child, log)
            if isinstance(went, str):
                return Killed(error=went)
            table = self.processes()
            if isinstance(table, Failure):
                return Killed(error=f"i processi non si leggono: {table.said}")
            found = the_holder({"pid": said["pid"], "driver": went["driver"]}, table, self.pid())
            if isinstance(found, str):
                return Killed(error=found)
            members, left_out, holder = found
            return self._hang_and_end(members, lambda: windows.act(holder, "terminate"), left_out)
        finally:
            if child.poll() is None:
                self._note("il nodo finto", self._ended(child))
            with contextlib.suppress(subprocess.TimeoutExpired):
                child.wait(10.0)

    def window_alone(
        self,
        cft: Path,
        folder: Path,
        pages: Pages,
        *,
        extra: Mapping[str, str] | None = None,
        look: bool = False,
    ) -> Window:
        """D1 (decision 246): the binary launched as ``AccountChrome._launched`` launches the window
        of the login by hand — the folder, where the reports of a crash go, ``WINDOW_ARGUMENTS``,
        the preferences of the profile as ``_prepared`` writes them, and the closed environment
        with the empty ``PATH`` of answer 238 —, on a folder of the script nobody holds. **What
        differs from the product's launch, and only that**: the address, a page of the script on
        ``127.0.0.1``, so that the measure knows the window drew; and the stderr, in a file of the
        script. Then the readings, the close member by member, and a reading that verifies it.

        **E1** (decision 270) is the same launch with the installed Chrome: ``extra`` are the
        variables of its second step, added to the closed environment; ``look`` reads too, while it
        is up, the title of its window as the system says it and who holds ``lockfile``. Each launch
        asks a page of its own — the one of the folder's name —, so that a step is not drawn by the
        one before."""
        folder.joinpath(PREFERENCES_FILE[0]).mkdir(mode=PROFILE_MODE)
        folder.joinpath(*PREFERENCES_FILE).write_text(
            json.dumps(with_preferences({})), encoding="utf-8"
        )
        page = D1_PAGE if not look else f"{E1_PAGE}-{folder.name}"
        drawn_at = page + DRAWN
        argv = window_argv(cft, folder, pages.url(page), breakpad=look)
        log = folder.with_name(f"{folder.name}-stderr.txt")
        with log.open("wb") as sink:
            try:
                process = subprocess.Popen(
                    argv,
                    env={**self._closed_empty(), **(extra or {})},
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=sink,
                )
            except OSError as error:
                number = getattr(error, "winerror", None) or error.errno
                return Window(Launched(False, error=number, sentence=str(error.strerror or error)))
        found: tuple[tuple[Seen, ...], tuple[str, ...]] | Failure = Failure("non letto")
        stayed, seconds = False, 0.0
        closed: Killed | None = None
        title: tuple[str, ...] | Failure | None = None
        holders: tuple[tuple[int, str], ...] | Failure | None = None
        try:
            started = time.monotonic()
            while time.monotonic() - started < WINDOW_SECONDS and process.poll() is None:
                if drawn_at in pages.requests:
                    break
                time.sleep(0.5)
            if process.poll() is None:
                time.sleep(SETTLE_SECONDS)
            found = self._seen(process.pid, "della finestra")
            if look:
                pids = [process.pid] if isinstance(found, Failure) else [o.pid for o in found[0]]
                title = self._windows().titles(pids)
                holders = self._windows().holders(folder / "lockfile")
            stayed = process.poll() is None
            seconds = round(time.monotonic() - started, 1)
        finally:
            seen = () if isinstance(found, Failure) else found[0]
            closed = self._closed_tree(process, seen)
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(10.0)
        text = log.read_text(encoding="utf-8", errors="replace")
        return Window(
            Launched(True, None if stayed else process.returncode, first_line(text, 120)),
            stayed=stayed,
            seconds=seconds,
            navigated=page in pages.requests,
            drawn=drawn_at in pages.requests,
            tree=() if isinstance(found, Failure) else found[0],
            left_out=() if isinstance(found, Failure) else found[1],
            unread=found.said if isinstance(found, Failure) else "",
            lines=tuple(line for line in text.splitlines() if SANDBOX_SAID in line),
            closed=closed,
            title=title,
            holders=holders,
        )

    def foreign_chrome(self) -> bool | Failure:
        """E5: whether a ``chrome.exe`` that is not in the script's tree, by parentage and birth,
        is running — **yes or no, and nothing else**: never its number, its path or its command
        line, and nothing is done to it (decision 270)."""
        table = self.processes()
        if isinstance(table, Failure):
            return table
        members, _ = tree(self.pid(), table)
        if not members:
            return Failure("lo script non è nella tabella dei processi con la sua nascita")
        own = {one.pid for one in members}
        return any(row.name.lower() == CFT_EXE and pid not in own for pid, row in table.items())

    def timed(
        self, pages: Pages, path: str, folder: Path, *, chrome: Path, profile: bool
    ) -> float | Failure:
        """E6, one opening as the adapter opens: a new driver, the installed Chrome with the
        adapter's options — the profile's on ``folder``, or the empty one's —, a page, and the
        navigation to ``path`` of the script's server; the seconds from the start of the driver to
        the arrival of the request, on the script's monotonic clock."""
        temp = _temporary_beside(folder)

        async def work() -> float | Failure:
            started = time.monotonic()
            browser: Any = None
            async with self._driver(temp) as (_, playwright):
                if profile:
                    options = self._profile_options(
                        folder, window=False, whole=False, chrome=chrome
                    )
                    context = await playwright.chromium.launch_persistent_context(
                        str(folder), **options
                    )
                else:
                    browser = await playwright.chromium.launch(**self._empty_options(chrome))
                    context = await browser.new_context()
                try:
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(pages.url(path), timeout=NAVIGATION_MS)
                finally:
                    await _within(context.close, CLOSE_WITHIN)
                    if browser is not None:
                        await _within(browser.close, CLOSE_WITHIN)
            arrived = pages.arrived.get(path)
            if arrived is None:
                return Failure("la richiesta della navigazione non è arrivata")
            return round(arrived - started, 3)

        try:
            return asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — what the browser raises is the answer
            return Failure(f"{type(error).__name__}: {first_line(str(error))}")

    def window_first(
        self, chrome: Path, folder: Path, pages: Pages, extra: Mapping[str, str]
    ) -> WindowFirst:
        """«E3 la finestra prima» (decision 284): the installed Chrome launched alone as the window
        of the login, on a free folder of the script, with a page of the script; who holds
        ``lockfile`` once it drew; then, with the window still up, a launch through the driver on
        the same folder; a second after, whether the window is still up and who holds ``lockfile``;
        then the window closed member by member, and verified.

        **With the environment of the step of E1 that passed** — the closed one with the empty
        ``PATH``, and ``extra`` (decision 300 (d)): at ``248e0d0`` it was step (i)'s, the one E1
        showed not to draw (E:22–:23), and the row was SALTATO (E:277)."""
        folder.joinpath(PREFERENCES_FILE[0]).mkdir(mode=PROFILE_MODE)
        folder.joinpath(*PREFERENCES_FILE).write_text(
            json.dumps(with_preferences({})), encoding="utf-8"
        )
        page = f"{E1_PAGE}-{folder.name}"
        windows = self._windows()
        try:
            process = subprocess.Popen(
                window_argv(chrome, folder, pages.url(page), breakpad=True),
                env={**self._closed_empty(), **extra},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as error:
            number = getattr(error, "winerror", None) or error.errno
            return WindowFirst(Launched(False, error=number, sentence=str(error.strerror or error)))
        options = self._profile_options(folder, window=False, whole=False, chrome=chrome)

        async def second() -> Attempt:
            async def work() -> str:
                async with self._driver() as (_, playwright):
                    context = await playwright.chromium.launch_persistent_context(
                        str(folder), **options
                    )
                    try:
                        page_of = context.pages[0] if context.pages else await context.new_page()
                        await page_of.goto(pages.url("/"), timeout=NAVIGATION_MS)
                        return str(await page_of.title())
                    finally:
                        await _within(context.close, CLOSE_WITHIN)

            try:
                return Attempt(title=await asyncio.wait_for(work(), HELD_SECONDS))
            except Exception as error:  # noqa: BLE001 — what a second launch raises is the answer
                return Attempt(None, type(error).__name__, first_line(str(error)))

        lock = folder / "lockfile"
        found = WindowFirst(Launched(True, None), pid=process.pid)
        try:
            started = time.monotonic()
            while time.monotonic() - started < WINDOW_SECONDS and process.poll() is None:
                if page + DRAWN in pages.requests:
                    break
                time.sleep(0.5)
            drawn = page + DRAWN in pages.requests
            if process.poll() is not None:
                found = WindowFirst(
                    Launched(True, process.returncode), pid=process.pid, drawn=drawn
                )
            elif not drawn:
                found = WindowFirst(Launched(True, None), pid=process.pid)
            else:
                before = windows.holders(lock)
                begun = time.monotonic()
                other = asyncio.run(second())
                seconds = round(time.monotonic() - begun, 1)
                time.sleep(1.0)
                alive = process.poll() is None
                found = WindowFirst(
                    Launched(True, None),
                    pid=process.pid,
                    drawn=True,
                    holders_before=before,
                    second=other,
                    seconds=seconds,
                    alive_after=alive,
                    holders_after=windows.holders(lock),
                )
        finally:
            closed = self._closed_tree(process, ())
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(10.0)
        return dataclasses.replace(found, closed=closed)

    def s1_together(self, chrome: Path, folder: Path, pages: Pages) -> Together:
        """«E7 S1 tutto insieme» (decision 283): S1's configuration in one launch — a driver with
        ``TEMP`` in a folder of the script, a job of the script with no exit, the driver in before
        the browser, ``launch`` with the empty adapter's options, the installed Chrome and the
        sandbox —; the page, the tree with each process's place in the job and its token; then the
        job closed on a healthy browser, what is left, and the browser's temporary folder."""
        windows = self._windows()
        temp = _temporary_beside(folder)
        job = windows.job()
        if isinstance(job, Failure):
            return Together(Attempt(None), refused=job.said)

        async def work() -> Together:
            from playwright.async_api import async_playwright

            manager = async_playwright()
            with temporary_in(temp):
                playwright = await manager.start()
            try:
                driver = _process_of(manager)
                if driver is None:
                    return Together(Attempt(None), refused="il processo del driver non si legge")
                problem = windows.assign(job, driver.pid)
                if problem is not None:
                    return Together(Attempt(None), refused=problem.said)
                try:
                    browser = await playwright.chromium.launch(**self._empty_options(chrome))
                except Exception as error:  # noqa: BLE001 — a launch that fails is the answer
                    return Together(Attempt(None, type(error).__name__, first_line(str(error))))
                launched.append(True)
                try:
                    context = await browser.new_context()
                    page = await context.new_page()
                    await page.goto(pages.url("/"), timeout=NAVIGATION_MS)
                    attempt = Attempt(str(await page.title()))
                except Exception as error:  # noqa: BLE001 — a browser that does not read is the answer
                    attempt = Attempt(None, type(error).__name__, first_line(str(error)))
                found = await asyncio.to_thread(self._seen, driver.pid)
                if isinstance(found, Failure):
                    return Together(attempt, error=found.said, launched=True)
                seen, left_out = found
                members = tuple((one.name, windows.contains(job, one.pid)) for one in seen)
                verified = [
                    Member(one.pid, one.name, one.birth) for one in seen if one.birth is not None
                ]
                killed = await asyncio.to_thread(
                    self._hang_and_end,
                    verified,
                    lambda: refused_by(windows.end_job(job)),
                    left_out,
                    hang=False,
                )
                return Together(attempt, members, tuple(seen), killed, launched=True)
            finally:
                await self._down(manager, playwright)

        launched: list[bool] = []
        try:
            together = asyncio.run(work())
        except Exception as error:  # noqa: BLE001 — whatever a browser raises is the answer
            said = f"{type(error).__name__}: {first_line(str(error))}"
            together = Together(
                Attempt(None, type(error).__name__, first_line(str(error))),
                error=f"lo script si è fermato — {said}",
                launched=bool(launched),
            )
        finally:
            windows.close(job)
        made = tuple(sorted(one.name for one in temp.glob("playwright_chromiumdev_profile-*")))
        gone = all(removed(temp / name) for name in made) if made else None
        return dataclasses.replace(together, temporary=made, removed=gone)

    def _closed_tree(self, process: subprocess.Popen[bytes], seen: Sequence[Seen]) -> Killed:
        """D1's close: what the readings saw of the window's tree, and its tree now if it is still
        up, each verified member terminated by itself, the last born first; then the window on the
        handle the script holds; and a reading that verifies what of them is still alive — the
        rule of the cleanup of C4 (:func:`hang_and_end`, without the hanging)."""
        known = {
            (one.pid, one.birth): Member(one.pid, one.name, one.birth)
            for one in seen
            if one.birth is not None
        }
        table = self.processes()
        if not isinstance(table, Failure):
            members, _ = tree(process.pid, table)
            known.update(((one.pid, one.birth), one) for one in members)
        ordered = sorted(known.values(), key=lambda member: member.birth, reverse=True)
        try:
            return hang_and_end(
                ordered,
                lambda: None,
                actor=self._windows(),
                read=self.processes,
                wait=time.sleep,
                hang=False,
            )
        finally:
            with contextlib.suppress(OSError):
                process.kill()

    def after_kill(self, url: str, folder: Path) -> AfterKill:
        names = names_in(folder)
        holders = self._windows().holders(folder / "lockfile")
        return AfterKill(names, holders, self.cft_title(url, folder, window=False, whole=False))

    def channel(self) -> Channel:
        return self._windows().channel(KEY_LINE.encode("ascii"))

    def clock(self) -> tuple[float, float]:
        """The clock that stops while the PC sleeps (``QueryUnbiasedInterruptTime``), and the
        wall's: between them, a sleep shows."""
        return self._windows().unbiased(), time.time()

    def pause(self, seconds: float) -> None:
        time.sleep(max(0.0, seconds))

    def awake(self, on: bool) -> Failure | None:
        return self._windows().awake(on)


# ---------------------------------------------------------------------------------------------
# Le cartelle dello script, e le sue pagine
# ---------------------------------------------------------------------------------------------


def _normal(path: Path | str) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def env_get(environ: Mapping[str, str], name: str) -> str | None:
    """A variable of the environment by its name in any spelling, as Windows keeps them."""
    return next((value for key, value in environ.items() if key.upper() == name.upper()), None)


def chrome_places(environ: Mapping[str, str]) -> list[tuple[str, Path | None]]:
    """The exact paths of the installed Chrome, built from the environment — ``None`` for
    a variable this PC does not have."""
    places: list[tuple[str, Path | None]] = []
    for variable_name, *rest in INSTALLED_CHROME:
        base = env_get(environ, variable_name)
        places.append((variable_name, Path(base, *rest) if base else None))
    return places


def chrome_data(environ: Mapping[str, str]) -> str | None:
    local = env_get(environ, "LOCALAPPDATA")
    return _normal(Path(local, *CHROME_DATA)) if local else None


def fenced(path: Path, environ: Mapping[str, str]) -> bool:
    """Whether ``path`` is under the installed Chrome's own folder and is not its program at the
    exact path: what the measure never opens, reads or lists."""
    forbidden = chrome_data(environ)
    if forbidden is None:
        return False
    here = _normal(path)
    exact = {_normal(place) for _, place in chrome_places(environ) if place is not None}
    return (here == forbidden or here.startswith(forbidden + os.sep)) and here not in exact


class Work:
    """The temporary folder of the measure: every folder of a profile is made here, and nowhere
    else — and the whole of it is taken away at the end, and verified."""

    def __init__(self, root: Path, environ: Mapping[str, str]) -> None:
        self.root = root
        self.environ = environ
        self.profiles = root / "profili"
        self.profiles.mkdir(mode=0o700)

    def profile(self, name: str) -> Path:
        made = self.profiles / name
        if fenced(made, self.environ) or not _normal(made).startswith(
            _normal(self.profiles) + os.sep
        ):
            raise FenceBroken("una cartella di profilo che non è una cartella della misura")
        made.mkdir(mode=0o700)
        return made


class Pages:
    """The pages of the measure, served by the script on 127.0.0.1: a title, and a cookie that
    lasts an hour — its value invented here and never written."""

    def __init__(self) -> None:
        self.requests: list[str] = []
        self.arrived: dict[str, float] = {}
        """When each path was first asked, on the script's monotonic clock (E6)."""
        pages = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 — the name http.server calls
                pages.arrived.setdefault(self.path, time.monotonic())
                pages.requests.append(self.path)
                if self.path.endswith(DRAWN):
                    self.send_response(204)
                    self.end_headers()
                    return
                drawing = self.path == D1_PAGE or self.path.startswith(E1_PAGE)
                drawn = f'<img src="{self.path}{DRAWN}" alt="">' if drawing else ""
                if self.path == F_PAGE:
                    drawn = f'<input id="{F_FIELD.removeprefix("#")}" type="text">'
                body = f"<!doctype html><title>{TITLE}</title><h1>{TITLE}</h1>{drawn}".encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                if self.path == "/cookie":
                    value = secrets.token_hex(8)
                    self.send_header("Set-Cookie", f"{COOKIE}={value}; Max-Age=3600; Path=/")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.origin = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self, path: str = "/") -> str:
        return self.origin + path

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


# ---------------------------------------------------------------------------------------------
# Parte A
# ---------------------------------------------------------------------------------------------


@dataclass
class Found:
    """What part A found on its way, for the rows after."""

    registry: Path | None = None
    node: Path | None = None
    shell: Path | None = None
    cft: Path | None = None
    ffmpeg: Path | None = None
    installed: list[Path] = field(default_factory=list)
    started: dict[str, bool] = field(default_factory=dict)
    blocked: dict[str, bool] = field(default_factory=dict)
    shell_how: str | None = None
    cft_how: str | None = None
    cft_read: dict[bool, bool] = field(default_factory=dict)
    chrome: Path | None = None
    """The installed Chrome of ``%ProgramFiles%``, signed by Google: what part E launches (E0)."""
    window_folder: Path | None = None
    """The folder E1's step (i) used, its close verified: E2 «con il profilo» runs on it (286)."""
    window_reason: str = "il gradino (i) di E1 non è partito"
    """Why E2 «con il profilo» took a new folder, when it did."""
    window_step: dict[str, str] | None = None
    """The variables of the first step of E1 that passed — ``{}`` for step (i), the variables of
    Windows for step (ii) —, or ``None`` when none did: «E3 la finestra prima» launches with them
    (decision 300 (d)); at ``248e0d0`` it launched with step (i)'s, which did not draw."""
    window_step_label: str = ""
    """Which step that was: ``(i)`` or ``(ii)``."""


def sac_on(reading: int | str | Failure) -> bool | None:
    """Whether a source says the Smart App Control is on — ``None`` when it was not read."""
    if isinstance(reading, Failure):
        return None
    text = str(reading).strip()
    if not text:
        return None
    return text.lower() in ("1", "on")


def sac_shown(reading: int | str | Failure) -> str:
    if isinstance(reading, Failure):
        return f"non letto — {reading.said}"
    return f"{reading!r}"


def a1_verdict(
    registry: int | Failure, defender: str | Failure, version: Sequence[int]
) -> tuple[str, bool, str]:
    """The rule of A1: Python from 3.12.4; at least one source read, and every source read says
    on. Anything else stops S1, and with it everything — but nothing read at all is SALTATO."""
    if tuple(version) < (3, 12, 4):
        shown = ".".join(str(one) for one in version)
        return "RIAPRE", True, f"Python {shown} è prima della 3.12.4: ADR 0040 §2, il nodo rifiuta"
    read = [one for one in (sac_on(registry), sac_on(defender)) if one is not None]
    if not read:
        return "SALTATO", False, "nessuna delle due fonti dello Smart App Control si legge"
    if not all(read):
        return (
            "RIAPRE",
            True,
            "una fonte dice che lo Smart App Control non è acceso, o le due non dicono la stessa "
            "cosa: la premessa della registrazione, e decide il revisore",
        )
    return "PASSATO", False, f"lo Smart App Control è acceso ({len(read)} fonti su 2 lette)"


def a1(report: Report, machine: Machine) -> None:
    report.step("A1 — la macchina: Windows, lo Smart App Control, Python, le shell")
    for line in machine.windows():
        report.fact(line)
    registry, defender = machine.registry_sac(), machine.defender_sac()
    report.fact(f"dal registro, HKLM\\{SAC_KEY}, {SAC_VALUE}: {sac_shown(registry)}")
    report.fact(f"da Get-MpComputerStatus, SmartAppControlState: {sac_shown(defender)}")
    version = machine.python()
    report.fact(f"Python: {'.'.join(str(one) for one in version)}")
    for name, where in machine.shells().items():
        report.fact(f"{name}: {where}" if where is not None else f"{name}: non c'è")
    table = machine.processes()
    if isinstance(table, Failure):
        report.fact(f"chi ha lanciato lo script: non letto — {table.said}")
    else:
        chain = ancestry(machine.pid(), table)
        report.fact("chi ha lanciato lo script, risalendo: " + " ← ".join(chain))
        shell = next((one for one in chain if one.lower() in SHELL_NAMES), "nessuna shell")
        report.fact(f"la shell che ha lanciato lo script: {shell}")
    word, stops, text = a1_verdict(registry, defender, version)
    report.row("A1", word, text, stops=stops)


def a2(report: Report, machine: Machine, found: Found) -> None:
    report.step("A2 — che cosa c'è: node.exe, i browser del lock, il Chrome installato")
    environ = machine.environ
    registry, how = machine.registry()
    if fenced(registry, environ):
        raise FenceBroken("il registro di Playwright è sotto la cartella del Chrome installato")
    found.registry = registry
    report.fact(f"il registro di Playwright: {registry} ({how})")
    node = machine.node()
    found.node = node if machine.is_file(node) else None
    folders: dict[str, Path] = {}
    files: dict[str, list[Path]] = {}
    for name, revision in machine.lock():
        folder = registry / f"{name.replace('-', '_')}-{revision}"
        folders[name] = folder
        files[name] = machine.pe_files(folder)
        report.fact(
            f"{name}, revisione {revision}: "
            + (f"{len(files[name])} file PE" if files[name] else "non c'è nel registro")
        )
    found.shell = next(
        (p for p in files.get("chromium-headless-shell", []) if p.name == SHELL_EXE), None
    )
    found.cft = next((p for p in files.get("chromium", []) if p.name == CFT_EXE), None)
    found.ffmpeg = next(
        (p for p in files.get("ffmpeg", []) if p.name.startswith("ffmpeg") and p.suffix == ".exe"),
        None,
    )
    for variable_name, place in chrome_places(environ):
        if place is None:
            report.fact(f"il Chrome installato, sotto %{variable_name}%: la variabile non c'è")
            continue
        there = machine.is_file(place)
        report.fact(f"il Chrome installato, {place}: " + ("c'è" if there else "non c'è"))
        if there:
            found.installed.append(place)
    every = [*([node] if found.node else []), *(p for f in files.values() for p in f)]
    every += found.installed
    facts = machine.file_facts(every)
    if isinstance(facts, Failure):
        report.fact(f"le firme non si leggono: {facts.said}")
        facts = {}
    for path in every:
        one = facts.get(path)
        if one is None:
            report.fact(f"{path}: non letto")
            continue
        version = f", versione {one.version}" if path in found.installed and one.version else ""
        report.fact(
            f"{path}: {one.size} byte, sha256 {one.sha256}, firma {one.status}, "
            f"{one.subject or 'nessun firmatario'}{version}"
        )
    a2_rows(report, found, files, facts)


def a2_rows(
    report: Report,
    found: Found,
    files: Mapping[str, list[Path]],
    facts: Mapping[Path, FileFacts],
) -> None:
    """The rows of A2: a file of M8 whose signature Windows says otherwise reopens the table of
    M8 without stopping; a browser of the lock that is not there is SALTATO, and stops the
    stratum that wants it until step 3 installs it."""

    def against_m8(label: str, paths: Iterable[Path]) -> None:
        compared = [(p, facts.get(p)) for p in paths if p.name in M8]
        unread = [p.name for p, one in compared if one is None]
        if unread:
            report.row(label, "SALTATO", f"le firme non si leggono: {', '.join(unread)}")
            return
        other = [p.name for p, one in compared if one is not None and not agrees(one, M8[p.name])]
        if other:
            report.row(
                label,
                "RIAPRE",
                "la firma che Windows dice è diversa dalla riga di M8 di M13.4: "
                + ", ".join(other),
            )
        else:
            report.row(label, "PASSATO", "ogni file è detto, e la firma concorda con M8")

    if found.node is None:
        report.row("A2 node.exe", "SALTATO", "node.exe della ruota non c'è")
    else:
        against_m8("A2 node.exe", [found.node])
    if found.shell is None:
        report.row("A2 lo shell", "SALTATO", "lo shell del lock non c'è: il passo 3 lo installa")
    else:
        against_m8("A2 lo shell", files.get("chromium-headless-shell", []))
    if found.cft is None:
        report.row("A2 Chrome for Testing", "SALTATO", "non c'è: il passo 3 lo installa")
    elif any(facts.get(p) is None for p in files.get("chromium", [])):
        report.row("A2 Chrome for Testing", "SALTATO", "le firme non si leggono")
    else:
        report.row("A2 Chrome for Testing", "PASSATO", "ogni file è detto, con la sua firma")
    if found.ffmpeg is None:
        report.row("A2 ffmpeg", "SALTATO", "ffmpeg del lock non c'è")
    else:
        against_m8("A2 ffmpeg", [found.ffmpeg])


def a3_0(report: Report, machine: Machine, found: Found) -> None:
    report.step("A3.0 — gli adapter di oggi, costruiti com'è il codice, senza lanciare niente")
    assert found.registry is not None  # noqa: S101 — A2 found it
    answers = machine.adapters_installed(found.registry)
    labels = (
        "installed() dell'adapter del profilo",
        "installed() dell'adapter vuoto, senza PLAYWRIGHT_BROWSERS_PATH",
        "installed() dell'adapter vuoto, con la variabile sul registro di A2",
    )
    for label, answer in zip(labels, answers, strict=True):
        report.fact(f"{label}: {answer}")
    if tuple(answers) == EXPECTED_ADAPTERS:
        report.row("A3.0", "PASSATO", "le risposte sono quelle che il codice dice")
    else:
        report.row(
            "A3.0",
            "RIAPRE",
            f"una risposta diversa da {', '.join(EXPECTED_ADAPTERS)}: la differenza 7",
        )


def launch(machine: Machine, argv: Sequence[str], *, timeout: float) -> Launched:
    try:
        ran = machine.run(argv, timeout=timeout)
    except OSError as error:
        number = getattr(error, "winerror", None) or error.errno
        return Launched(False, error=number, sentence=str(error.strerror or error))
    return Launched(True, ran.code, first_line(ran.out or ran.err, 120), timed_out=ran.timed_out)


def said_of(launched: Launched) -> str:
    if launched.started:
        stopped = ", fermato dallo script al suo tempo" if launched.timed_out else ""
        return f"è partito; uscita {launched.code}{stopped}; la prima riga: {launched.first!r}"
    return f"non è partito — errore {launched.error}: {launched.sentence}"


def a3_1(report: Report, machine: Machine, found: Found, work: Work) -> None:
    report.step("A3.1 — che cosa parte, da solo, con un argomento innocuo")
    programs: list[tuple[str, Path | None, list[str]]] = [
        ("node.exe", found.node, ["--version"]),
        ("ffmpeg", found.ffmpeg, ["-version"]),
    ]
    for name, path, folder in (
        ("lo shell", found.shell, "a31-shell"),
        ("Chrome for Testing", found.cft, "a31-cft"),
    ):
        arguments = []
        if path is not None:
            made = work.profile(folder)
            arguments = ["--headless", "--dump-dom", f"--user-data-dir={made}", "about:blank"]
        programs.append((name, path, arguments))
    for name, path, arguments in programs:
        row = f"A3.1 {name}"
        if path is None:
            report.row(row, "SALTATO", "non c'è (A2)")
            continue
        launched = launch(machine, [str(path), *arguments], timeout=60.0)
        found.started[name] = launched.started
        found.blocked[name] = launched.blocked
        report.fact(f"{name}: {said_of(launched)}")
        if launched.started:
            report.row(row, "PASSATO", "è partito")
        else:
            why = "bloccato" if launched.blocked else "non è partito"
            report.row(row, "RIAPRE", f"{why}, con l'errore del sistema com'è", stops=True)


def a3_2(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("A3.2 (a) e (b) — lo shell, come lo lancia ELA")
    url = pages.url("/")
    if found.shell is None:
        report.row("A3.2 lo shell", "SALTATO", "lo shell non c'è (A2)")
    else:
        a = machine.adapter_title(url)
        report.fact(
            f"(a) l'adapter vuoto com'è, con l'ambiente chiuso di root.py: {shown_attempt(a)}"
        )
        if reads(a):
            found.shell_how = "adapter"
            report.row("A3.2 lo shell", "PASSATO", "(a) legge la pagina")
        else:
            b = machine.shell_title(url, whole=False)
            report.fact(f"(b) le opzioni dell'adapter vuoto, l'ambiente chiuso: {shown_attempt(b)}")
            if reads(b):
                found.shell_how = "chiuso"
                report.row(
                    "A3.2 lo shell",
                    "RIAPRE",
                    "(a) cade e (b) legge: il codice dell'adapter su Windows",
                )
            else:
                w = machine.shell_title(url, whole=True)
                report.fact(f"(b) di nuovo, con l'ambiente intero dello script: {shown_attempt(w)}")
                if reads(w):
                    found.shell_how = "intero"
                    report.row(
                        "A3.2 lo shell",
                        "RIAPRE",
                        "legge solo con l'ambiente intero: l'ambiente chiuso di ADR 0052 §10 su "
                        "Windows",
                    )
                elif is_blocked(b) or is_blocked(w) or found.blocked.get("lo shell"):
                    report.row(
                        "A3.2 lo shell",
                        "RIAPRE",
                        "lo shell bloccato dallo Smart App Control",
                        stops=True,
                    )
                else:
                    report.row(
                        "A3.2 lo shell",
                        "SALTATO",
                        "non misurato: lo shell non legge in nessun modo",
                    )
    report.step("A3.2 (c) — Chrome for Testing, con gli argomenti e le opzioni dell'adapter")
    report.fact(
        f"gli argomenti di ELA: {' '.join(LAUNCH_ARGUMENTS)} {reports_in(Path('<cartella>'))}; "
        "chromium_sandbox: sì"
    )
    for window in (False, True):
        row = "A3.2 (c) con la finestra" if window else "A3.2 (c) senza finestra"
        if found.cft is None:
            report.row(row, "SALTATO", "Chrome for Testing non c'è (A2)")
            continue
        mode = "con la finestra" if window else "senza finestra"
        label = "c-finestra" if window else "c-senza"
        closed = machine.cft_title(url, work.profile(f"a32-{label}"), window=window, whole=False)
        report.fact(f"(c) {mode}, l'ambiente chiuso: {shown_attempt(closed)}")
        if reads(closed):
            found.cft_read[window] = True
            if not window:
                found.cft_how = "chiuso"
            report.row(row, "PASSATO", "legge la pagina")
            continue
        whole = machine.cft_title(
            url, work.profile(f"a32-{label}-intero"), window=window, whole=True
        )
        report.fact(f"(c) {mode}, di nuovo con l'ambiente intero: {shown_attempt(whole)}")
        if reads(whole):
            found.cft_read[window] = True
            if not window:
                found.cft_how = "intero"
            report.row(
                row, "RIAPRE", "legge solo con l'ambiente intero: l'ambiente chiuso su Windows"
            )
        elif is_blocked(closed) or is_blocked(whole) or found.blocked.get("Chrome for Testing"):
            report.row(row, "RIAPRE", "Chrome for Testing bloccato", stops=True)
        else:
            report.row(row, "SALTATO", "non misurato: Chrome for Testing non legge la pagina")


def a3_3(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("A3.3 — il Chrome installato (rivista: decisione 45)")
    if not found.installed:
        report.fact("A2 non l'ha trovato a nessuno dei suoi percorsi: niente da dire")
        return
    report.fact("la versione e la firma, lette dal file, sono in A2: nessun lancio per leggerle")
    if found.cft is None:
        report.row("A3.3", "SALTATO", "non lanciato: Chrome for Testing non c'è (A2)")
        return
    if found.started.get("Chrome for Testing") or any(found.cft_read.values()):
        report.fact("non lanciato: Chrome for Testing è partito, in A3.1 o in A3.2 (c)")
        return
    chrome = found.installed[0]
    folder = work.profile("a33-chrome-installato")
    argv = [
        str(chrome),
        "--headless",
        "--dump-dom",
        f"--user-data-dir={folder}",
        "--no-first-run",
        "--no-default-browser-check",
        pages.url("/"),
    ]
    launched = launch(machine, argv, timeout=60.0)
    report.fact(
        f"il Chrome installato, headless, su una cartella dello script: {said_of(launched)}"
    )
    if launched.started:
        report.row(
            "A3.3",
            "RIAPRE",
            "Chrome for Testing non parte in A3.1 né legge in A3.2 (c), e il Chrome installato "
            "parte: ADR 0063 §4, «mai il Chrome installato» — decide il revisore",
            stops=True,
        )
    else:
        report.row("A3.3", "PASSATO", "neanche il Chrome installato parte: ADR 0063 §4 resta")


def a4(
    report: Report, machine: Machine, found: Found, work: Work, pages: Pages | None, *, real: bool
) -> None:
    report.step("A4 (i) e (ii) — il cookie su due lanci, e i nomi dei file nella cartella")
    if not real or pages is None:
        report.skipped("A4 (i) e (ii): a secco, nessun browser lanciato")
    elif found.cft is None or found.cft_how is None:
        report.row("A4 (i)", "SALTATO", "Chrome for Testing non ha letto la pagina in A3.2 (c)")
    else:
        cookie = machine.cookie_twice(
            pages.origin, work.profile("a4-cookie"), whole=found.cft_how == "intero"
        )
        a4_cookie(report, cookie)
    report.step("A4 (iii) e (iv) — la cartella creata con mkdir(0o700): st_mode e il DACL")
    folder = work.profile("a4-modo")
    mode, said = machine.folder_check(folder)
    report.fact(f"(iii) i bit di st_mode: {mode}; il controllo di account.py:925-934: {said}")
    if said == "accetta":
        report.row("A4 (iii)", "PASSATO", "il controllo della cartella la accetta")
    else:
        report.row("A4 (iii)", "RIAPRE", "il controllo della cartella di ADR 0063 §4, su Windows")
    descriptor = machine.sddl(folder)
    if isinstance(descriptor, Failure):
        report.row("A4 (iv)", "SALTATO", f"il DACL non si legge: {descriptor.said}")
        return
    report.fact(f"(iv) il DACL: {dacl_shown(descriptor)}")
    if protected(descriptor):
        report.row("A4 (iv)", "PASSATO", "il DACL è quello di mkdir(0o700), protetto")
    else:
        report.row("A4 (iv)", "RIAPRE", "un DACL diverso: la protezione della cartella del profilo")


def a4_cookie(report: Report, cookie: Cookie) -> None:
    if cookie.error is not None or cookie.found is None:
        error = cookie.error or Attempt(None, "nessun errore", "")
        report.fact(f"(i) {shown_attempt(error)}")
        word, stops = ("RIAPRE", True) if is_blocked(error) else ("SALTATO", False)
        report.row("A4 (i)", word, "non misurato: il browser non ha fatto i due lanci", stops=stops)
        return
    there = "c'è" if cookie.found else "manca"
    report.fact(f"(i) il cookie {COOKIE}, per nome, nel secondo lancio: {there}")
    if cookie.found:
        report.row("A4 (i)", "PASSATO", "il cookie si ritrova")
    else:
        report.row(
            "A4 (i)",
            "RIAPRE",
            "il cookie non si ritrova: «ciò che dura è la cartella» di ADR 0063 §4",
            stops=True,
        )
    gone = sorted(set(cookie.running) - set(cookie.after))
    report.fact(f"(ii) mentre gira: {', '.join(cookie.running) or 'niente'}")
    report.fact(f"(ii) creati mentre gira e tolti alla chiusura: {', '.join(gone) or 'nessuno'}")
    if "SingletonLock" in cookie.running:
        report.row("A4 (ii)", "PASSATO", "la cartella è tenuta da SingletonLock, come sul Mac")
    else:
        report.row("A4 (ii)", "RIAPRE", "nessun SingletonLock: il lock letto per pid, su Windows")


def a5(
    report: Report, machine: Machine, found: Found, work: Work, pages: Pages | None, *, real: bool
) -> None:
    report.step(f"A5 (i) — la chiusura sana, {TIMES} volte per browser")
    if not real or pages is None:
        report.skipped("A5: a secco, nessun browser lanciato")
        return
    url = pages.url("/")
    for kind, label, how in (
        ("shell", "lo shell", found.shell_how),
        ("cft", "Chrome for Testing", found.cft_how),
    ):
        row = f"A5 (i) {label}"
        if how is None:
            report.row(row, "SALTATO", "non ha letto la pagina in A3.2: non misurato")
            continue
        closings = machine.closings(kind, url, work.profile(f"a5-{kind}"), how=how)
        a5_closings(report, row, label, how, closings)
    report.step("A5 (ii) — che cosa resta, per parentela, quando il driver solo è terminato")
    if found.shell_how is not None:
        kind, how = "shell", "chiuso" if found.shell_how == "adapter" else found.shell_how
    elif found.cft_how is not None:
        kind, how = "cft", found.cft_how
    else:
        report.row("A5 (ii)", "SALTATO", "nessun browser ha letto la pagina in A3.2")
        return
    orphans = machine.orphans(kind, url, work.profile("a5-orfani"), how=how)
    a5_orphans(report, orphans)


def a5_closings(report: Report, row: str, label: str, how: str, closings: Closings) -> None:
    if closings.error or not closings.seconds:
        report.row(row, "SALTATO", f"non misurato: {closings.error or 'nessuna chiusura'}")
        return
    longest = max(closings.seconds)
    ordered = sorted(closings.seconds)
    report.fact(
        f"{len(ordered)} chiusure di {label} ({how}): la più lunga {longest:.3f} s, la mediana "
        f"{ordered[len(ordered) // 2]:.3f} s; il limite, BROWSER_CLOSE_GRACE_SECONDS, "
        f"{BROWSER_CLOSE_GRACE_SECONDS} s, e la sua metà {HALF} s"
    )
    if closings.limit:
        report.fact(
            f"il limite di chiusura di ELA è passato {closings.limit} volte: l'uccisione di "
            "ELA non gira sul PC (decisione 44), e l'albero lo ha tolto lo script, membro per "
            "membro (risposta 233)"
        )
    if longest > HALF:
        report.row(
            row, "RIAPRE", "la più lunga è sopra la metà: il limite di ADR 0072 §1 su Windows"
        )
    else:
        report.row(row, "PASSATO", "la più lunga è sotto la metà del limite")


def a5_orphans(report: Report, orphans: Orphans) -> None:
    """A5 (ii) with the rule of C4 (answer 233): **the script's own cleanup first** — what it leaves
    alive, or cannot verify, is FALLITO —; then a driver not terminated, or the processes not read
    after it, measure nothing."""
    if orphans.error:
        report.row("A5 (ii)", "SALTATO", f"non misurato: {orphans.error}")
        return
    report.fact(f"l'albero del driver, prima: {counted(orphans.tree)}")
    if orphans.left_out:
        report.fact(
            "lasciati fuori dall'albero, la nascita non si legge: "
            f"{names_counted(orphans.left_out)}"
        )
    if orphans.refused:
        report.fact(f"il driver non è stato terminato: {orphans.refused}")
    report.fact(
        f"vivi almeno {GONE_SECONDS} s dopo il driver solo terminato: "
        + (f"non letti — {orphans.unread_after}" if orphans.unread_after else counted(orphans.left))
    )
    report.fact(
        "vivi dopo la pulizia dello script: "
        + (
            f"non letti — {orphans.unread_final}"
            if orphans.unread_final
            else counted(orphans.remaining)
        )
    )
    for why in orphans.alone:
        report.fact(f"lasciato stare: {why}")
    if orphans.unread_final:
        report.row(
            "A5 (ii)",
            "FALLITO",
            f"la pulizia dello script non si verifica: i processi non si leggono "
            f"({orphans.unread_final})",
        )
    elif orphans.remaining:
        report.row("A5 (ii)", "FALLITO", "la pulizia dello script lascia dei vivi")
    elif orphans.refused:
        report.row(
            "A5 (ii)",
            "SALTATO",
            f"non misurato: il driver non è stato terminato — {orphans.refused}",
        )
    elif orphans.unread_after:
        report.row(
            "A5 (ii)",
            "SALTATO",
            f"i processi non si leggono dopo il driver terminato ({orphans.unread_after})",
        )
    elif orphans.left:
        report.row(
            "A5 (ii)",
            "RIAPRE",
            "restano dei vivi: l'uccisione per parentela su Windows vuole il Job Object (ADR 0047 "
            "§13) o l'albero intero",
        )
    else:
        report.row("A5 (ii)", "PASSATO", f"non resta niente, almeno {GONE_SECONDS} s dopo")


def part_a(
    report: Report, machine: Machine, *, real: bool, work: Work, pages: Pages | None
) -> None:
    report.say("\n# Parte A — senza account")
    found = Found()
    a1(report, machine)
    a2(report, machine, found)
    a3_0(report, machine, found)
    if real and pages is not None:
        a3_1(report, machine, found, work)
        a3_2(report, machine, found, work, pages)
        a3_3(report, machine, found, work, pages)
    else:
        report.step("A3.1, A3.2 e A3.3 — a secco")
        report.skipped("a secco: nessun programma del lock è lanciato, nessun browser")
    a4(report, machine, found, work, pages, real=real)
    a5(report, machine, found, work, pages, real=real)


# ---------------------------------------------------------------------------------------------
# Parte B: il vault
# ---------------------------------------------------------------------------------------------


def refused(arguments: Sequence[str], session: str | None = None) -> str | None:
    """Why ``bw`` is not launched with these arguments, or ``None``: every word is held to
    :data:`BW_COMMANDS`, and neither a session key nor anything that would take the master
    password is ever among them."""
    if list(arguments) == ["--version"]:
        return None
    if "--session" in arguments or (session is not None and session in arguments):
        return "the session key never goes in argv"
    command = arguments[0] if arguments else ""
    words = BW_COMMANDS.get(command)
    if words is None:
        return f"bw {command} is not a command this measure composes"
    positional: list[str] = []
    rest = iter(arguments[1:])
    for word in rest:
        if word.startswith("-"):
            if word not in words.options:
                return f"bw {command} {word} is not an option this measure composes"
            if word in VALUED:
                next(rest, None)
        else:
            positional.append(word)
    if not words.objects:
        return f"bw {command} takes no value here" if positional else None
    if not positional or positional[0] not in words.objects:
        return f"bw {command} {' '.join(positional[:1])} is not an object this measure composes"
    if len(positional) - 1 > words.values:
        return f"bw {command} {positional[0]} takes at most {words.values} value here"
    return None


def child_environment(environ: Mapping[str, str], system: str) -> dict[str, str]:
    """What a child of the vault gets, built from zero: on Windows what a program of the system
    needs by name (:data:`WINDOWS_KEPT`) and a ``PATH`` of the system; elsewhere the variables of
    M6."""
    if system == "Windows":
        made = {name: value for name, value in environ.items() if name.upper() in WINDOWS_KEPT}
        root = next(
            (value for name, value in environ.items() if name.upper() == "SYSTEMROOT"),
            r"C:\Windows",
        )
        made["PATH"] = f"{root}\\System32;{root}"
        return made
    return {
        "PATH": CLOSED_PATH,
        "HOME": str(Path.home()),
        "TMPDIR": tempfile.gettempdir(),
        "LANG": "C.UTF-8",
    }


@contextlib.contextmanager
def quiet_terminal() -> Iterator[None]:
    """The terminal without its own echo while ``bw`` starts, where there is a ``termios``; on
    Windows there is none, and nothing changes."""
    try:
        import termios
    except ImportError:
        yield
        return
    try:
        descriptor = sys.stdin.fileno()
        before = termios.tcgetattr(descriptor)
    except (termios.error, OSError, ValueError):
        yield
        return
    quiet = termios.tcgetattr(descriptor)
    quiet[3] &= ~termios.ECHO
    termios.tcsetattr(descriptor, termios.TCSADRAIN, quiet)
    try:
        yield
    finally:
        termios.tcsetattr(descriptor, termios.TCSADRAIN, before)


class Bw:
    """The CLI of Bitwarden — or, a secco, the script's own fake —, launched by its path with a
    data folder of the measure's own. **The session key reaches the child in its environment and
    never in argv**; the master password never reaches this process: an interactive launch leaves
    the terminal to ``bw`` and reads only its stdout."""

    def __init__(self, machine: Machine, program: Sequence[str], data: Path) -> None:
        self.machine = machine
        self.program = tuple(program)
        self.data = data

    def environment(self, session: str | None, *, interactive: bool) -> dict[str, str]:
        made = child_environment(self.machine.environ, self.machine.system())
        made["BITWARDENCLI_APPDATA_DIR"] = str(self.data)
        if not interactive:
            made["BW_NOINTERACTION"] = "true"
        if session is not None:
            made["BW_SESSION"] = session
        return made

    def run(
        self,
        *arguments: str,
        session: str | None = None,
        stdin: bytes | None = None,
        interactive: bool = False,
    ) -> Ran:
        reason = refused(arguments, session)
        if reason is not None:
            raise ValueError(reason)
        with quiet_terminal() if interactive else contextlib.nullcontext():
            return self.machine.run(
                [*self.program, *arguments],
                env=self.environment(session, interactive=interactive),
                stdin=stdin,
                interactive=interactive,
                timeout=None if interactive else BW_TIMEOUT_SECONDS,
            )

    def status(self, session: str | None = None) -> str:
        """``unauthenticated``, ``locked`` or ``unlocked`` — and nothing else of what ``bw status``
        prints: the address and the id of the account stay in this function."""
        ran = self.run("status", session=session)
        try:
            return str(json.loads(ran.out)["status"])
        except (ValueError, KeyError, TypeError):
            return f"illeggibile ({ran.said})"

    def server(self) -> str:
        return urlsplit(self.run("config", "server").out).hostname or "illeggibile"


@dataclass
class Vault:
    """What the measure holds of the vault while it runs: in memory, and nowhere else."""

    bw: Bw
    keys: list[str] = field(default_factory=list)
    unlocked_at: float | None = None
    entries_made: int = 0
    entries_gone: int = 0

    @property
    def key(self) -> str | None:
        return self.keys[-1] if self.keys else None


def parsed(text: str) -> object:
    try:
        return json.loads(text)
    except ValueError:
        return None


def invented_item(value: str, addresses: Sequence[str]) -> bytes:
    """The test entry as ``bw create item`` wants it on its stdin: invented values, loopback."""
    login = {
        "uris": [{"match": None, "uri": address} for address in addresses],
        "username": INVENTED_USER,
        "password": value,
        "totp": None,
    }
    item = {
        "organizationId": None,
        "collectionIds": None,
        "folderId": None,
        "type": 1,
        "name": INVENTED_NAME,
        "notes": None,
        "favorite": False,
        "fields": [],
        "login": login,
        "reprompt": 0,
    }
    return base64.b64encode(json.dumps(item).encode("utf-8"))


def b1(report: Report, machine: Machine, work: Work, *, real: bool, row: str = "B1") -> Bw | None:
    report.step(f"{row} — il programma del vault, e che sia di Bitwarden prima di lanciarlo")
    if real:
        path = Path.home() / ".ela" / "bin" / "bw.exe"
        if not machine.is_file(path):
            report.row(row, "SALTATO", f"{path} non c'è: il passo 5 della guida; bw non è lanciato")
            return None
        facts = machine.file_facts([path])
        one = None if isinstance(facts, Failure) else facts.get(path)
        if one is None:
            why = facts.said if isinstance(facts, Failure) else "nessuna risposta"
            report.row(row, "SALTATO", f"la firma non si legge ({why}): bw non è lanciato")
            return None
        report.fact(f"firma: Status {one.status}; il soggetto: {one.subject or 'nessuno'}")
        why_not = not_of_bitwarden(one)
        if why_not is not None:
            report.row(
                row,
                "SALTATO",
                f"{why_not}: la password principale non si scrive in un programma che non è il "
                "suo, e bw non è lanciato",
            )
            return None
        report.fact(f"sha256: {one.sha256}; versione del file: {one.version or 'non detta'}")
        program: tuple[str, ...] = (str(path),)
    else:
        fake = work.root / "bw-finto.py"
        fake.write_text(FAKE_VAULT, encoding="utf-8")
        program = (sys.executable, str(fake))
        report.fact("a secco: un vault finto dello script, un programma Python al posto di bw")
    data = work.root / "bw-data"
    data.mkdir(mode=0o700)
    bw = Bw(machine, program, data)
    try:
        version = bw.run("--version")
    except OSError as error:
        number = getattr(error, "winerror", None) or error.errno
        report.fact(f"bw --version non parte — errore {number}: {error.strerror or error}")
        if real:
            report.row(row, "RIAPRE", "firmato da Bitwarden, e bloccato", stops=row == "B1")
        else:
            report.failed("il vault finto dello script non parte")
        return None
    report.fact(f"bw --version: {first_line(version.out, 60)!r} ({version.said})")
    if version.code == 0 and version.out:
        report.row(row, "PASSATO", "parte, e stampa una versione")
        return bw
    report.row(row, "SALTATO", "è partito ma non ha stampato una versione: il resto non si fa")
    return None


def a_key(
    report: Report, ask: Callable[[str], str], bw: Bw, command: str, *, real: bool
) -> str | None:
    """``bw login --raw`` or ``bw unlock --raw`` with the terminal left to ``bw``: the key it wrote
    on its stdout — registered before anything else is said —, or ``None``."""
    for _ in range(3):
        report.say(
            f"    Parte bw {command}: aspetta che mostri la sua domanda, e scrivi lì. Lo script "
            "non legge ciò che scrivi."
        )
        started = time.monotonic()
        ran = bw.run(command, "--raw", interactive=True)
        seconds = round(time.monotonic() - started)
        if ran.code == 0 and ran.out:
            report.secret(ran.out)
            report.fact(
                f"K1: bw {command} --raw ha scritto sul suo stdout {len(ran.out)} caratteri, in "
                f"{len(ran.out.splitlines())} riga, in {seconds} s, il tempo di Tommaso compreso"
            )
            return ran.out
        report.fact(f"bw {command} è uscito con {ran.code}, senza una chiave")
        if not real or not yes_or_no(ask, report, f"bw {command} non è riuscito: riprovare?"):
            break
    return None


def swept(vault: Vault) -> int | None:
    bw, key = vault.bw, vault.key
    left = parsed(bw.run("list", "items", "--search", INVENTED_NAME, session=key).out)
    if not isinstance(left, list):
        return None
    ours = [item for item in left if isinstance(item, dict) and item.get("name") == INVENTED_NAME]
    for item in ours:
        bw.run("delete", "item", str(item.get("id")), "--permanent", session=key)
    return len(ours)


def none_left(vault: Vault) -> bool:
    bw, key = vault.bw, vault.key
    left = parsed(bw.run("list", "items", "--search", INVENTED_NAME, session=key).out)
    return isinstance(left, list) and not any(
        isinstance(item, dict) and item.get("name") == INVENTED_NAME for item in left
    )


def b2(
    report: Report,
    ask: Callable[[str], str],
    bw: Bw,
    made: list[Vault],
    *,
    real: bool,
) -> None:
    report.step("B2 — una cartella dei dati nuova, e il server")
    state = bw.status()
    if not (bw.data / "data.json").exists():
        report.failed("bw non scrive nella cartella dei dati della misura: il resto non si fa")
        return
    made.append(Vault(bw))
    vault = made[0]
    if state != "unauthenticated":
        report.failed(f"una cartella dei dati nuova dovrebbe dire unauthenticated, e dice {state}")
        return
    region = "" if real else "com"
    while region not in SERVERS:
        region = ask("L'account sta su bitwarden.com o su bitwarden.eu? (com/eu) ").strip().lower()
    address, host = SERVERS[region]
    if address is not None:
        bw.run("config", "server", address)
    read = bw.server()
    if read != host:
        report.failed(f"il server di bw dovrebbe essere {host}, ed è {read}: niente login")
        return
    report.passed(f"il server di bw: {read} (risposta: {region})")

    report.step("B2 — bw login: l'indirizzo e la password principale li chiede bw, sul terminale")
    if real:
        report.say(
            "    Al primo login da una cartella dei dati nuova Bitwarden può chiedere un codice "
            "arrivato per email: lo scrivi dentro bw, come la password."
        )
        ask("Premi Invio quando sei pronto a scrivere dentro bw: ")
    key = a_key(report, ask, bw, "login", real=real)
    if key is None:
        report.row("B2", "SALTATO", "bw login non ha dato una chiave: il vault non si è aperto")
        return
    vault.keys.append(key)
    vault.unlocked_at = time.monotonic()
    with_key, without = bw.status(key), bw.status()
    report.fact(f"bw status con la chiave nell'ambiente: {with_key}; senza: {without}")
    if with_key != "unlocked":
        vault.unlocked_at = None
        report.row(
            "B2",
            "RIAPRE",
            "la chiave scritta sullo stdout non apre il vault: la strada della chiave sul PC",
            stops=True,
        )
        return
    report.row(
        "B2", "PASSATO", "la chiave arriva sullo stdout, con la password chiesta sul terminale"
    )
    if real:
        yes_or_no(
            ask, report, "bw ti ha chiesto un codice arrivato per email, da dispositivo nuovo?"
        )
    entry(report, vault)
    keys(report, ask, vault, real=real)


def entry(report: Report, vault: Vault) -> None:
    """The round trip of one entry: invented here, created, read back, deleted."""
    report.step("B2 — una voce di prova: creata, riletta, cancellata")
    bw, key = vault.bw, vault.key
    invented = "parola-inventata-" + hashlib.sha256(os.urandom(16)).hexdigest()[:20]
    report.secret(invented)
    report.secret(INVENTED_NAME)
    report.secret(INVENTED_USER)
    before = swept(vault)
    if before:
        report.fact(f"voci di prova rimaste da una misura interrotta, cancellate prima: {before}")
    port = free_port()
    first, second = f"http://127.0.0.1:{port}/login", f"http://127.0.0.1:{port}/secondo"
    vault.entries_made += 1
    created = bw.run("create", "item", session=key, stdin=invented_item(invented, (first, second)))
    made = parsed(created.out)
    if created.code != 0 or not isinstance(made, dict) or "id" not in made:
        report.row("B2 voce", "SALTATO", f"bw create item non ha dato una voce ({created.said})")
        return
    identifier = str(made["id"])
    report.fact(f"creata in {created.ms} ms, con il JSON sullo stdin e mai in argv")
    round_trip = False
    try:
        listed = parsed(bw.run("list", "items", "--url", first, session=key).out)
        ours = isinstance(listed, list) and any(
            isinstance(i, dict) and i.get("id") == identifier for i in listed
        )
        user = bw.run("get", "username", identifier, session=key)
        word = bw.run("get", "password", identifier, session=key)
        report.fact(
            f"bw list items --url la trova: {'sì' if ours else 'no'}; bw get username rende il "
            f"nome inventato: {'sì' if user.out == INVENTED_USER else 'no'}; bw get password "
            f"rende il valore inventato: {'sì' if word.out == invented else 'no'}"
        )
        round_trip = ours and user.out == INVENTED_USER and word.out == invented
    finally:
        deleted = bw.run("delete", "item", identifier, "--permanent", session=key)
        after = bw.run("get", "item", identifier, session=key)
        gone = after.code != 0 and bw.status(key) == "unlocked"
        clean = none_left(vault)
        report.fact(
            f"cancellata per sempre ({deleted.said}); bw get item dopo: {after.said}; una ricerca "
            f"del suo nome non ne trova più: {'sì' if clean else 'no'}"
        )
    if gone and clean:
        vault.entries_gone += 1
    if not (gone and clean):
        report.row(
            "B2 voce",
            "FALLITO",
            "la voce di prova non risulta cancellata: è da togliere a mano (il suo nome è "
            "INVENTED_NAME in scripts/misura_m13_11.py)",
        )
    elif round_trip:
        report.row("B2 voce", "PASSATO", "la voce ha fatto il giro, ed è cancellata")
    else:
        report.row(
            "B2 voce", "RIAPRE", "la voce è cancellata, ma il giro non ha reso il suo valore"
        )


def keys(report: Report, ask: Callable[[str], str], vault: Vault, *, real: bool) -> None:
    """K2: what a new ``bw unlock`` does to the key before it, **asked while that key is alive**."""
    report.step("B2 — un nuovo bw unlock, con la prima chiave ancora viva")
    bw, first = vault.bw, vault.key
    before = bw.status(first)
    if before != "unlocked":
        vault.unlocked_at = None
        report.row("B2 K2", "SALTATO", f"la chiave di prima non apre più il vault ({before})")
        return
    if real:
        report.say("    Bw ti chiede di nuovo la password principale: è il nuovo sblocco.")
    key = a_key(report, ask, bw, "unlock", real=real)
    if key is None:
        report.row("B2 K2", "SALTATO", "bw unlock non ha dato una chiave")
        return
    old, new = bw.status(first), bw.status(key)
    report.fact(
        f"K2: subito dopo il nuovo unlock la chiave di prima dice: {old}; quella nuova: {new}"
    )
    if key != first:
        vault.keys.append(key)
    if new != "unlocked":
        if old != "unlocked":
            vault.unlocked_at = None
        report.row("B2 K2", "RIAPRE", "la chiave scritta da bw unlock --raw non apre il vault")
        return
    vault.unlocked_at = time.monotonic()
    if old == "unlocked":
        report.row(
            "B2 K2",
            "RIAPRE",
            "un nuovo unlock non chiude la chiave di prima, sul Mac sì: l'ora e la chiusura di "
            "ADR 0063 §3, sul PC",
        )
    else:
        report.row("B2 K2", "PASSATO", "un nuovo unlock chiude la chiave di prima, come sul Mac")


def still_open(report: Report, vault: Vault) -> None:
    """K3: whether the key still opens the vault after the time the rest of the measure took."""
    report.step("B2 — quanto dura la chiave senza essere usata, per il tempo di questa misura")
    if vault.key is None or vault.unlocked_at is None:
        report.row("B2 K3", "SALTATO", "il vault non è rimasto aperto con una chiave buona")
        return
    idle = round(time.monotonic() - vault.unlocked_at)
    state = vault.bw.status(vault.key)
    report.fact(f"K3: {idle} s dopo l'ultimo unlock, senza nessun uso, la chiave dice: {state}")
    if state == "unlocked":
        report.row("B2 K3", "PASSATO", f"la chiave vale ancora dopo {idle} s")
    else:
        report.row("B2 K3", "RIAPRE", f"la chiave è caduta da sola entro {idle} s: ADR 0063 §3")


def close_the_vault(report: Report, vault: Vault) -> None:
    """The end, whatever happened before: the test entry swept, ``bw lock`` read on every key the
    measure had, ``bw logout``, the data folder gone — **each asked of bw**, not remembered."""
    report.step("B2 — la fine: il vault chiuso, l'uscita dall'account, la cartella cancellata")
    bw = vault.bw
    state = bw.status(vault.key)
    report.fact(f"prima di chiudere, bw dice: {state}")
    entries = "nessuna creata"
    if vault.entries_made:
        if state == "unlocked":
            swept(vault)
            entries = "nessuna rimasta" if none_left(vault) else "UNA È RIMASTA"
        elif vault.entries_gone == vault.entries_made:
            entries = "nessuna rimasta (verificato quando è stata cancellata)"
        else:
            entries = "NON VERIFICABILE: il vault è chiuso"
    report.fact(f"voci di prova nel vault: {entries}")
    after: list[str] = []
    if state != "unauthenticated":
        lock = bw.run("lock", session=vault.key)
        after = [bw.status(key) for key in vault.keys] or [bw.status()]
        logout = bw.run("logout")
        report.fact(f"dopo bw lock ({lock.said}) le chiavi della misura dicono: {', '.join(after)}")
        report.fact(f"bw logout: {logout.said}")
    out = bw.status()
    report.fact(f"alla fine bw status dice: {out}")
    vault.keys.clear()
    shutil.rmtree(bw.data, ignore_errors=True)
    gone = not bw.data.exists()
    report.fact(f"la cartella dei dati della misura non c'è più: {'sì' if gone else 'no'}")
    if any(said != "locked" for said in after) or out != "unauthenticated" or not gone:
        report.failed(
            "la chiusura non è verificata: dal vault web, Impostazioni → Sicurezza, si chiudono "
            "le sessioni rimaste"
        )
    elif not entries.startswith(("nessuna creata", "nessuna rimasta")):
        report.failed("una voce di prova può essere rimasta nel vault: è da togliere a mano")
    else:
        report.passed("il vault è chiuso, l'account è lasciato, e la misura non tiene niente di bw")


FIRST: Final = f"""import sys

sys.stdout.buffer.write({KEY_LINE!r}.encode("ascii") + b"\\n")
sys.stdout.buffer.write({NON_ASCII!r}.encode("utf-8") + b"\\n")
sys.stdout.buffer.flush()
"""
"""The first program of B3, in place of ``bw``: a line of the shape of a key, and one that is not
ASCII, as bytes."""

SECOND: Final = """import sys
from pathlib import Path

Path(sys.argv[1]).write_bytes(sys.stdin.buffer.read())
"""
"""The second program of B3, in place of ELA: the bytes it received, in a file of the script's."""


def quoted(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def pipe_line(python: str, first: str, second: str, out: str) -> str:
    return (
        "$ProgressPreference = 'SilentlyContinue'\n"
        "[Console]::Out.WriteLine($PSVersionTable.PSVersion.ToString())\n"
        f"& {quoted(python)} {quoted(first)} | & {quoted(python)} {quoted(second)} {quoted(out)}\n"
    )


def pipe_argv(shell: str, python: str, first: str, second: str, out: str) -> list[str]:
    """The shell without its profile, the line in ``-EncodedCommand`` (B3)."""
    return [
        shell,
        "-NoProfile",
        "-NonInteractive",
        "-EncodedCommand",
        encoded(pipe_line(python, first, second, out)),
    ]


BOM: Final = b"\xef\xbb\xbf"
CLEAN: Final = "sola e intera"
"""B3, answer 62: the 88 characters exact, alone on their line, with its end said (LF or CRLF)."""
WITH_BOM: Final = "intera, con un BOM davanti"
"""The 88 characters whole and one after the other, a BOM in front and nothing else, the end of
the line said: the road is there if who receives takes the BOM away — part two decides."""
BROKEN: Final = "non intera"
SHAPES: Final = (CLEAN, WITH_BOM, BROKEN)


@dataclass(frozen=True)
class Piped:
    """What the second program of B3 received: how the line of the shape of a key arrived — one of
    :data:`SHAPES` —, the bytes in front of it, the end of its line, and what became of the line
    that is not ASCII."""

    size: int
    shape: str
    before: str
    ending: str
    other: str


def bytes_shown(some: bytes) -> str:
    if not some:
        return "nessuno"
    return some.hex(" ") + (" (un BOM)" if some == BOM else "")


def read_pipe(received: bytes | None) -> Piped:
    """The bytes the second program received, judged by the three outcomes of answer 62 — written
    before the PC's numbers, for what the runner of 2026-11-20 showed: a BOM in front."""
    if received is None:
        return Piped(0, BROKEN, "niente", "nessuna", "niente è arrivato")
    lines = received.split(b"\n")
    head = lines[0]
    if len(lines) == 1:
        ending, body = "nessuna", head
    elif head.endswith(b"\r"):
        ending, body = "CRLF", head[:-1]
    else:
        ending, body = "LF", head
    key = KEY_LINE.encode("ascii")
    at = body.find(key)
    if at < 0:
        shape, before = BROKEN, "la riga non c'è"
    else:
        ahead, after = body[:at], body[at + len(key) :]
        before = bytes_shown(ahead)
        if ending == "nessuna" or after:
            shape = BROKEN
        elif not ahead:
            shape = CLEAN
        elif ahead == BOM:
            shape = WITH_BOM
        else:
            shape = BROKEN
    second = lines[1].removesuffix(b"\r") if len(lines) > 1 else b""
    if second == NON_ASCII.encode("utf-8"):
        other = "arriva in UTF-8, intatta"
    else:
        other = f"arriva diversa — i suoi byte: {second.hex(' ') or 'nessuno'}"
    return Piped(len(received), shape, before, ending, other)


def b3(report: Report, machine: Machine, work: Work) -> None:
    report.step("B3 — il tubo: ciò che il primo programma stampa, come arriva al secondo")
    first, second = work.root / "primo.py", work.root / "secondo.py"
    first.write_text(FIRST, encoding="utf-8")
    second.write_text(SECOND, encoding="utf-8")
    report.fact(f"la riga della forma di una chiave: {len(KEY_LINE)} caratteri ASCII, inventata")
    shells = machine.shells()
    measured = 0
    unmeasured: list[str] = []
    clean: list[str] = []
    bommed: list[str] = []
    for name in ("powershell.exe", "pwsh.exe"):
        row = f"B3 {name}"
        where = shells.get(name)
        if where is None:
            report.row(row, "SALTATO", "questa shell non c'è")
            unmeasured.append(f"{name} non c'è")
            continue
        out = work.root / f"tubo-{Path(name).stem}.bin"
        argv = pipe_argv(str(where), sys.executable, str(first), str(second), str(out))
        try:
            ran = machine.run(argv, env=without_module_path(machine.environ), timeout=120.0)
        except OSError as error:
            number = getattr(error, "winerror", None) or error.errno
            launched = Launched(False, error=number, sentence=str(error.strerror or error))
            report.fact(f"{name}: {said_of(launched)}")
            why = "bloccata" if launched.blocked else "non parte"
            report.row(row, "SALTATO", f"non misurata: {why}, con l'errore del sistema com'è")
            unmeasured.append(f"{name} {why}")
            continue
        version = first_line(ran.out, 40) or "?"
        if not out.exists():
            blocked = BLOCKED_SAID.search(f"{ran.err}\n{ran.out}") is not None
            why = "un programma del tubo bloccato" if blocked else "il tubo non ha girato"
            late = ", fermata dallo script al suo tempo" if ran.timed_out else ""
            report.fact(
                f"{name} {version} ({ran.said}): il file del secondo programma non è nato; ciò che "
                f"ha detto: {first_line(ran.err, 300) or 'niente'}"
            )
            report.row(row, "SALTATO", f"non misurata: {why}, uscita {ran.code}{late}")
            unmeasured.append(f"{name} {why}")
            continue
        measured += 1
        piped = read_pipe(out.read_bytes())
        report.fact(
            f"{name} {version} ({ran.said}): {piped.size} byte; prima della "
            f"riga: {piped.before}; la riga: {piped.shape}; fine riga {piped.ending}; la riga non "
            f"ASCII {piped.other}"
        )
        if piped.shape == CLEAN:
            clean.append(name)
            report.row(row, "PASSATO", f"la riga arriva sola e intera, con la fine {piped.ending}")
        elif piped.shape == WITH_BOM:
            bommed.append(name)
            report.row(row, "RIAPRE", f"la riga arriva intera con un BOM davanti ({piped.ending})")
        else:
            report.row(row, "RIAPRE", "la riga non arriva intera in questa shell")
    if clean:
        report.row("B3", "PASSATO", f"la riga arriva sola e intera in {', '.join(clean)}")
    elif bommed:
        report.row(
            "B3",
            "RIAPRE",
            f"nessuna shell è pulita; in {', '.join(bommed)} la riga arriva intera con un BOM "
            "davanti: la strada c'è se chi riceve toglie il BOM — della parte seconda, che cosa "
            "accetta «vault open» (ADR 0063 §3)",
        )
    elif measured:
        report.row(
            "B3",
            "RIAPRE",
            "in nessuna shell misurata la riga arriva intera: la strada della chiave sul PC",
            stops=True,
        )
    else:
        report.row(
            "B3",
            "SALTATO",
            f"nessuna shell è misurata — {'; '.join(unmeasured)}: la misura è da rifare",
        )


def part_b(
    report: Report,
    machine: Machine,
    ask: Callable[[str], str],
    *,
    real: bool,
    work: Work,
    vaults: list[Vault],
) -> None:
    report.say("\n# Parte B — il vault del PC")
    bw = b1(report, machine, work, real=real)
    if bw is None:
        report.row("B2", "SALTATO", "B1 non ha dato un bw da lanciare: il login non si fa")
    else:
        b2(report, ask, bw, vaults, real=real)
    b3(report, machine, work)
    if vaults:
        still_open(report, vaults[0])


FAKE_VAULT: Final = '''"""Il vault finto della misura di M13.11, a secco: non è bw.

Risponde ai comandi che la misura compone, con lo stato in BITWARDENCLI_APPDATA_DIR; un nuovo
unlock chiude le chiavi di prima, come K2 ha misurato sul Mac.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

ADDRESS = "finto@example.invalid"


def host_of(address):
    return urlsplit(address).hostname or ""


def answer(arguments, environment, stdin):
    data = Path(environment["BITWARDENCLI_APPDATA_DIR"])
    data.mkdir(parents=True, exist_ok=True)
    file = data / "data.json"
    state = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}

    def save():
        file.write_text(json.dumps(state), encoding="utf-8")

    save()
    words = [word for word in arguments if word != "--raw"]
    if words == ["--version"]:
        return 0, "0.0.0-finto", ""
    command, rest = words[0], words[1:]
    account = state.get("account")
    open_ = account is not None and environment.get("BW_SESSION") in state.get("keys", [])
    if command == "status":
        if account is None:
            return 0, json.dumps({"serverUrl": None, "status": "unauthenticated"}), ""
        status = "unlocked" if open_ else "locked"
        said = {"serverUrl": state.get("server"), "userEmail": ADDRESS, "status": status}
        return 0, json.dumps(said), ""
    if command == "config":
        if len(rest) == 1:
            return 0, state.get("server") or "https://bitwarden.com", ""
        state["server"] = rest[1]
        save()
        return 0, "Saved setting config.", ""
    if command == "login":
        if account is not None:
            return 1, "", "You are already logged in."
        state["account"] = str(uuid.uuid4())
        key = base64.b64encode(secrets.token_bytes(64)).decode("ascii")
        state["keys"] = [key]
        save()
        return 0, key, ""
    if account is None:
        return 1, "", "You are not logged in."
    if command == "unlock":
        key = base64.b64encode(secrets.token_bytes(64)).decode("ascii")
        state["keys"] = [key]
        save()
        return 0, key, ""
    if command == "lock":
        state["keys"] = []
        save()
        return 0, "Your vault is locked.", ""
    if command == "logout":
        state.clear()
        save()
        return 0, "You have logged out.", ""
    if not open_:
        return 1, "", "Vault is locked."
    items = state.setdefault("items", {})
    if command == "create":
        item = json.loads(base64.b64decode(stdin))
        item["id"] = str(uuid.uuid4())
        items[item["id"]] = item
        save()
        return 0, json.dumps(item), ""
    if command == "list":
        found = list(items.values())
        if "--url" in rest:
            host = host_of(rest[rest.index("--url") + 1])
            found = [
                one for one in found
                if any(host_of(uri["uri"]) == host for uri in one["login"]["uris"])
            ]
        if "--search" in rest:
            term = rest[rest.index("--search") + 1].lower()
            found = [one for one in found if term in one["name"].lower()]
        return 0, json.dumps(found), ""
    if command == "get":
        item = items.get(rest[1])
        if item is None:
            return 1, "", "Not found."
        return 0, {
            "item": json.dumps(item),
            "uri": item["login"]["uris"][0]["uri"],
            "username": item["login"]["username"],
            "password": item["login"]["password"],
        }[rest[0]], ""
    if command == "delete":
        if items.pop(rest[1], None) is None:
            return 1, "", "Not found."
        save()
        return 0, "", ""
    return 1, "", "comando sconosciuto"


if __name__ == "__main__":
    arguments = sys.argv[1:]
    given = sys.stdin.buffer.read() if arguments[:1] == ["create"] else b""
    code, out, err = answer(arguments, dict(os.environ), given)
    sys.stdout.write(out)
    sys.stderr.write(err)
    raise SystemExit(code)
'''
"""The vault of the dry run: a program of the script's, launched with this interpreter in place of
``bw``, with the same environment and the same closed list of commands. Its key is invented at
every login and every unlock; its status carries an address, which the file must not."""


# ---------------------------------------------------------------------------------------------
# Parte C: ciò che i due file del 3 dicembre non dicono (decisione 212)
# ---------------------------------------------------------------------------------------------

A2_REVISION: Final = "1243"
A2_SHA256: Final[Mapping[str, str]] = {
    "node.exe": "ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32",  # noqa: E501  # pragma: allowlist secret — a digest A2 read
    "chrome-headless-shell.exe": "addfa79abb060e1e514e155ed745d4bf96140bca402735958bb4e223aea0b98c",  # noqa: E501  # pragma: allowlist secret — a digest A2 read
    "chrome.exe": "9b07943f834485b43c9d54caea2951c78715f9f07070a80ab6658465ebd3e711",  # noqa: E501  # pragma: allowlist secret — a digest A2 read
}
"""What A2 read on the PC on 2026-12-03 (A:34, A:52, A:36 of its file): C0 holds the files part C
launches to them — the verdict of A3 holds for those files and no others (decision 210, 3)."""
A2_STATUS: Final[Mapping[str, str]] = {
    "node.exe": "Valid",
    "chrome-headless-shell.exe": "NotSigned",
    "chrome.exe": "NotSigned",
}
"""The ``Status`` of their signatures, as A2 read it."""
SANDBOX_SAID: Final = "Sandbox cannot access executable"
"""The sentence A3.1 saw on the first line of Chrome for Testing launched by itself (A:78)."""
CHROMIUM_HEAD: Final = re.compile(r"\[(\d+):\d+:")
"""The head of a line of Chromium's own log, ``[pid:tid:…]``: the number of the process that wrote
it."""
RENDERER: Final = "renderer"
"""The type of a process that draws the pages (``--type=renderer``)."""
LOW: Final = 0x1000
"""The RID of the label of the Low integrity, ``S-1-16-4096``. **Closed for the system**: at Low or
under (Untrusted is ``0``), with a token that is restricted or of an AppContainer."""
INTEGRITY: Final[Mapping[int, str]] = {
    0x0000: "Untrusted",
    0x1000: "Low",
    0x2000: "Medium",
    0x2100: "Medium Plus",
    0x3000: "High",
    0x4000: "System",
}
NOT_CLOSED_SAID: Final = re.compile(r"not sandboxed|unsandboxed|unprotected", re.I)
CLOSED_SAID: Final = re.compile(r"lockdown|untrusted|restricted|appcontainer", re.I)
"""What a line of ``chrome://sandbox`` says of a process, in the words of the rule of C1 — words
from the SPEC's knowledge, not from the repository: the page is written raw for the reviewer."""
SANDBOX_PAGE: Final = "chrome://sandbox"
PAGE_LINES: Final = 80
PAGE_SECONDS: Final = 10.0
HOUR_AND_A_MINUTE: Final = VAULT_OPEN_SECONDS + 60
"""When C2 asks the key the second time: the hour of ADR 0063 §3, and a minute."""
CLOCKS_APART: Final = 60.0
"""More than this between the clock that stops in a sleep and the wall's, and the PC slept: C2
is SALTATO."""
WATCH: Final = 60.0
"""C2 waits a minute at a time, asking the clock — never one wait of an hour."""
ALONE_SECONDS: Final = 60.0
WINDOW_SECONDS: Final = 30.0
HELD_SECONDS: Final = 120.0
"""How long the script waits for the fake node of «C4 chi tiene il job muore» to say it is up."""
D1_PAGE: Final = "/d1"
"""The page D1's window opens: it carries an image of the same server, which only a process that
read the page asks for (decision 246)."""
DRAWN: Final = "/disegnata"
"""The image a page of D1 and E1 carries, at the page's path with this after it."""
D1_DRAWN: Final = D1_PAGE + DRAWN
E1_PAGE: Final = "/e1"
"""The pages of E1: one for each step, with the name of its folder after it."""
"""The image of :data:`D1_PAGE`: its request is how the measure knows the window drew. The request
of the page itself the browser's network service makes, which C1 found outside the sandbox."""
SETTLE_SECONDS: Final = 3.0
"""How long D1 waits, after the page is drawn, before it reads the window's tree."""
PIPE_PREFIX: Final = "\\\\.\\pipe\\ela-misura-m1311-"
REMOTE_PREFIX: Final = "\\\\localhost\\pipe\\ela-misura-m1311-"
REMOTE_SECONDS: Final = 30.0
ERROR_PIPE_CONNECTED: Final = 535

PROCESS_TYPES: Final = """$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
try {
  [Console]::Out.WriteLine($PID)
  foreach ($p in Get-CimInstance Win32_Process) {
    $line = [string]$p.CommandLine
    $type = ''
    $sub = ''
    if ($line -match '--type=([^\\s"]+)') { $type = $Matches[1] }
    if ($line -match '--utility-sub-type=([^\\s"]+)') { $sub = $Matches[1] }
    $name = [System.Uri]::EscapeDataString([string]$p.Name)
    $t = [System.Uri]::EscapeDataString($type)
    $s = [System.Uri]::EscapeDataString($sub)
    $born = ''
    if ($p.CreationDate) { $born = $p.CreationDate.ToUniversalTime().ToFileTimeUtc() }
    $row = '{0} {1} {2} {3} {4} {5}' -f $p.ProcessId, $p.ParentProcessId, $name, $t, $s, $born
    [Console]::Out.WriteLine($row)
  }
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
"""
"""Every process of ``Win32_Process``, with the value of ``--type=`` and ``--utility-sub-type=``
read **inside PowerShell** from its command line: **the command line never leaves PowerShell**, only
the two values; and the birth, as in :data:`PROCESSES` (decision 230 (a))."""


def typed_from(said: str) -> dict[int, Proc]:
    """What :data:`PROCESS_TYPES` printed, by number: the parent, the name, the birth, the type and
    the sub-type — without the PowerShell that listed them; each line split as it is."""
    lines = said.splitlines()
    if not lines or not lines[0].strip().isdigit():
        return {}
    itself = int(lines[0])
    table: dict[int, Proc] = {}
    for line in lines[1:]:
        parts = line.split(" ")
        if len(parts) != 6 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue
        if int(parts[0]) != itself:
            table[int(parts[0])] = Proc(
                int(parts[1]),
                unquote(parts[2]),
                _birth(parts[5]),
                unquote(parts[3]),
                unquote(parts[4]),
            )
    return table


@dataclass(frozen=True)
class Token:
    """A process's token as Windows says it — the RID of its integrity, whether it is restricted,
    whether it is an AppContainer's — and whether the process is in a job."""

    integrity: int
    restricted: bool
    appcontainer: bool
    in_job: bool


@dataclass(frozen=True)
class Seen:
    """One process of the tree of a driver: its number, its name, its type and sub-type, and its
    token — or why it was not read."""

    pid: int
    name: str
    kind: str = ""
    sub: str = ""
    token: Token | Failure | None = None
    birth: int | None = None


def tree_of(root: int, table: Mapping[int, Proc]) -> tuple[list[Seen], list[str]]:
    """The tree of ``root`` by parentage and birth (:func:`tree`), with the types; and the names of
    what was left out because its birth is not said."""
    members, left_out = tree(root, table)
    return [
        Seen(one.pid, one.name, table[one.pid].kind, table[one.pid].sub, birth=one.birth)
        for one in members
    ], left_out


def main_of(tree: Sequence[Seen]) -> Seen | None:
    """The main process of a browser in a tree: the ``chrome.exe`` without a type."""
    return next((one for one in tree if one.name.lower() == CFT_EXE and not one.kind), None)


def browser_lines(log: Path) -> tuple[str, ...] | Failure:
    """What the browser wrote on its stdout and stderr, as the driver logged it with
    ``DEBUG=pw:browser`` (``[pid=N][err] …``) — a :class:`Failure` when no such line reached the
    file: then nothing is said of the sentence of A3.1."""
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        return Failure(f"il registro del driver non si legge ({type(error).__name__})")
    lines = tuple(line for line in text.splitlines() if "[pid=" in line)
    return lines or Failure("nessuna riga del browser nel registro del driver")


@dataclass(frozen=True)
class Sandboxed:
    """C1, one launch: what the browser read, the tree of the driver with the tokens, the page of
    ``chrome://sandbox`` as the browser said it, and the browser's lines as the driver logged
    them."""

    attempt: Attempt
    tree: tuple[Seen, ...] = ()
    page: tuple[str, ...] | Failure = Failure("non letta")
    log: tuple[str, ...] | Failure = Failure("non letto")
    left_out: tuple[str, ...] = ()
    unread: str = ""
    """Why the tree of the driver was not read: then it says nothing of the renderers."""
    command: str = ""
    """E2: the line of the browser's command as the driver logged it (:func:`launching`)."""


@dataclass(frozen=True)
class Alone:
    """C1 (ii): Chrome for Testing by itself as in A3.1 — whether it started, the lines of its
    stderr with the sentence of A3.1, every process seen under it while it ran, and whether it ended
    by itself within :data:`ALONE_SECONDS`."""

    launched: Launched
    lines: tuple[str, ...] = ()
    tree: tuple[Seen, ...] = ()
    ended: bool = False
    left: tuple[str, ...] = ()
    """What the script's own end of it left alone (decision 230 (b))."""
    left_out: tuple[str, ...] = ()


@dataclass(frozen=True)
class Held:
    """C3: who holds the folder of a profile — the names in it, what opening ``lockfile`` said,
    who holds it by number —; what a second launch and the window do to the browser that holds it;
    and the folder after a sound closing."""

    attempt: Attempt
    main: int | None = None
    running: tuple[str, ...] = ()
    opened: str = ""
    holders: tuple[tuple[int, str], ...] | Failure = ()
    second: Attempt | None = None
    second_seconds: float = 0.0
    pages: int = 0
    pages_after_second: int = 0
    alive_after_second: bool | None = None
    window: Launched | None = None
    pages_after_window: int = 0
    alive_after_window: bool | None = None
    after: tuple[str, ...] = ()
    holders_after: tuple[tuple[int, str], ...] | Failure = ()
    left_out: tuple[str, ...] = ()


@dataclass(frozen=True)
class InJob:
    """«C4 nel job»: whether the script's process was in a job already, what the browser read
    inside the job, and for each process of the tree of the driver whether it is in the job."""

    itself: bool | Failure
    attempt: Attempt
    members: tuple[tuple[str, bool | Failure], ...] = ()
    error: str = ""
    refused: str = ""
    left_out: tuple[str, ...] = ()
    """What Windows said when the job could not be made or the driver could not enter it: a fact
    against proposal (b), so RIAPRE — not «not measured»."""


@dataclass(frozen=True)
class Killed:
    """C4, one way of ending a hung browser: the tree before, how many of its processes the script
    suspended, what of it was alive at a reading at least ``GONE_SECONDS`` after, and after the
    script's own cleanup."""

    tree: tuple[Member, ...] = ()
    suspended: int = 0
    left: tuple[Member, ...] = ()
    remaining: tuple[Member, ...] = ()
    error: str = ""
    alone: tuple[str, ...] = ()
    """The members the script did not suspend or terminate, and why: the handle said another
    process (decision 230 (b))."""
    left_out: tuple[str, ...] = ()
    refused: str = ""
    """What the act that ends the browser — the driver terminated, the job closed, the node
    terminated — said when it was not done."""
    unread_after: str = ""
    unread_final: str = ""
    """Why the processes were not read after the end, or after the cleanup: then ``left`` or
    ``remaining`` says nothing."""


@dataclass(frozen=True)
class AfterKill:
    """«C4 la cartella dopo»: the names in the folder, who holds ``lockfile``, and a new launch."""

    names: tuple[str, ...]
    holders: tuple[tuple[int, str], ...] | Failure
    attempt: Attempt


@dataclass(frozen=True)
class Channel:
    """«C5 il canale»: the script's named pipe — what arrived from the same user, what a second
    client and the same name through the network were told, the DACL read back."""

    made: Failure | None
    received: bytes | None = None
    second: str = ""
    remote: str = ""
    dacl: str | Failure = Failure("non letto")


@dataclass(frozen=True)
class Window:
    """D1, the window of the login by hand, alone, on a free folder (decision 246): the launch;
    whether it stayed up to the end of the readings, and how long from the launch; the request of
    the page and the request of its image; the tree with each token, as the system says it; the
    lines of its stderr with the sentence of A3.1; and the script's close, verified."""

    launched: Launched
    stayed: bool = False
    seconds: float = 0.0
    navigated: bool = False
    drawn: bool = False
    tree: tuple[Seen, ...] = ()
    left_out: tuple[str, ...] = ()
    unread: str = ""
    lines: tuple[str, ...] = ()
    closed: Killed | None = None
    title: tuple[str, ...] | Failure | None = None
    """E1: the titles of the window's visible top-level windows, as the system says them."""
    holders: tuple[tuple[int, str], ...] | Failure | None = None
    """E1: who holds ``lockfile`` while the window is up, for the Restart Manager."""


@dataclass(frozen=True)
class WindowFirst:
    """«E3 la finestra prima»: the window launched first; who holds ``lockfile`` before and after
    a launch through the driver on the same folder; what that launch did; whether the window stayed
    up; and the script's close, verified."""

    launched: Launched
    pid: int | None = None
    drawn: bool = False
    holders_before: tuple[tuple[int, str], ...] | Failure | None = None
    """``None`` when not read — the page not drawn —: never «nobody» (decision 300 (d), E:275)."""
    second: Attempt | None = None
    seconds: float = 0.0
    alive_after: bool = False
    holders_after: tuple[tuple[int, str], ...] | Failure | None = None
    closed: Killed | None = None


@dataclass(frozen=True)
class Together:
    """«E7 S1 tutto insieme»: what the browser read; each process of the driver's tree and whether
    it is in the job; the tree with the tokens; the job closed on a healthy browser; and the
    browser's temporary folders, and whether they went."""

    attempt: Attempt
    members: tuple[tuple[str, bool | Failure], ...] = ()
    tree: tuple[Seen, ...] = ()
    killed: Killed | None = None
    temporary: tuple[str, ...] = ()
    removed: bool | None = None
    refused: str = ""
    error: str = ""
    launched: bool = False


def shown_token(token: Token | Failure | None) -> str:
    if token is None:
        return "non letto"
    if isinstance(token, Failure):
        return f"non letto — {token.said}"
    level = INTEGRITY.get(token.integrity, f"0x{token.integrity:04x}")
    return (
        f"integrità {level}, token ristretto {'sì' if token.restricted else 'no'}, AppContainer "
        f"{'sì' if token.appcontainer else 'no'}, in un job {'sì' if token.in_job else 'no'}"
    )


def closed_for_the_system(token: Token | Failure | None) -> bool | None:
    """Whether the system says a process is closed: ``None`` when its token was not read."""
    if not isinstance(token, Token):
        return None
    return token.integrity <= LOW and (token.restricted or token.appcontainer)


def closed_for_the_browser(pid: int, page: tuple[str, ...] | Failure) -> bool | None:
    """What the lines of ``chrome://sandbox`` that carry ``pid`` say of it: ``None`` when none
    does, or none says it in the rule's words."""
    if isinstance(page, Failure):
        return None
    number = re.compile(rf"(?<!\d){pid}(?!\d)")
    lines = [line for line in page if number.search(line)]
    if any(NOT_CLOSED_SAID.search(line) for line in lines):
        return False
    if any(CLOSED_SAID.search(line) for line in lines):
        return True
    return None


def c1_verdict(sandboxed: Sandboxed) -> tuple[str, bool, str]:
    """The rule of C1: every renderer said by at least one source, and closed for every source
    that says it — or S2 stops (RIAPRE), or S2 waits (SALTATO)."""
    if not reads(sandboxed.attempt):
        return (
            "SALTATO",
            False,
            f"il browser non ha letto la pagina: {shown_attempt(sandboxed.attempt)}",
        )
    if sandboxed.unread:
        return "SALTATO", False, f"l'albero del driver non si legge: {sandboxed.unread}"
    renderers = [one for one in sandboxed.tree if one.kind == RENDERER]
    if not renderers:
        return "SALTATO", False, "nessun renderer nell'albero del driver: S2 aspetta"
    unsaid, opened = 0, 0
    for one in renderers:
        said = [
            answer
            for answer in (
                closed_for_the_system(one.token),
                closed_for_the_browser(one.pid, sandboxed.page),
            )
            if answer is not None
        ]
        if not said:
            unsaid += 1
        elif not all(said):
            opened += 1
    if opened:
        return (
            "RIAPRE",
            True,
            f"{opened} renderer su {len(renderers)} non chiusi per una fonte: ELA chiederebbe un "
            "sandbox che non c'è — decide il revisore",
        )
    if unsaid:
        return (
            "SALTATO",
            False,
            f"di {unsaid} renderer su {len(renderers)} nessuna fonte detta: S2 aspetta, e "
            "decide il revisore",
        )
    return "PASSATO", False, f"ogni renderer ({len(renderers)}) è chiuso per ogni fonte che lo dice"


def printed_by(line: str, tree: Sequence[Seen]) -> str:
    """Who wrote a line of Chromium's log: the number at its head, looked for in ``tree``."""
    head = CHROMIUM_HEAD.search(line)
    if head is None:
        return "una riga senza il numero di chi la scrive"
    one = next((seen for seen in tree if seen.pid == int(head.group(1))), None)
    if one is None:
        return "un processo che non è nell'albero letto: non c'era, o la sua nascita non si legge"
    return f"{one.name}, tipo {one.kind or 'il processo principale'}" + (
        f" ({one.sub})" if one.sub else ""
    )


def a_job_left(killed: Killed) -> tuple[str, bool, str]:
    """The rule of the three rows of C4 that end a hung browser. **The script's own cleanup first**:
    what it leaves alive, or cannot verify, is FALLITO whatever the rest — members whose parent was
    terminated are out of the script's tree, and the closing does not see them."""
    if killed.error:
        return "SALTATO", False, f"non misurato: {killed.error}"
    if killed.unread_final:
        return (
            "FALLITO",
            False,
            f"la pulizia dello script non si verifica: i processi non si leggono "
            f"({killed.unread_final})",
        )
    if killed.remaining:
        return "FALLITO", False, "la pulizia dello script lascia dei vivi"
    if killed.refused:
        return (
            "SALTATO",
            False,
            f"non misurato: l'atto che chiude non è avvenuto — {killed.refused}",
        )
    if not killed.suspended:
        return "SALTATO", False, "non misurato: nessun processo del browser si è sospeso"
    if killed.unread_after:
        return (
            "SALTATO",
            False,
            f"i processi non si leggono dopo l'atto che chiude ({killed.unread_after})",
        )
    if killed.left:
        return "RIAPRE", False, f"restano dei vivi almeno {GONE_SECONDS} s dopo"
    return "PASSATO", False, f"non resta niente, almeno {GONE_SECONDS} s dopo"


BUSY: Final = "errore 231"
"""What a client of a named pipe is told while the one instance is connected: «busy», not a
refusal of who it is."""


def window_verdict(window: Window) -> tuple[str, bool, str]:
    """The rule of D1 (decision 246). **FALLITO first**: the script's close leaves something alive,
    or cannot verify it. Then **every measured outcome outside the PASSATO reopens**, and stops the
    window of the login — even if another reading is missing. Then SALTATO for what was not
    read."""
    closed = window.closed
    if closed is not None and closed.unread_final:
        return (
            "FALLITO",
            False,
            f"la chiusura dello script non si verifica: i processi non si leggono "
            f"({closed.unread_final})",
        )
    if closed is not None and closed.remaining:
        return "FALLITO", False, "la chiusura dello script lascia dei vivi"
    if not window.launched.started:
        return (
            "RIAPRE",
            True,
            f"la finestra non parte — errore {window.launched.error}: {window.launched.sentence}",
        )
    renderers = [one for one in window.tree if one.kind == RENDERER]
    opened = [one for one in renderers if closed_for_the_system(one.token) is False]
    outside: list[str] = []
    if not window.stayed:
        outside.append(f"è uscita da sé, con il codice {window.launched.code}")
    if not window.drawn:
        outside.append("la richiesta della pagina non arriva")
    if not window.unread and not renderers:
        outside.append("nessun renderer nell'albero")
    if opened:
        outside.append(f"{len(opened)} renderer su {len(renderers)} non chiusi per il sistema")
    if window.lines:
        outside.append("la frase c'è")
    if outside:
        return "RIAPRE", True, "; ".join(outside) + " — decide il revisore"
    if window.unread:
        return "SALTATO", False, f"l'albero della finestra non si legge: {window.unread}"
    unsaid = [one for one in renderers if closed_for_the_system(one.token) is None]
    if unsaid:
        return (
            "SALTATO",
            False,
            f"di {len(unsaid)} renderer su {len(renderers)} il token non si legge",
        )
    return (
        "PASSATO",
        False,
        f"resta su, la pagina è disegnata, ogni renderer ({len(renderers)}) è chiuso per il "
        "sistema, e la frase non c'è",
    )


def channel_verdict(channel: Channel) -> tuple[str, bool, str]:
    if channel.made is not None:
        return "SALTATO", False, f"la pipe non si crea: {channel.made.said}"
    if isinstance(channel.dacl, Failure):
        return "SALTATO", False, f"il DACL della pipe non si rilegge: {channel.dacl.said}"
    whole = channel.received == KEY_LINE.encode("ascii")
    remote = channel.remote.startswith("rifiutato") and not channel.remote.endswith(BUSY)
    refused = channel.second.startswith("rifiutato") and remote
    alone = len(dacl(channel.dacl)[1]) == 1
    if whole and refused and alone:
        return (
            "PASSATO",
            False,
            "la riga arriva intera; il secondo e quello per la rete sono rifiutati",
        )
    return "RIAPRE", False, "il canale non fa ciò che la proposta (i) vuole"


@dataclass
class Opened:
    """C2: the vault of part C, opened when the hour starts."""

    vault: Vault
    monotonic: float
    wall: float


def c0(report: Report, machine: Machine, found: Found, *, row: str = "C0") -> None:
    """C0, and D0 as C0 (decision 246): the files the part launches are those of A2."""
    part = row[0]
    report.step(f"{row} — i file che la parte {part} lancia sono quelli di A2")
    registry, how = machine.registry()
    if fenced(registry, machine.environ):
        raise FenceBroken("il registro di Playwright è sotto la cartella del Chrome installato")
    found.registry = registry
    report.fact(f"il registro di Playwright: {registry} ({how})")
    revisions = dict(machine.lock())
    places = {
        "chrome.exe": ("chromium", CFT_EXE),
        "chrome-headless-shell.exe": ("chromium-headless-shell", SHELL_EXE),
    }
    paths: dict[str, Path | None] = {}
    for label, (name, exe) in places.items():
        revision = revisions.get(name)
        report.fact(f"{name}: revisione {revision} nel lock (A2: {A2_REVISION})")
        folder = registry / f"{name.replace('-', '_')}-{revision}"
        paths[label] = next((p for p in machine.pe_files(folder) if p.name == exe), None)
    node = machine.node()
    paths["node.exe"] = node if machine.is_file(node) else None
    found.cft, found.shell, found.node = (
        paths["chrome.exe"],
        paths["chrome-headless-shell.exe"],
        paths["node.exe"],
    )
    there = [path for path in paths.values() if path is not None]
    facts = machine.file_facts(there) if there else {}
    if isinstance(facts, Failure):
        report.row(row, "SALTATO", f"i file non si leggono: {facts.said}")
        return
    missing = [label for label, path in paths.items() if path is None]
    other = []
    for label, path in paths.items():
        if path is None:
            continue
        one = facts.get(path)
        if one is None:
            missing.append(label)
            continue
        same = one.sha256 == A2_SHA256[label] and one.status == A2_STATUS[label]
        report.fact(
            f"{label}: sha256 {one.sha256}, firma {one.status} — "
            + ("gli stessi di A2" if same else "DIVERSI da A2")
        )
        if not same:
            other.append(label)
    if any(revisions.get(name) != A2_REVISION for name, _ in places.values()):
        other.append("la revisione del lock")
    if missing:
        report.row(row, "SALTATO", f"non c'è: {', '.join(missing)}")
    elif other:
        report.row(
            row,
            "RIAPRE",
            f"diversi da A2: {', '.join(other)} — A2 e A3 si rifanno sui file nuovi prima "
            "della prova",
        )
    else:
        report.row(
            row,
            "PASSATO",
            f"gli stessi file di A2: il verdetto di A3 vale per ciò che {part} lancia",
        )


def c1(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    url = pages.url("/")
    report.fact(
        f"le opzioni dell'adapter del profilo: {' '.join(LAUNCH_ARGUMENTS)} "
        f"{reports_in(Path('<cartella>'))}; "
        "chromium_sandbox: sì"
    )
    first: Sandboxed | None = None
    for window in (False, True):
        label = "con la finestra" if window else "senza finestra"
        report.step(f"C1 {label} — il sandbox del browser del profilo, come lo lancia ELA")
        row = f"C1 {label}"
        if found.cft is None:
            report.row(row, "SALTATO", "Chrome for Testing non c'è (C0)")
            continue
        sandboxed = machine.sandboxed(
            url, work.profile(f"c1-{'finestra' if window else 'senza'}"), window=window
        )
        if not window:
            first = sandboxed
        report.fact(f"la pagina di loopback: {shown_attempt(sandboxed.attempt)}")
        if sandboxed.unread:
            report.fact(f"l'albero del driver: non letto — {sandboxed.unread}")
        if sandboxed.left_out:
            report.fact(
                f"lasciati fuori dall'albero, la nascita non si legge: "
                f"{names_counted(sandboxed.left_out)}"
            )
        for one in sandboxed.tree:
            kind = one.kind or ("il processo principale" if one.name.lower() == CFT_EXE else "—")
            browser = closed_for_the_browser(one.pid, sandboxed.page)
            said = {True: "chiuso", False: "NON chiuso", None: "non detto"}[browser]
            report.fact(
                f"{one.name}, tipo {kind}{f' ({one.sub})' if one.sub else ''}: il sistema — "
                f"{shown_token(one.token)}; chrome://sandbox — {said}"
            )
        if isinstance(sandboxed.page, Failure):
            report.fact(f"chrome://sandbox: non letta — {sandboxed.page.said}")
        else:
            report.fact(f"chrome://sandbox, com'è ({len(sandboxed.page)} righe):")
            for line in sandboxed.page:
                report.fact(f"  | {line}")
        word, stops, text = c1_verdict(sandboxed)
        report.row(row, word, text, stops=stops)
    report.step("C1 la riga — «Sandbox cannot access executable», e chi la scrive")
    if first is None or found.cft is None:
        report.row("C1 la riga", "SALTATO", "il lancio di C1 senza finestra non c'è stato")
        return
    if isinstance(first.log, Failure):
        report.fact(f"(i) lo stderr del browser: {first.log.said}")
    else:
        said = [line for line in first.log if SANDBOX_SAID in line]
        report.fact(
            f"(i) le righe del browser nello stderr del driver: {len(first.log)}; con la frase: "
            f"{len(said)}"
        )
        for line in said:
            report.fact(f"  | {first_line(line, 300)} — scritta da {printed_by(line, first.tree)}")
    alone = machine.alone(found.cft, work.profile("c1-da-solo"))
    report.fact(f"(ii) Chrome for Testing da solo, come in A3.1: {said_of(alone.launched)}")
    report.fact(
        f"(ii) finito da sé entro {ALONE_SECONDS:.0f} s: "
        + ("sì" if alone.ended else "no, l'ha fermato lo script")
    )
    for line in alone.lines:
        report.fact(f"  | {first_line(line, 300)} — scritta da {printed_by(line, alone.tree)}")
    for why in alone.left:
        report.fact(f"(ii) lasciato stare: {why}")
    if alone.left_out:
        report.fact(
            f"(ii) lasciati fuori dall'albero, la nascita non si legge: "
            f"{names_counted(alone.left_out)}"
        )
    if not alone.lines:
        report.fact("(ii) la frase non compare nello stderr")
    if isinstance(first.log, Failure):
        report.row("C1 la riga", "SALTATO", "lo stderr del browser non è arrivato al file")
    elif any(SANDBOX_SAID in line for line in first.log):
        report.row("C1 la riga", "RIAPRE", "la frase compare anche nel lancio di ELA")
    else:
        report.row("C1 la riga", "PASSATO", "la frase non compare nel lancio di ELA")


def c2_open(
    report: Report,
    ask: Callable[[str], str],
    machine: Machine,
    work: Work,
    made: list[Vault],
    *,
    real: bool,
) -> Opened | None:
    """C2, the start: a data folder of the measure's own, the server, ``bw login --raw`` with the
    terminal left to ``bw``, and the first of the two checks — the hour starts here."""
    bw = b1(report, machine, work, real=real, row="C2 il programma")
    if bw is None:
        report.row("C2", "SALTATO", "nessun bw da lanciare: il vault non si apre")
        return None
    report.step("C2 — una cartella dei dati nuova, il server, e bw login")
    if bw.status() != "unauthenticated" or not (bw.data / "data.json").exists():
        report.row(
            "C2", "SALTATO", "la cartella dei dati della misura non è nuova, o bw non la scrive"
        )
        return None
    made.append(Vault(bw))
    vault = made[0]
    region = "" if real else "com"
    while region not in SERVERS:
        region = ask("L'account sta su bitwarden.com o su bitwarden.eu? (com/eu) ").strip().lower()
    address, host = SERVERS[region]
    if address is not None:
        bw.run("config", "server", address)
    if bw.server() != host:
        report.row("C2", "SALTATO", f"il server di bw non è {host}: niente login")
        return None
    report.fact(f"il server di bw: {host}")
    if real:
        report.say(
            "    Per tutta la misura — più di un'ora — non usare bw su questo PC: un tuo unlock "
            "chiuderebbe la chiave della misura (K2). Bitwarden può chiederti un codice arrivato "
            "per email: lo scrivi dentro bw, come la password."
        )
        ask("Premi Invio quando sei pronto a scrivere dentro bw: ")
    key = a_key(report, ask, bw, "login", real=real)
    if key is None:
        report.row("C2", "SALTATO", "bw login non ha dato una chiave: il vault non si è aperto")
        return None
    vault.keys.append(key)
    monotonic, wall = machine.clock()
    vault.unlocked_at = monotonic
    first = bw.status(key)
    report.fact(f"il primo controllo, subito: la chiave dice {first}")
    if real:
        yes_or_no(
            ask, report, "bw ti ha chiesto un codice arrivato per email, da dispositivo nuovo?"
        )
    if first != "unlocked":
        report.row("C2", "SALTATO", "la chiave non apre il vault al primo controllo")
        return None
    return Opened(vault, monotonic, wall)


def c2_check(report: Report, machine: Machine, opened: Opened | None, *, real: bool) -> None:
    """C2, the end: nothing touched the key since the first check; the second check, an hour and
    a minute after the login — or, a secco, at once."""
    report.step("C2 — K3 nella sostanza: la chiave, non usata, dopo l'ora")
    if opened is None:
        return
    due = HOUR_AND_A_MINUTE if real else 0
    if real:
        monotonic, wall = machine.clock()
        rest = max(0.0, due - (monotonic - opened.monotonic))
        at = datetime.fromtimestamp(wall + rest)
        report.say(
            f"    Il secondo controllo della chiave sarà alle {at:%H:%M} di questo PC. Fino ad "
            "allora non usare bw, e non chiudere questa finestra con la X: per fermare, Ctrl-C."
            if rest
            else "    Il secondo controllo della chiave è adesso: l'ora è passata durante C1–C5."
        )
    awake = machine.awake(True) if real else None
    if isinstance(awake, Failure):
        report.fact(f"il PC tenuto sveglio: no — {awake.said}")
    try:
        while machine.clock()[0] - opened.monotonic < due:
            machine.pause(min(WATCH, due - (machine.clock()[0] - opened.monotonic)))
    finally:
        if real:
            machine.awake(False)
    monotonic, wall = machine.clock()
    passed, on_the_wall = monotonic - opened.monotonic, wall - opened.wall
    state = opened.vault.bw.status(opened.vault.key)
    report.fact(
        f"il secondo controllo: {passed:.0f} s dopo il login sull'orologio monotono, "
        f"{on_the_wall:.0f} s su quello da parete; la chiave dice {state}"
    )
    if not real:
        report.row(
            "C2", "SALTATO", "a secco: nessuna attesa, e il vault è quello finto dello script"
        )
    elif abs(on_the_wall - passed) > CLOCKS_APART:
        report.row("C2", "SALTATO", "fra i due orologi più di un minuto: il PC ha dormito")
    elif state == "unlocked":
        report.row(
            "C2",
            "PASSATO",
            f"la chiave vale dopo {passed:.0f} s senza nessun uso: l'ora di ADR 0063 §3 resta",
        )
    elif state == "locked":
        report.row(
            "C2",
            "RIAPRE",
            "la chiave è caduta da sola prima dell'ora: l'ora e la chiusura di ADR 0063 §3, sul PC",
        )
    else:
        report.row("C2", "SALTATO", f"bw non dice né unlocked né locked ({state})")


def c3(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("C3 — chi tiene la cartella del profilo, un secondo lancio, e la finestra")
    if found.cft is None:
        for row in ("C3 chi la tiene", "C3 un secondo lancio", "C3 la finestra"):
            report.row(row, "SALTATO", "Chrome for Testing non c'è (C0)")
        return
    held_rows(report, machine.held(pages.url("/"), work.profile("c3"), found.cft), "C3")


def held_rows(report: Report, held: Held, prefix: str) -> None:
    """The three rows of C3 — and of E3 (decision 270), with the same rule: who holds the folder, a
    second launch, and the window on a held folder."""
    first, second_row, window_row = (
        f"{prefix} chi la tiene",
        f"{prefix} un secondo lancio",
        f"{prefix} la finestra",
    )
    report.fact(f"il primo lancio: {shown_attempt(held.attempt)}")
    if not reads(held.attempt):
        for row in (first, second_row, window_row):
            report.row(row, "SALTATO", "il primo browser non ha letto la pagina")
        return
    report.fact(f"mentre gira, nella cartella: {', '.join(held.running) or 'niente'}")
    report.fact(f"lockfile aperto in lettura: {held.opened}")
    holders = held.holders
    shown = "non letti — " + holders.said if isinstance(holders, Failure) else counted(holders)
    report.fact(f"chi tiene lockfile, per il Restart Manager: {shown}")
    is_main = not isinstance(holders, Failure) and [pid for pid, _ in holders] == [held.main]
    report.fact(
        "è il processo principale del browser: "
        + (
            "non si sa — chi la tiene, o il processo principale, non si legge"
            if isinstance(holders, Failure) or held.main is None
            else ("sì" if is_main else "no")
        )
    )
    after = held.holders_after
    report.fact(f"dopo la chiusura, nella cartella: {', '.join(held.after) or 'niente'}")
    report.fact(
        "dopo la chiusura, chi tiene lockfile: "
        + ("non letti — " + after.said if isinstance(after, Failure) else counted(after))
    )
    if isinstance(holders, Failure) or isinstance(after, Failure) or held.main is None:
        report.row(
            first,
            "SALTATO",
            "il Restart Manager non risponde, o il processo principale non si trova",
        )
    elif is_main and not after:
        report.row(
            first,
            "PASSATO",
            "chi tiene la cartella si legge per pid, prima di lanciare",
        )
    else:
        report.row(
            first,
            "RIAPRE",
            "chi tiene la cartella, su Windows, si legge per un'altra strada",
        )
    if held.left_out:
        report.fact(
            f"lasciati fuori dall'albero, la nascita non si legge: {names_counted(held.left_out)}"
        )
    second = held.second or Attempt(None, "nessun lancio", "")
    report.fact(
        f"un secondo lancio sulla stessa cartella: {shown_attempt(second)}, in "
        f"{held.second_seconds:.1f} s; il primo vivo: {yes_no_unread(held.alive_after_second)}; "
        f"le sue pagine: {held.pages} prima, "
        f"{held.pages_after_second} dopo"
    )
    if held.second is None:
        report.row(second_row, "SALTATO", "non c'è stato")
    elif held.alive_after_second is None:
        report.row(
            second_row,
            "SALTATO",
            "non si legge se il primo è vivo: il suo processo principale non si trova, o i "
            "processi non si leggono",
        )
    elif not reads(second) and held.alive_after_second and held.pages_after_second == held.pages:
        report.row(second_row, "PASSATO", "il secondo non legge, e il primo resta com'era")
    else:
        report.row(
            second_row,
            "RIAPRE",
            "due browser sulla stessa cartella, o il primo toccato",
        )
    if held.window is None:
        report.row(window_row, "SALTATO", "non c'è stata")
        return
    report.fact(
        f"la finestra del login, lanciata com'è: {said_of(held.window)}; il primo vivo: "
        f"{yes_no_unread(held.alive_after_window)}; le sue pagine dopo: "
        f"{held.pages_after_window}"
    )
    if not held.window.started:
        report.row(window_row, "SALTATO", "la finestra non parte")
    elif held.alive_after_window is None:
        report.row(window_row, "SALTATO", "non si legge se il primo è vivo")
    elif (
        not held.window.timed_out
        and held.alive_after_window
        and held.pages_after_window == held.pages_after_second
    ):
        report.row(
            window_row,
            "PASSATO",
            "la finestra non apre niente nel browser che tiene la cartella",
        )
    else:
        report.row(window_row, "RIAPRE", "la finestra tocca il browser che tiene la cartella")


def yes_no_unread(answer: bool | None) -> str:
    return {True: "sì", False: "no", None: "non letto"}[answer]


def c4(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    rows = (
        "C4 nel job",
        "C4 appeso, il driver solo",
        "C4 appeso, il job chiuso",
        "C4 chi tiene il job muore",
        "C4 la cartella dopo",
    )
    report.step("C4 — l'uccisione al limite su Windows: il Job Object, con un browser appeso")
    if found.cft is None:
        for row in rows:
            report.row(row, "SALTATO", "Chrome for Testing non c'è (C0)")
        return
    url = pages.url("/")
    in_job_row(report, machine.in_a_job(url, work.profile("c4-nel-job")), "C4 nel job")
    folder = work.profile("c4-job-chiuso")
    for row, how, place in (
        ("C4 appeso, il driver solo", "driver", work.profile("c4-driver")),
        ("C4 appeso, il job chiuso", "job", folder),
        ("C4 chi tiene il job muore", "holder", work.profile("c4-nodo")),
    ):
        killed_row(report, row, machine.hung(url, place, how=how))
    after_kill_row(report, machine, url, folder)


def in_job_row(report: Report, inside: InJob, row: str) -> None:
    """«C4 nel job» — and «E4 nel job», with the same rule."""
    itself = inside.itself
    report.fact(
        "il processo dello script, prima: "
        + (
            f"non letto — {itself.said}"
            if isinstance(itself, Failure)
            else ("in un job" if itself else "in nessun job")
        )
    )
    report.fact(f"nel job, il browser: {shown_attempt(inside.attempt)}")
    if inside.left_out:
        report.fact(
            f"lasciati fuori dall'albero, la nascita non si legge: {names_counted(inside.left_out)}"
        )
    outside = [name for name, there in inside.members if there is False]
    unread = [name for name, there in inside.members if isinstance(there, Failure)]
    report.fact(
        f"l'albero del driver nel job: {len(inside.members) - len(outside) - len(unread)} su "
        f"{len(inside.members)}"
    )
    if inside.refused:
        report.row(row, "RIAPRE", f"il job non regge: {inside.refused}")
    elif inside.error:
        report.row(row, "SALTATO", f"non misurato: {inside.error}")
    elif not reads(inside.attempt) or outside:
        report.row(row, "RIAPRE", "il browser non legge nel job, o un suo processo ne è fuori")
    elif unread or not inside.members:
        report.row(row, "SALTATO", "non si legge per ogni processo se è nel job")
    else:
        report.row(row, "PASSATO", "legge la pagina, e ogni processo dell'albero è nel job")


def after_kill_row(report: Report, machine: Machine, url: str, folder: Path) -> None:
    """«C4 la cartella dopo»."""
    if report.rows.get("C4 appeso, il job chiuso", Verdict("SALTATO")).word == "SALTATO":
        report.row("C4 la cartella dopo", "SALTATO", "la riga prima non c'è stata")
        return
    after = machine.after_kill(url, folder)
    report.fact(f"dopo l'uccisione, nella cartella: {', '.join(after.names) or 'niente'}")
    report.fact(
        "dopo l'uccisione, chi tiene lockfile: "
        + (
            "non letti — " + after.holders.said
            if isinstance(after.holders, Failure)
            else counted(after.holders)
        )
    )
    report.fact(f"un lancio nuovo sulla stessa cartella: {shown_attempt(after.attempt)}")
    if reads(after.attempt):
        report.row(
            "C4 la cartella dopo", "PASSATO", "il lock di un browser ucciso non tiene niente"
        )
    else:
        report.row(
            "C4 la cartella dopo",
            "RIAPRE",
            "il lancio nuovo non legge: il lock dopo un'uccisione, su Windows",
        )


def killed_row(report: Report, row: str, killed: Killed) -> None:
    """One row of C4 that ends a hung browser — and D2 —: what was before, what is alive after the
    act that ends it and after the script's own cleanup, and the word of :func:`a_job_left`."""
    report.fact(f"{row} — l'albero prima: {counted(killed.tree)}; sospesi: {killed.suspended}")
    if killed.refused:
        report.fact(f"{row} — l'atto che chiude non è avvenuto: {killed.refused}")
    report.fact(
        f"{row} — vivi almeno {GONE_SECONDS} s dopo: "
        + (f"non letti — {killed.unread_after}" if killed.unread_after else counted(killed.left))
    )
    report.fact(
        f"{row} — vivi dopo la pulizia dello script: "
        + (
            f"non letti — {killed.unread_final}"
            if killed.unread_final
            else counted(killed.remaining)
        )
    )
    if killed.left_out:
        report.fact(
            f"{row} — lasciati fuori dall'albero, la nascita non si legge: "
            f"{names_counted(killed.left_out)}"
        )
    for why in killed.alone:
        report.fact(f"{row} — lasciato stare: {why}")
    word, stops, text = a_job_left(killed)
    report.row(row, word, text, stops=stops)


def uv_line(python: str, first: str, uv: str, second: str, out: str) -> str:
    return (
        "$ProgressPreference = 'SilentlyContinue'\n"
        "[Console]::Out.WriteLine($PSVersionTable.PSVersion.ToString())\n"
        f"Set-Location -LiteralPath {quoted(str(ROOT))}\n"
        f"& {quoted(python)} {quoted(first)} | & {quoted(uv)} run --no-sync python "
        f"{quoted(second)} {quoted(out)}\n"
    )


def uv_argv(shell: str, python: str, first: str, uv: str, second: str, out: str) -> list[str]:
    return [
        shell,
        "-NoProfile",
        "-NonInteractive",
        "-EncodedCommand",
        encoded(uv_line(python, first, uv, second, out)),
    ]


def c5(report: Report, machine: Machine, work: Work) -> None:
    report.step("C5 — la strada della chiave fino al processo del nodo")
    first, second = work.root / "primo.py", work.root / "secondo.py"
    first.write_text(FIRST, encoding="utf-8")
    second.write_text(SECOND, encoding="utf-8")
    shell = machine.shells().get("powershell.exe")
    uv = env_get(machine.environ, "UV")
    if shell is None or not uv:
        why = (
            "powershell.exe non c'è"
            if shell is None
            else "la variabile UV non c'è: lo script non è partito da uv run"
        )
        report.row("C5 il tubo fino a uv", "SALTATO", why)
    else:
        out = work.root / "tubo-uv.bin"
        argv = uv_argv(str(shell), sys.executable, str(first), uv, str(second), str(out))
        try:
            ran = machine.run(argv, env=without_module_path(machine.environ), timeout=180.0)
        except OSError as error:
            number = getattr(error, "winerror", None) or error.errno
            report.row(
                "C5 il tubo fino a uv", "SALTATO", f"powershell.exe non parte — errore {number}"
            )
            ran = None
        if ran is not None and not out.exists():
            report.fact(
                f"il file del secondo programma non è nato ({ran.said}): "
                f"{first_line(ran.err, 300) or 'niente'}"
            )
            report.row("C5 il tubo fino a uv", "SALTATO", "non misurata: il tubo non ha girato")
        elif ran is not None:
            piped = read_pipe(out.read_bytes())
            report.fact(
                f"powershell.exe {first_line(ran.out, 40) or '?'} → uv run: {piped.size} byte; "
                f"prima della riga: {piped.before}; la riga: {piped.shape}; fine riga "
                f"{piped.ending}; la riga non ASCII {piped.other}"
            )
            if piped.shape == CLEAN:
                report.row(
                    "C5 il tubo fino a uv",
                    "PASSATO",
                    f"la riga arriva sola e intera, con la fine {piped.ending}",
                )
            else:
                report.row(
                    "C5 il tubo fino a uv",
                    "RIAPRE",
                    f"la riga arriva {piped.shape}: il ricevente non passa da uv run",
                )
    channel = machine.channel()
    if channel.made is None:
        arrived = (
            "intera"
            if channel.received == KEY_LINE.encode("ascii")
            else (
                "niente" if channel.received is None else f"diversa, {len(channel.received)} byte"
            )
        )
        report.fact(f"dallo stesso utente, la riga inventata arriva: {arrived}")
        report.fact(f"un secondo cliente, con il primo connesso: {channel.second}")
        report.fact(f"lo stesso nome per la rete, \\\\localhost: {channel.remote}")
        shown = channel.dacl.said if isinstance(channel.dacl, Failure) else dacl_shown(channel.dacl)
        report.fact(f"il DACL della pipe, riletto: {shown}")
    word, stops, text = channel_verdict(channel)
    report.row("C5 il canale", word, text, stops=stops)


def part_c(
    report: Report,
    machine: Machine,
    ask: Callable[[str], str],
    *,
    real: bool,
    work: Work,
    pages: Pages | None,
    vaults: list[Vault],
) -> None:
    report.say("\n# Parte C — ciò che i due file del 3 dicembre non dicono")
    found = Found()
    c0(report, machine, found)
    said_left(report, machine)
    opened = c2_open(report, ask, machine, work, vaults, real=real)
    said_left(report, machine)
    if real and pages is not None:
        for step in (c1, c3, c4):
            step(report, machine, found, work, pages)
            said_left(report, machine)
    else:
        report.step("C1, C3 e C4 — a secco")
        report.skipped("a secco: nessun browser lanciato, nessun processo sospeso, nessun job")
    c5(report, machine, work)
    said_left(report, machine)
    c2_check(report, machine, opened, real=real)


D1_ROW: Final = "D1 la finestra"
D2_ROW: Final = "D2 chi tiene il job muore"
WINDOW_OF_THE_LOGIN: Final = "la finestra del login, non S2"
"""What a RIAPRE of D1 stops (decision 246): the code of (h) in S2, and not S2."""


def d1(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("D1 — la finestra del login, da sola, su una cartella libera")
    if found.cft is None:
        report.row(D1_ROW, "SALTATO", "Chrome for Testing non c'è (D0)")
        return
    report.fact(
        "lanciata com'è lanciata la finestra del login a mano: --user-data-dir=<cartella> "
        f"{reports_in(Path('<cartella>'))} {' '.join(WINDOW_ARGUMENTS)}; le preferenze come le "
        "scrive _prepared; l'ambiente chiuso con il PATH vuoto (risposta 238)"
    )
    report.fact(
        "le sole differenze dal lancio del prodotto: l'indirizzo, una pagina dello script su "
        "127.0.0.1; lo stderr, in un file dello script"
    )
    window = machine.window_alone(found.cft, work.profile("d1-finestra"), pages)
    window_facts(report, window)
    word, stops, text = window_verdict(window)
    report.row(D1_ROW, word, text, stops=stops, stopping=WINDOW_OF_THE_LOGIN)


def window_facts(report: Report, window: Window) -> None:
    """What D1 says of a window launched alone — and E1, of each of its steps."""
    report.fact(f"il lancio: {said_of(window.launched)}")
    if window.launched.started:
        stayed = "sì" if window.stayed else f"no — è uscita da sé, codice {window.launched.code}"
        report.fact(f"resta su: {stayed} ({window.seconds:.1f} s dal lancio)")
        report.fact(
            "la richiesta della pagina, dal servizio di rete: "
            + ("arrivata" if window.navigated else "non arrivata")
            + "; la richiesta della sua immagine, da chi ha letto la pagina: "
            + ("arrivata" if window.drawn else "non arrivata")
        )
    if window.unread:
        report.fact(f"l'albero della finestra: non letto — {window.unread}")
    if window.left_out:
        report.fact(
            f"lasciati fuori dall'albero, la nascita non si legge: {names_counted(window.left_out)}"
        )
    for one in window.tree:
        kind = one.kind or ("il processo principale" if one.name.lower() == CFT_EXE else "—")
        report.fact(
            f"{one.name}, tipo {kind}{f' ({one.sub})' if one.sub else ''}: il sistema — "
            f"{shown_token(one.token)}"
        )
    report.fact("chrome://sandbox: senza un driver non si legge — la fonte è una sola, il sistema")
    report.fact(f"le righe con la frase, nel suo stderr: {len(window.lines)}")
    for line in window.lines:
        report.fact(f"  | {first_line(line, 300)} — scritta da {printed_by(line, window.tree)}")
    if window.closed is not None:
        closed = window.closed
        for why in closed.alone:
            report.fact(f"la chiusura — lasciato stare: {why}")
        report.fact(
            "vivi dopo la chiusura dello script: "
            + (
                f"non letti — {closed.unread_final}"
                if closed.unread_final
                else counted(closed.remaining)
            )
        )


def d2(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("D2 — «C4 chi tiene il job muore», con il nodo finto riparato")
    if found.cft is None:
        report.row(D2_ROW, "SALTATO", "Chrome for Testing non c'è (D0)")
        return
    killed_row(report, D2_ROW, machine.hung(pages.url("/"), work.profile("d2-nodo"), how="holder"))


def part_d(
    report: Report, machine: Machine, *, real: bool, work: Work, pages: Pages | None
) -> None:
    report.say("\n# Parte D — la finestra del login su una cartella libera, e il nodo che muore")
    found = Found()
    c0(report, machine, found, row="D0")
    said_left(report, machine)
    if real and pages is not None:
        for step in (d1, d2):
            step(report, machine, found, work, pages)
            said_left(report, machine)
    else:
        report.step("D1 e D2 — a secco")
        report.skipped("a secco: nessun browser lanciato, nessuna finestra, nessun job")


# ---------------------------------------------------------------------------------------------
# Parte E — il Chrome installato, con una cartella di ELA (decisione 270)
# ---------------------------------------------------------------------------------------------

LAUNCHES: Final = (
    (
        "Pc.run",
        "Popen",
        "un programma per percorso — node.exe, ffmpeg, powershell.exe, bw.exe, e il lancio da solo "
        "di A3.1 e A3.3, i cui argomenti portano --user-data-dir su una cartella dello script",
    ),
    ("Pc._launched", "launch", "lo shell, con la cartella temporanea del driver"),
    ("Pc._launched", "launch_persistent_context", "una cartella dello script (work.profile)"),
    ("Pc.shell_title.work", "launch", "lo shell, con la cartella temporanea del driver"),
    ("Pc.cft_title.work", "launch_persistent_context", "una cartella dello script"),
    ("Pc.cookie_twice.work", "launch_persistent_context", "una cartella dello script, la prima"),
    ("Pc.cookie_twice.work", "launch_persistent_context", "la stessa cartella, la seconda"),
    (
        "Pc.sandboxed.work",
        "launch",
        "E2 senza account: la cartella del driver, sotto TEMP e TMP in una cartella dello script",
    ),
    ("Pc.sandboxed.work", "launch_persistent_context", "C1 ed E2: una cartella dello script"),
    ("Pc.alone", "Popen", "C1 (ii): --user-data-dir su una cartella dello script"),
    (
        "Pc._window",
        "Popen",
        "C3 ed E3: la cartella tenuta, dello script; per il Chrome installato window_argv",
    ),
    (
        "Pc.held.second.work",
        "launch_persistent_context",
        "C3 ed E3: la stessa cartella dello script",
    ),
    ("Pc.held.work", "launch_persistent_context", "C3 ed E3: una cartella dello script"),
    ("Pc.in_a_job.work", "launch_persistent_context", "C4 ed E4: una cartella dello script"),
    ("Pc.hung.work", "launch_persistent_context", "C4 ed E4: una cartella dello script"),
    ("Pc.window_alone", "Popen", "D1 ed E1: window_argv, --user-data-dir prima, sempre"),
    ("Pc.window_first", "Popen", "E3 la finestra prima: window_argv, --user-data-dir prima"),
    (
        "Pc.window_first.second.work",
        "launch_persistent_context",
        "E3 la finestra prima: la stessa cartella dello script",
    ),
    (
        "Pc.s1_together.work",
        "launch",
        "E7: la cartella del driver, sotto TEMP e TMP in una cartella dello script",
    ),
    ("Pc.timed.work", "launch_persistent_context", "E6: una cartella dello script"),
    (
        "Pc.timed.work",
        "launch",
        "E6: la cartella del driver, sotto TEMP e TMP in una cartella dello script",
    ),
    ("a3_1", "launch", "la funzione dello script: Pc.run, con --user-data-dir per i browser"),
    ("a3_3", "launch", "la funzione dello script: Pc.run, con --user-data-dir"),
    ("holder.work", "launch_persistent_context", "C4, D2 ed E4: la cartella che lo script dà"),
    ("holder_started", "Popen", "il nodo finto: un interprete, non un browser"),
)
"""**Every call of the script that starts a program**, at closed world (decision 267 (b)): the
function it is in, the call, and why the folder of a browser it starts is the script's — or why
it starts no browser. ``tests/scripts/test_misura_m13_11.py`` walks the script and finds these and
no other: a new launch makes it red until its folder is said here."""

E0_ROW: Final = "E0"
E1_ROW: Final = "E1 la finestra"
E2_PROFILE: Final = "E2 con il profilo"
E2_EMPTY: Final = "E2 senza account"
E5_ROW: Final = "E5 il Chrome di Tommaso"
E6_ROW: Final = "E6 il tempo"
E_ROWS: Final = (
    E0_ROW,
    E1_ROW,
    E2_PROFILE,
    E2_EMPTY,
    "E3 chi la tiene",
    "E3 un secondo lancio",
    "E3 la finestra",
    "E3 la finestra prima",
    "E4 nel job",
    "E4 appeso, il job chiuso",
    "E4 chi tiene il job muore",
    E5_ROW,
    "E7 S1 tutto insieme",
    E6_ROW,
)
E3_FIRST: Final = "E3 la finestra prima"
E7_ROW: Final = "E7 S1 tutto insieme"
WINDOW_AND_S2: Final = "la finestra del login e S2"
"""What a RIAPRE of E1 stops (decision 262): S2 goes to the merge with its window."""


def e0(report: Report, machine: Machine, found: Found) -> None:
    """E0: the installed Chrome at the exact paths of A2 — of the one of ``%ProgramFiles%`` the
    size, the sha256, the signature and the version —, and the driver's ``node.exe`` against A2.
    **Nothing of E is launched** unless that Chrome is there, ``Valid``, signed by Google."""
    report.step("E0 — che cosa c'è: il Chrome installato, e node.exe del driver")
    target: Path | None = None
    for name, place in chrome_places(machine.environ):
        if place is None:
            report.fact(f"il Chrome installato, %{name}%: la variabile non c'è")
            continue
        there = machine.is_file(place)
        report.fact(f"il Chrome installato, {place}: {"c'è" if there else "non c'è"}")
        if there and (name, *place.parts[-4:]) == PROGRAM_FILES_CHROME:
            target = place
    if target is None:
        report.row(E0_ROW, "SALTATO", "il Chrome di %ProgramFiles% non c'è: niente di E si lancia")
        return
    node = machine.node()
    facts = machine.file_facts([target, node])
    if isinstance(facts, Failure):
        report.row(E0_ROW, "SALTATO", f"i file non si leggono: {facts.said}")
        return
    chrome = facts.get(target)
    if chrome is None:
        report.row(E0_ROW, "SALTATO", "la firma del Chrome installato non si legge")
        return
    report.fact(
        f"{target}: {chrome.size} byte, sha256 {chrome.sha256}, firma {chrome.status}, "
        f"{chrome.subject or 'nessun firmatario'}, versione {chrome.version or 'non letta'}"
    )
    if chrome.status != "Valid" or organization(chrome.subject) != GOOGLE or not chrome.version:
        report.row(
            E0_ROW,
            "SALTATO",
            f"non lanciato: Status {chrome.status}, il firmatario {chrome.subject or 'nessuno'}, "
            f"la versione {chrome.version or 'non letta'} — decide il revisore",
        )
        return
    found.chrome = target
    driver = facts.get(node)
    same = (
        driver is not None
        and driver.sha256 == A2_SHA256["node.exe"]
        and driver.status == A2_STATUS["node.exe"]
    )
    if driver is not None:
        report.fact(
            f"node.exe del driver: sha256 {driver.sha256}, firma {driver.status} — "
            + ("gli stessi di A2" if same else "DIVERSI da A2")
        )
    if not same:
        report.row(
            E0_ROW,
            "RIAPRE",
            f"node.exe del driver diverso da A2 — le righe di A2 e A3 su di lui si rifanno; il "
            f"Chrome di E è quello di %ProgramFiles%: {chrome.version}",
        )
    else:
        report.row(
            E0_ROW, "PASSATO", f"il Chrome di E è quello di %ProgramFiles%: {chrome.version}"
        )


def windows_variables(environ: Mapping[str, str], closed: Iterable[str]) -> dict[str, str]:
    """The second step of E1 (decision 266 (c)): of :data:`LIBUV_REQUIRED`, those the closed
    environment does not have — by name, in any spelling, as libuv compares them —, with the value
    this PC's environment gives, if it gives one. ``PATH`` is never among them: the closed
    environment has it, empty."""
    have = {name.upper() for name in closed}
    added: dict[str, str] = {}
    for name in LIBUV_REQUIRED:
        if name in have:
            continue
        key = next((one for one in environ if one.upper() == name), None)
        if key is not None and environ[key]:
            added[key] = environ[key]
    return added


def e1_verdict(steps: Sequence[tuple[str, Window]], added: Sequence[str]) -> tuple[str, bool, str]:
    """E1: **FALLITO first**, a step whose close leaves something alive or unverified; then
    **PASSATO if D1's PASSATO holds on one step at least**, saying which; then **RIAPRE, which stops
    the window of the login and S2**, if every measured step is outside; else SALTATO."""
    said = [(label, window_verdict(window)) for label, window in steps]
    failed = [f"{label}: {text}" for label, (word, _, text) in said if word == "FALLITO"]
    if failed:
        return "FALLITO", False, "; ".join(failed)
    passed = [label for label, (word, _, _) in said if word == "PASSATO"]
    if passed and passed[0] == "(i)":
        return (
            "PASSATO",
            False,
            "passa al gradino (i): la finestra del prodotto ha l'ambiente chiuso",
        )
    if passed:
        return (
            "PASSATO",
            False,
            "(ii) solo: la finestra del prodotto riceve le variabili di Windows — "
            + ", ".join(name.upper() for name in added),
        )
    reopened = [f"{label}: {text}" for label, (word, _, text) in said if word == "RIAPRE"]
    if reopened:
        return "RIAPRE", True, "nessun gradino passa — " + "; ".join(reopened)
    return "SALTATO", False, "; ".join(f"{label}: {text}" for label, (_, _, text) in said)


def e1(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("E1 — la finestra del login, il Chrome installato da solo, in due gradini")
    if found.chrome is None:
        report.row(E1_ROW, "SALTATO", "E0 SALTATO: niente di E si lancia")
        return
    added = windows_variables(machine.environ, CLOSED_KEYS)
    report.fact(
        "lanciata com'è lanciata la finestra del login a mano: --user-data-dir=<cartella> "
        f"{reports_in(Path('<cartella>'))} {' '.join(WINDOW_ARGUMENTS)} --disable-breakpad; le "
        "preferenze come le "
        "scrive _prepared; e l'indirizzo di una pagina dello script su 127.0.0.1"
    )
    report.fact(
        "(ii) le variabili di Windows che libuv aggiunge e che l'ambiente chiuso non ha, con i "
        f"valori di questo PC: {', '.join(name.upper() for name in added) or 'nessuna'}"
    )
    steps: list[tuple[str, Window]] = []
    for label, folder, extra in (
        ("(i)", "e1-chiuso", {}),
        ("(ii)", "e1-windows", added),
    ):
        report.fact(
            f"{label} — "
            + ("l'ambiente chiuso, il PATH vuoto" if not extra else "con le variabili")
        )
        made = work.profile(folder)
        window = machine.window_alone(found.chrome, made, pages, extra=extra, look=True)
        closed = window.closed
        if label == "(i)" and not window.launched.started:
            found.window_reason = "il gradino (i) di E1 non è partito"
        elif label == "(i)" and (closed is None or closed.remaining or closed.unread_final):
            found.window_reason = "la chiusura del gradino (i) di E1 non è verificata"
        elif label == "(i)":
            found.window_folder = made
        window_facts(report, window)
        title = window.title
        report.fact(
            f"{label} il titolo della finestra, per il sistema: "
            + (
                "non letto"
                if title is None
                else (
                    f"non letto — {title.said}"
                    if isinstance(title, Failure)
                    else (" | ".join(title) or "nessuna finestra visibile")
                )
            )
        )
        holders = window.holders
        main = main_of(window.tree)
        report.fact(
            f"{label} chi tiene lockfile mentre è su, per il Restart Manager: "
            + (
                "non letto"
                if holders is None
                else (
                    f"non letti — {holders.said}"
                    if isinstance(holders, Failure)
                    else counted(holders)
                    + (
                        "; è il processo principale"
                        if main is not None and [pid for pid, _ in holders] == [main.pid]
                        else ""
                    )
                )
            )
        )
        word, _, text = window_verdict(window)
        report.fact(f"{label} il gradino: {word} — {text}")
        if word == "PASSATO" and found.window_step is None:
            found.window_step, found.window_step_label = dict(extra), label
        steps.append((label, window))
    word, stops, text = e1_verdict(steps, list(added))
    report.row(E1_ROW, word, text, stops=stops, stopping=WINDOW_AND_S2)


def e2_verdict(sandboxed: Sandboxed) -> tuple[str, bool, str]:
    """E2: **RIAPRE, which stops its stratum, before any SALTATO** — the browser of the PC that does
    not read (in C1 a SALTATO: there a browser that did not read said nothing of the sandbox; here
    it is the launch itself that does not go), the sentence of A3.1 in the driver's log —; then the
    rule of C1 on the installed Chrome."""
    if not reads(sandboxed.attempt):
        return (
            "RIAPRE",
            True,
            f"il browser non legge: {shown_attempt(sandboxed.attempt)} — decide il revisore",
        )
    lines = () if isinstance(sandboxed.log, Failure) else sandboxed.log
    if any(SANDBOX_SAID in line for line in lines):
        return "RIAPRE", True, "la frase c'è nel registro del driver — decide il revisore"
    return c1_verdict(sandboxed)


def e2(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("E2 — come lo lancia ELA: attraverso il driver, senza finestra, sul percorso")
    report.fact(
        'per percorso, non per channel: channel="chrome" su Windows cerca prima sotto '
        "%LOCALAPPDATA%, che l'utente scrive; executable_path lancia il file di E0"
    )
    for row, empty, stratum in ((E2_PROFILE, False, "S2 sul PC"), (E2_EMPTY, True, "S1 sul PC")):
        if found.chrome is None:
            report.row(row, "SALTATO", "E0 SALTATO: niente di E si lancia")
            continue
        report.fact(
            f"{row}: "
            + (
                "launch con le opzioni dell'adapter vuoto e chromium_sandbox sì, la cartella del "
                "driver sotto quella dello script"
                if empty
                else f"launch_persistent_context con {' '.join(LAUNCH_ARGUMENTS)} "
                f"{reports_in(Path('<cartella>'))}; chromium_sandbox: sì"
            )
        )
        if empty:
            folder = work.profile("e2-senza")
        elif found.window_folder is not None:
            folder = found.window_folder
            report.fact(f"{row}: sulla cartella di E1 (i), che la finestra ha usato (286)")
        else:
            folder = work.profile("e2-profilo")
            report.fact(f"{row}: una cartella nuova: {found.window_reason}")
        sandboxed = machine.sandboxed(
            pages.url("/"), folder, window=False, chrome=found.chrome, empty=empty
        )
        report.fact(f"{row} — la pagina di loopback: {shown_attempt(sandboxed.attempt)}")
        report.fact(
            f"{row} — la riga di comando del browser, com'è partita: "
            f"{sandboxed.command or 'non nel registro del driver'}"
        )
        if sandboxed.unread:
            report.fact(f"{row} — l'albero del driver: non letto — {sandboxed.unread}")
        for one in sandboxed.tree:
            kind = one.kind or ("il processo principale" if one.name.lower() == CFT_EXE else "—")
            browser = closed_for_the_browser(one.pid, sandboxed.page)
            said = {True: "chiuso", False: "NON chiuso", None: "non detto"}[browser]
            report.fact(
                f"{row} — {one.name}, tipo {kind}{f' ({one.sub})' if one.sub else ''}: il sistema "
                f"— {shown_token(one.token)}; chrome://sandbox — {said}"
            )
        if isinstance(sandboxed.page, Failure):
            report.fact(f"{row} — chrome://sandbox: non letta — {sandboxed.page.said}")
        else:
            report.fact(f"{row} — chrome://sandbox, com'è ({len(sandboxed.page)} righe):")
            for line in sandboxed.page:
                report.fact(f"  | {line}")
        if isinstance(sandboxed.log, Failure):
            report.fact(f"{row} — lo stderr del browser: {sandboxed.log.said}")
        else:
            with_it = [line for line in sandboxed.log if SANDBOX_SAID in line]
            report.fact(
                f"{row} — le righe del browser nel registro del driver: "
                f"{len(sandboxed.log)}; con la frase: {len(with_it)}"
            )
            for line in with_it:
                report.fact(
                    f"  | {first_line(line, 300)} — scritta da {printed_by(line, sandboxed.tree)}"
                )
        word, stops, text = e2_verdict(sandboxed)
        report.row(row, word, text, stops=stops, stopping=stratum)


def e3(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("E3 — le righe di C3 con il Chrome installato, e la finestra prima")
    if found.chrome is None:
        for row in ("E3 chi la tiene", "E3 un secondo lancio", "E3 la finestra", E3_FIRST):
            report.row(row, "SALTATO", "E0 SALTATO: niente di E si lancia")
        return
    held = machine.held(pages.url("/"), work.profile("e3"), found.chrome, installed=True)
    held_rows(report, held, "E3")
    if found.window_step is None:
        report.row(
            E3_FIRST,
            "SALTATO",
            "nessun gradino di E1 è passato: la riga non ha un ambiente in cui la finestra disegni",
        )
        return
    report.fact(f"{E3_FIRST} — l'ambiente: quello del gradino {found.window_step_label} di E1")
    first = machine.window_first(
        found.chrome, work.profile("e3-finestra-prima"), pages, found.window_step
    )
    report.fact(f"{E3_FIRST} — la finestra: {said_of(first.launched)}")
    report.fact(
        f"{E3_FIRST} — la pagina disegnata: {'sì' if first.drawn else 'no'}; chi tiene lockfile "
        f"prima: {holders_said(first.holders_before)}"
    )
    if first.second is not None:
        report.fact(
            f"{E3_FIRST} — un lancio attraverso il driver sulla stessa cartella: "
            f"{shown_attempt(first.second)}, in {first.seconds:.1f} s; la finestra ancora su: "
            f"{'sì' if first.alive_after else 'no'}; chi tiene lockfile dopo: "
            f"{holders_said(first.holders_after)}"
        )
    if first.closed is not None:
        for why in first.closed.alone:
            report.fact(f"{E3_FIRST} — la chiusura, lasciato stare: {why}")
        report.fact(
            f"{E3_FIRST} — vivi dopo la chiusura dello script: "
            + (
                f"non letti — {first.closed.unread_final}"
                if first.closed.unread_final
                else counted(first.closed.remaining)
            )
        )
    word, stops, text = first_verdict(first)
    report.row(E3_FIRST, word, text, stops=stops)


def holders_said(holders: tuple[tuple[int, str], ...] | Failure | None) -> str:
    """Who holds ``lockfile`` as a line says it: ``None`` is «non letto», never «nessuno»."""
    if holders is None:
        return "non letto"
    return f"non letti — {holders.said}" if isinstance(holders, Failure) else counted(holders)


def first_verdict(first: WindowFirst) -> tuple[str, bool, str]:
    """«E3 la finestra prima» (decision 284): FALLITO first, for the script's close; SALTATO when
    the window did not start or left before the launch through the driver; RIAPRE, which does not
    stop — the lock of 284 is there anyway —, for two browsers on one folder, a window that left,
    or another holder of ``lockfile``; else PASSATO."""
    closed = first.closed
    if closed is not None and closed.unread_final:
        return "FALLITO", False, f"la chiusura dello script non si verifica ({closed.unread_final})"
    if closed is not None and closed.remaining:
        return "FALLITO", False, "la chiusura dello script lascia dei vivi"
    if not first.launched.started:
        return (
            "SALTATO",
            False,
            f"la finestra non parte — errore {first.launched.error}: {first.launched.sentence}",
        )
    if first.second is None and first.launched.code is not None:
        return (
            "SALTATO",
            False,
            f"la finestra è uscita prima del lancio attraverso il driver (codice "
            f"{first.launched.code})",
        )
    if first.second is None:
        return (
            "SALTATO",
            False,
            f"la pagina non è disegnata entro {WINDOW_SECONDS:.0f} s: il lancio attraverso il "
            "driver non parte",
        )
    touched: list[str] = []
    if reads(first.second):
        touched.append("il lancio attraverso il driver legge: due browser sulla stessa cartella")
    if not first.alive_after:
        touched.append("la finestra è uscita")
    before, after = first.holders_before, first.holders_after
    if (
        isinstance(before, tuple)
        and isinstance(after, tuple)
        and [pid for pid, _ in before] != [pid for pid, _ in after]
    ):
        touched.append("chi tiene lockfile è cambiato")
    if touched:
        return "RIAPRE", False, "; ".join(touched)
    if not isinstance(before, tuple) or not isinstance(after, tuple):
        unread = before if not isinstance(before, tuple) else after
        said = unread.said if isinstance(unread, Failure) else "non letto"
        return "SALTATO", False, f"chi tiene lockfile non si legge — {said}"
    if first.pid not in [pid for pid, _ in before]:
        return "SALTATO", False, "la finestra non tiene lockfile: la riga non misura ciò che dice"
    return (
        "PASSATO",
        False,
        "Chrome rifiuta da sé un secondo lancio su una cartella che la finestra tiene, e la "
        "finestra non è toccata",
    )


def e4(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("E4 — le righe del job con il Chrome installato")
    rows = ("E4 nel job", "E4 appeso, il job chiuso", "E4 chi tiene il job muore")
    if found.chrome is None:
        for row in rows:
            report.row(row, "SALTATO", "E0 SALTATO: niente di E si lancia")
        return
    url = pages.url("/")
    in_job_row(
        report, machine.in_a_job(url, work.profile("e4-nel-job"), chrome=found.chrome), rows[0]
    )
    for row, how, folder in ((rows[1], "job", "e4-job-chiuso"), (rows[2], "holder", "e4-nodo")):
        killed_row(
            report, row, machine.hung(url, work.profile(folder), how=how, chrome=found.chrome)
        )


def together_verdict(together: Together) -> tuple[str, bool, str]:
    """«E7 S1 tutto insieme» (decision 283): FALLITO first, for the script's cleanup; RIAPRE that
    stops S1 on the PC before any SALTATO (272); the temporary folder that does not go reopens
    without stopping; else SALTATO for what was not read, or PASSATO."""
    killed = together.killed
    if killed is not None and killed.unread_final:
        return (
            "FALLITO",
            False,
            f"la pulizia dello script non si verifica: i processi non si leggono "
            f"({killed.unread_final})",
        )
    if killed is not None and killed.remaining:
        return "FALLITO", False, "la pulizia dello script lascia dei vivi"
    if together.refused:
        return "SALTATO", False, f"il job non si crea o il driver non vi entra: {together.refused}"
    if not together.launched:
        return (
            "SALTATO",
            False,
            f"il browser non è stato lanciato: {shown_attempt(together.attempt)} — la pulizia è la "
            "chiusura del job",
        )
    renderers = [one for one in together.tree if one.kind == RENDERER]
    opened = [one for one in renderers if closed_for_the_system(one.token) is False]
    outside: list[str] = []
    if not reads(together.attempt):
        outside.append(f"il browser non legge: {shown_attempt(together.attempt)}")
    if any(there is False for _, there in together.members):
        outside.append("un processo fuori dal job")
    if opened:
        outside.append(f"{len(opened)} renderer su {len(renderers)} non chiusi per il sistema")
    if killed is not None and killed.left:
        outside.append(f"vivi dopo la chiusura del job: {counted(killed.left)}")
    unverified = (
        f"; la pulizia è la chiusura del job, non verificata ({together.error})"
        if together.error
        else ""
    )
    if outside:
        return "RIAPRE", True, "; ".join(outside) + unverified + " — decide il revisore"
    if together.error:
        return (
            "SALTATO",
            False,
            f"l'albero non si legge: la pulizia è la chiusura del job, non verificata "
            f"({together.error})",
        )
    unread = [name for name, there in together.members if isinstance(there, Failure)]
    if unread:
        return (
            "SALTATO",
            False,
            f"per un processo non si legge se è nel job ({names_counted(unread)})",
        )
    if not renderers:
        return "SALTATO", False, "nessun renderer nell'albero del driver"
    if any(closed_for_the_system(one.token) is None for one in renderers):
        return "SALTATO", False, "di un renderer il token non si legge"
    if killed is None or killed.refused or killed.unread_after:
        return "SALTATO", False, "la chiusura del job non si legge"
    if together.removed is False:
        return "RIAPRE", False, "la cartella temporanea non si toglie — la pulizia del prodotto"
    return (
        "PASSATO",
        False,
        "la configurazione di S1 regge: legge, ogni processo nel job, ogni renderer chiuso, niente "
        "dopo la chiusura del job, la cartella temporanea tolta",
    )


def e7(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("E7 — S1 tutto insieme: launch, il profilo temporaneo, il sandbox, nel job")
    if found.chrome is None:
        report.row(E7_ROW, "SALTATO", "E0 SALTATO: niente di E si lancia")
        return
    together = machine.s1_together(found.chrome, work.profile("e7"), pages)
    report.fact(f"{E7_ROW} — la pagina di loopback: {shown_attempt(together.attempt)}")
    if together.refused:
        report.fact(f"{E7_ROW} — il job: {together.refused}")
    inside = [name for name, there in together.members if there is True]
    outside = [name for name, there in together.members if there is False]
    report.fact(
        f"{E7_ROW} — l'albero del driver nel job: {len(inside)} su {len(together.members)}; fuori: "
        f"{len(outside)}; non letti: {len(together.members) - len(inside) - len(outside)}"
    )
    if together.error:
        report.fact(f"{E7_ROW} — {together.error}")
    for one in together.tree:
        kind = one.kind or ("il processo principale" if one.name.lower() == CFT_EXE else "—")
        report.fact(
            f"{E7_ROW} — {one.name}, tipo {kind}{f' ({one.sub})' if one.sub else ''}: il sistema — "
            f"{shown_token(one.token)}"
        )
    if together.killed is not None:
        killed = together.killed
        report.fact(
            f"{E7_ROW} — vivi almeno {GONE_SECONDS} s dopo la chiusura del job: "
            + (
                f"non letti — {killed.unread_after}"
                if killed.unread_after
                else counted(killed.left)
            )
        )
        for why in killed.alone:
            report.fact(f"{E7_ROW} — lasciato stare: {why}")
    report.fact(
        f"{E7_ROW} — la cartella temporanea del browser: "
        + (
            f"{len(together.temporary)}, tolta: {'sì' if together.removed else 'no'}"
            if together.temporary
            else "nessuna"
        )
    )
    word, stops, text = together_verdict(together)
    report.row(E7_ROW, word, text, stops=stops, stopping="S1 sul PC")


def foreign_said(reading: bool | Failure) -> str:
    if isinstance(reading, Failure):
        return f"non letto — {reading.said}"
    return "sì" if reading else "no"


def e5(report: Report, first: bool | Failure | None, second: bool | Failure | None) -> None:
    """E5: yes or no, twice — before E1 and after E2 —; what a second Chrome on another folder does
    E1 and E2 say."""
    report.step("E5 — il Chrome di Tommaso aperto: un chrome.exe che non è dello script")
    if first is None or second is None:
        report.row(E5_ROW, "SALTATO", "E0 SALTATO: niente di E si lancia")
        return
    report.fact(f"un chrome.exe che non è dello script, prima di E1: {foreign_said(first)}")
    report.fact(f"un chrome.exe che non è dello script, dopo E2: {foreign_said(second)}")
    if isinstance(first, Failure) or isinstance(second, Failure):
        report.row(E5_ROW, "SALTATO", "i processi non si leggono")
        return
    if not (first and second):
        report.row(
            E5_ROW,
            "SALTATO",
            "il Chrome di Tommaso non girava per tutto il tempo di E1 ed E2: non misurato",
        )
        return
    rows = [report.rows.get(one) for one in (E1_ROW, E2_PROFILE, E2_EMPTY)]
    if all(one is not None and one.word == "PASSATO" for one in rows):
        report.row(
            E5_ROW,
            "PASSATO",
            "con il Chrome di Tommaso aperto E1 ed E2 passano: un secondo Chrome su un'altra "
            "cartella non si attacca al primo",
        )
    else:
        report.row(
            E5_ROW,
            "RIAPRE",
            "con il Chrome di Tommaso aperto E1 o E2 non passano: la segnalazione letta in rete "
            "non è smentita — ciò che fermano lo dicono E1 ed E2",
        )


def e6_period(shortest: float) -> float:
    """The period the rule of the stop takes from E6 (decision 241): half the shortest time, rounded
    down to the tenth of a second — never more than the proposed one."""
    return min(E6_PERIOD, int(shortest / 2 * 10) / 10)


def e6(report: Report, machine: Machine, found: Found, work: Work, pages: Pages) -> None:
    report.step("E6 — il tempo dall'apertura dell'adapter alla richiesta della navigazione")
    if found.chrome is None:
        report.row(E6_ROW, "SALTATO", "E0 SALTATO: niente di E si lancia")
        return
    folders = {False: work.profile("e6-senza"), True: work.profile("e6-profilo")}
    series: dict[bool, list[float]] = {False: [], True: []}
    failed: list[str] = []
    for profile in (False, True):
        label = "con il profilo" if profile else "senza account"
        for number in range(1, E6_TIMES + 1):
            path = f"/e6-{'profilo' if profile else 'senza'}-{number}"
            one = machine.timed(pages, path, folders[profile], chrome=found.chrome, profile=profile)
            if isinstance(one, Failure):
                failed.append(f"{label} {number}: {one.said}")
                report.fact(f"{label}, {number}: non misurato — {one.said}")
            else:
                series[profile].append(one)
                report.fact(f"{label}, {number}: {one:.2f} s")
        if series[profile]:
            report.fact(f"{label}: il minimo {min(series[profile]):.2f} s")
    if any(len(times) < E6_TIMES for times in series.values()):
        report.row(E6_ROW, "SALTATO", f"meno di cinque tempi in una serie — {'; '.join(failed)}")
        return
    shortest = min(min(times) for times in series.values())
    period = e6_period(shortest)
    report.notes["periodo"] = f"{period:g} s"
    report.fact(
        f"il minimo dei due: {shortest:.2f} s; il periodo che la regola ne ricava: {period:g} s"
    )
    if shortest >= E6_FLOOR:
        report.row(
            E6_ROW, "PASSATO", f"il minimo è {shortest:.2f} s: il periodo proposto, 1 s, regge"
        )
    else:
        report.row(
            E6_ROW,
            "RIAPRE",
            f"il minimo è {shortest:.2f} s: il periodo scende a {period:g} s — una riga datata "
            "nella SPEC",
        )


def part_e(
    report: Report, machine: Machine, *, real: bool, work: Work, pages: Pages | None
) -> None:
    report.say("\n# Parte E — il Chrome installato, con una cartella dello script")
    found = Found()
    e0(report, machine, found)
    said_left(report, machine)
    if not real or pages is None:
        report.step("E1–E7 — a secco")
        report.skipped("a secco: nessun browser lanciato, nessuna finestra, nessun job")
        return
    if found.chrome is None:
        for step in (e1, e2, e3, e4, e7, e6):
            step(report, machine, found, work, pages)
        e5(report, None, None)
        return
    first = machine.foreign_chrome()
    for step in (e1, e2):
        step(report, machine, found, work, pages)
        said_left(report, machine)
    second = machine.foreign_chrome()
    e5(report, first, second)
    for step in (e3, e4, e7, e6):
        step(report, machine, found, work, pages)
        said_left(report, machine)


GO: Final = "vai"
"""What the script writes the fake node once it has said who it is: only then the job, the driver
and the browser (decision 245 (d))."""


def holder() -> int:
    """The fake node of «C4 chi tiene il job muore» and of D2, run in a child of the script.
    **First it says who it is** — its number, on its stdout, before anything of Windows (decision
    245 (d)) —; then it waits for :data:`GO` on its stdin, and anything else, or the end of its
    stdin, ends it there. After «vai» it makes the job, starts the driver and puts it in, launches
    the browser with the page, says its driver and the title, and waits — the script ends it as a
    window closed with the X ends a node, with neither ``finally`` nor ``atexit``. What it is asked
    comes on its stdin as one line of JSON; what fails after «vai» it says as one line of JSON
    too."""
    asked = json.loads(sys.stdin.readline())
    print(json.dumps({"pid": os.getpid()}), flush=True)
    if sys.stdin.readline().strip() != GO:
        return 0

    async def work() -> int:
        from playwright.async_api import async_playwright

        windows = Windows()
        job = windows.job()
        if isinstance(job, Failure):
            print(json.dumps({"error": job.said}), flush=True)
            return 1
        manager = async_playwright()
        playwright = await manager.start()
        driver = _process_of(manager)
        problem = (
            windows.assign(job, driver.pid) if driver is not None else Failure("nessun driver")
        )
        if driver is None or isinstance(problem, Failure):
            print(json.dumps({"error": problem.said if problem else "nessun driver"}), flush=True)
            return 1
        context = await playwright.chromium.launch_persistent_context(
            asked["folder"], **asked["options"]
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(asked["url"], timeout=NAVIGATION_MS)
        title = str(await page.title())
        print(json.dumps({"driver": driver.pid, "title": title}), flush=True)
        await asyncio.to_thread(sys.stdin.readline)
        return 0

    try:
        return asyncio.run(work())
    except Exception as error:  # noqa: BLE001 — what breaks after «vai» is said to the script
        print(
            json.dumps({"error": f"{type(error).__name__}: {first_line(str(error))}"}), flush=True
        )
        return 1


HOLDER: Final = (
    "import importlib.util, sys\n"
    "spec = importlib.util.spec_from_file_location('misura_m13_11_nodo', sys.argv[1])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "sys.modules[spec.name] = module\n"
    "spec.loader.exec_module(module)\n"
    "raise SystemExit(module.holder())\n"
)
"""How the child of «C4 chi tiene il job muore» runs :func:`holder`: this very file, loaded by its
path, never as ``__main__`` — **and put in** ``sys.modules`` **before it runs** (decision 245
(d)): the script has ``from __future__ import annotations``, and for an annotation written as a
string ``dataclasses`` asks ``sys.modules`` for the module of the class; without it,
``None.__dict__`` at the first ``@dataclass`` (C:258)."""


def holder_said(out: IO[bytes], seconds: float) -> dict[str, Any] | None:
    """One line of JSON the fake node writes on its stdout, within ``seconds``; ``None`` when none
    came in time, or it is not an object."""
    answer: list[bytes] = []
    reading = threading.Thread(target=lambda: answer.append(out.readline()), daemon=True)
    reading.start()
    reading.join(seconds)
    said = parsed(answer[0].decode("utf-8", "replace")) if answer else None
    return said if isinstance(said, dict) else None


def holder_started(
    asked: Mapping[str, Any], log: Path
) -> tuple[subprocess.Popen[bytes], dict[str, Any] | str]:
    """The fake node started (decision 245 (d)): this very file by its path in a child
    (:data:`HOLDER`), what it is asked on its stdin as one line of JSON, its stderr in ``log``; and
    **who it says it is** — its number — within :data:`HELD_SECONDS`, or why not, with the last
    line of its stderr. The child is the caller's to end."""
    with log.open("wb") as sink:
        child = subprocess.Popen(
            [sys.executable, "-c", HOLDER, str(Path(__file__).resolve())],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sink,
        )
    out, into = child.stdout, child.stdin
    assert out is not None and into is not None  # noqa: S101 — both are pipes
    with contextlib.suppress(OSError):
        into.write(json.dumps(dict(asked)).encode("utf-8") + b"\n")
        into.flush()
    said = holder_said(out, HELD_SECONDS)
    if said is None or not isinstance(said.get("pid"), int):
        why = said.get("error") if said is not None else None
        return child, f"il nodo finto non è partito: {why or 'nessuna risposta'}{_tail(log)}"
    return child, said


def holder_went(child: subprocess.Popen[bytes], log: Path) -> dict[str, Any] | str:
    """:data:`GO` to the fake node that said who it is, and what it says next — its driver and the
    title of the page — within :data:`HELD_SECONDS`; or why not, with the last line of its
    stderr."""
    out, into = child.stdout, child.stdin
    assert out is not None and into is not None  # noqa: S101 — both are pipes
    with contextlib.suppress(OSError):
        into.write(GO.encode("ascii") + b"\n")
        into.flush()
    said = holder_said(out, HELD_SECONDS)
    if said is None or not isinstance(said.get("driver"), int):
        why = said.get("error") if said is not None else None
        return f"il nodo finto non dice il suo driver: {why or 'nessuna risposta'}{_tail(log)}"
    return said


def _tail(log: Path) -> str:
    """The last line of the fake node's stderr, as the SALTATO says it; nothing when it is empty."""
    lines = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    return f"; l'ultima riga del suo stderr: {lines[-1][:200]}" if lines else ""


# ---------------------------------------------------------------------------------------------
# Windows, con ctypes: le chiamate della parte C. Nessuna di queste righe gira su un Mac
# ---------------------------------------------------------------------------------------------


class Windows:
    """The calls of Windows part C makes, through ``ctypes``: each gives what it read, or a
    :class:`Failure` with the number Windows gave (``GetLastError``). Nothing here needs an
    administrator, and nothing outlives the script: a job, a pipe and a suspension are the script's
    own, on its own processes."""

    PROCESS_TERMINATE: Final = 0x0001
    PROCESS_SET_QUOTA: Final = 0x0100
    PROCESS_SUSPEND_RESUME: Final = 0x0800
    PROCESS_QUERY_LIMITED_INFORMATION: Final = 0x1000
    ERROR_INVALID_PARAMETER: Final = 87
    """What ``OpenProcess`` says when no process has the number."""
    STILL_ACTIVE: Final = 259
    ENDED: Final = "già finito da sé"
    TOKEN_QUERY: Final = 0x0008
    TOKEN_USER: Final = 1
    TOKEN_INTEGRITY_LEVEL: Final = 25
    TOKEN_IS_APP_CONTAINER: Final = 29
    JOB_EXTENDED_LIMITS: Final = 9
    KILL_ON_JOB_CLOSE: Final = 0x2000
    PIPE_ACCESS_INBOUND: Final = 0x00000001
    FIRST_PIPE_INSTANCE: Final = 0x00080000
    REJECT_REMOTE_CLIENTS: Final = 0x00000008
    GENERIC_WRITE: Final = 0x40000000
    GENERIC_READ: Final = 0x80000000
    FILE_SHARE_ALL: Final = 0x00000007
    OPEN_EXISTING: Final = 3
    SE_KERNEL_OBJECT: Final = 6
    DACL_SECURITY_INFORMATION: Final = 0x00000004
    ES_CONTINUOUS: Final = 0x80000000
    ES_SYSTEM_REQUIRED: Final = 0x00000001
    ERROR_MORE_DATA: Final = 234

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.c = ctypes
        self.w = wintypes
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        self.adv = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
        self.nt = ctypes.WinDLL("ntdll")  # type: ignore[attr-defined]
        self.rm = ctypes.WinDLL("rstrtmgr")  # type: ignore[attr-defined]
        handle, dword, boolean = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
        signatures: dict[tuple[Any, str], tuple[Any, list[Any]]] = {
            (self.k32, "OpenProcess"): (handle, [dword, boolean, dword]),
            (self.k32, "CloseHandle"): (boolean, [handle]),
            (self.k32, "GetCurrentProcess"): (handle, []),
            (self.k32, "TerminateProcess"): (boolean, [handle, wintypes.UINT]),
            (self.k32, "GetExitCodeProcess"): (boolean, [handle, ctypes.POINTER(dword)]),
            (self.k32, "IsProcessInJob"): (boolean, [handle, handle, ctypes.POINTER(boolean)]),
            (self.k32, "CreateJobObjectW"): (handle, [ctypes.c_void_p, wintypes.LPCWSTR]),
            (self.k32, "SetInformationJobObject"): (
                boolean,
                [handle, ctypes.c_int, ctypes.c_void_p, dword],
            ),
            (self.k32, "AssignProcessToJobObject"): (boolean, [handle, handle]),
            (self.k32, "TerminateJobObject"): (boolean, [handle, wintypes.UINT]),
            (self.k32, "CreateNamedPipeW"): (
                handle,
                [wintypes.LPCWSTR, dword, dword, dword, dword, dword, dword, ctypes.c_void_p],
            ),
            (self.k32, "ConnectNamedPipe"): (boolean, [handle, ctypes.c_void_p]),
            (self.k32, "DisconnectNamedPipe"): (boolean, [handle]),
            (self.k32, "CreateFileW"): (
                handle,
                [wintypes.LPCWSTR, dword, dword, ctypes.c_void_p, dword, dword, handle],
            ),
            (self.k32, "ReadFile"): (
                boolean,
                [handle, ctypes.c_void_p, dword, ctypes.POINTER(dword), ctypes.c_void_p],
            ),
            (self.k32, "WriteFile"): (
                boolean,
                [handle, ctypes.c_void_p, dword, ctypes.POINTER(dword), ctypes.c_void_p],
            ),
            (self.k32, "LocalFree"): (ctypes.c_void_p, [ctypes.c_void_p]),
            (self.k32, "SetThreadExecutionState"): (dword, [dword]),
            (self.k32, "QueryUnbiasedInterruptTime"): (
                boolean,
                [ctypes.POINTER(ctypes.c_ulonglong)],
            ),
            (self.adv, "OpenProcessToken"): (boolean, [handle, dword, ctypes.POINTER(handle)]),
            (self.adv, "GetTokenInformation"): (
                boolean,
                [handle, ctypes.c_int, ctypes.c_void_p, dword, ctypes.POINTER(dword)],
            ),
            (self.adv, "IsTokenRestricted"): (boolean, [handle]),
            (self.adv, "GetSidSubAuthorityCount"): (
                ctypes.POINTER(ctypes.c_ubyte),
                [ctypes.c_void_p],
            ),
            (self.adv, "GetSidSubAuthority"): (ctypes.POINTER(dword), [ctypes.c_void_p, dword]),
            (self.adv, "ConvertSidToStringSidW"): (
                boolean,
                [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)],
            ),
            (self.adv, "ConvertStringSecurityDescriptorToSecurityDescriptorW"): (
                boolean,
                [wintypes.LPCWSTR, dword, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p],
            ),
            (self.adv, "GetSecurityInfo"): (
                dword,
                [
                    handle,
                    ctypes.c_int,
                    dword,
                    ctypes.c_void_p,
                    ctypes.c_void_p,
                    ctypes.POINTER(ctypes.c_void_p),
                    ctypes.c_void_p,
                    ctypes.POINTER(ctypes.c_void_p),
                ],
            ),
            (self.adv, "ConvertSecurityDescriptorToStringSecurityDescriptorW"): (
                boolean,
                [ctypes.c_void_p, dword, dword, ctypes.POINTER(wintypes.LPWSTR), ctypes.c_void_p],
            ),
            (self.nt, "NtSuspendProcess"): (ctypes.c_long, [handle]),
            (self.k32, "GetProcessTimes"): (
                boolean,
                [handle, *[ctypes.POINTER(wintypes.FILETIME)] * 4],
            ),
            (self.k32, "QueryFullProcessImageNameW"): (
                boolean,
                [handle, dword, wintypes.LPWSTR, ctypes.POINTER(dword)],
            ),
            (self.rm, "RmStartSession"): (dword, [ctypes.POINTER(dword), dword, wintypes.LPWSTR]),
            (self.rm, "RmEndSession"): (dword, [dword]),
            (self.rm, "RmRegisterResources"): (
                dword,
                [
                    dword,
                    wintypes.UINT,
                    ctypes.POINTER(wintypes.LPCWSTR),
                    wintypes.UINT,
                    ctypes.c_void_p,
                    wintypes.UINT,
                    ctypes.c_void_p,
                ],
            ),
            (self.rm, "RmGetList"): (
                dword,
                [
                    dword,
                    ctypes.POINTER(wintypes.UINT),
                    ctypes.POINTER(wintypes.UINT),
                    ctypes.c_void_p,
                    ctypes.POINTER(dword),
                ],
            ),
        }
        for (library, name), (result, arguments) in signatures.items():
            function = getattr(library, name)
            function.restype = result
            function.argtypes = arguments

    # -- small pieces --------------------------------------------------------------------------

    def _failed(self, what: str) -> Failure:
        return Failure(f"{what}: errore {self.c.get_last_error()}")  # type: ignore[attr-defined]

    def _valid(self, handle: Any) -> bool:
        """A handle Windows gave: an integer that is neither ``NULL`` nor ``INVALID_HANDLE_VALUE``
        — and never a :class:`Failure` that stood where a handle would."""
        return isinstance(handle, int) and handle not in (0, self.w.HANDLE(-1).value)

    def _open(self, pid: int, access: int) -> Any:
        return self.k32.OpenProcess(access, False, pid)

    def close(self, handle: Any) -> None:
        """A handle closed, whether it came back as an integer or sits in a ``HANDLE`` the call
        filled (a token)."""
        value = getattr(handle, "value", handle)
        if self._valid(value):
            self.k32.CloseHandle(value)

    # -- a process -----------------------------------------------------------------------------

    def token(self, pid: int) -> Token | Failure:
        """The integrity, the restriction and the AppContainer of a process's token, and whether the
        process is in a job — all read, never set."""
        c, w = self.c, self.w
        process = self._open(pid, self.PROCESS_QUERY_LIMITED_INFORMATION)
        if not self._valid(process):
            return self._failed("OpenProcess")
        try:
            token = w.HANDLE()
            if not self.adv.OpenProcessToken(process, self.TOKEN_QUERY, c.byref(token)):
                return self._failed("OpenProcessToken")
            try:
                needed = w.DWORD()
                self.adv.GetTokenInformation(
                    token, self.TOKEN_INTEGRITY_LEVEL, None, 0, c.byref(needed)
                )
                buffer = c.create_string_buffer(max(needed.value, 64))
                if not self.adv.GetTokenInformation(
                    token, self.TOKEN_INTEGRITY_LEVEL, buffer, len(buffer), c.byref(needed)
                ):
                    return self._failed("GetTokenInformation(TokenIntegrityLevel)")
                sid = c.cast(buffer, c.POINTER(c.c_void_p))[0]
                count = self.adv.GetSidSubAuthorityCount(sid)[0]
                integrity = int(self.adv.GetSidSubAuthority(sid, count - 1)[0])
                restricted = bool(self.adv.IsTokenRestricted(token))
                container = w.DWORD()
                if not self.adv.GetTokenInformation(
                    token, self.TOKEN_IS_APP_CONTAINER, c.byref(container), 4, c.byref(needed)
                ):
                    return self._failed("GetTokenInformation(TokenIsAppContainer)")
            finally:
                self.close(token)
            inside = w.BOOL()
            if not self.k32.IsProcessInJob(process, None, c.byref(inside)):
                return self._failed("IsProcessInJob")
            return Token(integrity, restricted, bool(container.value), bool(inside.value))
        finally:
            self.close(process)

    def in_any_job(self, pid: int) -> bool | Failure:
        process = self._open(pid, self.PROCESS_QUERY_LIMITED_INFORMATION)
        if not self._valid(process):
            return self._failed("OpenProcess")
        try:
            inside = self.w.BOOL()
            if not self.k32.IsProcessInJob(process, None, self.c.byref(inside)):
                return self._failed("IsProcessInJob")
            return bool(inside.value)
        finally:
            self.close(process)

    def identity(self, handle: Any) -> tuple[str, int] | Failure:
        """What a handle says of its process: the name of its image and its birth, from the kernel
        (``GetProcessTimes``), in hundreds of nanoseconds since 1601."""
        c, w = self.c, self.w
        created, exited, kernel, user = w.FILETIME(), w.FILETIME(), w.FILETIME(), w.FILETIME()
        if not self.k32.GetProcessTimes(
            handle, c.byref(created), c.byref(exited), c.byref(kernel), c.byref(user)
        ):
            return self._failed("GetProcessTimes")
        size = w.DWORD(32768)
        image = c.create_unicode_buffer(32768)
        if not self.k32.QueryFullProcessImageNameW(handle, 0, image, c.byref(size)):
            return self._failed("QueryFullProcessImageNameW")
        birth = (created.dwHighDateTime << 32) | created.dwLowDateTime
        return PureWindowsPath(image.value).name, birth

    def act(self, member: Member, how: str) -> str | None:
        """``how`` — ``suspend`` (``NtSuspendProcess``) or ``terminate`` (``TerminateProcess``) — on
        ``member``, **only if the handle it acts on says it is still it**: the name and the birth
        read through that handle just before the act, equal to the photograph (decision 230 (b)).
        The handle holds the process: between the reading and the act its number cannot pass to
        another. **A process already ended** — no process with the number, or the handle says it
        exited — is gone: to terminate it, nothing is left to do; to suspend it, :data:`ENDED`.
        ``None`` when done; otherwise why it was left alone."""
        right = self.PROCESS_SUSPEND_RESUME if how == "suspend" else self.PROCESS_TERMINATE
        handle = self._open(member.pid, self.PROCESS_QUERY_LIMITED_INFORMATION | right)
        if not self._valid(handle):
            error = self.c.get_last_error()  # type: ignore[attr-defined]
            if error == self.ERROR_INVALID_PARAMETER:
                return None if how == "terminate" else self.ENDED
            return f"OpenProcess: errore {error}"
        try:
            code = self.w.DWORD()
            if (
                self.k32.GetExitCodeProcess(handle, self.c.byref(code))
                and code.value != self.STILL_ACTIVE
            ):
                return None if how == "terminate" else self.ENDED
            seen = self.identity(handle)
            if isinstance(seen, Failure):
                return seen.said
            if not same_process(member, *seen):
                return "non è più lui: un altro nome o un'altra nascita"
            if how == "suspend":
                said = int(self.nt.NtSuspendProcess(handle))
                return None if said == 0 else f"NtSuspendProcess: stato {said:#x}"
            if self.k32.TerminateProcess(handle, 1):
                return None
            return self._failed("TerminateProcess").said
        finally:
            self.close(handle)

    def unbiased(self) -> float:
        """``QueryUnbiasedInterruptTime``, in seconds: a clock that does not count a sleep."""
        ticks = self.c.c_ulonglong()
        self.k32.QueryUnbiasedInterruptTime(self.c.byref(ticks))
        return ticks.value / 10_000_000

    def awake(self, on: bool) -> Failure | None:
        flags = self.ES_CONTINUOUS | (self.ES_SYSTEM_REQUIRED if on else 0)
        return (
            None
            if self.k32.SetThreadExecutionState(flags)
            else self._failed("SetThreadExecutionState")
        )

    # -- a job ---------------------------------------------------------------------------------

    def job(self) -> Any:
        """A job of the script's that kills what is in it when its last handle closes."""
        c, w = self.c, self.w

        class Basic(c.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", w.LARGE_INTEGER),
                ("PerJobUserTimeLimit", w.LARGE_INTEGER),
                ("LimitFlags", w.DWORD),
                ("MinimumWorkingSetSize", c.c_size_t),
                ("MaximumWorkingSetSize", c.c_size_t),
                ("ActiveProcessLimit", w.DWORD),
                ("Affinity", c.c_size_t),
                ("PriorityClass", w.DWORD),
                ("SchedulingClass", w.DWORD),
            ]

        class Counters(c.Structure):
            _fields_ = [
                (name, c.c_ulonglong)
                for name in ("Read", "Write", "Other", "ReadBytes", "WriteBytes", "OtherBytes")
            ]

        class Extended(c.Structure):
            _fields_ = [
                ("BasicLimitInformation", Basic),
                ("IoInfo", Counters),
                ("ProcessMemoryLimit", c.c_size_t),
                ("JobMemoryLimit", c.c_size_t),
                ("PeakProcessMemoryUsed", c.c_size_t),
                ("PeakJobMemoryUsed", c.c_size_t),
            ]

        job = self.k32.CreateJobObjectW(None, None)
        if not self._valid(job):
            return self._failed("CreateJobObjectW")
        limits = Extended()
        limits.BasicLimitInformation.LimitFlags = self.KILL_ON_JOB_CLOSE
        if not self.k32.SetInformationJobObject(
            job, self.JOB_EXTENDED_LIMITS, c.byref(limits), c.sizeof(limits)
        ):
            failed = self._failed("SetInformationJobObject")
            self.close(job)
            return failed
        return job

    def assign(self, job: Any, pid: int) -> Failure | None:
        process = self._open(pid, self.PROCESS_SET_QUOTA | self.PROCESS_TERMINATE)
        if not self._valid(process):
            return self._failed("OpenProcess")
        try:
            return (
                None
                if self.k32.AssignProcessToJobObject(job, process)
                else self._failed("AssignProcessToJobObject")
            )
        finally:
            self.close(process)

    def contains(self, job: Any, pid: int) -> bool | Failure:
        process = self._open(pid, self.PROCESS_QUERY_LIMITED_INFORMATION)
        if not self._valid(process):
            return self._failed("OpenProcess")
        try:
            inside = self.w.BOOL()
            if not self.k32.IsProcessInJob(process, job, self.c.byref(inside)):
                return self._failed("IsProcessInJob")
            return bool(inside.value)
        finally:
            self.close(process)

    def end_job(self, job: Any) -> Failure | None:
        return None if self.k32.TerminateJobObject(job, 1) else self._failed("TerminateJobObject")

    # -- who holds a file ----------------------------------------------------------------------

    def holders(self, path: Path) -> tuple[tuple[int, str], ...] | Failure:
        """Who holds ``path``, as the Restart Manager of Windows says it: number and name of the
        application. Nothing is restarted or closed: the session only asks."""
        c, w = self.c, self.w

        class Unique(c.Structure):
            _fields_ = [("dwProcessId", w.DWORD), ("ProcessStartTime", w.FILETIME)]

        class Info(c.Structure):
            _fields_ = [
                ("Process", Unique),
                ("strAppName", w.WCHAR * 256),
                ("strServiceShortName", w.WCHAR * 64),
                ("ApplicationType", c.c_int),
                ("AppStatus", w.ULONG),
                ("TSSessionId", w.DWORD),
                ("bRestartable", w.BOOL),
            ]

        session = w.DWORD()
        key = c.create_unicode_buffer(33)
        said = self.rm.RmStartSession(c.byref(session), 0, key)
        if said:
            return Failure(f"RmStartSession: errore {said}")
        try:
            names = (w.LPCWSTR * 1)(str(path))
            said = self.rm.RmRegisterResources(session, 1, names, 0, None, 0, None)
            if said:
                return Failure(f"RmRegisterResources: errore {said}")
            needed, count, reasons = w.UINT(0), w.UINT(0), w.DWORD(0)
            said = self.rm.RmGetList(
                session, c.byref(needed), c.byref(count), None, c.byref(reasons)
            )
            if said == 0:
                return ()
            if said != self.ERROR_MORE_DATA:
                return Failure(f"RmGetList: errore {said}")
            found = (Info * needed.value)()
            count = w.UINT(needed.value)
            said = self.rm.RmGetList(
                session, c.byref(needed), c.byref(count), found, c.byref(reasons)
            )
            if said:
                return Failure(f"RmGetList: errore {said}")
            return tuple(
                (int(found[index].Process.dwProcessId), str(found[index].strAppName))
                for index in range(count.value)
            )
        finally:
            self.rm.RmEndSession(session)

    # -- the channel ---------------------------------------------------------------------------

    def titles(self, pids: Sequence[int]) -> tuple[str, ...] | Failure:
        """The text of every visible top-level window of one of ``pids`` — the title of a window as
        the system says it (E1): ``EnumWindows``, ``GetWindowThreadProcessId``, ``IsWindowVisible``,
        ``GetWindowTextW``; read, never set."""
        user = self.c.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
        w = self.w
        callback = self.c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)  # type: ignore[attr-defined]
        user.EnumWindows.argtypes = [callback, w.LPARAM]
        user.EnumWindows.restype = w.BOOL
        user.GetWindowThreadProcessId.argtypes = [w.HWND, self.c.POINTER(w.DWORD)]
        user.GetWindowThreadProcessId.restype = w.DWORD
        user.IsWindowVisible.argtypes = [w.HWND]
        user.IsWindowVisible.restype = w.BOOL
        user.GetWindowTextLengthW.argtypes = [w.HWND]
        user.GetWindowTextLengthW.restype = self.c.c_int
        user.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, self.c.c_int]
        user.GetWindowTextW.restype = self.c.c_int
        wanted, found = set(pids), []

        def each(window: Any, _: Any) -> bool:
            owner = w.DWORD()
            user.GetWindowThreadProcessId(window, self.c.byref(owner))
            if owner.value in wanted and user.IsWindowVisible(window):
                length = user.GetWindowTextLengthW(window)
                text = self.c.create_unicode_buffer(length + 1)
                user.GetWindowTextW(window, text, length + 1)
                if text.value:
                    found.append(text.value)
            return True

        if not user.EnumWindows(callback(each), 0):
            return self._failed("EnumWindows")
        return tuple(found)

    def user_sid(self) -> str | Failure:
        """The SID of the user who runs the script, read from its token — never written."""
        c, w = self.c, self.w
        token = w.HANDLE()
        if not self.adv.OpenProcessToken(
            self.k32.GetCurrentProcess(), self.TOKEN_QUERY, c.byref(token)
        ):
            return self._failed("OpenProcessToken")
        try:
            needed = w.DWORD()
            self.adv.GetTokenInformation(token, self.TOKEN_USER, None, 0, c.byref(needed))
            buffer = c.create_string_buffer(max(needed.value, 64))
            if not self.adv.GetTokenInformation(
                token, self.TOKEN_USER, buffer, len(buffer), c.byref(needed)
            ):
                return self._failed("GetTokenInformation(TokenUser)")
            sid = c.cast(buffer, c.POINTER(c.c_void_p))[0]
            text = w.LPWSTR()
            if not self.adv.ConvertSidToStringSidW(sid, c.byref(text)):
                return self._failed("ConvertSidToStringSidW")
            try:
                return str(text.value)
            finally:
                self.k32.LocalFree(c.cast(text, c.c_void_p))
        finally:
            self.close(token)

    def _client(self, name: str) -> tuple[Any, str]:
        handle = self.k32.CreateFileW(
            name, self.GENERIC_WRITE, 0, None, self.OPEN_EXISTING, 0, None
        )
        if self._valid(handle):
            return handle, "connesso"
        return None, f"rifiutato, errore {self.c.get_last_error()}"  # type: ignore[attr-defined]

    def _dacl_of(self, handle: Any) -> str | Failure:
        c, w = self.c, self.w
        acl, descriptor = c.c_void_p(), c.c_void_p()
        said = self.adv.GetSecurityInfo(
            handle,
            self.SE_KERNEL_OBJECT,
            self.DACL_SECURITY_INFORMATION,
            None,
            None,
            c.byref(acl),
            None,
            c.byref(descriptor),
        )
        if said:
            return Failure(f"GetSecurityInfo: errore {said}")
        try:
            text = w.LPWSTR()
            if not self.adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(
                descriptor, 1, self.DACL_SECURITY_INFORMATION, c.byref(text), None
            ):
                return self._failed("ConvertSecurityDescriptorToStringSecurityDescriptorW")
            try:
                return str(text.value)
            finally:
                self.k32.LocalFree(c.cast(text, c.c_void_p))
        finally:
            self.k32.LocalFree(descriptor)

    def channel(self, line: bytes) -> Channel:
        """«C5 il canale»: a named pipe of the script's, for its user alone, refusing remote
        clients, one instance, inbound only. The same user writes ``line``; a second client tries
        while the first is connected; the same name through the network tries; the DACL is read
        back. Every thread is the script's, and every handle is closed."""
        c, w = self.c, self.w
        sid = self.user_sid()
        if isinstance(sid, Failure):
            return Channel(sid)

        class Attributes(c.Structure):
            _fields_ = [
                ("nLength", w.DWORD),
                ("lpSecurityDescriptor", c.c_void_p),
                ("bInheritHandle", w.BOOL),
            ]

        descriptor = c.c_void_p()
        if not self.adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            f"D:P(A;;GA;;;{sid})", 1, c.byref(descriptor), None
        ):
            return Channel(self._failed("ConvertStringSecurityDescriptorToSecurityDescriptorW"))
        suffix = secrets.token_hex(8)
        try:
            attributes = Attributes(c.sizeof(Attributes), descriptor, False)
            server = self.k32.CreateNamedPipeW(
                PIPE_PREFIX + suffix,
                self.PIPE_ACCESS_INBOUND | self.FIRST_PIPE_INSTANCE,
                self.REJECT_REMOTE_CLIENTS,
                1,
                0,
                4096,
                0,
                c.byref(attributes),
            )
        finally:
            self.k32.LocalFree(descriptor)
        if not self._valid(server):
            return Channel(self._failed("CreateNamedPipeW"))
        received: list[bytes] = []
        name = PIPE_PREFIX + suffix

        def serve() -> None:
            if (
                not self.k32.ConnectNamedPipe(server, None)
                and c.get_last_error() != ERROR_PIPE_CONNECTED
            ):  # type: ignore[attr-defined]  # noqa: E501
                return
            chunks, buffer, read = [], c.create_string_buffer(4096), w.DWORD()
            while (
                self.k32.ReadFile(server, buffer, len(buffer), c.byref(read), None) and read.value
            ):
                chunks.append(buffer.raw[: read.value])
            received.append(b"".join(chunks))

        def listen() -> None:
            self.k32.ConnectNamedPipe(server, None)

        def patient(target: str) -> tuple[Any, str]:
            """A client that tries again while the one instance says it is busy: a busy pipe is
            not a refusal of who is asking."""
            handle, told = None, ""
            for _ in range(50):
                handle, told = self._client(target)
                if handle is not None or not told.endswith(BUSY):
                    break
                time.sleep(0.1)
            return handle, told

        try:
            serving = threading.Thread(target=serve, daemon=True)
            serving.start()
            first, said = patient(name)
            if first is None:
                return Channel(Failure(f"il primo cliente: {said}"))
            second_handle, second = self._client(name)
            self.close(second_handle)
            written = w.DWORD()
            self.k32.WriteFile(first, line, len(line), c.byref(written), None)
            self.close(first)
            serving.join(10.0)
            self.k32.DisconnectNamedPipe(server)
            listening = threading.Thread(target=listen, daemon=True)
            listening.start()
            time.sleep(0.5)
            remote: list[str] = []

            def far() -> None:
                handle, told = patient(REMOTE_PREFIX + suffix)
                self.close(handle)
                remote.append(told)

            trying = threading.Thread(target=far, daemon=True)
            trying.start()
            trying.join(REMOTE_SECONDS)
            if listening.is_alive():
                release, _ = self._client(name)
                self.close(release)
                listening.join(5.0)
            return Channel(
                None,
                received[0] if received else None,
                second,
                remote[0] if remote else f"nessuna risposta in {REMOTE_SECONDS:.0f} s",
                self._dacl_of(server),
            )
        finally:
            self.close(server)


# ---------------------------------------------------------------------------------------------
# La fine: gli strati, i processi, la cartella, il file
# ---------------------------------------------------------------------------------------------


def describe(name: str, verdict: Verdict | None) -> str:
    if verdict is None:
        return f"{name} (non misurata)"
    if verdict.word == "RIAPRE":
        return f"{name} (RIAPRE, ferma)"
    return f"{name} ({verdict.word})"


def strata(rows: Mapping[str, Verdict], part: str) -> dict[str, tuple[str, list[str]]]:
    """Which stratum starts, with what this part's file says (decision 14, as received on
    2026-11-20): a stratum starts if every row it wants is PASSATO or RIAPRE without stopping it;
    a row of the other part is read with that part's file."""
    decided: dict[str, tuple[str, list[str]]] = {}
    for name, wanted in STRATA.items():
        stopping: list[str] = []
        elsewhere: list[str] = []
        for one in wanted:
            if one in decided:
                state, _ = decided[one]
                if state == STOPPED:
                    stopping.append(f"{one} non comincia")
                elif state == ELSEWHERE:
                    elsewhere.append(one)
            elif one[0] != part:
                elsewhere.append(one)
            elif not fine(rows.get(one)):
                stopping.append(describe(one, rows.get(one)))
        if stopping:
            decided[name] = (STOPPED, stopping)
        elif elsewhere:
            decided[name] = (ELSEWHERE, elsewhere)
        else:
            decided[name] = (STARTS, [])
    first, second = decided["S1"][0], decided["S2"][0]
    if STARTS in (first, second):
        decided["S4"] = (STARTS, ["con S1 o S2; nel taglio, con la fermata fino al nodo o dopo"])
    elif first == second == STOPPED:
        decided["S4"] = (STOPPED, ["né S1 né S2 cominciano"])
    else:
        decided["S4"] = (ELSEWHERE, ["S1", "S2"])
    return decided


C1_ROWS: Final = ("C1 senza finestra", "C1 con la finestra")
"""What S2 wants of part C (decision 213 (g)): its code does not start before C1 is read."""


def strata_c(rows: Mapping[str, Verdict]) -> dict[str, tuple[str, list[str]]]:
    """Part C's word on the strata: S2 wants C1 too, PASSATO — C1 has no RIAPRE that does not stop
    it —, and no other row of C stops a stratum. What A and B say is read with their files."""
    stopping = [describe(one, rows.get(one)) for one in C1_ROWS if not fine(rows.get(one))]
    decided: dict[str, tuple[str, list[str]]] = {"S1": (ELSEWHERE, ["i file A e B"])}
    if stopping:
        decided["S2"] = (STOPPED, stopping)
        decided["S3"] = (STOPPED, ["S2 non comincia"])
    else:
        decided["S2"] = (ELSEWHERE, ["C1 lo lascia cominciare; S1 e le righe di A, con il file A"])
        decided["S3"] = (ELSEWHERE, ["S2; i file A e B"])
    decided["S4"] = (ELSEWHERE, ["S1 o S2"])
    return decided


WINDOW_STRATUM: Final = "la finestra del login (la (h) di S2)"


def strata_d(rows: Mapping[str, Verdict]) -> dict[str, tuple[str, list[str]]]:
    """Part D's word (decision 246): **the window of the login by hand wants D1 PASSATO**, and its
    code does not start before; D stops no stratum, and what A, B and C say is read with their
    files."""
    decided: dict[str, tuple[str, list[str]]] = {
        "S1": (ELSEWHERE, ["i file A e B"]),
        "S2": (ELSEWHERE, ["i file A e C"]),
        "S3": (ELSEWHERE, ["S2; i file A e B"]),
    }
    verdict = rows.get(D1_ROW)
    decided[WINDOW_STRATUM] = (
        (STARTS, []) if fine(verdict) else (STOPPED, [describe(D1_ROW, verdict)])
    )
    return decided


def strata_e(rows: Mapping[str, Verdict], period: str | None) -> dict[str, tuple[str, list[str]]]:
    """Part E's word (decision 270): on the PC the strata are read with E — **S1 wants E0 not
    SALTATO, E2 without an account PASSATO and E7 PASSATO or a RIAPRE that does not stop** (288),
    A1 with the file A; **S2 wants S1, E1 and E2 with the profile PASSATO**; the stop wants the
    number of E6, which does not stop it; S4 wants S1 or S2. E3, E4 and E5 stop nothing."""
    decided: dict[str, tuple[str, list[str]]] = {}
    first = [
        describe(one, rows.get(one))
        for one in (E0_ROW, E2_EMPTY, E7_ROW)
        if not fine(rows.get(one))
    ]
    decided["S1 sul PC"] = (STOPPED, first) if first else (ELSEWHERE, ["A1, con il file A"])
    second = [
        describe(one, rows.get(one)) for one in (E1_ROW, E2_PROFILE) if not fine(rows.get(one))
    ]
    if first:
        second.insert(0, "S1 sul PC non comincia")
    decided["S2 sul PC"] = (STOPPED, second) if second else (ELSEWHERE, ["S1 sul PC"])
    decided["la fermata"] = (f"il periodo da E6 — {period or 'non misurato'}", [])
    if first and second:
        decided["S4"] = (STOPPED, ["né S1 né S2 cominciano sul PC"])
    else:
        decided["S4"] = (ELSEWHERE, ["S1 o S2 sul PC"])
    return decided


# ---------------------------------------------------------------------------------------------
# Parte F — la domanda del nodo, misurata (risposta 341; il disegno dopo l'avversario)
# ---------------------------------------------------------------------------------------------

F_QUESTIONS: Final = 300
"""The questions of the main series, with ELA on the Mac (341: «almeno 300»)."""
F_LOAD_QUESTIONS: Final = 100
"""The questions of each block with a load of the Mac (F3.b, F3.c)."""
F_LAUNCHES: Final = 200
"""F4: how many times the node's adapter launches the installed Chrome and asks at its point."""
F_LAUNCH_LEAST: Final = 0.58
"""The least a launch takes up to its navigation: what E6 measured on the PC (decision 300). For
the hour F5 cannot come before, and nothing else."""
F_DRY_LAUNCHES: Final = 3
"""F4 a secco with ``--con-chrome``: the code of F4 on the PC, before the run that counts."""
F_FALLEN: Final = 3
"""After how many launches fallen in a row F4 stops: a browser that does not start, not a rate."""
F_PAGE: Final = "/f4"
F_FIELD: Final = "#campo"
"""The page of F4, served by the script on 127.0.0.1, and the field its first gesture would fill —
a field, as in the step that fell (``docs/examples/browser-act.json``)."""
F_DRY_QUESTIONS: Final = 10
"""How many a block asks a secco, against the script's own Core."""
F_AFTER_THE_TAKE: Final = 0.6
"""Between the last request on the connection and the question: what E6 measured on the PC from
the driver's start to the navigation, 0,58–0,81 s (decision 300) — **the regime of the node**:
the question of a step comes about that long after the take, on the connection the take used."""
F_BETWEEN: Final = 2.0
"""Between two questions of a series: a cadence, not a threshold. **Since the 369** the node leaves
a connection still for two seconds, so the request before each question may open a new one; the
question of the kept series comes 0.6 s after it, on that one: still a connection taken again."""
F_TWIN_SECONDS: Final = 30.0
"""How long the measure stays silent between its two readings of ``last_seen_at``: more than the
Core's long poll (25 s by default), so a node still running would have beaten in between."""
F_CAP_GUARD: Final = 50 * 60.0
"""Past this many seconds from the take no block begins and no question of a block is asked: the
cap of a work is an hour (``DEFAULT_ASSIGNMENT_CAP``), and an answer at the cap is another path of
the Core."""
F_ABOVE_MS: Final = (500, 1000, 2000)
"""The thresholds the file counts, in milliseconds (341 (1))."""
F_TOP: Final = 10
"""How many of the slowest values the file lists: with 300 questions a p99 is the third largest."""
F_ORDER_SECONDS: Final = 900.0
"""How long the measure waits for the order of its step, asking as the node asks."""
F_STOP_BY: Final = 58 * 60.0
"""Until how many seconds from the take the measure waits, at the end, for the stop of the task from
the Mac: two minutes under the cap. Until 2026-12-23 it was ten minutes from an hour that whoever
had been asked only for the beginning and the end did not know (the adversary of the 362)."""
F_DELIVERY_TRIES: Final = 10
"""How many times the stop is delivered while the Core says ``409 already_running``."""
F_POINT: Final = NAVIGATION
"""The point the questions of the measure are asked before, but F4's second: a ``browser.read``'s
own."""
F_PLAN: Final = "docs/examples/browser-read.json"
F_NOT_MEASURED: Final = (
    "il lavoro è un browser.read preso e mai eseguito: per il Core la domanda è la stessa rotta e "
    "la stessa lettura di quella di un browser.act, ma non è un browser.act",
    "fuori da F4 la domanda non viene dopo un lancio di Chrome: viene dopo una richiesta sulla "
    "stessa connessione e una pausa come quella del lancio (0,6 s, E6)",
    "in F4 la pagina è dello script, sul loopback, e si carica subito: fra la domanda alla "
    "navigazione e quella prima del primo gesto la connessione al Core resta ferma poco. Su un "
    "sito vero resta ferma quanto la pagina ci mette, e il Core chiude una connessione ferma da "
    "5 s: una domanda partita mentre la chiudeva non aveva risposta. Quella corsa qui non si può "
    "vedere, e un «nessuna senza risposta» di F4 non la esclude: dal 24 dicembre 2026 il client "
    f"del nodo lascia una connessione ferma dopo {IDLE_CONNECTION_SECONDS:g} s, prima del Core, e "
    "lo tengono i test di ELA, non questa misura (369)",
    "in F4 nessun gesto è fatto: le domande prima del secondo gesto e dei seguenti non ci sono; e "
    "i lanci vengono uno dietro l'altro, dove un passo vero arriva dopo la domanda lunga di lavoro",
    "il ciclo del nodo vero non gira: la misura tiene il lavoro vivo da sé, con un battito e un "
    "rinnovo ogni minuto circa, che un passo vero di un secondo non fa — le domande accanto a uno "
    "sono segnate",
    "i blocchi uno dopo l'altro: un episodio della rete cade sul blocco che girava — e un tasso "
    "raro non si risolve fra due condizioni con trecento domande",
    "un PC, una rete, un'ora; il Mac a batteria tenuto sveglio da caffeinate: il sonno del Mac e i "
    "DarkWake non sono misurati",
    "la consegna e la chiusura del browser non sono misurate per sé; il Core non è visto da qui — "
    "il suo registro degli accessi, salvato da Tommaso, è l'altra metà",
)
"""What part F does not measure, said in the file (341, and the adversary of its design)."""


class Question(NamedTuple):
    """One question of the measure: its milliseconds by ``perf_counter``; the answer — ``stopped``
    true or false — or why there was none (the 340) with the chain of its causes; its condition;
    whether the answer moved the expiry — the question wrote —; whether the measure's own beat and
    renewal were in flight beside it; and how many milliseconds before it the Core had last
    answered the measure — how long the connection had been still."""

    ms: int
    stopped: bool | None
    unanswered: Unanswered | None = None
    phase: str = ""
    cause: str = ""
    wrote: bool = False
    beside: bool = False
    idle: int | None = None


def nearest_rank(values: Sequence[int], percent: float) -> int:
    """The value at the nearest rank — the smallest one with at least ``percent`` of the values at
    or below it: a value that was measured, never an interpolation."""
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * percent // 100))
    return ordered[int(rank) - 1]


def questions_said(report: Report, block: str, asked: Sequence[Question]) -> None:
    """A block in the file: how many, how many answered, the distribution over **every** question —
    a time at the limit of a question is cut by it, and is written so —, the thresholds, the
    slowest, the rule of three when none failed, each condition apart, and every question with no
    answer — why, the type or the status, the chain of its causes, the milliseconds."""
    if not asked:
        report.fact(f"{block}: nessuna domanda")
        return
    times = [one.ms for one in asked]
    answered = [one for one in asked if one.unanswered is None and one.stopped is not None]
    limit = round(QUESTION_SECONDS * 1000)
    report.fact(
        f"{block}: {len(asked)} domande, {len(answered)} con una risposta; ms min "
        f"{min(times)}, mediana {nearest_rank(times, 50)}, p95 {nearest_rank(times, 95)}, p99 "
        f"{nearest_rank(times, 99)}, max {max(times)}; "
        + ", ".join(f"sopra {mark} ms: {sum(t > mark for t in times)}" for mark in F_ABOVE_MS)
    )
    slowest = sorted(times, reverse=True)[:F_TOP]
    report.fact(f"    le {len(slowest)} più lente, ms: {', '.join(str(one) for one in slowest)}")
    if any(one >= limit for one in times):
        report.fact(
            f"    un tempo di {limit} ms o più è tagliato dal limite della domanda: è «almeno»"
        )
    if len(answered) == len(asked):
        report.fact(
            f"    nessuna senza risposta su {len(asked)}: in questo regime, al 95 %, il tasso è "
            f"sotto {min(1.0, 3 / len(asked)):.1%} (la regola del tre), non zero"
        )
    report.fact(
        f"    risposte che hanno spostato la scadenza (la domanda ha scritto): "
        f"{sum(one.wrote for one in asked)}; accanto a un battito e a un rinnovo della misura: "
        f"{sum(one.beside for one in asked)}"
    )
    still = [one.idle for one in asked if one.idle is not None]
    if still:
        report.fact(
            f"    dall'ultima risposta del Core alla domanda, ms: min {min(still)}, mediana "
            f"{nearest_rank(still, 50)}, max {max(still)}"
        )
    for phase in sorted({one.phase for one in asked if one.phase}):
        some = [one.ms for one in asked if one.phase == phase]
        missing = sum(1 for one in asked if one.phase == phase and one.unanswered is not None)
        report.fact(
            f"    {phase}: {len(some)} domande, {missing} senza risposta, mediana "
            f"{nearest_rank(some, 50)}, p95 {nearest_rank(some, 95)}, max {max(some)} ms"
        )
    for index, one in enumerate(asked, start=1):
        if one.unanswered is not None:
            why = one.unanswered
            said = why.transport or (None if why.status is None else str(why.status)) or ""
            report.fact(
                f"    senza risposta, la {index}ª{' ' + one.phase if one.phase else ''}: "
                f"{why.why}{' ' + said if said else ''}, dopo {one.ms} ms"
                + (f"; le cause: {one.cause}" if one.cause else "")
            )


def causes_of(error: BaseException) -> str:
    """The chain under a question with no answer — the types, and an ``errno`` or a ``winerror``
    where the system gave one: never a message."""
    said: list[str] = []
    seen: BaseException | None = error.__context__ or error.__cause__
    while seen is not None and len(said) < 6:
        number = getattr(seen, "winerror", None) or getattr(seen, "errno", None)
        said.append(type(seen).__name__ + (f" ({number})" if isinstance(number, int) else ""))
        seen = seen.__cause__ or seen.__context__
    return " ← ".join(said)


async def one_question(
    ask: Callable[[], Awaitable[Reply]],
    phase: str = "",
    beside: bool = False,
    where: str = F_POINT,
) -> Question:
    """One question as a tool on the node asks it: a :class:`~ela.node.stop.NodeStop` of its own,
    the client's renewal with ``question``, the limit of the node; timed with ``perf_counter``,
    whose resolution the file states."""
    stop = NodeStop(ask, where)
    began = time.perf_counter()
    try:
        await stop.asked(where)
    except CoreUnanswered as none:
        waited = round((time.perf_counter() - began) * 1000)
        return Question(waited, None, none.asked, phase, causes_of(none), beside=beside)
    return Question(
        round((time.perf_counter() - began) * 1000), stop.is_set(), None, phase, "", beside=beside
    )


@dataclass
class Taken:
    """The work the measure holds as the node: its id, its task, its expiry as the Core said it,
    and the node's client — kept alive as the node's cycle keeps it (``_run``): a beat ``BUSY`` and
    a renewal without ``question`` at ``RENEW_AT`` of the time left. ``beating`` is true while that
    beat and renewal are in flight, so a question beside them is marked."""

    client: NodeClient
    assignment: str
    expires: datetime
    power: Callable[[], Awaitable[str]]
    task: str = ""
    renewals: int = 0
    lost: str | None = None
    stopped: bool = False
    beating: bool = False
    took: float = field(default_factory=time.perf_counter)
    heard: float | None = None
    """When the Core last answered the measure."""

    def over(self) -> str | None:
        """Why no other question of a block is asked, or ``None``: past its end the work answers a
        refusal to every question, and the file would call each one a question with no answer."""
        if self.lost is not None:
            return self.lost
        if self.stopped:
            return "il Core ha detto «fermato»: il task è stato fermato prima della fine"
        if time.perf_counter() - self.took >= F_CAP_GUARD:
            return "il tetto di un'ora del lavoro è vicino"
        return None

    def seen(self, reply: Reply) -> bool:
        """Whether an answer moved the expiry — the Core wrote —; the expiry follows it."""
        self.heard = time.perf_counter()
        said = reply.body.get("expires_at") if isinstance(reply.body, dict) else None
        if not isinstance(said, str):
            return False
        expires = datetime.fromisoformat(said)
        if expires > self.expires:
            self.expires = expires
            return True
        return False

    async def kept(self) -> None:
        while self.lost is None:
            left = (self.expires - datetime.now(self.expires.tzinfo)).total_seconds()
            await asyncio.sleep(max(left * RENEW_AT, 0.0))
            self.beating = True
            try:
                await self.client.report(status=NODE_BUSY, power_source=await self.power())
                renewed = await self.client.renew(self.assignment)
            except httpx.TransportError as away:
                if self.expires <= datetime.now(self.expires.tzinfo):
                    self.lost = f"il lavoro è scaduto senza un rinnovo ({type(away).__name__})"
                continue
            finally:
                self.beating = False
            if renewed.status != 200:
                self.lost = f"il Core non rinnova più il lavoro (status {renewed.status})"
                return
            self.renewals += 1
            self.seen(renewed)


def seeing(taken: Taken, ask: Callable[[], Awaitable[Reply]]) -> Callable[[], Awaitable[Reply]]:
    """The question, with its answer looked at: an expiry that moved is the Core that wrote."""

    async def asked() -> Reply:
        reply = await ask()
        taken.seen(reply)
        return reply

    return asked


def renewing(client: NodeClient, assignment: str) -> Callable[[], Awaitable[Reply]]:
    """The question on the kept connection: the node's own client, as ``_run`` hands it."""
    return functools.partial(client.renew, assignment, question=True)


def a_new_connection(
    core: str,
    identity: NodeIdentity,
    assignment: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Callable[[], Awaitable[Reply]]:
    """The question on a new connection: a client of the node opened for it, and closed."""

    async def ask() -> Reply:
        fresh = open_node_client(core, identity, transport)
        try:
            return await fresh.renew(assignment, question=True)
        finally:
            await fresh.aclose()

    return ask


async def asked_of(
    taken: Taken, ask: Callable[[], Awaitable[Reply]], phase: str = "", where: str = F_POINT
) -> Question:
    """One question on the work of the measure, with what the file says of it: whether it wrote,
    whether a beat was beside it, how long the Core had been silent. **One function for every
    block**: until 2026-12-23 F4 asked by itself, and its file would have said «0» of the first
    two without having looked. A work the Core does not know any more — ``404``, ``410`` — is over;
    a stop is the stop."""
    before, beside = taken.expires, taken.beating
    still = None if taken.heard is None else round((time.perf_counter() - taken.heard) * 1000)
    one = await one_question(seeing(taken, ask), phase, where=where)
    if one.stopped:
        taken.stopped = True
    status = None if one.unanswered is None else one.unanswered.status
    if status in (404, 410) and taken.lost is None:
        taken.lost = f"il Core non riconosce più il lavoro (status {status})"
    return one._replace(wrote=taken.expires > before, beside=beside or taken.beating, idle=still)


async def answered_before(report: Report, taken: Taken, what: str) -> bool:
    """The request on the kept connection before ``what``, as the long poll of the take is. **With
    no answer it is a fact, and the block goes on**: until 2026-12-23 it lost every question of the
    block, and what fell was what the measure looks for."""
    began = time.perf_counter()
    try:
        await taken.client.whoami()
    except httpx.TransportError as away:
        waited = round((time.perf_counter() - began) * 1000)
        report.fact(
            f"la richiesta prima {what}, senza risposta: {type(away).__name__}, dopo {waited} ms"
            + (f"; le cause: {causes_of(away)}" if causes_of(away) else "")
        )
        return False
    taken.heard = time.perf_counter()
    return True


@contextlib.contextmanager
def written(report: Report, block: str) -> Iterator[list[Question]]:
    """The questions of a block, in the file **whatever ends the block** — its last question, an
    error, Ctrl-C."""
    asked: list[Question] = []
    try:
        yield asked
    finally:
        questions_said(report, block, asked)


class FakeCore:
    """**The Core of a dry run** — the five routes of a node, answered as the Core answers them,
    and among the questions one with no answer for each why of the 340: one that never answers in
    time, a ``503``, a connection closed with no answer. It never reaches ELA. :meth:`answer` is
    the Core; :meth:`served` puts it on ``127.0.0.1`` for the dry run on the PC, and
    :meth:`transport` hands it to a client in this process, for the tests — whose fence lets no
    transport of httpx through."""

    UNANSWERED: Final = {3: "timeout", 5: "status", 7: "transport"}

    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.questions = 0
        self.stopped = False
        self.ordered = False
        self.delivered: list[dict[str, Any]] = []
        self.server: ThreadingHTTPServer | None = None
        self.url = "http://core.invalid"

    def answer(self, method: str, path: str, body: Mapping[str, Any]) -> tuple[int, Any] | str:
        """What the Core says to ``method path``: a status and a body — or ``timeout`` and
        ``transport``, the two whys a body cannot say."""
        later = (datetime.now(UTC) + timedelta(seconds=120)).isoformat()
        work = {"assignment_id": FAKE_WORK, "expires_at": later, "stopped": self.stopped}
        if method == "GET":
            return 200, {
                "id": FAKE_NODE,
                "name": "pc",
                "available_tools": ["browser-read"],
                "revoked_at": None,
                "last_seen_at": "2026-12-15T00:00:00Z",
            }
        if path == "/nodes/work":
            if self.ordered:
                return 204, {}
            self.ordered = True
            return 200, {
                "assignment_id": FAKE_WORK,
                "expires_at": later,
                "decision": {"task_id": FAKE_TASK},
            }
        if path == "/nodes/work/renew" and body.get("question"):
            self.questions += 1
            why = self.UNANSWERED.get(self.questions)
            if why == "status":
                return 503, {}
            return why if why is not None else (200, work)
        if path == "/nodes/work/renew":
            return 200, work
        if path == "/nodes/work/result":
            self.delivered.append(dict(body))
            return 200, {"assignment_id": FAKE_WORK, "step": "CANCELLED", "held": False}
        return 200, {}

    def transport(self) -> httpx.MockTransport:
        """The Core in this process, for a client of the node: a timeout waits past the time of
        a question, a transport that fails raises what a closed connection raises."""

        async def handled(request: httpx.Request) -> httpx.Response:
            body = parsed(request.content.decode("utf-8")) if request.content else {}
            said = self.answer(
                request.method, request.url.path, body if isinstance(body, dict) else {}
            )
            if said == "timeout":
                await asyncio.sleep(self.seconds + 0.2)
                said = (200, {"assignment_id": FAKE_WORK, "stopped": False})
            if said == "transport":
                raise httpx.RemoteProtocolError("closed with no answer", request=request)
            assert not isinstance(said, str)  # noqa: S101 — the two words are handled above
            return httpx.Response(said[0], json=said[1])

        return httpx.MockTransport(handled)

    def served(self) -> str:
        """The Core on ``127.0.0.1``, for the dry run on the PC: its address."""
        core = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _answered(self, method: str) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                read = parsed(self.rfile.read(size).decode("utf-8")) if size else {}
                said = core.answer(method, self.path, read if isinstance(read, dict) else {})
                if said == "timeout":
                    time.sleep(core.seconds + 0.2)
                    said = (200, {"assignment_id": FAKE_WORK, "stopped": False})
                if said == "transport":
                    self.close_connection = True
                    self.connection.shutdown(socket.SHUT_RDWR)
                    return
                assert not isinstance(said, str)  # noqa: S101 — as in transport()
                data = json.dumps(said[1]).encode()
                self.send_response(said[0])
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:  # noqa: N802 — the name http.server calls
                self._answered("GET")

            def do_POST(self) -> None:  # noqa: N802 — the name http.server calls
                self._answered("POST")

            def log_message(self, *args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        return self.url

    def close(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()


FAKE_NODE: Final = "0b9d2f6e-0000-4b00-8a00-00000000f0f0"
FAKE_WORK: Final = "0b9d2f6e-0000-4b00-8a00-00000000f0f1"
FAKE_TASK: Final = "0b9d2f6e-0000-4b00-8a00-00000000f0f2"


F_LOADS: Final = (
    ("F3.b", "un lettore di GET /tasks/<id> ogni 0,2 s, come aspetta", "legge"),
    ("F3.c", "un POST /tasks/<id>/run ogni 0,2 s, come ela task run", "corre"),
)
"""The two loads of the Core (341 (3)): the block, what, and the word of the command on the Mac.
``corre`` on a live work answers ``assigned`` and writes nothing (``executive/runner.py``): it is
the Core walking the task, said so in the file."""
F_LOAD_PAUSE: Final = 0.2
"""The cadence of both loads of the Mac: ``PAUSE`` of the proof's ``aspetta``."""


async def a_series(
    report: Report,
    taken: Taken,
    block: str,
    kinds: Sequence[tuple[str, Callable[[], Awaitable[Reply]]]],
    count: int,
    *,
    after: float,
    between: float,
) -> None:
    """``count`` questions **in the regime of the node**: a request on the kept connection — the
    last one before a question, as the long poll of the take is —, ``after`` seconds, the
    question; the conditions of ``kinds`` taken in turn, so that a network episode falls on all of
    them; ``between`` seconds before the next. It ends when the work does, and says so."""
    with written(report, block) as asked:
        for index in range(count):
            why = taken.over()
            if why is not None:
                report.fact(f"{block} fermata dopo {index} domande su {count}: {why}")
                break
            phase, ask = kinds[index % len(kinds)]
            if await answered_before(report, taken, "della domanda"):
                await asyncio.sleep(after)
                asked.append(await asked_of(taken, ask, phase))
            await asyncio.sleep(between)


class AskedAtThePoint:
    """**The stop of F4**, as the node's own is to the adapter: at the navigation it asks the real
    question and records it, and :meth:`listen` lets the navigation go only after an answer that
    says «go on» — with no answer, or a stop, the launch ends there, as on the node."""

    def __init__(self, ask: Callable[[str], Awaitable[Question]], asked: list[Question]) -> None:
        self._ask = ask
        self._asked = asked
        self._goes_on = False
        self._stopped = asyncio.Event()

    def listen(self, where: str) -> None:
        if not self._goes_on:
            raise ToolStopped(where)

    def is_set(self) -> bool:
        return self._stopped.is_set()

    def stopped(self) -> Awaitable[object]:
        return self._stopped.wait()

    def asked(self, where: str) -> Awaitable[object]:
        return self._question(where)

    async def _question(self, where: str) -> None:
        one = await self._ask(where)
        self._asked.append(one)
        self._goes_on = one.stopped is False
        if one.stopped:
            self._stopped.set()


class NotThePage(Exception):  # noqa: N818 — what the launch met, counted by its name
    """A launch of F4 whose page was not the script's page with its field."""


def the_browser_of_the_node(
    stopping: asyncio.Event, chrome: Path, folder: Path, killed: Callable[[tuple[str, ...]], None]
) -> PlaywrightBrowser:
    """The empty browser as the node builds it on Windows, with the installed Chrome — and the
    kills of its closings told to ``killed``. The tests' seam: the suite launches nothing."""
    return PlaywrightBrowser(
        stopping,
        environment={
            "PATH": "",
            "HOME": str(Path.home()),
            "TMPDIR": str(folder),
            "LANG": LANGUAGE,
        },
        kept=_lasting(BROWSER_TIMEOUT_SECONDS),
        system="Windows",
        closing=BROWSER_CLOSE_GRACE_SECONDS,
        killed=killed,
        executable=chrome,
    )


@dataclass
class Launches:
    """What F4 did, launch by launch."""

    first: list[Question]
    second: list[Question]
    made: int = 0
    fallen: collections.Counter[str] = field(default_factory=collections.Counter)
    killed: list[str] = field(default_factory=list)

    async def one(
        self, ask: Callable[[str], Awaitable[Question]], chrome: Path, folder: Path, url: str
    ) -> None:
        """**One launch, as a** ``browser.act`` **of the node goes up to its first gesture**: the
        adapter's opening, with the question at the navigation; the page; its field, awaited and
        read; the question before the gesture, **and no gesture**. In the time of the tool; and
        every way out closes the page, then the browser."""
        stopping = asyncio.Event()
        browser = the_browser_of_the_node(stopping, chrome, folder, self.killed.extend)
        page: str | None = None
        try:
            async with asyncio.timeout(BROWSER_TIMEOUT_SECONDS):
                try:
                    opened = await browser.open(
                        url, boundary(frozenset({origin_of(url)})), AskedAtThePoint(ask, self.first)
                    )
                except ToolStopped:
                    return
                page = opened.page
                if opened.left is not None or opened.status != 200:
                    raise NotThePage
                if await browser.appeared(page, F_FIELD) != 1:
                    raise NotThePage
                await browser.field(page, F_FIELD)
                self.second.append(await ask(FIRST_GESTURE))
        finally:
            try:
                if page is not None:
                    await browser.close(page)
            finally:
                stopping.set()
                self.killed.extend(await browser.settle(_lasting(BROWSER_CLOSE_GRACE_SECONDS)))


async def f4(
    report: Report,
    taken: Taken,
    ask: Callable[[], Awaitable[Reply]],
    chrome: Path,
    folder: Path,
    count: int,
    *,
    between: float,
) -> None:
    """F4 (341 (4), 362): **the node's own path to its two questions** — ``PlaywrightBrowser.open``,
    the installed Chrome, Playwright's temporary folder with ``--user-data-dir`` (337 (a)) under
    ``TEMP`` and ``TMP`` in a folder of the script —, in the same loop as the launch, the gate and
    the driver: at the navigation, and before the first gesture with the page of the script loaded.
    **The two are two blocks of the file.** Before each launch a request, as the long poll of the
    take is; between the two questions nothing goes to the Core, as on the node. A launch that falls
    is counted by its type and the next one comes; :data:`F_FALLEN` in a row end the block. The
    adapter's own closing runs, as on the node since S1 — the 355 on decision 44."""

    async def asked(where: str) -> Question:
        return await asked_of(taken, ask, "", where)

    folder.mkdir(mode=0o700, exist_ok=True)
    pages = Pages()
    in_a_row = 0
    try:
        with (
            temporary_in(folder),
            written(report, "F4, prima del primo gesto") as second,
            written(report, "F4, alla navigazione") as first,
        ):
            launches = Launches(first, second)
            try:
                for index in range(count):
                    why = taken.over()
                    if why is None and in_a_row == F_FALLEN:
                        why = f"{F_FALLEN} lanci di fila caduti"
                    if why is not None:
                        report.fact(f"F4 fermata dopo {index} lanci su {count}: {why}")
                        break
                    if not await answered_before(report, taken, "del lancio"):
                        await asyncio.sleep(between)
                        continue
                    launches.made += 1
                    try:
                        await launches.one(asked, chrome, folder, pages.url(F_PAGE))
                        in_a_row = 0
                    except Exception as error:  # noqa: BLE001 — counted by its type, and the next
                        launches.fallen[type(error).__name__] += 1
                        in_a_row += 1
            finally:
                launches_said(report, launches, pages.requests.count(F_PAGE))
    finally:
        pages.close()


def launches_said(report: Report, launches: Launches, served: int) -> None:
    report.fact(
        f"F4: {launches.made} lanci; {len(launches.first)} arrivati alla navigazione, "
        f"{len(launches.second)} al primo gesto; la pagina dello script chiesta {served} volte; "
        "nessun gesto fatto"
    )
    fallen = ", ".join(f"{count} {name}" for name, count in sorted(launches.fallen.items()))
    report.fact(f"    lanci caduti: {fallen or 'nessuno'}")
    if launches.killed:
        report.fact(f"    F4, le chiusure hanno ucciso: {names_counted(launches.killed)}")


def part_f(
    report: Report,
    machine: Machine,
    ask: Callable[[str], str],
    *,
    real: bool,
    work: Work,
    core: str | None,
    state: Path,
    in_process: bool = False,
    load: bool = True,
    chrome: bool = False,
) -> None:
    """**Part F, the question of the node, measured** (answer 341; «La 341», the design after its
    adversary): the measure **is the PC's node for one step** — its identity, read as the node reads
    it, its secret and the Core's address kept out of the file —, takes the ``browser.read`` of the
    task Tommaso names, never runs it, and asks the questions a tool asks. A secco, against
    :class:`FakeCore`."""
    report.say("\n# Parte F — la domanda del nodo, misurata (risposta 341)")
    report.step("F0 — ciò che la parte F non misura, e l'orologio")
    for one in F_NOT_MEASURED:
        report.fact(one)
    clock = time.get_clock_info("perf_counter")
    report.fact(f"l'orologio delle domande: perf_counter, risoluzione {clock.resolution:.2e} s")
    fake: FakeCore | None = None
    if real:
        if core is None:
            report.skipped("manca --core: l'indirizzo del Core, come lo dice il .env del PC")
            return
        identity = read_identity(state)
        if identity is None:
            report.skipped(
                "il nodo di questo PC non ha un'identità: nessun node.json nella cartella"
            )
            return
        for kept in (identity.secret, identity.bearer, identity.device_id, core, *host_forms(core)):
            report.secret(kept)
        report.fact("l'id del nodo, il suo segreto e l'indirizzo del Core non entrano nel file")
        if not yes_or_no(
            ask,
            report,
            "Il nodo del PC è fermo — nella sua finestra hai premuto Ctrl-C, ed è uscito?",
        ):
            report.skipped(
                "il nodo del PC gira: due processi con la stessa identità si contenderebbero il "
                "lavoro"
            )
            return
    else:
        fake = FakeCore(QUESTION_SECONDS)
        core = fake.url if in_process else fake.served()
        identity = NodeIdentity(FAKE_NODE, secrets.token_hex(16))
    transport = fake.transport() if fake is not None and in_process else None
    if real:
        awake = machine.awake(True)
        if awake is not None:
            report.fact(f"il PC non resta sveglio da sé: {awake.said}")
    try:
        asyncio.run(
            _part_f(
                report,
                ask,
                real=real,
                work=work,
                core=core,
                identity=identity,
                fake=fake,
                transport=transport,
                load=load,
                chrome=chrome,
            )
        )
    finally:
        if real:
            machine.awake(False)
        if fake is not None:
            fake.close()


def host_forms(core: str) -> tuple[str, ...]:
    """The forms of the Core's address a line could carry: the host and port, and the host."""
    parts = urlsplit(core)
    return tuple(one for one in (parts.netloc, parts.hostname or "") if len(one) >= 6)


async def _part_f(
    report: Report,
    ask: Callable[[str], str],
    *,
    real: bool,
    work: Work,
    core: str,
    identity: NodeIdentity,
    fake: FakeCore | None,
    transport: httpx.AsyncBaseTransport | None = None,
    load: bool = True,
    chrome: bool = False,
) -> None:
    client = open_node_client(core, identity, transport)
    reading = power_reading("Windows") if real else None

    async def power() -> str:
        return (await reading()).value if reading is not None else "UNKNOWN"

    async def asked_here(question: str) -> str:
        return await asyncio.to_thread(ask, question)

    try:
        report.step("F0 — il nodo, per il Core, e nessun gemello")
        me = await client.whoami()
        tools = (me.body.get("available_tools") or []) if me.status == 200 else []
        if me.status != 200 or "browser-read" not in tools or me.body.get("revoked_at"):
            report.skipped(
                f"il Core non dice questo nodo attivo e con browser-read (status {me.status})"
            )
            return
        report.passed(
            "il Core conosce il nodo, non revocato, e il suo annuncio dichiara browser-read"
        )
        await asyncio.sleep(F_TWIN_SECONDS if real else 0.0)
        again = await client.whoami()
        if again.body.get("last_seen_at") != me.body.get("last_seen_at"):
            report.skipped(
                "un altro processo batte con l'identità di questo nodo: il nodo gira ancora, qui o "
                "altrove — la misura non chiede lavoro"
            )
            return
        report.passed(
            f"in {F_TWIN_SECONDS if real else 0:.0f} s nessuno ha battuto con questa identità"
        )
        report.step("F1 — il lavoro: lo step di browser.read del task della misura, mai eseguito")
        task = FAKE_TASK
        if real:
            report.say("Sul Mac, a batteria e sveglio (caffeinate -i), dalla cartella di ELA:")
            report.say('    uv run ela task create "la misura F" --privacy TRUSTED --json')
            report.say(f"    uv run ela task plan <id> --file {F_PLAN}")
            task = (await asked_here("Scrivi qui l'id del task della misura, poi Invio: ")).strip()
        beat = await client.report(status=NODE_IDLE, power_source=await power())
        if beat.status != 200:
            report.skipped(f"il Core non prende il battito della misura (status {beat.status})")
            return
        if real:
            report.say("Ora sul Mac: pmset -g batt deve dire «Battery Power»; poi:")
            report.say(f"    uv run ela task run {task}")
        taken = await order_of(client, power, F_ORDER_SECONDS if real else 10.0)
        if taken is None:
            report.skipped(
                f"nessuno step è arrivato al PC entro il suo tempo: sul Mac, adesso, "
                f"uv run ela task cancel {task}"
            )
            return
        if taken.task != task:
            report.failed(
                f"la misura ha preso lo step di un altro task ({taken.task[:8]}): non lo esegue e "
                "non lo consegna — scadrà come execution.interrupted; sul Mac ela task cancel di "
                "quel task"
            )
            return
        report.passed("la misura ha preso lo step del suo task: il record STARTED è del Core")
        if real:
            now = datetime.now()
            report.say(
                "Da qui la misura va da sé"
                + (", salvo gli Invio di F3.b e F3.c" if load else "")
                + ". F5 non viene prima delle "
                f"{now + timedelta(seconds=least_seconds(load=load)):%H:%M}, e aspetta fino alle "
                f"{now + timedelta(seconds=F_STOP_BY):%H:%M}: non fermare il task prima che la "
                "misura lo chieda."
            )
        keeper = asyncio.create_task(taken.kept())
        try:
            await blocks(
                report,
                taken,
                core=core,
                identity=identity,
                transport=transport,
                real=real,
                work=work,
                asked_here=asked_here,
                load=load,
                chrome=chrome,
            )
            if taken.lost is not None:
                report.failed(f"il lavoro della misura è finito prima della fine: {taken.lost}")
            report.step("F5 — la fine: la fermata dal Mac, e lo step chiuso senza aver agito")
            if real:
                report.say("Sul Mac, dalla cartella di ELA:")
                report.say(f"    uv run ela task cancel {taken.task}")
            elif fake is not None:
                fake.stopped = True
            await the_stop(report, taken, real=real)
            report.fact(f"rinnovi del lavoro durante la misura: {taken.renewals}")
        finally:
            keeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await keeper
    finally:
        await client.aclose()


async def order_of(
    client: NodeClient, power: Callable[[], Awaitable[str]], seconds: float
) -> Taken | None:
    """The step, taken as the node takes it: a beat ``IDLE``, then the long question of work, again
    until an order comes or ``seconds`` pass. ``None``: no order. Never an announcement — it would
    make the Core forget the pages held on the PC."""
    deadline = asyncio.get_running_loop().time() + seconds
    while asyncio.get_running_loop().time() < deadline:
        await client.report(status=NODE_IDLE, power_source=await power())
        asked = await client.ask()
        if asked.status == 200:
            body = asked.body
            return Taken(
                client,
                str(body["assignment_id"]),
                datetime.fromisoformat(str(body["expires_at"])),
                power,
                task=str((body.get("decision") or {}).get("task_id") or ""),
            )
    return None


def least_seconds(*, load: bool) -> float:
    """The least the blocks take, from the constants: the pauses of every series, and E6's shortest
    launch. The questions, the closings and the Enters are on top."""
    each = F_AFTER_THE_TAKE + F_BETWEEN
    loads = len(F_LOADS) * F_LOAD_QUESTIONS * each if load else 0.0
    return F_QUESTIONS * each + F_LAUNCHES * F_LAUNCH_LEAST + loads


async def blocks(
    report: Report,
    taken: Taken,
    *,
    core: str,
    identity: NodeIdentity,
    transport: httpx.AsyncBaseTransport | None,
    real: bool,
    work: Work,
    asked_here: Callable[[str], Awaitable[str]],
    load: bool,
    chrome: bool,
) -> None:
    """F2, F4, then F3.b and F3.c (361): **the two blocks that wait for a hand on the Mac come
    last**, and ``load`` false leaves them out. Each only while the cap of the work is far
    (:data:`F_CAP_GUARD`), looked at again after every Enter."""
    kept = renewing(taken.client, taken.assignment)
    new = a_new_connection(core, identity, taken.assignment, transport)
    after, between = (F_AFTER_THE_TAKE, F_BETWEEN) if real else (0.01, 0.01)

    def late(block: str) -> bool:
        why = taken.over()
        if why is not None:
            report.skipped(f"{block}: {why}")
        return why is not None

    report.step("F2 — la domanda dopo la presa: la connessione tenuta e una nuova, a turno")
    count = F_QUESTIONS if real else F_DRY_QUESTIONS
    await a_series(
        report,
        taken,
        "F2",
        (("tenuta", kept), ("nuova", new)),
        count,
        after=after,
        between=between,
    )
    report.step(
        "F4 — le due domande del nodo dopo un lancio del Chrome installato: alla navigazione, e "
        "prima del primo gesto (341 (4), 362)"
    )
    if not real and not chrome:
        report.skipped("a secco: nessun browser")
    elif not late("F4"):
        found = installed_chrome()
        if isinstance(found, InstalledChrome):
            launches = F_LAUNCHES if real else F_DRY_LAUNCHES
            await f4(
                report, taken, kept, found.path, work.root / "f4-tmp", launches, between=between
            )
        else:
            report.skipped(f"nessun Chrome installato: {getattr(found, 'reason', '')}")
    for block, what, word in F_LOADS:
        report.step(f"{block} — con {what} sul Mac (341 (3))")
        if not load:
            report.skipped(
                f"{block} non fatto: lasciato fuori con --senza-carico, perché aspetta la mano di "
                "Tommaso sul Mac; il Core sotto carico non è misurato in questa corsa"
            )
            continue
        if not real:
            report.skipped("a secco: nessun carico sul Mac")
            continue
        if late(block):
            continue
        report.say("Sul Mac, in un'altra finestra del Terminale, dalla cartella di ELA:")
        report.say(f"    uv run python scripts/misura_m13_11.py F --sul-mac {word} {taken.task}")
        await asked_here("Premi Invio quando il carico è partito. ")
        if not late(block):
            await a_series(
                report,
                taken,
                block,
                ((word, kept),),
                F_LOAD_QUESTIONS,
                after=after,
                between=between,
            )
        await asked_here("Ferma il carico sul Mac con Ctrl-C, poi premi Invio. ")


async def the_stop(report: Report, taken: Taken, *, real: bool) -> None:
    """F5: a question every second until the Core says the task was stopped — until
    :data:`F_STOP_BY` from the take —, each of them in the file; then the form ``stopped``, again
    while the Core says ``409 already_running`` or does not answer. **Never** ``refused``: on a
    task that has not ended it would write that the tool refused the decision, which is false.
    Without the stop nothing is delivered: the work expires, and its STARTED record makes the step
    ``execution.interrupted`` — whose sentence is true."""
    ask = renewing(taken.client, taken.assignment)
    deadline = taken.took + F_STOP_BY if real else time.perf_counter() + 5.0
    with written(report, "F5, fuori dal regime del nodo") as asked:
        while not (asked and taken.stopped) and taken.lost is None:
            if time.perf_counter() >= deadline:
                break
            asked.append(await asked_of(taken, ask))
            if not taken.stopped:
                await asyncio.sleep(1.0)
    if not taken.stopped:
        report.failed(
            "il task non è stato fermato: niente consegnato; il lavoro scadrà, e lo step sarà "
            "execution.interrupted"
        )
        return
    delivered: Reply | None = None
    for _ in range(F_DELIVERY_TRIES):
        try:
            delivered = await taken.client.deliver(
                {"assignment_id": taken.assignment, "form": "stopped"}
            )
        except httpx.TransportError as away:
            report.fact(f"la consegna senza risposta: {type(away).__name__}; la misura la ripete")
        else:
            if delivered.status != 409 or delivered.code != "already_running":
                break
        await asyncio.sleep(1.0)
    if delivered is None:
        report.failed("la consegna della fermata non ha avuto nessuna risposta: lo step scadrà")
        return
    step = delivered.body.get("step") if isinstance(delivered.body, dict) else None
    report.fact(f"consegnata la forma stopped: status {delivered.status}, lo step {step}")
    if delivered.status == 200 and step == "CANCELLED":
        report.passed("il task fermato dal Mac: lo step è CANCELLED, senza aver agito")
    else:
        report.failed("lo step della misura non si è chiuso con una fermata prima del punto")


def load_on_the_mac(word: str, task: str, seconds: float, api: Any = None) -> int:
    """**The load of the Core, on the Mac** (341 (3)): ``legge`` reads ``GET /tasks/<id>``,
    ``corre`` asks ``POST /tasks/<id>/run``, one every :data:`F_LOAD_PAUSE` s — the cadence and
    the client of the proof's ``aspetta`` —, until Ctrl-C or ``seconds``; at the end its own
    times, over the loopback. **It goes through ELA's own client, which reads the Mac's**
    ``.env`` **as every** ``ela`` **command does**: said in the file of the measure and to the
    reviewer. It writes no file."""
    if api is None:
        from ela.cli import client as cli_client

        api = cli_client.connect()
    times: list[int] = []
    deadline = time.monotonic() + seconds
    try:
        while time.monotonic() < deadline:
            began = time.perf_counter()
            if word == "legge":
                api.get(f"/tasks/{task}")
            else:
                api.post(f"/tasks/{task}/run")
            times.append(round((time.perf_counter() - began) * 1000))
            time.sleep(F_LOAD_PAUSE)
    except KeyboardInterrupt:
        pass
    said = f"il carico «{word}»: {len(times)} richieste" + (
        f"; ms min {min(times)}, mediana {nearest_rank(times, 50)}, max {max(times)}"
        if times
        else ""
    )
    print(said, flush=True)
    return 0


def strata_table(report: Report, part: str) -> None:
    report.say("\n## Gli strati — la tabella che vale dal 2026-11-20 (decisione 45)")
    if part == "F":
        report.say("La parte F non decide uno strato: misura la domanda del nodo (341).")
        return
    if part == "E":
        for name, (state, why) in strata_e(report.rows, report.notes.get("periodo")).items():
            report.say(f"- {name}: {state}" + (f" — {'; '.join(why)}" if why else ""))
        return
    if part == "C":
        decided = strata_c(report.rows)
    elif part == "D":
        decided = strata_d(report.rows)
    else:
        decided = strata(report.rows, part)
    for name, (state, why) in decided.items():
        report.say(f"- {name}: {state}" + (f" — {'; '.join(why)}" if why else ""))
    if decided["S1"][0] == decided["S2"][0] == STOPPED:
        report.say("Nessuno strato comincia: la milestone non comincia (decisione 14).")


def removed(folder: Path) -> bool:
    """The folder taken away — again, a few times, if a process that just ended still held a
    file —, and verified."""
    for _ in range(5):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return True
        time.sleep(1.0)
    return not folder.exists()


def said_left(report: Report, machine: Machine) -> None:
    """What the script's own closings left alone or out of a tree since the last step (decision 230
    (a) and (b)), said under the step it happened in."""
    for one in machine.left_alone():
        report.fact(f"lasciato stare o fuori, in una chiusura dello script: {one}")


def the_end(report: Report, machine: Machine, work: Work) -> None:
    report.step("la fine: i processi dello script, la cartella temporanea, il file")
    problems: list[str] = []
    table = machine.processes()
    if isinstance(table, Failure):
        report.fact(f"i processi non si leggono: {table.said}")
        problems.append("i processi dello script non si verificano")
    else:
        members, left_out = tree(machine.pid(), table)
        alive = members[1:]
        if not members:
            report.fact("lo script non è nella tabella dei processi con la sua nascita")
            problems.append("i processi dello script non si verificano")
        else:
            report.fact(f"processi dello script vivi alla fine: {counted(alive)}")
        if members and left_out:
            report.fact(
                f"lasciati fuori dall'albero, la nascita non si legge: {names_counted(left_out)}"
            )
            problems.append(
                "dei processi sotto lo script non si verificano: la nascita non si legge"
            )
        if alive:
            for one in alive:
                why = machine.end(one)
                if why is not None:
                    report.fact(f"{one.name}, lasciato stare: {why}")
            problems.append("dei processi dello script erano vivi alla fine")
    said_left(report, machine)
    gone = removed(work.root)
    report.fact(
        f"la cartella temporanea della misura, con i profili, non c'è più: {'sì' if gone else 'no'}"
    )
    if not gone:
        problems.append("la cartella temporanea della misura è rimasta")
    for problem in problems:
        report.failed(problem)


def the_file(report: Report) -> None:
    """The file read back from the disk: nothing it must not carry — or FALLITO, and it does not
    leave the PC (step 7 of the guide)."""
    found = report.found_in_the_file()
    if found:
        report.fact("nel file: " + " e ".join(found))
        report.failed(
            "il file porta ciò che non deve: non lascia il PC — dillo al revisore (passo 7)"
        )
    else:
        report.fact(
            "nel file: niente di ciò che non deve — nessun valore trattenuto, nessun indirizzo, "
            "né la casa, né un nome utente, né il nome della macchina, né un SID"
        )
        report.passed("il file si rilegge pulito, e si può mandare")


# ---------------------------------------------------------------------------------------------
# La misura
# ---------------------------------------------------------------------------------------------


def duty(report: Report, what: str, call: Callable[[], None]) -> None:
    """A duty of the closing: one that breaks is FALLITO, and the closing goes on to the file."""
    try:
        call()
    except Exception as error:  # noqa: BLE001 — a duty not verified is said, never left silent
        report.failed(f"{what} si è rotta: {type(error).__name__} alla riga {line_of(error)}")


def line_of(error: BaseException) -> int:
    here, found, trace = str(Path(__file__).resolve()), 0, error.__traceback__
    while trace is not None:
        if str(Path(trace.tb_frame.f_code.co_filename).resolve()) == here:
            found = trace.tb_lineno
        trace = trace.tb_next
    return found


def measure(
    report: Report,
    part: str,
    mode: str,
    *,
    machine: Machine,
    ask: Callable[[str], str],
    temporary: Path | None = None,
    core: str | None = None,
    state: Path | None = None,
    in_process: bool = False,
    load: bool = True,
    chrome: bool = False,
) -> int:
    real = mode == "vera"
    report.say(
        f"Quando: {datetime.now():%Y-%m-%d %H:%M:%S}; il commit: {machine.commit()}; il "
        f"sistema: {machine.system()}"
    )
    if not real:
        report.say("A secco: niente di ciò che segue è una misura del PC; dice se lo script gira.")
    root = Path(tempfile.mkdtemp(prefix="ela-misura-m1311-", dir=temporary)).resolve()
    work = Work(root, machine.environ)
    vaults: list[Vault] = []
    pages = Pages() if part in ("A", "C", "D", "E") and real else None

    def ended(number: int, frame: object) -> None:
        raise Interrupted(signal.Signals(number).name)

    names = ("SIGHUP", "SIGTERM", "SIGBREAK")
    watched = [getattr(signal, one) for one in names if hasattr(signal, one)]
    before = {one: on_signal(one, ended) for one in watched}
    try:
        if part == "A":
            part_a(report, machine, real=real, work=work, pages=pages)
        elif part == "B":
            part_b(report, machine, ask, real=real, work=work, vaults=vaults)
        elif part == "C":
            part_c(report, machine, ask, real=real, work=work, pages=pages, vaults=vaults)
        elif part == "D":
            part_d(report, machine, real=real, work=work, pages=pages)
        elif part == "E":
            part_e(report, machine, real=real, work=work, pages=pages)
        else:
            part_f(
                report,
                machine,
                ask,
                real=real,
                work=work,
                core=core,
                state=ela_home() if state is None else state,
                in_process=in_process,
                load=load,
                chrome=chrome,
            )
    except (KeyboardInterrupt, Interrupted) as stop:
        report.interrupted = True
        report.say(
            f"\nINTERROTTA ({type(stop).__name__}) al passo {report.number}: ciò che segue è la "
            "chiusura, e dice da sé che cosa ha verificato."
        )
    except FenceBroken as broken:
        report.step("una recinzione")
        report.failed(f"una recinzione non ha tenuto: {broken}; la parte si ferma qui")
    except Exception as error:  # noqa: BLE001 — a defect of the measure is said, then cleaned up
        report.step("un errore della misura")
        report.failed(
            f"la misura si è rotta: {type(error).__name__} alla riga {line_of(error)} di "
            "scripts/misura_m13_11.py; ciò che segue è la chiusura"
        )
    finally:
        quiet = on_signal(signal.SIGINT, signal.SIG_IGN)
        for one in watched:
            on_signal(one, signal.SIG_IGN)
        try:
            if vaults:
                duty(report, "la chiusura del vault", lambda: close_the_vault(report, vaults[0]))
            if pages is not None:
                pages.close()
            duty(report, "la fine", lambda: the_end(report, machine, work))
            strata_table(report, part)
            the_file(report)
            report.verdict()
        finally:
            if quiet is not None:
                on_signal(signal.SIGINT, quiet)
            for one, handler in before.items():
                if handler is not None:
                    on_signal(one, handler)
    return 0 if report.ok else 1


def default_out(part: str, mode: str) -> Path:
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    tag = "" if mode == "vera" else "a-secco-"
    return Path.home() / "Downloads" / f"misura-m13.11-{tag}{part}-{stamp}.txt"


def main(
    argv: Sequence[str] | None = None,
    ask: Callable[[str], str] = input,
    machine: Machine | None = None,
    temporary: Path | None = None,
    echo: Callable[[str], None] = screen,
    in_process: bool = False,
) -> int:
    """``in_process`` is the tests' seam for part F a secco: the script's Core handed to the
    client in this process, since the fence of the suite lets no transport of httpx through."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "parte",
        choices=("A", "B", "C", "D", "E", "F"),
        help=(
            "A senza account, B con il vault, C ciò che A e B non dicono (con il vault), D la "
            "finestra del login su una cartella libera e il nodo che muore (senza vault), E il "
            "Chrome installato, con una cartella dello script (senza vault), F la domanda del "
            "nodo, misurata (341)"
        ),
    )
    parser.add_argument(
        "--a-secco",
        action="store_const",
        const="a-secco",
        dest="mode",
        help="nessun browser lanciato, salvo con --con-chrome, e nessuna domanda; per B e C un "
        "vault finto dello script",
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--core", default=None, help="F: l'indirizzo del Core, come lo dice il .env del PC"
    )
    parser.add_argument(
        "--stato",
        type=Path,
        default=None,
        help="F: la cartella in cui il nodo tiene la sua identità, se non è ~\\.ela",
    )
    parser.add_argument(
        "--sul-mac",
        nargs=2,
        metavar=("CARICO", "TASK"),
        default=None,
        help="F, sul Mac: il carico del Core — legge o corre — sul task della misura",
    )
    parser.add_argument("--secondi", type=float, default=600.0)
    parser.add_argument(
        "--senza-carico",
        action="store_true",
        help="F: senza F3.b e F3.c, che aspettano la mano di Tommaso sul Mac (361)",
    )
    parser.add_argument(
        "--con-chrome",
        action="store_true",
        help="F a secco: tre lanci del Chrome installato contro il Core finto dello script",
    )
    arguments = parser.parse_args(argv)
    part, mode = arguments.parte, arguments.mode or "vera"
    if arguments.senza_carico and (part != "F" or arguments.sul_mac is not None):
        parser.error("--senza-carico vuole la parte F, sul PC")
    if arguments.con_chrome and (part != "F" or mode != "a-secco"):
        parser.error("--con-chrome vuole la parte F, a secco")
    if arguments.sul_mac is not None:
        word, task = arguments.sul_mac
        if part != "F" or word not in ("legge", "corre"):
            parser.error("--sul-mac vuole la parte F, e legge o corre")
        return load_on_the_mac(word, task, arguments.secondi)
    asked_here = mode == "vera" and part in ("B", "C") and ask is input
    if asked_here and not (sys.stdin.isatty() and sys.stderr.isatty()):
        print(
            f"La parte {part} vuole un terminale, con lo stderr sullo schermo: bw chiede lì la "
            "password principale.",
            file=sys.stderr,
        )
        return 2
    here = machine or Pc()
    users, machines = here.who()
    report = Report(
        arguments.out or default_out(part, mode),
        echo,
        Filter(home=here.home(), users=users, machines=machines),
    )
    report.say(f"# La misura di M13.11, parte {part} ({mode})\n\nIl file: {report.path}\n")
    try:
        return measure(
            report,
            part,
            mode,
            machine=here,
            ask=ask,
            temporary=temporary,
            core=arguments.core,
            state=arguments.stato,
            in_process=in_process,
            load=not arguments.senza_carico,
            chrome=arguments.con_chrome,
        )
    finally:
        report.say(f"\nIl file: {report.path}")
        report.close()


if __name__ == "__main__":
    raise SystemExit(main())
