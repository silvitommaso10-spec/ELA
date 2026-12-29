"""The sites a fence may reach, played by this process: a proxy on this Mac that answers in their
place, with certificates of an authority born for the test. **No byte leaves the Mac.** What it
does with a host is what :mod:`~ela.infrastructure.machine.fences.proxy` does — one port, declared
names, a refusal that is said — and what is behind it is a function."""

from __future__ import annotations

import ssl
import subprocess
import threading
from collections.abc import AsyncIterator, Callable, Iterator, Mapping
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ela.infrastructure.machine.fences.way_out import WayOut


@dataclass(frozen=True)
class Asked:
    """One request, as it arrived behind the proxy."""

    host: str
    method: str
    path: str
    headers: Mapping[str, str]
    body: bytes


@dataclass(frozen=True)
class Answer:
    body: bytes = b""
    status: int = 200
    kind: str = "application/json"
    headers: Mapping[str, str] = field(default_factory=dict)


Site = Callable[[Asked], Answer]


def _openssl(*arguments: object) -> None:
    subprocess.run(["/usr/bin/openssl", *map(str, arguments)], check=True, capture_output=True)


@dataclass(frozen=True)
class Authority:
    """An authority of the test's, and one certificate for the names it plays."""

    trusted: Path
    chain: Path
    key: Path


def authority(folder: Path, names: tuple[str, ...]) -> Authority:
    """Made once: a pair for the authority, and one for ``names``."""
    ca, ca_key = folder / "ca.pem", folder / "ca.key"
    chain, key, request = folder / "site.pem", folder / "site.key", folder / "site.csr"
    named = folder / "names"
    named.write_text("subjectAltName=" + ",".join(f"DNS:{one}" for one in names), "utf-8")
    _openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", ca_key, "-out", ca,
             "-days", "2", "-subj", "/CN=false authority")  # fmt: skip
    _openssl("req", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", request,
             "-subj", "/CN=false site")  # fmt: skip
    _openssl("x509", "-req", "-in", request, "-CA", ca, "-CAkey", ca_key, "-CAcreateserial",
             "-out", chain, "-days", "2", "-extfile", named)  # fmt: skip
    return Authority(ca, chain, key)


class FalseSites:
    """The sites, the requests they had, and the names that were refused."""

    def __init__(self, port: int, asked: list[Asked], refused: list[str]) -> None:
        self.port, self.asked, self.refused = port, asked, refused

    @asynccontextmanager
    async def leave(self, hosts: tuple[str, ...]) -> AsyncIterator[WayOut]:
        """In the place of ``way_out``: the same door, with this process behind it."""
        out = WayOut(self.port)
        yield out
        out.refused.extend(self.refused)


@contextmanager
def false_sites(made: Authority, sites: Mapping[str, Site]) -> Iterator[FalseSites]:
    """The sites of ``sites``, listening on this Mac until the end."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(made.chain, made.key)
    asked: list[Asked] = []
    refused: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        host = ""

        def log_message(self, format: str, *arguments: object) -> None:
            """Nothing on the terminal of the suite."""

        def do_CONNECT(self) -> None:
            host, _, port = self.path.rpartition(":")
            if host not in sites or port != "443":
                refused.append(f"{self.path} (not declared)")
                self.send_response(403)
                self.send_header("Content-Length", "0")
                self.end_headers()
                self.close_connection = True
                return
            self.send_response(200)
            self.end_headers()
            try:
                self.connection = context.wrap_socket(self.connection, server_side=True)
            except OSError:  # a client that left before it said hello
                self.close_connection = True
                return
            self.rfile = self.connection.makefile("rb", -1)
            self.wfile = self.connection.makefile("wb", 0)
            self.host, self.close_connection = host, False

        def _site(self) -> None:
            body = self.rfile.read(int(self.headers.get("content-length") or 0))
            one = Asked(self.host, self.command, self.path, dict(self.headers), body)
            asked.append(one)
            answer = sites[self.host](one) if self.host in sites else Answer(status=403)
            self.send_response(answer.status)
            for name, value in answer.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Type", answer.kind)
            self.send_header("Content-Length", str(len(answer.body)))
            self.end_headers()
            self.wfile.write(answer.body)

        do_GET = do_POST = do_HEAD = _site

    class Quiet(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request: object, client_address: object) -> None:
            """A program that was ended in the middle of a call is what some tests do."""

    server = Quiet(("127.0.0.1", 0), Handler)
    serving = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
    serving.start()
    try:
        yield FalseSites(server.server_address[1], asked, refused)
    finally:
        server.shutdown()
        serving.join()
        server.server_close()
