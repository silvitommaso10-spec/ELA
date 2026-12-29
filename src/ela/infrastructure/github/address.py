"""The name of a repository in an address of GitHub, as a folder writes it (M14.7, ADR 0085 §1)."""

from __future__ import annotations

import re
from typing import Final

from ela.domain import REPOSITORY_PATTERN

__all__ = ["named_in"]

_ADDRESS: Final = re.compile(
    r"(?:https://(?:[^/@\s]*@)?github\.com/|(?:ssh://)?git@github\.com[:/])([^\s?#]+?)(?:\.git)?/?",
    re.IGNORECASE,
)


def named_in(address: str) -> str | None:
    """The ``owner/name`` that ``address`` is of, when it is of a repository on GitHub, and nothing
    else of it: whoever put a key in it finds it nowhere in what ELA says."""
    found = _ADDRESS.fullmatch(address)
    named = "" if found is None else found.group(1)
    return named if re.fullmatch(REPOSITORY_PATTERN, named) else None
