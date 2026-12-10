"""What of the browser travels, and what stays (M13.4 form A, ADR 0052 §2; M13.11, ADR 0075 §2).

Until M13.11 no capability of the browser travelled: their verifier looks at a page that lives in a
process of the machine that opened it, and no node carried one — the third answer of ADR 0048 §7.
**Rewritten openly on 2026-12-10** (M13.11, S1, 1): ``browser.read`` and ``browser.act`` are in
``VERIFIED_ON_THE_NODE`` — a node that built them carries their verifier —, and they go to a node
that wins on points; **every other capability of the browser stays** ``UNVERIFIABLE`` on every node,
**even one that declared the tool and would win on points** — the login (M13.21), the guided
sessions (M13.23), the four files from the browser (ADR 0066 §4), and the two «with your accounts»
until S2 —, so that «it went to ``local``» cannot be the points instead of the filter. And a node
that does not declare a tool that travels gets ``MISSING_TOOL``. **And again with S2** (ADR 0079
§4): ``browser.read_as_you`` and ``browser.act_as_you`` travel too, on the node's own profile; the
login stays (M13.21).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Final

import pytest

from ela.devices import LOCAL_DEVICE_ID, DeviceOrchestrator, DeviceRegistry, Refusal
from ela.domain import (
    CapabilityId,
    DeviceStatus,
    NetworkKind,
    PerformanceClass,
    PowerSource,
    PrivacyLevel,
)
from ela.permissions import (
    BROWSER_ACT,
    BROWSER_ACT_AS_YOU,
    BROWSER_DOWNLOAD,
    BROWSER_DOWNLOAD_AS_YOU,
    BROWSER_GUIDED,
    BROWSER_GUIDED_AS_YOU,
    BROWSER_LOGIN,
    BROWSER_READ,
    BROWSER_READ_AS_YOU,
    BROWSER_UPLOAD,
    BROWSER_UPLOAD_AS_YOU,
)
from ela.testing.fakes import (
    FakeAuditLog,
    FakeCapabilityRegistry,
    FakeClock,
    FakeDeviceRegistry,
    FakeIdGenerator,
    FakeTool,
    FakeToolRegistry,
    FakeVerifier,
    FakeVerifierRegistry,
)
from ela.tools import VERIFIED_ON_THE_NODE
from tests.devices.nodes import node, step
from tests.domain.examples import TASK_ID

TRAVELS: Final = (BROWSER_READ, BROWSER_ACT, BROWSER_READ_AS_YOU, BROWSER_ACT_AS_YOU)
"""What of the browser a node verifies on its own machine (ADR 0075 §2; ADR 0079 §4)."""

STAYS: Final = (
    BROWSER_LOGIN,
    BROWSER_GUIDED,
    BROWSER_GUIDED_AS_YOU,
    BROWSER_DOWNLOAD,
    BROWSER_DOWNLOAD_AS_YOU,
    BROWSER_UPLOAD,
    BROWSER_UPLOAD_AS_YOU,
)
"""Every other capability of the browser: what no node verifies today."""


async def placed(capability: CapabilityId, far_tools: tuple[str, ...]) -> tuple[Any, Any]:
    """Where a step of ``capability`` goes, between ``local`` with the tool and a winning node with
    ``far_tools`` — the verifier reading the machine, as every verifier of the browser does."""
    tool = str(capability).replace(".", "-")
    far = node(
        "pc-lontano",
        tools=far_tools,
        privacy=PrivacyLevel.TRUSTED,
        performance=PerformanceClass.HIGH,
        network=NetworkKind.LOCAL,
        power_source=PowerSource.AC,
        status=DeviceStatus.IDLE,
        workload=0.0,
    )
    clock = FakeClock()
    port = FakeDeviceRegistry()
    for device in (node("local", tools=(tool,)), far):
        await port.register(device.model_copy(update={"last_seen_at": clock.now()}))
    audit = FakeAuditLog()
    orchestrator = DeviceOrchestrator(
        DeviceRegistry(port, clock, audit, FakeIdGenerator(), heartbeat_ttl=timedelta(seconds=60)),
        FakeToolRegistry([FakeTool(capability, clock, FakeIdGenerator(), name=tool)]),
        audit,
        FakeIdGenerator(),
        clock,
        verifiers=FakeVerifierRegistry([FakeVerifier(capability, reads_the_machine=True)]),
        capabilities=FakeCapabilityRegistry(),
        carried=VERIFIED_ON_THE_NODE,
    )
    decided = await orchestrator.place(
        step(capabilities=(capability,), goal="aprire una pagina"),
        task_id=TASK_ID,
        max_privacy=PrivacyLevel.TRUSTED,
    )
    return decided, far


@pytest.mark.parametrize("capability", TRAVELS)
async def test_what_travels_of_the_browser_goes_to_a_node_that_wins_on_points(
    capability: CapabilityId,
) -> None:
    decided, far = await placed(capability, (str(capability).replace(".", "-"),))

    assert decided.device is not None and decided.device.id == far.id


@pytest.mark.parametrize("capability", TRAVELS)
async def test_a_node_without_the_tool_is_refused_as_missing_it(capability: CapabilityId) -> None:
    decided, far = await placed(capability, ())

    assert decided.device is not None and decided.device.id == LOCAL_DEVICE_ID
    refused = {judged.device_id: judged.refusals for judged in decided.scores}
    assert refused[far.id] == (Refusal.MISSING_TOOL,)


@pytest.mark.parametrize("capability", STAYS)
async def test_every_other_capability_of_the_browser_stays_here_even_against_a_winner(
    capability: CapabilityId,
) -> None:
    decided, far = await placed(capability, (str(capability).replace(".", "-"),))

    assert decided.device is not None and decided.device.id == LOCAL_DEVICE_ID
    refused = {judged.device_id: judged.refusals for judged in decided.scores}
    assert refused[far.id] == (Refusal.UNVERIFIABLE,)


def test_a_node_carries_the_verifiers_of_the_two_and_of_no_other_capability_of_the_browser() -> (
    None
):
    assert set(TRAVELS) <= VERIFIED_ON_THE_NODE
    assert set(STAYS).isdisjoint(VERIFIED_ON_THE_NODE)
