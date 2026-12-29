"""What ELA asks the kernel, against a kernel that answers from a table (M14.7, ADR 0083 §2)."""

from __future__ import annotations

import ctypes
import os
import signal
from typing import Any

import pytest

from ela.infrastructure.machine.fences import kernel as module
from ela.infrastructure.machine.fences.kernel import Seatbelt, loaded

MARK = "ela.fence.hands." + "0" * 32


class System:
    """``libSystem`` as a test: which processes there are, which are in the fence, what is open."""

    def __init__(self, pids: list[int], inside: set[int], *, fenced: set[int] | None = None):
        self.pids, self.inside = pids, inside
        self.fenced = inside if fenced is None else fenced
        self.open: set[bytes] = {MARK.encode()}
        self.seen: list[tuple[Any, ...]] = []
        self.sandbox_check = _Call(self._check)
        self.proc_listpids = _Call(self._list)

    def _check(self, pid: int, operation: bytes | None, kind: int, *more: Any) -> int:
        self.seen.append((pid, operation, kind))
        if operation is None:
            return int(pid in self.fenced)
        return int(pid in self.inside and more[0].value not in self.open)

    def _list(self, kind: int, user: int, into: Any, size: int) -> int:
        if into is not None:
            for at, pid in enumerate(self.pids):
                into[at] = pid
        return len(self.pids) * ctypes.sizeof(ctypes.c_int)


class _Call:
    def __init__(self, answer: Any) -> None:
        self._answer = answer

    def __call__(self, *arguments: Any) -> Any:
        return self._answer(*arguments)


def test_a_process_is_held_when_it_knows_the_mark_and_not_every_name() -> None:
    kernel = Seatbelt(System([7], {7}), 501)
    assert kernel.fenced(7) and kernel.holds(7, MARK)
    assert not kernel.holds(7, MARK.replace("hands", "judge"))


def test_a_process_with_no_fence_may_look_up_every_name_and_is_not_held() -> None:
    kernel = Seatbelt(System([7], set()), 501)
    assert kernel.may(7, ("mach-lookup", "name", MARK))
    assert not kernel.holds(7, MARK)


def test_a_process_in_a_wide_fence_of_somebody_else_is_not_held() -> None:
    """In a fence, and free to look up any name: the mark alone would have said yes."""
    kernel = Seatbelt(System([7], set(), fenced={7}), 501)
    assert not kernel.holds(7, MARK)


def test_a_process_in_no_fence_is_not_held_whatever_else_is_answered_of_it() -> None:
    """The first question decides alone: the two on the names are not even asked."""
    system = System([7], {7}, fenced=set())
    assert not Seatbelt(system, 501).holds(7, MARK)
    assert [one[1] for one in system.seen] == [None]


def test_a_question_leaves_no_line_in_the_log_of_the_system() -> None:
    system = System([7], {7})
    kernel = Seatbelt(system, 501)
    kernel.may(7, ("file-read-data", "path", "/x"))
    kernel.may(7, ("network-outbound", "any", ""))
    assert system.seen == [
        (7, b"file-read-data", 1 | 0x40000000),
        (7, b"network-outbound", 0x40000000),
    ]


async def test_closing_kills_whoever_is_marked_and_nobody_else(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    system = System([os.getpid(), 7, 8, 0], {7})
    killed: list[tuple[int, int]] = []

    def kill(pid: int, number: int) -> None:
        killed.append((pid, number))
        system.inside.clear()

    monkeypatch.setattr(os, "kill", kill)
    assert await Seatbelt(system, 501).close(MARK) is True
    assert killed == [(7, signal.SIGKILL)]


def test_whether_somebody_is_alive_is_looked_for_and_kills_nobody(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "kill", None)
    system = System([os.getpid(), 7, 8], {7})
    kernel, other = Seatbelt(system, 501), MARK.replace("hands", "judge")
    assert kernel.lives(other, MARK) is True and kernel.lives(other) is False
    system.inside.clear()
    assert kernel.lives(MARK) is False


async def test_a_quiet_round_is_not_the_end(monkeypatch: pytest.MonkeyPatch) -> None:
    """A process born between two rounds is found by the next: twenty-five quiet ones, not one."""
    system = System([os.getpid(), 7], set())
    rounds = 0
    listed = system.proc_listpids

    def listing(kind: int, user: int, into: Any, size: int) -> int:
        nonlocal rounds
        rounds += into is not None
        if into is not None and rounds == module.QUIET_ROUNDS:
            system.inside.add(7)
        return int(listed(kind, user, into, size))

    def gone(pid: int, number: int) -> None:
        system.inside.discard(pid)
        raise ProcessLookupError

    system.proc_listpids = _Call(listing)
    monkeypatch.setattr(os, "kill", gone)
    assert await Seatbelt(system, 501).close(MARK) is True
    assert rounds == 2 * module.QUIET_ROUNDS


async def test_what_does_not_die_is_said_and_never_called_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "kill", lambda pid, number: None)
    system = System([os.getpid(), 7], {7})
    assert await Seatbelt(system, 501).close(MARK, within=0.05) is False


async def test_a_list_without_ela_in_it_is_no_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    """The call that lists the processes can fail, and it fails with an empty list: «nobody» would
    be the word of a kernel that said nothing."""
    monkeypatch.setattr(module, "QUIET_ROUNDS", 2)  # far less than the time it is given
    for listed in ([], [1, 2]):
        assert await Seatbelt(System(listed, set()), 501).close(MARK, within=0.2) is False
    kernel = Seatbelt(System([os.getpid()], set()), 501)
    assert await kernel.close(MARK) is True


def test_where_there_is_no_seatbelt_there_is_no_answer() -> None:
    def missing(name: str) -> object:
        raise OSError(name)

    assert loaded(missing) is None
    assert loaded(lambda name: object()) is None
    assert isinstance(loaded(lambda name: System([], set())), Seatbelt)


def test_the_memory_of_a_process_is_the_one_the_system_says() -> None:
    system = System([7], {7})

    def usage(pid: int, flavor: int, into: Any) -> int:
        if pid != 7:
            return -1
        assert flavor == 0
        into._obj.resident, into._obj.footprint = 5, 1_234
        return 0

    system.proc_pid_rusage = _Call(usage)  # type: ignore[attr-defined]
    kernel = Seatbelt(system, 501)
    assert (kernel.footprint(7), kernel.footprint(8)) == (1_234, 0)
