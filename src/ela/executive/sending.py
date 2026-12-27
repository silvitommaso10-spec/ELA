"""What a leg does on GitHub, and what it would do (M14.7, ADR 0085 §4-§8).

**What the question says and what the leg does come from one reading**, :meth:`ProjectSender.look`:
the tool asks it before the user is asked, and the leg asks it again after their yes. If the two do
not say the same thing nothing leaves, and the user is asked again: a repository that became public
meanwhile, a commit of theirs that would go out with it, a branch that somebody moved.

Every refusal here comes before the question, and says why in ELA's words: they go where the audit
does, so a commit is named by its id and never by what it says.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Final

from ela.domain import (
    ELA_FIRST_COMMIT,
    LINE_CHARS,
    CopyMade,
    ErrorMetadata,
    LegTrade,
    Project,
    ProjectEvent,
    ProjectId,
    PullRequestSet,
    RemoteChecked,
    RemoteSays,
    WorkPushed,
    amount,
)
from ela.executive.moves import Leg, agreed, stages_closed
from ela.executive.remote import (
    IN_PROGRESS,
    NOES,
    OnGitHub,
    branch_of,
    judged,
    on_github,
    pull_words,
    pushed_last,
)
from ela.ports import (
    BRANCH_MOVED,
    ELA_ITSELF,
    GITHUB_REFUSED,
    PROJECT_NOT_NOW,
    SENDING_CHANGED,
    Agreed,
    Clock,
    CodeHost,
    ProjectSession,
    RemotePull,
    RemoteRepository,
    Sending,
    ToSend,
    Workflow,
)

__all__ = ["LOOK_EVERY", "ProjectSender", "WhereItGoes", "not_there"]

LOOK_EVERY: Final = 20.0
"""How many seconds between two looks at the checks: 180 an hour, of the 5000 GitHub answers."""
_FAILED_MOST: Final = 20
"""How many jobs that did not pass are named."""
_IDS_MOST: Final = 5

Cut = Callable[[], ErrorMetadata | None]
"""Why nothing must leave any more, asked right before it does."""


@dataclass(frozen=True, slots=True)
class WhereItGoes:
    """What the user reads when they say to which repository the work goes (ADR 0085 §1): reading it
    writes nothing.

    ``named`` is the one they said last, and ``proposed`` the one the folder of the project calls
    its origin, which decides nothing. ``repository`` is what GitHub says of the one that was asked
    about, or ``wrong`` why the work cannot go there. ``workflows`` are the ones of the work, for
    ELA's ``branch`` of it: ``None`` before there is a copy to read them in. ``begins`` is the
    commit the work began from, when that repository has nothing of this work."""

    branch: str
    proposed: str | None = None
    named: str | None = None
    repository: RemoteRepository | None = None
    wrong: ErrorMetadata | None = None
    workflows: tuple[Workflow, ...] | None = None
    begins: str | None = None

    @property
    def reason(self) -> str | None:
        return None if self.wrong is None else self.wrong.code

    @property
    def why(self) -> str:
        return "" if self.wrong is None else self.wrong.message


@dataclass(frozen=True, slots=True)
class _Seen:
    """What there is on GitHub now, and what would be done of it."""

    sending: Sending
    base: str
    heads: Mapping[str, str]
    at: str | None
    pull: RemotePull | None
    on: OnGitHub
    repository: RemoteRepository


class ProjectSender:
    """The three gestures of ELA's on GitHub, each of one leg."""

    def __init__(self, *, sessions: ProjectSession, host: CodeHost, clock: Clock) -> None:
        self._sessions = sessions
        self._host = host
        self._clock = clock

    # What there is ------------------------------------------------------------------------------

    async def there(self, project: ProjectId, repository: str) -> RemoteRepository | ErrorMetadata:
        """The repository, if the work of a project may go there at all."""
        found = await self._host.repository(repository)
        if isinstance(found, ErrorMetadata):
            return found
        ours = await self._host.has(found.name, ELA_FIRST_COMMIT)
        if isinstance(ours, ErrorMetadata):
            return ours
        if ours:
            return _no(ELA_ITSELF, "that repository is ELA's own, or a copy of it")
        if found.default_branch == branch_of(project):
            why = (
                "the main branch of that repository is the one ELA writes for this project: "
                "choose another one on GitHub, in its settings"
            )
            return _no(GITHUB_REFUSED, why)
        return found

    async def where(
        self, project: Project, events: Sequence[ProjectEvent], asked: str | None
    ) -> WhereItGoes:
        """What there is to know of the repository ``asked`` about: without one, of the one the user
        named, or of the one their folder proposes. A folder that is gone proposes nothing."""
        on = on_github(events, {})
        named = None if on is None else on.repository
        origin = (
            None
            if project.source is None
            else await self._sessions.origin(project.id, project.source)
        )
        seen = WhereItGoes(
            branch_of(project.id), origin if isinstance(origin, str) else None, named
        )
        name = asked or named or seen.proposed
        if name is None:
            return seen
        found = await self.there(project.id, name)
        if isinstance(found, ErrorMetadata):
            return replace(seen, wrong=found)
        seen = replace(seen, repository=found)
        began = _began(events)
        if began is None:
            return seen
        starts = await self._sessions.workflows(project.id, None, seen.branch, found.default_branch)
        if isinstance(starts, ErrorMetadata):
            return replace(seen, wrong=starts)
        seen = replace(seen, workflows=starts)
        heads = await self._host.heads(found.name)
        if isinstance(heads, ErrorMetadata):
            return replace(seen, wrong=heads)
        would = await self._sessions.to_send(project.id, began, _all_of(heads), None)
        if isinstance(would, ErrorMetadata):
            return replace(seen, wrong=would)
        shared = await self._shared(found.name, would)
        if isinstance(shared, ErrorMetadata):
            return replace(seen, wrong=shared)
        return replace(seen, begins=None if shared else began)

    async def _shared(self, name: str, would: ToSend) -> bool | ErrorMetadata:
        """Whether the repository has a commit of this work: without one GitHub opens no pull
        request. Where ELA knows none of its branches, it is asked about where the work began."""
        if would.common:
            return True
        for root in would.roots:
            known = await self._host.has(name, root)
            if known is not False:
                return known
        return False

    async def look(
        self, project: Project, move: Leg, events: Sequence[ProjectEvent]
    ) -> _Seen | ErrorMetadata:
        """What this leg would do, read now: nothing leaves, and nothing is written."""
        on = on_github(events, {})
        assert on is not None and move.commit is not None, "a leg on GitHub has where and what"
        repository = await self.there(project.id, on.repository)
        if isinstance(repository, ErrorMetadata):
            return repository
        branch = branch_of(project.id)
        heads = await self._host.heads(repository.name)
        if isinstance(heads, ErrorMetadata):
            return heads
        pull = await self._host.pull(repository.name, branch)
        if isinstance(pull, ErrorMetadata):
            return pull
        at = heads.get(f"refs/heads/{branch}")
        if move.trade is LegTrade.PUSH:
            left = pushed_last(events, repository.name)
            sending = await self._a_push(project, move.commit, events, repository, heads, at, left)
        else:
            sending = self._a_pull(move, on, repository, branch, at, pull)
        if isinstance(sending, ErrorMetadata):
            return sending
        return _Seen(sending, repository.default_branch, heads, at, pull, on, repository)

    async def _a_push(
        self,
        project: Project,
        commit: str,
        events: Sequence[ProjectEvent],
        repository: RemoteRepository,
        heads: Mapping[str, str],
        at: str | None,
        left: str | None,
    ) -> Sending | ErrorMetadata:
        if at is not None and at not in (left, commit):
            return _no(BRANCH_MOVED, _SOMEBODY)
        found = await self._sessions.to_send(project.id, commit, _all_of(heads), at)
        if isinstance(found, ErrorMetadata):
            return found
        if not found.goes_on:
            why = "the work does not go on from what is on ELA's branch there"
            return _no(BRANCH_MOVED, why)
        if found.keys:
            return _no(GITHUB_REFUSED, _of_the_keys(found.keys))
        shared = await self._shared(repository.name, found)
        if isinstance(shared, ErrorMetadata):
            return shared
        if not shared:
            return _no(GITHUB_REFUSED, _nothing_in_common(events))
        return Sending(
            repository=repository.name,
            private=repository.private,
            branch=branch_of(project.id),
            commit=commit,
            does=_of_the_push(found, repository, branch_of(project.id)),
            commits=found.commits,
            yours=found.yours,
            first=found.first,
            last=found.last,
            beyond=_beyond(repository, found.yours),
        )

    def _a_pull(
        self,
        move: Leg,
        on: OnGitHub,
        repository: RemoteRepository,
        branch: str,
        at: str | None,
        pull: RemotePull | None,
    ) -> Sending | ErrorMetadata:
        """The commit it is of is the one that is there: before more of it leaves, that is the one
        that was pushed last."""
        assert on.pushed is not None and move.commit is not None
        if at != on.pushed.commit:
            return _no(BRANCH_MOVED, _SOMEBODY)
        where = f"the {_how(repository)} repository {repository.name} on GitHub"
        if pull is None or not pull.open:
            if on.wants_a_pull:
                does = (
                    f"opens a pull request of {branch} into {repository.default_branch}, in "
                    f"{where}: its title begins with «{IN_PROGRESS.strip()}», and its words are "
                    "ELA's, with how many stages are done and nothing of the project"
                )
            else:
                does = f"finds that the pull request of {branch} is not open any more, in {where}"
        elif move.ready:
            does = (
                f"takes «{IN_PROGRESS.strip()}» away from the title of the pull request "
                f"{pull.number} of {where}, as you said yes to all of it: the merge is yours"
            )
        else:
            does = (
                f"writes «{IN_PROGRESS.strip()}» in the title of the pull request {pull.number} "
                f"of {where}, and how many stages are done"
            )
        return Sending(
            repository=repository.name,
            private=repository.private,
            branch=branch,
            commit=move.commit,
            does=does,
            beyond=_beyond(repository, 0),
        )

    # What a leg does ----------------------------------------------------------------------------

    async def do(
        self,
        project: Project,
        move: Leg,
        events: Sequence[ProjectEvent],
        yes: Agreed,
        cut: Cut,
    ) -> WorkPushed | PullRequestSet | RemoteChecked | ErrorMetadata:
        """The gesture of this leg, and the fact of what became of it. **What it finds now has to be
        what the user said yes to**, or — with no question, under a policy — something a policy is
        enough for."""
        if move.trade is LegTrade.CHECKS:
            return await self._checks(project, move, events, cut)
        seen = await self.look(project, move, events)
        if isinstance(seen, ErrorMetadata):
            return seen
        said, now = yes.said, seen.sending
        if (now.beyond is not None) if said is None else (dict(said) != now.bound()):
            why = "what would leave now is not what you were asked about, and nothing left"
            return _no(SENDING_CHANGED, why)
        if move.trade is LegTrade.PUSH:
            return await self._push(project, seen, cut)
        return await self._pull(events, move, seen, cut)

    async def _push(self, project: Project, seen: _Seen, cut: Cut) -> WorkPushed | ErrorMetadata:
        now = seen.sending
        if seen.at != now.commit:
            pack = await self._sessions.packed(project.id, now.commit, _all_of(seen.heads))
            if isinstance(pack, ErrorMetadata):
                return pack
            wrong = cut() or await self._host.push(
                now.repository, now.branch, seen.at, now.commit, pack
            )
            if wrong is not None:
                return wrong
        return WorkPushed(
            repository=now.repository,
            branch=now.branch,
            commit=now.commit,
            private=now.private,
            yours=now.yours,
            pull_request=seen.pull.number if seen.pull is not None and seen.pull.open else None,
            key_until=seen.repository.key_until,
        )

    async def _pull(
        self, events: Sequence[ProjectEvent], move: Leg, seen: _Seen, cut: Cut
    ) -> PullRequestSet | ErrorMetadata:
        now, pull = seen.sending, seen.pull
        approved = agreed(events)
        assert approved is not None, "nothing is pushed without a yes to a roadmap"
        title, body = pull_words(
            closed=stages_closed(events),
            stages=len(approved.plan.stages),
            ready=move.ready,
            now=self._clock.now(),
        )
        stopped = cut()
        if stopped is not None:
            return stopped
        if pull is not None and pull.open:
            wrong = await self._host.set_words(now.repository, pull.number, title, body)
            if wrong is not None:
                return wrong
            return _set(now, pull.number, opened=False, ready=move.ready)
        if not seen.on.wants_a_pull:
            return _set(now, _number(seen), opened=False, ready=False, open=False)
        opened = await self._host.open_pull(now.repository, now.branch, seen.base, title, body)
        if isinstance(opened, ErrorMetadata):
            return opened
        before = None if pull is None else pull.number
        return _set(now, opened.number, opened=True, ready=move.ready, before=before)

    async def _checks(
        self, project: Project, move: Leg, events: Sequence[ProjectEvent], cut: Cut
    ) -> RemoteChecked | ErrorMetadata:
        """Look at the runs of that commit until they say something, or until there is nothing left
        to wait for. **The hour is in the facts**: a leg that begins again after a restart, or after
        a stop, goes on with what is left of it."""
        on = on_github(events, {})
        assert on is not None and on.since is not None and move.commit is not None
        repository = await self.there(project.id, on.repository)
        if isinstance(repository, ErrorMetadata):
            return repository
        name, branch, commit = repository.name, branch_of(project.id), move.commit
        starts = await self._sessions.workflows(
            project.id, commit, branch, repository.default_branch
        )
        if isinstance(starts, ErrorMetadata):
            return starts
        while True:
            stopped = cut()
            if stopped is not None:
                return stopped
            runs = await self._host.runs(name, branch, commit)
            if isinstance(runs, ErrorMetadata):
                return runs
            waited = self._clock.now() - on.since
            said = judged(starts, runs, pulled=on.pull_is_open, waited=waited)
            if said is not None:
                break
            stopped = await self._sessions.wait(project.id, LOOK_EVERY)
            if stopped is not None:
                return stopped
        says, why, absent = said
        failed: list[str] = []
        for run in runs if says is RemoteSays.FAILED else ():
            if run.conclusion in NOES:
                jobs = await self._host.failed(name, run.id)
                if isinstance(jobs, ErrorMetadata):
                    return jobs
                failed += [f"{run.workflow}: {one}"[:LINE_CHARS] for one in jobs] or [run.workflow]
        many = len(failed) - _FAILED_MOST
        named = (*failed[:_FAILED_MOST], *([f"and {many} more"] if many > 0 else []))
        return RemoteChecked(commit=commit, says=says, why=why, failed=named, absent=absent)


def not_there(project: ProjectId, on: OnGitHub | None, yes: Agreed | None) -> ErrorMetadata | None:
    """Why what a step names is not where the work of this project goes, if it is not. **What it
    names is compared, and never used**: where the work goes is read from the facts (rule 82)."""
    if on is not None and yes is not None:
        there = (on.repository, branch_of(project))
        if (yes.repository, yes.branch) == there:
            return None
    return _no(PROJECT_NOT_NOW, "what the step names is not where the work of this project goes")


def _no(code: str, why: str) -> ErrorMetadata:
    return ErrorMetadata(code=code, message=why)


def _set(
    now: Sending,
    number: int,
    *,
    opened: bool,
    ready: bool,
    before: int | None = None,
    open: bool = True,
) -> PullRequestSet:
    return PullRequestSet(
        repository=now.repository,
        pull_request=number,
        opened=opened,
        ready=ready,
        before=before,
        open=open,
    )


def _number(seen: _Seen) -> int:
    """The pull request that is not open any more, by what GitHub says or by what ELA wrote."""
    on = seen.on
    known = (seen.pull and seen.pull.number, on.pull and on.pull.pull_request)
    return next((one for one in known if one), (on.pushed and on.pushed.pull_request) or 1)


_SOMEBODY: Final = "ELA's branch on GitHub is not where ELA left it, and nothing left"


def _how(repository: RemoteRepository) -> str:
    return "private" if repository.private else "public"


def _of_the_push(found: ToSend, repository: RemoteRepository, branch: str) -> str:
    """The sentence of the question: how much leaves and where it goes, and how much of it was
    there before ELA began."""
    where = f"the branch {branch} of the {_how(repository)} repository {repository.name} on GitHub"
    if not found.commits:
        return f"finds the work on {where} already, and sends nothing"
    said = f"sends {amount(found.commits, 'commit', 'commits')} to {where}, and writes nothing else"
    if not found.yours:
        return said
    many = f"{found.yours} of them {'is' if found.yours == 1 else 'are'} yours"
    of_you = "it is yours" if found.commits == 1 else many
    ends = f": {found.first}" if found.yours == 1 else f": from {found.first} to {found.last}"
    return f"{said}; {of_you}, from before ELA began, and not on GitHub yet{ends}"


def _beyond(repository: RemoteRepository, yours: int) -> str | None:
    """Why no policy of the user's is enough, whatever it names."""
    if not repository.private:
        return "the repository is public, and anybody reads what goes there"
    if yours:
        leave = "leaves" if yours == 1 else "leave"
        mine = amount(yours, "commit of yours", "commits of yours")
        return f"{mine} from before ELA began {leave} with it"
    return None


def _of_the_keys(keys: Sequence[str]) -> str:
    named = ", ".join(keys[:_IDS_MOST]) + (" and more" if len(keys) > _IDS_MOST else "")
    many = amount(len(keys), "commit of yours carries", "commits of yours carry")
    return (
        f"{many} the shape of a key, and nothing left: {named}. If it is one, it is to be taken "
        "back where it was given, and out of the history; if it is not, put those commits on "
        "GitHub yourself"
    )


def _all_of(heads: Mapping[str, str]) -> tuple[str, ...]:
    """The commits at the end of the branches of a repository, each once."""
    return tuple(sorted(set(heads.values())))


def _began(events: Sequence[ProjectEvent]) -> str | None:
    """The commit the work began from, once ELA has its copy."""
    return next((one.fact.commit for one in events if isinstance(one.fact, CopyMade)), None)


def _nothing_in_common(events: Sequence[ProjectEvent]) -> str:
    began = _began(events)
    of_it = "" if began is None else f", {began},"
    return (
        "that repository has no commit of this project, and GitHub opens no pull request between "
        f"two histories: put the commit the work began from{of_it} on its main branch yourself, "
        "with the command on the page of the repository, and tell ELA to go on"
    )
