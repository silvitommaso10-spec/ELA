"""How a program begins inside a fence (M14.7, ADR 0083 §2).

**Born stopped.** What starts is a line of shell that waits for one word: it is already in the
fence, and it has not become the command yet. ELA asks the kernel whether it holds the mark, and
only then says the word; without the mark it is killed, and no instruction of the command has run.
The profile is handed to ``sandbox-exec`` **as text**, from memory: there is no file a full disk
could cut short, and none to swap between the writing and the start.

**Only the hands, the server and the judge have a shell to wait in.** A git or an installer that can
reach one can run anything its fence lets it, so opening one in the other fences to be able to wait
would take a barrier down. They are held otherwise: :meth:`FencedLauncher.proved` starts a program
of that very fence that only waits, with that very text, and asks the kernel before anything real is
started; and what is started is asked for its mark while it runs, and killed if it has none. A git
that needs one folder more — the copy it makes, the repository it reads — is another text, and is
proved with it.
"""

from __future__ import annotations

import asyncio
import signal
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from typing import Final, Protocol, cast

from ela.infrastructure.machine.fences.kernel import Question
from ela.infrastructure.machine.fences.profile import Fence, FenceKind, profile
from ela.infrastructure.machine.launcher import Halt, Kept, Watching, launched, watched
from ela.ports import Command, Ending, Ran

__all__ = ["HELD_SECONDS", "NOT_HELD", "SANDBOX_EXEC", "FencedLauncher", "Kernel", "profile_text"]

SANDBOX_EXEC: Final = "/usr/bin/sandbox-exec"
HELD_SECONDS: Final = 5.0
"""How long the kernel is asked for the mark of a program that was just started: milliseconds on a
quiet Mac; past it the program is killed, and nothing began."""
LOOK_SECONDS: Final = 0.001
NOT_HELD: Final = "the fence did not hold: the kernel does not know its mark"
WORD: Final = b"go\n"
_WAITS: Final = 'IFS= read -r word && [ "$word" = go ] && exec "$@"'
_WITH_A_SHELL: Final = frozenset({FenceKind.HANDS, FenceKind.SERVER, FenceKind.JUDGE})
REAP_SECONDS: Final = 2.0
STDERR_MOST: Final = 1_000_000
"""What is kept of the errors of a command whose output is a whole bundle."""


def profile_text(fence: Fence) -> str:
    """The profile of ``fence`` as ``sandbox-exec -p`` takes it, for the two programs that are not
    started by :class:`FencedLauncher`: Claude Code in a session, which the SDK starts, and in a
    login, which has the user's terminal. ELA asks the kernel about both before it trusts them."""
    return profile(fence)


class Kernel(Protocol):
    """What the starter asks: :class:`~ela.infrastructure.machine.fences.kernel.Seatbelt`."""

    def holds(self, pid: int, mark: str) -> bool:
        """Whether ``pid`` is in the fence of ``mark``."""

    def may(self, pid: int, question: Question) -> bool:
        """Whether the kernel would let ``pid`` do this."""


class FencedLauncher:
    """Starts a command inside a fence, or does not start it."""

    __slots__ = ("_held", "_kernel", "_sandbox", "_stopping")

    def __init__(
        self,
        kernel: Kernel,
        stopping: asyncio.Event,
        *,
        sandbox: str = SANDBOX_EXEC,
        held: float = HELD_SECONDS,
    ) -> None:
        self._kernel = kernel
        self._stopping = stopping
        self._sandbox = sandbox
        self._held = held

    async def run(self, fence: Fence, command: Command, stop: Halt, typed: bytes = b"") -> Ran:
        """``command`` inside ``fence``, with ``typed`` on its input and nothing else of ELA's.
        :attr:`Ending.NOT_STARTED` when the kernel does not know the mark: nothing has run."""
        if self._stopping.is_set():
            return Ran(Ending.STOPPED)
        waits = fence.kind in _WITH_A_SHELL
        argv = ("/bin/sh", "-c", _WAITS, "waits", *command.argv) if waits else command.argv
        try:
            transport, watching = await self._start(fence, argv, command)
        except (OSError, ValueError) as refused:  # a zero byte in an argument is a ValueError
            return Ran(Ending.NOT_STARTED, failure=f"{type(refused).__name__}: {refused}")
        held = asyncio.ensure_future(self._is_held(transport, watching, fence.mark))
        try:
            if waits and await held is not True:
                await _killed(transport, watching)
                return Ran(Ending.NOT_STARTED, failure=await _said(watching, NOT_HELD))
            typing = cast(asyncio.WriteTransport, transport.get_pipe_transport(0))
            typing.write((WORD if waits else b"") + typed)
            typing.write_eof()
            ran = await watched(transport, watching, command, stop, self._stopping)
            if not waits and await held is False:
                return Ran(Ending.NOT_STARTED, failure=await _said(watching, NOT_HELD))
            return ran
        except asyncio.CancelledError:
            await _killed(transport, watching)
            raise
        finally:
            held.cancel()
            transport.close()

    async def proved(
        self, fence: Fence, waiting: Command, shut: Sequence[Question], open_: Sequence[Question]
    ) -> str | None:
        """Whether ``fence`` holds, asked of the kernel about ``waiting`` — a program of the fence
        that only reads its input —: the mark, every question of ``shut`` refused, every one of
        ``open_`` granted. ``None`` if so, else what is not as it must be, in ELA's words."""
        try:
            transport, watching = await self._start(fence, waiting.argv, waiting)
        except OSError as refused:
            return f"{type(refused).__name__}: {refused}"
        try:
            held = await self._is_held(transport, watching, fence.mark)
            if held is None:  # ELA's git, on a Mac without the developer tools
                gone = f"{Path(waiting.argv[0]).name} ended before the kernel could be asked"
                return await _said(watching, gone)
            if not held:
                return await _said(watching, NOT_HELD)
            return asked(self._kernel, transport.get_pid(), shut, open_)
        finally:
            await _killed(transport, watching)
            transport.close()

    async def _start(
        self, fence: Fence, argv: Sequence[str], command: Command
    ) -> tuple[asyncio.SubprocessTransport, Watching]:
        """The program of ``argv`` in ``fence``, or nothing of it: a git and an installer begin at
        once and have children, so one that is cancelled while it starts is emptied as a command of
        the terminal is (:func:`~ela.infrastructure.machine.launcher.launched`)."""
        loop = asyncio.get_running_loop()
        stdout = Kept(command.head, command.tail)
        stderr = Kept(min(command.head, STDERR_MOST), command.tail)
        launch = loop.subprocess_exec(
            lambda: Watching(loop, stdout, stderr),
            self._sandbox,
            "-p",
            profile(fence),
            *argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=dict(command.environment),
            cwd=command.folder,
            start_new_session=True,
        )
        return await launched(launch, command.grace)

    async def _is_held(
        self, transport: asyncio.SubprocessTransport, watching: Watching, mark: str
    ) -> bool | None:
        """Whether the program is in its fence, asked until it is or :data:`HELD_SECONDS` have
        passed — then it is killed, and the answer is no. ``None`` for one that ended before the
        kernel could say: a command as short as ``git init``, in a fence proved a moment before."""
        clock = asyncio.get_running_loop().time
        deadline = clock() + self._held
        while not watching.exited.done():
            if self._kernel.holds(transport.get_pid(), mark):
                return True
            if clock() >= deadline:
                transport.kill()
                return False
            await asyncio.sleep(LOOK_SECONDS)
        return None


def asked(
    kernel: Kernel, pid: int, shut: Sequence[Question], open_: Sequence[Question]
) -> str | None:
    """The first question the kernel answers otherwise than the fence must, or ``None``."""
    for questions, wanted in ((shut, False), (open_, True)):
        for question in questions:
            if kernel.may(pid, question) is not wanted:
                operation, _, argument = question
                return f"{operation} {argument} is {'shut' if wanted else 'open'} in the fence"
    return None


async def _killed(transport: asyncio.SubprocessTransport, watching: Watching) -> None:
    with suppress(ProcessLookupError):
        transport.send_signal(signal.SIGKILL)
    with suppress(TimeoutError):
        await asyncio.wait_for(asyncio.shield(watching.exited), REAP_SECONDS)


async def _said(watching: Watching, why: str) -> str:
    """``why`` a program did not begin, with its own words when it had any — the ones of
    ``sandbox-exec`` when it refused the profile —: they may arrive after its end."""
    with suppress(TimeoutError):
        await asyncio.wait_for(asyncio.shield(watching.closed), REAP_SECONDS)
    said = watching.stderr.captured().head.decode(errors="replace").strip()
    return f"{why}: {said[:300]}" if said else why
