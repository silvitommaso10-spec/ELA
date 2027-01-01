"""**A schema is checked against its metaschema once for its content**, in a process of the suite
(M9.10, repair 1).

``check_capability`` asks ``Draft202012Validator.check_schema`` whether the ``input_schema`` of a
capability is a schema at all, every time a catalogue is built, and the suite builds thousands of
them: the same few schemas, checked tens of thousands of times. The product builds one catalogue
when it starts, and has nothing to save: so the memory is **here, in the tests, and not in**
``src/``.

**What is kept is the yes, and only the yes.** Every content goes through the real validator the
first time it is met in a process; a content the validator refused is not kept, and goes through it
again every time: the class of the refusal, its message, its path and its cause are the
validator's own. ``check_capability`` runs whole, with everything it asks after the schema.

**By content, never by name**: the key is the ``repr`` of the schema, and it is taken only of
JSON's own types (:func:`plain`), where it tells every value from every other — ``1`` from
``True``, ``1`` from ``1.0``, ``None`` from ``"None"``. Anything else — a subclass, a mapping that
is not a ``dict``, another draft, an argument more — goes to the real validator, as if this file
were not there. Nothing is written on the disk, and no process hears of what another accepted.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from jsonschema import Draft202012Validator

REAL: Final[Callable[..., None]] = Draft202012Validator.__dict__["check_schema"].__func__
"""``check_schema`` as ``jsonschema`` wrote it, taken before :func:`install` replaces it."""

accepted: set[str] = set()
"""The contents the real validator has said yes to in this process."""


def plain(value: Any) -> bool:
    """Whether ``repr`` tells ``value`` from every other: JSON's own types, and nothing else."""
    kind = type(value)
    if kind is dict:
        return all(type(key) is str and plain(item) for key, item in value.items())
    if kind is list:
        return all(plain(item) for item in value)
    return value is None or kind in (str, int, bool, float)


def once(cls: Any, schema: Any, *rest: Any, **named: Any) -> None:
    """``check_schema``, but for a content the real one has already accepted in this process."""
    if cls is not Draft202012Validator or rest or named or not plain(schema):
        return REAL(cls, schema, *rest, **named)
    content = repr(schema)
    if content not in accepted:
        REAL(cls, schema)  # a refusal leaves from here, and nothing is kept of it
        accepted.add(content)
    return None


def install() -> None:
    """Put :func:`once` where ``check_capability`` finds ``check_schema``: ``tests/conftest.py``
    calls it, once per process."""
    Draft202012Validator.check_schema = classmethod(once)  # type: ignore[assignment,method-assign]
