"""What a session can do to a project, and what it is told (M14.7, ADR 0083 §7): a command always
ends, its bytes are counted, and a refusal of the fence is explained."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest

from ela.domain import STAGE_CHARS
from ela.infrastructure.machine.fences import gestures as module
from ela.infrastructure.machine.fences.gestures import GESTURES, Hands, Shown, forbidden
from ela.infrastructure.machine.fences.way_out import WayOut
from ela.ports import Captured, Ending, Ran
from tests.infrastructure.machine.fences.support import (
    NEVER,
    Bench,
    ScriptedKernel,
    bench,
    no_fence,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)


def ran(
    ending: Ending = Ending.EXITED,
    code: int | None = 0,
    out: bytes = b"",
    err: bytes = b"",
    **more: Any,
) -> Ran:
    return Ran(
        ending=ending,
        code=code,
        stdout=more.pop("stdout", Captured(out, b"", len(out))),
        stderr=Captured(err, b"", len(err)),
        **more,
    )


class Shop:
    """The hands of a project as a list: what they were asked, and what they answer."""

    def __init__(self, places: object, answer: Ran | None) -> None:
        self.places, self.answer = places, answer
        self.then: Ran | None = None
        """What the hands answer, when it is not what the download did."""
        self.asked: list[tuple[tuple[str, ...], dict[str, object]]] = []

    async def handle(self, argv: tuple[str, ...], stop: object, **how: object) -> Ran:
        self.asked.append((argv, how))
        answer = self.then or self.answer
        assert answer is not None
        return answer

    async def download(
        self, manager: str, names: Sequence[str], out: WayOut, stop: object
    ) -> Ran | None:
        self.asked.append(((manager, *names), {}))
        return self.answer


@pytest.fixture
def made(tmp_path: Path) -> Bench:
    one = bench(tmp_path, ScriptedKernel(), sandbox=no_fence(tmp_path / "bin"))
    assert one.shop.prepare() is None
    return one


def with_answer(made: Bench, answer: Ran | None, refused: Sequence[str] = ()) -> tuple[Hands, Shop]:
    shop = Shop(made.places, answer)

    @asynccontextmanager
    async def leave(hosts: tuple[str, ...]) -> AsyncIterator[WayOut]:
        assert hosts == ("registry.npmjs.org",)
        out = WayOut(9)
        out.refused.extend(refused)
        yield out

    sites = {"npm": ("registry.npmjs.org",)}
    return Hands(shop, sites, leave=leave), shop  # type: ignore[arg-type]


async def test_a_way_out_that_does_not_open_is_said_to_the_session(made: Bench) -> None:
    @asynccontextmanager
    async def shut(hosts: tuple[str, ...]) -> AsyncIterator[WayOut]:
        raise OSError("the proxy of the fence did not start")
        yield WayOut(9)

    hands = Hands(made.shop, {"npm": ("registry.npmjs.org",)}, leave=shut)
    said = await hands.do("fetch", {"manager": "npm", "names": ["react"]}, NEVER)
    assert said == ("not fetched: the way out did not open (the proxy of the fence did not start)")


async def test_a_file_is_written_read_and_changed(made: Bench) -> None:
    hands = Hands(made.shop, {})
    path = "src/deep/a.txt"
    assert await hands.do("write", {"path": path, "text": "one two\n"}, NEVER) == "written"
    assert await hands.do("read", {"path": path}, NEVER) == "exit 0\none two\n"
    change = {"path": path, "old": "two", "new": "due"}
    assert await hands.do("edit", change, NEVER) == "changed"
    assert (made.places.copy / path).read_text(encoding="utf-8") == "one due\n"
    whole = {"path": str(made.places.copy / "b.txt"), "text": "b"}
    assert await hands.do("write", whole, NEVER) == "written"
    assert await hands.do("search", {"pattern": "d.e"}, NEVER) == (
        f"exit 0\n./{path}:1:one due\n"
    )  # fmt: skip
    nothing = await hands.do("search", {"pattern": "x{3}", "path": "src"}, NEVER)
    assert nothing == f"nothing found. {module.NOT_SEARCHED}"


async def test_a_long_file_is_read_from_a_line_on(made: Bench) -> None:
    """What does not fit in one answer would be read by nobody."""
    text = "".join(f"line {at}\n" for at in range(1, 20_001))
    (made.places.copy / "long.txt").write_text(text, encoding="utf-8")
    hands = Hands(made.shop, {})
    first = await hands.do("read", {"path": "long.txt"}, NEVER)
    assert "line 20000" not in first and "bytes left out" in first
    last = await hands.do("read", {"path": "long.txt", "from_line": 19_999}, NEVER)
    assert last == "exit 0\nline 19999\nline 20000\n"


async def test_who_judges_reads_what_is_not_seen_and_who_works_the_very_bytes(made: Bench) -> None:
    long = "x" * 5_000
    (made.places.copy / "a.js").write_text(f'k = "\u3164\ufe01"; // {long}\n', encoding="utf-8")
    reads = await Hands(made.shop, {}, reads_only=True).do("read", {"path": "a.js"}, NEVER)
    assert reads == f'exit 0\nk = "<U+3164><U+FE01>"; // {long}\n'
    found = await Hands(made.shop, {}, reads_only=True).do("search", {"pattern": "k"}, NEVER)
    assert "<U+3164>" in found
    assert "\u3164" in await Hands(made.shop, {}).do("read", {"path": "a.js"}, NEVER)


@pytest.mark.parametrize(
    ("old", "why"),
    [("absent", "is there 0 times"), ("a", "is there 2 times"), ("", "is there 0 times")],
)
async def test_a_passage_that_is_not_there_once_is_not_changed(
    made: Bench, old: str, why: str
) -> None:
    (made.places.copy / "a").write_text("a b a", encoding="utf-8")
    said = await Hands(made.shop, {}).do("edit", {"path": "a", "old": old, "new": "x"}, NEVER)
    assert why in said
    assert (made.places.copy / "a").read_text(encoding="utf-8") == "a b a"


async def test_what_cannot_be_changed_says_why(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    hands = Hands(made.shop, {})
    gone = await hands.do("edit", {"path": "gone", "old": "a", "new": "b"}, NEVER)
    assert gone.startswith("not changed: exit 1") and "No such file" in gone
    (made.places.copy / "a").write_text("a b", encoding="utf-8")
    (made.places.copy / "a").chmod(0o400)
    shut = await hands.do("edit", {"path": "a", "old": "a", "new": "b"}, NEVER)
    assert shut.startswith("not changed: ") and "ermission denied" in shut
    monkeypatch.setattr(module, "FILE_MOST", 2)
    assert "more than 2 bytes" in await hands.do(
        "edit", {"path": "a", "old": "a", "new": "b"}, NEVER
    )
    (made.places.copy / "file").write_text("", encoding="utf-8")
    below = await hands.do("write", {"path": "file/below", "text": "x"}, NEVER)
    assert below.startswith("not written: exit 1")


@pytest.mark.parametrize(
    "path", ["HEAD", "a/head/b", ".GIT/config", "x/HEAD.lock", ".mcp.j\u017fon", "\uff28EAD"]
)
async def test_a_name_nobody_can_create_is_said_before_the_wall(made: Bench, path: str) -> None:
    assert forbidden(path) is not None
    said = await Hands(made.shop, {}).do("write", {"path": path, "text": "x"}, NEVER)
    assert said.startswith("not written: ") and "is a name nobody can create here" in said
    assert "this is not a fault to work around" in said


@pytest.mark.parametrize("path", ["a/head.js", "HEADER", "git", "a/b.txt"])
def test_other_names_are_free(path: str) -> None:
    assert forbidden(path) is None


@pytest.mark.parametrize(
    ("asked", "seconds"), [({}, 600.0), ({"seconds": 5}, 5.0), ({"seconds": 99_999}, 1_800.0)]
)
async def test_a_command_has_an_end_and_no_configuration(
    made: Bench, asked: dict[str, int], seconds: float
) -> None:
    hands, shop = with_answer(made, ran(out=b"done\n"))
    assert await hands.do("run", {"command": "npm test", **asked}, NEVER) == "exit 0\ndone\n"
    ((argv, how),) = shop.asked
    assert argv == ("/bin/zsh", "-f", "-c", "npm test")
    assert how == {"seconds": seconds, "head": 30_000, "tail": 30_000, "port": None}


@pytest.mark.parametrize(
    ("answer", "says"),
    [
        (ran(Ending.NOT_STARTED, None, failure="no mark"), "it did not start (no mark)"),
        (ran(Ending.SIGNALLED, None, signal=9), "ended by signal 9"),
        (ran(Ending.TIMED_OUT, None), "it did not end in its time, and was stopped"),
        (ran(Ending.STOPPED, None), "it was stopped"),
        (ran(code=3, out=b"a", err=b"b"), "exit 3\na\nstderr: b"),
        (ran(out=b"\x7fELF\0\0"), "exit 0\n[6 bytes that are not text]"),
        (
            ran(stdout=Captured(b"begin", b"end", 108)),
            "exit 0\nbegin\n[… 100 bytes left out …]\nend",
        ),
        (ran(stdout=Captured(b"beg", b"end", 6)), "exit 0\nbegend"),
    ],
)
async def test_the_session_is_told_how_it_ended(made: Bench, answer: Ran, says: str) -> None:
    hands, _ = with_answer(made, answer)
    assert await hands.do("run", {"command": "x"}, NEVER) == says


@pytest.mark.parametrize("words", [b"touch: x: Operation not permitted", b"Error: EPERM: mkdir"])
async def test_a_refusal_of_the_fence_is_explained(made: Bench, words: bytes) -> None:
    hands, _ = with_answer(made, ran(code=1, err=words))
    said = await hands.do("run", {"command": "x"}, NEVER)
    assert "ELA's fence refused something here" in said and "If the work needs it, ask." in said


async def test_what_is_downloaded_is_handed_over(made: Bench) -> None:
    hands, shop = with_answer(made, ran())
    said = await hands.do("fetch", {"manager": "npm", "names": ["react"]}, NEVER)
    assert said == "fetched: install them now with `run`"
    places = made.places
    handed = ("/bin/cp", "-R", f"{places.fetched}/.", f"{places.scratch}/fetched")
    assert shop.asked == [
        (("npm", "react"), {}),
        (handed, {"typed": b"", "seconds": 30.0, "head": 60_000}),
    ]


async def test_what_is_not_downloaded_says_why(made: Bench) -> None:
    hands, shop = with_answer(made, ran(code=1, err=b"no such package"), ["evil.example:443"])
    said = await hands.do("fetch", {"manager": "npm", "names": ["react"]}, NEVER)
    assert said == (
        "not fetched: exit 1\nstderr: no such package The sites that were refused: "
        "evil.example:443."
    )
    shop.asked.clear()
    said = await hands.do("fetch", {"manager": "npm", "names": ["https://x"]}, NEVER)
    assert "is not the name of a package" in said
    said = await hands.do("fetch", {"manager": "pip", "names": ["flask"]}, NEVER)
    assert "pip is not among what this project may download with" in said
    assert shop.asked == []
    hands, _ = with_answer(made, None)
    said = await hands.do("fetch", {"manager": "npm", "names": ["react"]}, NEVER)
    assert said == "not fetched: there is no npm on this Mac"
    hands, _ = with_answer(made, ran(code=1))
    said = await hands.do("fetch", {"manager": "npm", "names": ["react"]}, NEVER)
    assert said == "not fetched: exit 1"


async def test_what_arrived_and_cannot_be_handed_over_is_said(made: Bench) -> None:
    hands, shop = with_answer(made, ran())
    shop.then = ran(code=1, err=b"cp: fetched: Not a directory")
    said = await hands.do("fetch", {"manager": "npm", "names": ["react"]}, NEVER)
    assert said == (
        "not fetched: what arrived could not be handed over. exit 1\n"
        "stderr: cp: fetched: Not a directory"
    )


# The server, and where one looks ----------------------------------------------------------------


class Server:
    """The trial server as the test wants it."""

    def __init__(self, wrong: str | None = None) -> None:
        self.wrong, self.line, self.gone = wrong, None, None
        self.over, self.up = False, True

    line: str | None
    gone: str | None

    async def start(self, line: str, stop: object) -> str | None:
        self.line = line if self.wrong is None else self.line
        return self.wrong

    async def port(self) -> int | None:
        return 47_600 if self.line and self.up else None

    def closed(self) -> str | None:
        gone, self.gone = self.gone, None
        return gone

    async def end(self) -> None:
        self.over = True


def with_server(made: Bench, wrong: str | None = None) -> tuple[Hands, Shop, Server]:
    hands, shop = with_answer(made, ran(out=b"done\n"))
    server = Server(wrong)
    hands._trial = server  # type: ignore[assignment]
    return hands, shop, server


async def test_a_server_is_started_and_the_next_command_has_its_port(made: Bench) -> None:
    hands, shop, server = with_server(made)
    said = await hands.do("start", {"command": " npm start\n"}, NEVER)
    assert said == "started: it answers at http://127.0.0.1:47600" and server.line == "npm start"
    assert await hands.do("run", {"command": "curl $x"}, NEVER) == "exit 0\ndone\n"
    assert shop.asked[-1][1]["port"] == 47_600
    server.gone = "ELA ended it: it listens on *:47600"
    said = await hands.do("run", {"command": "true"}, NEVER)
    assert said.endswith(
        "done\n\nThe server you started is there no more. " + "ELA ended it: it listens on *:47600"
    )
    assert await hands.do("run", {"command": "true"}, NEVER) == "exit 0\ndone\n"
    await hands.over()
    assert server.over


@pytest.mark.parametrize("line", ["", "  ", "a\nb", "a\u200bb", "x" * (STAGE_CHARS + 1)])
async def test_a_line_that_is_not_one_starts_nothing(made: Bench, line: str) -> None:
    """The user reads it in the facts, and ELA runs it again: it is one line, and all of it is
    seen."""
    hands, _, server = with_server(made)
    said = await hands.do("start", {"command": line}, NEVER)
    assert said.startswith("not started: it is one line") and server.line is None


async def test_a_server_that_does_not_start_says_why_and_the_wall_is_explained(made: Bench) -> None:
    why = "it ended: exit 1\nlisten EPERM: operation not permitted"
    hands, _, _ = with_server(made, why)
    said = await hands.do("start", {"command": "npm start"}, NEVER)
    assert said.startswith(f"not started: {why}") and "ELA's fence refused something here" in said


COMMIT = "4b" * 20


@pytest.mark.parametrize(
    ("said", "there"),
    [
        (f"100644 blob {COMMIT}\tsite/a.html\0".encode(), True),
        (f"100755 blob {COMMIT}\tsite/a.html\0".encode(), True),
        (b"", False),
        (f"120000 blob {COMMIT}\tsite/a.html\0".encode(), False),
        (f"040000 tree {COMMIT}\tsite/a.html\0".encode(), False),
        (f"160000 commit {COMMIT}\tsite/a.html\0".encode(), False),
        (f"100644 blob {COMMIT}\tsite/A.html\0".encode(), False),
    ],
)
async def test_a_place_to_look_at_is_a_file_of_the_last_commit(
    made: Bench, said: bytes, there: bool
) -> None:
    hands, shop = with_answer(made, ran(out=said))
    shows = await hands.shows(("site//a.html#two",), NEVER)
    asked = shop.asked[-1][0]
    assert asked[1:] == ("--literal-pathspecs", "ls-tree", "-z", "HEAD", "--", "site/a.html")
    if there:
        assert shows == Shown(("site//a.html#two",), None)
    else:
        assert str(shows).startswith("site//a.html#two is not a file of your last commit")


@pytest.mark.parametrize("at", ["../a.html", "a/../../b", "#x", "?a", ".", "https://x/../.."])
async def test_a_place_out_of_the_project_is_none(made: Bench, at: str) -> None:
    hands, _ = with_answer(made, ran())
    assert "is not a file of your last commit" in str(await hands.shows((at,), NEVER))


async def test_a_place_on_a_server_wants_a_server_of_this_turn(made: Bench) -> None:
    hands, shop, server = with_server(made)
    assert await hands.shows(("/a",), NEVER) == (
        "/a is of a server, and none is up: `start` it, and leave it there until `done`"
    )
    server.line, server.up = "npm start", False
    assert "none is up" in str(await hands.shows(("/a",), NEVER)), "one that was and is not"
    server.up = True
    assert await hands.shows(("/a", "/"), NEVER) == Shown(("/a", "/"), "npm start")
    shop.answer = ran(out=f"100644 blob {COMMIT}\tb.html\0".encode())
    assert await hands.shows(("/a", "b.html"), NEVER) == Shown(("/a", "b.html"), "npm start")
    assert await hands.shows(("b.html",), NEVER) == Shown(("b.html",), None)


def test_every_tool_says_what_it_takes_and_takes_nothing_else() -> None:
    for gesture in GESTURES:
        assert gesture.schema["additionalProperties"] is False
        assert set(gesture.schema["required"]) <= set(gesture.schema["properties"])
    assert [one.name for one in GESTURES] == [
        *("read", "write", "edit", "search", "run", "start", "fetch"),
    ]
