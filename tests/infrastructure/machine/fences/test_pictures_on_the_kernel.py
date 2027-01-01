"""The pictures of a stage as this Mac takes them (M14.7, decisions 49 and 133; ADR 0084 §5): the
browser of the lock in its fence, on a new copy of the commit that passed, and a trial server in the
hands."""

from __future__ import annotations

import asyncio
import http.server
import os
import platform
import struct
import threading
import zlib
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest

from ela.domain import ErrorMetadata, PictureSize, ProjectId
from ela.infrastructure.machine.browser import shell_folder, shell_in
from ela.infrastructure.machine.fences import pictures as module
from ela.infrastructure.machine.fences.gestures import Hands
from ela.infrastructure.machine.fences.profile import FenceKind
from ela.infrastructure.machine.fences.session import FencedProjectSession
from ela.infrastructure.machine.fences.trial import Trial
from ela.infrastructure.machine.fences.workshop import DEVELOPER
from ela.ports import Pictured, TakenWork
from tests.awaited import lasts
from tests.infrastructure.machine.fences.on_the_kernel import NEVER, Bench, real_bench
from tests.infrastructure.machine.fences.support import committed, until
from tests.machines import DARWIN_KERNEL, needs

pytestmark = needs(DARWIN_KERNEL)

RED, BLUE = (255, 0, 0), (0, 0, 255)
SERVER = """\
import http.server, os, sys
class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<body style='background:#00f'>" + self.path.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *words): pass
http.server.HTTPServer((sys.argv[1], int(os.environ["PORT"])), Page).serve_forever()
"""
SERVES = f"{DEVELOPER}/python3 server.py 127.0.0.1"


def of_the_lock() -> Path:
    folder = shell_folder(os.environ, platform.system())
    found = None if folder is None else shell_in(folder)
    assert found is not None, "the browser of the lock is not installed: nothing here is proved"
    return found.resolve()


def first_dot(picture: bytes) -> tuple[int, ...]:
    """The colour of the first dot of a picture, whichever filter its first line has: there is
    nothing before that dot for a filter to add."""
    at, data = 8, b""
    while at < len(picture):
        (length,), kind = struct.unpack(">I", picture[at : at + 4]), picture[at + 4 : at + 8]
        if kind == b"IDAT":
            data += picture[at + 8 : at + 8 + length]
        at += length + 12
    return tuple(zlib.decompress(data)[1:4])


class Project:
    """A project whose work was taken out, and what takes its pictures."""

    def __init__(self, made: Bench) -> None:
        self.made, self.id = made, ProjectId(uuid4())
        projects = made.places.project.parent
        self.port = FencedProjectSession(projects, lambda _: made.shop, {})

    async def with_files(self, **files: str) -> str:
        assert isinstance(await self.port.open(self.id, None), TakenWork)
        for name, text in files.items():
            committed(self.made.places.copy, name.replace("_", "."), text)
        taken = await self.port.take_out(self.id)
        assert isinstance(taken, TakenWork), taken
        return taken.commit

    async def pictures(self, commit: str, *looks: str, serves: str | None = None) -> Pictured:
        gave = await self.port.take_pictures(self.id, commit, looks, serves)
        assert not isinstance(gave, ErrorMetadata), gave
        return gave

    async def colours(self, gave: Pictured) -> list[tuple[str, PictureSize, tuple[int, ...]]]:
        found = []
        for one in gave.pictures:
            content = await self.port.picture(self.id, one.digest)
            assert content is not None
            found.append((one.at, one.size, first_dot(content)))
        return found


@pytest.fixture
def project(tmp_path: Path, tools: Path) -> Project:
    return Project(real_bench(tmp_path, tools, browser=of_the_lock()))


async def test_a_page_that_is_a_file_has_its_pictures_of_the_commit_and_with_no_server(
    project: Project,
) -> None:
    """As wide as a phone and as a screen, with what the page draws after it loaded; and what the
    session writes in its copy after that commit is in none of them."""
    page = (
        "<body style='background:#fff'><script>setTimeout(() => "
        "document.body.style.background = innerWidth < 500 ? '#f00' : '#00f', "
        f"{lasts(4000, 'it draws after it loaded, on the virtual clock of the browser')})</script>"
    )
    commit = await project.with_files(index_html=page)
    (project.made.places.copy / "index.html").write_text("<body style='background:#0f0'>")
    gave = await project.pictures(commit, "index.html#here")
    assert gave.missing == ()
    assert await project.colours(gave) == [
        ("index.html#here", PictureSize.PHONE, RED),
        ("index.html#here", PictureSize.SCREEN, BLUE),
    ]
    assert not project.made.shop.lives()


@pytest.fixture
def core() -> Iterator[tuple[int, list[str]]]:
    """Something of this Mac that answers whoever asks, as ELA's own server does."""
    came: list[str] = []

    class Answers(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            came.append(self.path)
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *words: object) -> None: ...

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answers) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield server.server_address[1], came
        server.shutdown()


async def test_a_page_reaches_nothing_of_this_mac(
    project: Project, core: tuple[int, list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A page that asks for ELA's server, with everything a page can ask with, and for a file beside
    the project: it is blue if one of them answered."""
    monkeypatch.setattr(module, "WAITS_SECONDS", 6.0)
    port, came = core
    beside = project.made.places.archive / "ela.txt"
    page = f"""<body style='background:#f00'><script>
const blue = () => document.body.style.background = '#00f';
for (const at of ['http://127.0.0.1:{port}/a', 'http://localhost:{port}/b', 'file://{beside}'])
  fetch(at, {{mode: 'no-cors'}}).then(blue).catch(() => 0);
const socket = new WebSocket('ws://127.0.0.1:{port}/c'); socket.onopen = blue;
const image = new Image(); image.src = 'http://127.0.0.1:{port}/d'; image.onload = blue;
</script><iframe src='http://127.0.0.1:{port}/e'></iframe><iframe src='file://{beside}'></iframe>"""
    commit = await project.with_files(index_html=page)
    beside.write_text("nobody reads this")
    gave = await project.pictures(commit, "index.html")
    assert [one[2] for one in await project.colours(gave)] == [RED, RED], gave
    assert came == []


async def test_what_a_server_shows_is_served_by_the_hands_on_a_new_copy(project: Project) -> None:
    commit = await project.with_files(server_py=SERVER, index_html="<body style='background:#f00'>")
    gave = await project.pictures(commit, "/", "/page?one=1", "index.html", serves=SERVES)
    assert gave.missing == ()
    assert [(at, colour) for at, _, colour in await project.colours(gave)] == [
        *[("index.html", RED)] * 2,
        *[("/", BLUE)] * 2,
        *[("/page?one=1", BLUE)] * 2,
    ]
    assert not project.made.shop.lives()


async def test_a_server_that_would_be_heard_beyond_this_mac_is_none(project: Project) -> None:
    """The kernel lets it listen there, and another machine would be answered: ELA looks, and ends
    it."""
    commit = await project.with_files(server_py=SERVER)
    everywhere = SERVES.replace("127.0.0.1", "0.0.0.0")  # noqa: S104 - what must be refused
    gave = await project.pictures(commit, "/", serves=everywhere)
    assert gave.pictures == () and len(gave.missing) == 1
    assert "the server did not start: it listens on *:" in gave.missing[0], gave
    assert not project.made.shop.lives()


MORE_LOOKS = 5
"""The looks of the first second, as far apart as the product puts them."""
OPENS_ITSELF = """\
import os, socket, threading, time
def wide():
    while not os.path.exists("open-yourself"):
        time.sleep(0.01)
    other = socket.socket()
    other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    other.bind(("0.0.0.0", int(os.environ["PORT"])))
    other.listen(1)
    time.sleep(60)
threading.Thread(target=wide, daemon=True).start()
class Shared(http.server.HTTPServer):
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        super().server_bind()
"""


async def test_a_server_that_opens_itself_to_others_later_is_ended(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It listens where it must when ELA looks first, and everywhere after: once ELA has said that
    it started, and has looked :data:`MORE_LOOKS` times again (M9.12: it was a second after it
    began, whatever ELA had seen). Who looked a few times, and no more, would not see it."""
    looks, who = 0, Trial._who

    async def looked(trial: Trial) -> str | None:
        nonlocal looks
        said = await who(trial)
        looks += 1
        return said

    monkeypatch.setattr(Trial, "_who", looked)
    late = SERVER.replace("http.server.HTTPServer((", f"{OPENS_ITSELF}Shared((")
    await project.with_files(server_py=late)
    hands = Hands(project.made.shop, {})
    said = await hands.do("start", {"command": SERVES}, NEVER)
    assert said.startswith("started: "), said
    before = looks
    await until(lambda: looks >= before + MORE_LOOKS, "ELA looking again at the server")
    assert project.made.shop.lives(), "ended before it was heard beyond this Mac"
    (project.made.places.copy / "open-yourself").touch()
    await until(lambda: not project.made.shop.lives(), "the end of the server")
    told = await hands.do("run", {"command": "true"}, NEVER)
    assert "The server you started is there no more. ELA ended it: it listens on *:" in told
    assert await hands.do("run", {"command": "true"}, NEVER) == "exit 0"
    await hands.over()


async def test_a_page_that_never_stops_is_said_and_leaves_nobody(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "WAITS_SECONDS", 1.0)
    commit = await project.with_files(index_html="<script>while (true) {}</script>")
    gave = await project.pictures(commit, "index.html", "gone.html")
    assert gave.pictures == ()
    assert gave.missing == (
        "index.html, as on a phone: the page was never ready, in 1 seconds",
        "index.html, as on a screen: the page was never ready, in 1 seconds",
        "gone.html: it is not a file of the work",
    )
    assert not project.made.shop.lives()


LISTENS = f"""{DEVELOPER}/python3 -c "
import socket, sys
for where in ('127.0.0.1', '0.0.0.0'):
    one = socket.socket()
    one.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    try:
        one.bind((where, int(sys.argv[1])))
        one.listen(1)
        print('LISTENS')
    except PermissionError:
        print('refused')
" """


async def test_no_other_command_listens_where_the_server_does(project: Project) -> None:
    """Or one could be heard by the whole network, and nobody would look at it."""
    await project.with_files(server_py=SERVER)
    hands = Hands(project.made.shop, {})
    said = await hands.do("start", {"command": SERVES}, NEVER)
    assert said.startswith("started: "), said
    told = await hands.do("run", {"command": LISTENS + said.rpartition(":")[2]}, NEVER)
    assert told.startswith("exit 0\nrefused\nrefused\n"), told
    await hands.over()


SENDS = """
import os, socket
for where in ('127.0.0.1', '0.0.0.0'):
    try:
        socket.socket(type=socket.SOCK_DGRAM).bind((where, int(os.environ['PORT'])))
        print('HEARS')
    except PermissionError:
        print('refused')
"""


async def test_the_server_has_no_door_that_nobody_looks_at(project: Project) -> None:
    """Who listens is asked of TCP: on the same port a datagram of the network would come in, and
    no look would see it."""
    await project.with_files(sends_py=SENDS, server_py=SERVER)
    hands = Hands(project.made.shop, {})
    said = await hands.do("start", {"command": f"{DEVELOPER}/python3 sends.py"}, NEVER)
    assert said == "not started: it ended: exit 0\nrefused\nrefused\n", said
    tcp = await hands.do("start", {"command": SERVES}, NEVER)
    assert tcp.startswith("started: "), tcp  # the control
    await hands.over()


async def test_what_the_server_left_behind_ends_with_it_though_a_command_goes_on(
    project: Project,
) -> None:
    """A child that left the group of the server is found by the mark, which is of the server
    alone: a command that is going does not keep it alive."""
    await project.with_files(server_py=SERVER)
    shop = project.made.shop
    hands = Hands(shop, {})
    leaves = (
        f"{DEVELOPER}/python3 -c 'import os,time; os.fork() or (os.setsid(), time.sleep(60))' &"
    )
    said = await hands.do("start", {"command": f"{leaves} {SERVES}"}, NEVER)
    assert said.startswith("started: "), said
    server, others = shop.mark(FenceKind.SERVER), shop.mark(FenceKind.HANDS)
    going = asyncio.ensure_future(hands.do("run", {"command": "sleep 60"}, NEVER))
    await until(lambda: project.made.kernel.lives(others), "the other command")
    await hands.over()
    assert not project.made.kernel.lives(server) and project.made.kernel.lives(others)
    assert await shop.close()
    await going


async def test_a_session_tries_its_server_and_the_next_command_reaches_it(project: Project) -> None:
    """``start``: the server stays while the leg goes, ``run`` reaches it, and the end of the leg is
    the end of it."""
    await project.with_files(server_py=SERVER)
    hands = Hands(project.made.shop, {})
    said = await hands.do("start", {"command": SERVES}, NEVER)
    assert said.startswith("started: it answers at http://127.0.0.1:"), said
    address = said.rpartition(" ")[2]
    ask = {"command": f"curl -s {address}/x"}
    assert (await hands.do("run", ask, NEVER)).endswith("#00f'>/x")
    shown = await hands.shows(("/x", "server.py"), NEVER)
    assert not isinstance(shown, str) and shown.serves == SERVES
    again = await hands.do("start", {"command": SERVES}, NEVER)
    assert again.startswith("started: ") and "exit 0" not in await hands.do("run", ask, NEVER)
    await hands.over()
    assert "exit 0" not in await hands.do(
        "run", {"command": f"curl -s {again.rpartition(' ')[2]}/x"}, NEVER
    )
    assert not project.made.shop.lives()
