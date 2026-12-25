"""The proxy of a fence, started and ended by ELA (M14.7, ADR 0083 §4): see ``proxy.py``."""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Final

__all__ = ["PROGRAM", "PROVIDER_HOSTS", "WayOut", "way_out"]

PROGRAM: Final = Path(__file__).with_name("proxy.py")
START_SECONDS: Final = 10.0
PROVIDER_HOSTS: Final = ("api.anthropic.com", "claude.ai", "platform.claude.com")
"""Where a session and a login go: the model, the login, the exchange of its code."""


class WayOut:
    """A proxy that is running: its port, and the hosts it was asked for and did not serve."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.refused: list[str] = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def note(self, line: bytes) -> None:
        with suppress(ValueError, KeyError, TypeError):
            said = json.loads(line)
            if said["what"] != "reached":
                self.refused.append(f"{said['host']} ({said['what']})")


@asynccontextmanager
async def way_out(
    hosts: Sequence[str], *, program: Sequence[str] | None = None
) -> AsyncIterator[WayOut]:
    """A proxy that lets through ``hosts``, for as long as the block lasts. :class:`OSError` if it
    does not start."""
    argv = (sys.executable, "-I", str(PROGRAM)) if program is None else tuple(program)
    process = await asyncio.create_subprocess_exec(
        *argv,
        *hosts,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        start_new_session=True,
    )
    assert process.stdout is not None
    listening: asyncio.Task[None] | None = None
    try:
        try:
            first = await asyncio.wait_for(process.stdout.readline(), START_SECONDS)
            running = WayOut(int(first))
        except (TimeoutError, ValueError):
            raise OSError("the proxy of the fence did not start") from None
        listening = asyncio.ensure_future(_listen(process.stdout, running))
        yield running
    finally:
        with suppress(ProcessLookupError):
            process.kill()
        await process.wait()
        if listening is not None:
            await listening


async def _listen(stdout: asyncio.StreamReader, running: WayOut) -> None:
    async for line in stdout:
        running.note(line)
