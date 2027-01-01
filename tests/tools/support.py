"""Decisions for the tool tests: ALLOWED for a capability, or deliberately not."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

from ela.domain import CapabilityId, PermissionDecision, PermissionOutcome
from ela.memory import Learning, MemoryRoom, Presences
from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeModelRouter, FakeProviderRegistry
from ela.tools.memory import (
    LearnTool,
    LearnVerifier,
    MemoryTool,
    MemoryVerifier,
    SupersedeTool,
    SupersedeVerifier,
)
from tests.domain.examples import PERMISSION_DECISION

FAR_AHEAD = datetime(2100, 1, 1, tzinfo=UTC)


def allowed(capability_id: CapabilityId, **update: Any) -> PermissionDecision:
    """An ALLOWED, unexpired decision about ``capability_id``, then ``update`` applied."""
    base = {
        "capability_id": capability_id,
        "outcome": PermissionOutcome.ALLOWED,
        "expires_at": None,
    }
    return PERMISSION_DECISION.model_copy(update={**base, **update})


def learns_nothing() -> tuple[MemoryTool, ...]:
    """For a registry whose tools this test does not use: with no memory behind them."""
    learning = Learning(cast(MemoryRoom, None))
    given = (FakeModelRouter(), FakeProviderRegistry(), FakeClock(), FakeIdGenerator())
    return LearnTool(learning, *given), SupersedeTool(learning, *given)


def learned_nothing() -> tuple[MemoryVerifier, ...]:
    """The same for their verifiers."""
    presences = Presences(cast(MemoryRoom, None))
    return LearnVerifier(presences), SupersedeVerifier(presences)
