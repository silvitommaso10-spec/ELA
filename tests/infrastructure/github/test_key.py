"""The key of GitHub: which one ELA takes, and from which file (M14.7, ADR 0085 §3)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ela.domain import ErrorMetadata
from ela.infrastructure.github import key as of_the_key
from ela.infrastructure.github.key import read_key
from ela.ports import GITHUB_KEY
from tests.infrastructure.github.false_github import a_key


def kept(folder: Path, written: str, mode: int = 0o600) -> Path:
    file = folder / "key"
    file.write_text(written)
    file.chmod(mode)
    return file


def refused(found: object, *words: str) -> None:
    assert isinstance(found, ErrorMetadata)
    assert found.code == GITHUB_KEY
    assert all(one in found.message for one in words), found.message


def test_a_limited_key_in_a_file_of_the_user_s_is_read(tmp_path: Path) -> None:
    found = read_key(kept(tmp_path, f"  {a_key()}\n"))

    assert not isinstance(found, ErrorMetadata)
    assert found.get_secret_value() == a_key()
    assert a_key() not in repr(found)


@pytest.mark.parametrize("mode", [0o640, 0o604, 0o660, 0o700, 0o644, 0o400])
def test_a_file_with_another_mode_is_not_read(tmp_path: Path, mode: int) -> None:
    refused(read_key(kept(tmp_path, a_key(), mode)), "0600", f"{mode:04o}")


def test_a_link_is_not_read_though_what_it_leads_to_is_good(tmp_path: Path) -> None:
    link = tmp_path / "link"
    link.symlink_to(kept(tmp_path, a_key()))

    refused(read_key(link), "a link")


def test_what_is_not_a_file_is_not_read_and_nobody_waits_on_it(tmp_path: Path) -> None:
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe, 0o600)

    refused(read_key(pipe), "not a file")
    refused(read_key(tmp_path), "not a file")


def test_where_nobody_can_say_whose_a_file_is_none_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On Windows there is no user of a file as there is on a Mac, and no mode that closes it."""
    file = kept(tmp_path, a_key())
    monkeypatch.delattr(os, "getuid")

    refused(read_key(file), "whose a file is")
    refused(read_key(None), "names no file")


def test_a_file_of_somebody_else_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = kept(tmp_path, a_key())
    monkeypatch.setattr(of_the_key.os, "getuid", lambda: file.stat().st_uid + 1)

    refused(read_key(file), "somebody else")


def test_a_file_that_is_not_there_and_no_file_at_all_are_two_reasons(tmp_path: Path) -> None:
    refused(read_key(tmp_path / "nothing"), "is not read")
    refused(read_key(None), "ELA_GITHUB_TOKEN_FILE")


@pytest.mark.parametrize("begins", ["ghp_", "gho_", "ghu_", "ghs_", "ghr_"])
def test_a_key_that_opens_everything_is_refused_by_its_shape(tmp_path: Path, begins: str) -> None:
    wide = begins + "Zz9y" * 9

    found = read_key(kept(tmp_path, wide))

    refused(found, "opens everything")
    assert wide not in found.message  # type: ignore[union-attr]


def test_the_oldest_shape_is_refused_too(tmp_path: Path) -> None:
    refused(read_key(kept(tmp_path, "0a" * 20)), "opens everything")


@pytest.mark.parametrize("written", ["", "hello", "github" + "_pat_short", "a b"])
def test_what_is_no_key_is_refused_and_never_repeated(tmp_path: Path, written: str) -> None:
    found = read_key(kept(tmp_path, written))

    refused(found, "not a key of GitHub")
    assert not written or written not in found.message.split()  # type: ignore[union-attr]


def test_two_keys_in_one_file_are_no_key(tmp_path: Path) -> None:
    refused(read_key(kept(tmp_path, f"{a_key()}\n{a_key('C3d4')}")), "not a key of GitHub")
