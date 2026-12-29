"""The routes of the projects: what the user says, and where each one stands (M14.7, ADR 0084 §7).

**The one place where the user's words become facts** (architecture rule 80): the model they chose,
their yes to the goal and the roadmap, what they want changed, that it may go on, and what they want
of the bell and say of it are built here and nowhere else in ``src/ela``, from a request of somebody
the middleware knows as the user. A session, a plan of a task and ELA itself have no way to say
them.

A yes names what its page showed: the choice of the model the mark of the folder, the yes the
fingerprint of the two files. What changed meanwhile is not covered, and is asked again.

Every route that changes something answers at once with where the project stands; the work goes on
in the background, and nobody waits for it here.
"""

from __future__ import annotations

from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Query

from ela.api.deps import ElaDep, IdentityDep
from ela.api.errors import ApiError
from ela.api.schemas import (
    ChangeIn,
    FileDiffOut,
    FolderOut,
    ForgottenOut,
    LinkOut,
    ModelIn,
    ModelPage,
    NoticeWordIn,
    PassageOut,
    PhoneIn,
    PlanModelOut,
    PlanPage,
    ProjectDetail,
    ProjectIn,
    ProjectOut,
    RepositoryIn,
    RepositoryPage,
    SitesOut,
    UnwishIn,
    WholeIn,
    WishIn,
    YesIn,
)
from ela.api.security import Identity
from ela.composition import Ela
from ela.domain import (
    REPOSITORY_PATTERN,
    ChangeAsked,
    ErrorMetadata,
    ModelChosen,
    NoticeSaid,
    NoticeWishDropped,
    NoticeWished,
    PhoneSet,
    PlanApproved,
    PlanProposed,
    ProjectClosed,
    ProjectEventId,
    ProjectFact,
    ProjectHalted,
    ProjectId,
    ProjectResumed,
    RepositoryNamed,
    WholeApproved,
)
from ela.executive.disclosure import LINKS, where_it_goes
from ela.executive.moves import Needed, NeedsUser, Over, Rest, plan_of
from ela.executive.notices import told_of, wishes_of, word_for
from ela.executive.roadmap import all_seen_at_the_end, files
from ela.executive.standing import (
    ProjectStanding,
    StageState,
    model_of,
    stages_of,
    whole_to_approve,
)
from ela.executive.wishes import AN_HOUR, ways, wish_in
from ela.ports import FOLDER_CHANGED, MODEL_GONE, PROJECT_NOT_NOW, WISH_UNCLEAR, NotFoundError

__all__ = ["ALL_AT_THE_END", "ProjectRefusedError", "router"]

router = APIRouter(prefix="/projects", tags=["projects"])

ALL_AT_THE_END: Final = (
    "everything you can look at comes at the end of this roadmap: you would see nothing until then"
)


class ProjectRefusedError(ApiError):
    """It cannot be done, or not now: the code of why is the first word."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


def _not_now(message: str) -> ProjectRefusedError:
    return ProjectRefusedError(PROJECT_NOT_NOW, message)


def _got[Got](answer: Got | ErrorMetadata) -> Got:
    if isinstance(answer, ErrorMetadata):
        raise ProjectRefusedError(answer.code, answer.message)
    return answer


async def _open(ela: Ela, project: UUID) -> ProjectStanding:
    """Where a project stands, if there is still something to say of it."""
    standing = await ela.projects.standing(ProjectId(project))
    if _is_over(standing, Rest.CLOSED):
        raise _not_now("this project is closed")
    return standing


def _is_over(standing: ProjectStanding, why: Rest) -> bool:
    return isinstance(standing.move, Over) and standing.move.why is why


async def _said(ela: Ela, project: UUID, fact: ProjectFact, identity: Identity) -> ProjectOut:
    """Write what the user said, and answer where the project stands after it."""
    await ela.projects.take(ProjectId(project), fact, identity.actor)
    return ProjectOut.of(await ela.projects.standing(ProjectId(project)))


# What there is -----------------------------------------------------------------------------------


@router.post("")
async def new_project(body: ProjectIn, ela: ElaDep) -> ProjectOut:
    """A new project from a sentence. No session begins: the user chooses the model first."""
    project = _got(await ela.projects.begin(body.phrase, body.folder))
    return ProjectOut.of(await ela.projects.standing(project))


@router.get("")
async def every_project(ela: ElaDep) -> tuple[ProjectOut, ...]:
    """Every project and where it stands, in the order they were born."""
    return tuple([ProjectOut.of(one) for one in await ela.projects.all()])


@router.get("/{project}")
async def one_project(project: UUID, ela: ElaDep) -> ProjectDetail:
    """A project, whole."""
    standing = await ela.projects.standing(ProjectId(project))
    return ProjectDetail.whole(standing, ela.taking, ela.clock.now())


@router.get("/{project}/diff")
async def changes(
    project: UUID, ela: ElaDep, whole: Annotated[bool, Query()] = False
) -> tuple[FileDiffOut, ...]:
    """What changed, file by file: since the last stage that passed, or in the ``whole`` project."""
    found = _got(await ela.projects.diff(ProjectId(project), whole=whole))
    return tuple(FileDiffOut.model_validate(one, from_attributes=True) for one in found)


async def the_picture(project: UUID, digest: str, ela: Ela) -> bytes:
    """A picture of the work of a project, for the pages that show it: one that ELA took of this
    very project, or nothing is there."""
    found = await ela.projects.picture(ProjectId(project), digest)
    if found is None:
        raise NotFoundError("picture", digest)
    return found


# The two pages the user says yes on -------------------------------------------------------------


def _read_first(ela: Ela) -> dict[str, tuple[PassageOut, ...] | tuple[LinkOut, ...]]:
    passages = where_it_goes(ela.settings.training_seen)
    return {
        "where_it_goes": tuple(PassageOut(title=one.title, lines=one.lines) for one in passages),
        "links": tuple(LinkOut(name=name, url=url) for name, url in LINKS),
    }


@router.get("/{project}/model")
async def the_page_of_the_model(project: UUID, ela: ElaDep) -> ModelPage:
    """The models of the user's plan, asked of Claude Code now, what is in the folder the project
    begins from, the sentence that goes to the one they choose, and where what the session reads
    goes. No word is said to any model."""
    standing = await _open(ela, project)
    folder = _got(await ela.projects.look(standing.project.id))
    models = _got(await ela.projects.models(standing.project.id))
    return ModelPage.model_validate(
        {
            "phrase": standing.project.phrase,
            "models": [PlanModelOut.model_validate(one, from_attributes=True) for one in models],
            "folder": None
            if folder is None
            else FolderOut(
                path=str(standing.project.source), commit=folder.commit, speaks=folder.speaks
            ),
            "seen": None if folder is None else folder.seen,
            **_read_first(ela),
        }
    )


@router.post("/{project}/model")
async def choose_the_model(
    project: UUID, body: ModelIn, ela: ElaDep, identity: IdentityDep
) -> ProjectOut:
    """**The user's first yes**: with it the session that writes the goal and the roadmap may begin,
    and it holds for all the work, until they choose another."""
    standing = await _open(ela, project)
    folder = _got(await ela.projects.look(standing.project.id))
    if folder is not None and body.seen != folder.seen:
        raise ProjectRefusedError(
            FOLDER_CHANGED, "what speaks to Claude Code in the folder is not what the page showed"
        )
    offered = {one.id for one in _got(await ela.projects.models(standing.project.id))}
    if body.model not in offered:
        raise ProjectRefusedError(
            MODEL_GONE, f"your plan offers no {body.model!r}: it is one of {sorted(offered)}"
        )
    seen = None if folder is None else folder.seen
    chosen = ModelChosen(model=body.model, by=str(identity.actor.id), seen=seen)
    return await _said(ela, project, chosen, identity)


def _proposed(standing: ProjectStanding) -> PlanProposed:
    """The goal and the roadmap that wait for a yes."""
    move, proposed = standing.move, plan_of(standing.events)
    if proposed is None or not isinstance(move, NeedsUser) or move.what is not Needed.YES:
        raise _not_now("no goal and no roadmap wait for your yes")
    return proposed


@router.get("/{project}/plan")
async def the_page_of_the_yes(project: UUID, ela: ElaDep) -> PlanPage:
    """The two files as ELA will write them, the model, the sites the packages come from, and where
    what the sessions read goes: everything the yes is to."""
    standing = await _open(ela, project)
    proposed = _proposed(standing)
    sites = ela.package_sites
    return PlanPage.model_validate(
        {
            "fingerprint": proposed.fingerprint,
            "stages": len(proposed.plan.stages),
            "model": model_of(standing.events),
            "files": {name: text.decode() for name, text in files(proposed.plan).items()},
            "packages": [
                SitesOut(manager=one, sites=sites[one])
                for one in proposed.plan.managers
                if one in sites  # and for another nothing is opened either
            ],
            "notes": (ALL_AT_THE_END,) if all_seen_at_the_end(proposed.plan) else (),
            **_read_first(ela),
        }
    )


@router.post("/{project}/yes")
async def say_yes(project: UUID, body: YesIn, ela: ElaDep, identity: IdentityDep) -> ProjectOut:
    """**The user's yes to the two files**, and to everything their page says: the work begins, and
    goes from stage to stage without asking, but where it must stop."""
    if body.fingerprint != _proposed(await _open(ela, project)).fingerprint:
        raise _not_now("the goal and the roadmap are not the ones the page showed: read them again")
    yes = PlanApproved(fingerprint=body.fingerprint, by=str(identity.actor.id))
    return await _said(ela, project, yes, identity)


# Where the work goes on GitHub ------------------------------------------------------------------


@router.get("/{project}/repository")
async def the_page_of_the_repository(
    project: UUID,
    ela: ElaDep,
    name: Annotated[str | None, Query(pattern=REPOSITORY_PATTERN)] = None,
) -> RepositoryPage:
    """What there is to know of a repository of GitHub before the work goes there: of ``name``, or
    of the one the user named, or of the one their folder proposes. Nothing is written."""
    await _open(ela, project)
    seen = await ela.projects.where(ProjectId(project), name)
    begin = None
    if seen.begins is not None and seen.repository is not None:
        there = seen.repository
        begin = ela.beginning(ProjectId(project), seen.begins, there.name, there.default_branch)
    return RepositoryPage.of(seen, begin)


@router.post("/{project}/repository")
async def name_the_repository(
    project: UUID, body: RepositoryIn, ela: ElaDep, identity: IdentityDep
) -> ProjectOut:
    """To which repository the work goes, or to none. **It is no yes to send anything**: every push
    still asks, or finds a policy of the user's for this very place. Said again, it takes back a no
    they gave before."""
    await _open(ela, project)
    name = None
    if body.repository is not None:
        seen = await ela.projects.where(ProjectId(project), body.repository)
        if seen.reason is not None:  # also when it is there, and ELA could not read all of it
            raise ProjectRefusedError(seen.reason, seen.why)
        assert seen.repository is not None, "of a name that was asked GitHub says something"
        name = seen.repository.name
    named = RepositoryNamed(repository=name, by=str(identity.actor.id))
    return await _said(ela, project, named, identity)


@router.post("/{project}/whole")
async def approve_the_whole(
    project: UUID, body: WholeIn, ela: ElaDep, identity: IdentityDep
) -> ProjectOut:
    """**The user's yes to all the work**, up to one commit and to nothing after it: ELA takes the
    word that the work goes on out of the title of the pull request, and writes its text again. The
    merge is theirs."""
    waits = whole_to_approve(await _open(ela, project))
    if waits is None:
        raise _not_now("no whole diff waits for your yes")
    if body.commit != waits:
        raise _not_now("the work is not the one the page showed: read it again")
    yes = WholeApproved(commit=waits, by=str(identity.actor.id))
    return await _said(ela, project, yes, identity)


# What the user wants of the work ----------------------------------------------------------------


@router.post("/{project}/change")
async def ask_for_a_change(
    project: UUID, body: ChangeIn, ela: ElaDep, identity: IdentityDep
) -> ProjectOut:
    """What to change of the goal or of the roadmap: what goes stops, a session proposes the two
    files again, and they wait for another yes. The stages that are done stay done."""
    if plan_of((await _open(ela, project)).events) is None:
        raise _not_now("there is no goal and no roadmap to change yet")
    return await _said(
        ela, project, ChangeAsked(words=body.words, by=str(identity.actor.id)), identity
    )


@router.post("/{project}/stop")
async def stop(project: UUID, ela: ElaDep, identity: IdentityDep) -> ProjectOut:
    """Stop it: when this answers nothing of it is left running, or the project says so."""
    if _is_over(await _open(ela, project), Rest.HALTED):
        raise _not_now("you stopped it already")
    return await _said(ela, project, ProjectHalted(by=str(identity.actor.id)), identity)


@router.post("/{project}/resume")
async def go_on(project: UUID, ela: ElaDep, identity: IdentityDep) -> ProjectOut:
    """Go on, after a stop or after what did not let it go on was mended."""
    standing = await _open(ela, project)
    move = standing.move
    mended = isinstance(move, NeedsUser) and move.what is Needed.RESUME
    if not mended and not _is_over(standing, Rest.HALTED):
        raise _not_now("it is not stopped, and what it waits for is not this")
    return await _said(ela, project, ProjectResumed(by=str(identity.actor.id)), identity)


@router.post("/{project}/close")
async def close(project: UUID, ela: ElaDep, identity: IdentityDep) -> ProjectOut:
    """Close it, for ever: nothing of it goes on, and what waited for an answer waits no more. Its
    copy and its commits stay; the records of its sessions are deleted thirty days after."""
    await _open(ela, project)
    return await _said(ela, project, ProjectClosed(by=str(identity.actor.id)), identity)


@router.post("/{project}/phone")
async def show_on_the_phone(
    project: UUID, body: PhoneIn, ela: ElaDep, identity: IdentityDep
) -> ProjectOut:
    """Whether the user's phone sees it, whatever became of it: one that is closed to the phone is
    not there. It is said at the Mac, and the phone cannot open for itself what is closed to it."""
    said = PhoneSet(open=body.open, by=str(identity.actor.id))
    return await _said(ela, project, said, identity)


# What the user wants of the bell -----------------------------------------------------------------


def stages_left(standing: ProjectStanding) -> tuple[int, ...]:
    """The stages that are not finished: the ones the user can still ask to be told of."""
    return tuple(one.number for one in stages_of(standing) if one.state is not StageState.DONE)


@router.post("/{project}/wish")
async def wish(project: UUID, body: WishIn, ela: ElaDep, identity: IdentityDep) -> ProjectOut:
    """What the user wants of the bell for this project, in a plain sentence. It is applied as it
    is, over whatever anybody would judge, until they take it back. **One that is not one precise
    wish is not guessed**: nothing is written, and the ways of saying it are named."""
    standing = await _open(ela, project)
    left = stages_left(standing)
    found = wish_in(body.words, ela.clock.now().astimezone())
    if found is None:
        said = "; ".join((*ways(left), AN_HOUR))
        raise ProjectRefusedError(
            WISH_UNCLEAR,
            f"it is not one precise wish, and nothing was written. Say one of: {said}",
        )
    if found.stage is not None and found.stage not in left:
        raise _not_now(f"no stage {found.stage} is still to be finished in this roadmap")
    wished = NoticeWished(words=body.words, wish=found, by=str(identity.actor.id))
    return await _said(ela, project, wished, identity)


@router.post("/{project}/unwish")
async def unwish(project: UUID, body: UnwishIn, ela: ElaDep, identity: IdentityDep) -> ProjectOut:
    """Take back something the user asked of the bell: whoever judges, judges again."""
    standing = await _open(ela, project)
    if all(one.id != body.wish for one, _ in wishes_of(standing.events, ela.clock.now())):
        raise NotFoundError("wish", body.wish)
    dropped = NoticeWishDropped(wished=ProjectEventId(body.wish), by=str(identity.actor.id))
    return await _said(ela, project, dropped, identity)


@router.post("/{project}/notice")
async def say_of_a_notice(
    project: UUID, body: NoticeWordIn, ela: ElaDep, identity: IdentityDep
) -> ProjectOut:
    """What the user says of a notice, whatever became of its project: that it could wait, if it
    rang, or that it should have rung, if it did not; or nothing, to take it back. The next cards
    say the last of them, and no rule is made of it."""
    standing = await ela.projects.standing(ProjectId(project))
    found = [one for one in told_of(standing.events) if one.event.id == body.notice]
    if not found:
        raise NotFoundError("notice", body.notice)
    if body.word not in (None, word_for(found[0].fact.outcome)):
        raise _not_now(
            "of a notice that rang one says that it could wait, and of one that did not that it "
            "should have rung"
        )
    said = NoticeSaid(notice=ProjectEventId(body.notice), word=body.word, by=str(identity.actor.id))
    return await _said(ela, project, said, identity)


@router.post("/{project}/forget")
async def forget(project: UUID, ela: ElaDep, identity: IdentityDep) -> ForgottenOut:
    """Delete what Claude Code wrote of its sessions, now. The next one begins from the files."""
    standing = await ela.projects.standing(ProjectId(project))
    if standing.going is not None:
        raise _not_now("a session is going: stop it first")
    return ForgottenOut(records=await ela.projects.forget(standing.project.id, identity.actor))
