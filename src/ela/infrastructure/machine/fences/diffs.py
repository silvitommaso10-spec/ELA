"""What changed between two commits, as the user and the judge see it (M14.7, ADR 0084 §4).

**It does not obey the project** (decision 54): a line of ``.gitattributes`` makes git say «Binary
files differ» in the place of a change, and here the attributes come from an empty tree, with no
``textconv`` and no program of anybody's. **That a file is binary is what its bytes say**, and it is
said; one that was text before the change and is not after it — a zero byte is enough — is asked for
again as text, and shown with that byte in sight.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import batched
from typing import Final

from ela.infrastructure.machine.fences.shown import visible
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import FileDiff, Ran

__all__ = ["EMPTY_TREE", "READ_MOST", "differences"]

EMPTY_TREE: Final = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # pragma: allowlist secret
"""The tree with nothing in it: every repository has it."""
READ_MOST: Final = 50_000_000
"""The most bytes of one answer of git ELA keeps to look at the work: more is a refusal, and never a
part taken for the whole."""
LINES_MOST: Final = 2_000
"""How many lines of one file's change are shown; the others are counted."""
AT_ONCE: Final = 200
_BLIND: Final = (f"--attr-source={EMPTY_TREE}", "--literal-pathspecs", "-c", "core.quotePath=false")
_PLAIN: Final = ("--no-ext-diff", "--no-textconv", "--no-renames", "--no-color")
_HEADER: Final = b"diff --git "


class Unread(Exception):
    """Git did not answer, or answered more than ELA reads."""


async def differences(shop: Workshop, since: str, until: str, stop: Halt) -> tuple[FileDiff, ...]:
    """What changed from ``since`` to ``until``, file by file, in git's order; :class:`Unread` when
    it cannot be told whole."""
    counted = await _counts(shop, (since, until), stop)
    pieces = _pieces(await asked(shop, (*_BLIND, "diff", *_PLAIN, since, until), stop))
    if len(pieces) != len(counted):
        raise Unread(f"git counts {len(counted)} files and shows {len(pieces)}")
    opaque = [path for path, counts in counted if counts is None]
    was_text = {
        path
        for some in batched(opaque, AT_ONCE)
        for path, counts in await _counts(shop, (EMPTY_TREE, since, "--", *some), stop)
        if counts is not None
    }
    return tuple(
        [
            await _forced(shop, since, until, path, stop)
            if path in was_text
            else _file(path, counts, piece)
            for (path, counts), piece in zip(counted, pieces, strict=True)
        ]
    )


async def asked(shop: Workshop, arguments: Sequence[str], stop: Halt) -> bytes:
    """What ELA's git answers, whole."""
    ran = await shop.git(arguments, stop, most=READ_MOST)
    if ran.code != 0:
        raise Unread(why(ran))
    if ran.stdout.total > READ_MOST:
        raise Unread(f"there are more than {READ_MOST} bytes to look at")
    return ran.stdout.head


def why(ran: Ran) -> str:
    words = (ran.failure or ran.stderr.head.decode(errors="replace")).strip()[:300]
    return f"git ended {ran.ending} {ran.code}: {words}"


async def _counts(
    shop: Workshop, between: Sequence[str], stop: Halt
) -> list[tuple[str, tuple[int, int] | None]]:
    """The files that differ, each with its lines added and removed, or ``None`` for one that is no
    text."""
    said = await asked(shop, (*_BLIND, "diff", *_PLAIN, "--numstat", "-z", *between), stop)
    found: list[tuple[str, tuple[int, int] | None]] = []
    for line in said.split(b"\0")[:-1]:
        added, removed, path = line.split(b"\t", 2)
        counts = None if added == b"-" else (int(added), int(removed))
        found.append((path.decode(errors="surrogateescape"), counts))
    return found


def _pieces(patch: bytes) -> list[bytes]:
    """The patch, one piece a file. A line that begins as a header is one: whatever a file holds
    comes after a sign. A file that became a link has two, one after the other, and is one file."""
    pieces: list[tuple[bytes, list[bytes]]] = []
    for line in patch.split(b"\n")[:-1]:
        if line.startswith(_HEADER) and (not pieces or pieces[-1][0] != line):
            pieces.append((line, []))
        pieces[-1][1].append(line)
    return [b"\n".join(lines) for _, lines in pieces]


async def _forced(shop: Workshop, since: str, until: str, path: str, stop: Halt) -> FileDiff:
    """The change of a file that was text and is not any more, as text: the counts are ELA's,
    because git has none."""
    asks = (*_BLIND, "diff", *_PLAIN, "--text", since, until, "--", path)
    piece = await asked(shop, asks, stop)
    changed = [line for line in _body(piece) if line[:1] in (b"+", b"-")]
    added = sum(line[:1] == b"+" for line in changed)
    return _file(path, (added, len(changed) - added), piece)


def _body(piece: bytes) -> list[bytes]:
    """The lines of a piece after its headers."""
    lines, inside = [], False
    for line in piece.split(b"\n"):
        inside = inside or line.startswith(b"@@")
        if inside:
            lines.append(line)
    return lines


def _file(path: str, counts: tuple[int, int] | None, piece: bytes) -> FileDiff:
    lines = visible(piece).split("\n")
    left = max(len(lines) - LINES_MOST, 0)
    return FileDiff(
        path=visible(path),
        added=0 if counts is None else counts[0],
        removed=0 if counts is None else counts[1],
        text="\n".join(lines[:LINES_MOST]).rstrip("\n"),
        left_out=left,
        binary=counts is None,
    )
