"""The wait of a healthy closing for what leaves the job by itself (M13.11, answer 324 (c); ADR 0075
§8, revised on 2026-12-11), on a job that is the test's: its logic on every system. The job of
Windows itself is held by ``test_job_windows.py``."""

from __future__ import annotations

import asyncio

from ela.infrastructure.machine.browser import PlaywrightBrowser, emptied_by_itself


class Job:
    """A job whose members leave one look after the other, or never, or cannot be read."""

    def __init__(self, *active: int, broken: bool = False) -> None:
        self.answers = list(active)
        self.broken = broken
        self.asked = 0

    def active(self) -> int:
        self.asked += 1
        if self.broken:
            raise OSError(5, "QueryInformationJobObject")
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


async def test_a_job_that_empties_by_itself_ends_the_wait_at_once() -> None:
    job = Job(2, 1, 0)
    started = asyncio.get_running_loop().time()

    await emptied_by_itself(job, 5.0)

    assert job.asked == 3
    assert asyncio.get_running_loop().time() - started < 5.0


async def test_a_job_that_does_not_empty_is_left_at_the_end_of_the_grace() -> None:
    job = Job(1)
    started = asyncio.get_running_loop().time()

    await emptied_by_itself(job, 0.2)

    assert asyncio.get_running_loop().time() - started >= 0.2
    assert job.asked > 1


async def test_a_job_that_cannot_be_read_ends_the_wait() -> None:
    job = Job(1, broken=True)

    await emptied_by_itself(job, 5.0)

    assert job.asked == 1


# The healthy end that reads the job (rule 10 of the review, answer 333)
# ----------------------------------------------------------------------------------------


class Member:
    def __init__(self, name: str) -> None:
        self.name = name


class Held:
    """A job of the test for ``_healthy_end``: ``leaving`` members leave after ``after`` looks —
    ``None``, never —; what is left is what :meth:`members` names."""

    def __init__(self, name: str, after: int | None) -> None:
        self.name = name
        self.after = after
        self.looks = 0
        self.terminated = False
        self.closed = False

    def active(self) -> int:
        self.looks += 1
        if self.terminated or (self.after is not None and self.looks > self.after):
            return 0
        return 1

    def members(self) -> tuple[Member, ...]:
        return () if self.active() == 0 else (Member(self.name),)

    def terminate(self) -> None:
        self.terminated = True

    def close(self) -> None:
        self.closed = True


class Driver:
    """A driver that has ended: its job is all that is left."""

    pid = 4242
    returncode = 0

    async def wait(self) -> int:
        return 0


def adapter(grace: float) -> PlaywrightBrowser:
    async def kept() -> None:
        return None

    return PlaywrightBrowser(
        asyncio.Event(), environment={}, kept=kept, system="Windows", closing=grace
    )


async def test_a_healthy_end_waits_for_what_leaves_by_itself_and_kills_nobody() -> None:
    """**What leaves the job by itself within the grace is no kill** (answer 324 (c)): a member
    that leaves after a few looks — ``os_update_handler.exe`` of the giro 48697107648 — is waited
    for; nothing is named, nothing terminated, the job closed."""
    browser = adapter(5.0)
    job = Held("os_update_handler.exe", after=3)
    browser._jobs[Driver.pid] = job  # type: ignore[assignment]

    names = await browser._healthy_end([Driver()])  # type: ignore[list-item]

    assert names == ()
    assert job.terminated is False and job.closed is True
    assert browser._jobs == {}


async def test_a_member_left_past_the_grace_is_killed_and_named() -> None:
    """What is still in the job past the grace **is a kill**, named as the others (ADR 0072 §5;
    ADR 0075 §8): terminated, named, and the job closed."""
    browser = adapter(0.05)
    job = Held("os_update_handler.exe", after=None)
    browser._jobs[Driver.pid] = job  # type: ignore[assignment]

    names = await browser._healthy_end([Driver()])  # type: ignore[list-item]

    assert names == ("os_update_handler.exe",)
    assert job.terminated is True and job.closed is True
    assert browser._jobs == {}
