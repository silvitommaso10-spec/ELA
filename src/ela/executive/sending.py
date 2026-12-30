"""What a leg does on GitHub, and what it would do (M14.7, ADR 0085 §4-§8).

**What the question says and what the leg does come from one reading**, :meth:`ProjectSender.look`:
the tool asks it before the user is asked, and the leg asks it again after their yes. If the two do
not say the same thing nothing leaves, and the user is asked again: a repository that became public
meanwhile, a commit of theirs that would go out with it, a branch that somebody moved.

Every refusal here comes before the question, and says why in ELA's words: they go where the audit
does, so a commit is named by its id and never by what it says.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Final, TypeVar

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
    visible,
)
from ela.executive.moves import Leg, agreed, stages_closed
from ela.executive.remote import (
    IN_PROGRESS,
    NOES,
    OnGitHub,
    branch_of,
    judged,
    name_of,
    of_ela,
    on_github,
    pull_words,
    pushed_last,
    says_over,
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

__all__ = ["LOOK_EVERY", "ProjectSender", "WhereItGoes", "not_there", "words_of"]

LOOK_EVERY: Final = 20.0
"""How many seconds between two looks at the checks: 180 an hour, of the 5000 GitHub answers."""
_FAILED_MOST: Final = 20
"""How many jobs that did not pass are named."""
_IDS_MOST: Final = 5
_NOBODY_ASKS_LONGER: Final = 3_600.0
"""More than any request to GitHub may take: whoever waits for a stop meanwhile waits this long."""

_Said = TypeVar("_Said")

Cut = Callable[[], ErrorMetadata | None]
"""Why nothing must leave any more, asked right before it does."""


@dataclass(frozen=True, slots=True)
class WhereItGoes:
    """What the user reads when they say to which repository the work goes (ADR 0085 §1): reading it
    writes nothing.

    ``named`` is the one they said last, and ``proposed`` the one the folder of the project calls
    its origin, which decides nothing. ``repository`` is what GitHub says of the one that was asked
    about, or ``wrong`` why the work cannot go there. ``workflows`` are the ones of the work, for
    ELA's ``branch`` of it, with the ones of the main branch there: ``None`` before there is a copy
    to read them in. ``begins`` is the commit the work began from, when that repository has nothing
    of this work, and ``yours`` how many commits of the user's would go there with it, from
    ``first`` to ``last``."""

    branch: str
    proposed: str | None = None
    named: str | None = None
    repository: RemoteRepository | None = None
    wrong: ErrorMetadata | None = None
    workflows: tuple[Workflow, ...] | None = None
    begins: str | None = None
    yours: int = 0
    first: str | None = None
    last: str | None = None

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
    there: tuple[str, ...]
    at: str | None
    pull: RemotePull | None
    ours: bool
    """Whether ELA opened ``pull``: of any other the words are somebody's."""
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
        starts = await self._starting(project.id, None, found)
        if isinstance(starts, ErrorMetadata):
            return replace(seen, wrong=starts)
        seen = replace(seen, workflows=starts)
        heads = await self._host.heads(found.name)
        if isinstance(heads, ErrorMetadata):
            return replace(seen, wrong=heads)
        counted = await self._counted(project.id, began, events, found, heads, None)
        if isinstance(counted, ErrorMetadata):
            return replace(seen, wrong=counted)
        would, _ = counted
        if would.keys:  # and then no command that would put them there
            return replace(seen, wrong=_no(GITHUB_REFUSED, _of_the_keys(would.keys)))
        shared = await self._shared(found, would)
        if isinstance(shared, ErrorMetadata):
            return replace(seen, wrong=shared)
        if shared:
            return seen
        return replace(seen, begins=began, yours=would.yours, first=would.first, last=would.last)

    async def _starting(
        self, project: ProjectId, commit: str | None, repository: RemoteRepository
    ) -> tuple[Workflow, ...] | ErrorMetadata:
        """The workflows GitHub would start: at a pull request, the ones of its main branch too."""
        branch, base = branch_of(project), repository.default_branch
        there = await self._host.workflows(repository.name, branch, base)
        if isinstance(there, ErrorMetadata):
            return there
        return await self._sessions.workflows(project, commit, branch, base, there)

    async def _counted(
        self,
        project: ProjectId,
        commit: str,
        events: Sequence[ProjectEvent],
        repository: RemoteRepository,
        heads: Mapping[str, str],
        at: str | None,
    ) -> tuple[ToSend, tuple[str, ...]] | ErrorMetadata:
        """What would leave with ``commit``, and what is there already. **A commit at the end of a
        branch may be one ELA has not**, as after every merge that was made there: before she says
        that commits of the user's would leave, she asks whether the main branch has the last work
        she sent, or the commit the work began from."""
        there = tuple(sorted(set(heads.values())))
        found = await self._sessions.to_send(project, commit, there, at)
        for one in (pushed_last(events, repository.name), _began(events)):
            if isinstance(found, ErrorMetadata):
                return found
            if one is None or one in there or (found.common and not found.yours):
                continue
            held = await self._host.holds(repository.name, repository.default_branch, one)
            if isinstance(held, ErrorMetadata):
                return held
            if held:
                there = (*there, one)
                found = await self._sessions.to_send(project, commit, there, at)
        return found if isinstance(found, ErrorMetadata) else (found, there)

    async def _shared(self, repository: RemoteRepository, would: ToSend) -> bool | ErrorMetadata:
        """Whether the repository has a commit of this work: without one GitHub opens no pull
        request. Where ELA knows none of its branches, it is asked about where the work began."""
        if would.common:
            return True
        for root in would.roots:
            known = await self._host.holds(repository.name, repository.default_branch, root)
            if known is not False:
                return known
        return False

    async def look(
        self, project: Project, move: Leg, events: Sequence[ProjectEvent]
    ) -> _Seen | ErrorMetadata:
        """What this leg would do, read now: nothing leaves, and nothing is written. **The leg was
        chosen a moment before these facts were read**, and the user may have spoken in between:
        with no repository any more there is nothing to say."""
        on = on_github(events, {})
        assert move.commit is not None, "a leg on GitHub has what"
        if on is None:
            return _no(SENDING_CHANGED, _SAID_MEANWHILE)
        repository = await self.there(project.id, on.repository)
        if isinstance(repository, ErrorMetadata):
            return repository
        branch = branch_of(project.id)
        heads = await self._host.heads(repository.name)
        if isinstance(heads, ErrorMetadata):
            return heads
        pull = await self._host.pull(repository.name, branch, repository.default_branch)
        if isinstance(pull, ErrorMetadata):
            return pull
        at = heads.get(f"refs/heads/{branch}")
        ours = pull is not None and of_ela(events, repository.name, pull.number, pull.title)
        there: tuple[str, ...] = ()
        if move.trade is LegTrade.PUSH:
            counted = await self._a_push(project, move.commit, events, repository, heads, at)
            if isinstance(counted, ErrorMetadata):
                return counted
            sending, there = counted
        else:
            words = self._a_pull(move, events, on, repository, branch, at, pull, ours)
            if isinstance(words, ErrorMetadata):
                return words
            sending = words
        return _Seen(sending, repository.default_branch, there, at, pull, ours, on, repository)

    async def _a_push(
        self,
        project: Project,
        commit: str,
        events: Sequence[ProjectEvent],
        repository: RemoteRepository,
        heads: Mapping[str, str],
        at: str | None,
    ) -> tuple[Sending, tuple[str, ...]] | ErrorMetadata:
        if at is not None and at not in (pushed_last(events, repository.name), commit):
            return _no(BRANCH_MOVED, _SOMEBODY)
        counted = await self._counted(project.id, commit, events, repository, heads, at)
        if isinstance(counted, ErrorMetadata):
            return counted
        found, there = counted
        if not found.goes_on:  # the branch is where ELA left it: nobody moved it
            return _no(GITHUB_REFUSED, _WENT_BACK)
        if found.keys:
            return _no(GITHUB_REFUSED, _of_the_keys(found.keys))
        shared = await self._shared(repository, found)
        if isinstance(shared, ErrorMetadata):
            return shared
        if not shared:
            return _no(GITHUB_REFUSED, _nothing_in_common(events))
        sending = Sending(
            repository=repository.name,
            private=repository.private,
            branch=branch_of(project.id),
            commit=commit,
            does=_of_the_push(found, repository, branch_of(project.id)),
            commits=found.commits,
            yours=found.yours,
            first=found.first,
            last=found.last,
            which=found.which,
            beyond=_beyond(repository, found),
        )
        return sending, there

    def _a_pull(
        self,
        move: Leg,
        events: Sequence[ProjectEvent],
        on: OnGitHub,
        repository: RemoteRepository,
        branch: str,
        at: str | None,
        pull: RemotePull | None,
        ours: bool,
    ) -> Sending | ErrorMetadata:
        """**Where the branch is matters to what speaks of its work**: one that is opened, and a
        title that says that all of it was approved, are of the commit that was pushed last. And
        **what is written there is said whole**, title and text: it is what the user says yes to,
        and an hour that is told and not said is all that may change before it is written. A change
        they asked for since the leg was chosen leaves no roadmap to write of."""
        assert on.pushed is not None or on.pull_is_open, "there is something there to speak of"
        assert move.commit is not None
        if agreed(events) is None:
            return _no(SENDING_CHANGED, _SAID_MEANWHILE)
        where = f"the {_how(repository)} repository {repository.name} on GitHub"
        there, of_the_work = pull is not None and pull.open, False
        title, text = words_of(events, _the_yes(move))
        words = f"The title will be «{title}», and the text: {' '.join(text.split())}"
        if pull is None or not there:
            if on.wants_a_pull:
                of_the_work = True
                into = visible(repository.default_branch, lines=False)
                does = f"opens a pull request of {branch} into «{into}», in {where}. {words}"
            else:
                does = f"finds that the pull request of {branch} is not open any more, in {where}"
        elif not ours:
            does = (
                f"finds that somebody else opened the pull request {pull.number} of {branch}, in "
                f"{where}, and writes nothing on it"
            )
        elif move.ready:
            of_the_work = True
            does = (
                f"takes «{IN_PROGRESS.strip()}» away from the title of the pull request "
                f"{pull.number} of {where}, as you said yes to all of it: the merge is yours. "
                f"{words}"
            )
        else:
            no = (
                "; if you say no nothing more goes to GitHub until you name the repository again: "
                "its title would say that new work is over"
            )
            does = (
                f"writes «{IN_PROGRESS.strip()}» in the title of the pull request {pull.number} "
                f"of {where}{no if on.says_it_is_over else ''}. {words}"
            )
        if of_the_work and (on.pushed is None or at != on.pushed.commit):
            return _no(BRANCH_MOVED, _SOMEBODY)
        return Sending(
            repository=repository.name,
            private=repository.private,
            branch=branch,
            commit=move.commit,
            does=does,
            beyond=_beyond(repository, None),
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
        enough for. **And where**: they may have named another repository since the step began."""
        elsewhere = not_there(project.id, on_github(events, {}), yes)
        if elsewhere is not None:
            return _no(SENDING_CHANGED, elsewhere.message)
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
        return await self._pull(project.id, events, move, seen, cut)

    async def _push(self, project: Project, seen: _Seen, cut: Cut) -> WorkPushed | ErrorMetadata:
        now, pull = seen.sending, seen.pull
        if seen.at != now.commit:
            pack = await self._sessions.packed(project.id, now.commit, seen.there)
            if isinstance(pack, ErrorMetadata):
                return pack
            wrong = await self._holds(now, cut) or await self._unless_stopped(
                project.id,
                self._host.push(now.repository, now.branch, seen.at, now.commit, pack),
            )
            if wrong is not None:
                return wrong
        there = pull if pull is not None and pull.open else None
        return WorkPushed(
            repository=now.repository,
            branch=now.branch,
            commit=now.commit,
            private=now.private,
            yours=now.yours,
            pull_request=None if there is None else there.number,
            ready=there is not None and says_over(there.title),
            by_ela=there is None or seen.ours,
            key_until=seen.repository.key_until,
        )

    async def _pull(
        self,
        project: ProjectId,
        events: Sequence[ProjectEvent],
        move: Leg,
        seen: _Seen,
        cut: Cut,
    ) -> PullRequestSet | ErrorMetadata:
        now, pull = seen.sending, seen.pull
        title, body = words_of(events, _the_yes(move), self._clock.now())
        stopped = cut()
        if stopped is not None:
            return stopped
        if pull is not None and pull.open:
            if not seen.ours:
                over = says_over(pull.title)
                return _set(now, pull.number, opened=False, ready=over, by_ela=False)
            wrong = await self._holds(now, cut) or await self._unless_stopped(
                project, self._host.set_words(now.repository, pull.number, title, body)
            )
            if wrong is not None:
                return wrong
            return _set(now, pull.number, opened=False, ready=move.ready)
        if not seen.on.wants_a_pull:
            return _set(now, _number(seen), opened=False, ready=False, open=False)
        wrong = await self._holds(now, cut)
        if wrong is not None:
            return wrong
        opened = await self._unless_stopped(
            project, self._host.open_pull(now.repository, now.branch, seen.base, title, body)
        )
        if isinstance(opened, ErrorMetadata):
            return opened
        before = None if pull is None else pull.number
        return _set(now, opened.number, opened=True, ready=move.ready, before=before)

    async def _holds(self, now: Sending, cut: Cut) -> ErrorMetadata | None:
        """Why nothing is written there after all, asked an instant before: who reads the repository
        is not who read it when the look began — a long history takes minutes to pack, and every
        look asks more after that —, and then the stop, last."""
        still = await self._host.repository(now.repository)
        if isinstance(still, ErrorMetadata):
            return still
        if still.private is not now.private:
            return _no(SENDING_CHANGED, "who reads the repository changed, and nothing left")
        return cut()

    async def _unless_stopped(
        self, project: ProjectId, gesture: Coroutine[Any, Any, _Said]
    ) -> _Said | ErrorMetadata:
        """What writes on GitHub, taken back by a stop of the user's and by the end of ELA: one
        with a pack may go on for ten minutes. **It may have arrived all the same**, and the leg
        after this one finds it there."""
        asking = asyncio.ensure_future(gesture)
        stopping = asyncio.ensure_future(self._sessions.wait(project, _NOBODY_ASKS_LONGER))
        try:
            await asyncio.wait((asking, stopping), return_when=asyncio.FIRST_COMPLETED)
            stopped = stopping.result() if stopping.done() and not asking.done() else None
            return await asking if stopped is None else stopped
        finally:
            for one in (asking, stopping):
                one.cancel()
            await asyncio.gather(asking, stopping, return_exceptions=True)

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
        starts = await self._starting(project.id, commit, repository)
        if isinstance(starts, ErrorMetadata):
            return starts
        while True:
            stopped = cut()
            if stopped is not None:
                return stopped
            # Of when it was asked: if the Mac sleeps meanwhile, what it says is of before.
            waited = self._clock.now() - on.since
            runs = await self._host.runs(name, branch, commit)
            if isinstance(runs, ErrorMetadata):
                return runs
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
                whose = name_of(run.workflow)
                failed += [f"{whose}: {one}"[:LINE_CHARS] for one in jobs] or [whose]
        many = len(failed) - _FAILED_MOST
        named = (*failed[:_FAILED_MOST], *([f"and {many} more"] if many > 0 else []))
        return RemoteChecked(commit=commit, says=says, why=why, failed=named, absent=absent)


def words_of(
    events: Sequence[ProjectEvent], yes: str | None, now: datetime | None = None
) -> tuple[str, str]:
    """The title and the text of the pull request, as they go out ``now`` or, without it, as they
    are shown before: **the question, the page of the yes to all the work and the gesture take them
    from here**, so that what the user reads is what is written (answer 222)."""
    approved = agreed(events)
    assert approved is not None, "nothing is pushed without a yes to a roadmap"
    stages = len(approved.plan.stages)
    return pull_words(closed=stages_closed(events), stages=stages, yes=yes, now=now)


def _the_yes(move: Leg) -> str | None:
    """The commit of the yes to all the work, when that is what this leg writes: a leg is ready
    only for the very commit the yes was to."""
    return move.commit if move.ready else None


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
    by_ela: bool = True,
) -> PullRequestSet:
    return PullRequestSet(
        repository=now.repository,
        pull_request=number,
        opened=opened,
        ready=ready,
        before=before,
        open=open,
        by_ela=by_ela,
    )


def _number(seen: _Seen) -> int:
    """The pull request that is not open any more, by what GitHub says or by what ELA wrote."""
    on = seen.on
    known = (seen.pull and seen.pull.number, on.pull and on.pull.pull_request)
    return next((one for one in known if one), (on.pushed and on.pushed.pull_request) or 1)


_SAID_MEANWHILE: Final = "what you said of the project meanwhile changed it, and nothing left"
_SOMEBODY: Final = "ELA's branch on GitHub is not where ELA left it, and nothing left"
_WENT_BACK: Final = (
    "the work does not go on from what ELA sent there before, and ELA forces nothing: nothing "
    "left. Name another repository, or none, and the project goes on"
)


_NOT_THERE: Final = "from before ELA began, and ELA does not find"


def _how(repository: RemoteRepository) -> str:
    return "private" if repository.private else "public"


def _of_the_push(found: ToSend, repository: RemoteRepository, branch: str) -> str:
    """The sentence of the question: how much leaves and where it goes, and how much of it was
    there before ELA began."""
    where = f"the branch {branch} of the {_how(repository)} repository {repository.name} on GitHub"
    if not found.commits:
        return f"finds the work on {where} already, and sends nothing"
    said = f"sends {amount(found.commits, 'commit', 'commits')} to {where}, and writes nothing else"
    alone, bad = found.commits == 1, len(found.with_keys)
    if found.yours == 1:
        whose = "it is yours" if alone else "1 of them is yours"
        said += f"; {whose}, {_NOT_THERE} it there: {found.first}"
    elif found.yours:
        ends = f"from {found.first} to {found.last}"
        said += f"; {found.yours} of them are yours, {_NOT_THERE} them there: {ends}"
    if bad:
        which = "it" if alone else f"{bad} of them"
        carry = "carries" if bad == 1 else "carry"
        said += f"; {which}, of a session, {carry} the shape of a key: {_ids(found.with_keys)}"
    return said


def _beyond(repository: RemoteRepository, found: ToSend | None) -> str | None:
    """Why no policy of the user's is enough, whatever it names."""
    if not repository.private:
        return "the repository is public, and anybody reads what goes there"
    if found is None or not (found.yours or found.with_keys):
        return None
    mine, bad = found.yours, len(found.with_keys)
    what = [
        amount(mine, "commit of yours", "commits of yours") + " from before ELA began"
        if mine
        else "",
        amount(bad, "commit of a session", "commits of a session") + " with the shape of a key"
        if bad
        else "",
    ]
    return f"{' and '.join(filter(None, what))} {'leaves' if mine + bad == 1 else 'leave'} with it"


def _of_the_keys(keys: Sequence[str]) -> str:
    many = amount(len(keys), "commit of yours carries", "commits of yours carry")
    return (
        f"{many} the shape of a key, and nothing left: {_ids(keys)}. If it is one, it is to be "
        "taken back where it was given, and out of the history; if it is not, put those commits "
        "on GitHub yourself"
    )


def _ids(commits: Sequence[str]) -> str:
    return ", ".join(commits[:_IDS_MOST]) + (" and more" if len(commits) > _IDS_MOST else "")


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
