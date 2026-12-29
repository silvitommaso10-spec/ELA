"""The examples and the strategies of a project and of its facts (M14.7, ADR 0084 §1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Final
from uuid import UUID

from hypothesis import strategies as st
from pydantic import BaseModel

from ela import domain
from ela.domain import (
    REPOSITORY_PATTERN,
    TO_GITHUB,
    ApprovalId,
    ChangeAsked,
    CopyMade,
    LegBegan,
    LegEnded,
    LegNamed,
    LegTrade,
    ModelChosen,
    NoticeBefore,
    NoticeCard,
    Noticed,
    NoticeOutcome,
    NoticeReason,
    NoticeSaid,
    NoticeVoice,
    NoticeWhat,
    NoticeWish,
    NoticeWishDropped,
    NoticeWished,
    NoticeWord,
    PhoneSet,
    Picture,
    PictureSize,
    PlanApproved,
    PlanProposed,
    PlanWindow,
    PlanWritten,
    Project,
    ProjectClosed,
    ProjectEvent,
    ProjectEventId,
    ProjectHalted,
    ProjectId,
    ProjectPlan,
    ProjectResumed,
    ProjectStage,
    PullRequestSet,
    QuestionCause,
    QuestionId,
    RecordsForgotten,
    RemoteChecked,
    RemoteSays,
    RepositoryNamed,
    SendingAsked,
    SendingRefused,
    SessionChoice,
    StageChecked,
    StageClosed,
    StagePictured,
    StageStopped,
    TaskId,
    TestsRan,
    WholeApproved,
    WorkPushed,
)

NOW: Final = datetime(2026, 12, 26, 9, 0, tzinfo=UTC)
COMMIT: Final = "a" * 40
SESSION: Final = "0c10e830-1f75-4a97-9d94-405d2c5f1ec5"
USER: Final = "local-user"

STAGE: Final = ProjectStage(
    title="La pagina",
    does="Una pagina con un contatore e un pulsante.",
    criterion="Premendo il pulsante il numero cresce di uno?",
    tests="npm test",
    pages=("index.html",),
)
PLAN: Final = ProjectPlan(
    goal="Una pagina che conta i bicchieri d'acqua.",
    stages=(
        STAGE,
        ProjectStage(title="Il giorno", does="Si azzera.", criterion="Si azzera?", after=(1,)),
    ),
    managers=("npm",),
)
CHOICE: Final = SessionChoice(what="Nessuna libreria", why="basta HTML", instead_of="React")
RAN: Final = TestsRan(command="npm test", passed=False, how="exit 1")
PICTURE: Final = Picture(at="index.html", size=PictureSize.PHONE, digest="c" * 64)
WINDOW: Final = PlanWindow(name="five_hour", used=0.62, returns_at=NOW)
BEFORE: Final = NoticeBefore(
    at=NOW,
    what=NoticeWhat.STAGE,
    outcome=NoticeOutcome.RANG,
    here=False,
    said=NoticeWord.COULD_WAIT,
)
CARD: Final = NoticeCard(
    what=NoticeWhat.LOOK,
    since=NOW,
    stage=1,
    stages=2,
    closed=0,
    stops=True,
    others=1,
    windows=(WINDOW,),
    now=NOW,
    offset=60,
    seen_at=NOW,
    here=True,
    put_off=1,
    before=(BEFORE,),
)
WISH: Final = NoticeWish(rings=None, quiet_until=NOW)
PROJECT: Final = Project(
    id=ProjectId(UUID(int=20)),
    created_at=NOW,
    phrase="crea con me una pagina che conta i bicchieri d'acqua",
    source="/Users/you/water",
    task_id=TaskId(UUID(int=21)),
)
FACTS: Final[tuple[BaseModel, ...]] = (
    ModelChosen(model="opus", by=USER, seen="f" * 64),
    CopyMade(commit=COMMIT),
    PlanProposed(plan=PLAN, fingerprint="b" * 64),
    PlanApproved(fingerprint="b" * 64, by=USER),
    PlanWritten(fingerprint="b" * 64, commit=COMMIT),
    ChangeAsked(words="togli la seconda tappa", by=USER),
    LegBegan(number=2, trade=LegTrade.WORK, stage=1, resumed=SESSION),
    LegNamed(number=2, session_id=SESSION),
    LegEnded(
        number=2,
        session_id=SESSION,
        code="project.limits_reached",
        message="the plan's window is used up",
        done=False,
        text="Ho finito la pagina.",
        choices=(CHOICE,),
        asked=(QuestionId(UUID(int=19)),),
        commit=COMMIT,
        looks=("index.html", "/"),
        serves="npm start",
        returns_at=NOW,
        windows=(WINDOW,),
        cost="0.41",
        seconds=61.5,
        slept=3.0,
    ),
    StageChecked(
        number=3,
        stage=1,
        commit=COMMIT,
        passed=False,
        why="npm test: exit 1",
        judged="the button does nothing",
        tests=(RAN,),
        absent=("la CI: il progetto non è su GitHub",),
        touched=("index.html",),
        shown=("AGENTS.md",),
        starts=(".husky/pre-commit",),
        stops=QuestionCause.CHECK_FAILED,
    ),
    StageStopped(
        cause=QuestionCause.LOOK, question_id=QuestionId(UUID(int=19)), stage=1, commit=COMMIT
    ),
    StagePictured(
        stage=1,
        commit=COMMIT,
        pictures=(PICTURE,),
        missing=("/: it did not answer",),
        serves="npm start",
    ),
    StageClosed(stage=1, commit=COMMIT),
    ProjectHalted(by=USER),
    ProjectResumed(by=USER),
    ProjectClosed(by=USER),
    PhoneSet(open=False, by=USER),
    RepositoryNamed(repository="me/page", by=USER),
    SendingAsked(
        trade=LegTrade.PUSH,
        task_id=TaskId(UUID(int=26)),
        approval_id=ApprovalId(UUID(int=27)),
    ),
    SendingRefused(trade=LegTrade.PULL_REQUEST, by=USER),
    WorkPushed(
        repository="me/page",
        branch="ela/00000000-0000-0000-0000-000000000014",
        commit="a" * 40,
        private=True,
        yours=2,
        pull_request=7,
        key_until=NOW + timedelta(days=30),
    ),
    PullRequestSet(
        repository="me/page", pull_request=8, opened=True, ready=False, before=7, open=True
    ),
    RemoteChecked(
        commit="a" * 40,
        says=RemoteSays.FAILED,
        why="the checks on GitHub did not pass",
        failed=("ci.yml: build",),
        absent=("late.yml: it did not start",),
    ),
    WholeApproved(commit="a" * 40, by=USER),
    Noticed(
        about=ProjectEventId(UUID(int=23)),
        what=NoticeWhat.LOOK,
        outcome=NoticeOutcome.LATER,
        reason=NoticeReason.JUDGED,
        card=CARD,
        until=NOW,
        why="dorme",
        cost="0.01",
    ),
    NoticeSaid(notice=ProjectEventId(UUID(int=24)), word=NoticeWord.COULD_WAIT, by=USER),
    NoticeWished(words="stanotte no", wish=WISH, by=USER),
    NoticeWishDropped(wished=ProjectEventId(UUID(int=25)), by=USER),
    RecordsForgotten(records=3),
)
"""One example of each fact, every field of it given."""
EVENT: Final = ProjectEvent(
    id=ProjectEventId(UUID(int=22)), project_id=PROJECT.id, at=NOW, fact=FACTS[2]
)
PROJECT_EXAMPLES: Final = (
    STAGE,
    PLAN,
    CHOICE,
    RAN,
    PICTURE,
    WINDOW,
    BEFORE,
    CARD,
    WISH,
    PROJECT,
    *FACTS,
    EVENT,
)


def _words(most: int = 12) -> st.SearchStrategy[str]:
    return st.text(min_size=1, max_size=most)


_moments = st.datetimes(timezones=st.just(UTC))
_commits = st.text(alphabet="0123456789abcdef", min_size=40, max_size=40)
_numbers = st.integers(min_value=1, max_value=40)
_repositories = st.from_regex(REPOSITORY_PATTERN, fullmatch=True).filter(
    lambda one: not one.endswith("\n")
)
_seconds = st.floats(min_value=0, max_value=1e6)
_maybe = lambda one: st.none() | one  # noqa: E731
_stages = st.builds(
    ProjectStage,
    title=_words(),
    does=_words(),
    criterion=_words(),
    tests=_maybe(_words()),
    pages=st.lists(_words(), max_size=2).map(tuple),
)
_plans = st.builds(
    ProjectPlan,
    goal=_words(),
    stages=st.lists(_stages, min_size=1, max_size=3).map(tuple),
    managers=st.lists(_words(), max_size=2).map(tuple),
)
_choices = st.builds(SessionChoice, what=_words(), why=st.text(), instead_of=st.text())
_ran = st.builds(TestsRan, command=_words(), passed=st.booleans(), how=_words())
_pictures = st.builds(
    Picture,
    at=_words(),
    size=st.sampled_from(PictureSize),
    digest=st.text(alphabet="0123456789abcdef", min_size=64, max_size=64),
)
_windows = st.builds(PlanWindow, name=_words(), used=_maybe(_seconds), returns_at=_maybe(_moments))
_before = st.builds(
    NoticeBefore,
    at=_moments,
    what=st.sampled_from(NoticeWhat),
    outcome=st.sampled_from(NoticeOutcome),
    here=st.booleans(),
    said=_maybe(st.sampled_from(NoticeWord)),
)
_none = st.integers(min_value=0, max_value=40)
_cards = st.builds(
    NoticeCard,
    what=st.sampled_from(NoticeWhat),
    since=_moments,
    stage=_maybe(_numbers),
    stages=_none,
    closed=_none,
    stops=st.booleans(),
    others=_none,
    windows=st.lists(_windows, max_size=2).map(tuple),
    now=_moments,
    offset=st.integers(min_value=-720, max_value=840),
    seen_at=_maybe(_moments),
    here=st.booleans(),
    put_off=_none,
    before=st.lists(_before, max_size=2).map(tuple),
)
_quiet = st.builds(
    lambda until, before: NoticeWish(
        rings=None,
        quiet_from=None if before is None else until - timedelta(hours=before),
        quiet_until=until,
    ),
    _moments.filter(lambda one: one.year > 1),
    _maybe(st.integers(min_value=1, max_value=12)),
)
_wishes = _quiet | st.builds(
    NoticeWish,
    rings=st.just(NoticeVoice.STAGE_FINISHED),
    stage=_maybe(_numbers),
    quiet_until=st.none(),
)
_facts: dict[type[BaseModel], st.SearchStrategy[Any]] = {
    ModelChosen: st.builds(ModelChosen, model=_words(), by=_words(), seen=_maybe(_words())),
    CopyMade: st.builds(CopyMade, commit=_commits),
    PlanProposed: st.builds(PlanProposed, plan=_plans, fingerprint=_words()),
    PlanApproved: st.builds(PlanApproved, fingerprint=_words(), by=_words()),
    PlanWritten: st.builds(PlanWritten, fingerprint=_words(), commit=_commits),
    ChangeAsked: st.builds(ChangeAsked, words=_words(), by=_words()),
    LegBegan: st.builds(
        LegBegan,
        number=_numbers,
        trade=st.sampled_from(LegTrade),
        stage=_maybe(_numbers),
        resumed=_maybe(_words()),
        session=st.booleans(),
    ),
    LegNamed: st.builds(LegNamed, number=_numbers, session_id=_words()),
    LegEnded: st.builds(
        LegEnded,
        number=_numbers,
        session_id=_maybe(_words()),
        code=_maybe(_words()),
        message=st.text(max_size=20),
        done=st.booleans(),
        text=st.text(max_size=20),
        choices=st.lists(_choices, max_size=2).map(tuple),
        asked=st.lists(st.uuids(), max_size=2).map(tuple),
        commit=_maybe(_commits),
        looks=st.lists(_words(), max_size=2).map(tuple),
        serves=_maybe(_words()),
        returns_at=_maybe(_moments),
        windows=st.lists(_windows, max_size=2).map(tuple),
        cost=_maybe(_words()),
        seconds=_seconds,
        slept=_seconds,
    ),
    StageChecked: st.builds(
        StageChecked,
        number=_numbers,
        stage=_numbers,
        commit=_commits,
        passed=st.just(False),
        why=_words(),
        judged=st.text(max_size=20),
        tests=st.lists(_ran, max_size=2).map(tuple),
        absent=st.lists(_words(), max_size=2).map(tuple),
        touched=st.lists(st.text(max_size=9), max_size=2).map(tuple),
        shown=st.lists(st.text(max_size=9), max_size=2).map(tuple),
        starts=st.lists(st.text(max_size=9), max_size=2).map(tuple),
        stops=_maybe(st.sampled_from(QuestionCause)),
    ),
    StageStopped: st.builds(
        StageStopped,
        cause=st.sampled_from(QuestionCause),
        question_id=st.uuids(),
        stage=_maybe(_numbers),
        commit=_maybe(_commits),
    ),
    StagePictured: st.builds(
        StagePictured,
        stage=_numbers,
        commit=_commits,
        pictures=st.lists(_pictures, max_size=2).map(tuple),
        missing=st.lists(_words(), min_size=1, max_size=2).map(tuple),
        serves=_maybe(_words()),
    ),
    StageClosed: st.builds(StageClosed, stage=_numbers, commit=_commits),
    ProjectHalted: st.builds(ProjectHalted, by=_words()),
    ProjectResumed: st.builds(ProjectResumed, by=_words()),
    ProjectClosed: st.builds(ProjectClosed, by=_words()),
    PhoneSet: st.builds(PhoneSet, open=st.booleans(), by=_words()),
    RepositoryNamed: st.builds(RepositoryNamed, repository=_maybe(_repositories), by=_words()),
    SendingAsked: st.builds(
        SendingAsked,
        trade=st.sampled_from(sorted(TO_GITHUB)),
        task_id=st.uuids(),
        approval_id=st.uuids(),
    ),
    SendingRefused: st.builds(
        SendingRefused, trade=st.sampled_from(sorted(TO_GITHUB)), by=_words()
    ),
    WorkPushed: st.builds(
        WorkPushed,
        repository=_repositories,
        branch=_words(),
        commit=_commits,
        private=st.booleans(),
        yours=_none,
        pull_request=_maybe(_numbers),
        key_until=_maybe(_moments),
    ),
    PullRequestSet: st.builds(
        PullRequestSet,
        repository=_repositories,
        pull_request=_numbers,
        opened=st.booleans(),
        ready=st.booleans(),
        before=_maybe(_numbers),
        open=st.booleans(),
    ),
    RemoteChecked: st.builds(
        RemoteChecked,
        commit=_commits,
        says=st.sampled_from(RemoteSays),
        why=_words(),
        failed=st.lists(_words(), max_size=2).map(tuple),
        absent=st.lists(_words(), max_size=2).map(tuple),
    ),
    WholeApproved: st.builds(WholeApproved, commit=_commits, by=_words()),
    Noticed: st.builds(
        Noticed,
        about=st.uuids(),
        what=st.sampled_from(NoticeWhat),
        outcome=st.just(NoticeOutcome.RANG),
        reason=st.sampled_from(NoticeReason),
        card=_cards,
        why=st.text(max_size=20),
        unjudged=_maybe(_words()),
        cost=_maybe(_words()),
    ),
    NoticeSaid: st.builds(
        NoticeSaid, notice=st.uuids(), word=_maybe(st.sampled_from(NoticeWord)), by=_words()
    ),
    NoticeWished: st.builds(NoticeWished, words=_words(), wish=_wishes, by=_words()),
    NoticeWishDropped: st.builds(NoticeWishDropped, wished=st.uuids(), by=_words()),
    RecordsForgotten: st.builds(RecordsForgotten, records=_numbers),
}
PROJECT_STRATEGIES: Final[dict[type[BaseModel], st.SearchStrategy[Any]]] = {
    ProjectStage: _stages,
    ProjectPlan: _plans,
    SessionChoice: _choices,
    TestsRan: _ran,
    Picture: _pictures,
    PlanWindow: _windows,
    NoticeBefore: _before,
    NoticeCard: _cards,
    NoticeWish: _wishes,
    Project: st.builds(
        Project,
        id=st.uuids(),
        created_at=_moments,
        phrase=_words(),
        source=_maybe(_words()),
        task_id=st.uuids(),
    ),
    **_facts,
    ProjectEvent: st.builds(
        ProjectEvent,
        id=st.uuids(),
        project_id=st.uuids(),
        at=_moments,
        fact=st.one_of(*_facts.values()),
    ),
}
PROJECT_MODELS: Final = frozenset(one.__name__ for one in PROJECT_STRATEGIES)
"""The models of a project, by name: what the closed lists of these tests add to theirs."""
FACT_MODELS: Final = frozenset(one.__name__ for one in _facts)

assert {type(one) for one in PROJECT_EXAMPLES} == set(PROJECT_STRATEGIES)
assert set(domain.__all__) >= FACT_MODELS
