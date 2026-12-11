"""The instrument of answer 328 (``tests/window_holders.py``): it never fails the test that calls
it, it writes nothing without its variable, and with it one record a call, already on the disk. The
Restart Manager and the handles are the system's, and here they are replaced: what is held is the
record. It goes with the instrument."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from ela.infrastructure.machine.job import JobMember
from tests import window_holders


def records(folder: Path) -> list[dict[str, object]]:
    (file,) = folder.iterdir()
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def test_without_the_variable_nothing_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(window_holders.VARIABLE, raising=False)
    monkeypatch.chdir(tmp_path)

    window_holders.written("a moment", tmp_path / "lockfile", ())

    assert list(tmp_path.iterdir()) == []


def test_one_record_a_call_with_the_holders_the_worker_and_the_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "holders"
    monkeypatch.setenv(window_holders.VARIABLE, str(folder))
    monkeypatch.setattr(
        window_holders, "_listed", lambda _: ((10, "Google Chrome", 1, ""), (20, "", 5, ""))
    )
    monkeypatch.setattr(window_holders, "_image", lambda pid: f"image-{pid}.exe")
    member = JobMember(10, "chrome.exe", 1)

    window_holders.written("first", tmp_path / "lockfile", (member,))
    window_holders.written("second", tmp_path / "lockfile", ())

    first, second = records(folder)
    assert (first["moment"], second["moment"]) == ("first", "second")
    assert (first["worker"], first["parent"]) == (os.getpid(), os.getppid())
    assert first["holders"] == [
        {
            "pid": 10,
            "image": "image-10.exe",
            "name": "Google Chrome",
            "type": "RmMainWindow",
            "service": "",
        },
        {"pid": 20, "image": "image-20.exe", "name": "", "type": "RmConsole", "service": ""},
    ]
    assert first["members"] == [{"pid": 10, "name": "chrome.exe", "birth": 1}]
    assert second["members"] == []


def test_a_reading_that_raises_is_written_as_such(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "holders"
    monkeypatch.setenv(window_holders.VARIABLE, str(folder))

    def refused(_: Path) -> tuple[tuple[int, str, int, str], ...]:
        raise OSError(5, "RmStartSession")

    monkeypatch.setattr(window_holders, "_listed", refused)

    window_holders.written("a moment", tmp_path / "lockfile", ())

    (record,) = records(folder)
    assert record["holders"] == "OSError: [Errno 5] RmStartSession"


def test_a_folder_that_cannot_be_written_fails_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    taken = tmp_path / "a-file"
    taken.write_text("", encoding="utf-8")
    monkeypatch.setenv(window_holders.VARIABLE, str(taken))
    monkeypatch.setattr(window_holders, "_listed", lambda _: ())

    window_holders.written("a moment", tmp_path / "lockfile", ())

    assert taken.read_text(encoding="utf-8") == ""
