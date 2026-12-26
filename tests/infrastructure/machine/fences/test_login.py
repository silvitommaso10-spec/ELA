"""The login in its fence and its five endings (M14.7, decision 53; ADR 0083 §8), with a program of
the test's in the place of Claude Code, on a terminal of the test's. **No login is made here**, and
the file is written by the program of the test."""

from __future__ import annotations

import asyncio
import os
import pty
import signal
import socket
import termios
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences import login as module
from ela.infrastructure.machine.fences.login import (
    LoginEnd,
    LogoutEnd,
    LogoutOutcome,
    Outcome,
    is_kept,
    kept_at,
    log_in,
    log_out,
)
from ela.infrastructure.machine.fences.way_out import WayOut
from tests.infrastructure.machine.fences.support import (
    WAITED_SECONDS,
    Bench,
    ScriptedKernel,
    bench,
    no_fence,
    script,
    until,
)
from tests.machines import DARWIN_KERNEL, POSIX, needs

pytestmark = needs(POSIX)

ADDRESS = 'echo "Open https://claude.example/oauth/authorize?code=true&x=1"'
KEEPS = 'printf "%0200d" 0 > "$CLAUDE_CONFIG_DIR/.credentials.json"'
DONE = 'echo "Login successful."'


@pytest.fixture
def terminal() -> Iterator[tuple[int, int]]:
    """A terminal of the test's: the side of the user, and the side of the program."""
    theirs, ours = pty.openpty()
    yield theirs, ours
    os.close(theirs)
    os.close(ours)


async def nowhere(pid: int) -> tuple[str, ...]:
    return ()


class Login:
    """One login: the program that answers, and what was shown."""

    def __init__(self, tmp_path: Path, does: str) -> None:
        claude = script(tmp_path / "bin/claude", f'[ "$1 $2" = "auth login" ] || exit 9\n{does}')
        self.sandbox = no_fence(tmp_path / "bin")
        self.kernel = ScriptedKernel()
        self.made: Bench = bench(tmp_path, self.kernel, sandbox=self.sandbox, claude=claude)
        assert self.made.shop.prepare() is None
        self.shown = bytearray()
        self.interrupted = asyncio.Event()

    async def run(
        self,
        keyboard: int,
        *,
        listening: module.Listening = nowhere,
        seconds: float = float("inf"),
    ) -> LoginEnd:
        """Its time is never over, but where a test says so: a Mac with four suites going took
        more than twenty seconds to start a program it had not seen before (2026-12-25)."""
        return await log_in(
            self.made.shop,
            WayOut(9),
            keyboard=keyboard,
            show=self.shown.extend,
            interrupted=self.interrupted,
            listening=listening,
            sandbox=self.sandbox,
            seconds=seconds,
        )


@pytest.mark.parametrize(
    ("does", "outcome"),
    [
        (f"{ADDRESS}; {KEEPS}; {DONE}", Outcome.KEPT),
        (  # a terminal that is drawn again while the user reads: the address is far behind
            f"{ADDRESS}; head -c 60000 /dev/zero | tr '\\0' .; {KEEPS}; {DONE}",
            Outcome.KEPT,
        ),
        (f"{ADDRESS}; {DONE}", Outcome.NO_FILE),
        (
            f'{ADDRESS}; {DONE}; echo "Couldn\'t save your login"',
            Outcome.NOT_KEPT,
        ),
        (
            f'{ADDRESS}; {KEEPS}; {DONE}; echo "Couldn\'t save your login"',
            Outcome.NOT_KEPT,  # the file is there: it is the one of before
        ),
        ("echo 'listen EPERM: operation not permitted'; exit 1", Outcome.NOT_STARTED),
        (f"{ADDRESS}; echo 'Login failed'; exit 1", Outcome.NOT_FINISHED),
        (f"{ADDRESS}; exit 0", Outcome.NOT_FINISHED),
        (f"{ADDRESS}; {KEEPS}; {DONE}; exit 1", Outcome.NOT_FINISHED),
    ],
)
async def test_a_login_ends_in_one_of_five_ways(
    tmp_path: Path, terminal: tuple[int, int], does: str, outcome: Outcome
) -> None:
    ended = await Login(tmp_path, does).run(terminal[1])
    assert (ended.outcome, ended.stopped) == (outcome, None)


async def test_what_is_typed_goes_to_the_program_and_not_to_ela(
    tmp_path: Path, terminal: tuple[int, int]
) -> None:
    login = Login(
        tmp_path,
        f'{ADDRESS}; stty -echo -isig; echo "Paste code here"; read -r code;'
        f'[ "$code" = "a-code" ] && {KEEPS} && {DONE}',
    )
    before = termios.tcgetattr(terminal[1])
    going = asyncio.ensure_future(login.run(terminal[1]))
    await until(lambda: b"Paste code" in login.shown, "the question")
    # Ctrl-C is given back, whatever the program did to it.
    await until(lambda: termios.tcgetattr(terminal[1])[3] & termios.ISIG, "the terminal as it was")
    os.write(terminal[0], b"a-code\n")
    ended = await going
    assert ended.outcome is Outcome.KEPT
    assert b"a-code" not in login.shown and "a-code" not in repr(ended)
    assert termios.tcgetattr(terminal[1]) == before


async def test_an_interrupted_login_is_not_a_login(
    tmp_path: Path, terminal: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "REAP_SECONDS", 0.1)
    login = Login(tmp_path, f"{ADDRESS}; exec sleep 30")
    going = asyncio.ensure_future(login.run(terminal[1]))
    await until(lambda: login.shown, "the address")
    login.interrupted.set()
    ended = await going
    assert ended == LoginEnd(Outcome.NOT_FINISHED, "you interrupted it")


async def test_the_terminal_is_given_back_even_to_who_leaves_twice(
    tmp_path: Path, terminal: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    login = Login(tmp_path, f"{ADDRESS}; stty -echo -isig; echo Ready; exec sleep 30")
    before = termios.tcgetattr(terminal[1])
    ended, ending = module._ended, asyncio.Event()

    async def slowly(process: asyncio.subprocess.Process, grace: float) -> None:
        ending.set()
        try:
            await asyncio.Event().wait()
        finally:
            await ended(process, 0.0)

    monkeypatch.setattr(module, "_ended", slowly)
    going = asyncio.ensure_future(login.run(terminal[1]))
    await until(lambda: b"Ready" in login.shown, "the terminal changed")
    assert termios.tcgetattr(terminal[1]) != before
    going.cancel()
    await until(lambda: ending.is_set() or going.done(), "the end")
    going.cancel()
    with pytest.raises(asyncio.CancelledError):
        await going
    assert termios.tcgetattr(terminal[1]) == before


async def test_a_login_has_an_end(
    tmp_path: Path, terminal: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    login = Login(tmp_path, f"{ADDRESS}; exec sleep 30")
    in_time = module._in_time

    async def once_it_has_asked(seconds: float) -> str:
        await until(lambda: login.shown, "the address")
        return await in_time(seconds)

    monkeypatch.setattr(module, "_in_time", once_it_has_asked)
    ended = await login.run(terminal[1], seconds=0.01)
    assert ended.outcome is Outcome.NOT_FINISHED
    assert ended.stopped == "it was not done in 0 minutes"


async def test_it_ends_if_the_fence_does_not_hold(
    tmp_path: Path, terminal: tuple[int, int]
) -> None:
    login = Login(tmp_path, f"{ADDRESS}; exec sleep 30")
    login.kernel.wrong = {"com.apple.SecurityServer"}
    ended = await login.run(terminal[1])
    assert "com.apple.SecurityServer is open in the fence" in str(ended.stopped)
    assert ended.outcome in (Outcome.NOT_STARTED, Outcome.NOT_FINISHED)


@pytest.mark.parametrize("where", ["*:4100", "192.168.1.20:4100", "[::]:4100"])
async def test_it_ends_if_the_program_listens_beyond_this_mac(
    tmp_path: Path, terminal: tuple[int, int], where: str
) -> None:
    asked = 0

    async def listening(pid: int) -> tuple[str, ...]:
        nonlocal asked
        asked += 1
        return ("127.0.0.1:4100", "[::1]:4100") if asked == 1 else ("127.0.0.1:4100", where)

    login = Login(tmp_path, f"{ADDRESS}; exec sleep 30")
    ended = await login.run(terminal[1], listening=listening)
    assert ended.stopped == "it was listening beyond this Mac"
    assert asked == 2


async def test_a_login_nobody_can_look_at_is_stopped(
    tmp_path: Path, terminal: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kernel cannot tell the ports of this Mac apart from the others: it is ELA that looks.
    When the program that looks does not answer, nobody is looking, and the login does not go on.
    The first look waits for the address, with all the time it wants; only the second is short."""
    monkeypatch.setattr(module, "LOOKED_SECONDS", WAITED_SECONDS + 10)
    login = Login(tmp_path, f"{ADDRESS}; exec sleep 60")
    looked = 0

    async def nobody_the_second_time(pid: int) -> tuple[str, ...]:
        nonlocal looked
        looked += 1
        if looked > 1:
            await asyncio.Event().wait()
        await until(lambda: b"https://" in login.shown, "the address")
        monkeypatch.setattr(module, "LOOKED_SECONDS", 0.01)
        return ()

    ended = await login.run(terminal[1], listening=nobody_the_second_time)
    assert ended == LoginEnd(Outcome.NOT_FINISHED, "nobody could say where it was listening")
    assert looked == 2


async def test_the_program_that_looks_does_not_outlive_the_look(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    looking = tmp_path / "looking"
    written = f"echo $$ > {looking}.new; mv {looking}.new {looking}"  # whole, when it is there
    lsof = script(tmp_path / "lsof", f"{written}; exec sleep 60")
    monkeypatch.setattr(module, "LSOF", str(lsof))
    going = asyncio.ensure_future(module._listening(7))
    await until(looking.exists, "the program that looks")
    going.cancel()
    with pytest.raises(asyncio.CancelledError):
        await going
    pid = int(looking.read_text(encoding="utf-8"))

    def gone() -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        return False

    await until(gone, "its end")


async def test_where_a_program_listens_is_read_from_the_system(
    tmp_path: Path, terminal: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer of ``lsof`` as it writes it, on any system."""
    said = "p7\\nf3\\nn127.0.0.1:4100\\nf4\\nn*:4200\\n"
    monkeypatch.setattr(module, "LSOF", str(script(tmp_path / "lsof", f"printf '{said}'")))
    assert await module._listening(7) == ("127.0.0.1:4100", "*:4200")


@needs(DARWIN_KERNEL)
async def test_and_the_system_says_it_of_a_real_listener() -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        assert f"127.0.0.1:{port}" in await module._listening(os.getpid())


async def test_a_program_that_is_gone_already_is_not_killed_again() -> None:
    process = await asyncio.create_subprocess_exec("/bin/sh", "-c", "sleep 30")
    os.kill(process.pid, signal.SIGKILL)
    await module._ended(process, 5.0)
    assert process.returncode == -signal.SIGKILL


def test_the_trouble_is_told_without_the_address_and_without_a_code() -> None:
    said = (
        b"Open https://claude.example/oauth/authorize?code=true\r\n"
        b"Login failed: https://claude.example/x?token=1 refused \x1b[31m"
        b"FALSEFALSEFALSEFALSEFALSEFALSE\r\n"
        b"all well\n"
    )
    assert module._trouble(said) == ("Login failed: <address> refused […",)


def test_a_file_with_no_login_in_it_is_not_a_login(tmp_path: Path) -> None:
    assert not is_kept(tmp_path)
    (tmp_path / ".credentials.json").write_text("{}", encoding="utf-8")
    assert not is_kept(tmp_path)
    (tmp_path / ".credentials.json").write_text("x" * 200, encoding="utf-8")
    assert is_kept(tmp_path)


def test_when_the_login_was_written_is_the_hour_of_its_file(tmp_path: Path) -> None:
    written, login = datetime(2026, 12, 26, 9, tzinfo=UTC), tmp_path / ".credentials.json"
    assert kept_at(tmp_path) is None
    login.write_text("{}", encoding="utf-8")
    assert kept_at(tmp_path) is None
    login.write_text("x" * 200, encoding="utf-8")
    login.chmod(0)  # the hour is the folder's to say: nobody opens the file
    os.utime(login, (written.timestamp(), written.timestamp()))
    assert kept_at(tmp_path) == written


# --- leaving it (decision 123) --------------------------------------------------------------

LEFT = 'echo "Successfully logged out from your Anthropic account."'
UNSURE = (
    "echo \"Logged out on this computer, but Anthropic didn't confirm the login was revoked. It may"
    ' still work until you revoke it at https://claude.ai/settings/claude-code"'
)
"""The two sentences of Claude Code, word for word (measured on 2026-12-26 with 2.1.358)."""
CLEARS = 'rm -f "$CLAUDE_CONFIG_DIR/.credentials.json"'


@pytest.mark.parametrize(
    ("does", "outcome"),
    [
        (f"{CLEARS}; {LEFT}", LogoutOutcome.CONFIRMED),
        (f"{CLEARS}; {UNSURE}", LogoutOutcome.NOT_CONFIRMED),
        (CLEARS, LogoutOutcome.NOT_CONFIRMED),  # it said nothing: nobody confirmed anything
        (f"{CLEARS}; {LEFT}; exit 1", LogoutOutcome.NOT_CONFIRMED),
        (LEFT, LogoutOutcome.NOT_DONE),  # the file is what says it
        ('echo "Couldn\'t finish logging out."; exit 1', LogoutOutcome.NOT_DONE),
    ],
)
async def test_a_logout_is_what_the_file_and_the_provider_say(
    tmp_path: Path, does: str, outcome: LogoutOutcome
) -> None:
    made = leaving(tmp_path, does)
    ended = await log_out(made.shop, WayOut(9), sandbox=no_fence(tmp_path / "bin"))
    assert ended.outcome is outcome
    assert is_kept(made.places.configuration) is (outcome is LogoutOutcome.NOT_DONE)


async def test_where_there_is_no_login_nobody_is_asked_to_leave_one(tmp_path: Path) -> None:
    """Claude Code says «successfully logged out» of nothing, too: ELA does not repeat it."""
    made = leaving(tmp_path, f"touch {tmp_path / 'asked'}; {LEFT}")
    made.login("{}")
    ended = await log_out(made.shop, WayOut(9), sandbox=no_fence(tmp_path / "bin"))
    assert ended == LogoutEnd(LogoutOutcome.NO_LOGIN)
    assert not (tmp_path / "asked").exists()


async def test_a_logout_has_an_end_and_leaves_nobody_behind(tmp_path: Path) -> None:
    made = leaving(tmp_path, f"echo $$ > {tmp_path / 'pid'}; exec sleep 60")
    going = asyncio.ensure_future(
        log_out(made.shop, WayOut(9), sandbox=no_fence(tmp_path / "bin"), seconds=0.5)
    )
    ended = await going
    assert ended.outcome is LogoutOutcome.NOT_DONE and "did not answer" in str(ended.why)
    pid = tmp_path / "pid"
    if pid.exists():  # it may have been ended before its first line
        with pytest.raises(ProcessLookupError):
            os.kill(int(pid.read_text(encoding="utf-8")), 0)


async def test_what_a_logout_says_of_trouble_carries_no_code(tmp_path: Path) -> None:
    made = leaving(tmp_path, "echo 'failed: FALSEFALSEFALSEFALSEFALSEFALSE'; exit 1")
    ended = await log_out(made.shop, WayOut(9), sandbox=no_fence(tmp_path / "bin"))
    assert ended.said == ("failed: …",)


def leaving(tmp_path: Path, does: str) -> Bench:
    """A login that is kept, and a program that is asked to leave it."""
    asked = '[ "$1 $2" = "auth logout" ] || exit 9; [ -t 0 ] && exit 8'
    claude = script(tmp_path / "bin/claude", f"{asked}\n{does}")
    made = bench(tmp_path, ScriptedKernel(), sandbox=no_fence(tmp_path / "bin"), claude=claude)
    assert made.shop.prepare() is None
    made.login()
    return made
