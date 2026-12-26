"""**Every launch of a browser names the test that holds its folder** (M13.11, 267 (b); rule 1 of
the review, answer 333).

Rule 77 (``check_every_launch_is_named``) closes the world on the launches of ``src/``: a launch
that is not a row of :data:`~tests.architecture.rules.LAUNCHES` is red, and so is
``ignore_default_args`` anywhere — the option that would take ``--user-data-dir`` away. But a row
says *why* in free text: nothing there held that the folder of a Chrome it starts is still ELA's.
Here **every row is either one that starts no browser, or one that names the test which asserts its
folder** — a test that exists, and that reads ``--user-data-dir`` or the temporary profile of
Playwright. A new launch needs its row there, and its row here.

The folders, launch by launch: the profile of ELA (``launch_persistent_context``, its
``user_data_dir``); the window of the login on a Windows node and on the Mac (``--user-data-dir`` of
ELA's folder, first); the empty browser (``launch``) — **Playwright's temporary profile**, a folder
it makes for the launch in TEMP and takes away at the close (ELA takes it away after a kill), never
the profile of whoever uses the machine; it holds because ELA never passes ``ignore_default_args``;
the browser of the pictures of a project (M14.7), the one browser among what runs in a fence, on a
folder of ELA's for those pictures, which the fence makes the only one it writes in.
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
from pathlib import Path
from typing import Final

from tests.architecture.rules import LAUNCHES

ROOT = Path(__file__).resolve().parents[2]
Launch = tuple[str, str, str]

FOLDER_HELD_BY: Final[Mapping[Launch, str]] = {
    (
        "infrastructure/machine/account.py",
        "AccountChrome._begun",
        "launch_persistent_context",
    ): "tests/infrastructure/machine/test_account_browser.py::"
    "test_a_page_opens_on_the_declared_folder_with_the_sandbox_and_without_the_keychain",
    (
        "infrastructure/machine/account.py",
        "AccountChrome._started_in_a_job",
        "create_subprocess_exec",
    ): "tests/infrastructure/machine/test_account_on_windows.py::"
    "test_the_window_is_started_with_its_line_and_the_environment_it_is_given",
    (
        "infrastructure/machine/account.py",
        "AccountChrome._launched",
        "create_subprocess_exec",
    ): "tests/infrastructure/machine/test_account_window.py::"
    "test_a_window_with_no_address_is_started_with_none_and_one_of_this_machine_with_it",
    (
        "infrastructure/machine/browser.py",
        "PlaywrightBrowser._begun",
        "launch",
    ): "tests/infrastructure/machine/test_browser.py::"
    "test_a_browser_that_does_not_close_is_killed_when_the_grace_is_over",
    (
        "infrastructure/machine/fences/starter.py",
        "FencedLauncher._start",
        "subprocess_exec",
    ): "tests/infrastructure/machine/fences/test_pictures.py::"
    "test_the_browser_starts_on_a_folder_of_the_pictures_and_on_no_other",
}
"""The launches that start a browser, each with the test that asserts its folder."""

NO_BROWSER: Final[frozenset[Launch]] = frozenset(
    {
        ("infrastructure/machine/account.py", "command_line", "create_subprocess_exec"),
        ("infrastructure/machine/account.py", "process_table", "create_subprocess_exec"),
        (
            "infrastructure/machine/agent.py",
            "ClaudeAgentSession._is_the_binary",
            "create_subprocess_exec",
        ),
        ("infrastructure/machine/agent.py", "_started_at", "create_subprocess_exec"),
        ("infrastructure/machine/browser.py", "PlaywrightBrowser._driver", "async_playwright"),
        ("infrastructure/machine/browser.py", "_processes", "create_subprocess_exec"),
        ("infrastructure/machine/browser.py", "_profiles", "create_subprocess_exec"),
        ("infrastructure/machine/darwin.py", "_start", "subprocess_exec"),
        ("infrastructure/machine/fences/awake.py", "awake", "create_subprocess_exec"),
        ("infrastructure/machine/fences/ears.py", "listeners", "create_subprocess_exec"),
        ("infrastructure/machine/fences/login.py", "log_in", "create_subprocess_exec"),
        ("infrastructure/machine/fences/login.py", "log_out", "create_subprocess_exec"),
        ("infrastructure/machine/fences/way_out.py", "way_out", "create_subprocess_exec"),
        ("infrastructure/machine/launcher.py", "ProcessGroupLauncher.run", "subprocess_exec"),
        ("infrastructure/machine/vault.py", "BitwardenVault._run", "create_subprocess_exec"),
    }
)
"""The launches that start no browser: ``ps``, the agent's binary, the driver, the machine's own
commands, the terminal and ``bw``."""

FOLDER_WORDS: Final = ("user-data-dir", "playwright_chromiumdev_profile")


def unclassified(
    launches: frozenset[Launch], held: Mapping[Launch, str], none: frozenset[Launch]
) -> list[Launch]:
    """The rows of ``launches`` that are in neither list, or in both."""
    return sorted(one for one in launches if (one in held) == (one in none))


def unheld(held: Mapping[Launch, str], root: Path) -> list[str]:
    """The tests ``held`` names that do not exist, or do not read the folder of their launch."""
    missing: list[str] = []
    for named in held.values():
        file, _, function = named.partition("::")
        path = root / file
        if not path.is_file():
            missing.append(named)
            continue
        source = path.read_text(encoding="utf-8")
        body = next(
            (
                ast.get_source_segment(source, node) or ""
                for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                and node.name == function
            ),
            None,
        )
        if body is None or not any(word in body for word in FOLDER_WORDS):
            missing.append(named)
    return missing


def test_every_launch_is_a_browser_with_its_test_or_no_browser() -> None:
    launches = frozenset((path, function, name) for path, function, name, _ in LAUNCHES)

    assert unclassified(launches, FOLDER_HELD_BY, NO_BROWSER) == []
    assert set(FOLDER_HELD_BY) | NO_BROWSER == launches


def test_every_test_named_exists_and_reads_the_folder() -> None:
    assert unheld(FOLDER_HELD_BY, ROOT) == []


def test_a_new_launch_in_neither_list_or_in_both_is_red() -> None:
    new = ("infrastructure/machine/other.py", "start", "create_subprocess_exec")
    both = next(iter(NO_BROWSER))

    assert unclassified(frozenset({new}), FOLDER_HELD_BY, NO_BROWSER) == [new]
    assert unclassified(
        frozenset({both}), {**FOLDER_HELD_BY, both: "tests/x.py::test_y"}, NO_BROWSER
    ) == [both]


def test_a_test_that_is_not_there_or_does_not_read_the_folder_is_red(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text(
        "def test_reads():\n    assert '--user-data-dir=x'\n\n"
        "def test_does_not():\n    assert True\n",
        encoding="utf-8",
    )
    launch = ("a.py", "f", "launch")

    assert unheld({launch: "tests/test_x.py::test_reads"}, tmp_path) == []
    assert unheld({launch: "tests/test_x.py::test_does_not"}, tmp_path) == [
        "tests/test_x.py::test_does_not"
    ]
    assert unheld({launch: "tests/test_x.py::test_gone"}, tmp_path) == [
        "tests/test_x.py::test_gone"
    ]
    assert unheld({launch: "tests/test_y.py::test_reads"}, tmp_path) == [
        "tests/test_y.py::test_reads"
    ]
