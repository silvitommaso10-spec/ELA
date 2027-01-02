"""A launch of a browser that did not arrive says where it had got to (M9.9, ``tests/launch_log``).

A program of the test's in the place of the browser (``executable_path``) and a time **the test
gives**, never the product: no browser and no window, so these run on both systems. The real
browsers are in ``tests/infrastructure/machine/test_a_real_launch_is_logged.py``.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import os
import re
import subprocess
import sys
import textwrap
import threading
import time
import xml.etree.ElementTree as ElementTree
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from playwright.async_api import BrowserType, async_playwright
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api._context_manager import PlaywrightContextManager

from tests import conftest, launch_log, suite_log
from tests.browser_leftovers import RAN_LAST
from tests.launch_log import Instrument, Process, clean, place, stack, story, tree, types

REPO = Path(__file__).resolve().parent.parent
CASES = "tests/launch_log_cases.py"
PRIVATE = {"mario": "<user>", "il-mac-di-mario.local": "<host>"}
BOUND = 60.0
"""How long a test waits for what it has made happen: a bound for a red, never a measure."""

LOOKS = (0.1, 0.4)
"""Two looks, as the instrument has: short, so that a test does not wait for them."""
NO_SAMPLE = "/nonexistent/sample"
NO_SAMPLE_SAID = "no sample on this system"
"""The stack is asked of a program of the test's or of none: not of the one this machine has."""
SILENT = "exec sleep 120"
ENDS = "echo the program ends >&2; exit 7"


def program(folder: Path, name: str, body: str) -> Path:
    """A program that says it was born — a file beside it — and then does ``body``."""
    made = folder / name
    made.write_text(f"#!/bin/sh\necho $$ > '{made}.born'\n{body}\n")
    made.chmod(0o755)
    return made


def in_python(folder: Path, name: str, body: str) -> Path:
    """The same in Python, which says it was born **when the body says so** — ``born()`` —: what
    it must be able to do by then is done."""
    made = folder / name
    said = (
        "import os, signal, sys, time\n"
        "def born():\n"
        f"    with open('{made}.part', 'w') as one:\n"
        "        one.write(str(os.getpid()))\n"
        f"    os.rename('{made}.part', '{made}.born')\n"
    )
    Path(f"{made}.py").write_text(said + textwrap.dedent(body))
    made.write_text(f"#!/bin/sh\nexec '{sys.executable}' -I '{made}.py' \"$@\"\n")
    made.chmod(0o755)
    return made


def born(made: Path) -> int:
    """The pid of a program, once it has said it was born."""
    said = Path(f"{made}.born")
    until(lambda: said.exists() and said.read_text().strip() != "")
    return int(said.read_text())


async def born_at_last(made: Path) -> int:
    """The same, in a test that holds a launch while it waits."""
    await soon(lambda: Path(f"{made}.born").exists())
    return born(made)


def until(holds: Callable[[], object]) -> None:
    deadline = time.monotonic() + BOUND
    while not holds():
        assert time.monotonic() < deadline, "never happened"
        time.sleep(0.02)


async def soon(holds: Callable[[], object]) -> None:
    deadline = time.monotonic() + BOUND
    while not holds():
        assert time.monotonic() < deadline, "never happened"
        await asyncio.sleep(0.02)


@contextlib.asynccontextmanager
async def following(asked: Awaitable[Any]) -> AsyncIterator[asyncio.Future[Any]]:
    """A launch that is still while the test looks, and is let go at the end whatever the test
    did: one nobody cancels holds the driver that is closing for its half minute."""
    launching = asyncio.ensure_future(asked)
    try:
        yield launching
    finally:
        launching.cancel()
        await asyncio.wait({launching}, timeout=BOUND)
    assert launching.done(), "the launch was not let go"


def ps_after(folder: Path, what: Path) -> str:
    """A ``ps`` that answers only once ``what`` is there: **the first look is after it**."""
    return str(
        program(
            folder,
            "ps-after",
            f"while [ ! -e '{what}' ]; do sleep 0.02; done\nexec /bin/ps \"$@\"",
        )
    )


def ps_before(folder: Path, what: Path) -> tuple[str, Callable[[], None]]:
    """A ``ps`` whose first answer is the table as it was when the test said so — before the launch
    is asked —, and every other the real one once ``what`` is there: **the first look is before the
    birth, the others after it**."""
    table, told = folder / "table", folder / "told"
    made = program(
        folder,
        "ps-before",
        f"if [ -e '{told}' ]; then\n"
        f"  while [ ! -e '{what}' ]; do sleep 0.02; done\n"
        '  exec /bin/ps "$@"\n'
        "fi\n"
        f": > '{told}'\ncat '{table}'",
    )

    def now() -> None:
        argv = ["/bin/ps", "-axo", launch_log.COLUMNS]
        table.write_bytes(subprocess.run(argv, capture_output=True, check=True).stdout)

    return str(made), now


ORDERS = ("the first look is before the birth", "the first look is after the birth")


def ordered(
    log: Log, folder: Path, born_file: Path, order: str, **given: Any
) -> Callable[[], None]:
    """Turn the instrument on with the order of the two, which the machine has no part in: what
    is given back is called when the driver is there and the launch is not asked yet."""
    if order == ORDERS[0]:
        ps, now = ps_before(folder, born_file)
        log.on(ps=ps, **given)
        return now
    log.on(ps=ps_after(folder, born_file), **given)
    return lambda: None


def alive(pid: int) -> bool:
    said = subprocess.run(
        ["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, check=False
    ).stdout.strip()
    return said != "" and not said.startswith("Z")


class Log:
    """An instrument of the test's around Playwright, and what it wrote."""

    def __init__(self, base: Path) -> None:
        self.folder = base / "log" / launch_log.FOLDER
        self._undone: list[Callable[[], None]] = []

    def on(self, **given: Any) -> Instrument:
        given.setdefault("temporary", (self.folder.parent.parent,))
        given.setdefault("looks", LOOKS)
        given.setdefault("sample", NO_SAMPLE)
        made = Instrument(given.pop("folder", self.folder), **given)
        self._undone += [made.between_tests, launch_log.installed(made)]
        return made

    def off(self) -> None:
        while self._undone:
            self._undone.pop()()

    def lines(self, kind: str | None = None, event: str | None = None) -> list[dict[str, Any]]:
        written = sorted(self.folder.glob("*.jsonl")) if self.folder.exists() else []
        text = [one for file in written for one in file.read_text().splitlines(keepends=True)]
        # A line the thread is writing is not read by halves.
        found = [json.loads(one) for one in text if one.endswith("\n")]
        return [
            one
            for one in found
            if (kind is None or one["kind"] == kind) and (event is None or one["event"] == event)
        ]

    def looks(self) -> list[dict[str, Any]]:
        return self.lines("launch", "look")

    def profiles(self, number: int | None = None) -> list[Any]:
        """What the looks that saw something said of the folder of the profile."""
        return [
            look["profile"]
            for look in self.looks()
            if "profile" in look and (number is None or look["n"] == number)
        ]

    def seen(self) -> set[int]:
        """The pids every look that saw something saw, together."""
        return {one["pid"] for look in self.looks() for one in look.get("processes", ())}

    def stacks(self, number: int | None = None) -> list[Any]:
        """What was said of the stack — of one launch, by its number, or of all."""
        return [
            one["stack"]
            for one in self.lines("launch", "stack")
            if number is None or one["n"] == number
        ]

    def number(self) -> int:
        """The number of the last launch that began."""
        return int(self.lines("launch", "begin")[-1]["n"])


@pytest.fixture
def log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Log]:
    """After ``monkeypatch`` and before it is undone: what a test put in the place of Playwright's
    functions is undone after the instrument of the test, and the one of the suite is back where it
    was. A ``ps`` of the test's that waits for a birth has the test's bound, not 15 s."""
    monkeypatch.setattr(launch_log, "PS_SECONDS", 2 * BOUND)
    made = Log(tmp_path)
    yield made
    made.off()


# ----------------------------------------------------------------------------------------
# A launch that does not arrive
# ----------------------------------------------------------------------------------------


async def test_a_launch_that_never_answers_says_where_it_had_got_to(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its looks are after the birth, which the test builds — a ``ps`` that answers once the program
    is there —, and its time is the test's bound: a birth later than that is a red."""
    silent = program(tmp_path, "silent", SILENT)
    log.on(ps=ps_after(tmp_path, Path(f"{silent}.born")))
    (tmp_path / "profile").mkdir()

    async with async_playwright() as playwright:
        with pytest.raises(PlaywrightTimeout):
            await playwright.chromium.launch_persistent_context(
                str(tmp_path / "profile"), executable_path=silent, timeout=BOUND * 1000
            )

    driver, launch = log.lines("driver"), log.lines("launch")
    assert [one["event"] for one in driver] == ["begin", "end"]
    assert driver[1]["outcome"] == "arrived" and isinstance(driver[1]["driver"], int)
    first, *_, last = launch
    assert first["event"] == "begin" and last["event"] == "end"
    assert first["driver"] == driver[1]["driver"]
    assert {
        name: first[name] for name in ("what", "browser", "window", "arguments", "n", "kind")
    } == {
        "what": "launch_persistent_context",
        "browser": "profile",
        "window": False,
        "arguments": 0,
        "n": 2,
        "kind": "launch",
    }
    here = "test_launch_log.py::test_a_launch_that_never_answers_says_where_it_had_got_to (call)"
    assert all(one["test"].endswith(here) for one in (*driver, *launch))
    assert all(isinstance(one[clock], float) for one in launch for clock in ("wall", "mono"))
    assert (last["outcome"], last["error"]) == ("failed", "TimeoutError")
    assert BOUND <= last["seconds"] < 2 * BOUND
    timeout = f"Timeout {int(BOUND * 1000)}ms exceeded."
    assert last["story"][0] == f"BrowserType.launch_persistent_context: {timeout}"
    assert re.fullmatch(r"<launching> silent \(\d+ words\)", last["story"][2])
    (pid,) = (int(one) for one in re.findall(r"<launched> pid=(\d+)", "\n".join(last["story"])))
    looked = log.looks()
    assert looked and all(-0.1 <= one["after"] - one["at"] < BOUND for one in looked)
    seen = [one for look in looked for one in look.get("processes", ()) if one["pid"] == pid]
    assert seen and (seen[-1]["parent"], seen[-1]["group"]) == (first["driver"], pid)
    assert all(one["ours"] for one in seen)
    assert "no sample on this system" in log.stacks()
    assert any(isinstance(look.get("profile"), list) for look in looked), "a temporary one"
    assert place([*driver, *launch]) == "born, and still at its start"


async def test_what_the_program_said_is_in_the_story_filtered(tmp_path: Path, log: Log) -> None:
    speaks = program(
        tmp_path,
        "speaks",
        "echo '[1:2:1203/101112.345:ERROR:main.cc(1)] cannot open /Users/mario/secret' >&2\n"
        "echo 'the flag --token=abc of mario on il-mac-di-mario.local' >&2\n"
        f"while [ ! -e '{tmp_path}/go' ]; do sleep 0.05; done; exit 7",
    )
    log.on(private=PRIVATE, ps=ps_after(tmp_path, Path(f"{speaks}.born")))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=speaks)) as launching,
    ):
        pid = await born_at_last(speaks)
        await soon(lambda: pid in log.seen())
        still = log.lines()
        (tmp_path / "go").touch()
        with pytest.raises(PlaywrightError, match="has been closed"):
            await asyncio.wait_for(launching, BOUND)

    (last,) = log.lines("launch", "end")
    assert (
        f"[pid={pid}][err] [1:2:1203/101112.345:ERROR:main.cc(1)] cannot open <path>"
        in (last["story"])
    )
    assert f"[pid={pid}][err] the flag --token=<value> of <user> on <host>" in last["story"]
    assert last["what"] == "launch" and last["browser"] == "empty"
    # While it was still: a look of after the program was told to end is not the subject.
    assert place([*still, last]) == "started, and its page not initialised"
    written = "".join(file.read_text() for file in log.folder.glob("*.jsonl"))
    assert str(tmp_path) not in written and "secret" not in written
    assert "token=abc" not in written and "abc" not in json.dumps(last)


async def test_a_program_that_ends_and_one_that_is_not_there(tmp_path: Path, log: Log) -> None:
    ends = program(tmp_path, "ends", ENDS)
    log.on()

    async with async_playwright() as playwright:
        with pytest.raises(PlaywrightError):
            await playwright.chromium.launch(executable_path=ends)
        with pytest.raises(PlaywrightError):
            await playwright.chromium.launch(executable_path=tmp_path / "nothing")

    ended, missing = log.lines("launch", "end")
    assert (ended["outcome"], ended["error"]) == ("failed", "TargetClosedError")
    assert any(line.endswith("[err] the program ends") for line in ended["story"])
    assert any("<process did exit: exitCode=7" in line for line in ended["story"])
    assert (missing["outcome"], missing["error"]) == ("failed", "Error")
    assert missing["story"] and not any("nothing" in line for line in missing["story"])
    assert [one["kind"] for one in log.lines(event="end")] == ["driver", "launch", "launch"]


@pytest.mark.parametrize("order", ORDERS)
async def test_a_launch_that_never_comes_back_leaves_its_first_line_and_its_looks(
    tmp_path: Path, log: Log, order: str
) -> None:
    """Whichever comes first, the look or the birth: on the Mac of 2026-12-04 the look did, on the
    runner of run 47244159635 the birth did, and the test stood on the first."""
    silent = program(tmp_path, "silent", SILENT)
    asked = ordered(log, tmp_path, Path(f"{silent}.born"), order)
    async with async_playwright() as playwright:
        asked()
        async with following(playwright.chromium.launch(executable_path=silent, timeout=0)):
            pid = await born_at_last(silent)
            await soon(lambda: pid in log.seen())

            written = log.lines("launch")
            events = [one["event"] for one in written[1:]]
            first = {one["pid"] for one in log.looks()[0]["processes"]}
            assert written[0]["event"] == "begin"
            assert "look" in events and set(events) <= {"look", "stack"}
            assert (pid in first) is (order == ORDERS[1]), "the order the test built"
            assert place(log.lines()) == "born, and still at its start"


@pytest.mark.parametrize("order", ORDERS)
async def test_the_first_look_has_its_stack_after_it_if_it_named_the_browser(
    tmp_path: Path, log: Log, order: str
) -> None:
    """Answer 49 (d), whichever comes first, the first look or the birth: a first look of before
    the birth asks no stack; one of after asks it, and its line comes after the look's. The second
    look never asks."""
    silent = program(tmp_path, "silent", SILENT)
    asked = ordered(log, tmp_path, Path(f"{silent}.born"), order, looks=(0.1, 0.4))
    async with async_playwright() as playwright:
        asked()
        async with following(playwright.chromium.launch(executable_path=silent, timeout=0)):
            pid = await born_at_last(silent)
            await soon(lambda: len(log.looks()) == 2)

    written = [(one["event"], one["at"]) for one in log.lines("launch") if "at" in one]
    if order == ORDERS[0]:
        assert written == [("look", 0.1), ("look", 0.4)]
    else:
        # The stack has a thread of its own, and the second look does not wait for it (M9.13).
        assert written[0] == ("look", 0.1)
        assert sorted(written) == [("look", 0.1), ("look", 0.4), ("stack", 0.1)]
        assert log.stacks() == ["no sample on this system"]
        assert pid in {one["pid"] for one in log.looks()[0]["processes"]}
        assert [one.get("pid") for one in log.lines("launch", "stack")] == [pid]


async def test_a_driver_taken_either_way_leaves_the_same_pair_of_lines(
    tmp_path: Path, log: Log
) -> None:
    log.on()

    async with async_playwright():
        pass
    started = await async_playwright().start()
    await started.stop()

    assert [(one["kind"], one["event"], one["n"]) for one in log.lines()] == [
        ("driver", "begin", 1),
        ("driver", "end", 1),
        ("driver", "begin", 2),
        ("driver", "end", 2),
    ]
    assert all(one["outcome"] == "arrived" for one in log.lines(event="end"))


async def test_a_driver_that_does_not_start_leaves_its_error(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PLAYWRIGHT_NODEJS_PATH", str(tmp_path / "no-node"))
    log.on()

    with pytest.raises(FileNotFoundError):
        await async_playwright().start()

    begun, ended = log.lines()
    assert (begun["event"], ended["outcome"], ended["error"]) == (
        "begin",
        "failed",
        "FileNotFoundError",
    )
    assert ended["story"] and place([begun]) == "before the driver answered"
    assert str(tmp_path) not in json.dumps(ended)


# ----------------------------------------------------------------------------------------
# The looks
# ----------------------------------------------------------------------------------------


async def test_a_cancelled_launch_is_let_go_with_no_look(tmp_path: Path, log: Log) -> None:
    silent = program(tmp_path, "silent", SILENT)
    log.on(looks=())

    async with async_playwright() as playwright:
        async with following(playwright.chromium.launch(executable_path=silent)) as launching:
            await born_at_last(silent)
        assert launching.cancelled()

    assert [one["event"] for one in log.lines("launch")] == ["begin", "end"]
    (last,) = log.lines("launch", "end")
    assert last["outcome"] == "cancelled" and "story" not in last


@pytest.mark.parametrize("wide", [False, True], ids=["narrow", "wide"])
async def test_only_the_wide_look_sees_another_driver_and_the_load(
    tmp_path: Path, log: Log, wide: bool
) -> None:
    """Answer 17: by default the tree of the driver of that launch and nothing else."""
    silent = program(tmp_path, "silent", SILENT)
    async with async_playwright() as other, async_playwright() as playwright:
        theirs = other._impl_obj._connection._transport._proc.pid  # type: ignore[attr-defined]
        log.on(wide=wide, ps=ps_after(tmp_path, Path(f"{silent}.born")))
        async with following(playwright.chromium.launch(executable_path=silent)):
            pid = await born_at_last(silent)
            await soon(lambda: pid in log.seen())

    looked = [
        look for look in log.looks() if pid in {one["pid"] for one in look.get("processes", ())}
    ][-1]
    mine = log.lines("launch")[0]["driver"]
    assert mine != theirs
    if wide:
        assert {one["pid"]: one["ours"] for one in looked["processes"]}[theirs] is False
        assert len(looked["load"]) == 3
    else:
        assert all(one["ours"] for one in looked["processes"])
        assert theirs not in {one["pid"] for one in looked["processes"]}
        assert "load" not in looked


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({}, None),
        ({"SUITE_LOG_WIDE": "1"}, None),
        ({"SUITE_LOG": "x"}, False),
        ({"SUITE_LOG": "x", "CI": "true", "GITHUB_ACTIONS": "true"}, False),
        ({"SUITE_LOG": "x", "SUITE_LOG_WIDE": ""}, False),
        ({"SUITE_LOG": "x", "SUITE_LOG_WIDE": "1"}, True),
    ],
    ids=["off", "wide-alone", "narrow", "a-runner", "empty", "wide"],
)
def test_the_wide_look_is_turned_on_by_its_variable_and_by_nothing_else(
    tmp_path: Path, environ: Mapping[str, str], expected: bool | None
) -> None:
    made = launch_log.from_environment(environ, tmp_path)

    assert (None if made is None else made.wide) is expected


def wide_in(workflow: str) -> int:
    """How many jobs of a workflow set the variable of the wide look, in their own ``env``."""
    return len(
        re.findall(
            rf"^    env:\n(?:      .*\n)*?      {launch_log.WIDE}: \"1\"\n", workflow, re.MULTILINE
        )
    )


def who_sets(root: Path) -> list[str]:
    """The files a run reads that name the variable of the wide look, ``ci.yml`` aside."""
    return [
        str(path.relative_to(root))
        for folder in (".github", "scripts", "src", "apps")
        for path in sorted((root / folder).rglob("*"))
        if path.is_file()
        and path.suffix in {".yml", ".yaml", ".sh", ".py", ".json", ".toml"}
        and path.name != "ci.yml"
        and launch_log.WIDE in path.read_text(encoding="utf-8")
    ]


def test_the_job_of_make_check_turns_it_on_and_nothing_else_of_the_repository_does(
    tmp_path: Path,
) -> None:
    """The one job of the two systems; no other file that a run reads; and the negative cases."""
    workflow = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for name in (".github/ci.yml", ".github/other.yml", "scripts/a.py", "src/b.txt"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(f"{launch_log.WIDE}: 1\n")

    assert wide_in(workflow) == 1
    assert wide_in(workflow.replace(launch_log.WIDE, "ANOTHER")) == 0
    assert workflow.count(launch_log.WIDE) == 1
    assert who_sets(REPO) == []
    assert who_sets(tmp_path) == [".github/other.yml", "scripts/a.py"]
    assert launch_log.WIDE not in (REPO / "Makefile").read_text(encoding="utf-8")
    assert launch_log.WIDE not in (REPO / "pyproject.toml").read_text(encoding="utf-8")


async def test_a_folder_outside_the_temporary_ones_is_not_looked_at(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    scanned: list[str] = []
    real = os.scandir
    monkeypatch.setattr(os, "scandir", lambda path: scanned.append(str(path)) or real(path))
    silent = program(tmp_path, "silent", SILENT)
    (tmp_path / "profile").mkdir()
    (tmp_path / "elsewhere").mkdir()
    log.on(temporary=(tmp_path / "elsewhere",))
    outside, inside = os.path.realpath(tmp_path / "profile"), tmp_path / "elsewhere" / "profile"
    inside.mkdir()

    async with async_playwright() as playwright:
        for number, folder in enumerate((outside, inside), 2):
            asked = playwright.chromium.launch_persistent_context(folder, executable_path=silent)
            async with following(asked):
                await soon(lambda number=number: log.profiles(number))

    first, second = (one["n"] for one in log.lines("launch", "begin"))
    assert log.profiles(first)[0] == "not looked at: outside the temporary folders"
    assert isinstance(log.profiles(second)[0], list)
    assert not [one for one in scanned if one.startswith(outside)]
    assert [one for one in scanned if one.startswith(os.path.realpath(inside))], "it would be seen"


async def test_the_folder_of_the_profile_is_listed_one_level_with_its_ages(
    tmp_path: Path, log: Log
) -> None:
    silent = program(tmp_path, "silent", SILENT)
    (tmp_path / "profile" / "Default").mkdir(parents=True)
    (tmp_path / "profile" / "Default" / "Cookies").touch()
    (tmp_path / "profile" / "lock").symlink_to("nowhere-1")
    (tmp_path / "profile" / ("A" * 200)).touch()
    for number in range(80):
        (tmp_path / "profile" / f"z{number}").touch()
    then = time.time() - 1000
    os.utime(tmp_path / "profile" / "Default", (then, then))
    log.on()

    asked = tmp_path / "profile"
    async with async_playwright() as playwright:
        launch = playwright.chromium.launch_persistent_context(asked, executable_path=silent)
        async with following(launch):
            await soon(log.profiles)

    entries = log.profiles()[0]
    assert {"Default", "lock", "A" * 80 + "…"} <= {name for name, _ in entries}
    assert len(entries) == 83, "all of them, the folder and the link with them"
    assert 1000 <= dict(entries)["Default"] < 1000 + BOUND, "an age the test made"
    assert "Cookies" not in json.dumps(log.lines()) and "nowhere" not in json.dumps(log.lines())


async def test_a_stack_outlives_its_launch(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With a ``sample`` in flight (M9.13): when the call comes back the thread that looks at the
    launch is gone, and the ``sample`` goes on — a launch that took twenty seconds arrives while its
    stack is read, and the stack still says what it was waiting for. Here it says it once the
    launch is over, and not before. That the end of the test kills it is a test below."""
    silent = program(tmp_path, "silent", SILENT)
    sampling = in_python(
        tmp_path,
        "sampling",
        f"""
        born()
        for _ in range(3000):
            if os.path.exists({str(tmp_path / "go")!r}):
                break
            time.sleep(0.02)
        print("Call graph:\\n    1 Thread_1", flush=True)
        """,
    )
    born_file = Path(f"{silent}.born")
    made = log.on(looks=(0.1, 3 * BOUND), sample=str(sampling), ps=ps_after(tmp_path, born_file))

    started, thread = [], made._thread  # of this instrument: in the CI the suite's follows this too

    def told(does: Callable[..., None], *given: Any) -> threading.Thread:
        started.append(thread(does, *given))
        return started[-1]

    def mine() -> int:
        return sum(one.is_alive() for one in started)

    monkeypatch.setattr(made, "_thread", told)
    async with async_playwright() as playwright:
        async with following(playwright.chromium.launch(executable_path=silent)) as launching:
            await born_at_last(sampling)
            assert mine() == 3, "of the launch, of the test, and of the stack"
        assert launching.cancelled() and mine() == 2
        assert [one["event"] for one in log.lines("launch")][-1] == "end"

        (tmp_path / "go").touch()
        await soon(log.stacks)

    assert log.stacks() == [["1 Thread_1"]]
    made.between_tests()
    assert mine() == 0 and made.faults == 0


CUT = "sample was cut"


async def test_a_stack_that_does_not_come_is_cut_a_margin_before_the_second_look(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``sample`` took 14 s on Chrome for Testing, on the Mac of 2026-12-04, most of them for the
    symbols. Its limit is the beginning of the second look less the margin — here 2 s after the
    beginning of the launch, which nothing else ends: it is killed, has said nothing, and its line
    comes before the second look. When the program is born after that, it is killed as soon as it
    is asked. Its limit, to the second: the test after this one."""
    monkeypatch.setattr(launch_log, "MARGIN", 1.0)
    silent = program(tmp_path, "silent", SILENT)
    sampling = in_python(tmp_path, "sampling", "born()\ntime.sleep(120)\n")
    born_file = Path(f"{silent}.born")
    log.on(looks=(0.1, 3.0), sample=str(sampling), ps=ps_after(tmp_path, born_file))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)),
    ):
        await soon(lambda: len(log.looks()) == 2)

    begun, first, cut, second = [one for one in log.lines("launch") if one["event"] != "end"]
    assert [(one["event"], one["at"]) for one in (first, cut, second)] == [
        ("look", 0.1),
        ("stack", 0.1),
        ("look", 3.0),
    ]
    assert cut["stack"] == CUT and begun["event"] == "begin"
    told = Path(f"{sampling}.born")
    assert not told.exists() or not alive(born(sampling)), "what was born of it is dead"


async def test_the_main_process_of_the_browser_is_the_one_sampled(tmp_path: Path, log: Log) -> None:
    """And the look is written before its stack is asked: the sampler reads the log at its birth."""
    silent = program(tmp_path, "silent", SILENT)
    looks_then = tmp_path / "looks-then"
    sampling = program(
        tmp_path,
        "sampling",
        f"cat '{log.folder}'/*.jsonl | grep -c '\"event\": \"look\"' > '{looks_then}'\n"
        f"echo \"$@\" >> '{tmp_path}/asked'\n"
        "echo 'Call graph:'\n"
        "echo '    873 Thread_1   DispatchQueue_1: com.apple.main-thread  (serial)'\n"
        "echo '      873 ???  (in sleep)  load address 0x10224c000 + 0x740  [0x10224c740]'\n"
        "echo 'Total number in stack'\n"
        "echo 'Binary Images: /bin/sleep'",
    )
    born_file = Path(f"{silent}.born")
    log.on(looks=(0.1, BOUND), sample=str(sampling), ps=ps_after(tmp_path, born_file))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)),
    ):
        await soon(lambda: any(isinstance(one, list) for one in log.stacks()))
        pid = born(silent)

    (sampled, *_) = [one for one in log.stacks() if isinstance(one, list)]
    assert looks_then.read_text().split() == ["1"], "the look is written before its stack is asked"
    assert [one.split()[:2] for one in (tmp_path / "asked").read_text().splitlines()][0] == [
        str(pid),
        "1",
    ]
    assert sampled == [
        "873 Thread_1 DispatchQueue_1: com.apple.main-thread (serial)",
        "873 ??? (in sleep) + 0x740",
    ]


# ----------------------------------------------------------------------------------------
# What the instrument must not do
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("broken", ["folder", "ps", "ps that fails", "sample", "no sample"])
async def test_a_fault_of_the_instrument_is_not_seen(tmp_path: Path, log: Log, broken: str) -> None:
    """A fault of its own changes nothing: of a launch that is still and is let go, of one that
    fails after it. Each case waits for what it is about."""
    ends = program(tmp_path, "ends", ENDS)
    silent = program(tmp_path, "silent", SILENT)
    after = ps_after(tmp_path, Path(f"{silent}.born"))
    counted = tmp_path / "counted"
    counting = program(tmp_path, "counting", f"echo $1 >> '{counted}'\nexec /bin/ps \"$@\"")
    given: dict[str, Any] = {
        "folder": {"folder": tmp_path / "file" / "log", "ps": str(counting)},
        "ps": {"ps": str(tmp_path / "no-ps")},
        "ps that fails": {"ps": str(program(tmp_path, "ps", "exit 1"))},
        "sample": {"sample": str(program(tmp_path, "sample", "exit 1")), "ps": after},
        "no sample": {"sample": str(tmp_path / "no-sample"), "ps": after},
    }[broken]
    (tmp_path / "file").touch()
    made = log.on(looks=(0.1, 3 * BOUND) if "sample" in broken else (0.1, 0.4), **given)

    async with async_playwright() as playwright:
        async with following(playwright.chromium.launch(executable_path=silent)) as launching:
            await born_at_last(silent)
            if broken == "folder":
                # A line that cannot be written stops nothing that comes after it: both looks of
                # this launch are taken.
                await soon(lambda: counted.exists() and counted.read_text().count("-axo") == 2)
            elif "sample" in broken:
                wanted = "sample gave no call graph" if broken == "sample" else NO_SAMPLE_SAID
                await soon(lambda: wanted in log.stacks())
            else:
                await soon(lambda: len(log.looks()) == 2)
        assert launching.cancelled()
        # The faults of that launch: the one after it may be looked at while it ends, and a look of
        # a launch that ended is a fault of its own.
        faults = made.faults
        with pytest.raises(PlaywrightError, match="has been closed"):
            await playwright.chromium.launch(executable_path=ends)

    assert (faults > 0) is (broken in {"folder", "ps", "ps that fails"})
    if broken == "folder":
        assert not list(tmp_path.rglob("*.jsonl"))
    if broken in {"ps", "ps that fails"}:
        said = {one["fault"] for one in log.lines(event="look")}
        assert said == {"FileNotFoundError" if broken == "ps" else "LookupError"}
        assert not any("processes" in one for one in log.lines(event="look"))


async def test_a_look_cut_short_never_says_that_nobody_was_there(tmp_path: Path, log: Log) -> None:
    """A ``ps`` still in flight when the launch ends is killed by its thread: what it had said by
    then is a part of the table, and a part is not a table."""
    silent = program(tmp_path, "silent", SILENT)
    half = in_python(
        tmp_path,
        "half",
        "print('    1     0     1 Ss   03-09:47:28  20:27.74 /sbin/launchd', flush=True)\n"
        "born()\ntime.sleep(120)\n",
    )
    log.on(looks=(0.1,), ps=str(half))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)) as launching,
    ):
        pid = await born_at_last(half)
    assert launching.cancelled()
    await soon(log.looks)

    (looked,) = log.looks()
    assert looked["fault"] == "LookupError" and "processes" not in looked
    assert log.stacks() == []
    await soon(lambda: not alive(pid))


async def test_a_ps_that_never_ends_is_cut_at_a_look_too(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In its own time: killed, and the look is a fault."""
    monkeypatch.setattr(launch_log, "PS_SECONDS", 0.2)
    silent = program(tmp_path, "silent", SILENT)
    log.on(looks=(0.1,), ps=str(program(tmp_path, "hung", "exec sleep 120")))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)),
    ):
        await soon(log.looks)

    assert [one["fault"] for one in log.looks()] == ["LookupError"]


def test_the_limit_of_the_stack_is_the_second_look_less_the_margin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answer 49 (d): from :data:`LOOKS` and :data:`MARGIN`, on a clock of the test's — the first
    look at 60 s, the second at 150, a margin of 5: the stack has 85 s."""
    now = [1000.0]
    monkeypatch.setattr(launch_log, "_mono", lambda: now[0])
    asked: list[tuple[int, float, float]] = []
    made = Instrument(tmp_path / "log", looks=(60.0, 150.0), ps=table(tmp_path, ROWS))

    def sampled(
        call: launch_log.Call, test: launch_log.Call, main: Process, at: float, limit: float
    ) -> None:
        asked.append((main.pid, at, limit))
        call.over.set()

    monkeypatch.setattr(made, "_sampled", sampled)
    made._watched(launch_log.Call("launch", 1, {}, driver=10, began=940.0), TEST)

    assert asked == [(11, 60.0, 150.0 - 60.0 - launch_log.MARGIN)]


def test_a_child_asked_as_the_launch_ended_is_killed_and_has_said_nothing(tmp_path: Path) -> None:
    """Answer 49 (c): a ``sample`` or a ``ps`` asked when the launch is over is killed at once by
    the thread that started it — also one that would have answered."""
    sampling = program(tmp_path, "sampling", "exec sleep 120")
    made = Instrument(tmp_path / "log", sample=str(sampling))
    call = launch_log.Call("launch", 1, {}, driver=10)
    call.over.set()

    assert made._output(call, [str(sampling)], BOUND) is None
    assert made._stack(call, process(11, 10, 11), BOUND) == CUT
    assert made._output(call, ["/bin/echo", "it would have answered"], BOUND) is None


async def test_a_thread_that_cannot_start_changes_nothing_and_the_end_is_written(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    ends = program(tmp_path, "ends", ENDS)
    made = log.on()
    start = threading.Thread.start

    def refused(one: threading.Thread) -> None:
        if one.name == launch_log.THREAD:
            raise RuntimeError("can't start new thread")
        start(one)

    monkeypatch.setattr(threading.Thread, "start", refused)
    async with async_playwright() as playwright:
        with pytest.raises(PlaywrightError, match="has been closed"):
            await playwright.chromium.launch(executable_path=ends)

    assert [one["event"] for one in log.lines("launch")] == ["begin", "end"]
    assert made.faults == 1 and log.lines()[-1]["outcome"] == "failed"
    assert any("the program ends" in line for line in log.lines()[-1]["story"])


def test_a_look_at_nobody_s_tree_is_a_fault_and_not_a_look_that_saw_nobody(log: Log) -> None:
    made = log.on()
    made._looked(launch_log.Call("launch", 1, {}, driver=os.getpid()), 60.0)
    made._looked(launch_log.Call("launch", 2, {}), 60.0)

    somebody, nobody = log.looks()
    assert os.getpid() in {one["pid"] for one in somebody["processes"]}, "the table was read"
    assert nobody["fault"] == "LookupError" and "processes" not in nobody
    assert launch_log._pid_of(object()) is None


def test_a_look_at_a_healthy_tree_says_the_type_of_each_process(tmp_path: Path) -> None:
    """Asked of the processes of that tree alone, by their pids; a ``ps`` that does not say it
    leaves the rest of the look as it is."""
    says = "11 /a/Chromium --type=gpu-process --user-data-dir=/Users/mario"
    both = program(
        tmp_path,
        "ps-both",
        f"""case "$1" in
  -axo) printf '{ROWS}' ;;
  *) echo "$5" > '{tmp_path}/asked'; echo '{says}' ;;
esac""",
    )
    made = Instrument(tmp_path / "log", ps=str(both))
    made._looked(launch_log.Call("launch", 1, {}, driver=10), 10.0)

    (look,) = lines_of(made)
    assert [(one["pid"], one["type"]) for one in look["processes"]] == [
        (10, ""),
        (11, "gpu-process"),
    ]
    assert (tmp_path / "asked").read_text().strip() == "10,11"
    assert "mario" not in json.dumps(look)


def test_a_playwright_of_another_shape_stops_no_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing is wrapped, and one line says so: the red is of the tests here, and of no other."""
    monkeypatch.setenv(suite_log.VARIABLE, str(tmp_path))
    monkeypatch.delattr(BrowserType, "launch")
    entering = PlaywrightContextManager.__aenter__
    launch_log.configured(tmp_path)

    assert PlaywrightContextManager.__aenter__ is entering
    (file,) = (tmp_path / launch_log.FOLDER).glob("*.jsonl")
    (line,) = [json.loads(one) for one in file.read_text().splitlines()]
    assert (line["kind"], line["event"], line["error"]) == (
        "instrument",
        "missing",
        "AttributeError",
    )


def outcomes(folder: Path, environ: Mapping[str, str]) -> dict[str, tuple[str, str]]:
    """How each case ended in a pytest of its own, and with which exception: its type and the first
    line of what it says — the story Playwright attaches is told in no fixed order."""
    folder.mkdir()
    for name, body in (("silent", SILENT), ("ends", ENDS)):
        program(folder, name, body)
    environment = {
        name: value
        for name, value in os.environ.items()
        if name not in (suite_log.VARIABLE, launch_log.WIDE)
    }
    report = folder / "report.xml"
    subprocess.run(
        [sys.executable, "-m", "pytest", CASES, "-p", "no:cacheprovider", "--no-cov", "-n0", "-q"]
        + [f"--junitxml={report}"],
        cwd=REPO,
        capture_output=True,
        check=False,
        timeout=180,
        env={**environment, "PROGRAMS": str(folder), **environ},
    )
    ended: dict[str, tuple[str, str]] = {}
    for case in ElementTree.parse(report).getroot().iter("testcase"):
        failure = case.find("failure")
        said = "" if failure is None else failure.get("message", "")
        first, *_ = (*said.splitlines(), "")
        ended[str(case.get("name"))] = ("passed" if failure is None else "failed", first)
    return ended


def test_no_outcome_changes_with_it_and_without_the_variable_playwright_is_not_wrapped(
    tmp_path: Path,
) -> None:
    """A test that passes, one that fails for a launch, one whose launch is cancelled: the same
    outcome and the same exception. And without ``SUITE_LOG``, nothing is wrapped and nothing is
    written — nor with the variable of the wide look alone."""
    logs = tmp_path / "log"
    without = outcomes(tmp_path / "without", {launch_log.WIDE: "1"})
    with_it = outcomes(tmp_path / "with", {suite_log.VARIABLE: str(logs)})

    untouched = "test_the_functions_of_playwright_are_its_own"
    assert without.pop(untouched) == ("passed", "")
    assert with_it.pop(untouched)[0] == "failed"
    assert with_it == without
    assert {name: how for name, (how, _) in without.items()} == {
        "test_passes": "passed",
        "test_fails_for_a_launch": "failed",
        "test_its_launch_is_cancelled": "failed",
    }
    assert without["test_fails_for_a_launch"][1] == (
        "playwright._impl._errors.TargetClosedError: BrowserType.launch: "
        "Target page, context or browser has been closed"
    )
    assert "CancelledError" in without["test_its_launch_is_cancelled"][1]
    assert [path.name for path in sorted((tmp_path / "without").iterdir())] == [
        "ends",
        "ends.born",
        "report.xml",
        "silent",
        "silent.born",
    ]
    assert not list((tmp_path / "without").rglob(launch_log.FOLDER))
    # Decision 23 (a): the lines of the launches are beside the log of the suite, not in it.
    of_the_suite = [json.loads(line) for file in logs.glob("*.jsonl") for line in file.open()]
    beside = (logs / launch_log.FOLDER).glob("*.jsonl")
    written = [json.loads(line) for file in beside for line in file.open()]
    # A launch that took its minute, on a machine at its limit, is looked at: not what is asked.
    of_the_launches = [one for one in written if "at" not in one]
    assert of_the_suite and all("id" in one and "kind" not in one for one in of_the_suite)
    assert [(one["kind"], one["event"]) for one in of_the_launches] == [
        ("driver", "begin"),
        ("driver", "end"),
        ("driver", "begin"),
        ("driver", "end"),
        ("launch", "begin"),
        ("launch", "end"),
        ("driver", "begin"),
        ("driver", "end"),
        ("launch", "begin"),
        ("launch", "end"),
    ]
    assert sorted(path.name for path in logs.iterdir() if path.is_dir()) == [launch_log.FOLDER]
    assert all(one["faults"] == 0 for one in of_the_launches)


@pytest.mark.parametrize("which", [*launch_log.LAUNCHES, "__aenter__"])
@pytest.mark.parametrize(
    "raised",
    [PlaywrightTimeout("x"), asyncio.CancelledError("y"), KeyboardInterrupt(), None],
    ids=lambda one: type(one).__name__,
)
async def test_the_value_and_the_exception_pass_as_they_were(
    log: Log, monkeypatch: pytest.MonkeyPatch, which: str, raised: BaseException | None
) -> None:
    """The very same object, whatever it is, with the arguments it was asked with."""
    value, asked = object(), []

    async def real(*args: Any, **named: Any) -> object:
        asked.append((args, named))
        if raised is not None:
            raise raised
        return value

    of = PlaywrightContextManager if which == "__aenter__" else BrowserType
    monkeypatch.setattr(of, which, real)
    log.on(ps="/nonexistent/ps", looks=())
    given: tuple[tuple[Any, ...], dict[str, Any]] = ((self := object(),), {})
    if of is BrowserType:
        given = ((self, "folder"), {"headless": False, "args": ["--one"]})
    got: object = None
    try:
        got = await getattr(of, which)(*given[0], **given[1])
    except BaseException as error:  # noqa: BLE001 — the very object is what is asked
        got = error
    log.off()

    assert got is (value if raised is None else raised) and asked == [given]
    if raised is not None:
        assert raised.__cause__ is None and raised.__context__ is None
    first, last = log.lines()
    assert (first["event"], last["event"]) == ("begin", "end")
    if of is BrowserType:
        assert (first["window"], first["arguments"]) == (True, 1)
    expected = {None: "arrived", asyncio.CancelledError: "cancelled"}
    assert last["outcome"] == expected.get(raised and type(raised), "failed")


async def test_what_playwright_refuses_is_refused_by_playwright(
    log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder and arguments of another type: the refusal, and its words, are the same with the
    instrument and without — which reads what it can. Without, also where the suite's is on."""
    for of, name in (
        (PlaywrightContextManager, "__aenter__"),
        (BrowserType, "launch_persistent_context"),
    ):
        monkeypatch.setattr(of, name, inspect.unwrap(getattr(of, name)))

    async def refused() -> str:
        async with async_playwright() as playwright:
            with pytest.raises(Exception) as raised:  # noqa: B017, PT011 — its words are compared
                await playwright.chromium.launch_persistent_context(
                    12,  # type: ignore[arg-type]
                    args=3,  # type: ignore[arg-type]
                )
        return f"{type(raised.value).__name__}: {raised.value}"

    without = await refused()
    log.on()

    assert await refused() == without
    first, *_, last = log.lines("launch")
    assert "arguments" not in first and last["outcome"] == "failed"


def test_an_instrument_that_followed_nothing_writes_nothing(tmp_path: Path, log: Log) -> None:
    log.on()

    assert not log.folder.exists() and not log.folder.parent.exists()


def test_what_is_wrapped_is_put_back(log: Log) -> None:
    def now() -> tuple[object, ...]:
        launches = (getattr(BrowserType, name) for name in launch_log.LAUNCHES)
        return (PlaywrightContextManager.__aenter__, *launches)

    before = now()
    log.on()
    during = now()
    log.off()

    assert all(one is not other for one, other in zip(before, during, strict=True))
    assert now() == before
    assert all(asyncio.iscoroutinefunction(one) for one in during)


# ----------------------------------------------------------------------------------------
# The filter, and the readings, on texts of the test's
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "filtered"),
    [
        ("cannot open /Users/mario/Library/x", "cannot open <path>"),
        ("cannot open /Users/mario/My secret file.txt: no", "cannot open <path>: no"),
        ("in (/Volumes/My disk/a b) x", "in (<path>) x"),
        ("cannot open /Users/o'neil/a file", "cannot open <path> file"),
        ("~/x and ./y/z", "<path>"),
        ("file:///tmp/a", "file:<path>"),
        ("relative/to/nothing here", "<path> here"),
        ("mario and marios and mario-2 of MARIO", "<user> and marios and <user>-2 of <user>"),
        ("pytest-of-mario mario_x", "pytest-of-<user> <user>_x"),
        ("--token=abc --flag --data=/Users/mario/p", "--token=<value> --flag --data=<value>"),
        ("--password hunter2 then", "--password=<value> then"),
        ("on il-mac-di-mario.local now", "on <host> now"),
        ("[9:8:1203/101112.34:ERROR:x.cc(1)] said", "[9:8:1203/101112.34:ERROR:x.cc(1)] said"),
        ("1203/101112 and 1203/101112/Users/mario", "1203/101112 and <path>"),
        ("exitCode=1, signal=null pid=12", "exitCode=1, signal=null pid=12"),
    ],
)
def test_nothing_of_a_home_gets_out_of_a_line(raw: str, filtered: str) -> None:
    assert clean(raw, PRIVATE) == filtered


def test_the_names_of_this_machine_are_the_ones_the_filter_knows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = SimpleNamespace(pw_dir="/Users/home", pw_name="mr", pw_gecos="Mario de Rossi,,")
    monkeypatch.setattr("pwd.getpwuid", lambda _: entry)
    monkeypatch.setenv("HOME", "/somewhere/of the test")
    monkeypatch.delenv("USERPROFILE", raising=False)
    monkeypatch.setattr("socket.gethostname", lambda: "machine.of.the.test")
    names = launch_log.private_names()

    assert names == {
        "of the test": "<home>",
        "home": "<home>",
        "mr": "<user>",
        "Mario": "<user>",
        "Rossi": "<user>",
        "machine.of.the.test": "<host>",
        "machine": "<host>",
    }
    assert clean("/somewhere/of the test/x: home on machine-2", names) == (
        "<path>: <home> on <host>-2"
    )


def test_the_story_keeps_the_name_of_the_program_and_how_many_words() -> None:
    told = story(
        "BrowserType.launch: Timeout 3000ms exceeded.\nCall log:\n"
        "  - <launching> /Users/mario/x/Google Chrome for Testing --one --two=/x about:blank\n"
        "  - <launched> pid=12\n"
        "  - [pid=12][err] a line\n"
        "  - [pid=12][err] a line\n",
        PRIVATE,
    )

    assert told == [
        "BrowserType.launch: Timeout 3000ms exceeded.",
        "Call log:",
        "<launching> Google Chrome for Testing (3 words)",
        "<launched> pid=12",
        "[pid=12][err] a line",
    ]


def test_the_story_counts_the_words_of_the_command_not_its_arguments() -> None:
    """Answer 59 (a): Playwright joins the arguments with a space (``coreBundle.js:9314``), and
    after one that has a space in it no one can tell where it ends — three arguments, four words.
    The line says what it counts; how many arguments the launch asked is in its first line."""
    told = story(
        "<launching> /x/Google Chrome for Testing --one --user-data-dir=/A B/C --two", PRIVATE
    )

    assert told == ["<launching> Google Chrome for Testing (4 words)"]


def test_a_long_story_is_cut_in_its_middle_and_a_long_line_at_its_end() -> None:
    told = story("\n".join(f"line {number}" for number in range(500)), PRIVATE)

    assert len(told) == launch_log.LINES + 1
    assert told[0] == "line 0" and told[-1] == "line 499"
    assert told[launch_log.LINES // 2] == f"… {500 - launch_log.LINES} lines left out"
    (cut,) = story("x" * 1000, PRIVATE)
    assert cut == "x" * launch_log.WIDTH + "…"


def process(pid: int, parent: int, group: int, name: str = "x", state: str = "S") -> Process:
    return Process(pid, parent, group, state, "00:01", "0:00.01", name)


def test_the_tree_of_a_driver_is_its_descendants_and_the_groups_they_lead() -> None:
    """Answer 49 (b): in one table, on its own — the descendants of the driver, and whoever is in
    the group of one of them; nothing remembered from another table."""
    known = [
        process(1, 0, 1, "launchd"),
        process(10, 5, 5, "node"),
        process(11, 10, 11, "browser"),
        process(12, 11, 11, "renderer"),
        process(13, 1, 11, "an orphan of the browser"),
        process(14, 12, 14, "deep"),
        process(15, 1, 14, "an orphan of deep"),
        process(20, 5, 5, "another driver"),
        process(21, 20, 21, "another browser"),
        process(30, 1, 30, "born before"),
    ]
    later = [process(10, 5, 5, "node"), process(13, 1, 11, "an orphan of the browser")]

    assert tree(known, 10) == {10, 11, 12, 13, 14, 15}
    assert tree(known, 20) == {20, 21}
    assert tree(known, 99) == set(), "a driver that is not in the table"
    assert tree(later, 10) == {10}, "the leader of its group is gone: not in the tree"


def test_what_ps_says_is_read_with_the_name_alone() -> None:
    said = (
        "    1     0     1 Ss   03-09:47:28  20:27.74 /sbin/launchd\n"
        "   12    10    12 R    00:01   0:00.02 /a/Google Chrome for Testing.app/Google Chrome\n"
        "no row of a process\n"
    )

    assert launch_log.rows(said) == [
        Process(1, 0, 1, "Ss", "03-09:47:28", "20:27.74", "launchd"),
        Process(12, 10, 12, "R", "00:01", "0:00.02", "Google Chrome"),
    ]


def test_of_a_command_line_only_the_type_stays() -> None:
    """208: of the commands the name and the type. The rest of a line — a folder, an address, a word
    of somebody's — is not kept anywhere."""
    said = (
        "   10 /a/folder of mario/node cli.js run-driver\n"
        "   11 /a/Chromium --headless --user-data-dir=/Users/mario/profile\n"
        "  12 /a/Chromium --type=renderer --lang=it https://segreto.example/?q=mario\n"
        "  13 /a/Chromium --type=utility --utility-sub-type=network.mojom.NetworkService --x=y\n"
        "ps: a word of its own\n"
    )
    assert types(said) == {
        10: "",
        11: "",
        12: "renderer",
        13: "utility network.mojom.NetworkService",
    }


def test_of_a_sample_only_the_call_graph_stays_and_no_address() -> None:
    said = (
        "Path: /Users/mario/x\nCall graph:\n"
        "    9 start  (in dyld) + 6992  [0x1880004e4]\n"
        "      9 ???  (in Framework)  load address 0x10224c000 + 0x740  [0x10224c740,0x1]\n\n"
        "Total number in stack (recursive counted multiple, when >=5):\nBinary Images: /bin/x\n"
    )

    assert stack(said, PRIVATE) == ["9 start (in dyld) + 6992", "9 ??? (in Framework) + 0x740"]
    assert stack("sample cannot examine process 12", PRIVATE) == []
    deep = "Call graph:\n" + "\n".join(f"{one} f{one} (in lib)" for one in range(500))
    assert stack(deep, PRIVATE) == [f"{one} f{one} (in lib)" for one in range(500)]


DRIVER = 10


def driver_lines(ended: bool = True) -> list[dict[str, Any]]:
    begun = [{"kind": "driver", "event": "begin"}]
    return [*begun, {"kind": "driver", "event": "end"}] if ended else begun


def launch_lines(
    *looks: list[tuple[int, int, str]], told: list[str] | None = None
) -> list[dict[str, Any]]:
    """The lines of a launch: at each look the processes that are there — pid, parent, state."""
    seen = [
        {
            "kind": "launch",
            "event": "look",
            "at": at,
            "processes": [
                {"pid": pid, "parent": parent, "state": state, "ours": True}
                for pid, parent, state in ((DRIVER, 5, "S"), *look)
            ],
        }
        for at, look in zip((60.0, 150.0), looks, strict=False)
    ]
    last = [] if told is None else [{"kind": "launch", "event": "end", "story": told}]
    begun = {"kind": "launch", "event": "begin", "driver": DRIVER}
    return [*driver_lines(), begun, *seen, *last]


BEFORE = ["BrowserType.launch: Timeout 180000ms exceeded."]
BORN = [*BEFORE, "Call log:", "<launching> chrome (9 words)", "<launched> pid=11"]
SPOKE = [*BORN, "[pid=11][err] a line"]


@pytest.mark.parametrize(
    ("lines", "where"),
    [
        (driver_lines(ended=False), 0),
        (driver_lines(), 1),
        (launch_lines([], [], told=BEFORE), 2),
        (launch_lines([], []), 3),
        (launch_lines([], [], told=BORN), 4),
        (launch_lines([(11, DRIVER, "S")], [(11, DRIVER, "S")], told=BORN), 5),
        (launch_lines([(11, DRIVER, "S")]), 5),
        (launch_lines([], [(11, DRIVER, "S"), (12, 11, "S")], told=BORN), 6),
        (launch_lines([(11, DRIVER, "S")], [(11, DRIVER, "S")], told=SPOKE), 6),
        (launch_lines([(11, DRIVER, "S"), (12, 11, "T")], [], told=BORN), 7),
    ],
)
def test_where_a_launch_had_got_to_is_a_row_of_the_table(
    lines: list[dict[str, Any]], where: int
) -> None:
    assert place(lines) == launch_log.PLACES[where]


def test_the_driver_and_a_stranger_decide_nothing() -> None:
    """A stopped driver is not a stopped browser; a process that is not of this launch is nobody's;
    a launch nobody looked at is not told, and a look that saw no table is not a look that saw
    nobody."""
    alone = launch_lines([], [], told=BORN)
    alone[3]["processes"] = [
        {"pid": DRIVER, "parent": 5, "state": "T", "ours": True},
        {"pid": 40, "parent": DRIVER, "state": "T", "ours": False},
    ]
    blind = launch_lines(told=BORN)
    blind.append({"kind": "launch", "event": "look", "at": 60.0, "fault": "LookupError"})

    assert place(alone) == launch_log.PLACES[4]
    assert place(launch_lines(told=BORN)) == place(blind) == launch_log.UNTOLD


def test_a_browser_that_ended_and_one_that_went_away_are_not_one_that_is_there() -> None:
    """One that has ended and waits to be collected is one the driver has not heard; one that was
    there at a look and not at the next has no row."""
    ended = launch_lines([(11, DRIVER, "Z")], [(11, DRIVER, "Z")], told=BORN)
    went = launch_lines([(11, DRIVER, "S"), (12, 11, "S")], [(11, DRIVER, "Z")], told=BORN)

    assert place(ended) == launch_log.PLACES[4]
    assert place(went) == place(launch_lines([(11, DRIVER, "S")], [], told=BORN)) == launch_log.GONE


def test_the_table_of_the_document_has_as_many_rows_as_the_reading() -> None:
    document = (REPO / "docs" / "milestones" / "M9.9.md").read_text(encoding="utf-8")
    table = document.split("| Il record porta |", 1)[1].split("\n\n", 1)[0]

    assert len(re.findall(r"^\| ", table, re.MULTILINE)) == len(launch_log.PLACES)


# ----------------------------------------------------------------------------------------
# The instrument reduced (answer 49 of the branch): what it writes now
# ----------------------------------------------------------------------------------------

ROWS = (
    "   10     5     5 S    00:20   0:00.01 node\n   11    10    11 S    00:05   0:00.01 browser\n"
)
"""A table of the test's: a driver, 10, and the main process of its browser, 11."""


HELD = """n=0
while [ ! -e '{go}' ] && [ $n -lt 3000 ]; do sleep 0.02; n=$((n+1)); done
printf '{rows}'"""
"""A ``ps`` of the test's that says ``rows`` once the test lets it — and that ends by itself: one
with no end outlived a red of its test, and its worker (2027-01-01)."""
TEST = launch_log.Call("test", 0, {})
"""The test a launch of these is of, where nothing is asked of it."""


def table(folder: Path, rows: str) -> str:
    """A ``ps`` of the test's that says ``rows`` and ends."""
    return str(program(folder, "ps-table", f"printf '{rows}'"))


def lines_of(made: Instrument) -> list[dict[str, Any]]:
    """What an instrument of the test's wrote — not a line its thread is writing."""
    if not made.file.exists():
        return []
    written = made.file.read_text().splitlines(keepends=True)
    return [json.loads(one) for one in written if one.endswith("\n")]


def watching(
    made: Instrument, call: launch_log.Call, test: launch_log.Call | None = None
) -> threading.Thread:
    """The thread of a launch of the test's, started as the instrument starts its own."""
    call.watch = made._thread(made._watched, call, made._test if test is None else test)
    return call.watch


def test_an_entry_that_goes_away_while_the_folder_is_read_is_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answer 49 (e): Chrome takes a file of its own away while the folder is read."""
    folder = tmp_path / "profile"
    folder.mkdir()
    (folder / "stays").touch()
    (folder / "goes").touch()
    real = os.scandir

    @contextlib.contextmanager
    def listed(path: str) -> Iterator[Iterator[os.DirEntry[str]]]:
        with real(path) as entries:
            found = list(entries)
        (folder / "goes").unlink()
        yield iter(found)

    monkeypatch.setattr(os, "scandir", listed)
    made = Instrument(tmp_path / "log", temporary=(tmp_path,))

    listing = made._profile(str(folder))
    assert isinstance(listing, list) and [name for name, _ in listing] == ["stays"]


def test_a_line_carries_the_test_that_began_its_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answer 49 (a): the name is the call's, fixed when it began — a line written later, while
    another test runs, still says whose it is."""
    made = Instrument(tmp_path / "log")
    mine = os.environ["PYTEST_CURRENT_TEST"]
    call = made.begun("driver")
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "tests/another.py::test_now (call)")
    made.ended(call, None)

    assert [one["test"] for one in lines_of(made)] == [mine, mine]


@pytest.mark.parametrize("named", ["no driver", "no browser"])
def test_a_first_look_that_did_not_name_the_browser_asks_no_stack(
    tmp_path: Path, named: str
) -> None:
    """Answer 49 (d): no driver, or a driver whose children lead no group of their own — a child
    in the driver's group is not a browser —: no line of a stack, after either look."""
    helper = "   12    10     5 S    00:01   0:00.01 helper\n"
    rows = ROWS.splitlines(keepends=True)[0] + helper if named == "no browser" else ROWS
    asked = tmp_path / "asked"
    sampling = program(tmp_path, "sampling", f"echo \"$@\" >> '{asked}'")
    made = Instrument(
        tmp_path / "log", looks=(0.01, 0.4), ps=table(tmp_path, rows), sample=str(sampling)
    )
    driver = None if named == "no driver" else 10
    made._watched(launch_log.Call("launch", 1, {}, driver=driver), TEST)

    assert [(one["event"], one["at"]) for one in lines_of(made)] == [("look", 0.01), ("look", 0.4)]
    assert not asked.exists()


def test_a_first_look_that_named_the_browser_asks_its_stack_once(tmp_path: Path) -> None:
    """Answer 49 (d): after the first look, of the main process of the browser it named — awaited
    as what it is, with all the time the test's bound gives it."""
    asked = tmp_path / "asked"
    sampling = program(tmp_path, "sampling", f"echo \"$@\" >> '{asked}'")
    made = Instrument(
        tmp_path / "log", looks=(0.01, 3 * BOUND), ps=table(tmp_path, ROWS), sample=str(sampling)
    )
    call = launch_log.Call("launch", 1, {}, driver=10)
    thread = watching(made, call)
    try:
        until(lambda: any(one["event"] == "stack" for one in lines_of(made)))
    finally:
        call.over.set()
        thread.join(BOUND)

    assert [(one["event"], one["at"]) for one in lines_of(made)] == [
        ("look", 0.01),
        ("stack", 0.01),
    ]
    assert asked.read_text().split()[:2] == ["11", "1"]
    assert [one.get("pid") for one in lines_of(made) if one["event"] == "stack"] == [11]


def test_a_sample_in_flight_when_the_test_ends_is_killed_by_its_thread_and_said_nothing(
    tmp_path: Path,
) -> None:
    """Answers 49 (c) and 50: who ends the test signals and waits; the thread kills its child and
    comes back. A ``sample`` that would have said its stack once interrupted — as the one of the Mac
    does — is killed, and has said nothing. Until M9.13 the end of its launch did the same."""
    sampling = in_python(
        tmp_path,
        "sampling",
        """
        signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
        born()
        signal.sigwait({signal.SIGINT})
        print("Call graph:\\n    1 Thread_1", flush=True)
        """,
    )
    made = Instrument(
        tmp_path / "log", looks=(0.01, 3 * BOUND), ps=table(tmp_path, ROWS), sample=str(sampling)
    )
    call = launch_log.Call("launch", 1, {}, driver=10)
    thread = watching(made, call)
    pid = born(sampling)
    try:
        made._collected(call)
        assert not thread.is_alive() and alive(pid)
        made.between_tests()
        assert not alive(pid)
    finally:
        if alive(pid):
            os.kill(pid, 9)

    assert [one["stack"] for one in lines_of(made) if one["event"] == "stack"] == [CUT]


def test_a_ps_in_flight_when_the_launch_ends_is_killed_by_its_thread_and_the_look_is_a_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answer 49 (c): not left to end, not interrupted, not waited for by the call — killed by the
    thread that started it, as soon as it sees the end; and what it had said is not a table."""
    monkeypatch.setattr(launch_log, "PS_SECONDS", 10 * BOUND)
    monkeypatch.setattr(launch_log, "INTERRUPTED_SECONDS", 10 * BOUND, raising=False)
    half = in_python(
        tmp_path,
        "half",
        "print('    1     0     1 Ss   03-09:47:28  20:27.74 /sbin/launchd', flush=True)\n"
        "born()\ntime.sleep(120)\n",
    )
    made = Instrument(tmp_path / "log", looks=(0.01,), ps=str(half))
    call = launch_log.Call("launch", 1, {}, driver=10)
    thread = watching(made, call)
    pid = born(half)
    try:
        threading.Thread(target=made._collected, args=(call,), daemon=True).start()
        until(lambda: lines_of(made))
        thread.join(BOUND)
    finally:
        if alive(pid):
            os.kill(pid, 9)

    (look,) = lines_of(made)
    assert look["fault"] == "LookupError" and "processes" not in look
    assert not thread.is_alive()


def test_a_thread_that_does_not_come_back_in_its_margin_is_a_fault_and_its_late_line_is_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answers 49 (c) and (a): the call waits for its thread no longer than the margin, and a line
    the thread writes later says whose it is."""
    monkeypatch.setattr(launch_log, "MARGIN", 0.1, raising=False)
    monkeypatch.setattr(launch_log, "INTERRUPTED_SECONDS", 0.1, raising=False)
    entered, go = threading.Event(), threading.Event()
    real = launch_log._Popen

    def held(*args: Any, **named: Any) -> Any:
        entered.set()
        go.wait(BOUND)
        return real(*args, **named)

    monkeypatch.setattr(launch_log, "_Popen", held)
    made = Instrument(tmp_path / "log", looks=(0.01,), ps=table(tmp_path, ROWS))
    mine = os.environ["PYTEST_CURRENT_TEST"]
    call = launch_log.Call("launch", 1, {}, driver=10)
    thread = watching(made, call)
    try:
        until(entered.is_set)
        made._collected(call)
        assert made.faults == 1 and thread.is_alive()
        monkeypatch.setenv("PYTEST_CURRENT_TEST", "tests/another.py::test_now (call)")
    finally:
        go.set()
    thread.join(BOUND)

    (look,) = lines_of(made)
    assert (look["test"], look["fault"]) == (mine, "LookupError") and "processes" not in look


# ----------------------------------------------------------------------------------------
# The third reading (answer 57): what the instrument writes is what it saw
# ----------------------------------------------------------------------------------------


def test_a_sample_that_refused_has_given_no_call_graph_and_not_said_nothing(
    tmp_path: Path,
) -> None:
    """Its 6: what a ``sample`` that ended by itself said without a call graph — a refusal, or
    nothing at all — is no call graph; «said nothing» would not be true of a refusal."""
    sampling = program(tmp_path, "sampling", "echo 'sample cannot examine process 11'; exit 1")
    made = Instrument(tmp_path / "log", sample=str(sampling))

    call = launch_log.Call("launch", 1, {}, driver=10)
    assert made._stack(call, process(11, 10, 11), BOUND) == "sample gave no call graph"


def test_no_list_is_cut_without_a_word(tmp_path: Path) -> None:
    """Its 8: the folder of the profile and the call graph, whole — a list cut without a sign would
    say that what was left out is not there."""
    folder = tmp_path / "profile"
    folder.mkdir()
    for number in range(200):
        (folder / f"z{number:03}").touch()
    made = Instrument(tmp_path / "log", temporary=(tmp_path,))

    listing = made._profile(str(folder))
    assert isinstance(listing, list) and len(listing) == 200
    deep = "Call graph:\n" + "\n".join(f"{one} f{one} (in lib)" for one in range(500))
    assert stack(deep, PRIVATE) == [f"{one} f{one} (in lib)" for one in range(500)]


# ----------------------------------------------------------------------------------------
# The mutants that lived (answer 64): each one killed by a test of what it changed
# ----------------------------------------------------------------------------------------


def test_with_a_single_look_no_stack_is_asked(tmp_path: Path) -> None:
    """The look named the browser, and no look comes after it: the stack has no limit to be given,
    and is not asked."""
    asked = tmp_path / "asked"
    sampling = program(tmp_path, "sampling", f"echo \"$@\" >> '{asked}'")
    made = Instrument(
        tmp_path / "log", looks=(0.01,), ps=table(tmp_path, ROWS), sample=str(sampling)
    )

    made._watched(launch_log.Call("launch", 1, {}, driver=10), TEST)

    assert [(one["event"], one["at"]) for one in lines_of(made)] == [("look", 0.01)]
    assert not asked.exists()


def test_a_ps_killed_by_another_after_part_of_its_table_has_said_nothing(tmp_path: Path) -> None:
    """A child that ended by a signal not of the instrument's — here its own — has said nothing too:
    what it wrote before is a part of a table, and a part says that the rest was not there."""
    driver_only = ROWS.splitlines(keepends=True)[0]
    cut = program(tmp_path, "ps-cut", f"printf '{driver_only}'; kill -9 $$")
    made = Instrument(tmp_path / "log", looks=(0.01,), ps=str(cut))

    made._watched(launch_log.Call("launch", 1, {}, driver=10), TEST)

    (look,) = lines_of(made)
    assert look["fault"] == "LookupError" and "processes" not in look and made.faults == 1


def test_a_launch_that_ended_as_its_first_look_was_written_asks_no_stack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The end of the launch came between the first look and its stack — built here by ending the
    call as the look comes back —: the stack is not asked of a launch that is over."""
    sampling = program(tmp_path, "sampling", SILENT)
    made = Instrument(
        tmp_path / "log", looks=(0.01, 3 * BOUND), ps=table(tmp_path, ROWS), sample=str(sampling)
    )
    looked = made._looked

    def looked_and_ended(call: launch_log.Call, at: float) -> Process | None:
        main = looked(call, at)
        call.over.set()
        return main

    monkeypatch.setattr(made, "_looked", looked_and_ended)
    made._watched(launch_log.Call("launch", 1, {}, driver=10), TEST)

    assert [(one["event"], one["at"]) for one in lines_of(made)] == [("look", 0.01)]


def test_a_fault_of_the_instrument_as_a_launch_ends_is_counted_and_the_end_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What breaks in the instrument as a launch ends — here the story — is the instrument's:
    counted, and the line of the end is written all the same."""

    def broken(said: str, private: Mapping[str, str]) -> list[str]:
        raise ValueError(said)

    monkeypatch.setattr(launch_log, "story", broken)
    made = Instrument(tmp_path / "log")

    made.ended(launch_log.Call("launch", 1, {}, driver=10), RuntimeError("the launch's"))

    (end,) = lines_of(made)
    assert (end["event"], end["outcome"], end["error"]) == ("end", "failed", "RuntimeError")
    assert end["faults"] == 1 and "story" not in end


# ----------------------------------------------------------------------------------------
# A test that launched and is not over (M9.13)
# ----------------------------------------------------------------------------------------


def launched(made: Instrument, driver: int = 10, *, arrived: bool = True) -> launch_log.Call:
    """A launch of this test's, on a driver of the test's."""
    call = made.begun("launch", driver=driver)
    if arrived:
        made.ended(call, None)
    return call


def of_the_test(made: Instrument, event: str) -> list[dict[str, Any]]:
    return [one for one in lines_of(made) if (one["kind"], one["event"]) == ("test", event)]


@pytest.mark.parametrize("arrived", [True, False], ids=["arrived", "not arrived"])
def test_a_test_that_launched_and_is_not_over_is_looked_at(tmp_path: Path, arrived: bool) -> None:
    """**What the red of 2027-01-01 did not say**: a launch arrived in 1.3 seconds, and then a click
    never came back. The line has the drivers of the test, the processes of their trees with the
    parent, the state, the age and how much each has worked; the stack of the main one comes after,
    once. It is the test's whether its launch arrived or not."""
    asked = tmp_path / "asked"
    sampling = program(tmp_path, "sampling", f"echo \"$@\" >> '{asked}'; echo 'Call graph: a'")
    made = Instrument(
        tmp_path / "log",
        looks=(3 * BOUND,),
        test_looks=(0.01, 3 * BOUND),
        ps=table(tmp_path, ROWS),
        sample=str(sampling),
    )
    call = launched(made, arrived=arrived)
    try:
        until(lambda: of_the_test(made, "stack"))
    finally:
        made._collected(call)
        made.between_tests()

    (look,) = of_the_test(made, "look")
    assert (look["at"], look["drivers"]) == (0.01, [10])
    assert look["test"] == os.environ["PYTEST_CURRENT_TEST"]
    assert [
        {name: one[name] for name in ("pid", "parent", "state", "age", "cpu", "name", "ours")}
        for one in look["processes"]
    ] == [
        {
            "pid": pid,
            "parent": parent,
            "state": "S",
            "age": age,
            "cpu": "0:00.01",
            "name": name,
            "ours": True,
        }
        for pid, parent, age, name in ((10, 5, "00:20", "node"), (11, 10, "00:05", "browser"))
    ]
    assert asked.read_text().split()[0] == "11" and len(asked.read_text().splitlines()) == 1
    assert [one["stack"] for one in of_the_test(made, "stack")] == [["a"]]
    assert made.faults == 0


def test_a_look_at_a_test_sees_each_driver_of_it_and_none_of_the_one_before(tmp_path: Path) -> None:
    """Two openings of a test are two drivers; the one of the test before is not of this one."""
    rows = ROWS + "   20     5     5 S    00:09   0:00.01 node\n"
    rows += "   21    20    21 S    00:08   0:00.01 browser\n"
    rows += "   30     5     5 S    09:09   0:00.01 node\n"
    held = program(tmp_path, "ps-held", HELD.format(go=tmp_path / "go", rows=rows))
    made = Instrument(tmp_path / "log", test_looks=(0.01,), ps=str(held))
    launched(made, 30)
    made.between_tests()
    before = {one for one in threading.enumerate() if one.name == launch_log.THREAD}
    try:
        launched(made, 10)
        launched(made, 20)
        now = {one for one in threading.enumerate() if one.name == launch_log.THREAD}
        assert len(now - before) == 1, "one thread looks at a test, however many it launched"
        (tmp_path / "go").touch()
        until(lambda: any("processes" in one for one in of_the_test(made, "look")))
    finally:
        (tmp_path / "go").touch()
        made.between_tests()

    look = of_the_test(made, "look")[-1]
    assert look["drivers"] == [10, 20]
    assert {one["pid"] for one in look["processes"]} == {10, 11, 20, 21}


def test_a_stack_is_the_test_s_and_not_its_launch_s(tmp_path: Path) -> None:
    """Of a launch that is over, in a test that is not: what ``sample`` says is taken whole."""
    sampling = program(tmp_path, "sampling", "echo 'Call graph: a'")
    made = Instrument(tmp_path / "log", sample=str(sampling))
    call = launch_log.Call("launch", 1, {}, driver=10)
    call.over.set()

    made._sampled(call, launch_log.Call("test", 0, {}), process(11, 10, 11), 10.0, BOUND)

    assert [one["stack"] for one in lines_of(made)] == [["a"]]


def test_the_end_of_a_test_waits_for_what_looks_at_it_and_for_each_stack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made = Instrument(tmp_path / "log")
    waited: list[object] = []
    monkeypatch.setattr(made, "_joined", waited.append)
    looks, one, another = (threading.Thread() for _ in range(3))
    made._test.watch = looks
    made._test.stacks += [one, another]
    over = made._test.over

    made.between_tests()

    assert over.is_set() and waited == [looks, one, another]


def test_the_time_of_a_test_is_counted_from_its_beginning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """And not from its launch, which may come late: on a clock of the test's — begun at 1000, the
    launch at 1700, a look at 600 — it is looked at once it launches."""
    now = [1000.0]
    made = Instrument(tmp_path / "log", test_looks=(600.0,), ps=table(tmp_path, ROWS))
    with monkeypatch.context() as patched:
        patched.setattr(launch_log, "_mono", lambda: now[0])
        made.between_tests()
        now[0] = 1700.0
        launched(made)
        until(lambda: of_the_test(made, "look"))
    made.between_tests()

    (look,) = of_the_test(made, "look")
    assert (look["at"], look["after"]) == (600.0, 700.0)


def test_a_test_that_is_over_is_not_looked_at(tmp_path: Path) -> None:
    """Nor one that launched nothing: no thread, no line."""
    before = {one for one in threading.enumerate() if one.name == launch_log.THREAD}
    made = Instrument(tmp_path / "log", test_looks=(3 * BOUND,), ps=table(tmp_path, ROWS))
    made.between_tests()
    made.ended(made.begun("driver"), None)
    assert {one for one in threading.enumerate() if one.name == launch_log.THREAD} <= before

    launched(made)
    (thread,) = {one for one in threading.enumerate() if one.name == launch_log.THREAD} - before
    made.between_tests()
    assert not thread.is_alive()
    assert of_the_test(made, "look") == [] and made.faults == 0


@pytest.mark.parametrize("broken", ["no ps", "no thread for the stack", "the end"])
def test_a_fault_of_a_look_at_a_test_is_counted_and_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: str
) -> None:
    """208: if it breaks it says so, and that is all — the launch and the end of the test go on."""
    made = Instrument(
        tmp_path / "log",
        test_looks=(0.01, 3 * BOUND),
        ps=str(tmp_path / "no-ps") if broken == "no ps" else table(tmp_path, ROWS),
    )
    thread = made._thread

    def refused(does: Callable[..., None], *given: Any) -> threading.Thread:
        if does == made._sampled:
            raise RuntimeError("can't start new thread")
        return thread(does, *given)

    if broken == "no thread for the stack":
        monkeypatch.setattr(made, "_thread", refused)
    launched(made)
    if broken == "the end":
        until(lambda: of_the_test(made, "stack"))
        monkeypatch.setattr(made, "_joined", lambda thread: 1 / 0)
        made.between_tests()
        assert made.faults == 1
        return
    until(lambda: of_the_test(made, "look") and made.faults)
    made.between_tests()

    (look,) = of_the_test(made, "look")
    assert look.get("fault") == ("FileNotFoundError" if broken == "no ps" else None)
    assert made.faults == 1 and of_the_test(made, "stack") == []


def test_the_suite_says_when_a_test_begins_and_when_it_is_over(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The two hooks of ``tests/conftest.py``, on the instrument :func:`launch_log.configured` put
    in this process; without the variable of the log there is none, and nothing is told."""
    told: list[str] = []
    monkeypatch.setattr(launch_log, "IN_THIS_PROCESS", [])
    monkeypatch.setattr(launch_log, "installed", lambda instrument: None)
    monkeypatch.setattr(suite_log, "begun", lambda nodeid: None)
    monkeypatch.delenv(suite_log.VARIABLE, raising=False)
    launch_log.configured(tmp_path)
    assert launch_log.IN_THIS_PROCESS == []
    monkeypatch.setenv(suite_log.VARIABLE, str(tmp_path))
    launch_log.configured(tmp_path)
    (made,) = launch_log.IN_THIS_PROCESS
    monkeypatch.setattr(made, "between_tests", lambda: told.append("between"))

    next(conftest.pytest_runtest_setup(request.node))
    assert told == ["between"]
    conftest.pytest_runtest_logfinish(RAN_LAST[0], ("", 0, ""))
    assert told == ["between", "between"]


def test_when_a_launch_and_a_test_are_looked_at() -> None:
    """208: a launch at 10 seconds, a test at 60; and each again, before the 180 that end both."""
    assert launch_log.LOOKS == (10.0, 150.0)
    assert launch_log.TEST_LOOKS == (60.0, 150.0)
    made = Instrument(Path("nowhere"))
    assert made._looks == {"launch": launch_log.LOOKS, "test": launch_log.TEST_LOOKS}
