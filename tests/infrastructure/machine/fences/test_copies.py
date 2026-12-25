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
    (tmp_path / "plain").mkdir()
    why = (await Copies(made.shop).open(tmp_path / "plain", NEVER)).why
    assert why is not None and why.startswith("git bundle ended exited 128")


async def test_a_copy_that_is_there_already_is_not_made_again(made: Bench) -> None:
    copies = Copies(made.shop)
    assert (await copies.open(None, NEVER)).commit is not None
    committed(made.places.copy, "a.txt", "mine\n")
    (made.places.copy / "a.txt").write_text("not committed\n", encoding="utf-8")
    again = await copies.open(None, NEVER)
    assert again.commit is None
    assert (made.places.copy / "a.txt").read_text(encoding="utf-8") == "not committed\n"


async def test_a_git_that_does_not_start_is_said(
    made: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(workshop, "GIT", "/usr/bin/false")
    assert (await Copies(made.shop).open(None, NEVER)).why == "git init ended exited 1: "
    assert (await Copies(made.shop).take_out(NEVER)).commit is None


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
