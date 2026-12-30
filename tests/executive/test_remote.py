"""What ELA reads of GitHub, and the little it writes there (M14.7, ADR 0085 §5-§8)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, Final
from uuid import UUID

import pytest

from ela.domain import (
    LINE_CHARS,
    ApprovalId,
    LegTrade,
    ProjectFact,
    QuestionCause,
    RemoteChecked,
    RemoteSays,
    RepositoryNamed,
    SendingAsked,
    TaskId,
    WholeApproved,
)
from ela.executive.remote import (
    CHOICES,
    FINISH_IN,
    IN_PROGRESS,
    START_IN,
    branch_of,
    chosen,
    judged,
    of_ela,
    on_github,
    pull_words,
    pushed_last,
    says_over,
    sending_asked,
)
from ela.infrastructure.github.host import OURS
from ela.ports import BRANCH_MOVED, RemoteRun, Starts, Workflow
from tests.domain.projects import PROJECT, USER
from tests.executive.told import (
    AGREED,
    NAMED,
    REPOSITORY,
    commit,
    events,
    leg,
    pulled,
    pushed,
    question,
    ran,
)

CI: Final = ".github/workflows/ci.yml"
LINT: Final = ".github/workflows/lint.yml"
NOW: Final = timedelta(0)
SOON: Final = START_IN - timedelta(seconds=1)
LATE: Final = FINISH_IN - timedelta(seconds=1)


def starts(path: str = CI, push: Starts = Starts.YES, pull_request: Starts = Starts.NO) -> Workflow:
    return Workflow(path, push, pull_request)


def run(
    conclusion: str | None = "success",
    *,
    path: str = CI,
    event: str = "push",
    status: str = "completed",
) -> RemoteRun:
    return RemoteRun(1, path, event, status, conclusion)


def says(
    workflows: Sequence[Workflow],
    runs: Sequence[RemoteRun],
    waited: timedelta = NOW,
    *,
    pulled: bool = True,
) -> RemoteSays | None:
    found = judged(workflows, runs, pulled=pulled, waited=waited)
    return None if found is None else found[0]


# --- the checks ---------------------------------------------------------------------------------


def test_a_yes_is_every_workflow_that_starts_over_and_one_that_says_so() -> None:
    assert says([starts()], [run()]) is RemoteSays.PASSED
    assert says([starts(), starts(LINT)], [run(), run(path=LINT)]) is RemoteSays.PASSED
    assert says([starts(), starts(LINT)], [run(), run("skipped", path=LINT)]) is RemoteSays.PASSED


def test_one_green_run_is_not_the_yes_of_another_workflow() -> None:
    """The first of the two ways to take for green a check that was not there."""
    both = [starts(), starts(LINT)]
    assert says(both, [run()], SOON) is None
    assert says(both, [run()], START_IN) is RemoteSays.NOT_STARTED
    here = starts(pull_request=Starts.YES)
    assert says([here], [run()], START_IN) is RemoteSays.NOT_STARTED, "nor of another event"
    assert says([here], [run()], START_IN, pulled=False) is RemoteSays.PASSED
    found = judged(both, [run()], pulled=True, waited=START_IN)
    assert found is not None and found[2] == (
        f"{LINT}: it starts there, and no run of it appeared",
    )


@pytest.mark.parametrize("quiet", ["skipped", "neutral"])
def test_a_run_that_did_nothing_is_no_yes(quiet: str) -> None:
    """The second: every run is over, none is a no, and nothing was checked."""
    assert says([starts()], [run(quiet)]) is RemoteSays.ABSENT


def test_what_did_nothing_beside_a_yes_is_told_beside_it() -> None:
    """A workflow that was skipped checked nothing, and a yes that did not say so would be read as
    its own too."""
    found = judged([], [run(), run("skipped", path=LINT)], pulled=True, waited=NOW)
    assert found is not None and found[0] is RemoteSays.PASSED
    assert found[2] == (f"{LINT}: it ran, and checked nothing",)


def test_the_name_of_a_file_is_told_in_one_line_that_a_fact_can_hold() -> None:
    strange = starts(".github/workflows/" + "è" * 300 + "\n\u202e\udcff.yml", push=Starts.PERHAPS)
    found = judged([strange], [], pulled=True, waited=START_IN)
    assert found is not None
    (line,) = found[2]
    fact = RemoteChecked(commit=commit("a"), says=found[0], why=found[1], absent=found[2])
    assert fact.absent == (line,) and len(line) <= LINE_CHARS
    assert "\n" not in line and "\u202e" not in line and "cannot tell whether" in line


def test_there_are_none_only_when_nothing_starts_there() -> None:
    assert says([], []) is RemoteSays.ABSENT
    assert says([starts(push=Starts.NO)], []) is RemoteSays.ABSENT
    only_pulls = starts(push=Starts.NO, pull_request=Starts.YES)
    assert says([only_pulls], [], pulled=False) is RemoteSays.ABSENT
    assert says([only_pulls], []) is None


def test_what_may_start_is_waited_for_and_then_it_is_told_and_is_no_silence() -> None:
    """A workflow that looks at which files changed: that it did not start is no fault."""
    perhaps = starts(push=Starts.PERHAPS)
    assert says([perhaps], [], SOON) is None
    found = judged([perhaps], [], pulled=True, waited=START_IN)
    assert found is not None and found[0] is RemoteSays.ABSENT
    assert found[1] == "there are none: no workflow said a yes or a no"
    assert found[2] == (
        f"{CI}: no run of it that ELA counts appeared, and ELA cannot tell whether one had to",
    )
    assert says([perhaps, starts(LINT)], [run(path=LINT)], START_IN) is RemoteSays.PASSED
    assert says([perhaps], [run("failure")]) is RemoteSays.FAILED


@pytest.mark.parametrize("no", ["failure", "timed_out", "startup_failure"])
def test_a_no_is_one_whatever_the_others_say(no: str) -> None:
    assert says([starts(), starts(LINT)], [run(), run(no, path=LINT)]) is RemoteSays.FAILED
    going = run(None, path=LINT, status="in_progress")
    assert says([starts(), starts(LINT)], [run(no), going], LATE) is None, "all of it is told once"
    assert says([starts(), starts(LINT)], [run(no), going], FINISH_IN) is RemoteSays.FAILED
    assert says([starts(), starts(LINT)], [run(no)], START_IN) is RemoteSays.FAILED


@pytest.mark.parametrize("status", ["queued", "in_progress", "waiting", "something new"])
def test_an_hour_and_then_it_is_said_and_it_is_no_no(status: str) -> None:
    going = [run(None, status=status)]
    assert says([starts()], going, LATE) is None
    assert says([starts()], going, FINISH_IN) is RemoteSays.NOT_FINISHED


@pytest.mark.parametrize("other", ["cancelled", "action_required", "stale", None, "a new word"])
def test_what_is_neither_is_told_as_neither(other: str | None) -> None:
    assert says([starts()], [run(other)]) is RemoteSays.UNDECIDED
    both = [starts(), starts(LINT)]
    assert says(both, [run(), run(other, path=LINT)]) is RemoteSays.UNDECIDED


def test_a_run_of_a_workflow_ela_did_not_expect_counts_too() -> None:
    assert says([], [run("failure")]) is RemoteSays.FAILED
    assert says([], [run(None, status="queued")]) is None
    assert says([], [run()]) is RemoteSays.PASSED


def test_every_answer_has_a_sentence_and_the_hour_its_own() -> None:
    late = judged([starts()], [run(None, status="queued")], pulled=True, waited=FINISH_IN)
    assert late is not None and late[1] == "the checks on GitHub were not over in an hour"
    none = judged([starts()], [], pulled=True, waited=START_IN)
    assert none is not None and "in 10 minutes" in none[1]


# --- the words of the pull request --------------------------------------------------------------


AT: Final = datetime(2026, 12, 27, 5, 4, tzinfo=UTC)


def test_the_pull_request_says_where_the_stages_are_and_that_a_person_merges() -> None:
    title, body = pull_words(closed=1, stages=3, yes=None, now=AT)
    assert title == "[in lavoro] Il lavoro di ELA su un progetto"
    assert "Tappe finite: 1 di 3, alle 05:04 UTC del 27/12/2026." in body
    assert "finché il titolo comincia con «[in lavoro]», non è finito" in body
    assert "il merge lo fa una persona" in body
    over, body = pull_words(closed=3, stages=3, yes=commit("a"), now=AT)
    assert over == title.removeprefix(IN_PROGRESS) and "[in lavoro]" not in body


def test_the_yes_to_the_whole_is_told_for_what_ela_knows_of_it() -> None:
    """That they said yes, and to which commit: not that they read all of it, which nobody saw
    (answer 222)."""
    _, body = pull_words(closed=3, stages=3, yes="0123456789abcdef" + "0" * 24, now=AT)
    said = "La persona che l'ha chiesto ha detto di sì a tutto il lavoro, fino al commit"
    assert f"{said} 0123456789ab." in body
    assert "letto" not in body and "intero" not in body


def test_before_they_are_written_the_words_say_that_the_hour_is_not_there_yet() -> None:
    """Word for word what goes out, but for the hour: a minute that goes by changes nothing of what
    the user said yes to."""
    for yes in (None, commit("a")):
        before, after = (pull_words(closed=1, stages=3, yes=yes, now=one) for one in (None, AT))
        assert before[0] == after[0]
        held = "alle [ora e giorno in cui ELA lo scrive]."
        assert before[1].count(held) == 1
        assert before[1].replace(held, "alle 05:04 UTC del 27/12/2026.") == after[1]


@pytest.mark.parametrize("yes", [None, commit("a")])
def test_no_word_there_calls_a_person_or_closes_a_thing(yes: str | None) -> None:
    """An at sign calls a person, a number after a hash is an issue, and «fixes» closes it."""
    said = "\n".join(pull_words(closed=1, stages=2, yes=yes, now=AT))
    assert not re.search(r"[@#`<\[]", said.replace(IN_PROGRESS.strip(), ""))
    assert not re.search(r"(?i)\b(clos|fix|resolv)", said)


# --- the facts ----------------------------------------------------------------------------------


def test_the_branch_is_one_the_adapter_lets_leave() -> None:
    assert OURS.fullmatch(branch_of(PROJECT.id))


@pytest.mark.parametrize("cause", sorted(CHOICES))
def test_a_choice_is_word_for_word_but_for_the_capitals_and_what_is_around(
    cause: QuestionCause,
) -> None:
    for one in CHOICES[cause]:
        assert chosen(question(1, f"  {one.upper()}. "), cause) == one
        assert chosen(question(1, f"{one}, e cambia il titolo"), cause) is None
    assert chosen(question(1), cause) is None and chosen(None, cause) is None


def test_no_other_question_has_these_choices() -> None:
    assert chosen(question(1, "try again"), QuestionCause.LOOK) is None


def told(*facts: Any) -> Any:
    return on_github(events(facts), {})


def replace_code(ended: ProjectFact, code: str) -> ProjectFact:
    return ended.model_copy(update={"code": code})


def test_naming_a_repository_again_begins_again_there() -> None:
    first = (NAMED, *pushed(1, "a", pull=3))
    there = told(*first)
    assert there.pushed.commit == commit("a") and there.pull_is_open and not there.wants_a_pull
    there = told(*first, RepositoryNamed(repository="me/other", by=USER))
    assert (there.pushed, there.pull_is_open, there.wants_a_pull) == (None, False, True)
    assert told(*first, RepositoryNamed(repository=None, by=USER)) is None
    assert told(*AGREED) is None


@pytest.mark.parametrize("between", [(), (None,), ("me/other",)])
def test_what_is_there_is_still_there_when_it_is_named_again(between: tuple[str | None]) -> None:
    """Naming it takes back what was asked and refused, and changes nothing on GitHub: a title that
    says that the work is over still says it, and the yes was to one commit."""
    yes = WholeApproved(commit=commit("a"), by=USER)
    over = (NAMED, *pushed(1, "a"), *pulled(2, pull=3), yes, *pulled(3, pull=3, ready=True))
    others = [RepositoryNamed(repository=one, by=USER) for one in between]
    there = told(*over, *others, RepositoryNamed(repository="ME/page", by=USER))
    assert (there.pushed, there.moved, there.off) == (None, False, False)
    assert (there.pull_is_open, there.says_it_is_over, there.approved) == (True, True, commit("a"))


def test_a_fact_of_another_repository_is_of_that_one() -> None:
    """The user named another one while the work was leaving for the first: it did leave, for
    there."""
    other = RepositoryNamed(repository="me/other", by=USER)
    began, sent, ended = pushed(1, "a", pull=4)
    late = (NAMED, began, other, sent, replace_code(ended, BRANCH_MOVED))
    there = told(*late)
    assert (there.repository, there.pushed, there.pull_is_open) == ("me/other", None, False)
    assert not there.moved, "nor how that leg ended"
    assert told(*late, NAMED).pull_is_open
    unheard = pushed(1, "a", pull=4, repository="me/never")
    assert told(NAMED, *unheard).pushed is None
    checks = ran(2, "a", RemoteSays.PASSED)
    assert told(NAMED, *pushed(1, "a"), checks[0], NAMED, *checks[1:]).checked is None


@pytest.mark.parametrize("trade", [LegTrade.PUSH, LegTrade.PULL_REQUEST])
def test_a_branch_that_moved_is_one_whoever_finds_it(trade: LegTrade) -> None:
    gone = leg(2, trade, code=BRANCH_MOVED, message="x", session=False)
    assert told(NAMED, *pushed(1, "a"), *gone).moved
    assert not told(NAMED, *pushed(1, "a"), *gone, *pushed(3, "a")).moved
    assert not told(NAMED, *pushed(1, "a"), *leg(2, LegTrade.CHECKS, code=BRANCH_MOVED)).moved


def test_a_pull_request_of_somebody_else_is_not_ela_s_to_write_on() -> None:
    for theirs in (pushed(1, "a", pull=3, by_ela=False), pulled(1, opened=False, by_ela=False)):
        there = told(NAMED, *theirs)
        assert there.theirs and there.pull_is_open and not there.wants_a_pull
        assert not there.says_it_goes_on and not there.says_it_is_over
    there = told(NAMED, *pushed(1, "a", pull=3, by_ela=False), *pushed(2, "b", pull=4))
    assert not there.theirs and there.says_it_goes_on


def test_which_pull_request_is_ela_s() -> None:
    """By its number, if ELA opened it, whatever its title became; or by a title of ELA's, which a
    leg that was cut left with no fact."""
    facts = events((NAMED, *pulled(1, pull=3), *pulled(2, pull=5, opened=False)))
    found = {
        (number, title): of_ela(facts, REPOSITORY.upper(), number, title)
        for number in (3, 5)
        for title in ("Le ore", "Il lavoro di ELA su un progetto", f"{IN_PROGRESS}Le ore")
    }
    assert [one for one, ours in found.items() if ours] == [
        (3, "Le ore"),
        (3, "Il lavoro di ELA su un progetto"),
        (3, f"{IN_PROGRESS}Le ore"),
        (5, "Il lavoro di ELA su un progetto"),
    ]
    assert not of_ela(facts, "me/other", 3, "Le ore")
    ready = [pull_words(closed=1, stages=2, yes=one, now=AT)[0] for one in (commit("a"), None)]
    assert all(of_ela((), REPOSITORY, 9, one) for one in ready)
    assert [says_over(one) for one in ready] == [True, False]


def test_the_hour_is_counted_from_what_starts_the_checks() -> None:
    first = (NAMED, *pushed(1, "a"))
    at = events(first)[2].at
    assert told(*first).since == at
    assert told(*first, *pulled(2)).since == at + timedelta(minutes=3)
    again = (*first, *pulled(2), *pulled(3, opened=False))
    assert told(*again).since == at + timedelta(minutes=3), "new words start nothing"
    found = told(*first, *pulled(2, opened=False, by_ela=False))
    assert found.since == at + timedelta(minutes=3), "one that somebody else opened meanwhile does"
    assert told(*first, *ran(2, "a", RemoteSays.PASSED)).since == at


def test_how_long_ela_waits_for_the_checks() -> None:
    """The measure, and decision 62: a number the tests take from the code is held by nobody."""
    assert timedelta(minutes=10) == START_IN
    assert timedelta(hours=1) == FINISH_IN


def test_what_the_checks_said_is_of_the_work_that_was_there_and_of_what_had_begun() -> None:
    """New work, and a pull request that is new there, start others: the word of before is not
    theirs. New words on the same one start nothing."""
    said = (NAMED, *pushed(1, "a"), *ran(2, "a", RemoteSays.PASSED))
    assert told(*said).checked.commit == commit("a")
    assert told(*said, *pushed(3, "b")).checked is None
    assert told(*said, *pulled(3)).checked is None
    again = (*said, *pulled(3), *ran(4, "a", RemoteSays.PASSED), *pulled(5, opened=False))
    assert told(*again).checked.commit == commit("a")


def test_where_ela_left_its_branch_is_known_however_often_it_was_named() -> None:
    facts = events((NAMED, *pushed(1, "a"), RepositoryNamed(repository=None, by=USER), NAMED))
    assert pushed_last(facts, REPOSITORY) == commit("a")
    assert pushed_last(facts, REPOSITORY.upper()) == commit("a"), "GitHub looks at no capital"
    assert pushed_last(facts, "me/other") is None


def test_the_last_that_was_asked_waits_until_something_answers_it() -> None:
    asked = SendingAsked(
        trade=LegTrade.PUSH, task_id=TaskId(UUID(int=5)), approval_id=ApprovalId(UUID(int=6))
    )
    assert sending_asked(events((NAMED, asked))) == asked
    assert sending_asked(events((NAMED, asked, *leg(1, LegTrade.PUSH)))) is None
    assert sending_asked(events((NAMED,))) is None
    assert sending_asked(()) is None
