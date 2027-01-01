"""The table of ADR 0088 §9: what is left where ELA falls, and where somebody forgets, at each step
of learning. A cell with no test is a promise nobody keeps."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from tests.memory import test_forgotten_while_it_learns as learning
from tests.memory import test_what_a_new_one_takes_the_place_of as beside

ADR: Final = Path(__file__).resolve().parents[2] / "docs/adr/0088-ela-learns-from-what-is-said.md"
WAITS, SENT = "la fonte aspetta", "mandata, e la risposta non c'è ancora"
WRITTEN, DONE = "si scrive nei file", "scritti, e l'esito non registrato"
ASKED, OVER = (
    "chiesto che cosa supera, e la risposta non c'è ancora",
    "il superato si mette da parte",
)
CELLS: Final[dict[tuple[str, str], tuple[Callable[..., object], ...]]] = {
    (WAITS, "cade"): (learning.test_a_fall_while_it_waits_leaves_nothing_of_it,),
    (WAITS, "dimentica"): (learning.test_forgetting_throws_away_what_still_waits,),
    (SENT, "cade"): (learning.test_a_fall_while_it_waits_leaves_nothing_of_it,),
    (SENT, "dimentica"): (learning.test_forgetting_throws_away_what_still_waits,),
    (WRITTEN, "cade"): (learning.test_a_fall_while_it_is_written_leaves_memories_like_the_others,),
    (WRITTEN, "dimentica"): (
        learning.test_a_gesture_comes_before_a_birth_or_after_it,
        learning.test_a_hand_that_takes_it_away_while_it_is_written_wins,
    ),
    (DONE, "cade"): (learning.test_a_fall_after_it_was_written_loses_nothing,),
    (DONE, "dimentica"): (learning.test_a_gesture_comes_before_a_birth_or_after_it,),
    (ASKED, "cade"): (beside.test_a_fall_while_it_is_asked_leaves_both,),
    (ASKED, "dimentica"): (
        beside.test_where_the_new_one_is_not_what_it_was_nothing_is_set_aside,
        beside.test_an_older_one_that_changed_since_stays_as_it_is,
    ),
    (OVER, "cade"): (beside.test_a_fall_while_it_is_set_aside_loses_neither,),
    (OVER, "dimentica"): (beside.test_a_hand_that_takes_the_new_one_away_meanwhile_wins,),
    ("«dimentica» stesso", "cade"): (
        learning.test_a_fall_in_the_middle_of_forgetting_is_finished_at_the_start,
    ),
}


def test_every_cell_of_the_table_has_its_test() -> None:
    table = ADR.read_text("utf-8").split("Se ELA cade qui | Se arriva «dimentica» qui |\n", 1)[1]
    cells = set()
    for row in table.split("\n\n", 1)[0].splitlines()[1:]:
        step, falls, forgets = (one.strip() for one in row.strip("|").split("|"))
        cells |= {(step, "cade")} if falls != "—" else set()
        cells |= {(step, "dimentica")} if forgets != "—" else set()
    assert cells == set(CELLS)
