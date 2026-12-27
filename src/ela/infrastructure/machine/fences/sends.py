"""What of a project would leave for GitHub, read from ELA's own repository, and the pack of it
(M14.7, ADR 0085 §3, §4).

**Here git has no network and no key**: it says what a repository with some commits has not, and
packs it; who sends it is somebody else. A commit that was there before ELA began is the user's, and
leaves with the history of the branch: it is counted. **Every commit that leaves is looked at for
the shape of a key**: the check of ELA's saw the work as it ends, and what a session put in and took
out again leaves too.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
from collections.abc import AsyncIterator, Iterable, Iterator, Sequence
from pathlib import Path
from typing import Final

from ela.infrastructure.github.address import named_in
from ela.infrastructure.github.workflows import FOLDER, expected, is_one, together, workflow_of
from ela.infrastructure.machine.fences.diffs import EMPTY_TREE, READ_MOST, Unread, asked, why
from ela.infrastructure.machine.fences.looks import has_a_key, split
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import ToSend, Workflow

__all__ = ["descends", "origin_of", "pack_of", "to_send", "workflows_of"]

_COMMIT: Final = re.compile(r"[0-9a-f]{40}")
_BEGUN: Final = re.compile(
    rb"tree " + EMPTY_TREE.encode() + rb"\n"
    rb"author ELA <ela@localhost> \d+ [+-]\d{4}\ncommitter ELA <ela@localhost> \d+ [+-]\d{4}\n"
    rb"\nThe start of the project\n"
)
"""The commit ELA begins an empty project from. Whoever writes one like it has written nothing."""


async def origin_of(shop: Workshop, source: Path, stop: Halt) -> str | None:
    """The ``owner/name`` that ``source`` calls its origin, when it is on GitHub. **Of the address
    only that is taken**: some have a key written in them."""
    asks = ("-C", str(source), "config", "--local", "--get", "remote.origin.url")
    ran = await shop.git(asks, stop, reads=(source,))
    if ran.code == 1:  # it has none
        return None
    if ran.code != 0:
        raise Unread("git did not say where the folder comes from")
    return named_in(ran.stdout.head.decode(errors="replace").strip())


async def workflows_of(
    shop: Workshop, commit: str, branch: str, base: str, there: Sequence[Workflow], stop: Halt
) -> tuple[Workflow, ...]:
    """The workflows ``commit`` carries — the files GitHub looks for, by the names it looks for —
    with the ones ``base`` has ``there``."""
    listed = ("ls-tree", "-z", "--full-tree", commit, f"{FOLDER}/")
    found: list[tuple[str, str]] = []
    for line in (await asked(shop, listed, stop)).split(b"\0")[:-1]:
        what, path = line.split(b"\t", 1)
        _, kind, blob = what.decode().split()
        name = path.decode(errors="replace")
        if kind == "blob" and is_one(name):
            found.append((name, blob))
    held = {blob: content async for blob, content in _contents(shop, [it for _, it in found], stop)}
    # In a thread, and one at a time: a long one takes a third of a second, and there may be many.
    ours = [
        await asyncio.to_thread(workflow_of, name, held[blob], branch, base) for name, blob in found
    ]
    every = together(ours, there)
    if not every:
        return ()
    _, _, words = (await asked(shop, ("cat-file", "commit", commit), stop)).partition(b"\n\n")
    return tuple(expected(one, words) for one in every)


async def to_send(
    shop: Workshop, base: str, commit: str, there: Sequence[str], at: str | None, stop: Halt
) -> ToSend:
    """What a repository that has the commits ``there`` would get with ``commit``; the project began
    at ``base``."""
    known = await _known(shop, there, stop)
    new = await _listed(shop, commit, known, stop)
    yours = await _listed(shop, base, known, stop)
    if yours == [base] and await _is_the_start(shop, base, stop):
        yours = []
    goes_on = at is None or (at in known and await descends(shop, at, commit, stop))
    roots = [] if known else await _roots(shop, commit, stop)
    bad = await _with_a_key(shop, commit, known, new, stop) if new else ()
    return ToSend(
        commits=len(new),
        yours=len(yours),
        first=yours[0] if yours else None,
        last=yours[-1] if yours else None,
        which=hashlib.sha256("\n".join(yours).encode()).hexdigest() if yours else "",
        keys=tuple(one for one in bad if one in yours),
        with_keys=tuple(one for one in bad if one not in yours),
        goes_on=goes_on,
        common=bool(known),
        roots=tuple(roots),
    )


async def pack_of(
    shop: Workshop, commit: str, there: Sequence[str], stop: Halt, *, most: int
) -> bytes:
    """``commit`` and what it needs that is not ``there``."""
    typed = _ranged(commit, await _known(shop, there, stop))
    asks = ("pack-objects", "--revs", "--stdout", "--delta-base-offset", "-q")
    ran = await shop.git(asks, stop, typed=typed, most=most)
    if ran.code != 0:
        raise Unread(why(ran))
    if ran.stdout.total > most:
        raise Unread(f"what would leave is more than {most} bytes: ELA does not send it")
    return ran.stdout.head


# --- git ----------------------------------------------------------------------------------------


def _ranged(commit: str, known: Iterable[str]) -> bytes:
    return "".join(f"{one}\n" for one in (commit, *(f"^{it}" for it in known))).encode()


async def _known(shop: Workshop, there: Sequence[str], stop: Halt) -> list[str]:
    """Which commits of ``there`` ELA has too. Another one may lead to ours and ELA cannot tell:
    then it says that more would leave than really does, and never less."""
    wanted = sorted({one for one in there if _COMMIT.fullmatch(one)})
    if not wanted:
        return []
    typed = "".join(f"{one}\n" for one in wanted).encode()
    ran = await shop.git(("cat-file", "--batch-check"), stop, typed=typed, most=READ_MOST)
    if ran.code != 0 or ran.stdout.total > READ_MOST:
        raise Unread(why(ran))
    lines = [line.split() for line in ran.stdout.head.decode().splitlines()]
    return [line[0] for line in lines if line[1] == "commit"]


async def _listed(shop: Workshop, commit: str, known: Iterable[str], stop: Halt) -> list[str]:
    """The commits up to ``commit`` that none of ``known`` leads to, the oldest first."""
    asks = ("rev-list", "--topo-order", "--reverse", "--stdin")
    ran = await shop.git(asks, stop, typed=_ranged(commit, known), most=READ_MOST)
    if ran.code != 0 or ran.stdout.total > READ_MOST:
        raise Unread(why(ran))
    return ran.stdout.head.decode().split()


async def _roots(shop: Workshop, commit: str, stop: Halt) -> list[str]:
    """The commits its history began from: two histories with a commit in common have one of these
    in common."""
    return (await asked(shop, ("rev-list", "--max-parents=0", commit), stop)).decode().split()


async def _is_the_start(shop: Workshop, base: str, stop: Halt) -> bool:
    return _BEGUN.fullmatch(await asked(shop, ("cat-file", "commit", base), stop)) is not None


async def descends(shop: Workshop, at: str, commit: str, stop: Halt) -> bool:
    """**A git server does not ask this**: that a branch only goes on is checked by who sends."""
    ran = await shop.git(("merge-base", "--is-ancestor", at, commit), stop)
    if ran.code not in (0, 1):
        raise Unread(why(ran))
    return ran.code == 0


# --- the shape of a key -------------------------------------------------------------------------


async def _with_a_key(
    shop: Workshop, commit: str, known: Iterable[str], new: Sequence[str], stop: Halt
) -> tuple[str, ...]:
    """Which of them carry the shape of a key: in a name, in a file or in their own words."""
    logged = ("log", "--raw", "-z", "-m", "--root", "--no-renames", "--no-abbrev", "--format=%H")
    ran = await shop.git((*logged, "--stdin"), stop, typed=_ranged(commit, known), most=READ_MOST)
    if ran.code != 0:
        raise Unread(why(ran))
    if ran.stdout.total > READ_MOST:
        raise Unread("the commits that are not on GitHub yet are too many to look at")
    carried: dict[str, set[str]] = {one: {one} for one in new}
    """Each object, and the commits that brought it."""
    bad: set[str] = set()
    for by, blob, path in _brought(ran.stdout.head):
        if has_a_key(path):
            bad.add(by)
        if blob is not None:
            carried.setdefault(blob, set()).add(by)
    async for one, content in _contents(shop, tuple(carried), stop):
        await asyncio.sleep(0)  # a tenth of a second for a megabyte: ELA goes on between two
        if has_a_key(content):
            bad |= carried[one]
    return tuple(one for one in new if one in bad)


def _brought(raw: bytes) -> Iterator[tuple[str, str | None, bytes]]:
    """What each commit touches: the commit, the object it leaves there, the path."""
    commit, words = "", iter(raw.split(b"\0"))
    for word in words:
        said = word.lstrip(b"\n")
        if said.startswith(b":"):
            _, mode, _, blob, _ = said.decode().split()
            kept = mode not in ("000000", "160000")
            yield commit, blob if kept else None, next(words)
        elif said:
            commit = said.decode().strip()


async def _contents(
    shop: Workshop, objects: Sequence[str], stop: Halt
) -> AsyncIterator[tuple[str, bytes]]:
    """The bytes of each object, some at a time: a history may be larger than what ELA keeps."""
    if not objects:
        return
    typed = "".join(f"{one}\n" for one in objects).encode()
    ran = await shop.git(("cat-file", "--batch-check"), stop, typed=typed, most=READ_MOST)
    if ran.code != 0 or ran.stdout.total > READ_MOST:
        raise Unread(why(ran))
    some: list[str] = []
    room = READ_MOST
    for line in ran.stdout.head.decode().splitlines():
        one, _, size = line.split()
        needs = int(size) + 200
        if needs > READ_MOST:
            raise Unread(f"a file of {size} bytes would leave, and ELA cannot look at it")
        if needs > room:
            for found in await _read(shop, some, stop):
                yield found
            some, room = [], READ_MOST
        some.append(one)
        room -= needs
    for found in await _read(shop, some, stop):
        yield found


async def _read(shop: Workshop, objects: Sequence[str], stop: Halt) -> Iterator[tuple[str, bytes]]:
    typed = "".join(f"{one}\n" for one in objects).encode()
    ran = await shop.git(("cat-file", "--batch"), stop, typed=typed, most=READ_MOST)
    if ran.code != 0 or ran.stdout.total > READ_MOST:
        raise Unread(why(ran))
    return split(ran.stdout.head)
