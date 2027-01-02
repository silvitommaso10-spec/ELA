"""The fixture that keeps one test of the real browser from leaving anything to the next (M13.10,
decision 56 (a) of the review of its implementation).

On the CI of ubuntu, twice in four rounds, a process of a browser was found among the descendants
of a worker by a dozen tests after the one that left it — named by its first fifteen characters
only, «Google Chrome f», and by no test. And the fixture itself fell at the teardown of six of them
with «Set of Tasks/Futures is empty»: an empty set is not something to wait for.

So: nothing is waited for when there is nothing to wait for; and **a process found before a test
begins is named whole** — its command line as the system reads it, ``/proc/<pid>/cmdline`` on
Linux — **with the test that ran before on that worker**, which is the one that left it.

On 2026-10-29 the case came back, on one worker: a process that had ended, a child of the worker,
found before eighty-six tests, each told «no test ran before it on this worker». Both halves were
the fixture's (decision 86 of the review after the proof): **the test before is the last test the
worker ran, of any module** — recorded by ``tests/conftest.py`` as each test ends —; and **a child
of the worker that has ended is named and then collected**, so that one test fails, not every
test after it.

On 2027-01-02 the process found was a ``ps`` that was ending (M9.14). **Who is ending is let end
before it is named**, within a ceiling: the tests that want it over move the clock of the loop.
What is asked of a product, instead, is asked of now — ``shell.descendants()``, ``drivers()``.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests import browser_leftovers, machines
from tests.awaited import CEILING, lasts
from tests.browser_leftovers import collected, running, scratch
from tests.infrastructure.machine import test_browser as shell
from tests.prepared_ps import (
    A_PS,
    CHILD,
    GRANDCHILD,
    THAT_IS_ENDING,
    WORKER,
    at_the_ceiling,
    prepared,
)


@pytest.fixture
def ended() -> Iterator[subprocess.Popen[bytes]]:
    """A child that has ended and that nobody has collected yet: the kernel keeps its entry, and
    on Linux no command line. Its end is the end of a pipe only it holds — an event, and one that
    collects nothing —; collected after the test."""
    read, write = os.pipe()
    child = subprocess.Popen(["/bin/sh", "-c", "exit 0"], pass_fds=(write,))
    os.close(write)
    try:
        assert os.read(read, 1) == b""
    finally:
        os.close(read)
    yield child
    child.wait()


async def test_an_empty_set_of_closings_is_not_something_to_wait_for() -> None:
    await shell.settled_after(set())


async def test_the_closings_left_are_given_the_loop_before_it_is_torn_down() -> None:
    ended = asyncio.Event()

    async def closing() -> None:
        ended.set()

    await shell.settled_after({asyncio.ensure_future(closing())})

    assert ended.is_set()


async def test_a_closing_that_does_not_end_is_named_and_the_one_of_the_stop_is_let_go() -> None:
    """Nothing of a test is left to the loop in silence. What waits for ELA's stop is no closing
    that does not end: no stop comes, and it is let go without a word."""
    nobody_sets_it = asyncio.Event()

    async def _close_all_on_stop() -> None:
        await nobody_sets_it.wait()

    async def never_over() -> None:
        await nobody_sets_it.wait()

    of_the_stop = asyncio.ensure_future(_close_all_on_stop())
    await shell.settled_after({of_the_stop})
    assert of_the_stop.cancelled()

    closing = asyncio.ensure_future(never_over())
    with pytest.raises(AssertionError, match="left of its browser did not end within .*never_over"):
        await shell.settled_after({closing}, ceiling=0.01)
    assert closing.cancelled()


def test_a_process_is_named_by_its_whole_command_line_as_the_system_reads_it() -> None:
    """This very process: its command line has more than fifteen characters, and names Python."""
    said = shell.command_line(os.getpid())

    assert len(said) > 15
    assert Path(sys.executable).name in said or "python" in said.lower()


def test_a_process_that_is_gone_is_named_as_gone() -> None:
    assert shell.command_line(2**22 + 12345) == "(gone)"


@machines.needs(machines.PROC, why="only Linux has /proc")
def test_on_linux_the_command_line_is_read_from_proc() -> None:
    raw = Path(f"/proc/{os.getpid()}/cmdline").read_bytes()

    assert shell.command_line(os.getpid()) == raw.replace(b"\0", b" ").decode().strip()


def test_what_was_left_is_named_with_the_test_that_ran_before_on_the_worker() -> None:
    said = shell.left_before(
        [(4242, "Google Chrome f")],
        "tests/infrastructure/machine/test_browser.py::test_the_one_before",
        lambda pid: "/opt/google/chrome-for-testing/chrome --type=renderer --lang=en-US",
    )

    assert "tests/infrastructure/machine/test_browser.py::test_the_one_before" in said
    assert "4242 (Google Chrome f)" in said
    assert "/opt/google/chrome-for-testing/chrome --type=renderer --lang=en-US" in said


def test_the_first_test_of_a_worker_has_no_test_before_it() -> None:
    said = shell.left_before([(1, "x")], "", lambda pid: "x --y")

    assert "no test ran before it on this worker" in said


def test_a_process_that_ended_and_was_not_collected_is_named_all_the_same(
    ended: subprocess.Popen[bytes],
) -> None:
    assert shell.command_line(ended.pid) not in ("", "(gone)")


@machines.needs(machines.PROC, why="only Linux keeps no command line for it")
def test_on_linux_it_is_named_by_its_state_and_by_the_parent_that_should_collect_it(
    ended: subprocess.Popen[bytes],
) -> None:
    said = shell.command_line(ended.pid)

    assert said.startswith("(no command line: state ")
    assert f", child of {os.getpid()}: " in said
    assert "python" in said.lower()


async def test_the_test_before_is_the_last_one_the_worker_ran_whatever_its_module() -> None:
    """Decision 86 (a) of the review of M13.10: the test that ran before on the worker is any test
    of any module, as each one ends — not only one of those that ask for the fixture, and not only
    one that reached its teardown. On ubuntu, on 2026-10-29, «no test ran before it on this worker»
    was said eighty-six times, and was false every time."""
    from tests import conftest

    other = "tests/infrastructure/machine/test_account_window.py::test_of_another_module"
    conftest.pytest_runtest_logfinish(other, (other.split("::")[0], 0, "test_of_another_module"))
    child = subprocess.Popen(["/bin/sleep", "61"])
    folder = scratch()
    try:
        said = await shell.found_before(folder)
    finally:
        child.kill()
        child.wait()
        shutil.rmtree(folder, ignore_errors=True)

    assert f"left by {other}: " in said


@machines.needs(machines.POSIX, why="a ps of the test's is a script of its shell")
async def test_who_is_ending_before_a_test_is_let_end_and_not_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The red of 2027-01-02, as the guard said it: «88432 ((ps)): (gone)»."""
    prepared(monkeypatch, tmp_path, [(CHILD, os.getpid(), "S", THAT_IS_ENDING)], [])

    assert await shell.found_before(tmp_path, "tests/x.py::test_the_one_before") == ""


async def test_one_that_somebody_collects_after_the_first_look_is_not_named(
    ended: subprocess.Popen[bytes], tmp_path: Path
) -> None:
    """Ended, and still there at the first look: who launched it had not had its turn yet."""

    async def collects() -> None:
        ended.wait()

    collecting = asyncio.ensure_future(collects())
    assert ended.pid in dict(shell.started()), "the precondition: nobody has collected it"

    assert await shell.found_before(tmp_path, "tests/x.py::test_the_one_before") == ""

    await collecting


def test_a_child_that_ended_and_nobody_collected_is_there_when_a_product_returns(
    ended: subprocess.Popen[bytes],
) -> None:
    """Decision 11 of M9.14: a product that kills its child and returns without waiting for it has
    left it there. Who looked a moment later would find nobody — the loop collects it meanwhile —,
    and would say that the product is right: 200 times out of 200, measured on Linux. So the looks a
    test of a product has are plain functions: no turn of the loop goes by in them."""
    assert ended.pid in dict(shell.started())
    assert ended.pid in shell.drivers()
    assert shell.descendants() != []


@machines.needs(machines.POSIX, why="a ps of the test's is a script of its shell")
@pytest.mark.parametrize(
    "name",
    [
        THAT_IS_ENDING,
        "<defunct>",
        "ps <defunct>",
        A_PS,
        WORKER,
        "sleep",
        pytest.param("", id="no name"),
    ],
)
def test_what_a_test_of_a_product_asks_is_who_is_there_now(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    """Whoever it is, at the first look and with no other."""
    there = [(CHILD, os.getpid(), "S", name), (GRANDCHILD, CHILD, "S", name)]
    ps = prepared(monkeypatch, tmp_path, there, [])
    assert shell.descendants() == [name, name]
    assert len(ps.asked()) == 1

    ps = prepared(monkeypatch, tmp_path, there, [])
    assert shell.drivers() == [CHILD], "its own children, and not theirs"
    assert len(ps.asked()) == 1


async def test_a_child_of_the_worker_that_ended_is_named_once_and_then_collected(
    ended: subprocess.Popen[bytes],
) -> None:
    """Decision 86 (b): a process that ended and is the worker's own child is the worker's to
    collect, and nobody else will. Found before a test, it is named — that test fails — and then
    collected, with ``waitpid`` and ``WNOHANG``: the test after it does not find it again. On
    ubuntu the same one failed eighty-six tests, and hid the one that left it."""
    folder = scratch()
    try:
        first = await at_the_ceiling(shell.found_before(folder, "tests/x.py::test_the_one_before"))
        then = await shell.found_before(folder, "tests/x.py::test_the_one_before")
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    assert f"{ended.pid} (" in first
    assert f"{ended.pid} (" not in then
    with pytest.raises(ChildProcessError):
        os.waitpid(ended.pid, os.WNOHANG)


def test_a_child_that_ends_a_moment_later_is_collected_once_it_has_ended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A child just killed may take a moment to end: it is looked at again, within a bound, and
    collected when it has ended — not given up at the first look.

    **The clock of who collects is the test's** (M9.8): the child ends at its ninth second, which is
    written here and not read from the bound, and from there on that clock stands still — the child
    ends when it ends. A collector that never sleeps, or that blocks, is let out by the ceiling,
    which says so."""
    child = subprocess.Popen(["/bin/cat"], stdin=subprocess.PIPE)  # ends when its stdin does
    held = child.stdin
    assert held is not None
    now, ninth, late = 0.0, 9.0, list[str]()

    def slept(seconds: float) -> None:
        nonlocal now
        if now < ninth:
            now += seconds
            return
        held.close()
        time.sleep(lasts(0.01, "the child ends in its own time, and that clock stands still"))

    def let_out() -> None:
        late.append("it did not come back by itself")
        held.close()

    ceiling = threading.Timer(CEILING, let_out)
    monkeypatch.setattr(
        browser_leftovers, "time", SimpleNamespace(monotonic=lambda: now, sleep=slept)
    )
    ceiling.start()
    try:
        collected([child.pid])
        assert late == []
        with pytest.raises(ChildProcessError):
            os.waitpid(child.pid, os.WNOHANG)
        assert now >= ninth, "the precondition: it was looked at while it was alive"
    finally:
        ceiling.cancel()
        child.kill()  # a no-op once it is collected
        child.wait()
        held.close()


def test_a_process_that_is_not_a_child_of_the_worker_is_left_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``waitpid`` reaches only the worker's own children: for this process's parent the kernel
    answers ``ECHILD``, and it is asked once and then left alone. Counted for that pid only: other
    threads of the worker may be waiting for children of their own."""
    asked: list[int] = []
    real = os.waitpid

    def counted(pid: int, options: int) -> tuple[int, int]:
        asked.append(pid)
        return real(pid, options)

    monkeypatch.setattr(os, "waitpid", counted)
    collected([os.getppid()])

    assert asked.count(os.getppid()) == 1
    assert running(os.getppid())


async def test_what_runs_before_a_test_begins_is_named_whole_with_the_test_before_and_swept() -> (
    None
):
    """What the fixture does before every test of the real browser, on a process of its own: a
    child of the worker, so swept **and collected** — its status is the fixture's, and ``child``
    cannot read it any more (decision 86 (b)); that it was killed, and not ended by itself, is that
    a ``sleep`` of a minute is gone."""
    child = subprocess.Popen(["/bin/sleep", "61"])
    folder = scratch()
    try:
        said = await shell.found_before(folder, "tests/x.py::test_the_one_before")
        still = running(child.pid)
        with pytest.raises(ChildProcessError):
            os.waitpid(child.pid, os.WNOHANG)
    finally:
        child.kill()  # a test that fails leaves nothing either: a no-op once it is collected
        child.wait()
        shutil.rmtree(folder, ignore_errors=True)

    assert not still
    assert f"{child.pid} (" in said
    assert "/bin/sleep 61" in said
    assert "left by tests/x.py::test_the_one_before" in said
