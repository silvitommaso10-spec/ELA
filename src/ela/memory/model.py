"""What a memory is, and why ELA would not do something with one (M15.4 §1, ADR 0087 §2)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from enum import StrEnum
from typing import Final

__all__ = [
    "OUT_FOR",
    "WAIT",
    "Lasts",
    "Memory",
    "MemoryRefused",
    "Presence",
    "Refusal",
    "Source",
    "Sure",
    "Told",
    "Use",
]

WAIT: Final = timedelta(minutes=10)
"""How long a block that was taken away is waited for before it is forgotten: it may be moving."""
OUT_FOR: Final = timedelta(seconds=1)
"""How long a file that came out is kept: an editor that had it open may still be writing there."""


class Source(StrEnum):
    """Where a memory comes from."""

    SAID = "SAID"
    READ = "READ"


class Sure(StrEnum):
    """How sure ELA is of it, in the words of the files. **The surest first, and the order is this
    one**: nothing else says it."""

    KNOWN = "lo so"
    THINK = "credo che sia così"
    UNRELIABLE = "da una fonte poco affidabile"

    def is_above(self, other: Sure) -> bool:
        grades = tuple(Sure)
        return grades.index(self) < grades.index(other)


class Lasts(StrEnum):
    """How long it is worth, when that is not until a day."""

    FOREVER = "per sempre"
    UNTIL_IT_CHANGES = "finché non cambia"


@dataclass(frozen=True, slots=True)
class Told:
    """The second line of a block: where it comes from, when, how long, how sure."""

    source: Source
    day: date
    lasts: Lasts | date
    sure: Sure
    delicate: bool
    quote: str | None = None
    where: str | None = None

    @classmethod
    def today(cls, today: date) -> Told:
        """What a line and nothing else is worth: said by the person, today, and not looked at yet
        by anybody who could say that it is not delicate."""
        return cls(Source.SAID, today, Lasts.UNTIL_IT_CHANGES, Sure.KNOWN, delicate=True)


@dataclass(frozen=True, slots=True)
class Use:
    """The third line of a block: how a memory is found, and what it is for (ADR 0088 §8)."""

    words: tuple[str, ...] = ()
    fills: str | None = None
    """The thing ELA wants to know that it answers, as it is written there: one that ELA does not
    know stays as it is, and is worth nothing."""
    always: bool = False
    """Whether ELA has it in front of it whatever it does."""


@dataclass(frozen=True, slots=True)
class Memory:
    """One phrase that ELA remembers, with what §21 of the spec asks to know of it."""

    id: str
    phrase: str
    source: Source
    day: date
    lasts: Lasts | date
    sure: Sure
    quote: str | None = None
    where: str | None = None
    delicate: bool = False
    use: Use = Use()

    @classmethod
    def of(cls, identifier: str, phrase: str, told: Told, use: Use) -> Memory:
        return cls(
            id=identifier,
            phrase=phrase,
            source=told.source,
            day=told.day,
            lasts=told.lasts,
            sure=told.sure,
            quote=told.quote,
            where=told.where,
            delicate=told.delicate,
            use=use,
        )

    @property
    def words(self) -> tuple[str, ...]:
        return self.use.words

    @property
    def told(self) -> Told:
        return Told(
            source=self.source,
            day=self.day,
            lasts=self.lasts,
            sure=self.sure,
            delicate=self.delicate,
            quote=self.quote,
            where=self.where,
        )

    def is_over(self, today: date) -> bool:
        """From the day after its last."""
        return isinstance(self.lasts, date) and self.lasts < today

    def said_now(self, phrase: str, today: date) -> Memory:
        """The same memory, with a phrase the person says now."""
        told = replace(Told.today(today), lasts=self.lasts)
        return Memory.of(self.id, phrase, told, self.use)


class Presence(StrEnum):
    """What there is of a memory, said to who may not see it: **no word of it**."""

    THERE = "there"
    OVER = "over"
    """Its time is over, and ELA does not use it any more."""
    TAKEN = "taken"
    """It was there, and the person forgot it."""
    NEVER = "never"


class Refusal(StrEnum):
    """Why ELA did not do what was asked of the memory."""

    NOT_YET = "NOT_YET"
    FOLDER_GONE = "FOLDER_GONE"
    ANOTHER_S_FOLDER = "ANOTHER_S_FOLDER"
    UNREADABLE_STATE = "UNREADABLE_STATE"
    NEWER_STATE = "NEWER_STATE"
    NOT_EMPTY = "NOT_EMPTY"
    STILL_THERE = "STILL_THERE"
    NOT_SHOWN = "NOT_SHOWN"
    CANNOT_WRITE = "CANNOT_WRITE"
    BUSY = "BUSY"
    DISK = "DISK"
    BROKEN = "BROKEN"
    UNKNOWN = "UNKNOWN"
    CHANGED = "CHANGED"
    NOT_A_PHRASE = "NOT_A_PHRASE"
    KEPT_OUT = "KEPT_OUT"
    WORDS_GONE = "WORDS_GONE"
    NO_YES = "NO_YES"
    NOT_WAITING = "NOT_WAITING"
    NOTHING_NEAR = "NOTHING_NEAR"
    CLOSED = "CLOSED"


_WHY: Final = {
    Refusal.NOT_YET: "ELA non ha ancora una memoria: nasce quando apri la cartella",
    Refusal.FOLDER_GONE: "la cartella della memoria non c'è più. Rimettila al suo posto, oppure "
    "ricomincia con una memoria nuova",
    Refusal.ANOTHER_S_FOLDER: "questa cartella è la memoria di un'altra ELA, e questa non la apre",
    Refusal.UNREADABLE_STATE: "non riesco a leggere .stato.json, che dice di chi è la cartella e "
    "che cosa è dimenticato: rimettilo com'era, oppure sposta altrove la cartella e ricomincia",
    Refusal.NEWER_STATE: "questa memoria l'ha scritta un'ELA più nuova di questa, che non sa "
    "che cosa c'è di nuovo e non la tocca: aggiorna ELA, e si riapre",
    Refusal.NOT_EMPTY: "nel posto della memoria c'è già una cartella con qualcosa dentro",
    Refusal.STILL_THERE: "la memoria c'è: si ricomincia solo se la cartella non c'è più",
    Refusal.NOT_SHOWN: "non sono riuscita ad aprire la cartella",
    Refusal.CANNOT_WRITE: "ELA non può scrivere in questa cartella: il disco o il sistema non "
    "sanno scambiare due file in un colpo solo, e senza potrei coprire una tua correzione",
    Refusal.BUSY: "qualcuno sta scrivendo negli stessi file: riprova fra poco",
    Refusal.DISK: "il disco non mi ha lasciato leggere o scrivere nella cartella della memoria: "
    "guarda se un file è bloccato, o se il disco è pieno",
    Refusal.BROKEN: "c'è un errore di ELA, e non della cartella né dei tuoi file, che restano "
    "come sono. Quando si riesce ad aprire, torna da sé",
    Refusal.UNKNOWN: "questo ricordo non c'è",
    Refusal.CHANGED: "questo ricordo è cambiato da quando l'hai letto: guardalo di nuovo",
    Refusal.NOT_A_PHRASE: "un ricordo è una frase sola, di al più 240 caratteri, tutti visibili",
    Refusal.KEPT_OUT: "ha la forma di un segreto, e la memoria non ne tiene: mettilo nel vault",
    Refusal.WORDS_GONE: "non ho più le sue parole: posso solo dimenticarlo, o aspettare che torni",
    Refusal.NO_YES: "ELA impara solo dopo un sì alla pagina che dice che cosa esce da questo Mac: "
    "non c'è, o quella pagina è cambiata",
    Refusal.NOT_WAITING: "ciò da cui ELA stava imparando non c'è più",
    Refusal.NOTHING_NEAR: "non c'è nessun ricordo di cui questo possa prendere il posto",
    Refusal.CLOSED: "ELA si sta chiudendo",
}


class MemoryRefused(Exception):
    """ELA did not do it: a reason a program reads, and one a person does."""

    def __init__(self, code: Refusal, kind: str | None = None) -> None:
        """``kind`` is the name of an error of ELA's, for who has to look for it: **never what it
        says**, which may have a word of the person's."""
        super().__init__(_WHY[code] if kind is None else f"{_WHY[code]} ({kind})")
        self.code = code
