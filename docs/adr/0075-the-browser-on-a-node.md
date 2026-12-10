# 0075. Il browser di ELA su un nodo: il Chrome installato di un PC Windows, senza account, con il verifier sul nodo

- **Stato:** **Proposta** il **2026-12-10**, con il codice dello strato S1 di [M13.11](../milestones/M13.11.md) (la 303 del
  revisore), sul branch `m13.11-il-browser-sul-pc`. **Diventa Accettata con un commit suo, dopo la prova a mano passata
  sull'ultimo commit del branch** (217). Le sezioni arrivano con il codice che descrivono, una alla volta: ciò che è scritto
  qui è ciò che il codice del commit fa.
- **Data:** 2026-12-10
- **Riferimenti spec:** §17, §19, §29, §33, §57, §59
- **Milestone:** [M13.11](../milestones/M13.11.md)

## Contesto

Fino a M13.11 il browser di ELA gira solo sul Core: ADR 0052 §2 lo dice — il perimetro è il Core e nessun nodo —, e ogni
capability del browser è `UNVERIFIABLE` su un nodo. M13.11 lo porta sul PC di chi usa ELA, un nodo Windows, nel Chrome
installato (la decisione T3 di chi usa ELA, e la 267 del revisore), con il verifier che gira sul nodo e il verdetto che
torna in busta (ADR 0048 §7). La SPEC è la parte terza di [M13.11](../milestones/M13.11.md), e le misure sul PC — A–E —
sono scritte lì, prima del codice.

Questo ADR è lo strato S1: il browser **senza account** su un nodo, `browser.read` e `browser.act`. Lo strato S2 — il
profilo di ELA sul PC — è ADR 0079; la fermata fino al nodo è ADR 0080.

## Decisione

### 1. Nessuna policy copre uno step su un nodo (risposta 281)

**Una regola del Guardian, per ogni capability**: una policy non copre mai uno step piazzato su un nodo. È un gap suo,
`ON_A_NODE`, accanto a `ELSEWHERE` e dopo di lui, **senza toccare i termini**: una policy salvata resta com'è nata, e copre
uno step sul Core come prima. Il meccanismo della 213 (e) — `on_the_core` nei termini dei gesti — è ritirato dal revisore:
cambiare i termini avrebbe spento ogni policy di `browser.act` e `browser.act_as_you` già salvata, anche per gli step del
Core (`_terms` rifiuta una policy quando i termini non sono quelli con cui è nata). **«Non detto» non è un nodo**: chi chiede
senza dire dove gira lo step — un `device_id` assente — non incontra `ON_A_NODE`, e una policy i cui termini dicono
`on_the_core` non lo copre lo stesso (`ELSEWHERE`); l'executor dice sempre dove, dal piazzamento.

Il predicato, con il gap nuovo:

| # | Gap | Che cosa manca | La frase, per una policy `3f2a1b2c` |
|---|---|---|---|
| 1 | `REVOKED` | `revoked_at` c'è | come in ADR 0071 |
| 2 | `EXPIRED` | `expires_at <= now` | come in ADR 0071 |
| 3 | `EXHAUSTED` | gli usi hanno raggiunto `max_uses` | come in ADR 0071 |
| 4 | `TERMS` | i termini non sono quelli con cui è nata | come in ADR 0068 |
| 5 | `ELSEWHERE` | `on_the_core` e lo step non è sul Core | come in ADR 0068 |
| 6 | `ON_A_NODE` | lo step è piazzato su un nodo | «no policy covers a step on a node, and this step is placed on one: policy 3f2a1b2c does not cover it» |
| 7 | `SITE` | lo scope non copre il bersaglio | come in ADR 0071 |
| 8 | `VALUE` | l'argomento per valore manca, o il suo valore non è fra quelli della policy | come in ADR 0071 |
| 9 | `LIMIT` | come in ADR 0062 | come in ADR 0062 |
| 10 | `ARGUMENT` | come in ADR 0062, con l'argomento per valore fra gli ammessi | come in ADR 0062 |

`ON_A_NODE` sta nella metà che dice *copre*: l'executor non consegna mai al Guardian una policy per uno step su un nodo, e
la domanda dice perché chiede con la frase del gap. **`POLICY_VERSION` passa da `v0.5` a `v0.6`**: il Guardian copre meno,
ed è un cambio di ciò che decide.

**Il costo, a voce alta**: sul PC un gesto chiede anche dove sul Mac una policy lo copre. Il proprietario è
[M13.8](../milestones/M13.8.md): chi sceglie la macchina può preferire il Core quando lì una policy copre.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0019** §4 — il nodo entra in **due** regole del Guardian, tutte e due per togliere: `ELSEWHERE` di ADR 0068 e
  `ON_A_NODE` (§1).
- **ADR 0068** §4 — «una regola sola lo legge, solo per togliere» diventa due; e `device_id=None` arriva al predicato come
  «non detto», non come un nodo: `ELSEWHERE` lo tratta com'era, `ON_A_NODE` no (§1).
- **ADR 0071** §2 — la tabella del predicato del suo giorno, senza `ON_A_NODE`; e `POLICY_VERSION`, che da `v0.5` passa a
  `v0.6` (§1).

### Ciò che questo ADR dichiara e non risolve

- **Una policy di Tommaso non copre più un gesto sul PC**: un piano che sul Mac gira senza domanda, sul PC chiede. Chi
  sceglie la macchina resta di M13.8.
