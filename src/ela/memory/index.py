"""Finding a memory by its words (M15.4 §7, ADR 0087 §7).

An index in the memory of the process and nowhere else: it is made again from the files at every
start, follows them, and is one place less from which something has to be forgotten. BM25 over the
beginnings of the words, which is all the grammar it knows.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Final

from ela.memory.model import Memory

__all__ = ["Index", "terms"]

_WORD: Final = re.compile(r"[a-z0-9]+")
_SAY_NOTHING: Final = frozenset(
    _WORD.findall(
        "il lo la i gli le un uno una di a da in con su per tra fra e o ma che chi cui non si mi"
        " ti ci vi ne ha ho hai sono sei era del dello della dei degli delle al allo alla ai agli"
        " alle dal dalla nel nella sul sulla come quando dove quale quali cosa mio mia miei mie"
        " suo sua suoi sue questo questa quello quella devo posso the of"
    )
)
_ROOT: Final = 6
"""Measured on twenty memories among ten thousand: with 7 letters «concentro» does not find
«concentrazione»."""
_FREQUENT, _LONG = 1.2, 0.75


def _folded(text: str) -> str:
    """Without capitals and without accents."""
    apart = unicodedata.normalize("NFKD", text.casefold())
    return "".join(one for one in apart if not unicodedata.combining(one))


def _root(word: str) -> str:
    """The poorest root there is: how the word begins."""
    return word if len(word) <= 4 else word[: max(4, len(word) - 3)][:_ROOT]


def terms(text: str) -> tuple[str, ...]:
    """The roots of the words of ``text`` that say something, in order."""
    return tuple(
        _root(one)
        for one in _WORD.findall(_folded(text))
        if one not in _SAY_NOTHING and len(one) > 1
    )


@dataclass(slots=True)
class Index:
    """Which memories have which roots, and how many times."""

    held: dict[str, Memory] = field(default_factory=dict)
    _roots: dict[str, Counter[str]] = field(default_factory=dict)
    _where: defaultdict[str, set[str]] = field(default_factory=lambda: defaultdict(set))

    def follow(self, memories: dict[str, Memory]) -> None:
        """Hold these memories and no other: only what changed is counted again."""
        for gone in [one for one in self.held if memories.get(one) != self.held[one]]:
            for root in self._roots.pop(gone):
                self._where[root].discard(gone)
                if not self._where[root]:
                    del self._where[root]
            del self.held[gone]
        for identifier, memory in memories.items():
            if identifier not in self.held:
                counted = Counter(terms(" ".join((memory.phrase, *memory.words))))
                self.held[identifier] = memory
                self._roots[identifier] = counted
                for root in counted:
                    self._where[root].add(identifier)

    def find(self, words: str) -> tuple[Memory, ...]:
        """The memories that have at least one of the words, the ones that say most first: every
        one, and who shows them says how many it leaves out."""
        scores: defaultdict[str, float] = defaultdict(float)
        total = len(self.held)
        mean = sum(map(Counter.total, self._roots.values())) / max(total, 1)
        for root in dict.fromkeys(terms(words)):
            having = self._where.get(root)
            if not having:
                continue
            rare = math.log(1 + (total - len(having) + 0.5) / (len(having) + 0.5))
            for identifier in having:
                counted = self._roots[identifier]
                long = 1 - _LONG + _LONG * counted.total() / mean
                many = counted[root]
                scores[identifier] += rare * many * (_FREQUENT + 1) / (many + _FREQUENT * long)
        ranked = sorted(scores, key=lambda one: (-scores[one], one))
        return tuple(self.held[one] for one in ranked)
