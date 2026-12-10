"""Coming up as a node: the identity first, then the cycle (M12.3 dec. C, dec. B).

The order is the decision. The enrollment answer is the one time ELA ever says a node's secret, so
it is written down **before** anything else happens: a secret received and not stored is a row
nobody can revoke, because nobody can name it.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
from pathlib import Path

import pytest

from ela.composition.node import NO_BROWSER, NodeBrowser, killed_at_the_end, removed_said
from ela.node import (
    CoreUnreachable,
    NodeError,
    NodeIdentity,
    NodeRevoked,
    NotEnrolled,
    read_identity,
    run,
)
from ela.node.runner import NEVER_STOPPED
from ela.node.state import STATE_FILE
from ela.ports import WireCode
from tests import machines
from tests.node.support import dropped, ok, refused, replies, status, world

BORN = {
    "device_id": "0b1d3c5e-0000-4000-8000-000000000003",
    "secret": "un-segreto-abbastanza-lungo-da-sembrare-vero",  # pragma: allowlist secret
    "revision": 1,
}


@machines.needs(
    machines.POSIX, why="POSIX permission bits: a world named Darwin writes its secret with fchmod"
)
async def test_a_first_run_enrols_writes_the_identity_and_then_starts_asking(
    tmp_path: Path,
) -> None:
    """The whole start-up in one pass, ending at the one answer that stops a node on purpose.

    **The world names Darwin, and so it declares the machine instead of pretending to be one**
    (M12.4 dec. H; run 35237077806). Darwin writes its secret with the ``BITS`` mode — ``fchmod``
    and ``O_NOFOLLOW`` —, which a Windows runner does not have: skipped there, in the summary, in
    the form of ``tests/node/test_state.py``. The same road with a world named Windows is criterion
    7, ``test_a_windows_node_enrols_with_the_writer_its_world_chose``, and it runs everywhere.
    """
    script = replies(
        status(201, BORN),  # enroll
        ok({}, ETag='"1"'),  # GET /nodes/me
        ok({}, ETag='"2"'),  # PUT /nodes/me
        ok({}),  # heartbeat: every pass says "I am here" before it asks
        status(401),  # the first ask: revoked
    )
    built = world(tmp_path)

    with pytest.raises(NodeRevoked):
        await run(built.config, join="un-codice", world=built, transport=script.transport())

    kept = read_identity(tmp_path)
    assert kept is not None
    assert kept.device_id == BORN["device_id"]
    # The order is the property, not just the set: the revision is **read** before it is used
    # (dec. L), and the node says it is here before it asks for anything. This is where the
    # production start-up is pinned — the conformance kit builds its own and cannot pin this.
    assert [path for _, path in script.seen] == [
        "/nodes/enroll",
        "/nodes/me",
        "/nodes/me",
        "/nodes/heartbeat",
        "/nodes/work",
    ]


async def test_a_windows_node_enrols_with_the_writer_its_world_chose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M12.4 criterion 7: the production caller of the writer, on a world built naming Windows.

    ``os.fchmod`` is taken away, as Windows on 3.12 has it — the one monkeypatch of dec. H, and
    ``tests/node/test_state.py`` says why. Until M12.4 ``join_or_read`` called the writer on its
    own, and on the PC every first run died at ``state.py:99`` after ``O_EXCL`` had made the file
    and before its first byte (M12.4, §«Che cosa esiste già», row 1): the Core had minted an
    identity nobody wrote down, and every later start found an empty file. No kit sees that line,
    because the conformance kit enrols by a road of its own.
    """
    monkeypatch.delattr(os, "fchmod", raising=False)
    script = replies(
        status(201, BORN),  # enroll
        ok({}, ETag='"1"'),  # GET /nodes/me
        ok({}, ETag='"2"'),  # PUT /nodes/me
        ok({}),  # heartbeat
        status(401),  # the first ask: revoked, which ends the run on purpose
    )
    built = world(tmp_path, system="Windows")

    with pytest.raises(NodeRevoked):
        await run(built.config, join="un-codice", world=built, transport=script.transport())

    assert read_identity(tmp_path) == NodeIdentity(
        device_id=str(BORN["device_id"]), secret=str(BORN["secret"])
    )


async def test_a_machine_that_never_enrolled_and_was_offered_no_code_says_what_to_do(
    tmp_path: Path,
) -> None:
    """``NotEnrolled`` and not a traceback: whoever reads this is at a terminal, and the sentence
    has to contain the two commands that fix it."""
    built = world(tmp_path)

    with pytest.raises(NotEnrolled, match="ela node enroll"):
        await run(built.config, world=built, transport=replies().transport())


async def test_a_code_that_does_not_work_says_so_and_writes_nothing(tmp_path: Path) -> None:
    """A code is good once and for ten minutes (ADR 0037 §5). Nothing is written on the way out:
    a state file half-created would make the next attempt fail on ``O_EXCL`` instead."""
    built = world(tmp_path)

    with pytest.raises(NodeError, match="did not enrol"):
        await run(
            built.config,
            join="vecchio",
            world=built,
            transport=replies(refused(WireCode.UNAUTHORIZED)).transport(),
        )

    assert read_identity(tmp_path) is None


async def test_a_node_that_already_has_an_identity_does_not_enrol_again(tmp_path: Path) -> None:
    """Even when a code is offered. Re-enrolling would mint a second identity for one machine,
    and the Core would keep a row for the first that nobody can name any more."""
    (tmp_path / STATE_FILE).write_text(
        json.dumps({"device_id": BORN["device_id"], "secret": BORN["secret"]}), encoding="utf-8"
    )
    script = replies(ok({}, ETag='"3"'), ok({}, ETag='"4"'), ok({}), status(401))
    built = world(tmp_path)

    with pytest.raises(NodeRevoked):
        await run(built.config, join="un-codice", world=built, transport=script.transport())

    assert "/nodes/enroll" not in [path for _, path in script.seen]


async def test_a_node_started_before_the_core_waits_for_it_instead_of_dying_on_it(
    tmp_path: Path,
) -> None:
    """Dec. D's second row, at the one moment it is most likely to happen.

    A reboot brings both terminals back and nothing says which goes first, so "the Core is not
    listening yet" is the ordinary way a node starts — not an edge case. Before the coming-up moved
    inside the retry, ``httpx.ConnectError`` escaped ``run``, escaped the command's three
    ``except`` clauses and escaped ``@handled``, and a person got a traceback and exit ``1`` where
    dec. D says "wait and retry" and ADR 0039 §4 says exit ``3``.
    """
    (tmp_path / "node.json").write_text(
        json.dumps({"device_id": BORN["device_id"], "secret": BORN["secret"]}), encoding="utf-8"
    )
    script = replies(dropped(), dropped(), dropped())
    built = world(tmp_path, node_retry_ceiling=3, node_retry_seconds=0.001)

    with pytest.raises(CoreUnreachable, match="3 tries"):
        await run(
            built.config,
            world=built,
            transport=script.transport(),
        )


async def test_enrolling_against_a_core_that_is_not_there_is_a_sentence_and_not_a_traceback(
    tmp_path: Path,
) -> None:
    """The one act that is not retried in the background: a code is good once and for ten minutes,
    and the person who pasted it is standing there. So it gets the sentence and exit ``3``."""
    built = world(tmp_path)

    with pytest.raises(CoreUnreachable, match="not running"):
        await run(
            built.config,
            join="un-codice",
            world=built,
            transport=replies(dropped()).transport(),
        )


async def test_a_node_with_no_world_handed_to_it_builds_its_own(tmp_path: Path) -> None:
    """The arm production takes, and the only test that takes it.

    Everything else hands ``run`` a world already built, so without this the line that builds one
    from the configuration would never run — and, until it stopped being a ternary, would have
    been reported as covered anyway (rule 37's argument, one package over).
    """
    (tmp_path / "node.json").write_text(
        json.dumps({"device_id": BORN["device_id"], "secret": BORN["secret"]}), encoding="utf-8"
    )
    built = world(tmp_path, node_retry_ceiling=1, node_retry_seconds=0.001)

    with pytest.raises(CoreUnreachable):
        await run(built.config, transport=replies(dropped()).transport())


async def test_a_node_built_from_its_configuration_says_first_what_browser_it_has(
    tmp_path: Path,
) -> None:
    """M13.11 (ADR 0075 §2): the browser is asked at the asynchronous start-up, before the world is
    built, and the node says it — here the line of a node without ``ELA_NODE_BROWSER=1``."""
    (tmp_path / "node.json").write_text(
        json.dumps({"device_id": BORN["device_id"], "secret": BORN["secret"]}), encoding="utf-8"
    )
    built = world(tmp_path, node_retry_ceiling=1, node_retry_seconds=0.001)
    said: list[str] = []

    with pytest.raises(CoreUnreachable):
        await run(built.config, transport=replies(dropped()).transport(), said=said.append)

    assert said == [NO_BROWSER]


async def test_a_node_says_the_node_variables_it_took_out_by_name(tmp_path: Path) -> None:
    """ADR 0052 §14 on a node that builds the browser: the names, never the values."""
    (tmp_path / "node.json").write_text(
        json.dumps({"device_id": BORN["device_id"], "secret": BORN["secret"]}), encoding="utf-8"
    )
    built = world(tmp_path, node_retry_ceiling=1, node_retry_seconds=0.001)
    said: list[str] = []

    with pytest.raises(CoreUnreachable):
        await run(
            built.config,
            transport=replies(dropped()).transport(),
            said=said.append,
            browser=NodeBrowser("The browser of this node: found.", removed=("NODE_OPTIONS",)),
        )

    assert said == ["The browser of this node: found.", removed_said(("NODE_OPTIONS",))]


class Settling:
    """An adapter whose close had to kill: what :meth:`NodeBrowser.closed` hands back."""

    def __init__(self) -> None:
        self.settled = False

    async def settle(self, grace: object) -> tuple[str, ...]:
        self.settled = True
        return ("chrome.exe", "node")


async def test_the_node_closes_its_browser_as_it_ends_and_says_what_was_killed(
    tmp_path: Path,
) -> None:
    """S1, 5: the node's end closes its browser — here the end is the ceiling of a Core that never
    answers, raised through ``run`` — and says what the close had to kill, on its error stream."""
    (tmp_path / "node.json").write_text(
        json.dumps({"device_id": BORN["device_id"], "secret": BORN["secret"]}), encoding="utf-8"
    )
    adapter = Settling()
    built = dataclasses.replace(
        world(tmp_path, node_retry_ceiling=1, node_retry_seconds=0.001),
        browser=NodeBrowser("found", adapter),  # type: ignore[arg-type]
    )
    said: list[str] = []

    with pytest.raises(CoreUnreachable):
        await run(
            built.config, world=built, transport=replies(dropped()).transport(), said=said.append
        )

    assert adapter.settled
    assert said == [killed_at_the_end(("chrome.exe", "node"))]


async def test_a_node_whose_close_kills_nothing_says_nothing(tmp_path: Path) -> None:
    (tmp_path / "node.json").write_text(
        json.dumps({"device_id": BORN["device_id"], "secret": BORN["secret"]}), encoding="utf-8"
    )
    built = world(tmp_path, node_retry_ceiling=1, node_retry_seconds=0.001)
    said: list[str] = []

    with pytest.raises(CoreUnreachable):
        await run(
            built.config, world=built, transport=replies(dropped()).transport(), said=said.append
        )

    assert said == []


async def test_the_stop_a_nodes_tool_hears_is_never_raised() -> None:
    """The stop of a task does not reach a node (M6.3c, ADR 0054 §3): a tool on a node listens,
    and hears nothing — every tool that travels says so in ``stop_point.on_a_node``."""
    NEVER_STOPPED.listen("the request to the provider")
    waiting = asyncio.ensure_future(NEVER_STOPPED.stopped())
    await asyncio.sleep(0)  # one turn of the loop: nothing could have raised it

    assert not NEVER_STOPPED.is_set()
    assert not waiting.done()
    waiting.cancel()
