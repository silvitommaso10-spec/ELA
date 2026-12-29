"""The nodes ELA can operate through, read-only (spec §16, §56; ADR 0024 §5).

``/diagnostics`` says how ELA is composed and names the nodes in one word each; this says what
the registry actually knows about them — what each one runs, which tools it has, when it was last
heard from — which is what a person asking "why is this task waiting" needs to see.

Availability is **derived**, never the stored column (architecture rule 20, ADR 0016 §3): the
route asks the registry twice, once for every node and once for the ones still worth using, and
reports the answer rather than the field.
"""

from __future__ import annotations

from fastapi import APIRouter

from ela.api.deps import ElaDep
from ela.api.schemas import DeviceOut
from ela.composition import Ela
from ela.domain import DeviceId
from ela.ports import NotFoundError

__all__ = ["machine_said", "router"]

router = APIRouter(tags=["devices"])


async def machine_said(ela: Ela, machine: DeviceId | None) -> str | None:
    """A node as a surface says it (M13.11, S4; point 13): its name and the start of its id — the
    words of the question's ``machine`` —, the start of the id alone for a node the registry no
    longer knows, and ``None`` for the Core."""
    if machine is None:
        return None
    try:
        device = await ela.devices.get(machine)
    except NotFoundError:
        return str(machine)[:8]
    return f"{device.name} ({str(machine)[:8]})"


@router.get("/devices")
async def list_devices(ela: ElaDep) -> tuple[DeviceOut, ...]:
    """Every registered node, in registration order, all judged against the same instant."""
    usable = {device.id for device in await ela.devices.available()}
    return tuple(
        DeviceOut.of(device, available=device.id in usable)
        for device in await ela.devices.devices()
    )
