"""Whether GitHub starts a workflow for ELA's branch, read from the file (M14.7, ADR 0085 §7).

Pure, and it guesses nothing: what depends on which files a commit touches, and whatever cannot be
read, is :data:`~ela.ports.Starts.PERHAPS`. The file is the project's: it is read as plain strings,
no tag of it makes an object, and a pattern that would keep a comparison busy is not compared.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Any, Final

import yaml  # type: ignore[import-untyped]

from ela.ports import Starts, Workflow

__all__ = ["FOLDER", "MOST", "expected", "is_one", "together", "unread", "workflow_of"]

FOLDER: Final = ".github/workflows"
MOST: Final = 200_000
"""How many bytes of a workflow are read."""
_PATTERN_MOST: Final = 200
_WILD_MOST: Final = 4
"""How many wildcards a pattern may have to be compared at all."""
_SECRET: Final = re.compile(
    r"\bsecrets\s*(?:\.\s*([A-Za-z_]\w*)|\[\s*['\"]([A-Za-z_]\w*)['\"]\s*\])"
)
_EVERY_SECRET: Final = re.compile(r"\bsecrets\s*:\s*['\"]?inherit\b|\(\s*secrets\s*\)")
EVERY: Final = "*"
"""In the place of a name: the workflow hands over every secret there is."""
_AT_A_PULL_REQUEST: Final = frozenset({"opened", "synchronize"})


def workflow_of(path: str, content: bytes, branch: str, base: str) -> Workflow:
    """The workflow in ``path``: whether it starts at a push of ``branch``, and at the pull request
    of it into ``base``."""
    text = content.decode(errors="replace")
    names = {one or other for one, other in _SECRET.findall(text)}
    if _EVERY_SECRET.search(text) is not None:
        names.add(EVERY)
    push, pull = _starts(text, branch, base) if len(content) <= MOST else _UNREAD
    return Workflow(path, push, pull, tuple(sorted(names)))


_UNREAD: Final = (Starts.PERHAPS, Starts.PERHAPS)


def is_one(name: str) -> bool:
    """Whether GitHub takes a file of that name, in that folder, for a workflow."""
    return name.endswith((".yml", ".yaml"))


def unread(path: str) -> Workflow:
    """A workflow of which ELA knows the name alone: it may start, and with everything."""
    return Workflow(path, *_UNREAD, (EVERY,))


def together(ours: Sequence[Workflow], there: Sequence[Workflow]) -> tuple[Workflow, ...]:
    """The workflows of the work and the ones of the branch it goes into. **At a pull request
    GitHub runs the two together**: one that is only ``there`` starts too, and of one that is not
    the same in both ELA does not say which wins."""
    known = {one.path: one for one in there}
    mine = {one.path for one in ours}
    return (
        *(one if one.path not in known else _both(one, known[one.path]) for one in ours),
        *(replace(one, push=Starts.NO) for one in there if one.path not in mine),
    )


def _both(ours: Workflow, there: Workflow) -> Workflow:
    same = ours.pull_request is there.pull_request
    return replace(
        ours,
        pull_request=ours.pull_request if same else Starts.PERHAPS,
        secrets=tuple(sorted({*ours.secrets, *there.secrets})),
    )


_STARTS_NOTHING: Final = re.compile(
    rb"\[(?:skip ci|ci skip|no ci|skip actions|actions skip)\]|^skip-checks: ?true\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def expected(workflow: Workflow, words: bytes) -> Workflow:
    """``workflow`` for a commit with these ``words``, which are of whoever worked. **Some of them
    tell GitHub to start nothing**, and then what may start would be taken for something there is
    not: it is expected as the others are, and that it did not come is told."""
    if _STARTS_NOTHING.search(words) is None:
        return workflow
    push, pull = (
        Starts.YES if one is Starts.PERHAPS else one
        for one in (workflow.push, workflow.pull_request)
    )
    return replace(workflow, push=push, pull_request=pull)


def _starts(text: str, branch: str, base: str) -> tuple[Starts, Starts]:
    try:
        # Strings alone: for the usual loader the key «on» is the word «true».
        read = yaml.load(text, Loader=yaml.BaseLoader)  # noqa: S506
    except (yaml.YAMLError, RecursionError, ValueError):
        return _UNREAD
    if not isinstance(read, dict) or "on" not in read:
        return _UNREAD
    events = read["on"]
    if isinstance(events, str):
        events = {events: ""}
    elif isinstance(events, list):
        events = {one: "" for one in events if isinstance(one, str)}
    push = _of_a_push(events["push"], branch) if "push" in events else Starts.NO
    pull = _of_a_pull(events["pull_request"], base) if "pull_request" in events else Starts.NO
    if "pull_request_target" in events and pull is Starts.NO:
        pull = Starts.PERHAPS  # GitHub reads that one from the branch it goes into
    return push, pull


def _of_a_push(how: Any, branch: str) -> Starts:
    if how in ("", "null", "~"):
        return Starts.YES
    if not isinstance(how, dict):
        return Starts.PERHAPS
    of_branches = not {"branches", "branches-ignore"}.isdisjoint(how)
    if not of_branches and not {"tags", "tags-ignore"}.isdisjoint(how):
        return Starts.NO
    return _by_paths(how, _by_branch(how, branch))


def _of_a_pull(how: Any, base: str) -> Starts:
    if how in ("", "null", "~"):
        return Starts.YES
    if not isinstance(how, dict):
        return Starts.PERHAPS
    starts = _by_paths(how, _by_branch(how, base))
    if "types" not in how or starts is Starts.NO:
        return starts
    named = _AT_A_PULL_REQUEST.intersection(_words(how["types"]) or ())
    if not named:
        return Starts.NO if _words(how["types"]) else Starts.PERHAPS
    return starts if named == _AT_A_PULL_REQUEST else Starts.PERHAPS


def _by_paths(how: dict[str, Any], starts: Starts) -> Starts:
    if starts is Starts.YES and not {"paths", "paths-ignore"}.isdisjoint(how):
        return Starts.PERHAPS
    return starts


def _by_branch(how: dict[str, Any], branch: str) -> Starts:
    if "branches" in how and "branches-ignore" in how:
        return Starts.PERHAPS  # GitHub takes one of the two
    if "branches" in how:
        named = _words(how["branches"])
        if not named:
            return Starts.PERHAPS
        taken = False
        for one in named:
            matches = _matches(one.removeprefix("!"), branch)
            if matches is None:
                return Starts.PERHAPS
            if matches:
                taken = not one.startswith("!")
        return Starts.YES if taken else Starts.NO
    if "branches-ignore" in how:
        left = [_matches(one, branch) for one in _words(how["branches-ignore"]) or ()]
        if not left or (None in left and True not in left):
            return Starts.PERHAPS
        return Starts.NO if True in left else Starts.YES
    return Starts.YES


def _words(found: Any) -> Sequence[str] | None:
    if isinstance(found, str):
        return (found,) if found else None
    if isinstance(found, list) and all(isinstance(one, str) and one for one in found):
        return found
    return None


_PIECE: Final = re.compile(
    r"\\(.)|(\*\*)|(\*)|([?+])|(\[[A-Za-z0-9-]+\])|([^\\*?+\[\]])", re.DOTALL
)


def _matches(pattern: str, name: str) -> bool | None:
    """Whether GitHub's ``pattern`` takes ``name``; ``None`` when ELA does not compare it."""
    if len(pattern) > _PATTERN_MOST:
        return None
    built, at, wild, repeats = "", 0, 0, True
    while at < len(pattern):
        found = _PIECE.match(pattern, at)
        if found is None:
            return None
        escaped, every, some, often, listed, plain = found.groups()
        at = found.end()
        if every or some:
            built += ".*" if every else "[^/]*"
            wild, repeats = wild + 1, True
        elif often:
            if repeats:  # there is no character before it to repeat
                return None
            built += often
            wild, repeats = wild + 1, True
        else:
            built += listed or re.escape(escaped or plain)
            repeats = False
    if wild > _WILD_MOST:
        return None
    try:
        return re.fullmatch(built, name, re.DOTALL) is not None
    except re.error:
        return None
