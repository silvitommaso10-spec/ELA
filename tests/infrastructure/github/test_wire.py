"""What is said to a git server, line by line (M14.7, ADR 0085 §3)."""

from __future__ import annotations

import pytest

from ela.infrastructure.github.wire import NotGit, answer_of, names_of, to_move

ONE, TWO = "1" * 40, "2" * 40
NAME = "refs/heads/ela/x"


def line(said: bytes) -> bytes:
    return b"%04x" % (len(said) + 4) + said


SERVICE = line(b"# service=git-receive-pack\n") + b"0000"


def test_the_names_and_their_commits() -> None:
    body = (
        SERVICE
        + line(f"{ONE} refs/heads/main\0report-status".encode())
        + line(f"{TWO} refs/tags/v1\n".encode())
        + line(f"{TWO} .have\n".encode())
        + b"0000"
    )

    assert names_of(body) == {"refs/heads/main": ONE, "refs/tags/v1": TWO}


def test_an_empty_repository_has_no_names() -> None:
    body = SERVICE + line(b"0" * 40 + b" capabilities^{}\0report-status\n") + b"0000"

    assert names_of(body) == {}


@pytest.mark.parametrize(
    "body",
    [b"", b"<html>", b"0000", line(b"# service=git-upload-pack\n"), SERVICE + b"0003", b"ffffx"],
)
def test_what_is_not_git_is_no_list_of_names(body: bytes) -> None:
    with pytest.raises(NotGit):
        names_of(body)


def test_one_name_moves_and_nothing_else_is_asked() -> None:
    asked = to_move(NAME, ONE, TWO, b"PACK")

    assert asked == line(f"{ONE} {TWO} {NAME}\0 report-status".encode()) + b"0000PACK"


def test_a_name_that_is_not_there_yet_comes_from_nothing() -> None:
    assert f"{'0' * 40} {ONE} {NAME}".encode() in to_move(NAME, None, ONE, b"")


def test_the_commits_of_the_longer_kind_are_said_to_be_so() -> None:
    asked = to_move(NAME, None, "3" * 64, b"")

    assert f"{'0' * 64} {'3' * 64} {NAME}".encode() in asked
    assert b"object-format=sha256" in asked


@pytest.mark.parametrize("new", ["0" * 40, "0" * 64, "", "main", "1" * 39, f"{ONE}\n{TWO}"])
def test_a_name_never_goes_to_nothing(new: str) -> None:
    """A push to the commit of zeros is how a branch is deleted."""
    with pytest.raises(ValueError, match="goes to a commit"):
        to_move(NAME, ONE, new, b"")


def test_only_its_own_word_is_a_yes() -> None:
    assert answer_of(line(b"unpack ok\n") + line(f"ok {NAME}\n".encode()) + b"0000", NAME).moved


@pytest.mark.parametrize(
    "lines",
    [
        [b"unpack index-pack abnormal exit\n", b"ok refs/heads/ela/x\n"],
        [b"unpack ok\n", b"ng refs/heads/ela/x fetch first\n"],
    ],
)
def test_a_no_is_a_no(lines: list[bytes]) -> None:
    said = answer_of(b"".join(map(line, lines)), NAME)

    assert not said.moved
    assert said.why


@pytest.mark.parametrize(
    "lines",
    [
        [],
        [b"hello\n"],
        [b"unpack ok\n"],
        [b"unpack ok\n", b"ok refs/heads/ela/xy\n"],
        [b"unpack ok\n", b"ok refs/heads/ela\n"],
    ],
)
def test_silence_about_the_name_is_no_answer(lines: list[bytes]) -> None:
    with pytest.raises(NotGit):
        answer_of(b"".join(map(line, lines)), NAME)
