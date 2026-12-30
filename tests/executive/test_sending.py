"""What would leave for GitHub, and what does (M14.7, ADR 0085 §4-§8): the one reading the question
and the leg are both made of, over a git and a GitHub of the test's."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from typing import Any, Final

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
    RepositoryNamed,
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
            "3 of them are yours, from before ELA began, and ELA does not find them there: from "
            f"{'b' * 40} to {'c' * 40}",
            "3 commits of yours from before ELA began leave with it",
        ),
        (
            ToSend(2, yours=1, first="b" * 40, last="b" * 40),
            True,
            "1 of them is yours, from before ELA began, and ELA does not find it there: "
            f"{'b' * 40}",
            "1 commit of yours from before ELA began leaves with it",
        ),
        (
            ToSend(1, yours=1, first="b" * 40, last="b" * 40),
            True,
            f"it is yours, from before ELA began, and ELA does not find it there: {'b' * 40}",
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
    assert bound["beyond"] == found.beyond  # a yes is to the reason too: who may say it hangs on it


async def test_the_shape_of_a_key_stops_it_and_the_commits_are_named_by_their_ids() -> None:
    desk = Desk()
    keys = tuple(f"{one:040x}" for one in range(7))
    desk.sessions.sends = ToSend(9, yours=8, first=keys[0], last=keys[6], keys=keys)
    found = await desk.look(push())
    no(found, GITHUB_REFUSED, "7 commits of yours carry the shape of a key", keys[4], "and more")
    assert isinstance(found, ErrorMetadata) and keys[5] not in found.message
    desk.sessions.sends = ToSend(1, yours=1, first=keys[0], last=keys[0], keys=keys[:1])
    no(await desk.look(push()), GITHUB_REFUSED, "1 commit of yours carries", keys[0])


async def test_a_repository_with_nothing_of_the_project_says_what_to_put_there() -> None:
    desk = Desk(CopyMade(commit=commit("d")), *BEFORE)
    desk.sessions.sends = ToSend(2, common=False, roots=("7" * 40, "8" * 40))
    no(await desk.look(push()), GITHUB_REFUSED, commit("d"), "main branch")
    desk.host.known.add("8" * 40)  # some copy of that repository has it, and that is not there
    no(await desk.look(push()), GITHUB_REFUSED, commit("d"))
    desk.host.under.add("8" * 40)  # its main branch has one of the commits it began from
    assert isinstance(await desk.look(push()), Sending)
    desk.host.wrong["holds"] = lost = ErrorMetadata(code=NO_NETWORK, message="no network")
    assert await desk.look(push()) == lost


def counting(desk: Desk, monkeypatch: pytest.MonkeyPatch, *known: str) -> list[tuple[str, ...]]:
    """An archive that finds two commits of the user's, but where one of ``known`` is there."""
    packed: list[tuple[str, ...]] = []

    async def to_send(project: Any, one: str, there: Sequence[str], at: str | None) -> ToSend:
        if set(known) & set(there):
            return ToSend(1)
        return ToSend(3, yours=2, first="b" * 40, last="c" * 40, keys=("b" * 40,), common=False)

    async def pack(project: Any, one: str, there: Sequence[str]) -> bytes:
        packed.append(tuple(there))
        return b"PACK"

    monkeypatch.setattr(desk.sessions, "to_send", to_send)
    monkeypatch.setattr(desk.sessions, "packed", pack)
    return packed


@pytest.mark.parametrize("which", ["began", "sent"])
async def test_what_ela_does_not_know_is_asked_before_it_says_that_yours_leave(
    monkeypatch: pytest.MonkeyPatch, which: str
) -> None:
    """After a merge the main branch is at a commit ELA has not: she cannot tell what is under it,
    and GitHub can."""
    facts = (CopyMade(commit=commit("d")), *(BEFORE if which == "began" else SENT))
    held = commit("d") if which == "began" else commit("a")
    desk = Desk(*facts)
    desk.host.names["refs/heads/main"] = commit("e")
    packed = counting(desk, monkeypatch, held)
    no(await desk.look(push("b")), GITHUB_REFUSED, "the shape of a key")

    desk.host.under = {held}
    seen = await desk.look(push("b"))
    assert isinstance(seen, Sending) and (seen.yours, seen.beyond) == (0, None)
    assert isinstance(await desk.do(push("b")), WorkPushed), "and a policy is enough"
    assert set(packed[-1]) == {commit("e"), held}, "what is there is not packed either"
    desk.host.wrong["holds"] = busy = ErrorMetadata(code=GITHUB_BUSY, message="busy")
    assert await desk.look(push("b")) == busy


async def test_a_key_in_a_commit_of_a_session_is_said_and_no_policy_is_enough() -> None:
    desk = Desk()
    keys = tuple(f"{one:040x}" for one in range(7))
    desk.sessions.sends = ToSend(9, with_keys=keys)
    seen = await desk.look(push())
    assert isinstance(seen, Sending)
    assert f"7 of them, of a session, carry the shape of a key: {keys[0]}" in seen.does
    assert keys[4] in seen.does and keys[5] not in seen.does and "and more" in seen.does
    assert seen.beyond == "7 commits of a session with the shape of a key leave with it"
    no(await desk.do(push()), SENDING_CHANGED)
    assert isinstance(await desk.agreed(push()), WorkPushed)
    desk.sessions.sends = ToSend(1, with_keys=keys[:1])
    seen = await desk.look(push())
    assert isinstance(seen, Sending) and f"carries the shape of a key: {keys[0]}" in seen.does


async def test_the_yes_is_to_those_very_commits_of_the_user() -> None:
    desk = Desk()
    ends = {"yours": 3, "first": "b" * 40, "last": "c" * 40}
    desk.sessions.sends = ToSend(4, **ends, which="one list")  # type: ignore[arg-type]
    seen = await desk.look(push())
    assert isinstance(seen, Sending)
    desk.sessions.sends = ToSend(4, **ends, which="another")  # type: ignore[arg-type]
    no(await desk.do(push(), seen.bound()), SENDING_CHANGED)
    assert desk.host.did == []


async def test_whether_it_has_one_of_the_first_is_not_said() -> None:
    desk = Desk()  # ELA does not know where it began: she can only ask about the first commits
    desk.sessions.sends = ToSend(2, common=False, roots=("7" * 40,))
    desk.host.wrong["holds"] = busy = ErrorMetadata(code=GITHUB_BUSY, message="busy")
    assert await desk.look(push()) == busy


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


async def test_work_that_went_back_says_so_and_blames_nobody() -> None:
    """The branch is where ELA left it: nobody moved it, and ELA forces nothing."""
    desk = Desk(*SENT).there("a")
    desk.sessions.sends = ToSend(1, goes_on=False)
    found = await desk.look(push("b"))
    no(found, GITHUB_REFUSED, "does not go on from what ELA sent there")
    assert isinstance(found, ErrorMetadata) and "somebody" not in found.message


@pytest.mark.parametrize("trade", [LegTrade.PUSH, LegTrade.PULL_REQUEST, LegTrade.CHECKS])
@pytest.mark.parametrize("name", ["me/other", None])
async def test_what_the_user_named_meanwhile_is_not_where_the_yes_was(
    trade: LegTrade, name: str | None
) -> None:
    """Between the step and its leg the user named another repository: a policy for the first is no
    policy for that one."""
    named = RepositoryNamed(repository=name, by="tommaso")
    desk = Desk(*OPEN, named).there("a")
    desk.host.name = "me/other"
    move = Leg(trade, "opus", 1, commit=commit("b"), session=False)
    no(await desk.do(move), SENDING_CHANGED)
    assert (desk.host.asked, desk.host.did) == ([], [])


async def test_one_that_became_public_while_the_pack_was_made_gets_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk = Desk()
    packed = desk.sessions.packed

    async def meanwhile(*asked: Any) -> bytes | ErrorMetadata:
        desk.host.private = False
        return await packed(*asked)

    monkeypatch.setattr(desk.sessions, "packed", meanwhile)
    no(await desk.agreed(push()), SENDING_CHANGED)
    desk.host.private = True

    async def and_then_github_is_gone(*asked: Any) -> bytes | ErrorMetadata:
        desk.host.wrong["repository"] = ErrorMetadata(code=NO_NETWORK, message="gone")
        return await packed(*asked)

    monkeypatch.setattr(desk.sessions, "packed", and_then_github_is_gone)
    no(await desk.agreed(push()), NO_NETWORK)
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


@pytest.mark.parametrize("call", ["push", "open_pull", "set_words"])
async def test_a_stop_takes_back_what_is_on_its_way(
    monkeypatch: pytest.MonkeyPatch, call: str
) -> None:
    """What was said to stop does not go on for ten minutes; it may have arrived all the same, and
    the leg after this one finds it there."""
    desk = Desk(*(OPEN if call == "set_words" else SENT)).there("a")
    if call == "set_words":
        desk.host.pulls = [RemotePull(7, True, "t", commit("a"))]
    desk.sessions.waiting, taken_back = asyncio.Event(), []

    async def without_an_end(*asked: Any) -> None:
        try:
            await asyncio.Event().wait()
        finally:
            taken_back.append(call)

    monkeypatch.setattr(desk.host, call, without_an_end)
    going = asyncio.create_task(desk.agreed(push("b") if call == "push" else pull()))
    while not desk.sessions.waited:
        await asyncio.sleep(0)
    await desk.sessions.stop(PROJECT.id)
    no(await asyncio.wait_for(going, 5), SESSION_STOPPED)
    assert taken_back == [call]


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
    assert seen.does.startswith(f"opens a pull request of {BRANCH} into «main», in the private")
    found = await desk.agreed(pull())
    assert found == PullRequestSet(
        repository="me/page", pull_request=1, opened=True, ready=False, before=None
    )
    title, body = desk.host.words[1]
    assert title.startswith(IN_PROGRESS) and "Tappe finite: 1 di 2" in body
    assert "Una pagina" not in body and "Il conto" not in body


HOUR: Final = "[ora e giorno in cui ELA lo scrive]"
OVER: Final = (*OPEN, *pulled(6, opened=False, ready=True))
FINISHED: Final = "Il lavoro di ELA su un progetto"


@pytest.mark.parametrize(
    ("facts", "title", "ready", "says"),
    [
        (SENT, None, False, "opens a pull request"),
        (OPEN, f"{IN_PROGRESS}{FINISHED}", True, "takes «[in lavoro]» away"),
        (OVER, FINISHED, False, "writes «[in lavoro]»"),
    ],
    ids=["it opens it", "it says it is over", "it says it goes on"],
)
async def test_the_question_says_the_title_and_the_text_that_go_out(
    facts: tuple[ProjectFact, ...], title: str | None, ready: bool, says: str
) -> None:
    """Whoever says yes reads all of what ELA writes there (answer 222): the very words, and the
    hour is the one thing that is told and not said. They are part of what the yes is to."""
    desk = Desk(*facts).there("a")
    if title is not None:
        desk.host.pulls = [RemotePull(7, True, title, commit("a"))]
    move = pull(ready=ready)
    seen = await desk.look(move)
    assert isinstance(seen, Sending) and seen.does.startswith(says)
    desk.clock.advance(timedelta(minutes=61))  # they thought about it, and it is the same yes
    done = await desk.do(move, seen.bound())
    assert isinstance(done, PullRequestSet), done
    (written, body), at = desk.host.words[done.pull_request], desk.clock.now()
    asked = body.replace(f"{at:%H:%M} UTC del {at:%d/%m/%Y}", HOUR)
    assert asked != body and HOUR in seen.does
    assert f"The title will be «{written}», and the text: {' '.join(asked.split())}" in seen.does
    assert ("fino al commit aaaaaaaaaaaa." in body) is ready
    assert "\n" not in seen.does


async def test_a_yes_to_other_words_is_no_yes_to_these() -> None:
    """The plan grew meanwhile: the text would say another number of stages."""
    desk = Desk(*SENT).there("a")
    seen = await desk.look(pull())
    assert isinstance(seen, Sending) and "Tappe finite: 1 di 2" in seen.does
    said = {**seen.bound(), "does": seen.does.replace("1 di 2", "1 di 3")}
    no(await desk.do(pull(), said), SENDING_CHANGED)
    assert desk.host.did == []


async def test_the_name_of_the_main_branch_is_shown_and_does_nothing() -> None:
    desk = Desk(*SENT).there("a")
    desk.host.default = "ma\u202ein\n"
    seen = await desk.look(pull())
    assert isinstance(seen, Sending)
    assert "\u202e" not in seen.does and "\n" not in seen.does and "into «ma" in seen.does


async def test_one_of_somebody_else_is_told_and_left_as_it_is() -> None:
    """Its title and its text are somebody's words, and the yes to the whole is not asked of it."""
    theirs = RemotePull(4, True, "Le ore del negozio", commit("a"))
    desk = Desk(*SENT).there("a")
    desk.host.pulls = [theirs]
    sent = await desk.agreed(push("b"))
    assert (sent.pull_request, sent.by_ela, sent.ready) == (4, False, True)
    desk = Desk(*SENT).there("a")
    desk.host.pulls = [theirs]
    seen = await desk.look(pull())
    assert isinstance(seen, Sending) and "somebody else opened" in seen.does
    assert "The title will be" not in seen.does
    found = await desk.agreed(pull())
    assert (found.pull_request, found.by_ela, found.opened, found.open) == (4, False, False, True)
    assert desk.host.did == []


async def test_the_push_says_what_the_title_of_ela_s_says_there() -> None:
    desk = Desk(*OPEN).there("a")
    for title, ready in ((f"{IN_PROGRESS}Le ore", False), ("Le ore", True)):
        desk.host.pulls = [RemotePull(7, True, title, commit("a"))]
        sent = await desk.agreed(push("b"))
        assert (sent.pull_request, sent.by_ela, sent.ready) == (7, True, ready)
        desk.there("a")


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
    assert "if you say no" not in seen.does
    assert not (await desk.agreed(pull())).ready
    assert desk.host.words[7][0].startswith(IN_PROGRESS)


async def test_the_mark_that_comes_back_says_what_a_no_would_do() -> None:
    """Its title says that the work is over: with a no nothing can leave under it."""
    over = (*OPEN, *pulled(6, opened=False, ready=True))
    desk = Desk(*over).there("a")
    desk.host.pulls = [RemotePull(7, True, "Il lavoro di ELA su un progetto", commit("a"))]
    seen = await desk.look(pull("b"))
    assert isinstance(seen, Sending)
    assert "if you say no nothing more goes to GitHub until you name the repository" in seen.does


async def test_one_that_was_closed_is_not_opened_again_nor_written() -> None:
    desk = Desk(*OPEN).there("a")
    desk.host.pulls = [RemotePull(7, False, "t", commit("a"))]
    seen = await desk.look(pull(ready=True))
    assert isinstance(seen, Sending) and "is not open any more" in seen.does
    assert "The title will be" not in seen.does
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


@pytest.mark.parametrize("letter", [None, "e"])
async def test_where_the_branch_is_matters_only_to_what_speaks_of_its_work(
    letter: str | None,
) -> None:
    """A branch that was deleted after the merge is no reason not to see that the merge was done;
    and «[in lavoro]» is true whatever is there."""
    desk = Desk(*OPEN)
    if letter is not None:
        desk.there(letter)
    desk.host.pulls = [RemotePull(7, True, "t", commit("a"))]
    no(await desk.look(pull(ready=True)), BRANCH_MOVED)
    assert isinstance(await desk.look(pull()), Sending)
    desk.host.closes()
    assert not (await desk.agreed(pull(ready=True))).open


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


@pytest.mark.parametrize("already", [False, True])
async def test_one_that_became_public_while_it_was_read_gets_no_words(
    monkeypatch: pytest.MonkeyPatch, already: bool
) -> None:
    """The adversary of 2026-12-27: who reads the repository is the first thing that is asked, and
    two more come before the words are written."""
    desk = Desk(*(OPEN if already else SENT)).there("a")
    if already:
        desk.host.pulls = [RemotePull(7, True, "t", commit("a"))]
    looked = desk.host.pull

    async def meanwhile(*asked: Any) -> RemotePull | ErrorMetadata | None:
        desk.host.private = False
        return await looked(*asked)

    seen = await desk.look(pull())
    assert isinstance(seen, Sending) and seen.beyond is None
    monkeypatch.setattr(desk.host, "pull", meanwhile)
    no(await desk.do(pull(), seen.bound()), SENDING_CHANGED)
    desk.host.private = True

    async def and_then_github_is_gone(*asked: Any) -> RemotePull | ErrorMetadata | None:
        desk.host.wrong["repository"] = ErrorMetadata(code=NO_NETWORK, message="gone")
        return await looked(*asked)

    monkeypatch.setattr(desk.host, "pull", and_then_github_is_gone)
    no(await desk.do(pull(), seen.bound()), NO_NETWORK)
    assert desk.host.did == []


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


async def test_what_only_the_main_branch_has_is_waited_for_too() -> None:
    """GitHub starts the workflows of a pull request from the two branches together."""
    desk = Desk(*OPEN).there("a")
    desk.host.starting = (Workflow("only.yml", Starts.NO, Starts.YES),)
    desk.sessions.meanwhile = lambda: desk.clock.advance(timedelta(minutes=30))
    found = await desk.do(CHECKS)
    assert found.says is RemoteSays.NOT_STARTED and found.absent[0].startswith("only.yml: ")
    desk.host.wrong["workflows"] = busy = ErrorMetadata(code=GITHUB_BUSY, message="busy")
    assert await desk.do(CHECKS) == busy


async def test_a_look_is_of_the_moment_it_was_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Mac slept while GitHub answered: what it said is of before."""
    desk = Desk(*OPEN).there("a")
    desk.sessions.starting = (CI,)
    both = (run("success"), run("success", "pull_request", 2))
    looks = [(), both]

    async def slowly(*asked: Any) -> tuple[RemoteRun, ...]:
        desk.clock.advance(timedelta(hours=3))
        return looks.pop(0)

    monkeypatch.setattr(desk.host, "runs", slowly)
    assert (await desk.do(CHECKS)).says is RemoteSays.PASSED and looks == []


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


async def test_the_name_of_a_workflow_that_said_no_is_one_line() -> None:
    desk = Desk(*OPEN).there("a")
    strange = replace(run("failure"), workflow="a\u202e\n\udcff" + "è" * 900 + ".yml")
    desk.host.running, desk.host.jobs = [(strange,)], {1: ("tests: run them",)}
    (line,) = (await desk.do(CHECKS)).failed
    assert line.startswith("a") and line.endswith("tests: run them") and line.encode()
    assert "\u202e" not in line and "\n" not in line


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


# What the user reads first ----------------------------------------------------------------------


async def page(desk: Desk, name: str | None = "me/page") -> Any:
    return await desk.sender.where(PROJECT, desk.facts, name)


STARTED = (CopyMade(commit=commit("d")), *AGREED)


async def test_the_folder_proposes_and_who_named_one_or_asks_about_one_comes_before() -> None:
    """Decision 153: the page proposes the ``origin`` and does not decide it."""

    async def about(asked: str | None, *facts: ProjectFact) -> tuple[Any, ...]:
        desk = Desk(*AGREED, *facts)
        desk.sessions.comes_from = "me/origin"
        its = PROJECT.model_copy(update={"source": "/a/folder"})
        seen, looked = None, []
        for name in ("me/origin", "me/page", "me/asked"):
            desk.host.name = name
            seen = await desk.sender.where(its, desk.facts, asked)
            looked += [name] if seen.repository is not None else []
        assert seen is not None and seen.proposed == "me/origin"
        return seen.named, *looked

    assert await about(None) == (None, "me/origin")
    assert await about(None, NAMED) == ("me/page", "me/page")
    assert await about("me/asked", NAMED) == ("me/page", "me/asked")


async def test_the_page_says_how_many_of_yours_its_command_would_send() -> None:
    desk = Desk(*STARTED)
    ends = {"yours": 3, "first": "b" * 40, "last": commit("d")}
    desk.sessions.sends = ToSend(3, common=False, **ends)  # type: ignore[arg-type]
    seen = await page(desk)
    assert (seen.reason, seen.begins) == (None, commit("d"))
    assert (seen.yours, seen.first, seen.last) == (3, "b" * 40, commit("d"))


async def test_a_command_that_would_send_a_key_is_not_given() -> None:
    """ELA has just seen it: once it is there, no question would ever speak of it."""
    desk = Desk(*STARTED)
    keys = ("b" * 40,)
    desk.sessions.sends = ToSend(3, yours=3, first=keys[0], last=commit("d"), keys=keys)
    for common in (False, True):
        desk.sessions.sends = replace(desk.sessions.sends, common=common)
        seen = await page(desk)
        assert (seen.reason, seen.begins) == (GITHUB_REFUSED, None) and keys[0] in seen.why


async def test_what_is_there_already_needs_no_command(monkeypatch: pytest.MonkeyPatch) -> None:
    """Its main branch went on, and what the work began from is under it."""
    desk = Desk(*STARTED)
    counting(desk, monkeypatch, commit("d"))
    desk.host.names["refs/heads/main"] = commit("e")
    desk.host.under = {commit("d")}
    seen = await page(desk)
    assert (seen.reason, seen.begins, seen.yours) == (None, None, 0)


async def test_the_page_names_the_workflows_of_the_main_branch_too() -> None:
    desk = Desk(*STARTED)
    only = Workflow("only.yml", Starts.NO, Starts.YES, ("DEPLOY",))
    desk.sessions.starting, desk.host.starting = (CI,), (only,)
    assert (await page(desk)).workflows == (CI, only)


async def test_before_there_is_a_name_or_a_copy_the_page_says_what_it_can() -> None:
    desk = Desk(*AGREED)
    seen = await page(desk, None)
    assert (seen.repository, seen.workflows, seen.reason) == (None, None, None)
    seen = await page(desk)
    assert seen.repository is not None and (seen.workflows, seen.begins) == (None, None)


async def test_whether_it_has_one_of_the_first_is_not_said_on_the_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk = Desk(*STARTED)
    desk.sessions.sends = ToSend(2, common=False, roots=("7" * 40,))
    holds, busy = desk.host.holds, ErrorMetadata(code=GITHUB_BUSY, message="busy")

    async def only_where_it_began(name: str, branch: str, one: str) -> bool | ErrorMetadata:
        return await holds(name, branch, one) if one == commit("d") else busy

    monkeypatch.setattr(desk.host, "holds", only_where_it_began)
    assert (await page(desk)).reason == GITHUB_BUSY


@pytest.mark.parametrize("call", ["repository", "workflows", "heads", "holds"])
async def test_what_github_does_not_say_is_said_on_the_page(call: str) -> None:
    desk = Desk(*STARTED)
    desk.sessions.sends = ToSend(1, common=False, roots=("7" * 40,))
    desk.host.wrong[call] = ErrorMetadata(code=GITHUB_BUSY, message="busy")
    assert (await page(desk)).reason == GITHUB_BUSY
