"""**The log of the launches**: where a launch of a browser that did not arrive had got to (M9.9);
and what the browsers of a test that does not end are doing (M9.13).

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

**While a launch is still**, at the times of :data:`LOOKS`, the processes are looked at, each look
on its own: by default **only the tree of the driver of that launch**. **And while a test that
launched a browser is running**, at the times of :data:`TEST_LOOKS`, whether its launch arrived or
not: the trees of the drivers of that test. After the first look of either, if it named the main
process of the browser, its stack, once — and **the stack is let end**: of a launch that arrives
meanwhile it still says what it was waiting for, and the end of the test stops it. The wide look —
the browsers and the drivers of the other workers, the load — is turned on by a variable of its own,
:data:`WIDE`, and by nothing else.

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

__all__ = [
    "FOLDER",
    "LOOKS",
    "PLACES",
    "TEST_LOOKS",
    "WIDE",
    "Instrument",
    "between_tests",
    "clean",
    "configured",
    "place",
]

WIDE: Final = "SUITE_LOG_WIDE"
"""Turns the wide look on. The job of ``make check`` in ``.github/workflows/ci.yml`` sets it, and a
diagnosis run of M13.9e; nothing else does."""
FOLDER: Final = "launches"
"""The folder of these lines, inside the folder of the log of the suite."""
LOOKS: Final = (10.0, 150.0)
"""When a launch that has not come back is looked at, in seconds from its beginning: above what a
launch takes — in 139 runs, until 2027-01-01, thirteen launches of a browser took more, and six of
them are the ones of the red of that day, of which nothing said what they were waiting for —, and
half a minute before Playwright's 180. No threshold of a test: a launch that arrives later leaves a
line more. The first was at 60, and no launch of a browser ever got there (M9.13)."""
TEST_LOOKS: Final = (60.0, 150.0)
"""When a test that launched a browser and is not over is looked at, in seconds from its beginning:
before a wait of it falls (``tests.awaited.WITH_A_BROWSER``) and before its bound."""
PS: Final = "/bin/ps"
PS_SECONDS: Final = 15.0
"""How long a ``ps`` is let run: then it is killed, and the look is a fault."""
SAMPLE: Final = "/usr/bin/sample"
MARGIN: Final = 5.0
"""What a thread is given to kill its child and write its line. The stack, asked after the first
look, is killed this long before the second look begins; when a launch ends, its call waits for the
thread this long, and so does the end of a test for each of its own. On Chrome for Testing
``sample`` took 14 s on the Mac of 2026-12-04, one on the process and the others for the symbols;
from 1.3 to 2.2 on that of 2027-01-01; 36.3 on the macOS runner (M9.9, run 47894955355)."""
STEP: Final = 0.1
"""How often a thread that waits for a child of its own sees whether what it is of has ended."""
THREAD: Final = "launch-log"
COLUMNS: Final = "pid=,ppid=,pgid=,stat=,etime=,time=,comm="
TYPE = re.compile(r"--(?:type|utility-sub-type)=([\w.-]+)")
"""What a process of a browser says it is, in its command line: of which nothing else is kept."""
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
LAUNCHES: Final = ("launch", "launch_persistent_context")
"""The launches of Playwright's ``BrowserType`` that are followed."""
WRAPPED: Final = "_ela_launch_log"
"""The attribute of a function this module wrapped."""
IN_THIS_PROCESS: Final[list[Instrument]] = []
"""The instrument of this process of the suite, once it is on."""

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
    short name and how many words after it — Playwright joins the arguments with a space, and an
    argument with a space in it is two words: how many arguments the launch asked is in its first
    line —; a line told twice, once; the middle of a long one left out."""
    told: list[str] = []
    for raw in said.splitlines():
        line = raw.strip().removeprefix("- ")
        if line.startswith(LAUNCHING):
            program, _, rest = line.removeprefix(LAUNCHING).partition(" --")
            count = len(rest.split())
            line = f"{LAUNCHING}{clean(short(program), private)} ({count} words)"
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


def types(said: str) -> dict[int, str]:
    """What each process of a browser is — ``renderer``, ``gpu-process``, ``utility`` and of what —,
    from what ``ps`` said of their command lines; the main one says nothing."""
    found = (line.strip().partition(" ") for line in said.splitlines())
    return {int(pid): " ".join(TYPE.findall(said)) for pid, _, said in found if pid.isdigit()}


def tree(known: Sequence[Process], driver: int) -> set[int]:
    """The pids of the tree of a driver in one table of ``ps``, on its own: the driver, its
    descendants, and whoever is in the group of one of them — Playwright gives each browser a group
    of its own, and a process of the browser whose parent is dead is the system's child, still in
    that group. Nothing is remembered from another table: a process whose group's leader is gone is
    not in the tree."""
    children: dict[int, list[Process]] = {}
    for one in known:
        children.setdefault(one.parent, []).append(one)
    found: set[int] = set()
    todo = [driver]
    while todo:
        pid = todo.pop()
        if pid not in found:
            found.add(pid)
            todo.extend(one.pid for one in children.get(pid, []))
    found.update(one.pid for one in known if one.group in found)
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
    return told


# ----------------------------------------------------------------------------------------
# The instrument
# ----------------------------------------------------------------------------------------


@dataclass
class Call:
    """One start of a driver, one launch, or one test that launched, while the instrument follows
    it."""

    kind: str
    number: int
    said: dict[str, Any]
    driver: int | None = None
    folder: str | None = None
    began: float = field(default_factory=lambda: _mono())
    test: str = field(default_factory=lambda: os.environ.get("PYTEST_CURRENT_TEST", ""))
    """The test and its phase when the call began: what every line of it says, also one written
    later."""
    spent: float = 0.0
    over: threading.Event = field(default_factory=threading.Event)
    watch: threading.Thread | None = None
    drivers: list[int] = field(default_factory=list)
    """Of a test: the drivers of its launches, in their order."""
    stacks: list[threading.Thread] = field(default_factory=list)
    """Of a test: the threads that wait for a stack, of its launches and its own."""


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
        test_looks: Sequence[float] = TEST_LOOKS,
        ps: str = PS,
        sample: str = SAMPLE,
        temporary: Iterable[Path] = (),
        private: Mapping[str, str] | None = None,
    ) -> None:
        self.file = folder / f"{worker}-{os.getpid()}.jsonl"
        self.wide = wide
        self.faults = 0
        self._looks = {"launch": tuple(looks), "test": tuple(test_looks)}
        self._ps = ps
        self._sample = sample
        self._temporary = [os.path.realpath(one) for one in temporary]
        self._private = private_names() if private is None else dict(private)
        self._numbers = itertools.count(1)
        self._lock = threading.Lock()
        self._test = Call("test", 0, {})

    # The lines ------------------------------------------------------------------------------

    def _written(self, call: Call, event: str, **more: Any) -> None:
        """One line, written and closed at once; a fault of it is swallowed and counted."""
        one = {
            "kind": call.kind,
            "event": event,
            "n": call.number,
            "test": call.test,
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
                call.watch = self._thread(self._watched, call, self._test)
                self._launched(call)
        except Exception:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
        call.spent += _cost() - started
        return call

    def ended(self, call: Call, error: BaseException | None) -> None:
        """It ended, however: the thread is told and waited for, the last line is written — and the
        caller lets through what it had."""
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
        except Exception:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
        call.spent += _cost() - started
        self._written(call, "end", **more)

    def _launched(self, launch: Call) -> None:
        """A launch of this test: its driver is one a look at the test sees, and the first starts
        the thread that looks. A test that launches nothing has no thread and no line."""
        test = self._test
        if launch.driver is not None and launch.driver not in test.drivers:
            test.drivers.append(launch.driver)
        if test.watch is None:
            test.test = launch.test
            test.watch = self._thread(self._watched, test, test)

    def between_tests(self) -> None:
        """A test is over, or another begins: what was followed of the one before is told, and
        waited for as a launch's is; and the time of the next starts from here."""
        before, self._test = self._test, Call("test", 0, {})
        try:
            self._collected(before)
            for stack_of in before.stacks:
                self._joined(stack_of)
        except Exception:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1

    def said_that_it_is_not_there(self, error: Exception) -> None:
        """Nothing was wrapped: one line, in the place of every other."""
        self.faults += 1
        self._written(Call("instrument", 0, {}), "missing", error=type(error).__name__)

    # The looks ------------------------------------------------------------------------------

    def _thread(self, does: Callable[..., None], *given: Any) -> threading.Thread:
        thread = threading.Thread(target=does, args=given, name=THREAD, daemon=True)
        thread.start()
        return thread

    def _watched(self, call: Call, test: Call) -> None:
        """The thread of a launch, or of a test: a look at each of its times, until it is over;
        after the first, if it named the main process of the browser and a look comes after it, the
        stack of that process — in a thread of its own, which ends with the **test**, and is killed
        a margin before the next look begins."""
        looks = self._looks[call.kind]
        for number, at in enumerate(looks):
            if call.over.wait(max(0.0, call.began + at - _mono())):
                return
            main = self._looked(call, at)
            if number > 0 or main is None or len(looks) == 1 or call.over.is_set():
                continue
            limit = call.began + looks[1] - MARGIN - _mono()
            try:
                test.stacks.append(self._thread(self._sampled, call, test, main, at, limit))
            except RuntimeError:  # no thread to be had
                self.faults += 1

    def _collected(self, call: Call) -> None:
        """Tell the thread of a launch, or of a test, that it is over, and wait for it: the thread
        kills the child it has, writes its line and comes back."""
        call.over.set()
        if call.watch is not None:
            self._joined(call.watch)

    def _joined(self, thread: threading.Thread) -> None:
        """One that does not come back within the margin is a fault, and a line it writes later is
        still its test's."""
        thread.join(MARGIN)
        if thread.is_alive():
            self.faults += 1

    def _output(self, of: Call, argv: Sequence[str], limit: float) -> str | None:
        """What a program of the system said when it ended by itself, or ``None`` if it was killed:
        at ``limit``, or because what it is ``of`` ended — a killed program has said nothing. Only
        this thread kills it, and it sees that end within a :data:`STEP`."""
        deadline = _mono() + limit
        running = _Popen(
            list(argv),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        )
        while not of.over.is_set() and _mono() < deadline:
            try:
                said, _ = running.communicate(timeout=min(STEP, max(0.0, deadline - _mono())))
            except subprocess.TimeoutExpired:
                continue
            return None if running.returncode < 0 else said.decode("utf-8", "replace")
        running.kill()
        running.wait()
        if running.stdout is not None:
            running.stdout.close()
        return None

    def _looked(self, call: Call, at: float) -> Process | None:
        """One look at the processes of a launch, or of a test, on its own, and its line — with the
        folder of the profile of a launch. The main process of the browser, if the look named it."""
        started = _cost()
        more: dict[str, Any] = {"at": at, "after": round(_mono() - call.began, 3)}
        main: Process | None = None
        try:
            known = rows(self._output(call, [self._ps, "-axo", COLUMNS], PS_SECONDS) or "")
            if not known:
                raise LookupError("ps said nothing")
            drivers = [*call.drivers] if call.driver is None else [call.driver]
            if not drivers:
                raise LookupError("no driver")
            mine = {pid for driver in drivers for pid in tree(known, driver)}
            if call.kind == "test":
                more["drivers"] = drivers
            asked = [self._ps, "-ww", "-o", "pid=,args=", "-p", ",".join(map(str, sorted(mine)))]
            named = types(self._output(call, asked, PS_SECONDS) or "") if mine else {}
            more["processes"] = [
                {**self._process(one, one.pid in mine), "type": named.get(one.pid, "")}
                for one in known
                if one.pid in mine or (self.wide and one.name.startswith(BROWSERS_AND_DRIVERS))
            ]
            mains = [one for one in known if one.parent in drivers and one.group == one.pid]
            main = max(mains, key=lambda one: one.pid, default=None)
            more["profile"] = self._profile(call.folder)
            if self.wide:
                more["load"] = [round(one, 2) for one in os.getloadavg()]
        except Exception as error:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
            more["fault"] = type(error).__name__
        took = _cost() - started
        call.spent += took
        self._written(call, "look", **more, took=round(took, 4))
        return main

    def _sampled(self, call: Call, test: Call, main: Process, at: float, limit: float) -> None:
        """The stack of the main process of the browser the first look named — the youngest child of
        the driver that leads a group of its own —, and its line, with the pid of that process:
        after the look's, which does not wait for it. It is the browser of this launch when the
        driver has no other, as the product's has not: it starts a driver for each opening; with
        that of ``<launched> pid=…`` in the story the line says which it was."""
        started = _cost()
        try:
            told = self._stack(test, main, limit)
        except Exception as error:  # noqa: BLE001 — whatever it was, it is the instrument's
            self.faults += 1
            told = type(error).__name__
        took = _cost() - started
        call.spent += took
        self._written(call, "stack", pid=main.pid, at=at, stack=told, took=round(took, 4))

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
                try:
                    changed = entry.stat(follow_symlinks=False).st_mtime
                except FileNotFoundError:
                    continue  # gone while the folder was read: Chrome took it away
                found.append([clean(entry.name, self._private, width=80), round(now - changed, 1)])
        return sorted(found)

    def _stack(self, test: Call, main: Process, limit: float) -> list[str] | str:
        """What ``sample`` says of that process, where the system gives it: its call graph, all of
        it; that it gave none — a refusal, or nothing —; or that it was killed."""
        if not os.access(self._sample, os.X_OK):
            return "no sample on this system"
        argv = [self._sample, str(main.pid), "1", "-mayDie", "-file", "/dev/stdout"]
        said = self._output(test, argv, limit)
        if said is None:
            return "sample was cut"
        return stack(said, self._private) or "sample gave no call graph"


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
        return
    IN_THIS_PROCESS.append(instrument)


def between_tests() -> None:
    """A test of the suite is over, or another begins: ``tests/conftest.py``, at each of the two."""
    for instrument in IN_THIS_PROCESS:
        instrument.between_tests()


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
    driver and of **one** launch of it — of a driver that had no other browser while the launch was
    looked at: the reading takes the browser among the driver's children for the launch's. The
    product's drivers are so, one for each opening; a test that launches more than one browser on
    a driver is not read by it."""
    driver = [one for one in lines if one["kind"] == "driver"]
    launch = [one for one in lines if one["kind"] == "launch"]
    if not launch:
        return PLACES[1] if any(one["event"] == "end" for one in driver) else PLACES[0]
    pid = launch[0]["driver"]
    looks = [
        [one for one in look["processes"] if one["ours"] and one["pid"] != pid]
        for look in launch
        if look["event"] == "look" and "processes" in look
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
