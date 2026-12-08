"""**The instrument of M9.9 does not outlive its diagnosis** (decision 23 (d) of the branch
``m13.9e-il-lancio-non-arrivato``): while ``tests/launch_log.py`` is there, M13.9e — its owner — is
a ``Proposta``. The commit that closes that diagnosis takes the instrument away, or an ADR says why
it stays; an instrument that stays because nobody decided is what this stops.

The state is read from the document, with the one definition the changelog reads it with.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.docs.test_changelog import MILESTONES, PROPOSED, ROOT, state_of

INSTRUMENT = ROOT / "tests" / "launch_log.py"
OWNER = MILESTONES / "M13.9e.md"


def outlives(instrument: Path, owner: Path) -> bool:
    """Whether the instrument is there and the milestone that owns it is not a proposal any more."""
    return instrument.exists() and state_of(owner) != PROPOSED


def test_the_log_of_the_launches_does_not_outlive_its_diagnosis() -> None:
    assert not outlives(INSTRUMENT, OWNER)


@pytest.mark.parametrize(
    ("state", "there", "seen"),
    [
        ("**Implementata** il 2027-01-01, fino a quel giorno Proposta", True, True),
        ("**Chiusa**", True, True),
        ("**Implementata** il 2027-01-01", False, False),
        ("**Proposta**. Registrata, e un giorno Implementata", True, False),
    ],
)
def test_an_instrument_that_stays_after_its_diagnosis_is_seen(
    tmp_path: Path, state: str, there: bool, seen: bool
) -> None:
    owner, instrument = tmp_path / "M13.9e.md", tmp_path / "launch_log.py"
    owner.write_text(f"# M13.9e — x\n\n- **Stato:** {state}\n", encoding="utf-8")
    if there:
        instrument.touch()

    assert outlives(instrument, owner) is seen
