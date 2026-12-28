"""The pictures of what a stage has to be looked at (M14.7, ADR 0084 §5).

**Of the commit that passed its check, and of nothing else**: a new copy of it, at a table of its
own, which no session ever wrote in. A page that is a file is opened as a file, as whoever takes the
work will open it: its browser has no network at all. What needs a server is served by the
project's own, in its fence, and then the browser reaches that port and reads no copy.

**The browser is an empty one, new for every picture, in a fence of its own**, and runs without the
sandbox it carries: two of them do not go one inside the other on macOS, and ELA's is the one that
holds (decision 49). What comes out of the fence is one file, which ELA opens without following a
link, up to a cap, and only if it is a picture of the size she asked for. Its name is its sha256.

**A picture that does not come says why, and stops nothing** (decision 133).
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import struct
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import suppress
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Final
from urllib.parse import quote

from ela.domain import Picture, PictureSize
from ela.infrastructure.machine.fences.copies import Copies, emptied
from ela.infrastructure.machine.fences.diffs import asked
from ela.infrastructure.machine.fences.looks import Refused
from ela.infrastructure.machine.fences.shown import visible
from ela.infrastructure.machine.fences.trial import Trial
from ela.infrastructure.machine.fences.workshop import Places, Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import FENCE_NOT_HELD, Ending, Pictured

__all__ = ["LOOK", "SIZES", "file_of", "is_a_file", "kept", "listed", "served", "taken"]

LOOK: Final = "look"
"""The table of the pictures: neither the copy of the session nor the ones of the check."""
SIZES: Final[Mapping[PictureSize, tuple[int, int, int]]] = MappingProxyType(
    {PictureSize.PHONE: (390, 844, 2), PictureSize.SCREEN: (1280, 800, 1)}
)
"""Width and height of the page, and how many dots of the picture each of its points is."""
PICTURE_MOST: Final = 8_000_000
"""The bytes of a picture: more than the worst one of these sizes takes."""
WAITS_SECONDS: Final = 15.0
"""How long a browser may take: a page that opens takes a fifth of a second."""
QUIET: Final = (
    "--no-sandbox",
    "--disable-gpu",
    "--use-mock-keychain",
    "--no-first-run",
    "--disable-background-networking",
    "--hide-scrollbars",
)
AFTER_IT_LOADED: Final = "--virtual-time-budget=5000"
"""Five seconds of the page's own clock, which go by at once: what it draws after it loaded is in
the picture. A page that keeps a stream open never gets there, and is taken as it is when it
loaded."""
NOT_INSTALLED: Final = "the browser that takes the pictures is not installed on this Mac"
_MAGIC: Final = b"\x89PNG\r\n\x1a\n"
_DIGEST: Final = re.compile(r"[0-9a-f]{64}")
_KEPT_IN_ADDRESSES: Final = "/?#&=%:@!$'()*+,;-._~"


def served(at: str) -> bool:
    """Whether ``at`` is asked of the server of the project, and is no file of it."""
    return at.startswith("/")


def file_of(at: str) -> tuple[str, str] | None:
    """The file of the project that ``at`` opens, and what the page reads after its name; ``None``
    when it is no path inside the project."""
    path, mark, rest = re.fullmatch("([^?#]*)([?#]?)(.*)", at, re.DOTALL).groups()  # type: ignore[union-attr]
    parts = PurePosixPath(path).parts
    if not parts or path.startswith("/") or ".." in parts:
        return None
    return str(PurePosixPath(*parts)), mark + rest


def listed(commit: str, path: str) -> tuple[str, ...]:
    """What asks git what ``path`` is in ``commit``: its own name, and no pattern of names."""
    return ("--literal-pathspecs", "ls-tree", "-z", commit, "--", path)


def is_a_file(said: bytes, path: str) -> bool:
    """Whether what git answered to :func:`listed` is that very file: no folder, no link."""
    for one in said.split(b"\0"):
        what, _, name = one.partition(b"\t")
        if name == path.encode(errors="surrogateescape"):
            return what.startswith((b"100644 blob ", b"100755 blob "))
    return False


async def taken(
    shop: Workshop,
    copies: Copies,
    commit: str,
    looks: Sequence[str],
    serves: str | None,
    stop: Halt,
    *,
    give: Callable[[Workshop], Awaitable[None]],
    trial: Callable[[Workshop], Trial] = Trial,
) -> Pictured:
    """The pictures of ``looks``, each at every size. ``give`` hands to the new table the packages
    that were downloaded, as to the tests of a check."""
    browser = shop.browser()
    if browser is None:
        return Pictured((), (NOT_INSTALLED,))
    table = shop.bench(LOOK)
    laid = await copies.lay(table, commit, stop)
    if laid.commit is None:
        raise Refused(laid.code, laid.why or "")
    wrong = await table.preview_holds(browser, QUIET)
    if wrong is not None:
        raise Refused(FENCE_NOT_HELD, wrong)
    camera = _Camera(table, browser, stop)
    # The files first: what the server writes in the copy is not in the commit.
    for at in [one for one in looks if not served(one)]:
        path, rest = file_of(at) or ("", "")
        if not path or not is_a_file(await asked(shop, listed(commit, path), stop), path):
            camera.missing.append(f"{at}: it is not a file of the work")
            continue
        address = (table.places.copy / path).as_uri() + quote(rest, safe=_KEPT_IN_ADDRESSES)
        await camera.take(at, address, None)
    addresses = [one for one in looks if served(one)]
    if addresses:
        await _of_the_server(camera, addresses, serves, table, stop, give, trial(table))
    return Pictured(
        tuple(camera.pictures), tuple(camera.missing), serves=serves if addresses else None
    )


async def _of_the_server(
    camera: _Camera,
    addresses: Sequence[str],
    serves: str | None,
    table: Workshop,
    stop: Halt,
    give: Callable[[Workshop], Awaitable[None]],
    server: Trial,
) -> None:
    """The pictures of what the project serves by itself. One taken while the server went away, or
    while somebody else was on its port, is none."""
    if serves is None:
        camera.missing.extend(f"{at}: nothing says what serves it" for at in addresses)
        return
    wrong = await table.hands_hold()
    if wrong is not None:
        raise Refused(FENCE_NOT_HELD, wrong)
    await give(table)
    try:
        wrong = await server.start(serves, stop)
        if wrong is not None:
            camera.missing.append(f"{', '.join(addresses)}: the server did not start: {wrong}")
            return
        for at in addresses:
            port = await server.port()
            before = len(camera.pictures)
            if port is not None:
                address = f"http://127.0.0.1:{port}{quote(at, safe=_KEPT_IN_ADDRESSES)}"
                await camera.take(at, address, port)
            if await server.port() is None:
                del camera.pictures[before:]
                camera.missing.append(f"{at}: the server went away")
                return
    finally:
        await server.end()


class _Camera:
    """What takes the pictures of one round, and what it has."""

    def __init__(self, table: Workshop, browser: Path, stop: Halt) -> None:
        self._table = table
        self._browser = browser
        self._stop = stop
        self.pictures: list[Picture] = []
        self.missing: list[str] = []

    async def take(self, at: str, address: str, port: int | None) -> None:
        for size in PictureSize:
            content = await self._shot(address, size, port)
            if isinstance(content, str):
                how = "as on a phone" if size is PictureSize.PHONE else "as on a screen"
                self.missing.append(f"{at}, {how}: {content}")
                continue
            digest = hashlib.sha256(content).hexdigest()
            _keep(self._table.places, digest, content)
            self.pictures.append(Picture(at=at, size=size, digest=digest))

    async def _shot(self, address: str, size: PictureSize, port: int | None) -> bytes | str:
        """One picture, or why there is none. The page has two chances: with time to draw what it
        draws after it loaded, and as it is when it loads."""
        width, height, dots = SIZES[size]
        folder = self._table.places.preview
        picture = folder / "picture.png"
        for patience in ((AFTER_IT_LOADED,), ()):
            emptied(folder)
            argv = (
                *(str(self._browser), *QUIET, *patience),
                *(f"--user-data-dir={folder / 'profile'}", f"--window-size={width},{height}"),
                *(f"--force-device-scale-factor={dots}", f"--screenshot={picture}", address),
            )
            ran = await self._table.look(self._browser, argv, self._stop, port, WAITS_SECONDS)
            if ran.ending is Ending.EXITED and ran.code == 0:
                return _read(picture, (width * dots, height * dots))
            if ran.ending is not Ending.TIMED_OUT:
                how = ran.failure or f"{ran.ending} {ran.code or ran.signal or ''}".strip()
                return f"the browser stopped: {visible(how)}"
        return f"the page was never ready, in {WAITS_SECONDS:.0f} seconds"


def _read(path: Path, size: tuple[int, int]) -> bytes | str:
    """The file the browser left, if it is a picture of this size. No link is followed, and nothing
    but a file is opened: whoever wrote it ran what the page said."""
    try:
        content = _bytes_of(path)
    except OSError as error:
        return f"no picture came out: {type(error).__name__}"
    if content is None:
        return "what came out is no picture, or is too big for one"
    head = content[:24]
    if head[:8] != _MAGIC or head[12:16] != b"IHDR" or struct.unpack(">II", head[16:]) != size:
        return "what came out is not a picture of that size"
    return content


def _bytes_of(path: Path) -> bytes | None:
    """The bytes of a file that is only a file, up to the cap; :class:`OSError` where there is
    none."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    descriptor = os.open(path, flags)
    if not stat.S_ISREG(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        return None
    with os.fdopen(descriptor, "rb") as file:
        content = file.read(PICTURE_MOST + 1)
    return content if 24 <= len(content) <= PICTURE_MOST else None


def _keep(places: Places, digest: str, content: bytes) -> None:
    """In the folder of the pictures, which no fence opens: whole, or not there."""
    fresh = places.pictures / f"{digest}.new"
    fresh.write_bytes(content)
    os.replace(fresh, places.pictures / f"{digest}.png")


def kept(places: Places, digest: str) -> bytes | None:
    """The picture with this sha256: what is on the disk under its name, if it is still that."""
    if not _DIGEST.fullmatch(digest):
        return None
    content = None
    with suppress(OSError):
        content = _bytes_of(places.pictures / f"{digest}.png")
    same = content is not None and hashlib.sha256(content).hexdigest() == digest
    return content if same else None
