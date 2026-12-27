"""A project as its facts tell it, for the tests: a list of facts becomes events, one a minute."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, Final
from uuid import UUID

from ela.domain import (
    LegBegan,
    LegEnded,
    LegTrade,
    ModelChosen,
    Picture,
    PictureSize,
    PlanApproved,
    PlanProposed,
    PlanWritten,
    ProjectEvent,
    ProjectEventId,
    ProjectFact,
    ProjectPlan,
    ProjectStage,
    PullRequestSet,
    Question,
    QuestionCause,
    QuestionId,
    RemoteChecked,
    RemoteSays,
    RepositoryNamed,
    StageChecked,
    StageClosed,
    StagePictured,
    StageStopped,
    WorkPushed,
)
from ela.executive.moves import Move, next_move
from ela.executive.roadmap import files, fingerprint
from tests.domain.projects import NOW, PROJECT, USER

ONE: Final = ProjectStage(title="Il conto", does="Conta.", criterion="Conta?", tests="npm test")
TWO: Final = ProjectStage(
    title="La pagina", does="Mostra.", criterion="Si vede?", pages=("index.html",)
)
PLAN: Final = ProjectPlan(goal="Una pagina che conta.", stages=(ONE, TWO), managers=("npm",))
MARK: Final = fingerprint(files(PLAN))
CHOSEN: Final = ModelChosen(model="opus", by=USER)
AGREED: Final = (
    CHOSEN,
    LegBegan(number=1, trade=LegTrade.PLAN),
    PlanProposed(plan=PLAN, fingerprint=MARK),
    LegEnded(number=1, session_id="planner", done=True),
    PlanApproved(fingerprint=MARK, by=USER),
)
"""A project whose user said yes."""


def commit(letter: str) -> str:
    return letter * 40


def leg(number: int, trade: LegTrade = LegTrade.WORK, **ended: Any) -> tuple[ProjectFact, ...]:
    """A leg from its beginning to its end; ``stage``, ``resumed`` and ``session`` are of the
    beginning."""
    began = {name: ended.pop(name) for name in ("stage", "resumed", "session") if name in ended}
    return (
        LegBegan(number=number, trade=trade, **{"stage": 1, **began}),
        LegEnded(number=number, **ended),
    )


def worked(
    number: int, letter: str, *, session: str = "worker", stage: int = 1, **more: Any
) -> tuple[Any, ...]:
    """A leg that says it is done, with its commit."""
    done = {"session_id": session, "done": True, "commit": commit(letter)}
    return leg(number, stage=stage, **done, **more)


def checked(
    number: int, letter: str, *, passed: bool = True, stage: int = 1, **more: Any
) -> tuple[ProjectFact, ...]:
    """The leg of a check, with what it said."""
    began, ended = leg(number, LegTrade.CHECK, session_id="judge", done=True, stage=stage)
    said = StageChecked(number=number, stage=stage, commit=commit(letter), passed=passed, **more)
    return (began, said, ended)


def pictured(
    number: int,
    letter: str,
    *,
    stage: int = 2,
    missing: tuple[str, ...] = (),
    some: bool = True,
    serves: str | None = None,
) -> tuple[ProjectFact, ...]:
    """The leg of the pictures, with what it took."""
    began, ended = leg(number, LegTrade.CHECK, done=True, stage=stage, session=False)
    one = Picture(at="index.html", size=PictureSize.PHONE, digest=letter * 64)
    taken = (one,) if some else ()
    said = StagePictured(
        stage=stage, commit=commit(letter), pictures=taken, missing=missing, serves=serves
    )
    return (began, said, ended)


REPOSITORY: Final = "me/page"
NAMED: Final = RepositoryNamed(repository=REPOSITORY, by=USER)


def pushed(
    number: int, letter: str, *, stage: int | None = 1, pull: int | None = None, **more: Any
) -> tuple[ProjectFact, ...]:
    """The leg that sent the work to GitHub."""
    began, ended = leg(number, LegTrade.PUSH, done=True, stage=stage, session=False)
    held = {"repository": REPOSITORY, "branch": f"ela/{PROJECT.id}", "private": True, **more}
    return (began, WorkPushed(commit=commit(letter), pull_request=pull, **held), ended)


def pulled(
    number: int, *, stage: int | None = 1, pull: int = 7, **said: Any
) -> tuple[ProjectFact, ...]:
    """The leg of the pull request."""
    began, ended = leg(number, LegTrade.PULL_REQUEST, done=True, stage=stage, session=False)
    held = {"opened": True, "ready": False, **said}
    return (began, PullRequestSet(repository=REPOSITORY, pull_request=pull, **held), ended)


def ran(
    number: int, letter: str, says: RemoteSays, *, stage: int | None = 1, **more: Any
) -> tuple[ProjectFact, ...]:
    """The leg that read the checks on GitHub."""
    began, ended = leg(number, LegTrade.CHECKS, done=True, stage=stage, session=False)
    said = RemoteChecked(commit=commit(letter), says=says, why=f"they are {says.value}", **more)
    return (began, said, ended)


WRITTEN: Final = PlanWritten(fingerprint=MARK, commit=commit("0"))
CLOSED: Final = (WRITTEN, *worked(2, "a"), *checked(3, "a"), StageClosed(stage=1, commit="a" * 40))
"""The first stage, from its first leg to its end."""


def events(facts: Sequence[ProjectFact], start: datetime = NOW) -> tuple[ProjectEvent, ...]:
    return tuple(
        ProjectEvent(
            id=ProjectEventId(UUID(int=place + 1)),
            project_id=PROJECT.id,
            at=start + timedelta(minutes=place),
            fact=fact,
        )
        for place, fact in enumerate(facts)
    )


def question(
    number: int,
    answer: str | None = None,
    *,
    cause: QuestionCause = QuestionCause.OUTSIDE_NEEDED,
    session: str = "worker",
    choices: tuple[str, ...] = (),
    heard: bool = False,
) -> Question:
    given = {} if answer is None else {"answer": answer, "answered_at": NOW, "answered_by": USER}
    return Question(
        id=QuestionId(UUID(int=number)),
        created_at=NOW,
        project_id=PROJECT.id,
        session_id=session,
        model="opus",
        cause=cause,
        text=f"question {number}",
        choices=choices,
        heard_at=NOW if heard else None,
        **given,
    )


def stopped(
    number: int,
    cause: QuestionCause,
    answer: str | None,
    *,
    letter: str | None = None,
    stage: int | None = 1,
    choices: tuple[str, ...] = (),
) -> tuple[StageStopped, Question]:
    """ELA's question, and the fact that says it was asked."""
    asked = question(number, answer, cause=cause, session="ela", choices=choices)
    held = None if letter is None else commit(letter)
    return StageStopped(cause=cause, question_id=asked.id, stage=stage, commit=held), asked


def after(
    *facts: ProjectFact,
    asked: Sequence[Question] = (),
    later: timedelta = timedelta(0),
    login_at: datetime | None = None,
    pending: bool = True,
) -> Move:
    """The move that comes after these facts, ``later`` than the last of them."""
    told = events(facts)
    now = (told[-1].at if told else NOW) + later
    return next_move(told, asked, now=now, login_at=login_at, asked=pending)
