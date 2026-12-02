"""Run a command in a session of its own, wait for it, and pass its exit on (M9.5b, ADR 0076).

    .venv/bin/python -I tests/own_session.py <command> [arguments...]

**Why.** The suite stops children of its own with ``SIGSTOP`` — the driver of Playwright, to build
one that does not answer — and the driver sits in the process group of whoever launched pytest. On
the macOS runner of the CI that group is a job of ``launchd``, in the session of ``launchd``: when a
member ``launchd`` adopted exits, the kernel finds the group orphaned and, a member being stopped,
sends ``SIGHUP`` to all of it — ``Runner.Listener`` too, and the runner is lost (run 45929738560).
In a session of its own the suite's group is never counted for that exit: the kernel counts a member
only when its parent is in **the same session** and another group (``fixjobc``, ADR 0076).

**What it does.** The command runs in a new session (``start_new_session``), with the launcher's
streams and environment as they are. Every ``SIGINT``, ``SIGTERM`` and ``SIGHUP`` the launcher
receives goes to the command's process group, each time it arrives: the runner of the CI signals
the process of the step and nothing else, which is why the step ``exec``s this file and why this
file does not ``exec`` the command. **It never kills**: after handing a signal on it waits — for the
command, not for its group — until the command exits or the runner's ``SIGKILL`` ends the wait. It
exits with the command's code, or with 128 plus the number of the signal that ended the command.

**Only the standard library** (a test reads the imports): it runs with ``-I``, outside the suite,
and ``tests/conftest.py`` imports it on every system for :func:`refusal`, the guard that keeps the
suite from starting in the session of ``launchd``. The names only POSIX has are touched only to
launch.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
from collections.abc import Callable, Sequence
from typing import Final, TextIO

COMMAND: Final = ".venv/bin/python -I tests/own_session.py make check"
"""How the suite runs in a session of its own: the step ``make check`` of ``ci.yml`` is ``exec ``
and this, and the guard's sentence names it — so the sentence cannot name what the CI does not
run (decision 159 (c))."""

PASSED_ON: Final = ("SIGINT", "SIGTERM", "SIGHUP")
"""The signals handed to the command's group, by name: ``SIGHUP`` is not Windows's, and this module
is imported there too."""

USAGE: Final = "usage: python -I tests/own_session.py <command> [arguments...]"

NOT_POSIX: Final = (
    "own_session: a session of its own is POSIX's (os.setsid), and this system has none"
)

REFUSED: Final = (
    "the suite does not start in the session of launchd (pid 1) on a Mac: it stops children of its "
    "own with SIGSTOP, and there, when a process launchd adopted exits, the kernel sends SIGHUP to "
    "the whole process group — on a runner of the CI, to the runner too (ADR 0076, M9.5b). Launch "
    f"it in a session of its own: {COMMAND}"
)
"""What the guard says when the suite is in the session of ``launchd``."""

UNREAD: Final = (
    "the suite does not start on a Mac without knowing its session (ADR 0076, M9.5b): "
    "the session of {what} was not read — os.getsid({pid}): {error}"
)
"""What the guard says when it cannot read a session: a guard that lets the suite through at its
first error looks armed and can never fire (decision 159 (b))."""

READ: Final = ((0, "this process"), (1, "pid 1, launchd"))


def refusal(kernel: str, session_of: Callable[[int], int]) -> str | None:
    """Why the suite must not start, or ``None``. The sessions are read on ``darwin`` only — where
    the rule of the kernel is measured — and nothing is read or said anywhere else (decision 159
    (a)). ``kernel`` is ``sys.platform``, which ``make check-linux`` does not pretend."""
    if kernel != "darwin":
        return None
    sessions = []
    for pid, what in READ:
        try:
            sessions.append(session_of(pid))
        except Exception as error:
            return UNREAD.format(what=what, pid=pid, error=f"{type(error).__name__}: {error}")
    if sessions[0] == sessions[1]:
        return REFUSED
    return None


class Forwarder:
    """What the launcher does with a signal: it hands it to the command's group, each time it
    arrives. One that arrives before the command exists is kept, and handed on as soon as it does.
    A group that is gone is not an error: the command left between the signal and its handing on
    (decision 158 (e))."""

    def __init__(self, kill: Callable[[int, int], None]) -> None:
        self._kill = kill
        self._group: int | None = None
        self._kept: list[int] = []

    def __call__(self, number: int, frame: object = None) -> None:
        if self._group is None:
            self._kept.append(number)
            return
        self._hand(self._group, number)

    def started(self, group: int) -> None:
        """The command exists, and ``group`` is its group: what was kept goes now, in order."""
        while self._kept:
            self._hand(group, self._kept.pop(0))
        self._group = group
        while self._kept:
            self._hand(group, self._kept.pop(0))

    def _hand(self, group: int, number: int) -> None:
        with contextlib.suppress(ProcessLookupError):
            self._kill(group, number)


def main(argv: Sequence[str], *, posix: bool | None = None, err: TextIO | None = None) -> int:
    """Run ``argv`` in a session of its own and return what the launcher exits with."""
    out = sys.stderr if err is None else err
    if not argv:
        print(USAGE, file=out)
        return 2
    if posix is None:
        posix = hasattr(os, "setsid")
    if not posix:
        print(NOT_POSIX, file=out)
        return 2
    forwarder = Forwarder(os.killpg)
    for name in PASSED_ON:
        signal.signal(getattr(signal, name), forwarder)
    try:
        command = subprocess.Popen(list(argv), start_new_session=True)
    except OSError as error:
        print(f"own_session: {argv[0]} did not start: {error}", file=out, flush=True)
        return 127
    print(
        f"own_session: pid {command.pid}, in a session of its own: {' '.join(argv)}",
        file=out,
        flush=True,
    )
    forwarder.started(command.pid)
    code = command.wait()
    if code < 0:
        name = signal.Signals(-code).name
        print(f"own_session: {argv[0]} ended by signal {-code} ({name})", file=out, flush=True)
        return 128 - code
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
