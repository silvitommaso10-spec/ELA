"""What the tests of the fences share."""

from __future__ import annotations

import os
import socket
from collections.abc import Iterator
from pathlib import Path
from typing import Final

import pytest

from ela.infrastructure.machine.fences import trial

PORTS: Final = trial.PORTS
BESIDE: Final = 300
"""How far from a trial port is the one that says a test has it: nobody listens there."""


@pytest.fixture(scope="session")
def tools(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder of the stand-in, one for every worker of the run."""
    base = tmp_path_factory.getbasetemp().resolve()
    of_the_run = base.parent if "PYTEST_XDIST_WORKER" in os.environ else base
    folder = of_the_run / "tools-of-the-fences"
    folder.mkdir(exist_ok=True)
    return folder


@pytest.fixture(autouse=True)
def a_port_of_its_own(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The trial port of a test is of nobody else's until the test is over, **in any other run of
    the suite on this Mac too**. ELA looks whether a port is free and then starts the server, and
    between the two another program may sit there: two projects at once rarely ask for the same of a
    hundred, but the suite starts many servers together, and on 2026-12-28 two of them did. Here
    the kernel holds the port beside for whoever came first, and lets it go with the process."""
    held: list[socket.socket] = []
    looked = trial.free_port

    def its_own() -> int | None:
        for _ in range(10 * len(PORTS)):
            port = looked()
            if port not in PORTS:  # none is free, or the test has its own ones
                return port
            taken = socket.socket()
            try:
                taken.bind(("127.0.0.1", port + BESIDE))
            except OSError:
                taken.close()
                continue
            held.append(taken)
            return port
        return None

    monkeypatch.setattr(trial, "free_port", its_own)
    yield
    for one in held:
        one.close()
