"""The copy a session works in and the way its work comes out (M14.7, ADR 0083 §6), with the git of
this machine and no fence: what is proved is what ELA refuses. That none of this starts a program
of the copy is proved with the fences, in ``test_on_the_kernel.py``."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine.fences import copies as module
from ela.infrastructure.machine.fences import looks, workshop
from ela.infrastructure.machine.fences.copies import Copies, Taken, to_begin, to_take
from ela.infrastructure.machine.fences.workshop import Workshop
from ela.infrastructure.machine.launcher import Halt
from ela.ports import COPY_NOT_MADE, FOLDER_CHANGED, WORK_REFUSED, WORK_REWRITTEN, Ran
from tests.infrastructure.machine.fences.support import (
    NEVER,
    Bench,
    ScriptedKernel,
    a_git_that,
    committed,
    git,
    script,
    with_a_git,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    return with_a_git(tmp_path, monkeypatch)


async def test_an_empty_project_has_a_base_and_its_work_comes_out(made: Bench) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert base.commit is not None
    assert await copies.take_out(NEVER) == base
    commit = committed(made.places.copy, "a.txt", "a\n")
    assert await copies.take_out(NEVER) == Taken(commit)
    assert git(made.places.archive, "rev-parse", module.WORK) == commit
    assert not list(made.places.archive.glob("arrived-*"))


async def test_the_command_that_takes_the_work_gives_a_new_repository_with_no_way_back(
    made: Bench, tmp_path: Path
) -> None:
    """Run by a shell, as the user does: the files of that commit, on a branch; nothing in it leads
    to ELA's repository, where a ``git push`` would move the names ELA goes by."""
    copies = Copies(made.shop)
    await copies.open(None, NEVER)
    commit = committed(made.places.copy, "a.txt", "a\n")
    await copies.take_out(NEVER)
    committed(made.places.copy, "b.txt", "b\n")
    await copies.take_out(NEVER)
    command = to_take(made.places.archive, commit, "ELA's work")

    subprocess.run(["/bin/sh", "-c", command], cwd=tmp_path, check=True, timeout=30)
    folder = tmp_path / "ELA's work"
    assert {one.name for one in folder.iterdir()} == {".git", "a.txt"}
    assert git(folder, "rev-parse", "HEAD") == commit
    assert git(folder, "branch", "--show-current") == "ela" and git(folder, "remote") == ""


async def test_the_command_that_begins_a_repository_puts_the_first_commit_there_and_no_more(
    made: Bench, tmp_path: Path
) -> None:
    """Run by a shell, as the user does, towards a repository that is empty (ADR 0085 §5): one
    branch, at the commit the work began from; and no name of ELA's own moved, nor any hook ran."""
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert isinstance(base, Taken)
    committed(made.places.copy, "a.txt", "a\n")
    await copies.take_out(NEVER)
    archive, there = made.places.archive, tmp_path / "their repository"
    there.mkdir()
    git(there, "init", "-q", "--bare", "-b", "main")
    before, ran = git(archive, "for-each-ref"), tmp_path / "ran"
    script(archive / "hooks" / "pre-push", f"#!/bin/sh\ntouch '{ran}'\n")
    command = to_begin(archive, base.commit, str(there), "main")

    subprocess.run(["/bin/sh", "-c", command], cwd=tmp_path, check=True, timeout=30)
    assert git(there, "for-each-ref", "--format=%(refname) %(objectname)") == (
        f"refs/heads/main {base.commit}"
    )
    assert git(archive, "for-each-ref") == before and not ran.exists()


async def test_a_repository_of_this_mac_is_copied_and_not_touched(
    made: Bench, tmp_path: Path
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    commit = committed(source, "a.txt", "a\n")
    before = sorted(path for path in source.rglob("*"))
    assert await Copies(made.shop).open(source, NEVER) == Taken(commit)
    assert (made.places.copy / "a.txt").read_text(encoding="utf-8") == "a\n"
    assert git(made.places.copy, "remote") == ""
    assert git(made.places.copy, "branch", "--show-current") == "work"
    assert sorted(path for path in source.rglob("*")) == before


async def test_a_folder_that_is_not_a_repository_makes_no_copy(made: Bench, tmp_path: Path) -> None:
    (tmp_path / "source").mkdir()  # with nothing of git in it
    why = (await Copies(made.shop).open(tmp_path / "source", NEVER)).why
    assert why is not None and why.startswith("git bundle ended exited 128")


@pytest.mark.parametrize("empty", [True, False])
async def test_a_copy_that_is_there_already_is_not_made_again(
    made: Bench, tmp_path: Path, empty: bool
) -> None:
    """Everything is committed, and nothing would be in the way of a git that puts the branch back
    to its base: the work would be out of it, and the answer a success."""
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    committed(source, "b.txt", "b\n")
    copies = Copies(made.shop)
    base = await copies.open(None if empty else source, NEVER)
    assert base.commit is not None, base.why
    work = committed(made.places.copy, "a.txt", "mine\n")
    again = await copies.open(None if empty else source, NEVER)
    assert again == base  # ELA may have died before it could write that there is one
    assert git(made.places.copy, "rev-parse", "HEAD") == work
    assert git(made.places.archive, "rev-parse", module.BASE) == base.commit
    assert await copies.take_out(NEVER) == Taken(work)


async def test_a_copy_that_is_there_is_still_the_one_the_user_was_shown(
    made: Bench, tmp_path: Path
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    committed(source, "b.txt", "b\n")
    copies = Copies(made.shop)
    seen = (await looks.found(made.shop, source, (), NEVER)).seen
    base = await copies.open(source, NEVER, seen)
    assert base.commit is not None and await copies.open(source, NEVER, seen) == base
    committed(source, "CLAUDE.md", "x")
    now = (await looks.found(made.shop, source, (), NEVER)).seen
    refused = await copies.open(source, NEVER, now)
    assert (refused.commit, refused.code) == (None, FOLDER_CHANGED)


@pytest.mark.parametrize("empty", [True, False])
async def test_a_copy_that_was_not_made_to_the_end_is_made_again_from_nothing(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, empty: bool
) -> None:
    """A stop, a full disk, a crash: what is there has a ``.git``, and is no copy."""
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    commit = committed(source, "b.txt", "b\n")
    given = None if empty else source
    real = workshop.GIT
    fails = a_git_that(tmp_path / "bin" / "git", asked="*checkout*", does="exit 1", git=module.GIT)
    monkeypatch.setattr(workshop, "GIT", str(fails))
    copies = Copies(made.shop)
    assert (await copies.open(given, NEVER)).commit is None
    assert (made.places.copy / ".git").exists() and not made.places.copied.exists()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "kept.txt").write_text("kept", encoding="utf-8")
    (made.places.copy / "link").symlink_to(outside)
    monkeypatch.setattr(workshop, "GIT", real)
    base = await copies.open(given, NEVER)
    assert base.commit is not None and (empty or base.commit == commit)
    assert made.places.copied.is_file()
    assert not (made.places.copy / "link").is_symlink()
    assert (outside / "kept.txt").exists()  # a link is taken away, and not what it leads to
    assert git(made.places.copy, "status", "--porcelain") == ""


async def test_work_put_back_to_its_base_is_put_back_in_ela_s_too(made: Bench) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert base.commit is not None
    committed(made.places.copy, "a.txt", "a\n")
    await copies.take_out(NEVER)
    git(made.places.copy, "reset", "-q", "--hard", base.commit)
    assert await copies.take_out(NEVER) == base
    assert git(made.places.archive, "rev-parse", module.WORK) == base.commit


async def test_a_copy_whose_base_git_does_not_say_is_not_one(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = Workshop.git

    async def mute(self: Workshop, arguments: tuple[str, ...], stop: Halt, **how: Any) -> Ran:
        asked = arguments if arguments[0] != "rev-parse" else ("rev-parse", "no/such/name")
        return await whole(self, asked, stop, **how)

    monkeypatch.setattr(Workshop, "git", mute)
    opened = await Copies(made.shop).open(None, NEVER)
    assert opened.commit is None and "git rev-parse" in str(opened.why)
    assert not made.places.copied.exists()


async def test_no_copy_is_made_in_a_fence_that_does_not_hold(made: Bench) -> None:
    assert isinstance(made.kernel, ScriptedKernel)
    made.kernel.wrong = {"com.apple.SecurityServer"}
    why = (await Copies(made.shop).open(None, NEVER)).why
    assert why == "archive: mach-lookup com.apple.SecurityServer is open in the fence"
    assert not (made.places.archive / "HEAD").exists()


@pytest.mark.parametrize("folder", ["source", "copy"])
async def test_the_fence_is_proved_with_the_folder_that_git_is_opened(
    made: Bench, tmp_path: Path, folder: str
) -> None:
    """A folder more is another text: the repository it reads, the copy it makes. Neither is
    trusted for what was asked of the fence without it."""
    assert isinstance(made.kernel, ScriptedKernel)
    (tmp_path / "source").mkdir()
    one = tmp_path.resolve() / "source" if folder == "source" else made.places.copy
    made.kernel.wrong = {str(one)}
    why = (await Copies(made.shop).open(tmp_path / "source", NEVER)).why
    assert why is not None and why.startswith("archive: ") and str(one) in why
    assert not (made.places.archive / "HEAD").exists()


async def test_the_git_that_takes_the_work_out_obeys_nothing_the_session_wrote_at_home(
    made: Bench, tmp_path: Path
) -> None:
    """The home of the hands is theirs, and a git reads its configuration there: a key of it starts
    a program, or writes a file. This key writes one, and the hands' own git obeys it."""
    copies = Copies(made.shop)
    await copies.open(None, NEVER)
    commit = committed(made.places.copy, "a.txt", "a\n")
    obeyed = tmp_path / "obeyed"
    (made.places.scratch / "home" / ".gitconfig").write_text(
        f"[trace2]\n\tnormalTarget = {obeyed}\n", encoding="utf-8"
    )
    assert await copies.take_out(NEVER) == Taken(commit)
    assert not obeyed.exists()
    await made.shop.handle((module.GIT, "status"), NEVER, seconds=20, head=1_000)
    assert obeyed.exists()  # the control


async def test_a_git_that_does_not_start_is_said(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stands = script(tmp_path / "bin" / "git", '[ "$1" = hash-object ] && exec cat; exit 1')
    monkeypatch.setattr(workshop, "GIT", str(stands))
    assert (await Copies(made.shop).open(None, NEVER)).why == "git init ended exited 1: "
    assert (await Copies(made.shop).take_out(NEVER)).commit is None


async def test_a_copy_that_cannot_be_written_is_said(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The base is there, and the folder of the hands is not: no half copy is a copy."""
    refuses = a_git_that(
        tmp_path / "bin" / "git",
        asked="*base.bundle*",
        does='echo "no room" >&2; exit 1',
        git=module.GIT,
    )
    monkeypatch.setattr(workshop, "GIT", str(refuses))
    assert (await Copies(made.shop).open(None, NEVER)).why == "git bundle ended exited 1: no room"
    assert not (made.places.copy / ".git").exists()


async def test_work_that_is_too_much_is_refused(made: Bench) -> None:
    copies = Copies(made.shop, most=100)
    await copies.open(None, NEVER)
    committed(made.places.copy, "a.txt", "a\n")
    taken = await copies.take_out(NEVER)
    assert (taken.commit, taken.code) == (None, WORK_REFUSED)
    assert str(taken.why).startswith("the work is more than 100 bytes")


async def test_a_history_that_does_not_go_on_from_the_base_is_refused(made: Bench) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    git(made.places.copy, "checkout", "-q", "--orphan", "other")
    committed(made.places.copy, "a.txt", "a\n")
    taken = await copies.take_out(NEVER)
    assert (taken.commit, taken.code) == (None, WORK_REWRITTEN)
    assert taken.why == "the work does not go on from the start of the project"
    assert base.commit is not None
    refs = git(made.places.archive, "for-each-ref", "--format=%(refname)")
    assert refs.splitlines() == [module.BASE]


async def stage(made: Bench) -> tuple[Copies, str]:
    """A project with one stage that passed its check, and its commit."""
    copies = Copies(made.shop)
    await copies.open(None, NEVER)
    committed(made.places.copy, "a.txt", "a\n")
    commit = committed(made.places.copy, "b.txt", "b\n")
    assert await copies.take_out(NEVER) == Taken(commit)
    assert await copies.mark_checked(commit, NEVER) == Taken(commit)
    return copies, commit


def names(made: Bench) -> dict[str, str]:
    said = git(made.places.archive, "for-each-ref", "--format=%(refname) %(objectname)")
    return dict(line.split(" ", 1) for line in said.splitlines())  # type: ignore[misc]


def amended(copy: Path) -> None:
    (copy / "b.txt").write_text("another\n", encoding="utf-8")
    git(copy, "commit", "-qa", "--amend", "-m", "again")


def put_back(copy: Path) -> None:
    git(copy, "reset", "-q", "--hard", "HEAD~1")


def put_back_and_gone_on(copy: Path) -> None:
    put_back(copy)
    committed(copy, "c.txt", "c\n")


def an_orphan(copy: Path) -> None:
    git(copy, "checkout", "-q", "--orphan", "other")
    committed(copy, "c.txt", "c\n")


def amended_and_the_old_one_thrown_away(copy: Path) -> None:
    amended(copy)
    git(copy, "reflog", "expire", "--expire=now", "--all")
    git(copy, "gc", "-q", "--prune=now")


@pytest.mark.parametrize(
    "rewrite",
    [amended, put_back, put_back_and_gone_on, an_orphan, amended_and_the_old_one_thrown_away],
    ids=lambda one: one.__name__,
)
async def test_a_stage_that_was_checked_is_not_written_again(
    made: Bench, rewrite: Callable[[Path], None]
) -> None:
    """Decision 92: the base alone is before every stage, and all of these go on from it."""
    copies, checked = await stage(made)
    before = names(made)
    rewrite(made.places.copy)
    taken = await copies.take_out(NEVER)
    assert (taken.commit, taken.code) == (None, WORK_REWRITTEN)
    assert taken.why == "the work does not go on from the last stage that passed its check"
    assert names(made) == before and before[module.CHECKED] == checked


async def test_inside_the_stage_that_is_going_the_work_is_written_again_at_will(
    made: Bench,
) -> None:
    copies, checked = await stage(made)
    copy = made.places.copy
    committed(copy, "c.txt", "c\n")
    first = await copies.take_out(NEVER)
    git(copy, "commit", "-q", "--amend", "-m", "again")
    second = await copies.take_out(NEVER)
    assert None not in (first.commit, second.commit) and first != second
    git(copy, "reset", "-q", "--hard", checked)
    assert await copies.take_out(NEVER) == Taken(checked)
    assert names(made)[module.WORK] == checked


async def test_only_the_work_that_was_taken_out_is_marked(made: Bench) -> None:
    copies, checked = await stage(made)
    unseen = committed(made.places.copy, "c.txt", "c\n")
    refused = await copies.mark_checked(unseen, NEVER)
    assert (refused.commit, refused.code) == (None, COPY_NOT_MADE)
    assert "not the work that was taken out" in str(refused.why)
    assert names(made)[module.CHECKED] == checked
    assert await copies.take_out(NEVER) == Taken(unseen)
    assert await copies.mark_checked(unseen, NEVER) == Taken(unseen)
    assert names(made)[module.CHECKED] == unseen


async def test_the_name_is_ela_s_and_the_copy_has_none(made: Bench) -> None:
    """Until a stage passes there is no such name; and one the session writes for itself in its
    copy is a branch of its own, that nobody reads."""
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert module.CHECKED not in names(made)
    commit = committed(made.places.copy, "a.txt", "a\n")
    git(made.places.copy, "update-ref", module.CHECKED, commit)
    assert await copies.take_out(NEVER) == Taken(commit)
    assert names(made) == {module.BASE: base.commit, module.WORK: commit}


async def test_a_repository_that_does_not_say_its_names_takes_nothing(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not to know which stage was the last is not «none was»."""
    copies, commit = await stage(made)
    made_up, names_asked = tmp_path / "bin" / "git", "*for-each-ref*"
    refuses = a_git_that(made_up, asked=names_asked, does="exit 3", git=module.GIT)
    monkeypatch.setattr(workshop, "GIT", str(refuses))
    for one in (await copies.take_out(NEVER), await copies.mark_checked(commit, NEVER)):
        assert (one.commit, one.why) == (None, "git for-each-ref ended exited 3: ")
    silent = a_git_that(made_up, asked=names_asked, does="exit 0", git=module.GIT)
    monkeypatch.setattr(workshop, "GIT", str(silent))
    assert (await copies.take_out(NEVER)).why == "the repository of the project has no start"


async def test_what_is_not_a_bundle_or_carries_other_names_is_refused(
    made: Bench, tmp_path: Path
) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert base.commit is not None
    start = {module.BASE: base.commit}
    plain = made.places.archive / "plain"
    plain.write_bytes(b"not a bundle")
    assert "git bundle ended" in str((await copies._take_in(plain, start, NEVER)).why)
    committed(made.places.copy, "a.txt", "a\n")
    two = made.places.archive / "two"
    git(made.places.copy, "bundle", "create", "-q", str(two), "HEAD", "work")
    taken = await copies._take_in(two, start, NEVER)
    assert "does not carry one name" in str(taken.why)
    other = made.places.archive / "other"
    git(made.places.copy, "bundle", "create", "-q", str(other), "work")
    assert "does not carry one name" in str((await copies._take_in(other, start, NEVER)).why)


async def test_an_object_that_is_not_right_is_refused(made: Bench) -> None:
    """A tree with an entry called ``.git``: git's own check of the objects, on, says no."""
    copies = Copies(made.shop)
    await copies.open(None, NEVER)
    copy = made.places.copy
    (copy / "x").write_text("x", encoding="utf-8")
    blob = git(copy, "hash-object", "-w", "x")
    tree = subprocess.run(
        ["git", "mktree"], cwd=copy, input=f"100644 blob {blob}\t.git\n", text=True,
        capture_output=True, check=True, env={"PATH": "/usr/bin:/bin"},
    ).stdout.strip()  # fmt: skip
    commit = git(copy, "commit-tree", tree, "-p", "HEAD", "-m", "disguised")
    git(copy, "update-ref", "HEAD", commit)
    taken = await copies.take_out(NEVER)
    assert taken.commit is None and "hasDotgit" in str(taken.why)
    assert taken.code == WORK_REFUSED  # the session hears it, and nobody waits for the user


async def test_a_copy_with_no_commit_at_all_is_said(made: Bench) -> None:
    copies = Copies(made.shop)
    await copies.open(None, NEVER)
    git(made.places.copy, "symbolic-ref", "HEAD", "refs/heads/nothing")
    assert "git bundle ended" in str((await copies.take_out(NEVER)).why)
