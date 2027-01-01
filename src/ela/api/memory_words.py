"""What the pages say of the memory, in their words (M15.4, ADR 0087 §8).

One vocabulary for the two surfaces and for the routes. **No word of a memory is in it**: a phrase
is shown apart, by who composes the page, and seen to be what ELA remembers.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import date, datetime
from types import MappingProxyType
from typing import Final

from ela.api.schemas import (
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
    "FOR_NOW",
    "MAY_BE_AN_ERROR",
    "NOTHING_FOUND",
    "NOTHING_HERE",
    "NOT_NOW",
    "NO_FOLDER",
    "NO_WORDS",
    "ONE_PLACE",
    "OUT_OF_REACH",
    "PUT_BACK",
    "READS_ONLY",
    "STANDS",
    "TAKEN_AWAY",
    "WAITS",
    "WHOSE_CHANGE",
    "counts",
    "elsewhere_said",
    "ends_said",
    "facts",
    "lasts_said",
    "more_said",
    "named_said",
    "place_said",
    "shown_said",
    "source_said",
    "told_said",
    "why_said",
]

ONE_PLACE: Final = (
    "La memoria sta in un posto solo: la cartella sul Mac dove gira ELA. Se quel disco si rompe, "
    "è persa."
)
"""**Outside every text a yes carries the version of** (decision 57b, c): the day there is a copy
this sentence changes, and nobody is asked again for a yes they gave."""
FOR_NOW: Final = (
    "Per adesso ELA tiene ciò che scrivi qui e te lo fa ritrovare, e basta. Non lo guarda ancora "
    "quando risponde, quando fa un piano o quando lavora: nemmeno le regole su come deve "
    "comportarsi."
)
"""What ELA does not do with the memory yet, said whatever there is of one (decision 164). Outside
every text a yes carries the version of, for the same reason: the day somebody who answers, plans or
works looks at the memory this is false, and ``tests/memory/who_looks.py`` falls."""
OUT_OF_REACH: Final = (
    "ciò che è già uscito: un file, un commit, un messaggio. Non è più di ELA.",
    "una copia della cartella fatta a mano, Time Machine, le versioni che un editor tiene da sé. "
    "Rimettere una copia vecchia al suo posto riporta ciò che avevi dimenticato.",
    "la stessa cosa scritta di nuovo: è una frase nuova, e torna.",
)
"""What «dimentica» does not reach, beside the button: the part of the table of §3 that speaks of
files. What a model was told joins it the day a model is."""
AT_THE_MAC: Final = "La cartella si apre dal Mac dove gira ELA, da lì soltanto."
WHOSE_CHANGE: Final = (
    "Se l'editor dice che il file è stato modificato da un'altra applicazione, è ELA, che ha "
    "aggiunto le sue righe: «Salva comunque» tiene ciò che hai scritto."
)
"""Beside the button that opens the folder. The button of the editor is called as AppKit calls it in
Italian (``Document.loctable``, «Save Anyway»)."""
NOTHING_FOUND: Final = "Niente ha queste parole."
NOTHING_HERE: Final = "Qui non c'è niente."
NO_WORDS: Final = "un ricordo di cui ELA non ha più le parole"
DELICATE: Final = "sì: lo è finché non lo togli dal file"
READS_ONLY: Final = "Adesso ELA legge e cerca, e non scrive"
"""Before the reason, which is the one a gesture would be refused with."""
NOT_NOW: Final = (
    "Adesso non si può correggere né dimenticare: ELA non riesce a scrivere nei file. Il perché è "
    "nella pagina della memoria."
)
TAKEN_AWAY: Final = "Li hai tolti dal file, e ELA li dimentica: ognuno alla sua ora."
MAY_BE_AN_ERROR: Final = (
    "Mancano dai file, e può essere uno sbaglio: finché non lo dici, ELA non li usa."
)
WAITS: Final = "Mancano dai file: finché ELA non può scrivere non li usa, e non li dimentica."
"""What is said of what is missing: of the ones that have an hour, of the ones ELA asks about, and
of all of them where it can do neither."""
NO_FOLDER: Final = Standing.GONE
"""Where forgetting has nowhere to be written, and the only answer is that it was a mistake."""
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
        Standing.NEWER: "Questa memoria è di un'ELA più nuova",
        Standing.STUCK: "ELA non riesce ad aprire la memoria adesso",
        Standing.BROKEN: "ELA ha un errore suo, e non riesce ad aprire la memoria",
        Standing.CLOSED: "ELA si sta chiudendo",
    }
)
"""The title of the page, for what there is."""


def why_said(standing: Standing, why: str) -> str:
    """Why there is no memory open; or, where there is, why ELA only reads it."""
    if standing is Standing.OPEN:
        return f"{READS_ONLY}: {why}."
    return f"{why[:1].upper()}{why[1:]}."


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
    learning = (
        ("Cose che hai detto, da cui deve ancora imparare", found.waiting),
        ("Cose che hai detto e non ha imparato, da quando è partita", found.lost),
        ("Cose che hai detto, buttate via con un «dimentica»", found.thrown),
        ("Ricordi che non ha scritto: avevano la forma di un segreto", found.kept_out),
    )
    said += [(what, str(many)) for what, many in learning if many]
    return tuple(said)


def shown_said(one: MemoryShownOut) -> str:
    return f"{one.file}, riga {one.line}: {one.why}."


def elsewhere_said(one: MemoryPlaceOut) -> str:
    return f"{one.file}: c'è il blocco di un ricordo, e ELA questo file non lo legge."


def ends_said(ends: datetime) -> str:
    return f"ELA lo dimentica alle {_hour(ends)}."


def named_said(files: Collection[str]) -> str:
    """The names a «dimentica» leaves, before it is done."""
    whose = (
        "Quel nome l'hai dato tu, e resta"
        if len(files) == 1
        else "Quei nomi li hai dati tu, e restano"
    )
    return (
        "C'è una parola di questo ricordo nel nome di un file, o del suo argomento: "
        f"{', '.join(files)}. {whose}."
    )


def more_said(more: int, archived: int) -> str:
    """How many have the words and are not shown."""
    many = ((more, "in uso"), (archived, "nell'archivio"))
    said = ", ".join(f"{one} {where}" for one, where in many if one)
    return f"Ancora con queste parole, e non mostrati: {said}."


def _hour(moment: datetime) -> str:
    return moment.astimezone().strftime("%H:%M")
