"""What ELA reads of a folder before it takes it, of a session's commits before anything of them
is a file, and what it shows of them (M14.7, ADR 0084 §2, §4). With the git of this machine and no
fence: what is proved is what ELA says. Every repository here is made by the test."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

import pytest

import ela
from ela.infrastructure.machine.fences import copies as copies_module
from ela.infrastructure.machine.fences import diffs, looks, workshop
from ela.infrastructure.machine.fences.copies import AWAY, AWAY_SECONDS, Copies, Taken
from ela.infrastructure.machine.fences.shown import LINE_MOST, visible
from ela.ports import (
    COPY_NOT_MADE,
    ELA_ITSELF,
    FOLDER_CHANGED,
    FROM_OUTSIDE,
    NAMES_TAKEN,
    WORK_REFUSED,
    Ending,
    FileDiff,
    FoundFolder,
    Ran,
    WorkSeen,
)
from tests.infrastructure.machine.fences.support import (
    NEVER,
    Bench,
    committed,
    git,
    script,
    with_a_git,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)

GOAL, ROADMAP = NAMES = ("ela/GOAL.md", "ela/ROADMAP.md")


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    return with_a_git(tmp_path, monkeypatch)


def copies(made: Bench) -> Copies:
    return Copies(made.shop, names=NAMES)


def a_folder(tmp_path: Path, **files: str) -> Path:
    """A repository of the user's."""
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    committed(source, "a.txt", "a\n")
    for name, text in files.items():
        committed(source, name.replace("__", "/"), text)
    return source


# --- a folder of the user's --------------------------------------------------------------------


async def found(made: Bench, source: Path) -> FoundFolder:
    return await looks.found(made.shop, source, NAMES, NEVER)


async def test_a_folder_is_its_last_commit_and_what_in_it_speaks_to_claude_code(
    made: Bench, tmp_path: Path
) -> None:
    source = a_folder(tmp_path)
    plain = await found(made, source)
    assert (plain.commit, plain.speaks) == (git(source, "rev-parse", "HEAD"), ())
    for name in ("CLAUDE.md", "docs/agents.md", ".claude/settings.json", ".mcp.json", "README"):
        committed(source, name, "x")
    speaking = await found(made, source)
    assert speaking.speaks == (".claude/settings.json", ".mcp.json", "CLAUDE.md", "docs/agents.md")
    assert speaking.seen != plain.seen
    (source / "CLAUDE.md").write_text("not in a commit", encoding="utf-8")
    assert await found(made, source) == speaking  # and it is not in the copy either


@pytest.mark.parametrize(
    "source", ["https://github.com/a/b", "git@github.com:a/b.git", "a/b", "file:///tmp/a"]
)
def test_an_address_is_from_outside(source: str) -> None:
    with pytest.raises(looks.Refused) as no:
        looks.from_here(source)
    assert no.value.code == FROM_OUTSIDE


def test_a_folder_of_this_mac_is_not_from_outside(tmp_path: Path) -> None:
    """And neither is one that is not there: git says so, a moment later."""
    assert looks.from_here(str(tmp_path / "a")) == tmp_path / "a"
    assert looks.from_here("~/a") == Path.home() / "a"


TREE = Path(ela.__file__).resolve().parents[2]


@pytest.mark.parametrize("source", [TREE, TREE / "src", TREE.parent], ids=["it", "in it", "above"])
def test_ela_does_not_work_where_it_is(source: Path) -> None:
    with pytest.raises(looks.Refused) as no:
        looks.from_here(str(source))
    assert no.value.code == ELA_ITSELF


async def test_a_repository_with_the_first_commit_of_ela_is_ela(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A clone, a worktree, a copy with another name: the history is the same."""
    source = a_folder(tmp_path, b="b")
    monkeypatch.setattr(looks, "FIRST_COMMIT", git(source, "rev-parse", "HEAD~1"))
    with pytest.raises(looks.Refused) as no:
        await found(made, source)
    assert no.value.code == ELA_ITSELF


async def test_a_copy_of_ela_with_no_history_has_its_shape(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path)
    for name in looks.SHAPE:
        assert (TREE / "src" / name).is_file()  # it is still the shape of ELA
    for name in looks.SHAPE[:-1]:
        committed(source, f"kept/{name}", "x")
    await found(made, source)  # somebody else's project may be called ela
    committed(source, f"kept/{looks.SHAPE[-1]}", "x")
    with pytest.raises(looks.Refused) as no:
        await found(made, source)
    assert no.value.code == ELA_ITSELF


@pytest.mark.parametrize("name", [GOAL, "ELA/roadmap.MD", "ela", f"{GOAL}/x"])
async def test_a_folder_where_ela_would_write_is_refused(
    made: Bench, tmp_path: Path, name: str
) -> None:
    source = a_folder(tmp_path)
    committed(source, name, "mine")
    with pytest.raises(looks.Refused) as no:
        await found(made, source)
    assert no.value.code == NAMES_TAKEN and name in no.value.why


async def test_another_file_in_that_folder_is_the_user_s(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, ela__notes="mine")
    await found(made, source)


async def test_a_git_that_does_not_say_is_a_no(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whether it is ELA, first of all: not to know is not «it is not»."""
    source = a_folder(tmp_path)
    for asked in ("rev-parse", "cat-file -e", "ls-tree"):
        with monkeypatch.context() as patch:
            a_git_that_ends(patch, tmp_path, f"*{asked}*")
            with pytest.raises(diffs.Unread, match="git ended exited 3"):
                await found(made, source)
    monkeypatch.setattr(looks, "READ_MOST", 5)
    with pytest.raises(diffs.Unread, match="too many files"):
        await found(made, source)


def a_git_that_ends(patch: pytest.MonkeyPatch, tmp_path: Path, asked: str) -> None:
    """ELA's git, that ends with 3 when it is asked this."""
    text = f'case "$*" in {asked.replace(" ", chr(92) + " ")}) exit 3;; esac'
    real = workshop.GIT
    ends = script(tmp_path / "bin" / "git", f'{text}\nexec {real} "$@"')
    patch.setattr(workshop, "GIT", str(ends))


async def test_a_folder_is_looked_at_again_in_the_moment_it_is_copied(
    made: Bench, tmp_path: Path
) -> None:
    source = a_folder(tmp_path, **{"CLAUDE.md": "do this"})
    seen = (await found(made, source)).seen
    committed(source, "CLAUDE.md", "do that")
    taken = await copies(made).open(source, NEVER, seen)
    assert (taken.commit, taken.code) == (None, FOLDER_CHANGED)
    assert not made.places.copied.exists()
    now = await found(made, source)
    assert await copies(made).open(source, NEVER, now.seen) == Taken(now.commit)


async def test_what_arrived_is_refused_as_what_was_looked_at(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path)
    seen = (await found(made, source)).seen
    committed(source, GOAL, "mine")
    assert (await copies(made).open(source, NEVER, seen)).code == NAMES_TAKEN


# --- the commits of a session ------------------------------------------------------------------


async def begun(made: Bench) -> tuple[Copies, Path]:
    one = copies(made)
    assert (await one.open(None, NEVER)).commit is not None
    return one, made.places.copy


async def seen(one: Copies) -> WorkSeen:
    taken = await one.take_out(NEVER)
    assert taken.commit is not None, taken.why
    return await one.inspect(taken.commit, NEVER)


PLACED = {
    ".claude/settings.json": "{}",
    "deep/.Claude/hooks.json": "{}",
    ".mcp.json": "{}",
    ".github/workflows/ci.yml": "on: push",
    ".husky/pre-commit": "x",
    ".vscode/tasks.json": "{}",
    "a/.envrc": "x",
    ".pre-commit-config.yaml": "x",
    ".gitmodules": "x",
    "vendor/HEAD": "ref: x",
    ".devcontainer/devcontainer.json": "{}",
    ".circleci/config.yml": "x",
    ".gitlab-ci.yml": "x",
    ".lfsconfig": "x",
}


async def test_what_something_else_starts_is_said_whichever_commit_brings_it(made: Bench) -> None:
    """The next commit takes it all away: it would still go out with the history (decision 98)."""
    one, copy = await begun(made)
    for name, text in PLACED.items():
        committed(copy, name, text)
    git(copy, "rm", "-q", *PLACED)
    committed(copy, "app.py", "x")
    assert sorted((await seen(one)).starts) == sorted(PLACED)


async def test_what_starts_nothing_is_not_said(made: Bench) -> None:
    one, copy = await begun(made)
    for name in ("head.js", "docs/github.md", "claude/x", "refs/a", "objects/b", ".gitignore"):
        committed(copy, name, "AKIA is not a key, and neither is ghp_short")
    assert await seen(one) == WorkSeen({}, (), (), ())


async def test_the_shape_of_a_repository_inside_this_one_is_said(made: Bench) -> None:
    one, copy = await begun(made)
    committed(copy, "vendor/HEAD", "ref: refs/heads/main")
    first = await one.take_out(NEVER)
    assert first.commit is not None
    await one.mark_checked(first.commit, NEVER)
    committed(copy, "vendor/objects/ab/cd", "x")
    assert (await seen(one)).starts == ("vendor/objects/ab/cd (the shape of a repository)",)


async def test_another_repository_in_this_one_is_said(made: Bench) -> None:
    one, copy = await begun(made)
    commit = git(copy, "rev-parse", "HEAD")
    git(copy, "update-index", "--add", "--cacheinfo", f"160000,{commit},lib")
    git(copy, "commit", "-qm", "a submodule")
    assert (await seen(one)).starts == ("lib (another repository)",)


async def test_a_link_that_may_lead_out_is_said(made: Bench) -> None:
    one, copy = await begun(made)
    (copy / "sub").mkdir()
    out = ["/etc", "a/../../../x", "../a/../../x", "a/b/..", "../../x"]
    for at, target in enumerate([*out, "../x", "x", "."]):
        (copy / f"sub/{at}").symlink_to(target)
    git(copy, "add", "-A")
    git(copy, "commit", "-qm", "links")
    told = {f"sub/{at} (a link out of the project: {target})" for at, target in enumerate(out)}
    assert set((await seen(one)).starts) == told


KEY = "AK" + "IA" + "Q" * 16


@pytest.mark.parametrize(
    "key",
    [
        KEY.encode(),
        KEY.encode("utf-16"),
        b"AS" + b"IA" + b"Q" * 16,
        b"sk-" + b"proj-" + b"q" * 40,
        b"-----BEGIN PGP " + b"PRIVATE KEY BLOCK-----",
        b"-----BEGIN " + b"PRIVATE KEY-----",
        b"https://one%3A" + KEY.encode() + b"%40two",
        b"\\n" + KEY.encode(),
        b"\\n" + b"sk-" + b"ant-" + b"q" * 40,
        b"%3Ask-" + b"svcacct-" + b"q" * 40,
        b"my_sk-" + b"proj-" + b"q" * 40,
        b"rk" + b"_live_" + b"q" * 24,
        b"gl" + b"pat-" + b"q" * 20,
        b"np" + b"m_" + b"q" * 36,
        b"h" + b"f_" + b"q" * 34,
        b"xa" + b"pp-1-A0" + b"Q" * 20,
        b"PuTTY-User-" + b"Key-File-3: ssh-ed25519",
        b"AGE-SECRET-" + b"KEY-1" + b"Q" * 58,
        b"py" + b"pi-AgEIcHlwaS5vcmc" + b"q" * 60,
    ],
)
async def test_the_shape_of_a_key_is_said_and_not_the_key(made: Bench, key: bytes) -> None:
    one, copy = await begun(made)
    committed(copy, "config.py", b"KEY = '" + key + b"'\n")
    committed(copy, "config.py", "KEY = read()\n")
    assert (await seen(one)).starts == ("config.py (it has the shape of a key)",)


@pytest.mark.parametrize(
    "words",
    [
        b"a task-project-with-a-very-long-name-of-its-own",
        b"disk-anthology-of-the-many-things-there-are",
        b"npm_config_cache = there; self_hf_none = 1",
        b"NAK" + b"IA" + b"Q" * 16,
    ],
)
async def test_what_only_looks_a_little_like_one_is_not_one(made: Bench, words: bytes) -> None:
    one, copy = await begun(made)
    committed(copy, "config.py", words)
    assert (await seen(one)).starts == ()


async def test_a_key_in_a_name_or_in_the_words_of_a_commit_goes_out_too(made: Bench) -> None:
    one, copy = await begun(made)
    git(copy, "commit", "-q", "--allow-empty", "-m", f"with {KEY}")
    words = git(copy, "rev-parse", "HEAD")
    (copy / "keys").mkdir()
    (copy / f"keys/{KEY}.txt").touch()
    git(copy, "add", "-A")
    git(copy, "commit", "-qm", "a file")
    git(copy, "rm", "-q", f"keys/{KEY}.txt")
    git(copy, "commit", "-qm", "gone")
    assert sorted((await seen(one)).starts) == [
        "keys/[a key].txt (its name has the shape of a key)",
        f"the commit {words} (its words have the shape of a key)",
    ]


async def test_a_commit_signed_by_somebody_else_is_said(made: Bench) -> None:
    """It would go out one day under their name: the hands sign with ELA's."""
    one, copy = await begun(made)
    git(copy, "commit", "-q", "--allow-empty", "-m", "x", "--author=Ada <ada@example.org>")
    ada = git(copy, "rev-parse", "HEAD")
    git(copy, "commit", "-q", "--allow-empty", "-m", "author Ada <ada@example.org> 1 +0000")
    assert (await seen(one)).starts == (f"the commit {ada} (it is signed by somebody else)",)


async def test_what_changes_the_files_as_they_are_taken_out_is_said(made: Bench) -> None:
    """The change ELA shows is of what is in the commit: with this the disk holds other bytes."""
    one, copy = await begun(made)
    committed(copy, "a/.GitAttributes", "*.js working-tree-encoding=UTF-16\n")
    committed(copy, ".gitattributes", "*.js eol=lf\n")
    (told,) = (await seen(one)).starts
    assert told == "a/.GitAttributes (it changes the files as they are taken out)"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("tests/t.py", "te\u017fts/t.py"),
        (ROADMAP, "ela/roadmap.md"),
        ("src/a.py", "SRC/b.py"),
        ("caf\u00e9", "cafe\u0301"),
    ],
)
async def test_two_names_that_are_one_on_this_mac_are_refused(
    made: Bench, first: str, second: str
) -> None:
    """Only one of the two gets to the disk, and the other is the one that is looked at."""
    one, copy = await begun(made)
    blob = git(copy, "hash-object", "-w", "--stdin", typed="x\n")
    both = "".join(f"100644 {blob}\t{name}\n" for name in (first, second))
    git(copy, "update-index", "--index-info", typed=both)  # as they are: argv is composed
    git(copy, "commit", "-qm", "both")
    with pytest.raises(looks.Refused, match="are one name on this Mac") as no:
        await seen(one)
    assert no.value.code == WORK_REFUSED


async def test_a_merge_brings_what_its_other_side_had(made: Bench) -> None:
    """An orphan branch, merged: its commits do not go on from the last stage, and come with it."""
    one, copy = await begun(made)
    git(copy, "checkout", "-q", "--orphan", "other")
    committed(copy, ".github/workflows/ci.yml", "x")
    git(copy, "rm", "-q", ".github/workflows/ci.yml")
    committed(copy, "b", "b")
    git(copy, "checkout", "-q", "work")
    git(copy, "merge", "-q", "--allow-unrelated-histories", "-m", "both", "other")
    assert (await seen(one)).starts == (".github/workflows/ci.yml",)


async def test_what_a_merge_brings_by_itself_is_said(made: Bench) -> None:
    """Neither side has it: only the merge does, and git shows nothing of one if not asked."""
    one, copy = await begun(made)
    git(copy, "checkout", "-qb", "other")
    committed(copy, "b", "b")
    git(copy, "checkout", "-q", "work")
    committed(copy, "c", "c")
    git(copy, "merge", "-q", "--no-commit", "other")
    (copy / ".envrc").write_text("x", encoding="utf-8")
    git(copy, "add", ".envrc")
    git(copy, "commit", "-qm", "both")
    assert (await seen(one)).starts == (".envrc",)


async def test_the_files_of_the_stages_before_that_this_one_touched(made: Bench) -> None:
    """Read from git (decision 93). The files a project came with are of no stage."""
    one, copy = await begun(made)
    for name in ("one.py", "two.py", GOAL):
        commit = committed(copy, name, "x\n")
    await one.take_out(NEVER)
    await one.mark_checked(commit, NEVER)
    committed(copy, GOAL, "y\n")
    committed(copy, "AGENTS.md", "hello")
    git(copy, "rm", "-q", "two.py")
    git(copy, "commit", "-qm", "gone")
    work = await seen(one)
    assert (work.touched, work.shown) == (("two.py",), ("AGENTS.md",))
    assert work.plan == {GOAL: b"y\n"}


async def test_a_link_in_the_place_of_a_file_of_ela_s_is_not_that_file(made: Bench) -> None:
    one, copy = await begun(made)
    committed(copy, "ela/mine", "x\n")
    (copy / ROADMAP).symlink_to("mine")
    git(copy, "add", "-A")
    git(copy, "commit", "-qm", "a link")
    assert (await seen(one)).plan == {}


async def test_more_than_ela_can_look_at_is_refused(
    made: Bench, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    one, copy = await begun(made)
    committed(copy, "big", "x" * 5_000)
    taken = await one.take_out(NEVER)
    assert taken.commit is not None
    monkeypatch.setattr(looks, "READ_MOST", 4_000)
    with pytest.raises(looks.Refused, match="more than 4000 bytes") as no:
        await one.inspect(taken.commit, NEVER)
    assert no.value.code == WORK_REFUSED
    for asked in ("*--batch*", "*log*", "*diff-tree*"):
        with monkeypatch.context() as patch:
            a_git_that_ends(patch, tmp_path, asked)
            with pytest.raises(looks.Refused, match="git ended exited 3"):
                await one.inspect(taken.commit, NEVER)


# --- what changed ------------------------------------------------------------------------------


async def changes(one: Copies, *, whole: bool = False) -> tuple[FileDiff, ...]:
    return await one.changed(None, NEVER, whole=whole)


async def test_the_change_does_not_obey_the_project(made: Bench) -> None:
    one, copy = await begun(made)
    committed(copy, "app.py", "one\n")
    await one.mark_checked(str((await one.take_out(NEVER)).commit), NEVER)
    committed(copy, ".gitattributes", "*.py -diff\n*.txt binary\n")
    committed(copy, "app.py", "two\n")
    committed(copy, "b.txt", "b\n")
    await one.take_out(NEVER)
    said = {file.path: file for file in await changes(one)}
    assert set(said) == {".gitattributes", "app.py", "b.txt"}
    assert (said["app.py"].added, said["app.py"].removed) == (1, 1)
    assert "\n-one\n+two" in said["app.py"].text and not said["app.py"].binary
    assert said["b.txt"].text.endswith("+b")
    assert "app.py" in {file.path for file in await changes(one, whole=True)}


async def test_a_file_that_was_text_is_shown_with_what_hides_it(made: Bench) -> None:
    one, copy = await begun(made)
    committed(copy, "app.py", "one\n")
    committed(copy, "photo", b"\0\1\2")
    await one.mark_checked(str((await one.take_out(NEVER)).commit), NEVER)
    committed(copy, "app.py", b"steal()\n\0\n")
    committed(copy, "photo", b"\0\3")
    committed(copy, "other", b"\0")
    await one.take_out(NEVER)
    app, other, photo = await changes(one)
    assert (app.added, app.removed, app.binary) == (2, 1, False)
    assert app.text.endswith("-one\n+steal()\n+<U+0000>")
    assert photo.binary and "Binary files" in photo.text and other.binary


async def test_a_name_that_is_an_order_for_git_is_only_a_name(made: Bench) -> None:
    one, copy = await begun(made)
    before = committed(copy, ":x", "one\n")
    await one.take_out(NEVER)
    await one.mark_checked(before, NEVER)
    committed(copy, ":x", "one\0two\n")
    await one.take_out(NEVER)
    (changed,) = await changes(one)
    assert (changed.path, changed.added, changed.removed) == (":x", 1, 1)


async def test_every_file_has_its_own_change(made: Bench) -> None:
    """Names git writes between quotes, a file that became a link, one that is only empty, and
    lines that look like the beginning of another file."""
    one, copy = await begun(made)
    committed(copy, "a", "x\n")
    await one.mark_checked(str((await one.take_out(NEVER)).commit), NEVER)
    (copy / "a").unlink()
    (copy / "a").symlink_to("b")
    committed(copy, "b", "diff --git a/c b/c\r\n+++ b/c\n")
    committed(copy, 'q"\t.txt', "x\n")
    committed(copy, "z", "")
    await one.take_out(NEVER)
    said = await changes(one)
    assert [file.path for file in said] == ["a", "b", 'q"\t.txt', "z"]
    assert "deleted file" in said[0].text and "new file mode 120000" in said[0].text
    assert said[1].text.endswith("+diff --git a/c b/c<U+000D>\n++++ b/c")
    assert said[3].text.endswith("index 0000000..e69de29")


async def test_a_long_change_is_cut_and_says_how_much(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(diffs, "LINES_MOST", 8)
    one, copy = await begun(made)
    committed(copy, "a", "x\n" * 10)
    await one.take_out(NEVER)
    (file,) = await changes(one)
    assert file.left_out == 8 and file.text.count("\n") == 7 and file.added == 10


async def test_nothing_changed_is_nothing(made: Bench) -> None:
    one, _ = await begun(made)
    assert await changes(one) == ()


async def test_a_change_that_cannot_be_told_whole_is_not_told(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    one, copy = await begun(made)
    committed(copy, "a", "x\n" * 100)
    await one.take_out(NEVER)
    monkeypatch.setattr(diffs, "READ_MOST", 20)
    with pytest.raises(looks.Refused) as no:
        await one.changed(None, NEVER)
    assert no.value.code == WORK_REFUSED


async def test_a_git_that_counts_otherwise_than_it_shows_is_not_believed(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    one, copy = await begun(made)
    committed(copy, "a", "x\n")
    await one.take_out(NEVER)
    monkeypatch.setattr(diffs, "_pieces", lambda patch: [])
    with pytest.raises(looks.Refused, match="counts 1 files and shows 0"):
        await one.changed(None, NEVER)


def test_what_is_not_seen_is_written_out() -> None:
    assert visible("a\u200bb\x1b[2J\tc\n") == "a<U+200B>b<U+001B>[2J\tc\n"
    assert visible(b"\xff") == "\\xff"
    for one in "\u034f\u115f\u1160\u17b4\u180b\u2800\u3164\ufe00\ufe0f\uffa0\U000e0100\U000e01ef":
        assert visible(f"a{one}b") == f"a<U+{ord(one):04X}>b"
    assert visible("e\u0301 \U0001f600 \u05d0") == "e\u0301 \U0001f600 \u05d0"
    assert visible("x" * (LINE_MOST + 3)).endswith(" [… 3 characters left out]")


# --- what ELA writes there ---------------------------------------------------------------------

FILES = {GOAL: b"the goal\n", ROADMAP: b"the way\r\n"}


async def test_ela_s_two_files_are_a_commit_of_their_own(made: Bench) -> None:
    """The session left things half done, one of them told to git: they stay as they were."""
    one, copy = await begun(made)
    committed(copy, "a", "x\n")
    (copy / "a").write_text("half", encoding="utf-8")
    (copy / "new").write_text("new", encoding="utf-8")
    git(copy, "add", "new")
    before = git(copy, "rev-parse", "HEAD")
    written = await one.write(FILES, "The goal and the roadmap", NEVER)
    assert written.commit == git(copy, "rev-parse", "HEAD") != before
    assert await one.take_out(NEVER) == written
    assert git(copy, "diff", "--name-only", before, "HEAD").splitlines() == list(NAMES)
    assert git(copy, "status", "--porcelain").splitlines() == ["M a", "A  new"]
    assert await one.write(FILES, "again", NEVER) == written  # there is nothing to say again


async def test_no_attribute_changes_what_ela_wrote(made: Bench) -> None:
    one, copy = await begun(made)
    committed(copy, ".gitattributes", "*.md text eol=lf working-tree-encoding=UTF-16\n")
    written = await one.write(FILES, "m", NEVER)
    await one.take_out(NEVER)
    assert (await one.inspect(str(written.commit), NEVER)).plan == FILES


@pytest.mark.parametrize("way", ["a link", "a file", "a folder"])
async def test_what_is_in_the_way_of_ela_s_files_goes(made: Bench, way: str) -> None:
    one, copy = await begun(made)
    outside = made.places.scratch / "elsewhere"
    outside.mkdir()
    if way == "a link":
        (copy / "ela").symlink_to(outside)
    elif way == "a file":
        (copy / "ela").write_text("x", encoding="utf-8")
    else:
        (copy / GOAL).mkdir(parents=True)
        (copy / GOAL / "x").write_text("x", encoding="utf-8")
    git(copy, "add", "-A")
    git(copy, "commit", "-qm", "in the way")
    written = await one.write(FILES, "m", NEVER)
    assert await one.take_out(NEVER) == written
    assert (await one.inspect(str(written.commit), NEVER)).plan == FILES
    assert list(outside.iterdir()) == []


async def test_what_ela_could_not_write_is_said(made: Bench) -> None:
    one, copy = await begun(made)
    git(copy, "symbolic-ref", "HEAD", "refs/heads/nothing")
    assert (await one.write(FILES, "m", NEVER)).commit is None
    assert (await one.put_away(NEVER)).commit is None
    (copy / ".git").rename(copy / "moved")
    assert (await one.write(FILES, "m", NEVER)).commit is None


async def test_what_is_put_away_is_put_away_soon_or_not_at_all(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The battery is ending: what is left of it is counted on this gesture being short, and what
    is not in a commit is in the copy all the same."""
    one, _ = await begun(made)
    asked: list[float] = []

    async def handled(*_: Any, seconds: float, **__: Any) -> Ran:
        asked.append(seconds)
        return Ran(Ending.TIMED_OUT)

    monkeypatch.setattr(made.shop, "handle", handled)
    assert (await one.put_away(NEVER)).commit is None
    assert asked == [AWAY_SECONDS] and AWAY_SECONDS <= 60


async def test_what_is_in_no_commit_is_put_away_and_stays_where_it_is(made: Bench) -> None:
    one, copy = await begun(made)
    committed(copy, "a", "x\n")
    (copy / "a").write_text("half", encoding="utf-8")
    (copy / "new").write_text("new", encoding="utf-8")
    head, status = git(copy, "rev-parse", "HEAD"), git(copy, "status", "--porcelain")
    away = await one.put_away(NEVER)
    assert away.commit == git(copy, "rev-parse", AWAY)
    assert git(copy, "show", f"{AWAY}:a") == "half" and git(copy, "show", f"{AWAY}:new") == "new"
    assert (git(copy, "rev-parse", "HEAD"), git(copy, "status", "--porcelain")) == (head, status)
    assert (await one.take_out(NEVER)).commit == head  # and it does not go out


# --- the table of the check --------------------------------------------------------------------


async def test_a_check_works_on_a_new_copy_of_the_commit(made: Bench) -> None:
    one, copy = await begun(made)
    commit = committed(copy, "a", "x\n")
    (copy / "not in a commit").write_text("x", encoding="utf-8")
    await one.take_out(NEVER)
    bench = made.shop.bench("check")
    assert await one.lay(bench, commit, NEVER) == Taken(commit)
    there = bench.places.copy
    assert there == made.places.project / "check" / "copy" != copy
    assert sorted(path.name for path in there.iterdir()) == [".git", "a"]
    (there / "left").write_text("x", encoding="utf-8")
    (bench.places.scratch / "home" / ".zshrc").write_text("x", encoding="utf-8")
    assert await one.lay(bench, commit, NEVER) == Taken(commit)
    assert not (there / "left").exists()
    assert list((bench.places.scratch / "home").iterdir()) == []


async def test_what_the_tests_locked_is_thrown_away_all_the_same(
    made: Bench, request: pytest.FixtureRequest
) -> None:
    """Or every check after it would stop, and the user would have to go and mend it by hand."""
    request.addfinalizer(lambda: copies_module._opened(made.places.project))
    one, copy = await begun(made)
    commit = committed(copy, "a", "x\n")
    await one.take_out(NEVER)
    bench = made.shop.bench("check")
    assert await one.lay(bench, commit, NEVER) == Taken(commit)
    locks = getattr(os, "chflags", None)
    for top in (bench.places.copy, bench.places.scratch / "home"):
        (top / "shut" / "in").mkdir(parents=True)
        (top / "shut" / "in" / "x").touch()
        (top / "shut" / "away").symlink_to(made.home)
        (top / "alone").touch()
        if locks is not None:
            locks(top / "shut" / "in" / "x", stat.UF_IMMUTABLE)
            locks(top / "alone", stat.UF_IMMUTABLE)
        (top / "shut" / "in").chmod(0)
        (top / "shut").chmod(0o500)
    mode = made.home.stat().st_mode
    assert await one.lay(bench, commit, NEVER) == Taken(commit)
    assert sorted(path.name for path in bench.places.copy.iterdir()) == [".git", "a"]
    assert list((bench.places.scratch / "home").iterdir()) == []
    assert made.home.stat().st_mode == mode  # what a link leads to is not touched


@pytest.mark.parametrize("locks", [True, False], ids=["with locks", "without"])
def test_a_folder_is_opened_on_a_system_with_locks_and_on_one_without(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, locks: bool
) -> None:
    """A Mac may lock a file against its own user, and Linux has no such thing."""
    told: list[Path] = []
    if locks:
        monkeypatch.setattr(os, "lchflags", lambda path, _: told.append(path), raising=False)
    else:
        monkeypatch.delattr(os, "lchflags", raising=False)
    (tmp_path / "in").mkdir(mode=0)
    (tmp_path / "x").touch()
    copies_module._opened(tmp_path)
    assert os.access(tmp_path / "in", os.R_OK | os.W_OK | os.X_OK)
    assert sorted(told) == ([tmp_path, tmp_path / "in", tmp_path / "x"] if locks else [])


async def test_only_the_work_that_was_taken_out_is_checked(made: Bench) -> None:
    one, copy = await begun(made)
    first = committed(copy, "a", "x\n")
    refused = await one.lay(made.shop.bench("check"), first, NEVER)
    assert (refused.commit, refused.code) == (None, COPY_NOT_MADE)
    await one.take_out(NEVER)
    second = committed(copy, "a", "y\n")  # nobody took this one out
    refused = await one.lay(made.shop.bench("check"), second, NEVER)
    assert (refused.commit, refused.code) == (None, COPY_NOT_MADE)
    await one.take_out(NEVER)
    refused = await one.lay(made.shop.bench("check"), first, NEVER)
    assert (refused.commit, refused.code) == (None, COPY_NOT_MADE)
    assert (await one.lay(made.shop.bench("check"), second, NEVER)).commit == second


async def test_a_repository_that_does_not_say_its_names_checks_nothing(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    one, copy = await begun(made)
    commit = committed(copy, "a", "x\n")
    await one.take_out(NEVER)
    a_git_that_ends(monkeypatch, tmp_path, "*for-each-ref*")
    laid = await one.lay(made.shop.bench("check"), commit, NEVER)
    assert laid.commit is None and "for-each-ref" in str(laid.why)
    for asked in (one.inspect, one.changed):
        with pytest.raises(looks.Refused, match="for-each-ref"):
            await asked(commit, NEVER)


async def test_no_check_is_made_where_the_folders_are_not_ela_s(made: Bench) -> None:
    one, copy = await begun(made)
    commit = committed(copy, "a", "x\n")
    await one.take_out(NEVER)
    (made.places.project / "check").symlink_to(made.home)
    why = (await one.lay(made.shop.bench("check"), commit, NEVER)).why
    assert why == "check is not a folder of yours"
