"""The ``make secrets`` target fails when a secret is present, and when it looked at nothing.

**The recipe itself is run** (M9.10, repair 6), and not only the hook it calls: since the files are
divided among several processes, the exit of the target is the one ``xargs`` puts together, and the
list of the files is looked at before anybody reads it. The real Makefile, on a repository of the
test's, with a ``uv`` that runs what it is given with this virtualenv's programs.

Until M9.10 an empty list was green: ``git`` that fails, or names no file, and the hook had nothing
to refuse (question 35 of M9.10).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from detect_secrets.pre_commit_hook import main

from tests import machines
from tests.scripts.test_critical_packages import MAKEFILE, REPO_ROOT

ON_THE_MAKEFILE = machines.needs(
    machines.MAKE, why="the Makefile is the thing under test, and reading it is not running it"
)
# Built at runtime so the pattern never appears literally in the repository.
FAKE_AWS_KEY = "AKIA" + "Q" * 16
MANY = 40
"""More files than one process of the recipe takes, twice over."""


def test_clean_file_passes(tmp_path: Path) -> None:
    clean = tmp_path / "clean.txt"
    clean.write_text("nothing to see here\n", encoding="utf-8")
    assert main([str(clean)]) == 0


def test_file_with_secret_fails(tmp_path: Path) -> None:
    leak = tmp_path / "leak.txt"
    leak.write_text(f'aws_key = "{FAKE_AWS_KEY}"\n', encoding="utf-8")
    assert main([str(leak)]) == 1


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    """A repository with the baseline of this one, and nothing git knows yet."""
    folder = a_folder(tmp_path, "repository")
    subprocess.run(["git", "init", "-q", "."], cwd=folder, check=True, capture_output=True)
    return folder


def a_folder(tmp_path: Path, name: str) -> Path:
    folder = tmp_path / name
    folder.mkdir()
    baseline = (REPO_ROOT / ".secrets.baseline").read_text(encoding="utf-8")
    (folder / ".secrets.baseline").write_text(baseline, encoding="utf-8")
    return folder


def many_files(folder: Path) -> list[str]:
    """Clean files, one with a space and one with a line break in its name; and git told of them."""
    names = [f"file-{number:02}.txt" for number in range(MANY)] + ["a b.txt", "c\nd.txt"]
    for name in names:
        (folder / name).write_text("nothing to see here\n", encoding="utf-8")
    told(folder)
    return names


def told(folder: Path) -> None:
    subprocess.run(["git", "add", "-A"], cwd=folder, check=True, capture_output=True)


def make_secrets(folder: Path, *, hook: str | None = None) -> subprocess.CompletedProcess[str]:
    """``make secrets`` of the real Makefile, in ``folder``. ``hook`` is a program that takes the
    place of ``detect-secrets-hook``; without it, the real one."""
    tools = folder.parent / "tools"
    tools.mkdir(exist_ok=True)
    uv = tools / "uv"
    uv.write_text('#!/bin/sh\n[ "$1" = run ] || exit 64\nshift\nexec "$@"\n', encoding="utf-8")
    uv.chmod(0o755)
    if hook is not None:
        (tools / "detect-secrets-hook").write_text(hook, encoding="utf-8")
        (tools / "detect-secrets-hook").chmod(0o755)
    programs = [str(tools), str(Path(sys.executable).parent), os.environ["PATH"]]
    return subprocess.run(
        ["make", "-f", str(MAKEFILE), "secrets", f"UV={uv}"],
        cwd=folder,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "PATH": os.pathsep.join(programs),
            "GIT_CEILING_DIRECTORIES": str(folder.parent),
        },
    )


@ON_THE_MAKEFILE
def test_a_clean_repository_is_green(repository: Path) -> None:
    """The positive control, without which every red below could be red for another reason."""
    many_files(repository)
    done = make_secrets(repository)
    assert done.returncode == 0, done.stdout + done.stderr


@ON_THE_MAKEFILE
@pytest.mark.parametrize("name", ["file-00.txt", f"file-{MANY - 1:02}.txt"], ids=["first", "last"])
def test_a_key_in_any_of_the_processes_is_red_and_the_file_is_named(
    repository: Path, name: str
) -> None:
    many_files(repository)
    (repository / name).write_text(f'aws_key = "{FAKE_AWS_KEY}"\n', encoding="utf-8")
    done = make_secrets(repository)
    assert done.returncode != 0
    assert name in done.stdout + done.stderr


@ON_THE_MAKEFILE
def test_a_known_line_that_moved_is_red(repository: Path) -> None:
    """What the hook asks today: the baseline says where a known one is, and it is updated."""
    held = repository / "held.txt"
    held.write_text(f'aws_key = "{FAKE_AWS_KEY}"\n', encoding="utf-8")
    found = subprocess.run(
        [sys.executable, "-m", "detect_secrets", "scan", "held.txt"],
        cwd=repository,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert json.loads(found)["results"], "the baseline must know the line"
    (repository / ".secrets.baseline").write_text(found, encoding="utf-8")
    many_files(repository)
    assert make_secrets(repository).returncode == 0

    held.write_text(f'\n\naws_key = "{FAKE_AWS_KEY}"\n', encoding="utf-8")
    assert make_secrets(repository).returncode != 0


LOOKED = """#!/bin/sh
[ "$1 $2" = "--baseline .secrets.baseline" ] || exit 64
shift 2
{ printf '%s\\0' "$@"; } > "looked.$$"
"""
"""A hook that reads nothing and writes which files it was given, one file for a process."""


@ON_THE_MAKEFILE
def test_every_file_git_knows_is_given_to_one_process_and_only_one(repository: Path) -> None:
    names = many_files(repository)
    (repository / "not-told.txt").write_text("git does not know me\n", encoding="utf-8")
    done = make_secrets(repository, hook=LOOKED)
    assert done.returncode == 0, done.stdout + done.stderr

    given = [
        one.read_text(encoding="utf-8").split("\0")[:-1] for one in repository.glob("looked.*")
    ]
    assert len(given) > 1, "several processes: the precondition of the tests above"
    assert sorted(name for some in given for name in some) == sorted([".secrets.baseline", *names])


@ON_THE_MAKEFILE
def test_an_empty_list_is_red_and_says_so(repository: Path) -> None:
    done = make_secrets(repository)
    assert done.returncode != 0
    assert "non nomina nessun file" in done.stderr


@ON_THE_MAKEFILE
def test_a_git_that_fails_is_red(tmp_path: Path) -> None:
    """Outside any repository, with the baseline there: the list is empty because nobody made it."""
    folder = a_folder(tmp_path, "nowhere")
    (folder / "clean.txt").write_text("nothing to see here\n", encoding="utf-8")
    done = make_secrets(folder)
    assert done.returncode != 0
    assert "not a git repository" in done.stderr
