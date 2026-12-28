"""The proof by hand of M4.3b (``docs/GETTING_STARTED.md`` §41) and its script, kept together.

``scripts/prova_m4_3b.py`` reads §41 with the reader of M6.3c; here the same reader reads it, and
**the same script** walks its steps 3, 4 and 5 against an ELA built by ``build`` in this process, on
a clock the test moves: a line of the guide reaches ``ela`` through Typer instead of a shell, the
seventy seconds are the clock's, and the yes of the phone is given on the phone's own page.

What step 1 and step 2 require of the world is asked of worlds built here: **a detached head**, in
a repository of git of this test — the proof is made with ``git checkout --detach``, where ``@{u}``
has no answer —, a database at the head, behind it and ahead of it, and an ELA with a question
waiting, without a phone, with the hour of a yes and not a minute.
"""

from __future__ import annotations

import asyncio
import importlib.util
import io
import os
import re
import subprocess
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from alembic import command
from alembic.util.exc import CommandError
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text

from ela.api.app import create_app
from ela.cli import client as cli_client
from ela.composition import build
from ela.composition.settings import Settings
from ela.testing.fakes import FakeClock, FakePower
from tests.api.support import AUTHORIZED, BASE
from tests.api.test_companion import DECLARED, ORIGIN, code_for
from tests.cli.support import LoopTransport
from tests.cli.test_section_22_on_the_cli import in_this_process
from tests.composition.support import (
    _only_the_declared_environment,  # noqa: F401 — the fixture
    create_schema,
    declare,
)
from tests.infrastructure.persistence.test_migrations import config_for
from tests.script_fences import Named

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prova_m4_3b.py"
STEPS = {
    1: ["richiede"],
    2: ["mano", "richiede"],
    3: ["comando", "atteso", "richiede", "comando", "atteso", "assente", "sì", "atteso"],
    4: ["aspetta", "comando", "atteso"],
    5: ["comando", "atteso", "mano", "occhio", "mano", "comando", "atteso"],
}
EXPIRED = "you said yes to this step, and that yes has expired: it lasted 1 minute from your answer"


@cache
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("prova_m4_3b", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def todo() -> dict[int, list[Any]]:
    module = script()
    found: dict[int, list[Any]] = module.base.steps(
        module.base.blocks(module.GUIDE.read_text(encoding="utf-8"), module.HEADING)
    )
    return found


def never_asked(question: str) -> str:
    raise AssertionError(f"nothing is asked here, and this asked {question!r}")


def proof(ask: Callable[[str], str] = never_asked, task_id: str | None = None) -> Any:
    module = script()
    return module.Proof(module.base.Report(io.StringIO()), ask, task_id)


# ----------------------------------------------------------------------------------------
# The section and the script
# ----------------------------------------------------------------------------------------


def test_section_41_has_the_steps_and_the_kinds_of_the_script() -> None:
    module = script()
    assert {number: [one.kind for one in its] for number, its in todo().items()} == STEPS
    assert set(module.DO) == set(module.KINDS)
    assert {kind for kinds in STEPS.values() for kind in kinds} == set(module.KINDS)


def test_every_requirement_of_the_section_is_one_the_script_checks_and_no_other() -> None:
    lines = [
        line
        for its in todo().values()
        for block in its
        if block.kind == "richiede"
        for line in block.lines
    ]
    assert lines == list(script().REQUIRED)


def test_a_requirement_nobody_checks_is_refused() -> None:
    module = script()
    with pytest.raises(ValueError, match="is not in the vocabulary of richiede"):
        module.requirements(1, module.base.Block(1, "richiede", "la luna è piena"), proof())


def test_the_wait_outlasts_the_minute_that_section_41_gives_a_yes() -> None:
    module = script()
    (wait,) = [block for block in todo()[4] if block.kind == "aspetta"]
    assert int(wait.body) > module.SECONDS
    served = [line for block in todo()[2] for line in block.lines if "ela serve" in line]
    assert served == [f"ELA_AUTHORIZATION_TTL_SECONDS={module.SECONDS} uv run ela serve"]


# ----------------------------------------------------------------------------------------
# The guard of every ``ela task run``
# ----------------------------------------------------------------------------------------


def test_the_last_line_says_what_the_guide_says_at_the_end_in_the_same_order() -> None:
    module = script()
    section = module.GUIDE.read_text(encoding="utf-8").split(module.HEADING, 1)[1]
    end = section.split("**Alla fine, comunque sia andata**", 1)[1].split("\n## ", 1)[0]
    commands = end.split("```\n")[1].splitlines()

    assert commands == ["git checkout -", "uv sync --locked", "uv run ela serve"]
    assert commands == re.findall("|".join(map(re.escape, commands)), module.AFTER)
    for said in (" ".join(end.split()).replace("**", ""), module.AFTER):
        assert "riaccendila, se prima era accesa, senza la variabile" in said


def test_every_task_run_has_its_guard_and_nothing_else_has(monkeypatch: pytest.MonkeyPatch) -> None:
    module = script()
    asked: list[tuple[str, float | None]] = []

    def run(line: str, limit: float | None = None) -> Any:
        asked.append((line, limit))
        return subprocess.CompletedProcess(line, 0, '{"id": "t"}', "")

    monkeypatch.setattr(module.base, "run", run)
    monkeypatch.setattr(module, "the_question", lambda proof: {"id": "a"})
    one = proof(task_id="t")
    for its in todo().values():
        for block in its:
            if block.kind in ("comando", "sì"):
                module.commands(block.step, block, one)

    guarded = [line for line, limit in asked if limit == 120]
    assert guarded == ["uv run ela task run t"] * 2, asked
    assert all(limit is None for line, limit in asked if line not in guarded)


def test_a_run_past_its_guard_fails_the_step_and_stops_the_proof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = script()

    def run(line: str, limit: float | None = None) -> Any:
        raise module.base.Overdue(line, limit or 0)

    monkeypatch.setattr(module.base, "run", run)
    one = proof(task_id="t")
    with pytest.raises(module.base.Stop, match="non è tornato in 120 s"):
        module.commands(4, todo()[4][1], one)
    assert one.report.failures == 1


def test_a_command_that_ends_in_an_error_fails_the_step_and_stops_the_proof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = script()
    monkeypatch.setattr(
        module.base, "run", lambda line, limit=None: subprocess.CompletedProcess(line, 1, "", "no")
    )
    one = proof(task_id="t")
    with pytest.raises(module.base.Stop, match="esce con 1"):
        module.commands(4, todo()[4][1], one)
    assert one.report.failures == 1 and "    | no" in one.report.lines


# ----------------------------------------------------------------------------------------
# Step 1: the commit, with a detached head, and the tree
# ----------------------------------------------------------------------------------------

ONLY_HERE = "git, in the repository of this test: the script's own questions, for real"


def git(folder: Path, *arguments: str) -> str:
    """Git for the test, without the identity or the configuration of whoever runs the suite."""
    named = ("-c", "user.name=prova", "-c", "user.email=prova@example.com")
    done = subprocess.run(
        ["git", *named, *arguments],
        cwd=folder,
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "LC_ALL": "C"},
    )
    return done.stdout.strip()


@dataclass(frozen=True)
class Clone:
    """A clone of an ``origin`` whose branch has two commits, and the two of them."""

    folder: Path
    origin: Path
    first: str
    last: str


@pytest.fixture
def clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script_may: Named) -> Clone:
    module = script()
    remote, branch = module.BRANCH.split("/", 1)
    for arguments in (("fetch", "--quiet", remote), ("rev-parse", "HEAD")):
        script_may.launch("git", *arguments, why=ONLY_HERE)
    script_may.launch("git", "rev-parse", f"refs/remotes/{module.BRANCH}", why=ONLY_HERE)
    origin, folder = tmp_path / "origin", tmp_path / "clone"
    origin.mkdir()
    git(origin, "init", "--quiet", "--initial-branch", branch)
    commits = []
    for text_ in ("uno", "due"):
        (origin / "file.txt").write_text(text_, encoding="utf-8")
        git(origin, "add", "file.txt")
        git(origin, "commit", "--quiet", "--message", text_)
        commits.append(git(origin, "rev-parse", "HEAD"))
    git(tmp_path, "clone", "--quiet", str(origin), str(folder))
    monkeypatch.setattr(module, "ROOT", folder)
    return Clone(folder, origin, *commits)


def test_a_detached_head_on_the_last_commit_of_the_branch_is_on_the_branch(clone: Clone) -> None:
    """**The case of the proof** (point 27 of the block 22–31): the head is detached, git has no
    upstream to give — the question ``on_origin`` of ``prova_m14_2`` asks —, and the script answers
    all the same."""
    git(clone.folder, "checkout", "--quiet", "--detach", script().BRANCH)
    with pytest.raises(subprocess.CalledProcessError) as no_upstream:
        git(clone.folder, "rev-parse", "@{u}")
    assert "HEAD does not point to a branch" in no_upstream.value.stderr

    assert script().off_the_branch(proof()) is None


def test_a_detached_head_behind_the_branch_is_said_with_the_two_commits(clone: Clone) -> None:
    git(clone.folder, "checkout", "--quiet", "--detach", clone.first)

    wrong = script().off_the_branch(proof())

    assert wrong is not None and clone.first[:7] in wrong and clone.last[:7] in wrong


def test_the_script_fetches_before_it_compares(clone: Clone) -> None:
    """A commit pushed after the checkout: without the fetch the two would still agree."""
    git(clone.folder, "checkout", "--quiet", "--detach", script().BRANCH)
    git(clone.origin, "commit", "--quiet", "--allow-empty", "--message", "tre")

    wrong = script().off_the_branch(proof())

    assert wrong is not None and git(clone.origin, "rev-parse", "HEAD")[:7] in wrong


def test_a_branch_that_is_not_on_origin_stops_the_proof_with_what_git_said(clone: Clone) -> None:
    module = script()
    git(clone.folder, "checkout", "--quiet", "--detach", module.BRANCH)
    git(clone.folder, "update-ref", "-d", f"refs/remotes/{module.BRANCH}")
    git(clone.origin, "branch", "--move", "un-altro")

    with pytest.raises(module.base.Stop, match=r"refs/remotes/origin/m4\.3b-un-si-che-scade"):
        module.requirements(
            1, module.base.Block(1, "richiede", f"il commit è quello di {module.BRANCH}"), proof()
        )


@pytest.mark.parametrize("printed", ["", " M src/ela/domain.py\n?? nota.txt\n"])
def test_a_tree_with_something_in_it_is_said(monkeypatch: pytest.MonkeyPatch, printed: str) -> None:
    module = script()
    monkeypatch.setattr(module, "git", lambda *arguments: printed.strip())

    wrong = module.dirty(proof())

    assert (wrong is None) == (not printed)
    assert wrong is None or "nota.txt" in wrong


# ----------------------------------------------------------------------------------------
# Step 1: the database
# ----------------------------------------------------------------------------------------


def alembic_current(db: Path) -> Callable[..., subprocess.CompletedProcess[str]]:
    """``uv run alembic current`` as this machine would answer for ``db``: alembic's own words."""

    def run(line: str, limit: float | None = None) -> subprocess.CompletedProcess[str]:
        assert line == "uv run alembic current"
        said, config = io.StringIO(), config_for(db)
        config.stdout = said
        try:
            command.current(config)
        except CommandError as error:
            return subprocess.CompletedProcess(line, 255, "", f"FAILED: {error}\n")
        return subprocess.CompletedProcess(line, 0, said.getvalue(), "")

    return run


def test_a_database_at_the_head_passes_and_one_behind_or_ahead_of_the_code_is_said(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Ahead is the case of this proof: the migrations of another branch, on the database the ELA
    of this code would open and start on."""
    module, db = script(), tmp_path / "ela.db"
    monkeypatch.setattr(module.base, "run", alembic_current(db))
    command.upgrade(config_for(db), "0014")
    behind = module.off_the_head(proof())
    command.upgrade(config_for(db), "head")
    at_the_head = module.off_the_head(proof())
    engine = create_engine(f"sqlite:///{db.as_posix()}")
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = '9999'"))
    engine.dispose()
    ahead = module.off_the_head(proof())

    assert at_the_head is None
    assert behind == "dice «0014»"
    assert ahead is not None and "9999" in ahead


def test_a_database_with_no_migration_at_all_is_said(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(script().base, "run", alembic_current(tmp_path / "ela.db"))
    assert script().off_the_head(proof()) == "dice «niente»"


# ----------------------------------------------------------------------------------------
# Steps 2 to 5, against an ELA
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Served:
    """An ELA in this process on a clock the test moves, with the phone's browser over it."""

    clock: FakeClock
    client: AsyncClient
    phone: AsyncClient


@asynccontextmanager
async def served(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, seconds: int, phone: bool = True
) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path, ELA_AUTHORIZATION_TTL_SECONDS=str(seconds))
    settings = Settings.load()
    await create_schema(settings.persistence.db_url)
    clock = FakeClock(datetime.now(UTC))
    ela = await build(settings, clock=clock, power=FakePower())
    application = create_app(ela)
    transport = LoopTransport(application, asyncio.get_running_loop())
    monkeypatch.setattr(
        cli_client, "connect", lambda: cli_client.open_client(settings.api, transport=transport)
    )
    monkeypatch.setattr(script().base, "run", lambda line, limit=None: in_this_process(line))
    monkeypatch.setattr(
        script().time, "sleep", lambda seconds: clock.advance(timedelta(seconds=seconds))
    )
    try:
        async with (
            application.router.lifespan_context(application),
            AsyncClient(
                transport=ASGITransport(app=application), base_url=BASE, headers=AUTHORIZED
            ) as client,
            AsyncClient(transport=ASGITransport(app=application), base_url=BASE) as browser,
        ):
            if phone:
                enrolled = await browser.post(
                    "/companion/enroll",
                    data={"code": await code_for(client), **DECLARED},
                    headers=ORIGIN,
                )
                assert enrolled.status_code == 303, enrolled.text
            yield Served(clock, client, browser)
    finally:
        await ela.aclose()


class Tommaso:
    """What answers the script in a walk: Enter and yes at the keyboard, and the phone in hand."""

    def __init__(self, world: Served, *, says: str = "s") -> None:
        self.world, self.says = world, says
        self.loop = asyncio.get_running_loop()
        self.page = ""
        self.asked: list[str] = []

    def __call__(self, question: str) -> str:
        self.asked.append(question)
        hands = sum("Premi Invio" in one for one in self.asked)
        if "Premi Invio" not in question:
            return self.says
        if question.startswith("[5]"):
            step = self.reads if hands == 1 else self.answers
            asyncio.run_coroutine_threadsafe(step(), self.loop).result(timeout=30)
        return ""

    async def question(self) -> str:
        (found,) = (await self.world.client.get("/approvals")).json()
        return str(found["id"])

    async def reads(self) -> None:
        shown = await self.world.phone.get(f"/companion/approval?id={await self.question()}")
        assert shown.status_code == 200, shown.text
        self.page = shown.text

    async def answers(self) -> None:
        said = await self.world.phone.post(
            "/companion/answer", data={"id": await self.question(), "answer": "yes"}, headers=ORIGIN
        )
        assert said.status_code == 303, said.text


async def walked(one: Any, numbers: tuple[int, ...]) -> list[str]:
    """The steps, walked by the script off the loop: it is synchronous, and the CLI reaches the
    application on this one."""
    module, steps = script(), todo()

    def walk() -> None:
        module.base.walk(
            one.report,
            {number: steps[number] for number in numbers},
            lambda number, its: module.a_step(number, its, one),
        )

    await asyncio.to_thread(walk)
    return list(one.report.lines)


async def test_steps_3_to_5_pass_and_the_phone_says_why(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, seconds=script().SECONDS) as world:
        tommaso = Tommaso(world)
        one = proof(tommaso)
        lines = await walked(one, (3, 4, 5))

    assert one.report.ok, "\n".join(lines)
    assert "Perché te lo chiedo" in tommaso.page and EXPIRED in tommaso.page
    assert "scrivere la nota del primo task" in tommaso.page, "the name step 5 looks for"
    assert "[4] aspetto 70 secondi: il sì scade" in lines


async def test_a_yes_still_good_fails_step_4_and_stops_the_proof(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The negative case of the whole proof, and what the code of before the branch would show: the
    run after the wait completes, because the yes had not expired."""
    async with served(monkeypatch, tmp_path, seconds=script().SECONDS) as world:
        monkeypatch.setattr(script().time, "sleep", lambda seconds: None)
        one = proof(Tommaso(world))
        lines = await walked(one, (3, 4, 5))

    assert one.report.failures == 1 and one.report.stopped is not None
    assert one.report.stopped[0] == 4 and "waiting_approval" in one.report.stopped[1]
    assert not any("passo 5" in line for line in lines)


async def test_an_ela_whose_yes_lasts_an_hour_stops_the_proof_before_the_yes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, seconds=3600) as world:
        tommaso = Tommaso(world)
        one = proof(tommaso)
        lines = await walked(one, (3, 4, 5))

    assert one.report.stopped is not None and one.report.stopped[0] == 3
    assert "dice 3600 secondi" in one.report.stopped[1], "\n".join(lines)
    assert one.report.failures == 0 and tommaso.asked == []


async def test_a_no_at_the_keyboard_stops_the_proof(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, seconds=script().SECONDS) as world:
        one = proof(Tommaso(world, says="n"))
        await walked(one, (3, 4, 5))
        waiting = (await world.client.get("/approvals")).json()

    assert one.report.stopped == (3, script().SAID_NO)
    assert len(waiting) == 1, "a no to the script is not a no to ELA"


async def test_step_2_passes_on_an_ela_with_a_phone_and_no_question(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, seconds=script().SECONDS) as world:
        one = proof(Tommaso(world))
        lines = await walked(one, (2,))

    assert one.report.ok, "\n".join(lines)
    for what in todo()[2][1].lines:
        assert f"[2] PASSATO: {what}" in lines


async def test_step_2_stops_without_a_phone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, seconds=script().SECONDS, phone=False) as world:
        one = proof(Tommaso(world))
        await walked(one, (2,))

    assert one.report.stopped is not None and "arruolalo" in one.report.stopped[1]


async def test_step_2_stops_with_a_question_waiting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, seconds=script().SECONDS) as world:
        await walked(proof(Tommaso(world, says="n")), (3,))
        one = proof(Tommaso(world))
        await walked(one, (2,))

    assert one.report.stopped is not None and "ne aspettano 1" in one.report.stopped[1]


def test_step_2_stops_with_a_node_available(monkeypatch: pytest.MonkeyPatch) -> None:
    module = script()
    here = module.base.this_machine()
    register = [
        {"id": here, "role": "WORKER", "available": True, "revoked_at": None},
        {"id": "pc", "role": "WORKER", "available": True, "revoked_at": None},
    ]

    class Registered:
        def get(self, path: str) -> Any:
            return register

        def close(self) -> None:
            return None

    monkeypatch.setattr(module.base, "Api", Registered)
    assert module.a_node(proof()) is not None
    register.pop()
    assert module.a_node(proof()) is None


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


def test_the_proof_that_stops_at_step_1_says_it_in_the_file_and_reminds_the_variable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()

    def no_git(*arguments: str) -> str:
        raise RuntimeError("git fetch: could not read from remote repository")

    monkeypatch.setattr(module, "git", no_git)
    out = tmp_path / "prova.txt"

    assert module.main(["--out", str(out)], ask=never_asked) == 1

    written = out.read_text(encoding="utf-8")
    assert "[1] FERMATO: la prova richiede «il commit è quello di" in written
    assert "could not read from remote repository" in written
    assert "passo 2" not in written and module.AFTER in written
