"""The folder of ELA's profile on a Windows node, looked at before every launch (M13.11, S2, 2–3;
ADR 0079).

On a Mac the folder is held to ``0700``, a user and no link (:class:`~.account.AccountChrome`). On
Windows ``st_mode`` says ``0o777`` and ``st_uid`` nothing, and a junction is not a link for
``S_ISLNK``: the folder is looked at **in the forms Windows has**. Refused, each with its sentence:

* **inside the data folder of Chrome**, ``%LOCALAPPDATA%\\Google\\Chrome``, or holding it — there
  is the profile of whoever uses the PC (267 (b));
* **under a folder OneDrive syncs** — the sessions would leave the PC;
* **a reparse point**, the folder or its ``Default`` — a junction toward another profile would have
  ELA write there;
* **on a volume of the network** — a UNC path, a mapped drive, a ``subst`` —, where the DACL is not
  the local one and the Restart Manager does not see who holds it from another machine;
* **a DACL that is not the one** ``mkdir(0o700)`` **makes** — protected, the three entries of
  ``OW``, ``SY`` and ``BA`` with full rights for the folder and what it holds, none inherited
  (measured on the PC in A4 (iv), A:106) —, **or an owner that is not the user of this process**.

The paths are looked at **final**: junctions above the folder, short names and cases resolved by the
system. Nothing here decides a launch: :func:`refusal` says why not, or ``None``.
"""

from __future__ import annotations

import ntpath
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

if TYPE_CHECKING:
    from ela.infrastructure.machine.chrome import WindowsFolders

__all__ = [
    "ADMINISTRATORS",
    "ELEVATED",
    "MADE",
    "Descriptor",
    "FolderLook",
    "SystemLook",
    "descriptor_of",
    "kept_as_made",
    "onedrive_roots",
    "refusal",
]

MADE: Final = frozenset({"(A;OICI;FA;;;OW)", "(A;OICI;FA;;;SY)", "(A;OICI;FA;;;BA)"})
"""The entries of the DACL ``mkdir(0o700)`` makes on Windows since Python 3.12.4, read on the PC
(A4 (iv), A:106): full rights, inherited by what the folder holds, for the owner, the system and
the administrators."""
PROTECTED: Final = "P"
ONEDRIVE: Final = ("OneDrive", "OneDriveCommercial", "OneDriveConsumer")
"""The variables of the system that name a folder OneDrive syncs."""
CHROME_DATA: Final = ("Google", "Chrome")
"""Below ``%LOCALAPPDATA%``: the data folder of the installed Chrome, where its own profiles are."""
DEFAULT: Final = "Default"
_ENTRY: Final = re.compile(r"\([^)]*\)")
_OWNER: Final = re.compile(r"O:(.+?)(?=[DGS]:|$)")


@dataclass(frozen=True, slots=True)
class Descriptor:
    """A security descriptor, as SDDL says it: the owner, the flags of the DACL and its entries."""

    owner: str
    flags: str
    entries: tuple[str, ...]


def descriptor_of(sddl: str) -> Descriptor:
    """The owner and the DACL of ``sddl`` — ``O:`` and ``D:``; a group or a SACL is not read."""
    owner = _OWNER.search(sddl)
    body = sddl.partition("D:")[2]
    body = re.split(r"[GS]:", body, maxsplit=1)[0]
    flags = body.partition("(")[0]
    return Descriptor(
        owner=owner.group(1) if owner is not None else "",
        flags=flags,
        entries=tuple(_ENTRY.findall(body)),
    )


ADMINISTRATORS: Final = "S-1-5-32-544"
"""The group of the administrators, by its SID — the owner a process **that runs elevated** may give
a folder it makes (M13.11, answer 321). By its SID: the owner is read by its SID, never by the
letters SDDL gives some accounts (:meth:`SystemLook.descriptor`)."""
ELEVATED: Final = (
    "it belongs to the administrators, because this node runs elevated: start ela node from a "
    "window of a normal user, not from one opened as an administrator"
)
"""The refusal of a folder of the administrators **on a node that runs elevated** (answer 321):
«another user» would be false to the letter — it is this node's, made with the token of an
administrator. The refusal stays, and says the case and what to do."""


def kept_as_made(sddl: str, user: str, *, elevated: bool = False) -> str | None:
    """Why the descriptor ``sddl`` is not the one ELA made for ``user`` — or ``None``.

    **Exactly**: the DACL protected and nothing else among its flags, its entries the three of
    :data:`MADE` as a set and each once — an entry inherited carries ``ID`` among its flags, and is
    not one of them —, and the owner ``user``, the SID of the process's ``TokenUser``. **A folder
    of the administrators on a node that runs elevated** (``elevated``) is refused with
    :data:`ELEVATED`, which says the case (answer 321).
    """
    found = descriptor_of(sddl)
    if found.flags != PROTECTED:
        return "its permissions are not protected from what is above it"
    if len(found.entries) != len(MADE) or set(found.entries) != MADE:
        return "its permissions are not the ones ELA makes: you, the system and the administrators"
    if found.owner != user:
        if elevated and found.owner == ADMINISTRATORS:
            return ELEVATED
        return "it belongs to another user"
    return None


class FolderLook(Protocol):
    """What the system says of a folder, the seams of :func:`refusal`."""

    def final(self, path: Path) -> Path:
        """``path`` as the system resolves it: junctions, short names, cases."""

    def reparse(self, path: Path) -> bool:
        """Whether ``path`` itself is a reparse point — a junction, a link."""

    def remote(self, path: Path) -> bool:
        """Whether ``path`` is on a volume of the network: UNC, a mapped drive, a ``subst``."""

    def descriptor(self, path: Path) -> str:
        """The owner and the DACL of ``path``, in SDDL — the owner by its SID, never by an alias."""

    def user(self) -> str:
        """The SID of the user of this process, from its token."""

    def elevated(self) -> bool:
        """Whether this process runs elevated — an administrator's token, ``TokenElevation``."""

    def chrome_data(self) -> Path | None:
        """The data folder of the installed Chrome, from ``FOLDERID_LocalAppData``."""

    def onedrive(self) -> tuple[Path, ...]:
        """The folders OneDrive syncs, as the system's variables name them."""


def onedrive_roots(environment: Mapping[str, str]) -> tuple[Path, ...]:
    """The folders of :data:`ONEDRIVE` in ``environment``, in any spelling of their names."""
    wanted = {name.upper() for name in ONEDRIVE}
    return tuple(
        Path(value) for name, value in environment.items() if name.upper() in wanted and value
    )


def refusal(profile: Path, look: FolderLook) -> str | None:
    """Why the folder ``profile`` — which exists, as a folder — is not fit to hold the sessions on
    Windows; or ``None``. The order is the order of the cheapest look first, and every look is on
    the final path."""
    if look.remote(profile):
        return "it is on a volume of the network: ELA keeps your sessions on a disk of this PC"
    if look.reparse(profile):
        return "it is a junction or a link"
    final = look.final(profile)
    if look.remote(final):
        return "it is on a volume of the network: ELA keeps your sessions on a disk of this PC"
    chrome = look.chrome_data()
    if chrome is not None:
        data = look.final(chrome)
        if _inside(final, data) or _inside(data, final):
            return (
                "it is inside the data folder of Chrome, or holds it: there are the profiles of "
                "Chrome itself, and ELA keeps its own apart"
            )
    for root in look.onedrive():
        if _inside(final, look.final(root)):
            return "it is under a folder OneDrive syncs: your sessions would leave this PC"
    default = profile / DEFAULT
    if default.exists() and look.reparse(default):
        return f"`{DEFAULT}`, inside it, is a junction or a link"
    return kept_as_made(look.descriptor(profile), look.user(), elevated=look.elevated())


def _inside(path: Path, folder: Path) -> bool:
    """Whether ``path`` is ``folder`` or below it, the case of the letters aside: Windows."""
    return _folded(path) == _folded(folder) or _folded(path).startswith(_folded(folder) + "\\")


def _folded(path: Path) -> str:
    return ntpath.normcase(str(path)).rstrip("\\/").replace("/", "\\")


class SystemLook:
    """:class:`FolderLook` as Windows answers it, with ``ctypes``, in the node's own process — no
    child at a launch. Held by the tests of the job of Windows."""

    DRIVE_REMOTE: Final = 4
    OWNER_INFORMATION: Final = 0x00000001
    DACL_INFORMATION: Final = 0x00000004
    SE_FILE_OBJECT: Final = 1
    TOKEN_QUERY: Final = 0x0008
    TOKEN_USER: Final = 1
    TOKEN_ELEVATION: Final = 20
    REPARSE_POINT: Final = 0x400

    def __init__(
        self,
        environment: Mapping[str, str] | None = None,
        folders: Callable[[], WindowsFolders] | None = None,
    ) -> None:
        self._environment = dict(os.environ if environment is None else environment)
        self._folders = folders
        """The reader of the folders, a dependency (answer 308 (6)): the system's own unless a
        caller names another — the tests of the machine name the reader of the machine."""

    def final(self, path: Path) -> Path:
        return Path(os.path.realpath(path))

    def reparse(self, path: Path) -> bool:
        try:
            seen = os.lstat(path)
        except OSError:
            return False
        return bool(getattr(seen, "st_file_attributes", 0) & self.REPARSE_POINT)

    def remote(self, path: Path) -> bool:
        text = str(path)
        if text.startswith("\\\\"):
            return True
        drive = ntpath.splitdrive(text)[0]
        if len(drive) != 2 or drive[1] != ":":
            return False
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        if int(kernel32.GetDriveTypeW(f"{drive}\\")) == self.DRIVE_REMOTE:
            return True
        target = ctypes.create_unicode_buffer(1024)
        if kernel32.QueryDosDeviceW(drive, target, len(target)):
            # A drive made by ``subst`` names a path, ``\\??\\C:\\…``: not a volume of its own.
            return str(target.value).startswith("\\??\\")
        return False

    def descriptor(self, path: Path) -> str:
        import ctypes
        from ctypes import wintypes

        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        advapi32.GetNamedSecurityInfoW.restype = wintypes.DWORD
        advapi32.GetNamedSecurityInfoW.argtypes = [
            wintypes.LPCWSTR,
            ctypes.c_int,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        _signed(advapi32, kernel32)
        wanted = self.OWNER_INFORMATION | self.DACL_INFORMATION
        owner, dacl, descriptor = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        said = advapi32.GetNamedSecurityInfoW(
            str(path),
            self.SE_FILE_OBJECT,
            wanted,
            ctypes.byref(owner),
            None,
            ctypes.byref(dacl),
            None,
            ctypes.byref(descriptor),
        )
        if said:
            raise OSError(said, "GetNamedSecurityInfoW")
        try:
            # **The owner by its SID, never by an alias** (M13.11, the giro 48660817584): SDDL
            # names some accounts with two letters — the built-in Administrator, RID 500, is
            # ``LA`` — and the user of the process, read from its token, is a SID: compared as
            # strings, the folder of that user was «another user's». The DACL keeps its letters:
            # :data:`MADE` is written in them.
            owned = wintypes.LPWSTR()
            if not advapi32.ConvertSidToStringSidW(owner, ctypes.byref(owned)):
                raise OSError(ctypes.get_last_error(), "ConvertSidToStringSidW")  # type: ignore[attr-defined]
            try:
                said_owner = str(owned.value)
            finally:
                kernel32.LocalFree(ctypes.cast(owned, ctypes.c_void_p))
            text = wintypes.LPWSTR()
            if not advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW(
                descriptor, 1, self.DACL_INFORMATION, ctypes.byref(text), None
            ):
                raise OSError(ctypes.get_last_error(), "ConvertSecurityDescriptorToString")  # type: ignore[attr-defined]
            try:
                return f"O:{said_owner}{text.value}"
            finally:
                kernel32.LocalFree(ctypes.cast(text, ctypes.c_void_p))
        finally:
            kernel32.LocalFree(descriptor)

    def user(self) -> str:
        import ctypes
        from ctypes import wintypes

        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        _signed(advapi32, kernel32)
        token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(
            kernel32.GetCurrentProcess(), self.TOKEN_QUERY, ctypes.byref(token)
        ):
            raise OSError(ctypes.get_last_error(), "OpenProcessToken")  # type: ignore[attr-defined]
        try:
            needed = wintypes.DWORD()
            advapi32.GetTokenInformation(token, self.TOKEN_USER, None, 0, ctypes.byref(needed))
            buffer = ctypes.create_string_buffer(max(needed.value, 64))
            if not advapi32.GetTokenInformation(
                token, self.TOKEN_USER, buffer, len(buffer), ctypes.byref(needed)
            ):
                raise OSError(ctypes.get_last_error(), "GetTokenInformation")  # type: ignore[attr-defined]
            sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
            text = wintypes.LPWSTR()
            if not advapi32.ConvertSidToStringSidW(sid, ctypes.byref(text)):
                raise OSError(ctypes.get_last_error(), "ConvertSidToStringSidW")  # type: ignore[attr-defined]
            try:
                return str(text.value)
            finally:
                kernel32.LocalFree(ctypes.cast(text, ctypes.c_void_p))
        finally:
            kernel32.CloseHandle(token)

    def elevated(self) -> bool:
        import ctypes
        from ctypes import wintypes

        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        _signed(advapi32, kernel32)
        token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(
            kernel32.GetCurrentProcess(), self.TOKEN_QUERY, ctypes.byref(token)
        ):
            raise OSError(ctypes.get_last_error(), "OpenProcessToken")  # type: ignore[attr-defined]
        try:
            # A buffer, as for ``TokenUser``: a ``TOKEN_ELEVATION`` is one ``DWORD``.
            buffer = ctypes.create_string_buffer(4)
            needed = wintypes.DWORD()
            if not advapi32.GetTokenInformation(
                token, self.TOKEN_ELEVATION, buffer, len(buffer), ctypes.byref(needed)
            ):
                raise OSError(ctypes.get_last_error(), "GetTokenInformation")  # type: ignore[attr-defined]
            return int.from_bytes(buffer.raw[:4], "little") != 0
        finally:
            kernel32.CloseHandle(token)

    def chrome_data(self) -> Path | None:
        from ela.infrastructure.machine.chrome import windows_folders

        reader = windows_folders if self._folders is None else self._folders
        return reader().local.joinpath(*CHROME_DATA)

    def onedrive(self) -> tuple[Path, ...]:
        return onedrive_roots(self._environment)


def _signed(advapi32: object, kernel32: object) -> None:
    """The signatures of the calls :class:`SystemLook` makes, declared whole — **a handle is a
    pointer**: with no ``argtypes`` ``ctypes`` passes it as an ``int``, and the pseudo-handle of
    the process, ``-1`` as a pointer, does not fit one (the job of Windows, giro 48599713444)."""
    import ctypes
    from ctypes import wintypes

    handle, dword, boolean = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
    for library, name, restype, argtypes in (
        (kernel32, "GetCurrentProcess", handle, []),
        (kernel32, "CloseHandle", boolean, [handle]),
        (kernel32, "LocalFree", ctypes.c_void_p, [ctypes.c_void_p]),
        (advapi32, "OpenProcessToken", boolean, [handle, dword, ctypes.POINTER(handle)]),
        (
            advapi32,
            "GetTokenInformation",
            boolean,
            [handle, ctypes.c_int, ctypes.c_void_p, dword, ctypes.POINTER(dword)],
        ),
        (
            advapi32,
            "ConvertSidToStringSidW",
            boolean,
            [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)],
        ),
        (
            advapi32,
            "ConvertSecurityDescriptorToStringSecurityDescriptorW",
            boolean,
            [ctypes.c_void_p, dword, dword, ctypes.POINTER(wintypes.LPWSTR), ctypes.c_void_p],
        ),
    ):
        function = getattr(library, name)
        function.restype = restype
        function.argtypes = argtypes
