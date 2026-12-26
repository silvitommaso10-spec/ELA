"""Words of a session's, of a file's or of a program's, as one can show them (M14.7, ADR 0084 §4).

A character that is not seen is how a text says one thing to who reads it and another to who runs
it, and an escape is how it moves the cursor of a terminal: each is written out by its number.
"""

from __future__ import annotations

from typing import Final

__all__ = ["is_seen", "visible"]

LINE_MOST: Final = 2_000
"""How much of one line is shown: a file of one line is a program that wrote it."""
_BLANK: Final = frozenset(
    map(
        chr,
        (
            *(0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0),
            *range(0x180B, 0x1810),
            *range(0xFE00, 0xFE10),
            *range(0xE0100, 0xE01F0),
        ),
    )
)
"""What Unicode calls a letter, a mark or a symbol, and nobody sees: a whole text can be hidden in
variation selectors, and the Hangul filler is a name JavaScript takes."""


def is_seen(one: str) -> bool:
    return one.isprintable() and one not in _BLANK


def visible(text: str | bytes, *, most: int | None = LINE_MOST) -> str:
    """``text`` with every character that is not seen written as its number, but for the end of a
    line and a tab; and each line cut where it is longer than ``most``, with how much was left
    out."""
    if isinstance(text, bytes):
        text = text.decode(errors="backslashreplace")
    return "\n".join(_cut("".join(_shown(one) for one in line), most) for line in text.split("\n"))


def _shown(one: str) -> str:
    return one if is_seen(one) or one == "\t" else f"<U+{ord(one):04X}>"


def _cut(line: str, most: int | None) -> str:
    if most is None or len(line) <= most:
        return line
    return f"{line[:most]} [… {len(line) - most} characters left out]"
