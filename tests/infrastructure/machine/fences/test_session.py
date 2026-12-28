"""What ELA decides around a session (M14.7, ADR 0083 §7), with a Claude Code that says what the
test wrote and a kernel that answers from a table: **what it is told, and only after what**. The
real binary in its real fence is in ``test_a_session_in_its_fences.py``."""

from __future__ import annotations

import asyncio
import hashlib
import os
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import (
    UTC,
    datetime,
)
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from claude_agent_sdk import AssistantMessage, RateLimitEvent, ResultMessage, SystemMessage
from claude_agent_sdk.types import RateLimitInfo

from ela.domain import (
    NO_PROJECT,
    OF_THE_BELL,
    ErrorMetadata,
    LegTrade,
    PlanWindow,
    ProjectId,
    QuestionCause,
    SessionChoice,
)
from ela.infrastructure.machine.fences import desk, gestures, signs
from ela.infrastructure.machine.fences import session as module
from ela.infrastructure.machine.fences import workshop as workshop_module
from ela.infrastructure.machine.fences.copies import Taken
from ela.infrastructure.machine.fences.desk import NOT_RECORDED, RECORDED
from ela.infrastructure.machine.fences.diffs import Unread
from ela.infrastructure.machine.fences.gestures import Hands, Shown
from ela.infrastructure.machine.fences.legs import (
    QUESTIONS_MOST,
)
from ela.infrastructure.machine.fences.login import LOGIN_FILE
from ela.infrastructure.machine.fences.looks import Refused
from ela.infrastructure.machine.fences.profile import (
    Fence,
    FenceKind,
)
from ela.infrastructure.machine.fences.session import FencedProjectSession, NoProjects
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.ports import (
    COPY_NOT_MADE,
    FENCE_NOT_HELD,
    FROM_OUTSIDE,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    NO_FENCE,
    NOT_CLOSED,
    NOT_ON_SUBSCRIPTION,
    PROVIDER_BUSY,
    QUESTION_NOT_KEPT,
    RECORD_GONE,
    SESSION_BROKE,
    SESSION_SILENT,
    SESSION_STOPPED,
    WORK_REFUSED,
    WORK_REWRITTEN,
    AskedQuestion,
    Ending,
    FileDiff,
    FoundFolder,
    LegEnd,
    Pictured,
    PlanModel,
    ProjectLeg,
    ProjectSession,
    Ran,
    ShortAnswer,
    TakenWork,
    Verdict,
    WorkSeen,
)
from tests.infrastructure.machine.fences.support import (
    NEVER,
    WAITED_SECONDS,
    Bench,
    OfNoMac,
    ScriptedKernel,
    a_git,
    bench,
    no_fence,
    script,
    until,
)
from tests.machines import (
    DARWIN_KERNEL,
    POSIX,
    needs,
)

pytestmark = needs(POSIX)

NAMES = ("ela/GOAL.md",)
SITES = {"npm": ("registry.example",), "pip": ("index.example",)}
PLAN = {"subscriptionType": "Claude Max", "apiProvider": "firstParty"}
MODELS = ({"value": "opus", "resolvedModel": "claude-opus-5-6", "displayName": "Opus"},)
ASKING = {"cause": "outside_needed", "question": "Which colour?", "choices": ["red", "green"]}


def result(**changed: Any) -> ResultMessage:
    said: dict[str, Any] = {
        **{"subtype": "success", "duration_ms": 1, "duration_api_ms": 1, "is_error": False},
        **{"num_turns": 1, "session_id": "s-1", "result": "done", "total_cost_usd": 0.25},
    }
    return ResultMessage(**{**said, **changed})


class Claude:
    """Claude Code as a script: ``says`` are its messages, one after another, or what to do."""

    def __init__(self) -> None:
        self.pid: int | None = 4_242
        self.server: dict[str, Any] | None = {"account": PLAN, "models": MODELS}
        self.says: list[Any] = [result()]
        self.log: list[object] = []
        self.options: Any = None
        self.told: list[str] = []
        self.on_connect: Callable[[], None] = lambda: None

    def __call__(self, options: Any) -> Claude:
        self.options = options
        self._transport = SimpleNamespace(_process=SimpleNamespace(pid=self.pid))
        return self

    async def connect(self) -> None:
        self.log.append("started")
        self.on_connect()

    async def get_server_info(self) -> dict[str, Any] | None:
        self.log.append("asked who it is")
        return self.server

    async def query(self, prompt: str) -> None:
        self.log.append(("told", prompt))

    async def receive_response(self) -> AsyncIterator[Any]:
        for one in self.says:
            if isinstance(one, Exception):
                raise one
            if callable(one):
                await one()
            else:
                yield one

    async def disconnect(self) -> None:
        self.log.append("its input closed")

    async def use(self, name: str, arguments: Mapping[str, Any]) -> str:
        """One call of a tool of ELA's, as the session makes it."""
        (one,) = (one for one in self.options.mcp_servers["ela"] if one.name == name)
        answer = await one.handler(dict(arguments))
        (block,) = answer["content"]
        return str(block["text"])

    async def goes_on(self, after: str = "ask") -> bool:
        """What the hook answers once this tool was used."""
        (matchers,) = self.options.hooks.values()
        (matcher,) = (one for one in matchers if one.matcher == f"mcp__ela__{after}")
        return bool((await matcher.hooks[0]({}, None, None))["continue_"])


@asynccontextmanager
async def no_way_out(hosts: object) -> AsyncIterator[SimpleNamespace]:
    yield SimpleNamespace(port=9, url="http://127.0.0.1:9")


class Session:
    def __init__(self, made: Bench, kernel: ScriptedKernel, claude: Claude) -> None:
        self.bench, self.kernel, self.claude = made, kernel, claude
        self.project = ProjectId(UUID(made.identity))
        projects = made.places.project.parent
        self.port = FencedProjectSession(
            projects,
            lambda _: made.shop,
            SITES,
            names=NAMES,
            leave=no_way_out,
            keeps_awake=self._awake,
        )
        self.awake = 0
        self.kept_awake = 0
        self.asked: list[tuple[str, AskedQuestion]] = []
        self.names: list[str] = []
        made.places.copied.parent.mkdir(parents=True, exist_ok=True)
        made.places.copied.touch()  # most of these work in a copy nobody made

    @asynccontextmanager
    async def _awake(self) -> AsyncIterator[None]:
        self.awake += 1
        self.kept_awake += 1
        try:
            yield
        finally:
            self.awake -= 1

    async def keep(self, session: str, one: AskedQuestion) -> None:
        self.asked.append((session, one))

    async def named(self, session: str) -> None:
        self.names.append(session)

    async def work(self, *, resume: str | None = None, model: str = "opus", **more: Any) -> LegEnd:
        leg = ProjectLeg(self.project, "begin", "Build it.", model, resume, **more)
        return await self.port.work(leg, self.keep, self.named)


@pytest.fixture
def session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Session:
    kernel, claude = ScriptedKernel(), Claude()
    monkeypatch.setattr(workshop_module, "GIT", a_git(tmp_path / "bin"))
    made = bench(tmp_path, kernel, sandbox=no_fence(tmp_path / "bin"), held=0.05)
    assert made.shop.prepare() is None
    made.login()

    async def answers(self: Workshop, fence: object) -> str | None:
        return None

    monkeypatch.setattr(Workshop, "stand_in_answers", answers)
    monkeypatch.setattr(module, "ClaudeSDKClient", claude)
    monkeypatch.setattr(module, "create_sdk_mcp_server", lambda name, version, tools: tools)
    return Session(made, kernel, claude)


def code(end: LegEnd) -> str | None:
    return None if end.error is None else end.error.code


async def test_a_leg_hears_its_first_word_after_the_kernel_and_the_plan(session: Session) -> None:
    assert isinstance(session.port, ProjectSession)
    before: list[int] = []
    session.claude.on_connect = lambda: before.append(len(session.kernel.asked))
    end = await session.work(resume="s-0")
    assert end == LegEnd("s-1", "done", None, True, "0.25")
    assert session.claude.log == [
        *("started", "asked who it is", ("told", "begin"), "its input closed")
    ]
    assert len(session.kernel.asked) > before[0]  # and of the very process that was started
    options = session.claude.options
    assert (options.resume, options.model, options.tools) == ("s-0", "opus", [])
    assert options.permission_mode == "dontAsk" and options.setting_sources == []
    assert options.strict_mcp_config is True
    assert options.verbatim_prompts is True  # what they are for: the tests on the real program
    assert options.stderr is not None and options.stderr("words of a session") is None
    assert "env" not in vars(options) or not options.env


async def test_claude_code_starts_with_the_world_ela_wrote_and_nothing_of_ela_s(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The SDK hands its program the whole environment of ELA. What ELA starts empties it first."""
    seen = session.bench.home / "seen"
    session.bench.shop.claude = script(session.bench.home / "claude", f"env > {seen}")
    monkeypatch.setattr(module, "SANDBOX_EXEC", no_fence(session.bench.home / "bin"))
    monkeypatch.setenv("ELA_A_SECRET_OF_ELA", "a-secret")
    started: list[Path] = []
    session.claude.on_connect = lambda: started.append(Path(session.claude.options.cli_path))
    await session.work()
    process = await asyncio.create_subprocess_exec(str(started[0]))
    assert await process.wait() == 0
    said = seen.read_text(encoding="utf-8")
    assert f"CLAUDE_CONFIG_DIR={session.bench.places.configuration}\n" in said
    assert "a-secret" not in said and "ELA_" not in said


def the_fence_is_open(session: Session) -> None:
    session.kernel.wrong.add(str(session.bench.home / ".ssh"))


def nobody_knows_the_mark(session: Session) -> None:
    session.claude.on_connect = lambda: setattr(session.kernel, "lost", True)


def no_process(session: Session) -> None:
    session.claude.pid = None


def a_key(session: Session) -> None:
    session.claude.server = {"account": {**PLAN, "subscriptionType": "Claude API"}}


def says_nothing_of_itself(session: Session) -> None:
    session.claude.server = None


def another_model(session: Session) -> None:
    session.claude.server = {"account": PLAN, "models": ()}


def no_login(session: Session) -> None:
    session.bench.login("{}")


def one_is_still_alive(session: Session) -> None:
    session.kernel.closes = False


def a_link_in_the_way(session: Session) -> None:
    copy = session.bench.places.copy
    copy.rmdir()
    copy.symlink_to(session.bench.home)


def no_copy_yet(session: Session) -> None:
    session.bench.places.copied.unlink()


def no_room_for_the_launcher(session: Session) -> None:
    (session.bench.places.project / "launch.new").mkdir()


BEFORE = {
    "a fence is open": (the_fence_is_open, FENCE_NOT_HELD, 0),
    "a folder is a link": (a_link_in_the_way, FENCE_NOT_HELD, 0),
    "there is no login": (no_login, LOGIN_EXPIRED, 0),
    "its copy was not made to the end": (no_copy_yet, COPY_NOT_MADE, 0),
    "a session of before is alive": (one_is_still_alive, NOT_CLOSED, 0),
    "the program cannot be written": (no_room_for_the_launcher, SESSION_BROKE, 0),
    "the kernel does not know its process": (nobody_knows_the_mark, FENCE_NOT_HELD, 1),
    "its process is not there": (no_process, FENCE_NOT_HELD, 1),
    "it is on a key": (a_key, NOT_ON_SUBSCRIPTION, 1),
    "it says nothing of itself": (says_nothing_of_itself, NOT_ON_SUBSCRIPTION, 1),
    "the model is gone": (another_model, MODEL_GONE, 1),
}


@pytest.mark.parametrize("name", BEFORE)
async def test_what_keeps_the_first_word_from_being_said(session: Session, name: str) -> None:
    prepare, expected, started = BEFORE[name]
    prepare(session)
    end = await session.work()
    assert code(end) == expected, end
    assert session.claude.log.count("started") == started
    assert not [one for one in session.claude.log if isinstance(one, tuple)]
    assert end.closed is (expected != NOT_CLOSED)
    if started:
        assert session.claude.log[-1] == "its input closed"
    assert session.kernel.closed or name == "a folder is a link"


async def test_the_folders_are_looked_at_when_nobody_is_left_to_change_them(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What was alive changes a folder with a link as the last thing it does."""
    closing = session.kernel.close

    async def close(*marks: str, within: float = 0) -> bool:
        if not session.kernel.closed:
            a_link_in_the_way(session)
        return await closing(*marks, within=within)

    monkeypatch.setattr(session.kernel, "close", close)
    assert code(await session.work()) == FENCE_NOT_HELD
    assert session.claude.log == []


NO_KEY = {"apiKeySource": "none"}  # pragma: allowlist secret


def init(**changed: Any) -> SystemMessage:
    data = {"tools": ["mcp__ela__read", "mcp__ela__ask"], **NO_KEY, **changed}
    return SystemMessage("init", data)


A_KEY = {"apiKeySource": "ANTHROPIC_API_KEY"}  # pragma: allowlist secret


@pytest.mark.parametrize("said", [init(**A_KEY), init(tools=["mcp__ela__read", "Bash"])])
async def test_a_session_that_is_not_the_one_ela_started_is_left(
    session: Session, said: SystemMessage
) -> None:
    heard: list[str] = []

    async def goes_on() -> None:
        heard.append("it went on")

    session.claude.says = [said, goes_on, result()]
    end = await session.work()
    assert (code(end), end.session_id, heard) == (NOT_ON_SUBSCRIPTION, None, [])


async def test_what_a_session_says_on_its_way_is_not_an_end(session: Session) -> None:
    session.claude.says = [
        SystemMessage("status", A_KEY),
        init(),
        init(apiKeySource=None, tools=None),
        AssistantMessage([], "claude-opus-5-6"),
        RateLimitEvent(RateLimitInfo("allowed_warning", raw={"resetsAt": 1}), "u", "s-1"),
        result(total_cost_usd=None, result=None),
    ]
    assert await session.work() == LegEnd("s-1", "", None, True, None)


def windows(five_hour: float, seven_day: float, kind: str = "five_hour") -> RateLimitEvent:
    """What Claude Code says of the plan, **copied from what it said** on the user's Mac on
    2026-12-26 (``esito-20261226-003333.txt``): ``utilization`` is empty, and where the windows
    stand is in a field the SDK does not know, ``unifiedWindows``."""
    raw = {
        **{"status": "allowed", "resetsAt": 1_798_255_200, "rateLimitType": kind},
        **{"overageStatus": "rejected", "overageDisabledReason": "org_level_disabled"},
        "isUsingOverage": False,
        "unifiedWindows": {
            "five_hour": {"utilization": five_hour, "resetsAt": 1_798_255_200},
            "seven_day": {"utilization": seven_day, "resetsAt": 1_798_714_800},
        },
    }
    info = RateLimitInfo(
        "allowed",
        resets_at=1_798_255_200,
        rate_limit_type=kind,  # type: ignore[arg-type]
        utilization=None,
        raw=raw,
    )
    return RateLimitEvent(info, "u", "s-1")


async def test_where_the_windows_of_the_plan_stood_is_in_the_end(session: Session) -> None:
    session.claude.says = [windows(0.02, 0.07), windows(0.05, 0.08), result()]
    assert (await session.work()).windows == (
        PlanWindow(name="five_hour", used=0.05, returns_at=moment(1_798_255_200)),
        PlanWindow(name="seven_day", used=0.08, returns_at=moment(1_798_714_800)),
    )


@pytest.mark.parametrize(
    ("told", "heard"),
    [
        (None, ()),
        ("0.2", ()),
        ({"five_hour": 0.2, "": {"utilization": 0.2}}, ()),
        ({"five_hour": {"utilization": "much"}}, (PlanWindow(name="five_hour"),)),
        ({"five_hour": {"utilization": -1, "resetsAt": "x"}}, (PlanWindow(name="five_hour"),)),
    ],
)
async def test_windows_in_a_form_nobody_measured_are_not_guessed(
    session: Session, told: object, heard: tuple[PlanWindow, ...]
) -> None:
    raw = {} if told is None else {"unifiedWindows": told}
    info = RateLimitInfo("allowed", rate_limit_type="five_hour", utilization=0.9, raw=raw)
    session.claude.says = [RateLimitEvent(info, "u", "s-1"), result()]
    assert (await session.work()).windows == heard


def moment(seconds: int) -> datetime:
    return datetime.fromtimestamp(seconds, UTC)


async def test_a_used_up_window_says_when_it_comes_back(session: Session) -> None:
    raw = {"resetsAt": 1_800_000_000}
    session.claude.says = [
        RateLimitEvent(RateLimitInfo("rejected", raw=raw), "u", "s-1"),
        AssistantMessage([], "claude-opus-5-6", error="rate_limit"),
        result(is_error=True, api_error_status=429),
    ]
    end = await session.work()
    assert (code(end), end.session_id) == (LIMITS_REACHED, "s-1")
    assert end.returns_at == datetime.fromtimestamp(1_800_000_000, UTC)


async def test_a_window_that_came_back_is_not_what_went_wrong(session: Session) -> None:
    session.claude.says = [
        RateLimitEvent(RateLimitInfo("rejected", raw={"resetsAt": 1_800_000_000}), "u", "s-1"),
        RateLimitEvent(RateLimitInfo("allowed", raw={}), "u", "s-1"),
        result(is_error=True, api_error_status=529),
    ]
    end = await session.work()
    assert (code(end), end.returns_at) == (PROVIDER_BUSY, None)


@pytest.mark.parametrize("paying", ["isUsingOverage", "overageInUse"])
async def test_a_plan_that_is_used_up_does_not_go_on_for_money(
    session: Session, monkeypatch: pytest.MonkeyPatch, paying: str
) -> None:
    """With the extra usage of an account switched on, the provider goes on past the window and
    charges for it, and Claude Code says so in a field and works on. A yes to a subscription is not
    a yes to that."""
    heard: list[str] = []

    async def goes_on() -> None:
        heard.append("it went on")

    log, closing = session.claude.log, session.kernel.close

    async def close(*marks: str, within: float = 0) -> bool:
        log.append("ended")
        return await closing(*marks, within=within)

    monkeypatch.setattr(session.kernel, "close", close)
    raw = {"resetsAt": 1_800_000_000, paying: True}
    session.claude.says = [
        init(session_id="s-1"),
        RateLimitEvent(RateLimitInfo("allowed", raw=raw), "u", "s-1"),
        goes_on,
        result(),
    ]
    end = await session.work()
    assert (code(end), end.session_id, heard) == (LIMITS_REACHED, "s-1", [])
    # Before its input ends: at the end of its input it finishes the turn, one paid call more.
    assert log[log.index(("told", "begin")) + 1 :][:2] == ["ended", "its input closed"]
    assert end.returns_at == datetime.fromtimestamp(1_800_000_000, UTC)


async def test_a_question_ends_the_turn_and_one_that_is_not_one_does_not(session: Session) -> None:
    heard: list[object] = []

    async def asks() -> None:
        heard.append(await session.claude.use("ask", {**ASKING, "question": " "}))
        heard.append(await session.claude.goes_on())
        for _ in range(QUESTIONS_MOST + 1):
            heard.append(await session.claude.use("ask", ASKING))
        heard.append(await session.claude.goes_on())

    session.claude.says = [init(session_id="s-1"), asks, result()]
    end = await session.work()
    assert end.error is None
    assert session.asked == [("s-1", COLOUR)] * QUESTIONS_MOST
    assert heard == [
        *("not asked: the question is empty", True),
        *[RECORDED] * QUESTIONS_MOST,
        *(f"not asked: {QUESTIONS_MOST} questions are waiting already", False),
    ]


COLOUR = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "Which colour?", ("red", "green"))


async def test_a_question_is_written_before_the_session_hears_that_it_is(session: Session) -> None:
    """«The question is recorded» was said, and the database wrote it when the leg was over: if it
    could not, the question was lost and the session had been told otherwise."""
    order: list[object] = []

    async def keep(name: str, one: AskedQuestion) -> None:
        await asyncio.sleep(0)
        order.append((name, one))

    async def asks() -> None:
        order.append(await session.claude.use("ask", ASKING))

    session.keep = keep  # type: ignore[method-assign]
    session.claude.says = [init(session_id="s-1"), asks, result()]
    assert (await session.work()).error is None
    assert order == [("s-1", COLOUR), RECORDED]


async def test_a_question_that_could_not_be_written_is_said_and_ends_the_leg(
    session: Session,
) -> None:
    heard: list[object] = []

    async def cannot(name: str, one: AskedQuestion) -> None:
        raise OSError(28, "No space left on device")

    async def asks() -> None:
        heard.append(await session.claude.use("ask", ASKING))
        heard.append(await session.claude.goes_on())

    session.keep = cannot  # type: ignore[method-assign]
    session.claude.says = [init(session_id="s-1"), asks, result()]
    end = await session.work()
    assert heard == [NOT_RECORDED, False] and NOT_RECORDED != RECORDED
    assert (code(end), end.session_id) == (QUESTION_NOT_KEPT, "s-1")
    assert end.error is not None
    assert end.error.message == "a question of the session could not be written: OSError"


async def test_a_question_of_a_session_with_no_name_is_not_one_ela_can_bring_back(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(desk, "NAMED_SECONDS", 0.01)
    heard: list[object] = []

    async def asks() -> None:
        heard.append(await session.claude.use("ask", ASKING))

    session.claude.says = [asks, result()]
    assert code(await session.work()) == QUESTION_NOT_KEPT
    assert heard == [NOT_RECORDED] and session.asked == []


async def test_questions_asked_together_are_no_more_than_one_after_another(
    session: Session,
) -> None:
    async def slowly(name: str, one: AskedQuestion) -> None:
        await asyncio.sleep(0)
        session.asked.append((name, one))

    async def asks() -> None:
        many = [session.claude.use("ask", ASKING) for _ in range(QUESTIONS_MOST + 3)]
        said = await asyncio.gather(*many)
        assert said.count(RECORDED) == QUESTIONS_MOST

    session.keep = slowly  # type: ignore[method-assign]
    session.claude.says = [init(session_id="s-1"), asks, result()]
    assert (await session.work()).error is None
    assert len(session.asked) == QUESTIONS_MOST


async def test_the_other_tools_are_the_hands_of_the_project(session: Session) -> None:
    heard: list[str] = []

    async def writes() -> None:
        heard.append(await session.claude.use("write", {"path": "a.txt", "text": "one\n"}))

    session.claude.says = [writes, result()]
    await session.work()
    assert heard == ["written"]
    assert (session.bench.places.copy / "a.txt").read_text(encoding="utf-8") == "one\n"


async def test_a_program_that_goes_away_under_its_reader_broke(session: Session) -> None:
    session.claude.says = [ConnectionError("it is gone")]
    end = await session.work()
    assert code(end) == SESSION_BROKE
    assert end.error is not None and "ConnectionError" in end.error.message


async def test_a_record_that_is_gone_is_said_by_name(session: Session) -> None:
    """The program refuses to start, before any word: the leg can begin again without it."""

    def refuses() -> None:
        raise RuntimeError("No conversation found with session ID: s-0")

    session.claude.on_connect = refuses
    end = await session.work(resume="s-0")
    assert (code(end), end.session_id, end.closed) == (RECORD_GONE, None, True)
    assert not any(isinstance(one, tuple) for one in session.claude.log)


async def test_a_question_outlives_the_program_that_asked_it(session: Session) -> None:
    """The session's name is in its first message: a question is kept with it, whatever comes
    after."""

    async def asks() -> None:
        await session.claude.use("ask", ASKING)

    session.claude.says = [init(session_id="s-7"), asks, RuntimeError("it went away")]
    end = await session.work()
    assert (code(end), end.session_id) == (SESSION_BROKE, "s-7")
    assert session.asked == [("s-7", COLOUR)]


async def test_where_there_is_no_fence_every_gesture_says_why() -> None:
    port = NoProjects("no kernel to ask")
    assert isinstance(port, ProjectSession)
    project = ProjectId(uuid4())
    asked: list[object] = []

    async def keep(name: str, one: AskedQuestion) -> None:
        asked.append(one)

    async def named(name: str) -> None:
        asked.append(name)

    end = await port.work(ProjectLeg(project, "begin", "Build it.", "opus"), keep, named)
    for error in (
        end.error,
        await port.look(project, "/a"),
        await port.models(project),
        await port.open(project, None),
        await port.write(project, {}, "m"),
        await port.ask("opus", "Say when.", "A card."),
        await port.take_out(project),
        await port.put_away(project),
        await port.inspect(project, "c" * 40),
        await port.try_out(project, "c" * 40, ()),
        await port.take_pictures(project, "c" * 40, ("a.html",), None),
        await port.diff(project),
        await port.mark_checked(project, "c" * 40),
        await port.wait(project, 0.001),
        await port.origin(project, "/a"),
        await port.workflows(project, None, "ela/x", "main", ()),
        await port.to_send(project, "c" * 40, (), None),
        await port.packed(project, "c" * 40, ()),
    ):
        assert error == ErrorMetadata(code=NO_FENCE, message="no kernel to ask")
    assert (end.session_id, asked, end.closed) == (None, [], True)
    assert await port.picture(project, "d" * 64) is None
    assert await port.stop(project) and await port.sweep() == () and not await port.forget(project)


async def test_a_stop_before_the_first_word_leaves_it_unsaid(session: Session) -> None:
    def stopped() -> None:
        session.port._stops[session.project][-1].raise_()

    session.claude.on_connect = stopped
    end = await session.work()
    assert code(end) == SESSION_STOPPED
    assert not [one for one in session.claude.log if isinstance(one, tuple)]


async def test_a_stop_while_the_fences_are_proved_starts_no_session(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """«Stopped» would be false, if what was about to start started after it was said."""
    proving, go_on = asyncio.Event(), asyncio.Event()

    async def slowly(self: Workshop, fence: object) -> str | None:
        proving.set()
        await go_on.wait()
        return None

    monkeypatch.setattr(Workshop, "stand_in_answers", slowly)
    going = asyncio.ensure_future(session.work())
    await until(lambda: proving.is_set() or going.done(), "the proof")
    stopping = asyncio.ensure_future(session.port.stop(session.project))
    while not session.port._stops[session.project][-1].is_raised():
        await asyncio.sleep(0)
    early = stopping.done()
    go_on.set()
    end = await going
    assert await stopping is True
    assert not early
    assert code(end) == SESSION_STOPPED
    assert session.claude.log == []


async def test_a_stop_while_it_is_being_asked_who_it_is_is_not_a_fence_that_does_not_hold(
    session: Session,
) -> None:
    """Stopping kills the program ELA is asking about, and the kernel knows it no more: what is
    said is that ELA stopped it, and not that a fence was open."""

    def stopped() -> None:
        session.port._stops[session.project][-1].raise_()
        session.kernel.lost = True

    session.claude.on_connect = stopped
    assert code(await session.work()) == SESSION_STOPPED


async def test_a_stop_while_it_works_reaches_what_it_was_running(session: Session) -> None:
    heard: list[str] = []
    working = asyncio.Event()

    async def works() -> None:
        working.set()
        heard.append(await session.claude.use("run", {"command": "sleep 60", "seconds": 30}))

    session.claude.says = [works, result(is_error=True, subtype="error_during_execution")]
    going = asyncio.ensure_future(session.work())
    await until(lambda: working.is_set() or going.done(), "the work")
    assert await session.port.stop(session.project) is True
    over = len(session.kernel.closed)
    end = await going
    assert len(session.kernel.closed) == over  # stopped is said when the leg is over: no sooner
    assert code(end) == SESSION_STOPPED
    assert len(heard) == 1 and "stopped" in heard[0]
    assert await session.port.stop(session.project) is True  # and nobody is left to be stopped


async def test_what_comes_after_a_stop_waits_for_the_end_of_it(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The last closing looks for the marks of the project, and what begins has the same ones: the
    work ELA puts away when the battery is low would be killed by ELA."""
    order: list[str] = []
    closing, go_on, close = asyncio.Event(), asyncio.Event(), Workshop.close

    async def slowly(self: Workshop) -> bool:
        closing.set()
        await go_on.wait()
        order.append("closed")
        return await close(self)

    class Puts(FalseCopies):
        async def put_away(self, stop: Any) -> Taken:
            order.append("put away")
            return Taken("c" * 40)

    monkeypatch.setattr(module, "Copies", Puts)
    monkeypatch.setattr(Workshop, "close", slowly)
    stopping = asyncio.ensure_future(session.port.stop(session.project))
    await closing.wait()
    putting = asyncio.ensure_future(session.port.put_away(session.project))
    for _ in range(50):
        await asyncio.sleep(0)
    assert order == []
    again = asyncio.ensure_future(session.port.stop(session.project))
    go_on.set()
    async with asyncio.timeout(
        WAITED_SECONDS
    ):  # a stop that comes meanwhile waits for it, and not for ever
        await asyncio.gather(stopping, putting, again)
    assert order[0] == "closed" and order.count("put away") == 1


async def test_a_stop_closes_again_until_the_leg_is_over(session: Session) -> None:
    """A program can be born just after one closing, and this one ends only if it is killed."""
    working, ended = asyncio.Event(), []

    async def ends_when_killed() -> None:
        already = len(session.kernel.closed)
        working.set()
        await until(lambda: len(session.kernel.closed) > already + 1, "a second closing")
        ended.append("killed")

    session.claude.says = [ends_when_killed, result()]
    going = asyncio.ensure_future(session.work())
    await until(lambda: working.is_set() or going.done(), "the work")
    assert await session.port.stop(session.project) is True
    assert code(await going) == SESSION_STOPPED
    assert ended == ["killed"]


async def test_a_leg_that_is_cancelled_while_it_closes_is_over(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whoever stops the project meanwhile is not left waiting for it."""
    closing, close = asyncio.Event(), Workshop.close

    async def never(self: Workshop) -> bool:
        closing.set()
        await asyncio.Event().wait()
        return True

    session.claude.on_connect = lambda: monkeypatch.setattr(Workshop, "close", never)
    going = asyncio.ensure_future(session.work())
    await until(lambda: closing.is_set() or going.done(), "the closing")
    monkeypatch.setattr(Workshop, "close", close)
    going.cancel()
    with pytest.raises(asyncio.CancelledError):
        await going
    async with asyncio.timeout(WAITED_SECONDS):
        assert await session.port.stop(session.project) is True


async def test_what_is_still_alive_after_a_leg_is_said(session: Session) -> None:
    session.claude.on_connect = lambda: setattr(session.kernel, "closes", False)
    end = await session.work()
    assert (code(end), end.closed, end.session_id) == (NOT_CLOSED, False, "s-1")


class FalseCopies:
    answer = Taken(None, "the bundle is not one")
    asked: list[object] = []

    def __init__(self, shop: object, *, names: object) -> None: ...

    async def open(self, source: Path | None, stop: Any, seen: str | None) -> Taken:
        self.asked.append(source)
        return self.answer

    async def write(self, files: object, message: str, stop: Any) -> Taken:
        self.asked.append(message)
        return self.answer

    async def put_away(self, stop: Any) -> Taken:
        self.asked.append("away")
        return self.answer

    async def take_out(self, stop: Any) -> Taken:
        self.asked.append("out")
        return self.answer

    async def mark_checked(self, commit: str, stop: Any) -> Taken:
        self.asked.append(commit)
        return self.answer


async def test_the_copy_is_made_and_the_work_comes_out(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "Copies", FalseCopies)
    monkeypatch.setattr(FalseCopies, "asked", asked := [])
    opened = await session.port.open(session.project, "/a/source")
    out = await session.port.take_out(session.project)
    wrote = await session.port.write(session.project, {}, "never out")
    away = await session.port.put_away(session.project)
    assert asked.pop() == "away" and asked.pop() == "never out"
    for wrong in (opened, out, wrote, away):
        assert not isinstance(wrong, TakenWork) and wrong is not None
        assert (wrong.code, wrong.message) == (COPY_NOT_MADE, "the bundle is not one")
    monkeypatch.setattr(FalseCopies, "answer", Taken("c" * 40))
    work = TakenWork("c" * 40)
    assert await session.port.open(session.project, None) == work
    assert await session.port.take_out(session.project) == work
    assert await session.port.write(session.project, {}, "message") == work
    assert await session.port.put_away(session.project) is None
    assert asked == [Path("/a/source"), "out", None, "out", "message", "out", "away"]


async def test_a_stage_is_marked_and_a_no_keeps_its_own_code(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "Copies", FalseCopies)
    monkeypatch.setattr(FalseCopies, "asked", asked := [])
    monkeypatch.setattr(FalseCopies, "answer", Taken("c" * 40))
    assert await session.port.mark_checked(session.project, "c" * 40) is None
    assert asked == ["c" * 40]
    monkeypatch.setattr(FalseCopies, "answer", Taken(None, "why", WORK_REWRITTEN))
    said = ErrorMetadata(code=WORK_REWRITTEN, message="why")
    assert await session.port.take_out(session.project) == said
    assert await session.port.mark_checked(session.project, "c" * 40) == said


@pytest.mark.parametrize("gesture", ["open", "take_out", "mark_checked"])
async def test_a_stop_is_heard_by_what_ela_does_with_the_repositories(
    session: Session, monkeypatch: pytest.MonkeyPatch, gesture: str
) -> None:
    """Between a git of ELA's and the next «nobody is left» was said while the next was about to
    start (decision 95)."""
    begun, heard = asyncio.Event(), []

    async def until_stopped(self: FalseCopies, *arguments: Any) -> Taken:
        begun.set()
        (stop,) = (one for one in arguments if hasattr(one, "is_raised"))
        await stop.stopped()
        heard.append(stop.is_raised())
        return Taken(None, "git fetch ended stopped None: ")

    monkeypatch.setattr(module, "Copies", FalseCopies)
    monkeypatch.setattr(FalseCopies, gesture, until_stopped)
    given = {"open": (None,), "take_out": (), "mark_checked": ("c" * 40,)}[gesture]
    going = asyncio.ensure_future(getattr(session.port, gesture)(session.project, *given))
    await until(begun.is_set, "the gesture")
    async with asyncio.timeout(WAITED_SECONDS):
        assert await session.port.stop(session.project) is True
        assert going.done() and heard == [True]  # it is over before «nobody is left» is said
        said = await going
    assert isinstance(said, ErrorMetadata) and said.code == SESSION_STOPPED
    assert session.port._stops == {}


async def test_no_git_starts_after_a_stop_said_that_nobody_is_left(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With programs that are real: one git waits, and the ones after it would follow."""
    ran, go = tmp_path / "ran", tmp_path / "go"
    waits = f'case "$*" in *hash-object*) cat; exit;; esac\necho "$*" >> {ran}\n'
    waits += f"while [ ! -e {go} ]; do sleep 0.01; done"
    monkeypatch.setattr(workshop_module, "GIT", str(script(tmp_path / "bin" / "waits", waits)))
    session.bench.places.copied.unlink()
    going = asyncio.ensure_future(session.port.open(session.project, None))
    await until(lambda: ran.exists() or going.done(), "the first git")
    assert await session.port.stop(session.project) is True
    before = ran.read_text(encoding="utf-8")
    go.touch()
    said = await going
    assert before == ran.read_text(encoding="utf-8") and before.count("\n") == 1
    assert isinstance(said, ErrorMetadata) and said.code == SESSION_STOPPED


async def test_after_the_work_comes_out_nobody_is_left(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A git of ELA's ran in the hands' fence, over a copy the session has written in: it is closed
    again, and «closed» in the audit is still true after it."""
    monkeypatch.setattr(module, "Copies", FalseCopies)
    monkeypatch.setattr(FalseCopies, "answer", Taken("c" * 40))
    assert await session.port.take_out(session.project) == TakenWork("c" * 40)
    assert len(session.kernel.closed) == 1
    session.kernel.closes = False
    left = await session.port.take_out(session.project)
    assert isinstance(left, ErrorMetadata) and left.code == NOT_CLOSED


async def test_a_disk_that_is_full_is_an_answer_and_not_a_fall(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def full(self: FalseCopies, *_: object) -> Taken:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(module, "Copies", FalseCopies)
    monkeypatch.setattr(FalseCopies, "take_out", full)
    monkeypatch.setattr(FalseCopies, "open", full)
    monkeypatch.setattr(FalseCopies, "mark_checked", full)
    out = await session.port.take_out(session.project)
    made = await session.port.open(session.project, None)
    marked = await session.port.mark_checked(session.project, "c" * 40)
    for wrong in (out, made, marked):
        assert isinstance(wrong, ErrorMetadata) and wrong.code == COPY_NOT_MADE
        assert "No space left on device" in wrong.message


async def test_a_repository_whose_name_no_fence_can_carry_is_refused(session: Session) -> None:
    wrong = await session.port.open(session.project, '/absolute/"quoted"')
    assert isinstance(wrong, ErrorMetadata) and wrong.code == COPY_NOT_MADE


async def test_a_folder_is_looked_at_and_its_no_keeps_its_own_code(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = FoundFolder("c" * 40, ("CLAUDE.md",), "seen")

    async def looked(shop: object, source: Path, names: object, stop: object) -> FoundFolder:
        assert (source, names) == (Path("/a/source"), NAMES)
        return found

    async def unread(*_: object) -> FoundFolder:
        raise Unread("git ended exited 128")

    monkeypatch.setattr(module, "found", looked)
    assert await session.port.look(session.project, "/a/source") == found
    for address in ("https://example.invalid/a", "a/b"):
        for wrong in (
            await session.port.look(session.project, address),
            await session.port.open(session.project, address),
        ):
            assert isinstance(wrong, ErrorMetadata) and wrong.code == FROM_OUTSIDE
    monkeypatch.setattr(module, "found", unread)
    wrong = await session.port.look(session.project, "/a/source")
    assert wrong == ErrorMetadata(code=COPY_NOT_MADE, message="git ended exited 128")


async def test_no_copy_is_made_where_the_folders_are_not_ela_s(session: Session) -> None:
    a_link_in_the_way(session)
    wrong = await session.port.open(session.project, None)
    assert isinstance(wrong, ErrorMetadata) and wrong.code == FENCE_NOT_HELD


async def test_a_sweep_ends_what_a_crash_left_of_every_project(session: Session) -> None:
    (session.bench.places.project.parent / "not-a-project").mkdir()
    (session.bench.places.project.parent / uuid4().hex).mkdir()
    assert await session.port.sweep() == ()
    assert len(session.kernel.closed) == 2
    session.kernel.closes = False
    left = await session.port.sweep()
    assert len(left) == 2 and session.project in left  # by name: ELA shows which
    nowhere = session.bench.home / "nowhere"
    assert await FencedProjectSession(nowhere, lambda _: session.bench.shop, {}).sweep() == ()


async def test_the_mac_is_kept_awake_while_a_session_works_and_no_longer(session: Session) -> None:
    during: list[int] = []
    session.claude.on_connect = lambda: during.append(session.awake)
    await session.work()
    assert during == [1] and session.awake == 0
    before = session.kept_awake
    assert await session.port.stop(session.project) is True and session.kept_awake == before


async def test_it_is_let_go_when_the_work_breaks(session: Session) -> None:
    async def broken(stop: object) -> None:
        assert session.awake == 1
        raise RuntimeError("something of ELA's")

    with pytest.raises(RuntimeError):
        await session.port._gesture(session.project, broken)
    assert session.awake == 0


# --- the three trades --------------------------------------------------------------------------


def tools_of(session: Session) -> list[str]:
    return [one.removeprefix("mcp__ela__") for one in session.claude.options.allowed_tools]


async def test_who_brings_a_project_into_the_world_reads_asks_and_proposes(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """And its gestures are in the fence of who judges, that writes nowhere."""
    (session.bench.places.copy / "a.txt").write_text("one\n", encoding="utf-8")
    kinds: list[object] = []
    starts = OfNoMac._start

    async def started(self: OfNoMac, fence: Fence, *rest: Any) -> Any:
        kinds.append(fence.kind)
        return await starts(self, fence, *rest)

    monkeypatch.setattr(OfNoMac, "_start", started)
    heard: list[object] = []

    async def proposes() -> None:
        kinds.clear()
        heard.append(await session.claude.use("read", {"path": "a.txt"}))
        heard.append(await session.claude.use("search", {"pattern": "one"}))
        heard.append(await session.claude.use("propose", {"goal": "x", "stages": []}))
        heard.append(await session.claude.goes_on("propose"))
        stage = {"title": "One", "does": "It writes.", "criterion": "It is there."}
        await session.claude.use("propose", {"goal": "A page.", "stages": [stage]})
        heard.append(await session.claude.goes_on("propose"))

    session.claude.says = [init(session_id="s-1", tools=["mcp__ela__propose"]), proposes, result()]
    end = await session.work(trade=LegTrade.PLAN)
    assert end.error is None and end.plan is not None and end.plan.goal == "A page."
    assert session.names == ["s-1"]
    assert tools_of(session) == ["read", "search", "ask", "propose"]
    assert heard[0] == "exit 0\none\n" and "a.txt:1:one" in str(heard[1])
    assert str(heard[2]).startswith("not proposed") and heard[3:] == [True, False]
    assert kinds == [FenceKind.JUDGE, FenceKind.JUDGE]


async def test_a_session_with_a_tool_of_another_trade_is_left(session: Session) -> None:
    session.claude.says = [init(tools=["mcp__ela__read", "mcp__ela__write"]), result()]
    assert code(await session.work(trade=LegTrade.PLAN)) == NOT_ON_SUBSCRIPTION


async def test_who_works_says_what_it_did_and_ela_asks_git(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    left = ["?? a.txt", ""]

    async def uncommitted(self: Hands, stop: object) -> str:
        return left.pop(0)

    monkeypatch.setattr(Hands, "uncommitted", uncommitted)

    async def works() -> None:
        await session.claude.use("chose", {"what": "A list", "why": "It is short."})
        assert "a.txt" in await session.claude.use("done", {"did": "I wrote it."})
        assert await session.claude.goes_on("done")
        await session.claude.use("done", {"did": "I wrote it."})
        assert not await session.claude.goes_on("done")

    session.claude.says = [works, result(result="last words")]
    end = await session.work(managers=("npm", "cargo"))
    assert (end.done, end.text, end.error) == (True, "I wrote it.", None)
    assert end.choices == (SessionChoice(what="A list", why="It is short."),)
    assert tools_of(session)[-3:] == ["ask", "chose", "done"]


async def test_what_is_in_no_commit_is_what_git_says(session: Session, tmp_path: Path) -> None:
    says = script(tmp_path / "bin" / "says", '[ "$1" = status ] && echo "?? a.txt"; exit 0')
    fails = script(tmp_path / "bin" / "fails", "exit 3")
    hands = Hands(session.bench.shop, {})
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(gestures, "GIT", str(says))
        assert "?? a.txt" in await hands.uncommitted(NEVER)
        patch.setattr(gestures, "GIT", str(fails))
        assert "exit 3" in await hands.uncommitted(NEVER)  # not to know is not «nothing»
        patch.setattr(gestures, "GIT", "/usr/bin/true")
        assert await hands.uncommitted(NEVER) == ""


class Laid(FalseCopies):
    """The clone of a check, made or not."""

    async def lay(self, bench: Workshop, commit: str, stop: Any) -> Taken:
        self.asked.append((bench.places.copy, commit))
        assert bench.prepare() is None
        return self.answer


async def test_who_checks_reads_a_copy_nobody_touched_and_says_yes_or_no(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "Copies", Laid)
    monkeypatch.setattr(Laid, "asked", asked := [])
    monkeypatch.setattr(Laid, "answer", Taken("c" * 40))
    table = session.bench.places.project / "judge" / "copy"

    async def judges() -> None:
        (table / "a.txt").write_text("of the clone\n", encoding="utf-8")
        assert "of the clone" in await session.claude.use("read", {"path": "a.txt"})
        await session.claude.use("verdict", {"passed": True, "why": "It is there."})
        assert not await session.claude.goes_on("verdict")

    session.claude.says = [judges, result()]
    end = await session.work(trade=LegTrade.CHECK, commit="c" * 40)
    assert end.verdict == Verdict(True, "It is there.") and end.error is None
    assert asked == [(table, "c" * 40)] and tools_of(session) == ["read", "search", "verdict"]


async def test_with_no_clone_nobody_judges(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "Copies", Laid)
    monkeypatch.setattr(Laid, "asked", [])
    monkeypatch.setattr(Laid, "answer", Taken(None, "no room"))
    assert code(await session.work(trade=LegTrade.CHECK, commit="c" * 40)) == COPY_NOT_MADE

    async def stopped(self: Laid, bench: object, commit: str, stop: Any) -> Taken:
        stop.raise_()
        return Taken(None, "git fetch ended stopped None: ")

    monkeypatch.setattr(Laid, "lay", stopped)
    assert code(await session.work(trade=LegTrade.CHECK, commit="c" * 40)) == SESSION_STOPPED
    assert session.claude.log == []


async def test_what_was_handed_over_by_a_session_still_alive_is_not_taken(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "Copies", Laid)
    monkeypatch.setattr(Laid, "asked", [])
    monkeypatch.setattr(Laid, "answer", Taken("c" * 40))

    async def judges() -> None:
        await session.claude.use("verdict", {"passed": True, "why": "It is there."})
        session.kernel.closes = False

    session.claude.says = [judges, result()]
    end = await session.work(trade=LegTrade.CHECK, commit="c" * 40)
    assert (code(end), end.verdict) == (NOT_CLOSED, None)


async def test_the_last_words_of_a_session_can_be_kept(session: Session) -> None:
    """A half of a character is a string for the wire, and for nobody after it."""
    session.claude.says = [result(result="it\ud800 is\u200b done")]
    assert (await session.work()).text.encode(errors="replace") == b"it is done"


async def test_a_session_that_gives_no_sign_is_ended(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(signs, "SILENCE_SECONDS", 0.05)

    async def says_nothing() -> None:
        already = len(session.kernel.closed)
        await until(lambda: len(session.kernel.closed) > already, "the end of it")

    session.claude.says = [init(session_id="s-1"), says_nothing, result()]
    end = await session.work()
    assert (code(end), end.session_id) == (SESSION_SILENT, "s-1")


# --- the models --------------------------------------------------------------------------------


async def test_the_models_are_asked_of_claude_code_with_not_a_word_said(session: Session) -> None:
    session.bench.places.copied.unlink()  # there is no copy yet, and no model
    assert await session.port.models(session.project) == (
        PlanModel("claude-opus-5-6", "Opus", "", False),
    )
    assert session.claude.log == ["started", "asked who it is", "its input closed"]
    assert session.claude.options.model is None and session.kernel.closed


@pytest.mark.parametrize(
    "name",
    [
        *("a fence is open", "there is no login", "the kernel does not know its process"),
        *("it is on a key", "a session of before is alive", "the program cannot be written"),
    ],
)
async def test_what_keeps_the_models_from_being_said(session: Session, name: str) -> None:
    prepare, expected, _ = BEFORE[name]
    prepare(session)
    said = await session.port.models(session.project)
    assert isinstance(said, ErrorMetadata) and said.code == expected


async def test_a_program_that_goes_away_or_is_stopped_says_no_models(session: Session) -> None:
    def gone() -> None:
        raise ConnectionError("it is gone")

    def stopped() -> None:
        session.port._stops[session.project][-1].raise_()

    for on_connect, expected in ((gone, SESSION_BROKE), (stopped, SESSION_STOPPED)):
        session.claude.on_connect = on_connect
        said = await session.port.models(session.project)
        assert isinstance(said, ErrorMetadata) and said.code == expected


async def test_a_stop_while_the_fences_are_proved_asks_no_models(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def stopped(self: Workshop, fence: object) -> str | None:
        session.port._stops[session.project][-1].raise_()
        return "killed"

    monkeypatch.setattr(Workshop, "stand_in_answers", stopped)
    said = await session.port.models(session.project)
    assert isinstance(said, ErrorMetadata) and said.code == SESSION_STOPPED
    assert session.claude.log == []


# --- one question, without tools ---------------------------------------------------------------


async def test_one_question_is_asked_of_a_session_with_no_tool_no_project_and_no_past(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[ProjectId] = []
    monkeypatch.setattr(
        session.port, "_workshop", lambda one: asked.append(one) or session.bench.shop
    )
    session.bench.places.copied.unlink()  # there is no copy, and it needs none
    gone: list[object] = []
    monkeypatch.setattr(module, "forgotten", lambda places: gone.append(places) or 1)
    session.claude.says = [init(session_id="s-1", tools=[]), result(result="NOW - perché")]
    said = await session.port.ask("opus", "You decide.", "the card")
    assert said == ShortAnswer("NOW - perché", "0.25")
    assert set(asked) == {OF_THE_BELL}
    assert gone == [session.bench.places]  # what was written of it is deleted
    options = session.claude.options
    assert (options.model, options.system_prompt, options.resume) == ("opus", "You decide.", None)
    assert (options.tools, options.max_turns, options.mcp_servers) == ([], 1, {})
    assert ("told", "the card") in session.claude.log and session.kernel.closed


@pytest.mark.parametrize("name", [one for one in BEFORE if "copy" not in one])
async def test_what_keeps_a_question_from_being_asked(session: Session, name: str) -> None:
    prepare, expected, _ = BEFORE[name]
    prepare(session)
    said = await session.port.ask("opus", "You decide.", "the card")
    assert isinstance(said, ErrorMetadata) and said.code == expected
    assert not any(isinstance(one, tuple) for one in session.claude.log)  # nothing was said to it


async def test_a_question_that_nobody_answers_in_time_or_well_is_an_error(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def says_nothing() -> None:
        await asyncio.Event().wait()

    limits = windows(1.0, 0.2)
    limits.rate_limit_info.status = "rejected"
    for says, expected in (
        ([init(tools=["mcp__ela__run"]), result()], NOT_ON_SUBSCRIPTION),
        ([ConnectionError("it is gone")], SESSION_BROKE),
        ([limits, result(is_error=True)], LIMITS_REACHED),
    ):
        session.claude.says = says
        said = await session.port.ask("opus", "You decide.", "the card")
        assert isinstance(said, ErrorMetadata) and said.code == expected, said
    monkeypatch.setattr(module, "ANSWER_SECONDS", 0.05)
    session.claude.says = [says_nothing]
    said = await session.port.ask("opus", "You decide.", "the card")
    assert isinstance(said, ErrorMetadata) and said.code == SESSION_SILENT


async def test_a_question_is_stopped_with_ela(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def stopped() -> None:
        session.port._stops[OF_THE_BELL][-1].raise_()

    session.claude.says = [stopped, result()]
    said = await session.port.ask("opus", "You decide.", "the card")
    assert isinstance(said, ErrorMetadata) and said.code == SESSION_STOPPED

    async def killed(self: Workshop, fence: object) -> str | None:
        session.port._stops[OF_THE_BELL][-1].raise_()
        return "killed"

    monkeypatch.setattr(Workshop, "stand_in_answers", killed)
    said = await session.port.ask("opus", "You decide.", "the card")
    assert isinstance(said, ErrorMetadata) and said.code == SESSION_STOPPED


# --- the tests of a stage ----------------------------------------------------------------------


@pytest.fixture
def laid(session: Session, monkeypatch: pytest.MonkeyPatch) -> Session:
    monkeypatch.setattr(module, "Copies", Laid)
    monkeypatch.setattr(Laid, "asked", [])
    monkeypatch.setattr(Laid, "answer", Taken("c" * 40))
    return session


@needs(DARWIN_KERNEL)
async def test_ela_runs_the_tests_and_reads_how_they_end(laid: Session) -> None:
    """In a copy, a temporary folder and a home of the check's, with the packages that were
    downloaded; and what one command leaves running is ended before the next."""
    fetched = laid.bench.places.fetched
    (fetched / "npm").mkdir()
    (fetched / "npm" / "left-pad").write_text("x", encoding="utf-8")
    commands = ("ls $TMPDIR/fetched/npm; pwd", "echo no >&2; exit 3", "kill -9 $$")
    closed = len(laid.kernel.closed)
    ran = await laid.port.try_out(laid.project, "c" * 40, commands)
    assert not isinstance(ran, ErrorMetadata), ran
    table = laid.bench.places.project / "check"
    assert [(one.command, one.passed, one.how) for one in ran] == [
        (commands[0], True, "exit 0"),
        (commands[1], False, "exit 3"),
        (commands[2], False, "ended by signal 9"),
    ]
    assert ran[0].said.split() == ["left-pad", str(table / "copy")] and ran[1].said == "no\n"
    assert len(laid.kernel.closed) == closed + len(commands) + 1
    assert Laid.asked == [(table / "copy", "c" * 40)] * len(commands)  # a new one for each


@needs(DARWIN_KERNEL)
async def test_tests_that_do_not_end_did_not_pass(
    laid: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "TESTS_SECONDS", 0.2)
    ran = await laid.port.try_out(laid.project, "c" * 40, ("sleep 30",))
    assert not isinstance(ran, ErrorMetadata)
    assert (ran[0].passed, ran[0].how) == (False, "not over after 0 seconds")


async def test_only_a_command_that_ended_with_zero_passed(
    laid: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whatever else happened to it is a no, in words a person reads."""
    ends = {
        "exit 0": Ran(Ending.EXITED, code=0),
        "exit 1": Ran(Ending.EXITED, code=1),
        "ended by signal 11": Ran(Ending.SIGNALLED, signal=11),
        "not over after 1800 seconds": Ran(Ending.TIMED_OUT),
        "it did not start": Ran(Ending.NOT_STARTED),
        "stopped": Ran(Ending.STOPPED, code=0),
        "stopped: it held 9 GB": Ran(Ending.STOPPED, code=0, failure="it held 9 GB"),
    }

    async def ended(self: Workshop, argv: tuple[str, ...], stop: Any, **how: object) -> Ran:
        assert argv[:3] == ("/bin/zsh", "-f", "-c") and self.places.copy.parent.name == "check"
        return ends[argv[3]]

    monkeypatch.setattr(Workshop, "handle", ended)
    ran = await laid.port.try_out(laid.project, "c" * 40, tuple(ends))
    assert not isinstance(ran, ErrorMetadata), ran
    assert [one.how for one in ran] == list(ends)
    assert [one.passed for one in ran] == [True, *[False] * 6]


async def test_what_keeps_the_tests_from_being_run(
    laid: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refused(*commands: str) -> str:
        said = await laid.port.try_out(laid.project, "c" * 40, commands)
        assert isinstance(said, ErrorMetadata), said
        return said.code

    (laid.bench.places.fetched / "x").touch()
    with monkeypatch.context() as patch:
        patch.setattr(Laid, "answer", Taken(None, "no room"))
        assert await refused("true") == COPY_NOT_MADE
    with monkeypatch.context() as patch:
        patch.setattr(laid.kernel, "wrong", {str(laid.bench.home / ".ssh")})
        assert await refused("true") == FENCE_NOT_HELD

    async def cannot(self: Workshop, argv: object, stop: Any, **how: object) -> Ran:
        return Ran(Ending.EXITED, code=1)

    async def stops(self: Workshop, argv: object, stop: Any, **how: object) -> Ran:
        stop.raise_()
        return Ran(Ending.EXITED, code=0)

    async def leaves(self: Workshop, argv: object, stop: Any, **how: object) -> Ran:
        laid.kernel.closes = False
        return Ran(Ending.EXITED, code=0)

    for handle, expected in (
        (cannot, COPY_NOT_MADE),
        (stops, SESSION_STOPPED),
        (leaves, NOT_CLOSED),
    ):
        monkeypatch.setattr(Workshop, "handle", handle)
        assert await refused("true") == expected


# --- the pictures of a stage -------------------------------------------------------------------


async def test_the_pictures_are_taken_when_nobody_is_left_and_nobody_is_left_after(
    laid: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What a session left running could be on the port, or write in the way: it ends first."""
    gave = Pictured((), ("a.html: it is not a file of the work",))
    asked: list[object] = []

    async def taken(
        shop: Workshop,
        copies: object,
        commit: str,
        looks: object,
        serves: object,
        stop: Any,
        **how: Any,
    ) -> Pictured:
        asked.append((shop is laid.bench.shop, commit, looks, serves, len(laid.kernel.closed)))
        (shop.places.fetched / "left-pad").touch()
        await how["give"](shop)
        return gave

    handed: list[tuple[str, ...]] = []

    async def handle(self: Workshop, argv: tuple[str, ...], stop: Any, **how: object) -> Ran:
        handed.append(argv)
        return Ran(Ending.EXITED, code=0)

    monkeypatch.setattr(module, "taken", taken)
    monkeypatch.setattr(Workshop, "handle", handle)
    closed = len(laid.kernel.closed)
    said = await laid.port.take_pictures(laid.project, "c" * 40, ("a.html",), "npm start")
    assert said == gave
    assert asked == [(True, "c" * 40, ("a.html",), "npm start", closed + 1)]
    assert len(laid.kernel.closed) == closed + 2
    assert handed[0][:2] == ("/bin/cp", "-R"), "the packages, as the tests of a check have them"


async def test_what_keeps_the_pictures_from_being_taken(
    laid: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refused() -> str:
        said = await laid.port.take_pictures(laid.project, "c" * 40, ("a.html",), None)
        assert isinstance(said, ErrorMetadata), said
        return said.code

    async def none(*what: object, **how: object) -> Pictured:
        raise AssertionError("somebody was still alive")

    monkeypatch.setattr(module, "taken", none)
    laid.kernel.closes = False
    assert await refused() == NOT_CLOSED
    laid.kernel.closes = True

    async def stops(shop: object, copies: object, *what: Any, **how: object) -> Pictured:
        what[-1].raise_()
        return Pictured((), ("a.html: the browser stopped",))

    monkeypatch.setattr(module, "taken", stops)
    assert await refused() == SESSION_STOPPED, "what a stop leaves is no fact of the work"

    async def no(*what: object, **how: object) -> Pictured:
        raise Refused(FENCE_NOT_HELD, "the fence did not hold")

    monkeypatch.setattr(module, "taken", no)
    assert await refused() == FENCE_NOT_HELD


async def test_a_picture_is_found_by_what_it_is(session: Session) -> None:
    content = b"\x89PNG\r\n\x1a\n" + b"x" * 40
    digest = hashlib.sha256(content).hexdigest()
    pictures = session.bench.places.pictures
    pictures.mkdir(exist_ok=True)
    (pictures / f"{digest}.png").write_bytes(content)
    assert await session.port.picture(session.project, digest) == content
    assert await session.port.picture(session.project, "d" * 64) is None


async def test_a_stage_that_is_seen_is_done_with_where_one_looks_and_its_server_ends(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """And where one looks is only of a leg that is done."""
    shown, over = Shown(("/",), "npm start"), []

    async def shows(self: Hands, looks: object, stop: object) -> Shown:
        return shown

    async def none_left(self: Hands, stop: object) -> str:
        return ""

    async def ended(self: Hands) -> None:
        over.append(self)

    monkeypatch.setattr(Hands, "shows", shows)
    monkeypatch.setattr(Hands, "uncommitted", none_left)
    monkeypatch.setattr(Hands, "over", ended)

    async def says_done() -> None:
        await session.claude.use("done", {"did": "I wrote it.", "look": ["/"]})

    session.claude.says = [init(), says_done, result()]
    end = await session.work(pages=("the page",))
    assert (end.done, end.looks, end.serves) == (True, ("/",), "npm start") and len(over) == 1

    async def and_asks() -> None:
        await says_done()
        await session.claude.use("ask", ASKING)

    session.claude.says = [init(), and_asks, result()]
    end = await session.work(pages=("the page",))
    assert (end.done, end.looks, end.serves) == (False, (), None) and len(over) == 2


async def test_what_came_with_a_work_is_asked_of_git(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = WorkSeen({"ela/GOAL.md": b"x"}, (), (), ("a.txt",))

    class Reads(FalseCopies):
        async def inspect(self, commit: str, stop: Any) -> WorkSeen:
            self.asked.append(commit)
            return seen

        async def changed(
            self, commit: str | None, stop: Any, *, whole: bool
        ) -> tuple[FileDiff, ...]:
            raise Refused(WORK_REFUSED, f"{commit} {whole}")

    monkeypatch.setattr(module, "Copies", Reads)
    monkeypatch.setattr(Reads, "asked", asked := [])
    assert await session.port.inspect(session.project, "c" * 40) == seen
    assert asked == ["c" * 40]
    refused = await session.port.diff(session.project, whole=True)
    assert refused == ErrorMetadata(code=WORK_REFUSED, message="None True")


async def test_the_records_of_a_project_go(session: Session) -> None:
    folder = session.bench.places.configuration / "projects" / f"-x-{session.bench.identity}-void"
    folder.mkdir(parents=True)
    (folder / "s-1.jsonl").touch()
    assert await session.port.forget(session.project) == 1
    assert not folder.exists()


async def test_a_stop_reaches_everything_ela_does_for_a_project_and_waits_for_all_of_it(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two gestures of one project at once: before, the second hid the first from the stop."""
    begun: list[str] = []
    go_on = asyncio.Event()

    async def slowly(self: Workshop, fence: object) -> str | None:
        begun.append("one")
        await go_on.wait()
        return None

    monkeypatch.setattr(Workshop, "stand_in_answers", slowly)
    both = [asyncio.ensure_future(session.port.models(NO_PROJECT)) for _ in range(2)]
    await until(lambda: len(begun) == 2, "the two gestures")
    assert len(session.port._stops[NO_PROJECT]) == 2
    stopping = asyncio.ensure_future(session.port.stop(NO_PROJECT))
    await until(
        lambda: all(one.is_raised() for one in session.port._stops[NO_PROJECT]), "the two stops"
    )
    assert not stopping.done()
    go_on.set()
    async with asyncio.timeout(WAITED_SECONDS):
        assert await stopping is True
        said = await asyncio.gather(*both)
    assert [isinstance(one, ErrorMetadata) and one.code for one in said] == [SESSION_STOPPED] * 2
    assert session.port._stops == {}


async def test_a_wait_ends_by_itself_or_at_the_stop_of_its_project(session: Session) -> None:
    """What a leg of GitHub does between two looks: the user's stop is heard there too."""
    port, project = session.port, session.project
    assert await port.wait(project, 0.001) is None and port._stops == {}
    waiting = asyncio.ensure_future(port.wait(project, 3600))
    await until(lambda: project in port._stops, "the wait")
    async with asyncio.timeout(WAITED_SECONDS):
        assert await port.stop(project) is True
        said = await waiting
    assert isinstance(said, ErrorMetadata) and said.code == SESSION_STOPPED
    assert port._stops == {}


async def test_what_is_alive_of_a_project_and_when_the_login_was_are_read_and_not_remembered(
    session: Session,
) -> None:
    assert await session.port.running(session.project) is False
    session.kernel.alive = {session.bench.shop.mark(FenceKind.HANDS)}
    assert await session.port.running(session.project) is True
    written = datetime(2026, 12, 26, 9, tzinfo=UTC)
    login = session.bench.places.configuration / LOGIN_FILE
    os.utime(login, (written.timestamp(), written.timestamp()))
    assert await session.port.login_at() == written
    login.unlink()
    assert await session.port.login_at() is None


async def test_where_there_is_no_fence_nothing_is_alive_and_there_is_no_login() -> None:
    port = NoProjects("no fence")
    assert await port.running(ProjectId(UUID(int=7))) is False
    assert await port.login_at() is None
