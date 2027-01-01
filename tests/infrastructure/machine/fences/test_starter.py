"""A program is born stopped, and becomes the command only when the kernel knows its mark (M14.7,
ADR 0083 §2). Here the kernel is a table and the fence is none: what is proved is that ELA says the
word when it must and only then."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine.fences import starter
from ela.infrastructure.machine.fences.profile import Fence, FenceKind
from ela.infrastructure.machine.fences.starter import (
    _WAITS,
    NOT_HELD,
    WORD,
    FencedLauncher,
    asked,
    profile_text,
)
from ela.ports import Ending
from tests.awaited import AN_HOUR, clock_in_hand, first, let_go
from tests.infrastructure.machine import test_launcher as born
from tests.infrastructure.machine.fences.support import (
    NEVER,
    ScriptedKernel,
    command,
    no_fence,
    script,
    until,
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
    held = FencedLauncher(kernel, asyncio.Event(), sandbox=refusing, held=float("inf"))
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


async def test_and_is_killed_if_the_kernel_does_not_know_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When the seconds the kernel is given are over, and neither before, nor when the program has
    done what it does, nor at the limit of its command. Those seconds are an hour here, and the
    clock of the loop is the test's (M9.12: the program slept a second, and a kill that came later
    than that was red whoever was late)."""
    kernel, moves_on = ScriptedKernel(), clock_in_hand()
    kernel.lost = True
    seen, holds = list[int](), kernel.holds

    def looked(pid: int, mark: str) -> bool:
        seen.append(pid)
        return holds(pid, mark)

    monkeypatch.setattr(kernel, "holds", looked)
    sleeps = str(script(tmp_path / "long", "exec sleep 60"))
    long = command(sleeps, folder=tmp_path, timeout=9 * AN_HOUR)
    running = asyncio.create_task(
        launcher(tmp_path, kernel, held=AN_HOUR).run(archive(tmp_path), long, NEVER)
    )
    try:
        await first(until(lambda: seen, "a look"), "ELA asking the kernel", running)
        moves_on(AN_HOUR / 2)
        before = len(seen)
        more = until(lambda: len(seen) >= before + 2, "two looks")
        await first(more, "ELA asking twice more at half of them", running)
        moves_on(AN_HOUR / 2)
        ran = await first(running, "the end of the program")
    finally:
        await let_go(running)
    assert (ran.ending, ran.failure) == (Ending.NOT_STARTED, NOT_HELD)
    with pytest.raises(ProcessLookupError):
        os.kill(seen[0], 0)


async def test_a_command_whose_ela_went_away_before_the_word_does_not_begin(
    tmp_path: Path,
) -> None:
    """ELA can die between a program that waits and the word it waits for. Its input ends then, and
    a program nobody has proved the fence of must not begin."""
    for said, wanted in ((b"", False), (b"no\n", False), (WORD, True)):
        sign = tmp_path / f"sign-{len(said)}"
        waits = await asyncio.create_subprocess_exec(
            *("/bin/sh", "-c", _WAITS, "waits", "/usr/bin/touch", str(sign)),
            stdin=asyncio.subprocess.PIPE,
        )
        await waits.communicate(said)
        assert sign.exists() is wanted


async def test_one_that_ended_before_the_kernel_could_say_is_taken_for_what_it_is(
    tmp_path: Path,
) -> None:
    """ELA here never gives up: the program ends first however slow the Mac is with a program it
    has not seen before — four seconds and a half, on 2026-12-25, with three more suites going."""
    kernel = ScriptedKernel()
    kernel.lost = True
    ran = await launcher(tmp_path, kernel, held=float("inf")).run(
        archive(tmp_path), command("/usr/bin/true", folder=tmp_path), NEVER
    )
    assert (ran.ending, ran.code) == (Ending.EXITED, 0)


async def test_the_errors_of_a_command_that_answers_a_lot_have_a_most_of_their_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The work of a session comes out on an output of two hundred million bytes at most: what a
    session writes beside it is not kept as far as that."""
    monkeypatch.setattr(starter, "STDERR_MOST", 10)
    both = 'printf "%020d" 0; printf "%020d" 0 >&2'
    ran = await launcher(tmp_path, ScriptedKernel()).run(
        judge(), command("/bin/sh", "-c", both, folder=tmp_path, head=1_000), NEVER
    )
    assert (len(ran.stdout.head), len(ran.stderr.head), ran.stderr.total) == (20, 10, 20)


async def test_ela_that_is_closing_starts_nothing(tmp_path: Path) -> None:
    stopping = asyncio.Event()
    stopping.set()
    held = FencedLauncher(ScriptedKernel(), stopping, sandbox="/nowhere/sandbox-exec")
    ran = await held.run(judge(), command("/bin/echo", folder=tmp_path), NEVER)
    assert ran.ending is Ending.STOPPED  # and not «there is no such program»: nobody looked for it


async def test_a_cancelled_command_is_killed_while_it_waits(tmp_path: Path) -> None:
    kernel = ScriptedKernel()
    kernel.after = 10**9
    seen: list[int] = []
    holds = kernel.holds
    kernel.holds = lambda pid, mark: (seen.append(pid), holds(pid, mark))[1]  # type: ignore[method-assign]
    going = asyncio.ensure_future(
        launcher(tmp_path, kernel).run(judge(), command("/bin/cat", folder=tmp_path), NEVER)
    )
    await until(lambda: seen, "the first question to the kernel")
    going.cancel()
    with pytest.raises(asyncio.CancelledError):
        await going
    with pytest.raises(ProcessLookupError):
        os.kill(seen[0], 0)


# Cancelled while it starts (M13.2b, answer 225) ---------------------------------------------------

leftovers = born.leftovers


def starting(
    folder: Path,
    leftovers: list[int],
    monkeypatch: pytest.MonkeyPatch,
    cancelled: Callable[[Callable[[], asyncio.Task[Any]]], None],
) -> asyncio.Task[Any]:
    """A program of a fence with no shell to wait in, which is itself at once and has a child of its
    own; ``cancelled`` is called with it **inside its launch**, that has not come back yet."""
    pids = folder / "pids"

    def there() -> None:
        leftovers.extend(born.said_by(pids))
        cancelled(lambda: running)

    born.at_the_launch(monkeypatch, there)
    what = command(*born.python(born.grandchild(pids)), folder=folder)
    running = asyncio.create_task(
        launcher(folder, ScriptedKernel()).run(archive(folder), what, NEVER)
    )
    return running


@pytest.mark.parametrize("turns", range(10))
async def test_a_command_cancelled_while_it_starts_in_a_fence_leaves_nothing_alive(
    tmp_path: Path, leftovers: list[int], monkeypatch: pytest.MonkeyPatch, turns: int
) -> None:
    """As for the commands of the terminal, at every turn the loop takes to bring the launch back:
    the cancellation goes out, and the group is **already** empty. A git and an installer begin at
    once, because their fence has no shell in it, and have children of their own."""
    running = starting(
        tmp_path, leftovers, monkeypatch, lambda task: born.cancel_after(turns, task)
    )
    try:
        await asyncio.wait({running}, timeout=born.HELD)
        assert running.done(), "the cancelled command never came back"
        child, grand = leftovers
        assert born.gone(child), "the group outlived the cancelled command"
        assert born.gone_pid(grand), "the grandchild outlived the cancelled command"
        assert running.cancelled(), "the cancellation goes out as it came"
    finally:
        await born.over(running, leftovers)


@pytest.mark.parametrize("between", [2, 5, 8])
async def test_a_command_cancelled_twice_while_it_starts_in_a_fence_is_emptied_all_the_same(
    tmp_path: Path, leftovers: list[int], monkeypatch: pytest.MonkeyPatch, between: int
) -> None:
    """Who cancels again is not made to wait, and the group is emptied after the command is gone."""

    def twice(task: Callable[[], asyncio.Task[Any]]) -> None:
        born.cancel_after(0, task)
        born.cancel_after(between, task)

    async def nobody_left() -> None:
        while not (born.gone(leftovers[0]) and born.gone_pid(leftovers[1])):
            await asyncio.sleep(0.02)

    running = starting(tmp_path, leftovers, monkeypatch, twice)
    try:
        await asyncio.wait({running}, timeout=born.HELD)
        assert running.cancelled(), "the cancellation goes out as it came"
        await first(nobody_left(), "the end of the group of a command cancelled twice")
    finally:
        await born.over(running, leftovers)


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


async def test_a_program_that_is_gone_before_it_is_asked_about_proves_nothing_and_says_why(
    tmp_path: Path,
) -> None:
    """As ELA's git on a Mac without the developer tools: nothing starts, and what is said is not
    that a fence does not hold."""
    kernel = ScriptedKernel()
    kernel.lost = True
    gone = script(tmp_path / "gone", "echo 'no developer tools here' >&2; exit 1")
    held = launcher(tmp_path, kernel, held=float("inf"))
    why = await held.proved(archive(tmp_path), command(str(gone), folder=tmp_path), (), ())
    assert why == "gone ended before the kernel could be asked: no developer tools here"


async def test_a_fence_the_kernel_does_not_know_is_not_proved(tmp_path: Path) -> None:
    kernel = ScriptedKernel()
    kernel.lost = True
    held = launcher(tmp_path, kernel, held=0.05)
    assert await held.proved(judge(), command("/bin/cat", folder=tmp_path), (), ()) == NOT_HELD


def test_nothing_asked_is_nothing_wrong() -> None:
    assert asked(ScriptedKernel(), 1, (), ()) is None


def test_the_text_for_who_is_not_started_here_is_the_fence_s_own() -> None:
    assert profile_text(judge()).endswith(f'(global-name "ela.fence.judge.{HEX}"))\n')
