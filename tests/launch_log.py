"""**The log of the launches**: where a launch of a browser that did not arrive had got to (M9.9).

What a red of M13.9e did not say. A launch of the browser of the profile that Playwright declares
``TimeoutError`` after its 180 seconds reaches the red as ``BrowserFailed: TimeoutError`` and
nothing else: the product keeps the type of the error, for a reason of its own, and the story
Playwright attaches to it — ``<launching>``, ``<launched> pid=…``, every line the browser wrote —
is lost; nor does anything say whether the browser was born, stopped, or dead. **Turned on by the
variable of the log of the suite** (``SUITE_LOG``, ``tests/suite_log.py``): without it nothing here
runs, and Playwright's functions are Playwright's.

**It wraps Playwright, never ELA**, in the process of pytest: the start of the driver
(``PlaywrightContextManager.__aenter__``, which ``start`` calls too) and the two launches of the
asynchronous ``BrowserType``. The value, the exception and the cancellation pass as they were; a
fault of the instrument is swallowed and counted in its lines. **It does not see** the window ELA
launches by itself, what a child process launches, nor ``playwright.sync_api``.

**Its lines are in a folder of their own**, :data:`FOLDER` inside the folder of the log: the readers
of that log read the ``*.jsonl`` beside them and never go down, so none meets a line that is not
its own — and the step of the CI carries the whole folder away. ``<worker>-<pid>.jsonl``, one line
when a driver or a launch begins and one when it ends, each written and closed at once: what never
comes back leaves its first. Each line has **two clocks**, the system's and the monotonic one — on
a Mac that sleeps the two part ways.

**While a launch is still** (:data:`LOOKS`), and **once more when its error comes back**, before it
is let through, the processes are looked at: by default **only the tree of the driver of that
launch**. The wide look — the browsers and the drivers of the other workers, the load — is turned
on by a variable of its own, :data:`WIDE`, and by nothing else.

**It is an instrument with an end**: M13.9e is its owner, and the commit that closes that diagnosis
takes this file away, or an ADR says why it stays (``tests/docs/test_the_launch_log_has_an_owner``).
"""

from __future__ import annotations

import asyncio
import functools
import itertools
import json
import os
import re
import signal
import socket
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from tests import suite_log

__all__ = ["FOLDER", "LOOKS", "PLACES", "WIDE", "Instrument", "clean", "configured", "place"]

WIDE: Final = "SUITE_LOG_WIDE"
"""Turns the wide look on. The job of ``make check`` in ``.github/workflows/ci.yml`` sets it, and a
diagnosis run of M13.9e; nothing else does."""
FOLDER: Final = "launches"
"""The folder of these lines, inside the folder of the log of the suite."""
LOOKS: Final = (60.0, 150.0)
"""When a launch that has not come back is looked at, in seconds from its beginning: above every
call ever seen of a test of a few launches (33.1 s), and half a minute before Playwright's 180. No
threshold of a test: a launch that arrives later leaves a line more."""
PS: Final = "/bin/ps"
PS_SECONDS: Final = 15.0
ERROR_SECONDS: Final = 5.0
"""How long a ``ps`` is waited for: while a launch is still nobody waits for it; when its error came
back the caller does."""
SAMPLE: Final = "/usr/bin/sample"
SAMPLE_SECONDS: Final = 28.0
"""How long the stack is waited for at the last look — it ends before Playwright's 180 s. Before it,
until the next look. On Chrome for Testing ``sample`` took 14 s on the Mac of 2026-12-04: one on the
process, the others for the symbols."""
INTERRUPTED_SECONDS: Final = 3.0
ROUNDS: Final = 3
THREAD: Final = "launch-log"
COLUMNS: Final = "pid=,ppid=,pgid=,stat=,etime=,time=,comm="
BROWSERS_AND_DRIVERS: Final = (
    "Google Chrome for Testing",
    "chrome",
    "headless_shell",
    "node",
    "MainThread",
)
"""How the names of the processes of a browser and of a driver begin — of the wide look alone.
``MainThread`` is what a Linux kernel calls the driver."""
LINES: Final = 60
WIDTH: Final = 300
ENTRIES: Final = 80
STACK: Final = 120
LAUNCHES: Final = ("launch", "launch_persistent_context")
"""The launches of Playwright's ``BrowserType`` that are followed."""
WRAPPED: Final = "_ela_launch_log"
"""The attribute of a function this module wrapped."""

_wall = time.time
_mono = time.monotonic
_cost = time.perf_counter
_Popen = subprocess.Popen


# ----------------------------------------------------------------------------------------
# The filter
# ----------------------------------------------------------------------------------------

VALUE = re.compile(r"(--[A-Za-z][\w-]*)(?:=|\s+(?!-))\S+")
PATH = re.compile(r"""(?<![\w/])(?:~|\.{1,2})?/[^"'`:;,()\[\]<>|]*""")
"""A path, to the end of the line or to what cannot be in the middle of a name: one that is in a
folder with a space in its name goes whole."""
MOMENT = re.compile(r"\d{4}/\d{6}")
"""The date and the time Chromium writes in its lines: the one slash that is not a path."""
LAUNCHING: Final = "<launching> "
LAUNCHED = re.compile(r"<launched> pid=(\d+)")


def private_names() -> dict[str, str]:
    """The names of this machine no line says — of its homes, its user, itself —, and what is
    written instead. Their paths go with every path (:data:`PATH`)."""
    said: dict[str, str] = {}
    for home in (os.environ.get("HOME", ""), os.environ.get("USERPROFILE", "")):
        said[short(home)] = "<home>"
    try:
        import pwd

        entry = pwd.getpwuid(os.getuid())
        said[short(entry.pw_dir)] = "<home>"
        said[entry.pw_name] = "<user>"
        called = entry.pw_gecos.replace(",", " ").split()
        said |= {name: "<user>" for name in called if len(name) > 2}
    except (ImportError, KeyError):
        said[os.environ.get("USERNAME", "")] = "<user>"
    host = socket.gethostname()
    said[host] = "<host>"
    said[host.partition(".")[0]] = "<host>"
    return {name: instead for name, instead in said.items() if len(name) > 1}


def _without_a_path(token: str) -> str:
    return "<path>" if "/" in MOMENT.sub("", token.replace("<path>", "")) else token


def clean(text: str, private: Mapping[str, str], width: int = WIDTH) -> str:
    """One line without what is of this machine: no home, no name of the user or of the machine, no
    path, no value of an argument; and no longer than ``width``."""
    text = VALUE.sub(r"\1=<value>", text)
    text = PATH.sub("<path>", text)
    text = " ".join(_without_a_path(token) for token in text.split())
    for name in sorted(private, key=len, reverse=True):
        alone = rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])"
        text = re.sub(alone, private[name], text, flags=re.IGNORECASE)
    return text if len(text) <= width else text[:width] + "…"


def short(program: str) -> str:
    """The name of a program, without where it is."""
    return program.rstrip("/").rpartition("/")[2]


def story(said: str, private: Mapping[str, str]) -> list[str]:
    """The story of a launch as Playwright tells it, a line at a time, filtered: of the command, the
    short name and how many arguments; a line told twice, once; the middle of a long one left
    out."""
    told: list[str] = []
    for raw in said.splitlines():
        line = raw.strip().removeprefix("- ")
        if line.startswith(LAUNCHING):
            program, _, rest = line.removeprefix(LAUNCHING).partition(" --")
            count = len(rest.split())
            line = f"{LAUNCHING}{clean(short(program), private)} ({count} arguments)"
        else:
            line = clean(line, private)
        if line and line not in told:
            told.append(line)
    if len(told) <= LINES:
        return told
    half = LINES // 2
    return [*told[:half], f"… {len(told) - 2 * half} lines left out", *told[-half:]]


# ----------------------------------------------------------------------------------------
# The processes
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Process:
    """A process as ``ps`` says it."""

    pid: int
    parent: int
    group: int
    state: str
    age: str
    cpu: str
    name: str


def rows(said: str) -> list[Process]:
    """The processes of what ``ps`` said."""
    found: list[Process] = []
    for line in said.splitlines():
        one = line.split(None, 6)
        if len(one) == 7 and all(number.isdigit() for number in one[:3]):
            pid, parent, group, state, age, cpu, program = one
            found.append(
                Process(int(pid), int(parent), int(group), state, age, cpu, short(program.strip()))
            )
    return found


def seconds(age: str) -> int:
    """How old a process is, from the ``[[days-]hours:]minutes:seconds`` of ``ps``."""
    days, _, rest = age.rpartition("-")
    total = 0
    for part in rest.split(":"):
        total = total * 60 + int(part)
    return total + int(days or 0) * 86_400


GRAIN: Final = 1.0
"""The grain of an age as ``ps`` says it: whole seconds of the clock now and of the clock at the
birth, each cut down — one second either way."""

Birth = tuple[float, float]
"""When a process was born, as a look can tell it: between two instants of the clock of the
machine."""


def birth(one: Process, asked: float, told: float) -> Birth:
    """When ``one`` was born: its age is of an instant between when ``ps`` was asked and when it
    answered, in the grain of ``ps``."""
    age = seconds(one.age)
    return (asked - age - GRAIN, told - age + GRAIN)


def same(one: Birth, other: Birth) -> bool:
    """Two births that may be one: the instants they allow meet."""
    return max(one[0], other[0]) <= min(one[1], other[1])


def tree(
    known: Sequence[Process],
    driver: int | None,
    groups: set[int],
    seen: dict[int, Birth],
    asked: float,
    told: float,
) -> set[int]:
    """The pids of the tree of a driver: itself, its descendants, and — when their parents are dead
    and their parent is the system — whoever is in the group of a browser it started, which
    Playwright gives each, and whoever was seen in the tree before, by pid and birth. Not by name: a
    process seen before its ``exec`` has another at the next look. Not by age: a process on a pid
    used again, born after the one that was seen, can be older than that one was then. ``known`` is
    what ``ps`` said between ``asked`` and ``told``; ``groups`` and ``seen`` learn the new ones.

    Two cases are not told apart. A pid used again by a process born within the instants the birth
    of the one seen allows — a second either way and the time of the two ``ps`` — is taken for it.
    A clock of the system moved between two looks moves the birth, and the same process is not
    known again."""
    children: dict[int, list[Process]] = {}
    for one in known:
        children.setdefault(one.parent, []).append(one)
    found: set[int] = set()
    todo = [] if driver is None else [driver]
    if driver is not None:
        groups.update(one.pid for one in children.get(driver, []) if one.group == one.pid)
    while todo:
        pid = todo.pop()
        if pid not in found:
            found.add(pid)
            todo.extend(one.pid for one in children.get(pid, []))
    found.update(one.pid for one in known if one.group in groups)
    now = {one.pid: birth(one, asked, told) for one in known}
    found.update(pid for pid, then in now.items() if pid in seen and same(seen[pid], then))
    seen.update((pid, then) for pid, then in now.items() if pid in found)
    return {one.pid for one in known if one.pid in found}


def stack(said: str, private: Mapping[str, str]) -> list[str]:
    """The functions and the libraries of what ``sample`` said: its call graph, and no address."""
    _, _, graph = said.partition("Call graph:")
    graph, _, _ = graph.partition("Total number in stack")
    told = []
    for line in graph.splitlines():
        bare = re.sub(r"\s*\[0x[0-9a-f,x.\s]+\]|load address 0x[0-9a-f]+ ", "", line).strip()
        if bare:
            told.append(clean(bare, private))
    return told[:STACK]


# ----------------------------------------------------------------------------------------
# The instrument
# ----------------------------------------------------------------------------------------


@dataclass
class Call:
    """One start of a driver, or one launch, while the instrument follows it."""

    kind: str
    number: int
    said: dict[str, Any]
    driver: int | None = None
    folder: str | None = None
    began: float = field(default_factory=_mono)
    groups: set[int] = field(default_factory=set)
    seen: dict[int, Birth] = field(default_factory=dict)
    spent: float = 0.0
    over: threading.Event = field(default_factory=threading.Event)
    running: subprocess.Popen[bytes] | None = None
    watch: threading.Thread | None = None


class Instrument:
    """What writes the lines: where, what it may look at, and with what — all given, so that a test
    gives its own."""

    def __init__(
        self,
        folder: Path,
        *,
        worker: str = "main",
        wide: bool = False,
        looks: Sequence[float] = LOOKS,
        ps: str = PS,
        sample: str = SAMPLE,
        temporary: Iterable[Path] = (),
        private: Mapping[str, str] | None = None,
    ) -> None:
        self.file = folder / f"{worker}-{os.getpid()}.jsonl"
        self.wide = wide
        self.faults = 0
        self._looks = tuple(looks)
        self._ps = ps
        self._sample = sample
        self._temporary = [os.path.realpath(one) for one in temporary]
        self._private = private_names() if private is None else dict(private)
        self._numbers = itertools.count(1)
        self._lock = threading.Lock()

    # The lines ------------------------------------------------------------------------------

    def _written(self, call: Call, event: str, **more: Any) -> None:
        """One line, written and closed at once; a fault of it is swallowed and counted."""
        one = {
            "kind": call.kind,
            "event": event,
            "n": call.number,
            "test": os.environ.get("PYTEST_CURRENT_TEST", ""),
            "wall": round(_wall(), 3),
            "mono": round(_mono(), 3),
            "driver": call.driver,
            **call.said,
            **more,
            "spent": round(call.spent, 4),
            "faults": self.faults,
        }
        try:
            with self._lock:
                self.file.parent.mkdir(parents=True, exist_ok=True)
                with self.file.open("a", encoding="utf-8") as sink:
                    sink.write(json.dumps(one) + "\n")
        except (OSError, TypeError, ValueError):
            self.faults += 1

    def begun(self, kind: str, driver: int | None = None, **said: Any) -> Call:
        """A driver starts, or a launch begins: its first line — and, for a launch, the thread that
        looks at it while it is still."""
        started = _cost()
        folder = said.pop("folder", None)
        call = Call(kind, next(self._numbers), said, driver=driver, folder=folder)
        try:
            self._written(call, "begin")
            if kind == "launch":
                watch = threading.Thread(
                    target=self._watched, args=(call,), name=THREAD, daemon=True
                )
                watch.start()
                call.watch = watch
        except Exception:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
        call.spent += _cost() - started
        return call

    def ended(self, call: Call, error: BaseException | None) -> None:
        """It ended, however: the thread is stopped and collected, the third look is taken if it is
        an error, the last line is written — and the caller lets through what it had."""
        started = _cost()
        more: dict[str, Any] = {"seconds": round(_mono() - call.began, 3)}
        if error is None:
            more["outcome"] = "arrived"
        elif isinstance(error, asyncio.CancelledError):
            more["outcome"] = "cancelled"
        else:
            more |= {"outcome": "failed", "error": type(error).__name__}
        try:
            self._collected(call)
            if more["outcome"] == "failed":
                more["story"] = story(str(error), self._private)
                if call.kind == "launch" and isinstance(error, Exception):
                    self._looked_once_more(call)
        except Exception:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
        call.spent += _cost() - started
        self._written(call, "end", **more)

    def said_that_it_is_not_there(self, error: Exception) -> None:
        """Nothing was wrapped: one line, in the place of every other."""
        self.faults += 1
        self._written(Call("instrument", 0, {}), "missing", error=type(error).__name__)

    # The looks ------------------------------------------------------------------------------

    def _watched(self, call: Call) -> None:
        """The thread of a launch: a look at each time, until it is over."""
        times = (*self._looks, *(one + SAMPLE_SECONDS for one in self._looks[-1:]))
        for at, then in itertools.pairwise(times):
            if call.over.wait(max(0.0, call.began + at - _mono())):
                return
            known = self._looked(call, at)
            if known and not call.over.is_set():
                self._sampled(call, known, at, call.began + then - _mono())

    def _looked_once_more(self, call: Call) -> None:
        """The look when the error came back, in a thread of its own: whatever stands on the stack
        of who launched, it is not the instrument's."""
        aside = threading.Thread(
            target=self._looked, args=(call, "error"), name=THREAD, daemon=True
        )
        aside.start()
        # A round more than the longest road of a ``ps`` that will not end — its time, the
        # interruption, the kill — takes: the thread is over when the call comes back.
        aside.join(ERROR_SECONDS + 2 * INTERRUPTED_SECONDS)
        if aside.is_alive():
            self.faults += 1

    def _collected(self, call: Call) -> None:
        """Stop the thread of a launch and wait for it: nothing of the instrument is running when
        the call comes back."""
        call.over.set()
        running = call.running
        if running is not None and running.args[0] == self._sample:
            # Not killed at once: interrupted, it ends its work on the process it looks at. A
            # ``ps`` is left to end: a look cut short would say that nobody was there.
            running.send_signal(signal.SIGINT)
        if call.watch is None:
            return
        for _ in range(ROUNDS):
            call.watch.join(INTERRUPTED_SECONDS)
            running = call.running
            if not call.watch.is_alive():
                return
            if running is not None:
                running.kill()
        self.faults += 1

    def _output(self, call: Call, argv: Sequence[str], limit: float) -> str | None:
        """What a program of the system said, or ``None`` if it did not end by itself: within
        ``limit``, or before the launch did. What it had said by then is not what it had to say."""
        running = _Popen(
            list(argv),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        )
        call.running = running
        if call.over.is_set() and argv[0] == self._sample:
            running.kill()  # it was born as the launch ended: it has looked at nothing yet
        try:
            said, _ = running.communicate(timeout=max(0.0, limit))
        except subprocess.TimeoutExpired:
            return self._cut(running)
        finally:
            call.running = None
        if running.returncode < 0:
            return None
        return said.decode("utf-8", "replace")

    def _cut(self, running: subprocess.Popen[bytes]) -> None:
        """A program that did not end in time: interrupted, and killed if that is not enough."""
        running.send_signal(signal.SIGINT)
        try:
            running.communicate(timeout=INTERRUPTED_SECONDS)
        except subprocess.TimeoutExpired:
            running.kill()
            running.communicate()

    def _looked(self, call: Call, at: float | str) -> list[Process]:
        """One look at the processes of a launch, and its line — with the folder of the profile at
        its times, and one ``ps`` alone when the error came back. What it saw."""
        started = _cost()
        more: dict[str, Any] = {"at": at, "after": round(_mono() - call.began, 3)}
        known: list[Process] = []
        try:
            limit = ERROR_SECONDS if at == "error" else PS_SECONDS
            asked = _wall()
            known = rows(self._output(call, [self._ps, "-axo", COLUMNS], limit) or "")
            told = _wall()
            if not known:
                raise LookupError("ps said nothing")
            if call.driver is None:
                raise LookupError("no driver")
            mine = tree(known, call.driver, call.groups, call.seen, asked, told)
            wide = self.wide and at != "error"
            more["processes"] = [
                self._process(one, one.pid in mine)
                for one in known
                if one.pid in mine or (wide and one.name.startswith(BROWSERS_AND_DRIVERS))
            ]
            if at != "error":
                more["profile"] = self._profile(call.folder)
            if wide:
                more["load"] = [round(one, 2) for one in os.getloadavg()]
        except Exception as error:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
            more["fault"] = type(error).__name__
        took = _cost() - started
        if at != "error":
            call.spent += took  # at the error it is inside the time of ``ended``
        self._written(call, "look", **more, took=round(took, 4))
        return known

    def _sampled(self, call: Call, known: Sequence[Process], at: float, limit: float) -> None:
        """The stack of the main process of the browser of this launch, and its line: after the
        look's, which does not wait for it."""
        started = _cost()
        try:
            told = self._stack(call, known, limit)
        except Exception as error:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
            told = type(error).__name__
        took = _cost() - started
        call.spent += took
        self._written(call, "stack", at=at, stack=told, took=round(took, 4))

    def _process(self, one: Process, mine: bool) -> dict[str, Any]:
        return {
            "pid": one.pid,
            "parent": one.parent,
            "group": one.group,
            "state": one.state,
            "age": one.age,
            "cpu": one.cpu,
            "name": clean(one.name, self._private),
            "ours": mine,
        }

    def _profile(self, folder: str | None) -> list[list[Any]] | str | None:
        """What is in the folder of the profile, one level, and how old — **only of a folder that
        is in a temporary one**: any other is not looked at."""
        if folder is None:
            return None
        real = os.path.realpath(folder)
        if not any(real.startswith(one + os.sep) for one in self._temporary):
            return "not looked at: outside the temporary folders"
        now = _wall()
        found = []
        with os.scandir(real) as entries:
            for entry in entries:
                age = round(now - entry.stat(follow_symlinks=False).st_mtime, 1)
                found.append([clean(entry.name, self._private, width=80), age])
        return sorted(found)[:ENTRIES]

    def _stack(self, call: Call, known: Sequence[Process], limit: float) -> list[str] | str:
        """What ``sample`` says of that process, where the system gives it."""
        mains = [one for one in known if one.parent == call.driver and one.group == one.pid]
        if not mains:
            return "no browser among the children of the driver"
        if not os.access(self._sample, os.X_OK):
            return "no sample on this system"
        main = max(mains, key=lambda one: one.pid)
        argv = [self._sample, str(main.pid), "1", "-mayDie", "-file", "/dev/stdout"]
        said = self._output(call, argv, limit)
        if said is None:
            return "sample was cut"
        return stack(said, self._private) or "sample said nothing"


# ----------------------------------------------------------------------------------------
# Around Playwright
# ----------------------------------------------------------------------------------------


def _pid_of(holder: Any) -> int | None:
    """The pid of the driver of a connection of Playwright's, or ``None`` if it cannot be read."""
    try:
        return int(holder._connection._transport._proc.pid)
    except (AttributeError, TypeError, ValueError):
        return None


def _asked(
    name: str, browser: Any, args: Sequence[Any], named: Mapping[str, Any]
) -> dict[str, Any]:
    """What a launch was asked with; what cannot be read is left out, for Playwright to refuse."""
    asked: dict[str, Any] = {
        "driver": _pid_of(getattr(browser, "_impl_obj", None)),
        "what": name,
        "browser": "profile" if name == "launch_persistent_context" else "empty",
        "window": named.get("headless") is False,
    }
    folder, arguments = args[0] if args else named.get("user_data_dir"), named.get("args")
    if isinstance(folder, (str, Path)):
        asked["folder"] = str(folder)
    if arguments is None or isinstance(arguments, (list, tuple)):
        asked["arguments"] = len(arguments or ())
    return asked


def installed(instrument: Instrument) -> Callable[[], None]:
    """Wrap the start of the driver and the two launches; what is given back puts them as they
    were."""
    from playwright.async_api import BrowserType
    from playwright.async_api._context_manager import PlaywrightContextManager

    entering = PlaywrightContextManager.__aenter__

    @functools.wraps(entering)
    async def entered(manager: Any) -> Any:
        call = instrument.begun("driver")
        try:
            value = await entering(manager)
        except BaseException as error:
            instrument.ended(call, error)
            raise
        call.driver = _pid_of(manager)
        instrument.ended(call, None)
        return value

    def followed(name: str, launching: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(launching)
        async def launched(browser: Any, *args: Any, **named: Any) -> Any:
            call = instrument.begun("launch", **_asked(name, browser, args, named))
            try:
                value = await launching(browser, *args, **named)
            except BaseException as error:
                instrument.ended(call, error)
                raise
            instrument.ended(call, None)
            return value

        return launched

    launches = {name: getattr(BrowserType, name) for name in LAUNCHES}
    setattr(entered, WRAPPED, True)
    setattr(PlaywrightContextManager, "__aenter__", entered)  # noqa: B010
    for name, launching in launches.items():
        wrapped = followed(name, launching)
        setattr(wrapped, WRAPPED, True)
        setattr(BrowserType, name, wrapped)

    def undone() -> None:
        setattr(PlaywrightContextManager, "__aenter__", entering)  # noqa: B010
        for name, launching in launches.items():
            setattr(BrowserType, name, launching)

    return undone


def from_environment(environ: Mapping[str, str], base: Path) -> Instrument | None:
    """The instrument of a process of the suite, or ``None``: off. ``base`` is pytest's temporary
    folder."""
    named = environ.get(suite_log.VARIABLE, "")
    if not named:
        return None
    return Instrument(
        Path(named) / FOLDER,
        worker=suite_log.worker(),
        wide=bool(environ.get(WIDE, "")),
        temporary=(base, Path(tempfile.gettempdir()), Path("/tmp")),  # noqa: S108 — looked at only
    )


def configured(base: Path) -> None:
    """Install the instrument in this process of the suite if the log of the suite is on."""
    instrument = from_environment(os.environ, base)
    if instrument is None:
        return
    try:
        installed(instrument)
    except Exception as error:  # noqa: BLE001 — a Playwright of another shape: no run stops for it
        instrument.said_that_it_is_not_there(error)


# ----------------------------------------------------------------------------------------
# Where it had got to
# ----------------------------------------------------------------------------------------

PLACES: Final = (
    "before the driver answered",
    "while the folder was prepared",
    "in the driver, before the birth",
    "at the birth, or in the driver itself",
    "born late, or dead and not heard",
    "born, and still at its start",
    "started, and its page not initialised",
    "stopped by somebody",
)
"""The rows of the table of M9.9, in their order."""
UNTOLD: Final = "not told"
"""A launch that was not looked at while it was still: the table has no row for it."""
GONE: Final = "there, and gone at a later look"
"""A browser one look saw and a later one did not: the table has no row for it either."""


def place(lines: Sequence[Mapping[str, Any]]) -> str:
    """Where a launch had got to: **the one reading of the table of M9.9**, from the lines of one
    driver and of **one** launch of it."""
    driver = [one for one in lines if one["kind"] == "driver"]
    launch = [one for one in lines if one["kind"] == "launch"]
    if not launch:
        return PLACES[1] if any(one["event"] == "end" for one in driver) else PLACES[0]
    pid = launch[0]["driver"]
    looks = [
        [one for one in look["processes"] if one["ours"] and one["pid"] != pid]
        for look in launch
        if look["event"] == "look" and look["at"] != "error" and "processes" in look
    ]
    told = [line for one in launch if one["event"] == "end" for line in one.get("story", ())]
    if any(one["state"].startswith("T") for look in looks for one in look):
        return PLACES[7]
    if told and not any(line.startswith(LAUNCHING) for line in told):
        return PLACES[2]
    if not looks:
        return UNTOLD
    # A browser that has ended and waits to be collected is one the driver has not heard.
    seen = [
        {one["pid"] for one in look if one["parent"] == pid and not one["state"].startswith("Z")}
        for look in looks
    ]
    if not any(seen):
        return PLACES[4] if any(LAUNCHED.search(line) for line in told) else PLACES[3]
    if not seen[-1]:
        return GONE
    its_own = any(one["parent"] in seen[-1] for look in looks for one in look)
    wrote = any(re.match(r"\[pid=\d+\]\[(err|out)\]", line) for line in told)
    return PLACES[6] if its_own or wrote else PLACES[5]
