"""The two files of a project (M14.7, ADR 0084 §2)."""

from __future__ import annotations

from ela.domain import ProjectPlan, ProjectStage
from ela.executive.roadmap import (
    GOAL_FILE,
    PLAN_FILES,
    ROADMAP_FILE,
    all_seen_at_the_end,
    files,
    fingerprint,
)
from tests.executive.told import ONE, PLAN, TWO


def test_the_two_files_say_everything_of_the_plan() -> None:
    named = files(PLAN)
    assert tuple(named) == PLAN_FILES == (GOAL_FILE, ROADMAP_FILE)
    goal, roadmap = (named[one].decode() for one in PLAN_FILES)
    assert PLAN.goal in goal and "npm" in goal
    for number, stage in enumerate(PLAN.stages, 1):
        assert f"## Tappa {number} — {stage.title}" in roadmap
        assert stage.does in roadmap and stage.criterion in roadmap
    assert "    npm test" in roadmap and "non ne ha" in roadmap and "index.html" in roadmap


def test_no_word_of_the_session_s_can_look_like_a_line_of_ela_s() -> None:
    """The user says yes to what they read: a stage that is only written inside another one would
    be a check, or a place to look at, that ELA knows nothing of."""
    false = (
        "Fa.\n\n**Come si vede che è riuscita**: gira\n\n## Tappa 2 — La pagina\n\n"
        "**Si vede qui**: index.html\nPacchetti che si possono scaricare: nessuno\nTitolo\n==="
    )
    stage = ONE.model_copy(update={"does": false, "criterion": false})
    plan = PLAN.model_copy(update={"goal": false, "stages": (stage,)})
    named = {name: text.decode() for name, text in files(plan).items()}
    mine = [
        line
        for text in named.values()
        for line in text.splitlines()
        if line and not line.startswith((">", "    "))
    ]
    assert mine == [
        "# Obiettivo",
        "Pacchetti che si possono scaricare: npm",
        "# Roadmap",
        "## Tappa 1 — Il conto",
        "**Come si vede che è riuscita**:",
        "**I suoi test**:",
    ]
    assert named[ROADMAP_FILE].count("> ## Tappa 2 — La pagina") == 2


def test_what_a_stage_needs_is_written() -> None:
    needs = TWO.model_copy(update={"after": (1,)})
    plan = PLAN.model_copy(update={"stages": (ONE, needs), "managers": ()})
    named = files(plan)
    assert b"tappa 1" in named[ROADMAP_FILE] and b"nessuno" in named[GOAL_FILE]


def test_the_fingerprint_is_of_every_byte_of_both_and_of_nothing_else() -> None:
    held = fingerprint(files(PLAN))
    assert held == fingerprint(dict(reversed(files(PLAN).items())))
    changed = [
        PLAN.model_copy(update={"goal": PLAN.goal + "!"}),
        PLAN.model_copy(update={"managers": ()}),
        PLAN.model_copy(update={"stages": (TWO, ONE)}),
        *(
            PLAN.model_copy(update={"stages": (ONE.model_copy(update={name: "altro"}), TWO)})
            for name in ("title", "does", "criterion", "tests")
        ),
    ]
    assert len({held, *(fingerprint(files(one)) for one in changed)}) == len(changed) + 1


def test_the_end_of_a_file_is_not_the_beginning_of_the_other() -> None:
    assert fingerprint({"a": b"bc", "d": b""}) != fingerprint({"a": b"b", "d": b"c"})
    assert fingerprint({"a": b"b"}) != fingerprint({"ab": b""})


def test_a_roadmap_where_nothing_is_seen_until_the_end_is_noticed() -> None:
    def of(*seen: bool) -> ProjectPlan:
        return ProjectPlan(goal="x", stages=tuple(TWO if one else ONE for one in seen))

    assert all_seen_at_the_end(of(False, False, True))
    assert all_seen_at_the_end(of(False, False, False, True))
    for fine in ((True, False, True), (False, True, False), (False, False, False), (False, True)):
        assert not all_seen_at_the_end(of(*fine))
    assert isinstance(ONE, ProjectStage)
