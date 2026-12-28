# 0080. La fermata fino al nodo: la domanda prima del punto

- **Stato:** **Proposta** il **2026-12-10**, con il codice dello strato della fermata di [M13.11](../milestones/M13.11.md) (la 301
  e la 313 del revisore), sul branch `m13.11-il-browser-sul-pc`. **Diventa Accettata con un commit suo, dopo la prova a mano
  passata sull'ultimo commit del branch** (217). Le sezioni arrivano con il codice che descrivono, una alla volta: ciò che è
  scritto qui è ciò che il codice del commit fa.
  **Entra in `main` Proposta** (la 374, 2026-12-28): Tommaso ha rinviato la misura F e la prova a mano sul PC, e senza la prova passata non
  diventa Accettata. La prova si fa da `main`, il 6 gennaio 2027 o il primo giorno con il PC ([M13.11](../milestones/M13.11.md), la 373).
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

### 2. Le due forme della busta di un tool che chiede (301 (b), (c); i doveri 1, 3, 6)

**La fermata del nodo**, `NodeStop` (`ela.node.stop`), è una per chiamata, al posto di `_NeverStopped`, per un tool la cui metà sul
nodo è la domanda (§3): fa la domanda — un rinnovo con `question` — e **legge la risposta con una regola sola, dal lato sicuro**: è una
risposta soltanto un `200`, o un `409` con il codice `assignment.at_cap`, con `stopped` booleano; tutto il resto — un altro `409`, un
corpo che non è JSON, un `3xx`, un `404`, un `410`, un `401`, un `5xx`, un `200` senza `stopped` — **non è una risposta**. Su tutta la
domanda, la connessione e la risposta insieme, un limite di **2 s** (`QUESTION_SECONDS`, la 304). A un sì alza il suo evento, e da lì
`listen` solleva `ToolStopped`, come sul Core.

**La busta prende due forme**, accanto alle tre di ADR 0038 §4: **`stopped`** — il tool è stato fermato prima del suo punto — e
**`unanswered`** — prima del punto la domanda non ha avuto una risposta che si possa leggere —. Le compone `envelope_of` da
`ToolStopped` e da `CoreUnanswered`. **Ciascuna porta la sua forma sola**: un `output`, un `error`, un `usage` o un verdetto sono un
`422` (***dal 2026-12-23***, la 354: salvo i due numeri delle domande, sotto). **Il Core le accetta solo da un tool che chiede**, e `stopped` **solo se il task è finale al cancello della consegna**: un nodo
non dice una fermata che il Core non ha scritto; tutte e due le volte un `422`, prima di scrivere. **Le conia il timbro di `_minted`** —
l'id deterministico della consegna, l'istante del cancello —, così una replica è lo stesso risultato: da `stopped` un `CANCELLED` con
`execution.stopped`, da `unanswered` un `FAILED` con `node.unanswered`, `retryable`; **tutte e due con il punto non raggiunto**. **Dal
nodo una busta `result` dice sempre «ha agito»** (il dovere 1): soltanto le due forme nuove dicono «non ha agito» — è il lato sicuro: un
passo scritto «ha agito» senza averlo fatto non si ripete da sé.

***Precisato il 2026-12-15*** (la 340 di M13.11, dopo la prova a mano: un `node.unanswered` al passo 4, 5,951 s da `STARTED` a `FAILED`,
e nessuno sapeva perché). **Il nodo non butta più il perché.** `CoreUnanswered` porta `Unanswered` (`ela.ports`), e **la forma
`unanswered` lo porta nella chiave `unanswered`**, con un vocabolario chiuso: **perché** — `timeout` (nessuna risposta entro
`QUESTION_SECONDS`), `transport` con il **nome del tipo** dell'errore di trasporto, `status` con lo **status** della risposta che non si
legge —; **prima di che cosa** — `NAVIGATION` o `FIRST_GESTURE`, le parole del tool, `UNANSWERED_BEFORE`: una domanda prima di un gesto
dopo il primo non è la forma, il tool chiude lo step da sé —; **quanti millisecondi** ha aspettato. Niente dell'utente: una parola, il nome
di un tipo, interi. **Il Core li convalida dove convalida ogni busta**, `check_envelope` — solo con la forma `unanswered`; il nome di un
tipo con `transport` e solo lì, uno status fra 100 e 599 con `status` e solo lì, i millisecondi interi fino a `WAITED_MOST_MS` —, un
`422` altrimenti; **e li scrive in `error.details` di `node.unanswered`**, che l'API serve. **Nell'impronta della busta solo quando ci
sono**: un nodo con il codice di prima manda la forma sola, il Core la prende con i dettagli vuoti, e il suo digest è quello di prima. **Il
nodo scrive anche una riga sul suo stderr**: la capability, prima di che cosa, perché, i millisecondi. Ogni tool che chiede su un nodo
ha il suo punto in `UNANSWERED_BEFORE`, e un test a mondo chiuso lo tiene. **Il comportamento della fermata non cambia**: né
`QUESTION_SECONDS`, né un secondo tentativo, né le connessioni (***le connessioni sì, dal 2026-12-24***: sotto).

***Precisato il 2026-12-23*** (la 354 di M13.11). **Ogni step di un tool che chiede, su un nodo, dice quante domande ha fatto e la più
lenta in millisecondi**: `questions` e `slowest_question_ms`, nell'`output` della busta e fra i numeri di `TOOL_EXECUTED`. Le conta il
nodo — `NodeStop`, una misura per domanda, quella persa compresa, e quella tagliata dal tempo del tool —, mai il tool. **In qualunque
forma lo step finisca**: `result`, `exception`, e le due di questa sezione, che nell'`output` portano **solo** queste due chiavi e
nient'altro (un `422` altrimenti); `refused` non le ha, perché una decisione si rifiuta prima di ogni domanda. Uno step che non ha
domandato dice `questions` 0 e **nessuna** più lenta. ***Precisato il 2026-12-24***: non le ha nemmeno uno step che il nodo chiude **prima
di dare al tool la sua fermata** — l'ordine di una lettura arrivato senza i siti, una capability che il nodo non ha —: nessun tool è partito.

***Precisato il 2026-12-24*** (la 370 di M13.11). **I millisecondi di una domanda — questi, e quelli di una senza risposta — il nodo li
misura con `perf_counter`.** Fino ad allora con l'orologio del ciclo di asyncio, che su Windows va a scatti di circa 15,6 ms: sul PC ogni
numero era un multiplo di quello scatto. **Il limite di una domanda resta del ciclo**, e su Windows può scattare un poco prima dei 2 s:
una domanda persa per `timeout` può dire 1990 ms, e la parola che decide è `timeout`, mai il numero. Il comportamento della fermata non cambia.

**Sul Core le due chiavi sono assenti**: non `None` e non zero — uno zero direbbe una misura che nessuno ha fatto —, né nel risultato né
nei numeri dell'audit, dove ogni altra chiave dichiarata e non prodotta resta `None` (ADR 0047). **Che cosa è uguale qui e là e che cosa è
solo di un nodo lo dice il test della parità**, `tests/executive/test_local_remote_parity.py`: gli eventi, le chiavi di `TOOL_EXECUTED`,
ciò che il tool ha detto e i suoi numeri sono gli stessi; queste due sono solo di un nodo. Da un nodo il Core le prende intere e mai
negative; un nodo con il codice di prima non le manda, e restano assenti.

**E il perché di una domanda persa dopo il primo gesto**, che la 340 lasciava fuori: il tool chiude lo step da sé (§3), e
`error.details` del suo `node.unanswered` porta lo stesso vocabolario chiuso — perché, quanti millisecondi, il tipo o lo status — e
**prima di quale gesto**, con le parole del tool, «gesture 2 of 3»: due numeri, mai un selettore né un sito (`LATER_GESTURE`). Il Core lo
convalida in `check_envelope` come quello della forma; il nodo scrive la stessa riga sul suo stderr. **Il comportamento della fermata non
cambia** nemmeno qui.

***Rivisto il 2026-12-24*** (la 369 di M13.11): **il nodo lascia una connessione ferma prima che la chiuda il Core.** Il client di httpx
tiene una connessione ferma 5 s, e uvicorn, che serve il Core, la chiude dopo 5 s: una domanda partita in quell'istante trovava un Core che
stava chiudendo, e restava senza risposta — `transport RemoteProtocolError`. Misurato con il client del nodo contro un uvicorn vero, dietro
una rete finta di 30 ms: 67 domande perse su 80, fra 4,96 e 4,99 s di silenzio, e nessuna altrove. **Il caso è del nodo**: fra la domanda alla
navigazione e quella prima del primo gesto non parte niente verso il Core, e una pagina che ci mette 5 s ci arriva. **Adesso il client che
`open_node_client` apre lascia una connessione ferma da più di 2 s** (`IDLE_CONNECTION_SECONDS`), e la richiesta dopo ne apre un'altra.
**La regola è su tre numeri: quel limite più `QUESTION_SECONDS` sta sotto il tempo dopo cui il Core chiude, 2 + 2 < 5**, e un test li legge
dove vivono — il client che il nodo apre, la costante, il server che `ela serve` costruisce —, e diventa rosso se uno si muove e la
regola cade. Il secondo che avanza è per il viaggio: l'orologio del nodo parte quando la risposta arriva, quello del Core quando la manda.
Non cambiano `QUESTION_SECONDS`, il numero dei tentativi, il lato del Core. **Il `node.unanswered` del 2026-12-15 resta aperto**: questo
difetto può dare lo stesso codice, è compatibile con quel giorno e non lo prova.

**La storia della conformità** (la sedicesima, `the_stop_reaches_the_node_before_the_point`): il task è fermato dopo che il nodo ha
preso la lettura e prima del punto del tool; il tool chiede, il Core dice che il task è finito, e il tool non passa; la busta dice
`stopped`, e il Core scrive una fermata che non ha agito. L'altra metà è la quindicesima: chiesto e non fermato, la lettura gira.
I due kit della suite chiedono come un nodo vero.

### 3. Chi chiede, e dove (301 (a), (c); 307)

**La metà sul nodo di un tool è la domanda** — `QUESTION`, accanto a `ENVELOPE` (ADR 0054 §3) — **per un tool del browser che viaggia e
ha un punto**: un predicato, mai una lista a mano — il tool è del browser (la sua classe discende da quella dei tool del browser), la
sua capability viaggia (F7, ADR 0075 §2) e il tool dichiara un punto —, tenuto da un test a mondo chiuso su tutti i tool di produzione.
Oggi sono quattro: `browser.read`, `browser.act`, `browser.read_as_you`, `browser.act_as_you`. `fs.write`, `model.complete` e `voice.*`
viaggiano e restano `ENVELOPE`.

| Capability | Il punto qui | Il punto su un nodo |
|---|---|---|
| `browser.read` | `the navigation` | la domanda |
| `browser.act` | `the first gesture` | la domanda |
| `browser.read_as_you` | `the navigation` | la domanda |
| `browser.act_as_you` | `the first gesture` | la domanda |

**Prima della navigazione chiede l'adattatore del browser**, subito prima di `listen(NAVIGATION)`, dopo l'avvio di Chrome, il contesto,
il cancello e la prova: una domanda nel tool, prima di aprire, lascerebbe i secondi dell'avvio fra la risposta e l'ascolto. **Prima di
ogni gesto chiede il tool**, non solo del primo: il primo con il luogo del suo punto, gli altri con il nome del gesto che sta per
partire. **Senza risposta prima del primo gesto** `CoreUnanswered` esce dal tool com'è — niente è stato fatto — e la busta dice
`unanswered`; **dopo un gesto** `browser.act` chiude lo step da sé, con i gesti contati e il codice `node.unanswered`: nessun altro gesto
è seguito, e non è una fermata. **Una lettura che continua** chiede prima del primo uso della pagina, come sul Core ascolta lì.

### 4. I codici

I codici che i tool aggiungono a quelli che gli ADR di prima scrivono:

| Tool | Codici aggiunti |
|---|---|
| `browser.act` | `node.unanswered` |
| `browser.act_as_you` | `node.unanswered` |

`browser.upload` e `browser.upload_as_you`, che fanno gesti con lo stesso codice di `browser.act`, non lo aggiungono: non viaggiano.

***Aggiunto il 2026-12-23*** (la 354). I numeri che i tool aggiungono a quelli che gli ADR di prima scrivono:

| Tool | Numeri aggiunti, scritti dal nodo e assenti sul Core |
|---|---|
| `browser.act` | `questions`, `slowest_question_ms` |
| `browser.act_as_you` | `questions`, `slowest_question_ms` |
| `browser.read` | `questions`, `slowest_question_ms` |
| `browser.read_as_you` | `questions`, `slowest_question_ms` |

### 5. Il ciclo che non abbandona il suo tool (301 (f))

**Un Core che riparte a metà step**: la domanda non ha risposta (§2), e la busta resta al nodo e si consegna al ritorno. Perché sia
vero, **un battito o un rinnovo del ciclo che non trovano il Core non escono più dal ciclo lasciando il tool in corsa**: prima della
scadenza che il ciclo ha letto si richiede al rinnovo dopo, con la regola di oggi; passata quella scadenza si smette di chiedere e si
aspetta il tool, come al tetto. Il nodo è sequenziale, e la presa rifiuta un nodo con una presa viva: un secondo lavoro arriva solo dopo
la scadenza della prima assegnazione.

### 6. Le regole d'architettura

**La regola 58 si allarga** (`only-the-engine-raises-a-stop`): **sul nodo** l'evento della fermata di una chiamata si alza solo nella
risposta alla domanda — `_question` di `ela.node.stop`, e nessun'altra riga di quel modulo —; **per un nodo** la fine di un task si
legge in un posto solo — sotto `api` ed `executive` nessuno chiama `ended` fuori da `executive/assignments.py`, il modulo che compone
`stopped` —. **La regola 59** (`a-stop-arrives-per-call`) prende `NodeStop` fra i tipi della fermata: anche la fermata del nodo arriva
per chiamata. I casi negativi sono nella suite d'architettura.

### 7. Che cosa si perde rispetto al Core (301 (g); i doveri 1 e 10)

| Che cosa | Sul Core | Su un nodo |
|---|---|---|
| **un «ferma» mentre una navigazione è appesa** | la chiude | non la interrompe: finisce alla scadenza del tool, e nessun gesto parte dopo |
| **la finestra di una domanda** | quasi zero: l'evento è alzato dopo l'audit | un «ferma» scritto dopo che il Core ha composto la risposta, e prima del punto, non ferma quel punto: la durata di una domanda |
| **un'attesa di un elemento** | la mette in corsa con la fermata | non sente la fermata: finisce quando l'elemento compare, o alla scadenza con `element.missing` |
| **il punto di un risultato** | `PASSED` o `NOT_REACHED` | una busta `result` dice sempre «ha agito»: soltanto `stopped` e `unanswered` dicono «non ha agito» |

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0023** §10 — la forma unica degli errori ha una terza chiave, `stopped`, nel `409` di un rinnovo al tetto (§1).
- **ADR 0038** §4 — la busta ha cinque forme: `stopped` e `unanswered` accanto alle tre, ciascuna sola, da un tool che chiede (§2).
- **ADR 0054** §2, §3 — la regola 58 si allarga al lato del nodo e al lettore della fine (§6); la metà sul nodo ha un secondo
  valore, la domanda, per i quattro tool del browser che viaggiano (§3).

### Ciò che questo ADR dichiara e non risolve

- **Un nodo che mente** consegna «fermato prima del punto» o «il Core non ha risposto» dopo aver agito, o ignora `stopped`: la
  stessa fiducia del verdetto. **La promessa della fermata vale per un nodo su questo codice** (287).
