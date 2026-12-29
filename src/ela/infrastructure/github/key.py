"""The key of GitHub, read from its file at every use and kept nowhere (M14.7, ADR 0085 §3).

ELA takes one kind only, the one that is **limited to the repositories the user chose**: GitHub
gives each kind a shape of its own, and one of the old ones, that open everything their owner can,
is refused for what it is, before anybody is asked whether it is good. The file is the user's, no
link, and open to nobody else. Why it is not read is said; what is in it never is.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from typing import Final

from pydantic import SecretStr

from ela.domain import ErrorMetadata
from ela.ports import GITHUB_KEY

__all__ = ["read_key"]

_LIMITED: Final = re.compile(r"github_pat_[A-Za-z0-9_]{50,300}")
_WIDE: Final = re.compile(r"gh[pousr]_|[0-9a-f]{40}$")
"""The shapes of the others: the old keys, the ones of ``gh`` and of an application."""
_MOST: Final = 1_000
_READS: Final = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_NONBLOCK", 0)
)
"""Windows has none of the three, and there no file is read: ELA starts there all the same."""


def read_key(path: Path | None) -> SecretStr | ErrorMetadata:
    """The key in the file ``path``, or why ELA does not use it."""
    if path is None:
        return _no("ELA has no key for GitHub: ELA_GITHUB_TOKEN_FILE names no file")
    mine = getattr(os, "getuid", None)
    if mine is None:
        return _no("ELA cannot tell here whose a file is, and reads no key for GitHub")
    try:
        opened = os.open(path, _READS)
    except OSError as error:
        why = "it is a link" if path.is_symlink() else (error.strerror or "it cannot be opened")
        return _no(f"the file of the key for GitHub is not read: {why}")
    try:
        found = os.fstat(opened)
        if not stat.S_ISREG(found.st_mode):
            return _no("the file of the key for GitHub is not a file")
        if found.st_uid != mine():
            return _no("the file of the key for GitHub is of somebody else")
        if stat.S_IMODE(found.st_mode) != 0o600:
            return _no(
                "the file of the key for GitHub has to be yours alone, with the mode 0600: "
                f"it is {stat.S_IMODE(found.st_mode):04o}"
            )
        written = os.read(opened, _MOST).decode("ascii", errors="replace").strip()
    finally:
        os.close(opened)
    if _LIMITED.fullmatch(written):
        return SecretStr(written)
    if _WIDE.match(written):
        return _no(
            "the key for GitHub is one that opens everything: ELA takes only one that is limited "
            "to the repositories you chose"
        )
    return _no("what is in the file is not a key of GitHub limited to some repositories")


def _no(why: str) -> ErrorMetadata:
    return ErrorMetadata(code=GITHUB_KEY, message=why)
