# 0080. La fermata fino al nodo: la domanda prima del punto

- **Stato:** **Proposta** il **2026-12-10**, con il codice dello strato della fermata di [M13.11](../milestones/M13.11.md) (la 301
  e la 313 del revisore), sul branch `m13.11-il-browser-sul-pc`. **Diventa Accettata con un commit suo, dopo la prova a mano
  passata sull'ultimo commit del branch** (217). Le sezioni arrivano con il codice che descrivono, una alla volta: ciò che è
  scritto qui è ciò che il codice del commit fa.
- **Data:** 2026-12-10
- **Riferimenti spec:** §29, §33, §65
- **Milestone:** [M13.11](../milestones/M13.11.md)

## Contesto

Fino a M13.11 il «ferma» di un task non raggiunge un nodo: per uno step su un nodo il punto di non ritorno è l'ordine mandato
(ADR 0054 §3, `ENVELOPE`), e un `browser.act` già mandato al PC finisce il suo gesto dopo un «ferma». La 301 del revisore cambia il
meccanismo: **il nodo chiede prima del punto**. Con 0,58 s fra l'apertura e la navigazione (E:322) un rinnovo veloce vorrebbe cinque
richieste al secondo per step, e un rinnovo a tempo farebbe decidere un gesto a una risposta vecchia: **una credenza periodica non
decide mai un'azione** (ADR 0029 §7). Lo strato S1 — il browser senza account su un nodo — è ADR 0075; lo strato S2 — il profilo di
ELA sul PC — è ADR 0079.

## Decisione

### 1. La domanda prima del punto (301 (a), (b); 257; 305)

**Su un nodo un tool che ha un punto chiede al Core, un attimo prima del punto**, con un rinnovo della sua assegnazione — la rotta di
oggi, `POST /nodes/work/renew`, con `question` —, e legge `stopped` nella risposta: **nessuna rotta nuova**, nessun orologio, nessun
periodo. **`stopped` nasce dall'audit** (257): è vero quando l'audit del task ha la sua fine — `tasks.ending.ended`, l'unico lettore
della fine —, mai la riga del task né l'evento in memoria; regge un Core che riparte. **Una domanda con più di metà del TTL davanti
alla scadenza scritta non scrive niente** — né `HEARTBEAT` né `UPDATE` —; a metà esatta e dopo rinnova come il ciclo. **Il rinnovo del
ciclo scrive come sempre** (305): un nodo con il codice di prima non manda `question`, ed è il ciclo. **Al tetto** il `409` porta
`stopped` dentro l'oggetto `error` — **l'unico errore con una terza chiave** (ADR 0023 §10, qui rivisto) —, e la domanda lo legge come
da un `200` (301 (d)). `RenewedOut` ha tre chiavi, e un test le tiene.

**Come il tool chiede: un membro della fermata** (la regola 59: la fermata arriva per chiamata). `TaskStop` prende un quarto membro,
`asked(where)`, sincrono, che **consegna l'attesa** come `stopped()`: il tool la aspetta subito prima di `listen(where)` o di
`is_set()`, **senza un `await` di ELA fra la risposta e l'ascolto**. **Sul Core l'attesa è già compiuta** — un future finito, che
aspettato non cede il ciclo — e la fermata resta l'evento che l'engine alza dopo l'audit. Sul nodo è la domanda; un'attesa che non ha
una risposta che si possa leggere come un sì solleva `CoreUnanswered` — che non è `ToolStopped` —, con il codice `node.unanswered`.

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `TaskStop` | §65 | sync | `asked` |

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0023** §10 — la forma unica degli errori ha una terza chiave, `stopped`, nel `409` di un rinnovo al tetto (§1).

### Ciò che questo ADR dichiara e non risolve

- **Un nodo che mente** consegna «fermato prima del punto» o «il Core non ha risposto» dopo aver agito, o ignora `stopped`: la
  stessa fiducia del verdetto. **La promessa della fermata vale per un nodo su questo codice** (287).
