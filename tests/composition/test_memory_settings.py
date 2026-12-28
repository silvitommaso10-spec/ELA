"""``ELA_MEMORY_DIR``: where the files of the memory are, and only the Core's (M15.4, ADR 0087 §1).

Optional: without it the memory is beside the capture store, in a folder ELA makes at the first
gesture of the person. A declared one ELA cannot honour stops the start-up with its reason; and the
settings make nothing.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import ela
from ela.composition import ConfigurationError, NodeConfig, Settings
from ela.composition.settings import COPIED_ELSEWHERE, MemorySettings
from tests.composition.support import CAPTURES, WORKSPACE, declare

FOLDER = "ELA_MEMORY_DIR"


def loaded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, **extra: str) -> Settings:
    declare(monkeypatch, tmp_path, **extra)
    return Settings.load()


def refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, folder: str) -> str:
    declare(monkeypatch, tmp_path, **{FOLDER: folder})
    with pytest.raises(ConfigurationError) as raised:
        Settings.load()
    return str(raised.value)


def test_the_line_is_the_section_s_and_no_node_reads_it() -> None:
    prefix = MemorySettings.model_config.get("env_prefix", "")

    assert {f"{prefix}{field}".upper() for field in MemorySettings.model_fields} == {FOLDER}
    assert "memory" not in NodeConfig.model_fields


@pytest.mark.parametrize("written", [{}, {FOLDER: ""}])
def test_without_the_line_it_is_beside_the_capture_store(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, written: dict[str, str]
) -> None:
    settings = loaded(monkeypatch, tmp_path, **written)

    assert settings.memory.memory_dir is None
    assert settings.memory_dir == settings.captures.capture_dir.parent / "memoria"
    assert not settings.memory_dir.exists()


def test_a_declared_folder_is_read_and_not_made(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    folder = tmp_path / "di chi la scrive" / "memoria"

    settings = loaded(monkeypatch, tmp_path, **{FOLDER: str(folder)})

    assert settings.memory_dir == folder
    assert not folder.parent.exists()


def test_it_is_among_the_places_of_ela(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No program and no step of ELA's reaches it: what protects the others protects it."""
    folder = tmp_path / "memoria"

    settings = loaded(monkeypatch, tmp_path, **{FOLDER: str(folder)})

    assert settings.ela_s_own()["the memory"] == folder.resolve()


@pytest.mark.parametrize("written", ["memoria", "./memoria", "~/.ela/memoria"])
def test_a_path_that_is_not_whole_stops_the_start_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, written: str
) -> None:
    message = refused(monkeypatch, tmp_path, written)

    assert FOLDER in message and "absolute path" in message


def test_a_folder_inside_ela_s_code_stops_the_start_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    inside = Path(ela.__file__).resolve().parents[2] / "memoria"

    assert "source tree" in refused(monkeypatch, tmp_path, str(inside))


@pytest.mark.parametrize("copied", COPIED_ELSEWHERE)
def test_a_folder_the_system_copies_elsewhere_stops_the_start_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, copied: str
) -> None:
    home = tmp_path / "home"
    (home / copied).mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))

    message = refused(monkeypatch, tmp_path, str(home / copied / "memoria"))

    assert f"~/{copied}" in message and "leaves this machine" in message


@pytest.mark.parametrize(
    ("place", "what"), [(WORKSPACE, "the workspace"), (CAPTURES, "the capture store")]
)
@pytest.mark.parametrize("which", ["inside", "around"])
def test_a_folder_mixed_with_one_ela_uses_for_something_else_stops_the_start_up(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, place: str, what: str, which: str
) -> None:
    other = tmp_path / "altro" / "posto"
    folder = other / "memoria" if which == "inside" else other.parent
    declare(monkeypatch, tmp_path, **{place: str(other), FOLDER: str(folder)})

    with pytest.raises(ConfigurationError) as raised:
        Settings.load()

    assert what in str(raised.value) and "contain one another" in str(raised.value)
