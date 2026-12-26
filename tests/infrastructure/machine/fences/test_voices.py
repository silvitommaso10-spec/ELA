"""The questions ELA asks of a fence before it trusts it (M14.7, decision 5; ADR 0083 §2)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ela.infrastructure.machine.fences.profile import Fence, FenceKind
from ela.infrastructure.machine.fences.voices import must_be_open, must_be_shut

HEX = "0" * 32


def home(root: Path) -> Path:
    for name in (".ssh", ".claude", ".ela/copy/.git/hooks", ".ela/tools"):
        (root / name).mkdir(parents=True)
    (root / ".ela/copy/.git/config").write_text("", encoding="utf-8")
    return root


def hands(root: Path) -> Fence:
    copy = root / ".ela/copy"
    mark = f"ela.fence.hands.{HEX}"
    return Fence(FenceKind.HANDS, mark, writes=(copy,), copy=copy, closed=(root / ".ela",))


def test_every_voice_of_the_decision_has_a_question(tmp_path: Path) -> None:
    root = home(tmp_path.resolve())
    asked = set(must_be_shut(hands(root), root))
    for question in (
        ("file-write-data", "path", str(root)),  # (i) it writes only in its places
        ("file-read-data", "path", str(root / ".ssh")),  # (ii) it reads nothing of the home
        ("file-read-data", "path", str(root / ".ela")),  # (iii) nor of ELA
        ("network-outbound", "any", ""),  # (iii) it reaches no program of this Mac
        ("mach-lookup", "name", "com.apple.SecurityServer"),  # (iv) no credential
        ("process-exec*", "path", "/usr/bin/security"),
        ("file-write-data", "path", str(root / ".ela/copy/.git/config")),  # (v) nothing for later
        ("file-write-data", "path", str(root / ".ela/copy/.git/hooks")),
        ("file-write-data", "path", "/dev/tty"),
    ):
        assert question in asked


def test_nothing_is_asked_about_a_place_that_is_not_there(tmp_path: Path) -> None:
    """The kernel says «no» to everybody about a path that is not there: a question that cannot
    fail (measured on 2026-12-25)."""
    root = home(tmp_path.resolve())
    asked = must_be_shut(hands(root), root)
    paths = [Path(what) for operation, kind, what in asked if operation.startswith("file")]
    assert paths and all(path.exists() for path in paths if path != Path("/dev/tty"))
    assert not any(path.name in (".netrc", "Documents") for path in paths)
    (root / ".ela/copy/.git").rename(root / ".ela/elsewhere")  # a copy that is still to be made
    without = must_be_shut(hands(root), root)
    assert {one for one in asked if one not in without} == {
        ("file-write-data", "path", str(root / ".ela/copy/.git" / name))
        for name in ("", "config", "hooks")
    }


def test_a_fence_shut_on_everything_is_not_a_good_one(tmp_path: Path) -> None:
    root = home(tmp_path.resolve())
    assert must_be_open(hands(root)) == (("file-read-data", "path", str(root / ".ela/copy")),)
    head = Fence(
        FenceKind.LOGIN,
        f"ela.fence.login.{HEX}",
        writes=(root / ".ela/claude",),
        reads=(root / ".ela/void",),
        programs=(Path("/usr/bin/true"),),
        configuration=root / ".ela/claude",
        stand_in=root / ".ela/tools/security",
        proxy=4100,
        terminal=Path("/dev/ttys001"),
    )
    assert set(must_be_open(head)) == {
        ("file-read-data", "path", str(root / ".ela/claude")),
        ("file-read-data", "path", str(root / ".ela/void")),
        ("process-exec*", "path", "/usr/bin/true"),
        ("process-exec*", "path", str(root / ".ela/tools/security")),
    }
    asked = must_be_shut(head, root)
    assert ("process-exec*", "path", "/usr/bin/env") in asked
    assert ("file-write-data", "path", "/dev/tty") not in asked


def test_a_place_of_ela_s_is_asked_about_in_every_fence_but_the_one_that_opens_it(
    tmp_path: Path,
) -> None:
    """ELA shuts her places by name, and the folder of the login is one of them: Claude Code works
    in it. The kernel answers «open» there, and it is not a hole."""
    root = home(tmp_path)
    login = root / ".ela/claude"
    login.mkdir()
    closed = (root / ".ela", login)
    head = Fence(
        FenceKind.HEAD,
        f"ela.fence.head.{HEX}",
        writes=(login,),
        configuration=login,
        stand_in=root / ".ela/tools/security",
        proxy=4100,
        closed=closed,
    )
    asked = must_be_shut(head, root)
    assert not set(asked) & set(must_be_open(head))
    assert ("file-read-data", "path", str(root / ".ela")) in asked
    of_the_hands = must_be_shut(replace(hands(root), closed=closed), root)
    for operation in ("file-read-data", "file-write-data"):
        assert (operation, "path", str(login)) in of_the_hands
