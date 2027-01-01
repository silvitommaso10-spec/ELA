"""The binary of Claude Code the lock names, in the head's fence, with the model played by the test
(M14.7, ADR 0083 §7 and §8). **No session of anybody runs here**: the login is false from end to
end, and the provider is this process."""

from __future__ import annotations

import asyncio
import json
import os
import pty
import re
import threading
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from ela.domain import (
    ErrorMetadata,
    LegTrade,
    ProjectId,
    Question,
    QuestionCause,
    QuestionId,
)
from ela.executive import words
from ela.executive.moves import Leg
from ela.infrastructure.machine.agent import bundled_binary
from ela.infrastructure.machine.fences import kernel
from ela.infrastructure.machine.fences import workshop as workshop_module
from ela.infrastructure.machine.fences.login import (
    LoginEnd,
    LogoutOutcome,
    Outcome,
    is_kept,
    log_in,
    log_out,
)
from ela.infrastructure.machine.fences.session import FencedProjectSession
from ela.infrastructure.machine.fences.way_out import WayOut
from ela.ports import (
    FENCE_NOT_HELD,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    PLAN_UNKNOWN,
    RECORD_GONE,
    SESSION_STOPPED,
    AskedQuestion,
    LegEnd,
    ProjectLeg,
    ShortAnswer,
    TakenWork,
    Verdict,
)
from tests.awaited import CEILING
from tests.infrastructure.machine.fences.false_claude import (
    FalseClaude,
    beyond_the_plan,
    on_the_plan,
    says,
    used_up,
    uses,
)
from tests.infrastructure.machine.fences.false_sites import (
    Authority,
    FalseSites,
    authority,
    false_sites,
)
from tests.infrastructure.machine.fences.on_the_kernel import Bench, real_bench
from tests.infrastructure.machine.fences.support import WAITED_SECONDS, beside, until
from tests.machines import CLAUDE_CODE, DARWIN_KERNEL, needs

pytestmark = [needs(DARWIN_KERNEL), needs(CLAUDE_CODE)]

MODEL = "sonnet"
ASKING = {
    "cause": "outside_needed",
    "question": "Which colour?",
    "choices": ["red", "green"],
}


@pytest.fixture(scope="module")
def trusted(tmp_path_factory: pytest.TempPathFactory) -> Authority:
    names = tuple(FalseClaude().sites())
    return authority(tmp_path_factory.mktemp("authority").resolve(), names)


class Session:
    """A project with a false login, its session, and the provider behind it."""

    def __init__(self, bench: Bench, claude: FalseClaude, sites: FalseSites) -> None:
        self.bench, self.claude, self.sites = bench, claude, sites
        self.project = ProjectId(uuid4())
        projects = bench.places.project.parent
        self.port = FencedProjectSession(projects, lambda _: bench.shop, {}, leave=sites.leave)
        self.asked: list[AskedQuestion] = []
        self.kept: list[str] = []
        self.names: list[str] = []
        self.there = threading.Event()
        """It has said its name, or has asked what its test waits for."""

    async def keep(self, session: str, one: AskedQuestion) -> None:
        self.kept.append(session)
        self.asked.append(one)

    async def named(self, session: str) -> None:
        self.names.append(session)
        self.there.set()

    async def work(
        self, prompt: str = "begin", *, resume: str | None = None, **more: Any
    ) -> LegEnd:
        leg = ProjectLeg(self.project, prompt, "You build a page.", MODEL, resume, **more)
        self.bench.places.copied.touch()  # but for two, these work in a copy that is empty
        async with asyncio.timeout(WAITED_SECONDS):  # the binary is the real one: it may hang
            return await self.port.work(leg, self.keep, self.named)


@pytest.fixture
def session(
    tmp_path: Path, tools: Path, trusted: Authority, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Session]:
    # A leg looks twice for what is left, for half a second of silence each time: that the silence
    # is long enough is proved in ``test_kernel.py``, and here it would be half of what this costs.
    monkeypatch.setattr(kernel, "QUIET_ROUNDS", 3)
    binary = bundled_binary()
    assert binary is not None
    claude = FalseClaude()
    with false_sites(trusted, claude.sites()) as sites:
        bench = real_bench(tmp_path, tools, claude=binary, certificates=trusted.trusted)
        assert bench.shop.prepare() is None
        bench.login()
        yield Session(bench, claude, sites)


def told(session: Session) -> str:
    """Everything the provider was told, as it arrived."""
    return "\n".join(asked.body.decode() for asked, _ in session.claude.messages)


async def test_a_session_works_asks_goes_away_and_goes_on_from_the_answer(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a login that has run out: Claude Code renews it, once, keeps the new one, and the leg
    after goes with that — the green of decision 66 on the renewal."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "FALSE-key-of-whoever-runs-ela")
    kept = session.bench.login(expires=1)
    session.claude.turns = [
        uses(
            ("write", {"path": "page.html", "text": "<p>one</p>\n"}),
            ("run", {"command": "git add -A && git commit -qm one && echo kept"}),
        ),
        uses(("read", {}), ("ask", {**ASKING, "cause": "curiosity"})),
        uses(("ask", ASKING)),
        {**says("green it is"), "headers": on_the_plan(five_hour=0.02, seven_day=0.07)},
    ]
    assert isinstance(await session.port.open(session.project, None), TakenWork)
    first = await session.work("make a page")
    assert first.error is None, first.error
    assert first.closed is True
    question = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "Which colour?", ("red", "green"))
    assert session.asked == [question] and session.kept == [first.session_id]
    assert first.session_id is not None and first.declared_cost is not None
    assert len(session.claude.messages) == 3  # the turn stopped at the question
    taken = await session.port.take_out(session.project)
    assert isinstance(taken, TakenWork)

    second = await session.work("green", resume=first.session_id)
    assert (second.error, second.text, session.asked) == (None, "green it is", [question])
    assert second.session_id == first.session_id
    # Where the plan stands, read from the program that will say it (decision 127); and the cost is
    # of the whole session, that goes on: who sums the legs counts it twice (decision 128).
    assert {one.name: one.used for one in second.windows} == {"five_hour": 0.02, "seven_day": 0.07}
    assert float(str(second.declared_cost)) > float(first.declared_cost)
    _, last = session.claude.messages[-1]
    assert "make a page" in json.dumps(last["messages"])
    assert "'curiosity' is not one of" in told(session)  # and it asked again, rightly

    asked = session.claude.messages[0][0]
    assert "x-api-key" not in {name.lower() for name in asked.headers}
    renewed = json.loads(kept.read_text(encoding="utf-8"))["claudeAiOauth"]["accessToken"]
    assert renewed != "FALSE-access-of-a-test"
    (asked_again,) = session.claude.renewed
    assert "FALSE-renewal-of-a-test" in asked_again
    for one, _ in session.claude.messages:
        assert one.headers["Authorization"] == f"Bearer {renewed}"
    named = {one["name"].removeprefix("mcp__ela__") for one in last["tools"]}
    # The placeholder is Claude Code's own, does nothing, and is not a tool a session can use.
    assert named - {"DeferredToolPlaceholder"} == {
        "read",
        "write",
        "edit",
        "search",
        "run",
        "start",
        "fetch",
        "ask",
        "chose",
        "done",
    }
    for private in ("FALSE-key", os.getcwd(), os.path.expanduser("~")):
        assert private not in told(session), private


STAGE = {
    "title": "The page",
    "does": "It writes the page.",
    "criterion": "The page says one.",
    "tests": "grep -q one page.html && test ! -e left",
}


async def test_one_question_is_answered_with_no_tool_and_nothing_of_it_stays(
    session: Session,
) -> None:
    """Who judges whether the bell rings: the provider hears the card, Claude Code offers it no tool
    of its own, and what it wrote of it is deleted when it is over."""
    session.claude.aside = "NOW - it stands still"
    async with asyncio.timeout(WAITED_SECONDS):
        said = await session.port.ask(MODEL, "You decide.", "the card of the bell")
    assert isinstance(said, ShortAnswer), said
    assert said.text == "NOW - it stands still" and said.declared_cost is not None
    ((_, heard),) = session.claude.asides  # one call, and it has no tool
    assert "the card of the bell" in json.dumps(heard) and session.claude.messages == []
    # Before it was deleted there was something to delete: a leg leaves its record.
    await session.work()
    records = session.bench.places.configuration / "projects"
    assert len(list(records.rglob("*.jsonl"))) == 1


async def test_a_project_is_proposed_worked_checked_and_forgotten(session: Session) -> None:
    """The three trades one after the other. **Each turn ends with what it hands over**: the
    provider is asked once more for each, and the word it would have said next is never asked for.
    And the records Claude Code keeps have the name of the project in theirs."""
    port, project = session.port, session.project
    offered = await port.models(project)
    assert not isinstance(offered, ErrorMetadata), offered
    assert len(offered) > 1 and len([one for one in offered if one.first]) == 1
    assert session.claude.messages == []  # and not a word was said
    assert isinstance(await port.open(project, None), TakenWork)
    never = says("nobody asked for this")
    session.claude.turns = [uses(("propose", {"goal": "A page.", "stages": [STAGE]})), never]
    planned = await session.work("a page", trade=LegTrade.PLAN)
    assert planned.plan is not None and planned.plan.stages[0].tests == STAGE["tests"], planned
    assert session.names == [planned.session_id] and len(session.claude.messages) == 1
    wrote = await port.write(project, {"GOAL.md": b"A page.\n"}, "The goal")
    assert isinstance(wrote, TakenWork), wrote

    session.claude.turns = [
        uses(("write", {"path": "page.html", "text": "<p>one</p>\n"}), ("done", {"did": "Early."})),
        uses(
            ("run", {"command": "git add -A && git commit -qm one && echo > ../scratch/left"}),
            ("chose", {"what": "A paragraph", "why": "It is enough."}),
        ),
        uses(("done", {"did": "I wrote the page.", "look": ["page.html"]})),
        never,
    ]
    worked = await session.work("the page", pages=("the page",))
    assert (worked.done, worked.text, worked.error) == (True, "I wrote the page.", None)
    assert (worked.looks, worked.serves) == (("page.html",), None)
    assert [one.what for one in worked.choices] == ["A paragraph"]
    assert len(session.claude.messages) == 1 + 3
    assert "not done yet" in told(session) and "?? page.html" in told(session)
    taken = await port.take_out(project)
    assert isinstance(taken, TakenWork), taken

    ran = await port.try_out(project, taken.commit, (STAGE["tests"], "grep two page.html"))
    assert not isinstance(ran, ErrorMetadata), ran
    assert [(one.passed, one.how) for one in ran] == [(True, "exit 0"), (False, "exit 1")]
    session.claude.turns = [
        uses(("search", {"pattern": "one"})),
        uses(("verdict", {"passed": True, "why": "page.html says one."})),
        never,
    ]
    judged = await session.work("judge", trade=LegTrade.CHECK, commit=taken.commit)
    assert judged.verdict == Verdict(True, "page.html says one."), judged
    assert "page.html:1:<p>one</p>" in told(session) and len(session.claude.messages) == 4 + 2
    assert await port.mark_checked(project, taken.commit) is None
    said = await port.diff(project, whole=True)
    assert not isinstance(said, ErrorMetadata)
    assert [one.path for one in said] == ["GOAL.md", "page.html"]

    records = session.bench.places.configuration
    of_the_sessions = [one for one in records.rglob("*") if _names_any(one, session.names)]
    assert len(set(session.names)) == 3 and of_the_sessions
    assert await port.forget(project) > 0
    assert not [one for one in records.rglob("*") if _names_any(one, session.names)]
    assert (records / ".credentials.json").is_file()


def _names_any(path: Path, sessions: list[str]) -> bool:
    return any(session in path.name for session in sessions)


async def test_two_sessions_that_find_the_login_run_out_renew_it_once(
    session: Session, trusted: Authority
) -> None:
    """The login is one for every project, and a renewal token is good once: two that gave back the
    same would leave a login that is dead. The second waits for the first and reads what it wrote —
    it is Claude Code that does it, and so it is asked again of every version (decision 96: eighty
    rounds out of eighty, on 2026-12-26).

    **The two meet, however late one of them starts** (M9.12): who renews has its answer when the
    other is there too. A session says its name with the login it has found, and nobody has renewed
    it yet; or it asks for a renewal itself, and there are two. Until then the renewal took half a
    second, and a second session that began after it found a new login and proved nothing.

    **It rests on an order that was measured**: Claude Code 2.1.358 tries to renew before it says
    its name (2027-01-01, ``misure/login-ordine.log-ordine-3`` of the workshop of M9.12). A version
    with another order would leave this test weaker and still green: who changes the version
    measures the order again."""
    theirs = FalseClaude()
    with false_sites(trusted, theirs.sites()) as their_sites:
        other = Session(beside(session.bench), theirs, their_sites)
        assert other.bench.shop.prepare() is None
        both, whose = (session, other), ContextVar[Session]("whose")

        @asynccontextmanager
        async def leave(hosts: tuple[str, ...]) -> AsyncIterator[WayOut]:
            async with whose.get().sites.leave(hosts) as out:
                yield out

        shops = {one.project: one.bench.shop for one in both}
        projects = session.bench.places.project.parent
        port = FencedProjectSession(projects, shops.__getitem__, {}, leave=leave)
        alone: list[str] = []

        def until_there_is(one: Session, another: Session) -> Callable[[], None]:
            def waits() -> None:
                one.there.set()
                if not another.there.wait(CEILING):
                    alone.append(f"the other never came, within {CEILING:g} s: they did not meet")

            return waits

        async def works(one: Session) -> LegEnd:
            whose.set(one)
            return await one.work()

        session.bench.login(expires=1)
        for one, another in (both, both[::-1]):
            one.port, one.claude.turns = port, [says("done")]
            one.claude.while_renewing = until_there_is(one, another)
        ends = await asyncio.gather(*map(works, both))
    assert alone == []
    assert [(one.error, one.text) for one in ends] == [(None, "done")] * 2
    assert len(session.claude.renewed + theirs.renewed) == 1
    kept = json.loads((other.bench.places.configuration / ".credentials.json").read_text("utf-8"))
    for asked, _ in session.claude.messages + theirs.messages:
        bearer = f"Bearer {kept['claudeAiOauth']['accessToken']}"
        assert asked.headers["Authorization"] == bearer


async def test_what_claude_code_does_with_a_prompt_and_what_it_adds(session: Session) -> None:
    """**It adds two things** ELA does not write and cannot take out, measured on 2026-12-25: the
    address of the account, that the provider has already, and the folder the session starts in —
    the empty one of ELA, with the id of the project in it. They are in ADR 0083 §7, and if that
    goes red the page of the yes has to be read again.

    **It does nothing with the words.** A question comes back to the session as the first word of
    the next leg. In a prompt Claude Code opens the file an «@» names, for the model: with the login
    in it, that was the login, on 2026-12-25. And a «/» at the beginning was one of its commands.

    **The second leg is cut by the plan's window**, and says when it comes back and which session
    goes on from there: here and not in a leg of its own, which would cost the suite as much."""
    session.claude.turns = [says("done"), used_up()]
    places = session.bench.places
    kept = [places.configuration / ".credentials.json", *_marked(session)]
    first = await session.work("/cost")
    ((_, body),) = session.claude.messages
    sent = json.dumps(body)
    assert first.text == "done" and '"/cost"' in sent
    assert "The user's email address is false@example.invalid" in sent
    assert sent.count(str(session.bench.home)) == sent.count(str(places.void)) > 0
    before = len(session.claude.messages)
    question = " ".join(("Which colour?", *(f"@{one}" for one in kept), "@seen.txt"))
    asked = Question(
        id=QuestionId(uuid4()),
        created_at=datetime.now(UTC),
        project_id=session.project,
        session_id=str(first.session_id),
        model=MODEL,
        cause=QuestionCause.OUTSIDE_NEEDED,
        text=question,
        choices=(),
        answer="green",
        answered_at=datetime.now(UTC),
        answered_by="user",
    )
    second = await session.work(_told(asked), resume=first.session_id)
    assert second.error is not None and second.error.code == LIMITS_REACHED
    assert second.returns_at is not None and second.session_id == first.session_id
    assert timedelta(minutes=55) < second.returns_at - datetime.now(UTC) <= timedelta(hours=1)
    heard = "\n".join(json.dumps(body) for _, body in session.claude.messages[before:])
    assert question in heard and "The answer: green" in heard
    assert "FALSE-access-of-a-test" not in heard and "seen-in-" not in heard


def _told(asked: Question) -> str:
    """The answer as ELA tells it to the session that asked."""
    leg = Leg(LegTrade.WORK, MODEL, 1, answers=(asked,))
    return words.told(leg, phrase="a page", begins=False)


def _marked(session: Session) -> list[Path]:
    """A file with a word of its own in every folder the fence of Claude Code opens."""
    places = session.bench.places
    found = []
    for name, folder in (
        ("void", places.void),
        ("head", places.head),
        ("configuration", places.configuration),
    ):
        found.append(folder / "seen.txt")
        found[-1].write_text(f"seen-in-{name}", encoding="utf-8")
    return found


async def test_a_record_that_is_gone_is_said_and_nothing_is_written_beside(
    session: Session, capfd: pytest.CaptureFixture[str]
) -> None:
    """ELA's own terminal is not where Claude Code writes what went wrong."""
    gone = await session.work("go on", resume=str(uuid4()))
    assert gone.error is not None and gone.error.code == RECORD_GONE
    assert session.claude.messages == []
    assert capfd.readouterr() == ("", "")


async def test_a_plan_that_is_used_up_does_not_go_on_for_money(session: Session) -> None:
    """The one call that says so has been answered already; the next is not made."""
    write = uses(("run", {"command": "echo a > a"}))
    session.claude.turns = [{**write, "headers": beyond_the_plan()}, says("and on")]
    end = await session.work()
    assert end.error is not None and end.error.code == LIMITS_REACHED
    assert end.returns_at is not None and end.closed is True
    assert len(session.claude.messages) == 1


async def test_stopping_ends_the_session_and_what_it_was_running(session: Session) -> None:
    session.claude.turns = [
        uses(("run", {"command": "echo here > ../scratch/begun; sleep 60"})),
        says("it must not come to this"),
    ]
    going = asyncio.ensure_future(session.work())
    begun = session.bench.places.scratch / "begun"
    await until(lambda: begun.exists() or going.done(), "the command that waits")
    assert not going.done(), going.result()
    assert await session.port.stop(session.project) is True
    end = await going
    assert end.error is not None and end.error.code == SESSION_STOPPED
    assert end.closed is True
    assert len(session.claude.messages) == 1


def no_plan(session: Session) -> None:
    kept = json.loads(session.bench.login().read_text(encoding="utf-8"))
    kept["claudeAiOauth"]["subscriptionType"] = None
    session.bench.login(json.dumps(kept))
    session.claude.plan = None


def no_login(session: Session) -> None:
    session.bench.login("{}")


REFUSALS: dict[str, tuple[Callable[[Session], None], str]] = {
    "an account with no plan": (no_plan, PLAN_UNKNOWN),
    "no login": (no_login, LOGIN_EXPIRED),
}


@pytest.mark.parametrize("name", REFUSALS)
async def test_nothing_is_said_to_a_session_that_may_not_begin(session: Session, name: str) -> None:
    prepare, code = REFUSALS[name]
    prepare(session)
    end = await session.work()
    assert end.error is not None and end.error.code == code, end.error
    assert end.closed is True
    assert session.claude.messages == []


async def test_a_model_that_is_not_there_any_more_is_not_replaced(session: Session) -> None:
    leg = ProjectLeg(session.project, "begin", "x", "claude-of-yesterday")
    session.bench.places.copied.touch()
    end = await session.port.work(leg, session.keep, session.named)
    assert end.error is not None and end.error.code == MODEL_GONE
    assert session.claude.messages == []


async def test_a_fence_that_does_not_hold_starts_no_session(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def another(self: object, fence: object) -> str | None:
        return "the stand-in of security changed"

    monkeypatch.setattr(workshop_module.Workshop, "stand_in_answers", another)
    end = await session.work()
    assert end.error is not None and end.error.code == FENCE_NOT_HELD
    assert session.claude.messages == [] and session.sites.asked == []


ADDRESS = re.compile(rb"/oauth/authorize\?([A-Za-z0-9_-]+)")
"""The address Claude Code prints: what follows is the state the code comes back with."""


async def by_hand(session: Session) -> tuple[LoginEnd, bytes]:
    """The login as the user does it: the address is read, and a code is pasted."""
    theirs, ours = pty.openpty()
    shown = bytearray()
    async with session.sites.leave(()) as out:
        going = asyncio.ensure_future(
            log_in(
                session.bench.shop,
                out,
                keyboard=ours,
                show=shown.extend,
                interrupted=asyncio.Event(),
                seconds=20.0,
            )
        )
        await until(
            lambda: going.done() or (b"Paste code" in shown and ADDRESS.search(shown)),
            "the address and the question",
        )
        state = ADDRESS.search(shown)
        if state is not None:
            os.write(theirs, b"FALSE-code#" + state.group(1) + b"\r")
        end = await going
    os.close(theirs)
    os.close(ours)
    return end, bytes(shown)


async def test_the_login_is_kept_in_its_file(session: Session) -> None:
    """The green of decision 66: with the stand-in, Claude Code keeps the login in the file."""
    kept = session.bench.login("{}")
    end, _ = await by_hand(session)
    assert end.outcome is Outcome.KEPT, end
    written = json.loads(kept.read_text(encoding="utf-8"))["claudeAiOauth"]
    assert written["accessToken"].startswith("FALSE-access-")
    assert written["refreshToken"].startswith("FALSE-renewal-")
    assert kept.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("confirmed", [True, False])
async def test_a_logout_leaves_nothing_here_and_says_whether_the_provider_confirmed(
    session: Session, confirmed: bool
) -> None:
    """Decision 123, in the fence of the head: the login goes from its file either way, and only
    the provider can say that it holds nowhere any more."""
    kept = session.bench.login()
    session.claude.revokes = confirmed
    async with session.sites.leave(()) as out:
        ended = await log_out(session.bench.shop, out)
    expected = LogoutOutcome.CONFIRMED if confirmed else LogoutOutcome.NOT_CONFIRMED
    assert ended.outcome is expected, ended
    assert not is_kept(kept.parent)
    (asked,) = [one for one in session.sites.asked if one.path.endswith("/revoke")]
    assert b"FALSE-renewal-of-a-test" in asked.body


async def test_and_without_the_stand_in_it_is_lost(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The red of decision 66, and what the user saw on 2026-12-25: a login that is done and not
    kept; and one that has run out is not even renewed. If this goes green, Claude Code changed: the
    stand-in may not be needed any more."""
    whole = workshop_module.Workshop.head_environment

    def without(self: workshop_module.Workshop, *arguments: object) -> dict[str, str]:
        made = whole(self, *arguments)  # type: ignore[arg-type]
        return {**made, "PATH": "/usr/bin:/bin"}

    monkeypatch.setattr(workshop_module.Workshop, "head_environment", without)
    session.bench.login("{}")
    end, _ = await by_hand(session)
    assert end.outcome is Outcome.NOT_KEPT, end
    assert "Couldn't save your login" in " ".join(end.said)
    session.bench.login(expires=1)
    await session.work()
    assert session.claude.renewed == []  # it goes with the one that ran out
    ((asked, _),) = session.claude.messages
    assert asked.headers["Authorization"] == "Bearer FALSE-access-of-a-test"
