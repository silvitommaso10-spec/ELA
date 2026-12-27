"""What would leave for GitHub, and what does (M14.7, ADR 0085 §4-§8): the one reading the question
and the leg are both made of, over a git and a GitHub of the test's."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest

from ela.domain import (
    ELA_FIRST_COMMIT,
    CopyMade,
    ErrorMetadata,
    LegTrade,
    ProjectFact,
    PullRequestSet,
    RemoteChecked,
    RemoteSays,
    WorkPushed,
)
from ela.executive.moves import Leg
from ela.executive.remote import IN_PROGRESS, on_github
from ela.executive.sending import ProjectSender, not_there
from ela.ports import (
    BRANCH_MOVED,
    ELA_ITSELF,
    GITHUB_BUSY,
    GITHUB_REFUSED,
    NO_NETWORK,
    PROJECT_NOT_NOW,
    SENDING_CHANGED,
    SESSION_STOPPED,
    WORK_REFUSED,
    Agreed,
    RemotePull,
    RemoteRun,
    Sending,
    Starts,
    ToSend,
    Workflow,
)
from ela.testing.fakes import FakeClock, FakeCodeHost, FakeProjectSession
from tests.domain.projects import NOW, PROJECT
from tests.executive.told import AGREED, CLOSED, NAMED, commit, events, pulled, pushed, ran

BRANCH = f"ela/{PROJECT.id}"
OURS = f"refs/heads/{BRANCH}"
STOPPED = ErrorMetadata(code=SESSION_STOPPED, message="stopped")
CI = Workflow(".github/workflows/ci.yml", Starts.YES, Starts.YES)
BEFORE = (*AGREED, NAMED, *CLOSED)
SENT = (*BEFORE, *pushed(4, "a"))
OPEN = (*SENT, *pulled(5))


class Desk:
    def __init__(self, *facts: ProjectFact) -> None:
        self.facts = events(facts or BEFORE)
        self.host = FakeCodeHost(base=commit("0"))
        self.sessions = FakeProjectSession()
        self.clock = FakeClock(self.facts[-1].at)
        self.sender = ProjectSender(sessions=self.sessions, host=self.host, clock=self.clock)
        self.stopped: ErrorMetadata | None = None

    def there(self, letter: str) -> Desk:
        self.host.names[OURS] = commit(letter)
        return self

    async def look(self, move: Leg) -> Sending | ErrorMetadata:
        seen = await self.sender.look(PROJECT, move, self.facts)
        return seen if isinstance(seen, ErrorMetadata) else seen.sending

    async def do(self, move: Leg, said: Any = None) -> Any:
        yes = Agreed("me/page", BRANCH, said)
        return await self.sender.do(PROJECT, move, self.facts, yes, lambda: self.stopped)

    async def agreed(self, move: Leg) -> Any:
        """The gesture, with a yes to what it says now."""
        seen = await self.look(move)
        assert isinstance(seen, Sending), seen
        return await self.do(move, seen.bound())


def push(letter: str = "a") -> Leg:
    return Leg(LegTrade.PUSH, "opus", 1, commit=commit(letter), session=False)


def pull(letter: str = "a", **more: Any) -> Leg:
    return Leg(LegTrade.PULL_REQUEST, "opus", 1, commit=commit(letter), session=False, **more)


CHECKS = Leg(LegTrade.CHECKS, "opus", 1, commit=commit("a"), session=False)


def no(found: object, code: str, *words: str) -> None:
    assert isinstance(found, ErrorMetadata) and found.code == code, found
    for one in words:
        assert one in found.message, found.message


# Where it may go --------------------------------------------------------------------------------


async def test_a_repository_with_the_first_commit_of_ela_is_ela_s_own() -> None:
    desk = Desk()
    desk.host.known.add(ELA_FIRST_COMMIT)
    no(await desk.look(push()), ELA_ITSELF)


async def test_the_main_branch_is_never_the_one_ela_writes() -> None:
    desk = Desk()
    desk.host.default = BRANCH
    no(await desk.look(push()), GITHUB_REFUSED, "main branch")


@pytest.mark.parametrize("call", ["repository", "has", "heads", "pull"])
async def test_what_github_does_not_say_is_an_error_and_never_a_yes(call: str) -> None:
    desk, busy = Desk(), ErrorMetadata(code=GITHUB_BUSY, message="busy")
    desk.host.wrong[call] = busy
    assert await desk.look(push()) == busy
    assert await desk.do(push()) == busy and desk.host.did == []


@pytest.mark.parametrize(
    ("repository", "branch"),
    [("me/other", BRANCH), ("me/page", "main"), ("ME/PAGE", BRANCH)],
)
def test_a_step_that_names_another_place_is_not_the_leg(repository: str, branch: str) -> None:
    on = on_github(events(BEFORE), {})
    assert not_there(PROJECT.id, on, Agreed("me/page", BRANCH)) is None
    no(not_there(PROJECT.id, on, Agreed(repository, branch)), PROJECT_NOT_NOW)
    no(not_there(PROJECT.id, None, Agreed("me/page", BRANCH)), PROJECT_NOT_NOW)


# What the question says -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("what", "private", "says", "beyond"),
    [
        (ToSend(3), True, "sends 3 commits to the branch", None),
        (
            ToSend(4, yours=3, first="b" * 40, last="c" * 40),
            True,
            f"3 of them are yours, from before ELA began, and not on GitHub yet: from {'b' * 40} "
            f"to {'c' * 40}",
            "3 commits of yours from before ELA began leave with it",
        ),
        (
            ToSend(2, yours=1, first="b" * 40, last="b" * 40),
            True,
            f"1 of them is yours, from before ELA began, and not on GitHub yet: {'b' * 40}",
            "1 commit of yours from before ELA began leaves with it",
        ),
        (
            ToSend(1, yours=1, first="b" * 40, last="b" * 40),
            True,
            f"it is yours, from before ELA began, and not on GitHub yet: {'b' * 40}",
            "1 commit of yours from before ELA began leaves with it",
        ),
        (ToSend(1), False, "of the public repository me/page", "the repository is public"),
    ],
)
async def test_the_question_says_how_much_leaves_and_whose_it_is(
    what: ToSend, private: bool, says: str, beyond: str | None
) -> None:
    desk = Desk()
    desk.sessions.sends, desk.host.private = what, private
    found = await desk.look(push())
    assert isinstance(found, Sending) and says in found.does, found
    assert (found.beyond is None) == (beyond is None) and (beyond or "") in (found.beyond or "")
    assert desk.sessions.counted == [(commit("a"), (commit("0"),), None)]
    bound = found.bound()
    assert (bound["yours"], bound["first"], bound["private"]) == (what.yours, what.first, private)


async def test_the_shape_of_a_key_stops_it_and_the_commits_are_named_by_their_ids() -> None:
    desk = Desk()
    keys = tuple(f"{one:040x}" for one in range(7))
    desk.sessions.sends = ToSend(9, yours=8, first=keys[0], last=keys[6], keys=keys)
    found = await desk.look(push())
    no(found, GITHUB_REFUSED, "7 commits of yours carry the shape of a key", keys[4], "and more")
    assert isinstance(found, ErrorMetadata) and keys[5] not in found.message
    desk.sessions.sends = ToSend(1, yours=1, first=keys[0], last=keys[0], keys=keys[:1])
    no(await desk.look(push()), GITHUB_REFUSED, "1 commit of yours carries", keys[0])


async def test_a_repository_with_nothing_of_the_project_says_what_to_put_there(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk = Desk(CopyMade(commit=commit("d")), *BEFORE)
    desk.sessions.sends = ToSend(2, common=False, roots=("7" * 40, "8" * 40))
    no(await desk.look(push()), GITHUB_REFUSED, commit("d"), "main branch")
    desk.host.known.add("8" * 40)  # GitHub knows one of the commits it began from
    assert isinstance(await desk.look(push()), Sending)
    has, lost = desk.host.has, ErrorMetadata(code=NO_NETWORK, message="no network")

    async def only_the_first(name: str, one: str) -> bool | ErrorMetadata:
        return await has(name, one) if one == ELA_FIRST_COMMIT else lost

    monkeypatch.setattr(desk.host, "has", only_the_first)
    assert await desk.look(push()) == lost


async def test_a_commit_that_cannot_be_read_does_not_leave() -> None:
    desk, bad = Desk(), ErrorMetadata(code=WORK_REFUSED, message="too big")
    desk.sessions.sends = bad
    assert await desk.look(push()) == bad


# The push ---------------------------------------------------------------------------------------


async def test_the_branch_moves_from_where_ela_left_it_and_nothing_else_does() -> None:
    desk = Desk(*SENT).there("a")
    found = await desk.agreed(push("b"))
    assert isinstance(found, WorkPushed) and found.commit == commit("b")
    assert desk.host.did == [
        ("push", "me/page", BRANCH, commit("a"), commit("b"), f"PACK {commit('b')}")
    ]


@pytest.mark.parametrize("facts", [BEFORE, SENT])
async def test_a_branch_somebody_wrote_on_is_not_touched(facts: tuple[ProjectFact, ...]) -> None:
    desk = Desk(*facts).there("e")
    no(await desk.look(push("b")), BRANCH_MOVED)
    no(await desk.do(push("b")), BRANCH_MOVED)
    assert desk.host.did == []


async def test_what_is_there_already_is_not_sent_again() -> None:
    """A crash between the push and its fact."""
    desk = Desk().there("a")
    desk.sessions.sends = ToSend(0)
    seen = await desk.look(push())
    assert isinstance(seen, Sending) and "sends nothing" in seen.does
    assert isinstance(await desk.agreed(push()), WorkPushed) and desk.host.did == []


async def test_it_says_which_pull_request_is_open_and_when_the_key_is_over() -> None:
    desk = Desk()
    desk.host.key_until = NOW + timedelta(days=9)
    desk.host.pulls = [RemotePull(4, True, "t", commit("0"))]
    found = await desk.agreed(push())
    assert (found.pull_request, found.key_until) == (4, NOW + timedelta(days=9))
    desk = Desk()
    desk.host.pulls = [RemotePull(4, False, "t", commit("0"))]
    assert (await desk.agreed(push())).pull_request is None


async def test_a_stop_right_before_it_sends_nothing() -> None:
    desk = Desk()
    desk.stopped = STOPPED
    assert await desk.agreed(push()) == STOPPED and desk.host.did == []


@pytest.mark.parametrize("private", [True, False])
async def test_under_a_policy_only_what_a_policy_is_enough_for_leaves(private: bool) -> None:
    desk = Desk()
    desk.host.private = private
    found = await desk.do(push(), None)
    if private:
        assert isinstance(found, WorkPushed)
    else:
        no(found, SENDING_CHANGED)
        assert desk.host.did == []


async def test_a_yes_that_names_nothing_is_a_yes_to_nothing() -> None:
    desk = Desk()
    no(await desk.do(push(), {}), SENDING_CHANGED)
    no(await desk.do(push(), {"commit": commit("a")}), SENDING_CHANGED)
    assert desk.host.did == []


async def test_the_pack_could_not_be_made() -> None:
    desk = Desk()
    desk.sessions.unpacked = ErrorMetadata(code=WORK_REFUSED, message="no")
    no(await desk.agreed(push()), WORK_REFUSED)
    assert desk.host.did == []


async def test_github_refuses_the_push_and_no_fact_says_it_left() -> None:
    desk = Desk()
    desk.host.wrong["push"] = ErrorMetadata(code=GITHUB_REFUSED, message="a workflow")
    no(await desk.agreed(push()), GITHUB_REFUSED, "a workflow")


# The pull request -------------------------------------------------------------------------------


async def test_a_pull_request_is_opened_into_the_main_branch_with_ela_s_words() -> None:
    desk = Desk(*SENT).there("a")
    seen = await desk.look(pull())
    assert isinstance(seen, Sending)
    assert seen.does.startswith(f"opens a pull request of {BRANCH} into main, in the private")
    found = await desk.agreed(pull())
    assert found == PullRequestSet(
        repository="me/page", pull_request=1, opened=True, ready=False, before=None
    )
    title, body = desk.host.words[1]
    assert title.startswith(IN_PROGRESS) and "Tappe finite: 1 di 2" in body
    assert "Una pagina" not in body and "Il conto" not in body


async def test_the_one_that_was_closed_is_named_by_the_one_that_follows() -> None:
    desk = Desk(*SENT).there("a")
    desk.host.pulls = [RemotePull(3, False, "t", commit("0"))]
    desk.host.wrong["set_words"] = ErrorMetadata(code=GITHUB_REFUSED, message="it is closed")
    found = await desk.agreed(pull())
    assert found.opened and found.before == 3


async def test_the_mark_goes_with_the_yes_to_the_whole() -> None:
    desk = Desk(*OPEN).there("a")
    desk.host.pulls = [RemotePull(7, True, "t", commit("a"))]
    seen = await desk.look(pull(ready=True))
    assert isinstance(seen, Sending) and "the merge is yours" in seen.does
    found = await desk.agreed(pull(ready=True))
    assert (found.pull_request, found.ready, found.opened) == (7, True, False)
    assert not desk.host.words[7][0].startswith(IN_PROGRESS)
    seen = await desk.look(pull())
    assert isinstance(seen, Sending) and seen.does.startswith("writes «[in lavoro]»")
    assert not (await desk.agreed(pull())).ready
    assert desk.host.words[7][0].startswith(IN_PROGRESS)


async def test_one_that_was_closed_is_not_opened_again_nor_written() -> None:
    desk = Desk(*OPEN).there("a")
    desk.host.pulls = [RemotePull(7, False, "t", commit("a"))]
    seen = await desk.look(pull(ready=True))
    assert isinstance(seen, Sending) and "is not open any more" in seen.does
    found = await desk.agreed(pull(ready=True))
    assert not found.open and found.pull_request == 7 and desk.host.did == []
    desk.host.pulls = []
    assert (await desk.agreed(pull(ready=True))).pull_request == 7


@pytest.mark.parametrize("letter", [None, "e"])
async def test_the_branch_is_not_at_what_was_pushed_and_no_word_is_written(
    letter: str | None,
) -> None:
    desk = Desk(*SENT)
    if letter is not None:
        desk.there(letter)
    no(await desk.look(pull()), BRANCH_MOVED)


@pytest.mark.parametrize("call", ["open_pull", "set_words"])
async def test_github_refuses_the_words(call: str) -> None:
    desk = Desk(*(SENT if call == "open_pull" else OPEN)).there("a")
    if call == "set_words":
        desk.host.pulls = [RemotePull(7, True, "t", commit("a"))]
    desk.host.wrong[call] = ErrorMetadata(code=GITHUB_REFUSED, message="no")
    no(await desk.agreed(pull()), GITHUB_REFUSED)


async def test_a_stop_before_the_words_writes_none() -> None:
    desk = Desk(*SENT).there("a")
    desk.stopped = STOPPED
    assert await desk.agreed(pull()) == STOPPED and desk.host.did == []


async def test_a_public_one_is_beyond_every_policy_for_its_words_too() -> None:
    desk = Desk(*SENT).there("a")
    desk.host.private = False
    seen = await desk.look(pull())
    assert isinstance(seen, Sending) and seen.beyond is not None
    no(await desk.do(pull(), None), SENDING_CHANGED)


# The checks -------------------------------------------------------------------------------------


def run(conclusion: str | None, event: str = "push", number: int = 1) -> RemoteRun:
    status = "in_progress" if conclusion is None else "completed"
    return RemoteRun(number, CI.path, event, status, conclusion)


async def test_it_looks_until_they_are_over_and_a_yes_needs_all_of_them() -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = (CI,)
    one, two = run("success"), run("success", "pull_request", 2)
    desk.host.running = [(), (one,), (one, run(None, "pull_request", 2)), (one, two)]
    found = await desk.do(CHECKS)
    assert isinstance(found, RemoteChecked) and found.says is RemoteSays.PASSED
    assert found.commit == commit("a") and desk.sessions.waited == [20.0] * 3
    assert desk.host.did == []


async def test_a_check_that_never_comes_is_neither_a_yes_nor_a_no() -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = (CI,)
    desk.sessions.meanwhile = lambda: desk.clock.advance(timedelta(minutes=3))
    found = await desk.do(CHECKS)
    assert found.says is RemoteSays.NOT_STARTED and len(desk.sessions.waited) == 3
    assert found.absent == (f"{CI.path}: it starts there, and no run of it appeared",)


async def test_the_hour_goes_on_from_the_push_through_a_restart() -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = (CI,)
    desk.host.running = [(run(None), run(None, "pull_request", 2))]
    desk.clock.advance(timedelta(minutes=70))
    found = await desk.do(CHECKS)
    assert found.says is RemoteSays.NOT_FINISHED and desk.sessions.waited == []


async def test_the_jobs_that_said_no_are_named_and_not_without_end() -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = (CI,)
    desk.host.running = [(run("failure"), run("timed_out", "pull_request", 2))]
    desk.host.jobs = {1: tuple(f"job {one}" for one in range(25))}
    found = await desk.do(CHECKS)
    assert found.says is RemoteSays.FAILED and len(found.failed) == 21
    assert found.failed[0] == f"{CI.path}: job 0" and found.failed[-1] == "and 6 more"
    desk.host.jobs = {1: ("x" * 900,)}
    found = await desk.do(CHECKS)
    assert len(found.failed[0]) == 300 and found.failed[1] == CI.path


@pytest.mark.parametrize("call", ["repository", "runs", "failed"])
async def test_an_error_of_github_is_no_answer_of_the_checks(call: str) -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = (CI,)
    desk.host.running = [(run("failure"), run("failure", "pull_request", 2))]
    desk.host.wrong[call] = ErrorMetadata(code=NO_NETWORK, message="no network")
    no(await desk.do(CHECKS), NO_NETWORK)


async def test_the_workflows_cannot_be_read() -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = ErrorMetadata(code=WORK_REFUSED, message="no")
    no(await desk.do(CHECKS), WORK_REFUSED)


async def test_a_stop_ends_the_looking_before_a_look_and_during_the_wait() -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = (CI,)
    desk.stopped = STOPPED
    assert await desk.do(CHECKS) == STOPPED and "runs" not in desk.host.asked
    desk.stopped = None

    def stop() -> None:
        desk.stopped = STOPPED

    desk.sessions.meanwhile = stop
    assert await desk.do(CHECKS) == STOPPED and desk.host.asked.count("runs") == 1


async def test_a_stop_is_heard_while_it_waits_for_the_next_look() -> None:
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting, desk.sessions.waiting = (CI,), asyncio.Event()
    looking = asyncio.create_task(desk.do(CHECKS))
    while not desk.sessions.waited:
        await asyncio.sleep(0)
    await desk.sessions.stop(PROJECT.id)
    no(await looking, SESSION_STOPPED)


def test_the_fixture_of_the_checks_is_of_the_same_commit() -> None:
    on = on_github(events((*OPEN, *ran(6, "a", RemoteSays.PASSED))), {})
    assert on is not None and on.checked is not None and on.checked.commit == CHECKS.commit
