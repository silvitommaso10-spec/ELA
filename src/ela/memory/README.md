Fase 15 — Memory Core (spec §21, §22; M15.4, ADR 0087). Il blocco 1: i file della persona, la sua
mano, «dimentica». Nessuna chiamata a un modello, e nessuno che la guardi oltre alle superfici: lo
legge dai sorgenti `tests/memory/who_looks.py`.

| Modulo | Che cosa fa |
|---|---|
| `model.py` | un ricordo, i suoi campi, le ragioni di un rifiuto |
| `written.py` | la forma di un file: leggerlo in parti e riscriverlo, byte per byte, anche ciò che ELA non capisce; e che cosa poteva essere una frase spezzata |
| `forms.py` | ciò che ha la forma di un segreto |
| `state.py` | `.stato.json`: id, date, numeri, impronte. Nessuna frase |
| `hand.py` | i conti fra ciò che c'era e ciò che la persona ha lasciato. Una funzione pura |
| `index.py` | la ricerca per parole, nella memoria del processo |
| `learning.py` | che cosa si chiede a un modello che impara, parola per parola com'è stato misurato, e che cosa della sua risposta diventa un ricordo (ADR 0088) |
| `book.py` | chi scrive i file, uno solo: legge, chiede i conti a `hand.py`, scambia |
| `room.py` | il lucchetto, il filo a parte, l'ora di ciò che aspetta, la nascita al primo gesto |

I file veri li tocca `ela.infrastructure.machine.memory_files`, dietro il port `MemoryFiles`.
