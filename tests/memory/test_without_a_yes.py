"""Without the yes of the person nothing is learned (M15.4, criterion 9; ADR 0088 §7).

The door is looked at whole: **every public method of** :class:`~ela.memory.Learning` is called
without a yes, and a method somebody adds tomorrow without it falls here by itself.
"""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from ela.infrastructure.machine import DiskMemoryFiles
from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import OUT_FOR, Learning, MemoryRefused, MemoryRoom, Refusal, Standing
from ela.memory.the_yes import TEXT, mark_of
from ela.ports import MemoryYes
from ela.testing.fakes import (
    FakeClock,
    FakeIdGenerator,
    FakeMemoryIdentity,
    FakeMemoryYesStore,
)
from tests.memory.support import NOON, answer, proposed

TODAY = mark_of(TEXT)
SAID = "Non sopporto il coriandolo."
WORD = "coriandolo"
TASTE = proposed("Non vuole il coriandolo.", "Non sopporto il coriandolo")


class House:
    def __init__(self, root: Path) -> None:
        self.folder = root / "memoria"
        self.identity = FakeMemoryIdentity()
        self.yeses = FakeMemoryYesStore()
        self.clock = FakeClock(NOON)
        self.ids = FakeIdGenerator()
        self.room = self.another()

    def another(self) -> MemoryRoom:
        """The next start, on the same folder and the same database."""
        return MemoryRoom(
            self.folder,
            DiskMemoryFiles(self.folder),
            self.identity,
            self.yeses,
            clock=self.clock,
            ids=self.ids,
            has_a_key=has_a_key,
            show=self._show,
        )

    async def _show(self, folder: Path) -> bool:
        return True

    @property
    def learning(self) -> Learning:
        return self.room.learning

    async def restart(self) -> None:
        self.clock.advance(OUT_FOR)
        await self.room.close()
        self.room = self.another()
        await self.room.begin()

    async def says_yes(self, text: str = TODAY) -> None:
        await self.room.say_yes(text, "mac")

    async def numbers(self) -> tuple[int, int, int, int]:
        """How many there are, wait, were lost and were thrown away."""
        seen = await self.room.overview()
        assert seen is not None
        return seen.total, seen.waiting, seen.lost, seen.thrown


@asynccontextmanager
async def house(root: Path) -> AsyncIterator[House]:
    made = House(root)
    await made.room.begin()
    await made.room.open()
    try:
        yield made
    finally:
        made.clock.advance(OUT_FOR)
        await made.room.close()


def every_method(learning: Learning, source: str) -> dict[str, Callable[[], object]]:
    """Each called as who has the door calls it. The list is the class's, and not of this test."""
    given = {
        "text": SAID,
        "source": source,
        "output": answer(TASTE),
        "finish": "end_turn",
        "memory": "k7m2p4qd",
        "these": {"k7m2p4qd": "0" * 16},
        "new": ("k7m2p4qd", "0" * 16),
        "older": [("b3n8x1vt", "0" * 16)],
    }
    found = {}
    for name, method in inspect.getmembers(learning, callable):
        if not name.startswith("_"):
            asked = {one: given[one] for one in inspect.signature(method).parameters}
            found[name] = lambda method=method, asked=asked: method(**asked)
    return found


async def refused(call: Callable[[], object]) -> Refusal:
    with pytest.raises(MemoryRefused) as said:
        done = call()
        if isinstance(done, Awaitable):
            await done
    return said.value.code


async def _all_refuse(one: House, source: str) -> None:
    before = {path: path.read_bytes() for path in one.folder.rglob("*") if path.is_file()}
    methods = every_method(one.learning, source)
    assert {"hears", "said", "still", "learns", "near", "stand", "takes_over"} <= set(methods)
    for name, call in methods.items():
        assert await refused(call) is Refusal.NO_YES, name
    after = {path: path.read_bytes() for path in one.folder.rglob("*") if path.is_file()}
    assert after == before
    assert (await one.numbers())[:2] == (0, 0)


NOT_A_YES = {
    "nobody said anything": [],
    "it was taken back": [(True, TODAY), (False, TODAY)],
    "it was to other words": [(True, mark_of(TEXT + "."))],
    "it was to today's, and then to others": [(True, TODAY), (True, "0" * 16)],
}


@pytest.mark.parametrize("why", NOT_A_YES)
async def test_without_a_yes_to_the_words_of_today_every_method_refuses(
    tmp_path: Path, why: str
) -> None:
    async with house(tmp_path) as one:
        one.yeses.said = [
            MemoryYes(given=given, text=text, by="mac", at=NOON) for given, text in NOT_A_YES[why]
        ]
        await one.restart()
        await _all_refuse(one, "a-source")


async def test_with_a_yes_what_is_said_is_learned_and_a_start_remembers_it(tmp_path: Path) -> None:
    async with house(tmp_path) as one:
        await one.says_yes()
        await one.restart()
        source = await one.learning.hears(SAID)
        assert (await one.learning.said(source)).text == SAID
        one.learning.still(source)
        assert await one.numbers() == (0, 1, 0, 0)
        found = await one.learning.learns(source, answer(TASTE), "end_turn")
        assert found is not None and len(found.born) == 1
        assert await one.numbers() == (1, 0, 0, 0)
        assert one.yeses.said == [MemoryYes(given=True, text=TODAY, by="mac", at=NOON)]


async def test_taken_back_it_stops_at_every_step(tmp_path: Path) -> None:
    """What waits is thrown away, and what had left teaches nothing when it comes back: not even
    with a yes given again in between."""
    async with house(tmp_path) as one:
        await one.says_yes()
        sent, waits = await one.learning.hears(SAID), await one.learning.hears("Amo il mare.")
        one.learning.still(sent)
        await one.room.take_back_the_yes(TODAY, "phone")
        await _all_refuse(one, sent)
        assert await one.numbers() == (0, 0, 0, 2)
        assert not one.yeses.said[-1].given
        await one.says_yes()
        for source in (sent, waits):
            call = lambda source=source: one.learning.learns(source, answer(TASTE), "end_turn")  # noqa: E731
            assert await refused(call) is Refusal.NOT_WAITING
            assert await refused(lambda source=source: one.learning.still(source)) is (
                Refusal.NOT_WAITING
            )
        assert (await one.numbers())[0] == 0
        assert WORD not in repr(one.room._book)


async def test_what_was_asked_before_it_was_taken_back_sets_nothing_aside(tmp_path: Path) -> None:
    """Of the second call too: a yes given again is for what is asked from then on."""
    async with house(tmp_path) as one:
        await one.says_yes()
        first = await one.learning.hears(SAID)
        assert await one.learning.learns(first, answer(TASTE), "end_turn") is not None
        source = await one.learning.hears("Adesso il coriandolo lo voglio.")
        now = proposed("Vuole il coriandolo.", "Adesso il coriandolo lo voglio")
        found = await one.learning.learns(source, answer(now), "end_turn")
        assert found is not None
        seen = await one.learning.near(found.born[0])
        new, older = (seen.new.id, seen.new.seen), [(one.id, one.seen) for one in seen.older]
        over = lambda: one.learning.takes_over(new, older, '{"over": [1]}', "end_turn")  # noqa: E731
        await one.room.take_back_the_yes(TODAY, "phone")
        await one.says_yes()
        assert await refused(over) is Refusal.CHANGED
        assert await refused(lambda: one.learning.near(found.born[0])) is Refusal.CHANGED
        assert await one.numbers() == (2, 0, 0, 0)


async def test_a_yes_whose_taking_back_was_not_written_is_taken_back_now(tmp_path: Path) -> None:
    """The database says no: nothing is learned from there on, and who asked is told."""

    class Broken(FakeMemoryYesStore):
        async def add(self, said: MemoryYes) -> None:
            if not said.given:
                raise OSError("disk full")
            await super().add(said)

    async with house(tmp_path) as one:
        one.room._yeses = Broken()
        await one.says_yes()
        source = await one.learning.hears(SAID)
        with pytest.raises(OSError, match="disk full"):
            await one.room.take_back_the_yes(TODAY, "mac")
        await _all_refuse(one, source)


async def test_a_yes_that_was_not_written_is_not_one(tmp_path: Path) -> None:
    class Broken(FakeMemoryYesStore):
        async def add(self, said: MemoryYes) -> None:
            raise OSError("disk full")

    async with house(tmp_path) as one:
        one.room._yeses = Broken()
        with pytest.raises(OSError, match="disk full"):
            await one.says_yes()
        await _all_refuse(one, "a-source")


async def test_a_start_that_cannot_ask_for_the_yes_has_none(tmp_path: Path) -> None:
    """There was one, and the database does not answer: until it does, nobody said yes."""

    class Broken(FakeMemoryYesStore):
        async def last(self) -> MemoryYes | None:
            raise OSError("the database does not answer")

    async with house(tmp_path) as one:
        await one.says_yes()
        await one.learning.hears(SAID)
        one.clock.advance(OUT_FOR)
        await one.room.close()
        one.yeses = Broken()
        one.room = one.another()
        with pytest.raises(OSError, match="does not answer"):
            await one.room.begin()
        await _all_refuse(one, "a-source")


async def test_without_a_memory_there_is_nothing_to_learn_in(tmp_path: Path) -> None:
    """A yes is not a folder: that one is born when the person opens it."""
    one = House(tmp_path)
    await one.room.begin()
    await one.says_yes()
    methods = every_method(one.learning, "a-source")
    each = {name: await refused(call) for name, call in methods.items()}
    assert each.pop("still") is each.pop("loses") is Refusal.NOT_WAITING
    assert each.pop("stand") is Refusal.CHANGED
    assert set(each.values()) == {Refusal.NOT_YET}
    await one.room.take_back_the_yes(TODAY, "mac")
    assert await refused(methods["hears"]) is Refusal.NO_YES
    await one.room.close()


async def test_a_memory_that_was_closed_is_not_opened_again(tmp_path: Path) -> None:
    """ELA is stopping, and an answer comes back now: it is not written by nobody's leave."""
    async with house(tmp_path) as one:
        await one.says_yes()
        source = await one.learning.hears(SAID)
        before = {path: path.read_bytes() for path in one.folder.rglob("*") if path.is_file()}
        one.clock.advance(OUT_FOR)
        await one.room.close()
        call = lambda: one.learning.learns(source, answer(TASTE), "end_turn")  # noqa: E731
        assert await refused(call) is Refusal.CLOSED
        assert await refused(lambda: one.learning.still(source)) is Refusal.NOT_WAITING
        assert await refused(lambda: one.room.search("mare", archive=False)) is Refusal.CLOSED
        assert await one.room.overview() is None
        assert one.room.standing is Standing.CLOSED
        assert one.room.why == "ELA si sta chiudendo"
        after = {path: path.read_bytes() for path in one.folder.rglob("*") if path.is_file()}
        assert after == before


def test_one_word_changed_is_another_text() -> None:
    assert mark_of(TEXT) == mark_of(f"{TEXT}") == TODAY
    assert mark_of(TEXT.replace("30 giorni", "31 giorni")) != TODAY


def test_a_text_has_the_mark_it_had() -> None:
    """It is in the database beside every yes: made in another way, it takes them all back."""
    assert mark_of("Un testo.") == "5b717354f02c6801"  # pragma: allowlist secret


@pytest.mark.parametrize(
    "said",
    [
        "Anthropic",
        "le altre persone di cui parli, che non hanno detto di sì",
        "entro 30 giorni",
        "fino a due anni",
        "fino a sette",
        "nessun argomento è escluso",
        "scritti in chiaro",
        "Un segreto detto a parole può sfuggirle",
        "«Mai fuori dal Mac» non si può avere",
        "Quanto costa",
        "Il sì lo ritiri quando vuoi",
    ],
)
def test_the_page_says_what_the_specification_wants_it_to(said: str) -> None:
    """M15.4 §9: which provider, which words, how long, and what can go wrong."""
    assert said in TEXT
