"""The browser of a node, as its start-up finds it (M13.11, ADR 0075 §2 and §4; S1, 5, 7 and 12).

None without ``ELA_NODE_BROWSER=1``; on Windows the installed Chrome the system's folder of the
programs holds, launched by its path with the sandbox; elsewhere the Chrome Headless Shell of the
lock, if it is installed. Each refusal is a line ``ela node run`` says. **Named, never being it**:
the system, the environment, the finder of Chrome and the look at the shell are the seams, so a Mac
proves the branch of Windows (ADR 0031 §3); the finder itself is held by the job of Windows.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from ela.composition.node import (
    NO_BROWSER,
    KeptNowhere,
    NodeBrowser,
    build_node,
    killed_at_the_end,
    removed_said,
    the_node_s_browser,
)
from ela.composition.root import BROWSER_CLOSE_GRACE_SECONDS, killed_at_a_closing
from ela.composition.settings import NodeConfig, NodeFilesystemSettings, NodeSettings
from ela.domain import StepId, TaskId
from ela.infrastructure.machine.browser import PlaywrightBrowser
from ela.infrastructure.machine.chrome import InstalledChrome, NoInstalledChrome
from ela.permissions import BROWSER_ACT, BROWSER_READ
from ela.ports import BrowserUnsupported
from ela.providers.anthropic import AnthropicSettings
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.routing import RoutingSettings
from ela.testing.fakes import FakeBrowser, FakeSpeech
from ela.tools import VERIFIED_ON_THE_NODE
from ela.tools.settings import VoiceSettings
from ela.tools.terminal import CLOSED_PATH
from tests import machines
from tests.domain.examples import STEP_ID, TASK_ID

CHROME = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
NO_PROFILE = "No tool with your accounts: ELA_BROWSER_PROFILE_DIR is not set on this node."
"""What the line of a node without the profile's line adds (M13.11, S2, 8; ADR 0079)."""


def config(directory: Path, *, browser: bool) -> NodeConfig:
    return NodeConfig(
        node=NodeSettings(node_state_dir=directory, node_browser=browser),
        anthropic=AnthropicSettings(),
        routing=RoutingSettings(),
        voice=VoiceSettings(),
        elevenlabs=ElevenLabsSettings(),
        filesystem=NodeFilesystemSettings(fs_root=None),
    )


def never(*_: Any) -> Any:
    raise AssertionError("asked when it must not be")


async def found_with(
    tmp_path: Path,
    *,
    browser: bool = True,
    system: str,
    chrome: Any = never,
    installed: Any = never,
    environment: dict[str, str] | None = None,
) -> tuple[NodeBrowser, list[str], dict[str, str]]:
    said: list[str] = []
    environ = (
        {"NODE_OPTIONS": "--x", "DEBUG": "pw:api", "PATH": "/a"}
        if environment is None
        else environment
    )
    found = await the_node_s_browser(
        config(tmp_path, browser=browser),
        said=said.append,
        system=system,
        environment=environ,
        chrome=chrome,
        installed=installed,
    )
    return found, said, environ


async def test_without_the_line_there_is_no_browser_and_nothing_is_asked(tmp_path: Path) -> None:
    found, _, environ = await found_with(tmp_path, browser=False, system="Windows")

    assert found.said == NO_BROWSER
    assert found.browser is None and found.removed == ()
    assert "NODE_OPTIONS" in environ, "nothing is taken out when no browser is built"
    assert "ELA_NODE_BROWSER=1" in NO_BROWSER


@pytest.mark.parametrize(
    "reason",
    [
        "no Chrome at C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe: it is not there",
        "Chrome is installed for this user only, under C:\\Users\\you\\AppData\\Local: ELA uses "
        "only the one in C:\\Program Files, which only an administrator writes",
        "the version of C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe cannot be read",
    ],
)
async def test_on_windows_without_the_installed_chrome_there_is_none_and_the_line_says_why(
    tmp_path: Path, reason: str
) -> None:
    found, _, environ = await found_with(
        tmp_path, system="Windows", chrome=lambda: NoInstalledChrome(reason)
    )

    assert found.browser is None
    assert found.said == f"No browser on this node: {reason}."
    assert "NODE_OPTIONS" in environ


async def test_on_windows_the_installed_chrome_is_launched_by_its_path_with_the_sandbox(
    tmp_path: Path,
) -> None:
    found, said, environ = await found_with(
        tmp_path, system="Windows", chrome=lambda: InstalledChrome(CHROME, "158.0.8127.108")
    )

    assert found.said == f"The browser of this node: Chrome 158.0.8127.108, {CHROME}. {NO_PROFILE}"
    assert isinstance(found.browser, PlaywrightBrowser)
    launched = found.browser._launch()
    assert launched["executable_path"] == str(CHROME)
    assert launched["chromium_sandbox"] is True
    assert "channel" not in launched and "ignore_default_args" not in launched
    assert launched["env"]["PATH"] == ""
    assert set(launched["env"]) == {"PATH", "HOME", "TMPDIR", "LANG"}
    assert found.removed == ("DEBUG", "NODE_OPTIONS")
    assert environ == {"PATH": "/a"}
    assert said == [], "the lines are the node's to say, not the finder's"


async def test_a_32_bit_python_is_said(tmp_path: Path) -> None:
    found, _, _ = await found_with(
        tmp_path,
        system="Windows",
        chrome=lambda: InstalledChrome(CHROME, "158.0.8127.108", thirty_two_bits=True),
    )

    assert found.said.endswith(
        f" This Python is a 32-bit one: the system gave it Program Files (x86). {NO_PROFILE}"
    )


async def test_elsewhere_the_shell_of_the_lock_when_it_is_installed(tmp_path: Path) -> None:
    async def there(browser: PlaywrightBrowser) -> bool:
        return True

    found, _, _ = await found_with(tmp_path, system="Darwin", installed=there)

    assert (
        found.said
        == f"The browser of this node: the Chrome Headless Shell of the lock. {NO_PROFILE}"
    )
    assert isinstance(found.browser, PlaywrightBrowser)
    launched = found.browser._launch()
    assert "executable_path" not in launched and "chromium_sandbox" not in launched
    assert launched["env"]["PATH"] == CLOSED_PATH
    assert found.removed == ("DEBUG", "NODE_OPTIONS")


async def test_elsewhere_without_the_shell_there_is_none(tmp_path: Path) -> None:
    async def absent(browser: PlaywrightBrowser) -> bool:
        return False

    found, _, environ = await found_with(tmp_path, system="Linux", installed=absent)

    assert found.browser is None
    assert "the Chrome Headless Shell of the lock is not installed here" in found.said
    assert "NODE_OPTIONS" in environ


async def test_a_system_where_playwright_keeps_no_browser_is_said(tmp_path: Path) -> None:
    async def unsupported(browser: PlaywrightBrowser) -> bool:
        raise BrowserUnsupported("Plan9")

    found, _, _ = await found_with(tmp_path, system="Plan9", installed=unsupported)

    assert found.browser is None
    assert found.said == (
        "No browser on this node: ELA does not know where Playwright keeps its browsers on Plan9."
    )


async def test_a_kill_of_a_closing_is_said_by_the_node_and_never_by_nobody(tmp_path: Path) -> None:
    """S1, 4: the kill of no step writes on the stderr of ``ela node run`` — red if «nobody»
    (``_nobody_is_told_of_a_kill``, the adapter's default) were what the node composed."""
    found, said, _ = await found_with(
        tmp_path, system="Windows", chrome=lambda: InstalledChrome(CHROME, "158.0.8127.108")
    )
    assert found.browser is not None

    found.browser._say_killed(("chrome.exe", "node"))

    assert said == [killed_at_a_closing(("chrome.exe", "node"))]


async def test_the_node_with_its_browser_builds_the_two_tools_and_their_verifiers(
    tmp_path: Path,
) -> None:
    built = build_node(
        config(tmp_path, browser=True),
        speech=FakeSpeech(),
        browser=NodeBrowser("found", FakeBrowser()),  # type: ignore[arg-type]
    )

    names = {tool.name for tool in built.tools.tools()}
    assert {"browser-read", "browser-act"} <= names
    verified = {verifier.capability_id for verifier in built.verifiers.verifiers()}
    assert {BROWSER_READ, BROWSER_ACT} == verified
    assert verified <= VERIFIED_ON_THE_NODE


async def test_the_room_of_a_node_keeps_nothing() -> None:
    room = KeptNowhere()
    browser = FakeBrowser()

    assert await room.leave(TaskId(TASK_ID), StepId(STEP_ID), "p", browser, profile=False) is False
    assert await room.take(TaskId(TASK_ID), browser) is None
    assert await room.where(TaskId(TASK_ID), browser) is None
    assert await room.release(TaskId(TASK_ID)) is None
    assert await room.waiting() == ()


async def test_the_close_of_a_node_without_a_browser_kills_nothing() -> None:
    assert await NodeBrowser(NO_BROWSER).closed() == ()


async def test_the_close_of_a_node_raises_the_stop_of_its_browser_and_settles_it(
    tmp_path: Path,
) -> None:
    found, _, _ = await found_with(
        tmp_path, system="Windows", chrome=lambda: InstalledChrome(CHROME, "158.0.8127.108")
    )

    assert await found.closed() == ()
    assert found.stopping.is_set()


def test_the_two_lines_say_names_and_never_values() -> None:
    assert removed_said(("DEBUG", "NODE_OPTIONS")) == (
        "ela: removed DEBUG, NODE_OPTIONS from this node's environment: the browser's driver must "
        "not inherit what turns its checks off (ADR 0052 §14)"
    )
    assert killed_at_the_end(("chrome.exe", "chrome.exe", "node")) == (
        f"ela: the browser of this node did not close within {BROWSER_CLOSE_GRACE_SECONDS} s of "
        "its end: ELA killed what it had started — 2 chrome.exe, 1 node"
    )


def test_a_node_with_a_tool_of_the_browser_and_without_its_verifier_is_refused() -> None:
    """``carried``, with the browser (S1, 1): the negative case built with a registry of the tests'
    — in production the two are built together and this does not fire."""
    from ela.composition.errors import ConfigurationError
    from ela.composition.node import carried
    from ela.testing.fakes import FakeClock, FakeIdGenerator
    from ela.tools import BrowserReadTool, Browsing, ToolRegistry, VerifierRegistry

    tools = ToolRegistry(
        (
            BrowserReadTool(
                Browsing(sites=()),
                FakeBrowser(),
                FakeClock(),
                FakeIdGenerator(),
                pages=KeptNowhere(),
            ),
        )
    )

    with pytest.raises(ConfigurationError, match="browser.read without the verifier"):
        carried(tools, VerifierRegistry(()))


@machines.needs(
    machines.POSIX, why="on Windows the default is the installed Chrome, held by the job"
)
async def test_the_defaults_are_this_machine_s_and_the_node_variables_of_this_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no seam the system is this machine's, the environment this process's — a ``NODE_`` set
    here is taken out of it —, and the shell is looked for where Playwright keeps it: here a folder
    of the test's, with the shell in it, named by ``PLAYWRIGHT_BROWSERS_PATH``."""
    import os
    import platform

    from ela.infrastructure.machine.browser import shell_folder

    for name in [one for one in os.environ if one.startswith(("NODE_", "DEBUG", "PWDEBUG"))]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("NODE_ELA_TEST", "1")
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "browsers"))
    folder = shell_folder(os.environ, platform.system())
    assert folder is not None
    (folder / "chrome-headless-shell-test").mkdir(parents=True)
    (folder / "chrome-headless-shell-test" / "chrome-headless-shell").write_bytes(b"")

    found = await the_node_s_browser(config(tmp_path, browser=True), said=lambda _: None)

    assert (
        found.said
        == f"The browser of this node: the Chrome Headless Shell of the lock. {NO_PROFILE}"
    )
    assert found.removed == ("NODE_ELA_TEST",)
    assert "NODE_ELA_TEST" not in os.environ


async def test_the_origin_of_the_node_s_tools_is_https_in_production(tmp_path: Path) -> None:
    """S1, 8: the named seam of the node — a server of loopback in the tests of the real browser —
    is ``https`` when nobody names it."""
    from ela.tools import https_origin

    built = build_node(
        config(tmp_path, browser=True),
        speech=FakeSpeech(),
        browser=NodeBrowser("found", FakeBrowser()),  # type: ignore[arg-type]
    )

    assert NodeBrowser("found").origin is https_origin
    reads = [tool for tool in built.tools.tools() if tool.name == "browser-read"]
    assert reads and all(tool._browsing.origin is https_origin for tool in reads)  # type: ignore[attr-defined]
