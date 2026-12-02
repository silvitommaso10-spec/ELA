"""**A test reaches only the listeners of its own process** (M7.1b): the fence of the socket of
``tests/script_fences.py`` judges every test, not only one with a script of ``scripts/`` on its
stack, in every thread.

Until M7.1b a test without a script that opened a socket with another client than ``httpx`` —
``urllib``, ``http.client``, a socket — was stopped by nothing (answer 34 of M13.17b). The rule, at
the same doors as the scripts' (``connect``, ``connect_ex``, the proactor's ``sock_connect``,
``getaddrinfo``): a listener this process bound and holds passes; **the loopback that is not one is
refused as a closed port** — ``ConnectionRefusedError``, with the address and M7.1b —, so that a
client tries the next address of a name, whatever the order of ``localhost`` (the run of diagnosis
46889567870: ``::1`` first on ubuntu and on Windows); **every other address is the refusal of
M7.1**, ``AssertionError(NO_NETWORK)``; and a name that is not of this machine is never resolved.

**Nothing here reaches the real world with the fence broken**: the listener of another process is
a child of the test, on the loopback; an address outside the loopback, ``192.0.2.1`` (TEST-NET-1),
is given to a door that wraps a recorder, never the real call; the resolver of a name of the world
is a fake.
"""

from __future__ import annotations

import asyncio
import errno
import http.server
import shutil
import socket
import ssl
import subprocess
import threading
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from tests import machines, script_fences
from tests.a_listener_of_another_process import (  # noqa: F401 — the fixture, by its name
    reached_by_another_process,
    the_listener_of_another_process,
)

NO_NETWORK = script_fences.NO_NETWORK
OUTSIDE = ("192.0.2.1", 9)
"""TEST-NET-1 (RFC 5737): an address of documentation, outside the loopback, that routes nowhere."""


class Quiet(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 — the name http.server calls
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args: object) -> None:
        return


@pytest.fixture
def a_listener_of_the_test() -> Iterator[http.server.ThreadingHTTPServer]:
    """A listener this process binds on ``127.0.0.1`` — ours."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def test_a_test_cannot_reach_a_listener_of_another_process(
    a_listener_of_another_process: tuple[int, Path],
) -> None:
    """R1: from the test, without a script, a connection to the listener of a child is refused —
    by the fence and not by the system: the listener reached itself before it said its port, the
    refusal names the address and M7.1b, and another process reaches it after."""
    port, mark = a_listener_of_another_process
    mark.unlink(missing_ok=True)

    with pytest.raises(ConnectionRefusedError) as refused:
        socket.create_connection(("127.0.0.1", port), timeout=10).close()

    assert f"127.0.0.1:{port}" in str(refused.value) and "M7.1b" in str(refused.value)
    assert not mark.exists(), "the test reached the listener of another process"
    reached_by_another_process(port)
    assert mark.exists(), "the listener was there, and another process reached it"


def test_connect_ex_says_a_closed_port_for_a_listener_of_another_process(
    a_listener_of_another_process: tuple[int, Path],
) -> None:
    """R1, the other door: ``connect_ex`` answers with a code, as is its way — the code of a closed
    port —, and connects nothing."""
    port, mark = a_listener_of_another_process
    mark.unlink(missing_ok=True)

    with socket.socket() as one:
        one.settimeout(10)
        answered = one.connect_ex(("127.0.0.1", port))

    assert answered == errno.ECONNREFUSED
    assert not mark.exists(), "the test reached the listener of another process"


def test_a_test_cannot_reach_an_address_outside_the_loopback() -> None:
    """R2: the door of the fence, around a recorder in place of the real call: the refusal of M7.1,
    and the recorder never called — no packet, before and after."""
    recorded: list[Any] = []
    door = script_fences._guarded_connect(lambda sock, address: recorded.append(address))

    with socket.socket() as sock, pytest.raises(AssertionError, match=NO_NETWORK):
        door(sock, OUTSIDE)

    assert recorded == []
    assert getattr(socket.socket.connect, script_fences.GUARDED, False), "the door is installed"


def test_a_test_cannot_ask_the_resolver_for_a_name_of_the_world() -> None:
    """R3: a name that is not of this machine is refused before the resolver; ``localhost`` is
    asked."""
    asked: list[Any] = []

    def resolver(host: Any, *args: Any, **named: Any) -> list[Any]:
        asked.append(host)
        return []

    door = script_fences._guarded_getaddrinfo(resolver)

    with pytest.raises(AssertionError, match=NO_NETWORK):
        door("example.com", 80)
    assert asked == []
    assert door("localhost", 80) == [] and asked == ["localhost"]


def _with_socket(port: int) -> str:
    socket.create_connection(("localhost", port), timeout=10).close()
    return "ok"


def _with_urllib(port: int) -> str:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return "ok" if opener.open(f"http://localhost:{port}/", timeout=10).status == 200 else "no"


def _with_asyncio(port: int) -> str:
    async def opened() -> str:
        _, writer = await asyncio.open_connection("localhost", port)
        writer.close()
        return "ok"

    return asyncio.run(opened())


def _with_anyio(port: int) -> str:
    async def opened() -> str:
        import anyio

        stream = await anyio.connect_tcp("localhost", port)
        await stream.aclose()
        return "ok"

    return asyncio.run(opened())


@pytest.mark.parametrize(
    "client",
    [_with_socket, _with_urllib, _with_asyncio, _with_anyio],
    ids=["socket", "urllib", "asyncio", "anyio"],
)
def test_localhost_reaches_a_listener_of_the_test_whatever_the_order(
    client: Callable[[int], str],
    a_listener_of_the_test: http.server.ThreadingHTTPServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R4: with ``::1`` first — the order of ubuntu and of Windows, here forced — each client
    reaches the listener of the test on ``127.0.0.1``: the loopback that is not ours is a closed
    port, and a client tries the next address."""
    port = a_listener_of_the_test.server_address[1]
    door = socket.getaddrinfo

    def v6_first(host: Any, *args: Any, **named: Any) -> Any:
        found = list(door(host, *args, **named))
        family = args[1] if len(args) > 1 else named.get("family", 0)
        no_v6 = not any(one[0] == socket.AF_INET6 for one in found)
        if host == "localhost" and family in (0, socket.AF_INET6) and no_v6:
            found.insert(0, (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", port, 0, 0)))
        return sorted(found, key=lambda one: one[0] != socket.AF_INET6)

    monkeypatch.setattr(socket, "getaddrinfo", v6_first)
    first = socket.getaddrinfo("localhost", port, 0, socket.SOCK_STREAM)[0][4][0]
    assert first == "::1", "the precondition: ::1 first"

    assert client(port) == "ok"


@machines.needs(machines.OPENSSL, why="the certificate of this test is made with openssl")
def test_a_listener_wrapped_by_ssl_is_still_the_process_s(tmp_path: Path) -> None:
    """R5: ``ssl`` detaches the socket that was bound and wraps its descriptor in another object
    (the measure M4) — the listener of ``test_the_boundary.py`` is one —, and it is still a
    listener of this process."""
    key, cert = tmp_path / "key.pem", tmp_path / "cert.pem"
    openssl = shutil.which("openssl")
    assert openssl is not None
    subprocess.run(  # noqa: S603 — openssl, with a certificate for this test
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1"]
        + ["-subj", "/CN=localhost", "-keyout", str(key), "-out", str(cert)],
        check=True,
        capture_output=True,
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(cert), str(key))
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    trusting = ssl.create_default_context(cafile=str(cert))
    trusting.check_hostname = False
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=trusting)
    )
    try:
        port = server.server_address[1]
        assert opener.open(f"https://127.0.0.1:{port}/", timeout=10).status == 200
    finally:
        server.shutdown()
        server.server_close()


def test_a_thread_of_a_library_is_judged_too() -> None:
    """R6: the rule for a test does not look at the stack — a connection from the thread of
    ``asyncio.to_thread`` is refused as well, and the recorder is never called."""
    recorded: list[Any] = []
    door = script_fences._guarded_connect(lambda sock, address: recorded.append(address))

    async def in_a_thread() -> None:
        with socket.socket() as sock:
            await asyncio.to_thread(door, sock, OUTSIDE)

    with pytest.raises(AssertionError, match=NO_NETWORK):
        asyncio.run(in_a_thread())
    assert recorded == []
