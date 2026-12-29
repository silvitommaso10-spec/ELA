"""Who downloads the packages of a project (M14.7, decision 38; ADR 0083 §5).

The hands have no network, so that no program of the project can send the project out. Somebody has
to fetch what the project is built with, and it is a fence of its own: it sees the names it is
asked for and the folder of what it has fetched before, it reaches the declared sites through its
proxy, and **it does not see the copy**. What it brings back the hands install, with no network.

**And it runs nothing it brings.** An installer runs programs of the packages: npm the scripts of
an installation, pip the ``setup.py`` of a source. npm is told not to, and they run later, in the
hands; pip is told to take only what is already built, and refuses a source with its own words.
Measured with two false indexes before this was written: a script that leaves a mark leaves it in
the hands and never here.

**What is left**: the names are the session's words, and a name can carry a few of them out. So a
name is a name — :func:`refused` — and never an address, a path, a file or an option.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from ela.ports import Command

__all__ = ["MANAGERS", "SITES", "Toolchain", "command", "refused", "toolchain"]

SITES: Final[Mapping[str, tuple[str, ...]]] = {
    "pip": ("pypi.org", "files.pythonhosted.org"),
    "npm": ("registry.npmjs.org",),
}
"""The sites each manager needs: the ones a user says yes to, by name, when a project is born."""
MANAGERS: Final = tuple(sorted(SITES))
NAMES_MOST: Final = 50
NAME_CHARS: Final = 120
SECONDS: Final = 600.0

_VERSION: Final = r"[A-Za-z0-9.*+!_-]+"
_PIP: Final = re.compile(
    r"[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?"
    r"(\[[A-Za-z0-9._-]+(,[A-Za-z0-9._-]+)*\])?"
    rf"((===|==|~=|!=|<=|>=|<|>){_VERSION}(,(===|==|~=|!=|<=|>=|<|>){_VERSION})*)?"
)
_NPM: Final = re.compile(
    r"(@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*"
    r"(@(\^|~|>=|<=|>|<)?[A-Za-z0-9][A-Za-z0-9.+-]*)?"
)
_GRAMMAR: Final = {"pip": _PIP, "npm": _NPM}
_FILES: Final = (".tgz", ".tar", ".tar.gz", ".tar.bz2", ".zip", ".whl")
"""How the name of a file ends: both managers would read it as a path."""


class Toolchain:
    """The programs of this Mac that build a project, each at its real path, and what each one
    starts to be itself: found by the composition, never by the session."""

    def __init__(
        self, *, python: Path | None, node: Path | None, npm: Path | None, also: Sequence[Path] = ()
    ) -> None:
        self.python = python
        self.node = node
        self.npm = npm
        self.also = tuple(also)

    def programs(self) -> tuple[Path, ...]:
        """What the fetcher's fence lets start: these, and no shell."""
        return tuple(one for one in (self.python, self.node, *self.also) if one is not None)


def toolchain(
    developer: Path = Path("/Library/Developer/CommandLineTools"),
    prefixes: Sequence[Path] = (Path("/usr/local"), Path("/opt/homebrew")),
) -> Toolchain:
    """The Python of the developer tools and the first Node of ``prefixes``, at their real paths:
    a fence lets start a file, not the link that leads to it. Whoever launched ELA has no word in
    it: no ``PATH`` is read."""
    python = developer / "usr/bin/python3"
    versions = developer / "Library/Frameworks/Python3.framework/Versions"
    also = {
        path.resolve()
        for form in ("*/bin/python3*", "*/Resources/Python.app/Contents/MacOS/Python")
        for path in versions.glob(form)
        if not path.name.endswith("-config")
    }
    node = next((one / "bin/node" for one in prefixes if (one / "bin/npm").exists()), None)
    return Toolchain(
        python=python if python.exists() else None,
        node=None if node is None else node.resolve(),
        npm=None if node is None else node.with_name("npm").resolve(),
        also=sorted(also),
    )


def refused(manager: str, names: Sequence[str]) -> str | None:
    """Why these names are not fetched, or ``None``. In words, for the session."""
    grammar = _GRAMMAR.get(manager)
    if grammar is None:
        return f"there is no manager {manager!r}: use one of {', '.join(MANAGERS)}"
    if not 0 < len(names) <= NAMES_MOST:
        return f"name between one and {NAMES_MOST} packages at a time"
    for name in names:
        a_file = name.casefold().endswith(_FILES)
        if len(name) > NAME_CHARS or a_file or grammar.fullmatch(name) is None:
            return (
                f"{name[:NAME_CHARS]!r} is not the name of a package with, at most, its version: "
                "an address, a path or an option is not fetched"
            )
    return None


def waiting(manager: str, command: Command) -> tuple[str, ...]:
    """The program of ``command``, that only reads its input: what the fence is proved with."""
    reads = ("-I", "-c", "import sys; sys.stdin.read()") if manager == "pip" else ("-",)
    return (command.argv[0], *reads)


def command(
    manager: str,
    names: Sequence[str],
    tools: Toolchain,
    *,
    into: Path,
    scratch: Path,
    proxy: str,
    certificates: Path | None = None,
) -> Command | None:
    """The one command that fetches ``names`` into ``into``, or ``None`` when this Mac does not
    have the program. The names come last, after ``--``: none is ever read as an option."""
    if manager == "pip":
        if tools.python is None:
            return None
        argv = [
            str(tools.python),
            *("-I", "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-input"),
            *("--retries", "2"),  # a refused site is refused again: five tries are eight seconds
            *(() if certificates is None else ("--cert", str(certificates))),
            *("download", "--no-cache-dir", "--only-binary=:all:"),
            *("--index-url", "https://pypi.org/simple/", "-d", str(into / "pip")),
        ]
    else:
        if tools.node is None or tools.npm is None:
            return None
        argv = [
            *(str(tools.node), str(tools.npm), "install", "--ignore-scripts"),
            *("--no-audit", "--no-fund", "--no-update-notifier"),
            *("--registry", "https://registry.npmjs.org/"),
            *("--cache", str(into / "npm"), "--prefix", str(scratch / "tree")),
        ]
    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(scratch),
        "TMPDIR": str(scratch),
        "LANG": "C.UTF-8",
        "HTTPS_PROXY": proxy,
        "PIP_CONFIG_FILE": "/dev/null",
        "npm_config_userconfig": str(scratch / "no-user-config"),
        "npm_config_globalconfig": str(scratch / "no-global-config"),
        **({} if certificates is None else {"NODE_EXTRA_CA_CERTS": str(certificates)}),
    }
    return Command(
        argv=(*argv, "--", *names),
        environment=tuple(environment.items()),
        folder=str(scratch),
        timeout=SECONDS,
        grace=2.0,
        head=4_000,
        tail=16_000,
    )
