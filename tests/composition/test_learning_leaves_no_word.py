"""**No word of the person's, and none of the model's, outside the memory** (M15.4, criterion 9;
ADR 0088 §2, §7): for the way that goes well and for every way of failing there is.

One ELA as it is composed, on its own database; the client of the provider is the test's. Each way
has a word of its own, put in every field a person or a model can write: what was said, what the
model answered, what a server quoted back, what an error nobody foresaw says of itself. Then every
byte ELA wrote is looked at — the database with its journal and its rows deleted since, the folder
of the memory, the log, the two outputs —, and each word is where it may be and nowhere else.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import httpx2
import pytest

from ela.composition.root import Ela
from ela.domain import AuditEventType, ErrorMetadata, ExecutionStatus, Task, TaskId, TaskState
from ela.executive.executor import TOOL_EXCEPTION, VERIFICATION_FAILED
from ela.memory import Refusal
from ela.memory.the_yes import TEXT, mark_of
from ela.ports import (
    PROVIDER_BAD_REQUEST,
    PROVIDER_MALFORMED_RESPONSE,
    PROVIDER_REFUSAL,
    PROVIDER_TIMEOUT,
    PROVIDER_UNREACHABLE,
)
from ela.providers.anthropic.models import SONNET_5_6
from ela.tools.memory import MEMORY_CODES, MEMORY_UNREADABLE
from tests.api.planning import with_a_model
from tests.memory.support import answer as memories
from tests.memory.support import proposed
from tests.memory.test_without_a_yes import every_method, refused
from tests.providers.support import (
    FakeAnthropic,
    answer,
    connection_error,
    status_error,
    timeout_error,
    unparseable_answer,
)

DATABASE, MEMORY, NOWHERE = "the database", "the files of the memory", "nowhere"


@dataclass
class House:
    ela: Ela
    client: FakeAnthropic
    root: Path
    monkeypatch: pytest.MonkeyPatch

    def holds(self, word: str) -> str:
        """Where ``word`` is among everything ELA wrote: every file, byte by byte."""
        inside = {
            MEMORY if self.ela.settings.memory_dir in path.parents else DATABASE
            for path in self.root.rglob("*")
            if path.is_file() and word.encode() in path.read_bytes()
        }
        return " and ".join(sorted(inside)) or NOWHERE

    async def learns(self, text: str) -> Task:
        """Say it, and wait for ELA to be done with it: the first task that was born for it."""
        source = await self.ela.memory.learning.hears(text)
        task = await self.ela.errands.learn(source)
        await self.ended(task)
        return await self.ela.repository.get(task)

    async def ended(self, task: TaskId) -> None:
        """Until the task has come to its end, and who walked it has let go of it."""
        async with asyncio.timeout(20):
            while (await self.ela.repository.get(task)).state not in ENDED:
                await asyncio.sleep(0.002)
            while task in self.ela.running:
                await asyncio.sleep(0.002)

    async def end_of(self, task: Task) -> str:
        """The code of the step that failed; where none did, the state the task ended in."""
        found: ErrorMetadata | None = None
        for event in await self.ela.audit.read(task_id=task.id):
            if event.event_type is AuditEventType.STEP_FAILED:
                found = event.error
        return task.state.value if found is None else found.code


CANCELLED = TaskState.CANCELLED.value
ENDED = {TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED, TaskState.DENIED}
Given = Callable[[House, str], Awaitable[None] | None]


@dataclass(frozen=True)
class Way:
    gives: Given
    ends: str = TaskState.COMPLETED.value
    where: str = NOWHERE
    """Where the word may be when it is over."""


async def _opened(ela: Ela, monkeypatch: pytest.MonkeyPatch) -> None:
    """The first gesture of the person, without the window of the folder."""

    async def shown(folder: Path) -> bool:
        return True

    monkeypatch.setattr(ela.memory, "_show", shown)
    await ela.memory.open()


def _hers(word: str) -> str:
    """What the person says."""
    return f"Non sopporto lo {word}, e il martedì ho ceramica."


def _full(word: str, **more: Any) -> dict[str, Any]:
    quote = f"Non sopporto lo {word}"
    return proposed(f"Non vuole lo {word}.", quote, words=[word], **more)


def says(*given: Callable[[str], dict[str, Any]], **how: Any) -> Given:
    def gives(house: House, word: str) -> None:
        text = memories(*(one(word) for one in given))
        house.client.messages.prepare(answer(text, model=SONNET_5_6, **how))

    return gives


def writes(text: Callable[[str], str], **how: Any) -> Given:
    """The model writes what it likes, and not what it was asked for."""

    def gives(house: House, word: str) -> None:
        house.client.messages.prepare(answer(text(word), model=SONNET_5_6, **how))

    return gives


def raises(error: Callable[[str], BaseException], times: int = 1) -> Given:
    def gives(house: House, word: str) -> None:
        house.client.messages.prepare(*(error(word) for _ in range(times)))

    return gives


def breaks(where: Callable[[House], tuple[object, str]], *, answers: bool, after: int = 0) -> Given:
    """What ELA calls there falls over, the first time or ``after`` some that went well, and its
    error quotes what it was given."""

    def gives(house: House, word: str) -> None:
        if answers:
            says(_full)(house, word)
        owner, name = where(house)
        real, went = getattr(owner, name), []

        def broken(*given: object, **more: object) -> Any:
            went.append(name)
            if len(went) <= after:
                return real(*given, **more)
            raise RuntimeError(_hers(word), _full(word))

        house.monkeypatch.setattr(owner, name, broken)

    return gives


def meanwhile(does: Callable[[House], Awaitable[object]]) -> Given:
    """Something happens while the call is out, and then the answer comes."""

    def gives(house: House, word: str) -> None:
        says(_full)(house, word)
        create = house.client.messages.create

        async def late(**payload: Any) -> Any:
            await does(house)
            return await create(**payload)

        house.monkeypatch.setattr(house.client.messages, "create", late)

    return gives


async def _takes_back(house: House) -> None:
    await house.ela.memory.take_back_the_yes(mark_of(TEXT), "mac")


async def _forgets(house: House) -> None:
    found = await house.ela.memory.search("mare", archive=False)
    await house.ela.memory.forget(found.items[0].memory.id)


async def _stops(house: House) -> None:
    (going,) = house.ela.running
    await house.ela.engine.cancel(going, reason="stop")


def _type(house: House, name: str) -> tuple[object, str]:
    return type(house.ela.memory.learning), name


WAYS: dict[str, Way] = {
    "goes": Way(says(_full), where=MEMORY),
    "another": Way(says(_full, lambda w: _full(w, fills=w, always=True)), where=MEMORY),
    "nothing": Way(says()),
    "unquoted": Way(says(lambda w: proposed(f"Vuole lo {w}.", f"Voglio lo {w}"))),
    "topic": Way(says(lambda w: _full(w, topic=w))),
    "lasting": Way(says(lambda w: _full(w, lasts=w))),
    "sure": Way(says(lambda w: _full(w, sure=w))),
    "prose": Way(writes(lambda w: f"Ecco: lo {w}."), MEMORY_UNREADABLE),
    "fenced": Way(writes(lambda w: f"```json\n{memories(_full(w))}\n```"), MEMORY_UNREADABLE),
    "more": Way(writes(lambda w: json.dumps({"memories": [], w: w})), MEMORY_UNREADABLE),
    "cut": Way(says(_full, stop_reason="max_tokens"), MEMORY_UNREADABLE),
    "refused": Way(writes(lambda w: w, stop_reason="refusal"), PROVIDER_REFUSAL),
    "quoted": Way(raises(lambda w: status_error(400, words=_hers(w))), PROVIDER_BAD_REQUEST),
    "unparsed": Way(raises(lambda _: unparseable_answer()), PROVIDER_MALFORMED_RESPONSE),
    "unheard": Way(raises(lambda w: connection_error(OSError(_hers(w)))), PROVIDER_UNREACHABLE),
    "timed": Way(raises(lambda _: timeout_error()), PROVIDER_TIMEOUT),
    "fell": Way(raises(lambda w: RuntimeError(_hers(w))), TOOL_EXCEPTION),
    "unweighed": Way(breaks(lambda h: _type(h, "said"), answers=False), CANCELLED),
    "unresolved": Way(breaks(lambda h: _type(h, "said"), answers=False, after=1), TOOL_EXCEPTION),
    "unsent": Way(breaks(lambda h: _type(h, "still"), answers=False), TOOL_EXCEPTION),
    "unlearned": Way(breaks(lambda h: _type(h, "learns"), answers=True), TOOL_EXCEPTION),
    "unverified": Way(
        breaks(lambda h: (type(h.ela.memory.presences), "of"), answers=True),
        VERIFICATION_FAILED,
        where=MEMORY,
    ),
    "forgotten": Way(meanwhile(_forgets), MEMORY_CODES[Refusal.NOT_WAITING]),
    "stopped": Way(meanwhile(_stops), CANCELLED, where=MEMORY),
    "untaken": Way(meanwhile(_takes_back), MEMORY_CODES[Refusal.NO_YES]),
    # The last: ELA tries it again, and sooner when another call has gone.
    "unmade": Way(
        raises(lambda w: connection_error(httpx2.ConnectError(_hers(w)))), PROVIDER_UNREACHABLE
    ),
}


WORDS = {name: f"zaff{name}" for name in WAYS}


async def test_a_word_is_where_it_may_be_and_nowhere_else(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    seen: dict[str, tuple[str, str]] = {}
    quiet = {"ELA_ANTHROPIC_MAX_RETRIES": "0"}
    async with with_a_model(monkeypatch, tmp_path, **quiet) as (world, client):
        ela = world.ela
        await _opened(ela, monkeypatch)
        for name, way in WAYS.items():
            await ela.memory.say_yes(mark_of(TEXT), "mac")
            with monkeypatch.context() as patched:
                house = House(ela, cast(FakeAnthropic, client), tmp_path, patched)
                if name == "forgotten":
                    says(lambda _: proposed("Ama il mare.", "Amo il mare"))(house, name)
                    await house.learns("Amo il mare.")
                way.gives(house, WORDS[name])
                task = await house.learns(_hers(WORDS[name]))
                seen[name] = (await house.end_of(task), house.holds(WORDS[name]))
        assert client.messages._answers == [], "every answer was asked for"
        for path in ("/tasks", "/audit"):
            said = (await world.client.get(path)).text
            assert [word for word in WORDS.values() if word in said] == [], path

        # Who looks sees: a word where it must not be is found, in each of the places.
        await world.client.post("/tasks", json={"text": "Compra lo zaffcontrol."})
        logging.getLogger("ela.anything").debug("lo %s", "zafflogged")
        assert House(ela, client, tmp_path, monkeypatch).holds("zaffcontrol") == DATABASE

    assert seen == {name: (way.ends, way.where) for name, way in WAYS.items()}
    log, outputs = caplog.text, "".join(capfd.readouterr())
    assert "zafflogged" in log
    assert [word for word in WORDS.values() if word in log or word in outputs] == []


async def test_every_row_that_speaks_of_it_says_ids_and_numbers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What is written of a memory that was born: no key the tool did not declare, and the one
    thing that says which memory it is, is its id."""
    async with with_a_model(monkeypatch, tmp_path) as (world, client):
        await _opened(world.ela, monkeypatch)
        await world.ela.memory.say_yes(mark_of(TEXT), "mac")
        house = House(world.ela, client, tmp_path, monkeypatch)
        says(_full, lambda w: _full(w, topic=w))(house, "zafferanone")
        task = await house.learns(_hers("zafferanone"))
        (step,) = (await world.ela.repository.plan(task.id)).steps
        (done,) = [
            row
            for row in await world.ela.results.for_step(task.id, step.id)
            if row.status is ExecutionStatus.SUCCEEDED
        ]
        (born,) = done.output["born"]
        assert (await world.ela.memory.one(born)).item.memory.phrase == "Non vuole lo zafferanone."
        assert set(done.output) == world.ela.tools.get(step.required_capabilities[0]).output_keys


async def test_what_ela_learns_changes_its_memory_and_its_database_and_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One of the three things that make it LOW (ADR 0088 §6): in the house of ELA, what is not the
    same after it is the files of the memory and the database."""
    async with with_a_model(monkeypatch, tmp_path) as (world, client):
        await _opened(world.ela, monkeypatch)
        await world.ela.memory.say_yes(mark_of(TEXT), "mac")
        house = House(world.ela, client, tmp_path, monkeypatch)
        before = _everything(tmp_path)
        says(_full)(house, "zafferanone")
        assert await house.end_of(await house.learns(_hers("zafferanone"))) == "COMPLETED"
        after = _everything(tmp_path)

        changed = {path for path in before | after if before.get(path) != after.get(path)}
        memory = {path for path in changed if world.ela.settings.memory_dir in path.parents}
        assert memory
        assert {path.name.split("-")[0] for path in changed - memory} == {"ela.db"}


def _everything(house: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in house.rglob("*") if path.is_file()}


async def test_without_the_yes_the_composed_ela_makes_nothing_of_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """**Every method of the door**, on the ELA that is delivered: it refuses, and no task is born,
    nothing is reserved and nothing is asked."""
    async with with_a_model(monkeypatch, tmp_path) as (world, client):
        ela = world.ela
        await _opened(ela, monkeypatch)
        before = _everything(ela.settings.memory_dir)
        source = str(uuid4())
        for name, call in every_method(ela.memory.learning, source).items():
            assert await refused(call) is Refusal.NO_YES, name
        assert await ela.repository.tasks(errands=True) == ()

        # And who walks the tasks, asked by somebody that skips the door: its task ends by itself.
        task = await ela.errands.learn(source)
        await House(ela, client, tmp_path, monkeypatch).ended(task)
        assert (await ela.repository.get(task)).state is TaskState.FAILED
        assert await ela.results.for_step(task, (await ela.repository.plan(task)).steps[0].id) == ()
        kinds = {event.event_type for event in await ela.audit.read(task_id=task)}
        assert AuditEventType.PERMISSION_DECIDED not in kinds
        assert client.messages.calls == []
        assert _everything(ela.settings.memory_dir) == before
