"""What the tests of the fences share."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def tools(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder of the stand-in, one for every worker of the run."""
    base = tmp_path_factory.getbasetemp().resolve()
    of_the_run = base.parent if "PYTEST_XDIST_WORKER" in os.environ else base
    folder = of_the_run / "tools-of-the-fences"
    folder.mkdir(exist_ok=True)
    return folder
