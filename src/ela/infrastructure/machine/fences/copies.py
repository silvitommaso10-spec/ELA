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
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from ela.infrastructure.machine.fences.workshop import GIT, Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import COPY_NOT_MADE, WORK_REWRITTEN, Ending, Ran

__all__ = ["BUNDLE_MOST", "Copies", "Taken"]

BASE: Final = "refs/heads/base"
WORK: Final = "refs/heads/work"
CHECKED: Final = "refs/heads/checked"
"""The names of ELA's repository: what the project was when it was copied, the last work that was
taken out, and — once there is one — the last that **passed its check**: what comes after goes on
from there, and a stage is not written again under ELA's feet (decision 92)."""
BRANCH: Final = "work"
BUNDLE_MOST: Final = 200_000_000
"""The most bytes one way out carries: past it the work is refused, and ELA's memory is safe."""
BUNDLE_SECONDS: Final = 300.0
_COMMIT: Final = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?")


@dataclass(frozen=True, slots=True)
class Taken:
    """What a gesture on the repositories gave: the commit, or why there is none."""

    commit: str | None
    why: str | None = None
    code: str = COPY_NOT_MADE
    """Which of the port's words the ``why`` is of, when there is one."""


class Copies:
    """The two repositories of one project."""

    def __init__(self, workshop: Workshop, *, most: int = BUNDLE_MOST) -> None:
        self._shop = workshop
        self._most = most

    async def open(self, source: Path | None, stop: Halt) -> Taken:
        """Make both: ELA's, from ``source`` — a repository on this Mac, only read — or empty, and
        the copy from ELA's. The commit is the one the work starts from. **Once**: over a copy that
        is there already ELA's git would put the work back to where it began. What is left of one
        that was not made to the end is no copy, and no session has ever worked in it: it is
        thrown away."""
        places = self._shop.places
        if os.path.lexists(places.copied):
            return Taken(None, "this project has its copy already")
        read = () if source is None else (source,)
        for reads, writes in (((), ()), (read, ()), ((), (places.copy,))):
            wrong = await self._shop.archive_holds(reads=reads, writes=writes)
            if wrong is not None:
                return Taken(None, wrong)
        for folder in (places.copy, places.archive):
            _emptied(folder)
        born = ("init", "--quiet", "--bare", "--template=", "--initial-branch=base", ".")
        made = await self._each((born,), stop)
        if made is None:
            made = await (self._begun(stop) if source is None else self._brought(source, stop))
        if made is not None:
            return made
        copy, bundle = str(places.copy), str(places.archive / "base.bundle")
        for arguments in (
            ("bundle", "create", "--quiet", bundle, BASE),
            ("init", "--quiet", "--template=", f"--initial-branch={BRANCH}", copy),
            ("-C", copy, "config", "gc.auto", "0"),
            ("-C", copy, "fetch", "--quiet", "--no-tags", bundle, f"{BASE}:{BASE}"),
            ("-C", copy, "checkout", "--quiet", "-B", BRANCH, BASE),
        ):
            ran = await self._shop.git(arguments, stop, writes=(places.copy,))
            if ran.code != 0:
                return _refused(arguments, ran)
        # The hands may write the logs and create no folder in ``.git``: these are born with it.
        (places.copy / ".git/logs/refs/heads").mkdir(parents=True, exist_ok=True)
        start = await self._commit(BASE, stop)
        if start.commit is not None:
            places.copied.touch()
        return start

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
            return Taken(None, f"the work is more than {self._most} bytes")
        if wrote.ending is not Ending.EXITED or wrote.code != 0:
            if b"empty bundle" in wrote.stderr.head:
                # Nothing after it: the copy is there, or somewhere before.
                there = await self._hands_git(("rev-parse", "--verify", "HEAD^{commit}"), stop)
                if there.code == 0 and _said(there) == since:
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
            return wrong
        goes_on = ("merge-base", "--is-ancestor", _since(names), commit)
        ran = await self._shop.git(goes_on, stop)
        if ran.code != 0:  # 1 is git's «no»; anything else is a git that did not say
            return _rewritten(names) if ran.code == 1 else _refused(goes_on, ran)
        wrong = await self._each((("update-ref", WORK, commit),), stop)
        return Taken(commit) if wrong is None else wrong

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


def _emptied(folder: Path) -> None:
    """Throw away what is in ``folder``. A link is taken away, and not what it leads to."""
    for one in folder.iterdir():
        if one.is_dir() and not one.is_symlink():
            shutil.rmtree(one)
        else:
            one.unlink()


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


def _refused(arguments: tuple[str, ...], ran: Ran) -> Taken:
    """Which gesture did not go, and git's own words: a fact, and no cause guessed."""
    verb = next((one for one in arguments if one[:1].isalpha() and "=" not in one), "git")
    words = (ran.failure or ran.stderr.head.decode(errors="replace")).strip()[:300]
    return Taken(None, f"git {verb} ended {ran.ending} {ran.code}: {words}")
