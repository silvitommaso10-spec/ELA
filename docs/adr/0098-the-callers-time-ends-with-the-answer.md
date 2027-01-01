# 0098. Il tempo di chi aspetta finisce con la risposta, non con la chiusura

- **Stato:** **Accettata** il **2027-01-01** (decisioni 195, 200, 212 e 214 del revisore); Proposta dallo stesso giorno, sul branch `m13.4g-il-click-che-apre-unaltra-pagina`, con il codice di [M13.4g](../milestones/M13.4g.md) (decisioni 169, 173, 174 e 181-183 del revisore).
  **Chi lo tiene**: la suite, con `make check` a `af4376f`, letto intero e verde. La CI del branch viene dopo. **Nessuna prova a mano** (decisione 172): la differenza si vede solo se una chiusura non risponde, e a mano non si ottiene. La costruiscono i test, con i due browser veri.
- **Data:** 2027-01-01
- **Riferimenti spec:** §19, §33, §65
- **Milestone:** [M13.4g](../milestones/M13.4g.md)
- **Continua:** ADR 0072 (una chiusura ha un limite suo, e un'operazione riuscita resta riuscita), ADR 0054 §3 (ciò che è finito prima del «ferma» resta), ADR 0052 §9 (lo sguardo del verifier).

## Contesto

Due membri del port del browser chiudono una pagina **dentro il tempo di chi li ha chiamati**: `glance`, dentro la scadenza di un verifier, e `downloaded_from`, dentro il tempo di un tool. La chiusura ha già un limite suo, 5 secondi da quando comincia
(ADR 0072 §1). Se il driver non risponde, i due tempi corrono insieme e vince quello di chi aspetta: **la risposta c'era, ed è buttata.**

- **Lo sguardo**: un'azione che aveva aperto un'altra pagina finiva con un `TimeoutError` al posto della sua ragione, nel verdetto e nell'audit. Costruito con i due browser: 12 su 12. Spiega il rosso del runner
  macOS del 2026-11-12 e quello di `main` del 2027-01-01; che sia stato quello, lì, non è provato.
- **Lo scaricamento da un indirizzo**: un file arrivato intero finiva con `browser.timeout`. Il file restava nella cartella, con il nome del browser, **e la frase dello step diceva che era stato tolto**. ADR 0072 §1 prometteva il contrario.
- **La fermata di ELA**: con la fermata alzata una chiusura rinunciava al suo limite e aspettava la grazia (ADR 0072 §8). Se era dentro uno step in volo, la chiusura aspettava ELA, ELA aspettava il server, e il server aspettava lo step. Con un tool o
  uno scaricamento **non finiva mai**, nemmeno con un secondo segnale; con lo sguardo finiva in 10,1 secondi, solo perché il verifier scadeva e buttava la risposta.

I numeri, con i giri di prima e di dopo, sono nel documento di [M13.4g](../milestones/M13.4g.md).

## Decisione

### 1. Il browser dice quando ha la risposta, e il tempo di chi aspetta finisce lì

Due parole nel port, che l'adapter chiama **prima di chiudere qualunque cosa**:

- **`looked`**, in `glance`: lo sguardo è finito, com'è finito. Il verifier toglie la sua scadenza. Il margine dello sguardo, `LOOK_GRACE_SECONDS`, copre contare e leggere, e non più chiudere;
- **`arrived`**, in `downloaded_from`: il file è intero nella sua cartella. Il tool toglie la sua scadenza, e da lì il «ferma» del task non annulla più niente: lo scaricamento era finito prima.

Una scadenza già scattata resta scattata. Uno sguardo che non risponde è ancora `TimeoutError`, e uno scaricamento che non finisce è ancora `browser.timeout`, nel tempo di prima.

**Sono obbligatorie**, senza un valore di riserva: un adapter che le dimentica si rompe nei tipi. Che le chiami davvero, e al momento giusto, lo dice `tests/architecture/test_every_browser_says_when_it_has_its_answer.py`: trova le parole nelle firme del port e chi le
realizza nei sorgenti, e cammina ognuno. I due browser finti lì, i due veri nel loro file, con le stesse due funzioni: la parola arriva con la pagina ancora aperta. Un finto non apre una pagina per uno scaricamento, e quella parte la provano i veri.

**Una parola che solleva non lascia niente aperto**: la pagina si chiude lo stesso, e il file di uno scaricamento se ne va, perché nessuno l'ha avuto.

**Con un click la parola non c'è**: la pagina è del tool, che la chiude dopo, fuori dal suo tempo. **La porta degli scaricamenti però si chiude ancora dentro**: se non risponde, lo step finisce con `browser.timeout` anche se il file era arrivato intero, e il file se ne va (§2).

### 2. Un file che nessuno prenderà si toglie

Restano dei casi in cui il file è arrivato e chi lo aspettava non c'è più. In tutti ELA lo toglie, per il nome che il browser gli ha dato, **se il disco lo permette**:

1. **una cancellazione di fuori** — un run annullato — mentre si chiude la pagina o la porta: lo toglie l'adapter. Lo step è annullato, com'era;
2. **con un click, la porta che non risponde** quando il tempo del tool finisce o il task è fermato: lo toglie l'adapter. Lo step resta `browser.timeout`, o `browser.stopped`, e dice che il file è stato tolto: prima non ci provava nemmeno;
3. **la cancellazione che arriva nello stesso giro in cui lo scaricamento è tornato**: lo toglie il tool, perché l'adapter ha già risposto.

**Uno step fermato finisce quando il browser ha finito di togliere.** Dopo il «ferma» il tool annulla lo scaricamento una volta sola, e lo aspetta qualunque cosa arrivi intanto. Prima, se il suo tempo finiva mentre il browser toglieva il mezzo file, lo step diceva «tolto» con il mezzo file ancora
lì; e un run annullato in quel momento finiva come un task fermato. Adesso il primo dice `browser.timeout`, quando il browser ha finito, e il secondo resta annullato. Era un difetto di prima, trovato rileggendo.

**Un caso resta com'è, ed è giusto**: con un click, una cancellazione di fuori quando il file ha già il nome del piano. Lo step è annullato e il file c'è, ed è quello giusto.

### 3. Una chiusura sola per scaricamento da un indirizzo

Chi è annullato mentre la pagina si chiude aspetta quella chiusura, e non ne comincia una seconda. Sul browser del profilo una chiusura torna solo quando non ce n'è nessun'altra in corso: due si aspettavano a vicenda, fino al limite, e con la fermata
alzata per sempre. **Succedeva anche con un browser sano.** La coppia nasceva solo qui: solo le chiusure che passano da `_dropped` aspettano le altre, `open` ne comincia una sola, e sul profilo due aperture insieme non ci sono.

### 4. Il limite di una chiusura vale finché la chiusura di ELA non è cominciata

**Cambia ADR 0072 §8, apertamente.** Lì una chiusura smetteva di avere il suo limite appena la fermata era alzata. Adesso smette quando ELA chiede al browser di finire, con `settle`. Fra le due cose ELA aspetta le richieste in volo, e una chiusura può essere lì dentro.

**La ragione di §8 resta**: l'uccisione della fermata non si dice come quella di uno step. Prima di `settle` chi uccide è il limite di una chiusura, ed è detta così: «a browser of a step did not close within 5 s». Da quando `settle` comincia la dice la
grazia: «the browser did not close within 5 s of the stop». **Con un caso in cui le due si confondono ancora**: una pagina tenuta aperta fra due step, che nessuno step sta usando, la chiude la fermata stessa; se non risponde, e una richiesta in volo dura più di 5 secondi, la uccide il limite e la riga dice «of a step».
È una pagina aperta da uno step, e i processi nominati sono quelli giusti. Le frasi di `tests/api/test_serving_signals.py` sono com'erano, parola per parola.

**Nel nodo** la fermata si alza quando il nodo finisce, e i suoi due browser si chiudono **uno dopo l'altro** (`NodeBrowser.closed`). Il secondo aspetta il suo turno, e intanto il suo limite vale: se non risponde è ucciso lì, e detto come una chiusura, mentre il primo è ancora nella sua
grazia. **Visto con due browser veri che non rispondono: ogni processo ucciso è nominato una volta sola**, quelli del secondo nella riga di una chiusura e quelli del primo nella riga della fine del nodo. Prima erano tutti nella riga della fine. Visto su un Mac, dove i processi si trovano per parentela, con il browser vuoto e con quello del profilo. Su un nodo Windows, il solo che ha il browser del profilo, uccide il Job Object, e lì non è stato visto.

## Ciò che questo ADR dichiara e non risolve

- **Il secondo segnale.** Se una richiesta in volo non finisce mai, il secondo segnale non fa uscire il server, ed è di [M13.9g](../milestones/M13.9g.md): l'ordine di non aspettare è ascoltato, e poi `uvicorn` aspetta lo stesso le connessioni aperte, in Python 3.12 (`Server.wait_closed`). Una chiusura del browser non ci
  arriva più; un'altra richiesta sì. Misurato con la classe vera del server, e non con `ela serve`.
- **Dopo l'uccisione di `settle`** la chiusura si aspetta senza un limite. Letto, non costruito: l'unico caso trovato era quello delle due chiusure, e §3 lo toglie. **Non lo ripara nessuno**, finché non c'è un caso costruito.
- **Un file che il disco non lascia togliere.** Chi toglie uno scaricamento inghiotte l'errore del disco: il file resta, e la frase dello step — «was removed» — è falsa, **in silenzio**. È così da M13.13, e questo ADR aggiunge un posto. I posti, presi dal codice: `_Door.swept`,
  `PlaywrightBrowser.download` e `_nobody_takes` in `infrastructure/machine/browser.py`, e `_removed` in `tools/browser_files.py`. Letto, non costruito. È di [M13.13f](../milestones/M13.13f.md).
- **`browser.unreachable` detto come `browser.timeout`** quando si chiude un'apertura fallita: lo step fallisce in tutti e due i casi, e niente di falso resta sul disco.
- **La stessa forma nella domanda del campanello**: è di [M14.7c](../milestones/M14.7c.md).
- **Perché l'azione del 2026-11-12 non scrisse la sua pagina**: non si sa, e da allora non si è più visto.

## I test

- `tests/infrastructure/machine/test_what_is_known_before_the_closing.py`, sui due browser veri: il driver fermato quando la chiusura comincia, e l'orologio della prova che passa il tempo di chi aspetta. Lo sguardo in tre casi, lo scaricamento con il tempo, con il «ferma» e con
  una cancellazione di fuori, la porta che non risponde.
- `tests/infrastructure/machine/test_the_stop_of_ela_with_a_closing_in_flight.py`: il server vero di ELA con una richiesta in volo e una chiusura che non risponde, del tool, dello sguardo e dello scaricamento; la grazia, da quando `settle` comincia; una cancellazione durante una chiusura sana; il nodo con due browser.
- `tests/executive/test_the_verdict_of_a_look_that_closes_late.py`: nell'audit il codice del verifier, e mai `verification.exception`.
- `tests/tools/test_browser_verifiers.py` e `tests/tools/test_browser_files.py`, con i browser finti.

**Rossi prima del codice**, in un commit loro. I mutanti, ciascuno con la prova che lo uccide, sono nel documento della milestone.

## Alternative considerate

- **La scadenza passa nell'adapter**: il verifier non avrebbe più un tempo suo, e dipenderebbe dalla parola di chi sta sotto.
- **Il verifier chiude lui, dopo lo sguardo**: un verifier non chiama niente che chiuda (ADR 0014 §2, regola 18).
- **Lo sguardo torna subito, e la chiusura va avanti da sola**: sul profilo il passo dopo troverebbe la cartella ancora occupata.
- **L'adapter, annullato durante la chiusura, risponde con ciò che aveva**: ingoierebbe anche l'annullamento di un run, che da dentro non si distingue da una scadenza.
- **Dare più secondi a chi aspetta**: un numero che deve inseguire il limite, l'uccisione e il limite di nuovo, scritto in due posti.
- **Togliere solo il file, e lasciare perso lo scaricamento**: la frase dello step sarebbe vera, e la promessa di ADR 0072 §1 ancora falsa.
- **`settle` mentre il server aspetta le richieste**: cambia la fermata di tutto per la chiusura di un browser.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0052** §9 — lo sguardo ha una scadenza sola, ma non più «attorno a tutta lei»: copre aspettare, contare e leggere. La chiusura ha il limite di ADR 0072 (§1).
- **ADR 0072** §1 — la promessa non cambia, e adesso è vera anche quando il tempo del tool finisce mentre la pagina si chiude (§1, §2, §3); non con un click, se a non rispondere è la porta (§1); §8 e §10 — il limite di una chiusura vale finché `settle` non è cominciato, e non fino alla fermata (§4).

Le altre conseguenze:

- **Il port** non ha membri nuovi: `glance` e `downloaded_from` hanno un argomento in più.
- **Il caso peggiore di uno step non si allunga.** Uno sguardo che ha risposto, con una chiusura che nemmeno l'uccisione finisce, dura adesso fino a 47 secondi, e prima 35; il caso peggiore era già 47, quello di uno sguardo che non risponde. La tabella è nel documento della milestone.
- **Il nodo con due browser che non rispondono** finisce dopo una grazia, e non dopo due una in fila all'altra. Ne segue dal codice, e non è cronometrato.
