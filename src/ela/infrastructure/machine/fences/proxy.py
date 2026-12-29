"""The only way out of a fence that has one (M14.7, ADR 0083 §4): a proxy in a process of its own.

    python -I proxy.py <host> [<host> …]

It prints its port, then one line of JSON for each thing it did for the first time, and ends when
its input closes — with ELA, whatever way ELA ends. It takes ``CONNECT`` and nothing else, port 443
and nothing else, the hosts it was started with and nothing else; the address it goes to is the one
it looked at, and one that is not public is refused, so a name that leads into this Mac or its
network leads nowhere. It does not open the traffic: what passes is what the program and the
provider wrote to each other, and it sees only the name and how many bytes.

**Every wait has an end**: a client that does not finish its request, an address that does not
answer, a tunnel nobody uses. And every client is one thread, at most :data:`CLIENTS` at a time.

It imports nothing of ELA: it is started with ``-I`` and a closed environment, and another program
of this Mac that found its port would reach the same few names it can reach by itself.
"""

from __future__ import annotations

import ipaddress
import json
import os
import select
import socket
import sys
import threading
import time
from collections.abc import Callable, Sequence
from contextlib import suppress
from typing import IO, Final

__all__ = ["CLIENTS", "Door", "main"]

CLIENTS: Final = 64
REQUEST_SECONDS: Final = 10.0
CONNECT_SECONDS: Final = 10.0
IDLE_SECONDS: Final = 600.0
REST_SECONDS: Final = 0.01
REQUEST_BYTES: Final = 8192
NOTES: Final = 200
"""How many different things it says at most: a client that asks for a new name each time does not
fill ELA's memory."""

Resolve = Callable[[str], Sequence[str]]
Connect = Callable[[str], socket.socket]


def _resolved(host: str) -> Sequence[str]:
    found = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    return [str(one[4][0]) for one in found]


def _connected(address: str) -> socket.socket:
    return socket.create_connection((address, 443), CONNECT_SECONDS)


class Door:
    """What the proxy does with one client, and what it says about it."""

    def __init__(
        self,
        hosts: Sequence[str],
        out: IO[str],
        *,
        resolve: Resolve = _resolved,
        connect: Connect = _connected,
        request_seconds: float = REQUEST_SECONDS,
        idle_seconds: float = IDLE_SECONDS,
    ) -> None:
        self._hosts = frozenset(hosts)
        self._out = out
        self._resolve = resolve
        self._connect = connect
        self._request_seconds = request_seconds
        self._idle_seconds = idle_seconds
        self._said: set[tuple[str, str]] = set()
        self._lock = threading.Lock()

    def serve(self, client: socket.socket) -> None:
        """One client, from its request to the end of its tunnel."""
        with client, suppress(OSError, ValueError):
            self._serve(client)

    def _serve(self, client: socket.socket) -> None:
        request = self._request(client)
        if request is None:
            return self._refused(client, "?", "not a request")
        verb, target = request
        host, _, port = target.rpartition(":")
        if verb != "CONNECT":
            return self._refused(client, target, "not CONNECT")
        if port != "443" or host not in self._hosts:
            return self._refused(client, target, "not declared")
        try:
            addresses = self._resolve(host)
        except OSError:
            return self._refused(client, host, "no network", "502 no network")
        if not addresses or not all(ipaddress.ip_address(one).is_global for one in addresses):
            return self._refused(client, host, "not a public address")
        try:
            server = self._connect(addresses[0])
        except OSError:
            return self._refused(client, host, "no network", "502 no network")
        with server:
            client.sendall(b"HTTP/1.1 200 ok\r\n\r\n")
            self._say(host, "reached")
            self._tunnel(client, server)

    def _request(self, client: socket.socket) -> tuple[str, str] | None:
        """The verb and the target, once the request has ended; its headers are not read. The time
        is of the whole request: a byte now and then does not make it longer."""
        until = time.monotonic() + self._request_seconds
        said = b""
        while not said.endswith(b"\r\n\r\n"):
            left = until - time.monotonic()
            if left <= 0 or len(said) >= REQUEST_BYTES:
                return None
            client.settimeout(left)
            try:
                byte = client.recv(1)  # one at a time: what follows belongs to the tunnel
            except TimeoutError:
                return None
            if not byte:
                return None
            said += byte
        words = said.split(b"\r\n", 1)[0].decode("latin-1").split(" ")
        return (words[0], words[1]) if len(words) == 3 else None

    def _tunnel(self, client: socket.socket, server: socket.socket) -> None:
        client.settimeout(self._idle_seconds)
        server.settimeout(self._idle_seconds)
        while True:
            ready, _, _ = select.select([client, server], [], [], self._idle_seconds)
            if not ready:
                return
            for one in ready:
                data = one.recv(65536)
                if not data:
                    return
                (server if one is client else client).sendall(data)

    def _refused(
        self, client: socket.socket, target: str, why: str, status: str = "403 not declared"
    ) -> None:
        self._say(target, why)
        client.sendall(f"HTTP/1.1 {status}\r\nContent-Length: 0\r\n\r\n".encode())

    def _say(self, host: str, what: str) -> None:
        """One line, the first time: a name asked for a thousand times is one line."""
        seen = ("".join(one for one in host[:100] if one.isprintable()), what)
        with self._lock:
            if seen in self._said or len(self._said) >= NOTES:
                return
            self._said.add(seen)
            print(json.dumps({"host": seen[0], "what": what}), file=self._out, flush=True)


def main(arguments: Sequence[str], *, input_: IO[bytes], out: IO[str]) -> None:
    """Listen on this Mac alone, say the port, serve until ``input_`` closes."""
    door = Door(arguments, out)
    room = threading.BoundedSemaphore(CLIENTS)
    listening = socket.create_server(("127.0.0.1", 0), backlog=CLIENTS)
    print(listening.getsockname()[1], file=out, flush=True)

    def one(client: socket.socket) -> None:
        try:
            door.serve(client)
        finally:
            room.release()

    def accept() -> None:
        while listening.fileno() >= 0:
            room.acquire()
            try:
                client, _ = listening.accept()
            except OSError:  # one that went away before it was let in: the next one is
                room.release()
                time.sleep(REST_SECONDS)
                continue
            threading.Thread(target=one, args=(client,), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    while input_.read(1):
        pass
    listening.close()


if __name__ == "__main__":  # pragma: no cover - the program itself: the tests start it as ELA does
    main(sys.argv[1:], input_=sys.stdin.buffer, out=sys.stdout)
    os._exit(0)
