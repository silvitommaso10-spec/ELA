# 0097. Nessun test lascia passare del tempo in silenzio

- **Stato:** **Accettata** il **2027-01-01**, sul branch `m9.12-le-attese-nuove` (decisioni 152 e 157 del revisore); Proposta dallo stesso
  giorno, con il codice di [M9.12](../milestones/M9.12.md). **Nessuna prova a mano**: cambia `tests/` soltanto, niente di ciò che ELA
  installa e serve. **Chi lo tiene**: la suite, con `make check` a `b77ed6b`, letto intero e verde. La CI del branch viene dopo.
- **Data:** 2027-01-01
- **Riferimenti spec:** §48, §51
- **Milestone:** [M9.12](../milestones/M9.12.md)
- **Continua:** ADR 0006 §13 (si aspetta un evento, mai una durata), ADR 0026 §6 (un tetto di tempo in un test misura la macchina),
  ADR 0094 (le ventidue attese aspettano un evento). **Paga** i due debiti che ADR 0094 aveva messo a carico di M9.12 (§4, §5).

## Contesto

ADR 0094 ha pagato le ventidue attese che il censimento di novembre aveva trovato, e niente impediva che ne nascesse una nuova: in due mesi le
righe a tempo dei test sono diventate 1135, da 729. Delle 37 che a novembre decidevano un verdetto **nessuna era un tetto**: erano tutte
**tempo lasciato passare** — un sonno, un timer, un programma che dorme poco. Un tetto troppo corto cade da sé, e si vede. Un sonno troppo
corto può lasciare verde un prodotto sbagliato, e non si vede.

La prima forma della regola giudicava anche i tetti, e chiedeva 61 ragioni scritte che nessuno verifica. Una ragione si crede se sono poche.

## Decisione

### 1. Il tempo che un test lascia passare è una cadenza, un «mai», o dice perché

`tests/passing_time.py` legge dalla forma ogni attesa dei moduli di `tests/` che lascia passare del tempo: `time.sleep` e `asyncio.sleep`, un timer, un
`.wait` o un `.join` corto di cui nessuno guarda l'esito, un cronometro affermato corto, un programma o una pagina scritti in una stringa. È verde in tre casi:

1. **una cadenza**: il sonno sta in un giro che finisce su una cosa. L'orologio non lo è, e nemmeno il conto dei giri;
2. **mai**: venti secondi o più, non scritti nel corpo di una prova;
3. **detto**: `lasts(secondi, "perché")`, di `tests/awaited.py`, al posto del numero.

**Il resto è rosso**, e lo sono sempre il `wait_for_timeout` di Playwright e un segnale aspettato con una funzione e un sonno, dove si usa `sigwait`. La prova è
`tests/architecture/test_no_time_is_let_pass.py::test_no_test_lets_time_pass_in_silence`, sull'albero intero. È una regola su `tests/`, e non una di quelle numerate di `rules.py`, che sono su `src/`.

**La ragione sta dentro l'attesa**, e non in un elenco: se l'attesa va via, va via con lei. È rossa dove la forma lo dice già, e sotto le quattro parole. Che sia
**vera** non lo sa nessuna prova: lo dice chi legge.

### 2. Una ragione non regge se una macchina lenta cambia il verdetto

La domanda da farsi prima di scrivere `lasts` è: **che cosa cambia su una macchina dieci volte più lenta?** Se cambia il verdetto — rosso un prodotto giusto, o verde uno
sbagliato — non è una ragione che manca, è un'attesa da riparare. Delle 26 righe che la regola trovava al suo arrivo, diciannove si riparavano.

Le forme con cui si riparano sono quelle di ADR 0094 §1, più due:

- **l'orologio in mano** (`clock_in_hand`): la prova porta avanti l'orologio del ciclo di quanto dice lei, e non di un'ora a ogni giro come `much_later`. Serve dove il limite
  è di una cosa intera, e un limite che ripartisse a ogni pezzo sarebbe verde con un pezzo in ritardo;
- **un tetto sotto il limite vero**: dove l'orologio non è della prova — il disco —, lei dà a ELA un limite corto, e afferma la metà di quello vero. Chi ignora il suo è rosso, e una
  macchina lenta ha cinque secondi.

### 3. Che cosa la regola non vede

Sta nel docstring di `tests/passing_time.py`, che è il suo posto. Le due che contano:

- **un sonno dentro un giro che può uscire prima passa come cadenza, qualunque altra cosa il giro faccia.** Dalla forma non si distingue da chi guarda finché una cosa c'è.
  L'esempio è `tests/memory/test_the_exchange.py` di M15.4: un giro di gare, un `if enough(): break` in cima, e in mezzo un sonno che sposta l'istante della corsa.
  **Non si chiude**: chiuderlo farebbe rosse le cadenze vere;
- **un sonno di venti secondi o più in una funzione che una prova chiama e aspetta passa come «mai»**: che nessuno ne aspetti la fine la forma non lo prova.

### 4. Il debito di ADR 0094 §4, saldato: la regola, le letture dell'uscita e il criterio

- **La regola** è §1. Le ventidue attese, com'erano scritte prima di M9.8, sono **rosse tutte e ventidue, per nome**: l'elenco a mano che le teneva se ne va, e con lui la
  prova che le ventidue funzioni hanno ancora il loro nome. Resta quella della pagina dei quattro secondi, che ha l'orologio fermo.
- **Le letture dell'uscita prima dello stato**: tredici righe in nove file, e ognuna afferma ora lo stato con la sua ragione, `why_not` di `tests/results.py`. **Senza una
  regola**: dal censimento di novembre ne è nata una sola.
- **Il criterio per tutta la suite**, «nessun test aspetta una durata dove può aspettare un evento», vale dove la regola guarda: le diciannove righe sono riparate, le altre dicono perché.

### 5. Il debito di ADR 0094 §3, saldato: il costo dei test di M13.9 sta sotto la soglia

Misurato con il metodo di ADR 0069 §3 e §4 su quattro giri, C S S C, a `5173cd1`. Le due parti stanno sotto il 10 % in tutti e due i giri interi, con il denominatore
peggiore: **4,36 % e 4,23 %** senza binario, **1,48 % e 1,57 %** del binario. Con il conto più largo la peggiore è 5,54 %. La tabella e la regola scritta prima dei numeri sono nel
documento di [M9.12](../milestones/M9.12.md).

**I due giri non sono all'ultimo commit della milestone**, come voleva ADR 0069: stanno prima del codice. La rete è che la quota si rilegge nel `make check` finale, e se una
delle due parti supera l'8 % i due giri si rifanno. **Riletta il 2027-01-01 a `b77ed6b`**: 4,37 % senza binario e 1,84 % del binario; con il conto più largo, 5,66 e 1,86 %. Non si rifanno.

### 6. Chi non risponde è un rosso, e non una condizione che manca

Due condizioni di `tests/machines.py` le dice un programma a cui si fa una domanda, con un limite di trenta secondi: il registratore di ELA, se un ingresso audio si apre; la sonda di ELA, se macOS concede la Registrazione
dello schermo. Ciò che non va può andare in due modi, e sono due cose diverse:

- **«No»** — l'ingresso non si apre, il permesso non è concesso — è una condizione che manca, e vale ADR 0069 §1: saltate le prove dove non è dovuta, rosse sul runner di macOS.
- **Nessuna risposta**, o una che non dice né sì né no, non è una condizione che manca: nessuno sa se vale. È un'eccezione sua, `Unanswered`, e **la guardia la fa rossa su ogni macchina che la prova copre**, dicendo che
  cosa è successo e, per il microfono, che cosa guardare. Si ricorda alla prima: un'attesa sola per processo, e non una per prova. Dove manca un'altra condizione vince quella: la sonda di un Mac non risponde su Linux, e una
  prova di macOS lì resta saltata.

**Il fatto è del 2027-01-01.** Reinstallato il programma che lancia le prove, macOS ha chiesto di nuovo il permesso del microfono, il registratore è rimasto in attesa, e tre prove rosse l'hanno detto. Saltate, nessuno
l'avrebbe saputo: il Mac di chi sviluppa è il solo posto con un microfono vero.

## Alternative considerate

- **Giudicare anche i tetti**: 61 ragioni da scrivere, e nessuna delle 37 attese di novembre era un tetto.
- **Un elenco delle attese ammesse**: diventa falso in silenzio, e due branch lo cambiano insieme.
- **Vietare ogni sonno**: ne resterebbero fuori le cadenze, e chi sta per una cosa che non risponde; la regola si aggirerebbe con un altro nome.
- **Una regola per le letture dell'uscita**: una riga nuova in due mesi non la paga.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0069** §3 e §4 — i due giri «all'ultimo commit della milestone»: questi stanno prima del codice, con la rilettura nel `make check` finale (§5); §5 — la regola «la cui
  forma non è decisa»: è decisa (§1), e le altre due voci sono pagate (§4).
- **ADR 0094** §3 — il debito è pagato (§5); §4 — le tre voci sono pagate, e «la difesa più piccola» non c'è più: l'elenco delle ventidue lascia il posto alla regola (§4).

Le altre conseguenze:

- **Nessun codice del prodotto**: cambia `tests/` soltanto. Nessuna regola numerata di architettura, nessun port, nessuna rotta, nessun comando, nessuna migrazione.
- **Una prova nuova che dorme è rossa**, con la riga e la ragione, e il messaggio dice che cosa fare.
- **Costa tre secondi** a ogni giro della suite: legge sorgenti e non entra in `ela`, quindi gira senza il tracciatore della copertura, come le altre di `READ_SOURCES`.
- **La regola non vede una prova tolta**, che l'elenco delle ventidue vedeva per quelle.
