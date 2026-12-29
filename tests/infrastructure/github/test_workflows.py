"""When GitHub starts a workflow, read from its file (M14.7, ADR 0085 §7). The words of the
patterns are the ones of GitHub's documentation, read on 2026-12-27."""

from __future__ import annotations

import time

import pytest

from ela.infrastructure.github.workflows import EVERY, together, workflow_of
from ela.ports import Starts, Workflow
from tests.infrastructure.github.conftest import BRANCH

YES, PERHAPS, NO = Starts.YES, Starts.PERHAPS, Starts.NO
PATH = ".github/workflows/ci.yml"


def read(text: str) -> Workflow:
    return workflow_of(PATH, text.encode(), BRANCH, "main")


@pytest.mark.parametrize(
    ("on", "push", "pull"),
    [
        ("on: push", YES, NO),
        ("on: pull_request", NO, YES),
        ("on: [push, pull_request]", YES, YES),
        ('"on": [push]', YES, NO),
        ("on:\n  push:\n  pull_request:", YES, YES),
        ("on:\n  push: null\n  pull_request: {}", YES, YES),
        ("on: workflow_dispatch", NO, NO),
        ("on:\n  schedule:\n    - cron: '0 0 * * *'", NO, NO),
        ("on: pull_request_target", NO, PERHAPS),
        ("on: []", NO, NO),
    ],
)
def test_the_events(on: str, push: Starts, pull: Starts) -> None:
    assert read(on) == Workflow(PATH, push, pull)


@pytest.mark.parametrize(
    ("how", "starts"),
    [
        ("branches: [main]", NO),
        ("branches: main", NO),
        (f"branches: ['{BRANCH}']", YES),
        ("branches: ['ela/*']", YES),
        ("branches: ['*']", NO),  # it does not cross a slash
        ("branches: ['**']", YES),
        ("branches: ['e?la/**']", YES),
        ("branches: ['el[a-c]/**']", YES),
        ("branches: ['[xyz]la/**']", NO),
        ("branches: ['ela/[0-9a-f-]+']", YES),
        (r"branches: ['\ela/**']", YES),
        ("branches: ['**', '!ela/**']", NO),
        ("branches: ['**', '!ela/**', 'ela/0*']", YES),
        ("branches: ['!ela/**']", NO),
        ("branches: ['ELA/**']", NO),
        ("branches-ignore: ['ela/**']", NO),
        ("branches-ignore: [main]", YES),
        ("branches-ignore: main", YES),
        ("tags: ['v*']", NO),
        ("tags-ignore: ['v*']", NO),
        ("tags: ['v*']\n    branches: ['**']", YES),
        ("paths: ['src/**']", PERHAPS),
        ("paths-ignore: ['docs/**']", PERHAPS),
        ("paths: ['src/**']\n    branches: [main]", NO),
        # What ELA does not read, or GitHub does not take, is neither a yes nor a no.
        ("branches: []", PERHAPS),
        ("branches: {a: b}", PERHAPS),
        ("branches: [[main]]", PERHAPS),
        ("branches: ['+ela']", PERHAPS),
        ("branches: ['**?']", PERHAPS),
        ("branches: ['el[a']", PERHAPS),
        ("branches: ['el[z-a]']", PERHAPS),
        ("branches: ['*a*b*c*d*']", PERHAPS),
        (f"branches: ['{'a' * 201}']", PERHAPS),
        ("branches-ignore: []", PERHAPS),
        ("branches-ignore: ['+x']", PERHAPS),
        ("branches-ignore: ['+x', 'ela/**']", NO),
        ("branches: ['**']\n    branches-ignore: [main]", PERHAPS),
    ],
)
def test_the_branches_of_a_push(how: str, starts: Starts) -> None:
    assert read(f"on:\n  push:\n    {how}").push is starts


@pytest.mark.parametrize(
    ("how", "starts"),
    [
        ("branches: [main]", YES),  # of a pull request it is where it goes
        ("branches: ['ela/**']", NO),
        ("types: [opened, synchronize]", YES),
        ("types: [opened]", PERHAPS),
        ("types: synchronize", PERHAPS),
        ("types: [closed]", NO),
        ("types: []", PERHAPS),
        ("types: [closed]\n    branches: [other]", NO),
        ("types: [opened, synchronize]\n    paths: [src]", PERHAPS),
    ],
)
def test_the_branches_and_the_moments_of_a_pull_request(how: str, starts: Starts) -> None:
    assert read(f"on:\n  pull_request:\n    {how}").pull_request is starts


@pytest.mark.parametrize(
    "text",
    [
        "",
        "hello",
        "- on: push",
        "jobs: {}",
        "on: 'pu",
        "on:\n  - {a: b}: c\n : x",
        "on: &a [*a]\n  x",
        "[" * 5_000,
        "on: push\n" + "# x\n" * 60_000,
    ],
)
def test_what_cannot_be_read_may_start(text: str) -> None:
    found = read(text)

    assert (found.push, found.pull_request) == (PERHAPS, PERHAPS)


@pytest.mark.parametrize("on", ["on: 3", "on:\n  push: hello", "on:\n  push: [main]"])
def test_a_strange_event_is_no_yes(on: str) -> None:
    assert read(on).push is not YES
    assert read(on.replace("push", "pull_request")).pull_request is not YES


def test_a_tag_of_the_file_makes_nothing() -> None:
    """The file is the project's: with another loader this line runs a program."""
    found = read("on: push\nx: !!python/object/apply:os.system ['exit 1']")

    assert found.push is YES


def test_a_file_that_repeats_itself_does_not_keep_ela_busy() -> None:
    lines = ["a0: &a0 [x, x]", *(f"a{n}: &a{n} [*a{n - 1}, *a{n - 1}]" for n in range(1, 60))]
    before = time.monotonic()

    assert read("\n".join(["on: push", *lines])).push is YES
    assert time.monotonic() - before < 20


@pytest.mark.parametrize(
    ("said", "names"),
    [
        ("${{ secrets.DEPLOY }}", ("DEPLOY",)),
        ("${{ secrets['A_B'] }} ${{ secrets.C }} ${{ secrets.C }}", ("A_B", "C")),
        ("secrets: inherit", (EVERY,)),
        ("${{ toJSON(secrets) }}", (EVERY,)),
        ("no secrets here", ()),
        ("mysecrets.A", ()),
    ],
)
def test_the_secrets_it_names(said: str, names: tuple[str, ...]) -> None:
    assert read(f"on: push\nenv:\n  X: '{said}'" if "$" in said else said).secrets == names


def test_a_pull_request_starts_the_workflows_of_the_two_branches_together() -> None:
    """GitHub runs them on the merge of the two: one that is only on the main branch starts too."""
    ours = [Workflow("ci.yml", YES, YES), Workflow("lint.yml", NO, YES)]
    there = [Workflow("lint.yml", YES, NO, ("X",)), Workflow("only.yml", YES, YES, ("DEPLOY",))]

    assert together(ours, there) == (
        ours[0],
        Workflow("lint.yml", NO, PERHAPS, ("X",)),
        Workflow("only.yml", NO, YES, ("DEPLOY",)),
    )
    assert together(ours, ours) == tuple(ours) and together((), ()) == ()
