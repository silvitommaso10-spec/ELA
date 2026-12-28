"""``ela node window``, the function under the command (M13.11, S2, 7; ADR 0079 §6).

The start-up of the node's browser is a seam here (``browser``): what is under test is what the
function does with what the start-up found — the window of the profile's adapter in the environment
read at the start-up, a refusal turned into the one error the command reads, and the browser closed
at the end, whatever happened.
"""

from __future__ import annotations

from typing import Any

import pytest

from ela.composition.node import NodeBrowser
from ela.node import WindowRefused, window
from ela.ports import ProfileBusy

ENVIRONMENT = {"PATH": "", "WINDIR": "C:\\Windows"}


class Profile:
    """The profile's adapter as a test names it: what its window answers."""

    def __init__(self, *, killed: tuple[str, ...] = (), raises: Exception | None = None) -> None:
        self.killed = killed
        self.raises = raises
        self.asked: list[tuple[str | None, dict[str, str]]] = []

    async def window_alone(self, address: str | None, environment: Any) -> tuple[str, ...]:
        self.asked.append((address, dict(environment)))
        if self.raises is not None:
            raise self.raises
        return self.killed

    async def settle(self, grace: Any) -> tuple[str, ...]:
        return ()


def found(profile: Profile | None, said: str = "The browser of this node.") -> NodeBrowser:
    return NodeBrowser(said, window_environment=ENVIRONMENT, accounts=profile)  # type: ignore[arg-type]


async def test_the_window_opens_on_the_address_in_the_environment_of_the_start_up() -> None:
    profile = Profile(killed=("chrome.exe",))
    browser = found(profile)

    killed = await window(None, "https://example.com/", browser=browser)  # type: ignore[arg-type]

    assert killed == ("chrome.exe",)
    assert profile.asked == [("https://example.com/", ENVIRONMENT)]
    assert browser.stopping.is_set(), "the node's browser is closed at the end"


async def test_no_profile_is_refused_with_the_sentence_of_the_start_up() -> None:
    browser = found(None, "No tool with your accounts: ELA_BROWSER_PROFILE_DIR is not set.")

    with pytest.raises(WindowRefused, match="ELA_BROWSER_PROFILE_DIR is not set"):
        await window(None, None, browser=browser)  # type: ignore[arg-type]


async def test_a_refusal_of_the_adapter_is_the_command_s_refusal() -> None:
    browser = found(Profile(raises=ProfileBusy("process", ("Google Chrome",))))

    with pytest.raises(WindowRefused, match="Google Chrome"):
        await window(None, None, browser=browser)  # type: ignore[arg-type]

    assert browser.stopping.is_set()


async def test_with_no_browser_named_the_start_up_of_the_node_is_asked(tmp_path: Any) -> None:
    """The command's own path: the start-up of the node's browser, which without the line of the
    browser builds none — and the window is refused with the start-up's sentence."""
    from tests.node.support import config

    with pytest.raises(WindowRefused, match="ELA_NODE_BROWSER=1"):
        await window(config(tmp_path), None)
