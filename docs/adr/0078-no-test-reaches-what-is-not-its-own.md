# 0078. Nessun test raggiunge ciò che non è suo

- **Stato:** **Accettata** il **2026-12-02**, con un commit suo, sul branch `riparazioni-piccole-di-dicembre` (decisione
  39 del revisore); Proposta dallo stesso giorno, con il codice di [M7.1b](../milestones/M7.1b.md), `496c903`. **La
  prova a mano del branch è passata a `3386bd0`**, l'ultimo commit del branch su origin, con l'albero pulito: la sezione
  36 di `docs/GETTING_STARTED.md`, con `scripts/prova_m13_14b.py` (`~/Downloads/prova-m13.14b-20261202-183441.txt`: 6
  PASSATI al primo giro, 0 FALLITI, 0 no, 0 SALTATI). **La mano della prova non ha visto niente di lui**: cambia
  `tests/` soltanto, e la prova guarda l'ELA di Tommaso. **Chi lo tiene, per id**: il giro di diagnosi 46889567870, su
  ubuntu-24.04 e windows-latest, letto prima del codice; la suite, nella CI 46903637027 a `3386bd0`, verde sui tre job —
  ubuntu 143539701572, Windows 143539701130, macOS 143550873220 al tentativo 2, dopo il job 143539701674 mai partito,
  rifatto partire una volta —, e in `make check` a `3386bd0`, letto intero; **R7**, i due test della porta del proactor,
  gira solo nel job di Windows, 143539701130, ed è verde lì. **A voce alta**: dopo quei giri sono cambiati solo `docs/`
  e `tests/`, nei commit della chiusura del branch, questo compreso: le righe «Stato:» e l'indice dei due ADR del
  branch, i loro test — `tests/docs/test_adr_worst_case.py` e `tests/docs/test_adr_no_test_reaches.py` —, e i documenti
  della chiusura: le cinque milestone, il CHANGELOG, la ROADMAP e `docs/STATO.md`.
- **Data:** 2026-12-02
- **Riferimenti spec:** §51, §57, §58
- **Milestone:** [M7.1b](../milestones/M7.1b.md)

## Contesto

M7.1 (ADR 0020) ha reso inutilizzabili per ogni test i trasporti di `httpx2`, il client dell'SDK del fornitore; M8.1 vi ha
aggiunto quelli di `httpx`, e da M13.17b il rifiuto vale per ogni fixture di ogni ambito: un client vero del fornitore
fallisce forte invece di spendere. M13.17b ha messo un recinto al socket, ma solo con uno script di `scripts/` sulla pila;
la sua risposta 34 ha scritto il resto: **un test senza uno script che apre un socket con un altro client — `urllib`,
`http.client`, un socket — non lo ferma niente**, e alcune frasi di ADR accettati lo dicevano più largo del vero (sotto,
«Righe riviste»).

Il censimento di M7.1b, a `c54ea19`, ha trovato i posti che un test attraversa senza uno script e che aprono una
connessione: un `urlopen` di `localhost` verso un ascolto del test avvolto da `ssl`; i client verso l'ascolto di un figlio
in un test dei recinti, il cui esito il test inghiotte; e, su Windows, il `socketpair` di ripiego di ogni ciclo di
asyncio, che si collega a un ascolto del processo stesso. Le misure: sul Mac, M1–M5 (`localhost` dà prima 127.0.0.1; un
rifiuto al socket esce avvolto in un `ExceptionGroup` da anyio; `ssl` stacca il socket legato e il descrittore va in un
altro oggetto; con `::1` primo, un rifiuto da porta chiusa lascia arrivare ogni client, un `AssertionError` li ferma
tutti); il giro di diagnosi 46889567870, su ubuntu-24.04 e windows-latest: **`localhost` dà `::1` per primo su tutti e
due**, il rifiuto da porta chiusa lascia arrivare ogni client misurato, il ciclo del proactor fa un `connect` solo verso un
ascolto del processo, e la porta del proactor rifiuta prima della chiamata vera.

## Decisione

### 1. La regola di un test

Un test, **in qualunque filo** — la regola di un test non guarda la pila —, alle stesse porte del recinto degli script:

1. **verso un ascolto che questo processo ha legato e tiene**, o uno che il test ha nominato con `script_may`: **passa**;
2. **verso il loopback** — 127.0.0.0/8, `::1` — **che non è un ascolto del processo**: `ConnectionRefusedError`, che
   nomina l'indirizzo e M7.1b. La connessione non si fa; per un client è una porta chiusa, e passa all'indirizzo dopo di un
   nome. `connect_ex` risponde col codice di una porta chiusa, com'è il suo modo;
3. **verso ogni altro indirizzo**: `AssertionError(NO_NETWORK)`, **il rifiuto di M7.1, con la frase di sempre**;
4. **un nome che non è di questa macchina**, chiesto al resolver: lo stesso rifiuto, **prima** del resolver.

Con uno script sulla pila vale il recinto degli script, com'è: più stretto — le esenzioni nominate, una `BaseException`.
La regola è `judge_a_test` di `tests/script_fences.py`.

### 2. Un ascolto del processo, anche quando l'oggetto che l'ha legato è stato sostituito

`ours()` riconosce un ascolto anche dal **descrittore registrato al `bind`** e dall'indirizzo che quel descrittore tiene
ancora, letto attraverso una vista che si stacca e non si chiude: `ssl` stacca il socket che è stato legato, e il
descrittore continua in un altro oggetto (la misura M4, ripetuta su ubuntu e su Windows dal giro di diagnosi). È ciò che
il docstring di `ours()` diceva già — «a listener this process bound and still holds» —, e vale anche per gli script.

### 3. Perché il loopback è una porta chiusa

Sul Mac `localhost` dà prima 127.0.0.1; su ubuntu e su Windows `::1`. Un `AssertionError` per il loopback fermerebbe un
client che va a `localhost` prima di arrivare a 127.0.0.1, dove il test ascolta (la misura M5, e il giro di diagnosi). Un
`ConnectionRefusedError` è ciò che il sistema direbbe di una porta chiusa: **risponde a `localhost` per costruzione,
qualunque sia l'ordine**, e la connessione non si fa comunque.

### 4. Le porte

`socket.socket.connect` e `connect_ex`, `sock_connect` del ciclo proactor di asyncio — su Windows le sue connessioni non
passano da `connect` — e `socket.getaddrinfo`: le stesse di M13.17b. I trasporti di `httpx` e `httpx2` restano rifiutati
**prima**, com'erano: `tests/security/test_no_network.py` non cambia.

### 5. Ciò che il recinto non vede, per nome

- **Il loopback verso un ascolto del test resta aperto**: non si chiama «nessun test apre un socket».
- Le connessioni **dei processi figli** — i browser, il driver di Playwright, `ela serve`, `claude`: una guardia nel
  processo non le vede.
- Le **altre porte del resolver** — `gethostbyname`, `gethostbyaddr` e la loro famiglia: oggi le attraversa solo
  `getfqdn`, su un letterale del loopback, da `HTTPServer`.
- Un **datagramma** senza `connect`; un client che usasse `_socket.socket` invece di `socket.socket`, o un'estensione in C.
- Un socket **del dominio Unix**, che non è una connessione alla rete.

### 6. Il costo

**Non misurato** (risposta 25 del revisore). La ragione è **un riferimento, non una misura**: le porte sono le stesse di
M13.17b, le cui porte della decisione 12 sono state misurate allo 0,361 % a `dd33ead`, e la regola nuova aggiunge una
ricerca in un insieme a chiamate che ci passano già.

## Alternative considerate

- **La frase vera, e nessun recinto**: lascerebbe aperta anche la strada verso l'ELA accesa di chi lancia la suite, su
  127.0.0.1; con la regola di §1 è una porta chiusa.
- **Il loopback rifiutato come il mondo**, con `AssertionError`: misurato, ferma `localhost` dove `::1` viene prima —
  su ubuntu e su Windows (§3).
- **`ours()` per oggetto soltanto**: il `urlopen` di `test_the_boundary.py` verso il suo ascolto avvolto da `ssl` sarebbe
  rifiutato su 127.0.0.1 (la misura M4).
- **Un'esenzione per ogni test che raggiunge un figlio**: oggi nessun test ne ha bisogno; un'esenzione si nomina con
  `script_may` e si decide in review, mai in silenzio (risposta 24 del revisore).

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0020**, «Conseguenze» — «L'intera suite non può usare la rete: `tests/conftest.py` rende inutilizzabili i
  transport HTTP»: vera da M7.1b per ogni client del processo dei test, nei limiti di §5 (§1).
- **ADR 0023**, «Conseguenze» — «nessun test apre un socket»: un test apre un socket verso i suoi ascolti; ciò che non può
  raggiungere è ogni altra cosa, nei limiti di §5 (§1, §5).
- **ADR 0025** §8 — «una chiamata vera farebbe fallire il test da sola»: vera da M7.1b per ogni client, salvo ciò che §5
  nomina (§1).
- **ADR 0039**, «Alternative considerate» — «`tests/conftest.py` vieta il TCP a tutta la suite»: il TCP verso un ascolto
  del processo resta; il resto è vietato da M7.1b (§1).

Le altre conseguenze:

- **Nessun codice del prodotto**: cambia `tests/` soltanto. I file sono nell'«Implementazione» di
  [M7.1b](../milestones/M7.1b.md).
- **Nessuna regola di architettura, nessun port, nessuna rotta e nessun comando nuovo**: i conti di oggi sono quelli di
  ADR 0077.
