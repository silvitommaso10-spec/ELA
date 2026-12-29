"""The records of a project's sessions, taken away (M14.7, decision 46), on folders of the test's.
That these are the names Claude Code gives is in ``test_a_session_in_its_fences.py``."""

from __future__ import annotations

from pathlib import Path

from ela.infrastructure.machine.fences.records import forgotten
from ela.infrastructure.machine.fences.workshop import Places

MINE, OTHER = "a" * 32, "b" * 32


def placed(root: Path, *names: str) -> list[Path]:
    made = [root / name for name in names]
    for one in made:
        one.parent.mkdir(parents=True, exist_ok=True)
        one.write_text("x", encoding="utf-8")
    return made


def test_only_the_records_of_this_project_go(tmp_path: Path) -> None:
    configuration = tmp_path / "claude"
    mine = placed(
        configuration,
        f"projects/-ela-projects-{MINE}-void/s-1.jsonl",
        f"projects/-ela-projects-{MINE}-void/s-1/tool-results/x.txt",
        "file-history/s-1/x",
        "todos/s-1-agent.json",
    )
    others = placed(
        configuration,
        ".credentials.json",
        f"projects/-ela-projects-{OTHER}-void/s-2.jsonl",
        "todos/s-2-agent.json",
    )
    outside = placed(tmp_path, "outside/s-1")
    (configuration / "linked").symlink_to(tmp_path / "outside")
    places = Places(tmp_path / "projects" / MINE, configuration, tmp_path / "tools")
    assert forgotten(places) == len(mine)
    assert not any(one.exists() for one in mine)
    assert all(one.exists() for one in (*others, *outside))
    assert forgotten(places) == 0


def test_with_no_records_there_is_nothing_to_take_away(tmp_path: Path) -> None:
    places = Places(tmp_path / MINE, tmp_path / "claude", tmp_path / "tools")
    assert forgotten(places) == 0
    placed(tmp_path / "elsewhere", f"{MINE}/s-1.jsonl")
    (tmp_path / "claude").mkdir()
    (tmp_path / "claude" / "projects").symlink_to(tmp_path / "elsewhere")
    assert forgotten(places) == 0
    assert (tmp_path / "elsewhere" / MINE / "s-1.jsonl").exists()
