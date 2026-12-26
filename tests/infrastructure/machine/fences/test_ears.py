"""Who listens on this Mac, as ``lsof`` says it (M14.7, ADR 0083 §8, ADR 0084 §5)."""

from __future__ import annotations

import asyncio
import os
import socket
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences import ears as module
from ela.infrastructure.machine.fences.ears import End, ends_at, listeners
from tests.infrastructure.machine.fences.support import script, until
from tests.machines import DARWIN_KERNEL, POSIX, needs

pytestmark = needs(POSIX)


async def test_the_program_that_looks_does_not_outlive_the_look(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    looking = tmp_path / "looking"
    written = f"echo $$ > {looking}.new; mv {looking}.new {looking}"  # whole, when it is there
    lsof = script(tmp_path / "lsof", f"{written}; exec sleep 60")
    monkeypatch.setattr(module, "LSOF", str(lsof))
    going = asyncio.ensure_future(listeners("-p", "7"))
    await until(looking.exists, "the program that looks")
    going.cancel()
    with pytest.raises(asyncio.CancelledError):
        await going
    pid = int(looking.read_text(encoding="utf-8"))

    def gone() -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        return False

    await until(gone, "its end")


async def test_who_listens_and_where_is_read_from_the_system(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer of ``lsof`` as it writes it, on any system: each place is of the program named
    last."""
    said = "p7\\nf3\\nn127.0.0.1:4100\\nf4\\nn*:4200\\np9\\nf3\\nn[::1]:4100\\n"
    asked = tmp_path / "asked"
    lsof = script(tmp_path / "lsof", f"echo \"$@\" > {asked}; printf '{said}'")
    monkeypatch.setattr(module, "LSOF", str(lsof))
    assert await listeners("-iTCP:4100") == (
        (7, "127.0.0.1:4100"),
        (7, "*:4200"),
        (9, "[::1]:4100"),
    )
    assert asked.read_text(encoding="utf-8") == "-nP -a -iTCP:4100 -sTCP:LISTEN -Fpn\n"


@needs(DARWIN_KERNEL)
async def test_and_the_system_says_it_of_a_real_listener() -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        assert (os.getpid(), f"127.0.0.1:{port}") in await listeners(f"-iTCP:{port}")
        assert (os.getpid(), f"127.0.0.1:{port}") in await listeners("-p", str(os.getpid()))
    assert await listeners(f"-iTCP:{port}") == ()


async def test_a_connection_has_two_ends_and_only_the_one_on_the_port_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    said = (
        "p7\\nf3\\nn127.0.0.1:4100\\nf5\\nn192.0.2.7:4100->192.0.2.9:51000\\n"
        "p9\\nf3\\nn127.0.0.1:51001->127.0.0.1:4100\\nf4\\nn127.0.0.1:14100->127.0.0.1:4100\\n"
    )
    asked = tmp_path / "asked"
    lsof = script(tmp_path / "lsof", f"echo \"$@\" > {asked}; printf '{said}'")
    monkeypatch.setattr(module, "LSOF", str(lsof))
    assert await ends_at(4100) == (
        End(7, "127.0.0.1:4100", listens=True),
        End(7, "192.0.2.7:4100", listens=False),
    )
    assert asked.read_text(encoding="utf-8") == "-nP -a -iTCP:4100 -Fpn\n"


@needs(DARWIN_KERNEL)
async def test_and_the_system_says_it_of_a_connection_nobody_listens_for_any_more() -> None:
    """A server that takes a connection and closes the door behind it: who asks only who listens
    sees nobody, and the connection is there all the same."""
    ours = os.getpid()
    server = socket.create_server(("127.0.0.1", 0))
    port = server.getsockname()[1]
    with socket.create_connection(("127.0.0.1", port)), server.accept()[0]:
        server.close()
        assert await listeners(f"-iTCP:{port}") == ()
        assert await ends_at(port) == (End(ours, f"127.0.0.1:{port}", listens=False),)
