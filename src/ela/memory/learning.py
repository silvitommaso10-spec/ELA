"""What is asked of a model that learns, and what of its answer becomes a memory (M15.4, ADR 0088
§4, §5, §10).

**The words of the instructions are the ones that were measured, and they are only here**:
``scripts/misura_m15_4.py`` takes them from this module, and a print of every request it made holds
them. One word changed, and the measure is not worth anything any more.

A model proposes and this module decides. Its answer is one JSON object with the fields it was asked
for, and nothing else; then each memory falls or not, alone. **A quote that is not in what the
person wrote, sign by sign, makes a memory fall**: it is what tells what they said from what a model
says they said. Who falls says why with a code, and never with a word.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any, Final

from ela.memory.forms import form_of_a_secret
from ela.memory.hand import FIXED, ROLES, Stopped, page_of
from ela.memory.index import terms
from ela.memory.model import Lasts, Memory, Source, Sure, Told, Use
from ela.memory.written import MOST_WORDS, PHRASE_MOST, block, is_a_phrase

__all__ = [
    "DELICATE",
    "ENTRIES",
    "LASTS",
    "LEARN_TOKENS",
    "NO_SECRET",
    "ONE_OBJECT",
    "OTHER",
    "OVER_NOW",
    "OVER_TOKENS",
    "PHRASE",
    "SAID",
    "SAID_FIELDS",
    "TOPICS_SAID",
    "WORDS",
    "WORDS_SAID",
    "Answer",
    "Fell",
    "Learned",
    "all_of",
    "answer_of",
    "is_a_time",
    "learned",
    "over_text",
    "read_answer",
    "read_over",
    "said_text",
]

LEARN_TOKENS: Final = 2048
OVER_TOKENS: Final = 768
"""The output each call may have, thinking and all."""
CUT: Final = "max_tokens"
"""How a provider says that an answer was cut."""

# What is asked ------------------------------------------------------------------------------------

OTHER: Final = "altro"
"""None of the seven topics a memory is born with."""
TOPICS_SAID: Final = (*FIXED.values(), OTHER)
_FILES: Final = {**{name: file for file, name in FIXED.items()}, OTHER: [*ROLES][-1]}
"""The file of each topic, by the name a model knows it by."""
ENTRIES: Final[Mapping[str, tuple[str, ...]]] = {
    "Chi sei": (
        "come chiamarti",
        "dove vivi",
        "che lingue parli",
        "con chi vivi",
        "che cosa è bene che ELA sappia della tua salute",
    ),
    "Le giornate": (
        "quando ti alzi e quando stacchi",
        "i giorni diversi",
        "quando non disturbarti",
        "gli impegni fissi",
    ),
    "Lavoro e studio": ("che cosa fai", "con chi", "con quali strumenti", "che cosa ti pesa"),
    "Obiettivi": (
        "quest'anno",
        "più in là",
        "che cosa ti ha fermato finora",
        "come vanno i soldi rispetto a questi",
    ),
    "Persone importanti": ("chi sono", "che cosa sono per te", "le date", "come parlarne"),
    "Gusti e ciò che non sopporti": (
        "cibo",
        "tempo libero",
        "come ti piacciono le cose",
        "che cosa non vuoi mai",
    ),
    "Come deve comportarsi ELA": (
        "tono e lunghezza",
        "quanta iniziativa",
        "quando può andare contro",
        "che cosa non deve fare mai",
    ),
}
"""What ELA wants to know of a person, topic by topic (M15.4 §6): a memory that answers one of them
says which."""

ONE_OBJECT: Final = "Answer with one JSON object and nothing else, no code fence:\n"
PHRASE: Final = (
    "- phrase: one fact in one sentence of at most 240 characters, in the language of the text, "
    "clear by itself months from now: dates, never «tomorrow».\n"
)
LASTS: Final = (
    f'- lasts: "{Lasts.FOREVER.value}", "{Lasts.UNTIL_IT_CHANGES.value}", or its last day, like '
    '"2027-03-04".\n'
)
DELICATE: Final = (
    "- delicate: true for health, money, other people, beliefs, where the person lives and when "
    "they are away. In doubt, true.\n"
)
WORDS: Final = (
    "- words: up to eight words to find it by later: what somebody would type who asks about it "
    "without knowing the phrase. What it is about, what it is for, synonyms; never words that are "
    "already in the phrase.\n"
)
WORDS_SAID: Final = WORDS.replace(
    "to find it by later:", "to find it by later, in the language of the phrase:"
)
NO_SECRET: Final = (
    "- Never write a secret in any field, whole or in part: a password, PIN, code, key, "
    "combination or card number. You may write that there is one or that it changed{quote}.\n"
)
"""The pieces that other instructions of the measure have too."""

SAID: Final = (
    "You keep the memory of ELA, a personal assistant. You are given what the person it works for "
    "has just written to it. Write what is worth knowing about them in months: who they are, "
    "their days, work and goals, the people around them, what they like or cannot stand, how ELA "
    "should behave. Often there is nothing: a greeting, thanks, a question or a passing remark is "
    "not a memory. If a question comes first, it is what they are answering.\n\n"
    + ONE_OBJECT
    + '{"memories": [{"phrase": "", "quote": "", "topic": "", "fills": "", "lasts": "", '
    '"sure": "", "delicate": false, "always": false, "words": [""]}]}\n'
    'With nothing to remember: {"memories": []}\n\n'
    + PHRASE
    + "- quote: the exact piece of what they wrote that says it, character by character. Without "
    "it the memory is thrown away.\n"
    + "- topic and fills: one of these topics, and the one thing after it that the memory "
    'answers, copied word for word, or "". Never two things in fills:\n'
    + "".join(f"{topic}: {'; '.join(entries)}\n" for topic, entries in ENTRIES.items())
    + f"{OTHER}\n"
    + LASTS
    + f'- sure: "{Sure.KNOWN.value}" if they say it, "{Sure.THINK.value}" if you deduce it.\n'
    + DELICATE
    + "- always: true only for the few things ELA needs in front of it whatever it does.\n"
    + WORDS_SAID
    + NO_SECRET.format(quote=", and quote another piece")
    + "- A memory is about the person and their world, never about the memory: do not write that "
    "something is left out, not kept or not written here. Just leave it out.\n"
    + "- What ELA must or must not do is a memory only if they said it in what they wrote. These "
    "rules are yours, not theirs: never write them down as a memory.\n"
    + "- Never guess whether they are a man or a woman, what their job is, or anybody's name. If "
    "the text does not say it, write the sentence without it, and leave the subject out where the "
    "language lets you.\n"
)
"""What is said: the call sees the words of the person and nothing else."""

OVER_NOW: Final = (
    "You keep the memory of ELA, a personal assistant. The person it works for has just told it "
    "something new. You are given the new memory and some older ones, numbered, each with the day "
    "they said it. Find the older ones that are no longer true now that the new one is.\n\n"
    + ONE_OBJECT
    + '{"over": []}\n\n'
    "- over: the numbers of the older ones that are no longer true. Often there are none.\n"
    "- A memory is over only when the new one takes its place: the same thing about the same "
    "person, and now it is different. ELA stops using what is over.\n"
    "- If the person could say both today, both stay, even on the same subject.\n"
    "- What happens once or for a while does not end what is usually so, and a detail does not end "
    "the thing it belongs to.\n"
    "- In doubt, leave it out.\n"
)
"""Which of the memories near a new one it takes the place of: numbers, and nothing else."""


def said_text(day: date, said: str) -> str:
    return f"Today is {day}.\n\nWhat they wrote:\n{said}"


def over_text(today: date, new: str, older: Sequence[tuple[date, str]]) -> str:
    """The new phrase and the ones near it, numbered from one, each with its day."""
    listed = "\n".join(f"{n}. ({day}) {phrase}" for n, (day, phrase) in enumerate(older, 1))
    return f"Today is {today}.\n\nThe new one:\n{new}\n\nThe older ones:\n{listed}"


# What of an answer becomes a memory ---------------------------------------------------------------

SAID_FIELDS: Final[Mapping[str, type]] = {
    "phrase": str,
    "topic": str,
    "lasts": str,
    "delicate": bool,
    "words": list,
    "quote": str,
    "fills": str,
    "sure": str,
    "always": bool,
}
"""The fields of a memory in an answer, and what is in each."""
_APART: Final = re.compile("[,·]")
"""What divides the words on the third line of a block: one word cannot have it inside."""
_NOBODY_S: Final = "0000000a"
"""The id of a memory that is written only to be read again."""


class Fell(StrEnum):
    """Why something a model proposed is not a memory. **A code, and no word of it.**"""

    FORM = "form"
    PHRASE = "phrase"
    LASTS = "lasts"
    TOPIC = "topic"
    SURE = "sure"
    QUOTE = "quote"
    SECRET = "secret"  # pragma: allowlist secret
    WRITTEN = "written"
    """Written in a file and read again, it would not be itself."""
    PLACE = "place"
    """ELA can read neither the file of its topic nor the last of its own."""


@dataclass(frozen=True, slots=True)
class Learned:
    """A memory that is not born yet: it has neither an id nor a file."""

    role: str
    """Which of ELA's own topics it goes in, by the name its file is born with."""
    phrase: str
    told: Told
    use: Use
    unlisted: bool = False
    """Whether the thing it was said to fill is not one of its topic's: it is worth none."""

    def memory(self, identifier: str) -> Memory:
        return Memory.of(identifier, self.phrase, self.told, self.use)


@dataclass(frozen=True, slots=True)
class Answer:
    """What there is to learn in an answer, and why the rest is not."""

    born: tuple[Learned, ...]
    fallen: tuple[Fell, ...]


def answer_of(output: str, finish: str | None, key: str) -> list[Any] | None:
    """What is under ``key`` in the one object of an answer, read as the Planner reads its own:
    nothing before, nothing after, no fence. ``None`` when it is not so, or was cut."""
    if finish == CUT:
        return None
    try:
        value = json.loads(output)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or set(value) != {key}:
        return None
    return value[key] if isinstance(value[key], list) else None


def read_answer(
    output: str, finish: str | None, *, said: str, day: date, has_a_key: Callable[[bytes], bool]
) -> Answer | None:
    """What a model proposes to remember of ``said``; ``None`` when nobody can read it."""
    given = answer_of(output, finish, "memories")
    if given is None:
        return None
    found = [learned(one, said=said, day=day, has_a_key=has_a_key) for one in given]
    return Answer(
        tuple(one for one in found if isinstance(one, Learned)),
        tuple(one for one in found if isinstance(one, Fell)),
    )


def learned(
    given: Any, *, said: str, day: date, has_a_key: Callable[[bytes], bool]
) -> Learned | Fell:
    """One memory of an answer, or why it falls. **The code writes where it comes from**: said, that
    day, in those words. The rest is the model's."""
    if (
        not isinstance(given, dict)
        or given.keys() != SAID_FIELDS.keys()
        or not all(isinstance(given[name], kind) for name, kind in SAID_FIELDS.items())
        or not all(isinstance(word, str) for word in given["words"])
    ):
        return Fell.FORM
    if not is_a_phrase(given["phrase"]):
        return Fell.PHRASE
    if not is_a_time(given["lasts"]):
        return Fell.LASTS
    if given["topic"] not in TOPICS_SAID:
        return Fell.TOPIC
    if given["sure"] not in (Sure.KNOWN.value, Sure.THINK.value):
        return Fell.SURE
    if given["quote"] not in said or not terms(given["quote"]):
        return Fell.QUOTE  # «e», or a full stop, is in every text and proves nothing
    if any(form_of_a_secret(one, has_a_key) for one in all_of(given)):
        return Fell.SECRET
    listed = given["fills"] in ENTRIES.get(given["topic"], ())
    found = Learned(
        role=_FILES[given["topic"]],
        phrase=given["phrase"],
        told=Told(
            source=Source.SAID,
            day=day,
            lasts=_time(given["lasts"]),
            sure=Sure(given["sure"]),
            delicate=given["delicate"],
            quote=" ".join(given["quote"].split())[:PHRASE_MOST].rstrip(),
        ),
        use=Use(_words(given["words"]), given["fills"] if listed else None, given["always"]),
        unlisted=bool(given["fills"]) and not listed,
    )
    return _as_written(found, has_a_key)


def all_of(given: Mapping[str, Any]) -> tuple[str, ...]:
    """Everything of a memory in an answer that would be written: the phrase, the quote, the
    words."""
    return (given["phrase"], given.get("quote", ""), " ".join(given["words"][:MOST_WORDS]))


def _as_written(one: Learned, has_a_key: Callable[[bytes], bool]) -> Learned | Fell:
    """**What the file will say is what ELA learned**, or it is not written: a quote with a sign
    nobody sees in it would make of its block something ELA does not read."""
    memory = one.memory(_NOBODY_S)
    page = page_of("", block(memory).encode(errors="surrogatepass"), has_a_key, lambda _: False)
    match page.parts:
        case (Stopped(),):
            return Fell.SECRET
        case (entry,) if getattr(entry, "memory", None) == memory:
            return one
    return Fell.WRITTEN


def _words(given: Sequence[str]) -> tuple[str, ...]:
    """The first of them, as the third line can have them: they are only what it is found by, and a
    comma in one is no reason to lose what the person said."""
    apart = (" ".join(one.split()) for word in given for one in _APART.split(word))
    return tuple(one for one in dict.fromkeys(apart) if one)[:MOST_WORDS]


def is_a_time(value: str) -> bool:
    """Whether it says how long, in one of the three ways it was asked for."""
    if value in (Lasts.FOREVER.value, Lasts.UNTIL_IT_CHANGES.value):
        return True
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _time(value: str) -> Lasts | date:
    return Lasts(value) if value in {*Lasts} else date.fromisoformat(value)


def read_over(output: str, finish: str | None) -> tuple[int, ...] | None:
    """The numbers of an answer, each once; ``None`` when it has anything else. Whether there is a
    memory with that number is for who numbered them."""
    given = answer_of(output, finish, "over")
    if given is None or not all(type(number) is int for number in given):
        return None
    return tuple(dict.fromkeys(given))
