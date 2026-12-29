"""The proof by hand of M14.1d (``docs/GETTING_STARTED.md`` §42) and its script, kept together.

``scripts/prova_m14_1d.py`` reads §42 with the reader of M6.3c; here the same reader reads it, and
**the same script** walks its steps 2 to 4 against an ELA built by ``build`` in this process: the
calls of ``model.complete`` answered by the client double, the session of step 3 by the fake Claude
Code of ``tests/api/guided.py`` through the real gateway, the PC of step 4 by a node enrolled
through the routes. No socket is opened, and nothing is spent.

**The numbers of the section are the function's**, worked out here; and each comparison of the
script has its negative case: a call billed past its count, a request heavier than its weight, a
question that says another amount — which gets no yes —, a session that spent more than it could.
"""

from __future__ import annotations

import asyncio
import io
import json
import re
import subprocess
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from ela.api.schemas import OverrunOut
from ela.cli import client as cli_client
from ela.executive.spending import dollars, worst_said
from ela.ports import WorstCases
from ela.providers.anthropic.counting import MARGIN_TOKENS
from ela.providers.anthropic.models import HAIKU_5_5, SONNET_5_6
from ela.testing.fakes import FakeClock, FakeIdGenerator
from ela.tools import ModelCompleteTool
from tests.api import guided as an_ela
from tests.api.guided import Guided, Script, gesture, known_call
from tests.cli.support import LoopTransport
from tests.cli.test_section_22_on_the_cli import in_this_process
from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture
from tests.docs.test_prova_eyes import loaded
from tests.docs.test_prova_m14_8 import ONLY_HERE, Clock, Tommaso, a_clone, git
from tests.providers.support import answer, make_provider, timeout_error
from tests.routing.support import routing_for
from tests.script_fences import Named

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prova_m14_1d.py"
PLACEHOLDER = re.compile(r"<[^>\s][^>]*>")
MARKER = re.compile(r"<!-- prova: (\d+)\.(\w+) -->")
STEPS = {
    1: ["mano", "scrivi", "richiede"],
    2: ["comando", "atteso", "comando", "chiamata", "conto", "atteso", "spesa"],
    3: [
        *("comando", "atteso", "mostra", "atteso", "occhio"),
        *("comando", "sessione", "conto", "spesa"),
    ],
    4: [
        *("mano", "richiede", "comando", "atteso", "comando", "atteso", "guarda"),
        *("comando", "atteso", "chiamata", "conto", "spesa"),
    ],
}


OVERRUN = OverrunOut(at=datetime(2026, 12, 30, tzinfo=UTC), model=HAIKU_5_5, tokens=7)
"""What ``GET /spend`` says once a call has passed its count: the form of the route, not a copy."""


@cache
def script() -> ModuleType:
    return loaded(SCRIPT)


def test_the_script_and_its_siblings_are_one_world() -> None:
    module = script()
    assert module.models.base is module.base and module.guided.base is module.base


def section() -> str:
    module = script()
    return str(module.base.section(module.GUIDE.read_text(encoding="utf-8"), module.HEADING))


def flat() -> str:
    return " ".join(section().split())


def todo() -> dict[int, list[Any]]:
    module = script()
    found: dict[int, list[Any]] = module.base.steps(
        module.base.blocks(module.GUIDE.read_text(encoding="utf-8"), module.HEADING)
    )
    return found


def bodies(kind: str, step: int | None = None) -> list[str]:
    return [
        block.body
        for number, blocks in todo().items()
        for block in blocks
        if block.kind == kind and step in (None, number)
    ]


def never_asked(question: str) -> str:
    raise AssertionError(f"nothing is asked here, and this asked {question!r}")


def proof(ask: Callable[[str], str] = never_asked) -> Any:
    module = script()
    return module.Proof(module.base.Report(io.StringIO()), ask, "")


# ----------------------------------------------------------------------------------------
# The section and the script
# ----------------------------------------------------------------------------------------


def test_section_42_has_the_steps_and_the_kinds_of_the_script() -> None:
    module = script()
    assert {number: [one.kind for one in its] for number, its in todo().items()} == STEPS
    assert set(module.DO) == set(module.KINDS)
    assert {kind for kinds in STEPS.values() for kind in kinds} == set(module.KINDS)
    assert len(MARKER.findall(section())) == sum(len(kinds) for kinds in STEPS.values()), (
        "a marker the reader did not take: it is not right above a fenced block"
    )


def test_every_requirement_of_the_section_is_one_the_script_checks_and_no_other() -> None:
    module = script()
    lines = [line for body in bodies("richiede") for line in body.splitlines()]

    assert sorted(lines) == sorted(module.REQUIRED)
    assert set(bodies("richiede", 4)[0].splitlines()) == module.models.WAITED, "waited for"


def test_every_placeholder_is_one_the_script_fills() -> None:
    used = {
        found
        for blocks in todo().values()
        for block in blocks
        for found in PLACEHOLDER.findall(block.body)
    }
    assert used <= set(script().models.PLACEHOLDERS)


def test_every_line_of_the_scripts_kinds_is_in_its_vocabulary() -> None:
    module = script()

    assert {line for body in bodies("spesa") for line in body.splitlines()} == set(
        module.models.LEDGER_WORDS
    )
    assert bodies("guarda") == [module.models.SEEN]
    assert bodies("sessione") == ["SUCCEEDED"]
    assert bodies("chiamata") == [SONNET_5_6, f"{SONNET_5_6}{module.models.ON_A_NODE}"]
    one, session, other = bodies("conto")
    assert one == other and module.IN_ITS_COUNT.fullmatch(one) and session == module.EVERY_CALL


def test_before_a_question_the_section_says_what_not_to_touch() -> None:
    """Decision 58: what is asked is shown first, and what is not to be touched is said."""
    assert "NON toccare niente" in bodies("mano", 1)[0]
    assert "NON rispondere a ELA" in bodies("occhio", 3)[0]
    assert "NON rispondere" in bodies("mano", 4)[0]


def test_each_command_that_answers_ela_is_the_scripts_and_there_are_three() -> None:
    yeses = [line for body in bodies("comando") for line in body.splitlines() if "approve" in line]
    assert len(yeses) == 3
    assert "**Due chiamate vere e una sessione, meno di 0,11 $ in tutto**" in section()


async def test_the_question_and_the_count_of_a_call_are_the_function_s() -> None:
    module = script()
    provider, _ = make_provider()
    router, providers = routing_for(provider)
    tool = ModelCompleteTool(router, providers, FakeClock(), FakeIdGenerator())
    ((step,),) = [json.loads(module.models.BALANCED.read_text(encoding="utf-8"))["steps"]]

    worst = await tool.worst_case(step["arguments"])

    assert isinstance(worst, WorstCases) and worst.counted.model == SONNET_5_6
    for number in (2, module.ON_THE_PC):
        (line,) = [
            one for one in "\n".join(bodies("atteso", number)).splitlines() if "worst case" in one
        ]
        assert " ".join(line.split()) == f"worst case {worst_said(worst.counted)}"
        (count,) = bodies("conto", number)
        assert count == f"al più {worst.counted.input_tokens} token d'ingresso"
    was = dollars(worst.window.amount).replace(".", ",")
    assert f"Fino a M14.1d ELA avrebbe detto {was} $" in flat()


def test_what_each_run_can_cost_is_the_sum_of_its_questions() -> None:
    module = script()

    def of(run: Any) -> Decimal:
        its = {number: blocks for number, blocks in todo().items() if number in run.steps}
        return Decimal(module.reserved_by(its))

    (plan,) = [ROOT / word for word in " ".join(bodies("comando", 3)).split() if "examples" in word]
    ((step,),) = [json.loads(plan.read_text(encoding="utf-8"))["steps"]]
    assert step["arguments"]["max_cost_usd"] == "0.02"
    assert step["arguments"]["seconds"] < module.RUN_LIMIT, "the session ends before its command"
    assert of(module.THE_MAC) == Decimal("0.063364")
    assert of(module.THE_PC) == Decimal("0.043364")
    assert of(module.THE_WHOLE) == Decimal("0.106728") < Decimal("0.11"), "decision 58"
    assert "0,106728 $ se ognuna costasse tutto ciò che può" in flat()


def test_the_branches_of_the_section_are_the_ones_the_script_compares() -> None:
    module = script()
    before, day_of_the_pc = section().split("### 4. ")

    assert before.count(f"git checkout --detach {module.BRANCH}") == 1
    assert before.count("git checkout --detach") == 1
    assert day_of_the_pc.count(f"git checkout --detach {module.MAIN}") == 2, "the Mac and the PC"
    assert "uv run python scripts/prova_m14_1d.py --solo-il-mac\n" in before
    assert "uv run python scripts/prova_m14_1d.py --solo-il-pc\n" in day_of_the_pc


# ----------------------------------------------------------------------------------------
# The comparisons, each with its negative case
# ----------------------------------------------------------------------------------------


def test_a_call_past_its_count_or_heavier_than_its_weight_is_said() -> None:
    count_failures = script().count_failures
    counted = 178 + MARGIN_TOKENS

    assert count_failures(counted, counted, 178) == [], "at its count it is within it"
    assert count_failures(counted, counted + 1, 178) == [
        f"fatturati {counted + 1} token d'ingresso, contati {counted}"
    ]
    assert count_failures(counted, 40, 179) == ["mandati 179 byte, pesati 178"]
    assert count_failures(counted, 40, None) == ["il risultato non ha i byte della richiesta"]


def test_a_session_with_a_call_past_its_count_is_said() -> None:
    failures = script().session_count_failures

    assert failures({"input_minus_weighed_max": -900}) == []
    assert failures({"input_minus_weighed_max": 0}) == []
    assert failures({"input_minus_weighed_max": 1}) == [
        "una chiamata ha passato il suo conto di 1 token"
    ]
    assert len(failures({})) == 1


def test_a_line_of_the_count_nobody_reads_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    module = script()
    result = {"status": "SUCCEEDED", "output": {}, "usage": {"request_bytes": 10}}
    monkeypatch.setattr(module.models, "asked", lambda path: [result])
    turn = module.models.Turn(module.models.NOTHING_YET, "a task")

    with pytest.raises(ValueError, match="is not in the vocabulary of conto"):
        module.a_count(2, module.base.Block(2, "conto", "pochi token"), turn, proof())


@pytest.mark.parametrize(("cost", "more"), [("0.02", False), ("0.0200001", True)])
def test_a_session_that_spent_more_than_it_could_stops_the_proof(
    monkeypatch: pytest.MonkeyPatch, cost: str, more: bool
) -> None:
    module = script()
    output = {"model": HAIKU_5_5, "closed": True, "unknown_calls": 0}
    usage = {"input_tokens": 9, "output_tokens": 9, "cost": cost}
    said: dict[str, Any] = {
        "/tasks/t/results": [
            {"status": "STARTED"},
            {"status": "SUCCEEDED", "output": output, "usage": usage},
        ],
        "/tasks/t": {"steps": [{"arguments": {"max_cost_usd": "0.02"}}]},
        "/spend": {"cap": "30", "spent": cost, "reserved": "0", "open": 0},
    }
    monkeypatch.setattr(module.models, "asked", said.__getitem__)
    one = proof()
    block = module.base.Block(3, "sessione", "SUCCEEDED")
    turn = module.models.Turn(module.models.NOTHING_YET, "t")

    if more:
        with pytest.raises(module.base.Stop, match=r"è costata 0\.0200001, più dei 0\.02"):
            module.a_session(3, block, turn, one)
    else:
        module.a_session(3, block, turn, one)
    assert one.report.failures == int(more) and len(one.calls) == 1, "it was paid"


def test_what_tommaso_reads_is_written_whatever_it_is_and_an_empty_enter_is_not_an_answer() -> None:
    module = script()
    typed = iter(("", "  ", "nessuno"))
    one = proof(lambda question: next(typed))

    module.written_by_hand(1, todo()[1][1], module.models.Turn(module.models.NOTHING_YET), one)

    assert one.limit == "nessuno" and one.report.ok is not False
    assert one.report.lines[-1] == "    risposta di Tommaso: nessuno"


# ----------------------------------------------------------------------------------------
# Step 1: what it requires of the world
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("merged", [True, False])
@pytest.mark.parametrize("run", ["THE_WHOLE", "THE_MAC", "THE_PC"])
def test_the_right_commit_is_this_branch_s_or_main_once_it_has_the_branch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, script_may: Named, run: str, merged: bool
) -> None:
    module = script()
    folder = a_clone(tmp_path, module.BRANCH.removeprefix("origin/"), merged=merged)
    right = module.MAIN if run == "THE_PC" and merged else module.BRANCH
    wrong = module.BRANCH if right == module.MAIN else module.MAIN
    monkeypatch.setattr(module.models.before, "ROOT", folder)
    main, branch = f"refs/remotes/{module.MAIN}", f"refs/remotes/{module.BRANCH}"
    asked = {("fetch", "--quiet", "origin"), ("rev-parse", "HEAD")}
    asked.add(("rev-parse", f"refs/remotes/{right}"))
    if run == "THE_PC":
        asked |= {("merge-base", main, branch), ("rev-parse", branch)}
    for arguments in sorted(asked):
        script_may.launch("git", *arguments, why=ONLY_HERE)
    one = proof()
    one.run = getattr(module, run)
    check = module.REQUIRED[module.models.COMMIT]

    git(folder, "checkout", "--quiet", "--detach", right)
    assert check(one) is None and one.compared.startswith(right)
    git(folder, "checkout", "--quiet", "--detach", wrong)
    assert f"{right} è a" in str(check(one))


@pytest.mark.parametrize(
    ("line", "path", "good", "bad", "wrong"),
    [
        (
            "ELA gira dal codice di M14.1d",
            "/spend",
            {"overrun": None},
            {},
            "GET /spend non ha overrun",
        ),
        (
            "nessuna chiamata ha passato il suo conto",
            "/spend",
            {"overrun": None},
            {"overrun": OVERRUN.model_dump(mode="json")},
            "è tornata alla finestra il 2026-12-30",
        ),
        (
            "nel mese resta ciò che questa corsa prenota",
            "/spend",
            {"left": "0.05"},
            {"left": "0.049"},
            "restano 0.049 USD, e la corsa ne prenota 0.05",
        ),
        (
            "nel mese resta ciò che questa corsa prenota",
            "/spend",
            {"left": "0.05"},
            {"left": None},
            "restano None USD",
        ),
        (
            "example.com è fra i siti che ELA può aprire",
            "/diagnostics",
            {"scopes": {"browser.guided": ["example.com"]}},
            {"scopes": {"browser.guided": ["www.example.com"]}},
            "ELA_BROWSER_SITES non lo ha",
        ),
    ],
)
def test_a_world_that_lacks_something_is_said(
    monkeypatch: pytest.MonkeyPatch, line: str, path: str, good: Any, bad: Any, wrong: str
) -> None:
    module = script()
    one = proof()
    one.needed = Decimal("0.05")

    monkeypatch.setattr(module.models, "asked", {path: good}.__getitem__)
    assert module.REQUIRED[line](one) is None
    monkeypatch.setattr(module.models, "asked", {path: bad}.__getitem__)
    assert wrong in str(module.REQUIRED[line](one))


@pytest.mark.parametrize("ready", [True, False])
def test_without_the_binary_the_proof_does_not_start(
    monkeypatch: pytest.MonkeyPatch, ready: bool
) -> None:
    module = script()
    monkeypatch.setattr(module.guided, "binary_ready", lambda: ready)
    assert (module.without_the_binary() is None) == ready


async def test_the_world_of_step_1_is_read_from_the_ela_that_answers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Every requirement that reads ELA, on an ELA that has them all."""
    module = script()
    away = {module.models.COMMIT, "l'albero è pulito", "uv run alembic current dice (head)"}
    async with served(monkeypatch, tmp_path):
        monkeypatch.setattr(module.guided, "binary_ready", lambda: True)
        one = proof()
        one.needed = module.reserved_by(todo())
        lines = [line for line in bodies("richiede", 1)[0].splitlines() if line not in away]
        found = await asyncio.to_thread(
            lambda: {line: module.REQUIRED[line](one) for line in lines}
        )
    assert found == dict.fromkeys(lines)


# ----------------------------------------------------------------------------------------
# Steps 2 to 4, against an ELA
# ----------------------------------------------------------------------------------------


def turns() -> Script:
    read = gesture("read", site="example.com", path="/")
    return Script([known_call(), read, known_call()])


@asynccontextmanager
async def served(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *answers: Any,
    session: Script | None = None,
    **declared: str,
) -> AsyncIterator[Guided]:
    """An ELA with a model that answers and a Claude Code that reads one page, and the script."""
    module = script()
    async with an_ela.guided(
        monkeypatch, tmp_path, session or turns(), answers=answers, **declared
    ) as g:
        transport = LoopTransport(g.app, asyncio.get_running_loop())
        monkeypatch.setattr(
            cli_client,
            "connect",
            lambda: cli_client.open_client(g.ela.settings.api, transport=transport),
        )
        monkeypatch.setattr(module.base, "run", lambda line, limit=None: in_this_process(line))
        yield g


async def walked(one: Any, numbers: Sequence[int]) -> list[str]:
    """The steps, walked by the script off the loop: it is synchronous, and the CLI reaches the
    application on this one."""
    module, steps = script(), todo()

    def walk() -> None:
        module.base.walk(
            one.report,
            {number: steps[number] for number in numbers},
            lambda number, its: module.models.a_step(number, its, one, module.DO),
        )

    await asyncio.to_thread(walk)
    return list(one.report.lines)


def a_pc(monkeypatch: pytest.MonkeyPatch, tommaso: Tommaso) -> None:
    module = script()
    monkeypatch.setattr(module.base, "on_battery", lambda: True)
    monkeypatch.setattr(module.models.time, "sleep", tommaso.the_node_works)


async def test_steps_2_to_4_pass_with_two_calls_and_a_session(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, answer("una riga")) as g:
        tommaso = Tommaso(g)  # type: ignore[arg-type] — the two worlds have the same ends
        a_pc(monkeypatch, tommaso)
        one = proof(tommaso)
        lines = await walked(one, (2, 3, 4))

    assert one.report.ok, "\n".join(lines)
    assert [call.model for call in one.calls] == [SONNET_5_6, HAIKU_5_5, SONNET_5_6]
    shown = next(at for at, line in enumerate(lines) if "0.02 USD for the whole session" in line)
    eye = next(at for at, line in enumerate(lines) if "GUARDATO" in line)
    assert shown < eye, "what the eye is asked about is on the screen before it"
    assert any("token per byte, contati 1202" in line for line in lines)
    assert any("chiamata 2: " in line and "token per byte" in line for line in lines)
    approved = next(at for at, line in enumerate(lines) if at > eye and "task approve" in line)
    assert eye < approved, "the yes is after Tommaso has looked"


async def test_a_no_of_the_eye_is_not_a_proof_that_passed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path) as g:
        one = proof(Tommaso(g, says="n"))  # type: ignore[arg-type]
        await walked(one, (3,))

    assert one.report.failures == 0 and one.report.refused == [3] and not one.report.ok


async def test_a_call_billed_past_its_count_fails_and_the_next_question_stops_the_proof(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """What the proof is for: 1203 tokens where 1202 were counted. ELA goes back to the window by
    itself, and step 3's question is no longer the one of the section: it gets no yes."""
    async with served(monkeypatch, tmp_path, answer("una riga", input_tokens=1203)) as g:
        one = proof(Tommaso(g))  # type: ignore[arg-type]
        lines = await walked(one, (2, 3))
        overrun = (await g.client.get("/spend")).json()["overrun"]
        why = await asyncio.to_thread(script().past_the_count)

    assert any("fatturati 1203 token d'ingresso, contati 1202" in line for line in lines)
    assert overrun is not None and why is not None and overrun["at"] in why
    assert one.report.stopped is not None and one.report.stopped[0] == 3, "\n".join(lines)
    assert g.script.plans == [], "no session was started"


async def test_a_session_whose_call_is_billed_past_its_weight_fails_its_count(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A session of one call: a second one would weigh the window, and would not leave."""
    async with served(monkeypatch, tmp_path, session=Script([known_call()])) as g:
        g.anthropic.answer = an_ela.events(input_tokens=30_000)
        one = proof(Tommaso(g))  # type: ignore[arg-type]
        lines = await walked(one, (3,))

    assert any("ha passato il suo conto di" in line for line in lines), "\n".join(lines)
    assert not one.report.ok


async def test_a_question_that_says_another_amount_gets_no_yes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The default route sent elsewhere by the ``.env``: nothing is spent."""
    route = json.dumps({"providers": ["anthropic"], "profile": "cheap"})
    async with served(monkeypatch, tmp_path, ELA_MODEL_DEFAULT_ROUTE=route) as g:
        one = proof(Tommaso(g))  # type: ignore[arg-type]
        lines = await walked(one, (2, 3, 4))

    assert one.report.stopped is not None and one.report.stopped[0] == 2
    assert not any("task approve" in line for line in lines)


async def test_a_call_that_runs_out_of_its_time_is_said_and_holds_what_it_carried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, timeout_error()) as g:
        one = proof(Tommaso(g))  # type: ignore[arg-type]
        lines = await walked(one, (2,))
        held = (await g.client.get("/spend")).json()["reserved"]

    assert any("provider.timeout" in line for line in lines) and not one.report.ok
    assert held == dollars(Decimal("0.043364")), "and not two dollars"


async def test_a_pc_whose_request_weighs_more_than_the_core_counted_is_said(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path) as g:
        tommaso = Tommaso(g)  # type: ignore[arg-type]
        tommaso.usage["request_bytes"] = 200
        a_pc(monkeypatch, tommaso)
        one = proof(tommaso)
        lines = await walked(one, (4,))

    (failure,) = [line for line in lines if "FALLITO" in line]
    assert "mandati 200 byte, pesati 178" in failure


async def test_a_node_that_never_delivers_stops_the_step(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    async with served(monkeypatch, tmp_path) as g:
        monkeypatch.setattr(module.base, "on_battery", lambda: True)
        monkeypatch.setattr(module.models, "time", Clock(iter(range(0, 10_000, 50))))
        one = proof(Tommaso(g))  # type: ignore[arg-type]
        await walked(one, (4,))

    assert one.report.stopped == (4, "il nodo non ha risposto in 120 secondi")


def test_every_task_run_has_two_minutes_and_nothing_else_has_a_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = script()
    limits: dict[str, float | None] = {}

    def run(line: str, limit: float | None = None) -> subprocess.CompletedProcess[str]:
        limits[line] = limit
        return subprocess.CompletedProcess(line, 0, "", "")

    monkeypatch.setattr(module.base, "run", run)
    block = module.base.Block(2, "comando", "uv run ela task run <id>\nuv run ela approvals")
    module.commands(2, block, module.models.Turn(module.models.NOTHING_YET, "t"), proof())

    assert limits == {"uv run ela task run t": 120, "uv run ela approvals": None}


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("options", "run", "can_cost"),
    [
        ([], "THE_WHOLE", "0.106728"),
        (["--solo-il-mac"], "THE_MAC", "0.063364"),
        (["--solo-il-pc"], "THE_PC", "0.043364"),
    ],
)
def test_each_run_says_what_it_can_cost_what_it_lacks_and_what_tommaso_read(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    options: list[str],
    run: str,
    can_cost: str,
) -> None:
    module = script()

    def no_git(*arguments: str) -> str:
        raise RuntimeError("git fetch: could not read from remote repository")

    monkeypatch.setattr(module.models.before, "git", no_git)
    out = tmp_path / "prova.txt"
    which = getattr(module, run)

    assert module.main([*options, "--out", str(out)], ask=lambda question: "50 dollari") == 1

    written = out.read_text(encoding="utf-8").splitlines()
    assert f"questa corsa può costare al più {can_cost} USD" in written
    assert "Il limite dell'organizzazione, letto nella console: 50 dollari" in written
    assert any(line.startswith("[1] FERMATO: la prova richiede") for line in written)
    assert written[-2] == which.after
    assert written.count(which.lacks) == (0 if which.lacks is None else 2), "top, and at the end"
    assert not any("—— passo 2" in line for line in written)


def test_the_file_carries_the_name_of_the_milestone() -> None:
    assert script().default_out().name.startswith("prova-m14.1d-")
