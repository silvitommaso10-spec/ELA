"""The wait of a healthy closing for what leaves the job by itself (M13.11, answer 324 (c); ADR 0075
§8, revised on 2026-12-11), on a job that is the test's: its logic on every system. The job of
Windows itself is held by ``test_job_windows.py``."""

from __future__ import annotations

import asyncio

from ela.infrastructure.machine.browser import emptied_by_itself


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
