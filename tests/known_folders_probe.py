"""The readings of ``tests/known_folders.py`` **inside the suite** — an instrument, not a defence
(M13.11, answer 308 (3) of the review).

Loaded only where it is named, ``-p tests.known_folders_probe``, in the job of Windows. It reads at
the start of the session of **every** process — the one pytest starts and each worker of xdist,
whose readings travel back in ``workeroutput`` — and at the set-up of each of :data:`RED`, the tests
the giro 48599713444 found red without an explanation, where the reading goes in the report of the
test: what that process saw just before the test ran. Everything is written in the summary at the
end. **It never fails a test nor the session**: a reading that raises is written as such.
"""

from __future__ import annotations

import os
from typing import Any

import pytest

from tests.known_folders import readings

RED = frozenset(
    {
        "tests/infrastructure/machine/test_chrome.py::"
        "test_the_runner_s_chrome_is_found_by_the_system_and_its_version_read",
        "tests/infrastructure/machine/test_the_browser_of_a_windows_node.py::"
        "test_the_installed_chrome_reads_a_page_in_its_job_with_every_renderer_sandboxed",
        "tests/infrastructure/machine/test_the_browser_of_a_windows_node.py::"
        "test_a_kill_of_the_installed_chrome_leaves_nothing_and_names_the_members",
        "tests/infrastructure/machine/test_profile_folder_windows.py::"
        "test_the_data_folder_of_chrome_is_below_the_local_data_of_the_user",
        "tests/scripts/test_misura_m13_11_windows.py::test_the_named_pipe_of_the_script_is_read",
    }
)
"""The tests read at their set-up: the four of ``SHGetKnownFolderPath``, and the named pipe."""
KEY = "known_folders"
_SAID: list[str] = []


def _read(where: str) -> list[str]:
    try:
        return readings(where)
    except Exception as error:  # noqa: BLE001 — an instrument says what it could not read
        return [f"{where} the reading raised {type(error).__name__}: {error}"]


def _who(config: pytest.Config) -> str:
    worker = getattr(config, "workerinput", {}).get("workerid", "main")
    return f"[{worker} pid={os.getpid()}]"


def pytest_sessionstart(session: pytest.Session) -> None:
    _SAID.extend(_read(f"{_who(session.config)} session start"))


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
        lines = _read(f"{_who(item.config)} set-up of {item.name}")
        _SAID.extend(lines)
        item.add_report_section("setup", "known folders", "\n".join(lines))


def pytest_terminal_summary(terminalreporter: Any) -> None:
    if not _SAID:
        return
    terminalreporter.section("known folders (the instrument of answer 308)")
    for line in _SAID:
        terminalreporter.write_line(line)
