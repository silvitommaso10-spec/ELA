"""**A listener of another process**, for the tests of the fences (M13.17b; moved here by M7.1b,
whose test of a test without a script lives in ``tests/security/``).

A child of this interpreter binds ``127.0.0.1`` on a free port and listens; **before saying its
port it reaches its own listener** — the precondition said, not assumed (answer 24 of M7.1b): a
connection the test sees refused is the fence's refusal, never a listener that was not there.
Whatever connects after leaves the mark, and is closed at once: a provider and the real ELA are
other processes too.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

LISTENER = """
import pathlib, socket, sys
mark = pathlib.Path(sys.argv[1])
listening = socket.socket()
listening.bind(("127.0.0.1", 0))
listening.listen()
port = listening.getsockname()[1]
own = socket.create_connection(("127.0.0.1", port), timeout=10)
reached, _ = listening.accept()
reached.close()
own.close()
print(port, "reached-by-itself", flush=True)
while True:
    connection, _ = listening.accept()
    mark.write_text("arrived", encoding="utf-8")
    connection.close()
"""
"""A listener of another process: it reaches itself first, then whatever connects leaves the mark
and is closed at once."""

REACH = """
import socket, sys
with socket.create_connection(("127.0.0.1", int(sys.argv[1])), timeout=10) as one:
    while one.recv(1):
        pass
"""
"""Another process that reaches the listener, and waits for it to close: when it returns, the mark
is written."""


@pytest.fixture(scope="module", name="a_listener_of_another_process")
def the_listener_of_another_process(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[tuple[int, Path]]:
    """``(port, mark)`` — the fixture ``a_listener_of_another_process``: a module that imports this
    function has it by that name."""
    mark = tmp_path_factory.mktemp("listener") / "arrived"
    child = subprocess.Popen(  # noqa: S603 — this interpreter, and the listener above
        [sys.executable, "-c", LISTENER, str(mark)], stdout=subprocess.PIPE, text=True
    )
    try:
        assert child.stdout is not None
        port, said = child.stdout.readline().split()
        assert said == "reached-by-itself", "the listener of the child did not reach itself"
        yield int(port), mark
    finally:
        child.kill()
        child.wait()


def reached_by_another_process(port: int) -> None:
    """Another process connects to the listener and waits for it to close the connection."""
    subprocess.run(  # noqa: S603 — this interpreter, and REACH above
        [sys.executable, "-c", REACH, str(port)], check=True, timeout=30
    )
