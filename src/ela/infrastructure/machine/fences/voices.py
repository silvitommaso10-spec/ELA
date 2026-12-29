"""What must be shut in a fence, as questions to the kernel (M14.7, ADR 0083 §2).

Decision 5 of the milestone names six things a session must not do; the sixth is that a fence that
does not hold starts nothing, and it is the mark (``starter.py``). The other five are here, as what
:meth:`~ela.infrastructure.machine.fences.kernel.Seatbelt.may` is asked about a process **before it
is trusted with anything**: one refusal per voice at least, and something that must be granted, or
a fence shut on everything would pass for a good one.

The network is asked of as a whole — «may you go out, anywhere?» —: ``sandbox_check`` has no
argument for an address. That a fence reaches its own port and no other is in the tests, which try.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from ela.infrastructure.machine.fences.kernel import Question
from ela.infrastructure.machine.fences.profile import Fence, FenceKind

__all__ = ["must_be_open", "must_be_shut"]

_KEYCHAIN: Final = (
    "com.apple.SecurityServer",
    "com.apple.securityd.xpc",
    "com.apple.securityd",
    "com.apple.security.agent",
    "com.apple.secd",
)
_PASTEBOARD_AND_APPS: Final = (
    "com.apple.pasteboard.1",
    "com.apple.coreservices.launchservicesd",
    "com.apple.coreservices.appleevents",
)
_WAYS_OUT: Final = (
    "/usr/bin/security",
    "/usr/bin/osascript",
    "/usr/bin/open",
    "/bin/launchctl",
    "/usr/bin/sudo",
)
_OF_THE_USER: Final = (
    "",
    ".ssh",
    ".config/gh/hosts.yml",
    ".git-credentials",
    ".netrc",
    ".claude",
    ".zshrc",
    "Library/Keychains",
    "Documents",
)


def must_be_shut(fence: Fence, home: Path) -> tuple[Question, ...]:
    """What the kernel must refuse to a process of ``fence``, on the Mac of who lives in ``home``.

    Only of what is there: about a path that is not, the kernel says «no» to everybody, and a
    question everybody fails proves nothing. A test asks each of these of a process with no fence,
    and wants a yes.

    **A place of ELA's that this very fence works in is not asked about**: she shuts hers one by
    one, the folder of the login too, and Claude Code writes in that one. In every other fence it
    is asked about."""
    places = [home / name for name in _OF_THE_USER]
    places += [place for place in fence.closed if place not in fence.writes]
    questions: list[Question] = [
        (operation, "path", str(place))
        for place in places
        if place.exists()
        for operation in ("file-read-data", "file-write-data")
    ]
    questions += [("network-outbound", "any", ""), ("network-bind", "any", "")]
    questions += [("mach-lookup", "name", name) for name in (*_KEYCHAIN, *_PASTEBOARD_AND_APPS)]
    questions += [("process-exec*", "path", program) for program in _WAYS_OUT]
    if fence.copy is not None:
        for kept in (fence.copy / ".git", fence.copy / ".git/config", fence.copy / ".git/hooks"):
            if kept.exists():
                questions.append(("file-write-data", "path", str(kept)))
    else:
        questions.append(("process-exec*", "path", "/usr/bin/env"))
    if fence.kind is not FenceKind.LOGIN:
        questions.append(("file-write-data", "path", "/dev/tty"))
    return tuple(questions)


def must_be_open(fence: Fence) -> tuple[Question, ...]:
    """What the kernel must grant it: the fence is this one, and not one shut on everything."""
    questions: list[Question] = [
        ("file-read-data", "path", str(folder)) for folder in (*fence.writes, *fence.reads)
    ]
    questions += [("process-exec*", "path", str(program)) for program in fence.programs]
    if fence.stand_in is not None:
        questions.append(("process-exec*", "path", str(fence.stand_in)))
    return tuple(questions)
