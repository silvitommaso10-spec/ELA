"""The stand-in of ``security``: why a login made in a fence is kept (M14.7, ADR 0083 §3).

Before it writes the login to its file, Claude Code asks ``security`` whether the keychain holds
one already. «It is not there» (44) lets it go on; a ``security`` that cannot start stops it, and
the login is lost — it happened to the first real login, on 2026-12-25 at 00:44 —, and a token that
has run out is not even renewed. The real ``security`` stays shut: it is the way to the keychain.
So the fences of Claude Code find first a program of ELA with that name, which answers 44 and does
nothing else.

It rests on how one version of Claude Code is made, which is why the suite is red when the lock
names a version the proof was not repeated with (decision 72).
"""

from __future__ import annotations

import hashlib
import os
import secrets
import shutil
from pathlib import Path
from typing import Final

__all__ = [
    "ANSWER",
    "ANSWER_SECONDS",
    "FINGERPRINT",
    "NAME",
    "PROVED_WITH",
    "SHIPPED",
    "install",
    "whole",
]

SHIPPED: Final = Path(__file__).with_name("no_keychain")
"""The program as the repository carries it."""
FINGERPRINT: Final = (
    "4b2ba692eac8bd19c14d414f0a77c23f9fe3b460c8cc04ab792b7110c9ec7079"  # pragma: allowlist secret
)
NAME: Final = "security"
"""What it is called in the folder of the fence, and only there."""
ANSWER: Final = 44
"""``errSecItemNotFound`` as ``security`` exits with it."""
ANSWER_SECONDS: Final = 1.0
"""How long the proof before a session waits: Claude Code waits two seconds, then gives up keeping
the login; the first start of a new copy took up to 1.1 s, and the next ones about ten
milliseconds."""
PROVED_WITH: Final = "0.2.205"
"""The version of ``claude-agent-sdk`` the red and the green of decision 66 were last run with: a
login that is lost without the stand-in and kept with it, a token renewed only with it."""


def whole(program: Path) -> bool:
    """Whether ``program`` is the stand-in, byte for byte, and a file of its own."""
    try:
        if program.is_symlink() or not program.is_file():
            return False
        return hashlib.sha256(program.read_bytes()).hexdigest() == FINGERPRINT
    except OSError:
        return False


def install(folder: Path, *, shipped: Path = SHIPPED) -> Path | None:
    """The stand-in in ``folder``, under its name: installed once, and left alone after — a new copy
    is a new program for macOS, which looks at it again. ``None`` if it cannot be there whole, and
    then no session starts. **One that changed is not put right**: no fence writes there, so
    whoever changed it was not a session, and the user is who has to know (decision 66)."""
    program = folder / NAME
    if os.path.lexists(program):
        return program if whole(program) else None
    if not whole(shipped):
        return None
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        # A name of its own: two that install at once are two copies, and the last one stays.
        fresh = folder / f".{NAME}.{secrets.token_hex(8)}"
        try:
            shutil.copyfile(shipped, fresh)
            fresh.chmod(0o500)
            os.replace(fresh, program)
        finally:
            fresh.unlink(missing_ok=True)
    except OSError:
        return None
    return program if whole(program) else None
