"""Where the work of a project stands on GitHub, and what its checks say (M14.7, ADR 0085 §5-§8).

Pure. The state is read from the facts after the last time the user named a repository: naming it
again is how they say «begin again there», and nothing asked or refused before it counts; what is
on GitHub from before — a pull request, its title — is there all the same. **No
word of the project or of a session is written on GitHub**: there a name after an at sign calls a
person, and «fixes» closes what somebody else opened.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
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
    visible,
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
    "of_ela",
    "on_github",
    "over_with",
    "pull_words",
    "pushed_last",
    "says_over",
    "sending_asked",
    "together",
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


def says_over(title: str) -> bool:
    """Whether the title of a pull request does not say that the work goes on."""
    return not title.startswith(IN_PROGRESS.strip())


def of_ela(events: Sequence[ProjectEvent], repository: str, number: int, title: str) -> bool:
    """Whether ELA opened that pull request: by its number, or by a title of ELA's — a leg that was
    cut may have opened one and written no fact. **Any other is somebody's**, with their words."""
    opened = {
        one.fact.pull_request
        for one in events
        if isinstance(one.fact, PullRequestSet)
        and one.fact.opened
        and one.fact.repository.casefold() == repository.casefold()
    }
    return number in opened or title.removeprefix(IN_PROGRESS) == _TITLE


def branch_of(project: ProjectId) -> str:
    """The one branch ELA writes for ``project``."""
    return f"ela/{project}"


@dataclass(slots=True)
class OnGitHub:
    """What happened there since the user named ``repository``, and what is there from before."""

    repository: str
    off: bool = False
    """The user said no, or that it goes on without: nothing is sent and nothing is waited for."""
    no_pull: bool = False
    """They said no to the pull request alone."""
    pushed: WorkPushed | None = None
    pull: PullRequestSet | None = None
    number: int | None = None
    """The open pull request of the branch, as far as ELA has seen."""
    over: bool = False
    """Its title does not say that the work goes on."""
    theirs: bool = False
    """Somebody else opened it: ELA writes nothing on it."""
    checked: RemoteChecked | None = None
    """What the checks said of the work as it was checked last."""
    since: datetime | None = None
    """When the checks could begin: the push, or the pull request that came after it."""
    let_by: str | None = None
    """The commit the user let go on though its checks said nothing."""
    moved: bool = False
    """ELA's branch was found somewhere else, and the user was not asked yet."""
    again: bool = False
    """The user said to try again: the work is sent though ELA sent it already."""
    approved: str | None = None
    """The commit whose whole diff the user said yes to."""

    @property
    def pull_is_open(self) -> bool:
        return self.number is not None

    @property
    def wants_a_pull(self) -> bool:
        """Whether one has to be opened. **One that was closed is not opened again**, nor is
        another in its place, until there is something new to push."""
        return self.pull is None and not self.pull_is_open and not self.no_pull

    @property
    def says_it_goes_on(self) -> bool:
        """Whether there is an open one of ELA's, whose title still says that the work goes on."""
        return self.pull_is_open and not (self.over or self.theirs or self.no_pull)

    @property
    def says_it_is_over(self) -> bool:
        """Whether there is an open one of ELA's, whose title says that nothing more is coming."""
        return self.pull_is_open and self.over and not self.theirs


def chosen(question: Question | None, cause: QuestionCause) -> str | None:
    """Which of ELA's choices the user gave, word for word but for the capitals and what is around
    it; ``None`` for words, and for a question with no answer."""
    given = "" if question is None else question.answer or ""
    plain = given.strip().strip(".").casefold()
    return next((one for one in CHOICES.get(cause, ()) if one.casefold() == plain), None)


def on_github(
    events: Sequence[ProjectEvent], questions: Mapping[QuestionId, Question]
) -> OnGitHub | None:
    """Where the work stands there; ``None`` when the user named no repository. **A fact that says
    of which repository it is counts for that one**, whatever was named meanwhile; and what a leg
    of before the name found or read is of before."""
    every: dict[str, OnGitHub] = {}
    there: OnGitHub | None = None
    legs: dict[int, LegTrade] = {}
    for event in events:
        fact = event.fact
        if isinstance(fact, RepositoryNamed):
            there, legs = _named(every, fact.repository), {}
        elif isinstance(fact, LegBegan):
            legs[fact.number] = fact.trade
        elif isinstance(fact, WorkPushed | PullRequestSet):
            its = every.get(fact.repository.casefold())
            if its is not None:
                _there_is(its, fact, event.at)
        elif there is not None:
            _happened(there, fact, questions, legs)
    return there


def _named(every: dict[str, OnGitHub], repository: str | None) -> OnGitHub | None:
    """What was asked and refused is over; **what is on GitHub stays as it is**, and so does the
    yes to one commit."""
    if repository is None:
        return None
    was = every.get(repository.casefold())
    now = OnGitHub(repository)
    if was is not None:
        now.pull, now.number, now.approved = was.pull, was.number, was.approved
        now.over, now.theirs = was.over, was.theirs
    every[repository.casefold()] = now
    return now


def _there_is(there: OnGitHub, fact: WorkPushed | PullRequestSet, at: datetime) -> None:
    """What ELA did there, and what it found there while it did."""
    if isinstance(fact, WorkPushed):
        there.pushed, there.checked, there.since = fact, None, at
        there.moved = there.again = False
        number = fact.pull_request
        if there.pull is not None and number != there.pull.pull_request:
            there.pull = None  # it was closed, or merged: what comes next is another one
    else:
        number = fact.pull_request if fact.open else None
        there.pull = fact
        if number != there.number and number is not None:  # what it starts begins now
            there.checked, there.since = None, at
    there.number, there.over, there.theirs = number, fact.ready, not fact.by_ela


def _happened(
    there: OnGitHub,
    fact: ProjectFact,
    questions: Mapping[QuestionId, Question],
    legs: Mapping[int, LegTrade],
) -> None:
    if isinstance(fact, SendingRefused):
        # With the title as it is, new work would go out under a yes that was to another.
        if fact.trade is LegTrade.PULL_REQUEST and not there.says_it_is_over:
            there.no_pull = True
        else:
            there.off = True
    elif isinstance(fact, StageChecked):
        there.checked = None
    elif isinstance(fact, RemoteChecked):
        if LegTrade.CHECKS in legs.values():
            there.checked = fact
    elif isinstance(fact, WholeApproved):
        there.approved = fact.commit
    elif isinstance(fact, LegEnded) and legs.get(fact.number) in _FIND_IT:
        there.moved = fact.code == BRANCH_MOVED
    elif isinstance(fact, StageStopped) and fact.cause in CHOICES:
        _answered(there, fact, chosen(questions.get(fact.question_id), fact.cause))


_FIND_IT: Final = frozenset({LegTrade.PUSH, LegTrade.PULL_REQUEST})
"""The legs that look at where ELA's branch is."""


def _answered(there: OnGitHub, asked: StageStopped, answer: str | None) -> None:
    there.moved = False
    if answer == WITHOUT_GITHUB:
        there.off = True
    elif answer == TRY_AGAIN:
        there.again = True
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
_PATH_CHARS: Final = 100
"""How much of the name of a workflow is told: with ELA's words it is one line of a fact."""


def together(ours: Sequence[Workflow], there: Sequence[Workflow]) -> tuple[Workflow, ...]:
    """The workflows of the work and the ones of the branch it goes into. **At a pull request
    GitHub runs the two together**: one that is only ``there`` starts too, and of one that is not
    the same in both ELA does not say which wins."""
    known = {one.path: one.pull_request for one in there}
    mine = {one.path for one in ours}
    return (
        *(
            one
            if known.get(one.path, one.pull_request) is one.pull_request
            else replace(one, pull_request=Starts.PERHAPS)
            for one in ours
        ),
        *(replace(one, push=Starts.NO) for one in there if one.path not in mine),
    )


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
        return RemoteSays.ABSENT, "there are none: no workflow starts there", ()
    missing = [one for one in sure if one not in here]
    unsure = [one for one in maybe if one not in here]
    going = [one for one in here.values() if one.status != "completed"]
    if waited < START_IN and (missing or unsure):
        return None
    if waited < FINISH_IN and going:
        return None
    quiet = {one.workflow for one in here.values() if one.conclusion in _NOTHING}
    absent = tuple(
        f"{_shown(path)}: {what}"
        for some, what in (
            ({path for path, _ in missing}, "it starts there, and no run of it appeared"),
            ({path for path, _ in unsure}, _NOT_KNOWN),
            (quiet, "it ran, and checked nothing"),
        )
        for path in sorted(some)
    )
    says, why = _said([one.conclusion for one in here.values() if one not in going], going, missing)
    return says, why, absent


_NOT_KNOWN: Final = "no run of it that ELA counts appeared, and ELA cannot tell whether one had to"


def _shown(path: str) -> str:
    """The name of a file of the project's, in one line that a fact can hold."""
    said = visible(path.encode(errors="replace").decode(), lines=False)
    return said if len(said) <= _PATH_CHARS else f"{said[: _PATH_CHARS - 1]}…"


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
    return RemoteSays.ABSENT, "there are none: no workflow said a yes or a no"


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
