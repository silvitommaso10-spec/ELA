"""The only way out of a fence that has one (M14.7, ADR 0083 §4): a few names, one port, no address
that leads into this Mac or its network, and an end to every wait."""

from __future__ import annotations

import io
import itertools
import json
import socket
import sys
import threading
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ela.infrastructure.machine.fences import proxy, way_out
from ela.infrastructure.machine.fences.proxy import Door
from tests.infrastructure.machine.fences.support import WAITED_SECONDS, until
from tests.machines import POSIX, needs
from tests.script_fences import Named

pytestmark = needs(POSIX)

HOST = "api.anthropic.com"
PUBLIC = "160.79.104.10"


class Talk:
    """One client of the proxy, and the server behind it, both ends in this process."""

    def __init__(self, door: Door) -> None:
        self.client, ours = socket.socketpair()
        self.client.settimeout(5)
        self._serving = threading.Thread(target=door.serve, args=(ours,), daemon=True)
        self._serving.start()

    def says(self, text: str) -> bytes:
        self.client.sendall(text.encode())
        return self.client.recv(4096)

    def ends(self) -> None:
        self._serving.join(5)
        assert not self._serving.is_alive()


def door(
    out: io.StringIO,
    *,
    addresses: Sequence[str] = (PUBLIC,),
    server: socket.socket | None = None,
    **seconds: float,
) -> Door:
    def resolve(host: str) -> Sequence[str]:
        if not addresses:
            raise OSError("no such name")
        return addresses

    def connect(address: str) -> socket.socket:
        if server is None:
            raise ConnectionRefusedError
        assert address == addresses[0]
        return server

    return Door((HOST,), out, resolve=resolve, connect=connect, **seconds)


def said(out: io.StringIO) -> list[dict[str, str]]:
    return [json.loads(line) for line in out.getvalue().splitlines()]


def test_a_declared_name_is_reached_and_what_passes_is_not_read() -> None:
    out, (server, behind) = io.StringIO(), socket.socketpair()
    behind.settimeout(5)
    talk = Talk(door(out, server=server))
    assert talk.says(f"CONNECT {HOST}:443 HTTP/1.1\r\nHost: x\r\n\r\n").startswith(b"HTTP/1.1 200")
    talk.client.sendall(b"\x16\x03\x01 sealed")
    assert behind.recv(100) == b"\x16\x03\x01 sealed"
    behind.sendall(b"answer")
    assert talk.client.recv(100) == b"answer"
    talk.client.close()
    talk.ends()
    assert said(out) == [{"host": HOST, "what": "reached"}]


@pytest.mark.parametrize(
    ("request_line", "what"),
    [
        ("CONNECT example.com:443 HTTP/1.1", "not declared"),
        (f"CONNECT {HOST}:80 HTTP/1.1", "not declared"),
        (f"CONNECT {HOST}.evil.example:443 HTTP/1.1", "not declared"),
        ("CONNECT 127.0.0.1:443 HTTP/1.1", "not declared"),
        (f"GET http://{HOST}/ HTTP/1.1", "not CONNECT"),
        ("nonsense", "not a request"),
    ],
)
def test_anything_else_is_refused_and_said(request_line: str, what: str) -> None:
    out = io.StringIO()
    talk = Talk(door(out))
    assert talk.says(f"{request_line}\r\n\r\n").startswith(b"HTTP/1.1 403")
    talk.ends()
    assert [one["what"] for one in said(out)] == [what]


@pytest.mark.parametrize(
    "addresses",
    [("127.0.0.1",), ("192.168.1.20",), ("10.0.0.1",), ("169.254.1.1",), (PUBLIC, "127.0.0.1")],
)
def test_a_name_that_leads_into_this_mac_or_its_network_leads_nowhere(
    addresses: tuple[str, ...],
) -> None:
    out = io.StringIO()
    talk = Talk(door(out, addresses=addresses))
    assert talk.says(f"CONNECT {HOST}:443 HTTP/1.1\r\n\r\n").startswith(b"HTTP/1.1 403")
    talk.ends()
    assert said(out) == [{"host": HOST, "what": "not a public address"}]


@pytest.mark.parametrize("addresses", [(), (PUBLIC,)])
def test_no_network_is_its_own_answer(addresses: tuple[str, ...]) -> None:
    out = io.StringIO()
    talk = Talk(door(out, addresses=addresses))
    assert talk.says(f"CONNECT {HOST}:443 HTTP/1.1\r\n\r\n").startswith(b"HTTP/1.1 502")
    talk.ends()
    assert said(out) == [{"host": HOST, "what": "no network"}]


def test_a_client_that_does_not_finish_its_request_is_let_go() -> None:
    out = io.StringIO()
    talk = Talk(door(out, request_seconds=0.05))
    assert talk.says("CONNECT ").startswith(b"HTTP/1.1 403")
    talk.ends()


def test_and_a_byte_now_and_then_does_not_buy_it_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """**The clock of the proxy is the test's** (M9.12): a second later every time it is read, and
    it is read at every byte. At the thirtieth the request is over, with bytes still to come; one
    that counted again from each byte would read them all, and answer nothing."""
    seconds = itertools.count()
    monkeypatch.setattr(proxy, "time", SimpleNamespace(monotonic=lambda: float(next(seconds))))
    talk = Talk(door(io.StringIO(), request_seconds=30))
    assert talk.says("C" * 60).startswith(b"HTTP/1.1 403")
    talk.ends()


def test_a_request_without_an_end_is_cut_at_its_size() -> None:
    out = io.StringIO()
    talk = Talk(door(out))
    assert talk.says("x" * (proxy.REQUEST_BYTES + 1)).startswith(b"HTTP/1.1 403")
    talk.ends()


def test_a_client_that_goes_away_in_the_middle_is_nobody_s_trouble() -> None:
    talk = Talk(door(io.StringIO()))
    talk.client.sendall(b"CONN")
    talk.client.close()
    talk.ends()


def test_a_tunnel_nobody_uses_is_closed() -> None:
    server, _behind = socket.socketpair()
    talk = Talk(door(io.StringIO(), server=server, idle_seconds=0.05))
    assert talk.says(f"CONNECT {HOST}:443 HTTP/1.1\r\n\r\n").startswith(b"HTTP/1.1 200")
    talk.ends()


def test_what_it_says_has_an_end_and_no_control_characters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(proxy, "NOTES", 2)
    out = io.StringIO()
    one = door(out)
    for name in ("a\x1b[31m", "a\x1b[31m", "b", "c"):
        talk = Talk(one)
        talk.says(f"CONNECT {name}:443 HTTP/1.1\r\n\r\n")
        talk.ends()
    assert [line["host"] for line in said(out)] == ["a[31m:443", "b:443"]


def test_the_real_reading_of_a_name_and_the_real_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The two calls of the system, with the network of the test in their place."""
    asked: list[tuple[object, ...]] = []

    def names(*arguments: object) -> list[tuple[object, ...]]:
        asked.append(arguments)
        return [(0, 0, 0, "", (PUBLIC, 443))]

    monkeypatch.setattr(socket, "getaddrinfo", names)
    monkeypatch.setattr(socket, "create_connection", lambda *one: one)
    assert proxy._resolved(HOST) == [PUBLIC]
    assert asked[0][:3] == (HOST, 443, socket.AF_INET)
    assert proxy._connected(PUBLIC) == ((PUBLIC, 443), proxy.CONNECT_SECONDS)  # type: ignore[comparison-overlap]


class _Listening:
    """The socket the proxy opens, looked at: where it is, and what its first ``accept`` does."""

    def __init__(self, falls: int = 0) -> None:
        self.at: list[tuple[str, int]] = []
        self._falls, self._open = falls, socket.create_server

    def __call__(self, address: tuple[str, int], **how: Any) -> Any:
        real = self._open(address, **how)
        self.at.append(real.getsockname()[:2])
        outer = self

        class Door:
            def accept(self) -> Any:
                if outer._falls:
                    outer._falls -= 1
                    raise ConnectionAbortedError
                return real.accept()

            def __getattr__(self, name: str) -> Any:
                return getattr(real, name)

        return Door()


def test_one_that_goes_away_before_it_is_let_in_does_not_shut_the_door(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """More times than there are places: each one that fell has given its place back."""
    listening = _Listening(falls=proxy.CLIENTS + 1)
    monkeypatch.setattr(socket, "create_server", listening)
    monkeypatch.setattr(proxy, "REST_SECONDS", 0.0)
    out = io.StringIO()

    class Input(io.BytesIO):
        def read(self, size: int | None = -1) -> bytes:
            with socket.create_connection(("127.0.0.1", int(out.getvalue())), 5) as client:
                client.sendall(b"CONNECT example.com:443 HTTP/1.1\r\n\r\n")
                assert client.recv(100).startswith(b"HTTP/1.1 403")
            return b""

    proxy.main([HOST], input_=Input(), out=_FirstLine(out))


def test_the_program_listens_on_this_mac_alone_and_ends_with_its_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    listening = _Listening()
    monkeypatch.setattr(socket, "create_server", listening)
    out = io.StringIO()

    class Input(io.BytesIO):
        def read(self, size: int | None = -1) -> bytes:
            with socket.create_connection(("127.0.0.1", int(out.getvalue()))) as client:
                client.sendall(b"CONNECT example.com:443 HTTP/1.1\r\n\r\n")
                assert client.recv(100).startswith(b"HTTP/1.1 403")
            return b"" if self.tell() else super().read(size)

    typed = Input(b"x")
    proxy.main([HOST], input_=typed, out=_FirstLine(out))
    assert listening.at == [("127.0.0.1", int(out.getvalue()))]


def test_when_its_input_ends_it_lets_nobody_else_in(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whoever lets the clients in ends too, and is waited for here. A socket that is closed wakes
    who waits on it on a Mac and not on Linux, where the program ends without it: the door of this
    test is the Mac's on every system."""
    closed = threading.Event()

    class Door:
        def getsockname(self) -> tuple[str, int]:
            return ("127.0.0.1", 4100)

        def fileno(self) -> int:
            return -1 if closed.is_set() else 7

        def accept(self) -> Any:
            assert closed.wait(WAITED_SECONDS)
            raise OSError(9, "Bad file descriptor")

        def close(self) -> None:
            closed.set()

    monkeypatch.setattr(socket, "create_server", lambda address, **how: Door())
    before = set(threading.enumerate())
    proxy.main([HOST], input_=io.BytesIO(b"x"), out=io.StringIO())
    for one in set(threading.enumerate()) - before:
        one.join(WAITED_SECONDS)
        assert not one.is_alive()


class _FirstLine(io.StringIO):
    """The proxy's output: its first line, the port, goes to ``port``."""

    def __init__(self, port: io.StringIO) -> None:
        super().__init__()
        self._port = port

    def write(self, text: str) -> int:
        if text.strip().isdigit():
            return self._port.write(text)
        return super().write(text)


async def test_ela_starts_it_alone_and_ends_it(script_may: Named) -> None:
    async with way_out.way_out((HOST,)) as out:
        script_may.connect("127.0.0.1", out.port, why="the proxy this test started")
        assert out.url == f"http://127.0.0.1:{out.port}"
        with socket.create_connection(("127.0.0.1", out.port), 5) as client:
            client.sendall(b"CONNECT example.com:443 HTTP/1.1\r\n\r\n")
            assert client.recv(100).startswith(b"HTTP/1.1 403")
        await until(lambda: out.refused, "what the proxy refused")
        assert out.refused == ["example.com:443 (not declared)"]
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", out.port), 1)


def test_what_is_not_a_line_of_the_proxy_is_not_believed() -> None:
    running = way_out.WayOut(1)
    for line in (b"nonsense\n", b"[]\n", b"{}\n", b'{"host": "x", "what": "reached"}\n'):
        running.note(line)
    assert running.refused == []


async def test_a_proxy_that_does_not_start_is_an_error_and_not_a_wait() -> None:
    program = (sys.executable, "-I", "-c", "print('not a port')")
    with pytest.raises(OSError, match="did not start"):
        async with way_out.way_out((), program=program):
            raise AssertionError("it must not begin")


def test_it_imports_nothing_of_ela() -> None:
    source = Path(proxy.__file__).read_text(encoding="utf-8")
    assert "from ela" not in source and "import ela" not in source
