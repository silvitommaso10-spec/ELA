"""The macOS adapter: run the probe, read primitives, never decide (M10.1, ADR 0028 §1, §2).

Two pieces with very different jobs, and the split is the whole design:

* :func:`spawn` starts the helper, waits with a timeout and kills it if it overstays. It is
  ordinary ``asyncio`` and knows nothing about macOS, so it is exercised on every runner —
  Ubuntu included — by spawning a trivial Python command.
* :class:`DarwinProbe` turns whatever came back into a :class:`~ela.domain.RawObservation`. It
  receives ``spawn`` as a dependency, so a timeout, a dead child and a mouthful of nonsense are
  all things a test can produce without any hardware at all.

What is left that no runner can execute is one file, :mod:`ela.infrastructure.machine.probe`,
and even that one is *run* in CI on macOS to prove the contract it must keep (exit 0, JSON,
known keys) without asserting anything about hardware nobody has.

This module names no domain vocabulary — no ``SensorState``, no ``PermissionState`` — and
architecture rule 34 makes that a rule instead of a promise. An adapter that does not know the
words cannot use them wrongly, and that is what lets it stay outside the coverage gate honestly.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import tempfile
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import suppress
from datetime import timedelta
from pathlib import Path
from typing import Final, Protocol

from ela.domain import ProbeFamily, RawObservation

__all__ = [
    "DarwinProbe",
    "HEARD_FILE_PREFIX",
    "MICROPHONE_MODULE",
    "PMSET",
    "POWER_TIMEOUT_SECONDS",
    "PROBE_MODULE",
    "SPEECH_FILE_PREFIX",
    "Spawn",
    "SpawnThroughNamelessAudio",
    "SpawnWithAudio",
    "SpawnWithInput",
    "TIMED_OUT",
    "TranscribeArgv",
    "drawn_from",
    "pmset_charge",
    "pmset_source",
    "spawn",
    "spawn_through_nameless_audio",
    "spawn_with_audio",
    "spawn_with_input",
    "sweep_speech_files",
]

PROBE_MODULE: Final = "ela.infrastructure.machine.probe"
"""The child, started with this interpreter so a virtual environment is inherited."""

MICROPHONE_MODULE: Final = "ela.infrastructure.machine.microphone"
"""The recorder, started the same way. Its own module because it must be able to die alone."""

TIMED_OUT: Final = -65536
"""The exit code :func:`spawn` reports for a child it had to kill: a value **no signal can
produce**.

It was ``-1`` until M13.2, which is also what ``asyncio`` reports for a child killed by ``SIGHUP``:
the callers compare ``code == TIMED_OUT``, so a hang-up read as a timeout and its half output came
back as if it were one (measured at ``1c24ec1``, M13.2 dec. 15). A signal is ``-N`` with ``N`` below
``signal.NSIG`` — 32 on macOS, 65 on Linux — and a Windows code is never negative."""

REAP_SECONDS: Final = 2.0
"""How long, after a kill, the launcher waits for the child to be reaped and its pipes to close.

A bound where there was none (M13.2 dec. 15): ``asyncio`` wakes ``wait()`` only when **every** pipe
is closed, and a grandchild that inherited one kept a killed child's launcher waiting as long as it
lived — measured at ``1c24ec1``, ``spawn(["/bin/sh", "-c", "sleep 2 & wait"], 0.2)`` came back after
2.01 s. Past the bound the pipes are closed from this side instead of waited for: what the
grandchild still writes nobody reads, which is the point."""

STREAM_LIMIT: Final = 1 << 16
"""The buffer of a stream reader, ``asyncio``'s own default, written down because it is passed."""

Spawn = Callable[[Sequence[str], float], Awaitable[tuple[int, str]]]
"""Start a command, wait at most ``timeout`` seconds, answer ``(exit code, stdout)``."""

SpawnWithInput = Callable[[Sequence[str], bytes, float], Awaitable[tuple[int, str]]]
"""The same, with bytes handed to the child on its stdin (M12.4 dec. D)."""


class SpawnWithAudio(Protocol):
    """The same, with bytes handed to the child as a file that has no name (ADR 0034 §7).

    A ``Protocol`` rather than an alias only because of the keyword: what the Core depends on is
    :class:`~ela.ports.SpeechPort`, and how an implementation of it reaches a player is
    composition, exactly as :data:`Spawn` is.
    """

    async def __call__(
        self, argv: Sequence[str], audio: bytes, timeout: float, *, directory: str | None = None
    ) -> tuple[int, str]:
        """Run ``argv`` with ``audio`` as its last argument, and answer as :data:`Spawn` does."""


HEARD_FILE_PREFIX: Final = "ela-heard-"
"""What a leftover of :func:`spawn_through_nameless_audio` is called.

The audio never wears a name at all. This is the transcriber's **report**, which does: a
transcriber opens its output by path, so unlike the audio it cannot be handed a descriptor. It
lives for the length of one transcription inside ELA's own ``0700`` directory and is unlinked in a
``finally`` — and swept at start-up like the other, because the thing a ``finally`` cannot cover
is the process being killed between the two."""

SPEECH_FILE_PREFIX: Final = "ela-speech-"
"""What a leftover of :func:`spawn_with_audio` is called, so that :func:`sweep_speech_files` can
find it. Nothing normally wears this name for longer than one syscall."""


async def spawn(
    argv: Sequence[str], timeout: float, *, env: Mapping[str, str] | None = None
) -> tuple[int, str]:
    """Run ``argv``, kill it past ``timeout``, and answer with its exit code and output.

    ``stderr`` is discarded on purpose: a child that dies of an Objective-C exception writes a
    stack trace to it, and that trace is neither ELA's to interpret nor something to carry into a
    perception snapshot. What matters is that it did not answer.

    Both ways of giving up kill the child — see :func:`_wait`. It was a latent fault for the probe
    and for the capture, where the residue is a stray reader. It is not latent for the voice
    (M11.1, criterio 9): an orphaned ``say`` is **ELA that keeps talking after being told to
    stop**. Fixed once for every caller, and there are four of them now.

    ``env`` is the child's whole environment, or ``None`` to inherit this process's — the default,
    and every caller's but the ``powershell.exe`` of a PC, which must not inherit ``PSModulePath``
    (M12.3d, :func:`~ela.infrastructure.machine.windows.spawn_powershell`).
    """
    process, transport = await _start(
        argv, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, env=env
    )
    return await _wait(process, transport, timeout)


async def spawn_with_input(
    argv: Sequence[str], data: bytes, timeout: float, *, env: Mapping[str, str] | None = None
) -> tuple[int, str]:
    """Run ``argv`` with ``data`` on its stdin, kill it past ``timeout``, answer as :func:`spawn`.

    The sister of :func:`spawn` for a child that must be *told* something without it passing through
    the command line (M12.4 dec. D): on Windows every process of the user reads another's command
    line (``Win32_Process.CommandLine``), as ``ps`` does on a Mac, so the voice of a PC receives its
    sentence here. Ordinary ``asyncio`` again, exercised with a Python child on the runners of
    ``make check``; the Windows job's list does not include its tests, so on the Proactor only the
    proof by hand runs it.

    **stderr is inherited, not discarded and not returned** (decision of 2026-09-17). What a child
    writes there lands in the terminal the node runs in — on a PC, the one line ``SelectVoice``
    writes for a voice that is not installed — so the person at the machine can read it; and the
    caller never receives it, so nothing can decide on it, keep it or send it to the Core. The exit
    code decides.

    Both ways of giving up kill the child, through the same :func:`_wait` as every other caller.
    ``env`` as in :func:`spawn`.
    """
    process, transport = await _start(
        argv, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, env=env
    )
    return await _wait(process, transport, timeout, data)


PMSET: Final = "/usr/bin/pmset"
"""Apple's, at an absolute path, for the reason ``SAY`` gives: what reads the machine is not decided
by ``PATH`` (ADR 0029 §3)."""

POWER_TIMEOUT_SECONDS: Final = 5.0
"""How long a reading of the power source may take before it is ``None`` (M12.3c).

A heartbeat waits for the reading, so this is the most a beat can be late because of it. P6 measured
9-15 ms for ``pmset`` and 0.25-0.36 s for ``powershell.exe``, and M12.3 measured a node's round at
~33 s against a heartbeat TTL of 60 s: five seconds is fourteen times the slowest reading and a
fifth of that margin. A reading that takes longer is ``None``, which costs a node its points and
never its beat.

**Not a measurement: a ceiling**, and kept as one by the review of 2026-09-16. It is measured again
if a beat ever overruns.
"""

DRAWING_FROM: Final = "Now drawing from '"
"""How ``pmset -g batt`` begins, before the name of the source (P6, 2026-09-15)."""


CHARGE: Final = re.compile(r"\b(\d{1,3})%;")
"""How ``pmset -g batt`` says what is left: «88%; discharging; …» (2026-12-26)."""


async def pmset_source(run: Spawn = spawn, binary: str = PMSET) -> str | None:
    """What this Mac says it draws from — ``AC Power``, ``Battery Power`` — or ``None`` (M12.3c).

    ``None`` for every way of not knowing: no ``pmset``, a child that failed or overstayed, a first
    line of another shape. The words are handed over as the machine wrote them, and what they are
    worth is decided in :mod:`ela.devices.local`, inside the coverage gate (ADR 0028 §1).
    """
    if not (os.access(binary, os.X_OK) and Path(binary).is_file()):
        return None
    try:
        code, output = await run([binary, "-g", "batt"], POWER_TIMEOUT_SECONDS)
    except OSError:  # the binary vanished between the check and here
        return None
    if code != 0:
        return None
    return drawn_from(output)


async def pmset_charge(run: Spawn = spawn, binary: str = PMSET) -> tuple[str | None, int | None]:
    """What this Mac draws from, as :func:`pmset_source` says it, and how much is left in its
    battery, in percent: one reading for both, so that they are of the same moment (M14.7, ADR 0084
    §8). ``None`` for what could not be read; a Mac with no battery has no charge."""
    try:
        code, output = await run([binary, "-g", "batt"], POWER_TIMEOUT_SECONDS)
    except OSError:
        return None, None
    if code != 0:
        return None, None
    charge = CHARGE.search(output)
    return drawn_from(output), None if charge is None else int(charge.group(1))


def drawn_from(output: str) -> str | None:
    """The source named on the first line of ``pmset -g batt``, between its quotes; ``None`` if the
    line does not have that shape."""
    first = output.partition("\n")[0]
    if not first.startswith(DRAWING_FROM) or not first.endswith("'"):
        return None
    return first[len(DRAWING_FROM) : -1] or None


async def spawn_with_audio(
    argv: Sequence[str], audio: bytes, timeout: float, *, directory: str | None = None
) -> tuple[int, str]:
    """Run ``argv`` with ``audio`` handed over as a file that **has no name** (M11.3, ADR 0034 §7).

    The path of the audio is appended to ``argv``, because only this function can know it: it is
    ``/dev/fd/N`` of a descriptor this process holds and the child inherits.

    **Why a file at all**, when nothing ELA says is supposed to touch a disk: ``afplay`` opens its
    argument with the AudioFile API, which seeks. A pipe and a FIFO both fail with
    ``AudioFileOpen -40``; there is no other player on macOS; and writing one in CoreAudio would
    put ``ctypes`` back inside ELA's own process, which is what ADR 0029 §3 spent a milestone
    avoiding. So there is a file, and the whole design is in the two lines after it is made:

    * ``unlink`` immediately, before a single byte is written. From that instant the inode has no
      name in any directory: it cannot be listed, opened by path, backed up or synced, and the
      kernel frees it when the last descriptor closes — **including when ELA is killed.**
    * hand the child ``/dev/fd/N``, which on Darwin opens the very same file, seekable.

    Between ``mkstemp`` and ``unlink`` there is one syscall in which a name exists, and this is
    the only reason ``directory`` and :data:`SPEECH_FILE_PREFIX` exist: the file is made inside
    ELA's own ``0700`` directory, under a prefix, so that the one thing that can survive — a
    crash in that window — is something :func:`sweep_speech_files` can find at the next start-up.
    Not a store (ADR 0029 §1 decided that for artefacts a verifier re-reads, and this one has no
    second reader): **a swept floor.**

    This lives here, and not in the modules that hold what ELA says, for two reasons that are the
    same reason: rule 32 — the operating system is touched in one place — and rule 41, which can
    then forbid those modules from touching a filesystem **with no exception to remember.**
    """
    fd, path = tempfile.mkstemp(prefix=SPEECH_FILE_PREFIX, dir=directory)
    try:
        os.unlink(path)
        _write_all(fd, audio)
        os.lseek(fd, 0, os.SEEK_SET)
        os.set_inheritable(fd, True)
        process, transport = await _start(
            (*argv, f"/dev/fd/{fd}"),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            pass_fds=(fd,),
        )
        return await _wait(process, transport, timeout)
    finally:
        os.close(fd)


#: Given the audio's path and a prefix for the report, the command line that transcribes it.
#: A callable rather than a list, because only the caller of the moment knows both paths — and
#: because this module must not learn one transcriber's flags (rule 32 puts the door here, not the
#: vocabulary of whatever is behind it).
TranscribeArgv = Callable[[str, str], Sequence[str]]


class SpawnThroughNamelessAudio(Protocol):
    """How :func:`spawn_through_nameless_audio` is injected, so a test needs no microphone."""

    async def __call__(
        self,
        record_argv: Sequence[str],
        transcribe: TranscribeArgv,
        should_transcribe: Callable[[str], bool],
        record_timeout: float,
        transcribe_timeout: float,
        *,
        directory: str | None = None,
    ) -> tuple[tuple[int, str], tuple[int, str] | None]: ...


async def spawn_through_nameless_audio(
    record_argv: Sequence[str],
    transcribe: TranscribeArgv,
    should_transcribe: Callable[[str], bool],
    record_timeout: float,
    transcribe_timeout: float,
    *,
    directory: str | None = None,
) -> tuple[tuple[int, str], tuple[int, str] | None]:
    """Record into a file that **has no name**, transcribe it, and let the kernel take it back.

    The mirror of :func:`spawn_with_audio`, in the direction it was not built for (M11.2 dec. E).
    There the audio existed because ``afplay`` cannot read a pipe; here it exists because a
    transcriber seeks. Both times the answer is the same, and it is the whole design:

    * ``mkstemp`` then ``unlink`` at once, before a byte is written. From that instant the inode
      has no name in any directory — it cannot be listed, opened by path, backed up or synced —
      and the kernel frees it when the last descriptor closes, **including when ELA is killed
      mid-recording**, which for a microphone is the case that matters.
    * the recorder is handed the **descriptor number** and writes with ``os.write``. It never
      learns a path, so ``microphone.py`` has nothing to name and rule 45 needs no exemption.
    * the transcriber is handed ``/dev/fd/N``, which opens the very same file, seekable.

    Two children and one file, in one function, because the file's whole life has to be somewhere
    a ``finally`` can end it. And **the second child does not always run**: ``should_transcribe``
    is asked, with the recorder's own answer, whether there is anything worth interpreting.

    That gate is here and not after, and it is the whole of M11.2's measurement made structural: a
    transcriber has no way to say *I heard nothing* — the absence of signal reaches it as signal
    and it answers with language, so thirty seconds of zeros come back as a sentence nobody said.
    Whether there was a signal is therefore decided **before** the thing that interprets it. This
    module does not decide it: it asks the caller, and carries no vocabulary of its own (rule 34).
    """
    fd, path = tempfile.mkstemp(prefix=SPEECH_FILE_PREFIX, dir=directory)
    try:
        os.unlink(path)
        os.set_inheritable(fd, True)
        recorder, transport = await _start(
            (*record_argv, str(fd)),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            pass_fds=(fd,),
        )
        recorded = await _wait(recorder, transport, record_timeout)
        if recorded[0] != 0 or not should_transcribe(recorded[1]):
            return recorded, None
        os.lseek(fd, 0, os.SEEK_SET)
        return recorded, await _transcribe(transcribe, fd, transcribe_timeout, directory)
    finally:
        os.close(fd)


async def _transcribe(
    transcribe: TranscribeArgv, fd: int, timeout: float, directory: str | None
) -> tuple[int, str]:
    """Run the transcriber and answer with its **report**, not its stdout.

    The report is a file because a transcriber writes one: it opens its output by path, so the
    descriptor trick that keeps the audio nameless does not reach here. What reaches here instead
    is the discipline around it — one prefix, one ``finally``, and a sweep at start-up for the
    only thing a ``finally`` cannot cover.

    ``pass_fds`` is not a detail: ``/dev/fd/N`` names *this process's* descriptor N, so without it
    the transcriber opens nothing, and a transcriber that reads nothing does not fail loudly — it
    exits zero with an empty report, which is the same shape as "you said nothing". Found by
    running it.
    """
    report_fd, prefix = tempfile.mkstemp(prefix=HEARD_FILE_PREFIX, dir=directory)
    os.close(report_fd)
    report = Path(f"{prefix}.json")
    try:
        process, transport = await _start(
            transcribe(f"/dev/fd/{fd}", prefix),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            pass_fds=(fd,),
        )
        # stdout is the pretty print; the report is the file
        code, _ = await _wait(process, transport, timeout)
        written = report.read_text(encoding="utf-8") if report.is_file() else ""
        return code, written
    finally:
        for leftover in (Path(prefix), report):
            with suppress(OSError):
                leftover.unlink()


def _write_all(fd: int, payload: bytes) -> None:
    """``os.write`` may write less than it was given; the audio has to be all of it.

    A short write would hand the player a truncated file, which plays a truncated sentence — a
    failure that would look like a provider's and be ours.
    """
    written = 0
    while written < len(payload):
        written += os.write(fd, payload[written:])


def sweep_speech_files(directory: Path) -> int:
    """Delete leftovers of :func:`spawn_with_audio` and answer how many there were.

    Called at start-up, which is the one moment ELA reaches with certainty (ADR 0029 §1's own
    argument for purging there). There is normally nothing to find: the file loses its name one
    syscall after it is made. What this collects is the crash that lands inside that syscall —
    rare, and exactly the kind of rare thing that stays on a disk for a year.
    """
    if not directory.is_dir():
        return 0
    swept = 0
    prefixes = (SPEECH_FILE_PREFIX, HEARD_FILE_PREFIX)
    for leftover in (path for prefix in prefixes for path in directory.glob(f"{prefix}*")):
        with suppress(OSError):
            leftover.unlink()
            swept += 1
    return swept


async def _start(
    argv: Sequence[str],
    *,
    stdin: int | None = None,
    stdout: int | None = None,
    stderr: int | None = None,
    pass_fds: Sequence[int] = (),
    env: Mapping[str, str] | None = None,
) -> tuple[asyncio.subprocess.Process, asyncio.SubprocessTransport]:
    """Start ``argv`` as ``asyncio.create_subprocess_exec`` does, **keeping the transport**.

    The same three lines the standard library runs, with one difference that is the reason for
    them: the transport is the only public way to close the pipes of a child, and a launcher that
    cannot close them has to wait for a grandchild that holds one (M13.2 dec. 15). The defaults are
    ``create_subprocess_exec``'s — ``None``, inherited —, not ``loop.subprocess_exec``'s, which
    pipes all three: the stderr of ``spawn_with_input`` goes to the terminal on purpose.
    """
    loop = asyncio.get_running_loop()
    transport, protocol = await loop.subprocess_exec(
        lambda: asyncio.subprocess.SubprocessStreamProtocol(limit=STREAM_LIMIT, loop=loop),
        *argv,
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
        pass_fds=pass_fds,
        env=env,
    )
    return asyncio.subprocess.Process(transport, protocol, loop), transport


async def _wait(
    process: asyncio.subprocess.Process,
    transport: asyncio.SubprocessTransport,
    timeout: float,
    data: bytes | None = None,
) -> tuple[int, str]:
    """Wait for a child, and kill it whichever way the waiting ends badly.

    ``data`` is what :func:`spawn_with_input` hands the child on stdin; ``None`` for everyone else,
    whose stdin is not a pipe.

    **Two ways of giving up, and both kill the child.** A timeout is ELA deciding the helper took
    too long, and it answers :data:`TIMED_OUT`. A *cancellation* is the caller itself going away,
    and it re-raises — but not before killing, because ``asyncio.wait_for`` cancels the coroutine
    reading the child's pipes and never touches the child.
    """
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(data), timeout)
    except TimeoutError:
        await _kill(process, transport)
        return TIMED_OUT, ""
    except asyncio.CancelledError:
        await _kill(process, transport)
        raise
    code = TIMED_OUT if process.returncode is None else process.returncode
    return code, stdout.decode(errors="replace")


async def _kill(
    process: asyncio.subprocess.Process, transport: asyncio.SubprocessTransport
) -> None:
    """Kill a child and reap it; a child that already exited is the outcome that was wanted.

    ``ProcessLookupError`` is the race between the check and the signal, and it is suppressed
    rather than branched on: whether the child was still there is not something this line can
    know without asking, and asking is the same race one line earlier.

    **The wait has a bound** (M13.2 dec. 15): ``wait()`` returns only when every pipe is closed, so
    past :data:`REAP_SECONDS` the pipes are closed from this side — a grandchild that holds one
    does not hold the caller. What it writes afterwards nobody reads.
    """
    with suppress(ProcessLookupError):
        process.kill()
    try:
        await asyncio.wait_for(process.wait(), REAP_SECONDS)
    except TimeoutError:
        transport.close()
        with suppress(TimeoutError):
            await asyncio.wait_for(process.wait(), REAP_SECONDS)


class DarwinProbe:
    """Reads this Mac through a helper process (:class:`~ela.ports.PerceptionProbe`).

    Keeps the port's hardest promise: **it does not fail, it reports.** A timeout, a child killed
    by a signal, output that is not JSON, a key this version does not know — every one of them
    comes back as a :class:`~ela.domain.RawObservation` with every field ``None``, which the core
    reads as "not observable". Nothing here raises, because a perception read must never be able
    to take ELA down with it (§33).
    """

    __slots__ = ("_spawn", "_timeout")

    def __init__(self, *, timeout: timedelta, runner: Spawn = spawn) -> None:
        self._timeout = timeout.total_seconds()
        self._spawn = runner

    async def read(self, families: frozenset[ProbeFamily]) -> RawObservation:
        """Read the requested families; anything that goes wrong reads as nothing observed."""
        if not families:
            return RawObservation()
        argv = [
            sys.executable,
            "-m",
            PROBE_MODULE,
            ",".join(sorted(family.value for family in families)),
        ]
        try:
            code, output = await self._spawn(argv, self._timeout)
            if code != 0:
                return RawObservation()
            return RawObservation.model_validate(json.loads(output))
        except (OSError, ValueError):
            # ValueError covers both halves of "the child did not make sense": a JSONDecodeError
            # and a pydantic ValidationError are both ValueErrors, and neither is ELA's fault.
            return RawObservation()
