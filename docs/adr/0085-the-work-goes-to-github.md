# 0085. Il lavoro di un progetto va su GitHub: una chiave, un branch, e un sì

- **Stato:** **Accettata** il **2026-12-29**, con lo stesso commit di ADR 0083 e ADR 0084, dopo la prova a mano della sezione 38 di `docs/GETTING_STARTED.md`: gli otto pezzi e i loro esiti sono in
  [M14.7](../milestones/M14.7.md), «Gli esiti». Era Proposta dal **2026-12-27**, con il codice del terzo blocco di [M14.7](../milestones/M14.7.md) (le decisioni 141–166, e dopo la 168, la 174, la 177, la 187, la 188 e la 215), sul branch
  `m14.7-il-lavoro-su-un-progetto`. Ciò
  che è scritto qui è ciò che il codice del commit fa; ciò che manca è nominato in fondo.
- **Data:** 2026-12-27
- **Riferimenti spec:** §24, §27, §29, §30, §33, §41, §57, §62
- **Milestone:** [M14.7](../milestones/M14.7.md)

## Contesto

ADR 0084 porta un progetto dalla frase all'ultima tappa, e il lavoro resta sul Mac: per averlo c'è un comando. L'utente lo vuole anche dove lavorano gli altri e dove girano i controlli del progetto. **È la prima volta che
qualcosa di un progetto esce verso un posto che altri leggono**, e ciò che esce non si riprende: anche un branch cancellato si raggiunge dal nome del suo commit.

Una sessione non ha una chiave e non ha una strada (ADR 0083 §4): lo fa ELA, dopo il suo controllo. Tre cose reggono il resto. **Dove va il lavoro lo dice l'utente** (§1). **A ogni cosa che esce si dice di sì sapendo che cosa
esce** (§4). **Fra ciò che GitHub sa fare e ciò che ELA gli può chiedere c'è un modulo solo, che non sa né fondere né forzare** (§3).

## Decisione

### 1. Quale repository

**Lo dice l'utente, ed è un fatto del progetto**, `REPOSITORY_NAMED`: `proprietario/nome`, mai un indirizzo, perché l'host è uno e lo scrive ELA. Si dice dal Mac, dalla porta della regola 80. `null` vuol dire «da nessuna parte».
**Da quel fatto in poi si ricomincia**: ciò che era stato chiesto o rifiutato prima non conta più, e una fermata per GitHub nemmeno. **Ciò che è là resta scritto, repository per repository**: la pull request, il suo titolo e il commit del sì di §9 valgono ancora
se l'utente torna a nominare quello; e un fatto che arriva dopo che ne ha nominato un altro conta per il repository che dice, mai per quello nuovo. Senza un repository tutto va come in ADR 0084.

**La pagina del repository si legge prima, e leggerla non scrive niente.** Se la cartella del progetto ha un `origin` su GitHub lo propone, e non lo decide; dell'indirizzo prende solo il nome, perché c'è chi ci scrive dentro una chiave. Poi dice:

- che cos'è là: privato o pubblico, il branch principale, e **fino a quando vale la chiave**, se GitHub lo dice;
- **i workflow che partirebbero** sul branch di ELA o alla sua pull request, e i segreti che nominano (§7). Prima che ci sia una copia non c'è dove leggerli, e lo dice;
- se là non c'è niente di questo lavoro, **il comando che ci mette il commit da cui il lavoro è partito**, sul branch principale, **e quanti commit dell'utente partono con lui**, dal primo all'ultimo. Lo lancia l'utente, col suo git e con la sua chiave: ELA non scrive su quel branch. Se
  uno di quei commit ha la forma di una chiave il comando non c'è, e al suo posto c'è la ragione.

**Tre repository sono rifiutati subito**: uno che contiene il primo commit di ELA, comunque si chiami (`project.ela_itself`, come una cartella); uno in cui la chiave non può scrivere, o archiviato; uno il cui branch principale è quello di ELA per
quel progetto. **E uno che non ha nessun commit in comune con il lavoro è rifiutato prima della domanda**, non dopo un sì: là una pull request non si apre. È un fatto trovato costruendo, e vale anche per un repository appena creato e vuoto.

| Metodo | Percorso | Che cosa fa |
|---|---|---|
| `GET` | `/projects/{project}/repository` | la pagina di un repository: quello chiesto, quello già detto, o quello proposto |
| `POST` | `/projects/{project}/repository` | dice quale, o nessuno |
| `POST` | `/projects/{project}/whole` | il sì a tutto il lavoro fino a un commit (§9) |
| `GET` | `/console/project/repository` | la stessa pagina; solo dal Mac |
| `POST` | `/console/project/repository` | dice quale, o nessuno; solo dal Mac |
| `POST` | `/console/project/whole` | il sì a tutto il lavoro, sotto il diff che lo mostra; solo dal Mac |

| Comando | Rotta | Esce con |
|---|---|---|
| `ela project repository` | `GET /projects/{project}/repository` | `0` `1` `2` `3` |
| `ela project repository` | `POST /projects/{project}/repository` | `0` `1` `2` `3` |
| `ela project whole` | `GET /projects/{project}/diff` | `0` `1` `2` `3` |
| `ela project whole` | `POST /projects/{project}/whole` | `0` `1` `2` `3` |

Tutti e due i comandi mostrano prima la pagina intera, e fuori da un terminale vogliono `--confirm`, come i due sì di ADR 0084 §7.

### 2. Tre capability, e tre posti in ognuna

Capability aggiunte:

| Capability | Rischio | Scope | Argomenti scopati | `requires_authorization` | Argomenti obbligatori | Argomenti facoltativi |
|---|---|---|---|---|---|---|
| `github.push` | HIGH | `projects`, `github.com`, `ela` | `project`, `repository`, `branch` | sì | `project: string`, `repository: string`, `branch: string` | — |
| `github.pull_request` | MEDIUM | `projects`, `github.com`, `ela` | `project`, `repository`, `branch` | sì | `project: string`, `repository: string`, `branch: string` | — |
| `github.checks` | LOW | `projects`, `github.com`, `ela` | `project`, `repository`, `branch` | no | `project: string`, `repository: string`, `branch: string` | — |

**`github.push` è `HIGH` perché ciò che esce non si riprende**, e con il primo push escono anche commit che l'utente non ha mai mandato. **Non c'è una quarta capability che fonde**, e lo dice un test sul catalogo.

**Tutti e tre i posti sono scopati** (decisione 154): una policy che nominasse solo il progetto e il branch varrebbe anche dopo un cambio di repository, e il lavoro andrebbe altrove. Il catalogo nasce prima dei progetti: per questo ogni valore
porta davanti il nome di ciò che è, `projects/<id>`, `github.com/<proprietario>/<nome>`, `ela/<id>`, e lo scope della capability sono le tre teste.

**Una policy di queste nomina esattamente un posto intero per argomento.** Con due progetti e due repository in un solo scope, il lavoro del primo potrebbe andare dove va il secondo; con una testa sola, dovunque. La nascita lo rifiuta. È la prima
volta che una policy ha più di un argomento scopato a valore singolo, e la «partirebbe» si chiede dei tre insieme.

| Capability | Limiti | Scoperti | Liberi | Rotta |
|---|---|---|---|---|
| `github.push` | — | — | — | — |
| `github.pull_request` | — | — | — | — |

**I tre valori li scrive ELA dai fatti, e un piano non decide niente.** Il tool li confronta con ciò che i fatti dicono, e se uno non è quello rifiuta, prima della domanda e di nuovo dopo il sì. **E vale solo uno step che ELA ha fatto per quel progetto**: uno scritto a mano o dal Planner, coi tre valori giusti, è rifiutato
prima della domanda, perché la sua sarebbe una seconda domanda, di nessun progetto, detta anche a un telefono a cui il progetto è chiuso. **Regola di architettura 82**, `what-a-step-says-of-github-is-only-compared`:
gli argomenti di uno step li legge una funzione sola, e ciò che nominano è un lato di un confronto, o passa intero alla stanza; mai un indirizzo, un ref, un'opzione o un programma.

| Capability | Tool | Nome | Idempotente | Codici d'errore | Numeri nell'audit |
|---|---|---|---|---|---|
| `github.push` | `GitHubTool` | `github-push` | no | `arguments.invalid`, e i codici di un progetto (§5) | `asked`, `leg` |
| `github.pull_request` | `GitHubTool` | `github-pull-request` | no | gli stessi | `asked`, `leg` |
| `github.checks` | `GitHubTool` | `github-checks` | no | gli stessi | `asked`, `leg` |

| Capability | Qui | Su un nodo |
|---|---|---|
| `github.push` | `the beginning of the leg` | `None` |
| `github.pull_request` | `the beginning of the leg` | `None` |
| `github.checks` | `the beginning of the leg` | `None` |

Sono **gambe come le altre** (ADR 0084 §6), senza nessuna sessione: un task figlio, un fatto all'inizio e uno alla fine, lo stesso verifier. Non vanno su un nodo: l'archivio e la chiave sono di questo Mac.

**Senza una policy il push chiede, e il progetto aspetta l'utente**: è una gamba che aspetta un sì, e nessuno aspetta con lei. Il fatto `SENDING_ASKED` nomina la domanda, e il task che la fa. **Un sì** lo percorre; se il Mac non può andare avanti, il lavoro aspetta con il sì in mano, e che cosa si dice intanto è di ADR 0084 §7. **Un no è un fatto**, `SENDING_REFUSED`: il progetto va avanti
senza GitHub, e ELA non richiede da sola; lo fa quando l'utente dice di nuovo il repository. **Una domanda a cui nessuno ha risposto in tempo** non è un no, e di notte non si richiede da sé: il progetto aspetta che l'utente dica «vai avanti». **Un «ferma» del suo task è un «ferma» del progetto.** E ciò che l'utente
cambia nel frattempo — la roadmap, il repository, una chiusura — toglie la domanda con la sua ragione: un sì detto a quella non varrebbe più niente. **Una risposta scritta che nessuno ha sentito**, perché ELA è morta in mezzo, la finisce la stanza dopo un minuto, con le parole che sono nell'archivio: non è un silenzio.

**Un no a rimettere «[in lavoro]» nel titolo (§9) è un no al push**, e la domanda lo dice: senza quella parola il lavoro nuovo uscirebbe sotto un sì che era a un altro. È una scelta di chi ha costruito, 2026-12-27.

**Quella domanda la racconta la suoneria dei progetti, e non quella delle approvazioni** (ADR 0084 §10): è un avviso come gli altri di quel progetto, uno per domanda, e valgono ciò che l'utente ha chiesto, il giudizio e la notte. **Una domanda che torna è un'altra domanda** (decisione 187): se un sì è scaduto prima di essere usato, lo stesso task richiede, con un'altra approvazione, e la suoneria lo dice di nuovo; la stessa, guardata dieci volte, resta un fatto e un avviso. Prima suonava l'executor per ogni approvazione, senza sapere di chi fosse. **Un progetto chiuso al telefono
non suona e là non si vede** (decisione 158): la domanda è sulla console.

**Al telefono, e da una console lontana, quella domanda si legge intera, com'è sul Mac** (decisione 168). Il task di un progetto è `LOCAL_ONLY`, come ogni task che ELA crea per sé, e di quelli da fuori si vedono l'id, lo stato, la capability, il rischio e le ore (ADR 0043 §6): questa è la sola eccezione, e vale per un progetto che chi
guarda vede già, diff compreso. **La riga fra chi legge e chi risponde è una sola: ciò che una policy può coprire si dice anche da lontano; ciò per cui una policy non basta (§4) si legge lì e si risponde solo dal Mac**, e la pagina dice perché. Non è un divieto della pagina: la rotta rifiuta anche chi la chiama a mano, dalla porta
dei sì che c'era. **Un sì dato da lontano a ciò che una policy poteva coprire non vale se nel frattempo non lo può più**: il perché fa parte di ciò a cui si è detto di sì (§4). Una domanda che non dice da che parte della riga sta resta sul Mac, e di un progetto chiuso al telefono non c'è niente: nemmeno, da una console lontana, le sue policy, che direbbero quando lavora.

**«Dove può andare», accanto a una domanda di ciò che andrebbe su GitHub, non c'è** (decisione 177): dice fin dove viaggia un task, e qui dove va il lavoro lo dice la domanda. Accanto a ogni altra c'è, anche se la fa lo stesso task in cui un progetto è nato. E una domanda, di qualunque task, dice anche il giorno in cui scade: ne dura ventiquattro, se non si configura altro, e mai più di sette giorni.

### 3. La chiave, e un modulo solo che parla con GitHub

**La chiave sta in un file che dichiara l'utente**, `ELA_GITHUB_TOKEN_FILE`, e ELA lo rilegge a ogni uso: non la tiene. **È una sola specie di chiave**, quella limitata ai repository che l'utente ha scelto; una di quelle vecchie, che aprono tutto ciò che può il
suo padrone, è rifiutata **dalla sua forma**, prima di chiedere a GitHub se è buona. Il file è `0600` esatto, dell'utente, e non è un collegamento; se no ELA dice perché non lo legge; e dove il sistema non sa dire di chi è un file, com'è Windows, non ne legge nessuno. Non può stare in una cartella dove lavorano le sessioni: la configurazione lo rifiuta all'avvio.

**La chiave non arriva a git.** La SPEC diceva che il gettone sarebbe arrivato al git dell'archivio per quel gesto solo; misurato, non serve (2026-12-27). **Il git di ELA fa il pacco e basta**, senza rete e senza chiave; il resto del protocollo — sapere dove sono i
nomi, mandare un pacco, leggere la risposta — è una domanda e una risposta HTTP, e le fa lo stesso modulo che parla con l'API. Così la chiave non è mai in un argomento, in un ambiente, in un indirizzo o nella configurazione di git: **sta in un'intestazione, fatta lì per quella richiesta**. La misura contro il server vero di git, su loopback, non l'ha trovata in nessun file.

**Regola di architettura 81**, `github-is-reached-by-one-adapter`: il campo della configurazione, e il nome della sua variabile, stanno solo nei moduli che la regola elenca; il file lo legge l'adattatore, e solo la composizione lo costruisce; l'host di GitHub e il suo indirizzo stanno solo dove la regola dice, un modulo per
ragione; e **ciò che là cambia qualcosa lo prende e lo chiama un modulo solo**, `ela.executive.sending`, che prima confronta con ciò a cui l'utente ha detto di sì.

Port introdotti:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `CodeHost` | §24, §29 | async | `repository`, `has`, `holds`, `heads`, `push`, `pull`, `open_pull`, `set_words`, `workflows`, `runs`, `failed` |

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `ProjectSession` | §19, §24, §27 | async | `origin`, `workflows`, `to_send`, `packed`, `wait` |
| `ProjectWork` | §24 | async | `sending`, `may_go` |

Che cosa l'adattatore non fa, e un test legge ogni richiesta che c'è: **non fonde, non chiude, non cancella, non forza, non segue un rimando** — porterebbe la chiave dove dice GitHub —, e niente dell'ambiente cambia dove va una richiesta. Gli host sono due, e li scrive lui.

**Il branch che scrive è uno dei suoi**, `ela/<id del progetto>`, e lo ricontrolla l'adattatore dopo il tool e dopo il Guardian. **Muove un nome solo, da un valore a un altro**: se là il nome non è più al primo, il server rifiuta. **Che il secondo discenda dal primo il server non lo
chiede**: «niente force» è una difesa di chi manda, e la tiene il git di ELA prima di fare il pacco.

**Ciò che GitHub risponde è contenuto arrivato da fuori.** Un errore dice che cosa vuol dire con le parole di ELA, e non ripete una frase sua; il nome di un branch o di un workflow sta fra virgolette, su una riga, coi caratteri che ingannano resi visibili; una risposta oltre venti milioni di byte non si legge. Una richiesta ha trenta secondi, tutta
intera e non fra un pezzo e l'altro, e una che porta un pacco dieci minuti. **Un «ferma» e la chiusura di ELA riprendono ciò che sta scrivendo là**, e non aspettano che finisca; una lettura si aspetta, trenta secondi al più.

**La chiave non sta nemmeno in ciò che ELA dice di sé.** Il valore sbagliato di quella riga della configurazione non si ripete all'avvio, perché c'è chi mette la chiave al posto del percorso; e il log degli accessi non scrive che cosa è stato chiesto dopo il punto interrogativo, su nessuna pagina.

### 4. Che cosa esce, e quando una policy non basta

**La stessa lettura si fa due volte**: per la domanda, e di nuovo dopo il sì. Se non dicono la stessa cosa non esce niente, `project.sending_changed`, e si richiede. Il sì è legato al repository, a se era privato, al branch, al commit, e ai commit dell'utente: quanti, il primo, l'ultimo e **l'impronta di tutta la lista**, perché un'altra lista della
stessa lunghezza e con gli stessi estremi non è quella. **È legato anche al perché una policy non bastava**, o al fatto che bastava: se uno di quei tre casi nasce fra la domanda e l'invio, si richiede. Fare il pacco di una storia lunga prende minuti: **chi legge il repository si richiede ancora un istante prima di scrivere là**, dopo il pacco e prima delle parole di una pull request.

La domanda dice in una frase: quanti commit escono, dove, se il repository è privato o pubblico; e **quanti sono dell'utente**, da prima che ELA cominciasse, con il primo e l'ultimo (decisione 155). Quelli passano lo stesso esame dei commit nuovi — il nome di ogni file, il suo contenuto, le parole del commit —,
e **se uno ha la forma di una chiave non esce niente**: ELA ne dice gli id, e mai la forma trovata. Un commit che ELA non riesce a guardare intero non esce. **Si guarda ogni commit che esce, anche quelli delle sessioni**, uno per uno: il controllo di ELA guarda il lavoro come finisce, e una sessione può aver messo una chiave e averla tolta dopo.

**Quanti sono si conta per eccesso.** ELA sa ciò che ha: se là c'è un branch con una testa che lei non conosce, com'è dopo ogni fusione fatta su GitHub, chiede a GitHub se il branch principale contiene l'ultimo commit che lei ha mandato, o quello da cui il lavoro è partito. Ciò che nemmeno così trova lo conta fra i mancanti, e lo dice con quelle
parole: «ELA là non lo trova». Dice più di ciò che esce, mai meno.

**Una policy non basta in tre casi**, e allora ELA chiede lo stesso e dice perché:

| Quando | Perché |
|---|---|
| il repository è pubblico | ciò che ci va lo legge chiunque (decisione 156) |
| là mancano ancora commit dell'utente | escono con questo push, e nessuno ne ha chiesto (decisione 155) |
| un commit di una sessione ha la forma di una chiave | il controllo di ELA ha guardato il lavoro come finisce, e con lui esce anche ciò che una sessione ha messo e poi tolto |

**Un commit dell'utente con la forma di una chiave ferma tutto, e uno di una sessione chiede.** La differenza è voluta (decisione 174): un commit suo l'utente lo può mettere là da sé, con il comando di §1, e uno di una sessione no; e una forma di chiave può essere un falso allarme, che senza una domanda fermerebbe il progetto
per sempre.

Lo dice **il tool**, in un campo nuovo di `Prospect`, `beyond`; e una capability che lo può dire lo dichiara nei suoi termini, `may_be_beyond`. Per quella l'executor chiede `prospect_covered` prima di spendere un uso, a qualunque livello, e se la risposta è `beyond` va a chiedere all'utente invece di fallire. **La
seconda difesa è nella gamba**: senza una domanda, rilegge, e se una policy non basta rifiuta. Verso un repository pubblico una policy non nasce nemmeno.

### 5. Che cosa succede in una tappa, e come può finire male

**L'ordine**: il controllo di ELA passa; il push; la pull request, se non ce n'è una aperta; i controlli di GitHub; le foto e la domanda, se la tappa si guarda; la tappa è chiusa. **Se il controllo di ELA dice no non esce niente.**

Fatti aggiunti:

| Fatto | Di chi | Che cosa dice |
|---|---|---|
| `REPOSITORY_NAMED` | dell'utente | dove va il lavoro, o da nessuna parte (§1) |
| `SENDING_ASKED` | di ELA | che cosa si è chiesto, la domanda, e il task che la fa: uno per domanda, anche quando lo stesso task richiede (§2) |
| `SENDING_REFUSED` | di ELA, dalla risposta dell'utente | a che cosa ha detto di no: al push, e il progetto va avanti senza GitHub; alla sola pull request, e il lavoro continua a uscire senza |
| `WORK_PUSHED` | di ELA | il commit che è là, se il repository era privato, quanti commit dell'utente sono usciti con lui, la pull request che era aperta, che cosa diceva il suo titolo e se era di ELA, fino a quando vale la chiave |
| `PULL_REQUEST_SET` | di ELA | il numero, se è nuova e al posto di quale, che cosa dice il titolo, se è di ELA, e se non è più aperta (§6) |
| `REMOTE_CHECKED` | di ELA | che cosa hanno detto i controlli di quel commit (§8) |
| `WHOLE_APPROVED` | dell'utente | il sì a tutto il lavoro fino a quel commit (§9) |

Codici aggiunti alle fini di una gamba (ADR 0084 §6):

| Codice | Che cosa vuol dire | Che cosa succede dopo |
|---|---|---|
| `project.github_key` | non c'è una chiave, ELA non usa quella che c'è, o GitHub non la prende | lo dice, e aspetta che l'utente dica di riprovare |
| `project.github_refused` | là il lavoro non può andare: la ragione è accanto | lo dice, e aspetta |
| `project.github_busy` | GitHub adesso non può | riprova dopo cinque minuti, come per la rete |
| `project.sending_changed` | ciò che uscirebbe, o dove, non è più quello del sì | chiede di nuovo |
| `project.not_answered` | nessuno ha risposto in tempo | aspetta che l'utente dica «vai avanti» |
| `project.branch_moved` | il branch di là non è dove ELA l'ha lasciato (§6) | lo chiede |

**Dove il tempo non ripara niente non ci sono tre tentativi**: una chiave che manca non torna da sola, e tre gambe di fila direbbero la stessa cosa.

**Il resoconto di una sessione dice che cosa è successo del suo lavoro là**: fino a che commit è uscito e con quanti dell'utente, quale pull request e al posto di quale, i controlli di **quel** commit, e un no dell'utente. È di quella sessione anche ciò che ELA fa dopo che ha finito. **Accanto a «passati» resta scritto che cosa là non ha detto niente**, sulle pagine, al telefono e nel terminale.

### 6. Il branch di là si è mosso, e la pull request chiusa

**ELA non prende, non fonde e non forza** (decisione 160). Se il branch non è dove l'ha lasciato, o ha un commit che non conosce, si ferma e chiede: lo scopre il push, e lo scopre la pull request quando le sue parole sono di un commit — quando la apre, e quando toglie «[in lavoro]» —. Se l'utente dice di riprovare, ELA rimanda anche un commit che
aveva già mandato, perché là può non esserci più. Se là c'è già il commit da mandare, non manda niente: è un push finito che nessuno aveva fatto in tempo a scrivere.

**Un lavoro che non prosegue da quello che è là** — una tappa mandata e poi tolta dalla roadmap — non è un branch che qualcuno ha mosso: è di ELA, e senza forzare non ci va. Rifiuta, `project.github_refused`, e dice che cosa si può fare. Quando ogni tappa è fatta, ciò che è là resta l'ultimo mandato, ed è a quello che si dice il sì di §9.

**Una pull request chiusa o fusa non si riapre.** Al push dopo se ne apre un'altra, e il fatto dice al posto di quale. Fino ad allora ELA scrive che non è più aperta, e non ne apre una per un lavoro che è già là.

**Una pull request di quel branch che ha aperto qualcun altro resta com'è**: ELA non ne cambia il titolo né le parole, non ci chiede il sì di §9, e dice che non è sua. È di ELA se il numero è di una che ha aperto lei, o se il titolo è uno dei suoi due: una gamba tagliata può averla aperta e non averlo scritto. Conta solo quella verso il branch principale.

**Due domande nuove, e in nessuna delle due c'è un sì**:

| Causa | Chi | Codice | Quando |
|---|---|---|---|
| `BRANCH_MOVED` | ELA | `project.branch_elsewhere` | il suo branch su GitHub non è dove l'ha lasciato |
| `CHECKS_SILENT` | ELA | `project.checks_silent` | i controlli di là non hanno detto né sì né no (§8) |

Ognuna ha due strade, e un bottone per ognuna: riprovare, o andare avanti senza GitHub; andare avanti senza quei controlli, o guardarli ancora. **Sono per ELA, e la sessione non le sente.** Qualunque altra cosa si scriva sono parole per la sessione, e nel posto delle parole una delle due strade è rifiutata: un modo di dire «senza» non si indovina. **Quando ogni tappa è fatta una sessione che legga non c'è**: allora le parole sono rifiutate, il loro posto sulla pagina non c'è, e ELA dice di chiedere un cambiamento.

**Le parole della pull request sono di ELA** (decisione 161): quante tappe sono finite, a che ora, se il lavoro va avanti o a quale commit c'è il sì, e che il merge lo fa una persona. Nessuna parola del progetto o di una sessione, nemmeno il nome: su GitHub una chiocciola chiama qualcuno, e «fixes» chiude una cosa di qualcun altro. **Il titolo comincia con «[in lavoro]»** finché non
c'è il sì di §9; la bozza di GitHub non c'è, sui repository privati del piano gratuito.

**Chi dice sì legge prima il titolo e il testo che escono, per intero** (222): nella domanda, per tutti e tre i gesti che li scrivono — quando ELA apre la pull request, quando toglie «[in lavoro]» e quando lo rimette —, e sulla pagina del sì di §9. Vengono dalla stessa funzione che li scrive, e sono fra ciò a cui il sì è legato: se cambiano, quel sì non vale. **Dell'ora la domanda dice che è quella in cui ELA scrive**, perché un minuto che passa non faccia cadere un sì. Una policy non ha una domanda: quelle parole si leggono poi su GitHub.

### 7. Quali workflow partono

La CI esegue su GitHub il codice della sessione, con ciò che il workflow le dà. Per questo si dice prima quali partono, e serve anche dopo: **«non è partito niente» si può dire solo sapendo che cosa doveva partire**.

ELA legge i file di `.github/workflows` del commit e dice, per il push e per la pull request, una di tre cose: parte, forse, non parte. **Per la pull request legge anche quelli del branch principale di là**, perché GitHub esegue quella fusa: un workflow che sta solo lì parte, e senza guardarlo ELA direbbe «non ci sono». Dove i due non dicono la stessa
cosa è «forse», e i segreti sono quelli di tutti e due. **«Forse» è tutto ciò che non sa**: dipende dai file che cambiano, è un filtro che non confronta, un file che non si legge, uno oltre i primi quaranta. Un file del progetto è letto come testo: nessuna etichetta di YAML costruisce un oggetto, e
un filtro con troppi jolly non si confronta. **PyYAML diventa per questo una dipendenza del prodotto**: era già nel lock.

**Le parole di un commit possono dire a GitHub di non far partire niente** — «[skip ci]» e le altre della sua documentazione — e quel commit lo scrive una sessione. Allora ciò che «forse» sarebbe partito è atteso come il resto, e che non sia comparso si dice.

**ELA non può cambiare un workflow, apposta**: la chiave non ha quel permesso, e GitHub rifiuta il push che ne porta uno nuovo. Un lavoro che tocca `.github` si ferma già prima (ADR 0084 §4). Quel file lo mette l'utente su GitHub, e il messaggio lo dice.

### 8. I controlli

**Contano solo i giri di quel commit, sul branch di ELA, partiti da un push o da una pull request**; di ogni workflow, l'ultimo di ciascuno dei due. Guarda una gamba sola, ogni venti secondi, senza una sessione.

| Che cosa dicono | Quando | Che cosa succede |
|---|---|---|
| `PASSED` | ogni workflow che parte ha un giro, ogni giro è finito, almeno uno è un sì, e gli altri sono un sì o non hanno detto niente | avanti |
| `FAILED` | almeno un giro non è passato | torna alla sessione, una volta, come gli altri «no» (ADR 0084 §4) |
| `ABSENT` | nessun workflow parte lì, o nessuno ha detto un sì o un no | «non ci sono», mai «passati»; avanti |
| `NOT_STARTED` | un workflow parte lì, e in **dieci minuti** non si è visto un suo giro | si chiede (§6) |
| `NOT_FINISHED` | dopo **un'ora** ce n'è ancora uno che va | si chiede, senza un secondo giro (decisione 62) |
| `UNDECIDED` | almeno uno è finito senza un sì e senza un no — annullato, o in attesa di qualcuno —, anche accanto a un sì | si chiede |

**Un sì solo, un no solo.** Le tre cose di mezzo non sono né l'uno né l'altro, e nessuna diventa «passato». **Che cosa non ha detto niente resta scritto accanto a un sì**: ciò che doveva partire e non si è visto, ciò che forse doveva, e di quello ELA dice che non lo sa, e ciò che è partito e ha saltato tutto.

**I dieci minuti sono una misura** (2026-12-27): in quarantotto push di questo repository un giro è comparso al più dopo trentuno secondi. La regola, prima del numero: dieci volte il più lungo, arrotondato in su ai cinque minuti. **L'ora si conta dal push**, o dall'apertura della
pull request se viene dopo, perché è quella che fa partire una parte dei controlli. Sta nei fatti: un riavvio, un «ferma» o un Mac che ha dormito non la rimettono da capo.

**Di un no la sessione riceve quali lavori non sono passati e a quale passo si sono fermati**, con i nomi del progetto, al più venti. **La coda del registro ELA non la prende**: GitHub la tiene su un host che cambia a ogni giro, e nessuno si può nominare prima (misurato: tre giri, tre host).

### 9. Il sì a tutto il lavoro, e il merge

**È un gesto del Mac, ed è a un commit** (decisione 163): il diff intero, dall'inizio **a quel commit e non all'ultimo che ha passato il controllo**, si legge tutto, e il sì sta sotto, con accanto che cosa hanno detto i controlli di là: alla fine un loro no non ferma più niente, e chi dice sì lo legge. Si può dire quando ogni tappa è chiusa e quel commit
è là. ELA toglie «[in lavoro]» dal titolo e **riscrive il testo**, che dice: «La persona che l'ha chiesto ha detto di sì a tutto il lavoro, fino al commit …». **Dice ciò che ELA sa**: che il sì c'è, e a quale commit. Che il diff sia stato letto tutto non lo sa, e di un file lungo o binario il diff non mostra tutto. La pagina del sì e la domanda mostrano quelle parole prima (§6). **Un lavoro nuovo dopo lo rimette, prima di uscire**: il sì era a quello di prima. **«Hai detto di sì» ELA lo dice solo del commit a cui era**, mai perché il titolo sembra finito.

**Il merge lo fa l'utente, su GitHub.** Nessuna capability lo sa fare, l'adattatore non ha una richiesta che lo faccia, e due test lo dicono. Ma **lo tiene solo ELA**: su un repository privato con il piano gratuito GitHub non protegge nessun branch, e il permesso di scrivere è lo stesso che serve per fondere.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0043** §6 — di un task `LOCAL_ONLY` il telefono vede l'id, lo stato, la capability, il rischio e le ore, tranne la domanda di ciò che andrebbe su GitHub per un progetto aperto lì: quella si legge intera, e si risponde se una policy la potrebbe coprire (§2). E §8 — la campanella delle approvazioni non suona per il task di un progetto: di ciò che aspetta parla la suoneria dei progetti, che sa se il telefono lo vede e che cosa l'utente ha chiesto (§2).
- **ADR 0062** §1 e §3 — i termini hanno una dichiarazione in più, `may_be_beyond`, falsa per ogni riga già scritta; e una policy di una capability con più argomenti scopati a valore singolo nomina un posto intero per ognuno (§2, §4).
- **ADR 0071** §3 e §7 — la «partirebbe» per luogo riceve, per queste capability, il repository e il branch; e lo sguardo prima della spesa si fa a ogni livello per chi dichiara `may_be_beyond`, e può mandare a chiedere invece di fallire (§4).

ADR 0084, allora ancora proposta, è stata aggiornata in posto; ADR 0083 non aveva niente da cambiare.

Con questo ADR le regole di architettura diventano **ottantadue**: la 81 e la 82 sono sue. I port diventano **quarantuno**, le rotte dell'API **centoventidue**, i comandi della CLI **sessantuno**, le capability **ventotto**; i
contratti di import-linter restano **sedici**, le identità del middleware **sei**. Nessuna migrazione: sono fatti nuovi di una tabella che c'è. **`ela.infrastructure.github` è il diciassettesimo di `CRITICAL_PACKAGES`**.

### Ciò che questo ADR dichiara e non risolve

- **Che GitHub vero risponda come quello finto nessun test lo prova.** Il finto è il server vero di git su questo Mac, con attorno le rotte dell'API scritte dalla documentazione. Lo dice la prova di Tommaso, `prova-github/prova.sh`.
- **Che la chiave sia limitata lo dice la sua forma.** Quanti repository apre e con quali permessi lo sa GitHub: se l'utente ne ha scelti troppi, ELA scrive comunque solo dove lui ha detto.
- **Se il push arriva e la risposta si perde**, ELA lo scopre alla gamba dopo, dal valore di là; e se nel frattempo l'utente dice di fermarsi, ciò che è uscito è uscito. Vale anche per un push che un «ferma» riprende a metà.
- **Un repository è il suo nome, e non il suo id**: se là qualcuno ne mette un altro con lo stesso nome, ELA lo prende per quello. Il lavoro ci va solo se ha un commit in comune.
- **Il file della chiave si guarda dai suoi permessi e dal suo padrone**: una lista di accesso in più, che macOS permette accanto ai permessi, ELA non la legge.
- **Il diff mostra al più duemila righe per file, e di un file binario solo il nome.** Lo dice accanto al file; il sì di §9 vale anche per ciò che non si è mostrato.
- **Dei workflow del branch principale ELA legge i primi quaranta**, e di un file solo fino a duecentomila byte: il resto è «forse».
- **Se ELA muore fra il sì e l'inizio della gamba**, quando torna usa quel sì, o lo richiede se intanto è scaduto. **Se muore quando la gamba è già partita** e non ha ancora scritto com'è finita, non la rifà: non sa se il gesto è arrivato. Il progetto aspetta un «vai avanti», e lì ELA guarda su GitHub che cosa c'è.
- **Dopo il sì a tutto il lavoro ci vuole un'altra approvazione** per scrivere il titolo, se nessuna policy la copre: è un gesto su GitHub come gli altri.
- **Il testo della pull request dice le tappe finite a quell'ora**, e a ogni tappa non si riscrive: costerebbe una domanda in più ogni volta. Lo scrivono gli stessi tre gesti che scrivono il titolo: quando la apre, quando toglie «[in lavoro]» e quando lo rimette.
- **Un controllo che non parte da un workflow di Actions** — di un'altra applicazione collegata al repository — ELA non lo vede: la chiave non ha come leggerlo.
- **Un workflow che un altro fa partire, a un'ora o a mano**, non è fra quelli che contano. Nemmeno uno che parte con `pull_request_target`, che gira sul codice del branch principale: di quello ELA dice che non lo sa, anche se è finito male.
- **Un file grande si guarda in un colpo solo**: misurato, fino a un decimo di secondo per milione di byte, e ne può avere cinquanta milioni. Fra un file e l'altro ELA fa il resto; durante uno così grande sta ferma qualche secondo.
- **Una domanda dice perché nessuna policy la copre, policy per policy, con i loro id brevi** (ADR 0062). Su un telefono, sotto la domanda di un progetto aperto, può esserci l'id di una policy che è di uno chiuso: dice che una policy c'è, e non di chi.
- **Un sì dal telefono che arriva mentre al Mac si chiude il progetto al telefono** vale, se era già là: chiudere non riprende ciò che è stato detto.
- **Un sì che scade prima di essere usato** si richiede, e la domanda dice perché torna, su tutte le superfici (decisione 188); l'ora si conta dal sì (M4.3b, ADR 0090). **Finché il Mac trattiene il lavoro ELA non lo richiede**: chiedere di notte un sì che non si potrebbe usare sarebbe un sì perso due volte. Lo dice (ADR 0084 §7), e richiede quando il Mac può.
- **Il branch porta l'id del progetto**, e chi legge quel repository lo vede. Un id non apre niente.
