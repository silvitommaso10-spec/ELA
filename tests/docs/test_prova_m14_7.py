"""``scripts/prova_m14_7.py`` and section 38 of the guide say the same thing (M14.7, decision 180).

The guide is the source of truth: the script reads its blocks with the reader of ``prova_m6_3c``,
and this test reads them with the script's own — every line is one sentence of a closed
vocabulary, and every sentence is used by some line. What a piece promises, what it needs again
after a change, and what the script expects ELA to answer are held to the code they name.

**The whole proof was walked dry, piece by piece**, against ELA as it is and Claude Code as it is,
with everything beyond this Mac played (2026-12-27, in the workshop of the branch): a test of the
suite may start neither. What is here is what a machine can hold afterwards: that a field the
script reads is one ELA answers with, that it never says a yes nobody wrote, and that it puts in
its file nothing it must not.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import re
import signal
import sys
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import httpx
import pytest

from ela.api.schemas import ApprovalOut, GitHubOut, NoticeOut, ProjectDetail, SpendOut
from ela.cli import projects as cli_of_projects
from ela.composition import Settings
from ela.domain import (
    LegTrade,
    NoticeOutcome,
    NoticeReason,
    NoticeWhat,
    NoticeWord,
    PowerSource,
    QuestionCause,
)
from ela.executive import moves
from ela.executive.standing import State
from ela.infrastructure.machine.fences import copies
from ela.infrastructure.machine.fences.login import LogoutOutcome
from ela.infrastructure.machine.fences.profile import FenceKind
from ela.permissions import expired_yes
from ela.ports import DISK_FULL, PROJECT_CODES
from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture
from tests.domain.examples import LATER, SINGLE_USE_AUTHORIZATION

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prova_m14_7.py"
SIBLINGS = ("prova_m6_3c",)


@cache
def script() -> Any:
    """The script, loaded as a module with its siblings — and what was in ``sys.modules`` put
    back, so that no other test finds them there."""
    before = {name: sys.modules.pop(name, None) for name in SIBLINGS}
    spec = importlib.util.spec_from_file_location("prova_m14_7", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        for name, found in before.items():
            sys.modules.pop(name, None)
            if found is not None:
                sys.modules[name] = found
    return module


def guide() -> str:
    return script().GUIDE.read_text(encoding="utf-8")


def pieces() -> dict[int, list[Any]]:
    found: dict[int, list[Any]] = script().pieces(guide())
    return found


def lines(kind: str) -> list[str]:
    return [line for blocks in pieces().values() for one in blocks if one.kind == kind
            for line in one.lines]  # fmt: skip


# The guide and the script ------------------------------------------------------------------------


def test_the_section_is_nine_pieces_after_section_37_and_before_where_to_look() -> None:
    text = guide()

    assert sorted(pieces()) == list(range(1, 10))
    assert text.index("## 37. ") < text.index("## 38. ") < text.index("## Dove guardare dopo")
    assert {one.kind for blocks in pieces().values() for one in blocks} == set(script().KINDS)


def test_every_line_is_one_sentence_of_the_vocabulary_and_every_sentence_is_used() -> None:
    module = script()
    unused = [
        (kind, sentence)
        for kind, sentences in module.SENTENCES.items()
        for sentence, pattern, _ in sentences
        if not any(pattern.fullmatch(line) for line in lines(kind))
    ]

    assert unused == []


def test_a_line_nobody_understands_stops_the_proof_before_it_begins() -> None:
    wrong = guide().replace("accendi ELA\n", "accendi la luce\n", 1)

    with pytest.raises(ValueError, match="accendi la luce"):
        script().pieces(wrong)


@pytest.mark.parametrize(
    "was, now, why",
    [
        ("<!-- prova: 2.rifare -->", "<!-- prova: 2.atteso -->", "finisce con «rifare»"),
        ("sessioni: da cinque a sette\n", "", "un pezzo dice"),
    ],
)
def test_a_piece_that_does_not_say_what_it_costs_or_what_redoes_it_is_refused(
    was: str, now: str, why: str
) -> None:
    text = guide()
    assert was in text

    with pytest.raises(ValueError, match=why):
        script().pieces(text.replace(was, now, 1))


def test_every_piece_says_how_long_it_lasts_and_none_is_over_twenty_minutes() -> None:
    """Decision 180. The words are for Tommaso: here only that none names more than twenty."""
    module = script()
    said = [module.promised(blocks) for blocks in pieces().values()]

    assert all(all(one.values()) for one in said)
    longer = ("venticinque", "trenta", "quaranta", "ora")
    assert not [one["dura"] for one in said if any(word in one["dura"].split() for word in longer)]


# What is to be done again (decision 183) ---------------------------------------------------------


def test_what_redoes_a_piece_are_files_that_are_there() -> None:
    product = [one for at in ("src", "apps") for one in (ROOT / at).rglob("*") if one.is_file()]
    names = [one.relative_to(ROOT).as_posix() for one in product]
    names += ["pyproject.toml", "uv.lock"]
    module, lost = script(), []
    for number, blocks in pieces().items():
        for pattern in blocks[-1].lines:
            alone = [module.base.Block(number, "rifare", pattern)]
            lost += [] if module.to_redo(alone, names) else [(number, pattern)]

    assert lost == []


def test_a_change_of_the_product_redoes_the_first_piece_and_one_of_the_guide_none() -> None:
    module = script()

    def redone(*changed: str) -> list[int]:
        return [number for number, one in pieces().items() if module.to_redo(one, changed)]

    assert redone("docs/GETTING_STARTED.md", "tests/x.py", "apps/ios/home.html") == []
    assert redone("src/ela/voice/x.py") == [1]
    assert redone("src/ela/executive/sending.py") == [1, 5]
    assert redone("src/ela/infrastructure/machine/fences/login.py") == [1, 2, 3, 9]
    # Every command of a fence is started there, since answer 225.
    assert redone("src/ela/infrastructure/machine/launcher.py") == [1, 2, 3, 7, 8]
    # What Tommaso looks at: the pages, and the words of the pull request they are given.
    assert redone("src/ela/api/schemas.py") == [1, 5]
    assert redone("apps/command-center/project-whole.html") == [2, 5]
    assert redone("apps/ios/project-diff.html") == [4]


# What the script reads of ELA --------------------------------------------------------------------


def read_of(name: str) -> set[str]:
    """Every field the script reads, by a constant key, of a variable called ``name``."""
    return {
        node.slice.value
        for node in ast.walk(ast.parse(SCRIPT.read_text(encoding="utf-8")))
        if isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Name)
        and node.value.id == name
        and isinstance(node.slice, ast.Constant)
        and isinstance(node.slice.value, str)
    }


def test_what_it_reads_of_a_project_is_what_ela_answers_with() -> None:
    """Found by the dry run: a field of another answer stopped two pieces in the middle."""
    read = read_of("now")

    assert {"state", "needs", "questions", "reports", "github"} <= read
    assert read <= set(ProjectDetail.model_fields)


def test_what_it_reads_of_github_is_what_ela_answers_with() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    read = {
        node.slice.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Subscript)
        and isinstance(node.value.slice, ast.Constant)
        and node.value.slice.value == "github"
        and isinstance(node.slice, ast.Constant)
    }

    assert "asks" in read
    assert read <= set(GitHubOut.model_fields)


def test_the_words_it_waits_for_are_ela_s() -> None:
    module = script()

    assert {module.LOOK, module.MUST_CHANGE, *module.ENDS} <= set(QuestionCause.__members__)
    assert set(LegTrade.__members__) >= module.SESSIONS
    assert module.BOTH_NOES == moves._WHICH  # noqa: SLF001
    assert {"STAGE", "LOOK", "SENDING"} <= set(NoticeWhat.__members__)
    assert "project.battery_low" in PROJECT_CODES and LegTrade.WORK.value == "WORK"
    grant = SINGLE_USE_AUTHORIZATION.model_copy(update={"expires_at": LATER + timedelta(hours=1)})
    said = expired_yes(grant, LATER, now=LATER + timedelta(days=1))
    assert module.WAS_OVER in said, "the sentence of a question that comes back"
    assert "RANG" in NoticeOutcome.__members__ and "COULD_WAIT" in NoticeWord.__members__
    assert {"ASKED", "JUDGED"} <= set(NoticeReason.__members__)
    assert "server" in [one.value for one in FenceKind] and module.AWAY == copies.AWAY


# Where the ELA of the proof lives (decision 182) -------------------------------------------------


def variables_of(model: Any, prefix: str) -> dict[str, Any]:
    """Every variable a group of settings reads, and the type of what it says."""
    return {f"{prefix}{name}".upper(): one.annotation for name, one in model.model_fields.items()}


def test_no_place_of_the_true_ela_is_left_to_the_one_of_the_proof(tmp_path: Path) -> None:
    """A closed world: a setting that names a place, added to ELA tomorrow, turns this red until it
    is moved into the folder of the proof or named here with its reason."""
    beside: dict[str, str] = {
        "ELA_GITHUB_TOKEN_FILE": "taken away, but in the piece that goes to GitHub",
        "ELA_STT_BINARY": "a program ELA only launches, and here it does not listen",
        "ELA_STT_MODEL": "a file ELA only reads, and here it does not listen",
    }
    named = {
        variable
        for group in Settings.model_fields.values()
        for variable, kind in variables_of(group.annotation, "ELA_").items()
        if "Path" in str(kind)
    }
    moved = script().places(tmp_path, 1234, "x")

    assert {"ELA_WORKSPACE_DIR", "ELA_PROJECTS_DIR", "ELA_CLAUDE_CONFIG_DIR"} <= named
    assert moved["ELA_LISTEN_ENABLED"] == "false" and moved["ELA_GITHUB_TOKEN_FILE"] == ""
    for one in named - set(beside):
        assert moved.get(one, "").startswith(str(tmp_path)), one
    assert moved["ELA_DB_URL"].startswith(f"sqlite:///{tmp_path}/")


def test_only_the_piece_that_wants_it_has_the_phone_github_the_browser_and_the_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = script()
    monkeypatch.setenv("ELA_SOMETHING_OF_TOMMASO", "1")

    def world(*extras: str) -> dict[str, str]:
        found: dict[str, str] = module.environment(tmp_path, 1, "t", extras, "http://bell")
        return found

    alone = world()
    assert "ELA_SOMETHING_OF_TOMMASO" not in alone and "PROVA_EFFORT" not in alone
    off = ("ELA_API_TAILNET_HOST", "ELA_NTFY_TOPIC", "ELA_GITHUB_TOKEN_FILE")
    assert [alone[one] for one in off] == ["", "", ""], "an empty line wins over the .env"
    assert (alone["ELA_SPENDING_CAP_USD"], alone["ELA_BROWSER_SITES"]) == ("0", "[]")

    phone = world(module.PHONE)
    assert not {"ELA_API_TAILNET_HOST", "ELA_NTFY_TOPIC"} & set(phone)
    assert phone["ELA_NTFY_URL"] == "http://bell"
    assert world(module.REMOTE)["ELA_GITHUB_TOKEN_FILE"] == str(module.GITHUB / "chiave")
    assert world(module.BROWSER)["ELA_SPENDING_CAP_USD"] == module.CAP
    assert world(module.EFFORT)["PROVA_EFFORT"].startswith(str(tmp_path))
    lasts = "ELA_AUTHORIZATION_TTL_SECONDS"
    assert lasts not in alone and world(module.SHORT)[lasts] == str(module.SHORT_SECONDS)
    bent = {one for one in module.EXTRAS if module.which_ela([one]) == module.BENT}
    assert bent == {module.CHARGE, module.EFFORT, module.SHORT}
    assert module.which_ela([]) == module.which_ela([module.PHONE, module.REMOTE]) == module.CLI
    assert set(module.EXTRAS) == {
        *(module.PHONE, module.REMOTE, module.BROWSER, module.CHARGE, module.EFFORT, module.SHORT)
    }


def test_the_bent_ela_starts_nowhere_but_in_the_folder_of_the_proof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ELA_DB_URL", "sqlite:///./ela.db")

    with pytest.raises(SystemExit, match="non è quello della prova"):
        script().bent(["serve"])


async def test_the_bent_ela_changes_three_things_and_keeps_no_word_of_a_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ela.cli import app
    from ela.executive import ground
    from ela.providers.anthropic.gateway import AnthropicGateway

    module, passed, serving = script(), [], []
    before = {one: signal.getsignal(one) for one in (signal.SIGUSR1, signal.SIGUSR2)}

    async def forward(self: Any, admission: Any, body: bytes, beta: str | None) -> str:
        passed.append((admission, body, beta))
        return "the answer"

    monkeypatch.setattr(module, "BASE", tmp_path)
    monkeypatch.setattr(ground, "CHARGE_LEAST", ground.CHARGE_LEAST)
    monkeypatch.setattr(ground, "DISK_LEAST", least := ground.DISK_LEAST)
    monkeypatch.setattr(AnthropicGateway, "forward", forward)
    monkeypatch.setattr(app, "main", lambda: serving.append(list(sys.argv)))
    monkeypatch.setattr(sys, "argv", ["prova"])
    monkeypatch.setenv("ELA_DB_URL", f"sqlite:///{tmp_path}/intera/ela.db")
    monkeypatch.setenv("PROVA_EFFORT", str(tmp_path / "effort.jsonl"))
    try:
        module.bent(["serve"])
        assert serving == [["ela", "serve"]] and ground.CHARGE_LEAST < 100
        signal.raise_signal(signal.SIGUSR1)
        assert ground.CHARGE_LEAST == 100 and least == ground.DISK_LEAST
        signal.raise_signal(signal.SIGUSR2)
        full = ground.wanting(PowerSource.AC, 100, 10**14)
        assert full is not None and full.code == DISK_FULL, "a hundred terabytes are too few"
        signal.raise_signal(signal.SIGUSR2)
        assert least == ground.DISK_LEAST and ground.wanting(PowerSource.AC, 100, least) is None
    finally:
        for one, how in before.items():
            signal.signal(one, how)
    asked = {
        "model": "m",
        "max_tokens": 9,
        "output_config": {"effort": "high"},
        "messages": [{"role": "user", "content": "una parola segreta"}],
    }
    body = json.dumps(asked).encode()
    of_nobody: Any = None
    said: Any = await AnthropicGateway.forward(of_nobody, "yes", body, "b")
    assert (said, passed) == ("the answer", [("yes", body, "b")]), "it goes on as it was"
    kept = (tmp_path / "effort.jsonl").read_text(encoding="utf-8")
    assert json.loads(kept) == {"model": "m", "effort": "high", "thinking": None, "max_tokens": 9}


def test_a_true_ela_on_the_database_of_the_proof_stops_everything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = script()
    monkeypatch.setattr(module, "BASE", tmp_path)
    monkeypatch.setenv("ELA_DB_URL", f"sqlite:///{tmp_path}/intera/ela.db")

    with pytest.raises(module.Halted, match="nomina il database della prova"):
        module.true_database()


def test_claude_code_does_not_launch_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDECODE", "1")
    assert "la lancia Tommaso" in script().refusals()
    monkeypatch.delenv("CLAUDECODE")
    assert "Terminale vero" in script().refusals()


# The yes is Tommaso's (decision 180) -------------------------------------------------------------

QUESTION = {
    "id": "7c1e2f7a-0000-4000-8000-000000000001",
    "cause": "LOOK",
    "text": "Is it as you want it?",
    "choices": ["it is fine"],
    "has_a_yes": True,
}
STAGE = {"number": 1, "state": "now", "pages": ["la pagina"], "tests": "true", "criterion": "sì"}
NOW = {
    "state": "waits for you",
    "needs": None,
    "what": "x",
    "why": "",
    "reason": "project.not_answered",
    "model": None,
    "done": 0,
    "stages": 1,
    "questions": [QUESTION],
    "roadmap": [STAGE],
    "github": {"asks": "t", "repository": "me/page", "branch": "ela/p"},
    "notices": [],
}
YESES = ("approve", "--confirm", "resume")
NOTHING_YET = {"month": "2026-12", "currency": "USD", "spent": "0", "reserved": "0", "open": 0}


class Said:
    """What a command of ELA's answered."""

    returncode, stderr = 0, ""

    def __init__(self, stdout: str) -> None:
        self.stdout = stdout


class Ela:
    """The ELA of the proof, that answers one thing and writes down what it was told."""

    process = bell = None
    extras = ()

    def __init__(self, **now: Any) -> None:
        self.now: dict[str, Any] = {**NOW, **now}
        self.told: list[tuple[str, ...]] = []
        self.on_with: list[tuple[str, ...]] = []
        self.audit: list[Any] = []
        self.others: list[Any] = []
        self.policies: list[Any] = []
        self.devices: list[Any] = []
        self.prints: str | None = None
        self.spend: dict[str, Any] = {**NOTHING_YET}

    def get(self, path: str) -> Any:
        if path == "/projects":
            return self.others
        if path == "/policies":
            return {"policies": self.policies}
        if path == "/spend":
            return dict(self.spend)
        if path == "/approvals":
            return [{"id": "a", "task_id": "t", "capability_id": "github.push", "beyond": ""}]
        if path.startswith("/audit"):
            return self.audit
        return self.devices if path == "/devices" else self.now

    def command(self, *words: str) -> Said:
        self.told.append(words)
        if self.prints is not None:
            return Said(self.prints)
        return Said(json.dumps({"taken": "words", "what": "", "models": [{"id": "m"}]}))

    def do(self, *words: str) -> Any:
        return json.loads(self.command(*words).stdout)

    def off(self) -> str:
        return "spenta"

    def on(self, extras: tuple[str, ...]) -> float:
        self.on_with.append(extras)
        return 0.0


BEFORE, CLOSED, AFTER = (f"2026-12-29T21:03:{second}+00:00" for second in ("05", "32", "59"))
"""A stage ready before the project was closed to the phone, that instant, and one ready after."""


def a_look(since: str, outcome: str, at: str = AFTER) -> dict[str, Any]:
    """The notice of a stage to look at."""
    return {"what": "LOOK", "stage": 2, "outcome": outcome, "since": since, "at": at}


def walk(tmp_path: Path, ela: Ela, **kept: Any) -> Any:
    module = script()
    memory = module.Memory(tmp_path / "stato.json")
    one = module.Walk(1, [], memory, module.Diary(io.StringIO()), ela)
    one.keep(progetto="p", repository="me/page", guidata="t", **kept)
    return one


def hands(monkeypatch: pytest.MonkeyPatch, *words: str) -> None:
    """What Tommaso types; and after that they close the Terminal."""
    left = list(words)

    def typed(_: str = "") -> str:
        if not left:
            raise EOFError
        return left.pop(0)

    monkeypatch.setattr("builtins.input", typed)


@pytest.mark.parametrize("line", sorted(set(lines("tocca"))))
@pytest.mark.parametrize("needs", ["model", "yes", "answer", "sending", "resume"])
@pytest.mark.parametrize("typed", [(), ("",) * 4, ("no",) * 4], ids=["nothing", "enter", "no"])
def test_no_yes_is_ever_sent_that_tommaso_did_not_write(
    typed: tuple[str, ...],
    needs: str,
    line: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Every sentence of a ``tocca``, wherever the project is: with nothing written, with an empty
    line and with a no, nothing that says yes goes to ELA, and nothing is deleted."""
    module, ela = script(), Ela(needs=needs)
    monkeypatch.setattr(module, "BASE", tmp_path / "prova")
    (tmp_path / "prova" / "ela" / "claude").mkdir(parents=True)
    module.credentials().write_text("x" * 200, encoding="utf-8")
    hands(monkeypatch, *typed)
    one = walk(tmp_path, ela)
    gesture, words = module.heard("tocca", line)

    with contextlib.suppress(KeyboardInterrupt, module.Halted):
        gesture(one, *words)

    assert [said for said in ela.told if set(said) & set(YESES)] == []
    assert module.credentials().exists()


@pytest.mark.parametrize(
    "line, needs, typed, sent",
    [
        ("il modello", "model", "1", ("project", "model", "p", "m", "--confirm")),
        ("il «vai avanti»", "resume", "sì", ("project", "resume", "p")),
        ("dove va il lavoro", "yes", "sì", ("project", "repository", "p", "me/page", "--confirm")),
        ("la domanda di GitHub, qui", "sending", "sì", ("task", "approve", "t", "--approval", "a")),
        ("la domanda di GitHub, qui", "sending", "no", ("task", "deny", "t", "--approval", "a")),
    ],
)
def test_the_word_tommaso_writes_is_the_one_that_is_sent(
    line: str,
    needs: str,
    typed: str,
    sent: tuple[str, ...],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The positive control of the test above."""
    module, ela = script(), Ela(needs=needs)
    hands(monkeypatch, typed)
    gesture, words = module.heard("tocca", line)

    with contextlib.suppress(module.Over):  # a no to GitHub is the end of the piece, once sent
        gesture(walk(tmp_path, ela), *words)

    assert sent in ela.told


# What a no, a login or a closed Terminal leaves (the reading of 2026-12-27, 16:15) ---------------


def piece_of(module: Any, *lines_: str) -> list[Any]:
    return [
        module.base.Block(1, "pezzo", "dura: poco\nsessioni: una\nguardi: niente"),
        *(module.base.Block(1, *one.split(": ", 1)) for one in lines_),
        module.base.Block(1, "rifare", "src/*"),
    ]


def goes(
    module: Any,
    ela: Ela,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *lines_: str,
    at: str = "c",
) -> tuple[int, Any]:
    """One piece, from its beginning to where it ends, on an ELA that answers one thing."""
    base = tmp_path / "prova"
    base.mkdir(exist_ok=True)
    monkeypatch.setattr(module, "BASE", base)
    monkeypatch.setattr(module, "Ela", lambda *_: ela)
    monkeypatch.setattr(module, "alive", lambda *_: 0)
    monkeypatch.setattr(module, "true_database", dict)
    monkeypatch.setattr(module, "commit", lambda: at)
    memory = module.Memory(base / "stato-intera.json")
    memory.piece(1).setdefault("dati", {}).update(progetto="p", repository="me/page", guidata="t")
    out = io.StringIO()
    code = module.done(1, piece_of(module, *lines_), memory, module.Diary(out))
    return code, SimpleNamespace(memory=memory, said=out.getvalue())


@pytest.mark.parametrize("broken", ["the window is closed", "the script breaks"])
def test_whatever_ends_a_piece_ela_is_put_away(
    broken: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Found among the processes of the Mac: with the Terminal gone, the line that says why the
    piece ended could not be written on it, and the ELA of the proof stayed on by itself."""

    class Gone(io.StringIO):
        def write(self, _: str) -> int:
            raise OSError(5, "Input/output error")

    def cut(*_: Any) -> None:
        if broken == "the script breaks":
            raise KeyError("a field ELA does not say")
        monkeypatch.setattr("sys.stdout", Gone())
        raise KeyboardInterrupt

    module, ela, put_away = script(), Ela(needs="answer"), []
    signs = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    before = [signal.getsignal(one) for one in signs]

    def off() -> str:
        put_away.append([signal.getsignal(one) for one in signs])
        return "spenta"

    monkeypatch.setattr(ela, "process", object())
    monkeypatch.setattr(ela, "off", off)
    monkeypatch.setitem(
        module.SENTENCES, "aspetta", [("ciò che finisce", re.compile("ciò che finisce"), cut)]
    )

    try:
        code, left = goes(module, ela, tmp_path, monkeypatch, "aspetta: ciò che finisce")
    finally:
        for one, how in zip(signs, before, strict=True):
            signal.signal(one, how)

    assert put_away == [[signal.SIG_IGN] * 3], "a window that closes says so more than once"
    assert code != 0 and left.memory.piece(1)["stato"] == module.BEGUN
    assert left.memory.piece(1)["riga"] == [1, 0], "it goes on from there"
    assert "FERMATO" in left.said


@pytest.mark.parametrize("where", ["here", "the phone"])
def test_a_no_to_github_ends_the_piece_and_it_begins_again_from_nothing(
    where: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a no ELA goes on without GitHub: what the piece waited for never comes."""
    module, ela = script(), Ela(needs="sending")
    if where == "here":
        hands(monkeypatch, "no")
        line = "tocca: la domanda di GitHub, qui"
    else:
        payload = {"status": "REJECTED"}
        ela.devices = [{"id": "x", "role": "COMPANION"}]
        ela.audit = [
            {"id": 7, "event_type": "APPROVAL_RESOLVED", "actor": {"id": "x"}, "payload": payload}
        ]
        line = "aspetta: la tua risposta dal «telefono»"

    code, left = goes(module, ela, tmp_path, monkeypatch, line)

    piece = left.memory.piece(1)
    assert code != 0 and "hai detto no" in left.said
    assert piece["stato"] == module.LACKING and "riga" not in piece
    left.memory.begin(1, anew=False)
    assert "dati" not in left.memory.piece(1)


@pytest.mark.parametrize("outcome, passes", [("CONFIRMED", True), ("NOT_CONFIRMED", False)])
def test_a_logout_anthropic_did_not_confirm_is_not_one_that_passed(
    outcome: str, passes: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command ends well both ways: what tells them apart is what it says."""
    module, ela = script(), Ela()
    monkeypatch.setattr(module, "BASE", tmp_path / "prova")
    module.credentials().parent.mkdir(parents=True)
    module.credentials().write_text("x" * 200, encoding="utf-8")
    ela.prints = cli_of_projects._LEFT[LogoutOutcome[outcome]] + "\n"  # noqa: SLF001
    one = walk(tmp_path, ela)
    monkeypatch.setattr(ela, "off", lambda: "spenta")

    def leaves(*words: str) -> Said:
        module.credentials().unlink()
        return Said(ela.prints or "")

    monkeypatch.setattr(ela, "command", leaves)
    module.logged_out(one)

    assert (one.diary.failures == 0) is passes


def test_the_notices_are_shown_before_tommaso_is_asked_about_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ela = Ela()
    ela.prints = "a page\n\n" + cli_of_projects._notices([]) + "\n  stage 1: it rang"  # noqa: SLF001
    one = walk(tmp_path, ela)

    script().the_notices(one)

    assert "it rang" in "".join(one.diary.lines) and "a page" not in "".join(one.diary.lines)


def test_after_a_new_login_ela_goes_on_by_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """«Go on» is refused there: ELA waits for the login and for nothing else."""
    module, ela, logged = script(), Ela(reason="project.login_expired", state="waits"), []
    monkeypatch.setattr(module, "the_login", lambda _: logged.append(1))

    assert walk(tmp_path, ela).meanwhile(ela.now)

    assert logged == [1] and ela.told == []


@pytest.mark.parametrize("born", [False, True])
def test_a_policy_of_another_piece_is_not_one_of_this_project(born: bool, tmp_path: Path) -> None:
    """Piece 5 makes one that lasts a day, and the pieces are done in any order. The question is
    asked before the project is born too: there, one that names no project is one for it."""
    module = script()

    def failures(*scope: str) -> int:
        ela = Ela()
        ela.policies = [{"scope": list(scope)}]
        one = walk(tmp_path, ela)
        if not born:
            del one.kept["progetto"]
        module.no_policy(one)
        found: int = one.diary.failures
        return found

    assert failures("projects/q", "github.com/me/page", "ela/q") == 0
    assert failures("projects/p", "github.com/me/page", "ela/p") == int(born)
    assert failures("projects", "github.com/me/page", "ela") == 1
    assert failures("example.com") == 1


def test_a_yes_in_letters_is_not_sent_where_only_the_number_is_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """For ELA «sì» would be words for the session: another launch, and the same question."""
    ela = Ela(needs="answer")
    hands(monkeypatch, "sì", "1")

    walk(tmp_path, ela).answer(QUESTION)

    sent = [one[-1] for one in ela.told if one[:2] == ("question", "answer")]
    assert sent == ["1"]


def test_a_project_of_another_piece_does_not_work_inside_this_one(tmp_path: Path) -> None:
    """Turned on, ELA takes up every project it has: one left in the middle would spend the plan
    of Tommaso here. One that waits for them takes nothing, and stays as it is."""
    ela = Ela()
    ela.others = [
        {"id": who, "state": state.value, "phrase": "x"}
        for who, state in [
            ("p", State.WORKING), ("q", State.WORKING), ("r", State.WAITS),
            ("s", State.WAITS_FOR_YOU), ("t", State.DONE), ("u", State.STOPPED),
        ]
    ]  # fmt: skip
    module, one = script(), walk(tmp_path, ela)
    one.memory.piece(4)["dati"] = {"progetto": "q"}

    module.turn_on(one)

    stopped = [said[2] for said in ela.told if said[:2] == ("project", "stop")]
    assert stopped == ["q", "r"]
    assert one.memory.piece(4)["dati"]["fermato"] is True


def test_a_piece_whose_project_was_stopped_asks_before_it_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, ela = script(), Ela(needs="resume", state="stopped")
    one = walk(tmp_path, ela, fermato=True)
    one.blocks = piece_of(module, "fai: accendi ELA", "aspetta: la fine")
    hands(monkeypatch, "sì")

    one.again(2, 0)

    assert ("project", "resume", "p") in ela.told and "fermato" not in one.kept


def test_that_nothing_rang_is_not_proved_by_a_notice_nobody_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, shut = script(), {"squilli": 0, "chiuso": CLOSED}
    monkeypatch.setattr(module, "SILENCE", 0.05)
    nobody, told = walk(tmp_path, Ela(), **shut), walk(tmp_path, Ela(), **shut)
    told.ela.now["notices"] = [a_look(AFTER, "KEPT")]

    module.silent(nobody)
    module.silent(told)

    assert not nobody.diary.passes and nobody.diary.skipped_steps
    assert told.diary.passes and not told.diary.skipped_steps


@pytest.mark.parametrize("said", ["no", "x"])
def test_a_no_to_the_roadmap_says_what_to_write(
    said: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ela = Ela(needs="yes")
    hands(monkeypatch, said)
    one = walk(tmp_path, ela)

    with pytest.raises(KeyboardInterrupt):
        script().the_roadmap(one, None, None)

    assert "Non ho mandato niente" in "".join(one.diary.lines)


def test_only_a_piece_that_passed_can_still_be_good(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Decision 183: one that failed, or was left in the middle, says nothing of today's code."""
    module = script()
    memory = module.Memory(tmp_path / "stato.json")
    for number, how in enumerate(
        (module.PASSED, module.FAILED, module.LACKING, module.BEGUN, module.NEVER), 2
    ):
        memory.piece(number).update(stato=how, **({} if how == module.NEVER else {"a": "c"}))
    monkeypatch.setattr(module, "git", lambda *_, **__: "")

    module.again(guide(), memory, None)

    said = [one.rsplit(" — ", 1)[1] for one in capsys.readouterr().out.splitlines() if " — " in one]
    assert said[0] == module.NOT_ASKED and said[1] == "resta buono"
    assert all(one.startswith("DA RIFARE") for one in said[2:5]) and said[5] == "mai fatto"


def test_the_proof_is_eight_pieces_in_two_halves_that_may_be_of_two_days(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Decision 232. The second half begins from the file the first one left, at another launch;
    and what only the first piece looked at, the report, is in the second."""
    module, file = script(), tmp_path / "stato.json"
    assert sorted((1, *module.ORDER)) == sorted(pieces()) and module.ORDER[-1] == 9
    halves = [2, 6, 7, 8], [3, 4, 5, 9]
    for half in halves:
        memory = module.Memory(file)  # another day
        for number in half:
            assert module.overview(guide(), memory) == number
            memory.begin(number, anew=False)
            memory.piece(number).update(stato=module.PASSED, quando="2026-12-30 10:00", a="c" * 40)
            memory.save()
    assert module.overview(guide(), module.Memory(file)) == 0
    first = capsys.readouterr().out.splitlines()[0]
    assert first.startswith("1. ") and first.endswith(module.NOT_ASKED)
    kinds = [(one.kind, line) for one in pieces()[2] for line in one.lines]
    assert ("mostra", "il resoconto") in kinds


def test_a_piece_taken_up_after_the_code_changed_keeps_the_commit_it_began_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, ela = script(), Ela(needs="answer")
    hands(monkeypatch)
    goes(module, ela, tmp_path, monkeypatch, "occhio: Si vede?", at="prima")
    hands(monkeypatch, "sì")
    code, left = goes(module, ela, tmp_path, monkeypatch, "occhio: Si vede?", at="dopo")

    assert code == 0 and left.memory.piece(1)["stato"] == module.PASSED
    assert left.memory.piece(1)["a"] == "prima", "what was done before was done on that code"


# The yes that runs out, and the session that is cut (decisions 205 and 206) -----------------------

BACK = "you said yes to this step, and that yes has expired: it lasted 45 seconds"
NO_POLICY = "no policy of yours for github.push"
GIVEN = {"given": "2026-12-28T10:00:00Z", "until": "2026-12-28T10:00:45Z", "over": False}


def in_turn(ela: Ela, monkeypatch: pytest.MonkeyPatch, *nows: dict[str, Any]) -> None:
    """What ELA says of the project, one look after the other; the last is said for ever, and what
    nobody has looked at yet is in ``others``."""
    left = [{**ela.now, **one} for one in nows]
    get, ela.others = ela.get, left

    def said(path: str) -> Any:
        return (left.pop(0) if len(left) > 1 else left[0]) if path == "/projects/p" else get(path)

    monkeypatch.setattr(ela, "get", said)


@pytest.mark.parametrize(
    ("looks", "failures"),
    [
        (["held", "held", "held", "over"], 0),
        (["working", "held", "over"], 0),
        (["gone"], 1),
        (["held", "gone"], 1),
        (["held", "working"], 1),
        (["held", "over, and it left"], 1),
        (["asks"], 1),
    ],
)
def test_the_yes_that_runs_out_is_seen_and_one_that_was_used_is_a_failure(
    looks: list[str], failures: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, ela = script(), Ela()
    of_github = {"asks": None, "pushed": None}
    there = {
        "working": {"state": "working", "reason": None, "yes": None, "github": of_github},
        "held": {"state": "waits", "reason": "project.disk_full", "yes": GIVEN},
        "over": {"state": "waits", "reason": "project.disk_full", "yes": GIVEN | {"over": True}},
        "gone": {"state": "working", "yes": None, "github": of_github | {"pushed": "a" * 40}},
        "over, and it left": {"yes": GIVEN | {"over": True}}
        | {"github": of_github | {"pushed": "a" * 40}},
        "asks": {"needs": "sending", "yes": None, "github": of_github | {"asks": "t"}},
    }
    monkeypatch.setattr(module.time, "sleep", lambda _: None)
    bare = {"needs": None, "github": of_github}
    in_turn(ela, monkeypatch, *({**bare, **there[one]} for one in looks))
    one = walk(tmp_path, ela)

    gesture, words = module.heard("aspetta", "il sì che scade, con il lavoro trattenuto")
    gesture(one, *words)

    assert one.diary.failures == failures, "".join(one.diary.lines)
    assert len(ela.others) == 1, "it waits until the last of them"
    assert one.kept.get("scade") == (GIVEN["until"] if "held" in looks else None)
    assert not any("approve" in told for told in ela.told), "nobody is asked for a yes in between"


def test_a_session_at_work_is_one_of_that_stage_and_of_that_trade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The charge is moved right after: before the session is there, it would keep it from
    beginning, and cut nothing. One that is over already is not waited for."""
    module = script()
    done = [{"number": 1, "state": "done"}, {"number": 2, "state": "done"}]
    works = {"trade": "WORK", "stage": 2}
    monkeypatch.setattr(module.time, "sleep", lambda _: None)
    for last in ({"going": works}, {"going": None, "roadmap": done}):
        ela = Ela(state="working", reason=None)
        before = [None, works | {"stage": 1}, works | {"trade": "CHECK"}, {**works, "stage": None}]
        in_turn(ela, monkeypatch, *({"going": one} for one in before), last)
        gesture, words = module.heard("aspetta", "una sessione al lavoro sulla tappa «2»")
        gesture(walk(tmp_path, ela), *words)
        assert ela.others == [{**ela.now, **last}]


def test_which_question_was_said_yes_to_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The one that comes back is told from it by its number."""
    hands(monkeypatch, "sì")
    one = walk(tmp_path, Ela())
    assert one.consent({"id": "a", "task_id": "t"}) and one.kept["approvata"] == "a"


@pytest.mark.parametrize(
    ("question", "notices", "failures"),
    [
        ({"id": "b", "why": [BACK, NO_POLICY]}, ["10:01:00"], 0),
        ({"id": "a", "why": [BACK, NO_POLICY]}, ["10:01:00"], 1),
        ({"id": "b", "why": [NO_POLICY]}, ["10:01:00"], 1),
        ({"id": "b", "why": [BACK, NO_POLICY]}, [], 1),
        (None, ["10:01:00"], 1),
    ],
)
def test_the_question_that_comes_back_is_another_says_why_and_is_told(
    question: dict[str, Any] | None,
    notices: list[str],
    failures: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = script()
    assert ApprovalOut.model_fields["why"].annotation == tuple[str, ...] | None
    hours = [("SENDING", "09:59:00"), ("MACHINE", "10:02:00")]  # of the first, and of the Mac
    hours += [("SENDING", one) for one in notices]
    told = [{"what": what, "outcome": "KEPT", "since": f"2026-12-28T{at}Z"} for what, at in hours]
    ela = Ela(needs="sending", notices=told)
    monkeypatch.setattr(module, "SILENCE", 0.0)
    push = {"task_id": "t", "capability_id": "github.push", "beyond": ""}
    asked = [] if question is None else [push | question]
    get = ela.get
    monkeypatch.setattr(ela, "get", lambda path: asked if path == "/approvals" else get(path))
    one = walk(tmp_path, ela, approvata="a", scade=GIVEN["until"])

    gesture, words = module.heard(
        "atteso", "la domanda è tornata, dice che il sì è scaduto, e ha un avviso suo"
    )
    gesture(one, *words)

    assert one.diary.failures == failures, "".join(one.diary.lines)


CUT = {"stage": 2, "reason": "project.battery_low"}


@pytest.mark.parametrize(
    ("report", "put_away", "said"),
    [
        (CUT, ["CONTO.txt", "conta.sh"], ["PASSATO"] * 2),
        (CUT, [], ["PASSATO", "FALLITO"]),
        (CUT, None, ["PASSATO", "FALLITO"]),
        (CUT | {"reason": None}, ["CONTO.txt"], ["FALLITO"]),
        (CUT | {"stage": 1}, ["CONTO.txt"], ["FALLITO"]),
        (None, None, ["FALLITO"]),
    ],
    ids=["cut", "nothing in it", "not put away", "over by itself", "another stage", "no report"],
)
def test_a_session_nobody_cut_does_not_pass_for_one_that_was(
    report: dict[str, Any] | None,
    put_away: list[str] | None,
    said: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On 2026-12-27 it ended before ELA looked at the charge, and the piece passed all the same.
    **What it had done is on a name beside the branch**, and the report of a session that the Mac
    cut says no commit (ADR 0084 §8): the dry run of 2026-12-28 looked for one there."""
    module, project = script(), UUID(int=7)
    monkeypatch.setattr(module, "BASE", tmp_path)
    copy = tmp_path / "intera" / "projects" / project.hex / "copy"

    def git(*arguments: str, cwd: Path) -> str:
        assert cwd == copy and arguments[:3] == ("diff-tree", "-r", "--name-only")
        assert arguments[3:] == (f"{module.AWAY}~1", module.AWAY)
        if put_away is None:
            raise module.Halted("git diff-tree: unknown revision")
        return "\n".join(put_away)

    monkeypatch.setattr(module, "git", git)
    one = walk(tmp_path, Ela(reports=[] if report is None else [report]))
    one.keep(progetto=str(project))

    gesture, words = module.heard(
        "atteso", "la sessione della tappa «2» è stata tagliata a metà, e il suo lavoro è messo via"
    )
    gesture(one, *words)

    assert re.findall("PASSATO|FALLITO", (told := " ".join(one.diary.lines))) == said
    assert ("CONTO.txt" in told) == (len(said) == 2 and said[1] == "PASSATO")


def test_what_held_the_work_holds_it_again_after_a_piece_is_taken_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An ELA that is turned on again has the threshold it is born with."""
    module, ela, signs = script(), Ela(), []
    monkeypatch.setattr(module, "alive", lambda *_: 0)
    process = SimpleNamespace(send_signal=signs.append)
    monkeypatch.setattr(ela, "process", process)
    line = "accendi ELA con «il telefono», «GitHub» e «un sì che dura quarantacinque secondi»"
    held, freed = "trattieni il lavoro, come se il disco fosse pieno", "lascia andare il lavoro"
    charge, whole = "porta la soglia della carica al cento per cento", [line, held, freed, line]
    disk = signal.SIGUSR2
    for lines_, sent in (
        *((whole[:2], [disk]), (whole[:3], [disk] * 2), (whole, [])),
        ([line, charge], [signal.SIGUSR1]),
    ):
        blocks = [
            module.base.Block(1, "pezzo", "dura: poco\nsessioni: una\nguardi: niente"),
            module.base.Block(1, "fai", "\n".join(lines_)),
            module.base.Block(1, "mostra", "a che punto è"),
            module.base.Block(1, "rifare", "src/*"),
        ]
        one = walk(tmp_path, ela)
        one.blocks = blocks
        one.memory.piece(1)["riga"] = [2, 0]
        signs.clear()
        ela.on_with.clear()
        one.through()
        assert ela.on_with == [(module.PHONE, module.REMOTE, module.SHORT)]
        assert signs == sent


# A piece that is taken up again ------------------------------------------------------------------


def test_a_piece_cut_in_the_middle_goes_on_from_its_line_with_ela_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module, ela = script(), Ela(needs="answer")
    monkeypatch.setattr(module, "alive", lambda *_: 0)
    blocks = [
        module.base.Block(1, "pezzo", "dura: poco\nsessioni: una\nguardi: niente"),
        module.base.Block(1, "fai", "accendi ELA con «il telefono»\nspegni ELA e riaccendila"),
        module.base.Block(1, "occhio", "Si vede?"),
        module.base.Block(1, "mostra", "a che punto è"),
        module.base.Block(1, "rifare", "src/*"),
    ]
    one = walk(tmp_path, ela)
    one.blocks = blocks
    hands(monkeypatch)
    with pytest.raises(KeyboardInterrupt):
        one.through()
    assert module.Memory(tmp_path / "stato.json").piece(1)["riga"] == [2, 0]

    again = module.Walk(
        1, blocks, module.Memory(tmp_path / "stato.json"), module.Diary(io.StringIO()), ela
    )
    ela.on_with.clear()
    hands(monkeypatch, "sì")
    again.through()

    assert ela.on_with == [("il telefono",)], "as the last line that turned it on said"
    assert again.project == "p", "the project is the one of before"
    assert again.diary.failures == 0 and "Si vede?" in "".join(again.diary.lines)


@pytest.mark.parametrize("ended", ["passato", "fallito", "incompleto"])
def test_a_piece_that_is_over_begins_again_from_nothing(ended: str, tmp_path: Path) -> None:
    """Found by the dry run: launched again after main came in, a piece that had passed took up its
    old project, whose stages were all done, and stopped there (decision 183)."""
    memory = script().Memory(tmp_path / "stato.json")
    memory.piece(1).update(stato=ended, dati={"progetto": "p"}, a="c")
    memory.piece(2).update(stato="cominciato", dati={"progetto": "q"}, riga=[2, 0])
    memory.piece(3).update(stato="cominciato", dati={"progetto": "r"}, riga=[2, 0])

    memory.begin(1, anew=False)
    memory.begin(2, anew=False)
    memory.begin(3, anew=True)

    assert "dati" not in memory.piece(1), "what it knew was of the project of before"
    assert memory.piece(2)["dati"] == {"progetto": "q"}, "one cut in the middle goes on"
    assert "dati" not in memory.piece(3) and "riga" not in memory.piece(3)


def test_what_a_piece_took_of_the_plan_is_every_launch_of_a_session(tmp_path: Path) -> None:
    """The dry run of 2026-12-27 said four sessions of a piece that had launched seven: a report
    puts together one that goes on, and has none for a check."""

    def ended(trade: str, session: str | None, project: str = "p", seconds: float = 60) -> Any:
        said = {"project_id": project, "trade": trade, "session_id": session}
        times = {"seconds": seconds, "slept": 0.0}
        return {"event_type": "PROJECT_SESSION_ENDED", "payload": {**said, **times}}

    rows = [
        ended("PLAN", "one"),
        ended("PLAN", "one"),  # it goes on after an answer, and takes of the plan again
        ended("WORK", "two"),
        ended("CHECK", None, seconds=5),  # the test said no, and no session was launched
        ended("CHECK", "three"),
        ended("PUSH", None),
        ended("WORK", "another's", project="q"),
        {"event_type": "PROJECT_CHANGED", "payload": {"project_id": "p", "fact": "STAGE_CLOSED"}},
    ]
    ela = Ela(needs=None, windows=[], cost="0.0044000000000000002", notices=[{"reason": "JUDGED"}])
    ela.audit = rows

    said = script().used(walk(tmp_path, ela))

    assert "una sessione è partita 4 volte, e 1 per giudicare un avviso" in said
    assert "4.1 minuti" in said and "0.0044 $" in said


# What was there before the piece, and is not of it (decision 237) ---------------------------------


def test_what_it_reads_of_the_spending_is_what_ela_answers_with() -> None:
    read = read_of("spent")

    assert {"month", "spent", "reserved", "open"} <= read <= set(SpendOut.model_fields)


def begun(tmp_path: Path, ela: Ela, line: str = "accendi ELA", number: int = 1) -> Any:
    """A piece at its first line, that turns ELA on: nothing of it is born yet."""
    module = script()
    memory = module.Memory(tmp_path / "stato.json")
    one = module.Walk(number, [], memory, module.Diary(io.StringIO()), ela)
    does(one, "fai", line)
    return one


def does(one: Any, kind: str, line: str) -> None:
    gesture, words = script().heard(kind, line)
    gesture(one, *words)


OF_BEFORE = {**NOTHING_YET, "spent": "0.0004052", "reserved": "0.25", "open": 1}
"""What piece 8 of 2026-12-27 had spent, in the same database, and a call nothing ever closed."""
NEXT_MONTH = {**NOTHING_YET, "month": "2027-01"}


@pytest.mark.parametrize("cut", [False, True], ids=["at one go", "taken up in the middle"])
@pytest.mark.parametrize(
    ("after", "holds"),
    [
        pytest.param({}, True, id="nothing since"),
        pytest.param({"spent": "0.0004053"}, False, id="it spent"),
        pytest.param({"reserved": "0.5", "open": 2}, False, id="a call is open"),
        pytest.param({"spent": "0.2504052", "reserved": "0", "open": 0}, False, id="one closed"),
        pytest.param(NEXT_MONTH, True, id="another month, from zero"),
        pytest.param({**OF_BEFORE, "month": "2027-01"}, False, id="another month, and it spent"),
    ],
)
def test_the_key_of_the_model_answers_only_for_what_it_spent_since_the_piece_began(
    after: dict[str, Any], holds: bool, cut: bool, tmp_path: Path
) -> None:
    """Found in piece 2 on 2026-12-29: the month had what piece 8 had spent two days before."""
    ela = Ela()
    ela.spend = {**OF_BEFORE}
    one = begun(tmp_path, ela)
    one.keep(progetto="p")
    ela.spend |= after
    if cut:
        module = script()
        memory = module.Memory(tmp_path / "stato.json")
        one = module.Walk(1, [], memory, module.Diary(io.StringIO()), ela)
        does(one, "fai", "accendi ELA")

    does(one, "atteso", "la chiave del modello non ha speso niente")

    assert one.diary.failures == (0 if holds else 1), "".join(one.diary.lines)


def test_a_piece_begun_before_the_key_was_looked_at_does_not_say_it_spent_nothing(
    tmp_path: Path,
) -> None:
    """Cut in the middle, and taken up with this script: what the first half spent nobody wrote."""
    one = walk(tmp_path, Ela())
    does(one, "fai", "accendi ELA")

    does(one, "atteso", "la chiave del modello non ha speso niente")

    assert one.diary.skipped_steps and not one.diary.failures
    assert "PASSATO" not in "".join(one.diary.lines)


def test_the_calls_of_a_guided_session_of_another_day_are_not_of_this_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The file is one, and every piece 8 writes at its end: M14.8 would read the model of before,
    and a piece that wrote nothing would pass with the calls of another."""
    module, line = script(), "accendi ELA con «il browser» e «l'effort»"
    monkeypatch.setattr(module, "BASE", tmp_path)
    (tmp_path / "intera").mkdir()
    file = tmp_path / "intera" / "effort.jsonl"
    call = {"model": "of-before", "effort": None, "thinking": None, "max_tokens": 1}
    file.write_text(json.dumps(call) + "\n", encoding="utf-8")
    one = begun(tmp_path, Ela(), line, number=8)

    does(one, "atteso", "l'effort di ogni chiamata è scritto qui")
    assert one.diary.failures == 1, "nothing was called"

    with file.open("a", encoding="utf-8") as more:
        more.write(json.dumps({**call, "model": "of-now"}) + "\n")
    does(one, "atteso", "l'effort di ogni chiamata è scritto qui")
    written = "".join(one.diary.lines)
    assert one.diary.failures == 1 and "of-now" in written and "of-before" not in written


def test_the_bell_answers_only_for_what_rang_since_it_was_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ring of before the wish is not the one of the stage; and a script launched again has a bell
    that counts from nothing, whatever the one of before had counted."""
    module, line = script(), "accendi ELA con «il telefono»"
    monkeypatch.setattr(module.time, "sleep", lambda _: None)
    rang = {"what": "STAGE", "stage": 1, "outcome": "RANG", "reason": "ASKED"}
    ela = Ela(notices=[rang], wishes=[{"words": "avvisami"}])
    one = begun(tmp_path, ela, line)
    one.keep(progetto="p")
    monkeypatch.setattr(ela, "bell", SimpleNamespace(rung=[200]))
    does(one, "fai", "chiedi alla suoneria «avvisami»")

    does(one, "atteso", "il telefono ha suonato per la tappa «1» finita")
    assert one.diary.failures == 1, "ntfy took the notice of before, and not this one"
    ela.bell.rung.append(200)
    does(one, "atteso", "il telefono ha suonato per la tappa «1» finita")
    assert one.diary.failures == 1

    does(one, "fai", "chiudi il progetto al telefono")
    again = SimpleNamespace(rung=[])

    def on(extras: tuple[str, ...]) -> float:
        monkeypatch.setattr(ela, "bell", again)
        return 0.0

    monkeypatch.setattr(ela, "on", on)
    does(one, "fai", line)
    again.rung.append(200)
    later = (datetime.fromisoformat(one.kept["chiuso"]) + timedelta(seconds=9)).isoformat()
    ela.now["notices"] = [a_look(later, "KEPT", later)]
    does(one, "atteso", "da chiuso il telefono non ha suonato")
    assert one.diary.failures == 2, "it rang once while it was closed"


def test_two_noes_are_asked_of_ela_s_own_words_and_a_session_that_gives_up_is_said(
    tmp_path: Path,
) -> None:
    module = script()

    def after(**question: str) -> Any:
        one = walk(tmp_path, Ela(needs="answer", questions=[question]))
        module.two_noes(one)
        return one.diary

    both = " ".join(module.BOTH_NOES)
    assert after(cause="CHECK_FAILED", text=both).ok
    assert after(cause="CHECK_FAILED", text=module.BOTH_NOES[0]).failures
    assert after(cause="STUCK", text=both).failures
    gives_up = after(cause=module.MUST_CHANGE, text="")
    assert not gives_up.failures and gives_up.skipped_steps, "not proved, and not a failure"


# What leaves, and what is taken away -------------------------------------------------------------


def test_the_bell_hands_on_a_notice_of_the_proof_with_nothing_to_touch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[tuple[str, dict[str, Any]]] = []

    class Client:
        def __init__(self, **_: Any) -> None:
            """As the one of httpx."""

        def __enter__(self) -> Client:
            return self

        def __exit__(self, *_: object) -> None:
            """Nothing to close."""

        def post(self, url: str, json: dict[str, Any]) -> Any:
            sent.append((url, json))
            return SimpleNamespace(status_code=200)

    monkeypatch.setattr(httpx, "Client", Client)
    bell = script().Bell("https://ntfy.invalid")
    try:
        notice = {"topic": "t", "title": "ELA", "message": "m", "click": "http://100.64.0.1/"}
        assert bell.hand_on(notice) == 200 and bell.rung == [200]
    finally:
        bell.close()

    kept = {"topic": "t", "title": "ELA — la prova", "message": "m"}
    assert sent == [("https://ntfy.invalid", kept)]


def test_the_file_has_no_key_no_address_of_a_mailbox_and_no_code() -> None:
    key, model = "github" + "_pat_" + "A1" * 20, "sk-" + "ant-" + "a1" * 20
    out = io.StringIO()
    diary = script().Diary(out)
    diary.private.add("100.64.0.9")

    diary.write(f"{key} {model} me@example.org https://claude.ai/oauth/x?code=1 100.64.0.9")

    said = out.getvalue()
    assert said.split() == ["<chiave>", "<chiave>", "<posta>", "<indirizzo", "di", "login>",
                            "<nascosto>"]  # fmt: skip


@pytest.mark.parametrize("stays", ["a stranger", "the login"])
def test_the_folder_of_the_proof_goes_only_if_it_is_all_of_the_proof(
    stays: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, base = script(), tmp_path / "prova"
    monkeypatch.setattr(module, "BASE", base)
    module.credentials().parent.mkdir(parents=True)
    wrong = base / "foto.jpg" if stays == "a stranger" else module.credentials()
    wrong.write_text("x", encoding="utf-8")
    hands(monkeypatch, "sì")
    one = walk(tmp_path, Ela(needs=None))

    with pytest.raises(module.Halted):
        module.deleted(one)
    assert wrong.exists()

    wrong.unlink()
    (base / "intera" / "chiusa").mkdir(parents=True)
    (base / "intera" / "chiusa").chmod(0o500)
    hands(monkeypatch, "no", "sì")
    with pytest.raises(module.Halted):
        module.deleted(one)
    assert base.exists(), "a no leaves it where it is"
    module.deleted(one)
    assert not base.exists()


# What ELA does while Tommaso is being asked something (decision 245) -----------------------------


@pytest.mark.parametrize("outcome", ["RANG", "KEPT"])
@pytest.mark.parametrize("rung", [0, 1])
def test_a_stage_ready_before_the_phone_was_closed_proves_nothing_and_is_no_failure(
    outcome: str, rung: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On 2026-12-29 stage 2 was ready 27 seconds after stage 1, with Tommaso looking at the phone:
    it had rung while the project was open, and the script said that ELA had failed."""
    module, ela = script(), Ela(notices=[a_look(BEFORE, outcome, BEFORE)])
    monkeypatch.setattr(ela, "bell", SimpleNamespace(rung=[200] * rung))
    one = walk(tmp_path, ela, squilli=0, chiuso=CLOSED)

    module.silent(one)

    assert not one.diary.failures and not one.diary.passes
    assert one.diary.skipped_steps and "27 secondi prima" in "".join(one.diary.lines)


@pytest.mark.parametrize(
    ("outcome", "rung", "holds"),
    [("KEPT", 0, True), ("RANG", 0, False), ("RANG", 1, False), ("KEPT", 1, False)],
)
def test_a_stage_ready_after_the_phone_was_closed_must_not_ring(
    outcome: str, rung: int, holds: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, ela = script(), Ela(notices=[a_look(AFTER, outcome)])
    monkeypatch.setattr(ela, "bell", SimpleNamespace(rung=[200] * rung))
    one = walk(tmp_path, ela, squilli=0, chiuso=CLOSED)

    module.silent(one)

    assert (one.diary.failures, bool(one.diary.passes)) == (int(not holds), holds)


@pytest.mark.parametrize(("rang_at", "holds"), [(AFTER, True), (BEFORE, False)])
def test_the_ring_of_another_project_is_not_of_the_one_that_was_closed(
    rang_at: str, holds: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bell is one, of the whole ELA of the proof: a notice put off by another piece rings at
    its hour, whatever this one is doing."""
    module, ela = script(), Ela(notices=[a_look(AFTER, "KEPT")])
    ela.others = [{"id": "p", "state": "waits"}, {"id": "q", "state": "waits"}]
    theirs = {**NOW, "notices": [a_look(BEFORE, "RANG", rang_at)]}
    mine = ela.get
    monkeypatch.setattr(ela, "get", lambda path: theirs if path == "/projects/q" else mine(path))
    monkeypatch.setattr(ela, "bell", SimpleNamespace(rung=[200]))
    one = walk(tmp_path, ela, squilli=0, chiuso=CLOSED)

    module.silent(one)

    assert (one.diary.failures == 0) is holds


def test_a_ring_of_the_closed_project_for_something_else_is_a_ring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Closed to the phone, it rings for nothing: not for the stage to look at, nor for the rest."""
    other = {**a_look(AFTER, "RANG"), "what": "MACHINE"}
    module, ela = script(), Ela(notices=[a_look(AFTER, "KEPT"), other])
    ela.others = [{"id": "p", "state": "waits"}]
    monkeypatch.setattr(ela, "bell", SimpleNamespace(rung=[200]))
    one = walk(tmp_path, ela, squilli=0, chiuso=CLOSED)

    module.silent(one)

    assert one.diary.failures == 1


def test_the_instant_it_was_closed_is_the_one_ela_had_already_closed_it(tmp_path: Path) -> None:
    """After ELA's answer, and not before: what is ready meanwhile was ready before."""
    ela, asked = Ela(), []
    one = walk(tmp_path, ela)
    told = ela.do
    ela.do = lambda *words: (told(*words), asked.append(datetime.now(UTC)))  # type: ignore[method-assign]

    does(one, "fai", "chiudi il progetto al telefono")

    assert asked[0] <= datetime.fromisoformat(one.kept["chiuso"]) <= datetime.now(UTC)


def test_what_it_reads_of_a_notice_is_what_ela_answers_with() -> None:
    read = read_of("telling")

    assert {"what", "outcome", "since", "at"} <= read <= set(NoticeOut.model_fields)


SETS_UP = (
    "chiudi il progetto al telefono",
    "ferma il progetto appena il suo server è acceso",
    "porta la soglia della carica al cento per cento",
    "trattieni il lavoro, come se il disco fosse pieno",
    "lascia andare il lavoro",
)
"""What the script does to an ELA that is working, so that what comes next finds it that way."""
ASKS_TOMMASO = ("mano", "occhio", "mostra")


def asked_before(blocks: list[Any], line: str) -> list[str]:
    """What Tommaso is asked between the last thing that was waited for, or his last word to ELA,
    and ``line``: as long as he takes, ELA goes on."""
    flat = [(block.kind, one) for block in blocks for one in block.lines]
    before = flat[: next(at for at, (_, one) in enumerate(flat) if one == line)]
    since = max(at for at, (kind, _) in enumerate(before) if kind in ("aspetta", "tocca"))
    return [one for kind, one in before[since:] if kind in ASKS_TOMMASO]


@pytest.mark.parametrize("line", SETS_UP)
def test_what_the_script_sets_up_is_there_before_tommaso_is_asked_anything(line: str) -> None:
    there = [blocks for blocks in pieces().values() if any(line in one.lines for one in blocks)]

    assert there
    assert [asked_before(blocks, line) for blocks in there] == [[]] * len(there)


def test_a_question_before_what_the_script_sets_up_is_found() -> None:
    """The negative case: piece 4 as it was until 2026-12-29."""
    block, line = script().base.Block, SETS_UP[0]
    was = [block(4, "aspetta", "la tappa «1» finita"), block(4, "mano", "Guarda il telefono.")]

    assert asked_before([*was, block(4, "fai", line)], line) == ["Guarda il telefono."]


# An enrolment that is missing (decision 244) -----------------------------------------------------


class Enrols(Ela):
    """An ELA that gives codes, and whose devices are the ones somebody enrolled with them."""

    def __init__(self, *at_the_code: int, before: int = 0) -> None:
        super().__init__(needs="answer")
        self.at_the_code, self.codes = at_the_code, 0
        self.port = 1
        self.devices = [{"id": f"old-{at}", "role": "COMPANION"} for at in range(before)]

    def command(self, *words: str) -> Said:
        self.told.append(words)
        return Said(json.dumps({"code": f"code-{self.codes}"}))

    def do(self, *words: str) -> Any:
        self.codes += 1
        return super().do(*words)

    def get(self, path: str) -> Any:
        if path == "/devices" and self.codes in self.at_the_code:
            return [*self.devices, {"id": "new", "role": "COMPANION"}]
        return super().get(path)


ENROLS = (
    "mostra: il codice per «il telefono»",
    "mano: Iscriviti.",
    "atteso: «il telefono» è iscritto",
    "mostra: a che punto è",
)


def test_an_enrolment_that_is_missing_goes_back_to_the_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On 2026-12-29 it stopped the piece and said «launch it again, and I give you the code
    again»: it did not, because the piece went on from the check."""
    module, ela = script(), Enrols(3)
    monkeypatch.setattr(module, "tailnet_host", lambda: "mac.example")
    hands(monkeypatch, "", "", "")

    code, ended = goes(module, ela, tmp_path, monkeypatch, *ENROLS)

    assert code == 0 and ela.codes == 3
    assert ended.said.count("TOCCA A TE") == 3 and "FERMATO" not in ended.said


def test_a_piece_taken_up_at_the_check_goes_back_to_the_code_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, ela = script(), Enrols(1)
    monkeypatch.setattr(module, "tailnet_host", lambda: "mac.example")
    (tmp_path / "prova").mkdir()
    memory = module.Memory(tmp_path / "prova" / "stato-intera.json")
    memory.piece(1).update(stato="cominciato", riga=[3, 0], a="c")
    memory.save()
    hands(monkeypatch, "")

    code, ended = goes(module, ela, tmp_path, monkeypatch, *ENROLS)

    assert code == 0 and ela.codes == 1 and ended.said.count("TOCCA A TE") == 1


@pytest.mark.parametrize(("word", "codes"), [("sì", 1), ("no", 2)])
def test_an_enrolment_of_before_counts_only_if_its_page_is_there(
    word: str, codes: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The devices are those of every piece of every day: one that was enrolled two hours ago says
    nothing of the window that is open now."""
    module, ela = script(), Enrols(2, before=1)
    monkeypatch.setattr(module, "tailnet_host", lambda: "mac.example")
    hands(monkeypatch, "", word, "")

    code, ended = goes(module, ela, tmp_path, monkeypatch, *ENROLS)

    assert code == 0 and ela.codes == codes, ended.said


def enrolments(blocks: list[Any]) -> list[tuple[str, str]]:
    """Of each enrolment a piece checks, who it is of and what the hands are told between the line
    that shows the code and the check; no words, where that line is not the one before them."""
    found = []
    for at, block in enumerate(blocks):
        for line in block.lines:
            if block.kind == "atteso" and (one := re.fullmatch(r"«(.+)» è iscritto", line)):
                shows, told = blocks[at - 2], blocks[at - 1]
                follows = shows.lines == [f"il codice per «{one[1]}»"] and told.kind == "mano"
                found.append((one[1], " ".join(told.lines) if follows else ""))
    return found


def test_the_hands_are_told_every_gesture_of_an_enrolment() -> None:
    found = {number: enrolments(blocks) for number, blocks in pieces().items()}
    told = [words for ones in found.values() for _, words in ones]

    assert {number: [who for who, _ in ones] for number, ones in found.items() if ones} == {
        2: ["il Command Center"],
        4: ["il telefono"],
        5: ["il telefono", "il Command Center"],
    }
    for gesture in ("in incognito", "http://", "codice", "«Arruola questo browser»", "Invio"):
        assert all(gesture in one for one in told), gesture
    assert all("solo quando" in one and "pagina iniziale" in one for one in told)


def test_the_button_the_guide_names_is_the_one_the_pages_have() -> None:
    for app in ("ios", "command-center"):
        page = (ROOT / "apps" / app / "enrol.html").read_text(encoding="utf-8")
        assert ">Arruola questo browser</button>" in page
