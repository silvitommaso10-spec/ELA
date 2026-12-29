"""A GitHub on this machine, for the tests (M14.7, ADR 0085; decision 164).

**The git of it is git's own server**, ``git http-backend``, over bare repositories in a folder of
the test's: what ELA's push says is judged by the program that judges a push, and not by a line
somebody wrote here. The rest is what GitHub's documentation says it answers, and no more. No socket
is opened: it is behind the transport of the client, and whoever asks for another host than the two
of GitHub is told that nobody is there.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote

import httpx

__all__ = ["FalseGitHub", "Kept", "a_key", "git", "said_by_git"]

HOSTS = ("api.github.com", "github.com")
_MAY_CHANGE = ("title", "body", "state")


def a_key(fill: str = "A1b2") -> str:
    """A key that opens nothing, made while the test runs: written in a file it would have the shape
    GitHub looks for, and our own push would be stopped by it."""
    return "github" + "_pat_" + (fill * 20)[:59]


def git(folder: Path, *arguments: str, typed: bytes | None = None, at: str | None = None) -> str:
    """What one git of the test's says, as a line of words."""
    return said_by_git(folder, *arguments, typed=typed, at=at).decode().strip()


def said_by_git(
    folder: Path, *arguments: str, typed: bytes | None = None, at: str | None = None
) -> bytes:
    """One git of the test's, with a world of its own, and all it says: **a pack is no words**, and
    one in twenty ends with a byte that reads as a space. ``at`` is the moment of a commit."""
    who = {
        f"GIT_{role}_{what}": value
        for role in ("AUTHOR", "COMMITTER")
        for what, value in (("NAME", "Someone"), ("EMAIL", "someone@example.org"))
    }
    world = {
        "PATH": os.environ["PATH"],
        "HOME": str(folder),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        **who,
        **({} if at is None else {"GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at}),
    }
    ran = subprocess.run(  # noqa: S603
        ["git", *arguments],  # noqa: S607
        cwd=folder,
        env=world,
        input=typed,
        capture_output=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr.decode()
    return ran.stdout


@dataclass
class Kept:
    """One repository of it."""

    name: str
    bare: Path
    private: bool = True
    default: str = "main"
    archived: bool = False
    writes: bool = True
    pulls: list[dict[str, Any]] = field(default_factory=list)
    runs: list[dict[str, Any]] = field(default_factory=list)
    jobs: dict[int, list[dict[str, Any]]] = field(default_factory=dict)

    def at(self, branch: str) -> str | None:
        found = git(self.bare, "for-each-ref", "--format=%(objectname)", f"refs/heads/{branch}")
        return found or None

    def names(self) -> dict[str, str]:
        lines = git(self.bare, "for-each-ref", "--format=%(refname) %(objectname)").splitlines()
        return dict(line.split(" ") for line in lines)

    def run(self, number: int, commit: str, branch: str, **more: Any) -> dict[str, Any]:
        """A run as GitHub tells it, added to the others."""
        whole = {
            **{"id": number, "name": "CI", "path": ".github/workflows/ci.yml", "event": "push"},
            **{"status": "completed", "conclusion": "success", "run_attempt": 1},
            **{"head_sha": commit, "head_branch": branch},
            "repository": {"full_name": self.name},
            "head_repository": {"full_name": self.name},
            **more,
        }
        self.runs.append(whole)
        return whole


class FalseGitHub(httpx.AsyncBaseTransport):
    """What is behind the client."""

    def __init__(self, folder: Path, key: str) -> None:
        self.folder, self.key = folder, key
        self.kept: dict[str, Kept] = {}
        self.asked: list[httpx.Request] = []
        self.until: str | None = "2027-03-01 10:00:00 UTC"
        self.answers: list[httpx.Response | Exception] = []
        """What it says to the next requests instead of its own answer, one after another."""
        self.between: Any = None
        """Called once, just before the next push is taken: what somebody else does meanwhile."""

    def holds(self, name: str, **how: Any) -> Kept:
        bare = self.folder / name.casefold()
        bare.mkdir(parents=True)
        kept = Kept(name, bare, **how)
        git(bare, "init", "--quiet", "--bare", f"--initial-branch={kept.default}", ".")
        git(bare, "config", "http.receivepack", "true")
        self.kept[name.casefold()] = kept
        return kept

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        await request.aread()
        self.asked.append(request)
        if self.answers:
            instead = self.answers.pop(0)
            if isinstance(instead, Exception):
                raise instead
            return instead
        if request.url.scheme != "https" or request.url.host not in HOSTS:
            raise httpx.ConnectError(f"nobody is at {request.url.host}")
        if request.url.host == "github.com":
            return await asyncio.to_thread(self._git, request)
        if request.headers.get("authorization") != f"Bearer {self.key}":
            return httpx.Response(401, json={"message": "Bad credentials"})
        return self._api(request)

    # --- git ------------------------------------------------------------------------------------

    def _git(self, request: httpx.Request) -> httpx.Response:
        both = base64.b64encode(f"x-access-token:{self.key}".encode()).decode()
        if request.headers.get("authorization") != f"Basic {both}":
            return httpx.Response(401, text="Invalid username or token.")
        owner, name, *rest = request.url.path.strip("/").split("/")
        kept = self.kept.get(f"{owner}/{name.removesuffix('.git')}".casefold())
        if kept is None:
            return httpx.Response(404, text="Repository not found.")
        if self.between is not None and request.method == "POST":
            self.between, meanwhile = None, self.between
            meanwhile(kept)
        world = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.folder),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_PROJECT_ROOT": str(kept.bare),
            "GIT_HTTP_EXPORT_ALL": "1",
            "PATH_INFO": "/" + "/".join(rest),
            "QUERY_STRING": request.url.query.decode(),
            "REQUEST_METHOD": request.method,
            "CONTENT_TYPE": request.headers.get("content-type", ""),
            "CONTENT_LENGTH": str(len(request.content)),
            "REMOTE_USER": "somebody",
            "REMOTE_ADDR": "127.0.0.1",
        }
        ran = subprocess.run(  # noqa: S603
            ["git", "http-backend"],  # noqa: S607
            input=request.content,
            env=world,
            capture_output=True,
            check=True,
        )
        head, _, body = ran.stdout.partition(b"\r\n\r\n")
        code, headers = 200, []
        for line in head.decode().split("\r\n"):
            named, _, said = line.partition(": ")
            if named == "Status":
                code = int(said[:3])
            else:
                headers.append((named, said))
        return httpx.Response(code, headers=headers, content=body)

    # --- the rest -------------------------------------------------------------------------------

    def _api(self, request: httpx.Request) -> httpx.Response:
        road = request.url.raw_path.decode().partition("?")[0]  # a branch may have a «/» in it
        _, owner, name, *rest = (unquote(one) for one in road.strip("/").split("/"))
        kept = self.kept.get(f"{owner}/{name}".casefold())
        if kept is None:
            return httpx.Response(404, json={"message": "Not Found"})
        asked = {one: said[0] for one, said in parse_qs(request.url.query.decode()).items()}
        headers = (
            {} if self.until is None else {"github-authentication-token-expiration": self.until}
        )
        body = json.loads(request.content) if request.content else {}
        match (request.method, rest):
            case ("GET", []):
                return httpx.Response(200, headers=headers, json=_repository(kept))
            case ("GET", ["commits", commit]):
                return self._commit(kept, commit)
            case ("GET", ["compare", both]):
                return self._compared(kept, *both.split("..."))
            case ("GET", ["contents", *folder]):
                return self._contents(kept, "/".join(folder), asked["ref"])
            case ("GET", ["pulls"]):
                return httpx.Response(200, json=self._pulls(kept, asked))
            case ("POST", ["pulls"]):
                return self._opened(kept, body)
            case ("PATCH", ["pulls", number]):
                one = kept.pulls[int(number) - 1]
                one.update(
                    {name: body[name] for name in ("title", "body", "state") if name in body}
                )
                return httpx.Response(200, json=one)
            case ("GET", ["actions", "runs"]):
                wanted = [one for one in kept.runs if one["head_sha"] == asked["head_sha"]]
                return httpx.Response(
                    200, json={"total_count": len(wanted), "workflow_runs": wanted}
                )
            case ("GET", ["actions", "runs", number, "jobs"]):
                return httpx.Response(200, json={"jobs": kept.jobs.get(int(number), [])})
        return httpx.Response(404, json={"message": "Not Found"})

    def _commit(self, kept: Kept, commit: str) -> httpx.Response:
        if not kept.names():
            return httpx.Response(409, json={"message": "Git Repository is empty."})
        found = subprocess.run(  # noqa: S603
            ["git", "-C", str(kept.bare), "cat-file", "-e", f"{commit}^{{commit}}"],  # noqa: S607
            capture_output=True,
            check=False,
        )
        code = 200 if found.returncode == 0 else 422
        return httpx.Response(
            code, json={"sha": commit} if code == 200 else {"message": "No commit"}
        )

    def _compared(self, kept: Kept, base: str, head: str) -> httpx.Response:
        """How ``head`` is with ``base``; it says «not found» when one of the two is not there, and
        when they have no commit in common."""
        both = [_whole(kept, one) for one in (base, head)]
        if None in both or not _git_says(kept.bare, "merge-base", *map(str, both)):
            return httpx.Response(404, json={"message": "Not Found"})
        asks = ("rev-list", "--left-right", "--count", f"{both[0]}...{both[1]}")
        behind, ahead = map(int, git(kept.bare, *asks).split())
        how = (
            ("diverged" if behind else "ahead") if ahead else ("behind" if behind else "identical")
        )
        return httpx.Response(200, json={"status": how, "ahead_by": ahead, "behind_by": behind})

    def _contents(self, kept: Kept, path: str, ref: str) -> httpx.Response:
        at = _whole(kept, ref)
        if at is None:
            return httpx.Response(404, json={"message": f"No commit found for the ref {ref}"})
        kind = _git_says(kept.bare, "cat-file", "-t", f"{at}:{path}").strip()
        if not kind:
            return httpx.Response(404, json={"message": "Not Found"})
        if kind == b"blob":
            held = said_by_git(kept.bare, "cat-file", "blob", f"{at}:{path}")
            there = {"type": "file", "encoding": "base64", "size": len(held)}
            whole = base64.encodebytes(held).decode()
            return httpx.Response(200, json={**there, "content": whole})
        listed = []
        for line in git(kept.bare, "ls-tree", "-l", f"{at}:{path}").splitlines():
            (mode, what, sha, size), name = line.split("\t")[0].split(), line.split("\t")[1]
            of_it = "dir" if what == "tree" else "symlink" if mode == "120000" else "file"
            much = int(size) if size.isdigit() else 0
            listed.append(
                {"type": of_it, "size": much, "name": name, "path": f"{path}/{name}", "sha": sha}
            )
        return httpx.Response(200, json=listed)

    def _pulls(self, kept: Kept, asked: dict[str, str]) -> list[dict[str, Any]]:
        branch = asked["head"].partition(":")[2]
        there = [
            one
            for one in kept.pulls
            if one["head"]["ref"] == branch
            and one["base"]["ref"] == asked.get("base", one["base"]["ref"])
        ]
        wanted = asked.get("state", "open")
        return [one for one in reversed(there) if wanted == "all" or one["state"] == wanted]

    def _opened(self, kept: Kept, body: dict[str, Any]) -> httpx.Response:
        commit = kept.at(body["head"])
        already = any(
            one["state"] == "open"
            and (one["head"]["ref"], one["base"]["ref"]) == (body["head"], body["base"])
            for one in kept.pulls
        )
        if commit is None or kept.at(body["base"]) is None or already:
            return httpx.Response(422, json={"message": "Validation Failed"})
        one = {
            **{"number": len(kept.pulls) + 1, "state": "open", "merged_at": None},
            **{"title": body["title"], "body": body["body"], "draft": body["draft"]},
            "head": {"ref": body["head"], "sha": commit, "repo": {"full_name": kept.name}},
            "base": {"ref": body["base"]},
        }
        kept.pulls.append(one)
        return httpx.Response(201, json=one)


def _git_says(bare: Path, *arguments: str) -> bytes:
    """What it says, and nothing when it says no."""
    ran = subprocess.run(  # noqa: S603
        ["git", "-C", str(bare), *arguments],  # noqa: S607
        capture_output=True,
        check=False,
    )
    return ran.stdout if ran.returncode == 0 else b""


def _whole(kept: Kept, name: str) -> str | None:
    """The commit a branch is at, or the one of that name."""
    asks = ("rev-parse", "--verify", "--quiet", "--end-of-options")
    for one in (f"refs/heads/{name}^{{commit}}", f"{name}^{{commit}}"):
        found = _git_says(kept.bare, *asks, one).decode().strip()
        if found:
            return found
    return None


def _repository(kept: Kept) -> dict[str, Any]:
    return {
        "full_name": kept.name,
        "private": kept.private,
        "visibility": "private" if kept.private else "public",
        "default_branch": kept.default,
        "archived": kept.archived,
        "disabled": False,
        "permissions": {"admin": True, "push": kept.writes, "pull": True},
    }
