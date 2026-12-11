"""``ela browser``: the state of ELA's browser with your accounts, its window, and the window
where you sign in by hand (M13.9, ADR 0063 §8; decisions 18 and 34).

``status`` prints what the profile is, looked at again at every call — and «not read» where the
folder could not be read, which is neither «no» nor «none». ``window show`` and ``window hide``
turn the user's switch and open nothing. ``open`` opens the window on a declared site or on none,
and a refusal is the tools' own, with exit 1.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from click.testing import Result
from typer.testing import CliRunner

from ela.api import create_app
from ela.cli import client
from ela.cli.app import app as ela_app
from ela.cli.errors import OK, REFUSED
from ela.composition import Ela, Settings, build
from ela.domain import TaskId
from ela.ports import (
    PROFILE_PROCESS,
    PROFILE_STEP,
    PROFILE_TASK,
    PROFILE_WINDOW,
    SHUT_KILLED,
    SHUT_QUIT,
    SHUT_TOLD,
    ProfileBusy,
    ProfileUndeclared,
    WaitingPage,
)
from ela.testing.fakes import FakeAccountBrowser, FakeBrowser, FakePower
from ela.tools.account import STOP_A_TASK
from tests.cli.support import LoopTransport
from tests.composition.support import create_schema, database_url, declare

SITES = ["posta.example", "video.example"]
UNDECLARED = "no folder was declared for ELA's browser: write ELA_BROWSER_PROFILE_DIR"


@dataclass(frozen=True)
class Browsed:
    """The command line pointed at an ELA whose browser with the profile is the test's."""

    ela: Ela
    accounts: FakeAccountBrowser
    transport: LoopTransport

    async def __call__(self, *arguments: str) -> Result:
        return await asyncio.to_thread(CliRunner().invoke, ela_app, list(arguments))

    def sent(self, path: str) -> list[dict[str, object]]:
        """The bodies of the requests the command made to ``path``."""
        return [
            json.loads(request.content)
            for request in self.transport.requests
            if request.url.path == path
        ]


@pytest.fixture
async def browsed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Browsed]:
    declare(monkeypatch, tmp_path, ELA_BROWSER_SITES=json.dumps(SITES))
    await create_schema(database_url(tmp_path))
    accounts = FakeAccountBrowser()
    ela = await build(Settings.load(), power=FakePower(), browser=FakeBrowser(), accounts=accounts)
    application = create_app(ela)
    transport = LoopTransport(application, asyncio.get_running_loop())
    monkeypatch.setattr(
        client, "connect", lambda: client.open_client(ela.settings.api, transport=transport)
    )
    try:
        async with application.router.lifespan_context(application):
            yield Browsed(ela, accounts, transport)
    finally:
        await ela.aclose()


def row(output: str, name: str) -> str:
    """What the row ``name`` of ``ela browser status`` says."""
    (line,) = [one for one in output.splitlines() if one.startswith(name)]
    return line.removeprefix(name).strip()


# ----------------------------------------------------------------------------------------
# status
# ----------------------------------------------------------------------------------------


async def test_status_of_a_free_profile_says_every_fact_and_no_sentence(browsed: Browsed) -> None:
    result = await browsed("browser", "status")

    assert result.exit_code == OK, result.output
    said = result.output
    assert row(said, "state") == "free"
    assert row(said, "steps run") == "without a window"
    assert "window  " not in said.replace("without a window", ""), (
        "one row says «window», and it is the state: the window where you sign in (decision 107)"
    )
    assert row(said, "linked to an account") == "no"
    assert row(said, "saved passwords") == "0"
    assert row(said, "sites") == "posta.example, video.example"
    assert row(said, "a login runs") == "with a window, whatever the switch says"
    assert len(said.strip().splitlines()) == 6, "a free profile has nothing to be told"


async def test_status_of_a_profile_that_cannot_be_used_says_why_and_reads_nothing(
    browsed: Browsed,
) -> None:
    """«Not read» is not «no»: where the folder could not be looked at, nobody knows whether the
    browser is linked to an account."""
    browsed.accounts.raising["occupied"] = ProfileUndeclared(UNDECLARED)

    result = await browsed("browser", "status")

    assert result.exit_code == OK, result.output
    assert row(result.output, "state") == "profile_undeclared"
    assert row(result.output, "linked to an account") == "not read"
    assert row(result.output, "saved passwords") == "not read"
    assert result.output.strip().splitlines()[-1] == UNDECLARED


async def test_status_says_a_linked_browser_and_a_shown_window(browsed: Browsed) -> None:
    browsed.accounts.linked_answer, browsed.accounts.saved_answer = True, 3
    browsed.accounts.holder = PROFILE_WINDOW
    browsed.ela.window.show()

    result = await browsed("browser", "status")

    assert row(result.output, "state") == "window"
    assert row(result.output, "steps run") == "with a window"
    assert row(result.output, "linked to an account") == "yes"
    assert row(result.output, "saved passwords") == "3"
    assert "its window is open" in result.output.strip().splitlines()[-1]


async def test_status_as_json_is_the_api_s_own_answer(browsed: Browsed) -> None:
    result = await browsed("browser", "status", "--json")

    assert json.loads(result.output) == {
        "state": "free",
        "message": "",
        "window": False,
        "login_window": True,
        "linked": False,
        "saved": 0,
        "profiles": 1,
        "sites": SITES,
        "waiting": [],
    }


async def test_status_with_no_declared_site_says_so_with_a_dash(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    declare(monkeypatch, tmp_path, ELA_BROWSER_SITES="[]")
    await create_schema(database_url(tmp_path))
    ela = await build(
        Settings.load(), power=FakePower(), browser=FakeBrowser(), accounts=FakeAccountBrowser()
    )
    application = create_app(ela)
    transport = LoopTransport(application, asyncio.get_running_loop())
    monkeypatch.setattr(
        client, "connect", lambda: client.open_client(ela.settings.api, transport=transport)
    )
    try:
        async with application.router.lifespan_context(application):
            result = await asyncio.to_thread(CliRunner().invoke, ela_app, ["browser", "status"])
    finally:
        await ela.aclose()

    assert result.exit_code == OK, result.output
    assert row(result.output, "sites") == "—"


# ----------------------------------------------------------------------------------------
# window show, window hide
# ----------------------------------------------------------------------------------------


async def test_window_show_and_hide_turn_the_switch_and_open_nothing(browsed: Browsed) -> None:
    shown = await browsed("browser", "window", "show")
    while_shown = browsed.ela.window.shown
    hidden = await browsed("browser", "window", "hide")

    assert shown.exit_code == OK and "with a window from now" in shown.output
    assert while_shown is True
    assert hidden.exit_code == OK and "with no window from now" in hidden.output
    assert browsed.ela.window.shown is False
    assert browsed.sent("/browser/window") == [{"shown": True}, {"shown": False}]
    assert browsed.accounts.windows == []


# ----------------------------------------------------------------------------------------
# open
# ----------------------------------------------------------------------------------------


async def test_open_with_no_site_opens_the_window_and_says_what_ela_does_not_do(
    browsed: Browsed,
) -> None:
    result = await browsed("browser", "open")

    assert result.exit_code == OK, result.output
    assert result.output.strip() == (
        "the window is open: sign in, then quit that browser (Cmd-Q — closing the window alone "
        "leaves it running). ELA reads nothing of it"
    )
    assert browsed.sent("/browser/open") == [{}]
    assert browsed.accounts.windows == [None]


async def test_open_on_a_declared_site_names_it(browsed: Browsed) -> None:
    result = await browsed("browser", "open", "posta.example")

    assert result.exit_code == OK, result.output
    assert "the window is open on posta.example: " in result.output
    assert browsed.sent("/browser/open") == [{"site": "posta.example"}]
    assert browsed.accounts.windows == ["https://posta.example/"]


async def test_open_on_a_site_nobody_declared_exits_1_with_the_reason(browsed: Browsed) -> None:
    result = await browsed("browser", "open", "altrove.example")

    assert result.exit_code == REFUSED
    assert "browser.site_undeclared" in result.output
    assert browsed.accounts.windows == []


async def test_open_on_a_held_profile_exits_1_and_opens_nothing(browsed: Browsed) -> None:
    browsed.accounts.holder = PROFILE_WINDOW

    result = await browsed("browser", "open")

    assert result.exit_code == REFUSED
    assert "browser.profile_busy" in result.output and "its window is open" in result.output
    assert browsed.accounts.windows == []


# ----------------------------------------------------------------------------------------
# The profiles of the folder (decision 79), and close (decision 80)
# ----------------------------------------------------------------------------------------


async def test_status_says_when_the_folder_holds_more_than_one_profile(browsed: Browsed) -> None:
    """One profile is the browser's own first, and nothing to be told. A second is one the user
    added from inside the window: ELA neither prepares nor uses it, and the state says so."""
    browsed.accounts.profiles_answer = 2
    browsed.accounts.saved_answer = 5

    result = await browsed("browser", "status")

    assert result.exit_code == OK, result.output
    assert row(result.output, "profiles in the folder").startswith("2 — ")
    assert "ELA prepares and uses one" in result.output
    assert row(result.output, "saved passwords") == "5"


async def test_status_of_a_held_profile_names_the_command_that_ends_the_browser(
    browsed: Browsed,
) -> None:
    for holder in (PROFILE_WINDOW, PROFILE_PROCESS):
        browsed.accounts.holder = holder

        result = await browsed("browser", "status")

        assert row(result.output, "state") == holder
        assert "ela browser close" in result.output, holder


@pytest.mark.parametrize(
    ("outcome", "said"),
    [(SHUT_QUIT, "it quit when told"), (SHUT_KILLED, "it did not quit when told, and was killed")],
)
async def test_close_ends_the_browser_a_hand_may_be_on_and_says_how(
    browsed: Browsed, outcome: str, said: str
) -> None:
    browsed.accounts.holder = PROFILE_WINDOW
    browsed.accounts.shut_answer = outcome

    result = await browsed("browser", "close")

    assert result.exit_code == OK, result.output
    assert said in result.output and "the profile is free" in result.output
    assert len(browsed.accounts.shuts) == 1
    assert browsed.sent("/browser/close") == [{}]


async def test_close_of_a_browser_ela_cannot_say_ended_says_that_and_not_that_it_is_free(
    browsed: Browsed,
) -> None:
    browsed.accounts.holder = PROFILE_PROCESS
    browsed.accounts.shut_answer = SHUT_TOLD

    result = await browsed("browser", "close")

    assert result.exit_code == OK, result.output
    assert "it was told to quit" in result.output and "ela browser status" in result.output
    assert "free" not in result.output and "it quit" not in result.output


async def test_close_with_nothing_open_says_so(browsed: Browsed) -> None:
    result = await browsed("browser", "close")

    assert result.exit_code == OK, result.output
    assert "no browser was open on the profile" in result.output
    assert "free" not in result.output, "nothing was freed: nothing held it"


async def test_close_does_not_end_a_step_and_exits_1(browsed: Browsed) -> None:
    browsed.accounts.holder = PROFILE_STEP

    result = await browsed("browser", "close")

    assert result.exit_code == REFUSED
    assert "browser.profile_busy" in result.output and "ela task cancel" in result.output
    assert browsed.accounts.shuts == []


async def test_close_does_not_end_a_page_a_task_keeps_and_says_how_it_ends(
    browsed: Browsed,
) -> None:
    browsed.accounts.holder = PROFILE_TASK

    result = await browsed("browser", "close")

    assert result.exit_code == REFUSED
    assert "browser.profile_busy" in result.output
    assert "between two of its steps" in result.output and "ela task cancel" in result.output
    assert browsed.accounts.shuts == []


async def test_status_says_which_task_keeps_a_page_until_when_and_what_ends_it(
    browsed: Browsed, monkeypatch: pytest.MonkeyPatch
) -> None:
    task = TaskId(UUID(int=7))
    until = datetime(2026, 10, 14, 18, 30, tzinfo=UTC)

    async def waiting() -> tuple[WaitingPage, ...]:
        return (WaitingPage(task=task, profile=False, until=until),)

    monkeypatch.setattr(browsed.ela.pages, "waiting", waiting)

    result = await browsed("browser", "status")

    assert row(result.output, "waiting") == (
        f"a page of task {task}, on the empty browser, until 2026-10-14T18:30:00Z — "
        f"ela task cancel {task}"
    )


async def test_the_command_the_sentences_name_to_end_a_task_is_the_cli_s() -> None:
    """The sentences said `ela task stop` until M13.10, and the command is `ela task cancel`:
    a name written on one side only is a command that does not exist."""
    assert STOP_A_TASK == "ela task cancel"
    assert CliRunner().invoke(ela_app, ["task", "cancel", "--help"]).exit_code == 0
    assert CliRunner().invoke(ela_app, ["task", "stop", "--help"]).exit_code != 0


async def test_close_on_what_is_not_ela_s_browser_exits_1_and_says_whose_it_is_to_end(
    browsed: Browsed,
) -> None:
    browsed.accounts.holder = PROFILE_PROCESS
    browsed.accounts.raising["shut"] = ProfileBusy(PROFILE_PROCESS)

    result = await browsed("browser", "close")

    assert result.exit_code == REFUSED
    assert "browser.profile_busy" in result.output and "not ELA's browser" in result.output


# ----------------------------------------------------------------------------------------
# A login always has a window (decision 143 of the review of 2026-10-13)
# ----------------------------------------------------------------------------------------


async def test_status_says_that_a_login_runs_with_a_window_whatever_the_switch_says(
    browsed: Browsed,
) -> None:
    """Decision 143: «``ela browser status`` says this too». A row of its own, beside the one of
    the switch, which goes on saying what the other steps do."""
    hidden = await browsed("browser", "status")
    browsed.ela.window.show()
    shown = await browsed("browser", "status")

    for result in (hidden, shown):
        assert row(result.output, "a login runs") == "with a window, whatever the switch says"
    assert row(hidden.output, "steps run") == "without a window"
    assert row(shown.output, "steps run") == "with a window"


async def test_status_says_when_a_login_could_not_have_its_window(browsed: Browsed) -> None:
    browsed.accounts.screen = False

    result = await browsed("browser", "status")

    assert row(result.output, "a login runs") == (
        "with a window — and ELA could not tell that it can open one now: a login would not start"
    ), "«could not tell»: the same answer is given for a doubt, and a doubt is not «cannot»"
    assert row(result.output, "state") == "free", "the other steps are not touched by it"


async def test_status_of_a_window_that_could_not_be_asked_about_says_not_read(
    browsed: Browsed,
) -> None:
    browsed.accounts.raising["occupied"] = ProfileUndeclared(UNDECLARED)

    result = await browsed("browser", "status")

    assert (
        row(result.output, "a login runs") == "with a window — whether one can be opened: not read"
    )


async def test_a_page_held_on_a_node_names_the_node_on_its_waiting_row(
    browsed: Browsed, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M13.11, S4 (ADR 0082; point 13): which node — here one the registry does not know, said by
    the start of its id."""
    from ela.domain import DeviceId

    task = TaskId(UUID(int=7))
    node = DeviceId(UUID("0b9d2f6e-4c1a-4f3b-9e8d-7a6c5b4d3e21"))

    async def waiting() -> tuple[WaitingPage, ...]:
        return (WaitingPage(task=task, profile=False, until=None, machine=node),)

    monkeypatch.setattr(browsed.ela.pages, "waiting", waiting)

    result = await browsed("browser", "status")

    assert row(result.output, "waiting") == (
        f"a page of task {task}, on the empty browser of 0b9d2f6e, until the end of the task — "
        f"ela task cancel {task}"
    )
