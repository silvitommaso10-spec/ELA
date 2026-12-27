"""GitHub over the network (port :class:`~ela.ports.CodeHost`; M14.7, ADR 0085).

**Two hosts, and both are written here**: who names a repository names ``owner/name`` and never an
address, a redirect is not followed — it would carry the key where GitHub says —, and nothing of the
environment changes where a request goes. **The only branch it writes is one of ELA's**, whoever
asks: :data:`OURS` is compared here again, after the tool and after the Guardian. No request merges,
closes or deletes, and a test reads every one there is.

What GitHub answers is content from outside: an error of this module says what it means in ELA's
words, and never repeats a sentence of it. The key is in one header, made here, for one request.
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import ssl
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, Final
from urllib.parse import quote

import httpx
from pydantic import SecretStr

from ela.domain import GITHUB, LINE_CHARS, REPOSITORY_PATTERN, ErrorMetadata, visible
from ela.infrastructure.github.key import read_key
from ela.infrastructure.github.wire import NotGit, answer_of, names_of, to_move
from ela.infrastructure.github.workflows import FOLDER, MOST, is_one, unread, workflow_of
from ela.ports import (
    BRANCH_MOVED,
    GITHUB_BUSY,
    GITHUB_KEY,
    GITHUB_REFUSED,
    NO_NETWORK,
    RemotePull,
    RemoteRepository,
    RemoteRun,
    Workflow,
)

__all__ = ["OURS", "GitHubHost"]

_API: Final = "https://api.github.com"
_VERSION: Final = "2022-11-28"
OURS: Final = re.compile(r"ela/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
"""The branches of ELA's: one for each project, named with its id."""
_NAME: Final = re.compile(REPOSITORY_PATTERN)
_SECONDS: Final = 30.0
_PACK_SECONDS: Final = 600.0
"""How long a request may take, and one that carries a pack."""
_READ_MOST: Final = 20_000_000
_PAGE: Final = 100
_WORKFLOWS_READ: Final = 40
"""How many workflows of the main branch are read, one request each: of the others ELA says that
they may start."""
_PUSHED: Final = "application/x-git-receive-pack-request"
_EVENTS: Final = frozenset({"push", "pull_request"})
_WENT_WRONG: Final = frozenset({"failure", "timed_out", "startup_failure"})
"""What GitHub says of a job, a step or a run that ended with a no."""


class _Failed(Exception):
    def __init__(self, code: str, why: str) -> None:
        super().__init__(code)
        self.error = ErrorMetadata(code=code, message=why)


class GitHubHost:
    """Implements :class:`~ela.ports.CodeHost`."""

    __slots__ = ("_file", "_transport")

    def __init__(
        self, token_file: Path | None, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        """``token_file`` is read again at every request. ``transport`` is for the tests: there is
        one road through a request, and what is behind it is all they can change."""
        self._file = token_file
        self._transport = transport

    # --- the repository -------------------------------------------------------------------------

    async def repository(self, name: str) -> RemoteRepository | ErrorMetadata:
        try:
            found, headers = await self._read(f"/repos/{_named(name)}")
            private, branch = found.get("private"), found.get("default_branch")
            whole, may = found.get("full_name"), found.get("permissions")
            if not isinstance(whole, str) or whole.casefold() != name.casefold():
                raise _Failed(GITHUB_REFUSED, _ANOTHER_NAME)
            if not isinstance(private, bool) or not isinstance(branch, str) or not branch:
                raise _unread()
            if found.get("archived") is not False or found.get("disabled") is True:
                raise _Failed(GITHUB_REFUSED, "the repository is archived: nothing goes there")
            if not isinstance(may, dict) or may.get("push") is not True:
                raise _Failed(GITHUB_REFUSED, "you cannot write in that repository")
        except _Failed as failed:
            return failed.error
        return RemoteRepository(whole, private, branch, _until(headers))

    async def has(self, name: str, commit: str) -> bool | ErrorMetadata:
        try:
            road = f"/repos/{_named(name)}/commits/{_commit(commit)}"
            answer = await self._ask("GET", f"{_API}{road}", allowed=(404, 409, 422))
            if answer.status_code == httpx.codes.NOT_FOUND:
                # It may be of the whole repository: then nobody knows whether the commit is there.
                await self._read(f"/repos/{_named(name)}")
        except _Failed as failed:
            return failed.error
        return answer.status_code == httpx.codes.OK

    async def holds(self, name: str, branch: str, commit: str) -> bool | ErrorMetadata:
        # The files that differ are on the first page alone, and nobody reads them.
        asked = {"per_page": "1", "page": "2"}
        try:
            both = f"{_commit(commit)}...{quote(branch, safe='', errors='replace')}"
            road = f"{_API}/repos/{_named(name)}/compare/{both}"
            answer = await self._ask("GET", road, params=asked, allowed=(404, 409, 422))
            if not answer.is_success:
                await self._read(f"/repos/{_named(name)}")  # as above
                return False
            how = _field(_json(answer), "status")
            if how not in ("ahead", "identical", "behind", "diverged"):
                raise _unread()
        except _Failed as failed:
            return failed.error
        return how in ("ahead", "identical")

    async def heads(self, name: str) -> Mapping[str, str] | ErrorMetadata:
        try:
            return await self._heads(name)
        except _Failed as failed:
            return failed.error

    async def _heads(self, name: str) -> Mapping[str, str]:
        road = f"{GITHUB}/{_named(name)}.git/info/refs?service=git-receive-pack"
        answer = await self._ask("GET", road, git=True)
        try:
            return names_of(answer.content)
        except NotGit:
            raise _unread() from None

    # --- the push -------------------------------------------------------------------------------

    async def push(
        self, name: str, branch: str, old: str | None, new: str, pack: bytes
    ) -> ErrorMetadata | None:
        whole = f"refs/heads/{branch}"
        try:
            if OURS.fullmatch(branch) is None:
                raise _Failed(GITHUB_REFUSED, "that is not a branch of ELA's: nothing left")
            answer = await self._ask(
                "POST",
                f"{GITHUB}/{_named(name)}.git/git-receive-pack",
                git=True,
                content=to_move(whole, None if old is None else _commit(old), _commit(new), pack),
            )
            try:
                said = answer_of(answer.content, whole)
            except NotGit:
                raise _unread() from None
            if said.moved:
                return None
            there = (await self._heads(name)).get(whole)
        except _Failed as failed:
            return failed.error
        if there == new:
            return None
        if there != old:
            why = "the branch on GitHub moved while ELA was sending: nothing of it was touched"
            return ErrorMetadata(code=BRANCH_MOVED, message=why)
        return ErrorMetadata(code=GITHUB_REFUSED, message=_why_not(said.why))

    # --- the pull request -----------------------------------------------------------------------

    async def pull(self, name: str, branch: str, base: str) -> RemotePull | ErrorMetadata | None:
        owner = _named(name).partition("/")[0]
        asked = {
            **{"head": f"{owner}:{branch}", "base": base, "state": "all", "sort": "created"},
            **{"direction": "desc", "per_page": str(_PAGE)},
        }
        try:
            answer = await self._ask("GET", f"{_API}/repos/{name}/pulls", params=asked)
            found = [
                _pull(one)
                for one in _list(_json(answer))
                if (_of(one, "head", "ref"), _of(one, "base", "ref")) == (branch, base)
                and _is(_of(one, "head", "repo"), name)
            ]
        except _Failed as failed:
            return failed.error
        return next((one for one in found if one.open), found[0] if found else None)

    async def open_pull(
        self, name: str, branch: str, base: str, title: str, body: str
    ) -> RemotePull | ErrorMetadata:
        asked = {"title": title, "body": body, "head": branch, "base": base}
        try:
            if OURS.fullmatch(branch) is None:
                raise _Failed(GITHUB_REFUSED, "that is not a branch of ELA's: nothing was opened")
            road = f"{_API}/repos/{_named(name)}/pulls"
            answer = await self._ask(
                "POST", road, body={**asked, "draft": False, "maintainer_can_modify": False}
            )
            return _pull(_json(answer))
        except _Failed as failed:
            return failed.error

    async def set_words(
        self, name: str, number: int, title: str, body: str
    ) -> ErrorMetadata | None:
        try:
            road = f"{_API}/repos/{_named(name)}/pulls/{number:d}"
            await self._ask("PATCH", road, body={"title": title, "body": body})
        except _Failed as failed:
            return failed.error
        return None

    # --- the checks -----------------------------------------------------------------------------

    async def workflows(
        self, name: str, branch: str, base: str
    ) -> tuple[Workflow, ...] | ErrorMetadata:
        road = f"/repos/{_named(name)}/contents/{FOLDER}"
        at = {"ref": base}
        try:
            answer = await self._ask("GET", f"{_API}{road}", params=at, allowed=(404,))
            if not answer.is_success:
                await self._read(f"/repos/{_named(name)}")  # it may be of the whole repository
                return ()
            found: list[Workflow] = []
            for one in _list(_json(answer)):
                called, kind, size = (_field(one, it) for it in ("name", "type", "size"))
                if not isinstance(called, str) or "/" in called:
                    raise _unread()
                if kind == "dir" or not is_one(called):
                    continue
                path = f"{FOLDER}/{called.encode(errors='replace').decode()}"
                reads = kind == "file" and type(size) is int and size <= MOST
                held = None
                if reads and len(found) < _WORKFLOWS_READ:
                    whole = f"{_API}{road}/{quote(called, safe='', errors='replace')}"
                    held = _held(await self._ask("GET", whole, params=at, allowed=(404,)))
                found.append(
                    unread(path)
                    if held is None
                    # A long one takes a third of a second, and ELA goes on with the rest.
                    else await asyncio.to_thread(workflow_of, path, held, branch, base)
                )
        except _Failed as failed:
            return failed.error
        return tuple(found)

    async def runs(
        self, name: str, branch: str, commit: str
    ) -> tuple[RemoteRun, ...] | ErrorMetadata:
        asked = {"head_sha": _commit(commit), "branch": branch, "per_page": str(_PAGE)}
        try:
            road = f"{_API}/repos/{_named(name)}/actions/runs"
            found = _json(await self._ask("GET", road, params=asked))
            listed = _list(_field(found, "workflow_runs"))
            if len(listed) >= _PAGE:
                raise _Failed(GITHUB_REFUSED, "there are too many runs of that commit to read")
            last: dict[tuple[str, str], RemoteRun] = {}
            for one in listed:
                # GitHub was asked for these alone. A run of anything else would be another's yes.
                ours = _field(one, "head_sha") == commit and _field(one, "head_branch") == branch
                here = _is(_field(one, "repository"), name)
                if not (ours and here and _is(_field(one, "head_repository"), name)):
                    continue
                run = _run(one)
                before = last.get((run.workflow, run.event))
                if run.event in _EVENTS and (before is None or before.id < run.id):
                    last[(run.workflow, run.event)] = run
        except _Failed as failed:
            return failed.error
        return tuple(last.values())

    async def failed(self, name: str, run: int) -> tuple[str, ...] | ErrorMetadata:
        try:
            road = f"{_API}/repos/{_named(name)}/actions/runs/{run:d}/jobs"
            asked = {"filter": "latest", "per_page": str(_PAGE)}
            jobs = _list(_field(_json(await self._ask("GET", road, params=asked)), "jobs"))
        except _Failed as failed:
            return failed.error
        said = []
        for job in jobs:
            if _field(job, "conclusion") not in _WENT_WRONG:
                continue
            steps = _field(job, "steps")
            wrong = [
                str(_field(one, "name"))
                for one in (steps if isinstance(steps, list) else [])
                if _field(one, "conclusion") in _WENT_WRONG
            ]
            line = f"{_field(job, 'name')}: {wrong[0]}" if wrong else str(_field(job, "name"))
            said.append(visible(line, lines=False)[:LINE_CHARS] or "a job with no name")
        return tuple(said)

    # --- one request ----------------------------------------------------------------------------

    async def _read(self, road: str) -> tuple[dict[str, Any], httpx.Headers]:
        answer = await self._ask("GET", f"{_API}{road}")
        found = _json(answer)
        if not isinstance(found, dict):
            raise _unread()
        return found, answer.headers

    async def _ask(
        self,
        method: str,
        url: str,
        *,
        git: bool = False,
        params: Mapping[str, str] | None = None,
        body: Mapping[str, object] | None = None,
        content: bytes | None = None,
        allowed: tuple[int, ...] = (),
    ) -> httpx.Response:
        """One request, with the key, to one of the two hosts; :class:`_Failed` for every answer
        that is not a yes and not ``allowed``."""
        key = read_key(self._file)
        if isinstance(key, ErrorMetadata):
            raise _Failed(key.code, key.message)
        seconds = _SECONDS if content is None else _PACK_SECONDS
        try:
            async with (
                asyncio.timeout(seconds),
                httpx.AsyncClient(
                    transport=self._transport,
                    verify=_closed(),
                    trust_env=False,
                    follow_redirects=False,
                    timeout=httpx.Timeout(seconds, connect=_SECONDS),
                ) as client,
                client.stream(
                    method,
                    url,
                    params=None if params is None else dict(params),
                    json=None if body is None else dict(body),
                    content=content,
                    headers=_headers(key, git=git, pack=content is not None),
                ) as answer,
            ):
                read = b""
                async for piece in answer.aiter_bytes():
                    read += piece
                    if len(read) > _READ_MOST:
                        raise _Failed(GITHUB_REFUSED, "GitHub answered more than ELA reads")
        except (httpx.HTTPError, OSError) as error:
            why = f"GitHub was not reached: {type(error).__name__}"
            raise _Failed(NO_NETWORK, why) from None
        whole = httpx.Response(answer.status_code, headers=_plain(answer.headers), content=read)
        if whole.is_success or whole.status_code in allowed:
            return whole
        raise _refusal(whole)


def _closed() -> ssl.SSLContext:
    """Whom a request is told to, checked as ever, and **no file with what would open it**: Python
    writes one by itself when ``SSLKEYLOGFILE`` names it, and the key is in what it opens."""
    context = httpx.create_ssl_context(trust_env=False)
    context.keylog_filename = None  # type: ignore[assignment]
    return context


def _headers(key: SecretStr, *, git: bool, pack: bool) -> dict[str, str]:
    """What goes with a request. GitHub's git takes the key as a password, and looks at no name."""
    said = {"User-Agent": "ELA"}
    if not git:
        return said | {
            "Authorization": f"Bearer {key.get_secret_value()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": _VERSION,
        }
    both = base64.b64encode(f"x-access-token:{key.get_secret_value()}".encode()).decode()
    return said | {"Authorization": f"Basic {both}"} | ({"Content-Type": _PUSHED} if pack else {})


def _plain(headers: httpx.Headers) -> httpx.Headers:
    """The headers of an answer that was read already: nothing is left to unpack or to count."""
    gone = ("content-encoding", "content-length", "transfer-encoding")
    return httpx.Headers([(name, one) for name, one in headers.items() if name not in gone])


_ANOTHER_NAME: Final = "the repository has another name now: say its name again"


def _refusal(answer: httpx.Response) -> _Failed:
    """What an answer that is not a yes means, in ELA's words."""
    code = answer.status_code
    if code == 401:
        return _Failed(GITHUB_KEY, "GitHub does not take the key: it may be over")
    limited = answer.headers.get("x-ratelimit-remaining") == "0" or "retry-after" in answer.headers
    if code >= 500 or code in (408, 429) or (code == 403 and limited):
        return _Failed(GITHUB_BUSY, f"GitHub cannot now: it answered {code}")
    if 300 <= code < 400:
        return _Failed(GITHUB_REFUSED, _ANOTHER_NAME)
    if code == 403:
        wants = answer.headers.get("x-accepted-github-permissions", "")
        named = f": it wants {wants}" if re.fullmatch(r"[a-z_=;, ]{1,200}", wants) else ""
        return _Failed(GITHUB_REFUSED, f"the key does not allow it{named}")
    if code == 404:
        why = "there is no such repository, or the key was not given it"
        return _Failed(GITHUB_REFUSED, why)
    return _Failed(GITHUB_REFUSED, f"GitHub said no: it answered {code}")


def _why_not(said: bytes) -> str:
    """Why GitHub did not move the branch, as far as its answer lets one say it."""
    if b"workflow" in said:
        return (
            "GitHub does not take a new workflow from ELA's key, and ELA asks for no key that "
            "could: put the files of .github/workflows on GitHub yourself, on any branch, and "
            "then tell ELA to go on"
        )
    if b"rule" in said or b"protected" in said:
        return "a rule of the repository does not let the branch in"
    return "GitHub did not take the branch, and nothing of it changed"


def _unread() -> _Failed:
    return _Failed(GITHUB_REFUSED, "what answered is not what GitHub says: ELA does not go on")


def _named(name: str) -> str:
    if _NAME.fullmatch(name) is None:
        raise _Failed(GITHUB_REFUSED, "that is not the name of a repository")
    return name


def _commit(commit: str) -> str:
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit) is None:
        raise ValueError("not a commit")
    return commit


def _until(headers: httpx.Headers) -> datetime | None:
    """When the key is over: GitHub writes it as a day, an hour and a zone."""
    said = headers.get("github-authentication-token-expiration", "").replace("UTC", "+0000")
    try:
        return datetime.strptime(said, "%Y-%m-%d %H:%M:%S %z")
    except ValueError:
        return None


def _json(answer: httpx.Response) -> Any:
    try:
        return json.loads(answer.content)
    except (ValueError, RecursionError):
        raise _unread() from None


def _field(one: Any, name: str) -> Any:
    return one.get(name) if isinstance(one, dict) else None


def _of(one: Any, *names: str) -> Any:
    for name in names:
        one = _field(one, name)
    return one


def _list(found: Any) -> list[Any]:
    if not isinstance(found, list):
        raise _unread()
    return found


def _held(answer: httpx.Response) -> bytes | None:
    """The bytes of a file as GitHub tells them, if it does: not of a large one."""
    found = _json(answer) if answer.is_success else None
    said = _field(found, "content")
    if _field(found, "encoding") != "base64" or not isinstance(said, str):
        return None
    try:
        return base64.b64decode(said)
    except ValueError:
        return None


def _is(repository: Any, name: str) -> bool:
    whole = _field(repository, "full_name")
    return isinstance(whole, str) and whole.casefold() == name.casefold()


def _pull(one: Any) -> RemotePull:
    number, state, title = (_field(one, name) for name in ("number", "state", "title"))
    commit = _of(one, "head", "sha")
    if type(number) is not int or not all(isinstance(it, str) for it in (state, title, commit)):
        raise _unread()
    return RemotePull(number, state == "open", title, commit)


def _run(one: Any) -> RemoteRun:
    number, path, event = (_field(one, name) for name in ("id", "path", "event"))
    status, conclusion = _field(one, "status"), _field(one, "conclusion")
    if type(number) is not int or not all(isinstance(it, str) for it in (path, event, status)):
        raise _unread()
    if not (conclusion is None or isinstance(conclusion, str)):
        raise _unread()
    return RemoteRun(number, _FROM.sub(r"\1", path), event, status, conclusion)


_FROM: Final = re.compile(r"^(.*?\.ya?ml)@.*$", re.DOTALL)
"""A workflow, and the branch or the commit GitHub may say it took it from: a name may have an «@»
of its own."""
