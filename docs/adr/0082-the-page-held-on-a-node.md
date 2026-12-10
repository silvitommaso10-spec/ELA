# 0082. La pagina tenuta su un nodo fra due step

- **Stato:** **Proposta** il **2026-12-10**, con il codice dello strato S4 di [M13.11](../milestones/M13.11.md) (le risposte 291–299 e
  318–322 del revisore), sul branch `m13.11-il-browser-sul-pc`. **Diventa Accettata con un commit suo, dopo la prova a mano passata
  sull'ultimo commit del branch** (217). Le sezioni arrivano con il codice che descrivono, una alla volta: ciò che è scritto qui è ciò che
  il codice del commit fa. La prima è la riparazione di [M13.10c](../milestones/M13.10c.md), che S4 vuole (319).
- **Data:** 2026-12-10
- **Riferimenti spec:** §19, §29, §33, §65
- **Milestone:** [M13.11](../milestones/M13.11.md), [M13.10c](../milestones/M13.10c.md)

## Contesto

Fino a M13.11 una catena di step del browser che continua sulla stessa pagina vive tutta sul Core: la stanza delle pagine
(`executive/pages.py`, ADR 0065 §3) tiene la pagina fra due step, e su un nodo ogni step apre e chiude la sua (ADR 0075 §6). Lo strato
S4 porta la pagina tenuta sul PC. **La stanza deve sapere quando ciò che il task aspetta è finito**, sul Core come su un nodo: la
domanda dello step che continua, poi il sì, poi il grant fino a che lo step gira.

## Decisione

### 1. Un sì non ancora speso non è una fine (319; M13.10c)

**Il grant di un sì nasce all'`execute` dopo il sì**, con l'id della sua domanda, e fra `ela task approve` e `ela task run` non c'è.
Fino a M13.11 la stanza leggeva quella finestra come «il grant non c'è più» e chiudeva la pagina — sul Core oggi, e su un nodo avrebbe
fatto fallire a caso lo step che continua —, contro ciò che ADR 0065 §3 dice («dopo il sì il grant finché lo step non gira»). **Ora la
stanza legge il grant della domanda, e nessun altro**: il grant il cui `approval_id` è quello dell'ultima domanda dello step che continua.
**Nessun grant: un sì non ancora speso**, che dura fino alla scadenza della sua domanda; **un grant revocato, o oltre la sua fine: una
fine**. «Finito» vuol dire revocato o scaduto, **mai speso**: gli usi non si leggono. Il grant di una domanda di prima non conta.

### 2. La pagina tenuta su un nodo (S4; 291–299, 318–320)

**La stanza del Core tiene le pagine di un nodo**: per un task, la macchina, l'assegnazione che ha lasciato la pagina, il posto che il
nodo ha detto e la prima accettazione. **La fine nominata** è ciò che il task aspetta, mai oltre la prima accettazione più il tetto
di una domanda (`MAX_APPROVAL_TTL`). **Le cinque fini**: la nominata; un no deciso; la fermata di ELA; l'annuncio del nodo; **la
presa** dello step che continua. **Nessuna fine per silenzio.** La stanza dimentica, e non chiude: la pagina è del nodo.

**Il piazzamento**: lo step che lascia la pagina va dove dicono i pesi; lo step che continua va dov'è la pagina, anche contro un nodo
che vincerebbe ai punti. **L'ordine** dice `leaves` e, per lo step che continua, `place` — ciò che la domanda ha mostrato, letto dalla
stanza alla presa, dopo la claim riuscita —. **La busta** dice `held`, il posto della pagina tenuta; **la consegna** lo accetta solo per
uno step che lascia la pagina, completato dopo il verdetto, in un task non finale, e risponde con `held`, `seconds` ed `ends_in` — la
fine come durata —; una replica legge la stanza. **Il rinnovo di un'assegnazione consegnata è una lettura della stanza**: nessuna
scrittura, e un no è un `200` con `held` falso; finché l'assegnazione dello step che continua è viva, dice sì. **Il ramo del
runner**, dopo `_stand`, prima di `_node`: uno step che continua una pagina che la stanza non tiene più fallisce con
`browser.no_page_to_continue`, e lo fa fallire l'executor. **Il segno della fermata**: l'intestazione `ELA-Stopping` sul `204` del
long poll. **L'annuncio** del nodo fa dimenticare le pagine tenute su di lui. **Sul nodo** lo step che continua verifica, subito dopo
la presa e prima del suo punto, che la pagina sia al posto dell'ordine: se si è spostata, `browser.page_moved`, e dov'è adesso
nell'`output`.

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `TaskPages` | §19 | async | `expected` |

I codici che i tool aggiungono a quelli che gli ADR di prima scrivono:

| Tool | Codici aggiunti |
|---|---|
| `browser.read` | `browser.page_moved` |
| `browser.act` | `browser.page_moved` |
| `browser.read_as_you` | `browser.page_moved` |
| `browser.act_as_you` | `browser.page_moved` |

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0065** §3 — un sì non ancora speso non è una fine, e il grant che conta è quello della domanda (§1).

### Ciò che questo ADR dichiara e non risolve

- **Un sì dato e mai speso** tiene la pagina fino alla scadenza della sua domanda — fino a un giorno, `DEFAULT_APPROVAL_TTL` —, come la
  domanda stessa la teneva prima del sì.
