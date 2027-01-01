"""Building a real ELA in a test: a database on disk, a workspace, and the seven settings.

The database is a **file** and not ``:memory:``: ``build`` opens the engine itself from
``ELA_DB_URL``, and two in-memory engines are two different databases — the schema a test created
would not be the schema ELA finds. On a file, the migration a test applies is the one ELA reads.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import make_url

from ela.composition import Ela, Settings, build
from ela.infrastructure.persistence import make_engine
from ela.infrastructure.persistence.orm import Base
from ela.testing.fakes import FakePower

TOKEN = "x" * 40
"""Long enough for ``ELA_API_TOKEN`` and empty of entropy: a plausible-looking token committed to
the repository is how a secret scanner learns to ignore secrets (M5.3, the CI fix)."""

DB = "ELA_DB_URL"
WORKSPACE = "ELA_WORKSPACE_DIR"
API_TOKEN = "ELA_API_TOKEN"
PERCEPTION = "ELA_PERCEPTION_ENABLED"
CAPTURES = "ELA_CAPTURE_DIR"
POLL = "ELA_NODE_POLL_SECONDS"
FS_ROOT = "ELA_FS_ROOT"
FS_SCOPE = "ELA_FS_SCOPE"
SCOPE = '["ELA"]'
"""The scope of every test that builds an ELA: one folder, ``ELA``, in the form of M13.17."""
TERMINAL_PROGRAMS = "ELA_TERMINAL_PROGRAMS"
NODE_STATE = "ELA_NODE_STATE_DIR"
BROWSER_SITES = "ELA_BROWSER_SITES"


def declare(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, **extra: str) -> None:
    """The minimum an ELA needs, plus whatever the test wants to say.

    Perception is **off** unless a test asks for it, and for the same reason the database is a
    temporary file: with it on, every application start-up spawns a helper and reads *this*
    machine, so the suite would say one thing on a Mac and another on a runner. The tests that
    are about perception turn it back on and say what the probe answers.
    """
    monkeypatch.setenv(DB, database_url(tmp_path))
    monkeypatch.setenv(WORKSPACE, str(tmp_path / "workspace"))
    # Beside the temporary database, for the same reason it is beside the real one — and because
    # a test that left the default alone would create ``~/.ela/captures`` on whoever ran it.
    monkeypatch.setenv(CAPTURES, str(tmp_path / "captures"))
    # The folder of the node's secret (M13.17b, answer 54): its default is ELA's home, like the
    # three above, and an ELA built in a test resolves it among its places — the real one, before
    # M13.17b.
    # ``tests/test_the_environment_of_the_suite.py`` derives every default under the home and wants
    # each written here.
    monkeypatch.setenv(NODE_STATE, str(tmp_path / "node"))
    monkeypatch.setenv(API_TOKEN, TOKEN)
    # The folder ``fs.read`` and ``fs.write`` may touch (M13.1 dec. A): both lines or no start-up,
    # and under ``tmp_path`` for the reason the captures are — a test that left them out would be
    # a test that cannot start, and one that named a real folder would write in somebody's home.
    # The scope is ``["ELA"]`` and not ``["ela"]``: it is the folder ``GETTING_STARTED.md`` names
    # and the one the example plans use, so the suite walks the paths of the guide — in the form
    # M13.17 teaches, a list of JSON (the line of yesterday is refused, answer 35 of its review).
    monkeypatch.setenv(FS_ROOT, str(_declared_root(tmp_path)))
    monkeypatch.setenv(FS_SCOPE, SCOPE)
    # The programs ``terminal.run`` may launch (M13.2 dec. 16): required, and ``[]`` is an answer.
    # No program unless a test declares one — a suite that launched programs by default would be
    # reading the machine it runs on.
    monkeypatch.setenv(TERMINAL_PROGRAMS, "[]")
    # The sites the browser may open (M13.4): required, and ``[]`` is an answer. No site unless a
    # test declares one — a suite that opened pages by default would be reading the network.
    monkeypatch.setenv(BROWSER_SITES, "[]")
    # Off by default, but a fixture that turned it on before this ran keeps it on: the
    # environment has already been emptied of ``ELA_`` by ``_only_the_declared_environment``,
    # so anything present here was put there by the test on purpose.
    monkeypatch.setenv(PERCEPTION, os.environ.get(PERCEPTION, "false"))
    # A second, not the twenty-five of production: ``POST /nodes/work`` holds a request that found
    # nothing for this long, and a suite that waited out the real window would pay it per test
    # (M12.2, ADR 0038 §11). What the window *is* has its own test, in ``tests/composition``.
    monkeypatch.setenv(POLL, os.environ.get(POLL, "1"))
    for name, value in extra.items():
        monkeypatch.setenv(name, value)


def _declared_root(tmp_path: Path) -> Path:
    """A root that exists, and the folder its scope opens: created here, because ELA never creates
    either — and since M13.17 every folder of the scope must be there at the start-up.

    It sits beside the workspace and the captures rather than holding them: since M13.17 a root
    may hold what ELA uses to exist (ADR 0074), and the tests that build one say so; this one is
    the plain case, a folder of the user's that is nothing of ELA's.
    """
    root = tmp_path / "files"
    (root / "ELA").mkdir(parents=True, exist_ok=True)
    return root


def database_url(tmp_path: Path) -> str:
    return f"sqlite:///{(tmp_path / 'ela.db').as_posix()}"


_empty: list[tuple[tuple[object, ...], bytes]] = []
"""The bytes of the first empty database of this process, and what it was made from."""


def _tables() -> tuple[object, ...]:
    """The tables ``create_all`` is asked for, with their columns, their indices and their
    constraints, compared by identity (:func:`create_schema`). **Not all that it makes**: the
    triggers of the audit log, which ``orm.py`` adds after a table is created (``after_create``),
    are in the bytes and are not looked at here — a listener added or taken away while a process
    runs would not make another database. ``test_the_schema_is_made_once.py`` compares the two
    databases whole, triggers included."""
    return tuple(
        part
        for table in Base.metadata.tables.values()
        for part in (table, *table.columns, *table.indexes, *table.constraints)
    )


async def create_schema(url: str) -> None:
    """What ``uv run alembic upgrade head`` does, without alembic: ELA refuses to start without.

    **Made once in a process, and written again byte for byte** (M9.10, repair 4): the suite asks
    for the same empty database well over a thousand times. The bytes are read from a file this
    function made from nothing, with its engine closed and its journal folded into it, and are
    written only where there is no file yet and the folder is there; a database that exists, one in
    memory, a folder still to be made, other tables: ``create_all``, as before."""
    tables, asked = _tables(), make_url(url)
    a_file = asked.drivername == "sqlite" and asked.database not in (None, "", ":memory:")
    path = Path(str(asked.database)) if a_file else None
    new = path is not None and not path.exists() and path.parent.is_dir()
    if new and _empty and _same(_empty[0][0], tables):
        assert path is not None
        path.write_bytes(_empty[0][1])
        return
    engine = make_engine(url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()
    if new:
        assert path is not None
        assert not Path(f"{path}-wal").exists(), "what is still in the journal is not in the bytes"
        _empty[:] = [(tables, path.read_bytes())]


def _same(some: tuple[object, ...], others: tuple[object, ...]) -> bool:
    return len(some) == len(others) and all(a is b for a, b in zip(some, others, strict=True))


def enter_the_declared_environment(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """No ``ELA_`` variable and no ``.env`` but the ones the test asks for: the variables taken
    away, and ``folder`` the folder of work, where a load of the settings looks for its ``.env``.

    Both matter: the suite must say the same thing on a machine where ELA is configured for real
    and on a machine where it is not. **A function, since M13.17b** (answer 39 (c)): a fixture of a
    module that builds an ELA enters it with its own ``MonkeyPatch.context()`` — the fixture below
    is of a function, and pytest sets up the fixtures of a module before it.
    """
    for name in list(os.environ):
        if name.startswith("ELA_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(folder)


@pytest.fixture(autouse=True)
def _only_the_declared_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The declared environment, for every test of a module that imports this fixture."""
    enter_the_declared_environment(monkeypatch, tmp_path)


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    declare(monkeypatch, tmp_path)
    return Settings.load()


@pytest.fixture
async def ela(settings: Settings) -> AsyncIterator[Ela]:
    """ELA as ``build`` makes it, on a migrated database, released at the end.

    With a :class:`~ela.testing.fakes.FakePower` that answers ``UNKNOWN`` until a test says
    otherwise (M12.3c): ``local``'s heartbeats read the power source, and a placement between
    ``local`` and a node would otherwise depend on whether the machine running the suite is plugged
    in — the same suite saying one thing at the desk and another on the train.
    """
    await create_schema(settings.persistence.db_url)
    built = await build(settings, power=FakePower())
    try:
        yield built
    finally:
        await built.aclose()
