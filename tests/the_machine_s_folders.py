"""The folders of the Windows machine the suite runs on, **as the user has them** (M13.11, answer
308 (6); the giro 48616003386).

Inside the suite every process has a home of its own (``tests/script_fences.py``): ``USERPROFILE``
is a folder of the test's, and ``SHGetKnownFolderPath(FOLDERID_LocalAppData)`` resolves the user's
local data under it — a folder that does not exist, or exists only when a test before made it: the
answer was ``0x80070003`` and ``0x80070002`` by the worker, and ``0`` outside the suite. **The tests
of the real Chrome declare the machine and name this reader**: the folder of the programs asked of
the system — the home does not move it — and the local data from ``LOCALAPPDATA``, which the fence
leaves as the runner set it. The system's own reader is proved where its condition is built:
``tests/infrastructure/machine/test_chrome.py``, with ``USERPROFILE`` put back.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from ela.infrastructure.machine.chrome import PROGRAM_FILES, WindowsFolders, _known_folder

PROFILE = "5e6c858f-0e22-4760-9afe-ea3317b67173"
"""``FOLDERID_Profile``: the user's own profile, from the registry — the home does not move it."""


def the_user_s_folders() -> WindowsFolders:
    """The folders of the user who runs the suite, before the fence moved the home."""
    return WindowsFolders(
        programs=_known_folder(PROGRAM_FILES),
        local=Path(os.environ["LOCALAPPDATA"]),
        thirty_two_bits=sys.maxsize <= 2**32,
    )


def the_user_s_profile() -> Path:
    """The user's own profile, as the registry names it."""
    return _known_folder(PROFILE)
