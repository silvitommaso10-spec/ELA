# 0076. La suite gira in una sessione sua

- **Stato:** **Accettata** il **2026-12-01**, con un commit suo, dopo quelli del limite e della verifica, sul branch
  `m13.11-il-browser-sul-pc` (decisione 181); Proposta dal 2026-11-27, con il codice di M9.5b. **Nessuna prova a mano**:
  M9.5b non tocca ciò che ELA installa e serve, `src/` e `apps/`. **Chi la tiene, per id** (in
  [M9.5b](../milestones/M9.5b.md), «La verifica, fatta»): la CI 46539894003 a `dd33ead`, verde sui tre job; i cinque
  `diag-verifica-*` a `dd33ead`, giri 46545932958, 46545932967, 46545933002, 46545933831 e 46545934094; **sei job macOS
  su sei senza un runner perso**, contro 17 persi su 24 col codice dopo `da241f8` e senza una sessione sua; un test rosso
  nel job 142296523143, non di M9.5b, col nome in M9.5b; i tagli della decisione 162, giro 46539909244. **A voce alta**:
  da quei giri sono cambiati solo i documenti; due test dei documenti, in `tests/docs/`, che tengono il numero del limite
  contro la sua regola e lo stato di questo ADR; e, in `ci.yml`, i commenti del passo `make check` e il numero del suo
  limite, da 40 a 50 (decisioni 171, 175 e 181). **Resta letto, non misurato**: l'annullamento di un job; la variante con
  `DYLD_INSERT_LIBRARIES`; la regola del kernel di Linux. La regola del kernel di macOS resta senza test (§6).
- **Data:** 2026-11-27
- **Riferimenti spec:** §51, §53
- **Milestone:** [M9.5b](../milestones/M9.5b.md)
- **Continua:** ADR 0069 (la disciplina della suite, di M9.5), ADR 0053 (il runner della CI).

## Contesto

Dal 2026-11-20 il runner macOS della CI ha perso la comunicazione col server a metà di `make check` in 17 job su 24, col
codice dopo `da241f8` e senza una sessione sua: «The hosted runner lost communication with the server», nessun log. I giri
di diagnosi del branch `m13.11-il-browser-sul-pc` l'hanno cercato per una settimana. Sono scritti per id in
[M13.17b](../milestones/M13.17b.md), e la causa trovata è in [M9.5b](../milestones/M9.5b.md), «Il difetto, trovato». In
breve:

- la suite ferma con `SIGSTOP` un suo figlio, il driver di Playwright, per costruire un driver che non risponde;
- Playwright lancia il driver senza una sessione nuova, e il driver sta nel gruppo di processi di chi ha lanciato pytest;
- sul runner macOS quel gruppo è di un job di `launchd`, nella sessione di `launchd` (sid 1);
- alla prima uscita di un membro adottato da `launchd` il kernel trova il gruppo orfano e, con un membro fermo, manda
  `SIGHUP` e `SIGCONT` a tutti, Runner.Listener compreso; Runner.Listener muore, e il runner è perso.

Il giro micro **45929738560** l'ha riprodotto senza la suite: nei job «riproduzione» (140279337642, 140279337628) dtrace
nomina come mittente del segnale 1 lo sleep adottato che esce, verso ogni membro del gruppo, nello stesso secondo, e il
testimone fuori dalla sessione scrive «Runner.Listener: sì → no» 3 s dopo.

## Decisione

### 1. Il lanciatore

`tests/own_session.py` lancia un comando in una sessione sua, lo aspetta, ed esce con il suo codice; se il comando muore
per un segnale, esce con 128 più il numero, e lo dice su stderr. Il figlio eredita stdin, stdout, stderr e ambiente del
lanciatore com'erano: `RUNNER_TRACKING_ID` e `SUITE_LOG` passano da soli. Ogni `SIGINT`, `SIGTERM` e `SIGHUP` che il
lanciatore riceve va al gruppo del comando, ogni volta che arriva; un segnale arrivato prima che il comando esista si manda
appena c'è; un gruppo che non c'è più non è un errore. Non fa `exec`: resta, perché il runner segnala il processo del
passo, e la suite in un'altra sessione non lo sentirebbe. Usa solo la libreria standard, e lo tiene un test
(`test_the_launcher_imports_only_the_standard_library`). Gira solo su POSIX, e si importa ovunque.

### 2. Il passo `make check` della CI ne fa `exec`

Nel job `check` di `.github/workflows/ci.yml`, su ubuntu e su macOS, il passo è
`exec .venv/bin/python -I tests/own_session.py make check`. Il comando sta in una costante, `COMMAND`, che la frase della
guardia (§3) nomina e che `tests/docs/test_adr_ci_runner.py` confronta con la riga del passo
(`test_the_step_make_check_execs_the_launcher_the_guard_names`). Il limite resta sul passo, col numero che la sua regola
dà — il passo macOS sano più lungo più un quarto, arrotondato in su ai cinque minuti —: 40 nei sei giri di `ci.yml` che
tengono questo ADR (i tagli avevano limiti loro, di 1 e di 6 minuti), 50 dal commit della decisione 175, con un test che tiene il numero contro la regola scritta nel commento del passo
(`test_the_limit_of_the_step_is_the_result_of_the_rule_its_comment_writes`). Il job di Windows non cambia.
***Annotato il 2026-12-29*** (risposta 231 di `M14.7`): il passo che conta è il più lungo arrivato in fondo alla suite, anche rosso per un
test, e il limite è **55**, fino a `M9.10`.

**Perché `exec`: letto, e misurato per il limite di un passo.** Nella fonte del runner (`actions/runner` v2.338.2), al
limite di un passo e all'annullamento di un job il runner manda `SIGINT` **al solo pid del processo del passo**, aspetta
fino a 7,5 s, poi `SIGTERM` e fino a 2,5 s, poi `SIGKILL`, sempre a quel pid (`src/Runner.Sdk/ProcessInvoker.cs`). Il
processo del passo è la shell; con `exec` la shell gli lascia il suo pid, e il lanciatore è il processo che il runner
segnala. Alla fine del job il runner uccide ogni processo nuovo con `RUNNER_TRACKING_ID` del job. Le righe sono in M9.5b,
«Come il runner ferma un passo». **Misurato** sul runner 2.338.2, la stessa versione della fonte letta, dai tagli della
decisione 162 (giro 46539909244), su macOS e su ubuntu: al limite il `SIGINT` arriva al lanciatore, e dal lanciatore al
comando; il `SIGTERM` 7,5 s dopo; con un comando che li ignora tutti e due il passo finisce 15 s dopo il limite — 7,5 più
2,5 più i 5 s che il runner aspetta quando, uscito il processo del passo, qualcun altro tiene aperti i suoi flussi
(`ProcessInvoker.cs` :487–497) —; e la pulizia di fine job nomina il comando e suo figlio, anche quello in un'altra
sessione. L'annullamento di un job resta letto, non misurato.

**Il campionatore della macchina esce** con M9.5b (decisione 160): era entrato per vedere un runner che cade, e per quel
guasto non era uno strumento.

### 3. La guardia: su un Mac la suite non parte nella sessione di `launchd`

La prima cosa di `pytest_configure` in `tests/conftest.py`, nel processo principale e non nei worker di xdist, prima
della raccolta. Legge il kernel, `sys.platform`; **solo su `darwin`** legge le sessioni, con `os.getsid(0)` e
`os.getsid(1)` (`tests/machines.py`). Se la suite è nella sessione del pid 1, solleva `pytest.UsageError` con la frase
che dice perché e nomina `COMMAND`: pytest scrive «ERROR: …» ed esce con 4. **Se la lettura fallisce, la suite non parte**,
con una frase sua che dice che cosa non si è letto e l'errore: una guardia che al primo errore lascia passare sembra attiva
e non può scattare. Fuori da `darwin` non legge niente e non dice niente. Legge il kernel e non il sistema perché `make
check-linux` finge `platform.system()` ma non `sys.platform`, e il kernel resta XNU.

### 4. Perché basta una sessione sua

**La lettura della fonte** (xnu-12377.1.9, `bsd/kern/kern_proc.c`). In `fixjobc` la sessione che conta è quella del gruppo
del processo (`mysession = pgrp->pg_session`, :3018), e il conto del gruppo cambia solo se il gruppo del padre è un altro
**e** la sessione del padre è la stessa: `hispgrp != pgrp && hissess == mysession` (:3046). Per i gruppi dei figli vale la
stessa condizione (`fixjob_callback`, :2996). `orphanpg` (:3163) manda i segnali solo quando un conto scende a zero, e solo
se un membro è fermo. Quindi un processo del gruppo della suite, in una sessione sua, adottato da `launchd` (sessione 1),
uscendo non tocca il conto del suo gruppo; i conti che la sua uscita può toccare sono di gruppi nella sessione della suite,
mai il gruppo del runner.

**I giri che la misurano**, nel giro della 138:
- il giro micro **45929738560**: «sessione-sua» (140279337526, 140279337311), la stessa sequenza di «riproduzione» in una
  sessione nuova, arriva a «ancora vivo» con lo sleep fermo ancora in stato T, e dtrace non vede nessun segnale 1;
- il Diag **45929738415**: «sessione-sua», `make check` in una sessione nuova, nessun runner perso (140279337131,
  140279337443, 140279337524 arrivati; 140279337331 appeso col runner vivo).

La lettura da sola non basta, e i giri da soli non dicono perché: valgono insieme.

### 5. Il numero

Il primo numero libero era 0075, ma `docs/milestones/M13.11.md` lo promette a M13.11 («l'ADR di M13.11 è il 0075»), con il
pagamento del debito di ADR 0066 §10. Questo ADR è lo 0076, e **viene prima dello 0075 nel tempo**. Se il branch arrivasse
al merge con M13.11 ancora Proposta, main avrebbe lo 0076 senza lo 0075. L'indice lo regge: vuole i numeri in ordine
crescente, non senza buchi.

### 6. Ciò che questo ADR dichiara e non risolve

- **Il prodotto da `launchd`.** ELA non manda `SIGSTOP` a nessuno, ma il giorno che partisse da `launchd` avrebbe lo stesso
  gruppo. È un punto **in conto a M17.3**, scritto nel suo documento: chi farà partire ELA da `launchd` le dà una sessione
  sua, oppure scrive perché nessun processo del suo gruppo può trovarsi fermo. Non è un debito datato: oggi non fa danno,
  perché `launchd` è murato da ADR 0029 §16 ed ELA non ferma nessuno.
- **Linux.** La regola del kernel di Linux è un'altra, e non è misurata. Il lanciatore gira anche sul runner ubuntu; la
  guardia no.
- **La regola del kernel non ha test.** La sessione di `launchd` non si costruisce in un test: la tengono i giri per id del
  §4.
- **Il lanciatore non uccide.** Dopo aver girato un segnale aspetta: nessun tempo suo, nessun `SIGKILL` al gruppo. Un
  `SIGKILL` al gruppo non arriverebbe a ciò che la suite lancia in gruppi o sessioni sue, i browser: sarebbe una mezza
  difesa col nome di una intera. Quella intera è la pulizia di fine job del runner, che la verifica della 162 ha misurato
  col comando sordo (§2). Il limite dell'attesa del lanciatore è il `SIGKILL` del runner.
- **Il lanciatore aspetta il figlio**, non che il gruppo si svuoti: un nipote che resta nel gruppo non lo trattiene.
- **Al limite del passo, con la suite**: la misura dei tagli della decisione 162 (giro 46539909244), che prende qui il
  posto della finestra di 10 s letta. **Il suo perimetro**: un taglio per sistema, a sei minuti, con la suite al 14 % su
  macOS. Il passo finisce 7,6–7,9 s dopo il limite; il `SIGINT` non ferma la suite in 7,5 s, la ferma il `SIGTERM`; il
  lanciatore esce da sé con 143, prima del `SIGKILL`; non resta vivo nessun processo, e il log della suite arriva coi test
  in volo. Le righe d'interruzione di pytest, come fatto e senza una causa: su ubuntu ci sono, all'istante del `SIGTERM`;
  su macOS no. **«Non resta nessuno» è ciò che si è visto lì, non una garanzia**: un taglio più avanti, con un browser in
  volo in una sessione sua, può lasciare processi, e li prende la pulizia di fine job, per `RUNNER_TRACKING_ID`.
- **Dopo il `SIGKILL` del runner**, con la suite vera, non si è mai visto: l'ha misurato solo il comando sordo (§2), che
  dopo il passo resta vivo con suo figlio finché la pulizia di fine job non li nomina tutti e due.
- **Chi lancia la suite fuori dalla CI** — un `pytest` a mano, `make check`, `make check-linux` — sta nella sessione di chi
  l'ha aperto, che da un terminale è la sessione del login e non quella di `launchd`. La guardia c'è per gli altri casi:
  un runner installato come servizio, un LaunchAgent.

### 7. I test

- `tests/test_own_session.py`: il lanciatore con figli veri in una cartella del test, dentro i recinti di M13.17b, e ogni
  gruppo ucciso e aspettato alla fine; il giro dei segnali per iniezione; la libreria standard; la guardia con il kernel e
  la lettura iniettati (`test_on_darwin_in_the_session_of_launchd_the_suite_does_not_start`,
  `test_off_darwin_nothing_is_read_and_nothing_is_said`,
  `test_on_darwin_a_reading_that_fails_stops_the_suite_and_says_what_and_why`), e la guardia prima cosa della suite
  (`test_the_guard_is_the_first_thing_the_suite_does`).
- `tests/test_machines.py`: su un Mac la lettura dà 1 per `launchd`
  (`test_on_a_mac_the_session_of_launchd_is_1_and_the_suite_s_is_another`).
- `tests/docs/test_adr_ci_runner.py`: il passo, con i suoi casi negativi
  (`test_a_step_that_does_not_exec_the_launcher_or_a_launcher_elsewhere_is_found`).
- `tests/docs/test_adr_own_session.py`: questo ADR.

## Conseguenze

- Su un runner della CI la suite non condivide più il gruppo né la sessione del runner: un suo figlio fermo non può più far
  mandare `SIGHUP` a Runner.Listener.
- Su un Mac, chi lancia la suite dalla sessione di `launchd` la vede rifiutare, con il comando per lanciarla bene.
- Il runner, al limite del passo, segnala il lanciatore, e il lanciatore gira il segnale alla suite: prima di M9.5b,
  senza lanciatore, il segnale arrivava al solo bash del passo.

## Alternative considerate

- **Togliere i `SIGSTOP` dai test.** Il difetto non è nei test: fermare il driver è il modo di costruire un driver che non
  risponde. E un `SIGSTOP` futuro, in un test qualunque, rifarebbe cadere il runner.
- **Una sessione nuova senza lanciatore**, con un `python3 -c` che fa `setsid` ed `exec` di make, come nei giri di
  diagnosi. Funziona per la caduta, ma il runner segnala il processo del passo, e la suite in un'altra sessione non lo
  sentirebbe: al limite del passo resterebbe viva.
- **Un lanciatore che uccide il gruppo** dopo un tempo suo: vedi il §6.
