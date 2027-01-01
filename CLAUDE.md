# ELA — Executive Life Assistant

## Cosa stai costruendo
ELA è un assistente personale AI distribuito (Core Python, nodi Mac/Windows/iPhone).
La specifica completa è in `docs/spec/ELA_spec.md`. È la fonte di verità: in caso di
dubbio leggila. Non inventare comportamenti non descritti lì.
Nei documenti «§N» è la spec, «§N del design» è `docs/spec/ELA_design.md` (Fase 17),
«ADR NNNN §N» è quell'ADR.

## Regola fondamentale
Lavori su UNA milestone alla volta, quella indicata nel prompt. Non anticipare
milestone future, non creare stub "per dopo", non aggiungere feature non richieste.
***Dal 2026-11-13*** (`docs-roadmap`): **l'ordine delle milestone si legge in `docs/ROADMAP.md`**, il solo posto
dove vive; le file di `docs/STATO.md` sono storia.
Ciclo obbligatorio: SPEC → IMPLEMENTATION → TEST → REVIEW → COMMIT → NEXT
MILESTONE.
Alla fine della milestone committi e pushi sul branch di lavoro. Non fai mai merge su main
e non usi mai --force: il merge lo fa l'utente dopo revisione esterna.
Il titolo del merge ha la forma che `tests/docs/test_changelog.py` legge: la **testa**, prima del
primo «: » o « — », è l'id della milestone in maiuscolo (più id uniti da «+») oppure il nome del
branch; un branch di sola registrazione comincia con `docs-` e non porta codice.
***Precisata il 2026-12-02*** (decisione 6 (b) di `docs-rilettura-di-dicembre`): **il titolo comincia con «Merge», poi
la testa** — `Merge M13.3: …`, `Merge docs-roadmap: …` —, perché il test legge la testa solo dopo «Merge» (`MERGE`,
`tests/docs/test_changelog.py:210`). Due merge in `main` non l'hanno, `ff39fc7` (2026-11-18) e `bf5cc32` (2026-11-19),
e per le loro milestone la difesa contro una milestone fusa che si dice ancora `Proposta` non poteva scattare. È la forma
che il test legge, non una regola nuova: la riparazione del test è di `M13.3b`.
***Precisata di nuovo il 2026-12-02*** (`M13.3b`): **dei merge in prima linea di `main` il test legge la testa anche senza
«Merge»** (`head_of_a_merge`), e la difesa vede anche `ff39fc7` e `bf5cc32`; fra i soggetti di tutti i commit «Merge» resta
ciò che distingue un merge da un commit. **«Merge» resta la forma del titolo.** `MERGE` sta ora sotto il paragrafo datato
del commento, a `tests/docs/test_changelog.py:221`.

## Prima di scrivere codice
1. Leggi `docs/spec/ELA_spec.md` (sezioni rilevanti) e `docs/adr/`.
2. Scrivi in `docs/milestones/<id>.md` la SPEC della milestone: cosa entra, cosa NON entra,
   criteri di accettazione, test previsti. Fermati e mostramela prima di implementare
   (usa plan mode).
3. Se la spec del documento è ambigua, elenca le interpretazioni possibili e chiedi.
   Non scegliere in silenzio.

## Architettura (non negoziabile)
- `src/ela/domain.py`: entità pure (pydantic), zero I/O, zero import da infrastruttura.
- `src/ela/ports.py`: interfacce (Protocol/ABC). Nessun import di provider concreti.
- Il Core non importa mai `anthropic`, `openai`, `sqlalchemy`, `fastapi`, `httpx`.
  Solo `providers/`, `infrastructure/`, `api/` possono farlo.
- Un Tool non può essere eseguito senza una `PermissionDecision` del Guardian.
  Il Guardian non possiede tool: decide su Capability + contesto.
- Capability (spec, rischio, schema, scope) ≠ Tool (implementazione).
- Task state machine deterministica: transizioni illegali sollevano eccezione.
- Audit Log append-only: nessuna API di update/delete.
- Fail-safe: in caso di dubbio l'azione è DENIED, mai eseguita.
- Nessun secret nel repo. Config via `pydantic-settings` + `.env`.

## Qualità
- `ruff check`, `ruff format`, `mypy --strict src/` devono passare.
- `pytest` deve passare. Moduli security-critical (`permissions/`, `audit/`, `tasks/`):
  100% branch coverage.
- Il gate `cov-critical` del Makefile (`CRITICAL_PACKAGES`) si estende a `permissions/` e
  `audit/` nella stessa milestone in cui il package riceve codice, non dopo.
- Ogni nuova regola architetturale → un architecture test in `tests/architecture/`.
- Le regole di ciò che sta in `apps/` non camminano Python: vivono nei test della loro cartella
  (`tests/design/` per il design system), e il README della cartella nomina ogni regola col test
  che la difende.
- Ogni bug trovato → prima un test che fallisce, poi il fix.
- **I mutanti girano in un worktree loro o con `PYTHONDONTWRITEBYTECODE=1`.** ***Dal 2026-11-17*** (decisione 99 di
  M9.5, review a `42bac98`): un `.pyc` rimasto da un mutante rende falso un verdetto nei due versi — gira un codice che
  sul disco non c'è più —, e il 2026-11-17 è costato un `make check` rosso. Un mutante della stessa lunghezza, rimesso
  nello stesso secondo, aveva lasciato un `.pyc` con lo stesso mtime e la stessa dimensione del sorgente vero
  (`.git/m9.5-reference/make-check-c30a4e3.txt`).
- **Una sonda, una misura o uno strumento dell'officina che importa `ela` la lancia un lanciatore.** ***Dal 2026-11-20***
  (decisione 52 del branch `m13.11-il-browser-sul-pc`): un processo figlio, con la cartella di lavoro in una cartella
  temporanea sua e un ambiente costruito da zero — `PATH`, `HOME` e `USERPROFILE` a una cartella temporanea della sonda, ciò
  che serve a Python, e nient'altro: nessuna `ELA_`, nessuna chiave —, mai dalla cartella del repository. Prima di importare
  `ela` la sonda legge e stampa le sue precondizioni — la cartella di lavoro non è il repository e non ha un `.env`; nessuna
  `ELA_` nell'ambiente; `Path.home()` è la sua cartella — e, se una manca, esce senza importare niente. Non importa mai un
  modulo `__main__` (`ela.api` e `ela.cli` partono all'import), e non chiama `main`, `serve`, `build` né `Settings.load()`
  sulla configurazione vera: importa per nome solo ciò che misura. Il 2026-11-20 una sonda che importava ogni modulo di `ela`
  dalla cartella del repository ha avviato una seconda ELA contro la configurazione vera, e l'ha fermata soltanto la porta
  occupata (`docs/milestones/M13.17b.md`, «L'incidente della sonda dell'ambiente»).
  ***Precisata il 2026-11-20*** (risposta 58 dello stesso branch): **il perimetro è ciò che una sessione scrive e lancia da
  sé** — i file di `.git/<branch>-reference/`: sonde, misure, strumenti, i giri dei mutanti — **e ogni giro della suite fatto
  per misura**; e `scripts/generate_*.py`, quando li lancia una sessione: importano `ela`, e si lanciano chiusi. **Fuori**,
  ciascuno con la sua ragione: `make check`, `make misura-m13.9` e la misura del costo, perché da M13.17b la suite si recinta
  da sé — la cartella di lavoro, la casa, il `.env` (`tests/script_fences.py`) —; gli script di `scripts/` che Tommaso lancia
  seguendo la guida, le prove e le misure, perché li lancia lui, apposta, sulla sua macchina configurata, e più d'uno parla
  con l'ELA vera per mestiere.
- **Un test di uno script di `scripts/` non lancia un processo vero e non chiama un fornitore vero.** ***Dal 2026-12-01***
  (M13.17b, decisione 13): `tests/script_fences.py`, installato da `tests/conftest.py` una volta per processo prima di ogni
  fixture di ogni ambito. Con un file di `scripts/` sulla pila — riconosciuto dal file del frame, risolto al momento della
  chiamata, mai dal nome — un lancio o una connessione fallisce forte, con una `BaseException`, salvo un programma nella
  cartella temporanea di pytest, un ascolto del processo stesso o ciò che il test nomina con la fixture `script_may`; e così
  la risoluzione di un nome che non è di questa macchina. Un'esenzione non usata fa fallire il test. La suite non legge il
  `.env` di chi la lancia; ogni suo processo ha una casa sua, e ogni processo che fa girare i test lavora in una cartella
  sua. Un modo nuovo di far girare uno script lo trova il test a
  mondo chiuso, `tests/scripts/test_every_way_a_test_runs_a_script.py`. La guardia di M13.17, solo per `prova_*` e solo
  per i lanci, non c'è più.
- Tutto ciò che gira in `make check` ha un test che ne dimostra il fallimento nel caso
  negativo.
- **`make check` una volta, alla fine della milestone, prima del riepilogo; durante il lavoro solo
  i test del pezzo che si tocca.** In primo piano se sta nel limite del comando, e si aspetta lì;
  altrimenti in sfondo, con l'uscita intera in un file e una sola notifica alla fine. In nessuno dei
  due modi è sorvegliato da un monitor o letto a intervalli — il polling costa più del lavoro che
  sorveglia, e una volta è costato sei ore. **E si legge intero**, dallo schermo o dal file: non si
  passa in una pipe che ne taglia la coda — `| tail`, `| head`, un `grep` che tiene solo le righe
  attese —, perché il riepilogo, i conteggi e l'esito stanno in fondo. Un giro perso perché l'esito
  è finito in una pipe costa novanta secondi. **Lo scopo è quello di prima**: un giro solo, alla fine,
  aspettato e non sorvegliato, e letto per intero.
  ***Rivista il 2026-11-02*** (decisione 1 di `docs-registrazioni-di-novembre`): diceva «si lancia in
  primo piano e si aspetta lì: non in background». Sul Mac un comando in primo piano della sessione si
  interrompe a dieci minuti, e il solo pytest di `make check` ne ha presi quasi dieci — 597,98 secondi —
  nel giro di M13.10 del 2026-10-29 (`.git/m13.10-reference/review-79-88/make-check.txt`): la regola
  com'era non si poteva rispettare.
  ***Chiarita il 2026-11-10*** (decisione 36 di M13.13): **dopo una CI rossa, prima del push della
  riparazione, `make check` una volta — e `make check-linux` se il rosso era di ubuntu — sulla punta
  esatta da pushare.** Quella è la «fine» della riparazione. **E ogni giro di cui si usa l'esito si
  legge intero**: un giro letto solo nell'esito non decide niente, e accanto a lui si scrive che non
  è stato letto intero.
  **Nella sessione cloud, che gira come root**, il gate `cov-critical` manca dei rami che solo un
  sistema che nega raggiunge: `make -k check`, il riepilogo elenca quelle righe, e le giudica la CI
  sul branch. La suite di `main` non si rifà per confronto, salvo per un rosso che non si sa spiegare.
  **Nella sessione cloud il browser dei test è quello del lock**, in `.playwright-browsers/` del repo, che git
  ignora: `PLAYWRIGHT_BROWSERS_PATH=$PWD/.playwright-browsers uv run playwright install --only-shell chromium` una volta
  per sessione, e la stessa variabile per i test e per `make -k check`. Quello di `/opt/pw-browsers` è di un'altra
  revisione: senza questa riga `test_browser.py` e `test_node_variables.py` fanno 21 rossi `BrowserNotInstalled`, che
  nasconderebbero quello vero (review di M14.2, decisione 21; misurato il 2026-10-08: 28 verdi).
- **La CI sul branch è il controllo Linux; `make check-linux` serve per riprodurre in locale una
  CI rossa su ubuntu.** ~~Il merge esige la CI verde all'ultimo commit del branch su tutti e tre i
  suoi job: `make check` su ubuntu e su macos, e la suite del nodo su windows.~~ `make check` gira su
  una macchina sola, e una suite che eredita da quella macchina passa
  lì e fallisce sull'altra — è successo il 2026-09-08, e la CI se n'è accorta undici minuti dopo il
  merge. `make check-linux` rifà la suite e il gate della copertura fingendo l'altra metà della
  matrice. **Ha dei limiti e sono scritti in
  `tests/foreign_machine.py`**: finge `platform.system()` e i binari di Apple che `tests/foreign_machine.py` elenca, e nient'altro
  — resta CPython su macOS, non dimostra che Linux funzioni, e non dice niente su tempi e
  installazione. Verde lì significa che la suite non sta ereditando la macchina; verde sul runner
  vero resta l'unica cosa che conta.
  ***Rivista il 2026-12-29*** (Tommaso alle 21:12: «perfetto da ora in poi facciamo cosi»; risposta 240 del branch
  `m14.7-il-lavoro-su-un-progetto`): **il Mac di GitHub non si aspetta più.** Per il merge servono, allo stesso commit,
  l'ultimo del branch: **`make check` verde sul Mac di Tommaso, e ubuntu e windows verdi su GitHub.** Il job macOS resta
  acceso e gira per conto suo: nessun merge, nessuna prova a mano e nessuna sessione lo aspettano. **Si legge quando arriva, e
  un suo rosso si ripara subito, anche dopo il merge; se è già rosso quando si sta per fondere, si ripara prima.** La ragione:
  in due giorni ha trovato due difetti veri, quello di `M13.2b` e quello della risposta 230 di M14.7, quindi non si spegne; ma
  la fila dei Mac di GitHub dura ore.
  ***Dal 2026-12-28*** (decisa da Tommaso alle 04:38; risposta 385 del branch `m13.11-il-browser-sul-pc`): **la regola dei
  soli documenti.** Dopo un commit verde su tutti e tre i job, se fino all'ultimo commit cambiano solo `docs/`, `tests/docs/`
  e `CLAUDE.md` — lo dice `git diff --stat` fra i due commit, non la memoria —, **per il merge bastano ubuntu e windows verdi
  all'ultimo commit**, e sul Mac, al posto di `make check`, i test dei documenti (`tests/docs/`), `make lint`, `make
  milestones` e `make secrets`. **Il job macOS non si aspetta, ma si legge quando arriva**: se è rosso è un rosso, e si ripara
  subito, anche dopo il merge. Il fatto: M4.3b, verde alle 23:43 del 27 dicembre e provata alle 00:23, è entrata in `main`
  alle 02:43 per due commit di soli documenti.
  ***Rivista il 2026-12-29*** (risposta 240, qui sopra): il commit da cui si parte non è più «verde su tutti e tre i job», ma
  uno con `make check` verde sul Mac e ubuntu e windows verdi. Il resto vale com'era: dopo soli documenti bastano ubuntu e
  windows, e sul Mac i test qui sopra al posto di `make check`. Che macOS non si aspetti non è più un'eccezione loro.
  ***Dal 2026-11-10*** (decisione 35 di M13.13): i browser di questa macchina li trova da sé, e ciò
  che resta diverso dal runner è nel docstring di `tests/foreign_machine.py`, con la data — i saltati
  si confrontano lista per lista, file per file, mai nei totali.
  ***Dal 2026-11-27*** (M9.5b, ADR 0076): **su un Mac la suite non gira nella sessione di `launchd`.** Ferma con
  `SIGSTOP` dei figli suoi, che stanno nel gruppo di chi l'ha lanciata; lì, alla prima uscita di un processo adottato da
  `launchd`, il kernel manda `SIGHUP` a tutto il gruppo, e sul runner macOS anche a Runner.Listener. Nella CI `make
  check` passa da `tests/own_session.py`, che lo lancia in una sessione sua; la suite, all'avvio, rifiuta di partire
  nella sessione del pid 1 (`tests/conftest.py`). Il fatto: col codice dopo `da241f8` il runner macOS ha perso la
  comunicazione in 17 job su 24, e il giro micro 45929738560 l'ha riprodotto senza la suite.
- **Dopo un push si lavora pure in locale, ma non si pusha di nuovo finché il giro di quel push non è
  finito e letto sui tre job.** Un giro annullato da un push non è una verifica: un rosso che nessuno ha
  visto non conta come verde. E la trappola è tolta: in `.github/workflows/ci.yml` `cancel-in-progress`
  è `false`, e un giro partito finisce sempre — lo tiene `tests/docs/test_adr_ci_runner.py`, con il suo
  caso negativo.
  ***Scritta il 2026-11-11*** (decisione 2 di M14.6b): era la decisione 26 di M13.13, per quel branch
  soltanto (`docs/milestones/M13.13.md`). Il 2026-11-03 un giro che sarebbe stato rosso, a `e072864`, è
  stato annullato dal push di `56c672c` dieci minuti dopo, e nessuno l'ha visto.
  ***Rivista il 2026-12-29*** (risposta 240 del branch `m14.7-il-lavoro-su-un-progetto`): **finito e letto adesso vuol dire
  ubuntu e windows**, e macOS non si aspetta neanche per pushare. **La coda di `ci.yml` è una per commit** (risposta 243, lo
  stesso giorno): due push dello stesso branch non si aspettano, e lo tiene lo stesso test, con i suoi casi negativi. Era una
  per branch: un macOS ancora in fila avrebbe trattenuto anche ubuntu e windows del push dopo, e un terzo push avrebbe
  annullato il secondo, che non era partito (la documentazione di GitHub, «concurrency»; nei nostri giri non è successo).
  ***Precisata il 2026-11-18*** (decisione 129 dell'ultimo blocco di M13.15): **un job che ha eseguito anche un solo
  passo ed è fallito è rosso, e non si rilancia mai.** **Un job mai partito** — nessun passo eseguito, il runner non
  acquisito — non è né verde né rosso: si rifà partire una volta, solo lui, e si scrive; se non parte di nuovo ci si
  ferma. Il fatto: nel giro `44325747456`, a `fe776f4`, il job macos non è partito né al primo tentativo né al secondo
  («The job was not acquired by Runner of type hosted even after multiple attempts»), e non c'è stato un terzo.
  ***Rivista il 2026-12-28*** (risposta 385 del branch `m13.11-il-browser-sul-pc`): **finché a GitHub mancano i Mac, un job mai
  partito si rifà partire fino a quattro tentativi in tutto**, solo lui, e si scrivono tutti: non è né verde né rosso. **E dopo
  un commit di soli documenti**, com'è scritto nella regola qui sopra, il merge non aspetta il job macOS: lo si legge quando
  arriva.
  ***Rivista il 2026-12-29*** (risposta 240 del branch `m14.7-il-lavoro-su-un-progetto`): i quattro tentativi restano, e si
  aspettano solo per ubuntu e windows. Un job macOS mai partito lo fa ripartire chi lo legge, senza restare ad aspettarlo.
  ***Dal 2026-11-20*** (risposta 63 del branch `m13.11-il-browser-sul-pc`): **il passo `make check` dei due job ha un
  limite di tempo, sul passo e non sul job**, e il passo del log della suite resta `if: always()`: una suite appesa si
  taglia con il runner ancora vivo, e il log porta via anche il test in volo, che ha la riga del suo set-up e non quella
  della fine. La regola, prima del numero: il doppio del passo sano più lungo fra i giri dell'officina, arrotondato in su
  ai cinque minuti. Il 2026-11-20 il runner macOS di `a83da54` ha perso la comunicazione dopo 53 minuti di `make check`, e
  non ha lasciato nessun log. Lo tiene `tests/docs/test_adr_ci_runner.py`, con il suo caso negativo.
  ***Rivista il 2026-11-21*** (risposta 67 B dello stesso branch): la regola del doppio dava un numero sopra la caduta che
  doveva tagliare — 65 minuti, e i runner di `a83da54` e di `354bebf` sono caduti a 53m39s e a 56m37s dall'inizio del
  passo, tutti e due senza log. **La regola, prima del numero: il passo macOS sano più lungo più un quarto, arrotondato in
  su ai cinque minuti, e almeno dieci minuti sotto la caduta più corta; se le due cose non stanno insieme, ci si ferma.**
  E prima di `make check` parte **un campionatore della macchina**, `.github/sampler.sh`: ogni 30 secondi scrive carico,
  memoria e processi per nome nella cartella del log della suite, che il passo del log porta via. È uno strumento, non
  una difesa — non fa mai diventare rosso il job —, e lo tiene lo stesso test, con i suoi casi negativi.
  ***Rivista di nuovo il 2026-11-21*** (risposte 78 e 79 dello stesso branch): **la seconda clausola cade**. 53m39s e
  56m37s erano le ore in cui il server ha chiuso il job, non ore di una caduta, e nessun dato tiene l'ora di una caduta. **Il
  40 resta per la prima clausola sola**, e ciò che sa fare è questo: taglia una suite appesa su un runner vivo, e un runner
  che cade non lo vede. A `f3a25bc` il runner non ha tagliato il passo a 40 minuti, e il server ha chiuso il job 57m32s dopo
  l'inizio del passo. Il campionatore su ubuntu sopravvive al suo passo e dà i numeri di base; su un runner che cade non
  porta niente (verificato a `f3a25bc`): per questo guasto non è uno strumento. **Da qui in poi, uno strumento per un runner
  che cade vale solo se il dato lascia la macchina prima che muoia.**
  ***Dal 2026-11-27*** (M9.5b, decisione 160): **il campionatore esce da `ci.yml`**, con `.github/sampler.sh` e i suoi
  due test: il guasto che doveva vedere è trovato, e il runner perso non è più affare del limite (ADR 0076). Il limite
  resta 40, per la prima clausola, e taglia una suite appesa su un runner vivo perché il passo del log porti via il log.
  ***Dal 2026-12-01*** (M9.5b, decisione 175): **il limite è 50**, con la stessa regola sui passi macOS sani
  dell'officina più i sei giri della verifica di M9.5b. Il più lungo è `diag-verifica-2` (giro 46545932967, job
  142296523356): 36m16s × 1,25 = 45m20s, arrotondato in su: 50. I Diag della 138 restano fuori dal conto: lì `make
  check` girava in sfondo, e il passo che lo aspettava non era quello di `ci.yml`. Il commento del passo scrive la somma,
  e `tests/docs/test_adr_ci_runner.py` tiene il numero contro di lei, con i suoi casi negativi: prima nessun test teneva
  40 alla sua regola.
  ***Rivista il 2026-12-29*** (risposta 231 del branch `m14.7-il-lavoro-su-un-progetto`): **conta il passo macOS più lungo
  arrivato in fondo alla suite, anche se rosso per un test**, perché la durata è la stessa; uno tagliato dal limite non
  conta. Il più lungo è quello del giro 52337512644, job 161896396643, rosso per un test su 19.459: 43m49s × 1,25 = 54m46s,
  arrotondato in su: **55**. Il fatto: il 27 dicembre il limite di 50 ha tagliato il giro 52134186879. ~~**Resta fino a
  `M9.10`**, che divide la CI in due pezzi.~~
  ***Rivista il 2026-12-30*** (risposte 109 e 115 del branch `m9.10-la-ci-in-due-pezzi`): `M9.10` non divide la CI. **Il limite
  resta 55 finché non lo cambia la sua stessa regola**; se servano due pezzi lo dice la regola dei minuti di
  `docs/milestones/M9.10.md`.
- **Un test afferma solo ciò di cui ha costruito le precondizioni.** Se gli serve una macchina
  vera, la dichiara con uno `skipif`, che compare nel riepilogo — un `if` dentro il test no
  (ADR 0031 §6). Una precondizione che non si può costruire dichiarando il sistema si costruisce
  iniettando la dipendenza: `available()` legge il filesystem, non `platform.system()`.
- **Da M6.3c, la prova a mano di una milestone ha uno script in `scripts/`**, con il nome che sceglie
  la SPEC. Lo script esegue i passi meccanici della sezione della guida, confronta ogni uscita con
  quella attesa, stampa per ogni passo PASSATO o FALLITO con l'uscita vera, e scrive tutto in un file.
  Si ferma ad aspettare Invio solo dove serve l'occhio o la mano di Tommaso: leggere un messaggio,
  guardare il telefono, dire sì. Il «ferma» a tempo lo fa lo script. **La guida resta la fonte di
  verità**, e la SPEC dice come script e guida restano allineati. Un giudizio a occhio non si delega
  allo script.
- **Una soglia di tempo si fissa solo dove la macchina la può risolvere.** Su questo Mac il confronto
  dei totali fra giri non risolve il 10 % (ADR 0052 §16): il metodo è la misura dentro il giro.
- **Niente di Tommaso in ciò che ELA installa e serve: `src/` e `apps/`.** Nomi, macchine, percorsi,
  siti, preferenze e identità stanno nella configurazione. `scripts/` e `docs/` sono l'officina, e possono
  nominare le macchine di Tommaso. La lingua e i default del prodotto non sono la sua identità. Il test
  della regola, `tests/architecture/test_the_author_is_not_in_the_product.py`, prova solo ciò che una
  macchina sa riconoscere, e lo dice nel nome — nessun host delle reti Tailscale di `TAILNET_RANGES`, IPv4
  e IPv6, e nessun percorso assoluto dentro la home di un utente, in `src/` e `apps/` —; il resto resta alla
  review. Le sue due eccezioni — una rete scritta con il prefisso, più corto dell'indirizzo e senza bit
  d'host, e il segnaposto `you` — sono in `docs/milestones/M9.6.md`, che porta il test. Se un censimento
  trova qualcosa di suo già scritto lì, lo elenca nel riepilogo e non lo ripara: la riparazione è una
  milestone sua.

## Fine sessione
Produci un riepilogo con: file toccati, test aggiunti, output di `pytest -q --cov`,
cosa hai semplificato o lasciato aperto, domande per la review; e, alla fine di un branch, il
titolo del merge, già scritto nella forma della testa.
***Dal 2026-11-13*** (`docs-roadmap`): **il riepilogo di una sessione si scrive anche in
`.git/<branch>-reference/`**, oltre che dove il prompt lo chiede.
Alla fine della milestone committi e pushi sul branch di lavoro. Non fai mai merge su main
e non usi mai --force: il merge lo fa l'utente dopo revisione esterna.
