"""A server of the project's, tried on this Mac (M14.7, ADR 0084 §5).

A session starts one to try what it makes, and ELA starts the same line again on a new copy of the
commit to take its pictures. **The port is ELA's**, one of a fixed range, and it is opened in the
fence for that server alone. Before anybody goes there ELA asks the system who listens on it: a
process of that very fence, on ``127.0.0.1`` and nowhere else, or it is not a server of the
project's and nothing reaches it. No other command of a session listens anywhere.

**The kernel does not keep a server on this Mac alone**: to a fence, a port on every address is the
same as the port on ``127.0.0.1``, and another machine of the network would be answered (measured on
2026-12-26). So ELA goes on looking while the server is up, and ends one that is heard elsewhere,
or that has somebody on a connection it took there, though nobody listens for it any more.
"""

from __future__ import annotations

import asyncio
import random
import socket
from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import Final

from ela.infrastructure.machine.fences.ears import End, ends_at
from ela.infrastructure.machine.fences.shown import visible
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import Ran

__all__ = ["PORTS", "START_SECONDS", "Trial", "free_port"]

PORTS: Final = range(47_600, 47_700)
"""The ports of the trial servers: nothing of ELA's is there, and macOS gives none of them out by
itself."""
START_SECONDS: Final = 120.0
"""How long a server may take before it listens: the line may install what it needs first."""
LOOK_SECONDS: Final = 0.05
WAIT_SECONDS: Final = 0.5
WATCH_SECONDS: Final = 2.0
"""How long passes at most between a look and the next: at a server that has to listen, and at one
that is up. The first ones come close together."""
LOOKED_SECONDS: Final = 5.0
"""How long one look may take: past it nobody knows who listens, and the server is ended."""
STAYS_SECONDS: Final = 86_400.0
TOLD_BYTES: Final = 3_000

Listeners = Callable[[int], Awaitable[tuple[End, ...]]]


class _Until:
    """The stop of who started it, or the end of the need for it: whichever comes first."""

    def __init__(self, stop: Halt) -> None:
        self._stop = stop
        self.over = asyncio.Event()

    async def stopped(self) -> None:
        waits = [asyncio.ensure_future(one) for one in (self._stop.stopped(), self.over.wait())]
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for one in waits:
                one.cancel()


class Trial:
    """The trial server of one leg, or of one round of pictures: one at a time."""

    def __init__(
        self,
        shop: Workshop,
        *,
        listening: Listeners = ends_at,
        seconds: float = START_SECONDS,
    ) -> None:
        self._shop = shop
        self._listening = listening
        self._seconds = seconds
        self._until: _Until | None = None
        self._running: asyncio.Future[Ran] | None = None
        self._watching: asyncio.Future[None] | None = None
        self._port = 0
        self._one = asyncio.Lock()
        self._closed: str | None = None
        self.line: str | None = None
        """The line of the one that was started last and listened: what ELA runs again."""

    async def start(self, line: str, stop: Halt) -> str | None:
        """Start ``line`` in the place of the one before, and return when it listens: ``None``, or
        why there is no server. Two that are asked for together are one after the other: nobody
        would look at the first."""
        async with self._one:
            return await self._started(line, stop)

    async def _started(self, line: str, stop: Halt) -> str | None:
        await self.end()
        self._closed = None
        port = free_port()
        if port is None:
            return "no trial port is free on this Mac"
        self._port, self._until = port, _Until(stop)
        self._running = asyncio.ensure_future(
            self._shop.serve(line, self._until, port, seconds=STAYS_SECONDS, tail=TOLD_BYTES)
        )
        wrong = await self._until_it_listens(self._running)
        if wrong is None:
            self.line = line
            self._watching = asyncio.ensure_future(self._watched(self._running, self._until))
        else:
            await self.end()
        return wrong

    async def _watched(self, running: asyncio.Future[Ran], until: _Until) -> None:
        """While the server is up, whether it is still where it must be: if it is not, it is
        ended."""
        pause = LOOK_SECONDS
        while not running.done():
            wrong = await self._who()
            if wrong:
                self._closed = f"ELA ended it: {wrong}"
                until.over.set()
                return
            await asyncio.wait([running], timeout=pause)
            pause = min(pause * 1.5, WATCH_SECONDS)
        self._closed = f"it ended: {_how(running.result())}"

    def closed(self) -> str | None:
        """Why the server that listened is there no more, if nobody asked it to end: said once."""
        why, self._closed = self._closed, None
        return why

    async def _until_it_listens(self, running: asyncio.Future[Ran]) -> str | None:
        clock = asyncio.get_running_loop().time
        deadline, pause = clock() + self._seconds, LOOK_SECONDS
        while True:
            who = await self._who()
            if running.done():
                return f"it ended: {_how(running.result())}"
            if who is not None:
                return who or None
            if clock() >= deadline:
                return f"nobody listened on port $PORT of 127.0.0.1 in {self._seconds:.0f} seconds"
            await asyncio.wait([running], timeout=pause)
            pause = min(pause * 1.5, WAIT_SECONDS)

    async def _who(self) -> str | None:
        """``None`` when nobody listens on the port, nothing at all when it is this server and in
        the right place, and otherwise what is wrong."""
        try:
            async with asyncio.timeout(LOOKED_SECONDS):
                found = await self._listening(self._port)
        except OSError as error:  # and a look that took too long is one
            return f"nobody could say who listens there ({type(error).__name__})"
        for one in found:
            if not self._shop.is_the_server(one.pid):
                return "a program that is not this server listens there"
            if one.at != f"127.0.0.1:{self._port}":
                how = "it listens on" if one.listens else "somebody reached it at"
                return f"{how} {one.at}, and it must be on 127.0.0.1 and nowhere else"
        return "" if any(one.listens for one in found) else None

    async def port(self) -> int | None:
        """The port of the server, if it is still there and still the project's: asked of the system
        every time, because a port that is left is anybody's."""
        if self._running is None or self._running.done() or await self._who() != "":
            return None
        return self._port

    async def end(self) -> None:
        """The server is over, and what it started with it."""
        if self._running is None or self._until is None:
            return
        if self._watching is not None:
            self._watching.cancel()
        self._watching = None
        self._until.over.set()
        with suppress(Exception):
            await self._running
        self._running = self._until = None


def free_port() -> int | None:
    """A port of :data:`PORTS` nobody is on, whichever of the two addresses of this Mac it is on."""
    for port in random.sample(PORTS, len(PORTS)):  # noqa: S311 - two projects rarely ask for one
        if all(_is_free(*where, port) for where in _HERE):
            return port
    return None


_HERE: Final = ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1"))


def _is_free(family: socket.AddressFamily, address: str, port: int) -> bool:
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((address, port))
        except OSError:
            return False
    return True


def _how(ran: Ran) -> str:
    """How a server that should have stayed went, with the end of what it wrote."""
    ended = f"exit {ran.code}" if ran.code is not None else str(ran.failure or ran.ending)
    told = [visible(stream.tail) for stream in (ran.stdout, ran.stderr) if stream.tail]
    return "\n".join([ended, *told])
