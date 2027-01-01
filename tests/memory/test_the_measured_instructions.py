"""The instructions that were measured are the ones ELA sends, word for word (ADR 0088 §10).

The measure is worth something for those words, that model and that output, and for nothing else.
Its script takes them from the product; here the prints of its requests are the ones of the round
that was paid. If one falls, either the words go back or the measure is done again: **the print is
never changed by itself**.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from collections.abc import Mapping
from datetime import UTC, datetime, time
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Final, cast

import pytest
from anthropic import AsyncAnthropic

from ela.domain import ExecutionStatus
from ela.memory import Learning, TakenOver, learning
from ela.permissions import MEMORY_LEARN, MEMORY_SUPERSEDE
from ela.providers.anthropic import AnthropicProvider, build_payload
from ela.providers.anthropic.models import HAIKU_5_5, SONNET_5_6
from ela.testing.fakes import FakeStop
from ela.tools.memory import LearnTool, MemoryReferences, SupersedeTool
from tests.memory.support import answer
from tests.memory.test_without_a_yes import house
from tests.providers.support import FakeAnthropic, settings
from tests.providers.support import answer as message
from tests.routing.support import routing_for
from tests.tools.support import allowed

ROOT: Final = Path(__file__).resolve().parents[2]
ADR: Final = ROOT / "docs" / "adr" / "0088-ela-learns-from-what-is-said.md"
ROW: Final = re.compile(r"^\| (\w+) \| `([0-9a-f]{16})` \| (\d{4}-\d{2}-\d{2}) \|$", re.M)
PRINTS: Final = {
    "segreti": "bf6fdedf3d652475",  # pragma: allowlist secret
    "frasi": "10610408feec7b83",  # pragma: allowlist secret
    "ricordi": "4af72dd635756d95",  # pragma: allowlist secret
    "superare": "cd1273b042dabe26",  # pragma: allowlist secret
}


@cache
def script() -> ModuleType:
    file = ROOT / "scripts" / "misura_m15_4.py"
    spec = importlib.util.spec_from_file_location("the_measure_of_m15_4", file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_adr_has_the_same_prints() -> None:
    assert {row: mark for row, mark, _ in ROW.findall(ADR.read_text(encoding="utf-8"))} == PRINTS


@pytest.mark.parametrize("row", PRINTS)
def test_what_is_sent_is_what_was_measured(row: str) -> None:
    assert script().mark_of(row, script().texts()) == PRINTS[row]


@pytest.mark.parametrize("name", ["SAID", "OVER_NOW", "WORDS_SAID", "LEARN_TOKENS"])
def test_the_script_takes_them_from_the_product(name: str) -> None:
    """Not a copy that happens to be the same: with a copy, a word changed here would leave the
    print as it was."""
    assert getattr(script(), name) is getattr(learning, name)
    lines = Path(script().__file__ or "").read_text(encoding="utf-8").splitlines()
    assert not [one for one in lines if one.startswith((f"{name}:", f"{name} ="))]


@pytest.mark.parametrize("row", ["segreti", "frasi"])
async def test_what_the_tool_sends_is_what_that_print_counts(tmp_path: Path, row: str) -> None:
    """**The request that leaves**, and not the words it is made of: each text of the row goes the
    whole way — heard, resolved, asked by the tool, written by the provider — and the body the SDK
    receives is the one the measure sent to the model that learns."""
    measure = script()
    texts = measure.texts()
    given = [one for one in measure.jobs(texts, (row,)) if one.model.id == SONNET_5_6]
    assert len(given) == measure.HOW_MANY[row]
    async with house(tmp_path) as home:
        home.clock.advance(datetime.combine(texts.today, time(11), UTC) - home.clock.now())
        await home.says_yes()
        client = FakeAnthropic(message(answer()), repeat=True)
        provider = AnthropicProvider(
            cast(AsyncAnthropic, client), clock=home.clock, ids=home.ids, settings=settings()
        )
        tool = LearnTool(home.learning, *routing_for(provider), home.clock, home.ids)
        references = MemoryReferences(home.learning)
        for job in given:
            source = await home.learning.hears(_text_of(job.text))
            words = await references.resolve(MEMORY_LEARN, {"source": source})
            done = await tool.execute(allowed(MEMORY_LEARN), words, FakeStop())
            assert done.status is ExecutionStatus.SUCCEEDED, done.error
            sent = client.messages.calls.pop()
            assert sent == build_payload(job.request, job.model, job.output_tokens), job.n


async def test_what_the_second_tool_sends_is_what_its_print_counts(tmp_path: Path) -> None:
    """The same of what a new memory is asked beside the older ones, with the near ones in the
    order of the measure: which they are, and in what order, is the memory's own affair, and here
    every text that was paid for goes through the tool."""
    measure = script()
    texts = measure.texts()
    given = [one for one in measure.jobs(texts, ("superare",)) if one.model.id == HAIKU_5_5]
    assert len(given) == len(texts.newer) == measure.HOW_MANY["superare"]
    async with house(tmp_path) as home:
        await home.says_yes()
        client = FakeAnthropic(message('{"over": []}', model=HAIKU_5_5), repeat=True)
        provider = AnthropicProvider(
            cast(AsyncAnthropic, client), clock=home.clock, ids=home.ids, settings=settings()
        )
        tool = SupersedeTool(
            cast(Learning, _Stands()), *routing_for(provider), home.clock, home.ids
        )
        for job, one in zip(given, texts.newer, strict=True):
            new, *older = (
                {"memory": f"m{n}", "phrase": phrase, "day": day.isoformat(), "seen": "0" * 16}
                for n, (day, phrase) in enumerate([(texts.today, one.new), *one.before])
            )
            done = await tool.execute(
                allowed(MEMORY_SUPERSEDE), {**new, "older": older}, FakeStop()
            )
            assert done.status is ExecutionStatus.SUCCEEDED, done.error
            sent = client.messages.calls.pop()
            assert sent == build_payload(job.request, job.model, job.output_tokens), job.n


class _Stands:
    """A memory in which every one of them is as it was."""

    def stand(self, these: Mapping[str, str]) -> None:
        return None

    async def takes_over(self, *_: object) -> TakenOver:
        return TakenOver((), 0, 0)


def _text_of(asked: str) -> str:
    """What the person wrote, inside what the measure sent."""
    return asked.split("What they wrote:\n", 1)[1]
