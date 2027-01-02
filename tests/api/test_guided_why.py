"""Why a call was weighed on the whole window, read where a person reads it (M14.1e, ADR 0091).

The whole road, with a fake session that writes what Claude Code writes: a call refused because the
window does not fit says that it is the window and which case it is — one, the first that holds —,
and a call that was counted and is only dear says what it said before, byte for byte. The reason is
one sentence, and it is followed to the command line, the pages and the log; from away a task that
stays on the Mac says its code alone (ADR 0059). And outside a session the refusal of the month's
cap says the same (decision 13).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from contextlib import AsyncExitStack
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from ela.api.security import CONSOLE_COOKIE
from ela.cli import client as cli_client
from ela.domain import AuditEventType
from ela.executive.executor import RESULT_NOT_TEXT
from ela.executive.spending import CAP_VARIABLE, Overrun
from ela.ports import GUIDED_CAP_BELOW_ONE_CALL, GUIDED_COST
from ela.providers.anthropic import gateway, models
from ela.providers.anthropic.counting import longest_bytes
from ela.providers.anthropic.models import HAIKU_5_5, OPUS_5_6
from tests.api.ends import (
    CONSOLE_NAME,
    LOOPBACK,
    PHONE_NAME,
    PHONE_PEER,
    TAILNET,
    browser,
    enrol,
    page_text,
    words,
)
from tests.api.guided import (
    CLAUDE_CODE_BETAS,
    GOAL,
    Guided,
    Script,
    Step,
    approve,
    approved_and_run,
    events,
    guided,
    known_body,
    known_call,
    plan_of,
    planned,
    run,
)
from tests.api.support import BASE, EXAMPLES
from tests.api.test_guided_limits import outcome_of, tid
from tests.cli.support import Cli, LoopTransport
from tests.executive.money import ON_THE_WINDOW

WINDOW_OF_HAIKU = "0.516384"
"""One call of Haiku 5.5 with 8192 tokens out, on all the window leaves."""
SINCE = datetime(2027, 1, 2, 9, tzinfo=UTC)
BACK = Overrun(at=SINCE, model="claude-sonnet-5-6", tokens=812)
ALL_BACK = (
    "since 2027-01-02T09:00:00+00:00 every call is weighed on the whole window of its model, "
    "because a call to claude-sonnet-5-6 took 812 input tokens more than it was weighed at "
    "(ela spend)"
)


def saying(**block: Any) -> list[dict[str, Any]]:
    """The messages of a call whose one text block has these keys more."""
    return [{"role": "user", "content": [{"type": "text", "text": "x", **block}]}]


def not_measured(monkeypatch: pytest.MonkeyPatch) -> None:
    """The price list with no measure of any model."""
    never = {name: replace(model, measured_on=None) for name, model in models.MODELS.items()}
    for module in (gateway, models):
        monkeypatch.setattr(module, "MODELS", MappingProxyType(never))


def back_to_the_window(g: Guided) -> Step:
    """Another call of ELA's takes more than it was weighed at while the session is open."""

    async def step(script: Script, plan: Any, host: Any) -> None:
        g.ela.spending._overrun = BACK  # noqa: SLF001

    return step


def escaped(**update: Any) -> Step:
    """:func:`known_call`, written as a program that escapes what is not ASCII: the one way a lone
    surrogate arrives."""

    async def step(script: Script, plan: Any, host: Any) -> None:
        response = await script.http(plan).post(
            "/v1/messages?beta=true",
            content=json.dumps(known_body(plan, **update)).encode(),
            headers={"x-api-key": plan.token, "anthropic-beta": CLAUDE_CODE_BETAS},
        )
        script.answered.append((response.status_code, response.content))

    return step


def refused(spent: str, cap: str, why: str | None, worst: str = WINDOW_OF_HAIKU) -> str:
    said = (
        f"the call does not fit: spent {spent} + in flight 0 + its worst case {worst} > the "
        f"session's {cap} USD"
    )
    return said if why is None else f"{said}; {why}"


TOO_LONG = [{"role": "user", "content": "ﷺ" * 40_000}]


@pytest.mark.parametrize(
    ("steps", "answer", "cap", "spent", "why"),
    [
        (
            lambda g: [known_call(messages=saying(citations=None))],
            None,
            "0.02",
            "0",
            f'{ON_THE_WINDOW}ELA does not know the key "citations" of a "text" block',
        ),
        (
            lambda g: [known_call(beta=f"{CLAUDE_CODE_BETAS},a-new-beta-2027-01-01")],
            None,
            "0.02",
            "0",
            f'{ON_THE_WINDOW}ELA does not know the beta "a-new-beta-2027-01-01"',
        ),
        (
            lambda g: [known_call(), known_call()],
            events(input_tokens=60_000),
            "0.05",
            "0.00602",
            f"{ON_THE_WINDOW}an earlier call of this session took more input tokens than it was "
            "weighed at",
        ),
        (
            lambda g: [known_call(), back_to_the_window(g), known_call(messages=saying(zz=1))],
            None,
            "0.05",
            "0.00014",
            ALL_BACK,
        ),
    ],
    ids=["a-key", "a-beta", "a-call-before", "ela-back-to-the-window"],
)
async def test_a_session_stopped_by_the_window_says_which_case_it_is(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    steps: Callable[[Guided], list[Step]],
    answer: bytes | None,
    cap: str,
    spent: str,
    why: str,
) -> None:
    """Criterion 1: the window, the case, and for a form its name — and the session reads it too,
    in the ``400`` of the call."""
    script = Script([])
    async with guided(monkeypatch, tmp_path, script) as g:
        script.steps = steps(g)
        if answer is not None:
            g.anthropic.answer = answer
        ended = await approved_and_run(g, task := await planned(g, max_cost_usd=cap))
        outcome = await outcome_of(g, task)

    said = refused(spent, cap, why)
    assert outcome.error is not None
    assert (outcome.error.code, outcome.error.message) == (GUIDED_COST, said)
    assert ended["reason"] == f"fail: EXECUTING -> FAILED ({GUIDED_COST}: {said})"
    (stopped,) = [body for status, body in script.answered if status == 400]
    assert json.loads(stopped)["error"]["message"] == said


async def test_a_call_too_long_to_be_counted_is_not_called_unknown(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    script = Script([known_call(messages=TOO_LONG)])
    async with guided(monkeypatch, tmp_path, script) as g:
        await approved_and_run(g, task := await planned(g, max_cost_usd="0.02"))
        outcome = await outcome_of(g, task)

    counted = longest_bytes(known_body(script.plans[0], messages=TOO_LONG)) + 1024
    assert outcome.error is not None and outcome.error.message == refused(
        "0",
        "0.02",
        f"{ON_THE_WINDOW}it is counted at {counted} input tokens, and the window leaves 991808",
    )


async def test_a_model_nobody_measured_is_said_before_the_launch_and_inside_a_session(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Under the window the session is never launched, and there is no step that failed in it: the
    refusal is the one before the question. Just over it, its second call does not fit."""
    not_measured(monkeypatch)
    why = f"{ON_THE_WINDOW}ELA has no measure of {HAIKU_5_5} since 2026-12-27"
    script = Script([known_call(), known_call()])
    async with guided(monkeypatch, tmp_path, script) as g:
        before = await run(g, await planned(g, max_cost_usd="0.05"))
        inside = await approved_and_run(g, await planned(g, max_cost_usd="0.5164"))

    assert before["reason"] == (
        f"fail: EXECUTING -> FAILED ({GUIDED_CAP_BELOW_ONE_CALL}: 0.05 USD is below the worst case "
        f"of one call, {WINDOW_OF_HAIKU} USD on {HAIKU_5_5}: no call could go out; {why})"
    )
    said = refused("0.00014", "0.5164", why)
    assert inside["reason"] == f"fail: EXECUTING -> FAILED ({GUIDED_COST}: {said})"


async def test_a_call_that_was_counted_and_is_only_dear_says_what_it_said_before(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The false diagnosis, inside a session and before it: no window, no reason."""
    script = Script([known_call()] * 20)
    async with guided(monkeypatch, tmp_path, script) as g:
        g.anthropic.answer = events(input_tokens=1_200, output_tokens=8_000)
        task = await planned(g, max_cost_usd="0.02")
        await approved_and_run(g, task)
        outcome = await outcome_of(g, task)
        under = await run(g, await planned(g, max_cost_usd="0.001"))

    assert outcome.error is not None and outcome.output["calls"] > 1
    assert outcome.error.message.startswith("the call does not fit: spent 0.0")
    assert outcome.error.message.endswith(" > the session's 0.02 USD")
    assert under["reason"].endswith(" USD on claude-haiku-5-5: no call could go out)")


# --------------------------------------------------------------------------------------
# Where it is read
# --------------------------------------------------------------------------------------

STRANGE = 'a\x1b[31m\nreason fine\u202e" \ud800'
"""A name that colours a terminal, begins a line, turns the text round, ends its own quotes, and
is not text: as it is, the last of them alone would lose the whole reason."""
HARMLESS = r'"a\u001b[31m\nreason fine\u202e\" \ud800"'


async def test_the_whole_sentence_is_read_where_the_reason_is_and_from_away_its_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The command line, the pages of the Mac and the log: whole, with a name that somebody else
    wrote harmless where it was born. From away a task of the Mac says what it said (ADR 0059),
    and one that may leave it says the sentence."""
    script = Script([escaped(messages=saying(**{STRANGE: None}))] * 2)
    said = refused(
        "0", "0.02", f'{ON_THE_WINDOW}ELA does not know the key {HARMLESS} of a "text" block'
    )
    async with guided(monkeypatch, tmp_path, script) as g, AsyncExitStack() as stack:
        transport = LoopTransport(g.app, asyncio.get_running_loop())
        monkeypatch.setattr(
            cli_client,
            "connect",
            lambda: cli_client.open_client(g.ela.settings.api, transport=transport),
        )
        cli = Cli(transport)
        mac = await stack.enter_async_context(browser(g.app, LOOPBACK))
        away = await stack.enter_async_context(browser(g.app, TAILNET, PHONE_PEER))
        phone = await stack.enter_async_context(browser(g.app, BASE))
        await enrol(g.client, mac, "/console/enroll", "CONSOLE", CONSOLE_NAME, "MACOS", LOOPBACK)
        away.cookies.set(CONSOLE_COOKIE, mac.cookies.get(CONSOLE_COOKIE) or "")
        await enrol(g.client, phone, "/companion/enroll", "COMPANION", PHONE_NAME, "IOS", BASE)

        task = await planned(g, max_cost_usd="0.02")
        ended = await approved_and_run(g, task)
        lines = [await cli("task", *one) for one in (("show", task), ("list",), ("results", task))]
        pages = [(await mac.get("/console/task", params={"id": task})).text]
        pages.append((await mac.get("/console/")).text)
        far = [
            await away.get("/console/task", params={"id": task}),
            await phone.get("/companion/"),
        ]
        logged = [
            event
            for event in await g.ela.audit.read(task_id=tid(task))
            if event.error is not None and event.error.message == said
        ]
        leaves = {"text": GOAL, "max_privacy": "TRUSTED"}
        other = str((await g.client.post("/tasks", json=leaves)).json()["id"])
        await g.client.post(f"/tasks/{other}/plan", json=plan_of(max_cost_usd="0.02"))
        await approved_and_run(g, other)
        from_away = (await away.get("/console/task", params={"id": other})).text

    assert said in ended["reason"] and RESULT_NOT_TEXT not in ended["reason"]
    for line in lines:
        assert line.exit_code == 0, line.output
        assert said in words(line.output), line.output
        assert "\x1b" not in line.output and "\u202e" not in line.output
    shown = said.replace("\\", "\\\\")
    assert all(shown in page_text(page) for page in (*pages, from_away)), "the page's own rendering"
    assert [page.status_code for page in far] == [200, 200]
    assert all(ON_THE_WINDOW not in page_text(page.text) for page in far)
    assert all(GUIDED_COST in page_text(page.text) for page in far), "the task is there"
    assert {event.event_type for event in logged} == {
        AuditEventType.TOOL_EXECUTED,
        AuditEventType.STEP_FAILED,
        AuditEventType.TASK_FAILED,
    }


# --------------------------------------------------------------------------------------
# Outside a session: the cap of the month (decision 13)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["back", "no-measure", "too-long", "a-session", "counted"])
async def test_a_call_the_month_refuses_says_why_it_is_the_window(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, case: str
) -> None:
    """The body of these calls is ELA's own, and it is never unknown; the other three cases are
    reached. A whole session over the month is its own most, and a call that was counted its own
    cost: neither says a window."""
    plan = json.loads((EXAMPLES / "ask-model.json").read_text(encoding="utf-8"))
    asked = plan["steps"][0]["arguments"]
    cap, worst, why = "3", "4.065536", ""
    if case == "no-measure":
        not_measured(monkeypatch)
        why = f"; {ON_THE_WINDOW}ELA has no measure of {OPUS_5_6} since 2026-12-27"
    elif case == "back":
        why = f"; {ALL_BACK}"
    elif case == "a-session":
        plan, worst = plan_of(max_cost_usd="3.5"), "3.5"
    elif case == "counted":
        cap, worst = "0.05", "0.086804"
    else:
        asked["input"] = "x" * 1_100_000
    async with guided(monkeypatch, tmp_path, Script([]), ELA_SPENDING_CAP_USD=cap) as g:
        if case in {"back", "a-session"}:
            g.ela.spending._overrun = BACK  # noqa: SLF001
        task = str((await g.client.post("/tasks", json={"text": GOAL})).json()["id"])
        assert (await g.client.post(f"/tasks/{task}/plan", json=plan)).status_code == 200
        month = f"{g.ela.clock.now():%Y-%m}"
        ended = await run(g, task)

    said = ended["reason"]
    if case == "too-long":
        said, _, tail = said.partition(f"; {ON_THE_WINDOW}it is counted at 1101")
        assert tail.endswith(" input tokens, and the window leaves 995904)")
        said = f"{said})"
    assert said == (
        "deny_by_cap: EXECUTING -> DENIED (the monthly cap would be crossed: spent 0 + reserved 0 "
        f"+ this call's worst case {worst} > cap {cap} USD ({CAP_VARIABLE}, {month}){why})"
    )


async def test_after_the_yes_the_refusal_of_the_month_says_the_same(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Where the ``STARTED`` is written, and no more where the question was asked: the call fitted
    when it was asked, and ELA went back to the window before the yes."""
    plan = json.loads((EXAMPLES / "ask-model.json").read_text(encoding="utf-8"))
    async with guided(monkeypatch, tmp_path, Script([]), ELA_SPENDING_CAP_USD="3") as g:
        task = str((await g.client.post("/tasks", json={"text": GOAL})).json()["id"])
        assert (await g.client.post(f"/tasks/{task}/plan", json=plan)).status_code == 200
        assert (await run(g, task))["outcome"] == "waiting_approval"
        g.ela.spending._overrun = BACK  # noqa: SLF001
        await approve(g, task)
        ended = await run(g, task)

    assert ended["outcome"] == "denied"
    assert ended["reason"].endswith(f"; {ALL_BACK})")
