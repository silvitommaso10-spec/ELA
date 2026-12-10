"""The name a node declares is limited (M13.11, ADR 0075 §6; S1, 7, and the adversary of S1, 11).

It is **the only «where» of the question** of a step placed on that node: the Core refuses, with a
``422``, a name with a character outside the grammar — a control character, a line of its own, a
mark that turns the direction of the text — or longer than 64; and the node says so at start-up,
from its settings, instead of being refused at its announcement.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from ela.api.schemas import DeclarationIn
from ela.composition.settings import NodeSettings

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
