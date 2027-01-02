"""The helper that takes away what a test of the real browser left (M13.4e, decisions 60 and 71).

Built **without a browser**: a process that names a folder in its arguments is all a browser is to
:mod:`tests.browser_leftovers`, and what is asserted here is the helper — that it sees what was
left, in the two cases a walk of the test's own descendants misses, and that after it nothing is.

**And the two looks at what this worker has started** (M9.14): the photograph, which waits for
nobody, and the one that lets who is ending end. What they are held to is on tables a test wrote
(``tests/prepared_ps.py``), and on two real crowds.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tests import machines
from tests.awaited import CEILING, turns
from tests.browser_leftovers import (
    LOOK_SECONDS,
    PROFILE,
    Left,
    left,
    named,
    remained,
    scratch,
    started,
    sweep,
)
from tests.prepared_ps import (
    A_PS,
    CHILD,
    GRANDCHILD,
    THAT_IS_ENDING,
    WORKER,
    at_the_ceiling,
    prepared,
    program,
)

pytestmark = machines.needs(machines.POSIX, why="ps, SIGSTOP and SIGKILL are POSIX's")

SLEEPS = "import time; time.sleep(600)"
HOLDS = (
    "import subprocess, sys, time; "
    "child = subprocess.Popen([sys.executable, '-c', sys.argv[1], sys.argv[2]]); "
    "print(child.pid, flush=True); time.sleep(600)"
)


@pytest.fixture
def folder() -> Iterator[Path]:
    made = scratch()
    try:
        yield made
    finally:
        sweep(made)
        # Whatever the sweep under test left, this folder is the test's: it goes with the test.
        shutil.rmtree(made, ignore_errors=True)


def state(pid: int) -> str:
    """The first letter of what ``ps`` says of ``pid``: ``Z`` for one that ended, uncollected."""
    said = subprocess.run(
        ["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, check=False
    ).stdout.strip()
    return said[:1]


def running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_a_scratch_folder_is_new_short_and_its_own(folder: Path) -> None:
    assert folder.is_dir() and list(folder.iterdir()) == []
    assert len(str(folder)) < 40, "short: a profile of Chrome holds a socket"
    assert not left(folder)


def test_a_stopped_browser_nobody_is_the_parent_of_is_seen_and_taken_away(folder: Path) -> None:
    """The case found on 2026-10-10: a process of the browser's, stopped, whose parent has died. It
    is nobody's descendant, and it names its profile: by that it is found, killed, and its profile
    taken away."""
    profile = folder / f"{PROFILE}una"
    profile.mkdir()
    (profile / "Cookies").write_text("x", encoding="utf-8")
    holder = subprocess.Popen(
        [sys.executable, "-c", HOLDS, SLEEPS, f"--user-data-dir={profile}"],
        stdout=subprocess.PIPE,
        text=True,
    )
    assert holder.stdout is not None
    orphan = int(holder.stdout.readline())
    try:
        os.kill(orphan, signal.SIGSTOP)
        holder.kill()
        holder.wait()

        assert named(folder) == [orphan], "found by the folder it names, whoever its parent is"
        found = left(folder)
        assert found == Left((orphan,), (profile,)) and found, "the negative case: it is seen"

        sweep(folder)

        assert not left(folder)
        assert named(folder) == [] and not profile.exists()
    finally:
        if running(orphan):
            os.kill(orphan, signal.SIGKILL)


def test_a_driver_names_nothing_and_is_killed_by_its_pid(folder: Path) -> None:
    driver = subprocess.Popen([sys.executable, "-c", SLEEPS])
    try:
        assert named(folder) == []

        sweep(folder, also=(driver.pid,))

        assert driver.wait(timeout=10) == -signal.SIGKILL
    finally:
        driver.kill()
        driver.wait()


def test_a_pid_that_is_already_gone_does_not_stop_the_sweep(folder: Path) -> None:
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    profile = folder / f"{PROFILE}due"
    profile.mkdir()

    sweep(folder, also=(gone.pid,))

    assert not left(folder)


def test_a_process_that_has_ended_and_waits_to_be_collected_is_not_left(folder: Path) -> None:
    """A killed child of this very process stays in the kernel's table until it is collected: it
    runs nothing, and a fixture that counted it would fail on every test that killed its driver."""
    ended = subprocess.Popen([sys.executable, "-c", "pass", f"--user-data-dir={folder}/x"])
    try:
        deadline = time.monotonic() + 10
        while state(ended.pid) != "Z" and time.monotonic() < deadline:
            time.sleep(0.01)
        assert state(ended.pid) == "Z", "ended, and not collected: nobody has waited for it"
        assert running(ended.pid), "the kernel still has its entry"

        assert named(folder) == [] and not left(folder)
    finally:
        ended.wait()


def test_only_a_profile_of_playwright_s_is_taken_away_and_a_link_is_never_followed(
    folder: Path, tmp_path: Path
) -> None:
    kept = folder / "something-else"
    kept.mkdir()
    elsewhere = tmp_path / "somebody-s"
    elsewhere.mkdir()
    (elsewhere / "file").write_text("x", encoding="utf-8")
    link = folder / f"{PROFILE}link"
    link.symlink_to(elsewhere, target_is_directory=True)
    assert left(folder).profiles == (link,)

    sweep(folder)

    assert kept.is_dir(), "not a profile: not the sweep's"
    assert not link.exists() and not link.is_symlink()
    assert (elsewhere / "file").read_text(encoding="utf-8") == "x", "the link, never its target"
    assert not left(folder)


def test_a_folder_that_is_not_there_has_nothing_left(tmp_path: Path) -> None:
    assert not left(tmp_path / "never-made")


# ----------------------------------------------------------------------------------------
# What this worker has started: now, and what is left of it to the test after
# ----------------------------------------------------------------------------------------

State = tuple[str, str]
"""What ``ps`` says of a process besides whose it is: its state, and its name."""


def child(said: State) -> tuple[int, int, str, str]:
    return (CHILD, os.getpid(), *said)


NOT_YET_LEFT: dict[str, State] = {
    "in parentheses: it was ending when it was asked who it was": ("S", "(bash)"),
    "ended, as macOS says it": ("Z", "<defunct>"),
    "ended, as Linux says it": ("Z", "ps <defunct>"),
    "a ps of somebody else's": ("R", A_PS),
    "not born yet: it has the name of its parent": ("S", WORKER),
}


@pytest.mark.parametrize(
    "said", [pytest.param(said, id=name) for name, said in NOT_YET_LEFT.items()]
)
async def test_who_is_gone_at_the_next_look_was_ending_and_is_not_left(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, said: State
) -> None:
    """The red of 2027-01-02: a ``ps`` that was ending was «a process of a test», and the test after
    fell before it began. It is asked for by its pid, and so is who asks: a ``ps`` that does not
    answer is not «nobody is there»."""
    ps = prepared(monkeypatch, tmp_path, [child(said)], [])

    assert await remained() == []
    assert [look[:2] for look in ps.asked()] == [["-A", "-o"], ["-p", f"{os.getpid()},{CHILD}"]]


@pytest.mark.parametrize(
    ("at_first", "then", "name"),
    [
        pytest.param(("S", "(bash)"), ("Z", "<defunct>"), "(bash)", id="it ended, uncollected"),
        pytest.param(("S", "(bash)"), ("S", "(bash)"), "(bash)", id="it does not end"),
        pytest.param(("Z", "<defunct>"), ("Z", "<defunct>"), "<defunct>", id="nobody collects it"),
        pytest.param(("Z", "ps <defunct>"), ("Z", "ps <defunct>"), "ps <defunct>", id="on Linux"),
        pytest.param(("R", A_PS), ("S", A_PS), A_PS, id="a ps that stays"),
        pytest.param(("R", A_PS), ("Z", "<defunct>"), A_PS, id="a ps that ended, uncollected"),
        pytest.param(("S", WORKER), ("S", A_PS), A_PS, id="born a ps, and it stays"),
        pytest.param(("S", WORKER), ("S", THAT_IS_ENDING), WORKER, id="born, and it does not end"),
    ],
)
async def test_who_is_there_at_the_ceiling_is_left_and_is_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, at_first: State, then: State, name: str
) -> None:
    """The contrary, whatever its name: with the one it had while it was alive, or the first."""
    prepared(monkeypatch, tmp_path, [child(at_first)], [child(then)])

    assert await at_the_ceiling(remained()) == [(CHILD, name)]


async def test_who_is_ending_for_many_looks_is_waited_for_until_the_ceiling(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A slow machine: nothing is said a moment before the ceiling, and who is gone by the next look
    was not left. With a short ceiling the red of 2027-01-02 would be back where the machine is
    slow, and no other test would say so (the review, 27). **The clock of the loop stands still, and
    only the test moves it**: how long the looks take here decides nothing."""
    loop = asyncio.get_running_loop()
    now = began = loop.time()
    ending = [child(("S", "(bash)"))]
    ps = prepared(monkeypatch, tmp_path, ending, ending, ending, ending, [])

    with monkeypatch.context() as hand:
        hand.setattr(loop, "time", lambda: now)
        looking = asyncio.ensure_future(remained())
        await turns()
        for after in (LOOK_SECONDS, CEILING / 2, CEILING - LOOK_SECONDS / 2):
            before = len(ps.asked())
            now = began + after
            await turns()
            assert len(ps.asked()) == before + 1, "the precondition: it has looked again"
            assert not looking.done(), f"told {after:g} s after the first look"
        now += LOOK_SECONDS
        await turns()
        assert looking.done() and looking.result() == []


@pytest.mark.parametrize(
    "name", ["node", "gossips", "psql", "Google Chrome f", pytest.param("", id="no name")]
)
async def test_who_runs_is_left_and_nobody_is_waited_for(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    """**Not one turn of the loop**: a coroutine driven by hand gives back here if it waits. And a
    name that ends in «ps» is a name as the others: until M9.14 one of four filters skipped it. So
    is **no name**, which a process may give itself: ``ps`` writes a row of three fields, and it was
    told to nobody (the review, 28)."""
    ps = prepared(monkeypatch, tmp_path, [child(("S", name))], [])

    with pytest.raises(StopIteration) as answered:
        remained().send(None)

    assert answered.value.value == [(CHILD, name)]
    assert len(ps.asked()) == 1


@pytest.mark.parametrize("name", ["node", "gossips", WORKER, pytest.param("", id="no name")])
@pytest.mark.parametrize("at_first", [WORKER, f"({WORKER})"])
async def test_who_had_the_name_of_its_parent_is_what_it_is_at_the_next_look(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, at_first: str, name: str
) -> None:
    """A child looked at between its birth and its ``exec`` has the name of its parent, and nobody
    knows what it will be. Looked at once more, and no more than once: alive, it is left."""
    ps = prepared(monkeypatch, tmp_path, [child(("S", at_first))], [child(("S", name))])

    assert await remained() == [(CHILD, name)]
    assert len(ps.asked()) == 2


async def test_who_runs_under_a_parent_that_is_ending_is_left(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    there = [child(("S", "(sh)")), (GRANDCHILD, CHILD, "S", "sleep")]
    ps = prepared(monkeypatch, tmp_path, there, [])

    assert await remained() == [(GRANDCHILD, "sleep"), (CHILD, "(sh)")]
    assert len(ps.asked()) == 1


async def test_somebody_alive_is_the_answer_and_ends_the_wait(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Beside one that nobody collects, which would be waited for until the ceiling: a list of
    twenty seconds ago would be named and killed, and who the live one had launched meanwhile left,
    and told to nobody. So everybody is told at once — at the first look, or at the one that says
    that somebody is alive."""
    ended = (GRANDCHILD, os.getpid(), "Z", "<defunct>")
    ps = prepared(monkeypatch, tmp_path, [child(("S", "node")), ended])
    with pytest.raises(StopIteration) as answered:
        remained().send(None)
    assert answered.value.value == [(CHILD, "node"), (GRANDCHILD, "<defunct>")]
    assert len(ps.asked()) == 1

    ps = prepared(monkeypatch, tmp_path, [child(("S", WORKER)), ended])
    assert await remained() == [(CHILD, WORKER), (GRANDCHILD, "<defunct>")]
    assert len(ps.asked()) == 2


async def test_who_was_there_before_is_not_told_nor_waited_for(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Who asks for what **it** left says who was there: a live one does not end the wait for a
    ``ps`` of somebody else's, and one nobody collects is not waited for."""
    there = [child(("S", "node")), (GRANDCHILD, os.getpid(), "S", THAT_IS_ENDING)]
    ps = prepared(monkeypatch, tmp_path, there, there[:1])
    assert await remained(apart_from={CHILD}) == []
    assert len(ps.asked()) == 2

    ps = prepared(monkeypatch, tmp_path, [child(("Z", "<defunct>"))])
    assert await remained(apart_from={CHILD}) == []
    assert len(ps.asked()) == 1


NO_ANSWER = {
    "it says that it failed": ("echo boom >&2; exit 1", "boom"),
    "it says nothing": ("exit 0", "ended with 0"),
    "it says of others": ("echo '1 0 S launchd'", "launchd"),
    "it fails half way": (f"echo '{os.getpid()} 1 S {WORKER}'; exit 3", "ended with 3"),
}


@pytest.mark.parametrize(
    ("body", "said"), [pytest.param(*one, id=name) for name, one in NO_ANSWER.items()]
)
async def test_a_ps_that_does_not_answer_is_not_nobody(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, body: str, said: str
) -> None:
    """Who asks is in every answer, and one without is an error that says what ``ps`` did say: at
    the photograph, and when who is ending is asked for by its pid."""
    program(monkeypatch, tmp_path, body)
    with pytest.raises(AssertionError, match=said):
        started()
    with pytest.raises(AssertionError, match=said):
        await remained()

    everybody = f"printf '{os.getpid()} 1 S {WORKER}\\n{CHILD} {os.getpid()} S (bash)\\n'"
    program(monkeypatch, tmp_path, f'if [ "$1" = -A ]; then {everybody}; exit 0; fi\n{body}')
    assert started() == [(CHILD, "(bash)")], "the precondition: the photograph is answered"
    with pytest.raises(AssertionError, match=said):
        await remained()


def test_the_photograph_counts_whoever_is_there_and_looks_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The contrary of the look that waits, and what a test of the product asks: «when the close
    returns» nobody is there **now**, not a moment later (decision 11). Only the ``ps`` that
    answers is left out, by its pid."""
    names = [name for _, name in NOT_YET_LEFT.values()] + ["node", "gossips", ""]
    rows = [(CHILD + n, os.getpid(), "S", name) for n, name in enumerate(names)]
    below = (CHILD + len(rows), CHILD, "Z", "<defunct>")
    ps = prepared(monkeypatch, tmp_path, [*rows, below], [])

    there = started()

    assert sorted(there) == [(pid, name) for pid, _, _, name in [*rows, below]]
    assert len(ps.asked()) == 1

    prepared(monkeypatch, tmp_path, [*rows, below], [])
    assert sorted(started(children=True)) == [(pid, name) for pid, _, _, name in rows]


async def test_the_ps_of_others_that_go_by_meanwhile_are_not_left() -> None:
    """Real ones, of two threads that launch nothing else: born, running, ending and waiting to be
    collected while this looks. On the Mac the filter of before counted one in 128 looks of 179."""
    over = threading.Event()
    asked = ["/bin/ps", "-A", "-o", "pid=,ppid=,comm="]

    def launches() -> int:
        launched = 0
        while not over.is_set():
            subprocess.run(asked, capture_output=True, check=True)
            launched += 1
        return launched

    with ThreadPoolExecutor(2) as threads:
        launching = [threads.submit(launches) for _ in range(2)]
        try:
            found = [one for _ in range(20) for one in await remained()]
        finally:
            over.set()

    assert found == []
    assert all(one.result() for one in launching), "the precondition: each launched its own"


KILOBYTES = 1024
"""More than a pipe and the buffer of its reader hold, on any system: who writes this much cannot
end until the loop has read it."""


async def test_a_ps_of_the_loop_whose_pipe_is_full_is_let_end(tmp_path: Path) -> None:
    """Who waits without giving way to the loop waits for somebody who waits for the loop: the
    table of a Mac is more than a pipe holds, and a ``ps`` the loop had launched ended only once the
    loop turned (2027-01-02). Named ``ps`` by a link, which is the name a kernel gives it."""
    ps = tmp_path / "ps"
    ps.symlink_to("/bin/bash")
    writes = f"for ((n = 0; n < {KILOBYTES}; n++)); do echo {'x' * 1023}; done"
    writing = await asyncio.create_subprocess_exec(ps, "-c", writes, stdout=asyncio.subprocess.PIPE)
    read = asyncio.ensure_future(writing.communicate())
    assert dict(started())[writing.pid] == ps.name, "the precondition: it cannot have ended"

    assert await remained() == []

    said, _ = await read
    assert len(said) == KILOBYTES * 1024
