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
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from playwright.async_api import BrowserType, async_playwright
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api._context_manager import PlaywrightContextManager

from tests import launch_log, suite_log
from tests.launch_log import Instrument, Process, clean, place, stack, story, tree

REPO = Path(__file__).resolve().parent.parent
CASES = "tests/launch_log_cases.py"
PRIVATE = {"mario": "<user>", "il-mac-di-mario.local": "<host>"}
BOUND = 60.0
"""How long a test waits for what it has made happen: a bound for a red, never a measure."""

LOOKS = (0.1, 0.4, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0)
NO_SAMPLE = "/nonexistent/sample"
"""The stack is asked of a program of the test's or of none: not of the one this machine has."""
SILENT = "exec sleep 120"
ENDS = "echo the program ends >&2; exit 7"


def program(folder: Path, name: str, body: str, *, first: str = "") -> Path:
    """A program that does ``first``, says it was born — a file beside it — and then does
    ``body``."""
    made = folder / name
    made.write_text(f"#!/bin/sh\n{first}\necho $$ > '{made}.born'\n{body}\n")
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


def started_once(made: Path) -> Path:
    """A program that was started, and killed, before: under load the first start of a new file took
    seconds on the Mac of 2026-12-04 — more than the time a test gives its ``ps``."""
    running = subprocess.Popen([str(made)], stdout=subprocess.DEVNULL)
    born(made)
    running.kill()
    running.wait()
    Path(f"{made}.born").unlink()
    return made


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


def ps_before(folder: Path) -> tuple[str, Callable[[], None]]:
    """A ``ps`` whose first answer is the table as it was when the test said so — before the launch
    is asked —, and every other the real one: **the first look is before the birth**."""
    table, told = folder / "table", folder / "told"
    made = program(
        folder,
        "ps-before",
        f"if [ -e '{told}' ]; then exec /bin/ps \"$@\"; fi\n: > '{told}'\ncat '{table}'",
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
        ps, now = ps_before(folder)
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
        self._undone.append(launch_log.installed(made))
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
        return [one for one in self.lines("launch", "look") if one["at"] != "error"]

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
def log(tmp_path: Path) -> Iterator[Log]:
    made = Log(tmp_path)
    yield made
    made.off()


# ----------------------------------------------------------------------------------------
# A launch that does not arrive
# ----------------------------------------------------------------------------------------


async def test_a_launch_that_never_answers_says_where_it_had_got_to(
    tmp_path: Path, log: Log
) -> None:
    silent = program(tmp_path, "silent", SILENT)
    log.on()
    (tmp_path / "profile").mkdir()

    async with async_playwright() as playwright:
        with pytest.raises(PlaywrightTimeout):
            await playwright.chromium.launch_persistent_context(
                str(tmp_path / "profile"), executable_path=silent, timeout=8000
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
    assert 8.0 <= last["seconds"] < 8.0 + BOUND
    assert last["story"][0] == ("BrowserType.launch_persistent_context: Timeout 8000ms exceeded.")
    assert re.fullmatch(r"<launching> silent \(\d+ arguments\)", last["story"][2])
    (pid,) = (int(one) for one in re.findall(r"<launched> pid=(\d+)", "\n".join(last["story"])))
    looked = log.looks()
    assert looked and all(-0.1 <= one["after"] - one["at"] < BOUND for one in looked)
    seen = [one for look in looked for one in look.get("processes", ()) if one["pid"] == pid]
    assert seen and (seen[-1]["parent"], seen[-1]["group"]) == (first["driver"], pid)
    assert all(one["ours"] for one in seen)
    assert "no sample on this system" in log.stacks()
    assert any(isinstance(look.get("profile"), list) for look in looked), "a temporary one"
    assert place([*driver, *launch]) == "born, and still at its start"
    assert all(isinstance(one["spent"], float) for one in (*driver, *launch))


async def test_what_the_program_said_is_in_the_story_filtered(tmp_path: Path, log: Log) -> None:
    speaks = program(
        tmp_path,
        "speaks",
        "echo '[1:2:1203/101112.345:ERROR:main.cc(1)] cannot open /Users/mario/secret' >&2\n"
        "echo 'the flag --token=abc of mario on il-mac-di-mario.local' >&2\n"
        f"while [ ! -e '{tmp_path}/go' ]; do sleep 0.05; done; exit 7",
    )
    log.on(private=PRIVATE)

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
async def test_each_look_has_its_stack_after_it(tmp_path: Path, log: Log, order: str) -> None:
    """The line of the stack is another, of the same look, and comes after it: awaited as what it
    is, whichever comes first, the first look or the birth."""
    silent = program(tmp_path, "silent", SILENT)
    asked = ordered(log, tmp_path, Path(f"{silent}.born"), order)
    async with async_playwright() as playwright:
        asked()
        async with following(playwright.chromium.launch(executable_path=silent, timeout=0)):
            pid = await born_at_last(silent)
            await soon(lambda: pid in log.seen())
            at = next(
                look["at"]
                for look in log.looks()
                if pid in {one["pid"] for one in look.get("processes", ())}
            )
            await soon(lambda: at in [one["at"] for one in log.lines("launch", "stack")])

            written = [(one["event"], one["at"]) for one in log.lines("launch")[1:]]
            assert written.index(("stack", at)) == written.index(("look", at)) + 1
            stacks = {one["at"]: one["stack"] for one in log.lines("launch", "stack")}
            assert stacks[at] == "no sample on this system"
            if order == ORDERS[0]:
                assert stacks[LOOKS[0]] == "no browser among the children of the driver"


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


async def test_the_look_at_the_error_sees_what_outlives_the_close(tmp_path: Path, log: Log) -> None:
    """Decision 23 (b): one ``ps``, when the error comes back and before it is let through.
    Playwright kills the group of a browser that ends; a child of it that left the group and was in
    the tree while the launch was still is the system's now, and is still said. **Narrow**: with
    the wide look on, the looks before it saw another driver and this one does not."""
    left, go, counted = tmp_path / "left", tmp_path / "go", tmp_path / "counted"
    leaves = program(
        tmp_path,
        "leaves",
        f"'{sys.executable}' -c 'import os, time; os.setsid(); "
        f'open("{left}", "w").write(str(os.getpid())); time.sleep(120)\''
        " </dev/null >/dev/null 2>&1 3>&- 4>&- &\n"
        f"while [ ! -e '{go}' ]; do sleep 0.05; done\n"
        "exit 7",
    )
    counting = program(tmp_path, "counting", f"echo one >> '{counted}'\nexec /bin/ps \"$@\"")
    try:
        async with async_playwright() as other, async_playwright() as playwright:
            theirs = other._impl_obj._connection._transport._proc.pid  # type: ignore[attr-defined]
            log.on(ps=str(counting), wide=True)
            async with following(playwright.chromium.launch(executable_path=leaves)) as launching:
                await soon(lambda: left.exists() and left.read_text() != "")
                pid = int(left.read_text())
                # Seen as what it is now: by a look that began after it said its pid — beyond the
                # one in flight, which may have seen it before it was that program.
                before = len(log.looks())
                await soon(
                    lambda: any(
                        pid in {one["pid"] for one in look.get("processes", ())}
                        for look in log.looks()[before + 1 :]
                    )
                )
                go.touch()
                with pytest.raises(PlaywrightError, match="has been closed"):
                    await asyncio.wait_for(launching, BOUND)
    finally:
        if left.exists() and left.read_text():
            os.kill(int(left.read_text()), 9)

    written = log.lines("launch")
    assert [one["event"] for one in written[-2:]] == ["look", "end"], "no stack at the error"
    last = written[-2]
    assert last["at"] == "error" and [one.get("at") for one in written[:-2]].count("error") == 0
    (found,) = [one for one in last["processes"] if one["pid"] == pid]
    assert found["ours"] and found["parent"] != born(leaves)
    assert theirs in log.seen() and theirs not in {one["pid"] for one in last["processes"]}
    assert {"profile", "load"} & set(last) == set()
    assert isinstance(last["took"], float) and isinstance(last["after"], float)
    looked = len([one for one in written if one["event"] == "look"])
    assert counted.read_text().split() == ["one"] * looked, "one ps a look, and nothing else"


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
        log.on(wide=wide)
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
    for number in range(launch_log.ENTRIES):
        (tmp_path / "profile" / f"z{number}").touch()
    log.on()

    asked = tmp_path / "profile"
    async with async_playwright() as playwright:
        launch = playwright.chromium.launch_persistent_context(asked, executable_path=silent)
        async with following(launch):
            await soon(log.profiles)

    entries = log.profiles()[0]
    assert {"Default", "lock", "A" * 80 + "…"} <= {name for name, _ in entries}
    assert len(entries) == launch_log.ENTRIES
    assert all(isinstance(age, float) for _, age in entries)
    assert "Cookies" not in json.dumps(log.lines()) and "nowhere" not in json.dumps(log.lines())


async def test_the_thread_is_stopped_and_collected_before_the_call_comes_back(
    tmp_path: Path, log: Log
) -> None:
    """Even with a ``sample`` in flight: nothing the instrument started outlives the launch — not
    one of those it started, whichever was in flight at the end."""
    silent = program(tmp_path, "silent", SILENT)
    every = tmp_path / "every"
    sampling = in_python(
        tmp_path,
        "sampling",
        f"open('{every}', 'a').write(f'{{os.getpid()}}\\n')\nborn()\ntime.sleep(120)\n",
    )
    log.on(sample=str(sampling))

    async with async_playwright() as playwright:
        async with following(playwright.chromium.launch(executable_path=silent)) as launching:
            await soon(lambda: Path(f"{sampling}.born").exists())
        assert launching.cancelled()
        assert not [pid for pid in map(int, every.read_text().split()) if alive(pid)]
        assert launch_log.THREAD not in {one.name for one in threading.enumerate()}

    assert [one["event"] for one in log.lines("launch")][-1] == "end"


CUT = "sample was cut"
DEAF = "signal.signal(signal.SIGINT, signal.SIG_IGN)\nborn()\ntime.sleep(120)\n"


def in_flight(made: Instrument, program: Path) -> launch_log.Call:
    """A launch whose thread is waiting for what ``program`` says, with all the time it wants."""
    call = launch_log.Call("launch", 1, {})
    call.watch = threading.Thread(
        target=made._output, args=(call, [str(program)], 600.0), daemon=True
    )
    call.watch.start()
    born(program)
    until(lambda: call.running is not None)
    return call


def test_a_sample_in_flight_is_interrupted_before_it_is_killed(tmp_path: Path) -> None:
    """It ends its work on the process it looks at."""
    interrupted = tmp_path / "interrupted"
    sampling = in_python(
        tmp_path,
        "sampling",
        f"""
        def said(*_):
            open("{interrupted}", "w").close()
            sys.exit(0)
        signal.signal(signal.SIGINT, said)
        born()
        time.sleep(120)
        """,
    )
    made = Instrument(tmp_path / "log", sample=str(sampling))
    call = in_flight(made, sampling)
    made._collected(call)

    assert interrupted.exists() and not alive(born(sampling)) and made.faults == 0
    assert call.watch is not None and not call.watch.is_alive()


def test_a_sample_that_will_not_be_interrupted_is_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When the launch ends, and when its time does."""
    monkeypatch.setattr(launch_log, "INTERRUPTED_SECONDS", 2.0)
    deaf = in_python(tmp_path, "deaf", DEAF)
    made = Instrument(tmp_path / "log", sample=str(deaf))
    call = in_flight(made, deaf)
    made._collected(call)
    first = born(deaf)
    Path(f"{deaf}.born").unlink()

    assert not alive(first) and call.watch is not None and not call.watch.is_alive()

    running = subprocess.Popen([str(deaf)], stdout=subprocess.PIPE)
    second = born(deaf)
    made._cut(running)

    assert not alive(second)


async def test_a_stack_that_does_not_come_is_cut_before_the_next_look(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``sample`` took 14 s on Chrome for Testing, on the Mac of 2026-12-04, most of them for the
    symbols: the look has its own line by then, and what cuts the stack is the next look — here
    nothing else could, its own time is longer than the test."""
    monkeypatch.setattr(launch_log, "SAMPLE_SECONDS", 10 * BOUND)
    silent = program(tmp_path, "silent", SILENT)
    sampling = program(tmp_path, "sampling", "exec sleep 120")
    log.on(sample=str(sampling))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)),
    ):
        await soon(lambda: CUT in log.stacks())
        at = log.lines("launch", "stack")[log.stacks().index(CUT)]["at"]
        await soon(lambda: log.looks()[-1]["at"] > at)

    written = [(one["event"], one["at"]) for one in log.lines("launch") if "at" in one]
    where = written.index(("stack", at))
    assert written[where - 1] == ("look", at), "the look is written before its stack is asked"
    assert written[where + 1][0] == "look" and written[where + 1][1] == LOOKS[LOOKS.index(at) + 1]


async def test_the_main_process_of_the_browser_is_the_one_sampled(tmp_path: Path, log: Log) -> None:
    silent = program(tmp_path, "silent", SILENT)
    sampling = program(
        tmp_path,
        "sampling",
        f"echo \"$@\" >> '{tmp_path}/asked'\n"
        "echo 'Call graph:'\n"
        "echo '    873 Thread_1   DispatchQueue_1: com.apple.main-thread  (serial)'\n"
        "echo '      873 ???  (in sleep)  load address 0x10224c000 + 0x740  [0x10224c740]'\n"
        "echo 'Total number in stack'\n"
        "echo 'Binary Images: /bin/sleep'",
    )
    log.on(sample=str(sampling))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)),
    ):
        await soon(lambda: any(isinstance(one, list) for one in log.stacks()))
        pid = born(silent)

    (sampled, *_) = [one for one in log.stacks() if isinstance(one, list)]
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
    ends = program(tmp_path, "ends", ENDS)
    silent = program(tmp_path, "silent", SILENT)
    given: dict[str, Any] = {
        "folder": {"folder": tmp_path / "file" / "log"},
        "ps": {"ps": str(tmp_path / "no-ps")},
        "ps that fails": {"ps": str(program(tmp_path, "ps", "exit 1"))},
        "sample": {"sample": str(program(tmp_path, "sample", "exit 1"))},
        "no sample": {"sample": str(tmp_path / "no-sample")},
    }[broken]
    (tmp_path / "file").touch()
    made = log.on(**given)

    async with async_playwright() as playwright:
        with pytest.raises(PlaywrightError, match="has been closed"):
            await playwright.chromium.launch(executable_path=ends)
        async with following(playwright.chromium.launch(executable_path=silent)) as launching:
            await born_at_last(silent)
            if broken == "folder":
                # A line that cannot be written stops nothing that comes after it: the looks of
                # this launch go on, and each is a fault more.
                before = made.faults
                await soon(lambda: made.faults >= before + 2)
            else:
                number = log.number()
                await soon(lambda: sum(one["n"] == number for one in log.looks()) > 3)
            if broken == "sample":
                await soon(lambda: "sample said nothing" in log.stacks(number))
        assert launching.cancelled()

    assert (made.faults > 0) is (broken in {"folder", "ps", "ps that fails"})
    if broken == "folder":
        assert not list(tmp_path.rglob("*.jsonl"))
    if broken in {"ps", "ps that fails"}:
        said = {one["fault"] for one in log.lines(event="look")}
        assert said == {"FileNotFoundError" if broken == "ps" else "LookupError"}
        assert not any("processes" in one for one in log.lines(event="look"))


async def test_a_ps_is_left_to_end_when_the_launch_ends(tmp_path: Path, log: Log) -> None:
    """A look cut short would say that nobody was there. The ``ps`` ends when the launch is over,
    and not a moment before: told so by the test, where the instrument says it."""
    silent = program(tmp_path, "silent", SILENT)
    over = tmp_path / "over"
    slow = in_python(
        tmp_path,
        "slow",
        f"born()\nwhile not os.path.exists('{over}'):\n    time.sleep(0.02)\n"
        "os.execv('/bin/ps', ['ps', *sys.argv[1:]])\n",
    )
    made = log.on(looks=(0.1,), ps=str(slow))
    collected = made._collected

    def told(call: launch_log.Call) -> None:
        if call.kind == "launch":
            call.over.set()
            over.touch()
        collected(call)

    made._collected = told  # type: ignore[method-assign]
    async with async_playwright() as playwright:
        async with following(playwright.chromium.launch(executable_path=silent)) as launching:
            await soon(lambda: Path(f"{slow}.born").exists())
        assert launching.cancelled()

    (looked,) = log.looks()
    assert "processes" in looked and "fault" not in looked
    assert log.stacks() == [], "and no stack is asked of a launch that is over"


async def test_a_look_cut_short_never_says_that_nobody_was_there(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``ps`` still in flight when the launch ends is waited for, and killed: what it had said by
    then is a part of the table, and a part is not a table."""
    monkeypatch.setattr(launch_log, "INTERRUPTED_SECONDS", 1.0)
    silent = program(tmp_path, "silent", SILENT)
    half = in_python(
        tmp_path,
        "half",
        "print('    1     0     1 Ss   03-09:47:28  20:27.74 /sbin/launchd', flush=True)\n"
        "born()\ntime.sleep(120)\n",
    )
    made = log.on(looks=(0.1,), ps=str(half))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)) as launching,
    ):
        await soon(lambda: Path(f"{half}.born").exists())
    assert launching.cancelled()

    (looked,) = log.looks()
    assert looked["fault"] == "LookupError" and "processes" not in looked
    assert made.faults == 1 and log.stacks() == [] and not alive(born(half))


@pytest.mark.parametrize("deaf", [False, True], ids=["interrupted", "killed"])
async def test_a_ps_that_never_ends_is_cut_and_the_error_is_let_through(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch, deaf: bool
) -> None:
    """In its time, also if it will not be interrupted: nothing of the instrument is running when
    the call comes back, and the time is counted once."""
    monkeypatch.setattr(launch_log, "ERROR_SECONDS", 3.0)
    monkeypatch.setattr(launch_log, "INTERRUPTED_SECONDS", 1.0)
    ends = program(tmp_path, "ends", ENDS)
    hung = started_once(program(tmp_path, "hung", SILENT, first="trap '' INT" if deaf else ""))
    made = log.on(looks=(), ps=str(hung))

    async with async_playwright() as playwright:
        with pytest.raises(PlaywrightError, match="has been closed"):
            await asyncio.wait_for(playwright.chromium.launch(executable_path=ends), BOUND)
        assert launch_log.THREAD not in {one.name for one in threading.enumerate()}

    *_, look, end = log.lines("launch")
    assert (look["at"], look["fault"], end["event"]) == ("error", "LookupError", "end")
    assert look["took"] >= 3.0 and end["spent"] < 2 * look["took"]
    assert made.faults == 1 and not alive(born(hung))


async def test_a_ps_that_never_ends_is_cut_at_a_look_too(
    tmp_path: Path, log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In the look's own time: the error's is beyond the bound, and a look cut in that one would
    never come while the test waits for it."""
    monkeypatch.setattr(launch_log, "PS_SECONDS", 0.2)
    monkeypatch.setattr(launch_log, "ERROR_SECONDS", 2 * BOUND)
    silent = program(tmp_path, "silent", SILENT)
    log.on(looks=(0.1,), ps=str(program(tmp_path, "hung", "exec sleep 120")))

    async with (
        async_playwright() as playwright,
        following(playwright.chromium.launch(executable_path=silent)),
    ):
        await soon(log.looks)

    assert [one["fault"] for one in log.looks()] == ["LookupError"]


def test_a_sample_born_as_the_launch_ended_looks_at_nothing(tmp_path: Path) -> None:
    sampling = program(tmp_path, "sampling", "sleep 3; echo said")
    made = Instrument(tmp_path / "log", sample=str(sampling))
    call = launch_log.Call("launch", 1, {})
    call.over.set()

    assert made._output(call, [str(sampling)], BOUND) is None
    launch = launch_log.Call("launch", 2, {}, driver=10)
    launch.over.set()
    assert made._stack(launch, [process(11, 10, 11)], BOUND) == CUT, "it did not say nothing"
    assert made._output(call, ["/bin/echo", "a ps is not cut"], BOUND) == "a ps is not cut\n"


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
    assert made.faults == 2 and log.lines()[-1]["outcome"] == "failed"
    assert any("the program ends" in line for line in log.lines()[-1]["story"])


def test_a_look_at_nobody_s_tree_is_a_fault_and_not_a_look_that_saw_nobody(log: Log) -> None:
    made = log.on()
    made._looked(launch_log.Call("launch", 1, {}, driver=os.getpid()), 60.0)
    made._looked(launch_log.Call("launch", 2, {}), 60.0)

    somebody, nobody = log.looks()
    assert os.getpid() in {one["pid"] for one in somebody["processes"]}, "the table was read"
    assert nobody["fault"] == "LookupError" and "processes" not in nobody
    assert launch_log._pid_of(object()) is None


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
    of_the_launches = [one for one in written if one.get("at", "error") == "error"]
    assert of_the_suite and all("id" in one and "kind" not in one for one in of_the_suite)
    assert [(one["kind"], one["event"]) for one in of_the_launches] == [
        ("driver", "begin"),
        ("driver", "end"),
        ("driver", "begin"),
        ("driver", "end"),
        ("launch", "begin"),
        ("launch", "look"),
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
    first, *between, last = log.lines()
    assert (first["event"], last["event"]) == ("begin", "end")
    looked = isinstance(raised, Exception) and of is BrowserType
    assert [one["event"] for one in between] == ["look"] * looked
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


def test_the_story_keeps_the_name_of_the_program_and_how_many_arguments() -> None:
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
        "<launching> Google Chrome for Testing (3 arguments)",
        "<launched> pid=12",
        "[pid=12][err] a line",
    ]


def test_a_long_story_is_cut_in_its_middle_and_a_long_line_at_its_end() -> None:
    told = story("\n".join(f"line {number}" for number in range(500)), PRIVATE)

    assert len(told) == launch_log.LINES + 1
    assert told[0] == "line 0" and told[-1] == "line 499"
    assert told[launch_log.LINES // 2] == f"… {500 - launch_log.LINES} lines left out"
    (cut,) = story("x" * 1000, PRIVATE)
    assert cut == "x" * launch_log.WIDTH + "…"


def process(pid: int, parent: int, group: int, name: str = "x", state: str = "S") -> Process:
    return Process(pid, parent, group, state, "00:01", "0:00.01", name)


def test_the_tree_of_a_driver_is_its_descendants_and_the_groups_of_its_browsers() -> None:
    known = [
        process(1, 0, 1, "launchd"),
        process(10, 5, 5, "node"),
        process(11, 10, 11, "browser"),
        process(12, 11, 11, "renderer"),
        process(13, 1, 11, "an orphan of the browser"),
        process(14, 12, 14, "deep"),
        process(20, 5, 5, "another driver"),
        process(21, 20, 21, "another browser"),
        process(30, 1, 30, "born before"),
    ]
    groups: set[int] = set()
    seen: dict[int, launch_log.Birth] = {}
    # ``ps`` asked and answered at these instants; 14 is a second old at the first.
    first, then = (1000.0, 1000.2), (1007.6, 1007.7)

    def on_14(age: str, name: str = "deep") -> list[Process]:
        return [process(10, 5, 5, "node"), replace(process(14, 1, 14, name), age=age)]

    assert tree(known, 10, groups, seen, *first) == {10, 11, 12, 13, 14} and groups == {11}
    assert set(seen) == {10, 11, 12, 13, 14}
    assert tree(known, None, set(), {}, *first) == set()
    assert tree(known, 10, {30}, {}, *first) == {10, 11, 12, 13, 14, 30}
    later = [process(10, 5, 5, "node"), process(12, 1, 11)]
    assert tree(later, 10, {11}, {}, *then) == {10, 12}, "the group of a browser that died"
    # The same process, eight seconds old now: seen before its exec, and nobody's.
    assert tree(on_14("00:08", "its exec"), 10, set(), dict(seen), *then) == {10, 14}
    # Another on the same pid, born after it, older than 14 was then, or younger: not 14.
    assert tree(on_14("00:05"), 10, set(), dict(seen), *then) == {10}, "older, and not it"
    assert tree(on_14("00:00"), 10, set(), dict(seen), *then) == {10}, "younger, and not it"
    # The grain's case, by name: born within a second of 14 and the time of the two ``ps``.
    assert tree(on_14("00:07"), 10, set(), dict(seen), *then) == {10, 14}, "the grain's case"


@pytest.mark.parametrize(
    ("age", "expected"),
    [("00:07", 7), ("02:03", 123), ("01:02:03", 3723), ("3-01:02:03", 262_923)],
)
def test_the_age_of_a_process_is_read_in_seconds(age: str, expected: int) -> None:
    assert launch_log.seconds(age) == expected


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
    assert stack(deep, PRIVATE) == [f"{one} f{one} (in lib)" for one in range(launch_log.STACK)]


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
BORN = [*BEFORE, "Call log:", "<launching> chrome (9 arguments)", "<launched> pid=11"]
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


def test_the_driver_a_stranger_and_the_look_at_the_error_decide_nothing() -> None:
    """A stopped driver is not a stopped browser; a process that is not of this launch is nobody's;
    what is left once Playwright has closed is not what was there while it waited; a launch nobody
    looked at is not told, and a look that saw no table is not a look that saw nobody."""
    alone = launch_lines([], [], told=BORN)
    alone[3]["processes"] = [
        {"pid": DRIVER, "parent": 5, "state": "T", "ours": True},
        {"pid": 40, "parent": DRIVER, "state": "T", "ours": False},
    ]
    late = [*launch_lines([], [], told=BORN)]
    late.append(
        {
            "kind": "launch",
            "event": "look",
            "at": "error",
            "processes": [{"pid": 11, "parent": DRIVER, "state": "T", "ours": True}],
        }
    )

    blind = launch_lines(told=BORN)
    blind.append({"kind": "launch", "event": "look", "at": 60.0, "fault": "LookupError"})

    assert place(alone) == place(late) == launch_log.PLACES[4]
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


def table(folder: Path, rows: str) -> str:
    """A ``ps`` of the test's that says ``rows`` and ends."""
    return str(program(folder, "ps-table", f"printf '{rows}'"))


def lines_of(made: Instrument) -> list[dict[str, Any]]:
    if not made.file.exists():
        return []
    return [json.loads(one) for one in made.file.read_text().splitlines()]


def watching(made: Instrument, call: launch_log.Call) -> threading.Thread:
    """The thread of a launch of the test's, started as the instrument starts its own."""
    call.watch = threading.Thread(target=made._watched, args=(call,), daemon=True)
    call.watch.start()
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


@pytest.mark.parametrize("named", ["no driver", "no browser", "the browser"])
def test_only_a_first_look_that_named_the_browser_asks_its_stack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, named: str
) -> None:
    """Answer 49 (d): once, after the first look, and only if that look named the main process of
    the browser among the descendants of the driver; the second look never asks."""
    monkeypatch.setattr(launch_log, "MARGIN", 0.5, raising=False)
    rows = ROWS.splitlines(keepends=True)[0] if named == "no browser" else ROWS
    asked = tmp_path / "asked"
    sampling = program(tmp_path, "sampling", f"echo \"$@\" >> '{asked}'")
    made = Instrument(
        tmp_path / "log", looks=(0.01, 2.0), ps=table(tmp_path, rows), sample=str(sampling)
    )
    made._watched(launch_log.Call("launch", 1, {}, driver=None if named == "no driver" else 10))

    stacks = [("stack", 0.01)] if named == "the browser" else []
    assert [(one["event"], one["at"]) for one in lines_of(made)] == [
        ("look", 0.01),
        *stacks,
        ("look", 2.0),
    ]
    sampled = asked.read_text().split()[:2] if asked.exists() else None
    assert sampled == (["11", "1"] if named == "the browser" else None)


def test_a_sample_in_flight_when_the_launch_ends_is_killed_by_its_thread_and_said_nothing(
    tmp_path: Path,
) -> None:
    """Answers 49 (c) and 50: the call signals and waits; the thread kills its child and comes
    back. A ``sample`` that would have said its stack once interrupted — as the one of the Mac
    does — is killed, and has said nothing."""
    sampling = in_python(
        tmp_path,
        "sampling",
        """
        def said(*_):
            print("Call graph:\\n    1 Thread_1", flush=True)
            sys.exit(0)
        signal.signal(signal.SIGINT, said)
        born()
        time.sleep(120)
        """,
    )
    made = Instrument(
        tmp_path / "log", looks=(0.01, BOUND), ps=table(tmp_path, ROWS), sample=str(sampling)
    )
    call = launch_log.Call("launch", 1, {}, driver=10)
    thread = watching(made, call)
    pid = born(sampling)
    try:
        made._collected(call)
        thread.join(BOUND)
    finally:
        call.over.set()

    assert not thread.is_alive() and not alive(pid)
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
