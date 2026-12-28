"""The name a node declares is limited (M13.11, ADR 0075 §6; S1, 7, and the adversary of S1, 11).

It is **the only «where» of the question** of a step placed on that node: the Core refuses, with a
``422``, a name with a character outside the grammar — a control character, a line of its own, a
mark that turns the direction of the text — or longer than 64; and the node says so at start-up,
from its settings, instead of being refused at its announcement.
"""

from __future__ import annotations

import platform
from typing import Final

import pytest
from pydantic import ValidationError

from ela.api.schemas import DeclarationIn
from ela.composition.settings import UNNAMED_MACHINE, NodeSettings, name_said

GOOD = ["pc-casa", "DESKTOP-ABC123", "Tommasos-MacBook-Air.local", "PC di Tommaso", "più veloce"]
BAD = ["", "a" * 65, "a‮b", "a\nb", "a\tb", "<script>", "pc;rm"]


@pytest.mark.parametrize("name", GOOD)
def test_a_name_of_letters_digits_and_a_few_marks_is_declared(name: str) -> None:
    assert DeclarationIn.model_validate({"name": name, "os": "WINDOWS"}).name == name
    assert NodeSettings(node_name=name).node_name == name


@pytest.mark.parametrize(
    "name", BAD, ids=["empty", "65", "bidi", "newline", "tab", "markup", "semicolon"]
)
def test_a_name_outside_the_grammar_is_refused_by_the_core_and_by_the_node(name: str) -> None:
    with pytest.raises(ValidationError):
        DeclarationIn.model_validate({"name": name, "os": "WINDOWS"})
    with pytest.raises(ValidationError):
        NodeSettings(node_name=name)


RUNNER: Final = (
    "sat12-bq167-f4f6d83c-6e8a-4f4b-9c1d-0a1b2c3d4e5f-7c2d1a0b-5e6f-4a3b-31e3-9A9268C9D9B6.local"
)
"""A name of the shape the macOS runner of giro 48566618110 had (job 149223019310): longer than 64,
and the default of every ``NodeSettings`` — a section of the Core's settings too."""


@pytest.mark.parametrize(
    ("machine", "declared"),
    [
        ("Tommasos-MacBook-Air.local", "Tommasos-MacBook-Air.local"),
        ("DESKTOP-ABC123", "DESKTOP-ABC123"),
        (RUNNER, RUNNER[:64]),
        ("Tommaso’s MacBook", "Tommaso-s MacBook"),
        ("pc‮casa", "pc-casa"),
        ("", UNNAMED_MACHINE),
    ],
    ids=["conforming", "windows", "too-long", "curly-apostrophe", "bidi", "nameless"],
)
def test_the_default_is_the_machine_s_name_made_a_name_a_node_may_declare(
    machine: str, declared: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Core or a node on a machine whose name is outside the grammar starts all the same: only a
    name written by hand in ``ELA_NODE_NAME`` is refused."""
    monkeypatch.delenv("ELA_NODE_NAME", raising=False)
    monkeypatch.setattr(platform, "node", lambda: machine)

    assert NodeSettings().node_name == declared
    assert DeclarationIn.model_validate({"name": declared, "os": "WINDOWS"}).name == declared


def test_the_start_up_says_a_name_adapted_from_the_machine(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer 309: said when the machine's name was adapted, and only then."""
    monkeypatch.delenv("ELA_NODE_NAME", raising=False)
    monkeypatch.setattr(platform, "node", lambda: RUNNER)

    said = name_said(NodeSettings())

    assert said is not None and repr(RUNNER) in said and repr(RUNNER[:64]) in said


def test_the_start_up_says_nothing_of_a_name_the_machine_already_had_or_one_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ELA_NODE_NAME", raising=False)
    monkeypatch.setattr(platform, "node", lambda: "DESKTOP-ABC123")

    assert name_said(NodeSettings()) is None
    monkeypatch.setattr(platform, "node", lambda: RUNNER)
    assert name_said(NodeSettings(node_name="pc-casa")) is None
