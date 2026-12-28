"""What the pages say of the memory, in their words (M15.4, ADR 0087 §8).

One vocabulary for the two surfaces and for the routes. **No word of a memory is in it**: a phrase
is shown apart, by who composes the page, and seen to be what ELA remembers.
"""

from __future__ import annotations

from datetime import date, datetime
from types import MappingProxyType
from typing import Final

from ela.api.schemas import (
    MemoryAbsentOut,
    MemoryItemOut,
    MemoryOut,
    MemoryPlaceOut,
    MemoryShownOut,
)
from ela.domain import amount
from ela.memory import Lasts, Memory, Source, Standing

__all__ = [
    "AT_THE_MAC",
    "DELICATE",
    "FORGET",
    "NOTHING_FOUND",
    "NOTHING_HERE",
    "NO_WORDS",
    "ONE_PLACE",
    "OUT_OF_REACH",
    "PUT_BACK",
    "STANDS",
    "counts",
    "elsewhere_said",
    "facts",
    "lasts_said",
    "place_said",
    "shown_said",
    "source_said",
    "told_said",
    "waits_until",
]

ONE_PLACE: Final = (
    "La memoria sta in un posto solo: la cartella sul Mac dove gira ELA. Se quel disco si rompe, "
    "è persa."
)
"""**Outside every text a yes carries the version of** (decision 57b, c): the day there is a copy
this sentence changes, and nobody is asked again for a yes they gave."""
OUT_OF_REACH: Final = (
    "ciò che è già uscito: un file, un commit, un messaggio. Non è più di ELA.",
    "una copia della cartella fatta a mano, Time Machine, le versioni che un editor tiene da sé. "
    "Rimettere una copia vecchia al suo posto riporta ciò che avevi dimenticato.",
    "la stessa cosa scritta di nuovo: è una frase nuova, e torna.",
)
"""What «dimentica» does not reach, beside the button: the part of the table of §3 that speaks of
files. What a model was told joins it the day a model is."""
AT_THE_MAC: Final = "La cartella si apre dal Mac dove gira ELA, da lì soltanto."
NOTHING_FOUND: Final = "Niente ha queste parole."
NOTHING_HERE: Final = "Qui non c'è niente."
NO_WORDS: Final = "un ricordo di cui ELA non ha più le parole"
DELICATE: Final = "sì: lo è finché non lo togli dal file"
PUT_BACK: Final = "put back"
FORGET: Final = "forget"
"""The two answers to what is missing, as a page and the wire write them."""

STANDS: Final = MappingProxyType(
    {
        Standing.NOT_YET: "ELA non ha ancora una memoria",
        Standing.OPEN: "La memoria",
        Standing.GONE: "La cartella della memoria non c'è più",
        Standing.ANOTHER_S: "Questa è la memoria di un'altra ELA",
        Standing.UNREADABLE: "ELA non riesce a leggere la memoria",
        Standing.STUCK: "ELA non riesce ad aprire la memoria adesso",
    }
)
"""The title of the page, for what there is."""


def source_said(memory: Memory) -> str:
    """Where it comes from, without the day."""
    return "detto da te" if memory.source is Source.SAID else f"letto su {memory.where}"


def lasts_said(lasts: Lasts | date) -> str:
    return lasts.value if isinstance(lasts, Lasts) else f"fino al {_day(lasts)}"


def _day(day: date) -> str:
    return day.strftime("%d/%m/%Y")


def told_said(one: MemoryItemOut) -> str:
    """A memory in a list: where it comes from, when, and how sure ELA is of it."""
    archive = " · nell'archivio" if one.archived else ""
    return f"{one.source} il {_day(one.day)} · {one.sure}{archive}"


def facts(one: MemoryItemOut) -> tuple[tuple[str, str], ...]:
    """What the page of a memory says of it, one by one: why, how sure, when, how long, where."""
    said = [("Perché lo ricorda", one.source)]
    if one.quote:
        said.append(("Le tue parole", f"«{one.quote}»"))
    said += [
        ("Quanto è sicuro", one.sure),
        ("Quando", _day(one.day)),
        ("Quanto dura", one.lasts),
    ]
    if one.delicate:
        said.append(("Delicato", DELICATE))
    said.append(("Dove sta", place_said(one)))
    if one.by_file:
        said.append(("Chi l'ha scritto", "è nato o cambiato nel file"))
    return tuple(said)


def place_said(one: MemoryItemOut) -> str:
    return f"{one.topic.name} · {one.topic.file}"


def counts(found: MemoryOut) -> tuple[tuple[str, str], ...]:
    """The memory in numbers. What is zero is not said, but for how many there are."""
    said = [("Ricorda", amount(found.total, "cosa", "cose"))]
    if found.fresh:
        said.append(("Negli ultimi sette giorni", str(found.fresh)))
    if found.by_file:
        said.append(("Vengono dai file", str(found.by_file)))
    if found.strange:
        said.append(("Che ELA non ha capito", amount(len(found.strange), "riga", "righe")))
    if found.stopped:
        said.append(
            ("Ferme, con la forma di un segreto", amount(len(found.stopped), "riga", "righe"))
        )
    if found.elsewhere:
        said.append(("In un file che ELA non legge", str(len(found.elsewhere))))
    return tuple(said)


def shown_said(one: MemoryShownOut) -> str:
    return f"{one.file}, riga {one.line}: {one.why}."


def elsewhere_said(one: MemoryPlaceOut) -> str:
    return f"{one.file}: c'è il blocco di un ricordo, e ELA questo file non lo legge."


def waits_until(absent: tuple[MemoryAbsentOut, ...]) -> str:
    """What happens if nobody answers: nothing, or the end of the ten minutes."""
    ends = [one.forgets_at for one in absent if one.forgets_at is not None and not one.asks]
    if len(ends) < len(absent):
        return "Mancano dai file, e può essere uno sbaglio: finché non lo dici, ELA non li usa."
    return f"Li hai tolti dal file: alle {_hour(max(ends))} ELA li dimentica."


def _hour(moment: datetime) -> str:
    return moment.astimezone().strftime("%H:%M")
