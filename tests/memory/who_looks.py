"""Who looks at the memory of ELA, read in the source (M15.4, decision 164; ADR 0087 §8).

The pages and the command line say that for now ELA keeps what the person writes and finds it, and
does not look at it when it answers, plans or works. **That is true as long as only two kinds of
module have the memory**: the ones that show it to a person, and the ones that compose ELA. Nobody
writes here who they are: it comes from the closed list of architecture rule 85 and from the places
where the composed memory goes.

The list alone is not enough, for two reasons, and each has its look: who composes ELA is in the
list already, and could hand the memory to somebody that is not; and who imports the routes of the
memory asks it without naming it.

**Who learns is behind the yes of the person** (ADR 0088 §7): what has ``memory.learning`` gets
nothing from the memory until somebody has said yes, and it counts as looking from the day there is
a place in ELA where a yes can be said. What has ``memory.presences`` is never told a word, and its
types say so (``tests/memory/test_who_looks.py``).

What it does not see: ``getattr``, and a reader that opens the files by itself.
"""

from __future__ import annotations

import ast
from collections.abc import Collection, Iterator, Sequence
from pathlib import Path
from typing import Final

from tests.architecture.rules import (
    MEMORY_OF_ELA,
    MEMORY_READERS,
    ROOT_PACKAGE,
    _is_within,
    _last_name,
    _source_files,
    imported_modules,
    parsed,
    walked,
)

__all__ = ["who_can_say_yes", "who_looks", "wrong_with"]

SURFACES: Final = Path("api")
FORMS: Final = SURFACES / "schemas.py"
"""What the routes of the memory answer with: forms, and nobody who asks."""
ROOT: Final = Path("composition") / "root.py"
APP: Final = SURFACES / "app.py"
ROUTES: Final = f"{ROOT_PACKAGE}.api.memory"
ROOM: Final = "MemoryRoom"
COMPOSED: Final = "Ela"
OF_THE_ROOM: Final = frozenset({"begin", "close"})
"""All that who composes ELA does with it: opened at a start, let go of at a stop."""
LEARNER: Final = Path("tools") / "memory.py"
"""The one reader that is handed only what is behind the yes."""
LEARNING: Final = "learning"
NO_WORD: Final = "presences"
YES: Final = "say_yes"


def _shows_it(where: Path) -> bool:
    """A surface of the memory is in the API and has its name, or is the forms of what it says."""
    return where == FORMS or (where.parent == SURFACES and MEMORY_OF_ELA in where.stem)


def who_can_say_yes(pkg_root: Path) -> tuple[str, ...]:
    """Where in ELA a person can say that what they say may be learned: outside the memory, which
    only keeps the yes."""
    return tuple(
        sorted(
            path.relative_to(pkg_root).as_posix()
            for path in _source_files(pkg_root)
            if path.relative_to(pkg_root).parts[0] != MEMORY_OF_ELA
            and any(
                isinstance(one, ast.Attribute) and one.attr == YES for one in walked(parsed(path))
            )
        )
    )


def who_looks(pkg_root: Path, readers: Collection[Path] = MEMORY_READERS) -> tuple[str, ...]:
    """Who has the memory and is neither a surface of it nor who composes ELA."""
    composers = (ROOT, APP)
    shut = not who_can_say_yes(pkg_root)
    nobody = {*composers, LEARNER} if shut else set(composers)
    found = {one.as_posix() for one in readers if not _shows_it(one) and one not in nobody}
    for path in _source_files(pkg_root):
        where = path.relative_to(pkg_root)
        if _shows_it(where) or where in composers:
            continue
        if any(_is_within(name, ROUTES) for name, _ in imported_modules(path, pkg_root)):
            found.add(where.as_posix())
    for where in composers:
        tree = parsed(pkg_root / where)
        found |= {f"{where.as_posix()}:{node.lineno}" for node in _handed_on(tree, shut=shut)}
    return tuple(sorted(found))


def _handed_on(tree: ast.Module, *, shut: bool) -> Iterator[ast.expr]:
    """Where who composes ELA gives the memory to somebody else. Closed world: whatever is not the
    composed ELA that receives it, a start, a stop or a door with no word behind it is somebody."""
    calls = [node for node in walked(tree) if isinstance(node, ast.Call)]
    made = [one for one in calls if _last_name(one.func) == ROOM]
    bound = [
        node
        for node in walked(tree)
        if isinstance(node, ast.Assign) and any(node.value is one for one in made)
    ]
    names = {target.id for node in bound for target in node.targets if isinstance(target, ast.Name)}
    received = {
        id(keyword.value)
        for one in calls
        if _last_name(one.func) == COMPOSED
        for keyword in one.keywords
        if keyword.arg == MEMORY_OF_ELA
    }
    begun = {
        id(one.func.value)
        for one in calls
        if isinstance(one.func, ast.Attribute) and one.func.attr in OF_THE_ROOM
    }
    doors = {NO_WORD, LEARNING} if shut else {NO_WORD}
    through = {
        id(one.value)
        for one in walked(tree)
        if isinstance(one, ast.Attribute) and one.attr in doors
    }
    fine = received | begun | through
    yield from (one for one in made if not any(node.value is one for node in bound))
    for node in walked(tree):
        kept = isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in names
        of_ela = (
            isinstance(node, ast.Attribute)
            and node.attr == MEMORY_OF_ELA
            and _last_name(node.value) == ROOT_PACKAGE
        )
        if isinstance(node, ast.expr) and (kept or of_ela) and id(node) not in fine:
            yield node


def wrong_with(said: bool, looking: Sequence[str]) -> str | None:
    """What is wrong with the sentence «for now», where it is said or where it is not."""
    if looking and said:
        return (
            f"the memory is looked at by {', '.join(looking)} too: «for now ELA does not look at "
            "it» is not true any more. Change that sentence, in both languages"
        )
    if not looking and not said:
        return "only the surfaces look at the memory, and here nothing says so"
    return None
