"""ADR 0053 and the CI say the same thing: the runner has a written version, the debt is paid.

The defence §2 asked for, in the form of ADR 0035 §7, turned round by M6.3c (ADR 0054 §1): until
2026-09-30 ``.github/workflows/ci.yml`` ran ``make check`` on ``ubuntu-latest`` and used the actions
the runner warned about. Now the Linux runner is a written Ubuntu version and none of those actions
is left; the day one of them comes back — a merge, a revert — the debt is owed again, and the test
below says so.

**A run that started always finishes** (``CLAUDE.md``, decision 2 of M14.6b, from decision 26 of
M13.13): ``cancel-in-progress`` is ``false``. Until 2026-11-11 it was ``true``, and on 2026-11-03 a
push cancelled a run that would have been red — a verification nobody saw.

***Since 2026-12-29*** (answer 243 of M14.7): **the queue is one for each commit**, and no longer
for each branch. Nobody waits for the macOS job any more (answer 240), and with a queue for the
branch the next push would have waited for it all the same: a run is over when all its jobs are.

***Since 2026-11-20*** (answer 63 (c) of the branch ``m13.11-il-browser-sul-pc``): **the step ``make
check`` has a limit, and the step of the log still always runs.** On the step, not on the job: a
suite that hangs is cut while the runner is alive, and the next step carries the log away. On that
day the macOS runner of ``a83da54`` lost communication 53 minutes into ``make check``, and no log
was left.

***Since 2026-11-27*** (M9.5b, ADR 0076): **the step ``make check`` is the launcher of the suite
in a session of its own** — ``exec`` and ``own_session.COMMAND``, the same command the guard of the
suite names. ``exec``, because the runner signals the process of the step and nothing else. The
machine's sampler, which from 2026-11-21 ran beside it to see a runner that falls, is gone with its
two tests (decision 160): for that fault it was not an instrument, and the fault is found.

***Since 2026-12-01*** (decision 175 of M9.5b): **the number of the limit is held against the rule
its comment writes** — the longest healthy macOS step, times 1.25, rounded up to five minutes. The
comment names the step and writes the sum; ``timeout-minutes`` is its result. Until then a test said
only that the limit was there and above zero, and nothing held 40 to its rule.

***Since 2026-12-29*** (answer 231 of M14.7): **the step that counts is the longest whose suite came
to its end**, red for a test or not: it lasts the same. A step the limit cut does not count.

***Since 2026-12-29*** (answer 240 of M14.7): **nobody waits for the macOS job, and it stays on.** A
merge asks for ``make check`` on the user's Mac, and for ubuntu and windows here. The day the job is
taken out of the matrix, or its red is made not to count, the rule is another one.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from tests import own_session

ROOT = Path(__file__).resolve().parents[2]
ADR_PATH = ROOT / "docs" / "adr" / "0053-ci-runner.md"
PAYMENT_PATH = ROOT / "docs" / "adr" / "0054-stopped-midway.md"
CI = ROOT / ".github" / "workflows" / "ci.yml"

OWED = (
    "os: [ubuntu-latest, macos-latest]",
    "actions/checkout@v4",
    "actions/cache/restore@v4",
    "astral-sh/setup-uv@v6",
)
"""What the debt was, as the file spelled it: the moving label, and the actions on Node.js 20."""

WRITTEN_UBUNTU = re.compile(r"os: \[ubuntu-\d{2}\.\d{2}, macos-latest\]")
"""The matrix of ``make check`` with Linux as a version, not a label (ADR 0053 §1)."""

CANCEL_IN_PROGRESS = re.compile(r"^\s*cancel-in-progress:\s*(.*?)\s*$", re.MULTILINE)
"""Every ``cancel-in-progress`` of the workflow, with its value as the file writes it."""

QUEUE = re.compile(r"^\s*group:\s*(.*?)\s*$", re.MULTILINE)
"""Every queue of the workflow — a ``group`` of ``concurrency`` —, as the file writes it."""
EXPRESSION = re.compile(r"\$\{\{\s*([\w.]+)\s*\}\}")
ONE_PUSH = {"github.workflow": "CI", "github.ref": "refs/heads/a-branch", "github.sha": "a" * 40}
"""What GitHub puts in a queue's name for a push. An expression that is not here is a ``KeyError``:
whoever writes it says here what it is worth."""
THE_NEXT = {**ONE_PUSH, "github.sha": "b" * 40}
"""Another push to the same branch."""


def cancelling(workflow: str) -> list[str]:
    """The values of ``cancel-in-progress`` other than ``false``: each, a run a push cancels."""
    return [value for value in CANCEL_IN_PROGRESS.findall(workflow) if value != "false"]


def waited_for(workflow: str) -> list[str]:
    """The queues in which a push stands behind the one before it, on the same branch: GitHub does
    one run at a time in each, and it is over when its macOS job is, too."""

    def name(queue: str, push: dict[str, str]) -> str:
        return EXPRESSION.sub(lambda found: push[found.group(1)], queue)

    return [one for one in QUEUE.findall(workflow) if name(one, ONE_PUSH) == name(one, THE_NEXT)]


def owed(workflow: str) -> list[str]:
    """The parts of the debt the workflow still carries."""
    return [line for line in OWED if line in workflow]


def test_the_ci_runs_on_a_written_ubuntu_with_no_node_20_action() -> None:
    workflow = CI.read_text(encoding="utf-8")

    assert owed(workflow) == []
    assert WRITTEN_UBUNTU.search(workflow) is not None


def test_bringing_back_one_part_of_the_debt_owes_it_again() -> None:
    """The negative case: the moving label, or one old action, is the debt again."""
    workflow = CI.read_text(encoding="utf-8")
    moving = WRITTEN_UBUNTU.sub(OWED[0], workflow)
    old_checkout = re.sub(r"actions/checkout@v\d+", OWED[1], workflow)

    assert owed(moving) == [OWED[0]]
    assert WRITTEN_UBUNTU.search(moving) is None
    assert owed(old_checkout) == [OWED[1]]


def test_a_run_that_started_always_finishes() -> None:
    workflow = CI.read_text(encoding="utf-8")

    assert CANCEL_IN_PROGRESS.findall(workflow) == ["false"]
    assert cancelling(workflow) == []


def test_a_push_that_cancels_a_run_is_found() -> None:
    """The negative case: ``true``, or an expression that is ``true`` on some branch, cancels."""
    workflow = CI.read_text(encoding="utf-8")
    written = "cancel-in-progress: false"
    on_branches = "${{ github.ref != 'refs/heads/main' }}"

    assert cancelling(workflow.replace(written, "cancel-in-progress: true")) == ["true"]
    assert cancelling(workflow.replace(written, f"cancel-in-progress: {on_branches}")) == [
        on_branches
    ]


def test_two_pushes_to_a_branch_do_not_wait_for_each_other() -> None:
    workflow = CI.read_text(encoding="utf-8")

    assert len(QUEUE.findall(workflow)) == 1
    assert waited_for(workflow) == []


@pytest.mark.parametrize(
    "queue",
    ["ci-${{ github.workflow }}-${{ github.ref }}", "ci-${{ github.workflow }}", "ci"],
    ids=["one for each branch, as until 2026-12-29", "one for the workflow", "one for all"],
)
def test_a_queue_a_push_waits_in_is_found(queue: str) -> None:
    """The negative case, of the workflow and of one job."""
    workflow = CI.read_text(encoding="utf-8")
    written = QUEUE.findall(workflow)[0]
    of_a_job = f"  check:\n    concurrency:\n      group: {queue}\n"

    assert waited_for(workflow.replace(written, queue)) == [queue]
    assert waited_for(workflow.replace("  check:\n", of_a_job, 1)) == [queue]


def test_the_adr_charges_the_debt_to_m6_3c_with_its_deadline() -> None:
    text = ADR_PATH.read_text(encoding="utf-8")

    assert "### 2. Un debito datato: il runner della CI, da fissare entro il 2026-10-19" in text
    assert "**Debito a carico di M6.3c**, dichiarato il **2026-09-30**" in text


def test_the_adr_of_m6_3c_writes_the_payment() -> None:
    """The heading ``scripts/generate_stato.py`` reads to call the debt paid."""
    text = PAYMENT_PATH.read_text(encoding="utf-8")

    assert "### 1. Il debito di ADR 0053 §2, saldato" in text


STEP = re.compile(
    r"^(?P<indent> +)- name: (?P<name>[^\n]+)\n(?P<body>(?:(?P=indent)  [^\n]*\n)*)", re.MULTILINE
)
"""A step of the workflow: its name, and the lines of its body, indented under it."""

STEP_LIMIT = re.compile(r"^ +timeout-minutes: *(\d+) *$", re.MULTILINE)
JOB_LIMIT = re.compile(r"^    timeout-minutes:", re.MULTILINE)
"""A limit of a job, which would cut the step of the log with the suite."""
ALWAYS = re.compile(r"^ +if: always\(\) *$", re.MULTILINE)


def steps(workflow: str) -> dict[str, str]:
    return {found["name"]: found["body"] for found in STEP.finditer(workflow)}


def unguarded(workflow: str) -> list[str]:
    """What is missing for a suite that hangs to be cut with its log carried away."""
    named = steps(workflow)
    limits = STEP_LIMIT.findall(named.get("make check", ""))
    missing = []
    if len(limits) != 1 or int(limits[0]) <= 0:
        missing.append("the step make check has no limit")
    if JOB_LIMIT.search(workflow):
        missing.append("a job has a limit")
    if not ALWAYS.search(named.get("The log of the suite", "")):
        missing.append("the step of the log does not always run")
    return missing


MACOS = re.compile(r"^ +os: \[.*\bmacos-", re.MULTILINE)
JOB_FORGIVEN = re.compile(r"^    continue-on-error:", re.MULTILINE)


def macos_that_counts(workflow: str) -> list[str]:
    """What the macOS job lacks to be the one the rule of 2026-12-29 leaves on. The step of the log
    has a ``continue-on-error`` of its own, and no red of the suite is forgiven by that one."""
    lacks = []
    if not MACOS.search(workflow):
        lacks.append("it is not there")
    step = steps(workflow).get("make check", "")
    if JOB_FORGIVEN.search(workflow) or "continue-on-error" in step:
        lacks.append("its red does not count")
    return lacks


def test_the_macos_job_is_on_and_its_red_counts_though_nobody_waits_for_it() -> None:
    rules = " ".join((ROOT / "CLAUDE.md").read_text(encoding="utf-8").split())

    assert "**il Mac di GitHub non si aspetta più.**" in rules
    assert macos_that_counts(CI.read_text(encoding="utf-8")) == []


def test_a_macos_job_put_out_or_made_not_to_count_is_found() -> None:
    workflow = CI.read_text(encoding="utf-8")
    never = "continue-on-error: ${{ matrix.os == 'macos-latest' }}\n"
    of_the_job = workflow.replace("    strategy:\n", f"    {never}    strategy:\n", 1)
    named = "      - name: make check\n"
    of_the_step = workflow.replace(named, f"{named}        {never}")

    assert macos_that_counts(workflow.replace(", macos-latest]", "]")) == ["it is not there"]
    for quiet in (of_the_job, of_the_step):
        assert quiet != workflow and macos_that_counts(quiet) == ["its red does not count"]


def test_the_step_make_check_has_a_limit_and_the_step_of_the_log_always_runs() -> None:
    assert unguarded(CI.read_text(encoding="utf-8")) == []


def test_a_suite_that_could_hang_the_runner_or_lose_its_log_is_found() -> None:
    """The negative cases: no limit; the limit on the job instead of the step; a step of the log
    that does not always run."""
    workflow = CI.read_text(encoding="utf-8")
    limit = STEP_LIMIT.search(steps(workflow)["make check"])
    assert limit is not None
    line = limit.group(0) + "\n"
    without = workflow.replace(line, "", 1)
    on_the_job = without.replace(
        "    runs-on: ${{ matrix.os }}\n",
        "    runs-on: ${{ matrix.os }}\n    timeout-minutes: 40\n",
    )
    log_unguarded = workflow.replace(
        "      - name: The log of the suite\n        if: always()\n",
        "      - name: The log of the suite\n",
    )

    assert unguarded(without) == ["the step make check has no limit"]
    assert unguarded(on_the_job) == ["the step make check has no limit", "a job has a limit"]
    assert unguarded(log_unguarded) == ["the step of the log does not always run"]


GAP = r"[\s#]+"
RULE = re.compile(
    rf"(?P<step_m>\d+)m(?P<step_s>\d{{2}})s{GAP}×{GAP}1\.25{GAP}={GAP}"
    rf"(?P<product_m>\d+)m(?P<product_s>\d{{2}})s:{GAP}(?P<result>\d+)\b"
)
"""The rule of the limit as the comment of the step writes it: the longest macOS step whose suite
came to its end, times 1.25, and the product rounded up to five minutes — ``43m49s × 1.25 = 54m46s:
55``. Between its words
a space, or the end of a line of the comment and the ``#`` of the next: a sum the file wraps is one
sum."""


def comment_above(workflow: str, name: str) -> str:
    """The comment right above a step, its lines joined into one."""
    before = workflow.split(f"\n      - name: {name}\n", 1)[0].splitlines()
    kept: list[str] = []
    for line in reversed(before):
        if not line.lstrip().startswith("#"):
            break
        kept.append(line.lstrip().removeprefix("#").strip())
    return " ".join(reversed(kept))


def unruled(workflow: str) -> list[str]:
    """Where the limit of the step ``make check`` and the rule its comment writes part ways."""
    said = list(RULE.finditer(comment_above(workflow, "make check")))
    limits = STEP_LIMIT.findall(steps(workflow).get("make check", ""))
    if len(said) != 1 or len(limits) != 1:
        return ["the comment of the step does not write its rule once"]
    rule = said[0]
    step = int(rule["step_m"]) * 60 + int(rule["step_s"])
    product = int(rule["product_m"]) * 60 + int(rule["product_s"])
    result = int(rule["result"])
    missing = []
    if abs(product - step * 1.25) > 0.5:
        missing.append("the product is not the step times 1.25")
    if result != math.ceil(product / 300) * 5:
        missing.append("the result is not the product rounded up to five minutes")
    if int(limits[0]) != result:
        missing.append("the limit is not the result of its rule")
    return missing


def test_the_limit_of_the_step_is_the_result_of_the_rule_its_comment_writes() -> None:
    workflow = CI.read_text(encoding="utf-8")

    assert len(list(RULE.finditer(comment_above(workflow, "make check")))) == 1
    assert unruled(workflow) == []


def test_a_limit_that_leaves_its_rule_or_a_rule_that_leaves_its_limit_is_found() -> None:
    """The negative cases: the number changed without the comment; the step of the comment changed
    without the number — alone, or with its product and result; a comment with no rule."""
    workflow = CI.read_text(encoding="utf-8")
    rule = RULE.search(comment_above(workflow, "make check"))
    limit = STEP_LIMIT.search(steps(workflow)["make check"])
    assert rule is not None and limit is not None
    written = f"{rule['step_m']}m{rule['step_s']}s ×"
    assert workflow.count(written) == 1
    later = int(rule["result"]) + 5
    number = workflow.replace(limit.group(0), limit.group(0).replace(rule["result"], str(later)), 1)
    step_alone = workflow.replace(written, f"{int(rule['step_m']) + 4}m{rule['step_s']}s ×")
    # A whole rule that holds by itself and gives five minutes more: a product one minute into the
    # bucket above, and the step that is four fifths of it.
    product = (later - 4) * 60
    step = product * 4 // 5
    renewed = RULE.sub(
        f"{step // 60}m{step % 60:02d}s × 1.25 = {product // 60}m{product % 60:02d}s: {later}",
        workflow,
    )
    no_rule = RULE.sub("the rule", workflow)

    assert unruled(number) == ["the limit is not the result of its rule"]
    assert unruled(step_alone) == ["the product is not the step times 1.25"]
    assert unruled(renewed) == ["the limit is not the result of its rule"]
    assert unruled(no_rule) == ["the comment of the step does not write its rule once"]


RUN = re.compile(r"^ +run: *(.+?) *$", re.MULTILINE)


LAUNCHER_RUN = f"exec {own_session.COMMAND}"
"""The step ``make check``, as M9.5b writes it: the shell gives its pid to the launcher."""
SAMPLER_STEP_NAME = "The machine's sampler"


def unlaunched(workflow: str) -> list[str]:
    """What is missing for the suite of the CI to run in a session of its own, through the launcher
    the guard names, with the Windows job as it was and no sampler left."""
    missing = []
    named = steps(workflow)
    if RUN.findall(named.get("make check", "")) != [LAUNCHER_RUN]:
        missing.append("the step make check does not exec the launcher")
    if "own_session" in workflow.split("\n  node-windows:", 1)[1]:
        missing.append("the Windows job has the launcher")
    if SAMPLER_STEP_NAME in named or "sampler.sh" in workflow:
        missing.append("the sampler is still there")
    return missing


def test_the_step_make_check_execs_the_launcher_the_guard_names() -> None:
    assert unlaunched(CI.read_text(encoding="utf-8")) == []
    assert not (ROOT / ".github" / "sampler.sh").exists()


def test_a_step_that_does_not_exec_the_launcher_or_a_launcher_elsewhere_is_found() -> None:
    """The negative cases: ``make check`` alone; the launcher without ``exec``; another command;
    the launcher in the Windows job; the sampler back."""
    workflow = CI.read_text(encoding="utf-8")
    line = f"        run: {LAUNCHER_RUN}\n"
    assert line in workflow
    alone = workflow.replace(line, "        run: make check\n")
    no_exec = workflow.replace(line, f"        run: {own_session.COMMAND}\n")
    another = workflow.replace(line, f"        run: {LAUNCHER_RUN}-linux\n")
    on_windows = workflow.replace(
        "        run: uv run pytest -p no:cacheprovider",
        "        run: .venv/bin/python -I tests/own_session.py uv run pytest -p no:cacheprovider",
    )
    sampled = workflow.replace(
        "      - name: make check\n",
        f"      - name: {SAMPLER_STEP_NAME}\n        run: sh .github/sampler.sh &\n\n"
        "      - name: make check\n",
    )

    assert unlaunched(alone) == ["the step make check does not exec the launcher"]
    assert unlaunched(no_exec) == ["the step make check does not exec the launcher"]
    assert unlaunched(another) == ["the step make check does not exec the launcher"]
    assert unlaunched(on_windows) == ["the Windows job has the launcher"]
    assert unlaunched(sampled) == ["the sampler is still there"]
