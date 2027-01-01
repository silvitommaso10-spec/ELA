"""``scripts/misura_m13_11.py`` on a real Windows: what only Windows answers, read as the script
reads it (SPEC of M13.11, «Test previsti — dello script», the last line).

On the line of the job ``node-windows`` — no Smart App Control there, and no browser —: the
registry, ``Get-MpComputerStatus``, ``Get-AuthenticodeSignature``, ``Win32_Process``, ``Get-Acl``,
the two PowerShells of B3, and the adapters of today built on Windows (A3.0). **They assert only
that the script reads them**: what they say on Tommaso's PC is the measure's, not the job's. Every
launch the script does here is named with ``script_may``, its program and its arguments exact —
the scripts of PowerShell are constants, and what they read goes on stdin — (M13.17b; criterion 5
of the SPEC's first part). Everything else of the script is tested on fakes, in
``tests/scripts/test_misura_m13_11.py``.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path
from typing import Any, Final

from tests import machines
from tests.awaited import lasts
from tests.script_fences import Named
from tests.scripts.test_misura_m13_11 import script, the_fake_node_says_who_it_is

pytestmark = machines.needs(
    machines.WINDOWS, why="winreg, PowerShell and Win32_Process are Windows's"
)

STATUSES = frozenset(
    {
        "Valid",
        "UnknownError",
        "NotSigned",
        "HashMismatch",
        "NotTrusted",
        "NotSupportedFileFormat",
        "Incompatible",
    }
)
"""The values of ``SignatureStatus`` that ``Get-AuthenticodeSignature`` gives."""
READING = (
    "Windows read through powershell.exe as ELA starts its own: a constant script, reading only"
)


def powershell(script_text: str) -> tuple[str, ...]:
    """The launch of ``powershell.exe`` the script does to run ``script_text``, exactly."""
    measure = script()
    return (
        measure.POWERSHELL,
        "-NoProfile",
        "-NonInteractive",
        "-EncodedCommand",
        measure.encoded(script_text),
    )


def test_the_registry_answers_the_smart_app_control_or_says_why_not() -> None:
    found = script().Pc().registry_sac()
    assert isinstance(found, int | script().Failure), found


def test_get_mpcomputerstatus_is_read_or_says_why_not(script_may: Named) -> None:
    script_may.launch(*powershell(script().DEFENDER_SAC), why=READING)
    found = script().Pc().defender_sac()
    assert isinstance(found, str | script().Failure), found


def test_win32_process_knows_this_process_and_its_parent(script_may: Named) -> None:
    script_may.launch(*powershell(script().PROCESSES), why=READING)
    table = script().Pc().processes()

    assert not isinstance(table, script().Failure), table
    row = table[os.getpid()]
    assert row.parent == os.getppid()
    assert row.name.lower().endswith(".exe")
    assert isinstance(row.birth, int), row


def test_the_signature_the_size_and_the_digest_of_a_file_are_read(script_may: Named) -> None:
    script_may.launch(*powershell(script().FILE_FACTS), why=READING)
    path = Path(sys.executable)
    facts = script().Pc().file_facts([path])

    assert not isinstance(facts, script().Failure), facts
    read = facts[path]
    assert read.status in STATUSES, read
    assert read.size == path.stat().st_size
    assert read.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_dacl_of_a_folder_made_with_mkdir_0700_is_read_as_protected(
    script_may: Named, tmp_path: Path
) -> None:
    script_may.launch(*powershell(script().READ_SDDL), why=READING)
    folder = tmp_path / "a4-modo"
    folder.mkdir(mode=0o700)
    descriptor = script().Pc().sddl(folder)

    assert not isinstance(descriptor, script().Failure), descriptor
    assert script().protected(descriptor), script().dacl_shown(descriptor)


def test_the_check_of_the_folder_of_the_profile_answers_on_windows(tmp_path: Path) -> None:
    folder = tmp_path / "a4-modo"
    folder.mkdir(mode=0o700)
    mode, said = script().Pc().folder_check(folder)
    assert len(mode) == 4 and said


def test_the_adapters_of_today_answer_what_difference_7_reads(tmp_path: Path) -> None:
    answers = script().Pc().adapters_installed(tmp_path / "ms-playwright")
    assert answers == script().EXPECTED_ADAPTERS
    assert "PLAYWRIGHT_BROWSERS_PATH" not in os.environ


class WhatAShellGave(UserWarning):
    """What a shell of the runner gave in B3, said in the summary of the warnings: the job's ``-ra``
    does not show what a test that passes printed, and a print of a worker of ``xdist`` does not
    reach the log (answer 61 (b))."""


def test_what_each_powershell_gives_through_the_pipe_is_read(
    script_may: Named, tmp_path: Path
) -> None:
    """**It asserts that the script reads, not what it reads**: on 2026-11-20 this test asserted
    the line whole in every shell — the measure's answer, not the job's —, and Windows
    PowerShell 5.1 of the runner gave it with a BOM in front (answers 61 (b) and 62)."""
    measure = script()
    shells = {name: where for name, where in measure.Pc().shells().items() if where is not None}
    assert "powershell.exe" in shells, shells
    first, second = tmp_path / "primo.py", tmp_path / "secondo.py"
    first.write_text(measure.FIRST, encoding="utf-8")
    second.write_text(measure.SECOND, encoding="utf-8")
    launches = {}
    for name, where in shells.items():
        out = tmp_path / f"tubo-{Path(name).stem}.bin"
        argv = measure.pipe_argv(str(where), sys.executable, str(first), str(second), str(out))
        script_may.launch(
            *argv, why="B3: two programs of the test's in place of bw and ELA, never a real key"
        )
        launches[name] = (argv, out)

    for name, (argv, out) in launches.items():
        ran = measure.Pc().run(argv, env=measure.without_module_path(os.environ), timeout=120.0)
        received = out.read_bytes() if out.exists() else None
        piped = measure.read_pipe(received)
        version = measure.first_line(ran.out, 40) or "?"
        warnings.warn(WhatAShellGave(f"B3 {name} {version}: {piped}"), stacklevel=1)
        assert ran.code == 0, (name, ran.err)
        assert received, (name, "the second program received nothing")
        assert piped.size == len(received), (name, piped)
        assert piped.shape in measure.SHAPES, (name, piped)


# --- part C (decision 212): what only Windows answers, read as the script reads it ---------------

PING: Final = r"C:\Windows\System32\PING.EXE"
"""A program of the system that stays a minute and then ends by itself: the process the job, the
suspension and the termination are tried on. Never the venv's ``python.exe``, which is a launcher
with the interpreter as its child (ADR 0040 §5)."""


def a_minute_of_ping() -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [PING, "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def test_win32_process_gives_the_type_of_each_process(script_may: Named) -> None:
    """``--type=`` is read inside PowerShell; this process has none."""
    script_may.launch(*powershell(script().PROCESS_TYPES), why=READING)
    table = script().Pc()._typed()

    assert not isinstance(table, script().Failure), table
    row = table[os.getpid()]
    assert row.parent == os.getppid()
    assert row.name.lower().endswith(".exe") and row.kind == "" and row.sub == ""
    assert isinstance(row.birth, int), row


def test_the_token_of_this_process_is_read() -> None:
    token = script().Windows().token(os.getpid())

    assert isinstance(token, script().Token), token
    assert token.integrity >= 0x2000 and not token.restricted and not token.appcontainer


def test_a_job_of_the_script_holds_a_process_and_ends_it() -> None:
    windows = script().Windows()
    child = a_minute_of_ping()
    job = windows.job()
    try:
        assert not isinstance(job, script().Failure), job
        assert windows.assign(job, child.pid) is None
        assert windows.contains(job, child.pid) is True
        assert windows.end_job(job) is None
        assert child.wait(10.0) is not None
    finally:
        if not isinstance(job, script().Failure):
            windows.close(job)
        if child.poll() is None:
            child.kill()
            child.wait(10.0)


def ping_member(child: subprocess.Popen[bytes]) -> Any:
    """PING.EXE as the photograph of the script sees it: number, name and birth, from
    ``Win32_Process``; and the birth of this process, which launched it."""
    table = script().Pc().processes()
    assert not isinstance(table, script().Failure), table
    row, parent = table[child.pid], table[os.getpid()]
    assert isinstance(row.birth, int) and isinstance(parent.birth, int), (row, parent)
    assert row.birth >= parent.birth, (row, parent)
    return script().Member(child.pid, row.name, row.birth)


def test_the_birth_of_ping_is_a_number_and_not_before_its_launcher(script_may: Named) -> None:
    """Decision 230 (e): the birth is read as a number, and PING.EXE was not born before the
    process that launched it."""
    script_may.launch(*powershell(script().PROCESSES), why=READING)
    child = a_minute_of_ping()
    try:
        ping_member(child)
    finally:
        child.kill()
        child.wait(10.0)


def test_a_verified_member_is_suspended_and_terminated(script_may: Named) -> None:
    """Decision 230 (b): the act rereads the process through the handle it acts on — the name and
    the birth from the kernel — and they are those of the photograph."""
    script_may.launch(*powershell(script().PROCESSES), why=READING)
    windows = script().Windows()
    child = a_minute_of_ping()
    try:
        member = ping_member(child)
        assert windows.act(member, "suspend") is None
        assert windows.act(member, "terminate") is None
        assert child.wait(10.0) is not None
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(10.0)


def test_a_member_that_ended_by_itself_is_gone_and_not_left_alone(script_may: Named) -> None:
    """The second re-read: a member that ended between the photograph and the act — here killed by
    the test, its handle still held by ``Popen``, so that its number is not reused — is gone: to
    terminate it nothing is left to do, and to suspend it, «già finito da sé»."""
    script_may.launch(*powershell(script().PROCESSES), why=READING)
    windows = script().Windows()
    child = a_minute_of_ping()
    try:
        member = ping_member(child)
    finally:
        child.kill()
        child.wait(10.0)
    assert windows.act(member, "terminate") is None
    assert windows.act(member, "suspend") == script().Windows.ENDED


CMD: Final = r"C:\Windows\System32\cmd.exe"


def test_a_child_that_overstays_ends_with_its_tree_member_by_member(script_may: Named) -> None:
    """The re-read of decision 230: a child of the script's past its time ends with its tree by
    parentage and birth, each verified member by itself, the last born first — the ``PING.EXE`` that
    ``cmd.exe`` started too, not the child alone —, and nothing was left alone."""
    argv = (CMD, "/d", "/c", PING, "-n", "60", "127.0.0.1")
    script_may.launch(*argv, why="a child of the script's with a child of its own, past its time")
    script_may.launch(*powershell(script().PROCESSES), why=READING)
    pc = script().Pc()
    windows = pc._windows()
    acted: list[Any] = []
    act = windows.act

    def recorded(member: Any, how: str) -> str | None:
        acted.append(member)
        return act(member, how)

    windows.act = recorded  # type: ignore[method-assign]
    ran = pc.run(list(argv), timeout=5.0)

    assert ran.timed_out
    names = [one.name.lower() for one in acted]
    assert "ping.exe" in names and "cmd.exe" in names, names
    assert names.index("ping.exe") < names.index("cmd.exe"), names
    assert pc.left_alone() == ()
    table = pc.processes()
    assert not isinstance(table, script().Failure), table
    assert script().still(acted, table) == ()


def test_a_member_with_another_birth_is_left_alone(script_may: Named) -> None:
    """Decision 230 (b): a number another process took — here, the same process with a birth that
    is not its own — is not suspended nor terminated."""
    script_may.launch(*powershell(script().PROCESSES), why=READING)
    windows = script().Windows()
    child = a_minute_of_ping()
    try:
        member = ping_member(child)
        other = member._replace(birth=member.birth - 10_000_000)
        assert windows.act(other, "terminate") == "non è più lui: un altro nome o un'altra nascita"
        assert windows.act(other, "suspend") == "non è più lui: un altro nome o un'altra nascita"
        assert child.poll() is None
    finally:
        child.kill()
        child.wait(10.0)


def test_the_restart_manager_says_who_holds_a_file(tmp_path: Path) -> None:
    windows = script().Windows()
    held = tmp_path / "lockfile"
    with held.open("wb"):
        holders = windows.holders(held)
        assert not isinstance(holders, script().Failure), holders
        assert os.getpid() in [pid for pid, _ in holders]
    assert windows.holders(held) == ()


class WhatTheChannelGave(UserWarning):
    """What the named pipe of C5 gave on the runner, said in the summary of the warnings."""


def test_the_named_pipe_of_the_script_is_read() -> None:
    """**It asserts that the script reads**, and the two things the pipe makes certain on any
    Windows: the line of the same process arrives whole, and a second client of a pipe of one
    instance is refused. What the network is told is the PC's to say."""
    measure = script()
    line = measure.KEY_LINE.encode("ascii")
    channel = measure.Windows().channel(line)
    warnings.warn(WhatTheChannelGave(f"C5: {channel}"), stacklevel=1)

    assert channel.made is None, channel.made
    assert channel.received == line
    assert channel.second.startswith("rifiutato"), channel.second
    assert channel.remote != "connesso"
    assert isinstance(channel.dacl, str) and channel.dacl.startswith("D:"), channel.dacl


def test_the_pc_is_kept_awake_and_let_sleep_again() -> None:
    windows = script().Windows()
    assert windows.awake(True) is None
    assert windows.awake(False) is None


def test_the_clock_that_does_not_count_a_sleep_goes_on() -> None:
    windows = script().Windows()
    first = windows.unbiased()
    time.sleep(lasts(0.2, "the clock of Windows is what is read, and more only moves it more"))
    assert windows.unbiased() - first >= 0.1


def test_the_fake_node_starts_and_says_who_it_is_on_windows(
    tmp_path: Path, script_may: Named
) -> None:
    """Decision 245 (d), on the runner — where the interpreter of the venv is a launcher, and
    ``Windows`` is built: the fake node launched for real through the script's own launch, up to
    «dice chi è», and ended by the end of its stdin before «vai»: no job, no driver, no browser."""
    the_fake_node_says_who_it_is(tmp_path, script_may)


def test_the_close_of_d1_ends_a_tree_member_by_member_and_verifies_it(script_may: Named) -> None:
    """D1's close (decision 246) on a child with a child of its own — ``cmd.exe`` and ``PING.EXE``,
    launched by the test —: each verified member terminated by itself, the last born first, then
    the child on its handle, and a reading that verifies nothing of the tree is alive."""
    script_may.launch(*powershell(script().PROCESSES), why=READING)
    pc = script().Pc()
    child = subprocess.Popen(
        [CMD, "/d", "/c", PING, "-n", "60", "127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        started = time.monotonic()
        while time.monotonic() - started < 20.0:
            table = pc.processes()
            assert not isinstance(table, script().Failure), table
            if any(row.parent == child.pid for row in table.values()):
                break
        closed = pc._closed_tree(child, ())
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(10.0)

    names = sorted(one.name.lower() for one in closed.tree)
    assert names == ["cmd.exe", "ping.exe"], names
    assert closed.alone == () and closed.unread_final == ""
    assert closed.remaining == ()


def test_the_title_of_a_visible_window_of_a_process_is_read() -> None:
    """E1 (decision 270): ``Windows.titles`` reads the text of the visible top-level windows of the
    processes it is given — here a window of the test's own process, made with the system's class
    ``STATIC`` and taken away after; a window of another process is not said."""
    import ctypes
    from ctypes import wintypes

    user = ctypes.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
    user.CreateWindowExW.argtypes = [
        wintypes.DWORD,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.DWORD,
        *[ctypes.c_int] * 4,
        wintypes.HWND,
        wintypes.HMENU,
        wintypes.HINSTANCE,
        ctypes.c_void_p,
    ]
    user.CreateWindowExW.restype = wintypes.HWND
    user.DestroyWindow.argtypes = [wintypes.HWND]
    visible, overlapped = 0x10000000, 0x00CF0000
    title = "ELA misura M13.11 — una finestra di prova"
    window = user.CreateWindowExW(
        0, "STATIC", title, visible | overlapped, 0, 0, 200, 100, None, None, None, None
    )
    assert window, ctypes.get_last_error()  # type: ignore[attr-defined]
    try:
        windows = script().Windows()
        mine = windows.titles([os.getpid()])
        assert not isinstance(mine, script().Failure), mine
        assert title in mine
        assert title not in windows.titles([os.getppid()])
    finally:
        user.DestroyWindow(window)
