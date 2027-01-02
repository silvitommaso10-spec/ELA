# 0091. Il caso peggiore vero: una chiamata prenota ciò che porta, e la prima fatturata oltre il suo conto riporta ELA alla finestra

- **Stato:** Proposta il **2026-12-29**, con l'implementazione di M14.1d sul branch `m14.1d-il-caso-peggiore-vero`, dalla SPEC
  approvata dal revisore il 2026-12-27 (decisioni 1–49) e dal blocco del 2026-12-29 (50–62), in `docs/milestones/M14.1d.md`.
  Diventa Accettata con un commit suo quando la prova a mano della sezione 42 di `docs/GETTING_STARTED.md` è passata tutta: la parte
  del Mac, prima del merge, e la chiamata dal PC, dal 6 gennaio 2027. **Entra in `main` Proposta** (la 58).
  ***Annotato il 2026-12-30***: **la parte del Mac è passata** quel giorno, a `061ca12`, con tre chiamate vere per 0,0010852 $; i numeri sono in §5,
  l'esito in `docs/milestones/M14.1d.md`. **Mancano la chiamata dal PC e [M14.1e](../milestones/M14.1e.md)**, e fino ad allora resta Proposta.
  ***Annotato il 2027-01-02***: il codice di M14.1e c'è, ed è §12. **Resta Proposta**: aspetta la chiamata dal PC e [M7.1c](../milestones/M7.1c.md).
- **Data:** 2026-12-29
- **Riferimenti spec:** §30, §33, §57
- **Milestone:** [M14.1d](../milestones/M14.1d.md), e §12 di [M14.1e](../milestones/M14.1e.md)

## Contesto

Prima di una chiamata ELA prenota il **caso peggiore**, e fino a M14.1d l'ingresso di quel caso era la finestra intera del modello
meno l'uscita (ADR 0057 §2): l'unico limite dell'ingresso che il fornitore scrive. Se l'esito non si sa, la prenotazione resta fino a
fine mese. Una chiamata a Sonnet da un centesimo, persa, teneva fermi 2,03 $; una a Opus 4,07 $. La memoria farà molte chiamate al
giorno, e ne sarebbero bastate poche perse per fermare ELA. ADR 0057 §2 lo dichiarava, e diceva come rivederlo: i token d'ingresso
veri, confrontati con i byte dell'input che li ha fatti.

E una chiamata che spende, **rifiutata perché il permesso era scaduto** fra la prenotazione e l'azione, lasciava aperta la sua
prenotazione, anche se l'esito si sa: non è partito niente. ADR 0090 §4 lo aveva messo in conto qui, con il rifiuto che non diceva
perché.

**Due cose non cambiano**: la regola «speso + prenotato + caso peggiore ≤ tetto», e che il caso peggiore è un limite e mai una stima.

## Decisione

### 1. L'ingresso è il più piccolo di due numeri

```
ingresso = min(finestra − max_tokens, T + M)
```

**T** sono i byte che la chiamata porta (§2), **M** un margine fisso. L'uscita è il `max_tokens` del payload, come prima; l'importo è la
formula di ADR 0057 §2, e la fascia di Haiku si sceglie su quell'ingresso (ADR 0061 §4): una chiamata breve sta nella fascia bassa.

**Il fornitore non scrive che un testo non dia mai più token dei suoi byte.** Non lo ha visto smentire nessuna misura di ELA (§5) né un
suo esempio, ma è un limite che si crede e non uno che si legge: per questo ogni esito lo controlla (§6), e la prima chiamata che lo
passa riporta ELA alla finestra. Il conteggio dei token del fornitore resta rifiutato, per le ragioni di ADR 0057: un'altra uscita del
contenuto, e un nodo non avrebbe niente con cui confrontarlo.

### 2. I byte, nella forma più lunga, e il margine

**T sono i byte UTF-8 del corpo scritto come lo scrive l'SDK**, senza spazi e con ogni carattere com'è, nella più lunga di cinque forme:
com'è, NFC, NFD, NFKC e NFKD. Un fornitore che normalizzasse ciò che legge leggerebbe più byte di quelli mandati: «ﷺ» sono tre byte, e
trentatré in NFKC. La forma com'è è una delle cinque, quindi T non è mai meno dei byte mandati: lo tiene un test con l'SDK vero su un
trasporto finto.

**M è 1024 token**, `MARGIN_TOKENS`, uguale per ogni modello. Copre ciò che il fornitore aggiunge di suo al testo di una chiamata. La voce
più grande della sua tabella per Haiku 5.5 è 406 token, uno strumento imposto, che ELA non manda; per gli strumenti come ELA li manda è 286.
**Con il pensiero aggiunge un prompt di sistema di cui non dice la misura.** Il margine costa 0,002 $ su Sonnet e 0,004 $ su Opus. **La
tabella di M si rilegge quando si rilegge il listino** (ADR 0086 §1).

### 3. Un mondo chiuso

Il conto vale se **ogni chiave dell'involucro, ogni tipo di blocco e ogni nome di `anthropic-beta` è nell'elenco di
`ela.providers.anthropic.counting`**, ed è testo. `input` e `input_schema` sono JSON libero, contato in T. Un'immagine, un documento, uno
strumento del fornitore, una chiave o un beta mai visti possono costare token che nei byte non ci sono: **ciò che non è nell'elenco si
pesa sulla finestra**, e non è un errore. Così un blocco del pensiero fuori da una sessione (§7).

L'elenco è ciò che ELA manda e ciò che scrive il Claude Code del lock al 2026-12-29, 2.1.358: un binario nuovo che scrive una chiave nuova
torna alla finestra da sé, finché qualcuno la legge e la aggiunge.
*Dal 2026-12-30: e così un campo nuovo nelle risposte del fornitore, senza un binario nuovo («Ciò che questo ADR dichiara e non risolve»).*
*Dal 2027-01-02 (M14.1e): ciò che non è nell'elenco si pesa sulla finestra e si nomina (§12).*

### 4. Una funzione sola

**`weigh`, in `counting.py`, pesa ogni chiamata**: il provider per quella che manderebbe, il gateway per quella di una sessione. Chi la
pesasse in un altro modo prenoterebbe un altro numero. È la **regola di architettura 83**, `a-call-is-weighed-in-one-place`: `worst_cost`
non si importa e non si legge fuori da quel modulo, e in `ela.providers` nessun altro costruisce un `WorstCase`.

Restituisce **due importi**, `WorstCases`: quello contato e quello della finestra. Il tipo non si salva e non viaggia; ciò che si scrive e
ciò che un nodo riceve resta un `WorstCase`, che non cambia forma. Nessuna migrazione.
*Dal 2027-01-02 (M14.1e) porta anche, quando i due sono lo stesso, perché (§12).*

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `Gestures` | §19, §27 | async | `chosen` |

E tre membri cambiano ciò che dicono: `ToolPort.worst_case` e `ModelProvider.worst_case` restituiscono `WorstCases`, e
`ModelGateway.worst` prende anche il corpo, i beta e ciò che la sessione ha già scritto, e restituisce `WorstCases`. Di ciò che i port
portano, `SessionTally` ha in più `input_minus_weighed_max` (§7), e `Guided` non ha più `one_call` (§9).

### 5. Un modello si conta solo se è stato misurato

`Model.measured_on` è il giorno in cui una chiamata vera a quel modello è stata confrontata con i suoi byte. **Non ha un default**: chi
aggiunge un modello sceglie. `None`, o un giorno prima di `COUNTED_SINCE` (§6), è la finestra. Una data nel codice vuole la sua riga qui,
con il rapporto fino a 0,8: lo tiene `tests/docs/test_adr_true_worst_case.py`.

| Modello | Misurato il | Chiamate | Token su byte, al più | Byte dei corpi |
|---|---|---|---|---|
| `claude-opus-5-6` | 2026-12-29 | 2 | 0,3949 | 22287 |
| `claude-sonnet-5-6` | 2026-12-29 | 5 | 0,3025 | 270–324 |
| `claude-haiku-5-5` | 2026-12-29 | 57 | 0,4686 | 144–64419 |

Sono le chiamate nel database di ELA lette il 2026-12-29 con la misura di M14.1d, quelle da ottobre e quelle della prova di M14.8; prima di
leggerne i numeri la regola era scritta (`docs/milestones/M14.1d.md`).
**La misura non smentisce il limite, e non lo dimostra**:

- **quelle di Sonnet sono cinque, tutte corte**: fra 270 e 324 byte. Le due di Opus sono lo stesso piano, due volte;
- **il corpo di `model.complete` è quello di allora**, `effort` compreso;
- **quello di una sessione è cambiato**: le chiamate di Haiku in sessione sono di ottobre, con il Claude Code di allora. Quello del lock al
  2026-12-29 scrive due chiavi in più, `thinking` e `context_management`, e un beta in più, e il suo primo corpo è di 161 byte più lungo. Per
  le pagine del fornitore, lette quel giorno, non aggiungono niente da fatturare: `adaptive` è come non scriverlo, per un modello che pensa da
  sé, e `clear_thinking` al più toglie. Ma **al 2026-12-29 nessuna chiamata vera di quella forma è stata misurata**: la prima è quella della
  prova della sezione 42.

Per questo c'è il controllo.

***Annotato il 2026-12-30***, dalla parte del Mac della prova della sezione 42, a `061ca12`. La tabella non cambia: nessun rapporto di quel giorno
supera quello del suo modello.

- **Sonnet 5.6, dal Mac**: 30 token d'ingresso su 177 byte, 0,1695 token per byte; contati 1202.
- **Una sessione su Haiku 5.5, la prima misurata con il corpo di Claude Code 2.1.358**, due chiamate:
  - la prima: 1521 token su 4323 byte, 0,3518 token per byte; contati 5347;
  - la seconda: 2026 token su 5999 byte, 0,3377 token per byte; contati almeno 7098, cioè i byte, il margine e i 75 token d'uscita della prima (il
    file della prova non scrive il conto di ogni chiamata);
  - `input_minus_weighed_max` è −3826: la più vicina al suo conto è la prima.

**Resta non misurato**: Sonnet da un nodo su Windows, che entra con il commit che accetta questo ADR; Sonnet oltre i 324 byte; con il corpo di
2.1.358, una sessione che legge pagine lunghe — questa ne ha letta una sola, breve, e i corpi fino a 64419 byte sono di ottobre — e una con il
profilo. Il file non dice se la seconda chiamata portava un blocco del pensiero.

### 6. Il controllo: la prima chiamata oltre il suo conto riporta alla finestra

**Lo dicono le righe che ci sono già.** La `STARTED` porta l'ingresso prenotato; l'esito, quello fatturato, con i token letti dalla cache.
Se il secondo supera il primo, il limite era falso. `SpendingGate.counted` guarda ogni esito **prima** che sia scritto, quello del Core e
quello consegnato da un nodo; all'avvio, prima di `recover`, il cancello legge le righe del passato una volta, mese per mese. Una
prenotazione non costa di più con gli anni; l'avvio sì, 0,7 secondi per ogni anno pieno, misurati il 2026-12-27.

**Il cancello del Core sceglie**, per ogni chiamata e in un posto solo, `SpendingGate.choose`: il contato, o la finestra se una chiamata ha
passato il suo conto. Finché non ha letto il passato sceglie la finestra (§33).
*Dal 2027-01-02 (M14.1e) con l'importo dà la ragione, in una risposta sola (§12), e la frase non dice più che quella chiamata era contata: dice «than it was
weighed at», qui e nella riga `window` di `ela spend`.*

- **Torna alla finestra ogni modello**, non quello solo: la formula è una. ELA non si ferma: è il comportamento di prima.
- **E lo è anche per le sessioni con un costo massimo sotto il caso peggiore della finestra**, che prima di M14.1d non si potevano chiedere:
  una già aperta si ferma alla chiamata dopo, con `guided.cost`; una non ancora partita non parte, nemmeno con un sì già dato o sotto una
  policy, e quel sì è speso.
- **Non si dimentica a fine mese né con un riavvio**: si guardano le righe da **`COUNTED_SINCE`**, il 2026-12-27, un giorno UTC scritto nel
  codice, compreso.
- **Si riarma solo con un commit** che ripara il conto, porta `COUNTED_SINCE` al giorno dopo l'ultima riga che lo ha passato — il cancello dice
  la prima, e una chiamata già in volo può passarlo dopo —, e rimisura i modelli da lì.
- **Un ordine già preso da un nodo tiene il suo importo; un'offerta non ancora presa si prenota, quando un nodo la prende, sulla finestra.**
- **Un sì già dato vale**: i suoi importi erano di quell'istante, e il cancello guarda di nuovo prima di prenotare (ADR 0057 §6).

**Ciò che il controllo non vede**: ogni chiamata dall'esito ignoto — un tempo finito, un errore del server, uno stream interrotto —, e ogni
chiamata o sessione caduta prima della sua riga. Lì l'ingresso fatturato non è scritto da nessuna parte, e la prenotazione resta.

**Un testo con caratteri nati dopo Unicode 15** si normalizza secondo il Python di chi conta: 3.12 ha le tabelle di Unicode 15, e un
fornitore con tabelle più nuove potrebbe leggere più byte. Il margine li copre finché sono pochi, e il controllo li vede.

### 7. Una sessione guidata si pesa chiamata per chiamata

- **Il gateway pesa ogni chiamata sul corpo che il binario ha scritto**; T conta anche i byte com'erano arrivati, se sono di più, perché il
  corpo parte com'è arrivato.
- **Si aggiungono i token d'uscita di tutte le chiamate che la sessione ha già fatto** — di una in volo o dall'esito ignoto, il suo
  `max_tokens`. È per il pensiero: torna nella chiamata dopo come un riassunto, e il fornitore lo fattura «at the length of the full
  thinking, not of its summary». I byte non lo limitano; quelle uscite sì. Solo qui un blocco `thinking` è nell'elenco di §3.
- **Il controllo confronta ogni chiamata con il suo peso, mai la somma con la prenotazione**: la `STARTED` di una sessione porta l'ingresso di
  una chiamata, e il suo esito la somma di tutte. Il massimo di «ingresso fatturato meno ingresso pesato» va nel risultato,
  **`input_minus_weighed_max`**, e non nell'audit. `input_minus_bytes_max` di ADR 0060 §11 non bastava: T supera i byte.
- **Dopo una chiamata oltre il suo conto la sessione pesa le altre sulla finestra**, prima ancora che la riga sia scritta.
- **`guided.cap_below_one_call`** confronta il costo massimo con la chiamata più leggera che la sessione può fare: le istruzioni di ELA, i
  nomi e le descrizioni dei suoi strumenti, la frase. Gli schemi no: scritti come testo le loro virgolette peserebbero doppio. Il corpo del
  binario porta quelle parole intere e non è mai più corto: misurato il 2026-12-29 con quello di `claude-agent-sdk` 0.2.205 e una frase di
  una riga, il primo fa 4302 byte contro 2559, e 5711 contro 3560 con il profilo; lo tiene un test che lancia il binario vero.
  Su Haiku il costo massimo più piccolo che si può chiedere va da 0,516384 $ a circa mezzo centesimo. **È un limite inferiore, e non promette
  che una chiamata parta**: un costo massimo appena sopra supera il controllo, e la sessione si ferma alla prima chiamata senza spendere.
  **Quando ELA è tornata alla finestra torna anche quel minimo**, e il rifiuto dice perché. *Dal 2027-01-02 (M14.1e) lo dice ogni volta che quella
  chiamata è pesata sulla finestra, e così `guided.cost` (§12).*

### 8. Un rifiuto chiude la sua prenotazione, e dice perché

Il tool ricontrolla la decisione quando parte (ADR 0005 §5): se nel frattempo è scaduta, rifiuta, e non è partito niente. **Se la `STARTED`
porta un caso peggiore, l'executor scrive la riga che la chiude**, nella forma di una fermata prima del punto (ADR 0054 §4): `CANCELLED`,
errore `tool.refused`, `usage` con `sent` falso. Il libro la conta zero. **Nessun `TOOL_EXECUTED`**: il tool non è girato. Per un tool che non
spende non c'è nessuna riga in più.

**Prima la riga, poi `fail_step`**; da un nodo, `DELIVERED` per ultimo. L'id di una consegna è deterministico, e una busta ripetuta non
riscrive niente. Dopo un crash fra la riga e `fail_step` la ripresa trova la riga e chiude lo step con `tool.refused`, senza rieseguire e senza
scrivere un `TOOL_EXECUTED`. L'ordine inverso lascerebbe aperta la prenotazione per sempre: su uno step `FAILED` non ripassa nessuno. **Un crash
prima della riga resta com'era**, `execution.interrupted`: è vero.

**La ragione**, per ogni tool, con l'orologio che ha contato:

> the permission for this call, good until 2026-12-27T15:00:00+00:00, had expired by the Core's clock before model-complete started:
> nothing was done

e da un nodo «by the clock of node `<id>`», perché può essere avanti (ADR 0048 §14). **Il nodo non manda un campo nuovo**: il Core sa la
ragione perché un tool rifiuta solo per `check_decision`, e gli altri suoi due motivi non arrivano a un nodo — un'offerta porta solo una
decisione `ALLOWED`, e l'ordine la sua capability. È la **regola di architettura 84**, `only-one-function-refuses-a-decision`: solo quella
funzione solleva `NotAllowedError`, salvo i finti di `ela.testing`.

### 9. Ciò che si legge

- **La domanda di una chiamata** è quella di ADR 0057 §8, con i numeri di §1. **Quella di una sessione** dice quanto può costare in tutto, e
  che cosa la tiene lì:

  > 0.1 USD for the whole session, claude-haiku-5-5, up to 8192 tokens out per call; a call leaves only if the most it can cost fits in what
  > is left

- **La policy di una sessione dice lo stesso**, e la riga «one call» esce dall'anteprima, dalla CLI e dalla console: una chiamata non ha più
  un importo solo.
- **`ela spend` ha una riga in più, `window`, solo quando il limite è stato smentito**: da quando, per una chiamata a quale modello, di quanti
  token. `GET /spend` porta `overrun`, `null` di solito.
- **Il nodo confronta il più basso dei suoi due importi** con quello che il Core ha prenotato, qualunque dei due sia. Un nodo con un
  `max_tokens` o una rotta diversi, o con un Python dall'Unicode più nuovo, può contare di più: rifiuta senza spendere, come prima. **Un PC
  rimasto al codice di prima conta la finestra e rifiuta ogni chiamata**: il Mac e il PC prendono lo stesso commit lo stesso giorno.

### 10. Quanto cambia, e quanto si può sforare

| Chiamata | Ingresso contato | Uscita | Contato | Finestra |
|---|---|---|---|---|
| `docs/examples/ask-model.json`, su `claude-opus-5-6` | 1221 | 4096 | 0,086804 $ | 4,065536 $ |
| `docs/examples/ask-model-balanced.json`, su `claude-sonnet-5-6` | 1202 | 4096 | 0,043364 $ | 2,032768 $ |
| `docs/examples/ask-model-routine.json`, su `claude-haiku-5-5` | 1204 | 4096 | 0,0021684 $ | 0,508192 $ |
| `docs/examples/ask-model-long.json`, su `claude-haiku-5-5` | 1345 | 8192 | 0,0042305 $ | 0,516384 $ |
| la prima chiamata di una sessione, un corpo di 4302 byte, su `claude-haiku-5-5` | 5326 | 8192 | 0,0046286 $ | 0,516384 $ |
| un piano con il catalogo del 2026-12-29, un corpo di 26954 byte, su `claude-opus-5-6` | 27978 | 16384 | 0,439592 $ | 4,262144 $ |

Il piano cresce con il catalogo: la SPEC, due giorni prima e con le capability di allora, scriveva 22229 byte e 0,420692 $.

**Se il limite fosse falso si potrebbe sforare**, per ogni chiamata già prenotata, della differenza fra le due colonne: al più 3,98 $ una chiamata
a Opus, 3,82 $ un piano, 1,99 $ una chiamata a Sonnet, 0,51 $ una a Haiku. E sotto un tetto di 50 $ stanno in volo insieme 113 piani invece di
11: 432 $ di troppo, **sulla carta**, prima che il primo esito torni a dirlo. Di chiamate brevi ne starebbero molte di più, e lì il tetto da solo
non dice quanto si può sforare. **La spesa vera la ferma il limite mensile dell'organizzazione nella console**, il
secondo tetto di ADR 0057 §1, **se c'è**: ELA non lo legge, e il primo passo della prova della sezione 42 lo fa guardare.
*Guardato da Tommaso il 2026-12-30: c'è.*

### 11. Una connessione mai fatta non ha speso niente

ADR 0057 §10 tiene il caso peggiore di una chiamata la cui connessione è caduta: può essere arrivata, ed essere stata pagata. **Una
connessione mai fatta è un'altra cosa**: nessun byte della richiesta ha lasciato la macchina. L'SDK le confonde — `APIConnectionError` per tutte
e due, `APITimeoutError` anche per il tempo finito mentre si connetteva —, ma l'eccezione del trasporto resta sotto la sua, e quella le
distingue. **`ConnectError` e `ConnectTimeout` chiudono la prenotazione a zero**, `sent` falso, nel provider e nel gateway. Nel provider il codice resta
`provider.unreachable` o `provider.timeout`, e **niente si ritenta**: chi ha chiesto decide se aspettare la rete. Nel gateway la risposta è un
`502`, che per `ConnectError` c'era già e per `ConnectTimeout` prende il posto di un `504` dall'esito ignoto; il Claude Code della sessione può
ritentare, e ogni tentativo ripassa dal bilancio.

Se il primo tentativo ha avuto un `429` e il secondo non ha fatto la connessione, la chiamata è partita, ed è costata zero: il `429` è un rifiuto
prima di eseguire. **Ogni altro errore del trasporto resta com'era**: un errore di lettura, una connessione chiusa dal server, un tempo finito
dopo la connessione hanno un esito che nessuno sa.

### 12. Una chiamata pesata sulla finestra dice perché

***Dal 2027-01-02***, con [M14.1e](../milestones/M14.1e.md) (blocchi 1–12, 13–25 e 26–31 del revisore). Un rifiuto nato da quel peso diceva solo i numeri: chi
leggeva vedeva una chiamata cara, e non che ELA aveva smesso di contare. Adesso la frase di prima ha un seguito:

> the call does not fit: spent 0.00002 + in flight 0 + its worst case 0.516384 > the session's 0.05 USD; the call is weighed on the whole window of
> its model, because ELA does not know the key "citations" of a "text" block

**Chi decide il peso è chi lo spiega**, con la stessa struttura:

- **le forme dell'elenco di §3 rispondono con ciò che non conoscono**, e una forma conosciuta è una che non ha trovato niente da nominare. L'elenco resta
  uno, e nessuna forma è entrata o uscita;
- **`WorstCases.uncounted`** è ciò che viene dopo «because», e lo scrive chi pesa una chiamata: c'è se e solo se i due importi sono lo stesso. Una sessione intera ha
  un importo solo e nessuna ragione: lì nessuno ha pesato una chiamata;
- **`SpendingGate.choose` dà l'importo e la ragione insieme**, e scrive lui l'attacco, in un posto solo.

**Una ragione sola, la prima che vale.** L'ordine è una decisione: prima ciò che vale per ogni chiamata, poi ciò che è di questa.

| Il caso | La ragione, dopo «the call is weighed on the whole window of its model, because» |
|---|---|
| ELA è tornata alla finestra (§6) | al posto dell'attacco, la frase che M14.1d diceva già prima del lancio, e che manda a `ela spend`: «since `<istante>` every call is weighed on the whole window of its model, because a call to `<modello>` took `<token>` input tokens more than it was weighed at (ela spend)» |
| una chiamata di questa sessione ha preso più token di quanti ne pesava (§7) | «an earlier call of this session took more input tokens than it was weighed at» |
| il cancello non ha ancora letto il passato | «ELA has not read yet whether a call took more input tokens than it was weighed at» |
| il modello non è misurato da `COUNTED_SINCE` (§5) | «ELA has no measure of claude-haiku-5-5 since 2026-12-27» |
| un beta che non è nell'elenco | «ELA does not know the beta "zz"» |
| una forma che non è nell'elenco | «ELA does not know the key "zz" of the call», e così un tipo, una chiave che manca, la forma di una chiave |
| la chiamata, contata, è lunga quanto la finestra o di più | «it is counted at `<token>` input tokens, and the window leaves `<token>`»: **non è una forma sconosciuta** |
| chi l'ha pesata non ha detto perché | «whoever weighed it did not say why»: nessun fornitore di oggi ci arriva (§33) |

**Di una chiamata che ha preso più del suo peso non si dice che era contata.** Il fornitore accetta un'entrata e un `max_tokens` che insieme passano la finestra: anche
una chiamata già pesata sulla finestra, che nessuno ha contato, può prenderne di più, e riporta indietro ELA come le altre. I primi tre casi hanno una parola sola,
«than it was weighed at», e così la riga `window` di `ela spend`, che dal 2026-12-29 diceva «than its counted limit».

**Dove non c'è una finestra non c'è una ragione.** Una chiamata contata davvero che non ci sta perché è cara dice la frase di prima, byte per byte. **La
prenotazione di una sessione intera non ne ha mai una**, in nessun caso: il suo importo è il costo massimo che ha deciso chi ha detto sì, e il cancello la
riconosce da `per_call`, non dai due importi uguali.

**Un nome è un testo di qualcun altro.** Nella ragione entra il nome di una chiave, di un tipo o di un beta, **mai un valore**; di una chiave che ELA conosce con
un valore di un'altra forma si nomina la chiave. Dentro `input` e `input_schema` non si guarda: non ne esce nemmeno una chiave. Il nome si scrive com'è in JSON con
soli caratteri ASCII: un carattere che comanda un terminale, comincia una riga o non è testo diventa innocuo **dove il nome nasce**, perché la riga di comando
stampa una ragione com'è. Ne entrano al più 64 caratteri, e se è più lungo la frase lo dice: la ragione sta nel registro, che non si cancella.

**Chi la porta**: `guided.cost` e `guided.cap_below_one_call`, e **il rifiuto del tetto del mese**, `spending.over_cap`, prima della domanda e dopo il sì. È lo stesso
cancello, e una ragione già in mano non si butta. Il payload dell'audit non cambia: la ragione sta nella frase.

## Alternative considerate

- **Il conteggio dei token del fornitore**, prima di ogni chiamata: ADR 0057 l'ha rifiutato, e resta rifiutato.
- **Un rapporto misurato invece dei byte**, per esempio mezzo token per byte: la misura arriva a 0,4686, e un limite così sarebbe una stima. I
  byte costano poco di più: per una chiamata breve l'importo lo fa l'uscita.
- **Solo i byte com'è il testo**, senza le altre quattro forme: un fornitore che normalizza basterebbe a renderlo falso con testo ordinario.
- **Rifiutare ciò che non è nell'elenco** di §3 invece di pesarlo sulla finestra: una chiave nuova del binario fermerebbe ogni sessione, e non
  solo quelle con un costo massimo sotto il caso peggiore della finestra.
- **Un tetto più basso per la prenotazione di una chiamata persa**, o liberarla dopo qualche ora: una chiamata dall'esito ignoto può essere stata
  pagata, e il caso peggiore deve restare un limite (ADR 0057 §10).
- **Tornare alla finestra per il solo modello che ha sforato**: il conto è la stessa formula per tutti, e un numero falso su uno è un dubbio su
  ogni altro.
- **Fermare ELA** alla prima chiamata oltre il conto: la finestra è un limite che regge, ed ELA c'è vissuta da M14.1.
- **Un campo nuovo nella busta del nodo**, con la ragione del rifiuto: un PC avanti al Mac si vedrebbe rifiutare una consegna, e il Core la sa già.
- **`fail_step` prima della riga**, come ogni altro esito: §8.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice, con la sezione di questo
ADR a cui guardare.

- **ADR 0013** §7 — «`NotAllowedError` è un rifiuto prima di agire: nessun `TOOL_EXECUTED`, `fail_step` con `tool.refused`» resta vero, e una chiamata che spende riceve la riga che chiude la sua prenotazione (§8).
- **ADR 0015** §5 — la ripresa trova anche la riga di un rifiuto, e chiude lo step senza scrivere il `TOOL_EXECUTED` che manca (§8).
- **ADR 0021** §12 — un esito in più: il rifiuto di una chiamata che spende, con la `STARTED` e la riga che la chiude (§8).
- **ADR 0038** §4, §12, §19 — un `refused` che spende ha un risultato nello store; l'ordine è `results.add` → `fail_step` → `DELIVERED`; e la finestra A10 non lascia più una prenotazione aperta (§8).
- **ADR 0054** §4 — la forma `CANCELLED` di uno step che non ha agito vale anche per un rifiuto in un task vivo, dove lo step fallisce (§8).
- **ADR 0057** §2, §6, §8, §9, §10 — l'ingresso del caso peggiore è il più piccolo fra la finestra e ciò che la chiamata porta (§1), e la misura per rivederlo è fatta (§5); il cancello sceglie fra i due, e il nodo confronta il suo più basso (§6, §9); la domanda e `ela spend` dicono ciò che è in §9; una connessione mai fatta chiude la prenotazione a zero (§11).
- **ADR 0058** §2 — una pianificazione prenota ciò che porta: 0,439592 $ con il catalogo del 2026-12-29 (§10).
- **ADR 0060** §1, §2, §11 — la frase del caso peggiore di una sessione (§9); il minimo sotto cui il costo massimo è rifiutato, e il peso di ogni chiamata sul suo corpo (§7); il risultato porta anche `input_minus_weighed_max` (§7). *Dal 2027-01-02 (M14.1e)*: §2 — la riga di `guided.cost` resta vera, e la sua ragione dice perché la chiamata è pesata sulla finestra, quando lo è (§12).
- **ADR 0061** §4, §5 — «Nessun limite preso dalla richiesta»: ora c'è, e la fascia si sceglie su quell'ingresso (§1); `request_bytes` è `None` anche per una connessione mai fatta (§11).
- **ADR 0062** §7 — l'anteprima di una policy di sessione non nomina più il caso peggiore di una chiamata, e un tetto di costo di 0,05 $ su Haiku si può chiedere (§7, §9).
- **ADR 0067** §2 — quei casi peggiori sono quelli della finestra (§10).
- **ADR 0077** §1 — `worst` del gateway non restituisce più un `Decimal`, ma i due casi peggiori (§4). *Dal 2027-01-02 (M14.1e)*: §4 — la frase di `spending.over_cap` ha lo stesso seguito (§12).
- **ADR 0086** §1, §2, §3 — con il listino si rilegge anche la tabella di M (§2); quei casi peggiori sono quelli della finestra, e una pianificazione prenota 0,439592 $; una chiamata di Sonnet scaduta lascia ciò che portava, e non 2,032768 $ (§10).

**ADR 0090 §4 non è fra le righe riviste**: le due cose che metteva in conto a M14.1d sono fatte, in §8, e lo dice una nota datata lì, che sulla
riga «Stato:» non lascia un marchio.

Con questo ADR le regole di architettura diventano **ottantaquattro**: la 83 e la 84 sono sue. Nessun port, nessuna rotta, nessun comando, nessuna
capability e nessuna migrazione nuovi.

Ciò che questo ADR dichiara e non risolve:

- **Il limite non è dimostrato** (§5): lo tengono il controllo e, per i soldi veri, il limite dell'organizzazione nella console.
- **Quando un binario nuovo di Claude Code scrive una chiave nuova, le sessioni con un costo massimo piccolo partono e si fermano alla prima
  chiamata**, con `guided.cost` e senza spendere, finché l'elenco di §3 non la conosce; ~~la ragione non nomina la chiave~~ *dal 2027-01-02 la ragione la nomina (§12)*. Il test che lancia il
  binario vero diventa rosso quando il lock porta un binario che scrive una forma nuova, e lo dice prima.
- ***Aggiunto il 2026-12-30*** (decisione 68 di M14.1d): **la voce qui sopra è vera per un binario nuovo, e falsa per un campo nuovo del fornitore.**
  Claude Code rimanda nella chiamata dopo i blocchi che ha ricevuto, anche con chiavi che non conosce: **basta un campo nuovo nelle risposte del
  fornitore, senza nessun commit di ELA**. Allora una sessione con un costo massimo piccolo si ferma **alla seconda chiamata, dopo aver pagato la
  prima**, e il test con il binario vero non lo dice prima, perché il suo modello finto risponde con i blocchi di oggi. Non si spende oltre il costo
  massimo. L'ha misurato il revisore quel giorno, con il binario del lock e un modello finto. **Lo ripara [M14.1e](../milestones/M14.1e.md)**, prima
  che questo ADR diventi Accettata: la ragione dirà quale campo è; la sessione si ferma lo stesso, finché l'elenco di §3 non lo conosce.
  *Dal 2027-01-02 la ragione dice quale campo è (§12)*, e lo tiene un test con il binario vero, il cui modello finto risponde con un campo in più.
- ***Aggiunti il 2027-01-02*** (M14.1e), i limiti di §12:
  - **la domanda non dice che l'importo è la finestra, né perché.** Chi dice sì a 4,065536 $ vede l'importo vero, e non che ELA quella chiamata non l'ha
    contata. È un limite dichiarato, e non un dettaglio: la ragione si legge solo quando la chiamata è rifiutata;
  - **un nome solo**: se arrivano insieme due cose nuove, la seconda si legge solo quando la prima è entrata nell'elenco;
  - **il peso di un'altra chiamata.** Una chiamata contata può non starci perché un'altra tiene prenotata la finestra, e la frase dice quell'importo senza dire che è una
    finestra. I posti sono tre: «in flight», una chiamata della sessione ancora in volo; «spent», una della sessione dall'esito ignoto, che conta per il suo caso
    peggiore; «reserved», nel mese, una in volo o dall'esito ignoto. La ragione è di questa chiamata, e questa è contata;
  - **ELA non può provare che un nome non sia un contenuto**: sa dove sta e quanto è lungo. Quei nomi li scrivono il fornitore e Claude Code, mai la frase
    di chi usa ELA;
  - **il nodo** che rifiuta perché conta più del Core dice solo i due importi, e **`ela spend`** dice solo quando ELA è tornata alla finestra per tutti;
  - **da lontano**, di un task che resta sul Mac, si legge solo il codice (ADR 0059): non cambia.
- **Gli importi delle prove a mano già fatte restano quelli del loro giorno** nelle sezioni della guida. Con una nota datata hanno invece la
  riga nuova il passo del PC di M14.8, che si fa con questo codice, la domanda di una sessione (sezione 26) e il terzo rifiuto di una policy
  (sezione 27), che a 0,05 $ non sarebbe più un rifiuto.
