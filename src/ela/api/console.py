"""The pages of the Command Center: observe ELA, and answer it (M17.2; ADR 0044).

The console is a **client of the API like the CLI**, and here that is a property and not a
promise: every page is composed from what a route function returns, and this module never reaches
a port, a store, the catalogue or the executor through :class:`~ela.composition.Ela` — architecture
rule 55, whose set of page modules is **derived** and no longer a single name.

Four views when M17.2 built it (dec. G): the home with the presence, the Approval Center, the
Device Center, and a task as an **execution summary** — never a model's reasoning. **Five since
M13.12** (ADR 0062, decision 23 of the review): the policies of §59, by the rule that every
milestone adding a capacity adds its view (STATO 5.10). **Six since M13.9** (ADR 0063 §10,
decision 38): ELA's browser with the user's accounts, and the vault. **Seven since M14.7** (ADR
0084 §9): the projects, in a module of their own, :mod:`ela.api.console_projects`. What a view
shows has to exist in a route first; nothing here reads the world a second way, and no route grew
to serve these pages.

Two things it shares with the phone instead of writing them twice. The **conduct of a "yes"** —
answer, then run — lives in ``api/approvals.py``, on the routes' side of the boundary (dec. K.1).
The **projection and the ceiling** — ``presence``, ``may_see``, and the words for a number of
seconds — live in ``api/companion.py``, where the first surface wrote them: both modules are
walked by rule 55, so moving them to a module the rule does not walk would trade a tidier import
for a door nobody tends.

What is this surface's own is the **ceiling in force**, said in both directions (dec. 17 of the
review): from the tailnet, that the content stays on the Mac; on loopback, that it is visible
because the reader is on this machine. A page that spoke only while hiding would let somebody
believe there is no ceiling when it is not hiding — and it is the one way the risk of an inbound
forward through the loopback can be seen by eye.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Final
from urllib.parse import parse_qsl
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from ela.api import pages
from ela.api.approvals import answered_and_resumed
from ela.api.browser import FREE, browser_of, window_opened, window_shut, window_turned
from ela.api.companion import (
    NO_FINISHED,
    NO_LIVE,
    ONLY_AT_THE_MAC,
    TARGET,
    answered_said,
    counted,
    end_caption,
    end_said,
    finished_title,
    form,
    halt_phrase,
    live_title,
    may_see,
    presence,
    reach_of,
    terms,
    when,
)
from ela.api.deps import ElaDep, IdentityDep, RunningDep
from ela.api.devices import list_devices
from ela.api.errors import ApiError
from ela.api.nodes import enrolled
from ela.api.policies import created, ended_of, policies_of, preview_of, revoked_policy
from ela.api.project_reach import Home, approvals_there, task_there, the_home
from ela.api.project_words import at
from ela.api.results import read_results
from ela.api.schemas import (
    ApprovalOut,
    BrowserOut,
    CancelIn,
    DeclarationIn,
    DeviceOut,
    ExecutionResultOut,
    LimitOut,
    PolicyConfirmIn,
    PolicyIn,
    PolicyOut,
    PreviewOut,
    StepOut,
    TaskDetail,
    TaskOut,
    TaskPageOut,
    TermsOut,
    VaultOut,
    WaitingPageOut,
)
from ela.api.security import CONSOLE_SURFACE, Anonymous, Identity, note, welcome
from ela.api.tasks import cancel_task, read_task
from ela.api.vault import vault_locked, vault_of
from ela.domain import (
    ApprovalId,
    DeviceRole,
    Halt,
    OperatingSystem,
    PrivacyLevel,
    StepState,
    TaskState,
    amount,
    listed,
    visible,
)
from ela.executive.standing import State
from ela.permissions import PolicyState
from ela.ports import (
    PROFILE_PROCESS,
    PROFILE_WINDOW,
    VAULT_UNLOCKED,
    ApprovalOutOfReachError,
    EnrollmentConsumedError,
    EnrollmentExpiredError,
    EnrollmentRoleError,
    NotFoundError,
)
from ela.tasks.engine import LIVE_STATES

__all__ = ["HERE", "HOME", "WHERE", "router", "summary", "the_ceiling", "the_nav"]

router = APIRouter(prefix="/console", tags=["console"])

HERE: Final = CONSOLE_SURFACE.templates
"""Which folder of ``apps/`` this module's markup comes from."""
WHERE: Final = CONSOLE_SURFACE.prefix
"""Where this surface's two stylesheets are served: the composer writes the ``href`` from it."""
HOME: Final = "/console/"

FROM_THIS_MACHINE: Final = (
    "Stai leggendo da questa macchina: il contenuto dei task locali è visibile."
)
"""The ceiling in force on loopback (dec. J, dec. 17 of the review)."""
FROM_AWAY: Final = (
    "Stai leggendo da fuori: di un task che resta sul Mac vedi l'id, non il contenuto."
)
"""The ceiling in force from anywhere else — the same one the phone lives under."""
STAYS_ON_THE_MAC: Final = "Il contenuto resta sul Mac: aprilo da lì."
NOTHING_WAITS: Final = "Nient'altro ti aspetta."
NOTHING_RUNS: Final = "Non sta facendo niente."
AFTER_YES: Final = "ELA riprende il task adesso; uno step affidato a un altro nodo aspetta."
STOPPED: Final = "fermato dal Command Center"
"""What the audit reads as the reason of a cancellation asked from the Command Center (§65)."""
RESULTS_ARE_ELSEWHERE: Final = (
    "Il contenuto di un risultato non si legge qui: è su GET /tasks/<id>/results, "
    "dietro il token del Core."
)
"""Dec. K.2: the summary **names** what it does not show, instead of ending at «completato»."""
NO_RESULTS: Final = "Nessun risultato: questo task non ha ancora prodotto niente."
NO_PLAN: Final = "Nessun piano: questo task non ne ha ancora uno, e nessuno step da percorrere."
"""Dec. K.2 where nobody had looked (the hand test of 2026-09-20, dec. 21 of the review).

An empty list renders as an empty list, and an empty ``<ol>`` reads as «1.» and nothing — which
says «there is nothing to say» in the one way that is indistinguishable from a bug. Every empty
case of the four views names itself, and each has its test.
"""
NO_DEVICES: Final = "Nessuna identità nel registro."
NO_TOOLS: Final = "nessuno"
TWO_FACTS: Final = (
    "La disponibilità è il fatto dell'heartbeat; l'ultimo contatto dice quando quell'identità "
    "ha parlato con ELA. Sono due fatti, e due colonne."
)
A_CONSOLE: Final = "Il Command Center è un browser: dai un nome e lascia il tuo sistema."
NO_SUCH_CODE: Final = "Questo codice non esiste. Coniane uno al Mac e incollalo qui."
TOO_LATE: Final = "Questo codice è scaduto: dura dieci minuti. Coniane un altro."
ALREADY_SPENT: Final = "Questo codice è già stato usato. Coniane un altro."
ANOTHER_ROLE: Final = "Questo codice non è di una console. Al Mac: --role console."
SHOWN: Final = 8
"""How many rows a list of tasks keeps on the home: the live ones, newest first, and the last to
finish, the last first — one number for the two lists of the tile (M17.2b dec. 1). A list without a
bound stops being readable, and when it cuts it says how much it is showing — the lesson of the
phone's home (ADR 0043). Not measured: it is the only answer this surface has given to «how many
rows», and a second number would be a second opinion on the same question."""
ANSWER_FIELD: Final = "answer"
YES: Final = "yes"


# ----------------------------------------------------------------------------------------
# What every page says about itself
# ----------------------------------------------------------------------------------------


def the_nav() -> pages.Markup:
    """The views a page links to. One template, not a copy in every page."""
    return pages.fragment(HERE, "nav")


def the_ceiling(identity: Identity) -> pages.Markup:
    """Which ceiling is in force, said **in both directions** (dec. 17 of the review).

    The effective level is the middleware's (dec. J): ``LOCAL_ONLY`` only when both ends of the
    socket are loopback, and only for a console. The page does not look at the socket — that
    would be a second place deciding who is calling — it reads what the identity carries.
    """
    here = identity.privacy is PrivacyLevel.LOCAL_ONLY
    return pages.fragment(HERE, "notice", text=FROM_THIS_MACHINE if here else FROM_AWAY)


def _title(goal: str, identifier: object, identity: Identity, level: PrivacyLevel | None) -> str:
    """What a page calls a task: its goal, or its id when the ceiling keeps the goal on the Mac."""
    return goal if may_see(identity, level) else str(identifier)


# ----------------------------------------------------------------------------------------
# The home
# ----------------------------------------------------------------------------------------


@router.get("/")
async def home(ela: ElaDep, identity: IdentityDep) -> Response:
    """The presence, what is happening now, and the three tiles (§7, §8 of the design).

    Never every task (M17.2b, C6): the live ones by their states, and the last to finish with how
    many finished in all, through the route that answers exactly that — the finished grow for
    ever, and a home that loaded them all to show eight would be what the review of M8.1 took out
    of ``/diagnostics``.
    """
    here = await the_home(ela, identity, SHOWN)
    working = next((one for one in here.alive if one.state is TaskState.EXECUTING), None)
    detail = None if working is None else await read_task(working.id, ela)
    devices = await list_devices(ela)
    return pages.page(
        HERE,
        "home",
        sheets=WHERE,
        nav=the_nav(),
        state=presence(here.approvals, here.alive, here.projects),
        now=_now(detail, identity),
        tiles=_tiles(here, devices, identity),
        ceiling=the_ceiling(identity),
    )


def _now(detail: TaskDetail | None, identity: Identity) -> pages.Markup:
    """§8 of the design: what ELA is doing, answered without opening a task manager."""
    if detail is None:
        return pages.fragment(HERE, "nothing", text=NOTHING_RUNS)
    return pages.fragment(
        HERE,
        "now",
        id=detail.id,
        what=_title(detail.goal, detail.id, identity, detail.max_privacy),
        steps=_steps(detail.steps, identity, detail.max_privacy),
    )


def _steps(
    steps: tuple[StepOut, ...], identity: Identity, level: PrivacyLevel | None
) -> pages.Markup:
    """The plan, in topological order, with the one that is running marked.

    A step's goal is the user's content, so the ceiling applies to it as it does to the task's:
    what is shown instead is the capability the step asks for, which is the catalogue's word and
    not the user's.
    """
    if not steps:
        return pages.fragment(HERE, "empty", text=NO_PLAN)
    return pages.fragment(
        HERE,
        "steps",
        rows=pages.joined(_step(one, identity, level) for one in steps),
    )


def _step(one: StepOut, identity: Identity, level: PrivacyLevel | None) -> pages.Markup:
    """One step: done, running, or neither — three templates, each named where it is filled.

    Written as three calls and not as a lookup in a table: the closed world between the markup
    and the code that fills it is read from the source, and a name that arrives through a
    variable is a template nobody can see (``tests/command_center/test_templates.py``).
    """
    said = one.goal if may_see(identity, level) else ", ".join(one.required_capabilities) or "step"
    if one.state is StepState.COMPLETED:
        return pages.fragment(HERE, "step-done", what=said)
    if one.state is StepState.RUNNING:
        return pages.fragment(HERE, "step-now", what=said)
    return pages.fragment(HERE, "step", what=f"{said} · {one.state.value}")


def _row(one: TaskOut, identity: Identity, halt: Halt | None = None) -> pages.Markup:
    """A task as a row of the tile: its goal or its id, its state, and the way to its summary.

    Live or finished, the same row: a finished task has a summary too, and reaching it is what
    decision 22 of M17.2 had left to its id alone (M17.2b). A stopped one says what the step in
    progress had done (M6.3c, ADR 0054 §8); an ended one why it ended, and who said no, in the form
    its ceiling allows (M13.1e, ADR 0059)."""
    said = end_caption(one.end, may_see(identity, one.max_privacy))
    return pages.fragment(
        HERE,
        "row-task",
        state="WORKING" if one.state is TaskState.EXECUTING else "IDLE",
        what=_title(one.goal, one.id, identity, one.max_privacy),
        key=one.state.value,
        id=one.id,
        halt=_halt(halt),
        why=pages.fragment(HERE, "why", text=said) if said else pages.Markup(""),
    )


def _halt(halt: Halt | None) -> pages.Markup:
    if halt is None:
        return pages.Markup("")
    return pages.fragment(HERE, "halt", text=halt_phrase(halt))


def _tiles(here: Home, devices: tuple[DeviceOut, ...], identity: Identity) -> pages.Markup:
    """Tasks, projects, devices, attention: the three tiles of §7 of the design, and the one of the
    projects (M14.7), whose number is how many wait for the user.

    The tasks tile is a **list** and not only a number, because it is how a task is reached: its
    rows link to the execution summary. It holds two groups — the TASKS tile of §7 of the design has
    the running and the failed in one place —: **the live ones**, newest first, and **the last to
    finish**, the last first (M17.2b, ADR 0049). Each stops at :data:`SHOWN` and carries its cut in
    its own title, and each says what it holds when it holds nothing. Until M17.2b the tile listed
    the live ones alone, and the outcome the user was waiting for was the one it stopped showing.
    """
    usable = tuple(one for one in devices if one.available)
    alive, finished = here.alive, here.finished
    recent = tuple(reversed(alive))[:SHOWN]
    return pages.joined(
        [
            pages.fragment(
                HERE,
                "tile-rows",
                title="Task",
                rows=pages.joined(
                    [
                        pages.fragment(HERE, "group", title=live_title(len(recent), len(alive))),
                        *(_row(one, identity) for one in recent),
                        *(() if recent else (pages.fragment(HERE, "notice", text=NO_LIVE),)),
                        pages.fragment(HERE, "group", title=finished_title(SHOWN, finished.total)),
                        *(_row(one, identity, one.halt) for one in finished.tasks),
                        *(
                            ()
                            if finished.tasks
                            else (pages.fragment(HERE, "notice", text=NO_FINISHED),)
                        ),
                    ]
                ),
            ),
            pages.fragment(
                HERE,
                "tile",
                title="Progetti",
                number=sum(one.state is State.WAITS_FOR_YOU for one in here.projects),
                detail=f"aspettano te · {len(here.projects)} in tutto",
            ),
            pages.fragment(
                HERE,
                "tile",
                title="Dispositivi",
                number=f"{len(usable)} / {len(devices)}",
                detail=f"disponibili adesso · {len(alive) + finished.total} task in tutto",
            ),
            pages.fragment(
                HERE,
                "tile",
                title="Attenzione",
                number=len(here.approvals),
                detail=counted(len(here.approvals), "una domanda", "domande") or NOTHING_WAITS,
            ),
        ]
    )


# ----------------------------------------------------------------------------------------
# The Approval Center (§14, §29 of the design)
# ----------------------------------------------------------------------------------------


@router.get("/approvals")
async def approvals(ela: ElaDep, identity: IdentityDep) -> Response:
    """Every question that waits, oldest first: the list the phone shows on its home."""
    waiting = await approvals_there(ela, identity)
    rows = (
        pages.fragment(HERE, "notice", text=NOTHING_WAITS)
        if not waiting
        else pages.joined(
            pages.fragment(
                HERE,
                "row-approval",
                id=one.id,
                what=one.capability_id,
                when=when(one.created_at),
                risk="" if one.risk is None else one.risk.value,
            )
            for one in waiting
        )
    )
    return pages.page(
        HERE, "approvals", sheets=WHERE, nav=the_nav(), rows=rows, ceiling=the_ceiling(identity)
    )


@router.get("/approval")
async def approval(ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]) -> Response:
    """One question, with the parts of it a page can show (M12.5 dec. F).

    What is **not** shown is as deliberate, and for the reasons ADR 0043 already wrote: the
    **device**, because when the question is born the placement is not decided and the level is
    (ADR 0038 §16); the **consequences** and the **reversibility**, because the catalogue does not
    state them and a page that wrote them would be inventing them. There is no `EDIT`: changing a
    question is not something ELA can do.
    """
    found = await _answerable(ela, identity, id)
    reach = await reach_of(ela, identity, found)
    seen = reach.seen
    return pages.page(
        HERE,
        "approval",
        sheets=WHERE,
        nav=the_nav(),
        capability=found.capability_id,
        description=found.description if seen else "",
        pairs=_pairs(found, seen, reach.of_a_project),
        content=_content(found, seen),
        answer=pages.fragment(HERE, "answer", id=found.id)
        if reach.answers
        else pages.fragment(HERE, "notice", text=ONLY_AT_THE_MAC if seen else STAYS_ON_THE_MAC),
        after=AFTER_YES if reach.answers else "",
        task=pages.fragment(HERE, "open-task", id=found.task_id),
        ceiling=the_ceiling(identity),
    )


def _pairs(found: ApprovalOut, seen: bool, of_a_project: bool = False) -> pages.Markup:
    """The facts every question shows, whatever the ceiling: none of them is content. Where it may
    go is said of a task that may travel, and not of a project's: there the question says it."""
    pairs = [pages.fragment(HERE, "pair-risk", risk="" if found.risk is None else found.risk.value)]
    if found.max_privacy is not None and not of_a_project:
        pairs.append(
            pages.fragment(
                HERE, "pair", key="Dove può andare", value=f"un nodo {found.max_privacy.value}"
            )
        )
    if found.grant_uses is not None and found.grant_seconds is not None:
        pairs.append(
            pages.fragment(
                HERE, "pair", key="Durata", value=terms(found.grant_uses, found.grant_seconds)
            )
        )
    if found.expires_at is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Scade", value=f"il {at(found.expires_at)}"))
    # What saying yes costs in money, for a call that spends (M14.1, ADR 0057; decision H): the
    # executor's lines, rendered as they stand. Not content, so whatever the ceiling.
    if found.worst_case:
        pairs.append(pages.fragment(HERE, "pair", key="Costo massimo", value=found.worst_case))
    if found.left:
        pairs.append(pages.fragment(HERE, "pair", key="Resta nel mese", value=found.left))
    # A guided session of the browser (M14.3, ADR 0060; decision 4): the model, the most it may
    # spend, the looks and what leaves the machine are ELA's numbers and words — whatever the
    # ceiling —; the sentence and the sites are the plan's, behind it like the goal.
    if found.model:
        pairs.append(pages.fragment(HERE, "pair", key="Modello", value=found.model))
    if found.max_cost:
        pairs.append(pages.fragment(HERE, "pair", key="Spesa massima", value=found.max_cost))
    if found.looks is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Gesti massimi", value=str(found.looks)))
    if found.sends:
        pairs.append(pages.fragment(HERE, "pair", key="Che cosa esce", value=found.sends))
    # Why it asks, policy by policy (M13.12, ADR 0062; decision 8): short ids and numbers, never a
    # site — above the ceiling, so the yes is offered with it or not at all (ADR 0045 §11).
    if found.why is not None:
        pairs.append(
            pages.fragment(HERE, "pair", key="Perché te lo chiedo", value="; ".join(found.why))
        )
    if found.beyond:
        pairs.append(pages.fragment(HERE, "pair", key="Una policy non basta", value=found.beyond))
    if seen and found.phrase:
        pairs.append(
            pages.fragment(HERE, "pair", key="La frase", value=visible(found.phrase, lines=False))
        )
    if seen and found.sites is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Siti", value=listed(found.sites)))
    if seen and found.targets:
        shown = ", ".join(visible(one, lines=False) for one in found.targets)
        pairs.append(pages.fragment(HERE, "pair", key="Su", value=shown))
    # The facts of the machine a question must name (M13.1 dec. G; M13.2 dec. 12), and the reason
    # this surface may answer it at all (dec. H): a surface that did not show them would be offering
    # a yes to something it has not said. The target is called what **the tool** calls it — a page
    # that wrote «Il file» beside a program would be true to the letter and wrong about the yes —
    # and every word of the machine or of the plan passes the one rendering (M13.2 dec. 13).
    if seen and found.machine:
        # Which machine's disk, when it is not this one (M13.3): a node's name and its id's start.
        pairs.append(
            pages.fragment(
                HERE, "pair", key="Su quale macchina", value=visible(found.machine, lines=False)
            )
        )
    if seen and found.target:
        key = found.label or TARGET
        pairs.append(
            pages.fragment(HERE, "pair", key=key, value=visible(found.target, lines=False))
        )
    if seen and found.runs:
        pairs.append(
            pages.fragment(HERE, "pair", key="Porta a", value=visible(found.runs, lines=False))
        )
    if seen and found.arguments is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Argomenti", value=listed(found.arguments)))
    if seen and found.folder:
        pairs.append(
            pages.fragment(HERE, "pair", key="Parte da", value=visible(found.folder, lines=False))
        )
    if seen and found.timeout_seconds is not None:
        pairs.append(
            pages.fragment(HERE, "pair", key="Tempo massimo", value=f"{found.timeout_seconds} s")
        )
    if seen and found.expect_exit is not None:
        pairs.append(
            pages.fragment(HERE, "pair", key="Codice atteso", value=str(found.expect_exit))
        )
    if seen and found.address:
        # What a browser call opens and does (M13.4): the address, the gestures one by one — each
        # value the plan would type —, and the text the page must show after the click.
        pairs.append(
            pages.fragment(HERE, "pair", key="Indirizzo", value=visible(found.address, lines=False))
        )
    if seen and found.gestures is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Gesti", value=listed(found.gestures)))
    if seen and found.expect:
        pairs.append(
            pages.fragment(
                HERE, "pair", key="Testo atteso", value=visible(found.expect, lines=False)
            )
        )
    if seen and found.entry:
        # A login (M13.9, ADR 0063 §9): which entry of the vault the yes covers, and whose — the
        # username masked. The user's content: behind the ceiling, like the address.
        pairs.append(
            pages.fragment(HERE, "pair", key="La voce", value=visible(found.entry, lines=False))
        )
    if seen and found.username:
        pairs.append(
            pages.fragment(
                HERE, "pair", key="Nome utente", value=visible(found.username, lines=False)
            )
        )
    if seen and found.site:
        # A file from the browser (M13.13, ADR 0066): the target above is the file, and these say
        # the site it comes from or is given to, what the yes does there — the capability's
        # sentence, as it stands — and, of a file that leaves, its size and its sha256 as they
        # were when the question was asked. The user's content: behind the ceiling.
        pairs.append(
            pages.fragment(HERE, "pair", key="Il sito", value=visible(found.site, lines=False))
        )
    if seen and found.visits:
        pairs.append(pages.fragment(HERE, "pair", key="Sul sito", value=found.visits))
    if seen and found.size is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Dimensione", value=f"{found.size} byte"))
    if seen and found.digest:
        pairs.append(pages.fragment(HERE, "pair", key="Impronta (sha256)", value=found.digest))
    if seen and found.does:
        # The sentence comes from the capability and is rendered as it stands (M13.1 dec. G):
        # a page that composed one would be lending a write's words to a read.
        pairs.append(pages.fragment(HERE, "pair", key="Che cosa fa", value=found.does))
    if seen and found.unseen:
        # And what ELA did not do on that machine, in the executor's sentence (M13.3, ADR 0048).
        # A page for a call of the browser, a disk for a file (M13.11, ADR 0075 §6).
        where = "La pagina" if found.address else "Il disco"
        pairs.append(pages.fragment(HERE, "pair", key=where, value=found.unseen))
    return pages.joined(pairs)


def _content(found: ApprovalOut, seen: bool) -> pages.Markup:
    """The goal and the declared arguments — the part a ceiling can keep on the Mac."""
    if not seen:
        return pages.Markup("")
    return pages.fragment(
        HERE,
        "asked",
        goal=visible(found.goal, lines=False),
        stated=pages.joined(
            pages.fragment(HERE, "stated", pair=visible(one, lines=False)) for one in found.stated
        ),
    )


@router.post("/answer")
async def answer(
    request: Request, ela: ElaDep, identity: IdentityDep, running: RunningDep
) -> Response:
    """The "yes" or the "no", through the one conduct both surfaces share (dec. K.1)."""
    fields = form(await request.body())
    found = await _answerable(ela, identity, UUID(fields.get("id", "")))
    reach = await reach_of(ela, identity, found)
    if not reach.answers:
        raise ApprovalOutOfReachError(ApprovalId(found.id), enough=not reach.seen)
    await answered_and_resumed(
        found,
        said_yes=fields.get(ANSWER_FIELD) == YES,
        ela=ela,
        identity=identity,
        running=running,
    )
    return RedirectResponse(f"/console/task?id={found.task_id}", status_code=303)


async def _answerable(ela: ElaDep, identity: Identity, id: UUID) -> ApprovalOut:
    """The question with this id, among the ones that can still be answered.

    Read through the route (rule 55), and among the answerable ones for the reason the phone
    does it: a page must not offer an answer ELA would refuse (§33). Not answerable any more —
    already answered, or expired — is a ``404``, exactly as it is for the phone; a question the
    ceiling does not admit is a ``409`` (:class:`ApprovalOutOfReachError`), because it exists and
    the answer is the thing that cannot be given.
    """
    found = next((one for one in await approvals_there(ela, identity) if one.id == id), None)
    if found is None:
        raise NotFoundError("approval", str(id))
    return found


# ----------------------------------------------------------------------------------------
# The Device Center (§11, §12 of the design)
# ----------------------------------------------------------------------------------------


@router.get("/devices")
async def devices(ela: ElaDep, identity: IdentityDep) -> Response:
    """Every identity of the registry, with **availability and last contact apart**.

    The three labels of §11 of the design — WORK NODE, POWER NODE, COMPANION NODE — are not the
    three roles: the Mac and the PC are both ``WORKER``, and what tells them apart there is their
    power, which the registry keeps in ``performance``. The page shows the role *and* that, and
    invents no label the registry does not have.

    §12 of the design — a piece of work moving from one node to another — is not built: no route
    exposes an assignment, and ADR 0043 §9 gave that house to Fase 13.
    """
    rows = await list_devices(ela)
    return pages.page(
        HERE,
        "devices",
        sheets=WHERE,
        nav=the_nav(),
        rows=pages.joined(_device(one) for one in rows)
        if rows
        else pages.fragment(HERE, "empty", text=NO_DEVICES),
        note=TWO_FACTS,
    )


def _device(one: DeviceOut) -> pages.Markup:
    """One identity: what it is, whether it can be used, and when it last spoke."""
    pairs = [
        pages.fragment(HERE, "pair", key="Disponibile", value="sì" if one.available else "no"),
        pages.fragment(HERE, "pair", key="Ultimo contatto", value=when(one.last_seen_at) or "mai"),
        pages.fragment(HERE, "pair", key="Sistema", value=one.os.value),
        pages.fragment(HERE, "pair", key="Potenza", value=one.performance.value),
        pages.fragment(HERE, "pair", key="Privacy", value=one.privacy.value),
        pages.fragment(HERE, "pair", key="Tool", value=", ".join(one.available_tools) or NO_TOOLS),
    ]
    if one.revoked_at is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Revocato", value=when(one.revoked_at)))
    return pages.fragment(
        HERE,
        "device",
        state="WORKING" if one.available else "IDLE",
        name=one.name,
        role=one.role.value,
        key=one.status.value,
        pairs=pages.joined(pairs),
    )


# ----------------------------------------------------------------------------------------
# A task, as an execution summary (§10 of the design)
# ----------------------------------------------------------------------------------------


@router.get("/task")
async def task(ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]) -> Response:
    """What ELA is doing on this task and why, **never** a model's reasoning.

    Two entries of §10's example have no source and are declared rather than invented: CONTEXT,
    because the context of §44 is the machine's and not a task's, and MODEL, because no route
    says which model ran a step — ``ProviderUsage`` has no name in it, and ``ErrorMetadata.model``
    exists only when something failed.
    """
    return await summary(ela, identity, id)


async def summary(ela: ElaDep, identity: IdentityDep, id: UUID) -> Response:
    """The execution summary, composed from ``GET /tasks/{id}`` and ``GET /tasks/{id}/results``."""
    detail = await task_there(ela, identity, id)
    results = await read_results(id, ela)
    seen = may_see(identity, detail.max_privacy)
    pairs = [
        pages.fragment(HERE, "pair", key="Stato", value=detail.state.value),
        *_end_pairs(detail, seen),
        *(
            ()
            if detail.halt is None
            else (
                pages.fragment(
                    HERE, "pair", key="Lo step in corso", value=halt_phrase(detail.halt)
                ),
            )
        ),
        *(
            ()
            if detail.page is None
            else (pages.fragment(HERE, "pair", key="La pagina", value=_page(detail.page)),)
        ),
        pages.fragment(HERE, "pair", key="Creato", value=when(detail.created_at)),
        pages.fragment(HERE, "pair", key="Dove può andare", value=detail.max_privacy.value),
        pages.fragment(
            HERE,
            "pair",
            key="Dispositivo",
            value=", ".join(
                sorted({str(one.device_id) for one in results if one.device_id is not None})
            )
            or "nessuno ancora",
        ),
        *(
            # The policy of §59 that covered a step (M13.12, decision 9): read by the route from the
            # grant of the step's result, never composed here.
            pages.fragment(HERE, "pair", key="Coperto dalla policy", value=str(one.policy)[:8])
            for one in detail.steps
            if one.policy is not None
        ),
    ]
    return pages.page(
        HERE,
        "task",
        sheets=WHERE,
        nav=the_nav(),
        goal=_title(detail.goal, detail.id, identity, detail.max_privacy),
        pairs=pages.joined(pairs),
        steps=_steps(detail.steps, identity, detail.max_privacy),
        results=_results(results, seen),
        stop=pages.fragment(HERE, "stop", id=detail.id)
        if detail.state in LIVE_STATES
        else pages.Markup(""),
        ceiling=the_ceiling(identity),
    )


def _end_pairs(detail: TaskDetail, seen: bool) -> list[pages.Markup]:
    """«Perché» and, for a no, «Ha risposto» (M13.1e, ADR 0059): whole from this machine, and from
    away for a task the ceiling lets through; otherwise only words of ELA — the operation, the
    code, the role (decision 2 of the review)."""
    if detail.end is None:
        return []
    pairs = [pages.fragment(HERE, "pair", key="Perché", value=end_said(detail.end, seen))]
    who = answered_said(detail.end.answered_by, seen)
    if who is not None:
        pairs.append(pages.fragment(HERE, "pair", key="Ha risposto", value=who))
    return pairs


def _results(produced: tuple[ExecutionResultOut, ...], seen: bool) -> pages.Markup:
    """That a result **exists**, and where it is read — never the content itself (dec. K.2).

    A summary that ended at «completato» would let somebody believe the task produced nothing.
    The content has its own route and its own rule (29), and a view for it belongs to the
    milestone that needs one.
    """
    rows = pages.joined(
        pages.fragment(
            HERE,
            "result",
            what=one.capability_id,
            outcome=one.status.value,
            detail="—" if one.duration_ms is None else f"{one.duration_ms} ms",
        )
        for one in produced
    )
    return pages.fragment(
        HERE,
        "results",
        rows=rows if produced else pages.fragment(HERE, "notice", text=NO_RESULTS),
        where=RESULTS_ARE_ELSEWHERE if seen else STAYS_ON_THE_MAC,
    )


@router.get("/cancel")
async def confirm(ela: ElaDep, identity: IdentityDep, id: Annotated[UUID, Query()]) -> Response:
    """The second page of stopping a task: without JavaScript, a confirmation is a page."""
    found = await _live(ela, identity, id)
    return pages.page(
        HERE,
        "cancel",
        sheets=WHERE,
        nav=the_nav(),
        what=_title(found.goal, found.id, identity, found.max_privacy),
        state=found.state.value,
        id=found.id,
    )


@router.post("/cancel")
async def cancel(
    request: Request, ela: ElaDep, identity: IdentityDep, running: RunningDep
) -> Response:
    """The form of the confirmation page: the task stops, signed by the Command Center.

    Stopping does not ask to see: it works for a task whose content stays on the Mac too, because
    what is being asked for is less and not more.
    """
    fields = form(await request.body())
    found = await _live(ela, identity, UUID(fields.get("id", "")))
    await cancel_task(found.id, CancelIn(reason=STOPPED), ela, identity, running)
    return RedirectResponse(f"/console/task?id={found.id}", status_code=303)


async def _live(ela: ElaDep, identity: Identity, id: UUID) -> TaskDetail:
    """The task with this id, if it can still be stopped; otherwise nothing.

    Read through the route (rule 55): a page must not offer what ELA would refuse (§33).
    """
    found = await task_there(ela, identity, id)
    if found.state not in LIVE_STATES:
        raise NotFoundError("task", str(id))
    return found


# ----------------------------------------------------------------------------------------
# The policies of §59 (M13.12, ADR 0062): the fifth view
# ----------------------------------------------------------------------------------------

NO_POLICIES: Final = (
    "Nessuna policy viva: ogni azione MEDIUM o HIGH ti chiede il sì, una volta per volta."
)
NO_ENDED: Final = "Nessuna policy finita negli ultimi trenta giorni."
SITES_STAY: Final = (
    "I siti e le cartelle di una policy restano sul Mac: crearne una si fa da lì. Revocarla si fa "
    "anche da qui."
)
"""Decision 18 of the review: a policy has no task, so no level — its sites, its folders and the
targets of its actions are ``LOCAL_ONLY`` content, and a console under a narrower ceiling neither
shows them nor creates. It revokes: that takes away, it does not widen."""


class PolicyOutOfReachError(ApiError):
    """A creation from a console whose ceiling cannot show the sites a policy names (decision
    18): the preview is a question, and a surface that cannot show all of it does not create
    (ADR 0045 §11)."""

    def __init__(self) -> None:
        super().__init__(SITES_STAY)


def _sites_seen(identity: Identity) -> bool:
    """Whether this console may see the sites of a policy: ``LOCAL_ONLY`` content (decision 18)."""
    return may_see(identity, PrivacyLevel.LOCAL_ONLY)


@router.get("/policies")
async def policies(ela: ElaDep, identity: IdentityDep) -> Response:
    """The live policies, with «Revoca» for each, and the form of a new one — derived from the
    catalogue and the declaration, read through the route (rule 55)."""
    listed = await policies_of(ela, everything=False)
    ended = await ended_of(ela)
    seen = _sites_seen(identity)
    live = listed.policies
    rows = (
        pages.joined(_policy(one, seen) for one in live)
        if live
        else pages.fragment(HERE, "notice", text=NO_POLICIES)
    )
    finished = (
        pages.joined(_policy(one, seen) for one in ended)
        if ended
        else pages.fragment(HERE, "notice", text=NO_ENDED)
    )
    forms = (
        pages.joined(_policy_form(terms) for terms in listed.admitting)
        if seen
        else pages.fragment(HERE, "notice", text=SITES_STAY)
    )
    return pages.page(
        HERE,
        "policies",
        sheets=WHERE,
        nav=the_nav(),
        rows=rows,
        ended=finished,
        forms=forms,
        ceiling=the_ceiling(identity),
    )


ENDED: Final[Mapping[str, str]] = {
    PolicyState.REVOKED.value: "revocata",
    PolicyState.EXPIRED.value: "scaduta",
    PolicyState.EXHAUSTED.value: "ha finito gli usi",
}
"""How the console says a policy ended (M13.14, ADR 0068; answer 30 of the review)."""


def _uses(one: PolicyOut) -> str:
    """«3 di 10, 7 rimasti», «1 di 2, 1 rimasto», or «3, senza limite di usi» (M13.14, ADR 0068;
    the plural decided by :func:`~ela.domain.amount`, M13.15)."""
    if one.max_uses is None:
        return f"{one.uses}, senza limite di usi"
    left = 0 if one.remaining is None else one.remaining
    return f"{one.uses} di {one.max_uses}, {amount(left, 'rimasto', 'rimasti')}"


def _expires(moment: datetime) -> str:
    """When a policy ends, with the date beside the time (M13.15, ADR 0071; answer 47): a policy
    lives from one day to ninety, and the time alone does not say which day."""
    local = moment.astimezone()
    return f"il {local:%Y-%m-%d} alle {local:%H:%M}"


def _shown_scope(scope: tuple[str, ...], resolved: tuple[str | None, ...] | None) -> str:
    """Each entry as written, and beside it the place as the Core's disk named it, whole — in the
    visible borders of :func:`~ela.domain.listed`, since a folder may hold any character."""
    if resolved is None:
        return listed(list(scope))
    return listed(
        [
            entry if place is None else f"{entry} = {place}"
            for entry, place in zip(scope, resolved, strict=True)
        ]
    )


def _actions(one: PolicyOut, seen: bool) -> str:
    """Its last actions, the most recent first: when, the task, how it ended, and the targets —
    ``LOCAL_ONLY`` content, kept silent under a narrower ceiling, which says so."""
    if not one.recent:
        return "nessuna"
    return "; ".join(
        f"{when(action.at)}, task {action.task or '—'}, {action.status}"
        + (
            f", {listed([str(target) for target in action.targets])}"
            if seen and action.targets
            else ("" if seen else ", i bersagli restano sul Mac")
        )
        for action in one.recent
    )


def _policy(one: PolicyOut, seen: bool) -> pages.Markup:
    """One policy: its level, what it does without asking and where what it moves goes (M13.15,
    proposal 11), what it covers, until when, its uses and its last actions, who created it — and
    «Revoca» while it is live."""
    who = one.created_by.name or one.created_by.identity
    live = one.state == PolicyState.LIVE.value
    pairs = [
        *([] if live else [pages.fragment(HERE, "pair", key="Stato", value=ENDED[one.state])]),
        pages.fragment(HERE, "pair", key="Livello", value=one.risk),
        pages.fragment(HERE, "pair", key="Che cosa fa senza chiederti", value=one.does or "—"),
        pages.fragment(HERE, "pair", key="Dove va", value=one.goes or "—"),
        pages.fragment(
            HERE,
            "pair",
            key="Ambito",
            value=_shown_scope(one.scope, one.resolved) if seen else "resta sul Mac",
        ),
        *(
            []
            if one.by_value is None
            else [
                pages.fragment(
                    HERE,
                    "pair",
                    key=VALUES_KEY.get(one.by_value, one.by_value),
                    value=(
                        ("—" if one.values is None else listed(list(one.values)))
                        if seen
                        else "restano sul Mac"
                    ),
                )
            ]
        ),
        pages.fragment(
            HERE,
            "pair",
            key="Tetti per sessione",
            value=", ".join(f"{name}={value}" for name, value in one.limits.items()),
        ),
        pages.fragment(HERE, "pair", key="Modello", value=one.model or "—"),
        pages.fragment(HERE, "pair", key="Usi", value=_uses(one)),
        pages.fragment(HERE, "pair", key="Scade", value=_expires(one.expires_at)),
        pages.fragment(HERE, "pair", key="Ultime azioni", value=_actions(one, seen)),
        pages.fragment(
            HERE,
            "pair",
            key="Creata da",
            value=f"{who} ({one.created_by.role or '—'}), {when(one.created_at)}",
        ),
    ]
    return pages.fragment(
        HERE,
        "policy",
        capability=one.capability,
        short=one.short,
        pairs=pages.joined(pairs),
        revoke=pages.fragment(HERE, "policy-revoke", id=one.id) if live else pages.joined([]),
    )


def _policy_form(terms: TermsOut) -> pages.Markup:
    """The form of a new policy of one capability: its sites, one field per declared limit with
    the bounds of its schema, and the days with no value set (decision 3d)."""
    return pages.fragment(
        HERE,
        "policy-form",
        capability=terms.capability,
        description=terms.description,
        words=terms.risk if terms.does is None else f"{terms.risk}: {terms.does}",
        sites=pages.joined(pages.fragment(HERE, "policy-site", site=one) for one in terms.scope),
        values=_values_of(terms),
        limits=pages.joined(
            pages.fragment(
                HERE,
                "policy-limit",
                name=limit.name,
                bounds=_bounds(limit),
            )
            for limit in terms.limits
        ),
        days_min=terms.days_min,
        days_max=terms.days_max,
    )


VALUES_KEY: Final[Mapping[str, str]] = {"site": "Siti", "entry": "Voci del vault"}
"""How the console names the second dimension of a policy (M13.15, ADR 0071), by the argument."""


def _values_of(terms: TermsOut) -> pages.Markup:
    """The second dimension of the form (M13.15, ADR 0071): the declared sites to tick, for a file
    from the browser; for a login a field where you write the id of an entry, read in the vault's
    own app — ELA lists no entry for anybody. Nothing for a capability that names nothing by
    value."""
    if terms.by_value is None:
        return pages.joined([])
    if terms.choices:
        return pages.fragment(
            HERE,
            "policy-values",
            by_value=terms.by_value,
            key=VALUES_KEY.get(terms.by_value, terms.by_value),
            choices=pages.joined(
                pages.fragment(HERE, "policy-value", value=one) for one in terms.choices
            ),
        )
    return pages.fragment(
        HERE,
        "policy-entry",
        by_value=terms.by_value,
        capability=terms.capability,
    )


def _bounds(limit: LimitOut) -> str:
    """What a limit's field takes: an integer with its range — the catalogue refuses an integer
    limit without one (decision 25) —, or the amount of money, the other type a limit may have."""
    if limit.type == "integer":
        return f"un intero da {limit.minimum} a {limit.maximum}"
    return "una cifra in dollari, con il punto: 1.10"


def _request_of(body: bytes) -> dict[str, object]:
    """The form of a policy: the sites ticked — a key repeated —, a field per limit, the days."""
    pairs = parse_qsl(body.decode("utf-8", "replace"))
    fields = dict(pairs)
    by_value = fields.get("by_value", "")
    values = [value for key, value in pairs if key == "value" and value]
    return {
        "capability": fields.get("capability", ""),
        "scope": [value for key, value in pairs if key == "scope"],
        "values": {by_value: values} if by_value else {},
        "limits": {
            key.removeprefix("limit-"): value for key, value in pairs if key.startswith("limit-")
        },
        "days": fields.get("days", ""),
        "uses": _number(fields.get("uses", "")),
        "model": fields.get("model", ""),
    }


def _number(written: str) -> object:
    """The uses as the form writes them: empty is ``None`` — no limit —, a whole number its
    integer, and anything else the text itself, which the schema refuses."""
    stripped = written.strip()
    if not stripped:
        return None
    return int(stripped) if stripped.lstrip("-").isdigit() else stripped


@router.post("/policies/preview")
async def policy_preview(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The preview: what the creation would approve, and «Crea» — only where the sites are seen."""
    if not _sites_seen(identity):
        raise PolicyOutOfReachError
    asked = _request_of(await request.body())
    body = PolicyIn.model_validate({key: value for key, value in asked.items() if key != "model"})
    shown = await preview_of(body, ela, identity)
    return pages.page(
        HERE,
        "policy-preview",
        sheets=WHERE,
        nav=the_nav(),
        capability=shown.capability,
        description=shown.description,
        pairs=_preview_pairs(shown),
        never=pages.joined(pages.fragment(HERE, "why", text=line) for line in shown.never),
        create=pages.fragment(HERE, "policy-create", hidden=_hidden(body, shown)),
        ceiling=the_ceiling(identity),
    )


def _preview_pairs(shown: PreviewOut) -> pages.Markup:
    """The preview, in the order of ADR 0068 §9 (M13.15, answer 47): the level, what it does, where
    it goes, the scope with each folder whole, the values of the second dimension and the product,
    the limits, the uses, and the end with its date."""
    return pages.joined(
        [
            pages.fragment(HERE, "pair", key="Livello", value=shown.risk),
            pages.fragment(
                HERE, "pair", key="Che cosa fa senza chiederti", value=shown.does or "—"
            ),
            pages.fragment(HERE, "pair", key="Dove va", value=shown.goes or "—"),
            pages.fragment(
                HERE, "pair", key="Ambito", value=_shown_scope(shown.scope, shown.resolved)
            ),
            *(
                []
                if shown.by_value is None
                else [
                    pages.fragment(
                        HERE,
                        "pair",
                        key=VALUES_KEY.get(shown.by_value, shown.by_value),
                        value=listed(list(shown.values)),
                    ),
                    pages.fragment(HERE, "pair", key="Insieme", value=shown.together),
                ]
            ),
            pages.fragment(
                HERE,
                "pair",
                key="Tetti per sessione",
                value=", ".join(f"{name}={value}" for name, value in shown.limits.items()),
            ),
            pages.fragment(HERE, "pair", key="Usi", value=shown.uses),
            pages.fragment(
                HERE,
                "pair",
                key="Scade",
                value=f"fra {amount(shown.days, 'giorno', 'giorni')}, {_expires(shown.expires_at)}",
            ),
            pages.fragment(HERE, "pair", key="Dove gira", value=shown.on_the_core or "—"),
            pages.fragment(HERE, "pair", key="Modello", value=shown.model or "—"),
            pages.fragment(HERE, "pair", key="Che cosa esce", value=shown.sends or "—"),
            pages.fragment(HERE, "pair", key="Una chiamata", value=shown.one_call or "—"),
            pages.fragment(HERE, "pair", key="Il costo", value=shown.cost or "—"),
        ]
    )


def _hidden(body: PolicyIn, shown: PreviewOut) -> pages.Markup:
    """What «Crea» sends back: what the preview showed, with the model it named."""
    fields = [
        ("capability", body.capability),
        *(("scope", one) for one in body.scope),
        *((f"limit-{name}", value) for name, value in body.limits.items()),
        # The second dimension, back to the same console: for a login the ids of the entries —
        # the field of the creation (decision 10, answer 45), in a page nobody keeps (no-store).
        *(("by_value", name) for name in body.values),
        *(("value", one) for values in body.values.values() for one in values),
        ("days", str(body.days)),
        *((("uses", str(body.uses)),) if body.uses is not None else ()),
        ("model", shown.model or ""),
    ]
    return pages.joined(
        pages.fragment(HERE, "policy-hidden", name=name, value=value) for name, value in fields
    )


@router.post("/policies")
async def policy_create(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The creation, through the route's function — and the list again."""
    if not _sites_seen(identity):
        raise PolicyOutOfReachError
    await created(PolicyConfirmIn.model_validate(_request_of(await request.body())), ela, identity)
    return RedirectResponse("/console/policies", status_code=303)


@router.post("/policies/revoke")
async def policy_revoke(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The revocation, under any ceiling: it takes away, it does not widen (decision 18)."""
    fields = form(await request.body())
    await revoked_policy(UUID(fields.get("id", "")), ela, identity)
    return RedirectResponse("/console/policies", status_code=303)


# ----------------------------------------------------------------------------------------
# ELA's browser with the user's accounts, and the vault (M13.9, ADR 0063 §10): the sixth view
# ----------------------------------------------------------------------------------------

FROM_THE_MAC: Final = (
    "La finestra e il suo interruttore si usano dal Mac: è lì che si aprono. Chiudere il vault "
    "si fa anche da qui."
)
"""What changes something on the Mac's screen is done at the Mac (decision 12): a console under
a narrower ceiling reads the states and closes the vault — that takes away, it does not widen."""
NOT_READ: Final = "non letto"
"""A fact of the folder where the folder could not be read: not «no», and not «nessuna»."""
A_HAND_MAY_BE_ON: Final = frozenset({PROFILE_WINDOW, PROFILE_PROCESS})
"""The holders the view offers to end: the browser where the user signs in by hand. A step of
ELA's ends with its task."""
ONLY_ONE_IS_ELA_S: Final = (
    "La cartella contiene più di un profilo del browser: ELA ne prepara e ne usa uno solo, e "
    "conta le password salvate in tutti."
)
WITH_A_WINDOW: Final = "con finestra"
WITHOUT_A_WINDOW: Final = "senza finestra"
A_LOGIN: Final = {
    True: "con finestra, qualunque cosa dica l'interruttore",
    False: (
        "con finestra — ed ELA non ha potuto dire di poterne aprire una adesso: un login non "
        "partirebbe"
    ),
    None: f"con finestra — se una si possa aprire: {NOT_READ}",
}
"""What the view says of a login, beside the switch (decision 150 of the review of 2026-10-13):
the view said «senza finestra» while a login would have one. The fact is ``GET /browser``'s
``login_window``, and the row does not move with the switch."""


class BrowserOutOfReachError(ApiError):
    """The window, or its switch, asked from a console that is not at the Mac."""

    def __init__(self) -> None:
        super().__init__(FROM_THE_MAC)


def _at_the_mac(identity: Identity) -> bool:
    """Whether this console is where the browser's window opens: the ceiling of a console whose
    two ends of the socket are loopback — the middleware's fact, not looked at again here."""
    return may_see(identity, PrivacyLevel.LOCAL_ONLY)


@router.get("/browser")
async def browser_view(ela: ElaDep, identity: IdentityDep) -> Response:
    """What the profile and the vault are, as their routes say them (rule 55), and the forms of
    what this console may do. **It never opens the vault**: a key is not pasted into a page."""
    profile, vault = await browser_of(ela), await vault_of(ela)
    here = _at_the_mac(identity)
    return pages.page(
        HERE,
        "browser",
        sheets=WHERE,
        nav=the_nav(),
        profile=_profile_pairs(profile),
        said=_said(profile.message, here),
        window=_window_form(profile) if here else pages.fragment(HERE, "notice", text=FROM_THE_MAC),
        open=_open_form(profile) if here and profile.state == FREE else pages.joined(()),
        close=(
            pages.fragment(HERE, "browser-close")
            if here and profile.state in A_HAND_MAY_BE_ON
            else pages.joined(())
        ),
        several=(
            pages.fragment(HERE, "notice", text=ONLY_ONE_IS_ELA_S)
            if _several(profile)
            else pages.joined(())
        ),
        vault=_vault_pairs(vault),
        told=pages.joined(
            _said(told, here) for told in (vault.message, vault.opens_with or "") if told
        ),
        lock=(
            pages.fragment(HERE, "vault-lock")
            if vault.state == VAULT_UNLOCKED
            else pages.joined(())
        ),
        ceiling=the_ceiling(identity),
    )


def _said(sentence: str, here: bool) -> pages.Markup:
    """A sentence of the tools or of the vault — it may name a folder or a program of the Mac's,
    so it is the Mac's: shown there, and nowhere else."""
    if not (here and sentence):
        return pages.joined(())
    return pages.fragment(HERE, "notice", text=visible(sentence, lines=False))


def _several(profile: BrowserOut) -> bool:
    """Whether the folder holds more than the one profile ELA prepares and uses: one is the
    browser's own first, and nothing to be told."""
    return profile.profiles is not None and profile.profiles > 1


def _profile_pairs(profile: BrowserOut) -> pages.Markup:
    linked = NOT_READ if profile.linked is None else ("sì" if profile.linked else "no")
    saved = NOT_READ if profile.saved is None else str(profile.saved)
    pairs = [
        pages.fragment(HERE, "pair", key="Stato", value=profile.state),
        pages.fragment(
            HERE,
            "pair",
            key="Finestra",
            value=WITH_A_WINDOW if profile.window else WITHOUT_A_WINDOW,
        ),
        pages.fragment(HERE, "pair", key="Un login", value=A_LOGIN[profile.login_window]),
        pages.fragment(HERE, "pair", key="Collegato a un account", value=linked),
        pages.fragment(HERE, "pair", key="Password salvate", value=saved),
    ]
    if _several(profile):
        pairs.append(
            pages.fragment(HERE, "pair", key="Profili nella cartella", value=str(profile.profiles))
        )
    # The pages tasks keep between two of their steps (M13.10, ADR 0065 §3): which task, on which
    # browser, until when, and the command that ends it.
    pairs.extend(
        pages.fragment(HERE, "pair", key="Una pagina aspetta", value=_waiting(one))
        for one in profile.waiting
    )
    return pages.joined(pairs)


def _waiting(page: WaitingPageOut) -> str:
    """One page a task keeps — and, since S4 (M13.11, ADR 0082), on which node."""
    which = "con i tuoi account" if page.profile else "vuoto"
    until = "la fine del task" if page.until is None else page.until.isoformat(timespec="minutes")
    where = "" if page.machine is None else f" di {page.machine}"
    return f"il task {page.task}, sul browser {which}{where}, fino a {until} — {page.stop}"


def _page(page: TaskPageOut) -> str:
    """Where the page of the task is and until when, or that a step uses it (M13.11, S4; point
    13): the words of ``ela task show``, in the console's language."""
    where = "il Core" if page.machine is None else page.machine
    if page.in_use:
        return f"in uso su {where}"
    until = "la fine del task" if page.until is None else page.until.isoformat(timespec="minutes")
    return f"tenuta su {where}, fino a {until}"


def _window_form(profile: BrowserOut) -> pages.Markup:
    """The switch, as one button that says what pressing it does."""
    if profile.window:
        return pages.fragment(HERE, "browser-window", shown="0", label="Nascondi la finestra")
    return pages.fragment(HERE, "browser-window", shown="1", label="Mostra la finestra")


def _open_form(profile: BrowserOut) -> pages.Markup:
    """The window where the user signs in by hand: on no site, or on a declared one."""
    return pages.fragment(
        HERE,
        "browser-open",
        sites=pages.joined(
            pages.fragment(HERE, "browser-site", site=site) for site in profile.sites
        ),
    )


def _vault_pairs(vault: VaultOut) -> pages.Markup:
    pairs = [pages.fragment(HERE, "pair", key="Stato", value=vault.state)]
    if vault.forgets_at is not None:
        pairs.append(
            pages.fragment(
                HERE, "pair", key="Dimentica la chiave", value=f"alle {when(vault.forgets_at)}"
            )
        )
    return pages.joined(pairs)


@router.post("/browser/window")
async def browser_window(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Turn the switch, from the Mac — and the view again."""
    if not _at_the_mac(identity):
        raise BrowserOutOfReachError
    asked = form(await request.body()).get("shown")
    if asked not in SWITCH:
        raise ValueError("the form of the window says shown=1 or shown=0")
    window_turned(ela, SWITCH[asked])
    return RedirectResponse("/console/browser", status_code=303)


@router.post("/browser/open")
async def browser_open(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Open the window where the user signs in by hand, from the Mac — and the view again. The
    form names its site, the empty one for none: a ``POST`` that names nothing asks nothing."""
    if not _at_the_mac(identity):
        raise BrowserOutOfReachError
    # The blank value is the answer «no site», so it is kept: :func:`form` drops it, as the
    # standard parser does unless told.
    body = (await request.body()).decode("utf-8", "replace")
    site = dict(parse_qsl(body, keep_blank_values=True)).get("site")
    if site is None:
        raise ValueError("the form of the window names its site, or the empty one")
    await window_opened(ela, identity, site or None)
    return RedirectResponse("/console/browser", status_code=303)


@router.post("/browser/close")
async def browser_close(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """End the browser where the user signs in by hand, from the Mac — and the view again. A
    window a hand may be typing in is not ended from anywhere else (decision 12)."""
    if not _at_the_mac(identity):
        raise BrowserOutOfReachError
    if form(await request.body()).get("browser") != "close":
        raise ValueError("the form of the browser says browser=close")
    await window_shut(ela, identity)
    return RedirectResponse("/console/browser", status_code=303)


@router.post("/browser/lock")
async def browser_lock(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """Close the vault, under any ceiling: it takes away, it does not widen."""
    if form(await request.body()).get("vault") != "lock":
        raise ValueError("the form of the vault says vault=lock")
    await vault_locked(ela, identity)
    return RedirectResponse("/console/browser", status_code=303)


SWITCH: Final = {"1": True, "0": False}
"""What the form of the switch may say."""


# ----------------------------------------------------------------------------------------
# Enrolment, and the two sheets
# ----------------------------------------------------------------------------------------


@router.post("/enroll")
async def enrol(request: Request, ela: ElaDep, identity: IdentityDep) -> Response:
    """The browser presents the code the user pasted, and leaves with its credential.

    The same function the nodes' route spends a code with, asked for the third role: what differs
    is the answer. A node's secret comes back in a body, once; a browser's goes into a
    ``Set-Cookie`` and is never spoken again.

    **No declared system is refused, ``IOS`` included** (dec. 14 of the review). The declared
    system governs nothing in a console — not the routes, not the ceiling, not the pages — and the
    cookie works in any browser: refusing ``IOS`` would not have kept a phone out, it would only
    have kept it from *saying so*, leaving a row that reads ``MACOS`` where a phone is. That a
    phone does not see local content is dec. J's business, and dec. J looks at the socket and not
    at the declaration. A refusal that cannot reach what it names makes the registry less true,
    not safer.
    """
    assert identity.code is not None  # the middleware lets only a code through here
    fields = form(await request.body())
    try:
        declared = DeclarationIn(
            name=fields.get("name", "").strip(),
            os=OperatingSystem(fields.get("os", "").strip()),
        )
    except ValueError:
        return _again(A_CONSOLE, status=422)
    try:
        born = await enrolled(ela, code=identity.code, role=DeviceRole.CONSOLE, declared=declared)
    except NotFoundError:
        note(request, Anonymous.UNKNOWN_CODE)
        return _again(NO_SUCH_CODE)
    except EnrollmentExpiredError:
        note(request, Anonymous.EXPIRED_CODE)
        return _again(TOO_LATE)
    except EnrollmentConsumedError:
        return _again(ALREADY_SPENT)
    except EnrollmentRoleError:
        return _again(ANOTHER_ROLE, status=422)
    return welcome(CONSOLE_SURFACE, born.device.id, born.secret)


def _again(message: str, *, status: int = 401) -> Response:
    """The enrolment page, with the one sentence that says what happened."""
    return pages.page(HERE, "enrol", sheets=pages.INSIDE, status=status, message=message)


@router.get("/tokens.css")
async def tokens_css() -> Response:
    """The design system's tokens, read from ``apps/`` (ADR 0042), behind the identity like
    everything else: a sheet served to nobody would be the first anonymous route of ELA."""
    return pages.stylesheet("tokens.css")


@router.get("/components.css")
async def components_css() -> Response:
    """The design system's components, on the same terms as :func:`tokens_css`."""
    return pages.stylesheet("components.css")
