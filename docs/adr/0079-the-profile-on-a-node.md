# 0079. Il profilo di ELA su un nodo Windows: la cartella, il Chrome installato, la finestra del login

- **Stato:** **Proposta** il **2026-12-10**, con il codice dello strato S2 di [M13.11](../milestones/M13.11.md) (la 303 del
  revisore), sul branch `m13.11-il-browser-sul-pc`. **Diventa Accettata con un commit suo, dopo la prova a mano passata
  sull'ultimo commit del branch** (217). Le sezioni arrivano con il codice che descrivono, una alla volta: ciò che è scritto
  qui è ciò che il codice del commit fa.
  **Entra in `main` Proposta** (la 374, 2026-12-28): Tommaso ha rinviato la misura F e la prova a mano sul PC, e senza la prova passata non
  diventa Accettata. La prova si fa da `main`, il 6 gennaio 2027 o il primo giorno con il PC ([M13.11](../milestones/M13.11.md), la 373).
- **Data:** 2026-12-10
- **Riferimenti spec:** §19, §20, §29, §33, §57
- **Milestone:** [M13.11](../milestones/M13.11.md)

## Contesto

Fino a M13.11 il browser «con i tuoi account» gira solo sul Mac, con Chrome for Testing del lock, sulla cartella del profilo di
ELA (ADR 0063 §4: «Solo sul Mac», «mai il Chrome installato»). Lo strato S2 di M13.11 lo porta sul PC di chi usa ELA, un nodo
Windows, **nel Chrome installato** (267 (j)), sulla cartella di un profilo di ELA **di quel PC** — mai una copia di quella del
Mac —, dove chi usa ELA entra nei siti a mano, nella finestra del login, una volta per sito. Lo strato S1 — il browser senza
account su un nodo — è ADR 0075; la fermata fino al nodo è ADR 0080.

## Decisione

### 1. I sistemi misurati (S2, 1)

**«Solo sul Mac» e «mai il Chrome installato» cadono per un nodo Windows; «ciò che dura è la cartella» resta.** L'adapter del
profilo conosce **i sistemi misurati** (`MEASURED`): un Mac con Chrome for Testing, come prima — il Mac non cambia (267 (j);
M13.22) —, e Windows con **il Chrome installato** che il nodo trova all'avvio (ADR 0075 §4), lanciato **per percorso**
(`executable_path`) e **mai per un canale**, che su Windows cerca prima dove scrive l'utente. Un sistema che nessuno ha misurato
lo dice al primo uso (`BrowserUnsupported`). **Gli argomenti e le preferenze del profilo restano quelli del Core** (267 (f)):
niente password salvate, niente accesso a Chrome, niente sync.

### 2. La cartella del profilo sul PC (S2, 2–3)

**La fa il nodo**, con `mkdir(0o700)`: da Python 3.12.4 un DACL protetto, per il proprietario, il sistema e gli amministratori,
con pieni diritti sulla cartella e su ciò che tiene — `D:P(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)`, letto sul PC in
A4 (iv) (A:106). **Prima di ogni lancio il nodo la guarda sul percorso finale** — giunzioni sopra di lei, nomi corti, maiuscole
risolti dal sistema — e la rifiuta, ciascun rifiuto con la sua frase (`profile_folder.refusal`):

- **dentro la cartella dei dati di Chrome**, `%LOCALAPPDATA%\Google\Chrome` chiesta al sistema (`FOLDERID_LocalAppData`), **o
  che la contiene**: là sta il profilo di chi usa il PC (267 (b));
- **sotto una cartella che OneDrive sincronizza** — le variabili `OneDrive`, `OneDriveCommercial`, `OneDriveConsumer` —: le
  sessioni lascerebbero il PC;
- **una giunzione**, lei o la sua `Default`: una giunzione verso un altro profilo farebbe scrivere ELA lì;
- **su un volume di rete** — un percorso UNC, un'unità mappata, un `subst` —, dove il DACL non è quello locale e il Restart
  Manager non vede chi la tiene da un'altra macchina;
- **con un DACL che non è quello fatto** — protetto e nient'altro fra i suoi flag, le tre voci come insieme e ciascuna una volta,
  nessuna ereditata —, **o con un proprietario che non è l'utente del processo** (il `TokenUser`).

Il modo (`st_mode`, `0o777` su Windows) e `st_uid` lì non dicono niente, e non si leggono. **Lo sguardo del sistema** è in
`ctypes`, nel processo del nodo, senza un figlio a ogni lancio (`SystemLook`); i test del Mac nominano un finto, e i lettori veri
li tiene il job di Windows. **Il proprietario sul PC non è mai stato letto** (A4 (iv) stampava solo `D:`): lo dice la prova; sul
runner, con un token elevato, il proprietario può essere `BA`, e il test del job lo legge com'è. **Il file delle preferenze** si
scrive senza `O_NOFOLLOW`, che il Python di Windows non ha: lo fa nuovo `O_EXCL`, su un nome appena tolto.

### 3. Chi tiene la cartella, e il lucchetto fra due processi (S2, 4 e 7; risposta 284)

Sul Mac il browser lascia `SingletonLock`, un link che nomina il suo processo, e `ps` dice che processo è. **Su Windows** non c'è
quel link (A4 (ii)), né `ps` né `getuid`: **prima di ogni lancio il nodo chiede al Restart Manager chi tiene `lockfile`** — il file
che il processo principale del browser tiene aperto sulla cartella, e nessuno dopo una chiusura sana (C3; E3 con il Chrome
installato) —; la sessione chiede soltanto, niente si riavvia né si chiude (`RestartManager`). **Una cartella tenuta** è
`browser.profile_busy`, **con chi la tiene per nome** — i nomi delle applicazioni che il sistema dice, al più quattro e ciascuno
tagliato, nella frase del tool —; **un dubbio vale come occupato**: un Restart Manager che non risponde.

**Lo sguardo non basta fra due processi**: fra lui e il momento in cui il browser tiene `lockfile` girano l'avvio del driver, quello
di Chrome e la preparazione, che toglie gli scaricamenti della cronologia «perché la cartella è libera». **Il lucchetto**
(`FolderLock`): un file della cartella, `ELA.lock`, aperto e chiuso in esclusione — `msvcrt` su Windows, `fcntl` altrove —, **preso
dallo sguardo fino alla fine del lancio** dal nodo e da `ela node window` allo stesso modo, **mai aspettato**: chi lo trova preso è
rifiutato subito. Lo tengono un test con due processi su ogni sistema e, nel job di Windows, il Restart Manager vero su un file che
un figlio del test tiene aperto.
***Aggiunta il 2026-12-11*** (risposta 328 della review di M13.11): **una domanda alla volta al Restart Manager, in un processo**
(`ASKING`, `holders.py`). Misurato sul runner Windows nel giro 48761239757: mentre l'attesa della finestra chiedeva chi tiene
`lockfile`, una seconda domanda dello stesso processo si è sentita dire che **il processo stesso** lo teneva, accanto a Chrome; da
sola una domanda non nomina mai chi la fa (C3, E3, e la lettura subito dopo nello stesso giro). Il nodo chiede prima di un lancio e
quando gli si chiede se la cartella è libera, e niente teneva separate le due domande: **il nodo non deve mai trovare se stesso fra
chi tiene la sua cartella**, e con due domande insieme poteva — una cartella «occupata da Python», un rifiuto falso. Il nodo non apre
mai `lockfile`. Lo tiene un test del job di Windows, che a ogni giro rifà il difetto con due domande insieme senza il lucchetto e lo
vede sparire con `RestartManager`.

### 4. I tool del profilo sul nodo (S2, 8)

**Con la riga del browser** (`ELA_NODE_BROWSER=1`), **la riga del profilo** e **il Chrome trovato all'avvio**, un nodo Windows
costruisce `browser.read_as_you` e `browser.act_as_you` con i loro verifier (`carried`), e `VERIFIED_ON_THE_NODE` li prende —
**due**: `browser.login` resta sul Core (M13.21) —. **La riga del profilo è del nodo**: `ELA_BROWSER_PROFILE_DIR` nel suo `.env`,
letta con la regola del Core (`NodeProfileSettings`), una cartella di quella macchina e mai una copia di quella del Mac; **il
programma del vault resta del Core soltanto**. Senza la riga, o su un nodo che non è Windows, nessun tool «con i tuoi account» —
`MISSING_TOOL` sul Core — e la riga di `ela node run` lo dice. L'adapter del profilo divide con il browser vuoto l'ambiente chiuso e
la fermata: la fine del nodo chiude tutti e due. **Il confine** di un passo «as you» resta il sito della sua domanda, mai un elenco:
l'ordine non porta `sites` (273).
***Aggiunta il 2026-12-11*** (risposta 333 della review di M13.11, la regola 13; il dovere 6 dell'avversario di S2): **con il
profilo, la riga di `ela node run` dice anche che cosa tiene la cartella del PC** — se è collegata a un account e quante password ha
salvato il browser —, letti dall'adapter attraverso i suoi sguardi alla cartella come `ela browser status` li dice di quella del
Core; «not read» per ciò che non si legge; e **una cartella che non c'è ancora non si fa all'avvio**: la fa il primo uso. Il dovere
era scritto e non fatto; lo tengono i test di `tests/composition/test_the_profile_of_a_node.py`, con il rosso prima.

**I posti del nodo** (`NodeConfig.own()`) prendono **la cartella del profilo di ELA**, come sul Core, e — dove il sistema nomina i
dati locali dell'utente (`LOCALAPPDATA`) — **la cartella dei dati del Chrome installato**, che tiene il profilo di chi usa il PC: una
lettura o una scrittura di un nodo con la radice nella casa non le raggiunge (ADR 0068, ADR 0074).

Le due metà della fermata, nella forma di ADR 0054 §3 — sul nodo il punto è l'ordine mandato finché non c'è lo strato della
fermata (ADR 0080):

| Capability | `here` | `on_a_node` |
|---|---|---|
| `browser.read_as_you` | `the navigation` | la busta |
| `browser.act_as_you` | `the first gesture` | la busta |

**Che cosa smette di essere provato quando il verifier gira sul nodo**, nella forma di ADR 0048 §12:

| Capability | Il verifier legge | Dal nodo prova | Dal nodo non prova | Legge la macchina |
|---|---|---|---|---|
| `browser.read_as_you` | la pagina, nel browser del profilo del nodo che l'ha aperta | che il nodo dice di aver riguardato la pagina, ancora sul sito, e di averci trovato il testo che il piano chiedeva | che la pagina fosse quella; che il testo sia quello; che il profilo fosse quello di ELA; che a verificare sia stato il codice del Core | `True`, del nodo |
| `browser.act_as_you` | la pagina, nel browser del profilo del nodo che l'ha aperta, dopo i gesti | che il nodo dice di aver riguardato la pagina dopo i gesti, ancora sul sito, e di averci trovato il testo atteso | le stesse cose; che il gesto sia andato; che i campi riempiti siano quelli della domanda | `True`, del nodo |

### 5. I pesi, riletti per i due «as you»

**I pesi restano come sono** (ADR 0075 §3), e chi sceglie la macchina resta di [M13.8](../milestones/M13.8.md). **Lo stesso piano
«con i tuoi account» vede due profili diversi** secondo la macchina che vincono i pesi: sul Mac il profilo del Mac, sul PC quello
del PC, con login fatti a mano in due finestre diverse. Detto a voce alta; il proprietario è M13.8.

### 6. La finestra del login sul PC (S2, 7; 298; 300 (b), (c))

**La sola finestra di ELA sul PC**, e mai nel processo del nodo: la apre `window_alone` dell'adapter del profilo, **con lo stesso
sguardo e la stessa preparazione della finestra del prodotto** — la cartella e i suoi controlli (§2), le preferenze che tengono il
browser dal salvare le password e dal registrare un account Google —, **il lucchetto e il Restart Manager** (§3): su una cartella
tenuta è rifiutata, con chi la tiene. **Il Chrome installato da solo** (`window_arguments`): il programma, **`--user-data-dir` per
primo**, la cartella dei rapporti dei crash, gli argomenti della finestra del Mac e **i due del PC** — `--disable-breakpad` (285; il
PC soltanto, 298) e `--disable-extensions` (300 (c); nella finestra non misurato: lo esercita la prova) —, e l'indirizzo di un sito,
se c'è, per ultimo. **L'ambiente** (`window_environment`, 300 (b)): quello chiuso, con il `PATH` vuoto, più `HOMEDRIVE`, `HOMEPATH`,
`LOGONSERVER`, `SYSTEMDRIVE`, `SYSTEMROOT`, `TEMP`, `USERDOMAIN`, `USERNAME`, `USERPROFILE` e `WINDIR` con i valori del processo —
**misurati tutti insieme**: quale delle dieci serva davvero non è misurato. **Creata sospesa, messa in un job suo e poi fatta
ripartire**: niente di ciò che avvia nasce fuori. **Il lucchetto si lascia quando un processo del suo job tiene `lockfile`** della
cartella di ELA; una finestra che finisce subito — Chrome esce con il codice 21 su una cartella che un altro tiene (C3) —, o che non
lo tiene entro `HOLDS_SECONDS`, è chiusa e detta: **un Chrome che ripiegasse su un altro profilo non apre quella cartella**. Poi la
sua fine si aspetta; ciò che resta vivo nel job alla fine è ucciso e nominato. **«E3 la finestra prima» non è misurata** (E:277;
300 (d)): il lucchetto lo tengono il test con due processi e la prova.

**Il comando `ela node window [<indirizzo>]`**, in una seconda finestra di PowerShell sul PC, accanto a `ela node run`: un comando
**locale** del nodo, che non apre un client e la cui vita è quella della finestra. Legge il `.env` del nodo, fa l'avvio del browser
del nodo come `ela node run` — la riga del browser, quella del profilo, il Chrome installato — e chiama la finestra; senza il
profilo, o con un rifiuto dell'adapter, dice perché ed esce con `1` (`WindowRefused`). **L'ambiente della finestra è letto una
volta all'avvio**, nella composizione (`NodeBrowser.window_environment`). Ciò che alla fine resta vivo nel suo job è chiuso e detto;
un `Ctrl-C` chiude la finestra ed esce con `0`.

| `ela node window` | *(locale: la finestra del login sul PC)* | `0` `1` `2` |

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0024** §2 e §6 — i comandi locali sono tre: `ela node window` non apre un client, come `ela init` ed `ela serve`, ma la
  macchina su cui gira può rifiutarlo — una cartella del profilo tenuta, o non adatta —, ed esce con `1`; `3` resta di un client
  soltanto (§6).
- **ADR 0063** §4 — «Solo sul Mac» e «mai il Chrome installato» cadono per un nodo Windows; «ciò che dura è la cartella» resta
  (§1).
- **ADR 0068** §4 — i posti del nodo prendono la cartella del profilo e quella dei dati del Chrome installato (§4).
- **ADR 0074** — lo stesso: nessuna lettura né scrittura di un nodo raggiunge quelle due cartelle (§4).

Con questo ADR i comandi della CLI sono **quaranta**: il quarantesimo, `ela node window`, è di questo. Le regole di architettura
restano **settantasette**; i contratti di import-linter **sedici**; i port **trentasei**, le rotte dell'API **settantadue**, le
capability **ventidue**, le identità del middleware **sei**.

### Ciò che questo ADR dichiara e non risolve

- **I login che chi usa ELA fa nella finestra del PC restano nella cartella**, e ogni step «con i tuoi account» mandato al PC li usa,
  senza finestra; **un processo dello stesso utente li prende tutti**, lanciando il Chrome installato sulla cartella di ELA quando è
  libera, con una porta di debug: il confine dell'utente, come il segreto del nodo (ADR 0040 §2).
- **Ogni amministratore** ha accesso pieno per la voce `BA` del DACL; **le policy di Chrome della macchina** (`HKLM`) vincono sulle
  preferenze di ELA.
