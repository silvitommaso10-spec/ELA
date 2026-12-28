"""``ela task …``: every route of the API that moves a task, driven from the command line."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from ela.cli.errors import CONFIGURATION, REFUSED
from ela.cli.output import EMPTY, GAP
from ela.cli.tasks import RUN_LABELS, _results
from ela.composition import Ela
from ela.devices.local import LOCAL_DEVICE_ID
from ela.domain import (
    DeviceRole,
    DeviceStatus,
    OperatingSystem,
    PerformanceClass,
    PowerSource,
    PrivacyLevel,
    TaskState,
)
from ela.testing.fakes import FakeClock
from tests.api.support import ECHO_MESSAGE, echo_plan, note_plan
from tests.cli.support import Cli, plain

MISSING = "11111111-1111-4111-8111-111111111111"


def written(tmp_path: Path, plan: dict[str, Any], name: str = "plan.json") -> str:
    path = tmp_path / name
    path.write_text(json.dumps(plan), encoding="utf-8")
    return str(path)


async def created(cli: Cli, text: str = "fai una cosa") -> str:
    answer = await cli("task", "create", text, "--json")
    assert answer.exit_code == 0, answer.output
    task_id: str = json.loads(answer.stdout)["id"]
    return task_id


async def test_create_shows_the_task_it_made(cli: Cli) -> None:
    result = await cli("task", "create", "scrivimi il briefing", "--goal", "briefing")

    assert result.exit_code == 0
    assert "briefing" in result.stdout
    assert TaskState.CREATED.value in result.stdout


async def test_create_takes_a_deadline(cli: Cli) -> None:
    result = await cli("task", "create", "una cosa", "--deadline", "2027-01-01T10:00:00Z", "--json")

    assert json.loads(result.stdout)["deadline"].startswith("2027-01-01T10:00:00")


async def test_create_declares_how_far_the_task_may_travel(cli: Cli) -> None:
    """``--privacy`` is the one way a task is allowed to leave this machine (M12.2, D18): said once,
    at creation, and shown wherever the task is shown. Without it the task stays here."""
    declared = await cli("task", "create", "un render", "--privacy", "TRUSTED", "--json")
    default = await cli("task", "create", "una nota", "--json")

    assert json.loads(declared.stdout)["max_privacy"] == "TRUSTED"
    assert json.loads(default.stdout)["max_privacy"] == "LOCAL_ONLY"
    shown = await cli("task", "create", "un altro render", "--privacy", "CLOUD_ALLOWED")
    assert "CLOUD_ALLOWED" in shown.stdout


async def test_run_says_which_node_is_doing_the_work(cli: Cli, ela: Ela, tmp_path: Path) -> None:
    """Criterion 26 at the command line: ``assigned`` is printed **with its reason**.

    The reason is the assignment's — the node, the work, the deadline — and it is what a person
    needs in order to decide whether to wait. The node is enrolled through ELA's own ports rather
    than over HTTP because being a node is not something the command line can do: ``ela`` is a
    client of the user's API (ADR 0024), and a node speaks from its own five routes.
    """
    issued = await ela.enrollment.issue(PrivacyLevel.TRUSTED, DeviceRole.WORKER)
    enrolled = await ela.enrollment.enroll(
        issued.code,
        role=DeviceRole.WORKER,
        name="pc-windows",
        os=OperatingSystem.WINDOWS,
        capabilities=(),
        available_tools=tuple(tool.name for tool in ela.tools.tools()),
        performance=PerformanceClass.HIGH,
    )
    # Idle and on the mains: since M13.3 ``local`` beats ``IDLE`` too (ADR 0048 §13), and the node
    # built to win has to win on a fact ``local`` does not have.
    await ela.devices.heartbeat(
        enrolled.device.id, status=DeviceStatus.IDLE, power_source=PowerSource.AC
    )
    answer = await cli("task", "create", "un lavoro per il pc", "--privacy", "TRUSTED", "--json")
    task_id = json.loads(answer.stdout)["id"]
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    result = await cli("task", "run", task_id)

    assert result.exit_code == 0
    assert "assigned" in result.stdout
    assert str(enrolled.device.id) in result.stdout  # which node, in the reason
    assert "due by" in result.stdout  # and by when


async def test_create_refuses_a_privacy_nobody_defined(cli: Cli) -> None:
    """The API owns the vocabulary, and the command does not pretend to know better: what comes
    back is the refusal of the route, not a guess made here."""
    result = await cli("task", "create", "una cosa", "--privacy", "OVUNQUE")

    assert result.exit_code != 0


async def test_list_shows_the_tasks_in_a_table(cli: Cli) -> None:
    await created(cli, "prima")
    await created(cli, "seconda")

    result = await cli("task", "list")

    assert result.exit_code == 0
    assert result.stdout.splitlines()[0].split() == ["ID", "STATE", "CREATED", "GOAL"]
    assert "prima" in result.stdout and "seconda" in result.stdout


async def test_list_filters_by_state_and_limit(cli: Cli, tmp_path: Path) -> None:
    first = await created(cli, "prima")
    await cli("task", "plan", first, "--file", written(tmp_path, echo_plan()))
    await created(cli, "seconda")

    queued = await cli("task", "list", "--state", TaskState.QUEUED.value, "--json")
    limited = await cli("task", "list", "--limit", "1", "--json")

    assert [one["id"] for one in json.loads(queued.stdout)] == [first]
    assert len(json.loads(limited.stdout)) == 1


async def test_list_says_so_when_there_is_nothing(cli: Cli) -> None:
    result = await cli("task", "list")

    assert result.exit_code == 0
    assert result.stdout.strip() == "nothing to show"


async def finished_one(cli: Cli, tmp_path: Path, text: str) -> str:
    task = await created(cli, text)
    await cli("task", "plan", task, "--file", written(tmp_path, echo_plan(), f"{task}.json"))
    ran = await cli("task", "run", task)
    assert ran.exit_code == 0, ran.output
    return task


async def test_finished_shows_the_last_to_finish_first(
    clocked_cli: tuple[Cli, FakeClock], tmp_path: Path
) -> None:
    """``ela task finished`` (M17.2b, ADR 0049): the route of the homes, from the command line —
    every route has its command (ADR 0024 §2). The clock moves between the two runs: the order is
    the outcomes', never a tie broken by insertion, which would give the opposite."""
    cli, clock = clocked_cli
    born_first = await created(cli, "nata prima")
    await cli("task", "plan", born_first, "--file", written(tmp_path, echo_plan(), "a.json"))
    await finished_one(cli, tmp_path, "nata dopo")
    clock.advance(timedelta(seconds=1))
    await cli("task", "run", born_first)

    result = await cli("task", "finished")

    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    assert lines[1].split() == ["ID", "STATE", "FINISHED", "STOPPED", "STEP", "GOAL"]
    assert "nata prima" in lines[2] and "nata dopo" in lines[3]


async def test_finished_says_its_limit_and_how_many_there_are(
    clocked_cli: tuple[Cli, FakeClock], tmp_path: Path
) -> None:
    """Three outcomes at three instants the test chose: with a tie, insertion order would give the
    same answer, and the test would be asserting the tie-break instead of «the last N»."""
    cli, clock = clocked_cli
    for text in ("una", "due", "tre"):
        await finished_one(cli, tmp_path, text)
        clock.advance(timedelta(seconds=1))

    result = await cli("task", "finished", "--limit", "2")
    as_json = json.loads((await cli("task", "finished", "--limit", "2", "--json")).stdout)

    assert result.stdout.splitlines()[0] == "the last 2 to finish, of 3"
    assert [one["goal"] for one in as_json["tasks"]] == ["tre", "due"]
    assert as_json["total"] == 3


async def test_finished_has_a_limit_of_its_own(cli: Cli) -> None:
    """The default is the CLI's, and says so: nothing claims it is the console's (correction B)."""
    from ela.cli.tasks import FINISHED_LIMIT

    result = await cli("task", "finished")

    assert result.stdout.splitlines()[0] == f"the last {FINISHED_LIMIT} to finish"
    assert "nothing to show" in result.stdout


async def test_show_lists_the_steps_of_the_plan(cli: Cli, tmp_path: Path) -> None:
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    result = await cli("task", "show", task_id)

    assert result.exit_code == 0
    assert "STEP" in result.stdout
    assert "core.echo" in result.stdout
    assert "SAFE" in result.stdout


async def test_results_show_the_table_and_the_output_in_full(cli: Cli, tmp_path: Path) -> None:
    """``ela task results`` is the only command that gives back content (ADR 0025 §4).

    Nothing is shortened: with a key, the answer of a model is what somebody came here for.
    """
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))
    await cli("task", "run", task_id)

    result = await cli("task", "results", task_id)

    assert result.exit_code == 0
    header = result.stdout.splitlines()[0].split()
    assert header == ["STEP", "CAPABILITY", "STATUS", "TOOL", "WHEN"]
    assert "core.echo" in result.stdout
    assert ECHO_MESSAGE in result.stdout


async def test_results_of_a_task_that_never_ran_say_so(cli: Cli) -> None:
    result = await cli("task", "results", await created(cli))

    assert result.exit_code == 0
    assert "nothing to show" in result.stdout


async def test_results_as_json_are_the_api_s_own_answer(cli: Cli, tmp_path: Path) -> None:
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))
    await cli("task", "run", task_id)

    payload = json.loads((await cli("task", "results", task_id, "--json")).stdout)

    assert [one["capability_id"] for one in payload] == ["core.echo"]
    assert payload[0]["output"] == {"message": ECHO_MESSAGE}


async def test_results_of_a_task_that_does_not_exist_is_a_refusal(cli: Cli) -> None:
    result = await cli("task", "results", MISSING)

    assert result.exit_code == REFUSED
    assert "not_found" in plain(result.stderr)


async def test_show_of_a_task_without_a_plan_has_no_steps(cli: Cli) -> None:
    result = await cli("task", "show", await created(cli), "--json")

    assert json.loads(result.stdout)["steps"] == []


async def test_show_of_a_task_that_does_not_exist_is_a_refusal(cli: Cli) -> None:
    """And the message carries the id in the form it was typed: it is what goes in the next
    command, not ``UUID('…')``, which is Python's syntax for building one (review of M8.2)."""
    result = await cli("task", "show", MISSING)

    assert result.exit_code == REFUSED
    assert "not_found" in plain(result.stderr)
    assert MISSING in plain(result.stderr)
    assert "UUID(" not in plain(result.stderr)


async def test_plan_queues_the_task(cli: Cli, tmp_path: Path) -> None:
    task_id = await created(cli)

    result = await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    assert result.exit_code == 0
    assert TaskState.QUEUED.value in result.stdout


async def test_a_plan_that_is_not_json_never_reaches_ela(cli: Cli, tmp_path: Path) -> None:
    """The invocation is wrong, and nothing was sent: exit code 2, not 1."""
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")

    result = await cli("task", "plan", await created(cli), "--file", str(broken))

    assert result.exit_code == CONFIGURATION
    assert "not valid JSON" in plain(result.stderr)


async def test_a_plan_file_that_is_not_there_never_reaches_ela(cli: Cli, tmp_path: Path) -> None:
    result = await cli("task", "plan", await created(cli), "--file", str(tmp_path / "nope.json"))

    assert result.exit_code == CONFIGURATION
    assert "nope.json" in plain(result.stderr)


async def test_a_plan_that_cannot_be_a_graph_is_refused_by_ela(cli: Cli, tmp_path: Path) -> None:
    plan = echo_plan()
    plan["steps"][0]["dependencies"] = [MISSING]

    result = await cli("task", "plan", await created(cli), "--file", written(tmp_path, plan))

    assert result.exit_code == REFUSED
    assert "invalid" in plain(result.stderr)


async def test_run_walks_the_plan_and_says_where_it_stopped(cli: Cli, tmp_path: Path) -> None:
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    result = await cli("task", "run", task_id)

    assert result.exit_code == 0
    assert "completed" in result.stdout
    assert TaskState.COMPLETED.value in result.stdout


async def test_a_capability_nobody_implements_is_refused_by_plan_and_never_waits_for_a_node(
    cli: Cli, tmp_path: Path
) -> None:
    """Criterion 6 of M6.1b printed ``waiting_device`` with ``UNKNOWN_CAPABILITY``: a step naming a
    capability nobody implements came in, and waited for a node that could never exist. Since
    M14.2 (ADR 0058, decision 8) ``ela task plan`` refuses it, naming the step by position; the
    reason a run still prints for a node is ``MISSING_TOOL``, the test below.
    """
    plan = echo_plan()
    plan["steps"][0]["required_capabilities"] = ["core.rm_rf"]
    task_id = await created(cli)

    refused = await cli("task", "plan", task_id, "--file", written(tmp_path, plan))

    assert refused.exit_code == REFUSED
    assert "step 1 of 1 requires a capability that is not in the catalogue" in plain(refused.stderr)
    assert "core.rm_rf" not in refused.stderr
    assert TaskState.CREATED.value in (await cli("task", "show", task_id)).stdout


async def test_run_prints_which_tool_the_node_does_not_have(
    cli: Cli, ela: Ela, tmp_path: Path
) -> None:
    """And the other half of criterion 6: for ``MISSING_TOOL``, *which* tool.

    The row of ``local`` is put back to what it looked like before the capability existed — the
    state M6.1b repairs at start-up — and the command names what is missing.
    """
    node = await ela.devices.get(LOCAL_DEVICE_ID)
    await ela.devices.update(node.model_copy(update={"available_tools": ()}))
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    result = await cli("task", "run", task_id)

    assert result.exit_code == 0
    assert "MISSING_TOOL (core-echo)" in result.stdout


async def test_a_run_that_is_not_waiting_prints_no_reason(cli: Cli, tmp_path: Path) -> None:
    """An outcome that explains itself gets a visibly empty cell, not an invented sentence."""
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    result = await cli("task", "run", task_id)

    assert "completed" in result.stdout
    printed = plain(result.stdout).splitlines()
    assert [line for line in printed if line.startswith("reason")] == [
        "reason".ljust(max(map(len, RUN_LABELS))) + GAP + EMPTY
    ]


async def test_run_of_a_task_with_no_plan_is_a_refusal(cli: Cli) -> None:
    result = await cli("task", "run", await created(cli))

    assert result.exit_code == REFUSED
    assert "conflict" in plain(result.stderr)


async def test_cancel_stops_the_task_and_records_the_reason(cli: Cli, tmp_path: Path) -> None:
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    result = await cli("task", "cancel", task_id, "--reason", "non serve più")

    assert result.exit_code == 0
    assert TaskState.CANCELLED.value in result.stdout

    trail = await cli("audit", "tail", "--task", task_id, "--json")
    assert any("non serve più" in event["summary"] for event in json.loads(trail.stdout))


async def test_approve_needs_the_id_of_the_request(cli: Cli, tmp_path: Path) -> None:
    """No guessing: a "yes" is given to a request that was read (ADR 0024 §3)."""
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, note_plan()))
    await cli("task", "run", task_id)

    result = await cli("task", "approve", task_id)

    assert result.exit_code == CONFIGURATION
    assert "--approval" in plain(result.stderr)


async def test_deny_refuses_the_request_and_denies_the_task(cli: Cli, tmp_path: Path) -> None:
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, note_plan()))
    await cli("task", "run", task_id)
    waiting = json.loads((await cli("approvals", "--json")).stdout)

    result = await cli("task", "deny", task_id, "--approval", waiting[0]["id"])

    assert result.exit_code == 0
    assert TaskState.DENIED.value in result.stdout


async def test_an_answer_to_an_unknown_request_is_a_refusal(cli: Cli) -> None:
    result = await cli("task", "approve", await created(cli), "--approval", MISSING)

    assert result.exit_code == REFUSED
    assert "not_found" in plain(result.stderr)


async def test_the_echoed_message_is_the_one_that_was_planned(cli: Cli, tmp_path: Path) -> None:
    """What the CLI sends is the file, byte for byte: the arguments arrive as they were written."""
    task_id = await created(cli)
    await cli("task", "plan", task_id, "--file", written(tmp_path, echo_plan()))

    detail = json.loads((await cli("task", "show", task_id, "--json")).stdout)

    assert detail["steps"][0]["arguments"] == {"message": ECHO_MESSAGE}


def test_a_failed_result_shows_its_code_and_message_where_a_person_looks() -> None:
    """M13.1, rilievo 3: a FAILED row with nothing under it sent the reader to the JSON.

    The error gets a block for the same reason the output has one — **a diagnosis that lives
    where nobody looks is not a diagnosis** — and ``retryable`` is there because it is the one
    thing that says whether trying again is worth anything.
    """
    shown = _results(
        [
            {
                "step_id": "s1",
                "capability_id": "fs.write",
                "status": "FAILED",
                "tool_name": "fs-write",
                "created_at": "2026-09-21T10:00:00Z",
                "output": {},
                "error": {
                    "code": "fs.overwrite_mismatch",
                    "message": "'ELA/prova.md' was declared as a new file",
                    "retryable": False,
                },
            }
        ]
    )

    assert "fs.overwrite_mismatch" in shown
    assert "'ELA/prova.md' was declared as a new file" in shown
    assert "retryable" in shown


def test_an_error_with_no_message_shows_its_code_and_says_nothing_else() -> None:
    """An empty message is not a line: a label with nothing after it teaches nothing."""
    shown = _results(
        [
            {
                "step_id": "s1",
                "capability_id": "core.echo",
                "status": "FAILED",
                "tool_name": "core-echo",
                "created_at": "2026-09-21T10:00:00Z",
                "output": {},
                "error": {"code": "tool.refused", "message": "", "retryable": True},
            }
        ]
    )

    assert "tool.refused" in shown
    assert "message" not in shown


def test_the_page_of_a_task_is_said_where_it_is_and_until_when() -> None:
    """M13.11, S4 (ADR 0082; point 13): held on a node until the end the room names, held on the
    Core until the task ends, in use on a node — and nothing for a task that holds none."""
    from ela.cli.tasks import page_words

    node = "pc (0b9d2f6e)"

    assert page_words({"machine": node, "until": "2026-12-11T10:00:00Z", "in_use": False}) == (
        f"held on {node} until 2026-12-11T10:00:00Z"
    )
    assert page_words({"machine": None, "until": None, "in_use": False}) == (
        "held on the Core until the end of the task"
    )
    assert page_words({"machine": node, "until": None, "in_use": True}) == f"in use on {node}"
    assert page_words(None) is None
