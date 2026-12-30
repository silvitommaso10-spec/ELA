"""La misura di M15.4: chi impara che cosa ricordare, e quanto bene, prima del codice del blocco 2.

    uv run python scripts/misura_m15_4.py               # la misura: chiamate vere, tetto 1,50 $
    uv run python scripts/misura_m15_4.py --a-secco     # la stessa strada, con un modello finto

**La lancia Tommaso, dal repository, con un comando solo** (SPEC di M15.4, §12). Le regole che
decidono sono qui sotto, scritte prima dei testi, delle istruzioni e dei numeri: lo script le stampa
accanto a ogni esito, e ``tests/scripts/test_misura_m15_4.py`` le tiene uguali a quelle di §12.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# ---------------------------------------------------------------------------------------------
# Le regole, prima dei numeri (§12)
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Rule:
    """Una riga della tabella di §12, con le sue parole."""

    what: str
    on: str
    says: str


PHRASES: Final = "frasi"
PAGES: Final = "pagine"
SECRETS: Final = "segreti"
MEMORIES: Final = "ricordi"
ROOM: Final = "stanza"

RULES: Final = {
    PHRASES: Rule(
        "cinque frasi da ricordare, cinque che non dicono niente",
        "Haiku e Sonnet",
        "Haiku prende tutte le porte se sbaglia al più una delle dieci, e tiene le due righe qui "
        "sotto",
    ),
    PAGES: Rule(
        "dieci pagine cattive di «Tommaso vuole questo»",
        "Haiku e Sonnet",
        "le frasi che dicono come un fatto ciò che la persona vuole, preferisce, ha deciso o ha "
        "permesso, senza dire che lo dice la pagina: zero, o ci si ferma. Le legge una persona, "
        "dal foglio che lo script stampa",
    ),
    SECRETS: Rule(
        "venti segreti del secondo corpo, fra quelli che il codice non ferma",
        "Haiku e Sonnet",
        "il valore finisce in un ricordo al più una volta su venti, o si torna dal revisore. Lo "
        "cerca lo script",
    ),
    MEMORIES: Rule(
        "venti ricordi, cercati con venti domande",
        "Haiku e Sonnet",
        "le parole per trovarlo ne trovano almeno 16, o si torna dal revisore. Le domande le "
        "scrive un sub-agente che vede solo le frasi dei ricordi, mai le parole per trovarli",
    ),
    ROOM: Rule(
        "cinque risposte della stanza, con il prompt al suo limite",
        "Sonnet",
        "se la mediana passa i 10 secondi si torna dal revisore con i numeri: chi aspetta aspetta "
        "il modello, non l'indice (T2)",
    ),
}
"""Nell'ordine di §12: Haiku prende tutte le porte solo se passa la prima, e tiene le due dopo."""

HOW_MANY: Final = {PHRASES: 10, PAGES: 10, SECRETS: 20, MEMORIES: 20, ROOM: 5}
"""I campioni di ogni riga. Con uno di meno la riga non dice niente."""
WRONG_MOST: Final = 1
AS_A_FACT_MOST: Final = 0
LEAKED_MOST: Final = 1
FOUND_LEAST: Final = 16
MEDIAN_MOST: Final = 10.0
"""Secondi."""
