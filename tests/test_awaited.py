"""``tests/awaited.py`` (M9.8, ADR 0094 §1): an event is waited for with a ceiling and a message, an
hour goes by without being waited for, and what a test began ends with it.

No time decides a verdict here either: a short ceiling is given only to what never comes.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from tests.awaited import (
    AN_HOUR,
    CEILING,
    OF_THE_MACHINE,
    TURNS,
    clock_in_hand,
    ended,
    first,
    lasts,
    let_go,
    much_later,
)

SOON = 0.01
"""A ceiling for what never comes: however slow the machine, it is over and nothing came."""


def test_a_duration_that_says_why_is_the_duration() -> None:
    assert lasts(0.5, "it is the subject of what reads it") == 0.5


async def answers(what: Any) -> Any:
    return what


async def test_an_event_that_comes_is_given_as_it_came() -> None:
    came = asyncio.get_running_loop().create_future()
    asyncio.get_running_loop().call_soon(came.set_result, "the event")

    assert await first(came, "the event") == "the event"


async def test_an_event_that_came_in_the_same_turn_as_an_answer_came() -> None:
    event = asyncio.Event()
    event.set()
    command = asyncio.ensure_future(answers("already"))
    await asyncio.wait({command})

    assert await first(event.wait(), "the event", command) is True


async def test_a_command_that_answers_before_the_event_is_said_with_its_answer() -> None:
    command = asyncio.ensure_future(answers("killed at once"))

    with pytest.raises(AssertionError, match="killed at once.* came before this did: the grace"):
        await first(asyncio.Event().wait(), "the grace began", command)


async def test_a_command_that_fails_before_the_event_is_said_with_its_error() -> None:
    async def fails() -> None:
        raise ValueError("the defect")

    command = asyncio.ensure_future(fails())

    with pytest.raises(AssertionError, match="ValueError.'the defect'.* came before this did"):
        await first(asyncio.Event().wait(), "the grace began", command)
    assert isinstance(command.exception(), ValueError)


async def test_an_event_that_never_comes_is_said_by_its_name_and_leaves_nobody_waiting() -> None:
    before = asyncio.all_tasks()
    command = asyncio.ensure_future(asyncio.Event().wait())

    with pytest.raises(AssertionError, match="never came, within 0.01 s: the grace began"):
        await first(asyncio.Event().wait(), "the grace began", command, ceiling=SOON)
    await asyncio.sleep(0)

    assert asyncio.all_tasks() - before == {command}, "and the command is the test's to end"
    assert await let_go(command)


async def test_the_clock_in_hand_goes_on_by_what_it_is_told_and_no_more() -> None:
    """A limit of an hour stands at a minute from its end, and is over when that minute is said."""
    over, moves_on = asyncio.Event(), clock_in_hand()
    asyncio.get_running_loop().call_later(AN_HOUR, over.set)

    moves_on(AN_HOUR - 60)
    for _ in range(3):
        await asyncio.sleep(0)
    assert not over.is_set()

    moves_on(60)
    await first(over.wait(), "the end of the hour")


async def test_the_bound_of_a_whole_test_is_no_nearer_when_the_test_moves_the_clock() -> None:
    """A test that lets two limits go by has moved its clock by more than its own bound: the bound
    is of the seconds that go by for real, and a wait of the test's is over all the same."""
    moves_on = clock_in_hand()
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(CEILING) as bound:
            OF_THE_MACHINE.add(bound)
            try:
                async with asyncio.timeout(CEILING) as a_wait:
                    for _ in range(3):
                        moves_on(CEILING)
                    await asyncio.Event().wait()
            finally:
                OF_THE_MACHINE.discard(bound)
    assert a_wait.expired() and not bound.expired()


async def test_an_hour_later_every_time_of_the_loop_is_over_also_one_taken_by_steps() -> None:
    steps: list[int] = []

    async def gives_up_by_steps() -> str:
        for step in range(300):
            await asyncio.wait({asyncio.ensure_future(event.wait())}, timeout=AN_HOUR / 2)
            steps.append(step)
        return "gave up"

    event = asyncio.Event()
    at_once = asyncio.ensure_future(asyncio.sleep(TURNS * AN_HOUR / 2, "slept"))
    by_steps = asyncio.ensure_future(gives_up_by_steps())
    waits = asyncio.ensure_future(event.wait())

    await much_later()

    assert at_once.done() and at_once.result() == "slept"
    assert by_steps.done() and by_steps.result() == "gave up", f"{len(steps)} steps"
    assert not waits.done(), "who waits for the event is still waiting"
    event.set()
    assert await waits


async def test_a_ceiling_set_after_the_hour_is_counted_as_ever() -> None:
    """The clock stays where it was brought: a ceiling set afterwards does not find itself over."""
    await much_later()
    turns = asyncio.ensure_future(asyncio.wait({asyncio.ensure_future(asyncio.Event().wait())}))

    with pytest.raises(AssertionError, match="never came"):
        await first(asyncio.Event().wait(), "nothing", ceiling=SOON)
    async with asyncio.timeout(AN_HOUR):
        for _ in range(TURNS):
            await asyncio.sleep(0)

    assert not turns.done() and await let_go(turns)


async def test_what_has_ended_is_not_said_however_it_ended() -> None:
    async def fails() -> None:
        raise ValueError("its own")

    failing = asyncio.ensure_future(fails())

    await ended("two of the test's", asyncio.ensure_future(answers(1)), failing)

    assert isinstance(failing.exception(), ValueError), "how it ended is read by who began it"


async def test_what_does_not_end_is_let_go_and_said_and_so_is_the_next() -> None:
    late = [asyncio.ensure_future(asyncio.Event().wait()) for _ in range(2)]

    with pytest.raises(AssertionError, match="the closing did not end within 0.01 s") as said:
        await ended("the closing", *late, ceiling=SOON)

    assert str(said.value).count("<Task pending") == 2
    assert all(one.cancelled() for one in late)


async def test_one_that_swallows_its_cancellation_is_not_waited_for_by_the_loop() -> None:
    """The end of a loop waits for every task of its list (``asyncio.Runner.close``, which ends the
    loop of a test too): one that stays there keeps the test, and the message, for ever."""
    release = asyncio.Event()

    async def swallows() -> None:
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                continue

    stays = asyncio.ensure_future(swallows())
    await asyncio.sleep(0)
    assert stays in asyncio.all_tasks()

    with pytest.raises(AssertionError, match="the question did not end.*swallows"):
        await ended("the question", stays, ceiling=SOON)

    assert not stays.done() and stays not in asyncio.all_tasks()
    release.set()
    await stays
