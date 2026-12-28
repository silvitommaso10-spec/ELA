"""What holds for every test of ELA, whatever it is testing.

**The HTTP transports of ``httpx`` and ``httpx2`` are unusable for every test and every fixture of
any scope.** The provider tests replace the SDK client with a double, and this makes that a
property of the suite rather than a habit of one package: a test that reached the real API with one
of those two clients — by forgetting a double, by picking up a key from the machine it runs on —
fails loudly instead of spending money quietly (§57, §58). ``httpx2`` is what the vendor SDK calls
with, ``httpx`` is what the API tests drive the app with (M8.1); ``ASGITransport`` is a different
class and stays usable — it speaks to the application in this process and opens no socket at all.
**Since M13.17b** the refusal is installed once per process, in ``pytest_configure``, and not by a
fixture of a function, which a fixture of a module or of the session ran before.

**A test reaches only the listeners of its own process** (M7.1b, ADR 0078), with any client and
in any thread: the loopback that is not one of them is a closed port — ``ConnectionRefusedError``,
with the address and M7.1b —, any other address the refusal of M7.1, and a name that is not of this
machine is never resolved (``tests/script_fences.py``, ``judge_a_test``). Until M7.1b this paragraph
said that a test without a script that opened a socket with another client than ``httpx`` was
stopped by nothing (answer 34 of M13.17b).

**What the fence does not see, by name**, so that nobody reads «no test opens a socket»: the
loopback toward a listener of the test stays open; the connections of the **child processes** — the
browsers, the driver of Playwright, ``ela serve``, ``claude`` —; the **other doors of the resolver**
(``gethostbyname``, ``gethostbyaddr`` and their family — today only ``getfqdn`` passes there, on a
literal of the loopback, from ``HTTPServer``); a **datagram** sent without ``connect``; a client
that used ``_socket.socket`` instead of ``socket.socket``, or an extension in C; a socket of the
**Unix domain**, which is no connection to the network.

**And the fences of the scripts and of the environment** (M13.17b, ``tests/script_fences.py``): a
script of ``scripts/`` launches nothing, connects to nothing and resolves no name of the world in a
test that did not replace it; no test reads the ``.env`` or the ``ELA_`` variables of whoever runs
the suite, and every process works in a folder and with a home of the test's.

**No test opens a window on the screen of whoever runs the suite** (M15.4, same file): the program
of the Mac that opens one may not start, for a test that builds an ELA and walks its routes too, and
what it asked is told that nothing was shown.

**And before all of it, the session of the suite** (M9.5b, ADR 0076): on a Mac the suite does not
start in the session of ``launchd``, where a child it stops makes the kernel hang up its whole
process group — on the runner of the CI, the runner too. ``tests/own_session.py`` launches it in a
session of its own, and the sentence of the refusal names how.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Iterator
from typing import Any

import pytest

from tests import launch_log, machines, own_session, profile_browser, script_fences, suite_log
from tests.browser_leftovers import RAN_LAST

NO_NETWORK = script_fences.NO_NETWORK


@pytest.fixture(name=profile_browser.TAKEN)
def _the_browser_of_the_profile(request: pytest.FixtureRequest) -> Iterator[None]:
    """**Where a test takes the browser of the profile** (decision 27 of the review after the red CI
    of ``56c672c``): the folder of a test's profile asks for this fixture, the collection marks
    every test whose fixtures reach it with the skip of the systems the product does not have that
    browser on, and the browser is built only while it is taken (``tests/profile_browser.py``).

    **And a test that took it, passed, and never built that browser is an error** — the guard of
    the other way round, and why it exists (decision 33): the first form of the skip marked every
    test that took the *folder* of a profile, and three tests of the empty browser stopped running
    on Linux with every run green. Found on 2026-11-10 by comparing the skipped tests of two runs
    line by line; the commit that shows it red is ``efac3a7``. With the guard, who is skipped
    elsewhere is exactly who builds that browser here.

    **It speaks only of a test that passed** (decision 34): the report of the test's own phase is
    on the test (the hook below), and one that fell before it built the browser keeps its one
    failure, its own."""
    yield from profile_browser.taken(lambda: profile_browser.passed(request.node))


@pytest.fixture
def script_may(request: pytest.FixtureRequest) -> Iterator[script_fences.Named]:
    """**What a test lets a script of ``scripts/`` do, exactly and with its reason** (M13.17b,
    decision 6 and answer 36): ``launch(*argv, why=...)``, ``run(line, why=...)``,
    ``connect(host, port, why=...)``. It holds from this fixture's set-up to its closing, which
    pytest runs before the closing of a fixture of a module — and a fixture of a module cannot ask
    for it: a fixture of a wider scope never gets an exemption. **An entry the test never used
    fails it**, at this closing and only for a test that passed — like the browser of the
    profile, above: one that fell keeps its one failure."""
    yield from script_fences.named_for_a_test(lambda: profile_browser.passed(request.node))


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Every report pytest makes of a test is put on the test, as it is made: the standard hook
    for a fixture that has to know how its test went (decision 34) — the guard of the browser of
    the profile reads the one of the test's own phase at its closing, and so does ``script_may``."""
    report = yield
    profile_browser.reported(item, report)
    return report


def the_session_of_the_suite(config: object, kernel: str, session_of: Callable[[int], int]) -> None:
    """**The suite does not start, on a Mac, in the session of ``launchd``** (M9.5b, ADR 0076):
    it stops children of its own with ``SIGSTOP``, and there the kernel answers the exit of a
    process ``launchd`` adopted with ``SIGHUP`` to the whole group — on the runner of the CI, to
    the runner too. Asked in the main process only, before the collection: a worker of xdist
    (``workerinput``) was started by a main process that was asked already. The rule and its
    sentences are the launcher's (``tests/own_session.py``), which the sentence names."""
    if hasattr(config, "workerinput"):
        return
    said = own_session.refusal(kernel, session_of)
    if said is not None:
        raise pytest.UsageError(said)


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    """**The session of the suite first** (M9.5b): on a Mac, in the session of ``launchd``, the
    suite does not start. Then the mark of the one place (``tests/machines.py``), who this process
    is for the log of the suite (``tests/suite_log.py``), and **the fences of M13.17b**
    (``tests/script_fences.py``): once per process, before any fixture of any scope is set up.
    Last among the plugins' own ``pytest_configure``: the folder of pytest's temporary files is
    made by its own. After the fences, the log of the launches (``tests/launch_log.py``, M9.9): off
    unless the log of the suite is on."""
    the_session_of_the_suite(config, machines.here().kernel, machines.session_of)
    suite_log.configured(config)
    config.addinivalue_line(
        "markers",
        f"{machines.MARK}(*conditions, why=''): what of the machine a test needs — "
        "tests/machines.py, and nowhere else",
    )
    factory: Any = config._tmp_path_factory  # type: ignore[attr-defined]
    script_fences.install(factory.getbasetemp())
    launch_log.configured(factory.getbasetemp())


def pytest_collection_finish(session: pytest.Session) -> None:
    """The folder of work of this process becomes a folder of the test's (M13.17b, answer 56): after
    the collection, which reads the paths of the command line against the folder pytest started
    from, and before any fixture."""
    script_fences.work_in_the_test_s_folder()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """The mark of a test that takes the browser of the profile, put where it takes it and never
    written in the test: three tests of M13.9b forgot to copy it, and ubuntu was red."""
    profile_browser.marked(items)


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """The log of the suite (``tests/suite_log.py``, M9.5): off unless ``SUITE_LOG`` is set — the
    two jobs of ``make check`` set it, a run on this Mac does not."""
    suite_log.reported(report)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item: pytest.Item) -> Generator[None, None, None]:
    """**The guard** (M9.5, ``tests/machines.py``): before a test is set up — before the skips are
    read and before its fixtures —, what it needs of the machine decides whether it is skipped,
    red, or let run. A wrapper, so it comes before every other part of the set-up. And before the
    guard, the first line of the test in the log of the suite (``tests/suite_log.py``, answer 63
    (b)): a test that hangs is named by it."""
    suite_log.begun(item.nodeid)
    machines.guard(item)
    return (yield)


def pytest_runtest_logfinish(nodeid: str, location: tuple[str, int | None, str]) -> None:
    """Every test, as it ends, is the one its worker ran last — of any module, and whether or not
    it reached a teardown —: what the fixture of the real browser names a process it finds before
    a test with (decision 86 (a) of the review of M13.10). Before, only the tests that ask for that
    fixture counted, and only once torn down: on ubuntu, on 2026-10-29, eighty-six tests were told
    «no test ran before it on this worker», and it was false every time."""
    RAN_LAST[0] = nodeid
