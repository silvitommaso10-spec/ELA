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
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from pathlib import Path
from typing import Any, Final, TypeVar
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

from ela.domain import (
    NO_PROJECT,
    OF_THE_BELL,
    SAID_CHARS,
    ErrorMetadata,
    LegTrade,
    ProjectId,
    TestsRan,
)
from ela.infrastructure.machine.agent import SDK_NAMES, SERVER, nobody_reads
from ela.infrastructure.machine.fences.awake import awake
from ela.infrastructure.machine.fences.copies import Copies, Taken
from ela.infrastructure.machine.fences.desk import HANDED_OVER, Desk
from ela.infrastructure.machine.fences.diffs import Unread
from ela.infrastructure.machine.fences.gestures import GESTURES, READING, Gesture, Hands
from ela.infrastructure.machine.fences.legs import (
    Said,
    error_of,
    inert,
    listed,
    refused_account,
    refused_model,
    windows_of,
)
from ela.infrastructure.machine.fences.login import is_kept, kept_at
from ela.infrastructure.machine.fences.looks import Refused, found, from_here
from ela.infrastructure.machine.fences.pictures import kept, taken
from ela.infrastructure.machine.fences.records import forgotten
from ela.infrastructure.machine.fences.sends import origin_of
from ela.infrastructure.machine.fences.shown import visible
from ela.infrastructure.machine.fences.signs import Signs
from ela.infrastructure.machine.fences.starter import SANDBOX_EXEC, profile_text
from ela.infrastructure.machine.fences.way_out import PROVIDER_HOSTS, WayOut, way_out
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.ports import (
    COPY_NOT_MADE,
    FENCE_NOT_HELD,
    LOGIN_EXPIRED,
    NO_FENCE,
    NOT_CLOSED,
    SESSION_BROKE,
    SESSION_SILENT,
    SESSION_STOPPED,
    Ending,
    FileDiff,
    FoundFolder,
    KeepsQuestion,
    LegEnd,
    Pictured,
    PlanModel,
    ProjectLeg,
    ShortAnswer,
    TakenWork,
    ToSend,
    Workflow,
    WorkSeen,
)

__all__ = ["FencedProjectSession", "NoProjects"]

_Gave = TypeVar("_Gave")

GOODBYE_SECONDS: Final = 15.0
"""How long a session has to write the end of its record once its input is closed."""
ANSWER_SECONDS: Final = 120.0
"""How long a session with no tools has for its one answer, from before it starts."""
AGAIN_SECONDS: Final = 0.1
"""How long a stop waits for the leg to be over before it closes again."""
_STOPPED: Final = ErrorMetadata(code=SESSION_STOPPED, message="ELA stopped it")
_NOT_CLOSED: Final = ErrorMetadata(
    code=NOT_CLOSED, message="something of the session is still alive"
)
NO_RECORD: Final = "No conversation found with session ID"
"""What Claude Code leaves with when it is told to go on from a session it has no record of."""
JUDGE: Final = "judge"
CHECK: Final = "check"
"""The tables of a check: the clone the tests run in, which they may change, and another that who
judges reads, which nobody touched."""
TESTS_SECONDS: Final = 1_800.0
"""How long one command of tests may last: as long as the longest of a session's."""
TOLD_BYTES: Final = 3_000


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


class FencedProjectSession:
    """Implements :class:`~ela.ports.ProjectSession`."""

    def __init__(
        self,
        projects: Path,
        workshop: Callable[[ProjectId], Workshop],
        sites: Mapping[str, tuple[str, ...]],
        *,
        names: Sequence[str] = (),
        leave: Callable[..., Any] = way_out,
        keeps_awake: Callable[[], AbstractAsyncContextManager[None]] = awake,
    ) -> None:
        """``projects`` is the folder of the projects, each in one named with its id; ``sites`` the
        hosts each manager of packages needs; ``names`` the files ELA writes in a project."""
        self._keeps_awake = keeps_awake
        self._projects = projects
        self._names = tuple(names)
        self._workshop = workshop
        self._sites = sites
        self._leave = leave
        self._stops: dict[ProjectId, list[_Stop]] = {}
        self._ending: dict[ProjectId, list[asyncio.Event]] = {}

    # --- the folder it begins from, and the models ----------------------------------------

    async def look(self, project: ProjectId, source: str) -> FoundFolder | ErrorMetadata:
        shop = self._workshop(project)

        async def looked(stop: _Stop) -> FoundFolder:
            return await found(shop, from_here(source), self._names, stop)

        return await self._gesture(project, looked, prepared=True)

    async def models(self, project: ProjectId) -> tuple[PlanModel, ...] | ErrorMetadata:
        shop = self._workshop(project)
        async with self._stoppable(project) as stop:
            try:
                listed_ = await self._ready_and_listed(shop, stop)
            except OSError as error:
                listed_ = ErrorMetadata(code=SESSION_BROKE, message=f"it did not start: {error}")
            finally:
                closed = await shop.close()
        return listed_ if closed else _NOT_CLOSED

    async def _ready_and_listed(
        self, shop: Workshop, stop: _Stop
    ) -> tuple[PlanModel, ...] | ErrorMetadata:
        unready = await self._unready(shop)
        if unready is not None:
            return unready
        async with self._leave(PROVIDER_HOSTS) as out:
            wrong = await shop.holds(out.port, reads_only=True)
            if wrong is not None and not stop.is_raised():
                return ErrorMetadata(code=FENCE_NOT_HELD, message=wrong)
            if stop.is_raised():
                return _STOPPED
            client = ClaudeSDKClient(_closed_world(shop, _launcher(shop, out)))
            try:
                await client.connect()
                start = await _started(client, shop, out)
            except Exception as gone:
                broke = f"Claude Code did not say its models: {type(gone).__name__}"
                start = ErrorMetadata(code=SESSION_BROKE, message=broke)
            finally:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(client.disconnect(), GOODBYE_SECONDS)
        if stop.is_raised():
            return _STOPPED
        return start if isinstance(start, ErrorMetadata) else listed(start)

    # --- the repositories -----------------------------------------------------------------

    async def open(
        self, project: ProjectId, source: str | None, seen: str | None = None
    ) -> TakenWork | ErrorMetadata:
        copies = self._copies(project)

        async def opened(stop: _Stop) -> TakenWork:
            folder = None if source is None else from_here(source)
            return await _committed(copies.open(folder, stop, seen))

        return await self._gesture(project, opened, prepared=True)

    async def write(
        self, project: ProjectId, files: Mapping[str, bytes], message: str
    ) -> TakenWork | ErrorMetadata:
        copies = self._copies(project)

        async def written(stop: _Stop) -> TakenWork:
            await _committed(copies.write(files, message, stop))
            return await _committed(copies.take_out(stop))

        return await self._gesture(project, written, of_the_hands=True)

    async def take_out(self, project: ProjectId) -> TakenWork | ErrorMetadata:
        copies = self._copies(project)
        return await self._gesture(
            project, lambda stop: _committed(copies.take_out(stop)), of_the_hands=True
        )

    async def put_away(self, project: ProjectId) -> ErrorMetadata | None:
        copies = self._copies(project)
        return _wrong(
            await self._gesture(
                project, lambda stop: _committed(copies.put_away(stop)), of_the_hands=True
            )
        )

    async def inspect(self, project: ProjectId, commit: str) -> WorkSeen | ErrorMetadata:
        copies = self._copies(project)
        return await self._gesture(project, lambda stop: copies.inspect(commit, stop))

    async def diff(
        self, project: ProjectId, commit: str | None = None, *, whole: bool = False
    ) -> tuple[FileDiff, ...] | ErrorMetadata:
        copies = self._copies(project)
        return await self._gesture(project, lambda stop: copies.changed(commit, stop, whole=whole))

    async def mark_checked(self, project: ProjectId, commit: str) -> ErrorMetadata | None:
        copies = self._copies(project)
        return _wrong(
            await self._gesture(project, lambda stop: _committed(copies.mark_checked(commit, stop)))
        )

    async def origin(self, project: ProjectId, source: str) -> str | ErrorMetadata | None:
        shop = self._workshop(project)

        async def looked(stop: _Stop) -> str | None:
            return await origin_of(shop, from_here(source), stop)

        return await self._gesture(project, looked, prepared=True)

    async def workflows(
        self,
        project: ProjectId,
        commit: str | None,
        branch: str,
        base: str,
        there: Sequence[Workflow],
    ) -> tuple[Workflow, ...] | ErrorMetadata:
        copies = self._copies(project)
        return await self._gesture(
            project, lambda stop: copies.workflows(commit, branch, base, there, stop)
        )

    async def to_send(
        self, project: ProjectId, commit: str, there: Sequence[str], at: str | None
    ) -> ToSend | ErrorMetadata:
        copies = self._copies(project)
        return await self._gesture(project, lambda stop: copies.to_send(commit, there, at, stop))

    async def packed(
        self, project: ProjectId, commit: str, there: Sequence[str]
    ) -> bytes | ErrorMetadata:
        copies = self._copies(project)
        return await self._gesture(project, lambda stop: copies.packed(commit, there, stop))

    async def wait(self, project: ProjectId, seconds: float) -> ErrorMetadata | None:
        async with self._stoppable(project) as stop:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.stopped(), seconds)
                return _STOPPED
        return None

    async def try_out(
        self, project: ProjectId, commit: str, commands: Sequence[str]
    ) -> tuple[TestsRan, ...] | ErrorMetadata:
        shop, copies = self._workshop(project), self._copies(project)
        bench = shop.bench(CHECK)

        async def tried(stop: _Stop) -> tuple[TestsRan, ...]:
            ran: list[TestsRan] = []
            for command in commands:
                # A copy and a home for each: what one leaves there would help the next, or hide
                # from it what is in the commit.
                await _committed(copies.lay(bench, commit, stop))
                wrong = await bench.hands_hold()
                if wrong is not None:
                    raise Refused(FENCE_NOT_HELD, wrong)
                await _given(bench, stop)
                ran.append(await _tested(bench, command, stop))
                if stop.is_raised():
                    raise Refused(SESSION_STOPPED, "ELA stopped it")
                if not await shop.close():  # what one leaves running would help the next
                    raise Refused(NOT_CLOSED, "something of the tests is still alive")
            return tuple(ran)

        return await self._gesture(project, tried, of_the_hands=True)

    async def take_pictures(
        self, project: ProjectId, commit: str, looks: Sequence[str], serves: str | None
    ) -> Pictured | ErrorMetadata:
        shop, copies = self._workshop(project), self._copies(project)

        async def looked(stop: _Stop) -> Pictured:
            if not await shop.close():  # what is left running could be on the port, or in the way
                raise Refused(NOT_CLOSED, "something of before is still alive")
            gave = await taken(
                shop, copies, commit, looks, serves, stop, give=lambda table: _given(table, stop)
            )
            if stop.is_raised():
                raise Refused(SESSION_STOPPED, "ELA stopped it")
            return gave

        return await self._gesture(project, looked, prepared=True, of_the_hands=True)

    async def picture(self, project: ProjectId, digest: str) -> bytes | None:
        return await asyncio.to_thread(kept, self._workshop(project).places, digest)

    def _copies(self, project: ProjectId) -> Copies:
        return Copies(self._workshop(project), names=self._names)

    async def _gesture(
        self,
        project: ProjectId,
        gesture: Callable[[_Stop], Awaitable[_Gave]],
        *,
        prepared: bool = False,
        of_the_hands: bool = False,
    ) -> _Gave | ErrorMetadata:
        """One gesture of ELA's on the repositories of ``project``, that a stop reaches: that ELA
        stopped it comes before what a git that was stopped looks like. A disk that is full is an
        answer, and so is a path no fence can name. After one ``of_the_hands``, over what a session
        has written, everything is closed again."""
        shop = self._workshop(project)
        if prepared:
            wrong = shop.prepare()
            if wrong is not None:
                return ErrorMetadata(code=FENCE_NOT_HELD, message=wrong)
        closed = True
        gave: _Gave | ErrorMetadata
        async with self._stoppable(project) as stop:
            try:
                gave = await gesture(stop)
            except Refused as no:
                gave = ErrorMetadata(code=no.code, message=no.why)
            except (Unread, OSError, ValueError) as error:
                words = (
                    str(error) if isinstance(error, Unread) else f"{type(error).__name__}: {error}"
                )
                gave = ErrorMetadata(code=COPY_NOT_MADE, message=words)
            finally:
                if of_the_hands:
                    closed = await shop.close()
        if not closed:
            return _NOT_CLOSED
        return _STOPPED if isinstance(gave, ErrorMetadata) and stop.is_raised() else gave

    @contextlib.asynccontextmanager
    async def _stoppable(self, project: ProjectId) -> AsyncIterator[_Stop]:
        """What ELA does for ``project`` inside this, :meth:`stop` reaches, and waits for the end
        of: one that is cancelled is over too, and nobody waits for it for ever. It begins when the
        stops of before are over: they are still closing, and its fences have the same marks. The
        Mac does not fall asleep meanwhile."""
        stop, ending = _Stop(), tuple(self._ending.get(project, ()))
        going = self._stops.setdefault(project, [])
        going.append(stop)
        try:
            for one in ending:
                await one.wait()
            async with self._keeps_awake():
                yield stop
        finally:
            going.remove(stop)
            if not going:
                self._stops.pop(project, None)
            stop.over.set()

    async def stop(self, project: ProjectId) -> bool:
        shop, over = self._workshop(project), asyncio.Event()
        ending = self._ending.setdefault(project, [])
        ending.append(over)
        going = tuple(self._stops.get(project, ()))
        for stop in going:
            stop.raise_()
        try:
            for stop in going:
                while not stop.over.is_set():
                    # What the leg was about to start may start after one closing: until the leg
                    # says that it is over, whatever it started is ended again.
                    await shop.close()
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(stop.over.wait(), AGAIN_SECONDS)
            return await shop.close()
        finally:
            ending.remove(over)
            if not ending:
                self._ending.pop(project, None)
            over.set()

    async def running(self, project: ProjectId) -> bool:
        return self._workshop(project).lives()

    async def login_at(self) -> datetime | None:
        return kept_at(self._workshop(NO_PROJECT).places.configuration)

    async def sweep(self) -> tuple[ProjectId, ...]:
        left = []
        for folder in sorted(self._projects.iterdir()) if self._projects.is_dir() else ():
            with contextlib.suppress(ValueError):
                project = ProjectId(UUID(folder.name))
                if not await self._workshop(project).close():
                    left.append(project)
        return tuple(left)

    async def forget(self, project: ProjectId) -> int:
        return forgotten(self._workshop(project).places)

    # --- a leg ----------------------------------------------------------------------------

    async def work(
        self, leg: ProjectLeg, keep: KeepsQuestion, named: Callable[[str], Awaitable[None]]
    ) -> LegEnd:
        shop = self._workshop(leg.project)
        async with self._stoppable(leg.project) as stop:
            try:
                end = await self._ready_and_run(shop, leg, keep, named, stop)
            except OSError as error:
                end = _nothing_ran(
                    ErrorMetadata(code=SESSION_BROKE, message=f"it did not start: {error}")
                )
            finally:
                closed = await shop.close()
        return end if closed else _still_alive(end)

    # --- one question, to nobody's session ------------------------------------------------

    async def ask(self, model: str, instructions: str, prompt: str) -> ShortAnswer | ErrorMetadata:
        shop = self._workshop(OF_THE_BELL)
        answer: ShortAnswer | ErrorMetadata
        async with self._stoppable(OF_THE_BELL) as stop:
            try:
                async with asyncio.timeout(ANSWER_SECONDS):
                    answer = await self._ready_and_asked(shop, model, instructions, prompt, stop)
            except TimeoutError:
                late = f"it did not answer in {ANSWER_SECONDS:.0f} seconds"
                answer = ErrorMetadata(code=SESSION_SILENT, message=late)
            except OSError as error:
                answer = ErrorMetadata(code=SESSION_BROKE, message=f"it did not start: {error}")
            finally:
                closed = await shop.close()
        if not closed:
            return _NOT_CLOSED
        await self.forget(OF_THE_BELL)  # nobody goes on from it, and it is about the user
        return answer

    async def _ready_and_asked(
        self, shop: Workshop, model: str, instructions: str, prompt: str, stop: _Stop
    ) -> ShortAnswer | ErrorMetadata:
        unready = await self._unready(shop)
        if unready is not None:
            return unready
        said, text, cost = Said(), "", None
        async with self._leave(PROVIDER_HOSTS) as out:
            wrong = await shop.holds(out.port, reads_only=True)
            if stop.is_raised():
                return _STOPPED
            if wrong is not None:
                return ErrorMetadata(code=FENCE_NOT_HELD, message=wrong)
            options = _closed_world(
                shop, _launcher(shop, out), model=model, system_prompt=instructions, max_turns=1
            )
            client = ClaudeSDKClient(options)
            try:
                await client.connect()
                start = await _started(client, shop, out)
                refused = start if isinstance(start, ErrorMetadata) else refused_model(start, model)
                if refused is not None:
                    return _STOPPED if stop.is_raised() else refused
                await client.query(prompt)
                async for message in client.receive_response():
                    if isinstance(message, ResultMessage):
                        said.failed, said.subtype = message.is_error, message.subtype
                        said.status, text = message.api_error_status, message.result or ""
                        cost = message.total_cost_usd
                    elif _hear(message, said, ()):
                        await shop.close()
                        break
            except Exception as gone:
                said.subtype = type(gone).__name__
            finally:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(client.disconnect(), GOODBYE_SECONDS)
        error, _ = error_of(said)
        if stop.is_raised():
            return _STOPPED
        return error or ShortAnswer(inert(text, SAID_CHARS), None if cost is None else str(cost))

    async def _ready_and_run(
        self,
        shop: Workshop,
        leg: ProjectLeg,
        keep: KeepsQuestion,
        named: Callable[[str], Awaitable[None]],
        stop: _Stop,
    ) -> LegEnd:
        unready = await self._unready(shop, copied=True)
        if unready is not None:
            return _nothing_ran(unready)
        reads_only = leg.trade is not LegTrade.WORK
        if leg.trade is LegTrade.CHECK:
            table = shop.bench(JUDGE)
            laid = await self._copies(leg.project).lay(table, str(leg.commit), stop)
            if stop.is_raised():
                return _nothing_ran(_STOPPED)
            if laid.commit is None:
                return _nothing_ran(ErrorMetadata(code=laid.code, message=laid.why or ""))
            shop = table
        hands = Hands(
            shop,
            {one: self._sites[one] for one in leg.managers if one in self._sites},
            leave=self._leave,
            reads_only=reads_only,
        )
        desk = Desk(
            leg, keep, lambda: hands.uncommitted(stop), lambda looks: hands.shows(looks, stop)
        )
        async with self._leave(PROVIDER_HOSTS) as out:
            wrong = await shop.holds(out.port, reads_only=reads_only)
            if stop.is_raised():  # and what a proof found is what the stop did to it
                return _nothing_ran(_STOPPED)
            if wrong is not None:
                return _nothing_ran(ErrorMetadata(code=FENCE_NOT_HELD, message=wrong))
            try:
                return await self._run(shop, leg, out, hands, desk, named, stop)
            finally:
                await hands.over()

    async def _unready(self, shop: Workshop, *, copied: bool = False) -> ErrorMetadata | None:
        """What keeps a leg from starting, before anything starts. First nobody is left who could
        change the folders while they are looked at."""
        if not await shop.close():
            return ErrorMetadata(code=NOT_CLOSED, message="a session of before is still alive")
        wrong = shop.prepare()
        if wrong is not None:
            return ErrorMetadata(code=FENCE_NOT_HELD, message=wrong)
        if copied and not shop.places.copied.is_file():
            return ErrorMetadata(code=COPY_NOT_MADE, message="there is no copy of this project")
        if not is_kept(shop.places.configuration):
            return ErrorMetadata(code=LOGIN_EXPIRED, message="there is no login of Claude yet")
        return None

    async def _run(
        self,
        shop: Workshop,
        leg: ProjectLeg,
        out: WayOut,
        hands: Hands,
        desk: Desk,
        named: Callable[[str], Awaitable[None]],
        stop: _Stop,
    ) -> LegEnd:
        signs = Signs()
        gestures = GESTURES if leg.trade is LegTrade.WORK else READING
        options = _options(shop, leg, _launcher(shop, out), gestures, desk, hands, signs, stop)
        client = ClaudeSDKClient(options)
        said, text, session, cost = Said(), "", None, None
        refused: ErrorMetadata | None = None
        listens: asyncio.Future[None] | None = None
        try:
            await client.connect()
            start = await _started(client, shop, out)
            refused = start if isinstance(start, ErrorMetadata) else refused_model(start, leg.model)
            if stop.is_raised():
                refused = None  # ELA ended what it was asking about: that is not a fence open
            elif refused is None:
                await client.query(leg.prompt)
                signs.heard()
                listens = asyncio.ensure_future(_ended_in_silence(signs, said, shop))
                async for message in client.receive_response():
                    signs.heard()
                    if isinstance(message, SystemMessage) and message.subtype == "init":
                        # The name a question is written with: it holds however the leg ends.
                        session = message.data.get("session_id")
                        if isinstance(session, str):
                            desk.named(session)
                            await named(session)
                    if isinstance(message, ResultMessage):
                        said.failed, said.subtype = message.is_error, message.subtype
                        said.status, session = message.api_error_status, message.session_id
                        text = message.result or ""
                        cost = None if message.total_cost_usd is None else message.total_cost_usd
                    elif _hear(message, said, (*gestures, *desk.tools)):
                        # Ended now, and not by the end of its input: it would finish the turn it
                        # is in, and every call of that turn is one more.
                        await shop.close()
                        break
        except Exception as gone:  # the process went away under the reader: the end says it
            said.subtype, said.record_gone = type(gone).__name__, NO_RECORD in str(gone)
        finally:
            if listens is not None:
                listens.cancel()
            # First its input ends, and it writes its record to the last line; what is left of it
            # after that — of it, and of every program it ran — is killed by :meth:`work`.
            with contextlib.suppress(Exception):
                await asyncio.wait_for(client.disconnect(), GOODBYE_SECONDS)
        error, returns = error_of(said)
        if refused is not None:
            error, returns = refused, None
        elif desk.lost is not None:
            error, returns = desk.lost, None
        elif stop.is_raised():
            error, returns = _STOPPED, None
        return LegEnd(
            session_id=session,
            text=desk.did or inert(text, SAID_CHARS),
            error=error,
            closed=True,
            declared_cost=None if cost is None else str(cost),
            returns_at=returns,
            plan=desk.plan,
            done=desk.did is not None,
            looks=desk.shown.looks if desk.did is not None else (),
            serves=desk.shown.serves if desk.did is not None else None,
            choices=tuple(desk.choices),
            verdict=desk.verdict,
            windows=tuple(said.windows.values()),
        )


async def _ended_in_silence(signs: Signs, said: Said, shop: Workshop) -> None:
    await signs.silence()
    said.silent = True
    await shop.close()


async def _given(bench: Workshop, stop: _Stop) -> None:
    """The packages that were downloaded for the project, in the new home of the check: its tests
    install them as the session did."""
    places = bench.places
    if not any(places.fetched.iterdir()):
        return
    gives = ("/bin/cp", "-R", f"{places.fetched}/.", f"{places.scratch}/fetched")
    ran = await bench.handle(gives, stop, seconds=TESTS_SECONDS, head=300)
    if ran.code != 0:
        raise Refused(COPY_NOT_MADE, "the packages could not be handed to the check")


async def _tested(bench: Workshop, command: str, stop: _Stop) -> TestsRan:
    """One command of tests, and how it ended: ELA reads it from the kernel, and takes nobody's word
    for it."""
    ran = await bench.handle(
        ("/bin/zsh", "-f", "-c", command), stop, seconds=TESTS_SECONDS, head=0, tail=TOLD_BYTES
    )
    how = {
        Ending.EXITED: f"exit {ran.code}",
        Ending.SIGNALLED: f"ended by signal {ran.signal}",
        Ending.TIMED_OUT: f"not over after {TESTS_SECONDS:.0f} seconds",
        Ending.NOT_STARTED: "it did not start",
    }.get(ran.ending, "stopped" if ran.failure is None else f"stopped: {ran.failure}")
    told = [visible(stream.tail) for stream in (ran.stdout, ran.stderr) if stream.tail]
    passed = ran.ending is Ending.EXITED and ran.code == 0
    return TestsRan(command=command, passed=passed, how=how, said="\n".join(told)[-SAID_CHARS:])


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


async def _started(
    client: ClaudeSDKClient, shop: Workshop, out: WayOut
) -> Sequence[Mapping[str, Any]] | ErrorMetadata:
    """The models of the plan, once the process is in its fence and on the user's subscription; or
    why nothing may be said to it."""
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
    return refused_account(start.get("account") or {}) or start.get("models") or ()


def _hear(message: object, said: Said, given: Sequence[Gesture]) -> bool:
    """One message of the session; whether the session must stop here: it is not what ELA started —
    a key in the place of the login, tools that are not the ones it was given —, or the plan is used
    up and the provider goes on **for money**, which Claude Code would do without a word."""
    if isinstance(message, SystemMessage) and message.subtype == "init":
        key = message.data.get("apiKeySource") or "none"
        listed = set(message.data.get("tools") or ())
        said.foreign = key != "none" or not listed <= {_full(one) for one in given}
        return said.foreign
    if isinstance(message, RateLimitEvent):
        info = message.rate_limit_info
        raw = info.raw
        for window in windows_of(raw):
            said.windows[window.name] = window
        paid = bool(raw.get("isUsingOverage") or raw.get("overageInUse"))
        used_up = paid or info.status == "rejected"
        said.limits = raw if used_up else None  # a window that came back is not what went wrong
        return paid
    if isinstance(message, AssistantMessage) and message.error is not None:
        said.trouble = message.error
    return False


def _full(gesture: Gesture) -> str:
    return f"mcp__{SERVER}__{gesture.name}"


def _closed_world(shop: Workshop, launcher: Path, **more: Any) -> ClaudeAgentOptions:
    """Claude Code with nothing of its own switched on, in a session and when it only says which
    models there are."""
    return ClaudeAgentOptions(
        cwd=str(shop.places.void),
        cli_path=str(launcher),
        setting_sources=[],
        strict_mcp_config=True,
        # The words of a leg carry words of a session: without this an «@» and a path in a question
        # would open the file for the model, the login first of all, and a «/» would be a command.
        verbatim_prompts=True,
        stderr=nobody_reads,  # and ELA's own terminal is not where the program writes
        tools=[],
        permission_mode="dontAsk",
        **more,
    )


def _options(
    shop: Workshop,
    leg: ProjectLeg,
    launcher: Path,
    gestures: Sequence[Gesture],
    desk: Desk,
    hands: Hands,
    signs: Signs,
    stop: _Stop,
) -> ClaudeAgentOptions:
    def offered(one: Gesture) -> Any:
        async def gesture(arguments: dict[str, Any]) -> dict[str, Any]:
            with signs.gesture():
                if one in desk.tools:
                    text = await desk.take(one.name, arguments)
                else:
                    text = await hands.do(one.name, arguments, stop)
            return {"content": [{"type": "text", "text": text}]}

        return tool(one.name, one.description, dict(one.schema))(gesture)

    async def after(_input: Any, _use: str | None, _context: Any) -> dict[str, Any]:
        """The turn ends when something was handed over; a refusal lets it go on."""
        return {"continue_": not desk.over(), "stopReason": "ELA goes on from here"}

    given = (*gestures, *desk.tools)
    ends = [_full(one) for one in desk.tools if one.name in HANDED_OVER]
    return _closed_world(
        shop,
        launcher,
        model=leg.model,
        system_prompt=leg.instructions,
        resume=leg.resume,
        allowed_tools=[_full(one) for one in given],
        mcp_servers={
            SERVER: create_sdk_mcp_server(
                name=SERVER, version="1", tools=[offered(one) for one in given]
            )
        },
        hooks={
            "PostToolUse": [HookMatcher(matcher=one, hooks=[after]) for one in ends]  # type: ignore[list-item]
        },
    )


async def _committed(gesture: Awaitable[Taken]) -> TakenWork:
    """The commit a gesture on the repositories gave, or :class:`Refused` with why there is none."""
    taken = await gesture
    if taken.commit is None:
        raise Refused(taken.code, taken.why or "")
    return TakenWork(taken.commit)


def _wrong(gave: TakenWork | ErrorMetadata) -> ErrorMetadata | None:
    return gave if isinstance(gave, ErrorMetadata) else None


class NoProjects:
    """Implements :class:`~ela.ports.ProjectSession` where there is no fence, or nothing to start
    in one: every gesture says why, and none does anything."""

    def __init__(self, why: str) -> None:
        self._error = ErrorMetadata(code=NO_FENCE, message=why)

    @property
    def why(self) -> ErrorMetadata:
        """What every gesture answers."""
        return self._error

    async def look(self, project: ProjectId, source: str) -> FoundFolder | ErrorMetadata:
        return self._error

    async def models(self, project: ProjectId) -> tuple[PlanModel, ...] | ErrorMetadata:
        return self._error

    async def open(
        self, project: ProjectId, source: str | None, seen: str | None = None
    ) -> TakenWork | ErrorMetadata:
        return self._error

    async def write(
        self, project: ProjectId, files: Mapping[str, bytes], message: str
    ) -> TakenWork | ErrorMetadata:
        return self._error

    async def work(
        self, leg: ProjectLeg, keep: KeepsQuestion, named: Callable[[str], Awaitable[None]]
    ) -> LegEnd:
        return _nothing_ran(self._error)

    async def ask(self, model: str, instructions: str, prompt: str) -> ShortAnswer | ErrorMetadata:
        return self._error

    async def take_out(self, project: ProjectId) -> TakenWork | ErrorMetadata:
        return self._error

    async def put_away(self, project: ProjectId) -> ErrorMetadata | None:
        return self._error

    async def inspect(self, project: ProjectId, commit: str) -> WorkSeen | ErrorMetadata:
        return self._error

    async def try_out(
        self, project: ProjectId, commit: str, commands: Sequence[str]
    ) -> tuple[TestsRan, ...] | ErrorMetadata:
        return self._error

    async def take_pictures(
        self, project: ProjectId, commit: str, looks: Sequence[str], serves: str | None
    ) -> Pictured | ErrorMetadata:
        return self._error

    async def picture(self, project: ProjectId, digest: str) -> bytes | None:
        return None

    async def diff(
        self, project: ProjectId, commit: str | None = None, *, whole: bool = False
    ) -> tuple[FileDiff, ...] | ErrorMetadata:
        return self._error

    async def mark_checked(self, project: ProjectId, commit: str) -> ErrorMetadata | None:
        return self._error

    async def wait(self, project: ProjectId, seconds: float) -> ErrorMetadata | None:
        return self._error

    async def origin(self, project: ProjectId, source: str) -> str | ErrorMetadata | None:
        return self._error

    async def workflows(
        self,
        project: ProjectId,
        commit: str | None,
        branch: str,
        base: str,
        there: Sequence[Workflow],
    ) -> tuple[Workflow, ...] | ErrorMetadata:
        return self._error

    async def to_send(
        self, project: ProjectId, commit: str, there: Sequence[str], at: str | None
    ) -> ToSend | ErrorMetadata:
        return self._error

    async def packed(
        self, project: ProjectId, commit: str, there: Sequence[str]
    ) -> bytes | ErrorMetadata:
        return self._error

    async def stop(self, project: ProjectId) -> bool:
        return True

    async def running(self, project: ProjectId) -> bool:
        return False

    async def login_at(self) -> datetime | None:
        return None

    async def sweep(self) -> tuple[ProjectId, ...]:
        return ()

    async def forget(self, project: ProjectId) -> int:
        return 0


def _nothing_ran(error: ErrorMetadata) -> LegEnd:
    return LegEnd(session_id=None, text="", error=error, closed=True)


def _still_alive(end: LegEnd) -> LegEnd:
    """What it handed over is not taken: whatever is alive may go on changing it."""
    return LegEnd(
        session_id=end.session_id,
        text=end.text,
        error=_NOT_CLOSED,
        closed=False,
        declared_cost=end.declared_cost,
        choices=end.choices,
        windows=end.windows,
    )
