"""The bytes of ``fs.*`` on a real NTFS, and the root of a node that is a junction (M13.3).

Found by the rereading of the implementation, before the manual test: on Windows ``os.open``
without ``O_BINARY`` opens a file in **text mode**, and a read turns ``\\r\\n`` into ``\\n`` and
stops at the first ``0x1A``. The tool and its verifier would share the translation, and the node's
verifier would agree with the tool on bytes the disk does not hold — the false positive of ADR 0038
§14, on the machine M13.3 sends ``fs.*`` to. Red on the Windows job before the repair (run
36162668652): the read, the verifier and the junction root; the write was already right, and its
test stays as the guard of the flag it carries. Declared with its
``skipif`` (ADR 0031 §6) and named on the Windows job's line (form J): a Mac cannot build it.

It imports nothing of ``tests/tools/test_verifiers.py``: that module read ``os.geteuid`` while it
was collected, until M14.1 measured the precondition instead, and Windows has none — the first run
of this file died there, before any test ran.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from ela.composition.settings import refuse_the_root
from ela.domain import ExecutionStatus
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeStop
from ela.tools import FS_CONTENT_MATCHES, FS_WRITE, FsReadTool, FsWriteTool, FsWriteVerifier
from ela.tools.fs import HARD_LINK
from tests import machines
from tests.domain.examples import EXECUTION_RESULT
from tests.results import why_not
from tests.tools.support import allowed

pytestmark = machines.needs(machines.WINDOWS, why="NTFS is Windows's")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "files" / "ELA").mkdir(parents=True)
    return tmp_path / "files"


async def test_a_write_puts_on_the_disk_exactly_the_bytes_of_the_body(root: Path) -> None:
    tool = FsWriteTool(root, FakeClock(), FakeIdGenerator(), protected={})

    result = await tool.execute(
        allowed(FS_WRITE), {"path": "ELA/a.md", "body": "a\nb\n", "overwrite": False}, FakeStop()
    )

    assert result.status is ExecutionStatus.SUCCEEDED
    assert (root / "ELA" / "a.md").read_bytes() == b"a\nb\n"


async def test_a_file_with_two_names_on_ntfs_is_not_overwritten(root: Path) -> None:
    """M13.14 (ADR 0068; answer 31 of the review of its SPEC): a hard link on NTFS — what
    ``os.link`` makes there — is counted by ``os.lstat``, and the node's ``fs.write`` refuses to
    overwrite a file with more than one name, ``path.hard_link``, leaving both names as they were.
    The count is asserted first: the refusal rests on what Windows reports."""
    first = root / "ELA" / "uno.md"
    first.write_bytes(b"prima")
    os.link(first, root / "ELA" / "due.md")
    tool = FsWriteTool(root, FakeClock(), FakeIdGenerator(), protected={})

    names = os.lstat(first).st_nlink
    result = await tool.execute(
        allowed(FS_WRITE), {"path": "ELA/uno.md", "body": "dopo", "overwrite": True}, FakeStop()
    )

    assert names == 2, f"Windows reports {names} names for a file with two"
    assert result.error is not None and result.error.code == HARD_LINK
    assert first.read_bytes() == (root / "ELA" / "due.md").read_bytes() == b"prima"


async def test_a_read_returns_exactly_the_bytes_on_the_disk(root: Path) -> None:
    (root / "ELA" / "b.md").write_bytes(b"a\r\nb\x1ac")
    tool = FsReadTool(root, FakeClock(), FakeIdGenerator(), protected={})

    result = await tool.execute(allowed(tool.capability_id), {"path": "ELA/b.md"}, FakeStop())

    assert result.status is ExecutionStatus.SUCCEEDED, why_not(result)
    assert result.output["content"] == "a\r\nb\x1ac"


async def test_the_verifier_sees_a_carriage_return_the_body_does_not_have(root: Path) -> None:
    (root / "ELA" / "c.md").write_bytes(b"a\r\nb\r\n")

    failures = await FsWriteVerifier(root, protected={}).verify(
        (FS_CONTENT_MATCHES,),
        {"path": "ELA/c.md", "body": "a\nb\n", "overwrite": True},
        EXECUTION_RESULT.model_copy(
            update={
                "capability_id": FS_WRITE,
                "status": ExecutionStatus.SUCCEEDED,
                "error": None,
                "output": {},
            }
        ),
    )

    assert [failure.code for failure in failures] == ["fs.content_mismatch"]


def test_a_root_that_is_a_junction_stops_the_node_like_a_symbolic_link(tmp_path: Path) -> None:
    (tmp_path / "real").mkdir()
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(tmp_path / "alias"), str(tmp_path / "real")],
        check=True,
        capture_output=True,
    )

    with pytest.raises(ValueError, match="link"):
        refuse_the_root(tmp_path / "alias", {}, home=tmp_path)
