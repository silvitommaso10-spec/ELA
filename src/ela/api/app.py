"""The ELA application: the routes, the token, and the one shape every failure takes.

``create_app`` takes an :class:`~ela.composition.Ela` that somebody else built — this package
never composes anything (architecture rule 27) — and serves it.

The **schema** is served, at ``/openapi.json``, and the token guards it like every other path:
the objection to publishing it was that an unauthenticated schema tells whoever scans the port
what the API looks like, and behind the middleware there is no such reader. What a caller finds
there is not decoration — it is where ``POST /tasks/{task_id}/plan`` says that its own shape is
temporary and unversioned (review of M8.1). The **HTML pages** stay off: a browser cannot send
an ``Authorization`` header, so ``/docs`` behind a token would answer 401 and nothing else.
"""

from __future__ import annotations

import asyncio
from collections import (
    Counter,
)
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from importlib.metadata import version

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ela.api import (
    approvals,
    audit,
    browser,
    companion,
    companion_memory,
    companion_projects,
    console,
    console_memory,
    console_projects,
    context,
    devices,
    memory,
    nodes,
    pages,
    perception,
    policies,
    projects,
    questions,
    results,
    sessions,
    spend,
    system,
    tasks,
    vault,
    voice,
)
from ela.api.errors import (
    DatabaseUnavailableError,
    RevisionRequiredError,
    TaskAlreadyRunningError,
)
from ela.api.policies import (
    PolicyNotLiveError,
    PolicyPreviewChangedError,
    PolicyWouldNotStartError,
)
from ela.api.problems import problem
from ela.api.security import SURFACES, identity_middleware, surface_of
from ela.audit.chain import AuditChainError
from ela.composition import Ela
from ela.devices import (
    LocalDeviceNotRevocableError,
)
from ela.executive import (
    AssignmentAtCapError,
    AssignmentVoidError,
    DeliveryConflictError,
    ExecutorError,
    RunnerError,
    WorkNotYoursError,
)
from ela.memory import MemoryRefused
from ela.permissions import PolicyRefusedError
from ela.ports import (
    AlreadyExistsError,
    ApprovalNotAnswerableError,
    AssignmentExpiredError,
    AssignmentNotUsableError,
    AuthorizationAlreadyRevokedError,
    EnrollmentRoleError,
    IdentityConflictError,
    NotFoundError,
    ProjectUnreadableError,
    QuestionAlreadyAnsweredError,
    QuestionWaitsNoMoreError,
    WireCode,
)
from ela.tasks.engine import RecoverySummary
from ela.tasks.errors import GraphError, TaskError

__all__ = ["FAILURES", "Failure", "create_app", "lifespan"]


NOT_YOUR_WORK = "that assignment is not work this node holds"
"""The one sentence for every way work is not a node's (ADR 0038 §12).

Whatever the reason — never minted, another node's, no longer taken — the answer is this, so that
nothing about the work of other nodes can be read off the difference.
"""


@dataclass(frozen=True, slots=True)
class Failure:
    """One exception, the status it becomes and the code the caller branches on."""

    exception: type[Exception]
    status: int
    code: WireCode
    """A member of the vocabulary of the wire, never a string written here (M12.4): the same member
    a node branches on, so the two sides cannot spell a code two ways."""
    message: str | None = None
    """What to say instead of the exception's own words, when the caller must learn nothing from it.

    Only the refusals of the way of the work use it (M12.2, ADR 0038 §12): unknown work, another
    node's and work no longer taken share a status **and a sentence**, because a node that could
    tell them apart could map the assignments of the others.
    """


FAILURES: tuple[Failure, ...] = (
    Failure(NotFoundError, 404, WireCode.NOT_FOUND),
    Failure(AlreadyExistsError, 409, WireCode.ALREADY_EXISTS),
    Failure(ApprovalNotAnswerableError, 409, WireCode.NOT_ANSWERABLE),
    Failure(QuestionAlreadyAnsweredError, 409, WireCode.NOT_ANSWERABLE),
    Failure(QuestionWaitsNoMoreError, 409, WireCode.NOT_ANSWERABLE),
    Failure(AuditChainError, 409, WireCode.TAMPERED),
    Failure(EnrollmentRoleError, 422, WireCode.INVALID),
    Failure(GraphError, 422, WireCode.INVALID),
    Failure(TaskError, 409, WireCode.CONFLICT),
    Failure(ExecutorError, 409, WireCode.CONFLICT),
    Failure(RunnerError, 409, WireCode.CONFLICT),
    Failure(TaskAlreadyRunningError, 409, WireCode.ALREADY_RUNNING),
    Failure(AssignmentExpiredError, 410, WireCode.ASSIGNMENT_EXPIRED),
    Failure(AssignmentVoidError, 410, WireCode.ASSIGNMENT_VOID),
    Failure(AssignmentNotUsableError, 404, WireCode.NOT_ASSIGNED, NOT_YOUR_WORK),
    Failure(WorkNotYoursError, 404, WireCode.NOT_ASSIGNED, NOT_YOUR_WORK),
    Failure(AssignmentAtCapError, 409, WireCode.ASSIGNMENT_AT_CAP),
    Failure(DeliveryConflictError, 409, WireCode.DELIVERY_CONFLICT),
    Failure(IdentityConflictError, 412, WireCode.IDENTITY_CONFLICT),
    Failure(LocalDeviceNotRevocableError, 409, WireCode.NOT_REVOCABLE),
    Failure(RevisionRequiredError, 428, WireCode.REVISION_REQUIRED),
    Failure(DatabaseUnavailableError, 503, WireCode.DATABASE_UNAVAILABLE),
    Failure(PolicyRefusedError, 422, WireCode.POLICY_REFUSED),
    Failure(PolicyWouldNotStartError, 422, WireCode.POLICY_WOULD_NOT_START),
    Failure(PolicyPreviewChangedError, 409, WireCode.POLICY_PREVIEW_CHANGED),
    Failure(PolicyNotLiveError, 409, WireCode.POLICY_NOT_LIVE),
    Failure(AuthorizationAlreadyRevokedError, 409, WireCode.POLICY_NOT_LIVE),
    Failure(console.PolicyOutOfReachError, 409, WireCode.NOT_ANSWERABLE),
    Failure(console.BrowserOutOfReachError, 409, WireCode.NOT_ANSWERABLE),
    Failure(console_projects.ProjectOutOfReachError, 409, WireCode.NOT_ANSWERABLE),
    Failure(vault.VaultRefusedError, 409, WireCode.VAULT_REFUSED),
    Failure(vault.VaultKeyNotLocalError, 403, WireCode.VAULT_REFUSED),
    Failure(browser.BrowserRefusedError, 409, WireCode.BROWSER_REFUSED),
    Failure(projects.ProjectRefusedError, 409, WireCode.PROJECT_REFUSED),
    Failure(ProjectUnreadableError, 409, WireCode.PROJECT_REFUSED),
    Failure(MemoryRefused, 409, WireCode.MEMORY_REFUSED),
    Failure(memory.MemoryNotLocalError, 403, WireCode.MEMORY_REFUSED),
    Failure(RequestValidationError, 422, WireCode.INVALID),
    Failure(ValueError, 422, WireCode.INVALID),
)
"""The table of ADR 0023 §10, read from the most specific entry to the least.

Which handler runs is decided by walking the exception's own ancestry, so the most derived class
in this table wins whatever order it is written in: a ``NotFoundError`` is not a conflict, and a
pydantic ``ValidationError`` — a ``ValueError`` — is a malformed request rather than a bug. The
order is for whoever reads the table.

``GraphError`` is listed above its own base ``TaskError`` for a reason that is not tidiness: a
``TaskError`` says the task is not in a state where this can happen (409), while a ``GraphError``
says the plan that arrived cannot be a graph at all (422) — the caller has to change *what* they
sent, not *when*. The base stays in the table because ``IllegalTransitionError`` lives in
``ela.tasks.state_machine``, which this package may not import (contract 7) and does not need to.

``EnrollmentRoleError`` is the one refusal of an enrolment code that is **not** the same ``401`` as
a credential nobody knows (M12.5 dec. C.5): whoever presents a code that exists, on the route of the
other role, already holds it — there is nothing to hide from them — and what they need to be told is
the one thing they can act on. Unknown, expired and already spent keep the answers of ADR 0037 §13.

``AssignmentRefusedError`` is deliberately **absent** (M12.2, ADR 0038 §11; M4.3b, ADR 0090 §4). It
is raised inside the walk — after the Guardian and the ``consume``, by ``Assignments.assign`` —, and
one request produces it: a ``run`` whose yes ends between the spend of the yes and the offer to a
node, a stretch no caller can aim at. The answer is then a 500 with nothing done, and the next
``run`` asks again: an edge ADR 0090 declares, and not a row. Its refusals are proved where they
are decided, in ``tests/executive/test_assignments.py``, and this one in
``tests/executive/test_a_yes_that_expires.py``.
"""


def _message(failed: Exception) -> str:
    """What to tell the caller, without echoing back what they sent (§57).

    A pydantic failure carries the input it refused; only the location and the reason are
    quoted, so an error page never becomes a copy of the user's content.
    """
    errors = getattr(failed, "errors", None)
    if callable(errors):
        return "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in errors()
        )
    return str(failed)


def _handler(failure: Failure) -> Callable[[Request, Exception], Awaitable[Response]]:
    """The one answer a failure becomes — JSON, or **a page** under a surface's prefix.

    Dec. D: the handlers answer JSON, and in a browser raw JSON is what the user would see. Under
    ``/companion/`` the same failure, with the same status and the same sentence, is composed by
    the same composer that puts the ``Content-Security-Policy`` on every other page — so an error
    is a page of ELA and not a hole in it. One place, so no route has to remember.
    """

    async def handle(request: Request, failed: Exception) -> Response:
        said = failure.message if failure.message is not None else _message(failed)
        ground = surface_of(request.url.path)
        if ground is not None:
            # The sheets inside, whoever asked (M17.2c dec. 9): under the prefix of an enrolment
            # route the identity is a code and the browser has no cookie, and the linked sheets
            # would answer it the enrolment form.
            return pages.page(
                ground.templates,
                "refused",
                sheets=pages.INSIDE,
                status=failure.status,
                title=failure.code.value,
                text=said,
            )
        # The third key of the cap's ``409`` (M13.11, ADR 0080): read off the one exception that
        # carries it, and a boolean or nothing.
        stopped = failed.stopped if isinstance(failed, AssignmentAtCapError) else None
        return JSONResponse(
            status_code=failure.status, content=problem(failure.code, said, stopped=stopped)
        )

    return handle


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """What a start-up does: close what a crash left open, and look at the machine once.

    ``recover()`` runs once, here, and not periodically: calling it on a schedule is the Proactive
    Core's (§34). It **writes** — an EXECUTING task silent for longer than
    ``ELA_TASK_ORPHAN_AFTER_SECONDS`` is failed as an orphan — so starting ELA is not a read-only
    operation, and the default of fifteen minutes is chosen for that reason (ADR 0023 §3).

    The first perception tick follows the same precedent, for the same reason: once, so that
    ``/diagnostics`` has something true to say about this machine from the first request, and not
    on a schedule, because watching continuously is a separate decision with its own knob
    (``ELA_PERCEPTION_LOOP_INTERVAL_SECONDS``, off by default — M10.1, ADR 0028 §7).

    The loop, when it is on, is a task this context manager owns: started after the first tick and
    cancelled before the process leaves, so ELA never outlives its own observer.

    The sweep of the voice's scratch directory is here for the same reason as the purge below it,
    and it normally finds nothing at all: a spoken sentence's audio has no name from one syscall
    after it exists (ADR 0034 §7).

    The purge of expired screen captures is here for a third reason of its own (M10.2,
    ADR 0029 §1): it is the **only** moment ELA is certain to reach. A capture also purges before
    it writes, but a retention that only ran when somebody took a screenshot would keep the last
    one for as long as ELA is left alone — and a photograph of somebody's screen outliving its
    five minutes because nothing happened is exactly the accumulation §57 forbids.
    """
    ela: Ela = app.state.ela
    # Whether a call has been billed for more input than was counted, since the day the count is
    # trusted from (M14.1d, ADR 0091): read before anything can reserve. Until it is read, a call
    # that spends is weighed on the whole window of its model.
    await ela.spending.at_start(ela.clock.now())
    # What ELA was learning from when it was closed (M15.4, ADR 0088 §3): the words were in that
    # process. Before recover(), which would end the one that was going and say nothing of it.
    cut = await ela.errands.close_orphans()
    app.state.recovery = await ela.engine.recover()
    # The gestures of a guided session whose session's task has ended (M14.3, ADR 0060): a crash, a
    # restart with a question open. Found with a read of the repository and stopped — before the
    # close below, which closes the steps they left open as it closes every ended task's.
    # And the legs of the projects (M14.7, ADR 0084 §6): a crash cut them, and their tasks are over.
    app.state.orphans = (
        *await ela.sessions.close_orphans(),
        *await ela.projects.close_orphans(),
    )
    # The steps a task that has ended left open (M6.3c, decision 2 of the review): what recover()
    # just ended, what a crash left between the end and the close, and the rows of before M6.3c.
    app.state.closed = await ela.executor.close_every_open_step()
    # And the tasks a planning left open (M14.2, decision 13 of the review): a question that expired
    # in recover() above, a crash between the end of a planning task and the settle of the task it
    # plans. Found with a read of the repository, after the two that close what ended.
    app.state.planned = await ela.planner.settle_all()
    ela.captures.purge(ela.clock.now())
    # And the voice's floor, for the same reason and a smaller one: what it collects is the crash
    # that landed between making the audio's file and unlinking it — one syscall wide, and exactly
    # the kind of rare leftover that would otherwise sit on a disk for a year (ADR 0034 §7).
    app.state.swept = ela.sweep_speech()
    # And the folders of the guided sessions (M14.3, decision 34 of the review of the summary): a
    # session's process outlives an ``ela serve`` killed with SIGKILL — measured, ADR 0060 §6 —, and
    # its folder can hold Claude Code's logs with the text of the pages (§57). At start-up no
    # session has a right to live: its gateway was this process. After ``close_orphans`` above.
    app.state.sessions_swept = await ela.sweep_sessions()
    # And the projects (M14.7, ADR 0083 §9, ADR 0084 §6): their copies and records are kept — that
    # is what a session goes on from —, what a crash left alive of them is ended, the leg it cut has
    # its last fact, and every project goes on from where its facts say.
    app.state.projects_alive = await ela.projects.at_start()
    # And the memory (M15.4, ADR 0087 §1): opened if there is one, and never made here. What cannot
    # be opened stops no start: the page of the memory says why.
    await ela.memory.begin(cut)
    await ela.perception.tick()
    watching = asyncio.create_task(ela.perception.run())
    # And the heartbeat of ``local`` on its period (M13.3, ADR 0048 §2): what keeps the Device
    # Center true between one run and the next. It decides nothing — every placement asks for a
    # beat of its own —, and it lives and dies with this process, the one the user started.
    beating = asyncio.create_task(ela.heartbeat.run())
    try:
        yield
    finally:
        for loop in (watching, beating):
            loop.cancel()
            with suppress(asyncio.CancelledError):
                await loop
        # Before the memory: an answer that came back after it was closed would find nowhere to go.
        await ela.errands.stopped()
        await ela.memory.close()


def create_app(ela: Ela) -> FastAPI:
    """The application serving ``ela``: identity first, then the routers.

    The tuple below is a declaration, and stays one: a module is mounted because somebody wrote it
    here, not because a file appeared in the package. It carried a count in this docstring once —
    "the fifteen routes" — and the count outlived the truth by five; the census now lives in
    ``tests/api/test_security.py``, which holds this tuple to every router of ``ela.api``.
    """
    app = FastAPI(
        title="ELA",
        version=version("ela"),
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    pages.ensure_readable(*(surface.templates for surface in SURFACES))
    app.state.ela = ela
    # The lock of ``run`` is ELA's since M14.3 (ADR 0060): the room of the guided sessions walks a
    # gesture's child under it too, and the routes and the room must hold the same set.
    app.state.running = ela.running
    app.state.recovery = RecoverySummary((), (), ())
    app.state.planned = ()
    app.state.orphans = ()
    app.state.refused = Counter()
    # Raised when the process is asked to stop, so that a node holding a long-poll is answered at
    # the instant of the signal instead of at the end of its window (ADR 0038 §11). Who raises it is
    # ``api/server.py``: measured, the lifespan arrives after the requests in flight are awaited.
    # **ELA's own event, since M13.2**: the launcher of ``terminal.run`` stops a running command's
    # group on it, and the launcher is built before this application exists.
    app.state.stopping = ela.stopping
    # What ``ela serve`` bound, filled in by ``api/server.py``; an in-process transport binds none.
    app.state.addresses = ()
    app.middleware("http")(identity_middleware(ela))
    for failure in FAILURES:
        app.add_exception_handler(failure.exception, _handler(failure))
    for router in (
        system.router,
        tasks.router,
        approvals.router,
        audit.router,
        browser.router,
        companion.router,
        companion_memory.router,
        companion_projects.router,
        console.router,
        console_memory.router,
        console_projects.router,
        devices.router,
        memory.router,
        nodes.router,
        context.router,
        perception.router,
        policies.router,
        projects.router,
        questions.router,
        results.router,
        sessions.router,
        spend.router,
        vault.router,
        voice.router,
    ):
        app.include_router(router)
    return app
