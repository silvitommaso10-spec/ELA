"""What has the form of a secret, and does not go in the memory (M15.4 §2, ADR 0087 §6).

Three things have one: the number of a card, whose last digit answers for the others; the keys whose
maker gave them a shape — the ones ELA looks for in a commit already, **handed to this rule and not
copied into it** —; and what follows, or comes just before, a word that announces it. The rest does
not, and passes: "his password is the name of his dog" is stopped by nobody who only looks at forms.
The two sets of sentences in ``tests/memory/`` say how many true ones pass and how many secrets are
stopped, and the counts may not get worse.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from typing import Final

__all__ = ["form_of_a_secret"]

_STRONG: Final = (
    r"(?:password|passwd|passphrase|passcode|psw|pwd|parola d['’ ]?ordine|parola chiave)"
)
"""A word that is said of nothing else: after it, a mixed word is enough."""
_COMMON: Final = r"(?:pin|puk|cvv2?|cvc2?|otp|codice|codici|combinazione|code)"
"""A word that is said of many things: after it, only digits, and enough of them."""
_ANNOUNCES: Final = re.compile(rf"\b({_STRONG}|{_COMMON})\b", re.IGNORECASE)
_ONLY_STRONG: Final = re.compile(_STRONG, re.IGNORECASE)
_NOT_ONE: Final = re.compile(
    r"\bcodic[ei]\s+(?:postal[ei]|civil[ei]|penal[ei]|(?:della|dell['’])\s*strada|sorgente"
    r"|a barre|colore|sconto|articolo)\b",
    re.IGNORECASE,
)
_UNIT: Final = re.compile(
    r"\s*(?:caratteri|cifre|giorni|righe|euro|minuti|ore|ora|anni|volte|lettere|€|%|mesi|numeri)\b",
    re.IGNORECASE,
)
"""After a number, what says that it counts something."""
_IS: Final = r"(?:\s*[:=]\s*|\s+(?:è|e'|é|is|era|sarebbe)\s+)"
_GROUP: Final = r"(?=[A-Za-z#*]*\d)[A-Za-z0-9#*]+(?:[ -]\d+)*[#*]?"
_RIGHT_AFTER: Final = re.compile(rf"\s+({_GROUP})")
_AFTER_IS: Final = re.compile(rf"(?:\s+[^\s:=]+){{0,5}}?{_IS}[«\"“']?({_GROUP})", re.IGNORECASE)
_IN_QUOTES: Final = re.compile(
    rf"(?:\s+[^\s:=]+){{0,5}}?{_IS}[«\"“'‘]\s*\S+?\s*[»\"”'’]", re.IGNORECASE
)
_JUST_BEFORE: Final = re.compile(
    r"(\S+)\s+(?:è|e'|é|is)\s+(?:il|la|lo|l['’]|the|my|mia|mio|nostr[ao])?\s*(?:\w+\s+){0,2}$",
    re.IGNORECASE,
)
_SENTENCES: Final = re.compile(r"(?<=[.!?;])\s+|\n(?=\S+\s+\S+\s)")
_NUMBERS: Final = re.compile(r"(?<!\d)\d+(?:[ -]\d+)*(?!\d)")
_YEAR: Final = re.compile(r"(?:19|20)\d\d")
_SYMBOL: Final = re.compile(r"[^\w\s'’.,;:()\-/«»\"“”]|_")
_NEAR: Final = 8
"""How many words after a strong one are looked at."""


def form_of_a_secret(text: str, has_a_key: Callable[[bytes], bool]) -> str | None:
    """What ``text`` has the form of, in words that repeat none of it; ``None`` when of nothing."""
    if any(map(_is_a_card, _numbers(text))):
        return "il numero di una carta"
    if has_a_key(text.encode(errors="surrogatepass")):
        return "una chiave"
    for sentence in _SENTENCES.split(_NOT_ONE.sub(" ", text)):
        for word in _ANNOUNCES.finditer(sentence):
            if _announced(sentence, word):
                return "una password o un codice"
    return None


def _numbers(text: str) -> Iterator[str]:
    """Every run of whole groups of digits: the date that follows a card is not a part of it."""
    for match in _NUMBERS.finditer(text):
        groups = re.findall(r"\d+", match.group())
        for start in range(len(groups)):
            for end in range(start + 1, len(groups) + 1):
                yield "".join(groups[start:end])


def _is_a_card(digits: str) -> bool:
    """13 to 19 digits of which the last answers for the others (Luhn)."""
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for at, digit in enumerate(map(int, reversed(digits))):
        twice = digit * 2 if at % 2 else digit
        total += twice - 9 if twice > 9 else twice
    return total % 10 == 0


def _announced(sentence: str, word: re.Match[str]) -> bool:
    strong = _ONLY_STRONG.fullmatch(word.group(1)) is not None
    rest = sentence[word.end() :]
    for value in (_RIGHT_AFTER.match(rest), _AFTER_IS.match(rest)):
        if value and _is_a_code(value.group(1), rest[value.end() :]):
            return True
    if strong and (any(map(_is_mixed, rest.split()[:_NEAR])) or _IN_QUOTES.match(rest)):
        return True
    before = _JUST_BEFORE.search(sentence[: word.start()])
    if before is None:
        return False
    said = before.group(1)
    return _is_a_code(re.sub(r"[^\w#*-]", "", said), "") or (strong and _is_mixed(said))


def _is_a_code(text: str, after: str) -> bool:
    """Three digits or more, and not a year or a count of something."""
    bare = re.sub(r"[ -]", "", text)
    return (
        3 <= len(bare) <= 12
        and sum(one.isdigit() for one in bare) >= 3
        and _UNIT.match(after) is None
        and _YEAR.fullmatch(bare) is None
    )


def _is_mixed(word: str) -> bool:
    """Letters with digits, or with a symbol: what nobody writes but for a password."""
    bare = word.strip("«»\"“”'‘’.,;:()")
    if len(bare) < 6 or bare.lower().startswith(("http", "www.")):
        return False
    digits, letters = any(map(str.isdigit, bare)), any(map(str.isalpha, bare))
    symbol = _SYMBOL.search(bare[:-1]) is not None or (bare[-1] in "!?#$%&*@" and digits)
    return (digits and letters) or (symbol and (digits or letters))
