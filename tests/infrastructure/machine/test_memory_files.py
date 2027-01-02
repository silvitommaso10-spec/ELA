"""The folder of the memory on a real disk (M15.4 §1; ADR 0087 §4): the exchange of two files, the
new file that never covers another, and what is looked at without being read."""

from __future__ import annotations

import ctypes
import errno
import os
import stat
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine import DiskMemoryFiles, memory_files
from ela.ports import MOST_READ
from tests.machines import DARWIN_KERNEL, LINUX_KERNEL, POSIX, needs

pytestmark = needs(POSIX)


@pytest.fixture
def files(tmp_path: Path) -> DiskMemoryFiles:
    made = DiskMemoryFiles(tmp_path / "ela" / "memoria")
    made.make()
    return made


def test_the_two_files_change_places_and_what_came_out_is_whole(
    files: DiskMemoryFiles, tmp_path: Path
) -> None:
    folder = tmp_path / "ela" / "memoria"
    assert files.put("gusti.md", b"prima")
    before = (folder / "gusti.md").stat().st_ino
    out = files.exchange("gusti.md", b"dopo", "12-ab")
    assert out == ".uscito.12-ab.1.gusti.md"  # whoever finds it after a fall reads the mark there
    assert files.read("gusti.md") == b"dopo"
    assert files.read(out) == b"prima"
    assert (folder / out).stat().st_ino == before  # the very file: who had it open writes there
    assert (folder / "gusti.md").stat().st_mode & 0o777 == 0o600


def test_two_that_come_out_have_two_names(files: DiskMemoryFiles) -> None:
    files.put("gusti.md", b"a")
    outs = [files.exchange("gusti.md", data, "12-ab") for data in (b"b", b"c")]
    assert outs == [".uscito.12-ab.1.gusti.md", ".uscito.12-ab.2.gusti.md"]
    assert [files.read(one or "") for one in outs] == [b"a", b"b"]


def test_what_came_out_goes_back_as_the_very_file(files: DiskMemoryFiles, tmp_path: Path) -> None:
    folder = tmp_path / "ela" / "memoria"
    files.put("gusti.md", b"prima")
    before = (folder / "gusti.md").stat().st_ino
    out = files.exchange("gusti.md", b"dopo", "12-ab") or ""
    assert files.swap(out, "gusti.md")
    assert (files.read("gusti.md"), files.read(out)) == (b"prima", b"dopo")
    assert (folder / "gusti.md").stat().st_ino == before
    files.remove("gusti.md")
    assert not files.swap(out, "gusti.md")
    assert files.read(out) == b"dopo"


def test_an_exchange_with_a_file_that_is_not_there_writes_nothing(files: DiskMemoryFiles) -> None:
    assert files.exchange("gusti.md", b"dopo", "12-ab") is None
    assert files.look() == {}


def test_a_new_file_never_covers_another(files: DiskMemoryFiles) -> None:
    assert files.put("gusti.md", b"prima")
    assert not files.put("gusti.md", b"dopo")
    assert files.read("gusti.md") == b"prima"
    assert list(files.look() or ()) == ["gusti.md"]


def test_a_name_never_covers_another(files: DiskMemoryFiles) -> None:
    files.put("a.md", b"a")
    files.put("b.md", b"b")
    assert not files.rename("a.md", "b.md")
    assert not files.rename("c.md", "d.md")
    assert files.rename("a.md", "c.md")
    assert {name: files.read(name) for name in files.look() or ()} == {"b.md": b"b", "c.md": b"a"}


def test_the_look_is_of_every_file_and_opens_none(
    files: DiskMemoryFiles, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "ela" / "memoria"
    files.put("gusti.md", b"a")
    files.put("archivio/gusti.md", b"b")
    (folder / "mia" / "cartella").mkdir(parents=True)
    (folder / "mia" / "cartella" / "nota.txt").write_bytes(b"c")
    (folder / "via.md").symlink_to("/etc/hosts")
    monkeypatch.setattr(os, "open", lambda *_: pytest.fail("a look opens no file"))
    seen = files.look()
    assert seen is not None
    assert set(seen) == {"gusti.md", "archivio/gusti.md", "mia/cartella/nota.txt"}


def test_a_link_is_not_followed(files: DiskMemoryFiles, tmp_path: Path) -> None:
    outside = tmp_path / "fuori.txt"
    outside.write_bytes(b"fuori")
    (tmp_path / "ela" / "memoria" / "via.md").symlink_to(outside)
    assert files.read("via.md") is None


def test_a_file_too_long_is_not_read(files: DiskMemoryFiles, tmp_path: Path) -> None:
    with (tmp_path / "ela" / "memoria" / "film.mov").open("wb") as opened:
        opened.truncate(MOST_READ + 1)
    assert files.read("film.mov") is None
    assert files.read("gusti.md") is None


def test_a_file_as_long_as_that_is_read_and_closed(
    files: DiskMemoryFiles, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(memory_files, "MOST_READ", 8)
    opened: list[int] = []
    closed: list[int] = []
    really_open, really_close = os.open, os.close

    def opens(*args: Any) -> int:
        opened.append(really_open(*args))
        return opened[-1]

    def closes(one: int) -> None:
        closed.append(one)
        really_close(one)

    files.put("giusto.md", b"12345678")
    files.put("lungo.md", b"123456789")
    (tmp_path / "ela" / "memoria" / "cartella").mkdir()
    monkeypatch.setattr(os, "open", opens)
    monkeypatch.setattr(os, "close", closes)
    assert files.read("giusto.md") == b"12345678"
    assert files.read("lungo.md") is None
    assert files.read("cartella") is None
    assert opened == closed != []


def test_what_is_written_is_on_the_disk_before_it_has_its_name(
    files: DiskMemoryFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All of it: a disk that loses its power has the file of before, or this one."""
    waited: list[int] = []
    monkeypatch.setattr(memory_files.os, "fsync", lambda one: waited.append(os.fstat(one).st_size))
    files.put("gusti.md", b"prima")
    files.exchange("gusti.md", b"e dopo", "12-ab")
    assert waited == [len(b"prima"), len(b"e dopo")]


def test_a_folder_ela_makes_is_of_the_person_only(files: DiskMemoryFiles, tmp_path: Path) -> None:
    before = os.umask(0)
    try:
        assert files.put("viaggi/lisbona.md", b"a")
    finally:
        os.umask(before)
    assert (tmp_path / "ela" / "memoria" / "viaggi").stat().st_mode & 0o777 == 0o700


def test_a_folder_that_is_not_there(tmp_path: Path) -> None:
    files = DiskMemoryFiles(tmp_path / "niente")
    assert files.look() is None
    assert not files.can_exchange()
    (tmp_path / "niente").write_bytes(b"un file")
    assert files.look() is None


def test_what_is_removed_twice_is_removed(files: DiskMemoryFiles) -> None:
    files.put("gusti.md", b"a")
    files.remove("gusti.md")
    files.remove("gusti.md")
    assert files.look() == {}


def test_a_folder_with_the_name_of_a_file_is_not_read(
    files: DiskMemoryFiles, tmp_path: Path
) -> None:
    (tmp_path / "ela" / "memoria" / "gusti.md").mkdir()
    assert files.read("gusti.md") is None
    assert not files.put("gusti.md", b"a")
    assert files.look() == {}


@pytest.mark.parametrize(
    ("call", "refused"),
    [
        ("put", "renamed"),
        ("put", "fsync"),
        ("exchange", "renamed"),
        ("exchange", "exchanged"),
        ("exchange", "fsync"),
    ],
)
def test_what_a_disk_refuses_leaves_nothing_behind(
    files: DiskMemoryFiles, monkeypatch: pytest.MonkeyPatch, call: str, refused: str
) -> None:
    def refuses(*_: object) -> None:
        raise OSError(errno.EIO, os.strerror(errno.EIO))

    files.put("gusti.md", b"prima")
    monkeypatch.setattr(memory_files.os if refused == "fsync" else memory_files, refused, refuses)
    with pytest.raises(OSError, match=os.strerror(errno.EIO)):
        files.put("altro.md", b"a") if call == "put" else files.exchange("gusti.md", b"a", "12-ab")
    assert list(files.look() or ()) == ["gusti.md"]
    assert files.read("gusti.md") == b"prima"


def test_the_exchange_makes_no_folder(files: DiskMemoryFiles, tmp_path: Path) -> None:
    """In an archive somebody took away there is no file to exchange with."""
    (tmp_path / "ela" / "memoria" / "archivio").rmdir()
    assert files.exchange("archivio/gusti.md", b"a", "12-ab") is None
    assert files.put("archivio/gusti.md", b"a")


@needs(DARWIN_KERNEL)
def test_a_file_locked_in_the_finder_is_denied_and_the_others_are_not(
    files: DiskMemoryFiles, tmp_path: Path
) -> None:
    """«Bloccato», in the window of its information: the kernel refuses the exchange, and nothing
    is left beside it."""
    files.put("casa.md", b"prima")
    files.put("gusti.md", b"prima")
    path = tmp_path / "ela" / "memoria" / "casa.md"
    os.chflags(path, stat.UF_IMMUTABLE)
    try:
        with pytest.raises(PermissionError):
            files.exchange("casa.md", b"dopo", "12-ab")
        assert files.can_exchange()
        assert sorted(files.look() or ()) == ["casa.md", "gusti.md"]
        assert files.read("casa.md") == b"prima"
        assert files.exchange("gusti.md", b"dopo", "12-ab") is not None
    finally:
        os.chflags(path, 0)


@needs(DARWIN_KERNEL)
def test_macos_has_the_exchange(files: DiskMemoryFiles) -> None:
    assert files.can_exchange()
    assert files.look() == {}


@needs(LINUX_KERNEL)
def test_linux_has_the_exchange(files: DiskMemoryFiles) -> None:
    assert files.can_exchange()
    assert files.look() == {}


@pytest.mark.parametrize("said", [errno.ENOTSUP, errno.EINVAL, errno.ENOSYS])
def test_a_disk_that_has_none_says_so(
    files: DiskMemoryFiles, monkeypatch: pytest.MonkeyPatch, said: int
) -> None:
    def refuses(*_: object) -> None:
        raise OSError(said, os.strerror(said))

    monkeypatch.setattr(memory_files, "exchanged", refuses)
    assert not files.can_exchange()
    assert files.look() == {}  # and the two files it tried with are not left there


def test_the_kernel_of_linux_is_asked_in_its_words(monkeypatch: pytest.MonkeyPatch) -> None:
    """``renameat2(2)`` and ``linux/fs.h``: ``AT_FDCWD`` is -100, ``RENAME_NOREPLACE`` 1 and
    ``RENAME_EXCHANGE`` 2. On the machines of Apple nobody else would see one of them change."""
    asked: list[tuple[Any, ...]] = []

    class Libc:
        @staticmethod
        def renameat2(*args: Any) -> int:
            asked.append((*args[:-1], args[-1].value))
            return 0

    monkeypatch.setattr(memory_files.sys, "platform", "linux")
    monkeypatch.setattr(ctypes, "CDLL", lambda *_, **__: Libc)
    memory_files.exchanged(Path("/a"), Path("/b"))
    memory_files.renamed(Path("/a"), Path("/b"))
    assert asked == [(-100, b"/a", -100, b"/b", 2), (-100, b"/a", -100, b"/b", 1)]


def test_a_system_without_the_call_says_so(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(memory_files.sys, "platform", "sunos5")
    with pytest.raises(OSError, match="exchange"):
        memory_files.exchanged(tmp_path / "a", tmp_path / "b")
