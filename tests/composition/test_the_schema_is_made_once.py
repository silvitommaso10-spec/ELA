"""The empty database of a test is made once in a process and written again (M9.10, repair 4).

``create_schema`` of ``tests/composition/support.py`` keeps the bytes of the first empty database
it makes. What could go wrong: bytes that are not the database ``create_all`` makes, bytes taken
from a database that already held something, a file that was there written over, tables that
changed in the meantime. Each is built here, and the two databases are compared whole.
"""

from __future__ import annotations

import sqlite3
import stat
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Column, Integer, MetaData, Table

from ela.infrastructure.persistence import make_engine, missing_tables
from ela.infrastructure.persistence.orm import Base
from tests.composition import support


@pytest.fixture
def made(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The databases ``create_all`` is run on from here on, with a memory that starts empty."""
    asked: list[str] = []
    create_all: Callable[..., None] = MetaData.create_all

    def watched(self: MetaData, bind: Any, *rest: Any, **named: Any) -> None:
        asked.append(Path(bind.engine.url.database).name)
        create_all(self, bind, *rest, **named)

    monkeypatch.setattr(MetaData, "create_all", watched)
    monkeypatch.setattr(support, "_empty", [])
    return asked


def at(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


def everything(path: Path) -> dict[str, Any]:
    """A database, whole: its tables, indices and triggers as SQL, how many rows each table holds,
    and what the file itself says it is."""
    with closing(sqlite3.connect(path)) as opened:
        schema = opened.execute("select type, name, tbl_name, sql from sqlite_master").fetchall()
        tables = [name for kind, name, *_ in schema if kind == "table"]
        rows = {one: opened.execute(f'select count(*) from "{one}"').fetchone() for one in tables}
        words = ("journal_mode", "user_version", "application_id", "page_size", "encoding")
        says = {one: opened.execute(f"pragma {one}").fetchone() for one in words}
        checked = opened.execute("pragma integrity_check").fetchall()
    return {"schema": sorted(schema, key=str), "rows": rows, "says": says, "check": checked}


async def test_the_second_database_is_the_first_whole(made: list[str], tmp_path: Path) -> None:
    first, second = tmp_path / "first.db", tmp_path / "second.db"
    await support.create_schema(at(first))
    await support.create_schema(at(second))

    assert made == ["first.db"], "create_all ran once"
    assert second.read_bytes() == first.read_bytes()
    assert everything(second) == everything(first)
    assert everything(second)["check"] == [("ok",)]
    assert set(everything(second)["rows"]) >= set(Base.metadata.tables)
    assert not any(count for (count,) in everything(second)["rows"].values())
    assert stat.filemode(second.stat().st_mode) == stat.filemode(first.stat().st_mode)


async def test_the_second_database_is_the_one_ela_wants(made: list[str], tmp_path: Path) -> None:
    """Asked by ELA's own check, at the start-up."""
    for name in ("first.db", "second.db"):
        await support.create_schema(at(tmp_path / name))
        engine = make_engine(at(tmp_path / name))
        try:
            assert await missing_tables(engine) == ()
        finally:
            await engine.dispose()
    assert made == ["first.db"]


async def test_a_database_that_is_there_is_not_written_over(
    made: list[str], tmp_path: Path
) -> None:
    """What it holds stays, and its bytes are never the ones that are kept."""
    held = tmp_path / "held.db"
    with closing(sqlite3.connect(held)) as opened:
        opened.execute("create table notes (words text)")
        opened.execute("insert into notes values ('mine')")
        opened.commit()

    await support.create_schema(at(held))
    assert everything(held)["rows"]["notes"] == (1,)
    assert set(everything(held)["rows"]) >= set(Base.metadata.tables)
    await support.create_schema(at(tmp_path / "new.db"))
    await support.create_schema(at(held))

    assert made == ["held.db", "new.db", "held.db"]
    assert "notes" not in everything(tmp_path / "new.db")["rows"]
    assert everything(held)["rows"]["notes"] == (1,)


async def test_a_folder_that_is_not_there_is_ela_s_to_make(made: list[str], tmp_path: Path) -> None:
    await support.create_schema(at(tmp_path / "first.db"))
    await support.create_schema(at(tmp_path / "of" / "its" / "own.db"))

    assert made == ["first.db", "own.db"]
    assert (tmp_path / "of" / "its").is_dir()


async def test_a_database_in_memory_is_nobody_s_file(made: list[str], tmp_path: Path) -> None:
    await support.create_schema("sqlite:///:memory:")
    await support.create_schema(at(tmp_path / "first.db"))

    assert made == [":memory:", "first.db"]
    assert set(everything(tmp_path / "first.db")["rows"]) >= set(Base.metadata.tables)


async def test_other_tables_make_another_database(
    made: list[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    await support.create_schema(at(tmp_path / "first.db"))
    more = MetaData()
    for table in Base.metadata.sorted_tables:
        table.to_metadata(more)
    Table("one_more", more, Column("id", Integer, primary_key=True))
    with monkeypatch.context() as changed:
        changed.setattr(Base, "metadata", more)
        await support.create_schema(at(tmp_path / "more.db"))
    await support.create_schema(at(tmp_path / "again.db"))

    assert made == ["first.db", "more.db", "again.db"]
    assert "one_more" in everything(tmp_path / "more.db")["rows"]
    assert "one_more" not in everything(tmp_path / "again.db")["rows"]


async def test_the_same_tables_changed_in_place_make_another_database(
    made: list[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ours = MetaData()
    one = Table("one", ours, Column("id", Integer, primary_key=True))
    monkeypatch.setattr(Base, "metadata", ours)
    await support.create_schema(at(tmp_path / "first.db"))
    one.append_column(Column("more", Integer, index=True))
    await support.create_schema(at(tmp_path / "second.db"))

    assert made == ["first.db", "second.db"]
    assert "more" in str(everything(tmp_path / "second.db")["schema"])


async def test_an_address_ela_refuses_is_refused_after_the_first_too(
    made: list[str], tmp_path: Path
) -> None:
    await support.create_schema(at(tmp_path / "first.db"))
    with pytest.raises(ValueError, match="only the 'sqlite' dialect"):
        await support.create_schema(at(tmp_path / "second.db").replace("sqlite", "postgresql"))
    assert not (tmp_path / "second.db").exists()
