"""The fences of a project's session, written by one function (M14.7, ADR 0083 §1).

A session of Claude Code that works on a project runs commands ELA did not choose. What keeps them
where they belong is the kernel of macOS — Seatbelt, asked through ``sandbox-exec`` — and what the
kernel is told is the text :func:`profile` writes. **One function, and no place to add a rule by
hand** (architecture rule 78): closed by default, opened by name, the refusals after every
permission — in Seatbelt the last rule that matches wins —, and the mark as the last line of all, so
that a profile cut short carries no mark and nothing starts in it.

One fence per trade (:class:`FenceKind`), because one alone does not hold: a command of the session
could read the login of the session. So Claude Code runs in one fence with no tools of its own, and
every command runs in another that cannot see the login (measured, M9 and M12 of the milestone).

**What the lists below are**: the places of the system a program reads to be a program at all, the
six services of ``launchd`` without which nothing starts, and — by their absolute paths — the
programs that would be a way out. Each was measured on a kernel of macOS 26, where the list a mere
``allow default`` leaves open was not (M1). Nothing here reads the machine: the text is a function
of a :class:`Fence`, and whether the kernel applies it is asked of the kernel (``kernel.py``).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

__all__ = ["FORBIDDEN_NAMES", "HOMES", "MARK_PREFIX", "Fence", "FenceKind", "profile"]

MARK_PREFIX: Final = "ela.fence."
"""How the mark of a fence begins: a name of a service that does not exist, allowed by the last line
of the profile and by nothing else, so that asking the kernel about it says which fence a process is
in."""

HOMES: Final = (Path("/Users"), Path("/Volumes"))
"""Where the names of people's files are: a fence cannot even ask whether one exists there."""

PATH_MOST: Final = 500
"""The longest path of a fence: a longer string of the profile would not be read, and the fence
would not start."""

FORBIDDEN_NAMES: Final = (".git", ".claude", ".mcp.json", "HEAD")
"""The names the hands may not create anywhere in a copy, whatever their capitals (decision 56): a
nested repository, a project's settings for Claude Code and its servers, and the file that makes a
folder a repository. The tools of a session say so before the kernel does."""


class FenceKind(StrEnum):
    """The trades, one fence each."""

    HEAD = "head"
    """Claude Code, with no tool of its own: it reaches the provider through the proxy, writes its
    configuration, and starts nothing but itself and the stand-in of ``security``."""
    LOGIN = "login"
    """Claude Code while the user logs in by hand: the head, plus the terminal and a listening
    socket on this Mac. No session ever has it."""
    HANDS = "hands"
    """Every command of the session: the copy and a temporary folder, and no network. It reaches the
    trial server while there is one, and listens nowhere."""
    SERVER = "server"
    """The trial server of the project: the hands, and the one port it listens on. A fence of its
    own, so that ELA tells its processes from every other command, and ends them alone."""
    JUDGE = "judge"
    """Who reads the diff and says whether a stage is done: reads the copy and writes nothing."""
    PREVIEW = "preview"
    """The browser that takes the pictures: it reads the copy and has no network, or reaches the
    port of the trial server and reads no copy."""
    ARCHIVE = "archive"
    """The git of ELA: its private repository, and never the copy of the session."""
    FETCH = "fetch"
    """Who downloads the packages: the network of the declared sites, and never the copy."""


_BREW: Final = tuple(
    f"/opt/homebrew/{name}"
    for name in ("bin", "Cellar", "opt", "lib", "include", "share", "Frameworks")
)
_SYSTEM: Final = (
    "/usr/bin",
    "/usr/sbin",
    "/usr/lib",
    "/usr/libexec",
    "/usr/share",
    "/bin",
    "/sbin",
    "/System",
    "/Library/Developer",
    "/Library/Apple",
    "/Library/Frameworks",
    "/Library/Preferences/Logging",
    "/Library/Managed Preferences",
    "/Library/Application Support/ClaudeCode",
    "/private/etc",
    "/private/var/db/timezone",
    "/private/var/db/dyld",
    "/private/var/select",
    "/private/var/db/xcode_select_link",
)
_TOOLCHAINS: Final = (
    "/usr/local/bin",
    "/usr/local/lib",
    "/usr/local/include",
    "/usr/local/share",
    "/Applications/Xcode.app",
    *_BREW,
    "/opt/homebrew/etc/openssl@3",
    "/opt/homebrew/etc/openssl@4",
    "/opt/homebrew/etc/ca-certificates",
)
"""What a project is built with, beyond the system: read by the hands and by who downloads."""
_PROGRAMS: Final = (
    "/usr/bin",
    "/usr/sbin",
    "/usr/lib",
    "/usr/libexec",
    "/usr/local/bin",
    "/usr/local/lib",
    "/bin",
    "/sbin",
    "/System/Library/Frameworks",
    "/System/Library/PrivateFrameworks",
    "/System/Cryptexes",
    "/Library/Developer",
    *_BREW,
)
"""What the hands may start: the system's programs and the toolchains, less :data:`_NEVER`."""
_NEVER: Final = (
    "/usr/bin/security",
    "/usr/bin/osascript",
    "/usr/bin/open",
    "/bin/launchctl",
    "/usr/bin/crontab",
    "/usr/bin/at",
    "/usr/bin/sudo",
    "/usr/bin/su",
    "/usr/bin/login",
    "/usr/bin/hdiutil",
    "/usr/sbin/diskutil",
    "/usr/bin/ssh-agent",
    "/usr/bin/ssh-add",
)
"""The programs of the system that lead out of a fence, or to what outlives it."""
_JUDGE_PROGRAMS: Final = ("/bin/cat", "/usr/bin/grep", "/bin/ls", "/bin/sh", "/bin/bash")
_ARCHIVE_PROGRAMS: Final = ("/Library/Developer/CommandLineTools/usr",)
_SERVICES: Final = (
    "com.apple.system.notification_center",
    "com.apple.system.opendirectoryd.libinfo",
    "com.apple.system.opendirectoryd.membership",
    "com.apple.logd",
    "com.apple.system.logger",
    "com.apple.bsd.dirhelper",
)
_DEVICES: Final = (
    "/dev/null",
    "/dev/zero",
    "/dev/random",
    "/dev/urandom",
    "/dev/ptmx",
    "/dev/dtracehelper",
    "/dev/stdin",
    "/dev/stdout",
    "/dev/stderr",
)
_SETTINGS_FILES: Final = ("settings.json", "settings.local.json", "CLAUDE.md")
_SETTINGS_FOLDERS: Final = (
    "hooks",
    "commands",
    "agents",
    "skills",
    "plugins",
    "rules",
    "output-styles",
    "workflows",
)
"""What Claude Code would obey in its configuration folder: no session may write it, or the next
one would start with it."""

_WITH_THE_PROXY: Final = frozenset({FenceKind.HEAD, FenceKind.LOGIN, FenceKind.FETCH})
_MAY_HAVE_THE_PROXY: Final = _WITH_THE_PROXY | {FenceKind.ARCHIVE}
_WITH_THE_STAND_IN: Final = frozenset({FenceKind.HEAD, FenceKind.LOGIN})
_OF_THE_SESSION: Final = frozenset({FenceKind.HANDS, FenceKind.SERVER})
"""Who runs what the session wrote, in the copy."""
_WITH_TRIAL_PORTS: Final = _OF_THE_SESSION | {FenceKind.PREVIEW}
_WITH_THE_TOOLCHAINS: Final = _OF_THE_SESSION | {FenceKind.FETCH}


@dataclass(frozen=True, slots=True)
class Fence:
    """What one fence opens, by name. Every path is absolute and real: the kernel compares the
    path a file really has, and a rule on a link would open nothing — or something else."""

    kind: FenceKind
    mark: str
    writes: tuple[Path, ...] = ()
    """Folders it reads and writes; the folder itself is not to be removed or renamed."""
    reads: tuple[Path, ...] = ()
    """Folders it only reads."""
    files: tuple[Path, ...] = ()
    """Single files it only reads."""
    programs: tuple[Path, ...] = ()
    """Single programs it may start, beyond those of its trade."""
    closed: tuple[Path, ...] = ()
    """ELA's own places: shut whatever the rest says, but for what is named above."""
    homes: tuple[Path, ...] = HOMES
    copy: Path | None = None
    """The hands' and the server's: the repository they work in, whose ``.git`` they use and do not
    reconfigure."""
    configuration: Path | None = None
    """The head's and the login's: the folder of Claude Code, whose settings no session writes."""
    stand_in: Path | None = None
    """The head's and the login's: the program that answers in the place of ``security``."""
    proxy: int | None = None
    """The port, on this Mac, of the proxy that is this fence's only way out."""
    trial_ports: tuple[int, ...] = ()
    """The port of a trial server: the server listens there, the hands and the preview reach it."""
    terminal: Path | None = None
    """The login's: the terminal the user types in."""

    def __post_init__(self) -> None:
        kind = self.kind
        for path in (
            *self.writes,
            *self.reads,
            *self.files,
            *self.programs,
            *self.closed,
            *self.homes,
            *(one for one in (self.copy, self.configuration, self.stand_in, self.terminal) if one),
        ):
            _refuse_an_unspeakable_path(path)
        if not re.fullmatch(re.escape(f"{MARK_PREFIX}{kind}.") + "[0-9a-f]{32}", self.mark):
            raise ValueError(f"the mark of a {kind} fence is {MARK_PREFIX}{kind}.<32 hex digits>")
        for what, there, wanted, allowed in (
            ("a copy", self.copy is not None, kind in _OF_THE_SESSION, kind in _OF_THE_SESSION),
            (
                "a configuration",
                self.configuration is not None,
                kind in _WITH_THE_STAND_IN,
                kind in _WITH_THE_STAND_IN,
            ),
            (
                "a stand-in",
                self.stand_in is not None,
                kind in _WITH_THE_STAND_IN,
                kind in _WITH_THE_STAND_IN,
            ),
            (
                "a terminal",
                self.terminal is not None,
                kind is FenceKind.LOGIN,
                kind is FenceKind.LOGIN,
            ),
            (
                "the proxy",
                self.proxy is not None,
                kind in _WITH_THE_PROXY,
                kind in _MAY_HAVE_THE_PROXY,
            ),
            (
                "trial ports",
                bool(self.trial_ports),
                kind is FenceKind.SERVER,
                kind in _WITH_TRIAL_PORTS,
            ),
        ):
            if there and not allowed:
                raise ValueError(f"a {kind} fence does not have {what}")
            if wanted and not there:
                raise ValueError(f"a {kind} fence needs {what}")
        if self.copy is not None and self.copy not in self.writes:
            raise ValueError("the copy is one of the folders the hands write")


def _refuse_an_unspeakable_path(path: Path) -> None:
    """A path goes into the text of the profile: one that is not absolute, that climbs, or that
    holds a quote, a backslash, a control character or a «^» — which an expression of Seatbelt
    reads as «anything but» — is never written there."""
    text = str(path)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("a path of a fence is absolute and does not climb")
    if len(text) > PATH_MOST:
        raise ValueError("a path of a fence is longer than a profile can carry")
    if any(character in '"\\^' or not character.isprintable() for character in text):
        raise ValueError("a path of a fence holds a character a profile cannot carry")


# --- The words of the language ----------------------------------------------------------


def _quoted(value: object) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def _folders(paths: Iterable[object]) -> str:
    return " ".join(f"(subpath {_quoted(path)})" for path in paths)


def _names(paths: Iterable[object]) -> str:
    return " ".join(f"(literal {_quoted(path)})" for path in paths)


def _expressions(*patterns: str) -> str:
    return " ".join(f'(regex #"{pattern}")' for pattern in patterns)


def _escaped(path: Path) -> str:
    """A path as a regular expression of Seatbelt that matches only it."""
    return re.sub(r"([.^$*+?()\[\]{}|])", r"[\1]", str(path))


_FOLDS: Final = {"s": "([sS]|\u017f)", "k": "([kK]|\u212a)"}
"""The two letters the volume of macOS folds with a letter that is not theirs in capitals: ``ſ``
and the sign of the kelvin."""


def _any_case(name: str) -> str:
    """``name`` in every spelling the volume takes for the same name."""
    return "".join(
        _FOLDS.get(letter, f"[{letter}{letter.upper()}]" if letter.isalpha() else f"[{letter}]")
        for letter in name.lower()
    )


def _above(paths: Iterable[object]) -> list[str]:
    """Every folder above ``paths``: a program walks them, and reads nothing of them."""
    above: set[str] = set()
    for path in paths:
        parts = str(path).split("/")
        above.update("/".join(parts[:end]) or "/" for end in range(1, len(parts)))
    return sorted(above)


_REPOSITORY: Final = (f"/{_any_case('.git')}(/|$)", f"/{_any_case('.claude')}(/|$)")
_SERVERS: Final = f"/{_any_case('.mcp.json')}$"
_HEAD_FILE: Final = f"/{_any_case('head')}([.]lock)?$"
_IN_GIT: Final = (
    "objects/([0-9a-f][0-9a-f]|pack)(/|$)",
    "refs/(heads|tags|stash)",
    "logs/(HEAD|refs)",
    "(HEAD|index|index[.]stash[.][0-9]+|packed-refs|ORIG_HEAD|COMMIT_EDITMSG|MERGE_HEAD|MERGE_MSG"
    "|MERGE_MODE|AUTO_MERGE|CHERRY_PICK_HEAD|REVERT_HEAD)([.]lock)?$",
)
"""What a commit, a branch, a merge and a stash write under ``.git``: nothing a git would obey."""


_LOOKED_FOR_ABOVE: Final = (
    "node_modules(/.*)?",
    "(package|package-lock|tsconfig|jsconfig|lerna|nx|turbo)[.]json",
    "(yarn|pnpm-lock|pnpm-workspace|bun)[.](lock|lockb|yaml)",
    "[.](npmrc|yarnrc|editorconfig|browserslistrc|babelrc|eslintrc|prettierrc|swcrc)([.][a-z]+)?",
    "(babel|eslint|postcss|prettier|tailwind|vite|vitest|jest|next)[.]config[.][a-z]+",
    "[.]?pytest[.]ini",
    "(pyproject[.]toml|tox[.]ini|setup[.]cfg|setup[.]py|conftest[.]py|mypy[.]ini|ruff[.]toml)",
)
"""The names a project's tools look for in every folder above the project. For these alone, and only
in the folders above the copy, the kernel answers that a file **is not there** when it is not: with
the refusal it gives of every other name, Node and pytest stop instead of going on, and ``npm test``
does not run (measured on 2026-12-25). What such a file holds stays closed, and one that is there
stays refused: all a command learns is whether one of these names exists above the copy."""


def _above_the_copy(copy: Path) -> str:
    """One expression for each folder and each group of names: ``sandbox-exec`` does not read a
    string of more than a thousand characters or so, and one for all of them was longer than that
    as soon as the project was in a folder with a long name (measured on 2026-12-25)."""
    above = ["" if folder == Path("/") else _escaped(folder) for folder in copy.parents]
    patterns = (f"^{folder}/{names}$" for folder in above for names in _LOOKED_FOR_ABOVE)
    return f"(allow file-test-existence {_expressions(*patterns)})"


_BROWSER: Final = (
    '(allow mach-register mach-lookup (global-name-regex #"^org[.]chromium[.]"))',
    '(allow iokit-open-service (iokit-registry-entry-class "IOPMrootDomain"))',
    '(allow iokit-open-user-client (iokit-user-client-class "RootDomainUserClient"))',
)
"""What Chromium needs to start, and no more: the names its own processes meet by, and the one
service of the power of the Mac. Without either of the last two it dies before it opens a page, and
with them it draws with no graphics driver at all (measured on 2026-12-26)."""


def profile(fence: Fence) -> str:
    """The text of ``fence``, whole. The order is the meaning: what is allowed, then what is
    refused whatever was allowed, then the mark."""
    kind = fence.kind
    system = (*_SYSTEM, *_TOOLCHAINS) if kind in _WITH_THE_TOOLCHAINS else _SYSTEM
    own = _ARCHIVE_PROGRAMS if kind is FenceKind.ARCHIVE else ()
    folders = _PROGRAMS if kind in _OF_THE_SESSION else own
    programs: tuple[object, ...] = fence.programs
    if kind is FenceKind.JUDGE:
        programs = (*programs, *_JUDGE_PROGRAMS)
    stand_in = () if fence.stand_in is None else (fence.stand_in,)
    named = (*fence.files, *programs, *stand_in)
    opened = (*fence.writes, *system, *fence.reads, *own)
    above = _above((*opened, *named))
    lines = [
        "(version 1)",
        "(deny default)",
        "(deny process-info*)",
        "(deny iokit*)",
        "(deny iokit-open-service)",
        "(deny iokit-get-properties)",
        "(deny nvram*)",
        "(deny darwin-notification-post)",
        f"(deny file-test-existence {_folders(fence.homes)})",
        "(allow process-fork)",
        "(allow process-info* (target self))",
        "(allow process-info* (target same-sandbox))",
        "(allow signal (target same-sandbox))",
        "(allow sysctl-read)",
        '(deny sysctl-read (sysctl-name-prefix "kern.proc"))',
        "(allow ipc-posix-sem)",
        '(allow ipc-posix-shm-read* (ipc-posix-name "apple.shm.notification_center"))',
        '(allow ipc-posix-shm* (ipc-posix-name-regex #"^/?(psm_|wnsm_)"))',
        "(allow pseudo-tty)",
        "(allow mach-lookup "
        + " ".join(f"(global-name {_quoted(name)})" for name in _SERVICES)
        + ")",
        f'(allow file-read* (literal "/") {_folders((*system, *fence.reads, *own))}'
        f" {_names(named)})",
        f"(allow file-read-metadata {_names(('/tmp', '/var', '/etc', *above))})",  # noqa: S108
        f"(allow file-test-existence {_names(('/', *above, *named))}"
        f" {_folders(('/dev', *opened))})",
        f'(allow file-read* file-write-data file-ioctl {_names(_DEVICES)} (subpath "/dev/fd"))',
        '(allow file-read* file-write* file-ioctl (require-all (regex #"^/dev/ttys[0-9]+$")'
        ' (extension "com.apple.sandbox.pty")))',
        '(allow file-read-metadata (subpath "/dev"))',
    ]
    if fence.writes:
        lines.append(f"(allow file-read* file-write* {_folders(fence.writes)})")
    if fence.terminal is not None:
        lines.append(
            f"(allow file-read* file-write-data file-ioctl {_names(('/dev/tty', fence.terminal))})"
        )
    written = fence.writes if kind in _OF_THE_SESSION else ()
    if folders or programs:
        lines.append(f"(allow process-exec* {_folders((*folders, *written))} {_names(programs)})")
    if stand_in:
        lines.append(f"(allow process-exec* {_names(stand_in)})")
    lines += _network(fence)
    if kind is FenceKind.PREVIEW:
        lines += _BROWSER
    if fence.writes:
        lines.append(f"(deny file-write* {_names(fence.writes)})")
    if fence.copy is not None:
        lines += _repository(fence.copy)
    if fence.configuration is not None:
        lines.append(
            f"(deny file-write* {_names(fence.configuration / name for name in _SETTINGS_FILES)}"
            f" {_folders(fence.configuration / name for name in _SETTINGS_FOLDERS)})"
        )
    if fence.closed:
        kept = f"{_folders((*fence.writes, *fence.reads, *own))} {_names((*named, *above))}"
        lines.append(
            "(deny file-read* file-write* process-exec* file-test-existence"
            f" (require-all (require-any {_folders(fence.closed)})"
            f" (require-not (require-any {kept}))))"
        )
    if fence.copy is not None:
        lines.append(_above_the_copy(fence.copy))
        lines.append(f"(deny process-exec* {_names(_NEVER)})")
    # A list that denies the deletion of a file denies it to ELA too, that has to throw it away.
    lines.append("(deny file-write-acl)")
    lines.append(f"(allow mach-lookup (global-name {_quoted(fence.mark)}))")
    return "\n".join(lines) + "\n"


def _network(fence: Fence) -> list[str]:
    """What the fence reaches on this Mac; nothing else has a rule, and so nothing else opens."""
    lines = ["(allow system-socket (socket-domain AF_UNIX))"]
    if fence.kind is FenceKind.LOGIN:
        # Claude Code takes a port at random for the browser's answer: the port cannot be named.
        lines.append('(allow network-bind network-inbound (local tcp4 "localhost:*"))')
    if fence.proxy is not None:
        lines.append(f'(allow network-outbound (remote tcp "localhost:{fence.proxy}"))')
    for port in fence.trial_ports:
        lines.append(f'(allow network-outbound (remote tcp "localhost:{port}"))')
        if fence.kind is FenceKind.SERVER:
            lines.append(f'(allow network-bind network-inbound (local tcp "localhost:{port}"))')
    if fence.kind in _OF_THE_SESSION:
        for folder in fence.writes:
            path = f"(subpath {_quoted(folder)})"
            lines.append(f"(allow network-bind (local unix-socket {path}))")
            lines.append(f"(allow network-outbound (remote unix-socket {path}))")
    return lines


def _repository(copy: Path) -> list[str]:
    """The names nobody creates in the copy, and what of its ``.git`` a commit writes."""
    git = copy / ".git"
    inside = f"^{_escaped(git)}"
    return [
        f"(deny file-write* {_expressions(*_REPOSITORY, _SERVERS, _HEAD_FILE)})",
        f"(allow file-write* {_expressions(*(f'{inside}/{one}' for one in _IN_GIT))})",
        "(deny file-write* "
        + _expressions(
            *(
                f"{inside}/(objects|refs|logs)/(.*/)?{name.removeprefix('/')}"
                for name in (*_REPOSITORY, _SERVERS)
            ),
            f"{inside}/(objects|refs)/(.*/)?{_HEAD_FILE.removeprefix('/')}",
            f"{inside}/logs/.+/{_HEAD_FILE.removeprefix('/')}",
        )
        + f" {_names((git / 'refs/heads', git / 'refs/tags', git / 'logs/refs'))})",
    ]
