# 0052. Il browser: un profilo vuoto per ogni step, il sito della domanda, e un click inviato che il verifier guarda riuscire

- **Stato:** **Accettata il 2026-09-30**, quando la prova a mano di `docs/GETTING_STARTED.md` §20 è
  passata a `9c44303` — sul Mac, e il passo 9 sul PC (DESKTOP-QQ0GSE2) sullo stesso commit (§18). SPEC
  di M13.4 decisa dal revisore il 2026-09-29, con le decisioni 1–14 (`docs/milestones/M13.4.md`). **I
  numeri 3 e 4** della registrazione — il tempo che il browser aggiunge a `make check` e alla CI — sono
  misurati il 2026-09-30, con la procedura corretta, e **sotto la soglia** scritta prima di loro (§16).
  **ADR 0058 §9 e §10** (M14.2): i tre fatti di §4 su cui `browser.read` è `LOW` si riscrivono — il secondo è che un piano scritto dal modello lo avvia l'utente dopo averlo visto —; M14.3 è il giorno in cui il modello legge una pagina.
  **Riletta da ADR 0060 (M14.3)** il 2026-10-09: i tre fatti di §4 si riscrivono per il modello che legge la pagina
  dentro una sessione guidata, e il vincolo del GET si allarga al testo delle pagine lette (ADR 0060 §9).
  **Riletta da ADR 0063 (M13.9)** il 2026-10-11: §1, lo shell «sempre senza finestra» e il suo sandbox sono del browser vuoto; §3 e §4, il profilo vuoto e i due livelli sono delle capability del browser vuoto; §6, per una lettura con il profilo il confine è il sito che nomina, e un service worker del profilo si toglie prima del lancio; §7, la domanda di `browser.login` si compone dopo aver chiesto al vault; §8, un campo segreto lo riempie `browser.login`, e nessun altro tool; §10, da quando la fermata di ELA è alzata niente parte più, e ciò che era già partito è aspettato entro una grazia e poi ucciso (M13.4b, M13.4c, M13.4e); §14, dall'ambiente escono anche `DEBUG…` e `PWDEBUG` (ADR 0063 §4 e §5, e «Conseguenze»).
  **Rivista da ADR 0066 (M13.13)** il 2026-11-10: §4, §5 e §7, per le quattro capability dei file dal browser lo scope è il file e il sito è il confine del tool, che rifiuta un sito non dichiarato prima della domanda; la domanda nomina il file, e il sito ha campi suoi (ADR 0066 §4, §5).
  **Corretta da ADR 0063 §11 (M13.9)** il 2026-10-12, da una misura: in §6 la pagina **non** ripassa dalla route
  per seguire un rimando ammesso — la richiesta dopo un rimando la manda il browser —, e quindi **un secondo
  rimando fuori dal confine parte, e una lettura o un gesto avvengono sulla pagina di un sito non dichiarato**;
  e ciò che un sito vede del documento che il driver scarica è scritto lì. Non riparato: la riparazione avrà la
  sua lettera e il suo ADR.
  **Rivista da ADR 0064 (M13.4f)** il 2026-10-12, apertamente: §6, il cancello non è più una route che scarica il
  documento — una sessione del browser guarda ogni richiesta e non ne fa nessuna —, il confine regge a ogni salto
  di un rimando, e ogni uso di una pagina chiede al confine dove la pagina è; §9, i verifier dicono anche
  `browser.left_site` e `browser.another_page`; §10, da quando la fermata è alzata non parte nessuna richiesta di
  cui il cancello è avvisato; §11, il port ha `another`; §14, ogni richiesta la fa il browser e ogni certificato lo giudica il
  browser.
  **Rivista da ADR 0065 (M13.10)** il 2026-10-14: §3, «un browser nuovo per step»: dentro un task la pagina di uno step può essere quella del successivo (ADR 0065 §3); §4, §5 e §7, uno step che continua non ha `path` e la domanda nomina dov'è la pagina, senza la query; §8, ogni elemento è aspettato quando serve, e un campo segreto è rifiutato prima del gesto che lo riempirebbe (ADR 0065 §1); §9, lo sguardo non chiude una pagina tenuta, e la scadenza dell'adapter non vale per lei (ADR 0065 §3).
  **Rivista da ADR 0069 (M9.5)** il 2026-11-17: §16 — per una milestone che porta un binario vero la soglia del 10 % vale due volte, per la parte dei suoi test che non lancia il binario e per quella che lo lancia, ciascuna dentro il giro all'ultimo commit della milestone; la parte del binario si deriva dalle marche del posto solo (ADR 0069 §3).
  **Rivista da ADR 0072 (M13.9d)** il 2026-11-18: §10 — dopo la scadenza del tool la chiusura ha il suo limite, di ELA e non di Playwright; al limite il driver è ucciso (ADR 0072 §1).
  **Rivista da ADR 0075 (M13.11)** il 2026-12-10: §2, §10, §14 — il perimetro: il Core, e un nodo con la riga del browser; l'ambiente chiuso su Windows, con il `PATH` vuoto e ciò che libuv aggiunge; «il nodo non lo fa: non costruisce il browser» non vale per un nodo che lo costruisce (ADR 0075 §2).
  **Rivista da ADR 0098 (M13.4g)** il 2027-01-01: §9 — la scadenza dello sguardo copre aspettare, contare e leggere, e non più chiudere: la chiusura ha il suo limite (ADR 0098 §1).
- **Data:** 2026-09-29
- **Riferimenti spec:** §10, §18, §19, §20, §27, §28, §29, §30, §32, §33, §39, §57, §59, §62, §63
- **Milestone:** M13.4

## Contesto

§19 vuole che ELA usi un browser: apra pagine, legga, compili form, navighi, estragga dati, esegua
workflow e verifichi i risultati — «soggetta al Guardian quando produce effetti esterni rilevanti».
La registrazione di M13.4 aveva scelto Playwright e chiesto che il costo si misurasse prima di
deciderlo. Le misure stanno nella SPEC («Le misure», M1–M9 e M5-bis), con le uscite e le sonde in
`.git/m13.4-reference/measure/`; questo ADR scrive le decisioni che poggiano su di loro, e la misura
che ciascuna cita.

## Decisione

### 1. Playwright, e il Chrome Headless Shell che il lock nomina

La dipendenza è `playwright` (1.63.0 nel lock), di progetto: una ruota per ogni sistema, con un
Node.js dentro — 116 MiB dei 134 del pacchetto su questo Mac (M1). Il browser è **lo shell di
Chromium della versione che il lock porta** (153.0.8010.12), installato una volta per macchina con
`uv run playwright install --only-shell chromium`, in `~/Library/Caches/ms-playwright` su questo Mac
(M2). `uv sync --locked` non lo scarica, e senza di lui il primo avvio fallisce con «Executable doesn't
exist»: a runtime non si scarica niente (M2).

Perché lo shell, con le misure: è **il solo che non apre connessioni sue** — zero in trenta secondi,
contro sei e sette destinazioni di Google per il Chromium intero e per il Chrome installato (M4) —; la
sua versione **sta nel repository**, mentre il Chrome installato è già un numero avanti e lo aggiorna
Google (M7); è il più veloce — 226 ms a freddo dall'import al testo letto, 36 a caldo (M3) —; e pesa la
metà del Chromium intero, 195 MiB contro 359 (M2). Sempre senza finestra.

### 2. Il perimetro: il Core, e nessun nodo

Le due capability girano solo su `local`. È la terza risposta di ADR 0048 §7: **il verifier legge la
macchina** — una pagina che vive in un processo di questa macchina, del genere degli store del Core che
ADR 0038 §14 conta già — **e nessun nodo lo porta**. `reads_the_machine = True`, nessuna delle due entra
in `VERIFIED_ON_THE_NODE` né in `node_tools`, e un nodo è rifiutato con `UNVERIFIABLE` anche se
dichiarasse il tool.

Sul PC il browser lancerebbe `node.exe` (firmato OpenJS Foundation) e `chrome-headless-shell.exe` con
quattro DLL **senza firma Authenticode** (M8), sotto uno Smart App Control che blocca ciò che non
riconosce e non si spegne; e non guadagnerebbe niente, perché il profilo è vuoto (§3). **Non è
ripiazzabile**: `browser.act` non è idempotente, e `browser.read` rifatto altrove è un'altra visita.

**Sul PC arriva comunque la ruota** — 38,6 MB, con `node.exe` —, e il processo del nodo importa
l'adapter, perché `ela.composition` è un pacchetto solo: niente li lancia lì. Che lo Smart App Control
lasci stare il nodo è un fatto del PC, e lo prova il passo sul PC di §20, prima del merge (decisione
1). Il nodo non legge né richiede `ELA_BROWSER_SITES`.

### 3. Il profilo: vuoto, di uno step solo

Ogni pagina si apre in **un browser nuovo**, con il profilo temporaneo di Playwright, e si chiude con
lui: nessun cookie, nessuna sessione, niente del Chrome o del Safari dell'utente, niente di un task
precedente. Perché: la registrazione tiene fuori il browser dell'utente; un cookie è una credenziale
(§57), e con il profilo dell'utente ogni azione sarebbe **come l'utente** (§30, §39); il profilo di
Chrome è dietro il portachiavi (ADR 0039 §6), che Playwright non tocca (`--use-mock-keychain`, M7); e un
profilo di ELA che durasse porterebbe un login da un task all'altro senza che nessuna domanda lo dica.
**La domanda di `browser.act` lo dice**: «il sito vede un visitatore, non il tuo account».

### 4. Le due capability, e il loro livello

Capability aggiunte:

| Capability | Rischio | Scope | Argomenti scoped | Autorizzazione | Argomenti obbligatori | Argomenti opzionali |
|---|---|---|---|---|---|---|
| `browser.read` | LOW | `undeclared` | `site` | no | `site: string`, `path: string`, `purpose: string` | `selector: string` |
| `browser.act` | HIGH | `undeclared` | `site` | sì | `site: string`, `path: string`, `fill: array`, `click: string`, `expect_text: string`, `purpose: string` | — |

La colonna «Scope» porta il valore di comodo delle fabbriche, `UNDECLARED_SITES`; il confine vero è
`ELA_BROWSER_SITES`, **obbligatoria e senza default**, con `[]` risposta ammessa: le due capability
entrano in `DECLARES_AN_EMPTY_SCOPE`.

**`browser.read` è `LOW`, e poggia su tre fatti** (decisione 4): i siti li dichiara l'utente, il piano
lo scrive l'utente, e nel browser non c'è nessuna credenziale dell'utente. **Non perché una lettura non
abbia effetti**: un GET con un token nella query agisce da sé, e la pagina esegue il suo JavaScript. Il
secondo fatto smette di valere con M14.2, e `docs/milestones/M14.2.md` lo dice. Dentro i siti è
permessa senza domanda — salvo uno step che la chieda —, fuori è negata con `Rule.SCOPE`.

**`browser.act` è `HIGH`**: un click può mandare qualcosa fuori dalla macchina, e ciò che è mandato
non si riprende — per sempre, non «finché §37 non esiste». Il rischio è della capability e mai degli
argomenti (ADR 0026 §7): ELA non sa se un click manda, quindi la capability dice che può.

### 5. Il sito, e un indirizzo che ELA compone

`site` è un nome di host e l'unico argomento con lo scope. **La grammatica sta in un posto solo**,
`SITE_PATTERN`: la legge lo schema — un sito fuori grammatica è `DENIED` con `Rule.ARGUMENTS`, prima
dello scope —, la leggono le impostazioni all'avvio, la rilegge il tool. Non è quella dello scope,
che confronta segmenti di un percorso: `www.example.com` non è `example.com`, e ciascuno si dichiara.

**L'indirizzo è l'origine del sito più `path`, composto dal tool**, mai letto da una stringa del
piano: il bersaglio che il Guardian giudica e l'host su cui il browser va non possono essere due.
**L'origine è una dipendenza del tool** (`Browsing.origin`): in produzione `https://` e il sito, e la
composizione è tenuta a `https` da un test; nei test del browser vero, un'origine locale.

### 6. Il confine della cornice principale

Il Guardian giudica il sito del piano; dove la pagina porta dopo è del tool (ADR 0011, Conseguenze).
Ogni navigazione della cornice principale fuori dal confine **non parte** — l'adapter interrompe la
richiesta — e lo step fallisce `browser.left_site`. Il confine è una funzione di `ela.tools.browser`,
passata all'adapter:

- per **`browser.read`**, le origini dei siti dichiarati;
- per **`browser.act`**, **l'origine del sito della domanda e nessun'altra** (decisione 13): un sì è
  dato per quel sito, e un redirect verso un altro sito dichiarato avrebbe portato i gesti dove la
  domanda non li aveva nominati. Un modulo che manda a un altro host non si invia; un redirect dopo un
  invio riuscito lascia il verifier senza la pagina di conferma, e lo dice.

Ciò che la pagina **carica** — script, immagini, cornici interne — viene da dove la pagina vuole: il
confine è la pagina su cui ELA agisce, non ogni richiesta che fa.

**Come l'adapter lo fa, corretto implementando.** Playwright chiama una route **solo per il primo
indirizzo** di una navigazione: un redirect del server veniva seguito senza passare da lei — un test
del browser vero l'ha trovato, con un secondo server che contava le richieste. Quindi il documento
della cornice principale **lo prende la route**, senza seguire i redirect: un redirect che il confine
rifiuta non si segue, uno che ammette si consegna alla pagina, che lo segue ripassando dalla route
(provato con il browser vero, per ciascuna delle due capability). **La route è il driver**: quel
documento lo scarica Node, con la sua pila TLS e il suo ambiente (§14), e il resto della pagina il
browser — rimisurato così, il 2026-09-30, solo le connessioni che la pagina chiede (M4-bis). E
**la route si risolve sempre**: una prima stesura lasciava senza risposta la richiesta di un sito che
rifiuta la connessione, e la navigazione — senza timeout di Playwright, per scelta — aspettava per
sempre; lo ha trovato lo stesso file di test.

***Corretto il 2026-10-12, da una misura (ADR 0063 §11).*** *«Uno che ammette si consegna alla pagina, che lo
segue ripassando dalla route» è falso nella seconda metà: Playwright non chiama una route per una richiesta nata
da un rimando, nemmeno quando il rimando l'ha consegnato la route. I test del browser vero provavano che un
rimando ammesso è seguito e letto — ed è vero —, non che ripassa. La richiesta dopo un rimando la manda il
browser, e il cancello non la vede: **in una catena, un secondo rimando verso un sito fuori dal confine è
seguito, e la richiesta arriva** — misurato con server locali, nel browser vuoto e in quello del profilo.
«Ogni navigazione della cornice principale fuori dal confine non parte» vale per il primo indirizzo e per il
primo rimando, non per i successivi. **E i tool non lo fermano**: «lo step fallisce `browser.left_site`» vale
quando il cancello ha rifiutato una navigazione — nessun tool confronta dove la pagina è con il sito della
domanda. Misurato: su quella catena `browser.read` porta nel risultato il testo della pagina dell'altro sito, e
`browser.act` scrive su di lei ciò che il piano dice di scrivere. «La route è il driver», poi, ha conseguenze
che qui non erano scritte: un sito vede, per il primo documento di ogni navigazione, un client che porta il
nome del browser senza esserlo; e su un modulo inviato da un altro sito i cookie arrivano anche dove `SameSite`
dice di no. **Non riparato in M13.9**: i test rossi sono scritti, e la proposta è la domanda 109 di
`M13.9.md`; la 110 dice di questa catena.*

***Rivista da ADR 0064 (M13.4f), il 2026-10-12.*** *Riparato. «Il documento della cornice principale lo prende
la route» e «la route è il driver» non sono più veri: nell'adapter non c'è nessuna route. Una sessione del
protocollo del browser è avvisata di ogni richiesta di ogni pagina prima che parta, e la lascia andare com'è o
la fa fallire: il confine regge a ogni salto di una catena, i cookie e le intestazioni sono del browser, e di
una pagina che non è quella su cui ELA lavora non parte nessun documento. E ogni uso di una pagina chiede al
confine dove la pagina è, prima e dopo. **Resta ciò che questa sezione decide: che cosa è il confine, e chi lo
decide.** Il resto è in ADR 0064 §2, §4 e §5.*

### 7. La domanda, e «partirebbe»: ADR 0045 §6-bis rivista per un browser

La domanda di `browser.act` nomina il sito, l'indirizzo per intero, i gesti ~~uno per riga~~ — ogni campo
con il suo valore, poi il click — ***come una lista*** (corretto dalla prova a mano del 2026-09-30: le
tre superfici li scrivono con `listed()`, fra parentesi quadre e ogni gesto fra virgolette, come gli
argomenti di un comando per M13.2, decisione 12, perché un valore non possa travestirsi da un gesto in
più), il testo atteso, il tempo e **la frase del tool**: il browser è
vuoto, il sito vede un visitatore, e ciò che manda ELA non può saperlo prima né riprenderlo dopo. Li
porta un campo nuovo di `Prospect`, `visit` — un `Visit`, non un `Target`: il suo `exists` sarebbe un
fatto su un sito che nessuno ha visitato —, e un ramo di `Executor._asked`. `Asked` e `ApprovalOut`
guadagnano `address`, `gestures` ed `expect`, e le tre superfici li mostrano (la regola H di ADR
0045 §11). La domanda di `browser.read`, quando uno step la chiede, nomina sito, indirizzo, tempo e la
frase della lettura.

**ADR 0045 §6-bis si legge, per un browser, «partirebbe, per tutto ciò che si sa senza aprire la
pagina»** (decisione 5), come ADR 0047 §5 l'ha letta per un comando: la grammatica di sito, percorso e
selettori, la forma dei gesti e i loro limiti, e lo shell installato (`browser.not_installed`) si
rifiutano prima della domanda. **Lo shell installato si sa dall'eseguibile**, dove Playwright lo
lancerebbe — la cartella del suo registro e la revisione del suo `browsers.json` —, **senza avviare
niente**; e lo chiede solo la domanda: nella corsa `browser.not_installed` viene dal lancio che fa il
lavoro (decisione 2 della review del 2026-09-30 — prima lo chiedeva anche la corsa, e costava un
browser in più a ogni step). Un test del browser vero si fa dire da Playwright dove lo lancia. **Su un
sistema dove ELA non sa dove guardare** — né Darwin né Linux, il sistema che la composizione nomina —
la domanda non nasce, con un codice suo, **`browser.unsupported_system`**, e una frase che dice che ELA
non sa dove sarebbe lo shell: «non ho potuto guardare» detto come «non c'è» manderebbe a lanciare
un'installazione che non cambia niente (decisione 1 della review dei numeri, 2026-09-30). Aprire la pagina prima del sì sarebbe una visita che l'audit non
registra. **Si perde**: una domanda può nascere già condannata, e il sì è speso — **mai un effetto
diverso da quello approvato**.

### 8. Il gesto: prima si guarda tutto, poi si agisce; e i campi segreti

`browser.act` apre la pagina — uno stato `≥ 400` è `browser.http_status`, un sito che non risponde
`browser.unreachable` —, **controlla ogni elemento prima del primo gesto** — esattamente uno per
selettore, o `browser.element_missing` / `browser.element_ambiguous` —, poi riempie i campi e clicca
(decisione 7). I selettori sono quelli di Playwright senza cambi di motore: `>>`, un prefisso `nome=`,
virgolette o `//` in testa si rifiutano prima della domanda, e la domanda mostra il selettore com'è.
I limiti — 20 campi, 512 caratteri per un selettore, 4096 per un valore, 256 per il testo atteso,
2048 per il percorso — sono decisioni.

**Un campo che si dichiara segreto non si riempie** — `type="password"`, o `autocomplete`
`current-password`, `new-password`, `one-time-code`, `cc-number`, `cc-csc`, `cc-exp*` —, con
`browser.secret_field`, prima del primo gesto (decisione 6). **Il rifiuto non protegge il segreto**:
arriva dopo il sì, quando il valore è già nel piano, in `asked` e sul telefono. Protegge la verità della
frase del tool, falsa dopo un login riuscito dentro lo step, e, per la carta, §30 finché non c'è M14.1.
**Tutti e due i riconoscimenti sono parziali**, e la guida dice: mai una password o una carta in un
piano.

### 9. Il risultato, e un click inviato che il verifier guarda riuscire

Tool aggiunti:

| Capability | Tool | Nome | Idempotente | Codici d'errore | Numeri nell'audit |
|---|---|---|---|---|---|
| `browser.read` | `BrowserReadTool` | `browser-read` | sì | `arguments.invalid`, `browser.not_installed`, `browser.unsupported_system`, `browser.unreachable`, `browser.http_status`, `browser.left_site`, `browser.element_missing`, `browser.element_ambiguous`, `browser.timeout`, `browser.stopped`, `browser.failed` | `status`, `shown`, `total` |
| `browser.act` | `BrowserActTool` | `browser-act` | no | `arguments.invalid`, `browser.not_installed`, `browser.unsupported_system`, `browser.unreachable`, `browser.http_status`, `browser.left_site`, `browser.element_missing`, `browser.element_ambiguous`, `browser.secret_field`, `browser.timeout`, `browser.stopped`, `browser.failed` | `status`, `gestures` |

`browser.read` restituisce l'indirizzo finale, lo stato, il titolo e **l'inizio** del testo, fino a
64 KiB su un confine di carattere, con `shown` e `total`. `browser.act` restituisce lo stato della
pagina del modulo e quanti gesti ha fatto — **non l'indirizzo dopo il click**, che dipende da quando la
navigazione comincia. Un risultato riuscito **lascia la pagina aperta** sotto un identificativo opaco,
`page`: la parola del tool su *quale* pagina, mai su che cosa mostra.

Verifier aggiunti:

| Capability | Verifier | Nome | Condizioni | Codici di fallimento |
|---|---|---|---|---|
| `browser.read` | `BrowserReadVerifier` | `browser-read-verifier` | `browser.text_matches` | `browser.text_mismatch`, `browser.page_gone` |
| `browser.act` | `BrowserActVerifier` | `browser-act-verifier` | `browser.expect_visible` | `browser.expect_missing`, `browser.page_gone` |

***Rivista da ADR 0064 (M13.4f), il 2026-10-12.*** *Le righe qui sopra sono quelle di questo ADR, e restano. I
due verifier dicono in più `browser.left_site` — lo sguardo su una pagina che non è dentro il confine —, e
quello di un'azione `browser.another_page` — un testo che non compare su una pagina che ne ha aperta un'altra —:
sono nella tabella di ADR 0064 §9, che il test di queste righe legge accanto a loro. I risultati dei due tool
portano, da allora, anche `another_page`.*

**Il verifier guarda la pagina, una volta** (ADR 0014 §2): il port la rilascia con l'occhiata, quindi
il verifier non chiama niente che chiuda, e sta in `ela/tools/verifiers.py` con gli altri, dentro la
regola 18. Per un'azione aspetta **l'evento** — il testo atteso che compare — entro il tempo del tool:
**un click inviato non è un click riuscito** (§20), e un click che non fa niente è
`browser.expect_missing`. **Dice ciò che ha verificato, mai che l'effetto sia avvenuto** (ADR 0047 §9).
Una pagina che cambia da sola fra la lettura e l'occhiata fallisce `browser.text_mismatch`, e lo si
dice. **L'occhiata ha una scadenza sola**, attorno a tutta lei: il tempo dell'attesa del testo più
`LOOK_GRACE_SECONDS`, 5 s, per contare, leggere e chiudere; oltre, il verifier solleva e l'executor
scrive `verification.exception` — un'occhiata che non ha risposto non ha verificato (§33). Corretto
implementando: senza, una pagina che non rispondeva teneva la verifica per sempre. **`browser.page_gone`**: ELA si è fermata o riavviata fra il tool e l'occhiata, che `_resume` rifà
al `run` dopo; lo step fallisce, non ritentabile — la risposta di `terminal.program_gone`.
L'adapter chiude da sé una pagina consegnata e mai guardata, allo scadere del tempo del tool contato
dalla consegna.

***Rivista da ADR 0098 (M13.4g), il 2027-01-01.*** *«`LOOK_GRACE_SECONDS`, 5 s, per contare, leggere e chiudere» è adesso «per contare e leggere». La
scadenza finisce con lo sguardo, prima che la pagina si chiuda: il browser lo dice al verifier. Con la chiusura dentro, un driver che non rispondeva faceva scadere
il verifier insieme al limite di ADR 0072, e la ragione che lo sguardo aveva già trovato era buttata.*

### 10. Il figlio che non è nostro

- **Un driver e un browser per pagina**, avviati quando lo step comincia e chiusi quando la verifica
  finisce (M3: 226 ms a freddo); la composizione non avvia niente.
- **Il browser riceve quattro variabili** — `PATH`, `HOME`, `TMPDIR`, `LANG`, come un programma del
  terminale (ADR 0047 §6) —, misurato (M6). **Il driver Node è un processo suo** e riceve l'ambiente di
  `ela serve` (§14).
- **I segnali sono di ELA sola**: `handle_sigint`, `handle_sigterm` e `handle_sighup` spenti. Playwright
  avvia il driver nel gruppo di `ela serve`, e con i suoi gestori un `SIGINT` al gruppo chiude la pagina
  in tre giri su tre; spenti, la pagina resta usabile in tre su tre (M5-bis).
- **Il tempo**: 30 s, `BROWSER_TIMEOUT_SECONDS`, costante del tool (decisione 8) — una decisione e non
  una mediana, come ADR 0047 §7 dice di un comando —, e altrettanti al verifier, più il margine di
  §9. **Una scadenza sola attorno a tutto il lavoro del port**, `open` compreso, e nessun timeout di
  Playwright sulle singole chiamate. Allo scadere, `browser.timeout`, con i gesti fatti fin lì e senza
  testo.
- **La fermata di ELA** (ADR 0038 §11): l'adapter chiude ogni browser, e lo step è `browser.stopped`.
  *Da ADR 0064 (M13.4f): da quando è alzata il cancello fa fallire ogni richiesta di cui è avvisata, di
  qualunque genere e allo stesso modo — non più le navigazioni in un modo e il resto in un altro (M13.4c).*
- **La morte di colpo** non lascia orfani: l'albero intero se ne va entro mezzo secondo (M5). ADR 0047
  §7 lo dichiarava come limite per il terminale, e qui non c'è.
- **Chiudere è un evento**: quando la chiusura torna, il kernel non conosce più nessun processo della
  pagina (M5-bis), e un test guarda i discendenti del proprio worker subito dopo.

### 11. Dove sta il codice: la regola 32 vede Playwright

Port introdotti:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `Browser` | §19 | async | `installed`, `open`, `count`, `field`, `fill`, `click`, `text`, `title`, `left`, `keep`, `glance`, `close` |

***Rivista da ADR 0064 (M13.4f), il 2026-10-12.*** *Il port ha un membro in più, `another` — la pagina che questa
ha aperto, e che è stata fermata —: è nella tabella «Port estesi» di ADR 0064 §9.*

Un **meccanismo**: ogni decisione — l'indirizzo, il confine, l'elemento, il valore — gli arriva come
dato da `ela.tools.browser`, che sta nel gate al 100% dei rami. L'adapter è
`ela.infrastructure.machine.browser`, **l'unico modulo che importa `playwright`**: sta lì perché avvia
processi, e ELA tocca il sistema operativo in un posto solo (ADR 0029 §3). `playwright` entra in
`MACHINE_LIBRARIES`, e la regola 32 lo vede ovunque, con il suo caso negativo: **nessuna regola
nuova**. La regola 34 guarda solo gli stati della percezione e di un browser non vede niente: ciò che
tiene le decisioni fuori dall'adapter è che gli arrivano da fuori, e i suoi rami li prova il browser
vero, non il gate. `build()` accetta un `browser=` accanto a `clock`, `power` e `bell`.

### 12. L'audit

`PERMISSION_DECIDED` porta il sito come bersaglio; il `prompt` porta il sito e `purpose`, mai
l'indirizzo, i gesti o i valori, che stanno in `asked` — nella tabella delle approvazioni, che non si
redige nemmeno lei. `TOOL_EXECUTED` porta **solo interi** (ADR 0047 §10). Le frasi d'errore del tool e
dei fallimenti del verifier nominano il sito, l'origine di una navigazione interrotta, lo stato HTTP e
il numero di un gesto, **mai** un selettore, un valore, il percorso, il testo atteso o il testo della
pagina.

### 13. La vista

Nessuna vista propria: la risposta all'impronta di ADR 0044 §6 è scritta nella forma N della SPEC.

### 14. L'ambiente del driver, misurato

Decisione 14: **il driver Node è un processo suo**, con l'ambiente di `ela serve` più ciò che
Playwright aggiunge per sé, e le impostazioni di ELA leggono il `.env` senza esportarlo. **Misurato il
2026-09-29** su questo Mac, i nomi e mai i valori (`.git/m13.4-reference/measure/driver-environment.txt`
e `driver-environment-2.txt`):

- **il driver** di un `ela serve` isolato — con il suo `.env` nella cartella di lavoro, niente
  esportato —, lanciato da una zsh di login interattiva con l'ambiente di un terminale: le variabili
  della shell (`HOME`, `PATH`, `LANG`, `SHELL`, `TERM`, `TMPDIR`, `USER`, quelle di Homebrew…), quelle
  di `uv` (`UV`, `UV_RUN_RECURSION_DEPTH`, `VIRTUAL_ENV`) e quelle di Playwright (`PW_CLI_DISPLAY_VERSION`,
  `PW_LANG_NAME`, `PW_LANG_NAME_VERSION`);
- **l'`ela serve` che Tommaso aveva acceso in quel momento**, da Terminal (`uv run ela serve`): la
  stessa forma, più i nomi che Terminal dà — fra cui `SSH_AUTH_SOCK` —; è l'ambiente che il suo driver
  riceverebbe, più le tre `PW_…`;
- **nessuna variabile `ELA_`**, in nessuno dei processi guardati.

Quindi il driver riceve ciò che la shell dà, e fra ciò anche **`SSH_AUTH_SOCK`** quando c'è: è codice
di Playwright e non un programma dell'utente, e **il browser non la riceve** — gli arrivano le quattro
variabili di §10 (M6). La condizione d'arresto della decisione 14 — una `ELA_` con un segreto — non è
scattata.

**E il documento della cornice principale lo scarica il driver** (§6), non il browser: **la
validazione del certificato e la strada di quella richiesta dipendono dall'ambiente del driver**.
Misurato il 2026-09-30 (M4-ter della SPEC, `tls-invalid-certificate.jsonl`), con un server locale e
un certificato autofirmato: con l'ambiente di oggi il certificato è **rifiutato** e il server non
riceve niente; con **`NODE_TLS_REJECT_UNAUTHORIZED=0`**, o con **`NODE_EXTRA_CA_CERTS`** che nomina il
certificato, la stessa pagina **si apre e si legge**. **`NODE_OPTIONS`** può cambiare le radici di
fiducia o caricare codice nel driver, e non è misurata. **I proxy dell'ambiente** (`HTTPS_PROXY`,
anche con `NODE_USE_ENV_PROXY=1`) oggi **non** cambiano la strada — misurato, con Playwright 1.63.0 —,
e una versione nuova di Playwright va rimisurata. Le richieste che fa il browser le giudica Chromium,
con l'ambiente chiuso di §10: uno script da quel server non si carica nemmeno con
`NODE_TLS_REJECT_UNAUTHORIZED=0` nell'ambiente del driver. **Nella misura della decisione 14 nessuna di
queste variabili c'è**: né una `NODE_…`, né un proxy, né una `SSL_CERT…`. ~~Chi le mette nella shell da
cui lancia `ela serve` cambia che cosa il browser di ELA accetta, e ELA non lo vede.~~

***Superata dalla decisione 4 della review del 2026-09-30.*** Dichiararlo non bastava: una variabile
dimenticata in una shell spegnerebbe in silenzio la verifica di un'azione `HIGH` che manda dati fuori.
**Il Core toglie dal proprio ambiente ogni variabile che comincia con `NODE_`** — dal prefisso, non da
un elenco di nomi: la variabile che Node leggerà domani nessuno qui l'ha ancora sentita — **quando
`build()` comincia, prima che esista l'adapter**, e tiene i nomi in `Ela.removed_from_environment`.
**L'avvio li scrive** su stderr, i nomi e mai i valori, che possono essere un percorso o un segreto. Il
posto è `ela.composition.system.without_node_variables`, nel gate al 100 % dei rami, e non l'adapter,
che è fuori dal gate e non decide (ADR 0028 §1). Il nodo non lo fa: non costruisce il browser. **Lo
tiene un test** (`tests/composition/test_node_variables.py`): con `NODE_TLS_REJECT_UNAUTHORIZED=0`
nell'ambiente, il driver del Core non la riceve, letto dal suo processo come nella misura della
decisione 14, con `PW_LANG_NAME` — che Playwright gli dà sempre — come controllo che la lettura legga
davvero il driver. **Restano dichiarati**: i proxy dell'ambiente, che oggi non cambiano la strada
(misurato), e ciò che non comincia con `NODE_`.

***Rivista da ADR 0064 (M13.4f), il 2026-10-12.*** *«Il documento della cornice principale lo scarica il
driver» cade, e con lui «la validazione del certificato e la strada di quella richiesta dipendono dall'ambiente
del driver»: **ogni richiesta la fa il browser, e ogni certificato lo giudica il browser**. Un test lo tiene: con
`NODE_TLS_REJECT_UNAUTHORIZED=0` e `NODE_EXTRA_CA_CERTS` nell'ambiente del processo che avvia il driver, una
pagina dietro un certificato che nessuno ha firmato non si apre — e sul codice di prima si apriva. Che il Core
tolga quelle variabili dal suo ambiente resta: il driver gira ancora.*

### 15. Un debito datato: il «ferma» a metà di uno step del browser

**Debito a carico di M6.3c**, dichiarato il **2026-09-29**, dalla SPEC di M13.4 (forma M, decisione 11).

Uno step del browser dura quanto il sito, quindi il caso di M6.3c capita davvero: `POST
/tasks/{id}/cancel` non prende il lock di `run`, e un «ferma» dato mentre il browser lavora **non ferma
il browser** — per `browser.act`, i campi si riempiono e il click parte dopo il «ferma» —; il risultato
si scrive, il verifier guarda la pagina, `TOOL_EXECUTED` ed `EXECUTION_VERIFIED` seguono
`TASK_CANCELLED`, `run` risponde `409` e lo step resta `RUNNING` in un task `CANCELLED`. **Non è il
comportamento giusto.** Il `409` e lo step sono di M6.3c, e da questa SPEC anche **fermare il gesto in
volo** (decisione 11): M6.3c porta la fermata a un tool che gira prima del suo punto di non ritorno —
per `browser.act`, prima del primo gesto —, e dove l'effetto è già avvenuto l'esito e le superfici lo
dicono. **M6.3c è la prima milestone dopo M13.4.**

**Non si ripara qui.**

**La difesa più piccola**:
`tests/api/test_browser_stopped_midway.py::test_a_browser_step_stopped_midway_is_the_defect_of_m6_3c`
afferma il difetto com'è, attraverso l'API, con il browser finto che trattiene il click finché il test
non ha fermato il task. Il giorno in cui fallisce il debito si sta pagando: si scrive il pagamento in un
ADR, e il test si gira.

### 16. I numeri 3 e 4, e la regola scritta prima dei numeri

**Numero 3**: due giri di `make check` prima — sul commit della SPEC decisa, il cui codice è quello di
`main` — e due dopo, sull'ultimo commit dell'implementazione, tutti con l'alimentatore attaccato, Low
Power Mode spento e nessun altro lavoro sulla macchina (decisione 10). Se i due giri «prima»
differiscono fra loro di più del 5 %, il confronto non si legge, e si aggiungono giri. **Numero 4**: i
due passi d'installazione a freddo sul primo push che li porta; il job intero sul primo commit verde, a
freddo con la cache cancellata e con la cache al push dopo. **La soglia**: `make check` più lento del
10 %, un job della CI più lento di due minuti a freddo o di trenta secondi con la cache. **I numeri si
scrivono qui quando ci sono**; sotto la soglia la decisione su Playwright diventa definitiva, sopra la
milestone si ferma e lo dice.

#### I numeri, con la procedura corretta (2026-09-30)

**La procedura della forma P si corregge qui, apertamente** (decisione del revisore del 2026-09-30,
dopo i tre giri qui sotto). **Su questo Mac il confronto dei totali fra giri diversi non risolve un
10 %.** La prova sono tre giri di `make check` **sullo stesso commit** (`8acdfaa`), nelle condizioni
della decisione 5 — AC, `lowpowermode 0`, nessun `ela serve`, stato termico `nominal` alla partenza,
nessun'altra applicazione, lo script di misura che ferma il giro a un distacco —, uno dopo l'altro
(`giro2-prima-*.txt`):

| Giro | Orologio (`real`) | Suite | CPU user |
|---|---|---|---|
| 1 | 125,36 s | 104,18 s | 803 s |
| 2 | 131,64 s | 110,24 s | 849 s |
| 3 | 164,48 s | 133,27 s | 915 s |

**Il riscaldamento non è regolare: accelera.** Lo stato termico torna `nominal` in un minuto e mezzo,
ma il Mac, che non ha ventola, resta caldo. Con una deriva che accelera, un ordine prima-dopo-dopo-prima
non la annulla — carica il quarto giro e fa sembrare più veloce il commit nuovo, di un margine
paragonabile alla soglia —, e pause lunghe andrebbero misurate a loro volta. **Quindi il numero 3 si
misura dentro il giro stesso: a + b + c, in percentuale del `make check` dello stesso giro.** La soglia
resta il 10 %.

**a. Il costo dei test nuovi.** Due giri della suite intera al commit «dopo» (`255230b`) con
`--durations=0 --durations-min=0`, nelle condizioni della decisione 5 (`a-suite-dopo-*.txt`). **I test
di M13.4 sono gli id raccolti a `255230b` e non a `8acdfaa`** — `pytest --collect-only -q` ai due
commit, confrontati (`m13.4-test-ids.txt`): 228, e uno rinominato. La loro quota del tempo dei test,
applicata al tempo della suite di quel giro, è il loro costo (`share.py`):

| Giro | Suite | Quota dei test di M13.4 | Costo | Il test più lungo | Il più lungo di M13.4 |
|---|---|---|---|---|---|
| a-1 | 126,10 s | 3,69 % | **4,65 s** | 34,05 s, `test_every_audit_event_type_has_a_writer` | 2,87 s |
| a-2 | 181,85 s | 3,03 % | **5,51 s** | 39,24 s, lo stesso | 3,43 s |

La suite cambia di 56 s fra i due giri — il Mac che si scalda —, **la quota no**. Il test più lungo
della suite è di prima di M13.4, e non aspetta una durata: legge l'AST di tutto `src/`, e dura quanto
la CPU gli concede (17 s nella corsa A della decisione 1, 34 e 39 s qui).

**b. Le parti di `make check` che non sono la suite**, prima e dopo, alternate in quattro giri corti,
ognuno nei due worktree e con l'ordine che si inverte (`b-parti.txt`), mediane:

| Parte | Prima | Dopo | Delta |
|---|---|---|---|
| `ruff check`, `ruff format`, `lint-imports` | 0,15 s | 0,14 s | 0,00 s |
| `mypy --strict src/` | 0,17 s | 0,16 s | 0,00 s |
| il rapporto della copertura dei pacchetti critici | 0,38 s | 0,39 s | +0,01 s |
| `scripts/check_milestone.py` | 0,03 s | 0,03 s | 0,00 s |
| `detect-secrets` su `git ls-files` | 17,14 s | 17,79 s | +0,66 s |
| **Totale** | **17,86 s** | **18,52 s** | **+0,66 s** |

**c. Il costo della dipendenza sui test vecchi**: il tempo di `Settings.load()` + `build()` +
`aclose()` del Core — ciò che paga ogni test sul fixture `ela` —, prima e dopo, alternati in sei giri,
ognuno un processo nuovo con trenta costruzioni dopo una di riscaldamento; e l'import di
`ela.composition`, che ogni worker paga una volta (`c-build.txt`):

| | Prima | Dopo | Delta |
|---|---|---|---|
| una costruzione del Core, mediana | 12,44 ms | 13,84 ms | **+1,40 ms** |
| l'import di `ela.composition`, mediana di 18 | 333,95 ms | 347,11 ms | **+13,16 ms** |

I test vecchi costruiscono il Core **782 volte** in una suite (contate con un plugin che avvolge
`build`, `build-count-prima.txt`): 1,09 s di lavoro dei worker, 0,11 s di orologio divisi su dieci. Gli
import sono undici, in parallelo. **c si conta dal lato largo**: 1,09 s + 11 × 13,16 ms = **1,23 s**.

**Il numero 3:**

| Giro | a | b | c | a + b + c | `make check` del giro (suite + parti) | Quota del giro | Sopra un `make check` senza M13.4 |
|---|---|---|---|---|---|---|---|
| a-1 | 4,65 s | 0,66 s | 1,23 s | **6,54 s** | 126,10 + 18,52 = 144,62 s | 4,5 % | **4,7 %** |
| a-2 | 5,51 s | 0,66 s | 1,23 s | **7,40 s** | 181,85 + 18,52 = 200,37 s | 3,7 % | **3,8 %** |

**Sotto il 10 %.**

**Il numero 4, corretto** (decisione 3): **il totale di un job su `macos-latest` non misura l'effetto**
— i cinque run verdi di `main` più recenti vanno da 238 a 529 s, e lo stesso commit del branch ha fatto
445 s a freddo e 676 s con la cache. **Il numero 4 è il tempo dei passi d'installazione dello shell**,
confrontato con la soglia, **più il delta della suite, che è il numero 3**:

| | ubuntu | macOS | Soglia |
|---|---|---|---|
| a freddo: installazione, e salvataggio della cache | 4–5 s, 3 s | 5–6 s, 2–4 s | 2 minuti |
| con la cache: ripristino, e installazione | 1 s, 0 s | 3 s, 1 s | 30 s |

**Sotto la soglia**, e il delta della suite è il numero 3. Il totale su ubuntu, riportato com'è:
654 s a freddo e 532 s con la cache, contro i 628 s dell'ultimo run verde di `main`.

**Quindi la scelta di Playwright regge**, per la regola scritta prima dei numeri; questo ADR resta
Proposta fino alla prova a mano di GETTING_STARTED §20 (decisione 7 della review del riepilogo).

#### Storia: i giri della notte del 2026-09-30, che non contano

***Superati dalle decisioni 5 e 6 della review del riepilogo del 2026-09-30***: presi senza lo stato
termico alla partenza dei primi giri, con Spotify acceso e con l'alimentatore che si staccava, e
confrontati come totali fra giri diversi — il metodo che la procedura corretta, sopra, sostituisce. Il
testo resta com'era.

~~**Misurati il 2026-09-30. Il numero 3 è sopra la soglia: la milestone si ferma qui** (decisione 10).~~
Le uscite intere e le condizioni di ogni giro sono in `.git/m13.4-reference/measure/`
(`make-check-*.txt` e `make-check-*-conditions.txt`).

**Numero 3**, `make check` su questo Mac — un MacBook Air M5 a dieci core, **senza ventola** —, in un
worktree fermo al commit misurato. Prima di ogni giro: `pmset -g batt`, la riga `lowpowermode` di
`pmset -g`, `pgrep -fl 'ela serve'`, lo stato termico di macOS (`ProcessInfo.thermalState`) e un
campione di `top` di 15 s. Lo stato termico è un'aggiunta: **i giri uno dopo l'altro scaldano il
Mac, e un Mac caldo rallenta** — il primo giro di una serie è il più veloce —, quindi ogni giro
contato dal quarto in poi comincia a `nominal`, aspettato come un evento.

| Giro | Commit | Prima del giro | Orologio | Suite | Test | Conta |
|---|---|---|---|---|---|---|
| prima-1 | `8acdfaa` | AC, `lowpowermode 0`, nessun `ela serve`; stato termico non letto | 123,83 s | 102,38 s | 7886, 12 skip | no: il 2 e il 3 differiscono da lui di più del 5 % |
| prima-2 | `8acdfaa` | le stesse; Spotify all'89 % di un core subito prima | 153,74 s | 133,61 s | 7886, 12 skip | **no**: altro lavoro sulla macchina |
| prima-3 | `8acdfaa` | le stesse; subito dopo il 2 | 134,64 s | 114,57 s | 7886, 12 skip | sì |
| prima-4 | `8acdfaa` | le stesse; `nominal` | 139,23 s | 118,08 s | 7886, 12 skip | sì |
| dopo-1 | `7c64fa7` | le stesse; `nominal`, dopo un giro di riscaldamento non contato | 170,68 s | 147,62 s | 8106, 12 skip | sì |
| dopo-2 | `7c64fa7` | le stesse; `nominal` | 171,55 s | 142,66 s | 8106, 12 skip | sì, con la riserva sotto |

**I due giri «prima» che contano differiscono del 3,4 %**, quindi il confronto si legge: **136,9 s
prima, 171,1 s dopo, +25,0 %**, e la suite da sola da 116,3 s a 145,1 s. **Sopra il 10 %.**

Ciò che la procedura non ha tenuto, detto:

- **Spotify suonava durante tutti i giri**, fra il 13 e il 33 % di un core nei campioni di `top`:
  «nessun altro lavoro sulla macchina» non vale alla lettera per nessun giro, e vale allo stesso modo
  per tutti. È dell'utente, e non l'ho fermato.
- **L'alimentatore si stacca e si riattacca**: il registro di `pmset -g log` lo mostra cinque volte
  fra le 01:19 e le 01:39, prima dei giri, e alle 02:19:55 per restare staccato — **negli ultimi 15 s
  circa di dopo-2**, dopo la fine dei test, durante il rapporto della copertura e `detect-secrets`.
- **La divisione del delta** — ciò che la dipendenza costa a tutti e ciò che costano i test nuovi —
  **non è misurata**: la corsa a parte con `--durations` del file del browser vero (32,0 s in serie,
  19 test) e la suite senza quel file (225,8 s) sono cadute dopo le 02:19:55, **a batteria con Low
  Power Mode acceso**, e non contano. Da rifare con l'alimentatore.

**Numero 4**, la CI.

- **Il commit rosso** (`b09c814`, run `36647974084`), a freddo: l'installazione dello shell **5 s** su
  ubuntu e **6 s** su macOS, il salvataggio della cache 3 e 2 s, `uv sync --locked` 1 e 3 s. Il
  `make check` di quel commit si è fermato a `ruff`, non ai test: `ruff` classifica come di terze
  parti l'import di un modulo che non esiste ancora, e ordina il blocco in un altro modo (`I001`).
- **Il primo commit verde** (`7c64fa7`, run `36648998022`), con la cache dei browser cancellata prima:
  ubuntu **654 s** contro i 628 dell'ultimo run verde di `main` (`36551572834`), **+26 s**; macOS **445
  s** contro 238, **+207 s**; il job del nodo su Windows 91 s contro 88. L'installazione dello shell 4
  e 5 s, il salvataggio 3 e 4 s. **Letto alla lettera, il job macOS è sopra la soglia** dei due minuti
  a freddo. **Ma** i cinque run verdi di `main` più recenti vanno da 238 a 529 s su macOS e da 459 a
  628 s su ubuntu (`ci-main-recent.txt`): l'ultimo è il più veloce dei cinque su macOS, e un confronto
  con un run solo non si legge, per la stessa ragione del 5 % del numero 3.
- **Con la cache** (`ebf8483`, run `36650536205`): il ripristino dello shell 1 e 3 s, l'installazione
  0 e 1 s. Ubuntu **532 s** (−96 s contro `main`), macOS **676 s** (+438 s), il nodo 86 s. **Lo stesso
  codice su macOS ha fatto 445 s a freddo e 676 s con la cache**: il rumore del runner macOS è più
  grande dell'effetto che si misura, e il confronto con un run di `main` non regge, né per assolvere né
  per condannare. Il costo proprio del browser nella CI — i passi d'installazione — è di pochi secondi.

~~**Quindi la decisione su Playwright non diventa definitiva**, e questo ADR resta Proposta: la riapre
il revisore, con questi numeri in mano.~~

### 17. Righe riviste

Un ADR accettato non si riscrive: le righe qui sotto si leggono con questo accanto.

- **ADR 0045 §6-bis** — «riuscirebbe sul disco di adesso»: per un browser, «partirebbe, per tutto ciò
  che si sa senza aprire la pagina» (§7).
- **ADR 0029 §14** — «il numero si misura»: per un browser il tempo è una decisione, e ciò che si misura
  è la chiusura (§10).
- **ADR 0047 §7** — «se ELA muore di colpo il comando le sopravvive»: vero del terminale, non del
  browser, che se ne va con il padre (§10).
- **ADR 0038 §14**, e la docstring di `VerifierPort.reads_the_machine` — «legge il disco»: una pagina
  che vive in un processo di questa macchina è la macchina (§2).
- **La registrazione di M13.4**, che citava ADR 0038 §16 per il livello nella capability: la regola è
  di ADR 0026 §7, come ADR 0047 §14 aveva già corretto (annotata nel documento della milestone).

### 18. La prova a mano, passata il 2026-09-30

GETTING_STARTED §20, fatta da Tommaso sul Mac a `9c44303`, e il passo 9 sul PC (DESKTOP-QQ0GSE2) sullo
stesso commit.

- **Passo 0**: lo shell c'era già (`chromium_headless_shell-1243`, e `ffmpeg-1011`).
- **Passo 1**: il messaggio di `ela serve` senza `ELA_BROWSER_SITES`, letto da Tommaso, è chiaro; `ela
  init` esce con `2` e nomina la riga.
- **Passo 3**: la lettura di `example.com` è `completed`, senza domanda; `example.org` è `denied` per
  scope; il rimando da `httpbin.org` a `example.org` è `browser.left_site`.
- **Passo 4**: la domanda è completa nella CLI e in console; il campanello ha suonato; il modulo è
  partito, il verifier ha visto il testo atteso, e il marcatore nell'audit conta `0`. Il giro
  `LOCAL_ONLY` si risponde dal Mac, e il telefono mostra «Il contenuto resta sul Mac: rispondi da lì.»;
  il giro `TRUSTED` mostra sul telefono tutti i campi, offre il sì, e il sì fa ripartire il task fino a
  `COMPLETED`.
- **Passo 5**: `browser.element_missing`, gesto 2 di 2, nessun gesto fatto.
- **Passo 6**: il difetto di M6.3c com'è scritto — `cancel` `CANCELLED`, `run` `409`, lo step
  `RUNNING`, il risultato `SUCCEEDED` dopo il «ferma». L'ambiente del driver: nessun nome `ELA_` né
  `NODE_`; `SSH_AUTH_SOCK` presente, come dichiarato (§14).
- **Passo 7**: `browser.stopped` con Ctrl-C a pagina aperta; nessun `chrome-headless-shell` rimasto.
- **Passo 8**: `browser.not_installed` prima della domanda, nessuna approvazione, il telefono zitto — e
  il controllo positivo: il campanello aveva suonato al passo 4.
- **Passo 9**: sul PC la ruota con `node.exe` è arrivata (`Test-Path` risponde `True`); il nodo parte
  senza blocchi dello Smart App Control, il Core lo vede disponibile, e nessun processo `node` gira.

**Nessun difetto del codice.** Tre difetti **della guida**, corretti prima di chiudere:

- **Passo 4, la privacy.** Un task senza `--privacy` è `LOCAL_ONLY`, e il telefono non offre il sì: la
  guida prometteva la domanda completa sul telefono, e la promessa era falsa. Ora il passo ha i due
  giri, sul modello di §15: `LOCAL_ONLY` risposto dal Mac, con la frase che il telefono mostra, e
  `TRUSTED` risposto dal telefono.
- **Passo 4, i gesti.** «Uno per riga» era falso: le tre superfici li scrivono con `listed()` (M13.2,
  decisione 12), una lista fra parentesi quadre con ogni gesto fra virgolette, perché un valore non
  possa travestirsi da un gesto in più. Si è corretta la frase, non il codice — e la stessa frase in
  §7, annotata.
- **Passo 6, i tempi.** Un `cancel` premuto subito dopo `run` arriva prima che lo step cominci: `run`
  risponde `cancelled`, `steps handled —` (con il `reason` vuoto di M13.1c), e il caso di M6.3c non si
  vede. La guida dice di aspettare circa tre secondi dopo l'Invio di `run`; la verifica dei nomi
  dell'ambiente del driver ha un giro suo, con un task suo, perché in otto secondi non stanno insieme
  un `cancel` e un `ps`; e se nessun driver gira, `ps` risponde `Invalid process id`, e la guida lo
  dice.

## Alternative considerate

- **Il Chrome installato, con `channel="chrome"`** — niente da scaricare e firmato Google; parla con
  Google per conto suo (M4), e la sua versione non è del lock (M7). Scartata (decisione 2).
- **Il Chromium intero** — parla con Google (M4) e pesa il doppio (M2). Scartata.
- **Il browser anche sul PC** — binari senza firma sotto lo Smart App Control (M8), un verifier sul nodo
  per una capability nuova, e niente da guadagnare con un profilo vuoto. Scartata (decisione 1).
- **Un profilo di ELA che dura, o quello dell'utente** — il primo porta sessioni fra i task in silenzio,
  il secondo è fuori dalla registrazione e dietro il portachiavi. Scartate (decisione 3).
- **`browser.read` `MEDIUM`** — una domanda a ogni lettura, per un livello che poggia su tre fatti che
  oggi valgono. Scartata (decisione 4), con M14.2 che la riesamina.
- **Guardare la pagina prima della domanda** — una visita che l'audit non registra. Scartata (decisione
  5).
- **Una sequenza libera di gesti** — un modulo riempito a metà quando la pagina non è quella del piano.
  Scartata (decisione 7).
- **Un redirect fra due siti dichiarati ammesso per un'azione** — i gesti su un sito che la domanda non
  ha nominato: il rilievo bloccante della rilettura. Scartata (decisione 13).
- **Una cartella sua per l'adapter, con una regola nuova** — lasciava la regola 32 cieca sul lancio dei
  processi. Scartata (decisione 9).
- **Il timeout in una variabile** — un numero che decide il sito, e una riga in più. Scartata
  (decisione 8).

## Conseguenze

- `ela.ports` ha il port `Browser`, i fatti `Opened`, `Field`, `Glanced` e `Visit`, e gli errori
  `BrowserError`, `BrowserNotInstalled`, `SiteUnreachable`, `BrowserStopped`, `PageGone` e
  `BrowserFailed`; **`Prospect` ha `visit`**.
- `ela.permissions` ha `BROWSER_READ`, `BROWSER_ACT`, `browser_read`, `browser_act`,
  `UNDECLARED_SITES`, `SITE_PATTERN`, `PATH_PATTERN` e i limiti; `production_catalogue` prende `sites`.
- `ela.tools` ha `browser.py` e i due verifier in `verifiers.py`; `production_tools` prende `browsing` e
  `browser`, `production_verifiers` `browser` e `browser_seconds`. `ela.infrastructure.machine` ha
  `PlaywrightBrowser`. `ela.testing.fakes` ha `FakeBrowser` e `FakePage`.
- `ela.composition` ha `BrowserSettings`; `build()` prende `browser`; `ela init` tiene
  `ELA_BROWSER_SITES` in `REQUIRED`, con l'esempio `[]`.
- `Asked` e `ApprovalOut` hanno `address`, `gestures` ed `expect`; le due pagine le coppie «Indirizzo»,
  «Gesti» e «Testo atteso», e la riga di comando le righe `address`, `gestures` ed `expects`.
- Le capability di produzione sono **tredici**, e **quattro viaggiano, nove no**; le regole di
  architettura restano **cinquantasette**; i port sono **ventinove**; le rotte restano **quarantanove**.
  Questi conteggi di oggi vivono qui; gli ADR precedenti restano appuntati a ciò che videro.
- **Che cosa questa milestone non fa**: non porta il browser su un nodo, non apre il browser
  dell'utente, non fa login, non riconosce un pagamento, non ferma un gesto in volo (M6.3c), non porta
  il Planner.
