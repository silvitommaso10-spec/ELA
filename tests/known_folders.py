"""What Windows says of its known folders, to this process — **an instrument, not a defence**
(M13.11, answer 308 of the review; the red of giro 48599713444).

Inside the suite of Windows ``SHGetKnownFolderPath`` answered ``0x80070002`` for the folder of the
programs and for the user's local data, where at ``538b79f`` it had answered. This reads, for
``ProgramFiles``, ``ProgramFilesX86``, ``LocalAppData``, ``RoamingAppData`` and ``Profile``, what it
answers with the flags of today (``0``) and with ``KF_FLAG_DONT_VERIFY``, and whether the folder it
names exists; the **names** of every variable of the environment, and the values of the few that
name a folder; the version of the image of the runner. **It never fails**: every reading that
cannot be had is written as such. Run as a program — a step of the job of Windows before pytest,
``python -I tests/known_folders.py`` — and from the suite (``tests/known_folders_probe.py``). It
imports nothing of ELA's, and it goes when the cause is found, like the sampler of M9.5b.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

FOLDERS = {
    "ProgramFiles": "905e63b6-c1bf-494e-b29c-65b732d3d21a",
    "ProgramFilesX86": "7c5a40ef-a0fb-4bfc-874a-c0f2e0b9fa8e",
    "LocalAppData": "f1b32785-6fba-4fcf-9d55-7b8e7f157091",
    "RoamingAppData": "3eb685db-65f9-4cf6-a03a-e3ef65729f3d",
    "Profile": "5e6c858f-0e22-4760-9afe-ea3317b67173",
}
DONT_VERIFY = 0x00004000
VALUES = (
    "USERPROFILE",
    "LOCALAPPDATA",
    "APPDATA",
    "ProgramFiles",
    "ProgramFiles(x86)",
    "ProgramW6432",
    "SystemDrive",
    "SystemRoot",
    "HOME",
    "ImageOS",
    "ImageVersion",
)


def known(folder: str, flags: int) -> str:
    """``hresult path exists`` for one known folder, or why it could not be asked."""
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class Guid(ctypes.Structure):
            _fields_ = (
                ("Data1", ctypes.c_uint32),
                ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16),
                ("Data4", ctypes.c_ubyte * 8),
            )

        parsed = uuid.UUID(folder)
        guid = Guid(
            parsed.fields[0],
            parsed.fields[1],
            parsed.fields[2],
            (ctypes.c_ubyte * 8)(*parsed.bytes[8:]),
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
        result = shell32.SHGetKnownFolderPath(ctypes.byref(guid), flags, None, ctypes.byref(answer))
        try:
            path = ctypes.wstring_at(answer.value) if answer.value else ""
        finally:
            ole32.CoTaskMemFree(answer)
        exists = Path(path).is_dir() if path else False
        return f"{result & 0xFFFFFFFF:#010x} {path!r} exists={exists}"
    except Exception as error:  # noqa: BLE001 — an instrument says what it could not read
        return f"not asked: {type(error).__name__}: {error}"


def readings(where: str) -> list[str]:
    """Every line of one reading, each beginning with ``where``."""
    lines = [f"{where} pid={os.getpid()} cwd={os.getcwd()!r} python={sys.version.split()[0]}"]
    for name, folder in FOLDERS.items():
        lines.append(f"{where} {name} flags=0: {known(folder, 0)}")
        lines.append(f"{where} {name} flags=DONT_VERIFY: {known(folder, DONT_VERIFY)}")
    upper = {key.upper(): value for key, value in os.environ.items()}
    for name in VALUES:
        lines.append(f"{where} ${name} = {upper.get(name.upper())!r}")
    lines.append(f"{where} names: {' '.join(sorted(os.environ, key=str.upper))}")
    return lines


if __name__ == "__main__":
    for line in readings("[outside the suite]"):
        print(line)
    sys.exit(0)
