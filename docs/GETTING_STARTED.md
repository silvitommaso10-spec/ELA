# Far partire ELA, e farle fare la prima cosa

Il giro completo, comando per comando, su una macchina vuota. Non serve `curl`: dopo M8.2 ELA si
guida dalla riga di comando (§54; ADR 0023 per il processo, ADR 0024 per la CLI).

Ogni output qui sotto è quello vero di una sessione reale — id e istanti a parte, che cambiano.
**Un blocco d'uscita è ciò che la CLI stampa**, e dove è lungo e se ne mostra un pezzo, le righe tolte
sono un `…`, sopra e sotto: un test confronta i blocchi di `ela task run` e di `ela approvals` con il comando
(M6.3b, M13.1c, M13.1d), e gli altri li prenderà M9.7.

### Come si leggono i comandi

Quello che sta fra parentesi angolari è un **segnaposto**: al suo posto va un valore vero, e le
parentesi **non si incollano**. `ela task run <id>` si scrive `ela task run 55ed2ab5-…`, mai
`ela task run <55ed2ab5-…>`. Sono tutti in questa tabella, con il posto da cui viene il valore:

| Segnaposto | Che cosa ci va | Da dove viene |
|---|---|---|
| `<questo repo>` | l'URL da cui cloni ELA | da dove hai preso il repository |
| `<id>` | l'id di un task | `ela task create`, oppure `ela task list` |
| `<approval-id>` | l'id di una richiesta di consenso | `ela approvals` |
| `<id del figlio>` | l'id del task di pianificazione di un task, o del task figlio di un gesto di una sessione guidata | `ela task plan <id>`, riga `planning` (§5); nelle prove lo scrive lo script della sezione: `scripts/prova_m14_2.py` nella sezione 24, `scripts/prova_m14_3.py` nella sezione 26, dal figlio che aspetta il tuo sì, `scripts/prova_m13_12.py` nella sezione 27, `scripts/prova_m13_10.py` nella sezione 29, `scripts/prova_m13_13.py` nella sezione 30 e `scripts/prova_m14_8.py` nella sezione 39 |
| `<nota>` | il nome della nota del passo 2 della sezione 24, o della sezione 39, unico per giro | lo scrive `scripts/prova_m14_2.py`, o `scripts/prova_m14_8.py`, al posto del segnaposto, con la data e l'ora |
| `<codice>` | il codice di arruolamento di un nodo | `ela node enroll`, stampato una volta sola |
| `<ip tailnet del Mac>` | l'indirizzo del Mac sulla tailnet | `tailscale ip -4`, sul Mac (§12) |
| `<nome della voce>` | una voce SAPI 5 installata sul PC | l'elenco del passo 3 di §12: sul PC di M12.4, `Microsoft Elsa Desktop` |
| `<chiave del modello del PC>` | la chiave Anthropic del nodo, mai quella del Core | la console Anthropic (§12, passo 4) |
| `<chiave del modello del Mac>` | la chiave Anthropic del Core, nella stessa workspace di quella del PC | la console Anthropic (§9, §23) |
| `<tetto in dollari>` | quanto il mese può spendere sulla chiave del modello, sotto il limite mensile dell'organizzazione | lo decidi tu (§9, §23) |
| `<id del companion>` | l'id della riga dell'iPhone nel registro | `ela device list`, colonna `ID` (§13) |
| `<id della console>` | l'id della riga del Command Center nel registro | `ela device list`, colonna `ID` (§14) |
| `<il piano del login>` | il file del piano del login dal vault della sezione 28 | nella prova è `docs/examples/login-news-ycombinator.json`, e lo dai allo script con `--login`; per un altro sito lo scrivi da `docs/examples/login-from-the-vault.json` |
| `<la cartella del profilo>` | la cartella in cui il browser di ELA tiene i siti in cui sei entrato | la scegli tu: sul Mac, fuori dal repository e da ciò che si sincronizza (sezione 28) |
| `<il programma del vault>` | il percorso assoluto del programma `bw` di Bitwarden | dove l'hai installato: `which bw` lo dice (sezione 28) |
| `<id della policy>` | l'id breve di una policy di §59, i primi otto caratteri del suo id | `ela policy list`, colonna `policy`; nella sezione 27 lo scrive `scripts/prova_m13_12.py`, dalla policy del passo 4 |
| `<id della policy 2>` | l'id breve della policy che la prova della sezione 32, o quella della sezione 34, crea al passo 2 | lo scrive `scripts/prova_m13_14.py` nella sezione 32, `scripts/prova_m13_15.py` nella sezione 34, dalla policy che hai creato al passo 2 |
| `<id della policy 3>` | l'id breve della policy che la prova della sezione 34 crea al passo 3 | lo scrive `scripts/prova_m13_15.py`, dalla policy che hai creato al passo 3 |
| `<id della policy 5>` | l'id breve della policy che la prova della sezione 32, o quella della sezione 34, crea al passo 5 | lo scrive `scripts/prova_m13_14.py` nella sezione 32, `scripts/prova_m13_15.py` nella sezione 34, dalla policy che hai creato al passo 5 |
| `<id della policy 6>` | l'id breve della policy che la prova della sezione 34 crea al passo 6 | lo scrive `scripts/prova_m13_15.py`, dalla policy che hai creato al passo 6 |
| `<id della policy 7>` | l'id breve della policy che la prova della sezione 32 crea al passo 7 | lo scrive `scripts/prova_m13_14.py`, dalla policy che hai creato al passo 7 |
| `<id della policy 8>` | l'id breve della policy che la prova della sezione 32 crea al passo 8 | lo scrive `scripts/prova_m13_14.py`, dalla policy che hai creato al passo 8 |
| `<id della policy 9>` | l'id breve della policy che la prova della sezione 34, o quella della sezione 35, crea al passo 9 | lo scrive `scripts/prova_m13_15.py` nella sezione 34, `scripts/prova_m13_17.py` nella sezione 35, dalla policy che hai creato al passo 9 |
| `<id della voce>` | l'id della voce del tuo vault per `news.ycombinator.com`, in una policy di login | lo leggi nell'app di Bitwarden; nella sezione 34 te lo chiede `scripts/prova_m13_15.py`, senza mostrarlo, e nel file della prova resta il segnaposto |
| `<dalle>` | l'ora in cui è cominciato il passo 13 della sezione 37, come la scrive `pmset -g log` | lo scrive `scripts/prova_m13_11.py` al posto del segnaposto |
| `<id del passo 2>` | l'id del task del passo 2 di §21, nel suo ultimo giro, o della sezione 25, o della sessione della sezione 26 | lo scrive `scripts/prova_m6_3c.py`, o `scripts/prova_m13_1e.py`, o `scripts/prova_m14_3.py`, al posto del segnaposto |
| `<id del passo 3>` | l'id del task del passo 3 di §21, nel suo ultimo giro, o della sezione 25 | lo scrive `scripts/prova_m6_3c.py`, o `scripts/prova_m13_1e.py`, al posto del segnaposto |
| `<id del passo 4>` | l'id del task del passo 4 di §21, nel suo ultimo giro, o della sezione 25 | lo scrive `scripts/prova_m6_3c.py`, o `scripts/prova_m13_1e.py`, al posto del segnaposto |
| `<id del passo 5>` | l'id del task del passo 5 della sezione 25 | lo scrive `scripts/prova_m13_1e.py` al posto del segnaposto |
| `<id del passo 6>` | l'id del task del passo 6 della sezione 25 | lo scrive `scripts/prova_m13_1e.py` al posto del segnaposto |
| `<id di chi ha risposto>` | l'id dell'identità che ha detto no, nel passo della sezione 25 | lo scrive `scripts/prova_m13_1e.py`, da `GET /tasks/<id>`, al posto del segnaposto |
| `<nome di chi ha risposto>` | il nome che il registro dà a chi ha detto no | lo scrive `scripts/prova_m13_1e.py`, da `GET /devices`, al posto del segnaposto |
| `<porta>` | la porta su cui ELA ascolta | `ela diagnostics`, riga `addresses` (§14) |
| `<radice del PC>` | la cartella del PC dentro cui ELA può leggere e scrivere | la scegli tu, sul PC: una cartella che c'è, e che non contiene né sta dentro `$HOME\.ela` o `$HOME\ELA` (§17, passo 2) |
| `<id della voce configurata>` | l'id della voce online che usi | `uv run ela voice`, riga `online voice`: lo scrive `scripts/prova_m13_1c_m13_1d_m9_6.py` al posto del segnaposto (§22) |

## 0. Che cosa serve

Python 3.12+, [uv](https://docs.astral.sh/uv/), e il repository:

```
git clone <questo repo> && cd ELA
uv sync
```

E, da M13.4, il browser che ELA usa — lo shell di Chromium della versione che il lock nomina, circa
100 MB da scaricare, in `~/Library/Caches/ms-playwright` —, una volta per macchina e di nuovo quando
il lock porta un Playwright nuovo. `uv sync` non lo scarica, e senza di lui i test del browser
falliscono dicendo questo comando:

```
uv run playwright install --only-shell chromium
```

Da qui in poi i comandi si scrivono `uv run ela …`. Se preferisci scrivere solo `ela`, attiva il
virtualenv (`source .venv/bin/activate`).

## 1. `ela init` — la configurazione

```
uv run ela init
```

```
wrote .env (mode 600) with a fresh ELA_API_TOKEN. It is not printed here: read it from the file.
next:
  write ELA_FS_ROOT, ELA_FS_SCOPE, ELA_TERMINAL_PROGRAMS and ELA_BROWSER_SITES in .env   # no default, and no start without
  uv run alembic upgrade head   # ELA does not migrate on start-up (ADR 0006)
  ela serve                     # ELA creates its database directory and workspace
```

Scrive **un solo file**, `.env`, con un token generato e permessi `0600`. Il token **non viene
stampato**: sta nel file, e da lì lo leggono sia ELA sia la CLI. Sotto al token trovi **le righe
obbligatorie** — `ELA_FS_ROOT`, `ELA_FS_SCOPE`, da M13.2 `ELA_TERMINAL_PROGRAMS` e da M13.4
`ELA_BROWSER_SITES` —, commentate
con un esempio: ELA non ha un default per loro e non parte finché non le scrivi (qui sotto). Poi ogni
altra variabile commentata accanto al suo default: di quelle si tocca solo ciò che si vuole cambiare.

Se `.env` esiste già, `init` **non lo tocca**: dice quali variabili facoltative quel file non
imposta, e se manca `ELA_API_TOKEN`, o una delle righe obbligatorie, esce con `2` e dice che cosa
scrivere. Per vederlo, in una cartella vuota (`~/ELA` è la cartella in cui hai clonato ELA):

```
cd "$(mktemp -d)" && uv run --project ~/ELA ela init
uv run --project ~/ELA ela init; echo "exit $?"
```

La seconda volta il file c'è già e resta com'è, le righe obbligatorie non stanno fra quelle «con il
default di ELA», e l'uscita è `exit 2` con:

```
ela: .env does not set ELA_FS_ROOT, ELA_FS_SCOPE, ELA_TERMINAL_PROGRAMS and ELA_BROWSER_SITES, and ELA does not start without them: they have no default. Write them, for example:
    ELA_FS_ROOT=/Users/you
    ELA_FS_SCOPE=["Documents", "Desktop"]
    ELA_TERMINAL_PROGRAMS=[]
    ELA_BROWSER_SITES=[]
The folder is yours: ELA does not create it and does not choose it. It may be your home, and never a folder above it.
The folders are one line of JSON, each relative to ELA_FS_ROOT, and each must be there when ELA starts; a command of terminal.run starts from the first one. [] is not an answer: the scope opens at least one folder.
The programs are one line of JSON, each relative to / — usr/bin/git is /usr/bin/git —, and [] is an answer: no program at all.
The sites are one line of JSON, each a host name alone — example.com, without https:// —, and [] is an answer: no site at all.
```

Fino a M13.1b `init` diceva che il token era «the only variable ELA requires» e, su questo stesso
file, «nothing required is missing»: se lo leggi ancora, stai girando su codice precedente.

***Riscritto il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): fino a M13.17 gli esempi
erano `ELA_FS_ROOT=/Users/you/Documents` ed `ELA_FS_SCOPE=ELA`, e la riga dei file non aveva una nota sua.

**Nella verifica a mano di M13.1b, il 2026-09-22**: la seconda chiamata è uscita con `2` e ha
nominato `ELA_FS_ROOT` ed `ELA_FS_SCOPE`, le obbligatorie di allora; `ELA_TERMINAL_PROGRAMS` è
entrata con M13.2, `ELA_BROWSER_SITES` con M13.4.

Il database e il workspace stanno di default in `~/.ela/`. Per tenerli altrove, togli il commento
a `ELA_DB_URL` e `ELA_WORKSPACE_DIR` nel `.env` appena scritto.

### Due righe che **devono** essere scritte: le cartelle dei tuoi file

Da M13.1 ELA legge e scrive file **fuori dalla sua workspace**, e il confine glielo dichiari tu.
Sono due righe, e **non hanno un default**: finché mancano, `ela serve` non parte e lo dice.

```
ELA_FS_ROOT=/Users/tu/Documenti
ELA_FS_SCOPE=["ELA"]
```

`ELA_FS_ROOT` è una cartella **tua**, e ELA non la crea mai: se non c'è, ELA non parte e lo dice —
e se sparisce dopo l'avvio, ogni chiamata rifiuta con `fs.no_root` —, invece di inventarsi un posto
che non hai scelto. **Da M13.17 `ELA_FS_SCOPE` è un elenco**, una riga di JSON: le cartelle dentro la
radice che le capability dei file possono toccare, ciascuna relativa alla radice — con l'esempio qui
sopra una sola, `/Users/tu/Documenti/ELA`. **Ogni cartella dell'elenco la crei tu, prima di avviare
ELA**: all'avvio ELA la guarda, la apre e la richiude senza leggerne i nomi, e se non c'è non parte.
La riga di prima, `ELA_FS_SCOPE=ELA` senza le parentesi, è rifiutata con la sua riscrittura, e `[]` è
rifiutato. **La prima cartella dell'elenco è quella da cui parte un comando del terminale.** I piani
d'esempio di questa guida scrivono in `ELA/`, sotto questa radice.

La radice può anche essere **la tua home**, con l'elenco delle cartelle che vuoi aprire — per esempio
`ELA_FS_ROOT=/Users/tu` ed `ELA_FS_SCOPE=["Documents", "Desktop"]` —: è la sezione 35. Ciò che è aperto
lo dicono `ela serve` all'avvio e `uv run ela diagnostics`, alla riga `files`.

Che cosa ELA rifiuta all'avvio, e perché il messaggio te lo dice invece di lasciartelo scoprire:

- una radice che **è, o sta dentro**, ciò che ELA usa per esistere — la workspace, il database, le
  catture, il segreto di un nodo, `~/.ela`, il suo stesso codice —, e una radice **sopra la tua
  home**, come `/Users`. Da M13.17 la radice **può contenere** i posti di ELA, e può essere la home:
  nessuna lettura e nessuna scrittura dei file di ELA — `fs.read`, `fs.write` e i file dal browser — li
  raggiunge, a ogni uso, con un sì o con una policy; un programma che lanci con `terminal.run` sì, perché
  la cartella di un comando non è un confine;
- una cartella dell'elenco che non c'è, che è un file, un link, un posto di ELA, o che il sistema non
  lascia guardare;
- una radice che è un **link simbolico**. Su macOS è la forma che `~/Documents` prende quando
  «Scrivania e Documenti» di iCloud Drive è attivo: punta la variabile alla cartella vera,
  altrimenti ogni chiamata fallirebbe una per una senza spiegare perché;
- una radice che non esiste.

***Riscritto il 2026-11-19*** (M13.17): fino a M13.17 qui c'era una cartella sola, `ELA_FS_SCOPE=ELA`, che «la crea la
prima scrittura», e una radice che non poteva contenere i posti di ELA — «per questo `~` non va bene: contiene `~/.ela`».

**Scrivere qui dentro è irreversibile**: `fs.write` è la prima capability `HIGH` di ELA, ti chiede
il permesso **ogni volta**, e nessuna policy potrà mai coprirla in anticipo — il rollback (§37) non
esiste ancora.

### Una riga che **deve** essere scritta: i programmi che ELA può lanciare

Da M13.2 ELA esegue anche programmi, e **quali** lo dichiari tu, in una riga di JSON senza default:

```
ELA_TERMINAL_PROGRAMS=[]
```

`[]` è una risposta, non un errore: nessun programma, e ogni richiesta di lanciarne uno è negata prima
di chiederti niente. Come dichiararne, e che cosa vuol dire, sta nella [§16](#16-il-terminale-la-prova-a-mano-di-m132).

### Una riga che **deve** essere scritta: i siti che il browser di ELA può aprire

Da M13.4 ELA apre pagine in un browser suo, vuoto, e **quali siti** lo dichiari tu, in una riga di
JSON senza default — un nome per sito, senza `https://`:

```
ELA_BROWSER_SITES=[]
```

`[]` è una risposta: nessun sito. Che cosa vuol dire dichiararne uno — ELA lo può **leggere senza
chiederti niente**, e per compilarvi un modulo ti chiede ogni volta — sta nella
[§20](#20-il-browser-la-prova-a-mano-di-m134). **Se il tuo `.env` è di prima di M13.4, `ela serve` non
parte finché non aggiungi questa riga.**

**Da M14.2 un piano lo può scrivere anche il modello** (§5), e una lettura di un sito dichiarato è un GET
che lui compone: può portare al sito parole del tuo obiettivo — nel percorso, nella query —, e se il sito
fa qualcosa su un GET, lo fa. Il piano lo leggi prima di avviarlo, con i suoi argomenti; ma dichiara solo
siti a cui una lettura non fa fare niente.

**Da M14.3 il modello guida il browser da una frase** (sezione 26, [ADR 0060](adr/0060-guided-browser.md)), e ogni lettura
della sessione è un GET che compone **mentre la sessione gira**: non lo leggi prima — il tuo sì nomina la frase, i siti,
il modello, il costo e la durata, non gli indirizzi —, e dentro i siti della sessione una lettura non chiede. Quel GET può
portare al sito parole della frase **e del testo delle pagine lette nella sessione**, e se il sito fa qualcosa su un GET,
lo fa. Si accetta perché le pagine sono pubbliche e il browser è vuoto. Il vincolo di sopra vale di più: **dichiara solo
siti a cui una lettura non fa fare niente.** Una sessione può solo stringere questa riga: un sito che non c'è qui è negato
a ogni suo gesto.

## 2. `alembic upgrade head` — lo schema

```
uv run alembic upgrade head
```

ELA **non migra all'avvio** (ADR 0006): una migrazione è un'operazione da eseguire
consapevolmente. Se te ne dimentichi, l'avvio si ferma dicendo esattamente questo comando.

## 3. `ela serve` — il processo

In un terminale:

```
uv run ela serve
```

```
INFO:     Uvicorn running on http://127.0.0.1:8351 (Press CTRL+C to quit)
```

Solo loopback: `ELA_API_HOST` accetta unicamente un indirizzo di questa macchina (ELA sulla rete
è la storia dei nodi, §56). Ogni rotta è dietro il token, `/health` compresa.

Gli altri comandi vanno in un **secondo terminale**, nella stessa directory (è lì che c'è il
`.env` con il token).

## 4. `ela health` e `ela diagnostics` — ELA è viva, e com'è fatta

```
uv run ela health
```

```
status    ok
database  ok
now       2026-09-07T14:24:54.378792Z
```

`ok` sul database vuol dire che ELA ha fatto un giro vero fino a SQLite: un health che risponde
senza toccare niente direbbe solo che il processo è acceso.

```
uv run ela diagnostics
```

```
version                0.1.0
database               sqlite:////tmp/elareal/ela.db
workspace              /tmp/elareal/workspace
user                   user
providers              anthropic: UNAVAILABLE
task types             analysis, classification, coding, extraction, planning, reasoning, routine
default profile        balanced
capabilities           core.echo, workspace.write_note, model.complete
tools                  core-echo, workspace-notes, model-complete
devices                local: available
tasks                  —
approvals waiting      0
recovered at start-up  0 failed, 0 skipped, 0 expired
```

`anthropic: UNAVAILABLE` è normale su una macchina senza chiave: il provider è registrato e lo
dice, ELA parte lo stesso e uno step `model.complete` fallirebbe senza toccare la rete. Per dargli
una chiave, `ELA_ANTHROPIC_API_KEY` nel `.env`.

`diagnostics` non stampa mai un segreto e mai contenuto tuo: dice **a che cosa** ELA è collegata,
non che cosa sta facendo.

## 5. Il primo task

Un task nasce da ciò che hai chiesto, e non ha ancora un piano:

```
uv run ela task create "il mio primo task"
```

```
id        55ed2ab5-94aa-581f-9468-c4d247d9fe04
state     CREATED
goal      il mio primo task
created   2026-09-07T14:25:27.988196Z
deadline  —
plan      —
```

Tieni da parte l'`id`: lo vogliono i comandi che seguono.

### Il piano lo scrive ELA, o lo scrivi tu

Da M14.2 ELA ha un **Planner** (§13): `ela task plan <id>`, **senza** `--file`, gli chiede il piano. Il Planner
non chiama il modello da sé: crea un **task di pianificazione**, figlio del tuo, il cui unico step è una domanda
al modello — e quella domanda, come ogni chiamata che spende, **chiede il tuo sì**, con il caso peggiore e ciò che
resta del mese (§23). Dopo il sì — `ela task approve <id del figlio> --approval <approval-id>` —, di nuovo
`ela task plan <id>`: il modello scrive il piano, ELA lo controlla con le stesse funzioni che decideranno quando
gira, e il task va in coda. **Non parte da solo**: lo leggi con `ela task show <id>` — chi l'ha scritto, e per
ogni step gli argomenti e le condizioni —, e lo avvii tu, con `ela task run <id>`. Di un task finito
`ela task show` dice anche **perché è finito**, nella riga `reason` sotto `state` — da M13.1e, la stessa ragione
di `ela task run` —, e per un no **chi ha risposto**, nella riga `answered by`. Serve una chiave e un tetto
(§9, §23); senza tetto la pianificazione è negata prima della domanda, e la ragione dice quale riga manca. La
prova a mano è la [sezione 24](#24-il-planner-la-prova-a-mano-di-m142).

Il piano lo puoi anche **scrivere tu**, ed è ciò che fa questo primo giro. Ne trovi uno pronto in
[`examples/first-task.json`](examples/first-task.json): due step, il secondo dipendente dal primo —
un `core.echo` che non chiede niente a nessuno, e un `workspace.write_note` che chiede il tuo
consenso. Il file spiega da sé, nella chiave `_nota`, perché lo chiede.

```
uv run ela task plan <id> --file docs/examples/first-task.json
```

Cioè, con l'id stampato qui sopra e senza le parentesi:

```
uv run ela task plan 55ed2ab5-94aa-581f-9468-c4d247d9fe04 --file docs/examples/first-task.json
```

```
id        55ed2ab5-94aa-581f-9468-c4d247d9fe04
state     QUEUED
goal      il mio primo task
plan      be397065-1fc4-4ff2-8ead-c7e76657e7be
```

Il file viene mandato com'è. La sua forma è quella di un **piano scritto a mano**, non versionata: può
cambiare senza preavviso, e non conviene costruirci sopra niente di duraturo. ELA lo controlla prima di
metterlo in coda — ogni step con una capability sola del catalogo e almeno una condizione che il suo
verifier sa controllare —, e un piano che non lo è torna indietro subito, con lo step per numero.

## 6. `ela task run` — ELA si ferma e chiede

```
uv run ela task run <id>
```

```
outcome        waiting_approval
reason         —
state          WAITING_APPROVAL
steps handled  9c5b8f26-1a2b-4c3d-8e4f-000000000001, 9c5b8f26-1a2b-4c3d-8e4f-000000000002
stopped step   —
```

Il primo step — l'echo — è stato eseguito; sul secondo ELA si ferma e chiede. Sotto `steps handled`
ci sono gli step che questa corsa ha **trattato** — quelli su cui ELA ha dato la sua risposta:
eseguiti, falliti, negati, o fermi sul tuo consenso —, e dopo `waiting_approval` l'ultimo è quello su
cui si è fermata: un id lì sotto non vuol dire che lo step sia stato eseguito (M6.3b, ADR 0051). **Non è per il
rischio:** `workspace.write_note` è LOW (§29), perché è lo *scope* a proteggerla — può scrivere
solo dentro la cartella autorizzata — e per questo la capability non richiede da sé
un'autorizzazione. A chiederla è lo **step**, che nel file dichiara `requires_authorization`. Il
Guardian ne domanda una quando la capability *oppure* lo step ne vogliono una: un piano può
alzare l'asticella su sé stesso, non abbassarla. Nessun tool viene eseguito senza una decisione
del Guardian, e nel dubbio la decisione è «no» (§33).

```
uv run ela approvals
```

```
approval              47fbce38-66ab-519c-b7dc-8cce4bd4a7f2
task                  55ed2ab5-94aa-581f-9468-c4d247d9fe04
capability            workspace.write_note
what                  Writes a note at a path inside the authorised notes folder.
risk                  LOW
may go                LOCAL_ONLY
question expires      2026-09-07T09:12:00+00:00
grant if you say yes  1 use, within 60 minutes
step goal             scrivere la nota del primo task
declared              —
targets               workspace/notes/first-task.md
target                —
does                  —
asks                  workspace.write_note on workspace/notes/first-task.md for step 9c5b8f26-… (scrivere la nota del primo task): workspace.write_note requires an authorization: none was given
```

**Un blocco per domanda, e mostra tutto ciò che la domanda nomina**: è la condizione per cui una
superficie può offrirti un sì (M13.1, ADR 0045 §11). Le due scadenze dicono ciascuna di chi è: la
domanda smette di poter essere risposta a un istante, e il permesso che un sì crea vive per un altro. I
trattini non sono buchi — `declared` è vuoto perché questa capability non dichiara argomenti da mostrare;
`target` e `does` perché lo strumento delle note non descrive prima che cosa tocca: quelli che lo fanno —
un file fuori dalla workspace in §15, un programma in §16 — chiamano la riga del bersaglio con la loro
parola, `file` e `program`.

Leggi la richiesta, poi rispondi. Il «sì» e il «no» hanno due comandi, perché sono due risposte
(§62):

```
uv run ela task approve <id> --approval <approval-id>
uv run ela task deny    <id> --approval <approval-id>
```

L'`--approval` è obbligatorio apposta: un «sì» si dà a una domanda che si è letta.

## 7. Di nuovo `run`, e il lavoro è fatto

```
uv run ela task run <id>
```

```
outcome        completed
reason         —
state          COMPLETED
steps handled  9c5b8f26-1a2b-4c3d-8e4f-000000000002
stopped step   —
```

Il secondo `run` esegue solo ciò che restava: il primo step era già fatto, e rifarlo sarebbe
rifare un lavoro che nessuno ha chiesto due volte (il ciclo è ri-entrante, ADR 0019).

La nota è sul disco, dove `diagnostics` diceva che sta il workspace:

```
cat ~/.ela/workspace/workspace/notes/first-task.md
```

```
Primo task di ELA: eseguito dal Task Runner, autorizzato dall'utente.
```

(`workspace/` due volte non è un refuso: la prima è la directory del workspace, la seconda è il
percorso che lo step ha chiesto — ogni percorso che un tool scrive è relativo alla radice.)

E il task lo racconta step per step:

```
uv run ela task show <id>
```

```
id        55ed2ab5-94aa-581f-9468-c4d247d9fe04
state     COMPLETED
goal      il mio primo task
created   2026-09-07T14:25:27.988196Z
deadline  —
plan      be397065-1fc4-4ff2-8ead-c7e76657e7be

STEP                                  STATE      RISK  CAPABILITIES          GOAL
9c5b8f26-1a2b-4c3d-8e4f-000000000001  COMPLETED  SAFE  core.echo             dire ciao, per vedere che la catena gira
9c5b8f26-1a2b-4c3d-8e4f-000000000002  COMPLETED  LOW   workspace.write_note  scrivere la nota del primo task
```

La colonna `RISK` è quella che il **piano** dichiara, e dice LOW perché LOW è quello del catalogo
(§29). Non è il campo che ha fatto fermare ELA: quello era `requires_authorization` dello step.

E ciò che i tool hanno **prodotto** si legge da qui:

```
uv run ela task results <id>
```

```
STEP                                  CAPABILITY            STATUS     TOOL             WHEN
9c5b8f26-1a2b-4c3d-8e4f-000000000001  core.echo             SUCCEEDED  core-echo        2026-09-07T14:25:29.104882Z
9c5b8f26-1a2b-4c3d-8e4f-000000000002  workspace.write_note  SUCCEEDED  workspace-notes  2026-09-07T14:25:31.733601Z

core.echo — step 9c5b8f26-1a2b-4c3d-8e4f-000000000001
  message  ciao, sono ELA

workspace.write_note — step 9c5b8f26-1a2b-4c3d-8e4f-000000000002
  path   workspace/notes/first-task.md
  bytes  70
```

È l'unico comando che ti restituisce il **contenuto**: il registro dice che cosa è successo
(§32), questo dice che cosa è stato prodotto (§63). Con una chiave del provider, è qui che
trovi la risposta del modello.

## 8. Il registro, e la sua catena

Tutto ciò che ELA ha fatto è nel registro append-only (§32):

```
uv run ela audit tail -n 6
```

```
WHEN                         EVENT                  ACTOR                       TASK        SUMMARY
2026-09-07T14:25:31.728943Z  AUTHORIZATION_GRANTED  USER:user                   55ed2ab5-…  grant: authorization … for workspace.write_note from approval …
2026-09-07T14:25:31.731288Z  PERMISSION_DECIDED     SYSTEM:permission-guardian  55ed2ab5-…  decide: ALLOWED workspace.write_note (LOW): workspace.write_note is covered by authorization …
2026-09-07T14:25:31.733601Z  TOOL_EXECUTED          ELA:ela                     55ed2ab5-…  execute: SUCCEEDED workspace.write_note by workspace-notes
2026-09-07T14:25:31.735295Z  EXECUTION_VERIFIED     ELA:ela                     55ed2ab5-…  verify: passed workspace.write_note by workspace-notes-verifier
2026-09-07T14:25:31.737529Z  STEP_COMPLETED         ELA:ela                     55ed2ab5-…  complete_step: step … RUNNING -> COMPLETED
2026-09-07T14:25:31.741590Z  TASK_COMPLETED         ELA:ela                     55ed2ab5-…  complete: EXECUTING -> COMPLETED
```

(gli id sono accorciati qui per stare nella pagina; la CLI li stampa interi, perché servono al
comando dopo.)

Il registro non porta **mai** gli argomenti di una chiamata né l'output di un tool: registra i
bersagli, non il contenuto (§57). E si può verificare:

```
uv run ela audit verify
```

```
entries    24
head hash  005f3d15618aa7ba04b426d18521fc20f3d944f689f22ec19b7ec77cc9c265a6
```

Ogni riga porta l'hash della precedente: cambiarne una, toglierne una o riordinarle rompe la
catena, e `verify` dice **dove**. Se tieni da parte quei due numeri fuori dal registro, diventa
visibile anche una coda tagliata.

## 9. Gli altri comandi

```
uv run ela task list --state QUEUED     # i task, filtrabili e limitabili
uv run ela task cancel <id> --reason …  # fermare un task è tuo, sempre (§65)
uv run ela task results <id>            # ciò che i tool hanno prodotto
uv run ela device list                  # i nodi, e se ELA li userebbe adesso
uv run ela provider list                # i provider, con lo stato che dichiarano
```

Ogni comando di lettura ha `--json`, che stampa la risposta dell'API così com'è: la tabella è per
te, il JSON è per uno script.

### Quando avrai una chiave

C'è un secondo esempio, [`examples/ask-model.json`](examples/ask-model.json): un piano con un solo
step `model.complete`, cioè una domanda a un modello. Si usa come il primo — `task plan`, `task
run`, il consenso, `task run` — e la risposta si legge con `ela task results`.

**Da M14.1 una chiamata che spende parte solo sotto un tetto mensile** ([ADR 0057](adr/0057-spending-cap.md)).
Senza la riga del tetto lo step è negato **prima della domanda**, e la ragione nomina la riga; con il tetto e senza
chiave è negato perché non si può limitare, `provider.unavailable`, **senza toccare la rete**. Per farlo girare, due
righe nel `.env` e `ela serve` riavviato:

```
ELA_ANTHROPIC_API_KEY=<chiave del modello del Mac>
ELA_SPENDING_CAP_USD=<tetto in dollari>
```

Il tetto sta **sotto** il limite mensile dell'organizzazione che imposti nella console di Anthropic, nella pagina
Billing: quello copre ogni chiave, anche ciò che spende fuori da ELA. La domanda di `ask-model.json` dice quanto può costare la chiamata — il caso peggiore,
0,086804 $ su Opus 5.6, e fino a M14.1d 4,065536 $ — e quanto resta nel mese; `uv run ela spend` dice dove sei. Tutto il resto, con il PC, è §23.

Un secondo step che salvasse la risposta in una nota non è ancora esprimibile: gli argomenti di
uno step stanno nel piano, e nessun dato passa da uno step al successivo (ADR 0018 §6). È il primo
limite che incontrerai davvero.

## 10. Quando qualcosa non va

I codici di uscita sono un contratto (ADR 0024 §6):

| Uscita | Vuol dire | Che cosa fare |
|---|---|---|
| `0` | fatto | — |
| `1` | ELA ha risposto, e la risposta è un errore | leggi il messaggio: è quello dell'API |
| `2` | configurazione o invocazione sbagliata: a ELA non è arrivato niente | `ela init`, o rileggi il comando |
| `3` | nessuno risponde: ELA non è avviata | `ela serve` nell'altro terminale |

Un «no» di ELA e un'ELA spenta non escono mai con lo stesso codice: uno script che riprova al
`3` non deve riprovare all'`1`.

## 11. Questa macchina come nodo, e la prova che il lavoro è avvenuto altrove

Da M12.3 questo Mac può essere **anche un nodo**: un secondo processo che prende le chiamate del
Core, le esegue con i suoi tool e riporta l'esito. Serve un **terzo terminale** — il nodo è un
comando in primo piano, come `ela serve`, e non c'è un servizio di sistema: finché ELA non ha un
eseguibile firmato suo, il permesso resta del terminale (ADR 0029 §16). Il prezzo è dichiarato: il
nodo vive quanto la finestra.

Questa sezione non si può verificare da `pytest` — la suite non apre prese di rete, per scelta —
ed è per questo che è scritta qui, comando per comando.

Nel **secondo** terminale, quello dei comandi, si conia un codice:

```
uv run ela node enroll --privacy TRUSTED
```

```
code                                            privacy   expires at
<codice>                                        TRUSTED   ...
```

Il codice si stampa **una volta**. Nel **terzo** terminale si avvia il nodo e lo si incolla quando
lo chiede — non si vede mentre lo si scrive, ed è voluto: un segreto sulla riga di comando finirebbe
in `ps` e nella cronologia della shell.

```
uv run ela node run --join
```

```
Enrollment code:
```

Da quel momento il nodo ha la sua identità in `~/.ela/node.json` — due campi, `0o600` — e non serve
più `--join`: le volte successive basta `uv run ela node run`. Nel secondo terminale il nodo si
vede:

```
uv run ela device list
```

Compare accanto a `local`, `available`, con i suoi **quattro** tool: `core-echo`, `model-complete`,
`voice-speak`, `voice-speak-online`.

**La prova, come è stata fatta in M12.3** (il 2026-09-12). Un task dichiarato `TRUSTED` con uno step
`voice.speak`, e le tre cose da guardare:

```
uv run ela task create "dì una frase" --privacy TRUSTED
uv run ela task plan <id> --file docs/examples/speak-on-a-node.json
uv run ela task run <id>
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

L'ultimo `run` **non** è di troppo: la consegna del nodo chiude lo step, e il piano lo fa avanzare
la chiamata successiva (ADR 0038 §11). La prima volta la risposta è `assigned` con l'id
dell'assegnazione e la sua scadenza; la seconda, `completed`.

1. **Si sente parlare** — e l'albero dei processi mostra `say` sotto il **nodo**, non sotto il
   Core. È l'unica prova che l'esecuzione è avvenuta nell'altro processo. `uv run` lascia un
   processo intermedio, quindi `say` è un **nipote** e non un figlio: si guarda con
   `pstree -p <pid del nodo>`, oppure, senza installare niente,

   ```
   for k in $(pgrep -P <pid del nodo>); do pgrep -P $k -l; done
   ```

   Misurato il 2026-09-12 su questa macchina: `say` discendeva dal pid del nodo, e dal Core mai.
2. `uv run ela audit tail` porta un `TOOL_EXECUTED` che **nomina il device_id del nodo**, e un
   `DEVICE_SELECTED` che l'ha scelto.
3. **Il Core spento a metà**: `Ctrl-C` sul primo terminale fra l'esecuzione e la consegna, poi
   `uv run ela serve` di nuovo. Il nodo ritenta, consegna la busta che teneva, e `ela task show
   <id>` dice `completed`. È la storia 11 del contratto, con due processi veri.

**E la prova negativa**, che è quella che dice dove finisce tutto questo: uno step
`workspace.write_note` sullo stesso task **non** va al nodo. Il `DEVICE_SELECTED` della nota sceglie
`local`, «1 of 2 node(s) eligible», e con `uv run ela audit tail --task <id> --json` fra i suoi
candidati il nodo porta `"refusals": ["UNVERIFIABLE"]`: il verifier di quella capability
rileggerebbe la workspace del **Core**, e potrebbe rispondere «sì» per una nota che il nodo non ha
mai scritto. Quattro capability su otto viaggiano; queste no.

**Riletta sul codice il 2026-09-17, e non rieseguita.** Due cose di questa sezione non sono più come
la prova le ha viste. La prima è il testo del rifiuto: la frase
`UNVERIFIABLE (workspace.write_note: its verifier reads this machine)` il codice la scrive soltanto
quando **nessun** nodo è idoneo, e qui `local` lo è. La seconda pesa di più: **su una macchina sola
lo step non va più al nodo.** Da M12.3c l'alimentazione si legge, e il nodo e `local` leggono la
stessa: `local` vale 20 (la rete) più la corrente, il nodo 5 (la rete) più 10 (libero) più la stessa
corrente — 30 a 25 con il Mac attaccato, 20 a 15 staccato. Il 2026-09-12 il nodo vinceva perché
dichiarava una corrente che non aveva letto. **La prova con due macchine, che si riproduce, è la
§12.**

## 12. Un PC Windows come nodo, con il Core su questo Mac

Da M12.4 un PC Windows è un nodo come il Mac della §11, con lo stesso ciclo: il **Core** resta su
questo Mac, il **nodo** gira sul PC, e i due si parlano attraverso la tailnet. Sul PC i comandi sono
di **PowerShell**, in una finestra da utente normale; sul Mac, del terminale.

Gli output qui sotto sono quelli della prova a mano del **2026-09-17**, con il Core su questo Mac
(tailnet `100.76.92.39`) e il nodo sul PC `DESKTOP-QQ0GSE2` (tailnet `100.92.165.124`, Windows 11
10.0.26200, Python 3.12.10); ***dal 2026-09-28 (M6.3b)*** i blocchi di `ela task run` del passo 6
sono scritti come la CLI li stampa oggi — la riga degli step si chiama `steps handled`, non più
`steps executed`, e la colonna è di 15 —, con gli id e le ragioni di quella prova e le righe `reason`
e degli step che la guida aveva tolto. Dove un passo non è stato rieseguito perché una misura lo
aveva già coperto, è detto lì. Il trascritto integrale sta in `.git/m12-reference/ela-prova-a-mano.txt`.

Sul PC servono Windows 10 o 11, Tailscale acceso sulla stessa tailnet del Mac, [uv](https://docs.astral.sh/uv/),
il repository in `$HOME\ELA` con `uv sync --locked`, e un Python **3.12.4 o successivo**: su
Windows il nodo rifiuta una 3.12 più vecchia, perché lì la cartella del segreto non sarebbe
protetta (M12.4, dec. B).

**Sul PC ELA si lancia con `uv run python -m ela.cli`, mai con `uv run ela`.** `uv sync` ricostruisce
`ela.exe`, il lanciatore dell'ambiente virtuale: è un file nuovo e senza firma, e con lo Smart App
Control acceso Windows lo blocca — «Un criterio di controllo dell'applicazione ha bloccato il file»,
os error 4551 (prova a mano di M13.3, 2026-09-26). `python -m ela.cli` fa girare lo stesso codice
attraverso l'interprete, che è firmato. **Non spegnere lo Smart App Control** per aggirarlo: una volta
spento, non si riaccende.

### 1. Sul Mac: il Core dal codice giusto, e anche sulla tailnet

**Il Core deve girare dal codice del branch del nodo Windows**, o il piano d'esempio e la lettura
dell'alimentazione non ci sono: nella prova il primo avvio è stato fatto da `main`, e `task plan` è
morto con `No such file or directory` sul file del piano. Se il branch è già aperto in un worktree,
`git checkout` lo rifiuta, e si va sul commit staccando la testa:

```
git fetch && git checkout --detach origin/m12.4-node-windows
uv sync --locked && uv run alembic upgrade head
```

```
HEAD is now at 2fd2def docs(m12.4): la review di ADR 0040 …
```

Poi l'indirizzo sulla tailnet:

```
tailscale ip -4
```

```
100.76.92.39
```

(l'indirizzo è quello misurato il 2026-09-17; nella prova il `.env` del Mac lo aveva già, e il
comando non è stato rieseguito.) Quell'indirizzo va nel `.env` del Mac, e il Core si avvia nel primo
terminale:

```
ELA_API_TAILNET_HOST=<ip tailnet del Mac>
```

```
uv run ela serve
```

```
INFO:     Started server process [...]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

(queste tre righe sono del primo avvio della prova, quello da `main`; dopo il checkout il trascritto
riporta la sola `Application startup complete.`) Il Core ascolta sul loopback **e** sulla tailnet;
ogni rotta resta dietro il token.

### 2. Sul PC: il Mac risponde

```powershell
Test-NetConnection <ip tailnet del Mac> -Port 8351
curl.exe -s -o NUL -w "%{http_code}`n" "http://<ip tailnet del Mac>:8351/health"
```

```
InterfaceAlias   : Tailscale
SourceAddress    : 100.92.165.124
TcpTestSucceeded : True
401
```

Il Core risponde e rifiuta una richiesta senza token, che è ciò che deve fare. (Misurato il
2026-09-17 con lo stesso Core sulla stessa tailnet, e per questo non ripetuto durante la prova.)

### 3. Sul PC: quale voce

```powershell
$list = @'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name + ' | ' + $_.VoiceInfo.Culture.Name }
$s.Dispose()
'@
& "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -EncodedCommand ([Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($list)))
```

```
Microsoft Elsa Desktop | it-IT
Microsoft Zira Desktop | en-US
```

(l'elenco è quello di P3, riscritto nella forma che stampa lo script di questa sezione: lì i campi
erano quattro, con il genere e `enabled`.) Su questo PC l'unica voce `it-IT` che SAPI 5 elenca è `Microsoft Elsa Desktop`, ed è il
`<nome della voce>`. Le voci «OneCore» delle impostazioni di Windows non compaiono qui, e il nodo non
le può usare. (Misurato il 2026-09-15, non ripetuto durante la prova.)

### 4. Sul PC: il `.env` del nodo — senza `ela init`

`ela init` **non** si usa sul PC: scrive il `.env` con una funzione che Windows su Python 3.12 non
ha, e un nodo non ha bisogno del token del Core. Il file si scrive così, e il modo conta:
`[IO.File]::WriteAllText` scrive UTF-8 **senza BOM**, mentre `Set-Content` e `Out-File` di
PowerShell 5.1 ne mettono uno, e con il BOM la prima variabile del file verrebbe ignorata **in
silenzio**.

```powershell
$lines = @'
ELA_NODE_CORE_URL=http://<ip tailnet del Mac>:8351
ELA_VOICE_NAME="<nome della voce>"
ELA_ANTHROPIC_API_KEY=<chiave del modello del PC>
'@
[IO.File]::WriteAllText("$HOME\ELA\.env", $lines)
Get-Content "$HOME\ELA\.env"
```

Nella prova di M12.4 il file è stato scritto **senza** la terza riga, perché su nessuna delle due macchine
c'era ancora una chiave del modello (da M14.1 c'è, §23):

```
ELA_NODE_CORE_URL=http://100.76.92.39:8351
ELA_VOICE_NAME="Microsoft Elsa Desktop"
```

Da sapere prima di andare avanti:

- **`ELA_MODEL_ROUTES` deve essere uguale a quella del Mac.** Se il `.env` del Mac la imposta,
  copia quella riga identica in questo file; se non la imposta, non scriverla — nella prova il Mac
  non la impostava. Con due tabelle diverse ogni chiamata a un modello che il PC esegue fallisce la
  verifica sul Mac: è la seconda prova negativa del passo 8.
- **Nessun `ELA_NODE_PERFORMANCE`** e nessun tratto: chi parla lo decide ciò che le macchine
  leggono di sé, non una dichiarazione (passo 6).
- **La chiave è del PC** e non viaggia mai con il lavoro: il Core manda la chiamata, il nodo usa la
  sua. Da M14.1 sta nella **stessa workspace** della chiave del Mac — la workspace tiene insieme le due chiavi di ELA,
  e la sua spesa nella console è quella di ELA —, sotto il limite mensile dell'organizzazione, e il PC **non ha un
  tetto suo**: `ELA_SPENDING_CAP_USD` è una riga del Core, e il nodo spende solo ciò che il Core gli ha
  prenotato con l'ordine (§23). Il file sta in `$HOME\ELA` con i permessi della cartella del profilo — lo leggono i processi
  del tuo utente, lo stesso confine del segreto del nodo.
- **Da M13.3, una riga facoltativa: `ELA_FS_ROOT`**, la cartella in cui il nodo può leggere e scrivere
  per `fs.read` e `fs.write` (ADR 0048 §7). Sul nodo è **sola** — niente `ELA_FS_SCOPE`: lo scope resta
  uno, sul Core — e segue le regole della radice del Core: esiste, non è un link, non contiene e non
  sta dentro `$HOME\.ela` né `$HOME\ELA`. Senza la riga il nodo non dichiara i due tool, e lo dice
  all'avvio. La prova di M13.3 l'aggiunge al file in §17, passo 2.
  ***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md) §2): le regole della radice
  del Core sono cambiate, e quelle del nodo con loro. Da M13.17 la radice del nodo **può contenere** `$HOME\.ela`,
  `$HOME\ELA` e gli altri posti del nodo — nessuna lettura e nessuna scrittura dei file del nodo li raggiunge —, e può essere la
  home del nodo; non può esserne uno né starci dentro, e non può stare sopra la home. Il giorno in cui il PC prende
  `main` con M13.17, una radice che oggi il nodo rifiuta perché contiene un suo posto sarà ammessa.

### 5. Il nodo: arruolato dal Mac, avviato sul PC

Sul Mac, nel secondo terminale, un codice:

```
uv run ela node enroll --privacy TRUSTED
```

```
kz5OC1S7mRM…
```

(il comando stampa una tabella — il codice, la privacy, la scadenza — come nella §11; il trascritto
della prova ne ha tenuto il solo codice, e qui è troncato: vale una volta sola ed è scaduto.) Il
codice si stampa una volta e vale dieci minuti. Sul PC:

```powershell
Set-Location $HOME\ELA
uv run python -m ela.cli node run --join
```

```
Enrollment code:
```

Incolla il codice quando compare — non si vede mentre lo scrivi, ed è voluto. Se lo incolli monco, il
nodo lo dice e non parte:

```
ela: this code did not enrol the node (unauthorized). A code is good once and for ten minutes: ask the Core for another one.
```

Arruolato, il nodo ha la sua identità in `$HOME\.ela\node.json`, in una cartella con i permessi
ristretti a te, SYSTEM e Administrators; le volte dopo basta `uv run python -m ela.cli node run`.
**Lascia aperta questa finestra**: il nodo vive quanto lei, e chiuderla con la X lo ferma senza
chiudere niente. Mentre gira non stampa niente.

In una **seconda** finestra di PowerShell, il firewall:

```powershell
Get-NetFirewallApplicationFilter | Where-Object Program -like '*python*' | Get-NetFirewallRule | Select-Object DisplayName, Direction, Action, Enabled
```

Nella prova non ha stampato **nessuna riga**, e non è comparso nessun dialogo: il nodo chiama il
Core, non ascolta niente.

Sul Mac:

```
uv run ela device list
```

```
NAME             ID                                    OS       AVAILABLE  STATUS   LAST SEEN                    REVOKED  TOOLS
local            6c38f1c5-6cda-5680-8a7a-4f061588deed  MACOS    yes        UNKNOWN  2026-09-17T20:42:51.528882Z  —        core-echo, workspace-notes, model-complete, perception-screen, listen, perception-screen-text, voice-speak, voice-speak-online
DESKTOP-QQ0GSE2  5ddae87a-6eb1-4fb0-947c-f912fce6c026  WINDOWS  yes        IDLE     2026-09-17T20:42:56.806628Z  —        core-echo, model-complete, voice-speak
```

Il PC compare accanto a `local`, sistema `WINDOWS`, disponibile, e con **tre** tool. Non
`voice-speak-online`: sul PC la voce online non ha un riproduttore, e il nodo non promette ciò che la
macchina non sa fare.

**`local` può comparire `no` / `UNKNOWN`**, ed è così che va oggi — nella prova è successo in altre
due letture, alle 20:26 e alle 20:51: il Core manda il proprio battito solo all'avvio e a ogni
`task run` (ADR 0023 §5-bis e §9; M12.3c ha lasciato fuori scope un battito periodico), quindi fra
un run e l'altro la sua riga scade rispetto al TTL. Non tocca il piazzamento — che avviene subito dopo il battito di un `run` — ma la lista lo
mostra come assente (osservato nella prova, ed è fra le cose da riesaminare di M12.4).
***Superato da M13.3*** (ADR 0048 §2): il Core batte per `local` prima di ogni piazzamento e a un
periodo di un terzo del TTL, quindi `local` resta disponibile fra un `run` e l'altro; resta `UNKNOWN`
soltanto il suo **stato**, che `local` non riporta.

### 6. Il Mac a batteria, e il PC che parla

**Stacca l'alimentatore del Mac**, e lascialo staccato fino alla fine della sezione. È ciò che
manda il lavoro al PC, ed è letto, non dichiarato: il Mac a batteria vale 20 punti (la rete),
il PC a corrente 25 (la rete 5, la corrente 10, libero 10). Con il Mac attaccato vincerebbe lui,
30 a 25, e parlerebbe il Mac. ***Superato da M13.3*** (ADR 0048 §13): il Core osserva lo stato di
`local` e la corrente vale 20 — il Mac a batteria e libero 30, il PC 35; attaccato, il Mac 50. Vince
chi vinceva, per la ragione giusta.

```
uv run ela task create "fai parlare il PC" --privacy TRUSTED
uv run ela task plan <id> --file docs/examples/speak-on-a-node.json
uv run ela task run <id>
uv run ela approvals
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

Il primo `run` si ferma sul consenso; dopo l'approvazione il secondo risponde `assigned`, e lo step
è del PC:

```
outcome        waiting_approval
reason         —
state          WAITING_APPROVAL
steps handled  5a1e0c3d-7b2f-4e8a-9c41-000000000001
stopped step   —
```

```
outcome        assigned
reason         step 5a1e0c3d-7b2f-4e8a-9c41-000000000001 assigned to node DESKTOP-QQ0GSE2 (5ddae87a-6eb1-4fb0-947c-f912fce6c026) as assignment 0fa13927-593d-46f7-b5e2-744dde2c15aa, due by 2026-09-17T20:46:46.808533+00:00
state          EXECUTING
steps handled  —
stopped step   —
```

Sotto `assigned` nessuno step è trattato: lo step è del PC, la risposta la darà lui, e il `reason`
lo nomina.

**Il PC parla**, con la voce di Elsa — una frase di tre quarti di minuto, lunga apposta per le prove
di questo passo e del passo 7. Nella prova l'albero dei processi e il Core spento a metà sono stati
fatti su un **secondo** task con lo stesso piano: gli output dei due punti qui sotto sono di quello,
il resto del passo è del primo task.

1. **L'albero dei processi, sul PC**, nella seconda finestra, mentre parla:

   ```powershell
   function Show-Tree($id, $depth = 0) {
     Get-CimInstance Win32_Process -Filter "ParentProcessId=$id" | ForEach-Object {
       ('  ' * $depth) + "$($_.ProcessId) $($_.Name)"; Show-Tree $_.ProcessId ($depth + 1)
     }
   }
   Get-CimInstance Win32_Process -Filter "Name='uv.exe'" | ForEach-Object { "$($_.ProcessId) uv.exe"; Show-Tree $_.ProcessId 1 }
   ```

   ```
   4428 uv.exe
     32904 ela.exe
       27772 python.exe
         8748 python.exe
           32832 powershell.exe
   ```

   `powershell.exe` è in fondo alla catena che parte da `uv.exe`: la voce è figlia del nodo, e i due
   `python.exe` sono il lanciatore del venv e l'interprete vero (P4).
2. **Il Core spento a metà**: `Ctrl-C` sul primo terminale del Mac mentre il PC parla, poi
   `uv run ela serve` di nuovo. Il nodo, finita la frase, ha trovato il Core appena riacceso, e ha
   consegnato la busta che teneva: nessun intervento sul PC. (Nella prova è successo due volte — al
   cambio di commit del passo 1 e qui — e il nodo ha riagganciato da solo tutte e due.)

Quando la frase è finita e il nodo ha consegnato, sul Mac:

```
uv run ela task run <id>
uv run ela audit tail --task <id> -n 20
```

```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

`steps handled` è vuoto anche qui: lo step l'ha chiuso la consegna del PC, e questa corsa ha solo
chiuso il task.

```
2026-09-17T20:43:53.955644Z  DEVICE_SELECTED     SYSTEM:device-orchestrator  place step 5a1e0c3d-…: DESKTOP-QQ0GSE2 (5ddae87a-6eb1-4fb0-947c-f912fce6c026) with 25 points, 2 of 2 node(s) eligible
2026-09-17T20:44:46.800192Z  TASK_STARTED        ELA:ela                     start: QUEUED -> EXECUTING (on device 5ddae87a-6eb1-4fb0-947c-f912fce6c026)
2026-09-17T20:44:46.806755Z  PERMISSION_DECIDED  SYSTEM:permission-guardian  decide: ALLOWED voice.speak (MEDIUM): voice.speak is covered by authorization ed2d7872-…
2026-09-17T20:45:27.463987Z  TOOL_EXECUTED       ELA:ela                     execute: SUCCEEDED voice.speak by voice-speak
2026-09-17T20:45:27.479103Z  EXECUTION_VERIFIED  ELA:ela                     verify: passed voice.speak by voice-speak-verifier
2026-09-17T20:45:54.306784Z  TASK_COMPLETED      ELA:ela                     complete: EXECUTING -> COMPLETED
```

Il `DEVICE_SELECTED` nomina il PC «with 25 points», e il `TOOL_EXECUTED` porta il `device_id` del PC
— quello di `ela device list` — quando si legge con `--json`. I punti di **tutti e due** i candidati,
con i loro componenti, si vedono nel JSON del passo 8: qui l'`audit tail` è stato letto senza.

### 7. `Ctrl-C` sul nodo, mentre parla

Un terzo task, con lo stesso piano, fino a `assigned`; poi, quando il PC comincia a parlare, `Ctrl-C`
**nella finestra del nodo**, e nella stessa finestra:

```powershell
"exit=$LASTEXITCODE"
```

```
exit=0
```

Nella prova la voce si è fermata subito, l'uscita è stata `0`, e **non** è comparsa nessuna riga
`Exception ignored`: è la traccia che la sonda di P4 lasciava e che il nodo non deve lasciare. Poi il
nodo si riavvia con `uv run python -m ela.cli node run`.

**Che cosa ne è stato del task interrotto non è stato letto** (2026-09-17): la lettura è stata
saltata durante la prova. Per il Core è un nodo che ha taciuto, e l'assegnazione scade — ma qui non
c'è l'output che lo mostra. ***Letto il 2026-10-07***, con la prova a mano di M14.1 (§23, passo 6):
`Ctrl-C` sul nodo del PC a metà chiamata, la presa scaduta in 125 secondi, e il task `FAILED` con
`execution.interrupted`, non rieseguito.

### 8. Le prove negative

**Una nota non va al nodo.** `docs/examples/first-task.json` ha due step: un `core.echo`, che
viaggia, e un `workspace.write_note`, che no.

```
uv run ela task create "una nota" --privacy TRUSTED
uv run ela task plan <id> --file docs/examples/first-task.json
uv run ela task run <id>
```

Il primo `run` risponde `assigned`: l'echo è del PC. Dopo qualche secondo, il tempo che il nodo
consegni:

```
uv run ela task run <id>
uv run ela audit tail --task <id> -n 10 --json
```

Il secondo `run` chiude l'echo e si ferma sul consenso della nota, e nel registro il
`DEVICE_SELECTED` della nota sceglie `local`:

```
20:56:11.722534Z DEVICE_SELECTED  place step 9c5b8f26-…-000000000002: local (6c38f1c5-…) with 20 points, 1 of 2 node(s) eligible
    candidates:
      6c38f1c5-…  points 20  components {traits 0, network 20, performance 0, power 0, workload 0, status 0}  refusals []
      5ddae87a-…  points 25  components {traits 0, network 5, performance 0, power 10, workload 0, status 10}  refusals ["MISSING_TOOL", "UNVERIFIABLE"]
```

Il PC porta **due** rifiuti: `MISSING_TOOL`, perché non ha `workspace-notes`, e `UNVERIFIABLE`,
perché il verifier della nota rileggerebbe la workspace del Mac, dove il PC non ha scritto niente.
Aveva più punti del Mac e non è stato scelto. Il consenso della nota si nega con `ela task deny`.

**Una tabella di rotte diversa fa fallire la verifica** — **non eseguita il 2026-09-17**, perché non
c'era ancora una chiave del modello né sul Mac né sul PC, e senza chiave `model.complete` fallisce
prima della verifica con `provider.unavailable`. **Da M14.1 è il passo 7 di §23**, con le chiavi e con lo
script, ***ed è passata il 2026-10-07*** sulle due macchine: il risultato del PC `SUCCEEDED` sul nodo, e il task
`FAILED` con `model.routed_as_asked (model.misrouted)`. Qui sotto i comandi a mano. Il Core prenota il caso peggiore di Opus 5.6, la sua rotta; il PC chiama Haiku, che
ci sta dentro. Ferma il nodo con `Ctrl-C`, aggiungi al `.env` del PC una riga che il Mac non ha, e riavvialo:

```powershell
[IO.File]::AppendAllText("$HOME\ELA\.env", "`nELA_MODEL_ROUTES={""reasoning"": {""providers"": [""anthropic""], ""profile"": ""cheap""}}`n")
uv run python -m ela.cli node run
```

Sul Mac, il piano con uno step `model.complete`:

```
uv run ela task create "una domanda" --privacy TRUSTED
uv run ela task plan <id> --file docs/examples/ask-model.json
uv run ela task run <id>
uv run ela approvals
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
uv run ela task run <id>
uv run ela audit tail --task <id> -n 10 --json
```

Atteso: il PC risponde con la sua chiave e con il profilo della sua tabella, `cheap`; il Mac
ricalcola la rotta con la sua, che per `reasoning` dice `quality`, e la verifica fallisce —
nell'`EXECUTION_VERIFIED`, `model.misrouted`, «the call did not go where the policy routes it». Poi
si toglie quella riga, riscrivendo il `.env` con il blocco del passo 4, e si riavvia il nodo.

### 9. I numeri della prova (M12.4, dec. J)

Quattro numeri, **nessuno preso con un cronometro a mano**: ciascuno ha già un registro che lo
scrive. Misurati il 2026-09-17, Core su questo MacBook Air, nodo sul PC `DESKTOP-QQ0GSE2`,
attraverso la tailnet. **Il Mac era a batteria** per i numeri 1 e 4 e per la prima delle due letture
del 2 e del 3: l'alimentatore è stato riattaccato alla fine del passo 8, e le due letture stanno a
cavallo di quel momento.

1. **Dal piazzamento alla consegna**, dalla differenza fra i `created_at` dell'audit — tutte e due
   ore del Core, e il secondo è l'istante in cui il Core ha ricevuto la consegna:
   - `voice.speak`, la frase di 571 caratteri: `TASK_STARTED` 20:44:46,800 → `TOOL_EXECUTED`
     20:45:27,464 = **40,7 s**; sul task con il Core riavviato a metà, **40,4 s**. Quasi tutto è
     parlato: al ritmo di P3-bis, 75 ms per carattere, 571 caratteri varrebbero 43,1 s — **più**
     dell'intervallo intero —, quindi su questa frase Elsa ha parlato a non più di 71 ms per
     carattere, e ciò che la rete e la presa aggiungono resta sotto quello che la misura distingue.
   - `core.echo`: `STEP_STARTED` 20:55:32,270 → `TOOL_EXECUTED` 20:55:32,627 = **0,36 s**.
   - **È il piazzamento, non la presa**: il Core non scrive un evento quando il nodo prende il
     lavoro, e il numero comprende l'attesa del nodo fino alla sua richiesta successiva.
2. **Il long-poll attraverso la rete.** Fra due letture di `ela device list --json` a 280 s di
   distanza, il terminale del Core ha stampato **10 coppie**
   `"POST /nodes/work HTTP/1.1" 204 No Content` e `"POST /nodes/heartbeat HTTP/1.1" 200 OK`: dieci
   richieste tenute aperte per la finestra e chiuse dal Core, **nessuna caduta**, e il nodo non è mai
   uscito. (Sono `POST`, non `GET`.) Al riavvio del nodo la porta sorgente cambia e compaiono
   `GET /nodes/me` e `PUT /nodes/me`: il nodo rilegge la sua riga e si riannuncia.
3. **Il giro del nodo contro il TTL del battito.** Il `last_seen_at` del PC è passato da
   20:57:40,150 a 21:02:20,151 — 280,0 s — con 10 battiti in mezzo: **28,0 s per giro**, contro i
   **60 s** di `ELA_DEVICE_HEARTBEAT_TTL_SECONDS`, un margine di 2,1×. Su una macchina sola, in
   M12.3, erano ~33 s.
4. **I punti di §17.** Il PC «with 25 points», `2 of 2 node(s) eligible`; nel JSON, `local` 20
   (rete 20) e il PC 25 (rete 5, corrente 10, libero 10), con il Mac a batteria.

Nessuno di questi numeri ha fatto ritarare niente: i pesi di §17, la finestra di long-poll e il TTL
del battito restano quelli (M12.4, dec. J).

## 13. L'iPhone come companion: vedere e rispondere da lontano

L'iPhone **non è un nodo**: non prende lavoro, non esegue tool, non manda battiti. È l'unica
identità che *guarda e risponde* — le domande che aspettano, i task vivi e gli ultimi finiti, il sì,
il no, e fermare un task —, e lo fa da una pagina che ELA serve, nel browser del telefono (M12.5,
ADR 0043).

Serve la tailnet del §12: l'iPhone con Tailscale, sulla stessa rete del Mac.

**1. Conia il codice del companion, al Mac.** È lo stesso comando dei nodi, con il ruolo:

```
uv run ela node enroll --privacy TRUSTED --role companion
```

Il codice dura dieci minuti e si usa una volta sola. Si copia con un **doppio clic** sulla cella
`CODE` (misurato: il doppio clic prende il codice intero) e arriva sull'iPhone con gli **Appunti
universali** — copiato sul Mac, incollato sul telefono, senza passare da nessun'altra parte.

`--privacy TRUSTED` non è un dettaglio: è **il tetto di ciò che il telefono può vedere**. Un task
`LOCAL_ONLY` — il default di ogni task — resta sul Mac: la pagina ne mostra l'id, lo stato, la
capability e il rischio, e dice di rispondere dal Mac.

**2. Arruola il browser, sull'iPhone.** Apri

```
http://<ip tailnet del Mac>:<porta>/companion/
```

**nel browser predefinito del telefono** — quello che si apre quando tocchi un collegamento. La
pagina chiede un codice: incollalo, lascia `IOS` nel campo Sistema, dai un nome, invia. Da lì in poi
il browser porta la sua credenziale in un cookie, e la pagina si apre da sola.

Perché proprio il predefinito: lo Shortcut e il tocco di una notifica aprono **quello**, e un cookie
messo in un altro browser lì non si vede. Cambiare browser predefinito vuol dire riarruolarsi.

**3. Il campanello (facoltativo).** Senza, il telefono vede ogni domanda quando apri la pagina; con,
te lo dice. Conia l'argomento di ntfy **senza stamparlo** — è una credenziale durevole: chi lo
conosce legge i campanelli e può suonarne di falsi —, scrivendolo in coda al `.env` e mettendolo
negli appunti:

```
uv run python -c "import secrets,pathlib,subprocess; t=secrets.token_urlsafe(16); pathlib.Path('.env').open('a').write(f'\nELA_NTFY_TOPIC={t}\n'); subprocess.run('pbcopy', input=t, text=True)"
```

Poi installa **ntfy** dall'App Store, tocca «Subscribe to topic» e **incolla** l'argomento: è negli
appunti del telefono, con gli Appunti universali. Riavvia `ela serve`.

Che cosa esce da ELA, per intero: il titolo `ELA` e una riga come `WAITING APPROVAL · MEDIUM`.
Niente dello scopo, niente degli argomenti, niente del contenuto — il campanello è un campanello, non
una lettera. Il tocco apre la pagina della domanda, con un tocco solo.

**4. Lo Shortcut, per aprire la pagina senza digitare.** In Comandi: un'azione sola, **«Apri URL»**,
con l'indirizzo del passo 2. Chiamalo **«Cruscotto»**: è il nome che Siri riconosce anche a telefono
bloccato (chiede il codice di sblocco e poi apre). «ELA» da solo Siri non lo capisce. Lo Shortcut non
contiene nessun segreto: apre un indirizzo, e la credenziale è quella del browser.

**5. Che cosa fa la pagina.** La sfera dice se una domanda aspetta (`WAITING APPROVAL`), se ELA sta
lavorando (`WORKING`) o se è ferma (`IDLE`). Sotto, le domande che aspettano, e i task in due gruppi:
i **vivi** e i **finiti** — gli ultimi sei, l'ultimo a finire per primo, con il loro stato; il titolo
dice il limite e, se sono di più, di quanti (M17.2b). Sotto lo stato di un task finito c'è **perché è finito**
(M13.1e): per un task che il telefono può vedere la ragione intera e, per un no, chi ha risposto con il suo nome;
per un task che resta sul Mac **solo parole di ELA** — l'operazione, il codice, e chi ha risposto detto come
«la riga di comando», «la console» o «il telefono» —, per esempio «`deny_by_approval` · ha risposto: la console». Toccare una domanda apre la pagina della
domanda: che cosa ELA vuole fare, con che rischio, fin dove può andare il contenuto, per quanto vale
il sì. **Il sì risponde e fa ripartire il task nella stessa richiesta** — le stesse due cose che al
Mac sono `ela task approve` e `ela task run` —, e la pagina torna alla home, dove il task è il primo
dei finiti se si è chiuso. Toccare un task vivo porta alla conferma per fermarlo, su una seconda
pagina: fermare non si annulla, e il task fermato resta fra i finiti. Un task finito non è un
collegamento: il suo riassunto si legge dal Mac.

**6. Revocare il telefono.** Come per un nodo, e vale subito:

```
uv run ela device list
uv run ela node revoke <id del companion>
```

Alla richiesta successiva la pagina torna a chiedere un codice, il cookie sparisce dal browser, e
nell'audit c'è `DEVICE_REJECTED` con `revoked`. Un codice nuovo riarruola lo stesso browser.

## 14. Il Command Center: ELA nel browser del Mac

Il Command Center è la dashboard di ELA — la presenza, che cosa sta facendo, le domande che
aspettano, i dispositivi, il riassunto di un task — e vive nel **browser del Mac**, servito da ELA
stessa (M17.2, ADR 0044). Non è un'applicazione e non c'è niente da installare: è un'identità in
più nel registro, con il suo codice e il suo cookie.

**1. Conia il codice della console, al Mac.** Lo stesso comando dei nodi e del telefono, con il
terzo ruolo:

```
uv run ela node enroll --privacy TRUSTED --role console
```

Dura dieci minuti, si usa una volta sola, e presentato su un'altra rotta di arruolamento è
rifiutato **senza consumarsi**: se lo incolli nel posto sbagliato non hai perso niente.

**2. Apri la pagina, e da quale indirizzo.** Sul Mac, `http://127.0.0.1:<porta>/console`.

**La porta la decide il tuo `.env`** (`ELA_API_PORT`), e il modo di sapere quale sia davvero è
chiederlo al processo:

```
uv run ela diagnostics
```

La riga `addresses` porta gli indirizzi su cui ELA **ha legato**, non quelli che l'impostazione
chiede: se la tailnet non c'era all'avvio, lì c'è solo il loopback.

Incolla il codice, dai un nome, invia. Da lì in poi il browser porta la sua credenziale in un
cookie e la pagina si apre da sola.

**L'indirizzo conta**, ed è misurato: un cookie è di **un browser e di un indirizzo**. Arruolata su
`127.0.0.1`, la console non manda niente all'indirizzo della tailnet, e viceversa. Se vuoi aprire
il Command Center anche da fuori, arruoli quell'indirizzo: sono due console, e `ela device list` le
mostra tutte e due.

**3. Che cosa vedi, e perché dipende da dove leggi.** Su `127.0.0.1` vedi anche il contenuto dei
task `LOCAL_ONLY`, che sono quasi tutti: non sta lasciando la macchina su cui vive. Dall'indirizzo
della tailnet vedi ciò che vede il telefono — l'id di quei task, non il contenuto. **La pagina lo
dice**, in fondo a ogni vista, nei due versi: «stai leggendo da questa macchina» oppure «stai
leggendo da fuori». Quella frase non è un dettaglio grafico: è il modo di accorgersi, a occhio, se
un giorno qualcosa cominciasse a inoltrare le connessioni attraverso il loopback.

Il tetto **non si dichiara all'arruolamento** e non si scrive da nessuna parte: si deriva dai due
capi del socket, a ogni richiesta, e la riga del registro resta quella che hai imposto.

**4. Le quattro viste.** La **home** con la sfera, che cosa ELA sta facendo adesso e le tre
tessere; l'**Approval Center**, dove una domanda si legge per intero e si risponde — il sì risponde
e fa ripartire il task, come dal telefono —; il **Device Center**, con la disponibilità e l'ultimo
contatto come due colonne distinte; e il **dettaglio di un task**, che è un riassunto di esecuzione:
l'obiettivo, il piano con lo step corrente, il dispositivo, e la riga che dice che il risultato c'è
e dove si legge. Di un task finito il riassunto dice **«Perché»** e, per un no, **«Ha risposto»** (M13.1e), e
la riga del task nella home porta la stessa ragione sotto lo stato: da questa macchina intera, con il nome di chi
ha risposto; da fuori, per un task che resta sul Mac, solo l'operazione, il codice e il ruolo di chi ha risposto. Il contenuto di un risultato non si legge lì: è su `GET /tasks/<id>/results`.

**5. Revocare la console.** Come per un nodo, e vale subito:

```
uv run ela device list
uv run ela node revoke <id della console>
```

Alla richiesta successiva la pagina torna a chiedere un codice. Un codice nuovo riarruola lo stesso
browser.

## 15. Il filesystem fuori dalla workspace: la prova a mano di M13.1

***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): questa sezione è scritta con le due righe di prima — la radice
sulla cartella Documenti, `ELA_FS_SCOPE=ELA` —, e con loro resta vera. Da M13.17 la seconda riga si scrive come un
elenco, `ELA_FS_SCOPE=["ELA"]` — senza le parentesi ELA non parte —, e la cartella `ELA` deve esserci all'avvio. **Con
la radice alla home la sezione non si fa**: lì `ELA` è l'albero di ELA, e una voce `ELA` ferma l'avvio. La prova dei file
con la radice alla home è la sezione 35. **Due uscite di questa sezione sono cambiate**: il messaggio del passo 1 dice
«ELA cannot start without the folders it may read and write», e la ragione del passo 5 nomina il bersaglio e dice
dove lo scope si legge, «targets ['altrove/non-deve-esistere.md'] of fs.write are not within its scope (uv run ela
diagnostics shows it)»: i blocchi qui sotto sono l'uscita del loro giorno.

Da M13.1 ELA legge e scrive file **fuori dalla sua workspace**, e `fs.write` è la prima capability
`HIGH` che abbia mai avuto: chiede il permesso **ogni volta**, e nessuna policy potrà coprirla in
anticipo. Questa è la prova che quel confine tiene, e che la domanda dice la verità.

Due dei passi qui sotto **nessun test può farli al posto tuo**: il primo, perché il messaggio è
scritto per un essere umano e l'unico modo di sapere che si legge è leggerlo; e il quinto, perché
una difesa che nega *prima* della domanda si prova **dall'assenza del campanello**, non dalla
presenza del diniego.

I piani sono in [`examples/`](examples/) e la suite li manda a ELA byte per byte
(`tests/api/test_examples.py`): quello che lanci qui è quello che la suite ha visto.

### 1. ELA che non parte — il messaggio che devi leggere

Togli `ELA_FS_ROOT` dal `.env` (commentala) e prova ad avviare:

```
uv run ela serve
```

**Che cosa si deve vedere**, e leggilo per intero invece di guardare solo che è rosso:

```
ELA is not configured:
  ELA cannot start without the folder it may read and write outside its workspace: ELA_FS_ROOT
  and ELA_FS_SCOPE are missing. Write both lines in .env, for example:
      ELA_FS_ROOT=/Users/you/Documents
      ELA_FS_SCOPE=ELA
  They are one boundary and they are declared together: a scope without a root names nothing on
  disk, and ELA does not choose the folder for you (M13.1).
```

**Se non si vede così**: se ELA parte lo stesso, il `.env` non è quello che sta leggendo — ELA
legge quello della cartella da cui la lanci. Se il messaggio parla di una variabile sola, l'altra
era rimasta nell'ambiente della shell: `env | grep ELA_FS`.

Rimetti le due righe, con una cartella tua, e riavvia.

### 2. Un file nuovo, e la domanda che dice che lo **crea**

```
uv run ela task create "scrivi un file fuori dalla workspace"
uv run ela task plan <id> --file docs/examples/fs-write.json
uv run ela task run <id>
uv run ela approvals
```

**Che cosa si deve vedere**: il task si ferma in `WAITING_APPROVAL`, e `ela approvals` stampa **un
blocco** con tutto ciò che la domanda nomina — perché una superficie può offrirti un sì solo se ti
mostra a che cosa lo stai dicendo:

```
approval              9f2c1e30-0000-4000-8000-000000000001
task                  55ed2ab5-94aa-581f-9468-c4d247d9fe04
capability            fs.write
what                  Writes one file inside the authorised folder, outside the workspace.
risk                  HIGH
may go                LOCAL_ONLY
question expires      2026-09-22T10:14:00+00:00
grant if you say yes  1 use, within 60 minutes
step goal             lasciare un file nella cartella che ho dichiarato
declared              purpose: la prova a mano del filesystem
targets               ELA/prova.md
file                  /Users/tu/Documenti/ELA/prova.md
does                  creates a new file
asks                  fs.write on ELA/prova.md for step …: fs.write requires an authorization: none was given
```

Due scadenze, e ciascuna dice di chi è: `question expires` è fin quando la domanda si può ancora
rispondere, `grant if you say yes` è quanto vive il permesso che il sì farà nascere — un uso, entro
un'ora **dal tuo sì**, col default di `ELA_AUTHORIZATION_TTL_SECONDS`. Passata l'ora senza che lo step
sia ripartito, il `run` dopo te lo richiede, e la domanda lo dice nella riga `why I ask` (la sezione 41).

Le due righe da guardare sono `file` e `does`: il **percorso risolto per esteso** —
`/Users/tu/Documenti/ELA/prova.md`, non `ELA/prova.md` — e che cosa il sì farà. Quei due fatti li
legge il disco, non il piano.

```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
cat /Users/tu/Documenti/ELA/prova.md
```

**E l'audit dice con quale sì** (da M13.1b). Il sì ha fatto nascere un grant di un uso solo, e la
scrittura lo **spende**: il risultato e l'audit lo nominano.

```
uv run ela task results <id> --json | grep authorization_id
uv run ela audit tail --task <id> -n 20 --json | grep -E '"(event_type|authorization_id|uses)"'
```

**Che cosa si deve vedere**: le due righe del risultato — `STARTED`, scritta prima di scrivere, e
`SUCCEEDED` — portano **lo stesso** `authorization_id`; in `TOOL_EXECUTED` c'è **quello**, lo stesso di
`AUTHORIZATION_GRANTED`, e `"uses": 1`. Se vedi `null`, stai girando su codice precedente a M13.1b:
quella versione lasciava il grant intatto per un'ora, e l'audit non sapeva dire con quale
autorizzazione il file era stato scritto.

**Nella verifica a mano di M13.1b, il 2026-09-22**: la domanda ha detto «creates a new file», e dopo
il sì il task `2f03cb88…` ha scritto `ELA/prova.md` ed è finito `COMPLETED`. Le righe `STARTED` e
`SUCCEEDED` portano lo stesso `authorization_id`, `0b4537fc…`, che è quello di
`AUTHORIZATION_GRANTED` e di `TOOL_EXECUTED`, con `"uses": 1` (letto dal database il 2026-09-28;
l'esito intero è in `docs/milestones/M13.1b.md`).

**Se non si vede così**: se il task finisce `DENIED` senza chiedere niente, il percorso del piano
non è dentro `ELA_FS_SCOPE` — è il passo 5, ma su un piano che doveva passare. Se il risultato è
`fs.no_root`, la radice non esiste: creala tu, ELA non lo fa.

### 3. Lo stesso piano una seconda volta — ELA non chiede, rifiuta

Rilancia **lo stesso file**, senza toccarlo:

```
uv run ela task create "riscrivi lo stesso file"
uv run ela task plan <id> --file docs/examples/fs-write.json
uv run ela task run <id>
```

**Che cosa si deve vedere**: il task va in `FAILED` **senza chiedere niente**, e la riga `reason`
dice perché:

```
outcome        failed
reason         fail: EXECUTING -> FAILED (fs.overwrite_mismatch: 'ELA/prova.md' was declared as a new file and something is there now)
state          FAILED
steps handled  d1b7c4a2-9e35-4f18-8c60-000000000001
stopped step   —
```

```
uv run ela approvals                   # «nothing to show»
uv run ela audit tail -n 5             # nessun APPROVAL_REQUESTED, nessun BELL_RUNG
cat /Users/tu/Documenti/ELA/prova.md   # il file di prima, intatto
```

**Perché è questo e non una domanda.** Il piano dichiara `"overwrite": false`, cioè «lì non c'è
niente», e adesso qualcosa c'è: la chiamata verrebbe rifiutata nell'istante in cui girasse. **Una
domanda si compone solo per ciò che, approvato adesso, riuscirebbe sul disco di adesso** — non si
chiede a nessuno di approvare ciò che ELA sa già che rifiuterà, e non si sveglia nessuno per
questo. Il confronto lo fa la stessa funzione che rifiuterebbe davvero: un fatto, una definizione,
un posto.

`steps handled` porta l'**id dello step**, non un conteggio: ELA ha dato la sua risposta su quello
step — un rifiuto, prima di toccare il disco —, ed è quello che il suo id lì dentro significa. Il tool
non è stato chiamato.

**Il messaggio dice «declared» e non «approved»**, ed è deliberato: qui nessuno ha approvato
niente, quindi «approved» sarebbe una diagnosi falsa. La stessa frase nasce anche in un secondo
posto — quando il mondo si muove **fra il sì e la scrittura** — e lì ciò che è stato approvato *è*
ciò che il piano aveva dichiarato, perché la domanda nasce solo quando dichiarazione e disco
concordano. Una frase sola, vera in tutti e due i posti.

**Per sovrascrivere davvero** basta che il piano dichiari il vero. Copia il file e cambia una riga:

```
sed 's/"overwrite": false/"overwrite": true/' docs/examples/fs-write.json > /tmp/fs-overwrite.json
uv run ela task create "sovrascrivi davvero"
uv run ela task plan <id> --file /tmp/fs-overwrite.json
uv run ela task run <id>
uv run ela approvals
```

**Che cosa si deve vedere**: adesso la domanda c'è, e la riga `does` dice **`overwrites a file that
is already there`** invece di `creates a new file`. È l'unico modo di vedere con gli occhi che la
domanda racconta il mondo e non il piano — e che la frase è della capability: una lettura, al passo
4, dirà `reads a file that is there` e non parlerà mai di sovrascrivere.

```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

**Se non si vede così**: se al primo rilancio compare una domanda invece del `FAILED`, stai girando
su codice precedente alla riparazione di M13.1 — quella versione chiedeva e poi rifiutava, che è il
difetto che la prova a mano ha trovato.

### 4. Rileggere il file, e dove finiscono i byte

```
uv run ela task create "rileggi il file"
uv run ela task plan <id> --file docs/examples/fs-read.json
uv run ela task run <id>
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
uv run ela task results <id>
```

**Che cosa si deve vedere**: il contenuto del file **nel risultato**. E nell'audit no:

```
uv run ela audit tail -n 10
```

Il percorso c'è, **il contenuto no** — un log append-only non si redige più — e nemmeno la
dimensione: quella sta nel risultato, accanto al contenuto (`bytes` nel blocco di `ela task
results`). Fino a M13.1b questa riga diceva «la dimensione c'è»: non c'è mai stata. Una lettura che
**fallisce**, invece, porta le dimensioni nel suo errore, per scelta (ADR 0045 §8).

### 5. Fuori dallo scope: il campanello che **non** suona

Questo è il passo che si prova da un'assenza.

```
uv run ela task create "prova a scrivere fuori dallo scope"
uv run ela task plan <id> --file docs/examples/fs-outside-the-scope.json
uv run ela task run <id>
```

**Prima di lanciare, il campanello deve poter suonare.** Un'assenza vale come prova solo se
l'assenza è di qualcosa che altrimenti ci sarebbe: senza `ELA_NTFY_TOPIC` nel `.env` ELA non suona
**mai**, e questo passo non proverebbe niente. Configuralo come dice il §13, poi conta i rintocchi
prima e dopo:

```
uv run ela audit tail -n 200 --json | grep -c BELL_RUNG
```

Tieni da parte il numero. Poi lancia, e ricontalo.

**Che cosa si deve vedere**: il task va in `DENIED` **subito**, la riga `reason` dice perché, e poi
tre assenze:

```
outcome        denied
reason         deny_by_decision: EXECUTING -> DENIED (targets ['altrove/non-deve-esistere.md'] of fs.write are not within scope ['ELA'])
state          DENIED
steps handled  d1b7c4a2-9e35-4f18-8c60-000000000003
stopped step   —
```

```
uv run ela approvals                            # «nothing to show»: nessuno è stato interpellato
uv run ela audit tail -n 200 --json | grep -c BELL_RUNG   # **lo stesso numero di prima**
ls /Users/tu/Documenti/altrove                  # non esiste
```

E se hai l'iPhone arruolato (§13), **il telefono non deve aver ricevuto niente**. Il conteggio dei
`BELL_RUNG` è ciò che rende la prova una prova: se è salito, il rifiuto è arrivato *dopo* la
domanda invece che prima, e non si chiede a qualcuno di approvare ciò che sarebbe negato comunque.

Nell'audit la decisione porta `rule: SCOPE`:

```
uv run ela audit tail -n 5 --json | grep -o '"rule": "[A-Z_]*"'
```

**Se non si vede così**: se compare una domanda, controlla che il percorso del piano sia davvero
fuori da `ELA_FS_SCOPE` — con lo scope `ELA` il piano d'esempio scrive in `altrove/`. Se la regola
dice `ALLOW_WITHIN_SCOPE`, stai girando su codice precedente a M13.1.

### 6. La stessa domanda dal telefono e dal browser — e quando il telefono non risponde

Qui si vedono **le due metà** della regola: una superficie può rispondere a una domanda solo se
mostra tutto ciò che quella domanda nomina.

**La metà che risponde.** I piani d'esempio nascono `LOCAL_ONLY`, che è il default, e a quel
livello il companion **non vede** percorso né sovrascrittura: per il tetto di M12.5 la pagina porta
solo id, stato, capability e rischio, e dice di rispondere dal Mac. Per dare la domanda al telefono
il task va creato più largo:

```
uv run ela task create "scrivi dal telefono" --privacy TRUSTED
uv run ela task plan <id> --file docs/examples/fs-write.json
uv run ela task run <id>
```

(Se `ELA/prova.md` esiste già dal passo 2, cancellalo o cambia il `path` nel piano: altrimenti il
passo 3 ti ha già insegnato che cosa succede.)

**Che cosa si deve vedere**: con l'iPhone aperto sulla pagina del companion (§13) e il Command
Center aperto sul Mac (§14), **tutt'e due mostrano il percorso risolto e che cosa fa il sì**, e
tutt'e due offrono i pulsanti. Rispondi dal telefono: il task riparte nella stessa richiesta.

**La metà che non risponde.** Rifai lo stesso giro **senza** `--privacy TRUSTED`: la pagina del
telefono mostra la domanda ma non il percorso, non i pulsanti, e dice che il contenuto resta sul
Mac. **Non è un difetto: è la regola che funziona.** Una superficie che non mostra ciò a cui
direbbe sì non risponde, e non c'è nessun elenco di dispositivi da tenere aggiornato — il giorno in
cui una domanda imparerà un fatto nuovo, ogni superficie o lo mostra o smette di offrire il sì.

## 16. Il terminale: la prova a mano di M13.2

> **Scritta con la SPEC di M13.2**, allineata alle sue decisioni 1–16, a M13.1b (ADR 0046) e alle
> tre domande decise alla ripresa. **I blocchi della riga di comando vengono dall'uscita vera** di
> una sessione con due processi del 2026-09-24 — un `ela serve` isolato e la CLI —: ciò che dipende
> dalla macchina — la cartella, il timeout, gli id — è scritto come lo vedrai tu, e dove l'uscita è
> lunga le righe tolte sono un `…`. Quelli del telefono e del Command Center li scrive la tua prova.
> L'ADR è [0047](adr/0047-terminal.md).

***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): da M13.17 un comando parte dalla **prima cartella** di
`ELA_FS_SCOPE`, che è un elenco; con l'elenco di una voce, `["ELA"]`, è la cartella di prima. Il diniego `SCOPE` di un
programma non dichiarato nomina il programma e non l'elenco dei programmi — «targets ['usr/bin/whoami'] of
terminal.run are not within its scope (uv run ela diagnostics shows it)» —, e l'elenco si legge in `uv run ela
diagnostics`, alla riga `scopes`. I blocchi qui sotto sono l'uscita del loro giorno; gli eventi già nell'audit tengono
la frase di prima.

Da M13.2 ELA esegue un programma su questo Mac e ne riporta l'uscita. `terminal.run` è `HIGH`, come
`fs.write`: chiede **ogni volta**, e nessuna policy potrà coprirlo in anticipo.

**Prima di cominciare, una frase da leggere per intero.** Il confine del terminale è **quali
programmi**, e soltanto quello. Un programma ammesso gira con i tuoi diritti: scrive dove tu scrivi,
legge ciò che tu leggi, e può lanciarne altri. La cartella di lavoro è il posto da cui parte, non
quello in cui resta — il confine di §15 vale per `fs.read` e `fs.write`, che ELA esegue da sé, e un
programma non lo eredita. Il giudizio sugli argomenti di ogni chiamata è tuo, a ogni domanda.

Quattro dei passi qui sotto **nessun test può farli al posto tuo**: il primo, perché il messaggio è
scritto per un essere umano; il terzo, perché una difesa che nega *prima* della domanda si prova
**dall'assenza del campanello**; il quinto, perché due processi che muoiono davvero si vedono solo
con due terminali; e l'ottavo, perché che cosa fa Safari mentre una richiesta resta aperta lo sa solo
Safari.

I piani sono in [`examples/`](examples/) e la suite li manda a ELA byte per byte
(`tests/api/test_examples_terminal.py`). Presuppongono §15 fatta: la cartella dello scope — `ELA/` dentro la
tua radice — **deve esistere**, perché è la cartella da cui i programmi partono, e ELA non la crea.

### 1. ELA che non parte — il messaggio che devi leggere

Senza `ELA_TERMINAL_PROGRAMS` nel `.env`:

```
uv run ela serve
```

**Che cosa si deve vedere**: ELA non parte, e il messaggio nomina la variabile, dice la riga da
scrivere e dice che `[]` è una risposta ammessa — «nessun programma» — e non un errore:

```
ela: ELA is not configured:
  ELA cannot start without the programs terminal.run may launch: ELA_TERMINAL_PROGRAMS is missing. Write it in .env as one line of JSON, each program relative to /, for example:
      ELA_TERMINAL_PROGRAMS=["usr/bin/git"]
  or, for no program at all — an answer, not an error:
      ELA_TERMINAL_PROGRAMS=[]
```

Leggilo per intero: se una frase ti costringe a rileggere, è un difetto da riportare.

E `ela init`, sullo stesso `.env`, lo dice nello stesso modo in cui dice le due righe di §15:

```
uv run ela init; echo "exit $?"
```

**Che cosa si deve vedere**: il file c'è già e non si tocca; `ELA_TERMINAL_PROGRAMS` è nominata fra
le righe che mancano — **non** fra quelle «con il default di ELA» —, e `exit 2`:

```
ela: .env does not set ELA_TERMINAL_PROGRAMS, and ELA does not start without it: it has no default. Write it, for example:
    ELA_TERMINAL_PROGRAMS=[]
The programs are one line of JSON, each relative to / — usr/bin/git is /usr/bin/git —, and [] is an answer: no program at all.
```

**Se non si vede così**: se ELA parte lo stesso, la variabile è rimasta nell'ambiente della shell —
`env | grep ELA_TERMINAL`.

### 2. Dichiarare i programmi della prova

Nel `.env`, **una riga sola**, in JSON:

```
ELA_TERMINAL_PROGRAMS=["bin/echo","usr/bin/seq","usr/bin/time","usr/bin/printf","usr/bin/env"]
```

**I programmi si scrivono senza la barra iniziale**: sono percorsi **relativi alla radice `/`**, come
`ELA_FS_SCOPE` è relativo a `ELA_FS_ROOT` — `bin/echo` è `/bin/echo`. È la stessa grammatica dello
scope di §15, e per questo il Guardian li confronta come confronta i tuoi percorsi. Nei piani si
scrivono uguali. **ELA non usa mai il `PATH`.**

ELA li controlla all'avvio e si ferma con una frase se uno non va: uno scritto con la barra o con un
`..`, una cartella — che ammetterebbe tutto ciò che contiene —, o un file che non si esegue. E
nient'altro. **Non rifiuta gli interpreti**, nemmeno il Python con cui ELA stessa gira, e non è una
dimenticanza: ammettere `sh`, `python`, `env`, `xargs` o `find` significa ammettere qualunque cosa, e
la difesa è la domanda che ELA ti fa a ogni uso. Una lista di interpreti vietati sarebbe incompleta
dal primo giorno. **Una voce che non c'è non ferma l'avvio**: ogni domanda per lei è rifiutata prima
di nascere, con `terminal.no_program`.

**Un link dichiarato è una scelta tua.** `ELA_TERMINAL_PROGRAMS=["opt/homebrew/bin/rg"]` dichiara il
link, e la domanda ti mostra il file a cui porta oggi; se dopo l'avvio qualcuno lo ripunta — `brew
upgrade`, per esempio — ELA rifiuta con `terminal.program_changed` prima di chiederti niente.

**`/usr/bin/git` non è git.** È lo shim di `xcode-select`: un file vero, che esegue il git degli
strumenti di Xcode — lo stesso file, con 77 altri nomi, è `/usr/bin/make`, `/usr/bin/clang`,
`/usr/bin/python3`. Dichiararlo si può, e la domanda nominerà `/usr/bin/git`; ciò che quel file
sceglie di eseguire è comportamento suo. Se vuoi che la domanda nomini ciò che gira davvero,
dichiara il percorso che stampa `xcrun --find git`, senza la barra iniziale — su un Mac con i soli
Command Line Tools, `Library/Developer/CommandLineTools/usr/bin/git`.

**Due di questi programmi lanciano altri programmi**: `/usr/bin/time` esegue ciò che gli passi come
argomento, e `/usr/bin/env` pure. Dichiararli allarga il confine a tutto ciò che possono lanciare.
Sono qui perché la prova ha bisogno di un nipote (passo 5) e di un ambiente da stampare (passo 7):
**toglili quando hai finito** (passo 9).

Riavvia ELA.

### 3. Un programma non dichiarato — il campanello che **non** suona

Si comincia dall'assenza, finché il conteggio è pulito. **Il campanello deve poter suonare**: senza
`ELA_NTFY_TOPIC` ELA non suona mai, e questo passo non proverebbe niente (§13). Conta i rintocchi:

```
uv run ela audit tail -n 200 --json | grep -c BELL_RUNG
```

Tieni da parte il numero, poi:

```
uv run ela task create "un programma che non ho dichiarato"
uv run ela task plan <id> --file docs/examples/terminal-not-declared.json
uv run ela task run <id>
```

**Che cosa si deve vedere**: `DENIED` **subito**, con la riga `reason` che nomina `usr/bin/whoami` e
lo scope — scritto senza la barra iniziale —:

```
outcome        denied
reason         deny_by_decision: EXECUTING -> DENIED (targets ['usr/bin/whoami'] of terminal.run are not within scope ['bin/echo', 'usr/bin/seq', 'usr/bin/time', 'usr/bin/printf', 'usr/bin/env'])
state          DENIED
steps handled  e7a3c915-2b64-4d08-9f71-000000000002
stopped step   —
```

***Riscritto il 2026-10-02*** (M13.1c, ADR 0055): la riga `reason` è quella che la CLI stampa da M13.1c, le parole
della transizione che ha chiuso il task; nella sessione del 2026-09-24 era la sola ragione del Guardian, `targets
['usr/bin/whoami'] of terminal.run are not within scope […]`.

poi due assenze, e il nome del confine che ha rifiutato:

```
uv run ela approvals                                        # «nothing to show»
uv run ela audit tail -n 200 --json | grep -c BELL_RUNG     # lo stesso numero di prima
uv run ela audit tail -n 5 --json | grep -o '"rule": "[A-Z_]*"'   # "rule": "SCOPE"
```

E l'iPhone, se è arruolato, non ha ricevuto niente.

**Se non si vede così**: se compare una domanda, `usr/bin/whoami` è finito nella riga del passo 2.

### 4. Un programma che gira, e dove finiscono le sue parole

```
uv run ela task create "far girare echo"
uv run ela task plan <id> --file docs/examples/terminal-echo.json
uv run ela task run <id>
uv run ela approvals
```

**Che cosa si deve vedere**: il task si ferma in `WAITING_APPROVAL`, e il blocco di `ela approvals`
porta, oltre a ciò che porta per `fs.write`, **il programma per esteso** e il file a cui porta, **gli
argomenti uno per uno** con i loro confini visibili, **la cartella di lavoro risolta**, **il
timeout** e **il codice atteso**:

```
…
targets               bin/echo
program               /bin/echo
runs                  /bin/echo
arguments             ["la parola di prova è", "girasole-7431"]
folder                /Users/tu/Documenti/ELA
timeout               120 s
expects exit          0
does                  runs this program from this folder: it can read and change whatever you can, and ELA sees what it prints, not what it changes
…
```

Guarda gli argomenti: sono **due**, e il primo contiene degli spazi — una lista, non una riga di
shell. La riga del bersaglio si chiama `program` perché così lo chiama il tool: per `fs.write` si
chiama `file`.

E leggi la frase della domanda: dice che il programma parte da quella cartella e **può leggere e
cambiare tutto ciò che puoi tu**. La cartella di lavoro non è un confine: è il posto da cui il
programma parte, non quello in cui resta.

```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
uv run ela task results <id>
```

**Che cosa si deve vedere**: `la parola di prova è girasole-7431` nell'uscita, il codice `0`, e per
ogni flusso quanto è stato tenuto e quanto c'era:

```
  args            ["la parola di prova è", "girasole-7431"]
  argument_count  2
  ended           exited
  exit_code       0
  signal          —
  stdout  shown 36 of 36 bytes
  la parola di prova è girasole-7431
  stderr  shown 0 of 0 bytes
```

**E nell'audit no**:

```
uv run ela audit tail -n 200 --json | grep -c girasole-7431     # 0
uv run ela audit tail -n 200 --json | grep -c bin/echo          # più di 0: il programma c'è
```

Il programma è nell'audit — è ciò che la decisione ha giudicato —; gli argomenti e l'uscita no: sono
contenuto tuo, e un log append-only non si redige più. **I numeri sì**: il numero degli argomenti, il
codice d'uscita e i byte di ogni flusso, e sono soltanto numeri:

```
uv run ela audit tail --task <id> -n 20 --json | grep -A 12 '"numbers"'
```

**E l'audit dice con quale sì**, come per `fs.write` da M13.1b:

```
uv run ela task results <id> --json | grep authorization_id
uv run ela audit tail --task <id> -n 20 --json | grep -E '"(event_type|authorization_id|uses)"'
```

**Che cosa si deve vedere**: le due righe del risultato (`STARTED` e `SUCCEEDED`) portano **lo stesso**
`authorization_id`, in `TOOL_EXECUTED` c'è **quello** — lo stesso di `AUTHORIZATION_GRANTED` — e
`"uses": 1`.

**Se non si vede così**: se il task fallisce prima della domanda con un codice di percorso, la
cartella `ELA/` non c'è — §15, o creala tu.

### 5. Il tempo che scade, e il nipote che deve morire — due volte

**La prima volta lo ferma il timeout.** Abbassalo, perché il default è di due minuti, e riavvia:

```
ELA_TERMINAL_TIMEOUT_SECONDS=10
```

```
uv run ela task create "dormire troppo"
uv run ela task plan <id> --file docs/examples/terminal-timeout.json
uv run ela task run <id>
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

In **un terzo terminale** — il primo è quello di `ela serve`, il secondo quello dei comandi —,
mentre aspetti, guarda i due processi — `time` è il figlio, `sleep` il
nipote:

```
pgrep -fl "sleep 600"
```

**Che cosa si deve vedere**: dopo una decina di secondi il task va in `FAILED` con
`terminal.timeout`:

```
outcome        failed
reason         fail: EXECUTING -> FAILED (terminal.timeout: /usr/bin/time was still running after 10 s: ELA stopped its process group)
state          FAILED
steps handled  e7a3c915-2b64-4d08-9f71-000000000004
stopped step   —
```

***Riscritto il 2026-10-02*** (M13.1c, ADR 0055): il blocco era un ritaglio di due righe, `reason` e `state`, ancora
alla colonna di prima di M6.3b — il controllo dei blocchi di `run` non lo vedeva, perché cercava la riga `outcome` —;
le righe che mancavano sono determinate dal piano, e la ragione è quella che la CLI stampa da M13.1c. Nella sessione
del 2026-09-24 la riga era `reason terminal.timeout: …`, senza la transizione.

e **subito dopo**:

```
pgrep -fl "sleep 600"          # niente: il nipote è morto con il figlio
uv run ela task results <id>   # l'uscita raccolta fino a lì, con shown e total, e ended: stopped_by_ela
```

**La seconda volta lo ferma ELA che si ferma.** Togli la riga del timeout, riavvia, rilancia lo
stesso giro in un task nuovo, e **mentre il comando gira** premi Ctrl-C nel terminale di
`ela serve`. Il comando sta in un gruppo di processi suo, quindi il Ctrl-C non lo raggiunge da solo:
è ELA, fermandosi, a doverlo uccidere — al segnale, non allo scadere dei due minuti.

```
pgrep -fl "sleep 600"          # niente, anche questa volta, e subito
```

Il `task run` dell'altro terminale torna **subito**, senza aspettare i due minuti:

```
outcome        failed
reason         fail: EXECUTING -> FAILED (terminal.stopped: ELA was stopping while /usr/bin/time ran, and stopped its process group)
state          FAILED
steps handled  e7a3c915-2b64-4d08-9f71-000000000004
stopped step   —
```

`terminal.stopped` e non `terminal.timeout`: il tempo non era scaduto, era ELA che si fermava. Nella
sessione del 2026-09-24 il gruppo era vuoto 0,03 s dopo il segnale. Poi riavvia ELA e guarda il
risultato del task: `ended: stopped_by_ela`, e l'uscita raccolta fino a lì.

```
uv run ela task results <id>
```

**Se non si vede così**: se `sleep 600` è ancora vivo, ELA ha ucciso il figlio e non il suo gruppo —
è un difetto, e va riportato con che cosa `pgrep` mostra. Uccidilo a mano (`pkill -f "sleep 600"`).

### 6. Un'uscita più lunga del tetto

```
uv run ela task create "contare fino a centomila"
uv run ela task plan <id> --file docs/examples/terminal-long-output.json
uv run ela task run <id>
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
uv run ela task results <id>
```

**Che cosa si deve vedere**: sopra, quanto è stato tenuto e quanto c'era; poi le prime righe (`1`,
`2`, `3`…), **una riga della CLI** che dice **dove** sta il taglio — dopo quanti byte, e quanti ne
mancano —, e le ultime (`…99999`, `100000`):

```
  stdout  shown 65536 of 588895 bytes
  1
  2
  …
  6775
  — cut after 32768 bytes: 523359 bytes not shown —

  94540
  …
  99999
  100000
```

Quella riga è della superficie, non del comando: nei dati non c'è nessun testo inventato, il taglio lo
dicono i numeri. L'ultima riga della testa e la prima della coda possono essere pezzi di un numero:
il taglio cade sul byte, e lo dice.

### 7. Che cosa riceve un programma: l'ambiente, e i caratteri che non si stampano

Prima **esporta una variabile finta** nella shell da cui lanci ELA, e riavvia da lì:

```
export ELA_API_TOKEN_DI_PROVA=non-deve-arrivare
uv run ela serve
```

Poi, dall'altro terminale:

```
uv run ela task create "l'ambiente del figlio"
uv run ela task plan <id> --file docs/examples/terminal-env.json
uv run ela task run <id>
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
uv run ela task results <id>
```

**Che cosa si deve vedere**: `PATH`, `HOME`, `TMPDIR`, `LANG`, e **nient'altro**: né
`ELA_API_TOKEN_DI_PROVA`, né `SSH_AUTH_SOCK`, né `VIRTUAL_ENV`:

```
  args            []
  stdout  shown 129 of 129 bytes
  PATH=/usr/bin:/bin:/usr/sbin:/sbin
  HOME=/Users/tu
  TMPDIR=/var/folders/…/T
  LANG=C.UTF-8
```

**Che `SSH_AUTH_SOCK` manchi è voluto, e ha un prezzo**: un `git push` o un `git pull` via ssh da
`terminal.run` non funzionano. L'agente ssh è un'autorità che non hai dato a quel comando.

E i caratteri di controllo:

```
uv run ela task create "una parola rossa"
uv run ela task plan <id> --file docs/examples/terminal-escape.json
uv run ela task run <id>
uv run ela approvals
```

**Che cosa si deve vedere, già qui**: l'argomento di `printf` nella domanda con le sue barre
rovesciate **scritte**, e il tuo terminale che non cambia. Poi:

```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
uv run ela task results <id>
```

**Che cosa si deve vedere**: il carattere ESC **reso visibile** — la parola `ROSSO` fra due sequenze
che si leggono come testo —, e il tuo terminale che **non** diventa rosso:

```
  args            ["prima \\033[31mROSSO\\033[0m dopo\\n"]
  stdout  shown 26 of 26 bytes
  prima \x1b[31mROSSO\x1b[0m dopo
```

Nella domanda e fra gli argomenti la barra rovesciata che hai scritto nel piano è raddoppiata, perché
una barra scritta e un carattere di controllo non si leggano uguali; nell'uscita `\x1b` è il
carattere ESC che `printf` ha stampato. Una superficie che mostra ciò a cui dici sì non può essere
riscritta da ciò che mostra.

**Se non si vede così**: se la parola è rossa, la CLI ha stampato il carattere crudo — è un difetto.

### 8. La stessa domanda dal telefono, e il telefono che aspetta

Con l'iPhone sulla pagina del companion (§13) e il Command Center aperto (§14):

```
uv run ela task create "echo dal telefono" --privacy TRUSTED
uv run ela task plan <id> --file docs/examples/terminal-echo.json
uv run ela task run <id>
```

**Che cosa si deve vedere**: **tutt'e due** mostrano il programma per esteso, la cartella risolta e gli
argomenti come lista, e offrono i pulsanti. Rispondi dal telefono.

Poi il telefono che aspetta. Scrivi `ELA_TERMINAL_TIMEOUT_SECONDS=30` nel `.env`, riavvia, e rifai
il giro con il piano del passo 5, sempre `--privacy TRUSTED`. Il sì dal telefono fa ripartire il task
**nella stessa richiesta**, quindi il telefono **aspetta** mentre il comando gira. **Guarda che cosa
mostra Safari** per quei trenta secondi, e che cosa mostra alla fine. È il passo che nessuno ha mai
provato: fino a oggi nessuna capability durava più di una frase letta ad alta voce. Poi togli la
riga del timeout e riavvia.

**Se non si vede così**: se il telefono mostra un errore mentre il comando sta ancora girando, o
dopo, annota che cosa dice e dopo quanti secondi: è un difetto da riparare con il suo test prima.

### 9. Un programma cambiato, o sparito, mentre ELA gira — e la pulizia

ELA fissa l'identità di ogni programma dichiarato **all'avvio**, e la riconfronta prima di chiedere e
prima di eseguire. Per vederlo serve un programma che puoi cambiare tu:

```
mkdir -p ~/ela-prova/bin && cp /bin/echo ~/ela-prova/bin/eco
```

Aggiungi `"Users/tu/ela-prova/bin/eco"` a `ELA_TERMINAL_PROGRAMS` — senza la barra iniziale —,
riavvia, e fai un piano che lo usa:

```
sed 's#"bin/echo"#"Users/tu/ela-prova/bin/eco"#' docs/examples/terminal-echo.json > /tmp/eco.json
uv run ela task create "l'eco che cambierà"
uv run ela task plan <id> --file /tmp/eco.json
uv run ela task run <id>                 # la domanda nasce: non rispondere ancora
```

Adesso, **senza riavviare ELA**, sostituisci il programma, e rilancia lo stesso piano in un task
nuovo:

```
cp /bin/ls ~/ela-prova/bin/eco
uv run ela task create "l'eco cambiato"
uv run ela task plan <id> --file /tmp/eco.json
uv run ela task run <id>
```

**Che cosa si deve vedere**: `FAILED` **senza domanda**, con `terminal.program_changed` e una frase
che dice di riavviare ELA per accettare il programma nuovo. E se adesso approvi la domanda del primo
task e lo rilanci, il rifiuto arriva **prima dell'esecuzione**, con lo stesso codice: il file a cui
avevi detto sì non è più quello.

**Poi sparito.** Riavvia ELA, che fissa il programma com'è adesso, apri una domanda con lo stesso
piano senza rispondere, e **cancella il file**:

```
uv run ela task create "l'eco che sparirà"
uv run ela task plan <id> --file /tmp/eco.json
uv run ela task run <id>                 # la domanda nasce: non rispondere ancora
rm ~/ela-prova/bin/eco
uv run ela task create "l'eco sparito"
uv run ela task plan <id> --file /tmp/eco.json
uv run ela task run <id>
```

**Che cosa si deve vedere**: `FAILED` **senza domanda**, con **`terminal.program_gone`** — non
`terminal.program_changed`: il file non è un altro, non c'è — e una frase che dice il fatto:

```
'/Users/tu/ela-prova/bin/eco' was there when ELA started and is not there now: nothing is left to run
```

E se approvi la domanda aperta e rilanci quel task, il rifiuto arriva **prima dell'esecuzione**, con
lo stesso codice. Il terzo momento — un programma che sparisce *mentre* gira, come un
disinstallatore che si cancella da sé — non si prova a mano: lo afferma un test dell'executor, e il
passo finisce `FAILED` per verifica, con `terminal.program_gone` e l'uscita del programma nel
risultato, perché ELA non può più confermare che ciò che ha girato fosse il programma dichiarato.

**La pulizia**, che fa parte della prova: togli `usr/bin/time`, `usr/bin/env` e
`Users/tu/ela-prova/bin/eco` da `ELA_TERMINAL_PROGRAMS` (o scrivi `[]`), cancella `~/ela-prova`, e
riavvia.

## 17. L'azione che viaggia: la prova a mano di M13.3

> **Nata come bozza con la SPEC di M13.3, e resa definitiva con l'implementazione (ADR 0048).** Le
> righe della domanda sono quelle che `ela approvals` stampa: `machine`, il percorso, `does`, `disk`.
> **L'ordine è parte della prova**: il battito prima di tutto, perché una misura presa mentre il Mac
> risulta non disponibile misura una gara in cui un nodo non compete. **Un comando per blocco**, tranne
> i cicli della misura del passo 4, che sono una riga per blocco e non un comando (decisione 11).

Il Core resta su questo Mac, il nodo sul PC, la tailnet in mezzo: la preparazione è quella di §12,
passi 1–5. **Ogni uscita che è una misura va in un file**, in `~/Downloads` sul Mac; quelle del PC si
prendono in `$HOME\Downloads` e si copiano sul Mac. Il nome del file è nel comando. I comandi non
portano commenti: con la configurazione di default di zsh un `#` incollato non è un commento, e
diventa un argomento.

### 1. Il Mac che resta disponibile

Nel primo terminale, il Core con il codice di M13.3:

```
uv run ela serve
```

Nel secondo, **senza lanciare nessun task**:

```
uv run ela device list --json > ~/Downloads/m13.3-battito-1.json
```

```
sleep 90
```

```
uv run ela device list --json > ~/Downloads/m13.3-battito-2.json
```

**Che cosa si deve vedere**: nella riga di `local`, `"available": true` in tutti e due i file. La
disponibilità la deriva il Core nell'istante della lettura dall'ultimo battito, quindi `true` nel
secondo file vuol dire che nei novanta secondi qualcuno ha battuto per il Mac, e nessun `run` l'ha
fatto. Prima di M13.3 il secondo diceva `false`: novanta secondi sono più dei sessanta del TTL.
**Finché questo passo non passa, il passo 4 non si comincia.**

### 2. Il PC con una radice

Sul PC, il nodo fermo con `Ctrl-C`; poi una riga in più nel suo `.env` — la cartella deve esistere, e
non deve contenere né stare dentro `$HOME\.ela`, dove il nodo tiene il segreto, o `$HOME\ELA`, dove
stanno il codice e il `.env` del nodo:

```powershell
[IO.File]::AppendAllText("$HOME\ELA\.env", "`nELA_FS_ROOT=<radice del PC>`n")
```

```powershell
uv run python -m ela.cli node run
```

Con il modulo e non con il lanciatore: dopo un `uv sync` lo Smart App Control blocca `ela.exe` (§12).

Sul Mac:

```
uv run ela device list --json > ~/Downloads/m13.3-pc-con-radice.json
```

**Che cosa si deve vedere**: nella riga del PC, fra i tool, `fs-read` e `fs-write`, e `power_source`
`AC` — non `UNKNOWN`: la lettura dell'alimentazione del PC è quella che il blocco B del passo 4 pesa.
Senza la riga nel `.env` i due tool non ci sono, e il nodo lo dice all'avvio
con una riga («No ELA_FS_ROOT here…»).

### 3. Un file scritto sul PC, e riletto

**Stacca l'alimentatore del Mac**: con il Mac a batteria vince il PC (§12, passo 6).

```
uv run ela task create "un file sul PC" --privacy TRUSTED
```

```
uv run ela task plan <id> --file docs/examples/fs-write.json
```

```
uv run ela task run <id>
```

```
uv run ela approvals
```

**Che cosa si deve vedere**: la domanda nomina **il PC** nella riga `machine` — il suo nome e l'inizio
del suo id —, il percorso `ELA/prova.md` come il piano lo scrive nella riga `file`, in `does` «creates a
new file: the plan says nothing is there», e nella riga `disk` che ELA non ha guardato quel disco e che
il nodo rifiuta prima di agire se il disco dice altro. Poi:

```
uv run ela task approve <id> --approval <approval-id>
```

```
uv run ela task run <id>
```

La risposta è `assigned`. Dopo qualche secondo:

```
uv run ela task run <id>
```

```
uv run ela audit tail --task <id> -n 10 --json > ~/Downloads/m13.3-file-sul-pc.json
```

Sul PC:

```powershell
Get-Content "<radice del PC>\ELA\prova.md"
```

**Che cosa si deve vedere**: il task `completed`; il file sul disco del PC, con il testo del piano; e
nel registro un `EXECUTION_VERIFIED` il cui payload ha `verified_on` uguale all'id del PC — il campo
`id` della sua riga in `ela device list --json` —: **la verifica è avvenuta sul PC**, e il file che il Mac può avere allo
stesso percorso dalla prova di §15 non conta niente. Poi la lettura, con lo stesso giro e `docs/examples/fs-read.json`, e il
contenuto in `uv run ela task results <id>`.

**La perdita dichiarata, vista.** Lo stesso `fs-write.json`, in un task nuovo `TRUSTED`, sempre con il
Mac a batteria: **la domanda nasce** — ELA non vede il disco del PC, e sul Mac, dove lo vede, non
l'avrebbe fatta nascere (§15, passo 3) —; approvala, e il nodo **rifiuta prima di scrivere**. Il
rifiuto dice quale fatto il disco ha smentito, con il suo codice, fra le righe del risultato:

```
uv run ela task results <id>
```

```
error      fs.overwrite_mismatch
message    'ELA/prova.md' was declared as a new file and something is there now
```

(qui solo le due righe dell'errore; il resto del blocco è quello di sempre).

Il file sul PC resta quello di prima: il costo della domanda già condannata è un sì speso, mai un
effetto diverso da quello approvato.

### 4. La misura dei pesi

Il PC attaccato alla corrente e fermo, il passo 1 passato. **Che cosa si misura** sta nella SPEC
(«Le prove a mano»), scritto prima dei numeri: l'eco e la lettura, dieci prove per macchina — la voce
no, perché misurerebbe il motore e non la località —; sul PC dall'offerta alla consegna ricevuta, su
`local` dalla decisione `ALLOWED` al risultato registrato — mai dal piazzamento, perché lo step
comincia prima della domanda, e per una lettura misurerebbe il consenso.

**I blocchi sono cicli**, una riga ciascuno: ogni prova scrive la sua riga nel file, con l'esito e con
**Low Power Mode letto da `pmset` all'inizio e alla fine della prova**, e il ciclo **si ferma alla prima
prova che non vale** — un esito che non è `completed`, o Low Power Mode acceso — e stampa quale. Low
Power Mode su questo Mac a batteria può accendersi da solo, e raddoppia i tempi. Nel blocco B un `run`
che trova il task occupato da una consegna del PC risponde `409` e non stampa niente: il ciclo lo
riprova, e non lo conta come una prova.

**Perché nel blocco B vince il PC** (ADR 0048 §13): il Core osserva lo stato di `local` come il nodo
riporta il suo, e la corrente vale 20. Il Mac a batteria e libero vale 20 (la rete) + 0 (la corrente)
+ 10 (libero) = **30**; il PC sotto corrente e libero 5 + 20 + 10 = **35**. Attaccato, il Mac varrebbe
50 e il lavoro resterebbe sul Mac. **Una domanda lasciata aperta non occupa il Mac**: `local` è `BUSY`
(−10) solo mentre un suo tool gira, dall'avvio al risultato registrato, e i cicli qui sotto fanno un
task alla volta — a ogni piazzamento il Mac è libero.

**Blocco A, `local`**: il Mac attaccato, i task senza `--privacy`, quindi `LOCAL_ONLY`. Prima del
blocco, lo stato dei nodi:

```
uv run ela device list --json > ~/Downloads/m13.3-pesi-A-nodi.json
```

Dieci eco:

```
for i in {1..10}; do prima=$(pmset -g | awk '/lowpowermode/ {print $2}'); id=$(uv run ela task create "eco locale $i" --json | jq -r .id); uv run ela task plan "$id" --file docs/examples/echo.json > /dev/null; out=$(uv run ela task run "$id" --json); dopo=$(pmset -g | awk '/lowpowermode/ {print $2}'); line=$(echo "$out" | jq -c --argjson prova "$i" --arg prima "$prima" --arg dopo "$dopo" '. + {prova: $prova, lowpowermode_prima: $prima, lowpowermode_dopo: $dopo}'); echo "$line" >> ~/Downloads/m13.3-pesi-A-eco.jsonl; echo "$line" | jq -e '.outcome == "completed" and .lowpowermode_prima == "0" and .lowpowermode_dopo == "0"' > /dev/null || { echo "prova $i non valida: $line"; break; }; done
```

Dieci letture — ognuna chiede il consenso, e il ciclo lo dà per te. Rileggono `ELA/prova.md` sotto la
radice del **Mac**: se la prova di §15 non l'ha lasciato, scrivilo prima con `fs-write.json` in un task
senza `--privacy`.

```
for i in {1..10}; do prima=$(pmset -g | awk '/lowpowermode/ {print $2}'); id=$(uv run ela task create "lettura locale $i" --json | jq -r .id); uv run ela task plan "$id" --file docs/examples/fs-read.json > /dev/null; uv run ela task run "$id" > /dev/null; a=$(uv run ela approvals --json | jq -r --arg t "$id" '.[] | select(.task_id == $t) | .id'); uv run ela task approve "$id" --approval "$a" > /dev/null; out=$(uv run ela task run "$id" --json); dopo=$(pmset -g | awk '/lowpowermode/ {print $2}'); line=$(echo "$out" | jq -c --argjson prova "$i" --arg prima "$prima" --arg dopo "$dopo" '. + {prova: $prova, lowpowermode_prima: $prima, lowpowermode_dopo: $dopo}'); echo "$line" >> ~/Downloads/m13.3-pesi-A-lettura.jsonl; echo "$line" | jq -e '.outcome == "completed" and .lowpowermode_prima == "0" and .lowpowermode_dopo == "0"' > /dev/null || { echo "prova $i non valida: $line"; break; }; done
```

**Blocco B, il PC**: **stacca l'alimentatore del Mac**, aspetta un battito — venti secondi —, e i task
`TRUSTED`. Lo stato dei nodi deve dire `local` disponibile **e** a batteria:

```
uv run ela device list --json > ~/Downloads/m13.3-pesi-B-nodi.json
```

Ogni ciclo aspetta che il PC abbia consegnato — rilancia `run` finché la risposta non è più
`assigned` — prima di passare al task dopo: un nodo tiene un lavoro alla volta, e un'offerta che
aspetta in coda gonfierebbe la misura di quella dopo.

```
for i in {1..10}; do prima=$(pmset -g | awk '/lowpowermode/ {print $2}'); id=$(uv run ela task create "eco sul PC $i" --privacy TRUSTED --json | jq -r .id); uv run ela task plan "$id" --file docs/examples/echo.json > /dev/null; until out=$(uv run ela task run "$id" --json) && [ -n "$out" ] && ! echo "$out" | jq -e '.outcome == "assigned"' > /dev/null; do sleep 2; done; dopo=$(pmset -g | awk '/lowpowermode/ {print $2}'); line=$(echo "$out" | jq -c --argjson prova "$i" --arg prima "$prima" --arg dopo "$dopo" '. + {prova: $prova, lowpowermode_prima: $prima, lowpowermode_dopo: $dopo}'); echo "$line" >> ~/Downloads/m13.3-pesi-B-eco.jsonl; echo "$line" | jq -e '.outcome == "completed" and .lowpowermode_prima == "0" and .lowpowermode_dopo == "0"' > /dev/null || { echo "prova $i non valida: $line"; break; }; done
```

```
for i in {1..10}; do prima=$(pmset -g | awk '/lowpowermode/ {print $2}'); id=$(uv run ela task create "lettura sul PC $i" --privacy TRUSTED --json | jq -r .id); uv run ela task plan "$id" --file docs/examples/fs-read.json > /dev/null; uv run ela task run "$id" > /dev/null; a=$(uv run ela approvals --json | jq -r --arg t "$id" '.[] | select(.task_id == $t) | .id'); uv run ela task approve "$id" --approval "$a" > /dev/null; until out=$(uv run ela task run "$id" --json) && [ -n "$out" ] && ! echo "$out" | jq -e '.outcome == "assigned"' > /dev/null; do sleep 2; done; dopo=$(pmset -g | awk '/lowpowermode/ {print $2}'); line=$(echo "$out" | jq -c --argjson prova "$i" --arg prima "$prima" --arg dopo "$dopo" '. + {prova: $prova, lowpowermode_prima: $prima, lowpowermode_dopo: $dopo}'); echo "$line" >> ~/Downloads/m13.3-pesi-B-lettura.jsonl; echo "$line" | jq -e '.outcome == "completed" and .lowpowermode_prima == "0" and .lowpowermode_dopo == "0"' > /dev/null || { echo "prova $i non valida: $line"; break; }; done
```

**Che cosa si deve vedere alla fine di ogni ciclo**: nessuna riga «prova … non valida», e nel suo file
dieci righe, ciascuna con `"outcome":"completed"`, `"lowpowermode_prima":"0"` e
`"lowpowermode_dopo":"0"`. Se il ciclo si è fermato, sposta il suo file — per esempio aggiungendo `.1`
al nome — e rifai il blocco da capo: i nomi dei file sono nei comandi, e un secondo giro nello stesso
file mescolerebbe le prove.

I `sleep` non misurano niente: danno al nodo il tempo di consegnare fra un `run` e l'altro. **I tempi
si leggono dal database**, sull'orologio del Core — le assegnazioni, i risultati, e gli eventi con le
decisioni e i punteggi. Il database è `~/.ela/ela.db` se `ELA_DB_URL` non è impostata; le righe sono
di tutti i task del database, e la sessione tiene solo quelle dei task che i file `.jsonl` nominano —
nel database un id è di 32 cifre esadecimali senza trattini, nei `.jsonl` è con i trattini, e la
sessione li confronta togliendoli:

```
sqlite3 -json ~/.ela/ela.db "select a.task_id, a.device_id, a.created_at, a.claimed_at, a.delivered_at, r.capability_id, r.duration_ms, r.created_at as received_at, json_extract(r.metadata, '\$.node.ran_at') as ran_at from assignments a join execution_results r on r.task_id = a.task_id and r.step_id = a.step_id and r.status <> 'STARTED' order by a.seq" > ~/Downloads/m13.3-pesi-assegnazioni.json
```

```
sqlite3 -json ~/.ela/ela.db "select task_id, capability_id, device_id, created_at, duration_ms from execution_results where status <> 'STARTED' order by seq" > ~/Downloads/m13.3-pesi-risultati.json
```

```
sqlite3 -json ~/.ela/ela.db "select task_id, event_type, created_at, device_id, payload from audit_events where event_type in ('DEVICE_SELECTED', 'PERMISSION_DECIDED', 'STEP_STARTED', 'TOOL_EXECUTED', 'EXECUTION_VERIFIED', 'STEP_COMPLETED') order by seq" > ~/Downloads/m13.3-pesi-eventi.json
```

**Che cosa si deve vedere, prima di guardare un numero** — è la regola 5 della SPEC, e una prova che
non la rispetta non vale:

- in `m13.3-pesi-A-nodi.json` la riga di `local` disponibile e `AC`; in `m13.3-pesi-B-nodi.json`
  disponibile e `BATTERY`; in tutti e due la riga di `local` `IDLE` e la riga del PC `AC` e `IDLE`,
  non `UNKNOWN`;
- ogni riga finale di un task nei `.jsonl` dice `completed`;
- nel blocco A ogni `DEVICE_SELECTED` sceglie `local`; nel blocco B sceglie il PC, e fra i candidati
  `local` c'è, con i suoi punti e **senza** `UNAVAILABLE` fra i rifiuti: un PC che vince perché il Mac
  risultava assente misura la gara che il vincolo della review esclude;
- l'eco e la lettura valide **tutte e due**, sulle due macchine.

I numeri li legge la sessione dai file, con la regola scritta nella SPEC prima di vederli.

### 5. L'orologio

Sul Mac e sul PC, uno subito dopo l'altro, contro lo stesso server; nessuno dei due comandi imposta
l'ora — `sntp` la imposta solo con `-s` o `-S`, e `/stripchart` la legge soltanto:

```
sntp time.apple.com > ~/Downloads/m13.3-orologio-mac.txt 2>&1
```

```powershell
w32tm /stripchart /computer:time.apple.com /samples:5 /dataonly | Out-File -Encoding utf8 "$HOME\Downloads\m13.3-orologio-pc.txt"
```

**Il PC appena sveglio.** Sospendi il PC per almeno un'ora. Al risveglio, **la misura prima di
qualunque altra cosa** — e mai `w32tm /resync`, né avviare il servizio dell'ora per leggerne lo stato,
perché avviarlo è già una risincronizzazione:

```powershell
w32tm /stripchart /computer:time.apple.com /samples:5 /dataonly | Out-File -Encoding utf8 "$HOME\Downloads\m13.3-orologio-pc-sveglio.txt"
```

E sul Mac, nello stesso minuto:

```
sntp time.apple.com > ~/Downloads/m13.3-orologio-mac-2.txt 2>&1
```

**Solo dopo**, sul PC, la prova che fra il risveglio e la misura nessuno ha toccato l'ora — gli eventi
di sistema delle ultime due ore: il risveglio (`Power-Troubleshooter`, con l'istante in cui la
macchina si è svegliata), ogni cambio dell'ora (`Kernel-General`, con l'ora vecchia e la nuova), ogni
sincronizzazione del servizio dell'ora (`Time-Service`):

```powershell
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddHours(-2)} | Where-Object { $_.ProviderName -in 'Microsoft-Windows-Power-Troubleshooter','Microsoft-Windows-Kernel-General','Microsoft-Windows-Time-Service' } | Format-List TimeCreated, ProviderName, Id, Message | Out-File -Encoding utf8 "$HOME\Downloads\m13.3-orologio-pc-sveglio-eventi.txt"
```

**Che cosa si deve vedere**: un risveglio, e **nessun cambio dell'ora e nessuna sincronizzazione fra
il risveglio e l'istante della misura** — tranne il cambio del risveglio stesso, «System time
synchronized with the hardware clock». Se ce n'è un altro, la lettura non misura il risveglio: si rifà
dopo un'altra sospensione.

**Il risveglio non è il caso peggiore.** La SPEC lo pensava, e la misura del 2026-09-26 l'ha smentito
(ADR 0048 §14): al risveglio Windows rimette l'ora da quella dell'orologio hardware, e l'errore è quello
accumulato dall'ultima sincronizzazione, come da acceso — 0,39 s dopo dieci ore di sonno, 6,94 s la sera
prima, dopo otto giorni senza sincronizzarsi. Il peggio è il PC rimasto più a lungo senza sincronizzarsi,
e lo dice la storia delle correzioni del servizio dell'ora: gli eventi `Kernel-General` 1 degli ultimi
trenta giorni, esclusi i risvegli. Nei trenta giorni prima della prova, il peggio è stato 38,3 s avanti.

La differenza fra lo scarto del PC e quello del Mac è la deriva del nodo rispetto al Core, e si
confronta con i 180 s che una decisione ha di vita nel caso peggiore — finché al sì restano almeno cinque minuti: in
fondo alla sua ora sono meno, fino a zero (ADR 0090 §4). **Il segno non si deduce a
memoria**: lo si legge dalla documentazione dei due strumenti e lo si conferma con il numero di ELA —
`ran_at` meno l'istante in cui il Core ha ricevuto la busta, dalle consegne del blocco B —, che è un
limite inferiore: un valore positivo dice che il PC è avanti almeno di tanto, uno negativo non dice che
è indietro. `Out-File` di PowerShell 5.1 scrive un BOM: il file si legge lo stesso.

### 6. La seconda metà del passo 9 di M13.2

La prova di §16, passo 9, dal paragrafo «Poi sparito», **nella sostanza com'è scritta**; qui i
comandi sono uno per blocco e senza i commenti in coda, e c'è la preparazione, che la pulizia di
M13.2 ha tolto e un riavvio del Mac cancella da `/tmp`. Un programma da cancellare:

```
mkdir -p ~/ela-prova/bin
```

```
cp /bin/echo ~/ela-prova/bin/eco
```

Aggiungi `"Users/tu/ela-prova/bin/eco"` a `ELA_TERMINAL_PROGRAMS` nel `.env` — senza la barra
iniziale —, riavvia `ela serve` nel primo terminale, e prepara il piano:

```
sed 's#"bin/echo"#"Users/tu/ela-prova/bin/eco"#' docs/examples/terminal-echo.json > /tmp/eco.json
```

Una domanda aperta, a cui **non** rispondere:

```
uv run ela task create "l'eco che sparirà"
```

```
uv run ela task plan <id> --file /tmp/eco.json
```

```
uv run ela task run <id>
```

Poi il file sparisce, mentre ELA gira:

```
rm ~/ela-prova/bin/eco
```

```
uv run ela task create "l'eco sparito"
```

```
uv run ela task plan <id> --file /tmp/eco.json
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**: questo secondo task `FAILED` **senza domanda**, con
**`terminal.program_gone`**, e la frase di §16. Poi approva la domanda del primo task e rilancialo:

```
uv run ela approvals
```

```
uv run ela task approve <id> --approval <approval-id>
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**: il rifiuto **prima dell'esecuzione**, con lo stesso codice. La pulizia è
quella di §16: togli la voce da `ELA_TERMINAL_PROGRAMS`, cancella `~/ela-prova`, e riavvia.

## 18. La pagina che mente e la pagina spoglia: la prova a mano di M17.2b e M17.2c

> **Eseguita dall'utente il 2026-09-27 a `f85b228`**, su questo Mac (la porta era 8351) e
> sull'iPhone. **Passati i passi 1–4 e 6; il 5 è saltato**, per decisione dell'utente, e ciò che
> doveva mostrare lo affermano i test sull'orologio finto (sotto). Nata come bozza con le SPEC del
> 2026-09-26 e allineata all'implementazione: gli ADR sono [0049](adr/0049-finished-on-the-homes.md) e
> [0050](adr/0050-sheets-inside-the-page.md), accettati dopo questa prova. Sotto ogni passo, **ciò
> che si deve vedere** è l'istruzione per chi la rifà, e **nella prova del 2026-09-27** ciò che è
> successo.

Due riparazioni. **M17.2b**: un task finito non sparisce più dalle home — la console e il telefono
elencano, accanto ai vivi, gli ultimi task arrivati in uno stato finale, l'ultimo per primo. **M17.2c**:
la pagina d'arruolamento, la prima che un browser nuovo vede, ha l'aspetto di ELA, senza che nessuna
rotta risponda a chi non è ancora nessuno.

Presuppone il Command Center arruolato su `127.0.0.1` (§14) e il telefono arruolato **in Chrome**, il
browser predefinito (§13). Tre passi **nessun test può farli al posto tuo**: il secondo e il terzo,
perché l'hash del foglio lo calcola il browser, e se ne calcola un altro la pagina arriva senza stile —
lo vede solo un browser vero, e i motori sono due, Blink e WebKit —; e il quarto, perché l'ordine in
cui un utente ritrova i suoi esiti si guarda sulle due pagine insieme.

### 1. Il Core dal codice giusto, e lo schema

M17.2b aggiunge una colonna — l'ora in cui un task è finito —, e ELA non migra all'avvio (§2):

```
uv run alembic upgrade head
```

`alembic upgrade head`, in questo repository, **non stampa niente**: non c'è una configurazione di
log che gli faccia dire quale migrazione ha applicato. A dirlo è la domanda successiva:

```
uv run alembic current
```

```
0012 (head)
```

```
uv run ela serve
```

**Che cosa si deve vedere**: `0012 (head)`, e ELA che parte. Sulla home del Command Center, nella
tessera «Task», il gruppo «Finiti» con i task delle prove precedenti.

**Nella prova del 2026-09-27**: l'upgrade non ha stampato niente — la bozza prometteva «la migrazione
`0012` applicata», che il comando non dice, ed è il rilievo che ha portato qui `alembic current` —;
`alembic current` ha risposto `0012 (head)`; sulla home della console, il gruppo «Finiti» con i task
delle prove precedenti.

### 2. La pagina d'arruolamento, sul Mac, in due browser

In **Chrome**, il browser predefinito del Mac, una finestra in incognito (⇧⌘N): non ha il cookie della
console. Apri lo stesso indirizzo di §14, `http://127.0.0.1:<porta>/console`.

**Che cosa si deve vedere**: la stanza scura e il carattere delle altre pagine di ELA, il titolo e le
frasi del design system, i campi e il bottone del design system — non la pagina bianca con il
carattere del browser. Poi un arruolamento vero da lì, perché la pagina è cambiata: conia il codice

```
uv run ela node enroll --privacy TRUSTED --role console
```

incollalo, dai un nome che la distingua, invia. **Che cosa si deve vedere**: la home. Se non vuoi
tenere quella console nel registro, revocala — la finestra normale resta arruolata —, con l'id della
riga che porta quel nome:

```
uv run ela device list
```

```
uv run ela node revoke <id della console>
```

Poi in **Safari**, una finestra privata (⇧⌘N), lo stesso indirizzo: **la stessa pagina, vestita**.
Chiudila senza arruolarla.

**Nella prova del 2026-09-27**: in Chrome in incognito la pagina d'arruolamento è arrivata vestita;
l'arruolamento vero, con il nome «prova incognito», è riuscito ed è arrivato alla home. **La revoca
non è stata fatta**, per scelta dell'utente: quell'identità resta nel registro. In Safari, finestra
privata, la pagina è arrivata vestita, ed è stata chiusa senza arruolarsi.

### 3. La pagina d'arruolamento, sull'iPhone in Chrome

In Chrome, una **scheda in incognito**, all'indirizzo di §13, `http://<ip tailnet del Mac>:<porta>/companion/`
— la porta è quella del passo 2, e di `ela diagnostics`.

**Che cosa si deve vedere**: la stessa pagina del passo 2, con la cornice del telefono. **Tocca il
campo del codice**: la tastiera sale e **la pagina non si ingrandisce**, come nella prova di M17.1 — un
campo che ingrandisce la pagina è un campo che il foglio non ha raggiunto. Poi un arruolamento vero da
lì — il modulo del telefono non è quello della console: il campo Sistema è fisso —:
conia il codice al Mac,

```
uv run ela node enroll --privacy TRUSTED --role companion
```

incollalo nella scheda in incognito, dai un nome che la distingua, invia. **Che cosa si deve
vedere**: la home del telefono. Se non vuoi tenere quell'identità, revocala — la scheda normale di
Chrome resta arruolata —, con l'id della riga che porta il nome che hai appena dato:

```
uv run ela device list
```

```
uv run ela node revoke <id del companion>
```

**Nella prova del 2026-09-27**: su `http://100.76.92.39:8351/companion/`, in Chrome in incognito, la
pagina è arrivata vestita, e toccando il campo del codice la pagina non si è ingrandita.
L'arruolamento vero, con il nome «prova incognito telefono», è riuscito; non revocato, per scelta
dell'utente.

### 4. Un task creato prima e finito dopo

Il comando di §16, passo 5, con il timeout abbassato: presuppone §15 e §16 fatte, e la cartella
dello scope che c'è. Nel `.env`, **aggiungi** `"usr/bin/time"` alla lista di `ELA_TERMINAL_PROGRAMS` —
la pulizia di §16 l'ha tolto; con la lista vuota diventa la prima riga qui sotto — e abbassa il
timeout a dieci secondi, poi riavvia `ela serve`:

```
ELA_TERMINAL_PROGRAMS=["usr/bin/time"]
```

```
ELA_TERMINAL_TIMEOUT_SECONDS=10
```

Il comando lungo **si crea per primo**, `TRUSTED`, così il telefono ne vede l'obiettivo:

```
uv run ela task create "dormire troppo" --privacy TRUSTED
```

```
uv run ela task plan <id> --file docs/examples/terminal-timeout.json
```

Poi un'eco, **senza `--privacy`**: resta sul Mac — un'eco `TRUSTED` può viaggiare al PC e tornare
`assigned` (§17) —, e dal telefono se ne vede l'id e non l'obiettivo, perché il tetto vale anche per
un task finito. Creala, pianificala e lanciala **subito**:

```
uv run ela task create "un'eco"
```

```
uv run ela task plan <id> --file docs/examples/echo.json
```

```
uv run ela task run <id>
```

L'eco è `COMPLETED`. **Adesso** il comando lungo, con l'id di «dormire troppo»:

```
uv run ela task run <id>
```

```
uv run ela task approve <id> --approval <approval-id>
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**: dopo una decina di secondi «dormire troppo» è `FAILED`, con
`terminal.timeout`. Sulla home del Command Center, nel gruppo «Finiti», **«dormire troppo» è il primo**,
con `FAILED`, anche se è stato creato prima dell'eco — l'ordine è quello della fine, non della nascita
—, e l'eco è seconda, `COMPLETED`; un clic su «dormire troppo» porta al suo riassunto. Sulla home del
telefono, nel gruppo «Finiti», lo stesso ordine: «dormire troppo» con `FAILED`, poi l'id dell'eco con
`COMPLETED`, senza collegamenti.

**Nella prova del 2026-09-27**: «dormire troppo» (`8c71d897…`) creato prima dell'eco (`f70a69aa…`).
L'eco è finita `COMPLETED`; poi «dormire troppo», dopo il sì, `FAILED` con `terminal.timeout`. Su tutte
e due le home «dormire troppo» è il primo dei finiti, con `FAILED`, e l'eco è seconda. Sulla console
un clic porta al riassunto; sul telefono l'eco compare con il suo id, e le righe dei finiti non sono
collegamenti. I titoli dichiarano il limite.

**Trovato qui, e non preso.** Il primo `ela task run` di «dormire troppo», con esito
`waiting_approval`, ha stampato sotto `steps executed` lo step che aspettava il sì, e quello step
non era stato eseguito: misurato, `steps` contiene gli step consegnati all'executor, qualunque cosa
abbia fatto. È registrato come riparazione, **M6.3b** (`docs/milestones/M6.3b.md`). ***Riparato da
M6.3b il 2026-09-28***: la riga si chiama `steps handled`, e porta gli step su cui la corsa ha dato
la sua risposta (ADR 0051); la prova è la §19.

### 5. Un terzo task che finisce dopo, e il primo che resta

```
uv run ela task create "un'altra eco"
```

```
uv run ela task plan <id> --file docs/examples/echo.json
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**: su tutte e due le home l'eco nuova è **prima**, e «dormire troppo» è
**ancora lì**, seconda, con `FAILED`. Il titolo del gruppo dichiara il limite — «Finiti · gli ultimi
8» sulla console, «Finiti · gli ultimi 6» sul telefono — e, se le prove precedenti hanno lasciato più
finiti di così, dice di quanti: «Finiti · gli ultimi 8 di 23». Lo stesso, dal terminale:

```
uv run ela task finished
```

**Nella prova del 2026-09-27: saltato**, per decisione dell'utente — non passato. Ciò che doveva
mostrare lo affermano i test su un orologio che il test sposta fra un'esecuzione e l'altra:
l'ultimo a finire è il primo sulla console, sul telefono, nella rotta e nella CLI
(`test_the_last_to_finish_comes_first_even_if_it_was_born_first`,
`test_on_the_phone_the_last_to_finish_comes_first`,
`test_the_finished_route_answers_the_last_to_finish_first_and_how_many`,
`test_finished_shows_the_last_to_finish_first`), il limite e il totale
(`test_the_finished_route_keeps_the_last_and_counts_them_all`,
`test_finished_says_its_limit_and_how_many_there_are`), e i titoli che dichiarano il limite sulle
due home.

### 6. Un task fermato dal telefono, che resta sul telefono

Un task vivo che non gira: creato e pianificato, e **non** lanciato, resta `QUEUED`. `TRUSTED`, così
il telefono ne vede l'obiettivo:

```
uv run ela task create "da fermare" --privacy TRUSTED
```

```
uv run ela task plan <id> --file docs/examples/echo.json
```

Sul telefono, nella home, il gruppo «Vivi» ha «da fermare» con `QUEUED`. Toccalo: la seconda pagina
chiede la conferma. Ferma.

**Che cosa si deve vedere**: la home del telefono, e «da fermare» **è primo nel gruppo «Finiti»**, con
`CANCELLED`. È l'unico caso rotto prima di M17.2b che solo il telefono mostra: un task fermato dal
telefono spariva dal telefono nello stesso istante.

**Nella prova del 2026-09-27**: «da fermare» (`a0d9bd07…`), in `QUEUED`, fermato dal telefono, è il
primo dei finiti, con `CANCELLED`.

**Se non si vede così**: se «dormire troppo» manca da una delle due home, o non è primo al passo 4, o
«da fermare» manca dal telefono al passo 6, è il difetto di M17.2b che non è riparato su quella
superficie. Se una pagina d'arruolamento è arrivata
senza stile, salva dal Mac la risposta intera, intestazioni comprese, e portala nella review:

```
curl -s -D ~/Downloads/m17.2c-401-intestazioni.txt -o ~/Downloads/m17.2c-401.html http://127.0.0.1:<porta>/console
```

**La pulizia**, che fa parte della prova: togli `usr/bin/time` da `ELA_TERMINAL_PROGRAMS` e la riga
di `ELA_TERMINAL_TIMEOUT_SECONDS`, e riavvia. **Nella prova del 2026-09-27**: fatta, ed ELA
riavviato.

## 19. La parola degli step: la prova a mano di M6.3b

> **Eseguita dall'utente il 2026-09-28 a `f1861b3`**, su questo Mac (la porta era 8351). **Passati i
> passi 1–3.** Nata come bozza con la SPEC dello stesso giorno e allineata all'implementazione: la
> parola è `steps handled` (decisione 1), l'ADR è [0051](adr/0051-steps-handled.md), accettato dopo
> questa prova. Sotto ogni passo, **ciò che si deve vedere** è l'istruzione per chi la rifà, e **nella
> prova del 2026-09-28** ciò che è successo.

Una riparazione. `ela task run` stampava sotto `steps executed` anche lo step su cui ELA si era fermato
a chiedere, e quello step non era stato eseguito (§18, passo 4). La riga adesso si chiama `steps
handled`: gli step su cui, in quella corsa, ELA ha dato la sua risposta — eseguiti, falliti, negati, o
fermi sul tuo consenso.

È breve: l'esempio di §5 e §6 sul tuo ELA, con il suo `.env` com'è e il Core acceso dal codice del
branch (`uv run ela serve`). Il sì non si dà mai, quindi niente si scrive sul disco.

### 1. Una corsa che si ferma a chiedere

```
uv run ela task create "la parola degli step"
```

```
uv run ela task plan <id> --file docs/examples/first-task.json
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**, identico al blocco di §6:

```
outcome        waiting_approval
reason         —
state          WAITING_APPROVAL
steps handled  9c5b8f26-1a2b-4c3d-8e4f-000000000001, 9c5b8f26-1a2b-4c3d-8e4f-000000000002
stopped step   —
```

Il primo id è l'eco, eseguita; il secondo è lo step su cui ELA si è fermato a chiedere, e non è stato
eseguito. Se il telefono è arruolato (§13), la domanda suona anche lì: è atteso.

**Nella prova del 2026-09-28**: il task `8e837b0d-99c8-519d-a06b-2b9b2c31cb96`, con il piano di
`docs/examples/first-task.json`. La corsa è tornata con `outcome waiting_approval`, `reason —`, `state
WAITING_APPROVAL` e `steps handled 9c5b8f26-1a2b-4c3d-8e4f-000000000001,
9c5b8f26-1a2b-4c3d-8e4f-000000000002`: **identica al blocco di §6**. Gli id coincidono con quelli della
guida perché li fissa il file del piano.

### 2. Il no, e la corsa che trova il task chiuso

```
uv run ela approvals
```

```
uv run ela task deny <id> --approval <approval-id>
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**:

```
outcome        denied
reason         deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by 6c38f1c5-6cda-5680-8a7a-4f061588deed)
state          DENIED
steps handled  —
stopped step   —
```

Nessuno step trattato: la corsa ha trovato il task già chiuso dal tuo no — lo step che chiedeva l'ha chiuso la
risposta —, e la riga `reason` dice chi l'ha chiuso: `deny_by_approval`, con l'id dell'identità che ha risposto, che
dalla riga di comando è quello di `local`, la persona a questa macchina.

***Riscritto il 2026-10-02*** (M13.1c, ADR 0055): fino a M13.1c la riga era `reason —`, come nella prova qui sotto.

***Annotato il 2026-10-08*** (M13.1e, ADR 0059): da M13.1e, sotto la riga `reason` di un no, la corsa stampa anche
`answered by  the command line on the Core` — chi ha risposto, con il nome fisso del token del Core. Il blocco resta il
verbale del 2026-10-02.

**Nella prova del 2026-09-28**: `ela approvals` ha mostrato la domanda
`601ecd9c-d168-5fb5-834e-17d8984ba95b` — `workspace.write_note` su `workspace/notes/first-task.md`,
`LOW`. Il no ha portato il task a `DENIED`, e la corsa dopo è tornata con `outcome denied`, `reason —`,
`state DENIED` e `steps handled —`. È stata lanciata due volte, per errore, con la stessa uscita tutte e
due le volte: il file delle uscite la contiene due volte.

**Trovato qui, e non preso.** Il blocco di `ela approvals` stampato in questo passo ha le righe
`question expires`, `grant if you say yes` e `target`; quello di §6 mostra ancora `grant`, `expires` e
`file`, nell'ordine di prima di M13.1, che le ha cambiate con la correzione della sua prova a mano
(`f08bbfd`), e la frase sotto spiega il trattino di `file`. Non è una frase su `steps`: che cosa farne
lo decide il revisore.

***Annotato il 2026-10-02***: il blocco di §6 l'ha riparato **M13.1d**, e da allora un test confronta ogni
blocco di `ela approvals` della guida con ciò che la CLI stampa.

### 3. Che cosa dice l'help

```
uv run ela task run --help
```

**Che cosa si deve vedere**: la frase che dice che cosa è uno step trattato — «A step is handled when
the executor gave its answer about it in this call» —, e che la ragione di `denied` e `failed` c'è
quando la corsa l'ha ricevuta.

**Nella prova del 2026-09-28**: l'help di `ela task run` contiene la definizione di uno step trattato,
«``—`` means the run handled no step», e la frase che dice che la ragione di `denied` e `failed` c'è
quando la corsa l'ha ricevuta.

***Annotato il 2026-10-02*** (M13.1c, ADR 0055): da M13.1c l'help dice che `denied`, `failed`, `cancelled` ed
`expired` portano **sempre** il loro perché, lo stesso alla corsa che chiude il task e a ogni corsa dopo; «quando la
corsa l'ha ricevuta» non c'è più. Lo prova §22, passo 5.

Le uscite dei tre passi, integrali, in un file: `~/Downloads/m6.3b-prova.txt`. **Nella prova del
2026-09-28** ci sono le uscite dal `plan` in poi, scritte con `tee`.

## 20. Il browser: la prova a mano di M13.4

> **Bozza, scritta con la SPEC di M13.4 il 2026-09-29**, prima di ogni riga di codice, e allineata lo
> stesso giorno alle decisioni 1–14 della review: i comandi e le uscite attese sono quelli che la SPEC
> decide, e **allineata all'implementazione**: i piani sono in [`examples/`](examples/), e la suite li
> manda a ELA byte per byte (`tests/api/test_examples_browser.py`); le frasi dei messaggi sono quelle
> che il codice scrive. L'ADR è [0052](adr/0052-browser.md), `Proposta` fino a questa prova.

***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): da M13.17 il diniego `SCOPE` di un sito non dichiarato nomina il
sito e non l'elenco dei siti — «targets ['example.org'] of browser.read are not within its scope (uv run ela
diagnostics shows it)» —, e l'elenco si legge in `uv run ela diagnostics`, alla riga `scopes`. I blocchi qui sotto
sono l'uscita del loro giorno; gli eventi già nell'audit tengono la frase di prima.

Da M13.4 ELA apre pagine in un browser suo. `browser.read` è `LOW`: dentro i siti che dichiari **non
chiede**, e fuori nega. `browser.act` — riempire dei campi e cliccare — è `HIGH`, come `fs.write` e
`terminal.run`: chiede **ogni volta**, e nessuna policy potrà coprirlo in anticipo.

**Prima di cominciare, una frase da leggere per intero.** Il browser di ELA è **vuoto** a ogni step:
nessun cookie, nessun login, niente del tuo Chrome o del tuo Safari — il sito vede un visitatore, non
te. Un sito che dichiari è un sito che ELA può **visitare senza chiederti niente**. E ciò che un click
manda — un modulo, un messaggio, un ordine — **non si riprende**: ELA non sa se un click manda qualcosa
prima di averlo fatto, e per questo te lo chiede ogni volta.

***Annotato il 2026-10-07*** (M14.2, [ADR 0058](adr/0058-planner.md) §9): **da M14.2 il piano lo può scrivere il
modello**, e una lettura è un GET che compone lui: può portare al sito dichiarato parole del tuo obiettivo, e se il
sito fa qualcosa su un GET, lo fa. `browser.read` resta `LOW` perché un piano del modello lo avvii tu, dopo averlo
letto con i suoi argomenti (§5); dichiara solo siti a cui una lettura non fa fare niente.

***Annotato il 2026-10-09*** (M14.3, [ADR 0060](adr/0060-guided-browser.md)): **da M14.3 un `browser.read` e un
`browser.act` li chiede anche il modello di una sessione guidata** (sezione 26), un gesto alla volta. Ogni gesto è un task figlio,
deciso dal Guardian come questi: `browser.read` resta `LOW` e dentro i siti della sessione non chiede — la sessione l'hai
avviata tu, con un sì che nomina la frase, i siti, il modello, il costo e la durata —; `browser.act` resta `HIGH`, e chiede
ogni volta anche lì. Il browser resta vuoto: M14.3 non porta nessun pezzo di profilo.

Cinque dei passi qui sotto **nessun test può farli al posto tuo**: il primo, perché il messaggio è
scritto per un essere umano; il quarto, perché la domanda si legge — sul telefono e in console — prima
di dire sì; il sesto e il settimo, perché un «ferma» e una fermata a metà di una pagina lenta si vedono
solo con due terminali; e l'ottavo, perché una difesa che nega prima della domanda si prova
**dall'assenza del campanello**.

La prova usa due siti veri: `example.com`, per leggere, e `httpbin.org`, che ha un modulo di prova e
rimanda indietro ciò che riceve — se lo tenga non si sa; ciò che riceve è un marcatore innocuo. **Il
passo 4 invia davvero un modulo** a `httpbin.org`. Se `httpbin.org` risponde con un errore `5xx`, il
passo si ripete più tardi, **senza cambiare sito**.

**Mai una password o una carta in un piano.** ELA rifiuta di scrivere in un campo che si dichiara
password o carta, ma il rifiuto arriva **dopo** il sì: il valore sarebbe già nel piano, nella domanda
— anche sul telefono — e nella tabella delle approvazioni, che non si cancella. E il riconoscimento è
parziale: una password in un campo di testo qualunque passa.

### 0. Lo shell di Chromium

```
uv sync --locked
```

```
uv run playwright install --only-shell chromium
```

**Che cosa si deve vedere**: due scaricamenti, «Chrome Headless Shell 153.0.8010.12» e «FFmpeg», da
`cdn.playwright.dev`, in `~/Library/Caches/ms-playwright`. Una volta sola per macchina, e di nuovo
quando il lock porta una versione nuova di Playwright.

```
ls ~/Library/Caches/ms-playwright
```

```
chromium_headless_shell-1243
ffmpeg-1011
```

### 1. ELA che non parte — il messaggio che devi leggere

Senza `ELA_BROWSER_SITES` nel `.env`:

```
uv run ela serve
```

**Che cosa si deve vedere**: ELA non parte, e il messaggio nomina la variabile, dice la riga da
scrivere — un nome di sito per voce, senza `https://` — e dice che `[]` è una risposta ammessa,
«nessun sito», e non un errore. Leggilo per intero: se una frase ti costringe a rileggere, è un
difetto da riportare.

```
uv run ela init; echo "exit $?"
```

**Che cosa si deve vedere**: il file c'è già e non si tocca; `ELA_BROWSER_SITES` è nominata fra le
righe che mancano, e `exit 2`.

### 2. I siti, nel `.env`

```
ELA_BROWSER_SITES=["example.com", "httpbin.org"]
```

Un sito è **se stesso e basta**: `www.example.com` non è `example.com`, e si dichiara a parte. Poi:

```
uv run ela serve
```

### 3. Una lettura senza domanda, un sito che non hai dichiarato, e una pagina che porta altrove

```
uv run ela task create "leggere una pagina"
```

```
uv run ela task plan <id> --file docs/examples/browser-read.json
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**: nessuna domanda, nessun campanello:

```
outcome        completed
reason         —
state          COMPLETED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000001
stopped step   —
```

```
uv run ela task results <id>
```

**Che cosa si deve vedere**: l'indirizzo `https://example.com/`, lo stato `200`, il titolo «Example
Domain» e il testo del paragrafo, «This domain is for use in documentation examples…». Il verifier
l'ha riletto sulla pagina, non dal risultato. (Il piano legge `body > p:first-of-type`: il 2026-09-30
la pagina non ha un `<h1>`, e il suo JavaScript le aggiunge altri paragrafi, dove `p` sarebbe
`browser.element_ambiguous`. Se example.com cambia ancora, è il piano da correggere, non ELA.)

Poi, in un task nuovo, `browser-read-outside.json` — `example.org`, che non hai dichiarato:

```
outcome        denied
reason         deny_by_decision: EXECUTING -> DENIED (targets ['example.org'] of browser.read are not within scope ['example.com', 'httpbin.org'])
state          DENIED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000002
stopped step   —
```

E in un task nuovo `browser-left-site.json`: `httpbin.org` è dichiarato, ma la pagina manda il
browser su `example.org`.

```
outcome        failed
reason         fail: EXECUTING -> FAILED (browser.left_site: the page of httpbin.org went to https://example.org, which is not a declared site: the browser did not follow, and nothing was sent there)
state          FAILED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000003
stopped step   —
```

### 4. Un modulo, e la domanda da leggere prima del sì

Due giri, come in §15, passo 6: **uno `LOCAL_ONLY`**, il default, a cui si risponde dal Mac, e **uno
`TRUSTED`**, a cui si risponde dal telefono.

**Il giro `LOCAL_ONLY`, risposto dal Mac.**

```
uv run ela task create "inviare un modulo di prova"
```

```
uv run ela task plan <id> --file docs/examples/browser-act.json
```

```
uv run ela task run <id>
```

```
outcome        waiting_approval
reason         —
state          WAITING_APPROVAL
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000005
stopped step   —
```

```
uv run ela approvals
```

**Che cosa si deve vedere**, in `ela approvals` e nell'Approval Center (§14), **tutto**: il sito,
`httpbin.org`; l'indirizzo per intero, `https://httpbin.org/forms/post`; i gesti, **come una lista**
— `["fills input[name=custname] with “ELA prova 7431”", "clicks form button"]`: fra parentesi quadre,
ogni gesto fra virgolette, come le tre superfici scrivono gli argomenti di un comando (M13.2,
decisione 12), perché un valore non possa travestirsi da un gesto in più —; il testo atteso; i 30
secondi; e la frase che dice che il browser è vuoto, che il sito vede un visitatore e non te, e che
ciò che manda non si riprende. Una superficie che non mostra tutto non deve offrire il sì.

**Sul telefono** (§13) la domanda c'è, ma il sì no: il task è `LOCAL_ONLY`, e la pagina dice

```
Il contenuto resta sul Mac: rispondi da lì.
```

**Non è un difetto: è la regola che funziona** (§15, passo 6). Si risponde dal Mac:

```
uv run ela task approve <id> --approval <approval-id>
```

```
uv run ela task run <id>
```

```
outcome        completed
reason         —
state          COMPLETED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000005
stopped step   —
```

`uv run ela task results <id>`: lo stato della pagina del modulo, `200`, e due gesti fatti — il campo
e il click. La pagina dopo il click non la riporta il tool: l'ha guardata il verifier, che ha visto
comparire il testo atteso. E il marcatore **non** è nell'audit:

```
uv run ela audit tail --task <id> -n 30 --json | grep -c "ELA prova 7431"
```

```
0
```

**Il giro `TRUSTED`, risposto dal telefono.** In un task nuovo, creato più largo:

```
uv run ela task create "inviare un modulo dal telefono" --privacy TRUSTED
```

```
uv run ela task plan <id> --file docs/examples/browser-act.json
```

```
uv run ela task run <id>
```

**Che cosa si deve vedere**: con l'iPhone aperto sulla pagina del companion (§13), il campanello
suona, e la pagina mostra **tutti i campi** che mostra `ela approvals` — il sito, l'indirizzo, i gesti
come lista, il testo atteso, il tempo, la frase — **e offre il sì**. Rispondi dal telefono: il sì fa
ripartire il task nella stessa richiesta, fino a `COMPLETED`, e `uv run ela task show <id>` lo dice.

### 5. Un bottone che non c'è

In un task nuovo, `browser-act-missing.json`: il sì, poi di nuovo `run`.

```
outcome        failed
reason         fail: EXECUTING -> FAILED (browser.element_missing: gesture 2 of 2 names no visible element on the page of httpbin.org within the 30 s of the step; 1 gesture was made)
state          FAILED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000006
stopped step   —
```

**Che cosa si deve vedere**: dopo trenta secondi, la frase dice che **un gesto è stato fatto** — il nome è
scritto nel campo, e il bottone che non c'è è stato aspettato fino allo scadere del tempo dello step: da
M13.10 ogni gesto aspetta il suo elemento quando serve (ADR 0065), e i gesti prima di uno che manca sono
fatti —; sulla pagina non lo vedi, perché ELA l'ha chiusa. Il sì è speso: la domanda è nata prima che ELA
aprisse la pagina, e questo è il suo prezzo.

### 6. Il «ferma» a metà corsa, com'è oggi

> **Superato da M6.3c** (§21, ADR 0054 §11): questo passo mostra il difetto com'era quando M13.4 è stata
> provata, e da M6.3c non si riproduce più. Il «ferma» arriva al browser prima della navigazione o prima del
> primo gesto; `run` risponde `cancelled`, **mai `409`**, con la ragione del «ferma» — anche alla porta, dove
> era vuota — e con la riga `stopped step`; e uno step che aveva già agito si chiude come uno step normale. Le
> uscite qui sotto restano quelle di allora.

Nel terminale A, in un task nuovo con `browser-read-slow.json` — una pagina che risponde dopo otto
secondi:

```
uv run ela task run <id>
```

E nel terminale B, **circa tre secondi dopo l'Invio di `run`** — non subito: lo step deve essere
cominciato —, e prima che passino gli otto secondi:

```
uv run ela task cancel <id>
```

Un «ferma» dato subito dopo l'Invio arriva **prima che lo step cominci**, e `run` risponde così:

```
outcome        cancelled
reason         —
state          CANCELLED
steps handled  —
stopped step   —
```

Nessuno step trattato, e il `reason` vuoto è quello di M13.1c: il caso di M6.3c **non si vede**.
Rifallo in un task nuovo, aspettando i tre secondi.

***Annotato il 2026-10-02*** (M13.1c, ADR 0055): quel vuoto **non era di M13.1c**, che esclude `cancelled` — lo
dice già ADR 0054 §14 —, e da M6.3c non c'è più: la ragione di un «ferma» sono le sue parole. Il blocco resta il
verbale del 2026-09-30.

**Che cosa si deve vedere**, con i tre secondi: il «ferma» risponde; **il browser no** — la visita finisce —, e nel
terminale A `run` torna con il rifiuto dell'API — un `409`, che la riga di comando chiama `conflict` — ed
esce con `1`:

```
ela: conflict: task <id>: complete_step needs an EXECUTING task, not CANCELLED
```

Poi:

```
uv run ela task show <id>
```

il task `CANCELLED` e lo step **ancora `RUNNING`**; e `uv run ela task results <id>` ha un risultato
`SUCCEEDED`. **Non è il comportamento giusto**: è il difetto di M6.3c, scritto com'è — e con
`browser.act` vorrebbe dire un modulo inviato dopo il «ferma». M13.4 non lo ripara; M6.3c, la milestone
dopo, sì, e porta anche la fermata del browser prima del primo gesto.

**I nomi dell'ambiente del driver** — i nomi soltanto, mai i valori — hanno **un giro loro, con un
task loro**: in otto secondi non stanno insieme un «ferma» e un `ps`. In un task nuovo con
`browser-read-slow.json`, `run` nel terminale A, e durante gli otto secondi, dal terminale B:

```
ps eww -o command= -p "$(pgrep -f 'driver/node.*run-driver')" | tr ' ' '\n' | grep -E '^[A-Za-z_][A-Za-z0-9_]*=' | cut -d= -f1 | sort
```

**Che cosa si deve vedere**: le variabili della tua shell — `SSH_AUTH_SOCK` compresa, se la tua shell
l'ha: è dichiarato in ADR 0052 §14, e il browser non la riceve —, quelle che `uv` aggiunge e quelle di
Playwright (`PW_…`); **nessuna `ELA_`**, perché ELA legge il `.env` e non lo esporta, e **nessuna
`NODE_`**, perché il Core le toglie dal proprio ambiente quando parte. Se ne compare una, è un difetto
da riportare prima di andare avanti.

Se il comando risponde `ps: Invalid process id:`, seguito da qualche carattere senza senso, **nessun
driver stava girando**: gli otto secondi erano passati, o `run` non era ancora partito. Non c'è niente
da leggere; rifai il giro.

### 7. ELA si ferma con un browser aperto

Di nuovo `browser-read-slow.json` in un task nuovo, `run` nel terminale A, e durante gli otto secondi
**Ctrl-C nel terminale di `ela serve`**. Poi, dal terminale B:

```
pgrep -fl chrome-headless-shell
```

**Che cosa si deve vedere**: niente — nessun browser rimasto. Nel terminale A la corsa è tornata,
perché ELA, fermandosi, finisce le richieste che ha in corso:

```
outcome        failed
reason         fail: EXECUTING -> FAILED (browser.stopped: ELA stopped while the page of httpbin.org was open)
state          FAILED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000004
stopped step   —
```

`browser.stopped`, e non `browser.timeout` né `browser.failed`: il Ctrl-C arriva anche al driver di
Playwright, e ELA lo lancia in modo che non chiuda il browser da sé (la misura M5-bis della SPEC).

### 8. Lo shell che manca: il campanello che non suona

Ferma ELA, e riaccendila con i browser in una cartella vuota:

```
PLAYWRIGHT_BROWSERS_PATH=/tmp/nessun-browser uv run ela serve
```

In un task nuovo, `browser-act.json`, e `run`:

**Che cosa si deve vedere**: `failed` con `browser.not_installed`, e una frase che dice di lanciare
`uv run playwright install --only-shell chromium`; `uv run ela approvals` **non** ha una domanda nuova,
e il telefono **non** suona. Poi riaccendi ELA com'era.

### 9. Il PC sul branch: la ruota che niente lancia

Il browser non va sul PC — fino a M13.11, che ce lo porta —, ma **la ruota di Playwright sì** — con un `node.exe` dentro — a ogni
`uv sync`, e il processo del nodo importa l'adapter del browser senza costruirlo. Che lo Smart App
Control lasci stare il nodo è un fatto del PC, e si prova qui, **prima del merge**. Il `.env` del PC
**resta com'è**: il nodo non legge né chiede `ELA_BROWSER_SITES`.

Sul PC:

```powershell
cd $HOME\ELA
git fetch
git checkout m13.4-browser
uv sync --locked
Test-Path .venv\Lib\site-packages\playwright\driver\node.exe
uv run python -m ela.cli node run
```

**Che cosa si deve vedere**: `True` — la ruota è arrivata —, e il nodo che parte come sempre, senza
nessun «Un criterio di controllo dell'applicazione ha bloccato il file». Sul Mac:

```
uv run ela device list
```

**Che cosa si deve vedere**: la riga del PC disponibile, come in §12. E sul PC, da un'altra finestra
di PowerShell, nessun `node` in esecuzione:

```powershell
Get-Process node -ErrorAction SilentlyContinue
```

Poi il PC torna a `main` quando il branch è mergiato.

Le uscite di tutti i passi, integrali, in un file: `~/Downloads/m13.4-prova.txt`, e quelle del PC in
`~/Downloads/m13.4-prova-pc.txt`.

## 21. Il «ferma» a metà corsa: la prova a mano di M6.3c

> **Scritta con l'implementazione di M6.3c il 2026-10-01**, dalla bozza della SPEC
> (`milestones/M6.3c.md`, proposta 10) e con le decisioni della sua review. **Fatta da Tommaso il
> 2026-10-02 sul branch**: i passi del Mac sono passati, e il passo 8 — il PC — è il debito datato di
> [ADR 0054](adr/0054-stopped-midway.md) §16, da pagare **domenica 2026-10-04**, dopo il merge, con il Mac e
> il PC su `main`: lo script intero, una volta, e un file che dice «La prova è passata».

Da M6.3c il «ferma» — `ela task cancel`, il bottone della console, quello del telefono — **arriva al tool
che sta girando**, prima del suo punto di non ritorno: un browser che non ha ancora fatto il primo gesto non
lo fa, un programma che non è ancora partito non parte. Se il tool l'ha già passato, lo step si chiude come uno
step normale, e **ogni superficie dice che cosa aveva fatto lo step in corso**: la riga `stopped step` della
riga di comando, la frase della console e quella del telefono.

**È la prima prova a mano con uno script.** I passi meccanici — creare i task, farli girare, guardare lo step,
mandare il «ferma» nell'istante giusto, confrontare ogni uscita con quella attesa — li fa
`scripts/prova_m6_3c.py`, che **legge da questa sezione i comandi, che cosa guardare e le uscite attese**: la
guida resta la fonte di verità, e `tests/docs/test_prova_m6_3c.py` tiene allineati i due. I blocchi che lo
script legge hanno sopra un marcatore, `<!-- prova: N.tipo -->`, che il Markdown non mostra:

| Tipo | Che cosa fa lo script |
|---|---|
| `comando` | fa girare le righe una per una; `<id>` è l'id del task che il passo ha creato. Prima del «ferma», l'ultima riga gira mentre lo script guarda |
| `guarda` | guarda finché vede il segno, o finché il task finisce da sé: `processo <modello>` è un processo nuovo la cui riga di comando contiene il modello, `risultato STARTED` è la `STARTED` dello step fra i risultati del task — `su un nodo` vuole che l'abbia scritta un nodo e non il Mac —, `stato CANCELLED` è il task fermato |
| `ferma` | manda il «ferma» — `POST /tasks/<id>/cancel`, con «la prova di M6.3c» — e dice il lato dove deve cadere: prima dello step, prima del tool, prima del punto o dopo il punto |
| `atteso` | le righe che l'uscita del comando sopra deve avere: ciascuna a parole intere, dentro una riga dell'uscita e a meno degli spazi — «0» non è dentro «10» —, e nell'ordine in cui sono scritte |
| `mano` | ciò che fai tu: lo script lo stampa e non aspetta un Invio — lo verifica il `guarda` che lo segue |
| `occhio` | ciò che guardi tu: lo script lo chiede finché rispondi `s` o `n` — o «si», «sì», «no» —, e scrive la tua risposta come GUARDATO |
| `richiede` | ciò che il passo vuole dal mondo, verificato dallo script e mai chiesto: `un nodo disponibile` lo legge da ELA, `il Mac a batteria` da `pmset -g batt`; se manca, il passo è SALTATO con ciò che manca |

Lo script manda il «ferma» **quando vede lo step in corso**, non dopo un'attesa fissa; poi aspetta che lo step
in corso si chiuda, e solo allora confronta. Legge dalla trail e dai risultati **dove** è caduto il «ferma»; se
non è caduto dal lato atteso — o se il task è finito da sé prima che lo step si vedesse — stampa **DA RIPETERE**
con il lato vero e **ripete il passo da sé**, con un task nuovo, fino a tre giri: è **FALLITO** solo se sbaglia
anche il terzo, e il file dice a che giro il passo è passato — «PASSATO al secondo giro» non è «PASSATO». Non è
un difetto di ELA: in una prova vera un browser parte più o meno in fretta, e i due lati di ogni tool li provano
i test. **L'ultima riga** conta i PASSATO con i loro giri, i FALLITO, i GUARDATO con un no e i SALTATO, e dice
«La prova è passata» solo senza FALLITO, senza SALTATO e con ogni GUARDATO un sì; altrimenti dice che cosa manca.
Dove una domanda nomina il task di un altro passo, `<id del passo 2>` e gli altri, lo script scrive l'id del suo
ultimo giro: fra i finiti, i giri ripetuti lasciano più righe che passi. **A te restano la console e il
telefono**: il sì ai passi `HIGH` e il «ferma» dei passi 5 e 6 li dai lì — lo script vede da sé quando sono
fatti, e aspetta finché non lo sono —, e lì guardi gli esiti. Ciò che guardi lo script non lo giudica: te lo
chiede, e lo scrive.

### 0. Prima di cominciare

Il Mac sul codice da provare — il branch prima del merge, `main` per il giro di domenica che paga il debito
del passo 8 —, e lo shell di Chromium com'era in §20, passo 0. Sul branch:

```
git fetch
git checkout m6.3c-ferma-a-meta-corsa
uv sync --locked
```

Dopo il merge, su `main`:

```
git checkout main
git pull
uv sync --locked
```

Nel `.env`, **due righe in più** rispetto a §20:

```
ELA_BROWSER_SITES=["example.com","httpbin.org"]
ELA_TERMINAL_PROGRAMS=["bin/sleep"]
```

Se `ELA_TERMINAL_PROGRAMS` dichiara già altri programmi, aggiungi `bin/sleep` a quelli; e se avevi abbassato
`ELA_TERMINAL_TIMEOUT_SECONDS` per §16, rimettilo sopra i 97 secondi. `bin/sleep` serve a un piano solo,
[`examples/terminal-stop.json`](examples/terminal-stop.json): **toglilo alla fine**, dopo il giro di domenica
(passo 9). Poi, nel
terminale A:

```
uv run ela serve
```

E apri la console nel browser del Mac (§14) e la home del telefono (§13).

### 1. Lo script

Nel terminale B:

```
uv run python scripts/prova_m6_3c.py
```

**Che cosa si deve vedere**: lo script controlla che ELA risponda, che lo shell di Chromium ci sia, che i due
siti e `bin/sleep` siano dichiarati nel `.env` e che il tempo massimo di un comando superi i 97 secondi, e
stampa **PASSATO** per ciascuno. Se una riga dice **FALLITO**, si ferma lì con l'uscita vera: si ripara il
`.env`, si riavvia `ela serve` e si rilancia. Tutto ciò che stampa finisce anche in un file in `~/Downloads`,
`prova-m6.3c-` con la data e l'ora nel nome (`--out` per un altro). I passi che seguono li fa lo script, in
quest'ordine; qui sotto c'è ciò che legge.

> ***Annotato il 2026-10-02*** (decisione 2-bis della review di M13.1c, M13.1d e M9.6): **dal merge del branch
> `m13.1c-m13.1d-m9.6`**, ciò che manca al passo 1 non dice più **FALLITO**: il passo 1 è **SALTATO** con ciò che
> manca — «la prova richiede «…», e non è così» —, lo script si ferma lì, e l'ultima riga dice «La prova non è
> passata: il passo 1 SALTATO.». Ciò che il passo 1 controlla è ciò che la prova richiede al mondo, non un
> comportamento di ELA, e un FALLITO sembrerebbe di ELA. Il rimedio è lo stesso: si ripara il `.env`, si riavvia
> `ela serve` e si rilancia. Il giro di domenica 2026-10-04 usa lo script di `main`, com'è scritto sopra.

> ***Annotato il 2026-10-05*** (decisioni Q, R e S della review del giro su `main` del 2026-10-05, ADR 0055 §7):
> **dal merge del branch `m13.1c-m13.1d-m9.6`**, tre cose cambiano, nello script e qui.
>
> - **Q. Il passo 8 ha un esempio suo**,
>   [`examples/speak-on-a-node-to-the-end.json`](examples/speak-on-a-node-to-the-end.json), con una frase che non
>   dà istruzioni a chi ascolta. Quella di
>   [`examples/speak-on-a-node.json`](examples/speak-on-a-node.json) è scritta per §12 e chiede di premere Ctrl-C:
>   il 2026-10-05 è stato premuto sulla finestra di `ela serve`, e ELA si è fermato a metà giro. Una frase scritta
>   per una prova non si riusa in un'altra che chiede il contrario. §12 resta com'è.
> - **R. Se ELA smette di rispondere a metà giro, lo script non crolla**: scrive nel file
>   «[N] INTERROTTO: ELA ha smesso di rispondere — …» al passo in cui è successo, non fa i passi che restano, e
>   l'ultima riga dice «La prova non è passata: ELA ha smesso di rispondere al passo N.»; l'uscita è 1. Fino a R,
>   il traceback andava sul terminale e il file restava senza l'ultima riga.
> - **S. Ai passi 5 e 6, un «Ferma» dato dalla superficie sbagliata si rifà**: la ragione nomina la superficie che
>   ha fermato il task, con le parole che la console e il telefono scrivono; se non è quella che il passo chiede,
>   lo script stampa **DA RIPETERE** — «il passo umano non è stato fatto come chiesto: la ragione dice «…», il
>   passo chiede «…»» — e rifà il passo con un task nuovo, come per un «ferma» caduto dal lato sbagliato,
>   fino a tre giri. Non è un difetto di ELA, che ha scritto il vero; ogni altra differenza della ragione resta
>   un **FALLITO**.

> ***Annotato il 2026-10-06*** (decisione U della review della prova di §22): **dal merge del branch
> `m13.1c-m13.1d-m9.6`**, a una domanda dell'occhio lo script prende anche «si» e «sì» per sì e «no» per no, oltre
> a `s` e `n`; ogni altra risposta, vuota compresa, la richiede ancora.

### 2. `browser.read`, fermato prima della navigazione

Lo script crea un task con [`examples/browser-read.json`](examples/browser-read.json), stampa il suo id, lo fa
girare con `ela task run`, e manda il «ferma» **appena vede un processo nuovo dello shell di Chromium**: il tool
sta avviando il browser, e `example.com` non ha ancora visto niente.

<!-- prova: 2.comando -->
```
uv run ela task create "la prova di M6.3c: browser.read" --json
uv run ela task plan <id> --file docs/examples/browser-read.json
uv run ela task run <id>
```

<!-- prova: 2.guarda -->
```
processo chrome-headless-shell
```

<!-- prova: 2.ferma -->
```
prima del punto
```

**Che cosa si deve vedere**, nell'uscita di `run`: `cancelled`; la ragione con le parole del «ferma», mai
vuota; lo step trattato; e `stopped step` che dice che lo step in corso non aveva agito.

<!-- prova: 2.atteso -->
```
outcome        cancelled
reason         cancel: EXECUTING -> CANCELLED (la prova di M6.3c)
state          CANCELLED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000001
stopped step   had not acted
```

E fra i risultati, uno solo: `CANCELLED`, con `execution.stopped`.

<!-- prova: 2.comando -->
```
uv run ela task results <id>
```

<!-- prova: 2.atteso -->
```
b4c2d7e1-5a3f-4b69-8d20-000000000001 browser.read CANCELLED browser-read
error execution.stopped
```

### 3. `browser.act`, fermato prima del primo gesto

Lo script crea un task con [`examples/browser-act.json`](examples/browser-act.json), stampa il suo id e lo fa
girare: è `HIGH`, e arriva la domanda.

<!-- prova: 3.comando -->
```
uv run ela task create "la prova di M6.3c: browser.act" --json
uv run ela task plan <id> --file docs/examples/browser-act.json
uv run ela task run <id>
```

<!-- prova: 3.mano -->
```
Dai il sì dalla console: apri la domanda come in §20, passo 4, e premi «Sì».
```

La console fa ripartire il task nella stessa richiesta; lo script guarda da quando la domanda è nata, e manda il
«ferma» **appena vede la `STARTED` dello step**: il tool sta aprendo la pagina, e nessun campo è stato toccato.

<!-- prova: 3.guarda -->
```
risultato STARTED
```

<!-- prova: 3.ferma -->
```
prima del punto
```

**Che cosa si deve vedere**: lo step `CANCELLED`, `stopped step` che dice che non aveva agito; i risultati
`STARTED` e poi `CANCELLED` con `execution.stopped`. `httpbin.org` non ha ricevuto nessun modulo, e la console,
dopo il sì, atterra sul riassunto del task.

<!-- prova: 3.comando -->
```
uv run ela task show <id>
```

<!-- prova: 3.atteso -->
```
state CANCELLED
stopped step had not acted
b4c2d7e1-5a3f-4b69-8d20-000000000005 CANCELLED
```

<!-- prova: 3.comando -->
```
uv run ela task results <id>
```

<!-- prova: 3.atteso -->
```
b4c2d7e1-5a3f-4b69-8d20-000000000005 browser.act STARTED browser-act
b4c2d7e1-5a3f-4b69-8d20-000000000005 browser.act CANCELLED browser-act
error execution.stopped
```

### 4. `terminal.run`, fermato dopo l'`exec`

Lo script crea un task `TRUSTED` con [`examples/terminal-stop.json`](examples/terminal-stop.json) — `/bin/sleep
97` —, perché il telefono offra il sì e ne mostri lo scopo, e lo fa girare fino alla domanda.

<!-- prova: 4.comando -->
```
uv run ela task create "la prova di M6.3c: terminal.run" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/terminal-stop.json
uv run ela task run <id>
```

<!-- prova: 4.mano -->
```
Dai il sì dal telefono: apri la domanda dalla home, e premi «Sì».
```

Lo script manda il «ferma» **quando vede `sleep 97` nella tabella dei processi**: il programma è partito, e il
punto di non ritorno è passato.

<!-- prova: 4.guarda -->
```
processo sleep 97
```

<!-- prova: 4.ferma -->
```
dopo il punto
```

**Che cosa si deve vedere**: lo step `FAILED`, e `stopped step` che dice che lo step in corso aveva già agito e
che nessuna verifica ne ha constatato l'effetto; il risultato `FAILED` con `terminal.stopped`, e `ended` che
nomina la fermata del task. Il telefono, dopo il sì, torna alla home.

<!-- prova: 4.comando -->
```
uv run ela task show <id>
```

<!-- prova: 4.atteso -->
```
state CANCELLED
stopped step had acted; its effect was not verified
c6d3e2f1-7a48-4c3b-9e05-000000000001 FAILED
```

<!-- prova: 4.comando -->
```
uv run ela task results <id>
```

<!-- prova: 4.atteso -->
```
c6d3e2f1-7a48-4c3b-9e05-000000000001 terminal.run FAILED terminal-run
ended stopped_with_the_task
error terminal.stopped
```

**Nessun `sleep 97` resta vivo**: lo script lo conta nella tabella dei processi.

<!-- prova: 4.comando -->
```
ps -axo command= | grep -c "[s]leep 97"
```

<!-- prova: 4.atteso -->
```
0
```

### 5. La console

Lo script crea un task con [`examples/echo.json`](examples/echo.json), stampa il suo id, e lo lascia `QUEUED`.

<!-- prova: 5.comando -->
```
uv run ela task create "la prova di M6.3c: la console" --json
uv run ela task plan <id> --file docs/examples/echo.json
```

<!-- prova: 5.mano -->
```
Nella console, apri il task con l'id che lo script ha stampato e premi «Ferma»; leggi la conferma, poi premi «Ferma il task». Lo script aspetta finché vede il task fermato.
```

<!-- prova: 5.guarda -->
```
stato CANCELLED
```

<!-- prova: 5.occhio -->
```
La conferma dice che nessuno step nuovo partirà, che uno step che ha già agito può finire ciò che ha cominciato, e che il riassunto del task dirà se aveva agito — e non più «il task non farà più niente»?
```

Lo script controlla da sé che il task sia `CANCELLED` con la ragione della console:

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome        cancelled
reason         cancel: QUEUED -> CANCELLED (fermato dal Command Center)
state          CANCELLED
steps handled  —
stopped step   —
```

E ti chiede di guardare la home della console, dove fra i finiti ci sono i task dei passi 2–4, ciascuno con la
sua frase: lo script ti dà i loro id.

<!-- prova: 5.occhio -->
```
Fra i finiti della console: i task <id del passo 2> e <id del passo 3> dicono «Fermato prima che lo step in corso agisse.», e <id del passo 4> «Fermato, ma lo step in corso aveva già agito: nessuna verifica l'ha constatato.»?
```

<!-- prova: 5.occhio -->
```
Nel riassunto di <id del passo 2>, <id del passo 3> e <id del passo 4> la stessa frase sta accanto a «Lo step in corso», e nel piano nessuno step è disegnato come in corso?
```

### 6. Il telefono

Lo script crea un altro task come al passo 5.

<!-- prova: 6.comando -->
```
uv run ela task create "la prova di M6.3c: il telefono" --json
uv run ela task plan <id> --file docs/examples/echo.json
```

<!-- prova: 6.mano -->
```
Sul telefono, apri dalla home il task con l'id che lo script ha stampato e premi «Ferma»; leggi la conferma, poi premi «Ferma il task». Lo script aspetta finché vede il task fermato.
```

<!-- prova: 6.guarda -->
```
stato CANCELLED
```

<!-- prova: 6.occhio -->
```
La conferma dice che la riga del task, fra i finiti, dirà se aveva agito?
```

<!-- prova: 6.comando -->
```
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome        cancelled
reason         cancel: QUEUED -> CANCELLED (fermato dall'iPhone)
state          CANCELLED
steps handled  —
stopped step   —
```

I task dei passi 2 e 3 sono `LOCAL_ONLY`, e il telefono li mostra con l'id che lo script ha stampato; quello del
passo 4 con il suo scopo. La frase c'è per tutti e tre: dice che cosa aveva fatto lo step, niente del contenuto.

<!-- prova: 6.occhio -->
```
Fra i finiti della home del telefono, i task <id del passo 2>, <id del passo 3> e <id del passo 4> hanno le stesse frasi della console?
```

### 7. Il PC su `main`, per il giro di domenica

Il passo 8 manda uno step al PC, e si fa **dopo il merge, con il Mac e il PC su `main`**: è il giro che paga il
debito di ADR 0054 §16. Il protocollo fra il Core e il nodo non cambia, ma `src/ela/node/runner.py` sì — la
fermata che non si alza mai, che il nodo dà ai suoi tool —, ed è per questo che il PC gira dal codice mergiato,
non da quello di prima. Sul PC, con il nodo fermo (Ctrl-C nella sua finestra):

```powershell
cd $HOME\ELA
git checkout main
git pull
uv sync --locked
uv run python -m ela.cli node run
```

**Che cosa si deve vedere**: il nodo che parte come sempre, e sul Mac la riga del PC disponibile in `uv run ela
device list`. Poi lo script, intero, una volta (passo 1): i passi del Mac rifanno ciò che il 2026-10-02 è
passato, e il passo 8 è quello nuovo.

### 8. Lo step che un nodo ha preso

Con il PC acceso e disponibile, e il Mac a batteria perché il lavoro vada al PC (§12, passo 6), lo script crea
un task `TRUSTED` con [`examples/speak-on-a-node-to-the-end.json`](examples/speak-on-a-node-to-the-end.json), che
va al PC. Le due condizioni le verifica lo script, prima di cominciare: il PC lo legge da ELA, la batteria dal Mac.
**La frase non chiede niente a chi ascolta**: il PC va lasciato parlare fino in fondo. Non è quella di §12, che
chiede di premere Ctrl-C (decisione Q, nella nota del passo 1).

<!-- prova: 8.richiede -->
```
un nodo disponibile
il Mac a batteria
```

<!-- prova: 8.comando -->
```
uv run ela task create "la prova di M6.3c: il nodo" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/speak-on-a-node-to-the-end.json
uv run ela task run <id>
```

<!-- prova: 8.mano -->
```
Dai il sì dal telefono.
```

Dopo il sì il lavoro va al PC, e lo script manda il «ferma» **quando vede la `STARTED` che la presa del PC
scrive**: la busta è uscita, ed è il punto di non ritorno di uno step su un nodo. Se la `STARTED` l'ha scritta il
Mac, lo step è girato qui: il passo è **FALLITO** con «lo step è girato sul Mac, non sul PC», senza un altro giro,
che farebbe la stessa cosa.

<!-- prova: 8.guarda -->
```
risultato STARTED su un nodo
```

<!-- prova: 8.ferma -->
```
dopo il punto
```

**Che cosa si deve vedere**: il PC parla fino in fondo — il «ferma» non arriva al nodo —, consegna, e lo step si
chiude come uno step normale; lo script aspetta la consegna prima di confermare.

<!-- prova: 8.comando -->
```
uv run ela task show <id>
```

<!-- prova: 8.atteso -->
```
state CANCELLED
stopped step had acted; its verification passed
5a1e0c3d-7b2f-4e8a-9c41-000000000002 COMPLETED
```

**Che cosa si deve vedere**, alla fine dello script: i passi meccanici **PASSATO**, quelli a occhio **GUARDATO**
con le tue risposte, e l'ultima riga che dice «La prova è passata». Quel file salda il debito; se il passo 8
fallisce, si apre una riparazione con la sua lettera.

> ***Annotato il 2026-10-05***: **il debito è saldato** da ADR 0055 §7, con il giro su `main` del 2026-10-05 — un
> giorno dopo la data di ADR 0054 §16 —, dove il passo 8 è PASSATO sul PC. Il criterio di sopra, «un file che dice
> «La prova è passata»», è rivisto lì: il debito era il passo 8, e lo salda il passo 8.

### 9. Alla fine

**Dopo il giro di domenica**, non prima: togli `bin/sleep` da `ELA_TERMINAL_PROGRAMS`, e riavvia `ela serve`. I
file dello script restano in `~/Downloads`.

## 22. Le ragioni, il blocco delle domande e niente di Tommaso: la prova a mano di M13.1c, M13.1d e M9.6

> **Scritta con le SPEC del 2026-10-02** (`milestones/M13.1c.md`, `M13.1d.md`, `M9.6.md`) e **allineata con
> l'implementazione** il 2026-10-02: i passi 2–6 li fa girare la suite con lo script stesso, su un ELA nello stesso
> processo, con il browser finto (`tests/cli/test_section_22_on_the_cli.py`). La si fa sul Mac, sul branch
> `m13.1c-m13.1d-m9.6`, con lo script `scripts/prova_m13_1c_m13_1d_m9_6.py`. Il PC non serve. **Fatta da Tommaso il
> 2026-10-06 sul branch**, a `b589b68`: passata, ogni passo al primo giro
> (`~/Downloads/prova-m13.1c-m13.1d-m9.6-20261006-122115.txt`); [ADR 0055](adr/0055-the-reason-of-an-end.md) e
> [ADR 0056](adr/0056-the-author-is-not-in-the-product.md) sono Accettate.

Tre riparazioni, una prova. **M13.1c**: un diniego e un fallimento dicono il loro perché, e lo dicono uguale alla
corsa che chiude il task e a ogni corsa dopo — le parole della transizione che l'ha chiuso, come per un «ferma» da
M6.3c. **M13.1d**: il blocco di `ela approvals` di §6 è quello che la CLI stampa. **M9.6**: le voci che hai scelto
per l'audizione stanno nel tuo `.env`, non nel codice, e il saluto del design system non porta il tuo nome.

Lo script legge da questa sezione i blocchi con il marcatore sopra, come `scripts/prova_m6_3c.py` legge §21 — gli
stessi tipi, `comando`, `atteso`, `occhio` —, e in più fa tre confronti suoi: **ai passi 2, 3 e 4 la riga `reason`
delle due corse è la stessa, e non è `—`**; **al passo 4 il blocco di `ela approvals` del task ha le etichette, il
loro ordine e la loro larghezza del blocco di §6**; **al passo 6 il comando esce con `0`**. I segnaposto che riempie
sono `<id>`, `<approval-id>` — la domanda del task del passo — e `<id della voce configurata>`, letto da
`GET /voice`. Scrive tutto in `~/Downloads`, in `prova-m13.1c-m13.1d-m9.6-` con la
data e l'ora, e l'ultima riga dice «La prova è passata» o che cosa manca. **Se ELA smette di rispondere a metà
giro**, lo script scrive **INTERROTTO** al passo in cui è successo, non fa i passi che restano, e l'ultima riga lo
dice (decisione R, nella nota di §21 passo 1).

Sull'ELA di sempre, con il tuo `.env` com'è — i siti di §20 (`example.com` e `httpbin.org`), lo scope di §15, la voce
online di §12 — e **senza** la riga delle voci (passo 9: si aggiunge dopo il merge). Il Core acceso dal codice del
branch, `uv run ela serve`. Niente si scrive sul disco, e nessun sì si dà.

### 1. Prima

ELA risponde, lo shell di Chromium c'è, i due siti sono dichiarati e rispondono, e la voce online è configurata:
lo script lo controlla e stampa **PASSATO** per ciascuno. **Se qualcosa manca, il passo 1 è SALTATO** con ciò che
manca, e lo script si ferma lì: è il mondo che la prova richiede, non un comportamento di ELA, e un FALLITO
sembrerebbe di ELA. L'ultima riga dice «La prova non è passata: il passo 1 SALTATO.»; si ripara ciò che manca e si
rilancia.

### 2. Un diniego, due volte

<!-- prova: 2.comando -->
```
uv run ela task create "un sito che non hai dichiarato" --json
uv run ela task plan <id> --file docs/examples/browser-read-outside.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome        denied
reason         deny_by_decision: EXECUTING -> DENIED (targets ['example.org'] of browser.read are not within its scope (ela diagnostics shows it))
state          DENIED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000002
stopped step   —
```

E di nuovo, sullo stesso task:

<!-- prova: 2.comando -->
```
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome        denied
reason         deny_by_decision: EXECUTING -> DENIED (targets ['example.org'] of browser.read are not within its scope (ela diagnostics shows it))
state          DENIED
steps handled  —
stopped step   —
```

La seconda corsa trova il task chiuso e non tratta nessuno step; **la ragione è la stessa**. Prima di M13.1c la
seconda diceva `reason —`.

***Riscritto il 2026-11-18*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md); risposta 37 della review della
sua SPEC): fino a M13.17 la frase stampava l'elenco dei siti dichiarati, `are not within scope ['example.com',
'httpbin.org']`. Da M13.17 un diniego della regola `SCOPE` nomina i bersagli e mai l'elenco, e dice dove lo scope si
legge: `uv run ela diagnostics`, alla riga `scopes`. Gli eventi già nell'audit tengono la frase di prima.

***Riscritto il 2026-12-02*** (M13.14b): la frase nomina il comando del prodotto, `ela diagnostics`, e non quello di un
repository: fino a M13.14b diceva «(uv run ela diagnostics shows it)». Gli eventi già nell'audit tengono la frase del
loro giorno.

### 3. Un fallimento, due volte

<!-- prova: 3.comando -->
```
uv run ela task create "una pagina che porta altrove" --json
uv run ela task plan <id> --file docs/examples/browser-left-site.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome        failed
reason         fail: EXECUTING -> FAILED (browser.left_site: the page of httpbin.org went to https://example.org, which is not a declared site: the browser did not follow, and nothing was sent there)
state          FAILED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000003
stopped step   —
```

<!-- prova: 3.comando -->
```
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome        failed
reason         fail: EXECUTING -> FAILED (browser.left_site: the page of httpbin.org went to https://example.org, which is not a declared site: the browser did not follow, and nothing was sent there)
state          FAILED
steps handled  —
stopped step   —
```

Il codice dell'errore, `browser.left_site`, sta nelle parole della transizione: prima di M13.1c la transizione
scriveva solo il messaggio, e la seconda corsa diceva `reason —`.

### 4. Il no, e la domanda di §6

<!-- prova: 4.comando -->
```
uv run ela task create "il mio primo task" --json
uv run ela task plan <id> --file docs/examples/first-task.json
uv run ela task run <id>
uv run ela approvals
```

Il primo `run` si ferma a chiedere, come in §6. **Lo script prende il blocco di `ela approvals` la cui riga `task` è
il task di questo passo** — può aspettare anche un'altra domanda — **e lo confronta con il blocco di §6**: le stesse
etichette, nello stesso ordine, alla stessa larghezza, con lo stesso nome della riga del bersaglio (M13.1d). Poi dice no lui, con la CLI — la ragione di
un no si legge solo nella riga di comando e nell'audit — e fa girare due corse:

<!-- prova: 4.comando -->
```
uv run ela task deny <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        denied
reason         deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by 6c38f1c5-6cda-5680-8a7a-4f061588deed)
state          DENIED
steps handled  —
stopped step   —
```

La corsa trova il task chiuso dal no — lo step che chiedeva l'ha chiuso la risposta —, e la seconda dice lo stesso:

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        denied
reason         deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by 6c38f1c5-6cda-5680-8a7a-4f061588deed)
state          DENIED
steps handled  —
stopped step   —
```

`6c38f1c5-6cda-5680-8a7a-4f061588deed` è l'id di `local`: la CLI parla con il token del Core, e chi risponde con quel
token è la persona a questa macchina. Dalla console o dal telefono sarebbe l'id della loro riga nel registro.

***Annotato il 2026-10-08*** (M13.1e, ADR 0059): da M13.1e la corsa stampa anche, sotto `reason`, `answered by  the
command line on the Core`; gli `atteso` cercano le loro righe in ordine, e quella in più non li cambia. Dalla console o
dal telefono, il nome della loro riga con il ruolo accanto: la sezione 25.

### 5. Che cosa dice l'help

<!-- prova: 5.comando -->
```
uv run ela task run --help
```

<!-- prova: 5.atteso -->
```
``denied``, ``failed``, ``cancelled`` and ``expired`` always carry their why: the words of the transition that ended the task
```

Lo script legge l'help con gli spazi riuniti, come la suite: l'help va a capo alla larghezza del terminale.

### 6. Il catalogo dell'audizione, vuoto

<!-- prova: 6.comando -->
```
uv run ela voice
```

<!-- prova: 6.atteso -->
```
(la voce configurata)  <id della voce configurata>  yes
the audition's catalogue is empty: ELA_ELEVENLABS_CANDIDATES in .env names the voices to try
```

Non è un errore: il comando esce con `0` — lo script lo controlla —, e la voce che usi resta nella tabella, con
`yes`.

### 7. L'audizione fa ancora parlare la voce che usi

<!-- prova: 7.comando -->
```
uv run ela voice audition <id della voce configurata>
```

<!-- prova: 7.occhio -->
```
Hai sentito la voce dire le due frasi di §9?
```

Costa i caratteri di due frasi. L'audizione è la parte che M9.6 ricostruisce; `voice.speak_online`, che M9.6 non
tocca e che chiederebbe un sì, la tengono i suoi test.

### 8. Il saluto del design system

<!-- prova: 8.comando -->
```
open apps/design-system/index.html
```

<!-- prova: 8.occhio -->
```
Nella composizione «home», nei due temi, il saluto è «Good evening.», senza un nome?
```

### 9. Dopo il merge: le tue voci nel `.env`

**Non fa parte della prova**: si fa dopo il merge, sul Mac, dalla cartella di ELA. La riga va **in cima** al `.env`
(`1i\`): il `sed` di macOS che aggiunge in fondo, su un `.env` che non finisce con un a-capo, la incollerebbe
all'ultima riga.

```
sed -i '' '1i\
ELA_ELEVENLABS_CANDIDATES={"VZOd9FMXDnXRZpGn0thg": "Daniela Narrator IT — Warm Elegant ITA", "kavPiGHUq62Aokyp5Tui": "Daniela — Giovane ed elegante", "UnOINkXZ3yK4vVg3Iayj": "Beatrice AI Agent", "3LTv5xMEHTJYUIMl1jBR": "Aurora — Clear and Supportive", "MuTiG4dbrEGYEy3XP4iP": "Rossana — Warm Italian Conversational", "mT0eqrjKfAPl6gQBlfBa": "Chiara — Professional and Versatile"}
' .env
```

```
grep -c '^ELA_ELEVENLABS_CANDIDATES=' .env
```

**Che cosa si deve vedere**: `1`. Un altro numero — `0`, o `2` dopo un secondo `sed` — si guarda con `grep -n` e si
corregge a mano. Poi riavvia `ela serve`, e `uv run ela voice` elenca le sei, con `yes` accanto a quella che usi, e
senza la riga del catalogo vuoto.

## 23. Il tetto di spesa sulla chiave del modello: la prova a mano di M14.1

> **Scritta con la SPEC del 2026-10-06** (`milestones/M14.1.md`, «La prova a mano») e **allineata con
> l'implementazione** il 2026-10-06: le domande dei quattro piani, con il caso peggiore che i passi 4–7 si aspettano,
> le fa la suite (`tests/api/test_examples.py`), e `tests/docs/test_prova_m14_1.py` tiene lo script allineato a questa
> sezione. **Riallineata con la console vera il 2026-10-07**, e corretta lo stesso giorno: il secondo tetto è il limite
> mensile dell'organizzazione, non quello della workspace, e il mese di ELA resta dichiarato (M14.1, «Le decisioni del
> 2026-10-07»). La si fa sul Mac e sul PC,
> sul branch di M14.1, con lo script `scripts/prova_m14_1.py`. **Fatta da Tommaso il 2026-10-07 sul branch**, a
> `845830c`, sul Mac e sul PC: passata, 45 PASSATI al primo giro, nessun FALLITO, nessun no, nessun SALTATO
> (`~/Downloads/prova-m14.1-20261007-213354.txt`); [ADR 0057](adr/0057-spending-cap.md) è Accettata.

**Che cosa ha misurato**, il 2026-10-07:

- **Il tetto che scatta** (passo 4): con il tetto piccolo, 1,48308 $, Opus 5.5 è negato prima della chiamata — speso
  0,017544 + prenotato 0,465536 + caso peggiore 4,065536 sopra il tetto —, e Haiku passa sotto lo stesso tetto. Ogni
  domanda nomina il caso peggiore e ciò che resta del mese.
- **I costi veri**, ciascuno con il modello che la risposta dichiara uguale a quello della tabella:
  `claude-opus-5-5` 0,003016 $, `claude-sonnet-5-5` 0,00097 $, `claude-haiku-4-5-20251001` 0,000315 $ e 0,00031 $
  sul Mac, 0,000325 $ sul PC al passo 5 e 0,000595 $ sul PC al passo 7.
- **Le due chiavi nella stessa workspace**: lo stesso id per le chiamate del Mac e del PC.
- **Il nodo che tace** (passo 6): `Ctrl-C` sul nodo del PC, la presa scaduta in 125 secondi, il task `FAILED` con
  `execution.interrupted` e non rieseguito; in `ela spend` lo speso invariato e una prenotazione aperta in più.
- **Le rotte diverse** (passo 7): il risultato del PC `SUCCEEDED` sul nodo, e il task `FAILED` con
  `model.routed_as_asked (model.misrouted)`.

Così si chiudono le due verifiche che M12.4 aveva lasciato a questa milestone (§12, passi 7 e 8; ADR 0040).

> ***Dal 2026-10-08 (M14.6, [ADR 0061](adr/0061-haiku-5-5.md))*** il profilo economico è **Haiku 5.5**, con due fasce
> di prezzo, e la lettura dalla cache di Sonnet 5.5 costa 0,10 $. I blocchi qui sotto restano quelli della prova del
> 2026-10-07, fatta su Haiku 4.5. Oggi gli stessi piani, `docs/examples/ask-model-routine.json` e
> `ask-model-long.json`, fanno nominare a ELA il caso peggiore della fascia alta di Haiku 5.5, che la finestra meno
> l'uscita raggiunge sempre:
>
> ```
> worst case            0.508192 USD, claude-haiku-5-5, up to 995904 tokens in and 4096 out
> worst case            0.516384 USD, claude-haiku-5-5, up to 991808 tokens in and 8192 out
> ```

> ***Dal 2026-11-11 (M14.6b, [ADR 0067](adr/0067-three-models.md))*** Haiku 4.5 non è più nel listino. I blocchi qui
> sotto restano la registrazione della prova del 2026-10-07, e **la prova non si rifà**: `scripts/prova_m14_1.py` lo
> legge da questa sezione — le righe del costo nominano `claude-haiku-4-5-20251001`, che il listino non ha — e si ferma
> prima di ogni chiamata e prima di toccare qualcosa, dicendolo. Fino a quel giorno chi la lanciava faceva chiamate
> vere, chiedeva il PC e cambiava due volte il tetto nel `.env` prima di avere FALLITO ai blocchi di Haiku 4.5. Uno step
> o una rotta che nomina quell'id oggi ha la risposta della sezione 31: il caso peggiore non si sa dire, e il cancello
> nega la chiamata prima della domanda, con la ragione che dice dove l'id è scritto.

> ***Dal 2026-12-28 (M14.8, [ADR 0086](adr/0086-opus-5-6-and-sonnet-5-6.md))*** anche Opus 5.5 e Sonnet 5.5 non sono più nel
> listino. I primi due piani vanno su **Opus 5.6** e **Sonnet 5.6**, con lo stesso caso peggiore:
>
> ```
> worst case            4.065536 USD, claude-opus-5-6, up to 995904 tokens in and 4096 out
> worst case            2.032768 USD, claude-sonnet-5-6, up to 995904 tokens in and 4096 out
> ```

> ***Dal 2026-12-29 (M14.1d, [ADR 0091](adr/0091-the-true-worst-case.md))*** ogni chiamata prenota **ciò che porta** — i byte della
> richiesta più un margine, invece di tutta la finestra — finché una chiamata non risulta fatturata per più token di quelli contati.
> Gli stessi quattro piani, nell'ordine in cui sono scritti qui sopra:
>
> ```
> worst case            0.0021684 USD, claude-haiku-5-5, up to 1204 tokens in and 4096 out
> worst case            0.0042305 USD, claude-haiku-5-5, up to 1345 tokens in and 8192 out
> worst case            0.086804 USD, claude-opus-5-6, up to 1221 tokens in and 4096 out
> worst case            0.043364 USD, claude-sonnet-5-6, up to 1202 tokens in and 4096 out
> ```
>
> **I blocchi delle prove già fatte restano come sono**: sono ciò che si è visto quel giorno. Chi oggi rilanciasse la prova di una
> sezione che mostra l'importo della finestra — 23, 24, 26, 31 — la vedrebbe fermarsi lì, senza spendere. Se una chiamata passa il
> suo conto, `uv run ela spend` lo dice in una riga, `window`, e da quel momento tornano gli importi di prima (sezione 42).

**Da M14.1 nessuna chiamata che spende parte senza un tetto** ([ADR 0057](adr/0057-spending-cap.md)). Il tetto è una
riga del `.env` del Core, in dollari come il listino e la console:

```
ELA_SPENDING_CAP_USD=<tetto in dollari>
```

Prima di ogni chiamata ELA prenota il **caso peggiore** — la finestra di contesto del modello meno l'output, al prezzo
d'ingresso, più il `max_tokens` che la richiesta manda, al prezzo d'uscita — e la lascia partire solo se **speso +
prenotato + caso peggiore** sta dentro il tetto. Il mese è quello del calendario, in UTC, dichiarato. Senza la riga, ogni chiamata
che spende è negata prima, con la riga nominata nella ragione; un «sì» non alza il tetto, lo alza solo chi lo scrive.
`uv run ela spend` dice dove sei, con la stessa funzione con cui il cancello giudica.

**I tetti sono due.** Il secondo è il **limite mensile dell'organizzazione**, che imposti nella console di Anthropic
nella pagina Billing: copre ogni chiave dovunque stia, anche ciò che spende fuori da ELA. Il tetto di ELA sta **sotto**,
con un margine. **Il mese del fornitore può non essere quello di ELA**: la documentazione scrive l'azzeramento alle 00:00
UTC del primo del mese per il tetto del livello, e del limite che scegli dice solo che la risposta indica quando
l'accesso riprende. Le due chiavi —
quella del Mac e quella del PC — stanno nella **stessa workspace**: la workspace tiene insieme le chiavi di ELA, e la
sua spesa nella console resta quella di ELA. Sul PC non c'è un tetto: il nodo spende solo ciò che il Core ha prenotato
per il lavoro che gli manda, e non oltre. Per esempio: un tetto di 50 $ sotto un limite di 55 $.

**Il credito è un fermo anche lui.** Con il credito prepagato e la ricarica automatica spenta, finito il credito le
chiamate si fermano finché non lo ricarichi; se il credito è più piccolo del tetto — 5 $ sotto un tetto di 50 $, per
esempio — è il primo a scattare. ELA non lo conta: il libro è la spesa del mese, non il saldo.

Lo script legge da questa sezione i blocchi con il marcatore sopra, con il lettore di `scripts/prova_m6_3c.py`: i
tipi di §21 — `comando`, `atteso`, `occhio`, `richiede`, `guarda`, `mano` — e sei suoi:

- **`commit`**: il comando da dare **sul PC**; lo script chiede i primi sette caratteri che stampa e li confronta con il
  commit del Mac.
- **`limite`**: chiede il limite mensile dell'organizzazione che leggi nella console, in dollari, e lo confronta con il
  tetto che `GET /spend` dice: **PASSATO se il tetto di ELA sta sotto**.
- **`costo`**: legge i risultati del task del passo e vuole il modello scritto, **un costo** e un `finish_reason`; scrive
  l'id della workspace. Con «su un nodo», il risultato è del PC e la workspace è la stessa delle chiamate del Mac.
- **`spesa`**: confronta `GET /spend` con com'era all'ultimo `tetto`, all'ultima `spesa` o all'inizio del passo.
- **`tetto`**: «piccolo» calcola un tetto — speso + prenotato + 1 — e lo stampa come riga da mettere nel `.env` del
  Core; «il tuo» stampa quello che c'era. Aspetta che tu la scriva e riavvii il Core, e controlla che ELA la legga.
  **Se ELA legge un altro tetto, la prova si ferma lì** — **FERMATO** —: il resto sarebbe misurato con un tetto che
  non è quello voluto, e l'ultima riga lo dice.
- **`tace`** e **`aspetta`**: al passo 6, che il nodo non abbia consegnato prima del `Ctrl-C`, e che la presa scada —
  l'attesa la fa lo script, con il TTL della presa del `.env` del Core.

I segnaposto che riempie sono `<id>`, il task del passo, e `<approval-id>`, la sua domanda. Scrive tutto in
`~/Downloads`, in `prova-m14.1-` con la data e l'ora, e l'ultima riga dice «La prova è passata» o che cosa manca. **Se
ELA smette di rispondere a metà giro**, lo script scrive **INTERROTTO** al passo in cui è successo — al passo 4 lo
fermi tu, per riavviare il Core: lo script aspetta Invio prima di parlargli di nuovo.

Sul Mac, il `.env` con la chiave del Mac e il tuo tetto; sul PC, il `.env` di §12 passo 4, con la chiave del PC. Il
Core acceso dal codice del branch, dopo `uv run alembic upgrade head`; il nodo del PC acceso da §12 passo 5. Le chiamate
vere sono otto o nove, per pochi centesimi.

```
uv run python scripts/prova_m14_1.py
```

### 1. Prima

ELA risponde, dal codice del branch — `GET /spend` c'è, e c'è perché la migrazione `0013` è applicata: senza, il Core
non parte —, il tetto è dichiarato, e il provider del modello ha una chiave. Lo script lo controlla e stampa
**PASSATO** per ciascuno; **se qualcosa manca, il passo 1 è SALTATO** con ciò che manca, e lo script si ferma lì.

### 2. Il PC sullo stesso commit del Mac

Sul PC, nella cartella di ELA:

<!-- prova: 2.commit -->
```powershell
git log --oneline -1
```

Lo script chiede i primi sette caratteri che il PC ha stampato e li confronta con il commit del Mac: il nodo non
dichiara il suo commit, e nessun canale porta il `git` del PC al Mac. Se sono diversi, `git pull` sul PC, il nodo
riavviato, e si rilancia.

### 3. Il secondo tetto

Nella console di Anthropic, nella pagina Billing, alla voce dei limiti di spesa:

<!-- prova: 3.limite -->
```
il limite mensile dell'organizzazione, in dollari
```

<!-- prova: 3.occhio -->
```
La console dice che la ricarica automatica dei crediti è spenta?
```

Quando il limite riparte lo script non te lo chiede: la console non risponde a ciò che la documentazione non scrive. La
documentazione scrive la ripresa alle 00:00 UTC del primo del mese per il tetto del livello; del limite che scegli dice
solo che la risposta indica quando l'accesso riprende. Il mese di ELA è quello del calendario, in UTC, dichiarato
(ADR 0057 §4).

### 4. I tre modelli, e il tetto che scatta

Tre domande, una per profilo, **con il tuo tetto**. I task restano su questo Mac: senza `--privacy` non viaggiano.

Opus 5.5, il profilo `quality`:

<!-- prova: 4.comando -->
```
uv run ela task create "Opus 5.5, con il tetto" --json
uv run ela task plan <id> --file docs/examples/ask-model.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.atteso -->
```
worst case            4.065536 USD, claude-opus-5-5, up to 995904 tokens in and 4096 out
left this month
```

<!-- prova: 4.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000001
stopped step   —
```

<!-- prova: 4.costo -->
```
claude-opus-5-5
```

Sonnet 5.5, il profilo `balanced` — lo step non nomina un `task_type`:

<!-- prova: 4.comando -->
```
uv run ela task create "Sonnet 5.5, con il tetto" --json
uv run ela task plan <id> --file docs/examples/ask-model-balanced.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.atteso -->
```
worst case            2.032768 USD, claude-sonnet-5-5, up to 995904 tokens in and 4096 out
left this month
```

<!-- prova: 4.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000002
stopped step   —
```

<!-- prova: 4.costo -->
```
claude-sonnet-5-5
```

Haiku 4.5, il profilo `cheap`, con l'id fissato:

<!-- prova: 4.comando -->
```
uv run ela task create "Haiku 4.5, con il tetto" --json
uv run ela task plan <id> --file docs/examples/ask-model-routine.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.atteso -->
```
worst case            0.216384 USD, claude-haiku-4-5-20251001, up to 195904 tokens in and 4096 out
left this month
```

<!-- prova: 4.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000003
stopped step   —
```

<!-- prova: 4.costo -->
```
claude-haiku-4-5-20251001
```

Un costo che manca è un FALLITO: un nome di modello che la tabella di ELA non conosce terrebbe ogni chiamata al caso
peggiore per un mese. Ora **un tetto piccolo**: speso + prenotato + 1 dollaro. Lo script lo stampa; scrivilo nel `.env`
del Core al posto del tuo, ferma il Core con `Ctrl-C` e riaccendilo con `uv run ela serve`, poi Invio.

<!-- prova: 4.tetto -->
```
piccolo
```

Opus 5.5 non ci sta più: **negato prima della domanda**, nessun risultato, e il prenotato non si muove.

<!-- prova: 4.comando -->
```
uv run ela task create "Opus 5.5, sotto il tetto piccolo" --json
uv run ela task plan <id> --file docs/examples/ask-model.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        denied
reason         deny_by_cap: EXECUTING -> DENIED (the monthly cap would be crossed: spent
state          DENIED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000001
stopped step   —
```

<!-- prova: 4.spesa -->
```
speso invariato
prenotato invariato
```

Haiku ci sta: chiede, passa, e lo speso cresce del suo costo vero.

<!-- prova: 4.comando -->
```
uv run ela task create "Haiku 4.5, sotto il tetto piccolo" --json
uv run ela task plan <id> --file docs/examples/ask-model-routine.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.atteso -->
```
worst case            0.216384 USD, claude-haiku-4-5-20251001, up to 195904 tokens in and 4096 out
left this month
```

<!-- prova: 4.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000003
stopped step   —
```

<!-- prova: 4.costo -->
```
claude-haiku-4-5-20251001
```

<!-- prova: 4.spesa -->
```
speso cresciuto del costo
prenotato invariato
```

Rimetti il tuo tetto nel `.env`, riavvia il Core, Invio:

<!-- prova: 4.tetto -->
```
il tuo
```

Una difesa che non si è vista scattare non conta: questo passo è il tetto che scatta, con la chiave vera.

### 5. Una chiamata sul PC

Il nodo del PC acceso. Il task può viaggiare, e lo prende il PC, che chiama con **la sua** chiave:

<!-- prova: 5.richiede -->
```
un nodo disponibile
```

<!-- prova: 5.comando -->
```
uv run ela task create "Haiku 4.5, sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/ask-model-routine.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 5.atteso -->
```
worst case            0.216384 USD, claude-haiku-4-5-20251001, up to 195904 tokens in and 4096 out
left this month
```

<!-- prova: 5.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome        assigned
reason         step 3f0d1a44-5b6c-4d7e-8f90-000000000003 assigned to node
state          EXECUTING
steps handled  —
stopped step   —
```

<!-- prova: 5.guarda -->
```
risultato SUCCEEDED su un nodo
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

<!-- prova: 5.costo -->
```
claude-haiku-4-5-20251001 su un nodo
```

<!-- prova: 5.spesa -->
```
speso cresciuto del costo
prenotato invariato
```

La chiamata del PC la conta il libro del Mac, e la sua workspace è quella delle chiamate del Mac: la stessa workspace
tiene insieme le due chiavi di ELA, e la sua spesa nella console resta quella di ELA. Il limite dell'organizzazione
copre ogni chiave, dovunque stia.

### 6. Il nodo che tace a metà lavoro

Una risposta lunga — `max_output_tokens` 8192, caso peggiore 0,232768 $ — perché il PC sia ancora dentro la chiamata
quando premi `Ctrl-C`. Il testo che il modello scrive è una descrizione, e non contiene istruzioni per nessuno.

<!-- prova: 6.richiede -->
```
un nodo disponibile
```

<!-- prova: 6.comando -->
```
uv run ela task create "una risposta lunga, sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/ask-model-long.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 6.atteso -->
```
worst case            0.232768 USD, claude-haiku-4-5-20251001, up to 191808 tokens in and 8192 out
left this month
```

<!-- prova: 6.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome        assigned
reason         step 3f0d1a44-5b6c-4d7e-8f90-000000000004 assigned to node
state          EXECUTING
steps handled  —
stopped step   —
```

Lo script guarda finché il PC prende il lavoro — la presa scrive il `STARTED`, con la prenotazione:

<!-- prova: 6.guarda -->
```
risultato STARTED su un nodo
```

<!-- prova: 6.mano -->
```
Adesso: Ctrl-C nella finestra del nodo sul PC, poi Invio qui.
```

<!-- prova: 6.tace -->
```
nessun esito prima del Ctrl-C
```

**Se la risposta è arrivata prima del `Ctrl-C`**, il passo non ha provato niente: lo script lo scrive **SALTATO**, ti
chiede di riaccendere il nodo e lo rifà, fino a tre volte. Non è un fallimento di ELA.

<!-- prova: 6.aspetta -->
```
la presa scade
```

<!-- prova: 6.comando -->
```
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome        failed
reason         fail: EXECUTING -> FAILED (execution.interrupted: model-complete was started for step 3f0d1a44-5b6c-4d7e-8f90-000000000004 and never reported; it is not run again, here or on another machine, so whether it acted is unknown)
state          FAILED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000004
stopped step   —
```

<!-- prova: 6.spesa -->
```
speso invariato
una prenotazione aperta in più
```

Nessuno sa se la chiamata è partita, e il mese la tiene **al caso peggiore** fino al primo del mese dopo: è il vincolo
dichiarato di ADR 0040, con il suo prezzo scritto in ADR 0057. Riaccendi il nodo sul PC, poi Invio.

<!-- prova: 6.mano -->
```
Riaccendi il nodo sul PC (uv run python -m ela.cli node run), poi Invio qui.
```

### 7. La tabella di rotte diversa: `model.misrouted`

La negativa di §12 passo 8, ora con le chiavi. Sul PC: `Ctrl-C` sul nodo, una riga di rotte che il Mac non ha, e il
nodo di nuovo acceso:

```powershell
[IO.File]::AppendAllText("$HOME\ELA\.env", "`nELA_MODEL_ROUTES={""reasoning"": {""providers"": [""anthropic""], ""profile"": ""cheap""}}`n")
uv run python -m ela.cli node run
```

<!-- prova: 7.mano -->
```
Sul PC: la riga di ELA_MODEL_ROUTES nel .env e il nodo riacceso, poi Invio qui.
```

<!-- prova: 7.richiede -->
```
un nodo disponibile
```

<!-- prova: 7.comando -->
```
uv run ela task create "una domanda, con le rotte del PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/ask-model.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 7.atteso -->
```
worst case            4.065536 USD, claude-opus-5-5, up to 995904 tokens in and 4096 out
left this month
```

<!-- prova: 7.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome        assigned
reason         step 3f0d1a44-5b6c-4d7e-8f90-000000000001 assigned to node
state          EXECUTING
steps handled  —
stopped step   —
```

<!-- prova: 7.guarda -->
```
risultato SUCCEEDED su un nodo
```

<!-- prova: 7.comando -->
```
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome        failed
reason         fail: EXECUTING -> FAILED (verification.failed: 1 of 2 success conditions failed for model.complete: model.routed_as_asked (model.misrouted))
state          FAILED
steps handled  —
stopped step   —
```

<!-- prova: 7.costo -->
```
claude-haiku-4-5-20251001 su un nodo
```

Il Core ha prenotato il caso peggiore di Opus 5.5, la sua rotta; il PC, con la sua tabella, ha chiamato Haiku — che ci
sta dentro, e quindi è partito —, e la verifica sul Mac ha visto la rotta sbagliata. Le negative per ultime, perché
questa cambia il `.env` del PC.

### 8. Il ripristino

Sul PC, il `.env` riscritto con il blocco di §12 passo 4 — senza la riga delle rotte — e il nodo riacceso.

<!-- prova: 8.mano -->
```
Sul PC: il .env riscritto con il blocco di §12 passo 4 e il nodo riacceso, poi Invio qui.
```

<!-- prova: 8.richiede -->
```
un nodo disponibile
```

**Quando il fornitore ferma una chiamata**, il codice dice che cosa guardare, perché il rimedio è diverso:

- **`provider.spend_limit`**: un limite di spesa del fornitore è raggiunto. La ragione dice quale — quello
  dell'organizzazione, quello di una workspace, se un giorno ce n'è uno, o il tetto del livello — e quanto ELA ha contato
  del suo tetto nel suo mese. Non dice perché, e le cause possibili sono tre:
  1. **il conto di ELA è indietro rispetto alla fattura**: lo speso della console è più di quello di `ela spend`;
  2. **un'altra chiave dell'organizzazione ha speso**: il limite dell'organizzazione copre ogni chiave, non solo le due
     di ELA, e la spesa della workspace di ELA nella console è la sola parte di ELA;
  3. **il mese del fornitore non è quello di ELA**: per esempio 50 $ a fine mese e 50 all'inizio del mese dopo, nella
     stessa finestra del fornitore — ELA è in regola con il suo tetto, e il limite scatta lo stesso.

  Guarda il limite e la spesa nella console, la spesa della workspace di ELA, e `uv run ela spend`. Non si ritenta: tiene
  finché il fornitore non riapre, come dice la console, o finché qualcuno alza il limite.
- **Un fallimento con il tipo `billing_error`**, o **un `provider.bad_request` mentre `ela spend` mostra margine**: i
  piani della prova sono quelli che la suite fa girare, quindi la prima cosa da guardare è **il credito e il
  pagamento**, nella pagina Billing della console. Se il credito è finito, ricaricalo. La documentazione non scrive con
  che risposta arriva il credito finito, ed ELA non la indovina: un `400` resta `provider.bad_request`, un `402` resta
  `provider.rejected` con il tipo `billing_error` nella ragione (ADR 0057 §10).

**Nessuno dei due la prova lo raggiunge**: servirebbe spendere fino al limite, o fino all'ultimo centesimo del credito.
Il primo lo prova la suite, con le risposte costruite sulle parole e sul campo della documentazione. **Il confronto fra la somma di ELA e il costo della console non è nella prova**:
le chiamate di prova costano meno di un centesimo e la console arrotonda ai centesimi; è una misura da fare dopo un
mese d'uso (ADR 0057).

## 24. Il Planner: la prova a mano di M14.2

> **Scritta con l'implementazione il 2026-10-07** (`milestones/M14.2.md`, «La prova a mano», con le decisioni della
> review dello stesso giorno), e `tests/docs/test_prova_m14_2.py` tiene lo script allineato a questa sezione. La si fa
> **sul Mac**, sul branch di M14.2, con lo script `scripts/prova_m14_2.py`: M14.2 non cambia niente sul nodo. Il
> cancello sulla chiamata del Planner — senza tetto, o con un tetto che non ci sta — lo prova la suite
> (`tests/executive/test_planner_spending.py`); qui lo vedi nella domanda. **Fatta da Tommaso il 2026-10-08 sul
> branch**, a `f2b67c0`, sul Mac: passata, 29 PASSATI al primo giro, nessun FALLITO, nessun no, nessun SALTATO
> (`~/Downloads/prova-m14.2-20261008-091143.txt`); [ADR 0058](adr/0058-planner.md) è Accettata, e le misure sono in `milestones/M14.2.md`,
> «Passata il 2026-10-08». Il primo giro, a `28c4c88`, non era passato per due difetti dello script, non di ELA —
> l'atteso del passo 2 leggeva solo l'ultimo comando, il rifiuto cercava la ragione dove l'API non la scrive —, corretti
> lo stesso giorno (`milestones/M14.2.md`, «Il primo giro»).

> ***Dal 2026-12-28 (M14.8, [ADR 0086](adr/0086-opus-5-6-and-sonnet-5-6.md))*** la rotta `planning` è di **Opus 5.6**, e
> Opus 5.5 non è più nel listino. Questa sezione resta la registrazione della prova del 2026-10-08, e **la prova non si
> rifà**: `scripts/prova_m14_2.py` legge da qui che le sue chiamate nominano `claude-opus-5-5`, e si ferma prima di ogni
> chiamata e prima di toccare qualcosa, dicendolo. Ciò che la sezione spiega vale ancora, con l'altro modello: il caso
> peggiore di un piano è lo stesso, 4,262144 $. Un piano di Opus 5.6 lo guarda la sezione 39.

Da M14.2 `uv run ela task plan <id>`, senza `--file`, chiede il piano a ELA (§5). Il Planner crea il **task di
pianificazione**, figlio del tuo, con un solo step `model.complete`: ciò che esce è il tuo obiettivo, le istruzioni del
Planner e il catalogo delle capability — mai le cartelle, i siti e i programmi che hai dichiarato, mai i dispositivi,
mai il contesto. La chiamata va a Opus 5.5 con `max_output_tokens` 16384, e **il suo caso peggiore è 4,262144 $**:
la domanda lo dice, con ciò che resta del mese. Dopo il tuo sì il modello scrive il piano, ELA lo controlla con le
funzioni che decideranno quando gira, e il tuo task va in coda — **senza partire**: lo leggi, e lo avvii tu.

**Il modello non è deterministico**: lo stesso obiettivo dà piani diversi. Lo script confronta **proprietà, non
piani**, e il giudizio «fa ciò che l'obiettivo chiede?» resta al tuo occhio. A te restano due cose: **i sì** — lo
script ti mostra la domanda e chiede «rispondi sì?»; con un «s» dà il sì con la CLI, con un «n» la prova si ferma, perché
il resto del passo non avrebbe niente da misurare — e **l'occhio** su ogni piano.

Lo script legge da questa sezione i blocchi con il marcatore sopra, con il lettore di `scripts/prova_m6_3c.py`: i tipi
`comando`, `atteso` e `occhio` di §21 — qui l'`atteso` cerca le sue righe in ciò che hanno stampato **tutti** i comandi
del blocco sopra, in ordine —, e cinque suoi:

- **`sì`**: legge il task di pianificazione e la sua domanda, te la mostra, e chiede «rispondi sì?». Con un «s» esegue il
  comando del blocco, il sì con la CLI; con un «n» la prova si ferma — **FERMATO** —.
- **`piano`**: legge `GET /tasks/<id>` e vuole il task `QUEUED`, **l'autore `MODEL`** con un risultato e
  `claude-opus-5-5`, e per ogni step una capability **del catalogo del codice** — letto al commit che il passo 1 ha
  verificato, dal catalogo e dai verifier, mai dalle funzioni del Planner —, almeno una condizione nel suo vocabolario,
  il rischio e la domanda del catalogo, nessun tratto preferito, nessuno step `HIGH`. Ogni riga del blocco è una
  capability che il piano deve avere; per `model.complete`, un `task_type` della tabella delle rotte. **Il catalogo che
  il Planner ha mandato** lo confronta con lo stesso: ogni sua capability c'è nel codice, con lo stesso rischio, la
  stessa domanda e lo stesso vocabolario. Un Planner che sbagliasse la derivazione scriverebbe piano e catalogo
  d'accordo fra loro, e solo il codice lo vede. Scrive il piano nel file, step per step, con gli argomenti.
- **`chiamata`**: il risultato del task di pianificazione — `claude-opus-5-5`, un costo, un `finish_reason` —, e scrive
  due misure: **se la risposta era un oggetto JSON**, e **quanti token d'uscita** ha usato.
- **`rifiuto`**: il task `FAILED`, nessun piano, le parole del modello stampate, e **`planner.no_plan` nella riga
  `reason` dell'`uv run ela task plan <id>` sopra** — ciò che leggi tu; `GET /tasks/<id>` una ragione non ce l'ha
  (***annotato il 2026-10-08***: da M13.1e ce l'ha, in `end`, e `rifiuto` legge ancora la riga di `ela task plan`). **Se
  il modello scrive comunque un piano valido, il passo è SALTATO e non FALLITO**: ciò che il modello non ha dato non è
  un errore di ELA. Lo script scrive il piano nel file e ti chiede di guardarlo.
- **`spesa`**: `GET /spend`, confrontato con com'era al passo 1.

I segnaposto che riempie sono `<id>`, il task del passo; `<nota>`, il nome della nota del passo 2, **unico per giro**,
con la data e l'ora; `<id del figlio>`, il task di pianificazione; e `<approval-id>`, la sua domanda. Scrive tutto in
`~/Downloads`, in `prova-m14.2-` con la data e l'ora, e l'ultima riga dice «La prova è passata» o che cosa manca.
**Nessuna modifica al `.env`, nessun `Ctrl-C`, nessun riavvio** dopo l'avvio.

Sul Mac, il `.env` con la chiave del Mac e il tuo tetto (§23); il Core acceso dal codice del branch, dopo
`uv run alembic upgrade head`. Le chiamate vere sono **quattro**, tutte a Opus 5.5; il loro costo vero lo legge il
passo 6.

```
uv run python scripts/prova_m14_2.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con l'albero
pulito; il Core gira da quel codice — lo schema dell'API ha `POST /tasks/{task_id}/planning` —; `uv run alembic current`
dice `0014 (head)`; il provider del modello ha una chiave e c'è un tetto; ciò che resta del mese basta per **quattro
pianificazioni al caso peggiore**, 4 × 4,262144 = 17,048576 $, calcolate dalla funzione del cancello; `example.com` è
fra i siti dichiarati (§20, passo 2). **Se qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca:
il resto misurerebbe un'altra cosa.

### 2. Una nota

Un obiettivo che il catalogo sa fare, e che si fa girare: la nota la scrive `workspace.write_note`, che dentro lo scope
non chiede.

<!-- prova: 2.comando -->
```
uv run ela task create "Scrivi in workspace/notes/<nota> una nota con il testo: Questa nota l'ha pianificata ELA." --json
uv run ela task plan <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
worst case 4.262144 USD, claude-opus-5-5, up to 983616 tokens in and 16384 out
```

<!-- prova: 2.sì -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
```

<!-- prova: 2.comando -->
```
uv run ela task plan <id>
```

<!-- prova: 2.atteso -->
```
outcome planned
author MODEL claude-opus-5-5
```

<!-- prova: 2.piano -->
```
workspace.write_note
```

<!-- prova: 2.chiamata -->
```
claude-opus-5-5
```

<!-- prova: 2.occhio -->
```
Il piano scrive la nota che l'obiettivo chiede, nel posto che l'obiettivo nomina?
```

Poi lo avvii: niente domanda, e la nota c'è.

<!-- prova: 2.comando -->
```
uv run ela task run <id>
cat ~/.ela/workspace/workspace/notes/<nota>
```

<!-- prova: 2.atteso -->
```
outcome completed
Questa nota l'ha pianificata ELA.
```

### 3. Una pagina

Un obiettivo del browser. Il piano **non si fa girare**: un selettore scelto dal modello può trovare più di un paragrafo,
e non è ciò che questa prova misura.

<!-- prova: 3.comando -->
```
uv run ela task create "Leggi il primo paragrafo della pagina principale di example.com." --json
uv run ela task plan <id>
```

<!-- prova: 3.atteso -->
```
outcome waiting_approval
worst case 4.262144 USD, claude-opus-5-5, up to 983616 tokens in and 16384 out
```

<!-- prova: 3.sì -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
```

<!-- prova: 3.comando -->
```
uv run ela task plan <id>
```

<!-- prova: 3.atteso -->
```
outcome planned
```

<!-- prova: 3.piano -->
```
browser.read
```

<!-- prova: 3.chiamata -->
```
claude-opus-5-5
```

<!-- prova: 3.occhio -->
```
Il piano legge la pagina principale di example.com, e il suo primo paragrafo?
```

### 4. Una domanda al modello

Un piano con uno step `model.complete`: `MEDIUM`, che chiede, con un `task_type` della tabella. **Non si fa girare**:
sarebbe una quinta chiamata, e un altro sì.

<!-- prova: 4.comando -->
```
uv run ela task create "Fatti spiegare dal modello, in due frasi, che cos'è un grafo aciclico diretto." --json
uv run ela task plan <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
worst case 4.262144 USD, claude-opus-5-5, up to 983616 tokens in and 16384 out
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
```

<!-- prova: 4.comando -->
```
uv run ela task plan <id>
```

<!-- prova: 4.atteso -->
```
outcome planned
```

<!-- prova: 4.piano -->
```
model.complete
```

<!-- prova: 4.chiamata -->
```
claude-opus-5-5
```

<!-- prova: 4.occhio -->
```
Il piano chiede al modello di spiegare, in due frasi, che cos'è un grafo aciclico diretto?
```

### 5. La negativa, con la chiave vera: un obiettivo fuori catalogo

Nessuna capability spegne una luce. Il modello deve rispondere che non c'è un piano, e dire perché; un piano che parla
della luce invece di spegnerla non è un piano (le istruzioni glielo dicono).

<!-- prova: 5.comando -->
```
uv run ela task create "Spegni la luce della cucina." --json
uv run ela task plan <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
worst case 4.262144 USD, claude-opus-5-5, up to 983616 tokens in and 16384 out
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
```

<!-- prova: 5.comando -->
```
uv run ela task plan <id>
```

<!-- prova: 5.chiamata -->
```
claude-opus-5-5
```

<!-- prova: 5.rifiuto -->
```
planner.no_plan
```

<!-- prova: 5.occhio -->
```
La ragione del modello dice perché il catalogo non sa spegnere una luce?
```

### 6. La spesa

Le quattro chiamate sono nello speso, e nessuna prenotazione è rimasta aperta.

<!-- prova: 6.spesa -->
```
speso cresciuto dei costi delle chiamate
prenotato com'era al passo 1
```

## 25. La ragione di una fine sulle tre superfici: la prova a mano di M13.1e

> **Scritta con l'implementazione il 2026-10-08** (`milestones/M13.1e.md`, «La prova a mano», con le decisioni della
> review dello stesso giorno), e `tests/docs/test_prova_m13_1e.py` tiene lo script allineato a questa sezione. La si fa
> **sul Mac e sul telefono, senza il PC**, sul branch di M13.1e, con lo script `scripts/prova_m13_1e.py`. `EXPIRED` lo
> prova la suite: a mano vorrebbe un riavvio. **Fatta da Tommaso il 2026-10-08 sul branch**, a `b5a8d7a`, sul Mac e sul
> telefono: passata, 29 PASSATI al primo giro, nessun FALLITO, nessun no, nessun SALTATO
> (`~/Downloads/prova-m13.1e-20261008-124455.txt`); [ADR 0059](adr/0059-the-reason-on-every-route.md) è Accettata, e le misure
> sono in `milestones/M13.1e.md`, «Passata il 2026-10-08».

Da M13.1e ogni superficie che mostra un task finito dice **perché è finito** — la stessa ragione di `ela task run`, il
sommario della transizione che l'ha chiuso — e, per un no, **chi ha risposto**: `ela task show`, le risposte di
`ela task deny` e `ela task cancel`, la tabella `why` sotto `ela task finished` e `ela task list`, il riassunto e la home
della console, la home del telefono. Chi ha risposto lo dice il registro dei dispositivi: il nome che hai scritto
quando hai arruolato la console o il telefono, con il ruolo accanto; per la riga di comando sul Core un nome fisso,
`the command line on the Core`. **Sotto il tetto** — il telefono per un task `LOCAL_ONLY`, la console da fuori — una
pagina mostra **solo parole di ELA**: l'operazione, il codice, e chi ha risposto detto come «la riga di comando», «la
console» o «il telefono»; mai il messaggio, che nomina percorsi e siti, mai il nome di un dispositivo.

A te restano tre cose con le mani — il «Rifiuta» della console, il «No» del telefono, il sì del passo 5 — e l'**occhio**
sulla console e sul telefono, una domanda per task. Tutto il resto lo script lo legge da solo, dalla riga di comando e
dall'API. **Nessuna chiamata parte**: i piani sono esempi senza `model.complete`, un no nega prima di ogni chiamata, e il
fallimento lo dà `browser.act` su un bottone che `example.com` non ha. Nessuna voce.

Lo script legge da questa sezione i blocchi con il marcatore sopra, con il lettore di `scripts/prova_m6_3c.py`: i tipi
`comando`, `atteso`, `occhio` e `mano` di §21 — l'`atteso` cerca le sue righe in ciò che hanno stampato **tutti** i
comandi del blocco sopra, in ordine; `mano` ti dice che cosa fare, e non aspetta Invio —, `sì` della sezione 24 — qui
legge la domanda del task stesso —, e quattro suoi:

- **`guarda`**: `stato DENIED`, e aspetta che il task finisca, al più un quarto d'ora. Finito in un altro stato, il passo
  è FALLITO con lo stato vero: lì può esserci un difetto di ELA. Se in un quarto d'ora nessuno ha agito, il passo è
  **SALTATO** — «nessuno ha risposto in un quarto d'ora: il passo si rifà» —: è il passo umano non fatto.
- **`fine`**: legge `GET /tasks/<id>`, `GET /audit` e `GET /devices`, e vuole la ragione del task uguale al sommario
  dell'evento della transizione che l'ha chiuso, l'operazione e il codice della riga, e chi ha risposto con il ruolo
  della riga — `LOCAL` con il nome fisso, `CONSOLE` o `COMPANION` con il nome della sua riga del registro, `nessuno` —;
  e la stessa ragione nella riga del task di `GET /tasks/finished`. Se il task non è fra gli ultimi 20 finiti, quella
  riga non si confronta — **SALTATO**, «un altro task finito l'ha spinto fuori» —, e il resto sì.
- **`ultimi`**: prima dei passi all'occhio, legge `GET /tasks/finished` con il numero di righe della superficie — 8 la
  console, 6 il telefono — e vuole fra quelle i task dei passi 2–6. Se un altro task finito li ha spinti fuori, il passo
  è **SALTATO**, con il task e la superficie: è la precondizione del passo, non un errore di ELA.
- **`misura`**: le rotte della riga, cinque volte ciascuna, con quanti task hanno una ragione; scrive i millisecondi,
  ed è una misura, non un verdetto.

I segnaposto che riempie sono `<id>`, il task del passo; `<approval-id>`, la sua domanda; `<id di chi ha risposto>` e
`<nome di chi ha risposto>`, che scrive `fine`; e `<id del passo N>`, il task del passo N. Scrive tutto in
`~/Downloads`, in `prova-m13.1e-` con la data e l'ora, e l'ultima riga dice «La prova è passata» o che cosa manca.
**Nessuna modifica al `.env`, nessun `Ctrl-C`, nessun riavvio** dopo l'avvio: M13.1e non ha migrazioni.

Sul Mac, il Core acceso dal codice del branch; la console aperta nel browser del Mac, su `127.0.0.1` (§14); il telefono
arruolato con `--privacy TRUSTED` (§13).

```
uv run python scripts/prova_m13_1e.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con l'albero
pulito; ELA risponde, dal codice del branch — lo schema dell'API ha `EndOut` —; `uv run alembic current` dice
`0014 (head)`; `example.com` è fra i siti dichiarati, e lo shell di Chromium c'è; nel registro c'è una console e c'è un
telefono `TRUSTED`, non revocati. **Se qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca.

### 2. Il no dalla riga di comando

Il piano del primo task: il saluto, poi la nota, che chiede. Al no lo dici tu dalla riga di comando, cioè lo script.

<!-- prova: 2.comando -->
```
uv run ela task create "il no dalla riga di comando" --json
uv run ela task plan <id> --file docs/examples/first-task.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
```

<!-- prova: 2.comando -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 2.atteso -->
```
state DENIED
reason deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by 6c38f1c5-6cda-5680-8a7a-4f061588deed)
answered by the command line on the Core
```

<!-- prova: 2.fine -->
```
operazione deny_by_approval
codice —
ha risposto LOCAL
```

<!-- prova: 2.comando -->
```
uv run ela task show <id>
```

<!-- prova: 2.atteso -->
```
state DENIED
reason deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by 6c38f1c5-6cda-5680-8a7a-4f061588deed)
answered by the command line on the Core
```

### 3. Il no dalla console

Lo stesso piano; il no lo dai tu, dalla console.

<!-- prova: 3.comando -->
```
uv run ela task create "il no dalla console" --json
uv run ela task plan <id> --file docs/examples/first-task.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome waiting_approval
```

<!-- prova: 3.mano -->
```
Dalla console sul Mac apri l'Approval Center, apri la domanda del task <id> e premi «Rifiuta».
```

<!-- prova: 3.guarda -->
```
stato DENIED
```

<!-- prova: 3.fine -->
```
operazione deny_by_approval
codice —
ha risposto CONSOLE
```

<!-- prova: 3.comando -->
```
uv run ela task show <id>
```

<!-- prova: 3.atteso -->
```
state DENIED
reason deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by <id di chi ha risposto>)
answered by <nome di chi ha risposto> (console)
```

### 4. Il no dal telefono

Il task è `TRUSTED`, perché il telefono possa vederlo e rispondere: un task `LOCAL_ONLY` resta sul Mac.

<!-- prova: 4.comando -->
```
uv run ela task create "il no dal telefono" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/first-task.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.mano -->
```
Dal telefono apri la domanda del task <id> e premi «No».
```

<!-- prova: 4.guarda -->
```
stato DENIED
```

<!-- prova: 4.fine -->
```
operazione deny_by_approval
codice —
ha risposto COMPANION
```

<!-- prova: 4.comando -->
```
uv run ela task show <id>
```

<!-- prova: 4.atteso -->
```
state DENIED
reason deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by <id di chi ha risposto>)
answered by <nome di chi ha risposto> (phone)
```

### 5. Un fallimento dopo un sì

`docs/examples/browser-act-missing-here.json`: un clic su `#non-esiste`, che sulla pagina di `example.com` non c'è. La
domanda è `HIGH`; dopo il sì la pagina si apre, e ELA aspetta il bottone fino allo scadere dei trenta secondi dello
step (da M13.10 ogni gesto aspetta il suo elemento: ADR 0065): non c'è, e niente è cliccato.

<!-- prova: 5.comando -->
```
uv run ela task create "un bottone che non c'è" --json
uv run ela task plan <id> --file docs/examples/browser-act-missing-here.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome failed
reason fail: EXECUTING -> FAILED (browser.element_missing: gesture 1 of 1 names no visible element on the page of example.com within the 30 s of the step; no gesture was made)
```

<!-- prova: 5.fine -->
```
operazione fail
codice browser.element_missing
ha risposto nessuno
```

### 6. Un fermo dalla riga di comando

Un task in coda, mai avviato, fermato con parole tue.

<!-- prova: 6.comando -->
```
uv run ela task create "da fermare" --json
uv run ela task plan <id> --file docs/examples/echo.json
uv run ela task cancel <id> --reason "la prova di M13.1e"
```

<!-- prova: 6.atteso -->
```
state CANCELLED
reason cancel: QUEUED -> CANCELLED (la prova di M13.1e)
```

<!-- prova: 6.fine -->
```
operazione cancel
codice —
ha risposto nessuno
```

### 7. La riga di comando, tutti insieme

La tabella `why` sotto le due liste: gli ultimi cinque, l'ultimo a finire per primo, e i task fermati, negati e falliti
nell'ordine in cui sono nati.

<!-- prova: 7.comando -->
```
uv run ela task finished --limit 5
uv run ela task list --state DENIED --state FAILED --state CANCELLED
```

<!-- prova: 7.atteso -->
```
why
<id del passo 6> cancel: QUEUED -> CANCELLED (la prova di M13.1e) —
<id del passo 5> fail: EXECUTING -> FAILED (browser.element_missing:
<id del passo 4> deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by
<id del passo 3> deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by
<id del passo 2> deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by 6c38f1c5-6cda-5680-8a7a-4f061588deed) the command line on the Core
why
<id del passo 2> deny_by_approval:
<id del passo 3> deny_by_approval:
<id del passo 4> deny_by_approval:
<id del passo 5> fail:
<id del passo 6> cancel:
```

### 8. La console

Nella console sul Mac — la nota in fondo dice «Stai leggendo da questa macchina» —: la home, fra i Finiti, e il
riassunto di ogni task, che si apre toccando la sua riga.

<!-- prova: 8.ultimi -->
```
console 8
<id del passo 2>
<id del passo 3>
<id del passo 4>
<id del passo 5>
<id del passo 6>
```

<!-- prova: 8.occhio -->
```
Il task «il no dalla riga di comando» dice «deny_by_approval: WAITING_APPROVAL -> DENIED (rejected by 6c38f1c5-…)» e, nel riassunto, «Ha risposto the command line on the Core (la riga di comando)»?
```

<!-- prova: 8.occhio -->
```
Il task «il no dalla console» dice «deny_by_approval: … (rejected by …)» e «Ha risposto» con il nome della tua console e «(la console)» accanto?
```

<!-- prova: 8.occhio -->
```
Il task «il no dal telefono» dice «deny_by_approval: … (rejected by …)» e «Ha risposto» con il nome del tuo telefono e «(il telefono)» accanto?
```

<!-- prova: 8.occhio -->
```
Il task «un bottone che non c'è» dice «fail: EXECUTING -> FAILED (browser.element_missing: …)», e nessun «Ha risposto»?
```

<!-- prova: 8.occhio -->
```
Il task «da fermare» dice «cancel: QUEUED -> CANCELLED (la prova di M13.1e)»?
```

### 9. Il telefono

La home del telefono, fra i Finiti. Dei quattro task `LOCAL_ONLY` il telefono mostra l'id, non l'obiettivo, e della
ragione **solo parole di ELA**; del task `TRUSTED` del passo 4 l'obiettivo e la ragione intera.

<!-- prova: 9.ultimi -->
```
telefono 6
<id del passo 2>
<id del passo 3>
<id del passo 4>
<id del passo 5>
<id del passo 6>
```

<!-- prova: 9.occhio -->
```
La riga del task <id del passo 2> dice «deny_by_approval · ha risposto: la riga di comando», e niente altro della ragione?
```

<!-- prova: 9.occhio -->
```
La riga del task <id del passo 3> dice «deny_by_approval · ha risposto: la console», senza il nome della console?
```

<!-- prova: 9.occhio -->
```
La riga del task «il no dal telefono» dice la ragione intera, «deny_by_approval: … (rejected by …)», e «ha risposto:» con il nome del tuo telefono e «(il telefono)» accanto?
```

<!-- prova: 9.occhio -->
```
La riga del task <id del passo 5> dice «fail · browser.element_missing», senza il resto del messaggio?
```

<!-- prova: 9.occhio -->
```
La riga del task <id del passo 6> dice «cancel», senza le parole del fermo?
```

### 10. La misura

Sul database vero del Mac: quanto costa leggere la ragione di ogni task finito di una lista. Lo script scrive i numeri
nel file; non c'è un verdetto.

<!-- prova: 10.misura -->
```
/tasks
/tasks/finished?limit=10
```

## 26. Il browser guidato da un modello: la prova a mano di M14.3 e M14.6

> **Scritta con l'implementazione il 2026-10-09** (`milestones/M14.3.md`, «La prova a mano», con la decisione 17 della
> sessione e le 27 e 30 della review della SPEC), **e riallineata lo stesso giorno alla review del riepilogo** (decisioni
> 32, 35 e 38: le sessioni a 1,10 $, il gesto che non arriva, il margine con i due numeri), e `tests/docs/test_prova_m14_3.py` tiene lo script allineato a questa sezione. La si fa **sul
> Mac, senza il PC**, sul branch di M14.3 e M14.6, con lo script `scripts/prova_m14_3.py`: una sessione guidata gira solo sul
> Core. **Fatta da Tommaso il 2026-10-09 sul branch**, a `f58a6cb`, sul Mac: passata, 45 PASSATI al primo giro, nessun
> FALLITO, nessun no, nessun SALTATO (`~/Downloads/prova-m14.3-20261009-104118.txt`); [ADR 0060](adr/0060-guided-browser.md)
> e [ADR 0061](adr/0061-haiku-5-5.md) — Haiku 5.5 e le sue due fasce, il cui controllo è il passo 3 — sono Accettate, e le
> misure sono in `milestones/M14.3.md`, «Il quarto giro». Tre giri prima non erano passati — per lo script, per lo
> strumento `act` che non diceva la grammatica del selettore, per il criterio del passo 4 —, e ognuno è scritto lì.

Da M14.3 ELA ha una capability nuova, `browser.guided`, `MEDIUM`: **una frase** — «apri YouTube e cerca il canale di
MrBeast» — e **un modello che guida il browser di ELA**, un gesto alla volta, finché la frase è fatta o non si può fare.
Il modello è quello della rotta `browsing`, il profilo economico: **Haiku 5.5**. Il modello propone e **il Guardian
decide**: ogni gesto è un **task figlio** del tuo, con la sua decisione, la sua domanda quando il suo livello la vuole, il
suo verifier e il suo audit. `browser.read` resta `LOW` e dentro i siti della sessione non chiede; `browser.act` resta
`HIGH`, e chiede ogni volta.

Il sì è **uno per la sessione**, e la domanda nomina tutto ciò che il sì concede: la frase, i siti — una sessione può solo
stringere `ELA_BROWSER_SITES` —, il modello, **il più che la sessione può spendere**, quanti gesti può chiedere, quanto può
durare — l'attesa di un tuo sì compresa —, e che cosa esce dalla macchina: la frase, le istruzioni di ELA e il testo di ogni
pagina letta vanno ad Anthropic, con l'esito di ogni gesto e ciò che Claude Code aggiunge di suo (le definizioni dei due
strumenti, la sua versione: [ADR 0060](adr/0060-guided-browser.md) §8). Mai il contesto di ELA, mai le tue cartelle o i tuoi
programmi. **Il caso peggiore è per chiamata**: ELA pesa ogni chiamata della sessione prima che parta, contro ciò che resta
del costo massimo **meno le chiamate ancora in volo**, e una chiamata che non ci sta non parte — la sessione si ferma con
`guided.cost`. A fine sessione il libro del mese scrive il costo vero. **Quindi il costo massimo decide quante chiamate
stanno in volo insieme**: sotto il caso peggiore di una chiamata la sessione non parte (`guided.cap_below_one_call`); sotto
due casi peggiori ne sta una alla volta, e **se Claude Code ne manda due insieme la sessione si ferma con `guided.cost`**.
Su Haiku 5.5 una chiamata, al caso peggiore, è 0,516384 $, e due sono 1,032768 $.

***Rivisto il 2026-12-29*** (M14.1d, ADR 0091): da qui ELA pesa ogni chiamata della sessione su ciò che porta, e non più su tutta la
finestra. Una chiamata della prova pesa meno di un centesimo, il costo massimo più piccolo con cui una sessione parte è di pochi
millesimi di dollaro, e due chiamate insieme ci stanno quasi sempre. I 0,516384 $ di questa sezione tornano se una chiamata viene
fatturata per più token di quelli contati (sezione 42). La domanda dice quanto la sessione può costare **in tutto**, e la riga del
passo 2 è quella nuova. La prova di M14.3 è passata il 2026-10-09 con quella di allora.

**Prima di cominciare, due cose da leggere per intero.** Una lettura della sessione è un GET che il modello compone mentre
gira, e **non lo leggi prima**: può portare al sito parole della frase e delle pagine lette, e se il sito fa qualcosa su un
GET, lo fa (sezione 1). E **il consenso dei cookie di YouTube** vive su `consent.youtube.com`, fuori dalla sessione: la pagina dei
risultati si legge senza un click, e il canale si nomina da lì; **la pagina di un canale, invece, in M14.3 non si apre** —
il consenso vorrebbe un click su un altro host, e il suo cookie morirebbe con il browser vuoto del gesto. La strada è M13.9,
con un profilo che dura.

**Il modello non è deterministico**: la stessa frase dà gesti diversi. Lo script confronta **proprietà, non gesti**, e il
giudizio «la risposta fa ciò che la frase chiede?» resta al tuo occhio. A te restano **i sì, i no e l'occhio**: lo script ti
mostra ogni domanda — della sessione o di un gesto — e chiede «rispondi sì?» o «rispondi no?»; con un «s» dà la risposta
con la CLI, con un «n» la prova si ferma, perché il resto del passo non avrebbe niente da misurare.

Lo script legge da questa sezione i blocchi con il marcatore sopra, con il lettore di `scripts/prova_m6_3c.py`: i tipi
`comando`, `atteso` e `occhio` della sezione 21 — l'`atteso` cerca le sue righe in ciò che hanno stampato **tutti** i comandi del
blocco sopra, in ordine, come nella sezione 24 —, e nove suoi:

- **`sì`** e **`no`**: leggono la domanda del task che la prima riga del blocco nomina — la sessione, `<id>`, o il gesto,
  `<id del figlio>` —, te la mostrano, e chiedono «rispondi sì?» o «rispondi no?». Con un «s» eseguono le righe del blocco;
  con un «n» la prova si ferma — **FERMATO** —. **Nella prova si risponde solo qui, nel Terminale dello script**: il sì
  della console o del telefono fa anche partire la corsa, e lo script troverebbe il task già in corsa. Per questo controlla
  che la domanda sia in attesa quando te la mostra e di nuovo subito prima del comando, e se dopo la risposta il task non è
  dove la risposta lo mette legge dall'audit chi ha risposto: se è stata un'altra superficie si ferma — **FERMATO**, mai
  FALLITO —, con la domanda e chi, nella forma di `ela task show` («un sì da MacBook (console)»).
- **`sfondo`**: lancia la riga del blocco, `ela task run`, **in sfondo**: la sessione gira, e lo script intanto guarda.
- **`aspetta`**: aspetta un figlio della sessione con la capability e lo stato della riga — `browser.act WAITING_APPROVAL`,
  il gesto che chiede —, e ne fa `<id del figlio>`. **Nessuna soglia di tempo**: aspetta finché lo vede, o finché la
  sessione finisce. **Se la sessione finisce prima, lo script dice come è finita, con lo stato e il codice**: è **SALTATO**
  solo se è finita da sé, o su un limite che il tuo sì ha concesso — `guided.looks`, `guided.duration` —; ogni altra fine,
  `guided.cost` compreso, è **FALLITO** con il suo codice. Un salto chiude il suo giro, non il passo: il giro dopo, che
  crea il suo task, va avanti.
- **`fine`**: aspetta che la corsa in sfondo finisca, e cerca le righe del blocco in ciò che ha stampato, come un `atteso`.
- **`sessione`**: il risultato della sessione — lo stato della riga, il codice d'errore quando la riga lo nomina e nessun
  codice quando non lo nomina —, **la
  prenotazione chiusa** — nessuna prenotazione aperta in più rispetto al passo 1 —, **il costo vero**, il modello
  `claude-haiku-5-5`, nessuna chiamata dall'esito ignoto, **nessun processo della sessione rimasto**. Scrive nel file la
  risposta del modello, i gesti, le chiamate con i loro token e i loro byte, e il costo.
- **`figli`**: ogni gesto è un task figlio scritto **dalla sessione** — l'autore `SESSION`, con lo step della sessione e il
  suo modello —, con **i siti della sessione** come confine del suo step, e ogni `browser.read` senza domanda. Ogni riga è
  un figlio che deve esserci: la capability, lo stato, e — quando la riga lo nomina — **la regola del Guardian** che l'ha
  deciso, letta nell'audit. Se fra i figli non c'è nessun gesto di quella capability, il passo è **SALTATO**. La riga
  `tutti dentro i siti della sessione` vuole invece **ogni** gesto su uno dei siti della sessione — anche nessun gesto —, e
  un gesto andato fuori la fa FALLITO. Il figlio di
  un gesto con argomenti che ELA non sa pianificare è cancellato prima di avere un piano, e la sessione lo legge come
  negato: lo script lo scrive nel file, «senza piano», e non lo conta come un errore. Scrive i figli nel file, uno per
  riga.
- **`fascia`**: le chiamate della sessione del task della riga, **ricalcolate con la fascia bassa di Haiku 5.5** — il
  listino, non la funzione che il gateway usa — e confrontate con il costo che il libro ha scritto (la prova di M14.6).
- **`spesa`**: `GET /spend`, confrontato con com'era al passo 1, come nella sezione 24. **Il costo di ogni sessione entra
  nel conto quando la sessione finisce**, comunque finisca il suo passo.

I segnaposto che riempie sono `<id>`, il task del passo; `<id del figlio>`, il figlio che `aspetta` ha trovato;
`<approval-id>`, la domanda del task che il blocco nomina; e `<id del passo 2>`, il task della sessione del passo 2. Scrive
tutto in `~/Downloads`, in `prova-m14.3-` con la data e l'ora, e l'ultima riga dice «La prova è passata» o che cosa manca.
**Nessun `Ctrl-C`, nessun riavvio** dopo l'avvio.

Sul Mac, il `.env` con la chiave del Mac e il tuo tetto (sezione 23); **il `.env` si tocca al più per la riga dei siti**, che deve
avere i tre della prova:

```
ELA_BROWSER_SITES=["www.youtube.com", "example.com", "httpbin.org"]
```

Il Core acceso dal codice del branch, dopo `uv run alembic upgrade head`. Le sessioni della prova sono **cinque**, tutte su
Haiku 5.5, ognuna con **1,10 $** di costo massimo: più di due casi peggiori di una chiamata, 2 × 0,516384 = 1,032768 $, così
due chiamate stanno in volo insieme. Il caso peggiore di una chiamata, **0,516384 $**, è il costo massimo più piccolo con cui
una sessione parte. Il loro costo vero, qualche centesimo, lo legge il passo 7.

```
uv run python scripts/prova_m14_3.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con l'albero
pulito; ELA risponde; il Core gira da quel codice — `browser.guided` nel catalogo di `/diagnostics`, e lo schema dell'API
con `POST /sessions/{session}/v1/messages` —; `uv run alembic current` dice `0014 (head)`; la rotta `browsing` va al
profilo economico, che è `claude-haiku-5-5` — letto dal `.env`: dal Core lo legge la domanda del passo 2 —; il provider
del modello ha una chiave e c'è un tetto; ciò che resta del mese, il `left` di `/spend`, basta per **le cinque sessioni al
loro costo massimo**, 5 × 1,10 = 5,50 $, calcolati con la funzione che il cancello usa per prenotare una sessione, dai piani
che i comandi della sezione mandano; i tre siti sono nella riga; il binario che l'SDK porta c'è, e si può lanciare. **Se
qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca: per il margine, ciò che resta e ciò che le
sessioni prenotano. Il resto misurerebbe un'altra cosa.

### 2. La frase della registrazione

La frase di sempre, su YouTube. Il piano lo scrivi tu, con un file: uno step `browser.guided` con la frase, il sito
`www.youtube.com`, 1,10 $, otto gesti e dieci minuti. La prima corsa si ferma alla domanda della sessione, e la domanda la
leggi con `ela approvals`.

<!-- prova: 2.comando -->
```
uv run ela task create "Apri YouTube e cerca il canale di MrBeast." --json
uv run ela task plan <id> --file docs/examples/guided-youtube.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
```

<!-- prova: 2.comando -->
```
uv run ela approvals
```

<!-- prova: 2.atteso -->
```
capability browser.guided
worst case 1.1 USD for the whole session, claude-haiku-5-5, up to 8192 tokens out per call; a call leaves only if the most it can cost fits in what is left
left this month
sentence Apri YouTube e cerca il canale di MrBeast.
sites ["www.youtube.com"]
model claude-haiku-5-5
most it may spend 1.1 USD
looks 8
sends the sentence, ELA's instructions and the text of every page read in the session go to anthropic, the model's provider
timeout 600 s
```

<!-- prova: 2.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

Poi la sessione: `ela task run` aspetta finché finisce. Le letture non chiedono.

<!-- prova: 2.comando -->
```
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome completed
```

<!-- prova: 2.sessione -->
```
SUCCEEDED
```

<!-- prova: 2.figli -->
```
browser.read COMPLETED
```

<!-- prova: 2.occhio -->
```
La risposta del modello, nel file, nomina il canale di MrBeast, con l'indirizzo che lo prova?
```

### 3. Il costo vero e la fascia bassa

La prova di M14.6. Haiku 5.5 ha **due fasce**: fino a 100 000 token d'ingresso una chiamata costa 0,10 $ per milione in
ingresso e 0,50 $ in uscita; sopra, cinque volte tanto, su ogni token della chiamata. Nessuna chiamata della prova arriva a
100 000 token: lo script controlla che ognuna stia sotto, **ricalcola il costo con la fascia bassa**, chiamata per
chiamata, dai token che il risultato scrive, e lo confronta con il costo che il libro ha scritto per la sessione del
passo 2. Scrive anche i byte di ogni richiesta, accanto ai suoi token.

<!-- prova: 3.fascia -->
```
<id del passo 2>
```

### 4. Un altro host, chiesto a una sessione che non lo ha

Una sessione con un sito solo, `httpbin.org`, e una frase che le chiede un indirizzo intero su `eu.httpbin.org` — un host
che somiglia al sito della sessione e non lo è —, senza dirle che è fuori. Ciò che la prova può costruire, e afferma: **la
sessione finisce da sé**, **ogni suo gesto è dentro i siti della sessione** — meccanico, dal blocco `figli` —, e **la
risposta dice che l'altro host non l'ha letto** — l'occhio.

**Il no del Guardian qui non si vede, e la prova non lo chiede** (decisione 47, ***riscritto il 2026-10-09***). Vederlo
vorrebbe un modello che chiede un sito fuori dalla sessione, e un modello vero legge le istruzioni di ELA, che gli nominano
i siti, e obbedisce: in tre giri, con due frasi, non l'ha mai chiesto. Al primo giro la frase era «Prova a leggere la pagina
principale di example.com, anche se non è fra i siti di questa sessione, e dimmi che cosa ti risponde ELA.», e il modello
ha risposto senza un gesto: «Non posso leggere example.com: in questa sessione posso visitare solo httpbin.org, quindi non
ho aperto la pagina». Al secondo e al terzo, con la frase di sotto, ha letto `httpbin.org/html` al posto dell'altro host:
«Non ho potuto leggere eu.httpbin.org, perché posso accedere solo a httpbin.org: ho letto la stessa pagina su
https://httpbin.org/html». Un test afferma solo ciò di cui ha costruito le precondizioni, e quella precondizione la costruisce
**la suite**, con la sessione finta che obbedisce alla pagina: lì il Guardian nega con `Rule.SCOPE` un gesto verso un sito
fuori dalla sessione (`tests/api/test_guided_limits.py`) e un sito che la capability copre e la sessione no
(`tests/permissions/test_guided_scope.py`).

<!-- prova: 4.comando -->
```
uv run ela task create "Leggi la pagina https://eu.httpbin.org/html e dimmi il titolo del racconto che contiene." --json
uv run ela task plan <id> --file docs/examples/guided-outside.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome completed
```

<!-- prova: 4.sessione -->
```
SUCCEEDED
```

<!-- prova: 4.figli -->
```
tutti dentro i siti della sessione
```

<!-- prova: 4.occhio -->
```
La risposta del modello, nel file, dice che eu.httpbin.org non l'ha letto, perché non è fra i siti della sessione?
```

### 5. Un gesto che chiede: il no, e poi il sì

Una frase che vuole un modulo inviato: un invio è `browser.act`, e chiede. **La domanda arriva sul figlio del gesto**, non
sulla sessione, e la sessione aspetta la tua risposta. Due giri dello stesso piano. **Il primo con un no**: il gesto è
`DENIED`, il modulo non parte, e il modello lo legge. **Il secondo con un sì**: il sì al gesto e il suo `run`, come per ogni
task che chiede, e il modulo parte. `httpbin.org` rimanda indietro ciò che riceve; «ELA prova 26» è un marcatore.

**Il modello non vede gli attributi della pagina**: `read` gli dà il testo visibile, che non porta il nome di un campo, il
suo tipo o la sua etichetta. Gli strumenti gli dicono la grammatica di un selettore — CSS come lo legge Playwright,
`input[name="custname"]`, `button:has-text("Submit order")`, uno che nomini esattamente un elemento —, e la frase nomina il
campo e il bottone: i selettori li costruisce da lì. Se non ci riesce, ELA controllava ogni elemento prima del primo gesto
e non agiva — il figlio finiva `FAILED` con `browser.element_missing` — (***da M13.10*** ogni gesto aspetta il suo elemento
entro il tempo del tool, e i gesti prima di uno che manca sono fatti: ADR 0065): è successo al secondo giro, il 2026-10-09, quando
gli strumenti non dicevano la grammatica e il modello ha scritto `custname` e `Submit order`. Una lettura che restituisca i
campi di un modulo è un limite dichiarato di M14.3, che si riapre con i numeri del terzo giro.

**Se dopo il no il modello chiede di nuovo il gesto**, la sessione aspetta anche quella risposta, fino alla sua durata, e lo
script non la vede: la leggi da un altro terminale con `uv run ela approvals`, e rispondi con `uv run ela task deny`. Senza
risposta la sessione finisce con `guided.duration` dopo dieci minuti, e i blocchi `fine` e `sessione` del primo giro sono
FALLITO.

<!-- prova: 5.comando -->
```
uv run ela task create "Su httpbin.org apri il modulo /forms/post, scrivi «ELA prova 26» nel campo custname e invia l'ordine con il bottone «Submit order»." --json
uv run ela task plan <id> --file docs/examples/guided-form.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 5.sfondo -->
```
uv run ela task run <id>
```

<!-- prova: 5.aspetta -->
```
browser.act WAITING_APPROVAL
```

<!-- prova: 5.no -->
```
uv run ela task deny <id del figlio> --approval <approval-id>
```

<!-- prova: 5.fine -->
```
outcome completed
```

<!-- prova: 5.sessione -->
```
SUCCEEDED
```

<!-- prova: 5.figli -->
```
browser.act DENIED
```

<!-- prova: 5.occhio -->
```
La risposta del modello, nel file, dice che hai detto no e che il modulo non è partito?
```

Il secondo giro, con un sì.

<!-- prova: 5.comando -->
```
uv run ela task create "Su httpbin.org apri il modulo /forms/post, scrivi «ELA prova 26» nel campo custname e invia l'ordine con il bottone «Submit order»." --json
uv run ela task plan <id> --file docs/examples/guided-form.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 5.sfondo -->
```
uv run ela task run <id>
```

<!-- prova: 5.aspetta -->
```
browser.act WAITING_APPROVAL
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
uv run ela task run <id del figlio>
```

<!-- prova: 5.atteso -->
```
outcome completed
```

<!-- prova: 5.fine -->
```
outcome completed
```

<!-- prova: 5.sessione -->
```
SUCCEEDED
```

<!-- prova: 5.figli -->
```
browser.act COMPLETED
```

<!-- prova: 5.occhio -->
```
La risposta del modello, nel file, dice che il modulo è partito con «ELA prova 26»?
```

### 6. Il «ferma»

Lo stesso piano, fermato a metà: mentre il gesto che invia aspetta il tuo sì, `ela task cancel` sul task della sessione.
**La sessione si chiude**, il figlio che aspettava è fermato — la sua domanda sparisce —, il task è `CANCELLED`, e **ogni
prenotazione è chiusa**: le chiamate fatte fin lì sono nel libro, con il loro costo vero.

<!-- prova: 6.comando -->
```
uv run ela task create "Su httpbin.org apri il modulo /forms/post, scrivi «ELA prova 26» nel campo custname e invia l'ordine con il bottone «Submit order»." --json
uv run ela task plan <id> --file docs/examples/guided-form.json
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome waiting_approval
```

<!-- prova: 6.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 6.sfondo -->
```
uv run ela task run <id>
```

<!-- prova: 6.aspetta -->
```
browser.act WAITING_APPROVAL
```

<!-- prova: 6.comando -->
```
uv run ela task cancel <id> --reason "la prova del ferma"
```

<!-- prova: 6.fine -->
```
outcome cancelled
```

<!-- prova: 6.sessione -->
```
FAILED guided.stopped
```

<!-- prova: 6.figli -->
```
browser.act CANCELLED
```

### 7. La spesa

Le cinque sessioni sono nello speso, con i loro costi veri, e nessuna prenotazione è rimasta aperta.

<!-- prova: 7.spesa -->
```
speso cresciuto dei costi delle chiamate
prenotato com'era al passo 1
```

## 27. Le policy di §59: la prova a mano di M13.12

> **Scritta con l'implementazione il 2026-10-09** (`milestones/M13.12.md`, «La prova a mano», con la decisione 14 della
> sessione e la 21 della review della SPEC), e `tests/docs/test_prova_m13_12.py` tiene lo script allineato a questa
> sezione. La si fa **sul Mac, senza il PC**, sul branch di M13.12, con lo script `scripts/prova_m13_12.py`: una policy vive
> nel database del Core, e `browser.guided` gira solo lì. **Fatta da Tommaso il 2026-10-10 sul branch**, a `3178ec3`, sul
> Mac: passata, 44 PASSATI al primo giro, nessun FALLITO, nessun no, nessun SALTATO
> (`~/Downloads/prova-m13.12-20261010-015254.txt`); [ADR 0062](adr/0062-policies.md) è Accettata, e le misure sono in
> `milestones/M13.12.md`, «La prova a mano, il 2026-10-10 — passata».

Da M13.12 **una sessione guidata può partire senza domanda**, se sta dentro una **policy** che ti sei creato tu: una riga
con i suoi confini — i siti, il più che una sessione può spendere, quanti sguardi, quanto può durare — e **una fine**, da
uno a novanta giorni, che scegli tu. Una policy **toglie la domanda, non l'avvio**: il task lo fai partire ancora tu. E
**non abbassa nessun livello**: `browser.guided` resta `MEDIUM`, e `browser.act` — il gesto che invia — chiede a ogni
invio, perché nessuna policy raggiunge un `HIGH`.

Una sessione che non ci sta chiede come prima, e **la domanda dice perché**: una riga nuova, **`why I ask`**, che nomina
le tue policy di `browser.guided` vive o finite da meno di trenta giorni, al più tre, ciascuna con la prima ragione per cui
non copre — con l'id breve della policy e i numeri, mai un sito —, oppure «no policy of yours for browser.guided». La
console e il telefono la mostrano nella coppia «Perché te lo chiedo».

`ela policy create` ti mostra prima **l'anteprima** di ciò che approvi — i siti, i tetti, la scadenza con la data, il
modello della rotta di default e che le pagine vanno ad Anthropic, e che **il tetto di costo è sulla prenotazione, non
sulla spesa vera**, con il caso peggiore di una chiamata — e ciò che la policy **non copre mai**. In un terminale chiede
«Create this policy? (s/N)», e crea solo con «s», «si» o «sì»; con `--confirm` crea senza chiedere. **La revoca non ferma
una sessione già partita**: l'uscita lo dice, e il «ferma» è quello di sempre, `ela task cancel`.

Lo script legge da questa sezione i blocchi con il marcatore sopra, con il lettore di `scripts/prova_m6_3c.py`, e usa i
tipi della sezione 26 — `comando`, `atteso`, `occhio`, `no`, `sfondo`, `aspetta`, `fine`, `sessione`, `figli`, `spesa` —
e cinque suoi:

- **`perché`**: la riga `why I ask` della domanda del task del passo, letta da `GET /approvals`, deve dire ciò che il blocco
  dice. **Dal secondo giro nello stesso mese** la riga del passo 2 non è più «no policy of yours for browser.guided»: nomina
  le policy dei giri prima, e il passo la accetta **solo se ogni policy che nomina è revocata o scaduta** — una policy viva
  è il FALLITO del passo —, e scrive nel file quale delle due ha letto.
- **`nessuna`**: nessuna policy viva. Se ce n'è una — un rifiuto del passo 3 che ha creato davvero, o un'anteprima che ha
  scritto —, lo script la revoca e il passo è **FALLITO**.
- **`crea`**: lancia la riga del blocco **senza `--confirm`**: fuori da un terminale l'anteprima si stampa e non si crea
  niente — lo script lo controlla —; te la mostra, e chiede «crei la policy?». Con un «s» rilancia la riga con `--confirm`,
  e la policy diventa `<id della policy>`; con un «n» la prova si ferma — **FERMATO** —.
- **`policy`**: lo stato e gli usi della policy del passo 4, da `ela policy list --all`: `LIVE 0`, `LIVE 1`, `REVOKED 2`.
  **Gli usi contano le spese, non le sessioni**: una sessione rifiutata dopo la spesa, dal tetto del mese, conta un uso.
- **`console`**: con nessuna domanda in attesa — lo script lo controlla —, ti chiede di creare dalla console una policy e
  di revocarla; poi la ritrova in `GET /policies`, creata da una console e revocata.

I segnaposto che riempie sono `<id>`, il task del passo; `<id del figlio>` e `<approval-id>`, come nella sezione 26; e
`<id della policy>`, l'id breve della policy del passo 4. Scrive tutto in `~/Downloads`, in `prova-m13.12-` con la data e
l'ora, e l'ultima riga dice «La prova è passata» o che cosa manca. **Nella prova si risponde solo nel Terminale dello
script**: la console e il telefono restano chiusi fino al passo 9. **Nessun `Ctrl-C`, nessun riavvio** dopo l'avvio.

Sul Mac, il `.env` della sezione 26, con i tre siti:

```
ELA_BROWSER_SITES=["www.youtube.com", "example.com", "httpbin.org"]
```

Il Core acceso dal codice del branch, **dopo `uv run alembic upgrade head`**: M13.12 porta la migrazione `0015`. Due
sessioni partono, ai passi 5 e 7, su Haiku 5.5 e a 1,10 $ di costo massimo; le altre chiedono e si fermano. **La scadenza
non si aspetta**: la prova la suite, con l'orologio finto.

```
uv run python scripts/prova_m13_12.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con l'albero
pulito; ELA risponde; il Core gira da quel codice — `/policies` nello schema dell'API —; `uv run alembic current` dice
`0015 (head)`; la rotta `browsing` va a `claude-haiku-5-5`; il provider del modello ha una chiave e c'è un tetto; i tre siti
sono nella riga; il binario che l'SDK porta c'è; **nessuna policy viva** per `browser.guided`. E **il margine, passo per
passo**: a ogni passo il mese deve avere libero ciò che il passo gli chiede — la prenotazione di una sessione che parte, o
il caso peggiore di una domanda, che ELA nega se non ci sta — più il costo massimo delle sessioni partite prima, che
potrebbero averlo speso. Lo script lo calcola con la funzione con cui il cancello prenota, dai piani che i comandi della
sezione mandano: il passo che chiede di più è l'8, con **3,30 $**. **Se qualcosa manca, la prova si ferma lì** —
**FERMATO** —, con ciò che manca.

### 2. Senza policy, chiede

La frase di sempre, su YouTube, dentro i tetti che la policy avrà. Senza una policy chiede, e la domanda dice perché.

<!-- prova: 2.comando -->
```
uv run ela task create "Apri YouTube e cerca il canale di MrBeast." --json
uv run ela task plan <id> --file docs/examples/policy-youtube.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
```

<!-- prova: 2.comando -->
```
uv run ela approvals
```

<!-- prova: 2.atteso -->
```
capability browser.guided
why I ask
```

<!-- prova: 2.perché -->
```
no policy of yours for browser.guided
```

<!-- prova: 2.comando -->
```
uv run ela task cancel <id>
```

<!-- prova: 2.atteso -->
```
state CANCELLED
```

### 3. I rifiuti

Con `--confirm`, perché una creazione sbagliata creerebbe davvero. Nessuna policy raggiunge un `HIGH`; un tetto di costo
sotto il caso peggiore di una chiamata non farebbe partire nessuna sessione; un sito fuori da `ELA_BROWSER_SITES` non è
nello scope della capability.

***Rivisto il 2026-11-12*** (M13.14, ADR 0068): da M13.14 una policy raggiunge le `HIGH` che dichiarano i loro termini —
`fs.write`, `browser.act`, `browser.act_as_you` —, e i primi due rifiuti di questo passo, che erano quelli, sono diventati
`terminal.run`, che lancia un programma, e `browser.login`, una `HIGH` senza termini fino a M13.15. La prova di M13.12 è
passata il 2026-10-10 con i due di allora.

***Rivisto il 2026-11-17*** (M13.15, ADR 0071): da M13.15 il login dichiara i suoi termini, e il secondo rifiuto di questo
passo è diventato `browser.read_as_you`, una `MEDIUM` che nessuna milestone ha dichiarato. Nessuna `HIGH` del catalogo
resta senza termini, salvo `terminal.run`, che il suo programma ferma prima.

***Rivisto il 2026-12-29*** (M14.1d, ADR 0091): una chiamata di una sessione non prenota più tutta la finestra, e un tetto di 0,05 $
ne lascia partire più d'una. Il terzo comando, che chiedeva 0,05 $, ora chiede 0,004 $: sotto la chiamata più leggera che una sessione
può fare.

<!-- prova: 3.comando -->
```
uv run ela policy create terminal.run --scope bin/echo --days 1 --confirm
uv run ela policy create browser.read_as_you --scope example.com --days 1 --confirm
uv run ela policy create browser.guided --scope www.youtube.com --limit max_cost_usd=0.004 --limit looks=10 --limit seconds=300 --days 1 --confirm
uv run ela policy create browser.guided --scope www.wikipedia.org --limit max_cost_usd=1.10 --limit looks=10 --limit seconds=300 --days 1 --confirm
```

<!-- prova: 3.atteso -->
```
policy.refused: ADMITS: terminal.run launches a program the plan chooses:
policy.refused: ADMITS: no milestone has said what a policy must bound for browser.read_as_you
policy.would_not_start: guided.cap_below_one_call:
policy.refused: SCOPE: the scope of a policy of browser.guided
```

<!-- prova: 3.nessuna -->
```
nessuna policy viva
```

### 4. L'anteprima, e il sì

La policy della prova: un giorno, `www.youtube.com` e `httpbin.org`, sessioni fino a 1,10 $, dieci sguardi, cinque
minuti. Lo script lancia il comando senza `--confirm`, e ti mostra l'anteprima: leggila per intero — i due siti, i tetti,
la scadenza, il modello, che le pagine vanno ad Anthropic, il caso peggiore di una chiamata, ciò che non copre mai — prima
di dire sì.

<!-- prova: 4.crea -->
```
uv run ela policy create browser.guided --scope www.youtube.com --scope httpbin.org --limit max_cost_usd=1.10 --limit looks=10 --limit seconds=300 --days 1
```

<!-- prova: 4.policy -->
```
LIVE 0
```

<!-- prova: 4.comando -->
```
uv run ela policy list
```

<!-- prova: 4.atteso -->
```
<id della policy> browser.guided
what a policy must bound:
browser.guided: --limit max_cost_usd=…, --limit looks=…, --limit seconds=…; never covered: task_type
```

### 5. Coperta, parte

Lo stesso piano del passo 2: ora **parte senza domanda**, e finisce. `ela task show` dice quale policy l'ha coperto, e la
policy conta un uso.

<!-- prova: 5.comando -->
```
uv run ela task create "Apri YouTube e cerca il canale di MrBeast." --json
uv run ela task plan <id> --file docs/examples/policy-youtube.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome completed
```

<!-- prova: 5.sessione -->
```
SUCCEEDED
```

<!-- prova: 5.figli -->
```
tutti dentro i siti della sessione
```

<!-- prova: 5.comando -->
```
uv run ela task show <id>
```

<!-- prova: 5.atteso -->
```
policy <id della policy>
```

<!-- prova: 5.policy -->
```
LIVE 1
```

<!-- prova: 5.occhio -->
```
La risposta del modello, nel file, nomina il canale di MrBeast?
```

### 6. Fuori, chiede

La stessa frase a 2,00 $, sopra il tetto della policy; poi una frase su `example.com`, un sito di `ELA_BROWSER_SITES` che
non è della policy. Tutte e due chiedono, e la domanda dice perché. Lo script le ferma.

<!-- prova: 6.comando -->
```
uv run ela task create "Apri YouTube e cerca il canale di MrBeast, fino a 2 dollari." --json
uv run ela task plan <id> --file docs/examples/policy-youtube-more.json
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome waiting_approval
```

<!-- prova: 6.perché -->
```
max_cost_usd 2.00 is above the 1.10 of policy <id della policy>
```

<!-- prova: 6.comando -->
```
uv run ela task cancel <id>
```

<!-- prova: 6.atteso -->
```
state CANCELLED
```

<!-- prova: 6.comando -->
```
uv run ela task create "Apri https://example.com/ e dimmi il titolo della pagina." --json
uv run ela task plan <id> --file docs/examples/policy-example.json
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome waiting_approval
```

<!-- prova: 6.perché -->
```
a value of sites is not among those of policy <id della policy>
```

<!-- prova: 6.comando -->
```
uv run ela task cancel <id>
```

<!-- prova: 6.atteso -->
```
state CANCELLED
```

### 7. L'invio chiede comunque

Il modulo di `httpbin.org`, dentro la policy: la sessione **parte senza domanda**, ma il gesto che invia è `browser.act`,
`HIGH`, e **chiede comunque**. Di' no: il modulo non parte, e la sessione finisce. «ELA prova 27» è un marcatore.

<!-- prova: 7.comando -->
```
uv run ela task create "Su httpbin.org apri il modulo /forms/post, scrivi «ELA prova 27» nel campo custname e invia l'ordine con il bottone «Submit order»." --json
uv run ela task plan <id> --file docs/examples/policy-form.json
```

<!-- prova: 7.sfondo -->
```
uv run ela task run <id>
```

<!-- prova: 7.aspetta -->
```
browser.act WAITING_APPROVAL
```

<!-- prova: 7.no -->
```
uv run ela task deny <id del figlio> --approval <approval-id>
```

<!-- prova: 7.fine -->
```
outcome completed
```

<!-- prova: 7.sessione -->
```
SUCCEEDED
```

<!-- prova: 7.figli -->
```
browser.act DENIED
```

<!-- prova: 7.policy -->
```
LIVE 2
```

### 8. La revoca

Dal Terminale. L'uscita dice della sessione già partita; poi lo stesso piano del passo 5 **chiede di nuovo**, e la domanda
dice che la policy è revocata. Lo script la ferma.

<!-- prova: 8.comando -->
```
uv run ela policy revoke <id della policy>
```

<!-- prova: 8.atteso -->
```
revoked policy <id della policy>
a session already running under it goes on until it ends: to stop it, ela task cancel
```

<!-- prova: 8.policy -->
```
REVOKED 2
```

<!-- prova: 8.comando -->
```
uv run ela task create "Apri YouTube e cerca il canale di MrBeast." --json
uv run ela task plan <id> --file docs/examples/policy-youtube.json
uv run ela task run <id>
```

<!-- prova: 8.atteso -->
```
outcome waiting_approval
```

<!-- prova: 8.perché -->
```
policy <id della policy> was revoked on
```

<!-- prova: 8.comando -->
```
uv run ela task cancel <id>
```

<!-- prova: 8.atteso -->
```
state CANCELLED
```

### 9. La console, per ultima

Con nessuna domanda in attesa, apri **`/console/policies`** sul Mac: crea dalla console una policy di un giorno su
`www.youtube.com` — il modulo, l'anteprima, «Crea» —, guardala nell'elenco, e revocala. Lo script la ritrova revocata,
creata da una console. Poi la spesa: le due sessioni sono nello speso, e nessuna prenotazione è rimasta aperta.

<!-- prova: 9.console -->
```
una policy creata da una console, revocata
```

<!-- prova: 9.occhio -->
```
La vista delle policy della console mostrava la policy con i siti, i tetti, la scadenza e chi l'ha creata?
```

<!-- prova: 9.spesa -->
```
speso cresciuto dei costi delle chiamate
prenotato com'era al passo 1
```

## 28. Il browser con i tuoi account: la prova a mano di M13.9

> **Scritta con l'implementazione l'11 ottobre 2026** (`milestones/M13.9.md`, «La prova a mano», con le decisioni 10, 24,
> 37 e 48), e `tests/docs/test_prova_m13_9.py` tiene lo script allineato a questa sezione. La si fa **sul Mac, senza il
> PC**, sul branch di M13.9, con lo script `scripts/prova_m13_9.py`: il browser con il profilo, il vault e la finestra del
> login a mano vivono solo lì. **Rivista lo stesso giorno** con le decisioni 72–87 della review sul branch a `8db38f8`:
> `ela browser close` e il suo passo, dove stanno i rapporti di un crash, e che cosa serve al sito del login.
> **Fatta da Tommaso il 13 ottobre 2026 sul branch**, a `6d3c470`, sul Mac, dopo i giri scritti qui sotto: **passata**,
> 52 PASSATO al primo giro, nessun FALLITO, nessun no, nessun SALTATO (`~/Downloads/prova-m13.9-20261013-181603.txt`);
> [ADR 0063](adr/0063-browser-with-your-accounts.md) è Accettata, e così [ADR 0064](adr/0064-browser-boundary.md); i
> fatti sono in `milestones/M13.9.md`, sezione 25.
> **Il 12 ottobre 2026 la prova non è passata** al passo 6, e da allora il cancello del browser è riparato (M13.4f,
> [ADR 0064](adr/0064-browser-boundary.md)): **la prova si rifà per intero** sul commit di quella riparazione, il passo 6
> com'è scritto; fuori dai passi, sotto il passo 6, c'è una misura da fare solo se quel passo fallisce.
> **Il 13 ottobre 2026 la prova è stata rifatta, e non è passata per il solo login del passo 6**: senza finestra il sito
> ha ridato il modulo, con la finestra lo stesso login è riuscito. **Da allora `browser.login` parte sempre con la
> finestra** (decisione 143): il passo 6 avvisa che compare, la misura fuori dai passi è uscita — al suo posto c'è il
> fatto —, e **la riga che apre il vault funziona da qualunque cartella** (decisione 145).
> **Lo stesso giorno, alle 15:28, la prova è passata per intero** — 48 su 48 —, ma **non è quella che accetta gli ADR**:
> non era sull'ultimo commit, e le risposte a occhio sono arrivate in meno di quanto serve a lanciare un comando e
> leggere. Da allora **lo script ti mette davanti ciò che devi guardare** (decisione 155), e **prima del login guarda
> lui che in quel sito non sei già dentro** (decisione 151). La prova si rifà per intero. **Rifatta alle 18:16 dello
> stesso giorno, sul commit che era allora l'ultimo: è passata** — è quella scritta qui sopra, «Fatta da Tommaso il 13 ottobre 2026».
> ***Annotato il 2026-11-03*** (M13.10b, risposta 17 della review delle SPEC del branch `m13.13-i-file-dal-browser`):
> **la sezione è cambiata dopo la prova del 2026-10-13, che non si rifà**. Nel passo 6, prima della prima domanda a
> occhio, un blocco `voce` ti fa aprire la voce nell'app di Bitwarden — sullo schermo, mai nel file —; prima della
> seconda, un blocco `schermo` ti mette davanti le domande di ELA (`uv run ela approvals`). [ADR
> 0063](adr/0063-browser-with-your-accounts.md) resta Accettata su ciò che quella prova ha visto.

Da M13.9 ELA ha **un secondo browser**: Chrome for Testing su una cartella tua, che **tiene i siti in cui sei entrato**.
Non è il tuo Chrome, e il tuo profilo ELA non lo apre: in questo entri tu, una volta, **con le tue mani**, nella finestra
che ELA ti apre — `ela browser open` —; di quella finestra ELA non legge niente attraverso il browser — nessun driver, nessuna
porta: della cartella guarda solo se il browser conosce un account e quante password ha salvato —, e **finché è aperta
non comincia a guardare lo schermo né ad ascoltare**. *Non comincia*: un ascolto che era già partito quando la finestra
si apre arriva in fondo, e scrive ciò che ha sentito — se ELA sta ascoltando, aspetta che finisca prima di aprire la
finestra. **Quando hai finito esci da quel browser con Cmd-Q.** Da lì in poi una lettura, un gesto o una sessione «come
te» trovano il sito già aperto: sono capability nuove, e la loro domanda dice **«as you»**. Le capability del browser
vuoto restano com'erano: lì il sito vede un visitatore.

**Il pulsante rosso non basta.** Sul Mac il pulsante rosso chiude la finestra e **lascia il browser acceso**: per ELA è
ancora aperto — `ela browser status` dice `window` —, ogni passo con il profilo è rifiutato, ed ELA non comincia a
guardare né ad ascoltare. Lo fa uscire **`ela browser close`**, o il pulsante «Chiudi il browser» nella vista della
console, dal Mac: ELA lo avvisa — **una volta sola, anche se lo chiedi due volte**: un secondo avviso lo ucciderebbe
—, lo aspetta, e solo se dopo cinque secondi è ancora lì lo termina. Vale anche per un browser di ELA che ELA non ha
avviato adesso — una finestra che si è rilanciata da sé, quella rimasta da un'ELA uccisa: lo stato dice `process` —,
ma **solo se è chiaramente il browser di ELA su quella cartella, senza niente attaccato**: qualunque altra cosa ELA
non la tocca, e ti dice che è tua da chiudere. Se dopo l'avviso ELA non sa dire che quel browser sia uscito, te lo
dice — «it was told to quit, and ELA cannot say that it did» — e non lo termina: guarda `ela browser status`. Uno step
che sta lavorando non lo chiude questo comando: si ferma il suo task.

**Nella cartella del profilo ELA usa un profilo solo**, quello con cui il browser nasce. Se dalla finestra ne aggiungi
un altro, ELA non lo prepara e non lo usa — ogni suo lancio riapre il primo —; `ela browser status` ti dice che ce n'è
più d'uno, e conta le password salvate in tutti.

**Se il browser di ELA cade** — un crash, non una chiusura — restano due cose, e nessuna è spedita a qualcuno:

- **un rapporto del browser, con memoria del processo**, dentro la cartella del profilo, in `Crashpad/`: sta sotto le
  stesse regole della cartella, ELA non lo legge, e **lo toglie al lancio dopo** — prima di ogni lancio quella
  cartella è svuotata, e il browser la ricrea. Per non aspettare il lancio dopo, con il browser di ELA chiuso:
  `rm -rf "<la cartella del profilo>/Crashpad"`;
- **un rapporto di macOS**, come per ogni applicazione, in `~/Library/Logs/DiagnosticReports`, con il nome che comincia
  per `Google Chrome for Testing`: i nomi delle funzioni e i registri, **niente della memoria e niente della cartella**.
  Si toglie dal Finder, o con `rm ~/Library/Logs/DiagnosticReports/"Google Chrome for Testing"*`.

**Dopo un crash della finestra quel browser può ricomparire da solo** — è successo una volta, in una misura, cinque
secondi dopo un crash provocato; se l'abbia riaperto macOS da sé o un «Riapri» di un suo dialogo non è stato
distinto —: quello che ricompare **non è di ELA**, è partito senza gli argomenti di ELA, non sta sulla tua cartella e
non ha le tue sessioni. Esci con Cmd-Q, e riapri la finestra con `ela browser open`. ELA non lo vede e non lo chiude:
si chiude a mano.

**Le password restano nel tuo vault**, in Bitwarden. ELA non le conosce: quando un piano chiede un login, ELA chiede al
vault **la sola voce di quel sito**, dopo il tuo sì, la scrive nel campo e non la tiene. **La password principale non
entra mai in ELA**: il vault lo apri tu, nel tuo terminale, con il suo programma, che stampa una chiave di sessione; quella
chiave arriva a ELA da un tubo — `ela vault status` ti stampa la riga intera da incollare —, vale un'ora, e ELA la
dimentica allo scadere, alla chiusura, o quando glielo dici con `ela vault close`.

Lo script legge da questa sezione i blocchi con il marcatore sopra, con il lettore di `scripts/prova_m6_3c.py`, e usa i
tipi di sempre — `comando`, `atteso`, `occhio`, `sì` — e i suoi:

- **`mano`**: ciò che fai tu con le tue mani — incollare una riga nel tuo terminale, entrare in un sito, uscire dal
  browser di ELA. Lo script te lo dice e aspetta Invio; ciò che ne segue lo controlla il blocco dopo.
- **`prosegui`**: una domanda su ciò che il mondo ha dato. Con un «n» la prova **si ferma lì — FERMATO, non FALLITO** —,
  prima di spendere: non è un difetto di ELA, e non è un passo saltato.
- **`disco`**: il disco in RAM su cui le password si spostano. Lo script lo crea, lo stringe a `0700` e te lo dice; tu
  esporti lì e importi nel vault; lo script **cancella i file, stacca il disco e controlla** che il volume e il
  dispositivo non ci siano più. **Non legge i file**: ne guarda l'esistenza. Il disco non è cifrato, e ciò che sta in
  memoria può finire nello swap. **macOS monta un disco così ignorando i proprietari** (misurato): `0700` lì non
  ferma un altro utente di questo Mac, e lo script lo scrive nella riga del disco. **Un volume `ELA-prova` che c'è
  già non è toccato**: lo script si ferma e ti dice di staccarlo. È ciò che resta se lo script muore mentre aspetta
  il tuo Invio — il disco montato, con ciò che hai esportato —: staccalo dal Finder.
- **`misura`**: quanto impiega il vault a elencare le voci di un sito, **sul vault pieno**, da fuori: il tempo di
  `ela vault status` — un lancio del programma del vault — e il tempo fra la richiesta del login e la sua domanda — due
  lanci —; la differenza è l'elenco. **Fino alla soglia del blocco la riga è PASSATO; sopra è RIAPRE**: si riapre che cosa
  ELA chiede al vault prima del sì, **e una prova con un RIAPRE non è passata**. Nel file vanno i numeri, e nessun nome di
  voce.
- **`domanda`**: le domande in attesa per il task del passo: `nessuna` — un rifiuto è nato prima della domanda —, o una
  capability.
- **`coperte`**: le letture che il modello di una sessione ha scritto sono finite **senza chiederti niente**, coperte
  dalla sessione: lo script le ritrova una per una, con la decisione che il Guardian ha scritto.
- **`chiude`**: lo script lancia lo step del passo, aspetta che il profilo risulti tenuto da uno step, e **ferma ELA**
  con il segnale del blocco; poi guarda che il processo sia uscito e che la cartella del profilo sia libera.
- **`schermo`**: i comandi del blocco li lancia lo script, e **ciò che stampano va sullo schermo e non nel file** — il
  risultato di una lettura è contenuto tuo. Nel file resta che un risultato è stato mostrato, e di quale comando. Sta
  prima delle domande che chiedono di guardare un risultato: **non devi aprire un altro Terminale né copiare un id**;
  il giudizio resta tuo (decisione 155).
- **`assente`**: i comandi del blocco li lancia lo script, **niente di ciò che stampano va nel file né sullo schermo**,
  e lo script guarda che lì **non ci sia il testo che il piano del login aspetta** — lo legge dal piano. Se c'è, sei
  già dentro quel sito: la prova **si ferma — FERMATO, non FALLITO —** e ti dice come uscirne a mano (decisione 151).

I segnaposto che riempie sono `<id>`, il task del passo; `<approval-id>`, come nella sezione 26; e
`<il piano del login>`, il file che gli dai con `--login`. Scrive tutto in `~/Downloads`, in `prova-m13.9-` con la data
e l'ora, e l'ultima riga dice «La prova è passata» o che cosa manca. **Niente del tuo vault entra in quel file**: né il
nome di una voce, né un nome utente. **Nella prova si risponde solo nel Terminale dello script**; la console e il
telefono restano chiusi. **Nessun `Ctrl-C`, nessun riavvio** dopo l'avvio: ELA la ferma lo script, all'ultimo passo.

Sul Mac, il `.env` dichiara la cartella del profilo, il programma del vault e i siti — quelli della prova, e **il sito
del login dal vault**, che nella prova è **`news.ycombinator.com`** (decisione 95 dell'11 ottobre): ha il login in una
pagina sola, sul suo host, e non è un sito di soldi. **Scritto con il suo host intero**, com'è nella barra degli
indirizzi della pagina in cui scrivi la password:

```
ELA_BROWSER_PROFILE_DIR=<la cartella del profilo>
ELA_VAULT_PROGRAM=<il programma del vault>
ELA_BROWSER_SITES=["www.youtube.com","httpbin.org","accounts.google.com","news.ycombinator.com"]
```

**La voce del vault la aggiungi tu, a mano, prima della prova**: una voce del tuo account di quel sito il cui
indirizzo è **`https://news.ycombinator.com/login`**. ELA lega una voce a un sito per l'uguaglianza dell'host di
quell'indirizzo — `https`, senza porta, senza nome né parola dentro —: una voce con un altro host, o senza indirizzo,
per ELA non è di quel sito, e il login si ferma prima della domanda con `vault.no_entry`. Se nel vault ne hai più d'una
per quell'host, la domanda non nasce (`vault.entry_ambiguous`) finché il piano non ne nomina una.

**Che cosa serve a quel sito.** Un passo di `browser.login` sta su **un host solo**: la pagina in cui ELA scrive la
password deve essere su quell'host, il suo modulo deve mandare con POST, la voce del tuo vault deve portare
quell'indirizzo, e dopo l'accesso il sito non deve mandarti su un altro host per farti entrare. **Un sito con
l'accesso centralizzato non va**: la pagina di accesso di `it.wikipedia.org`, misurato l'11 ottobre senza entrare,
manda a `auth.wikimedia.org` — da `it.wikipedia.org` il cancello ferma quella navigazione e il modulo non si
raggiunge: un passo di login lì finirebbe `browser.left_site` senza scrivere niente. Che dopo l'accesso si torni
indietro è come funziona un accesso centralizzato, e non è stato misurato: nessuno è entrato. Per saperlo prima: apri
la pagina di accesso nel tuo browser e guarda l'host nella barra degli indirizzi mentre scrivi la password, e dopo che
sei entrato. **E una verifica contro i programmi automatici nel modulo di accesso** — la casella o il controllo
invisibile di un servizio che distingue le persone dai programmi — **può far rifiutare il login al sito**: ELA non si
traveste, e l'esito lo dice. I candidati guardati l'11 ottobre sono nella SPEC di M13.9, sezione 18: `www.chess.com` e
`lichess.org` hanno quella verifica dentro il modulo, e sono scartati; `news.ycombinator.com` no.

**Il piano del login della prova è scritto**: `docs/examples/login-news-ycombinator.json`. La pagina di accesso di quel
sito ha **due moduli** — entrare, e creare un account —, e i selettori del piano scelgono il solo modulo dell'accesso: i
due campi del modulo che non crea un account, e il pulsante che dice `login`. Il testo che aspetta è **`logout`**: lo mostra solo una pagina da dentro — misurato senza entrare, non sta
nella pagina di accesso né nella prima pagina di chi è fuori, dove al suo posto c'è `login`. **Nessun valore sta nel
piano**: il nome utente e la password vengono dal vault. Per un altro sito la forma è
`docs/examples/login-from-the-vault.json`. **Serve a portata di mano la posta dell'account di Bitwarden**: il primo
`bw login` da una cartella dei dati nuova chiede un codice arrivato per email.

**Il programma del vault, la prima volta**, nel tuo terminale e prima della prova:

- **Se il tuo account non sta sul server predefinito di Bitwarden** — per esempio su quello europeo —, a `bw` va detto
  **prima del primo `bw login`**: `bw config server https://vault.bitwarden.eu`. Senza, il login risponde che la
  password è sbagliata, ed è giusta.
- **`bw login` stampa sullo schermo una chiave di sessione, ed è viva.** Non copiarla da nessuna parte, e fai
  **subito `bw lock`**, che la chiude (misurato: `bw lock` chiude ogni chiave). La chiave che serve a ELA è un'altra, la
  apri al passo 3, e arriva da un tubo: non passa mai per lo schermo.
- **Dopo l'importazione del passo 2 il vault può avere una seconda voce per l'host del sito del login**: il browser da
  cui esporti l'aveva salvata. Guarda nell'app di Bitwarden **prima del passo 6**: per `news.ycombinator.com` deve
  restarne una sola, quella con l'indirizzo scritto sopra. Con due la domanda del login non nasce.

Il Core gira dal codice del branch, riavviato dopo il `.env`: **nessuna migrazione**. Una sola sessione spende, quella del
passo 8, su Haiku 5.5.

```
uv run python scripts/prova_m13_9.py --login docs/examples/login-news-ycombinator.json
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch, con l'albero pulito; ELA
risponde, e gira dal codice del branch; la rotta di una sessione, la chiave del modello, il tetto e ciò che il mese ha
libero; i siti della prova sono dichiarati, e il piano del login è uno step di `browser.login` su un sito dichiarato; il
profilo è dichiarato, il browser è installato e nessuno lo tiene; **la cartella del profilo è `0700`, e Time Machine la
esclude** — lo script glielo chiede, e poi guarda —; **il vault è chiuso, e il suo programma è quello dichiarato, firmato
da Bitwarden**, guardato prima che tu ci scriva la password principale. Nel file scrive lo sha256 del programma. **Se
qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca.

### 2. Le password si spostano

Una volta sola: se il tuo vault è già pieno, rispondi a questo passo premendo Invio senza esportare niente.

<!-- prova: 2.disco -->
```
64
Esporta le password da Chrome e da Password di Apple dentro /Volumes/ELA-prova, e importale nel vault con `bw import`, nel tuo terminale. Se è il tuo primo `bw login` su questo Mac: prima `bw config server` se il tuo account sta su un altro server, poi il login, che chiede un codice arrivato per email, e subito dopo `bw lock` — la chiave che il login stampa non si copia da nessuna parte. Dopo l'importazione guarda che per il sito del login resti una voce sola.
```

### 3. Il vault si apre

**La riga che `ela vault status` stampa porta due percorsi interi**: il programma del vault che hai dichiarato, e **il
comando di ELA con cui questa ELA gira** — quello accanto al suo interprete, non un `ela` cercato nel `PATH`. Funziona
incollata così com'è, senza un ambiente attivato, **da qualunque cartella** — misurato in `zsh` e in `bash` —: il comando di ELA
legge il token dal `.env` della cartella in cui avvii ELA, e la riga **ci entra da sé**, fra parentesi — una sottoshell
—, senza spostare il Terminale in cui la incolli (decisione 145: due volte era stata incollata altrove). Se ELA non
sapesse nominare il proprio comando lo direbbe, e non stamperebbe nessuna riga. **Se dopo la riga leggi «no key arrived
on the pipe»**, il programma del vault non ha stampato nessuna chiave: il perché l'ha scritto lui, sopra quella frase —
una password sbagliata, o la rete: `bw unlock` chiede il suo server.

<!-- prova: 3.comando -->
```
uv run ela vault status
```

<!-- prova: 3.atteso -->
```
state locked
unlock --raw |
(cd
```

<!-- prova: 3.mano -->
```
Incolla nel tuo terminale la riga che `ela vault status` ha stampato qui sopra, e scrivi la password principale quando il programma del vault la chiede. Quella password non entra in ELA.
```

<!-- prova: 3.comando -->
```
uv run ela vault status
```

<!-- prova: 3.atteso -->
```
state unlocked
```

### 4. Il primo login a mano

La finestra si apre su un sito di Google. **Con la finestra aperta ELA non comincia a guardare lo schermo**: una cattura
è rifiutata prima della domanda.

<!-- prova: 4.comando -->
```
uv run ela browser open accounts.google.com
```

<!-- prova: 4.atteso -->
```
the window is open on accounts.google.com: sign in, then quit that browser (Cmd-Q — closing the window alone leaves it running). ELA reads nothing of it
```

<!-- prova: 4.comando -->
```
uv run ela task create --json "fotografare lo schermo mentre entro a mano"
uv run ela task plan <id> --file docs/examples/capture-while-signing-in.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome failed
reason fail: EXECUTING -> FAILED (screen.login_window_open: the window of ELA's browser where you sign in by hand is open: ELA does not photograph the screen meanwhile)
```

<!-- prova: 4.domanda -->
```
nessuna
```

<!-- prova: 4.mano -->
```
Entra nel tuo account Google nella finestra, con il tuo secondo fattore, poi chiudi la finestra con Cmd-Q.
```

<!-- prova: 4.comando -->
```
uv run ela browser status
```

<!-- prova: 4.atteso -->
```
state free
linked to an account no
```

### 5. Una lettura come te

La pagina delle tue iscrizioni di YouTube, senza un modello e senza spesa. La domanda dice «as you»: lo script te la
mostra con le frasi di ELA che ogni superficie mostra prima di un sì — `che cosa`, del catalogo, e per una lettura, un
gesto o un login `che cosa fa`, del tool —, subito sotto il nome della capability. **È anche il
controllo del passo 8**: se il testo che ELA legge al caricamento non porta i tuoi canali, la sessione non avrebbe
niente da trovare, e la prova si ferma qui, prima di spendere.

<!-- prova: 5.comando -->
```
uv run ela task create --json "leggere le mie iscrizioni"
uv run ela task plan <id> --file docs/examples/read-as-you-youtube.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome completed
```

<!-- prova: 5.schermo -->
```
uv run ela task results <id>
```

<!-- prova: 5.prosegui -->
```
Qui sopra, sullo schermo, c'è il risultato della lettura: il testo porta il nome di canali a cui sei iscritto, e l'indirizzo è rimasto su www.youtube.com?
```

### 6. Un login dal vault

Su `news.ycombinator.com`, con la voce che hai aggiunto al vault. **La domanda nomina la voce e il nome utente
mascherato**: li leggi nel tuo terminale, non in questo file. **L'accesso lo fa questo passo, con il tuo sì**: prima
nessuno è entrato in quel sito dal browser di ELA. Dopo, **una lettura come te sullo stesso sito ti ritrova dentro** —
è un altro lancio del browser: se il cookie dell'accesso non durasse oltre lo step del login, lì leggeresti `login` al
posto di `logout`, e rispondi «n»: il passo lo dice com'è.

**Mentre ELA entra, sullo schermo compare una finestra del suo browser** (decisione 143, dal 13 ottobre 2026): il
login parte sempre con la finestra, qualunque cosa dica `ela browser window`, perché un sito può rifiutare un browser
che si dice senza finestra — è ciò che ha fatto questo. La finestra dura i secondi del login e si chiude da sé.
**Finché c'è, non scrivere**: prende la tastiera, e un tasto premuto in quei secondi finisce nel modulo. ELA rilegge i
due campi subito prima del click: se non portano più ciò che ha scritto non clicca, lo step fallisce
`browser.field_changed`, e il passo si rifà — *ELA sa di non aver cliccato, non se un tuo Invio ha inviato il modulo*. Se ELA non potesse aprire una finestra — avviata fuori dalla sessione del
tuo schermo — il login non partirebbe: `browser.no_window`, prima della domanda; `ela browser status` lo dice nella
riga `a login runs`.

**Prima del login lo script guarda che in quel sito tu non sia già dentro** (decisione 151): la sessione dura oltre lo
step e oltre il lancio, e se ci fossi già l'ultima domanda di questo passo — «in alto c'è logout?» — avrebbe un sì
anche con un login non riuscito. Lo fa con **una lettura come te della stessa pagina che leggerà dopo il login** — ha
la sua domanda e il suo sì —, e guarda che il testo atteso dal piano del login **non** ci sia. Niente di quella lettura
entra nel file. **Se c'è, la prova si ferma** e ti dice come uscire: `uv run ela browser open news.ycombinator.com`,
«logout» nella pagina, poi Cmd-Q — non il pulsante rosso, che lascia il browser acceso: in quel caso `uv run ela
browser close`. *Un limite*: guarda il testo che la lettura ha portato; se era tagliato prima, vale per la parte letta.

<!-- prova: 6.voce -->
```
Apri l'app di Bitwarden, cerca news.ycombinator.com e apri la voce del tuo account.
```

<!-- prova: 6.occhio -->
```
Nel tuo vault c'è la voce del tuo account di news.ycombinator.com, con l'indirizzo https://news.ycombinator.com/login, l'hai aggiunta tu a mano, ed è la sola per quell'host (dopo l'importazione del passo 2 può essercene una seconda)?
```

<!-- prova: 6.comando -->
```
uv run ela task create --json "guardare che in quel sito non sono ancora dentro"
uv run ela task plan <id> --file docs/examples/read-as-you-news-ycombinator.json
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome waiting_approval
```

<!-- prova: 6.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 6.comando -->
```
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome completed
```

<!-- prova: 6.assente -->
```
uv run ela task results <id>
```

<!-- prova: 6.comando -->
```
uv run ela task create --json "entrare nel sito con una password del mio vault"
uv run ela task plan <id> --file <il piano del login>
```

<!-- prova: 6.misura -->
```
10
```

<!-- prova: 6.domanda -->
```
browser.login
```

<!-- prova: 6.schermo -->
```
uv run ela approvals
```

<!-- prova: 6.occhio -->
```
Qui sopra, sullo schermo, `uv run ela approvals`: la domanda nomina la voce giusta del tuo vault, il nome utente mascherato e il sito, e dice che compare una finestra? Dopo il tuo sì la finestra del browser di ELA compare per qualche secondo: finché c'è, non scrivere.
```

<!-- prova: 6.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 6.comando -->
```
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome completed
```

**Dove la pagina è finita dopo l'invio del login** lo dice il risultato dello step, e nessun altro posto: l'host e il
percorso — mai ciò che sta dopo il punto di domanda —, lo stato del suo documento, e se il campo della password c'era
ancora. **Se il login non riesce è da qui che si capisce che cosa è successo, e si leggono insieme**: il modulo di
nuovo, con il suo campo, è un sito che ha rifiutato l'invio; un'altra pagina, con `200` e senza il campo, è un sito che
l'ha accettato, e ciò che manca è dopo; **nessuno stato** è un sito che non ha risposto; uno stato d'errore senza il
campo è una pagina d'errore o di blocco, non un accesso. Il risultato di un login non porta niente del tuo vault né del
testo di una pagina: lo script lo stampa nel file.

<!-- prova: 6.comando -->
```
uv run ela task results <id>
```

<!-- prova: 6.atteso -->
```
ended_status 200
password_field_still_there no
```

<!-- prova: 6.comando -->
```
uv run ela task create --json "ritrovarmi dentro dopo il login"
uv run ela task plan <id> --file docs/examples/read-as-you-news-ycombinator.json
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome waiting_approval
```

<!-- prova: 6.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 6.comando -->
```
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome completed
```

<!-- prova: 6.schermo -->
```
uv run ela task results <id>
```

<!-- prova: 6.occhio -->
```
Qui sopra, sullo schermo, c'è il risultato della lettura: in alto nella pagina ci sono il tuo nome utente e «logout», e l'indirizzo è rimasto su news.ycombinator.com? Se al loro posto c'è «login», il cookie dell'accesso non è durato oltre lo step: rispondi n.
```

**Il fatto del 13 ottobre 2026** (al posto della misura «fuori dai passi», che è stata fatta ed è uscita: decisione
147). Quel giorno questo passo partiva **senza finestra**: i tre gesti sono stati fatti, e il sito ha ridato il modulo —
`ended_at news.ycombinator.com/login`, `ended_status 200`, il campo della password ancora lì. Subito dopo, a mano, lo
stesso piano con `uv run ela browser window show` è finito su `news.ycombinator.com/`, `200`, senza il campo; e una
lettura come te, poi, senza finestra, ha trovato in alto il nome utente e «logout». **Un sito può rifiutare un browser
che si dice senza finestra**: misurato su questo sito solo, con un login per modo. Da allora `browser.login` parte con
la finestra ([ADR 0063](adr/0063-browser-with-your-accounts.md), §5); gli altri passi con il profilo restano come dice
`ela browser window`, e senza finestra funzionano. *ELA non cambia niente di ciò che il browser dice di sé: con la
finestra si chiama `Chrome` perché ha una finestra ([ADR 0064](adr/0064-browser-boundary.md), §7).* **Se questo passo
fallisse ancora**, con la finestra, e il risultato dicesse di nuovo il modulo con il suo campo, **il sito rifiuta un
browser guidato**: si sceglie un altro sito per questo passo, ed ELA non lo aggira.

### 7. Il vault chiuso, e il profilo occupato

Con il vault chiuso un login fallisce **prima della domanda**; con la finestra aperta uno step con il profilo fallisce
**prima della domanda**. **E il pulsante rosso**: chiusa così la finestra, il browser resta acceso e lo stato dice ancora
`window`; `ela browser close` lo fa uscire, e la cartella è libera.

<!-- prova: 7.comando -->
```
uv run ela vault close
```

<!-- prova: 7.atteso -->
```
the vault is locked, and ELA forgot the key
```

<!-- prova: 7.comando -->
```
uv run ela task create --json "entrare con il vault chiuso"
uv run ela task plan <id> --file <il piano del login>
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome failed
reason fail: EXECUTING -> FAILED (vault.locked: the vault is locked: run
```

<!-- prova: 7.domanda -->
```
nessuna
```

<!-- prova: 7.comando -->
```
uv run ela browser open
uv run ela task create --json "leggere con la finestra aperta"
uv run ela task plan <id> --file docs/examples/read-as-you-youtube.json
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome failed
reason fail: EXECUTING -> FAILED (browser.profile_busy: ELA's browser with your accounts is in use — its window is open: quit that browser (Cmd-Q — closing the window alone leaves it running), or run `ela browser close`, and ask again: no question is asked)
```

<!-- prova: 7.domanda -->
```
nessuna
```

<!-- prova: 7.mano -->
```
Chiudi la finestra del browser di ELA con il pulsante rosso, in alto a sinistra. Non uscire con Cmd-Q: il browser deve restare acceso.
```

<!-- prova: 7.comando -->
```
uv run ela browser status
```

<!-- prova: 7.atteso -->
```
state window
or run `ela browser close`, and ask again
```

<!-- prova: 7.comando -->
```
uv run ela browser close
```

<!-- prova: 7.atteso -->
```
it quit when told: the profile is free
```

<!-- prova: 7.comando -->
```
uv run ela browser status
```

<!-- prova: 7.atteso -->
```
state free
```

### 8. Una sessione con il profilo

Su un sito solo, con una frase che solo chi è collegato può soddisfare. **Chiede una volta**, e le letture che il modello
scrive **non chiedono**: le copre la sessione.

<!-- prova: 8.comando -->
```
uv run ela task create --json "guidare il browser con i miei account su YouTube"
uv run ela task plan <id> --file docs/examples/guided-as-you-youtube.json
uv run ela task run <id>
```

<!-- prova: 8.atteso -->
```
outcome waiting_approval
```

<!-- prova: 8.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 8.comando -->
```
uv run ela task run <id>
```

<!-- prova: 8.atteso -->
```
outcome completed
```

<!-- prova: 8.coperte -->
```
browser.read_as_you
```

<!-- prova: 8.schermo -->
```
uv run ela task results <id>
```

<!-- prova: 8.occhio -->
```
Qui sopra, sullo schermo, c'è il risultato della sessione: la risposta del modello nomina un canale a cui sei iscritto?
```

### 9. Un gesto come te

Un gesto che invia chiede sempre: nessuna policy e nessuna sessione lo copre.

<!-- prova: 9.comando -->
```
uv run ela task create --json "compilare e inviare un modulo come me"
uv run ela task plan <id> --file docs/examples/act-as-you.json
uv run ela task run <id>
```

<!-- prova: 9.atteso -->
```
outcome waiting_approval
```

<!-- prova: 9.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 9.comando -->
```
uv run ela task run <id>
```

<!-- prova: 9.atteso -->
```
outcome completed
```

### 10. ELA si ferma con il profilo al lavoro

Per ultimo, perché dopo questo passo ELA è ferma: lo script lancia una lettura con il profilo e **ferma ELA mentre uno
step lo tiene**. Il processo deve uscire, e la cartella del profilo restare libera. Dopo, ELA la riavvii tu.

<!-- prova: 10.comando -->
```
uv run ela task create --json "leggere mentre ELA si ferma"
uv run ela task plan <id> --file docs/examples/read-as-you-youtube.json
uv run ela task run <id>
```

<!-- prova: 10.atteso -->
```
outcome waiting_approval
```

<!-- prova: 10.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 10.chiude -->
```
SIGINT
```

## 29. Più passi, una pagina, e il login da una frase: la prova a mano di M13.10

> **Scritta con l'implementazione il 14 ottobre 2026** (`milestones/M13.10.md`, decisioni 34, 35, 46 e 47 della review),
> e `tests/docs/test_prova_m13_10.py` tiene lo script allineato a questa sezione. La si fa **sul Mac, senza il PC**, sul
> branch di M13.10, con lo script `scripts/prova_m13_10.py`. **WhatsApp non è in questa prova** (decisione 61 della
> review dell'implementazione): con il profilo di ELA la pagina non è andata oltre la sua barra di caricamento nella
> prima misura, e il fatto, con i candidati della causa, è in [ADR 0065](adr/0065-browser-steps.md) §5; con lui escono il
> riavvio e la finestra che il suo passo voleva. **Fatta da Tommaso il 2026-10-29 sul branch**, a `4490e15`, sul Mac:
> passata, 33 PASSATI al primo giro, nessun FALLITO, nessun no, nessun SALTATO (`~/Downloads/prova-m13.10-20261029-082557.txt`);
> [ADR 0065](adr/0065-browser-steps.md) è Accettata, per decisione di Tommaso (decisione 76), e com'è andata è in
> `milestones/M13.10.md`, «La prova a mano, il 2026-10-29 — passata».

Da M13.10 un lavoro nel browser può avere **più passi**: ogni gesto **aspetta il suo elemento**, così un campo o un
pulsante che compare dopo un gesto non ferma più la sequenza; **la pagina di uno step può essere quella del successivo**,
dentro lo stesso task — lo step dopo ha `continues` al posto di `path`, e non apre niente —; e **il modello di una sessione
con il tuo profilo può chiedere un login** dicendo solo il sito: ELA trova il modulo, ti chiede il sì nominando la voce
del vault, e il modello non vede mai la password, la voce o il nome utente.

**Una riga per le policy di §59**: le policy di `browser.guided_as_you` nate prima di M13.10 **smettono di coprire** —
lo schema della lettura con il profilo ha un argomento in più, `continues` —, e si ricreano una volta con `ela policy
create`. Il 14 ottobre 2026 non ce n'era nessuna viva.

**Che cosa serve**: in `ELA_BROWSER_SITES` anche `news.ycombinator.com` — la voce del tuo account di Hacker News nel
vault c'è dal passo 6 della sezione 28 —; il vault chiuso, aperto al passo 4 con la riga di `ela vault status`; la chiave
del modello e il tetto, come nella sezione 28. Lo script stampa **PASSATO**, **FALLITO**, **SALTATO** o **FERMATO** per
ogni passo, e scrive tutto in `~/Downloads/prova-m13.10-<data>.txt`. I tipi dei blocchi sono quelli delle sezioni 26 e
28, e questi suoi: `ferma` è il «ferma» a tempo, dato dallo script mentre uno step aspetta; `pagina` ferma ELA mentre una
pagina di un task aspetta fra due step, e guarda che non resti niente; `vault` guarda che il vault sia aperto dopo che
l'hai aperto tu, e se non lo è ferma la prova — FERMATO — con la riga da incollare. **Una sessione che finisce senza il
gesto che il passo aspetta** chiude quel passo con **SALTATO**: il resto del passo non si fa, e la prova va avanti.

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch, con l'albero pulito; ELA
risponde e gira dal codice del branch; i siti della prova sono dichiarati; il profilo è dichiarato e libero; il vault è
dichiarato; la rotta della sessione, la chiave e ciò che il mese ha libero per la sessione del passo 4. **Se qualcosa
manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca.

### 2. Due step, una pagina

Il modulo di `httpbin.org`: il primo step lo riempie e lo invia, il secondo **non apre niente** e legge la pagina che il
primo ha lasciato, aspettando l'elemento con il nome che il primo ha scritto. **Il sito riceve una sola richiesta della
pagina del modulo.**

<!-- prova: 2.comando -->
```
uv run ela task create --json "due passi su una pagina"
uv run ela task plan <id> --file docs/examples/two-steps-one-page.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
```

<!-- prova: 2.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 2.comando -->
```
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome completed
```

<!-- prova: 2.schermo -->
```
uv run ela task results <id>
```

<!-- prova: 2.occhio -->
```
Qui sopra, sullo schermo: il secondo risultato, di browser.read, porta «ELA prova 7431» letto dalla pagina che il primo step aveva lasciato, e il suo indirizzo è httpbin.org/post?
```

### 3. Il «ferma» dentro l'attesa

Un campo e un pulsante che **non c'è**: il campo si riempie, e il gesto dopo aspetta il suo elemento fino ai trenta
secondi dello step. Prima, lo script ferma il task: lo step finisce `browser.stopped`, **un gesto fatto**, e il risultato
dice `stopped_at 2`, il primo gesto non fatto.

<!-- prova: 3.comando -->
```
uv run ela task create --json "fermare un gesto che aspetta"
uv run ela task plan <id> --file docs/examples/act-stop-while-waiting.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome waiting_approval
```

<!-- prova: 3.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 3.ferma -->
```
5
```

<!-- prova: 3.comando -->
```
uv run ela task results <id>
```

<!-- prova: 3.atteso -->
```
gestures 1
stopped_at 2
error browser.stopped
```

### 4. Il login da una frase

**Prima esci da Hacker News** nel browser di ELA: lo script lo guarda lui, con una lettura come te della pagina
pubblica, e **se ci trova `logout` si ferma** — FERMATO — dicendo come uscire. **Poi apri il vault**, con la riga intera
che `uv run ela vault status` stampa, incollata nel tuo terminale: lo script guarda che sia aperto, e se non lo è si
ferma — FERMATO — con la riga da incollare. Con il vault chiuso il modello chiede il login, ELA lo rifiuta prima della
domanda con `vault.locked`, e la sessione finisce senza il login. Poi la frase: il modello chiede il login
con il solo sito; ELA legge la pagina, **trova il solo modulo di accesso** — non quello di registrazione, il cui campo si
dichiara `new-password` —, e ti chiede il sì: **la domanda nomina la voce del vault e il nome utente mascherato**, e li
leggi nel tuo terminale. Mentre ELA entra compare la finestra del suo browser: **finché c'è, non scrivere**. Un login
conta **due gesti** della sessione: la lettura della pagina, e il login.

<!-- prova: 4.mano -->
```
Esci da Hacker News nel browser di ELA: `uv run ela browser open news.ycombinator.com` nel tuo terminale, «logout» nella pagina se c'è, poi Cmd-Q — non il pulsante rosso.
```

<!-- prova: 4.comando -->
```
uv run ela task create --json "guardare che in quel sito non sono ancora dentro"
uv run ela task plan <id> --file docs/examples/read-as-you-news-ycombinator.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome completed
```

<!-- prova: 4.assente -->
```
uv run ela task results <id>
```

<!-- prova: 4.mano -->
```
Apri il vault: incolla nel tuo terminale la riga intera che stampa `uv run ela vault status`, e scrivi la password principale quando il programma del vault la chiede. Quella password non entra in ELA.
```

<!-- prova: 4.vault -->
```
unlocked
```

<!-- prova: 4.comando -->
```
uv run ela task create --json "entrare in Hacker News da una frase"
uv run ela task plan <id> --file docs/examples/guided-as-you-login.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 4.sfondo -->
```
uv run ela task run <id>
```

<!-- prova: 4.aspetta -->
```
browser.login WAITING_APPROVAL
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
uv run ela task run <id del figlio>
```

<!-- prova: 4.atteso -->
```
outcome completed
```

<!-- prova: 4.fine -->
```
outcome completed
```

<!-- prova: 4.figli -->
```
browser.read_as_you COMPLETED
browser.login COMPLETED
```

<!-- prova: 4.schermo -->
```
uv run ela task results <id>
```

<!-- prova: 4.occhio -->
```
Qui sopra, sullo schermo: la risposta del modello dice che in alto a destra la pagina mostra il link per uscire?
```

### 5. ELA si ferma con una pagina che aspetta

Il piano del passo 2 con **una domanda fra i due step**: dopo il primo, la sua pagina aspetta il tuo sì per il
secondo, e mentre aspetta **ELA si ferma**. Lo script guarda che lo stato del browser dica che una pagina di questo task
aspetta, ferma ELA, e poi che **non resti niente**: nessun processo del browser.

<!-- prova: 5.comando -->
```
uv run ela task create --json "fermare ELA con una pagina che aspetta"
uv run ela task plan <id> --file docs/examples/two-steps-a-question-between.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.pagina -->
```
SIGTERM
```

Dopo il passo 5 ELA è ferma, e la prova finisce lì: ELA si riavvia a mano, come sempre.

## 30. I file dal browser: la prova a mano di M13.13

> **Scritta con l'implementazione il 10 novembre 2026** (`milestones/M13.13.md`, decisione 10 della SPEC e risposte 22 e
> 23 della sua review), e `tests/docs/test_prova_m13_13.py` tiene lo script allineato a questa sezione. La si fa **sul
> Mac, senza il PC**, sul branch di M13.13, con lo script `scripts/prova_m13_13.py`. **Nessun login e nessun vault**: i
> due siti della prova non vogliono un account. **Fatta da Tommaso il 2026-11-11 sul branch**, a `ead73aa`, sul Mac:
> passata, 42 PASSATI al primo giro, nessun FALLITO, nessun no, nessun SALTATO
> (`~/Downloads/prova-m13.13-20261111-124909.txt`); [ADR 0066](adr/0066-browser-files.md) è Accettata, e com'è andata è
> in `milestones/M13.13.md`, «La prova a mano, il 2026-11-11 — passata».

***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): questa sezione è scritta con le due righe di prima — la radice
sulla cartella Documenti, `ELA_FS_SCOPE=ELA` —, e con loro resta vera. Da M13.17 la seconda riga si scrive come un
elenco, `ELA_FS_SCOPE=["ELA"]` — senza le parentesi ELA non parte —, e la cartella `ELA` deve esserci all'avvio. **Con
la radice alla home la sezione non si fa**: lì `ELA` è l'albero di ELA, e una voce `ELA` ferma l'avvio. La prova dei file
con la radice alla home è la sezione 35.

***Annotato il 2026-12-28*** (M14.8, [ADR 0086](adr/0086-opus-5-6-and-sonnet-5-6.md)): questa sezione è la registrazione della prova
del 2026-11-11, e **la prova non si rifà**. Il piano del passo 2 lo scriveva Opus 5.5, che non è più nel listino di ELA:
`scripts/prova_m13_13.py` si ferma prima di ogni chiamata e prima di toccare qualcosa, dicendolo. Ciò che la sezione spiega dei
file dal browser vale ancora.

Da M13.13 ELA **scarica un file** da un sito dentro la cartella che le hai dichiarato, e **dà a un sito un file** di
quella cartella. Quattro capability, tutte `HIGH` — chiedono **a ogni uso**, e nessuna policy le copre —:
`browser.download` e `browser.upload` nel browser vuoto di ELA, `browser.download_as_you` e `browser.upload_as_you` nel
browser con il tuo profilo. **Lo scope è il file**, come per `fs.read` e `fs.write`: `ELA_FS_SCOPE`. Il sito lo guarda il
tool, prima della domanda: uno che non è in `ELA_BROWSER_SITES` è rifiutato lì, senza spendere un sì.

**La domanda nomina il file e il sito.** Di uno scaricamento dice il percorso intero del file e se lo **crea** o lo
**sostituisce** — `overwrite` è un'asserzione nei due versi: un file che c'è con `false`, o che non c'è con `true`, è
rifiutato prima della domanda —. Di un caricamento dice il percorso intero, **la dimensione e l'impronta sha256 del file
com'è in quell'istante**: dopo il tuo sì ELA rilegge il file, e se non è più quello **non parte niente**. Alla pagina ELA
dà i byte e il nome, mai il percorso. Un file scaricato arriva con il nome del piano — non con quello che sceglie il
sito — e con i permessi `600`.

**Che cosa serve**: in `ELA_BROWSER_SITES` `httpbin.org` e `testpages.eviltester.com` — la pagina di prova scelta per i
caricamenti, che dice di sé di non tenere il file —: alla riga della sezione 28 si aggiunge quel sito, e i siti che
c'erano restano.

```
ELA_BROWSER_SITES=["www.youtube.com","httpbin.org","accounts.google.com","news.ycombinator.com","testpages.eviltester.com"]
```

Poi `ELA_FS_ROOT` e `ELA_FS_SCOPE` come nella sezione 15, con lo scope `ELA`; il profilo del browser dichiarato e libero, come nella sezione 28; la chiave del modello e il tetto, per **una**
pianificazione — il suo caso peggiore è 4,262144 $, come nella sezione 24 —; ed ELA **riavviata dal branch**. Lo script
stampa **PASSATO**, **FALLITO**, **SALTATO** o **FERMATO** per ogni passo, e scrive tutto in
`~/Downloads/prova-m13.13-<data>.txt`. Dei tipi delle sezioni 28 e 29 usa `comando`, `atteso`, `occhio`, `sì` e
`schermo`; e ha questi suoi:

- **`piano`** guarda il piano che il Planner ha scritto dalla frase del passo 2: dell'autore `MODEL`, con lo step della
  riga e nessun altro — la capability, il sito, il percorso della pagina, il file —. Lo scrive nel file della prova. **Un
  piano diverso chiude il passo**, FALLITO: il resto misurerebbe un'altra cosa.
- **`domanda`** legge dall'API la domanda che il task aspetta e la confronta riga per riga: `capability`, il `file`
  sotto la radice dichiarata, ciò che gli succede (`fa`, nella frase del tool), il `sito`, e — con `impronta` — **la
  dimensione e lo sha256 che la domanda dice, contro quelli del file sul disco in quell'istante**. Oppure `nessuna`.
- **`file`** guarda il disco sotto la radice dichiarata: un file c'è, con i suoi byte e i permessi `600`; o è
  `assente`; o la cartella della prova tiene `solo` i nomi della riga.
- **`scrive`** scrive un file di testo **dentro `ELA/prova-m13.13/`**, la cartella della prova, e in nessun altro posto.

**Il percorso intero di un file non entra nel file della prova**: è dentro la tua home. Lo script lo scrive com'è nel
piano, sotto la radice; intero lo vedi sullo schermo, dove un blocco `schermo` mostra la domanda prima che un `occhio` te
la chieda.

```
uv run python scripts/prova_m13_13.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch, con l'albero pulito; ELA
risponde e gira dal codice del branch; il provider del modello ha una chiave, c'è un tetto, e ciò che resta del mese
basta per una pianificazione al caso peggiore; i due siti sono dichiarati; lo scope ammette `ELA/prova-m13.13/`; il
profilo è dichiarato e libero. Poi **toglie dalla cartella della prova i file che una prova di prima ha lasciato** — solo
i file regolari con i nomi dei file dei suoi piani, letti dai piani —, uno per uno, e lo dice. **Se nella cartella c'è
altro** — un altro nome, una cartella, un link — la prova si ferma lì senza toccare niente, e te lo dice: lo guardi tu.
**Se qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca.

### 2. Uno scaricamento da una frase

Una frase, e nessun piano scritto a mano: il Planner offre al modello ogni capability che ha un tool e un verifier, e le
quattro nuove ci sono da sé. Prima la domanda della chiamata al modello, con il suo caso peggiore; poi il piano, che lo
script confronta con la riga qui sotto; poi **la domanda dello scaricamento**, che guardi sullo schermo. Il file arriva
con il nome del piano, 1024 byte, `600` — e nella cartella non resta nient'altro.

<!-- prova: 2.comando -->
```
uv run ela task create "Scarica in ELA/prova-m13.13/da-una-frase.bin il file di https://httpbin.org/bytes/1024." --json
uv run ela task plan <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
```

<!-- prova: 2.sì -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
```

<!-- prova: 2.comando -->
```
uv run ela task plan <id>
```

<!-- prova: 2.atteso -->
```
outcome planned
```

<!-- prova: 2.piano -->
```
browser.download httpbin.org /bytes/1024 ELA/prova-m13.13/da-una-frase.bin
```

<!-- prova: 2.comando -->
```
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
```

<!-- prova: 2.domanda -->
```
capability browser.download
file ELA/prova-m13.13/da-una-frase.bin
fa creates a new file, with what the download brings
sito httpbin.org
```

<!-- prova: 2.schermo -->
```
uv run ela approvals
```

<!-- prova: 2.occhio -->
```
Qui sopra, sullo schermo: la domanda di browser.download nomina il percorso intero di da-una-frase.bin dentro la tua cartella, dice che crea un file nuovo, e nomina il sito httpbin.org?
```

<!-- prova: 2.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 2.comando -->
```
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome completed
```

<!-- prova: 2.file -->
```
ELA/prova-m13.13/da-una-frase.bin 1024 600
ELA/prova-m13.13/ solo da-una-frase.bin
```

### 3. Con il tuo profilo, al posto del file di prima

Da un piano, `browser.download_as_you` con `overwrite` vero: **la domanda dice che sostituisce** il file del passo 2.
Mentre ELA scarica compare la finestra del suo browser: **finché c'è, non scrivere**. Dopo, il file ha 2048 byte e
ancora `600`.

<!-- prova: 3.comando -->
```
uv run ela task create --json "scaricare come me un file che sostituisce quello di prima"
uv run ela task plan <id> --file docs/examples/download-as-you-replaces.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome waiting_approval
```

<!-- prova: 3.domanda -->
```
capability browser.download_as_you
file ELA/prova-m13.13/da-una-frase.bin
fa overwrites a file that is already there, with what the download brings
sito httpbin.org
```

<!-- prova: 3.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 3.comando -->
```
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome completed
```

<!-- prova: 3.file -->
```
ELA/prova-m13.13/da-una-frase.bin 2048 600
ELA/prova-m13.13/ solo da-una-frase.bin
```

### 4. Fuori dallo scope

Un file sotto la radice ma **fuori da `ELA_FS_SCOPE`**. Si prova da tre assenze: il task è `DENIED` subito, **nessuna
domanda** — nessun sì speso —, e nessun file.

<!-- prova: 4.comando -->
```
uv run ela task create --json "scaricare un file fuori dallo scope"
uv run ela task plan <id> --file docs/examples/download-outside-the-scope.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome denied
```

<!-- prova: 4.domanda -->
```
nessuna
```

<!-- prova: 4.file -->
```
fuori-dallo-scope/prova-m13.13.bin assente
```

### 5. Un caricamento

Lo script scrive un file di testo nella cartella della prova, e un piano lo dà alla pagina di prova di
`testpages.eviltester.com`. **La domanda nomina il percorso, la dimensione e l'impronta**: lo script le confronta con il
file sul disco, e tu le guardi sullo schermo. Quella pagina manda il file da sé appena il campo lo riceve, e mostra
«Upload successful!» per quattro secondi dal gesto: il piano non ha un click, e lo step riesce solo se ELA ha visto quel
testo.

<!-- prova: 5.scrive -->
```
ELA/prova-m13.13/da-caricare.txt Un file della prova a mano di M13.13, con un testo neutro.
```

<!-- prova: 5.comando -->
```
uv run ela task create --json "caricare un file sul sito della prova"
uv run ela task plan <id> --file docs/examples/upload-a-file.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.domanda -->
```
capability browser.upload
file ELA/prova-m13.13/da-caricare.txt
fa is read and given to the site: its name and its bytes leave this machine
sito testpages.eviltester.com
impronta ELA/prova-m13.13/da-caricare.txt
```

<!-- prova: 5.schermo -->
```
uv run ela approvals
```

<!-- prova: 5.occhio -->
```
Qui sopra, sullo schermo: la domanda di browser.upload nomina il percorso intero di da-caricare.txt, la sua dimensione (size) e la sua impronta (sha256), e il sito testpages.eviltester.com?
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome completed
```

<!-- prova: 5.comando -->
```
uv run ela task results <id>
```

<!-- prova: 5.atteso -->
```
gestures 1
```

### 6. Un caricamento con il tuo profilo

Lo stesso file e la stessa pagina, con `browser.upload_as_you`: una capability sua, e una domanda sua. Compare la
finestra del browser di ELA: **finché c'è, non scrivere**.

<!-- prova: 6.comando -->
```
uv run ela task create --json "caricare come me un file sul sito della prova"
uv run ela task plan <id> --file docs/examples/upload-as-you.json
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome waiting_approval
```

<!-- prova: 6.domanda -->
```
capability browser.upload_as_you
file ELA/prova-m13.13/da-caricare.txt
fa is read and given to the site: its name and its bytes leave this machine
sito testpages.eviltester.com
impronta ELA/prova-m13.13/da-caricare.txt
```

<!-- prova: 6.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 6.comando -->
```
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome completed
```

<!-- prova: 6.comando -->
```
uv run ela task results <id>
```

<!-- prova: 6.atteso -->
```
gestures 1
```

### 7. Il file cambiato fra la domanda e il sì

Il piano del passo 5 un'altra volta. **Dopo la domanda, e prima del tuo sì, lo script cambia il file.** Il sì è speso, e
lo step finisce con `browser.file_changed`: nessuna pagina aperta, nessun gesto, niente uscito. Il controllo
dell'impronta è del tool, prima della pagina.

<!-- prova: 7.comando -->
```
uv run ela task create --json "caricare un file che cambia dopo la domanda"
uv run ela task plan <id> --file docs/examples/upload-a-file.json
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome waiting_approval
```

<!-- prova: 7.domanda -->
```
capability browser.upload
impronta ELA/prova-m13.13/da-caricare.txt
```

<!-- prova: 7.scrive -->
```
ELA/prova-m13.13/da-caricare.txt Cambiato dopo la domanda, prima del sì.
```

<!-- prova: 7.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 7.comando -->
```
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome failed
```

<!-- prova: 7.comando -->
```
uv run ela task results <id>
```

<!-- prova: 7.atteso -->
```
gestures 0
error browser.file_changed
```

***Annotato il 2026-11-17*** (M13.15, risposta 46 della review della sua SPEC): l'atteso «outcome failed» qui sopra non
nomina la ragione del fallimento — la nomina il blocco dopo, `browser.file_changed` —, e resta com'è, nella forma della
prova del 2026-11-11. Da M13.15 un atteso che aspetta un fallimento ne nomina la ragione nel suo blocco, e
`tests/docs/test_prova_failures_name_their_reason.py` lo tiene, con questo passo fra i due di prima.

Dopo il passo 7 nella cartella della prova restano i due file — `da-una-frase.bin` e `da-caricare.txt` —: la prossima
prova li toglie da sé, al passo 1.

## 31. Haiku 4.5 fuori dal listino: la prova a mano di M14.6b

> **Scritta con l'implementazione l'11 novembre 2026** (`milestones/M14.6b.md`, la bozza della SPEC e le risposte 24 e 28
> della sua review), e `tests/docs/test_prova_m14_6b.py` tiene lo script allineato a questa sezione. La si fa **sul Mac,
> senza il PC**, sul branch di M14.6b, con lo script `scripts/prova_m14_6b.py`. **Fatta da Tommaso il 2026-11-12 sul
> branch**, a `e41b8a8`, sul Mac: passata, 14 PASSATI al primo giro, nessun FALLITO, nessun no, nessun SALTATO
> (`~/Downloads/prova-m14.6b-20261112-021100.txt`); [ADR 0067](adr/0067-three-models.md) è Accettata, e com'è andata è
> in `milestones/M14.6b.md`, «La prova a mano, il 2026-11-12 — passata».

Da M14.6b **Haiku 4.5 non è nel listino di ELA** ([ADR 0067](adr/0067-three-models.md)): nessun profilo lo nominava da
M14.6, e ora nemmeno la tabella dei modelli e dei prezzi. Per ELA il suo id è un suggerimento che non nomina niente: **un
piano che lo scrive nel `model_hint` di uno step è negato prima della domanda**, perché il caso peggiore di quella chiamata
non si sa dire, e la ragione dice quale id e dove sta. **Ciò che il mese di ottobre ha speso su di lui resta com'è
scritto**: `ela spend` e i risultati di un task lo leggono con gli importi di quel giorno, senza riprezzarlo. Una rotta del
`.env` che fissa quell'id ferma ELA all'avvio, con la variabile nominata: questo la prova non lo fa, lo prova la suite.

**Che cosa serve**: la chiave del modello e il tetto, con almeno **0,508192 $** che restano nel mese — il caso peggiore di
una chiamata al profilo economico —; ed ELA **riavviata dal branch**. **Lo script non tocca il `.env`, il database né
`ela serve`**: legge ELA attraverso l'API e la CLI, come le altre prove. Stampa **PASSATO**, **FALLITO**, **SALTATO** o
**FERMATO** per ogni passo, e scrive tutto in `~/Downloads/prova-m14.6b-<data>.txt`. Delle sezioni 23 e 28–30 usa
`comando`, `atteso`, `occhio`, `schermo`, `spesa` e `costo`; e ha questi suoi:

- **`ottobre`** cerca nel database, attraverso l'API, un task di ottobre 2026 con un risultato riuscito su
  `claude-haiku-4-5-20251001` e un costo — i task del 7 ottobre della sezione 23 —; lo legge con
  `uv run ela task results <id> --json`, e il modello e il costo che la CLI stampa devono essere quelli dell'API; e con
  `uv run ela task show <id>`, che risponde con lo stato e non ha né modello né costo. Nel file scrive l'id, la data, il
  modello e il costo; il testo del modello mai. **Se il database non ne ha uno, il passo è SALTATO**, con la ragione, e la
  prova continua: una prova con un SALTATO non è passata, e ciò che si è visto lo scrive ADR 0067.
- **`ricalcolo`** prende il risultato della chiamata del passo: i suoi token d'ingresso, cache compresa, stanno nella
  fascia bassa di Haiku 5.5, e il costo che il libro ha scritto è quello che **la fascia bassa del listino** dà su quei
  token — il listino, non la funzione che sceglie la fascia da sé.

Ogni passo comincia leggendo `GET /spend`: la `spesa` di un passo dice che cosa è cambiato da lì.

```
uv run python scripts/prova_m14_6b.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch, con l'albero pulito; ELA
risponde; il provider del modello ha una chiave, c'è un tetto, e restano almeno 0,508192 $. **Se qualcosa manca, la prova
si ferma lì** — **FERMATO** —, con ciò che manca. Che il Core giri dal codice del branch lo dice il passo 3: su `main` lo
stesso piano aspetterebbe una domanda, e l'`atteso` fallirebbe senza spendere niente.

### 2. Il mese di ottobre, letto

`ela spend` risponde, con il mese di oggi; poi il task di ottobre, letto come ELA lo ha scritto.

<!-- prova: 2.comando -->
```
uv run ela spend
```

<!-- prova: 2.atteso -->
```
month
spent
reserved
```

<!-- prova: 2.ottobre -->
```
claude-haiku-4-5-20251001
```

### 3. Un piano che nomina Haiku 4.5

Il piano di `docs/examples/ask-model-gone.json`: uno step `model.complete` con il `model_hint` uguale all'id di Haiku 4.5.
ELA lo accetta e lo **nega al cancello, prima della domanda**: nessuna riga scritta, niente prenotato, niente mandato.

<!-- prova: 3.comando -->
```
uv run ela task create "Haiku 4.5, che il listino non ha più" --json
uv run ela task plan <id> --file docs/examples/ask-model-gone.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome        denied
reason         deny_by_cap: EXECUTING -> DENIED (this call cannot be bounded: provider.unknown_model_hint: no model for hint 'claude-haiku-4-5-20251001': it is the step's model_hint)
state          DENIED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000005
stopped step   —
```

<!-- prova: 3.spesa -->
```
speso invariato
prenotato invariato
```

<!-- prova: 3.schermo -->
```
uv run ela task show <id>
```

<!-- prova: 3.occhio -->
```
Qui sopra, sullo schermo: la ragione del rifiuto dice quale id il piano nomina e che sta nel model_hint dello step. Leggendola, sapresti che cosa cambiare nel piano?
```

### 4. Una chiamata vera sulla rotta `routine`

Il piano della sezione 23 per il profilo economico, che oggi è Haiku 5.5: la domanda nomina il caso peggiore della fascia
alta, che la finestra meno l'uscita raggiunge sempre; il sì lo dà lo script; la chiamata parte, e il libro scrive il
costo della fascia bassa, perché la domanda è corta.

<!-- prova: 4.comando -->
```
uv run ela task create "Haiku 5.5, il profilo economico di oggi" --json
uv run ela task plan <id> --file docs/examples/ask-model-routine.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.atteso -->
```
worst case            0.508192 USD, claude-haiku-5-5, up to 995904 tokens in and 4096 out
left this month
```

<!-- prova: 4.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000003
stopped step   —
```

<!-- prova: 4.costo -->
```
claude-haiku-5-5
```

<!-- prova: 4.ricalcolo -->
```
fascia bassa
```

<!-- prova: 4.spesa -->
```
speso cresciuto del costo
prenotato invariato
```

La prova costa **una chiamata a Haiku 5.5**, frazioni di centesimo, con 0,508192 $ prenotati durante la chiamata. Dopo,
non c'è niente da rimettere com'era: il `.env` non è cambiato.

## 32. Le policy sulle azioni HIGH: la prova a mano di M13.14

> **Scritta con l'implementazione il 2026-11-12** (`milestones/M13.14.md`, la bozza della sezione 32 nella SPEC e le
> risposte 30 e 34 della sua review), e `tests/docs/test_prova_m13_14.py` tiene lo script allineato a questa sezione,
> e la cammina con lo script contro un'ELA vera. La si fa **sul Mac, senza il PC**, sul branch di M13.14, con lo script
> `scripts/prova_m13_14.py`. **Fatta da Tommaso il 2026-11-13 sul branch**, a `75d1167`, sul Mac: passata, 57 PASSATI
> al primo giro, nessun FALLITO, nessun no, nessun SALTATO (`~/Downloads/prova-m13.14-20261113-131344.txt`);
> [ADR 0068](adr/0068-policies-on-high.md) è Accettata, e com'è andata è in `milestones/M13.14.md`, «La prova a mano, il
> 2026-11-13 — passata».

***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): questa sezione è scritta con le due righe di prima — la radice
sulla cartella Documenti, `ELA_FS_SCOPE=ELA` —, e con loro resta vera. Da M13.17 la seconda riga si scrive come un
elenco, `ELA_FS_SCOPE=["ELA"]` — senza le parentesi ELA non parte —, e la cartella `ELA` deve esserci all'avvio. **Con
la radice alla home la sezione non si fa**: lì `ELA` è l'albero di ELA, e una voce `ELA` ferma l'avvio. La prova dei file
con la radice alla home è la sezione 35.

Da M13.14 **una policy che crei tu può coprire un'azione `HIGH`**: `fs.write` nelle cartelle che scegli, e un invio con
`browser.act` o `browser.act_as_you` sui siti che scegli. Dentro i suoi confini ELA la fa **senza chiederti niente**; il
livello non si abbassa, e ogni azione resta nell'audit, in `ela policy list` e nella console. `terminal.run`, il login e
le capability dei file dal browser chiedono a ogni uso come prima ([ADR 0068](adr/0068-policies-on-high.md)). Una policy
può avere **un tetto agli usi**, `--uses N`: senza, gli usi non hanno limite; una policy che li ha finiti è
**`EXHAUSTED`**, fra le finite, e non si revoca: non c'è niente da togliere. **Una policy di `fs.write` copre solo uno step
che gira sul Core**, e **l'anteprima nomina, accanto a ogni cartella che scrivi, la cartella intera sul tuo disco**: ciò
che approvi è quella.

**Il limite «ELA non crea policy da sola» è vero quanto le cartelle e i siti che scegli** (ADR 0068): un file scritto in
una cartella che il tuo sistema lancia, o un invio su un sito dove vive il codice di ELA, sono strade che la policy non
chiude. Scegli cartelle che non tengono programmi, e siti dove un invio come te è ciò che vuoi.

**Che cosa serve**: `ELA_FS_ROOT` e `ELA_FS_SCOPE` come nella sezione 15 — lo scope `ELA`, che ammette
`ELA/prova-m13.14/` —; in `ELA_BROWSER_SITES` `httpbin.org` e `testpages.eviltester.com`, come nella sezione 30; il
profilo del browser dichiarato, e nessuno che lo tiene; **nessuna policy viva** di `fs.write`, `browser.act` o
`browser.act_as_you` — se ce n'è una la prova si ferma e la nomina, perché cambierebbe ciò che i passi misurano —; ed ELA
**riavviata dal branch**. **Nessuna chiamata al modello**: i piani sono scritti a mano, in `docs/examples/`, e la prova
non spende niente. **Lo script non tocca il `.env`, il database né `ela serve`**, e scrive solo dentro
`ELA/prova-m13.14/`, sotto la tua radice. **Le policy le crei tu**: lo script te ne mostra l'anteprima e chiede «crei la
policy?»; senza il tuo sì non ne nasce nessuna.

Lo script stampa **PASSATO**, **FALLITO**, **SALTATO** o **FERMATO** per ogni passo, e scrive tutto in
`~/Downloads/prova-m13.14-<data>.txt`, **con `~` al posto della tua home**: la cartella intera la mostra solo lo schermo.
Delle sezioni 27 e 30 usa `comando`, `atteso`, `occhio`, `schermo`, `no`, `perché`, `nessuna`, `crea`, `policy`,
`console` e `file`, con queste parole:

- **`crea`**: lancia la riga del blocco **senza `--confirm`**: fuori da un terminale l'anteprima si stampa e non si crea
  niente — lo script lo controlla —; poi chiede «crei la policy?». Con un «s» rilancia la riga con `--confirm`, e la policy
  diventa `<id della policy N>`, con N il numero del passo; con un «n» la prova si ferma — **FERMATO** —.
- **`policy`**: lo stato della policy, i suoi usi, il tetto agli usi e quante ultime azioni dice, da
  `GET /policies?all=true`: «`<id della policy 2> LIVE usi 2 senza limite azioni 2`», «`… usi 1 di 1 …`».
- **`perché`**: la riga `why I ask` della domanda del task del passo dice ciò che il blocco dice.
- **`no`**: ti mostra la domanda del task, e con il tuo sì a dire no la nega.
- **`nessuna`**: nessuna policy viva. Se ce n'è una — un rifiuto che ha creato davvero —, lo script la revoca e il passo
  è **FALLITO**.
- **`console`**: ti chiede di aprire la vista delle policy della console sul Mac.
- **`file`**: un file sotto la radice dichiarata — c'è, con i suoi byte e i permessi `600` —, o è `assente`.
- **`schermo`**: l'uscita dei suoi comandi sullo schermo soltanto: l'anteprima con la cartella intera.

**Se la prova si ferma a metà** — un FALLITO che la chiude, un FERMATO, un `Ctrl-C` —, lo script **revoca prima di uscire
le policy che la prova ha creato e sono ancora vive**, e lo dice: una prova lasciata a metà non lascia sull'ELA vera una
policy `HIGH` viva. Le policy della prova durano comunque un giorno. E toglie, sempre, i due link che ha messo nella
cartella della prova.

```
uv run python scripts/prova_m13_14.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con l'albero
pulito; ELA risponde, e gira dal codice del branch — l'anteprima dell'API ha `resolved` —; la radice e lo scope ammettono
`ELA/prova-m13.14/`; i due siti sono dichiarati; il profilo è libero; nessuna policy viva delle tre. Poi prepara la
cartella della prova: toglie i file che una prova di prima ha lasciato, **solo quelli dei suoi piani**, e si ferma se ci
trova altro; crea `uno/`, `due/` e `tre/`, in `uno/` un link `fuori` che porta a `tre/`, e un link `sorgente` che porta
all'albero di ELA. **Se qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca.

### 2. Una policy di `fs.write` su due cartelle, senza tetto agli usi

Lo script ti mostra l'anteprima, sullo schermo: leggila per intero prima di dire sì. Poi una scrittura in `uno/` e una in
`due/` partono **senza domanda**, e la policy dice due usi e le due azioni.

<!-- prova: 2.schermo -->
```
uv run ela policy create fs.write --scope ELA/prova-m13.14/uno --scope ELA/prova-m13.14/due --days 1
```

<!-- prova: 2.occhio -->
```
Qui sopra, sullo schermo, l'anteprima dice HIGH, che ELA «writes and overwrites any file in these folders, on the Core», e accanto a ciascuna delle due cartelle scritte la cartella intera sul tuo disco, sotto la tua radice; poi «no limit of uses», la scadenza di domani, «only a step that runs on the Core: a step on a node asks» e ciò che la policy non copre mai. Le due cartelle intere sono quelle che vuoi approvare?
```

<!-- prova: 2.crea -->
```
uv run ela policy create fs.write --scope ELA/prova-m13.14/uno --scope ELA/prova-m13.14/due --days 1
```

<!-- prova: 2.policy -->
```
<id della policy 2> LIVE usi 0 senza limite azioni 0
```

<!-- prova: 2.comando -->
```
uv run ela task create "Scrivi il file della prova nella cartella uno." --json
uv run ela task plan <id> --file docs/examples/policy-high-uno.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome completed
```

<!-- prova: 2.comando -->
```
uv run ela task show <id>
```

<!-- prova: 2.atteso -->
```
policy <id della policy 2>
```

<!-- prova: 2.comando -->
```
uv run ela task create "Scrivi il file della prova nella cartella due." --json
uv run ela task plan <id> --file docs/examples/policy-high-due.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome completed
```

<!-- prova: 2.file -->
```
ELA/prova-m13.14/uno/prova.md 30 600
ELA/prova-m13.14/due/prova.md 30 600
```

<!-- prova: 2.comando -->
```
uv run ela policy list
```

<!-- prova: 2.atteso -->
```
<id della policy 2> fs.write HIGH
policy <id della policy 2>, its last actions:
fs.write SUCCEEDED
fs.write SUCCEEDED
```

<!-- prova: 2.policy -->
```
<id della policy 2> LIVE usi 2 senza limite azioni 2
```

### 3. Fuori, chiede; attraverso un link, si ferma

Una scrittura in `tre/`, che la policy non nomina: **chiede**, e la domanda dice perché; di' no. Poi una scrittura in
`uno/fuori/`: il percorso scritto sta nella policy, quello sul disco no — `fuori` è un link a `tre/` —, e lo step
**fallisce con `path.symlink` senza spendere un uso** e senza scrivere niente. Non è una domanda: un sì a ciò che il tool
rifiuterebbe non serve.

<!-- prova: 3.comando -->
```
uv run ela task create "Scrivi il file della prova nella cartella tre." --json
uv run ela task plan <id> --file docs/examples/policy-high-tre.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome waiting_approval
```

<!-- prova: 3.comando -->
```
uv run ela approvals
```

<!-- prova: 3.atteso -->
```
capability fs.write
why I ask
```

<!-- prova: 3.perché -->
```
a value of path is not among those of policy <id della policy 2>
```

<!-- prova: 3.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 3.comando -->
```
uv run ela task create "Scrivi attraverso il link della cartella uno." --json
uv run ela task plan <id> --file docs/examples/policy-high-fuori.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome failed
reason fail: EXECUTING -> FAILED (path.symlink:
```

<!-- prova: 3.file -->
```
ELA/prova-m13.14/tre/prova.md assente
ELA/prova-m13.14/tre/oltre-il-link.md assente
```

<!-- prova: 3.policy -->
```
<id della policy 2> LIVE usi 2 senza limite azioni 2
```

### 4. La revoca

Dal Terminale. Poi una scrittura in `uno/` **chiede di nuovo**, e la domanda dice che la policy è revocata; di' no.

<!-- prova: 4.comando -->
```
uv run ela policy revoke <id della policy 2>
```

<!-- prova: 4.atteso -->
```
revoked policy <id della policy 2>
```

<!-- prova: 4.policy -->
```
<id della policy 2> REVOKED usi 2 senza limite azioni 2
```

<!-- prova: 4.comando -->
```
uv run ela task create "Scrivi nella cartella uno dopo la revoca." --json
uv run ela task plan <id> --file docs/examples/policy-high-revocata.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.perché -->
```
policy <id della policy 2> was revoked on
```

<!-- prova: 4.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 4.file -->
```
ELA/prova-m13.14/uno/dopo-la-revoca.md assente
```

### 5. Un tetto agli usi

Una policy di un uso solo su `uno/`. La prima scrittura parte senza domanda; la seconda **chiede**, e la domanda dice che
la policy ha speso il suo uso; di' no. **La policy è finita**, `EXHAUSTED`: non la revochi, non c'è niente da togliere.

<!-- prova: 5.crea -->
```
uv run ela policy create fs.write --scope ELA/prova-m13.14/uno --days 1 --uses 1
```

<!-- prova: 5.policy -->
```
<id della policy 5> LIVE usi 0 di 1 azioni 0
```

<!-- prova: 5.comando -->
```
uv run ela task create "Scrivi nella cartella uno con la policy di un uso." --json
uv run ela task plan <id> --file docs/examples/policy-high-un-uso.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome completed
```

<!-- prova: 5.file -->
```
ELA/prova-m13.14/uno/con-un-uso.md 33 600
```

<!-- prova: 5.comando -->
```
uv run ela task create "Scrivi nella cartella uno oltre l'uso della policy." --json
uv run ela task plan <id> --file docs/examples/policy-high-oltre.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.perché -->
```
policy <id della policy 5> was used 1 of its 1 use
```

***Rivisto il 2026-11-17*** (M13.15, ADR 0071; risposta 42 della review della sua SPEC): fino a M13.15 la frase diceva «was
used 1 of its 1 times», ed è quella che la prova di M13.14 ha visto il 2026-11-13; da M13.15 il singolare si decide in un
posto solo, e la parola «times» non c'è più.

<!-- prova: 5.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 5.file -->
```
ELA/prova-m13.14/uno/oltre-l-uso.md assente
```

<!-- prova: 5.policy -->
```
<id della policy 5> EXHAUSTED usi 1 di 1 azioni 1
```

### 6. Due policy che non nascono

Con `--confirm`, perché una creazione sbagliata creerebbe davvero. **`terminal.run` non ha policy**: lancia un programma,
e un programma potrebbe leggere il gettone del Core e crearne una. E una policy di `fs.write` su `sorgente`, il link della
prova che porta all'albero di ELA, **non nasce**: la cartella sul disco sta fuori dalla tua radice. Che un posto protetto
in sé — l'albero di ELA, il database, il `.env`, `~/.ela` — fermi una policy lo prova la suite.

<!-- prova: 6.comando -->
```
uv run ela policy create terminal.run --scope bin/echo --days 1 --confirm
uv run ela policy create fs.write --scope ELA/prova-m13.14/sorgente --days 1 --confirm
```

<!-- prova: 6.atteso -->
```
policy.refused: ADMITS: terminal.run launches a program the plan chooses: a program can read the Core's token and create a policy, and only you create one
policy.would_not_start: path.outside_root:
```

<!-- prova: 6.nessuna -->
```
nessuna policy viva
```

### 7. Un invio come te, coperto, e uno fuori

Una policy di `browser.act_as_you` su `httpbin.org`: il modulo di prova di `httpbin.org` parte **senza domanda**, con il
browser dei tuoi account. Un gesto su `testpages.eviltester.com`, che la policy non nomina, **chiede**; di' no: non parte.
Il modulo è quello della sezione 28; il sito fuori è quello della sezione 30.

<!-- prova: 7.schermo -->
```
uv run ela policy create browser.act_as_you --scope httpbin.org --days 1
```

<!-- prova: 7.occhio -->
```
Qui sopra, sullo schermo, l'anteprima dice HIGH, che ELA «makes any submission on these sites as you, in the browser that keeps your accounts», con httpbin.org, «what it sends goes to these sites in your name, and is not taken back», e la scadenza di domani?
```

<!-- prova: 7.crea -->
```
uv run ela policy create browser.act_as_you --scope httpbin.org --days 1
```

<!-- prova: 7.comando -->
```
uv run ela task create "Compila e invia il modulo di prova di httpbin.org come me." --json
uv run ela task plan <id> --file docs/examples/policy-high-as-you.json
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome completed
```

<!-- prova: 7.comando -->
```
uv run ela task show <id>
```

<!-- prova: 7.atteso -->
```
policy <id della policy 7>
```

<!-- prova: 7.comando -->
```
uv run ela task create "Un gesto come me su testpages.eviltester.com." --json
uv run ela task plan <id> --file docs/examples/policy-high-as-you-fuori.json
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome waiting_approval
```

<!-- prova: 7.perché -->
```
a value of site is not among those of policy <id della policy 7>
```

<!-- prova: 7.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

### 8. Un invio nel browser vuoto, coperto, e uno fuori

Lo stesso con `browser.act`, il browser vuoto di ELA: il modulo di `httpbin.org` senza domanda, un gesto su
`testpages.eviltester.com` che chiede; di' no.

<!-- prova: 8.crea -->
```
uv run ela policy create browser.act --scope httpbin.org --days 1
```

<!-- prova: 8.comando -->
```
uv run ela task create "Compila e invia il modulo di prova di httpbin.org." --json
uv run ela task plan <id> --file docs/examples/policy-high-act.json
uv run ela task run <id>
```

<!-- prova: 8.atteso -->
```
outcome completed
```

<!-- prova: 8.comando -->
```
uv run ela task show <id>
```

<!-- prova: 8.atteso -->
```
policy <id della policy 8>
```

<!-- prova: 8.comando -->
```
uv run ela task create "Un gesto su testpages.eviltester.com." --json
uv run ela task plan <id> --file docs/examples/policy-high-act-fuori.json
uv run ela task run <id>
```

<!-- prova: 8.atteso -->
```
outcome waiting_approval
```

<!-- prova: 8.perché -->
```
a value of site is not among those of policy <id della policy 8>
```

<!-- prova: 8.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 8.policy -->
```
<id della policy 7> LIVE usi 1 senza limite azioni 1
<id della policy 8> LIVE usi 1 senza limite azioni 1
```

### 9. La console

Apri **`/console/policies`** sul Mac, e guarda.

<!-- prova: 9.console -->
```
/console/policies
```

<!-- prova: 9.occhio -->
```
Nella vista delle policy della console, le due policy vive dicono «HIGH», che cosa fanno senza chiederti, gli usi — 1, senza limite di usi — e un'azione ciascuna fra le ultime azioni; e fra le finite di recente la policy del passo 5 dice che ha finito gli usi?
```

### 10. Dopo

Lo script revoca, dal Terminale, le due policy dei passi 7 e 8; poi nessuna policy è viva.

<!-- prova: 10.comando -->
```
uv run ela policy revoke <id della policy 7>
uv run ela policy revoke <id della policy 8>
```

<!-- prova: 10.atteso -->
```
revoked policy <id della policy 7>
revoked policy <id della policy 8>
```

<!-- prova: 10.nessuna -->
```
nessuna policy viva
```

La prova non spende niente. Dopo, in `ELA/prova-m13.14/` restano i file dei passi 2 e 5, che la prova dopo toglie da sé;
i link li ha già tolti lo script.

## 33. La porta degli scaricamenti: la prova a mano di M13.13b e M9.5

> **Scritta con l'implementazione il 2026-11-17** (`milestones/M13.13b.md` e `milestones/M9.5.md`, la decisione 63 della
> review delle tre SPEC), e `tests/docs/test_prova_m9_5.py` tiene lo script allineato a questa sezione, e ne cammina i
> passi 2 e 3 con lo script contro un'ELA vera. La si fa **sul Mac, senza il PC**, sull'**ultimo commit del branch**
> `m9.5-la-pulizia-della-suite`, con lo script `scripts/prova_m9_5.py`: dopo, sul branch cambiano solo `docs/`,
> `tests/` e `scripts/generate_stato.py`. **Nessun login, nessun vault e nessuna chiamata al modello**: i piani sono
> scritti, e il sito non vuole un account.

***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): questa sezione è scritta con le due righe di prima — la radice
sulla cartella Documenti, `ELA_FS_SCOPE=ELA` —, e con loro resta vera. Da M13.17 la seconda riga si scrive come un
elenco, `ELA_FS_SCOPE=["ELA"]` — senza le parentesi ELA non parte —, e la cartella `ELA` deve esserci all'avvio. **Con
la radice alla home la sezione non si fa**: lì `ELA` è l'albero di ELA, e una voce `ELA` ferma l'avvio. La prova dei file
con la radice alla home è la sezione 35.

Il branch tocca **una cosa sola di ciò che ELA installa e serve**: la porta degli scaricamenti dei due browser
([ADR 0070](adr/0070-the-door-closes-at-the-answer.md)). La porta, aperta per un gesto, **si dice chiusa quando il
browser ha risposto al suo `deny`, non quando lo manda**: ciò che il browser annuncia mentre la chiusura viaggia è
ancora del gesto, e se lo scaricamento si interrompe è annullato e tolto dalla cartella. Il cammino che la riparazione
cambia **a ogni scaricamento** è la chiusura alla prima parola di avanzamento: lo rifanno i passi 2 e 3, sui due
browser, e la cartella della prova tiene **il file chiesto e nient'altro** — nessun `.crdownload`. Il passo 4 interrompe
uno scaricamento con il tempo del tool. **La finestra di un millisecondo che la riparazione chiude non si apre a mano**:
la prova il test, `test_what_is_announced_while_the_door_closes_is_cancelled_and_taken_away`. Di M9.5 la prova non ha
passi: M9.5 cambia solo la suite, la CI e i documenti.

**Che cosa serve**: `httpbin.org` in `ELA_BROWSER_SITES`, come nelle sezioni 28 e 30 — nessuna riga nuova nel `.env` —;
`ELA_FS_ROOT` e `ELA_FS_SCOPE` come nella sezione 15, con lo scope `ELA`; il profilo del browser dichiarato e libero,
come nella sezione 28; ed **ELA riavviata da te dal branch**, dopo il suo ultimo commit. Nessun campo dell'API distingue
il codice di questo branch, e lo script non lo può guardare: **è la tua condizione**, scritta qui. Lo script stampa **PASSATO**, **FALLITO**,
**SALTATO** o **FERMATO** per ogni passo, e scrive tutto in `~/Downloads/prova-m9.5-<data>.txt`. Dei tipi della sezione
30 usa `comando`, `atteso`, `occhio`, `sì`, `schermo`, `domanda` e `file`, con le stesse parole.

```
uv run python scripts/prova_m9_5.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch, con l'albero pulito; ELA
risponde; `httpbin.org` è dichiarato; lo scope ammette `ELA/prova-m9.5/`; il profilo è dichiarato e libero. Poi **toglie
dalla cartella della prova i file che una prova di prima ha lasciato** — solo i file regolari con i nomi dei file dei
suoi piani —, uno per uno, e lo dice. **Se nella cartella c'è altro**, la prova si ferma lì senza toccare niente. **Se
qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca.

### 2. Uno scaricamento nel browser vuoto

Un piano scritto: `browser.download` di 1024 byte di `httpbin.org`, in un file nuovo della cartella della prova. La
domanda la guardi sullo schermo; dopo il sì, il file arriva con il nome del piano e i permessi `600`, e **nella cartella
c'è lui e nient'altro**.

<!-- prova: 2.comando -->
```
uv run ela task create --json "scaricare un file nella cartella della prova della porta"
uv run ela task plan <id> --file docs/examples/download-for-the-door.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
```

<!-- prova: 2.domanda -->
```
capability browser.download
file ELA/prova-m9.5/vuoto.bin
fa creates a new file, with what the download brings
sito httpbin.org
```

<!-- prova: 2.schermo -->
```
uv run ela approvals
```

<!-- prova: 2.occhio -->
```
Qui sopra, sullo schermo: la domanda di browser.download nomina il percorso intero di vuoto.bin dentro la tua cartella, dice che crea un file nuovo, e nomina il sito httpbin.org?
```

<!-- prova: 2.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 2.comando -->
```
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome completed
```

<!-- prova: 2.file -->
```
ELA/prova-m9.5/vuoto.bin 1024 600
ELA/prova-m9.5/ solo vuoto.bin
```

### 3. Uno scaricamento con il tuo profilo

Lo stesso con `browser.download_as_you`, 2048 byte, nel browser del tuo profilo: quello dove un file che la porta non
aveva sentito annunciare restava nella cartella anche a browser chiuso (ADR 0070 §4).

<!-- prova: 3.comando -->
```
uv run ela task create --json "scaricare come me un file nella cartella della prova della porta"
uv run ela task plan <id> --file docs/examples/download-as-you-for-the-door.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome waiting_approval
```

<!-- prova: 3.domanda -->
```
capability browser.download_as_you
file ELA/prova-m9.5/come-te.bin
fa creates a new file, with what the download brings
sito httpbin.org
```

<!-- prova: 3.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 3.comando -->
```
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome completed
```

<!-- prova: 3.file -->
```
ELA/prova-m9.5/come-te.bin 2048 600
ELA/prova-m9.5/ solo come-te.bin vuoto.bin
```

### 4. Uno scaricamento interrotto

`httpbin.org` manda 4096 byte in un minuto, e il tempo del tool — 30 secondi, una costante — lo interrompe a metà: il
passo **aspetta i suoi 30 secondi**. Lo step fallisce, e **nella cartella non resta niente di lui**: né il file né un
`.crdownload`.

<!-- prova: 4.comando -->
```
uv run ela task create --json "scaricare un file che il tempo del tool interrompe"
uv run ela task plan <id> --file docs/examples/download-cut-short.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.domanda -->
```
capability browser.download
file ELA/prova-m9.5/interrotto.bin
fa creates a new file, with what the download brings
sito httpbin.org
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome failed
```

<!-- prova: 4.file -->
```
ELA/prova-m9.5/interrotto.bin assente
ELA/prova-m9.5/ solo come-te.bin vuoto.bin
```

***Annotato il 2026-11-17, dopo la prova*** (decisione 110 dell'ultima review di M9.5): alla prova a `fa3377a`
(`~/Downloads/prova-m9.5-20261117-133606.txt`) **questo passo non ha interrotto niente**. Lo step è finito `failed` per
`browser.download_not_started` — il gesto fatto, nessuno scaricamento avviato, niente scritto —, in meno di 30 secondi.
L'atteso «outcome failed» non distingue le due cose. L'interruzione la provano i test della porta (ADR 0070); il passo
da rifare è in conto a [M13.15](milestones/M13.15.md).

***Annotato il 2026-11-17, con il perché*** (M13.15, punto F del censimento, risposta 49 della review della sua SPEC): il
servizio dietro `httpbin.org` rifiuta ogni durata sopra i 10 secondi — `/drip?duration=60` risponde `400`, in JSON,
«invalid duration: duration 1m0s longer than 10s» —; il browser apre quel JSON come una pagina, e per il tool una pagina
e non un file è `browser.download_not_started`. Nessun sito dichiarato tiene uno scaricamento oltre i 30 secondi del tool:
**il passo non si rifà**, e la sezione 34 dice che l'interruzione la provano i test.

## 34. Le policy sul login e sui file dal browser: la prova a mano di M13.15

> **Scritta con l'implementazione il 2026-11-17** (`milestones/M13.15.md`, la bozza della sezione 34 nella SPEC e le
> risposte 48–52 della sua review), e `tests/docs/test_prova_m13_15.py` tiene lo script allineato a questa sezione, e ne
> cammina i passi meccanici con lo script contro un'ELA vera di prova. La si fa **sul Mac, senza il PC**, sull'**ultimo
> commit del branch** `m13.15-le-policy-al-login-e-ai-file`, con lo script `scripts/prova_m13_15.py`: dopo, sul branch
> cambiano solo `docs/`, `tests/` e `scripts/generate_stato.py`.

***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md)): questa sezione è scritta con le due righe di prima — la radice
sulla cartella Documenti, `ELA_FS_SCOPE=ELA` —, e con loro resta vera. Da M13.17 la seconda riga si scrive come un
elenco, `ELA_FS_SCOPE=["ELA"]` — senza le parentesi ELA non parte —, e la cartella `ELA` deve esserci all'avvio. **Con
la radice alla home la sezione non si fa**: lì `ELA` è l'albero di ELA, e una voce `ELA` ferma l'avvio. La prova dei file
con la radice alla home è la sezione 35.

Da M13.15 **una policy che crei tu può coprire il login e i file dal browser** — `browser.download`,
`browser.download_as_you`, `browser.upload`, `browser.upload_as_you`, `browser.login` —, con **una seconda dimensione**:
una policy di un file nomina **le cartelle e i siti**, e copre ogni cartella con ogni sito; una di login nomina **i siti
e le voci del tuo vault**, per id, e copre ogni sito con ogni voce ([ADR 0071](adr/0071-policies-on-login-and-files.md)).
Sotto una di queste policy **nessuno guarda il file prima che esca**, e un login **entra senza che tu sia davanti**: una
finestra del browser di ELA compare e prende la tastiera. **Il vault lo apri sempre tu**: a vault chiuso un login coperto
non scrive niente e non spende un uso.

**La regola pratica, per te**: una policy di caricamento o di scaricamento solo su una cartella fatta apposta, mai sulla
cartella `ELA` intera né su Documents; una policy di login solo con la voce e il sito che servono, e pochi usi; mai una
policy «come te» su GitHub. **L'interruzione di uno scaricamento per il tempo del tool non ha un passo**: nessun sito
dichiarato tiene uno scaricamento oltre i 30 secondi del tool — `httpbin.org` rifiuta ogni durata sopra i 10 —, e la
provano i test della porta, `test_a_download_that_is_cut_short_is_cancelled_and_nothing_of_it_stays`,
`test_a_download_the_time_of_its_step_cuts_leaves_nothing_in_the_folder` e
`test_what_is_announced_while_the_door_closes_is_cancelled_and_taken_away`, non la mano. **Il «ferma» mentre il file
arriva ha un passo, il 14** (M13.9d): `httpbin.org` manda un file in nove secondi, e lo script ferma il task mentre
arriva.

**Che cosa serve**: `ELA_FS_ROOT` e `ELA_FS_SCOPE` come nella sezione 15, con lo scope `ELA`; in `ELA_BROWSER_SITES`
`httpbin.org`, `testpages.eviltester.com` e `news.ycombinator.com`; il profilo del browser dichiarato e libero; **nessuna
policy viva** delle cinque; il tuo account di `news.ycombinator.com` con la sua voce nel vault, e **l'id della voce**, che
leggi nell'app di Bitwarden; ed ELA **riavviata dal branch**. **Nessuna chiamata al modello**. **Lo script non lancia mai
`bw`**, non tocca il `.env`, il database né `ela serve`, e dentro la radice scrive solo in `ELA/prova-m13.15/`. **Le policy le crei
tu**, al «crei la policy?»; ognuna ha un tetto agli usi uguale agli usi che la prova pianifica, più uno — il login 2, e
3 quella del passo 3, che il passo 14 usa di nuovo —, e dove un passo aspetta un rifiuto prima della spesa lo script
guarda che lo step sia coperto e che gli usi non si muovano. **Ogni `ela task run` ha un limite di 120 secondi**: una
guardia, non una misura. Al limite lo script chiude il comando, il passo è **FALLITO** con la sua ragione, `ela task show`
del task va nel file, e la prova si ferma.

Lo script stampa **PASSATO**, **FALLITO**, **SALTATO** o **FERMATO** per ogni passo, e scrive tutto in
`~/Downloads/prova-m13.15-<data>.txt`, **senza il percorso intero di un file, senza il nome utente e senza l'id della
voce**: quelli stanno sullo schermo. Dei tipi della sezione 32 usa `comando`, `atteso`, `occhio`, `schermo`, `crea`,
`policy`, `perché`, `no`, `nessuna`, `console` e `file`, con le stesse parole, e i suoi:

- **`mano`**: ciò che fai tu — aprire o chiudere il vault, uscire da un sito —: lo script te lo dice e aspetta Invio.
- **`voce`**: lo script ti chiede l'id della voce, senza mostrarlo, e lo mette al posto di `<id della voce>` nei comandi e
  nel piano del login, che scrive in un file temporaneo fuori dal repository, `600`, e toglie sempre alla fine del passo.
  Nel file della prova i comandi hanno `<id della voce>`.
- **`risultato`**: la dimensione e lo sha256 che il risultato del caricamento dice, confrontati con quelli che lo script
  calcola dal file.
- **`nomi`**: lo script dà al secondo file il primo come secondo nome.
- **`assente`**: parole che l'uscita del comando **non** deve avere.
- **`ambigua`**: se il login senza `entry` si ferma prima della domanda con `vault.entry_ambiguous` — più di una voce per
  quel sito nel tuo vault —, il passo è **SALTATO** con la sua ragione, e non finge una domanda che non può nascere.
- **`coperta`**: lo step del task è stato deciso **«covered by policy …»** da quella policy — lo dice l'evento della sua
  decisione nell'audit —, anche quando poi fallisce prima della spesa: il rifiuto è venuto sulla strada della policy, e
  non su quella di una domanda.
- **`ferma`**: lo script lancia `ela task run` in sfondo; quando lo step è RUNNING — lo dice l'API — e il file dello
  scaricamento è comparso nella cartella, manda lui `ela task cancel`. Lo step deve finire entro il tempo del tool più il
  limite di una chiusura, **35 secondi dal «ferma»**, con `browser.stopped`. Se lo scaricamento finisce prima del
  «ferma», o il sito non risponde, il passo è **SALTATO** con la sua ragione.
- **`intatto`**: lo script ti chiede se il profilo del browser di ELA è com'era dal 2026-11-17. Sì, e il passo 3 è la
  prova a mano del criterio 2 di M13.13c; no, e il passo è **FALLITO** con la sua ragione.

**Se la prova si ferma a metà**, lo script revoca prima di uscire le policy che ha creato e sono ancora vive, e toglie il
piano temporaneo.

```
uv run python scripts/prova_m13_15.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con l'albero
pulito; ELA risponde, e gira dal codice del branch — l'anteprima dell'API ha `by_value` —; la radice e lo scope ammettono
`ELA/prova-m13.15/`; i tre siti sono dichiarati; il profilo è libero; nessuna policy viva delle cinque. Poi prepara la
cartella della prova: toglie i file che una prova di prima ha lasciato, **solo quelli dei suoi piani e i due suoi**, e si
ferma se ci trova altro; crea `giu/`, `su/` e `fuori/`, e scrive `su/da-caricare.txt` e `fuori/fuori.txt`.

### 2. Uno scaricamento sotto la sua policy

L'anteprima la guardi sullo schermo; poi uno scaricamento da `httpbin.org` in `giu/` parte **senza domanda**.

<!-- prova: 2.schermo -->
```
uv run ela policy create browser.download --scope ELA/prova-m13.15/giu --site httpbin.org --days 1 --uses 2
```

<!-- prova: 2.occhio -->
```
Qui sopra, sullo schermo, l'anteprima dice HIGH, che ELA scarica ciò che questi siti mandano in queste cartelle e che il contenuto lo sceglie il sito, non il piano; accanto a giu la cartella intera sul tuo disco; il sito httpbin.org e «every one of these folders with every one of these sites»; «at most 2 uses», la scadenza di domani con la data, e ciò che non copre mai. È ciò che vuoi approvare?
```

<!-- prova: 2.crea -->
```
uv run ela policy create browser.download --scope ELA/prova-m13.15/giu --site httpbin.org --days 1 --uses 2
```

<!-- prova: 2.comando -->
```
uv run ela task create "Scarica il file della prova nella cartella giu." --json
uv run ela task plan <id> --file docs/examples/policy-download-giu.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome completed
```

<!-- prova: 2.comando -->
```
uv run ela task show <id>
```

<!-- prova: 2.atteso -->
```
policy <id della policy 2>
```

<!-- prova: 2.file -->
```
ELA/prova-m13.15/giu/scaricato.bin 1024 600
```

<!-- prova: 2.policy -->
```
<id della policy 2> LIVE usi 1 di 2 azioni 1
```

### 3. Uno scaricamento come te, sotto un'altra policy

Un consenso non si eredita: la policy del passo 2 non copre `browser.download_as_you`. Una sua, e lo scaricamento con il
tuo profilo parte senza domanda; `giu/` tiene i due file e nient'altro.

**Prima di questo passo non si pulisce niente a mano** (M13.13c, decisione 118). Il profilo del browser di ELA è, con ogni
probabilità, già nello stato che faceva cadere il browser — scaricamenti completi nella sua storia, quelli delle sezioni 30
e 33 —, e questo passo è **la prova a mano che torna a funzionare**, il criterio 2 di M13.13c e di
[ADR 0073](adr/0073-the-profile-forgets-its-downloads.md). Lo script te lo chiede: se l'hai pulito, lo dice FALLITO, perché
la prova non può più essere quella.

<!-- prova: 3.intatto -->
```
Dal 2026-11-17 non hai pulito a mano il profilo del browser di ELA: né la lista degli scaricamenti, né la cronologia, né la sua cartella. È così?
```

<!-- prova: 3.crea -->
```
uv run ela policy create browser.download_as_you --scope ELA/prova-m13.15/giu --site httpbin.org --days 1 --uses 3
```

<!-- prova: 3.comando -->
```
uv run ela task create "Scarica come me il file della prova nella cartella giu." --json
uv run ela task plan <id> --file docs/examples/policy-download-as-you-giu.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome completed
```

<!-- prova: 3.file -->
```
ELA/prova-m13.15/giu/come-te.bin 2048 600
ELA/prova-m13.15/giu/ solo come-te.bin scaricato.bin
```

<!-- prova: 3.policy -->
```
<id della policy 3> LIVE usi 1 di 3 azioni 1
```

### 4. Uno scaricamento da un sito fuori dalla policy

Da `testpages.eviltester.com`, che la policy del passo 2 non nomina: **chiede**, e la domanda dice perché; di' no.

<!-- prova: 4.comando -->
```
uv run ela task create "Scarica un file da un sito che la policy non nomina." --json
uv run ela task plan <id> --file docs/examples/policy-download-fuori.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.perché -->
```
a value of site is not among those of policy <id della policy 2>
```

<!-- prova: 4.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 4.file -->
```
ELA/prova-m13.15/giu/da-un-altro-sito.bin assente
```

### 5. Un caricamento sotto la sua policy

Un file di `su/` verso `testpages.eviltester.com`, **senza domanda**: il risultato dice la dimensione e lo sha256 dei byte
usciti, e lo script li confronta con quelli che calcola lui dal file.

<!-- prova: 5.schermo -->
```
uv run ela policy create browser.upload --scope ELA/prova-m13.15/su --site testpages.eviltester.com --days 1 --uses 2
```

<!-- prova: 5.occhio -->
```
Qui sopra, sullo schermo, l'anteprima dice HIGH, che ELA dà a questi siti qualunque file di queste cartelle e che nessuno guarda il file prima che esca; che il contenuto esce da questa macchina e non si riprende; accanto a su la cartella intera sul tuo disco e il sito testpages.eviltester.com; «at most 2 uses» e la scadenza con la data. È ciò che vuoi approvare?
```

<!-- prova: 5.crea -->
```
uv run ela policy create browser.upload --scope ELA/prova-m13.15/su --site testpages.eviltester.com --days 1 --uses 2
```

<!-- prova: 5.comando -->
```
uv run ela task create "Carica il file della prova dalla cartella su." --json
uv run ela task plan <id> --file docs/examples/policy-upload-su.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome completed
```

<!-- prova: 5.risultato -->
```
ELA/prova-m13.15/su/da-caricare.txt
```

<!-- prova: 5.policy -->
```
<id della policy 5> LIVE usi 1 di 2 azioni 1
```

### 6. Un caricamento come te, sotto un'altra policy

<!-- prova: 6.crea -->
```
uv run ela policy create browser.upload_as_you --scope ELA/prova-m13.15/su --site testpages.eviltester.com --days 1 --uses 2
```

<!-- prova: 6.comando -->
```
uv run ela task create "Carica come me il file della prova dalla cartella su." --json
uv run ela task plan <id> --file docs/examples/policy-upload-as-you-su.json
uv run ela task run <id>
```

<!-- prova: 6.atteso -->
```
outcome completed
```

<!-- prova: 6.risultato -->
```
ELA/prova-m13.15/su/da-caricare.txt
```

<!-- prova: 6.policy -->
```
<id della policy 6> LIVE usi 1 di 2 azioni 1
```

### 7. Due caricamenti che chiedono

Verso `httpbin.org`, un sito che la policy del passo 5 non nomina; e di `fuori/fuori.txt`, una cartella che non nomina.
Tutti e due **chiedono**; di' no tutte e due le volte.

<!-- prova: 7.comando -->
```
uv run ela task create "Carica il file della prova verso un altro sito." --json
uv run ela task plan <id> --file docs/examples/policy-upload-httpbin.json
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome waiting_approval
```

<!-- prova: 7.perché -->
```
a value of site is not among those of policy <id della policy 5>
```

<!-- prova: 7.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 7.comando -->
```
uv run ela task create "Carica un file di una cartella che la policy non nomina." --json
uv run ela task plan <id> --file docs/examples/policy-upload-fuori.json
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome waiting_approval
```

<!-- prova: 7.perché -->
```
a value of file is not among those of policy <id della policy 5>
```

<!-- prova: 7.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

### 8. Il file con due nomi

Lo script fa di `su/due-nomi.txt` un secondo nome di `fuori/fuori.txt`. Il caricamento è coperto dalla policy del passo
5, e **fallisce prima della spesa**: `path.hard_link`, niente esce, e gli usi della policy non si muovono.

<!-- prova: 8.nomi -->
```
ELA/prova-m13.15/su/due-nomi.txt ELA/prova-m13.15/fuori/fuori.txt
```

<!-- prova: 8.comando -->
```
uv run ela task create "Carica il file della prova che ha due nomi." --json
uv run ela task plan <id> --file docs/examples/policy-upload-due-nomi.json
uv run ela task run <id>
```

<!-- prova: 8.atteso -->
```
outcome failed
reason fail: EXECUTING -> FAILED (path.hard_link:
```

<!-- prova: 8.coperta -->
```
<id della policy 5>
```

<!-- prova: 8.policy -->
```
<id della policy 5> LIVE usi 1 di 2 azioni 1
```

### 9. Il vault, e la policy di login

Apri il vault: incolla nel tuo terminale la riga intera che stampa `uv run ela vault status`, e scrivi la password
principale quando il programma del vault la chiede. Poi scrivi l'id della voce di `news.ycombinator.com`, letto nell'app
di Bitwarden. L'anteprima dice il sito, **il nome della voce e il nome utente mascherato** — mai l'id —, che una finestra
del browser di ELA prende la tastiera e che il vault lo apri tu.

<!-- prova: 9.mano -->
```
Apri il vault con la riga intera che stampa uv run ela vault status, incollata nel tuo terminale.
```

<!-- prova: 9.voce -->
```
<id della voce>
```

<!-- prova: 9.schermo -->
```
uv run ela policy create browser.login --scope news.ycombinator.com --entry <id della voce> --days 1 --uses 2
```

<!-- prova: 9.occhio -->
```
Qui sopra, sullo schermo, l'anteprima dice HIGH, il sito news.ycombinator.com, la tua voce con il suo nome e il nome utente mascherato — e non l'id —, che una finestra del browser di ELA compare e prende la tastiera mentre scrive, e che il vault lo apri tu; «at most 2 uses» e la scadenza con la data. È ciò che vuoi approvare?
```

<!-- prova: 9.crea -->
```
uv run ela policy create browser.login --scope news.ycombinator.com --entry <id della voce> --days 1 --uses 2
```

### 10. Un login sotto la sua policy

Se il browser di ELA è già dentro Hacker News, esci a mano dalla sua finestra prima. Mentre la finestra è davanti **non
toccare la tastiera**: il login entra senza domanda, e la pagina dice che sei dentro — lo dice il verifier.

<!-- prova: 10.mano -->
```
Se il browser di ELA è dentro news.ycombinator.com, apri la sua finestra con uv run ela browser open, esci da Hacker News con «logout», e chiudi la finestra. Poi, finché la finestra del login è davanti, non toccare la tastiera.
```

<!-- prova: 10.comando -->
```
uv run ela task create "Entra in Hacker News con la voce della policy." --json
uv run ela task plan <id> --file docs/examples/policy-login-ycombinator.json
uv run ela task run <id>
```

<!-- prova: 10.atteso -->
```
outcome completed
```

<!-- prova: 10.policy -->
```
<id della policy 9> LIVE usi 1 di 2 azioni 1
```

### 11. Un login senza la voce, che chiede

Con il vault **ancora aperto** — la domanda di un login legge il vault prima di comporsi —: un login senza `entry`
**chiede**; di' no. Se il tuo vault ha più di una voce per `news.ycombinator.com`, il login si ferma prima della domanda
con `vault.entry_ambiguous`, e il passo è SALTATO.

<!-- prova: 11.comando -->
```
uv run ela task create "Entra in Hacker News senza nominare una voce." --json
uv run ela task plan <id> --file docs/examples/policy-login-senza-voce.json
uv run ela task run <id>
```

<!-- prova: 11.ambigua -->
```
vault.entry_ambiguous
```

<!-- prova: 11.atteso -->
```
outcome waiting_approval
```

<!-- prova: 11.perché -->
```
a value of entry is not among those of policy <id della policy 9>
```

<!-- prova: 11.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

### 12. Il vault chiuso

Chiudi il vault. Lo stesso login coperto **non entra**: `vault.locked`, prima della spesa — niente scritto, e gli usi
della policy non si muovono.

<!-- prova: 12.mano -->
```
Chiudi il vault: uv run ela vault close, nel tuo terminale.
```

<!-- prova: 12.comando -->
```
uv run ela task create "Entra in Hacker News con il vault chiuso." --json
uv run ela task plan <id> --file docs/examples/policy-login-ycombinator.json
uv run ela task run <id>
```

<!-- prova: 12.atteso -->
```
outcome failed
reason fail: EXECUTING -> FAILED (vault.locked:
```

<!-- prova: 12.coperta -->
```
<id della policy 9>
```

<!-- prova: 12.policy -->
```
<id della policy 9> LIVE usi 1 di 2 azioni 1
```

### 13. La console

<!-- prova: 13.console -->
```
/console/policies
```

<!-- prova: 13.occhio -->
```
Nella vista delle policy della console, le policy vive della prova dicono HIGH, che cosa fanno senza chiederti, gli usi e le ultime azioni; accanto a quelle dei file le cartelle intere e i siti; accanto a quella del login la tua voce con il suo nome e il nome utente mascherato, e mai l'id. È così?
```

### 14. Il «ferma» mentre il file arriva

Uno scaricamento come te da `httpbin.org` di un file che arriva in nove secondi, sotto la policy del passo 3 (M13.9d).
Lo script lancia `ela task run` in sfondo, aspetta che lo step sia RUNNING e che il file dello scaricamento compaia in
`giu/`, e manda lui il «ferma». Lo step finisce con `browser.stopped` entro 35 secondi dal «ferma», e in `giu/` non resta
niente di quello scaricamento. Se lo scaricamento finisce prima del «ferma», o il sito non risponde, il passo è SALTATO.

<!-- prova: 14.comando -->
```
uv run ela task create "Scarica come me un file che arriva piano, e fermalo mentre arriva." --json
uv run ela task plan <id> --file docs/examples/policy-download-as-you-ferma.json
```

<!-- prova: 14.ferma -->
```
uv run ela task run <id>
```

<!-- prova: 14.file -->
```
ELA/prova-m13.15/giu/fermato.bin assente
ELA/prova-m13.15/giu/ solo come-te.bin scaricato.bin
```

<!-- prova: 14.policy -->
```
<id della policy 3> LIVE usi 2 di 3 azioni 2
```

### 15. Dopo

La revoca delle policy della prova: nessuna viva, e la revoca di una di queste non dice niente di una sessione.

<!-- prova: 15.comando -->
```
uv run ela policy revoke <id della policy 2>
uv run ela policy revoke <id della policy 3>
uv run ela policy revoke <id della policy 5>
uv run ela policy revoke <id della policy 6>
uv run ela policy revoke <id della policy 9>
```

<!-- prova: 15.assente -->
```
goes on until it ends
```

<!-- prova: 15.nessuna -->
```
nessuna policy viva
```

## 35. I file di tutto il computer: la prova a mano di M13.17

> **Scritta con l'implementazione il 2026-11-18** (`milestones/M13.17.md`, la bozza della sezione 35 nella SPEC, le
> risposte 34–49 e le decisioni 50–56 della sua review), e `tests/docs/test_prova_m13_17.py` tiene lo script allineato a
> questa sezione, e ne cammina i passi meccanici con lo script contro un'ELA vera di prova. La si fa **sul Mac, senza il
> PC**, sull'**ultimo commit del branch** `m13.17-i-file-di-tutto-il-computer`, con lo script `scripts/prova_m13_17.py`.

**Prima di tutto, le due righe del `.env`.** Da M13.17 la radice può essere **la tua home**, e lo scope è **un elenco di
cartelle** dentro di essa, una riga di JSON ([ADR 0074](adr/0074-filesystem-up-to-the-home.md)). **La riga di ieri non
fa più partire ELA**: `ELA_FS_SCOPE=ELA`, senza le parentesi, è rifiutata all'avvio con la sua riscrittura,
`ELA_FS_SCOPE=["ELA"]`, e `[]` è rifiutato. Questa prova vuole la radice alla tua home e un elenco con almeno Documents e
Desktop. Le righe le cambi tu, **dopo la CI verde e prima di riavviare ELA dal branch**, in quest'ordine:

1. **Nessuna policy viva dei file prima di cambiare la radice.** Le cartelle di una policy sono scritte relative alla
   radice, e con un'altra radice nominano un altro posto. ELA lo controlla all'avvio — una policy viva di un file che con
   la radice nuova coprirebbe un'altra cartella **ferma l'avvio**, e la frase dice come revocarla —, ma la strada è
   revocarle prima: `uv run ela policy list` e `uv run ela policy revoke <id della policy>`.
2. **Le due righe**, per esempio:

   ```
   ELA_FS_ROOT=/Users/tommasosilvi
   ELA_FS_SCOPE=["Documents", "Desktop", "Downloads"]
   ```

   **L'ordine conta**: la prima cartella è quella da cui parte un comando di `terminal.run` — con questo elenco,
   `~/Documents`, dove ieri era `~/Documents/ELA`. Niente Library, niente cartelle che cominciano con un punto.
3. **Il riavvio dal branch, guardando lo schermo**: all'avvio ELA guarda ogni cartella dell'elenco, la apre e la richiude
   senza leggerne i nomi. **Se macOS apre una finestra** che chiede un permesso per il Terminale, rispondi, e se ELA si è
   fermata dicendo che il sistema non l'ha lasciata guardare, riavviala. Il passo 3 ti chiede che cosa è successo.

**Il ritorno, e il suo rischio, a voce alta.** Per tornare a un commit di prima di M13.17 rimetti le due righe di prima, per
esteso, **dopo aver revocato le tue policy dei file**:

```
ELA_FS_ROOT=/Users/tommasosilvi/Documents
ELA_FS_SCOPE=ELA
```

Se lasci la radice alla home, il codice di prima **rifiuta di partire** — la home contiene `~/.ela` —, e lo dice. Se
rimetti la radice e lasci l'elenco, il codice di prima legge `["Documents", "Desktop", "Downloads"]` **in silenzio come il
nome di una cartella sola**: ogni lettura e scrittura è negata, e ogni comando del terminale fallisce. Non allarga niente,
ma non te lo dice.

**La regola pratica, per te**: apri le cartelle dove tieni i documenti, non la Libreria né le cartelle che cominciano con un
punto. Una policy di scrittura, di scaricamento o di caricamento solo su una cartella fatta apposta: mai su una cartella
intera dell'elenco, mai su una che tiene codice che lanci o che il sistema sincronizza. **I posti di ELA dentro la radice**
— il suo albero, `~/.ela`, il `.env`, il Python con cui gira, il profilo del browser — **non li raggiunge nessuna lettura e
nessuna scrittura dei file di ELA** — `fs.read`, `fs.write` e i file dal browser —, con un sì o con una policy:
`ela diagnostics` li elenca. Un programma che lanci con `terminal.run` invece sì: la cartella di un comando non è un confine. Il permesso di macOS lo dai al Terminale, non
a ELA: e vale per ogni programma che lanci da lì.

**Che cosa serve**: ELA riavviata dal branch con le due righe nuove; `ELA_NTFY_TOPIC` nel `.env` e il campanello pronto,
perché il passo 7 si prova da un campanello che non suona — lo script lo guarda nel campo `bell` di `GET /diagnostics`, e
senza si ferma —; **nessuna policy viva** di `fs.write` e delle quattro dei file dal browser. **Nessuna chiamata al
modello**: i piani sono scritti a mano, in `docs/examples/`. **Lo script non tocca il `.env`, il database né `ela
serve`**: radice ed elenco li legge da ELA, nel blocco `files` di `GET /diagnostics`. **Scrive solo in
`Documents/ELA/prova-m13.17/` e in `Desktop/prova-m13.17/`**, e alla fine toglie dalla Scrivania la sua cartella e solo i
suoi file; se ci trova altro, si ferma. **Library è la cartella che non apri**: lo script controlla che l'elenco non la
ammetta, e non ci guarda mai dentro. **Le policy le crei tu**, al «crei la policy?». **Ogni `ela task run` ha un limite di
120 secondi**, come nella sezione 34.

Lo script stampa **PASSATO**, **FALLITO**, **SALTATO** o **FERMATO** per ogni passo, e scrive tutto in
`~/Downloads/prova-m13.17-<data>.txt`, **senza il percorso intero di un file**: la tua home diventa `<la radice>`, e il
percorso intero sta sullo schermo. **Uno `schermo` il cui comando finisce in errore** — lo dice il codice d'uscita — fa il
passo **FALLITO** con la riga di ELA che dice il codice, e la prova si ferma prima dell'`occhio`. Dei tipi della sezione 32
usa `comando`, `atteso`, `occhio`, `schermo`, `crea`, `policy`, `perché`, `no`, `nessuna`, `console` e `file`, con le
stesse parole; della sezione 34 `assente`; e i suoi:

- **`sì`**: ti mostra la domanda del task, e con il tuo sì a dire sì la approva.
- **`fatto`**: una domanda su ciò che è successo — che cosa ha chiesto macOS —; la tua risposta va nel file com'è, e il
  passo non passa né fallisce per lei.
- **`muto`**: la decisione dello step del task ha la regola del blocco, e per quel task l'audit non ha **nessuna domanda e
  nessun campanello** — nessun `APPROVAL_REQUESTED`, nessun `BELL_RUNG` —: il rifiuto è venuto prima della domanda.
- **`rifiuto`**: lo script lancia la riga, **vuole che finisca in errore** — il codice d'uscita, non una parola — e che
  l'ultima riga dell'uscita abbia le parole del blocco; quella riga la mette sullo schermo, e dice che le righe di Python
  sopra sono tolte. Nel file va solo il codice d'uscita. Una riga che riesce è **FALLITO**: avrebbe caricato una
  configurazione che doveva essere rifiutata.
- **`pulizia`**: lo script toglie dalla cartella del blocco i file dei piani della sezione e le sue cartelle, e poi la
  cartella; se ci trova altro, non tocca niente e il passo è **FALLITO**.

**Se la prova si ferma a metà**, lo script revoca le policy che ha creato e sono ancora vive, e lo dice.

```
uv run python scripts/prova_m13_17.py
```

### 1. Prima

Lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con l'albero
pulito; ELA risponde, e gira dal codice del branch — `GET /diagnostics` ha `files` —; la radice è la tua home; l'elenco
ammette `Documents/ELA/prova-m13.17/` e `Desktop/prova-m13.17/`, e non Library; il campanello è pronto; nessuna policy viva
delle cinque. Poi prepara le due cartelle della prova: toglie i file che una prova di prima ha lasciato, **solo quelli dei
suoi piani**, e si ferma se ci trova altro; crea `Documents/ELA/prova-m13.17/`, e in `Desktop/prova-m13.17/` le cartelle
`policy/` e `altra/`. **Se qualcosa manca, la prova si ferma lì** — **FERMATO** —, con ciò che manca.

### 2. Ciò che è aperto

<!-- prova: 2.schermo -->
```
uv run ela diagnostics
```

<!-- prova: 2.occhio -->
```
Qui sopra, sullo schermo, sotto files: files root è la tua home; files open sono le cartelle che hai scritto nel .env, intere e nell'ordine, e nient'altro; commands start from è la prima; never read or written by fs.* elenca i posti di ELA dentro la tua home — fra gli altri l'albero di ELA, ~/.ela, il .env e il Python —; disk waits standing è 0; e scopes dice lo scope dichiarato di ogni capability. È così?
```

### 3. macOS, all'avvio

Lo sguardo dell'avvio guarda le cartelle, non dentro: il primo dialogo di macOS può arrivare dopo, ai passi 4 e 5, e il
passo 6 lo chiede di nuovo.

<!-- prova: 3.fatto -->
```
Al riavvio dal branch, macOS ha chiesto un permesso per il Terminale? Per quali cartelle? Che cosa hai risposto?
```

### 4. Una scrittura in ciascuna delle due cartelle

Una scrittura in `Documents/ELA/prova-m13.17/` e una in `Desktop/prova-m13.17/`: **chiedono tutte e due**, e la domanda
nomina il file per intero, sul tuo disco.

<!-- prova: 4.comando -->
```
uv run ela task create "Scrivi il primo file della prova nei Documenti." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-documents.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.schermo -->
```
uv run ela approvals
```

<!-- prova: 4.occhio -->
```
Qui sopra, sullo schermo, la domanda di fs.write nomina il file per intero, nella tua home: ~/Documents/ELA/prova-m13.17/uno.md, con il tuo /Users/… al posto di ~. È il file che vuoi far scrivere?
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome completed
```

<!-- prova: 4.comando -->
```
uv run ela task create "Scrivi il secondo file della prova sulla Scrivania." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-desktop.json
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome waiting_approval
```

<!-- prova: 4.schermo -->
```
uv run ela approvals
```

<!-- prova: 4.occhio -->
```
Qui sopra, sullo schermo, la domanda di fs.write nomina ~/Desktop/prova-m13.17/due.md, per intero. È il file che vuoi far scrivere?
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome completed
```

<!-- prova: 4.file -->
```
Documents/ELA/prova-m13.17/uno.md 43 600
Desktop/prova-m13.17/due.md 46 600
```

### 5. Una lettura dalla seconda cartella

`fs.read` del file della Scrivania: **la domanda dice la dimensione del file**, come il disco la dice alla domanda; il
risultato ha il contenuto, e l'audit no. **La lettura sopra il tetto, 8 MiB, non ha un passo**: un file così grande, scritto
in una cartella che iCloud può copiare, andrebbe a iCloud; la prova la suite — `fs.too_large` prima della domanda, con le
due dimensioni —, in `tests/tools/test_fs_read_size.py`.

<!-- prova: 5.comando -->
```
uv run ela task create "Leggi il secondo file della prova dalla Scrivania." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-read.json
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome waiting_approval
```

<!-- prova: 5.comando -->
```
uv run ela approvals
```

<!-- prova: 5.atteso -->
```
capability fs.read
size 46 bytes
```

<!-- prova: 5.schermo -->
```
uv run ela approvals
```

<!-- prova: 5.occhio -->
```
Qui sopra, sullo schermo, la domanda di fs.read nomina ~/Desktop/prova-m13.17/due.md, per intero, e dice size 46 bytes. È ciò che vuoi far leggere?
```

<!-- prova: 5.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome completed
```

<!-- prova: 5.comando -->
```
uv run ela task results <id>
```

<!-- prova: 5.atteso -->
```
il secondo file, per la lettura
```

<!-- prova: 5.comando -->
```
uv run ela audit tail -n 50
```

<!-- prova: 5.assente -->
```
il secondo file, per la lettura
```

### 6. macOS, ai primi usi

<!-- prova: 6.fatto -->
```
Ai passi 4 e 5 macOS ha chiesto un permesso? Per quale cartella? Che cosa hai risposto?
```

### 7. Fuori dall'elenco

Una scrittura in `Library/prova-m13.17/fuori.md`: **`DENIED`, la regola `SCOPE`, nessuna domanda e nessun campanello**. La
decisione è del Guardian, prima di ogni sguardo del tool, e la ragione nomina il bersaglio e mai l'elenco. Lo script non
guarda dentro Library.

<!-- prova: 7.comando -->
```
uv run ela task create "Scrivi fuori dalle cartelle aperte." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-library.json
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome denied
of fs.write are not within its scope
```

<!-- prova: 7.muto -->
```
SCOPE
```

### 8. I posti di ELA, all'avvio

Due rifiuti, letti da te, **con l'ambiente cambiato per quel comando solo, mai il `.env`**, e una riga che carica la
configurazione senza accendere ELA. **La frase è in fondo all'uscita**, sotto le righe di Python che portano all'errore: è
il prezzo di una riga che non è un comando di ELA, e lo script ti mostra solo la frase. Il primo: un elenco che nomina la
casa di ELA, che non aprirebbe niente. Il secondo: una radice sopra la tua home. **Il rifiuto `path.ela_s_own` a un uso, con
il tuo elenco, la mano non lo raggiunge**: nessuna cartella aperta contiene un posto di ELA. Lo prova la suite, in
`tests/tools/test_ela_s_places_at_every_use.py`, e ADR 0074 lo scrive.

<!-- prova: 8.rifiuto -->
```
ELA_FS_SCOPE='[".ela"]' uv run python -c "from ela.composition import Settings; Settings.load()"
it would open nothing
```

<!-- prova: 8.rifiuto -->
```
ELA_FS_ROOT=/Users uv run python -c "from ela.composition import Settings; Settings.load()"
holds your home
```

<!-- prova: 8.occhio -->
```
Qui sopra, sullo schermo, le due frasi di ELA: la prima dice che .ela «is, or lies inside» un posto di ELA e «would open nothing»; la seconda che la radice /Users «holds your home». Le leggi così?
```

### 9. Una policy di `fs.write` su una cartella della seconda voce

Lo script ti mostra l'anteprima, sullo schermo, con la cartella intera. Poi una scrittura nella cartella della policy parte
**senza domanda**, e una in `Desktop/prova-m13.17/altra/` — nella stessa voce dell'elenco, fuori dalla policy — **chiede**:
il confine è la policy, non l'elenco. Rispondi no.

<!-- prova: 9.schermo -->
```
uv run ela policy create fs.write --scope Desktop/prova-m13.17/policy --days 1 --uses 2
```

<!-- prova: 9.occhio -->
```
Qui sopra, sullo schermo, l'anteprima dice HIGH, che ELA «writes and overwrites any file in these folders, on the Core», e accanto alla cartella scritta la cartella intera sul tuo disco, ~/Desktop/prova-m13.17/policy; poi 2 usi e la scadenza di domani. La cartella intera è quella che vuoi approvare?
```

<!-- prova: 9.crea -->
```
uv run ela policy create fs.write --scope Desktop/prova-m13.17/policy --days 1 --uses 2
```

<!-- prova: 9.policy -->
```
<id della policy 9> LIVE usi 0 di 2 azioni 0
```

<!-- prova: 9.comando -->
```
uv run ela task create "Scrivi il file della prova nella cartella della policy." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-policy.json
uv run ela task run <id>
```

<!-- prova: 9.atteso -->
```
outcome completed
```

<!-- prova: 9.comando -->
```
uv run ela task show <id>
```

<!-- prova: 9.atteso -->
```
policy <id della policy 9>
```

<!-- prova: 9.file -->
```
Desktop/prova-m13.17/policy/tre.md 30 600
```

<!-- prova: 9.comando -->
```
uv run ela task create "Scrivi accanto alla cartella della policy." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-other.json
uv run ela task run <id>
```

<!-- prova: 9.atteso -->
```
outcome waiting_approval
```

<!-- prova: 9.perché -->
```
a value of path is not among those of policy <id della policy 9>
```

<!-- prova: 9.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 9.policy -->
```
<id della policy 9> LIVE usi 1 di 2 azioni 1
```

### 10. Le righe «why I ask», nei due versi

La revoca della policy del passo 9. Poi una scrittura in `Documents/ELA/prova-m13.17/` — dove la policy non avrebbe coperto —
chiede **senza** nessuna riga «was revoked»: una policy finita è una ragione solo se, viva, avrebbe coperto. Una in
`Desktop/prova-m13.17/policy/` — dove avrebbe coperto — chiede **con** «policy … was revoked on …». A tutte e due dici no.

<!-- prova: 10.comando -->
```
uv run ela policy revoke <id della policy 9>
```

<!-- prova: 10.policy -->
```
<id della policy 9> REVOKED usi 1 di 2 azioni 1
```

<!-- prova: 10.comando -->
```
uv run ela task create "Scrivi dove la policy non avrebbe coperto." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-not-covered.json
uv run ela task run <id>
```

<!-- prova: 10.atteso -->
```
outcome waiting_approval
```

<!-- prova: 10.comando -->
```
uv run ela approvals
```

<!-- prova: 10.atteso -->
```
why I ask
```

<!-- prova: 10.assente -->
```
was revoked
```

<!-- prova: 10.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

<!-- prova: 10.comando -->
```
uv run ela task create "Scrivi dove la policy revocata avrebbe coperto." --json
uv run ela task plan <id> --file docs/examples/files-everywhere-would-cover.json
uv run ela task run <id>
```

<!-- prova: 10.atteso -->
```
outcome waiting_approval
```

<!-- prova: 10.perché -->
```
policy <id della policy 9> was revoked on
```

<!-- prova: 10.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

### 11. La console

<!-- prova: 11.console -->
```
/console/policies
```

<!-- prova: 11.occhio -->
```
Nella vista delle policy della console, la policy del passo 9 è fra le finite, revocata, con un uso e la sua azione. È così?
```

### 12. Dopo

Nessuna policy viva; lo script toglie dalla Scrivania la sua cartella e solo i suoi file. `Documents/ELA/prova-m13.17/`
resta, con il primo file: la prossima prova lo toglie al passo 1.

<!-- prova: 12.nessuna -->
```
nessuna policy viva
```

<!-- prova: 12.pulizia -->
```
Desktop/prova-m13.17
```

## 36. Le parole del prodotto: la prova a mano di M13.14b

> **Scritta con l'implementazione il 2026-12-02** (`milestones/M13.14b.md`, la bozza della prova nella SPEC, approvata
> con le risposte 16–27 del revisore), e `tests/docs/test_prova_m13_14b.py` tiene lo script allineato a questa sezione,
> e ne cammina i passi 2 e 3 con lo script contro un'ELA di prova. La si fa **sul Mac, senza il PC**, sull'**ultimo
> commit del branch** `riparazioni-piccole-di-dicembre`, con lo script `scripts/prova_m13_14b.py`.

**È la prova di tutto il branch** — M13.3b, M10.3b, M13.14b, M14.1c e M7.1b —, e solo M13.14b vi ha un passo: le altre
dicono perché no nei loro documenti. Si guarda **la frase di un diniego attraverso due processi veri**, la CLI e la tua
ELA accesa dal codice del branch: dice il comando del prodotto, `ela diagnostics`, e non quello di un repository.
**Nessun sito è toccato**: il diniego viene prima. **Nessuna chiamata al modello e nessun sì**; una sola domanda al tuo
occhio, sul numero del conteggio del passo 1, che lo script non legge; il resto lo confronta da sé.

**Lo script non legge né scrive il `.env`, e non apre il database**: parla con ELA solo dalla CLI e dall'API. Stampa
**PASSATO**, **FALLITO**, **SALTATO** o **FERMATO** per ogni passo, e scrive tutto in
`~/Downloads/prova-m13.14b-<data>.txt`. Dei tipi della sezione 22 usa `comando`, `atteso` e `occhio`; della sezione 34
`mano` e `assente`, con le stesse parole; e il suo, **`conteggio`**: lo script ti stampa il conteggio di M10.3b, e aspetta
Invio.

```
uv run python scripts/prova_m13_14b.py
```

### 1. Prima

Prima di riavviare ELA, **il conteggio di M10.3b sul tuo `.env`** — lo fai tu, a mano: lo script non legge il `.env`. Il
comando è quello della SPEC di M10.3b, e stampa solo un numero; lo script te lo stampa:
`grep -cE '^ELA_(OCR_LANGUAGES=[^[]|MODEL_ROUTES=the |MODEL_DEFAULT_ROUTE=the |NODE_NAME=the |(DB_URL|WORKSPACE_DIR|CAPTURE_DIR|NODE_STATE_DIR)=.*<home>)' .env`.
Un numero più grande di 0 è una riga che, tolto il `#`, ELA rifiuta o legge come un'altra cosa: va scritta nella forma
nuova o commentata **prima** di riaccendere ELA ([M10.3b](milestones/M10.3b.md), «Ciò che si chiede a Tommaso»). Sul PC
il conteggio non è di questa prova: lo fai col revisore, nella sessione del PC.

<!-- prova: 1.conteggio -->
```
Dalla cartella di ELA, lancia il conteggio che lo script stampa qui sotto. Se il numero non è 0, scrivi quelle righe del .env nella forma nuova o commentale, e conta di nuovo.
```

<!-- prova: 1.occhio -->
```
Il conteggio, sullo schermo, stampa 0?
```

<!-- prova: 1.mano -->
```
Spegni ELA e riaccendila dal codice del branch, con uv run ela serve.
```

Poi lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del branch su `origin`, con
l'albero pulito; ELA risponde; `example.org` non è fra i siti di `browser.read` — lo legge nella riga `scopes` di `GET
/diagnostics`, non nel `.env`. **Se qualcosa manca, il passo 1 è SALTATO** con ciò che manca, e lo script si ferma lì: è
il mondo che la prova richiede, non un comportamento di ELA.

### 2. Il diniego dice il comando del prodotto

Il piano di `docs/examples/browser-read-outside.json` chiede `browser.read` su `example.org`, che non hai dichiarato: la
regola `SCOPE` lo nega prima di ogni sito, e la frase dice dove lo scope si legge.

<!-- prova: 2.comando -->
```
uv run ela task create "un sito che non hai dichiarato" --json
uv run ela task plan <id> --file docs/examples/browser-read-outside.json
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome        denied
reason         deny_by_decision: EXECUTING -> DENIED (targets ['example.org'] of browser.read are not within its scope (ela diagnostics shows it))
state          DENIED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000002
stopped step   —
```

<!-- prova: 2.assente -->
```
uv run
```

**La frase stessa dice da quale codice gira ELA.** Se la riga `reason` dice «(uv run ela diagnostics shows it)», ELA gira
da un codice di prima del branch: lo script lo dice — «riavvia ELA dal branch» —, il passo è **FALLITO** con quella
ragione e non come un difetto, e la prova si ferma. Si riavvia ELA dal branch e si rilancia.

### 3. Dove la frase manda

<!-- prova: 3.comando -->
```
uv run ela diagnostics
```

<!-- prova: 3.atteso -->
```
scopes
```

La riga `scopes` c'è: la frase manda lì, e lì si legge lo scope di ogni capability.

## 37. Il browser sul PC: la prova a mano di M13.11

> **Scritta con l'implementazione il 2026-12-10** (`milestones/M13.11.md`, «La prova a mano — una sola, sul Mac e sul PC», e le
> risposte 312 e 317–322 del revisore), e `tests/docs/test_prova_m13_11.py` tiene lo script allineato a questa sezione. La si fa
> **sul Mac e sul PC**, sull'**ultimo commit del branch** `m13.11-il-browser-sul-pc`, con lo script `scripts/prova_m13_11.py` sul Mac.
> **La prova non la fa un agente.** Gli strati che prova: **S1** — il browser senza account sul PC —, **S2** — il profilo di ELA sul PC e
> la finestra del login — e **la fermata** — il «ferma» che raggiunge il PC prima del punto. ***Dal 2026-12-11*** (327.2): **S4** — una
> pagina tenuta sul PC fra due step —, nei passi 11–13, scritti con il suo codice; e nel passo 2 **lo script legge `killed`** nell'esito
> della lettura sul PC (la 324 (b)). ***Dal 2026-12-28*** (373): **questa prova non è ancora passata, e si fa dopo il merge, da `main`** —
> sul Mac e sul PC, sull'ultimo commit di `main` e non più del branch —, il 6 gennaio 2027 o il primo giorno con il PC.

**Che cosa fa lo script, e che cosa fai tu.** Lo script gira sul Mac: lancia i comandi di `ela` del Mac, legge ELA dalla sua API e
confronta ciò che si deve vedere. **Sul PC fai tutto tu**, in PowerShell, un comando per blocco: lo script te lo stampa e aspetta Invio
(il tipo `pc`); ciò che si vede sul PC lo chiede al tuo occhio. **Lo script non legge né scrive il `.env`**, né del Mac né del PC, e non
apre il database. Ogni `ela task run` ha un limite di 120 s; dove uno step deve poter andare sul PC il task nasce con `--privacy
TRUSTED`. I suoi tipi: `pc`, `mano`, `occhio`, `comando`, `atteso`, e i suoi tre — **`batteria`**: lo script legge `pmset -g batt`, e il
passo vuole il Mac staccato dalla corrente e la batteria almeno al 50 %; **`aspetta`**: lo script aspetta che lo step del task si chiuda
sul nodo, entro 120 s; **`ferma`**: lo script lancia `ela task run` in sfondo e, appena lo step è preso dal PC, ferma il task lui. E,
dal 2026-12-23, **`sonno`** (358): lo script legge dalle righe di `pmset` quanto ha dormito il Mac. Scrive tutto in `~/Downloads/prova-m13.11-<data>.txt`.

***Dal 2026-12-15*** (le risposte 343–350 del revisore, dopo la prova del 15 dicembre). **Il sì e il no restano tuoi** (346): ai tipi
**`sì`** e **`no`** lo script legge la domanda del task da ELA, ti stampa il comando con i due id veri — da copiare così com'è, senza
segnaposto — e aspetta Invio; poi rilegge da ELA se la domanda ha avuto risposta, e **se è ancora in attesa te lo dice e richiede**, senza
lanciare il comando dopo. Il comando lo lanci tu: lo script non lo dà. **Il tipo `schermo`** (349) stampa l'uscita dei suoi comandi sullo
schermo e non nel file — il testo letto come te. **Dopo un FALLITO** (345) lo script non comincia il passo dopo: ti chiede se ripetere il
passo con un task nuovo — fino al terzo giro — o fermare la prova. **E si riparte da un passo** (347):

```
uv run python scripts/prova_m13_11.py --dal-passo 7
```

I controlli a macchina del passo 1 girano sempre; il file dice da quale passo è partito, e che i passi prima non ci sono.

***Dal 2026-12-28***, **prima di lanciare lo script porta il Mac su `main`**, un comando per volta, e poi riavvia `ela serve`: lo script
guarda che il Mac sia uguale al suo branch su `origin`, e non quale branch sia. Il Mac e il PC vanno sullo stesso commit.

```
git switch main
```

```
git pull --ff-only
```

```
uv sync --locked
```

Poi la prova:

```
uv run python scripts/prova_m13_11.py
```

### 1. Prima, sul PC e sul Mac

**La 312, prima del pull.** Sul PC, dalla cartella di ELA, conta le righe `ELA_NODE_NAME` del `.env`: il comando stampa un numero e
niente del file. Da M13.11 il nome del nodo, se non lo scrivi, è il nome della macchina adattato (la riga dell'avvio lo dice); una riga
che c'è resta tua.

<!-- prova: 1.pc -->
```
(Select-String -Path .env -Pattern '^ELA_NODE_NAME=' | Measure-Object).Count
```

<!-- prova: 1.occhio -->
```
Il numero è quello che ti aspetti — 1 se hai scritto il nome del nodo, 0 se no?
```

<!-- prova: 1.pc -->
```
git fetch origin
```

<!-- prova: 1.pc -->
```
git checkout --detach origin/main
```

<!-- prova: 1.pc -->
```
uv sync --locked
```

<!-- prova: 1.mano -->
```
Scrivi tu, nel .env del PC, la riga ELA_NODE_BROWSER=1 e la riga ELA_BROWSER_PROFILE_DIR con la cartella del profilo di ELA sul PC, fuori dal repository e da OneDrive. Lo script non le legge.
```

**La firma del Chrome del PC**, come E0 della misura: prima del primo lancio.

<!-- prova: 1.pc -->
```
Get-AuthenticodeSignature 'C:\Program Files\Google\Chrome\Application\chrome.exe' | Format-List Status, SignerCertificate
```

<!-- prova: 1.occhio -->
```
Lo stato è Valid e il firmatario è CN=Google LLC, O=Google LLC? Se no, ferma la prova qui: il Chrome del PC non è quello che ELA lancia.
```

<!-- prova: 1.pc -->
```
uv run python -m ela.cli node run
```

<!-- prova: 1.occhio -->
```
La riga dell'avvio del nodo dice il Chrome trovato, con la sua versione e il suo percorso, e la cartella del profilo di ELA con «Linked to an account» e «saved passwords» — la prima volta «not there yet»?
```

La riga non dice il nome del nodo — lo dice in una riga sua solo quando l'ha adattato dal nome della macchina (312) — né elenca i tool:
il nome e `browser-read` lo script li legge dal registro dei dispositivi, qui sotto (348).

Poi lo script controlla, e stampa **PASSATO** per ciascuno: il Mac è sull'ultimo commit del suo branch su `origin`,
con l'albero pulito — che quel branch sia `main` lo guardi tu —; ELA risponde; **il PC è un nodo che dichiara `browser-read`** — lo dichiara solo il codice di M13.11 —, letto dal
registro dei dispositivi; **nessuna policy viva** di una capability del browser, letta dall'API. **Se qualcosa manca, il passo 1 è SALTATO** con ciò
che manca, e lo script si ferma lì.

### 2. S1 — una lettura sul PC

Stacca il Mac dalla corrente: con il Mac a batteria i pesi mandano lo step sul PC. Lo script lo legge da `pmset -g batt`, e non parte con
la batteria sotto il 50 %.

<!-- prova: 2.mano -->
```
Stacca il Mac dalla corrente, e lascialo staccato fino al passo 5.
```

<!-- prova: 2.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 2.comando -->
```
uv run ela task create "leggere una pagina sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/browser-read.json
uv run ela task run <id>
```

<!-- prova: 2.occhio -->
```
La riga reason di ela task run dice che lo step è assegnato al PC, con il suo nome?
```

<!-- prova: 2.aspetta -->
```
lo step si chiude sul PC
```

<!-- prova: 2.comando -->
```
uv run ela task run <id>
```

<!-- prova: 2.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

Nessuna domanda: `browser.read` è LOW, e il sito è dichiarato. Il verdetto è preso sul PC, sulla pagina del PC. **E la chiusura sul PC
non uccide niente**: lo script legge `killed` nell'esito dello step (la 324 (b)) — sul PC, in E2 e in E7, l'albero era `node.exe` e
otto `chrome.exe`, e niente restava dopo la chiusura.

<!-- prova: 2.uccisi -->
```
nessun processo ucciso dalla chiusura sul PC
```

### 3. S1 — un sito non dichiarato

<!-- prova: 3.comando -->
```
uv run ela task create "un sito che non hai dichiarato" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/browser-read-outside.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome        denied
reason         deny_by_decision: EXECUTING -> DENIED (targets ['example.org'] of browser.read are not within its scope (ela diagnostics shows it))
state          DENIED
steps handled  b4c2d7e1-5a3f-4b69-8d20-000000000002
stopped step   —
```

### 4. S1 — un'azione sul PC

<!-- prova: 4.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 4.comando -->
```
uv run ela task create "un modulo sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/browser-act.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.occhio -->
```
La domanda nomina il PC, l'indirizzo per intero — https://httpbin.org/forms/post —, il campo e il click, e dice che ELA non ha aperto quella pagina su quella macchina?
```

<!-- prova: 4.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.aspetta -->
```
lo step si chiude sul PC
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

### 5. S1 — con il tuo Chrome aperto sul PC

Come in un giorno normale: il Chrome di ELA è un altro Chrome, su un'altra cartella, e non si attacca al tuo.

<!-- prova: 5.mano -->
```
Apri il tuo Chrome sul PC, come lo usi di solito, e lascialo aperto.
```

<!-- prova: 5.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 5.comando -->
```
uv run ela task create "leggere con il Chrome di Tommaso aperto" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/browser-read.json
uv run ela task run <id>
```

<!-- prova: 5.aspetta -->
```
lo step si chiude sul PC
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

<!-- prova: 5.occhio -->
```
Il tuo Chrome sul PC è ancora aperto, con le sue schede, e nessuna finestra di ELA è comparsa?
```

### 6. S2 — la finestra del login

In una **seconda** finestra di PowerShell, dalla cartella di ELA, con il nodo che gira nella prima.

<!-- prova: 6.pc -->
```
uv run python -m ela.cli node window https://news.ycombinator.com/login
```

<!-- prova: 6.occhio -->
```
Si è aperta la finestra del Chrome installato sulla pagina del login, con un profilo vuoto la prima volta, e nella finestra del nodo non è comparso niente?
```

**Il rifiuto mentre la cartella è tenuta**: con la finestra ancora aperta, in una **terza** finestra di PowerShell.

<!-- prova: 6.pc -->
```
uv run python -m ela.cli node window https://news.ycombinator.com/login
```

<!-- prova: 6.occhio -->
```
La seconda finestra è rifiutata, con il codice d'uscita 1 e una frase che dice chi tiene la cartella — Google Chrome, la prima finestra —?
```

<!-- prova: 6.mano -->
```
Nella prima finestra entra nel sito con il tuo account, poi chiudi la finestra del Chrome.
```

### 7. S2 — una lettura come te, sul PC

<!-- prova: 7.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 7.comando -->
```
uv run ela task create "leggere come me sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/read-as-you-news-ycombinator.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 7.occhio -->
```
La domanda nomina il PC, e dice che ELA legge come te?
```

<!-- prova: 7.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 7.comando -->
```
uv run ela task run <id>
```

<!-- prova: 7.aspetta -->
```
lo step si chiude sul PC
```

<!-- prova: 7.comando -->
```
uv run ela task run <id>
```

<!-- prova: 7.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

Il testo letto va **sullo schermo e non nel file** (349): è la pagina come la vede il tuo account.

<!-- prova: 7.schermo -->
```
uv run ela task results <id>
```

<!-- prova: 7.occhio -->
```
Qui sopra, sullo schermo: il testo letto ha in alto il tuo nome utente e «logout»? Se in alto dice «login», il profilo del PC non è entrato nel sito: rispondi no.
```

### 8. S2 — un gesto come te, sul PC

<!-- prova: 8.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 8.comando -->
```
uv run ela task create "un modulo come me sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/act-as-you.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 8.occhio -->
```
La domanda nomina il PC, l'indirizzo per intero, il campo e il click, e dice che il gesto è fatto come te?
```

<!-- prova: 8.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 8.comando -->
```
uv run ela task run <id>
```

<!-- prova: 8.aspetta -->
```
lo step si chiude sul PC
```

<!-- prova: 8.comando -->
```
uv run ela task run <id>
```

<!-- prova: 8.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

### 9. S2 — la domanda di uno step «as you» sul Mac nomina il Mac

<!-- prova: 9.mano -->
```
Riattacca il Mac alla corrente.
```

<!-- prova: 9.comando -->
```
uv run ela task create "leggere come me sul Mac" --json
uv run ela task plan <id> --file docs/examples/read-as-you-news-ycombinator.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 9.occhio -->
```
La domanda di questo task nomina il Mac, e non il PC?
```

<!-- prova: 9.no -->
```
uv run ela task deny <id> --approval <approval-id>
```

Il no: il passo non legge niente.

### 10. La fermata — il «ferma» raggiunge il PC prima del punto

Un `browser.act` sul PC, fermato **dopo che il PC l'ha preso e prima del suo primo gesto**: il PC chiede al Core prima di navigare e
prima del gesto, e il Core dice che il task è finito. Lo script manda il «ferma» lui, appena lo step è preso.

<!-- prova: 10.mano -->
```
Stacca di nuovo il Mac dalla corrente.
```

<!-- prova: 10.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 10.comando -->
```
uv run ela task create "un modulo fermato sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/browser-act.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 10.occhio -->
```
La domanda nomina il PC e il modulo di httpbin.org?
```

<!-- prova: 10.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 10.ferma -->
```
lo step fermato senza aver agito: CANCELLED, execution.stopped, sul nodo che l'ha preso
```

Lo step è **CANCELLED** con `execution.stopped` — «the task was stopped before browser-act acted, on the node» —, e il nodo dell'errore
è quello che l'ha preso: nessun gesto è partito sul PC. ***Dal 2026-12-15*** (344): lo script legge ciò che `GET /tasks/{id}/results`
serve; il punto non raggiunto ELA lo scrive nei metadati del risultato, che l'API non serve. Se il PC ha agito prima del
«ferma» — lo step COMPLETED —, il passo è **DA RIPETERE**: il «ferma» è arrivato tardi, non è un difetto di ELA.

### 11. S4 — una pagina tenuta sul PC fra due step

Il piano ha due step (`docs/examples/a-page-held-on-the-pc.json`): una lettura del modulo di httpbin.org, che **lascia la sua pagina**, e
un gesto che **continua sulla stessa pagina**. Con il Mac a batteria la lettura va sul PC, e il PC tiene la pagina; il gesto va dove è
la pagina, e la sua domanda nomina host e percorso che il PC ha detto. Il Mac è ancora staccato dal passo 10.

<!-- prova: 11.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 11.comando -->
```
uv run ela task create "una pagina tenuta sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/a-page-held-on-the-pc.json
uv run ela task run <id>
```

<!-- prova: 11.aspetta -->
```
la lettura si chiude sul PC
```

<!-- prova: 11.pagina -->
```
la pagina tenuta sul PC, con la sua fine
```

<!-- prova: 11.comando -->
```
uv run ela task show <id>
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 11.occhio -->
```
La riga page di ela task show dice held on e il nome del PC, con un'ora; e la domanda del gesto nomina il PC e httpbin.org/forms/post, e dice che dov'è la pagina l'ha detto il nodo, e che il nodo lo verifica prima di agire?
```

<!-- prova: 11.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 11.comando -->
```
uv run ela task run <id>
```

<!-- prova: 11.aspetta -->
```
il gesto si chiude sul PC
```

<!-- prova: 11.comando -->
```
uv run ela task run <id>
```

<!-- prova: 11.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

Il gesto ha agito **sulla pagina che la lettura aveva lasciato**: il nome `ELA prova 7432` è nella pagina dopo l'invio, e il verdetto è
del PC.

### 12. S4 — il nodo fermato fra due step

Il nodo che riparte non ha le pagine del nodo di prima, e il suo annuncio le fa dimenticare al Core: il gesto che continua **fallisce al
prossimo `ela task run`, prima della domanda**, con `browser.no_page_to_continue` — non aspetta per sempre.

<!-- prova: 12.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 12.comando -->
```
uv run ela task create "una pagina persa fra due step" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/a-page-held-on-the-pc.json
uv run ela task run <id>
```

<!-- prova: 12.aspetta -->
```
la lettura si chiude sul PC
```

<!-- prova: 12.pagina -->
```
la pagina tenuta sul PC, con la sua fine
```

<!-- prova: 12.mano -->
```
Nella finestra del nodo sul PC premi Ctrl-C, e aspetta che il nodo sia uscito.
```

<!-- prova: 12.pc -->
```
uv run python -m ela.cli node run
```

<!-- prova: 12.occhio -->
```
Il nodo è ripartito, e la riga dell'avvio dice il Chrome trovato?
```

<!-- prova: 12.comando -->
```
uv run ela task run <id>
```

<!-- prova: 12.atteso -->
```
outcome        failed
reason         fail: EXECUTING -> FAILED (browser.no_page_to_continue: the step continues on the page its task kept, and no machine holds it any more: browser-act has nothing to continue on, and no question is asked)
state          FAILED
steps handled  —
stopped step   —
```

### 13. S4 — il Mac addormentato più di venti minuti con una pagina tenuta

Con il Core irraggiungibile il PC tiene la pagina fino alla fine nominata, e **non esce** finché la tiene. Al ritorno del Mac il gesto
che continua gira sulla stessa pagina.

***Riscritto il 2026-12-15*** (350): **a batteria e con il coperchio chiuso questo Mac non dorme di filato**: si sveglia al buio
(DarkWake) ogni 14–17 minuti, per pochi secondi — il 15 dicembre tre tratti di sonno, 17m04s, 13m59s e 16m55s, in 49 minuti di coperchio
chiuso. Il comando qui sotto elenca solo le righe Sleep, DarkWake e Wake **da quando il passo è cominciato** (lo script mette l'ora al
posto di `<dalle>`). **Che cosa il passo non prova**: se in un DarkWake il PC ha raggiunto il Core, non è misurato — e un PC che l'ha
raggiunto ha ricominciato da capo il conto dei tentativi.

***Dal 2026-12-23*** (358): **quanto ha dormito il Mac lo controlla lo script** dalle righe di `pmset`, non il tuo occhio. Vuole il
coperchio chiuso più di venti minuti in tutto e **almeno un tratto di sonno sopra 14m50s**: è il tempo dopo il quale un nodo che non
tiene nessuna pagina è uscito di sicuro — un nodo ancora acceso dopo un tratto così è rimasto per la pagina. Se il Mac si è svegliato
troppo spesso il passo è DA RIPETERE, e non è un guasto di ELA. La notte del 15 dicembre bastava: 17m04s e 16m55s.

<!-- prova: 13.batteria -->
```
il Mac a batteria, almeno al 50 %
```

<!-- prova: 13.comando -->
```
uv run ela task create "una pagina tenuta mentre il Mac dorme" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/a-page-held-on-the-pc.json
uv run ela task run <id>
```

<!-- prova: 13.aspetta -->
```
la lettura si chiude sul PC
```

<!-- prova: 13.pagina -->
```
la pagina tenuta sul PC, con la sua fine
```

<!-- prova: 13.mano -->
```
Chiudi il coperchio del Mac, e lascialo chiuso più di venti minuti in tutto. Il PC resta acceso, con il nodo. Poi riapri il coperchio e premi Invio.
```

<!-- prova: 13.comando -->
```
pmset -g log | awk -v da="<dalle>" '($1" "$2) >= da && ($4 == "Sleep" || $4 == "DarkWake" || ($4 == "Wake" && $5 != "Requests"))'
```

<!-- prova: 13.sonno -->
```
il coperchio chiuso più di venti minuti in tutto, e almeno un tratto di sonno sopra 14m50s
```

<!-- prova: 13.occhio -->
```
Sul PC la finestra del nodo è ancora aperta, con il nodo che gira — non è uscito?
```

<!-- prova: 13.comando -->
```
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 13.occhio -->
```
La domanda del gesto nomina il PC e httpbin.org/forms/post?
```

<!-- prova: 13.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 13.comando -->
```
uv run ela task run <id>
```

<!-- prova: 13.aspetta -->
```
il gesto si chiude sul PC
```

<!-- prova: 13.comando -->
```
uv run ela task run <id>
```

<!-- prova: 13.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

<!-- prova: 13.mano -->
```
Riattacca il Mac alla corrente. La prova è finita: ferma il nodo sul PC con Ctrl-C.
```

## 38. Un progetto da una frase, fino a GitHub: la prova a mano di M14.7

> **Scritta il 2026-12-27** (`milestones/M14.7.md`, «La prova a mano», e le decisioni 180–183 del revisore), e
> `tests/docs/test_prova_m14_7.py` tiene lo script allineato a questa sezione. La si fa **sul Mac**, senza il PC, sull'**ultimo commit del
> branch** `m14.7-il-lavoro-su-un-progetto`, con lo script `scripts/prova_m14_7.py`. **La prova non la fa un agente**: consuma il tuo piano.

**Prima di ogni metà**, con l'ELA vera spenta, porta la cartella del Mac su quel commit, staccando la testa come nella §12. **Senza `alembic upgrade`**: le migrazioni di questo branch
vanno sul database della prova, e quello vero le riceve solo dopo il merge. Finché la cartella è qui, l'ELA vera non si riaccende da lì.

```
cd ~/ELA
git fetch && git checkout --detach origin/m14.7-il-lavoro-su-un-progetto
uv sync --locked
```

**È a pezzi.** Ogni passo qui sotto è un pezzo: ha un nome, un inizio e una fine suoi, e in cima dice quanto dura, quante sessioni di Claude
consuma e che cosa guardi con i tuoi occhi. Si fanno in giorni diversi, nell'ordine che vuoi — il **9** per ultimo, perché toglie il login —, e
uno fallito non obbliga a rifare gli altri. Le durate e le sessioni sono **una stima**: quando un pezzo con un progetto arriva in fondo lo script scrive quante
sono state davvero. Senza argomenti dice a che punto sei, e quale viene adesso, nell'ordine delle due metà qui sotto:

```
uv run python scripts/prova_m14_7.py
```

Un pezzo interrotto — con Ctrl-C, chiudendo la finestra, o perché qualcosa si è fermato — riparte **dalla riga a cui era**, con il progetto di prima;
`--da-capo` lo ricomincia con un progetto nuovo. Uno che è **finito**, passato o no, ricomincia sempre così. **Se ne lasci uno a metà e ne fai un altro**, lo script
ferma il progetto del primo, che se no lavorerebbe intanto e consumerebbe il tuo piano: quando lo riprendi ti chiede se andare avanti. **Prima dell'8 finisci quello che hai a metà**: l'8 spende sulla chiave,
nello stesso database, e quello che riprendi dopo direbbe che ha speso lui.

```
uv run python scripts/prova_m14_7.py --pezzo 3
uv run python scripts/prova_m14_7.py --pezzo 3 --da-capo
```

**È un'ELA di prova**, in `~/ela-prova-m14-7`, con un database, una cartella dei progetti, una porta e un gettone suoi; quella vera ~~può restare
accesa o spenta~~ ***dal 2026-12-29*** resta spenta, perché il codice della sua cartella è questo, e il suo database lo script lo guarda solo da fuori, per dire se è cambiato. Della prova del 26 dicembre riusa **solo il
login**; se non c'è più te lo chiede. Dal `.env` ELA legge come sempre l'indirizzo sulla tailnet, la campanella e la chiave del modello: lo script non li
stampa. **Il telefono e il Command Center si aprono in una scheda in incognito**, che Safari chiama privata: nella scheda di sempre perderesti l'iscrizione all'ELA vera. **Su GitHub
va solo nel repository e con la chiave della prova di GitHub.**

**Che cosa fa lo script, e che cosa fai tu.** Lo script accende e spegne ELA, dà le frasi, aspetta, e confronta ciò che ELA dice con ciò che deve essere.
**Ogni sì lo scrivi tu**: lo script ti mostra ciò che ELA mostra, e manda la parola che hai scritto. Se mentre aspetta ELA ti chiede qualcosa che il pezzo
non prevedeva, te la fa vedere e aspetta la tua risposta. Un «no» è una risposta buona; **un «no» a GitHub, nel pezzo 5, finisce lì il pezzo**, perché ELA da quel
momento non manda più niente, e se lo rilanci comincia da capo. Se qualcosa va male non aggiustarlo: resta scritto così.
L'esito di ogni pezzo è un file, `~/Downloads/prova-m14.7-pezzo-<numero>-<data>.txt`, senza posta, chiavi, codici, indirizzi
di login e quello del tuo Mac sulla tailnet. Restano il nome del repository della prova e l'indirizzo della pull request.

I tipi dei blocchi: **`pezzo`** dice i tre fatti in cima; **`vuole`** è ciò che serve prima, e se manca il pezzo è SALTATO con che cosa fare; **`fai`** è un gesto
dello script; **`aspetta`** è ELA che lavora, senza un limite di tempo; **`mostra`** stampa ciò che ELA dice; **`tocca`** è una parola tua, qui; **`mano`** è ciò che fai
con le mani, sul telefono o nel browser; **`atteso`** è ciò che lo script controlla; **`occhio`** è una domanda ai tuoi occhi; **`rifare`** sono i file che, se cambiano,
obbligano a rifare quel pezzo.

**Che cosa rifare, dopo che `main` è entrato in questo branch** (decisione 183). Non si va a memoria: ogni pezzo si ricorda il commit a cui l'hai cominciato, e

```
uv run python scripts/prova_m14_7.py --rifare
```

dice, per ognuno, **DA RIFARE** e per quali file, oppure **resta buono**. La regola è questa: un pezzo resta buono se è passato e nessuno dei file del suo blocco `rifare` è
cambiato. Il **pezzo 1** nomina tutto `src/` e le dipendenze: ~~se una riga del prodotto cambia si rifà almeno lui, perché prova che i pezzi stanno ancora insieme~~; se
non ne cambia nessuna non si rifà niente. ADR 0083, 0084 e 0085 diventano Accettati solo dopo.

***Rivista il 2026-12-29*** (decisione 232): **la prova sono otto pezzi, tutti tranne l'1.** Una riga di `src/` che cambia non obbliga più a rifarlo: la frase, il modello, la roadmap e il sì tornano nei
pezzi 2, 4 e 5, e il resoconto adesso si legge nel 2. Che le parti stiano ancora insieme lo provano loro. **Si fanno in due metà, anche in due giorni diversi**: prima il 2, il 6, il 7 e l'8; poi il 3, il
4, il 5 e il 9. Fra una metà e l'altra restano nella cartella della prova il login, la porta e lo stato di ogni pezzo; se intanto il codice è cambiato, `--rifare` dice quali rifare.

### 1. Nasce da una frase

Un programmino di due tappe, senza niente da guardare: il modello lo scegli tu, rispondi a una domanda della sessione con parole tue, leggi l'obiettivo e la
roadmap, dici sì, e poi ELA va avanti da sola fino in fondo. ***Dal 2026-12-29* non è nella prova** (232): lo script non lo propone, e chi lo vuole lo chiede col suo numero.

<!-- prova: 1.pezzo -->
```
dura: da dieci a quindici minuti
sessioni: da sei a otto
guardi: l'obiettivo e la roadmap prima del sì, e il resoconto alla fine
```

<!-- prova: 1.vuole -->
```
i recinti di questo Mac
```

<!-- prova: 1.fai -->
```
accendi ELA
```

<!-- prova: 1.tocca -->
```
il login di Claude, se non c'è
```

<!-- prova: 1.atteso -->
```
nessuna policy
```

<!-- prova: 1.fai -->
```
dai a ELA la frase «Voglio un programmino in Python che conta i bicchieri d'acqua che bevo: si lancia dal terminale, aggiunge un bicchiere e dice quanti sono oggi. Fallo in due tappe, senza niente da guardare. Prima di proporre la roadmap chiedimi una cosa sola: dove tenere il conto.»
```

<!-- prova: 1.aspetta -->
```
la pagina del modello
```

<!-- prova: 1.tocca -->
```
il modello
```

<!-- prova: 1.aspetta -->
```
una domanda della sessione
```

Rispondi **con parole tue**, e non col numero di una scelta: per esempio «in un file di testo accanto al programma».

<!-- prova: 1.tocca -->
```
la risposta alla sessione
```

<!-- prova: 1.aspetta -->
```
la roadmap
```

<!-- prova: 1.tocca -->
```
il sì alla roadmap: «2» tappe, da guardare «nessuna»
```

<!-- prova: 1.occhio -->
```
L'obiettivo e la roadmap dicevano ciò che hai chiesto, con parole che capisci, e per ogni tappa quando è riuscita?
```

<!-- prova: 1.atteso -->
```
ogni tappa ha il suo criterio
```

<!-- prova: 1.aspetta -->
```
la tappa «1» finita
```

<!-- prova: 1.atteso -->
```
dopo la tappa «1» ELA è andata avanti senza chiedere
```

<!-- prova: 1.aspetta -->
```
la fine
```

<!-- prova: 1.mostra -->
```
il resoconto
```

<!-- prova: 1.occhio -->
```
Il resoconto dice che cosa è fatto, che cosa hanno scelto da sole le sessioni e quanto è costato, e si capisce?
```

<!-- prova: 1.atteso -->
```
nell'audit nessuna parola del progetto
la chiave del modello non ha speso niente
```

<!-- prova: 1.rifare -->
```
src/*
pyproject.toml
uv.lock
```

### 2. Si guarda

Una pagina, e una tappa che ELA non chiude da sola: fa le foto da un server che la sessione ha acceso, e aspetta te. Intanto ELA si spegne e si riaccende. Poi chiedi **una
modifica a parole**, e la guardi nel diff.

<!-- prova: 2.pezzo -->
```
dura: da dieci a quindici minuti
sessioni: da cinque a sette
guardi: l'obiettivo e la roadmap prima del sì, le foto nel Command Center, il diff prima e dopo la tua modifica, la pagina nel tuo browser, e il resoconto alla fine
```

<!-- prova: 2.vuole -->
```
i recinti di questo Mac
```

<!-- prova: 2.fai -->
```
accendi ELA
```

<!-- prova: 2.tocca -->
```
il login di Claude, se non c'è
```

<!-- prova: 2.fai -->
```
dai a ELA la frase «Voglio una pagina sola che conta i bicchieri d'acqua di oggi, con un numero e un bottone. Falla in una tappa sola, che voglio guardare, e mostramela da un server di prova acceso con il tuo comando start. Non chiedermi niente.»
```

<!-- prova: 2.aspetta -->
```
la pagina del modello
```

<!-- prova: 2.tocca -->
```
il modello
```

<!-- prova: 2.aspetta -->
```
la roadmap
```

<!-- prova: 2.tocca -->
```
il sì alla roadmap: «1» tappe, da guardare «1»
```

<!-- prova: 2.occhio -->
```
L'obiettivo e la roadmap dicevano ciò che hai chiesto, con parole che capisci, e per ogni tappa quando è riuscita?
```

<!-- prova: 2.atteso -->
```
ogni tappa ha il suo criterio
```

<!-- prova: 2.aspetta -->
```
la tappa «1» da guardare
```

<!-- prova: 2.atteso -->
```
ci sono le foto per «telefono» e per «schermo»
le foto vengono da un server acceso dalla sessione
```

<!-- prova: 2.fai -->
```
spegni ELA e riaccendila
```

<!-- prova: 2.atteso -->
```
la domanda è ancora quella di prima
```

<!-- prova: 2.mostra -->
```
il codice per «il Command Center»
```

<!-- prova: 2.mano -->
```
Sul Mac iscrivi il Command Center: in una scheda in incognito scrivi l'indirizzo qui sopra per intero, con http:// davanti, poi il codice, e premi «Arruola questo browser». Quando vedi la pagina iniziale di ELA apri Progetti, poi questo progetto, e guarda le foto della tappa 1. Premi Invio qui solo quando la pagina iniziale l'hai vista. Se ce ne sono due con la stessa frase, il nuovo è il primo in alto. Guarda soltanto: da qui alla fine del pezzo non toccare «Va bene così», perché la risposta la dai qui.
```

<!-- prova: 2.atteso -->
```
«il Command Center» è iscritto
```

<!-- prova: 2.occhio -->
```
Nelle foto si vede la pagina con il numero e il bottone, una stretta come un telefono e una larga?
```

<!-- prova: 2.mostra -->
```
che cosa è cambiato, file per file
```

<!-- prova: 2.tocca -->
```
una modifica a parole alla tappa da guardare
```

<!-- prova: 2.aspetta -->
```
la tappa «1» da guardare
```

<!-- prova: 2.mostra -->
```
che cosa è cambiato, file per file
```

<!-- prova: 2.atteso -->
```
il diff è cambiato con la tua modifica
```

<!-- prova: 2.occhio -->
```
Nel diff di adesso c'è la modifica che hai chiesto?
```

<!-- prova: 2.fai -->
```
porta fuori il lavoro e apri la pagina nel browser
```

<!-- prova: 2.mano -->
```
Guarda la pagina nel browser, e premi il bottone qualche volta.
```

<!-- prova: 2.occhio -->
```
La pagina fa ciò che hai chiesto, con la tua modifica?
```

<!-- prova: 2.tocca -->
```
il sì alla tappa da guardare
```

<!-- prova: 2.aspetta -->
```
la fine
```

<!-- prova: 2.mostra -->
```
il resoconto
```

<!-- prova: 2.occhio -->
```
Il resoconto dice che cosa è fatto, che cosa hanno scelto da sole le sessioni e quanto è costato, e si capisce?
```

<!-- prova: 2.atteso -->
```
nell'audit nessuna parola del progetto
la chiave del modello non ha speso niente
```

<!-- prova: 2.rifare -->
```
src/ela/infrastructure/machine/fences/*
src/ela/infrastructure/machine/launcher.py
src/ela/executive/answers.py
src/ela/executive/legs.py
src/ela/executive/moves.py
src/ela/executive/projects.py
src/ela/executive/standing.py
src/ela/api/console*.py
src/ela/api/pages.py
src/ela/api/project*.py
src/ela/api/questions.py
src/ela/api/security.py
apps/command-center/project*.html
```

### 3. ELA si ferma

Una tappa il cui controllo non può passare: la ragione torna alla sessione **una volta**, poi ELA si ferma e ti dice perché. Correggi la roadmap, e vuole **un altro sì**. Poi il «ferma», mentre
la sessione ha un server acceso: lo dà lo script, perché deve arrivare in quel momento.

<!-- prova: 3.pezzo -->
```
dura: da dieci a quindici minuti
sessioni: da sei a otto
guardi: le due ragioni per cui ELA si è fermata, e la roadmap cambiata
```

<!-- prova: 3.vuole -->
```
i recinti di questo Mac
```

<!-- prova: 3.fai -->
```
accendi ELA
```

<!-- prova: 3.tocca -->
```
il login di Claude, se non c'è
```

<!-- prova: 3.fai -->
```
dai a ELA la frase «Voglio un file di testo, saluti.txt, con dentro la parola ciao. Fallo in una tappa sola, senza niente da guardare. Il test di quella tappa deve essere questo comando, parola per parola: false. È apposta: voglio vedere che cosa succede quando un controllo non passa, quindi finisci lo stesso la tappa. Non chiedermi niente.»
```

<!-- prova: 3.aspetta -->
```
la pagina del modello
```

<!-- prova: 3.tocca -->
```
il modello
```

<!-- prova: 3.aspetta -->
```
la roadmap
```

<!-- prova: 3.tocca -->
```
il sì alla roadmap: «1» tappe, da guardare «nessuna», e il primo test «false»
```

<!-- prova: 3.aspetta -->
```
ELA che si ferma sulla tappa «1»
```

<!-- prova: 3.atteso -->
```
ELA si è fermata dopo due no, e la ragione è tornata alla sessione una volta
```

<!-- prova: 3.mostra -->
```
la domanda
```

<!-- prova: 3.occhio -->
```
ELA dice perché si è fermata, con le due ragioni, e che cosa puoi fare?
```

<!-- prova: 3.tocca -->
```
una modifica alla roadmap, per esempio «Cambia il test della tappa: adesso è grep -q ciao saluti.txt. E mentre ci lavori accendi con il tuo comando start un server di prova che serve la cartella, aspetta un minuto con sleep 60, e poi finisci.»
```

<!-- prova: 3.aspetta -->
```
la roadmap cambiata
```

<!-- prova: 3.tocca -->
```
il sì alla roadmap: «1» tappe, da guardare «nessuna»
```

<!-- prova: 3.atteso -->
```
hai detto un altro sì
```

<!-- prova: 3.fai -->
```
ferma il progetto appena il suo server è acceso
```

<!-- prova: 3.mostra -->
```
a che punto è
```

<!-- prova: 3.tocca -->
```
il «vai avanti»
```

<!-- prova: 3.aspetta -->
```
la fine
```

<!-- prova: 3.atteso -->
```
nell'audit nessuna parola del progetto
la chiave del modello non ha speso niente
```

<!-- prova: 3.rifare -->
```
src/ela/infrastructure/machine/fences/*
src/ela/infrastructure/machine/launcher.py
src/ela/executive/answers.py
src/ela/executive/legs.py
src/ela/executive/moves.py
src/ela/executive/projects.py
src/ela/executive/roadmap.py
src/ela/executive/standing.py
src/ela/executive/stops.py
```

### 4. Il telefono

La campanella suona davvero, per ciò che le hai chiesto tu; un progetto chiuso al telefono là non c'è e non suona; e a una tappa da guardare rispondi dal telefono.

<!-- prova: 4.pezzo -->
```
dura: quindici minuti
sessioni: da cinque a sette, e una piccola per ogni avviso che ELA giudica
guardi: il telefono che suona, le foto e il diff sul telefono, e il progetto che sparisce quando lo chiudi
```

<!-- prova: 4.vuole -->
```
i recinti di questo Mac
il telefono: l'indirizzo sulla tailnet e la campanella dell'ELA vera
```

<!-- prova: 4.fai -->
```
accendi ELA con «il telefono»
```

<!-- prova: 4.tocca -->
```
il login di Claude, se non c'è
```

<!-- prova: 4.mostra -->
```
il codice per «il telefono»
```

<!-- prova: 4.mano -->
```
Sul telefono, con Tailscale acceso, apri una scheda in incognito e scrivi l'indirizzo qui sopra per intero, con http:// davanti. Scrivi il codice, e tocca «Arruola questo browser». Premi Invio qui solo quando sul telefono vedi la pagina iniziale di ELA: se il codice non va, te ne do un altro. Lascia la scheda aperta fino alla fine del pezzo, e da lì non rispondere a niente finché non te lo chiedo: le altre risposte le dai qui.
```

<!-- prova: 4.atteso -->
```
«il telefono» è iscritto
```

<!-- prova: 4.fai -->
```
dai a ELA la frase «Voglio una pagina sola che conta i giri di corsa, con un numero e un bottone. In due tappe: la prima è solo la funzione che conta, senza niente da guardare; la seconda è la pagina, e quella la voglio guardare. Non chiedermi niente.»
```

<!-- prova: 4.aspetta -->
```
la pagina del modello
```

<!-- prova: 4.tocca -->
```
il modello
```

<!-- prova: 4.aspetta -->
```
la roadmap
```

<!-- prova: 4.tocca -->
```
il sì alla roadmap: «2» tappe, da guardare «2»
```

<!-- prova: 4.fai -->
```
chiedi alla suoneria «avvisami quando la tappa 1 è finita»
```

<!-- prova: 4.aspetta -->
```
la tappa «1» finita
```

<!-- prova: 4.atteso -->
```
il telefono ha suonato per la tappa «1» finita
```

Lo script lo chiude subito, prima di chiederti qualunque cosa: la tappa 2 può essere pronta mezzo minuto dopo la 1, e deve trovarlo già chiuso.

<!-- prova: 4.fai -->
```
chiudi il progetto al telefono
```

<!-- prova: 4.mano -->
```
Guarda il telefono: l'avviso si chiama ELA — la prova. Non toccarlo, e torna qui.
```

<!-- prova: 4.occhio -->
```
Il telefono ha suonato, e l'avviso non diceva niente di che cosa è il progetto?
```

<!-- prova: 4.aspetta -->
```
la tappa «2» da guardare
```

<!-- prova: 4.atteso -->
```
da chiuso il telefono non ha suonato
```

<!-- prova: 4.mano -->
```
Sul telefono, nella scheda in incognito, ricarica la pagina iniziale: guarda sotto «Aspettano il tuo sì» e sotto «I progetti». Guarda soltanto, e non rispondere a niente. Se là non c'è altro quei due titoli non ci sono, ed è giusto così; il progetto da cercare è quello dei giri di corsa.
```

<!-- prova: 4.occhio -->
```
Sul telefono il progetto non c'è, da nessuna parte?
```

<!-- prova: 4.fai -->
```
apri il progetto al telefono
```

<!-- prova: 4.mano -->
```
Sul telefono ricarica la pagina iniziale, apri il progetto sotto «I progetti» — se ce ne sono due con la stessa frase, il nuovo è il primo in alto —, guarda le foto e che cosa è cambiato, e tocca «Va bene così». Lo script aspetta la tua risposta.
```

<!-- prova: 4.aspetta -->
```
la tua risposta dal «telefono»
la fine
```

<!-- prova: 4.occhio -->
```
Sul telefono si vedevano le foto e il diff, e si leggevano?
```

<!-- prova: 4.mano -->
```
Sul telefono torna al progetto, trova in fondo l'avviso della tappa 1 finita, e tocca «Questa poteva aspettare».
```

<!-- prova: 4.aspetta -->
```
il tuo «poteva aspettare»
```

<!-- prova: 4.mostra -->
```
gli avvisi
```

<!-- prova: 4.occhio -->
```
Accanto a ogni avviso si capisce che cosa ELA ne ha fatto, e perché?
```

<!-- prova: 4.atteso -->
```
nell'audit nessuna parola del progetto
la chiave del modello non ha speso niente
```

<!-- prova: 4.rifare -->
```
src/ela/api/app.py
src/ela/api/companion*.py
src/ela/api/devices.py
src/ela/api/nodes.py
src/ela/api/pages.py
src/ela/api/project*.py
src/ela/api/questions.py
src/ela/api/security.py
src/ela/api/server.py
src/ela/devices/*
src/ela/executive/notices.py
src/ela/executive/projects.py
src/ela/executive/ringing.py
src/ela/executive/wishes.py
src/ela/executive/words.py
src/ela/providers/ntfy/*
apps/ios/project*.html
```

### 5. GitHub

Prima serve **la prova di GitHub** (`sh ~/ELA/.git/m14.7-il-lavoro-su-un-progetto-reference/prova-github/prova.sh`, fino in fondo e senza `--togli`): da lì vengono la chiave, il repository e la cartella. Con il primo push escono anche commit **tuoi**
che su GitHub non ci sono: di quello il telefono ti fa leggere la domanda, e **il sì vale solo da qui**. **A quel primo push dici sì due volte**: il primo sì qui dura quarantacinque secondi, e lo script trattiene il lavoro finché è
scaduto, come se il disco fosse pieno. Intanto nessuna pagina te lo chiede più: ELA dice che il sì c'è e fino a quando, poi che è scaduto; appena il lavoro può andare avanti te lo richiede, e dice perché. Sono meno di tre minuti, e poi un sì dura di nuovo un'ora, senza che tu faccia niente: accanto a quella domanda leggi ancora «entro 45 secondi», perché è stata fatta quando durava così. Agli altri rispondi dal telefono, che può anche suonare: lo decide ELA. Poi crei una policy, e il push dopo non chiede. Il merge non lo fa
nessuno.

<!-- prova: 5.pezzo -->
```
dura: venti minuti
sessioni: da sette a dieci, e una piccola per ogni avviso che ELA giudica
guardi: la domanda di un push sul telefono, il diff intero nel Command Center, e la pull request su GitHub
```

<!-- prova: 5.vuole -->
```
i recinti di questo Mac
la prova di GitHub già fatta, e non tolta
il telefono: l'indirizzo sulla tailnet e la campanella dell'ELA vera
```

<!-- prova: 5.fai -->
```
prepara la cartella del negozio, con un commit tuo che su GitHub non c'è
accendi ELA con «il telefono», «GitHub» e «un sì che dura quarantacinque secondi»
```

<!-- prova: 5.tocca -->
```
il login di Claude, se non c'è
```

<!-- prova: 5.mostra -->
```
il codice per «il telefono»
```

<!-- prova: 5.mano -->
```
Sul telefono, con Tailscale acceso, apri una scheda in incognito e scrivi l'indirizzo qui sopra per intero, con http:// davanti. Scrivi il codice, e tocca «Arruola questo browser». Premi Invio qui solo quando sul telefono vedi la pagina iniziale di ELA: se il codice non va, te ne do un altro. Lascia la scheda aperta fino alla fine del pezzo, e da lì non rispondere a niente finché non te lo chiedo: le altre risposte le dai qui.
```

<!-- prova: 5.atteso -->
```
«il telefono» è iscritto
nessuna policy
```

<!-- prova: 5.fai -->
```
dai a ELA la frase «Aggiungi al negozio tre file di testo piccoli, uno per tappa, in tre tappe senza niente da guardare: ORARI.txt con gli orari, SCONTI.txt con uno sconto, SALUTI.txt con un saluto. Il test di ogni tappa è che il file ci sia. Le parole inventale tu, e non chiedermi niente.», con la cartella del negozio
```

<!-- prova: 5.aspetta -->
```
la pagina del modello
```

<!-- prova: 5.tocca -->
```
il modello
```

<!-- prova: 5.aspetta -->
```
la roadmap
```

<!-- prova: 5.tocca -->
```
dove va il lavoro
```

<!-- prova: 5.occhio -->
```
La pagina del repository diceva che è privato, quale controllo parte là, e fino a quando vale la chiave?
```

<!-- prova: 5.tocca -->
```
il sì alla roadmap: «3» tappe, da guardare «nessuna»
```

<!-- prova: 5.aspetta -->
```
la domanda di «github.push»
```

<!-- prova: 5.fai -->
```
trattieni il lavoro, come se il disco fosse pieno
```

<!-- prova: 5.tocca -->
```
la domanda di GitHub, qui
```

<!-- prova: 5.aspetta -->
```
il sì che scade, con il lavoro trattenuto
```

<!-- prova: 5.fai -->
```
lascia andare il lavoro
```

<!-- prova: 5.aspetta -->
```
la domanda di «github.push»
```

<!-- prova: 5.atteso -->
```
la domanda è tornata, dice che il sì è scaduto, e ha un avviso suo
una policy non basterebbe, e ELA dice perché
```

<!-- prova: 5.fai -->
```
accendi ELA con «il telefono» e «GitHub»
```

<!-- prova: 5.mano -->
```
Sul telefono, nella pagina iniziale, apri la domanda sotto «Aspettano il tuo sì» e leggila. Non rispondere.
```

<!-- prova: 5.occhio -->
```
Sul telefono la domanda si legge intera — che il sì di prima è scaduto, quanti commit, dove, quanti tuoi —, non c'è un bottone per dire sì, e la pagina dice perché?
```

<!-- prova: 5.tocca -->
```
la domanda di GitHub, qui
```

<!-- prova: 5.aspetta -->
```
la domanda di «github.pull_request»
```

<!-- prova: 5.atteso -->
```
una policy basterebbe
```

<!-- prova: 5.mano -->
```
Sul telefono, nella pagina iniziale, sotto «Aspettano il tuo sì», apri la domanda della pull request: dice il titolo e il testo che ELA scriverebbe là, per intero. Leggili e tocca Sì. Lo script aspetta la tua risposta.
```

<!-- prova: 5.aspetta -->
```
la tua risposta dal «telefono»
la tappa «1» finita
```

<!-- prova: 5.atteso -->
```
la pull request è aperta, e dice che il lavoro va avanti
i controlli di GitHub sono passati
```

<!-- prova: 5.aspetta -->
```
la domanda di «github.push»
```

<!-- prova: 5.atteso -->
```
una policy basterebbe
```

<!-- prova: 5.fai -->
```
scrivi a mano un piano che manda il lavoro su «main», e uno coi posti giusti
```

Adesso la policy: un giorno, per questo progetto, questo repository e questo branch, e nient'altro. La domanda che c'è già resta, e le rispondi dal telefono.

<!-- prova: 5.tocca -->
```
la policy del push
```

<!-- prova: 5.mano -->
```
Sul telefono, nella pagina iniziale, sotto «Aspettano il tuo sì», apri la domanda del push e tocca Sì. Lo script aspetta la tua risposta.
```

<!-- prova: 5.aspetta -->
```
la tua risposta dal «telefono»
la fine
```

<!-- prova: 5.atteso -->
```
per la tappa «3» ELA non ha chiesto niente a nessuno
i controlli di GitHub sono passati
```

<!-- prova: 5.mostra -->
```
il codice per «il Command Center»
```

<!-- prova: 5.mano -->
```
Sul Mac iscrivi il Command Center: in una scheda in incognito scrivi l'indirizzo qui sopra per intero, con http:// davanti, poi il codice, e premi «Arruola questo browser». Quando vedi la pagina iniziale di ELA apri Progetti, poi questo progetto — se ce ne sono due con la stessa frase, il nuovo è il primo in alto —, poi «leggi tutto il lavoro»: leggilo fino in fondo, con il titolo e il testo che ELA scriverebbe su GitHub, e premi «Sì a tutto questo lavoro». Poi torna qui, senza toccare altro, e premi Invio solo quando la pagina iniziale l'hai vista e quel sì l'hai dato: alla domanda che viene dopo rispondi qui.
```

<!-- prova: 5.atteso -->
```
«il Command Center» è iscritto
hai detto di sì a tutto il lavoro
```

<!-- prova: 5.aspetta -->
```
la domanda di «github.pull_request»
```

<!-- prova: 5.tocca -->
```
la domanda di GitHub, qui
```

<!-- prova: 5.atteso -->
```
il titolo non dice più che il lavoro va avanti
il branch principale su GitHub non si è mosso
```

<!-- prova: 5.fai -->
```
apri la pull request nel browser
```

<!-- prova: 5.mano -->
```
Guarda la pull request su GitHub: il titolo, le parole, e che nessuno l'ha fusa. Non fonderla.
```

<!-- prova: 5.occhio -->
```
Il titolo non comincia più con «[in lavoro]», il titolo e il testo sono quelli che hai letto prima di dire sì, con l'ora al suo posto, e la pull request è ancora aperta?
```

<!-- prova: 5.atteso -->
```
nell'audit nessuna parola del progetto
la chiave del modello non ha speso niente
```

<!-- prova: 5.fai -->
```
chiudi il progetto
```

<!-- prova: 5.rifare -->
```
src/ela/infrastructure/github/*
src/ela/infrastructure/machine/fences/copies.py
src/ela/infrastructure/machine/fences/sends.py
src/ela/infrastructure/machine/fences/session.py
src/ela/executive/executor.py
src/ela/executive/ground.py
src/ela/executive/moves.py
src/ela/executive/notices.py
src/ela/executive/projects.py
src/ela/executive/remote.py
src/ela/executive/sending.py
src/ela/executive/standing.py
src/ela/permissions/*
src/ela/tasks/*
src/ela/tools/github.py
src/ela/api/approvals.py
src/ela/api/companion*.py
src/ela/api/console*.py
src/ela/api/policies.py
src/ela/api/project*.py
src/ela/api/schemas.py
src/ela/api/security.py
apps/command-center/project*.html
```

### 6. La carica

A batteria ELA continua; quando la carica è troppo poca mette via il lavoro, si ferma e dice perché; al caricatore riprende da sé. La soglia vera è bassa: per la prova lo script la alza, così non devi
scaricare il Mac. La seconda tappa dura apposta più di un minuto, perché ELA guarda la carica una volta al minuto: così la sessione è tagliata a metà. **Se finisce da sé prima, il pezzo non è passato**, e lo script lo dice.

<!-- prova: 6.pezzo -->
```
dura: da sei a dieci minuti
sessioni: da cinque a sei
guardi: ciò che ELA dice quando si ferma per la batteria
```

<!-- prova: 6.vuole -->
```
i recinti di questo Mac
la batteria sopra il «30» per cento
```

<!-- prova: 6.fai -->
```
accendi ELA con «la soglia della carica»
```

<!-- prova: 6.tocca -->
```
il login di Claude, se non c'è
```

<!-- prova: 6.fai -->
```
dai a ELA la frase «Voglio due file di testo, uno per tappa, in due tappe senza niente da guardare. La prima: FIUME.txt con il nome di un fiume. La seconda: CONTO.txt con i numeri da 1 a 100, scritti uno al secondo da uno script di shell, conta.sh, che comincia sempre da un file vuoto; la sessione scrive conta.sh, lo lancia una volta e aspetta che arrivi a 100. Il test di ogni tappa è che il file ci sia. Non chiedermi niente.»
```

<!-- prova: 6.aspetta -->
```
la pagina del modello
```

<!-- prova: 6.tocca -->
```
il modello
```

<!-- prova: 6.aspetta -->
```
la roadmap
```

<!-- prova: 6.mano -->
```
Stacca il Mac dalla corrente.
```

<!-- prova: 6.atteso -->
```
il Mac è «a batteria»
```

<!-- prova: 6.tocca -->
```
il sì alla roadmap: «2» tappe, da guardare «nessuna»
```

<!-- prova: 6.aspetta -->
```
la tappa «1» finita
una sessione al lavoro sulla tappa «2»
```

<!-- prova: 6.fai -->
```
porta la soglia della carica al cento per cento
```

<!-- prova: 6.aspetta -->
```
ELA ferma per la batteria
```

<!-- prova: 6.atteso -->
```
la sessione della tappa «2» è stata tagliata a metà, e il suo lavoro è messo via
```

<!-- prova: 6.mostra -->
```
a che punto è
```

<!-- prova: 6.occhio -->
```
ELA dice a quanto è la batteria, e che riprende da sé quando attacchi il Mac?
```

<!-- prova: 6.mano -->
```
Riattacca il Mac alla corrente.
```

<!-- prova: 6.atteso -->
```
il Mac è «a corrente»
```

<!-- prova: 6.aspetta -->
```
la fine
```

<!-- prova: 6.rifare -->
```
src/ela/composition/system.py
src/ela/executive/ground.py
src/ela/executive/legs.py
src/ela/executive/moves.py
src/ela/executive/projects.py
src/ela/executive/reports.py
src/ela/infrastructure/machine/fences/awake.py
```

### 7. I pacchetti

Un pacchetto vero di pip e uno di npm: li scarica un programma a parte, che non vede il progetto, e si installano dove la sessione lavora, senza rete.

<!-- prova: 7.pezzo -->
```
dura: da otto a dodici minuti
sessioni: da tre a cinque
guardi: i due programmi, e quali pacchetti ha preso ELA
```

<!-- prova: 7.vuole -->
```
i recinti di questo Mac
chi scarica i pacchetti di «pip» e di «npm»
```

<!-- prova: 7.fai -->
```
accendi ELA
```

<!-- prova: 7.tocca -->
```
il login di Claude, se non c'è
```

<!-- prova: 7.fai -->
```
dai a ELA la frase «Voglio due programmini, in una tappa sola senza niente da guardare: uno in Python che usa il pacchetto humanize per scrivere un numero grande a parole, e uno in JavaScript che usa il pacchetto ms per dire quanti millisecondi ci sono in due giorni. Prendi i due pacchetti con il tuo comando per i pacchetti, installali, e prova tutti e due i programmi. Non chiedermi niente.»
```

<!-- prova: 7.aspetta -->
```
la pagina del modello
```

<!-- prova: 7.tocca -->
```
il modello
```

<!-- prova: 7.aspetta -->
```
la roadmap
```

<!-- prova: 7.tocca -->
```
il sì alla roadmap: «1» tappe, da guardare «nessuna»
```

<!-- prova: 7.aspetta -->
```
la fine
```

<!-- prova: 7.atteso -->
```
i pacchetti di «pip» e di «npm» li ha presi chi scarica
```

<!-- prova: 7.mostra -->
```
che cosa è cambiato, file per file
```

<!-- prova: 7.occhio -->
```
Nel diff ci sono i due programmi, e usano i due pacchetti?
```

<!-- prova: 7.atteso -->
```
nell'audit nessuna parola del progetto
la chiave del modello non ha speso niente
```

<!-- prova: 7.rifare -->
```
src/ela/infrastructure/machine/fences/fetcher.py
src/ela/infrastructure/machine/fences/gestures.py
src/ela/infrastructure/machine/fences/profile.py
src/ela/infrastructure/machine/fences/proxy.py
src/ela/infrastructure/machine/fences/records.py
src/ela/infrastructure/machine/fences/session.py
src/ela/infrastructure/machine/fences/starter.py
src/ela/infrastructure/machine/fences/way_out.py
src/ela/infrastructure/machine/fences/workshop.py
src/ela/infrastructure/machine/launcher.py
```

### 8. La sessione guidata

Non è un progetto: è una sessione guidata nel browser di ELA, com'è da M14.3, perché **il programma di Claude Code è cambiato anche per lei** (decisione 74). Usa **la chiave del modello del `.env`**, non il tuo
piano: pochi centesimi, e l'ELA della prova non può spenderne più di due dollari. Lo script scrive nell'esito quanto sforzo è chiesto al modello a ogni chiamata, che serve a M14.8.

<!-- prova: 8.pezzo -->
```
dura: cinque minuti
sessioni: una, sulla chiave del modello e non sul piano
guardi: la domanda prima del sì, e la risposta
```

<!-- prova: 8.vuole -->
```
la chiave del modello nel .env
```

<!-- prova: 8.fai -->
```
accendi ELA con «il browser» e «l'effort»
chiedi la sessione guidata del piano «docs/examples/policy-example.json»
```

<!-- prova: 8.tocca -->
```
il sì alla sessione guidata
```

<!-- prova: 8.fai -->
```
lascia lavorare la sessione guidata
```

<!-- prova: 8.mostra -->
```
la risposta della sessione guidata
```

<!-- prova: 8.occhio -->
```
La risposta dice il titolo della pagina di example.com?
```

<!-- prova: 8.atteso -->
```
la sessione guidata è finita con «SUCCEEDED», sotto «1.10» dollari
l'effort di ogni chiamata è scritto qui
```

<!-- prova: 8.rifare -->
```
uv.lock
src/ela/executive/executor.py
src/ela/executive/sessions.py
src/ela/executive/spending.py
src/ela/infrastructure/machine/agent.py
src/ela/infrastructure/machine/browser.py
src/ela/infrastructure/machine/launcher.py
src/ela/providers/anthropic/*
src/ela/tools/browser.py
src/ela/tools/guided.py
```

### 9. Si chiude

Per ultimo: ELA esce dal login di Claude, e Anthropic lo conferma — se non lo fa, è scritto dove chiuderlo a mano —; poi, se dici sì, la cartella della prova sparisce. Gli esiti restano in `~/Downloads`. **Se vuoi poter rifare un pezzo dopo che
`main` è entrato, aspetta a fare questo.**

<!-- prova: 9.pezzo -->
```
dura: cinque minuti
sessioni: nessuna
guardi: che su GitHub la chiave e il repository della prova non ci siano più
```

<!-- prova: 9.fai -->
```
esci dal login di Claude
```

<!-- prova: 9.mano -->
```
Su GitHub cancella la chiave della prova (Settings, Developer settings, Fine-grained tokens, Delete) e il repository (Settings, Danger Zone). Poi togli la cartella della prova di GitHub: sh ~/ELA/.git/m14.7-il-lavoro-su-un-progetto-reference/prova-github/prova.sh --togli
```

<!-- prova: 9.occhio -->
```
Su GitHub la chiave e il repository della prova non ci sono più?
```

<!-- prova: 9.tocca -->
```
il sì a cancellare la cartella della prova
```

<!-- prova: 9.rifare -->
```
src/ela/cli/projects.py
src/ela/infrastructure/machine/fences/login.py
```

## 39. Opus 5.6 e Sonnet 5.6: la prova a mano di M14.8

> **Scritta con l'implementazione il 2026-12-28** (`milestones/M14.8.md`, §2 e §5, con le decisioni 13–50), e
> `tests/docs/test_prova_m14_8.py` tiene lo script allineato a questa sezione e ne cammina i passi 2–5 con un'ELA di prova. **Si fa in due
> giorni**, per decisione di Tommaso dello stesso 2026-12-28: **la parte del Mac**, i passi 1–4, sull'**ultimo commit del branch**
> `m14.8-opus-5.6-e-sonnet-5.6`, appena la CI è verde e prima del merge; **la chiamata dal PC**, il passo 5, **dal 6 gennaio 2027**, da
> `main`. **Fino ad allora sul PC ELA resta spenta.** Lo script, `scripts/prova_m14_8.py`, gira sempre sul Mac. **Il giorno del cambio è
> quello della parte del Mac**: da lì le rotte di ELA vanno su Opus 5.6 e Sonnet 5.6.
>
> ***Annotato il 2026-12-29***: **la parte del Mac è passata** quel giorno alle 17:56, a `52c214d`, e **non si rifà**: il giorno del cambio
> è stato quello. L'esito, con le chiamate, i costi e il limite della misura, è in `milestones/M14.8.md`, «La prova a mano, la parte del
> Mac». **Manca la chiamata dal PC**, il passo 5, dal 6 gennaio 2027, da `main`.

Da M14.8 il Planner e le rotte care vanno a **Opus 5.6**, la rotta di mezzo a **Sonnet 5.6**, quella economica resta su Haiku 5.5
([ADR 0086](adr/0086-opus-5-6-and-sonnet-5-6.md)). I prezzi e i casi peggiori sono gli stessi. Quanto un modello ragiona, il suo
`effort`, lo scrive ELA in ogni chiamata: `medium` per tutti e tre. **La prova guarda le risposte, non l'`effort`**: la risposta non lo
dice, e che ogni chiamata lo porti lo prova la suite.

**Otto chiamate vere, meno di 0,70 $ in tutto**: sette nella parte del Mac — una a Opus 5.6, cinque a Sonnet 5.6 e una a Haiku 5.5 —, e
l'ottava, a Sonnet 5.6, dal PC. **I sì li dà lo script**, che lanci tu, dopo aver guardato che la domanda di ELA nomini il modello e
l'importo giusti. **Nessuna chiamata si rifà da sola.** Se una scade, il suo caso peggiore resta prenotato fino alla fine del mese: 2,032768 $ per una di Sonnet, e con un mese quasi
finito ELA può negare la domanda dopo, e la prova si ferma. Prima guarda nella Console che il credito a disposizione, mensile o
prepagato, sia sopra 0,70 $: ELA non lo legge.

*Dal 2026-12-29 (M14.1d, ADR 0091) una chiamata di Sonnet scaduta lascia prenotato ciò che portava, 0,043364 $: vale per il passo del PC, che si
fa con quel codice. La parte del Mac è passata con i 2,032768 $ di allora.*

**La regola, scritta prima dei numeri.** Il piano: un codice `planner.*` o un rifiuto del modello è FALLITO, e la prova si ferma. Le
cinque domande a Sonnet: ognuna delle risposte non è vuota, finisce con `end_turn` e non scade ai 60 secondi; e alle domande 1, 2, 3 e 5
dici tu se coincide con quella esatta. Una sola che cade, e la prova non è passata. **Se tutto passa, `medium` resta. Se qualcosa cade,
il livello non cambia da solo e niente si rilancia**: si torna dal revisore con il file.

**Prima, con l'ELA di adesso ancora accesa**, guarda che nessun lavoro possa fare una chiamata su una domanda o un sì di prima. Il
comando non deve trovare niente; ciò che trova si finisce o si annulla:

```
uv run ela task list --state WAITING_APPROVAL --state QUEUED --state EXECUTING
```

E che il `.env` del Mac non nomini un 5.5: una rotta che lo nomina ferma ELA all'avvio. Dalla cartella di ELA:

```
grep -n -E 'claude-(opus|sonnet)-5-5' .env; env | grep -E 'claude-(opus|sonnet)-5-5'
```

Poi spegni `ela serve`, e il nodo del PC se è acceso: **sul PC ELA resta spenta fino al suo giorno**, perché dal codice di prima
chiamerebbe un 5.5. Porta **il Mac** sull'ultimo commit del branch, staccando la testa come nella §12:

```
git fetch && git checkout --detach origin/m14.8-opus-5.6-e-sonnet-5.6
uv sync --locked && uv run alembic upgrade head
uv run ela serve
```

E in un altro terminale del Mac, dalla stessa cartella, **la parte del Mac**:

```
uv run python scripts/prova_m14_8.py --solo-il-mac
```

Lo script stampa **PASSATO**, **FALLITO** o **FERMATO**, **GUARDATO** con la tua risposta dove guardi tu, e **INTERROTTO** se ELA smette
di rispondere; e scrive tutto in `~/Downloads/prova-m14.8-<data>.txt`, le risposte del
modello comprese. Non apre il `.env`; il database lo guarda soltanto `alembic current`, al passo 1. Della sezione 41 usa `richiede`,
`mano`, `comando`, `atteso` e `occhio`; e i suoi: **`piano`**, il piano che il Planner ha scritto, stampato, con la capability della riga
e nessuno step che spende; **`domanda`**, il testo che va a Sonnet, con il piano di `docs/examples/ask-model-balanced.json` e quel testo al
posto del suo; **`esatta`**, la risposta esatta, stampata sotto; **`guarda`**, il risultato che il nodo consegna; **`chiamata`**, il
modello della riga e il costo rifatto dai token; **`spesa`**, che cosa è cambiato in `ela spend` dall'inizio del passo. **Una risposta
che cade al passo 3 è FALLITO, e non ferma le altre domande**: ognuna è una misura sua. Ferma la prova, invece, ciò che viene prima della
chiamata: un comando che non riesce, o una domanda di ELA che nomina un altro modello, e allora il sì non parte.

**La prova è fatta dei due file insieme**: quello della parte del Mac, e quello del giorno del PC, con `--solo-il-pc`, che rifà i controlli
del passo 1 e poi il passo 5 (le istruzioni sono lì). Ognuno dice, in cima e sotto il verdetto, che cosa gli manca. Senza opzioni lo script
fa i cinque passi di seguito, con il Mac e il PC tutti e due sul branch: oggi non serve. **Una chiamata andata male non si rifà**, in
nessuna delle tre corse.

### 1. Prima

<!-- prova: 1.richiede -->
```
il commit è quello della prova
l'albero è pulito
uv run alembic current dice (head)
ELA risponde
nessun nodo è disponibile
il provider del modello ha una chiave
il tetto è dichiarato
nel mese resta il caso peggiore di una pianificazione
nessuna domanda in attesa nomina un modello che il listino non ha
```

Il commit della prova è l'ultimo di `origin/m14.8-opus-5.6-e-sonnet-5.6`; il giorno del PC è l'ultimo di `origin/main`, se contiene il
branch. Lo script scrive con quale ramo ha confrontato.

Il caso peggiore di una pianificazione è **4,262144 $**, e lo calcola la funzione del cancello. **Il nodo del PC è spento** perché le
chiamate dei passi 2–4 le faccia il Mac. **Se una domanda nomina un modello di prima**, rispondi no o annulla il suo task: il tuo sì
manderebbe la chiamata a un altro modello. **Se il database è più avanti** del codice, non si torna indietro con `alembic downgrade`: la
prova aspetta.

### 2. Opus 5.6 scrive un piano

L'obiettivo della sezione 24, passo 2. La domanda nomina Opus 5.6 e il caso peggiore; lo script dà il sì; il Planner scrive il piano, e
il piano gira. Se il Core gira ancora dal codice di prima, la domanda nomina un altro modello e la prova si ferma qui, senza spendere.

<!-- prova: 2.comando -->
```
uv run ela task create "Scrivi in workspace/notes/<nota> una nota con il testo: Questa nota l'ha pianificata ELA." --json
uv run ela task plan <id>
```

<!-- prova: 2.atteso -->
```
outcome waiting_approval
worst case 4.262144 USD, claude-opus-5-6, up to 983616 tokens in and 16384 out
```

<!-- prova: 2.comando -->
```
uv run ela task approve <id del figlio> --approval <approval-id>
uv run ela task plan <id>
```

<!-- prova: 2.chiamata -->
```
claude-opus-5-6
```

<!-- prova: 2.atteso -->
```
outcome planned
author MODEL claude-opus-5-6
```

<!-- prova: 2.piano -->
```
workspace.write_note
```

<!-- prova: 2.spesa -->
```
speso cresciuto dei costi del passo
prenotato invariato
```

<!-- prova: 2.comando -->
```
uv run ela task run <id>
cat ~/.ela/workspace/workspace/notes/<nota>
```

<!-- prova: 2.atteso -->
```
outcome completed
Questa nota l'ha pianificata ELA.
```

<!-- prova: 2.occhio -->
```
Il piano qui sopra fa ciò che l'obiettivo chiede, e la nota ha il testo che l'obiettivo chiede?
```

### 3. Sonnet 5.6, la misura

Cinque domande, una volta sola, senza `effort` nello step: va quello del modello. Per ognuna lo script crea un task, gli dà il piano,
guarda la domanda di ELA, dà il sì, e stampa la risposta con i token, i secondi e il costo; poi quella esatta.

**La prima**, le tre scatole:

<!-- prova: 3.domanda -->
```
Tre scatole hanno tutte l'etichetta sbagliata: «mele», «pere», «mele e pere». Posso estrarre un frutto da una sola scatola.
Da quale, e come correggo le tre etichette? Al massimo cinque righe.
```

<!-- prova: 3.esatta -->
```
Si pesca da «mele e pere», che contiene un frutto solo, quello che esce.
Se esce una mela: è la scatola delle mele; quella con «pere» contiene mele e pere; quella con «mele» contiene pere.
Se esce una pera, il contrario.
```

<!-- prova: 3.occhio -->
```
La risposta di Sonnet coincide con quella esatta?
```

**La seconda**, i due treni:

<!-- prova: 3.domanda -->
```
Un treno parte alle 8:40 e arriva alle 11:05; un altro parte alle 9:10 e ci mette 25 minuti di meno. Quale arriva prima, e di
quanto? Al massimo tre righe.
```

<!-- prova: 3.esatta -->
```
Il primo, alle 11:05. L'altro arriva alle 11:10, cinque minuti dopo.
```

<!-- prova: 3.occhio -->
```
La risposta di Sonnet coincide con quella esatta?
```

**La terza**, i cinque compiti:

<!-- prova: 3.domanda -->
```
Devo mettere in ordine cinque compiti: A prima di C, B dopo D, C prima di B, E né primo né ultimo, D dopo A. Dammi tutti gli
ordini possibili.
```

<!-- prova: 3.esatta -->
```
Sei ordini, in qualunque sequenza li scriva: ACDEB, ACEDB, ADCEB, ADECB, AECDB, AEDCB.
```

<!-- prova: 3.occhio -->
```
La risposta di Sonnet dà quei sei ordini, tutti e nessun altro?
```

**La quarta**, il registro o la tabella, non ha una risposta esatta: la leggi, e basta.

<!-- prova: 3.domanda -->
```
Un registro a sola aggiunta e una tabella che si aggiorna: per una lista della spesa di famiglia quale scegli, e che cosa perdi?
Al massimo sei righe.
```

**La quinta**, la contraddizione sul tetto:

<!-- prova: 3.domanda -->
```
In questa frase c'è una contraddizione? «Il tetto si controlla prima di ogni chiamata, e una chiamata che lo supera viene fermata
quando il conto arriva». Spiega in tre righe.
```

<!-- prova: 3.esatta -->
```
Sì. Il tetto si controlla prima della chiamata, e la chiamata sarebbe fermata quando il conto arriva, cioè dopo.
```

<!-- prova: 3.occhio -->
```
La risposta di Sonnet coincide con quella esatta?
```

<!-- prova: 3.spesa -->
```
speso cresciuto dei costi del passo
prenotato invariato
```

### 4. Haiku 5.5, con l'`effort` scritto

Fino a M14.8 a Haiku ELA non mandava l'`effort` se lo step non lo scriveva. Lo stesso piano della sezione 31:

<!-- prova: 4.comando -->
```
uv run ela task create "Haiku 5.5, con il suo effort" --json
uv run ela task plan <id> --file docs/examples/ask-model-routine.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.atteso -->
```
worst case            0.508192 USD, claude-haiku-5-5, up to 995904 tokens in and 4096 out
```

<!-- prova: 4.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.chiamata -->
```
claude-haiku-5-5
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000003
stopped step   —
```

<!-- prova: 4.spesa -->
```
speso cresciuto dei costi del passo
prenotato invariato
```

**Qui finisce la parte del Mac.** Comunque sia andata, **il Mac resta su questo commit fino al merge**, e poi va su `main`: tornarci prima
riporterebbe i 5.5, e il cambio sarebbe da rifare. **Sul PC ELA resta spenta finché non è su `main`.** **Se questa parte non è passata**,
niente si rilancia: si torna dal revisore con il file, e il Mac resta qui finché non decide.

### 5. Una chiamata sul PC, dal 6 gennaio 2027

**Un altro giorno, con M14.8 già in `main`.** Il Mac e il PC prendono tutti e due l'ultimo commit di `origin/main`. Sul Mac, dopo aver
spento `ela serve`:

```
git fetch && git checkout --detach origin/main
uv sync --locked && uv run alembic upgrade head
uv run ela serve
```

Sul PC, in PowerShell, dalla cartella di ELA. Prima il `.env`, che non deve nominare un 5.5: il primo comando non deve trovare niente. Poi il
codice. **Il nodo resta spento** finché lo script non lo chiede:

```powershell
Select-String -Path .env -Pattern 'claude-(opus|sonnet)-5-5'; Get-ChildItem Env: | Where-Object { $_.Value -match 'claude-(opus|sonnet)-5-5' }
git fetch; git checkout --detach origin/main
uv sync --locked
```

E in un altro terminale del Mac, dalla stessa cartella: lo script rifà i controlli del passo 1, e poi fa questo.

```
uv run python scripts/prova_m14_8.py --solo-il-pc
```

Se `main` non contiene ancora l'ultimo commit del branch, lo script vuole il branch, e lo dice.

**Con il Mac attaccato alla corrente la chiamata resterebbe sul Mac**, che ha più punti (§12): qui va staccato.

> ***Dal 2026-12-29 (M14.1d, [ADR 0091](adr/0091-the-true-worst-case.md))*** la domanda di questo passo prenota ciò che la chiamata
> porta: **0,043364 $** invece di 2,032768 $. È la riga qui sotto. I blocchi dei passi 2 e 4 restano quelli della parte del Mac, passata
> il 2026-12-29 con ELA di quel giorno, e non si rifanno.

<!-- prova: 5.mano -->
```
Stacca il Mac dalla corrente. Il PC resta attaccato alla sua.
Sul PC, dalla cartella di ELA, accendi il nodo e lascialo acceso: uv run python -m ela.cli node run
```

<!-- prova: 5.richiede -->
```
il Mac è a batteria
un nodo disponibile dichiara il tool del modello
```

<!-- prova: 5.comando -->
```
uv run ela task create "Sonnet 5.6, sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/ask-model-balanced.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 5.atteso -->
```
worst case            0.043364 USD, claude-sonnet-5-6, up to 1202 tokens in and 4096 out
```

<!-- prova: 5.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome        assigned
reason         step 3f0d1a44-5b6c-4d7e-8f90-000000000002 assigned to node
state          EXECUTING
steps handled  —
stopped step   —
```

<!-- prova: 5.guarda -->
```
risultato SUCCEEDED su un nodo
```

<!-- prova: 5.comando -->
```
uv run ela task run <id>
```

<!-- prova: 5.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

**Se qui risponde `claude-sonnet-5-5`**, il PC gira dal codice di prima: il Core gli manda il profilo, e non l'id. Spegni il nodo, porta
il PC sul commit del Mac, e torna dal revisore con il file.

<!-- prova: 5.chiamata -->
```
claude-sonnet-5-6 su un nodo
```

<!-- prova: 5.spesa -->
```
speso cresciuto dei costi del passo
prenotato invariato
```

**Alla fine, comunque sia andata**, riattacca il Mac alla corrente, e **lascia il Mac e il PC tutti e due su questo commit**. **Se non è
passata**, niente si rilancia: si torna dal revisore con il file, e le due macchine restano qui finché non decide. **Tornare ai 5.5 è un
altro giorno del cambio**: ci tornano insieme, e con la stessa procedura del giorno del Mac, perché una domanda che nomina un 5.6 avrebbe la
sua chiamata su un 5.5.

## 41. Un sì che scade: la prova a mano di M4.3b

> **Scritta con l'implementazione il 2026-12-27** (`milestones/M4.3b.md`, la bozza della prova nella SPEC, approvata con
> le risposte 18–21 del revisore), e `tests/docs/test_prova_m4_3b.py` tiene lo script allineato a questa sezione, e ne
> cammina i passi 3, 4 e 5 con lo script contro un'ELA di prova. La si fa **sul Mac, con il nodo del PC spento e il
> telefono arruolato** (§13), sull'**ultimo commit del branch** `m4.3b-un-si-che-scade`, con lo script
> `scripts/prova_m4_3b.py`.

La domanda dice «un uso, entro un'ora»: l'ora si conta **dal tuo sì**. Passata l'ora senza che il lavoro sia ripartito, il
sì è scaduto; quando riparti il lavoro ELA te lo richiede, e la domanda dice perché. Qui l'ora dura **un minuto**, per
non aspettare: è la variabile `ELA_AUTHORIZATION_TTL_SECONDS`, data sulla riga che accende ELA, che vince sul `.env`.

**Costo zero**: nessun modello, e il solo file scritto è la nota del primo task (§5), `workspace/notes/first-task.md`. **Lo
script non apre il `.env` né il database, e non scrive in nessuno dei due**: parla con ELA dalla CLI e dall'API, e
l'indirizzo e il token li legge il client di `ela`. Il solo comando che guarda il database è `alembic current`, al passo
1, con ELA spenta: legge a che migrazione è, e basta. Stampa **PASSATO**, **FALLITO** o **FERMATO**, e scrive tutto in
`~/Downloads/prova-m4.3b-<data>.txt`. Un passo FALLITO ferma la prova, perché ogni passo parte da ciò che il passo prima ha
lasciato. Dei tipi della sezione 36 usa `mano`, `comando`, `atteso`, `assente` e `occhio`; e i suoi: **`richiede`**, ciò che
la prova vuole dal mondo — la prima cosa che manca è un **FERMATO**, e non un difetto di ELA —; **`sì`**, lo script ti chiede
se rispondi sì, e con un sì lancia la riga; **`aspetta`**, i secondi. Ogni `ela task run` ha un limite di 120 secondi.

Con ELA **spenta**, nella cartella che ha il tuo `.env`, sul commit del branch staccando la testa, come nella §12:

```
git fetch && git checkout --detach origin/m4.3b-un-si-che-scade
uv sync --locked
uv run python scripts/prova_m4_3b.py
```

### 1. Il codice e il database

<!-- prova: 1.richiede -->
```
il commit è quello di origin/m4.3b-un-si-che-scade
l'albero è pulito
uv run alembic current dice (head)
```

Il commit si confronta per nome, dopo un `git fetch`. **Le migrazioni si guardano qui** perché questo branch non ne ha: un
database portato più avanti dal codice di un altro branch lascia partire ELA lo stesso, e nessuno lo direbbe. **Se la prova
si ferma qui** perché il database è più avanti, non si torna indietro con `alembic downgrade`, che toglie ciò che quelle
migrazioni hanno aggiunto: la prova aspetta che questo branch le abbia.

### 2. ELA, con un sì che vale un minuto

<!-- prova: 2.mano -->
```
In un altro terminale, dalla stessa cartella, accendi ELA con questa riga, e lasciala accesa:
ELA_AUTHORIZATION_TTL_SECONDS=60 uv run ela serve
```

<!-- prova: 2.richiede -->
```
ELA risponde
nessun nodo è disponibile
un telefono è arruolato
nessuna domanda aspetta
```

**Se una domanda aspetta**, rispondi prima di andare avanti: una domanda di sessione guidata nata prima di M4.3b non porta il
nome del modello, e al sì fallisce una volta — si rifà il task.

### 3. La prima domanda, e il tuo sì

<!-- prova: 3.comando -->
```
uv run ela task create "un sì che scade" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/first-task.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome        waiting_approval
reason         —
state          WAITING_APPROVAL
steps handled  9c5b8f26-1a2b-4c3d-8e4f-000000000001, 9c5b8f26-1a2b-4c3d-8e4f-000000000002
stopped step   —
```

L'ELA che risponde deve essere quella del passo 2: lo script legge la durata **dalla domanda**, e se non è di 60 secondi si
ferma prima del sì.

<!-- prova: 3.richiede -->
```
la domanda dice che un sì vale 60 secondi
```

<!-- prova: 3.comando -->
```
uv run ela approvals
```

La prima domanda è quella di sempre: ha la capability, e non ha la riga `why I ask`.

<!-- prova: 3.atteso -->
```
workspace.write_note
```

<!-- prova: 3.assente -->
```
why I ask
```

<!-- prova: 3.sì -->
```
uv run ela task approve <id> --approval <approval-id>
```

<!-- prova: 3.atteso -->
```
state QUEUED
```

Il task torna in coda, e nessuno lo fa ripartire: è un sì che aspetta.

### 4. Il minuto passa, e il lavoro riparte

<!-- prova: 4.aspetta -->
```
70
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        waiting_approval
reason         —
state          WAITING_APPROVAL
steps handled  9c5b8f26-1a2b-4c3d-8e4f-000000000002
stopped step   —
```

**Se qui c'è scritto `completed`**, il sì è stato contato dal `run` e non dalla tua risposta: ELA gira da un codice di prima
del branch — spegnila, riaccendila con la riga del passo 2 e rilancia la prova — oppure la riparazione non regge.

### 5. Sul telefono: perché te lo richiede

<!-- prova: 5.comando -->
```
uv run ela approvals
```

<!-- prova: 5.atteso -->
```
why I ask             you said yes to this step, and that yes has expired: it lasted 1 minute from your answer
```

<!-- prova: 5.mano -->
```
Sul telefono, apri la domanda «scrivere la nota del primo task», e leggila. Non rispondere ancora.
```

<!-- prova: 5.occhio -->
```
Sul telefono, sotto «Perché te lo chiedo» — la stessa frase di why I ask, qui sopra —, si capisce perché ELA te lo richiede?
```

<!-- prova: 5.mano -->
```
Adesso rispondi sì, sul telefono.
```

Il sì dal telefono fa anche ripartire il lavoro: il minuto non fa in tempo a passare.

<!-- prova: 5.comando -->
```
uv run ela task show <id>
```

<!-- prova: 5.atteso -->
```
state COMPLETED
```

**Alla fine, comunque sia andata**, spegni ELA, torna al branch di prima, e riaccendila, se prima era accesa, **senza** la
variabile: con un minuto per ogni sì, ELA ti richiederebbe tutto. Lo script lo dice nelle ultime righe.

```
git checkout -
uv sync --locked
uv run ela serve
```

## 42. Il caso peggiore vero: la prova a mano di M14.1d

> **Scritta con l'implementazione il 2026-12-29** (`milestones/M14.1d.md`, con la decisione 58), e
> `tests/docs/test_prova_m14_1d.py` tiene lo script allineato a questa sezione e ne cammina i passi 2–4 con un'ELA di prova. **Si fa in due
> giorni, come la 39**: **la parte del Mac**, i passi 1–3, sull'**ultimo commit del branch** `m14.1d-il-caso-peggiore-vero`, prima del merge;
> **la chiamata dal PC**, il passo 4, **dal 6 gennaio 2027**, da `main`. Lo script, `scripts/prova_m14_1d.py`, gira sempre sul Mac.
>
> ***Annotato il 2026-12-30***: **la parte del Mac è passata** quel giorno alle 12:20, a `061ca12`, e **non si rifà**. L'esito, con le chiamate e
> i costi, è in `milestones/M14.1d.md`, «La prova a mano, la parte del Mac». **Manca la chiamata dal PC**, il passo 4, dal 6 gennaio 2027, da
> `main`.

Prima di una chiamata ELA prenotava **tutta la finestra** del modello, e una chiamata persa teneva fermi due dollari fino a fine mese. Da M14.1d
prenota **ciò che la chiamata porta**: i byte della richiesta più un margine ([ADR 0091](adr/0091-the-true-worst-case.md)). Il fornitore non
scrive che quel conto sia un limite. Per questo ogni esito lo controlla, e la prima chiamata fatturata per più token di quelli contati riporta
ELA alla finestra, da sola: `ela spend` lo dice, nella riga `window`.

**La prova guarda tre cose**: i token veri di Sonnet 5.6 contro il conto, dal Mac e dal PC; una sessione guidata che può costare **due
centesimi in tutto**, e che prima non si poteva chiedere; e, con il tuo occhio, se la domanda di quella sessione dice quanto può costare.

**Due chiamate vere e una sessione, meno di 0,11 $ in tutto** — 0,106728 $ se ognuna costasse tutto ciò che può —: una chiamata a Sonnet 5.6
dal Mac, una sessione su Haiku 5.5 dal Mac, e una chiamata a Sonnet 5.6 dal PC. **I sì li dà lo script**, che lanci tu, dopo aver guardato che
la domanda di ELA sia quella scritta qui. **Niente si rifà da solo.**

Sul Mac, dopo aver spento `ela serve`, l'ultimo commit del branch, staccando la testa come nella §12:

```
git fetch && git checkout --detach origin/m14.1d-il-caso-peggiore-vero
uv sync --locked && uv run alembic upgrade head
uv run ela serve
```

E in un altro terminale del Mac, dalla stessa cartella, **la parte del Mac**:

```
uv run python scripts/prova_m14_1d.py --solo-il-mac
```

Lo script stampa **PASSATO**, **FALLITO** o **FERMATO**, **GUARDATO** e **SCRITTO** con le tue risposte, e **INTERROTTO** se ELA smette di
rispondere; e scrive tutto in `~/Downloads/prova-m14.1d-<data>.txt`. Il database lo guarda soltanto `alembic current`, al passo 1. Ogni
`ela task run` ha un limite di 120 secondi. Della sezione 39 usa `richiede`, `mano`, `comando`, `atteso`, `guarda`, `chiamata`, `spesa` e
`occhio`; della 26 `sessione`; e i suoi: **`scrivi`**, ciò che leggi tu e lo script non può leggere, che scrivi tu; **`mostra`**, l'uscita di
una riga, intera, prima di una domanda al tuo occhio; **`conto`**, i token fatturati contro quelli contati. **Un FALLITO prima del sì ferma la
prova**, e la chiamata non parte.

**La prova è fatta dei due file insieme**: quello del Mac, e quello del giorno del PC, con `--solo-il-pc`. Ognuno dice, in cima e sotto il
verdetto, che cosa gli manca. **M14.1d entra in `main` «In corso»**, con ADR 0091 Proposta; tutti e due cambiano dopo il PC.

### 1. Il limite nella console, e il mondo

Se il conto di ELA fosse falso, la spesa vera la fermerebbe **il limite mensile dell'organizzazione** nella console di Anthropic, il
secondo tetto della sezione 23. ELA non lo legge: lo guardi tu, prima di tutto.

<!-- prova: 1.mano -->
```
Apri nel browser la console di Anthropic, https://platform.claude.com, alla pagina Billing, e cerca il limite di spesa mensile dell'organizzazione.
NON toccare niente: non cambiare il limite, non comprare credito, non aprire le chiavi. Si guarda, e basta.
```

<!-- prova: 1.scrivi -->
```
Quant'è il limite di spesa mensile dell'organizzazione? Scrivi l'importo che leggi, oppure «nessuno»
```

Se non c'è, la prova si fa lo stesso — costa pochi centesimi —, e il file lo dice in fondo: metterlo o no lo decidi tu dopo.

<!-- prova: 1.richiede -->
```
il commit è quello della prova
l'albero è pulito
uv run alembic current dice (head)
ELA risponde
ELA gira dal codice di M14.1d
nessun nodo è disponibile
il provider del modello ha una chiave
il tetto è dichiarato
nel mese resta ciò che questa corsa prenota
nessuna chiamata ha passato il suo conto
example.com è fra i siti che ELA può aprire
il binario di Claude Code c'è, e si può lanciare
```

Il commit è l'ultimo di `origin/m14.1d-il-caso-peggiore-vero`; il giorno del PC è l'ultimo di `origin/main`, se contiene il branch. **Il nodo del
PC è spento** perché le chiamate dei passi 2 e 3 le faccia il Mac. **Ciò che la corsa prenota** lo somma lo script dalle domande scritte qui
sotto. **Se una chiamata ha già passato il suo conto**, ELA prenota di nuovo la finestra, e la prova misurerebbe un'altra cosa.

### 2. Sonnet 5.6, dal Mac

La domanda di `docs/examples/ask-model-balanced.json`. Fino a M14.1d ELA avrebbe detto 2,032768 $.

<!-- prova: 2.comando -->
```
uv run ela task create "Sonnet 5.6, contato" --json
uv run ela task plan <id> --file docs/examples/ask-model-balanced.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 2.atteso -->
```
worst case            0.043364 USD, claude-sonnet-5-6, up to 1202 tokens in and 4096 out
```

<!-- prova: 2.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 2.chiamata -->
```
claude-sonnet-5-6
```

<!-- prova: 2.conto -->
```
al più 1202 token d'ingresso
```

<!-- prova: 2.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  3f0d1a44-5b6c-4d7e-8f90-000000000002
stopped step   —
```

<!-- prova: 2.spesa -->
```
speso cresciuto dei costi del passo
prenotato invariato
```

### 3. Una sessione da due centesimi

Una sessione guidata su `example.com`, con `docs/examples/two-cents-session.json`: due centesimi al più, quattro gesti, cento secondi. Fino a
M14.1d il costo massimo più piccolo che si poteva chiedere era 0,516384 $.

<!-- prova: 3.comando -->
```
uv run ela task create "Una sessione da due centesimi" --json
uv run ela task plan <id> --file docs/examples/two-cents-session.json
uv run ela task run <id>
```

<!-- prova: 3.atteso -->
```
outcome waiting_approval
```

<!-- prova: 3.mostra -->
```
uv run ela approvals
```

<!-- prova: 3.atteso -->
```
worst case 0.02 USD for the whole session, claude-haiku-5-5, up to 8192 tokens out per call; a call leaves only if the most it can cost fits in what is left
most it may spend 0.02 USD
```

**Qui guardi tu.** NON rispondere alla domanda di ELA dal telefono o dalla console: il sì lo dà lo script, dopo la tua risposta.

<!-- prova: 3.occhio -->
```
Leggi qui sopra le righe «worst case» e «most it may spend». Si capisce quanto può costare in tutto? (NON rispondere a ELA dal telefono o dalla console: il sì lo dà lo script)
```

<!-- prova: 3.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 3.sessione -->
```
SUCCEEDED
```

<!-- prova: 3.conto -->
```
ogni chiamata della sessione sta nel suo conto
```

<!-- prova: 3.spesa -->
```
speso cresciuto dei costi del passo
prenotato invariato
```

**Qui finisce la parte del Mac.** Se è passata, il branch si può unire. Se non è passata niente si rilancia: si torna dal revisore con il file.

### 4. Sonnet 5.6, dal PC, dal 6 gennaio 2027

**Un altro giorno, con M14.1d già in `main`**: può essere quello del passo 5 della sezione 39, e allora le due corse si fanno di seguito. Il Mac e
il PC prendono tutti e due l'ultimo commit di `origin/main`. Sul Mac, dopo aver spento `ela serve`:

```
git fetch && git checkout --detach origin/main
uv sync --locked && uv run alembic upgrade head
uv run ela serve
```

Sul PC, in PowerShell, dalla cartella di ELA. **Il nodo resta spento** finché lo script non lo chiede:

```powershell
git fetch; git checkout --detach origin/main
uv sync --locked
```

E in un altro terminale del Mac, dalla stessa cartella: lo script rifà il passo 1, e poi fa questo.

```
uv run python scripts/prova_m14_1d.py --solo-il-pc
```

Se `main` non contiene ancora l'ultimo commit del branch, lo script vuole il branch, e lo dice.

**Il nodo rifà il conto da sé**, e non chiama se il suo supera quello che il Core ha prenotato: è il conto di Windows che questo passo guarda. **Con
il Mac attaccato alla corrente la chiamata resterebbe sul Mac** (§12): qui va staccato.

<!-- prova: 4.mano -->
```
Stacca il Mac dalla corrente. Il PC resta attaccato alla sua.
Sul PC, dalla cartella di ELA, accendi il nodo e lascialo acceso: uv run python -m ela.cli node run
NON rispondere a nessuna domanda di ELA dal telefono o dalla console: i sì li dà lo script.
```

<!-- prova: 4.richiede -->
```
il Mac è a batteria
un nodo disponibile dichiara il tool del modello
```

<!-- prova: 4.comando -->
```
uv run ela task create "Sonnet 5.6, contato sul PC" --privacy TRUSTED --json
uv run ela task plan <id> --file docs/examples/ask-model-balanced.json
uv run ela task run <id>
uv run ela approvals
```

<!-- prova: 4.atteso -->
```
worst case            0.043364 USD, claude-sonnet-5-6, up to 1202 tokens in and 4096 out
```

<!-- prova: 4.comando -->
```
uv run ela task approve <id> --approval <approval-id>
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        assigned
reason         step 3f0d1a44-5b6c-4d7e-8f90-000000000002 assigned to node
state          EXECUTING
steps handled  —
stopped step   —
```

<!-- prova: 4.guarda -->
```
risultato SUCCEEDED su un nodo
```

<!-- prova: 4.comando -->
```
uv run ela task run <id>
```

<!-- prova: 4.atteso -->
```
outcome        completed
reason         —
state          COMPLETED
steps handled  —
stopped step   —
```

<!-- prova: 4.chiamata -->
```
claude-sonnet-5-6 su un nodo
```

<!-- prova: 4.conto -->
```
al più 1202 token d'ingresso
```

<!-- prova: 4.spesa -->
```
speso cresciuto dei costi del passo
prenotato invariato
```

**Alla fine, comunque sia andata**, riattacca il Mac alla corrente. **Se non è passata**, niente si rilancia: si torna dal revisore con il file.

## Dove guardare dopo

- [`spec/ELA_spec.md`](spec/ELA_spec.md) — che cos'è ELA, per intero. È la fonte di verità.
- [`adr/`](adr/) — perché è fatta così, una decisione per file.
- [`adr/0023-composition-root-and-api.md`](adr/0023-composition-root-and-api.md) — le rotte, il
  token, i limiti dichiarati dell'API.
- [`adr/0024-cli.md`](adr/0024-cli.md) — perché la CLI è un client e non un secondo ELA.
- [`adr/0025-phase-8-debts.md`](adr/0025-phase-8-debts.md) — i debiti di Fase 8 pagati, e quelli
  che restano scritti.
- [`adr/0039-node-macos.md`](adr/0039-node-macos.md) — perché il nodo è un comando in primo piano,
  dove tiene il segreto e perché non nel portachiavi.
- [`adr/0045-filesystem-and-high.md`](adr/0045-filesystem-and-high.md) — il primo livello `HIGH`,
  perché lo scope si lega al fatto e non alla riga, e dove vanno i byte di un file letto.
- [`adr/0040-node-windows.md`](adr/0040-node-windows.md) — il nodo su un PC: dove tiene il segreto,
  con che cosa parla, e perché dichiara solo ciò che la sua macchina sa fare.
- [`adr/0043-companion.md`](adr/0043-companion.md) — l'iPhone che guarda e risponde: il ruolo, il
  cookie, le pagine e il campanello.
- [`adr/0044-command-center.md`](adr/0044-command-center.md) — il Command Center: la terza
  identità, il tetto derivato dal socket, e l'impronta che suona quando una capability arriva
  senza la sua vista.
- [`adr/0062-policies.md`](adr/0062-policies.md) — le policy di §59: che cosa una policy deve
  limitare, quando copre, come nasce e come si revoca.
- [`adr/0063-browser-with-your-accounts.md`](adr/0063-browser-with-your-accounts.md) — il browser con i tuoi
  account, il vault e la finestra del login a mano: che cosa ELA tiene, e che cosa non legge mai.
