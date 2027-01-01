# 0087. La memoria sta in file della persona: chi li scrive è uno solo, la sua mano vince, e ciò che dimentica non torna

- **Stato:** **Proposta** dal 2026-12-28, con il codice del blocco 1 di [M15.4](../milestones/M15.4.md). Si accetta con la prova a mano della milestone,
  la sezione 40 di `docs/GETTING_STARTED.md`, che nasce con l'ultimo blocco. **Entra in `main` Proposta** (la 163, 2027-01-01): il blocco 1 entra da
  solo, e i blocchi 2, 3 e 4 no.
  **Rivista da ADR 0088 (M15.4)** il 2027-01-02: §1, §2, §5 e §8 — il formato dello stato, la terza riga, l'ottavo argomento, ciò che un «dimentica» butta e la citazione degli altri ricordi, e chi guarda la memoria (ADR 0088 §7, §8, §9).
- **Data:** 2026-12-28
- **Riferimenti spec:** §9, §21, §22, §57
- **Milestone:** [M15.4](../milestones/M15.4.md)

## Contesto

ELA non ricorda niente della persona che la usa. Tommaso vuole che ricordi, e che ciò che ricorda si possa leggere, correggere e cancellare aprendo dei
file. Quindi su quei file scrivono in due, ELA e la persona, ognuno quando vuole e con programmi che non si conoscono: un editor lasciato aperto salva
la versione di ieri sopra quella di oggi. In 2000 corse «guardo e poi rinomino» ha perso circa 310 correzioni della persona; lo scambio dei due file
nessuna.

## Decisione

### 1. Una cartella, un'ELA

`~/.ela/memoria`, o `ELA_MEMORY_DIR`: `0700`, file `0600`, fra i posti di ELA (`ela_s_own`). L'id di questa ELA sta in `.stato.json` e nel database, in una
riga sola, che dice anche se la cartella è nata. **Nasce al primo gesto della persona e mai all'avvio.** Tabella nuova, migrazione `0018`:

| Tabella | Colonne |
|---|---|
| `memory_identity` | `seq`, `memory_id`, `folder_made` |

All'avvio, e a ogni uso, ELA confronta le due cose:

| Database | Cartella | ELA |
|---|---|---|
| nessun id | non c'è, o è vuota | non c'è ancora una memoria: la fa nascere «Apri la cartella» |
| id, cartella non ancora nata | qualunque cosa a metà | la nascita si finisce al gesto dopo |
| id | non c'è | **non si ricrea vuota**: ELA lo dice. Rimetterla al suo posto basta; ricominciare è un gesto suo, con un id nuovo. Lì non si dimentica niente: di ciò che ELA ha ancora nel processo si può solo dire che era uno sbaglio, e la cartella torna |
| id | con lo stesso id | è la memoria |
| id diverso, o nessun id | con un id, o con qualcosa dentro | non si apre, e non ci si scrive |
| id | senza uno stato che si legga | non si apre: senza, nessuno sa che cosa era dimenticato |

**Una memoria che non si apre non ferma ELA**: la vista dice perché, e il resto lavora. Così anche per un disco che non risponde, dove il gesto dopo
riprova, e **per un errore di ELA stessa** mentre apre la memoria: la vista dice che è suo, e non del disco, con il tipo dell'errore e mai con il suo
messaggio, che può portare una parola della persona.

### 2. La forma, e ciò che ELA non capisce

La forma è quella di M15.4 §1. Un file è una fila di parti, e il testo intero è le parti in fila: **ciò che ELA non capisce resta com'è, byte per byte**, si
mostra con la ragione, e non si usa. Una riga da sola, con o senza «- », è un ricordo detto dalla persona; due righe attaccate senza trattino no,
perché non si sa se sono una o due. Una riga che finisce con «:» è il titolo di ciò che ha sotto, o che aveva. Di soli trattini non è una
frase: è un punto ancora da scrivere, o una riga tirata attraverso la pagina.

**Una frase sta su una riga.** In un editor può scappare un a capo, ed è successo nella prima prova con TextEdit. Se il blocco finisce ancora con le due
righe che ELA gli aveva messo, la seconda intera e quella con l'id, ELA prova a rimettere insieme la frase, con uno spazio e senza, fino a tre a capo:
**vale solo se è una che quel ricordo aveva già**, l'ultima o una di prima, e lo dice la sua impronta. Da lì è come se fosse scritta su una riga sola, e il
file non cambia finché niente altro chiede di riscrivere quel blocco. In ogni altro caso ciò che sta in mezzo può essere una nota, o una correzione ancora
da finire: ELA non indovina, il blocco resta com'è con la sua citazione, si mostra, e il ricordo non è in uso finché la frase non torna su una riga.

**La ragione dice anche come si rimedia. E dove, in ciò che ELA non capisce o ferma, c'è l'id di un ricordo che conosce e che non sta altrove, dice che quel
ricordo intanto non è in uso**: è nel file, quindi non manca, e se no non lo direbbe nessuno. Dove l'id è di un ricordo dimenticato la ragione è un'altra,
al posto del rimedio, che lo farebbe tornare: lì c'è ancora, ELA non lo toglie da sé, e lo toglie la persona. **Una frase spezzata con una riga vuota in
mezzo** è due pezzi: quello sopra è un ricordo suo, e quello sotto, che ha le righe di ELA, ELA non lo capisce. Lì la ragione dice di riscriverla intera
subito sopra quelle righe, e di togliere il pezzo rimasto più su: così il ricordo torna, con il suo id.

### 3. La mano della persona

I conti li fa una funzione sola e pura, `ela.memory.hand.settle`: riceve ciò che c'era, ciò che c'è e l'ora, e dice che cosa scrivere. Il confronto è a
tre — il file, la versione nella sua prima riga, l'ultima che ELA conosce — perché due non bastano: un ricordo che manca da un salvataggio è tolto se
l'editor lo aveva davanti, ed è nato dopo se non lo aveva. Lo dice la versione da cui quel ricordo è nel file. **La versione sale a ogni scrittura di ELA,
anche quando rimette a posto un salvataggio vecchio.**

- **Ciò che un blocco diceva prima si riconosce senza tenerlo**, la frase e le righe sotto: impronte con una chiave propria di ogni ricordo. In un
  salvataggio da un editor vecchio non è una correzione; una riga nuova sotto la frase di prima invece lo è, e va sotto quella di adesso. Dimenticare toglie
  la chiave dal disco (§5).
- **Una riga che può essere tagliata non è una correzione.** Un editor può essere a metà di un salvataggio, e può non finirlo mai. L'ultima riga di un
  blocco ELA la lascia stare, e tiene quella che ha, se sono vere tutte: il blocco è di un ricordo che riconosce dalla frase; il file finisce lì, senza un a
  capo; il blocco non ha ancora il suo id; è l'inizio, e non il tutto, della riga che quel ricordo ha adesso. Se non è quell'inizio, la riga è della
  persona e vale com'è scritta, anche in un salvataggio vecchio. Lì una seconda riga può essere l'inizio di una di prima, di cui ELA ha solo l'impronta: a
  una che si capisce può mancare solo « · delicato» in fondo, e l'impronta dice se era così. Dove ELA non ha le parole del ricordo questo non si può dire:
  la riga vale, e il ricordo è delicato.
- **Un file a cui manca la prima riga non dice quanto è vecchio**: vale come vecchio per ciò che ridice, e ciò che gli manca ELA lo chiede.
- **Un blocco tolto è un «dimentica» dopo dieci minuti**, contati da quando ELA se ne accorge, e scritti: un riavvio non li ricomincia. Più di tre insieme,
  o metà di un file, o un file intero, possono essere un errore: ELA non li usa e chiede. Sono due scelte, non due misure. **La metà conta da due blocchi
  in su**: uno solo è un gesto anche dove era l'unico, perché all'inizio ogni argomento è piccolo, e la domanda arriverebbe quasi sempre.
- **Un blocco che sta in due file si usa una volta e si mostra**: quale dei due vada via lo dice la persona, perché chi incolla e poi taglia passa di lì. ELA
  toglie da sola solo quello che un editor riporta nel file da cui il blocco era uscito, se l'aveva aperto prima: di ogni spostamento tiene la versione. Se
  sotto la frase c'è qualcosa che ELA non ha mai letto, l'ha scritto la persona: anche quello si mostra.
- **Una frase di prima in un file che nessuno ha toccato non è una correzione**, nemmeno se quella giusta per un momento non si legge.
- **Un gesto di ELA non fa nascere un ricordo**: a un titolo rimasto senza il suo elenco resta un trattino, perché da solo sarebbe una frase.
- **Prima l'id si cerca in ogni file della cartella**, anche in quelli che ELA non legge. Se uno non si può aprire affatto, ELA chiede.
- **Un gesto vale per ciò che la persona aveva davanti**: una correzione si scrive solo sopra la frase che correggeva, anche se ne arriva un'altra mentre
  ELA scrive.
- **Ciò che è letto resta letto**, anche se la persona ne cambia la frase o ne toglie le righe sotto; lo fa suo scrivendo «detto da te».

### 4. Lo scambio

Una porta sola scrive i file, `MemoryFiles`, e un oggetto solo la chiama, `Book`, sotto un lock. Un file si scrive con lo scambio dei due nomi in un colpo:
`renamex_np` con `RENAME_SWAP` su macOS, `renameat2` con `RENAME_EXCHANGE` su Linux. Ciò che è uscito si confronta con ciò che ELA aveva letto: **se è altro,
quello stesso file torna al suo posto e il giro ricomincia da capo**. Resta un secondo, si riguarda e si cancella: chi lo aveva aperto ci scrive ancora.

**Il nome di un file uscito dice di che cosa è la copia**: ciò che ELA aveva letto lì, ciò che ci ha scritto, e la versione che aveva la sua prima riga.
Dove ciò che ci ha scritto era un salvataggio tardivo la versione non c'è, perché quello poteva portare ciò che il file non aveva. ELA li guarda all'avvio,
quando una cartella torna al suo posto, e quando ne ricompare uno che aveva già tolto: un editor che segue il suo file salva lì, e la persona non lo vede.
**TextEdit non lo fa**: misurato il 2026-12-29, salva sempre in `gusti.md`. Il caso è provato con un editor finto; VS Code non è provato. Dopo una caduta un
file uscito con uno di quei due contenuti non ha altro da dire, e va via; uno che ricompare mentre ELA è accesa l'ha salvato qualcuno adesso, qualunque cosa
dica. Tutto il resto è un salvataggio che nessuno ha guardato: **ELA lo legge come quello di un editor vecchio, lo unisce a ciò che c'è, e scrive i due già
uniti con uno scambio solo**, così una caduta trova l'uno o l'altro.

**Unirli può togliere ciò che ELA non capisce, o ferma**: se è nel file di adesso e il salvataggio non lo ha, quale dei due vale ELA lo sa solo in un caso.
**Se era già nel file uscito quando è uscito, vince il salvataggio**: è lo stesso file che si finisce di scrivere, perché un editor che salva sul posto può
farlo in due tempi, o è la persona che lì lo ha tolto. ELA lo tiene a mente nel processo, per impronta, anche dopo aver tolto il file uscito; dopo una
caduta lo ricava dal file di adesso, se è ancora come l'aveva scritto lei e il nome di quello uscito ne porta la versione. **Se invece è arrivato da
un'altra parte, i due non diventano uno**, e il salvataggio si mette da parte, come qui sotto. Così anche se il salvataggio è di una finestra più vecchia di
ciò che era uscito, che non l'aveva mai avuto davanti — lo dice la versione della sua prima riga —, e dove ELA non lo sa.

Se dopo una caduta si trova che lì si è scritto dopo, vince ciò che è stato scritto dopo. Ciò che non trova posto, o che ELA non sa leggere, **non si
cancella**: prende un nome che la persona vede, `gusti.md.non-letto`, e la vista lo dice. **Finché è accesa lo decide solo di un file che ha visto uguale
per due sguardi di fila**, a un secondo l'uno dall'altro: mentre qualcuno ci scrive può essere vuoto, o senza ancora la prima riga, o finire a metà di una
lettera. **Di chi è la cartella si guarda prima di toccare qualcosa.**

**Dove lo scambio non c'è — un altro sistema, un disco che non lo sa fare — ELA non scrive nei file, e lo dice.** Nessun ripiego: quello conosciuto perde
le correzioni. Lì niente è dimenticato, nemmeno dopo i dieci minuti, e di una correzione fatta a mano ELA usa la frase nuova anche se non l'ha scritta. La vista,
la pagina di un argomento o di un ricordo e ogni gesto fanno riprovare: il disco poteva essere pieno.

Port introdotti:

| Port | Spec | Modo | Membri |
|---|---|---|---|
| `MemoryFiles` | §21 | sync | `look`, `read`, `can_exchange`, `make`, `put`, `exchange`, `swap`, `rename`, `remove` |
| `MemoryIdentity` | §21, §57 | async | `get`, `begin`, `made` |

`MemoryFiles` è sincrono: un giro è una fila di letture e scritture che non si divide, e lo fa un filo solo, a parte, che chi smette di aspettare non
interrompe a metà. **Regola di architettura 87**, `one-hand-writes-the-memory`: nel package scrive solo `book.py`, e la stanza e l'adattatore si fanno in
un posto solo.

**Lo stato si scrive per ultimo**, e finché non è scritto niente è deciso: una caduta a metà, una correzione arrivata in mezzo e un primo giro sono lo
stesso caso, e il giro si rifà.

### 5. «Dimentica»

È l'eccezione all'ordine di sopra: l'id dimenticato si scrive **per primo**, e a ogni giro ELA toglie ogni blocco che ne porta uno. Non c'è un elenco di
lavori a metà: una caduta in qualunque passo lascia un blocco con un id dimenticato, e il giro dopo lo toglie. Vanno via anche la chiave, le impronte, il
posto nell'indice, il file uscito. **I dimenticati non si potano mai**, e un id nuovo si confronta anche con loro. Restano fuori dalla portata le copie
fatte a mano e ciò che è già uscito: la vista lo scrive.

**Una frase nuova scritta sul blocco di un ricordo dimenticato è della persona**, e resta: capita a chi ha ancora davanti il file di prima. È una riga nuova,
con un id nuovo, detta oggi, e **senza le righe che aveva sotto**, che portano la citazione e le parole del ricordo di prima. Per riconoscerla ELA tiene la
chiave e le impronte di ciò che è stato dimenticato, nessuna parola, **solo nel processo**: se la frase è una di quelle che un ricordo dimenticato aveva,
l'ultima o una di prima, il blocco va via come sempre. Quindi la chiave va via dal disco subito, e dal processo quando ELA si spegne. Se la frase è quella
dimenticata e sotto c'è una riga in più, ELA non sa quale delle due cose sia: non la usa, e la mostra.

**Il nome di un file è di chi l'ha dato.** ELA non cambia quello di un argomento che ha una parola del ricordo dentro: la parola può essere comune, e chi ha
quel file aperto lo salverebbe con il nome di prima, accanto a quello nuovo, con in uso tutte e due le versioni di una frase. **Lo dice** di ogni nome,
tranne i sette che ELA fa nascere: nella pagina del ricordo e in `ela memory forget` prima del gesto, nella vista accanto a un blocco tolto dal file. Il
cambio di nome torna quando un argomento lo creerà ELA: allora lo stato dirà chi ha dato il nome.

### 6. I segreti

Il codice ferma ciò che ha una forma: un numero di carta, le chiavi che ELA cerca già nei commit (`fences/looks.py`, dato alla regola e non copiato), una
parola che annuncia con il suo valore. In un file la riga resta della persona, non si usa e si conta; una correzione dalla vista è rifiutata. Due corpi
di 160 frasi, scritti da chi non vedeva la regola, stanno fra i test con i loro conti, che non possono peggiorare.

### 7. L'indice sta nella memoria del processo

Si rifà dai file all'avvio e segue i file dopo: non c'è un indice su disco, quindi non c'è un posto in più da cui dimenticare. A ogni uso ELA guarda i
timbri dei file e **rilegge solo quello cambiato**: lo prova un test che conta le letture, non un tempo.

**Serve a ciò che somiglia**: la ricerca della persona e, quando ELA imparerà, i ricordi vicini a una frase nuova. **Come si trova ciò che serve a una
richiesta questo ADR non lo decide**: cercarne le parole non basta, misurato il 2026-12-30 (§12 della [SPEC](../milestones/M15.4.md)), e la strada la
dice un secondo giro.

### 8. Le superfici, e chi può chiedere

Console, telefono e Terminale vedono e fanno le stesse cose. Solo «Apri la cartella» e «Ricomincia» sono di chi è sul Mac, e **lo dice il socket**
(`from_this_machine`): il gettone del Core, che usa il Terminale, non ha un livello. Chi corregge o dimentica nomina ciò che ha letto: se è cambiato nel
frattempo, ELA lo mostra di nuovo. Così per ciò che manca: la risposta vale per i ricordi mostrati che mancano ancora, e non per uno sparito dopo. La
ricerca e una correzione viaggiano nel corpo della richiesta, e in un indirizzo c'è al più un id.

**Ognuna dice ciò che non si vede.** Ciò che ELA dimenticherà da sé e ciò per cui chiede sono due gruppi, ognuno con la sua frase e la sua risposta, e l'ora
sta accanto al ricordo a cui vale. Dove ELA legge e non scrive lo dice, con la ragione, e i gesti che verrebbero rifiutati non ci sono. Una ricerca mostra al
più venti ricordi in uso e, se è chiesto, al più venti dell'archivio, e dice quanti altri ce ne sono; così gli altri con le stesse parole, otto e otto.

| Metodo | Percorso | Che cosa fa |
|---|---|---|
| `GET` | `/memory` | la memoria dall'alto: se c'è, se ELA ci scrive, gli argomenti, quanti ricordi, che cosa manca, che cosa ELA non usa |
| `GET` | `/memory/topics/{topic}` | i ricordi di un argomento |
| `GET` | `/memory/items/{memory}` | un ricordo, e gli altri con le stesse parole |
| `POST` | `/memory/search` | cerca, anche nell'archivio se chiesto |
| `POST` | `/memory/items/{memory}/correct` | la frase nuova al posto di quella letta |
| `POST` | `/memory/items/{memory}/forget` | dimentica; rende i file dove il blocco è rimasto |
| `POST` | `/memory/absent` | che cosa fare di ciò che manca: dimenticarlo, o rimetterlo |
| `POST` | `/memory/open` | mostra la cartella, e la prima volta la fa nascere: solo dal Mac |
| `POST` | `/memory/anew` | una memoria nuova al posto di una cartella che non c'è più: solo dal Mac |

Le pagine, sulla console:

| Metodo | Percorso | Che cosa fa |
|---|---|---|
| `GET` | `/console/memory` | la vista |
| `GET` | `/console/memory/topic` | un argomento |
| `POST` | `/console/memory/search` | cerca |
| `GET` | `/console/memory/one` | un ricordo, con i due gesti |
| `POST` | `/console/memory/correct` | corregge |
| `POST` | `/console/memory/forget` | dimentica un ricordo |
| `POST` | `/console/memory/back` | di ciò che è mostrato come mancante: rimetterlo, o dimenticarlo |
| `POST` | `/console/memory/open` | apre la cartella |
| `POST` | `/console/memory/anew` | ricomincia |

e sul telefono, senza gli ultimi due:

| Metodo | Percorso | Che cosa fa |
|---|---|---|
| `GET` | `/companion/memory` | la vista |
| `GET` | `/companion/memory/topic` | un argomento |
| `POST` | `/companion/memory/search` | cerca |
| `GET` | `/companion/memory/one` | un ricordo, con i due gesti |
| `POST` | `/companion/memory/correct` | corregge |
| `POST` | `/companion/memory/forget` | dimentica un ricordo |
| `POST` | `/companion/memory/back` | di ciò che è mostrato come mancante: rimetterlo, o dimenticarlo |

Nel Terminale:

| Comando | Rotta | Esce con |
|---|---|---|
| `ela memory list` | `GET /memory` | `0` `1` `2` `3` |
| `ela memory list` | `GET /memory/topics/{topic}` | `0` `1` `2` `3` |
| `ela memory search` | `POST /memory/search` | `0` `1` `2` `3` |
| `ela memory show` | `GET /memory/items/{memory}` | `0` `1` `2` `3` |
| `ela memory correct` | `POST /memory/items/{memory}/correct` | `0` `1` `2` `3` |
| `ela memory forget` | `POST /memory/items/{memory}/forget` | `0` `1` `2` `3` |
| `ela memory open` | `POST /memory/open` | `0` `1` `2` `3` |
| `ela memory missing` | `GET /memory` | `0` `1` `2` `3` |
| `ela memory missing` | `POST /memory/absent` | `0` `1` `2` `3` |
| `ela memory anew` | `POST /memory/anew` | `0` `1` `2` `3` |

**«Dimentica» mostra prima il ricordo e chiede**, e «Ricomincia» dice prima che cosa vuol dire; fuori da un terminale vogliono `--confirm`, e senza non
fanno niente ed escono con `1`.

| Codice | Membro | Quando |
|---|---|---|
| `memory.refused` | `MEMORY_REFUSED` | un gesto non si può fare, o non adesso: la ragione è la frase |

| Fallimento | Eccezione | HTTP |
|---|---|---|
| non si può, o non adesso — `code` `memory.refused` | `MemoryRefused` | `409` |
| un gesto solo di chi è sul Mac, chiesto da altrove — `code` `memory.refused` | `MemoryNotLocalError` | `403` |

**Nessun gesto lascia una parola nel database, nell'audit o in un log.** Lo prova un segnaposto cercato in ogni byte dopo ogni gesto, e lo tengono due
regole di architettura, che guardano anche i rami che nessun test percorre:

- **Regola di architettura 86**, `the-memory-asks-nobody`: `ela.memory` importa la libreria standard, sé stesso e i port che gli si danno. Non il contesto,
  non un fornitore, non l'audit né un deposito.
- **Regola di architettura 88**, `the-memory-leaves-no-word-elsewhere`: il package e i moduli dell'API che la mostrano non nominano un log, l'audit né il
  database.

**E chi decide un permesso non la legge**: regola di architettura 85, `the-memory-has-named-readers`. È un elenco chiuso di chi la può chiedere, e il
Guardian, le domande e le policy non ci sono: una frase scritta nella memoria non può rendere più larga nessuna risposta. Chi si aggiunge entra in
quell'elenco apertamente.

**Per adesso non la guarda nessuno, e le superfici lo dicono.** La prima pagina, sulla console e sul telefono e in qualunque stato sia la memoria: «Per
adesso ELA tiene ciò che scrivi qui e te lo fa ritrovare, e basta. Non lo guarda ancora quando risponde, quando fa un piano o quando lavora: nemmeno le
regole su come deve comportarsi.» Così `ela memory list`, `open` e `anew`, nella loro lingua. È una costante per lingua, fuori da ogni testo che porterà
un sì, come la frase sul posto solo. **La tiene vera chi ha la memoria, letto dai sorgenti** (`tests/memory/who_looks.py`): finché sono solo le
superfici e chi compone ELA la frase ci deve essere, e quando entra un altro la prova cade e dice di cambiarla. L'elenco della regola 85 da solo non
basta: chi compone ELA c'è già dentro, e potrebbe darla a un altro senza che l'elenco cambi; e chi importa le rotte della memoria la chiede senza
nominarla. La prova guarda tutti e tre i casi; non vede chi aprisse i file da sé.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice, con la sezione di questo ADR a cui
guardare.

- **ADR 0043** §5 — alle pagine del telefono si aggiungono quelle della memoria (§8).
- **ADR 0044** §5 — alle viste della console si aggiunge quella della memoria (§8).

Con questo ADR le regole di architettura diventano **ottantotto**: dalla 85 alla 88 sono sue. I port diventano **quarantatré**, le rotte dell'API
**centoquarantasette**, i comandi della CLI **sessantanove**; le capability restano **ventotto**, i contratti di import-linter **sedici**, le identità del
middleware **sei**. **`ela.memory` è il diciottesimo di `CRITICAL_PACKAGES`**.

- `ela.memory` è puro: non apre file, non conosce un modello, non sa che cosa ELA stia facendo.
- **La memoria sta in un posto solo** fino a [M15.9](../milestones/M15.9.md), e la vista lo scrive. `Book` è il posto dove quella milestone chiederà i nomi e i
  byte di un istante, dopo i conti con la mano della persona; qui non c'è, perché nessuno lo chiamerebbe.
- **L'audit non registra i gesti sulla memoria**: nessuna riga dice che qualcosa è stato corretto o dimenticato, nemmeno senza parole.

### Ciò che questo ADR dichiara e non risolve

- **Un programma che gira con il nome della persona può scrivere nei file**, e ELA non lo distingue da lei. La vista dice quali ricordi vengono dai file.
- **Un editor rimasto aperto può riportare ciò che non ha un id.** Una riga scritta a mano e dimenticata prima di avere il suo id è, per ELA, una riga nuova.
- **Il nome che la persona ha dato a un file resta dopo un «dimentica»**, anche nel nome dell'argomento e in `.stato.json`. ELA lo dice prima; di un blocco
  tolto dal file prima che ripartisse non ha più le parole, e non lo sa dire.
- **Un salvataggio vecchio arrivato mentre ELA era spenta** riporta le righe sotto una frase com'erano. ELA riconosce che sono di prima, ma non ha più quelle
  giuste: nel dubbio il ricordo è delicato, e il resto vale com'è scritto. Per la frase, invece, lo dice e chiede.
- **Un file con un nome più lungo di 200 byte ELA non lo legge**: i nomi che dà mentre scrive sono più lunghi, e il disco li rifiuterebbe. La vista chiede di
  accorciarlo. Così un file il cui nome non è un testo, che un disco di Linux lascia fare: la vista chiede di cambiarlo.
- **Un salvataggio sul posto che dura più di un secondo** può perdere ciò che arriva dopo. ELA toglie il file uscito quando per un secondo nessuno ci ha
  scritto: chi lo tiene aperto e scrive ancora dopo, scrive in un file che non c'è più. Provato nella review: con una pausa di 0,2 secondi fra un pezzo e
  l'altro non si perde nessuna frase, con una di 2 secondi sì. Provato con il taglio a ogni byte, con ELA accesa, con un riavvio in mezzo e con ELA ferma,
  il 2026-12-29: ogni frase è in uso, e niente è messo da parte.
- **Se ELA parte proprio in quella pausa**, non ha più le parole delle righe che la persona aveva: quel ricordo può perdere la citazione, o delle parole per
  trovarlo, anche quando il resto è arrivato. Mai «delicato». Misurato il 2026-12-29: 22 tagli su 225, in un ricordo delicato con una citazione e due
  parole.
- **Una terza riga tagliata, da una finestra più vecchia di una correzione delle parole per trovarlo**, vale per una riga nuova: di quelle parole ne restano
  alcune di prima, anche quando il resto è arrivato. Mai «delicato», né altro. Misurato il 2026-12-30: 12 tagli su 225, nello stesso ricordo.
- **Chi toglie la fine dell'ultima riga dell'ultimo blocco, dove il file finisce senza un a capo e l'id non c'è, se la vede rimettere**: per ELA è una riga
  tagliata. L'id può averlo tolto la persona, o non esserci mai stato in quella finestra. Con un a capo in fondo vale.
- **Una mezza frase che ELA ha letto fra un pezzo e l'altro** è per dieci minuti fra ciò che manca, e poi va via da sé. Se ELA cade nell'attimo fra la
  scrittura del file e quella dello stato resta invece come una riga in più: aveva già un id, e chi l'ha tolta non si sa. La toglie la persona.
- **In un file compresso un id non si trova**: un blocco spostato in un documento di un altro programma è, per ELA, tolto. La vista lo dice per dieci minuti.
- **Un salvataggio messo da parte** (`gusti.md.non-letto`) è della persona: «dimentica» non lo tocca, dice che è lì se porta l'id, e la vista lo mostra
  finché non lo toglie lei.
- **Due editor aperti insieme si coprono fra loro**: la riga che uno aggiunge manca dal salvataggio dell'altro, e per ELA è tolta, a meno che l'altro non
  fosse aperto da prima del primo. Si vede nella vista per dieci minuti, prima di sparire. Ciò che ELA non capiva, e che un salvataggio ha coperto nel suo
  file, non torna; è come fra due finestre aperte sulla stessa versione senza ELA. **Fra una che salva nel file uscito e una che salva in quello di adesso
  vince la prima**, se ciò che manca era già nel file uscito, anche quando la seconda ha salvato dopo.
- **Una nota tolta da una finestra che segue il file uscito** può tornare a vedersi: se ELA è ripartita, e da allora ha riscritto il file, o se l'editor
  rifà il file uscito con un nome che ELA gli aveva cambiato, non sa più che la nota era lì, e mette da parte il salvataggio invece di toglierla.
- **Un blocco che sta in due file, mostrato e non usato, un salvataggio tardivo può toglierlo**, con ciò che la persona ci aveva aggiunto: ELA lo capisce, e
  protegge solo ciò che non capisce o ferma.
- **Un salvataggio tagliato a metà e mai finito**, in un file con uno o due ricordi, dopo dieci minuti ne perde uno: per ELA è un blocco solo, tolto. La
  vista lo dice in quel tempo.
- **Dopo un riavvio, una frase nuova scritta sul blocco di un ricordo dimenticato va via con lui**, e la vista non lo dice: ELA non ha più le impronte (§5), e
  non sa se è nuova. Così anche dopo che la memoria si è chiusa e riaperta.
- **Con la frase nuova vanno via le righe che ha sotto anche se la persona le ha riscritte**, una data o le parole per trovarlo: ELA non le distingue da quelle
  di prima. La vista non lo dice.
- **Un blocco dimenticato che torna in una forma che ELA non capisce, o con la forma di un segreto, o dove ELA non può scrivere, resta nel file com'è**, con le
  parole che ha sotto. Non si usa, la vista dice che è dimenticato, e lo toglie la persona. Così dopo un riavvio anche uno con la frase spezzata: ELA non ha più
  le impronte per rimetterla insieme.
- **Un editor può dire che il file è stato modificato da un'altra applicazione**, al secondo salvataggio nella stessa finestra: è ELA, che dopo il primo ha
  riscritto il file. Succede solo se ELA è stata usata fra i due. Misurato con TextEdit il 2026-12-29; accanto ad «Apri la cartella», e in ciò che
  stampa `ela memory open`, c'è scritto quale bottone tiene ciò che si è scritto. ELA non cambia modo di scrivere.
- **Non spiegato**: in quella prova, al passo che chiedeva di togliere un blocco e salvare, il salvataggio delle 18:10:39 il blocco lo aveva ancora; mancava
  in quello dopo, delle 18:11:41. Perché il taglio non fosse già sul disco non si sa. Nessuna parola si è persa.
- **«Dimentica» dice dove il blocco è rimasto solo per i file che ha potuto aprire.**
- **Una copia che un editor lascia accanto** (`gusti.md~`) tiene gli id: finché c'è, un blocco tolto da `gusti.md` non manca, e la vista dice dov'è.
- **Una frase con un carattere invisibile non è capita**, e alcune faccine ne hanno uno: la vista dice la riga e la ragione.
- **Di un ricordo letto, la fonte sta nella sua riga**: se la persona la toglie, dopo un riavvio ELA dice solo che è letto, e non sa più dove.
- **Se `.stato.json` sparisce mentre ELA gira**, ELA lo riscrive da ciò che sa; se manca a un avvio, la memoria non si apre.
- **Fuori dal Mac non c'è una finestra da aprire**: la cartella nasce, e il gesto dice solo che non si è potuta mostrare.
- **Su un disco che non sa scambiare due file ELA non scrive**: legge, e la vista lo dice.
- **Un file solo che il disco nega chiude la memoria** finché c'è qualcosa da scrivere lì: misurato su questo Mac il 2026-12-28 con un file bloccato dal
  Finder. La vista, la ricerca e i gesti sono rifiutati, e un avvio in quel tempo trova la memoria che non si apre. La ragione dice di guardare se un file è
  bloccato o se il disco è pieno; niente si perde, e dopo lo sblocco tutto torna in uso da sé. Se ciò che aspetta è un salvataggio arrivato nel file uscito,
  fra un tentativo e l'altro la vista si apre, e lo dice. Resta il limite di sopra: se ciò che aspetta è una frase nuova sul blocco di un ricordo dimenticato e
  ELA riparte prima dello sblocco, va via con lui. **Un «dimentica» rifiutato così è già scritto**: il ricordo
  non è più in uso, e il suo blocco va via dal file appena si può.
