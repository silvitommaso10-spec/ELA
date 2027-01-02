"""What ELA keeps beside the files, in ``.stato.json`` (M15.4 §1, ADR 0087 §1, §3, ADR 0088 §8).

Ids, dates, numbers and prints: **no phrase**. A print answers one question — is this the phrase of
before? — and only to who has the key of that memory, which is a memory's own and leaves the disk
with it when it is forgotten. The names of the files are here, as the person gave them.
"""

from __future__ import annotations

import hmac
import json
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from hashlib import sha256
from string import ascii_lowercase, digits
from typing import Any, Final

from ela.memory.model import Told, Use
from ela.memory.written import told_line, use_line
from ela.ports import IdGenerator

__all__ = [
    "FORMAT",
    "MEMORY_ID",
    "STATE",
    "TOPIC_ID",
    "Known",
    "Missing",
    "State",
    "StateTooNew",
    "StateUnreadable",
    "Topic",
    "new_id",
    "print_of",
    "print_of_told",
    "print_of_use",
    "seal_of",
]

STATE: Final = ".stato.json"
FORMAT: Final = 2
"""What the state says of itself. One that says nothing is of the first block of M15.4, the 1."""
MEMORY_ID: Final = 8
TOPIC_ID: Final = 4
_PRINT: Final = 16
_SIGNS: Final = digits + ascii_lowercase


class StateUnreadable(Exception):
    """``.stato.json`` is not one ELA wrote: whose the folder is, nobody can say."""


class StateTooNew(StateUnreadable):
    """A later ELA wrote it: what it has that this one does not know, this one would throw away."""


def seal_of(data: bytes) -> str:
    """What tells that a file is not as ELA left it."""
    return sha256(data).hexdigest()


def print_of(key: str, phrase: str) -> str:
    """The print of a phrase under the key of its memory: spaces and accents written in another way
    are the same phrase."""
    same = " ".join(unicodedata.normalize("NFC", phrase).split())
    return hmac.new(key.encode(), same.encode(errors="surrogatepass"), sha256).hexdigest()[:_PRINT]


def print_of_told(key: str, told: Told) -> str:
    return print_of(key, told_line(told))


def print_of_use(key: str, use: Use) -> str:
    return print_of(key, use_line(use))


def new_id(ids: IdGenerator, taken: Callable[[str], bool], length: int) -> str:
    """An id nobody has and nobody had: letters and digits, at least one of each, so that no word is
    one."""
    while True:
        number = int.from_bytes(sha256(ids.new_uuid().bytes).digest())
        signs = []
        for _ in range(length):
            number, sign = divmod(number, len(_SIGNS))
            signs.append(_SIGNS[sign])
        made = "".join(signs)
        if not made.isdigit() and not made.isalpha() and not taken(made):
            return made


@dataclass(frozen=True, slots=True)
class Topic:
    """A file: its name, the version ELA gave it last, and the seal of its bytes then."""

    file: str
    version: int
    seal: str
    role: str | None = None
    """Which of ELA's own topics it is, by the name its file was born with: a memory about tastes
    goes in the file that was ``gusti.md``, whatever the person calls it. ``None`` for theirs."""


@dataclass(frozen=True, slots=True)
class Known:
    """A memory ELA knows of, without its words."""

    topic: str
    since: int
    """The version of its file from which an editor has it before its eyes: a save of an older one
    that lacks it did not take it away."""
    key: str
    phrase: str
    told: str
    """The prints of its phrase and of its second line."""
    born: date
    before: tuple[str, ...] = ()
    """The prints of the phrases it had before."""
    under: tuple[str, ...] = ()
    """The prints of every line it has or had under its phrase."""
    by_file: bool = False
    read: bool = False
    lost: str | None = None
    """The print of an old phrase that came back over the correction while ELA did not have the
    correction any more: it is not used until somebody says which one is right."""
    left: Mapping[str, int] = field(default_factory=dict)
    """The topics it was moved out of, and the version from which each is without it: an editor of
    before has a block nobody has put there now."""
    source: str | None = None
    """The id of what was said it was learned from: of nobody, for one the person wrote."""
    unquoted: bool = False
    """Whether a «dimentica» of another took its quote away. **It stays**: an editor left open, a
    block that is put back or a line that is put right months later would bring it again."""
    shares: tuple[str, ...] = ()
    """The ids of the ones that had its quote inside theirs, or theirs in it, when it was learned:
    where ELA has the words of one of them no more, this is what tells."""

    def had(self, phrase: str) -> bool:
        """Whether ``phrase`` is its last one, or one of before."""
        return print_of(self.key, phrase) in (self.phrase, *self.before)


@dataclass(frozen=True, slots=True)
class Missing:
    """A memory whose block is nowhere: since when, and whether to ask."""

    since: datetime
    asks: bool


@dataclass(frozen=True, slots=True)
class State:
    """Everything of ``.stato.json``."""

    ela: str
    forgotten: frozenset[str] = frozenset()
    """Never thinned out: an id in here is what keeps a block from coming back."""
    known: Mapping[str, Known] = field(default_factory=dict)
    topics: Mapping[str, Topic] = field(default_factory=dict)
    missing: Mapping[str, Missing] = field(default_factory=dict)
    kept_out: int = 0
    """How many memories ELA would have learned had the form of a secret. A number, and no word."""

    @property
    def data(self) -> bytes:
        written = {
            "format": FORMAT,
            "ela": self.ela,
            "forgotten": sorted(self.forgotten),
            "known": {
                one: {
                    "topic": known.topic,
                    "since": known.since,
                    "key": known.key,
                    "phrase": known.phrase,
                    "told": known.told,
                    "born": known.born.isoformat(),
                    "before": known.before,
                    "under": known.under,
                    "by_file": known.by_file,
                    "read": known.read,
                    "lost": known.lost,
                    "left": dict(sorted(known.left.items())),
                    "source": known.source,
                    "unquoted": known.unquoted,
                    "shares": known.shares,
                }
                for one, known in sorted(self.known.items())
            },
            "topics": {
                one: {
                    "file": topic.file,
                    "version": topic.version,
                    "seal": topic.seal,
                    "role": topic.role,
                }
                for one, topic in sorted(self.topics.items())
            },
            "missing": {
                one: {"since": missing.since.isoformat(), "asks": missing.asks}
                for one, missing in sorted(self.missing.items())
            },
            "kept_out": self.kept_out,
        }
        return (json.dumps(written, ensure_ascii=False, indent=1) + "\n").encode()

    @classmethod
    def of(cls, data: bytes) -> State:
        """What ELA wrote, and nothing that only looks like it."""
        try:
            read = _Fields(json.loads(data))
            written = read.number("format") if "format" in read else 1
            if written > FORMAT:
                raise StateTooNew
            return cls(
                ela=read.text("ela"),
                forgotten=frozenset(read.texts("forgotten")),
                known={one: _known(known, written) for one, known in read.fields("known")},
                topics={one: _topic(topic, written) for one, topic in read.fields("topics")},
                missing={
                    one: Missing(
                        datetime.fromisoformat(missing.text("since")), missing.flag("asks")
                    )
                    for one, missing in read.fields("missing")
                },
                kept_out=read.number("kept_out") if written > 1 else 0,
            )
        except (ValueError, KeyError, TypeError, RecursionError) as wrong:
            raise StateUnreadable from wrong


def _topic(read: _Fields, written: int) -> Topic:
    return Topic(
        file=read.text("file"),
        version=read.number("version"),
        seal=read.text("seal"),
        role=read.text_or_none("role") if written > 1 else None,
    )


def _known(read: _Fields, written: int) -> Known:
    return Known(
        topic=read.text("topic"),
        since=read.number("since"),
        key=read.text("key"),
        phrase=read.text("phrase"),
        told=read.text("told"),
        born=date.fromisoformat(read.text("born")),
        before=read.texts("before"),
        under=read.texts("under"),
        by_file=read.flag("by_file"),
        read=read.flag("read"),
        lost=read.text_or_none("lost"),
        left={one: _is(int, version) for one, version in _is(dict, read["left"]).items()},
        source=read.text_or_none("source") if written > 1 else None,
        unquoted=written > 1 and read.flag("unquoted"),
        shares=read.texts("shares") if written > 1 else (),
    )


class _Fields(dict[str, Any]):
    """An object of the JSON, whose every field is what it says or a :class:`TypeError`."""

    def __init__(self, value: object) -> None:
        super().__init__(_is(dict, value))

    def text(self, name: str) -> str:
        return _is(str, self[name])

    def text_or_none(self, name: str) -> str | None:
        return None if self[name] is None else self.text(name)

    def number(self, name: str) -> int:
        return _is(int, self[name])

    def flag(self, name: str) -> bool:
        return _is(bool, self[name])

    def texts(self, name: str) -> tuple[str, ...]:
        found: Iterable[object] = _is(list, self[name])
        return tuple(_is(str, one) for one in found)

    def fields(self, name: str) -> list[tuple[str, _Fields]]:
        return [(one, _Fields(value)) for one, value in _is(dict, self[name]).items()]


def _is[T](kind: type[T], value: object) -> T:
    if type(value) is not kind:
        raise TypeError(kind.__name__)
    return value
