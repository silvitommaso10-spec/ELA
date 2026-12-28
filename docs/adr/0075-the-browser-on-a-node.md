# 0075. Il browser di ELA su un nodo: il Chrome installato di un PC Windows, senza account, con il verifier sul nodo

- **Stato:** **Proposta** il **2026-12-10**, con il codice dello strato S1 di [M13.11](../milestones/M13.11.md) (la 303 del
  revisore), sul branch `m13.11-il-browser-sul-pc`. **Diventa Accettata con un commit suo, dopo la prova a mano passata
  sull'ultimo commit del branch** (217). Le sezioni arrivano con il codice che descrivono, una alla volta: ciò che è scritto
  qui è ciò che il codice del commit fa.
  **Entra in `main` Proposta** (la 374, 2026-12-28): Tommaso ha rinviato la misura F e la prova a mano sul PC, e senza la prova passata non
  diventa Accettata. La prova si fa da `main`, il 6 gennaio 2027 o il primo giorno con il PC ([M13.11](../milestones/M13.11.md), la 373).
  **Rivista da ADR 0082 (M13.11)** il 2026-12-10: §2, §6 — la stanza di un nodo tiene le pagine (`NodePages`, non più `KeptNowhere`), e il rifiuto della catena di pagine cade: lo step che lascia la pagina va dove dicono i pesi, quello che continua dov'è la pagina; resta il rifiuto dei figli di una sessione (ADR 0082 §2).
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

### 2. Che cosa viaggia, e il nodo che costruisce il browser

**`browser.read` e `browser.act` entrano in `VERIFIED_ON_THE_NODE`**, con `fs.read` e `fs.write`: il loro verifier guarda la
pagina nel browser che l'ha aperta, e su un nodo quel browser è del nodo. **Un nodo li costruisce solo con il loro verifier**
(`carried`), e **solo con la riga `ELA_NODE_BROWSER=1` del suo `.env`** (risposta 275): il browser su una macchina lo accende chi
la usa, una volta, su quella macchina; senza la riga nessun tool del browser, e `ela node run` lo dice in una riga. Con la riga,
**il browser c'è all'avvio o non c'è**: su Windows il Chrome installato della cartella dei programmi (§4); altrove il browser del
lock, la Chrome Headless Shell, se è installato. La domanda «c'è?» è asincrona e `build_node` no: il nodo la fa **nel suo avvio
asincrono, prima di costruire** (`the_node_s_browser`), e passa a `build_node` ciò che ha trovato: **`build_node` prende un
settimo parametro dichiarato, `browser`** (ADR 0040 ne contava sei).

**L'ambiente chiuso del browser del nodo** è quello di ADR 0052 §10 — le quattro chiavi del Core —, con **il `PATH` vuoto su
Windows** (risposta 238): attraverso il driver libuv aggiunge al browser le variabili di Windows che gli mancano, dall'ambiente
del driver, cioè del nodo (la 266 (c) di M13.11; E:19). **E niente `NODE_`**: il nodo che costruisce il browser le toglie dal
proprio ambiente, dal prefisso, prima che il driver le erediti, e le dice per nome — la frase di `ela serve` (ADR 0052 §14, qui
rivisto: «il nodo non lo fa» non vale più per un nodo che costruisce il browser).

**La stanza delle pagine di un nodo non tiene niente** (`KeptNowhere`): uno step che lascia la sua pagina, e quello che la
continua, non vanno su un nodo finché una pagina non si tiene su un nodo fra due step (S4 di M13.11): ogni pagina che uno step del
nodo apre va al suo verifier, che la chiude con il suo sguardo.

**La fine del nodo chiude il browser** — anche al `Ctrl-C` —, con il limite della chiusura di `ela serve`
(`BROWSER_CLOSE_GRACE_SECONDS`): il nodo alza la fermata del suo browser, ogni pagina si chiude, e passato il limite ciò che
l'adapter ha avviato è ucciso e detto sullo stderr di `ela node run`, come ogni uccisione di una chiusura che passa il limite.

Le due metà della fermata dei due tool, nella forma di ADR 0054 §3 — **sul nodo il punto è l'ordine mandato** finché non c'è lo
strato della fermata (ADR 0080):

| Capability | `here` | `on_a_node` |
|---|---|---|
| `browser.read` | `the navigation` | la busta |
| `browser.act` | `the first gesture` | la busta |

**Che cosa smette di essere provato quando il verifier gira sul nodo**, nella forma di ADR 0048 §12, per le due:

| Capability | Il verifier legge | Dal nodo prova | Dal nodo non prova | Legge la macchina |
|---|---|---|---|---|
| `browser.read` | la pagina, nel browser del nodo che l'ha aperta | che il nodo dice di aver riguardato la pagina, ancora sul sito, e di averci trovato il testo che il piano chiedeva | che la pagina fosse quella; che il testo sia quello; che il browser fosse il Chrome che il nodo ha detto all'avvio; che a verificare sia stato il codice del Core | `True`, del nodo |
| `browser.act` | la pagina, nel browser del nodo che l'ha aperta, dopo i gesti | che il nodo dice di aver riguardato la pagina dopo i gesti, ancora sul sito, e di averci trovato il testo atteso | le stesse cose; che il gesto sia andato; che i campi riempiti siano quelli della domanda; che il verifier sia girato dopo il tool | `True`, del nodo |

**Che cosa il Core prova ancora**: che il verdetto viene dal nodo a cui il lavoro era affidato, in tempo, con le condizioni del
piano e i codici del verifier (ADR 0048 §12). **La versione del nodo** resta dichiarata e non risolta.

**La storia della conformità** (la quindicesima, `what_the_browser_reads_on_the_node_is_verified_there`): l'ordine di una lettura
porta il sito dichiarato, il browser del nodo legge, il verdetto viaggia in busta e chiude lo step, e la traccia dice dove è stato
preso; e una pagina del nodo che, allo sguardo, mostra un altro testo fa fallire lo step mentre il browser del Core mostra quello
del risultato — un verifier sul Core avrebbe detto sì. La recitano i tre kit, con un browser che è un copione; il Core della
storia ha anche il suo, così che nessun Chrome parta.

### 3. I pesi di ADR 0048 §13, riletti

**I pesi restano come sono**, e chi sceglie la macchina resta di [M13.8](../milestones/M13.8.md). Con il Mac sotto corrente e
libero 50 a 35, il Mac; sotto corrente e occupato da un tool 30 a 35, a batteria e libero 30 a 35, a batteria e occupato 10 a 35:
il PC. **I pesi sono in parte ciò che il nodo dice di sé**: la prestazione la dichiara il nodo (`ELA_NODE_PERFORMANCE`), e carico,
stato e alimentazione li porta il suo battito; con `HIGH` un PC onesto fa 50 e pareggia il Mac libero sotto corrente — decide il
primo —, e uno che mente fa 60 e prende ogni step del browser di un task che può viaggiare. «50 a 35» vale per un nodo che dichiara
`UNKNOWN`. **Solo per un task che dichiara di poter viaggiare**: un task nasce `LOCAL_ONLY`, e un nodo remoto non può avere quel
tetto. **Detto a voce alta**: lo stesso piano riesce o fallisce secondo l'alimentatore. Il filo dei pesi è diventato rosso con
questo strato, come doveva, e la risposta è questa.

### 4. Il Chrome del PC: dove il nodo lo trova, che cosa ne guarda, che cosa dice

**Un percorso solo**: `Google\Chrome\Application\chrome.exe` sotto **la cartella dei programmi della macchina, chiesta al
sistema** all'avvio — `SHGetKnownFolderPath(FOLDERID_ProgramFiles)`, con `ctypes`: ciò che dice il sistema, non ciò che dice
l'ambiente di chi ha lanciato il nodo —, che solo un amministratore scrive. **Mai `%LOCALAPPDATA%`**, che l'utente scrive: un
Chrome installato per l'utente solo vuol dire nessun browser, e la riga dell'avvio lo dice. **Mai il `channel` di Playwright**,
che su Windows cerca prima proprio lì: il driver lancia per `executable_path` esattamente il file che il nodo ha guardato. **Un
Python a 32 bit** riceve dal sistema `Program Files (x86)`, e la riga dell'avvio lo dice.

**Ogni lancio del Chrome installato porta `--user-data-dir` su una cartella di ELA, mai senza** (267 (b)): attraverso il driver
ci pensa Playwright — la cartella temporanea sua, se non ne è data una —, ed ELA non passa mai `ignore_default_args`, che lo
toglierebbe. **La regola di architettura 77**, `every-launch-is-named`, tiene a mondo chiuso ogni lancio di un programma in `src/`:
`launch` su un motore di Playwright, `launch_persistent_context`, `async_playwright`, `asyncio.create_subprocess_exec` e
`loop.subprocess_exec`, `Popen` e il modulo `subprocess`, `CreateProcessW` con `ctypes`, `os.startfile`, `os.system`, `os.popen`,
le famiglie `exec` e `spawn` —, ciascuno con la funzione in cui sta e la sua ragione; una chiamata nuova la fa parlare. Non vede
un lancio attraverso `getattr` o una stringa, né ciò che una libreria avvia da sé oltre al driver.

**Prima di ogni lancio** (`installed`): che il file ci sia e sia un file, né un link né un punto di rianalisi — `os.lstat` e
l'attributo di Windows, microsecondi —. **All'avvio, la versione**, letta dal file (`GetFileVersionInfoW`, nel processo del
nodo, nessun figlio). **Non lo sha256**, che cambia a ogni aggiornamento e non dice `<versione>\chrome.dll`; **non la firma**,
che può chiedere in rete la revoca di un certificato — la leggono la misura (E0) e la prova.

**Che cosa dice**: `ela node run` dice in una riga il Chrome che ha trovato — la versione e il percorso — o perché non ha
costruito i tool del browser: la riga che manca, il Chrome che non c'è nella cartella dei programmi, quello installato per l'utente
solo, la versione che non si legge.

**Il sandbox: `chromium_sandbox` sì** per il Chrome installato (risposta 272). Senza, Playwright aggiunge `--no-sandbox`. Lo
misurano «E2 senza account» — ogni renderer chiuso per il sistema e per `chrome://sandbox`, e la riga `<launching>` senza
`--no-sandbox` (E:162) — ed «E7 S1 tutto insieme». **In sicurezza, a voce alta: il sandbox misurato vale per la versione
misurata**, 158.0.8127.108 (E:13). Lo shell del Mac resta com'è (M13.4d).

**La versione ricordata** (risposta 274): il nodo scrive nella sua cartella di stato, nel file `chrome-version`, la versione con
cui un passo del browser è riuscito — riletta dopo il passo, dal file —, e la versione sopravvive a un riavvio. **Un lancio o un
protocollo falliti** — `browser.failed`, `browser.not_installed` — **con una versione che non è quella scritta** non sono un
errore come un altro: il codice diventa `browser.chrome_changed`, e il messaggio dice le due versioni e che la parte E della
misura si rifà; il resto della busta non cambia. Una versione che non si legge, o niente scritto ancora, non dicono niente; il nodo
con lo shell del lock non ricorda niente. Lo tengono i test della versione, con il runner del nodo che consegna il codice.

### 5. Il confine di una lettura viaggia nel suo ordine (risposta 273)

**Il nodo non legge `ELA_BROWSER_SITES`**, e i suoi tool del browser nascono senza siti. **L'ordine di `browser.read` porta
una chiave sua, `sites`**: i nomi di host dei siti dichiarati — mai un percorso né una query —, composti da `begin` dalla
stessa tupla con cui il Core costruisce il proprio tool, così che le due strade siano uguali (ADR 0038 §3). Il nodo **li
rivalida** con la grammatica di un nome di host del Core (`SITE_PATTERN`), **ne deriva da sé le origini `https`**, e **non
esegue un ordine di lettura che arriva senza**, o con un nome che non lo è: un risultato fallito, `node.no_sites`, prima di
aprire qualunque pagina. **Il valore arriva al tool per chiamata, accanto alla fermata** (la regola 59): `ToolPort.execute`
riceve `sites`, e una lettura su un nodo segue un rimando fra due siti dichiarati come sul Core. Nessun argomento riservato,
nessun tool per ordine. **`browser.read_as_you` non si mescola**: il suo confine è il solo sito della domanda, e la chiave
non c'è. **Per `browser.act`** il confine è già il sito della domanda (ADR 0052 §6), letto dagli argomenti: la chiave non
c'è, e una che arrivasse non si legge. **Una cucitura nominata sul nodo**, `NodeBrowser.origin`, sostituisce l'origine con un
server di loopback nei test del browser vero, come `Browsing.origin` sul Core; un test tiene che la produzione resti `https`.

**Le diagnostics del Core** (`GET /diagnostics`, `ela system diagnostics`) dicono una volta, alla riga «a read on a node
stays within», i siti entro cui resta una lettura su un nodo.

**Che cosa si rivede apertamente**: l'insieme chiuso delle chiavi dell'ordine — le sei di ADR 0038 §11, le condizioni di
M13.3, la riserva di M14.1 e ora `sites`, assente per ogni altra capability —; e **l'elenco dei siti, contenuto `LOCAL_ONLY`
che va a un nodo arruolato**, un ordine di lettura alla volta (ADR 0062; ADR 0074 §10, che teneva l'elenco fuori da ogni
frase).

### 6. La domanda di un gesto su un nodo, e la catena delle pagine che resta sul Core

**La domanda** (229 (c), 265): per un tool del browser che viaggia la domanda è **`asserted`** — il verifier è costruito
sul nodo, ed ELA non ha guardato quella macchina —, **con le parole di un browser e non di un disco**: «ELA has not opened that
page on that machine: what this question says of the page is what the plan asserts» (`UNSEEN_PAGE`), accanto alla macchina.
Nomina **l'indirizzo per intero** — come ADR 0052 §7 e come sul Core —, e per un gesto i campi e il click. Le superfici la
mostrano com'è, con l'etichetta di una pagina e non di un disco. **`browser.read` su un nodo non chiede**, come sul Core: è la
decisione di chi usa ELA del 2026-09-30. **Il nome della macchina è quello che il nodo dichiara, ed è il solo «dove» della
domanda**: per questo è limitato nei caratteri e nella lunghezza (`NODE_NAME_PATTERN`: lettere, cifre, lo spazio, il punto,
il trattino, il trattino basso, l'apostrofo e le parentesi, al più 64) — il Core rifiuta con un `422` un nome fuori, e il nodo
lo dice all'avvio dalle sue impostazioni. **Il nome predefinito, quello del sistema** (`platform.node`), **si adatta da sé**
(`machine_name`): ogni carattere fuori diventa `-`, ciò che passa i 64 si taglia, e una macchina senza nome è `node`; un nome che
già lo rispetta resta com'è. Solo un `ELA_NODE_NAME` scritto a mano fuori dalla grammatica è rifiutato. `NodeSettings` è una
sezione anche delle impostazioni del Core: il giro 48566618110 ha trovato un runner macOS con un nome di 91 caratteri, e senza
l'adattamento né il Core né il nodo partivano su quella macchina. **La riga dell'avvio di `ela node run` dice il nome adattato, e che è stato
adattato** (`name_said`, risposta 309): è il «dove» delle domande dei suoi step. Un nome scritto in `ELA_NODE_NAME` non lo dice nessuno.

**La catena delle pagine resta sul Core** finché una pagina non si tiene su un nodo fra due step (S4 di M13.11): uno step che
continua la pagina del suo task, e lo step prima che gliela lascia, **non vanno su un nodo**. **Una strada sola dal runner al
piazzamento** (risposte 254 e 278): il runner legge dal piano, con la funzione della stanza (`following`), se lo step continua e
se lascia la sua pagina, e lo dice all'orchestratore (`PageChain`); **l'autore no**, che nessuno leggerebbe. Il rifiuto è un
filtro duro suo, l'ottavo:

| # | Filtro | Regola | Rifiuto | Perché |
|---|--------|--------|---------|--------|
| F8 | pagina | `device.id == LOCAL_DEVICE_ID or not requirements.page_here` | `NO_PAGE_TO_CONTINUE` | nessuna pagina si tiene su un nodo fra due step, fino a S4: la catena resta dove sta la pagina |

**E la seconda porta**, per una storia che passa accanto al piazzamento: `asserted` rifiuta una chiamata che continua con
`browser.no_page_to_continue`, prima di ogni domanda. **S4 lo sostituisce** con «va dov'è la pagina»: il rifiuto è il punto da cui
S4 parte, non un vincolo che resta.

### 7. L'uccisione è dell'apertura che l'ha fatta (risposte 239 e 253)

**L'apertura ha un nome che il tool sceglie prima di chiamare `open`** — l'id del suo step — **e tiene in mano**; l'adapter
scrive sotto quel nome ciò che uccidono le chiusure di quell'apertura — i nomi dei processi con quanti di ciascuno, mai una riga
di comando né un percorso —: la chiusura della pagina, lo sguardo del verifier, l'apertura che fallisce o è cancellata. **Il tool
lo legge e lo toglie in un `finally`, anche quando è cancellato** (`killed_under`), e lo porta nel suo esito, alla chiave
`killed`; **l'uccisione alla scadenza del tool entra nell'esito `browser.timeout`** — il chiamante cancellato aspetta
l'uccisione. Due step non se la scambiano: ciascuno legge il suo nome. **L'audit dello step la porta**: `TOOL_EXECUTED` scrive
`killed` dall'esito, letto con la sua grammatica (`killed_of`: al più 64 nomi di `KILLED_NAME`, ciascuno con un conto intero
da uno in su); un nome fuori dalla grammatica il tool lo conta come `unnamed`. **Sul nodo** l'esito viaggia nella busta, e il Core
scrive l'audit dalla busta; **lo sguardo del verifier viene dopo `execute`**, e la busta rilegge il nome dell'apertura **dopo il
verdetto**; i nomi in busta hanno la stessa grammatica, e il Core risponde `422` a ciò che non la rispetta, come per
`audited_numbers`. **Sul Core** l'uccisione dello sguardo del verifier, che viene dopo l'audit dello step, è detta dove ELA dice
ogni uccisione di una chiusura, sullo stderr di `ela serve`; l'adapter tiene i nomi di al più 64 aperture (`KILLS_KEPT`), perché
uno che nessuno rilegge non resti per sempre. **Le chiusure di nessuno step** — la stanza, la scadenza di una pagina consegnata,
la fermata di ELA — restano dette come oggi; **sul nodo** scrivono sullo stderr di `ela node run`.

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `Browser` | §19 | async | `killed_under` |
| `AccountBrowser` | §19 | async | `killed_under` |

`open` riceve il nome dell'apertura, `opening`; `open_shown` anche.

### 8. L'uccisione al limite su Windows: il Job Object (229 (b), 245 (c), 266 (a))

`_killing` e `_alive` sono POSIX — `os.kill(pid, 0)` su Windows è un `CTRL_C_EVENT` —, e su un nodo Windows non girano. **Un job
per apertura**, creato dall'adapter che lancia il driver — chi uccide un processo è chi l'ha lanciato —, con
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` e **senza `BREAKAWAY_OK` né `SILENT_BREAKAWAY_OK`** (`WindowsJob`): il driver ci entra **fra
`_process_of` e il lancio del browser**, e ogni processo del browser nasce dentro; quando il nodo muore — anche chiuso con la X —
il kernel chiude la maniglia e il job muore con lui. **Misurato sul PC**: «C4 nel job» 9 su 9, anche annidato nel job di `uv`;
«C4 appeso, il job chiuso» e «il job muore con chi lo tiene» (D2) non lasciano niente; con il Chrome installato E4 ed «E7 S1 tutto
insieme» — dove `crashpad-handler` resta nel job, che non concede uscite (E:302).

**Al limite**, per ogni driver: **i membri letti per nome** (`JobObjectBasicProcessIdList`, ciascuno confermato sulla sua maniglia
— il nome dell'immagine e la nascita —) entro `MEMBERS_SECONDS`, e una lettura che non torna non ferma l'uccisione e dice
`members not read`; **la cartella temporanea del browser letta dal solo processo principale** — il figlio del driver che si chiama
`chrome.exe`, membro del job letto un attimo prima —, dentro PowerShell, da cui escono solo il numero e la cartella, mai una riga
di comando né un log: tenuta solo se è un profilo temporaneo di Playwright, una cartella e non un punto di rianalisi, **con il padre
nella `TEMP` del driver**; poi `TerminateJobObject`. **Il job vuoto** entro `GONE_SECONDS`, poi la cartella tolta. **Due
cammini**: un avvio abbandonato prima che il driver sia nel job termina il driver sulla maniglia che asyncio tiene; **la maniglia
del job si chiude solo dopo la fine del driver**, mai subito dopo `_shut` — ADR 0070 §4 ha misurato il driver vivo 20,5–37,6 ms
dopo `_shut`, e chiudere prima trasformerebbe una chiusura sana in un'uccisione. **Dopo una chiusura sana** il driver si aspetta
fino alla sua fine e il job si rilegge: **un membro vivo è un'uccisione**, detta come le altre (ADR 0072 §5).
***Rivisto il 2026-12-11*** (la 324 (c) del revisore): **prima di rileggerlo, il job aspetta che si svuoti da sé, per la grazia di
chiusura che l'adapter ha già** (`BROWSER_CLOSE_GRACE_SECONDS`, `emptied_by_itself`): **ciò che esce da sé non è un'uccisione**, e ciò
che resta oltre la grazia lo è, con il suo nome. Misurato sul runner (giro 48697107648): al primo lancio del Chrome installato il suo
processo principale avvia da sé `os_update_handler.exe --force-install`, circa quindici secondi dopo il lancio, e quello finisce da
solo 0,39 s dopo, codice 0; nei lanci dopo non nasce. Letto nel sorgente di Chromium, non misurato: il browser lo lancia da un compito
di fondo finché il Platform Experience Helper non è installato. **In sicurezza, a voce alta**: oltre la grazia ELA può interrompere un
programma di servizio di Chrome a metà del suo lavoro; che cosa ne segue per Chrome il sorgente pubblico non lo dice — il codice del
programma è in un sottomodulo che non è pubblico —, e dal lato del browser il suo avvio successivo ci riprova. Il `taskkill /T /F`
di Playwright resta sui cammini che non sono il limite (235; [M13.9f](../milestones/M13.9f.md)): al limite il job lo lascia senza
niente su cui agire (*inferenza*). **I due numeri di ADR 0070 §4** — `_shut` 30,0 s con uno scaricamento in corso, il driver vivo
20,5–37,6 ms dopo `_shut` — si ridichiarano qui per nome, sull'adapter come M13.11 lo lascia.

**Lo tengono i test del job di Windows**, con `cmd.exe` e `PING.EXE`: la maniglia chiusa termina tutto, un nipote nato dopo
l'assegnazione è dentro, un figlio che chiede di uscire resta dentro, i nomi letti dai membri; e con il Chrome del runner: una
pagina letta nel job, ogni renderer `Untrusted` con il token ristretto (S1.12), una chiusura sana che lascia il job vuoto — ***dal
2026-12-11***, vuoto da sé entro la grazia —, e
un'uccisione che non lascia niente.

### 9. Il debito di ADR 0066 §10, saldato: il conto dei giri del job ubuntu senza un errore del fixture

**La regola** è quella di ADR 0066 §10, «La regola, per M13.11» (decisione 45 di M13.13): ogni giro completo del job ubuntu senza
errori del fixture `nothing_left_behind` conta, con il suo commit e il suo run id, e con otto l'ADR di M13.11 paga il debito. **Il conto
è arrivato a otto al giro di `da241f8`** (run 44572230618, job ubuntu 135730145005, il primo push di questo branch), **e non si è mai
azzerato**: nessun giro ha mostrato il caso. **Al giro di `538b79f`** (run 48566618110, job ubuntu 149223019887) **il conto è a venti**:
quel giro è rosso per un test dei contratti — `ports.__all__` fuori ordine, riparato a `e8bb75f` —, non per il fixture, ed è completo.
Il registro, giro per giro, con le righe dei log contate, è nell'officina: `.git/m13.11-il-browser-sul-pc-reference/ci/giri.txt`, dopo
i sei di M13.13 (`.git/m13.13-reference/ci/giri.txt`).

**Che cosa si sa, e che cosa no**: la causa è stata trovata nel fixture `window` e riparata a `95874bd` (M13.10, decisioni 84–86);
questi giri la verificano su Linux nel solo senso che conta qui — il caso non si è mostrato —, non spiegano perché. **La difesa più
piccola resta il fixture stesso** (ADR 0065 §6): ciò che trova prima che un test cominci lo nomina con la riga di comando intera.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0019** §4 — il nodo entra in **due** regole del Guardian, tutte e due per togliere: `ELSEWHERE` di ADR 0068 e
  `ON_A_NODE` (§1).
- **ADR 0017** §4 — un ottavo filtro duro, F8, `NO_PAGE_TO_CONTINUE` (§6).
- **ADR 0038** §11 e §16 — le chiavi dell'ordine: `sites`, per `browser.read` e nessun'altra capability; e ciò che un ordine
  porta della sensibilità del task, l'elenco dei siti (§5).
- **ADR 0040** Conseguenze — `build_node` ha un settimo parametro dichiarato, `browser` (§2).
- **ADR 0048** §12 e §13 — la tabella di ciò che smette di essere provato, per le due capability del browser che viaggiano; e i
  pesi, riletti per il browser (§2, §3).
- **ADR 0052** §2, §10 e §14 — il perimetro: il Core, e un nodo con la riga del browser; l'ambiente chiuso su Windows, con il
  `PATH` vuoto e le variabili che libuv aggiunge dall'ambiente del driver; e «il nodo non lo fa: non costruisce il browser» (§2).
- **ADR 0054** §3 — la tabella delle due metà, per `browser.read` e `browser.act` (§2).
- **ADR 0062** il tetto di una policy — «i suoi siti sono contenuto `LOCAL_ONLY`» —: l'elenco dei siti dichiarati va a un
  nodo arruolato, nell'ordine di una lettura (§5).
- **ADR 0066** §10 — il debito ridichiarato, saldato: il conto dei giri del job ubuntu senza un errore del fixture (§9).
- **ADR 0068** §4 — «una regola sola lo legge, solo per togliere» diventa due; e `device_id=None` arriva al predicato come
  «non detto», non come un nodo: `ELSEWHERE` lo tratta com'era, `ON_A_NODE` no (§1).
- **ADR 0070** §4 — i due numeri ridichiarati per nome, sull'adapter come M13.11 lo lascia (§8).
- **ADR 0071** §2 — la tabella del predicato del suo giorno, senza `ON_A_NODE`; e `POLICY_VERSION`, che da `v0.5` passa a
  `v0.6` (§1).
- **ADR 0072** §1 e §5 — su Windows l'uccisione al limite è il job: i membri per nome, `TerminateJobObject`, il job vuoto; e
  dopo una chiusura sana un membro vivo è un'uccisione (§8).
- **ADR 0074** §10 — un elenco di siti non arrivava a niente fuori dal Core: ora va a un nodo, nell'ordine di una lettura
  (§5).

- **Regola di architettura 77**, `every-launch-is-named` (§4): ogni lancio di un programma in `src/` — per modulo, funzione e
  nome che lo avvia — sta nella sua tabella con la ragione per cui la cartella di un Chrome che avvia è di ELA, o per cui non avvia
  un browser; e `ignore_default_args` non si passa mai (267 (b)).

Con questo ADR le regole di architettura sono **settantasette**: la 77 è di questo. I contratti di import-linter restano
**sedici**; i port **trentasei**, le rotte dell'API **settantadue**, i comandi della CLI **trentanove**, le capability
**ventidue**, le identità del middleware **sei**.

### Ciò che questo ADR dichiara e non risolve

- **Una policy di Tommaso non copre più un gesto sul PC**: un piano che sul Mac gira senza domanda, sul PC chiede. Chi
  sceglie la macchina resta di M13.8.
