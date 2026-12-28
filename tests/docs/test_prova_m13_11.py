"""The proof by hand of M13.11 (``docs/GETTING_STARTED.md`` §37) and its script, kept together.

``scripts/prova_m13_11.py`` reads §37 with the reader of M6.3c; here the same reader reads it. The
proof is on two machines, and the PC is Tommaso's hand: no step is walked against a node here. What
is held: the steps and their kinds; the plans the steps give, which exist; the readings of the
script — the battery, the node that declares the browser, the live policies, the outcome of a stop —
with their negative cases; and that **nothing of the PC is run from the Mac**.
"""

from __future__ import annotations

import importlib.util
import io
import re
import sys
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests import machines
from tests.composition.support import _only_the_declared_environment  # noqa: F401 — the fixture

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prova_m13_11.py"
PLAN = re.compile(r"--file (docs/examples/[\w.-]+\.json)")


@cache
def script() -> ModuleType:
    sys.path.insert(0, str(SCRIPT.parent))
    try:
        spec = importlib.util.spec_from_file_location("prova_m13_11", SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(SCRIPT.parent))


def todo() -> dict[int, list[Any]]:
    module = script()
    found: dict[int, list[Any]] = module.base.steps(
        module.base.blocks(module.GUIDE.read_text(encoding="utf-8"), module.HEADING)
    )
    return found


def test_section_37_has_thirteen_steps_with_the_kinds_of_the_script() -> None:
    """Ten until 2026-12-11; the three of S4 since (327.2)."""
    steps = todo()

    assert list(steps) == list(range(1, 14))
    kinds = {block.kind for blocks in steps.values() for block in blocks}
    assert kinds == set(script().KINDS)


def test_the_312_comes_before_the_pull_of_the_pc() -> None:
    """Answer 312: the count of ``ELA_NODE_NAME`` on the PC, before ``git fetch``. And the PC takes
    ``main`` (decision 373, 2026-12-28): the proof was put off until after the merge."""
    lines = [line for block in todo()[1] if block.kind == "pc" for line in block.lines]

    assert "ELA_NODE_NAME" in lines[0]
    assert lines.index("git fetch origin") > 0
    assert lines.index("git checkout --detach origin/main") > lines.index("git fetch origin")


def test_every_command_of_the_pc_is_shown_and_none_is_run_from_the_mac(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = script()

    def never(line: str, limit: float | None = None) -> Any:
        raise AssertionError(f"the Mac ran a line of the PC: {line}")

    monkeypatch.setattr(module.base, "run", never)
    report = module.base.Report(io.StringIO())
    asked: list[str] = []
    proof = module.Proof(report, asked.append)
    block = next(block for block in todo()[1] if block.kind == "pc")

    module.on_the_pc(1, block, proof)

    assert any("PS> " in line and "ELA_NODE_NAME" in line for line in report.lines)
    assert len(asked) == 1


def test_the_plans_the_steps_give_exist() -> None:
    commands = [
        line
        for blocks in todo().values()
        for block in blocks
        if block.kind == "comando"
        for line in block.lines
    ]
    plans = {found.group(1) for line in commands if (found := PLAN.search(line)) is not None}

    assert plans
    assert all((ROOT / plan).is_file() for plan in plans), plans


def test_a_step_that_must_go_to_the_pc_is_created_trusted() -> None:
    """The SPEC of the proof: `--privacy TRUSTED` where a step must be able to go to the PC."""
    for number in (2, 4, 5, 7, 8, 10, 11, 12, 13):
        creates = [
            line
            for block in todo()[number]
            if block.kind == "comando"
            for line in block.lines
            if " task create " in line
        ]
        assert creates and all("--privacy TRUSTED" in line for line in creates), number
    nine = [line for block in todo()[9] for line in block.lines if " task create " in line]
    assert nine and "--privacy" not in nine[0], "the step on the Mac stays on the Mac"


@pytest.mark.parametrize(
    ("unplugged", "percent", "said"),
    [(True, 80, "passed"), (False, 80, "skipped"), (True, 49, "skipped"), (True, None, "skipped")],
    ids=["on-battery", "on-the-wall", "low", "unread"],
)
def test_the_battery_wants_the_mac_unplugged_and_at_least_half(
    unplugged: bool, percent: int | None, said: str
) -> None:
    module = script()
    report = module.base.Report(io.StringIO())
    proof = module.Proof(report, lambda _: "", battery=lambda: (unplugged, percent))

    if said == "passed":
        module.a_battery(2, proof)
        assert report.failures == 0 and any("PASSATO" in line for line in report.lines)
    else:
        with pytest.raises(module.base.Stop):
            module.a_battery(2, proof)
        assert any("SALTATO" in line for line in report.lines)


def test_the_battery_is_read_from_pmset() -> None:
    printed = (
        "Now drawing from 'Battery Power'\n"
        " -InternalBattery-0 (id=1)\t73%; discharging; 4:10 remaining present: true\n"
    )

    assert script().battery_percent(printed) == 73
    assert script().battery_percent("Now drawing from 'AC Power'\n") is None


def test_a_node_that_declares_the_browser_is_seen_and_the_mac_is_not_one() -> None:
    module = script()

    assert module.a_node_with_the_browser(
        [
            {"name": "local", "available_tools": []},
            {"name": "pc", "available_tools": ["browser-read"]},
        ]
    )
    assert not module.a_node_with_the_browser(
        [
            {"name": "local", "available_tools": ["browser-read"]},
            {"name": "pc", "available_tools": []},
        ]
    )


def test_a_live_policy_of_the_browser_is_seen_and_another_is_not() -> None:
    module = script()

    assert module.live_browser_policies(
        {"policies": [{"short": "ab12cd34", "capability": "browser.act"}]}
    ) == ["ab12cd34"]
    assert (
        module.live_browser_policies({"policies": [{"short": "ef56ab78", "capability": "fs.read"}]})
        == []
    )


PC = "5ddae87a-6eb1-4fb0-947c-f912fce6c026"
OTHER = "0b9d2f6e-0000-4b00-8a00-000000000002"
CLAIM = {"status": "STARTED", "device_id": PC, "error": None}
STOPPED_ON_THE_PC = {
    "status": "CANCELLED",
    "device_id": PC,
    "output": {},
    "error": {
        "code": "execution.stopped",
        "message": "the task was stopped before browser-act acted, on the node",
        "device_id": PC,
    },
}
"""The two results of step 10 as ``GET /tasks/{id}/results`` served them on 2026-12-15 (A3): no
``metadata`` — the API does not serve it."""


@pytest.mark.parametrize(
    ("outcome", "claim", "said"),
    [
        (STOPPED_ON_THE_PC, CLAIM, True),
        (
            {**STOPPED_ON_THE_PC, "error": {**STOPPED_ON_THE_PC["error"], "device_id": OTHER}},
            CLAIM,
            False,
        ),
        (STOPPED_ON_THE_PC, None, False),
        (
            {**STOPPED_ON_THE_PC, "error": {"code": "node.unanswered", "device_id": PC}},
            CLAIM,
            False,
        ),
        ({"status": "SUCCEEDED", "device_id": PC, "error": None, "output": {}}, CLAIM, False),
        (None, CLAIM, False),
    ],
    ids=[
        "stopped-on-the-node-of-the-claim",
        "another-node",
        "no-claim",
        "unanswered",
        "acted",
        "nothing",
    ],
)
def test_a_stop_without_an_effect_is_read_from_what_the_api_serves(
    outcome: dict[str, Any] | None, claim: dict[str, Any] | None, said: bool
) -> None:
    """The 344: until 2026-12-15 the script read ``metadata.point``, which ``GET
    /tasks/{id}/results`` never serves — on the real ELA the reading could never be true. Now:
    ``CANCELLED``, ``execution.stopped``, and the node of the error the node of the claim."""
    assert script().stopped_without_acting(outcome, claim) is said


def test_the_outcome_is_not_the_record_of_the_claim() -> None:
    module = script()
    started = {"status": "STARTED"}
    cancelled = {"status": "CANCELLED"}

    assert module.claimed([started]) and not module.claimed([cancelled])
    assert module.outcome_of([started, cancelled]) == cancelled
    assert module.outcome_of([started]) is None


# ----------------------------------------------------------------------------------------
# S4 (ADR 0082) and the 324 (b)
# ----------------------------------------------------------------------------------------


class Answers:
    """The API of ELA as the script reads it: one answer per path."""

    def __init__(self, **by_path: Any) -> None:
        self.by_path = by_path

    def get(self, path: str) -> Any:
        return self.by_path[path]


TASK = "4d3f6e1a-0000-4b00-8a00-000000000001"


@pytest.mark.parametrize(
    ("page", "said"),
    [
        ({"machine": "pc (0b9d2f6e)", "until": "2026-12-11T10:00:00Z", "in_use": False}, True),
        ({"machine": None, "until": None, "in_use": False}, False),
        ({"machine": "pc (0b9d2f6e)", "until": None, "in_use": True}, False),
        (None, False),
    ],
    ids=["held-on-the-pc", "held-on-the-core", "in-use", "none"],
)
def test_a_page_held_on_a_node_is_read_from_the_task(page: Any, said: bool) -> None:
    module = script()
    report = module.base.Report(io.StringIO())
    proof = module.Proof(report, lambda _: "")
    turn = module.Turn(task_id=TASK)
    api = Answers(**{f"/tasks/{TASK}": {"page": page}})

    if said:
        module.a_page(11, turn, proof, api)
        assert report.failures == 0 and any("pc (0b9d2f6e)" in line for line in report.lines)
    else:
        with pytest.raises(module.base.Stop):
            module.a_page(11, turn, proof, api)
        assert report.failures == 1


@pytest.mark.parametrize(
    ("results", "failures"),
    [
        ([{"status": "STARTED"}, {"status": "SUCCEEDED", "output": {"text": "x"}}], 0),
        (
            [{"status": "SUCCEEDED", "output": {"killed": {"os_update_handler.exe": 1}}}],
            1,
        ),
        ([{"status": "STARTED"}], 1),
    ],
    ids=["nothing-killed", "a-kill", "no-outcome"],
)
def test_what_the_closing_on_the_pc_killed_is_read_from_the_outcome(
    results: list[dict[str, Any]], failures: int
) -> None:
    """The 324 (b): on the PC a healthy closing kills nothing (E2, E7); a kill is said by name."""
    module = script()
    report = module.base.Report(io.StringIO())
    proof = module.Proof(report, lambda _: "")
    turn = module.Turn(task_id=TASK)

    module.the_killed(2, turn, proof, Answers(**{f"/tasks/{TASK}/results": results}))

    assert report.failures == failures
    if failures and "killed" in str(results):
        assert any("os_update_handler.exe" in line for line in report.lines)


def test_the_plan_of_s4_is_one_the_catalogue_takes_and_its_second_step_continues() -> None:
    """``docs/examples/a-page-held-on-the-pc.json``: every step valid for its capability, the
    first leaving its page — the step right after it continues —, and the second opening none."""
    import json

    from ela.permissions import production_catalogue, validate_arguments

    plan = json.loads((ROOT / "docs/examples/a-page-held-on-the-pc.json").read_text("utf-8"))
    from ela.domain import CapabilityId

    catalogue = production_catalogue(sites=("httpbin.org",))
    first, second = plan["steps"]

    for one in plan["steps"]:
        (capability,) = one["required_capabilities"]
        validate_arguments(catalogue.get(CapabilityId(capability)), one["arguments"])
    assert "continues" not in first["arguments"] and "path" in first["arguments"]
    assert second["arguments"]["continues"] is True and "path" not in second["arguments"]
    assert second["dependencies"] == [first["id"]]


# ----------------------------------------------------------------------------------------
# The 343: the command of a stop, already ended when the stop closes it
# ----------------------------------------------------------------------------------------


class Ended:
    """A command of the guide started in a group of its own: ended and not collected, or still
    running — what ``closed`` gets in the ``finally`` of a stop."""

    def __init__(self, returncode: int | None) -> None:
        self.pid = 424242
        self.returncode = returncode
        self.collected = False

    def poll(self) -> int | None:
        return self.returncode

    def communicate(self) -> tuple[str, str]:
        self.collected = True
        return "", ""


def refused(pid: int, number: int) -> None:
    """``killpg`` as a Mac answers it for the group of a command ended and not collected
    (measured on 2026-12-15, ``sonde-343/killpg-mac.txt`` in the workshop)."""
    import errno

    raise PermissionError(errno.EPERM, "Operation not permitted")


def test_a_command_that_already_ended_is_closed_without_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 343: at step 10 the ``ela task run`` in the background had returned long before the
    ``finally`` of the stop, and on the Mac ``killpg`` on its group said ``EPERM``: the script died
    with no verdict. The precondition is built — ``killpg`` says it —, so the test is red before the
    repair on every runner, also where ``killpg`` on a zombie succeeds."""
    module = script()
    monkeypatch.setattr(module.base.os, "killpg", refused)
    command = Ended(returncode=0)

    module.base.closed(command)

    assert command.collected


def test_an_eperm_for_a_command_still_running_stays_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 343, the negative case: a group the script cannot signal while its command runs is not
    a command that ended."""
    module = script()
    monkeypatch.setattr(module.base.os, "killpg", refused)
    command = Ended(returncode=None)

    with pytest.raises(PermissionError):
        module.base.closed(command)
    assert not command.collected


@machines.needs(machines.DARWIN_KERNEL, why="the EPERM of killpg on a zombie is a Mac's")
def test_on_a_mac_the_group_of_a_command_ended_and_not_collected_is_closed() -> None:
    """The 343 on the real kernel: a command in a group of its own, ended — seen by ``kqueue``,
    which does not collect it — and closed as the stop closes it."""
    import select
    import signal
    import subprocess

    module = script()
    waiting = subprocess.Popen(  # noqa: S603 — this interpreter, the test's own command
        [sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    try:
        queue = select.kqueue()
        exit_of = select.kevent(
            waiting.pid,
            filter=select.KQ_FILTER_PROC,
            flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
            fflags=select.KQ_NOTE_EXIT,
        )
        queue.control([exit_of], 0)
        waiting.send_signal(signal.SIGTERM)
        assert queue.control(None, 1, 30), "the command did not end"

        module.base.closed(waiting)  # type: ignore[arg-type]
    finally:
        if waiting.returncode is None:
            waiting.kill()
            waiting.wait()

    assert waiting.returncode == -signal.SIGTERM


# ----------------------------------------------------------------------------------------
# The 344: every key the script reads from the API is in the schema of its route
# ----------------------------------------------------------------------------------------


ROUTERS = (
    "ela.api.tasks",
    "ela.api.results",
    "ela.api.devices",
    "ela.api.policies",
    "ela.api.approvals",
)
"""The modules whose routes the script reads, each with its ``router``."""
SEGMENT = re.compile(r"\[\]|[^.\[\]]+")


def served(route: str) -> Any:
    """What ``GET route`` serves, as the route itself declares it (its ``response_model``)."""
    import importlib

    from fastapi.routing import APIRoute

    for name in ROUTERS:
        for one in importlib.import_module(name).router.routes:
            if isinstance(one, APIRoute) and one.path == route and "GET" in one.methods:
                return one.response_model
    raise AssertionError(f"no GET {route} among the routes of {ROUTERS}")


def free_keys() -> dict[str, frozenset[str]]:
    """The keys of a free-form payload the script may read — each one a constant of the product
    that writes it into that payload."""
    from ela.ports import KILLED

    return {"output": frozenset({KILLED})}


def _unwrapped(annotation: Any) -> Any:
    import types
    import typing

    from pydantic import BaseModel

    while True:
        origin = typing.get_origin(annotation)
        if origin is typing.Annotated:
            annotation = typing.get_args(annotation)[0]
        elif origin in (typing.Union, types.UnionType):
            arms = [one for one in typing.get_args(annotation) if one is not type(None)]
            models = [one for one in arms if isinstance(one, type) and issubclass(one, BaseModel)]
            annotation = models[0] if models else arms[0]
        else:
            return annotation


def in_the_schema(schema: Any, path: str) -> bool:
    """Whether ``path`` — ``[]`` an element of a list — is in ``schema``: a field of a model at
    every step, or, inside a free-form payload, a key the product writes there
    (:func:`free_keys`)."""
    import collections.abc
    import typing

    from pydantic import BaseModel

    segments = SEGMENT.findall(path)
    current, field = schema, ""
    for index, segment in enumerate(segments):
        current = _unwrapped(current)
        origin = typing.get_origin(current)
        if segment == "[]":
            if origin not in (tuple, list):
                return False
            current = typing.get_args(current)[0]
        elif isinstance(current, type) and issubclass(current, BaseModel):
            if segment not in current.model_fields:
                return False
            # The hints and not the field's annotation: a model declared before the one it names
            # keeps a forward reference there.
            hints = typing.get_type_hints(current, include_extras=True)
            current, field = hints[segment], segment
        elif origin in (collections.abc.Mapping, dict):
            return index == len(segments) - 1 and segment in free_keys().get(field, frozenset())
        else:
            return False
    return True


def _key(node: Any, constants: dict[str, str]) -> str | None:
    import ast

    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    return None


def unread(source: str, reads: Any) -> list[str]:
    """What the closed world of :data:`READS` lacks in ``source``: a function that reads a key of
    an answer and is not there, a key it reads that its paths do not name, a name that is no
    function. A route — a string that begins with ``/`` — is not a key."""
    import ast

    tree = ast.parse(source)
    constants = {
        target.id: node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign | ast.AnnAssign)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
        for target in ([node.target] if isinstance(node, ast.AnnAssign) else node.targets)
        if isinstance(target, ast.Name)
    }
    functions = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    problems = [f"{name}: no such function" for name in reads if name not in functions]
    for name, function in functions.items():
        keys: set[str] = set()
        for node in ast.walk(function):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "get"
                and node.args
            ):
                key = _key(node.args[0], constants)
            elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
                key = _key(node.slice, constants)
            else:
                continue
            if key is not None and not key.startswith("/"):
                keys.add(key)
        if not keys:
            continue
        if name not in reads:
            problems.append(f"{name} reads {sorted(keys)} and is not in READS")
            continue
        named = {one for path in reads[name][1] for one in SEGMENT.findall(path) if one != "[]"}
        problems += [f"{name} reads {key!r}, which no path of it names" for key in keys - named]
    return problems


def test_every_key_the_script_reads_from_the_api_is_in_the_schema_of_its_route() -> None:
    """The 344, at closed world: every key a function of the script reads is in ``READS``, and
    every path there is in what its route serves — for ``ferma``, ``pagina``, ``aspetta``,
    ``uccisi``, the answers, the devices and the policies."""
    module = script()

    assert unread(SCRIPT.read_text(encoding="utf-8"), module.READS) == []
    for name, (route, paths) in module.READS.items():
        schema = served(route)
        missing = [path for path in paths if not in_the_schema(schema, path)]
        assert missing == [], f"{name}: {missing} not in what GET {route} serves"


def test_the_reading_of_before_is_refused_by_the_schema() -> None:
    """The 344, the negative case of the schema: ``metadata.point`` — what the script read until
    2026-12-15 — is not in what ``GET /tasks/{id}/results`` serves; a key of ``output`` no
    constant of the product writes is not either; ``killed`` is."""
    results = served("/tasks/{task_id}/results")

    assert not in_the_schema(results, "[].metadata.point")
    assert not in_the_schema(results, "[].output.point")
    assert in_the_schema(results, "[].output.killed")
    assert in_the_schema(served("/tasks/{task_id}"), "page.in_use")
    assert not in_the_schema(served("/tasks/{task_id}"), "page.held")


def test_a_key_read_and_not_declared_is_said() -> None:
    """The 344, the negative cases of the closed world: a key a function reads that its paths do
    not name; a function that reads and is not there; a name that is no function."""
    source = (
        'POINT = "point"\n'
        "def outcome(results):\n"
        "    return results[0].get('metadata', {}).get(POINT)\n"
        "def page(detail, api):\n"
        "    api.get('/tasks/x')\n"
        "    return detail['page']\n"
    )
    reads = {
        "outcome": ("/tasks/{task_id}/results", ("[].status",)),
        "gone": ("/devices", ("[].name",)),
    }

    problems = unread(source, reads)

    assert "gone: no such function" in problems
    assert any("'metadata'" in one for one in problems)
    assert any("'point'" in one for one in problems)
    assert "page reads ['page'] and is not in READS" in problems


# ----------------------------------------------------------------------------------------
# The 345: after a FALLITO, the script asks
# ----------------------------------------------------------------------------------------


def rounds_of(
    monkeypatch: pytest.MonkeyPatch, plan: list[str], answers: list[str]
) -> tuple[Any, Any, list[str]]:
    """A step whose rounds do what ``plan`` says — ``pass``, ``fail``, ``fail-stop`` (a FALLITO
    that stops), ``skip-stop`` (a SALTATO that stops), ``again`` (a DA RIPETERE) —, and Tommaso's
    answers in order."""
    module = script()
    report = module.base.Report(io.StringIO())
    asked: list[str] = []

    def ask(question: str) -> str:
        asked.append(question)
        return answers.pop(0)

    proof = module.Proof(report, ask)
    left = list(plan)

    def a_round(number: int, todo: Any, turn: Any, proof: Any) -> None:
        what = left.pop(0)
        if what == "pass":
            proof.passed(number, "ok")
        elif what == "fail":
            proof.report.failure(number, "mancano")
        elif what == "fail-stop":
            proof.report.failure(number, "ancora RUNNING")
            raise module.base.Stop("ancora RUNNING")
        elif what == "skip-stop":
            proof.report.skipped(number, "attaccato alla corrente")
            raise module.base.Stop("attaccato alla corrente")
        elif what == "again":
            turn.again = "il «ferma» è arrivato tardi"

    monkeypatch.setattr(module, "a_round", a_round)
    return module, proof, asked


def test_a_failure_asks_and_a_repeat_that_passes_is_counted_at_its_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 345: on 2026-12-15 the script went on after «[4] FALLITO» and nobody saw it."""
    module, proof, asked = rounds_of(monkeypatch, ["fail", "pass"], ["x", "r"])

    module.a_step(4, [], proof)

    assert len(asked) == 2, "an answer that is neither r nor f is asked again"
    assert proof.report.failures == 1, "the FALLITO stays counted"
    assert proof.report.passes == {2: 1}
    assert any("giro 2" in line for line in proof.report.lines)


@pytest.mark.parametrize(
    "plan", [["fail"], ["fail-stop"], ["again"]], ids=["fail", "stop", "again"]
)
def test_after_a_failure_tommaso_may_stop_the_proof(
    monkeypatch: pytest.MonkeyPatch, plan: list[str]
) -> None:
    module, proof, asked = rounds_of(monkeypatch, plan, ["f"])

    with pytest.raises(module.base.Stop, match="fermare la prova"):
        module.a_step(4, [], proof)
    assert len(asked) == 1


def test_a_step_that_fails_three_times_stops_the_proof_without_a_fourth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, proof, asked = rounds_of(monkeypatch, ["fail", "fail-stop", "fail"], ["r", "r"])

    with pytest.raises(module.base.Stop, match="terzo giro"):
        module.a_step(4, [], proof)
    assert len(asked) == 2 and proof.report.failures == 3


def test_a_step_skipped_stops_as_before_and_a_step_that_passes_asks_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, proof, asked = rounds_of(monkeypatch, ["skip-stop"], [])
    with pytest.raises(module.base.Stop, match="corrente"):
        module.a_step(2, [], proof)
    assert asked == []

    module, proof, asked = rounds_of(monkeypatch, ["pass"], [])
    module.a_step(2, [], proof)
    assert asked == [] and proof.report.passes == {1: 1}


# ----------------------------------------------------------------------------------------
# The 346: the yes and the no stay Tommaso's, and are read back from ELA
# ----------------------------------------------------------------------------------------


QUESTION = "81ab7304-2de8-5c9b-9e66-7d2c8f907866"


class Asked:
    """The API as the answer reads it: ``GET /approvals`` one answer after another — the last one
    stays —, and the task."""

    def __init__(self, approvals: list[list[dict[str, Any]]], state: str) -> None:
        self.approvals, self.state = approvals, state

    def get(self, path: str) -> Any:
        if path == "/approvals":
            return self.approvals.pop(0) if len(self.approvals) > 1 else self.approvals[0]
        assert path == f"/tasks/{TASK}"
        return {"state": self.state}


def block_of(number: int, kind: str) -> Any:
    (found,) = [block for block in todo()[number] if block.kind == kind]
    return found


def answered(
    monkeypatch: pytest.MonkeyPatch, kind: str, api: Asked, number: int = 4
) -> tuple[Any, Any, list[str]]:
    module = script()

    def never(line: str, limit: float | None = None) -> Any:
        raise AssertionError(f"the script gave the answer itself: {line}")

    monkeypatch.setattr(module.base, "run", never)
    report = module.base.Report(io.StringIO())
    asked: list[str] = []
    proof = module.Proof(report, lambda question: asked.append(question) or "")
    module.an_answer(number, block_of(number, kind), module.Turn(task_id=TASK), proof, api)
    return module, report, asked


WAITING = [{"id": QUESTION, "task_id": TASK}]


def test_the_yes_is_printed_with_the_two_ids_and_never_given_by_the_script(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 346 (b): the command ready to copy, with the true ids — no placeholder."""
    _, report, asked = answered(monkeypatch, "sì", Asked([WAITING, []], "QUEUED"))

    command = f"uv run ela task approve {TASK} --approval {QUESTION}"
    assert any(line.strip() == command for line in report.lines)
    assert not any("<" in line and "id>" in line for line in report.lines)
    assert len(asked) == 1 and report.failures == 0


def test_a_question_still_waiting_after_the_enter_is_said_and_asked_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 346 (a): on 2026-12-15 an Enter before the yes lost the first run of the proof."""
    _, report, asked = answered(monkeypatch, "sì", Asked([WAITING, WAITING, WAITING, []], "QUEUED"))

    assert len(asked) == 3
    assert sum("ancora in attesa" in line for line in report.lines) == 2
    assert report.failures == 0


@pytest.mark.parametrize(
    ("kind", "number", "state", "failures"),
    [("no", 9, "DENIED", 0), ("no", 9, "QUEUED", 1), ("sì", 4, "DENIED", 1)],
    ids=["a-no", "a-no-that-queued", "a-yes-that-denied"],
)
def test_after_the_answer_the_task_is_queued_by_a_yes_and_denied_by_a_no(
    monkeypatch: pytest.MonkeyPatch, kind: str, number: int, state: str, failures: int
) -> None:
    _, report, _ = answered(monkeypatch, kind, Asked([WAITING, []], state), number)

    assert report.failures == failures


@pytest.mark.parametrize(
    "waiting", [[], [WAITING[0], {**WAITING[0], "id": "x"}]], ids=["none", "two"]
)
def test_a_task_without_one_question_waiting_stops_the_step(
    monkeypatch: pytest.MonkeyPatch, waiting: list[dict[str, Any]]
) -> None:
    module = script()
    with pytest.raises(module.base.Stop):
        answered(monkeypatch, "sì", Asked([waiting], "QUEUED"))


def test_every_answer_of_section_37_is_a_yes_or_a_no_block_with_the_two_ids() -> None:
    """The 346: no ``mano`` asks for an answer any more, and every ``sì`` and ``no`` is one command
    with the task and the question."""
    for blocks in todo().values():
        for block in blocks:
            if block.kind in ("sì", "no"):
                (line,) = block.lines
                verb = "approve" if block.kind == "sì" else "deny"
                assert line == f"uv run ela task {verb} <id> --approval <approval-id>"
            else:
                assert "<approval-id>" not in block.body, block


# ----------------------------------------------------------------------------------------
# The 347: --dal-passo
# ----------------------------------------------------------------------------------------


def walked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *argv: str
) -> tuple[list[int], str, int]:
    module = script()
    steps: list[int] = []
    monkeypatch.setattr(module, "a_step", lambda number, its, proof: steps.append(number))
    monkeypatch.setattr(module, "preconditions", lambda report: True)
    out = tmp_path / "prova.txt"
    code = module.main(["--out", str(out), *argv], ask=lambda _: "")
    return steps, out.read_text(encoding="utf-8"), code


def test_from_a_step_the_machine_checks_run_and_the_file_says_where_it_began(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    steps, written, _ = walked(monkeypatch, tmp_path, "--dal-passo", "7")

    assert steps == list(range(7, 14)), "step 1's blocks are not walked; the checks are"
    said = "Questa corsa è partita dal passo 7: i passi da 1 a 6 non ci sono in questo file"
    assert written.count(said) == 2


def test_without_a_step_the_proof_is_whole_and_a_step_that_is_not_there_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    steps, written, _ = walked(monkeypatch, tmp_path)
    assert steps == list(range(1, 14)) and "partita dal passo" not in written

    with pytest.raises(SystemExit):
        walked(monkeypatch, tmp_path, "--dal-passo", "14")


# ----------------------------------------------------------------------------------------
# The 349 and the 350: the screen, and the Mac asleep
# ----------------------------------------------------------------------------------------


def test_the_text_read_goes_to_the_screen_and_not_to_the_file(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The 349: step 7's text, read as Tommaso, on the screen alone."""
    import subprocess

    module = script()
    printed = "news.ycombinator.com  tommaso (42) | logout\n"
    monkeypatch.setattr(
        module.base,
        "run",
        lambda line, limit=None: subprocess.CompletedProcess(line, 0, printed, ""),
    )
    file = io.StringIO()
    proof = module.Proof(module.base.Report(file), lambda _: "")

    module.on_the_screen(7, block_of(7, "schermo"), module.Turn(task_id=TASK), proof)

    assert "logout" in capsys.readouterr().out
    assert "logout" not in file.getvalue() and f"ela task results {TASK}" in file.getvalue()


def test_a_screen_whose_command_fails_is_failed_and_stops(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    module = script()
    monkeypatch.setattr(
        module.base,
        "run",
        lambda line, limit=None: subprocess.CompletedProcess(line, 4, "", "ela: not_found\n"),
    )
    proof = module.Proof(module.base.Report(io.StringIO()), lambda _: "")

    with pytest.raises(module.base.Stop):
        module.on_the_screen(7, block_of(7, "schermo"), module.Turn(task_id=TASK), proof)
    assert proof.report.failures == 1


PMSET = "".join(
    f"2026-12-15 {at} +0100 {kind:<20}\t{said}\n"
    for at, kind, said in (
        ("02:59:58", "Sleep", "Entering Sleep state due to 'Idle Sleep' 12 secs"),
        ("03:05:03", "Sleep", "Entering Sleep state due to 'Clamshell Sleep' 4 secs"),
        ("03:05:04", "Kernel Client Acks", "Delays to Sleep notifications: [AppleSMC] Sleep"),
        ("03:05:07", "DarkWake", "DarkWake from Deep Idle [CDNP] : due to wifibt 45 secs"),
        ("03:05:07", "Wake Requests", "[*process=mDNSResponder request=Maintenance]"),
        ("03:05:52", "Sleep", "Entering Sleep state due to 'Maintenance Sleep' 1024 secs"),
        ("03:22:56", "DarkWake", "DarkWake from Deep Idle [CDNP] : due to rtc 2 secs"),
        ("03:54:37", "Wake", "Wake from Deep Idle [CDNVA] : due to lid"),
        ("03:54:38", "WakeDetails", "DriverReason:lid"),
    )
)
"""Lines of ``pmset -g log`` of the kinds the old ``grep`` of step 13 took too — ``Kernel Client
Acks``, ``Wake Requests`` — and one before the step."""


def test_the_command_of_step_13_lists_only_sleep_darkwake_and_wake_since_the_step_began(
    tmp_path: Path,
) -> None:
    """The 350: the old ``grep -E " (Sleep|Wake) "`` took «Wake Requests» and «Client Acks» too."""
    import datetime
    import subprocess

    module = script()
    (line,) = [
        one
        for block in todo()[13]
        if block.kind == "comando"
        for one in block.lines
        if one.startswith("pmset")
    ]
    log = tmp_path / "pmset.log"
    log.write_text(PMSET, encoding="utf-8")
    turn = module.Turn(task_id=TASK, began=datetime.datetime(2026, 12, 15, 3, 0, 0))
    command = module.filled(line, turn).replace("pmset -g log", f"cat '{log}'")

    printed = subprocess.run(  # noqa: S602 — the guide's own line, on the test's file
        command, shell=True, capture_output=True, text=True, check=True
    ).stdout

    kinds = [row.split()[3] for row in printed.splitlines()]
    assert kinds == ["Sleep", "DarkWake", "Sleep", "DarkWake", "Wake"]
    assert "02:59:58" not in printed


# ----------------------------------------------------------------------------------------
# Step 13: how long the Mac slept, read by the script and not by the eye (358)
# ----------------------------------------------------------------------------------------

SLEPT = "".join(
    f"2026-12-15 {at} +0100 {kind:<20}\t{why}\n"
    for at, kind, why in (
        ("03:05:03", "Sleep", "'Clamshell Sleep' 4 secs"),
        ("03:05:07", "DarkWake", "wifibt 45 secs"),
        ("03:05:52", "Sleep", "'Maintenance Sleep' 1024 secs"),
        ("03:22:56", "DarkWake", "rtc/SleepService 2 secs"),
        ("03:22:58", "Sleep", "'Sleep Service Back to Sleep' 839 secs"),
        ("03:36:57", "DarkWake", "wifibt 45 secs"),
        ("03:37:42", "Sleep", "'Maintenance Sleep' 1015 secs"),
        ("03:54:37", "Wake", "lid"),
    )
)
"""The lines of ``pmset -g log`` of 2026-12-15, as ``docs/milestones/M13.11.md`` keeps them (A6)."""


def a_log(*rows: tuple[str, str]) -> str:
    return "".join(f"2027-01-06 {at} +0100 {kind:<20}\tdue to 'x' 9 secs\n" for at, kind in rows)


def test_the_longest_wait_of_a_node_without_the_core_is_derived_from_the_constants() -> None:
    """358 (a): the longest of the three ways the Core falls — the Mac asleep with the long poll in
    flight —, from the constants of the node. The script holds the number and the guide writes it:
    a constant that moves makes this red, and both are written again."""
    from ela.composition.settings import DEFAULT_NODE_RETRY_CEILING, DEFAULT_NODE_RETRY_SECONDS
    from ela.node.client import ASK_TIMEOUT_SECONDS, CONNECT_TIMEOUT_SECONDS

    ceiling, wait = DEFAULT_NODE_RETRY_CEILING, DEFAULT_NODE_RETRY_SECONDS
    asleep_with_the_long_poll = (
        ASK_TIMEOUT_SECONDS + wait + (ceiling - 1) * CONNECT_TIMEOUT_SECONDS + (ceiling - 2) * wait
    )
    asleep = ceiling * (CONNECT_TIMEOUT_SECONDS + wait) - wait
    refused = ceiling * wait

    module = script()
    assert module.NODE_GIVES_UP == max(asleep_with_the_long_poll, asleep, refused) == 890
    said = module.lasted(module.NODE_GIVES_UP)
    assert said == "14m50s"
    (block,) = [one for one in todo()[13] if one.kind == "sonno"]
    assert said in " ".join(block.lines), "the guide writes the number of the script"


async def test_the_cycle_of_the_node_gives_up_after_the_time_the_constants_say(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The derivation above, on the cycle itself: ``forever`` with a Core that falls asleep while
    the node's long poll is in flight, on a clock that only the waits move."""
    import httpx

    from ela.composition.settings import DEFAULT_NODE_RETRY_CEILING, DEFAULT_NODE_RETRY_SECONDS
    from ela.node import runner
    from ela.node.client import ASK_TIMEOUT_SECONDS, CONNECT_TIMEOUT_SECONDS

    clock = {"now": 0.0, "asleep": False}

    async def sleep(seconds: float) -> None:
        clock["now"] += seconds

    class Sleeping:
        """The node's half that ``forever`` calls, with nothing in hand and no page."""

        held = None

        async def refresh(self) -> None: ...

        async def announce(self) -> None: ...

        async def report(self) -> None:
            if clock["asleep"]:
                clock["now"] += CONNECT_TIMEOUT_SECONDS
                raise httpx.ConnectTimeout("asleep")

        async def held_pages(self) -> None: ...

        def holds_a_page(self) -> bool:
            return False

        async def turn(self) -> None:
            clock["asleep"] = True
            clock["now"] += ASK_TIMEOUT_SECONDS
            raise httpx.ReadTimeout("asleep with the long poll in flight")

    monkeypatch.setattr(runner.asyncio, "sleep", sleep)
    with pytest.raises(runner.CoreUnreachable):
        await runner.forever(
            Sleeping(),  # type: ignore[arg-type]
            wait=DEFAULT_NODE_RETRY_SECONDS,
            ceiling=DEFAULT_NODE_RETRY_CEILING,
        )

    assert clock["now"] == script().NODE_GIVES_UP


def test_the_night_of_december_the_15th_passes() -> None:
    """358: 17m04s and 16m55s against 14m50s, and 49m34s of lid closed in all."""
    module = script()

    slept = module.slept_in(SLEPT)

    assert slept.closed == 49 * 60 + 34
    assert slept.stretches == (4, 17 * 60 + 4, 13 * 60 + 59, 16 * 60 + 55)
    assert module.long_enough(slept)


@pytest.mark.parametrize(
    ("rows", "closed"),
    [
        (
            (
                ("10:00:00", "Sleep"),
                ("10:14:00", "DarkWake"),
                ("10:14:05", "Sleep"),
                ("10:28:55", "DarkWake"),
                ("10:29:00", "Sleep"),
                ("10:43:00", "Wake"),
            ),
            43 * 60,
        ),
        ((("10:00:00", "Sleep"), ("10:19:59", "Wake")), 19 * 60 + 59),
        ((("10:00:00", "Sleep"), ("10:20:00", "Wake")), 20 * 60),
        ((("10:00:00", "Sleep"), ("10:30:00", "DarkWake")), 0),
        ((("10:00:00", "DarkWake"), ("10:30:00", "Wake")), 0),
        ((), 0),
    ],
    ids=[
        "every-stretch-under-or-at-the-number",
        "a-long-stretch-and-under-twenty-minutes",
        "twenty-minutes-and-not-more",
        "the-lid-never-opened-again",
        "a-wake-with-no-sleep",
        "nothing",
    ],
)
def test_a_mac_that_did_not_sleep_enough_does_not_pass(
    rows: tuple[tuple[str, str], ...], closed: int
) -> None:
    """The negative cases, the one of the 358 first: more than twenty minutes in all, and every
    stretch under — or exactly at — the time after which a node has surely given up."""
    module = script()

    slept = module.slept_in(a_log(*rows))

    assert slept.closed == closed
    assert not module.long_enough(slept)


def test_a_request_to_wake_is_not_a_wake() -> None:
    """``Wake Requests`` says when the Mac asked to be woken: the lid is still closed."""
    module = script()

    slept = module.slept_in(
        a_log(("10:00:00", "Sleep"), ("10:10:00", "Wake Requests"), ("10:30:00", "Wake"))
    )

    assert slept == module.Slept(closed=30 * 60, stretches=(30 * 60,))


def test_the_lid_opened_and_closed_again_counts_what_it_was_closed_in_all() -> None:
    """«In tutto»: two closings of the lid, with the Mac open between them, are not one."""
    module = script()

    slept = module.slept_in(
        a_log(
            ("10:00:00", "Sleep"),
            ("10:16:00", "Wake"),
            ("11:00:00", "Sleep"),
            ("11:05:00", "Wake"),
        )
    )

    assert slept.closed == 21 * 60 and slept.stretches == (16 * 60, 5 * 60)
    assert module.long_enough(slept)


@pytest.mark.parametrize("enough", [True, False], ids=["the-night-of-the-15th", "too-short"])
def test_the_step_reads_the_lines_and_says_so(enough: bool) -> None:
    """The kind ``sonno``: PASSATO with the numbers, or DA RIPETERE — the world of the step was not
    there, and nothing of the product failed."""
    module = script()
    written = io.StringIO()
    proof = module.Proof(module.base.Report(written), lambda _: "")
    short = a_log(("10:00:00", "Sleep"), ("10:14:00", "DarkWake"), ("10:15:00", "Sleep"))
    turn = module.Turn(task_id=TASK, last=SLEPT if enough else short)

    module.a_block(13, block_of(13, "sonno"), turn, proof)

    said = written.getvalue()
    if enough:
        assert turn.again is None and "49m34s" in said and "17m04s" in said
        assert "PASSATO" in said
    else:
        assert turn.again is not None and "14m50s" in turn.again
        assert "PASSATO" not in said and "DA RIPETERE" in said
    assert proof.report.failures == 0


def test_the_eye_is_no_longer_asked_how_long_the_mac_slept() -> None:
    """358: «lo controlla lo script dalle righe di pmset, non l'occhio di Tommaso»."""
    kinds = [one.kind for one in todo()[13]]
    looks = [" ".join(one.lines) for one in todo()[13] if one.kind == "occhio"]

    assert kinds.index("sonno") == kinds.index("mano") + 2, "right after the command of pmset"
    assert any("la finestra del nodo è ancora aperta" in one for one in looks)
    assert not any("minuti" in one or "Sleep" in one for one in looks)
