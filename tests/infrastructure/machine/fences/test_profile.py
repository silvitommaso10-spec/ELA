"""The text of a fence: closed first, opened by name, refused last, and the mark as the last line
(M14.7, ADR 0083 §1). Whether the kernel applies it is in ``test_on_the_kernel.py``."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences import profile as module
from ela.infrastructure.machine.fences.profile import Fence, FenceKind, profile

HEX = "0123456789abcdef" * 2
COPY, SCRATCH = Path("/h/p/copy"), Path("/h/p/scratch")
CONFIGURATION, STAND_IN = Path("/h/claude"), Path("/h/tools/security")


def fence(kind: FenceKind, **changed: object) -> Fence:
    """A right fence of ``kind``, with what it must have."""
    has: dict[str, object] = {}
    if kind in (FenceKind.HANDS, FenceKind.SERVER):
        has = {"writes": (COPY, SCRATCH), "copy": COPY, "closed": (Path("/h"),)}
    if kind is FenceKind.SERVER:
        has["trial_ports"] = (4300,)
    if kind in (FenceKind.HEAD, FenceKind.LOGIN):
        has = {"configuration": CONFIGURATION, "stand_in": STAND_IN, "proxy": 4100}
        has["writes"] = (CONFIGURATION,)
    if kind is FenceKind.LOGIN:
        has["terminal"] = Path("/dev/ttys004")
    if kind is FenceKind.FETCH:
        has = {"proxy": 4100, "writes": (Path("/h/p/fetched"),)}
    return Fence(kind, f"ela.fence.{kind}.{HEX}", **{**has, **changed})  # type: ignore[arg-type]


@pytest.mark.parametrize("kind", FenceKind)
def test_a_fence_is_closed_first_and_carries_its_mark_last(kind: FenceKind) -> None:
    lines = profile(fence(kind)).splitlines()
    assert lines[:2] == ["(version 1)", "(deny default)"]
    assert lines[-1] == f'(allow mach-lookup (global-name "ela.fence.{kind}.{HEX}"))'
    assert "".join(lines).count(HEX) == 1


@pytest.mark.parametrize("kind", FenceKind)
def test_no_fence_writes_who_may_do_what_to_a_file(kind: FenceKind) -> None:
    """The last word on a file: it comes after every permission to write one."""
    assert profile(fence(kind)).splitlines()[-2] == "(deny file-write-acl)"


@pytest.mark.parametrize("kind", FenceKind)
def test_no_fence_is_opened_with_a_word_for_everything(kind: FenceKind) -> None:
    text = profile(fence(kind))
    for word in ("allow default", "allow file*", "allow network*", '(subpath "/")', "/var/folders"):
        assert word not in text
    bare = set(re.findall(r"\(allow ([a-z*-]+)\)", text))
    assert bare == {"process-fork", "sysctl-read", "ipc-posix-sem", "pseudo-tty"}


def test_only_the_server_and_the_login_may_listen() -> None:
    """And the trial port is reached by who tries it, and by nobody else."""
    tries = (FenceKind.HANDS, FenceKind.SERVER, FenceKind.PREVIEW)
    for kind in FenceKind:
        text = profile(fence(kind, **({"trial_ports": (4300,)} if kind in tries else {})))
        listens = "network-inbound" in text
        assert listens is (kind in (FenceKind.SERVER, FenceKind.LOGIN)), kind
        assert ('(remote tcp "localhost:4300")' in text) is (kind in tries), kind
    for kind in (FenceKind.HANDS, FenceKind.PREVIEW):
        assert "remote ip" not in profile(fence(kind))


def test_the_server_has_what_the_hands_have_and_one_port_to_listen_on() -> None:
    hands = profile(fence(FenceKind.HANDS, trial_ports=(4300,))).splitlines()
    server = profile(fence(FenceKind.SERVER)).splitlines()
    more = [line for line in server if line not in hands]
    assert more == [
        '(allow network-bind network-inbound (local tcp "localhost:4300"))',
        f'(allow mach-lookup (global-name "ela.fence.server.{HEX}"))',
    ]
    assert [line for line in hands if line not in server] == [
        f'(allow mach-lookup (global-name "ela.fence.hands.{HEX}"))'
    ]


def test_the_proxy_is_the_only_way_out_and_only_where_it_is() -> None:
    for kind in FenceKind:
        text = profile(fence(kind))
        there = "localhost:4100" in text
        assert there is (kind in (FenceKind.HEAD, FenceKind.LOGIN, FenceKind.FETCH)), kind


def test_the_refusals_of_ela_s_places_come_after_every_permission_of_a_file() -> None:
    lines = profile(fence(FenceKind.HANDS)).splitlines()
    refusal = next(at for at, line in enumerate(lines) if "(require-not" in line)
    after = [line for line in lines[refusal + 1 :] if line.startswith("(allow")]
    assert [line.split(" ")[1] for line in after] == ["file-test-existence", "mach-lookup"]


def test_the_session_s_settings_are_refused_where_its_login_is_written() -> None:
    text = profile(fence(FenceKind.HEAD))
    refused = next(line for line in text.splitlines() if "settings.json" in line)
    assert refused.startswith("(deny file-write*")
    for name in ("settings.local.json", "CLAUDE.md", "hooks", "plugins", "skills", "agents"):
        assert f'"{CONFIGURATION}/{name}"' in refused


def test_the_hands_never_start_what_leads_out() -> None:
    last = [line for line in profile(fence(FenceKind.HANDS)).splitlines() if "process-exec" in line]
    assert last[-1].startswith("(deny process-exec* ")
    for name in ("/usr/bin/security", "/usr/bin/osascript", "/bin/launchctl", "/usr/bin/sudo"):
        assert f'(literal "{name}")' in last[-1]


@pytest.mark.parametrize("letters", ["head", "HEAD", "Head", "hEaD.lock"])
def test_the_name_of_a_repository_is_refused_in_every_spelling(letters: str) -> None:
    pattern = re.compile(module._HEAD_FILE)
    assert pattern.search(f"/h/p/copy/src/{letters}")


@pytest.mark.parametrize("name", ["head.js", "header", "HEAD.md", "ahead"])
def test_a_name_that_only_looks_like_it_is_not(name: str) -> None:
    assert re.search(module._HEAD_FILE, f"/h/p/copy/{name}") is None


def test_the_letters_the_volume_folds_are_folded_here_too() -> None:
    servers = re.compile(module._SERVERS)
    assert servers.search("/h/p/copy/.mcp.j\u017fon")
    assert servers.search("/h/p/copy/.MCP.JSON")
    assert module._any_case("k") == "([kK]|\u212a)"


def test_no_string_of_a_profile_is_longer_than_the_kernel_s_reader_takes() -> None:
    """Measured on 2026-12-25: past a thousand characters ``sandbox-exec`` says «Error reading
    string», and a project in a folder with a long name did not start."""
    long = Path("/h.a+b/" + "x" * 200 + "/" + "y" * 200)
    hands = fence(FenceKind.HANDS, writes=(long / "copy",), copy=long / "copy")
    strings = re.findall(r'"([^"]*)"', profile(hands))
    assert max(len(one) for one in strings) < 900


@pytest.mark.parametrize(
    "path",
    [
        "relative/one",
        "/h/../etc",
        '/h/a"b',
        "/h/a\\b",
        "/h/a\nb",
        "/h/a\u200bb",
        "/h/a^b",
        "/h/" + "x" * 500,
    ],
)
def test_a_path_a_profile_cannot_carry_makes_no_fence(path: str) -> None:
    with pytest.raises(ValueError, match="a path of a fence"):
        fence(FenceKind.JUDGE, reads=(Path(path),))


@pytest.mark.parametrize(
    "mark", ["", "ela.fence.head", f"ela.fence.head.{HEX}", f"ela.fence.judge.{HEX}0", 'x")(allow']
)
def test_a_mark_that_is_not_this_fence_s_makes_no_fence(mark: str) -> None:
    with pytest.raises(ValueError, match="the mark of a judge fence"):
        replace(fence(FenceKind.JUDGE), mark=mark)


@pytest.mark.parametrize(
    ("kind", "changed", "why"),
    [
        (FenceKind.JUDGE, {"copy": COPY}, "does not have a copy"),
        (FenceKind.HANDS, {"copy": None}, "needs a copy"),
        (FenceKind.HANDS, {"writes": (SCRATCH,)}, "one of the folders the hands write"),
        (FenceKind.HANDS, {"proxy": 4100}, "does not have the proxy"),
        (FenceKind.PREVIEW, {"proxy": 4100}, "does not have the proxy"),
        (FenceKind.HEAD, {"proxy": None}, "needs the proxy"),
        (FenceKind.HEAD, {"stand_in": None}, "needs a stand-in"),
        (FenceKind.HEAD, {"configuration": None}, "needs a configuration"),
        (FenceKind.HEAD, {"terminal": Path("/dev/ttys001")}, "does not have a terminal"),
        (FenceKind.HEAD, {"trial_ports": (4300,)}, "does not have trial ports"),
        (FenceKind.LOGIN, {"terminal": None}, "needs a terminal"),
        (FenceKind.SERVER, {"trial_ports": ()}, "needs trial ports"),
        (FenceKind.SERVER, {"copy": None}, "needs a copy"),
        (FenceKind.SERVER, {"proxy": 4100}, "does not have the proxy"),
    ],
)
def test_a_fence_that_mixes_two_trades_is_not_made(
    kind: FenceKind, changed: dict[str, object], why: str
) -> None:
    with pytest.raises(ValueError, match=why):
        fence(kind, **changed)


def test_what_only_one_trade_has_is_written_for_it() -> None:
    for kind in FenceKind:
        text = profile(fence(kind))
        browser = ("org[.]chromium", '"IOPMrootDomain"', '"RootDomainUserClient"')
        assert [one in text for one in browser] == [kind is FenceKind.PREVIEW] * 3
        assert text.count("(allow iokit") == (2 if kind is FenceKind.PREVIEW else 0)
    archive = profile(fence(FenceKind.ARCHIVE, proxy=4100, writes=(Path("/h/a"),)))
    assert '(remote tcp "localhost:4100")' in archive
    assert "/dev/ttys004" in profile(fence(FenceKind.LOGIN))


@pytest.mark.parametrize("kind", FenceKind)
@pytest.mark.parametrize("version", [3, 4])
def test_the_openssl_of_homebrew_is_configured_where_a_project_is_built(
    version: int, kind: FenceKind
) -> None:
    """Homebrew's node does not start without the configuration of the OpenSSL it was built with,
    and on the runner of the CI that was the fourth (2026-12-25). By name, and nothing beside it:
    the rest of that folder is the configuration of the user's own servers."""
    text = profile(fence(kind))
    built_with = kind in (FenceKind.HANDS, FenceKind.SERVER, FenceKind.FETCH)
    assert (f'(subpath "/opt/homebrew/etc/openssl@{version}")' in text) is built_with
    assert '(subpath "/opt/homebrew/etc")' not in text
