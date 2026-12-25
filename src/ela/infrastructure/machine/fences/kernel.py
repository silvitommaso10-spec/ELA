"""What the kernel of macOS says of a process and its fence (M14.7, ADR 0083 §2).

A profile that was written is not a fence that holds. Before a command begins, and before a session
hears its first word, ELA asks the kernel — ``sandbox_check``, the call the system's own programs
use — whether that process is in a fence, whether it is **the** fence (the mark, a name only that
profile may look up), and whether what must be shut is shut. Nothing here trusts a file or an exit
code.

The mark is also how a session is ended. Killing the group of a process left five alive, because a
child may leave its group; the mark cannot be left, because a fence is inherited and never taken
off. So every process of this user is asked whether it may look the mark up, and each one that may
is killed, until nobody answers for :data:`QUIET_ROUNDS` rounds in a row — or :data:`CLOSE_SECONDS`
have passed, and then the answer is «not closed» and never «closed» (M6 of the milestone).
"""

from __future__ import annotations

import asyncio
import ctypes
import os
import signal
from collections.abc import Callable
from contextlib import suppress
from typing import Any, Final, Literal

__all__ = ["CLOSE_SECONDS", "LIBRARY", "QUIET_ROUNDS", "Seatbelt", "Question", "loaded"]

LIBRARY: Final = "/usr/lib/libSystem.B.dylib"
QUIET_ROUNDS: Final = 25
ROUND_SECONDS: Final = 0.01
CLOSE_SECONDS: Final = 10.0

_NO_REPORT: Final = 0x40000000
"""``SANDBOX_CHECK_NO_REPORT``: a question is not a denial, and leaves no line in the log."""
_BY_USER: Final = 4
"""``PROC_UID_ONLY`` of ``proc_listpids``."""
_UNDECLARED: Final = "ela.fence.nobody.declared.this"

Question = tuple[str, Literal["path", "name", "any"], str]
"""One question to the kernel: the operation, what its argument is, the argument — ``any`` when the
operation is asked of with no argument, which a fence that opens it for one thing alone refuses."""
_KINDS: Final = {"any": 0, "path": 1, "name": 2}


class Seatbelt:
    """The two calls of the system, and what ELA asks with them."""

    __slots__ = ("_system", "_user")

    def __init__(self, system: Any, user: int) -> None:
        system.sandbox_check.restype = ctypes.c_int
        # The three regular arguments, by type: what follows is variadic, and on Apple's ARM a
        # variadic argument travels another way.
        system.sandbox_check.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        self._system = system
        self._user = user

    def fenced(self, pid: int) -> bool:
        """Whether ``pid`` is in a fence, whichever it is."""
        return bool(self._system.sandbox_check(pid, None, 0) == 1)

    def may(self, pid: int, question: Question) -> bool:
        """Whether the kernel would let ``pid`` do this one thing.

        **Ask only about a path that is there.** Of one that is not, the call says «no» whoever
        asks — a process in no fence too —: a question that cannot fail (measured, 2026-12-25)."""
        operation, kind, argument = question
        answer = self._system.sandbox_check(
            pid, operation.encode(), _KINDS[kind] | _NO_REPORT, ctypes.c_char_p(argument.encode())
        )
        return bool(answer == 0)

    def holds(self, pid: int, mark: str) -> bool:
        """Whether ``pid`` is in the fence that carries ``mark``: it may look the mark up, and may
        not look up a name no profile declares — which a process with no fence could."""
        return (
            self.fenced(pid)
            and self.may(pid, ("mach-lookup", "name", mark))
            and not self.may(pid, ("mach-lookup", "name", _UNDECLARED))
        )

    def marked(self, mark: str) -> tuple[int, ...]:
        """Every process of this user in the fence of ``mark``, now."""
        return tuple(pid for pid in self._pids() if self.holds(pid, mark))

    async def close(self, *marks: str, within: float = CLOSE_SECONDS) -> bool:
        """End every process of the fences of ``marks``; whether nobody is left."""
        clock = asyncio.get_running_loop().time
        deadline = clock() + within
        quiet = 0
        while quiet < QUIET_ROUNDS:
            if clock() >= deadline:
                return False
            found = [pid for mark in marks for pid in self.marked(mark)]
            quiet = 0 if found else quiet + 1
            for pid in found:
                with suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)
            await asyncio.sleep(ROUND_SECONDS)
        return True

    def _pids(self) -> list[int]:
        size = ctypes.sizeof(ctypes.c_int)
        room = self._system.proc_listpids(_BY_USER, self._user, None, 0) // size + 64
        found = (ctypes.c_int * room)()
        told = self._system.proc_listpids(_BY_USER, self._user, found, ctypes.sizeof(found))
        return [pid for pid in found[: told // size] if pid > 0]


def loaded(load: Callable[[str], Any] | None = None) -> Seatbelt | None:
    """The kernel's answers on this machine, or ``None`` where there is no Seatbelt to ask: there a
    project does not start, and nothing pretends to be a fence."""
    try:
        system = (ctypes.CDLL if load is None else load)(LIBRARY)
        return Seatbelt(system, os.getuid())
    except (OSError, AttributeError):
        return None
