# ELA — stato del progetto

**Questo file è il punto di ripartenza.** Chi lo apre deve poter riprendere il lavoro senza
nessuna conversazione precedente: dove siamo, che cosa manca, e le decisioni che non stanno in
nessun ADR perché non sono decisioni tecniche.

Non è un posto dove si decide. La fonte di verità resta [`spec/ELA_spec.md`](spec/ELA_spec.md);
le decisioni stanno in [`adr/`](adr/README.md); che cosa entra in una milestone sta in
[`milestones/`](milestones/); che cosa ELA ha guadagnato, milestone per milestone, sta in
[`CHANGELOG.md`](CHANGELOG.md); com'è fatta sta in [`ARCHITECTURE.md`](ARCHITECTURE.md); e, ***dal
2026-11-13***, l'ordine delle milestone sta in [`ROADMAP.md`](ROADMAP.md). Qui ci
sono i puntatori, i conteggi, e **ciò che non ha nessun altro posto**.

**Cinque blocchi sono generati** leggendo il repository, con `scripts/generate_stato.py`, e
`tests/docs/test_stato.py` li riconfronta byte a byte a ogni `make check`: una milestone aggiunta,
una regola nuova, un debito saldato, una capability in più, e questo file fallisce finché non viene
rigenerato. **La §5 è scritta a mano** e lo dichiara: sono scelte dell'utente, e non esiste codice
da cui possano essere derivate. Il criterio è quello di `ARCHITECTURE.md`: *un documento che non
può accorgersi di essere diventato falso è decorazione* — e un punto di ripartenza falso è peggio
di nessun punto di ripartenza, perché chi lo legge non ha motivo di dubitarne.

Per rigenerare:

```
uv run python scripts/generate_stato.py
```

## 1. Dove siamo

- **v0.1.0**, taggata il 2026-09-07: un task nasce da un intento, riceve un piano, viene
  autorizzato, eseguito su un nodo, verificato e chiuso, e ogni passaggio lascia una riga in un log
  che si accorge se qualcuno lo riscrive. API su loopback dietro un token, CLI che la usa.
- **Dopo il tag, e fuori da qualunque release**, ELA ha guadagnato quattro cose: la **percezione**
  (Fase 10 — fotografa lo schermo, ne legge il testo sulla macchina, sa quali applicazioni l'utente
  sta usando, e compone il contesto di §44 dicendo quali fonti le mancano), la **voce** (Fase 11 —
  parla con `say` di macOS e con ElevenLabs, e ascolta il microfono restituendo un trascritto e non
  l'audio), i **nodi sulla rete** (Fase 12) e un **aspetto** (Fase 17). Quali milestone e in che
  stato è la tabella della §2; che cosa ciascuna ha portato è il [changelog](CHANGELOG.md). Non si
  riscrive qui: sarebbe una terza copia da tenere allineata.
- **ELA non gira più su una macchina sola** — la Fase 12 si è chiusa il 2026-09-20. Il Mac resta il
  **Core**, e ci resta per scelta (5.5); è anche un nodo, `local`, la cui riga la scrive il processo
  stesso all'avvio con un id deterministico *perché è questa macchina*. Accanto a lui un nodo
  remoto **può** esistere e **si autentica** con un segreto suo (M12.1), prende le chiamate del
  Core e le riporta (M12.2), e ne esistono due implementazioni vere — questo Mac come nodo (M12.3)
  e un **PC Windows** sulla tailnet (M12.4) —, più il **companion iPhone**, che nodo non è: guarda,
  risponde e non prende lavoro (M12.5). Il Device Orchestrator non sceglie più fra un candidato
  solo per costruzione: sceglie fra quelli che il registro ha, con i filtri e i punteggi di
  ADR 0017.
- **La chiave del modello ha un tetto** — M14.1, la prima della Fase 14: una chiamata che spende parte
  solo se il caso peggiore sta dentro il tetto del mese, scritto nel `.env` del Core (5.9).
- **Il ciclo di lavoro** è quello di `CLAUDE.md`: una milestone alla volta, SPEC → IMPLEMENTATION →
  TEST → REVIEW → COMMIT, su un branch di lavoro; il merge su `main` lo fa l'utente dopo revisione
  esterna. ~~`make check` in primo piano, una volta, alla fine della milestone, letto intero.~~ `make check`
  una volta, alla fine della milestone, letto intero: in primo piano se sta nel limite del comando, altrimenti in
  sfondo, con l'uscita intera in un file e una notifica sola alla fine (***rivisto il 2026-11-02***, la regola di
  `CLAUDE.md`: un comando in primo piano della sessione si interrompe a dieci minuti, e il pytest di `make check` ne
  ha presi quasi dieci). Il
  controllo Linux è la CI sul branch, verde prima del merge sui suoi **tre** job: `make check` su
  ubuntu e su macos, e — da M12.4 — la suite del nodo su `windows-latest`.

## 2. Le milestone

Lo stato è la riga `- **Stato:**` di ogni documento; il nome della fase è quello che il changelog
le dà, e una fase senza nome è una fase che non ha ancora consegnato una milestone fuori da
`Proposta`.

<!-- generato da scripts/generate_stato.py: le milestone -->

| Fase | Milestone | Stato | Che cosa porta |
|---|---|---|---|
| 0 — Il cantiere | `M0.1` | Implementata | Bootstrap del repository |
| 0 — Il cantiere | `M0.2` | Implementata | CI e template di milestone |
| 0 — Il cantiere | `M0.3` | Implementata | Framework di architecture test |
| 1 — Il dominio | `M1.1` | Implementata | Domain model |
| 1 — Il dominio | `M1.2` | Implementata | Task state machine |
| 1 — Il dominio | `M1.3` | Implementata | Ports |
| 2 — La memoria | `M2.1` | Implementata | Persistence SQLite |
| 2 — La memoria | `M2.2` | Implementata | Audit Log persistente con hash chain |
| 3 — Il motore | `M3.1` | Implementata | Task Engine |
| 3 — Il motore | `M3.2` | Implementata | Task Graph |
| 4 — Il permesso | `M4.1` | Implementata | Capability registry |
| 4 — Il permesso | `M4.2` | Implementata | Permission Guardian |
| 4 — Il permesso | `M4.3` | Implementata | Authorization e Approval |
| 4 — Il permesso | `M4.3b` | Implementata | Un sì che scade davvero |
| 5 — L'azione | `M5.1` | Implementata | Tool e pipeline dell'executor |
| 5 — L'azione | `M5.2` | Implementata | Verification |
| 5 — L'azione | `M5.3` | Implementata | Persistenza di Approval ed ExecutionResult |
| 6 — I nodi | `M6.1` | Implementata | Device Registry |
| 6 — I nodi | `M6.1b` | Implementata | Il nodo che non impara: una capability aggiunta dopo il primo avvio |
| 6 — I nodi | `M6.2` | Implementata | Device Orchestrator |
| 6 — I nodi | `M6.3` | Implementata | Task Runner: la camminata del grafo |
| 6 — I nodi | `M6.3b` | Implementata | `ela task run` dice «steps executed» di uno step che non ha eseguito |
| 6 — I nodi | `M6.3c` | Implementata | Un task fermato mentre il suo tool gira fa rispondere `run` con un `409`, e lascia lo step `RUNNING` |
| 6 — I nodi | `M6.3d` | Implementata | Il «ferma» di un task che non ha ancora un piano risponde `404` |
| 7 — Il modello | `M7.1` | Implementata | `ModelProvider` e provider Anthropic |
| 7 — Il modello | `M7.1b` | Implementata | Un test senza uno script sulla pila può aprire un socket verso il mondo |
| 7 — Il modello | `M7.1c` | Proposta | La chiave va solo all'indirizzo di Anthropic |
| 7 — Il modello | `M7.2` | Implementata | Protocollo STARTED e `model.complete` |
| 7 — Il modello | `M7.3` | Implementata | Model Router |
| 8 — La porta | `M8.1` | Implementata | Composition root, configurazione e API |
| 8 — La porta | `M8.2` | Implementata | CLI |
| 8 — La porta | `M8.2b` | Proposta | Una ragione arriva al terminale senza caratteri che lo comandano |
| 8 — La porta | `M8.3` | Implementata | Debiti raccolti di Fase 8 |
| 9 — Le liste che si accorgono di essere false | `M9.1` | Completata | Hardening: le difese |
| 9 — Le liste che si accorgono di essere false | `M9.2` | Proposta | Le liste che restano scritte a mano |
| 9 — Le liste che si accorgono di essere false | `M9.3` | Completata | Le esenzioni che si accorgono di essere false |
| 9 — Le liste che si accorgono di essere false | `M9.4` | Completata | Le finestre, i negativi, e la release v0.1 |
| 9 — Le liste che si accorgono di essere false | `M9.5` | Implementata | La disciplina della suite: gli skip che si accorgono di essere saltati, e i test che aspettano un evento |
| 9 — Le liste che si accorgono di essere false | `M9.5b` | Implementata | La suite in una sessione sua: un processo che la suite ferma non fa cadere il runner |
| 9 — Le liste che si accorgono di essere false | `M9.6` | Implementata | Niente di Tommaso nel codice: ciò che ELA installa e serve non porta le macchine e l'account di chi l'ha scritta |
| 9 — Le liste che si accorgono di essere false | `M9.7` | Proposta | Ogni blocco della guida che mostra un'uscita della CLI è confrontato con la CLI |
| 9 — Le liste che si accorgono di essere false | `M9.8` | Implementata | Le attese che nessun elenco conosceva |
| 9 — Le liste che si accorgono di essere false | `M9.8b` | Implementata | Un segnale che arriva un istante prima del sonno si perde |
| 9 — Le liste che si accorgono di essere false | `M9.9` | Implementata | Il log dei lanci: un lancio del browser che non arriva dice dove si è fermato |
| 9 — Le liste che si accorgono di essere false | `M9.10` | Implementata | La suite non rifà lo stesso lavoro a ogni prova |
| 9 — Le liste che si accorgono di essere false | `M9.12` | Implementata | La regola delle attese nuove, le letture dell'uscita, e il costo dei test di M13.9 |
| 9 — Le liste che si accorgono di essere false | `M9.13` | Implementata | Le attese che comprendono il lancio di un browser, e la fotografia di uno che non risponde |
| 9 — Le liste che si accorgono di essere false | `M9.14` | Implementata | La guardia delle prove non conta un `ps` che sta uscendo |
| 10 — La percezione | `M10.1` | Completata | Perception Core: fondamenta |
| 10 — La percezione | `M10.2` | Completata | Screen awareness: la prima lettura di contenuto |
| 10 — La percezione | `M10.3` | Implementata | Comprendere ciò che si vede: il contesto che non costa niente, e il testo che non esce |
| 10 — La percezione | `M10.3b` | Implementata | Una riga che `ela init` scrive, tolto il `#`, ferma l'avvio |
| 10 — La percezione | `M10.4` | Implementata | Il Context Core: comporre senza decidere, e dire ciò che non si sa |
| 11 — La voce | `M11.1` | Implementata | La voce che esce: ELA dice qualcosa, e non lascia traccia |
| 11 — La voce | `M11.2` | Implementata | L'ascolto: ELA apre il microfono, e tiene solo le parole |
| 11 — La voce | `M11.3` | Implementata | La voce di §9: la prima frase che esce da questa macchina |
| 12 — I nodi sulla rete | `M12.1` | Implementata | L'identità: provare chi si è, e poter smettere di esserlo |
| 12 — I nodi sulla rete | `M12.1b` | Implementata | STATO conta i comandi della CLI con una regola sua, e `ela voice` non c'è |
| 12 — I nodi sulla rete | `M12.2` | Implementata | L'assegnazione e il protocollo del lavoro: la chiamata al tool fatta da lontano, e il tempo che decide per chi tace |
| 12 — I nodi sulla rete | `M12.2b` | Implementata | Il rinnovo passa per la porta della consegna: una frase, un codice e un audit per ogni «non è tuo» |
| 12 — I nodi sulla rete | `M12.3` | Implementata | Il nodo macOS: questa macchina diventa un nodo, e il contratto si implementa invece di descriversi |
| 12 — I nodi sulla rete | `M12.3b` | Implementata | La cartella del segreto del nodo: `0o700` anche dove il Core non l'ha creata prima |
| 12 — I nodi sulla rete | `M12.3c` | Implementata | Chi legge l'alimentazione: un campo che l'orchestratore pesa e che nessuna macchina produceva |
| 12 — I nodi sulla rete | `M12.3d` | Implementata | Il powershell.exe di ELA eredita un PSModulePath che non sa caricare |
| 12 — I nodi sulla rete | `M12.4` | Implementata | Il nodo Windows: il contratto su un secondo sistema operativo, e ciò che il primo nascondeva |
| 12 — I nodi sulla rete | `M12.5` | Implementata | Il companion iPhone: vedere e rispondere da lontano, e un campanello che non porta lettere |
| 13 — Il permesso prima dell'azione | `M13.1` | Implementata | Il filesystem fuori dalla workspace, e il primo HIGH |
| 13 — Il permesso prima dell'azione | `M13.1b` | Implementata | Il grant di un sì si consuma: la riga `HIGH` e le promesse di M13.1 che l'albero non manteneva |
| 13 — Il permesso prima dell'azione | `M13.1c` | Implementata | In quattro rami di `run` un diniego o un fallimento arriva senza il suo perché |
| 13 — Il permesso prima dell'azione | `M13.1d` | Implementata | Il blocco di `ela approvals` in GETTING_STARTED §6 non è quello che la CLI stampa |
| 13 — Il permesso prima dell'azione | `M13.1e` | Implementata | La console, il telefono e la riga di comando mostrano un diniego o un fallimento senza il suo perché |
| 13 — Il permesso prima dell'azione | `M13.1f` | Implementata | Un test della prova di M13.1e lanciava davvero `uv run ela task show`, e passava per caso |
| 13 — Il permesso prima dell'azione | `M13.2` | Implementata | Il terminale: un comando è `argv`, e i programmi ammessi stanno nello scope |
| 13 — Il permesso prima dell'azione | `M13.2b` | Implementata | Un comando annullato mentre parte non lascia vivo niente |
| 13 — Il permesso prima dell'azione | `M13.3` | Implementata | L'azione che viaggia: il verifier dove avviene l'effetto, e i tre debiti che la fase paga qui |
| 13 — Il permesso prima dell'azione | `M13.3b` | Implementata | Un merge in main il cui titolo non comincia con Merge: il test non lo vede |
| 13 — Il permesso prima dell'azione | `M13.4` | Implementata | Il browser: Playwright, e il costo che la SPEC misura prima di decidere |
| 13 — Il permesso prima dell'azione | `M13.4b` | Implementata | Una cancellazione di asyncio che arriva a `browser.act` dopo l'apertura lascia la pagina aperta |
| 13 — Il permesso prima dell'azione | `M13.4c` | Implementata | La fermata di ELA alzata mentre `open` avvia il browser non ferma né la navigazione né i gesti |
| 13 — Il permesso prima dell'azione | `M13.4d` | Proposta | Lo shell del browser vuoto gira senza il sandbox di Chromium |
| 13 — Il permesso prima dell'azione | `M13.4e` | Implementata | Alla chiusura di ELA nessuno aspetta il browser, e il processo può non uscire |
| 13 — Il permesso prima dell'azione | `M13.4f` | Implementata | Il confine del browser: i tool guardano dove la pagina è, e il cancello guarda le richieste del browser invece di rifarle |
| 13 — Il permesso prima dell'azione | `M13.4g` | Implementata | Il click che apre un'altra pagina, con il browser del profilo: un'azione che a volte non dice la sua pagina |
| 13 — Il permesso prima dell'azione | `M13.5` | Proposta | Computer control: il muro dichiarato prima di cominciare |
| 13 — Il permesso prima dell'azione | `M13.6` | Proposta | Spostare un lavoro già in corso: il ripiazzamento, quando due capability sanno dichiararsi ripetibili |
| 13 — Il permesso prima dell'azione | `M13.7` | Proposta | Il terminale su un nodo: il Job Object, e `argv` che su Windows diventa una stringa |
| 13 — Il permesso prima dell'azione | `M13.8` | Proposta | Un file che vive su una macchina: quale disco, e chi lo dice |
| 13 — Il permesso prima dell'azione | `M13.9` | Implementata | Il browser con i tuoi account: un Chrome di ELA che dura, e le password che restano in Bitwarden |
| 13 — Il permesso prima dell'azione | `M13.9b` | Implementata | La pagina d'errore del browser non è un altro sito |
| 13 — Il permesso prima dell'azione | `M13.9c` | Implementata | Solo l'adapter del vault lancia il programma del vault |
| 13 — Il permesso prima dell'azione | `M13.9d` | Implementata | Un lancio del browser del profilo che a volte non arriva |
| 13 — Il permesso prima dell'azione | `M13.9e` | Proposta | Un lancio del browser del profilo che in un test, una volta, non è arrivato |
| 13 — Il permesso prima dell'azione | `M13.9f` | Proposta | Un test che manda un segnale a un pid letto prima, senza guardare di chi è |
| 13 — Il permesso prima dell'azione | `M13.9g` | Proposta | `ela serve` esce al primo segnale, qualunque richiesta sia in volo |
| 13 — Il permesso prima dell'azione | `M13.10` | Implementata | Più passi e i file: una sessione del browser fra gli step, una sequenza di gesti, e i file che entrano ed escono |
| 13 — Il permesso prima dell'azione | `M13.10b` | Implementata | La domanda a occhio del login, nella prova di M13.10, chiede ciò che non mostra |
| 13 — Il permesso prima dell'azione | `M13.10c` | Implementata | Un sì non ancora speso chiudeva la pagina tenuta fra due step |
| 13 — Il permesso prima dell'azione | `M13.11` | In corso | Il browser sul PC: le capacità di M13.9 e M13.10 sul nodo Windows, e il verdetto che torna in busta |
| 13 — Il permesso prima dell'azione | `M13.12` | Implementata | Le policy di §59: una policy che Tommaso si crea rende autonoma un'azione `MEDIUM`, a partire da `browser.guided` |
| 13 — Il permesso prima dell'azione | `M13.12b` | Implementata | Cinque commenti del codice nominano chi ha scritto ELA |
| 13 — Il permesso prima dell'azione | `M13.13` | Implementata | I file dal browser: uno scaricamento è un `fs.write`, un caricamento un `fs.read` |
| 13 — Il permesso prima dell'azione | `M13.13b` | Implementata | Uno scaricamento interrotto che a volte lascia il suo file a metà |
| 13 — Il permesso prima dell'azione | `M13.13c` | Implementata | Il browser del profilo che cade allo scaricamento, dal terzo sullo stesso profilo |
| 13 — Il permesso prima dell'azione | `M13.13d` | Implementata | Un test che non può diventare rosso: gli id delle capability dei file contro i nomi dei tool |
| 13 — Il permesso prima dell'azione | `M13.13e` | Proposta | Il file del browser lasciato quando la posa di uno scaricamento trova il tetto delle attese del disco |
| 13 — Il permesso prima dell'azione | `M13.13f` | Proposta | Uno scaricamento che il disco non lascia togliere |
| 13 — Il permesso prima dell'azione | `M13.14` | Implementata | Le policy di Tommaso arrivano alle azioni HIGH |
| 13 — Il permesso prima dell'azione | `M13.14b` | Implementata | Il modello sente dire che il gesto chiede sempre, e da M13.14 non è vero |
| 13 — Il permesso prima dell'azione | `M13.15` | Implementata | Le policy di Tommaso arrivano al login e ai file dal browser |
| 13 — Il permesso prima dell'azione | `M13.16` | Proposta | Il terminale sotto le policy di Tommaso, con un confine dimostrato |
| 13 — Il permesso prima dell'azione | `M13.17` | Implementata | I file di tutto il computer |
| 13 — Il permesso prima dell'azione | `M13.17b` | Implementata | Un test di uno script non lancia un processo vero e non chiama un fornitore vero |
| 13 — Il permesso prima dell'azione | `M13.21` | Proposta | Il vault sul PC: un login con la password presa dal vault del PC |
| 13 — Il permesso prima dell'azione | `M13.22` | Proposta | Chrome vero sul Mac: il browser del profilo nel Chrome installato |
| 13 — Il permesso prima dell'azione | `M13.23` | Proposta | Le sessioni guidate su un nodo: `browser.guided` e `browser.guided_as_you`, e i loro figli, sul PC |
| 13 — Il permesso prima dell'azione | `M13.24` | Proposta | Uno step su un nodo che sparisce: il task che nessuno sveglia |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.1` | Implementata | Il tetto di spesa: la chiave di ELA, e un limite che ELA fa rispettare |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.1b` | Implementata | La docstring del tetto dice il secondo tetto giusto: il limite dell'organizzazione |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.1c` | Implementata | Il caso peggiore senza prezzo: un ramo e un rifiuto che nessun produttore raggiunge |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.1d` | In corso | Il caso peggiore vero: una chiamata persa tiene fermi due dollari fino a fine mese |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.1e` | Implementata | Una sessione che si ferma perché ELA non conosce la forma di una chiamata dice perché |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.2` | Implementata | Il Planner: ELA scrive i piani da sola |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.3` | Implementata | Il browser guidato dal modello: da una frase, il modello guarda la pagina e sceglie il gesto dopo |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.3b` | Implementata | «La sessione è chiusa» non può fallire in produzione |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.3c` | Implementata | Gli errori di Claude Code di una sessione guidata finiscono sul terminale di ELA |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.4` | Proposta | Il computer guidato dal modello: lo schermo, con il meccanismo di M14.3 |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.5` | Proposta | Il contesto nel Planner: che cosa ELA sa della giornata, nel prompt che scrive un piano |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.6` | Implementata | Haiku 5.5 nel listino: due fasce di prezzo, il caso peggiore che le conosce, e il profilo economico al modello nuovo |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.6b` | Implementata | Haiku 4.5 esce dal listino: il modello che nessun profilo nomina, e le due prove che poggiano solo su di lui |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.7` | Implementata | Il lavoro su un progetto: una sessione di Claude Code in un worktree, e il diff che si approva prima del branch |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.7b` | Implementata | Le prove dei recinti cadono per un nome che non è loro |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.7c` | Proposta | Il tempo di una domanda al modello non comprende il saluto |
| 14 — Il tetto, il Planner, e il modello che guarda e decide | `M14.8` | In corso | ELA passa a Opus 5.6 e Sonnet 5.6 |
| 15 — La memoria e la proattività | `M15.2` | Proposta | Le skill: un lavoro già riuscito, salvato con il suo verifier, da cui il Planner riparte |
| 15 — La memoria e la proattività | `M15.3` | Proposta | ELA conosce il nome di chi la usa |
| 15 — La memoria e la proattività | `M15.4` | In corso | La memoria: ELA ricorda chi la usa, in file che si possono leggere e correggere |
| 15 — La memoria e la proattività | `M15.9` | Proposta | La copia della memoria e il recupero |
| 17 — Design | `M17.1` | Implementata | Il Design System: l'identità minima, e le regole che ogni superficie di ELA eredita |
| 17 — Design | `M17.2` | Implementata | Il Command Center v1: un client dell'API, quattro viste, e la terza identità del registro |
| 17 — Design | `M17.2b` | Implementata | Un esito finale sparisce dalle superfici che elencano i task |
| 17 — Design | `M17.2c` | Implementata | La pagina d'arruolamento arriva senza stile, sulla console e sul telefono |
| 17 — Design | `M17.3` | Proposta | La presenza desktop: ELA sullo schermo senza la dashboard aperta |
| 17 — Design | `M17.4` | Proposta | Il passaggio di design del Command Center: le viste tutte insieme, quando guardarle non basta più |
| 17 — Design | `M17.5` | Proposta | Il Task Center: ogni task, vivo o finito, in una vista sua |

<!-- fine del blocco generato: le milestone -->

## 3. I numeri

Nessuno di questi è scritto a mano, ed è il motivo per cui vale la pena leggerli: sono la
dimensione del sistema oggi, non la dimensione che aveva quando qualcuno l'ha annotata.

<!-- generato da scripts/generate_stato.py: i numeri -->

| Che cosa | Quanti | Contati leggendo |
|---|---|---|
| ADR scritti | **91** | `docs/adr/NNNN-*.md` |
| Milestone | **144, di cui 116 non più `Proposta`** | la riga `- **Stato:**` di ogni documento |
| Regole di architettura | **88** | `RULES` in `tests/architecture/` |
| Contratti import-linter | **16** | `pyproject.toml` |
| Port | **43** | i `Protocol` di `src/ela/ports.py` |
| Capability di produzione | **28** | `production_catalogue()` |
| Rotte dell'API | **147** | i `router` di `ela.api` |
| Comandi della CLI | **69** | l'albero Typer di `ela.cli` |
| Vincoli dichiarati negli ADR | **200** | le sezioni «Vincoli dichiarati» |

<!-- fine del blocco generato: i numeri -->

## 4. Cosa manca

### 4.1 Le fasi

Qui c'è che cosa è **fatto** e che cosa è **aperto**. **Qual è la prossima milestone non sta qui**:
è una decisione d'ordine, e sta nella §5, nella voce della fase che la contiene, in un posto solo.
Una frase che va rincorsa a ogni merge è una lista scritta a mano, e questa è invecchiata due volte
in tre giorni. ***Dal 2026-11-13 l'ordine vive in [`ROADMAP.md`](ROADMAP.md)*** (decisione 6 di
`docs-roadmap`): non sta più nella §5, che ne tiene la storia, e nemmeno qui.

**Una registrazione non è un inizio**, ed è lo stesso criterio che vale per il blocco generato in
fondo alla sezione e per il nome che il changelog dà a una fase: **una fase comincia quando una sua
milestone esce da `Proposta`**, non quando qualcuno ne scrive i documenti. Una fase registrata e
non ancora cominciata ha la sua voce qui **e** resta nel blocco delle fasi future: sono due letture
dello stesso fatto, e nessuna delle due va aggirata.

**La regola della prima voce**: quando una fase si chiude, la sua voce resta qui — la prima —
finché la prossima non **comincia**; è il posto dove si legge da dove si riparte, e una fase che
sparisce il giorno in cui finisce lascia il lettore senza il filo.

**Che cosa qui nessun test tiene.** I due criteri qui sopra li tiene `tests/docs/test_stato.py`
**nella forma dei fatti, non delle parole**: che una fase abbia un nome esattamente quando una sua
milestone è uscita da `Proposta` è un mondo chiuso con il suo caso negativo. **Ha suonato il
2026-09-21**, il giorno in cui M13.1 è uscita da `Proposta`, e ha detto che cosa riscrivere qui —
che è tutto ciò che un appunto del genere deve fare. Ciò che nessun test tiene è **il verbo di
questa prosa**: se qui si scrive «è cominciata» dove i blocchi derivati
dicono «registrata», nessuna misura se ne accorge — l'unico controllo possibile sarebbe un
confronto di stringhe, che la riscrittura successiva aggira, e una prova che non può fallire non è
una prova. È successo il 2026-09-21, ed è il motivo per cui questa riga esiste.

- **Fase 13 — il permesso prima dell'azione. È cominciata il 2026-09-21**, con M13.1, ed è la
  prima voce perché è la fase in corso. ELA ha smesso di agire solo dentro la sua workspace: legge
  e scrive file in una cartella che l'utente dichiara — `ELA_FS_ROOT` e `ELA_FS_SCOPE`, due righe
  senza default, perché un confine che ELA sceglie per te è un confine che non ha deciso nessuno —
  e il livello **`HIGH` esiste davvero**: non è più un diniego, è un'approvazione per ogni uso che
  nessuna policy permanente di §59 raggiunge (***annotato il 2026-11-12***: da M13.14 una policy raggiunge una `HIGH` che
  dichiara i suoi termini, ADR 0068 — il livello non si abbassa). Con **M13.2** esegue anche i programmi che l'utente
  dichiara — `ELA_TERMINAL_PROGRAMS`, relativi a `/`, `[]` ammessa —: un comando è `argv`, il figlio
  riceve un ambiente chiuso e nasce in un gruppo suo, e la domanda nomina ciò che girerà. Con
  **M13.3** (2026-09-26, ADR 0048) l'azione viaggia: `fs.read` e `fs.write` vanno a un nodo che ha
  una radice, il verifier gira dove avviene l'effetto, e la fase ha pagato i tre debiti che le
  toccavano. Con **M13.4** (2026-09-30, ADR 0052) usa un browser — il Chrome Headless Shell della
  versione del lock, con un profilo vuoto per ogni step —: `browser.read` legge una pagina dei siti che
  l'utente dichiara, `ELA_BROWSER_SITES`, e `browser.act` riempie campi e clicca sul sito della
  domanda, con un sì a ogni uso; il verifier guarda la pagina, e il browser non viaggia (***annotato il 2026-12-28***: da M13.11 quattro
  azioni del browser possono girare su un nodo Windows; la prova sul PC resta da fare). Restano
  aperte **M13.5** (il computer control), **M13.6** (il
  ripiazzamento, fuori dalla fila), **M13.7** (il terminale su un nodo) e **M13.8** (un file che vive
  su una macchina), più una riparazione, **M13.1c** (un diniego o un fallimento senza il suo perché in
  quattro rami di `run`, registrata il 2026-09-28 dalla SPEC di M6.3b). **Registrate il 2026-09-30**,
  da una decisione di Tommaso e del revisore: **M13.9** (il browser con i suoi account: un Chrome di ELA
  che dura, e le password in Bitwarden), **M13.10** (più passi e i file), **M13.11** (il browser sul
  PC), e una seconda riparazione, **M13.1d** (il blocco di `ela approvals` della guida, fermo a M13.1). **Registrata il
  2026-10-02**, dalla review della SPEC di M13.1c: una terza, **M13.1e** (la console, il telefono e la riga di comando
  che mostrano un diniego o un fallimento senza il suo perché). **Registrata e aperta il 2026-10-09** da Tommaso, prima
  di M13.9: **M13.12** (le policy di §59 — una policy che Tommaso si crea rende autonoma un'azione `MEDIUM`, a partire da
  `browser.guided`). ***Annotato il 2026-10-10***: **M13.12 è fatta**, con la prova a mano passata sul Mac a `3178ec3`, e
  [ADR 0062](adr/0062-policies.md) è Accettata. ***Annotato il 2026-10-13***: **M13.9 è fatta**, con le sue riparazioni
  sullo stesso branch — M13.4b, M13.4c, M13.4e e M13.4f —: la prova a mano è passata sul Mac a `6d3c470`, e
  [ADR 0063](adr/0063-browser-with-your-accounts.md) e [ADR 0064](adr/0064-browser-boundary.md) sono Accettate.
  ***Annotato il 2026-10-14***: dalla review della SPEC di M13.10 (decisione 21) è registrata **M13.13** — i file
  dal browser: uno scaricamento come un `fs.write`, un caricamento come un `fs.read` —, il pezzo dei file che esce
  da M13.10; e, dalla review della sua implementazione (decisione 57), una riparazione di M13.9, **M13.9b** (la
  pagina d'errore del browser non è un altro sito), che si fa sul branch di M13.13 prima del suo codice.
  ***Annotato il 2026-10-29***: **M13.10 è fatta**: la prova a mano è passata sul Mac a `4490e15`, e
  [ADR 0065](adr/0065-browser-steps.md) è Accettata, per decisione di Tommaso di quel giorno (decisione 76 di M13.10).
  Dalla stessa review (decisione 77) è registrata una riparazione dello script di quella prova, **M13.10b** (la
  domanda a occhio del login chiede ciò che non mostra), fuori dalla fila.
  ***Annotato il 2026-11-02***: registrata **M13.14** — le policy di Tommaso arrivano alle azioni `HIGH` —, dalla sua
  decisione di quel giorno (5.14). Fino a lei la frase qui sopra sul livello `HIGH`, che nessuna policy raggiunge, resta
  vera.
  ***Annotato il 2026-11-11***: **M13.13 è fatta**, con le tre riparazioni del suo branch — M13.9b, M13.9c e M13.10b
  —: la prova a mano è passata sul Mac a `ead73aa`, e [ADR 0066](adr/0066-browser-files.md) è Accettata.
  L'ordine e le condizioni stanno nella voce 5.11, e la fila che attraversa le fasi nella 5.10.
- **Fase 12 — i nodi. È chiusa** (2026-09-20, con M12.5). ELA ha smesso di essere un processo su
  una macchina e di essere usabile solo davanti a quella macchina: un'identità provabile per un
  nodo, il protocollo del lavoro con la sua suite di conformità, **due implementazioni vere** —
  questo Mac e un PC Windows — e il companion iPhone, che nodo non è. Che cosa ha portato,
  milestone per milestone, è il [changelog](CHANGELOG.md); il censimento di ciò che ha onorato, di
  ciò che non le si applicava e di ciò che si è spostato con una casa nuova è in ADR 0043 §9.
  ***Le due verifiche che M12.4 aveva lasciato al tetto di spesa sono chiuse il 2026-10-07***, con la
  prova a mano di M14.1 (`GETTING_STARTED.md` §23, passi 6 e 7): la negativa `model.misrouted` sulle
  due macchine, e il task il cui nodo tace a metà lavoro, `FAILED` con `execution.interrupted` e non
  rieseguito (ADR 0040, vincoli dichiarati).
  ***Ha smesso di essere la prima voce il 2026-09-21***, quando la 13 è cominciata: la regola della
  prima voce ha fatto esattamente ciò per cui esiste, tenere il filo fino al giorno dopo.
- **Fase 17 — il design.** Registrata il 2026-09-18: la fonte di verità è
  [`spec/ELA_design.md`](spec/ELA_design.md), e le decisioni sono nella 5.10. **M17.1, il Design
  System, è fatta** (2026-09-19, ADR 0042): ELA ha un aspetto — una sfera di luce nel vetro, azzurra
  e bianca, «stile Apple, futuristico stile JARVIS» — e `apps/design-system/` è ciò che ogni
  superficie eredita — e M12.5 è la prima che l'ha ereditata davvero, sull'iPhone (§20 del design).
  **Anche M17.2, il Command Center v1, è fatta** (2026-09-20, ADR 0044): l'utente apre un browser
  sul Mac e vede ELA — quattro viste che mostrano solo ciò che sta già in una rotta, una terza
  identità del registro, un tetto derivato dalla coppia degli indirizzi del socket —, e da lì vale
  la regola che ogni milestone che aggiunge una capacità aggiunge la sua vista. **Restano aperte**
  M17.4, il passaggio di design del Command Center, M17.3, la presenza desktop, e M17.5, il Task
  Center: quando si fanno lo dice la 5.10. **M17.2b e M17.2c sono fatte** (ADR 0049 e ADR 0050,
  accettati): l'esito che resta sulle home, e la pagina d'arruolamento con i suoi fogli dentro, con la
  prova a mano passata il 2026-09-27 (`GETTING_STARTED.md` §18). La prova ha trovato un'etichetta
  falsa della CLI — `steps executed` di uno step che aspetta il sì —, registrata come **M6.3b** e
  **fatta il 2026-09-28**, con la prova a mano passata lo stesso giorno (§19): la riga si chiama
  `steps handled`, gli step su cui la corsa ha dato la sua risposta (ADR 0051, accettato).
- **Fase 14 — il tetto, il Planner, e il modello che guarda e decide.** Registrata il 2026-09-25 con
  **M14.1** (il tetto di spesa, §30) e **M14.2** (il Planner, §13), dalla review della SPEC di M13.3; il
  2026-09-30 si sono aggiunte **M14.3** (il browser guidato dal modello, §19) e **M14.4** (il computer
  guidato dal modello, §20). ~~**Non è cominciata**: nessuna sua milestone è uscita da `Proposta`, e resta
  nel blocco delle fasi future. Sono aperte tutte, e quando la fase comincia sta nella voce 5.12.~~ **È
  cominciata il 2026-10-07**, quando M14.1 è arrivata su `main` fuori da `Proposta` (il merge `cc26a85`; sul
  suo branch era Implementata dal 2026-10-06), ed è uscita dal blocco delle fasi future; il nome glielo dà il
  changelog. Quali sue milestone sono fatte e quali aperte lo dice la tabella della §2, e l'ordine sta nella
  voce 5.12 (***corretto il 2026-11-02***, risposta 9 di `docs-registrazioni-di-novembre`: la frase era falsa
  dal 2026-10-07, e nessun test se n'è accorto — è il verbo di questa prosa, che qui sopra nessun test tiene). *Questa
  voce è del 2026-09-30*: dal 2026-09-25 la fase era registrata senza la voce che la regola qui sopra le
  dà. Da quel giorno la regola la tiene un test, `tests/docs/test_stato.py`: una fase che ha documenti e
  nessuna milestone fuori da `Proposta` ha la sua voce qui. **Solo quella** (Tommaso e il revisore,
  2026-09-30): le fasi cominciate le mostra la tabella generata della §2, e una seconda voce per
  ciascuna sarebbe un elenco scritto a mano accanto a uno derivato.
- **Fase 15 — la memoria e la proattività.** §21 (Memory Core) e §34 (Proactive Core), rimandate
  da ADR 0023, ADR 0025, ADR 0036 e da tre milestone: il richiamo periodico di `recover()`, il
  momento in cui ELA decide di parlare da sola, e il trascritto che oggi non sopravvive al task
  perché un trascritto è memoria e la memoria è lì. ***Annotato il 2026-11-02***: registrata **M15.2**, le skill — un
  lavoro già riuscito, salvato con il suo verifier, da cui il Planner riparte —, dalla decisione di Tommaso del
  2026-10-30; è la prima della fase nell'ordine (5.10), e M15.1 resta della wake word (5.6). ***Annotato il
  2026-11-12*** (risposta 35 della review della SPEC di M13.14): registrata **M15.3** — ELA conosce il nome di chi la
  usa, da un'impostazione, e lo usa dove gli parla; una ELA senza quel nome parla come oggi —, Proposta, con la sua
  posizione nella fila non ancora decisa ([`milestones/M15.3.md`](milestones/M15.3.md)).
- **Le fasi che restano non hanno ancora consegnato niente.** Il blocco qui sotto elenca le fasi
  che un documento del repository nomina e che **nessuna milestone ha ancora cominciato** — nessuna
  delle loro è uscita da `Proposta` —, e ciò che non compare non è dimenticato: è **non ancora
  deciso**, e il posto dove deciderlo è una SPEC di milestone, non questo file. La Fase 12 è uscita
  da quell'elenco quando la sua prima milestone è uscita da `Proposta` — che è il modo in cui una
  lista derivata dice che una fase ha smesso di essere futura, ed è lo stesso fatto con cui il
  changelog le dà un nome. **Avere una registrazione non è avere cominciato**: ~~la 13 ci sta dentro
  pur avendo sei documenti~~ la 13 ci è stata, con sei documenti, finché M13.1 non è uscita da
  `Proposta` il 2026-09-21, e oggi ci sta la 14 (***corretto il 2026-09-30***: la frase era falsa da quel
  giorno); il numero non conta — la 17 c'è rimasta finché M17.1 non è uscita da `Proposta`, anche se è
  cominciata prima della 13.

<!-- generato da scripts/generate_stato.py: le fasi che un documento nomina -->

| Fase | Documenti che la nominano |
|---|---|
| 16 | 1 |

<!-- fine del blocco generato: le fasi che un documento nomina -->

### 4.2 La spec che nessuna milestone ha ancora nominato

Non è «cosa manca» in senso stretto — §22 e §56 sono citate da milestone che non le hanno
costruite — ma la cosa più debole e verificabile: le sezioni della fonte di verità che nessuna
milestone ha **mai nominato**. È la lista da rileggere prima di decidere che cosa viene dopo. Le
cinque sezioni conclusive (§66–§70) non entrano: sono la visione, non funzionalità, e che restino
non citate è verificato invece che assunto.

<!-- generato da scripts/generate_stato.py: le sezioni della spec che nessuna milestone ha nominato -->

| Sezione | Titolo |
|---|---|
| §38 | Evolution Dashboard |
| §40 | Creatività |
| §42 | Ricerca |
| §43 | Studio |
| §60 | ELA e l'utente |
| §61 | ELA deve anticipare |

<!-- fine del blocco generato: le sezioni della spec che nessuna milestone ha nominato -->

### 4.3 Oltre le fasi in fila

Ciò che Tommaso vuole dopo le fasi in fila. **Non ha un numero né un ordine**, e non è una
registrazione: nessuna milestone lo porta, e il giorno in cui una lo porterà avrà il suo documento.

- **Un ELA per persona, per amici e parenti** (Tommaso, 2026-09-30). Dopo ELA, Commerce ed «ELA
  Finanza» — ELA che sorveglia il bot di trading di Tommaso e lo aiuta a migliorarlo, come per i suoi
  altri progetti —, un ELA per ognuno: **installato e impostato da Tommaso per ognuno**, non un servizio
  sul web, non un Core condiviso. Ognuno con **chiavi, costi, password e registro suoi**, che Tommaso non
  vede. **La parte finanziaria non si condivide.**

  ***Annotato il 2026-09-30*** (review della registrazione, decisione 8d): `TEXT_IS_RETAINED` in
  `src/ela/providers/elevenlabs/settings.py` è vero «on this plan», **il piano ElevenLabs di Tommaso**
  (la 5.4). Un ELA per un'altra persona avrà il piano di quella persona, e quel fatto andrà riletto per
  lei.

## 5. Le decisioni che non stanno in nessun ADR

**Questa sezione è scritta a mano, e non può essere altrimenti**: sono scelte dell'utente — di
prodotto, di costo, di come si lavora — e nessuna riga di codice le contiene. Stanno qui perché
altrimenti starebbero solo in una conversazione, e una conversazione non è un posto.

### 5.1 Niente app iPhone nativa

Il Companion Node di §6 si fa con **Shortcuts, notifiche push (ntfy o Pushover) e Safari sulla
rete privata**. Non ci sarà un'app nativa.

*Perché:* un'app nativa vuole un account sviluppatore, una firma, una distribuzione e un ciclo di
release, e il ruolo che §6 dà all'iPhone è notifiche, approvazioni, voce, stato dei task,
informazioni rapide — cose che un Shortcut sa fare oggi.

*Che cosa ne discende, e vincola la Fase 12:* la metà iPhone del protocollo dei nodi **deve essere
esprimibile in uno Shortcut** — una richiesta HTTP con un header e una risposta JSON — e in una
notifica push. Qualunque trasporto che chieda al nodo di tenere aperta una connessione, di
presentare un certificato client o di far girare un processo suo taglia fuori l'iPhone.

*Come è finita, il 2026-09-20 (M12.5, ADR 0043):* la decisione regge, e il vincolo è stato onorato
in un modo che il 2026-09-07 non era ovvio. La frase resta vera **delle rotte dei nodi**, che la
suite di M12.2 prova proprio in quella forma. Il companion però **non le usa**: parla dal browser
del telefono, con un **cookie** invece di un header, e le pagine gliele serve `ela.api`. Nessuno dei
tre trasporti esclusi qui gli serve — niente connessione tenuta aperta, niente certificato client,
nessun processo suo sull'iPhone —, e la notifica push è quella di §6 (ntfy, con il tocco che apre la
pagina). Uno Shortcut c'è, e non tiene segreti: apre un indirizzo. Se un giorno uno Shortcut
**parlerà** a ELA presentando una credenziale, sarà la milestone che darà voce all'iPhone a dire
dove la tiene, con la sua misura.

### 5.2 La rete è Tailscale

I nodi si vedono sulla **tailnet**, non su Internet e non su LAN: nessuna porta aperta, nessun
reverse proxy, indirizzi stabili, e l'identità di macchina che Tailscale già dà.

*Che cosa ne discende:* la frase di ADR 0023 §7 — il token statico «va bene per un sistema a utente
singolo su loopback» — **scade il giorno in cui l'API smette di essere solo loopback**, e quel
giorno è la Fase 12. Non è un motivo per fidarsi della rete: è un motivo per non doverne aprire una
seconda.

### 5.3 La voce è ElevenLabs, con `eleven_flash_v2_5`

*Perché quel modello:* misurato il 2026-09-08 (ADR 0034, `providers/elevenlabs/settings.py`), al
tetto dei 600 caratteri `eleven_multilingual_v2` lascia **5,6 secondi di silenzio** prima della
prima sillaba e costa **1 credito per carattere**; `eleven_flash_v2_5` ne lascia **1,24** e costa
**0,5**. La scelta è il costo dei crediti, e la qualità che si perde è stata ascoltata.

### 5.4 La ritenzione di ElevenLabs è accettata

ADR 0034 §1.2 l'ha **verificata invece che citata**: il testo che ELA dice è conservato e
rileggibile nella dashboard dell'utente, `enable_logging=false` risponde `200` e non cambia niente,
e lo Zero Retention Mode è riservato agli enterprise. **L'utente lo accetta**, sapendolo.

*Che cosa ne discende:* niente da riparare, e una cosa da non dimenticare — il risultato porta la
**ricevuta** (l'id della copia che loro hanno tenuto e i crediti dichiarati, mai una parola del
testo), e quella ricevuta esiste perché questa decisione è consapevole e non ignorata.

### 5.5 Lo sviluppo è in locale, sul Mac

Nessun deploy, nessun server remoto, nessun container: ELA gira dal repository, `ela serve` su
loopback, il database è un file SQLite su questa macchina. Anche quando i nodi saranno tre, **il
Core resta qui**.

### 5.6 La wake word è rimandata a M15.1

ELA non si sveglia a una parola: oggi il microfono si apre per un numero dichiarato di secondi,
dietro una decisione del Guardian, e si chiude.

*Perché è un rinvio e non una dimenticanza:* una wake word vuole un microfono **aperto in
permanenza in attesa di una parola**, e quello non è nessuno dei tre stati che §11 dichiara —
`OFF`, `AVAILABLE`, `ACTIVE`. Sarebbe **il quarto stato del microfono**, e §11 è la spec: allargare
quell'enum è una decisione che si prende con la milestone che la usa, non prima. Va con la Fase 15
perché «ELA decide da sola di ascoltare» è §34, non §11.

***Annotato il 2026-11-12*** (risposta 35 della review della SPEC di M13.14): Tommaso vuole valutare il
riconoscimento della sua voce. Lo decide la SPEC di M15.1, e **una voce riconosciuta non vale mai come un sì a
un'azione che chiede**.
***Annotato il 2026-12-11*** (risposta 334 della review di M13.11, chiesta da Tommaso): **le voci degli altri, e il
ricordarle, sono di `M15.8`**, riservata nella tappa 6 della [ROADMAP](ROADMAP.md), subito dopo M15.1; la voce di chi la usa
nasce in M15.1 come un elenco di voci con dentro una voce sola.

### 5.7 Chi paga il lavoro agentico

Dalla **Fase 14** il lavoro agentico — coding, ricerca — **non lo fa ELA chiamando il modello**: lo fa
una sessione di Claude Code che ELA lancia come programma.

*Perché è accettabile:* per tre cose, e valgono solo insieme.

- **La sessione si lancia come processo, mai guidandola a mouse e tastiera.** Da programma il
  risultato è un dato leggibile — l'esito, il costo dichiarato, il diff —; a tastiera sarebbe pixel
  da interpretare. E a tastiera ELA risponderebbe da sé alle richieste di permesso della sessione:
  prenderebbe l'approvazione dell'utente senza che nessuno la registri.
- **Il Guardian è l'host dei permessi della sessione.** Ogni azione che la sessione vuole compiere
  passa dallo stesso punto di decisione di ogni altro effetto di ELA, e lascia la sua riga
  nell'audit.
- **Ciò che si approva è il diff, non la sessione.** La sessione gira in un worktree suo, e il suo
  effetto è ispezionabile.

***Precisato da Tommaso e dal revisore il 2026-09-30.*** **Un ciclo in cui il modello guarda e decide il
gesto dopo è lavoro agentico**, e ricade qui: M14.3 (il browser) lo fa girare come una sessione di Claude
Code lanciata da ELA, con le capability del browser di ELA come strumenti e il Guardian come host dei
permessi (5.7, 5.8), **oppure la sua SPEC rivede questa voce apertamente, con un ADR**, con i costi
misurati delle due strade; M14.4 (lo schermo) riusa quel meccanismo. **Il Planner di M14.2 — una chiamata
che scrive un piano — non è lavoro agentico.**

***Annotato il 2026-10-09*** (M14.3, [ADR 0060](adr/0060-guided-browser.md) §5): **la strada è la sessione** — la misura
del 2026-10-08 non ha trovato nessuno dei tre fatti scritti prima dei numeri —, e per un ciclo nel browser le tre
condizioni si leggono così: la **prima** è intatta; la **seconda** si legge **«ogni effetto della sessione è
un'esecuzione dell'executor, con il Guardian»** — ogni gesto è un task figlio, e lo strato dei permessi di Claude Code
non ha niente da decidere —; la **terza**, «ciò che si approva è ogni effetto, uno per uno». ***Annotato il
2026-10-09***: **la prova a mano di M14.3 è passata** sul Mac a `f58a6cb`, e ADR 0060 è Accettata: cinque sessioni di
Claude Code su Haiku 5.5, ogni gesto un task figlio deciso dal Guardian, il sì al gesto che invia chiesto ogni volta.

***Annotato il 2026-11-02*** (decisione 4 di `docs-registrazioni-di-novembre`): **il coding ha la sua milestone, M14.7** —
ELA lavora su un progetto di Tommaso con una sessione di Claude Code, in un worktree suo, e ciò che si approva è il diff,
prima che tocchi il branch del progetto ([`milestones/M14.7.md`](milestones/M14.7.md)). Per il codice la terza condizione
torna com'è scritta qui; il push chiede sempre, salvo una policy di M13.14 che lo copra (5.14), e il merge su `main` non lo
fa mai ELA. La posizione è nella fila della 5.10, dopo M13.11 e prima di M13.5. ***Annotato il 2026-11-13***: M13.14 ha
lasciato `terminal.run` fuori dalle policy, fino a [M13.16](milestones/M13.16.md): un push con il terminale chiede ogni
volta.

***Annotato il 2026-12-24*** (la SPEC di [M14.7](milestones/M14.7.md), decisioni 4, 7 e 28; niente è ancora codice): **per il coding due delle tre
condizioni si rileggono**, con le parole di Tommaso del 24 dicembre — «mi consulta solo in caso di problemi», «se tutto va bene me lo dice mi
dice cosa aha fatto ma continua con il lavoro». La **prima** è intatta. La **seconda**: dentro un recinto del sistema operativo la sessione
lavora libera, e **ogni effetto fuori dal recinto è un'esecuzione dell'executor, con il Guardian**. La **terza**: ciò che si approva sono
l'obiettivo e la roadmap prima, e il diff intero alla fine; fino a quel sì il lavoro sta su un branch di ELA, e nessun branch di Tommaso cambia.
E «worktree» si legge **«un clone separato»**: un worktree lascerebbe alla sessione il repository di Tommaso, misurato.

### 5.8 Come si paga una sessione

Il modo di pagamento **non è una variabile di configurazione: deriva dalla cartella su cui la
sessione lavora.** La cartella dell'utente, con la sua configurazione invariata, va in modalità con
abbonamento. Una cartella arrivata da fuori, o una configurazione cambiata rispetto a quella
approvata, va in modalità pulita, con la chiave API.

*Perché:* nella modalità con abbonamento la sessione carica gli hook, i server MCP e il `CLAUDE.md`
della cartella in cui lavora **anche se nessuno l'ha dichiarata fidata**, quindi la protezione è
sapere di chi è la cartella. Una riga di `.env` che dicesse «usa l'abbonamento» sarebbe una difesa
che si spegne cambiando una riga.

*Che cosa ne discende:* prima di lanciare, ELA rileva la configurazione della cartella e la
confronta con quella approvata; **se è cambiata, chiede di nuovo**. E la ricevuta vale in tutti e
due i modi: la sessione dichiara comunque il costo, quindi l'audit registra la spesa anche quando
non è a consumo.

***Annotato il 2026-12-24*** (la SPEC di [M14.7](milestones/M14.7.md), decisioni 9–11; niente è ancora codice): per il lavoro su un progetto **il
secondo modo non c'è**. Una sessione che non può partire sull'abbonamento si ferma e lo dice, e non passa mai alla chiave; una cartella arrivata
da fuori è rifiutata; una configurazione cambiata fa rifare la domanda. E la ragione qui sopra è più stretta di com'è scritta: lanciata con le
opzioni di ELA, la sessione **non** carica gli hook, i server MCP né il `CLAUDE.md` della cartella — misurato con la 2.1.294 —, e il confronto
resta come seconda difesa.

### 5.9 Il tetto di spesa

Il budget dell'utente sulla chiave API è **non più di ~50 EUR al mese**, più gli abbonamenti già in
essere.

**Da M14.1 lo fa rispettare ELA** ([ADR 0057](adr/0057-spending-cap.md), Accettata il 2026-10-07,
quando la prova a mano di `GETTING_STARTED.md` §23 è passata sul Mac e sul PC). Il tetto è una riga del `.env` del Core,
`ELA_SPENDING_CAP_USD`, in dollari come il listino e la console, e la scrive chi paga: nel codice non
c'è nessun numero. Prima di ogni chiamata che spende ELA prenota il caso peggiore — la finestra di
contesto del modello meno l'output, più il `max_tokens` della richiesta — e la lascia partire solo
se speso + prenotato + caso peggiore sta dentro il tetto del mese, in UTC. **Senza la riga nessuna
chiamata che spende parte**, e la ragione nomina la riga. `ela spend` dice dove sei, con la stessa
funzione del cancello.

*Che cosa ne discende:* **i tetti sono due**. Il secondo resta quello del fornitore: **il limite
mensile dell'organizzazione**, scelto nella pagina Billing della console, che copre ogni chiave
dovunque stia; il tetto di ELA sta sotto, con un margine. Il mese di ELA, in UTC, è dichiarato: la
documentazione scrive l'azzeramento alle 00:00 UTC per il tetto del livello, e del limite scelto
dice solo che la risposta indica quando l'accesso riprende — quindi il secondo tetto può scattare
con ELA in regola, e la ragione dice il fatto e il conto di ELA, non la causa. Le due chiavi del Mac e del PC stanno in una workspace dedicata, che le tiene
insieme e la cui spesa nella console è quella di ELA. Il credito è prepagato, con la ricarica
automatica spenta: finito, ferma le chiamate anche lui, e se è più piccolo del tetto scatta per
primo. Fino al 2026-10-07 il secondo tetto era scritto come il limite della workspace, che la console
vera non ha lasciato impostare. «Nessun budget» di ADR 0021 e di ADR 0022 è rivisto apertamente da
ADR 0057, come questa sezione diceva che sarebbe successo.

*Perché la capability della Fase 14 non è qui:* il lavoro agentico (§5.7, §5.8) spende sulla stessa
chiave senza passare da `model.complete`, e il tetto di quella strada è di M14.3, che lo sa da
un'annotazione datata. ***Annotato il 2026-10-09*** (M14.3, [ADR 0060](adr/0060-guided-browser.md) §2): **ora c'è**. Una
sessione guidata prenota il suo costo massimo nella `STARTED` del suo step, e **ogni sua chiamata al modello passa da
un gateway di ELA** che la pesa sulla prenotazione — speso nella sessione, in volo e caso peggiore — prima che lasci il
Mac; la sessione non vede mai la chiave. La regola 65 trova chi spende leggendo l'albero. ***Annotato il
2026-10-09***: **provato** con la prova a mano di M14.3, passata a `f58a6cb`: cinque sessioni a 1,10 $ di costo massimo,
0,0032935 $ di spesa vera, ogni prenotazione chiusa con il suo costo, e la fascia bassa di Haiku 5.5 uguale al libro.
***Annotato il 2026-12-24*** (la SPEC di M14.7, decisione 11): **una sessione sull'abbonamento non è di questa sezione**. Non ha una
chiave, un gateway né una prenotazione, e non ha un tetto; il costo che dichiara va nell'audit e non nel libro del mese.

### 5.10 Il design è una fase, non una rifinitura

La **Fase 17 si chiama Design**, e la sua fonte di verità è
[`spec/ELA_design.md`](spec/ELA_design.md), «ELA — Design System & Command Center», accanto a
`ELA_spec.md`, che una sezione di design visivo non ce l'ha. Le due numerazioni si sovrappongono —
§6 della spec è l'iPhone, §6 del design sono gli stati di ELA —, quindi qui una sezione del design
si scrive sempre «§N del design», e un «§N» da solo resta la spec.

- **M17.1 — Design System.** Le voci 3, 4, 5, 6, 7, 8, 18 e 19 di §34 del design — typography,
  colori, token, componenti, motion, stati d'interazione, comportamento responsive, regole di
  accessibilità — e **l'identità visiva minima che servono** (§22 del design). E la voce 20, il
  prototipo, in una forma sola: **una pagina-campionario** che rende token, componenti e stati
  d'interazione, servita sulla tailnet e aperta in Safari. È ciò che l'utente prova a mano, e non è
  uno stub: è il riferimento che M12.5 ha usato e che M17.2 userà. La voce 17, il companion iPhone,
  **l'ha fatta M12.5** il 2026-09-20, con l'identità di M17.1: le pagine del telefono usano i
  `tokens.css` e i `components.css` della cartella, e la sfera la **includono** invece di
  ricopiarla.
- **M17.2 — Command Center v1.** Un **client dell'API come la CLI** (ADR 0024 §2), in
  `apps/command-center/`. Gli stati di §6 del design sono **derivati da ciò che l'API espone, mai
  memorizzati**. Da quel momento vale una regola fissa: **ogni milestone che aggiunge una capacità
  aggiunge la sua vista.**
- **La forma del client web l'ha decisa M12.5, con ADR 0043, e M17.2 la eredita** (deciso il
  2026-09-19, fatto il 2026-09-20). Le pagine le **compone `ela.api`**, dietro lo stesso middleware
  e leggendo le sue stesse rotte, e **il browser è il client**: non c'è un secondo processo che
  tenga e inoltri la credenziale del telefono, che sarebbe il reverse proxy che la 5.2 esclude con
  un altro nome. L'identità di un browser viaggia in un **cookie**, perché un browser non può
  mandare un header. **Niente JavaScript nostro**, e una `Content-Security-Policy` che lo vieta
  comunque, composta nell'unico posto dove nasce una pagina. I modelli stanno in
  `apps/<superficie>/`, con le loro regole nei test della cartella.

  *Ciò che tiene vera la frase «client dell'API come la CLI» è una regola, non una promessa*: la
  **regola 55** — *le pagine leggono le rotte* — dice che `api/companion.py` chiama le funzioni
  delle rotte e non raggiunge mai un port, uno store, il catalogo o l'executor attraverso `Ela`, e
  ha il suo caso negativo. Ne discende la disciplina che M17.2 eredita: **ciò che una vista mostra
  deve già stare in una rotta**, e se non ci sta è la rotta che cresce — è così che `ApprovalOut`
  ha guadagnato i pezzi della domanda invece di lasciare alla pagina una seconda copia.

  **M17.2 le ha decise, il 2026-09-20** (ADR 0044). Le **viste** sono quattro — la home con la
  presenza, l'Approval Center, il Device Center e un task come execution summary — e ognuna mostra
  solo ciò che sta già in una rotta: nessuna rotta è cresciuta per servirle. L'**identità del
  browser del Mac** è un terzo ruolo, `CONSOLE`, coniato dall'utente come il companion, con il suo
  cookie `ela_console` e il suo prefisso `/console`: non si riusa il cookie del telefono, perché
  `COMPANION` è una restrizione e una console che cresce a ogni milestone la renderebbe finta. Il
  **tema** resta scuro sempre, e il perché è scritto: i token del tema chiaro sono emessi solo
  sotto `[data-theme="light"]`, quindi la media query va derivata dal generatore di M17.1 e non
  scritta in una superficie. Gli **stati** restano i tre del companion — l'estensione è vuota, e i
  dieci perché no sono scritti uno per uno con la loro fonte.

  Due cose che M17.2 ha aggiunto e che la registrazione non prevedeva. Il **tetto di ciò che la
  console vede si deriva dalla coppia degli indirizzi del socket**: `LOCAL_ONLY` quando peer e
  sockname sono di loopback, altrimenti il livello imposto all'arruolamento — perché un livello
  inciso nel registro non sa dove sia il browser, e il socket sì; e la pagina dice quale tetto è in
  vigore **nei due versi**. E la regola «ogni milestone aggiunge la sua vista» è diventata
  **un'impronta generata** delle capability di `production_catalogue()`, riconfrontata a ogni
  `make check`: una capability nuova ferma la suite, e la risposta si scrive nel documento della
  milestone che l'ha fatta fermare.

- **M17.4 — Il passaggio di design del Command Center** (registrata il 2026-09-21, alla fine di
  M17.2). M17.2 ha costruito il Command Center perché ELA si potesse **guardare**; il passaggio di
  §23 del design e §24 del design — ritmo, gerarchia, movimento, l'interfaccia che cambia con ciò
  che sta succedendo (§27 del design) — si fa su **tutte** le viste insieme, e le viste non ci sono
  ancora tutte. ***Rivista da Tommaso e dal revisore il 2026-09-30*** — ~~**Condizione d'ingresso**,
  la prima che arriva: dopo la Fase 16, oppure quando il Command Center smette di bastare a guardarlo —
  quando per capire che cosa succede si apre il terminale invece della pagina.~~ **M17.4, il redesign,
  viene alla fine**, dopo le milestone in fila (qui sotto), e **i suoi ingressi sono l'elenco di ciò
  che a Tommaso non piace e un periodo di uso reale di ELA**. **Costo dichiarato:** le viste che le milestone aggiungeranno da
  qui in poi nascono con l'aspetto di M17.2, e M17.4 le ritroverà tutte insieme; è il prezzo di
  aver messo il Command Center prima della Fase 13 invece che dopo la Fase 16, ed è voluto.
  **Nessuna riparazione estetica nel frattempo**: una vista si ripara quando *mente* — un'assenza
  che non si nomina, una vista che non si raggiunge —, non quando è spoglia, e le due riparazioni
  che la prova a mano di M17.2 ha chiesto sono di quella specie.
- **M17.2b — Un esito finale sparisce dalle superfici che elencano i task** (registrata il
  2026-09-24, dalla prova a mano di M13.2). Un task finito sparisce dalla home del Command Center e
  da quella del telefono: l'esito che l'utente aspettava è quello che la vista smette di mostrare. È
  la decisione 22 di M17.2 che funziona come scritta, e il suo prezzo; ed è una vista che **mente**,
  quindi si ripara prima di M17.4, per la regola della voce qui sopra. Il suo confine è M17.5.
  **Fatta il 2026-09-27** (ADR 0049): la tessera dei task ha i vivi e gli ultimi finiti, l'ultimo a
  finire per primo, con l'ora dell'esito scritta con lo stato.
- **M17.2c — La pagina d'arruolamento arriva senza stile, sulla console e sul telefono**
  (registrata il 2026-09-26, da una decisione dell'utente presa nella chat di M13.2). La pagina che
  un browser nuovo vede per prima, e che chiede il codice, è HTML senza stile: è la decisione D di
  M12.5 che funziona come scritta — i fogli dietro il middleware, e una politica che rifiuta gli
  stili in linea. È spoglia e non mente, ma **M17.4 non la potrebbe riparare**: la sua registrazione
  fissa «la stessa `Content-Security-Policy`», e con quella politica la pagina resta senza stile per
  sempre. La cura è sul confine di sicurezza — il foglio dentro il `401`, ammesso dal suo hash —, non
  un passaggio di design. **Fatta il 2026-09-27** (ADR 0050): il modulo d'arruolamento e la pagina
  «rifiutata» portano i fogli dentro, e nessuna rotta risponde a nessuno.
- **M17.5 — Il Task Center** (§9 del design; registrata il 2026-09-24, con M17.2b). M17.2 l'aveva
  messo fuori scope come «una vista sua», e nessuna milestone lo prendeva.
- **M17.3 — Presenza desktop** (§19 del design), ~~alla fine,~~ dopo le altre fasi — nella fila, dopo
  la Fase 15 — e dopo l'eseguibile firmato; dopo di lei viene M17.4 (***precisato il 2026-09-30***, la
  fila qui sotto).
- **Com'è ELA sullo schermo** — deciso dall'utente il 2026-09-18, guardando la pagina-campionario
  di M17.1, con le sue parole: «ELA deve sembrare una sfera, azzurra e bianca; una dashboard
  futuristica stile JARVIS ma senza informazioni inutili; ELA deve apparire sul mio schermo come un
  widget».

***Dal 2026-11-13 l'ordine vive in [`ROADMAP.md`](ROADMAP.md)*** (decisione 6 di `docs-roadmap`). Ciò che
segue — l'ordine, la fila del 2026-09-30 e quella del 2026-11-02 — resta come storia, e da quel giorno qui non si
scrive nessuna frase d'ordine nuova.

**L'ordine, e qual è la prossima: qui l'ordine delle milestone della Fase 17 e ciò che le viene
dopo; l'ordine dentro un'altra fase sta nella voce di quella fase.** Ciò che non sta in nessuna
delle due è §4.1, che dice che cosa è fatto e che cosa è aperto e non che cosa viene dopo: una
frase sulla «prossima milestone» scritta lì va rincorsa a ogni merge, ed è invecchiata due volte in
tre giorni.

L'ordine è **M17.1 → M12.5 → M17.2 → Fase 13**, ~~con M17.4 dopo la Fase 16 (o prima, se la sua
condizione scatta) e M17.3 dopo tutte~~ (***rivisto il 2026-09-30***: M17.3 e M17.4 hanno il loro posto
nella fila, qui sotto). Il numero di una fase non dice
quando si fa: M17.1 è venuta prima dell'ultima milestone della Fase 12. **Le tre sono fatte** —
M17.1 il 2026-09-19, M12.5 e M17.2 il 2026-09-20 —, e **ciò che viene dopo è la Fase 13**: la sua
prima milestone è M13.1, e l'ordine dentro la fase sta nella 5.11. **M17.2b viene dopo M13.3**, in
una sessione di design insieme alle altre riparazioni della stessa pagina, ciascuna con il suo
documento e la sua lettera, su un branch solo: **quella sessione è del 2026-09-26, con M17.2c**, sul
branch `m17.2b-m17.2c-design`; le due SPEC sono approvate dall'utente lo stesso giorno — le domande
numerate insieme, 1–6 per M17.2b e 7–10 per M17.2c, e le correzioni A–F —, implementate, e **fatte**
con la prova a mano del 2026-09-27. **L'ordine di M17.5 non è deciso**; quello di M6.3b, registrata
da quella prova, sì: **prima di M13.4** (il revisore, 2026-09-28, in `milestones/M6.3b.md`). La SPEC
di M6.3b ha registrato due riparazioni che ha trovato e non prende, **M6.3c** (un task fermato mentre
il suo tool gira fa rispondere `run` con un `409`) e **M13.1c** (sopra, Fase 13): **tutte e due dopo
M13.4** (il revisore, 2026-09-28). **M6.3c è la prima dopo M13.4**, e porta anche la fermata di un tool
che gira prima del suo punto di non ritorno (il revisore, 2026-09-29, decisione 11 della SPEC di M13.4).

**La fila del 2026-09-30**, decisa da Tommaso e dal revisore, e completata lo stesso giorno dalla review
della sua registrazione (***annotato il 2026-11-02***: ciò che ne resta da fare è la fila del 2026-11-02, qui
sotto). Dopo M13.4, in quest'ordine:

1. **M6.3c**, con il «ferma» che arriva al tool prima del suo punto di non ritorno; **il suo primo
   commit paga il debito di ADR 0053 §2**, il runner della CI, entro il 2026-10-19;
2. **M13.1c e M13.1d**, sullo stesso branch, ciascuna con il suo documento;
3. **M9.6**, niente di Tommaso nel codice: subito dopo, sullo stesso branch, con il suo documento e il
   test della regola di `CLAUDE.md`;
4. **M14.1 e M14.2**; e subito dopo **M13.1e**, prima di M14.3 (***aggiunta il 2026-10-02***, decisione 5 della
   review della SPEC di M13.1c: le superfici che mostrano un diniego o un fallimento senza il perché).
   ***Annotato il 2026-10-08***: tutte e tre fatte, con la prova a mano passata; M13.1e sul Mac e sul telefono a
   `b5a8d7a`, e ADR 0059 è Accettata;
5. **M14.3**; ***annotato il 2026-10-08***: con **M14.6** prima di lei, sullo stesso branch — Haiku 5.5 nel listino, decisa
   dalla review della SPEC di M14.3 (decisione 27) —, un merge e un giro di CI invece di due;
6. **M13.9, M13.10, M13.11**; ***annotato il 2026-10-09***: **prima di M13.9 viene M13.12**, le policy di §59, aperta da
   Tommaso lo stesso giorno per la regola della 5.11 («Chi apre la milestone delle policy di §59»); ***annotato il
   2026-10-10***: M13.12 è fatta, con la prova a mano passata a `3178ec3`, e ADR 0062 è Accettata; ***annotato il
   2026-10-10***, più tardi: **M13.4b sta sul branch di M13.9, con il suo documento, prima del codice di M13.9**
   (Tommaso e il revisore, decisione 6 della SPEC di M13.9) — l'ordine che la sua registrazione lasciava non
   deciso è questo —, senza una prova a mano sua, e il merge è «Merge M13.9+M13.4b»; ***annotato il 2026-10-10***,
   dalla review delle due SPEC: **M13.4c** — la fermata di ELA alzata mentre il browser parte — sta sullo stesso
   branch, **dopo M13.4b e prima del codice di M13.9** (decisione 27), senza una prova a mano sua, e il merge
   diventa «Merge M13.9+M13.4b+M13.4c»; **M13.4d** — il sandbox dello shell del browser vuoto — è registrata
   **fuori dalla fila** (decisione 39); e **WhatsApp Web esce dalla prova a mano di M13.9 ed entra in quella di
   M13.10** (decisione 37); ***annotato il 2026-10-10***, la sera, dalla review di M13.4b e M13.4c: **M13.4e** —
   alla chiusura di ELA nessuno aspetta il browser — sta sullo stesso branch, **dopo M13.4c e prima del codice
   di M13.9** (decisione 51), senza una prova a mano sua, e il merge diventa «Merge M13.9+M13.4b+M13.4c+M13.4e»;
   ***annotato il 2026-10-13***: sullo stesso branch è entrata anche **M13.4f**, il confine del browser
   (decisione 109 della review del 12 ottobre), e il merge è «Merge M13.9+M13.4b+M13.4c+M13.4e+M13.4f» (decisione
   120); **M13.9 è fatta**, con la prova a mano passata per intero a `6d3c470`, e ADR 0063 e ADR 0064 sono
   Accettate: il merge, che fa Tommaso, aspetta ciò che dice [`milestones/M13.9.md`](milestones/M13.9.md),
   sezione 25, punto 2 — il giro conforme del costo (decisione 161), fatto, e la risposta alla domanda 165;
   ***annotato la notte dello stesso giorno***: decisa (c) — **il merge si fa**, e lo sforamento di M13.9, il
   12,65 % contro una soglia del 10 %, è un debito datato a carico di M9.5 (ADR 0063 §12; la sezione 6, qui sotto);
   ***annotato il 2026-10-14***, dalla review della SPEC di M13.10 (decisione 21): **i file escono da M13.10 e
   diventano M13.13**, registrata lo stesso giorno, che sta **subito dopo M13.10 e prima di M13.11** — l'ordine è
   M13.10, M13.13, M13.11; ***annotato il 2026-10-14***, più tardi, dalla review dell'implementazione di M13.10
   (decisione 57): **M13.9b** — la pagina d'errore del browser non è un altro sito — sta **sul branch di M13.13,
   prima del suo codice**, come M13.4b sul branch di M13.9, e non entra nella testa del merge di M13.10;
   ***annotato il 2026-10-29***: **M13.10 è fatta**, con la prova a mano passata a `4490e15`, e ADR 0065 è Accettata
   per decisione di Tommaso (decisione 76 di M13.10): il merge lo fa Tommaso; **M13.10b** — la domanda a occhio del
   login, nella prova di M13.10, chiede ciò che non mostra — è registrata **fuori dalla fila** (decisione 77), e si
   ripara prima che un altro script della prova parta da `scripts/prova_m13_10.py`;
7. **M13.5**, con la condizione d'ingresso invariata: se il grant TCC non tiene, apre la milestone
   dell'eseguibile firmato (5.11);
8. **M14.4**, il computer guidato dal modello, subito dopo M13.5;
9. **M13.7 e M13.8**;
10. **la Fase 15**, nel suo ordine;
11. **M17.3**, dopo la Fase 15 e dopo l'eseguibile firmato;
12. **M17.4**, il redesign, alla fine.

**La fila del 2026-11-02**, decisa da Tommaso e dal revisore sul branch `docs-registrazioni-di-novembre`, insieme alle
decisioni 2–5. Prende il posto delle voci 6–10 della fila qui sopra per ciò che di loro resta da fare; le voci 11 e 12 non
cambiano. In quest'ordine:

1. **M13.13**, i file dal browser: **la prossima**, con M13.9b sul suo branch prima del suo codice
   (***annotato il 2026-11-03***, risposta 18 della review delle SPEC del branch `m13.13-i-file-dal-browser`: sullo
   stesso branch, nell'ordine, M13.9b, **M13.9c**, M13.10b, M13.13; ***annotato il 2026-11-11***: **fatte**, con la
   prova a mano passata a `ead73aa`, e ADR 0066 è Accettata: il merge lo fa Tommaso, e la prossima è M13.14);
2. **M13.14**, le policy di Tommaso arrivano alle azioni `HIGH` (5.14); ***annotato il 2026-11-12*** (risposte 18 e 19
   della review della sua SPEC): **subito dopo di lei [M13.15](milestones/M13.15.md)**, registrata, `Proposta` — le
   policy arrivano al login e ai file dal browser, il secondo pezzo del taglio —, e poi M13.4g; la fila è **M13.14,
   M13.15, M13.4g, M13.11**, e se il test di M13.4g torna rosso in un giro M13.4g passa davanti. **M13.16** — il
   terminale sotto le policy, con un confine dimostrato — è registrata **fuori dalla fila**
   ([`milestones/M13.16.md`](milestones/M13.16.md)); ***annotato il 2026-11-12***, più tardi (il `make check` rosso a
   `4b0b11c` sul branch di M13.14): registrata **[M13.13b](milestones/M13.13b.md)**, `Proposta` — uno scaricamento
   interrotto che a volte lascia il suo file a metà —, accanto a M13.4g e con la sua regola: se il suo test torna rosso
   in un giro, passa davanti; ***annotato il 2026-11-13***: **fatta**, con la prova a mano passata a `75d1167`, e
   ADR 0068 è Accettata: il merge lo fa Tommaso, e la prossima è M13.15;
3. **M13.11**, il browser sul PC (***annotato il 2026-11-12***, decisione 36 della review dopo la CI rossa di `a5a74fd`
   sul branch di M14.6b: **prima di lei [M13.4g](milestones/M13.4g.md)**, registrata, `Proposta` — il click che apre
   un'altra pagina, con il browser del profilo, che a volte non dice la sua pagina —);
4. **M14.7**, il lavoro su un progetto di Tommaso con una sessione di Claude Code (5.7);
5. **M13.5**, con la condizione d'ingresso invariata (5.11);
6. **M14.4**, il computer guidato dal modello, subito dopo M13.5;
7. **M13.7 e M13.8**;
8. **la Fase 15**, con **M15.2**, le skill, per prima;
9. **M17.3**, dopo la Fase 15 e dopo l'eseguibile firmato;
10. **M17.4**, il redesign, alla fine.

**M14.6b** — Haiku 4.5 esce dal listino — sta **fuori dalla fila**, con una condizione: si fa prima della prossima
rilettura del listino, entro il 2026-11-28 (5.12). ***Annotato il 2026-11-12***: **fatta**, entro la condizione (5.12).
***Annotato il 2026-11-11*** (risposta 30 della review della SPEC di M14.6b): **M14.1c** — il caso peggiore senza
prezzo, un ramo e un rifiuto che nessun produttore raggiunge — è registrata **fuori dalla fila**, senza una condizione
([`milestones/M14.1c.md`](milestones/M14.1c.md)): decide se il ramo esce o trova il suo produttore.

**La Fase 14 comincia prima che la Fase 13 sia chiusa**, e le voci delle due fasi lo dicono, con la
ragione (5.11 e 5.12). ***Annotato il 2026-10-02***: **M9.7** (ogni blocco della guida che mostra un'uscita della CLI
confrontato con la CLI) e **M10.3b** (una riga che `ela init` scrive, tolto il `#`, ferma l'avvio), registrate dalla
review delle SPEC di M13.1d e M9.6, stanno **fuori dalla fila, senza ordine**, come M9.2 e M9.5. **M9.2, M9.5, M17.5 e M13.6 non cambiano**: ciò che i loro documenti e le loro
voci dicono dell'ordine resta com'è. La fila sta qui perché attraversa le fasi, come
«M17.1 → M12.5 → M17.2 → Fase 13» prima di lei; l'ordine dentro una fase resta nella voce della fase.

*Perché è una fase:* è il design stesso a chiederlo. §33 del design vieta di saltare da «ELA deve
essere futuristica» a «scrivi il codice della dashboard», §22 del design vuole l'identità progettata
prima della UI definitiva, e §34 del design fa cominciare l'implementazione completa della UI solo
dopo i suoi deliverable. Una rifinitura arriva dopo il codice e si adatta a ciò che trova; una fase
ha le sue milestone, e ciò che viene dopo le eredita.

*Perché M17.1 prima di M12.5:* §20 del design dice che l'iPhone usa la stessa identità visiva, e il
companion è la prima superficie di ELA che non è un terminale. Fatto prima del design system,
nascerebbe senza identità e andrebbe rifatto.

*Perché M17.2 dopo la Fase 12 e prima della Fase 13:* ciò che il Command Center mostra per primo
sono i nodi (§11 del design e §12 del design), e prima che la Fase 12 li abbia tutti una vista di un
nodo che non esiste ancora è uno stub, non un debito. **La condizione è soddisfatta dal
2026-09-20**: i nodi ci sono tutti — il Mac, il PC, e il telefono che nodo non è — e il Device
Center ha righe vere da mostrare, companion compreso, con la disponibilità derivata e l'ultimo
contatto come due fatti separati. E le prime capability HIGH della Fase 13
vogliono l'Approval Center di §14 del design e §29 del design già in piedi, perché un'approvazione
HIGH data da un terminale non nomina ciò che conta.

*Perché il Command Center è un client:* per la ragione della CLI. `ela.api` è l'unica porta da cui
un «sì» dell'utente entra nel sistema e l'unica che controlla l'identità di chi chiama;
un'approvazione data dal Command Center passa da lì, come una data con `ela task approve`, e un
Command Center che leggesse il database sarebbe un secondo ELA. Dal 2026-09-20 non è più soltanto
una ragione: è **la regola 55**, con il suo caso negativo — e «l'unica che controlla il token» si
legge oggi come «l'unica che risolve un'identità», perché un browser porta un cookie e non un
token.

*Perché gli stati sono derivati:* uno stato memorizzato è una seconda copia di ciò che il task,
l'approvazione e il nodo già dicono, e si disallinea alla prima scrittura mancata — la ragione per
cui lo stato di uno step è la piega della sua trail (ADR 0009 §2) e la disponibilità di un nodo è
derivata dall'heartbeat (ADR 0016 §3). E un enum del dominio con gli stati di §6 del design
porterebbe `EVOLVING` e `UPDATING` prima che qualcosa in ELA sappia evolvere o aggiornarsi: valori
che nessun percorso di produzione può produrre, cioè gli stub «per dopo» che `CLAUDE.md` vieta.

*Perché la regola della vista:* perché il Command Center non diventi un debito che cresce a ogni
milestone. È la forma del gate della copertura: un package entra nel gate nella milestone che gli dà
codice, non dopo; una vista entra nella milestone che dà la capacità.

*Perché M17.3 per ultima:* il livello «Expanded» di §19 del design **è** il Command Center, quindi
la presenza desktop viene dopo M17.2. E dopo le altre fasi per due ragioni: il livello Ambient non ha
niente da mostrare finché ELA non decide da sola di dire qualcosa — §18 del design, che è la
Fase 15 —, e una presenza che resta sullo schermo vuole il processo residente che è murato finché
ELA non ha un eseguibile firmato suo (ADR 0029 §16, ADR 0039 §6).

***Annotato il 2026-09-30***: M17.3 non è più l'ultima — dopo di lei c'è M17.4, alla fine della fila —, e
le sue ragioni restano tutte: nella fila viene dopo la Fase 15 e dopo l'eseguibile firmato.

*Che cosa il design eredita, e non può contraddire:*

- **Niente app iPhone nativa** (la 5.1, qui sopra). Il companion di §20 del design, e la voce 17
  di §34 del design, si disegnano per ciò che la 5.1 lascia all'iPhone: Shortcuts, notifiche push,
  Safari sulla rete privata.
- **Gli stati di §6 del design non sono un enum del dominio: sono una proiezione.** `domain.py` non
  riceve un valore per ciascuno; si calcolano da ciò che l'API espone.
- **§10 del design non mostra mai il chain-of-thought.** L'execution summary si compone di ciò che
  il sistema registra — l'obiettivo, il piano, lo step corrente, il nodo, il modello scelto —, mai
  del ragionamento di un modello.

*Perché nessun ADR:* sono scelte di prodotto e d'ordine — quale fase, quando, che cosa eredita — e
nessuna riga di codice le contiene ancora. Le parti tecniche prendono il loro ADR con la milestone
che le costruisce: la cartella, lo stack e il calcolo della proiezione con M17.2, come la cartella
della CLI l'ha preso con M8.2 (ADR 0024 §1).

### 5.11 Il permesso prima dell'azione: l'ordine della Fase 13

La **Fase 13 è cominciata il 2026-09-21**, con M13.1: registrata lo stesso giorno, è cominciata
quando la sua prima milestone è uscita da `Proposta`, che è il criterio di §4.1. La sua fonte di
verità è [`spec/ELA_spec.md`](spec/ELA_spec.md): §18 (l'Action Core), §19 (il browser), §20 (il
computer control). Porta il momento in cui ELA smette di agire solo dentro la sua workspace — il
filesystem vero, il terminale, il browser, lo schermo — e, perché quel momento sia sorvegliato,
**il livello `HIGH`**: da M13.1 `RISK_POLICY` non lo nega più, lo chiede **a ogni uso**, e nessuna
`Authorization` permanente di §59 lo raggiunge. `fs.write` è la prima capability che lo fa
scattare, e da M13.1b un sì ne copre un uso solo — il grant nato dal sì si spende prima che il tool
agisca, e l'audit lo nomina (ADR 0046).

**Il nome della fase l'ha dato il changelog**, con M13.1: «Il permesso prima dell'azione». La tabella
della §2 e il blocco della §4.1 lo leggono dallo stesso fatto — la prima milestone uscita da
`Proposta` —, e nessuna delle due liste si aggira scrivendo un nome a mano.

***Dal 2026-11-13 l'ordine vive in [`ROADMAP.md`](ROADMAP.md)*** (decisione 6 di `docs-roadmap`). L'ordine
scritto in questa voce — anche nelle righe delle milestone qui sotto — resta come storia, e da quel giorno qui non si
scrive nessuna frase d'ordine nuova.

**L'ordine è M13.1 → M13.2 → M13.3 → M13.4 → M13.5**, con **M13.6 dopo M13.3, quando la sua
condizione d'ingresso scatta** — nella forma condizionale di M17.4: non una posizione nella fila,
ma un fatto che la apre. E ognuna ha la sua ragione. (***Annotato il 2026-09-30***: M17.4 quella forma
non l'ha più — viene alla fine della fila, 5.10 —; M13.6 la tiene.)

***Rivisto da Tommaso e dal revisore il 2026-09-30.*** Dopo M13.4 l'ordine della fase è **M13.1c e
M13.1d → M13.9 → M13.10 → M13.11 → M13.5 → M13.7 → M13.8**; dopo M13.1c e M13.1d, prima di M13.9,
**comincia la Fase 14** — M14.1, M14.2, M14.3 —, e fra M13.5 e M13.7 viene M14.4. (***Annotato il 2026-10-02***:
**M13.1e**, registrata dalla review della SPEC di M13.1c, viene dopo M14.1 e M14.2 e prima di M14.3. ***Annotato il
2026-10-08***: fatta, con la prova a mano passata. ***Annotato il 2026-10-09***: **M13.12**, le policy di §59, viene dopo
M14.3 e prima di M13.9 — qui sotto, «Chi apre la milestone delle policy di §59». ***Annotato il 2026-10-10***: fatta, con
la prova a mano passata.) ***Annotato il 2026-11-02*** (la fila rivista, 5.10): ciò che resta della fase è **M13.13 →
M13.14 → M13.11 → M13.5 → M13.7 → M13.8**, con M14.7 fra M13.11 e M13.5, e M14.4 fra M13.5 e M13.7. (***Annotato il
2026-11-11***: M13.13 è fatta, con la prova a mano passata. ***Annotato il 2026-11-12***: dopo M13.14 vengono
M13.15 e M13.4g, prima di M13.11; M13.16 sta fuori dalla fila — la 5.10. ***Annotato il 2026-11-13***: M13.14 è
fatta, con la prova a mano passata.) La fila intera, con
M6.3c in testa, sta nella 5.10. M13.6 resta fuori dalla
fila, con la sua condizione. **La Fase 14 comincia prima che la Fase 13 sia chiusa**, e la ragione è di
Tommaso: **tutto ciò che vuole dal browser e dal computer control passa da un modello che guarda e
decide**. La voce della Fase 14, la 5.12, lo dice dall'altra parte.

- **M13.1 — il filesystem fuori dalla workspace, e il primo `HIGH`. Prima, perché è lei che apre il
  livello.** La riga `HIGH` di `RISK_POLICY` e la prima capability `HIGH` entrano **insieme**, per
  il motivo di ADR 0026 §7: una riga che nessuna capability può far scattare è una difesa che non
  scatta, e una capability `HIGH` senza la riga la nega il Guardian prima di chiedere qualunque
  cosa. `HIGH` smette di essere `DENY` e diventa **un'approvazione per ogni uso, che nessuna
  `Authorization` di §59 può coprire**: §59 è il posto dove le policy dell'utente allargano, e
  `HIGH` è il livello che non raggiungono. Entrano `fs.read` e `fs.write` sotto uno scope dichiarato
  fuori dalla workspace, con **tool e verifier che condividono la classificazione del percorso**,
  come `paths.classify` fa già per le note (ADR 0014 §2), e **la vista dell'approvazione `HIGH` nel
  Command Center**, per la regola della 5.10. **Non entra il viaggio verso un nodo**, e si dichiara
  con un test invece di sottintenderlo (ADR 0038 §14). Ci vuole **un ADR che rivede apertamente**
  la tabella di ADR 0011 §3 e la frase di §29 sulle capability `HIGH` in v0.1. **Il livello di
  `fs.read` lo decide la SPEC**, con lo scope in mano, con il vincolo che il rischio sta nella
  capability e **mai negli argomenti**.
- **M13.2 — il terminale. Seconda, perché vuole la riga che M13.1 apre.** Un comando è **`argv`**,
  non una stringa per la shell: non c'è un interprete in mezzo, quindi non c'è niente da citare e
  nessuna espansione che l'utente non ha scritto. **I programmi ammessi stanno nello scope della
  capability, non nel piano**, per la ragione di ADR 0026 §7: tutto ciò che la policy legge viene
  dal catalogo, e un piano arriva dal client. **L'output troncato dice di essere
  troncato** (ADR 0032 §9-bis). **Implementata il 2026-09-24** (ADR 0047): i programmi sono lo scope,
  relativi a `/`; l'identità di ognuno si fissa all'avvio; il figlio riceve quattro variabili e
  nient'altro e nasce in un gruppo suo, che ELA svuota allo scadere e quando si ferma; l'uscita tiene
  testa e coda con il taglio dichiarato, e nell'audit entrano solo numeri.
- **M13.3 — l'azione che viaggia. Terza, e prima del browser.** Il verifier gira **dove avviene
  l'effetto**, e qui la fase paga **tre** debiti: **ADR 0044 §8**, il battito di `local` — il Mac
  risulta non disponibile mentre ELA gira —; **i pesi di §17**, che ADR 0017 dichiarò «da ritarare
  con dati reali» e che la Fase 12 ha misurato senza ritarare (ADR 0043 §9): qui si misura l'ordine
  che `NETWORK_POINTS` impone, quando due nodi competono davvero, e le grandezze diventano una scelta
  scritta (decisione 12 della review della sua SPEC); e **la deriva dell'orologio di un nodo contro i cinque minuti**
  (M12.2, la stessa casa di ADR 0043 §9), che è la stessa materia — chi misura il tempo, e con quale
  orologio — e che M12.2 ha lasciato non misurata perché la sua suite gira sul `FakeClock` del Core.
  M13.3 guadagna anche **un obbligo esplicito**: **ogni capability che viaggia dichiara se si può
  ripiazzare**, senza default, come `reads_the_machine`. Oggi §15 è onorato da **un tool solo**,
  quello di `core.echo` (ADR 0038 §8), e la cosa è vera implicitamente: questa è la milestone che smette di lasciarla
  implicita, ed è quella dichiarazione a rendere M13.6 possibile o impossibile. Prima del browser
  perché **un'azione che non si può verificare su un nodo non si esegue su quel nodo** (ADR 0014
  §3): la domanda «dove gira il verifier» si risponde prima di aggiungere l'azione che la farà
  pesare. **Implementata il 2026-09-25, fino alla prova a mano** (ADR 0048): `fs.read` e `fs.write`
  viaggiano verso un nodo che ha una radice, con il verifier sul nodo e il verdetto nella busta; la
  domanda di uno step su un nodo nomina la macchina e ciò che il piano afferma; `local` batte prima di
  ogni piazzamento e a un periodo; il lock di un task non ha più la fessura; `relocatable` è dichiarato
  da ogni tool; e la grammatica dei percorsi è una per ogni sistema. Dalla review dell'implementazione:
  lo stato di `local` lo osserva il Core e la corrente pesa 20 (ADR 0048 §13), e **M12.3d** ripara il
  `powershell.exe` che da PowerShell 7 non caricava i suoi moduli. **La prova a mano è fatta il
  2026-09-26, tutta**: l'ordine della rete è misurato (ADR 0048 §13); la deriva del PC cresce di 0,83 s
  al giorno dall'ultima sincronizzazione, il peggio in trenta giorni è 38,3 s avanti contro i 180 del
  margine, e il risveglio non è il caso peggiore che il vincolo 3 diceva (ADR 0048 §14); e la prova ha
  corretto la decisione 2 — `local` è `BUSY` solo mentre un suo tool gira, e una
  domanda aperta non occupa il Mac — e trovato che lo Smart App Control blocca `ela.exe` sul PC, che la
  guida ora lancia con `python -m ela.cli`.
- **M13.4 — il browser** (§19), con **Playwright**. **Condizione d'ingresso: M13.3 chiusa.** La
  SPEC **misura e scrive prima di decidere**: una dipendenza nuova, i binari dei browser, il tempo
  che aggiunge a `make check` e il tempo che aggiunge alla CI **sui tre runner** della matrice vera
  — `ubuntu-latest`, `macos-latest`, `windows-latest`. Se il conto non regge, la decisione si
  riapre con i numeri in mano, come è stato per il modello della voce (5.3) e per il portachiavi
  (ADR 0039 §6). **Implementata il 2026-09-30, con la prova a mano passata lo stesso giorno** (ADR 0052,
  Accettata): il Core e nessun nodo, un profilo vuoto per step, `browser.read` `LOW` dentro i siti
  dichiarati e `browser.act` `HIGH` sul sito della domanda, i campi segreti rifiutati prima del primo
  gesto, il verifier che guarda la pagina. **Il conto regge**: il numero 3, misurato dentro il giro
  perché su questo Mac i totali fra giri diversi non risolvono un 10 %, è il 4,7 % e il 3,8 %; il
  numero 4, i passi d'installazione dello shell, 4–6 s a freddo e 1–4 s con la cache (ADR 0052 §16).
  Il «ferma» a metà di uno step del browser è il debito datato di ADR 0052 §15, a carico di M6.3c.
- **M13.5 — il computer control** (§20). **Il muro è dichiarato**, e misurato due volte su questa
  macchina: il grant TCC è legato al **binario** — ADR 0029 §16 per la registrazione dello schermo,
  ADR 0039 §6 per il portachiavi. La condizione d'ingresso **non aspetta una milestone: è una misura
  su questo Mac** — il permesso di controllo è chiesto a un eseguibile di ELA, concesso a quello, e
  sopravvive a un riavvio. Se a fine fase non si ottiene, **resta `Proposta` e la fase si chiude
  senza di lei**. ***Il 2026-09-30*** la condizione d'ingresso non cambia, e il posto sì: dopo M13.11.
  ***Annotato il 2026-11-02***: dopo M14.7, che viene dopo M13.11 (la fila della 5.10).
  **Il controllo di mouse e tastiera sul PC è una milestone a sé**, da registrare quando M13.5 è chiusa.
  ***Annotato il 2026-11-14*** (`m9.5-la-pulizia-della-suite`, decisione 5): ha un numero, **M13.19**, «Mouse e
  tastiera sul PC», riservato in [`ROADMAP.md`](ROADMAP.md); il documento nasce quando tocca.
  E **M13.5 resta la capability** — mouse, tastiera, il Guardian, la verifica —, usabile con piani scritti
  a mano: il modello che guarda lo schermo e decide il gesto dopo è **M14.4**, subito dopo (5.12).
- **M13.6 — spostare un lavoro già in corso da un nodo a un altro** (§15, §12 del design), il terzo
  rinvio che ADR 0043 §9 aveva dato alla fase. **Fuori dalla fila**: entra **dopo M13.3**, e solo
  quando **almeno due capability che viaggiano si dichiarano ripiazzabili** — `relocatable`, la
  dichiarazione che M13.3 aggiunge, e non `idempotent`: `fs.read` è idempotente, viaggia, e non si
  ripiazza, perché su un'altra macchina lo stesso percorso è un altro file (M13.3, C5). Oggi se ne
  dichiara una sola, `core.echo` (ADR 0038 §8), e uno spostamento con un ripiazzabile solo non ha
  niente da spostare che non sia un'eco. Se a fine fase nessun'altra lo fa, **resta `Proposta`**,
  come M13.5. **Perché non sta dentro M13.3**: è un cambio del runner, e dipende da una cosa che
  M13.3 crea (la dichiarazione) ma non completa (quante la daranno).
- **M13.7 — il terminale su un nodo** (ADR 0047 §13). **Registrata il 2026-09-25 con la SPEC di
  M13.3**, perché il terminale non viaggia lì e il suo debito di Windows — il Job Object, e `argv`
  che diventa una stringa sola — voleva una proprietaria registrata; e prende anche il residuo di
  Linux di ADR 0047 §5, come criterio a sé. **In coda alla Fase 13, dopo M13.5**: ~~l'ordine
  M13.4 → M13.5 non cambia~~ (***rivisto il 2026-09-30***: fra M13.4 e M13.5 ci sono M6.3c, M13.1c, M13.1d,
  M14.1–M14.3 e M13.9–M13.11; M13.7 resta dopo M13.5, e dopo M14.4).
- **M13.8 — un file che vive su una macchina** (§13, §23). **Registrata il 2026-09-25 dalla review
  della SPEC di M13.3**: `fs.*` viaggia e il piazzamento sceglie la macchina, quindi quale file si
  legge o si scrive lo decide il punteggio; un piano non può dirlo. **In coda alla Fase 13, dopo
  M13.7.**
- **M13.1c — un diniego o un fallimento senza il suo perché** (ADR 0045 §12-bis). **Registrata il
  2026-09-28 dalla SPEC di M6.3b**: in quattro rami di `run` — il no dell'utente visto alla porta, un
  `execution.interrupted`, un grafo già bloccato, una verifica lasciata a metà — la riga `reason` è
  vuota. **Dopo M13.4** (il revisore): il perché c'è altrove, nella risposta dell'utente e
  nell'audit, quindi non c'è fretta. ***Precisato il 2026-09-30***: dopo M6.3c, **con M13.1d, sullo
  stesso branch**, ciascuna con il suo documento.
- **M13.1d — il blocco di `ela approvals` in `GETTING_STARTED.md` §6** (ADR 0045 §11). **Registrata il
  2026-09-30**; il difetto l'ha trovato la prova a mano di M6.3b. Il blocco è fermo a M13.1 prima della
  riparazione della sua prova a mano (`f08bbfd`), e nessun test confronta i blocchi di quel comando con
  la CLI: si ripara il blocco e si estende a `ela approvals` il controllo di M6.3b. **Con M13.1c.**
- **M13.1e — un diniego o un fallimento senza il suo perché, dove il task si guarda dopo** (ADR 0045 §12-bis).
  **Registrata il 2026-10-02 dalla review della SPEC di M13.1c**: M13.1c fa dire il perché a `ela task run`; la console,
  il telefono, `ela task show` e `ela task finished` mostrano ancora un `DENIED` o un `FAILED` senza. Dentro, la domanda
  se il no debba nominare il dispositivo invece dell'id dell'identità. **Dopo M14.1 e M14.2, prima di M14.3.**
  ***Annotato il 2026-10-08***: **implementata, fino alla prova a mano** ([ADR 0059](adr/0059-the-reason-on-every-route.md),
  Proposta finché la sezione 25 della guida non passa sul Mac e sul telefono). Ogni rotta che porta un task porta la
  ragione, letta in un posto solo; il no nomina la riga del registro con il suo ruolo, e sotto il tetto solo il ruolo.
  Sullo stesso branch **M12.1b**: STATO conta i comandi della CLI come gli ADR, 28. ***Annotato il 2026-10-08***: **la
  prova a mano di M13.1e è passata** sul Mac e sul telefono a `b5a8d7a`, e ADR 0059 è Accettata: la console, il
  telefono e la riga di comando dicono il perché di una fine.
- **M13.9 — il browser con i tuoi account** (§19, §57). **Registrata il 2026-09-30**: un Chrome vero con
  un profilo di ELA che dura, uno per macchina; le password in Bitwarden, prese una alla volta con la CLI
  ufficiale dopo un sì a ogni uso, e mai scritte in ELA; il profilo non accende la sincronizzazione di
  Chrome con l'account Google di Tommaso. Il suo ADR rivede apertamente le decisioni 3 e 6 di M13.4.
  **Dopo M14.3.** ***Annotato il 2026-10-09***: e dopo **M13.12**, qui sotto. ***Annotato il 2026-10-10***: **la SPEC
  è scritta**, sul branch `m13.9-browser-con-gli-account`, con le misure che non vogliono Tommaso prese prima e
  quelle che lo vogliono — un login Google nel Chrome di ELA, l'account Bitwarden — affidate a
  `scripts/misura_m13_9.py`, con la regola scritta prima dei numeri ([`milestones/M13.9.md`](milestones/M13.9.md)).
  Il browser vuoto non cambia: il profilo lo raggiungono solo capability nuove. ***Annotato il 2026-10-10***, più
  tardi: **la SPEC è approvata** dalla review del revisore e di Tommaso, con le sue domande decise e la regola
  confermata com'è; **il codice non comincia** finché il file della misura non c'è e le righe che poggiano su di
  lui non sono decise. Una sessione con il profilo nomina un sito solo; le sue letture le copre il sì o la policy
  della sessione; il vault resta aperto un'ora; e WhatsApp Web è passato alla prova di M13.10. ***Annotato il
  2026-10-10***, la sera: lo script della misura è approvato e Tommaso la lancia; con la finestra del login
  aperta le capability della percezione si rifiutano e **la sonda non cambia** — ELA non legge il contenuto
  dello schermo e non ascolta; sa che la finestra c'è (decisione 49). ***Annotato il 2026-10-10***, la notte:
  **la misura di Tommaso è fatta** — 16 PASSATO, 0 RIAPRE, 1 SALTATO, 2 FALLITO —, i suoi numeri sono nella
  SPEC e **la SPEC è decisa** (decisioni 63–65): il binario è Chrome for Testing del lock, quello solo; sono le
  preferenze e i flag a tenere il browser scollegato dall'account, non il binario; dopo il sì la voce del vault
  si legge una volta sola. I due FALLITO sono dello script — l'uscita dall'account non verificata —, non del
  prodotto. **Il codice non è cominciato**: la review lo mette dopo la fine di M13.4e «come dice la decisione
  62», e **le decisioni 55–62 non sono arrivate alla sessione** (domanda 68 della SPEC). ***Annotato la stessa
  notte***: arrivate, con la 70 e la 71; la domanda 68 è chiusa, le scelte della 69 confermate, e la SPEC
  guadagna i tre criteri che eredita dalla seconda parte di M13.4e (decisione 59). L'ordine: la seconda parte
  di M13.4e, poi il codice. ***Annotato il 2026-10-13***: **M13.9 è fatta**, con le sue riparazioni sullo stesso
  branch — M13.4b, M13.4c, M13.4e e M13.4f —: la prova a mano è passata sul Mac a `6d3c470`, l'ultimo commit
  del branch in quel momento (52 PASSATO, 0 FALLITI, nessun no), e [ADR 0063](adr/0063-browser-with-your-accounts.md)
  e [ADR 0064](adr/0064-browser-boundary.md) sono Accettate. Il merge, che fa Tommaso, aspetta ciò che
  dice [`milestones/M13.9.md`](milestones/M13.9.md), sezione 25, punto 2: il giro conforme del costo (decisione
  161), fatto — M13.9 resta sopra la soglia —, e la risposta alla domanda 165. ***Annotato la notte dello stesso
  giorno***: decisa (c) — **il merge si fa**, e lo sforamento è un debito datato a carico di M9.5 (ADR 0063 §12; la
  sezione 6).
- **M13.4b — una cancellazione di asyncio che arriva a `browser.act` dopo l'apertura lascia la pagina aperta**
  (ADR 0052 §9 e §10).
  **Registrata il 2026-10-01** dalla review della SPEC di M6.3c, con l'ordine non deciso. ***Deciso il 2026-10-10***
  (decisione 6 della SPEC di M13.9): **sul branch di M13.9, prima del suo codice**, con il suo documento e senza una
  prova a mano sua. La misura è scritta — oggi nessuna strada di produzione cancella il task di una richiesta mentre
  il tool gira e lascia ELA viva dopo — e **la riparazione entra lo stesso**: con il profilo che dura una pagina
  rimasta aperta è collegata agli account di Tommaso ([`milestones/M13.4b.md`](milestones/M13.4b.md)).
  ***Annotato il 2026-10-10***, più tardi: la SPEC è approvata, e con la proprietà del tool entrano i due punti
  dell'adapter che la misura ha trovato accanto — chiudere arriva in fondo anche se chi lo aspetta è cancellato,
  e un'apertura cancellata mentre il driver parte non lo lascia (decisione 26). ***Annotato il 2026-10-10***, la
  sera: **implementata**, prima i test rossi; aspetta la CI sul branch e il merge con M13.9. ***Annotato il 2026-10-13***: la prova a mano di M13.9 è passata per
  intero a `6d3c470`, con questa riparazione sul branch; il merge, che fa Tommaso con M13.9, aspetta ciò
  che dice [`milestones/M13.9.md`](milestones/M13.9.md), sezione 25, punto 2. ***Deciso la notte***: il merge si fa (decisione
  165; il debito di ADR 0063 §12 è di M13.9, a carico di M9.5).
- **M13.4c — la fermata di ELA alzata mentre `open` avvia il browser non ferma né la navigazione né i gesti**
  (ADR 0052 §10, ADR 0038 §11). **Registrata e scritta il 2026-10-10** dalla review della SPEC di M13.4b
  (decisione 27), che l'ha misurata: nei primi decimi di secondo di uno step la fermata non chiudeva niente, e
  un modulo partiva dopo. **Sul branch di M13.9, dopo M13.4b e prima del suo codice**, senza una prova a mano
  sua: da quando la fermata è alzata nessuna navigazione e nessun gesto parte, e una pagina che entra in tabella
  dopo la fermata la chiude chi ce l'ha messa ([`milestones/M13.4c.md`](milestones/M13.4c.md)). ***Annotato il
  2026-10-10***, la sera: **implementata**, prima i test rossi; aspetta la CI sul branch e il merge con M13.9. ***Annotato il 2026-10-13***: la prova a mano di M13.9 è passata per
  intero a `6d3c470`, con questa riparazione sul branch; il merge, che fa Tommaso con M13.9, aspetta ciò
  che dice [`milestones/M13.9.md`](milestones/M13.9.md), sezione 25, punto 2. ***Deciso la notte***: il merge si fa (decisione
  165; il debito di ADR 0063 §12 è di M13.9, a carico di M9.5).
- **M13.4e — alla chiusura di ELA nessuno aspetta il browser, e il processo può non uscire** (ADR 0038 §11,
  ADR 0060 §7). **Registrata e scritta il 2026-10-10** dalla review di M13.4b e M13.4c (decisione 51), dopo che
  la loro rilettura critica l'ha misurato: se il loop viene smontato con una chiamata del browser in volo, ELA
  non esce. **Sul branch di M13.9, dopo M13.4c e prima del suo codice**, senza una prova a mano sua: la chiusura
  di ELA aspetta il browser, e dopo una grazia dichiarata uccide ciò che l'adapter aveva avviato e lo scrive
  ([`milestones/M13.4e.md`](milestones/M13.4e.md)). ***Annotato il 2026-10-10***, la sera: **implementata**, prima
  i test rossi; aspetta la CI sul branch e il merge con M13.9. Restano scritte tre domande — un secondo Ctrl-C
  mentre la chiusura aspetta, il `SIGTERM`, e se portare un browser a riposo è un membro del suo port.
  ***Annotato il 2026-10-10***, la notte: **decise** (decisioni 55–58). La milestone guadagna **una seconda
  parte, i segnali**: dopo `SIGINT`, `SIGTERM` o `SIGHUP` la chiusura di ELA gira per intero e poi il processo
  finisce come finiva; un secondo segnale fa finire subito la grazia; i gestori sono di ELA. Con la misura
  prima della forma, e con un criterio della suite: un test che congela o uccide un browser non lascia né un
  processo né una cartella. ***Annotato il 2026-10-13***: la prova a mano di M13.9 è passata per
  intero a `6d3c470`, con questa riparazione sul branch; il merge, che fa Tommaso con M13.9, aspetta ciò
  che dice [`milestones/M13.9.md`](milestones/M13.9.md), sezione 25, punto 2. ***Deciso la notte***: il merge si fa (decisione
  165; il debito di ADR 0063 §12 è di M13.9, a carico di M9.5).
- **M13.4f — il confine del browser: guardare, non rifare** (ADR 0052 §6, [ADR 0064](adr/0064-browser-boundary.md)).
  **Registrata il 2026-10-12** dalla review della prova a mano di M13.9 (decisione 109), dopo che le misure fatte
  intorno a quella prova avevano trovato che il cancello di M13.4 guardava un rimando solo: il secondo di una
  catena usciva dal confine. **Sul branch di M13.9, prima che la sua prova si rifacesse e prima del merge**, senza
  una prova a mano sua: i tool guardano dove la pagina è, e il cancello guarda le richieste del browser invece di
  rifarle ([`milestones/M13.4f.md`](milestones/M13.4f.md)). ***Annotato il 2026-10-13***: implementata; la prova a
  mano di M13.9 è passata per intero a `6d3c470`, con questa riparazione sul branch, e ADR 0064 è Accettata;
  il merge, che fa Tommaso con M13.9, aspetta ciò che dice [`milestones/M13.9.md`](milestones/M13.9.md), sezione 25,
  punto 2. ***Deciso la notte***: il merge si fa (decisione 165); con i suoi test M13.4f sta sotto la soglia del
  costo di 2,55 s — un fatto, non un debito.
- **M13.4d — lo shell del browser vuoto gira senza il sandbox di Chromium** (ADR 0052 §1). **Registrata il
  2026-10-10** dalla review della SPEC di M13.9 (decisione 39): Playwright lo spegne di default, e l'adapter di
  M13.4 non lo riaccende. **Fuori dalla fila.** **Condizione d'ingresso: una misura sui runner della CI** — su
  `ubuntu-24.04` il sandbox può non partire —, e dei tempi ([`milestones/M13.4d.md`](milestones/M13.4d.md)).
- **M13.12 — le policy di §59** (§59, §27, §29, §62). **Registrata e aperta da Tommaso il 2026-10-09**, per la regola di
  «Chi apre la milestone delle policy di §59» (sotto): una policy che Tommaso si crea rende autonoma un'azione `MEDIUM`, a
  partire da `browser.guided`; scade sempre, si revoca, e la domanda che resta dice perché chiede. **Dopo M14.3, prima di
  M13.9.** ***Annotato il 2026-10-10***: **fatta**, con la prova a mano passata sul Mac a `3178ec3`, e ADR 0062 è
  Accettata.
- **M13.10 — più passi e i file** (§19). **Registrata il 2026-09-30**: una sessione del browser fra gli
  step dello stesso task, una sequenza di gesti con ogni elemento aspettato quando serve — rivede la
  decisione 7 di M13.4 —, uno scaricamento come un `fs.write` e un caricamento come un `fs.read`, con la
  domanda che nomina il file. **Dopo M13.9.** ***Annotato il 2026-10-10***: **riceve WhatsApp Web nella sua prova a
  mano**, dalla review della SPEC di M13.9 (decisione 37) — sul numero di Tommaso, un messaggio a se stesso, un
  tentativo solo —: in M13.9 quel passo poteva essere solo saltato, perché l'elemento del click compare dopo la
  scrittura, ed è questa la milestone che aspetta ogni elemento quando serve. ***Annotato il 2026-10-14***: la
  review della sua SPEC (decisione 21) **ne toglie i file**, che diventano M13.13; M13.10 porta la sequenza di
  gesti, ciò che il sì ha nominato, la pagina che dura fra gli step e il login chiesto dal modello. ***Annotato il
  2026-10-15***: dalla review della sua implementazione (decisioni 61 e 62), **WhatsApp Web esce dalla prova di
  M13.10**: con il profilo di ELA la pagina non è andata oltre la barra di caricamento nella prima misura. Il fatto,
  con il file della misura e i candidati della causa, è in ADR 0065 §5; **nessuna milestone finché la causa non è
  nota**, e la decisione 23 di M13.9 resta valida per quella che lo riprenderà. ***Annotato il 2026-10-29***:
  **fatta**, con la prova a mano passata sul Mac a `4490e15`, e ADR 0065 è Accettata per decisione di Tommaso di quel
  giorno (decisione 76): la domanda a occhio del login chiedeva della risposta del modello senza mostrarla, e ciò che
  proteggeva la macchina l'aveva verificato nella stessa prova.
- **M13.13 — i file dal browser** (§19, §18). **Registrata il 2026-10-14**, dalla review della SPEC di M13.10
  (decisione 21): uno scaricamento è giudicato come un `fs.write`, un caricamento come un `fs.read`, con la
  domanda che nomina il file. **Subito dopo M13.10, prima di M13.11.** **Condizione d'ingresso**: il sito per il
  caricamento, che Tommaso sceglie fra candidati guardati senza entrare. ***Annotato il 2026-11-11***: **il codice è
  scritto** sul branch `m13.13-i-file-dal-browser` — quattro capability `HIGH`, `browser.download`,
  `browser.upload` e le due con il profilo; lo scope è il file, il sito lo guarda il tool prima della domanda; la porta
  degli scaricamenti e il caricamento per byte —, con [ADR 0066](adr/0066-browser-files.md), `Proposta` **fino alla
  prova a mano**, che è la sezione 30 della guida con `scripts/prova_m13_13.py`. Il sito scelto è
  `testpages.eviltester.com`. **Il debito di ADR 0065 §6 si decide alla fine del branch**, dopo la prova, con il conto
  finale dei giri (decisione 43 della review dopo la CI rossa di `0bc3278`). La milestone resta `Proposta` fino alla
  prova, come le tre riparazioni del suo branch. ***Annotato il 2026-11-11, più tardi***: **fatta**, con la prova a
  mano passata sul Mac a `ead73aa`, l'ultimo commit del branch — 42 passati al primo giro —, e ADR 0066 è Accettata
  (decisione 51): la conferma del sito, che dura quattro secondi, l'ha vista il verifier, con i due browser. **Il
  debito di ADR 0065 §6 è ridichiarato a carico di M13.11** (ADR 0066 §10): sei giri puliti su otto, e il conto
  continua (decisioni 45 e 52).
- **M13.9b — la pagina d'errore del browser non è un altro sito** (§19, §33; ADR 0064 §4). **Registrata il
  2026-10-14** dalla review dell'implementazione di M13.10 (decisione 57): con il confine dell'origine del sito,
  un sito che non risponde al login — il browser mostra la sua pagina d'errore, `chrome-error://chromewebdata/` —
  è raccontato `browser.left_site`, una diagnosi falsa; verificato con il finto. **Sul branch di M13.13, prima del
  suo codice**; non entra nella testa del merge di M13.10 ([`milestones/M13.9b.md`](milestones/M13.9b.md)).
  ***Annotato il 2026-11-11***: **fatta**, con la prova a mano del branch passata a `ead73aa`; le sue «Righe riviste»
  sono in ADR 0066, Accettata.
- **M13.9c — solo l'adapter del vault lancia il programma del vault** (§33, §58, §65; ADR 0063 §2). **Registrata il
  2026-11-03** dalla review delle SPEC del branch `m13.13-i-file-dal-browser` (risposta 18): la lista chiusa dei comandi
  di Bitwarden è una difesa che `terminal.run` scavalca, se il programma del vault è dichiarato fra i programmi del
  terminale. All'avvio una configurazione così non parte, per identità e non per nome, e una regola d'architettura dice
  che solo l'adapter del vault riceve e lancia `ELA_VAULT_PROGRAM`. **Sul branch di M13.13, dopo M13.9b e prima di
  M13.10b** ([`milestones/M13.9c.md`](milestones/M13.9c.md)). ***Annotato il 2026-11-11***: **fatta**, con il
  controllo anche al lancio (`terminal.vault_program`, decisione 28) e la prova a mano del branch passata a `ead73aa`;
  la regola 72 è in ADR 0066, Accettata.
- **M13.10b — la domanda a occhio del login, nella prova di M13.10, chiede ciò che non mostra** (§63). **Registrata il
  2026-10-29** dalla review dopo la prova passata di M13.10 (decisione 77): la domanda `4.occhio` della sezione 29
  chiedeva della risposta del modello «nel file», e né il file né lo schermo la portavano; un blocco `schermo` con i
  risultati della sessione prima della domanda, la domanda senza ciò che l'occhio non vede, un test dei documenti che
  deriva la regola, e il test che ELA non scrive mai nel vault, nominato o scritto. **Fuori dalla fila**: si ripara
  prima che un altro script della prova parta da `scripts/prova_m13_10.py`; non entra nella testa del merge di M13.10
  ([`milestones/M13.10b.md`](milestones/M13.10b.md)). ***Annotato il 2026-11-11***: **fatta**, prima che lo script di
  M13.13 nascesse; la prova a mano del branch, passata a `ead73aa`, è la prima fatta con la sua regola.
- **M13.11 — il browser sul PC** (§19, §56). **Registrata il 2026-09-30**: le capacità di M13.9 e M13.10
  sul nodo Windows, con il verifier sul nodo e il verdetto in busta (ADR 0048 §7); rivede la decisione 1
  di M13.4. **Condizione d'ingresso: una misura sul PC** di che cosa lo Smart App Control lascia partire
  e della CLI di Bitwarden. **Dopo M13.10.** ***Annotato il 2026-10-14***: dopo M13.13. ***Annotato il 2026-11-02***:
  dopo M13.14, e prima di M14.7. ***Annotato il 2026-12-28***: **In corso** — il codice è in `main`, e la misura sul PC e la prova a mano
  restano da fare, il 6 gennaio 2027 o il primo giorno con il PC, per decisione di Tommaso ([`milestones/M13.11.md`](milestones/M13.11.md),
  «La chiusura senza la prova sul PC»).
- **M13.14 — le policy di Tommaso arrivano alle azioni `HIGH`** (§59, §29, §30, §65). **Registrata il 2026-11-02**,
  dalla decisione di Tommaso di quel giorno (5.14): una policy che Tommaso crea può coprire un'azione `HIGH`, e dentro i
  suoi confini ELA la fa senza chiedere; `CRITICAL` resta fuori, e nessuna policy copre un'azione che tocca il sistema di
  sicurezza di ELA. Il suo ADR rivede ADR 0045 §3 e la riga di ADR 0062 §1 che rifiuta la dichiarazione su una `HIGH`.
  **Dopo M13.13, prima di M13.11** ([`milestones/M13.14.md`](milestones/M13.14.md)). ***Annotato il 2026-11-13***:
  **fatta**, con la prova a mano passata a `75d1167`, e [ADR 0068](adr/0068-policies-on-high.md) è Accettata.
- **M13.15 — le policy di Tommaso arrivano al login e ai file dal browser** (§59, §19). **Registrata il 2026-11-12**,
  dalle risposte 18 e 19 della review della SPEC di M13.14: il secondo pezzo del suo taglio — `browser.login` e le
  quattro capability dei file —, con un numero suo perché la lettera è di una riparazione. **Subito dopo M13.14, prima
  di M13.4g e di M13.11** ([`milestones/M13.15.md`](milestones/M13.15.md)).
- **M13.16 — il terminale sotto le policy di Tommaso, con un confine dimostrato** (§59, §65). **Registrata il
  2026-11-12**, dalla decisione 5 del prompt di M13.14 e dalla risposta 18: `terminal.run` resta fuori dalle policy
  finché una SPEC non dimostra un confine che tenga il sistema di sicurezza di ELA fuori dalla portata di un programma.
  **Fuori dalla fila** ([`milestones/M13.16.md`](milestones/M13.16.md)).

**Che cosa la Fase 13 non porta.**

- **Non il Planner.** §13 è una sezione della spec, non questa fase: **un piano continua ad
  attaccarsi a mano**, come dal primo giorno. Che uno step dichiari sempre le capability che userà
  resta il vincolo che ADR 0011 lascia a chi costruirà il Planner, e resta lì. ***Annotato il
  2026-09-30***: la fase continua a non portarlo, ma nella fila M14.2 viene prima di M13.9, e le
  milestone della fase che vengono dopo troveranno il Planner: «un piano continua ad attaccarsi a mano»
  resta vero fino a lì. ***Annotato il 2026-10-07***: da M14.2 non è più vero dal giorno del merge — un
  piano lo scrive anche ELA, con `ela task plan` senza `--file` ([ADR 0058](adr/0058-planner.md)); il
  piano a mano resta, sulla sua rotta, e il vincolo di ADR 0011 è chiuso per le due porte.
- **Non §30.** Il tetto di spesa ha la sua milestone, **M14.1**, la prima della Fase 14, come dice
  la 5.9: non è una milestone di questa fase.

*Che cosa la fase eredita, e non può contraddire:*

- **La regola della vista** (5.10): ogni milestone che aggiunge una capacità aggiunge la sua vista,
  e l'impronta di ADR 0044 §6 lo fa suonare — `apps/command-center/capabilities.txt` cambia,
  `make check` fallisce, e **la risposta si scrive nel documento della milestone che l'ha fatto
  suonare**, non rigenerando il file.
- **Il verifier non si fida della parola del tool** (§20, §63, ADR 0014): vale per un comando che
  ritorna `0` come per un `click` inviato.
- **L'Audit Log non è un canale neutro** (ADR 0011, Conseguenze): i bersagli di una decisione sono
  percorsi, e un percorso fuori dalla workspace è più personale di uno dentro (§57).

*Chi apre la milestone dell'eseguibile firmato.* ADR 0043 §9 le ha dato una casa — «una milestone
sua, prima di M17.3» — e non un numero, e adesso la aspettano **quattro** cose: `launchd`
(ADR 0029 §16), il portachiavi (ADR 0039 §6), M17.3 (una presenza che resta sullo schermo vuole un
processo residente) e M13.5. La regola è questa: **la prima milestone che ci sbatte contro la
apre**, e in questa fase è M13.5. Se la misura della sua condizione d'ingresso dice che il grant non
tiene, **la SPEC di M13.5 si ferma lì** e quella milestone si apre prima, con il suo numero. Un
debito che quattro cose aspettano e che nessuna apre è un debito che resta aperto per educazione.

***Deciso da Tommaso il 2026-09-30: l'account Apple Developer si prende, e lo paga lui.*** Il Developer
ID che l'eseguibile firmato vuole — «bundle, Developer ID, identità TCC sua», ADR 0029 §16 — smette di
essere un costo futuro che nessuno aveva deciso: M11.2 lo aveva lasciato così, «comprarli per una
milestone non è una decisione tecnica». **Si compra quando si apre la milestone dell'eseguibile
firmato, non prima.**

*Chi apre la milestone delle policy di §59.* ***Deciso da Tommaso e dal revisore il 2026-09-30.***
**«Senza chiedere» è l'obiettivo di Tommaso, non un livello di rischio**: il livello lo decide ogni SPEC
con le sue ragioni — M14.2 riesamina `browser.read`, M13.9 dà a una lettura con il profilo almeno
`MEDIUM`. **Un'azione `MEDIUM` diventa autonoma solo con una policy di §59 che Tommaso crea**, con uno
scope — capability, sito, durata —, **mai abbassando il livello**; ~~`HIGH` resta fuori dalle policy
(ADR 0045 §3).~~ (***rivisto il 2026-11-02***, qui sotto.) Oggi nessun percorso di produzione crea una policy di §59: un grant nasce solo da un sì,
nell'executor. La regola è quella dell'eseguibile firmato: **la prima milestone della fila che ha bisogno
di un'azione `MEDIUM` senza domanda apre, subito prima di sé, la milestone che costruisce quel
percorso**, con il suo numero. Tommaso non vuole che ogni lettura chieda: vuole crearsi le policy.

***Annotato il 2026-10-09***: **aperta da Tommaso, prima di M13.9: è M13.12** ([`milestones/M13.12.md`](milestones/M13.12.md)).
La prima azione `MEDIUM` che vuole girare senza domanda è la sessione guidata di M14.3, `browser.guided`, e la milestone
costruisce il percorso per lei: la capability dichiara se una policy può coprirla e che cosa deve limitare, Tommaso crea la
policy — siti, tetti per sessione, giorni da 1 a 90 — con un'anteprima che nomina ciò che approva, e la revoca; nessun
livello si muove, e `HIGH` resta fuori. Le altre `MEDIUM` ricevono la dichiarazione nella milestone che ne ha bisogno. ***Annotato
il 2026-10-10***: **il percorso c'è** — M13.12 è fatta, con la prova a mano passata sul Mac a `3178ec3`, e
[ADR 0062](adr/0062-policies.md) è Accettata: una policy di §59 la crea solo Tommaso, dalla rotta della creazione (la regola
66).

***Rivisto apertamente da Tommaso il 2026-11-02*** (5.14): dove questa voce diceva «`HIGH` resta fuori dalle policy (ADR
0045 §3)», una policy che Tommaso crea **può coprire anche un'azione `HIGH`**, con uno scope stretto, dei tetti e una scadenza; `CRITICAL` resta
fuori, e nessuna policy copre un'azione che tocca il sistema di sicurezza di ELA. **Il resto di questa voce resta**: il
livello non si abbassa mai, e una policy la crea solo Tommaso. Fino a M13.14, che lo costruisce, il codice è quello di
ADR 0062, e nessuna policy raggiunge una `HIGH`. ***Annotato il 2026-11-12***: M13.14 lo costruisce — ADR 0068, Proposta
fino alla prova a mano —: `fs.write`, `browser.act` e `browser.act_as_you` dichiarano i loro termini e leggono la riga
`APPROVAL_UNLESS_POLICY`; `terminal.run`, il login e le quattro capability dei file chiedono a ogni uso, fino a M13.16 e
M13.15. ***Annotato il 2026-11-13***: la prova a mano di M13.14 è passata, e ADR 0068 è Accettata.

*Perché nessun ADR:* è una scelta d'ordine e di perimetro — quale milestone, quando, che cosa
eredita, che cosa resta fuori — e nessuna riga di codice la contiene. Le parti tecniche prendono il
loro ADR con la milestone che le costruisce, come per la Fase 17 (5.10): il livello `HIGH` e la
revisione di ADR 0011 con M13.1, il posto del verifier e i pesi con M13.3.

### 5.12 L'ordine della Fase 14, e perché comincia prima che la 13 sia chiusa

La **Fase 14 è registrata** — M14.1 e M14.2 dal 2026-09-25, dalla review della SPEC di M13.3, M14.3 e
M14.4 dal 2026-09-30 — e ~~**non è cominciata**: nessuna sua milestone è uscita da `Proposta`, che è il criterio di
§4.1. Non ha ancora un nome, e lo avrà dal changelog quando consegnerà la prima.~~ **è cominciata il 2026-10-07**,
quando M14.1 è arrivata su `main` fuori da `Proposta` (il merge `cc26a85`; sul suo branch era Implementata dal
2026-10-06); il nome glielo dà il changelog (***corretto il 2026-11-02***, risposta 14 di
`docs-registrazioni-di-novembre`, nella forma della sua risposta 9 per §4.1: la frase era falsa dal 2026-10-07, e
nessun test se n'è accorto). ***Annotato il 2026-10-07***:
M14.1 è fatta (5.9), e **M14.2 è implementata, fino alla prova a mano** ([ADR 0058](adr/0058-planner.md),
Proposta finché la sezione 24 della guida non passa sul Mac). ***Annotato il 2026-10-08***: **la prova a mano di
M14.2 è passata** sul Mac a `f2b67c0`, e ADR 0058 è Accettata: ELA scrive i piani. ***Annotato il 2026-10-09***:
**M14.6 è implementata** — Haiku 5.5 nel listino, [ADR 0061](adr/0061-haiku-5-5.md) — e **M14.3 è implementata, fino
alla prova a mano** ([ADR 0060](adr/0060-guided-browser.md), Proposta finché la sezione 26 della guida non passa sul
Mac): il modello guida il browser, un gesto alla volta, e ogni gesto è deciso dal Guardian. ***Annotato il
2026-10-09***, più tardi: **la prova a mano di M14.3 è passata** sul Mac a `f58a6cb`, e ADR 0060 e ADR 0061 sono
Accettate.

***Dal 2026-11-13 l'ordine vive in [`ROADMAP.md`](ROADMAP.md)*** (decisione 6 di `docs-roadmap`). L'ordine
scritto in questa voce — anche nelle righe delle milestone qui sotto — resta come storia, e da quel giorno qui non si
scrive nessuna frase d'ordine nuova.

**L'ordine è M14.1 → M14.2 → M14.3 → M14.4**, con M14.4 più avanti nella fila, dopo M13.5; ognuna ha la
sua ragione. ***Annotato il 2026-10-08***: **M14.6 viene prima di M14.3**, sullo stesso branch (decisione 27 della review
della SPEC di M14.3); M14.5 resta fuori dalla fila. ***Annotato il 2026-11-02*** (la fila rivista, 5.10): **M14.7** viene
dopo M13.11 e prima di M13.5, quindi prima di M14.4; **M14.6b** sta fuori dalla fila, e si fa entro il 2026-11-28.

- **M14.1 — il tetto di spesa** (§30). **La prima**, perché nessuna capability della fase che spende
  nasce prima del tetto (5.9).
- **M14.2 — il Planner** (§13). **Dopo M14.1**, perché è la prima milestone che chiama il modello per
  decidere, e una chiamata che decide spende. **Che cosa è vero del Planner** (ADR 0058): non chiama
  nessun provider — la sua chiamata è uno step `model.complete` di un task figlio, con la domanda, il
  caso peggiore di 4,26 $ e il tetto di M14.1 —; il piano che il modello scrive passa le funzioni di chi
  decide prima della porta, entra con `engine.plan` e non si avvia da sé; il piano dice chi l'ha scritto;
  il contesto resta fuori dal prompt, e nessuno step sceglie una macchina.
- **M14.3 — il browser guidato dal modello** (§19). **Registrata il 2026-09-30**: da una frase il modello
  guarda la pagina e sceglie il gesto dopo. L'obiettivo di Tommaso è aprire, leggere, cercare e navigare
  senza chiedere, dove il livello lo permette o una sua policy di §59 lo copre (5.11); mandare qualcosa a
  nome di Tommaso chiede ogni volta; «cercare» è navigare, un `browser.read`. È lavoro agentico (5.7).
  ***Rivisto apertamente da Tommaso il 2026-11-02*** (5.14): «mandare qualcosa a nome di Tommaso chiede ogni volta»
  resta vero **salvo una sua policy che lo copra**, con uno scope stretto — un sito, un contatto —, dei tetti e una
  scadenza. Lo costruisce M13.14; fino a lei, chiede ogni volta. ***Annotato il 2026-11-12***: costruito da M13.14 per
  `browser.act` e `browser.act_as_you` (ADR 0068), con i confini che Tommaso sceglie — i siti, gli usi se li mette, una
  scadenza sempre —; il login e i file dal browser con M13.15.
  **Dopo M14.2**, e non aspetta M13.9: le pagine pubbliche non vogliono il login, e WhatsApp Web, che lo
  vuole, passa nella prova a mano di M13.9. ***Annotato il 2026-10-10***: nella prova a mano di **M13.10**
  (decisione 37 della review della SPEC di M13.9). ***Annotato il 2026-10-15***: ne esce anche lì, finché la causa
  della barra di caricamento ferma non è nota (ADR 0065 §5).
- **M14.4 — il computer guidato dal modello** (§20). **Registrata il 2026-09-30** dalla review della
  registrazione: il meccanismo di M14.3 riusato sullo schermo, sotto la 5.7, sopra la capability di M13.5.
  **Subito dopo M13.5**, e se M13.5 non entra non entra nemmeno lei.
- **M14.6 — Haiku 5.5 nel listino** (§25, §30). **Registrata e decisa il 2026-10-08** dalla review della SPEC di M14.3
  (decisione 27): Claude Haiku 5.5, uscito il 2026-10-07, entra nel listino di ELA con le sue due fasce di prezzo; la
  funzione del caso peggiore di ADR 0057 §2 le conosce e resta sulla finestra; il profilo economico passa a Haiku 5.5, e
  Haiku 4.5 resta nel listino senza profilo; i byte del corpo di una chiamata che spende entrano nell'audit accanto al suo
  usage. **Su questo branch di M14.3, prima del suo codice** — la misura di M14.3 ha scelto il profilo economico per il
  browser, e quel profilo è Haiku 5.5 —, con ADR 0061 e senza una prova a mano sua: la prova di M14.3 gira su Haiku 5.5.
- **M14.7 — il lavoro su un progetto** (§24, §41). **Registrata il 2026-11-02** (decisione 4 di
  `docs-registrazioni-di-novembre`): ELA lavora su un progetto di Tommaso con una sessione di Claude Code, in un worktree
  suo; ciò che si approva è il diff, prima che tocchi il branch del progetto; il push chiede sempre, salvo una policy di
  M13.14 che lo copra; il merge su `main` non lo fa mai ELA; chi paga lo decide la cartella (5.8); sul repository di ELA
  stessa nessuna policy copre ciò che tocca il suo sistema di sicurezza (5.14). È lavoro agentico (5.7). **Dopo M13.11,
  prima di M13.5** ([`milestones/M14.7.md`](milestones/M14.7.md)). ***Annotato il 2026-11-13***: M13.14 ha lasciato
  `terminal.run` fuori dalle policy, fino a M13.16 (5.7). ***Annotato il 2026-12-24***: la sua SPEC rilegge apertamente
  «worktree», «prima che tocchi il branch» e il perimetro, che ora comprende la nascita del progetto (5.7 e 5.8).
- **M14.6b — Haiku 4.5 esce dal listino** (§25, §30). **Registrata il 2026-11-02** (decisione 5): nessun profilo lo
  nomina da M14.6, dal 2026-11-01 il libro del mese non ha prenotazioni di ottobre, e la data di ritiro della sua pagina è
  passata. **Fuori dalla fila**, con una condizione: si fa prima della prossima rilettura del listino, **entro il
  2026-11-28** ([`milestones/M14.6b.md`](milestones/M14.6b.md)). Fino a lei, la riga di M14.6 qui sopra — Haiku 4.5 nel
  listino senza profilo — resta vera. ***Annotato il 2026-11-12***: **M14.6b è fatta**, entro la condizione — Haiku 4.5
  è uscito dal listino, la prova a mano è passata a `e41b8a8`, e [ADR 0067](adr/0067-three-models.md) è Accettata —, e
  la riga di M14.6 qui sopra non è più vera: il listino ha tre modelli, riletti il 2026-11-11, e la prossima rilettura è
  entro il 2026-12-11.

**La Fase 14 comincia prima che la Fase 13 sia chiusa** (Tommaso e il revisore, 2026-09-30): dopo M6.3c,
M13.1c e M13.1d, e prima di M13.9. La fila intera sta nella 5.10, e la voce della Fase 13, la 5.11, lo
dice dall'altra parte.

*Perché:* **tutto ciò che Tommaso vuole dal browser e dal computer control passa da un modello che
guarda e decide.**

*Che cosa ne discende:* le milestone della Fase 13 che vengono dopo — M13.9, M13.10, M13.11, M13.5, M13.7,
M13.8 — trovano il Planner e il browser guidato dal modello già fatti, e la 5.11 annota la frase «un
piano continua ad attaccarsi a mano», vera fino a lì. La milestone delle policy di §59 la apre la prima
che ne ha bisogno (5.11). **Una policy per contatto senza domanda** — a
questo contatto ELA scrive senza chiedere — è una decisione futura di Tommaso, con un ADR che rivede
ADR 0045 §3: non entra in M14.3. ***Annotato il 2026-11-02***: **decisa** — Tommaso porta le sue policy alle azioni
`HIGH` (5.14), e l'ADR che rivede ADR 0045 §3 è quello di M13.14.

*Perché nessun ADR:* è una scelta d'ordine, e nessuna riga di codice la contiene. Le parti tecniche
prendono il loro ADR con la milestone che le costruisce: il tetto con M14.1, che rivede apertamente
ADR 0021 e ADR 0022 (5.9); il Planner con M14.2; il browser guidato dal modello con M14.3, e lo schermo
con M14.4.

### 5.13 Un piano scritto a mano prova un pezzo, non è il prodotto

Decisione di Tommaso del 2026-10-13, scritta dalla review di M13.9 dello stesso giorno (decisione 156).

**Un piano scritto a mano prova un pezzo: non è il prodotto.** Le prove a mano di una capability nuova usano
un piano in `docs/examples/`, scritto da chi l'ha costruita: dice che il pezzo funziona, e non che Tommaso
può usarlo. **Ogni capability deve essere raggiungibile da una frase — dal Planner o da una sessione — prima
che la sua fase si chiuda.** Una capability che si raggiunge solo con un piano a mano resta aperta nella
sua fase, con il nome della milestone che la porta a una frase.

*Il primo caso*: `browser.login`, che oggi lo raggiunge solo `docs/examples/login-news-ycombinator.json`.
Lo porta a una frase M13.10 — il login chiesto dal modello dentro una sessione guidata, annotato lì lo stesso
giorno.

*Perché nessun ADR:* è una regola su quando una fase è chiusa, e nessuna riga di codice la contiene.

### 5.14 Le policy di Tommaso arrivano alle azioni `HIGH`

Decisione di Tommaso del 2026-11-02, con le sue parole: «se imposto una policy qualsiasi cosa chieda di fare la policy la
può fare ELA senza autorizzazioni; solo io posso impostare policy e lei non può modificare le sue policy». La forma è del
revisore, sul branch `docs-registrazioni-di-novembre` (decisione 2).

**Una policy che Tommaso crea può coprire anche un'azione `HIGH`**: dentro i suoi confini ELA la fa senza chiedere. È una
**revisione aperta** della decisione del 2026-09-30 — «mandare qualcosa a nome di Tommaso chiede ogni volta» (5.12, la voce
di M14.3) e «`HIGH` resta fuori dalle policy (ADR 0045 §3)» (5.11, «Chi apre la milestone delle policy di §59») —, annotata
in quei due posti. La costruisce **M13.14** ([`milestones/M13.14.md`](milestones/M13.14.md)), dopo M13.13 nella fila della
5.10, e il suo ADR rivede ADR 0045 §3 — «`HIGH` è il livello che non raggiungono» — e la riga di ADR 0062 §1 che rifiuta
la dichiarazione alla costruzione del catalogo — «no policy reaches a HIGH (ADR 0045 §3)». **Fino a lei il codice è quello
di oggi**, e nessuna policy raggiunge una `HIGH`. ***Annotato il 2026-11-13***: M13.14 è fatta, con la prova a mano
passata, e [ADR 0068](adr/0068-policies-on-high.md) è Accettata: da lei una policy raggiunge `fs.write`, `browser.act` e
`browser.act_as_you`. ***Annotato il 2026-11-17***: M13.15 porta le policy al login e alle quattro capability dei file dal
browser, con una seconda dimensione — i siti di un file, le voci del vault di un login — ([ADR
0071](adr/0071-policies-on-login-and-files.md), Proposta fino alla prova a mano della sezione 34): dopo di lei l'unica
`HIGH` che chiede a ogni uso è `terminal.run`, fino a [M13.16](milestones/M13.16.md). ***Annotato il 2026-11-18***
(ultimo blocco di `m13.15-le-policy-al-login-e-ai-file`, decisione 128): M13.15 è fatta, con la prova a mano della
sezione 34 passata a `fe776f4`, e ADR 0071 è Accettata: una policy raggiunge il login e le quattro capability dei file dal
browser. Sullo stesso branch, nate dalla sua prova, M13.9d — una chiusura del browser ha un limite, [ADR
0072](adr/0072-a-closing-has-a-limit.md) — e M13.13c — il browser del profilo dimentica i suoi scaricamenti, [ADR
0073](adr/0073-the-profile-forgets-its-downloads.md) —, Accettate.

*Perché:* Tommaso vuole decidere una volta, lui, che cosa ELA fa da sola, invece di rispondere ogni volta alla stessa
domanda. §59 lo prevede — «Puoi modificare liberamente i file dentro questa cartella» è una policy su `fs.write`, che in
ELA è `HIGH` —, e il livello non si abbassa: resta `HIGH`, e ciò che lo copre è una riga che Tommaso ha scritto, con i
suoi confini e una fine. È la forma che la 5.11 dà alle `MEDIUM` — «mai abbassando il livello» —, un livello più su.

*Che cosa ne discende* — la forma decisa dal revisore, che M13.14 ha fra i criteri che la sua SPEC non può togliere:

- **(a) Una policy creata da Tommaso può coprire un'azione `HIGH`.**
- **(b) `CRITICAL` resta fuori.** §30 vuole per un pagamento un'«autorizzazione esplicita», e dice che «Un semplice:
  "Sì" fuori contesto non deve automaticamente autorizzare un pagamento critico»; §65 vuole ELA limitata
  nell'«eseguire azioni finanziarie senza consenso». **Una policy è un sì dato prima del contesto.**
- **(c) Solo Tommaso crea e revoca una policy**, dalla console o dalla CLI, e cambiarla vuol dire revocarla e crearne
  un'altra; ELA non ne crea, non ne allarga e non ne revoca nessuna, e non può proporne una e approvarla da sé. **Oggi è
  vero**: la regola 66 e le identità che arrivano alle rotte delle policy, con i test nominati in M13.14, nella sezione
  «(c)». Ciò che manca — un test che dica che una policy non si cambia, le rotte provate per ogni identità, e la strada di un
  programma che legge il gettone del Core — è fra i criteri di M13.14.
- **(d) Nessuna policy copre un'azione che tocca il sistema di sicurezza di ELA** — le policy, il Guardian e il suo
  codice, l'audit, il `.env`: §65, «modificare arbitrariamente il proprio sistema di sicurezza». **Oggi lo garantisce il
  fatto che nessuna policy raggiunge una `HIGH`**: le due capability che una policy copre sono sessioni del browser, e la
  radice di ADR 0045 §5 tiene `fs.*` fuori dal database, dal `.env` e dall'albero sorgente. **Non lo garantisce niente per
  `terminal.run`**, il cui scope sono i programmi e non i file, e la cui sola difesa è il sì a ogni uso: **resta fuori
  dalle policy** finché la SPEC di M13.14 non dimostra un confine che tenga il sistema di sicurezza fuori dalla sua
  portata (risposta 8 del 2026-11-02). Il dettaglio è in M13.14, nella sezione «(d)». Vale anche per M14.7, sul repository di ELA.
  ***Annotato il 2026-12-24***: la SPEC di M14.7 è più stretta — il repository di ELA, e ogni sua copia, è **rifiutato** come progetto; lo apre
  M16.1.
  ***Annotato il 2026-11-13***: da M13.14 una policy raggiunge una `HIGH`, e ciò che tiene (d) è in ADR 0068 — i posti
  protetti di §7, a ogni scrittura, e `terminal.run` fuori dalle policy fino a [M13.16](milestones/M13.16.md) —, con le
  tre strade che una policy non chiude, dichiarate lì: il limite è vero quanto le cartelle e i siti scelti.
- **(e) Una policy su un'azione `HIGH` ha uno scope stretto** — un sito, un contatto, una cartella —, **dei tetti e una
  scadenza**, e l'anteprima nomina ciò che ELA farà senza chiedere. Le forme le decide la SPEC.
  ***Rivisto da Tommaso il 2026-11-12*** (M13.14, decisione 2 del suo prompt), con le sue parole: «voglio che ELA possa
  avere qualsiasi policy che io voglia […] il limite irrevocabile è che ELA non può creare policy da sola, quindi non
  mettiamo limiti». Una policy su un'azione `HIGH` ha **i confini che Tommaso sceglie** — lo scope una lista di quante
  voci vuole, il tetto agli usi facoltativo, vuoto per «senza limite» —, **una scadenza sempre**, da 1 a 90 giorni, e
  l'anteprima nomina ciò che ELA farà senza chiedere. (a), (b), (c) e (d) restano: sono ciò che rende vero quel limite.
  La revisione datata è nella SPEC di [`milestones/M13.14.md`](milestones/M13.14.md).

*Perché nessun ADR:* è una decisione di prodotto e di perimetro — fin dove arriva un sì dato prima — e nessuna riga di
codice la contiene ancora. La parte tecnica prende l'ADR di M13.14, come le `MEDIUM` hanno preso ADR 0062 con M13.12.

### 5.15 Tutto il computer, ELA che si migliora, e i numeri riservati

Decisioni di Tommaso del 12 e del 13 novembre 2026, nella forma del branch `docs-roadmap` (decisione 7). **L'ordine
che ne discende non sta qui**: sta in [`ROADMAP.md`](ROADMAP.md), che da quel giorno è il solo posto dove vive.

- **ELA deve poter lavorare su tutto il computer.** I file: lo scope di `fs.*` diventa un elenco di cartelle che
  sceglie chi usa ELA, fino alla sua home, e i posti protetti si controllano a ogni uso, come da M13.14 (ADR 0068) —
  è **M13.17**, riservata. ***Annotato il 2026-11-18*** (decisione 130 dell'ultimo blocco di M13.15): è la prossima,
  e il suo documento è nato, [`milestones/M13.17.md`](milestones/M13.17.md). E il controllo del computer: mouse,
  tastiera e schermo, M13.5 e M14.4.
  ***Annotato il 2026-11-19*** (M13.17, [ADR 0074](adr/0074-filesystem-up-to-the-home.md), Proposta fino alla prova
  a mano della sezione 35 della guida): costruita sul branch `m13.17-i-file-di-tutto-il-computer` — la radice fino
  alla home, lo scope un elenco di cartelle in JSON, i posti di ELA rifiutati a ogni uso come prima e unica linea, una
  lettura con la sua dimensione nella domanda e un tetto di 8 MiB, un limite di 10 secondi a ogni attesa del disco. I
  programmi che ELA lancia non entrano fra i posti: derivarli a mondo chiuso è **M13.20**, riservata.
  ***Annotato il 2026-11-19, dopo la prova*** (ultimo blocco di M13.17, decisioni 64 e 69): **M13.17 è Implementata**, con
  la prova a mano della sezione 35 passata a `a7ad7af` — le scritture e la lettura in Documents e in Desktop sotto la
  radice alla home, Library negata senza domanda, i rifiuti dell'avvio, una policy su una cartella della seconda voce —;
  il suo ADR è [0074](adr/0074-filesystem-up-to-the-home.md). M13.20 è riservata nella tappa 5, prima voce
  ([`ROADMAP.md`](ROADMAP.md)).
- **ELA si migliora da sola, e il sì e il merge restano di Tommaso** — la Fase 16, §35–§38. ELA ripara il proprio
  codice quando glielo si chiede, con il meccanismo di M14.7 puntato sul suo repository; si accorge dei propri errori
  e propone; prova una modifica su una copia, la confronta con la versione di prima, e torna indietro. **Il diff si
  approva e il merge non lo fa mai ELA**, come per ogni progetto su cui lavora (5.7); e sul repository di ELA nessuna
  policy copre ciò che tocca il suo sistema di sicurezza (5.14, punto (d)). I numeri sono **M16.1, M16.2 e M16.3**,
  riservati.
- **La pulizia prima di M13.15**: M13.4g, M13.13b e M9.5, su un branch solo. È una revisione aperta della fila come
  la 5.10 la annotava il 2026-11-12 — M13.14, M13.15, M13.4g, M13.11 (risposte 18 e 19 della review della SPEC di
  M13.14) —, che metteva M13.15 prima di M13.4g. M9.5 guadagna la misura di dove va
  il tempo della CI e di `make check`, con la regola per decidere scritta prima dei numeri
  ([`milestones/M9.5.md`](milestones/M9.5.md)).
- **I numeri nuovi sono riservati, e il documento si scrive quando tocca.** Un numero riservato ha una riga in
  `ROADMAP.md` — il titolo, che cosa porta, le sezioni della spec — e nessun documento; il documento nasce quando la
  milestone è la prossima o quella dopo, e quel giorno la riga esce dalle riservate.

*Che cosa ne discende:* l'ordine ha un posto solo, e `tests/docs/test_roadmap.py` lo tiene a mondo chiuso con i
documenti delle milestone — ogni `Proposta` una volta sola, lo stato del suo documento accanto, ogni numero con un
documento oppure riservato, mai tutti e due. Le file della 5.10, della 5.11 e della 5.12 restano come storia, con una
riga datata, e qui non si scrive più nessuna frase d'ordine. Un numero riservato non è una registrazione: la Fase 16
non ha documenti, e per la 4.1 non è registrata.

*Perché nessun ADR:* sono decisioni di prodotto e d'ordine — che cosa ELA deve poter fare, chi tiene il sì, quando si
scrive un documento — e nessuna riga di codice le contiene ancora. La parte tecnica di ciascuna prende l'ADR della
milestone che la costruisce.

## 6. I debiti datati

Un debito datato è un difetto **trovato lavorando e non riparato lì**, scritto in un ADR con la
data, con chi lo paga, e con la difesa più piccola possibile: un test che si accorge del pagamento.
Il criterio è di ADR 0025 §1; la forma è di ADR 0035 §7, che è anche il primo ad essere stato
pagato da chi doveva.

***Annotato il 2026-11-11*** (M13.13, decisioni 21, 43 e 52 del suo branch): un debito ha **tre stati**. Oltre ad
**aperto** e **saldato da**, **ridichiarato in**: chi doveva pagarlo ha finito senza pagarlo, e il debito è a carico di
un altro, in una sezione che è a sua volta un debito datato — con la sua data e il suo pagatore — di un altro ADR, la
cui intestazione dice quale debito porta. La riga vecchia non è più aperta e dice dove guardare; quella aperta è la
nuova. Un pagamento resta l'ultima parola. Il primo è il debito di ADR 0065 §6, ridichiarato in ADR 0066 §10.

<!-- generato da scripts/generate_stato.py: i debiti datati -->

| Debito | Dichiarato | A carico | Stato |
|---|---|---|---|
| ADR 0048 §9 — il terminale su un nodo, ridichiarato | 2026-09-25 | di M13.7 | **aperto** |
| ADR 0048 §10 — il residuo di Linux del terminale, ridichiarato | 2026-09-25 | di M13.7 | **aperto** |
| ADR 0035 §7 — i numeri in coda a `CONSTANTS` non contano più niente | 2026-09-09 | della milestone sulla disciplina della suite | saldato da ADR 0036 §10 |
| ADR 0036 §12 — `PROVIDER_CALLED` non lo scrive nessuno | 2026-09-10 | di chi aggiungerà il prossimo `AuditEventType` | saldato da ADR 0037 §14 |
| ADR 0041 §5 — i test che aspettano, e le difese che costano un terzo della suite | 2026-09-18 | della milestone sulla disciplina della suite | saldato da ADR 0069 §2 |
| ADR 0044 §8 — il battito di `local`, e la prima vista che l'ha reso visibile | 2026-09-20 | della Fase 13 | saldato da ADR 0048 §2 |
| ADR 0047 §16 — il surrogato isolato fuori dal piano | 2026-09-24 | di M13.3 | saldato da ADR 0048 §3 |
| ADR 0047 §17 — i test di Windows che nessun job raccoglie | 2026-09-24 | di M13.3 | saldato da ADR 0048 §5 |
| ADR 0047 §18 — gli skip sul sistema che il test copre, che nessuno vede | 2026-09-24 | di M9.5, la milestone sulla disciplina della suite | saldato da ADR 0069 §1 |
| ADR 0052 §15 — il «ferma» a metà di uno step del browser | 2026-09-29 | di M6.3c | saldato da ADR 0054 §11 |
| ADR 0053 §2 — il runner della CI, da fissare entro il 2026-10-19 | 2026-09-30 | di M6.3c | saldato da ADR 0054 §1 |
| ADR 0054 §16 — il passo 8 della prova a mano, entro domenica 2026-10-04 | 2026-10-02 | del giro di domenica della prova di M6.3c, su `main` | saldato da ADR 0055 §7 |
| ADR 0063 §12 — il costo dei test di M13.9, sopra la soglia di ADR 0052 §16 | 2026-10-13 | di M9.5, la milestone sulla disciplina della suite | ridichiarato in ADR 0069 §4 |
| ADR 0065 §6 — un processo del browser lasciato su ubuntu da un test non identificato | 2026-10-14 | di M13.13, la milestone dei file dal browser | ridichiarato in ADR 0066 §10 |
| ADR 0066 §10 — il debito di ADR 0065 §6, ridichiarato — un processo del browser lasciato su ubuntu da un test non identificato | 2026-11-11 | di M13.11, la milestone del browser sul PC | saldato da ADR 0075 §9 |
| ADR 0069 §4 — il debito di ADR 0063 §12, ridichiarato — la parte di M13.9 senza binario, sopra la soglia | 2026-11-17 | di M9.8 | ridichiarato in ADR 0094 §3 |
| ADR 0069 §5 — le attese che nessun elenco conosceva | 2026-11-17 | di M9.8 | ridichiarato in ADR 0094 §4 |
| ADR 0094 §3 — il debito di ADR 0069 §4, ridichiarato — il costo dei test di M13.9 | 2026-12-28 | di M9.12 | saldato da ADR 0097 §5 |
| ADR 0094 §4 — il debito di ADR 0069 §5, ridichiarato — la regola, le letture dell'uscita e il criterio per tutta la suite | 2026-12-28 | di M9.12 | saldato da ADR 0097 §4 |

<!-- fine del blocco generato: i debiti datati -->

## 7. Come si riparte

1. **Leggi `CLAUDE.md`** alla radice: è il contratto di lavoro (una milestone alla volta,
   architettura non negoziabile, gate di qualità). E **leggi [`ROADMAP.md`](ROADMAP.md)**: ***dal
   2026-11-13*** l'ordine delle milestone vive lì, e la prossima è la prima voce che non è fatta.
2. **Leggi le sezioni della spec** che riguardano la milestone, e gli ADR che la continuano —
   [`adr/README.md`](adr/README.md) è l'indice, e non può diventare stantio.
3. **Scrivi la SPEC** della milestone in `docs/milestones/<id>.md`, con che cosa entra, che cosa
   **non** entra, i criteri di accettazione e i test previsti. **Fermati e mostrala** prima di
   implementare.
4. **Fai girare la suite**: durante il lavoro, i test del pezzo che tocchi; `make check` ~~in primo
   piano,~~ una volta sola, alla fine della milestone, **letto intero** — sorvegliarlo costa più del
   lavoro che sorveglia, e tagliargli la coda costa il giro. In primo piano se sta nel limite del
   comando; altrimenti in sfondo, con l'uscita intera in un file, una notifica sola alla fine e il file
   letto intero (***rivisto il 2026-11-02***: la regola di `CLAUDE.md`). Il controllo Linux è la CI sul branch,
   che il merge vuole verde su entrambi i runner di `make check`, e da M12.4 c'è anche la suite del
   nodo su `windows-latest`; `make check-linux` serve a riprodurre qui una CI rossa su ubuntu,
   fingendo l'altra metà della matrice (i suoi limiti sono scritti in `tests/foreign_machine.py`).
5. **Fai partire ELA**: [`GETTING_STARTED.md`](GETTING_STARTED.md), comando per comando — e da
   M12.3 anche questa macchina come nodo, in un terzo terminale (§11 di quel documento): un nodo è
   un comando in primo piano, e vive quanto la finestra (ADR 0039 §6).
6. **Quando aggiungi una milestone, un ADR, una regola o una capability, rigenera questo file.**
   `make check` te lo ricorda fallendo.
