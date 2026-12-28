"""The room of the projects when the work goes to GitHub (M14.7, ADR 0085): the question before
anything leaves, what every answer does, and what no answer does. The Guardian, the executor, the
tools and the engine are the real ones; GitHub is the fake's."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from ela.domain import (
    ApprovalId,
    ApprovalStatus,
    Authorization,
    AuthorizationId,
    CapabilityId,
    ChangeAsked,
    ErrorMetadata,
    LegEnded,
    LegTrade,
    Noticed,
    NoticeOutcome,
    NoticeReason,
    NoticeWhat,
    NoticeWish,
    NoticeWished,
    PhoneSet,
    PlanAuthor,
    PlanAuthorKind,
    PlanId,
    ProjectClosed,
    ProjectEvent,
    ProjectEventId,
    ProjectHalted,
    ProjectId,
    ProjectResumed,
    PullRequestSet,
    QuestionCause,
    RemoteChecked,
    RemoteSays,
    RepositoryNamed,
    SendingAsked,
    SendingRefused,
    StageClosed,
    StepId,
    Task,
    TaskId,
    TaskState,
    WholeApproved,
    WorkPushed,
)
from ela.executive.moves import FINE, Needed, NeedsUser, Over, Rest, Wait
from ela.executive.remote import IN_PROGRESS, WITHOUT_GITHUB
from ela.executive.standing import State, Yes, passed_last, said_of, whole_to_approve
from ela.permissions import (
    GITHUB_PULL_REQUEST,
    GITHUB_PUSH,
    PolicyRequest,
    authorization_from_policy,
    github_place,
    production_catalogue,
)
from ela.ports import (
    BATTERY_LOW,
    BRANCH_MOVED,
    GITHUB_BUSY,
    GITHUB_KEY,
    GITHUB_REFUSED,
    NOT_ANSWERED,
    NOT_CLOSED,
    PROJECT_NOT_NOW,
    SENDING_CHANGED,
    SESSION_BROKE,
    SESSION_STOPPED,
    Agreed,
    RemoteRun,
    Sending,
    ShortAnswer,
    Starts,
    TakenWork,
    ToSend,
    Workflow,
)
from ela.testing.fakes import FakeBell, FakeCodeHost, FakeLeg, FakeStop
from tests.executive.holding import OF_THE_GROUND
from tests.executive.rig import TOMMASO, Rig, done, judged, planned, rig
from tests.executive.told import PLAN, commit

HALTED = ProjectHalted(by=TOMMASO.id)
HERE = RepositoryNamed(repository="me/page", by=TOMMASO.id)
ROAD = (planned(), done(), judged(), done("second"), judged())
EXPIRED = (
    "you said yes to this step, and that yes has expired: it lasted 60 minutes from your answer"
)
CI = Workflow(".github/workflows/ci.yml", Starts.YES, Starts.YES)


def run(conclusion: str | None, event: str = "push", number: int = 1) -> RemoteRun:
    status = "in_progress" if conclusion is None else "completed"
    return RemoteRun(number, CI.path, event, status, conclusion)


def green(*events: str) -> tuple[RemoteRun, ...]:
    return tuple(run("success", one, at) for at, one in enumerate(events or ("push",), 1))


def there(*legs: FakeLeg, **how: Any) -> Rig:
    """A room whose work is of the commits 1, 2, 3…, and a repository that has where it began."""
    this = rig(*(legs or ROAD), **how)
    this.sessions.commits = [TakenWork(one * 40) for one in "123456789"]
    this.host = FakeCodeHost(base=commit("a"))
    this.phone = FakeBell()
    return Rig(sessions=this.sessions, host=this.host, phone=this.phone)


async def asking(this: Rig) -> tuple[ProjectId, Task]:
    """A project whose first stage passed its check, and which asks to send it."""
    project = await this.chosen()
    await this.says(project, HERE)
    await this.yes(project)
    return project, await waits(this, project)


async def waits(this: Rig, project: ProjectId) -> Task:
    task = (await this.legs_of(project))[-1]
    assert task.state is TaskState.WAITING_APPROVAL, task.state
    return task


async def says_yes(this: Rig, task: Task) -> None:
    await answered(this, task, ApprovalStatus.GRANTED)


async def says_no(this: Rig, task: Task) -> None:
    await answered(this, task, ApprovalStatus.REJECTED)


async def answered(this: Rig, task: Task, status: ApprovalStatus) -> None:
    """What the route does: the answer, and the room hears that the task moved."""
    (one,) = [
        one
        for one in await this.w.approvals.for_task(task.id)
        if one.status is ApprovalStatus.PENDING
    ]
    said = await this.w.approvals.respond(
        one.id, status=status, responded_by=TOMMASO.id, now=this.w.now
    )
    if status is ApprovalStatus.GRANTED:
        await this.w.engine.approve(task.id, said)
    else:
        await this.w.engine.deny(task.id, approval=said)
        await this.w.executor.close_open_step(task.id)
    assert this.room.moved(task.id)
    await this.quiet()


async def last_end(this: Rig, project: ProjectId) -> str | None:
    return (await this.last(project, LegEnded)).code


async def move_of(this: Rig, project: ProjectId) -> object:
    return (await this.room.standing(project)).move


ASKS = NeedsUser(Needed.SENDING)


# The yes -----------------------------------------------------------------------------------------


async def test_nothing_leaves_before_the_yes_and_the_question_says_what_would() -> None:
    this = there()
    project, task = await asking(this)
    assert this.host.did == [] and await move_of(this, project) == ASKS
    asked = await this.last(project, SendingAsked)
    (question,) = await this.w.approvals.for_task(task.id)
    assert (asked.task_id, asked.approval_id) == (task.id, question.id)
    branch = f"ela/{project}"
    assert question.targets == (f"projects/{project}", "github.com/me/page", branch)
    said: Any = question.metadata["asked"]
    assert said["target"] == f"github.com/me/page, the branch {branch}"
    assert said["does"] == (
        f"sends 1 commit to the branch {branch} of the private repository me/page on GitHub, and "
        "writes nothing else"
    )
    assert said["risk"] == "HIGH" and said["grant_uses"] == 1


async def test_a_yes_for_each_gesture_and_the_stage_goes_on() -> None:
    this = there()
    project, task = await asking(this)
    branch, two = f"ela/{project}", commit("2")
    await says_yes(this, task)
    assert this.host.did == [("push", "me/page", branch, "None", two, f"PACK {two}")]
    pushed = await this.last(project, WorkPushed)
    assert (pushed.repository, pushed.branch, pushed.commit) == ("me/page", branch, two)
    assert pushed.private and pushed.pull_request is None
    second = await waits(this, project)
    assert second.id != task.id and await move_of(this, project) == ASKS
    await says_yes(this, second)
    assert this.host.did[1][:4] == ("open_pull", "me/page", branch, "main")
    title, body = this.host.words[1]
    assert title.startswith(IN_PROGRESS) and "Tappe finite: 0 di 2" in body
    pull = await this.last(project, PullRequestSet)
    assert (pull.pull_request, pull.opened, pull.ready, pull.before) == (1, True, False, None)
    checked = await this.last(project, RemoteChecked)  # it reads, and nobody is asked
    assert checked.says is RemoteSays.ABSENT
    assert (await this.last(project, StageClosed)).stage == 1


async def test_no_word_of_the_project_goes_where_the_audit_does() -> None:
    this = there()
    project, task = await asking(this)
    await says_yes(this, task)
    await says_yes(this, await waits(this, project))
    phrase = (await this.projects.get(project)).phrase
    for row in await this.w.audit.read():
        written = row.model_dump_json()
        assert "Il conto" not in written and phrase not in written, row.event_type


async def test_what_changed_after_the_yes_leaves_nothing_and_is_asked_again() -> None:
    this = there()
    project, task = await asking(this)
    this.host.private = False
    await says_yes(this, task)
    assert this.host.did == [] and await last_end(this, project) == SENDING_CHANGED
    await this.later(minutes=2)
    again = await waits(this, project)
    assert again.id != task.id
    (question,) = await this.w.approvals.for_task(again.id)
    said: Any = question.metadata["asked"]
    assert "public repository" in said["does"]
    await says_yes(this, again)
    assert [one[0] for one in this.host.did] == ["push"]


@pytest.mark.parametrize(
    "now",
    [ToSend(1, yours=1, first="f" * 40, last="f" * 40), ToSend(2, yours=0)],
    ids=["one of the user's", "one more"],
)
async def test_a_commit_the_question_did_not_say_does_not_leave(now: ToSend) -> None:
    this = there()
    project, task = await asking(this)
    this.sessions.sends = now
    await says_yes(this, task)
    assert this.host.did == [] and await last_end(this, project) == SENDING_CHANGED


# The no, and no answer ---------------------------------------------------------------------------


async def test_a_no_is_a_fact_and_the_project_goes_on_without_github() -> None:
    this = there()
    project, task = await asking(this)
    await says_no(this, task)
    refused = await this.last(project, SendingRefused)
    assert refused.by == TOMMASO.id
    assert (await this.last(project, StageClosed)).stage == 1
    await this.later(hours=30)
    assert this.host.did == []
    legs = [one.goal for one in await this.legs_of(project) if "github" in one.goal]
    assert len(legs) == 1  # nobody was asked again


async def test_a_no_to_the_pull_request_is_a_no_to_that_alone() -> None:
    this = there()
    project, task = await asking(this)
    await says_yes(this, task)
    await says_no(this, await waits(this, project))
    assert [one[0] for one in this.host.did] == ["push"]
    assert (await this.last(project, RemoteChecked)).says is RemoteSays.ABSENT
    assert (await this.last(project, StageClosed)).stage == 1


async def test_nobody_answers_and_ela_does_not_ask_again_by_itself() -> None:
    this = there()
    project, task = await asking(this)
    (one,) = await this.w.approvals.for_task(task.id)
    assert one.expires_at is not None
    left = (one.expires_at - this.w.now).total_seconds()
    await this.later(seconds=left - 61)
    assert await move_of(this, project) == ASKS
    await this.later(seconds=62)
    await this.later(minutes=2)
    assert (await this.w.repository.get(task.id)).state in {
        TaskState.CANCELLED,
        TaskState.EXPIRED,
    }
    assert await last_end(this, project) == NOT_ANSWERED
    waiting = await move_of(this, project)
    assert isinstance(waiting, NeedsUser)
    assert (waiting.what, waiting.code) == (Needed.RESUME, NOT_ANSWERED)
    many = len(await this.legs_of(project))
    await this.later(hours=30)
    assert len(await this.legs_of(project)) == many
    await this.says(project, ProjectResumed(by=TOMMASO.id))
    assert (await waits(this, project)).id != task.id


async def test_a_yes_that_was_over_before_it_was_used_is_asked_again() -> None:
    """ELA is closed right after the yes, and opened the morning after: the hour of a yes is
    counted from the answer (M4.3b, ADR 0090 §1), nothing leaves, and the question says why it is
    there again."""
    this = there()
    project, task = await asking(this)
    (one,) = await this.w.approvals.for_task(task.id)
    said = await this.w.approvals.respond(
        one.id, status=ApprovalStatus.GRANTED, responded_by=TOMMASO.id, now=this.w.now
    )
    await this.w.engine.approve(task.id, said)
    this.w.clock.advance(timedelta(hours=8))
    again = this.reborn()
    assert await again.room.close_orphans() == ()
    await again.room.at_start()
    await again.quiet()
    assert this.host.did == [] and await move_of(again, project) == ASKS
    assert (await waits(again, project)).id == task.id
    _, now = await this.w.approvals.for_task(task.id)
    assert now.status is ApprovalStatus.PENDING and now.metadata["asked"]["why"][0] == EXPIRED
    again.sessions.commits = [TakenWork(commit("3"))]
    await says_yes(again, task)
    assert [one[0] for one in this.host.did] == ["push"]


# What the user says meanwhile --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fact", "rest"),
    [
        (ProjectHalted(by=TOMMASO.id), Rest.HALTED),
        (ProjectClosed(by=TOMMASO.id), Rest.CLOSED),
    ],
)
async def test_a_stop_takes_the_question_away(fact: Any, rest: Rest) -> None:
    this = there()
    project, task = await asking(this)
    await this.says(project, fact)
    assert (await this.w.repository.get(task.id)).state is TaskState.CANCELLED
    assert await move_of(this, project) == Over(rest)
    assert this.host.did == [] and not this.room.moved(task.id)


async def test_another_repository_is_another_question() -> None:
    this = there()
    project, task = await asking(this)
    this.host.name = "me/other"
    await this.says(project, RepositoryNamed(repository="me/other", by=TOMMASO.id))
    assert (await this.w.repository.get(task.id)).state is TaskState.CANCELLED
    again = await waits(this, project)
    (question,) = await this.w.approvals.for_task(again.id)
    assert question.targets[1] == "github.com/me/other"
    await says_yes(this, again)
    assert this.host.did[0][1] == "me/other"


async def test_no_repository_any_more_and_the_stage_ends_without_it() -> None:
    this = there()
    project, task = await asking(this)
    await this.says(project, RepositoryNamed(repository=None, by=TOMMASO.id))
    assert (await this.w.repository.get(task.id)).state is TaskState.CANCELLED
    assert (await this.last(project, StageClosed)).stage == 1 and this.host.did == []


async def test_another_roadmap_takes_the_question_away() -> None:
    this = there(*ROAD, planned())
    project, task = await asking(this)
    await this.says(project, ChangeAsked(by=TOMMASO.id, words="tre pagine"))
    assert (await this.w.repository.get(task.id)).state is TaskState.CANCELLED
    assert this.host.did == []


async def test_who_stops_the_task_stops_the_project() -> None:
    this = there()
    project, task = await asking(this)
    await this.w.engine.cancel(task.id, reason="no more", actor=TOMMASO)
    await this.w.executor.close_open_step(task.id)
    assert this.room.moved(task.id)
    await this.quiet()
    assert await move_of(this, project) == Over(Rest.HALTED) and this.host.did == []


# A restart ---------------------------------------------------------------------------------------


async def test_a_question_waits_through_a_restart_and_its_yes_is_still_good() -> None:
    this = there()
    project, task = await asking(this)
    again = this.reborn()
    assert await again.room.close_orphans() == ()
    await again.room.at_start()
    await again.quiet()
    assert (await again.w.repository.get(task.id)).state is TaskState.WAITING_APPROVAL
    again.sessions.commits = [TakenWork(commit("3"))]
    await says_yes(again, task)
    assert [one[0] for one in this.host.did] == ["push"]


async def test_a_yes_said_right_before_a_restart_is_walked_after_it() -> None:
    this = there()
    project, task = await asking(this)
    (one,) = await this.w.approvals.for_task(task.id)
    said = await this.w.approvals.respond(
        one.id, status=ApprovalStatus.GRANTED, responded_by=TOMMASO.id, now=this.w.now
    )
    await this.w.engine.approve(task.id, said)
    again = this.reborn()
    assert await again.room.close_orphans() == ()
    await again.room.at_start()
    await again.quiet()
    assert [one[0] for one in this.host.did] == ["push"]


# What is refused before the question -------------------------------------------------------------


@pytest.mark.parametrize(
    ("what", "code"),
    [
        (ToSend(3, yours=2, first="f" * 40, last="e" * 40, keys=("e" * 40,)), GITHUB_REFUSED),
        (ToSend(1, goes_on=False), GITHUB_REFUSED),
        (ToSend(1, common=False, roots=("d" * 40,)), GITHUB_REFUSED),
    ],
    ids=["a key", "it does not go on", "nothing in common"],
)
async def test_what_must_not_leave_is_never_asked(what: ToSend, code: str) -> None:
    this = there()
    this.sessions.sends = what
    project = await this.chosen()
    await this.says(project, HERE)
    await this.yes(project)
    assert await this.w.approvals.for_task((await this.legs_of(project))[-1].id) == ()
    assert await last_end(this, project) == code and this.host.did == []
    assert this.phone is not None and this.phone.rung == []


async def test_a_branch_that_moved_is_told_and_nothing_is_forced() -> None:
    this = there()
    project, task = await asking(this)
    this.host.names[f"refs/heads/ela/{project}"] = commit("e")
    await says_yes(this, task)
    assert this.host.did == [] and await last_end(this, project) == BRANCH_MOVED
    asked = await this.open_question()
    assert asked.cause is QuestionCause.BRANCH_MOVED
    await this.answer(WITHOUT_GITHUB)
    assert (await this.last(project, StageClosed)).stage == 1 and this.host.did == []


async def test_the_key_is_wrong_and_the_reason_is_the_one_github_gave() -> None:
    this = there()
    this.host.wrong["repository"] = ErrorMetadata(code=GITHUB_KEY, message="the key is over")
    project = await this.chosen()
    await this.says(project, HERE)
    await this.yes(project)
    ended = await this.last(project, LegEnded)
    assert (ended.code, ended.message) == (GITHUB_KEY, "the key is over")
    assert await move_of(this, project) == NeedsUser(Needed.RESUME, GITHUB_KEY, "the key is over")


async def test_github_is_busy_and_ela_tries_again_by_itself() -> None:
    this = there()
    this.host.wrong["heads"] = ErrorMetadata(code=GITHUB_BUSY, message="busy")
    project = await this.chosen()
    await this.says(project, HERE)
    await this.yes(project)
    assert isinstance(await move_of(this, project), Wait)
    del this.host.wrong["heads"]
    await this.later(minutes=61)
    assert await move_of(this, project) == ASKS


# The phone ---------------------------------------------------------------------------------------


async def noticed(this: Rig, project: ProjectId) -> list[Noticed]:
    facts = [one for one in await this.facts(project) if isinstance(one, Noticed)]
    return [one for one in facts if one.what is NoticeWhat.SENDING]


async def test_the_question_rings_once_and_by_the_bell_of_the_projects() -> None:
    """The executor's bell rings for a question at once, and hears nothing of what the user asked
    of a project: this one is told as everything else that waits for them there."""
    this = there()
    project = await this.chosen()
    await this.says(project, HERE)
    said = len(this.bell.said)
    this.sessions.answers = [ShortAnswer("NOW - aspetta il suo sì", "0.01")]
    await this.yes(project)
    task = await waits(this, project)
    (one,) = await noticed(this, project)
    asked = next(
        row for row in await this.projects.events(project) if isinstance(row.fact, SendingAsked)
    )
    assert (one.about, one.outcome) == (asked.id, NoticeOutcome.RANG)
    assert this.bell.said[said:] == ["project_waits_for_you"]
    assert this.phone is not None and this.phone.rung == []
    await says_yes(this, task)
    await waits(this, project)
    assert len(await noticed(this, project)) == 2, "the pull request is another question"


async def test_what_the_user_asked_of_the_bell_holds_for_this_question_too() -> None:
    this = there()
    project = await this.chosen()
    await this.says(project, HERE)
    until = this.w.now + timedelta(hours=8)
    await this.says(
        project,
        NoticeWished(
            words="stanotte no", wish=NoticeWish(rings=None, quiet_until=until), by=TOMMASO.id
        ),
    )
    said = len(this.bell.said)
    await this.yes(project)
    await waits(this, project)
    (one,) = await noticed(this, project)
    assert (one.outcome, one.reason, one.until) == (
        NoticeOutcome.LATER,
        NoticeReason.ASKED,
        until,
    )
    assert this.bell.said[said:] == [] and this.phone is not None and this.phone.rung == []


async def test_the_question_of_a_project_closed_to_the_phone_does_not_ring_there() -> None:
    this = there()
    project = await this.chosen()
    await this.says(project, HERE)
    await this.says(project, PhoneSet(open=False, by=TOMMASO.id))
    said = len(this.bell.said)
    await this.yes(project)
    await waits(this, project)
    (one,) = await noticed(this, project)
    assert (one.outcome, one.reason) == (NoticeOutcome.KEPT, NoticeReason.NO_PHONE)
    assert this.bell.said[said:] == [] and this.phone is not None and this.phone.rung == []


async def comes_back(this: Rig, project: ProjectId, task: Task) -> list[Any]:
    """The two questions of one task, as they happen: the user says yes while the Mac wants for its
    charge, the hour of that yes goes by (M4.3b, ADR 0090 §1), the charge is there again, and the
    same task asks again."""
    this.wanting = ErrorMetadata(code=BATTERY_LOW, message="the battery is at 9 %")
    await says_yes(this, task)
    await this.later(hours=1)
    this.wanting = None
    await this.later(minutes=1)
    assert (await waits(this, project)).id == task.id, "the task is the same"
    both = list(await this.w.approvals.for_task(task.id))
    assert [one.status for one in both] == [ApprovalStatus.GRANTED, ApprovalStatus.PENDING]
    return both


async def asked_of(this: Rig, project: ProjectId) -> list[Any]:
    facts = await this.facts(project)
    return [one.approval_id for one in facts if isinstance(one, SendingAsked)]


async def test_a_question_that_comes_back_is_another_question_and_rings_again() -> None:
    """Decision 187: it came back in silence, because its fact named the task and not the
    approval, and the notice of that fact had been given."""
    this = there()
    project = await this.chosen()
    await this.says(project, HERE)
    rung = len(this.bell.said)
    this.sessions.answers = [ShortAnswer("NOW - aspetta il suo sì", "0.01")] * 2
    await this.yes(project)
    before, now = await comes_back(this, project, await waits(this, project))
    assert await asked_of(this, project) == [before.id, now.id]
    first, second = await noticed(this, project)
    assert (first.outcome, second.outcome) == (NoticeOutcome.RANG, NoticeOutcome.RANG)
    assert first.about != second.about
    assert this.bell.said[rung:] == ["project_waits_for_you"] * 2
    assert this.phone is not None and this.phone.rung == []
    for _ in range(10):
        await this.later(minutes=1)
    assert await asked_of(this, project) == [before.id, now.id], "one question, one fact"
    assert len(await noticed(this, project)) == 2, "and one notice"
    assert this.bell.said[rung:] == ["project_waits_for_you"] * 2


@pytest.mark.parametrize("private", [True, False], ids=["a policy could do", "none is enough"])
@pytest.mark.parametrize("at", [0, 1], ids=["the push", "the pull request"])
async def test_a_question_that_comes_back_says_again_whether_a_policy_could_do(
    private: bool, at: int
) -> None:
    """It decides who may answer (ADR 0085 §2). A question that lost it would be nobody's from
    away — and one that said a policy could do would let the phone say yes to what is the Mac's."""
    this = there()
    this.host.private = private
    project, task = await asking(this)
    for _ in range(at):
        await says_yes(this, task)
        task = await waits(this, project)
    before, now = (one.metadata["asked"] for one in await comes_back(this, project, task))
    assert now["beyond"] == before["beyond"] and (now["beyond"] == "") is private
    assert list(now["why"]) == [EXPIRED, *before["why"]]


async def test_what_becomes_public_while_the_yes_waits_is_the_mac_s_when_it_comes_back() -> None:
    """What the new question says is read when it is asked, and never copied from the first."""
    this = there()
    project, task = await asking(this)
    this.host.private = False
    before, now = (one.metadata["asked"] for one in await comes_back(this, project, task))
    assert before["beyond"] == "" and "the repository is public" in now["beyond"]


async def test_a_question_that_comes_back_while_somebody_else_walks_its_task_is_told_too() -> None:
    """Who runs the task by hand makes it ask again out of the walks of the room, which finds it."""
    this = there()
    project, task = await asking(this)
    (before,) = await this.w.approvals.for_task(task.id)
    again = before.model_copy(update={"id": ApprovalId(uuid4())})
    await this.w.approvals.respond(
        before.id, status=ApprovalStatus.GRANTED, responded_by=TOMMASO.id, now=this.w.now
    )
    await this.w.approvals.add(again)  # built by hand, as above
    for _ in range(3):
        await this.later(minutes=1)
    assert await asked_of(this, project) == [before.id, again.id]
    assert len(await noticed(this, project)) == 2


@pytest.mark.parametrize(
    ("said", "outcome", "reason"),
    [
        ("tonight", NoticeOutcome.LATER, NoticeReason.ASKED),
        ("closed", NoticeOutcome.KEPT, NoticeReason.NO_PHONE),
    ],
)
async def test_what_holds_for_a_notice_holds_for_a_question_that_comes_back(
    said: str, outcome: NoticeOutcome, reason: NoticeReason
) -> None:
    this = there()
    project, task = await asking(this)
    rung = len(this.bell.said)
    wish = NoticeWish(rings=None, quiet_until=this.w.now + timedelta(hours=8))
    quiet = NoticeWished(words="stanotte no", wish=wish, by=TOMMASO.id)
    await this.says(project, PhoneSet(open=False, by=TOMMASO.id) if said == "closed" else quiet)
    await comes_back(this, project, task)
    _, again = await noticed(this, project)
    assert (again.outcome, again.reason) == (outcome, reason)
    assert this.bell.said[rung:] == [] and this.phone is not None and this.phone.rung == []


@pytest.mark.parametrize("fact", [HALTED, RepositoryNamed(repository=None, by=TOMMASO.id)])
async def test_what_takes_the_question_away_takes_the_one_that_is_there_now(fact: Any) -> None:
    this = there()
    project, task = await asking(this)
    _, now = await comes_back(this, project, task)
    await this.says(project, fact)
    assert (await this.w.repository.get(task.id)).state is TaskState.CANCELLED
    assert this.host.did == [] and await move_of(this, project) != ASKS
    assert (await asked_of(this, project))[-1] == now.id


# A yes the Mac holds ----------------------------------------------------------------------------


async def told(this: Rig, project: ProjectId) -> list[Noticed]:
    return [one for one in await this.facts(project) if isinstance(one, Noticed)]


@pytest.mark.parametrize("why", OF_THE_GROUND, ids=lambda one: str(one.code))
@pytest.mark.parametrize("at", [0, 1], ids=["the push", "the pull request"])
async def test_a_yes_the_mac_holds_is_said_and_told_once_and_the_question_is_what_calls(
    at: int, why: ErrorMetadata
) -> None:
    """Decision 215. The project went on asking for the yes it had, for as long as the Mac was
    held: nothing said why, nobody was told, and the yes ran out in silence."""
    this = there()
    project, task = await asking(this)
    for _ in range(at):
        await says_yes(this, task)
        task = await waits(this, project)
    before, did = len(await told(this, project)), list(this.host.did)
    this.wanting = why
    await this.later(minutes=7)  # the notice is of the yes, and not of when it was asked
    given = this.w.now
    await says_yes(this, task)
    ends = given + timedelta(hours=1)

    async def said(over: bool) -> None:
        one = said_of(await this.room.standing(project))
        assert (one.state, one.needs) == (State.WAITS, None)
        assert (one.reason, one.why) == (why.code, why.message), "what holds it, as ever"
        assert one.yes == Yes(given=given, until=ends, over=over)
        (hold,) = (await told(this, project))[before:]
        assert (hold.what, hold.card.since) == (NoticeWhat.MACHINE, given)

    await said(over=False)
    await this.later(minutes=59, seconds=59)
    await said(over=False)
    await this.later(seconds=1)  # at the instant it ends it is over
    await said(over=True)
    for _ in range(71):
        await this.later(hours=1)
        await said(over=True)
    assert this.host.did == did and await asked_of(this, project) != []
    rung = len(this.bell.said)
    this.wanting = None
    await this.later(minutes=1)
    assert (await waits(this, project)).id == task.id
    now = said_of(await this.room.standing(project))
    assert (now.state, now.needs, now.yes) == (State.WAITS_FOR_YOU, Needed.SENDING, None)
    assert this.bell.said[rung:] == ["project_waits_for_you"], "the question is what calls"
    *_, back = await told(this, project)
    assert back.what is NoticeWhat.SENDING and len(await told(this, project)) == before + 2
    await says_yes(this, task)
    assert len(this.host.did) == len(did) + 1


async def test_a_yes_that_is_held_goes_by_itself_while_it_lasts() -> None:
    this = there()
    project, task = await asking(this)
    (this.wanting, *_) = OF_THE_GROUND
    await says_yes(this, task)
    await this.later(minutes=30)
    this.wanting = None
    await this.later(minutes=1)
    assert [one[0] for one in this.host.did] == ["push"]


async def test_what_the_user_asked_of_the_bell_holds_for_a_yes_the_mac_holds() -> None:
    this = there()
    project, task = await asking(this)
    wish = NoticeWish(rings=NoticeWhat.MACHINE.voice)
    await this.says(project, NoticeWished(words="avvisami", wish=wish, by=TOMMASO.id))
    rung = len(this.bell.said)
    (this.wanting, *_) = OF_THE_GROUND
    await says_yes(this, task)
    for _ in range(3):
        await this.later(hours=1)
    assert this.bell.said[rung:] == ["project_on_hold"]


async def test_what_holds_a_yes_is_not_forgotten_while_it_is_looked_at_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every minute the room looks again. A page that is read in that moment said that the work was
    about to go on, with the Mac held."""
    this = there()
    project, task = await asking(this)
    (this.wanting, *_) = OF_THE_GROUND
    await says_yes(this, task)
    seen: list[object] = []
    read = this.w.approvals.for_task

    async def meanwhile(asked: TaskId) -> Any:
        seen.append(this.room._held.get(project))  # noqa: SLF001
        return await read(asked)

    monkeypatch.setattr(this.w.approvals, "for_task", meanwhile)
    await this.later(minutes=1)
    assert seen and all(one == this.wanting for one in seen)
    this.wanting = None
    await this.later(minutes=1)
    assert project not in this.room._held  # noqa: SLF001


async def says(this: Rig, task: Task, status: ApprovalStatus) -> None:
    """The answer, written and told to the engine, and the room did not look yet."""
    asked = (await this.w.approvals.for_task(task.id))[-1]
    said = await this.w.approvals.respond(
        asked.id, status=status, responded_by=TOMMASO.id, now=this.w.now
    )
    await this.w.engine.approve(task.id, said)


async def test_what_held_a_yes_is_not_said_any_more_when_nothing_does(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What holds is kept from one look to the next, and it is let go in every way out of that
    wait: the work that goes, the question that comes back, a stop, somebody else at work."""

    async def held(this: Rig) -> tuple[ProjectId, Task]:
        project, task = await asking(this)
        (this.wanting, *_) = OF_THE_GROUND
        await says_yes(this, task)
        assert (await this.room.standing(project)).held == this.wanting
        this.wanting = None
        return project, task

    this = there()  # it goes: while GitHub is asked, before the leg is there, it is about to
    project, task = await held(this)
    seen, look = [], this.room._through  # noqa: SLF001

    async def going(*asked: Any) -> bool:
        seen.append(said_of(await this.room.standing(project)).state)
        return await look(*asked)

    monkeypatch.setattr(this.room, "_through", going)
    await this.later(minutes=1)
    assert set(seen) == {State.WORKING}

    this = there()  # the question is back, and its yes finds nothing of the wait before
    project, task = await held(this)
    await this.later(hours=1)
    assert (await waits(this, project)).id == task.id
    await says(this, task, ApprovalStatus.GRANTED)
    assert said_of(await this.room.standing(project)).state is State.WORKING

    this = there()  # they stopped its task, and that is a stop of the project
    project, task = await held(this)
    await this.w.engine.cancel(task.id, reason="no more")
    await this.later(minutes=1)
    now = said_of(await this.room.standing(project))
    assert (now.state, now.reason, now.why) == (State.STOPPED, None, "")

    this = there()  # somebody walks it from another place
    project, task = await held(this)
    this.room._running.add(task.id)  # noqa: SLF001
    await this.later(minutes=1)
    assert said_of(await this.room.standing(project)).state is State.WORKING


async def test_with_a_process_of_before_still_alive_a_yes_is_said_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The room looks at nothing of the project until that process is over: not even at the answer,
    which it reads after."""
    this = there()
    project, task = await asking(this)
    await says(this, task, ApprovalStatus.GRANTED)
    again = this.reborn()
    again.sessions.left, alive = (project,), {project}

    async def stop(one: ProjectId) -> bool:
        return one not in alive

    monkeypatch.setattr(again.sessions, "stop", stop)
    assert await again.room.close_orphans() == ()
    assert await again.room.at_start() == (project,)
    await again.quiet()
    now = said_of(await again.room.standing(project))
    assert (now.state, now.needs, now.reason) == (State.WAITS, None, NOT_CLOSED)
    assert now.yes is not None and not now.yes.over
    alive.clear()
    again.sessions.commits = [TakenWork(commit("3"))]
    await again.later(minutes=1)
    assert [one[0] for one in this.host.did] == ["push"]


# The checks, and the end -------------------------------------------------------------------------


async def through(this: Rig, project: ProjectId) -> None:
    """A yes to whatever ELA asks of GitHub, until it asks nothing more."""
    for _ in range(9):
        if await move_of(this, project) != ASKS:
            return
        await says_yes(this, await waits(this, project))
    raise AssertionError("it asks for ever")


async def test_the_checks_of_the_commit_say_yes_and_the_stage_is_closed() -> None:
    this = there()
    this.sessions.starting = (CI,)
    this.host.running = [(), (run(None),), green("push", "pull_request")]
    project, _ = await asking(this)
    await through(this, project)
    checked = [one for one in await this.facts(project) if isinstance(one, RemoteChecked)]
    assert [one.says for one in checked[:1]] == [RemoteSays.PASSED]
    # Beside the push and the pull request it only waits for a stop: these are the looks.
    assert [one for one in this.sessions.waited if one < 60] == [20.0, 20.0]
    assert this.sessions.read_for[0] == (commit("2"), f"ela/{project}", "main")


async def test_a_no_of_github_goes_back_to_the_session_once_with_the_job_that_failed() -> None:
    this = there(planned(), done(), judged(), done(), judged())
    this.sessions.starting = (CI,)
    this.host.running = [(run("failure"), run("success", "pull_request", 2))]
    this.host.jobs = {1: ("build, at the step «npm test»",)}
    project, _ = await asking(this)
    await through(this, project)
    said = next(one for one in await this.facts(project) if isinstance(one, RemoteChecked))
    assert said.says is RemoteSays.FAILED
    assert said.failed == (f"{CI.path}: build, at the step «npm test»",)
    assert "build, at the step «npm test»" in this.sessions.legs[3].prompt


async def test_the_yes_to_the_whole_diff_takes_the_mark_away_and_merges_nothing() -> None:
    this = there()
    project, _ = await asking(this)
    await through(this, project)
    await this.answer(FINE)
    await through(this, project)
    closed = await this.last(project, StageClosed)
    assert closed.stage == 2 and await move_of(this, project) == Over(Rest.DONE)
    assert this.host.words[1][0].startswith(IN_PROGRESS)
    many = len(this.host.did)
    await this.says(project, WholeApproved(commit=commit("0"), by=TOMMASO.id))
    assert await move_of(this, project) == Over(Rest.DONE)  # it is of another commit
    await this.says(project, WholeApproved(commit=closed.commit, by=TOMMASO.id))
    await through(this, project)
    assert not this.host.words[1][0].startswith(IN_PROGRESS)
    assert [one[0] for one in this.host.did[many:]] == ["set_words"]
    assert await move_of(this, project) == Over(Rest.DONE)


async def test_a_pull_request_somebody_closed_is_followed_by_another_that_says_so() -> None:
    this = there()
    project, _ = await asking(this)
    await says_yes(this, await waits(this, project))
    await says_yes(this, await waits(this, project))
    this.host.closes()
    await through(this, project)
    opened = [one for one in await this.facts(project) if isinstance(one, PullRequestSet)]
    assert [(one.pull_request, one.before) for one in opened if one.opened] == [(1, None), (2, 1)]


# At the same moment -----------------------------------------------------------------------------


async def test_the_repository_changes_while_the_question_is_composed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    this = there()
    project = await this.chosen()
    await this.says(project, HERE)
    pull, other = this.host.pull, RepositoryNamed(repository="me/other", by=TOMMASO.id)

    async def meanwhile(name: str, *asked: str) -> Any:
        found = await pull(name, *asked)
        if name == "me/page":
            await this.room.take(project, other, TOMMASO)
            this.host.name = "me/other"
        return found

    monkeypatch.setattr(this.host, "pull", meanwhile)
    await this.yes(project)
    legs = [one for one in await this.legs_of(project) if "github" in one.goal]
    assert [one.state for one in legs] == [TaskState.CANCELLED, TaskState.WAITING_APPROVAL]
    (question,) = await this.w.approvals.for_task(legs[1].id)
    assert question.targets[1] == "github.com/me/other"


async def test_a_change_said_while_the_question_of_a_push_is_composed_takes_it_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    this = there(*ROAD, planned())
    project = await this.chosen()
    await this.says(project, HERE)
    pull, change = this.host.pull, ChangeAsked(by=TOMMASO.id, words="tre pagine")
    said: list[ChangeAsked] = []

    async def meanwhile(name: str, *asked: str) -> Any:
        if not said:
            said.append(change)
            await this.room.take(project, change, TOMMASO)
        return await pull(name, *asked)

    monkeypatch.setattr(this.host, "pull", meanwhile)
    await this.yes(project)
    assert said == [change], "it was said while the question was composed"
    (leg,) = [one for one in await this.legs_of(project) if "github" in one.goal]
    assert leg.state is TaskState.CANCELLED and this.host.did == []


async def test_another_repository_ends_what_goes_to_the_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The yes was to that place. A session is no matter of where the work goes, and works on."""
    this = there()
    project, _ = await asking(this)
    this.sessions.waiting = asyncio.Event()  # nothing ends a wait but a stop

    async def without_an_end(*asked: Any) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(this.host, "push", without_an_end)
    await says_yes(this, await waits(this, project))
    assert (await this.room.standing(project)).going is not None
    this.host.name = "me/other"
    await this.says(project, RepositoryNamed(repository="me/other", by=TOMMASO.id))
    assert await last_end(this, project) == SESSION_STOPPED
    assert not any(isinstance(one, WorkPushed) for one in await this.facts(project))


async def test_another_repository_lets_a_session_work_on() -> None:
    this = there()
    project = await this.chosen()
    this.sessions.held = asyncio.Event()
    await this.yes(project)
    await this.says(project, HERE)
    going = (await this.room.standing(project)).going
    assert going is not None and going.trade is LegTrade.WORK and this.sessions.stopped == []


async def test_the_user_stops_the_project_while_the_fact_of_the_question_is_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    this = there()
    project = await this.chosen()
    await this.says(project, HERE)
    note = this.projects.note

    async def meanwhile(event: Any) -> None:
        if isinstance(event.fact, SendingAsked):
            await note(event.model_copy(update={"id": UUID(int=77), "fact": HALTED}))
        await note(event)

    monkeypatch.setattr(this.projects, "note", meanwhile)
    await this.yes(project)
    leg = (await this.legs_of(project))[-1]
    assert leg.state is TaskState.CANCELLED and await move_of(this, project) == Over(Rest.HALTED)


async def test_who_runs_the_task_by_hand_is_waited_for_and_the_leg_is_one() -> None:
    this = there()
    project, task = await asking(this)
    (one,) = await this.w.approvals.for_task(task.id)
    said = await this.w.approvals.respond(
        one.id, status=ApprovalStatus.GRANTED, responded_by=TOMMASO.id, now=this.w.now
    )
    await this.w.engine.approve(task.id, said)
    this.room._running.add(task.id)  # noqa: SLF001
    this.room.wake(project)
    await this.quiet()
    assert this.host.did == [] and await move_of(this, project) == ASKS
    await this.w.runner.run(task.id)
    this.room._running.discard(task.id)  # noqa: SLF001
    await this.later(minutes=1)
    assert [one[0] for one in this.host.did] == ["push"]
    assert (await waits(this, project)).id != task.id


async def test_a_task_somebody_walks_is_left_to_them() -> None:
    this = there()
    project, task = await asking(this)
    this.room._running.add(task.id)  # noqa: SLF001
    await this.says(project, HALTED)
    assert (await this.w.repository.get(task.id)).state is TaskState.WAITING_APPROVAL


async def test_the_mac_wants_for_something_and_the_yes_waits_for_it() -> None:
    this = there()
    project, task = await asking(this)
    this.wanting = ErrorMetadata(code=BATTERY_LOW, message="the battery is at 9 %")
    await says_yes(this, task)
    assert this.host.did == [] and (await this.room.standing(project)).held is not None
    this.wanting = None
    await this.later(minutes=2)
    assert [one[0] for one in this.host.did] == ["push"]


async def test_a_question_that_was_over_at_a_restart_is_told() -> None:
    this = there()
    project, task = await asking(this)
    this.w.clock.advance(timedelta(days=3))
    await this.w.engine.recover()
    assert (await this.w.repository.get(task.id)).state is TaskState.EXPIRED
    again = this.reborn()
    await again.room.close_orphans()
    await again.room.at_start()
    await again.quiet()
    assert await last_end(again, project) == NOT_ANSWERED


async def test_a_task_that_ended_without_a_no_is_a_leg_that_did_not_begin() -> None:
    this = there()
    project, task = await asking(this)
    (one,) = await this.w.approvals.for_task(task.id)
    said = await this.w.approvals.respond(
        one.id, status=ApprovalStatus.GRANTED, responded_by=TOMMASO.id, now=this.w.now
    )
    await this.w.engine.approve(task.id, said)
    await this.w.engine.start(task.id)
    await this.w.engine.fail(task.id, ErrorMetadata(code="x", message="y"))
    this.room.wake(project)
    await this.quiet()
    ended = await this.last(project, LegEnded)
    assert ended.code == SESSION_BROKE and "FAILED" in ended.message and this.host.did == []


async def test_what_was_asked_is_not_what_comes_next_any_more(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another ELA asked it, and this one reads the project otherwise."""
    this = there()
    project, task = await asking(this)
    this.sessions.commits = [TakenWork(commit("2"))]
    again = this.reborn()
    (one,) = await this.w.approvals.for_task(task.id)
    asked = SendingAsked(trade=LegTrade.PULL_REQUEST, task_id=task.id, approval_id=one.id)
    await again.room._legs.note(project, asked)  # noqa: SLF001
    await again.room.at_start()
    await again.quiet()
    facts = await again.facts(project)
    codes = [one.code for one in facts if isinstance(one, LegEnded)]
    assert SENDING_CHANGED in codes and this.host.did == []
    assert (await again.w.repository.get(task.id)).state is TaskState.CANCELLED


async def test_an_answer_that_finds_nothing_asked_reads_the_project_again() -> None:
    this = there()
    project = await this.chosen()
    assert await this.room._answered(await this.projects.get(project))  # noqa: SLF001


# The doors the tools use ------------------------------------------------------------------------


async def test_what_would_leave_is_read_only_for_the_leg_that_comes_next() -> None:
    this = there()
    project, task = await asking(this)
    yes = Agreed("me/page", f"ela/{project}", task=task.id)
    seen = await this.room.sending(project, GITHUB_PUSH, yes)
    assert isinstance(seen, Sending) and seen.commit == commit("2")
    for found in (
        await this.room.sending(project, GITHUB_PULL_REQUEST, yes),
        await this.room.sending(project, GITHUB_PUSH, replace(yes, repository="me/other")),
        await this.room.sending(ProjectId(UUID(int=5)), GITHUB_PUSH, yes),
    ):
        assert isinstance(found, ErrorMetadata) and found.code == PROJECT_NOT_NOW
    await this.room.stopped()
    closing = await this.room.sending(project, GITHUB_PUSH, yes)
    assert isinstance(closing, ErrorMetadata) and closing.code == SESSION_STOPPED


READS = 3
"""How many times the facts are read before a question is composed: the test counts them."""


@pytest.mark.parametrize("read", range(READS))
@pytest.mark.parametrize(
    ("trade", "fact"),
    [
        (GITHUB_PULL_REQUEST, ChangeAsked(by=TOMMASO.id, words="tre pagine")),
        (GITHUB_PULL_REQUEST, RepositoryNamed(repository=None, by=TOMMASO.id)),
        (GITHUB_PUSH, RepositoryNamed(repository=None, by=TOMMASO.id)),
    ],
    ids=["a change, and the words", "no repository, and the words", "no repository, and a push"],
)
async def test_what_the_user_says_while_the_question_is_read_is_a_refusal_and_no_error(
    fact: Any, read: int, trade: CapabilityId, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The facts are read more than once, and the user may speak between two of them: whichever it
    is, the question is not composed, and says so. One of a push that a change overtakes is
    composed, and taken back with what they said."""
    this = there()
    project, task = await asking(this)
    if trade == GITHUB_PULL_REQUEST:
        await says_yes(this, task)
        task = await waits(this, project)
    yes = Agreed("me/page", f"ela/{project}", task=task.id)
    events, reads, says = this.projects.events, 0, False

    async def meanwhile(asked: ProjectId) -> Any:
        nonlocal reads
        if says and reads == read:
            now = this.w.clock.now()
            one = ProjectEvent(id=ProjectEventId(uuid4()), project_id=project, at=now, fact=fact)
            await this.projects.note(one)
        reads += 1
        return await events(asked)

    monkeypatch.setattr(this.projects, "events", meanwhile)
    assert isinstance(await this.room.sending(project, trade, yes), Sending) and reads == READS
    reads, says = 0, True
    found = await this.room.sending(project, trade, yes)
    assert reads > read, "it was said"
    assert isinstance(found, ErrorMetadata) and found.code in (PROJECT_NOT_NOW, SENDING_CHANGED)


async def test_the_work_leaves_by_the_project_s_own_steps_and_by_no_other_plan() -> None:
    """A plan written by hand, or by the Planner, with the right place in it: its question would be
    a second one, told to a phone the project is closed to, and the first would wait for ever."""
    this = there()
    project, task = await asking(this)
    mother = (await this.projects.get(project)).task_id
    place = github_place(project, "me/page", f"ela/{project}")
    alone = await this.w.engine.create(this.w.intent())
    beside = await this.w.engine.create_child(mother, key="by hand", goal="send it")
    another = await this.w.engine.create_child(alone.id, key="a leg", goal="send it")
    by = {another.id: PlanAuthorKind.ROOM}  # made by the room, and of something else
    for one in (alone, beside, another):
        await this.w.engine.start_planning(one.id)
        mine = await this.w.repository.plan(task.id)
        (step,) = mine.steps
        by_hand = mine.model_copy(
            update={
                "id": PlanId(uuid4()),
                "task_id": one.id,
                "goal": one.goal,
                "author": PlanAuthor(by=by.get(one.id, PlanAuthorKind.HAND)),
                "steps": (step.model_copy(update={"id": StepId(uuid4()), "arguments": place}),),
            }
        )
        await this.w.engine.plan(one.id, by_hand)
    yes = Agreed("me/page", f"ela/{project}")
    for whose in (None, TaskId(UUID(int=5)), alone.id, beside.id, another.id):
        found = await this.room.sending(project, GITHUB_PUSH, replace(yes, task=whose))
        assert isinstance(found, ErrorMetadata) and found.code == PROJECT_NOT_NOW, whose
        gone = await this.room.leg(project, GITHUB_PUSH, FakeStop(), replace(yes, task=whose))
        assert isinstance(gone, ErrorMetadata) and gone.code == PROJECT_NOT_NOW, whose
    assert this.host.did == [] and await move_of(this, project) == ASKS
    await says_yes(this, task)
    assert [one[0] for one in this.host.did] == ["push"], "and the one that was asked still goes"


@pytest.mark.parametrize("status", [ApprovalStatus.GRANTED, ApprovalStatus.REJECTED])
async def test_an_answer_that_was_written_and_not_heard_is_no_silence(
    status: ApprovalStatus,
) -> None:
    """ELA died between the store and the engine: nobody lists that question any more."""
    this = there()
    project, task = await asking(this)
    (one,) = await this.w.approvals.for_task(task.id)
    await this.w.approvals.respond(one.id, status=status, responded_by=TOMMASO.id, now=this.w.now)
    this.room.wake(project)
    await this.quiet()
    assert (await this.w.repository.get(task.id)).state is TaskState.WAITING_APPROVAL
    assert await move_of(this, project) == ASKS, "it may be on its way at this very moment"
    again = this.reborn()
    await again.room.close_orphans()
    await again.room.at_start()
    await again.quiet()
    await again.later(minutes=2)
    if status is ApprovalStatus.GRANTED:
        assert [did[0] for did in this.host.did] == ["push"]
    else:
        assert this.host.did == []
        refused = await again.last(project, SendingRefused)
        assert (refused.trade, refused.by) == (LegTrade.PUSH, str(TOMMASO.id))
        assert (await again.w.repository.get(task.id)).state is TaskState.DENIED
    ends = [one.code for one in await again.facts(project) if isinstance(one, LegEnded)]
    assert NOT_ANSWERED not in ends


async def test_the_whole_diff_is_the_one_the_yes_is_to(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second stage passed ELA's check, and was taken off the roadmap before it was sent."""
    less = PLAN.model_copy(update={"stages": PLAN.stages[:1]})
    this = there(planned(), done(), judged(), done("second"), judged(), planned(less))
    project, task = await asking(this)
    await says_yes(this, task)
    await says_yes(this, await waits(this, project))
    await this.says(project, ChangeAsked(words="togli la seconda", by=TOMMASO.id))
    await this.yes(project)
    waiting = whole_to_approve(await this.room.standing(project))
    assert waiting == commit("2") != passed_last((await this.room.standing(project)).events)
    seen, diff = [], this.sessions.diff

    async def of_which(one: ProjectId, commit: str | None, *, whole: bool) -> Any:
        seen.append((commit, whole))
        return await diff(one, commit, whole=whole)

    monkeypatch.setattr(this.sessions, "diff", of_which)
    await this.room.diff(project, whole=True)
    assert seen == [(waiting, True)]


async def test_a_policy_is_for_a_private_repository_of_a_project_and_no_other() -> None:
    this = there()
    project = await this.chosen()
    yes = Agreed("me/page", f"ela/{project}")

    async def code() -> str | None:
        wrong = await this.room.may_go(project, yes)
        return None if wrong is None else wrong.code

    assert await code() == PROJECT_NOT_NOW  # no repository was named
    await this.says(project, HERE)
    assert await code() is None
    for other in (replace(yes, repository="me/other"), replace(yes, branch="ela/other")):
        wrong = await this.room.may_go(project, other)
        assert wrong is not None and wrong.code == PROJECT_NOT_NOW, "the facts name another place"
    this.host.private = False
    assert await code() == GITHUB_REFUSED
    this.host.wrong["repository"] = ErrorMetadata(code=GITHUB_KEY, message="over")
    assert await code() == GITHUB_KEY
    nobody = await this.room.may_go(ProjectId(UUID(int=5)), yes)
    assert nobody is not None and nobody.code == PROJECT_NOT_NOW


async def test_the_tasks_of_a_project_are_its_room_s_to_tell_and_one_nobody_reads_keeps_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    this = there()
    project, task = await asking(this)
    other = await this.w.engine.create(this.w.intent())

    async def nothing(_: ProjectId) -> Any:
        raise ValueError("a newer ELA wrote it")

    monkeypatch.setattr(this.projects, "events", nothing)
    assert await this.room.tells(task) and not await this.room.tells(other)
    assert [one.id for one in await this.reborn().room.close_orphans()] == [task.id]


# Under a policy of the user's -------------------------------------------------------------------


async def with_a_policy(
    this: Rig, capability: Any = GITHUB_PUSH, repository: str = "me/page"
) -> tuple[ProjectId, Authorization]:
    """A project with a repository, and a policy for its place."""
    project = await this.chosen()
    await this.says(project, HERE)
    place = github_place(project, repository, f"ela/{project}")
    policy = authorization_from_policy(
        PolicyRequest(capability, tuple(str(one) for one in place.values()), {}, 30),
        catalogue=production_catalogue(),
        granted_by=TOMMASO.id,
        now=this.w.now,
        authorization_id=AuthorizationId(UUID(int=909)),
    )
    await this.w.store.grant(policy)
    return project, policy


async def asked_for(this: Rig, project: ProjectId) -> Any:
    """What the question of the leg that waits says of itself."""
    (one,) = await this.w.approvals.for_task((await waits(this, project)).id)
    return one.capability_id, one.metadata["asked"]


async def test_under_a_policy_the_work_goes_and_nobody_is_asked() -> None:
    this = there()
    project, policy = await with_a_policy(this)
    await this.yes(project)
    assert [one[0] for one in this.host.did] == ["push"]
    assert await this.w.store.uses(policy.id) == 1
    assert (await asked_for(this, project))[0] == GITHUB_PULL_REQUEST  # it is of the push alone


async def test_a_public_repository_asks_whatever_the_policy_says() -> None:
    this = there()
    project, policy = await with_a_policy(this)
    this.host.private = False
    await this.yes(project)
    capability, asked = await asked_for(this, project)
    assert capability == GITHUB_PUSH and this.host.did == []
    assert "is not enough for this call: the repository is public" in asked["why"][0]
    assert await this.w.store.uses(policy.id) == 0
    await says_yes(this, await waits(this, project))
    assert [one[0] for one in this.host.did] == ["push"]


async def test_the_words_of_a_public_pull_request_ask_too() -> None:
    this = there()
    project, _ = await with_a_policy(this, GITHUB_PULL_REQUEST)
    this.host.private = False
    await this.yes(project)
    await says_yes(this, await waits(this, project))
    capability, asked = await asked_for(this, project)
    assert capability == GITHUB_PULL_REQUEST and "repository is public" in asked["why"][0]


async def test_the_user_s_own_commits_ask_until_they_are_there_and_then_no_more() -> None:
    this = there()
    project, policy = await with_a_policy(this)
    this.sessions.sends = ToSend(3, yours=2, first="f" * 40, last="e" * 40)
    await this.yes(project)
    _, asked = await asked_for(this, project)
    assert "2 commits of yours from before ELA began leave with it" in asked["why"][0]
    assert f"from {'f' * 40} to {'e' * 40}" in asked["does"]
    await says_yes(this, await waits(this, project))
    assert await this.w.store.uses(policy.id) == 0
    this.sessions.sends = ToSend(1)
    await says_yes(this, await waits(this, project))  # the pull request
    assert [one[0] for one in this.host.did].count("push") == 2
    assert await this.w.store.uses(policy.id) == 1


async def test_a_policy_for_another_repository_covers_nothing_here() -> None:
    this = there()
    project, policy = await with_a_policy(this, repository="me/other")
    await this.yes(project)
    capability, _ = await asked_for(this, project)
    assert capability == GITHUB_PUSH and await this.w.store.uses(policy.id) == 0


async def test_it_becomes_public_between_the_look_and_the_push(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The second defence: the executor saw it private, and the tool does not."""
    this = there()
    project, _ = await with_a_policy(this)
    leg = this.room.leg

    async def later(*told: Any) -> Any:
        if told[1] == GITHUB_PUSH:
            this.host.private = False
        return await leg(*told)

    monkeypatch.setattr(this.room, "leg", later)
    await this.yes(project)
    assert this.host.did == [] and await last_end(this, project) == SENDING_CHANGED
