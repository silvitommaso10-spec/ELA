"""What ELA has just learned, beside the older memories near it (M15.4, criteria 2 and 14; ADR 0088
§5).

Two things are of the code and not of a model: which older ones it is shown, and what a number of
its answer may do. A false model answers here in every way there is, and a memory that is still
true is never lost: at the worst it is in the archive, where the person reads it.
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable
from datetime import date, timedelta
from functools import partial
from itertools import groupby
from pathlib import Path
from typing import Any, Final

import pytest

from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import (
    OUT_FOR,
    MemoryRefused,
    Near,
    Refusal,
    Sure,
    TakenOver,
    form_of_a_secret,
)
from ela.memory.book import MOST_NEAR
from ela.memory.hand import MOST_ALWAYS
from tests.memory.support import GUSTI, World, line_of, proposed
from tests.memory.test_forgotten_while_it_learns import Falls, _falls
from tests.memory.test_nothing_of_the_person_s_is_lost import CannotNow
from tests.memory.test_the_exchange import Hand, Interrupted

TURIN, MILAN = "Vive a Torino.", "Vive a Milano."
SAID: Final = "Ora vivo a Milano, e il martedì ho ceramica."
NEW: Final = proposed(MILAN, "Ora vivo a Milano")
TODAY, YESTERDAY = date(2026, 12, 28), date(2026, 12, 27)


def over(*numbers: object) -> str:
    return json.dumps({"over": numbers})


def near(world: World, memory: str) -> Near:
    return world.book.near(memory, world.clock.now())


def answers(world: World, seen: Near, output: str, finish: str | None = "end_turn") -> Any:
    return world.book.takes_over(
        (seen.new.id, seen.new.seen),
        [(one.id, one.seen) for one in seen.older],
        output,
        finish,
        world.clock.now(),
    )


def refused(does: Callable[[], object]) -> Refusal:
    with pytest.raises(MemoryRefused) as said:
        does()
    return said.value.code


def learned(world: World, text: str = SAID, **more: Any) -> str:
    """What is born of it, and ELA has nothing left to write."""
    return born(world, world.says(text), **more)


def born(world: World, source: str, **more: Any) -> str:
    found = world.learns(source, NEW | more)
    assert found is not None and len(found.born) == 1, found
    return found.born[0]


def phrases(seen: Near) -> list[str]:
    return [one.phrase for one in seen.older]


# What it does -------------------------------------------------------------------------------------


def test_the_one_that_is_over_ends_the_day_before_and_goes_to_the_archive(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(TURIN, "Ama il mare.")
    before = world.used()[TURIN]
    seen = near(world, learned(world))
    assert seen.new.phrase == MILAN and phrases(seen) == [TURIN]

    done = answers(world, seen, over(1))

    assert done == TakenOver((before.id,), unlisted=0, changed=0)
    assert set(world.used()) == {MILAN, "Ama il mare."}
    (old,) = world.archived().values()
    assert old.lasts == YESTERDAY
    assert (old.id, old.phrase, old.day, old.sure) == (before.id, TURIN, before.day, before.sure)
    assert "fino al 2026-12-27" in line_of(world.text(f"archivio/{GUSTI}"), TURIN)
    world.restart()
    assert set(world.used()) == {MILAN, "Ama il mare."} and set(world.archived()) == {TURIN}


def test_learned_days_later_the_older_one_ends_when_the_new_one_was_said(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(TURIN)
    source = world.says(SAID)
    world.later(days=20)
    seen = near(world, born(world, source))
    assert seen.new.day == TODAY
    answers(world, seen, over(1))
    assert world.archived()[TURIN].lasts == YESTERDAY


def test_who_is_set_aside_throws_nothing_away(tmp_path: Path) -> None:
    """It is not in use any more, and it is not the person who took it away."""
    world = World(tmp_path)
    world.remember(TURIN)
    seen = near(world, learned(world))
    waits = world.says("E il giovedì nuoto.")
    answers(world, seen, over(1))
    assert list(world.book.held().sources.waiting) == [waits]


# Which ones it is shown ---------------------------------------------------------------------------


def _rewrites(world: World, phrase: str, old: str, new: str, name: str = GUSTI) -> None:
    """The person changes the second line of one memory."""
    line = line_of(world.text(name), phrase)
    assert old in line
    world.change(f"- {phrase}\n  {line}", f"- {phrase}\n  {line.replace(old, new)}", name)


def test_what_is_read_or_over_or_stopped_is_never_shown(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(TURIN, "Vive a Roma.", "Vive a Genova.", "Vive a Lecce.", "Vive a Bari.")
    stopped = "Vive a Lecce, e il PIN è 4821."
    assert form_of_a_secret(stopped, has_a_key) is not None
    _rewrites(
        world, "Vive a Roma.", "detto da te il 2026-12-28", "letto il 2026-12-20 su una pagina"
    )
    _rewrites(world, "Vive a Genova.", "finché non cambia", "fino al 2026-12-27")
    world.change("Vive a Lecce.", stopped)
    seen = near(world, learned(world))
    assert set(phrases(seen)) == {TURIN, "Vive a Bari."}


TOUCHES: Final[dict[str, Callable[[World, str], object]]] = {
    "it was corrected": lambda world, one: world.book.correct(
        one, "Vive a Torino, in centro.", world.clock.now()
    ),
    "its file was": lambda world, _: world.change("Vive a Torino.", "Vive a Torino, in centro."),
    "its second line was": lambda world, _: world.change("finché non cambia", "per sempre"),
    "it was written": lambda world, _: world.remember("Vive a Roma."),
}


@pytest.mark.parametrize("what", TOUCHES)
def test_what_was_touched_after_it_was_said_is_newer_and_is_not_shown(
    tmp_path: Path, what: str
) -> None:
    """The same day: it is not a day that tells them apart."""
    for touches_first in (True, False):
        world = World(tmp_path / str(touches_first))
        if what != "it was written":
            world.remember(TURIN)
        one = next(iter(world.used().values())).id if world.used() else ""
        if touches_first:
            TOUCHES[what](world, one)
            source = world.says(SAID)
            assert len(near(world, born(world, source)).older) == 1
            continue
        source = world.says(SAID)
        TOUCHES[what](world, one)
        memory = born(world, source)
        assert refused(partial(near, world, memory)) is Refusal.NOTHING_NEAR


def test_what_counts_is_when_it_was_said_and_not_when_it_was_learned(tmp_path: Path) -> None:
    """Two things wait for the month, and the second is learned first."""
    world = World(tmp_path)
    first, second = world.says("Vivo a Torino, di solito."), world.says(SAID)
    late = born(world, second)
    early = born(world, first, phrase=TURIN, quote="Vivo a Torino")
    assert refused(lambda: near(world, early)) is Refusal.NOTHING_NEAR
    assert phrases(near(world, late)) == [TURIN]


def test_the_ones_of_the_same_words_are_not_beside_each_other(tmp_path: Path) -> None:
    world = World(tmp_path)
    found = world.learns(world.says(SAID), NEW, proposed("Vive da solo.", "vivo"))
    assert found is not None and len(found.born) == 2
    for one in found.born:
        assert refused(lambda one=one: near(world, one)) is Refusal.NOTHING_NEAR


def test_only_what_ela_learned_and_nobody_touched_is_put_beside_the_others(tmp_path: Path) -> None:
    """A line written by hand asks nothing of a model; and what was learned is asked once, by the
    ELA that learned it."""
    world = World(tmp_path)
    by_hand = world.remember(TURIN, "Vive a Roma.")[TURIN].id
    assert refused(lambda: near(world, by_hand)) is Refusal.CHANGED
    assert refused(lambda: near(world, "k7m2p4qd")) is Refusal.CHANGED
    touched = learned(world)
    near(world, touched)
    world.change(MILAN, "Vive a Milano, in centro.")
    assert refused(lambda: near(world, touched)) is Refusal.CHANGED
    other = learned(world, "Ora vivo a Bari.", phrase="Vive a Bari.", quote="Ora vivo a Bari")
    near(world, other)
    world.restart()
    assert refused(lambda: near(world, other)) is Refusal.CHANGED


def test_one_that_is_not_in_use_any_more_has_nothing_near(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(TURIN)
    memory = learned(world)
    world.take_away(MILAN)
    assert refused(lambda: near(world, memory)) is Refusal.CHANGED


CITY = "dove vivi"


def _with_entry(world: World, *cities: str, entry: str = CITY) -> None:
    for city in cities:
        world.add(
            f"- Sta in {city}.\n  detto da te il 2026-12-{10 + len(city)} · finché non cambia · "
            f"lo so\n  riempie «{entry}»"
        )
    world.look()


def test_first_the_ones_that_say_the_same_then_the_ones_that_answer_the_same(
    tmp_path: Path,
) -> None:
    """At most eight: whoever says the same words has the first places, and of the ones that answer
    the same thing the last ones said come first."""
    world = World(tmp_path)
    alike = [f"Vive con {n} gatti." for n in range(1, 6)]
    world.remember(*alike)
    _with_entry(world, "Asti", "Lecce", "Genova", "Palermo")
    _with_entry(world, "Ferrara", entry="come chiamarti")
    memory = learned(world, topic="Chi sei", fills=CITY)
    seen = near(world, memory)
    assert len(seen.older) == MOST_NEAR
    assert set(phrases(seen)[:5]) == set(alike)
    assert phrases(seen)[5:] == ["Sta in Palermo.", "Sta in Genova.", "Sta in Lecce."]


def test_a_memory_that_answers_nothing_has_not_the_others_that_answer_nothing_near(
    tmp_path: Path,
) -> None:
    world = World(tmp_path)
    world.remember("Ama il mare.")
    memory = learned(world)
    assert refused(lambda: near(world, memory)) is Refusal.NOTHING_NEAR


KNOWN, THINK, UNRELIABLE = Sure
MAY_TAKE_ITS_PLACE: Final = {
    (KNOWN, KNOWN),
    (KNOWN, THINK),
    (KNOWN, UNRELIABLE),
    (THINK, THINK),
    (THINK, UNRELIABLE),
    (UNRELIABLE, UNRELIABLE),
}
"""The grade of the new one, and that of the older one."""


@pytest.mark.parametrize("older", Sure)
@pytest.mark.parametrize("new", Sure)
def test_who_is_less_sure_does_not_take_the_place_of_who_is_surer(
    tmp_path: Path, new: Sure, older: Sure
) -> None:
    """«Lavora a Milano», deduced, and «vive a Torino», said: a belief decides nothing. Whether it
    is near by its words or by what it answers. **No model may propose the last grade**: here it is
    given to the new one by hand, so that the order is looked at whole."""
    world = World(tmp_path)
    world.remember(TURIN)
    _with_entry(world, "Asti")
    for one in (TURIN, "Sta in Asti."):
        _rewrites(world, one, KNOWN, older)
    world.look()
    memory = learned(world, topic="Chi sei", fills=CITY, sure=min(new, THINK, key=[*Sure].index))
    if new is UNRELIABLE:
        sources = world.book.held().sources
        turn = sources.learned[memory]
        _rewrites(world, MILAN, THINK, new, name="chi-sei.md")
        world.look()
        sources.was_learned(memory, turn)
    used = world.used()
    assert (used[MILAN].sure, used[TURIN].sure, used["Sta in Asti."].sure) == (new, older, older)

    if (new, older) in MAY_TAKE_ITS_PLACE:
        assert set(phrases(near(world, memory))) == {TURIN, "Sta in Asti."}
    else:
        assert refused(lambda: near(world, memory)) is Refusal.NOTHING_NEAR


def test_with_more_than_eight_that_say_the_same_the_nearest_are_shown(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(*(f"Vive con {n} gatti, e sono tanti." for n in range(12)), TURIN)
    seen = near(world, learned(world))
    assert len(seen.older) == MOST_NEAR and phrases(seen)[0] == TURIN


# What a number may do -----------------------------------------------------------------------------


def test_a_number_that_is_of_none_of_them_does_nothing(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(TURIN)
    seen = near(world, learned(world))
    before = world.text()
    assert answers(world, seen, over(0, 2, -1, 99)) == TakenOver((), unlisted=4, changed=0)
    assert world.text() == before and set(world.used()) == {TURIN, MILAN}
    done = answers(world, seen, over(7, 1, 1))
    assert (len(done.over), done.unlisted) == (1, 1)


@pytest.mark.parametrize(
    "said",
    ["", "1", '{"over": "1"}', '{"over": [true]}', '{"over": [1], "why": "x"}', '{"over": [1.0]}'],
)
def test_an_answer_nobody_can_read_does_nothing(tmp_path: Path, said: str) -> None:
    world = World(tmp_path)
    world.remember(TURIN)
    seen = near(world, learned(world))
    assert answers(world, seen, said) is None
    assert answers(world, seen, over(1), finish="max_tokens") is None
    assert set(world.used()) == {TURIN, MILAN}


def test_a_number_is_of_the_one_that_had_it(tmp_path: Path) -> None:
    world = World(tmp_path)
    world.remember(TURIN, "Vive a Roma.", "Vive a Bari.")
    seen = near(world, learned(world))
    _, second, _ = seen.older
    done = answers(world, seen, over(2))
    assert done.over == (second.id,) and set(world.archived()) == {second.phrase}


def test_where_ela_cannot_write_it_says_so_and_sets_nothing_aside(tmp_path: Path) -> None:
    """And where it can again, it asks the disk before saying no."""
    files: list[CannotNow] = []

    def through(inner: Any) -> CannotNow:
        files.append(CannotNow(inner, Hand()))
        files[-1].can = True
        return files[-1]

    world = World(tmp_path, through=through)
    world.remember(TURIN)
    seen = near(world, learned(world))
    files[-1].can, world.book._refuses = False, Refusal.CANNOT_WRITE
    assert refused(lambda: answers(world, seen, over(1))) is Refusal.CANNOT_WRITE
    assert set(world.used()) == {TURIN, MILAN}
    files[-1].can = True
    assert len(answers(world, seen, over(1)).over) == 1
    assert set(world.used()) == {MILAN}


def test_an_older_one_that_changed_since_stays_as_it_is(tmp_path: Path) -> None:
    world = World(tmp_path)
    used = world.remember(TURIN, "Vive a Roma.", "Vive a Bari.")
    seen = near(world, learned(world))
    world.change("Vive a Roma.", "Vive a Roma, in centro.")
    world.book.forget([used["Vive a Bari."].id], world.clock.now())
    done = answers(world, seen, over(1, 2, 3))
    assert (done.over, done.changed) == ((used[TURIN].id,), 2)
    assert set(world.used()) == {MILAN, "Vive a Roma, in centro."}


def _forgets(world: World, memory: str) -> None:
    world.book.forget([memory], world.clock.now())


CHANGES: Final[dict[str, Callable[[World, str], object]]] = {
    "it was forgotten": _forgets,
    "it was taken away": lambda world, _: world.take_away(MILAN),
    "it was corrected": lambda world, one: world.book.correct(
        one, "Vive a Milano, in centro.", world.clock.now()
    ),
    "its quote was taken away": lambda world, _: world.change(": «Ora vivo a Milano»", ""),
}


@pytest.mark.parametrize("what", CHANGES)
def test_where_the_new_one_is_not_what_it_was_nothing_is_set_aside(
    tmp_path: Path, what: str
) -> None:
    world = World(tmp_path)
    world.remember(TURIN)
    seen = near(world, learned(world))
    stands = {one.id: one.seen for one in (seen.new, *seen.older)}
    world.book.stand(stands)
    CHANGES[what](world, seen.new.id)
    assert refused(lambda: answers(world, seen, over(1))) is Refusal.CHANGED
    assert refused(lambda: world.book.stand(stands)) is Refusal.CHANGED
    assert TURIN in world.used() and world.archived() == {}


def test_one_more_than_ela_keeps_in_front_has_its_neighbours_too(tmp_path: Path) -> None:
    """It is written without «sempre davanti», and it is what the person has just said all the
    same."""
    world = World(tmp_path)
    world.remember(TURIN)
    for one in range(MOST_ALWAYS):
        world.add(f"- Numero {one}.\n  sempre davanti")
    assert sum(one.use.always for one in world.used().values()) == MOST_ALWAYS
    new = learned(world, always=True)
    assert not world.used()[MILAN].use.always
    assert phrases(near(world, new)) == [TURIN]


def test_one_that_was_forgotten_does_not_leave_also_if_the_disk_says_no_then(
    tmp_path: Path,
) -> None:
    """The id is in the state and the block still in its file: its words may not leave any more."""

    def full() -> None:
        raise OSError("disk full")

    world, hand, seen = _beside(tmp_path / "count")
    hand.arm(-1, lambda: None)
    hand.moment = -1
    world.book.forget([seen.older[0].id], world.clock.now())
    seen_at = set()
    for at in range(hand.moment + 1):
        world, hand, seen = _beside(tmp_path / str(at))
        (old,) = seen.older
        hand.arm(at, full)
        with contextlib.suppress(OSError):
            world.book.forget([old.id], world.clock.now())
        stand = partial(world.book.stand, {old.id: old.seen})
        if world.book.forgotten(old.id):
            assert refused(stand) is Refusal.CHANGED, at
        else:
            stand()
        seen_at.add(world.book.forgotten(old.id))
    assert seen_at == {False, True}


# The hand and a fall, at every moment ---------------------------------------------------------


def test_a_fall_while_it_is_asked_leaves_both(tmp_path: Path) -> None:
    """What was learned stays; and it is not asked again, because who is newer than whom was known
    to the process that heard it."""
    world = World(tmp_path)
    world.remember(TURIN)
    seen = near(world, learned(world))
    world.restart()
    assert refused(lambda: near(world, seen.new.id)) is Refusal.CHANGED
    assert set(world.used()) == {TURIN, MILAN} and world.archived() == {}


def _beside(root: Path, *more: str) -> tuple[World, Hand, Near]:
    """The new one in a file, and the older one in another."""
    hand = Hand()
    world = World(root, through=lambda files: Interrupted(files, hand))
    world.remember(TURIN, *more)
    seen = near(world, learned(world, topic="Le giornate"))
    world.later(seconds=OUT_FOR.total_seconds())
    return world, hand, seen


def _moments(root: Path) -> int:
    world, hand, seen = _beside(root)
    hand.arm(-1, lambda: None)
    hand.moment = -1
    answers(world, seen, over(1))
    return hand.moment + 1


def test_a_fall_while_it_is_set_aside_loses_neither(tmp_path: Path) -> None:
    """At the next start the older one is in use or in the archive, and it is there once."""
    places = set()
    for at in range(_moments(tmp_path / "count")):
        world, hand, seen = _beside(tmp_path / str(at))
        hand.arm(at, _falls)
        with pytest.raises(Falls):
            answers(world, seen, over(1))
        hand.arm(-1, lambda: None)
        world.restart()
        world.later(seconds=OUT_FOR.total_seconds())
        used, archived = set(world.used()), set(world.archived())
        assert MILAN in used and ((TURIN in used) is not (TURIN in archived)), at
        places.add(TURIN in archived)
        assert world.book.overview(world.clock.now()).absent == ()
        assert len(_blocks(world, seen.older[0].id)) == 1, at
        assert world.book.overview(world.clock.now()).strange == (), at
    assert places == {True, False}


def _blocks(world: World, identifier: str) -> list[str]:
    """Every file with a block of that id, once for each."""
    return [
        one.name
        for one in sorted(world.folder.rglob("*.md"))
        for _ in range(one.read_text(encoding="utf-8").count(identifier))
    ]


def test_a_save_while_it_is_set_aside_leaves_one_of_it(tmp_path: Path) -> None:
    """The person writes another line in the file the older one is going out of."""
    for at in range(_moments(tmp_path / "count")):
        world, hand, seen = _beside(tmp_path / str(at))
        hand.arm(at, lambda world=world: world.add("- Ama il mare."))  # type: ignore[misc]
        done = answers(world, seen, over(1))
        hand.arm(-1, lambda: None)
        assert done is not None and done.over == (seen.older[0].id,), at
        world.later(seconds=OUT_FOR.total_seconds())
        assert set(world.used()) == {MILAN, "Ama il mare."}, at
        assert set(world.archived()) == {TURIN}, at
        assert _blocks(world, seen.older[0].id) == [GUSTI], at
        assert world.book.overview(world.clock.now()).strange == (), at


def test_a_hand_that_takes_the_new_one_away_meanwhile_wins(tmp_path: Path) -> None:
    """**As long as ELA has written nothing**: then the older one stays in use, because nothing
    took its place. Whatever else there is in use, and **also after the new one was looked at**:
    between that look and the writing there is another."""
    ends = []
    for at in range(_moments(tmp_path / "count")):
        world, hand, seen = _beside(tmp_path / str(at), "Ama il mare.")
        file = next(one.file for one in world.book.in_use() if one.memory.phrase == MILAN)
        hand.arm(at, lambda world=world, file=file: world.take_away(MILAN, name=file))  # type: ignore[misc]
        try:
            done = answers(world, seen, over(1))
        except MemoryRefused as said:
            assert said.code is Refusal.CHANGED
            done = None
        hand.arm(-1, lambda: None)
        stays = TURIN in world.used()
        assert stays is not (TURIN in world.archived()), at
        assert stays is not (done is not None and bool(done.over)), at
        ends.append("refused" if done is None else "given up" if stays else "over")
    assert [one for one, _ in groupby(ends)] == ["refused", "given up", "over"]


def test_the_months_that_go_by_change_nothing_of_it(tmp_path: Path) -> None:
    """What is over is over for good: nothing brings it back but the person."""
    world = World(tmp_path)
    world.remember(TURIN)
    answers(world, near(world, learned(world)), over(1))
    world.later(seconds=timedelta(days=90).total_seconds())
    assert set(world.used()) == {MILAN}
