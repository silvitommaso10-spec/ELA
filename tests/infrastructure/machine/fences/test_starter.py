"""A program is born stopped, and becomes the command only when the kernel knows its mark (M14.7,
ADR 0083 §2). Here the kernel is a table and the fence is none: what is proved is that ELA says the
word when it must and only then."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences.profile import Fence, FenceKind
from ela.infrastructure.machine.fences.starter import (
    NOT_HELD,
    FencedLauncher,
    asked,
    profile_text,
)
from ela.ports import Ending
from tests.infrastructure.machine.fences.support import (
    NEVER,
    ScriptedKernel,
    command,
    no_fence,
    script,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)
HEX = "0" * 32


def judge() -> Fence:
    return Fence(FenceKind.JUDGE, f"ela.fence.judge.{HEX}")


def archive(folder: Path) -> Fence:
    return Fence(FenceKind.ARCHIVE, f"ela.fence.archive.{HEX}", writes=(folder.resolve(),))


def launcher(
    folder: Path,
    kernel: ScriptedKernel,
    *,
    held: float = 5.0,
    stopping: asyncio.Event | None = None,
) -> FencedLauncher:
    return FencedLauncher(kernel, stopping or asyncio.Event(), sandbox=no_fence(folder), held=held)


async def test_a_command_of_a_held_fence_runs_with_what_was_typed_for_it(tmp_path: Path) -> None:
    ran = await launcher(tmp_path, ScriptedKernel()).run(
        judge(), command("/bin/cat", folder=tmp_path), NEVER, b"typed\n"
    )
    assert (ran.ending, ran.code, ran.stdout.head) == (Ending.EXITED, 0, b"typed\n")


async def test_no_command_begins_without_its_mark(tmp_path: Path) -> None:
    """The mark never comes: the program is killed while it waits, and leaves nothing."""
    kernel = ScriptedKernel()
    kernel.lost = True
    sign = tmp_path / "sign"
    ran = await launcher(tmp_path, kernel, held=0.05).run(
        judge(), command("/usr/bin/touch", str(sign), folder=tmp_path), NEVER
    )
    assert ran.ending is Ending.NOT_STARTED
    assert ran.failure == NOT_HELD
    assert not sign.exists()


async def test_the_mark_is_waited_for_while_the_fence_is_being_put_on(tmp_path: Path) -> None:
    kernel = ScriptedKernel()
    kernel.after = 3
    ran = await launcher(tmp_path, kernel).run(
        judge(), command("/bin/echo", "here", folder=tmp_path), NEVER
    )
    assert ran.stdout.head == b"here\n"


async def test_a_profile_the_system_refuses_starts_nothing_and_says_its_words(
    tmp_path: Path,
) -> None:
    kernel = ScriptedKernel()
    kernel.lost = True
    refusing = str(script(tmp_path / "refusing", "echo 'unbound variable' >&2; exit 65"))
    held = FencedLauncher(kernel, asyncio.Event(), sandbox=refusing)
    ran = await held.run(judge(), command("/bin/echo", folder=tmp_path), NEVER)
    assert ran.ending is Ending.NOT_STARTED
    assert ran.failure == f"{NOT_HELD}: unbound variable"


@pytest.mark.parametrize("sandbox", ["/nowhere/sandbox-exec"])
async def test_a_mac_without_sandbox_exec_starts_nothing(tmp_path: Path, sandbox: str) -> None:
    held = FencedLauncher(ScriptedKernel(), asyncio.Event(), sandbox=sandbox)
    ran = await held.run(judge(), command("/bin/echo", folder=tmp_path), NEVER)
    assert ran.ending is Ending.NOT_STARTED
    assert str(ran.failure).startswith("FileNotFoundError")
    why = await held.proved(judge(), command("/bin/cat", folder=tmp_path), (), ())
    assert str(why).startswith("FileNotFoundError")


async def test_a_zero_byte_in_an_argument_is_a_refusal_and_not_a_fall(tmp_path: Path) -> None:
    ran = await launcher(tmp_path, ScriptedKernel()).run(
        judge(), command("/bin/cat", "a\0b", folder=tmp_path), NEVER
    )
    assert ran.ending is Ending.NOT_STARTED
    assert "null byte" in str(ran.failure)


async def test_a_command_of_a_fence_with_no_shell_is_started_at_once(tmp_path: Path) -> None:
    ran = await launcher(tmp_path, ScriptedKernel()).run(
        archive(tmp_path), command("/bin/cat", folder=tmp_path), NEVER, b"objects"
    )
    assert (ran.ending, ran.stdout.head) == (Ending.EXITED, b"objects")


async def test_and_is_killed_if_the_kernel_does_not_know_it(tmp_path: Path) -> None:
    kernel = ScriptedKernel()
    kernel.lost = True
    ran = await launcher(tmp_path, kernel, held=0.05).run(
        archive(tmp_path), command("/bin/sleep", "30", folder=tmp_path), NEVER
    )
    assert (ran.ending, ran.failure) == (Ending.NOT_STARTED, NOT_HELD)


async def test_one_that_ended_before_the_kernel_could_say_is_taken_for_what_it_is(
    tmp_path: Path,
) -> None:
    kernel = ScriptedKernel()
    kernel.lost = True
    ran = await launcher(tmp_path, kernel).run(
        archive(tmp_path), command("/usr/bin/true", folder=tmp_path), NEVER
    )
    assert (ran.ending, ran.code) == (Ending.EXITED, 0)


async def test_ela_that_is_closing_starts_nothing(tmp_path: Path) -> None:
    stopping = asyncio.Event()
    stopping.set()
    ran = await launcher(tmp_path, ScriptedKernel(), stopping=stopping).run(
        judge(), command("/bin/echo", folder=tmp_path), NEVER
    )
    assert ran.ending is Ending.STOPPED


async def test_a_cancelled_command_is_killed_while_it_waits(tmp_path: Path) -> None:
    kernel = ScriptedKernel()
    kernel.after = 10**9
    seen: list[int] = []
    holds = kernel.holds
    kernel.holds = lambda pid, mark: (seen.append(pid), holds(pid, mark))[1]  # type: ignore[method-assign]
    going = asyncio.ensure_future(
        launcher(tmp_path, kernel).run(judge(), command("/bin/cat", folder=tmp_path), NEVER)
    )
    while not seen:
        await asyncio.sleep(0.005)
    going.cancel()
    with pytest.raises(asyncio.CancelledError):
        await going
    with pytest.raises(ProcessLookupError):
        os.kill(seen[0], 0)


async def test_a_fence_is_proved_by_what_is_shut_and_by_what_is_open(tmp_path: Path) -> None:
    kernel = ScriptedKernel()
    held = launcher(tmp_path, kernel)
    shut = (("mach-lookup", "name", "com.apple.SecurityServer"),)
    open_ = (("file-read-data", "path", "/h/copy"),)
    waiting = command("/bin/cat", folder=tmp_path)
    assert await held.proved(judge(), waiting, shut, open_) is None  # type: ignore[arg-type]
    kernel.wrong = {"com.apple.SecurityServer"}
    why = await held.proved(judge(), waiting, shut, open_)  # type: ignore[arg-type]
    assert why == "mach-lookup com.apple.SecurityServer is open in the fence"
    kernel.wrong = {"/h/copy"}
    why = await held.proved(judge(), waiting, shut, open_)  # type: ignore[arg-type]
    assert why == "file-read-data /h/copy is shut in the fence"


async def test_a_fence_the_kernel_does_not_know_is_not_proved(tmp_path: Path) -> None:
    kernel = ScriptedKernel()
    kernel.lost = True
    held = launcher(tmp_path, kernel, held=0.05)
    assert await held.proved(judge(), command("/bin/cat", folder=tmp_path), (), ()) == NOT_HELD


def test_nothing_asked_is_nothing_wrong() -> None:
    assert asked(ScriptedKernel(), 1, (), ()) is None


def test_the_text_for_who_is_not_started_here_is_the_fence_s_own() -> None:
    assert profile_text(judge()).endswith(f'(global-name "ela.fence.judge.{HEX}"))\n')
