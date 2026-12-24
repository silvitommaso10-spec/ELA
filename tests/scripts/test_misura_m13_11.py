"""``scripts/misura_m13_11.py`` before Tommaso runs it on the PC: what it writes, what it launches,
and the word it gives each row (SPEC of M13.11, «Test previsti — dello script»).

The measure runs on Tommaso's PC, with the Smart App Control on, and its file travels by email. So
what it decides on the way is tested here first, each with its negative: **the filter** — a key, a
name of the user, an address, the home, the name of the machine and a SID never reach the file, and
the reading back says so —; **the rule** — the outcome a fake builds gives the word of the table,
and whether it stops the stratum; and the table of the strata —; **the launches of ``bw``** — a
closed list, never a password or a key in ``argv``, the key only as ``BW_SESSION`` —; **the
installed Chrome** — only its exact paths, and nothing under its folder —; **part B without
Bitwarden's signature launches no ``bw``**; and **the dry run of both parts** writes a clean file.

**Everything here is a fake** (M13.17b): the PC is :class:`FakePc`, which launches nothing — the
vault of the dry run is the script's own program, run in this process —; what only Windows answers
is in ``tests/scripts/test_misura_m13_11_windows.py``, on the line of the job ``node-windows``.
"""

from __future__ import annotations

import asyncio
import base64
import importlib.util
import io
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from functools import cache
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, Final

import pytest

from tests import machines

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "misura_m13_11.py"
USER = "Utente-Finto"
MACHINE = "PC-FINTO-07"
USER_SID = "S-1-5-21-1111111111-2222222222-3333333333-1001"
ADDRESS = "finto@example.invalid"
"""The address the script's fake vault prints in its status: never in the file."""
OPENJS = "CN=OpenJS Foundation, O=OpenJS Foundation, L=San Francisco, S=California, C=US"
GOOGLE = "CN=Google LLC, O=Google LLC, L=Mountain View, S=California, C=US"
BITWARDEN = "CN=Bitwarden Inc., O=Bitwarden Inc., L=Santa Barbara, S=California, C=US"
PROTECTED_SDDL = f"O:{USER_SID}G:{USER_SID}D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)"
SECRET_OF_THE_PC = "valore-della-macchina-che-non-passa"  # pragma: allowlist secret — invented
SHELL_FILES = (
    "chrome-headless-shell.exe",
    "libEGL.dll",
    "libGLESv2.dll",
    "vk_swiftshader.dll",
    "vulkan-1.dll",
)
CFT_FILES = ("chrome.exe", "chrome.dll", "chrome_elf.dll", "libEGL.dll")


@cache
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("misura_m13_11_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Blocked(OSError):
    """What ``CreateProcess`` raises for a file the policy blocked: os error 4551, with the
    sentence of an Italian Windows — built here on a machine whose ``OSError`` has no
    ``winerror``."""

    winerror = 4551

    def __init__(self) -> None:
        super().__init__(22, "Un criterio di controllo dell'applicazione ha bloccato il file")


@dataclass(frozen=True)
class Call:
    argv: tuple[str, ...]
    env: Mapping[str, str] | None
    stdin: bytes | None
    interactive: bool
    at: float = 0.0
    """The fake PC's monotonic clock when the call was made (part C)."""


class Tommaso:
    """Tommaso, for a test: his server, Enter, and «no» to every yes-or-no. Every question kept."""

    def __init__(self, region: str = "eu") -> None:
        self.region = region
        self.asked: list[str] = []

    def __call__(self, question: str) -> str:
        self.asked.append(question)
        if "(com/eu)" in question:
            return self.region
        if "Invio" in question:
            return ""
        return "n"


@dataclass
class FakePc:
    """A PC that launches nothing and remembers what it was asked. Every answer is the one a PC
    with everything in order would give, unless the test says otherwise."""

    registry_value: Any = 1
    defender_value: Any = "On"
    version: tuple[int, int, int] = (3, 12, 13)
    pwsh: bool = True
    missing: set[str] = field(default_factory=set)
    installed_chrome: bool = False
    signatures: dict[str, tuple[str, str]] = field(default_factory=dict)
    launches: dict[str, str] = field(default_factory=dict)
    adapters: tuple[str, str, str] = ("False", "BrowserUnsupported", "False")
    reads: dict[str, str] = field(default_factory=dict)
    cookie_found: bool = True
    running: tuple[str, ...] = ("Default", "SingletonLock", "lockfile")
    folder_said: tuple[str, str] = ("0777", "AttributeError: module 'os' has no attribute 'getuid'")
    descriptor: str = PROTECTED_SDDL
    seconds: tuple[float, ...] = (0.4,) * 10
    left: tuple[tuple[int, str], ...] = ()
    remaining: tuple[tuple[int, str], ...] = ()
    pipe: dict[str, bytes] = field(default_factory=dict)
    shell_ran: dict[str, Any] = field(default_factory=dict)
    shell_versions: dict[str, str] = field(
        default_factory=lambda: {"powershell.exe": "5.1.26100.1", "pwsh.exe": "7.4.6"}
    )
    alive_at_the_end: list[tuple[Any, ...]] = field(default_factory=list)
    bw_there: bool = True
    bw_signature: tuple[str, str] = ("Valid", BITWARDEN)
    asked: list[Path] = field(default_factory=list)
    listed: list[Path] = field(default_factory=list)
    read: list[Path] = field(default_factory=list)
    ran: list[Call] = field(default_factory=list)
    browsers: list[tuple[Any, ...]] = field(default_factory=list)
    killed: list[int] = field(default_factory=list)
    keys: list[str] = field(default_factory=list)
    vault: dict[str, Any] = field(default_factory=dict)
    # Part C
    sandboxes: dict[bool, Any] = field(default_factory=dict)
    by_itself: Any = None
    holding: Any = None
    jobbed: Any = None
    killings: dict[str, Any] = field(default_factory=dict)
    after: Any = None
    piped: Any = None
    shas: dict[str, str] = field(default_factory=dict)
    monotonic: float = 1000.0
    wall: float = 1_800_000_000.0
    slept: float = 0.0
    """Seconds the fake PC sleeps during its first pause: the wall's clock goes on, the monotonic
    does not."""
    key_falls: bool = False
    falls_with: str = "lock"
    """What ends the key when it falls: ``lock`` — the vault says ``locked`` — or ``logout``."""
    """The key of the vault ends by itself once the fake clock has passed the hour of ADR 0063
    §3."""
    awakened: list[bool] = field(default_factory=list)
    pauses: int = 0
    unsaid: dict[str, list[str]] = field(default_factory=dict)
    """What the closings of the fake PC leave alone, by the method in which they do: said once, when
    the measure asks after the step."""
    script_birth: int | None = 2_000_000
    c_takes: float = 0.0
    """Seconds C1–C5 take on the fake clocks: the channel of C5 moves them on."""
    c_sleeps: float = 0.0
    """Seconds the fake PC sleeps during C1–C5: the wall's clock goes on, the other does not."""
    pending: list[str] = field(default_factory=list)
    orphaned: dict[str, Any] = field(default_factory=dict)
    """What the fake A5 (ii) says beyond the tree, the alive and the remaining (answer 233)."""
    # Part D
    window: Any = None
    # Part E
    program_chrome: bool = False
    """Whether the installed Chrome is at ``%ProgramFiles%`` — the one part E launches (E0)."""
    program_signature: tuple[str, str] = ("Valid", GOOGLE)
    e_windows: dict[str, Any] = field(default_factory=dict)
    """E1, by step: ``chiuso`` and ``windows``."""
    e_sandboxes: dict[str, Any] = field(default_factory=dict)
    """E2, by sub-row: ``profilo`` and ``senza``."""
    foreign: list[Any] = field(default_factory=lambda: [True, True])
    """What the two readings of E5 answer, in order."""
    timings: dict[bool, list[Any]] = field(default_factory=dict)
    """E6, by «with the profile»: the seconds of each opening, or a :class:`Failure`."""
    first_window: Any = None
    """E3 la finestra prima (decision 284)."""
    together: Any = None
    """E7 S1 tutto insieme (decision 283)."""

    def __post_init__(self) -> None:
        home = Path.home()
        self.environ: dict[str, str] = {
            "LOCALAPPDATA": str(home / "AppData" / "Local"),
            "ProgramFiles": str(home / "Program Files"),
            "ProgramFiles(x86)": str(home / "Program Files (x86)"),
            "SystemRoot": "C:\\Windows",
            "TEMP": str(home / "AppData" / "Local" / "Temp"),
            "PSModulePath": "C:\\una\\cartella\\di\\moduli",
            "ELA_SEGRETO_FINTO": SECRET_OF_THE_PC,
        }
        if not self.pipe:
            key = script().KEY_LINE.encode("ascii")
            self.pipe = {"powershell.exe": key + b"\r\n??????? ?\r\n", "pwsh.exe": key + b"\n"}

    # Who and where

    def system(self) -> str:
        return "Windows"

    def pid(self) -> int:
        return 4242

    def home(self) -> str:
        return str(Path.home())

    def who(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        return (USER,), (MACHINE,)

    def commit(self) -> str:
        return "abc1234"

    def python(self) -> tuple[int, int, int]:
        return self.version

    def windows(self) -> list[str]:
        return [
            "sistema: Windows 11, versione 10.0.26100, AMD64",
            f"il nome della macchina: {MACHINE}",
            f"l'utente: {USER}",
        ]

    def registry_sac(self) -> Any:
        return self.registry_value

    def defender_sac(self) -> Any:
        return self.defender_value

    def shells(self) -> dict[str, Path | None]:
        windows = Path("C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
        seven = Path(self.environ["ProgramFiles"]) / "PowerShell" / "7" / "pwsh.exe"
        return {"powershell.exe": windows, "pwsh.exe": seven if self.pwsh else None}

    def processes(self) -> dict[int, Any]:
        """The script is 4242, born at 2 000 000; who launched it, before; what is alive at the end,
        with the birth the test gives, or one after the script's."""
        self._closed_by("processes")
        proc = script().Proc
        table = {
            4242: proc(4241, "python.exe", self.script_birth),
            4241: proc(4000, "python.exe", 1_900_000),
            4000: proc(3000, "uv.exe", 1_800_000),
            3000: proc(100, "powershell.exe", 1_700_000),
            100: proc(1, "WindowsTerminal.exe", 1_000_000),
        }
        for index, (pid, parent, name, *birth) in enumerate(self.alive_at_the_end):
            table[pid] = proc(parent, name, birth[0] if birth else 2_000_001 + index)
        return table

    # Files

    def chrome(self) -> Path:
        return Path(self.environ["LOCALAPPDATA"], "Google", "Chrome", "Application", "chrome.exe")

    def bw(self) -> Path:
        return Path.home() / ".ela" / "bin" / "bw.exe"

    def program_files_chrome(self) -> Path:
        return Path(self.environ["ProgramFiles"], "Google", "Chrome", "Application", "chrome.exe")

    def is_file(self, path: Path) -> bool:
        self.asked.append(path)
        if path == self.node():
            return True
        if path == self.program_files_chrome():
            return self.program_chrome
        if path == self.bw():
            return self.bw_there
        return self.installed_chrome and path == self.chrome()

    def registry(self) -> tuple[Path, str]:
        return Path(self.environ["LOCALAPPDATA"]) / "ms-playwright", "la cartella di Windows"

    def lock(self) -> list[tuple[str, str]]:
        self._closed_by("lock")
        return [
            ("chromium", "1243"),
            ("chromium-headless-shell", "1243"),
            ("ffmpeg", "1011"),
            ("winldd", "1007"),
        ]

    def node(self) -> Path:
        return Path.home() / "ELA" / ".venv" / "playwright" / "driver" / "node.exe"

    def pe_files(self, folder: Path) -> list[Path]:
        self.listed.append(folder)
        if folder.name in self.missing:
            return []
        if folder.name == "chromium_headless_shell-1243":
            return [folder / "chrome-headless-shell-win64" / name for name in SHELL_FILES]
        if folder.name == "chromium-1243":
            return [folder / "chrome-win64" / name for name in CFT_FILES]
        if folder.name == "ffmpeg-1011":
            return [folder / "ffmpeg-win64.exe"]
        return []

    def file_facts(self, paths: Sequence[Path]) -> dict[Path, Any]:
        self.read.extend(paths)
        found = {}
        for path in paths:
            if path == self.bw():
                status, subject = self.bw_signature
            elif path == self.program_files_chrome():
                status, subject = self.program_signature
                digest = self.shas.get("installed") or "cd" * 32
                found[path] = script().FileFacts(4264600, digest, status, subject, "158.0.8127.107")
                continue
            elif path.name in self.signatures:
                status, subject = self.signatures[path.name]
            elif path.name == "node.exe":
                status, subject = "Valid", OPENJS
            elif "chromium-1243" in path.parts or path == self.chrome():
                status, subject = "Valid", GOOGLE
            else:
                status, subject = "NotSigned", ""
            digest = self.shas.get(path.name) or script().A2_SHA256.get(path.name) or "ab" * 32
            found[path] = script().FileFacts(1000, digest, status, subject, "131.0.0.0")
        return found

    # Launches

    def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        stdin: bytes | None = None,
        interactive: bool = False,
        timeout: float | None = 60.0,
    ) -> Any:
        self.ran.append(Call(tuple(argv), env, stdin, interactive, self.monotonic))
        if len(argv) > 1 and argv[1].endswith("bw-finto.py"):
            return self._vault(argv[2:], env or {}, stdin)
        name = Path(argv[0]).name
        if name == "bw.exe":
            if self.launches.get(name) == "blocked":
                raise Blocked()
            return self._vault(argv[1:], env or {}, stdin)
        if name in ("powershell.exe", "pwsh.exe"):
            return self._pipe(name, argv)
        label = name
        if "chromium-1243" in Path(argv[0]).parts:
            label = "cft"
        elif Path(argv[0]) == self.chrome():
            label = "installed"
        if self.launches.get(label) == "blocked":
            raise Blocked()
        first = {"node.exe": "v22.12.0", "ffmpeg-win64.exe": "ffmpeg version n7.1"}.get(
            name, f"<html><head><title>{script().TITLE}</title></head></html>"
        )
        return script().Ran(0, first, "", 5)

    def _vault(self, arguments: Sequence[str], env: Mapping[str, str], stdin: bytes | None) -> Any:
        if not self.vault:
            # the script's code under the script's name: the fences see it (M13.17b, decision 3)
            exec(compile(script().FAKE_VAULT, str(SCRIPT), "exec"), self.vault)  # noqa: S102
        if self.key_falls and self.monotonic - 1000.0 >= script().VAULT_OPEN_SECONDS:
            self.vault["answer"]([self.falls_with], dict(env), b"")
            self.key_falls = False
        code, out, err = self.vault["answer"](list(arguments), dict(env), stdin or b"")
        if arguments[:1] in (["login"], ["unlock"]) and code == 0:
            self.keys.append(out)
        return script().Ran(code, script().what_it_printed(out.encode("utf-8")), err.strip(), 3)

    def _pipe(self, name: str, argv: Sequence[str]) -> Any:
        """A shell of B3: blocked before it starts, as ``CreateProcess`` raises it; or started, with
        the file of the second program born only if the test gave its bytes, and the exit and what
        it said that the test gave (answer 74)."""
        if self.launches.get(name) == "blocked":
            raise Blocked()
        line = base64.b64decode(argv[-1]).decode("utf-16-le")
        out = re.findall(r"'((?:[^']|'')*)'", line)[-1].replace("''", "'")
        if name in self.pipe:
            Path(out).write_bytes(self.pipe[name])
        if name in self.shell_ran:
            return self.shell_ran[name]
        return script().Ran(0, self.shell_versions.get(name, ""), "", 9)

    def end(self, member: Any) -> str | None:
        self.killed.append(member.pid)
        return None

    # Browsers

    def _attempt(self, key: str) -> Any:
        outcome = self.reads.get(key, "reads")
        if outcome == "reads":
            return script().Attempt(script().TITLE)
        if outcome == "blocked":
            return script().Attempt(None, "Error", "spawn UNKNOWN, os error 4551")
        return script().Attempt(None, "BrowserFailed", "Target page, context or browser closed")

    def adapters_installed(self, registry: Path) -> tuple[str, str, str]:
        self.browsers.append(("installed", registry))
        return self.adapters

    def adapter_title(self, url: str) -> Any:
        self.browsers.append(("adapter", url))
        return self._attempt("adapter")

    def shell_title(self, url: str, *, whole: bool) -> Any:
        self.browsers.append(("shell", url, whole))
        return self._attempt("intero" if whole else "chiuso")

    def cft_title(self, url: str, folder: Path, *, window: bool, whole: bool) -> Any:
        self.browsers.append(("cft", url, folder, window, whole))
        mode = "finestra" if window else "senza"
        return self._attempt(f"cft-{mode}-{'intero' if whole else 'chiuso'}")

    def cookie_twice(self, origin: str, folder: Path, *, whole: bool) -> Any:
        self.browsers.append(("cookie", origin, folder, whole))
        return script().Cookie(self.cookie_found, self.running, ("Default",))

    def folder_check(self, folder: Path) -> tuple[str, str]:
        self.browsers.append(("folder", folder))
        return self.folder_said

    def sddl(self, folder: Path) -> Any:
        return self.descriptor

    def closings(self, kind: str, url: str, folder: Path, *, how: str) -> Any:
        self.browsers.append(("closings", kind, folder, how))
        return script().Closings(self.seconds)

    def orphans(self, kind: str, url: str, folder: Path, *, how: str) -> Any:
        self.browsers.append(("orphans", kind, folder, how))
        self._closed_by("orphans")
        tree = (
            (10, "node.exe"),
            (11, "chrome-headless-shell.exe"),
            (12, "chrome-headless-shell.exe"),
        )
        return script().Orphans(tree, self.left, self.remaining, **self.orphaned)

    # Part C

    def sandboxed(
        self,
        url: str,
        folder: Path,
        *,
        window: bool,
        chrome: Path | None = None,
        empty: bool = False,
    ) -> Any:
        self.browsers.append(("sandboxed", url, folder, window, chrome, empty))
        if chrome is not None:
            return self.e_sandboxes.get("senza" if empty else "profilo") or a_sandbox()
        return self.sandboxes.get(window) or a_sandbox()

    def alone(self, cft: Path, folder: Path) -> Any:
        self.browsers.append(("alone", cft, folder))
        return self.by_itself or by_itself()

    def held(self, url: str, folder: Path, cft: Path, *, installed: bool = False) -> Any:
        self.browsers.append(("held", url, folder, cft, installed))
        self._closed_by("held")
        return self.holding or a_hold()

    def in_a_job(self, url: str, folder: Path, *, chrome: Path | None = None) -> Any:
        self.browsers.append(("in_a_job", url, folder, chrome))
        return self.jobbed or script().InJob(
            True, script().Attempt(script().TITLE), (("node.exe", True), ("chrome.exe", True))
        )

    def hung(self, url: str, folder: Path, *, how: str, chrome: Path | None = None) -> Any:
        self.browsers.append(("hung", url, folder, how, chrome))
        return self.killings.get(how) or script().Killed(
            ((10, "node.exe"), (11, "chrome.exe"), (12, "chrome.exe")), 2
        )

    def after_kill(self, url: str, folder: Path) -> Any:
        self.browsers.append(("after_kill", url, folder))
        return self.after or script().AfterKill(("Default",), (), script().Attempt(script().TITLE))

    def channel(self) -> Any:
        self.browsers.append(("channel",))
        self.monotonic += self.c_takes
        self.wall += self.c_takes + self.c_sleeps
        self._closed_by("channel")
        return self.piped or script().Channel(
            None,
            script().KEY_LINE.encode("ascii"),
            "rifiutato, errore 231",
            "rifiutato, errore 5",
            f"D:P(A;;FA;;;{USER_SID})",
        )

    def clock(self) -> tuple[float, float]:
        return self.monotonic, self.wall

    def pause(self, seconds: float) -> None:
        self.pauses += 1
        self.monotonic += seconds
        self.wall += seconds + self.slept
        self.slept = 0.0

    def awake(self, on: bool) -> Any:
        self.awakened.append(on)
        return None

    def window_alone(
        self,
        cft: Path,
        folder: Path,
        pages: Any,
        *,
        extra: Mapping[str, str] | None = None,
        look: bool = False,
    ) -> Any:
        self.browsers.append(("window_alone", cft, folder, dict(extra or {}), look))
        self._closed_by("window_alone")
        if look:
            return self.e_windows.get("windows" if extra else "chiuso") or a_window(
                title=(f"{script().TITLE} - Google Chrome",), holders=((30, "Google Chrome"),)
            )
        return self.window or a_window()

    def window_first(self, chrome: Path, folder: Path, pages: Any, extra: Mapping[str, str]) -> Any:
        self.browsers.append(("window_first", chrome, folder, dict(extra)))
        return self.first_window or a_first_window()

    def s1_together(self, chrome: Path, folder: Path, pages: Any) -> Any:
        self.browsers.append(("s1_together", chrome, folder))
        return self.together or all_together()

    def foreign_chrome(self) -> Any:
        self.browsers.append(("foreign_chrome",))
        return self.foreign.pop(0) if self.foreign else False

    def timed(self, pages: Any, path: str, folder: Path, *, chrome: Path, profile: bool) -> Any:
        self.browsers.append(("timed", path, folder, chrome, profile))
        times = self.timings.setdefault(profile, [3.0] * 5)
        return times.pop(0) if times else script().Failure("non misurato")

    def left_alone(self) -> tuple[str, ...]:
        said, self.pending = tuple(self.pending), []
        return said

    def _closed_by(self, method: str) -> None:
        self.pending.extend(self.unsaid.get(method, ()))


MODES = ("senza", "finestra")
HOWS = ("chiuso", "intero")
"""The labels of the modes of A3.2 (c) and of their environments, as the fake reads them."""
THE_HOME = "<la casa del test>"
"""Where an id of a ``parametrize`` would say the home: it is read in the test, not at the
collection — a home is one for each process of pytest, and the workers of xdist must collect the
same tests."""


def a_filter() -> Any:
    return script().Filter(home=str(Path.home()), users=(USER,), machines=(MACHINE,))


def measured(tmp_path: Path, fake: FakePc, part: str, mode: str = "vera", **asked: Any) -> Any:
    """``measure`` on ``fake``, as ``main`` calls it: the report, closed, with its rows."""
    temporary = tmp_path / "temporanea"
    temporary.mkdir(exist_ok=True)
    report = script().Report(tmp_path / f"misura-{part}.txt", lambda line: None, a_filter())
    try:
        report.code = script().measure(
            report, part, mode, machine=fake, ask=asked.get("ask") or Tommaso(), temporary=temporary
        )
    finally:
        report.close()
    report.text = report.path.read_text(encoding="utf-8")
    return report


def verdict(word: str, stops: bool = False) -> Any:
    return script().Verdict(word, stops)


def never_in(text: str, fake: FakePc) -> None:
    """What no file of the measure may hold, whatever it measured."""
    for forbidden in (USER, MACHINE, USER_SID, ADDRESS, str(Path.home()), SECRET_OF_THE_PC):
        assert forbidden.lower() not in text.lower(), forbidden
    for key in fake.keys:
        assert key not in text


# --- the filter ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("line", "shown"),
    [
        (
            "C:\\Users\\Utente-Finto\\AppData\\Local\\ms-playwright",
            "~\\AppData\\Local\\ms-playwright",
        ),
        ("C:\\Users\\UTENTE~1\\AppData\\Local\\Temp\\x", "~\\AppData\\Local\\Temp\\x"),
        ("C:/Users/Utente-Finto/ELA", "~/ELA"),
        ('{"path": "C:\\\\Users\\\\Utente-Finto\\\\x"}', '{"path": "~\\\\x"}'),
        ("c:\\users\\utente-finto, e poi", "~, e poi"),
    ],
)
def test_the_home_of_the_pc_is_written_as_a_tilde_in_every_spelling(line: str, shown: str) -> None:
    found = script().Filter(home="C:\\Users\\Utente-Finto", users=(), machines=())
    assert found.shown(line) == shown
    assert found.found(found.shown(line)) == []


def test_the_home_of_this_machine_is_written_as_a_tilde_and_a_longer_name_is_not_cut() -> None:
    found = script().Filter(home="/case/tom", users=(), machines=())
    assert found.shown("/case/tom/ELA") == "~/ELA"
    assert found.shown("/case/tomaso/ELA") == "/case/tomaso/ELA"


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        ("la chiave: chiave-di-prova-abcdef", "un valore che la misura tiene per sé"),
        ("scrivi a finto@example.invalid", "un indirizzo"),
        ("scrivi a finto%40example.invalid", "un indirizzo"),
        ("ciao Utente-Finto", "un nome utente"),
        ("ciao utente-finto, come va", "un nome utente"),
        (f"la macchina {MACHINE}", "il nome della macchina"),
        (f"D:(A;;FA;;;{USER_SID})", "un SID"),
        ("node.exe: 1000 byte, firma Valid", None),
        ("Utente-Fintone non è il nome", None),
    ],
)
def test_the_filter_withholds_a_key_an_address_a_user_the_machine_and_a_sid(
    line: str, reason: str | None
) -> None:
    found = a_filter()
    found.secret("chiave-di-prova-abcdef")
    assert found.withheld(found.shown(line)) == reason


def test_a_line_is_written_through_the_filter_and_the_reading_back_finds_nothing(
    tmp_path: Path,
) -> None:
    report = script().Report(tmp_path / "f.txt", lambda line: None, a_filter())
    report.secret("chiave-di-prova-abcdef")
    report.fact(f"il registro: {Path.home() / 'AppData'}")
    report.fact(f"una chiave: chiave-di-prova-abcdef, di {USER} su {MACHINE}")
    report.close()
    text = (tmp_path / "f.txt").read_text(encoding="utf-8")

    assert "~" in text and "[una riga trattenuta: portava" in text
    assert report.withheld_lines == 1
    assert report.filter.found(text) == []


@pytest.mark.parametrize(
    ("raw", "found"),
    [
        (f"proprietario {USER_SID}", "un SID"),
        (f"la macchina {MACHINE}", "il nome della macchina"),
        (f"la casa {THE_HOME}", "la casa del PC"),
        ("C:\\Users\\Qualcuno\\x", "la casa del PC"),
        ("chiave-di-prova-abcdef", "un valore che la misura tiene per sé"),
        (f"{USER}", "un nome utente"),
        (f"{ADDRESS}", "un indirizzo"),
    ],
)
def test_what_reached_the_file_by_another_door_is_found_and_the_file_does_not_leave_the_pc(
    tmp_path: Path, raw: str, found: str
) -> None:
    report = script().Report(tmp_path / "f.txt", lambda line: None, a_filter())
    report.secret("chiave-di-prova-abcdef")
    report._file.write(raw.replace(THE_HOME, str(Path.home())) + "\n")

    script().the_file(report)
    report.close()

    assert found in report.filter.found(report.path.read_text(encoding="utf-8"))
    assert report.counts["FALLITO"] == 1
    assert "non lascia il PC" in report.path.read_text(encoding="utf-8")


def test_a_clean_file_is_said_clean(tmp_path: Path) -> None:
    report = script().Report(tmp_path / "f.txt", lambda line: None, a_filter())
    report.fact("niente di suo")

    script().the_file(report)
    report.close()

    assert report.counts == {"PASSATO": 1, "RIAPRE": 0, "SALTATO": 0, "FALLITO": 0}
    assert "niente di ciò che non deve" in report.path.read_text(encoding="utf-8")


def test_the_dacl_is_written_only_from_d_and_without_a_user_s_sid() -> None:
    shown = script().dacl_shown(f"{PROTECTED_SDDL}(A;OICI;FA;;;{USER_SID})")
    assert shown.startswith("D:P(A;OICI;FA;;;SY)")
    assert USER_SID not in shown and "S-1-5-21-…" in shown and "O:" not in shown


# --- what the PC says, read ----------------------------------------------------------------------


def test_the_list_of_processes_leaves_out_the_powershell_that_listed_it() -> None:
    said = (
        "4100\n4 0 System 133790000000000000\n4100 4000 powershell.exe 133790000000100000\n"
        "4242 4241 python.exe 133790000000200000\n0 0 System%20Idle%20Process \nrotto\n"
    )
    table = script().processes_from(said)
    proc = script().Proc
    assert table == {
        4: proc(0, "System", 133790000000000000),
        4242: proc(4241, "python.exe", 133790000000200000),
        0: proc(0, "System Idle Process", None),
    }
    assert script().processes_from("") == {}


def test_the_facts_of_a_file_are_read_with_their_spaces_given_back() -> None:
    said = (
        "C%3A%5Cx%20y%5Cnode.exe Valid CN%3DOpenJS%20Foundation%2C%20O%3DOpenJS%20Foundation 22.1\n"
    )
    assert script().facts_from(said) == {
        "C:\\x y\\node.exe": ("Valid", "CN=OpenJS Foundation, O=OpenJS Foundation", "22.1")
    }


# What PowerShell prints, read field by field (answer 61 (a)): the fake was more regular than the
# world. On the runner of 2026-11-20 a file with no signer and no version was the last line printed,
# its last two fields empty — and two strips took them away, the line's and the whole output's.


def test_what_a_program_printed_loses_only_the_ends_of_its_lines() -> None:
    assert script().what_it_printed(b"\r\nC%3A%5Cx NotSigned  \r\n") == "C%3A%5Cx NotSigned  "
    assert script().what_it_printed(b"\xff\n") == "\ufffd"
    assert script().what_it_printed(None) == ""


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        (
            b"C%3A%5Cx%5Cpython.exe NotSigned  \r\n",
            {"C:\\x\\python.exe": ("NotSigned", "", "")},
        ),
        (
            b"C%3A%5Ca.dll Valid CN%3DX \r\nC%3A%5Cb.exe Valid CN%3DY 1.0\r\n",
            {"C:\\a.dll": ("Valid", "CN=X", ""), "C:\\b.exe": ("Valid", "CN=Y", "1.0")},
        ),
        (b"C%3A%5Cc.exe NotSigned  2.0\r\n", {"C:\\c.exe": ("NotSigned", "", "2.0")}),
        (b" Valid CN%3DZ 3.0\r\n", {}),
    ],
    ids=["at-the-end-the-runner-s", "at-the-end-not-last", "in-the-middle", "at-the-head"],
)
def test_the_facts_of_a_file_keep_an_empty_field_wherever_it_is(
    printed: bytes, expected: dict[str, tuple[str, str, str]]
) -> None:
    """At the head, the path: a line that names no file is no file's."""
    assert script().facts_from(script().what_it_printed(printed)) == expected


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        (b"4100\r\n77 4  \r\n", {77: (4, "", None)}),
        (b"4100\r\n77 4  5\r\n78 77 a.exe 6\r\n", {77: (4, "", 5), 78: (77, "a.exe", 6)}),
        (b"4100\r\n77  a.exe 5\r\n78 77 b.exe 6\r\n", {78: (77, "b.exe", 6)}),
        (b"4100\r\n 4 a.exe 5\r\n78 77 b.exe 6\r\n", {78: (77, "b.exe", 6)}),
        (b"4100\r\n78 77 b.exe nonunnumero\r\n", {78: (77, "b.exe", None)}),
        (b"\r\n77 4 a.exe 5\r\n", {}),
    ],
    ids=[
        "at-the-end-last",
        "at-the-end-not-last",
        "in-the-middle",
        "at-the-head",
        "a-birth-that-is-no-number",
        "no-own-number",
    ],
)
def test_the_list_of_processes_keeps_an_empty_name_and_no_row_without_its_numbers(
    printed: bytes, expected: dict[int, tuple[int, str, int | None]]
) -> None:
    """A process with no name is still a process of the tree, and one whose birth is not said
    keeps its row with ``None``; a row without its own number or its parent's has no place in it;
    and without PowerShell's own number there is no table."""
    proc = script().Proc
    want = {pid: proc(*row) for pid, row in expected.items()}
    assert script().processes_from(script().what_it_printed(printed)) == want


@pytest.mark.parametrize(
    ("printed", "expected", "on"),
    [(b"On\r\n", "On", True), (b"\r\n", "", None), (b"", "", None)],
)
def test_an_empty_state_of_defender_is_read_as_not_said(
    printed: bytes, expected: str, on: bool | None
) -> None:
    read = script().defender_from(script().what_it_printed(printed))
    assert read == expected
    assert script().sac_on(read) is on


def test_an_empty_descriptor_is_not_read_as_a_descriptor() -> None:
    """Read as one, an empty answer is a DACL that is not protected, and A4 (iv) reopens on nothing:
    not read, it is SALTATO with its reason."""
    assert (
        script().sddl_from(script().what_it_printed(PROTECTED_SDDL.encode() + b"\r\n"))
        == PROTECTED_SDDL
    )
    empty = script().sddl_from(script().what_it_printed(b"\r\n"))
    assert isinstance(empty, script().Failure)
    assert "vuot" in empty.said


@pytest.mark.parametrize(
    ("subject", "organization"),
    [
        (BITWARDEN, "Bitwarden Inc."),
        ('CN=Bitwarden, O="Bitwarden, Inc.", C=US', "Bitwarden, Inc."),
        ("CN=Solo un nome", None),
        ("", None),
    ],
)
def test_the_organization_of_a_signer_is_read_from_o(
    subject: str, organization: str | None
) -> None:
    assert script().organization(subject) == organization


def a_table(*rows: tuple[int, int, str, int | None]) -> dict[int, Any]:
    return {pid: script().Proc(parent, name, birth) for pid, parent, name, birth in rows}


def test_the_descendants_of_a_process_are_found_by_parentage_and_birth_and_only_they() -> None:
    member = script().Member
    table = a_table(
        (10, 1, "node.exe", 100),
        (11, 10, "chrome.exe", 110),
        (12, 11, "chrome.exe", 120),
        (13, 1, "altro", 50),
    )
    assert script().descendants(10, table) == [
        member(11, "chrome.exe", 110),
        member(12, "chrome.exe", 120),
    ]
    assert script().still([member(11, "chrome.exe", 110), member(12, "altro.exe", 120)], table) == (
        member(11, "chrome.exe", 110),
    )
    assert script().counted([member(11, "chrome.exe", 110), (12, "chrome.exe")]) == "chrome.exe ×2"


def test_a_stranger_whose_parent_number_is_the_root_s_and_born_before_it_is_not_in_the_tree() -> (
    None
):
    """Decision 230 (a): 20 took the number of a dead parent of its own, the number the driver
    has today; it was born before the driver, and is no child of it."""
    table = a_table(
        (10, 1, "node.exe", 100),
        (11, 10, "chrome.exe", 110),
        (20, 10, "explorer.exe", 90),
        (21, 11, "chrome.exe", 105),
        (22, 20, "notepad.exe", 130),
    )
    members, left_out = script().tree(10, table)
    assert [one.pid for one in members] == [10, 11]
    assert left_out == []


def test_a_process_whose_birth_is_not_said_is_left_out_by_name() -> None:
    table = a_table((10, 1, "node.exe", 100), (11, 10, "chrome.exe", None), (12, 11, "x.exe", 130))
    members, left_out = script().tree(10, table)
    assert [one.pid for one in members] == [10]
    assert left_out == ["chrome.exe"]
    assert script().tree(10, a_table((10, 1, "node.exe", None))) == ([], ["node.exe"])
    assert script().tree(10, {}) == ([], [])


def test_a_member_is_still_there_only_with_its_name_and_its_birth() -> None:
    member = script().Member
    taken = a_table((11, 10, "chrome.exe", 999))
    assert script().still([member(11, "chrome.exe", 110)], taken) == ()


@pytest.mark.parametrize(
    ("name", "birth", "same"),
    [
        ("chrome.exe", 1100, True),
        ("CHROME.EXE", 1109, True),
        ("chrome.exe", 1095, True),
        ("chrome.exe", 1094, False),
        ("chrome.exe", 1110, False),
        ("explorer.exe", 1100, False),
    ],
)
def test_the_handle_says_the_member_only_with_its_name_and_its_microsecond(
    name: str, birth: int, same: bool
) -> None:
    """The birth of ``Win32_Process`` is at the microsecond (1100 here, in hundreds of
    nanoseconds): the kernel's is the same if it falls in that microsecond, cut or rounded."""
    member = script().Member(11, "chrome.exe", 1100)
    assert script().same_process(member, name, birth) is same


class Handles:
    """An actor for a test: it reads the process through «its handle» — the table of now — and acts
    only if the handle says the member (as :meth:`Windows.act` does on the PC)."""

    def __init__(self, now: dict[int, Any]) -> None:
        self.now = now
        self.done: list[tuple[str, int]] = []

    def act(self, member: Any, how: str) -> str | None:
        row = self.now.get(member.pid)
        if row is None or not script().same_process(member, row.name, row.birth):
            return "non è più lui: un altro nome o un'altra nascita"
        self.done.append((how, member.pid))
        if how == "terminate":
            del self.now[member.pid]
        return None

    def titles(self, pids: Sequence[int]) -> tuple[str, ...]:
        """E1: the title of the window, for every root it is asked of."""
        self.done.append(("titles", min(pids)))
        return (f"{script().TITLE} - Google Chrome",)

    def holders(self, path: Path) -> tuple[tuple[int, str], ...]:
        self.done.append(("holders", 0))
        return ((7, "Google Chrome"),)


def test_c4_suspends_and_ends_only_the_members_the_handle_says(tmp_path: Path) -> None:
    """Decision 230 (b) and (e): the stranger born before the driver is not in the tree, so it is
    neither suspended nor ended; and a member whose number another process took between the
    photograph and the act, with another birth, is left alone, and the row says so."""
    measure = script()
    before = a_table(
        (10, 1, "node.exe", 100),
        (11, 10, "chrome.exe", 110),
        (12, 11, "chrome.exe", 120),
        (20, 10, "explorer.exe", 90),
    )
    members, _ = measure.tree(10, before)
    now = dict(before)
    now[12] = measure.Proc(11, "chrome.exe", 500)
    actor = Handles(now)
    killed = measure.hang_and_end(
        members, lambda: None, actor=actor, read=lambda: now, wait=lambda seconds: None
    )

    assert ("suspend", 20) not in actor.done and ("terminate", 20) not in actor.done
    assert actor.done == [("suspend", 11), ("terminate", 10), ("terminate", 11)]
    assert killed.suspended == 1
    assert killed.alone == ("chrome.exe: non è più lui: un altro nome o un'altra nascita",)
    assert killed.remaining == ()


def test_the_end_of_the_measure_ends_only_its_own_verified_children(tmp_path: Path) -> None:
    """The closing (decision 230 (c)): a stranger whose parent's number is the script's, born before
    the script, is left alone; a child whose birth is not said is left out, by name; a child of the
    script is ended by itself."""
    fake = FakePc(
        alive_at_the_end=[
            (5000, 4242, "estraneo.exe", 10),
            (5001, 4242, "chrome.exe", 2_000_001),
            (5002, 4242, "senza-nascita.exe", None),
        ]
    )
    report = measured(tmp_path, fake, "A", "a-secco")

    assert fake.killed == [5001]
    assert "processi dello script vivi alla fine: chrome.exe ×1" in report.text
    assert "la nascita non si legge: senza-nascita.exe ×1" in report.text
    assert report.code == 1
    assert "dei processi sotto lo script non si verificano: la nascita non si legge" in report.text


def test_the_end_without_the_script_s_birth_verifies_nothing_and_says_so(tmp_path: Path) -> None:
    """Decision 230 (a): the root without a birth has no tree — the closing does not say «nessuno»
    of processes it could not verify."""
    fake = FakePc(script_birth=None, alive_at_the_end=[(5001, 4242, "chrome.exe", 2_000_001)])
    report = measured(tmp_path, fake, "A", "a-secco")

    assert fake.killed == []
    assert "lo script non è nella tabella dei processi con la sua nascita" in report.text
    assert "processi dello script vivi alla fine" not in report.text
    assert report.code == 1


def test_an_end_that_was_not_done_is_said_and_measures_nothing() -> None:
    """The re-read of decision 230: the act that ends the hung browser — the driver terminated, the
    job closed, the node terminated — may be refused; then what is alive after it says nothing of
    the browser."""
    measure = script()
    table = a_table((10, 1, "node.exe", 100), (11, 10, "chrome.exe", 110))
    members, _ = measure.tree(10, table)
    actor = Handles(dict(table))
    killed = measure.hang_and_end(
        members,
        lambda: "OpenProcess: errore 5",
        actor=actor,
        read=lambda: dict(actor.now),
        wait=lambda seconds: None,
    )

    assert killed.refused == "OpenProcess: errore 5"
    assert killed.remaining == ()
    assert measure.a_job_left(killed) == (
        "SALTATO",
        False,
        "non misurato: l'atto che chiude non è avvenuto — OpenProcess: errore 5",
    )


def readings(*said: Any) -> Callable[[], Any]:
    """The processes as the fake reads them, one answer per reading; the last one stays."""
    answers = list(said)
    return lambda: answers.pop(0) if len(answers) > 1 else answers[0]


@pytest.mark.parametrize(
    ("after", "final", "word", "text"),
    [
        (
            "rotta",
            "vuota",
            "SALTATO",
            "i processi non si leggono dopo l'atto che chiude (rotta)",
        ),
        (
            "il figlio",
            "rotta",
            "FALLITO",
            "la pulizia dello script non si verifica: i processi non si leggono (rotta)",
        ),
        ("il figlio", "vuota", "RIAPRE", "restano dei vivi almeno 2.0 s dopo"),
        ("vuota", "vuota", "PASSATO", "non resta niente, almeno 2.0 s dopo"),
        ("vuota", "rotta", "PASSATO", "non resta niente, almeno 2.0 s dopo"),
    ],
)
def test_c4_takes_nothing_for_alive_or_gone_without_a_reading(
    after: str, final: str, word: str, text: str
) -> None:
    measure = script()
    table = a_table((10, 1, "node.exe", 100), (11, 10, "chrome.exe", 110))
    members, _ = measure.tree(10, table)
    said = {
        "rotta": measure.Failure("rotta"),
        "vuota": {},
        "il figlio": a_table((11, 10, "chrome.exe", 110)),
    }
    actor = Handles(dict(table))
    killed = measure.hang_and_end(
        members,
        lambda: None,
        actor=actor,
        read=readings(said[after], said[final]),
        wait=lambda seconds: None,
    )

    assert measure.a_job_left(killed) == (word, False, text)
    if after == "rotta":
        assert killed.left == () and killed.unread_after == "rotta"
        assert ("terminate", 11) in actor.done
    if final == "rotta" and after != "vuota":
        assert killed.remaining == () and killed.unread_final == "rotta"
    if after == "vuota":
        assert killed.unread_final == "", "nothing left: no reading after the cleanup"


def test_the_cleanup_of_c4_is_judged_before_the_end_that_was_refused() -> None:
    """The second re-read: what the script's own cleanup leaves alive is FALLITO even when the act
    that ends was refused or nothing was suspended — the members whose parent was terminated are out
    of the script's tree, and the closing does not see them."""
    measure = script()
    one = measure.Member(11, "chrome.exe", 110)
    for killed in (
        measure.Killed((one,), 1, (one,), (one,), refused="TerminateJobObject: errore 5"),
        measure.Killed((one,), 0, (one,), (one,)),
        measure.Killed((one,), 1, (), (), unread_after="rotta", unread_final="rotta"),
    ):
        assert measure.a_job_left(killed)[0] == "FALLITO", killed


def test_the_fake_node_is_ended_only_if_it_and_its_driver_are_in_the_script_s_tree() -> None:
    """Decision 230 (b): the numbers the fake node says of itself and of its driver are not trusted
    by themselves — the script's tree by parentage and birth must hold both."""
    measure = script()
    table = a_table(
        (4242, 1, "python.exe", 1000),
        (5000, 4242, "python.exe", 1100),
        (5001, 5000, "python.exe", 1200),
        (5002, 5001, "node.exe", 1300),
        (5003, 5002, "chrome.exe", 1400),
        (5004, 5002, "chrome.exe", None),
        (6000, 1, "estraneo.exe", 50),
        (6001, 4242, "nato-prima.exe", 900),
    )
    found = measure.the_holder({"pid": 5001, "driver": 5002}, table, 4242)
    assert not isinstance(found, str)
    members, left_out, node = found
    assert [one.pid for one in members] == [5002, 5003]
    assert left_out == ["chrome.exe"]
    assert node == measure.Member(5001, "python.exe", 1200)
    refused = "il nodo finto o il suo driver non sono nell'albero dello script: lasciati stare"
    for said in (
        {"pid": 6000, "driver": 5002},
        {"pid": 5001, "driver": 6000},
        {"pid": 6001, "driver": 5002},
    ):
        assert measure.the_holder(said, table, 4242) == refused


FAKE_NODE: Final = (
    "the fake node of «C4 chi tiene il job muore» and of D2, launched for real as the script "
    "launches it, up to «dice chi è»: no job, no driver, no browser"
)


def the_fake_node_says_who_it_is(tmp_path: Path, named: Any) -> None:
    """Decision 245 (d): on the PC the fake node never started — «AttributeError: 'NoneType' object
    has no attribute '__dict__'» (C:258) —, and no test had launched it. Here it is launched for
    real, through the script's own launch, **on every system and without a browser**: it says its
    number before anything of Windows, and the end of its stdin, in place of «vai», ends it."""
    measure = script()
    named.launch(sys.executable, "-c", measure.HOLDER, str(SCRIPT), why=FAKE_NODE)
    asked = {"folder": str(tmp_path / "profilo"), "options": {}, "url": "http://127.0.0.1:9/"}
    child, said = measure.holder_started(asked, tmp_path / "nodo-stderr.txt")
    try:
        assert isinstance(said, dict), said
        assert isinstance(said["pid"], int) and said["pid"] > 0, said
    finally:
        assert child.stdin is not None
        child.stdin.close()
        child.wait(60)
    assert child.returncode == 0


def test_the_fake_node_starts_and_says_who_it_is(tmp_path: Path, script_may: Any) -> None:
    the_fake_node_says_who_it_is(tmp_path, script_may)


QUESTION_MARKS = "arriva diversa — i suoi byte: 3f 3f 3f 3f 3f 20 3f 3f 3f"
"""The line that is not ASCII as Windows PowerShell 5.1 of the runner gave it on 2026-11-20."""
IN_UTF_8 = "arriva in UTF-8, intatta"


@pytest.mark.parametrize(
    ("received", "shape", "before", "ending", "other"),
    [
        (b"\xef\xbb\xbfKEY\nNONASCII\n", "WITH_BOM", "ef bb bf (un BOM)", "LF", IN_UTF_8),
        (b"KEY\r\nNONASCII\r\n", "CLEAN", "nessuno", "CRLF", IN_UTF_8),
        (b"KEY\n????? ???\n", "CLEAN", "nessuno", "LF", QUESTION_MARKS),
        (
            b"\xef\xbb\xbfKEY\r\n????? ???\r\n",
            "WITH_BOM",
            "ef bb bf (un BOM)",
            "CRLF",
            QUESTION_MARKS,
        ),
        (b"KEY\nNONASCII\n", "CLEAN", "nessuno", "LF", IN_UTF_8),
        (b"KEY", "BROKEN", "nessuno", "nessuna", "arriva diversa — i suoi byte: nessuno"),
        (
            b"\xef\xbb\xbfKEY \n",
            "BROKEN",
            "ef bb bf (un BOM)",
            "LF",
            "arriva diversa — i suoi byte: nessuno",
        ),
        (
            b"\xef\xbb\xbf\xef\xbb\xbfKEY\n",
            "BROKEN",
            "ef bb bf ef bb bf",
            "LF",
            "arriva diversa — i suoi byte: nessuno",
        ),
        (b" KEY\n", "BROKEN", "20", "LF", "arriva diversa — i suoi byte: nessuno"),
        (b"KE\n", "BROKEN", "la riga non c'è", "LF", "arriva diversa — i suoi byte: nessuno"),
        (None, "BROKEN", "niente", "nessuna", "niente è arrivato"),
    ],
    ids=[
        "a-bom-in-front",
        "the-end-crlf",
        "not-ascii-as-question-marks",
        "the-runner-s-windows-powershell-5-1",
        "clean",
        "no-end-of-line",
        "a-bom-and-something-after",
        "two-boms",
        "a-space-in-front",
        "the-line-cut",
        "nothing",
    ],
)
def test_what_arrives_through_the_pipe_is_judged_by_its_bytes(
    received: bytes | None, shape: str, before: str, ending: str, other: str
) -> None:
    """The three of the runner (answer 61 (b)), on every system: a BOM in front, the end CRLF,
    the line that is not ASCII as question marks; and the three outcomes of answer 62 — the line
    alone and whole, whole with a BOM in front and nothing else, neither."""
    key = script().KEY_LINE.encode("ascii")
    other_line = script().NON_ASCII.encode("utf-8")
    given = (
        None if received is None else received.replace(b"KEY", key).replace(b"NONASCII", other_line)
    )
    piped = script().read_pipe(given)
    assert piped == script().Piped(
        len(given or b""), getattr(script(), shape), before, ending, other
    )


def test_the_line_of_the_shape_of_a_key_is_the_shape_of_k1() -> None:
    assert len(script().KEY_LINE) == 88 and script().KEY_LINE.isascii()


# --- the rule: part A ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("registry", "defender", "version", "expected"),
    [
        (1, "On", (3, 12, 4), ("PASSATO", False)),
        (0, "On", (3, 12, 13), ("RIAPRE", True)),
        (2, "Eval", (3, 12, 13), ("RIAPRE", True)),
        (1, "Off", (3, 12, 13), ("RIAPRE", True)),
        ("niente", "On", (3, 12, 13), ("PASSATO", False)),
        ("niente", "niente", (3, 12, 13), ("SALTATO", False)),
        (1, "On", (3, 12, 3), ("RIAPRE", True)),
    ],
)
def test_a1_is_on_only_if_every_source_read_says_on_and_python_is_new_enough(
    tmp_path: Path, registry: Any, defender: Any, version: tuple[int, int, int], expected: Any
) -> None:
    unread = script().Failure("FileNotFoundError: non trovato")
    fake = FakePc(
        registry_value=unread if registry == "niente" else registry,
        defender_value=unread if defender == "niente" else defender,
        version=version,
    )
    report = measured(tmp_path, fake, "A", "a-secco")
    assert report.rows["A1"] == verdict(*expected)
    assert "la shell che ha lanciato lo script: powershell.exe" in report.text


@pytest.mark.parametrize(
    ("change", "row", "expected"),
    [
        ({}, "A2 node.exe", ("PASSATO", False)),
        ({}, "A2 lo shell", ("PASSATO", False)),
        ({}, "A2 Chrome for Testing", ("PASSATO", False)),
        ({}, "A2 ffmpeg", ("PASSATO", False)),
        ({"signatures": {"node.exe": ("NotSigned", "")}}, "A2 node.exe", ("RIAPRE", False)),
        (
            {"signatures": {"node.exe": ("Valid", "CN=Altri, O=Altri Srl")}},
            "A2 node.exe",
            ("RIAPRE", False),
        ),
        ({"signatures": {"libEGL.dll": ("Valid", GOOGLE)}}, "A2 lo shell", ("RIAPRE", False)),
        ({"missing": {"chromium_headless_shell-1243"}}, "A2 lo shell", ("SALTATO", False)),
        ({"missing": {"chromium-1243"}}, "A2 Chrome for Testing", ("SALTATO", False)),
    ],
)
def test_a2_compares_the_files_of_m8_and_says_a_browser_that_is_not_there(
    tmp_path: Path, change: dict[str, Any], row: str, expected: Any
) -> None:
    report = measured(tmp_path, FakePc(**change), "A", "a-secco")
    assert report.rows[row] == verdict(*expected)


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        # Rewritten on 2026-12-10 (M13.11, S2, 1; ADR 0079 §1): the adapter of the profile knows
        # Windows, and answers ``False`` with no installed Chrome given; what it answered when part
        # A was measured, ``BrowserUnsupported``, reopens the row now.
        (("False", "BrowserUnsupported", "False"), ("PASSATO", False)),
        (("False", "BrowserUnsupported", "True"), ("RIAPRE", False)),
        (("BrowserUnsupported", "BrowserUnsupported", "False"), ("RIAPRE", False)),
    ],
)
def test_a3_0_reads_the_adapters_of_today_against_difference_7(
    tmp_path: Path, answers: tuple[str, str, str], expected: Any
) -> None:
    report = measured(tmp_path, FakePc(adapters=answers), "A", "a-secco")
    assert report.rows["A3.0"] == verdict(*expected)


def test_a_pc_where_everything_starts_lets_s1_and_s2_start(tmp_path: Path) -> None:
    fake = FakePc()
    report = measured(tmp_path, fake, "A")

    assert report.code == 0, report.text
    for row in ("A3.1 node.exe", "A3.1 lo shell", "A3.1 Chrome for Testing", "A3.2 lo shell"):
        assert report.rows[row] == verdict("PASSATO"), row
    assert report.rows["A3.2 (c) con la finestra"] == verdict("PASSATO")
    assert "- S1: comincia" in report.text and "- S2: comincia" in report.text
    assert "- S3: si legge con il file dell'altra parte — B1; B2; B3" in report.text
    assert "- S4: comincia" in report.text
    never_in(report.text, fake)


def test_a_program_blocked_with_4551_stops_its_stratum_and_says_the_error_as_it_is(
    tmp_path: Path,
) -> None:
    fake = FakePc(launches={"chrome-headless-shell.exe": "blocked"}, reads={"adapter": "blocked"})
    fake.reads.update({"chiuso": "blocked", "intero": "blocked"})
    report = measured(tmp_path, fake, "A")

    assert report.rows["A3.1 lo shell"] == verdict("RIAPRE", True)
    assert report.rows["A3.2 lo shell"] == verdict("RIAPRE", True)
    assert "errore 4551: Un criterio di controllo dell'applicazione ha bloccato il file" in (
        report.text
    )
    assert "- S1: non comincia — A3.1 lo shell (RIAPRE, ferma)" in report.text
    assert "Nessuno strato comincia: la milestone non comincia (decisione 14)." in report.text


@pytest.mark.parametrize(
    ("reads", "expected", "how"),
    [
        ({}, ("PASSATO", False), "adapter"),
        ({"adapter": "fails"}, ("RIAPRE", False), "chiuso"),
        ({"adapter": "fails", "chiuso": "fails"}, ("RIAPRE", False), "intero"),
        ({"adapter": "fails", "chiuso": "blocked", "intero": "blocked"}, ("RIAPRE", True), None),
        ({"adapter": "fails", "chiuso": "fails", "intero": "fails"}, ("SALTATO", False), None),
    ],
)
def test_a3_2_separates_the_adapter_the_environment_and_the_smart_app_control(
    tmp_path: Path, reads: dict[str, str], expected: Any, how: str | None
) -> None:
    fake = FakePc(reads=reads)
    report = measured(tmp_path, fake, "A")

    assert report.rows["A3.2 lo shell"] == verdict(*expected)
    closings = [one for one in fake.browsers if one[:2] == ("closings", "shell")]
    if how is None:
        assert closings == []
        assert report.rows["A5 (i) lo shell"] == verdict("SALTATO")
    else:
        assert [one[3] for one in closings] == [how]


@pytest.mark.parametrize(
    ("reads", "expected"),
    [
        ({}, ("PASSATO", False)),
        ({"cft-finestra-chiuso": "fails"}, ("RIAPRE", False)),
        ({"cft-finestra-chiuso": "blocked", "cft-finestra-intero": "blocked"}, ("RIAPRE", True)),
        ({"cft-finestra-chiuso": "fails", "cft-finestra-intero": "fails"}, ("SALTATO", False)),
    ],
)
def test_a3_2_c_reads_chrome_for_testing_with_the_window_too(
    tmp_path: Path, reads: dict[str, str], expected: Any
) -> None:
    report = measured(tmp_path, FakePc(reads=reads), "A")
    assert report.rows["A3.2 (c) con la finestra"] == verdict(*expected)
    assert report.rows["A3.2 (c) senza finestra"] == verdict("PASSATO")


def test_the_installed_chrome_is_not_launched_when_chrome_for_testing_starts(
    tmp_path: Path,
) -> None:
    fake = FakePc(installed_chrome=True)
    report = measured(tmp_path, fake, "A")

    assert all(Path(call.argv[0]) != fake.chrome() for call in fake.ran)
    assert "A3.3" not in report.rows
    assert "131.0.0.0" in report.text


@pytest.mark.parametrize(("installed", "expected"), [("started", "RIAPRE"), ("blocked", "PASSATO")])
def test_the_installed_chrome_is_launched_on_a_folder_of_the_script_only_when_cft_does_not_start(
    tmp_path: Path, installed: str, expected: str
) -> None:
    fake = FakePc(installed_chrome=True, launches={"cft": "blocked", "installed": installed})
    fake.reads.update({f"cft-{mode}-{how}": "blocked" for mode in MODES for how in HOWS})
    report = measured(tmp_path, fake, "A")

    launched = [call for call in fake.ran if Path(call.argv[0]) == fake.chrome()]
    assert len(launched) == 1
    folders = [one for one in launched[0].argv if one.startswith("--user-data-dir=")]
    (folder,) = folders
    assert Path(folder.partition("=")[2]).is_relative_to(tmp_path / "temporanea")
    assert report.rows["A3.3"] == verdict(expected, expected == "RIAPRE")
    assert "- S2: non comincia" in report.text


@pytest.mark.parametrize(
    ("launches", "reads"),
    [
        ({"cft": "started"}, {f"cft-{mode}-{how}": "fails" for mode in MODES for how in HOWS}),
        ({"cft": "blocked"}, {"cft-senza-chiuso": "blocked", "cft-senza-intero": "blocked"}),
    ],
    ids=["partito in A3.1, non legge in (c)", "bloccato in A3.1, legge in (c) con la finestra"],
)
def test_the_installed_chrome_is_not_launched_when_chrome_for_testing_started_anywhere(
    tmp_path: Path, launches: dict[str, str], reads: dict[str, str]
) -> None:
    """Decision 45: the installed Chrome is launched only if Chrome for Testing started neither in
    A3.1 nor in A3.2 (c) — a page it did not read is not a launch that did not happen."""
    fake = FakePc(installed_chrome=True, launches={**launches, "installed": "started"})
    fake.reads.update(reads)
    report = measured(tmp_path, fake, "A")

    assert all(Path(call.argv[0]) != fake.chrome() for call in fake.ran)
    assert "A3.3" not in report.rows


def test_the_installed_chrome_is_not_launched_when_chrome_for_testing_is_not_there(
    tmp_path: Path,
) -> None:
    fake = FakePc(installed_chrome=True, missing={"chromium-1243"})
    report = measured(tmp_path, fake, "A")

    assert all(Path(call.argv[0]) != fake.chrome() for call in fake.ran)
    assert report.rows["A3.3"] == verdict("SALTATO", False)


def test_the_installed_chrome_is_looked_for_at_its_exact_paths_and_nothing_under_it(
    tmp_path: Path,
) -> None:
    """Three questions «is it a file?», and of its own folder only the program at its path."""
    fake = FakePc(installed_chrome=True, launches={"cft": "blocked"})
    measured(tmp_path, fake, "A")
    places = [place for _, place in script().chrome_places(fake.environ)]
    forbidden = Path(fake.environ["LOCALAPPDATA"], "Google", "Chrome")

    assert [path for path in fake.asked if path.name == "chrome.exe"] == places
    touched = [
        *fake.asked,
        *fake.listed,
        *fake.read,
        *(Path(word.partition("=")[2] or word) for call in fake.ran for word in call.argv),
        *(one for entry in fake.browsers for one in entry if isinstance(one, Path)),
    ]
    under = {path for path in touched if path.is_relative_to(forbidden)}
    assert under == {fake.chrome()}


def test_a_folder_of_a_profile_under_the_installed_chrome_s_folder_is_a_broken_fence(
    tmp_path: Path,
) -> None:
    local = tmp_path / "local"
    root = local / "Google" / "Chrome" / "User Data"
    root.mkdir(parents=True)
    work = script().Work(root, {"LOCALAPPDATA": str(local)})
    with pytest.raises(script().FenceBroken):
        work.profile("cft")
    (tmp_path / "altrove").mkdir()
    elsewhere = script().Work(tmp_path / "altrove", {"LOCALAPPDATA": str(local)})
    assert elsewhere.profile("cft").is_dir()
    exact = local / "Google" / "Chrome" / "Application" / "chrome.exe"
    assert not script().fenced(exact, {"LOCALAPPDATA": str(local)})
    assert script().fenced(root / "Default", {"LOCALAPPDATA": str(local)})


@pytest.mark.parametrize(
    ("change", "row", "expected"),
    [
        ({}, "A4 (i)", ("PASSATO", False)),
        ({"cookie_found": False}, "A4 (i)", ("RIAPRE", True)),
        ({}, "A4 (ii)", ("PASSATO", False)),
        ({"running": ("Default", "lockfile")}, "A4 (ii)", ("RIAPRE", False)),
        ({}, "A4 (iii)", ("RIAPRE", False)),
        ({"folder_said": ("0700", "accetta")}, "A4 (iii)", ("PASSATO", False)),
        ({}, "A4 (iv)", ("PASSATO", False)),
        ({"descriptor": f"{PROTECTED_SDDL}(A;OICI;FA;;;{USER_SID})"}, "A4 (iv)", ("RIAPRE", False)),
        ({"descriptor": PROTECTED_SDDL.replace("D:P", "D:")}, "A4 (iv)", ("RIAPRE", False)),
    ],
)
def test_a4_reads_the_cookie_the_names_the_mode_and_the_dacl(
    tmp_path: Path, change: dict[str, Any], row: str, expected: Any
) -> None:
    fake = FakePc(**change)
    report = measured(tmp_path, fake, "A")
    assert report.rows[row] == verdict(*expected)
    never_in(report.text, fake)


@pytest.mark.parametrize(
    ("change", "row", "expected"),
    [
        ({}, "A5 (i) lo shell", ("PASSATO", False)),
        ({"seconds": (0.3,) * 9 + (2.6,)}, "A5 (i) lo shell", ("RIAPRE", False)),
        ({"seconds": (2.5,) * 10}, "A5 (i) Chrome for Testing", ("PASSATO", False)),
        ({}, "A5 (ii)", ("PASSATO", False)),
        ({"left": ((11, "chrome-headless-shell.exe"),)}, "A5 (ii)", ("RIAPRE", False)),
        (
            {
                "left": ((11, "chrome-headless-shell.exe"),),
                "remaining": ((11, "chrome-headless-shell.exe"),),
            },
            "A5 (ii)",
            ("FALLITO", False),
        ),
    ],
)
def test_a5_reads_the_longest_closing_against_half_the_limit_and_what_is_left(
    tmp_path: Path, change: dict[str, Any], row: str, expected: Any
) -> None:
    report = measured(tmp_path, FakePc(**change), "A")
    assert report.rows[row] == verdict(*expected)


@pytest.mark.parametrize(
    ("orphaned", "remaining", "word", "text"),
    [
        (
            {"unread_final": "rotta"},
            (),
            "FALLITO",
            "la pulizia dello script non si verifica: i processi non si leggono (rotta)",
        ),
        (
            {"refused": "OpenProcess: errore 5"},
            ((11, "chrome-headless-shell.exe"),),
            "FALLITO",
            "la pulizia dello script lascia dei vivi",
        ),
        (
            {"refused": "OpenProcess: errore 5"},
            (),
            "SALTATO",
            "non misurato: il driver non è stato terminato — OpenProcess: errore 5",
        ),
        (
            {"unread_after": "rotta"},
            (),
            "SALTATO",
            "i processi non si leggono dopo il driver terminato (rotta)",
        ),
    ],
)
def test_a5_ii_judges_the_script_s_own_cleanup_first_as_c4_does(
    tmp_path: Path, orphaned: dict[str, Any], remaining: Any, word: str, text: str
) -> None:
    """Answer 233: A5 (ii) with the rule of C4 — the cleanup first, then the driver not terminated
    or the processes not read after it —, and the cleanup said as the script's own, never as a
    ``taskkill``."""
    report = measured(tmp_path, FakePc(orphaned=orphaned, remaining=remaining), "A")

    assert report.rows["A5 (ii)"].word == word
    assert f"A5 (ii) — {text}" in report.text
    assert "vivi dopo la pulizia dello script:" in report.text
    assert "taskkill" not in report.text


def test_a5_ii_never_hands_the_adapter_s_own_kill_and_takes_the_shell_with_its_options(
    tmp_path: Path,
) -> None:
    fake = FakePc()
    measured(tmp_path, fake, "A")
    orphans = [one for one in fake.browsers if one[0] == "orphans"]
    assert [(one[1], one[3]) for one in orphans] == [("shell", "chiuso")]


class AsyncDriver:
    """A driver as asyncio holds it in a test: its number, its wait, and the kill on its handle."""

    def __init__(self, pid: int) -> None:
        self.pid = pid
        self.returncode: int | None = None
        self.killed = 0

    def kill(self) -> None:
        self.killed += 1

    async def wait(self) -> int:
        return 0


A_TREE: Final = (
    (10, 1, "node.exe", 100),
    (11, 10, "chrome-headless-shell.exe", 110),
    (12, 11, "chrome-headless-shell.exe", 120),
    (20, 10, "explorer.exe", 90),
)
"""The driver, two processes of its browser, and a stranger whose parent's number is the driver's,
born before it (decision 230 (a))."""


def test_part_a_takes_a_driver_past_the_limit_away_member_by_member(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Answer 233: where the adapter's close passes its limit, part A took the driver's tree away
    with ``taskkill /T /F`` — by parentage. Now as in part C: the tree by parentage and birth, each
    verified member terminated by itself, the last born first; the stranger is left alone."""
    measure = script()
    pc = measure.Pc()
    actor = Handles(a_table(*A_TREE))
    pc._win = actor
    monkeypatch.setattr(pc, "processes", lambda: a_table(*A_TREE))
    by_parentage: list[int] = []
    monkeypatch.setattr(pc, "kill_tree", by_parentage.append, raising=False)
    adapter = SimpleNamespace()
    passed = pc._without_ela_s_kill(adapter)

    asyncio.run(adapter._killing([AsyncDriver(10)]))

    assert by_parentage == []
    assert actor.done == [("terminate", 12), ("terminate", 11), ("terminate", 10)]
    assert passed == ["il limite di chiusura è passato"]


def test_a5_ii_ends_the_driver_and_cleans_up_member_by_member_never_by_parentage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answer 233: A5 (ii) terminated the driver alone and then ran ``taskkill /T /F`` on each
    process of its tree still alive — by parentage —, and on every number of the tree when the
    reading after failed. Now as «C4 appeso, il driver solo»: the driver terminated as a verified
    member, and the script's own cleanup member by member; the stranger is never touched. Built
    with Playwright, the browser and the processes read as fakes: no browser, no PowerShell."""
    measure = script()
    pc = measure.Pc()
    actor = Handles(a_table(*A_TREE))
    pc._win = actor
    after = a_table(*A_TREE[1:])
    monkeypatch.setattr(pc, "processes", readings(a_table(*A_TREE), after, a_table(A_TREE[3])))
    by_parentage: list[int] = []
    monkeypatch.setattr(pc, "kill_tree", by_parentage.append, raising=False)
    driver = AsyncDriver(10)
    monkeypatch.setattr(measure, "_process_of", lambda manager: driver)
    monkeypatch.setattr(measure, "GONE_SECONDS", 0.0)

    class Page:
        async def goto(self, url: str, timeout: float) -> None:
            return None

    class Manager:
        async def start(self) -> object:
            return object()

    async def launched(*_: object) -> tuple[None, Any]:
        return None, SimpleNamespace(pages=[Page()])

    async def down(*_: object) -> None:
        return None

    monkeypatch.setattr("playwright.async_api.async_playwright", Manager)
    monkeypatch.setattr(pc, "_launched", launched)
    monkeypatch.setattr(pc, "_down", down)

    orphans = pc.orphans("shell", "http://127.0.0.1:9/", tmp_path, how="chiuso")

    assert orphans.error == "", orphans.error
    assert by_parentage == []
    assert actor.done == [("terminate", 10), ("terminate", 11), ("terminate", 12)]
    assert [one.pid for one in orphans.left] == [11, 12]
    assert orphans.remaining == ()


def test_a_dry_run_of_part_a_launches_nothing_and_no_browser(tmp_path: Path) -> None:
    fake = FakePc()
    report = measured(tmp_path, fake, "A", "a-secco")

    assert report.code == 0, report.text
    assert fake.ran == []
    assert [one[0] for one in fake.browsers] == ["installed", "folder"]
    assert "- S1: non comincia" in report.text


# --- the strata ----------------------------------------------------------------------------------

A_ROWS = (
    "A1",
    "A2 node.exe",
    "A2 lo shell",
    "A3.1 node.exe",
    "A3.1 lo shell",
    "A3.2 lo shell",
    "A2 Chrome for Testing",
    "A3.1 Chrome for Testing",
    "A3.2 (c) senza finestra",
    "A3.2 (c) con la finestra",
    "A4 (i)",
)


def rows(**changed: Any) -> dict[str, Any]:
    made = {name: verdict("PASSATO") for name in A_ROWS}
    made.update({name.replace("_", " "): one for name, one in changed.items()})
    return made


def states(decided: Mapping[str, tuple[str, list[str]]]) -> dict[str, str]:
    return {name: state for name, (state, _) in decided.items()}


def test_every_row_passed_starts_s1_and_s2_and_leaves_s3_to_part_b() -> None:
    decided = script().strata(rows(), "A")
    assert states(decided) == {
        "S1": "comincia",
        "S2": "comincia",
        "S3": "si legge con il file dell'altra parte",
        "S4": "comincia",
    }
    assert decided["S3"][1] == ["B1", "B2", "B3"]


def test_a_row_that_reopens_without_stopping_lets_its_stratum_start() -> None:
    decided = script().strata({**rows(), "A3.2 lo shell": verdict("RIAPRE", False)}, "A")
    assert states(decided)["S1"] == "comincia"


@pytest.mark.parametrize(
    "row",
    ["A1", "A3.1 lo shell", "A2 node.exe"],
)
@pytest.mark.parametrize(
    "outcome", [verdict("RIAPRE", True), verdict("SALTATO"), verdict("FALLITO"), None]
)
def test_a_row_of_s1_that_stops_or_was_not_measured_stops_everything(
    row: str, outcome: Any
) -> None:
    given = rows()
    if outcome is None:
        del given[row]
    else:
        given[row] = outcome
    decided = script().strata(given, "A")
    assert states(decided) == dict.fromkeys(("S1", "S2", "S3", "S4"), "non comincia")


def test_chrome_for_testing_blocked_stops_s2_and_s3_and_lets_s1_and_s4_start() -> None:
    given = {**rows(), "A3.1 Chrome for Testing": verdict("RIAPRE", True)}
    decided = script().strata(given, "A")
    assert states(decided) == {
        "S1": "comincia",
        "S2": "non comincia",
        "S3": "non comincia",
        "S4": "comincia",
    }
    assert decided["S2"][1] == ["A3.1 Chrome for Testing (RIAPRE, ferma)"]


def test_part_b_reads_s3_with_its_own_rows_and_leaves_the_rest_to_part_a() -> None:
    passed = {name: verdict("PASSATO") for name in ("B1", "B2", "B3")}
    assert states(script().strata(passed, "B")) == dict.fromkeys(
        ("S1", "S2", "S3", "S4"), "si legge con il file dell'altra parte"
    )
    stopped = {**passed, "B3": verdict("RIAPRE", True)}
    assert states(script().strata(stopped, "B"))["S3"] == "non comincia"


# --- the launches of bw --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "arguments",
    [
        ["--version"],
        ["status"],
        ["config", "server"],
        ["config", "server", "https://vault.bitwarden.eu"],
        ["login", "--raw"],
        ["unlock", "--raw"],
        ["lock"],
        ["logout"],
        ["create", "item"],
        ["list", "items", "--url", "http://127.0.0.1:1/login"],
        ["list", "items", "--search", "nome"],
        ["get", "password", "id"],
        ["delete", "item", "id", "--permanent"],
    ],
)
def test_the_closed_list_lets_the_measure_s_own_commands_through(arguments: list[str]) -> None:
    assert script().refused(arguments) is None


@pytest.mark.parametrize(
    ("arguments", "session"),
    [
        (["login", "utente", "password"], None),
        (["login", "--passwordenv", "X"], None),
        (["unlock", "la-password"], None),
        (["unlock", "--passwordfile", "x"], None),
        (["status", "--session", "k"], None),
        (["get", "item", "CHIAVE-VIVA"], "CHIAVE-VIVA"),
        (["export"], None),
        (["config", "server", "a", "b"], None),
        (["list", "items", "--trash"], None),
        ([], None),
    ],
)
def test_the_closed_list_refuses_a_password_a_key_and_every_other_word(
    arguments: list[str], session: str | None
) -> None:
    assert script().refused(arguments, session) is not None


def test_a_refused_command_never_reaches_the_machine(tmp_path: Path) -> None:
    fake = FakePc()
    bw = script().Bw(fake, ("bw.exe",), tmp_path)
    with pytest.raises(ValueError, match="argv"):
        bw.run("status", "--session", "k")
    assert fake.ran == []


def test_part_b_hands_the_key_only_as_bw_session_and_never_in_argv(tmp_path: Path) -> None:
    fake = FakePc()
    tommaso = Tommaso("eu")
    report = measured(tmp_path, fake, "B", ask=tommaso)

    assert report.code == 0, report.text
    vault = [call for call in fake.ran if Path(call.argv[0]) == fake.bw()]
    allowed = script().WINDOWS_KEPT | {
        "PATH",
        "BITWARDENCLI_APPDATA_DIR",
        "BW_NOINTERACTION",
        "BW_SESSION",
    }
    assert len(fake.keys) == 2
    for call in vault:
        assert script().refused(call.argv[1:]) is None, call.argv
        assert not any(key in word for key in fake.keys for word in call.argv)
        assert call.env is not None, call.argv
        assert {name.upper() for name in call.env} <= allowed, sorted(call.env)
        assert SECRET_OF_THE_PC not in call.env.values()
        if call.argv[1:2] in (("login",), ("unlock",)):
            assert call.interactive and call.stdin is None and "BW_SESSION" not in call.env
    sessions = {call.env["BW_SESSION"] for call in vault if call.env and "BW_SESSION" in call.env}
    assert sessions == set(fake.keys)
    assert ("config", "server", "https://vault.bitwarden.eu") in [c.argv[1:] for c in vault]
    assert any("Invio" in question for question in tommaso.asked)
    for row in ("B1", "B2", "B2 voce", "B2 K2", "B2 K3", "B3"):
        assert report.rows[row] == verdict("PASSATO"), row
    assert "il vault è chiuso, l'account è lasciato" in report.text
    never_in(report.text, fake)


@pytest.mark.parametrize(
    ("there", "signature"),
    [
        (False, ("Valid", BITWARDEN)),
        (True, ("NotSigned", "")),
        (True, ("HashMismatch", BITWARDEN)),
        (True, ("Valid", "CN=Altri, O=Altri Srl, C=IT")),
        (True, ("Valid", 'CN=Bitwarden, O="Bitwarden, Inc.", C=US')),
    ],
)
def test_part_b_without_bitwarden_s_signature_launches_no_bw(
    tmp_path: Path, there: bool, signature: tuple[str, str]
) -> None:
    fake = FakePc(bw_there=there, bw_signature=signature)
    report = measured(tmp_path, fake, "B")

    assert all(Path(call.argv[0]) != fake.bw() for call in fake.ran)
    assert report.rows["B1"] == verdict("SALTATO")
    assert "bw non è lanciato" in report.text
    assert "- S3: non comincia" in report.text


def test_bw_is_looked_for_only_in_the_ela_folder_of_the_home(tmp_path: Path) -> None:
    fake = FakePc(bw_there=False)
    measured(tmp_path, fake, "B")
    assert [path for path in fake.asked if "bw" in path.name] == [fake.bw()]


def test_b3_says_a_shell_that_is_not_there_and_reopens_when_no_line_arrives_whole(
    tmp_path: Path,
) -> None:
    fake = FakePc(pwsh=False, pipe={"powershell.exe": b"AAAA\r\n"})
    report = measured(tmp_path, fake, "B", "a-secco")

    assert report.rows["B3 pwsh.exe"] == verdict("SALTATO")
    assert report.rows["B3 powershell.exe"] == verdict("RIAPRE")
    assert report.rows["B3"] == verdict("RIAPRE", True)


def with_a_bom() -> bytes:
    """What Windows PowerShell 5.1 of the runner gave on 2026-11-20: a BOM, the key, CRLF, and the
    line that is not ASCII as question marks."""
    return b"\xef\xbb\xbf" + script().KEY_LINE.encode("ascii") + b"\r\n????? ???\r\n"


def test_b3_passes_when_one_shell_gives_the_line_alone_and_whole(tmp_path: Path) -> None:
    key = script().KEY_LINE.encode("ascii")
    fake = FakePc(pipe={"powershell.exe": with_a_bom(), "pwsh.exe": key + b"\n"})
    report = measured(tmp_path, fake, "B", "a-secco")

    assert report.rows["B3 powershell.exe"] == verdict("RIAPRE")
    assert report.rows["B3 pwsh.exe"] == verdict("PASSATO")
    assert report.rows["B3"] == verdict("PASSATO")


def test_b3_reopens_without_stopping_when_the_line_is_whole_only_after_a_bom(
    tmp_path: Path,
) -> None:
    """Answer 62: the road is there if who receives takes the BOM away — part two decides."""
    fake = FakePc(pipe={"powershell.exe": with_a_bom(), "pwsh.exe": b"AAAA\n"})
    report = measured(tmp_path, fake, "B", "a-secco")

    assert report.rows["B3 powershell.exe"] == verdict("RIAPRE")
    assert report.rows["B3 pwsh.exe"] == verdict("RIAPRE")
    assert report.rows["B3"] == verdict("RIAPRE")
    assert "ADR 0063 §3" in report.text


# Answer 74: the shell that is there and is not measured — the fourth state, written before the
# PC's numbers. The three outcomes of answer 62 count only the shells measured: started, with the
# file of the second program born.

PIPE_BLOCKED: Final = (
    "Impossibile eseguire il programma 'python.exe': Un criterio di controllo dell'applicazione "
    "ha bloccato il file"
)
"""What a shell says when the policy blocks a program of the pipe: invented here, in the shape of
the sentence :class:`Blocked` carries."""


def test_b3_is_skipped_without_the_road_of_the_key_when_no_shell_starts(tmp_path: Path) -> None:
    """Answer 74 (a) and (b): with no shell measured «B3» is SALTATO, with the reason shell by
    shell, and says nothing of the road of the key on the PC — a measure that did not happen
    cannot draw it. S3 does not start all the same."""
    fake = FakePc(launches={"powershell.exe": "blocked", "pwsh.exe": "blocked"})
    report = measured(tmp_path, fake, "B", "a-secco")

    assert report.rows["B3 powershell.exe"] == verdict("SALTATO")
    assert report.rows["B3 pwsh.exe"] == verdict("SALTATO")
    assert report.rows["B3"] == verdict("SALTATO")
    assert "B3 — nessuna shell è misurata — powershell.exe bloccata; pwsh.exe bloccata" in (
        report.text
    )
    assert "la strada della chiave sul PC" not in report.text
    assert "powershell.exe: non è partito — errore 4551" in report.text
    assert "- S3: non comincia" in report.text


@pytest.mark.parametrize(
    ("ran", "reason", "said"),
    [
        (
            (1, PIPE_BLOCKED, False),
            "un programma del tubo bloccato, uscita 1",
            f"ciò che ha detto: {PIPE_BLOCKED}",
        ),
        (
            (1, "Errore inventato del tubo", False),
            "il tubo non ha girato, uscita 1",
            "ciò che ha detto: Errore inventato del tubo",
        ),
        (
            (-1, "", True),
            "il tubo non ha girato, uscita -1, fermata dallo script al suo tempo",
            "ciò che ha detto: niente",
        ),
    ],
    ids=["a-program-of-the-pipe-blocked", "another-reason", "stopped-at-its-time"],
)
def test_b3_a_shell_that_started_and_whose_pipe_did_not_run_is_not_measured(
    tmp_path: Path, ran: tuple[int, str, bool], reason: str, said: str
) -> None:
    """Answer 74 (c): a shell that started and whose file of the second program was never born is
    not measured — not «la riga non arriva intera» —, with its exit and what it said; a blocked
    program is named by the script's own recognizer (74 (d))."""
    code, err, late = ran
    fake = FakePc(
        pwsh=False,
        pipe={
            "pwsh.exe": b""
        },  # pwsh.exe is not there: its bytes only keep the fake's default away
        shell_ran={"powershell.exe": script().Ran(code, "5.1.26100.1", err, 9, timed_out=late)},
    )
    report = measured(tmp_path, fake, "B", "a-secco")

    assert report.rows["B3 powershell.exe"] == verdict("SALTATO")
    assert f"B3 powershell.exe — non misurata: {reason}" in report.text
    assert "il file del secondo programma non è nato" in report.text
    assert said in report.text
    assert report.rows["B3"] == verdict("SALTATO")
    assert "la strada della chiave sul PC" not in report.text


def test_b3_judges_only_the_shells_measured(tmp_path: Path) -> None:
    """Answer 74 (a): a shell not measured takes nothing away from the one measured — clean, it
    passes; dirty, it stops S3, by the three outcomes of answer 62."""
    key = script().KEY_LINE.encode("ascii")
    clean = FakePc(launches={"powershell.exe": "blocked"}, pipe={"pwsh.exe": key + b"\n"})
    dirty = FakePc(launches={"pwsh.exe": "blocked"}, pipe={"powershell.exe": b"AAAA\r\n"})

    (tmp_path / "pulita").mkdir()
    (tmp_path / "sporca").mkdir()
    passed = measured(tmp_path / "pulita", clean, "B", "a-secco")
    stopped = measured(tmp_path / "sporca", dirty, "B", "a-secco")

    assert passed.rows["B3 powershell.exe"] == verdict("SALTATO")
    assert passed.rows["B3"] == verdict("PASSATO")
    assert stopped.rows["B3 pwsh.exe"] == verdict("SALTATO")
    assert stopped.rows["B3"] == verdict("RIAPRE", True)


def test_b3_an_empty_file_born_is_a_measure_the_line_did_not_arrive(tmp_path: Path) -> None:
    """Answer 74 (c): the file of the second program born and empty is a measure, not a shell that
    did not run."""
    fake = FakePc(pwsh=False, pipe={"powershell.exe": b""})
    report = measured(tmp_path, fake, "B", "a-secco")

    assert report.rows["B3 powershell.exe"] == verdict("RIAPRE")
    assert report.rows["B3"] == verdict("RIAPRE", True)


def test_b3_says_for_each_shell_the_bytes_before_the_line_its_end_and_the_line_not_ascii(
    tmp_path: Path,
) -> None:
    key = script().KEY_LINE.encode("ascii")
    whole = key + b"\n" + script().NON_ASCII.encode("utf-8") + b"\n"
    fake = FakePc(
        pipe={"powershell.exe": with_a_bom(), "pwsh.exe": whole},
        shell_versions={"powershell.exe": "", "pwsh.exe": "7.4.6"},
    )
    report = measured(tmp_path, fake, "B", "a-secco")

    assert (
        "powershell.exe ? (uscita 0): 104 byte; prima della riga: ef bb bf (un BOM); la riga: "
        "intera, con un BOM davanti; fine riga CRLF; la riga non ASCII arriva diversa — i suoi "
        "byte: 3f 3f 3f 3f 3f 20 3f 3f 3f"
    ) in report.text
    assert (
        f"pwsh.exe 7.4.6 (uscita 0): {len(whole)} byte; prima della riga: nessuno; la riga: sola "
        "e intera; fine riga LF; la riga non ASCII arriva in UTF-8, intatta"
    ) in report.text


def test_b3_launches_each_shell_without_its_profile_and_without_psmodulepath(
    tmp_path: Path,
) -> None:
    fake = FakePc()
    measured(tmp_path, fake, "B", "a-secco")
    shells = [
        call for call in fake.ran if Path(call.argv[0]).name in ("powershell.exe", "pwsh.exe")
    ]

    assert len(shells) == 2
    for call in shells:
        assert call.argv[1:4] == ("-NoProfile", "-NonInteractive", "-EncodedCommand")
        assert call.env is not None and "PSModulePath" not in call.env
        line = base64.b64decode(call.argv[4]).decode("utf-16-le")
        assert "primo.py' | & '" in line


# --- the dry run, whole --------------------------------------------------------------------------


def dry(tmp_path: Path, fake: FakePc, part: str) -> tuple[int, str]:
    out = tmp_path / "Downloads" / f"misura-a-secco-{part}.txt"
    temporary = tmp_path / "temporanea"
    temporary.mkdir(exist_ok=True)
    shown: list[str] = []
    code = script().main(
        [part, "--a-secco", "--out", str(out)],
        ask=Tommaso(),
        machine=fake,
        temporary=temporary,
        echo=shown.append,
    )
    text = out.read_text(encoding="utf-8")
    assert "\n".join(shown) + "\n" == text
    assert list(temporary.iterdir()) == [], "the temporary folder of the measure was left"
    return code, text


def test_the_dry_run_of_part_a_writes_a_clean_file_and_says_so(tmp_path: Path) -> None:
    fake = FakePc()
    code, text = dry(tmp_path, fake, "A")

    assert code == 0, text
    assert "[una riga trattenuta: portava il nome della macchina]" in text
    assert "[una riga trattenuta: portava un nome utente]" in text
    assert "nel file: niente di ciò che non deve" in text
    assert text.rstrip().endswith(f"Il file: {tmp_path / 'Downloads' / 'misura-a-secco-A.txt'}")
    assert fake.ran == []
    never_in(text, fake)


def test_the_dry_run_of_part_b_goes_round_the_script_s_own_vault_and_writes_a_clean_file(
    tmp_path: Path,
) -> None:
    fake = FakePc()
    code, text = dry(tmp_path, fake, "B")

    assert code == 0, text
    vault = [call for call in fake.ran if call.argv[1:2] and call.argv[1].endswith("bw-finto.py")]
    assert vault and all(call.argv[0] == sys.executable for call in vault)
    assert all(script().refused(call.argv[2:]) is None for call in vault)
    assert len(fake.keys) == 2
    assert "il vault è chiuso, l'account è lasciato" in text
    assert "la cartella dei dati della misura non c'è più: sì" in text
    never_in(text, fake)


def test_a_child_of_the_script_alive_at_the_end_is_taken_away_and_failed(tmp_path: Path) -> None:
    fake = FakePc(alive_at_the_end=[(5000, 4242, "chrome.exe"), (5001, 5000, "chrome.exe")])
    report = measured(tmp_path, fake, "A", "a-secco")

    assert report.code == 1
    assert fake.killed == [5000, 5001]
    assert "processi dello script vivi alla fine: chrome.exe ×2" in report.text


def test_part_b_for_real_wants_a_terminal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    out = tmp_path / "misura.txt"
    assert script().main(["B", "--out", str(out)]) == 2
    assert not out.exists()


@pytest.mark.parametrize(
    ("mode", "name"), [("vera", "misura-m13.11-A-"), ("a-secco", "misura-m13.11-a-secco-A-")]
)
def test_the_file_of_a_dry_run_is_named_so_that_step_7_never_takes_it(mode: str, name: str) -> None:
    out = script().default_out("A", mode)
    assert out.parent == Path.home() / "Downloads" and out.name.startswith(name)
    assert re.fullmatch(rf"{re.escape(name)}\d{{8}}-\d{{6}}\.txt", out.name)


def test_a_broken_step_is_failed_and_the_closing_still_reads_the_file(tmp_path: Path) -> None:
    fake = FakePc()

    def broken() -> list[str]:
        raise RuntimeError(f"rotto a {Path.home()} da {USER}")

    fake.windows = broken  # type: ignore[method-assign]
    report = measured(tmp_path, fake, "A", "a-secco")

    assert report.code == 1
    assert "la misura si è rotta: RuntimeError alla riga" in report.text
    assert "nel file: niente di ciò che non deve" in report.text
    never_in(report.text, fake)


def test_an_interrupt_is_said_and_the_vault_is_closed_all_the_same(tmp_path: Path) -> None:
    fake = FakePc()

    def interrupted() -> dict[str, Path | None]:
        raise KeyboardInterrupt

    fake.shells = interrupted  # type: ignore[method-assign]
    report = measured(tmp_path, fake, "B", "a-secco")

    assert report.code == 1
    assert "INTERROTTA (KeyboardInterrupt)" in report.text
    assert "il vault è chiuso, l'account è lasciato" in report.text


@pytest.mark.parametrize("how", ["loose", "packed", "detached", "missing", "not a commit"])
def test_the_commit_is_read_from_the_clone_s_files_and_no_git_is_launched(
    tmp_path: Path, how: str
) -> None:
    """The re-read of 25afb1e (R15): the file says the commit the PC is at, as step 1 of the guide
    wants it, without launching a ``git`` the ``PATH`` chose."""
    commit = "0123456789abcdef0123456789abcdef01234567"  # pragma: allowlist secret — invented
    git = tmp_path / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    ref = "refs/heads/m13.11-il-browser-sul-pc"
    (git / "HEAD").write_text(
        commit + "\n" if how == "detached" else f"ref: {ref}\n", encoding="ascii"
    )
    if how == "loose":
        (git / ref).write_text(commit + "\n", encoding="ascii")
    elif how == "packed":
        (git / "packed-refs").write_text(
            f"# pack-refs with: peeled fully-peeled sorted\n{'f' * 40} refs/heads/main\n"
            f"{commit} {ref}\n^{'e' * 40}\n",
            encoding="ascii",
        )
    elif how == "not a commit":
        (git / ref).write_text("non un commit\n", encoding="ascii")

    expected = "illeggibile" if how in ("missing", "not a commit") else commit[:7]
    assert script().head_of(tmp_path) == expected


# ----------------------------------------------------------------------------------------
# Answer 58 (d): the script never loads the configuration — a test, not a re-read
# ----------------------------------------------------------------------------------------

SOURCE = Path(__file__).resolve().parents[2] / "src"
STARTS_ELA = frozenset({"Settings", "build", "serve", "main", "load"})
"""What would start ELA or read its configuration: the settings, ``Settings.load``, and the
``build``, ``serve`` and ``main`` of ``ela``."""


def settings_classes() -> frozenset[str]:
    """Every class of settings of ``src/ela``, derived from the source as the probe derived it — a
    class whose bases reach ``BaseSettings`` —, read and never imported."""
    import ast

    defined: dict[str, set[str]] = {}
    for path in sorted((SOURCE / "ela").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ClassDef):
                defined.setdefault(node.name, set()).update(
                    base.id if isinstance(base, ast.Name) else getattr(base, "attr", "")
                    for base in node.bases
                )
    found = {"BaseSettings"}
    grew = True
    while grew:
        new = {name for name, bases in defined.items() if bases & found} - found
        found |= new
        grew = bool(new)
    return frozenset(found - {"BaseSettings"})


def configuration_named(source: str, settings: frozenset[str]) -> list[str]:
    """What a source names of ELA's configuration and start: a class of settings, or ``Settings``,
    anywhere; a module of ``ela`` that is a ``__main__``; ``build``, ``serve``, ``main`` or ``load``
    imported from ``ela`` or reached through a name imported from it; and a module of ``ela``
    imported by a name built at run time. The script's own ``main`` is not ``ela``'s."""
    import ast

    tree = ast.parse(source)
    of_ela = {"ela"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "ela":
            of_ela |= {alias.asname or alias.name for alias in node.names}
        elif isinstance(node, ast.Import):
            of_ela |= {
                alias.asname or alias.name.split(".")[0]
                for alias in node.names
                if alias.name.split(".")[0] == "ela"
            }
    anywhere = settings | {"Settings"}
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "ela":
            names = {alias.name for alias in node.names}
            if (node.module or "").endswith("__main__") or names & (anywhere | STARTS_ELA):
                found.append(f"{node.lineno}: from {node.module} import {sorted(names)}")
            elif "__main__" in names:
                found.append(f"{node.lineno}: from {node.module} import __main__")
        elif isinstance(node, ast.Import):
            found += [
                f"{node.lineno}: import {alias.name}"
                for alias in node.names
                if alias.name.split(".")[0] == "ela" and alias.name.endswith("__main__")
            ]
        elif isinstance(node, ast.Attribute):
            root = node.value
            while isinstance(root, ast.Attribute):
                root = root.value
            reached = isinstance(root, ast.Name) and root.id in of_ela
            if node.attr in anywhere or (reached and node.attr in STARTS_ELA):
                found.append(f"{node.lineno}: {ast.unparse(node)}")
        elif isinstance(node, ast.Name) and node.id in anywhere:
            found.append(f"{node.lineno}: {node.id}")
        elif (
            isinstance(node, ast.Call)
            and getattr(node.func, "attr", getattr(node.func, "id", ""))
            in ("import_module", "__import__")
            and "ela" in ast.unparse(node)
        ):
            found.append(f"{node.lineno}: {ast.unparse(node)}")
    return found


def test_the_script_never_names_the_configuration_nor_what_starts_ela() -> None:
    """Answer 58 (d): on the PC the script runs from the repository, where there is a ``.env``
    with the PC's key (decision 17). It imports by name only what it measures."""
    settings = settings_classes()

    assert {"PersistenceSettings"} <= settings, "the classes of settings are derived"
    assert configuration_named(SCRIPT.read_text(encoding="utf-8"), settings) == []


@pytest.mark.parametrize(
    "source",
    [
        "from ela.config import Settings\n",
        "from ela.infrastructure.persistence.settings import PersistenceSettings\n",
        "from ela.composition.root import build\n",
        "from ela.api.server import serve\n",
        "from ela.cli.app import main\n",
        "import ela.api.__main__\n",
        "from ela.api import __main__\n",
        "import ela.composition.root\nela.composition.root.build()\n",
        "from ela import config\nconfig.Settings.load()\n",
        "import importlib\nimportlib.import_module('ela.api.__main__')\n",
    ],
)
def test_a_script_that_names_the_configuration_is_found(source: str) -> None:
    assert configuration_named(source, frozenset({"PersistenceSettings"})) != []


def test_what_the_script_imports_of_ela_today_is_not_found() -> None:
    allowed = (
        "from ela.composition.root import BROWSER_CLOSE_GRACE_SECONDS\n"
        "from ela.infrastructure.machine.account import LAUNCH_ARGUMENTS, AccountChrome\n"
        "def main() -> int:\n    return 0\n"
    )

    assert configuration_named(allowed, frozenset({"PersistenceSettings"})) == []


# --- part C (decision 212): the rule of each row, on fakes ----------------------------------------


def a_token(integrity: int = 0x0000, restricted: bool = True, container: bool = False) -> Any:
    return script().Token(integrity, restricted, container, True)


def a_sandbox(renderer: Any = None, page: Any = None, log: Any = None, read: bool = True) -> Any:
    """C1 as a PC where the sandbox holds would give it: a renderer at Untrusted with a restricted
    token, the page of ``chrome://sandbox`` saying Lockdown of it, and no line of A3.1."""
    measure = script()
    tree = (
        measure.Seen(10, "node.exe"),
        measure.Seen(11, "chrome.exe", token=a_token(0x2000, False)),
        measure.Seen(
            12, "chrome.exe", "renderer", token=a_token() if renderer is None else renderer
        ),
        measure.Seen(13, "chrome.exe", "gpu-process", token=a_token(0x1000)),
        measure.Seen(
            14, "chrome.exe", "utility", "network.mojom.NetworkService", a_token(0x2000, False)
        ),
    )
    if page is None:
        page = (
            "Process\tType\tName\tSandbox\tLockdown\tIntegrity",
            "12\tRenderer\t\tSandboxed\tLockdown\tS-1-16-0",
            f"13\tGPU\t\tSandboxed\tLimited\t{Path.home()}\\una\\cartella",
        )
    if log is None:
        log = ("[pid=11][err] [11:20:1208/100000.000:INFO:qualcosa.cc(1)] niente di Sandbox",)
    attempt = measure.Attempt(measure.TITLE) if read else measure.Attempt(None, "Error", "no")
    return measure.Sandboxed(attempt, tree, page, log)


def by_itself(line: bool = True) -> Any:
    measure = script()
    said = (
        f"[10580:11616:1203/204828.446:ERROR:sandbox\\policy\\win\\sandbox_win.cc:804] Sandbox "
        f"cannot access executable {Path.home()}\\AppData\\Local\\ms-playwright\\chrome.exe"
    )
    return measure.Alone(
        measure.Launched(True, -1, said if line else "", timed_out=True),
        (said,) if line else (),
        (measure.Seen(10580, "chrome.exe"), measure.Seen(10600, "chrome.exe", "renderer")),
        False,
    )


def a_hold(**changed: Any) -> Any:
    measure = script()
    held = {
        "attempt": measure.Attempt(measure.TITLE),
        "main": 11,
        "running": ("Default", "lockfile"),
        "opened": "errore 13",
        "holders": ((11, "Google Chrome for Testing"),),
        "second": measure.Attempt(None, "TargetClosedError", "Target page, context or browser"),
        "second_seconds": 2.0,
        "pages": 1,
        "pages_after_second": 1,
        "alive_after_second": True,
        "window": measure.Launched(True, 0),
        "pages_after_window": 1,
        "alive_after_window": True,
        "after": ("Default",),
        "holders_after": (),
    }
    held.update(changed)
    return measure.Held(**held)


C_ROWS: Final = (
    "C0",
    "C2 il programma",
    "C1 senza finestra",
    "C1 con la finestra",
    "C1 la riga",
    "C3 chi la tiene",
    "C3 un secondo lancio",
    "C3 la finestra",
    "C4 nel job",
    "C4 appeso, il driver solo",
    "C4 appeso, il job chiuso",
    "C4 chi tiene il job muore",
    "C4 la cartella dopo",
    "C5 il tubo fino a uv",
    "C5 il canale",
    "C2",
)


def with_uv(fake: FakePc) -> FakePc:
    """A fake PC as part C finds the real one: launched by ``uv run``, and Chrome for Testing not
    signed, as A2 read it (A:36)."""
    fake.environ["UV"] = "C:\\uv\\uv.exe"
    fake.signatures.setdefault("chrome.exe", ("NotSigned", ""))
    return fake


def test_a_pc_where_everything_holds_gives_every_row_of_c_its_passato(tmp_path: Path) -> None:
    fake = with_uv(FakePc(by_itself=by_itself(line=False)))
    report = measured(tmp_path, fake, "C")

    assert {row: report.rows[row].word for row in C_ROWS} == dict.fromkeys(C_ROWS, "PASSATO")
    assert report.code == 0, report.text
    assert "- S2: si legge con il file dell'altra parte — C1 lo lascia cominciare" in report.text
    assert "nel file: niente di ciò che non deve" in report.text
    never_in(report.text, fake)


def test_c2_touches_the_key_twice_only_and_the_second_time_after_the_hour_and_a_minute(
    tmp_path: Path,
) -> None:
    """A check is a use (decision 212): between the first ``bw status`` and the second nothing of
    ``bw`` carries the key, and the second is asked an hour and a minute after the login, on the
    clock — the PC kept awake meanwhile, and let sleep after."""
    fake = with_uv(FakePc())
    report = measured(tmp_path, fake, "C")
    key = fake.keys[0]
    with_the_key = [
        call
        for call in fake.ran
        if call.env and call.env.get("BW_SESSION") == key and call.argv[1:] != ("--version",)
    ]

    assert [call.argv[1:] for call in with_the_key[:2]] == [("status",), ("status",)]
    login = next(call for call in fake.ran if call.argv[1:] == ("login", "--raw"))
    assert with_the_key[0].at == login.at
    assert with_the_key[1].at - login.at >= script().VAULT_OPEN_SECONDS + 60
    assert all(call.argv[1:] in (("status",), ("lock",)) for call in with_the_key[2:])
    assert fake.awakened == [True, False]
    assert report.rows["C2"].word == "PASSATO"
    assert key not in report.text


def test_what_a_closing_of_part_a_left_alone_is_said_by_the_end(tmp_path: Path) -> None:
    """Parts A and B have no step that asks: the closing says what is left of it."""
    fake = FakePc(unsaid={"orphans": ["la chiusura del driver — chrome.exe: non è più lui"]})
    report = measured(tmp_path, fake, "A")
    text = report.text
    said = "lasciato stare o fuori, in una chiusura dello script: la chiusura del driver"

    assert text.count(said) == 1
    assert text.index("la fine: i processi dello script") < text.index(said)


def test_what_a_closing_left_alone_is_said_under_its_step(tmp_path: Path) -> None:
    """Decision 230 (a) and (b): what the script's own closings — of a driver, of a child that
    overstays — leave alone or out of a tree is said by the step it happened in."""
    fake = with_uv(
        FakePc(
            unsaid={
                "lock": ["una lettura di PowerShell, passato il suo tempo — tolta da sola"],
                "held": ["la chiusura del driver — chrome.exe: non è più lui"],
                "channel": ["un programma passato il suo tempo — uv.exe: la nascita non si legge"],
            }
        )
    )
    report = measured(tmp_path, fake, "C")
    text = report.text
    c3 = text.index("lasciato stare o fuori, in una chiusura dello script: la chiusura del driver")
    c5 = text.index("lasciato stare o fuori, in una chiusura dello script: un programma passato")
    c0 = text.index("lasciato stare o fuori, in una chiusura dello script: una lettura di")

    assert text.index("C0 —") < c0 < text.index("C2 — una cartella dei dati nuova")
    assert text.index("C3 la finestra") < c3 < text.index("C4 —")
    assert text.index("C5 il canale") < c5 < text.index("C2 — K3 nella sostanza")
    assert text.count("lasciato stare o fuori") == 3


@pytest.mark.parametrize(
    ("takes", "sleeps", "said"),
    [
        (
            600.0,
            0.0,
            f"sarà alle {datetime.fromtimestamp(1_800_000_000.0 + 3660):%H:%M} di questo PC",
        ),
        (
            600.0,
            1800.0,
            f"sarà alle {datetime.fromtimestamp(1_800_000_000.0 + 3660 + 1800):%H:%M} di questo PC",
        ),
        (4000.0, 0.0, "Il secondo controllo della chiave è adesso: l'ora è passata durante C1–C5."),
    ],
)
def test_the_hour_of_the_second_check_is_said_once_from_the_clock_that_counts(
    tmp_path: Path, takes: float, sleeps: float, said: str
) -> None:
    """Decision 227: once, when the wait starts — the hour the clock that does not count sleep will
    reach, on the wall of the PC; or «adesso» when C1–C5 took the hour. With half an hour of sleep
    during C1–C5 the wall's clock is half an hour ahead of the other: the hour is half an hour
    later than an hour and a minute after the login."""
    fake = with_uv(FakePc(c_takes=takes, c_sleeps=sleeps))
    report = measured(tmp_path, fake, "C")

    assert report.text.count("Il secondo controllo della chiave") == 1
    assert said in report.text


@pytest.mark.parametrize(
    ("changed", "row"),
    [
        ({"alive_after_second": None}, "C3 un secondo lancio"),
        ({"alive_after_window": None}, "C3 la finestra"),
    ],
)
def test_c3_takes_the_first_browser_for_neither_alive_nor_dead_without_a_reading(
    tmp_path: Path, changed: dict[str, Any], row: str
) -> None:
    fake = with_uv(FakePc(holding=a_hold(left_out=("chrome.exe",), **changed)))
    report = measured(tmp_path, fake, "C")

    assert report.rows[row].word == "SALTATO"
    assert "il primo vivo: non letto" in report.text
    assert "lasciati fuori dall'albero, la nascita non si legge: chrome.exe ×1" in report.text


def test_c1_says_a_tree_it_did_not_read_and_not_that_there_is_no_renderer(tmp_path: Path) -> None:
    measure = script()
    unread = measure.Sandboxed(
        measure.Attempt(measure.TITLE), (), ("pid 11 renderer",), unread="uscita 1: rotta"
    )
    fake = with_uv(FakePc(sandboxes={False: unread}))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C1 senza finestra"].word == "SALTATO"
    assert "C1 senza finestra — l'albero del driver non si legge: uscita 1: rotta" in report.text
    assert "l'albero del driver: non letto — uscita 1: rotta" in report.text


@pytest.mark.parametrize(
    "changed",
    [{"main": None}, {"holders": script().Failure("RmGetList: errore 5")}],
)
def test_c3_does_not_say_who_holds_the_folder_is_not_the_main_process_unread(
    tmp_path: Path, changed: dict[str, Any]
) -> None:
    fake = with_uv(FakePc(holding=a_hold(**changed)))
    report = measured(tmp_path, fake, "C")

    assert "è il processo principale del browser: non si sa" in report.text
    assert report.rows["C3 chi la tiene"].word == "SALTATO"


def test_the_end_says_what_its_own_readings_left_after_them_and_not_the_script_as_under_itself(
    tmp_path: Path,
) -> None:
    fake = FakePc(script_birth=None, unsaid={"processes": ["una lettura di PowerShell — tolta"]})
    report = measured(tmp_path, fake, "A", "a-secco")
    text = report.text

    assert "lasciati fuori dall'albero" not in text
    assert text.index("lo script non è nella tabella") < text.index(
        "lasciato stare o fuori, in una chiusura dello script: una lettura di PowerShell"
    )


def test_c4_says_the_end_that_was_refused_and_the_reading_that_failed(tmp_path: Path) -> None:
    measure = script()
    tree = ((10, "node.exe"), (11, "chrome.exe"))
    fake = with_uv(
        FakePc(
            killings={
                "job": measure.Killed(tree, 1, refused="TerminateJobObject: errore 5"),
                "driver": measure.Killed(tree, 1, unread_after="rotta", unread_final="rotta"),
            }
        )
    )
    report = measured(tmp_path, fake, "C")

    assert report.rows["C4 appeso, il job chiuso"].word == "SALTATO"
    assert (
        "C4 appeso, il job chiuso — l'atto che chiude non è avvenuto: TerminateJobObject: errore 5"
        in report.text
    )
    assert report.rows["C4 appeso, il driver solo"].word == "FALLITO"
    assert "C4 appeso, il driver solo — vivi almeno 2.0 s dopo: non letti — rotta" in report.text
    assert (
        "C4 appeso, il driver solo — vivi dopo la pulizia dello script: non letti — rotta"
        in report.text
    )


def test_c2_reopens_the_hour_without_stopping_when_the_key_ends_by_itself(tmp_path: Path) -> None:
    fake = with_uv(FakePc(key_falls=True))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C2"] == verdict("RIAPRE")
    assert "la chiave è caduta da sola prima dell'ora" in report.text


def test_c2_a_second_check_that_says_neither_unlocked_nor_locked_is_not_measured(
    tmp_path: Path,
) -> None:
    fake = with_uv(FakePc(key_falls=True, falls_with="logout"))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C2"].word == "SALTATO"
    assert "bw non dice né unlocked né locked (unauthenticated)" in report.text


def test_c2_is_not_measured_when_the_pc_slept(tmp_path: Path) -> None:
    fake = with_uv(FakePc(slept=600.0))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C2"].word == "SALTATO"
    assert "il PC ha dormito" in report.text


@pytest.mark.parametrize(
    ("part", "row", "stops"), [("B", "B1", True), ("C", "C2 il programma", False)]
)
def test_bw_signed_by_bitwarden_and_blocked_stops_s3_in_part_b_and_nothing_in_part_c(
    tmp_path: Path, part: str, row: str, stops: bool
) -> None:
    """In part B a blocked ``bw`` stops S3 (B1); in part C it reopens B1 without stopping — only
    the two rows of C1 stop a stratum there (decision 212)."""
    fake = with_uv(FakePc(launches={"bw.exe": "blocked"}))
    report = measured(tmp_path, fake, part)

    assert report.rows[row] == verdict("RIAPRE", stops)
    if part == "C":
        assert "- S3: non comincia" not in report.text


def test_c2_without_bitwarden_s_signature_launches_no_bw_and_says_so(tmp_path: Path) -> None:
    fake = with_uv(FakePc(bw_signature=("Valid", GOOGLE)))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C2 il programma"].word == "SALTATO"
    assert report.rows["C2"].word == "SALTATO"
    assert not [call for call in fake.ran if Path(call.argv[0]).name == "bw.exe"]


@pytest.mark.parametrize(
    ("changed", "word"),
    [
        ({}, "PASSATO"),
        ({"chrome.exe": "cd" * 32}, "RIAPRE"),
        ({"node.exe": "cd" * 32}, "RIAPRE"),
    ],
)
def test_c0_holds_the_digests_of_c_to_those_of_a2(
    tmp_path: Path, changed: dict[str, str], word: str
) -> None:
    fake = with_uv(FakePc(shas=changed))
    report = measured(tmp_path, fake, "C", "a-secco")
    assert report.rows["C0"] == verdict(word)


def test_c0_holds_the_status_of_the_signature_to_a2s_too(tmp_path: Path) -> None:
    fake = with_uv(FakePc(signatures={"chrome.exe": ("Valid", GOOGLE)}))
    report = measured(tmp_path, fake, "C", "a-secco")
    assert report.rows["C0"] == verdict("RIAPRE")
    assert "chrome.exe: sha256" in report.text and "DIVERSI da A2" in report.text


def test_c0_says_a_browser_that_is_not_there_and_c1_skips_it(tmp_path: Path) -> None:
    fake = with_uv(FakePc(missing={"chromium-1243"}))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C0"].word == "SALTATO"
    assert report.rows["C1 senza finestra"].word == "SALTATO"
    assert not [one for one in fake.browsers if one[0] in ("sandboxed", "held", "hung")]


@pytest.mark.parametrize(
    ("sandbox", "expected"),
    [
        (a_sandbox, verdict("PASSATO")),
        (lambda: a_sandbox(renderer=a_token(0x2000, False)), verdict("RIAPRE", True)),
        (lambda: a_sandbox(renderer=a_token(0x0000, restricted=False)), verdict("RIAPRE", True)),
        (lambda: a_sandbox(renderer=a_token(0x1000, False, True)), verdict("PASSATO")),
        (
            lambda: a_sandbox(renderer=script().Failure("OpenProcess: errore 5")),
            verdict("PASSATO"),
        ),
        (
            lambda: a_sandbox(renderer=script().Failure("errore 5"), page=("12 Renderer niente",)),
            verdict("SALTATO"),
        ),
        (
            lambda: a_sandbox(page=("12\tRenderer\tNot Sandboxed",)),
            verdict("RIAPRE", True),
        ),
        (lambda: a_sandbox(read=False), verdict("SALTATO")),
    ],
)
def test_c1_wants_every_renderer_closed_for_every_source_that_says_it(
    sandbox: Any, expected: Any
) -> None:
    word, stops, _ = script().c1_verdict(sandbox())
    assert script().Verdict(word, stops) == expected


def test_c1_without_a_renderer_is_not_measured() -> None:
    measure = script()
    sandboxed = measure.Sandboxed(
        measure.Attempt(measure.TITLE), (measure.Seen(11, "chrome.exe", token=a_token()),)
    )
    assert measure.c1_verdict(sandboxed)[:2] == ("SALTATO", False)


def test_a_line_of_the_page_with_words_of_both_lists_says_not_closed() -> None:
    page = ("12\tRenderer\tLockdown\tUnprotected",)
    assert script().closed_for_the_browser(12, page) is False


def test_c1_one_renderer_not_closed_stops_s2_even_beside_one_no_source_says() -> None:
    measure = script()
    tree = (
        measure.Seen(12, "chrome.exe", "renderer", token=a_token(0x2000, False)),
        measure.Seen(15, "chrome.exe", "renderer", token=measure.Failure("errore 5")),
    )
    sandboxed = measure.Sandboxed(measure.Attempt(measure.TITLE), tree, ("niente",), ())
    assert measure.c1_verdict(sandboxed)[:2] == ("RIAPRE", True)


def test_the_page_of_the_browser_names_a_process_by_its_whole_number() -> None:
    measure = script()
    page = ("123\tRenderer\tNot Sandboxed", "12\tRenderer\tLockdown")
    assert measure.closed_for_the_browser(12, page) is True
    assert measure.closed_for_the_browser(123, page) is False
    assert measure.closed_for_the_browser(1, page) is None
    assert measure.closed_for_the_browser(12, measure.Failure("non letta")) is None


@pytest.mark.parametrize("window", [False, True])
def test_c1_with_a_renderer_not_closed_stops_s2_and_s3(tmp_path: Path, window: bool) -> None:
    fake = with_uv(FakePc(sandboxes={window: a_sandbox(renderer=a_token(0x2000, False))}))
    report = measured(tmp_path, fake, "C")
    row = "C1 con la finestra" if window else "C1 senza finestra"

    assert report.rows[row] == verdict("RIAPRE", True)
    assert "- S2: non comincia" in report.text
    assert "- S3: non comincia — S2 non comincia" in report.text


def test_c1_writes_each_process_with_its_type_and_the_page_raw_through_the_filter(
    tmp_path: Path,
) -> None:
    fake = with_uv(FakePc())
    report = measured(tmp_path, fake, "C")

    assert (
        "chrome.exe, tipo renderer: il sistema — integrità Untrusted, token ristretto sì, "
        "AppContainer no, in un job sì; chrome://sandbox — chiuso"
    ) in report.text
    assert "chrome.exe, tipo utility (network.mojom.NetworkService)" in report.text
    assert "  | 12\tRenderer\t\tSandboxed\tLockdown\tS-1-16-0" in report.text
    assert "Limited\t~\\una\\cartella" in report.text
    never_in(report.text, fake)


@pytest.mark.parametrize(
    ("log", "word"),
    [
        (
            ("[pid=11][err] [12:20:x:ERROR:sandbox_win.cc:804] Sandbox cannot access executable",),
            "RIAPRE",
        ),
        (("[pid=11][err] [11:20:x:INFO:a.cc(1)] altro",), "PASSATO"),
        (None, "SALTATO"),
    ],
)
def test_c1_the_line_of_a3_1_in_elas_launch_reopens_without_stopping(
    tmp_path: Path, log: Any, word: str
) -> None:
    sandbox = a_sandbox(log=log if log is not None else script().Failure("nessuna riga"))
    fake = with_uv(FakePc(sandboxes={False: sandbox}))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C1 la riga"] == verdict(word)
    if word == "RIAPRE":
        assert "scritta da chrome.exe, tipo renderer" in report.text


def test_c1_alone_says_which_process_printed_the_line_and_that_it_did_not_end(
    tmp_path: Path,
) -> None:
    fake = with_uv(FakePc())
    report = measured(tmp_path, fake, "C")

    assert "scritta da chrome.exe, tipo il processo principale" in report.text
    assert "finito da sé entro 60 s: no, l'ha fermato lo script" in report.text
    assert "Sandbox cannot access executable ~\\AppData" in report.text


def test_who_wrote_a_line_of_chromium_is_read_from_its_head() -> None:
    measure = script()
    tree = (measure.Seen(7, "chrome.exe", "renderer"),)
    assert measure.printed_by("[7:1:x:ERROR:a.cc(1)] z", tree) == "chrome.exe, tipo renderer"
    assert measure.printed_by("[8:1:x] z", tree) == (
        "un processo che non è nell'albero letto: non c'era, o la sua nascita non si legge"
    )
    assert measure.printed_by("niente", tree).startswith("una riga senza il numero")


@pytest.mark.parametrize(
    ("changed", "row", "word"),
    [
        ({}, "C3 chi la tiene", "PASSATO"),
        ({"holders": ((99, "altro"),)}, "C3 chi la tiene", "RIAPRE"),
        ({"holders_after": ((11, "Google Chrome for Testing"),)}, "C3 chi la tiene", "RIAPRE"),
        ({"holders": script().Failure("RmGetList: errore 5")}, "C3 chi la tiene", "SALTATO"),
        ({"second": script().Attempt(script().TITLE)}, "C3 un secondo lancio", "RIAPRE"),
        ({"pages_after_second": 2, "pages_after_window": 2}, "C3 un secondo lancio", "RIAPRE"),
        ({"alive_after_second": False}, "C3 un secondo lancio", "RIAPRE"),
        ({"pages_after_window": 2}, "C3 la finestra", "RIAPRE"),
        ({"alive_after_window": False}, "C3 la finestra", "RIAPRE"),
        ({"window": script().Launched(False, error=4551)}, "C3 la finestra", "SALTATO"),
        ({"window": script().Launched(True, -1, timed_out=True)}, "C3 la finestra", "RIAPRE"),
        ({"holders_after": script().Failure("RmGetList: errore 5")}, "C3 chi la tiene", "SALTATO"),
        ({"main": None}, "C3 chi la tiene", "SALTATO"),
    ],
)
def test_c3_reads_who_holds_the_folder_and_what_a_second_launch_and_the_window_do(
    tmp_path: Path, changed: dict[str, Any], row: str, word: str
) -> None:
    fake = with_uv(FakePc(holding=a_hold(**changed)))
    report = measured(tmp_path, fake, "C")
    assert report.rows[row] == verdict(word)


def test_c3_when_the_first_browser_does_not_read_skips_its_three_rows(tmp_path: Path) -> None:
    fake = with_uv(FakePc(holding=a_hold(attempt=script().Attempt(None, "Error", "no"))))
    report = measured(tmp_path, fake, "C")
    for row in ("C3 chi la tiene", "C3 un secondo lancio", "C3 la finestra"):
        assert report.rows[row].word == "SALTATO"


@pytest.mark.parametrize(
    ("killed", "word"),
    [
        ({}, "PASSATO"),
        ({"left": ((11, "chrome.exe"),)}, "RIAPRE"),
        ({"left": ((11, "chrome.exe"),), "remaining": ((11, "chrome.exe"),)}, "FALLITO"),
        ({"suspended": 0}, "SALTATO"),
        ({"error": "il browser non parte"}, "SALTATO"),
    ],
)
@pytest.mark.parametrize(
    ("how", "row"),
    [
        ("driver", "C4 appeso, il driver solo"),
        ("job", "C4 appeso, il job chiuso"),
        ("holder", "C4 chi tiene il job muore"),
    ],
)
def test_c4_reads_what_is_left_of_a_hung_browser_each_way_it_is_ended(
    tmp_path: Path, killed: dict[str, Any], word: str, how: str, row: str
) -> None:
    tree = ((10, "node.exe"), (11, "chrome.exe"), (12, "chrome.exe"))
    made = script().Killed(**{"tree": tree, "suspended": 2, **killed})
    fake = with_uv(FakePc(killings={how: made}))
    report = measured(tmp_path, fake, "C")

    assert report.rows[row].word == word
    expected = "SALTATO" if how == "job" and word == "SALTATO" else "PASSATO"
    assert report.rows["C4 la cartella dopo"].word == expected


@pytest.mark.parametrize(
    ("jobbed", "word"),
    [
        ((("node.exe", True), ("chrome.exe", False)), "RIAPRE"),
        ((("node.exe", True), ("chrome.exe", script().Failure("errore 5"))), "SALTATO"),
        ((), "SALTATO"),
    ],
)
def test_c4_in_the_job_wants_every_process_of_the_tree_inside(
    tmp_path: Path, jobbed: Any, word: str
) -> None:
    measure = script()
    fake = with_uv(FakePc(jobbed=measure.InJob(False, measure.Attempt(measure.TITLE), jobbed)))
    report = measured(tmp_path, fake, "C")

    assert report.rows["C4 nel job"].word == word
    assert "il processo dello script, prima: in nessun job" in report.text


@pytest.mark.parametrize(
    "refused", ["CreateJobObjectW: errore 5", "AssignProcessToJobObject: errore 5"]
)
def test_c4_a_job_that_cannot_be_made_or_entered_reopens_the_proposal(
    tmp_path: Path, refused: str
) -> None:
    measure = script()
    jobbed = measure.InJob(True, measure.Attempt(None), refused=refused)
    report = measured(tmp_path, with_uv(FakePc(jobbed=jobbed)), "C")

    assert report.rows["C4 nel job"] == verdict("RIAPRE")
    assert refused in report.text


def test_c4_a_browser_that_does_not_read_inside_the_job_reopens(tmp_path: Path) -> None:
    measure = script()
    jobbed = measure.InJob(True, measure.Attempt(None, "TargetClosedError", "chiuso"), ())
    report = measured(tmp_path, with_uv(FakePc(jobbed=jobbed)), "C")
    assert report.rows["C4 nel job"].word == "RIAPRE"


def test_c4_a_new_launch_that_does_not_read_after_the_kill_reopens(tmp_path: Path) -> None:
    measure = script()
    after = measure.AfterKill(("Default", "lockfile"), ((7, "?"),), measure.Attempt(None, "E", "x"))
    report = measured(tmp_path, with_uv(FakePc(after=after)), "C")
    assert report.rows["C4 la cartella dopo"].word == "RIAPRE"


@pytest.mark.parametrize(
    ("bytes_given", "word"),
    [
        (None, "PASSATO"),
        (script().BOM, "RIAPRE"),
    ],
)
def test_c5_the_pipe_into_uv_run_is_judged_by_its_bytes(
    tmp_path: Path, bytes_given: bytes | None, word: str
) -> None:
    key = script().KEY_LINE.encode("ascii")
    pipe = {} if bytes_given is None else {"powershell.exe": bytes_given + key + b"\r\n"}
    fake = with_uv(FakePc(pipe=pipe))
    report = measured(tmp_path, fake, "C", "a-secco")

    assert report.rows["C5 il tubo fino a uv"] == verdict(word)
    launch = next(
        call
        for call in fake.ran
        if Path(call.argv[0]).name == "powershell.exe"
        and "uv.exe" in base64.b64decode(call.argv[-1]).decode("utf-16-le")
    )
    line = base64.b64decode(launch.argv[-1]).decode("utf-16-le")
    assert launch.argv[1:4] == ("-NoProfile", "-NonInteractive", "-EncodedCommand")
    assert "| & 'C:\\uv\\uv.exe' run --no-sync python " in line
    assert "Set-Location -LiteralPath " in line
    assert launch.env is not None and "PSModulePath" not in launch.env


def test_c5_without_the_variable_of_uv_is_not_measured(tmp_path: Path) -> None:
    report = measured(tmp_path, FakePc(), "C", "a-secco")
    assert report.rows["C5 il tubo fino a uv"].word == "SALTATO"


@pytest.mark.parametrize(
    ("changed", "word"),
    [
        ({}, "PASSATO"),
        ({"received": b"altro"}, "RIAPRE"),
        ({"second": "connesso"}, "RIAPRE"),
        ({"remote": "connesso"}, "RIAPRE"),
        ({"remote": "nessuna risposta in 30 s"}, "RIAPRE"),
        ({"dacl": f"D:P(A;;FA;;;{USER_SID})(A;;FA;;;WD)"}, "RIAPRE"),
        ({"remote": "rifiutato, errore 231"}, "RIAPRE"),
        ({"second": "connesso", "remote": "connesso"}, "RIAPRE"),
        ({"dacl": script().Failure("GetSecurityInfo: errore 5")}, "SALTATO"),
        ({"made": script().Failure("CreateNamedPipeW: errore 5")}, "SALTATO"),
    ],
)
def test_c5_the_channel_lets_in_the_same_user_alone(
    tmp_path: Path, changed: dict[str, Any], word: str
) -> None:
    measure = script()
    channel = {
        "made": None,
        "received": measure.KEY_LINE.encode("ascii"),
        "second": "rifiutato, errore 231",
        "remote": "rifiutato, errore 5",
        "dacl": f"D:P(A;;FA;;;{USER_SID})",
        **changed,
    }
    fake = with_uv(FakePc(piped=measure.Channel(**channel)))
    report = measured(tmp_path, fake, "C", "a-secco")

    assert report.rows["C5 il canale"] == verdict(word)
    never_in(report.text, fake)


def test_the_dry_run_of_part_c_launches_no_browser_and_writes_a_clean_file(tmp_path: Path) -> None:
    fake = with_uv(FakePc())
    code, text = dry(tmp_path, fake, "C")

    assert code == 0, text
    assert not [
        one
        for one in fake.browsers
        if one[0] in ("sandboxed", "alone", "held", "in_a_job", "hung", "after_kill")
    ]
    assert fake.awakened == [] and fake.pauses == 0
    assert "a secco: nessun browser lanciato, nessun processo sospeso, nessun job" in text
    assert "a secco: nessuna attesa" in text
    assert "il vault è chiuso, l'account è lasciato" in text
    never_in(text, fake)


def test_part_c_for_real_wants_a_terminal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    out = tmp_path / "misura.txt"
    assert script().main(["C", "--out", str(out)]) == 2
    assert not out.exists()


def test_the_types_of_the_processes_are_read_with_their_empty_fields() -> None:
    said = (
        "77\n77 1 powershell.exe   5\n10 1 node.exe   100\n11 10 chrome.exe   110\n"
        "12 11 chrome.exe renderer  120\n"
        "14 11 chrome.exe utility network.mojom.NetworkService 140\n"
        "15 11 chrome.exe gpu-process  \nrotta\n"
    )
    proc = script().Proc
    table = script().typed_from(said)
    assert table == {
        10: proc(1, "node.exe", 100),
        11: proc(10, "chrome.exe", 110),
        12: proc(11, "chrome.exe", 120, "renderer"),
        14: proc(11, "chrome.exe", 140, "utility", "network.mojom.NetworkService"),
        15: proc(11, "chrome.exe", None, "gpu-process"),
    }
    seen, left_out = script().tree_of(10, table)
    assert [one.pid for one in seen] == [10, 11, 12, 14]
    assert [one.birth for one in seen] == [100, 110, 120, 140]
    assert left_out == ["chrome.exe"]
    assert script().main_of(seen).pid == 11


@pytest.mark.parametrize(
    ("rows", "s2"),
    [
        (
            {"C1 senza finestra": verdict("PASSATO"), "C1 con la finestra": verdict("PASSATO")},
            "si legge",
        ),
        (
            {"C1 senza finestra": verdict("PASSATO"), "C1 con la finestra": verdict("SALTATO")},
            "non comincia",
        ),
        (
            {
                "C1 senza finestra": verdict("RIAPRE", True),
                "C1 con la finestra": verdict("PASSATO"),
            },
            "non comincia",
        ),
        ({"C1 senza finestra": verdict("PASSATO")}, "non comincia"),
    ],
)
def test_part_c_lets_s2_start_only_with_both_rows_of_c1_passed(
    rows: dict[str, Any], s2: str
) -> None:
    decided = script().strata_c(rows)
    assert decided["S2"][0].startswith(s2)
    assert decided["S1"][0] == script().ELSEWHERE


# --- part D (decision 246) ---------------------------------------------------------------------

D_ROWS: Final = ("D0", "D1 la finestra", "D2 chi tiene il job muore")


def a_window(**change: Any) -> Any:
    """D1 as a PC where the window holds would give it: up to the end of the readings, the page and
    its image asked, a renderer at Untrusted with a restricted token, no sentence, and the close
    verified."""
    measure = script()
    window: dict[str, Any] = {
        "launched": measure.Launched(True, None, ""),
        "stayed": True,
        "seconds": 4.5,
        "navigated": True,
        "drawn": True,
        "tree": (
            measure.Seen(30, "chrome.exe", token=a_token(0x2000, False), birth=300),
            measure.Seen(31, "chrome.exe", "renderer", token=a_token(), birth=310),
            measure.Seen(
                32,
                "chrome.exe",
                "utility",
                "network.mojom.NetworkService",
                a_token(0x2000, False),
                320,
            ),
        ),
        "closed": measure.Killed(((30, "chrome.exe"), (31, "chrome.exe"), (32, "chrome.exe"))),
    }
    window.update(change)
    return measure.Window(**window)


SAID_LINE: Final = (
    "[30:40:1209/101010.000:ERROR:sandbox\\policy\\win\\sandbox_win.cc:804] Sandbox cannot "
    "access executable chrome.exe. Check filesystem permissions are valid."
)


def a_renderer(token: Any) -> tuple[Any, ...]:
    measure = script()
    return (
        measure.Seen(30, "chrome.exe", token=a_token(0x2000, False), birth=300),
        measure.Seen(31, "chrome.exe", "renderer", token=token, birth=310),
    )


@pytest.mark.parametrize(
    ("change", "word", "text"),
    [
        ({}, "PASSATO", "resta su, la pagina è disegnata, ogni renderer (1) è chiuso"),
        (
            {"stayed": False, "launched": ("started", 0)},
            "RIAPRE",
            "è uscita da sé, con il codice 0",
        ),
        ({"drawn": False}, "RIAPRE", "la richiesta della pagina non arriva"),
        ({"tree": "the main only"}, "RIAPRE", "nessun renderer nell'albero"),
        ({"tree": ("renderer", 0x1000, False)}, "RIAPRE", "1 renderer su 1 non chiusi"),
        ({"tree": ("renderer", 0x2000, True)}, "RIAPRE", "1 renderer su 1 non chiusi"),
        ({"lines": (SAID_LINE,)}, "RIAPRE", "la frase c'è"),
        ({"launched": ("blocked",)}, "RIAPRE", "la finestra non parte — errore 4551"),
        ({"unread": "uscita 1", "tree": ()}, "SALTATO", "l'albero della finestra non si legge"),
        (
            {"unread": "uscita 1", "tree": (), "drawn": False},
            "RIAPRE",
            "la richiesta della pagina non arriva",
        ),
        ({"tree": ("renderer", "unread")}, "SALTATO", "di 1 renderer su 1 il token non si legge"),
        ({"closed": ("remaining",)}, "FALLITO", "la chiusura dello script lascia dei vivi"),
        ({"closed": ("unread",)}, "FALLITO", "la chiusura dello script non si verifica"),
        (
            {"closed": ("remaining",), "drawn": False, "stayed": False},
            "FALLITO",
            "la chiusura dello script lascia dei vivi",
        ),
    ],
)
def test_d1_has_the_rule_written_before_the_numbers(
    change: dict[str, Any], word: str, text: str
) -> None:
    """Decision 246: PASSATO only up, drawn, with a renderer, every renderer closed for the system
    and no sentence; every other measured outcome reopens and **stops the window of the login** —
    before any SALTATO —; FALLITO first, for the script's own close."""
    measure = script()
    built: dict[str, Any] = {}
    for key, value in change.items():
        if key == "launched" and value == ("blocked",):
            built[key] = measure.Launched(False, error=4551, sentence="bloccato")
        elif key == "launched":
            built[key] = measure.Launched(True, value[1])
        elif key == "tree" and value == "the main only":
            built[key] = a_renderer(a_token())[:1]
        elif key == "tree" and value == ("renderer", "unread"):
            built[key] = a_renderer(measure.Failure("OpenProcess: errore 5"))
        elif key == "tree" and value and value[0] == "renderer":
            built[key] = a_renderer(a_token(value[1], value[2]))
        elif key == "closed" and value == ("remaining",):
            built[key] = measure.Killed(remaining=((31, "chrome.exe"),))
        elif key == "closed":
            built[key] = measure.Killed(unread_final="rotta")
        else:
            built[key] = value
    found = measure.window_verdict(a_window(**built))
    assert found[0] == word, found
    assert found[1] is (word == "RIAPRE")
    assert text in found[2], found


def test_a_pc_where_everything_holds_gives_every_row_of_d_its_passato(tmp_path: Path) -> None:
    fake = with_uv(FakePc())
    report = measured(tmp_path, fake, "D")

    assert {row: report.rows[row].word for row in D_ROWS} == dict.fromkeys(D_ROWS, "PASSATO")
    assert report.code == 0, report.text
    launched = [one for one in fake.browsers if one[0] in ("window_alone", "hung")]
    assert [one[0] for one in launched] == ["window_alone", "hung"]
    assert launched[1][3] == "holder"
    assert "- la finestra del login (la (h) di S2): comincia" in report.text
    assert "- S2: si legge con il file dell'altra parte — i file A e C" in report.text
    assert "le sole differenze dal lancio del prodotto: l'indirizzo" in report.text
    assert "la fonte è una sola, il sistema" in report.text
    assert "D0 — gli stessi file di A2: il verdetto di A3 vale per ciò che D lancia" in report.text
    never_in(report.text, fake)


def test_d1_reopens_and_stops_the_window_of_the_login_and_not_s2(tmp_path: Path) -> None:
    fake = with_uv(FakePc(window=a_window(drawn=False)))
    report = measured(tmp_path, fake, "D")

    assert report.rows["D1 la finestra"] == verdict("RIAPRE", True)
    assert (
        "la richiesta della pagina non arriva — decide il revisore — ferma la finestra del login, "
        "non S2"
    ) in report.text
    assert (
        "- la finestra del login (la (h) di S2): non comincia — D1 la finestra (RIAPRE, ferma)"
    ) in report.text
    assert "- S2: si legge con il file dell'altra parte — i file A e C" in report.text
    assert report.code == 0, report.text


def test_d_without_chrome_for_testing_skips_d1_and_d2_and_launches_nothing(tmp_path: Path) -> None:
    fake = FakePc(missing={"chromium-1243"})
    report = measured(tmp_path, fake, "D")

    assert report.rows["D0"].word == "SALTATO"
    assert report.rows["D1 la finestra"].word == "SALTATO"
    assert report.rows["D2 chi tiene il job muore"].word == "SALTATO"
    assert not [one for one in fake.browsers if one[0] in ("window_alone", "hung")]
    assert "- la finestra del login (la (h) di S2): non comincia" in report.text


def test_the_dry_run_of_part_d_launches_no_browser_and_writes_a_clean_file(tmp_path: Path) -> None:
    fake = with_uv(FakePc())
    code, text = dry(tmp_path, fake, "D")

    assert code == 0, text
    assert not [one for one in fake.browsers if one[0] in ("window_alone", "hung")]
    assert "a secco: nessun browser lanciato, nessuna finestra, nessun job" in text
    assert "# Parte D" in text
    never_in(text, fake)


def test_d2_is_c4_s_row_of_the_node_that_dies(tmp_path: Path) -> None:
    """Decision 246: D2 is «C4 chi tiene il job muore» as the rule of C writes it — its word from
    the same rule."""
    killed = script().Killed(((10, "node.exe"), (11, "chrome.exe")), 1, ((11, "chrome.exe"),))
    fake = with_uv(FakePc(killings={"holder": killed}))
    report = measured(tmp_path, fake, "D")

    assert report.rows["D2 chi tiene il job muore"] == verdict("RIAPRE")
    assert "D2 chi tiene il job muore — vivi almeno 2.0 s dopo: chrome.exe ×1" in report.text


A_FAKE_WINDOW: Final = """import http.client, json, os, sys, time
from urllib.parse import urlsplit
folder = sys.argv[1].split("=", 1)[1]
with open(os.path.join(folder, "chiesto.json"), "w") as said:
    json.dump(
        {
            "argv": sys.argv[1:],
            "path": os.environ.get("PATH"),
            "root": os.environ.get("SYSTEMROOT"),
        },
        said,
    )
address = urlsplit(sys.argv[-1])
asked = http.client.HTTPConnection(address.hostname, address.port, timeout=10)
asked.request("GET", address.path)
page = asked.getresponse().read().decode()
head = f"[{os.getpid()}:1:1209/101010.000:ERROR:sandbox_win.cc:804]"
sys.stderr.write(head + " Sandbox cannot access executable x\\n")
sys.stderr.flush()
if os.path.exists(os.path.join(folder, "esce")):
    sys.exit(3)
if not os.path.exists(os.path.join(folder, "senza-immagine")):
    image = page.split('<img src="', 1)[1].split('"', 1)[0]
    asked.request("GET", image)
    asked.getresponse().read()
time.sleep(120)
"""
"""A browser for D1 in a test: it writes what it was given, asks the page, says the sentence of A3.1
on its stderr, and — as the test's file in its folder says — leaves by itself, stays up without
asking the image, or asks the image as a window that drew would, and stays up."""


@machines.needs(machines.POSIX, why="the fake browser is a script with a #! line")
@pytest.mark.parametrize(
    ("how", "stayed", "drawn", "code"),
    [("resta", True, True, None), ("senza-immagine", True, False, None), ("esce", False, False, 3)],
)
def test_the_window_of_d1_is_launched_as_the_product_launches_it_and_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str, stayed: bool, drawn: bool, code: Any
) -> None:
    """The body of ``Pc.window_alone`` for real, on a POSIX system — the fake node of C ran first on
    the PC and did not start (decision 245 (d)): the preferences written, the arguments of the
    window and the address, the closed environment with the empty ``PATH``, the page and its image
    asked, the sentence read from the stderr, and the close. Only what reads Windows — the tree with
    the tokens, the processes — is a fake; the browser is a program in pytest's folder."""
    measure = script()
    cft = tmp_path / "chrome.exe"
    cft.write_text(f"#!{sys.executable}\n{A_FAKE_WINDOW}", encoding="utf-8")
    cft.chmod(0o755)
    folder = tmp_path / "ela-misura-m1311-test" / "profili" / "d1-finestra"
    folder.mkdir(parents=True)
    (folder / how).touch()
    pc = measure.Pc()
    monkeypatch.setattr(measure, "SETTLE_SECONDS", 0.0)
    monkeypatch.setattr(measure, "GONE_SECONDS", 0.0)
    monkeypatch.setattr(measure, "WINDOW_SECONDS", 3.0)
    seen: dict[str, Any] = {}

    def the_tree(pid: int, whose: str) -> Any:
        seen["pid"], seen["whose"] = pid, whose
        now = a_table((pid, 1, "chrome.exe", 300), (pid + 100_000, pid, "chrome.exe", 310))
        actor.now.update(now)
        return (
            measure.Seen(pid, "chrome.exe", token=a_token(0x2000, False), birth=300),
            measure.Seen(pid + 100_000, "chrome.exe", "renderer", token=a_token(), birth=310),
        ), ()

    actor = Handles({})
    pc._win = actor
    monkeypatch.setattr(pc, "_seen", the_tree)

    def the_processes() -> dict[int, Any]:
        """The window that left is not in the table: then only what the readings saw of its tree
        can close the renderer it left."""
        gone = seen.get("pid") if how == "esce" else None
        return {pid: row for pid, row in actor.now.items() if pid != gone}

    monkeypatch.setattr(pc, "processes", the_processes)
    pages = measure.Pages()
    try:
        window = pc.window_alone(cft, folder, pages)
    finally:
        pages.close()

    asked = __import__("json").loads((folder / "chiesto.json").read_text(encoding="utf-8"))
    assert asked["argv"] == [
        f"--user-data-dir={folder}",
        measure.reports_in(folder),
        *measure.WINDOW_ARGUMENTS,
        pages.url(measure.D1_PAGE),
    ]
    assert asked["path"] == ""
    preferences = folder.joinpath(*measure.PREFERENCES_FILE).read_text(encoding="utf-8")
    assert __import__("json").loads(preferences) == measure.with_preferences({})
    assert seen["whose"] == "della finestra"
    assert (window.stayed, window.navigated, window.drawn) == (stayed, True, drawn)
    assert window.launched.code == code
    assert len(window.lines) == 1
    assert (
        measure.printed_by(window.lines[0], window.tree)
        == "chrome.exe, tipo il processo principale"
    )
    assert window.closed is not None and window.closed.remaining == ()
    renderer, root = seen["pid"] + 100_000, seen["pid"]
    expected = [renderer] if how == "esce" else [renderer, root]
    assert actor.done == [("terminate", pid) for pid in expected]
    assert measure.window_verdict(window)[:2] == ("RIAPRE", True)


def test_what_the_closings_of_d_leave_is_said_by_the_step_it_happened_in(tmp_path: Path) -> None:
    fake = with_uv(FakePc(unsaid={"window_alone": ["la finestra del login — chrome.exe: x"]}))
    report = measured(tmp_path, fake, "D")

    said = report.text.index("la finestra del login — chrome.exe: x")
    assert report.text.index("passo 2: D1") < said < report.text.index("passo 3: D2")


@machines.needs(machines.POSIX, why="Windows builds the job: there «vai» goes on to the browser")
def test_after_go_the_fake_node_says_what_broke_as_one_line(
    tmp_path: Path, script_may: Any
) -> None:
    """Decision 245 (d): after «vai» the fake node makes the job — on a system without Windows
    ``Windows`` is not built, and the node says why as its second line, which the script reads."""
    measure = script()
    script_may.launch(sys.executable, "-c", measure.HOLDER, str(SCRIPT), why=FAKE_NODE)
    asked = {"folder": str(tmp_path / "profilo"), "options": {}, "url": "http://127.0.0.1:9/"}
    log = tmp_path / "nodo-stderr.txt"
    child, said = measure.holder_started(asked, log)
    try:
        assert isinstance(said, dict), said
        went = measure.holder_went(child, log)
    finally:
        child.wait(60)
    assert isinstance(went, str)
    assert went.startswith(
        "il nodo finto non dice il suo driver: AttributeError: module 'ctypes' has no attribute "
        "'WinDLL'"
    ), went
    assert child.returncode == 1


# --- part E (decision 270): the installed Chrome, with a folder of ELA's ------------------------

E_ROWS: Final = (
    "E0",
    "E1 la finestra",
    "E2 con il profilo",
    "E2 senza account",
    "E3 chi la tiene",
    "E3 un secondo lancio",
    "E3 la finestra",
    "E4 nel job",
    "E4 appeso, il job chiuso",
    "E4 chi tiene il job muore",
    "E5 il Chrome di Tommaso",
    "E6 il tempo",
)


def with_chrome(fake: FakePc) -> FakePc:
    """A fake PC as part E finds the real one: the installed Chrome at ``%ProgramFiles%``, signed
    by Google (A:31, A:59)."""
    fake.program_chrome = True
    return fake


def test_a_pc_where_everything_holds_gives_every_row_of_e_its_passato(tmp_path: Path) -> None:
    fake = with_chrome(FakePc())
    report = measured(tmp_path, fake, "E")

    assert {row: report.rows[row].word for row in E_ROWS} == dict.fromkeys(E_ROWS, "PASSATO")
    assert report.code == 0, report.text
    chrome = fake.program_files_chrome()
    launched = [one for one in fake.browsers if one[0] != "foreign_chrome"]
    assert [one[0] for one in launched] == [
        "window_alone",
        "window_alone",
        "sandboxed",
        "sandboxed",
        "held",
        "window_first",
        "in_a_job",
        "hung",
        "hung",
        "s1_together",
        *["timed"] * 10,
    ]
    assert all(chrome in one for one in launched), "every launch of E is the Chrome of E0"
    assert [one[0] for one in fake.browsers].count("foreign_chrome") == 2
    assert "E0 — il Chrome di E è quello di %ProgramFiles%: 158.0.8127.107" in report.text
    assert "il periodo proposto, 1 s, regge" in report.text
    never_in(report.text, fake)


def test_e0_without_the_chrome_of_program_files_launches_nothing_even_with_another(
    tmp_path: Path,
) -> None:
    """E0: only the Chrome of ``%ProgramFiles%`` is launched — one under ``%LOCALAPPDATA%``, which
    the user can write, is said and not used; without it nothing of E is launched."""
    fake = FakePc(installed_chrome=True)
    report = measured(tmp_path, fake, "E")

    assert report.rows["E0"].word == "SALTATO"
    assert "il Chrome di %ProgramFiles% non c'è" in report.text
    assert all(report.rows[row].word == "SALTATO" for row in E_ROWS)
    assert [one[0] for one in fake.browsers] == []
    assert fake.chrome() in fake.asked
    assert "- S1 sul PC: non comincia — E0 (SALTATO)" in report.text


@pytest.mark.parametrize(
    ("signature", "said"),
    [
        (("NotSigned", ""), "Status NotSigned"),
        (("Valid", "CN=Altro, O=Un'altra azienda, C=US"), "O=Un'altra azienda"),
    ],
)
def test_e0_launches_no_chrome_that_google_did_not_sign(
    tmp_path: Path, signature: tuple[str, str], said: str
) -> None:
    fake = with_chrome(FakePc(program_signature=signature))
    report = measured(tmp_path, fake, "E")

    assert report.rows["E0"].word == "SALTATO"
    assert "non lanciato" in report.text
    assert said in report.text
    assert [one[0] for one in fake.browsers] == []


def test_e0_reopens_without_stopping_when_the_driver_changed(tmp_path: Path) -> None:
    fake = with_chrome(FakePc(shas={"node.exe": "ef" * 32}))
    report = measured(tmp_path, fake, "E")

    assert report.rows["E0"] == verdict("RIAPRE")
    assert report.rows["E2 senza account"].word == "PASSATO"


def test_e1_launches_the_window_twice_with_the_closed_environment_then_with_windows_s(
    tmp_path: Path,
) -> None:
    """E1 (decision 270): two steps, the poorer first — the closed environment, then the same with
    the variables libuv adds through the driver (decision 266 (c)), from the script's environment:
    those this PC has, never ``PATH``, which the closed environment has, empty."""
    fake = with_chrome(FakePc())
    fake.environ.update({"USERPROFILE": "C:\\Users\\x", "WINDIR": "C:\\Windows", "PATH": "C:\\p"})
    report = measured(tmp_path, fake, "E")

    steps = [one for one in fake.browsers if one[0] == "window_alone"]
    assert [one[3] for one in steps][0] == {}
    second = steps[1][3]
    assert second == {
        "SystemRoot": "C:\\Windows",
        "TEMP": fake.environ["TEMP"],
        "USERPROFILE": "C:\\Users\\x",
        "WINDIR": "C:\\Windows",
    }
    assert all(one[4] for one in steps), "E1 reads the title and who holds lockfile"
    assert steps[0][2] != steps[1][2], "each step on a folder of its own"
    assert (
        f"il titolo della finestra, per il sistema: {script().TITLE} - Google Chrome" in report.text
    )
    assert "chi tiene lockfile mentre è su, per il Restart Manager: Google Chrome ×1" in report.text


def test_the_list_of_e1_is_the_list_of_libuv() -> None:
    """``deps/uv/src/win/process.c:50-61`` of node v24.21.0, as the SPEC quotes it."""
    assert script().LIBUV_REQUIRED == (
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


@pytest.mark.parametrize(
    ("first", "second", "word", "text"),
    [
        ({}, {}, "PASSATO", "(i)"),
        ({"drawn": False}, {}, "PASSATO", "(ii) solo"),
        ({"drawn": False}, {"lines": (SAID_LINE,)}, "RIAPRE", "nessun gradino"),
        ({}, {"closed": ("remaining",)}, "FALLITO", "lascia dei vivi"),
        ({"unread": "x", "tree": ()}, {"unread": "y", "tree": ()}, "SALTATO", "non si legge"),
    ],
)
def test_e1_passes_on_one_step_at_least_and_says_which(
    tmp_path: Path, first: dict[str, Any], second: dict[str, Any], word: str, text: str
) -> None:
    measure = script()

    def built(change: dict[str, Any]) -> Any:
        if change.get("closed") == ("remaining",):
            change = {**change, "closed": measure.Killed(remaining=((31, "chrome.exe"),))}
        return a_window(**change)

    fake = with_chrome(FakePc(e_windows={"chiuso": built(first), "windows": built(second)}))
    report = measured(tmp_path, fake, "E")

    found = report.rows["E1 la finestra"]
    assert found.word == word, report.text
    assert found.stops is (word == "RIAPRE")
    line = next(one for one in report.text.splitlines() if "E1 la finestra —" in one and "]" in one)
    assert text in line, line
    if word == "RIAPRE":
        assert "ferma la finestra del login e S2" in line
        assert "- S2 sul PC: non comincia — E1 la finestra (RIAPRE, ferma)" in report.text
    if text == "(ii) solo":
        assert "SYSTEMROOT" in line


@pytest.mark.parametrize(("sub", "stopping"), [("profilo", "S2 sul PC"), ("senza", "S1 sul PC")])
def test_e2_reopens_and_stops_its_stratum_for_a_renderer_not_closed_or_the_sentence(
    tmp_path: Path, sub: str, stopping: str
) -> None:
    measure = script()
    row = "E2 con il profilo" if sub == "profilo" else "E2 senza account"
    fake = with_chrome(FakePc(e_sandboxes={sub: a_sandbox(renderer=a_token(0x2000, False))}))
    report = measured(tmp_path, fake, "E")
    assert report.rows[row] == verdict("RIAPRE", True)
    assert f"ferma {stopping}" in report.text

    line = f"[pid=11][err] [11:20:1208/100000.000:ERROR:x.cc(1)] {measure.SANDBOX_SAID} x"
    fake = with_chrome(FakePc(e_sandboxes={sub: a_sandbox(log=(line,))}))
    (tmp_path / "frase").mkdir()
    report = measured(tmp_path / "frase", fake, "E")
    assert report.rows[row] == verdict("RIAPRE", True)


def test_e2_launches_on_the_path_with_the_sandbox_and_says_the_command_line(tmp_path: Path) -> None:
    measure = script()
    launching = "[pid=N] <launching> C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe --x"
    sandbox = measure.Sandboxed(
        measure.Attempt(measure.TITLE),
        a_sandbox().tree,
        a_sandbox().page,
        a_sandbox().log,
        command=launching,
    )
    fake = with_chrome(FakePc(e_sandboxes={"profilo": sandbox}))
    report = measured(tmp_path, fake, "E")

    calls = [one for one in fake.browsers if one[0] == "sandboxed"]
    assert [(one[3], one[4], one[5]) for one in calls] == [
        (False, fake.program_files_chrome(), False),
        (False, fake.program_files_chrome(), True),
    ]
    assert "la riga di comando del browser, com'è partita: [pid=N] <launching> C:\\Program" in (
        report.text
    )
    assert "per percorso, non per channel" in report.text


@pytest.mark.parametrize(
    ("readings", "e2", "word"),
    [
        ([True, True], None, "PASSATO"),
        ([True, False], None, "SALTATO"),
        ([False, False], None, "SALTATO"),
        ([True, True], "RIAPRE", "RIAPRE"),
    ],
)
def test_e5_says_only_yes_or_no_and_reads_e1_and_e2(
    tmp_path: Path, readings: list[bool], e2: str | None, word: str
) -> None:
    sandboxes = {"senza": a_sandbox(renderer=a_token(0x2000, False))} if e2 else {}
    fake = with_chrome(FakePc(foreign=list(readings), e_sandboxes=sandboxes))
    report = measured(tmp_path, fake, "E")

    assert report.rows["E5 il Chrome di Tommaso"].word == word
    assert report.rows["E5 il Chrome di Tommaso"].stops is False
    assert "un chrome.exe che non è dello script, prima di E1: sì" in report.text or not readings[0]


def test_e5_with_the_processes_unread_is_skipped(tmp_path: Path) -> None:
    fake = with_chrome(FakePc(foreign=[script().Failure("uscita 1"), True]))
    report = measured(tmp_path, fake, "E")
    assert report.rows["E5 il Chrome di Tommaso"].word == "SALTATO"


@pytest.mark.parametrize(
    ("without", "with_profile", "word", "said"),
    [
        ([3.0, 2.5, 4.0, 2.2, 3.1], [5.0] * 5, "PASSATO", "il periodo proposto, 1 s, regge"),
        ([3.0, 1.5, 4.0, 2.2, 3.1], [5.0] * 5, "RIAPRE", "il periodo scende a 0.7 s"),
        ([3.0] * 5, [1.97] + [5.0] * 4, "RIAPRE", "il periodo scende a 0.9 s"),
        ([3.0] * 4, [5.0] * 5, "SALTATO", "meno di cinque tempi"),
    ],
)
def test_e6_takes_the_period_from_half_the_shortest_time(
    tmp_path: Path, without: list[float], with_profile: list[float], word: str, said: str
) -> None:
    measure = script()
    times: dict[bool, list[Any]] = {False: list(without), True: list(with_profile)}
    if len(without) < 5:
        times[False].append(measure.Failure("TimeoutError: la pagina non è arrivata"))
    fake = with_chrome(FakePc(timings=times))
    report = measured(tmp_path, fake, "E")

    assert report.rows["E6 il tempo"] == verdict(word)
    assert said in report.text
    calls = [one for one in fake.browsers if one[0] == "timed"]
    assert len({one[1] for one in calls}) == 10, "each opening asks a page of its own"
    assert len({one[2] for one in calls if one[4]}) == 1, "the profile: the same folder each time"


def test_e3_and_e4_are_c3_and_c4_with_the_installed_chrome(tmp_path: Path) -> None:
    killed = script().Killed(((10, "node.exe"), (11, "chrome.exe")), 1, ((11, "chrome.exe"),))
    fake = with_chrome(FakePc(killings={"job": killed}, holding=a_hold(holders=())))
    report = measured(tmp_path, fake, "E")
    chrome = fake.program_files_chrome()

    assert report.rows["E3 chi la tiene"] == verdict("RIAPRE")
    assert report.rows["E4 appeso, il job chiuso"] == verdict("RIAPRE")
    held = next(one for one in fake.browsers if one[0] == "held")
    assert (held[3], held[4]) == (chrome, True)
    assert [one[3] for one in fake.browsers if one[0] == "hung"] == ["job", "holder"]
    assert all(one[4] == chrome for one in fake.browsers if one[0] == "hung")
    assert [one[3] for one in fake.browsers if one[0] == "in_a_job"] == [chrome]


def test_the_strata_of_e_read_s1_and_s2_on_the_pc(tmp_path: Path) -> None:
    fake = with_chrome(FakePc(e_sandboxes={"profilo": a_sandbox(renderer=a_token(0x2000, False))}))
    report = measured(tmp_path, fake, "E")

    assert "- S1 sul PC: si legge con il file dell'altra parte — A1, con il file A" in report.text
    assert "- S2 sul PC: non comincia — E2 con il profilo (RIAPRE, ferma)" in report.text
    assert "- la fermata: il periodo da E6 — 1 s" in report.text


def test_the_dry_run_of_part_e_reads_e0_and_launches_nothing(tmp_path: Path) -> None:
    fake = with_chrome(FakePc())
    code, text = dry(tmp_path, fake, "E")

    assert code == 0, text
    assert [one[0] for one in fake.browsers] == []
    assert "E0 — il Chrome di E è quello di %ProgramFiles%" in text
    assert "a secco: nessun browser lanciato, nessuna finestra, nessun job" in text
    never_in(text, fake)


STARTERS: Final = frozenset(
    {
        "Popen",
        "launch",
        "launch_persistent_context",
        "create_subprocess_exec",
        "create_subprocess_shell",
        "subprocess_exec",
        "subprocess_shell",
        "startfile",
        "CreateProcessW",
        "ShellExecuteW",
    }
)
"""Every way a Python program starts another one: what the closed world of the script's launches
looks for — the list of the product's test (decision 267 (b); the S1 adversary of the third part,
4)."""
SUBPROCESS_STARTERS: Final = frozenset({"run", "call", "check_call", "check_output"})
OS_STARTERS: Final = frozenset(
    {
        "system",
        "startfile",
        "spawnv",
        "spawnve",
        "spawnl",
        "execv",
        "execve",
        "execl",
        "posix_spawn",
    }
)
"""Of ``os``, by its owner — ``system`` alone is also ``platform.system()`` and the machine's."""


def test_every_launch_in_the_script_is_known_and_has_a_folder_of_its_own() -> None:
    """Decision 267 (b), at closed world: every call of the script that starts a program —
    ``subprocess.Popen``, ``launch`` and ``launch_persistent_context`` —, with the function it is
    in. A new one makes this red: then its folder is said here, with the reason it is the
    script's (or the program is not a browser)."""
    import ast

    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    found: list[tuple[str, str]] = []

    def visit(node: ast.AST, where: str) -> None:
        for child in ast.iter_child_nodes(node):
            named = isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
            here = f"{where}.{child.name}".lstrip(".") if named else where  # type: ignore[attr-defined]
            if isinstance(child, ast.Call):
                func = child.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                owner = getattr(getattr(func, "value", None), "id", "")
                if (
                    name in STARTERS
                    or (owner == "subprocess" and name in SUBPROCESS_STARTERS)
                    or (owner == "os" and name in OS_STARTERS)
                ):
                    found.append((here, name))
            visit(child, here)

    visit(tree, "")
    known = [(where, how) for where, how, _ in script().LAUNCHES]
    assert sorted(found) == sorted(known), (
        "a launch the closed list does not know: say its folder in LAUNCHES"
    )
    assert all(why for _, _, why in script().LAUNCHES)


def test_a_window_of_the_installed_chrome_without_a_folder_of_the_script_is_refused(
    tmp_path: Path,
) -> None:
    measure = script()
    profiles = tmp_path / "ela-misura-m1311-x" / "profili"
    profiles.mkdir(parents=True)
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    argv = measure.window_argv(chrome, profiles / "e1-chiuso", "http://127.0.0.1:1/e1")
    assert argv[1] == f"--user-data-dir={profiles / 'e1-chiuso'}"
    with pytest.raises(measure.FenceBroken):
        measure.window_argv(chrome, tmp_path / "altrove", "http://127.0.0.1:1/e1")


def test_the_options_of_e_carry_the_path_the_sandbox_and_the_empty_path() -> None:
    measure = script()
    pc = measure.Pc()
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    profile = pc._profile_options(Path("/x"), window=False, whole=False, chrome=chrome)
    empty = pc._empty_options(chrome)
    for options in (profile, empty):
        assert options["executable_path"] == str(chrome)
        assert options["chromium_sandbox"] is True
        assert options["env"]["PATH"] == ""
        assert "ignore_default_args" not in options
        assert "channel" not in options
    assert pc._profile_options(Path("/x"), window=False, whole=False)["env"]["PATH"] != ""


def test_a_foreign_chrome_is_one_outside_the_script_s_tree(monkeypatch: pytest.MonkeyPatch) -> None:
    measure = script()
    pc = measure.Pc()
    monkeypatch.setattr(pc, "pid", lambda: 10)
    mine = a_table(
        (10, 1, "python.exe", 100), (11, 10, "chrome.exe", 110), (5, 1, "explorer.exe", 1)
    )
    monkeypatch.setattr(pc, "processes", lambda: dict(mine))
    assert pc.foreign_chrome() is False
    theirs = {**mine, 20: script().Proc(5, "CHROME.EXE", 50)}
    monkeypatch.setattr(pc, "processes", lambda: dict(theirs))
    assert pc.foreign_chrome() is True
    monkeypatch.setattr(pc, "processes", lambda: script().Failure("uscita 1"))
    assert isinstance(pc.foreign_chrome(), script().Failure)


@pytest.mark.parametrize("sub", ["profilo", "senza"])
def test_e2_reopens_when_the_browser_of_the_pc_does_not_read(tmp_path: Path, sub: str) -> None:
    """E2: in C1 a browser that did not read was SALTATO; here the browser of the PC that does not
    read stops its stratum — before any SALTATO."""
    row = "E2 con il profilo" if sub == "profilo" else "E2 senza account"
    fake = with_chrome(FakePc(e_sandboxes={sub: a_sandbox(read=False)}))
    report = measured(tmp_path, fake, "E")
    assert report.rows[row] == verdict("RIAPRE", True)
    assert "il browser non legge" in report.text


def test_the_temporary_of_a_driver_of_e_is_a_folder_of_the_script(tmp_path: Path) -> None:
    import os

    measure = script()
    before = (os.environ.get("TEMP"), os.environ.get("TMP"))
    with measure.temporary_in(tmp_path):
        assert (os.environ["TEMP"], os.environ["TMP"]) == (str(tmp_path), str(tmp_path))
    assert (os.environ.get("TEMP"), os.environ.get("TMP")) == before
    with measure.temporary_in(None):
        assert (os.environ.get("TEMP"), os.environ.get("TMP")) == before
    beside = measure._temporary_beside(tmp_path / "e2-senza")
    assert beside == tmp_path / "e2-senza-tmp" and beside.is_dir()


def test_the_command_line_of_e2_writes_the_script_s_folders_by_name(tmp_path: Path) -> None:
    measure = script()
    folder = tmp_path / "profili" / "e2-profilo"
    log = tmp_path / "registro.txt"
    log.write_text(
        "pw:browser niente\n"
        f"pw:browser <launching> C:\\Chrome\\chrome.exe --user-data-dir={folder} --x\n"
        "pw:browser <launching> un altro\n",
        encoding="utf-8",
    )
    said = measure.launching(log, {folder: "<cartella>"})
    assert said == "pw:browser <launching> C:\\Chrome\\chrome.exe --user-data-dir=<cartella> --x"
    assert measure.launching(tmp_path / "non-c-e.txt", {}) == ""


@machines.needs(machines.POSIX, why="the fake browser is a script with a #! line")
def test_the_window_of_e1_asks_its_own_page_with_the_variables_and_reads_title_and_holder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The body of ``Pc.window_alone`` for E1, on a POSIX system: the page of its own folder, the
    variables of the second step in its environment with the empty ``PATH``, and — ``look`` — the
    title and who holds ``lockfile``, read while it is up."""
    measure = script()
    cft = tmp_path / "chrome.exe"
    cft.write_text(f"#!{sys.executable}\n{A_FAKE_WINDOW}", encoding="utf-8")
    cft.chmod(0o755)
    folder = tmp_path / "ela-misura-m1311-test" / "profili" / "e1-windows"
    folder.mkdir(parents=True)
    (folder / "resta").touch()
    pc = measure.Pc()
    monkeypatch.setattr(measure, "SETTLE_SECONDS", 0.0)
    monkeypatch.setattr(measure, "GONE_SECONDS", 0.0)
    monkeypatch.setattr(measure, "WINDOW_SECONDS", 3.0)
    actor = Handles({})
    pc._win = actor

    def the_tree(pid: int, whose: str) -> Any:
        actor.now.update(a_table((pid, 1, "chrome.exe", 300)))
        return (measure.Seen(pid, "chrome.exe", token=a_token(0x2000, False), birth=300),), ()

    monkeypatch.setattr(pc, "_seen", the_tree)
    monkeypatch.setattr(pc, "processes", lambda: dict(actor.now))
    pages = measure.Pages()
    try:
        window = pc.window_alone(cft, folder, pages, extra={"SYSTEMROOT": "C:\\W"}, look=True)
    finally:
        pages.close()

    asked = __import__("json").loads((folder / "chiesto.json").read_text(encoding="utf-8"))
    assert asked["argv"][-1] == pages.url("/e1-e1-windows")
    assert asked["argv"][-2] == "--disable-breakpad"
    assert (asked["path"], asked["root"]) == ("", "C:\\W")
    assert window.drawn and "/e1-e1-windows/disegnata" in pages.requests
    assert window.title == (f"{measure.TITLE} - Google Chrome",)
    assert window.holders == ((7, "Google Chrome"),)


# --- part E, the three rows of decision 288 ---------------------------------------------------


def a_first_window(**change: Any) -> Any:
    """E3 la finestra prima as a PC where Chrome keeps the folder to the window would give it."""
    measure = script()
    first: dict[str, Any] = {
        "launched": measure.Launched(True, None, ""),
        "pid": 30,
        "drawn": True,
        "holders_before": ((30, "Google Chrome"),),
        "second": measure.Attempt(None, "TargetClosedError", "Target page, context or browser"),
        "seconds": 0.8,
        "alive_after": True,
        "holders_after": ((30, "Google Chrome"),),
        "closed": measure.Killed(((30, "chrome.exe"),)),
    }
    first.update(change)
    return measure.WindowFirst(**first)


def all_together(**change: Any) -> Any:
    """E7 as a PC where S1's configuration holds would give it."""
    measure = script()
    together: dict[str, Any] = {
        "attempt": measure.Attempt(measure.TITLE),
        "members": (("node.exe", True), ("chrome.exe", True), ("chrome.exe", True)),
        "tree": (
            measure.Seen(10, "node.exe", birth=100),
            measure.Seen(11, "chrome.exe", token=a_token(0x2000, False), birth=110),
            measure.Seen(12, "chrome.exe", "renderer", token=a_token(), birth=120),
        ),
        "killed": measure.Killed(((10, "node.exe"), (11, "chrome.exe"), (12, "chrome.exe"))),
        "temporary": ("playwright_chromiumdev_profile-x",),
        "removed": True,
        "launched": True,
    }
    together.update(change)
    return measure.Together(**together)


def test_e2_with_the_profile_runs_on_the_folder_the_window_of_e1_used(tmp_path: Path) -> None:
    """Decision 286: E2 «con il profilo» on the folder of E1's step (i), after its close."""
    fake = with_chrome(FakePc())
    report = measured(tmp_path, fake, "E")

    windows = [one for one in fake.browsers if one[0] == "window_alone"]
    profile = next(one for one in fake.browsers if one[0] == "sandboxed" and not one[5])
    assert profile[2] == windows[0][2]
    assert "sulla cartella di E1 (i)" in report.text


def test_e2_with_the_profile_takes_a_new_folder_when_e1_did_not_start(tmp_path: Path) -> None:
    measure = script()
    blocked = a_window(launched=measure.Launched(False, error=4551, sentence="bloccato"))
    fake = with_chrome(FakePc(e_windows={"chiuso": blocked}))
    report = measured(tmp_path, fake, "E")

    windows = [one for one in fake.browsers if one[0] == "window_alone"]
    profile = next(one for one in fake.browsers if one[0] == "sandboxed" and not one[5])
    assert profile[2] != windows[0][2]
    assert "una cartella nuova: il gradino (i) di E1 non è partito" in report.text


@pytest.mark.parametrize(
    ("change", "word", "text"),
    [
        ({}, "PASSATO", "Chrome rifiuta da sé un secondo lancio"),
        ({"second": ("reads",)}, "RIAPRE", "il lancio attraverso il driver legge"),
        ({"alive_after": False}, "RIAPRE", "la finestra è uscita"),
        ({"holders_after": ((31, "Google Chrome"),)}, "RIAPRE", "chi tiene lockfile è cambiato"),
        ({"launched": ("blocked",)}, "SALTATO", "la finestra non parte"),
        (
            {"second": None, "launched": ("exited",)},
            "SALTATO",
            "la finestra è uscita prima del lancio",
        ),
        ({"closed": ("remaining",)}, "FALLITO", "la chiusura dello script lascia dei vivi"),
        ({"closed": ("remaining",), "second": ("reads",)}, "FALLITO", "lascia dei vivi"),
        ({"closed": ("unread",), "second": ("reads",)}, "FALLITO", "non si verifica"),
        ({"drawn": False, "second": None}, "SALTATO", "la pagina non è disegnata"),
        (
            {"launched": ("exited",), "drawn": False, "second": None},
            "SALTATO",
            "la finestra è uscita prima del lancio",
        ),
        ({"holders_before": ("unread",)}, "SALTATO", "chi tiene lockfile non si legge"),
        ({"holders_after": ("unread",)}, "SALTATO", "chi tiene lockfile non si legge"),
        ({"holders_before": (), "holders_after": ()}, "SALTATO", "la finestra non tiene lockfile"),
        (
            {"holders_before": ("unread",), "second": ("reads",)},
            "RIAPRE",
            "il lancio attraverso il driver legge",
        ),
    ],
)
def test_e3_the_window_first_has_the_rule_written_before_the_numbers(
    tmp_path: Path, change: dict[str, Any], word: str, text: str
) -> None:
    measure = script()
    built: dict[str, Any] = {}
    for key, value in change.items():
        if key == "second" and value == ("reads",):
            built[key] = measure.Attempt(measure.TITLE)
        elif key == "launched" and value == ("exited",):
            built[key] = measure.Launched(True, 21)
        elif key == "launched":
            built[key] = measure.Launched(False, error=4551, sentence="bloccato")
        elif key.startswith("holders") and value == ("unread",):
            built[key] = measure.Failure("RmGetList: errore 5")
        elif key == "closed" and value == ("unread",):
            built[key] = measure.Killed(unread_final="Process32FirstW: errore 5")
        elif key == "closed":
            built[key] = measure.Killed(remaining=((30, "chrome.exe"),))
        else:
            built[key] = value
    fake = with_chrome(FakePc(first_window=a_first_window(**built)))
    report = measured(tmp_path, fake, "E")

    assert report.rows["E3 la finestra prima"] == verdict(word)
    line = next(
        one for one in report.text.splitlines() if "E3 la finestra prima —" in one and "]" in one
    )
    assert text in line, line
    calls = [one for one in fake.browsers if one[0] == "window_first"]
    assert len(calls) == 1 and calls[0][1] == fake.program_files_chrome()


def not_drawn() -> Any:
    """A step of E1 as step (i) went on the PC of 2026-12-10 (E:22–:23, :37): up, nothing asked."""
    return a_window(navigated=False, drawn=False)


def test_e3_the_window_first_launches_with_the_step_of_e1_that_passed(tmp_path: Path) -> None:
    """Decision 300 (d): «E3 la finestra prima» launches with the environment of the step of E1
    that passed — on the PC of 2026-12-10 step (ii) only (E:37, :59) —, never with step (i)'s
    because it comes first: at ``248e0d0`` it did, and the window did not draw (E:275, :277)."""
    fake = with_chrome(FakePc(e_windows={"chiuso": not_drawn()}))
    report = measured(tmp_path, fake, "E")

    windows = [one for one in fake.browsers if one[0] == "window_alone"]
    first = next(one for one in fake.browsers if one[0] == "window_first")
    assert windows[1][3] and first[3] == windows[1][3]
    assert "E3 la finestra prima — l'ambiente: quello del gradino (ii) di E1" in report.text


def test_e3_the_window_first_launches_with_step_i_when_step_i_passed(tmp_path: Path) -> None:
    fake = with_chrome(FakePc())
    report = measured(tmp_path, fake, "E")

    first = next(one for one in fake.browsers if one[0] == "window_first")
    assert first[3] == {}
    assert "E3 la finestra prima — l'ambiente: quello del gradino (i) di E1" in report.text


def test_e3_the_window_first_is_skipped_when_no_step_of_e1_passed(tmp_path: Path) -> None:
    fake = with_chrome(FakePc(e_windows={"chiuso": not_drawn(), "windows": not_drawn()}))
    report = measured(tmp_path, fake, "E")

    assert not [one for one in fake.browsers if one[0] == "window_first"]
    assert report.rows["E3 la finestra prima"] == verdict("SALTATO")
    line = next(
        one for one in report.text.splitlines() if "E3 la finestra prima —" in one and "]" in one
    )
    assert "nessun gradino di E1 è passato" in line, line


def test_e3_the_window_first_says_not_read_of_the_holders_it_did_not_read(tmp_path: Path) -> None:
    """Decision 300 (d): with the page not drawn the script does not ask the Restart Manager, and
    «chi tiene lockfile prima: nessuno» (E:275) was the empty value of its structure, not a
    reading."""
    measure = script()
    assert measure.WindowFirst(measure.Launched(True, None)).holders_before is None
    assert measure.WindowFirst(measure.Launched(True, None)).holders_after is None
    fake = with_chrome(
        FakePc(first_window=measure.WindowFirst(measure.Launched(True, None), pid=30))
    )
    report = measured(tmp_path, fake, "E")

    said = "E3 la finestra prima — la pagina disegnata: no; chi tiene lockfile prima: non letto"
    assert said in report.text
    assert report.rows["E3 la finestra prima"] == verdict("SALTATO")


def test_e3_the_window_first_says_not_read_in_its_verdict_for_holders_it_never_read() -> None:
    """Decision 300 (d): holders that were never read — ``None``, not a refusal of the Restart
    Manager — make the row SALTATO, and its sentence says «non letto»."""
    measure = script()
    for which in ("holders_before", "holders_after"):
        word, stops, text = measure.first_verdict(a_first_window(**{which: None}))
        assert (word, stops) == ("SALTATO", False)
        assert text == "chi tiene lockfile non si legge — non letto", text


def test_the_body_of_window_first_launches_with_the_variables_it_is_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The body of ``Pc.window_first`` up to its launch (decision 300 (d)): the closed environment
    with the empty ``PATH``, and the variables of the step of E1 that passed. ``Popen`` is a fake
    that refuses, so nothing is launched and the body ends at its first refusal."""
    measure = script()
    folder = tmp_path / "ela-misura-m1311-test" / "profili" / "e3-finestra-prima"
    folder.mkdir(parents=True)
    seen: dict[str, Any] = {}

    def refused(argv: Sequence[str], **kwargs: Any) -> Any:
        seen.update(kwargs, argv=list(argv))
        raise OSError(5, "negato")

    monkeypatch.setattr(measure.subprocess, "Popen", refused)
    pc = measure.Pc()
    pc._win = Handles({})
    pages = measure.Pages()
    try:
        first = pc.window_first(tmp_path / "chrome.exe", folder, pages, {"SYSTEMROOT": "C:\\W"})
    finally:
        pages.close()

    assert (seen["env"]["PATH"], seen["env"]["SYSTEMROOT"]) == ("", "C:\\W")
    assert seen["argv"][-2] == "--disable-breakpad"
    assert not first.launched.started and first.launched.error == 5


@pytest.mark.parametrize(
    ("change", "word", "stops", "text"),
    [
        ({}, "PASSATO", False, "la configurazione di S1 regge"),
        ({"attempt": ("fails",)}, "RIAPRE", True, "il browser non legge"),
        ({"members": (("node.exe", True), ("chrome.exe", False))}, "RIAPRE", True, "fuori dal job"),
        ({"tree": ("open",)}, "RIAPRE", True, "non chiusi per il sistema"),
        ({"killed": ("left",)}, "RIAPRE", True, "vivi dopo la chiusura del job"),
        ({"removed": False}, "RIAPRE", False, "la cartella temporanea non si toglie"),
        (
            {"refused": "AssignProcessToJobObject: errore 5"},
            "SALTATO",
            False,
            "il driver non vi entra",
        ),
        (
            {
                "attempt": ("none",),
                "refused": "il processo del driver non si legge",
                "launched": False,
            },
            "SALTATO",
            False,
            "il driver non vi entra",
        ),
        (
            {"attempt": ("fails",), "launched": False, "members": (), "tree": (), "killed": None},
            "SALTATO",
            False,
            "il browser non è stato lanciato",
        ),
        (
            {"error": "Process32FirstW: errore 5", "members": (), "tree": (), "killed": None},
            "SALTATO",
            False,
            "la pulizia è la chiusura del job, non verificata",
        ),
        (
            {
                "attempt": ("fails",),
                "error": "Process32FirstW: errore 5",
                "members": (),
                "tree": (),
            },
            "RIAPRE",
            True,
            "la pulizia è la chiusura del job, non verificata",
        ),
        (
            {"members": (("node.exe", True), ("chrome.exe", "unread"))},
            "SALTATO",
            False,
            "se è nel job",
        ),
        ({"killed": ("remaining",)}, "FALLITO", False, "la pulizia dello script lascia dei vivi"),
        ({"killed": ("remaining",), "attempt": ("fails",)}, "FALLITO", False, "lascia dei vivi"),
    ],
)
def test_e7_s1_all_together_has_the_rule_written_before_the_numbers(
    tmp_path: Path, change: dict[str, Any], word: str, stops: bool, text: str
) -> None:
    measure = script()
    built: dict[str, Any] = {}
    for key, value in change.items():
        if key == "attempt" and value == ("none",):
            built[key] = measure.Attempt(None)
        elif key == "attempt":
            built[key] = measure.Attempt(None, "Error", "no")
        elif key == "members":
            built[key] = tuple(
                (name, measure.Failure("IsProcessInJob: errore 5") if there == "unread" else there)
                for name, there in value
            )
        elif key == "killed" and value is None:
            built[key] = None
        elif key == "tree" and value == ("open",):
            built[key] = (measure.Seen(12, "chrome.exe", "renderer", token=a_token(0x2000, False)),)
        elif key == "killed" and value == ("left",):
            built[key] = measure.Killed(((12, "chrome.exe"),), left=((12, "chrome.exe"),))
        elif key == "killed":
            built[key] = measure.Killed(((12, "chrome.exe"),), remaining=((12, "chrome.exe"),))
        else:
            built[key] = value
    fake = with_chrome(FakePc(together=all_together(**built)))
    report = measured(tmp_path, fake, "E")

    assert report.rows["E7 S1 tutto insieme"] == verdict(word, stops)
    line = next(
        one for one in report.text.splitlines() if "E7 S1 tutto insieme —" in one and "]" in one
    )
    assert text in line, line
    if word == "RIAPRE" and stops:
        assert "ferma S1 sul PC" in line
        assert "- S1 sul PC: non comincia — E7 S1 tutto insieme (RIAPRE, ferma)" in report.text


def test_the_order_of_e_runs_e7_after_e4_and_before_e6(tmp_path: Path) -> None:
    fake = with_chrome(FakePc())
    report = measured(tmp_path, fake, "E")

    order = [one[0] for one in fake.browsers if one[0] not in ("foreign_chrome",)]
    assert order.index("window_first") > order.index("held")
    assert order.index("hung") < order.index("s1_together") < order.index("timed")
    assert report.text.index("E7 S1 tutto insieme") < report.text.index("E6 il tempo")


def test_the_windows_of_e_carry_disable_breakpad_and_d1_s_does_not(tmp_path: Path) -> None:
    """Decision 285: the windows of E carry what the product's window will; D1 stays as it was."""
    measure = script()
    profiles = tmp_path / "ela-misura-m1311-x" / "profili"
    profiles.mkdir(parents=True)
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    with_it = measure.window_argv(chrome, profiles / "e1", "http://127.0.0.1:1/e1", breakpad=True)
    without = measure.window_argv(chrome, profiles / "d1", "http://127.0.0.1:1/d1")
    assert "--disable-breakpad" in with_it and "--disable-breakpad" not in without
    assert with_it[-1] == "http://127.0.0.1:1/e1"


def test_e2_with_the_profile_takes_a_new_folder_when_the_close_of_e1_i_is_not_verified(
    tmp_path: Path,
) -> None:
    """The rule of 286: E2 «con il profilo» on E1 (i)'s folder only after its close is verified."""
    measure = script()
    left = a_window(closed=measure.Killed(((30, "chrome.exe"),), remaining=((30, "chrome.exe"),)))
    fake = with_chrome(FakePc(e_windows={"chiuso": left}))
    report = measured(tmp_path, fake, "E")

    windows = [one for one in fake.browsers if one[0] == "window_alone"]
    profile = next(one for one in fake.browsers if one[0] == "sandboxed" and not one[5])
    assert profile[2] != windows[0][2]
    assert "la chiusura del gradino (i) di E1 non è verificata" in report.text


def test_the_fact_of_e1_names_the_arguments_the_window_really_carries(tmp_path: Path) -> None:
    report = measured(tmp_path, with_chrome(FakePc()), "E")

    line = next(one for one in report.text.splitlines() if "lanciata com'è lanciata" in one)
    assert "--disable-breakpad" in line


def test_part_e_dry_says_every_row_it_does_not_run(tmp_path: Path) -> None:
    report = measured(tmp_path, with_chrome(FakePc()), "E", "--a-secco")

    assert "E1–E7 — a secco" in report.text


# --- part F: the question of the node, measured (answer 341) ------------------------------------


def test_the_dry_run_of_part_f_asks_the_script_s_own_core_and_says_every_why(
    tmp_path: Path,
) -> None:
    """341, a secco: the measure as the node — the step taken, the blocks asked against the
    script's own Core, one question with no answer for each why of the 340, the step closed with
    the form ``stopped`` — and no browser, no load of the Mac, no ELA."""
    fake = FakePc()
    out = tmp_path / "Downloads" / "misura-a-secco-F.txt"
    temporary = tmp_path / "temporanea"
    temporary.mkdir()
    code = script().main(
        ["F", "--a-secco", "--out", str(out)],
        ask=Tommaso(),
        machine=fake,
        temporary=temporary,
        echo=lambda _: None,
        in_process=True,
    )
    text = out.read_text(encoding="utf-8")

    assert code == 0, text
    assert list(temporary.iterdir()) == []
    assert [one[0] for one in fake.browsers] == []
    assert "la misura ha preso lo step" in text
    assert "F2: 10 domande, 7 con una risposta" in text
    assert "(la domanda ha scritto): 7;" in text, (
        "each answer of the script's Core moves the expiry"
    )
    assert "tenuta: 5 domande" in text and "nuova: 5 domande" in text
    assert "in 0 s nessuno ha battuto con questa identità" in text
    assert "timeout, dopo" in text
    assert "status 503, dopo" in text
    assert "transport RemoteProtocolError, dopo" in text
    assert "le 10 più lente, ms:" in text
    assert "l'orologio delle domande: perf_counter" in text
    assert "a secco: nessun carico sul Mac" in text and "a secco: nessun browser" in text
    assert "consegnata la forma stopped: status 200, lo step CANCELLED" in text
    assert "La parte F non decide uno strato" in text
    assert "Quella corsa qui non si può vedere" in text, "368: the file says what F4 does not see"
    for one in script().F_NOT_MEASURED:
        assert one in text
    never_in(text, fake)


@pytest.mark.parametrize(
    ("values", "percent", "said"),
    [
        (list(range(1, 301)), 50, 150),
        (list(range(1, 301)), 95, 285),
        (list(range(1, 301)), 99, 297),
        ([7], 99, 7),
        ([5, 1, 3], 50, 3),
    ],
)
def test_a_percentile_is_a_value_that_was_measured_at_its_nearest_rank(
    values: list[int], percent: float, said: int
) -> None:
    assert script().nearest_rank(values, percent) == said


def test_a_block_says_its_distribution_its_thresholds_and_each_question_without_an_answer(
    tmp_path: Path,
) -> None:
    from ela.ports import FIRST_GESTURE, Unanswered

    module = script()
    report = module.Report(
        tmp_path / "f.txt", lambda _: None, module.Filter(home="", users=(), machines=())
    )
    asked = [module.Question(ms, False) for ms in (100, 500, 600, 1200, 2100)]
    asked.append(
        module.Question(
            2003,
            None,
            Unanswered("timeout", FIRST_GESTURE, 2003),
            "durante il lancio",
            "ReadTimeout ← TimeoutError",
            wrote=True,
        )
    )

    module.questions_said(report, "F9", asked)
    report.close()

    text = (tmp_path / "f.txt").read_text(encoding="utf-8")
    assert "F9: 6 domande, 5 con una risposta" in text
    assert "sopra 500 ms: 4, sopra 1000 ms: 3, sopra 2000 ms: 2" in text, "500 is not above 500"
    assert (
        "senza risposta, la 6ª durante il lancio: timeout, dopo 2003 ms; le cause: "
        "ReadTimeout ← TimeoutError" in text
    )
    assert "le 6 più lente, ms: 2100, 2003, 1200, 600, 500, 100" in text
    assert "è tagliato dal limite della domanda" in text
    assert "la domanda ha scritto): 1" in text
    assert "regola del tre" not in text, "one had no answer"


@pytest.mark.parametrize(("word", "path"), [("legge", "get"), ("corre", "post")])
def test_the_load_on_the_mac_reads_or_runs_the_task_of_the_measure(word: str, path: str) -> None:
    """341 (3): ``legge`` reads ``GET /tasks/<id>``, at the cadence of ``aspetta``; ``corre`` asks
    ``POST /tasks/<id>/run`` — through the client it is given, until its time is over."""
    done: list[tuple[str, str]] = []

    class Api:
        def get(self, route: str) -> Any:
            done.append(("get", route))

        def post(self, route: str, body: Any = None) -> Any:
            done.append(("post", route))

    assert script().load_on_the_mac(word, "t-1", 0.3, Api()) == 0

    assert done and {one[0] for one in done} == {path}
    assert all(route.startswith("/tasks/t-1") for _, route in done)


def dry_f(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answered: Any) -> str:
    """Part F a secco, with the script's Core answering through ``answered`` first."""
    module = script()
    plain = module.FakeCore.answer

    def answer(core: Any, method: str, path: str, body: Any) -> Any:
        return answered(core, method, path, body) or plain(core, method, path, body)

    monkeypatch.setattr(module.FakeCore, "answer", answer)
    out = tmp_path / "Downloads" / "misura-a-secco-F.txt"
    temporary = tmp_path / "temporanea"
    temporary.mkdir()
    module.main(
        ["F", "--a-secco", "--out", str(out)],
        ask=Tommaso(),
        machine=FakePc(),
        temporary=temporary,
        echo=lambda _: None,
        in_process=True,
    )
    return out.read_text(encoding="utf-8")


def test_an_order_of_another_task_is_neither_run_nor_delivered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary of the design, 6: ``POST /nodes/work`` takes the oldest offer of the node,
    whoever's it is — the measure checks the task, and one not its own it leaves to expire."""
    module = script()
    later = "2099-01-01T00:00:00+00:00"

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        if path == "/nodes/work" and not core.ordered:
            core.ordered = True
            return 200, {
                "assignment_id": module.FAKE_WORK,
                "expires_at": later,
                "decision": {"task_id": "11111111-2222-4333-8444-555555555555"},
            }
        return None

    text = dry_f(tmp_path, monkeypatch, answered)

    assert "la misura ha preso lo step di un altro task (11111111)" in text
    assert "consegnata la forma" not in text and "F2:" not in text


def test_the_stop_is_delivered_again_while_the_core_is_busy_and_refused_is_never_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary, 8: a ``409 already_running`` is the Core that has not decided — the stop goes
    again; and the form ``refused`` would write a falsehood in the audit."""
    sent: list[Any] = []

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        if path == "/nodes/work/result":
            sent.append(dict(body))
            if len(sent) == 1:
                return 409, {"error": {"code": "already_running", "message": "busy"}}
        return None

    text = dry_f(tmp_path, monkeypatch, answered)

    assert [one["form"] for one in sent] == ["stopped", "stopped"]
    assert "consegnata la forma stopped: status 200, lo step CANCELLED" in text


# --- part F with everything in: the order, F4's two questions, what ends a block (361, 362) ------


class NodeBrowser:
    """The adapter as F4 uses it, with no process: ``open`` asks, listens and navigates **in the
    order of** ``PlaywrightBrowser._opened``, and the page is really asked of the script's server.
    It has no ``fill`` and no ``click``: a gesture would be an ``AttributeError``."""

    def __init__(self, fate: Callable[[int], Any] = lambda launch: None) -> None:
        self.fate = fate
        self.launches = 0
        self.calls: list[str] = []
        self.pages: list[str] = []
        self.left_open = 0

    def built(self, stopping: asyncio.Event, chrome: Path, folder: Path, killed: Any) -> Any:
        self.launches += 1
        self.stopping, self.killed = stopping, killed
        self.today = self.fate(self.launches)
        self.calls.append("lancio")
        return self

    async def open(self, address: str, allowed: Any, stop: Any, opening: str = "") -> Any:
        import urllib.request

        from ela.ports import NAVIGATION, Opened

        if isinstance(self.today, BaseException):
            raise self.today
        await stop.asked(NAVIGATION)
        stop.listen(NAVIGATION)
        assert allowed(address) and not allowed("http://127.0.0.1:1/") and not stop.is_set()

        def read() -> str:
            with urllib.request.urlopen(address) as answered:  # noqa: S310 — the script's server
                return str(answered.read().decode("utf-8"))

        self.pages.append(await asyncio.to_thread(read))
        self.left_open += 1
        self.calls.append("pagina")
        status = 404 if self.today == "404" else 200
        return Opened(page="p", status=status, address=address, left=None)

    async def appeared(self, page: str, selector: str) -> int:
        assert f'id="{selector.removeprefix("#")}"' in self.pages[-1]
        self.calls.append("elemento")
        return 1

    async def field(self, page: str, selector: str) -> Any:
        from ela.ports import Field

        self.calls.append("campo")
        return Field(type="text", autocomplete="")

    async def close(self, page: str) -> None:
        self.left_open -= 1
        self.calls.append("chiusa")
        if self.today == "ucciso":
            self.killed(("chrome.exe",))

    async def settle(self, grace: Any) -> tuple[str, ...]:
        assert self.stopping.is_set(), "a browser is settled after the stop"
        self.calls.append("finita")
        return ()


@dataclass
class RealF:
    """Part F as on the PC — ``real`` — with the script's Core in this process, no pauses, the
    browser of :class:`NodeBrowser` and few of everything."""

    module: ModuleType
    tmp_path: Path
    browser: NodeBrowser = field(default_factory=NodeBrowser)
    answered: Callable[..., Any] = lambda *_: None
    asked: list[str] = field(default_factory=list)
    on_ask: Callable[[str], None] = lambda _: None
    stops_at_f5: bool = True
    load: bool = True
    launches: int = 4

    def run(self, monkeypatch: pytest.MonkeyPatch) -> str:
        module = self.module
        for name, value in {
            "F_QUESTIONS": 4,
            "F_LOAD_QUESTIONS": 2,
            "F_LAUNCHES": self.launches,
            "F_AFTER_THE_TAKE": 0.0,
            "F_BETWEEN": 0.0,
            "F_TWIN_SECONDS": 0.0,
        }.items():
            monkeypatch.setattr(module, name, value)
        monkeypatch.setattr(module, "the_browser_of_the_node", self.browser.built)
        monkeypatch.setattr(
            module, "installed_chrome", lambda: module.InstalledChrome(Path("C:/chrome.exe"), "153")
        )
        monkeypatch.setattr(module, "power_reading", lambda system: self._power)
        monkeypatch.setattr(module.FakeCore, "UNANSWERED", {})
        plain = module.FakeCore.answer

        def answer(core: Any, method: str, path: str, body: Any) -> Any:
            return self.answered(core, method, path, body) or plain(core, method, path, body)

        monkeypatch.setattr(module.FakeCore, "answer", answer)
        core = module.FakeCore(0.05)
        out = self.tmp_path / "f.txt"

        def screen(line: str) -> None:
            if "ela task cancel" in line and self.stops_at_f5:
                core.stopped = True

        report = module.Report(out, screen, module.Filter(home="", users=(), machines=()))

        def ask(question: str) -> str:
            self.asked.append(question)
            self.on_ask(question)
            return module.FAKE_TASK if "id del task" in question else ""

        root = self.tmp_path / "radice"
        root.mkdir()
        try:
            asyncio.run(
                module._part_f(
                    report,
                    ask,
                    real=True,
                    work=module.Work(root, {}),
                    core=core.url,
                    identity=module.NodeIdentity(module.FAKE_NODE, "s" * 32),
                    fake=core,
                    transport=core.transport(),
                    load=self.load,
                )
            )
        finally:
            report.close()
        self.core = core
        return out.read_text(encoding="utf-8")

    async def _power(self) -> Any:
        return SimpleNamespace(value="BATTERY")


@pytest.fixture
def real_f(tmp_path: Path) -> RealF:
    return RealF(script(), tmp_path)


def test_f4_comes_right_after_f2_and_the_two_loads_last(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """361: F2, F4, then the two blocks that wait for a hand on the Mac, then the end."""
    text = real_f.run(monkeypatch)

    steps = [line for line in text.splitlines() if line.startswith("—— passo")]
    order = [re.search(r": (F\d(?:\.\w)?)", line).group(1) for line in steps]  # type: ignore[union-attr]
    assert order == ["F0", "F1", "F2", "F4", "F3.b", "F3.c", "F5"], text
    assert "F3.b: 2 domande" in text and "F3.c: 2 domande" in text
    assert "lo step è CANCELLED, senza aver agito" in text and "FALLITO" not in text


def test_f4_asks_both_questions_of_a_launch_and_makes_no_gesture(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """362: at the navigation, and before the first gesture with the page loaded and its field
    looked at — in the node's order —; the two are two blocks of the file."""
    text = real_f.run(monkeypatch)

    once = ["lancio", "pagina", "elemento", "campo", "chiusa", "finita"]
    assert real_f.browser.calls == once * 4
    assert real_f.browser.left_open == 0
    assert "F4: 4 lanci; 4 arrivati alla navigazione, 4 al primo gesto" in text
    assert "la pagina dello script chiesta 4 volte; nessun gesto fatto" in text
    assert "F4, alla navigazione: 4 domande, 4 con una risposta" in text
    assert "F4, prima del primo gesto: 4 domande, 4 con una risposta" in text
    assert "in questo regime, al 95 %, il tasso è sotto 75.0%" in text
    assert "fuori dal regime del nodo: 1 domande" in text and "sotto 100.0%" in text
    # Each answer of the script's Core moves the expiry: F4 looks at it, as F2 does.
    second = text.split("F4, prima del primo gesto:")[1].split("——")[0]
    assert "(la domanda ha scritto): 4;" in second
    assert "dall'ultima risposta del Core alla domanda, ms: min" in second


def test_the_question_before_the_gesture_says_that_place(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ela.ports import FIRST_GESTURE, NAVIGATION

    seen: list[Any] = []
    said = real_f.module.questions_said

    def kept(report: Any, block: str, asked: Any) -> None:
        seen.append((block, list(asked)))
        said(report, block, asked)

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        return (503, {}) if body.get("question") and len(seen) == 1 else None

    monkeypatch.setattr(real_f.module, "questions_said", kept)
    real_f.answered = answered
    # Every question of F4 at the navigation has a 503: none reaches the page nor the gesture.
    text = real_f.run(monkeypatch)

    blocks = dict(seen)
    first = blocks["F4, alla navigazione"]
    assert [one.unanswered.before for one in first] == [NAVIGATION] * 4
    assert blocks["F4, prima del primo gesto"] == [] and real_f.browser.pages == []
    assert "F4: 4 lanci; 4 arrivati alla navigazione, 0 al primo gesto" in text
    assert "F4, prima del primo gesto: nessuna domanda" in text

    asked = asyncio.run(real_f.module.one_question(_unreachable, where=FIRST_GESTURE))
    assert asked.unanswered.before == FIRST_GESTURE


async def _unreachable() -> Any:
    import httpx

    raise httpx.ConnectError("away")


def test_a_question_lost_before_the_gesture_is_of_the_second_block_and_of_that_place(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fault as it may have been on 2026-12-15: the navigation answered, the gesture not."""
    from ela.ports import FIRST_GESTURE

    seen: dict[str, list[Any]] = {}
    said = real_f.module.questions_said

    def kept(report: Any, block: str, asked: Any) -> None:
        seen[block] = list(asked)
        said(report, block, asked)

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        before_the_gesture = real_f.browser.calls[-1:] == ["campo"]
        return (503, {}) if body.get("question") and before_the_gesture else None

    monkeypatch.setattr(real_f.module, "questions_said", kept)
    real_f.answered = answered
    text = real_f.run(monkeypatch)

    assert [one.unanswered.before for one in seen["F4, prima del primo gesto"]] == [
        FIRST_GESTURE
    ] * 4
    assert "F4, alla navigazione: 4 domande, 4 con una risposta" in text
    assert "F4, prima del primo gesto: 4 domande, 0 con una risposta" in text
    assert real_f.browser.left_open == 0


def test_a_launch_that_falls_is_counted_by_its_type_and_f5_still_comes(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary, 3: a driver that does not start is an ``OSError`` or a bare ``Exception``,
    not one of the adapter's."""
    fates = {1: OSError(4551, "blocked"), 2: Exception("driver"), 4: "404"}
    real_f.browser = NodeBrowser(fates.get)

    text = real_f.run(monkeypatch)

    assert "F4: 4 lanci; 2 arrivati alla navigazione, 1 al primo gesto" in text
    assert "lanci caduti: 1 Exception, 1 NotThePage, 1 OSError" in text
    assert "driver" not in text and "blocked" not in text, "a type, never a message"
    assert real_f.browser.left_open == 0, "the page that was not the script's is closed too"
    assert "lo step è CANCELLED, senza aver agito" in text


def test_three_launches_fallen_in_a_row_end_f4_and_two_do_not(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_f.browser = NodeBrowser(lambda n: OSError(4551, "blocked") if n in (1, 2, 4) else None)
    real_f.launches = 5

    text = real_f.run(monkeypatch)

    assert real_f.browser.launches == 5, "three fallen, and never three in a row"
    assert "F4 fermata" not in text and "lanci caduti: 3 OSError" in text

    monkeypatch.undo()
    again = RealF(real_f.module, real_f.tmp_path / "di-nuovo")
    again.tmp_path.mkdir()
    again.browser = NodeBrowser(lambda n: OSError(4551, "blocked"))
    text = again.run(monkeypatch)

    assert again.browser.launches == 3
    assert "F4 fermata dopo 3 lanci su 4: 3 lanci di fila caduti" in text
    assert "F3.b: 2 domande" in text and "lo step è CANCELLED" in text


def test_a_closing_that_killed_is_said(real_f: RealF, monkeypatch: pytest.MonkeyPatch) -> None:
    """The adversary, 9: the kills of the limit of ``close`` go to ``killed``, not to ``settle``."""
    real_f.browser = NodeBrowser(lambda n: "ucciso" if n < 3 else None)

    assert "F4, le chiusure hanno ucciso: chrome.exe ×2" in real_f.run(monkeypatch)


def test_a_lost_request_before_a_question_is_a_fact_and_the_block_goes_on(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary, 2: one ``GET /nodes/me`` with no answer lost the whole of F2."""
    asked = {"me": 0}

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        if method == "GET":
            asked["me"] += 1
            return "transport" if asked["me"] in (4, 8) else None
        return None

    real_f.answered = answered
    text = real_f.run(monkeypatch)

    assert text.count("senza risposta: RemoteProtocolError, dopo") == 2
    assert "la richiesta prima della domanda, senza risposta: RemoteProtocolError" in text
    assert "la richiesta prima del lancio, senza risposta: RemoteProtocolError" in text
    assert "F2: 3 domande, 3 con una risposta" in text
    assert "F4: 3 lanci; 3 arrivati" in text and "lo step è CANCELLED" in text


@pytest.mark.parametrize(
    ("what", "said"),
    [
        (
            "lost",
            "F2 fermata dopo 2 domande su 4: il Core non riconosce più il lavoro",
        ),
        ("stopped", "F2 fermata dopo 2 domande su 4: il Core ha detto «fermato»"),
    ],
)
def test_work_that_is_over_ends_the_block_instead_of_asking_into_nothing(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch, what: str, said: str
) -> None:
    """The adversary, 4: past its end the work answers ``410`` to every question, and the file
    would say hundreds of questions with no answer."""
    asked = {"n": 0}

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        if not body.get("question"):
            return None
        asked["n"] += 1
        if asked["n"] == 2:
            if what == "lost":
                return 410, {"error": {"code": "assignment_expired", "message": "over"}}
            core.stopped = True
        return None

    real_f.answered = answered
    text = real_f.run(monkeypatch)

    assert said in text, text
    assert "F2: 2 domande" in text
    assert real_f.browser.launches == 0 and "F3.b: " not in text.replace("F3.b: il", "")
    if what == "lost":
        assert "il lavoro della misura è finito prima della fine" in text
        assert real_f.core.delivered == [], "nothing is delivered for work that is not held"
    else:
        assert "lo step è CANCELLED, senza aver agito" in text


@pytest.mark.parametrize("during", ["F2", "F4"])
def test_an_interruption_leaves_the_questions_asked_so_far_in_the_file(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch, during: str
) -> None:
    """The adversary, 2: until 2026-12-23 a block was written only once it had ended."""
    asked = {"n": 0}

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        if body.get("question"):
            asked["n"] += 1
            if asked["n"] == (3 if during == "F2" else 6):
                raise KeyboardInterrupt
        return None

    real_f.answered = answered
    with pytest.raises(KeyboardInterrupt):
        real_f.run(monkeypatch)

    text = (real_f.tmp_path / "f.txt").read_text(encoding="utf-8")
    if during == "F2":
        assert "F2: 2 domande, 2 con una risposta" in text
    else:
        assert "F2: 4 domande" in text and "F4, alla navigazione: 1 domande" in text
        assert real_f.browser.left_open == 0


def test_an_enter_that_comes_too_late_starts_no_block(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary, 7 — and 2026-12-15: the measure waited at the Enter of F3.b past the hour."""

    def on_ask(question: str) -> None:
        if "carico è partito" in question:
            monkeypatch.setattr(real_f.module, "F_CAP_GUARD", -1.0)

    real_f.on_ask = on_ask
    text = real_f.run(monkeypatch)

    assert "F4: 4 lanci" in text
    assert "F3.b: il tetto di un'ora del lavoro è vicino" in text
    assert "F3.c: il tetto di un'ora del lavoro è vicino" in text
    assert "F3.b: 2 domande" not in text and "F3.b: nessuna domanda" not in text
    assert any("Ferma il carico" in one for one in real_f.asked), "the load is running on the Mac"


def test_without_the_loads_the_measure_asks_only_the_beginning_and_the_end(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """361: the option leaves F3.b and F3.c out, and the file says which were not done and why."""
    real_f.load = False

    text = real_f.run(monkeypatch)

    for block in ("F3.b", "F3.c"):
        assert (
            f"SALTATO: {block} non fatto: lasciato fuori con --senza-carico, perché aspetta la "
            "mano di Tommaso sul Mac; il Core sotto carico non è misurato in questa corsa" in text
        )
    assert [one for one in real_f.asked if "Invio" in one] == [
        "Scrivi qui l'id del task della misura, poi Invio: "
    ]
    assert "F4: 4 lanci" in text and "FALLITO" not in text


def test_the_option_reaches_the_file_from_the_command(tmp_path: Path) -> None:
    out = tmp_path / "Downloads" / "misura-a-secco-F.txt"
    temporary = tmp_path / "temporanea"
    temporary.mkdir()

    code = script().main(
        ["F", "--a-secco", "--senza-carico", "--out", str(out)],
        ask=Tommaso(),
        machine=FakePc(),
        temporary=temporary,
        echo=lambda _: None,
        in_process=True,
    )

    text = out.read_text(encoding="utf-8")
    assert code == 0, text
    assert "F3.b non fatto: lasciato fuori con --senza-carico" in text
    assert "F3.c non fatto: lasciato fuori con --senza-carico" in text


def test_the_end_says_when_it_can_come_and_waits_until_the_cap_is_near(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary, 6: ten minutes from an hour nobody knew. The least time is the constants':
    F2 and F4 alone, or with the two loads."""
    module = real_f.module
    f2 = module.F_QUESTIONS * (module.F_AFTER_THE_TAKE + module.F_BETWEEN)
    f4 = module.F_LAUNCHES * module.F_LAUNCH_LEAST
    loads = 2 * module.F_LOAD_QUESTIONS * (module.F_AFTER_THE_TAKE + module.F_BETWEEN)
    assert module.least_seconds(load=False) == f2 + f4 == 896.0
    assert module.least_seconds(load=True) == f2 + f4 + loads == 1416.0
    assert module.F_CAP_GUARD < module.F_STOP_BY < 3600.0

    text = real_f.run(monkeypatch)
    assert re.search(r"F5 non viene prima delle \d\d:\d\d, e aspetta fino alle \d\d:\d\d", text)
    assert "non fermare il task prima" in text

    monkeypatch.undo()
    late = RealF(module, real_f.tmp_path / "tardi", stops_at_f5=False)
    late.tmp_path.mkdir()
    monkeypatch.setattr(module, "F_STOP_BY", 0.0)
    text = late.run(monkeypatch)
    assert "il task non è stato fermato: niente consegnato" in text and late.core.delivered == []


def test_the_questions_of_the_end_are_in_the_file_too(
    real_f: RealF, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary, 12: a question of F5 with no answer was «not stopped», and nobody knew."""
    sent = {"n": 0}

    def answered(core: Any, method: str, path: str, body: Any) -> Any:
        if body.get("question") and core.stopped:
            sent["n"] += 1
            return (503, {}) if sent["n"] == 1 else None
        if path == "/nodes/work/result" and not core.delivered:
            core.delivered.append(dict(body))
            return "transport"
        return None

    real_f.answered = answered
    text = real_f.run(monkeypatch)

    assert "F5, fuori dal regime del nodo: 2 domande, 1 con una risposta" in text
    assert "la consegna senza risposta: RemoteProtocolError" in text
    assert "lo step è CANCELLED, senza aver agito" in text


def test_f4_a_secco_launches_the_installed_chrome_only_when_it_is_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adversary, 5: with ``--con-chrome`` the code of F4 runs on the PC once, three launches
    against the script's own Core, before the only run that counts."""
    module = script()
    browser = NodeBrowser()
    monkeypatch.setattr(module, "the_browser_of_the_node", browser.built)
    monkeypatch.setattr(
        module, "installed_chrome", lambda: module.InstalledChrome(Path("C:/chrome.exe"), "153")
    )
    out = tmp_path / "Downloads" / "misura-a-secco-F.txt"
    temporary = tmp_path / "temporanea"
    temporary.mkdir()

    code = module.main(
        ["F", "--a-secco", "--con-chrome", "--out", str(out)],
        ask=Tommaso(),
        machine=FakePc(),
        temporary=temporary,
        echo=lambda _: None,
        in_process=True,
    )

    text = out.read_text(encoding="utf-8")
    assert code == 0, text
    assert browser.launches == module.F_DRY_LAUNCHES == 3
    assert "F4: 3 lanci; 3 arrivati alla navigazione, 3 al primo gesto" in text
    assert list(temporary.iterdir()) == []


@pytest.mark.parametrize(
    "argv",
    [
        ["A", "--senza-carico"],
        ["F", "--senza-carico", "--sul-mac", "legge", "t"],
        ["F", "--con-chrome"],
        ["E", "--a-secco", "--con-chrome"],
    ],
)
def test_the_options_of_part_f_are_refused_where_they_mean_nothing(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as refused:
        script().main(argv, ask=Tommaso(), machine=FakePc(), echo=lambda _: None)

    assert refused.value.code == 2
    assert "vuole la parte F" in capsys.readouterr().err


def test_the_browser_of_f4_is_built_as_the_node_builds_its_own_on_windows(tmp_path: Path) -> None:
    """341 (4): the installed Chrome by its path, the closed environment, the closing of the
    product — read from the adapter, without a launch."""
    module = script()
    killed: list[str] = []
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")

    browser = module.the_browser_of_the_node(asyncio.Event(), chrome, tmp_path, killed.extend)

    launched = browser._launch()
    assert launched["executable_path"] == str(chrome) and launched["chromium_sandbox"] is True
    assert launched["env"]["PATH"] == "" and launched["env"]["TMPDIR"] == str(tmp_path)
    assert browser._system == "Windows"
    browser._told(("chrome.exe",))
    assert killed == ["chrome.exe"]
