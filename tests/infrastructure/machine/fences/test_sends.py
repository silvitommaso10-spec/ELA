"""What of a project would leave for GitHub, and the pack of it (M14.7, ADR 0085 §3, §4). With the
git of this machine and no fence, as in ``test_looks.py``: every repository is made by the test."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ela.infrastructure.machine.fences import sends
from ela.infrastructure.machine.fences.copies import SENT, Copies
from ela.infrastructure.machine.fences.diffs import Unread
from ela.infrastructure.machine.fences.looks import Refused
from ela.infrastructure.machine.launcher import Halt
from ela.ports import COPY_NOT_MADE, WORK_REWRITTEN, Ran, Starts, ToSend, Workflow
from tests.infrastructure.github.reading import meanwhile
from tests.infrastructure.machine.fences.support import (
    NEVER,
    Bench,
    committed,
    git,
    with_a_git,
)
from tests.machines import POSIX, needs

pytestmark = needs(POSIX)

BRANCH = "ela/0f0e0d0c-1111-4222-8333-444455556666"


def a_key() -> str:
    return "ghp" + "_" + "a1B2" * 9


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    return with_a_git(tmp_path, monkeypatch)


def a_folder(tmp_path: Path, many: int = 3) -> Path:
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    for at in range(many):
        committed(source, f"mine-{at}.txt", f"{at}\n")
    return source


def commits(folder: Path) -> list[str]:
    return git(folder, "rev-list", "--reverse", "HEAD").split()


def of_all(these: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(these).encode()).hexdigest()


async def worked(made: Bench, source: Path | None, *names: str) -> tuple[Copies, list[str]]:
    """A project from ``source``, with one commit of a session for each of ``names``, taken out."""
    copies = Copies(made.shop)
    opened = await copies.open(source, NEVER)
    assert opened.commit is not None, opened.why
    work = [committed(made.shop.places.copy, name, name) for name in names]
    taken = await copies.take_out(NEVER)
    assert taken.commit is not None, taken.why
    return copies, work


# --- what would leave ---------------------------------------------------------------------------


async def test_the_first_time_the_commits_of_the_user_leave_too(
    made: Bench, tmp_path: Path
) -> None:
    source = a_folder(tmp_path)
    mine = commits(source)
    copies, work = await worked(made, source, "a", "b")

    found = await copies.to_send(work[-1], (), None, NEVER)

    assert found == ToSend(
        commits=5,
        yours=3,
        first=mine[0],
        last=mine[-1],
        which=of_all(mine),
        common=False,
        roots=(mine[0],),
    )


async def test_the_ones_that_are_there_do_not(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path)
    mine = commits(source)
    copies, work = await worked(made, source, "a")

    some = await copies.to_send(work[-1], (mine[0], "f" * 40), None, NEVER)
    assert some == ToSend(commits=3, yours=2, first=mine[1], last=mine[2], which=of_all(mine[1:]))
    every = await copies.to_send(work[-1], (mine[-1],), None, NEVER)
    assert every == ToSend(commits=1)
    nothing = await copies.to_send(work[-1], (work[-1],), work[-1], NEVER)
    assert nothing == ToSend(commits=0)


async def test_a_commit_ela_does_not_know_is_no_reason_to_say_less(
    made: Bench, tmp_path: Path
) -> None:
    """It may lead to the user's or not: more is said than leaves, and never less."""
    source = a_folder(tmp_path)
    copies, work = await worked(made, source, "a")

    found = await copies.to_send(work[-1], ("e" * 40, "main", "--all", ""), None, NEVER)

    assert (found.commits, found.yours) == (4, 3)


async def test_a_project_from_nothing_has_no_commit_of_the_user_s(made: Bench) -> None:
    copies, work = await worked(made, None, "a")

    found = await copies.to_send(work[-1], (), None, NEVER)

    assert (found.commits, found.yours, found.first, found.last) == (2, 0, None, None)


async def test_a_folder_that_only_looks_like_a_start_is_the_user_s(
    made: Bench, tmp_path: Path
) -> None:
    source = a_folder(tmp_path, many=0)
    somebody = ("--author", "Somebody <somebody@example.org>")
    git(source, "commit", "-q", "--allow-empty", *somebody, "-m", "The start of the project")
    copies, work = await worked(made, source, "a")

    found = await copies.to_send(work[-1], (), None, NEVER)

    assert found.yours == 1


async def test_a_branch_only_goes_on(made: Bench, tmp_path: Path) -> None:
    """A git server moves a branch wherever it is told: that nothing is forced is said here."""
    source = a_folder(tmp_path)
    copies, work = await worked(made, source, "a", "b")

    assert (await copies.to_send(work[1], (work[0],), work[0], NEVER)).goes_on
    aside = committed(source, "aside", "x")
    unknown = await copies.to_send(work[1], (aside,), aside, NEVER)
    assert not unknown.goes_on
    archive = made.shop.places.archive
    tree = git(archive, "rev-parse", f"{work[0]}^{{tree}}")
    other = git(archive, "commit-tree", tree, "-p", work[0], "-m", "of somebody else")
    assert not (await copies.to_send(work[1], (other,), other, NEVER)).goes_on


async def test_only_the_work_that_was_taken_out_last_leaves(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path)
    mine = commits(source)
    copies, work = await worked(made, source, "a", "b")

    # Of where the project began one may ask what is missing there, and nothing of it is packed.
    assert (await copies.to_send(mine[-1], (mine[0],), None, NEVER)).commits == 2
    with pytest.raises(Refused):
        await copies.packed(mine[-1], (), NEVER)
    for commit in (work[0], commits(made.shop.places.copy)[0], "f" * 40, "HEAD"):
        with pytest.raises(Refused) as no:
            await copies.to_send(commit, (), None, NEVER)
        assert no.value.code == COPY_NOT_MADE
        with pytest.raises(Refused):
            await copies.packed(commit, (), NEVER)


# --- the shape of a key in the user's commits ---------------------------------------------------


async def test_a_key_in_one_of_them_is_told_by_its_commit(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, many=1)
    in_a_file = committed(source, "settings", f"key = {a_key()}\n")
    git(source, "rm", "-q", "settings")
    git(source, "commit", "-q", "-m", "it is gone")
    (source / f"{a_key()}.txt").write_text("x", encoding="utf-8")
    git(source, "add", "-A")
    git(source, "commit", "-q", "-m", "a file whose name says it, and nothing else does")
    in_a_name = git(source, "rev-parse", "HEAD")
    git(source, "commit", "-q", "--allow-empty", "-m", f"the words {a_key()}")
    in_its_words = git(source, "rev-parse", "HEAD")
    committed(source, "clean", "x")
    copies, work = await worked(made, source, "a")

    found = await copies.to_send(work[-1], (), None, NEVER)

    assert found.keys == (in_a_file, in_a_name, in_its_words)
    assert a_key() not in repr(found)


async def test_a_key_in_the_very_first_commit_is_seen(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, many=0)
    first = committed(source, "settings", a_key())
    committed(source, "b", "b")
    copies, work = await worked(made, source, "a")

    for shown in ("true", "false"):  # whatever git does by itself with a commit that has no other
        git(made.shop.places.archive, "config", "log.showRoot", shown)
        assert (await copies.to_send(work[-1], (), None, NEVER)).keys == (first,)


async def test_a_key_that_came_in_with_a_merge_is_seen(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, many=1)
    git(source, "checkout", "-q", "-b", "side")
    side = committed(source, "side", a_key())
    git(source, "checkout", "-q", "main")
    committed(source, "main", "x")
    git(source, "merge", "-q", "--no-edit", "side")
    copies, work = await worked(made, source, "a")

    found = await copies.to_send(work[-1], (), None, NEVER)

    assert side in found.keys


async def test_a_key_written_while_two_histories_were_joined_is_seen(
    made: Bench, tmp_path: Path
) -> None:
    """It is in no commit of the two: the joining itself brought it, and git shows nothing of it
    unless it is asked to."""
    source = a_folder(tmp_path, many=1)
    git(source, "checkout", "-q", "-b", "side")
    committed(source, "side", "x")
    git(source, "checkout", "-q", "main")
    committed(source, "main", "x")
    git(source, "merge", "-q", "--no-commit", "--no-ff", "side")
    (source / "settings").write_text(a_key(), encoding="utf-8")
    git(source, "add", "settings")
    git(source, "commit", "-q", "-m", "joined")
    joined = git(source, "rev-parse", "HEAD")
    git(source, "rm", "-q", "settings")
    git(source, "commit", "-q", "-m", "it is gone")
    copies, work = await worked(made, source, "a")

    assert (await copies.to_send(work[-1], (), None, NEVER)).keys == (joined,)


async def test_a_key_that_is_on_github_already_does_not_leave(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, many=0)
    there = committed(source, "settings", a_key())
    committed(source, "b", "b")
    copies, work = await worked(made, source, "a")

    found = await copies.to_send(work[-1], (there,), None, NEVER)

    assert (found.yours, found.keys) == (1, ())


async def test_a_key_in_a_commit_of_a_session_is_told_apart(made: Bench, tmp_path: Path) -> None:
    """What the check looked at is the work as it ends: a commit in the middle leaves too."""
    source = a_folder(tmp_path)
    copies, _ = await worked(made, source, "a")
    copy = made.shop.places.copy
    held = committed(copy, "settings", f"key = {a_key()}\n")
    git(copy, "rm", "-q", "settings")
    git(copy, "commit", "-q", "-m", "it is gone")
    end = commits(copy)[-1]
    assert (await copies.take_out(NEVER)).commit == end

    found = await copies.to_send(end, (), None, NEVER)
    assert (found.keys, found.with_keys) == ((), (held,))
    found = await copies.to_send(end, (commits(source)[-1],), None, NEVER)
    assert (found.yours, found.with_keys) == (0, (held,))
    assert (await copies.to_send(end, (held,), None, NEVER)).with_keys == ()


async def test_a_long_history_is_looked_at_some_at_a_time(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = a_folder(tmp_path, many=0)
    for at in range(12):
        committed(source, f"f{at}", f"{at}" * 900)
    last = committed(source, "settings", a_key())
    copies, work = await worked(made, source, "a")
    monkeypatch.setattr(sends, "READ_MOST", 6_000)

    assert (await copies.to_send(work[-1], (), None, NEVER)).keys == (last,)


async def test_a_file_that_cannot_be_looked_at_does_not_leave(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = a_folder(tmp_path, many=0)
    committed(source, "large", "x" * 9_000)
    copies, work = await worked(made, source, "a")
    monkeypatch.setattr(sends, "READ_MOST", 6_000)

    with pytest.raises(Unread, match="9000 bytes"):
        await copies.to_send(work[-1], (), None, NEVER)


# --- the pack -----------------------------------------------------------------------------------


async def test_the_pack_holds_what_is_not_there_and_nothing_else(
    made: Bench, tmp_path: Path
) -> None:
    source = a_folder(tmp_path)
    mine = commits(source)
    copies, work = await worked(made, source, "a", "b")
    there = tmp_path / "there"
    there.mkdir()
    git(there, "init", "-q", "--bare", ".")

    pack = await copies.packed(work[-1], (), NEVER)
    (there / "one.pack").write_bytes(pack)
    git(there, "index-pack", "--strict", "one.pack")
    names = {line.split()[0] for line in git(there, "verify-pack", "-v", "one.pack").splitlines()}
    assert {*mine, *work} <= names

    less = await copies.packed(work[-1], (work[0], "f" * 40), NEVER)
    (there / "two.pack").write_bytes(less)
    git(there, "index-pack", "two.pack")
    names = {line.split()[0] for line in git(there, "verify-pack", "-v", "two.pack").splitlines()}
    assert work[1] in names and names.isdisjoint({*mine, work[0]})


async def test_a_pack_that_is_too_much_is_not_a_part_of_one(made: Bench, tmp_path: Path) -> None:
    _, work = await worked(made, a_folder(tmp_path), "a")

    with pytest.raises(Unread):
        await Copies(made.shop, most=10).packed(work[-1], (), NEVER)


# --- where a folder comes from ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("address", "name"),
    [
        ("https://github.com/Some-one/a.thing.git", "Some-one/a.thing"),
        ("https://github.com/one/thing", "one/thing"),
        ("https://GitHub.com/one/thing/", "one/thing"),
        ("git@github.com:one/thing.git", "one/thing"),
        ("ssh://git@github.com/one/thing.git", "one/thing"),
        ("https://gitlab.com/one/thing.git", None),
        ("https://github.com.example.org/one/thing", None),
        ("https://example.org/github.com/one/thing", None),
        ("https://github.com/one", None),
        ("https://github.com/one/two/three", None),
        ("/a/folder/of/this/mac", None),
    ],
)
async def test_the_name_it_calls_its_origin(
    made: Bench, tmp_path: Path, address: str, name: str | None
) -> None:
    source = a_folder(tmp_path, many=1)
    git(source, "remote", "add", "origin", address)

    assert await sends.origin_of(made.shop, source, NEVER) == name


async def test_a_key_in_the_address_is_not_taken(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, many=1)
    git(source, "remote", "add", "origin", f"https://me:{a_key()}@github.com/one/thing.git")

    assert await sends.origin_of(made.shop, source, NEVER) == "one/thing"


async def test_a_folder_with_no_origin_has_none(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, many=1)

    assert await sends.origin_of(made.shop, source, NEVER) is None
    with pytest.raises(Unread):
        await sends.origin_of(made.shop, tmp_path / "nothing", NEVER)


async def test_ela_goes_on_while_it_looks_at_what_would_leave(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A long history takes seconds to look at, and a stop has to be heard between two files."""
    copies = Copies(made.shop)
    opened = await copies.open(a_folder(tmp_path, many=4), NEVER)
    turns: list[int] = []
    looks = sends.has_a_key

    def looked(content: bytes) -> bool:
        turns.append(others)
        return looks(content)

    others = 0

    async def the_rest() -> None:
        nonlocal others
        while True:
            others += 1
            await asyncio.sleep(0)

    monkeypatch.setattr(sends, "has_a_key", looked)
    rest = asyncio.ensure_future(the_rest())
    await copies.to_send(opened.commit, (), None, NEVER)
    rest.cancel()
    await asyncio.gather(rest, return_exceptions=True)
    contents = turns[-8:]  # four files and four commits, one read of git for all of them
    assert len(set(contents)) == 8, contents


# --- the workflows ------------------------------------------------------------------------------


async def test_the_workflows_of_the_work(made: Bench, tmp_path: Path) -> None:
    source = a_folder(tmp_path, many=1)
    for name in ("ci.yml", "two.yaml", "notes.md", "deeper/ci.yml"):
        committed(source, f".github/workflows/{name}", "on: push\nx: ${{ secrets.A }}\n")
    copies = Copies(made.shop)
    opened = await copies.open(source, NEVER)

    found = await copies.workflows(None, BRANCH, "main", (), NEVER)

    assert found == tuple(
        Workflow(f".github/workflows/{name}", Starts.YES, Starts.NO, ("A",))
        for name in ("ci.yml", "two.yaml")
    )
    assert await copies.workflows(opened.commit, BRANCH, "main", (), NEVER) == found
    first = commits(source)[0]
    assert await copies.workflows(first, BRANCH, "main", (), NEVER) == ()


@pytest.mark.parametrize(
    "words",
    [
        "fatto [skip ci]",
        "fatto\n\nnon serve [CI Skip] qui",
        "[no ci]",
        "[skip actions] x",
        "x [actions skip]",
        "fatto\n\nskip-checks:true",
        "fatto\n\n\nSkip-Checks: true\n",
    ],
)
async def test_a_commit_that_tells_github_to_start_nothing_hides_no_check(
    made: Bench, tmp_path: Path, words: str
) -> None:
    """Whoever works writes the words of the commit. With these GitHub starts nothing, and what
    «may start» would be read as «there is none»: it is expected, and its silence is told."""
    source = a_folder(tmp_path, many=1)
    committed(source, ".github/workflows/ci.yml", "on: {push: {paths: [src/**]}}")
    committed(source, ".github/workflows/no.yml", "on: workflow_dispatch")
    git(source, "commit", "--allow-empty", "--quiet", "-m", words)
    copies = Copies(made.shop)
    opened = await copies.open(source, NEVER)

    may, never = await copies.workflows(opened.commit, BRANCH, "main", (), NEVER)
    assert (may.push, may.pull_request) == (Starts.YES, Starts.NO)
    assert (never.push, never.pull_request) == (Starts.NO, Starts.NO)
    (before,) = await copies.workflows(commits(source)[1], BRANCH, "main", (), NEVER)
    assert before.push is Starts.PERHAPS


async def test_ela_goes_on_while_it_reads_the_workflows(
    made: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = a_folder(tmp_path, many=1)
    for name in ("ci.yml", "two.yml"):
        committed(source, f".github/workflows/{name}", f"on: push\nname: {name}\n")
    copies = Copies(made.shop)
    await copies.open(source, NEVER)

    found = await meanwhile(monkeypatch, copies.workflows(None, BRANCH, "main", (), NEVER))

    assert [one.push for one in found] == [Starts.YES] * 2


async def test_what_the_main_branch_would_start_is_expected_too(
    made: Bench, tmp_path: Path
) -> None:
    source = a_folder(tmp_path, many=1)
    plain = commits(source)[0]
    git(source, "commit", "--allow-empty", "--quiet", "-m", "fatto [skip ci]")
    copies = Copies(made.shop)
    opened = await copies.open(source, NEVER)
    there = (Workflow("only.yml", Starts.YES, Starts.PERHAPS),)

    (found,) = await copies.workflows(plain, BRANCH, "main", there, NEVER)
    assert (found.push, found.pull_request) == (Starts.NO, Starts.PERHAPS)
    (found,) = await copies.workflows(opened.commit, BRANCH, "main", there, NEVER)
    assert (found.push, found.pull_request) == (Starts.NO, Starts.YES), "its silence is told"


async def test_a_workflow_whose_name_is_no_text_has_one_that_is(
    made: Bench, tmp_path: Path
) -> None:
    await worked(made, a_folder(tmp_path, many=1), "a")
    archive = made.shop.places.archive
    held = f"100644 blob {git(archive, 'hash-object', '-w', '--stdin', typed='on: push')}"
    for name in ('"\\377.yml"', "workflows", ".github"):  # as git writes a byte that is no letter
        held = f"040000 tree {git(archive, 'mktree', typed=f'{held}\t{name}' + chr(10))}"
    commit = git(archive, "commit-tree", held.split()[-1], "-m", "strange")

    (found,) = await sends.workflows_of(made.shop, commit, BRANCH, "main", (), NEVER)

    assert found.push is Starts.YES
    assert found.path.encode(), "it can be written, and shown"


# --- a git that does not answer -----------------------------------------------------------------


class Fails:
    """The archive's git, that at its ``nth`` gesture does not say: it ends badly, or it says more
    than ELA keeps."""

    def __init__(self, made: Bench, nth: int, how: str) -> None:
        self._made, self._nth, self._how = made, nth, how
        self.asked = 0

    async def git(self, arguments: Sequence[str], stop: Halt, **more: Any) -> Ran:
        ran = await self._made.shop.git(arguments, stop, **more)
        self.asked += 1
        if self.asked != self._nth:
            return ran
        if self._how == "ends badly":
            return replace(ran, code=128)
        return replace(ran, stdout=replace(ran.stdout, total=10**12))


@pytest.mark.parametrize("how", ["ends badly", "says too much"])
async def test_a_git_that_does_not_say_is_never_a_nothing(
    made: Bench, tmp_path: Path, how: str
) -> None:
    """Whichever of its answers is missing, ELA does not go on with the others: «no commit of
    yours», «no key» and «no workflow» are things git said."""
    source = a_folder(tmp_path)
    committed(source, ".github/workflows/ci.yml", "on: push")
    mine = commits(source)
    _, work = await worked(made, source, "a", "b")

    async def everything(shop: Any) -> None:
        there = (mine[0], work[0])
        await sends.to_send(shop, mine[-1], work[1], (mine[0],), None, NEVER)
        await sends.to_send(shop, mine[-1], work[1], there, work[0], NEVER)
        await sends.pack_of(shop, work[1], there, NEVER, most=10**9)
        await sends.workflows_of(shop, work[1], BRANCH, "main", (), NEVER)

    every = Fails(made, 0, how)
    await everything(every)
    for nth in range(1, every.asked + 1):
        one = Fails(made, nth, how)
        try:
            await everything(one)
        except Unread:
            assert one.asked == nth
        else:
            assert how == "says too much"  # the one answer that is a yes or a no, with no words
            assert nth == DESCENDS


DESCENDS = 10


# --- what was sent is not written again ---------------------------------------------------------


async def test_the_work_goes_on_from_what_was_sent(made: Bench, tmp_path: Path) -> None:
    """ELA never forces a branch: a session that wrote its last commit again hears it here, and not
    as a branch of GitHub that will not move."""
    copies, work = await worked(made, a_folder(tmp_path), "a")
    copy = made.shop.places.copy
    await copies.packed(work[-1], (), NEVER)

    git(copy, "commit", "-q", "--amend", "-m", "other words")
    again = await copies.take_out(NEVER)
    assert again.commit is None and again.code == WORK_REWRITTEN
    assert work[-1] in str(again.why)

    git(copy, "reset", "-q", "--hard", work[-1])
    onward = committed(copy, "b", "b")
    assert (await copies.take_out(NEVER)).commit == onward


async def test_nothing_is_packed_before_it_is_written_that_it_was_sent(
    made: Bench, tmp_path: Path
) -> None:
    copies, work = await worked(made, a_folder(tmp_path), "a")
    held = made.shop.places.archive / f"{SENT}.lock"  # as another git leaves it
    held.parent.mkdir(parents=True, exist_ok=True)
    held.touch()

    with pytest.raises(Refused) as no:
        await copies.packed(work[-1], (), NEVER)
    assert no.value.code == COPY_NOT_MADE

    held.unlink()
    assert (await copies.packed(work[-1], (), NEVER)).startswith(b"PACK")


async def test_what_was_only_counted_may_be_written_again(made: Bench, tmp_path: Path) -> None:
    copies, work = await worked(made, a_folder(tmp_path), "a")
    await copies.to_send(work[-1], (), None, NEVER)

    git(made.shop.places.copy, "commit", "-q", "--amend", "-m", "other words")

    assert (await copies.take_out(NEVER)).commit is not None


async def test_going_back_before_what_was_sent_is_writing_it_again(
    made: Bench, tmp_path: Path
) -> None:
    copies, work = await worked(made, a_folder(tmp_path), "a")
    await copies.packed(work[-1], (), NEVER)
    git(made.shop.places.copy, "reset", "-q", "--hard", "HEAD~1")

    assert (await copies.take_out(NEVER)).code == WORK_REWRITTEN


async def test_the_roots_are_told_when_nothing_is_seen_in_common(
    made: Bench, tmp_path: Path
) -> None:
    source = a_folder(tmp_path)
    copies, work = await worked(made, source, "a")

    apart = await copies.to_send(work[-1], ("f" * 40,), None, NEVER)
    assert (apart.common, apart.roots) == (False, (commits(source)[0],))
    together = await copies.to_send(work[-1], (commits(source)[1],), None, NEVER)
    assert (together.common, together.roots) == (True, ())
