Fase 15 — Memory Core (spec §21, §22; M15.4). I file della persona, la sua mano, «dimentica»
([ADR 0087](../../../docs/adr/0087-the-memory-in-the-files-of-the-person.md)), e ciò che ELA impara
da quello che la persona dice ([ADR 0088](../../../docs/adr/0088-ela-learns-from-what-is-said.md)).
Qui dentro nessuna chiamata a un modello: chi la fa è un tool, e ha solo `room.Learning`. Chi la
guarda oltre alle superfici lo legge dai sorgenti `tests/memory/who_looks.py`.

| Modulo | Che cosa fa |
|---|---|
| `model.py` | un ricordo, i suoi campi, le ragioni di un rifiuto |
| `written.py` | la forma di un file: leggerlo in parti e riscriverlo, byte per byte, anche ciò che ELA non capisce; e che cosa poteva essere una frase spezzata |
| `forms.py` | ciò che ha la forma di un segreto |
| `state.py` | `.stato.json`: id, date, numeri, impronte. Nessuna frase |
| `hand.py` | i conti fra ciò che c'era e ciò che la persona ha lasciato. Una funzione pura |
| `index.py` | la ricerca per parole, nella memoria del processo |
| `learning.py` | che cosa si chiede a un modello che impara, parola per parola com'è stato misurato, e che cosa della sua risposta diventa un ricordo (ADR 0088) |
| `sources.py` | ciò che la persona ha detto e da cui ELA sta ancora imparando, e che cosa è venuto prima di che cosa: nel processo, e da nessun'altra parte |
| `the_yes.py` | la pagina del sì, e se quello che c'è vale ancora: un testo cambiato lo richiede |
| `book.py` | chi scrive i file, uno solo: legge, chiede i conti a `hand.py`, scambia |
| `room.py` | il lucchetto, il filo a parte, l'ora di ciò che aspetta, la nascita al primo gesto, il sì; e `Learning`, la sola porta di chi impara, dove ogni strada guarda il sì per prima cosa |

I file veri li tocca `ela.infrastructure.machine.memory_files`, dietro il port `MemoryFiles`.
