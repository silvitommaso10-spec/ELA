"""**How long a real browser is waited for**, read from the form of the waits (M9.13).

Until 2027-01-01 a browser was up in 15 seconds at the most; that day six in a row took from 18 to
22, and a test that was right was red: it waited 20 seconds for something that came after a launch.
So a fact of a real browser has **one ceiling**, ``tests.awaited.WITH_A_BROWSER``: wide, because all
it does is make a red test fall. The day after it was the other end of a browser: a healthy closing
had not ended in the two seconds its test gave it, and ELA killed it. So the limit of a closing is a
ceiling too, and a test that wants it to go by moves the clock.

**Which modules** is found and not listed: the ones that have ``nothing_left_behind`` among their
names — the fixture that takes away what a real browser leaves —, and the ones of Windows that ask
for the browser of the node.

**In them every ceiling names that one.** A ceiling is: ``asyncio.timeout``, a ``wait_for``, a
``timeout=`` of anything, a ``.wait`` of a number, a deadline made with a clock, the time a tool is
given (``timeout_seconds``), a grace that only sleeps, **the limit a browser gives its closings**
(``closing=``), and **what a function makes a ceiling of**, judged where it is called — and, where
who calls says nothing, the one the function has by itself.
Where the time is what the test is about, :func:`tests.awaited.lasts` says so in its place.

It is not part of ``tests/passing_time.py``: that one reads time let pass, a module at a time, and
leaves the ceilings out on purpose; this has to know who has a browser, and who hands a ceiling on.

**What it does not see**: a time written inside a text; the 30 seconds Playwright has of its own;
how long ELA looks at a page that is open already; a deadline made with ``time.time``; the waits of
a helper of a module that has no browser; a module that opens a real browser and does not take that
fixture; **the limit of a browser the node makes by itself** (``the_node_s_browser``), which is
ELA's — the two tests of Windows that close one healthy widen it by hand —; and a closing killed at
its limit in a test that does not read who was killed.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tests.passing_time import FUNCTIONS, WORDS, named, short

__all__ = ["BOUND", "NAME", "Found", "Taker", "every", "found", "has_a_browser", "takers"]

NAME: Final = "WITH_A_BROWSER"
"""The ceiling of a wait, in ``tests/awaited.py``."""
BOUND: Final = "NO_TEST_WAITS_FOR_EVER"
"""The bound of a whole test, which no wait is for: the one other name."""
LEFTOVERS: Final = "nothing_left_behind"
OF_THE_NODE: Final = frozenset({"the_node_s_browser", "WINDOWS"})
DEFINED: Final = (ast.FunctionDef, ast.AsyncFunctionDef)
SAID: Final = ("timeout", "closing")
"""The names a ceiling is given by, whoever takes it: the time of a wait, and the limit ELA gives a
closing of the browser (``closing=``) — past it ELA kills what it was closing."""
CLOCKS: Final = frozenset({"time", "monotonic"})
"""What a deadline is made with: the loop's ``time`` too, and not ``time.time``, which says what day
it is — a cookie that ends in a month is no wait."""

ANOTHER: Final = "another ceiling where the browser is a real one"
ITS_OWN: Final = "left to the ceiling it has by itself, which is not a browser's"
NO_REASON: Final = "a duration said without a reason"


@dataclass(frozen=True)
class Found:
    """A ceiling, at a line: its text, and what is wrong with it — nothing, when it is the one."""

    line: int
    text: str
    wrong: str


@dataclass(frozen=True)
class Taker:
    """A function one of whose arguments is a ceiling: which, and what it is when nobody says."""

    argument: str
    position: int | None
    by_itself: ast.expr | None


ELA_S_TOOLS: Final[Mapping[str, Taker]] = {
    "Browsing": Taker("timeout_seconds", None, ast.Name("BROWSER_TIMEOUT_SECONDS"))
}
"""What gives a tool of ELA's its time, which the launch is a part of."""


def has_a_browser(tree: ast.Module) -> bool:
    """Whether the browser of a module is a real one: by the names it has at its top."""
    names: set[str] = set()
    for one in tree.body:
        if isinstance(one, DEFINED):
            names.add(one.name)
        elif isinstance(one, ast.Import | ast.ImportFrom):
            names |= {name.asname or name.name for name in one.names}
        elif isinstance(one, ast.Assign):
            names |= {part.id for part in ast.walk(one) if isinstance(part, ast.Name)}
            names |= {part.attr for part in ast.walk(one.value) if isinstance(part, ast.Attribute)}
    return LEFTOVERS in names or names >= OF_THE_NODE


def found(tree: ast.Module, known: Mapping[str, Taker]) -> Iterator[Found]:
    """The ceilings of one module, right or wrong; ``known`` are the functions of the others that
    take one."""
    of_its_own = takers([tree], known)
    here = {one.name for one in ast.walk(tree) if isinstance(one, DEFINED)}
    resolved = {name: one for name, one in known.items() if name not in here} | of_its_own
    for function in ast.walk(tree):
        if isinstance(function, DEFINED):
            taker = of_its_own.get(function.name)
            if taker is not None and taker.by_itself is not None:
                wrong = _wrong(taker.by_itself, frozenset())
                yield Found(function.lineno, f"def {function.name}", wrong)
    for node, ceiling, above in _ceilings(tree, known, resolved):
        text = short(ast.unparse(node))
        if isinstance(ceiling, Taker):
            right = ceiling.by_itself is None or not _wrong(ceiling.by_itself, frozenset())
            yield Found(node.lineno, text, "" if right else ITS_OWN)
        else:
            yield Found(node.lineno, text, _wrong(ceiling, above))


def takers(trees: Iterable[ast.Module], known: Mapping[str, Taker]) -> dict[str, Taker]:
    """The functions of ``trees`` that make a ceiling of an argument — one that hands it on to
    another of them too."""
    functions = [one for tree in trees for one in ast.walk(tree) if isinstance(one, DEFINED)]
    taken: dict[str, Taker] = {}
    while True:
        before = len(taken)
        for function in functions:
            if function.name not in taken:
                used = {
                    part.id
                    for _, ceiling, _ in _ceilings(function, known, known | taken)
                    if isinstance(ceiling, ast.expr)
                    for part in ast.walk(ceiling)
                    if isinstance(part, ast.Name)
                }
                for one in _arguments(function):
                    if one.argument in used:
                        taken[function.name] = one
        if len(taken) == before:
            return taken


def _arguments(function: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[Taker]:
    given = function.args
    names = [one.arg for one in (*given.posonlyargs, *given.args)]
    of_an_object = names[:1] in (["self"], ["cls"])
    defaults = [None] * (len(names) - len(given.defaults)) + list(given.defaults)
    for place, (name, default) in enumerate(zip(names, defaults, strict=True)):
        yield Taker(name, place - of_an_object, default)
    for one, default in zip(given.kwonlyargs, given.kw_defaults, strict=True):
        yield Taker(one.arg, None, default)


def _ceilings(
    tree: ast.AST, known: Mapping[str, Taker], resolved: Mapping[str, Taker]
) -> Iterator[tuple[ast.expr, ast.expr | Taker, frozenset[str]]]:
    """Every ceiling under ``tree``: where it is, what it is — or the function that was left to its
    own — and the arguments of the functions it is written in, which are judged by who calls.
    ``known`` is asked of a name after a dot, ``resolved`` of a bare one."""
    todo: list[tuple[ast.AST, frozenset[str]]] = [(tree, frozenset())]
    while todo:
        node, above = todo.pop()
        if isinstance(node, FUNCTIONS):
            given = node.args
            above |= {one.arg for one in (*given.posonlyargs, *given.args, *given.kwonlyargs)}
            if isinstance(node, ast.Lambda):  # a grace that only sleeps
                match node.body:
                    case ast.Call(args=[grace]) if named(node.body) == "sleep":
                        yield node, grace, above
        elif isinstance(node, ast.Call):
            ceiling = _of_a_call(node, known, resolved)
            if ceiling is not None:
                yield node, ceiling, above
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            for clock, other in ((node.left, node.right), (node.right, node.left)):
                if named(clock) in CLOCKS and ast.unparse(clock) != "time.time()":
                    yield node, other, above
        todo.extend((child, above) for child in ast.iter_child_nodes(node))


def _of_a_call(
    call: ast.Call, known: Mapping[str, Taker], resolved: Mapping[str, Taker]
) -> ast.expr | Taker | None:
    """The ceiling a call is given; the function itself, if it takes one and was given none."""
    written = {one.arg: one.value for one in call.keywords}
    for ceiling in SAID:
        if ceiling in written:
            return written[ceiling]
    name = named(call)
    of_a_thing = isinstance(call.func, ast.Attribute)
    of_asyncio = of_a_thing and named(call.func.value) == "asyncio"  # type: ignore[attr-defined]
    if of_asyncio:
        place = {"timeout": 0, "wait_for": 1}.get(name)
        return call.args[place] if place is not None and len(call.args) > place else None
    if of_a_thing and len(call.args) == 1:
        (only,) = call.args
        if name == "wait" or (name == "join" and _number(only) is not None):
            return only
    taker = (known if of_a_thing else resolved).get(name) or ELA_S_TOOLS.get(name)
    if taker is None or None in written:  # **how: whoever wrote it is judged there
        return None
    if taker.argument in written:
        return written[taker.argument]
    if taker.position is not None and len(call.args) > taker.position:
        return call.args[taker.position]
    return taker


def _wrong(ceiling: ast.expr, above: frozenset[str]) -> str:
    """What is wrong with a ceiling: nothing, when it is the one or more, says why it is another,
    waits as long as it takes, or is what somebody gives."""
    if named(ceiling) == "lasts":
        match ceiling:
            case ast.Call(args=[_, ast.Constant(value=str() as why)]) if len(why.split()) >= WORDS:
                return ""
        return NO_REASON
    return "" if _is_the_one(ceiling, above) else ANOTHER


def _is_the_one(ceiling: ast.expr, above: frozenset[str]) -> bool:
    match ceiling:
        case ast.Constant(value=value):  # None, and Playwright's 0: as long as it takes
            return not value
        case ast.Name() | ast.Attribute():
            return named(ceiling) in {NAME, BOUND} | above
        case ast.BinOp(op=ast.Mult() | ast.Add()):  # two of them, or its milliseconds
            sides = (ceiling.left, ceiling.right)
            return any(_is_the_one(one, above) for one in sides) and all(
                (_number(one) or 1) >= 1 for one in sides
            )
    return False


def _number(written: ast.expr) -> float | None:
    match written:
        case ast.Constant(value=int() | float() as value):
            return value
    return None


def every(root: Path) -> dict[str, list[Found]]:
    """The modules under ``root`` whose browser is a real one, each with its ceilings."""
    trees = {
        path.relative_to(root).as_posix(): ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(root.rglob("*.py"))
    }
    browsers = {path: tree for path, tree in trees.items() if has_a_browser(tree)}
    helpers = [tree for path, tree in trees.items() if path == "awaited.py"]
    known = takers([*helpers, *browsers.values()], {})
    return {path: list(found(tree, known)) for path, tree in browsers.items()}
