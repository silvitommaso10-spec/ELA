"""The binary of Claude Code the lock names, in the head's fence, with the model played by the test
(M14.7, ADR 0083 §7 and §8). **No session of anybody runs here**: the login is false from end to
end, and the provider is this process."""

from __future__ import annotations

import asyncio
import json
import os
import pty
import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from ela.domain import ProjectId, QuestionCause
from ela.infrastructure.machine.agent import bundled_binary
from ela.infrastructure.machine.fences import kernel
from ela.infrastructure.machine.fences import workshop as workshop_module
from ela.infrastructure.machine.fences.login import LoginEnd, Outcome, log_in
from ela.infrastructure.machine.fences.session import FencedProjectSession
from ela.ports import (
    FENCE_NOT_HELD,
    LIMITS_REACHED,
    LOGIN_EXPIRED,
    MODEL_GONE,
    NOT_ON_SUBSCRIPTION,
    SESSION_STOPPED,
    AskedQuestion,
    LegEnd,
    ProjectLeg,
    TakenWork,
)
from tests.infrastructure.machine.fences.false_claude import FalseClaude, says, used_up, uses
from tests.infrastructure.machine.fences.false_sites import (
    Authority,
    FalseSites,
    authority,
    false_sites,
)
from tests.infrastructure.machine.fences.on_the_kernel import Bench, real_bench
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

    async def work(self, prompt: str = "begin", *, resume: str | None = None) -> LegEnd:
        leg = ProjectLeg(self.project, prompt, "You build a page.", MODEL, resume)
        return await self.port.work(leg)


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
    monkeypatch.setenv("ANTHROPIC_API_KEY", "FALSE-key-of-whoever-runs-ela")
    session.claude.turns = [
        uses(
            ("write", {"path": "page.html", "text": "<p>one</p>\n"}),
            ("run", {"command": "git add -A && git commit -qm one && echo kept"}),
        ),
        uses(("read", {}), ("ask", {**ASKING, "cause": "curiosity"})),
        uses(("ask", ASKING)),
        says("green it is"),
    ]
    assert await session.port.open(session.project, None) is None
    first = await session.work("make a page")
    assert first.error is None, first.error
    assert first.closed is True
    question = AskedQuestion(QuestionCause.OUTSIDE_NEEDED, "Which colour?", ("red", "green"))
    assert first.questions == (question,)
    assert first.session_id is not None and first.declared_cost is not None
    assert len(session.claude.messages) == 3  # the turn stopped at the question
    taken = await session.port.take_out(session.project)
    assert isinstance(taken, TakenWork)

    second = await session.work("green", resume=first.session_id)
    assert (second.error, second.text, second.questions) == (None, "green it is", ())
    assert second.session_id == first.session_id
    _, last = session.claude.messages[-1]
    assert "make a page" in json.dumps(last["messages"])
    assert "'curiosity' is not one of" in told(session)  # and it asked again, rightly

    asked = session.claude.messages[0][0]
    assert "x-api-key" not in {name.lower() for name in asked.headers}
    assert "FALSE-access-of-a-test" in asked.headers["Authorization"]
    named = {one["name"].removeprefix("mcp__ela__") for one in last["tools"]}
    # The placeholder is Claude Code's own, does nothing, and is not a tool a session can use.
    assert named - {"DeferredToolPlaceholder"} == {
        "read",
        "write",
        "edit",
        "search",
        "run",
        "fetch",
        "ask",
    }
    for private in ("FALSE-key", os.getcwd(), os.path.expanduser("~")):
        assert private not in told(session), private


async def test_what_claude_code_tells_the_model_by_itself(session: Session) -> None:
    """Two things ELA does not write and cannot take out, measured on 2026-12-25: the address of
    the account, that the provider has already, and the folder the session starts in — the empty
    one of ELA, with the id of the project in it. They are in ADR 0083 §7, and if this goes red the
    page of the yes has to be read again."""
    assert (await session.work()).error is None
    ((_, body),) = session.claude.messages
    text = json.dumps(body)
    assert "The user's email address is false@example.invalid" in text
    assert text.count(str(session.bench.home)) == text.count(str(session.bench.places.void)) > 0


async def test_a_window_that_is_used_up_says_when_it_comes_back(session: Session) -> None:
    session.claude.turns = [used_up()]
    end = await session.work()
    assert end.error is not None and end.error.code == LIMITS_REACHED
    assert end.returns_at is not None
    left = end.returns_at - datetime.now(UTC)
    assert timedelta(minutes=55) < left <= timedelta(hours=1)
    assert end.session_id is not None  # and the session can go on from there


async def test_stopping_ends_the_session_and_what_it_was_running(session: Session) -> None:
    session.claude.turns = [
        uses(("run", {"command": "echo here > ../scratch/begun; sleep 60"})),
        says("it must not come to this"),
    ]
    going = asyncio.ensure_future(session.work())
    begun = session.bench.places.scratch / "begun"
    while not begun.exists():
        assert not going.done(), going.result()
        await asyncio.sleep(0.02)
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
    "an account with no plan": (no_plan, NOT_ON_SUBSCRIPTION),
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
    end = await session.port.work(leg)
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
        while not (b"Paste code" in shown and ADDRESS.search(shown)) and not going.done():
            await asyncio.sleep(0.02)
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


async def test_and_without_the_stand_in_it_is_lost(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The red of decision 66, and what the user saw on 2026-12-25: a login that is done and not
    kept. If this goes green, Claude Code changed: the stand-in may not be needed any more."""
    whole = workshop_module.Workshop.head_environment

    def without(self: workshop_module.Workshop, *arguments: object) -> dict[str, str]:
        made = whole(self, *arguments)  # type: ignore[arg-type]
        return {**made, "PATH": "/usr/bin:/bin"}

    monkeypatch.setattr(workshop_module.Workshop, "head_environment", without)
    session.bench.login("{}")
    end, _ = await by_hand(session)
    assert end.outcome is Outcome.NOT_KEPT, end
    assert "Couldn't save your login" in " ".join(end.said)
