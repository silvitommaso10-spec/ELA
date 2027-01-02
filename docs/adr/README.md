# Architecture Decision Records

Ogni decisione architetturale significativa viene registrata qui (spec §48: "ogni modifica
architetturale significativa deve essere documentata"). Un ADR è immutabile: se una decisione
cambia, si scrive un nuovo ADR che sostituisce il precedente.

## Indice

| ID | Titolo | Stato |
|----|--------|-------|
| [0001](0001-stack.md) | Stack tecnico del Core | Accettata |
| [0002](0002-architecture-rules.md) | Regole di dipendenza e come vengono verificate | Accettata |
| [0003](0003-domain-model.md) | Forma del domain model: identità, tempo, immutabilità, ordine del rischio | Accettata |
| [0004](0004-task-transitions.md) | Transizioni di stato del Task e forma della funzione `transition` | Accettata |
| [0005](0005-ports.md) | Forma dei ports: async dove c'è I/O, errori nominati, tool senza Guardian, fake in `ela.testing` | Accettata |
| [0006](0006-persistence.md) | Persistenza: SQLAlchemy async su SQLite, ORM separato dal dominio, migrazioni alembic | Accettata |
| [0007](0007-audit-log.md) | Audit log persistente: hash chain, quattro livelli di append-only | Accettata |
| [0008](0008-task-engine.md) | Task Engine: tabella delle operazioni, idempotenza, ordine delle scritture, heartbeat come evento, piano persistito, recovery | Accettata |
| [0009](0009-task-graph.md) | Task Graph: DAG degli step, stato derivato dalla trail, operazioni per step, propagazione dei fallimenti | Accettata |
| [0010](0010-capability-catalogue.md) | Catalogo delle capability v0.1: registro immutabile, port ridotto, validazione JSON Schema, rischio massimo MEDIUM | Accettata |
| [0011](0011-permission-guardian.md) | Permission Guardian: catalogo, policy v0.1 per rischio, scope, autorizzazioni, fail-safe, audit delle decisioni | Accettata |
| [0012](0012-authorizations.md) | Autorizzazioni: nascita da un'Approval, consumo atomico, invariante del grant monouso | Accettata |
| [0013](0013-executor.md) | Executor: uno step per chiamata, grant scelto e consumato prima del tool, ordine delle scritture, `ToolRegistryPort` e `AuthorizingGuardianPort`, tool v0.1 e workspace, regola 16 | Accettata |
| [0014](0014-verification.md) | Verification: condizioni di successo come vocabolario chiuso per capability, `VerifierPort` e `VerifierRegistryPort`, verifica prima di `complete_step`, verifica fallita → task FAILED, `EXECUTION_VERIFIED`, regole 17 e 18 | Accettata |
| [0015](0015-approval-and-result-persistence.md) | Persistenza di Approval ed ExecutionResult: `ApprovalStore` ed `ExecutionResultStore`, la risposta dallo store, ripresa di uno step interrotto, finestre 5, 7b, 8, 8a–8c e 9a riparate, richieste scadute in `recover()`, regola 19 | Accettata |
| [0016](0016-device-registry.md) | Device Registry: disponibilità derivata dall'heartbeat, nodo `local` deterministico, tabella `devices` | Accettata |
| [0017](0017-device-orchestrator.md) | Device Orchestrator: filtri di idoneità, punteggio esplicito per i criteri di §17, attesa invece di fallimento, eventi `DEVICE_SELECTED`/`DEVICE_UNAVAILABLE`, regole 20–22 | Accettata |
| [0018](0018-step-arguments.md) | Gli `arguments` di uno step stanno nel piano (`TaskStep.arguments`): ciò che è autorizzato è ciò che è eseguito, anche dopo un crash; regola 23 | Accettata |
| [0019](0019-task-runner.md) | Task Runner: un ciclo ri-entrante che non scrive nulla di suo, `device_id` fino all'executor e all'audit, finestre R1–R9 | Accettata |
| [0020](0020-provider-anthropic.md) | Provider Anthropic: `ProviderStatus` dichiarato, chiave solo da `ELA_ANTHROPIC_API_KEY`, retry di ELA con backoff, costo stimato in `Decimal`, vocabolario chiuso degli errori nel port, regola 24 | Accettata |
| [0021](0021-started-protocol-and-model-complete.md) | Protocollo STARTED per i tool che non si possono rifare, `ProviderUsage` da `Outcome` all'audit, `Outcome.retryable`, tool e verifier di `model.complete`, regola 25 | Accettata |
| [0022](0022-model-router.md) | Model Router: `task_type` come argomento, tabella di rotte su profili, fallback sulla disponibilità dichiarata, `ELA_ANTHROPIC_MODEL` ritirata, regola 26 | Accettata |
| [0023](0023-composition-root-and-api.md) | Composition root, configurazione unificata e API locale: `ela.composition`, `ela.api`, token statico su loopback, regola 27 | Accettata |
| [0024](0024-cli.md) | La CLI di ELA: un client dell'API locale, `ela.cli`, `AuditVerifier` e le rotte `/devices` e `/audit/verify`, quattro codici di uscita, regola 3 estesa e regola 28 | Accettata |
| [0025](0025-phase-8-debts.md) | I debiti di Fase 8: `TaskRepository.count`, `AuditLog.read(newest_first=)`, `ExecutionResultStore.for_task` con `GET /tasks/{id}/results` e `ela task results`, `ELA_NOTES_SCOPE` e `ELA_DECISION_TTL_SECONDS`, regola 29 | Accettata |
| [0026](0026-placement-as-data.md) | Il piazzamento come dato: `PlacementDecision`, `ensure_placed` e `confirm`; il confronto del token a tempo costante; regole 30 e 31 | Accettata |
| [0027](0027-exemptions-withdrawn.md) | Le esenzioni senza codice dietro, ritirate (regole 6, 15, 16, 21); la tabella `CONSTANTS` che se ne accorge, e il criterio dell'attore legittimo | Accettata |
| [0028](0028-perception-core.md) | Il primo contatto con l'hardware: la sonda isolata, lo stato con la sua causa, e il criterio dell'audit (regole 32–34) | Accettata |
| [0029](0029-screen-capture.md) | La prima lettura di contenuto: l'artefatto che si può verificare, il figlio che non è nostro, e la credenza che non decide (regola 35) | Accettata |
| [0030](0030-screen-text.md) | Comprendere ciò che si vede: il contesto che non costa un permesso, il figlio che torna nostro, e l'artefatto che eredita (regola 36) | Accettata |
| [0031](0031-runner-parity.md) | La copertura non dipende dal runner: una scelta di piattaforma è un'istruzione, non un'espressione (regola 37) | Accettata |
| [0032](0032-context-core.md) | Il contesto che si ricalcola: le assenze derivate, il confine con la memoria, e le due porte chiuse (regole 38 e 39) | Accettata |
| [0033](0033-voice-out.md) | La prima uscita verso il mondo fisico: la meccanica non si compra separata dal cervello, la porta chiusa prima della stanza, e un verifier che dichiara cosa non prova (regola 40) | Accettata |
| [0034](0034-voice-online.md) | La voce di §9: due capability perché un consenso non si eredita, un audio che non ha un nome, e la ricevuta di ciò che il fornitore conserva (regole 41–43) | Accettata |
| [0035](0035-node-refresh.md) | La riga di un nodo ha due metà: `ensure_local` riconcilia quella dichiarata e non tocca quella osservata, due eventi di audit col diff completo, la ragione di un'attesa fino all'utente (regola 44) | Accettata |
| [0036](0036-listening.md) | L'ascolto: un trascrittore converte l'assenza di segnale in parole, quindi il picco decide prima di lui; l'audio non si tiene, un port solo, la regola 45 e il debito di ADR 0035 §7 saldato | Accettata |
| [0037](0037-node-identity.md) | L'identità dei nodi: ELA sulla rete, un segreto per macchina, la revoca | Accettata |
| [0038](0038-work-protocol.md) | Il protocollo del lavoro: la chiamata al tool fatta da lontano, la scadenza che decide per chi tace, la sensibilità del task, la suite di conformità; rivede ADR 0017 §8 per il task | Accettata |
| [0039](0039-node-macos.md) | Il nodo macOS: dove vive il codice di un nodo, dove tiene il segreto (un file, non il portachiavi — misurato), la terza specie di comando, e che cosa fa quando il Core tace | Accettata |
| [0040](0040-node-windows.md) | Il nodo Windows: la piattaforma la sceglie la composizione, il segreto sotto l'ACL della cartella, la voce da stdin, un nodo che dichiara solo ciò che la sua macchina sa fare (regola 54), e il vocabolario chiuso dei codici sul filo | Accettata |
| [0041](0041-parallel-suite.md) | La suite in parallelo: `-n auto` con gli stessi gate, un test che non condivide niente con un altro, il controllo Linux sulla CI, e il debito della suite che aspetta | Accettata |
| [0042](0042-design-system.md) | Il design system: una cartella che non è Python, un file di token da cui il resto deriva per intero, tre liste lette dalla loro fonte, e i nomi dei livelli di attenzione | Accettata |
| [0043](0043-companion.md) | Il companion iPhone: un ruolo imposto nel registro, un cookie come portatore, pagine servite dal Core, e un campanello che suona un metodo | Accettata |
| [0044](0044-command-center.md) | Il Command Center: una terza identità nel registro, un tetto derivato dal socket, due regole che smettono di nominare un file, e un'impronta che suona | Accettata |
| [0045](0045-filesystem-and-high.md) | Il filesystem fuori dalla workspace e il primo HIGH: la riga che chiede a ogni uso, lo scope legato al fatto, un codice che smette di mentire, e un appunto che deve fallire | Accettata |
| [0046](0046-consumption.md) | Il grant di un sì si consuma: la regola del consumo derivata dalla domanda, un sì che non copre due effetti, e le righe che il merge di M13.1 ha reso false | Accettata |
| [0047](0047-terminal.md) | Il terminale: un comando è `argv`, i programmi ammessi sono lo scope, e la domanda nomina ciò che girerà | Accettata |
| [0048](0048-travelling-action.md) | L'azione che viaggia: il verifier dove avviene l'effetto, il battito di `local`, e il lock di un task senza fessura | Accettata |
| [0049](0049-finished-on-the-homes.md) | Un esito finale resta sulle superfici che elencano i task: l'ora dell'esito scritta con lo stato, gli ultimi N, e una domanda che prende un nome | Accettata |
| [0050](0050-sheets-inside-the-page.md) | La pagina di chi non è ancora nessuno porta i suoi fogli: dentro la risposta, ammessi dal loro hash, e nessuna rotta che risponda a nessuno | Accettata |
| [0051](0051-steps-handled.md) | Gli step di una corsa sono quelli che ha trattato: la parola dice ciò che il campo contiene, e il vuoto non dice chi ha chiuso il task | Accettata |
| [0052](0052-browser.md) | Il browser: un profilo vuoto per ogni step, il sito della domanda, e un click inviato che il verifier guarda riuscire | Accettata |
| [0053](0053-ci-runner.md) | Il runner della CI ha una versione scritta: Ubuntu fissato prima del 2026-10-19, le azioni aggiornate, e Ubuntu 26 misurato quando Playwright lo supporta; un debito datato a carico di M6.3c | Accettata |
| [0054](0054-stopped-midway.md) | Il «ferma» a metà corsa: la fermata arriva al tool prima del suo punto di non ritorno; e il runner della CI con una versione scritta | Accettata |
| [0055](0055-the-reason-of-an-end.md) | La ragione di una fine è quella della transizione che ha chiuso il task: la stessa alla chiusura e alla porta, con il codice dell'errore; e un risultato che non è riuscito dice perché | Accettata |
| [0056](0056-the-author-is-not-in-the-product.md) | Niente di chi ha scritto ELA in ciò che installa e serve: un test per ciò che una macchina riconosce, il catalogo dell'audizione nella configurazione, la provenienza di una misura in `docs/` | Accettata |
| [0057](0057-spending-cap.md) | Il tetto di spesa: una riga del Core, il caso peggiore prenotato nella `STARTED`, e i modelli 5.5 | Accettata |
| [0058](0058-planner.md) | Il Planner: una chiamata di `model.complete` in un task figlio, un piano validato prima della porta, e chi l'ha scritto | Accettata |
| [0059](0059-the-reason-on-every-route.md) | La ragione di una fine su ogni rotta che porta lo stato di un task: una lettura sola nell'engine, chi ha detto no col nome del registro, e sotto il tetto solo parole di ELA | Accettata |
| [0060](0060-guided-browser.md) | Il browser guidato dal modello: una sessione di Claude Code lanciata da ELA, ogni gesto un task figlio deciso dal Guardian, e ogni chiamata della sessione pesata sulla prenotazione prima di lasciare il Mac | Accettata |
| [0061](0061-haiku-5-5.md) | Haiku 5.5 nel listino: due fasce di prezzo, il caso peggiore che le conosce, e i byte di una chiamata accanto al suo usage | Accettata |
| [0062](0062-policies.md) | Le policy di §59: una riga che Tommaso scrive, con i suoi confini e una fine, rende autonoma un'azione `MEDIUM` senza abbassarne il livello | Accettata |
| [0063](0063-browser-with-your-accounts.md) | Il browser con i tuoi account: un Chrome di ELA che dura, le password che restano in Bitwarden, e una sessione che copre le sue letture | Accettata |
| [0064](0064-browser-boundary.md) | Il confine del browser: guardare, non rifare | Accettata |
| [0065](0065-browser-steps.md) | Il browser a più passi: ogni elemento aspettato, ciò che il sì ha nominato, la pagina che dura fra gli step, il login chiesto dal modello | Accettata |
| [0066](0066-browser-files.md) | I file dal browser, e la pagina del browser che non è un sito | Accettata |
| [0067](0067-three-models.md) | Il listino senza Haiku 4.5: tre modelli, un id che non nomina niente, e un budget che sta in ogni modello | Accettata |
| [0068](0068-policies-on-high.md) | Le policy di chi usa ELA arrivano alle azioni HIGH | Accettata |
| [0069](0069-suite-discipline.md) | La disciplina della suite: un posto solo per gli skip, i test che aspettano un evento, e il costo di un binario vero | Accettata |
| [0070](0070-the-door-closes-at-the-answer.md) | La porta degli scaricamenti si dice chiusa alla risposta del browser | Accettata |
| [0071](0071-policies-on-login-and-files.md) | Le policy di chi usa ELA arrivano al login e ai file dal browser | Accettata |
| [0072](0072-a-closing-has-a-limit.md) | Una chiusura del browser ha un limite | Accettata |
| [0073](0073-the-profile-forgets-its-downloads.md) | Il browser del profilo dimentica i suoi scaricamenti prima di ogni lancio guidato | Accettata |
| [0074](0074-filesystem-up-to-the-home.md) | Il filesystem fino alla home di chi usa ELA: un elenco di cartelle, i posti di ELA a ogni uso, e un limite a ogni attesa del disco | Accettata |
| [0075](0075-the-browser-on-a-node.md) | Il browser di ELA su un nodo: il Chrome installato di un PC Windows, senza account, con il verifier sul nodo | Proposta |
| [0076](0076-the-suite-in-its-own-session.md) | La suite gira in una sessione sua | Accettata |
| [0077](0077-the-worst-case-always-has-an-amount.md) | Il caso peggiore ha sempre un importo | Accettata |
| [0078](0078-no-test-reaches-what-is-not-its-own.md) | Nessun test raggiunge ciò che non è suo | Accettata |
| [0079](0079-the-profile-on-a-node.md) | Il profilo di ELA su un nodo Windows: la cartella, il Chrome installato, la finestra del login | Proposta |
| [0080](0080-the-stop-on-a-node.md) | La fermata fino al nodo: la domanda prima del punto | Proposta |
| [0082](0082-the-page-held-on-a-node.md) | La pagina tenuta su un nodo fra due step | Proposta |
| [0083](0083-a-session-works-on-a-project.md) | Una sessione lavora su un progetto, dentro i recinti del kernel | Accettata |
| [0084](0084-a-project-from-a-sentence-to-its-last-stage.md) | Un progetto, dalla frase all'ultima tappa: i fatti, i due sì, il controllo | Accettata |
| [0085](0085-the-work-goes-to-github.md) | Il lavoro di un progetto va su GitHub: una chiave, un branch, e un sì | Accettata |
| [0086](0086-opus-5-6-and-sonnet-5-6.md) | Opus 5.6 e Sonnet 5.6 al posto dei 5.5, e l'`effort` che lo scrive il modello | Proposta |
| [0087](0087-the-memory-in-the-files-of-the-person.md) | La memoria sta in file della persona: chi li scrive è uno solo, la sua mano vince, e ciò che dimentica non torna | Proposta |
| [0088](0088-ela-learns-from-what-is-said.md) | ELA impara da ciò che è detto: un compito suo, con gli id al posto delle parole, e un sì prima di tutto | Proposta |
| [0090](0090-a-yes-that-really-expires.md) | Un sì che scade davvero: la durata dalla risposta, la domanda che torna dice perché, il modello di una sessione guidata | Accettata |
| [0091](0091-the-true-worst-case.md) | Il caso peggiore vero: una chiamata prenota ciò che porta, e la prima fatturata oltre il suo conto riporta ELA alla finestra | Proposta |
| [0094](0094-the-tests-wait-for-an-event.md) | Le ventidue attese aspettano un evento, e un test della finestra che cade finisce e dice perché | Accettata |
| [0097](0097-no-time-passes-in-silence.md) | Nessun test lascia passare del tempo in silenzio | Accettata |
| [0098](0098-the-callers-time-ends-with-the-answer.md) | Il tempo di chi aspetta finisce con la risposta, non con la chiusura | Accettata |

## Template

Nome file: `NNNN-titolo-breve.md` (numero progressivo a 4 cifre).

```markdown
# NNNN. Titolo della decisione

- **Stato:** Proposta | Accettata | Deprecata | Sostituita da NNNN
- **Data:** AAAA-MM-GG
- **Riferimenti spec:** §N, §M

## Contesto

Qual è il problema o la forza in gioco che richiede una decisione.

## Decisione

Cosa si è deciso, in forma attiva ("Usiamo X per Y").

## Alternative considerate

- **Alternativa A** — perché è stata scartata.
- **Alternativa B** — perché è stata scartata.

## Conseguenze

Effetti positivi, negativi e vincoli che la decisione introduce (inclusi i test di
architettura che la rendono verificabile).
```
