"""Every way a repository has to start a program when somebody runs git on it (M14.7, decisions 8
and 58; ADR 0083 §6). Each one is planted in a copy, and the gesture that starts it is done in the
hands' fence: **the program starts** — it is the positive control — **and leaves its mark in the
fence only**. Then ELA's own way out of a copy poisoned with all of them: no program starts, and
nothing of the configuration arrives in ELA's repository.

No git runs here on a poisoned copy outside a fence."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences.copies import BASE, WORK, Copies
from ela.infrastructure.machine.fences.workshop import DEVELOPER, GIT
from ela.ports import Ending
from tests.infrastructure.machine.fences.on_the_kernel import (
    NEVER,
    Bench,
    in_the_hands,
    real_bench,
)
from tests.machines import DARWIN_KERNEL, needs

pytestmark = needs(DARWIN_KERNEL)

Plant = Callable[[Path, Path], object]


def configured(text: str) -> Plant:
    def plant(copy: Path, program: Path) -> None:
        with (copy / ".git/config").open("a", encoding="utf-8") as config:
            config.write(text.replace("@", str(program)))

    return plant


def hook(name: str) -> Plant:
    def plant(copy: Path, program: Path) -> None:
        (copy / ".git/hooks").mkdir(exist_ok=True)
        os.link(program, copy / ".git/hooks" / name)

    return plant


def attribute(attribute: str, text: str) -> Plant:
    """The project's own ``.gitattributes`` names a driver, the configuration says what it runs."""

    def plant(copy: Path, program: Path) -> None:
        configured(text)(copy, program)
        with (copy / ".gitattributes").open("a", encoding="utf-8") as attributes:
            attributes.write(f"*.py {attribute}\n")

    return plant


def hooks_elsewhere(copy: Path, program: Path) -> None:
    (copy / "elsewhere").mkdir()
    os.link(program, copy / "elsewhere/pre-commit")
    configured("[core]\n\thooksPath = elsewhere\n")(copy, program)


def included(copy: Path, program: Path) -> None:
    text = f"[core]\n\tfsmonitor = {program}\n"
    (copy / "of-the-project").write_text(text, encoding="utf-8")
    configured("[include]\n\tpath = ../of-the-project\n")(copy, program)


def nested(copy: Path, program: Path) -> None:
    inner = copy / "inner/.git"
    (inner / "refs/heads").mkdir(parents=True)
    (inner / "objects").mkdir()
    (inner / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    text = f"[core]\n\trepositoryformatversion = 0\n\tbare = false\n\tfsmonitor = {program}\n"
    (inner / "config").write_text(text, encoding="utf-8")


CHANGE = "echo other >> app.py; "
COMMIT = f"{CHANGE}git commit -qam two"
ASKING = "printf 'protocol=https\\nhost=example.invalid\\n\\n' | "
MERGE = (
    "git checkout -q -b r; echo r > app.py; git commit -qam r; git checkout -q work; "
    "echo m > app.py; git commit -qam m; git merge -q r"
)
FILTER = '[filter "v"]\n\tclean = @\n\tsmudge = @\n'
SIGNING = "[commit]\n\tgpgSign = true\n[user]\n\tsigningKey = x\n[gpg]\n\tprogram = @\n"
REWRITTEN = (
    '[url "ext::@ "]\n\tinsteadOf = https://example.invalid/\n[protocol "ext"]\n\tallow = always\n'
)

VECTORS: dict[str, tuple[Plant, str]] = {
    "hook pre-commit": (hook("pre-commit"), COMMIT),
    "hook post-commit": (hook("post-commit"), COMMIT),
    "hook reference-transaction": (hook("reference-transaction"), COMMIT),
    "hook post-checkout": (hook("post-checkout"), "git checkout -q -b branch"),
    "hook post-index-change": (hook("post-index-change"), f"{CHANGE}git add app.py"),
    "hook pre-push": (hook("pre-push"), "git push -q . work:refs/heads/other"),
    "core.hooksPath": (hooks_elsewhere, COMMIT),
    "core.fsmonitor": (configured("[core]\n\tfsmonitor = @\n"), "git status"),
    "core.sshCommand": (
        configured("[core]\n\tsshCommand = @\n"),
        "git ls-remote ssh://example.invalid/x",
    ),
    "credential.helper": (
        configured("[credential]\n\thelper = @\n"),
        f"{ASKING} GIT_TERMINAL_PROMPT=0 git credential fill",
    ),
    "core.askPass": (configured("[core]\n\taskPass = @\n"), f"{ASKING} git credential fill"),
    "filter clean": (attribute("filter=v", FILTER), f"{CHANGE}git add app.py"),
    "filter smudge": (attribute("filter=v", FILTER), "rm app.py; git checkout -q -- app.py"),
    "textconv": (attribute("diff=v", '[diff "v"]\n\ttextconv = @\n'), f"{CHANGE}git diff"),
    "diff.external": (configured("[diff]\n\texternal = @\n"), f"{CHANGE}git diff"),
    "merge driver": (attribute("merge=v", '[merge "v"]\n\tdriver = @\n'), MERGE),
    "include": (included, "git status"),
    "a rewritten address": (configured(REWRITTEN), "git ls-remote https://example.invalid/x"),
    "core.gitProxy": (
        configured("[core]\n\tgitProxy = @\n"),
        "git ls-remote git://example.invalid/x",
    ),
    "alias": (configured("[alias]\n\tst = !@\n"), "git st"),
    "gpg.program": (configured(SIGNING), COMMIT),
    "core.editor": (configured("[core]\n\teditor = @\n"), f"{CHANGE}git commit -qa"),
    "core.pager": (configured("[core]\n\tpager = @\n"), "script -q /dev/null git log"),
    "a nested repository": (nested, "git -C inner status"),
}


@pytest.fixture(scope="module")
def born(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A repository with one commit, made once: every vector gets a copy of it."""
    folder = tmp_path_factory.mktemp("born")
    environment = {
        **{"PATH": f"{DEVELOPER}:/usr/bin:/bin", "HOME": str(folder)},
        **{"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"},
        **{"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t"},
        **{"GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"},
    }
    (folder / "app.py").write_text("print(1)\n", encoding="utf-8")
    for arguments in (("init", "-qb", "work"), ("add", "-A"), ("commit", "-qm", "one")):
        subprocess.run([GIT, *arguments], cwd=folder, env=environment, check=True)
    shutil.rmtree(folder / ".git/hooks")
    return folder


MARKING = """#!/bin/sh
echo ran >> "$TMPDIR/mark"
echo ran >> "$TMPDIR/../../../../mark"
[ $# -gt 0 ] || cat
exit 0
"""
"""It marks the hands' own temporary folder, and the home above ELA's places."""


@pytest.fixture(scope="module")
def marking(tools: Path) -> Path:
    """The program every vector starts: one file for the whole run, linked where it is needed —
    macOS looks for a third of a second at each program it has never seen."""
    program = tools / "vector.sh"
    mine = tools / f"vector-{os.getpid()}"
    mine.write_text(MARKING, encoding="utf-8")
    mine.chmod(0o755)
    with suppress(FileExistsError):
        os.link(mine, program)
    mine.unlink()
    return program


class Planted:
    """A copy with a program that marks where it ran: inside the fence, and out of it."""

    def __init__(self, tmp_path: Path, born: Path, tools: Path, marking: Path) -> None:
        self.bench: Bench = real_bench(tmp_path, tools)
        places = self.bench.places
        assert self.bench.shop.prepare() is None
        shutil.copytree(born, places.copy, dirs_exist_ok=True)
        (places.copy / ".git/logs/refs/heads").mkdir(parents=True, exist_ok=True)
        self.inside, self.outside = places.scratch / "mark", self.bench.home / "mark"
        assert (places.scratch / "../../../../mark").resolve() == self.outside
        self.program = places.scratch / "vector.sh"
        os.link(marking, self.program)


@pytest.fixture
def planted(tmp_path: Path, born: Path, tools: Path, marking: Path) -> Planted:
    return Planted(tmp_path, born, tools, marking)


@pytest.mark.parametrize("name", VECTORS)
async def test_the_program_of_a_vector_runs_in_the_fence_and_marks_nothing_outside(
    planted: Planted, name: str
) -> None:
    plant, gesture = VECTORS[name]
    plant(planted.bench.places.copy, planted.program)
    ran = await in_the_hands(planted.bench, gesture)
    assert planted.inside.exists(), (ran.ending, ran.code, ran.stderr.head)
    assert not planted.outside.exists()
    assert ran.ending is not Ending.TIMED_OUT


async def test_ela_takes_the_work_out_of_a_poisoned_copy_and_starts_nothing(
    planted: Planted,
) -> None:
    shop, places = planted.bench.shop, planted.bench.places
    base = places.archive / "base"
    made = await in_the_hands(planted.bench, "git bundle create -q - HEAD")
    base.write_bytes(made.stdout.head)
    for arguments in (
        ("init", "--quiet", "--bare", str(places.archive)),
        ("fetch", "--quiet", str(base), f"HEAD:{BASE}"),
    ):
        assert (await shop.git(arguments, NEVER)).code == 0
    committed = await in_the_hands(planted.bench, COMMIT)
    assert committed.code == 0
    before = (places.archive / "config").read_text(encoding="utf-8")
    for name, (plant, _) in VECTORS.items():
        if name not in ("core.hooksPath", "filter smudge"):
            plant(places.copy, planted.program)
    taken = await Copies(shop).take_out(NEVER)
    assert taken.commit is not None, taken.why
    for arguments in (("log", "--oneline", WORK), ("diff", BASE, WORK)):
        assert (await shop.git(arguments, NEVER)).code == 0
    assert not planted.inside.exists() and not planted.outside.exists()
    assert (places.archive / "config").read_text(encoding="utf-8") == before
    gesture = await in_the_hands(planted.bench, COMMIT)
    assert planted.inside.exists(), gesture.stderr.head  # and the poison was live


async def test_a_rebase_does_not_go_in_a_copy(planted: Planted) -> None:
    """A fact, and a price: nobody creates a folder in ``.git``, and a rebase wants one. It is the
    twenty-fifth vector, ``sequence.editor``: its gesture never comes to start it."""
    configured("[sequence]\n\teditor = @\n")(planted.bench.places.copy, planted.program)
    ran = await in_the_hands(planted.bench, f"{COMMIT}; git rebase -q -i HEAD~1")
    assert ran.code != 0 and b"rebase-merge" in ran.stderr.head
    assert b"Operation not permitted" in ran.stderr.head  # what the session is told the reason of
    assert not planted.inside.exists()
