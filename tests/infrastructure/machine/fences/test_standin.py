"""The program that answers in the place of ``security`` (M14.7, decisions 65, 71 and 72): two
instructions, its fingerprint in the code, installed once and looked at before every session."""

from __future__ import annotations

import hashlib
import shutil
import struct
import tomllib
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences import standin

ROOT = Path(__file__).resolve().parents[4]


def sections(program: bytes) -> dict[str, bytes]:
    """The sections of an arm64 Mach-O, by name."""
    magic, _cpu, _sub, _kind, commands = struct.unpack_from("<IiiII", program)
    assert magic == 0xFEEDFACF, "a program for one architecture, 64 bits"
    found, at = {}, 32
    for _ in range(commands):
        command, size = struct.unpack_from("<II", program, at)
        if command == 0x19:  # LC_SEGMENT_64
            (count,) = struct.unpack_from("<I", program, at + 64)
            for one in range(count):
                start = at + 72 + 80 * one
                name = program[start : start + 16].rstrip(b"\0").decode()
                length, offset = struct.unpack_from("<QI", program, start + 40)
                found[name] = program[offset : offset + length]
        at += size
    return found


def imported(program: bytes) -> list[int]:
    """The load commands of the program, by number."""
    (commands,) = struct.unpack_from("<I", program, 16)
    found, at = [], 32
    for _ in range(commands):
        command, size = struct.unpack_from("<II", program, at)
        found.append(command)
        at += size
    return found


def test_the_program_is_two_instructions_and_nothing_else() -> None:
    """``mov w0, #44`` and ``ret``. No string, no data, no second function: it cannot read what
    Claude Code writes to it, because there is nothing in it that reads."""
    program = standin.SHIPPED.read_bytes()
    found = sections(program)
    assert found["__text"].hex(" ", 4) == "80058052 c0035fd6"
    assert set(found) <= {"__text", "__unwind_info", "__restrict"}
    assert "__restrict" in found
    assert imported(program).count(0xC) == 1  # one library, the system's, that every program has


def test_the_fingerprint_in_the_code_is_the_program_s() -> None:
    assert hashlib.sha256(standin.SHIPPED.read_bytes()).hexdigest() == standin.FINGERPRINT


def test_its_source_says_the_same_and_the_repository_has_no_program_called_security() -> None:
    source = standin.SHIPPED.with_name("no_keychain.c").read_text(encoding="utf-8")
    assert f"int main(void) {{ return {standin.ANSWER}; }}" in source
    assert not list((ROOT / "src").rglob(standin.NAME))


def test_the_lock_names_the_claude_code_the_proof_was_made_with() -> None:
    """Decision 72. That the login is kept rests on how one version of Claude Code is made: if this
    is red the lock moved, and the red and the green of decision 66 are to be run again
    (``test_a_session_in_its_fences.py``) before this number is changed."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    (sdk,) = [one for one in lock["package"] if one["name"] == "claude-agent-sdk"]
    assert sdk["version"] == standin.PROVED_WITH


def test_it_is_installed_once_and_left_alone(tmp_path: Path) -> None:
    folder = tmp_path / "tools"
    first = standin.install(folder)
    assert first == folder / "security"
    assert standin.whole(folder / "security")
    assert (folder / "security").stat().st_mode & 0o777 == 0o500
    made = (folder / "security").stat().st_ino
    assert standin.install(folder) == first
    assert (folder / "security").stat().st_ino == made


def test_two_that_install_it_at_once_both_find_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two projects that begin together, or ELA and a login: the second goes through while the
    first has only copied."""
    copyfile, others = shutil.copyfile, []

    def meanwhile(source: Path, into: Path) -> None:
        copyfile(source, into)
        if not others:
            others.append(None)
            others[0] = standin.install(tmp_path)

    monkeypatch.setattr(standin.shutil, "copyfile", meanwhile)
    assert standin.install(tmp_path) == tmp_path / "security" == others[0]
    assert standin.whole(tmp_path / "security")
    assert [one.name for one in tmp_path.iterdir()] == ["security"]


def test_a_disk_that_fills_leaves_nothing_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def half(source: Path, into: Path) -> None:
        into.write_bytes(source.read_bytes()[:100])
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(standin.shutil, "copyfile", half)
    assert standin.install(tmp_path) is None
    assert list(tmp_path.iterdir()) == []


def test_one_byte_changed_is_another_program_and_nothing_starts(tmp_path: Path) -> None:
    program = standin.install(tmp_path)
    assert program is not None
    changed = bytearray(program.read_bytes())
    changed[-1] ^= 1
    program.chmod(0o700)
    program.write_bytes(changed)
    assert not standin.whole(program)
    assert standin.install(tmp_path) is None
    assert program.read_bytes() == changed, "and it is there to be looked at"


def test_a_link_in_its_place_is_not_it(tmp_path: Path) -> None:
    (tmp_path / "security").symlink_to(standin.SHIPPED)
    assert not standin.whole(tmp_path / "security")
    assert standin.install(tmp_path) is None
    assert (tmp_path / "security").is_symlink()


def test_a_folder_or_nothing_in_its_place_is_not_it(tmp_path: Path) -> None:
    assert not standin.whole(tmp_path)
    assert not standin.whole(tmp_path / "nothing")


def test_one_that_cannot_be_read_is_not_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    program = standin.install(tmp_path)
    assert program is not None

    def refuse(self: Path) -> bytes:
        raise PermissionError

    monkeypatch.setattr(Path, "read_bytes", refuse)
    assert not standin.whole(program)


def test_a_repository_whose_program_was_changed_installs_nothing(tmp_path: Path) -> None:
    other = tmp_path / "other"
    other.write_bytes(b"#!/bin/sh\nexit 44\n")
    assert standin.install(tmp_path / "tools", shipped=other) is None
    assert not (tmp_path / "tools" / "security").exists()


def test_a_folder_that_cannot_be_made_installs_nothing(tmp_path: Path) -> None:
    (tmp_path / "file").write_text("", encoding="utf-8")
    assert standin.install(tmp_path / "file" / "tools") is None
