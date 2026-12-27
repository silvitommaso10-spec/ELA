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
import signal
import sys
from functools import cache
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from ela.api.schemas import GitHubOut, ProjectDetail
from ela.composition import Settings
from ela.domain import LegTrade, NoticeOutcome, NoticeReason, NoticeWhat, NoticeWord, QuestionCause
from ela.executive import moves
from ela.infrastructure.machine.fences.profile import FenceKind
from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture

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
        ("sessioni: da quattro a sei\n", "", "un pezzo dice"),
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
    names = [one.relative_to(ROOT).as_posix() for one in (ROOT / "src").rglob("*") if one.is_file()]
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
    assert {"STAGE", "LOOK"} <= set(NoticeWhat.__members__)
    assert "RANG" in NoticeOutcome.__members__ and "COULD_WAIT" in NoticeWord.__members__
    assert {"ASKED", "JUDGED"} <= set(NoticeReason.__members__)
    assert "server" in [one.value for one in FenceKind]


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


def test_the_bent_ela_starts_nowhere_but_in_the_folder_of_the_proof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ELA_DB_URL", "sqlite:///./ela.db")

    with pytest.raises(SystemExit, match="non è quello della prova"):
        script().bent(["serve"])


async def test_the_bent_ela_changes_two_things_and_keeps_no_word_of_a_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ela.cli import app
    from ela.executive import ground
    from ela.providers.anthropic.gateway import AnthropicGateway

    module, passed, serving = script(), [], []
    before = signal.getsignal(signal.SIGUSR1)

    async def forward(self: Any, admission: Any, body: bytes, beta: str | None) -> str:
        passed.append((admission, body, beta))
        return "the answer"

    monkeypatch.setattr(module, "BASE", tmp_path)
    monkeypatch.setattr(ground, "CHARGE_LEAST", ground.CHARGE_LEAST)
    monkeypatch.setattr(AnthropicGateway, "forward", forward)
    monkeypatch.setattr(app, "main", lambda: serving.append(list(sys.argv)))
    monkeypatch.setattr(sys, "argv", ["prova"])
    monkeypatch.setenv("ELA_DB_URL", f"sqlite:///{tmp_path}/intera/ela.db")
    monkeypatch.setenv("PROVA_EFFORT", str(tmp_path / "effort.jsonl"))
    try:
        module.bent(["serve"])
        assert serving == [["ela", "serve"]] and ground.CHARGE_LEAST < 100
        signal.raise_signal(signal.SIGUSR1)
        assert ground.CHARGE_LEAST == 100
    finally:
        signal.signal(signal.SIGUSR1, before)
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
}
STAGE = {"number": 1, "state": "now", "pages": ["la pagina"], "tests": "true", "criterion": "sì"}
NOW = {
    "state": "waits for you",
    "what": "x",
    "why": "",
    "reason": "project.not_answered",
    "model": None,
    "done": 0,
    "stages": 1,
    "questions": [QUESTION],
    "roadmap": [STAGE],
    "github": {"asks": "t", "repository": "me/page", "branch": "ela/p"},
}
YESES = ("approve", "--confirm", "resume")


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

    def get(self, path: str) -> Any:
        if path == "/approvals":
            return [{"id": "a", "task_id": "t", "capability_id": "github.push", "beyond": ""}]
        if path.startswith("/audit"):
            return self.audit
        return [] if path == "/devices" else self.now

    def command(self, *words: str) -> Said:
        self.told.append(words)
        return Said(json.dumps({"taken": "words", "what": "", "models": [{"id": "m"}]}))

    def do(self, *words: str) -> Any:
        return json.loads(self.command(*words).stdout)

    def off(self) -> str:
        return "spenta"

    def on(self, extras: tuple[str, ...]) -> float:
        self.on_with.append(extras)
        return 0.0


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

    gesture(walk(tmp_path, ela), *words)

    assert sent in ela.told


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
    module.deleted(one)
    assert not base.exists()
