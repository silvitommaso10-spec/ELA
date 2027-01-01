"""The Mac stays awake while something of a project goes (M14.7, ADR 0084 §8)."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine.fences.awake import CAFFEINATE, awake
from tests.awaited import first
from tests.infrastructure.machine.fences.support import script, until
from tests.machines import DARWIN, POSIX, needs


@needs(POSIX)
async def test_it_is_asked_for_ela_alone_and_let_go_at_the_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ELA_A_SECRET_OF_ELA", "a-secret")
    said = tmp_path / "said"
    line = f'echo "$$ $*" > {said}.new; env >> {said}.new; mv {said}.new {said}; exec sleep 30'
    async with awake(str(script(tmp_path / "caffeinate", line))):
        await until(said.is_file, "the program that keeps the Mac awake")
        began, *world = said.read_text(encoding="utf-8").splitlines()
        pid, *asked = began.split()
        assert asked == ["-i", "-w", str(os.getpid())]
        assert not any("ELA_" in one for one in world)
        os.kill(int(pid), 0)
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid), 0)


@needs(POSIX)
async def test_a_work_that_breaks_lets_it_go_and_says_what_broke(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="of the work"):
        async with awake(str(script(tmp_path / "caffeinate", "exec sleep 30"))):
            raise RuntimeError("of the work")


async def test_where_it_cannot_be_asked_the_work_goes_on(tmp_path: Path) -> None:
    done = False
    async with awake(str(tmp_path / "nobody")):
        done = True
    assert done


@needs(POSIX)
async def test_one_that_ended_by_itself_is_no_trouble(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When ELA lets it go it has ended, and the loop has put it away: who kills it finds nobody."""
    starts, started = asyncio.create_subprocess_exec, list[asyncio.subprocess.Process]()

    async def kept(*argv: str, **how: Any) -> asyncio.subprocess.Process:
        started.append(await starts(*argv, **how))
        return started[-1]

    monkeypatch.setattr(asyncio, "create_subprocess_exec", kept)
    async with awake(str(script(tmp_path / "caffeinate", "exit 1"))):
        (program,) = started
        assert await first(program.wait(), "the end of the program") == 1
        await asyncio.sleep(0)  # the turn in which the loop puts it away


def for_ela(listed: bytes) -> bool:
    """Whether macOS's list of who keeps it awake says that it is asked for this process. The list
    is of every program of the Mac: what another wrote badly is not this test's business."""
    told = listed.decode(errors="replace")
    ours = [one for one in told.split("pid ") if f"Process ID {os.getpid()}" in one]
    return any("caffeinate" in one and "PreventUserIdleSystemSleep" in one for one in ours)


OF_ANOTHER = b"""\
   pid 261(Another): [0x000f0252] 01:25:35 PreventUserIdleSystemSleep named: "Modalit\x88 accesa"
"""
"""A line of another program's, in the bytes of an old Mac's alphabet: ``pmset`` prints what each
program wrote, and one wrote this on 2026-12-30."""


def test_the_list_is_read_whatever_another_program_wrote_in_it() -> None:
    ours = (
        "   pid 262(caffeinate): [0x000f0253] 00:00:01 PreventUserIdleSystemSleep named: "
        '"caffeinate command-line tool"\n'
        f"\tDetails: caffeinate asserting on behalf of Process ID {os.getpid()}\n"
    ).encode()

    assert for_ela(OF_ANOTHER + ours)
    assert for_ela(ours + OF_ANOTHER)
    assert not for_ela(OF_ANOTHER)


@needs(DARWIN)
async def test_macos_knows_it_while_it_lasts() -> None:
    """The system's own list of who keeps it awake."""

    async def on_behalf_of_ela() -> bool:
        asks = await asyncio.create_subprocess_exec(
            "/usr/bin/pmset", "-g", "assertions", stdout=asyncio.subprocess.PIPE
        )
        return for_ela((await asks.communicate())[0])

    assert not await on_behalf_of_ela()
    async with awake(CAFFEINATE):
        async with asyncio.timeout(10):
            while not await on_behalf_of_ela():
                await asyncio.sleep(0.01)
    assert not await on_behalf_of_ela()
