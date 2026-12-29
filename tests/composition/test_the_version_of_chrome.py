"""The version of Chrome a node remembers (M13.11, ADR 0075 §4; answer 274).

Chrome updates itself, and the sandbox measured on the PC is of the version measured. A step of the
browser that succeeded writes its version in the node's state folder; **a launch or a protocol that
failed with a version that is not the one written** is «Chrome changed», with the two versions — a
code of its own, :data:`~ela.ports.CHROME_CHANGED`, and nothing else of the envelope changes. A
version that cannot be read, or nothing written yet, says nothing; a node with the Chrome Headless
Shell of the lock (no installed Chrome) remembers nothing.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ela.composition.node import CHROME_VERSION_FILE, NO_BROWSER, NodeBrowser, NodeWorld
from ela.domain import CapabilityId, ErrorMetadata, ExecutionStatus
from ela.infrastructure.machine.chrome import InstalledChrome
from ela.node import envelope_of
from ela.permissions import BROWSER_ACT, BROWSER_READ, FS_READ
from ela.ports import CHROME_CHANGED
from ela.testing.fakes import FakeTool
from ela.tools import ToolRegistry
from ela.tools.browser import FAILED, NOT_INSTALLED, TIMEOUT
from tests.composition.test_the_node_s_browser import found_with
from tests.node.support import order, world
from tests.tools.support import allowed

CHROME = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
SOON = NOW + timedelta(seconds=120)


def remembering(tmp_path: Path, now: str | None, before: str | None = None) -> NodeBrowser:
    remembered = tmp_path / CHROME_VERSION_FILE
    if before is not None:
        remembered.write_text(before, encoding="utf-8")
    return NodeBrowser(
        "The browser of this node: Chrome.",
        chrome=InstalledChrome(CHROME, before or "1"),
        remembered=remembered,
        version_of=lambda path: now if path == CHROME else None,
    )


def succeeded() -> dict[str, Any]:
    return {"form": "result", "status": ExecutionStatus.SUCCEEDED.value, "output": {"text": "x"}}


def failed(code: str) -> dict[str, Any]:
    error = ErrorMetadata(code=code, message="the browser failed", tool_name="browser")
    return {
        "form": "result",
        "status": ExecutionStatus.FAILED.value,
        "output": {},
        "error": error.model_dump(mode="json"),
    }


def test_a_step_that_succeeded_writes_its_version(tmp_path: Path) -> None:
    browser = remembering(tmp_path, now="158.0.8127.108")

    assert browser.judged(BROWSER_READ, succeeded()) == succeeded()

    assert (tmp_path / CHROME_VERSION_FILE).read_text(encoding="utf-8") == "158.0.8127.108"


def test_a_launch_that_failed_with_another_version_is_chrome_changed_with_the_two(
    tmp_path: Path,
) -> None:
    browser = remembering(tmp_path, now="159.0.1.2", before="158.0.8127.108")

    judged = browser.judged(BROWSER_ACT, failed(FAILED))

    assert judged["error"]["code"] == CHROME_CHANGED
    assert "158.0.8127.108" in judged["error"]["message"]
    assert "159.0.1.2" in judged["error"]["message"]
    assert judged["error"]["tool_name"] == "browser"
    assert {key: value for key, value in judged.items() if key != "error"} == {
        key: value for key, value in failed(FAILED).items() if key != "error"
    }
    assert (tmp_path / CHROME_VERSION_FILE).read_text(encoding="utf-8") == "158.0.8127.108", (
        "a failed step writes nothing"
    )


def test_a_chrome_that_is_not_installed_any_more_is_said_as_changed_too(tmp_path: Path) -> None:
    browser = remembering(tmp_path, now="159.0.1.2", before="158.0.8127.108")

    assert browser.judged(BROWSER_READ, failed(NOT_INSTALLED))["error"]["code"] == CHROME_CHANGED


def test_the_same_version_says_nothing_new(tmp_path: Path) -> None:
    browser = remembering(tmp_path, now="158.0.8127.108", before="158.0.8127.108")

    assert browser.judged(BROWSER_READ, failed(FAILED)) == failed(FAILED)


def test_nothing_written_yet_says_nothing(tmp_path: Path) -> None:
    browser = remembering(tmp_path, now="158.0.8127.108")

    assert browser.judged(BROWSER_READ, failed(FAILED)) == failed(FAILED)


def test_a_version_that_cannot_be_read_says_nothing_and_writes_nothing(tmp_path: Path) -> None:
    browser = remembering(tmp_path, now=None, before="158.0.8127.108")

    assert browser.judged(BROWSER_READ, failed(FAILED)) == failed(FAILED)
    assert browser.judged(BROWSER_READ, succeeded()) == succeeded()
    assert (tmp_path / CHROME_VERSION_FILE).read_text(encoding="utf-8") == "158.0.8127.108"


def test_a_failure_that_is_not_of_a_launch_or_a_protocol_is_left_as_it_is(tmp_path: Path) -> None:
    browser = remembering(tmp_path, now="159.0.1.2", before="158.0.8127.108")

    assert browser.judged(BROWSER_READ, failed(TIMEOUT)) == failed(TIMEOUT)


def test_a_step_that_is_not_of_the_browser_is_left_as_it_is(tmp_path: Path) -> None:
    browser = remembering(tmp_path, now="159.0.1.2", before="158.0.8127.108")

    assert browser.judged(FS_READ, failed(FAILED)) == failed(FAILED)
    assert browser.judged(FS_READ, succeeded()) == succeeded()
    assert (tmp_path / CHROME_VERSION_FILE).read_text(encoding="utf-8") == "158.0.8127.108"


def test_a_node_without_the_installed_chrome_remembers_nothing(tmp_path: Path) -> None:
    browser = NodeBrowser(NO_BROWSER, remembered=tmp_path / CHROME_VERSION_FILE)

    assert browser.judged(BROWSER_READ, succeeded()) == succeeded()
    assert not (tmp_path / CHROME_VERSION_FILE).exists()


async def test_the_start_up_on_windows_remembers_in_the_node_s_state_folder(
    tmp_path: Path,
) -> None:
    found, _, _ = await found_with(
        tmp_path, system="Windows", chrome=lambda: InstalledChrome(CHROME, "158.0.8127.108")
    )

    assert found.chrome == InstalledChrome(CHROME, "158.0.8127.108")
    assert found.remembered == tmp_path / CHROME_VERSION_FILE


async def test_elsewhere_the_start_up_has_no_installed_chrome_to_remember(tmp_path: Path) -> None:
    async def there(_: Any) -> bool:
        return True

    found, _, _ = await found_with(tmp_path, system="Darwin", installed=there)

    assert found.chrome is None


def a_failing_world(tmp_path: Path, capability: CapabilityId) -> NodeWorld:
    built = world(tmp_path)
    error = ErrorMetadata(code=FAILED, message="the browser failed", tool_name="browser")
    tool = FakeTool(capability, built.clock, built.ids, status=ExecutionStatus.FAILED, error=error)
    return replace(
        built,
        tools=ToolRegistry((tool,)),
        browser=remembering(tmp_path, now="159.0.1.2", before="158.0.8127.108"),
    )


async def test_the_runner_of_the_node_delivers_chrome_changed(tmp_path: Path) -> None:
    built = a_failing_world(tmp_path, BROWSER_ACT)
    given = order(
        capability=str(BROWSER_ACT),
        expires_at=SOON,
        decision=allowed(BROWSER_ACT).model_dump(mode="json"),
        arguments={"site": "a.it", "path": "/", "gestures": []},
    )

    envelope = await envelope_of(built, given)

    assert envelope["status"] == ExecutionStatus.FAILED.value
    assert envelope["error"]["code"] == CHROME_CHANGED


def test_the_version_outlives_a_restart_of_the_node(tmp_path: Path) -> None:
    """S1.5 (answer 274): the version a step wrote is read by the node that starts after it."""
    before = remembering(tmp_path, now="158.0.8127.108")
    before.judged(BROWSER_READ, succeeded())

    after = NodeBrowser(
        "The browser of this node: Chrome.",
        chrome=InstalledChrome(CHROME, "159.0.1.2"),
        remembered=tmp_path / CHROME_VERSION_FILE,
        version_of=lambda _: "159.0.1.2",
    )

    judged = after.judged(BROWSER_READ, failed(FAILED))
    assert judged["error"]["code"] == CHROME_CHANGED
    assert "158.0.8127.108" in judged["error"]["message"]
