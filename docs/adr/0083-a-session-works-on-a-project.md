# 0083. Una sessione lavora su un progetto, dentro i recinti del kernel

- **Stato:** **Accettata** il **2026-12-29**, con lo stesso commit di ADR 0084 e ADR 0085, dopo la prova a mano della sezione 38 di `docs/GETTING_STARTED.md`: gli otto pezzi e i loro esiti sono in
  [M14.7](../milestones/M14.7.md), «Gli esiti». Era Proposta dal **2026-12-25**, con il codice del primo blocco di [M14.7](../milestones/M14.7.md) (le decisioni 1–84, e dopo la 121 e la 123), sul branch
  `m14.7-il-lavoro-su-un-progetto`. Ciò
  che è scritto qui è ciò che il codice del commit fa; ciò che manca è nominato in fondo, con il blocco che lo porta.
- **Data:** 2026-12-25
- **Riferimenti spec:** §19, §20, §24, §27, §30, §32, §33, §39, §57, §62, §63
- **Milestone:** [M14.7](../milestones/M14.7.md), [M14.3b](../milestones/M14.3b.md)

## Contesto

Una sessione di Claude Code guidata (ADR 0060) ha due strumenti, e ognuno passa dal Guardian. Una sessione che **lavora su un progetto** scrive
codice e lancia comandi che ELA non ha scelto: chiedere un sì a ognuno vorrebbe dire una persona davanti allo schermo, e leggere un comando per
sapere che cosa farà non si può. **Ciò che la tiene al suo posto è quindi il kernel**, non la lettura dei comandi: il sì è sul progetto, e il
recinto dice che cosa quel sì copre. E la sessione è sull'**abbonamento dell'utente**: ELA non paga niente, e niente di lei passa dalla chiave.

Le misure sono nella SPEC (M1–M12): ogni fatto scritto qui è stato visto su questo Mac. Ciò che ELA promette lo rifà un test; di quattro fatti che la guidano no, e sono solo misure: il
costo dichiarato dopo una ripresa, il «no» del kernel su un percorso che non c'è, i nomi che un comando indovina sopra la copia, e la storia con dentro un nome vietato.

## Decisione

### 1. Un recinto si scrive in un posto solo

**Una funzione, `profile()`, e nessun punto dove aggiungere una regola a mano**: chiuso di default, aperto per nome, i divieti dopo ogni permesso
— in Seatbelt vince l'ultima regola che corrisponde —, e il marchio come ultima riga, così un profilo tagliato a metà non ha il marchio e niente ci
parte. Un recinto per mestiere, perché uno solo non tiene: un comando della sessione poteva leggere il login della sessione (M9, M12).

| Recinto | Chi ci sta | Che cosa non ha |
|---|---|---|
| `head` | Claude Code, senza strumenti suoi | la copia, una shell, l'ascolto, il terminale; esce solo dal suo proxy |
| `login` | Claude Code mentre l'utente fa il login a mano | la copia, una shell; è il solo con il terminale, e può ascoltare su ogni porta |
| `hands` | ogni comando della sessione | il login, la rete, l'ascolto; raggiunge al più la porta del server di prova |
| `server` | il server di prova del progetto: le mani, e la sola porta su cui ascolta | il login, la rete; ogni altra porta |
| `judge` | chi legge il lavoro e lo giudica | ogni scrittura, la rete |
| `preview` | il browser delle foto | la rete, e la scrittura della copia. O legge la copia, o raggiunge la porta di prova: mai tutte e due |
| `archive` | il git di ELA | la rete, una shell; la copia, salvo mentre la fa |
| `fetch` | chi scarica i pacchetti | la copia; esce solo dal suo proxy |

**Regola di architettura 78**, `a-fence-is-written-in-one-place`: nessun altro modulo scrive il linguaggio di un recinto, nomina `sandbox-exec` — la sessione e il
login, che li avvia qualcun altro, ne prendono il nome da lì — o apre la strada dei certificati finti, che è dei test. ***Dal 2026-12-26*** `judge` è di chi legge senza scrivere (ADR 0084 §3), e `preview` e `server` sono delle foto (ADR 0084 §5). **Il server ha un recinto e un marchio suoi, e solo lui ascolta**: con il marchio delle mani un comando qualunque avrebbe potuto aprire la stessa porta a
tutta la rete senza che ELA lo cercasse, e un figlio del server sarebbe vissuto finché ne andava un altro.

**Nessun recinto scrive un elenco di chi può** (`file-write-acl`): uno che nega a tutti la cancellazione la nega anche a ELA, e ogni controllo dopo troverebbe il banco pieno. I programmi con cui si costruisce un progetto non ne hanno bisogno, e le copie riescono lo stesso (misurato con `cp -p`, `ditto`, `tar`, `git`, Python e Node).

### 2. Il marchio, e le domande al kernel

**Un profilo scritto non è un recinto che tiene.** ELA lo chiede al kernel (`sandbox_check`), e le domande sono due. **Di chi è questo processo**: se è in un recinto, e se è **il suo** — il
marchio, un nome che solo quel profilo può cercare. Si chiede di ogni programma, a ogni avvio. **Che cosa gli è permesso**: se ciò che deve essere chiuso è chiuso. Si chiede prima di ogni gamba: di Claude
Code sul suo stesso processo, prima che senta una parola; delle mani e del git di ELA su un programma dello stesso recinto che aspetta e non fa altro; di chi scarica prima di ogni scaricamento, e del git di
ELA anche prima di fare una copia, con le cartelle che gli si aprono. **Un comando della sessione nasce fermo**: è già nel recinto e aspetta una parola, che ELA dice solo dopo aver visto il marchio. Il git di
ELA e chi scarica non hanno una shell in cui aspettare: partono, e uno che il kernel non riconosce muore. **Un recinto che non tiene non
fa partire niente** (`project.fence_not_held`), e dove il kernel non ha recinti da dare nessun progetto lavora (`project.no_fence`): niente finge di esserlo, e `ela diagnostics` lo dice prima che qualcuno provi.

**Il marchio è l'id del progetto**, `ela.fence.<recinto>.<32 cifre>`: non è un segreto, e così ciò che un crash di ELA lascia vivo si ritrova dal
progetto, senza niente da ricordare. È anche come si finisce una sessione: un figlio può lasciare il suo gruppo, un recinto no. ELA uccide chi risponde al
marchio, appena lo trova, finché non risponde nessuno per venticinque giri di fila; dopo dieci secondi l'esito è «non chiuso», e mai «chiuso» (`project.not_closed`). Anche una catena
di programmi che rinascono finisce così. **Un «ferma» dura finché la gamba è finita**: ciò che stava per partire è finito anche lui. Lo sentono allo stesso modo la copia, mentre si fa, e il lavoro, mentre ne esce. E dopo aver tirato fuori il lavoro si chiude di nuovo.

**Dei posti di ELA si chiede uno per uno**, in ogni recinto, tranne di quello in cui proprio quel recinto scrive: la cartella del login è
chiusa a tutti e aperta a Claude Code, e pretendere che lo sia anche a lui voleva dire non far partire niente (***2026-12-26***, decisione 121).

Tre limiti della domanda, misurati: su un percorso che non c'è il kernel dice «no» a chiunque, quindi si chiede di percorsi che ci sono; una
stringa del profilo oltre circa mille caratteri non si legge, quindi un percorso ne ha al più cinquecento; e **sulla rete la domanda sa solo se è aperta
a tutti** — che un recinto con una strada raggiunga la sua porta e nessun'altra lo provano i test, che bussano a due.

### 3. Le cartelle, e il sostituto di `security`

`ELA_PROJECTS_DIR` tiene un progetto per cartella; `ELA_CLAUDE_CONFIG_DIR` è la configurazione di Claude Code delle sole sessioni di ELA. Tutte e due
**facoltative**: vuote, stanno accanto alla cartella delle catture, in `projects` e `claude`. Tutte e due sono percorsi assoluti, mai dentro un `.git` — Claude Code lì non
scrive niente —, e la seconda non è, non contiene e non sta dentro la `~/.claude` dell'utente. Con la cartella dei programmi (`tools`) entrano fra i posti di ELA
(`Settings.ela_s_own()`): nessun tool li legge né li scrive, e ogni recinto li ha chiusi, salvo ciò che apre per nome.

**Il sostituto**: prima di salvare il login Claude Code chiede a `security` se il portachiavi ne ha già uno, e un `security` che non può partire gli fa
perdere il login. I recinti di Claude Code trovano per primo un programma di ELA con quel nome, che risponde «non c'è» (44) e non fa altro; quello vero
resta chiuso. Sorgente, binario e impronta sono nel repository, un test lo smonta, e prima di ogni sessione ELA prova che risponde. Si installa una volta, in una cartella che porta la sua
impronta nel nome: **uno cambiato non si rimette a posto, ferma tutto** (`project.fence_not_held`), perché nessun recinto può scrivere lì e chi l'ha cambiato non è una sessione. **Regge su come è fatta una versione di
Claude Code**: la suite è rossa quando il lock ne nomina una con cui la prova non è stata rifatta (decisione 72).

### 4. La sola uscita: il proxy

Un processo suo, senza niente di ELA dentro: solo `CONNECT`, solo la porta 443, solo gli host con cui è partito, e **l'indirizzo a cui va è quello che ha
guardato** — uno che non è pubblico è rifiutato, così un nome che porta dentro questo Mac o la sua rete non porta da nessuna parte. Non apre il traffico: vede il nome
e quanti byte. Ogni attesa ha una fine, e finisce con ELA, in qualunque modo ELA finisca. Per una sessione gli host sono tre, quelli del fornitore.

### 5. Chi scarica non vede la copia, e non esegue niente

Le mani non hanno rete, così nessun programma del progetto può mandarlo fuori. I pacchetti li prende un recinto suo, che vede i nomi chiesti e la
cartella di ciò che ha già scaricato; le mani, che quella cartella la leggono soltanto, se li copiano e li installano senza rete. **E non esegue niente di ciò che porta**: a npm è detto di non lanciare gli script, a pip di prendere solo il già costruito.
Misurato con due indici finti: uno script che lascia un segno lo lascia nelle mani, e mai qui. **Che cosa resta**: i nomi sono parole della sessione, e un nome
può portarne fuori qualcuna. Quindi un nome è un nome, mai un indirizzo, un percorso, un file o un'opzione. ***Dal 2026-12-26*** **quali siti può usare un progetto è parte del
sì al progetto** (ADR 0084 §2): quelli dei gestori che il suo piano nomina, e nessun altro.

### 6. La copia, e come ne esce il lavoro

**ELA non lancia mai il suo git su una copia che la sessione ha toccato**: un repository porta programmi nella sua configurazione, e git li avvia. La copia la fa
una volta il git di ELA, dal niente, e una seconda volta è rifiutata; da lì la usano solo le mani. **Fatta vuol dire fatta fino in fondo**: lo dice un file di ELA, scritto per ultimo e fuori da ogni recinto. Ciò che resta di una copia
interrotta si butta e si rifà, e senza quel file nessuna gamba parte. Il lavoro esce come **un fascio che le mani scrivono sulla loro uscita** — oggetti e un nome, nessuna
configurazione, e nessuna di quelle che le mani si sono scritte in casa —, letto con un tetto, e il repository di ELA lo prende controllando gli oggetti, in un recinto che la copia non la vede.

**Una tappa controllata non si riscrive.** Il repository di ELA ha tre nomi: `base`, da dove il progetto è partito; `work`, l'ultimo lavoro uscito; e `checked`, l'ultimo commit che ha passato il suo controllo, che scrive
solo ELA e che non c'è finché nessuno è passato. Il lavoro nuovo deve discendere da `checked`, o da `base` se `checked` non c'è; se no non se ne prende niente (`project.work_rewritten`). Un `amend`, un `reset`, un ramo che
riparte da capo sotto una tappa passata finiscono così. Dentro la tappa in corso la sessione riscrive come vuole. **Se ELA non riesce a leggere quei nomi non prende niente**: non saperlo non è «nessuno è passato».

**Ventiquattro vettori di git**, ognuno fatto
scattare dentro il recinto delle mani, non hanno lasciato un segno fuori (`tests/infrastructure/machine/fences/test_git_vectors.py`). Il repository dell'utente è solo letto.

Nelle mani non si creano, con qualunque maiuscola, i nomi `.git`, `.claude`, `.mcp.json` e `HEAD`, né una cartella dentro il `.git` della copia: `git rebase`, che ne vuole una, nella copia non va. Il
rifiuto è spiegato alla sessione, che se no ci girerebbe intorno.

### 7. La sessione

**`ProjectSession`, la porta accanto a `AgentSession`, e nessuna delle sue strade**: niente prenotazione, niente gateway, niente chiave. Una gamba porta dieci campi — il
progetto, il testo, le istruzioni, il modello, la sessione da riprendere, e i cinque che ADR 0084 §3 aggiunge: il mestiere, i gestori di pacchetti, le tappe da tenere, il commit da controllare, le parti che si guardano —, e **chi entra di qui non può avere altro**: è la quarta parte della regola 65.

**Prima della prima parola ELA legge tre cose**: dal kernel, che il processo sia nel recinto; da Claude Code, che il conto sia un abbonamento, e che il modello
sia fra i suoi. **I piani ammessi sono due, `Claude Pro` e `Claude Max`**: una chiave si presenta come «Claude API», un piano di un'organizzazione può essere pagato a consumo, e un piano che Claude
Code non conosce si chiama «Claude subscription». ELA non prosegue mai con una chiave (`project.not_on_subscription`), e non sceglie un altro modello (`project.model_gone`). **Un piano fuori dai due la ferma lo stesso, detto con il nome che
ELA ha letto** (`project.plan_unknown`): «non è un abbonamento» sarebbe falso. **NON MISURATO: come Claude Code chiama Ultra.** Che ci sia lo dice il binario del lock («Pro, Max, and Ultra plans»); il nome che dà a un conto Ultra lì non si trova.
**E un sì all'abbonamento non è un sì al consumo**: un conto può avere acceso l'uso extra, e allora, finita la finestra, il fornitore va avanti a pagamento e Claude Code lavora senza
fermarsi. Lo scrive in un campo, ed ELA lì finisce la sessione (`project.limits_reached`), prima della chiamata dopo.

**Le parole di una gamba sono parole**: la domanda di una sessione le torna come primo messaggio della gamba dopo, e Claude Code in un messaggio apre per il modello il file nominato
dopo una «@» — il login, per primo, che sta nel suo recinto —, ed esegue ciò che comincia con «/». ELA gli dice di non farlo (`verbatim_prompts`), e un test col binario vero lo rifà. Ciò che
Claude Code scrive accanto ai messaggi non arriva a nessuno: può avere dentro parole della sessione.

**Gli strumenti sono di ELA, e Claude Code non ne ha di suoi**:

| Strumento | Dove | Che cosa fa |
|---|---|---|
| `read` | `hands` | legge un file della copia |
| `write` | `hands` | scrive un file intero |
| `edit` | `hands` | cambia un passaggio, che deve esserci una volta sola |
| `search` | `hands` | cerca un'espressione nei file |
| `run` | `hands` | una riga di shell, con una fine |
| `start` | `server` | avvia il server del progetto, sulla porta che ELA ha scelto, o lo riavvia (ADR 0084 §5) |
| `fetch` | `fetch` | chiede un pacchetto a chi scarica (§5) |
| `ask` | nessun processo | si ferma e chiede all'utente (§9) |

**Come finisce una gamba**: da sé, o con uno di questi codici, o di quelli che aggiunge ADR 0084 §6, e nessun altro. `project.work_rewritten` non è di una gamba: è della copia, quando il lavoro ne esce. `project.copy_not_made` è della copia, e di una gamba solo quando una copia fatta fino in fondo non c'è.

| Codice | Che cosa vuol dire |
|---|---|
| `project.no_fence` | questa macchina non ha un recinto, o non ha il Claude Code del lock |
| `project.fence_not_held` | il recinto non tiene, o una cartella non è quella di ELA: niente è partito |
| `project.copy_not_made` | la copia non si è fatta, o il lavoro non ne è uscito |
| `project.work_rewritten` | il lavoro non discende dall'ultima tappa controllata: non se ne prende niente |
| `project.not_on_subscription` | non è un abbonamento |
| `project.plan_unknown` | è un piano che ELA non conosce, detto con il suo nome |
| `project.model_gone` | il modello scelto non c'è più |
| `project.login_expired` | non c'è un login, o il fornitore non lo prende |
| `project.limits_reached` | la finestra del piano è finita; torna da sé, all'ora detta. Anche quando il fornitore andrebbe avanti a pagamento |
| `project.no_network` | la rete non c'è |
| `project.provider_busy` | il fornitore è sovraccarico |
| `project.record_gone` | il registro della sessione da riprendere non c'è più |
| `project.session_broke` | è finita senza dire che aveva finito |
| `project.stopped` | l'ha fermata ELA |
| `project.not_closed` | qualcosa di lei è ancora vivo |
| `project.question_not_kept` | ha chiesto, e la domanda non si è potuta scrivere |

Il costo che Claude Code dichiara è di **tutta** la sessione, resta scritto e non è addebitato a nessuno.

**Che cosa Claude Code dice al modello da sé**, visto dal modello finto con il binario vero: **l'indirizzo e-mail del conto**, e la cartella in cui parte — quella vuota di ELA,
con l'id del progetto nel percorso. Le due variabili documentate che sembravano toglierlo, provate, non lo tolgono. Lo tiene `test_what_claude_code_does_with_a_prompt_and_what_it_adds`: il giorno che cambia, si vede.

### 8. Il login

Lo fa l'utente, una volta, a mano, in un recinto suo: ciò che scrive va dal terminale a Claude Code. ELA legge ciò che Claude Code stampa, per capire com'è finita: non lo scrive da nessuna parte, e rende solo le
righe che parlano di un guasto, senza indirizzi né niente che possa essere un codice. Finisce in un file che ELA **non apre mai**: guarda se
c'è e quanto è grande. **Cinque esiti, e uno solo è un login**: salvato; non partito; non finito; finito e non salvato; finito senza un file. Quel recinto può ascoltare, e il kernel
non sa dire «solo da questo Mac»: finché dura, ELA guarda dove ascolta, e lo finisce se è altrove. Se in quel momento va un altro login, lo finisce: l'ultimo che chiede è chi è lì.

***Dal 2026-12-26*** il comando c'è, ed è locale: Claude Code gira nel terminale di chi lo lancia. Il login ha una cartella accanto a quelle dei progetti e un marchio suo: un avvio di ELA
chiude ciò che un crash ha lasciato dei progetti, e mai un login in corso. **Di un login, solo «salvato» esce con `0`.**

| Comando | Rotta | Uscite |
|---|---|---|
| `ela project login` | *(locale: Claude Code gira in questo terminale)* | `0` `1` `2` |
| `ela project logout` | *(locale: Claude Code gira nel recinto di una sessione)* | `0` `1` `2` |

**Uscirne** (decisione 123) è `claude auth logout`, nel recinto della testa e senza terminale. ELA lo rifiuta se una sessione va o se un login è in corso: lo chiede al kernel, non a un'altra ELA. **Che il login se ne sia andato da questo Mac lo dice il
file; che non valga più da nessuna parte lo può dire solo il fornitore**, ed ELA dice se l'ha detto. Misurato il 2026-12-26 col Claude Code del lock contro il fornitore finto: il file sparisce sempre e il codice è sempre `0`; che il fornitore abbia
confermato lo dicono solo le parole, e solo quando la sua risposta porta il proprio numero. **Dice «successfully» anche dove un login non c'era**: per questo ELA guarda prima.

| Com'è finita | Che cosa è vero | Esce con |
|---|---|---|
| `confirmed` | non è più su questo Mac, e Anthropic ha detto che non vale più | `0` |
| `not_confirmed` | non è più su questo Mac, e nessuno ha detto se vale ancora: ELA dà l'indirizzo dove finirlo | `0` |
| `no_login` | non ce n'era uno | `1` |
| `in_use` | una sessione va, o un login è in corso: non è stato toccato niente | `1` |
| `not_done` | il login è ancora lì, con la ragione | `1` |

### 9. La domanda, e la ripresa

**Nessuno aspetta una risposta.** Una sessione che chiede finisce la sua gamba, e il suo processo se ne va; resta una riga, **scritta prima che la sessione senta «è registrata»**. Se
non si può scrivere, la sessione sente che nessuno la leggerà, e la gamba finisce con `project.question_not_kept`. Così una domanda regge un riavvio di ELA, uno del Mac, e
qualunque numero di giorni, e **lasciata lì non diventa né un sì né un no**: non scade. Le cause sono due, e nessun'altra: il piano non si può tenere com'è, o serve qualcosa che sta
fuori dal recinto. Al più quattro per gamba, con un testo inerte e tagliato.

Tabella nuova, migrazione `0016`:

| Tabella | Colonne |
|---|---|
| `questions` | `seq`, `id`, `created_at`, `project_id`, `session_id`, `model`, `cause`, `text`, `choices`, `answer`, `answered_at`, `answered_by`, `heard_at` |

**Una risposta sola, per sempre**, con un `UPDATE` condizionato: di due insieme ne resta una. **Regola di architettura 79**, `question-answered-only-by-the-user`: la scrive un modulo solo, `ela.api.questions`,
dove l'utente raggiunge ELA — la gemella della 19. Le due rotte sono del solo Core: un nodo, un codice, una sessione e i cookie di telefono e console non le aprono.

| Metodo | Percorso | Che cosa fa |
|---|---|---|
| `GET` | `/questions` | le domande che aspettano, dalla più vecchia; e, a parte, i progetti di cui questa ELA non sa se chiedono qualcosa (ADR 0084 §7) |
| `POST` | `/questions/{question_id}/answer` | la risposta: il numero di una scelta, o parole dell'utente. Rende che cosa ELA ha capito (ADR 0084 §5) |

| Fallimento | Eccezione | HTTP |
|---|---|---|
| la domanda ha già la sua risposta — `code` `not_answerable` | `QuestionAlreadyAnsweredError` | `409` |

| Comando | Rotta | Esce con |
|---|---|---|
| `ela question list` | `GET /questions` | `0` `1` `2` `3` |
| `ela question answer` | `GET /questions` | `0` `1` `2` `3` |
| `ela question answer` | `POST /questions/{question_id}/answer` | `0` `1` `2` `3` |

**La risposta è scritta prima, il lavoro riprende dopo** (l'ordine di ADR 0015 §9). Quando ogni domanda di una sessione ha la sua risposta, **la stanza dei progetti** (`ela.executive.projects`)
fa partire una gamba nuova sulla stessa sessione, con lo stesso modello. Una gamba per volta per progetto. **Una risposta non si perde, e può essere detta due volte**: è «sentita» solo quando la gamba che la portava
è finita da sé, ed è sentita proprio quella; una tagliata — ELA che chiude, la finestra finita — la lascia alla gamba dopo. Una risposta data mentre una gamba è ancora in corso
la dice quella dopo, che parte da sé. **Un registro che non c'è più** fa ripartire una sessione nuova, una volta sola, con le domande e le
risposte dentro al testo.

**All'avvio** ELA finisce ciò che un crash ha lasciato vivo, tiene copie e registri, e dice le risposte non sentite. **Chiudendo** ferma le gambe insieme ai browser, e ne scrive la fine prima di
lasciare il database. **Nell'audit** `PROJECT_SESSION_ENDED`, `QUESTION_ASKED` e `QUESTION_ANSWERED` portano id, codici, secondi e il costo dichiarato: mai una parola di una domanda, di una risposta o della sessione.

Port introdotti:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `ProjectSession` | §19, §24, §27 | async | `open`, `work`, `take_out`, `mark_checked`, `stop`, `sweep` |
| `QuestionStore` | §30, §62 | async | `add`, `get`, `open`, `record_answer`, `mark_heard` |

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0024** §2 e §6 — i comandi locali sono cinque: `ela project login` e `ela project logout` non aprono un client, come `ela node window`, e possono finire con `1`; `3` resta di un client soltanto (§8).
- **ADR 0060** §12 — la regola 65 ha una quarta parte: la gamba di una sessione su un progetto porta dieci campi, e nessuno è un lasciapassare, una chiave
  o un gateway (§7).

Con questo ADR le regole di architettura diventano **settantanove**: la 78 e la 79 sono sue. I port diventano **trentotto**, le rotte dell'API **settantaquattro**, i
comandi della CLI **quarantaquattro**; i contratti di import-linter restano **sedici**, le capability **ventidue**, le identità del middleware **sei**. Il package dei recinti entra nel cancello della copertura, il
sedicesimo di `CRITICAL_PACKAGES`: cento per cento dei rami, anche dove non c'è un Mac.

### Ciò che questo ADR dichiara e non risolve

- ***Dal 2026-12-26*** (la metà A del secondo blocco, [ADR 0084](0084-a-project-from-a-sentence-to-its-last-stage.md)) **non sono più qui**, perché ci sono: una frase che fa partire un progetto, il sì, le tappe, il giudice; la
  ripresa di una gamba tagliata; quanto un comando può prendersi del Mac; il controllo di ogni commit prima che qualcuno lo usi; un'ora di silenzio; ciò che resta vivo, detto col progetto.
- ***Dal 2026-12-26*** (la metà B) **non sono più qui le pagine sulla console e sul telefono**, anche quella della domanda, **né le foto**: ci sono (ADR 0084 §5 e §9).
- **Un comando sa se certi nomi esistono sopra la copia**: per camminare un percorso un programma ne guarda le cartelle, e il «non c'è» è diverso dal «non puoi». Non ne legge niente.
- **Il recinto del login può ascoltare su ogni indirizzo del Mac**, per quanto dura; lo tiene ELA che guarda con `lsof`, non il kernel. Se `lsof` non risponde ELA non vede niente, e il login va avanti.
- **Un sostituto di `security` cambiato si toglie a mano**: ELA dice qual è il file, si ferma e non lo tocca.
- **Il muro sui nomi vale sul disco e non dentro un commit**: con i comandi bassi di git le mani scrivono una storia che porta un `.claude/settings.json` o un `HEAD`. ELA la prende e non la estrae: prima
  di chiunque la usi guarda ogni commit nuovo (ADR 0084 §4).
- **Una chiamata a pagamento può esserci stata** quando ELA ferma una sessione oltre la finestra: è quella che glielo dice.
- **Una domanda è scritta prima della sua riga di audit**: se l'audit in quel momento non scrive, la riga arriva alla fine della gamba, prima della sua. Se ELA cade in mezzo, la domanda c'è e la sua riga no. Se cade l'audit dopo una risposta, la risposta c'è e il lavoro riparte al prossimo avvio.
- **L'indirizzo e-mail del conto arriva al modello**, e la cartella con l'id del progetto (§7): lo fa Claude Code.
- **Tutto regge su Seatbelt**, che Apple dice deprecato e che i programmi del sistema usano, e su ciò che la versione del lock scrive: i test col binario vero lo rifanno a ogni giro sul Mac.
