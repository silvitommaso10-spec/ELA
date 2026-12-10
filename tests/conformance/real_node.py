"""The real node, driving the contract with the code production runs, on the system it names.

The second implementation of :class:`~tests.conformance.driver.NodeDriver`, and the first that is
not written for the suite: every act below calls the same :class:`~ela.node.NodeClient` that
``ela node run`` calls, over the same :func:`~ela.composition.build_node`, with the same tools. What
the kit adds is a transport and the seams ``build_node`` declares, and nothing else — if this file
ever grows a behaviour of its own, the suite stops proving the node and starts proving the file.

**The system is named, not inherited** (M12.4 dec. G, ADR 0031 §3). Until M12.4 this file was
``macos_node.py`` and built whatever composition the runner answered. On the Ubuntu job that was
the Linux one, and it made no visible difference only because the one thing the system chose — the
local voice — was replaced by the seam anyway. A kit now says which system it builds, so the
composition it recites is the same on every runner by construction rather than by coincidence.

What was a file per platform is one driver with a name and a system: the kits of two systems would
be identical but for those two words, which is what M12.3 said the second node would show ("se il
secondo nodo mostrerà che qualcosa andava condiviso, lo condividerà lui"). Two kits: Darwin, and
Windows since M12.4 dec. G.

**The Windows kit does not prove Windows**, and it runs on every runner, this Mac included. It
proves that the *cycle*, under the composition of a PC — ``os`` ``WINDOWS``, the secret written
with the ``ACL`` mode, the voice of dec. D replaced by a fake, no player for the online voice —,
recites the whole contract against the same Core. On a Mac the ``ACL`` writer runs on a POSIX
filesystem where no ACL applies, and ``powershell.exe`` does not exist. What proves Windows is the
job of dec. H, on a Windows runner, and the proof by hand on the PC (ADR 0031 §6, and the risk M12.4
names: a kit called Windows read as coverage of Windows).

**Three things are not real, and all three are declared** (the shape of ADR 0031 §6, applied to a
kit instead of a test):

* the **transport** is ASGI, so no socket is opened — ``tests/conftest.py`` forbids the suite a
  real one and §57 is why. That a socket opens is proved by hand, in ``GETTING_STARTED.md``;
* the **clock** is a ``FakeClock`` an hour behind the Core's, exactly as the fake node's is: a node
  on the system clock would find every decision of a Core stopped in 2026 expired, and would answer
  ``refused`` to the eight stories that run a tool;
* the **voices** speak into a ``FakeSpeech`` each, because a suite has no speakers and ``say`` on a
  test runner is a machine talking to an empty room. These are the seams M12.3 dec. G and M12.4
  dec. F added to ``build_node``, and the reason they are declared parameters rather than patches.
  Since M12.4 they also decide what the node declares, so a fake that says it is there is what
  makes the declaration the same on every runner. The **power source** is a ``FakePower`` for the
  same reason (M12.3c): it answers ``AC``, which is what this kit has reported of its nodes since
  M12.3, and a beat that read this Mac would say something different plugged in and unplugged.

And a **fourth**, which is the contract's and not this kit's: ``restart()`` means *reconnect
keeping what you had in hand* (``driver.py``), not *a new operating-system process*. The envelope
survives it here exactly as it does in the fake node, because this driver is in-process too — a
real process restart loses it, and M12.3 dec. I says so and says why the protocol does not care
(the assignment expires, and M12.1 D6 decides). What this kit does prove about coming back is
narrower and real: the **revision** is not remembered, it is asked for.

What is real: the identity written to a file with ``O_EXCL``, protected the way its world's mode
says (``0o600`` for Darwin, the directory's ACL for Windows — on a PC), the HTTP acts, the
tools, the envelope's contents, and the fact that a restart forgets the revision — which is the
one thing the fake node could not show, because its "new process" was the same Python object.
"""

from __future__ import annotations

import asyncio
import functools
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from httpx import ASGITransport

from ela.composition import NodeConfig, NodeFilesystemSettings, NodeSettings, build_node
from ela.composition.node import ACL_SINCE, NodeBrowser, online_player
from ela.domain import PowerSource
from ela.node import (
    Node,
    NodeClient,
    NodeIdentity,
    declaration,
    envelope_of,
    open_node_client,
    read_identity,
    write_identity,
)
from ela.providers.anthropic import AnthropicSettings
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.routing import RoutingSettings
from ela.testing.fakes import FakeBrowser, FakeClock, FakePage, FakePower, FakeSpeech
from ela.tools import FS_WRITE, ToolRegistry
from ela.tools.settings import VoiceSettings
from tests.conformance.driver import Answered, Conformance, NodeDriver
from tests.conformance.fake_node import ONE_HOUR_BEHIND
from tests.conformance.liar import SilentWrite


def _scratch(world: Conformance) -> Path:
    """Where this suite's nodes keep their state: beside the Core's database, under ``tmp_path``.

    Derived from the capture store, which ``tests/composition/support.declare`` points at
    ``tmp_path``, for the reason ``ELA_CAPTURE_DIR`` itself exists: a test that left the default
    alone would write ``~/.ela/node.json`` into the home of whoever ran the suite — and that file
    is a secret, and ``O_EXCL`` would then make the second run fail on the first one's leftovers.
    """
    return world.ela.settings.captures.capture_dir.parent / "nodes"


def _config(world: Conformance, directory: Path, fs_root: Path | None = None) -> NodeConfig:
    """The node's five sections, built here and **not read from the machine**.

    The first draft called :meth:`NodeConfig.load`, and claimed that doing so exercised criterion
    11 — a node starts without the Core's token — on every story. It did not: the conformance
    conftest sets ``ELA_API_TOKEN`` for its world, so a ``NodeConfig`` that *required* it would
    have loaded fine in all thirteen. Criterion 11 is proved where it is actually built, in
    ``tests/composition/test_build_node.py``, by deleting the variable.

    Worse, ``load()`` reads ``.env`` and the shell: the node's voice and provider sections would
    have come from whoever ran the suite, so a machine with ``ELA_VOICE_ENABLED=false`` would have
    recited the stories differently. That is exactly the property ``tests/foreign_machine.py``
    exists to defend. Pinned here instead.
    """
    return NodeConfig(
        node=NodeSettings(node_state_dir=directory, node_core_url=world.base_url),
        anthropic=AnthropicSettings(anthropic_api_key=None),
        routing=RoutingSettings(),
        voice=VoiceSettings(voice_enabled=True),
        elevenlabs=ElevenLabsSettings(),
        filesystem=NodeFilesystemSettings(fs_root=fs_root),
    )


class RealNode:
    """One real node, driven act by act: the production cycle, taken apart for the stories."""

    def __init__(
        self,
        world: Conformance,
        *,
        system: str,
        directory: Path,
        clock: FakeClock,
        identity: NodeIdentity | None = None,
        tools: tuple[str, ...] | None = None,
        fs_root: Path | None = None,
        liar: bool = False,
        page: FakePage | None = None,
    ) -> None:
        self._world = world
        self._system = system
        self._directory = directory
        self._clock = clock
        self._declared_tools = tools
        self._fs_root = fs_root
        self._liar = liar
        self.speech = FakeSpeech()
        """The port the voice speaks through here: what it was asked to say is in ``said``."""
        self.speech_online: FakeSpeech | None = None
        """And the online voice's, **where the composition would choose a real player** (M12.4
        dec. G). Darwin's reads the filesystem, and left to the machine this kit would declare
        ``voice-speak-online`` on a Mac and not on the Ubuntu job (dec. F), so it is faked. Where
        the composition chooses nobody there is nothing to fake, and a fake would make the kit
        declare a voice the system cannot play.

        **Asked of** :func:`~ela.composition.node.online_player`, **not written here** (review of
        2026-09-17): the composition already chooses the player by the system's name, and a kit
        that said «Windows: nobody» again would be a second list, able to go false unnoticed. If the
        answer is wrong, ``tests/conformance/test_kits.py`` falls on its literals."""
        if online_player(system) is not None:
            self.speech_online = FakeSpeech()
        self._built = build_node(
            _config(world, directory, fs_root),
            clock=clock,
            speech=self.speech,
            speech_online=self.speech_online,
            system=system,
            power=FakePower(PowerSource.AC),
            # The first interpreter a Windows node accepts, named (M14.1): the kit is about the
            # contract, and left to the machine a Windows kit is refused on a 3.12.3.
            python_version=ACL_SINCE,
            browser=None
            if page is None
            else NodeBrowser(
                "The browser of this node: a script.", FakeBrowser(page), asyncio.Event()
            ),
        )
        if liar:
            # The world the composition built, with its ``fs.write`` swapped for one that lies
            # (M13.3, criterion 1): the verifiers stay the node's own, on the node's root.
            kept = tuple(t for t in self._built.tools.tools() if t.capability_id != FS_WRITE)
            self._built = replace(
                self._built, tools=ToolRegistry((*kept, SilentWrite(clock, self._built.ids)))
            )
        self._client = self._open(identity)
        self._node = Node(self._built, self._client)
        self.held: dict[str, Any] | None = None
        """The envelope it has not delivered yet — the one thing a node keeps (D7)."""

    def _open(self, identity: NodeIdentity | None) -> NodeClient:
        return open_node_client(
            self._built.config.node.node_core_url,
            identity,
            ASGITransport(app=self._world.app),
        )

    # ----------------------------------------------------------------------------------
    # Who it is
    # ----------------------------------------------------------------------------------

    @property
    def device_id(self) -> str:
        identity = self._client.identity
        return "" if identity is None else identity.device_id

    @property
    def revision(self) -> int:
        return self._node.revision

    @property
    def tool_names(self) -> tuple[str, ...]:
        """The names of the tools that were actually built. What the node **declares** also asks
        the machine (M12.4 dec. F), and with this kit's fakes the two are the same."""
        return tuple(tool.name for tool in self._built.tools.tools())

    async def _declaration(self, declared: Mapping[str, Any]) -> dict[str, Any]:
        body = await declaration(self._built)
        if self._declared_tools is not None:
            body["available_tools"] = list(self._declared_tools)
        return {**body, **dict(declared)}

    # ----------------------------------------------------------------------------------
    # The acts of M12.1: enroll, announce, report
    # ----------------------------------------------------------------------------------

    async def enroll(self, code: str, **declared: Any) -> Answered:
        """Present the code, and write the identity down before anything else happens."""
        answered = await self._client.enroll(code, await self._declaration(declared))
        identity = self._client.identity
        if answered.status == 201 and identity is not None:
            write_identity(self._directory, identity, self._built.permissions)
            await self._node.refresh()
        return Answered(answered.status, answered.body)

    async def announce(self, **declared: Any) -> Answered:
        """The raw act, and the raw answer — a ``412`` comes back as a ``412``.

        The reading-and-retrying of dec. D lives in :meth:`~ela.node.Node.announce`, one floor up,
        and deliberately not here: the contract says every act answers with what the Core said, and
        story 5 asserts that the second of two announcements is a ``412``. An act that swallowed it
        would be the one line that turns that story green while breaking what it proves.
        """
        answered = await self._client.announce(
            await self._declaration(declared), self._node.revision
        )
        if answered.etag is not None:
            self._node.saw(int(answered.etag.strip('"')))
        return Answered(answered.status, answered.body, answered.etag)

    async def report(self, **observed: Any) -> Answered:
        answered = await self._client.report(**observed)
        return Answered(answered.status, answered.body)

    # ----------------------------------------------------------------------------------
    # The acts of the work (ADR 0038 §11)
    # ----------------------------------------------------------------------------------

    async def ask(self) -> Answered:
        answered = await self._client.ask()
        return Answered(answered.status, answered.body, stopping=answered.stopping)

    async def run(self, order: Mapping[str, Any]) -> Mapping[str, Any]:
        """Run the call with this node's tools and keep the envelope until the Core has it — with
        the question of a tool that asks, as :meth:`~ela.node.Node._run` gives it (ADR 0080)."""
        envelope = await envelope_of(
            self._built,
            order,
            ask=functools.partial(self._client.renew, str(order["assignment_id"]), question=True),
        )
        self.held = {**envelope, "assignment_id": str(order["assignment_id"])}
        return envelope

    async def deliver(
        self, envelope: Mapping[str, Any], *, assignment_id: str | None = None
    ) -> Answered:
        """The raw act. What to do about each answer is :meth:`~ela.node.Node.deliver`'s, and the
        stories drive the acts — so this one keeps the envelope on every refusal rather than
        applying the keep-or-drop rule, which has its own tests in ``tests/node/``."""
        held = self.held or {}
        body = {
            **dict(envelope),
            "assignment_id": assignment_id
            if assignment_id is not None
            else str(held.get("assignment_id")),
        }
        answered = await self._client.deliver(body)
        if answered.status == 200:
            self.held = None
        return Answered(answered.status, answered.body)

    async def renew(self, assignment_id: str) -> Answered:
        answered = await self._client.renew(assignment_id)
        return Answered(answered.status, answered.body)

    # ----------------------------------------------------------------------------------
    # Dying and coming back, and being two
    # ----------------------------------------------------------------------------------

    async def restart(self) -> None:
        """A new process: it reads its identity off the disk and asks for everything else.

        This is the production start-up, and it is where the difference between the two kits is.
        The revision is **not** read from a field that survived — this object keeps one only
        because a Python object cannot help it — it is read from the Core, with ``GET /nodes/me``,
        exactly as ``ela node run`` does before its first announcement. A node built the other way
        would come back believing a number nobody promised it.
        """
        await self._client.aclose()
        self._client = self._open(read_identity(self._directory))
        self._node = Node(self._built, self._client)
        await self._node.refresh()

    def clone(self) -> NodeDriver:
        """A second process claiming this identity (ADR 0035 §5): same id and secret, own client.

        Its own directory — not because anything would collide (the twin never enrols, so nothing
        ever writes a state file for it) but so that the two are as separate here as two processes
        would be. The twin does not enrol: it is handed the identity, which is what makes it a
        twin and not a second node, and it is handed the revision too, because two processes that
        start from the same belief is the whole shape of ADR 0035 §5. Same system, because a twin
        on another operating system is not a twin but a second machine with a stolen secret.
        """
        twin = RealNode(
            self._world,
            system=self._system,
            directory=self._directory / "twin",
            clock=FakeClock(self._clock.now()),
            identity=self._client.identity,
            tools=self._declared_tools,
            fs_root=self._fs_root,
            liar=self._liar,
        )
        twin._node.saw(self._node.revision)  # noqa: SLF001 — a twin starts from the same belief
        return twin

    async def aclose(self) -> None:
        await self._client.aclose()


class RealNodeKit:
    """How the suite gets a real node of a named system. Recites every story of the contract."""

    def __init__(self, *, name: str, system: str) -> None:
        self.name = name
        self.system = system
        """What ``platform.system()`` would answer on the machine this kit stands for."""
        self._made = 0

    @property
    def unsupported(self) -> Mapping[str, str]:
        """**Empty**, and that is the claim of M12.3 (dec. G, criterion 1) and of M12.4 (criterion
        1) for both systems.

        The map is where an implementation says what its platform cannot do. macOS can do all of
        it, and so can Windows: each can be two processes, can die and come back, can keep a secret
        in a file. A node declaring a story unrecitable would be saying something about its
        platform, and this one has nothing to say. A kit of another system that had something to
        say would be a different kit, with its own pinned map — not an ``if`` here.
        """
        return {}

    async def node(
        self,
        world: Conformance,
        *,
        privacy: str = "TRUSTED",
        tools: tuple[str, ...] | None = None,
        fs_root: Path | None = None,
        liar: bool = False,
        page: FakePage | None = None,
    ) -> RealNode:
        """Enrolled through the routes of M12.1, reporting once so the registry finds it available.

        A directory per node, because two nodes on one machine would be two state files and
        ``O_EXCL`` is what says so.
        """
        self._made += 1
        node = RealNode(
            world,
            system=self.system,
            directory=_scratch(world) / f"node-{self._made}",
            clock=FakeClock(ONE_HOUR_BEHIND),
            tools=tools,
            fs_root=fs_root,
            liar=liar,
            page=page,
        )
        born = await node.enroll(await world.issue(privacy))
        assert born.status == 201, born.body
        if tools is not None:
            announced = await node.announce(available_tools=list(tools))
            assert announced.status == 200, announced.body
        reported = await node.report(status="IDLE", power_source="AC")
        assert reported.status == 200, reported.body
        return node


MACOS = RealNodeKit(name="macos-node", system="Darwin")
"""The kit of M12.3, beside the fake node's: the real node, naming Darwin. The stories do not
change — dec. P."""

WINDOWS = RealNodeKit(name="windows-node", system="Windows")
"""The kit of M12.4 dec. G: the real node, naming Windows. The same driver and the same stories;
what changes is the composition it builds, and that is the whole of what it proves."""
