"""How much of the Mac a command may take (M14.7, ADR 0084 §8; decision 99): the rule and its
numbers, a command that is ended with its reason, and that nothing of it is left."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from ela.executive.ground import DISK_LEAST
from ela.infrastructure.machine.fences import measure as module
from ela.infrastructure.machine.fences.gestures import _told
from ela.infrastructure.machine.fences.measure import Mac, Measure, every, this_mac
from ela.infrastructure.machine.fences.profile import FenceKind
from ela.ports import Ending, Ran
from tests.infrastructure.machine.fences.support import (
    GIGA,
    NEVER,
    WIDE,
    Bench,
    ScriptedKernel,
    bench,
    no_fence,
    until,
)
from tests.machines import POSIX, needs

MARK = "ela.fence.hands." + "0" * 32
MINE = 1_000
"""In the tables of these tests, who has this number or a higher one is in the fence."""


class Crowd:
    """The kernel as a table of who there is, each with the memory it holds."""

    def __init__(self, there: Mapping[int, int]) -> None:
        self.there = dict(there)
        self.asked: list[int] = []

    def pids(self) -> list[int]:
        return list(self.there)

    def holds(self, pid: int, mark: str) -> bool:
        assert mark == MARK
        self.asked.append(pid)
        return pid >= MINE

    def footprint(self, pid: int) -> int:
        return self.there[pid]


class Disk:
    def __init__(self, free: int) -> None:
        self.now = free

    def __call__(self, _: Path) -> int:
        return self.now


def measured(
    there: Mapping[int, int] | None = None, *, free: int = 100 * GIGA, processes: int = 2_000
) -> tuple[Measure, Crowd, Disk]:
    crowd, disk = Crowd({} if there is None else there), Disk(free)
    mac = Mac(memory=16 * GIGA, processes=processes, free=disk)
    return Measure(crowd, MARK, mac, Path("/"), disk_least=DISK_LEAST), crowd, disk


# The rule and its numbers -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("memory", "processes"), [(16 * GIGA, 2_000), (64 * GIGA, 1_500), (12 * GIGA, 4_000)]
)
def test_what_is_left_is_the_double_of_what_is_taken_before_the_end(
    memory: int, processes: int
) -> None:
    """The half that is the user's holds twice what the fastest command takes from a look to its
    end; and a longer wait would not: the interval is the longest there is."""
    gone = every(memory, processes) + module.END_SECONDS
    rooms = (
        (memory / 2) / (2 * module.MEMORY_SPEED),
        (processes / 2) / (2 * module.PROCESS_SPEED),
    )
    assert gone == pytest.approx(min(rooms))


def test_the_wait_is_never_more_than_a_second_nor_less_than_a_look_is_worth() -> None:
    assert every(10_000 * GIGA, 10_000_000) == module.MOST_SECONDS == 1.0
    assert every(16 * GIGA, 0) == every(GIGA, 2_000) == module.LEAST_SECONDS


def test_the_disk_keeps_the_gigabyte_and_the_double_above_it() -> None:
    this, _, disk = measured()
    must = DISK_LEAST + 2 * module.DISK_SPEED * (this.wait + module.END_SECONDS)
    disk.now = int(must) + 1
    assert this.too_much() is None
    disk.now = int(must) - 1
    assert "free on the disk" in str(this.too_much())


def test_with_little_above_the_gigabyte_a_command_may_take_half_of_it() -> None:
    """Nobody is ended for a disk that was nearly full before."""
    this, _, disk = measured(free=DISK_LEAST + 200_000_000)
    assert this.too_much() is None
    disk.now = DISK_LEAST + 100_000_001
    assert this.too_much() is None
    disk.now = DISK_LEAST + 99_999_999
    assert "0.1" not in str(this.too_much()) and "1.1 GB" in str(this.too_much())


def test_under_the_gigabyte_what_ela_puts_away_can_still_be_written() -> None:
    """Nothing begins there, but the last gesture of a leg does, and it is to save the work."""
    this, _, disk = measured(free=DISK_LEAST - 200_000_000)
    assert this.too_much() is None
    disk.now = 400_000_001
    assert this.too_much() is None
    disk.now = 399_999_999
    assert "free on the disk" in str(this.too_much())


# Whose it is ------------------------------------------------------------------------------------


def test_the_commands_of_every_project_share_one_half() -> None:
    """Two that hold half each would leave nothing: the one that holds the most is ended."""
    other = MARK[:-1] + "1"

    class Two(Crowd):
        def holds(self, pid: int, mark: str) -> bool:
            return pid >= MINE and (pid >= 2 * MINE) is (mark == other)

    crowd, disk = Two({}), Disk(100 * GIGA)
    mac = Mac(memory=16 * GIGA, processes=1_000, free=disk)
    one, two = (
        Measure(crowd, mark, mac, Path("/"), disk_least=DISK_LEAST) for mark in (MARK, other)
    )
    crowd.there |= {MINE: 5 * GIGA, 2 * MINE: 4 * GIGA}
    assert one.too_much() is None and two.too_much() is None, "seen by nobody together yet"
    assert str(one.too_much()) == (
        "ELA's commands held 9.0 GB of memory together, this one the most, and may hold 8.0 GB"
    )
    assert two.too_much() is None
    del crowd.there[MINE]
    one.over()
    crowd.there[2 * MINE] = 7 * GIGA
    assert two.too_much() is None
    crowd.there |= {2 * MINE + at: 0 for at in range(1, 400)}
    third = Measure(crowd, MARK, mac, Path("/"), disk_least=DISK_LEAST)
    assert two.too_much() is None
    crowd.there |= {MINE + at: 0 for at in range(200)}
    assert third.too_much() is None
    assert "600 programs at once together" in str(two.too_much())


def test_all_the_programs_of_the_fence_count_together_and_nobody_else() -> None:
    this, crowd, _ = measured({1: 90 * GIGA})
    crowd.there |= {2: 90 * GIGA, MINE: 5 * GIGA, MINE + 1: 3 * GIGA}
    assert this.too_much() is None, "8 of 16 is the half, and not more than it"
    crowd.there[MINE + 2] = 1
    assert str(this.too_much()) == "it held 8.0 GB of memory, and may hold 8.0 GB"


def test_one_that_was_in_the_fence_before_the_command_counts_too() -> None:
    this, crowd, _ = measured({MINE: 7 * GIGA})
    crowd.there[MINE + 1] = 2 * GIGA
    assert "9.0 GB" in str(this.too_much())


def test_the_processes_are_half_of_what_the_user_still_had() -> None:
    before = {pid: 0 for pid in range(1, 901)}
    this, crowd, _ = measured(before, processes=1_000)
    crowd.there |= {MINE + one: 0 for one in range(50)}
    assert this.too_much() is None
    crowd.there[MINE + 50] = 0
    assert this.too_much() == "it was 51 programs at once, and may be 50"


def test_who_was_there_before_is_asked_about_once_and_a_number_that_comes_back_again() -> None:
    this, crowd, _ = measured({1: 0, 2: 0})
    assert sorted(crowd.asked) == [1, 2]
    this.own()
    assert sorted(crowd.asked) == [1, 2]
    del crowd.there[2]
    this.own()
    crowd.there[2] = 0
    this.own()
    assert crowd.asked.count(2) == 2


def test_one_that_is_gone_is_nobody_s_any_more() -> None:
    this, crowd, _ = measured()
    crowd.there[MINE] = GIGA
    assert this.own() == {MINE}
    crowd.there.clear()
    assert this.own() == set()


async def test_what_cannot_be_looked_at_is_too_much() -> None:
    def broken(_: Path) -> int:
        raise OSError("no such volume")

    this, _, _ = measured()
    this._mac = Mac(16 * GIGA, 2_000, broken)
    assert await this.passed() == "ELA could not see how much it takes (OSError)"


@needs(POSIX)
def test_this_mac_is_read_from_the_system(tmp_path: Path) -> None:
    this = this_mac()
    assert this.memory > GIGA and this.processes > 100 and this.free(tmp_path) > 0


# A command that is ended ------------------------------------------------------------------------

HOG = 'echo $$ > "$1.new"; mv "$1.new" "$1"; exec sleep 30'


def a_shop(tmp_path: Path) -> tuple[Bench, ScriptedKernel, Path]:
    """A project whose kernel knows, as the fence's, the program that wrote its number."""
    kernel, pid = ScriptedKernel(), tmp_path / "pid"
    made = bench(tmp_path, kernel, sandbox=no_fence(tmp_path / "bin"))
    assert made.shop.prepare() is None

    def crowd() -> Mapping[int, int]:
        return {int(pid.read_text()): 40 * GIGA} if pid.is_file() else {}

    async def close(*marks: str, within: float = 0) -> bool:
        kernel.closed.append(marks)
        for one in crowd():
            with contextlib.suppress(ProcessLookupError):
                os.kill(one, signal.SIGKILL)
        pid.unlink(missing_ok=True)
        return True

    kernel.crowd = crowd
    kernel.close = close  # type: ignore[method-assign]
    return made, kernel, pid


def hands(made: Bench) -> tuple[str, ...]:
    return (made.shop.mark(FenceKind.HANDS),)


@needs(POSIX)
async def test_a_command_that_takes_too_much_is_ended_and_the_session_is_told_why(
    tmp_path: Path,
) -> None:
    made, kernel, pid = a_shop(tmp_path)
    ran = await made.shop.handle(
        ("/bin/sh", "-c", HOG, "hog", str(pid)), NEVER, seconds=30, head=100
    )
    assert (ran.ending, ran.failure) == (
        Ending.STOPPED,
        "it held 40.0 GB of memory, and may hold 32.0 GB",
    )
    assert kernel.closed == [hands(made)], "the fence of the hands, and not the session's"
    assert _told(ran).startswith("ELA stopped it: it held 40.0 GB")
    again = await made.shop.handle(("/bin/echo", "here"), NEVER, seconds=20, head=100)
    assert (again.code, again.stdout.head) == (0, b"here\n")


@needs(POSIX)
async def test_a_command_is_over_when_nothing_of_it_is_left(tmp_path: Path) -> None:
    """A program that left its group, and goes on when the command has ended."""
    made, kernel, pid = a_shop(tmp_path)
    kernel.crowd = lambda: {int(pid.read_text()): 0} if pid.is_file() else {}
    ran = await made.shop.handle(
        ("/bin/sh", "-c", 'echo 4000000 > "$1"', "left", str(pid)), NEVER, seconds=20, head=100
    )
    assert (ran.ending, ran.code) == (Ending.EXITED, 0)
    assert kernel.closed == [hands(made)]


@needs(POSIX)
async def test_the_end_of_one_command_does_not_end_the_other_that_is_going(
    tmp_path: Path,
) -> None:
    made, kernel, pid = a_shop(tmp_path)
    go = tmp_path / "go"
    waits = 'while [ ! -f "$1" ]; do sleep 0.01; done'
    long = asyncio.ensure_future(
        made.shop.handle(("/bin/sh", "-c", waits, "waits", str(go)), NEVER, seconds=30, head=10)
    )
    await until(lambda: made.shop._going[hands(made)[0]] == 1, "the first command")
    kernel.crowd = lambda: {4_000_000: 0}
    await made.shop.handle(("/usr/bin/true",), NEVER, seconds=20, head=10)
    assert kernel.closed == [], "what is left may be of the one that goes"
    go.touch()
    assert (await long).code == 0
    assert kernel.closed == [hands(made)]


@needs(POSIX)
async def test_a_command_whose_caller_goes_away_is_ended_too(tmp_path: Path) -> None:
    made, _, pid = a_shop(tmp_path)
    made.shop._mac = Mac(1_000 * GIGA, 100_000, WIDE.free)
    going = asyncio.ensure_future(
        made.shop.handle(("/bin/sh", "-c", HOG, "hog", str(pid)), NEVER, seconds=30, head=10)
    )
    await until(pid.is_file, "the program")
    one = int(pid.read_text())
    going.cancel()
    with pytest.raises(asyncio.CancelledError):
        await going
    with pytest.raises(ProcessLookupError):
        os.kill(one, 0)


@needs(POSIX)
async def test_a_command_cancelled_until_it_is_gone_is_counted_no_more(tmp_path: Path) -> None:
    """The hands of a session run in a scope of anyio, which cancels them again at every turn of the
    loop until they are gone: who waits leaves before the command is over, and what it held must
    not stay in the count that all the projects share."""
    made, _, pid = a_shop(tmp_path)
    mac = made.shop._mac = Mac(1_000 * GIGA, 100_000, WIDE.free)
    going = asyncio.ensure_future(
        made.shop.handle(("/bin/sh", "-c", HOG, "hog", str(pid)), NEVER, seconds=30, head=10)
    )
    await until(lambda: bool(mac.taken) and pid.is_file(), "the program")
    one = int(pid.read_text())
    while not going.done():
        going.cancel()
        await asyncio.sleep(0)
    await until(lambda: not mac.taken, "the end of the count")
    assert made.shop._going[hands(made)[0]] == 0
    with pytest.raises(ProcessLookupError):
        os.kill(one, 0)


def closing_slowly(kernel: ScriptedKernel) -> tuple[asyncio.Event, asyncio.Event]:
    """The kernel closes nothing more until the second event: the first says that it was asked."""
    asked, may = asyncio.Event(), asyncio.Event()
    closes = kernel.close

    async def close(*marks: str, within: float = 0) -> bool:
        asked.set()
        await may.wait()
        return await closes(*marks)

    kernel.close = close  # type: ignore[method-assign]
    return asked, may


async def left_while_it_closes(made: Bench, kernel: ScriptedKernel) -> asyncio.Event:
    """A command that left a program behind, whose caller is gone while ELA still closes its fence:
    the kernel ends whoever it finds there. The event lets it."""
    kernel.crowd = lambda: {4_000_000: 0}
    asked, may = closing_slowly(kernel)
    going = asyncio.ensure_future(
        made.shop.handle(("/bin/sleep", "30"), NEVER, seconds=30, head=10)
    )
    await until(lambda: made.shop._going[hands(made)[0]] == 1, "the command")
    while not going.done():
        going.cancel()
        await asyncio.sleep(0)
    await until(asked.is_set, "the closing")
    return may


@needs(POSIX)
@pytest.mark.parametrize("what", ["a command", "the question whether its fence holds"])
async def test_nothing_begins_in_a_fence_that_ela_is_closing(
    tmp_path: Path, what: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A closing ends every program with the mark of the fence, and one that began meanwhile has the
    same: measured on macOS, a command begun 20 ms after was killed, and the one after it too."""
    made, kernel, _ = a_shop(tmp_path)
    may = await left_while_it_closes(made, kernel)
    began, launcher = list[str](), type(made.launcher)
    run, proved = launcher.run, launcher.proved

    async def runs(*given: Any) -> Ran:
        began.append("a command")
        return await run(*given)

    async def proves(*given: Any) -> str | None:
        began.append("the question whether its fence holds")
        return await proved(*given)

    monkeypatch.setattr(launcher, "run", runs)
    monkeypatch.setattr(launcher, "proved", proves)
    shop = made.shop
    second: asyncio.Future[Any] = asyncio.ensure_future(
        shop.handle(("/usr/bin/true",), NEVER, seconds=20, head=10)
        if what == "a command"
        else shop.hands_hold()
    )
    for _ in range(10):
        await asyncio.sleep(0)
    meanwhile = list(began)
    may.set()
    await second
    assert meanwhile == [], "it would be ended with what the first one left"
    assert began[0] == what


@needs(POSIX)
async def test_the_fences_are_closed_when_every_end_of_a_command_is_over(tmp_path: Path) -> None:
    """The next leg has a workshop of its own, which knows nothing of the ends of this one."""
    made, kernel, _ = a_shop(tmp_path)
    may = await left_while_it_closes(made, kernel)
    kernel.close = ScriptedKernel.close.__get__(kernel)  # type: ignore[method-assign]
    closed = asyncio.ensure_future(made.shop.close())
    for _ in range(10):
        await asyncio.sleep(0)
    early = closed.done()
    may.set()
    assert await closed is True
    assert early is False, "one end was still closing"


def test_a_command_ela_stopped_for_another_reason_says_no_measure() -> None:
    assert _told(Ran(Ending.STOPPED)) == "it was stopped"
