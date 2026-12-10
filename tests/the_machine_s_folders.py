r"""The folders of the Windows machine the suite runs on, **as the user has them** (M13.11, answer
308 (6); the giro 48616003386).

Inside the suite every process has a home of its own (``tests/script_fences.py``): ``USERPROFILE``
is a folder of the test's, and ``SHGetKnownFolderPath(FOLDERID_LocalAppData)`` resolves the user's
local data under it — a folder that does not exist, or exists only when a test before made it: the
answer was ``0x80070003`` and ``0x80070002`` by the worker, and ``0`` outside the suite. **The tests
of the real Chrome declare the machine and name this reader**: the folder of the programs asked of
the system — the home does not move it — and the local data from ``LOCALAPPDATA``, which the fence
leaves as the runner set it. The system's own reader is proved where its condition is built:
``tests/infrastructure/machine/test_chrome.py``, with ``USERPROFILE`` put back.
***Corrected 2026-12-10*** (answer 321, the giro 48644119856): the user's profile was asked of
``FOLDERID_Profile``, said here to be «from the registry — the home does not move it»; it is not —
inside the fence it answered the fence's home, and the test put back the fence's home. **The
profile is read from** ``LOCALAPPDATA``, which the fence leaves as the runner set it: two folders
above it, ``<profile>\AppData\Local``.

**And the folder of ELA's profile as a PC of a normal user makes it** (answer 321): on the runner
the suite runs elevated, and a folder an elevated process makes belongs to the administrators — the
node refuses it, rightly. :func:`a_folder_of_the_user` builds the PC's condition: the folder made by
``mkdir(0o700)``, the user of the process its owner.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from ela.infrastructure.machine.chrome import PROGRAM_FILES, WindowsFolders, _known_folder
from ela.infrastructure.machine.profile_folder import SystemLook, descriptor_of


def the_user_s_folders() -> WindowsFolders:
    """The folders of the user who runs the suite, before the fence moved the home."""
    return WindowsFolders(
        programs=_known_folder(PROGRAM_FILES),
        local=Path(os.environ["LOCALAPPDATA"]),
        thirty_two_bits=sys.maxsize <= 2**32,
    )


def the_user_s_profile() -> Path:
    """The user's own profile, two folders above ``LOCALAPPDATA``, which the fence does not move."""
    local = Path(os.environ["LOCALAPPDATA"])
    assert local.parts[-2:] == ("AppData", "Local"), local
    return local.parents[1]


def the_user_s_home(monkeypatch: Any) -> None:
    """**The home of the PC, built**, for a test that launches the real Chrome (the giro
    48660817584): under the fence ``USERPROFILE`` is the test's home, with no ``AppData\\Local``,
    and the installed Chrome, which resolves its own default folder of data from it, refuses the
    folder Playwright gives it — «DevTools remote debugging requires a non-default data
    directory» — and closes. On the PC ``USERPROFILE`` is the user's; ``Path.home()``, which the
    closed environment hands the browser, reads it on Windows."""
    monkeypatch.setenv("USERPROFILE", str(the_user_s_profile()))


def a_folder_of_the_user(folder: Path) -> Path:
    """``folder`` as the node makes it on a PC of a normal user: ``mkdir(0o700)`` — the protected
    DACL of the three — and **the user of this process its owner**. Only when ``mkdir`` gave it
    another owner, the owner is set, **and then the DACL the node makes, again**: ***corrected on
    2026-12-11*** (the giro 48671698434), a change of owner rewrites an explicit entry of OWNER
    RIGHTS — read on the runner as ``(A;IO;FA;;;OW)`` —, so the DACL is written after the owner, in
    a call of its own. Checked after, so the precondition is a fact and not a hope."""
    import ctypes
    from ctypes import wintypes

    from ela.infrastructure.machine.profile_folder import MADE

    folder.mkdir(mode=0o700, parents=True)
    look = SystemLook()
    user = look.user()
    if descriptor_of(look.descriptor(folder)).owner != user:
        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
        advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_void_p,
        ]
        for name in ("GetSecurityDescriptorOwner", "GetSecurityDescriptorDacl"):
            getattr(advapi32, name).restype = wintypes.BOOL
        advapi32.GetSecurityDescriptorOwner.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(wintypes.BOOL),
        ]
        advapi32.GetSecurityDescriptorDacl.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(wintypes.BOOL),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(wintypes.BOOL),
        ]
        advapi32.SetNamedSecurityInfoW.restype = wintypes.DWORD
        advapi32.SetNamedSecurityInfoW.argtypes = [
            wintypes.LPWSTR,
            ctypes.c_int,
            wintypes.DWORD,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
        ]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        made = f"O:{user}D:P" + "".join(sorted(MADE))
        descriptor = ctypes.c_void_p()
        if not advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            made, 1, ctypes.byref(descriptor), None
        ):
            raise OSError(ctypes.get_last_error(), "ConvertStringSecurityDescriptor")  # type: ignore[attr-defined]
        try:
            owner, dacl = ctypes.c_void_p(), ctypes.c_void_p()
            present, defaulted = wintypes.BOOL(), wintypes.BOOL()
            advapi32.GetSecurityDescriptorOwner(
                descriptor, ctypes.byref(owner), ctypes.byref(defaulted)
            )
            advapi32.GetSecurityDescriptorDacl(
                descriptor, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted)
            )
            protected_dacl = 0x80000000
            for information, given_owner, given_dacl in (
                (SystemLook.OWNER_INFORMATION, owner, None),
                (SystemLook.DACL_INFORMATION | protected_dacl, None, dacl),
            ):
                said = advapi32.SetNamedSecurityInfoW(
                    str(folder),
                    SystemLook.SE_FILE_OBJECT,
                    information,
                    given_owner,
                    None,
                    given_dacl,
                    None,
                )
                if said:
                    raise OSError(said, "SetNamedSecurityInfoW")
        finally:
            kernel32.LocalFree(descriptor)
    read = descriptor_of(look.descriptor(folder))
    assert read.owner == user and set(read.entries) == MADE and read.flags == "P", read
    return folder
