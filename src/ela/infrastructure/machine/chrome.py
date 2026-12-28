"""The installed Chrome of a Windows machine (M13.11, ADR 0075 §2): where a node finds it, what it
looks at before every launch, and which version it is.

**Asked of the system, never of the environment.** The folder of the programs is what
``SHGetKnownFolderPath(FOLDERID_ProgramFiles)`` answers, once at start-up — not ``%ProgramFiles%``,
which whoever started the node can set —, and only an administrator writes there. **Never
``%LOCALAPPDATA%``**, which the user writes: a Chrome installed for one user only, under it, is no
browser for ELA, and the line of the start-up says so. And never Playwright's ``channel``, which on
Windows looks under ``%LOCALAPPDATA%`` first: the driver launches, by ``executable_path``, exactly
the file the node looked at.

**What is looked at before every launch, and what it costs**: the file is there and is a file —
not a link, not a reparse point (``is_symlink()`` does not see a junction) —, with ``os.lstat`` and
the attribute Windows keeps: microseconds. **The version** is read from the file
(``GetFileVersionInfoW``, with ``ctypes``, in the node's process: under a millisecond, no child).
**Not the sha256**, which changes at every update and does not say ``<version>\\chrome.dll``;
**not the signature**, which may ask the network about a revoked certificate — the measure (E0)
and the proof read it.

**Here because it reaches the operating system** (rule 32): ``ctypes`` lives in this package. The
part that decides — which file, which sentence — is :func:`looked_up`, pure, and held by a test on
any system with the folders and the readings given; the readings themselves are held by the job of
Windows.
"""

from __future__ import annotations

import os
import stat
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

__all__ = [
    "CHROME_IN_THE_PROGRAMS",
    "InstalledChrome",
    "NoInstalledChrome",
    "WindowsFolders",
    "file_version",
    "installed_chrome",
    "launchable",
    "looked_up",
    "windows_folders",
]

CHROME_IN_THE_PROGRAMS: Final = ("Google", "Chrome", "Application", "chrome.exe")
"""Where Google's installer puts Chrome under a folder of programs — the one path the node looks
at (A:31, A:59; E0, E:10)."""

PROGRAM_FILES: Final = "905e63b6-c1bf-494e-b29c-65b732d3d21a"
"""``FOLDERID_ProgramFiles``: for a 32-bit process on a 64-bit Windows it answers
``Program Files (x86)``, and the line of the start-up says which Python asked."""

LOCAL_APP_DATA: Final = "f1b32785-6fba-4fcf-9d55-7b8e7f157091"
"""``FOLDERID_LocalAppData``: asked only to say that a Chrome is there for one user, and unused."""

REPARSE_POINT: Final = 0x400
"""``FILE_ATTRIBUTE_REPARSE_POINT``: a junction, a mount point, a link of any kind."""

FIXED_SIGNATURE: Final = 0xFEEF04BD
"""What ``VS_FIXEDFILEINFO.dwSignature`` holds when the block is one."""


@dataclass(frozen=True, slots=True)
class WindowsFolders:
    """What the system says of this process's folders: the programs', the user's local data, and
    whether this Python is a 32-bit one."""

    programs: Path
    local: Path
    thirty_two_bits: bool


@dataclass(frozen=True, slots=True)
class InstalledChrome:
    """The Chrome a node launches: the file, by its whole path, and its version, read from it —
    and whether a 32-bit Python asked, which the system answers with ``Program Files (x86)``."""

    path: Path
    version: str
    thirty_two_bits: bool = False


@dataclass(frozen=True, slots=True)
class NoInstalledChrome:
    """Why there is no Chrome for ELA on this machine: the sentence the start-up says."""

    reason: str


def launchable(path: Path) -> str | None:
    """Why ``path`` cannot be launched as a browser — or ``None``: there, and a regular file that is
    neither a link nor a reparse point. Never follows a link: ``os.lstat``."""
    try:
        found = os.lstat(path)
    except FileNotFoundError:
        return "it is not there"
    except OSError as error:
        return f"it cannot be read ({error.strerror or type(error).__name__})"
    if getattr(found, "st_file_attributes", 0) & REPARSE_POINT:
        return "it is a reparse point"
    if stat.S_ISLNK(found.st_mode):
        return "it is a link"
    if not stat.S_ISREG(found.st_mode):
        return "it is not a file"
    return None


def looked_up(
    folders: WindowsFolders,
    *,
    launchable: Callable[[Path], str | None] = launchable,
    version_of: Callable[[Path], str | None],
) -> InstalledChrome | NoInstalledChrome:
    """The installed Chrome of ``folders``, or why there is none for ELA: the one decision of this
    module, pure — the readings are given."""
    path = folders.programs.joinpath(*CHROME_IN_THE_PROGRAMS)
    asked = (
        f" (this Python is a 32-bit one, and the folder of the programs the system gives it is "
        f"{folders.programs})"
        if folders.thirty_two_bits
        else ""
    )
    refused = launchable(path)
    if refused is not None:
        if launchable(folders.local.joinpath(*CHROME_IN_THE_PROGRAMS)) is None:
            return NoInstalledChrome(
                f"Chrome is installed for this user only, under {folders.local}: ELA uses only the "
                f"one in {folders.programs}, which only an administrator writes{asked}"
            )
        return NoInstalledChrome(f"no Chrome at {path}: {refused}{asked}")
    version = version_of(path)
    if version is None:
        return NoInstalledChrome(f"the version of {path} cannot be read{asked}")
    return InstalledChrome(path, version, folders.thirty_two_bits)


def installed_chrome(
    folders: Callable[[], WindowsFolders] | None = None,
) -> InstalledChrome | NoInstalledChrome:
    """The installed Chrome of this Windows machine, or why there is none: asked of the system.

    ``folders`` is **the reader of the folders, a dependency** (M13.11, answer 308 (6)): the
    system's own (:func:`windows_folders`) unless a caller names another. ``SHGetKnownFolderPath``
    resolves the user's local data under ``%USERPROFILE%`` — inside the suite, where every process
    has a home of its own, a folder of the test's (giro 48616003386) —, so the tests of the real
    Chrome name the reader of the machine they declare."""
    reader = windows_folders if folders is None else folders
    try:
        found = reader()
    except OSError as error:
        return NoInstalledChrome(f"the system did not say where the programs are ({error})")
    return looked_up(found, version_of=file_version)


def windows_folders() -> WindowsFolders:
    """The folders the system gives this process, with ``SHGetKnownFolderPath``.

    :raises OSError: when the system answers with an error.
    """
    return WindowsFolders(
        programs=_known_folder(PROGRAM_FILES),
        local=_known_folder(LOCAL_APP_DATA),
        thirty_two_bits=sys.maxsize <= 2**32,
    )


def _known_folder(folder: str) -> Path:
    import ctypes
    from ctypes import wintypes

    class Guid(ctypes.Structure):
        _fields_ = (
            ("Data1", ctypes.c_uint32),
            ("Data2", ctypes.c_uint16),
            ("Data3", ctypes.c_uint16),
            ("Data4", ctypes.c_ubyte * 8),
        )

    known = uuid.UUID(folder)
    guid = Guid(
        known.fields[0], known.fields[1], known.fields[2], (ctypes.c_ubyte * 8)(*known.bytes[8:])
    )
    shell32 = ctypes.WinDLL("shell32")  # type: ignore[attr-defined]
    ole32 = ctypes.WinDLL("ole32")  # type: ignore[attr-defined]
    shell32.SHGetKnownFolderPath.argtypes = (
        ctypes.POINTER(Guid),
        wintypes.DWORD,
        wintypes.HANDLE,
        ctypes.POINTER(ctypes.c_void_p),
    )
    shell32.SHGetKnownFolderPath.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = (ctypes.c_void_p,)
    ole32.CoTaskMemFree.restype = None
    answer = ctypes.c_void_p()
    result = shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(answer))
    try:
        if result != 0 or answer.value is None:
            raise OSError(f"SHGetKnownFolderPath answered {result & 0xFFFFFFFF:#010x}")
        return Path(ctypes.wstring_at(answer.value))
    finally:
        ole32.CoTaskMemFree(answer)


def file_version(path: Path) -> str | None:
    """The version of the file at ``path`` as its fixed block says it — ``a.b.c.d`` —, or ``None``
    when it does not have one that reads."""
    import ctypes
    from ctypes import wintypes

    class Fixed(ctypes.Structure):
        _fields_ = tuple(
            (name, wintypes.DWORD)
            for name in (
                "dwSignature",
                "dwStrucVersion",
                "dwFileVersionMS",
                "dwFileVersionLS",
                "dwProductVersionMS",
                "dwProductVersionLS",
                "dwFileFlagsMask",
                "dwFileFlags",
                "dwFileOS",
                "dwFileType",
                "dwFileSubtype",
                "dwFileDateMS",
                "dwFileDateLS",
            )
        )

    library = ctypes.WinDLL("version")  # type: ignore[attr-defined]
    library.GetFileVersionInfoSizeW.argtypes = (wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD))
    library.GetFileVersionInfoSizeW.restype = wintypes.DWORD
    library.GetFileVersionInfoW.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
    )
    library.GetFileVersionInfoW.restype = wintypes.BOOL
    library.VerQueryValueW.argtypes = (
        ctypes.c_void_p,
        wintypes.LPCWSTR,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(wintypes.UINT),
    )
    library.VerQueryValueW.restype = wintypes.BOOL
    size = library.GetFileVersionInfoSizeW(str(path), None)
    if not size:
        return None
    block = ctypes.create_string_buffer(size)
    if not library.GetFileVersionInfoW(str(path), 0, size, block):
        return None
    fixed = ctypes.c_void_p()
    length = wintypes.UINT()
    if not library.VerQueryValueW(block, "\\", ctypes.byref(fixed), ctypes.byref(length)):
        return None
    if length.value < ctypes.sizeof(Fixed) or not fixed.value:
        return None
    info = ctypes.cast(fixed, ctypes.POINTER(Fixed)).contents
    if info.dwSignature != FIXED_SIGNATURE:
        return None
    high, low = info.dwFileVersionMS, info.dwFileVersionLS
    return f"{high >> 16}.{high & 0xFFFF}.{low >> 16}.{low & 0xFFFF}"
