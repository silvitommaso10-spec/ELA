"""The session of Claude Code that works on a project, in its fences (M14.7, ADR 0083 §7).

What :mod:`~ela.infrastructure.machine.agent` is for a guided session, and none of its ways: this
one is on the user's subscription, keeps its records so that it can go on after a question, and runs
where the kernel holds it. The binary is the one the lock names, unmodified.

**Nothing is said to it before the kernel has answered**: the program is started, ELA asks whether
its process is in the fence, whether the login is a subscription and whether the model is there,
and only then sends the first message. **The question ends the leg**: it is written, the tool
answers, a hook stops the turn, the process goes; the next leg resumes the same session with the
answer.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import shlex
from collections.abc import AsyncIterator, Callable, Mapping
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    HookMatcher,
    RateLimitEvent,
    ResultMessage,
    SystemMessage,
    create_sdk_mcp_server,
    tool,
)

from ela.domain import ErrorMetadata, ProjectId
from ela.infrastructure.machine.agent import SDK_NAMES, SERVER, nobody_reads
from ela.infrastructure.machine.fences.copies import Copies, Taken
from ela.infrastructure.machine.fences.gestures import GESTURES, Gesture, Hands
from ela.infrastructure.machine.fences.legs import (
    ASK,
    QUESTIONS_MOST,
    Said,
    asked,
    error_of,
    refused_start,
)
from ela.infrastructure.machine.fences.login import is_kept
from ela.infrastructure.machine.fences.starter import SANDBOX_EXEC, profile_text
from ela.infrastructure.machine.fences.way_out import PROVIDER_HOSTS, WayOut, way_out
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.ports import (
    COPY_NOT_MADE,
    FENCE_NOT_HELD,
    LOGIN_EXPIRED,
    NO_FENCE,
    NOT_CLOSED,
    QUESTION_NOT_KEPT,
    SESSION_BROKE,
    SESSION_STOPPED,
    KeepsQuestion,
    LegEnd,
    ProjectLeg,
    TakenWork,
)

__all__ = ["FencedProjectSession", "NoProjects"]

GOODBYE_SECONDS: Final = 15.0
"""How long a session has to write the end of its record once its input is closed."""
AGAIN_SECONDS: Final = 0.1
"""How long a stop waits for the leg to be over before it closes again."""
_STOPPED: Final = ErrorMetadata(code=SESSION_STOPPED, message="ELA stopped it")
_NOT_CLOSED: Final = ErrorMetadata(
    code=NOT_CLOSED, message="something of the session is still alive"
)
NO_RECORD: Final = "No conversation found with session ID"
"""What Claude Code leaves with when it is told to go on from a session it has no record of."""
RECORDED: Final = "The question is recorded. The answer will come as the next message."
NOT_RECORDED: Final = (
    "The question could NOT be recorded: nobody will read it. Your work stops here for now."
)
NAMED_SECONDS: Final = 5.0
"""How long a question waits for the name of its session, which is in the session's first message:
before every tool, and read by another task. One without a name could not have its answer."""


class _Stop:
    """The stop of one project's work: raised once, heard by every program that runs for it. It is
    ``over`` when what it stops has closed what it started, and starts nothing more."""

    def __init__(self) -> None:
        self._raised = asyncio.Event()
        self.over = asyncio.Event()

    def raise_(self) -> None:
        self._raised.set()

    def is_raised(self) -> bool:
        return self._raised.is_set()

    async def stopped(self) -> None:
        await self._raised.wait()


class _Questions:
    """What one leg asks. **A question is written before the session hears that it is** (decision 94
    of M14.7): one that could not be is said to be lost, to the session and by the leg."""

    def __init__(self, keep: KeepsQuestion) -> None:
        self._keep = keep
        self._session: str | None = None
        self._named = asyncio.Event()
        self._one_at_a_time = asyncio.Lock()
        self._kept = 0
        self.lost: ErrorMetadata | None = None

    def named(self, session: str) -> None:
        self._session = session
        self._named.set()

    def asked(self) -> bool:
        """Whether the turn ends here: there is something to answer, or something that was lost."""
        return self._kept > 0 or self.lost is not None

    async def ask(self, arguments: Mapping[str, Any]) -> str:
        question = asked(arguments)
        if isinstance(question, str):
            return question
        async with self._one_at_a_time:
            if self._kept >= QUESTIONS_MOST:
                return f"not asked: {QUESTIONS_MOST} questions are waiting already"
            try:
                await asyncio.wait_for(self._named.wait(), NAMED_SECONDS)
                await self._keep(str(self._session), question)
            except Exception as error:  # whatever it was, nobody will read it
                why = f"a question of the session could not be written: {type(error).__name__}"
                self.lost = ErrorMetadata(code=QUESTION_NOT_KEPT, message=why)
                return NOT_RECORDED
            self._kept += 1
        return RECORDED


class FencedProjectSession:
    """Implements :class:`~ela.ports.ProjectSession`."""

    def __init__(
        self,
        projects: Path,
        workshop: Callable[[ProjectId], Workshop],
        sites: Mapping[str, tuple[str, ...]],
        *,
        leave: Callable[..., Any] = way_out,
    ) -> None:
        """``projects`` is the folder of the projects, each in one named with its id."""
        self._projects = projects
        self._workshop = workshop
        self._sites = sites
        self._leave = leave
        self._stops: dict[ProjectId, _Stop] = {}

    async def open(self, project: ProjectId, source: str | None) -> ErrorMetadata | None:
        shop = self._workshop(project)
        wrong = shop.prepare()
        if wrong is not None:
            return ErrorMetadata(code=FENCE_NOT_HELD, message=wrong)
        async with self._stoppable(project) as stop:
            try:
                made = await Copies(shop).open(None if source is None else Path(source), stop)
            except (OSError, ValueError) as error:  # a path no fence can name is a ValueError
                made = Taken(None, f"{type(error).__name__}: {error}")
        return _why_not(made, stop)

    async def take_out(self, project: ProjectId) -> TakenWork | ErrorMetadata:
        """And closed again: a git of ELA's has just run in the hands' fence, over the copy."""
        shop = self._workshop(project)
        async with self._stoppable(project) as stop:
            try:
                taken = await Copies(shop).take_out(stop)
            except OSError as error:  # a disk that is full
                taken = Taken(None, f"{type(error).__name__}: {error.strerror}")
            finally:
                closed = await shop.close()
        if not closed:
            return _NOT_CLOSED
        return _why_not(taken, stop) or TakenWork(str(taken.commit))

    async def mark_checked(self, project: ProjectId, commit: str) -> ErrorMetadata | None:
        async with self._stoppable(project) as stop:
            try:
                marked = await Copies(self._workshop(project)).mark_checked(commit, stop)
            except OSError as error:
                marked = Taken(None, f"{type(error).__name__}: {error.strerror}")
        return _why_not(marked, stop)

    @contextlib.asynccontextmanager
    async def _stoppable(self, project: ProjectId) -> AsyncIterator[_Stop]:
        """What ELA does for ``project`` inside this, :meth:`stop` reaches, and waits for the end
        of: one that is cancelled is over too, and nobody waits for it for ever."""
        stop = self._stops[project] = _Stop()
        try:
            yield stop
        finally:
            self._stops.pop(project, None)
            stop.over.set()

    async def stop(self, project: ProjectId) -> bool:
        shop = self._workshop(project)
        stop = self._stops.get(project)
        if stop is not None:
            stop.raise_()
            while not stop.over.is_set():
                # What the leg was about to start may start after one closing: until the leg says
                # that it is over, whatever it started is ended again.
                await shop.close()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(stop.over.wait(), AGAIN_SECONDS)
        return await shop.close()

    async def sweep(self) -> int:
        left = 0
        for folder in sorted(self._projects.iterdir()) if self._projects.is_dir() else ():
            with contextlib.suppress(ValueError):
                left += not await self._workshop(ProjectId(UUID(folder.name))).close()
        return left

    async def work(self, leg: ProjectLeg, keep: KeepsQuestion) -> LegEnd:
        shop = self._workshop(leg.project)
        async with self._stoppable(leg.project) as stop:
            try:
                end = await self._ready_and_run(shop, leg, _Questions(keep), stop)
            except OSError as error:
                end = _nothing_ran(
                    ErrorMetadata(code=SESSION_BROKE, message=f"it did not start: {error}")
                )
            finally:
                closed = await shop.close()
        return end if closed else _still_alive(end)

    async def _ready_and_run(
        self, shop: Workshop, leg: ProjectLeg, questions: _Questions, stop: _Stop
    ) -> LegEnd:
        unready = await self._unready(shop)
        if unready is not None:
            return _nothing_ran(unready)
        async with self._leave(PROVIDER_HOSTS) as out:
            wrong = await shop.holds(out.port)
            if stop.is_raised():  # and what a proof found is what the stop did to it
                return _nothing_ran(_STOPPED)
            if wrong is not None:
                return _nothing_ran(ErrorMetadata(code=FENCE_NOT_HELD, message=wrong))
            return await self._run(shop, leg, out, questions, stop)

    async def _unready(self, shop: Workshop) -> ErrorMetadata | None:
        """What keeps a leg from starting, before anything starts. First nobody is left who could
        change the folders while they are looked at."""
        if not await shop.close():
            return ErrorMetadata(code=NOT_CLOSED, message="a session of before is still alive")
        wrong = shop.prepare()
        if wrong is not None:
            return ErrorMetadata(code=FENCE_NOT_HELD, message=wrong)
        if not shop.places.copied.is_file():
            return ErrorMetadata(code=COPY_NOT_MADE, message="there is no copy of this project")
        if not is_kept(shop.places.configuration):
            return ErrorMetadata(code=LOGIN_EXPIRED, message="there is no login of Claude yet")
        return None

    async def _run(
        self, shop: Workshop, leg: ProjectLeg, out: WayOut, questions: _Questions, stop: _Stop
    ) -> LegEnd:
        launcher = _launcher(shop, out)
        client = ClaudeSDKClient(_options(shop, leg, launcher, questions, self._hands(shop), stop))
        said, text, session, cost = Said(), "", None, None
        refused: ErrorMetadata | None = None
        try:
            await client.connect()
            refused = await _refused(client, shop, leg, out)
            if stop.is_raised():
                refused = None  # ELA ended what it was asking about: that is not a fence open
            elif refused is None:
                await client.query(leg.prompt)
                async for message in client.receive_response():
                    if isinstance(message, SystemMessage) and message.subtype == "init":
                        # The name a question is written with: it holds however the leg ends.
                        session = message.data.get("session_id")
                        if isinstance(session, str):
                            questions.named(session)
                    if isinstance(message, ResultMessage):
                        said.failed, said.subtype = message.is_error, message.subtype
                        said.status, session = message.api_error_status, message.session_id
                        text = message.result or ""
                        cost = None if message.total_cost_usd is None else message.total_cost_usd
                    elif _hear(message, said):
                        # Ended now, and not by the end of its input: it would finish the turn it
                        # is in, and every call of that turn is one more.
                        await shop.close()
                        break
        except Exception as gone:  # the process went away under the reader: the end says it
            said.subtype, said.record_gone = type(gone).__name__, NO_RECORD in str(gone)
        finally:
            # First its input ends, and it writes its record to the last line; what is left of it
            # after that — of it, and of every program it ran — is killed by :meth:`work`.
            with contextlib.suppress(Exception):
                await asyncio.wait_for(client.disconnect(), GOODBYE_SECONDS)
        error, returns = error_of(said)
        if refused is not None:
            error, returns = refused, None
        elif questions.lost is not None:
            error, returns = questions.lost, None
        elif stop.is_raised():
            error, returns = _STOPPED, None
        return LegEnd(
            session_id=session,
            text=text,
            error=error,
            closed=True,
            declared_cost=None if cost is None else str(cost),
            returns_at=returns,
        )

    def _hands(self, shop: Workshop) -> Hands:
        return Hands(shop, self._sites, leave=self._leave)


def _launcher(shop: Workshop, out: WayOut) -> Path:
    """The program the SDK starts: ``env -i`` with the closed world of the fence, then the fence,
    then the binary. The SDK's own names pass by name; the label it works out of the program that
    uses it does not. It holds no secret: the login is a file of another folder."""
    world = " ".join(
        f"{name}={shlex.quote(value)}" for name, value in shop.head_environment(out).items()
    )
    passed = " ".join(f'{name}="${{{name}}}"' for name in SDK_NAMES)
    text = profile_text(shop.head(out.port))
    path = shop.places.project / "launch"
    fresh = path.with_suffix(".new")
    fresh.unlink(missing_ok=True)
    fresh.write_text(
        "#!/bin/sh\n"
        f"exec /usr/bin/env -i {world} {passed} {SANDBOX_EXEC} -p {shlex.quote(text)}"
        f' {shlex.quote(str(shop.claude))} "$@"\n',
        encoding="utf-8",
    )
    fresh.chmod(0o700)
    os.replace(fresh, path)
    return path


async def _refused(
    client: ClaudeSDKClient, shop: Workshop, leg: ProjectLeg, out: WayOut
) -> ErrorMetadata | None:
    """Why the session does not hear its first word, or ``None``: its fence, its plan, its model."""
    process = getattr(getattr(client, "_transport", None), "_process", None)
    pid = getattr(process, "pid", None)
    wrong = (
        "the process of the session cannot be found"
        if not isinstance(pid, int)
        else await shop.is_held(pid, shop.head(out.port))
    )
    if wrong is not None:
        return ErrorMetadata(code=FENCE_NOT_HELD, message=wrong)
    start = await client.get_server_info() or {}
    return refused_start(start.get("account") or {}, start.get("models") or (), leg.model)


def _hear(message: object, said: Said) -> bool:
    """One message of the session; whether the session must stop here: it is not what ELA started —
    a key in the place of the login, tools that are not the ones it was given —, or the plan is used
    up and the provider goes on **for money**, which Claude Code would do without a word."""
    if isinstance(message, SystemMessage) and message.subtype == "init":
        key = message.data.get("apiKeySource") or "none"
        listed = set(message.data.get("tools") or ())
        said.foreign = key != "none" or not listed <= {_full(one) for one in (*GESTURES, ASK)}
        return said.foreign
    if isinstance(message, RateLimitEvent):
        raw = message.rate_limit_info.raw
        paid = bool(raw.get("isUsingOverage") or raw.get("overageInUse"))
        used_up = paid or message.rate_limit_info.status == "rejected"
        said.limits = raw if used_up else None  # a window that came back is not what went wrong
        return paid
    if isinstance(message, AssistantMessage) and message.error is not None:
        said.trouble = message.error
    return False


def _full(gesture: Gesture) -> str:
    return f"mcp__{SERVER}__{gesture.name}"


def _options(
    shop: Workshop,
    leg: ProjectLeg,
    launcher: Path,
    questions: _Questions,
    hands: Hands,
    stop: _Stop,
) -> ClaudeAgentOptions:
    def offered(one: Gesture) -> Any:
        async def gesture(arguments: dict[str, Any]) -> dict[str, Any]:
            if one is ASK:
                text = await questions.ask(arguments)
            else:
                text = await hands.do(one.name, arguments, stop)
            return {"content": [{"type": "text", "text": text}]}

        return tool(one.name, one.description, dict(one.schema))(gesture)

    async def after_asking(_input: Any, _use: str | None, _context: Any) -> dict[str, Any]:
        """The turn ends when there is a question to answer; a refused one lets it go on."""
        return {"continue_": not questions.asked(), "stopReason": "waiting for the answer"}

    gestures = (*GESTURES, ASK)
    return ClaudeAgentOptions(
        cwd=str(shop.places.void),
        cli_path=str(launcher),
        model=leg.model,
        system_prompt=leg.instructions,
        resume=leg.resume,
        setting_sources=[],
        strict_mcp_config=True,
        # The words of a leg carry words of a session: without this an «@» and a path in a question
        # would open the file for the model, the login first of all, and a «/» would be a command.
        verbatim_prompts=True,
        stderr=nobody_reads,  # and ELA's own terminal is not where the program writes
        tools=[],
        permission_mode="dontAsk",
        allowed_tools=[_full(one) for one in gestures],
        mcp_servers={
            SERVER: create_sdk_mcp_server(
                name=SERVER, version="1", tools=[offered(one) for one in gestures]
            )
        },
        hooks={"PostToolUse": [HookMatcher(matcher=_full(ASK), hooks=[after_asking])]},  # type: ignore[list-item]
    )


def _why_not(done: Taken, stop: _Stop) -> ErrorMetadata | None:
    """Why a gesture on the repositories gave nothing, or ``None``: that ELA stopped it comes before
    what a git that was stopped looks like."""
    if done.commit is not None:
        return None
    if stop.is_raised():
        return _STOPPED
    return ErrorMetadata(code=done.code, message=done.why or "")


class NoProjects:
    """Implements :class:`~ela.ports.ProjectSession` where there is no fence, or nothing to start
    in one: every gesture says why, and none does anything."""

    def __init__(self, why: str) -> None:
        self._error = ErrorMetadata(code=NO_FENCE, message=why)

    async def open(self, project: ProjectId, source: str | None) -> ErrorMetadata | None:
        return self._error

    async def work(self, leg: ProjectLeg, keep: KeepsQuestion) -> LegEnd:
        return _nothing_ran(self._error)

    async def take_out(self, project: ProjectId) -> TakenWork | ErrorMetadata:
        return self._error

    async def mark_checked(self, project: ProjectId, commit: str) -> ErrorMetadata | None:
        return self._error

    async def stop(self, project: ProjectId) -> bool:
        return True

    async def sweep(self) -> int:
        return 0


def _nothing_ran(error: ErrorMetadata) -> LegEnd:
    return LegEnd(session_id=None, text="", error=error, closed=True)


def _still_alive(end: LegEnd) -> LegEnd:
    return LegEnd(
        session_id=end.session_id,
        text=end.text,
        error=_NOT_CLOSED,
        closed=False,
        declared_cost=end.declared_cost,
    )
