"""The copy a session works in, and how its work comes out of it (M14.7, ADR 0083 §6).

**ELA never runs its own git on a copy the session has touched**: a repository carries programs in
its configuration — hooks, a monitor, a transport, a credential helper, filters — and git starts
them. So the copy is made once, by ELA's git, from nothing; from then on only the hands use it. The
work comes out as **a bundle the hands write on their output**: objects and one name, no
configuration. ELA reads it with a cap, and its own repository takes it in with the check of the
objects on, in a fence that does not see the copy. The way in is a bundle too: git reaches another
repository through a shell, and the archive's fence has none. Twenty-four of these vectors were made
to fire inside the hands' fence and left no mark outside it, and this way out starts none of them
(``test_git_vectors.py``).
"""

from __future__ import annotations

import os
import re
import secrets
import shlex
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from ela.infrastructure.machine.fences.diffs import Unread, differences
from ela.infrastructure.machine.fences.looks import Refused, arrived, seen_of
from ela.infrastructure.machine.fences.sends import descends, pack_of, to_send, workflows_of
from ela.infrastructure.machine.fences.workshop import GIT, Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import (
    COPY_NOT_MADE,
    FOLDER_CHANGED,
    WORK_REFUSED,
    WORK_REWRITTEN,
    Ending,
    FileDiff,
    Ran,
    ToSend,
    Workflow,
    WorkSeen,
)

__all__ = ["BUNDLE_MOST", "Copies", "Taken", "to_begin", "to_take"]

BASE: Final = "refs/heads/base"
WORK: Final = "refs/heads/work"
CHECKED: Final = "refs/heads/checked"
"""The names of ELA's repository: what the project was when it was copied, the last work that was
taken out, and — once there is one — the last that **passed its check**: what comes after goes on
from there, and a stage is not written again under ELA's feet (decision 92)."""
SENT: Final = "refs/heads/sent"
"""The last commit that was packed for GitHub (ADR 0085 §6): what comes after goes on from it too.
ELA never forces a branch, so what may be there already is not written again."""
BRANCH: Final = "work"
AWAY: Final = "refs/heads/away"
"""In the copy, and never taken out: what was in no commit when ELA had to stop at once."""
BUNDLE_MOST: Final = 200_000_000
"""The most bytes one way out carries: past it the work is refused, and ELA's memory is safe."""
BUNDLE_SECONDS: Final = 300.0
AWAY_SECONDS: Final = 60.0
"""How long putting the work away may last. It is what ELA does when the battery ends, and the
charge it keeps for that is counted on it (:mod:`ela.executive.ground`): past it nothing is lost,
because the copy is as it was."""
_COMMIT: Final = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?")
_WRITES: Final = """\
folder=$(/usr/bin/dirname -- "$1")
if [ -L "$folder" ] || [ ! -d "$folder" ]; then
  /bin/rm -f -- "$folder" && /bin/mkdir -p -- "$folder" || exit 1
fi
/bin/rm -rf -- "$1" && /bin/cat > "$1" && git hash-object -w --no-filters -- "$1"
"""
"""One file of ELA's in the copy, and its object: what is in its way, a link first of all, goes."""
_COMMITS: Final = """\
message=$1; shift
name() {
  while [ $# -gt 0 ]; do
    git update-index --add --replace --cacheinfo "100644,$1,$2" || return 1
    shift 2
  done
}
own="$TMPDIR/ela.index"
/bin/rm -f "$own"
tree=$(GIT_INDEX_FILE="$own" git read-tree HEAD && export GIT_INDEX_FILE="$own" \
  && name "$@" && git write-tree) || exit 1
if [ "$tree" != "$(git rev-parse 'HEAD^{tree}')" ]; then
  commit=$(git commit-tree "$tree" -p HEAD -m "$message") && git update-ref HEAD "$commit" || exit 1
fi
name "$@" && git rev-parse HEAD
"""
"""A commit of those files on top of the last, and of nothing else: made beside what git was told to
commit next, which learns only of them."""
_PUTS_AWAY: Final = """\
export GIT_INDEX_FILE="$TMPDIR/away.index"
/bin/rm -f "$GIT_INDEX_FILE"
git read-tree HEAD && git add -A && tree=$(git write-tree) \
  && commit=$(git commit-tree "$tree" -p HEAD -m "What was here when ELA had to stop") \
  && git update-ref "$1" "$commit" && echo "$commit"
"""


@dataclass(frozen=True, slots=True)
class Taken:
    """What a gesture on the repositories gave: the commit, or why there is none."""

    commit: str | None
    why: str | None = None
    code: str = COPY_NOT_MADE
    """Which of the port's words the ``why`` is of, when there is one."""


def to_take(archive: Path, commit: str, folder: str) -> str:
    """What the user runs, where they want ``folder``, to have the project as it is at ``commit``.
    A new repository with one branch and no remote: nothing in it leads back to ELA's own, where a
    push would move the names ELA goes by."""
    inside = ("git", "-C", folder)
    return " && ".join(
        shlex.join(one)
        for one in (
            ("git", "init", "--quiet", folder),
            (*inside, "fetch", "--quiet", str(archive), f"{commit}:refs/heads/ela"),
            (*inside, "checkout", "--quiet", "ela"),
        )
    )


def to_begin(archive: Path, commit: str, address: str, branch: str) -> str:
    """What the user runs to put the commit the work began from at ``address``, where there is none
    of it: with their own git and their own key, and never with ELA's. It names no remote, so that
    no name in ELA's own repository moves."""
    hooks = ("-c", f"core.hooksPath={os.devnull}")
    where = (f"--git-dir={archive}", *hooks)
    return shlex.join(("git", *where, "push", address, f"{commit}:refs/heads/{branch}"))


class Copies:
    """The two repositories of one project."""

    def __init__(
        self, workshop: Workshop, *, names: Sequence[str] = (), most: int = BUNDLE_MOST
    ) -> None:
        """``names`` are the files ELA writes in a project."""
        self._shop = workshop
        self._names_of_ela = tuple(names)
        self._most = most

    async def open(self, source: Path | None, stop: Halt, seen: str | None = None) -> Taken:
        """Make both: ELA's, from ``source`` — a repository on this Mac, only read — or empty, and
        the copy from ELA's. The commit is the one the work starts from. **Once**: over a copy that
        is there already ELA's git would put the work back to where it began, so of that one it
        says the commit and touches nothing — ELA may have died before it wrote it down. What is
        left of one that was not made to the end is no copy, and no session has ever worked in it:
        it is thrown away. With ``seen``, what arrived is looked at before there is a copy of it:
        the folder may have changed since it was shown to the user."""
        places = self._shop.places
        if os.path.lexists(places.copied):
            changed = None if seen is None else await self._still(seen, stop)
            return changed or await self._commit(BASE, stop)
        read = () if source is None else (source,)
        for reads, writes in (((), ()), (read, ()), ((), (places.copy,))):
            wrong = await self._shop.archive_holds(reads=reads, writes=writes)
            if wrong is not None:
                return Taken(None, wrong)
        for folder in (places.copy, places.archive):
            emptied(folder)
        born = ("init", "--quiet", "--bare", "--template=", "--initial-branch=base", ".")
        made = await self._each((born,), stop)
        if made is None:
            made = await (self._begun(stop) if source is None else self._brought(source, stop))
        if made is None and seen is not None:
            made = await self._still(seen, stop)
        if made is None:
            made = await self._laid(places.copy, BASE, stop)
        if made is not None:
            return made
        start = await self._commit(BASE, stop)
        if start.commit is not None:
            places.copied.touch()
        return start

    async def _still(self, seen: str, stop: Halt) -> Taken | None:
        """Whether what arrived is still a folder ELA begins from, and speaks to Claude Code as the
        user was shown."""
        try:
            now = await seen_of(self._shop, BASE, self._names_of_ela, stop)
        except Refused as no:
            return Taken(None, no.why, no.code)
        if now != seen:
            changed = "what in the folder speaks to Claude Code changed since it was shown"
            return Taken(None, changed, FOLDER_CHANGED)
        return None

    async def _laid(self, copy: Path, name: str, stop: Halt) -> Taken | None:
        """A repository of its own in ``copy``, with the commit of ``name`` checked out."""
        into, bundle = str(copy), str(self._shop.places.archive / "base.bundle")
        for arguments in (
            ("bundle", "create", "--quiet", bundle, name),
            ("init", "--quiet", "--template=", f"--initial-branch={BRANCH}", into),
            ("-C", into, "config", "gc.auto", "0"),
            ("-C", into, "fetch", "--quiet", "--no-tags", bundle, f"{name}:{BASE}"),
            ("-C", into, "checkout", "--quiet", "-B", BRANCH, BASE),
        ):
            ran = await self._shop.git(arguments, stop, writes=(copy,))
            if ran.code != 0:
                return _refused(arguments, ran)
        # The hands may write the logs and create no folder in ``.git``: these are born with it.
        (copy / ".git/logs/refs/heads").mkdir(parents=True, exist_ok=True)
        return None

    async def lay(self, bench: Workshop, commit: str, stop: Halt) -> Taken:
        """``commit``, the last work that was taken out, in the copy of ``bench``: new every time,
        with a new home, and nothing of what was there before."""
        names = await self._names(stop)
        if isinstance(names, Taken):
            return names
        if names.get(WORK) != commit:
            return Taken(None, "the commit is not the work that was taken out last")
        wrong = bench.prepare()
        if wrong is None:
            for folder in (bench.places.copy, bench.places.scratch):
                emptied(folder)
            wrong = bench.prepare()  # the home was in one of them
        if wrong is None:
            wrong = await self._shop.archive_holds(writes=(bench.places.copy,))
        if wrong is not None:
            return Taken(None, wrong)
        return await self._laid(bench.places.copy, WORK, stop) or Taken(commit)

    async def write(self, files: Mapping[str, bytes], message: str, stop: Halt) -> Taken:
        """``files`` in the copy, in a commit with nothing else in it: whatever a session left
        there, half done or in the way, stays out of it. The hands write it, byte by byte, and no
        attribute of the project's changes a byte."""
        named: list[str] = []
        for path, content in files.items():
            wrote = ("/bin/sh", "-c", _WRITES, "write", path)
            ran = await self._shop.handle(
                wrote, stop, typed=content, seconds=BUNDLE_SECONDS, head=1_000
            )
            if ran.code != 0:
                return _refused(("write",), ran)
            named += [_said(ran), path]
        ran = await self._shop.handle(
            ("/bin/sh", "-c", _COMMITS, "commit", message, *named),
            stop,
            seconds=BUNDLE_SECONDS,
            head=1_000,
        )
        return Taken(_said(ran)) if ran.code == 0 else _refused(("commit",), ran)

    async def put_away(self, stop: Halt) -> Taken:
        """A commit of whatever is in the copy, on a name beside the branch: neither the branch nor
        what git was told to commit next moves."""
        ran = await self._shop.handle(
            ("/bin/sh", "-c", _PUTS_AWAY, "away", AWAY), stop, seconds=AWAY_SECONDS, head=1_000
        )
        return Taken(_said(ran)) if ran.code == 0 else _refused(("commit",), ran)

    async def inspect(self, commit: str, stop: Halt) -> WorkSeen:
        """What came with the commits after the last one that was checked; :class:`Refused` when it
        cannot be looked at whole."""
        names = await self._read_names(stop)
        since = _since(names)
        try:
            return await arrived(self._shop, names[BASE], since, commit, self._names_of_ela, stop)
        except Unread as error:
            raise Refused(WORK_REFUSED, str(error)) from None

    async def changed(
        self, commit: str | None, stop: Halt, *, whole: bool = False
    ) -> tuple[FileDiff, ...]:
        """What changed up to ``commit``, or up to the last work that was taken out;
        :class:`Refused` when it cannot be told whole."""
        names = await self._read_names(stop)
        since = names[BASE] if whole else _since(names)
        try:
            return await differences(self._shop, since, commit or names.get(WORK, since), stop)
        except Unread as error:
            raise Refused(WORK_REFUSED, str(error)) from None

    async def workflows(
        self, commit: str | None, branch: str, base: str, there: Sequence[Workflow], stop: Halt
    ) -> tuple[Workflow, ...]:
        """The workflows of ``commit``, or of the last work that was taken out, with the ones
        ``base`` has ``there``."""
        names = await self._read_names(stop)
        at = commit or names.get(WORK, names[BASE])
        return await workflows_of(self._shop, at, branch, base, there, stop)

    async def to_send(
        self, commit: str, there: Sequence[str], at: str | None, stop: Halt
    ) -> ToSend:
        """What a repository with the commits ``there`` would get with ``commit``. It may be the
        one the project began from too: nothing leaves by a count, and the page of a repository
        says by it whether that commit is there (ADR 0085 §1)."""
        base = (await self._read_names(stop))[BASE]
        if commit != base:
            await self._may_leave(commit, stop)
        return await to_send(self._shop, base, commit, there, at, stop)

    async def packed(self, commit: str, there: Sequence[str], stop: Halt) -> bytes:
        """The pack of it. The name is written first: once a byte may have left, it is late."""
        await self._may_leave(commit, stop)
        wrong = await self._each((("update-ref", SENT, commit),), stop)
        if wrong is not None:
            raise Refused(wrong.code, str(wrong.why))
        return await pack_of(self._shop, commit, there, stop, most=self._most)

    async def _may_leave(self, commit: str, stop: Halt) -> None:
        """Only the last work that was taken out may leave, or the last that was checked. **That it
        passed its check is for who asks to know** — here the name of a stage that is closed comes
        after GitHub has said its own."""
        names = await self._read_names(stop)
        if commit not in (names.get(WORK), names.get(CHECKED)):
            raise Refused(COPY_NOT_MADE, "the commit is not the work that was taken out last")

    async def _read_names(self, stop: Halt) -> dict[str, str]:
        names = await self._names(stop)
        if isinstance(names, Taken):
            raise Refused(names.code, str(names.why))
        return names

    async def _begun(self, stop: Halt) -> Taken | None:
        """An empty project: a first commit with nothing in it, so that there is a base."""
        tree = await self._shop.git(("hash-object", "-w", "-t", "tree", "/dev/null"), stop)
        who = ("-c", "user.name=ELA", "-c", "user.email=ela@localhost")
        commit = ("commit-tree", "-m", "The start of the project", _said(tree))
        first = await self._shop.git((*who, *commit), stop)
        return await self._each((("update-ref", BASE, _said(first)),), stop)

    async def _brought(self, source: Path, stop: Halt) -> Taken | None:
        """A repository of this Mac: read, and nothing written there."""
        bundle = str(self._shop.places.archive / "source.bundle")
        wrote = ("-C", str(source), "bundle", "create", "--quiet", bundle, "HEAD")
        made = await self._each((wrote,), stop, reads=(source,))
        if made is not None:
            return made
        return await self._each((("fetch", "--quiet", "--no-tags", bundle, f"HEAD:{BASE}"),), stop)

    async def take_out(self, stop: Halt) -> Taken:
        """The last commit of the session, taken into ELA's repository: one name, whole objects,
        and a history that goes on from the last stage that was checked, or from the base when none
        was. Anything else is refused, and nothing moves."""
        names = await self._names(stop)
        if isinstance(names, Taken):
            return names
        since = _since(names)
        wrote = await self._hands_git(
            ("bundle", "create", "--quiet", "-", "HEAD", f"^{since}"), stop
        )
        if wrote.stdout.total > self._most:
            too_much = f"the work is more than {self._most} bytes: nothing that was downloaded or"
            return Taken(None, f"{too_much} built belongs in a commit", WORK_REFUSED)
        if wrote.ending is not Ending.EXITED or wrote.code != 0:
            if b"empty bundle" in wrote.stderr.head:
                # Nothing after it: the copy is there, or somewhere before.
                there = await self._hands_git(("rev-parse", "--verify", "HEAD^{commit}"), stop)
                if there.code == 0 and _said(there) == since:
                    if not await self._after_what_was_sent(names, since, stop):
                        return _sent_already(names)
                    back = await self._each((("update-ref", WORK, since),), stop)
                    return Taken(since) if back is None else back
                return _rewritten(names) if there.code == 0 else _refused(("rev-parse",), there)
            known = await self._hands_git(("cat-file", "-e", since), stop)
            if known.ending is Ending.EXITED and known.code != 0:  # thrown away by its own git
                return _rewritten(names)
            return _refused(("bundle", "create"), wrote)
        arrived = self._shop.places.archive / f"arrived-{secrets.token_hex(8)}"
        arrived.write_bytes(wrote.stdout.head)
        try:
            return await self._take_in(arrived, names, stop)
        finally:
            arrived.unlink(missing_ok=True)

    async def mark_checked(self, commit: str, stop: Halt) -> Taken:
        """``commit`` passed its check: the last work that was taken out, and no other."""
        names = await self._names(stop)
        if isinstance(names, Taken):
            return names
        if names.get(WORK) != commit:
            return Taken(None, "the commit is not the work that was taken out last")
        wrong = await self._each((("update-ref", CHECKED, commit),), stop)
        return Taken(commit) if wrong is None else wrong

    async def _hands_git(self, arguments: tuple[str, ...], stop: Halt) -> Ran:
        """One git of ELA's over the copy, in the hands' fence. They have a home, and may have
        written there what a git obeys: this one has no configuration but the copy's, which they
        cannot write."""
        return await self._shop.handle(
            (GIT, *arguments),
            stop,
            seconds=BUNDLE_SECONDS,
            head=self._most,
            also={"GIT_CONFIG_GLOBAL": "/dev/null"},
        )

    async def _names(self, stop: Halt) -> dict[str, str] | Taken:
        """The names of ELA's repository and their commits. Read together, by a git that answers
        for all of them: that one is not there is not that it could not be read."""
        asked = ("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/")
        ran = await self._shop.git(asked, stop)
        if ran.code != 0:
            return _refused(asked, ran)
        names: dict[str, str] = {}
        for line in _said(ran).splitlines():
            name, _, names[name] = line.partition(" ")
        if BASE not in names:
            return Taken(None, "the repository of the project has no start")
        return names

    async def _take_in(self, bundle: Path, names: Mapping[str, str], stop: Halt) -> Taken:
        listed = await self._shop.git(("bundle", "list-heads", str(bundle)), stop)
        if listed.code != 0:
            return _refused(("bundle", "list-heads"), listed)
        carried = [line.split(" ", 1) for line in _said(listed).splitlines()]
        if len(carried) != 1 or carried[0][1:] != ["HEAD"] or not _COMMIT.fullmatch(carried[0][0]):
            return Taken(None, "the work does not carry one name, and that name HEAD")
        commit = carried[0][0]
        fetch = ("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", str(bundle), "HEAD")
        wrong = await self._each((("-c", "transfer.fsckObjects=true", *fetch),), stop)
        if wrong is not None:
            unsound = "fsck" in str(wrong.why)
            return Taken(None, wrong.why, WORK_REFUSED) if unsound else wrong
        goes_on = ("merge-base", "--is-ancestor", _since(names), commit)
        ran = await self._shop.git(goes_on, stop)
        if ran.code != 0:  # 1 is git's «no»; anything else is a git that did not say
            return _rewritten(names) if ran.code == 1 else _refused(goes_on, ran)
        if not await self._after_what_was_sent(names, commit, stop):
            return _sent_already(names)
        wrong = await self._each((("update-ref", WORK, commit),), stop)
        return Taken(commit) if wrong is None else wrong

    async def _after_what_was_sent(self, names: Mapping[str, str], commit: str, stop: Halt) -> bool:
        sent = names.get(SENT)
        return sent is None or await descends(self._shop, sent, commit, stop)

    async def _each(
        self, gestures: tuple[tuple[str, ...], ...], stop: Halt, *, reads: tuple[Path, ...] = ()
    ) -> Taken | None:
        for arguments in gestures:
            ran = await self._shop.git(arguments, stop, reads=reads)
            if ran.code != 0:
                return _refused(arguments, ran)
        return None

    async def _commit(self, name: str, stop: Halt) -> Taken:
        ran = await self._shop.git(("rev-parse", "--verify", f"{name}^{{commit}}"), stop)
        found = _said(ran)
        if ran.code != 0 or _COMMIT.fullmatch(found) is None:
            return _refused(("rev-parse", name), ran)
        return Taken(found)


def emptied(folder: Path) -> None:
    """Throw away what is in ``folder``. A link is taken away, and not what it leads to; and what
    the programs of a project locked is opened first, or every check after it would stop there."""
    try:
        _thrown_away(folder)
    except PermissionError:
        _opened(folder)
        _thrown_away(folder)


def _thrown_away(folder: Path) -> None:
    for one in folder.iterdir():
        if one.is_dir() and not one.is_symlink():
            shutil.rmtree(one)
        else:
            one.unlink()


def _opened(folder: Path) -> None:
    """``folder`` and all there is in it, for this user to change: only real folders are walked, and
    nothing of the project is alive to put a link in the place of one."""
    flags = getattr(os, "lchflags", None)
    if flags is not None:
        flags(folder, 0)
    folder.chmod(0o700)
    for one in folder.iterdir():
        if one.is_dir() and not one.is_symlink():
            _opened(one)
        elif flags is not None:
            flags(one, 0)


def _said(ran: Ran) -> str:
    return ran.stdout.head.decode(errors="replace").strip()


def _since(names: Mapping[str, str]) -> str:
    """Where the work goes on from."""
    return names.get(CHECKED, names[BASE])


def _rewritten(names: Mapping[str, str]) -> Taken:
    start = (
        "the last stage that passed its check" if CHECKED in names else "the start of the project"
    )
    return Taken(None, f"the work does not go on from {start}", WORK_REWRITTEN)


def _sent_already(names: Mapping[str, str]) -> Taken:
    why = (
        f"the commit {names[SENT]} was sent to GitHub, and it cannot be written again: go on from "
        "it, with new commits on top of it"
    )
    return Taken(None, why, WORK_REWRITTEN)


def _refused(arguments: tuple[str, ...], ran: Ran) -> Taken:
    """Which gesture did not go, and git's own words: a fact, and no cause guessed."""
    verb = next((one for one in arguments if one[:1].isalpha() and "=" not in one), "git")
    words = (ran.failure or ran.stderr.head.decode(errors="replace")).strip()[:300]
    return Taken(None, f"git {verb} ended {ran.ending} {ran.code}: {words}")
