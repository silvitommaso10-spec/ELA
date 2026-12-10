"""The readings of ``tests/chrome_launches.py`` **inside the suite** — an instrument, not a defence
(M13.11, answer 321 of the review).

Loaded only where it is named, ``-p tests.chrome_launches_probe``, in the job of Windows. At the
start of the session of **every** process — the one pytest starts and each worker of xdist, whose
readings travel back in ``workeroutput`` — the facts of the process; at the set-up of each of
:data:`RED`, the tests the giro 48644119856 found red without an explanation, the facts **and the
four launches**, in the process and under the fence the test runs in, written in the report of the
test. Everything is written in the summary at the end. **It never fails a test nor the session**.
"""

from __future__ import annotations

import os
from typing import Any

import pytest

from tests.chrome_launches import process_facts, readings

RED = frozenset(
    {
        "tests/infrastructure/machine/test_the_browser_of_a_windows_node.py::"
        "test_the_installed_chrome_reads_a_page_in_its_job_with_every_renderer_sandboxed",
        "tests/infrastructure/machine/test_the_browser_of_a_windows_node.py::"
        "test_a_kill_of_the_installed_chrome_leaves_nothing_and_names_the_members",
    }
)
"""The two tests of ``TargetClosedError``."""
KEY = "chrome_launches"
_SAID: list[str] = []


def _read(where: str, *, launches: bool) -> list[str]:
    try:
        return readings(where) if launches else process_facts(where)
    except Exception as error:  # noqa: BLE001 — an instrument says what it could not read
        return [f"{where} the reading raised {type(error).__name__}: {error}"]


def _who(config: pytest.Config) -> str:
    worker = getattr(config, "workerinput", {}).get("workerid", "main")
    return f"[{worker} pid={os.getpid()}]"


def pytest_sessionstart(session: pytest.Session) -> None:
    _SAID.extend(_read(f"{_who(session.config)} session start", launches=False))


def pytest_sessionfinish(session: pytest.Session) -> None:
    output = getattr(session.config, "workeroutput", None)
    if output is not None:
        output[KEY] = "\n".join(_SAID)


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node: Any, error: Any) -> None:
    said = getattr(node, "workeroutput", {}).get(KEY)
    if said:
        _SAID.extend(str(said).splitlines())


def pytest_runtest_setup(item: pytest.Item) -> None:
    if item.nodeid.replace("\\", "/") in RED:
        lines = _read(f"{_who(item.config)} set-up of {item.name}", launches=True)
        _SAID.extend(lines)
        item.add_report_section("setup", "chrome launches", "\n".join(lines))


def pytest_terminal_summary(terminalreporter: Any) -> None:
    if not _SAID:
        return
    terminalreporter.section("the process and the launches of Chrome (the instrument of 321)")
    for line in _SAID:
        terminalreporter.write_line(line)
