"""Contract of ``References`` (spec §57; M15.4, ADR 0088 §2): the words behind an id, or why there
are none — and never the id it was asked with, which somebody may have filled with words."""

from __future__ import annotations

import pytest

from ela.domain import CapabilityId
from ela.permissions import MEMORY_LEARN
from ela.ports import References, UnresolvedError

WORDS = "non sopporto lo zafferanone"


@pytest.mark.parametrize("capability", [MEMORY_LEARN, CapabilityId("core.echo")])
async def test_what_nobody_knows_is_refused_and_not_repeated(
    references: References, capability: CapabilityId
) -> None:
    with pytest.raises(UnresolvedError) as refused:
        await references.resolve(capability, {"source": WORDS})
    assert refused.value.code and refused.value.message
    assert WORDS not in f"{refused.value.code} {refused.value.message} {refused.value!r}"
