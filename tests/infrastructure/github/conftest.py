"""A GitHub of the test's, a key that opens it, and ELA's adapter in front."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from ela.infrastructure.github import GitHubHost
from tests.infrastructure.github.false_github import FalseGitHub, a_key, git

BRANCH = "ela/0f0e0d0c-1111-4222-8333-444455556666"


@dataclass
class There:
    """The false GitHub, the file of the key, and the adapter."""

    github: FalseGitHub
    file: Path
    host: GitHubHost


@pytest.fixture
def there(tmp_path: Path) -> There:
    key = a_key()
    file = tmp_path / "key"
    file.write_text(f"{key}\n")
    file.chmod(0o600)
    folder = tmp_path / "github"
    folder.mkdir()
    github = FalseGitHub(folder, key)
    return There(github, file, GitHubHost(file, transport=github))


@dataclass
class Work:
    """A repository of this machine with some commits, the oldest first."""

    folder: Path
    commits: list[str]

    def commit(self, name: str, content: str = "x\n") -> str:
        file = self.folder / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
        git(self.folder, "add", "-A")
        git(self.folder, "commit", "--quiet", "-m", name)
        self.commits.append(git(self.folder, "rev-parse", "HEAD"))
        return self.commits[-1]

    def pack(self, commit: str, *there: str) -> bytes:
        asked = "".join(f"{one}\n" for one in (commit, *(f"^{it}" for it in there)))
        words = ("pack-objects", "--revs", "--stdout", "--delta-base-offset", "-q")
        made = git(self.folder, *words, typed=asked.encode())
        return made.encode(errors="surrogateescape")


@pytest.fixture
def work(tmp_path: Path) -> Callable[[int], Work]:
    def make(many: int) -> Work:
        folder = tmp_path / "work"
        folder.mkdir()
        git(folder, "init", "--quiet", "--initial-branch=main", ".")
        one = Work(folder, [])
        for at in range(many):
            one.commit(f"file-{at}.txt", "line\n" * (at + 1))
        return one

    return make
