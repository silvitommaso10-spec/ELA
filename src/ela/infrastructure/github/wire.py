"""What is said to a git server to move one name, and what it answers (M14.7, ADR 0085 §3).

Pure. ELA speaks it by itself so that **the key never reaches a git**: the one of the archive only
packs, with no network. It is the protocol ``git push`` speaks over HTTP: the names that are there,
then one line — from which commit, to which, which name — and the pack.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Final

__all__ = ["Answer", "NotGit", "answer_of", "names_of", "to_move"]

_LINE: Final = re.compile(rb"([0-9a-f]{40}|[0-9a-f]{64}) (refs/[^\0\n]+)")
_END: Final = b"0000"


class NotGit(ValueError):
    """What came is not what a git server says."""


@dataclass(frozen=True, slots=True)
class Answer:
    """Whether the name moved; ``why`` is the server's word when it did not, and is shown to
    nobody."""

    moved: bool
    why: bytes = b""


def _said(line: bytes) -> bytes:
    return b"%04x" % (len(line) + 4) + line


def _lines(body: bytes) -> Iterator[bytes]:
    at = 0
    while at < len(body):
        size = body[at : at + 4]
        if re.fullmatch(rb"[0-9a-fA-F]{4}", size) is None:
            raise NotGit("a line without its length")
        length = int(size, 16)
        if length == 0:
            at += 4
            continue
        if length < 4 or at + length > len(body):
            raise NotGit("a line that is not whole")
        yield body[at + 4 : at + length]
        at += length


def names_of(body: bytes) -> Mapping[str, str]:
    """Every name the server has, and its commit. An empty repository has none."""
    lines = list(_lines(body))
    if not lines or lines[0].strip() != b"# service=git-receive-pack":
        raise NotGit("not the names of a repository")
    names: dict[str, str] = {}
    for line in lines[1:]:
        found = _LINE.fullmatch(line.split(b"\0", 1)[0].rstrip(b"\n"))
        if found is not None:
            names[found[2].decode(errors="surrogateescape")] = found[1].decode()
    return names


def to_move(name: str, old: str | None, new: str, pack: bytes) -> bytes:
    """The body that asks for ``name`` to go from ``old`` to ``new``, and for nothing else: there is
    no other line in it, and ``new`` is a commit, so it deletes nothing."""
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", new) is None or not new.strip("0"):
        raise ValueError("a name goes to a commit")
    told = " report-status" + (" object-format=sha256" if len(new) == 64 else "")
    line = f"{old or '0' * len(new)} {new} {name}\0{told}"
    return _said(line.encode()) + _END + pack


def answer_of(body: bytes, name: str) -> Answer:
    """What the server says became of ``name``. **Only its own word is a yes.**"""
    lines = [one.rstrip(b"\n") for one in _lines(body)]
    if not lines or not lines[0].startswith(b"unpack "):
        raise NotGit("not the answer to a push")
    if lines[0] != b"unpack ok":
        return Answer(False, lines[0])
    for line in lines[1:]:
        if line == b"ok " + name.encode():
            return Answer(True)
        if line.startswith(b"ng " + name.encode() + b" "):
            return Answer(False, line)
    raise NotGit("it does not say what became of the name")
