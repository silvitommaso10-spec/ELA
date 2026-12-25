"""The copy a session works in and the way its work comes out (M14.7, ADR 0083 §6), with the git of
this machine and no fence: what is proved is what ELA refuses. That none of this starts a program
of the copy is proved with the fences, in ``test_on_the_kernel.py``."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences import copies as module
from ela.infrastructure.machine.fences import workshop
from ela.infrastructure.machine.fences.copies import Copies, Taken
from tests.infrastructure.machine.fences.support import (
    NEVER,
    Bench,
    ScriptedKernel,
    bench,
    no_fence,
    script,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    git = shutil.which("git")
    assert git is not None
    monkeypatch.setattr(workshop, "GIT", git)
    monkeypatch.setattr(module, "GIT", git)
    one = bench(tmp_path, ScriptedKernel(), sandbox=no_fence(tmp_path / "bin"))
    assert one.shop.prepare() is None
    return one


def git(folder: Path, *arguments: str) -> str:
    environment = {
        **{"PATH": "/usr/bin:/bin", "HOME": str(folder), "GIT_CONFIG_NOSYSTEM": "1"},
        **{"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t"},
        **{"GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"},
    }
    ran = subprocess.run(
        ["git", *arguments], cwd=folder, env=environment, capture_output=True, text=True, check=True
    )
    return ran.stdout.strip()


def committed(folder: Path, name: str, text: str) -> str:
    (folder / name).write_text(text, encoding="utf-8")
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", name)
    return git(folder, "rev-parse", "HEAD")


async def test_an_empty_project_has_a_base_and_its_work_comes_out(made: Bench) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert base.commit is not None
    assert await copies.take_out(NEVER) == base
    commit = committed(made.places.copy, "a.txt", "a\n")
    assert await copies.take_out(NEVER) == Taken(commit)
    assert git(made.places.archive, "rev-parse", module.WORK) == commit
    assert not list(made.places.archive.glob("arrived-*"))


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
    assert again == Taken(None, "this project has its copy already")
    assert git(made.places.copy, "rev-parse", "HEAD") == work
    assert git(made.places.archive, "rev-parse", module.BASE) == base.commit
    assert await copies.take_out(NEVER) == Taken(work)


async def test_work_put_back_to_its_base_is_put_back_in_ela_s_too(made: Bench) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert base.commit is not None
    committed(made.places.copy, "a.txt", "a\n")
    await copies.take_out(NEVER)
    git(made.places.copy, "reset", "-q", "--hard", base.commit)
    assert await copies.take_out(NEVER) == base
    assert git(made.places.archive, "rev-parse", module.WORK) == base.commit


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
    refuses = (
        f'case "$*" in *base.bundle*) echo "no room" >&2; exit 1;; esac\nexec {module.GIT} "$@"'
    )
    monkeypatch.setattr(workshop, "GIT", str(script(tmp_path / "bin" / "git", refuses)))
    assert (await Copies(made.shop).open(None, NEVER)).why == "git bundle ended exited 1: no room"
    assert not (made.places.copy / ".git").exists()


async def test_work_that_is_too_much_is_refused(made: Bench) -> None:
    copies = Copies(made.shop, most=100)
    await copies.open(None, NEVER)
    committed(made.places.copy, "a.txt", "a\n")
    assert await copies.take_out(NEVER) == Taken(None, "the work is more than 100 bytes")


async def test_a_history_that_does_not_go_on_from_the_base_is_refused(made: Bench) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    git(made.places.copy, "checkout", "-q", "--orphan", "other")
    committed(made.places.copy, "a.txt", "a\n")
    taken = await copies.take_out(NEVER)
    assert taken.commit is None and "merge-base" in str(taken.why)
    assert base.commit is not None
    refs = git(made.places.archive, "for-each-ref", "--format=%(refname)")
    assert refs.splitlines() == [module.BASE]


async def test_what_is_not_a_bundle_or_carries_other_names_is_refused(
    made: Bench, tmp_path: Path
) -> None:
    copies = Copies(made.shop)
    base = await copies.open(None, NEVER)
    assert base.commit is not None
    plain = made.places.archive / "plain"
    plain.write_bytes(b"not a bundle")
    assert "git bundle ended" in str((await copies._take_in(plain, base.commit, NEVER)).why)
    committed(made.places.copy, "a.txt", "a\n")
    two = made.places.archive / "two"
    git(made.places.copy, "bundle", "create", "-q", str(two), "HEAD", "work")
    taken = await copies._take_in(two, base.commit, NEVER)
    assert "does not carry one name" in str(taken.why)
    other = made.places.archive / "other"
    git(made.places.copy, "bundle", "create", "-q", str(other), "work")
    assert "does not carry one name" in str((await copies._take_in(other, base.commit, NEVER)).why)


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


async def test_a_copy_with_no_commit_at_all_is_said(made: Bench) -> None:
    copies = Copies(made.shop)
    await copies.open(None, NEVER)
    git(made.places.copy, "symbolic-ref", "HEAD", "refs/heads/nothing")
    assert "git bundle ended" in str((await copies.take_out(NEVER)).why)
