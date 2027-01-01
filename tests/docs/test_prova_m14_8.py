"""The proof by hand of M14.8 (``docs/GETTING_STARTED.md`` §39) and its script, kept together.

``scripts/prova_m14_8.py`` reads §39 with the reader of M6.3c; here the same reader reads it, and
**the same script** walks its steps 2 to 5 against an ELA built by ``build`` in this process, whose
model answers through the real adapter over the client double of ``tests/api/planning.py``: a line
of the guide reaches ``ela`` through Typer instead of a shell, and the PC of step 5 is a node
enrolled through the routes that delivers when the script looks for it. No socket is opened, and
nothing is spent.

**The exact answers of the guide are worked out here**, not copied: a wrong «exact» answer would
make Tommaso's eye fail a model that was right. **Each comparison has its negative case**, and the
rule of the measure too — an answer empty, cut, or out of time is FALLITO and the questions after it
are still asked; a refusal of the Planner stops the proof; a question of ELA's that names another
model gets no yes.
"""

from __future__ import annotations

import asyncio
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager, nullcontext
from datetime import datetime
from decimal import Decimal
from functools import cache
from itertools import permutations
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from ela.domain import ErrorMetadata, WorstCase
from ela.executive.planner import PLANNING_OUTPUT_TOKENS
from ela.executive.spending import worst_said
from ela.ports import WorstCases
from ela.providers.anthropic.models import HAIKU_5_5, MODELS, OPUS_5_6, SONNET_5_6
from ela.providers.anthropic.pricing import PRICES, worst_cost
from ela.providers.anthropic.settings import DEFAULT_MAX_OUTPUT_TOKENS
from ela.testing.fakes import FakeClock, FakeIdGenerator
from ela.tools import ModelCompleteTool
from ela.tools.base import Tool
from tests.api.planning import NO_PLAN, NOTE_PLAN, said, with_a_model
from tests.api.reasons import World
from tests.api.test_nodes import enrolled
from tests.api.test_nodes_spending import delivered
from tests.cli.test_section_22_on_the_cli import in_this_process
from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture
from tests.domain.examples import OPUS_5_5_ID, SONNET_5_5_ID
from tests.executive.money import weighed_on_the_window
from tests.executive.planning import ASK_STEP, NOTE_BODY, NOTE_PATH, plan_of
from tests.providers.support import answer, make_provider, timeout_error
from tests.routing.support import routing_for
from tests.script_fences import Named

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prova_m14_8.py"
SIBLINGS = ("prova_m6_3c", "prova_m4_3b", "prova_m14_1")
"""The scripts ``prova_m14_8`` imports, imported anew for it as in ``test_prova_m14_2.py``: a test
that patched one copy of ``prova_m6_3c`` would leave another to the real client."""
THE_PC = 5
"""The step of the PC: from 6 January 2027, on ``main``."""
PLACEHOLDER = re.compile(r"<[^>\s][^>]*>")
MARKER = re.compile(r"<!-- prova: (\d+)\.(\w+) -->")
STEPS = {
    1: ["richiede"],
    2: [
        "comando",
        "atteso",
        "comando",
        "chiamata",
        "atteso",
        "piano",
        "spesa",
        "comando",
        "atteso",
        "occhio",
    ],
    3: [
        *("domanda", "esatta", "occhio"),
        *("domanda", "esatta", "occhio"),
        *("domanda", "esatta", "occhio"),
        "domanda",
        *("domanda", "esatta", "occhio"),
        "spesa",
    ],
    4: ["comando", "atteso", "comando", "chiamata", "atteso", "spesa"],
    5: [
        "mano",
        "richiede",
        "comando",
        "atteso",
        "comando",
        "atteso",
        "guarda",
        "comando",
        "atteso",
        "chiamata",
        "spesa",
    ],
}


@cache
def script() -> ModuleType:
    found = {name: sys.modules.pop(name, None) for name in SIBLINGS}
    try:
        spec = importlib.util.spec_from_file_location("prova_m14_8", SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    finally:
        for name, before in found.items():
            if before is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = before
    return module


def test_the_script_and_its_siblings_are_one_world() -> None:
    module = script()
    assert module.before.base is module.base and module.spending.base is module.base


def section() -> str:
    module = script()
    return str(module.base.section(module.GUIDE.read_text(encoding="utf-8"), module.HEADING))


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
    return module.Proof(module.base.Report(io.StringIO()), ask, Path(NOTE_PATH).name)


# ----------------------------------------------------------------------------------------
# The section and the script
# ----------------------------------------------------------------------------------------


def test_section_39_has_the_steps_and_the_kinds_of_the_script() -> None:
    module = script()
    assert {number: [one.kind for one in its] for number, its in todo().items()} == STEPS
    assert set(module.DO) == set(module.KINDS)
    assert {kind for kinds in STEPS.values() for kind in kinds} == set(module.KINDS)
    assert len(MARKER.findall(section())) == sum(len(kinds) for kinds in STEPS.values()), (
        "a marker the reader did not take: it is not right above a fenced block"
    )


def test_every_requirement_of_the_section_is_one_the_script_checks_and_no_other() -> None:
    lines = [line for body in bodies("richiede") for line in body.splitlines()]

    assert sorted(lines) == sorted(script().REQUIRED)


def test_every_placeholder_is_one_the_script_fills() -> None:
    used = {
        found
        for blocks in todo().values()
        for block in blocks
        for found in PLACEHOLDER.findall(block.body)
    }
    assert used == set(script().PLACEHOLDERS)


def test_every_line_of_the_scripts_kinds_is_in_its_vocabulary() -> None:
    module = script()

    assert {line for body in bodies("spesa") for line in body.splitlines()} == set(
        module.LEDGER_WORDS
    )
    assert bodies("guarda") == [module.SEEN]
    assert bodies("chiamata") == [OPUS_5_6, HAIKU_5_5, f"{SONNET_5_6}{module.ON_A_NODE}"]
    assert {*bodies("chiamata")[:2], SONNET_5_6} == set(MODELS), "each model of the list is called"


def test_the_section_makes_eight_calls_and_the_script_gives_each_its_yes() -> None:
    """Decision 19: eight, and the yes of the five questions is the script's own line."""
    yeses = [line for body in bodies("comando") for line in body.splitlines() if "approve" in line]

    assert len(yeses) == 3 and len(bodies("domanda")) == 5
    assert "**Otto chiamate vere, meno di 0,70 $ in tutto**" in section()


def test_the_output_of_eight_calls_stays_well_under_what_tommaso_approved() -> None:
    """§5 of the SPEC: 0.575488 $ of output if every call wrote to its limit. The input is counted
    on the catalogue of the day, in the workshop."""
    out = {
        OPUS_5_6: PLANNING_OUTPUT_TOKENS,
        SONNET_5_6: 6 * DEFAULT_MAX_OUTPUT_TOKENS,
        HAIKU_5_5: DEFAULT_MAX_OUTPUT_TOKENS,
    }
    total = sum(PRICES[model].output * tokens / 1_000_000 for model, tokens in out.items())

    assert total == Decimal("0.575488") < Decimal("0.70")


@pytest.mark.parametrize(
    ("step", "model", "tokens"),
    [
        (2, OPUS_5_6, PLANNING_OUTPUT_TOKENS),
        (4, HAIKU_5_5, DEFAULT_MAX_OUTPUT_TOKENS),
    ],
)
def test_the_worst_case_each_step_expects_is_the_function_s(
    step: int, model: str, tokens: int
) -> None:
    """The steps of the Mac, made on 2026-12-29 before M14.1d: the window."""
    amount = worst_cost(MODELS[model], output_tokens=tokens)
    assert amount is not None
    worst = WorstCase(
        amount=amount,
        currency="USD",
        model=model,
        input_tokens=MODELS[model].context_window - tokens,
        output_tokens=tokens,
    )
    (line,) = [
        one for body in bodies("atteso", step) for one in body.splitlines() if "worst case" in one
    ]
    assert " ".join(line.split()) == f"worst case {worst_said(worst)}"


async def test_the_worst_case_of_the_pc_s_day_is_the_one_ela_asks_with_now() -> None:
    """Made with ``main`` after M14.1d (ADR 0091): the call of the example, on what it carries."""
    module = script()
    provider, _ = make_provider()
    router, providers = routing_for(provider)
    tool = ModelCompleteTool(router, providers, FakeClock(), FakeIdGenerator())
    ((step,),) = [json.loads(module.BALANCED.read_text(encoding="utf-8"))["steps"]]

    worst = await tool.worst_case({**step["arguments"], "model_hint": SONNET_5_6})

    assert isinstance(worst, WorstCases)
    (line,) = [
        one for body in bodies("atteso", THE_PC) for one in body.splitlines() if "worst case" in one
    ]
    assert " ".join(line.split()) == f"worst case {worst_said(worst.counted)}"


def test_the_amounts_the_section_writes_are_the_function_s() -> None:
    module = script()
    timed_out = worst_cost(MODELS[SONNET_5_6], output_tokens=DEFAULT_MAX_OUTPUT_TOKENS)

    assert module.needed() == Decimal("4.262144")
    assert "Il caso peggiore di una pianificazione è **4,262144 $**" in section()
    assert timed_out == Decimal("2.032768") and "2,032768 $ per una di Sonnet" in section()


def test_the_branches_of_the_section_are_the_ones_the_script_compares() -> None:
    """The Mac takes the branch before the merge; on the day of the PC both take ``main``."""
    module = script()
    before, day_of_the_pc = section().split("### 5. ")

    assert before.count(f"git checkout --detach {module.BRANCH}") == 1
    assert before.count("git checkout --detach") == 1, "the PC takes nothing yet"
    assert day_of_the_pc.count(f"git checkout --detach {module.MAIN}") == 2, "the Mac and the PC"
    assert day_of_the_pc.count("git checkout --detach") == 2
    assert "uv run python scripts/prova_m14_8.py --solo-il-mac\n" in before
    assert "uv run python scripts/prova_m14_8.py --solo-il-pc\n" in day_of_the_pc


def test_the_plan_of_a_question_is_the_example_s_with_its_text_and_writes_no_effort() -> None:
    """Without ``parameters`` and without ``task_type``: the default route, the model's effort."""
    module = script()
    plan = module.the_plan_of("una domanda")
    (step,) = plan["steps"]
    (example,) = json.loads(module.BALANCED.read_text(encoding="utf-8"))["steps"]

    assert step["arguments"] == {"input": "una domanda", "purpose": "una domanda di M14.8"}
    assert {**step, "arguments": None} == {**example, "arguments": None}


async def test_the_capabilities_that_spend_are_those_whose_tool_says_a_worst_case(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Derived from the tools of a composed ELA: a new one that spends makes this red, and
    ``piano`` learns it. Not the ones no plan can name (M15.4, ADR 0088 §6): ``references`` is their
    sign, and the door of a plan written by hand refuses them."""
    async with served(monkeypatch, tmp_path) as (world, _):
        found = {
            tool.capability_id
            for tool in world.ela.tools.tools()
            if type(tool).worst_case is not Tool.worst_case
            and not world.ela.capabilities.get(tool.capability_id).references
        }
    assert found == script().SPENDING_CAPABILITIES


# ----------------------------------------------------------------------------------------
# The exact answers, worked out
# ----------------------------------------------------------------------------------------


def test_the_boxes_are_labelled_as_the_exact_answer_says() -> None:
    """Every label is wrong. A fruit from «mele e pere» names that box, and the other two follow."""
    labels = ("mele", "pere", "mele e pere")
    worlds = [
        dict(zip(labels, inside, strict=True))
        for inside in permutations(labels)
        if all(label != content for label, content in zip(labels, inside, strict=True))
    ]
    told = {world["mele e pere"]: world for world in worlds}

    assert set(told) == {"mele", "pere"} and len(worlds) == 2, "one fruit tells the world"
    assert told["mele"] == {"mele e pere": "mele", "pere": "mele e pere", "mele": "pere"}
    exact = bodies("esatta", 3)[0]
    assert "quella con «pere» contiene mele e pere; quella con «mele» contiene pere" in exact
    assert exact.splitlines()[-1] == "Se esce una pera, il contrario."


def test_the_first_train_arrives_five_minutes_before() -> None:
    first = 11 * 60 + 5
    second = 9 * 60 + 10 + (first - (8 * 60 + 40)) - 25

    assert (second // 60, second % 60, second - first) == (11, 10, 5)
    assert bodies("esatta", 3)[1] == (
        "Il primo, alle 11:05. L'altro arriva alle 11:10, cinque minuti dopo."
    )


def test_the_five_tasks_have_the_six_orders_the_exact_answer_lists_and_no_other() -> None:
    orders = [
        "".join(one)
        for one in permutations("ABCDE")
        if one.index("A") < one.index("C")
        and one.index("D") < one.index("B")
        and one.index("C") < one.index("B")
        and one.index("E") not in (0, 4)
        and one.index("A") < one.index("D")
    ]
    assert sorted(orders) == sorted(re.findall(r"[A-E]{5}", bodies("esatta", 3)[2]))
    assert len(orders) == 6


# ----------------------------------------------------------------------------------------
# The comparisons, each with its negative case
# ----------------------------------------------------------------------------------------


def a_result(**output: Any) -> dict[str, Any]:
    return {
        "status": "SUCCEEDED",
        "device_id": "x",
        "output": {"model": SONNET_5_6, "output": "sì", "finish_reason": "end_turn", **output},
        "usage": {"input_tokens": 1000, "output_tokens": 200, "latency_ms": 1500, "cost": "0.004"},
    }


def test_a_call_is_read_with_its_tokens_its_seconds_and_its_cost() -> None:
    module = script()
    call = module.call_of([{"status": "STARTED"}, a_result()])

    assert (call.tokens_in, call.tokens_out, call.seconds) == (1000, 200, Decimal("1.5"))
    assert module.call_failures(call, SONNET_5_6, a_result()["usage"]) == []
    assert module.answer_failures(call) == []


def test_a_call_that_failed_keeps_its_tokens_and_its_cost_and_says_its_code() -> None:
    """Thinking that eats the whole output is a FAILED result with a usage: the measure is there."""
    module = script()
    error = ErrorMetadata(code="provider.no_output", message="no text").model_dump(mode="json")
    empty = {**a_result(finish_reason="max_tokens"), "status": "FAILED", "error": error}
    del empty["output"]["output"]
    call = module.call_of([{"status": "STARTED"}, empty])

    assert (call.model, call.finish, call.tokens_out) == (SONNET_5_6, "max_tokens", 200)
    assert (call.text, call.cost) == ("", Decimal("0.004"))
    assert module.call_failures(call, SONNET_5_6, empty["usage"]) == [
        "la chiamata non è riuscita — provider.no_output: no text"
    ]
    assert module.answer_failures(call) == [], "said once"
    assert module.call_of([]) is None and module.call_of([{"status": "STARTED"}]) is None


@pytest.mark.parametrize(
    ("changed", "why"),
    [
        ({"output": "  \n"}, "la risposta è vuota"),
        ({"finish_reason": "max_tokens"}, "finisce con 'max_tokens'"),
        ({"finish_reason": None}, "finisce con None"),
    ],
)
def test_an_answer_that_breaks_the_rule_is_said(changed: dict[str, Any], why: str) -> None:
    module = script()
    (found,) = module.answer_failures(module.call_of([a_result(**changed)]))
    assert why in found


def test_a_call_on_another_model_or_with_another_cost_is_said() -> None:
    module = script()
    usage = a_result()["usage"]
    behind = module.call_of([a_result(model=SONNET_5_5_ID)])
    said_ = module.call_failures(behind, SONNET_5_6, usage)
    assert said_ == [
        f"ha risposto {SONNET_5_5_ID!r}, non {SONNET_5_6!r}",
        f"{SONNET_5_5_ID!r} non è nel listino",
    ]

    one = a_result()
    one["usage"]["cost"] = "0.005"
    assert module.call_failures(module.call_of([one]), SONNET_5_6, one["usage"]) == [
        "il libro ha scritto 0.005, i token danno 0.004"
    ]
    one["usage"]["cost"] = None
    assert module.call_failures(module.call_of([one]), SONNET_5_6, one["usage"]) == [
        "la chiamata non ha un costo"
    ]


@pytest.mark.parametrize("here", [True, False])
def test_a_call_expected_on_a_node_and_made_by_this_mac_is_said(
    monkeypatch: pytest.MonkeyPatch, here: bool
) -> None:
    module = script()
    result = {**a_result(), "device_id": module.base.this_machine() if here else "the pc"}
    monkeypatch.setattr(module, "asked", lambda path: [result] if path.endswith("/results") else {})
    one = proof()
    line = module.base.Block(5, "chiamata", f"{SONNET_5_6}{module.ON_A_NODE}")

    module.a_call(5, line, module.Turn(module.NOTHING_YET, "a task"), one)

    said_ = any("l'ha fatta questo Mac, non un nodo" in line for line in one.report.lines)
    assert (said_, one.report.failures) == (here, int(here))


def test_a_result_of_this_mac_is_not_what_guarda_waits_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = script()
    result = {**a_result(), "device_id": module.base.this_machine()}
    monkeypatch.setattr(module, "asked", lambda path: [result])
    one = proof()

    with pytest.raises(module.base.Stop, match="sul Mac, non sul PC"):
        module.a_look(
            5,
            module.base.Block(5, "guarda", module.SEEN),
            module.Turn(module.NOTHING_YET, "a task"),
            one,
        )
    assert one.report.failures == 1 and len(one.calls) == 1, "it was paid"


@pytest.mark.parametrize(
    ("changed", "counts"),
    [
        ({}, True),
        ({"available": False}, False),
        ({"revoked_at": "2026-12-28T00:00:00Z"}, False),
        ({"role": "COMPANION"}, False),
    ],
)
def test_a_node_counts_when_it_is_a_worker_available_and_not_revoked(
    monkeypatch: pytest.MonkeyPatch, changed: dict[str, Any], counts: bool
) -> None:
    module = script()
    pc = {"id": "pc", "role": "WORKER", "available": True, "revoked_at": None, **changed}
    here = {**pc, "id": module.base.this_machine(), "available": True, "revoked_at": None}
    monkeypatch.setattr(module, "asked", lambda path: [here, pc])

    assert module.nodes() == ([pc] if counts else [])


def test_a_plan_of_another_author_or_not_queued_or_empty_is_said() -> None:
    plan_failures = script().plan_failures
    steps = [{"required_capabilities": ["workspace.write_note"]}]
    good = {
        "state": "QUEUED",
        "plan_author": {"by": "MODEL", "model": OPUS_5_6},
        "steps": steps,
    }
    wanted = ["workspace.write_note"]

    assert plan_failures(good, wanted) == []
    by_hand = {**good, "plan_author": {"by": "USER", "model": None}}
    assert plan_failures(by_hand, wanted) == [f"l'autore è USER None, non {OPUS_5_6}"]
    behind = {**good, "plan_author": {"by": "MODEL", "model": OPUS_5_5_ID}}
    assert plan_failures(behind, wanted) == [f"l'autore è MODEL {OPUS_5_5_ID}, non {OPUS_5_6}"]
    assert plan_failures({**good, "state": "PLANNING"}, wanted) == [
        "il task è PLANNING, non QUEUED"
    ]
    assert plan_failures({**good, "steps": []}, []) == ["il piano non ha step"]


def test_the_cost_is_recomputed_with_the_cache_and_only_in_the_low_tier() -> None:
    module = script()
    one = a_result(model=HAIKU_5_5)
    one["usage"] = {"input_tokens": 1000, "cached_input_tokens": 500, "output_tokens": 0}
    assert module.recomputed(module.call_of([one]), one["usage"]) == Decimal("0.000105")

    one["usage"]["input_tokens"] = 100_000
    assert "sopra la fascia bassa" in module.recomputed(module.call_of([one]), one["usage"])


def test_the_models_a_question_names_are_found_in_its_worst_case_and_in_a_session_s() -> None:
    named_in = script().named_in
    worst = f"4.065536 USD, {OPUS_5_5_ID}, up to 995904 tokens in and 4096 out"

    assert named_in({"worst_case": worst, "model": ""}) == {OPUS_5_5_ID}
    assert named_in({"worst_case": "", "model": HAIKU_5_5}) == {HAIKU_5_5}
    assert named_in({"worst_case": "", "model": ""}) == set()


def test_a_ledger_that_moved_otherwise_is_said() -> None:
    module = script()
    start = module.spending.Ledger("30", Decimal(1), Decimal(2), 1)
    now = module.spending.Ledger("30", Decimal("1.3"), Decimal(2), 1)
    costs = [Decimal("0.1"), Decimal("0.2")]

    assert module.ledger_failures(module.LEDGER_WORDS, start, now, costs) == []
    assert len(module.ledger_failures(module.LEDGER_WORDS, start, now, costs[:1])) == 1
    held = module.spending.Ledger("30", Decimal("1.3"), Decimal(4), 2)
    assert len(module.ledger_failures(module.LEDGER_WORDS, start, held, costs)) == 1
    with pytest.raises(ValueError, match="is not in the vocabulary of spesa"):
        module.ledger_failures(["speso"], start, now, costs)


# ----------------------------------------------------------------------------------------
# Step 1: what it requires of the world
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


def a_clone(folder: Path, branch: str, *, merged: bool) -> Path:
    """A clone of an ``origin`` whose ``main`` has gone on since ``branch`` left it, and then took
    it with a ``merge --no-ff`` or not."""
    origin = folder / "origin"
    origin.mkdir()
    git(origin, "init", "--quiet", "--initial-branch", "main")
    git(origin, "commit", "--quiet", "--allow-empty", "--message", "main, before")
    git(origin, "checkout", "--quiet", "-b", branch)
    git(origin, "commit", "--quiet", "--allow-empty", "--message", "the branch")
    git(origin, "checkout", "--quiet", "main")
    git(origin, "commit", "--quiet", "--allow-empty", "--message", "main, meanwhile")
    if merged:
        git(origin, "merge", "--quiet", "--no-ff", "--message", "Merge M14.8: …", branch)
        git(origin, "commit", "--quiet", "--allow-empty", "--message", "main, after")
    git(folder, "clone", "--quiet", str(origin), "clone")
    return folder / "clone"


@pytest.mark.parametrize("merged", [True, False])
@pytest.mark.parametrize("stands_on", ["MAIN", "BRANCH"])
@pytest.mark.parametrize("run", ["THE_WHOLE", "THE_MAC", "THE_PC"])
def test_the_right_commit_depends_on_the_run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    script_may: Named,
    run: str,
    stands_on: str,
    merged: bool,
) -> None:
    """Decision 47: the call from the PC is made from ``main`` once ``main`` has the branch in it,
    and from the branch until then; the proof before the merge, from the branch, always. Git answers
    for real, and what the script prints names the branch it compared, passing or stopping."""
    module = script()
    folder = a_clone(tmp_path, module.BRANCH.removeprefix("origin/"), merged=merged)
    git(folder, "checkout", "--quiet", "--detach", getattr(module, stands_on))
    monkeypatch.setattr(module.before, "ROOT", folder)
    right = module.MAIN if run == "THE_PC" and merged else module.BRANCH
    main, branch = f"refs/remotes/{module.MAIN}", f"refs/remotes/{module.BRANCH}"
    asked = {("fetch", "--quiet", "origin"), ("rev-parse", "HEAD")}
    asked.add(("rev-parse", f"refs/remotes/{right}"))
    if run == "THE_PC":
        asked |= {("merge-base", main, branch), ("rev-parse", branch)}
    for arguments in sorted(asked):
        script_may.launch("git", *arguments, why=ONLY_HERE)
    one = proof()
    one.run = getattr(module, run)
    (line,) = [body for body in bodies("richiede", 1) if module.COMMIT in body.splitlines()]
    assert line.splitlines()[0] == module.COMMIT, "before anything else"
    at = git(folder, "rev-parse", right)[:7]

    if getattr(module, stands_on) == right:
        module.requirements(1, module.base.Block(1, "richiede", module.COMMIT), one)
        assert one.report.lines == [f"[1] PASSATO: {module.COMMIT}: {right} a {at}"]
    else:
        with pytest.raises(module.base.Stop) as stopped:
            module.requirements(1, module.base.Block(1, "richiede", module.COMMIT), one)
        assert f"{right} è a {at}" in str(stopped.value) and one.report.lines == []


@pytest.mark.parametrize(("status", "wrong"), [("", None), (" M x", "dice:  M x")])
def test_a_tree_with_something_in_it_is_said(
    monkeypatch: pytest.MonkeyPatch, status: str, wrong: str | None
) -> None:
    module = script()
    monkeypatch.setattr(module.before, "git", lambda *arguments: status)

    found = module.dirty()

    assert found is None if wrong is None else wrong in str(found)


@pytest.mark.parametrize(
    ("printed", "code", "wrong"),
    [("0022 (head)\n", 0, None), ("0014\n", 0, "dice «0014»"), ("", 255, "dice «niente»")],
)
def test_the_database_at_the_head_passes_and_another_does_not(
    monkeypatch: pytest.MonkeyPatch, printed: str, code: int, wrong: str | None
) -> None:
    module = script()
    monkeypatch.setattr(
        module.base,
        "run",
        lambda line, limit=None: subprocess.CompletedProcess(line, code, printed, ""),
    )
    assert module.off_the_head() == wrong


def test_the_mac_on_its_charger_stops_step_5(monkeypatch: pytest.MonkeyPatch) -> None:
    module = script()
    monkeypatch.setattr(module.base, "on_battery", lambda: False)
    assert "i pesi tengono la chiamata sul Mac" in module.plugged_in()
    monkeypatch.setattr(module.base, "on_battery", lambda: True)
    assert module.plugged_in() is None


def test_a_requirement_nobody_checks_is_refused() -> None:
    module = script()
    with pytest.raises(ValueError, match="is not in the vocabulary of richiede"):
        module.requirements(1, module.base.Block(1, "richiede", "la luna è piena"), proof())


# ----------------------------------------------------------------------------------------
# Steps 2 to 5, against an ELA
# ----------------------------------------------------------------------------------------

ANSWERS = tuple(f"risposta {number}" for number in range(1, 6))


def a_haiku() -> Any:
    return answer("una riga", model=HAIKU_5_5, input_tokens=40, output_tokens=60)


class Tommaso:
    """What answers the script in a walk: yes to every eye, and at step 5 the hand that starts the
    node on the PC."""

    def __init__(
        self,
        world: World,
        *,
        says: str = "s",
        model: str = SONNET_5_6,
        fails: bool = False,
        late: bool = False,
    ) -> None:
        self.world, self.says, self.model = world, says, model
        self.fails, self.late = fails, late
        self.loop = asyncio.get_running_loop()
        self.asked: list[str] = []
        self.headers: dict[str, str] = {}
        self.usage: dict[str, Any] = {"input_tokens": 30, "output_tokens": 40, "request_bytes": 178}
        """What the node says of its call: the bytes are those of ``ask-model-balanced.json``."""

    def on_the_loop(self, step: Any) -> None:
        asyncio.run_coroutine_threadsafe(step, self.loop).result(timeout=30)

    def __call__(self, question: str) -> str:
        self.asked.append(question)
        if "Premi Invio" not in question:
            return self.says
        if not self.late:
            self.on_the_loop(self.starts_the_node())
        return ""

    async def starts_the_node(self) -> None:
        tools = [tool.name for tool in self.world.ela.tools.tools()]
        _, self.headers = await enrolled(self.world.client, "TRUSTED", available_tools=tools)
        beat = {"status": "IDLE", "power_source": "AC"}
        await self.world.client.post("/nodes/heartbeat", json=beat, headers=self.headers)

    def the_node_works(self, seconds: float) -> None:
        """In the place of the wait of ``guarda``: the node takes the call and delivers it."""
        self.on_the_loop(self.delivers())

    async def delivers(self) -> None:
        client = self.world.client
        order = (await client.post("/nodes/work", headers=self.headers)).json()
        output = {
            "provider": "anthropic",
            "model": self.model,
            "finish_reason": "end_turn",
            "profile": "balanced",
            "skipped": [],
            "workspace": None,
            "output": "una riga",
        }
        usage = {**self.usage, "cost": "0.00046", "currency": "USD"}
        body = delivered(order, status="SUCCEEDED", output=output, usage=usage)
        if self.fails:
            error = {"code": "provider.timeout", "message": "60 seconds"}
            usage = {"input_tokens": 0, "output_tokens": 0, "cost": None, "currency": None}
            del output["output"]
            body = delivered(order, status="FAILED", output=output, usage=usage, error=error)
        done = await client.post("/nodes/work/result", json=body, headers=self.headers)
        assert done.status_code == 200, done.text


@asynccontextmanager
async def served(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *answers: Any, **declared: str
) -> AsyncIterator[tuple[World, Any]]:
    """An ELA whose model answers ``answers``, and the script over it."""
    module = script()

    def run(line: str, limit: float | None = None) -> subprocess.CompletedProcess[str]:
        if not line.startswith("cat ~/.ela/workspace/"):
            return in_this_process(line)
        note = tmp_path / "workspace" / line.removeprefix("cat ~/.ela/workspace/")
        return subprocess.CompletedProcess(line, 0, note.read_text(encoding="utf-8"), "")

    async with with_a_model(monkeypatch, tmp_path, *answers, **declared) as (world, client):
        monkeypatch.setattr(module.base, "run", run)
        yield world, client


async def walked(one: Any, numbers: Sequence[int]) -> list[str]:
    """The steps, walked by the script off the loop: it is synchronous, and the CLI reaches the
    application on this one. **Each on the ELA of its day** (M14.1d): the Mac's were made on
    2026-12-29, when a call reserved the window; the PC's is made with ``main``."""
    module, steps = script(), todo()

    def a_step(number: int, its: Any) -> None:
        with nullcontext() if number == THE_PC else weighed_on_the_window():
            module.a_step(number, its, one)

    def walk() -> None:
        module.base.walk(one.report, {number: steps[number] for number in numbers}, a_step)

    await asyncio.to_thread(walk)
    return list(one.report.lines)


async def test_steps_2_to_5_pass_with_eight_calls_each_with_its_effort(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    answers = said(NOTE_PLAN), *map(answer, ANSWERS), a_haiku()
    async with served(monkeypatch, tmp_path, *answers) as (world, client):
        tommaso = Tommaso(world)
        monkeypatch.setattr(module.base, "on_battery", lambda: True)
        monkeypatch.setattr(module.time, "sleep", tommaso.the_node_works)
        one = proof(tommaso)
        lines = await walked(one, (2, 3, 4, 5))

    assert one.report.ok, "\n".join(lines)
    called = [(sent["model"], sent["output_config"]) for sent in client.messages.calls]
    medium = {"effort": "medium"}
    assert called == [
        (OPUS_5_6, medium),
        *[(SONNET_5_6, medium)] * 5,
        (HAIKU_5_5, medium),
    ], "seven here, and the eighth on the node"
    assert [sent["messages"][0]["content"] for sent in client.messages.calls[1:6]] == bodies(
        "domanda"
    )
    assert [call.model for call in one.calls] == [
        OPUS_5_6,
        *[SONNET_5_6] * 5,
        HAIKU_5_5,
        SONNET_5_6,
    ]
    assert sum("(s/n)" in question for question in tommaso.asked) == 5, "the plan, and four answers"
    for text in (*ANSWERS, NOTE_BODY):
        assert any(text in line for line in lines), f"{text!r} is not in the file"


async def test_an_answer_that_breaks_the_rule_fails_and_the_others_are_still_asked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The second is cut at ``max_tokens``, the third is empty — the thinking ate the output: ELA
    says ``provider.no_output``, and it was paid —, the fourth runs out of its time: three FALLITO,
    the fifth is asked all the same, and nothing is asked twice. What the empty one cost is in the
    count, and its eye has nothing to look at. The month holds the worst case of the one nobody
    knows the cost of, and ``spesa`` says that and nothing else."""
    answers = (
        answer(ANSWERS[0]),
        answer(ANSWERS[1], stop_reason="max_tokens"),
        answer(stop_reason="max_tokens", output_tokens=4096, blocks=[]),
        timeout_error(),
        answer(ANSWERS[4]),
    )
    async with served(monkeypatch, tmp_path, *answers) as (world, client):
        tommaso = Tommaso(world)
        one = proof(tommaso)
        lines = await walked(one, (3,))
        await asyncio.to_thread(script().the_measure, one)

    assert len(client.messages.calls) == 5, "each once"
    failures = [line for line in lines if "FALLITO" in line]
    assert len(failures) == 4, "\n".join(lines)
    assert "finisce con 'max_tokens'" in failures[0]
    assert "provider.no_output" in failures[1]
    assert "provider.timeout" in failures[2]
    assert "il prenotato è passato da 0 a 2.032768" in failures[3]
    assert "lo speso" not in failures[3], "the empty one is counted"
    assert any(ANSWERS[4] in line for line in lines) and one.report.stopped is None
    assert [call.tokens_out for call in one.calls] == [340, 340, 4096, 0, 340]
    assert len(tommaso.asked) == 3, "the first, the second and the fifth: the third has no text"
    assert sum("niente da guardare" in line for line in lines) == 1
    total = one.report.lines[-1]
    assert total.startswith("    in tutto: 0.0") and "1 di costo sconosciuto" in total


async def test_an_eye_that_says_no_is_not_a_proof_that_passed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, *map(answer, ANSWERS)) as (world, _):
        one = proof(Tommaso(world, says="n"))
        await walked(one, (3,))

    assert one.report.failures == 0 and one.report.refused == [3] * 4 and not one.report.ok


async def test_a_refusal_of_the_planner_stops_the_proof_at_step_2(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, said(NO_PLAN)) as (world, client):
        one = proof(Tommaso(world))
        lines = await walked(one, (2, 3, 4))

    assert one.report.stopped is not None and one.report.stopped[0] == 2
    assert any("planner.no_plan" in line for line in lines), "\n".join(lines)
    assert [call.model for call in one.calls] == [OPUS_5_6], "paid, and in the count"
    assert len(client.messages.calls) == 1, "no question to Sonnet after it"


async def test_a_plan_with_a_step_that_spends_is_not_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with served(monkeypatch, tmp_path, said(plan_of(ASK_STEP))) as (world, client):
        one = proof(Tommaso(world))
        lines = await walked(one, (2,))

    assert one.report.stopped is not None, "\n".join(lines)
    assert "uno step usa model.complete, che spende" in one.report.stopped[1]
    assert "nessuno step usa workspace.write_note" in one.report.stopped[1]
    assert not any("ela task run" in line for line in lines)
    assert len(client.messages.calls) == 1


async def test_a_question_that_names_another_model_gets_no_yes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A ``.env`` that sends the default route elsewhere, or a Core of before: nothing is spent."""
    route = json.dumps({"providers": ["anthropic"], "profile": "cheap"})
    async with served(monkeypatch, tmp_path, ELA_MODEL_DEFAULT_ROUTE=route) as (world, client):
        one = proof(Tommaso(world))
        await walked(one, (3,))

    assert one.report.stopped is not None and HAIKU_5_5 in one.report.stopped[1]
    assert "lo script non dà il sì" in one.report.stopped[1]
    assert client.messages.calls == []


async def test_a_pc_left_behind_is_found_by_the_model_that_answers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ADR 0086: the Core compares the provider and the profile, not the id."""
    module = script()
    async with served(monkeypatch, tmp_path) as (world, _):
        tommaso = Tommaso(world, model=SONNET_5_5_ID)
        monkeypatch.setattr(module.base, "on_battery", lambda: True)
        monkeypatch.setattr(module.time, "sleep", tommaso.the_node_works)
        one = proof(tommaso)
        lines = await walked(one, (5,))

    (failure,) = [line for line in lines if "FALLITO" in line]
    assert f"ha risposto {SONNET_5_5_ID!r}, non {SONNET_5_6!r}" in failure


async def test_a_call_that_fails_on_the_node_stops_step_5_with_its_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    async with served(monkeypatch, tmp_path) as (world, _):
        tommaso = Tommaso(world, fails=True)
        monkeypatch.setattr(module.base, "on_battery", lambda: True)
        monkeypatch.setattr(module.time, "sleep", tommaso.the_node_works)
        one = proof(tommaso)
        await walked(one, (5,))

    assert one.report.stopped is not None and one.report.stopped[0] == 5
    assert "provider.timeout" in one.report.stopped[1]
    assert len(one.calls) == 1


@pytest.mark.parametrize("comes", [True, False])
async def test_the_node_is_waited_for_and_then_the_proof_stops_before_the_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, comes: bool
) -> None:
    """Seven calls are paid when step 5 begins: an Enter pressed too early must not end it. And a
    PC that is not there stops it before anything is created: the proof is closed another day."""
    module = script()
    async with served(monkeypatch, tmp_path) as (world, client):
        tommaso = Tommaso(world, late=True)
        clock = Clock(iter(range(0, 10_000, 50)))
        if comes:
            clock.sleep = lambda seconds: tommaso.on_the_loop(tommaso.starts_the_node())
        monkeypatch.setattr(module, "time", clock)
        monkeypatch.setattr(module.base, "on_battery", lambda: True)
        one = proof(tommaso)
        steps = todo()[5][:2]
        await asyncio.to_thread(
            module.base.walk, one.report, {5: steps}, lambda n, its: module.a_step(n, its, one)
        )
        tasks = (await world.client.get("/tasks")).json()

    assert any("aspetto «un nodo disponibile" in line for line in one.report.lines)
    assert (one.report.stopped is None) == comes
    assert tasks == [] and client.messages.calls == []


async def test_a_node_that_never_delivers_stops_step_5(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    ticks = iter(range(0, 10_000, 50))
    async with served(monkeypatch, tmp_path) as (world, _):
        monkeypatch.setattr(module.base, "on_battery", lambda: True)
        monkeypatch.setattr(module, "time", Clock(ticks))
        one = proof(Tommaso(world))
        await walked(one, (5,))

    assert one.report.stopped == (5, "il nodo non ha risposto in 120 secondi")


class Clock:
    """The ``time`` of the script on a clock that jumps, and a wait that waits for nothing."""

    def __init__(self, ticks: Any) -> None:
        self.monotonic = lambda: next(ticks)

    def sleep(self, seconds: float) -> None:
        return None


async def test_the_world_of_step_1_is_read_from_the_ela_that_answers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A question that waits on a model of the list is no obstacle; the same question, the day the
    list no longer has that model, stops the proof with its id and the name."""
    module = script()

    def read(names: Sequence[str]) -> dict[str, str | None]:
        return {name: getattr(module, name)() for name in names}

    checks = ("silent", "a_node", "without_a_key", "without_a_cap", "too_little_left")
    async with served(monkeypatch, tmp_path) as (world, _):
        found = await asyncio.to_thread(read, checks)
        assert found == dict.fromkeys(checks)

        await walked(asked_and_left(proof(Tommaso(world))), (4,))
        assert (await asyncio.to_thread(read, ["a_model_that_left"])) == {"a_model_that_left": None}
        (waiting,) = (await world.client.get("/approvals")).json()
        monkeypatch.setattr(module, "MODELS", {OPUS_5_6: MODELS[OPUS_5_6]})
        gone = (await asyncio.to_thread(read, ["a_model_that_left"]))["a_model_that_left"]
        assert gone is not None and waiting["id"] in gone and HAIKU_5_5 in gone

        await Tommaso(world).starts_the_node()
        now = await asyncio.to_thread(read, ["a_node", "no_node_with_the_model"])
        assert now["a_node"] is not None and now["no_node_with_the_model"] is None


def asked_and_left(one: Any) -> Any:
    """A proof whose first ``task approve`` never happens: the question stays, waiting."""
    module = script()
    run = module.base.run

    def without_the_yes(line: str, limit: float | None = None) -> Any:
        if " approve " in line:
            raise module.base.Stop("no yes here")
        return run(line, limit)

    module.base.run = without_the_yes
    return one


async def test_a_month_with_too_little_left_is_said(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()
    async with served(monkeypatch, tmp_path, ELA_SPENDING_CAP_USD="4.26"):
        little = await asyncio.to_thread(module.too_little_left)
    assert little == "restano 4.26 USD, e una pianificazione ne prenota 4.262144"


@pytest.mark.parametrize(
    ("check", "path", "said_", "wrong"),
    [
        ("silent", "/health", None, "non risponde"),
        (
            "without_a_key",
            "/diagnostics",
            {"providers": {"anthropic": "UNAVAILABLE"}},
            "è UNAVAILABLE",
        ),
        ("without_a_key", "/diagnostics", {"providers": {}}, "è None"),
        ("without_a_cap", "/spend", {"cap": None, "left": None}, "GET /spend dice cap null"),
        ("too_little_left", "/spend", {"cap": None, "left": None}, "restano None USD"),
        ("no_node_with_the_model", "/devices", [], "nessuno dei nodi disponibili (0)"),
        ("no_node_with_the_model", "/devices", ["core-echo"], "nessuno dei nodi disponibili (1)"),
    ],
)
def test_a_world_that_lacks_something_is_said(
    monkeypatch: pytest.MonkeyPatch, check: str, path: str, said_: Any, wrong: str
) -> None:
    """The negative case of every check of the world that reads ELA's API; the good one, read from
    a real ELA, is the test above."""
    module = script()
    if path == "/devices" and said_:
        said_ = [
            {
                "id": "pc",
                "role": "WORKER",
                "available": True,
                "revoked_at": None,
                "available_tools": said_,
            }
        ]
    monkeypatch.setattr(module, "asked", lambda asked: {path: said_}[asked])

    assert wrong in str(getattr(module, check)())


# ----------------------------------------------------------------------------------------
# The whole
# ----------------------------------------------------------------------------------------


def test_the_note_and_the_file_carry_the_name_of_the_milestone() -> None:
    module = script()
    assert module.note_name(datetime(2027, 1, 7, 10, 15, 0)) == "prova-m14.8-20270107-101500.md"
    assert module.default_out().name.startswith("prova-m14.8-")


def test_the_proof_that_stops_at_step_1_says_it_in_the_file_and_asks_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = script()

    def no_git(*arguments: str) -> str:
        raise RuntimeError("git fetch: could not read from remote repository")

    monkeypatch.setattr(module.before, "git", no_git)
    out = tmp_path / "prova.txt"

    assert module.main(["--out", str(out)], ask=never_asked) == 1

    written = out.read_text(encoding="utf-8")
    assert f"[1] FERMATO: la prova richiede «{module.COMMIT}»" in written
    assert "could not read from remote repository" in written
    assert "passo 2" not in written and module.AFTER in written


@pytest.mark.parametrize(
    ("option", "run", "walked_", "lacks", "after"),
    [
        ([], "THE_WHOLE", list(STEPS), None, "AFTER"),
        (["--solo-il-mac"], "THE_MAC", [1, 2, 3, 4], "ONLY_THE_MAC", "AFTER_THE_MAC"),
        (["--solo-il-pc"], "THE_PC", [1, 5], "ONLY_THE_PC", "AFTER"),
    ],
)
@pytest.mark.parametrize("passes", [True, False])
def test_each_run_walks_its_steps_and_says_what_it_lacks_and_what_comes_after(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    option: list[str],
    run: str,
    walked_: list[int],
    lacks: str | None,
    after: str,
    passes: bool,
) -> None:
    """Decision 48: the proof is made in two days, and neither file passes for the whole of it. What
    a run lacks is at the top and right under the verdict, whether it passed or not; the last words
    are its own."""
    module = script()
    steps: list[int] = []

    def a_step(number: int, its: Any, one: Any) -> None:
        assert one.run is getattr(module, run)
        steps.append(number)
        if not passes:
            raise module.base.Stop("così vuole il test")

    monkeypatch.setattr(module, "a_step", a_step)
    out = tmp_path / "prova.txt"

    assert module.main(["--out", str(out), *option], ask=never_asked) == (0 if passes else 1)

    assert steps == (walked_ if passes else walked_[:1])
    lines = out.read_text(encoding="utf-8").splitlines()
    others = {module.ONLY_THE_MAC, module.ONLY_THE_PC}
    said_ = [] if lacks is None else [getattr(module, lacks)]
    assert [line for line in lines if line in others] == said_ * 2
    assert lines[2 : 2 + len(said_)] == said_, "at the top, under the name of the file"
    verdict = next(i for i, line in enumerate(lines) if line.startswith("La prova ") and i > 0)
    assert lines[verdict].startswith("La prova è passata" if passes else "La prova non è passata")
    assert lines[verdict + 1 :] == [*said_, getattr(module, after), f"Il file: {out}"]


def test_the_mac_alone_ends_without_the_pc_beside_it() -> None:
    """Decision 48: it was not unplugged, and the PC stays off until it is on ``main``."""
    module = script()

    assert "riattacca" in module.AFTER and "il Mac e il PC tutti e due" in module.AFTER
    assert "riattacca" not in module.AFTER_THE_MAC
    assert "il Mac resta su questo commit fino al merge" in module.AFTER_THE_MAC
    assert "sul PC ELA resta spenta finché non è su main" in module.AFTER_THE_MAC
    for after in (module.AFTER, module.AFTER_THE_MAC):
        assert "niente si rilancia: si torna dal revisore" in after


def test_the_two_parts_make_the_whole_and_are_not_taken_together(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    module = script()
    out = tmp_path / "prova.txt"

    assert (
        {*module.THE_MAC.steps, *module.THE_PC.steps} == set(module.THE_WHOLE.steps) == set(STEPS)
    )
    with pytest.raises(SystemExit) as refused:
        module.main(["--out", str(out), "--solo-il-mac", "--solo-il-pc"], ask=never_asked)
    assert refused.value.code == 2 and "not allowed with" in capsys.readouterr().err
    assert not out.exists()
