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
work or makes it go on — the sentence, the model, the yes to the two files, a change, «go on» —, and
what ends it for ever, is given where ELA is (decision 132, and the ceiling of M17.2 dec. J).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from ela.api import pages, project_words
from ela.api.companion import form, may_see
from ela.api.console import HERE, WHERE, the_ceiling, the_nav
from ela.api.deps import ElaDep, IdentityDep
from ela.api.errors import ApiError
from ela.api.project_words import inert, now
from ela.api.projects import (
    ask_for_a_change,
    changes,
    choose_the_model,
    close,
    every_project,
    go_on,
    new_project,
    one_project,
    say_yes,
    stop,
    the_page_of_the_model,
    the_page_of_the_yes,
)
from ela.api.questions import answer
from ela.api.schemas import (
    ChangeIn,
    CheckOut,
    FileDiffOut,
    ModelIn,
    PlanModelOut,
    ProjectDetail,
    ProjectIn,
    ProjectOut,
    QuestionOut,
    ReadFirst,
    StageOut,
    YesIn,
)
from ela.api.security import Identity
from ela.domain import PrivacyLevel, visible
from ela.executive.moves import Needed
from ela.executive.standing import State

__all__ = ["AT_THE_MAC", "NO_PROJECTS", "ProjectOutOfReachError", "router"]

router = APIRouter(prefix="/console", tags=["console"])

AT_THE_MAC: Final = (
    "Da qui vedi, rispondi e fermi. Cominciare un progetto, il modello, il sì all'obiettivo e alla "
    "roadmap, le modifiche, «vai avanti» e «chiudi» si danno dal Mac."
)
NO_PROJECTS: Final = "Nessun progetto."
NOTHING_CHANGED: Final = "Non è cambiato niente."
ROWS: Final = 24
"""How many lines of a text are seen at once, at most: the field scrolls."""
SURE: Final = "yes"


class ProjectOutOfReachError(ApiError):
    """Something that is given at the Mac, asked from a console that is not there."""

    def __init__(self) -> None:
        super().__init__(AT_THE_MAC)


def _here(identity: Identity) -> bool:
    """Whether this console is at the Mac: both ends of its socket are loopback, and the middleware
    said so."""
    return may_see(identity, PrivacyLevel.LOCAL_ONLY)


def _only_here(identity: Identity) -> None:
    if not _here(identity):
        raise ProjectOutOfReachError


def _to(project: UUID) -> Response:
    return RedirectResponse(f"/console/project?id={project}", status_code=303)


async def _fields(request: Request) -> dict[str, str]:
    return form(await request.body())


# What there is ----------------------------------------------------------------------------------


@router.get("/projects")
async def projects_view(ela: ElaDep, identity: IdentityDep) -> Response:
    """Every project, the last born first: its word, and what it is doing now."""
    found = tuple(reversed(await every_project(ela)))
    return pages.page(
        HERE,
        "projects",
        sheets=WHERE,
        nav=the_nav(),
        rows=pages.joined(_row(one) for one in found)
        if found
        else pages.fragment(HERE, "empty", text=NO_PROJECTS),
        new=pages.fragment(HERE, "project-new") if _here(identity) else _from_the_mac(),
        ceiling=the_ceiling(identity),
    )


def _from_the_mac() -> pages.Markup:
    return pages.fragment(HERE, "notice", text=AT_THE_MAC)


def _row(one: ProjectOut) -> pages.Markup:
    return pages.fragment(
        HERE,
        "row-project",
        light=project_words.LIGHTS[one.state],
        id=one.id,
        what=visible(one.phrase, lines=False),
        now=now(one),
        word=project_words.STATE_WORDS[one.state],
    )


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
    found = await one_project(id, ela)
    return pages.page(
        HERE,
        "project",
        sheets=WHERE,
        nav=the_nav(),
        light=project_words.LIGHTS[found.state],
        word=project_words.STATE_WORDS[found.state],
        now=now(found),
        why=_theirs("Che cosa ha detto chi l'ha fermato", found.why),
        phrase=_theirs("Che cosa hai chiesto", found.phrase),
        pairs=_pairs(found),
        next=_next(found, _here(identity)),
        questions=pages.joined(_question(one) for one in found.questions),
        goal=_theirs("L'obiettivo", found.goal or ""),
        roadmap=pages.joined(_stage(one) for one in found.roadmap)
        if found.roadmap
        else pages.fragment(HERE, "empty", text="Non c'è ancora una roadmap."),
        choices=_choices(found),
        work=_work(found),
        controls=_controls(found, _here(identity)),
        ceiling=the_ceiling(identity),
    )


def _theirs(whose: str, words: str) -> pages.Markup:
    """Words that are not ELA's, in the frame that says whose they are; nothing for none."""
    lines = inert(words)
    if not lines:
        return pages.joined(())
    return pages.fragment(HERE, "project-words", whose=whose, lines=_lines(lines))


def _lines(lines: Iterable[str]) -> pages.Markup:
    return pages.joined(pages.fragment(HERE, "project-line", text=one) for one in lines)


def _pair(key: str, value: str) -> pages.Markup:
    return pages.fragment(HERE, "pair", key=key, value=value)


def _pairs(found: ProjectDetail) -> pages.Markup:
    pairs = [_pair("Modello", visible(found.model or "non ancora scelto", lines=False))]
    if found.stages:
        pairs.append(_pair("Tappe", project_words.stages_done(found)))
    if found.reason:
        pairs.append(_pair("Perché", found.reason))
    if found.folder:
        pairs.append(_pair("Parte da", visible(found.folder, lines=False)))
    pairs.extend(_pair(name, said) for name, said in project_words.plan_used(found.windows))
    if found.cost is not None:
        pairs.append(_pair("Consumo dichiarato", project_words.cost_said(found.cost)))
    return pages.joined(pairs)


def _next(found: ProjectDetail, here: bool) -> pages.Markup:
    """The page of what only the user can give, where it is a page: the model, or the yes."""
    if found.needs not in (Needed.MODEL, Needed.YES):
        return pages.joined(())
    if not here:
        return _from_the_mac()
    if found.needs is Needed.MODEL:
        return pages.fragment(HERE, "project-to-model", id=found.id, label="Scegli il modello")
    return pages.fragment(HERE, "project-to-plan", id=found.id)


# Its question -----------------------------------------------------------------------------------


def _question(one: QuestionOut) -> pages.Markup:
    """What it asks, in a frame of ELA's that says who asks it; the yes, or the choices, each its
    own button; and apart from them the place for words."""
    return pages.fragment(
        HERE,
        "project-question",
        asks=project_words.ASKS[one.by_ela],
        text=_lines(inert(one.text)),
        buttons=_buttons(one),
        id=one.id,
        label="Che cosa cambiare" if one.by_ela and one.choices else "Rispondi con parole tue",
        help=project_words.WORDS_ARE_NO_YES
        if one.by_ela and one.choices
        else project_words.WHERE_WORDS_GO,
    )


def _buttons(one: QuestionOut) -> pages.Markup:
    if one.by_ela and one.choices:
        yes = project_words.YES_WORDS[one.cause]
        return pages.fragment(HERE, "project-yes", id=one.id, label=yes)
    return pages.joined(
        pages.fragment(
            HERE, "project-choice", id=one.id, number=number, text=visible(choice, lines=False)
        )
        for number, choice in enumerate(one.choices, 1)
    )


@router.post("/project/answer")
async def project_answer(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The answer, by the gesture that was made, and what ELA took it for."""
    given = await answer(*project_words.answer_in(await _fields(request)), ela, identity)
    return pages.page(
        HERE,
        "project-answered",
        sheets=WHERE,
        nav=the_nav(),
        taken=project_words.answered(given),
        id=given.project_id,
        ceiling=the_ceiling(identity),
    )


# Its stages, and its work -----------------------------------------------------------------------


def _stage(one: StageOut) -> pages.Markup:
    return pages.fragment(
        HERE,
        "project-stage",
        number=one.number,
        title=visible(one.title, lines=False),
        state=project_words.STAGE_WORDS[one.state],
        does=_lines(inert(one.does)),
        criterion=visible(one.criterion, lines=False),
        check=pages.joined(()) if one.checked is None else _check(one.checked),
    )


def _check(checked: CheckOut) -> pages.Markup:
    """What the last check of a stage found: what was run, what there was none of — named, and
    never as something that passed —, and what who did not write it says."""
    pairs = [_pair(name, said) for name, said in project_words.check_said(checked)]
    return pages.joined(
        [
            pages.fragment(HERE, "project-pairs", pairs=pages.joined(pairs)),
            _theirs("Con le parole di chi ha controllato", checked.why or checked.judged),
        ]
    )


def _choices(found: ProjectDetail) -> pages.Markup:
    said = [project_words.choice_said(one) for one in found.choices]
    if not said:
        return pages.joined(())
    return pages.fragment(HERE, "project-choices", lines=_lines(said))


def _work(found: ProjectDetail) -> pages.Markup:
    """The diff, and the command that takes the work out of ELA. Nothing before there is a stage."""
    if not found.roadmap:
        return pages.joined(())
    take = (
        pages.joined(())
        if found.take is None
        else pages.fragment(HERE, "project-take", command=found.take)
    )
    return pages.fragment(HERE, "project-work", id=found.id, take=take)


@router.get("/project/diff")
async def project_diff(
    ela: ElaDep,
    identity: IdentityDep,
    id: Annotated[UUID, Query()],
    whole: Annotated[bool, Query()] = False,
) -> Response:
    """What changed, file by file: in the stage of now, or up to the last work that passed."""
    found = await changes(id, ela, whole)
    return pages.page(
        HERE,
        "project-diff",
        sheets=WHERE,
        nav=the_nav(),
        title="Fino all'ultimo lavoro che ha passato il controllo" if whole else "In questa tappa",
        files=pages.joined(_file(place, one) for place, one in enumerate(found, 1))
        if found
        else pages.fragment(HERE, "empty", text=NOTHING_CHANGED),
        id=id,
        ceiling=the_ceiling(identity),
    )


def _file(place: int, one: FileDiffOut) -> pages.Markup:
    """One file. That it is binary, and how many lines are not here, ELA says beside it."""
    said = [project_words.file_said(one)]
    title = visible(one.path, lines=False)
    text = _text(f"diff-{place}", title, one.text) if one.text else _pair_title(title)
    return pages.joined([text, *(pages.fragment(HERE, "why", text=line) for line in said)])


def _pair_title(title: str) -> pages.Markup:
    return pages.fragment(HERE, "project-line", text=title)


def _text(name: str, title: str, text: str) -> pages.Markup:
    """A long text of somebody else's, in a field that is only read."""
    shown = visible(text, lines=True)
    rows = min(shown.count("\n") + 1, ROWS)
    return pages.fragment(HERE, "project-text", name=name, title=title, rows=rows, text=shown)


# The two yeses ----------------------------------------------------------------------------------


def _read_first(page: ReadFirst) -> pages.Markup:
    """Where what a session reads goes, as ELA says it everywhere, and the provider's pages."""
    passages = [
        pages.fragment(HERE, "project-passage", title=one.title, lines=_lines(one.lines))
        for one in page.where_it_goes
    ]
    links = [pages.fragment(HERE, "project-link", name=one.name, url=one.url) for one in page.links]
    return pages.joined([*passages, *links])


@router.get("/project/model")
async def project_model(
    ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]
) -> Response:
    """The page of the first yes: the models of the plan, what is in the folder, and where what the
    sessions read goes."""
    _only_here(identity)
    page = await the_page_of_the_model(id, ela)
    return pages.page(
        HERE,
        "project-model",
        sheets=WHERE,
        nav=the_nav(),
        folder=pages.joined(())
        if page.folder is None
        else pages.fragment(
            HERE,
            "project-folder",
            path=visible(page.folder.path, lines=False),
            commit=page.folder.commit[:12],
            speaks=_lines(visible(one, lines=False) for one in page.folder.speaks),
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
        _pair("Tappe", f"{page.stages}: ELA le controlla tutte, e nient'altro"),
        _pair("Modello", visible(page.model or "", lines=False)),
        _pair("Pacchetti", "; ".join(packages) or "nessuno: non si scarica niente"),
    ]
    return pages.page(
        HERE,
        "project-plan",
        sheets=WHERE,
        nav=the_nav(),
        files=pages.joined(
            _text(f"file-{place}", name, text)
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
    """What can be done with it now: to stop it from everywhere, the rest at the Mac."""
    if found.state is State.CLOSED:
        return pages.joined(())
    halted = found.state is State.STOPPED
    parts = [] if halted else [pages.fragment(HERE, "project-stop", id=found.id)]
    if not here:
        return pages.joined([*parts, _from_the_mac()])
    if found.needs is Needed.RESUME:
        parts.append(pages.fragment(HERE, "project-resume", id=found.id))
    if found.goal is not None:
        parts.append(pages.fragment(HERE, "project-change", id=found.id))
    if found.model is not None:
        label = "Cambia il modello"
        parts.append(pages.fragment(HERE, "project-to-model", id=found.id, label=label))
    return pages.joined([*parts, pages.fragment(HERE, "project-close", id=found.id)])


@router.post("/project/change")
async def project_change(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """What to change of the goal or of the roadmap."""
    _only_here(identity)
    fields = await _fields(request)
    asked = ChangeIn(words=fields.get("words", ""))
    return _to((await ask_for_a_change(_id(fields), asked, ela, identity)).id)


@router.post("/project/stop")
async def project_stop(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Stop it, from wherever this console is: it takes away, and does not widen."""
    return _to((await stop(_id(await _fields(request)), ela, identity)).id)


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
