"""What ELA reads of a folder before it takes it, and of the commits of a session before anything
of them is a file on the disk (M14.7, ADR 0084 §2, §4).

Everything here is read by ELA's git in the archive's fence, from the objects: the names, the modes
and the bytes that a commit carries. **Every new commit is looked at, and not the last one alone**
(decision 98): what one brings and the next takes away would still go out with the history.
"""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

import ela
from ela.domain import ELA_FIRST_COMMIT
from ela.infrastructure.machine.fences.diffs import READ_MOST, Unread, asked, why
from ela.infrastructure.machine.fences.shown import visible
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import ELA_ITSELF, FROM_OUTSIDE, NAMES_TAKEN, FoundFolder, WorkSeen

__all__ = ["Refused", "arrived", "found", "from_here", "has_a_key", "seen_of", "split"]

FIRST_COMMIT: Final = ELA_FIRST_COMMIT
SHAPE: Final = ("ela/domain.py", "ela/permissions/guardian.py", "ela/composition/root.py")
"""How the paths of ELA's own files end: a copy with no history has them all."""
SPEAKS: Final = frozenset({".mcp.json", "claude.md", "claude.local.md", "agents.md"})
"""The files a session of Claude Code would read by itself, beside the folder ``.claude``."""
SHOWN: Final = frozenset({"claude.md", "claude.local.md", "agents.md", ".gitattributes"})
"""Text, that starts nothing and may still lead who reads it: it does not stop ELA, and is shown."""
FOLDERS_THAT_START: Final = frozenset(
    {".claude", ".github", ".husky", ".vscode", ".git", ".devcontainer", ".circleci"}
)
FILES_THAT_START: Final = frozenset(
    {
        *(".mcp.json", ".envrc", ".pre-commit-config.yaml", ".gitlab-ci.yml"),
        *(".gitmodules", ".lfsconfig", "head"),
    }
)
"""What something else starts by itself, one day, on the Mac or on GitHub (decision 55); ``HEAD`` is
the shape of a repository inside this one."""
_LINK: Final = "120000"
_SUBMODULE: Final = "160000"
_FILES: Final = frozenset({"100644", "100755"})
_REWRITES: Final = b"working-tree-encoding"
"""The attribute that makes a file on the disk of other bytes than the ones in its commit."""
_SIGNED: Final = re.compile(rb"^(?:author|committer) (?!ELA <ela@localhost> )", re.MULTILINE)
_BEGINS: Final = rb"(?:(?<![A-Za-z0-9])|(?<=%[0-9A-Fa-f][0-9A-Fa-f])|(?<=\\[nrt]))"
"""Where a key with a short head may begin: not inside a word, and yes after what an address or a
JSON writes in the place of a character."""
_SECRETS: Final = re.compile(
    rb"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----"
    rb"|" + _BEGINS + rb"A[KS]IA[0-9A-Z]{16}(?![0-9A-Z])"
    rb"|" + _BEGINS + rb"sk-(?:ant|proj|svcacct|admin)-[A-Za-z0-9_-]{20}"
    rb"|gh[pousr]_[A-Za-z0-9]{36}"
    rb"|github_pat_[A-Za-z0-9_]{50}"
    rb"|gl(?:pat|ptt|dt|rt|cbt|soat)-[A-Za-z0-9_-]{20}"
    rb"|npm_[A-Za-z0-9]{36}"
    rb"|pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50}"
    rb"|hf_[A-Za-z0-9]{34}"
    rb"|[sr]k_live_[0-9A-Za-z]{20}"
    rb"|xox[abeoprs]-[0-9A-Za-z-]{20}"
    rb"|xapp-[0-9A-Za-z-]{20}"
    rb"|AIza[0-9A-Za-z_-]{35}"
    rb"|PuTTY-User-Key-File-[23]:"
    rb"|AGE-SECRET-KEY-1[0-9A-Z]{50}"
)
"""The shapes of keys whose maker gave them one, **wherever they begin** when their head is of that
maker alone. A password has no shape, and is not found here."""


class Refused(Exception):
    """What ELA does not do with a repository: one of the port's words, and why."""

    def __init__(self, code: str, why: str) -> None:
        super().__init__(why)
        self.code = code
        self.why = why


@dataclass(frozen=True, slots=True)
class _Entry:
    mode: str
    blob: str
    path: str


def _plain(name: str) -> str:
    """A name as the volume compares it."""
    return unicodedata.normalize("NFKC", name).casefold()


def _parts(path: str) -> list[str]:
    return [_plain(one) for one in path.split("/")]


def _decoded(name: bytes) -> str:
    return name.decode(errors="surrogateescape")


async def _tree(
    shop: Workshop, at: Sequence[str], commit: str, stop: Halt, *, reads: tuple[Path, ...] = ()
) -> list[_Entry]:
    ran = await shop.git(
        (*at, "ls-tree", "-r", "-z", "--full-tree", commit), stop, reads=reads, most=READ_MOST
    )
    if ran.code != 0 or ran.stdout.total > READ_MOST:
        raise Unread(why(ran) if ran.code != 0 else "the folder has too many files to look at")
    found = []
    for line in ran.stdout.head.split(b"\0")[:-1]:
        what, path = line.split(b"\t", 1)
        mode, _, blob = what.decode().split()
        found.append(_Entry(mode, blob, _decoded(path)))
    return found


# --- a folder of the user's --------------------------------------------------------------------


def from_here(source: str) -> Path:
    """The folder ``source`` names, or :class:`Refused`: an address, and whatever is not a path
    from the root of this Mac, is from outside; and ELA does not work on its own tree."""
    folder = Path(source).expanduser()
    if not folder.is_absolute():
        raise Refused(FROM_OUTSIDE, "it is not a folder of this Mac, by its whole path")
    mine = _own_tree()
    within = any(_same(mine, one) for one in (folder, *folder.parents))
    if within or any(_same(folder, one) for one in mine.parents):
        raise Refused(ELA_ITSELF, "that is where ELA is: ELA does not work on itself")
    return folder


def _own_tree() -> Path:
    """The repository this ELA runs from, or its package where there is no repository."""
    package = Path(ela.__file__).resolve().parent
    root = package.parents[1]
    return root if (root / "pyproject.toml").is_file() else package


def _same(one: Path, other: Path) -> bool:
    try:
        return os.path.samefile(one, other)
    except OSError:
        return False


async def found(shop: Workshop, source: Path, names: Sequence[str], stop: Halt) -> FoundFolder:
    """What ``source`` is, read and not touched."""
    at, reads = ("-C", str(source)), (source,)
    ran = await shop.git((*at, "rev-parse", "--verify", "HEAD^{commit}"), stop, reads=reads)
    if ran.code != 0:
        raise Unread(why(ran))
    commit = ran.stdout.head.decode().strip()
    speaks, seen = await _looked(shop, at, commit, names, stop, reads=reads)
    return FoundFolder(commit, speaks, seen)


async def seen_of(shop: Workshop, name: str, names: Sequence[str], stop: Halt) -> str:
    """The mark of what speaks to Claude Code in the commit that arrived: the folder is looked at
    again, whole, in what ELA took of it, and not where it was."""
    return (await _looked(shop, (), name, names, stop))[1]


async def _looked(
    shop: Workshop,
    at: Sequence[str],
    commit: str,
    names: Sequence[str],
    stop: Halt,
    *,
    reads: tuple[Path, ...] = (),
) -> tuple[tuple[str, ...], str]:
    known = await shop.git((*at, "cat-file", "-e", FIRST_COMMIT), stop, reads=reads)
    if known.code == 0:
        raise Refused(ELA_ITSELF, "its history is ELA's: ELA does not work on itself")
    if known.code != 1:  # a git that did not say is a no
        raise Unread(why(known))
    tree = await _tree(shop, at, commit, stop, reads=reads)
    if all(any(f"/{one.path}".endswith(f"/{end}") for one in tree) for end in SHAPE):
        raise Refused(ELA_ITSELF, "it has the shape of ELA: ELA does not work on itself")
    for name in names:
        wanted = _parts(name)
        for one in tree:
            parts = _parts(one.path)
            if parts[: len(wanted)] == wanted or wanted[: len(parts)] == parts:
                shown = visible(one.path)
                raise Refused(NAMES_TAKEN, f"«{shown}» is where ELA would write «{name}»")
    speaking = [one for one in tree if ".claude" in _parts(one.path)[:-1] or _speaks(one.path)]
    whole = hashlib.sha256()
    for one in speaking:
        whole.update(f"{one.mode} {one.blob} ".encode() + os.fsencode(one.path) + b"\0")
    return tuple(visible(one.path) for one in speaking), whole.hexdigest()


def _speaks(path: str) -> bool:
    return _parts(path)[-1] in SPEAKS


# --- the commits of a session ------------------------------------------------------------------


async def arrived(
    shop: Workshop, base: str, since: str, commit: str, names: Sequence[str], stop: Halt
) -> WorkSeen:
    """What came with the commits after ``since`` up to ``commit``; ``base`` is where the project
    began. :class:`Unread` when it cannot be looked at whole."""
    logged = ("log", "--raw", "-z", "-m", "--no-renames", "--no-abbrev", "--format=")
    entries = _entries(await asked(shop, (*logged, f"{since}..{commit}"), stop))
    commits = (await asked(shop, ("rev-list", f"{since}..{commit}"), stop)).decode().split()
    tree = await _tree(shop, (), commit, stop)
    _one_name_each(tree)
    stage = await _changed(shop, since, commit, stop)
    before = await _changed(shop, base, since, stop)
    return WorkSeen(
        plan=await _named(shop, tree, names, stop),
        starts=(*await _starts(shop, entries, tree, stop), *await _words_of(shop, commits, stop)),
        shown=tuple(visible(one) for one in stage if _parts(one)[-1] in SHOWN),
        touched=tuple(visible(one) for one in stage if one in set(before) - set(names)),
    )


def _one_name_each(tree: Sequence[_Entry]) -> None:
    """Two names git holds apart may be one for the volume: only one of the two files would get to
    the disk, and the tests and who judges would read another one than ELA compared."""
    there: dict[tuple[str, ...], str] = {}
    for one in tree:
        names, plain = one.path.split("/"), _parts(one.path)
        for at in range(1, len(names) + 1):
            path = "/".join(names[:at])
            first = there.setdefault(tuple(plain[:at]), path)
            if first != path:
                both = f"«{visible(first)}» and «{visible(path)}»"
                raise Unread(f"{both} are one name on this Mac, and only one of them can be there")


def _entries(raw: bytes) -> list[_Entry]:
    """What each commit touches, with what it leaves there: the mode, the object, the path."""
    entries, words = [], iter(raw.split(b"\0"))
    for word in words:
        if word.lstrip(b"\n").startswith(b":"):
            _, mode, _, blob, _ = word.lstrip(b"\n").decode().split()
            entries.append(_Entry(mode, blob, _decoded(next(words))))
    return entries


async def _changed(shop: Workshop, since: str, commit: str, stop: Halt) -> list[str]:
    said = await asked(
        shop, ("diff-tree", "-r", "-z", "--no-renames", "--name-only", since, commit), stop
    )
    return [_decoded(one) for one in said.split(b"\0")[:-1]]


async def _named(
    shop: Workshop, tree: Sequence[_Entry], names: Sequence[str], stop: Halt
) -> Mapping[str, bytes]:
    """The bytes of the files called ``names``: a link in the place of one is not that file."""
    there = {one.path: one.blob for one in tree if one.path in names and one.mode in _FILES}
    blobs = dict(await _blobs(shop, tuple(there.values()), stop))
    return {name: blobs[blob] for name, blob in there.items()}


async def _starts(
    shop: Workshop, entries: Sequence[_Entry], tree: Sequence[_Entry], stop: Halt
) -> tuple[str, ...]:
    """What the user must know of before anything is run or goes out, each with why."""
    heads = {tuple(_parts(one.path)[:-1]) for one in tree if _parts(one.path)[-1] == "head"}
    told: dict[str, None] = {}
    for one in entries:
        shown, parts = _told(one.path), _parts(one.path)
        if has_a_key(os.fsencode(one.path)):
            told[f"{shown} (its name has the shape of a key)"] = None
        if one.mode == _SUBMODULE:
            told[f"{shown} (another repository)"] = None
        elif not FOLDERS_THAT_START.isdisjoint(parts) or parts[-1] in FILES_THAT_START:
            told[shown] = None
        elif any(
            parts[at] in ("objects", "refs") and tuple(parts[:at]) in heads
            for at in range(len(parts))
        ):
            told[f"{shown} (the shape of a repository)"] = None
    where: dict[str, list[_Entry]] = {}
    for one in entries:
        if one.mode in (*_FILES, _LINK):
            where.setdefault(one.blob, []).append(one)
    for blob, content in await _blobs(shop, tuple(where), stop):
        secret, rewrites = has_a_key(content), _REWRITES in content
        for one in where[blob]:
            shown = _told(one.path)
            if one.mode == _LINK and _leads_out(one.path, _decoded(content)):
                told[f"{shown} (a link out of the project: {visible(content[:200])})"] = None
            elif secret:
                told[f"{shown} (it has the shape of a key)"] = None
            elif rewrites and _parts(one.path)[-1] == ".gitattributes":
                told[f"{shown} (it changes the files as they are taken out)"] = None
    return tuple(told)


async def _words_of(shop: Workshop, commits: Sequence[str], stop: Halt) -> tuple[str, ...]:
    """What the user must know of the commits themselves: their words and who signed them go out
    with the history, and no change of a file shows them."""
    told = []
    for commit, content in await _blobs(shop, commits, stop):
        if has_a_key(content):
            told.append(f"the commit {commit} (its words have the shape of a key)")
        if _SIGNED.search(content.partition(b"\n\n")[0]):
            told.append(f"the commit {commit} (it is signed by somebody else)")
    return tuple(told)


def _told(path: str) -> str:
    """A path as it is said: a key in it is not."""
    return visible(_SECRETS.sub(b"[a key]", os.fsencode(path)))


def has_a_key(content: bytes) -> bool:
    """Its shape, in the text of today and in the one with two bytes for each character."""
    wide = content.replace(b"\0", b"") if b"\0" in content else b""
    return any(_SECRETS.search(one) is not None for one in (content, wide))


def _leads_out(path: str, target: str) -> bool:
    """Whether a link at ``path`` may lead out of the project. The steps up come first and are not
    more than the folders it is in: one after a name could go up from where another link leads."""
    parts = PurePosixPath(target).parts
    up = next((at for at, one in enumerate(parts) if one != ".."), len(parts))
    return target.startswith("/") or up > path.count("/") or ".." in parts[up:]


async def _blobs(shop: Workshop, blobs: Sequence[str], stop: Halt) -> Iterator[tuple[str, bytes]]:
    """The bytes of each object, asked together of one git."""
    if not blobs:
        return iter(())
    typed = "".join(f"{one}\n" for one in blobs).encode()
    ran = await shop.git(("cat-file", "--batch"), stop, typed=typed, most=READ_MOST)
    if ran.code != 0:
        raise Unread(why(ran))
    if ran.stdout.total > READ_MOST:
        raise Unread(
            f"the new commits carry more than {READ_MOST} bytes of files: ELA cannot look at them "
            "all. Nothing that was downloaded or built belongs in a commit"
        )
    return split(ran.stdout.head)


def split(said: bytes) -> Iterator[tuple[str, bytes]]:
    """What ``cat-file --batch`` answers: each object, and its bytes."""
    at = 0
    while at < len(said):
        line = said.index(b"\n", at)
        blob, _, size = said[at:line].decode().split()
        yield blob, said[line + 1 : line + 1 + int(size)]
        at = line + 1 + int(size) + 1
