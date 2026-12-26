"""What ELA makes of the pictures of a stage (M14.7, decisions 49 and 133; ADR 0084 §5): where one
looks, what a picture is, and what is said when there is none. The browser here is of the test;
``test_pictures_on_the_kernel.py`` has the real one, in its fence."""

from __future__ import annotations

import hashlib
import os
import struct
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from ela.domain import PictureSize
from ela.infrastructure.machine.fences import pictures as module
from ela.infrastructure.machine.fences.copies import Taken
from ela.infrastructure.machine.fences.looks import Refused
from ela.infrastructure.machine.fences.pictures import (
    AFTER_IT_LOADED,
    LOOK,
    NOT_INSTALLED,
    SIZES,
    file_of,
    is_a_file,
    kept,
    taken,
)
from ela.infrastructure.machine.fences.profile import Fence, FenceKind
from ela.infrastructure.machine.fences.workshop import Places
from ela.ports import FENCE_NOT_HELD, WORK_REFUSED, Captured, Ending, Pictured, Ran
from tests.infrastructure.machine.fences.support import NEVER
from tests.infrastructure.machine.fences.test_workshop import scripted
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)

COMMIT = "c" * 40
BROWSER = Path("/browsers/shell")
PHONE, SCREEN = PictureSize.PHONE, PictureSize.SCREEN


def png(size: PictureSize, more: bytes = b"") -> bytes:
    """The beginning of a picture of ``size``, and what tells one from another."""
    width, height, dots = SIZES[size]
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I4sII", 13, b"IHDR", width * dots, height * dots)
        + more
    )


def ended(code: int = 0, ending: Ending = Ending.EXITED, **more: Any) -> Ran:
    return Ran(ending, code=code if ending is Ending.EXITED else None, **more)


Shot = Callable[[Path, tuple[str, ...]], Ran]


def draws(path: Path, argv: tuple[str, ...]) -> Ran:
    """A picture of the size it was asked for, with its address in it."""
    size = PHONE if "--window-size=390,844" in argv else SCREEN
    path.write_bytes(png(size, argv[-1].encode()))
    return ended()


class Table:
    """The table of the pictures, and the workshop it is of: what ELA asks of it, as a list."""

    def __init__(self, root: Path, files: Sequence[str] = ()) -> None:
        self.places = Places(root / "project", root / "claude", root / "tools")
        for folder in (self.places.preview, self.places.pictures):
            folder.mkdir(parents=True)
        self.files = files
        self.shot: Shot = draws
        self.found: Path | None = BROWSER
        self.preview_wrong: str | None = None
        self.hands_wrong: str | None = None
        self.said: list[Any] = []

    def browser(self) -> Path | None:
        return self.found

    def bench(self, name: str) -> Table:
        assert name == LOOK
        return self

    async def preview_holds(self, browser: Path, quiet: Sequence[str]) -> str | None:
        assert browser == BROWSER and "--no-sandbox" in quiet
        return self.preview_wrong

    async def hands_hold(self) -> str | None:
        return self.hands_wrong

    async def git(self, arguments: Sequence[str], stop: object, *, most: int) -> Ran:
        path = arguments[-1]
        assert arguments[:-1] == ("--literal-pathspecs", "ls-tree", "-z", COMMIT, "--")
        said = f"100644 blob {COMMIT}\t{path}\0".encode() if path in self.files else b""
        return Ran(Ending.EXITED, code=0, stdout=Captured(said, b"", len(said)))

    async def look(
        self, browser: Path, argv: tuple[str, ...], stop: object, port: int | None, seconds: float
    ) -> Ran:
        assert seconds == module.WAITS_SECONDS and argv[0] == str(browser)
        assert list(self.places.preview.iterdir()) == [], "a new browser, with nothing of before"
        self.said.append((argv[-1], port, AFTER_IT_LOADED in argv))
        (self.places.preview / "profile").mkdir()
        return self.shot(self.places.preview / "picture.png", argv)


class Copies:
    def __init__(self, answer: Taken | None = None) -> None:
        self.answer = answer or Taken(COMMIT)

    async def lay(self, table: object, commit: str, stop: object) -> Taken:
        assert commit == COMMIT
        return self.answer


class Server:
    """The trial server, and what the system says of its port each time it is asked."""

    def __init__(self, *ports: int | None, wrong: str | None = None) -> None:
        self.ports, self.wrong = list(ports or (47_600,)), wrong
        self.lines: list[str] = []
        self.ends = 0

    async def start(self, line: str, stop: object) -> str | None:
        self.lines.append(line)
        return self.wrong

    async def port(self) -> int | None:
        return self.ports.pop(0) if len(self.ports) > 1 else self.ports[0]

    async def end(self) -> None:
        self.ends += 1


async def of(
    table: Table,
    *looks: str,
    serves: str | None = None,
    server: Server | None = None,
    copies: Copies | None = None,
) -> Pictured:
    async def give(one: object) -> None:
        table.said.append("given")

    return await taken(
        table,  # type: ignore[arg-type]
        copies or Copies(),  # type: ignore[arg-type]
        COMMIT,
        looks,
        serves,
        NEVER,
        give=give,
        trial=lambda _: server or Server(),  # type: ignore[arg-type, return-value]
    )


# Where one looks --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("at", "opens"),
    [
        ("index.html", ("index.html", "")),
        ("./site//a.html#two", ("site/a.html", "#two")),
        ("a.html?b=../c#/d", ("a.html", "?b=../c#/d")),
        ("a b.html", ("a b.html", "")),
        ("http://127.0.0.1:1/a", ("http:/127.0.0.1:1/a", "")),
        *((one, None) for one in ("", "#a", "?a", "/etc/passwd", "../a", "a/../../b", ".")),
    ],
)
def test_a_place_is_a_path_inside_the_project_or_none(
    at: str, opens: tuple[str, str] | None
) -> None:
    assert file_of(at) == opens


def test_only_the_very_file_is_a_file() -> None:
    line = f"100644 blob {COMMIT}\ta\nb\0".encode()
    assert is_a_file(line, "a\nb") and not is_a_file(line, "a") and not is_a_file(b"", "")
    assert not is_a_file(f"120000 blob {COMMIT}\ta\0".encode(), "a")


async def test_a_file_is_opened_as_a_file_with_no_port_at_both_sizes(tmp_path: Path) -> None:
    table = Table(tmp_path, ["a b/pàge.html"])
    gave = await of(table, "a b/pàge.html?x=1#two")
    address = f"file://{tmp_path}/project/copy/a%20b/p%C3%A0ge.html?x=1#two"
    assert table.said == [(address, None, True)] * 2
    assert [(one.at, one.size) for one in gave.pictures] == [
        ("a b/pàge.html?x=1#two", PHONE),
        ("a b/pàge.html?x=1#two", SCREEN),
    ]
    assert gave.missing == ()


async def test_the_browser_starts_on_a_folder_of_the_pictures_and_on_no_other(
    tmp_path: Path,
) -> None:
    """The two times ELA starts it: to try its fence, with no page, and for each picture. Never
    without ``--user-data-dir``, which would be the profile of whoever uses the Mac."""
    table = Table(tmp_path, ["index.html"])
    argvs: list[tuple[str, ...]] = []

    def seen(path: Path, argv: tuple[str, ...]) -> Ran:
        argvs.append(argv)
        return draws(path, argv)

    table.shot = seen
    await of(table, "index.html")

    async def proved(fence: Fence, argv: tuple[str, ...]) -> None:
        assert fence.kind is FenceKind.PREVIEW and fence.writes == (shop.places.preview,)
        argvs.append(argv)

    made, _ = scripted(tmp_path)
    shop = made.shop
    shop._proved = proved  # type: ignore[method-assign]  # noqa: SLF001
    assert await shop.preview_holds(BROWSER, module.QUIET) is None
    of_the_pictures = [
        *[f"--user-data-dir={table.places.preview}/profile"] * 2,
        f"--user-data-dir={shop.places.preview}/waits",
    ]
    assert [[one for one in argv if "user-data-dir" in one] for argv in argvs] == [
        [one] for one in of_the_pictures
    ]


async def test_what_is_kept_is_what_was_taken_under_the_name_of_what_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = Table(tmp_path, ["a.html"])
    gave = await of(table, "a.html")
    for one in gave.pictures:
        content = kept(table.places, one.digest)
        assert content is not None and hashlib.sha256(content).hexdigest() == one.digest
    digest = gave.pictures[0].digest
    file = table.places.pictures / f"{digest}.png"
    assert sorted(one.suffix for one in table.places.pictures.iterdir()) == [".png", ".png"]
    # A picture somebody changed, a link in its place, and a name that is not one: there is none.
    file.write_bytes(png(PHONE, b"another"))
    assert kept(table.places, digest) is None
    file.unlink()
    assert kept(table.places, digest) is None
    other = tmp_path / "other"
    other.write_bytes(png(PHONE, f"file://{tmp_path}/project/copy/a.html".encode()))
    assert hashlib.sha256(other.read_bytes()).hexdigest() == digest
    file.symlink_to(other)
    assert kept(table.places, digest) is None
    # A name that is not one is not even looked for.
    monkeypatch.setattr(module, "_bytes_of", lambda path: pytest.fail(f"it opened {path}"))
    for name in ("../" + "a" * 61, "a" * 63, "a" * 64 + "\n", "A" * 64, ""):
        assert kept(table.places, name) is None


# What does not come -----------------------------------------------------------------------------


async def test_a_page_has_a_second_chance_as_it_is_when_it_loads(tmp_path: Path) -> None:
    table = Table(tmp_path, ["a.html"])

    def slow(path: Path, argv: tuple[str, ...]) -> Ran:
        path.write_bytes(b"half")
        if AFTER_IT_LOADED in argv:
            return ended(ending=Ending.TIMED_OUT)
        return draws(path, argv)

    table.shot = slow
    gave = await of(table, "a.html")
    assert [patient for _, _, patient in table.said] == [True, False] * 2
    assert len(gave.pictures) == 2 and gave.missing == ()


def link(path: Path, argv: tuple[str, ...]) -> Ran:
    path.symlink_to(path.parent.parent.parent / "secret")
    return ended()


def folder(path: Path, argv: tuple[str, ...]) -> Ran:
    path.mkdir()
    return ended()


def pipe(path: Path, argv: tuple[str, ...]) -> Ran:
    os.mkfifo(path)
    return ended()


def writes(content: bytes) -> Shot:
    def shot(path: Path, argv: tuple[str, ...]) -> Ran:
        path.write_bytes(content)
        return ended()

    return shot


NO_PICTURE: dict[str, tuple[Shot, str]] = {
    "nothing": (lambda path, argv: ended(), "no picture came out: FileNotFoundError"),
    "a link": (link, "no picture came out: OSError"),
    "a folder": (folder, "what came out is no picture"),
    "a pipe": (pipe, "what came out is no picture"),
    "too little": (writes(b"\x89PNG"), "what came out is no picture"),
    "too much": (writes(png(PHONE) + b"x" * 200), "or is too big for one"),
    "a text": (writes(b"some words, and not a picture"), "not a picture of that size"),
    "another picture": (writes(b"\x89PNG\r\n\x1a\n" + b"x" * 40), "not a picture of that size"),
    "a size and no picture": (writes(b"GIF89a.." + png(PHONE)[8:]), "not a picture of that size"),
    "it never ends": (
        lambda path, argv: ended(ending=Ending.TIMED_OUT),
        "the page was never ready, in 15 seconds",
    ),
    "it falls": (
        lambda path, argv: ended(ending=Ending.SIGNALLED, signal=11),
        "the browser stopped: signalled 11",
    ),
    "it says no": (lambda path, argv: ended(3), "the browser stopped: exited 3"),
    "it is stopped": (
        lambda path, argv: ended(ending=Ending.STOPPED, failure="too much\u2028memory"),
        "the browser stopped: too much<U+2028>memory",
    ),
}


@pytest.mark.parametrize("name", NO_PICTURE)
async def test_what_is_not_a_picture_is_none_and_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setattr(module, "PICTURE_MOST", 200)
    (tmp_path / "secret").write_bytes(png(PHONE))
    table = Table(tmp_path, ["a.html"])
    table.shot, why = NO_PICTURE[name]
    gave = await of(table, "a.html")
    assert gave.pictures == () and len(gave.missing) == 2
    assert gave.missing[0].startswith("a.html, as on a phone: ")
    assert gave.missing[1].startswith("a.html, as on a screen: ")
    assert why.lower() in gave.missing[0].lower()
    assert list(table.places.pictures.iterdir()) == []


async def test_a_picture_of_one_size_is_not_of_the_other(tmp_path: Path) -> None:
    table = Table(tmp_path, ["a.html"])
    table.shot = writes(png(PHONE))
    gave = await of(table, "a.html")
    assert [one.size for one in gave.pictures] == [PHONE] and len(gave.missing) == 1


async def test_a_mac_without_the_browser_takes_none(tmp_path: Path) -> None:
    table = Table(tmp_path, ["a.html"])
    table.found = None
    assert await of(table, "a.html") == Pictured((), (NOT_INSTALLED,)) and table.said == []


async def test_a_file_that_is_not_of_the_work_is_not_looked_for_on_the_disk(tmp_path: Path) -> None:
    table = Table(tmp_path, ["a.html"])
    gave = await of(table, "gone.html", "../a.html", "a.html")
    assert gave.missing == (
        "gone.html: it is not a file of the work",
        "../a.html: it is not a file of the work",
    )
    assert len(gave.pictures) == 2 and len(table.said) == 2


async def test_a_copy_that_is_not_made_or_a_fence_that_does_not_hold_opens_nothing(
    tmp_path: Path,
) -> None:
    table = Table(tmp_path, ["a.html"])
    with pytest.raises(Refused, match="not the work") as no:
        await of(table, "a.html", copies=Copies(Taken(None, "not the work", WORK_REFUSED)))
    assert no.value.code == WORK_REFUSED
    table.preview_wrong = "the fence did not hold"
    with pytest.raises(Refused, match="did not hold") as no:
        await of(table, "a.html")
    assert no.value.code == FENCE_NOT_HELD
    table.preview_wrong, table.hands_wrong = None, "the hands do not hold"
    with pytest.raises(Refused, match="the hands do not hold") as no:
        await of(table, "/", serves="npm start")
    assert no.value.code == FENCE_NOT_HELD and table.said == []


# What a server shows ----------------------------------------------------------------------------


async def test_the_files_come_before_the_server_that_could_write_them(tmp_path: Path) -> None:
    table, server = Table(tmp_path, ["a.html"]), Server()
    gave = await of(table, "/b?c=d e", "a.html", serves="npm start", server=server)
    assert [one if isinstance(one, str) else one[:2] for one in table.said] == [
        *[(f"file://{tmp_path}/project/copy/a.html", None)] * 2,
        "given",
        *[("http://127.0.0.1:47600/b?c=d%20e", 47_600)] * 2,
    ]
    assert [one.at for one in gave.pictures] == ["a.html", "a.html", "/b?c=d e", "/b?c=d e"]
    assert (server.lines, server.ends) == (["npm start"], 1)
    assert gave.serves == "npm start"
    of_files = await of(table, "a.html", serves="npm start", server=Server())
    assert of_files.pictures and of_files.serves is None, "nothing was started with it"


async def test_a_path_that_would_leave_the_server_is_a_path_of_it(tmp_path: Path) -> None:
    table = Table(tmp_path)
    await of(table, "//evil.example/a", "/@evil.example", serves="s", server=Server())
    assert {one[0] for one in table.said if one != "given"} == {
        "http://127.0.0.1:47600//evil.example/a",
        "http://127.0.0.1:47600/@evil.example",
    }


async def test_what_a_server_would_show_and_does_not_is_said(tmp_path: Path) -> None:
    table = Table(tmp_path)
    gave = await of(table, "/a", "/b", server=Server())
    assert gave.missing == ("/a: nothing says what serves it", "/b: nothing says what serves it")
    server = Server(wrong="it ended: exit 1")
    gave = await of(table, "/a", "/b", serves="npm start", server=server)
    why = "/a, /b: the server did not start: it ended: exit 1"
    assert gave == Pictured((), (why,), "npm start")
    assert server.ends == 1 and table.said == ["given"]


@pytest.mark.parametrize(
    ("ports", "shots", "pictures"),
    [((None,), 0, 0), ((47_600, None), 2, 0), ((47_600, 47_600, 47_600, None), 4, 2)],
)
async def test_a_picture_is_of_the_server_only_if_it_was_there_before_and_after(
    tmp_path: Path, ports: tuple[int | None, ...], shots: int, pictures: int
) -> None:
    """Between the two looks somebody else could have taken its port: that picture is of nobody."""
    table, server = Table(tmp_path), Server(*ports)
    gave = await of(table, "/a", "/b", serves="npm start", server=server)
    assert len([one for one in table.said if one != "given"]) == shots
    assert len(gave.pictures) == pictures and len(gave.missing) == 1
    assert gave.missing[0].endswith(": the server went away") and server.ends == 1
