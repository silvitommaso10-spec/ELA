# 0088. ELA impara da ciò che è detto: un compito suo, con gli id al posto delle parole, e un sì prima di tutto

- **Stato:** **Proposta** dal 2027-01-01, **con il disegno e prima del codice** della 2A di [M15.4](../milestones/M15.4.md) (185–193). Il disegno è
  approvato, con sei punti cambiati (194–207). Ciò che qui è al presente è ciò che il codice dovrà fare. Si accetta con la prova a mano della milestone.
- **Data:** 2027-01-01
- **Riferimenti spec:** §9, §21, §22, §28, §29, §33, §57
- **Milestone:** [M15.4](../milestones/M15.4.md)

## Contesto

Con il blocco 1 la memoria la scrive solo la persona, a mano. Adesso ELA impara da sé, da ciò che la persona dice: un modello legge le sue parole e
scrive dei ricordi. Ne seguono tre pericoli. Il database e l'audit non hanno una cancellazione, e una frase che ci entra non si dimentica più. Una parola
che non è della persona può diventare «detto da te». E «dimentica» può arrivare mentre ELA sta ancora imparando.

La misura di M15.4 §12 ha scelto i modelli e le istruzioni: impara Sonnet, e Haiku dice che cosa un ricordo nuovo supera.

## Decisione

### 1. Un compito di ELA, e nessuna seconda porta

È la decisione A di [ADR 0058](0058-planner.md): **imparare da una fonte è un task con un passo solo, scritto dal codice, che percorre la strada di
ogni altro** — catalogo, Guardian, prenotazione, tool, verifier, audit. Le regole 25 e 61 non hanno un'eccezione nuova. Una **fonte** è un testo che la
persona ha detto, in una volta: nella 2B, un messaggio della stanza.

- **Il suo scopo è una frase fissa**, in inglese come le altre del codice. Il passo ha un argomento solo, l'id della fonte. Il task, il piano, il
  risultato e l'audit portano id, numeri, codici e nomi di modelli: **mai una frase, mai la risposta del modello, mai un errore che la cita.**
- **L'id del task si ricava dalla fonte**: `uuid5` di `memory.learn`, della fonte e di quante volte ci si è già provato. Due task per la stessa volta
  non possono nascere, e non perché qualcuno se lo ricorda. Un altro nasce solo dopo uno di **due esiti, e sono un elenco chiuso**: la connessione non
  si è mai fatta ([ADR 0091](0091-the-true-worst-case.md) §11), o il tetto del mese ha negato. Lo sa chi ha fatto camminare il compito, in quel momento,
  e solo per quei due la fonte resta. Un compito che la persona ha fermato non si rifà.
- **Senza rete si prova tre volte, e non una dietro l'altra**: la seconda dopo un minuto, la terza dopo dieci; o prima, se intanto un'altra chiamata
  della memoria è andata. Poi la fonte è persa. **Il no del tetto non conta fra le tre**: viene da una gara, fra lo sguardo al mese e la prenotazione, e
  la fonte torna ad aspettare il mese.
- **Una chiamata di cui non si sa l'esito non si rifà**: può essere stata pagata. La fonte è persa, e la vista lo dice. Così anche una risposta che non
  si legge.
- **Con il mese pieno il compito resta in coda** e non cammina: prima di farlo partire, ELA guarda che nel mese restino il caso peggiore di chi
  impara e quello di un piano, e se non ci stanno lo riguarda ogni ora. `memory.supersede` non aspetta: se non c'è posto non nasce.
- **Uno alla volta.** Chi li fa camminare sta in `ela.executive`, è la **quinta porta** della regola 62, scrive il piano con un autore suo, `ERRAND`, e
  **non vede una parola**: la memoria gli dà solo degli id.

**Non si mescolano ai task della persona.** `Task` guadagna un campo, `errand`: la capability per cui ELA se l'è dato, o niente. Lo scrive solo
l'operazione nuova del motore, `create_errand`, e nessuna rotta lo accetta. Ci vuole una colonna perché chi elenca chiede al database «i primi N», e lì un
`uuid5` non si può calcolare. **Chi legge i task dice sempre se vuole anche questi**: il parametro non ha un default, e `mypy` ferma chi non sceglie.

| Chi legge | Li vede |
|---|---|
| `GET /tasks`, `/tasks/finished`, `ela task list` e `finished`, le due home, `/diagnostics`, il contesto | no |
| `GET /tasks/{id}` e i suoi risultati, `GET /audit`, `GET /spend` | sì: chi ha l'id lo apre, l'audit è intero, e i soldi si contano tutti |
| chi rimette a posto a un avvio, e chi chiude ciò che è rimasto aperto | sì |
| la vista della memoria | solo i numeri: quanti aspettano, quanti si sono persi, quanti ricordi il codice ha fermato |

**Nessuna rotta li fa andare**: `run`, e quelle che attaccano o chiedono un piano, rifiutano un task con `errand`. Se no chi ha l'id salterebbe «uno alla
volta» e l'attesa del mese. Fermarne uno invece si può, come ogni altro. Chi può dire che un compito è di ELA sono due moduli, e li tiene la regola 89,
`only-the-engine-writes-an-errand`: un altro che lo scrivesse aprirebbe alla persona ciò che può chiedere solo ELA, o le nasconderebbe un compito suo.

Port estesi:

| Port | Spec | Modalità | Membri |
|---|---|---|---|
| `TaskRepository` | §14, §62 | async | `left_running` |

Colonne aggiunte:

| Tabella | Colonne |
|---|---|
| `tasks` | `errand` |

### 2. Gli id diventano parole prima del Guardian

È la condizione di [ADR 0018](0018-step-arguments.md) §6, e questo è il suo primo caso. Una capability può dichiarare `references`: lo schema di
ciò che il piano scrive, solo id. `input_schema` resta quello di ciò che il Guardian giudica e il tool riceve.

1. L'esecutore prepara lo step come sempre, e guarda che cosa c'è già negli archivi: un passo già partito non si risolve e non si rifà.
2. **Se la capability ha `references`, chiede le parole a un port**, che gli dà la composizione. Il port guarda il sì (§7) e la fonte. Se manca l'uno o
   l'altra il passo finisce lì, con un codice, senza una decisione e senza una prenotazione.
3. Il Guardian decide **sulle parole vere**. Le stesse vanno al caso peggiore e al tool: si risolvono una volta sola.
4. Il verifier, e una ripresa dopo una caduta, ricevono gli id del piano. Non hanno bisogno di nessuna parola.

**Un errore non porta una parola.** L'esecutore prende ogni eccezione del port e del caso peggiore, che prima risaliva intera, e ne tiene solo il
tipo: il messaggio di `pydantic` cita ciò che ha ricevuto. Così fa chi cammina in sfondo. E **il log dell'SDK resta
spento**: con `ANTHROPIC_LOG=debug` scriverebbe l'intera richiesta, quindi chi costruisce il client lo tiene spento, per ogni chiamata di ELA. La prova
non guarda un livello: accende tutto, manda una parola riconoscibile, e la cerca in ogni riga.

**Una capability con `references` è solo di ELA**, ed è quello il segno nella specifica (§6). Il catalogo la rifiuta se ha anche `prompt_arguments`,
`scoped_arguments`, `policy_terms`, `covers`, un sensore, `requires_authorization` o un rischio diverso da `LOW`: sono le strade per cui un argomento
finirebbe in una domanda, in un bersaglio o nell'audit. E la rifiuta se lo schema del piano non è solo id: ogni voce è obbligatoria e ha la forma di un
id di ELA, e niente altro può starci accanto.

### 3. Dal testo al ricordo

| | Che cosa succede | Dove sono le parole |
|---|---|---|
| 1 | la fonte arriva: ELA guarda il sì, e che la memoria sia aperta e scrivibile. Le dà un id, il giorno, e un numero che cresce a ogni gesto | solo nel processo, in `ela.memory` |
| 2 | nasce il compito, in coda. Solo dopo chi ha dato la fonte riceve risposta | il database ha l'id |
| 3 | il mese ha posto: il compito parte | |
| 4 | gli id diventano parole (§2), il Guardian decide, il caso peggiore è prenotato | negli argomenti risolti, che nessuno scrive |
| 5 | il tool guarda ancora il sì e la fonte, **subito dopo il punto del «ferma» e senza un'attesa in mezzo**, e manda. Se manca l'uno o l'altra dice che non è uscito niente, e la prenotazione si chiude a zero | al fornitore, 30 giorni |
| 6 | la risposta torna. Il tool la passa alla memoria com'è, e non la guarda | nel processo |
| 7 | **sotto il lucchetto della memoria**: la fonte c'è ancora? i file sono cambiati? Poi la risposta si legge (§4), e i ricordi nascono in un colpo solo, i file prima e `.stato.json` per ultimo | nei file |
| 8 | la fonte si toglie dal processo, anche se chi aspettava è andato via. Resta solo dopo i due esiti di §1 | |
| 9 | il tool rende gli id nati, quanti sono caduti e perché. Il verifier guarda nella memoria; poi §5 | |

**Un riavvio perde ciò che aspetta, e si dichiara.** All'avvio i compiti di questo genere non finiti si chiudono, con una ragione fissa, e la vista dice
quanti. Se ELA cade fra il 7 e il 9 i ricordi ci sono: `.stato.json` dice da quale fonte vengono, e quella non si conta persa. Una caduta a metà del 7
può lasciare un blocco che torna come nato da un file: è tutto lì, citazione compresa, ma non sa più da quale fonte viene. Due nati così non sono più
fratelli: se se ne dimentica uno, l'altro tiene la sua citazione, salvo che stia in quella dimenticata o la contenga (§9).

**Se invece è il disco a negare, o i file cambiano senza sosta, non nasce niente**: i blocchi già scritti si tolgono al primo sguardo che può scrivere,
e la fonte è persa. Dirla persa non chiede di guardare i file: un disco che nega non tiene nel processo le parole di nessuno.

**Un compito fermato mentre la chiamata è fuori impara lo stesso**: il punto del «ferma» è la richiesta, ed è passato (ADR 0054 §3). La chiamata è
pagata, e ciò che ne nasce la persona lo vede e lo può togliere. Chi vuole che non resti niente ha «dimentica» e il ritiro del sì: quelli buttano la
risposta.

**Quando ELA si chiude**, chi fa camminare i compiti si ferma prima della memoria, e una memoria chiusa non si riapre: se no una risposta tornata dopo
scriverebbe lo stesso.

### 4. Chi chiama il modello, e chi legge la risposta

**Chiama un tool.** La parte di `ModelCompleteTool` che arriva alla rete, e il suo caso peggiore, diventano una base in `tools/model.py`, il solo posto
dove c'è `.complete(`. I due tool nuovi ne derivano: dicono istruzioni, testo, profilo e uscita permessa, e che cosa fare della risposta. La richiesta
del caso peggiore e quella che parte sono la stessa.

**Legge la memoria, con il lettore della misura**: passa al prodotto insieme alle istruzioni (§10), e lo script lo importa da lì. È severo come quello
del Planner: un solo oggetto JSON, senza niente prima né dopo, con i campi misurati e nessun altro. Una risposta tagliata, o che non ha questa forma,
non insegna niente. Poi, ricordo per ricordo, cade:

1. quello **la cui citazione non è, carattere per carattere, nelle parole della fonte**, o che non dice niente: «e», o un punto, ci sono sempre, e non
   provano niente. Vuole almeno una parola che l'indice conta; le 27 della misura ce l'hanno tutte;
2. quello con **la forma di un segreto** in un campo: frase, citazione o parole per trovarlo. Il conto va in `.stato.json`, e la vista lo dice;
3. quello con **un argomento che non esiste**;
4. quello che, **scritto nella forma dei file e riletto, non è più sé stesso**. I 27 della misura lo sono tutti.

**Due difese il lettore della misura non le aveva**: la parola che dice qualcosa (1) e la rilettura (4). Non cambiano i suoi numeri: sulle risposte vere
del 1° gennaio 2027 il lettore del prodotto fa nascere gli stessi 27 e cadere gli stessi. Quel file resta nell'officina, e la prova si lancia da lì.

**Una voce che non esiste, o che è di un altro argomento, non fa cadere niente**: vale «nessuna», e si conta. Buttare una cosa vera per un'etichetta
sbagliata è il contrario di ciò che ELA deve fare, e la misura ha fatto così.

Uno che cade non tocca gli altri. **La provenienza la scrive il codice**: `SAID`, il giorno in cui la persona l'ha detto e non quello in cui ELA l'ha
imparato, e la citazione, con gli spazi uniti e al più 240 caratteri. Dal modello vengono la frase, l'argomento, la voce, quanto dura, il grado fra
**lo so** e **credo che sia così**, «delicato», «sempre davanti» e le parole per trovarlo.

**La chiamata riceve le istruzioni, il giorno e le parole della fonte, e nient'altro**: nessun ricordo, nessuna pagina. Chi può dare una fonte è un elenco
chiuso, e nella 2A è vuoto: la stanza nasce con la 2B.

### 5. Ciò che un ricordo nuovo supera

**Un compito a parte, uno per ogni ricordo nato che ha dei vicini.** L'id si ricava da quello del ricordo. Il piano si attacca una volta sola, prima di
sapere se nascerà un ricordo, quanti, e se avranno vicini: un secondo passo dello stesso task dovrebbe esserci sempre, potrebbe chiedere di un ricordo
solo, e fallendo farebbe fallire un imparare già riuscito.

- **I vicini** sono i primi otto che l'indice trova con la frase nuova, fra quelli detti, in uso, di un'altra fonte, **e che nessuno ha toccato dopo che
  la fonte è arrivata**: una correzione fatta nel frattempo è più nuova di ciò che ELA sta ancora imparando. Se l'indice ne trova meno di otto, i posti
  liberi sono di chi riempie la stessa voce, a cominciare dagli ultimi detti. Non prima: dei cinque superati della misura uno era all'ottavo posto.
- **Chi è meno sicuro non prende il posto di chi è più sicuro**: fra i vicini non c'è nessuno con un grado più alto di quello del ricordo nuovo, e se
  non resta nessuno il compito non nasce. Una credenza non decide un'azione, e mettere da parte è un'azione: un «credo che sia così» resta in uso accanto
  al «lo so», e al modello, che i gradi non li vede, nessuno chiede di scegliere.
- **Chi è venuto prima non lo dice il giorno**, che è troppo lungo: lo dice un contatore nel processo, uno scatto per ogni cosa detta e per ogni ricordo
  che cambia. Di un ricordo che ELA ha imparato vale lo scatto in cui la persona l'ha detto, e non quello in cui è nato: con due fonti che aspettano il
  mese, la seconda può essere imparata per prima. **Un riavvio lo perde**: un ricordo nato prima non chiede più niente, e restano buoni tutti e due.
- **Senza vicini nessuna chiamata, e nessun compito.** Una riga scritta a mano non la fa partire, e una cosa letta non entra nell'elenco.
- **Il compito nasce solo se c'è posto per lui e per un piano**, come quello di §3. Se non c'è non aspetta il mese dopo: non nasce.
- Il modello risponde con dei numeri. Uno fuori dall'elenco non tocca niente, e si conta. A quelli superati il codice scrive «fino al» il giorno prima
  di quello in cui la persona ha detto il nuovo, **solo se sono ancora com'erano quando sono usciti, e se quello nuovo c'è ancora, com'era**. Il nuovo
  lo riguarda a ogni giro della scrittura: se fra lo sguardo e lo scambio la persona l'ha tolto, non si mette da parte niente.
- **Se non parte, o non torna, restano buoni tutti e due**, e non si riprova. Una fermata non perde niente: la fonte è già un ricordo.

### 6. Le due capability, e perché sono `LOW`

| Capability | Rischio | Nel piano | Il tool riceve | Profilo | Uscita |
|---|---|---|---|---|---|
| `memory.learn` | LOW | `source` | la fonte, le parole, il giorno | `balanced` | 2048 |
| `memory.supersede` | LOW | `memory` | la frase nuova, e i vicini con id e giorno | `extraction` | 768 |

Capability aggiunte:

| Capability | Rischio | Scope | Argomenti scopati | `requires_authorization` | Argomenti obbligatori | Argomenti facoltativi |
|---|---|---|---|---|---|---|
| `memory.learn` | LOW | — | — | no | `source: string`, `text: string`, `day: string` | — |
| `memory.supersede` | LOW | — | — | no | `memory: string`, `phrase: string`, `day: string`, `seen: string`, `older: array` | — |

Di questi, il piano ne porta uno per ciascuna: `source` e `memory`. Gli altri li mette il risolutore, e nessuno li scrive (§2). `seen` è l'impronta di
com'era un ricordo quando è uscito.

Tool aggiunti:

| Capability | Tool | Nome | Idempotente | Codici d'errore | Numeri nell'audit |
|---|---|---|---|---|---|
| `memory.learn` | `LearnTool` | `memory-learn` | no | `arguments.invalid`, `memory.unreadable`, un `memory.*` per ogni rifiuto della memoria, e quelli di `model.complete` | — |
| `memory.supersede` | `SupersedeTool` | `memory-supersede` | no | `arguments.invalid`, `memory.unreadable`, un `memory.*` per ogni rifiuto della memoria, e quelli di `model.complete` | — |

| Capability | Qui | Su un nodo |
|---|---|---|
| `memory.learn` | `the request to the provider` | `None` |
| `memory.supersede` | `the request to the provider` | `None` |

**Il profilo è della capability, e non della tabella delle rotte**: `ELA_MODEL_ROUTES` è di chi usa ELA, e un altro modello non è quello misurato.
Nessuna delle due è idempotente, nessuna va su un nodo, e il punto del «ferma» è la richiesta al fornitore.

**Il segno «solo di ELA» è `references`** (§2). Lo leggono le due porte dei piani: il catalogo del Planner non le elenca, e quindi un piano che le
nomina è rifiutato; la rotta di un piano scritto a mano risponde con un rifiuto che nomina il passo. L'esecutore lo riguarda: le esegue **solo in un
task il cui `errand` è quella stessa capability**, e quel campo nessuna rotta lo scrive. L'autore di un piano non basta: la gamba di un progetto ne ha
uno, e passerebbe.

**Sono `LOW` per tre cose vere insieme**; se una cade, non lo sono più:

| Condizione | Chi la tiene | La prova |
|---|---|---|
| c'è il sì della persona alla pagina di M15.4 §9, con quel testo | la porta della memoria, in tre punti (§7) | ogni metodo della porta senza il sì rifiuta; nessuna richiesta parte |
| esce solo verso il fornitore del modello, con la chiave, sotto il tetto del mese | la base di §4 | i tool della memoria importano un elenco chiuso; con il mese pieno non parte niente |
| scrive solo nella memoria | la porta: sa far nascere un ricordo e scrivere un «fino al» | dopo un compito, nella casa di ELA sono cambiati solo i file della memoria e il database |

Ogni riga nomina le sue prove in un test, che cade se una di loro sparisce.

**Il verifier ha due condizioni**: `memory.written`, ogni id che il risultato dice nato è nella memoria, o la persona l'ha tolto da allora, e ogni ricordo
che dice superato è scaduto, o non c'è più; `memory.as_measured`, il profilo della chiamata è quello della capability. **Non dice mai che un ricordo è
vero.** Non passa dalla porta di §7: ha un lettore suo, che di un id risponde solo «c'è», «è scaduto», «l'hai tolto» o «non c'è mai stato», e vale anche
senza il sì. È l'ultimo che fa cadere la prima condizione. **Oggi la seconda non può cadere**: il Model Router rende sempre il profilo che il tool nomina
(ADR 0022). Cade il giorno che uno dei due cambia. Senza il lettore a parte un ritiro arrivato fra la nascita e la verifica darebbe per fallito un imparare
riuscito. Se la memoria non si apre non può rispondere, e il compito risulta non verificato: è vero.

### 7. Il sì

**Il testo della pagina sta in un posto solo, in italiano, e la sua versione è la sua impronta**: cambia una parola e il sì si richiede, senza un
numero da ricordarsi di alzare. La migrazione `0019` porta la colonna di §1 e una tabella a cui si aggiunge soltanto:

| Tabella | Colonne |
|---|---|
| `memory_yes` | `seq`, `created_at`, `given` (sì, o ritirato), `text` (l'impronta), `by` (l'identità) |

Port introdotti:

| Port | Spec | Modo | Membri |
|---|---|---|---|
| `MemoryYesStore` | §57 | async | `last`, `add` |
| `References` | §57 | async | `resolve` |

`References` è il port di §2: chi sa le parole dietro gli id di un piano.

Vale l'ultima riga, se è un sì e l'impronta è quella di oggi. ELA lo guarda **quando arriva la fonte, quando gli id diventano parole, e subito prima di
mandare**. Lì non può chiedere al database, perché fra il punto del «ferma» e l'invio non ci può essere un'attesa: guarda una copia nel processo, che si
legge all'avvio e cambia sotto il lucchetto della memoria insieme alla riga. **Il ritiro** butta ogni fonte che aspetta, sotto lo stesso lucchetto; ciò
che è già partito torna e non insegna niente, anche se intanto il sì è stato ridato: né una fonte, né la domanda su che cosa supera un ricordo (§5).

**La porta.** Chi non è una superficie non riceve `MemoryRoom` ma un oggetto più stretto, `Learning`: il port di §2, i due tool e chi fa camminare i
compiti hanno solo quello, e **ogni suo metodo guarda il sì prima di fare qualunque cosa**.

**Nella 2A nessuno può dare il sì**, perché la pagina è della 2B, quindi nessuna chiamata può partire. Lo dicono due prove, e nessuna è una riga da
togliere:

- con l'ELA composta davvero e un fornitore finto, ogni metodo di `Learning` rifiuta, e non nasce un compito, una prenotazione né una richiesta. Resta
  vera per sempre: è il criterio 9;
- **chi può dare il sì si legge dai sorgenti** (`tests/memory/who_looks.py`). Chi ha `Learning` guarda la memoria davvero **solo se qualcuno può dare il
  sì**. La frase «Per adesso ELA … non lo guarda ancora» c'è se e solo se nessuno la guarda: è già un'equivalenza (ADR 0087 §8). Il giorno che la 2B
  aggiunge la rotta del sì la prova cade da sola, e dice di cambiare la frase. Il lettore del verifier (§6) non conta: ciò che rende non ha parole, e la
  prova lo legge dai tipi.

### 8. Ciò che i file guadagnano

- **«Altro»**, `altro.md`: un argomento con un nome fisso, che **non nasce con la cartella** e appare alla prima volta che serve. Un `altro.md` che la
  persona ha già fatto è lui.
- **Lo stato ricorda quale argomento è un file**, anche quando la persona gli cambia nome: un ricordo sui gusti va nel file che era `gusti.md`. Un file
  nell'archivio non è nessuno degli otto, perché lì non nasce niente.
- **Finché ELA chiede dei ricordi di un file che non c'è più, quel file non rinasce**: un ricordo nuovo che ci andrebbe va in «Altro». Chi lo fa rimettere
  lo riha com'era, con le sue note; uno nato al suo posto non le avrebbe.
- **La terza riga** ha tre parti, tutte facoltative, in quest'ordine, e poi l'id:

```text
  trovalo con: cena, cucina, ristorante, erba · riempie «cibo» · sempre davanti · r7k2m9qa
```

  Una voce che la persona scrive e non è nell'elenco resta com'è, e vale come nessuna. «Sempre davanti» ELA non lo dà a più di otto. Per una riga senza le
  due parti nuove l'impronta è quella di prima.
- **`.stato.json` dice il suo formato**, `2`. Guadagna la fonte di un ricordo, gli id di chi aveva le stesse parole quando è nato e il segno di chi ha
  perso la citazione (§9), quale argomento è un file, e quanti ricordi il codice ha fermato. **Uno senza formato è del blocco 1, e si legge com'è**: quale
  argomento è un file lo dice il suo nome, o la sua prima riga, e nessun ricordo risulta corretto. Uno con un formato più nuovo non si apre, e ELA dice che
  l'ha scritto un'ELA più nuova.
- **«-Gli piace il tè.» è un ricordo**: il trattino senza lo spazio vale quando dopo c'è una lettera. «-5 gradi» e un trattino da solo restano
  com'erano, e una frase che la persona ha spezzato prima di un trattino si rimette insieme prima di guardare qui. Se le righe di ELA passerebbero dalla
  frase di sopra, che non ne ha, a quella sotto il trattino, non si indovina di chi sono: il blocco resta com'è, e ELA lo mostra.

### 9. «Dimentica» mentre ELA impara

**Un «dimentica» butta ogni fonte che non è ancora un ricordo**, in coda o in volo. Non solo quelle con le sue parole: la stessa cosa si può dire con
altre, e nessuna regola sulle parole lo vede. Con il mese pieno ne aspettano anche venti, da giorni, e si perdono per un «dimentica» che non c'entrava:
l'errore opposto è un ricordo che torna. ELA dice sempre quante ne ha buttate. Ciò che è in volo torna e trova la fonte sparita: non scrive niente, e
non si rifà.

1. **Si buttano in un posto solo, dove l'id si segna dimenticato, e prima di scriverlo**: lì passano il gesto, i dieci minuti e uno stato vecchio
   rimesso al suo posto. Vale anche se il disco poi nega, o se chi ha chiesto è già andato via. Lo stesso lucchetto tiene i gesti e le nascite, quindi
   un gesto viene prima o dopo una nascita, mai in mezzo.
2. **Vale la mano nei file, senza aspettare i dieci minuti**: appena un ricordo in uso non lo è più, e non perché è scaduto o superato, le fonti si
   buttano. Qualunque sia la ragione: manca, sta in un file che ELA non legge, è diventato una riga che ELA non capisce, la cartella non c'è più. ELA lo fa
   anche per uno dell'archivio che sparisce. Guarda i file prima di ogni nascita, e **riguarda a ogni giro della scrittura**: se fra lo sguardo e lo
   scambio la persona ha tolto qualcosa, non nasce niente.
3. **Ricominciare** con una memoria nuova butta le fonti: stanno insieme ai ricordi della memoria in cui sono arrivate, e un'altra non le ha.
4. **Gli altri ricordi della stessa fonte perdono la citazione**, e così quelli la cui citazione sta in quella dimenticata, o la contiene. È **un segno
   nello stato che resta**, scritto insieme all'id dimenticato, e vale a ogni lettura: da un editor rimasto aperto, da un blocco rimesso al suo posto,
   da una riga che la persona aggiusta mesi dopo. La citazione va via anche da ciò che ELA tiene nel processo. Una che la persona scrive lì a mano va
   via anche lei. **Vale anche quando ELA non ha più le parole di quello tolto**, perché nel frattempo è ripartita: chi le aveva lo dice lo stato, con
   degli id.
5. Un `memory.supersede` in volo torna e scrive solo sui ricordi che ci sono ancora, com'erano. Se quello nuovo è stato dimenticato non scrive niente.
   La frase di uno dimenticato non parte neanche se il suo blocco è ancora nel file, perché il disco ha negato.

**Passo per passo**, e una prova per casella (`tests/memory/test_every_moment_has_its_test.py`, che le conta):

| Dove | Se ELA cade qui | Se arriva «dimentica» qui |
|---|---|---|
| la fonte aspetta | è persa | è buttata |
| mandata, e la risposta non c'è ancora | è persa, e non si rimanda | è buttata: la risposta non scrive niente |
| si scrive nei file | ogni blocco già scritto è un ricordo nato da un file, intero; quelli che mancano non nascono | il gesto aspetta; la mano nei file vince, fino all'ultimo sguardo di ELA |
| scritti, e l'esito non registrato | i ricordi ci sono, e lo stato dice da quale fonte | sono ricordi come gli altri |
| chiesto che cosa supera, e la risposta non c'è ancora | restano buoni tutti e due, e non si richiede | se è il nuovo la risposta non tocca niente; se è uno di prima, non tocca quello |
| il superato si mette da parte | è ancora in uso, o è nell'archivio: mai perso, e mai in due posti, perché l'avvio finisce di spostarlo | il gesto aspetta; la mano nei file vince, fino all'ultimo sguardo di ELA |
| «dimentica» stesso | o non è successo niente, o è tutto fatto: l'avvio finisce di toglierli | — |

### 10. Le istruzioni misurate

Passano dallo script al prodotto **parola per parola**, con l'elenco degli argomenti e delle voci, e lo script le importa da lì. Le parole per trovare
una frase già scritta (`FIND`) restano nello script: nel prodotto non le chiede nessuno, perché chi impara le scrive insieme al ricordo.

**La prova è l'impronta, e guarda la richiesta che il tool manda davvero**: per ogni testo di segreti, frasi e superare il tool gira con un fornitore
finto, e istruzioni, testo, modello, effort e uscita permessa devono essere quelli di una chiamata che l'impronta conta. L'impronta dev'essere quella del
giro vero. Per «ricordi» la dà lo script, che usa le righe del prodotto. Se cambia una parola la prova cade e dice che la misura non vale più.

| Riga | Impronta | Giro |
|---|---|---|
| segreti | `bf6fdedf3d652475` | 2027-01-01 |
| frasi | `10610408feec7b83` | 2027-01-01 |
| ricordi | `4af72dd635756d95` | 2027-01-01 |
| superare | `cd1273b042dabe26` | 2026-12-30 |

## Alternative considerate

- **Chiamare il modello dalla stanza, senza un task**: più corto, ed è la seconda porta che ADR 0058 rifiuta.
- **Le parole nel piano, e poi cancellarle**: il database non cancella, e l'audit è fatto per non farlo.
- **Una tabella della coda con il testo**: sopravvive a un riavvio, e mette le parole in un database. Una fonte persa si può ridire.
- **Riconoscere questi compiti dal loro id**, come il compito di pianificazione: vale per uno, e non in una query con un limite.
- **Buttare solo le fonti con le parole del ricordo dimenticato**: §9. Costerebbe meno alla persona, e lascerebbe tornare la stessa cosa detta con altre
  parole.
- **Cercare i vicini anche nella citazione**: era la regola 149, e cade con la strada che la chiedeva.
- **Un numero di versione scritto accanto al testo del sì**: qualcuno cambia il testo e dimentica il numero.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice, con la sezione di questo ADR a cui
guardare.

- **ADR 0018** §6 — gli argomenti che dipendono da altro hanno il loro primo caso, con la condizione che §6 poneva: si risolvono prima del Guardian. Non
  sono l'uscita di un passo di prima ma le parole dietro un id, e lo dichiara la capability, non un segnaposto nella mappa (§2).
- **ADR 0049** §6 — i task che ELA si dà da sola non sono in questi elenchi, e non sono nei conti (§1).
- **ADR 0054** §5 e §13 — un avvio non rilegge più ogni task finito: chiede al database quali hanno un passo aperto («Conseguenze»).
- **ADR 0058** §1, §5 e §6 — a chiamare il modello sono tre tool con la stessa base, e non uno (§4); la regola 62 ha una quinta porta, e un piano un
  autore in più, `ERRAND` (§1).
- **ADR 0084** §6 — la porta dei progetti resta la quarta, e dopo ce n'è un'altra (§1).
- **ADR 0087** §1, §2, §5 e §8 — lo stato dice il suo formato; la terza riga ha due parti in più, e c'è un ottavo argomento che non nasce con la cartella
  (§8); un «dimentica» butta anche ciò che ELA sta imparando, e toglie la citazione agli altri ricordi della stessa fonte (§9); fra chi guarda la memoria ci
  sono anche i tool, per una porta che prima guarda il sì (§7).

**Regole nuove**, ognuna con il suo caso negativo. La 89 è quella di §1. La 90, `ela-learns-through-named-doors`: chi può dare una fonte e chi può dare
il sì sono due elenchi chiusi, **vuoti nella 2A**. La 91, `the-memory-tools-reach-a-closed-list`: i tool della memoria importano solo ciò che la regola
nomina, e non c'è una rete, un disco, un programma né un log. La regola 85 guadagna un nome solo, quello dei tool: l'esecutore ha il port, e chi fa
camminare i compiti ha due domande, quanto pesa una fonte e che è persa.

Con questo ADR le regole di architettura diventano **novantuno**, i port **quarantacinque** e le capability **trenta**.

- **Il database cresce.** Un compito di un passo lascia 23 righe, di cui 12 nell'audit, e circa 15 KB: una frase con un ricordo che ha dei vicini ne
  lascia 46. Misurato il 2027-01-01 con gli adattatori veri e `core.echo`, che ne lascia 22: quella in più è la prenotazione. Dieci frasi e dieci
  ricordi al giorno, tutti i giorni, sono venti compiti: **circa 110 MB l'anno**; trenta compiti al giorno, circa 160. Lo ripara `M15.10`, i task che si
  possono cancellare.
- **Un avvio rileggeva ogni task finito**, 1,3 ms l'uno (ADR 0054 §13, e misurato di nuovo): trenta compiti al giorno per un anno sarebbero stati 14
  secondi in più a ogni avvio. Adesso **chiede al database quali hanno davvero un passo aperto**: uno `STEP_STARTED` senza un evento di dopo sullo
  stesso passo. È la regola con cui il motore ricava lo stato di un passo, e vale per tutti i task. Una prova mette a confronto le due risposte su
  percorsi a caso. **Misurato il 2027-01-01, su 300 compiti finiti: da 386 ms a 2.** Una finestra sugli ultimi finiti no: chiudere ciò che una caduta ha
  lasciato lo fa finire adesso, e ne resterebbe fuori uno di tre giorni fa.

### Ciò che questo ADR dichiara e non risolve

- **Un riavvio perde le fonti che aspettavano**, e con il mese pieno possono essere molte. ELA ne tiene al più venti, poi la più vecchia è persa.
- **Di una citazione che la persona ha scritto o cambiato a mano** lo stato non sa chi ha le stesse parole. Se quel ricordo lo si toglie e ELA riparte
  prima che sia dimenticato, gli altri tengono la loro.
- **La frase la scrive un modello.** La citazione prova che la persona ha detto quelle parole, e non che la frase ne segue. La vista le mostra accanto.
- **Un testo d'altri, corto e senza segni, mandato come proprio passa per detto** (M15.4 §2).
- **Una cosa detta dopo il «dimentica» è una frase nuova**, e ELA la impara.
- **La mano in un file, dopo l'ultimo sguardo di ELA**: finito di scrivere ELA riguarda tutti i file, e se la persona ha tolto qualcosa non nasce niente.
  Ciò che toglie dopo quello sguardo viene dopo la nascita: la stessa cosa resta fra i ricordi nuovi, nella vista.
- **Di una citazione tolta a un altro ricordo resta l'impronta**, con la chiave di quel ricordo: chi ha `.stato.json` e indovina la frase può sapere che
  era quella. Senza, un salvataggio vecchio disferebbe una correzione.
- **Ciò che è già partito resta al fornitore** 30 giorni; e se il fornitore rifiuta una chiamata perché è sovraccarico, ELA la ritenta con lo stesso
  testo (ADR 0020 §8), anche se intanto è arrivato un «dimentica». La risposta non insegna niente lo stesso.
- **Python non azzera la memoria di un processo**: una parola tolta può restare in una pagina finché il sistema non la riusa.
- **Una frase corretta mentre ELA sta ancora imparando da un messaggio di prima** può nascere di nuovo com'era. Non supera quella giusta (§5), e la
  vista le mostra vicine.
- **Dimenticare un ricordo nuovo non riapre quello che aveva superato**: resta nell'archivio, e la vista lo mostra.
- **Un argomento che ha creato la persona chi impara non lo conosce**: le istruzioni misurate ne nominano otto. Un ricordo così va in «altro», finché un
  riordino non lo sposta.
- **Il codice del blocco 1 sopra uno stato della 2A** lo apre, e alla prima scrittura perde i campi nuovi; i blocchi con le due parti nuove li mostra e non
  li usa. Non si perde nessuna frase.
- **Mentre impara, il Mac risulta occupato** per qualche secondo, come per una gamba di un progetto (ADR 0084 §6).
