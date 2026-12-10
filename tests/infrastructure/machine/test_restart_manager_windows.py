"""Who holds a file, as the Restart Manager of Windows says it (M13.11, S2, 4; ADR 0079).

On the job of Windows of the CI: a child of the test keeps a file open, and the Restart Manager
names it — its number; once the child let go, nobody. The order of events: the child says «open»
on its output before the test asks.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from ela.infrastructure.machine.holders import RestartManager
from tests import machines

pytestmark = machines.needs(machines.WINDOWS, why="the Restart Manager is Windows's")

KEEPER = """
import sys
handle = open(sys.argv[1], "w")
print("open", flush=True)
sys.stdin.read()
handle.close()
print("closed", flush=True)
"""


def test_a_file_kept_open_by_a_child_names_the_child_and_then_nobody(tmp_path: Path) -> None:
    held = tmp_path / "lockfile"
    # The base interpreter: in a venv of Windows ``sys.executable`` is a launcher, and the process
    # that keeps the file would be its child, not the one the test knows (giro 48616003386).
    child = subprocess.Popen(
        [getattr(sys, "_base_executable", sys.executable), "-c", KEEPER, str(held)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout is not None and child.stdin is not None
        assert child.stdout.readline().strip() == "open"

        assert child.pid in {pid for pid, _ in RestartManager().holders(held)}

        child.stdin.close()
        assert child.stdout.readline().strip() == "closed"
        child.wait(30)
        assert RestartManager().holders(held) == ()
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(30)
