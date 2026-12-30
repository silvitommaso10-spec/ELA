"""The projects in the Command Center: what ELA works on, and what waits for the user (M14.7, ADR
0084 §9; decision 132).

The seventh view of :mod:`ela.api.console`, in a module of its own, and a page of it like the
others: composed of what the routes of the projects and of the questions answer (architecture rule
55). For each project the word comes first, and what it is doing now; the drawing is M17.4's.

**The words of a project are not ELA's**, and the page shows whose they are: each block of them is
inside a frame that says it, line by line and with nothing a reader cannot see. A diff and the two
files are in a field that is only read.

**A yes and what to change are two gestures** (decision 126): one button that sends no word, and
one place for words whose content is never a yes.

**From the Mac everything, from elsewhere what the phone does**: see, answer, stop. What begins
work or makes it go on — the sentence, the model, the yes to the two files, a change, «go on» —,
what lets it out of the Mac — the repository, and the yes to the whole diff — and what ends it for
ever, is given where ELA is (decisions 132, 153 and 163, and the ceiling of M17.2 dec. J).
"""

from __future__ import annotations

from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from ela.api import pages, project_words
from ela.api import project_parts as parts
from ela.api.companion import form
from ela.api.console import HERE, WHERE, the_ceiling, the_nav
from ela.api.deps import ElaDep, IdentityDep
from ela.api.errors import ApiError
from ela.api.project_reach import (
    approval_there,
    at_the_mac,
    project_there,
    projects_there,
    question_there,
)
from ela.api.projects import (
    ProjectRefusedError,
    approve_the_whole,
    ask_for_a_change,
    changes,
    choose_the_model,
    close,
    go_on,
    name_the_repository,
    new_project,
    one_project,
    say_of_a_notice,
    say_yes,
    show_on_the_phone,
    stop,
    the_page_of_the_model,
    the_page_of_the_repository,
    the_page_of_the_yes,
    the_picture,
    unwish,
    wish,
)
from ela.api.questions import answer
from ela.api.schemas import (
    ChangeIn,
    ModelIn,
    PhoneIn,
    PlanModelOut,
    ProjectDetail,
    ProjectIn,
    ReadFirst,
    RepositoryIn,
    RepositoryPage,
    StageOut,
    UnwishIn,
    WholeIn,
    WishIn,
    YesIn,
)
from ela.api.security import Identity
from ela.domain import REPOSITORY_PATTERN, visible
from ela.executive.moves import Needed
from ela.executive.standing import StageState, State
from ela.executive.wishes import ways
from ela.ports import WISH_UNCLEAR

__all__ = ["ProjectOutOfReachError", "router"]

router = APIRouter(prefix="/console", tags=["console"])

SURE: Final = "yes"
OPEN: Final = "yes"
ON_THE_PHONE: Final = "Il telefono lo vede: l'elenco, le domande, che cosa è cambiato."
OFF_THE_PHONE: Final = "Il telefono non lo vede: là non c'è, e niente lo dice."


class ProjectOutOfReachError(ApiError):
    """Something that is given at the Mac, asked from a console that is not there."""

    def __init__(self) -> None:
        super().__init__(project_words.AT_THE_MAC)


def _only_here(identity: Identity) -> None:
    if not at_the_mac(identity):
        raise ProjectOutOfReachError


def _to(project: UUID) -> Response:
    return RedirectResponse(f"/console/project?id={project}", status_code=303)


async def _fields(request: Request) -> dict[str, str]:
    return form(await request.body())


# What there is ----------------------------------------------------------------------------------


@router.get("/projects")
async def projects_view(ela: ElaDep, identity: IdentityDep) -> Response:
    """Every project, the last born first: its word, and what it is doing now."""
    found = tuple(reversed(await projects_there(ela, identity)))
    return pages.page(
        HERE,
        "projects",
        sheets=WHERE,
        nav=the_nav(),
        rows=parts.rows(HERE, found)
        if found
        else pages.fragment(HERE, "empty", text=project_words.NO_PROJECTS),
        new=pages.fragment(HERE, "project-new") if at_the_mac(identity) else _from_the_mac(),
        ceiling=the_ceiling(identity),
    )


def _from_the_mac() -> pages.Markup:
    return pages.fragment(HERE, "notice", text=project_words.AT_THE_MAC)


@router.post("/projects")
async def project_begin(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """A new project from a sentence. No session begins: the model is chosen first."""
    _only_here(identity)
    fields = await _fields(request)
    asked = ProjectIn(phrase=fields.get("phrase", ""), folder=fields.get("folder"))
    return _to((await new_project(asked, ela)).id)


@router.get("/project")
async def project_view(
    ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]
) -> Response:
    """One project: the word and what it does now, then what it asks, its goal, its stages with
    their checks, what the sessions chose by themselves, and what the user can do with it."""
    found = await project_there(ela, identity, id)
    asks = None if found.github is None else found.github.asks
    return pages.page(
        HERE,
        "project",
        sheets=WHERE,
        nav=the_nav(),
        pictures=parts.has_pictures(found),
        **parts.whole(HERE, found),
        bell=_bell(found, at_the_mac(identity)),
        next=_next(found, at_the_mac(identity), await approval_there(ela, identity, asks)),
        work=_work(found),
        controls=_controls(found, at_the_mac(identity)),
        ceiling=the_ceiling(identity),
    )


def _bell(found: ProjectDetail, here: bool) -> pages.Markup:
    """The bell, with the place where one asks something of it, at the Mac and of a project that is
    not closed."""
    if not here or found.state is State.CLOSED:
        return parts.bell(HERE, found)
    return parts.bell(
        HERE,
        found,
        ask=_ask(found.id),
        drop=lambda one: pages.fragment(HERE, "project-unwish", id=found.id, wish=one.id),
    )


def _ask(project: UUID) -> pages.Markup:
    return pages.fragment(HERE, "project-wish", id=project, help=project_words.WISHES_ARE_YOURS)


def _next(found: ProjectDetail, here: bool, asked: UUID | None) -> pages.Markup:
    """The page of what only the user can give, where it is a page: the model, the yes, what would
    go to GitHub, or — when everything is done — the whole work, which waits for their yes."""
    whole = found.github is not None and found.github.approve is not None
    if found.needs is Needed.SENDING:  # its page says whether it is answered from here
        if asked is None:  # it was over before it was read: the project says so at the next look
            return parts.NOTHING
        return pages.fragment(HERE, "project-to-approval", id=asked)
    if found.needs not in (Needed.MODEL, Needed.YES) and not whole:
        return parts.NOTHING
    if not here:
        return _from_the_mac()
    if whole:
        return pages.fragment(HERE, "project-to-whole", id=found.id)
    if found.needs is Needed.MODEL:
        return pages.fragment(HERE, "project-to-model", id=found.id, label="Scegli il modello")
    return pages.fragment(HERE, "project-to-plan", id=found.id)


@router.post("/project/answer")
async def project_answer(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The answer, by the gesture that was made, and what ELA took it for."""
    question, said = project_words.answer_in(await _fields(request))
    await question_there(ela, identity, question)
    given = await answer(question, said, ela, identity)
    return pages.page(
        HERE,
        "project-answered",
        sheets=WHERE,
        nav=the_nav(),
        taken=project_words.answered(given),
        id=given.project_id,
        ceiling=the_ceiling(identity),
    )


def _work(found: ProjectDetail) -> pages.Markup:
    """The diff, and the command that takes the work out of ELA. Nothing before there is a stage."""
    if not found.roadmap:
        return parts.NOTHING
    take = (
        parts.NOTHING
        if found.take is None
        else pages.fragment(HERE, "project-take", command=found.take)
    )
    return pages.fragment(HERE, "project-work", id=found.id, take=take)


@router.get("/project/picture")
async def project_picture(
    ela: ElaDep,
    identity: IdentityDep,
    id: Annotated[UUID, Query()],
    picture: Annotated[str, Query()] = "",
) -> Response:
    """One picture of a project: of one that is not there for who asks, neither is its picture."""
    project = await project_there(ela, identity, id)
    return pages.picture(await the_picture(project.id, picture, ela))


@router.get("/project/diff")
async def project_diff(
    ela: ElaDep,
    identity: IdentityDep,
    id: Annotated[UUID, Query()],
    whole: Annotated[bool, Query()] = False,
) -> Response:
    """What changed, file by file: in the stage of now, or up to the last work that passed."""
    project = await project_there(ela, identity, id)  # and the commit it says before the diff
    found = await changes(project.id, ela, whole)
    return pages.page(
        HERE,
        "project-diff",
        sheets=WHERE,
        nav=the_nav(),
        **parts.changed(HERE, found, whole),
        yes=_to_the_whole(project) if whole and at_the_mac(identity) else parts.NOTHING,
        id=id,
        ceiling=the_ceiling(identity),
    )


def _to_the_whole(found: ProjectDetail) -> pages.Markup:
    """The yes to everything above it, up to the commit that was read before it was shown: if the
    work went on meanwhile, ELA refuses the yes. What the checks there said is beside it."""
    there = found.github
    if there is None or there.approve is None:
        return parts.NOTHING
    return pages.fragment(
        HERE,
        "project-whole",
        id=found.id,
        commit=there.approve,
        said=project_words.YES_TO_THE_WHOLE.format(commit=there.approve[:12]),
        words=parts.lines_of(HERE, project_words.to_be_written(there)),
        checks=project_words.checks_said(there),
        **parts.names_there(HERE, there),
    )


@router.post("/project/whole")
async def project_whole(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The yes to the whole diff, up to the commit the page showed."""
    _only_here(identity)
    fields = await _fields(request)
    yes = WholeIn(commit=fields.get("commit", ""))
    return _to((await approve_the_whole(_id(fields), yes, ela, identity)).id)


# GitHub -----------------------------------------------------------------------------------------

_SHAPE: Final = REPOSITORY_PATTERN[1:-1].replace("-]", r"\-]").replace("/", r"\/")
"""The same shape in the field of the form, which a browser reads as the whole value and with its
bars and hyphens escaped: what is not a name — an address may have a key in it — is not sent."""


@router.get("/project/repository")
async def project_repository(
    ela: ElaDep,
    identity: IdentityDep,
    id: Annotated[UUID, Query()],
    name: Annotated[str, Query()] = "",
) -> Response:
    """To which repository of GitHub the work goes: what GitHub says of the one that was asked
    about, and the gesture that names it. Looking writes nothing."""
    _only_here(identity)
    asked = RepositoryIn(repository=name).repository if name.strip() else None
    page = await the_page_of_the_repository(id, ela, asked)
    there = page.repository if page.reason is None else None
    return pages.page(
        HERE,
        "project-repository",
        sheets=WHERE,
        nav=the_nav(),
        said=project_words.WHAT_GOES_THERE,
        id=id,
        name=asked or page.named or page.proposed or "",
        shape=_SHAPE,
        pairs=pages.joined(
            parts.pair(HERE, key, visible(said, lines=False))
            for key, said in project_words.repository_said(page)
        ),
        why=_why_not(page),
        workflows=_workflows(page),
        begin=parts.NOTHING
        if page.begin is None
        else pages.fragment(
            HERE, "project-begin", command=page.begin, yours=project_words.goes_with_it(page)
        ),
        choose=parts.NOTHING
        if there is None
        else pages.fragment(HERE, "project-choose-repository", id=id, repository=there),
        none=parts.NOTHING
        if page.named is None
        else pages.fragment(HERE, "project-no-repository", id=id),
        ceiling=the_ceiling(identity),
    )


def _why_not(page: RepositoryPage) -> pages.Markup:
    if page.reason is None:
        return parts.NOTHING
    return parts.theirs(HERE, f"Lì non può andare: {page.reason}", page.why)


def _workflows(page: RepositoryPage) -> pages.Markup:
    """The workflows that would start there, with the names the project gives them."""
    said = map(project_words.workflow_said, page.workflows or ())
    return parts.theirs(
        HERE, "I workflow del progetto, coi nomi che hanno lì dentro", "\n".join(said)
    )


@router.post("/project/repository")
async def project_repository_named(
    request: Request, ela: ElaDep, identity: IdentityDep
) -> Response:
    """To which repository the work goes from now on; without a name, to none. No push begins by
    it: each asks."""
    _only_here(identity)
    fields = await _fields(request)
    named = RepositoryIn(repository=fields.get("repository"))
    return _to((await name_the_repository(_id(fields), named, ela, identity)).id)


# The two yeses ----------------------------------------------------------------------------------


def _read_first(page: ReadFirst) -> pages.Markup:
    """Where what a session reads goes, as ELA says it everywhere, and the provider's pages."""
    passages = [
        pages.fragment(
            HERE, "project-passage", title=one.title, lines=parts.lines_of(HERE, one.lines)
        )
        for one in page.where_it_goes
    ]
    links = [pages.fragment(HERE, "project-link", name=one.name, url=one.url) for one in page.links]
    return pages.joined([*passages, *links])


@router.get("/project/model")
async def project_model(
    ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]
) -> Response:
    """The page of the first yes: the user's sentence, which leaves with it, the models of the plan,
    what is in the folder, and where what the sessions read goes."""
    _only_here(identity)
    page = await the_page_of_the_model(id, ela)
    return pages.page(
        HERE,
        "project-model",
        sheets=WHERE,
        nav=the_nav(),
        phrase=parts.theirs(HERE, project_words.GOES_WITH_THE_YES, page.phrase),
        folder=parts.NOTHING
        if page.folder is None
        else pages.fragment(
            HERE,
            "project-folder",
            path=visible(page.folder.path, lines=False),
            commit=page.folder.commit[:12],
            speaks=parts.lines_of(HERE, [visible(one, lines=False) for one in page.folder.speaks]),
        ),
        read=_read_first(page),
        id=id,
        seen=page.seen or "",
        models=pages.joined(_option(one) for one in page.models),
        ceiling=the_ceiling(identity),
    )


def _option(one: PlanModelOut) -> pages.Markup:
    """One model, in the words of Claude Code; the one it would take by itself is marked, and is
    what ELA proposes."""
    said = visible(f"{one.name}: {one.says}", lines=False)
    if one.first:
        return pages.fragment(HERE, "project-option-first", model=one.id, said=said)
    return pages.fragment(HERE, "project-option", model=one.id, said=said)


@router.post("/project/model")
async def project_model_chosen(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The first yes, to the model and to the folder the page showed."""
    _only_here(identity)
    fields = await _fields(request)
    chosen = ModelIn(model=fields.get("model", ""), seen=fields.get("seen"))
    return _to((await choose_the_model(_id(fields), chosen, ela, identity)).id)


def _id(fields: dict[str, str]) -> UUID:
    return UUID(fields.get("id", ""))


@router.get("/project/plan")
async def project_plan(
    ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]
) -> Response:
    """The page of the second yes: the two files as ELA will write them, and everything the yes is
    to."""
    _only_here(identity)
    page = await the_page_of_the_yes(id, ela)
    packages = [
        f"{one.manager}: da {', '.join(one.sites)}, e da nessun altro posto"
        for one in page.packages
    ]
    pairs = [
        parts.pair(HERE, "Tappe", f"{page.stages}: ELA le controlla tutte, e nient'altro"),
        parts.pair(HERE, "Modello", visible(page.model or "", lines=False)),
        parts.pair(HERE, "Pacchetti", "; ".join(packages) or "nessuno: non si scarica niente"),
    ]
    return pages.page(
        HERE,
        "project-plan",
        sheets=WHERE,
        nav=the_nav(),
        files=pages.joined(
            parts.text_field(HERE, f"file-{place}", name, text)
            for place, (name, text) in enumerate(page.files.items(), 1)
        ),
        pairs=pages.joined(pairs),
        notes=pages.joined(pages.fragment(HERE, "notice", text=one) for one in page.notes),
        read=_read_first(page),
        id=id,
        fingerprint=page.fingerprint,
        change=pages.fragment(HERE, "project-change", id=id),
        ceiling=the_ceiling(identity),
    )


@router.post("/project/yes")
async def project_yes(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The second yes, to the two files whose fingerprint the page showed."""
    _only_here(identity)
    fields = await _fields(request)
    yes = YesIn(fingerprint=fields.get("fingerprint", ""))
    return _to((await say_yes(_id(fields), yes, ela, identity)).id)


# What the user wants of it ----------------------------------------------------------------------


def _controls(found: ProjectDetail, here: bool) -> pages.Markup:
    """What can be done with it now: to stop it from everywhere, the rest at the Mac. Whether the
    phone sees it is said of a closed one too: it stays in the list."""
    halted = found.state in (State.STOPPED, State.CLOSED)
    gestures = [] if halted else [pages.fragment(HERE, "project-stop", id=found.id)]
    if not here:
        return pages.joined([*gestures, _from_the_mac()])
    phone = _phone(found)
    if found.state is State.CLOSED:
        return phone
    if found.needs is Needed.RESUME:
        gestures.append(pages.fragment(HERE, "project-resume", id=found.id))
    if found.goal is not None:
        gestures.append(pages.fragment(HERE, "project-change", id=found.id))
    if found.model is not None:
        label = "Cambia il modello"
        gestures.append(pages.fragment(HERE, "project-to-model", id=found.id, label=label))
    gestures.append(pages.fragment(HERE, "project-to-repository", id=found.id))
    return pages.joined([*gestures, phone, pages.fragment(HERE, "project-close", id=found.id)])


def _phone(found: ProjectDetail) -> pages.Markup:
    """Whether the phone sees it, and the gesture that makes it the other way."""
    return pages.fragment(
        HERE,
        "project-phone",
        id=found.id,
        now=ON_THE_PHONE if found.phone else OFF_THE_PHONE,
        open="no" if found.phone else OPEN,
        label="Chiudilo al telefono" if found.phone else "Aprilo al telefono",
    )


@router.post("/project/change")
async def project_change(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """What to change of the goal or of the roadmap."""
    _only_here(identity)
    fields = await _fields(request)
    asked = ChangeIn(words=fields.get("words", ""))
    return _to((await ask_for_a_change(_id(fields), asked, ela, identity)).id)


@router.post("/project/phone")
async def project_phone(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Whether the phone sees it. Only at the Mac: a page that is away cannot open for itself what
    is closed to it."""
    _only_here(identity)
    fields = await _fields(request)
    said = PhoneIn(open=fields.get("open") == OPEN)
    return _to((await show_on_the_phone(_id(fields), said, ela, identity)).id)


@router.post("/project/wish")
async def project_wish(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """What the user wants of the bell. Words that are not one precise wish are not guessed: the
    page asks which one they are, and nothing was written."""
    _only_here(identity)
    fields = await _fields(request)
    project, asked = _id(fields), WishIn(words=fields.get("words", ""))
    try:
        return _to((await wish(project, asked, ela, identity)).id)
    except ProjectRefusedError as error:
        if error.code != WISH_UNCLEAR:
            raise
    left = [one.number for one in (await one_project(project, ela)).roadmap if _is_left(one)]
    return pages.page(
        HERE,
        "project-which",
        sheets=WHERE,
        nav=the_nav(),
        words=parts.theirs(HERE, "Che cosa hai scritto", asked.words),
        ways=pages.joined(
            pages.fragment(HERE, "project-way", id=project, words=one) for one in ways(left)
        ),
        ask=_ask(project),
        id=project,
        ceiling=the_ceiling(identity),
    )


def _is_left(stage: StageOut) -> bool:
    return stage.state is not StageState.DONE


@router.post("/project/unwish")
async def project_unwish(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Take back something the user asked of the bell."""
    _only_here(identity)
    fields = await _fields(request)
    dropped = UnwishIn(wish=UUID(fields.get("wish", "")))
    return _to((await unwish(_id(fields), dropped, ela, identity)).id)


@router.post("/project/notice")
async def project_notice(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """What the user says of a notice, from wherever this console is."""
    fields = await _fields(request)
    found = await project_there(ela, identity, _id(fields))
    return _to((await say_of_a_notice(found.id, parts.word_in(fields), ela, identity)).id)


@router.post("/project/stop")
async def project_stop(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Stop it, from wherever this console is: it takes away, and does not widen."""
    found = await project_there(ela, identity, _id(await _fields(request)))
    return _to((await stop(found.id, ela, identity)).id)


@router.post("/project/resume")
async def project_resume(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Go on, after a stop or after what did not let it was mended."""
    _only_here(identity)
    return _to((await go_on(_id(await _fields(request)), ela, identity)).id)


@router.post("/project/close")
async def project_close(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Close it, for ever: the form has a box to tick, because there is no way back."""
    _only_here(identity)
    fields = await _fields(request)
    if fields.get("sure") != SURE:
        raise ValueError("to close a project for ever, tick the box that says so")
    return _to((await close(_id(fields), ela, identity)).id)
