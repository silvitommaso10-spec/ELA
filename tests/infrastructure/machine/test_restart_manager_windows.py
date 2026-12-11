"""Who holds a file, as the Restart Manager of Windows says it (M13.11, S2, 4; ADR 0079).

On the job of Windows of the CI: a child of the test keeps a file open, and the Restart Manager
names it — its number; once the child let go, nobody. The order of events: the child says «open»
on its output before the test asks.

***Since 2026-12-11*** (answer 328 of the review): **what one question at a time is for**
(``ASKING``) — two questions at once from one process are told that the process holds the file,
and through :class:`RestartManager` it never is.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from ela.infrastructure.machine.holders import ERROR_MORE_DATA, RestartManager, asked
from tests import machines

pytestmark = machines.needs(machines.WINDOWS, why="the Restart Manager is Windows's")

WITHIN = 20.0
"""How long two questions at once have to be told that this process holds the file."""
MOST = 4000
"""The most questions the second half asks: ten times those the first needed, up to this."""

KEEPER = """
import sys
handle = open(sys.argv[1], "w")
print("open", flush=True)
sys.stdin.read()
handle.close()
print("closed", flush=True)
"""


def test_a_file_kept_open_by_a_child_names_the_child_and_then_nobody(tmp_path: Path) -> None:
    held = tmp_path / "lockfile"
    # The base interpreter: in a venv of Windows ``sys.executable`` is a launcher, and the process
    # that keeps the file would be its child, not the one the test knows (giro 48616003386).
    child = subprocess.Popen(
        [getattr(sys, "_base_executable", sys.executable), "-c", KEEPER, str(held)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout is not None and child.stdin is not None
        assert child.stdout.readline().strip() == "open"

        assert child.pid in {pid for pid, _ in RestartManager().holders(held)}

        child.stdin.close()
        assert child.stdout.readline().strip() == "closed"
        child.wait(30)
        assert RestartManager().holders(held) == ()
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(30)


@contextmanager
def kept_open(held: Path) -> Iterator[int]:
    """A child of the test that keeps ``held`` open until the end of the block: its number."""
    child = subprocess.Popen(
        [getattr(sys, "_base_executable", sys.executable), "-c", KEEPER, str(held)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout is not None and child.stdin is not None
        assert child.stdout.readline().strip() == "open"
        yield child.pid
        child.stdin.close()
        child.wait(30)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(30)


def two_at_once(
    ask: Callable[[Path], tuple[tuple[int, str], ...]],
    held: Path,
    questions: int,
    *,
    until_named: bool,
) -> tuple[list[set[int]], list[BaseException]]:
    """Two threads asking ``ask`` about ``held`` at the same time, ``questions`` in all — or, with
    ``until_named``, until one is told that this process holds it, within :data:`WITHIN`. What each
    answer named, and what a question raised."""
    me = os.getpid()
    named = threading.Event()
    answers: list[set[int]] = []
    raised: list[BaseException] = []
    kept = threading.Lock()
    together = threading.Barrier(2)
    deadline = time.monotonic() + WITHIN

    def asking() -> None:
        together.wait()
        for _ in range(questions // 2):
            if until_named and (named.is_set() or time.monotonic() > deadline):
                return
            try:
                pids = {pid for pid, _ in ask(held)}
            except OSError as error:
                with kept:
                    raised.append(error)
                continue
            with kept:
                answers.append(pids)
            if me in pids:
                named.set()

    threads = [threading.Thread(target=asking) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return answers, raised


def test_two_questions_at_once_name_this_process_and_one_at_a_time_never(tmp_path: Path) -> None:
    """The cause of the giro 48761239757, and its repair (answer 328). With a file a child keeps
    open: two threads of this process asking at once with :func:`asked` — nothing between them —
    are told, within :data:`WITHIN`, that this process holds it; the same two threads through
    :class:`RestartManager`, for ten times the questions that took — at most :data:`MOST` —, never
    are, and the child is named in every answer. **If the first half does not happen, the cause of
    that giro is not this one**, and the test says so."""
    me = os.getpid()
    held = tmp_path / "lockfile"
    with kept_open(held) as child:
        unkept, raised = two_at_once(asked, held, 100_000, until_named=True)
        # **The same race from its other side** (giro 48782751318): without the lock a question can
        # also find the list grown between its two calls — ``ERROR_MORE_DATA`` — because the other
        # question's handle came in between. Only that, and only in this half.
        assert all(
            isinstance(error, OSError) and error.errno == ERROR_MORE_DATA for error in raised
        ), raised
        assert any(me in answer for answer in unkept), (
            f"two questions at once were never told that this process holds the file, in "
            f"{len(unkept)} questions: the cause of the giro 48761239757 is not this one"
        )
        questions = min(max(10 * len(unkept), 200), MOST)

        kept, raised = two_at_once(RestartManager().holders, held, questions, until_named=False)

        assert not raised, raised
        assert len(kept) == questions // 2 * 2
        assert not [answer for answer in kept if me in answer], f"in {questions} questions"
        assert all(child in answer for answer in kept)
