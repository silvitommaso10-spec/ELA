"""What ELA decides around a session (M14.7, ADR 0083 §7), with a Claude Code that says what the
test wrote and a kernel that answers from a table: **what it is told, and only after what**. The
real binary in its real fence is in ``test_a_session_in_its_fences.py``."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from claude_agent_sdk import AssistantMessage, RateLimitEvent, ResultMessage, SystemMessage
from claude_agent_sdk.types import RateLimitInfo

from ela.domain import ErrorMetadata, ProjectId, QuestionCause
from ela.infrastructure.machine.fences import session as module
from ela.infrastructure.machine.fences import workshop as workshop_module
from ela.infrastructure.machine.fences.copies import Taken
from ela.infrastructure.machine.fences.legs import QUESTIONS_MOST
from ela.infrastructure.machine.fences.session import (
    NOT_RECORDED,
    RECORDED,
    FencedProjectSession,
    NoProjects,
)
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.ports import (
    COPY_NOT_MADE,
    FENCE_NOT_HELD,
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
    SESSION_STOPPED,
    WORK_REWRITTEN,
    AskedQuestion,
    LegEnd,
    ProjectLeg,
    ProjectSession,
    TakenWork,
)
from tests.infrastructure.machine.fences.support import (
    Bench,
    ScriptedKernel,
    a_git,
    bench,
    no_fence,
    script,
    until,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)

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

    async def goes_on(self) -> bool:
        """What the hook answers once the question was asked."""
        ((matcher,),) = self.options.hooks.values()
        assert matcher.matcher == "mcp__ela__ask"
        return bool((await matcher.hooks[0]({}, None, None))["continue_"])


@asynccontextmanager
async def no_way_out(hosts: object) -> AsyncIterator[SimpleNamespace]:
    yield SimpleNamespace(port=9, url="http://127.0.0.1:9")


class Session:
    def __init__(self, made: Bench, kernel: ScriptedKernel, claude: Claude) -> None:
        self.bench, self.kernel, self.claude = made, kernel, claude
        self.project = ProjectId(UUID(made.identity))
        projects = made.places.project.parent
        self.port = FencedProjectSession(projects, lambda _: made.shop, {}, leave=no_way_out)
        self.asked: list[tuple[str, AskedQuestion]] = []
        made.places.copied.parent.mkdir(parents=True, exist_ok=True)
        made.places.copied.touch()  # most of these work in a copy nobody made

    async def keep(self, session: str, one: AskedQuestion) -> None:
        self.asked.append((session, one))

    async def work(self, *, resume: str | None = None, model: str = "opus") -> LegEnd:
        leg = ProjectLeg(self.project, "begin", "Build it.", model, resume)
        return await self.port.work(leg, self.keep)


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
    monkeypatch.setattr(module, "NAMED_SECONDS", 0.01)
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

    end = await port.work(ProjectLeg(project, "begin", "Build it.", "opus"), keep)
    marked = await port.mark_checked(project, "c" * 40)
    opened, out = await port.open(project, None), await port.take_out(project)
    for error in (opened, out, marked, end.error):
        assert error == ErrorMetadata(code=NO_FENCE, message="no kernel to ask")
    assert (end.session_id, asked, end.closed) == (None, [], True)
    assert await port.stop(project) and await port.sweep() == 0


async def test_a_stop_before_the_first_word_leaves_it_unsaid(session: Session) -> None:
    def stopped() -> None:
        session.port._stops[session.project].raise_()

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
    while not session.port._stops[session.project].is_raised():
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
        session.port._stops[session.project].raise_()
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
    async with asyncio.timeout(5):
        assert await session.port.stop(session.project) is True


async def test_what_is_still_alive_after_a_leg_is_said(session: Session) -> None:
    session.claude.on_connect = lambda: setattr(session.kernel, "closes", False)
    end = await session.work()
    assert (code(end), end.closed, end.session_id) == (NOT_CLOSED, False, "s-1")


class FalseCopies:
    answer = Taken(None, "the bundle is not one")
    asked: list[object] = []

    def __init__(self, shop: object) -> None: ...

    async def open(self, source: Path | None, stop: Any) -> Taken:
        self.asked.append(source)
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
    for wrong in (opened, out):
        assert not isinstance(wrong, TakenWork) and wrong is not None
        assert (wrong.code, wrong.message) == (COPY_NOT_MADE, "the bundle is not one")
    monkeypatch.setattr(FalseCopies, "answer", Taken("c" * 40))
    assert await session.port.open(session.project, None) is None
    assert await session.port.take_out(session.project) == TakenWork("c" * 40)
    assert asked == [Path("/a/source"), "out", None, "out"]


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
        await arguments[-1].stopped()
        heard.append(arguments[-1].is_raised())
        return Taken(None, "git fetch ended stopped None: ")

    monkeypatch.setattr(module, "Copies", FalseCopies)
    monkeypatch.setattr(FalseCopies, gesture, until_stopped)
    given = {"open": (None,), "take_out": (), "mark_checked": ("c" * 40,)}[gesture]
    going = asyncio.ensure_future(getattr(session.port, gesture)(session.project, *given))
    await until(begun.is_set, "the gesture")
    async with asyncio.timeout(5):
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
    assert said is not None and said.code == SESSION_STOPPED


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
    wrong = await session.port.open(session.project, 'relative/"quoted"')
    assert wrong is not None and wrong.code == COPY_NOT_MADE


async def test_no_copy_is_made_where_the_folders_are_not_ela_s(session: Session) -> None:
    a_link_in_the_way(session)
    wrong = await session.port.open(session.project, None)
    assert wrong is not None and wrong.code == FENCE_NOT_HELD


async def test_a_sweep_ends_what_a_crash_left_of_every_project(session: Session) -> None:
    (session.bench.places.project.parent / "not-a-project").mkdir()
    (session.bench.places.project.parent / uuid4().hex).mkdir()
    assert await session.port.sweep() == 0
    assert len(session.kernel.closed) == 2
    session.kernel.closes = False
    assert await session.port.sweep() == 2
    nowhere = session.bench.home / "nowhere"
    assert await FencedProjectSession(nowhere, lambda _: session.bench.shop, {}).sweep() == 0
