"""Where the work of a project stands on GitHub, and what its checks say (M14.7, ADR 0085 §5-§8).

Pure. The state is read from the facts after the last time the user named a repository: naming it
again is how they say «begin again there», and nothing asked or refused before it counts. **No
word of the project or of a session is written on GitHub**: there a name after an at sign calls a
person, and «fixes» closes what somebody else opened.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

from ela.domain import (
    ChangeAsked,
    LegBegan,
    LegEnded,
    LegTrade,
    PlanApproved,
    ProjectClosed,
    ProjectEvent,
    ProjectFact,
    ProjectHalted,
    ProjectId,
    PullRequestSet,
    Question,
    QuestionCause,
    QuestionId,
    RemoteChecked,
    RemoteSays,
    RepositoryNamed,
    SendingAsked,
    SendingRefused,
    StageChecked,
    StageStopped,
    WholeApproved,
    WorkPushed,
)
from ela.ports import BRANCH_MOVED, RemoteRun, Starts, Workflow

__all__ = [
    "CHOICES",
    "FINISH_IN",
    "GO_ON_WITHOUT",
    "IN_PROGRESS",
    "LOOK_AT_THEM_AGAIN",
    "NOES",
    "OnGitHub",
    "START_IN",
    "TRY_AGAIN",
    "WITHOUT_GITHUB",
    "branch_of",
    "chosen",
    "judged",
    "on_github",
    "over_with",
    "pull_words",
    "pushed_last",
    "sending_asked",
]

START_IN: Final = timedelta(minutes=10)
"""How long ELA waits for a run to appear. Measured on 2026-12-27 on 48 pushes of ELA's own
repository: the longest took 31 seconds; ten times that, rounded up to five minutes (ADR 0085
§8)."""
FINISH_IN: Final = timedelta(hours=1)
"""How long the checks have, from the push or from the pull request that starts them (decision
62)."""

GO_ON_WITHOUT: Final = "go on without them"
LOOK_AT_THEM_AGAIN: Final = "look at them again"
TRY_AGAIN: Final = "try again"
WITHOUT_GITHUB: Final = "go on without GitHub"
CHOICES: Final = {
    QuestionCause.CHECKS_SILENT: (GO_ON_WITHOUT, LOOK_AT_THEM_AGAIN),
    QuestionCause.BRANCH_MOVED: (TRY_AGAIN, WITHOUT_GITHUB),
}
"""What ELA offers at each of its two questions about GitHub. These answers are for ELA alone: any
other is words for the session."""

IN_PROGRESS: Final = "[in lavoro] "
"""What the title of the pull request begins with until the user said yes to the whole diff."""
_TITLE: Final = "Il lavoro di ELA su un progetto"


def branch_of(project: ProjectId) -> str:
    """The one branch ELA writes for ``project``."""
    return f"ela/{project}"


@dataclass(slots=True)
class OnGitHub:
    """What happened there since the user named ``repository``."""

    repository: str
    off: bool = False
    """The user said no, or that it goes on without: nothing is sent and nothing is waited for."""
    no_pull: bool = False
    """They said no to the pull request alone."""
    pushed: WorkPushed | None = None
    pull: PullRequestSet | None = None
    checked: RemoteChecked | None = None
    """What the checks said of the work as it was checked last."""
    since: datetime | None = None
    """When the checks could begin: the push, or the pull request that came after it."""
    let_by: str | None = None
    """The commit the user let go on though its checks said nothing."""
    moved: bool = False
    """ELA's branch was found somewhere else, and the user was not asked yet."""
    approved: str | None = None
    """The commit whose whole diff the user said yes to."""

    @property
    def pull_is_open(self) -> bool:
        """Whether there is an open pull request of the branch, as far as ELA has seen."""
        if self.pull is not None:
            return self.pull.open
        return self.pushed is not None and self.pushed.pull_request is not None

    @property
    def wants_a_pull(self) -> bool:
        """Whether one has to be opened. **One that was closed is not opened again**, nor is
        another in its place, until there is something new to push."""
        return self.pull is None and not self.pull_is_open and not self.no_pull

    @property
    def says_it_goes_on(self) -> bool:
        """Whether there is an open one whose title still says that the work goes on."""
        ready = self.pull is not None and self.pull.ready
        return self.pull_is_open and not ready and not self.no_pull


def chosen(question: Question | None, cause: QuestionCause) -> str | None:
    """Which of ELA's choices the user gave, word for word but for the capitals and what is around
    it; ``None`` for words, and for a question with no answer."""
    given = "" if question is None else question.answer or ""
    plain = given.strip().strip(".").casefold()
    return next((one for one in CHOICES.get(cause, ()) if one.casefold() == plain), None)


def on_github(
    events: Sequence[ProjectEvent], questions: Mapping[QuestionId, Question]
) -> OnGitHub | None:
    """Where the work stands there; ``None`` when the user named no repository."""
    there: OnGitHub | None = None
    pushes: set[int] = set()
    for event in events:
        fact = event.fact
        if isinstance(fact, LegBegan) and fact.trade is LegTrade.PUSH:
            pushes.add(fact.number)
        if isinstance(fact, RepositoryNamed):
            there = None if fact.repository is None else OnGitHub(fact.repository)
        elif there is not None:
            _happened(there, event, questions, pushes)
    return there


def _happened(
    there: OnGitHub,
    event: ProjectEvent,
    questions: Mapping[QuestionId, Question],
    pushes: set[int],
) -> None:
    fact = event.fact
    if isinstance(fact, SendingRefused):
        if fact.trade is LegTrade.PULL_REQUEST:
            there.no_pull = True
        else:
            there.off = True
    elif isinstance(fact, WorkPushed):
        there.pushed, there.checked, there.since = fact, None, event.at
        if there.pull is not None and fact.pull_request != there.pull.pull_request:
            there.pull = None  # it was closed, or merged: what comes next is another one
    elif isinstance(fact, PullRequestSet):
        there.pull = fact
        if fact.opened:
            there.checked, there.since = None, event.at
    elif isinstance(fact, StageChecked):
        there.checked = None
    elif isinstance(fact, RemoteChecked):
        there.checked = fact
    elif isinstance(fact, WholeApproved):
        there.approved = fact.commit
    elif isinstance(fact, LegEnded) and fact.number in pushes:
        there.moved = fact.code == BRANCH_MOVED
    elif isinstance(fact, StageStopped) and fact.cause in CHOICES:
        _answered(there, fact, chosen(questions.get(fact.question_id), fact.cause))


def _answered(there: OnGitHub, asked: StageStopped, answer: str | None) -> None:
    there.moved = False
    if answer == WITHOUT_GITHUB:
        there.off = True
    elif answer == GO_ON_WITHOUT:
        there.let_by = asked.commit
    elif answer == LOOK_AT_THEM_AGAIN:
        there.checked = None


def pushed_last(events: Sequence[ProjectEvent], repository: str) -> str | None:
    """Where ELA left its branch in ``repository``, however many times it was named since."""
    commits = [
        one.fact.commit
        for one in events
        if isinstance(one.fact, WorkPushed)
        and one.fact.repository.casefold() == repository.casefold()
    ]
    return commits[-1] if commits else None


def sending_asked(events: Sequence[ProjectEvent]) -> SendingAsked | None:
    """What waits for the user's yes: the last that was asked, until something came after it that
    answers it or takes its reason away."""
    for event in reversed(events):
        fact = event.fact
        if isinstance(fact, SendingAsked):
            return fact
        if _settles(fact):
            return None
    return None


def over_with(events: Sequence[ProjectEvent]) -> bool:
    """Whether one of ``events`` takes away the reason of what was being asked before them."""
    return any(_settles(one.fact) for one in events)


def _settles(fact: ProjectFact) -> bool:
    return isinstance(
        fact,
        ChangeAsked
        | LegBegan
        | PlanApproved
        | ProjectClosed
        | ProjectHalted
        | RepositoryNamed
        | SendingRefused,
    )


# --- the checks ---------------------------------------------------------------------------------

NOES: Final = frozenset({"failure", "timed_out", "startup_failure"})
"""How GitHub says that a run did not pass."""
_NOTHING: Final = frozenset({"skipped", "neutral"})


def judged(
    workflows: Sequence[Workflow],
    runs: Iterable[RemoteRun],
    *,
    pulled: bool,
    waited: timedelta,
) -> tuple[RemoteSays, str, tuple[str, ...]] | None:
    """What the checks say, ELA's sentence and what did not start; ``None`` while there is something
    to wait for. ``pulled`` is whether the branch has an open pull request.

    **A yes needs everything**: every workflow that starts there has a run, every run is over, none
    is a no and at least one is a yes. Whatever is less than that is told as what it is."""
    here = {(one.workflow, one.event): one for one in runs}
    sure, maybe = _expected(workflows, pulled=pulled)
    if not here and not sure and not maybe:
        return RemoteSays.ABSENT, "there are none: no workflow of the work starts there", ()
    missing = [one for one in sure if one not in here]
    unsure = [one for one in maybe if one not in here]
    going = [one for one in here.values() if one.status != "completed"]
    if waited < START_IN and (missing or unsure):
        return None
    if waited < FINISH_IN and going:
        return None
    absent = tuple(
        f"{path}: {what}"
        for some, what in (
            (missing, "it starts there, and no run of it appeared"),
            (unsure, "it did not start: it may depend on which files changed"),
        )
        for path in sorted({path for path, _ in some})
    )
    says, why = _said([one.conclusion for one in here.values() if one not in going], going, missing)
    return says, why, absent


def _expected(
    workflows: Sequence[Workflow], *, pulled: bool
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """The runs that have to come, and the ones that may."""
    sure: list[tuple[str, str]] = []
    maybe: list[tuple[str, str]] = []
    for one in workflows:
        for event, starts in (("push", one.push), ("pull_request", one.pull_request)):
            if event == "pull_request" and not pulled:
                continue
            if starts is Starts.YES:
                sure.append((one.path, event))
            elif starts is Starts.PERHAPS:
                maybe.append((one.path, event))
    return sure, maybe


def _said(
    ended: Sequence[str | None], going: Sequence[RemoteRun], missing: Sequence[tuple[str, str]]
) -> tuple[RemoteSays, str]:
    if not NOES.isdisjoint(ended):
        return RemoteSays.FAILED, "the checks on GitHub did not pass"
    if going:
        return RemoteSays.NOT_FINISHED, "the checks on GitHub were not over in an hour"
    if missing:
        minutes = int(START_IN.total_seconds() // 60)
        return (
            RemoteSays.NOT_STARTED,
            f"a check that starts there did not appear on GitHub in {minutes} minutes",
        )
    if any(one != "success" and one not in _NOTHING for one in ended):
        return RemoteSays.UNDECIDED, "the checks on GitHub ended with neither a yes nor a no"
    if "success" in ended:
        return RemoteSays.PASSED, "the checks on GitHub passed"
    return RemoteSays.ABSENT, "there are none: none of the workflows did anything"


# --- the words of the pull request --------------------------------------------------------------


def pull_words(*, closed: int, stages: int, ready: bool, now: datetime) -> tuple[str, str]:
    """The title and the text: all of it ELA's, with numbers and a moment, and nothing else."""
    if ready:
        state = "La persona che l'ha chiesto ha letto il diff intero e ha detto di sì."
    else:
        state = "Il lavoro va avanti: finché il titolo comincia con «[in lavoro]», non è finito."
    text = "\n\n".join(
        (
            f"Tappe finite: {closed} di {stages}, alle {now:%H:%M} UTC del {now:%d/%m/%Y}.",
            state,
            "ELA non fonde nessuna pull request: il merge lo fa una persona.",
        )
    )
    return f"{'' if ready else IN_PROGRESS}{_TITLE}", text
