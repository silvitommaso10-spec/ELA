"""The folder of the memory on a real disk (M15.4, ADR 0087 §4).

Two write there, ELA and the person, with programs that do not know each other. So ELA never puts a
file over another: it **exchanges** the two names in one call of the kernel — ``renamex_np`` on
macOS, ``renameat2`` on Linux — and what was there comes out whole, to be looked at. "Look, and then
rename" is not a fallback: over 2000 races it lost about 310 corrections of the person, and the
exchange none (``docs/milestones/M15.4.md`` §1). Where the call is not there, or the disk refuses
it, :meth:`DiskMemoryFiles.can_exchange` says so and :mod:`ela.memory` does not write.

Nothing here decides anything about a memory: names and bytes.
"""

from __future__ import annotations

import contextlib
import ctypes
import errno
import os
import stat
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Final

from ela.ports import MOST_READ, FileStamp

__all__ = ["ARCHIVE", "CAME_OUT", "GOING_IN", "DiskMemoryFiles", "exchanged", "renamed"]

ARCHIVE: Final = "archivio"
CAME_OUT: Final = ".uscito."
"""How the name of a file begins once another took its place."""
GOING_IN: Final = ".nuovo."
"""How the name of a file begins until it has its own."""
_HERE: Final = -100
"""``AT_FDCWD`` of Linux: the paths are whole, and the folder they start from is not used."""
_APPLE: Final = {"exchange": 0x2, "keep": 0x4}
_LINUX: Final = {"exchange": 0x2, "keep": 0x1}


def _call(old: Path, new: Path, how: str) -> None:
    """One rename of the kernel's, with a flag Python has no name for."""
    names = (os.fsencode(old), os.fsencode(new))
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        if sys.platform == "darwin":
            done = libc.renamex_np(*names, ctypes.c_uint(_APPLE[how]))
        elif sys.platform == "linux":
            done = libc.renameat2(_HERE, names[0], _HERE, names[1], ctypes.c_uint(_LINUX[how]))
        else:
            raise AttributeError(sys.platform)
    except AttributeError:
        raise OSError(errno.ENOSYS, "this system has no exchange of two files") from None
    if done != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(old), None, str(new))


def exchanged(one: Path, other: Path) -> None:
    """The two names change places, at once: there is no moment in which either is missing."""
    _call(one, other, "exchange")


def renamed(old: Path, new: Path) -> None:
    """A new name, and :class:`FileExistsError` when it is taken: never over another file."""
    _call(old, new, "keep")


class DiskMemoryFiles:
    """The :class:`~ela.ports.MemoryFiles` of a folder of this machine."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def look(self) -> Mapping[str, FileStamp] | None:
        try:
            if not stat.S_ISDIR(os.lstat(self._folder).st_mode):
                return None
        except OSError:
            return None
        return dict(self._files())

    def _files(self) -> Iterator[tuple[str, FileStamp]]:
        """Names, and no :class:`Path` for each: who watches the folder looks at it all the time."""
        root = os.fspath(self._folder)
        for folder, _, names in os.walk(root):
            inside = folder[len(root) :].strip(os.sep).replace(os.sep, "/")
            for name in names:
                with contextlib.suppress(OSError):  # gone between the list and the look
                    seen = os.lstat(os.path.join(folder, name))
                    if stat.S_ISREG(seen.st_mode):
                        yield (
                            f"{inside}/{name}" if inside else name,
                            FileStamp(seen.st_mtime_ns, seen.st_size, seen.st_ino),
                        )

    def read(self, name: str) -> bytes | None:
        try:
            opened = os.open(
                self._folder / name,
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0),
            )
        except OSError:
            return None
        try:
            if not stat.S_ISREG(os.fstat(opened).st_mode):
                return None
            with os.fdopen(opened, "rb", closefd=False) as file:
                data = file.read(MOST_READ + 1)
        finally:
            os.close(opened)
        return data if len(data) <= MOST_READ else None

    def can_exchange(self) -> bool:
        pair: list[Path] = []
        try:
            for data in (b"1", b"2"):
                pair.append(self._written(self._folder / "prova", data))
            exchanged(*pair)
            return pair[0].read_bytes() == b"2"
        except OSError:
            return False
        finally:
            for one in pair:
                with contextlib.suppress(OSError):
                    one.unlink()

    def make(self) -> None:
        self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        (self._folder / ARCHIVE).mkdir(mode=0o700, exist_ok=True)

    def put(self, name: str, data: bytes) -> bool:
        path = self._folder / name
        if path.parent != self._folder:
            path.parent.mkdir(mode=0o700, exist_ok=True)
        new = self._written(path, data)
        try:
            renamed(new, path)
        except OSError as wrong:
            new.unlink()
            if not isinstance(wrong, FileExistsError):
                raise
            return False
        return True

    def exchange(self, name: str, data: bytes, mark: str) -> str | None:
        path = self._folder / name
        if not path.parent.is_dir():
            return None
        new = self._written(path, data)
        try:
            new = self._as_what_comes_out(new, path, mark)
            exchanged(new, path)
        except OSError as wrong:
            new.unlink()
            if not isinstance(wrong, FileNotFoundError):
                raise
            return None
        return new.relative_to(self._folder).as_posix()

    def swap(self, name: str, other: str) -> bool:
        try:
            exchanged(self._folder / name, self._folder / other)
        except FileNotFoundError:
            return False
        return True

    def rename(self, name: str, new: str) -> bool:
        try:
            renamed(self._folder / name, self._folder / new)
        except (FileExistsError, FileNotFoundError):
            return False
        return True

    def remove(self, name: str) -> None:
        (self._folder / name).unlink(missing_ok=True)

    @staticmethod
    def _written(beside: Path, data: bytes) -> Path:
        """A new file next to ``beside``, on the disk whole or not at all, with a name nobody
        has."""
        number, opened = 0, None
        while opened is None:
            number += 1
            path = beside.with_name(f"{GOING_IN}{number}.{beside.name}")
            with contextlib.suppress(FileExistsError):
                opened = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(opened, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(opened)
        except OSError:
            path.unlink()
            raise
        return path

    @staticmethod
    def _as_what_comes_out(new: Path, path: Path, mark: str) -> Path:
        """The name what is in the place of ``path`` will have: taken only once ``new`` is whole, so
        that no file cut by a fall has it."""
        number = 1
        while True:
            name = path.with_name(f"{CAME_OUT}{mark}.{number}.{path.name}")
            try:
                renamed(new, name)
            except FileExistsError:
                number += 1
            else:
                return name
