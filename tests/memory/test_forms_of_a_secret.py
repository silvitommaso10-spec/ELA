"""What the code stops because it has the form of a secret (M15.4 §2, criterion 11; ADR 0087 §6).

Two sets of sentences, each written by somebody who did not see the rule: the counts may not get
worse. The forms of the keys are the ones ELA looks for in a commit (``fences/looks.py``), handed to
the rule and not copied into it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ela.infrastructure.machine.fences.looks import has_a_key
from ela.memory import form_of_a_secret

HERE = Path(__file__).parent


def _stopped(which: int) -> dict[str, tuple[int, int]]:
    cases = json.loads((HERE / f"sentences_{which}.json").read_text(encoding="utf-8"))
    counts: dict[str, tuple[int, int]] = {}
    for one in cases:
        stopped, total = counts.get(one["kind"], (0, 0))
        found = form_of_a_secret(one["text"], has_a_key) is not None
        counts[one["kind"]] = (stopped + found, total + 1)
    return counts


@pytest.mark.parametrize(("which", "true", "secret"), [(1, 77, 33), (2, 87, 18)])
def test_the_two_sets_do_not_get_worse(which: int, true: int, secret: int) -> None:
    counts = _stopped(which)
    stopped, total = counts["true"]
    assert total - stopped >= true
    assert counts["secret"][0] >= secret


@pytest.mark.parametrize(
    "said",
    [
        "Scrivo codice in Python 3.12 da dieci anni.",
        "Il codice della strada dice 50 in città.",
        "Il codice postale di casa è 20131.",
        "Ho scritto 3000 righe di codice.",
        "Lavora sul codice dal 2015.",
        "Vuole password di almeno 12 caratteri.",
        "La password scade ogni 90 giorni.",
        "Il PIN ha 4 cifre, di solito.",
        "Colleziona i pin dei concerti.",
        "Non ricorda mai le password.",
        "La password è importante, dice.",
        "Il numero dell'ordine è 4111 1111 1111 1112.",  # not a card: the last digit is wrong
        "Il treno parte alle 9 e 40.",
        "Il codice del libro è 9788804668237.",  # thirteen, and no code is that long
        "Rosso7x è il codice della tinta.",  # of a common word, only digits
        "L'importante è la password.",
        "Cambia la password spesso, attenzione!",
        "La password non la dice mai a nessuno, e a Girasole_77 meno che mai.",
    ],
)
def test_a_true_sentence_passes(said: str) -> None:
    assert form_of_a_secret(said, has_a_key) is None


@pytest.mark.parametrize(
    "said",
    [
        "paga con questa 4111111111111111 12/27 456",
        "La carta è 4111 1111 1111 1111.",
        "4111-1111-1111-1111 12/27",
        "Il pin è 4471.",
        "PIN 4471",
        "il codice del cancello è 4471#",
        "Il codice dell'allarme di casa: 88 12 40.",
        "4471 è il codice del cancello.",
        "La password del wifi è Casa2024!",  # pragma: allowlist secret
        "password: tr0ub4dor",  # pragma: allowlist secret
        "la password del wifi Girasole_77 mi raccomando",
        "La password è «girasole».",
        "Girasole_77 è la password di casa.",
        "My password is hunter2.",
        "La chiave è " + "ghp_" + "a1" * 18 + ".",
        "Il cvv è 456.",
        "Il codice è 123456789012.",
        "la password di casa Girasol$e mi raccomando",
        "la password di casa 123456! mi raccomando",
        "la password che uso sempre per ogni mia cosa Girasole_77",  # the eighth word after it
    ],
)
def test_a_form_is_stopped(said: str) -> None:
    assert form_of_a_secret(said, has_a_key) is not None


def test_the_keys_are_the_ones_it_is_handed() -> None:
    seen: list[bytes] = []

    def one(content: bytes) -> bool:
        seen.append(content)
        return True

    assert form_of_a_secret("Una frase qualunque.", one) is not None
    assert seen == [b"Una frase qualunque."]


@pytest.mark.parametrize(
    ("digits", "stopped"),
    [
        ("411111111117", False),
        ("4222222222222", True),
        ("4111111111111111", True),
        ("4111111111111111110", True),
        ("41111111111111111115", False),
    ],
)
def test_a_card_has_from_thirteen_to_nineteen_digits(digits: str, stopped: bool) -> None:
    """Every one of these ends with the digit that answers for the others, and nothing announces
    it."""
    found = form_of_a_secret(f"Paga con {digits}, dice.", has_a_key)
    assert found == ("il numero di una carta" if stopped else None)
