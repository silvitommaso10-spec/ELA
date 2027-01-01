"""What the person reads before their words leave this machine (M15.4 §9, ADR 0088 §7).

**The version of the text is its print**: one word changed and the yes is asked again, without a
number somebody has to remember to raise. What the page says beside it — that the memory is in one
place — is not here, because the day it changes nobody has to say yes again.
"""

from __future__ import annotations

from hashlib import sha256
from typing import Final

from ela.ports import MemoryYes

__all__ = ["TEXT", "is_worth", "mark_of"]

TEXT: Final = (
    "ELA impara da ciò che le dici, e per farlo manda le tue parole fuori da questo Mac.\n"
    "\n"
    "Che cosa esce, e a chi. Ciò che le dici va ad Anthropic, che fa i modelli con cui ELA "
    "ragiona, con la chiave di ELA. Quando ne nasce un ricordo escono anche quelli che gli "
    "somigliano. Lì dentro può esserci tutto: la tua salute, i tuoi soldi, e le altre persone di "
    "cui parli, che non hanno detto di sì.\n"
    "\n"
    "Perché. Per scrivere un ricordo, e per capire quali ricordi non valgono più.\n"
    "\n"
    "Quanto resta lì. Anthropic lo cancella entro 30 giorni, e di regola non ci addestra i suoi "
    "modelli. Ciò che i suoi controlli segnalano come una violazione lo tiene fino a due anni, e "
    "il voto che gli danno fino a sette. Lo scrive qui:\n"
    "https://privacy.claude.com/en/articles/7996866\n"
    "https://privacy.claude.com/en/articles/7996868\n"
    "\n"
    "Che cosa ricordare lo decide ELA da sola, e nessun argomento è escluso. I ricordi stanno in "
    "file sul Mac dove gira, scritti in chiaro: li leggi, li correggi, e «dimentica» li toglie. "
    "Ciò che è già uscito non torna indietro.\n"
    "\n"
    "I segreti. ELA butta ciò che ha la forma di una password, di una chiave o di un numero di "
    "carta. Un segreto detto a parole può sfuggirle e finire in un ricordo: lo vedi fra gli altri, "
    "e «dimentica» lo toglie.\n"
    "\n"
    "«Mai fuori dal Mac» non si può avere: ELA ragiona solo con i modelli di Anthropic.\n"
    "\n"
    "Quanto costa. Circa mezzo centesimo di dollaro ogni volta che le dici qualcosa, e sta sotto "
    "il tetto del mese.\n"
    "\n"
    "Il sì lo ritiri quando vuoi. Da lì ELA non impara più niente, e i ricordi che ha restano "
    "finché non li dimentichi.\n"
)
"""The pages of the provider were read again on 2027-01-01."""


def mark_of(text: str) -> str:
    return sha256(text.encode()).hexdigest()[:16]


_TODAY: Final = mark_of(TEXT)


def is_worth(last: MemoryYes | None) -> bool:
    """Whether the last thing the person said of the page is a yes, and to the words of today."""
    return last is not None and last.given and last.text == _TODAY
