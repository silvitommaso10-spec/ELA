# 0082. La pagina tenuta su un nodo fra due step

- **Stato:** **Proposta** il **2026-12-10**, con il codice dello strato S4 di [M13.11](../milestones/M13.11.md) (le risposte 291–299 e
  318–322 del revisore), sul branch `m13.11-il-browser-sul-pc`. **Diventa Accettata con un commit suo, dopo la prova a mano passata
  sull'ultimo commit del branch** (217). Le sezioni arrivano con il codice che descrivono, una alla volta: ciò che è scritto qui è ciò che
  il codice del commit fa. La prima è la riparazione di [M13.10c](../milestones/M13.10c.md), che S4 vuole (319).
  **Entra in `main` Proposta** (la 374, 2026-12-28): Tommaso ha rinviato la misura F e la prova a mano sul PC, e senza la prova passata non
  diventa Accettata. La prova si fa da `main`, il 6 gennaio 2027 o il primo giorno con il PC ([M13.11](../milestones/M13.11.md), la 373).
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
**Nessun grant: un sì non ancora speso**, che dura quanto durerà il suo grant, dalla risposta; **un grant revocato, o oltre la sua fine:
una fine**. «Finito» vuol dire revocato o scaduto, **mai speso**: gli usi non si leggono. Il grant di una domanda di prima non conta.

***Rivista il 2026-12-28*** (377): un sì non ancora speso durava «fino alla scadenza della sua domanda», un giorno. Da
[ADR 0090](0090-a-yes-that-really-expires.md) §1 il grant scade a `responded_at + ttl` anche se nasce dopo, e oltre quell'istante la
pagina aspettava un sì che non valeva più. **Ora la pagina si chiude lì.** La durata è `ELA_AUTHORIZATION_TTL_SECONDS`: la composizione dà
lo stesso valore, `settings.core.authorization_ttl`, alla stanza e all'executor che farà il grant, e la stanza non ne ha uno suo — senza,
non si costruisce —. **Vale nei due versi**: un sì dato poco prima della fine della sua domanda tiene la pagina oltre la domanda. Su un nodo il
tetto della fine nominata (§2) resta.

- **Uno step che continua una pagina, e il cui sì è scaduto, non viene richiesto: fallisce**, con `browser.no_page_to_continue`. La pagina
  è finita con il sì, e su una pagina che non c'è non si chiede (§2). È l'eccezione alla domanda che torna di ADR 0090 §1.
- **Se il `run` arriva dopo la fine del sì e prima che la stanza guardi l'orologio**, la stanza tiene ancora la pagina e il grant nasce già
  scaduto: la domanda torna, e dice perché. Succede dopo un sonno del Mac, per un minuto al più, o con una durata sotto il minuto. **Una fine
  passata non è una fine** (`ends_on`: nessuna), e la domanda nuova ha la sua durata intera (`_expiry`); la stanza ricomincia a tenere la
  pagina con lei.
- **Il nodo sa solo ciò che il suo ultimo rinnovo gli ha detto**: rinnova ogni metà di `seconds`, un minuto con i default, e alla fine che
  conosce chiude senza richiedere (§2). Due casi, rari, in cui la stanza del Core tiene una pagina che il nodo ha già chiuso: un sì dato dopo
  l'ultimo rinnovo prima della fine della domanda, e la domanda che torna dopo un sonno del Mac, quando il nodo sapeva già la fine del primo
  sì. **Lo step parte, il sì si spende, e lo step fallisce** con `browser.no_page_to_continue`, senza aver agito. Non è riparato.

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

**La domanda di uno step che continua su un nodo** (il punto 13, e i doveri 8 e 10 dell'avversario dopo la 322): `asserted` di
`ToolPort` riceve anche il task e la macchina, senza membri nuovi; nomina host e percorso della pagina tenuta lì, letti dalla stanza del
Core (`place_on`), e rifiuta con `browser.no_page_to_continue` se la stanza non tiene una pagina del task su quella macchina. La sua
frase è sua — dov'è la pagina l'ha detto il nodo, e il nodo lo verifica prima di agire (`UNSEEN_HELD_PAGE`) —, e **la domanda scade non
oltre la fine nominata** (il punto 3). **Il profilo per macchina**: una pagina che un altro task tiene sul profilo di quella macchina
rifiuta prima della domanda con `browser.profile_busy`; quella del Core si legge per il Core, e una pagina tenuta sul profilo di un nodo
non occupa il suo.

**Dove e fino a quando, sulle superfici** (il punto 13; 293, 318): l'elenco di chi aspetta (`GET /browser`, la console, `ela browser
status`) nomina la macchina — il nome del nodo e l'inizio del suo id, le parole del `machine` della domanda —; `GET /tasks/{id}` dice
`page` — la macchina e la fine nominata, oppure «in uso» dopo la presa, senza una fine —, e così `ela task show` e la console.

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `TaskPages` | §19 | async | `expected`, `place_on` |

**Le storie della conformità** (dalla diciassettesima alla ventitreesima): `a_page_held_on_the_node_is_continued_on_there`,
`the_node_lies_about_a_page_held`, `the_node_restarts_between_two_steps`, `a_delivery_after_the_task_ended_holds_no_page`,
`the_core_restarts_with_a_page_held`, `a_page_held_past_its_end_is_let_go`, `the_stop_of_ela_says_to_close_the_pages_held`. I tre
kit della suite le recitano tutte.

**La stanza del nodo** (`NodePages`, nella composizione del nodo: il pacchetto del nodo importa quel modulo) chiude dal lato sicuro e
in nessun altro caso: un no della consegna o del rinnovo, un `404` o un `410`, la fine nominata — sul suo orologio monotono, contata
dall'ultima `ends_in` —, il segno della fermata, la fine del nodo, un «held» non accettato entro la scadenza del suo lavoro, la morte
del rinnovatore. **Rinnova a metà di `seconds`, mai oltre la fine.** **All'ordine dello step che continua la pagina esce dalla
tenuta e il rinnovatore si ferma, senza un `await` in mezzo; la presa dà sempre la pagina**, e lo step verifica dov'è. **Il nodo che
tiene una pagina non esce** finché la sua fine non passa. **La regola 53**: sotto `ela.node` nessun `timedelta` e nessun
`expires_at=`; la fine di una tenuta il nodo non la costruisce, la riceve come una durata. ***Precisata il 2026-12-11***: il controllo
è lo stesso e **legge anche la stanza del nodo** (`NodePages`, nella composizione del nodo), che è codice del nodo; **i posti che
confrontano l'ora con la fine nominata** sono nominati a mondo chiuso da `tests/architecture/test_the_node_keeps_one_end.py` —
`NodePages.holding`, `NodePages.lapsed`, `NodePages._renewing` —. **La regola 51** prende con la data le due chiavi nuove dell'ordine,
`leaves` e `place`, composte solo nel compositore dell'ordine; `place` torna solo alla macchina che tiene la pagina.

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

- **ADR 0017** §6 — uno step che continua una pagina che la stanza non tiene più non è un'attesa (§2).
- **ADR 0019** §5, §9 — il ramo del runner, uno step avviato senza nodo e fallito dall'executor (§2).
- **ADR 0038** §4, §9, §11, §12 — `held` nella busta; il rinnovo di una consegnata è una lettura; `leaves`, `place` e il segno del
  `204`; una replica non registra una tenuta (§2).
- **ADR 0039** §5 — il nodo tiene una fine sola, nominata dal Core come una durata (§2).
- **ADR 0065** §3 — un sì non ancora speso non è una fine, e il grant che conta è quello della domanda (§1); la stanza tiene le pagine
  di un nodo, e «dov'è adesso», per un nodo, è «verificato dal nodo alla presa» (§2).
- **ADR 0075** §2, §6 — la stanza di un nodo tiene le pagine, e il rifiuto della catena di pagine cade; resta quello dei figli di una
  sessione (§2).
- **ADR 0090** §1 — la domanda non torna per uno step che continua una pagina: la pagina finisce con il sì, e lo step fallisce (§1).

### Ciò che questo ADR dichiara e non risolve

- **Un sì dato e mai speso** tiene la pagina finché vale — un'ora dalla risposta, con i default —. ***Rivista il 2026-12-28*** (377):
  diceva fino alla scadenza della sua domanda, un giorno.
- **La domanda che torna nella finestra di §1** può scadere dopo il tetto della pagina, se la prima accettazione è di quasi sette giorni
  prima: un sì dato dopo il tetto trova la pagina finita, e lo step fallisce.
- **Con il Core irraggiungibile la pagina resta aperta sul PC fino alla fine nominata**; con un Core ucciso, fino al suo ritorno o alla
  fine — sette giorni al più dalla prima accettazione, senza una domanda —. **Una chiusura decisa dal Core arriva alla pagina entro metà
  del TTL.** **Il segno del `204` arriva solo a un nodo che è nel long poll.**
- **Il nodo verifica alla presa host e percorso**, e nient'altro: non la query, il frammento, i parametri dopo «;», né lo stato della
  pagina allo stesso indirizzo; e non a ogni gesto.
- **Tre chiusure del nodo onesto lasciano una tenuta sul Core** fino alla fine o all'annuncio; **l'annuncio toglie il sì speso solo a un
  nodo riavviato prima che lo step che continua sia assegnato**; **un nodo che dorme** tiene la pagina oltre la fine per la durata del
  sonno; **un nodo che mente su «tenuta»** è lo stesso nodo a cui il Core affida il verdetto.
