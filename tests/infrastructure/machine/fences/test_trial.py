"""The trial server of a project (M14.7, ADR 0084 §5): where it listens is asked of the system
before anybody goes there and while it is up, and nothing it says of itself is believed."""

from __future__ import annotations

import asyncio
import socket
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest

from ela.infrastructure.machine.fences import trial as module
from ela.infrastructure.machine.fences.ears import End
from ela.infrastructure.machine.fences.trial import PORTS, Trial, free_port
from ela.infrastructure.machine.launcher import Halt
from ela.ports import Captured, Ending, Ran
from tests.infrastructure.machine.fences.support import NEVER, until

HERE, OURS = "127.0.0.1", 7


class Shop:
    """The server as something the test ends, and the processes that are of it."""

    def __init__(self) -> None:
        self.served: list[tuple[str, int]] = []
        self.ended: list[int] = []
        self.ends: asyncio.Future[Ran] = asyncio.get_running_loop().create_future()

    async def serve(self, line: str, stop: Halt, port: int, **how: Any) -> Ran:
        assert how == {"seconds": module.STAYS_SECONDS, "tail": module.TOLD_BYTES}
        self.served.append((line, port))
        stopped = asyncio.ensure_future(stop.stopped())
        await asyncio.wait({stopped, self.ends}, return_when=asyncio.FIRST_COMPLETED)
        stopped.cancel()
        self.ended.append(port)
        return self.ends.result() if self.ends.done() else Ran(Ending.STOPPED)

    def is_the_server(self, pid: int) -> bool:
        return pid == OURS


class Ears:
    """What the system says, look by look, and the last answer again: who listens, or — with
    ``False`` — who has a connection there."""

    def __init__(self, *said: tuple[Any, ...] | None) -> None:
        self.said = list(said)
        self.looks = 0

    async def __call__(self, port: int) -> tuple[End, ...]:
        self.looks += 1
        await asyncio.sleep(0)  # a real look lets the server begin
        one = self.said.pop(0) if len(self.said) > 1 else self.said[0]
        return () if one is None else (End(one[0], f"{one[1]}:{port}", one[2:] != (False,)),)


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LOOK_SECONDS", "WAIT_SECONDS", "WATCH_SECONDS"):
        monkeypatch.setattr(module, name, 0.001)


Makes = Callable[..., Trial]


@pytest.fixture
async def trial() -> AsyncIterator[Makes]:
    made: list[Trial] = []

    def makes(ears: Any, **how: Any) -> Trial:
        made.append(Trial(Shop(), listening=ears, **how))  # type: ignore[arg-type]
        return made[-1]

    yield makes
    for one in made:
        await one.end()


def shop_of(one: Trial) -> Shop:
    return one._shop  # type: ignore[return-value]


async def test_a_server_is_there_when_the_system_says_it_listens(trial: Makes) -> None:
    one = trial(Ears(None, None, (OURS, HERE)))
    assert await one.port() is None and one.line is None
    assert await one.start("npm start", NEVER) is None
    ((line, port),) = shop_of(one).served
    assert (line, one.line) == ("npm start", "npm start")
    assert port in PORTS and await one.port() == port and one.closed() is None
    await one.end()
    assert await one.port() is None and shop_of(one).ended == [port]
    assert one.line == "npm start", "it is what ELA runs again, after the leg is over"
    await one.end()  # twice is nothing


ELSEWHERE = {
    "every address": ((OURS, "*"), "it listens on *:"),
    "the network": ((OURS, "192.0.2.7"), "it listens on 192.0.2.7:"),
    "the other loopback": ((OURS, "[::1]"), "it listens on [::1]:"),
    "a name of the same end": ((OURS, "10.127.0.0.1"), "it listens on 10.127.0.0.1:"),
    "somebody else": ((OURS + 1, HERE), "a program that is not this server listens there"),
    "a connection nobody listens for any more": (
        (OURS, "192.0.2.7", False),
        "somebody reached it at 192.0.2.7:",
    ),
}


@pytest.mark.parametrize("name", ELSEWHERE)
async def test_one_that_is_heard_elsewhere_is_none(trial: Makes, name: str) -> None:
    found, why = ELSEWHERE[name]
    one = trial(Ears(found))
    assert why in str(await one.start("serve", NEVER))
    assert await one.port() is None and one.line is None
    assert len(shop_of(one).ended) == 1


@pytest.mark.parametrize("name", ELSEWHERE)
async def test_one_that_goes_there_later_is_ended_and_it_is_said_once(
    trial: Makes, name: str
) -> None:
    """The kernel lets it: only who looks can tell (the fence knows no address)."""
    found, why = ELSEWHERE[name]
    one = trial(Ears((OURS, HERE), (OURS, HERE), found))
    assert await one.start("serve", NEVER) is None
    await until(lambda: shop_of(one).ended, "the end of the server")
    assert await one.port() is None
    said = str(one.closed())
    assert said.startswith("ELA ended it: ") and why in said
    assert one.closed() is None


@pytest.mark.parametrize(
    "found",
    [None, (8, HERE), (OURS, HERE, False)],
    ids=["nobody", "somebody else", "its last connection"],
)
async def test_a_port_the_server_left_is_not_its_port(
    trial: Makes, monkeypatch: pytest.MonkeyPatch, found: tuple[int, str] | None
) -> None:
    """The process is there, and who watches has not looked again: whoever asks for the port looks
    by itself, because a port that is left is anybody's."""
    monkeypatch.setattr(module, "LOOK_SECONDS", 60.0)
    ears = Ears((OURS, HERE))
    one = trial(ears)
    assert await one.start("serve", NEVER) is None
    await until(lambda: ears.looks >= 2, "the first look of who watches")
    assert await one.port() is not None
    ears.said = [found]
    assert await one.port() is None


async def test_a_look_nobody_can_take_is_a_no(
    trial: Makes, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(_: int) -> Any:
        raise PermissionError("lsof")

    async def hangs(_: int) -> Any:
        await asyncio.Event().wait()

    said = await trial(broken).start("serve", NEVER)
    assert said == "nobody could say who listens there (PermissionError)"
    monkeypatch.setattr(module, "LOOKED_SECONDS", 0.01)
    said = await trial(hangs).start("serve", NEVER)
    assert said == "nobody could say who listens there (TimeoutError)"


def ran(code: int | None, out: bytes = b"", err: bytes = b"", failure: str | None = None) -> Ran:
    ending = Ending.NOT_STARTED if code is None else Ending.EXITED
    said = Captured(b"", out, len(out)), Captured(b"", err, len(err))
    return Ran(ending, code=code, stdout=said[0], stderr=said[1], failure=failure)


@pytest.mark.parametrize(
    ("how", "why"),
    [
        (ran(1, b"building", b"no\x1b[2J module"), "exit 1\nbuilding\nno<U+001B>[2J module"),
        (ran(0), "exit 0"),
        (ran(None, failure="the fence did not hold"), "the fence did not hold"),
        (Ran(Ending.SIGNALLED, signal=9), "signalled"),
    ],
)
async def test_one_that_ends_says_how(trial: Makes, how: Ran, why: str) -> None:
    before = trial(Ears(None))
    shop_of(before).ends.set_result(how)
    said = str(await before.start("serve", NEVER))
    assert said.lower() == f"it ended: {why}".lower()
    after = trial(Ears((OURS, HERE), (OURS, HERE), None))
    assert await after.start("serve", NEVER) is None
    shop_of(after).ends.set_result(how)
    await until(lambda: after._closed, "that it is known")
    assert str(after.closed()).lower() == f"it ended: {why}".lower()
    assert await after.port() is None


async def test_one_that_never_listens_is_ended(trial: Makes) -> None:
    one = trial(Ears(None), seconds=0.02)
    said = await one.start("serve", NEVER)
    assert said == "nobody listened on port $PORT of 127.0.0.1 in 0 seconds"
    assert len(shop_of(one).ended) == 1


async def test_a_second_one_takes_the_place_of_the_first(trial: Makes) -> None:
    ears = Ears((OURS, HERE))
    one = trial(ears)
    assert await one.start("first", NEVER) is None
    assert await one.start("second", NEVER) is None
    shop = shop_of(one)
    assert [line for line, _ in shop.served] == ["first", "second"] and len(shop.ended) == 1
    ears.said = [(OURS, "*")]
    assert "it listens on" in str(await one.start("third", NEVER))
    assert one.line == "second", "the last that listened where it must"


async def test_two_that_are_started_together_are_one_after_the_other(trial: Makes) -> None:
    """A session may ask for two in one turn: both would wait for the one that is up to end, and
    then the first of them would stay up on a port nobody looks at."""
    one = trial(Ears((OURS, HERE)))
    assert await one.start("up", NEVER) is None
    assert await asyncio.gather(one.start("a", NEVER), one.start("b", NEVER)) == [None, None]
    shop = shop_of(one)
    assert [line for line, _ in shop.served] == ["up", "a", "b"]
    assert shop.ended == [port for _, port in shop.served[:2]]
    assert await one.port() == shop.served[2][1] and one.line == "b"
    await one.end()
    assert shop.ended == [port for _, port in shop.served]


async def test_the_stop_of_who_started_it_ends_it(trial: Makes) -> None:
    class Stop:
        def __init__(self) -> None:
            self.now = asyncio.Event()

        async def stopped(self) -> None:
            await self.now.wait()

    stop = Stop()
    one = trial(Ears((OURS, HERE)))
    assert await one.start("serve", stop) is None
    stop.now.set()
    await until(lambda: shop_of(one).ended, "its end")
    await until(lambda: one._closed, "that it is known")
    assert one.closed() == "it ended: stopped"


async def test_a_port_somebody_is_on_is_not_given(monkeypatch: pytest.MonkeyPatch) -> None:
    with socket.create_server((HERE, 0)) as taken:
        port = taken.getsockname()[1]
        monkeypatch.setattr(module, "PORTS", range(port, port + 1))
        assert free_port() is None
        shop = Shop()
        said = await Trial(shop, listening=Ears(None)).start("serve", NEVER)  # type: ignore[arg-type]
        assert said == "no trial port is free on this Mac" and shop.served == []
    assert free_port() == port


def test_a_port_of_another_test_is_not_given_to_this_one(monkeypatch: pytest.MonkeyPatch) -> None:
    """Of the suite and not of ELA's: nobody is on that port yet, and it is taken all the same."""
    of_the_other = module.free_port()
    assert of_the_other in PORTS
    monkeypatch.setattr(module, "PORTS", range(of_the_other, of_the_other + 1))
    assert free_port() == of_the_other and module.free_port() is None


def test_the_ports_are_of_nobody_else() -> None:
    """macOS gives out by itself from 49152 up, Linux from 32768 to 60999: there the kernel may be
    on one of these for a moment, and it is why a port is looked at before it is given."""
    assert PORTS.start > 47_000 and PORTS.stop < 49_152
