"""Words of a session's, of a file's or of a program's, as one can show them (M14.7, ADR 0084 §4).

A character that is not seen is how a text says one thing to who reads it and another to who runs
it, and an escape is how it moves the cursor of a terminal: each is written out by its number.
"""

from __future__ import annotations

from typing import Final

__all__ = ["visible"]

LINE_MOST: Final = 2_000
"""How much of one line is shown: a file of one line is a program that wrote it."""


def visible(text: str | bytes) -> str:
    """``text`` with every character that is not seen written as its number, but for the end of a
    line and a tab; and each line cut where it is too long, with how much was left out."""
    if isinstance(text, bytes):
        text = text.decode(errors="backslashreplace")
    return "\n".join(_cut("".join(_shown(one) for one in line)) for line in text.split("\n"))


def _shown(one: str) -> str:
    return one if one.isprintable() or one == "\t" else f"<U+{ord(one):04X}>"


def _cut(line: str) -> str:
    left = len(line) - LINE_MOST
    return line if left <= 0 else f"{line[:LINE_MOST]} [… {left} characters left out]"
