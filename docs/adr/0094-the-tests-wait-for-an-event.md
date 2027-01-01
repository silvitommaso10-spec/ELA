# 0094. Le ventidue attese aspettano un evento, e un test della finestra che cade finisce e dice perché

- **Stato:** **Accettata** il **2026-12-28**, con un commit suo, sul branch `m9.8-le-attese` (risposta 52 del revisore);
  Proposta dallo stesso giorno, con il codice di [M9.8](../milestones/M9.8.md), `8b37a41`. **Nessuna prova a mano**: cambia
  `tests/` soltanto, niente di ciò che ELA installa e serve — `src/` e `apps/`. **Chi lo tiene**: la suite, con `make check`
  a `e665ee1`, letto intero e verde, e i mutanti della tabella di M9.8. La CI del branch è il primo push, dopo questo commit.
  **Rivista da ADR 0097 (M9.12)** il 2027-01-01: §3 — il costo dei test di M13.9 è misurato e sta sotto la soglia (ADR 0097
  §5); §4 — le tre voci sono pagate, e l'elenco delle ventidue lascia il posto alla regola (ADR 0097 §1, §4).
- **Data:** 2026-12-28
- **Riferimenti spec:** §48, §51
- **Milestone:** [M9.8](../milestones/M9.8.md)
- **Continua:** ADR 0006 §13 (si aspetta un evento, mai una durata), ADR 0026 §6 (un tetto di tempo in un test misura la
  macchina). **Paga** le ventidue attese di ADR 0069 §5; **ridichiara** ciò che M9.8 non paga dei due debiti che aveva a
  carico, che passa a [M9.12](../milestones/M9.12.md) (§3, §4).

## Contesto

Il censimento di M9.5 aveva trovato ventidue funzioni di test in cui una durata decide il verdetto, e nessun elenco le
conosceva (ADR 0069 §5). Una durata sbaglia in due modi: su una macchina lenta fa **rosso un prodotto giusto**, o fa
**verde uno sbagliato**. Il primo si vede e costa un giro; il secondo non si vede, ed è dei più: quindici delle ventidue
restavano verdi con un prodotto sbagliato, una anche a macchina normale.

Il 2026-12-11 e il 2026-12-27 due di loro sono state rosse su macOS, nei giri 48687338529 e 52134186879 della CI. Il secondo
giro non ha detto perché: il test è caduto con due comandi in volo e non è più finito, fino al limite di tempo del job. La
causa è di Python 3.12: ucciso il browser finto, i due comandi vanno avanti e ognuno lancia un altro `ps`; il ciclo che si
chiude annulla tutto insieme, e un lancio annullato insieme al suo compito interno non torna più.

## Decisione

### 1. Le ventidue attese di ADR 0069 §5, pagate: ognuna aspetta un evento

Ognuna delle ventidue funzioni aspetta la cosa stessa — una grazia che comincia, un ciclo che si addormenta, un sito che
risponde —, e i nomi dei test non cambiano. La tabella, riga per riga, con l'evento, il rosso di prima e i mutanti, è nel
documento di [M9.8](../milestones/M9.8.md). La forma è in `tests/awaited.py`, che ha il suo test:

- **ogni attesa ha un tetto e dice che cosa non è arrivato**, con `first` o con un'affermazione sua: un prodotto sbagliato può non mandare mai il suo evento, e un test
  appeso non dice niente. Se un comando risponde prima dell'evento, il messaggio dice che cosa ha risposto;
- **«non succede niente, per quanto si aspetti» non si aspetta** (`much_later`): l'orologio del ciclo di asyncio è del test,
  e va avanti di un'ora a ogni giro. Scade ogni attesa a tempo del prodotto, anche una fatta a piccoli passi;
- **dove quell'orologio non arriva si conta**: un `ps` prende il suo tempo dal sistema, e un'uccisione può passare di lì.
  Mentre la grazia dura, ciò che ELA chiede al sistema è niente; e il kernel, a cui chiede se un browser non suo c'è ancora,
  risponde mille volte senza che cambi nulla;
- **ciò che un test ha avviato finisce con lui** (`ended`), anche se cade.

**Una durata non si allunga e non si accorcia**: nessuna delle ventidue è stata riparata così. **La ventesima tiene la sua
durata**, perché è del sito: quella pagina mostra il testo per quattro secondi. Il suo script è identico, e ciò che ora è del
test è l'orologio della pagina, fermo dal gesto allo sguardo.

**Che cosa si perde**, scritto nel documento di M9.8: un prodotto che misurasse un tempo suo con un orologio che non è quello
del ciclo, o che si stancasse dopo più passi di quanti il test ne lascia passare; e, nella ventesima, che ELA stia davvero
sotto i quattro secondi, che è un tempo della macchina.

### 2. Un test della finestra che cade finisce, e dice perché

La fixture di `test_account_window.py`, **prima di uccidere i processi, lascia andare ciò che l'adattatore ha in volo**: i
compiti che sono dentro il suo codice, anche avvolti da una coroutine del test, uno alla volta, e rilegge la lista finché è
vuota, al massimo venti volte. Mai tutti quelli del ciclo. I processi si uccidono comunque, e poi il test dice chi non se
n'è andato.

- **Chi non si lascia annullare esce dalla lista del ciclo**, con `asyncio._unregister_task`: ha il trattino basso, ed è
  documentata («Extending», *Task lifetime support*). Senza, il ciclo che si chiude lo aspetta per sempre, e il messaggio non
  esce mai.
- **Il compito che chiede non si guarda**: su CPython 3.12.14 `cr_await` di una coroutine che sta girando, sotto un generatore
  asincrono come il teardown di una fixture, fa cadere l'interprete. Riprodotto senza ELA.
- **Se l'adattatore cambia file, la chiusura non riconosce più nessuno**: il suo primo test lo vede, perché afferma che i due
  comandi in volo sono stati annullati, e non solo che la lista è vuota.

Il blocco di Python 3.12 resta possibile quando è ELA a spegnersi mentre lancia un programma: è del prodotto, e questo ADR non
lo tocca.

### 3. Un debito datato: il debito di ADR 0069 §4, ridichiarato — il costo dei test di M13.9

**Debito a carico di M9.12**, dichiarato il **2026-12-28**.

È il debito di ADR 0063 §12, che ADR 0069 §4 aveva messo a carico di M9.8: la parte dei test di M13.9 che non lancia un
binario aggiungeva il 10,46 % e il 10,13 % a un `make check` senza M13.9, sopra la soglia del 10 %. **I numeri, il metodo e la
regola restano quelli di ADR 0069 §3 e §4**, e chi paga misura, non stima. Non lo paga M9.8 perché M9.8 riscrive
`test_account_window.py`, il primo dei file che pesano, e `tests/tools/test_vault.py`: si misura dopo.

**La difesa più piccola**:
`tests/docs/test_adr_accounts.py::test_the_debt_of_the_cost_changes_hands_with_its_numbers_and_who_inherits_it_says_so`, che
tiene le tre righe di `docs/STATO.md` — le due vecchie, che dicono dove guardare, e questa, aperta — e che M9.12 lo nomina.

### 4. Un debito datato: il debito di ADR 0069 §5, ridichiarato — la regola, le letture dell'uscita e il criterio per tutta la suite

**Debito a carico di M9.12**, dichiarato il **2026-12-28**.

Di ADR 0069 §5 le ventidue attese sono pagate (§1). Restano tre voci, come quella sezione le scrive:

- **la regola** per cui un'attesa a durata nuova non entra in silenzio, la cui forma non è decisa;
- **le letture dell'uscita prima dello stato**, che a un fallimento danno un `KeyError` al posto della ragione;
- **il criterio per tutta la suite**: «nessun test aspetta una durata dove può aspettare un evento».

Passano a M9.12, che si apre quando `M13.11` e `M14.7` sono in `main`: la regola farebbe rossi i branch non ancora fusi.
**Quella riga di STATO dice «ridichiarato», e non che è pagata**: un pagamento è l'ultima parola su un debito, e tre voci non lo
sono.

**La difesa più piccola**: `tests/docs/test_adr_suite_discipline.py`. Le durate di ventuno non sono più nelle loro funzioni, e
della ventesima c'è chi ferma l'orologio; le ventidue hanno ancora il loro nome. Se una di quelle durate torna, **identica**, si
vede: una scritta in un altro modo no, e la regola per quelle nuove è di M9.12. Le quattro righe di STATO dicono ciò che §3 e §4
dicono.

## Alternative considerate

- **Una durata più lunga**: sposta il rosso su una macchina più lenta, e lascia verde lo stesso prodotto sbagliato.
- **Annullare tutti i compiti del ciclo** alla fine di un test che cade: è ciò che fa già il ciclo quando si chiude, ed è ciò
  che lo appende.
- **Un gancio nel prodotto** — un evento che ELA alzi per i test: `src/` avrebbe codice che serve solo alla suite. Gli eventi si
  costruiscono avvolgendo ciò che il prodotto già chiama.
- **Dire saldato il debito di §5**, e registrarne uno nuovo per il resto: STATO direbbe il falso di tre voci.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0069** §2 e §5 — le ventidue attese, `SlowEcho` fra loro, sono pagate (§1); §5 — «verifica che ciascuna delle ventidue
  attese sia ancora nella sua funzione»: il test è girato, e verifica che non ci siano più (§4); §4 e §5 — ciò che resta «lo
  paga M9.8»: lo paga M9.12 (§3, §4).

Le altre conseguenze:

- **Nessun codice del prodotto**: cambia `tests/` soltanto. Nessuna regola di architettura, nessun port, nessuna rotta, nessun
  comando, nessuna migrazione.
- **Chi scrive un test che aspetta** ha `tests/awaited.py`. Finché M9.12 non porta la regola, niente lo obbliga.
- **L'orologio e il selettore del ciclo sono di asyncio**: se una versione di Python li cambia, le prove cadono col messaggio
  del loro tetto.
