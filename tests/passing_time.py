"""**Time a test lets pass**, read from the form of its waits (M9.12, ADR 0097).

A wait with a ceiling ends on an event, and a ceiling that is too short falls red by itself. What
decided a verdict wrongly, in every one of the 37 waits read by hand in November, was time let
pass: a sleep, a timer, a program that sleeps a little. This reads those alone, in the modules of
``tests/``, and each of them is one of three things:

1. **a pace**: a sleep in a loop that ends on a thing. The clock is not one, and neither is a count
   of the loop's own turns: ``while n < 5`` and ``for i in range(5)`` are time let pass;
2. **never**: :data:`NEVER` seconds or more, *not written in the body of a test*. It stands for
   what does not answer. That is all that is looked at: that nobody waits for its end, the form
   does not prove;
3. **said**: :func:`tests.awaited.lasts`, with its reason, in the place of the seconds.

**Anything else is red**, and so are, always, a sleep of Playwright's page and a signal waited for
with a function and a sleep (M9.8b). A reason is red too where the form says it already, or when it
is shorter than :data:`WORDS` words: it is the call itself, it goes away with the wait, and it
cannot become false in silence. Whether it is *true*, only who reads it knows.

**What it does not see**:

* a duration given to the product or to a helper, and ``scripts/``;
* a ceiling that is too short, or one whose end somebody picks up; a loop that goes on when its
  time is over, or that counts up to a number the rule does not know;
* a wait counted in turns of the event loop; ``select.select`` used to sleep; a ``sleep`` with
  another name;
* a sleep of :data:`NEVER` seconds or more in a function that a test calls and waits for;
* **a sleep in a loop that may leave early, whatever else the loop does**: with an ``if enough():
  break`` at the top, a loop that runs forty races and sleeps in each of them has the form of one
  that looks until a thing is there (``tests/memory/test_the_exchange.py`` of M15.4).
"""

from __future__ import annotations

import ast
import re
import textwrap
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

__all__ = ["NEVER", "SHORT", "WORDS", "Found", "Module", "every"]

NEVER: Final = 20.0
"""The seconds that stand for «it does not answer»: ``CEILING``, the longest a test waits."""
SHORT: Final = 5.0
"""Under this, a silent wait and a stopwatch have no margin for a slow machine."""
WORDS: Final = 4
"""A reason says something: one word does not."""

SPEAKS_OF_TIME: Final = re.compile(
    r"sleep|signal|Timer|call_later|set(?:Timeout|Interval)|monotonic|perf_counter|\btime\("
    r"|\bwait\(|wait_for_timeout|\.join\((?:timeout|[0-9A-Za-z_.]+\))"
)
"""What a module that lets time pass, or measures it, cannot help writing: the others are parsed
for their numbers and no further."""
SLEEPS: Final = frozenset({"sleep", "time.sleep", "asyncio.sleep"})
CLOCKS: Final = frozenset({"time", "monotonic", "perf_counter", "perf_counter_ns", "monotonic_ns"})
ENDS: Final = frozenset({"done", "cancelled", "is_set", "is_alive"})
"""What says that the thing a silent wait was for has come, or is over."""
IN_A_PAGE: Final = re.compile(r"\bset(?:Timeout|Interval)\((.*)", re.DOTALL)
IN_A_SHELL: Final = re.compile(r"(?:^|[\s;&|/'\"])sleep ([0-9.]+)")
A_LOOP_OF_THE_SHELL: Final = re.compile(r"\b(?:while|until)\s+(?!:|true\b)[^\n;]*;?\s*do\s")
"""One with a condition: ``while :`` has none."""

FUNCTIONS: Final = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)

NO_PACE: Final = "a sleep that no loop ends on a thing"
LITTLE: Final = "a program that sleeps a little"


@dataclass(frozen=True)
class Found:
    """Time let pass, at a line: what it is, its text, and **what is wrong with it** — nothing,
    when the form says what it is for, or the test does."""

    line: int
    kind: str
    text: str
    wrong: str


def named(node: ast.AST) -> str:
    """The last name of ``node``, or of what it calls: ``asyncio.sleep(1)`` is ``sleep``."""
    node = node.func if isinstance(node, ast.Call) else node
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def short(text: str, width: int = 90) -> str:
    return text[:width].replace("\n", " ")


class Module:
    """One module, and what it lets pass."""

    def __init__(self, source: str, numbers: Mapping[str, float] | None = None) -> None:
        """``numbers``: the names whose value is known, besides the ones the module gives."""
        self.tree = ast.parse(source)
        self.numbers = dict(numbers or {})
        self._above: dict[ast.AST, ast.AST] = {}
        self._clocks_of: dict[ast.AST, frozenset[str]] = {}
        if SPEAKS_OF_TIME.search(source):
            for node in ast.walk(self.tree):
                self._above.update(dict.fromkeys(ast.iter_child_nodes(node), node))
        for statement in self.tree.body:
            self._learn(statement)

    def found(self) -> Iterator[Found]:
        """All the time the module lets pass, right or wrong."""
        if not self._above:
            return
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                yield from self._of_a_call(node)
            elif isinstance(node, ast.Assert):
                yield from self._of_a_stopwatch(node)
            elif isinstance(node, ast.Constant | ast.JoinedStr):
                yield from self._of_a_text(node)
            elif isinstance(node, ast.List | ast.Tuple):
                yield from self._of_an_argv(node)

    # --- numbers --------------------------------------------------------------------------

    def _learn(self, statement: ast.stmt) -> None:
        """A name given a number at the top of the module."""
        match statement:
            case ast.Assign(targets=[ast.Name(id=name), *_], value=value):
                number = self.seconds(value)
            case ast.AnnAssign(target=ast.Name(id=name), value=value):
                number = self.seconds(value)
            case _:
                return
        if number is not None:
            self.numbers[name] = number

    def seconds(self, node: ast.expr | None) -> float | None:
        """The number ``node`` is worth, if it can be read: written there, a name whose value is
        known, or a sum of them."""
        match node:
            case ast.Constant(value=int() | float() as value):
                return float(value)
            case ast.Name(id=name) | ast.Attribute(attr=name):
                return self.numbers.get(name)
            case ast.BinOp(left=left, op=operation, right=right):
                one, other = self.seconds(left), self.seconds(right)
                if one is not None and other is not None:
                    return _worked_out(one, operation, other)
        return None

    # --- where a node stands ---------------------------------------------------------------

    def _around(self, node: ast.AST) -> Iterator[ast.AST]:
        """What holds ``node``, from the nearest."""
        while node in self._above:
            node = self._above[node]
            yield node

    def _function(self, node: ast.AST) -> ast.AST:
        """The function ``node`` is written in, or the module."""
        around = (one for one in self._around(node) if isinstance(one, FUNCTIONS))
        return next(around, self.tree)

    def _in_the_body_of_a_test(self, node: ast.AST) -> bool:
        """Whether a test lets it pass there: a sleep handed to somebody is another thing."""
        function = self._function(node)
        return (
            isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef)
            and function.name.startswith("test_")
            and isinstance(self._above[node], ast.Await | ast.Expr)
        )

    # --- a loop that ends on a thing -------------------------------------------------------

    def _paced(self, node: ast.AST) -> bool:
        """Whether ``node`` is in a loop, of its own function, that ends on a thing: by its
        condition, or by a way out under one."""
        loop = self._loop(node)
        if loop is None:
            return False
        if isinstance(loop, ast.ListComp | ast.GeneratorExp):  # for _ in iter(asked, answer)
            return any(
                isinstance(one, ast.Call) and named(one) == "iter" and len(one.args) == 2
                for one in ast.walk(loop)
            )
        clocks, turns = self._clocks(self._function(node)), self._turns(loop)
        if isinstance(loop, ast.While) and not isinstance(loop.test, ast.Constant):
            condition = loop.test
            parts = condition.values if isinstance(condition, ast.BoolOp) else [condition]
            if any(self._is_of_a_thing(part, clocks, turns) for part in parts):
                return True
        return any(self._is_a_way_out(one, clocks, turns) for one in ast.walk(loop))

    def _loop(self, node: ast.AST) -> ast.AST | None:
        for one in self._around(node):
            if isinstance(one, FUNCTIONS):
                return None
            if isinstance(
                one, ast.While | ast.For | ast.AsyncFor | ast.ListComp | ast.GeneratorExp
            ):
                return one
        return None

    def _is_a_way_out(self, node: ast.AST, clocks: frozenset[str], turns: frozenset[str]) -> bool:
        """An ``if`` on a thing, or a ``try`` that may fail, which leaves the loop."""
        if isinstance(node, ast.If):
            return _leaves(node.body) and self._is_of_a_thing(node.test, clocks, turns)
        if isinstance(node, ast.Try):
            handled = (one.body for one in node.handlers)
            return any(map(_leaves, (node.body, node.orelse, *handled)))
        return False

    def _is_of_a_thing(
        self, condition: ast.expr, clocks: frozenset[str], turns: frozenset[str]
    ) -> bool:
        """Whether ``condition`` looks at something else than the clock and the turns."""
        if self._reads_a_clock(condition, clocks):
            return False
        read = self._read_by(condition)
        return not read or not read <= turns | clocks

    def _read_by(self, node: ast.AST) -> set[str]:
        """The names ``node`` reads, dotted as they are written, but for the known numbers."""
        if isinstance(node, ast.Name | ast.Attribute):
            return set() if self.seconds(node) is not None else {ast.unparse(node)}
        return {name for child in ast.iter_child_nodes(node) for name in self._read_by(child)}

    def _turns(self, loop: ast.AST) -> frozenset[str]:
        """The names that only say how many turns ``loop`` has made: what a ``for`` counts with,
        and what the loop adds a number to."""
        names: set[str] = set()
        counts_with = _counts_with(loop) if isinstance(loop, ast.For) else None
        if counts_with is not None:
            names |= {one.id for one in ast.walk(counts_with) if isinstance(one, ast.Name)}
        for node in ast.walk(loop):
            match node:
                case ast.AugAssign(target=target, value=value):
                    if self.seconds(value) is not None:
                        names.add(ast.unparse(target))
                case ast.Assign(targets=targets, value=ast.BinOp(left=left, right=right)):
                    if self.seconds(right) is not None:  # n = n + 1
                        names |= {ast.unparse(left)} & set(map(ast.unparse, targets))
        return frozenset(names)

    # --- clocks -----------------------------------------------------------------------------

    def _clocks(self, function: ast.AST) -> frozenset[str]:
        """The names a clock was read into, in ``function``, and the ones worked out of them."""
        if function not in self._clocks_of:
            names: frozenset[str] = frozenset()
            for _ in range(3):  # began, then took, then a limit made of it
                names |= {
                    target.id
                    for node in ast.walk(function)
                    if isinstance(node, ast.Assign) and self._reads_a_clock(node.value, names)
                    for target in node.targets
                    if isinstance(target, ast.Name)
                }
            self._clocks_of[function] = names
        return self._clocks_of[function]

    def _reads_a_clock(self, node: ast.AST, clocks: frozenset[str]) -> bool:
        return any(
            (isinstance(one, ast.Call) and named(one) in CLOCKS)
            or (isinstance(one, ast.Name) and one.id in clocks)
            for one in ast.walk(node)
        )

    # --- the verdict ------------------------------------------------------------------------

    def _said(self, duration: ast.expr | None) -> ast.Call | None:
        """``lasts(…)``, if that is what stands in the place of the duration."""
        if isinstance(duration, ast.Call) and named(duration) == "lasts":
            return duration
        return None

    def _without_its_reason(self, duration: ast.expr | None) -> ast.expr | None:
        said = self._said(duration)
        return said.args[0] if said is not None and said.args else duration

    def _judged(
        self, node: ast.expr | ast.stmt, kind: str, duration: ast.expr | None, wrong: str
    ) -> Found:
        """``wrong`` is what the form says of it; a reason in the place of the ``duration`` takes
        that away, and is wrong itself where there was nothing to take away."""
        said = self._said(duration)
        if said is not None:
            if not _is_a_reason(said):
                wrong = "a duration said without a reason"
            else:
                wrong = "" if wrong else "a reason where the form says it already"
        return Found(node.lineno, kind, short(ast.unparse(node)), wrong)

    def _unless_never(
        self, node: ast.expr | ast.stmt, kind: str, duration: ast.expr | None, wrong: str
    ) -> Found:
        """Wrong, unless it lasts so long that it stands for «never»."""
        written = self._without_its_reason(duration)
        seconds = self.seconds(written)
        if seconds is None and isinstance(written, ast.Constant):  # "60", of a program
            seconds = _number(str(written.value))
        never = seconds is not None and seconds >= NEVER
        return self._judged(node, kind, duration, "" if never else wrong)

    # --- calls ------------------------------------------------------------------------------

    def _of_a_call(self, call: ast.Call) -> Iterator[Found]:
        name = named(call)
        if name == "wait_for_timeout":
            wrong = "a sleep of the page: wait for what it shows"
            yield Found(call.lineno, "sleep", short(ast.unparse(call)), wrong)
        elif name == "sleep" and ast.unparse(call.func) in SLEEPS:
            yield from self._of_a_sleep(call)
        elif name == "signal" and len(call.args) == 2 and self._is_written_here(call.args[1]):
            yield from self._of_a_signal(call)
        elif name in {"Timer", "call_later"}:
            delay = _first(call, "interval", "delay")
            if delay is not None:
                yield self._unless_never(call, "timer", delay, "a timer")
        elif name in {"wait", "join"}:
            yield from self._of_a_wait(call)

    def _of_a_sleep(self, call: ast.Call) -> Iterator[Found]:
        duration = _first(call, "delay")
        if duration is None or (isinstance(duration, ast.Constant) and duration.value == 0):
            return  # a turn of the event loop
        if self._paced(call):
            yield self._judged(call, "sleep", duration, "")
        elif self._in_the_body_of_a_test(call):  # and never is no excuse there
            yield self._judged(call, "sleep", duration, NO_PACE)
        else:
            yield self._unless_never(call, "sleep", duration, NO_PACE)

    def _of_a_signal(self, call: ast.Call) -> Iterator[Found]:
        """A signal that comes between the look and the sleep is handled, and the sleep goes on."""
        function = self._function(call)
        for one in ast.walk(function):
            if (
                isinstance(one, ast.Call)
                and named(one) in {"sleep", "pause"}
                and self._function(one) is function
            ):
                wrong = "a signal waited for with a function and a sleep: block it, and sigwait"
                yield Found(call.lineno, "signal", short(ast.unparse(call)), wrong)
                return

    def _is_written_here(self, handler: ast.expr) -> bool:
        """A function of the module: ``SIG_IGN`` and Python's own wait for nothing."""
        return isinstance(handler, ast.Lambda) or (
            isinstance(handler, ast.Name)
            and any(
                isinstance(one, ast.FunctionDef | ast.AsyncFunctionDef) and one.name == handler.id
                for one in ast.walk(self.tree)
            )
        )

    def _of_a_wait(self, call: ast.Call) -> Iterator[Found]:
        """A ``.wait`` or a ``.join`` with a short ceiling, whose end is looked at by nobody."""
        ceiling = _given(call, "timeout")
        if ceiling is None and len(call.args) == 1 and not _is_of_asyncio(call):
            ceiling = call.args[0]
        seconds = self.seconds(self._without_its_reason(ceiling))
        if seconds is not None and seconds < SHORT:
            looked_at = self._is_asserted(call) or self._paced(call)
            wrong = "" if looked_at else "a short wait whose end nobody asserts"
            yield self._judged(call, "wait", ceiling, wrong)

    def _is_asserted(self, call: ast.Call) -> bool:
        """Whether the test says how the wait ended: around the call, or later, of the thing that
        was waited for."""
        for one in self._around(call):
            if isinstance(one, ast.Assert) or (isinstance(one, ast.If) and _fails(one.body)):
                return True
            if not isinstance(one, ast.Await | ast.UnaryOp | ast.BoolOp):
                break
        waited_for = call.args[:1]
        if isinstance(call.func, ast.Attribute):
            waited_for = [*waited_for, call.func.value]
        things = {
            one.id for part in waited_for for one in ast.walk(part) if isinstance(one, ast.Name)
        }
        return any(
            isinstance(one, ast.Assert) and one.lineno > call.lineno and _asks_the_end(one, things)
            for one in ast.walk(self._function(call))
        )

    # --- a stopwatch ------------------------------------------------------------------------

    def _of_a_stopwatch(self, statement: ast.Assert) -> Iterator[Found]:
        """What a clock said, asserted to be under a limit: «it took less than»."""
        compared = [
            one
            for one in ast.walk(statement.test)
            if isinstance(one, ast.Compare) and len(one.ops) == 1
        ]
        if not compared:
            return
        clocks = self._clocks(self._function(statement))
        for one in compared:
            left, operator, right = one.left, one.ops[0], one.comparators[0]
            if self._reads_a_clock(left, clocks) == self._reads_a_clock(right, clocks):
                continue
            if self._reads_a_clock(left, clocks):
                limit, under = right, isinstance(operator, ast.Lt | ast.LtE)
            else:
                limit, under = left, isinstance(operator, ast.Gt | ast.GtE)
            if under:
                seconds = self.seconds(self._without_its_reason(limit))
                has_margin = seconds is not None and seconds >= SHORT
                wrong = "" if has_margin else "a stopwatch under a short limit"
                yield self._judged(statement, "stopwatch", limit, wrong)

    # --- a program, a command or a page, written in a text -----------------------------------

    def _of_an_argv(self, node: ast.List | ast.Tuple) -> Iterator[Found]:
        """``["/bin/sleep", "0.3"]``, or the program and the list of its arguments."""
        match node.elts:
            case [ast.Constant(value=str() as program), *rest] if program.endswith("sleep"):
                if program.split("/")[-1] != "sleep":
                    return
                duration = rest[0] if rest else None
                if isinstance(duration, ast.List | ast.Tuple) and duration.elts:
                    duration = duration.elts[0]
                yield self._unless_never(node, "program", duration, LITTLE)

    def _of_a_text(self, node: ast.Constant | ast.JoinedStr) -> Iterator[Found]:
        if isinstance(self._above.get(node), ast.JoinedStr | ast.Expr):
            return  # a piece of a text, or a docstring
        text = self._written(node)
        if text is None:
            return
        if isinstance(node, ast.JoinedStr) and not _is_a_program(text):
            for hole in node.values:
                if isinstance(hole, ast.FormattedValue) and self._said(hole.value) is not None:
                    yield self._judged(node, "text", hole.value, "said in its hole")
        if "sleep(" in text and ("import" in text or _is_a_program(text)):
            yield from self._of_a_program(node, text)
        elif (timer := IN_A_PAGE.search(text)) and ("<" in text or "=>" in text):
            for after in re.findall(r",\s*([0-9.]+)\s*\)", timer[1]):  # in thousandths
                little = 0 < float(after) / 1000 < NEVER
                wrong = "a page with a timer" if little else ""
                yield Found(node.lineno, "page", short(timer[0], 60), wrong)
        elif text.startswith("#!") or ";" in text:
            yield from self._of_a_shell(node, text)

    def _written(self, node: ast.Constant | ast.JoinedStr) -> str | None:
        """The text, with what is known of its holes: a number, a reason, or a name that stands
        for something."""
        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else None
        pieces = []
        for piece in node.values:
            if isinstance(piece, ast.FormattedValue):
                said, number = self._said(piece.value), self.seconds(piece.value)
                known = "x_" if number is None else f"{number:g}"
                pieces.append(known if said is None else ast.unparse(said))
            elif isinstance(piece, ast.Constant):
                pieces.append(str(piece.value))
        return "".join(pieces)

    def _of_a_program(self, node: ast.expr, text: str) -> Iterator[Found]:
        try:
            inside = Module(textwrap.dedent(text))
        except SyntaxError:  # Python inside a command: only its numbers can be read
            for written in re.findall(r"\bsleep\(([^()]*)\)", text):
                seconds = _number(written)
                wrong = "" if seconds is not None and seconds >= NEVER else LITTLE
                yield Found(node.lineno, "program", short(text, 60), wrong)
            return
        for one in inside.found():
            if one.kind in {"sleep", "signal"}:
                yield Found(node.lineno, "program", one.text, one.wrong)

    def _of_a_shell(self, node: ast.expr, text: str) -> Iterator[Found]:
        for one in IN_A_SHELL.finditer(text):
            since_the_last_loop = text[text.rfind("done", 0, one.start()) + 1 : one.start() + 1]
            paced = A_LOOP_OF_THE_SHELL.search(f"{since_the_last_loop} ") is not None
            wrong = "" if paced or float(one[1]) >= NEVER else LITTLE
            yield Found(node.lineno, "shell", short(text, 60), wrong)


def _worked_out(one: float, operation: ast.operator, other: float) -> float | None:
    match operation:
        case ast.Add():
            return one + other
        case ast.Sub():
            return one - other
        case ast.Mult():
            return one * other
        case ast.Div() if other:
            return one / other
    return None


def _number(text: str) -> float | None:
    return float(text) if re.fullmatch(r"[0-9]+(?:\.[0-9]*)?|\.[0-9]+", text) else None


def _given(call: ast.Call, *names: str) -> ast.expr | None:
    return next((one.value for one in call.keywords if one.arg in names), None)


def _first(call: ast.Call, *names: str) -> ast.expr | None:
    """The first argument, or the one given by one of its ``names``."""
    return call.args[0] if call.args else _given(call, *names)


def _is_of_asyncio(call: ast.Call) -> bool:
    """``asyncio.wait(tasks)``: what it is given first is not a time."""
    return isinstance(call.func, ast.Attribute) and named(call.func.value) == "asyncio"


def _is_a_reason(said: ast.Call) -> bool:
    match said.args:
        case [_, ast.Constant(value=str() as why)]:
            return len(why.split()) >= WORDS
    return False


def _leaves(body: list[ast.stmt]) -> bool:
    return any(isinstance(one, ast.Return | ast.Break) for one in body)


def _fails(body: list[ast.stmt]) -> bool:
    return any(
        isinstance(one, ast.Raise | ast.Assert)
        or (isinstance(one, ast.Expr) and named(one.value) == "fail")
        for one in body
    )


def _asks_the_end(statement: ast.Assert, things: set[str]) -> bool:
    """Whether it asserts that one of ``things`` is done, or set, or alive."""
    return any(
        isinstance(one, ast.Attribute)
        and one.attr in ENDS
        and isinstance(one.value, ast.Name)
        and one.value.id in things
        for one in ast.walk(statement)
    )


def _counts_with(loop: ast.For) -> ast.expr | None:
    """The name a ``for`` counts with: over numbers, or the first of ``enumerate``. The name of a
    ``for`` over things is a thing: a line a program writes is no count."""
    over, target = loop.iter, loop.target
    if isinstance(over, ast.Tuple | ast.List):
        return target
    if isinstance(over, ast.Call) and named(over) == "enumerate":
        return target.elts[0] if isinstance(target, ast.Tuple) else None
    counting = isinstance(over, ast.Call) and named(over) in {"range", "count"}
    return target if counting else None


def _is_a_program(text: str) -> bool:
    """Whether ``text`` is a program that sleeps, and not a line of one that somebody quotes."""
    try:
        return "sleep(" in text and len(ast.parse(textwrap.dedent(text)).body) > 1
    except SyntaxError:
        return False


def every(root: Path) -> list[tuple[str, Found]]:
    """What the modules under ``root`` let pass, each with the path of its own.

    A name that a module imports from another of them is worth what it is worth there; one written
    after a dot, whose module is not known, is worth what the others give it, if they all agree."""
    modules = {
        path: Module(path.read_text(encoding="utf-8")) for path in sorted(root.rglob("*.py"))
    }
    given: dict[str, set[float]] = {}
    for module in modules.values():
        for name, number in module.numbers.items():
            given.setdefault(name, set()).add(number)
    agreed = {name: min(numbers) for name, numbers in given.items() if len(numbers) == 1}
    of_its_own = {
        ".".join((root.name, *path.relative_to(root).with_suffix("").parts)): dict(module.numbers)
        for path, module in modules.items()
    }
    for module in modules.values():
        module.numbers = agreed | _imported(module.tree, of_its_own) | module.numbers
    return [
        (path.relative_to(root).as_posix(), found)
        for path, module in modules.items()
        for found in module.found()
    ]


def _imported(tree: ast.Module, numbers: Mapping[str, Mapping[str, float]]) -> dict[str, float]:
    """The numbers ``tree`` takes from the other modules, by the names it gives them."""
    taken: dict[str, float] = {}
    for one in tree.body:
        if isinstance(one, ast.ImportFrom):
            there = numbers.get(one.module or "", {})
            taken |= {
                name.asname or name.name: there[name.name]
                for name in one.names
                if name.name in there
            }
    return taken
