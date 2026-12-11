"""``fs.read`` and ``fs.write`` (spec §18): the filesystem outside the workspace (M13.1).

Two boundaries, checked by two components on purpose (§28: a tool never trusts its caller). The
Guardian decides whether ``path`` lies inside the **scope** the capability declares — and since
M13.1 it does so whatever the risk, not only for LOW (dec. C) — while these tools decide whether
it lies inside the **root**, the directory ``ELA_FS_ROOT`` names, and refuse everything else
before touching the disk (§33, §58).

Where a path leads is classified by :mod:`ela.tools.paths`, the same function the verifiers use
(ADR 0014 §2): one order, one set of codes, one place where it is written what a link pointing
outside is called. Nothing here creates the root — ELA never invents the user's folder, and a
missing root refuses every call, which is the answer of §33.

``fs.write`` carries one thing ``workspace.write_note`` does not: ``overwrite``, an **assertion
about the world** rather than a request (M13.1 dec. Q). The question the user answers names the
resolved target and whether something is already there, read from the machine; this tool reads it
again immediately before writing and refuses if it has moved **either way** — a file that appeared
where a creation was approved, or one that vanished where an overwrite was. A criterion that names
one direction is half a defence, and the missing case is the one a race loses.

**The limit that remains, declared.** A component swapped between the classification and the
``open`` is not seen by either — :mod:`ela.tools.notes` declares the same limit for the workspace,
and here it is wider, because the root is the user's own house and not a folder ELA made.

**Two more refusals at every use, and one look at a place** (M13.14, ADR 0068; decision 9,
answers 25 and 31 of the review of its SPEC; for reads too since M13.15, ADR 0071). A read or a
write never reaches **what ELA uses to exist** — the list the composition derives and hands over
—, :data:`ELA_S_OWN`. **Since M13.17 (ADR 0074) this is the first line and the only one**: the
root may hold those places — the home holds ``~/.ela`` —, and the start-up refuses only a root
that is one or lies inside one. A write never overwrites, and a read never reads, **a file with
more than one name**, :data:`HARD_LINK`: the places are compared as paths, and a second name of a
file of ELA's would step around the comparison. Both under a yes and under a policy, before the
question and before the read or the write. And :meth:`FsWriteTool.prospect_place`: whether a call
could start in a folder a policy would name — it must be a folder, there, and nothing of ELA's.
"""

from __future__ import annotations

import hashlib
import os
import stat
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import ClassVar, Final

from ela.domain import CapabilityId, DeviceId, ErrorMetadata, JsonMapping, TaskId
from ela.ports import ENVELOPE, Clock, IdGenerator, Prospect, StopPoint, Target, TaskStop
from ela.tools.base import ARGUMENTS_INVALID, FIRST_WRITE, Outcome, Tool
from ela.tools.disk import MAKING_THE_FOLDER, NO_ANSWER, WRITING, Disk, DiskSilent, Gone
from ela.tools.paths import (
    INVALID_SHAPE,
    PATH_INVALID,
    PATH_IS_DIRECTORY,
    PATH_MISSING,
    PATH_NOT_REGULAR,
    PATH_OUTSIDE_ROOT,
    PATH_SYMLINK,
    PathProblem,
    classify,
    is_relative_note_path,
    resolve_workspace,
    within,
)

__all__ = [
    "ASSERTED_CREATES",
    "ASSERTED_OVERWRITES",
    "ASSERTED_READS",
    "FS_READ",
    "FS_READ_MAX_BYTES",
    "FS_READ_TOOL_NAME",
    "FS_WRITE",
    "FS_WRITE_TOOL_NAME",
    "CREATES",
    "ELA_S_OWN",
    "FILE",
    "FOLDER",
    "HARD_LINK",
    "NOT_A_FOLDER",
    "MoreThanOneName",
    "WRITES_IN",
    "which_place",
    "OVERWRITES",
    "READS",
    "IO_ERROR",
    "NO_ROOT",
    "OVERWRITE_MISMATCH",
    "TOO_LARGE",
    "FsReadTool",
    "FsWriteTool",
]

FS_READ: Final = CapabilityId("fs.read")
FS_WRITE: Final = CapabilityId("fs.write")
FS_READ_TOOL_NAME: Final = "fs-read"
FS_WRITE_TOOL_NAME: Final = "fs-write"

IO_ERROR: Final = "io.error"
TOO_LARGE: Final = "fs.too_large"
"""A read of a file larger than :data:`FS_READ_MAX_BYTES` (M13.17, ADR 0074; decision 11): refused
before the question, and at the read when the file grew — with the two sizes, never a hash."""

FS_READ_MAX_BYTES: Final = 8 * 1024 * 1024
"""The most ``fs.read`` reads of one file (M13.17, ADR 0074): the largest size measured that the
road of the result bears, in the time of the loop (E2: each piece under 250 ms, the longest under
500) **and** in the memory of the Core (E4: a peak at most twice the rest) — 8 MiB. A read's own
ceiling: a task with several reads sums them on the road of the results."""
OVERWRITE_MISMATCH: Final = "fs.overwrite_mismatch"
"""What was approved is not what the disk says now, in either direction (M13.1 dec. Q)."""

CREATES: Final = "creates a new file"
OVERWRITES: Final = "overwrites a file that is already there"
READS: Final = "reads a file that is there"
"""What a "yes" does, said by the capability that would do it (M13.1 dec. G, blocker 2).

Three sentences and not one table of two: «overwrites a file that is already there» is true of a
write and false of a read, and an advisory that says the wrong thing teaches the reader to stop
reading it. No surface holds any of them — they travel with the question.
"""

ASSERTED_CREATES: Final = "creates a new file: the plan says nothing is there"
ASSERTED_OVERWRITES: Final = "overwrites a file: the plan says one is there"
ASSERTED_READS: Final = "reads a file: the plan says one is there"
"""What a "yes" does on a machine ELA has not looked at (M13.3, ADR 0048): the plan's assertion, in
the capability's words, for a step placed on a node. The node's tool compares it with its own disk
before acting, and refuses — ``fs.overwrite_mismatch``, ``path.missing`` — when the disk disagrees.
"""

FILE: Final = "file"
"""What the target of ``fs.read`` and ``fs.write`` is called — the tool's word, not a surface's
(M13.2 dec. 12): a page that wrote «Il file» beside every target would be lending it to a
program."""

NO_ROOT: Final = "fs.no_root"
"""The declared root is not there, and ELA does not make it (M13.1 dec. A).

A refusal and not a folder: ``ELA_FS_ROOT`` names the user's own directory, and a tool that
created it would have chosen a place nobody declared. The start-up check refuses a missing root
before anything runs; this is the same answer one syscall from the disk, because a folder can be
removed while ELA is running and ``mkdir(parents=True)`` would put it back without being asked.
"""

ELA_S_OWN: Final = "path.ela_s_own"
"""The target is, holds or lies within a place ELA uses to exist (M13.14, ADR 0068; decision 9):
the database, the ``.env``, the source tree, ELA's home, the Python it runs on… — the list the
composition hands over. Refused at every read and every write (M13.15, M13.17), under a yes or
under a policy — by the tools, by their verifiers, and for the folder a command starts from."""

HARD_LINK: Final = "path.hard_link"
"""The target is a file with more than one name (M13.14, ADR 0068; answer 31 of the review of its
SPEC): overwriting it changes the file under its other names too, and the places are compared as
paths — a second name of a file of ELA's would step around the comparison. Refused at every
write; a new file has one name. **And at every read since M13.15** (ADR 0071; decision 7, answer 36
of the review of its SPEC): ``fs.read`` and an upload refuse it too, under a yes or under a policy
— what would be read is a file other folders also name, and the question names one of them. On the
descriptor that reads, with ``fstat``, not only on the path."""

NOT_A_FOLDER: Final = "fs.not_a_folder"
"""A place a policy would name is a file (M13.14, ADR 0068; answer 25): a policy of ``fs.write``
names folders, and so does one of the four files from the browser (M13.15, ADR 0071) — the
answer of :func:`looked_for_a_folder`, which the births of all of them call."""

FOLDER: Final = "folder"
"""What a place of a policy is called: the tool's word, beside :data:`FILE`."""

WRITES_IN: Final = "writes in this folder"
"""What a policy of ``fs.write`` lets ELA do in a place, in the tool's words (M13.14)."""

WRITE_REFUSALS: Final[frozenset[str]] = frozenset(
    {PATH_INVALID, PATH_OUTSIDE_ROOT, PATH_SYMLINK, PATH_IS_DIRECTORY, ELA_S_OWN, HARD_LINK}
)
"""The path problems a write names with their own code — ``fs.write``'s and a download's —; the
rest is :data:`IO_ERROR`. The last two since M13.14: they are not :func:`classify`'s, they are
:func:`looked_for_a_write`'s."""

READ_REFUSALS: Final[frozenset[str]] = frozenset(
    {PATH_INVALID, PATH_OUTSIDE_ROOT, PATH_SYMLINK, PATH_IS_DIRECTORY, PATH_MISSING}
)
"""And the ones ``fs.read`` names: a missing file is a refusal for a reader, not a target. Since
M13.15 a read also names :data:`ELA_S_OWN` and :data:`HARD_LINK`, which are
:func:`looked_for_a_read`'s and not :func:`classify`'s."""


class MoreThanOneName(OSError):
    """The descriptor that reads is of a file with more than one name (M13.15, ADR 0071): what
    :func:`read_bytes` raises, after ``fstat`` and before a byte is read."""


DIRECTORY_MODE: Final = 0o700
FILE_MODE: Final = 0o600
WRITE_FLAGS: Final = (
    os.O_WRONLY
    | os.O_CREAT
    | os.O_TRUNC
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_BINARY", 0)
)
READ_FLAGS: Final = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_BINARY", 0)
)
"""Read-only, never through a link, closed on exec — and **non-blocking**.

**And binary, on Windows** (M13.3, found by the rereading of the implementation and measured on the
Windows job): without ``O_BINARY`` an ``os.open`` there is in text mode, and a read turns ``\r\n``
into ``\n`` and stops at the first ``0x1A``. The tool and the verifier would share the translation
and agree on bytes the disk does not hold — the false positive of ADR 0038 §14 on the PC. The write
was measured right without it; :data:`WRITE_FLAGS` carries it all the same, because the mode is
``os.open``'s to decide and not the writer's. Elsewhere the flag does not exist and is ``0``.

``O_NONBLOCK`` is not an optimisation: without it the check one line below cannot run. Opening a
FIFO for reading **blocks until somebody opens the other end**, so a target that stopped being a
regular file between the classification and the open would hang the tool instead of being refused
by ``fstat`` — a defence in depth that the syscall never lets reach. On a regular file the flag
changes nothing. Found by writing the test for that race, not by the suite (M13.1)."""
CHUNK: Final = 64 * 1024


class FsReadTool(Tool):
    """Reads the file at ``root / path`` and returns its text (§18, MEDIUM).

    **Where the bytes go** (M13.1 dec. P): into the **result**, which is what ``fs.read`` exists
    for and which stays on its own route with rule 29 — the content and its size, ``bytes``. They
    never reach the audit, which keeps the path (§57, and ADR 0011: what enters an append-only log
    is never redacted); until M13.1b this said the audit kept the size too, and no event ever did.
    A failure carries sizes, never hashes, the way ``WriteNoteVerifier`` already does.

    A file that is not valid UTF-8 is a refusal and not a guess: ELA reads text, and a decoder
    that replaced what it could not read would put something in the result that is not in the
    file.
    """

    error_codes: ClassVar[frozenset[str]] = frozenset(
        {
            ARGUMENTS_INVALID,
            PATH_INVALID,
            PATH_SYMLINK,
            PATH_OUTSIDE_ROOT,
            PATH_IS_DIRECTORY,
            PATH_MISSING,
            NO_ROOT,
            IO_ERROR,
            ELA_S_OWN,
            HARD_LINK,
            NO_ANSWER,
            TOO_LARGE,
        }
    )
    output_keys: ClassVar[frozenset[str]] = frozenset({"path", "bytes", "content"})
    idempotent: ClassVar[bool] = True
    audit_numbers: ClassVar[frozenset[str]] = frozenset()
    """Reading twice leaves the disk as it was: a retry after a crash costs a second read."""
    relocatable: ClassVar[bool] = False
    """**Repeatable, and not relocatable** (M13.3, ADR 0048): the same path on another machine is
    another file, so a read that a silent node took is closed ``interrupted``, not done elsewhere.
    The tool that makes the declaration a declaration, and not another name for ``idempotent``."""
    under_the_root: ClassVar[bool] = True
    stop_point: ClassVar[StopPoint] = StopPoint(here=None, on_a_node=ENVELOPE)
    """A read has no effect in the world: its point is the call (M6.3c). Since M13.17 the call
    waits on the disk at most the guard's limit, and a stop is heard after it (ADR 0074 §7)."""

    def __init__(
        self,
        root: Path | str,
        clock: Clock,
        ids: IdGenerator,
        *,
        protected: Mapping[str, Path],
        disk: Disk | None = None,
        name: str = FS_READ_TOOL_NAME,
    ) -> None:
        super().__init__(FS_READ, clock, ids, name=name)
        self._root = resolve_workspace(root)
        self._protected: Mapping[str, Path] = MappingProxyType(dict(protected))
        self._disk = Disk() if disk is None else disk

    @property
    def disk(self) -> Disk:
        """The guard every look and read of this tool passes (M13.17, ADR 0074): the composition's,
        shared by the process; a guard of its own when none is handed, as in a test."""
        return self._disk

    @property
    def root(self) -> Path:
        """The resolved root: ``ELA_FS_ROOT``, never created here."""
        return self._root

    @property
    def protected(self) -> Mapping[str, Path]:
        """What ELA uses to exist, resolved and named (M13.15, ADR 0071; decision 36): no read
        reaches it either. Required, without a default, as for a write."""
        return self._protected

    async def prospect(self, arguments: JsonMapping, task: TaskId | None = None) -> Prospect:
        """What a read of this path would meet now (dec. G, and the rule of ADR 0045 §6-bis) — the
        look in the guard of the disk (M13.17, ADR 0074)."""
        try:
            looked = await self._disk.run(lambda _: self._look(arguments), _what(LOOK, arguments))
        except DiskSilent as silent:
            return _refused(NO_ANSWER, str(silent), self.name)
        return _prospect(looked, self.name)

    async def asserted(
        self,
        arguments: JsonMapping,
        task: TaskId | None = None,
        machine: DeviceId | None = None,
    ) -> Prospect:
        """What a read asserts, on a machine ELA has not looked at (M13.3): that the file the plan
        names is there, to be read."""
        path = arguments.get("path")
        if not isinstance(path, str):
            return _refused(ARGUMENTS_INVALID, "path must be a string", self.name)
        return _as_written(path, exists=True, does=ASSERTED_READS, tool_name=self.name)

    def _look(self, arguments: JsonMapping) -> tuple[Outcome | None, Target | None]:
        """The one place a read decides, read by the question and by the run.

        A file that is not there is **a refusal and not a question**: asking somebody to approve
        a read that cannot succeed is asking for an answer that changes nothing.
        """
        path = arguments.get("path")
        if not isinstance(path, str):
            return Outcome({}, ARGUMENTS_INVALID, "path must be a string"), None
        refused, target = looked_for_a_read(self._root, path, protected=self._protected)
        if refused is not None or target is None:
            return refused, target
        # The size as the disk says it now (M13.17, ADR 0074; decision 11): the question names it,
        # and a file over the ceiling is refused before the question.
        try:
            size = os.lstat(self._root / path).st_size
        except OSError as error:
            return Outcome({}, IO_ERROR, f"{type(error).__name__}: {error.strerror or error}"), None
        if size > FS_READ_MAX_BYTES:
            return Outcome({}, TOO_LARGE, _too_large(path, size)), None
        return None, replace(target, size=size)

    async def _run(self, arguments: JsonMapping, stop: TaskStop) -> Outcome:
        try:
            return await self._disk.run(lambda _: self._read(arguments), _what(READ, arguments))
        except DiskSilent as silent:
            return Outcome({}, NO_ANSWER, str(silent))

    def _read(self, arguments: JsonMapping) -> Outcome:
        """The look and the read, in the guard's thread: one piece of work with no effect."""
        refused, _ = self._look(arguments)
        if refused is not None:
            return refused
        path = arguments["path"]
        assert isinstance(path, str)
        try:
            data = read_bytes(self._root / path, at_most=FS_READ_MAX_BYTES)
        except MoreThanOneName:
            return Outcome({}, HARD_LINK, more_than_one_name_read(path))
        except OSError as error:
            return Outcome({}, IO_ERROR, f"{type(error).__name__}: {error.strerror or error}")
        if len(data) > FS_READ_MAX_BYTES:
            # The file grew between the look and the read: the same refusal, with what was read.
            return Outcome({}, TOO_LARGE, _too_large(path, len(data), grew=True))
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            return Outcome({}, IO_ERROR, f"{path!r} is not UTF-8 text ({len(data)} bytes)")
        return Outcome({"path": path, "bytes": len(data), "content": content})


class FsWriteTool(Tool):
    """Writes ``body`` at ``root / path``, never outside ``root`` (§18, **HIGH**).

    The first tool of a ``HIGH`` capability, and the reason the row exists at all: outside the
    workspace a write is irreversible while §37 does not exist.
    """

    error_codes: ClassVar[frozenset[str]] = frozenset(
        {
            ARGUMENTS_INVALID,
            PATH_INVALID,
            PATH_SYMLINK,
            PATH_OUTSIDE_ROOT,
            PATH_IS_DIRECTORY,
            OVERWRITE_MISMATCH,
            NO_ROOT,
            IO_ERROR,
            ELA_S_OWN,
            HARD_LINK,
            NO_ANSWER,
        }
    )
    output_keys: ClassVar[frozenset[str]] = frozenset({"path", "bytes", "overwrote"})
    idempotent: ClassVar[bool] = False
    audit_numbers: ClassVar[frozenset[str]] = frozenset()
    """**Not idempotent, and this is the difference from a note.**

    ``workspace.write_note`` may be repeated because rewriting the same body leaves the same
    file. Here a repetition is not the same act: the first run turns a creation into an
    overwrite, so the second one meets a world the approval did not describe and is refused by
    :data:`OVERWRITE_MISMATCH`. Declaring ``True`` would make the executor replay it after a
    crash and call that refusal a failure of the step (ADR 0021 §1).
    """
    relocatable: ClassVar[bool] = False
    under_the_root: ClassVar[bool] = True
    stop_point: ClassVar[StopPoint] = StopPoint(here=FIRST_WRITE, on_a_node=ENVELOPE)

    def __init__(
        self,
        root: Path | str,
        clock: Clock,
        ids: IdGenerator,
        *,
        protected: Mapping[str, Path],
        disk: Disk | None = None,
        name: str = FS_WRITE_TOOL_NAME,
    ) -> None:
        super().__init__(FS_WRITE, clock, ids, name=name)
        self._root = resolve_workspace(root)
        self._protected: Mapping[str, Path] = MappingProxyType(dict(protected))
        self._disk = Disk() if disk is None else disk

    @property
    def disk(self) -> Disk:
        """The guard every look and write of this tool passes (M13.17, ADR 0074)."""
        return self._disk

    @property
    def root(self) -> Path:
        """The resolved root: ``ELA_FS_ROOT``, never created here."""
        return self._root

    @property
    def protected(self) -> Mapping[str, Path]:
        """What ELA uses to exist, resolved and named (M13.14, ADR 0068): no write reaches it.
        Required, without a default — a tool built without the list would write anywhere."""
        return self._protected

    async def prospect_place(self, place: str, values: tuple[str, ...] = ()) -> Prospect:
        """Whether a write could start in ``place`` now: one entry of the scope of a policy, at its
        birth (M13.14, ADR 0068; decision 9, answer 25 of the review of its SPEC).

        The root is there; ``place`` is **a folder that is there** — classified as a write is, so a
        link, a path out of the root or a missing folder are refused with their code, and a file
        is :data:`NOT_A_FOLDER` —; and it is nothing of ELA's, :data:`ELA_S_OWN`. The answer's
        ``target`` is the folder on this disk, whole, beside the entry as written: what the
        preview of the policy shows (answer 20)."""
        if values:
            # ``fs.write`` names nothing by value (M13.15, ADR 0071): a value is refused.
            return _refused(ARGUMENTS_INVALID, "fs.write names nothing by value", self.name)
        try:
            looked = await self._disk.run(
                lambda _: looked_for_a_folder(
                    self._root, place, protected=self._protected, does=WRITES_IN
                ),
                f"{LOOK} {place!r}",
            )
        except DiskSilent as silent:
            return _refused(NO_ANSWER, str(silent), self.name)
        return _prospect(looked, self.name)

    async def asserted(
        self,
        arguments: JsonMapping,
        task: TaskId | None = None,
        machine: DeviceId | None = None,
    ) -> Prospect:
        """What a write asserts, on a machine ELA has not looked at (M13.3): the ``overwrite`` of
        the plan, in the tool's words — the fact the node's ``_look`` compares with its disk."""
        path = arguments.get("path")
        body = arguments.get("body")
        overwrite = arguments.get("overwrite")
        if not isinstance(path, str) or not isinstance(body, str):
            return _refused(ARGUMENTS_INVALID, "path and body must be strings", self.name)
        if not isinstance(overwrite, bool):
            return _refused(ARGUMENTS_INVALID, "overwrite must be a boolean", self.name)
        does = ASSERTED_OVERWRITES if overwrite else ASSERTED_CREATES
        return _as_written(path, exists=overwrite, does=does, tool_name=self.name)

    async def prospect(self, arguments: JsonMapping, task: TaskId | None = None) -> Prospect:
        """What a write of this path would meet now (dec. G, and ADR 0045 §6-bis).

        **This is where the contradiction is caught.** If the plan asserts «nothing is there» and
        something is, or the other way round, the call would be refused the instant it ran — so
        there is no question to ask, and asking it would be asking somebody to approve what ELA
        already knows it will refuse (ADR 0011 §3). The look is in the guard of the disk (M13.17).
        """
        try:
            looked = await self._disk.run(lambda _: self._look(arguments), _what(LOOK, arguments))
        except DiskSilent as silent:
            return _refused(NO_ANSWER, str(silent), self.name)
        return _prospect(looked, self.name)

    def _look(self, arguments: JsonMapping) -> tuple[Outcome | None, Target | None]:
        """The one place a write decides: read by the question and by the run.

        The comparison is between the ``overwrite`` the call asserts and the disk. Because the
        question is only composed when the two already agree, the assertion **is** the fact the
        user approved — which is what makes the refusal below true when it fires later.
        """
        path = arguments.get("path")
        body = arguments.get("body")
        overwrite = arguments.get("overwrite")
        if not isinstance(path, str) or not isinstance(body, str):
            return Outcome({}, ARGUMENTS_INVALID, "path and body must be strings"), None
        if not isinstance(overwrite, bool):
            return Outcome({}, ARGUMENTS_INVALID, "overwrite must be a boolean"), None
        return looked_for_a_write(self._root, path, overwrite, protected=self._protected)

    async def _run(self, arguments: JsonMapping, stop: TaskStop) -> Outcome:
        try:
            return await self._disk.run(
                lambda gone: self._write(arguments, stop, gone), _what(WRITE, arguments)
            )
        except DiskSilent as silent:
            return Outcome({}, NO_ANSWER, str(silent))

    def _write(self, arguments: JsonMapping, stop: TaskStop, gone: Gone) -> Outcome:
        """The look and the write, in the guard's thread (M13.17, ADR 0074; decision 52): **the
        mark of an abandoned wait is read before every step with an effect** — the folder, then the
        file —, so a write abandoned while it was looking never writes. The tool's point is
        listened to right before the first effect, in the same thread, with nothing in between."""
        refused, _ = self._look(arguments)
        if refused is not None:
            return refused
        path, body = arguments["path"], arguments["body"]
        assert isinstance(path, str) and isinstance(body, str)
        target = self._root / path
        gone.begin(MAKING_THE_FOLDER)
        stop.listen(FIRST_WRITE)
        try:
            target.parent.mkdir(mode=DIRECTORY_MODE, parents=True, exist_ok=True)
            data = body.encode("utf-8")
            gone.begin(WRITING)
            descriptor = os.open(target, WRITE_FLAGS, FILE_MODE)
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
        except OSError as error:
            return Outcome({}, IO_ERROR, f"{type(error).__name__}: {error.strerror or error}")
        return Outcome(
            {"path": path, "bytes": len(data), "overwrote": bool(arguments["overwrite"])}
        )


LOOK: Final = "a look at"
READ: Final = "a read of"
WRITE: Final = "a write of"


def _what(verb: str, arguments: JsonMapping) -> str:
    """What a wait on the disk is for, in its sentence: a verb and the path, never a content."""
    path = arguments.get("path")
    return f"{verb} {path!r}" if isinstance(path, str) else f"{verb} a path"


def _prospect(looked: tuple[Outcome | None, Target | None], tool_name: str) -> Prospect:
    """A tool's own refusal, turned into what the executor needs before asking.

    The conversion and nothing else: the decision was taken in ``_look``, which is also what runs
    when the tool really runs. One fact, one definition, one place.
    """
    refused, target = looked
    if refused is None:
        return Prospect(target=target)
    return Prospect(
        refusal=ErrorMetadata(
            code=refused.code or IO_ERROR,
            message=refused.message,
            tool_name=tool_name,
            retryable=refused.retryable,
        )
    )


def _refused(code: str, message: str, tool_name: str) -> Prospect:
    """A refusal that needs no disk: the shape of the arguments, or the grammar of the path."""
    return Prospect(refusal=ErrorMetadata(code=code, message=message, tool_name=tool_name))


def _as_written(path: str, *, exists: bool, does: str, tool_name: str) -> Prospect:
    """The path as the plan writes it, under a root ELA has not seen (M13.3): refused only by the
    grammar every machine shares, which is pure (ADR 0048 §4)."""
    if not is_relative_note_path(path):
        return _refused(
            PATH_INVALID, PathProblem(PATH_INVALID, INVALID_SHAPE).message(path), tool_name
        )
    return Prospect(target=Target(resolved=path, exists=exists, does=does, label=FILE))


def _no_root(root: Path) -> str:
    """The root, which is a configured directory and never the user's content (§57)."""
    return f"{root} is not there: ELA does not create the folder you declared in ELA_FS_ROOT"


def looked_for_a_folder(
    root: Path, place: str, *, protected: Mapping[str, Path], does: str
) -> tuple[Outcome | None, Target | None]:
    """**Whether a policy could name ``place``**, in one place (M13.14, ADR 0068; M13.15, ADR
    0071): the root is there; ``place`` is **a folder that is there** — classified as a write is,
    so a link, a path out of the root or a missing folder are refused with their code, and a file
    is :data:`NOT_A_FOLDER` —; and it is nothing of ELA's, :data:`ELA_S_OWN`, in both directions.
    ``fs.write``'s, and the four files' from the browser — which read or write there. The target is
    the folder on this disk, whole, beside the entry as written: what the preview shows. ``does``
    is the tool's word for what a policy lets it do there."""
    if not root.is_dir():
        return Outcome({}, NO_ROOT, _no_root(root)), None
    problem = classify(root, place)
    if problem is None:
        return Outcome(
            {}, NOT_A_FOLDER, f"{place!r} is a file and not a folder: a policy names folders"
        ), None
    if problem.code != PATH_IS_DIRECTORY:
        return Outcome({}, problem.code, problem.message(place)), None
    folder = root / place
    what = _ela_s_own(folder, protected)
    if what is not None:
        return Outcome({}, ELA_S_OWN, _reaches(place, what)), None
    return None, Target(resolved=str(folder), exists=True, does=does, label=FOLDER)


def looked_for_a_read(
    root: Path, path: str, *, protected: Mapping[str, Path]
) -> tuple[Outcome | None, Target | None]:
    """**What a read refuses, in one place**: the root, and the classification ``fs`` shares with
    its verifiers — a file that is not there is a refusal, not a question. ``fs.read``'s, and an
    upload's from the browser (M13.13, ADR 0066; answer 19 of the review of its SPEC): the refusal
    of a text that is not UTF-8 stays ``fs.read``'s own, because its text enters a result.

    **Since M13.15** (ADR 0071; decision 7, answer 36 of the review of its SPEC) also what ELA uses
    to exist, :data:`ELA_S_OWN`, in both directions, and a file with more than one name,
    :data:`HARD_LINK` — the same two answers a write gives, under a yes or under a policy: the
    places are compared as paths, and a second name would step around the comparison. ``protected``
    is keyword and without a default, so a caller cannot forget it."""
    if not root.is_dir():
        return Outcome({}, NO_ROOT, _no_root(root)), None
    problem = classify(root, path)
    if problem is not None:
        code = problem.code if problem.code in READ_REFUSALS else IO_ERROR
        return Outcome({}, code, problem.message(path)), None
    target = root / path
    what = _ela_s_own(target, protected)
    if what is not None:
        return Outcome({}, ELA_S_OWN, _reaches_read(path, what)), None
    try:
        names = os.lstat(target).st_nlink
    except OSError as error:
        return Outcome({}, IO_ERROR, f"{type(error).__name__}: {error.strerror or error}"), None
    if names > 1:
        return Outcome({}, HARD_LINK, more_than_one_name_read(path)), None
    return None, Target(resolved=str(target), exists=True, does=READS, label=FILE)


def looked_for_a_write(
    root: Path, path: str, overwrite: bool, *, protected: Mapping[str, Path]
) -> tuple[Outcome | None, Target | None]:
    """**What a write refuses, in one place**: the root, the classification, what ELA uses to
    exist (M13.14), and ``overwrite`` as an assertion on the world, both ways (ADR 0045 §7) — and a
    file with more than one name, which is not overwritten (M13.14). ``fs.write``'s, and a
    download's from the browser (M13.13, ADR 0066).

    ``protected`` is the list of the places no write reaches, named — the composition's
    (``Settings.ela_s_own``, a node's ``NodeConfig.own``): keyword and without a default, so a
    caller cannot forget it."""
    if not root.is_dir():
        return Outcome({}, NO_ROOT, _no_root(root)), None
    problem = classify(root, path)
    if problem is not None and problem.code != PATH_MISSING:
        code = problem.code if problem.code in WRITE_REFUSALS else IO_ERROR
        return Outcome({}, code, problem.message(path)), None
    target = root / path
    what = _ela_s_own(target, protected)
    if what is not None:
        return Outcome({}, ELA_S_OWN, _reaches(path, what)), None
    there = problem is None
    if there is not overwrite:
        return Outcome({}, OVERWRITE_MISMATCH, _moved(path, declared=overwrite)), None
    if there:
        try:
            names = os.lstat(target).st_nlink
        except OSError as error:
            return Outcome({}, IO_ERROR, f"{type(error).__name__}: {error.strerror or error}"), None
        if names > 1:
            return Outcome({}, HARD_LINK, _more_than_one_name(path)), None
    does = OVERWRITES if there else CREATES
    return None, Target(resolved=str(target), exists=there, does=does, label=FILE)


def which_place(target: Path, protected: Mapping[str, Path]) -> str | None:
    """Which place of ``protected`` the target is, holds or lies within — by its spelling and by
    what the volume says (:func:`~ela.tools.paths.within`) —, or ``None``. Public since M13.17
    (ADR 0074): the verifiers and the placing of a download ask the same question."""
    return _ela_s_own(target, protected)


def _ela_s_own(target: Path, protected: Mapping[str, Path]) -> str | None:
    """Which place of ``protected`` the target is, holds or lies within — by its spelling and by
    what the volume says (:func:`~ela.tools.paths.within`) —, or ``None``."""
    for what, place in protected.items():
        if within(target, place) or within(place, target):
            return what
    return None


def _too_large(path: str, size: int, *, grew: bool = False) -> str:
    """The two sizes, never a hash (ADR 0045 §8): the path and the numbers. A file that grew after
    the look says so: the bytes read stop one past the ceiling."""
    if grew:
        return (
            f"{path!r} grew past {FS_READ_MAX_BYTES} bytes, the most fs.read reads, after it was "
            f"looked at ({size} read): nothing was returned"
        )
    # True before the question and after a yes alike: the look runs at both (the consistency
    # reading of M13.17, R9).
    return (
        f"{path!r} is {size} bytes, and fs.read reads at most {FS_READ_MAX_BYTES}: nothing is read"
    )


def _reaches(path: str, what: str) -> str:
    """The path and the name of the place, never a content (§57)."""
    return (
        f"{path!r} reaches {what}: a write of ELA never touches what ELA uses to exist, under a "
        "yes or under a policy"
    )


def _reaches_read(path: str, what: str) -> str:
    """The path and the name of the place, never a content (§57)."""
    return (
        f"{path!r} reaches {what}: a read of ELA never takes what ELA uses to exist, under a yes "
        "or under a policy"
    )


def more_than_one_name_read(path: str) -> str:
    """Why a file with more than one name is not read (M13.15, ADR 0071): the path, never a
    content (§57)."""
    return (
        f"{path!r} is a file with more than one name: what would be read is a file other folders "
        "also name"
    )


def _more_than_one_name(path: str) -> str:
    return (
        f"{path!r} is a file with more than one name: overwriting it would change it under its "
        "other names too, in places no folder you chose names"
    )


def read_bytes(target: Path, *, at_most: int | None = None) -> bytes:
    """The bytes of a regular file **with one name**, opened read-only and **never through a link**
    — what ``fs.read`` reads, and what an upload gives a page (M13.13; M13.15, ADR 0071).

    Regular and with one name are asked of **the descriptor that reads**, with ``fstat``: between
    the look at the path and the ``open`` the file can change, and what is read is what the
    descriptor holds. A second name is :class:`MoreThanOneName`. ``at_most``, when given, stops the
    reading one byte past it (decision 51 of the review of M13.15): a file that grew after it was
    measured answers more than ``at_most`` bytes, and the caller refuses it without reading the
    rest."""
    return _read(target, at_most)


def measured(target: Path) -> tuple[int, str]:
    """The size of a regular file and the sha256 of its bytes, in hexadecimal — read as
    :func:`read_bytes` reads, never through a link, and **without holding the file**: what a
    download left is as large as its site made it (M13.13)."""
    descriptor = os.open(target, READ_FLAGS)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise OSError(PATH_NOT_REGULAR)
        size, digest = 0, hashlib.sha256()
        while chunk := os.read(descriptor, CHUNK):
            size += len(chunk)
            digest.update(chunk)
    finally:
        os.close(descriptor)
    return size, digest.hexdigest()


def _moved(path: str, *, declared: bool) -> str:
    """Both directions, named (M13.1 dec. Q). The path, never the content (§57).

    **«Declared», not «approved»**, and the word carries the whole of ADR 0045 §6-bis. This
    refusal is born in two places: before the question, where nobody has approved anything yet,
    and before the write, where what was approved *is* what the plan declared — because the
    question is composed only when the declaration and the disk already agree. «Approved» would
    be a false diagnosis in the first place and a true one in the second; «declared» is true in
    both, so there is one message and not two.
    """
    if declared:
        return f"{path!r} was declared as an overwrite and nothing is there now"
    return f"{path!r} was declared as a new file and something is there now"


def _read(target: Path, at_most: int | None = None) -> bytes:
    """The file's bytes, opened read-only and never through a link.

    ``fstat`` on the open descriptor reconfirms the regular file the classification saw, **with one
    name** (M13.15): between the two something could have changed, and what is read is what the
    descriptor holds. With ``at_most``, at most that many bytes and one more — **to the byte**: no
    read asks for more than what is left to the limit and one, whatever the size of a piece.
    """
    descriptor = os.open(target, READ_FLAGS)
    try:
        held = os.fstat(descriptor)
        if not stat.S_ISREG(held.st_mode):
            raise OSError(PATH_NOT_REGULAR)
        if held.st_nlink > 1:
            raise MoreThanOneName(HARD_LINK)
        chunks: list[bytes] = []
        size = 0
        limit = None if at_most is None else at_most + 1
        while limit is None or size < limit:
            chunk = os.read(descriptor, CHUNK if limit is None else min(CHUNK, limit - size))
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
    finally:
        os.close(descriptor)
    return b"".join(chunks)
