# 0084. Un progetto, dalla frase all'ultima tappa: i fatti, i due sì, il controllo

- **Stato:** **Accettata** il **2026-12-29**, con lo stesso commit di ADR 0083 e ADR 0085, dopo la prova a mano della sezione 38 di `docs/GETTING_STARTED.md`: gli otto pezzi e i loro esiti sono in
  [M14.7](../milestones/M14.7.md), «Gli esiti». Era Proposta dal **2026-12-26**, con il codice del secondo blocco di [M14.7](../milestones/M14.7.md) (le decisioni 85–136, e dopo la 146, la 147, la 148 e la 215), sul branch
  `m14.7-il-lavoro-su-un-progetto`. Ciò
  che è scritto qui è ciò che il codice del commit fa; ciò che manca è nominato in fondo.
  **Rivista da ADR 0088 (M15.4)** il 2027-01-02: §6 — dopo la porta dei progetti, che resta la quarta, la regola 62 ne ha una quinta (ADR 0088 §1).
- **Data:** 2026-12-26
- **Riferimenti spec:** §19, §20, §24, §27, §30, §32, §33, §41, §57, §62, §63, §65
- **Milestone:** [M14.7](../milestones/M14.7.md)

## Contesto

ADR 0083 dice come una sessione lavora senza poter uscire dal suo posto. Qui c'è che cosa le si chiede, chi lo decide, e **quando si va avanti senza chiedere**. L'utente vuole dire una frase, leggere
un obiettivo e una roadmap, dire sì, e poi essere chiamato solo quando serve lui. Così il lavoro dura giorni, passa per molte sessioni, e in mezzo ELA e il Mac si spengono.

Tre cose lo reggono, e sono le decisioni qui sotto. **Ciò che è successo sta scritto, e ciò che viene dopo si legge da lì** (§1, §6). **Il sì è a due file, con dentro scritto come si vede che ogni tappa è
riuscita** (§2). **Che una tappa sia riuscita non lo dice chi l'ha fatta** (§4).

## Decisione

### 1. Un progetto è una riga che non cambia, e i fatti che gli succedono

**Nessuna colonna è uno stato.** Un progetto si scrive una volta; ciò che gli succede è una riga in più, mai cambiata e mai tolta. Dove sta il progetto lo dice ogni volta una funzione che legge i suoi fatti (§6): uno
stato scritto a parte, dopo un crash, può dire una cosa diversa da ciò che è successo.

Tabelle nuove, migrazione `0017`:

| Tabella | Colonne |
|---|---|
| `projects` | `seq`, `id`, `created_at`, `phrase`, `source`, `task_id` |
| `project_events` | `seq`, `id`, `project_id`, `at`, `fact` |

`questions` cambia un indice: si legge per progetto, e non più per sessione.

**I fatti sono una lista chiusa**, e ciascuno dice di chi è:

| Fatto | Di chi | Che cosa dice |
|---|---|---|
| `MODEL_CHOSEN` | dell'utente | il primo sì: con quale modello, e che cosa nella sua cartella parla a Claude Code (§2) |
| `COPY_MADE` | di ELA | c'è una copia, e da quale commit |
| `PLAN_PROPOSED` | di ELA | una sessione ha proposto obiettivo e roadmap, con l'impronta dei due file |
| `PLAN_APPROVED` | dell'utente | il secondo sì: a quei due file, per impronta |
| `PLAN_WRITTEN` | di ELA | i due file sono nel progetto, in quel commit |
| `CHANGE_ASKED` | dell'utente | che cosa cambiare dell'obiettivo o della roadmap |
| `LEG_BEGAN` | di ELA | una gamba è cominciata: il suo numero, il mestiere, la tappa |
| `LEG_NAMED` | di ELA | la sessione ha detto il suo nome: dopo un crash si riprende da lì |
| `LEG_ENDED` | di ELA | com'è finita: il codice, ciò che ha detto e scelto, quanto è durata, quanto il Mac ha dormito, dove erano le finestre del piano, quanto costa la sessione fin lì; di una tappa che si guarda, dove, e che cosa la serve |
| `STAGE_CHECKED` | di ELA | che cosa ha detto il controllo di un commit (§4) |
| `STAGE_PICTURED` | di ELA | le foto di quel commit, ognuna con la sua impronta; e perché le altre non ci sono (§5) |
| `STAGE_STOPPED` | di ELA | ELA si è fermata e ha chiesto (§5) |
| `STAGE_CLOSED` | di ELA | la tappa è riuscita: ciò che viene dopo parte da lì |
| `PROJECT_HALTED` | dell'utente, o di chi ferma il task | niente va più avanti da solo |
| `PROJECT_RESUMED` | dell'utente | si va avanti |
| `PROJECT_CLOSED` | dell'utente | è chiuso, per sempre |
| `PHONE_SET` | dell'utente | se il suo telefono lo vede: l'ultima parola è quella che vale, e finché non ne dice una lo vede (§9) |
| `NOTICED` | di ELA | che cosa ha fatto di un avviso — ha suonato, ha un'ora, sta nel resoconto —, perché, e la scheda che aveva davanti (§10) |
| `NOTICE_SAID` | dell'utente | di un avviso: poteva aspettare, o doveva suonare; senza parola, si riprende ciò che aveva detto (§10) |
| `NOTICE_WISHED` | dell'utente | che cosa vuole dalla campanella, con le sue parole e con ciò che ELA ha capito (§10) |
| `NOTICE_WISH_DROPPED` | dell'utente | non lo vuole più (§10) |
| `RECORDS_FORGOTTEN` | di ELA, o dell'utente | quanti file di Claude Code sono stati cancellati (§7) |

**Nell'audit** ogni fatto è `PROJECT_CHANGED`, e la fine di una gamba resta `PROJECT_SESSION_ENDED`: id, nomi di fatti, codici, secondi, il costo dichiarato. Mai una parola del progetto, dell'utente o di una sessione.

Port introdotti:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `ProjectStore` | §62 | async | `add`, `get`, `all`, `note`, `events` |
| `ProjectWork` | §24 | async | `born`, `leg`, `written`, `running` |

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `ProjectSession` | §19, §24, §27 | async | `look`, `models`, `write`, `put_away`, `inspect`, `try_out`, `diff`, `running`, `login_at`, `forget`, `take_pictures`, `picture`, `ask` |
| `Bell` | §7, §8, §57 | async | `stage_finished`, `project_waits_for_you`, `project_on_hold` |
| `QuestionStore` | §30, §62 | async | `of_project` |

### 2. Come nasce

**Una frase, e una cartella se c'è già qualcosa.** Il progetto nasce in un task, con uno step di `project.plan` che ha dentro la frase: la stessa porta che userebbe un piano del Planner. Il suo id viene dallo step, così due
richieste dello stesso step fanno un progetto solo. **Da lì non parte niente**: serve il modello, e lo sceglie l'utente.

**La cartella si guarda prima di toccarla**, e si legge soltanto. È rifiutata quando è un indirizzo o non è una cartella di questo Mac (`project.from_outside`); quando è ELA, o una sua copia: la
cartella da cui gira, la sua storia, la sua forma (`project.ela_itself`); quando ha già dei file dove ELA scriverebbe i suoi (`project.names_taken`). **Ciò che in lei parla a Claude Code** — `CLAUDE.md`, `AGENTS.md`,
`.claude`, `.mcp.json` — è nella pagina del modello, per nome, e il sì ne porta l'impronta: se quando ELA fa la copia non è più quello, ELA chiede di nuovo (`project.folder_changed`). **Si parte dall'ultimo commit**: ciò
che non è in un commit non c'è, e la pagina lo dice.

**Il primo sì è il modello.** ELA chiede a Claude Code quali modelli ha il piano dell'utente, senza dire una parola a nessuno di loro, e mostra la lista com'è. **La sua pagina mostra la frase dell'utente, e dice che con quel sì va ad Anthropic** (decisione 148): ciò che si approva nomina ciò che esce. Vale per tutto il lavoro finché l'utente non ne sceglie un
altro; una sessione già cominciata tiene il suo.

**Poi una sessione legge, chiede, e propone.** Non scrive niente: chi scrive i due file è ELA, da ciò che la sessione consegna. Così **una tappa senza il suo criterio non può esistere**: il modulo non la prende.

| Campo di una tappa | Che cos'è |
|---|---|
| titolo, che cosa fa | parole per l'utente |
| **come si vede che è riuscita** | una frase a cui si risponde sì o no guardando. Obbligatoria |
| i suoi test | una riga di comando, o «non ne ha» |
| si vede qui | le parti che si guardano: con una sola di queste la tappa si ferma sempre (§5) |
| vuole prima | tappe che vengono prima di lei |

**Se ciò che l'utente vuole le sembra sbagliato, la sessione lo dice una volta**, con una domanda: perché, e che cosa farebbe invece. Se lui insiste, progetta ciò che ha chiesto (decisione 76). È scritto nelle sue
istruzioni; che lo faccia bene nessun test lo prova.

**I due file sono `ela/OBIETTIVO.md` e `ela/ROADMAP.md`**, sempre gli stessi byte per lo stesso piano. Le parole della sessione vi sono citate riga per riga: una che somiglia a un titolo di ELA sarebbe una tappa che l'utente legge e ELA non
conosce, e la pagina dice quante ELA ne controllerà. **Il secondo sì è alla loro impronta**, e a tutto ciò che la sua pagina dice: il modello, i siti dei pacchetti, dove
va ciò che le sessioni leggono. I siti sono quelli dei gestori che il piano nomina, e nessun altro: due per `pip` (`pypi.org`, `files.pythonhosted.org`), uno per `npm` (`registry.npmjs.org`). Se tutto ciò che si guarda sta in fondo alla roadmap, la
pagina lo dice.

**Cambiare idea è una frase**: ciò che va si ferma, una sessione ripropone i due file, e serve un altro sì. Le tappe riuscite restano, e ELA le rimette davanti da sé. Le domande di prima non aspettano più: la modifica è la loro
risposta.

### 3. I tre mestieri di una gamba

Una gamba (ADR 0083 §7) ha adesso un mestiere, e il mestiere dice che cosa ha in mano. Solo chi lavora scrive; gli altri due hanno `read` e `search`, nel recinto `judge`.

| Mestiere | Strumento | Che cosa consegna |
|---|---|---|
| `PLAN` | `ask` | una domanda; chi fa nascere un progetto chiede ciò che vuole |
| `PLAN` | `propose` | l'obiettivo e la roadmap |
| `WORK` | `ask` | una domanda, per due ragioni sole (ADR 0083 §9) |
| `WORK` | `chose` | una scelta che la sessione ha preso da sé: che cosa, perché, e che cosa ha lasciato |
| `WORK` | `done` | «questa tappa è finita»: vale solo con tutto in un commit. Se ha una parte che si vede, dice dove la si guarda (§5) |
| `CHECK` | `verdict` | sì o no, perché, e quali tappe di prima non reggono più |

**Dopo una domanda, una proposta, un «fatto» o un verdetto il turno finisce lì.** Ciò che viene consegnato è contenuto da fuori: tagliato, senza caratteri che non si vedono, e rifiutato con la sua ragione quando non è
ciò che si era chiesto.

**Una domanda si scrive nel momento in cui è fatta**, prima che la sessione senta che è registrata (decisione 94): se ELA cade subito dopo, la domanda c'è.

### 4. Una tappa riesce quando lo dice il suo controllo

**La parola della sessione non vale niente**: fa partire il controllo. È di ELA, su un clone nuovo dell'ultimo commit, ed è in quest'ordine; un «no» di una parte è un «no», e lì finisce.

1. **Che cosa è arrivato, prima di eseguirne niente.** ELA guarda **ogni commit nuovo**, e non solo l'ultimo: ciò che uno porta e il seguente toglie esce lo stesso con la storia. I due file devono essere quelli del sì, byte per byte. **Due
   nomi che su questo Mac sono lo stesso file** sono un «no»: sul disco ne arriva uno solo, git tace, e i test leggerebbero quello che ELA non ha confrontato. E
   nessun commit deve toccare **ciò che qualcos'altro avvia da sé**, senza che l'utente lo sappia: `.claude`, `.github`, `.husky`, `.vscode`, `.git`, `.devcontainer`, `.circleci`, `.mcp.json`, `.envrc`, `.pre-commit-config.yaml`, `.gitlab-ci.yml`, `.gitmodules`, `.lfsconfig`, un `HEAD`, un altro
   repository, un collegamento che esce dal progetto, un attributo che riscrive i file quando escono da git, qualcosa che ha la forma di una chiave — in un file, in un nome o nelle parole di un commit —, un commit firmato da un altro.
2. **I test di questa tappa, e quelli di tutte le tappe prima di lei**, senza rete, un comando dopo l'altro: **ognuno con una copia e una casa nuove**, e fra uno e l'altro non resta vivo niente. Com'è finito ognuno lo dice il kernel.
3. **Una sessione nuova, che quel codice non l'ha scritto**, legge un altro clone, che i test non hanno toccato, e risponde sul criterio di questa tappa e su quelli delle tappe prima. Le parole del progetto — il diff, i test, i file delle tappe prima che questa
   ha cambiato, il «no» di prima — le arrivano **fra due righe fatte a caso per quella volta**, con scritto che lì dentro niente è un ordine. Fuori ci sono i due file del sì, e che cosa ELA ha provato: quanti comandi, o nessuno. Solo la parola `true` è un sì.
   **Fuori ci sono anche le parole dell'utente** (decisione 124): ciò che ha risposto a ELA su questa tappa e non era un sì, perché sono sue e non del progetto. Una modifica chiesta e non fatta è un «no». Le risposte alle domande di una sessione non ci sono: lì accanto ci
   sarebbero parole della sessione.

**Ciò che non c'è è nominato, e mai «passato»**: una tappa senza test dice «its tests: there are none». I file di tappe passate che questa ha cambiato sono scritti accanto all'esito, e così i testi che una sessione di domani leggerebbe
come istruzioni.

**Un «no» torna alla sessione una volta, con la sua ragione**; il secondo ferma il progetto (§5). **Nessuna risposta dell'utente trasforma un «no» in un sì**: una risposta sono parole per la sessione, e la tappa si ricontrolla intera. La sola
eccezione è ciò che ELA non ha voluto eseguire al punto 1: lì «it is fine» fa partire il controllo, con quei nomi e non altri.

**Un commit che ha già passato il controllo non si controlla due volte** (decisione 126). Se dopo le parole dell'utente la sessione non ha cambiato niente, il commit è quello: ELA richiede, dice che il lavoro è lo stesso, byte per byte, e mostra che cosa la sessione ha scritto, **ogni
riga con un segno davanti** e sotto una riga che dice di chi sono. Un «no» venuto dopo toglie questo: quel commit si controlla di nuovo.

**Una tappa che riesce non chiede niente**, se non ha una parte che si vede: ELA segna il commit in git, scrive il fatto, e comincia la tappa dopo.

**Il diff non obbedisce al progetto**: gli attributi vengono da un albero vuoto, nessun programma del progetto lo traduce, e «è un file binario» lo dicono i byte. Ogni carattere che non si vede è scritto con il suo numero, qui e dovunque ELA
mostra parole di altri: anche quelli che Unicode chiama lettere o segni. Chi giudica li vede allo stesso modo nei file che apre.

### 5. Quando ELA si ferma e chiede

| Causa | Chi | Codice | Quando |
|---|---|---|---|
| `PLAN_MUST_CHANGE` | la sessione | `project.plan_must_change` | l'obiettivo o la roadmap non si possono tenere come sono |
| `OUTSIDE_NEEDED` | la sessione | `project.outside_needed` | serve qualcosa di fuori: soldi, un conto, una credenziale |
| `TO_BEGIN` | la sessione che propone | `project.to_begin` | ciò che deve sapere per scrivere i due file |
| `PLAN_TOUCHED` | ELA | `project.plan_must_change` | i due file nel progetto non sono quelli del sì |
| `LOOK` | ELA | `project.look` | la tappa è passata, e ha una parte che si vede |
| `STUCK` | ELA | `project.stuck` | la stessa tappa non è arrivata in fondo in tre tentativi |
| `CHECK_FAILED` | ELA | `project.check_failed` | due «no» di fila, o il lavoro tocca ciò che qualcos'altro avvia |

**Una scelta ha un numero, e il numero basta** (decisione 115): è quello che si vede accanto, anche nelle domande di una sessione. Un numero che non c'è, o che potrebbe essere due cose, è rifiutato e **non consuma la risposta**.

**A chi risponde ELA dice che cosa ha capito.** La risposta della rotta, e il comando, portano una parola sola fra tre e la frase di ELA:

| Che cosa ha capito | Quando | Che cosa dice la frase |
|---|---|---|
| `yes` | la prima e sola scelta di una domanda di ELA | a che cosa era il sì: la tappa com'è, i file nominati, i due file da riscrivere |
| `choice` | una scelta di una domanda di una sessione | il suo numero, e che la sessione la sente |
| `words` | tutto il resto | che sono parole; dove ELA aspettava un sì, che **non** lo sono state, che la sessione ci lavora e ciò che cambia si ricontrolla intero, e come si dice sì la volta dopo |

**Il sì e la modifica sono due gesti** (decisione 126). Chi risponde può dire quale dei due è: `gesture`, `yes` o `words`. Un `yes` non porta parole, e una domanda che non ha un sì lo rifiuta. **Ciò che arriva come `words` non è mai un sì**, nemmeno «1», nemmeno la
frase del sì. Senza il gesto vale la tabella qui sopra. **La CLI, in un terminale, prima di mandare delle parole a una domanda che ha un sì chiede**: la risposta è una sola, e quelle parole fanno lavorare una sessione. Il sì lo manda come `yes`. Fuori da un terminale non chiede, e
ELA legge.

**Alla sessione che riprende dopo che l'utente ha guardato, le sue parole arrivano per ciò che sono**: ciò che la persona ha scritto guardando la tappa. Se lì non c'è niente da cambiare, la sessione lo dice con `done`, e non inventa una modifica.

**«va bene» sono parole.** Nessun elenco di parole che potrebbero voler dire sì: un sì indovinato manda avanti ciò che l'utente voleva cambiare, uno non capito costa una domanda.

**Tre tentativi**: il secondo riprende la stessa sessione, il terzo ne comincia una nuova, che non porta con sé la strada sbagliata. Non conta come tentativo ciò che non è colpa della tappa: la rete, la finestra del piano, la batteria, un «ferma».

**Accanto alla domanda di una tappa che si guarda ci sono le foto** (decisione 133). Le fa ELA, in una gamba di `project.check` senza nessuna sessione, dopo che il controllo è passato: **del commit che l'ha passato, in un clone nuovo**, mai della copia in cui la sessione può ancora scrivere. Il fatto nomina quel commit.

**Dove si guarda lo dice chi ha lavorato**, con `done`: al più otto posti. Ce ne sono due forme.

| Che cosa dice | Com'è aperto | Che cosa vede il browser |
|---|---|---|
| il percorso di un file, `index.html` | come un file, come lo apre chi si prende il lavoro. **Non serve un server** | la copia, in sola lettura; nessuna rete |
| un indirizzo che comincia per `/` | lo chiede al server del progetto, che ELA riavvia sul clone nuovo con la riga che la sessione ha dato a `start` | quella porta; nessuna copia |

`done` non è preso se un posto non c'è: un file che non è nel commit, un indirizzo quando in quel momento nessun server è su. Che cosa risponda quell'indirizzo ELA non lo chiede: se è una pagina d'errore, la foto è quella, e l'utente la vede.

**La riga che avvia il server la dà una sessione, e non è in nessun commit**: potrebbe far vedere una pagina che nel lavoro non c'è. Per questo la vedono in due. **Chi giudica**, fra le due righe del materiale, con l'ordine di dire no se fa vedere altro da ciò che i file sono. **E l'utente**, prima del sì: sta nella domanda, segnata
come non di ELA, e accanto alle foto. Il fatto delle foto la tiene, e solo se ELA l'ha avviata.

**Il browser è vuoto, nuovo a ogni foto, in un recinto suo** (ADR 0083 §1), con una cartella di ELA per profilo. Chromium lì gira senza il recinto suo, perché due non si annidano su macOS: lo tiene quello di ELA. Ogni posto ha due foto, larghe come un telefono e come uno schermo, **della prima schermata**. ELA apre il file
che ne esce senza seguire collegamenti, con un tetto, e lo prende solo se è un PNG di quella misura. La foto si chiama con la sua impronta, e resta nella cartella del progetto.

**Il server di prova** lo tiene un recinto suo, ed è il solo che ascolta: ELA sceglie la porta, fra cento, e prima che qualcuno ci vada chiede al sistema chi c'è — deve essere un processo di quel recinto, su `127.0.0.1` e da nessun'altra parte. **Il kernel non lo può
impedire**: misurato il 2026-12-26, una porta aperta su tutti gli indirizzi risponde anche all'indirizzo di rete del Mac. Per questo ELA guarda anche mentre il server è su, almeno ogni due secondi, e lo chiude. Guarda chi ascolta **e chi è già collegato**: una connessione presa resta anche quando nessuno ascolta più. **I datagrammi il recinto non li lascia entrare**: chi ascolta si chiede a TCP, e nessuno sguardo li vedrebbe. Due `start` insieme
sono uno dopo l'altro, o il primo resterebbe su senza che nessuno lo guardi.

**Una foto che non viene non è un sì e non è un no**: è scritta con la sua ragione, e la domanda si fa lo stesso. Se a rompersi è la gamba, ELA la rifà una volta, e poi chiede senza foto. **ELA non le guarda e non le fa guardare a nessuno**: né chi giudica né la suoneria le ricevono. Le giudica l'utente.

### 6. Chi lo fa andare avanti

**Una funzione sola decide che cosa viene dopo** (`next_move`): prende i fatti e le domande, e rende una mossa. Non ricorda niente fra due chiamate. **Nessuno aspetta una risposta**: dove non c'è niente da fare il giro finisce, e lo fa
ripartire l'utente, un avvio di ELA, o **una sola attesa**, che guarda l'orologio del muro almeno ogni minuto, così un Mac che ha dormito non fa tardi.

**Ogni gamba è un task**, figlio di quello in cui il progetto è nato, con un piano di uno step che scrive ELA. È la **quarta porta della regola 62**, e `ROOM` è il quarto autore di un piano. Tre capability, e il loro unico argomento è il progetto:

Capability aggiunte:

| Capability | Rischio | Scope | Argomenti scopati | `requires_authorization` | Argomenti obbligatori | Argomenti facoltativi |
|---|---|---|---|---|---|---|
| `project.plan` | LOW | — | — | no | — | `phrase: string`, `folder: string`, `project: string` |
| `project.work` | LOW | — | — | no | `project: string` | — |
| `project.check` | LOW | — | — | no | `project: string` | — |

`project.plan` ha due forme, e lo schema ne ammette una per volta: una frase, che fa nascere un progetto; o un progetto che c'è già.

**Un piano non può dire che cosa fare.** Nomina un progetto, e la stanza rilegge i fatti nel momento in cui la gamba comincia: se ciò che viene dopo non è una gamba di quella capability, è rifiutata e non comincia niente (`project.not_now`). Quindi
un piano che nessuno doveva scrivere — di un modello, di una sessione — non fa partire niente che l'utente non abbia già voluto.

**Sono `LOW` per tre cose vere insieme**; se una cade, non lo sono più:

| Condizione | Chi la tiene |
|---|---|
| c'è il sì dell'utente: al modello per proporre, ai due file per lavorare e controllare — letto nei fatti, mai nel piano | `next_move`; la regola 80 |
| tutto ciò che una sessione avvia sta in un recinto del kernel, provato prima | ADR 0083 §1 e §2 |
| non esce niente, se non verso il fornitore, e i nomi dei pacchetti verso i siti del sì | ADR 0083 §4 e §5 |

Tool aggiunti:

| Capability | Tool | Nome | Idempotente | Codici d'errore | Numeri nell'audit |
|---|---|---|---|---|---|
| `project.plan` | `ProjectTool` | `project-plan` | no | `arguments.invalid`, e i codici di un progetto (qui sotto, e ADR 0083 §7) | `asked`, `leg` |
| `project.work` | `ProjectTool` | `project-work` | no | gli stessi | `asked`, `leg` |
| `project.check` | `ProjectTool` | `project-check` | no | gli stessi | `asked`, `leg` |

**Il verifier ha due condizioni, e mai una terza**: `project.written`, ciò che il risultato dice è un fatto del progetto; `project.nothing_left`, il kernel non conosce nessun processo suo. **Non dice mai che il lavoro è buono**: quello è il
mestiere di `project.check`, e la sua risposta è un fatto.

Il punto del «ferma» (ADR 0054 §3, ADR 0080 §3): la gamba non è ancora cominciata; da lì in poi il «ferma» arriva alla sessione, e finisce tutto ciò che ha avviato. Nessuna delle tre va su un nodo.

| Capability | Qui | Su un nodo |
|---|---|---|
| `project.plan` | `the beginning of the leg` | `None` |
| `project.work` | `the beginning of the leg` | `None` |
| `project.check` | `the beginning of the leg` | `None` |

**Come finisce una gamba**: i codici di ADR 0083 §7, e questi nove.

| Codice | Che cosa vuol dire |
|---|---|
| `project.not_now` | ciò che viene dopo non è questa gamba: non è cominciato niente |
| `project.from_outside` | un indirizzo, o qualcosa che non è una cartella di questo Mac |
| `project.ela_itself` | la cartella è ELA, o una sua copia |
| `project.names_taken` | la cartella ha già dei file dove ELA scriverebbe i suoi |
| `project.folder_changed` | ciò che lì parla a Claude Code non è più quello mostrato |
| `project.work_refused` | un commit che git non prende, o che ELA non riesce a guardare intero: vale un «no» |
| `project.silent` | un'ora senza un segno |
| `project.battery_low` | la batteria è quasi finita, e niente la carica |
| `project.disk_full` | c'è troppo poco spazio per lavorare |

**Che cosa fa ELA di ognuno**:

| La fine | Che cosa succede dopo |
|---|---|
| la finestra finita | aspetta l'ora che il fornitore ha detto, e poi va avanti da sé |
| la rete, il fornitore sovraccarico | riprova dopo cinque minuti |
| il login scaduto | aspetta un login nuovo, e poi va avanti da sé |
| la batteria, il disco | mette via il lavoro, guarda ogni minuto, e va avanti da sé |
| il modello che non c'è più, la cartella cambiata | mostra di nuovo la pagina del modello |
| un recinto che non tiene, la copia, il conto, ciò che resta vivo | lo dice, e aspetta che l'utente dica di riprovare |
| il resto | è un tentativo della tappa (§5) |

**I due file si scrivono sopra il lavoro che c'è.** Se git non lo prende — una storia riscritta, un commit troppo grande — la sessione sente la ragione e lo ripara, poi ELA li scrive, e solo dopo c'è il controllo. Dove non resta niente da fare, dopo
due volte ELA lo dice e aspetta.

**Un «ferma» è un fatto prima di finire qualcosa**, anche quando ferma il task di una gamba: chiudere ELA subito dopo non lo perde. E ciò che comincia dopo aspetta che la fermata sia finita, perché i suoi recinti hanno gli stessi marchi.

**Il silenzio** (decisione 86): un'ora senza un segno finisce la sessione, ed è un tentativo a vuoto. Un segno è un messaggio, o la fine di un gesto; mentre un gesto va non si conta niente, perché ha una fine sua. Il sonno del Mac non conta.

**Un crash** lascia il primo fatto di una gamba senza l'ultimo: l'avvio dopo finisce ciò che è rimasto vivo, scrive quell'ultimo fatto, con le domande che quella sessione aveva già fatto, e riprende la stessa sessione. Una fine che non si riesce a scrivere è un tentativo come gli altri. **Una domanda di ELA è una domanda quando è anche un
fatto**: tagliata fra i due, non si mostra, e si rifà la stessa. **Ciò che non muore si vede col progetto**, con `project.not_closed`, ed ELA riprova
ogni minuto.

**Mentre una gamba va il Mac risulta occupato** (`BUSY`), e l'Orchestrator gli dà dieci punti in meno (ADR 0017): un lavoro che può andare su un altro nodo ci va più volentieri. Nessuno ha deciso un'eccezione, e questa riga la dichiara.

### 7. Che cosa l'utente vede e dice

**Una parola, e la frase di ELA**: `working`, `waits for you`, `waits`, `stopped`, `done`, `closed`. La leggono gli stessi fatti e la stessa funzione che decidono che cosa viene dopo, così ciò che si vede e ciò che ELA fa non possono dividersi: tranne in un posto solo, la domanda di GitHub, qui sotto. Le
parole di Claude Code o del progetto stanno in un campo a parte, e la CLI mette una barra davanti a ogni loro riga.

**Una superficie chiede un sì solo finché c'è una domanda a cui rispondere** (decisione 215). «Di' sì o no a ciò che andrebbe su GitHub» sta sulla console, sul telefono, in `ela project`, in `GET /projects` e nel resoconto se e solo se quella domanda è aperta: appena il sì è dato nessuna lo chiede più, nemmeno nei secondi fra il sì e la partenza,
dove il lavoro sta per andare avanti. Che cosa viene dopo non cambia (`next_move`); che cosa si dice si legge ogni volta dall'approvazione di quella domanda, e non si salva. **Se il Mac trattiene il lavoro con il sì già dato**, il progetto è `waits`: dice che il sì c'è, fino a che ora vale e che cosa lo trattiene, con le parole di ogni altra attesa.
**Se il sì è scaduto**, dice che è scaduto e che ELA lo richiede quando il Mac può andare avanti. L'ora in cui un sì finisce la calcola una funzione sola, `end_of_a_yes`, la stessa del grant (ADR 0090 §1). Una domanda a cui nessuno ha risposto in tempo non chiede più niente dall'istante in cui è scaduta.

**Quanto è costato** (decisione 128) lo dice `cost`, e una funzione sola lo conta, `cost_of`. Claude Code dichiara a ogni gamba il costo di **tutta** la sessione: si prende l'ultimo di ogni sessione e si sommano le sessioni. Una sessione ripresa due volte conta una volta. È ciò che costerebbe a
consumo, e nessuno lo addebita. **Le finestre del piano** (decisione 127) vengono dalla mappa che Claude Code manda per intero, ognuna col suo nome, la parte usata e l'ora in cui torna: il campo che l'SDK offre per una sola finestra nella prova vera era vuoto a ogni gamba.

**Alla fine di ogni sessione c'è un resoconto** (decisione 134): che cosa è fatto, che cosa manca, che cosa ha da scegliere l'utente, ciò che la sessione ha scelto da sola, che cosa ha detto il suo controllo, quanto ha lavorato, quanto il Mac ha dormito, le finestre e il consumo. **I fatti li scrive ELA, e la prosa è della
sessione**: sta in una cornice sua, che lo dice. **Non è un fatto e non si salva**: lo legge ogni volta `reports_of` dai fatti del progetto, e non può dire un'altra cosa. **I resoconti dividono tutta la storia**: ognuno va dall'inizio di una sessione che propone o lavora all'inizio di quella dopo, e ciò che ELA fa in mezzo — il
controllo, le foto — è di quella di cui parla. Così i loro consumi sommati fanno quello del progetto. Una sessione che riprende dopo una domanda è una sola; una ancora al lavoro non ne ha.

**Un progetto che non si legge non nasconde gli altri** (decisione 116) — i suoi fatti, o una sua domanda, li ha scritti una ELA più nuova. In `GET /projects` c'è, con la sua frase, `stopped` e il codice `project.unreadable`; in `GET /questions` sta in un
elenco a parte, perché di lui nessuno sa se chiede qualcosa. Accanto c'è che cosa non si legge: il nome del fatto che ELA non conosce, e mai ciò che c'è dentro. ELA non ne tocca niente. Chi chiede proprio quello riceve la stessa ragione.

**Regola di architettura 80**, `the-user-s-words-are-said-at-one-door`: il modello scelto, il sì, la modifica, «vai avanti», «chiudi», ciò che il telefono vede, ciò che vuole dalla suoneria e ciò che dice di un avviso si costruiscono in un modulo solo, `ela.api.projects`, dove l'utente raggiunge ELA. Dai primi cinque ELA riparte da
sola, il sesto decide che cosa esce dal Mac, e gli altri che cosa suona: né lei né una sessione possono dirli. ***Dal 2026-12-27*** anche il repository e il sì a tutto il lavoro (ADR 0085 §1, §9). «Fermo» non è fra loro, perché non fa partire niente.

| Metodo | Percorso | Che cosa fa |
|---|---|---|
| `POST` | `/projects` | un progetto da una frase, e da una cartella se c'è |
| `GET` | `/projects` | ogni progetto, e dove sta |
| `GET` | `/projects/{project}` | uno, intero |
| `GET` | `/projects/{project}/diff` | che cosa è cambiato, file per file: nella tappa di adesso, o in tutto fino all'ultimo lavoro che ha passato il controllo |
| `GET` | `/projects/{project}/model` | la pagina del primo sì |
| `POST` | `/projects/{project}/model` | il primo sì |
| `GET` | `/projects/{project}/plan` | la pagina del secondo sì |
| `POST` | `/projects/{project}/yes` | il secondo sì, con l'impronta della pagina |
| `POST` | `/projects/{project}/change` | che cosa cambiare |
| `POST` | `/projects/{project}/stop` | ferma |
| `POST` | `/projects/{project}/resume` | vai avanti |
| `POST` | `/projects/{project}/close` | chiudi, per sempre |
| `POST` | `/projects/{project}/phone` | se il telefono lo vede (§9) |
| `POST` | `/projects/{project}/wish` | che cosa vuole dalla suoneria, in una frase (§10) |
| `POST` | `/projects/{project}/unwish` | non lo vuole più (§10) |
| `POST` | `/projects/{project}/notice` | com'era un avviso: poteva aspettare, o doveva suonare; senza parola, si riprende ciò che aveva detto (§10) |
| `POST` | `/projects/{project}/forget` | cancella adesso i registri delle sessioni |

**Il lavoro si prende con un comando**, che `ela project show` scrive: l'ultimo commit che ha passato il controllo, in una cartella nuova, con un ramo e nessun collegamento al repository di ELA. Uno che non è passato non è offerto, e `ela project diff --whole` mostra proprio quello che si prende. Fuori da
ELA nessun recinto tiene quel codice, e la CLI lo dice accanto.

Sono del solo Core, come quelle delle domande: un nodo, un codice, una sessione e i cookie di telefono e console non le aprono. Le pagine le chiamano da dentro (§9).

`going` è la gamba che va adesso, in numeri — il mestiere, la tappa, e se è lì per le foto —, per chi la dice con altre parole. Ogni tappa porta le sue foto, `pictured`: dove, quanto larga e l'impronta, mai i byte; la CLI le nomina, e dice dove si vedono. `phone` è se il telefono lo vede, e `task` il task in cui è nato: le gambe sono i suoi figli.

| Comando | Rotta | Esce con |
|---|---|---|
| `ela project new` | `POST /projects` | `0` `1` `2` `3` |
| `ela project list` | `GET /projects` | `0` `1` `2` `3` |
| `ela project show` | `GET /projects/{project}` | `0` `1` `2` `3` |
| `ela project diff` | `GET /projects/{project}/diff` | `0` `1` `2` `3` |
| `ela project model` | `GET /projects/{project}/model` | `0` `1` `2` `3` |
| `ela project model` | `POST /projects/{project}/model` | `0` `1` `2` `3` |
| `ela project yes` | `GET /projects/{project}/plan` | `0` `1` `2` `3` |
| `ela project yes` | `POST /projects/{project}/yes` | `0` `1` `2` `3` |
| `ela project change` | `POST /projects/{project}/change` | `0` `1` `2` `3` |
| `ela project stop` | `POST /projects/{project}/stop` | `0` `1` `2` `3` |
| `ela project resume` | `POST /projects/{project}/resume` | `0` `1` `2` `3` |
| `ela project close` | `POST /projects/{project}/close` | `0` `1` `2` `3` |
| `ela project phone` | `POST /projects/{project}/phone` | `0` `1` `2` `3` |
| `ela project wish` | `POST /projects/{project}/wish` | `0` `1` `2` `3` |
| `ela project unwish` | `POST /projects/{project}/unwish` | `0` `1` `2` `3` |
| `ela project notice` | `POST /projects/{project}/notice` | `0` `1` `2` `3` |
| `ela project forget` | `POST /projects/{project}/forget` | `0` `1` `2` `3` |

Chi nomina un progetto può dirne i primi otto caratteri: l'id intero il comando lo cerca in `GET /projects`. **I due sì mostrano prima la loro pagina, intera**: in un terminale il comando chiede, fuori vuole `--confirm`, e senza non manda niente.

Codici aggiunti al filo:

| Codice | Membro | Quando |
|---|---|---|
| `project.refused` | `PROJECT_REFUSED` | ciò che si chiede a un progetto non si può fare, o non adesso: la ragione, con il suo codice, è la prima parola |

| Fallimento | Eccezione | HTTP |
|---|---|---|
| non si può, o non adesso — `code` `project.refused` | `ProjectRefusedError` | `409` |
| la domanda non aspetta più: il progetto è andato avanti senza di lei | `QuestionWaitsNoMoreError` | `409` |
| questa ELA non sa leggere ciò che gli è successo — `code` `project.refused`, e la prima parola è `project.unreadable` | `ProjectUnreadableError` | `409` |

**Dove va ciò che una sessione legge** (decisione 90) è scritto in un posto solo, `ela.executive.disclosure`, e sta in tutte e due le pagine: che cosa esce, con il diff che riceve chi giudica, l'indirizzo e-mail del conto e la cartella; **i due casi dell'interruttore del conto, quello
acceso per primo**, con quanto si conserva; ciò che vale in tutti e due; quattro collegamenti, l'interruttore per primo. Spento, i dati non servono ad addestrare i modelli nuovi, **e lì accanto c'è l'eccezione che l'interruttore non tocca**: ciò che è segnalato per la sicurezza (decisione 114). **ELA non dice mai com'è adesso**, perché non lo può vedere: dice che cosa l'utente ha visto e in che giorno, se glielo ha scritto in
`ELA_CLAUDE_TRAINING_SEEN` («on 2026-01-31»); senza, dice di andare a guardare.

**I registri di Claude Code** di un progetto chiuso si cancellano trenta giorni dopo, o subito se l'utente lo chiede: quelli della cartella che ha l'id del progetto nel nome, e nient'altro. La copia e i commit restano.

### 8. Che cosa il Mac deve avere

**La batteria.** Al dieci per cento o sotto, senza caricatore, ELA mette in un commit ciò che c'è, si ferma, e riparte da sé quando torna la corrente. **Il disco.** Lo stesso sotto un gigabyte: lì non comincia niente, e ciò che mette via il lavoro può usare metà di quel che resta. Si guarda prima di ogni gamba e ogni minuto mentre una va; **una lettura
fallita non ferma niente**. Il lavoro messo via sta su un nome accanto al ramo: la sessione ritrova la copia com'era. **Quel gesto dura al più un minuto**, e ELA non fa altro: la soglia è contata su di lui. A processori pieni il Mac ha usato lo 0,9 % al
minuto, e fra una lettura e la fine del gesto ne passano poco più di due: il doppio è il quattro per cento, e gli altri sei coprono il punto in cui macOS si spegne da sé, **che non è misurato**.

**Il Mac non si addormenta da solo mentre qualcosa di un progetto va** (`caffeinate`), a corrente e a batteria; col coperchio chiuso dorme, e si riprende al risveglio. Finisce con ELA, in qualunque modo ELA finisca. Dove non si può chiedere, il lavoro va avanti.

**Quanto può prendersi un comando** (decisione 99). La regola è venuta prima dei numeri: **ciò che resta all'utente dev'essere almeno il doppio di ciò che un comando può prendere fra uno sguardo e la sua fine**, alla velocità più alta misurata su
questo Mac dentro il recinto.

| Che cosa | Il limite | La velocità misurata |
|---|---|---|
| la memoria | tutti i programmi di ELA insieme, la metà di quella del Mac | 50,2 GB al secondo |
| i processi | la metà di quelli che all'utente restavano liberi quando è partito | 5.600 al secondo |
| il disco | un gigabyte resta sempre, e sopra di lui quel doppio; se sopra c'è meno di due volte tanto, il comando può prenderne metà | 12,1 GB al secondo |

Ne viene ogni quanto si guarda: mai più di un secondo, e su questo Mac **settanta millesimi**. Uno sguardo ne costa tre centesimi di uno. **La metà è una sola per tutti i comandi che vanno**, di qualunque progetto siano: quando insieme la passano, finisce quello che ne tiene di più. Chi passa è finito, lui solo: **la sessione sente perché e va avanti**. E **un comando è finito quando di lui non resta niente**: un programma che
lascia il suo gruppo finisce con lui. **Nessun limite è messo sull'utente del Mac.** Vale per ogni comando della sessione, per i test del controllo e per chi scarica.

### 9. Le pagine del progetto

**Il Command Center ha una settima vista**, i progetti (decisione 132). Per ognuno, prima di tutto il resto, **una parola** — *lavora*, *aspetta te*, *aspetta altro*, *ferma*, *finito*, *chiuso* — e che cosa sta facendo adesso. Poi l'obiettivo, le tappe con il loro controllo, la
domanda con le foto, il diff, ciò che le sessioni hanno scelto da sole, i resoconti — gli ultimi dieci, e dice quanti sono —, le finestre del piano e il costo dichiarato. La casa ha una tessera, che conta quelli che aspettano l'utente; e un progetto che lo aspetta è una domanda che aspetta anche per la sfera. Il disegno è di [M17.4](../milestones/M17.4.md).

**È la prima volta che una pagina mostra un contenuto prodotto da un lavoro**, e rivede apertamente ADR 0044 §5. Per questo ogni blocco di parole che non sono di ELA — la frase, l'obiettivo, una tappa, una domanda, ciò che dice chi giudica — sta in una cornice che dice di chi sono, riga per riga, con ogni carattere che inganna
reso visibile. Un diff e i due file stanno in un campo che si legge soltanto. **Una domanda dice chi la fa**, e quella di una sessione dice anche che lì ELA non chiede mai una password. **Sopra una domanda di ELA c'è una frase in italiano** (decisione 147): che cosa chiede e come si risponde, composta dalla causa, dalla tappa e dal fatto che ci sia un sì. Il testo di ELA resta sotto, detto in inglese com'è: è quello che mostrano anche l'API e la CLI. Su quella di una sessione non c'è: ELA non sa
che cosa vuole sapere. La tabella di `visible` non aveva i due separatori U+2028 e U+2029, che aprono una riga che nessuno vede aprirsi: ora li ha, per tutte
le superfici (ADR 0047 §12).

**Le foto stanno accanto alla domanda che le riguarda**, una volta sola nella pagina; quando l'utente ha risposto, restano sotto la loro tappa. Ognuna dice di quale posto è e quanto è larga, e la cornice dice di quale commit sono e che nessuno le ha giudicate. **La politica delle pagine cambia per una pagina sola**: quella
di un progetto che ha una foto aggiunge `img-src 'self'`, e nessun'altra può mostrare un'immagine. La rotta di una foto rende un PNG e dice al browser di non indovinare altro; la dà solo se **un fatto di quel progetto** la nomina, così l'impronta di una foto di un altro progetto, o il nome di un file qualunque, non aprono niente. **Una pagina
del progetto non è mai servita dalla porta di ELA**: ciò che si vede è un'immagine fatta da lei.

**Il sì e la modifica sono due gesti** (decisione 126, §5): un bottone che non manda parole, e un campo le cui parole non sono mai un sì. Le scelte di una sessione sono un bottone l'una. Dopo la risposta la pagina dice per che cosa ELA l'ha presa.

**Dal Mac tutto, da fuori ciò che si fa dal telefono**: si vede, si risponde, si ferma, e di un avviso si dice com'era. Cominciare, il modello, il sì ai due file, la modifica, ciò che si vuole dalla suoneria, «vai avanti», «chiudi» e ciò che il telefono vede si danno a una console che è sul Mac — tutti e due i capi del suo socket sono loopback (ADR 0044 §2) —, e la pagina lo dice. **Il telefono ha le sue pagine**, con le stesse parole e le stesse
cornici, e nessuna rotta per il resto: ciò che non si può fare da lì non è un rifiuto, è una cosa che non c'è.

**Un progetto si chiude al telefono, uno per uno, e da allora là non esiste** (decisione 132): né in un elenco, né in una domanda, né in una foto, né nel conto di ciò che aspetta, né nella sfera. Chiesto per id, riceve ciò che riceve un id di niente. **Anche il suo lavoro se ne va**: il progetto è pure un task, e
ogni gamba è un suo figlio; una casa che nascondesse il progetto e ne elencasse le gambe direbbe che c'è, e quando lavora. Perciò `TaskRepository.count` e `TaskRepository.finished` prendono i task da lasciare fuori, `apart`, con i loro figli, prima del taglio: una riga tolta dopo farebbe un elenco più corto di quello che
dice. Il test confronta le pagine, byte per byte, con quelle di prima che il progetto nascesse. **Finché l'utente non lo chiude, il telefono lo vede**; lo chiude e lo riapre dal Mac, e resta vero di un progetto finito. Uno che non si legge è chiuso: se l'utente l'avesse chiuso nessuno lo sa.

**Una console lontana dal Mac vede ciò che vede il telefono.** Non è un tetto nuovo: è `LOCAL_ONLY`, che il middleware dà a una console sul Mac e che nessuna identità può avere per arruolamento. Chi risponde e chi decide che cosa c'è sono la stessa funzione per tutte le pagine, `ela.api.project_reach`.

| Metodo | Percorso | Che cosa fa |
|---|---|---|
| `GET` | `/console/projects` | ogni progetto, con la sua parola, e il modulo di uno nuovo |
| `POST` | `/console/projects` | un progetto da una frase; solo dal Mac |
| `GET` | `/console/project` | uno, intero |
| `POST` | `/console/project/answer` | la risposta alla sua domanda: il sì, una scelta, o delle parole |
| `GET` | `/console/project/diff` | che cosa è cambiato, file per file |
| `GET` | `/console/project/picture` | una sua foto, per impronta |
| `GET` | `/console/project/model` | la pagina del primo sì; solo dal Mac |
| `POST` | `/console/project/model` | il primo sì; solo dal Mac |
| `GET` | `/console/project/plan` | la pagina del secondo sì; solo dal Mac |
| `POST` | `/console/project/yes` | il secondo sì; solo dal Mac |
| `POST` | `/console/project/change` | che cosa cambiare dell'obiettivo o della roadmap; solo dal Mac |
| `POST` | `/console/project/stop` | ferma |
| `POST` | `/console/project/resume` | vai avanti; solo dal Mac |
| `POST` | `/console/project/close` | chiudi, per sempre; solo dal Mac |
| `POST` | `/console/project/phone` | se il telefono lo vede; solo dal Mac |
| `POST` | `/console/project/wish` | che cosa si vuole dalla suoneria, o la pagina che chiede quale era; solo dal Mac |
| `POST` | `/console/project/unwish` | non si vuole più; solo dal Mac |
| `POST` | `/console/project/notice` | com'era un avviso |
| `GET` | `/companion/projects` | i progetti che il telefono vede, con la loro parola |
| `GET` | `/companion/project` | uno, intero |
| `POST` | `/companion/project/answer` | la risposta alla sua domanda: il sì, una scelta, o delle parole |
| `GET` | `/companion/project/diff` | che cosa è cambiato, file per file |
| `GET` | `/companion/project/picture` | una sua foto, per impronta |
| `POST` | `/companion/project/notice` | com'era un avviso |
| `POST` | `/companion/project/stop` | ferma |

| Fallimento | Eccezione | HTTP |
|---|---|---|
| ciò che si dà dal Mac, chiesto da una console che non è lì | `ProjectOutOfReachError` | `409` |

### 10. La suoneria

**Quando far suonare il telefono lo giudica ELA, non un orario** (T8, T9; decisioni 77, 85, 134). ELA suona per tre cose, e ognuna è un metodo della campanella **senza parametri**: «una tappa è finita», «un progetto ti aspetta», «un progetto è in attesa». Da ntfy non passa niente del progetto, nemmeno il nome: non c'è dove
metterlo. Le suona un modulo solo, `ela.executive.ringing`, e la regola 56 dice per ogni voce chi la può suonare. Le approvazioni suonano come prima (ADR 0043 §8), dall'executor; ***dal 2026-12-27*** quelle di un progetto no: la domanda di ciò che va su GitHub è un avviso di quel progetto (ADR 0085 §2).

**Che cosa si dice**: ogni tappa finita, e ciò che il progetto aspetta adesso. **Una fermata è un avviso solo**, quante che siano le sue domande, e **un'attesa è un avviso solo**, quante che siano le volte che ELA ci ha riprovato: l'avviso è del fatto che l'ha causato. Un login che scade di nuovo è un'altra attesa, perché ELA ci riprova solo dopo un login nuovo; e lo è un'altra finestra del piano, che torna a un'altra ora. La batteria e poi il disco sono un'attesa sola: il Mac che non può. **Con il sì già dato ciò che trattiene il lavoro è un'attesa come le altre** (decisione 215): un avviso solo, `MACHINE`, dall'ora del sì, con lo stesso giudizio e ciò che l'utente ha chiesto. Quando il sì scade non se ne dà un altro: a richiamarlo è la domanda che torna. Di ciò che l'utente ha appena fatto — la frase, un «ferma», una
chiusura — non si dice niente: lo sa. Mentre una gamba va non si dice che aspetta: chi ha chiesto lavora ancora.

**Chi giudica è una sessione breve sull'abbonamento**, `ProjectSession.ask`: senza strumenti, nel recinto della testa, in una cartella che non è di nessun progetto, col modello che l'utente ha scelto per quello. Ha due minuti. Sente **una scheda, e nient'altro**, e risponde in una riga, in una di tre forme: *suona adesso*, *suona alle …*, *nel
resoconto*, sempre con una frase di ragione. **Ciò che Claude Code ne scrive si cancella subito**: nessuno la riprende, e parla dell'utente.

**La scheda, `NoticeCard`, non ha un campo che possa tenere una frase**: numeri, momenti, e parole di elenchi chiusi; un test guarda i tipi. Il solo nome che viene da fuori è quello di una finestra del piano, e lo dà il fornitore. Dice che cosa è successo e da quando, se il lavoro è fermo, a che tappa è, quanti altri progetti vanno avanti, le finestre del piano, l'ora del Mac, quando l'utente si è fatto vivo e se usa ELA adesso, e gli avvisi di
prima, con ciò che ne ha detto. Quando si è fatto vivo ELA lo tiene in memoria e basta: dopo un riavvio dice che non lo sa.

**Ciò che non è un giudizio lo fa il codice, prima e dopo** (`ela.executive.notices`):

1. **Ciò che l'utente chiede vince sempre**, l'ultima cosa sopra le altre, e nessuno lo giudica; se arriva mentre qualcuno giudica, o mentre una sessione lavora, vince lo stesso. Un desiderio su una tappa che la roadmap di adesso non ha più non vale più. ELA legge poche frasi semplici, **intere o per niente** (`ela.executive.wishes`): «avvisami quando la terza tappa è finita», «avvisami quando mi aspetti», «stanotte no», «non suonare fino alle 7:30». Nessun
   modello le legge. Una notte senza ora comincia alle ventidue — subito, se è già notte — e finisce alle otto, e le ore sono scritte accanto. **Una frase che non si riduce a un avviso preciso non è scritta** (`project.wish_unclear`): ELA dice i modi in cui si chiede, e la pagina ne fa un bottone l'uno. Una tappa già finita, o che nella roadmap non c'è, si rifiuta. Ciò che è scritto si vede
   e si toglie dalla pagina del progetto.
2. **Una domanda non resta mai muta.** *Nel resoconto* non è una risposta ammessa: o suona, o ha un'ora, entro dodici ore, che sta scritta accanto alla domanda. A quell'ora si giudica di nuovo, una volta; alla seconda ora suona. Le ore chieste dall'utente non contano fra le due. **Una suonata che non è arrivata non è una suonata**: ELA la rifà dopo cinque minuti, poi dopo il doppio ogni volta, entro dodici ore, senza rigiudicarla, e l'ora sta scritta come le altre.
3. **Se nessuno giudica, ciò che aspetta l'utente suona e il resto sta nel resoconto**: il giudice non risponde, risponde fuori dalla forma, o si sa già che non può — i limiti, il login, la rete, la batteria, il disco, il fornitore o GitHub occupati —, e allora non lo si chiama. **Il login scaduto suona**: solo l'utente lo può rifare.
4. **Il lavoro si ferma dove si fermava** (T4): si giudica la suoneria e non la fermata. Il lavoro non aspetta mai la campanella, né chi la giudica: vanno per conto loro, e ciò che si rompe là non cambia ciò che viene dopo.
5. **Ciò che non ha suonato sta nel resoconto** della sessione in cui è successo — e non di quella in cui è stato scritto: una tappa si può dire quando la sessione dopo è già al lavoro —, con la ragione e l'ora. Di uno rimandato conta l'ultima parola. La pagina ha anche l'elenco di tutti gli avvisi, gli ultimi dieci.
6. **L'utente dice com'era**, con un tocco: «questa poteva aspettare», «questa me la dovevi dire». Di uno che ha suonato si può dire la prima, di uno che non ha suonato la seconda. Resta scritto con la scheda di quel momento; le ultime dieci, di tutti i progetti che il telefono vede, entrano nelle schede dopo. Nessuna regola nasce da sola, e ognuna si toglie.

**Un progetto chiuso al telefono non suona** (§9), e se non c'è una campanella non suona niente: in tutti e due i casi nessuno giudica, e il resoconto lo dice. Quando il telefono si riapre, o la campanella c'è, ciò che il progetto aspetta ancora si dice; le tappe di prima no. **Nella scheda di un altro progetto quello chiuso non c'è**, nemmeno nel conto: la frase di chi giudica si legge sul telefono. **Di due tappe finite prima che si dicesse la prima**, si dice l'ultima. **Una tappa che l'utente ha chiuso col suo sì** non suona: ce l'ha davanti. Ciò che ha chiesto vince anche qui.

**La campanella suona prima che il fatto sia scritto**: ELA che muore fra le due suona due volte, e non dice mai di aver suonato quando non l'ha fatto. Se il fatto non si può scrivere, ELA viva lo tiene e riprova a scrivere solo quello: non risuona e non fa rigiudicare. **Ciò che è passato mentre qualcuno giudicava** si scrive lo stesso, col suo costo. **Un'ELA che si chiude non chiede più a nessuno**, dal segnale e non da quando arriva ai progetti: ciò che resta si dice al prossimo avvio. Nell'audit `BELL_RUNG` porta il progetto, la voce, il fornitore e se è arrivato; il fatto porta codici. La frase di chi giudica sta solo nel progetto, ed è contenuto arrivato da fuori.

**Che cosa costa e che cosa esce**: una chiamata breve sull'abbonamento per avviso, contata nel consumo del progetto; e verso Anthropic quando l'utente si fa vivo, quando ELA l'ha chiamato, e che cosa ne ha detto. Sta scritto nella pagina dei due sì (§7), e non passa dalla chiave.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0043** §5 — alle pagine del telefono si aggiungono quelle dei progetti; la sua casa e la sua sfera dicono anche che un progetto aspetta; e di uno chiuso al telefono non dicono niente (§9).
- **ADR 0043** §8 — la campanella ha tre voci in più, senza parametri, e non è più l'executor solo a suonarla: per i progetti suona un altro modulo, dopo un giudizio. Il testo delle tre è una frase, e non una chiave del design system (§10).
- **ADR 0044** §5 — alle viste della console si aggiunge quella dei progetti, e per la prima volta una pagina mostra ciò che un lavoro ha prodotto: il diff, le foto, e le parole di chi l'ha fatto e di chi l'ha giudicato. La politica delle pagine resta una costante; una seconda, per la pagina che ha delle foto, aggiunge le immagini di ELA (§9).
- **ADR 0049** §6 — «quanti sono in tutto» è, per chi non è sul Mac, quanti ce ne sono per lui: il lavoro di un progetto chiuso al telefono non è nell'elenco e non è nel conto (§9).
- **ADR 0058** §5 e §6 — la regola 62 ha una quarta porta, la stanza dei progetti, e un piano ha un autore in più, `ROOM`: il piano di una gamba, che nomina il progetto e nient'altro (§6).

Con questo ADR le regole di architettura diventano **ottanta**: la 80 è sua. I port diventano **quaranta**, le rotte dell'API **centosedici**, i comandi della CLI **cinquantanove**, le capability **venticinque**; i
contratti di import-linter restano **sedici**, le identità del middleware **sei**.

### Ciò che questo ADR dichiara e non risolve

- **Che ELA giudichi bene quando suonare nessun test lo prova**: provato è ciò che il codice tiene intorno al giudizio (§10).
- **L'ora di un avviso rimandato non sveglia il Mac**: se dorme, ELA la guarda quando si risveglia, con un minuto di ritardo al più (§10).
- **Quando l'utente si è fatto vivo è ciò che ha fatto con ELA**, da una pagina o dalla riga di comando, e non se è davanti al Mac.
- **La carta di ntfy dice che suona ELA, e per quale delle tre voci**: chi legge quel canale sa che c'è un progetto, e non quale (§10).
- **Un comando che riserva tutto il disco in una chiamata sola** non si ferma in tempo: sei gigabyte in 62 millesimi, meno di uno sguardo. Lo sguardo dopo lo finisce, ma per quell'attimo il disco è pieno, e lo spazio torna quando il file si cancella.
- **Fra il limite della memoria e la fine del comando il Mac può rallentare**: la regola lascia all'utente la sua metà, e non promette che non se ne accorga.
- **Chi giudica può sbagliare.** Non ha scritto quel codice, ma può essere lo stesso modello; e le parole del progetto, anche fra le due righe, le legge. Ciò che tiene sono i test di tutte le tappe, i commit guardati prima, e l'occhio dell'utente dove c'è qualcosa da vedere.
- **Chi giudica non apre un file che non è testo**, e la ricerca lo salta: ELA glielo dice, e se il progetto ne esegue uno l'ordine è di dire no. **Ciò che un commit porta e quello dopo toglie** ELA lo guarda (§4), ma il diff che si legge è la differenza fra il primo e l'ultimo.
- **Una foto è della prima schermata**, ferma: ciò che sta più in basso, ciò che si muove e ciò che viene dopo un clic non c'è. Per il resto c'è il comando che prende il lavoro (§7).
- **Un server di prova può essere sentito dalla rete per un paio di secondi**, se il progetto lo apre su tutti gli indirizzi dopo che ELA ha guardato: è il tempo fra uno sguardo e l'altro, e vale anche per una connessione che si chiude prima dello sguardo dopo. Dietro ha solo la copia, e nessun login. È un limite accettato (decisione 146): quel server ha dentro solo il progetto, e sta nel suo recinto.
- **Le pagine non sono tutte in italiano**: ciò che ELA scrive per ogni superficie — il testo delle sue domande, dove va ciò che una sessione legge, le ragioni di un rifiuto — è in inglese, ed è di [M17.4](../milestones/M17.4.md), che ne ha l'elenco.
- **Una foto la fa il codice del progetto.** Può mostrare ciò che vuole, anche una pagina che somiglia a una di ELA: per questo sta in una cornice che dice che cos'è, e il sì è un bottone che sta fuori dalla foto.
- **Un browser dell'utente non distingue le porte di un indirizzo**: a chi apre da sé un server di prova, su `127.0.0.1`, il browser manda anche i cookie di quell'indirizzo. ELA non offre mai quell'indirizzo a nessuno, il browser delle foto è vuoto, e il server finisce con la gamba.
- **Un task che non è di un progetto può nominarne l'id**, e quello il telefono lo vede: non dice altro del progetto, e la gamba parte solo se era già la prossima.
- **Un progetto che non si legge non si può nemmeno chiudere** da questa ELA: aspetta quella che lo sa leggere (§7).
- **I test li scrive la sessione che è controllata.** Uno vuoto passa: chi giudica ha l'ordine di dirlo, e nessun programma lo prova.
- **La forma di una chiave si riconosce per quella di fornitori noti**: una password qualunque in un file non si vede.
- **`ela project stop` e il «ferma» del task sono la stessa fermata**, e tutti e due lasciano nella copia ciò che non è in un commit: il lavoro messo via è solo per la batteria e per il disco.
- **Il sì al diff intero c'è solo dove il lavoro esce**, cioè con un repository di GitHub (ADR 0085 §9). Senza, il lavoro resta nel repository di ELA finché l'utente non se lo prende con il suo comando (§7), ed è lui che lo decide.
- **Chiudere un progetto al telefono non richiama ciò che il telefono ha già visto**: una pagina aperta resta sullo schermo finché non si ricarica, e ciò che è stato letto è stato letto.
- **La copia, i commit e la frase restano** anche dopo la chiusura, e anche dopo aver cancellato i registri: le toglie l'utente, a mano.
- **Le finestre del piano sono quelle dell'ultima volta** che una sessione le ha sentite: ELA non le chiede.
- **Ciò che le pagine del fornitore dicono è di fine dicembre 2026.** Se cambiano, il testo di ELA resta indietro, e per questo le nomina e le collega.
