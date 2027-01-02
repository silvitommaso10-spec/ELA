# ELA — la roadmap

**Dal 2026-11-13 questo è il solo posto dove vive l'ordine delle milestone** (decisione di Tommaso, sul
branch `docs-roadmap`). Prima l'ordine stava in [`STATO.md`](STATO.md), nelle file delle voci 5.10, 5.11 e
5.12, e nella riga «Ordine» di ogni documento in [`milestones/`](milestones/): quelle restano come storia, con
una riga datata che rimanda qui. Una frase d'ordine nuova si scrive qui, con la sua data, e in nessun altro posto.

## Come si legge

- **Le tappe sono numerate, e i numeri non scalano.** Quando una tappa finisce resta qui con il suo numero, e
  le sue milestone restano al loro posto con lo stato del loro documento. Un numero di tappa nomina sempre la
  stessa tappa.
- **Una tappa non è una fase.** La fase di una milestone è il numero prima del punto, e il suo nome glielo dà
  il [changelog](CHANGELOG.md): la regola della 4.1 di `STATO.md` sui nomi delle fasi resta com'è. Una tappa
  mette insieme milestone di fasi diverse perché servono alla stessa cosa.
- **Accanto a ogni milestone c'è lo stato del suo documento**: la prima parola della sua riga «Stato:», letta
  come la leggono `STATO.md` e il changelog. Una milestone **riservata** ha un numero e nessun documento, e
  accanto porta `riservata`.
- **La prossima è la prima voce, nell'ordine, che non è fatta.** Qui non c'è una frase «la prossima è…»: è
  una frase da rincorrere a ogni merge, e la 4.1 di `STATO.md` dice com'è invecchiata.
- **Fuori dalla fila** ci sono le milestone senza un posto: si fanno insieme ad altro, quando capita.

## Le tappe

### Tappa 1 — Le policy

*A che cosa serve:* chi usa ELA decide una volta, lui, che cosa ELA fa da sola, e le sue policy arrivano alle
azioni `HIGH`.

- `M13.14` — Implementata — Le policy di Tommaso arrivano alle azioni HIGH

### Tappa 2 — La pulizia, su un branch solo

*A che cosa serve:* la suite torna a dire il vero — i due test che a volte diventano rossi senza una causa vista, e
la disciplina della suite con i debiti che porta e la misura di dove va il suo tempo.

- `M13.13b` — Implementata — Uno scaricamento interrotto che a volte lascia il suo file a metà
- `M9.5` — Implementata — La disciplina della suite: gli skip che si accorgono di essere saltati, e i test che aspettano un evento

### Tappa 3 — Più permessi, e il PC

*A che cosa serve:* le policy arrivano al login e ai file dal browser, i file arrivano a tutto il computer, e il
browser arriva sul PC.

- `M13.15` — Implementata — Le policy di Tommaso arrivano al login e ai file dal browser
- `M13.17` — Implementata — I file di tutto il computer
- `M9.5b` — Implementata — La suite in una sessione sua: un processo che la suite ferma non fa cadere il runner
- `M13.17b` — Implementata — Un test di uno script non lancia un processo vero e non chiama un fornitore vero
- `M13.11` — In corso — Il browser sul PC: le capacità di M13.9 e M13.10 sul nodo Windows, e il verdetto che torna in busta
- `M13.10c` — Implementata — Un sì non ancora speso chiudeva la pagina tenuta fra due step
- `M13.23` — Proposta — Le sessioni guidate su un nodo: `browser.guided` e `browser.guided_as_you`, e i loro figli, sul PC

***Annotato il 2026-11-27*** (decisione 146 del branch `m13.11-il-browser-sul-pc`): **`M9.5b` viene prima della chiusura
di `M13.17b`**, sullo stesso branch. È la riparazione del runner macOS che perde la comunicazione, trovata nei giri di
diagnosi di M13.17b. Con la riparazione verde riprende la chiusura di M13.17b, e poi viene M13.11 (decisione 153).

***Annotato il 2026-12-10*** (risposta 278 della fermata C della parte terza di `M13.11`, branch `m13.11-il-browser-sul-pc`):
**`M13.23` viene subito dopo `M13.11`**: le sessioni guidate su un nodo sono la milestone dopo, perché i cinquantaquattro posti del
loro conto non stanno nel colpo solo di `M13.11`. Il revisore l'ha detto a Tommaso; se Tommaso dice di no, la riga esce con la sua data.

***Annotato il 2026-12-10*** (risposta 319 del branch `m13.11-il-browser-sul-pc`): **`M13.10c`** — un sì non ancora
speso chiudeva la pagina tenuta fra due step — è una riparazione di M13.10 dentro S4 di `M13.11`, sullo stesso branch; il titolo del
merge porta i due id uniti da «+».

***Annotato il 2026-12-23*** (decisione 363 del branch `m13.11-il-browser-sul-pc`, approvata da Tommaso): **la prossima è `M14.7`**,
prima della chiusura di `M13.11` e prima di `M13.23` — finché vale, questa riga vince sull'ordine dell'elenco qui sopra. `M13.11` aspetta la misura della domanda del nodo, rinviata al 6 gennaio (il suo
documento, «Il rinvio»), e poi la riparazione e la prova intera. **Dopo `M13.11` viene `M14.8`** (fuori dalla fila, con la rilettura del
listino), **poi `M13.23`**: rivede l'annotazione del 2026-12-10, che metteva `M13.23` subito dopo `M13.11`. Le ragioni: `M13.23` vuole il
PC, e una sessione guidata moltiplica le domande del nodo al Core, cioè proprio ciò che è da riparare; `M14.7` sta sul Mac e non ne
dipende. **Il branch di `M14.7` nasce dalla punta finale di `m13.11-il-browser-sul-pc`**, non da `main`, e il suo merge viene dopo quello
di `M13.11`.

***Annotato il 2026-12-24*** (branch `m14.7-il-lavoro-su-un-progetto`, decisioni 2 e 3 del suo blocco): tre righe, e **l'ordine non cambia**.

- **Il branch di `M14.7` è nato da `66b106a`**, la punta di quel giorno, che non è finale. Ciò che `M13.11` guadagna dal 6 gennaio entra in quel
  branch con un merge, mai con un rebase; il merge di `M14.7` viene dopo quello di `M13.11`.
- **Nessun progetto vero, per ora.** Tommaso, il 24 dicembre alle 16:27: «aspetterei a farla lavorare sul mondo vero prima gli diamo gli
  strumenti e poi l'addatiamo alla vita reale». È una scelta d'uso, non un limite del prodotto: `M14.7` si costruisce e si prova con un
  progetto finto, e il primo progetto vero aspetta `M15.4`. Se valga anche per `M16.1` lo chiede il revisore a Tommaso.
- **In conto a `M15.4`**: la vita di Tommaso — chi è, i suoi obiettivi — dentro una sessione che lavora su un progetto. `M14.7` non la porta, e
  non lascia un campo per lei.

***Annotato il 2026-12-26*** (punto 7 del blocco 1–23 del branch `m15.4-la-memoria`, una scelta d'ordine di Tommaso): **la memoria viene prima.**
Alle 19:57: «quindi mettiamo la memoria next e tutto slittiamo quello che abbiamo nominato ultimo»; alle 19:59: «va bene ela guarda lo shermo per
ultimo». Finché vale, questa riga vince sull'ordine degli elenchi, di qualunque tappa, e su ogni annotazione di prima dove dicono altro:

1. dopo `M14.7`, `M13.11` e `M14.8` viene **`M15.4`**, che ha il suo documento ed esce dalle riservate;
2. poi `M13.23`, `M16.1`, `M13.20`, `M13.7`, `M13.8`, `M13.16`;
3. poi il resto della tappa 6, e la tappa 7;
4. **per ultime, insieme e con un solo acquisto della licenza**: `M13.18`, `M13.5`, `M14.4`, `M13.19`, `M17.3`, `M17.5`, un periodo di uso
   reale, e il design, `M17.4`.

Due posti li decide ancora la chat principale; il revisore propone (decisioni 24 e 28 dello stesso branch): `M15.9`, la copia della memoria, subito dopo
`M15.4`; `M15.10`, le parole che restano, prima dell'uso vero, perché ogni giorno ne aggiunge. Il primo progetto vero non aspetta `M15.9`.

***Dal 2026-12-27*** (decisione 178 del branch `m14.7-il-lavoro-su-un-progetto`, l'ordine deciso quel giorno): **i punti 1 e 2 si leggono così, e il resto non cambia.**

1. dopo `M15.4` vengono **`M15.9`**, la copia della memoria, e **`M15.10`**, le parole che restano. Nascono sul branch `m15.4-la-memoria`: là `M15.9` ha il suo documento e
   `M15.10` la sua riga, e qui sono riservate finché quel branch non è in `main`;
2. poi `M13.20`, `M13.23`, `M16.1`, `M13.7`, `M13.8`, `M13.16`.

**`M13.18` non ha più una condizione**: la licenza si compra comunque, e il permesso si prova una volta sola, sull'eseguibile firmato. Resta fra le ultime, al punto 4.

**In conto a `M14.4`**: «ELA guarda il mio schermo e aiutami con questo», a voce. Le parole di Tommaso, il 26 dicembre alle 19:49: «per lo schermo
glielo dico io quando guardarlo a voce [...] ma se non glielo chiedo non serve che guardi schermo e non serve che impari nulla dal mio schermo».

***Annotato il 2026-12-28*** (decisioni 373–375 dello stesso branch): **`M13.11` entra in `main` In corso** — il codice sì, la misura della
domanda del nodo e la prova a mano sul PC no —, per decisione di Tommaso: la prova si fa dopo, da `main`, il 6 gennaio 2027 o il primo giorno
con il PC, e non ferma il lavoro. Rivede l'annotazione del 2026-12-23, che voleva prima la misura, la riparazione e la prova.
**`M13.10c` è fatta.** L'ordine non cambia; se `M13.23`, che moltiplica le domande del PC al Mac, debba aspettare la prova è da decidere.

***Annotato il 2026-12-29*** (risposta 241 del branch `m14.7-il-lavoro-su-un-progetto`): **`M14.7` è fatta**, con `M14.3b` e `M14.3c`, e con ADR 0083, 0084 e 0085 Accettate.
L'ordine non cambia.

***Annotato il 2027-01-01*** (decisione 166 del branch `m15.4-la-memoria`, una decisione di Tommaso): **i progetti veri vengono dopo tutte le milestone
in fila.** Alle 18:58: «no prima di questi progetti veri si finisce ela». Cambia l'annotazione del 2026-12-24, che faceva aspettare il primo progetto
vero solo fino a `M15.4`.

- **In fila vuol dire fino al design compreso**, `M17.4`. La tappa 9 non ne fa parte.
- **L'ordine delle milestone non cambia.** `M16.1` resta al suo posto, ed è la risposta alla domanda del 24 dicembre: il codice di ELA è ELA, non un
  progetto vero.
- **Il periodo di uso reale prima di `M17.4` resta**: è usare ELA ogni giorno, non farle fare un progetto.
- **«Il primo progetto vero non aspetta `M15.9`»**, scritto il 2026-12-26, **non vale più.**

***Annotato il 2027-01-01*** (decisioni 163 e 165 dello stesso branch): **`M15.4` è In corso, ed entra in `main` così** — il primo dei suoi quattro
blocchi: la persona scrive nei file, cerca, corregge e fa dimenticare, e ELA per adesso non li guarda. I blocchi 2, 3 e 4 no: la 2A nasce su un branch
suo, dalla punta che entra in `main`. L'ordine non cambia.

### Tappa 4 — ELA lavora sul codice

*A che cosa serve:* ELA lavora su un progetto con una sessione di Claude Code, e poi sul proprio codice, quando
glielo si chiede; il diff si approva, e il merge non lo fa mai ELA.

- `M14.7` — Implementata — Il lavoro su un progetto: una sessione di Claude Code in un worktree, e il diff che si approva prima del branch
- `M16.1` — riservata — ELA ripara il proprio codice su richiesta

### Tappa 5 — ELA usa il computer

*A che cosa serve:* mouse, tastiera e schermo sotto il Guardian, il modello che li guida, il terminale su un
nodo, il file che vive su una macchina, e il terminale sotto le policy.

- `M13.20` — riservata — I programmi che ELA lancia, fra i suoi posti
- `M13.18` — riservata — L'eseguibile firmato
- `M13.5` — Proposta — Computer control: il muro dichiarato prima di cominciare
- `M14.4` — Proposta — Il computer guidato dal modello: lo schermo, con il meccanismo di M14.3
- `M13.19` — riservata — Mouse e tastiera sul PC
- `M13.7` — Proposta — Il terminale su un nodo: il Job Object, e `argv` che su Windows diventa una stringa
- `M13.8` — Proposta — Un file che vive su una macchina: quale disco, e chi lo dice
- `M13.16` — Proposta — Il terminale sotto le policy di Tommaso, con un confine dimostrato

`M13.18` si apre in questa tappa **solo se il grant TCC di `M13.5` non tiene**: è la condizione d'ingresso di
`M13.5`, e la regola della 5.11 di `STATO.md`, «Chi apre la milestone dell'eseguibile firmato». Se il grant
tiene, il numero resta riservato, e la regola resta la stessa: la apre la prima milestone che ci sbatte contro.
`M17.3`, nella tappa 8, la vuole prima di sé (il suo documento, «Ordine»).
***Dal 2026-12-27*** (decisione 178 del branch `m14.7-il-lavoro-su-un-progetto`): **la condizione cade.** `M13.18` si fa comunque, e il grant di `M13.5` si prova una volta sola,
sull'eseguibile firmato.

***Annotato il 2026-11-19*** (risposta 57 della review di M13.17): **`M13.20` è la prima voce della tappa**, riservata.
La tappa 5 è quella in cui ELA comincia a lanciare e guidare i programmi del computer, e la dichiarazione a mondo chiuso
di ciò che ELA lancia costa meno prima che i lanciatori aumentino.

### Tappa 6 — ELA con iniziativa

*A che cosa serve:* ELA riparte da ciò che le è già riuscito, sa che cosa succede nella giornata, ricorda, e parla
per prima: la sua domanda trova chi la usa dove sta, e quando serve lo chiama.

- `M15.2` — Proposta — Le skill: un lavoro già riuscito, salvato con il suo verifier, da cui il Planner riparte
- `M14.5` — Proposta — Il contesto nel Planner: che cosa ELA sa della giornata, nel prompt che scrive un piano
- `M15.4` — In corso — La memoria: ELA ricorda chi la usa, in file che si possono leggere e correggere
- `M15.9` — Proposta — La copia della memoria e il recupero
- `M15.10` — riservata — Le parole che restano: l'audit senza parole, e i task che si possono cancellare
- `M12.7` — riservata — ELA continua dal PC quando il Mac è spento
- `M15.5` — riservata — La proattività
- `M15.6` — riservata — La domanda trova chi la usa dove sta
- `M15.7` — riservata — Le chiamate
- `M15.1` — riservata — La wake word
- `M15.8` — riservata — Le voci che ELA conosce
- `M15.3` — Proposta — ELA conosce il nome di chi la usa

***Annotato il 2026-12-27*** (decisione 194 del branch `m14.7-il-lavoro-su-un-progetto`): si registra, riservata, **`M12.7`**, e viene prima di `M15.5`. Alla domanda se un giorno ELA debba continuare quando
il Mac è spento Tommaso ha risposto, il 27 dicembre alle 15:50: «si voglio che continui». `M15.9` ne tiene conto e non la costruisce.

### Tappa 7 — ELA si migliora

*A che cosa serve:* ELA si accorge dei propri errori e propone come ripararli; una modifica si prova su una copia,
si confronta con la versione di prima, e si torna indietro. Il sì e il merge restano di chi la usa.

- `M16.2` — riservata — ELA si accorge dei propri errori, e propone
- `M16.3` — riservata — La copia di prova, il confronto e il ritorno alla versione prima

### Tappa 8 — Design e uso reale

*A che cosa serve:* ELA sullo schermo senza la dashboard aperta e una vista per ogni task; poi un periodo in cui
ELA si usa davvero, e il redesign con ciò che, usandola, non piace.

- `M17.3` — Proposta — La presenza desktop: ELA sullo schermo senza la dashboard aperta
- `M17.5` — Proposta — Il Task Center: ogni task, vivo o finito, in una vista sua
- Un periodo di uso reale di ELA. Non è una milestone: è l'ingresso di `M17.4`, insieme all'elenco di ciò che
  a Tommaso non piace (il suo documento, «Ordine»).
- `M17.4` — Proposta — Il passaggio di design del Command Center: le viste tutte insieme, quando guardarle non basta più

### Tappa 9 — Oltre il core

*A che cosa serve:* ciò che viene dopo il core, **senza un numero e senza un ordine fra loro**. Nessuna di queste
è una milestone, e il giorno in cui una lo diventa prende un numero e la sua riga fra le riservate.

- **Ricerca, studio e creatività** (§40, §42, §43). Dopo le skill di `M15.2` si decide se sono skill o milestone.
- **I pagamenti.**
- **Commerce.**
- **ELA Finanza.**
- **Un'ELA per persona.**

Ciò che Tommaso ne ha detto finora — Commerce, ELA Finanza, un'ELA per ognuno installata e impostata da lui — è
nella 4.3 di [`STATO.md`](STATO.md), «Oltre le fasi in fila».

## Fuori dalla fila

Da fare insieme ad altro, quando capita. Una condizione d'ingresso, dove c'è, sta nel documento.

***Dal 2026-11-17*** (decisioni 56 e 57 della review delle tre SPEC di `m9.5-la-pulizia-della-suite`): **`M13.4g`
esce dalla tappa 2** — nelle due serie della sua misura la causa non si è vista —, e **si riapre quando il suo test torna
rosso in un giro**: quel giro, con il log della suite (`tests/suite_log.py`, il passo della CI che lo porta via), è la
misura. **`M9.8`**, nata dal taglio di M9.5, **passa davanti se uno dei suoi test torna rosso in un giro**, con la
regola di `M13.13b`.

***Annotato il 2026-11-17*** (decisione 69 della review di M13.15, una scelta d'ordine di Tommaso): uno dei test di
`M9.8`, `test_a_page_that_is_still_arriving_is_waited_for_before_it_is_asked_about`, è stato rosso in un giro di `make
check` a `4e4adc5`, alla riga 293 — il lancio del browser del profilo —, **prima** dell'attesa che M9.8 eredita (riga
298). **M9.8 non passa davanti per questo rosso**, che è di **`M13.9d`**; passa davanti quando uno dei suoi test è rosso
per l'attesa che eredita. **`M13.9d`** passa davanti al prossimo rosso di un test che lancia il browser del profilo per
un lancio non arrivato: quel giro, con il log della suite, è la misura.

***Annotato il 2026-11-18*** (decisione 75 della review di M13.15, una scelta d'ordine di Tommaso): **`M13.9d` passa
davanti, su `m13.15-le-policy-al-login-e-ai-file`**, prima che la prova a mano di M13.15 si rifaccia. È venuto prima del
rosso di un test un caso del prodotto, sull'ELA vera: la prova del 2026-11-17 a `3256e4b` si è appesa al passo 3. Il
browser del profilo è caduto 1,28 s dopo il lancio, e lo step non è più finito. La SPEC è in
[`M13.9d.md`](milestones/M13.9d.md).

***Annotato il 2026-11-18*** (risposta 90 della review della SPEC di M13.9d): **M13.9d si chiude con la parte del
prodotto**, una chiusura del browser ha un limite. **Il rosso di `make check` a `4e4adc5`** — un lancio del browser del
profilo non arrivato in 180 s, in un test — **è ridichiarato in `M13.9e`**, Proposta, fuori dalla fila: si riapre al
prossimo rosso di un test che lancia il browser del profilo per un lancio non arrivato, e quel giro, con il log della
suite, è la misura.

***Annotato il 2026-11-18*** (decisione 103 della review della fermata di M13.9d a `5082459`): **il crash della prova
del 2026-11-17 è un difetto di `browser.download_as_you`**, che c'è da M13.13 — dal terzo scaricamento con il browser del
profilo sullo stesso profilo, Chrome for Testing cade al gesto —, ed è registrato in **`M13.13c`**, su
`m13.15-le-policy-al-login-e-ai-file`. **La prova a mano di M13.15 non può passare prima di M13.13c**; la sua SPEC si
scrive su quel branch dopo la misura che ne isola l'innesco (decisioni 104 e 105). M13.9d si chiude con ciò che ha
fatto, e ADR 0071 e ADR 0072 restano Proposta fino alla prova.

***Annotato il 2026-11-18*** (ultimo blocco di `m13.15-le-policy-al-login-e-ai-file`, decisioni 128 e 130): **M13.15,
M13.9d e M13.13c sono fatte**, con la prova a mano della sezione 34 passata a `fe776f4`, e ADR 0071, 0072 e 0073
Accettate. **`M13.9e` resta Proposta, fuori dalla fila.** **`M13.17` è la prossima**: il suo documento nasce ora, ed esce
dalle riservate. **`M13.14b`** è una riparazione di M13.14 trovata dopo la prova, fuori dalla fila.

***Annotato il 2026-12-01*** (decisione 191 del branch `m13.11-il-browser-sul-pc`, alla chiusura di `M13.17b`): si
registrano fuori dalla fila **`M7.1b`** — ciò che il recinto del socket di M13.17b lascia fuori, la sua risposta 34 — e
**`M13.9f`** — i due rischi del censimento della sua 94, che la decisione 104 manda a registrare, e il rosso della sua
risposta 107.

***Annotato il 2026-12-02*** (decisione 6 (a) del branch `docs-rilettura-di-dicembre`): si registra fuori dalla fila
**`M13.3b`** — due merge in `main`, `ff39fc7` e `bf5cc32`, hanno un titolo che non comincia con «Merge», e
`tests/docs/test_changelog.py` non ne legge la testa. Nessun danno: le loro milestone sono Implementate.

***Annotato il 2026-12-02*** (risposta 26 del branch `riparazioni-piccole-di-dicembre`): **`M13.9e` è riaperta**, dal
giro 46804873994 della CI di `main` a `c54ea19` — un lancio del browser del profilo non arrivato in un test, sul job
macOS, con il log della suite. **La sua sessione viene dopo `riparazioni-piccole-di-dicembre`, prima della parte seconda
di `M13.11`.** I fatti del giro sono nel suo documento, [`M13.9e.md`](milestones/M13.9e.md).

***Annotato il 2026-12-02*** (decisione 40 del branch `riparazioni-piccole-di-dicembre`): **`M13.3b`, `M10.3b`,
`M13.14b`, `M14.1c` e `M7.1b` sono fatte**, con la prova a mano del branch passata a `3386bd0`, e ADR 0077 e ADR 0078
Accettate. **`M13.9e` resta Proposta**, riaperta, fuori dalla fila.

***Annotato il 2026-12-03*** (risposte 15 e 20 e decisione 24 del branch `m13.9e-il-lancio-non-arrivato`): **`M13.9e` ha la
sua SPEC** — due occorrenze, 1 su 124 job macOS arrivati in fondo ai test e 1 su 56 giri di `make check` del Mac —, e
**resta Proposta finché la causa non è misurata**. Lo strumento che fa dire al prossimo rosso dove il lancio si è fermato è
**`M9.9`**, fuori dalla fila, su quel branch; il giro di diagnosi è di `M13.9e`.

***Annotato il 2026-12-03*** (risposta 21 e decisione 25 dello stesso branch): **`M13.4g` è riaperta**, dal giro 47105940335
della CI di `main` a `df97770` — il suo test rosso sul job macOS, con il log della suite. **La sua sessione viene dopo quel
branch.** I fatti del giro sono nel suo documento, [`M13.4g.md`](milestones/M13.4g.md).

***Annotato il 2026-12-04*** (decisione 46 dello stesso branch, una scelta d'ordine di Tommaso): **la sessione di `M13.4g` viene
dopo la parte seconda di `M13.11`.** Completa l'annotazione del 2026-12-03, che la metteva dopo quel branch e non diceva dove
stava rispetto a `M13.11`. Se il suo test cade prima di allora non si rilancia: è un'occorrenza sua, e chi la vede la scrive nel
suo documento.

***Annotato il 2026-12-08*** (decisione 75 dell'ultimo blocco del branch `m13.9e-il-lancio-non-arrivato`): **`M9.9` è
fatta**, lo strumento che fa dire a un lancio non arrivato dove si è fermato. **`M13.9e` resta Proposta**: il suo giro di
diagnosi, 47894955355, non ha incontrato il caso in 12 317 lanci del browser del profilo — la riga 4 della sua regola —, e
lo strumento resta acceso nei giri normali della CI, ad aspettarlo. **`M13.4g` ha occorrenze nuove** in quel giro, scritte
nel suo documento. L'ordine resta quello scritto il 2026-12-04.

***Annotato il 2026-12-08*** (risposta 225 della fermata A della parte seconda di `M13.11`, branch
`m13.11-il-browser-sul-pc`): si registra fuori dalla fila **`M13.13d`** — il test del criterio 15 di `M13.13` confronta id di
capability con nomi di tool, e non può diventare rosso. **Si ripara su quel branch**, nel primo commit di codice dello strato S1
di `M13.11`, prima del codice che cambia ciò che viaggia.

***Annotato il 2026-12-09*** (risposta 244 della fermata B della parte seconda di `M13.11`, branch
`m13.11-il-browser-sul-pc`): si registra fuori dalla fila **`M13.13e`** — il file del browser lasciato quando la posa di uno
scaricamento trova il tetto delle attese del disco (ADR 0074 §7). Era in conto a `M13.11` dall'annotazione del 2026-11-19, e
`M13.11` non tocca la posa. **Non si ripara su quel branch**: ha un branch suo, quando viene. E dalla risposta 242, decisione del
revisore in attesa del sì di Tommaso: **una pagina tenuta su un nodo fra due step esce da `M13.11`** e va in conto a `M13.8`, che
ha la stessa domanda — una cosa che vive su una macchina —; nessun numero nuovo.

***Annotato il 2026-12-09*** (decisioni 267–271 della parte terza di `M13.11`, branch `m13.11-il-browser-sul-pc`, dalle decisioni
di Tommaso del 9 dicembre): **alla 242 Tommaso ha detto no**, e la pagina tenuta su un nodo fra due step **torna in `M13.11`**, ultimo
strato; non è più in conto a `M13.8`. **`M13.11` si fa in un colpo solo**: la SPEC intera, poi il codice di tutti gli strati in una
sessione, una prova a mano, il merge.
Si registrano fuori dalla fila **`M13.21`** — il vault sul PC: lo strato S3 di `M13.11` esce, perché sul PC le sessioni stanno nel
profilo di ELA (decisione 267 (g)) — e **`M13.22`** — Chrome vero sul Mac: `M13.11` lo porta sul PC, e il Mac non cambia (267 (j)).

***Annotato il 2026-12-10*** (risposta 282 (d) della fermata C della parte terza di `M13.11`): si registra fuori dalla fila
**`M13.24`** — uno step su un nodo che sparisce: il task che nessuno sveglia. È il difetto generale di ogni step su un nodo, non della
pagina tenuta di `M13.11`, e nessuna milestone lo aveva.

***Annotato il 2026-12-23*** (decisione 366 del branch `m13.11-il-browser-sul-pc`): si registra fuori dalla fila **`M14.8`** — ELA passa a
Opus 5.6 e Sonnet 5.6, perché Tommaso vuole che ELA usi sempre i modelli nuovi. **Si fa insieme alla prossima rilettura del listino, entro
il 2027-01-21, dopo il merge di `M13.11`, da `main`**; se `M13.11` quel giorno non è in `main`, la rilettura si fa da sola su un branch
`docs-`, e `M14.8` viene dopo.
***Annotato il 2026-12-25*** (decisione 74 del branch `m14.7-il-lavoro-su-un-progetto`): su quel branch il lock passa a un Claude Code che conosce i
5.6, per le sole sessioni. Il listino e le rotte di ELA restano a `M14.8`, e il suo posto non cambia.

***Annotato il 2026-12-24*** (decisione 57 del branch `m14.7-il-lavoro-su-un-progetto`): si registra fuori dalla fila **`M14.3b`** — la
condizione «la sessione è chiusa» di `M14.3` non può fallire in produzione. **Si ripara su quel branch**, nel primo blocco di codice di
`M14.7`, con il rosso prima; il titolo del merge porta i due id uniti da «+».
***Annotato il 2026-12-26*** (decisione 88 dello stesso branch): si registra fuori dalla fila **`M14.3c`** — gli errori che Claude Code scrive in una sessione guidata
finiscono sul terminale di ELA. **Si ripara lì**, nei primi commit di codice del secondo blocco; i tre id stanno nel titolo.

***Annotato il 2026-12-27*** (decisione 178 dello stesso branch): si registra fuori dalla fila, riservata, **`M9.10`** — la CI in due pezzi. Su macOS il passo `make check` è arrivato a
37 minuti su 50, e `M15.4` porta circa ventisettemila righe di test: **si fa prima di quel codice.**
***Annotato il 2026-12-29*** (risposta 231 dello stesso branch): il 27 dicembre quel passo è stato tagliato a 50 minuti, e il 28 ne è durato quasi 44. Il limite è **55, fino a `M9.10`**.

***Annotato il 2026-12-27*** (branch `m9.10-la-ci-in-due-pezzi`): **`M9.10` non è più solo riservata**, ha il suo documento,
[`M9.10`](milestones/M9.10.md), Proposta. Il suo posto non cambia.
***Annotato il 2026-12-30*** (decisione 53 dello stesso branch): **`M9.10` è In corso, con le sole sei riparazioni della suite.** I due pezzi e il verdetto aspettano il revisore: dal 29 dicembre il Mac di
GitHub non decide più il merge.
***Annotato il 2026-12-30*** (decisioni 108, 109 e 115 dello stesso branch): **`M9.10` è Implementata, e i due pezzi non sono suoi.** Porta le sei riparazioni, e il suo titolo adesso dice quello. Se i due pezzi servano lo dice la regola dei
minuti del suo documento, letta su ubuntu: da 22 minuti riportati in su diventano una milestone loro, con un numero nuovo. Il limite del passo resta 55 finché non lo cambia la sua stessa regola.
***Annotato il 2026-12-30*** (decisione 66 dello stesso branch): si registra fuori dalla fila **`M14.7b`** — sei prove dei recinti di `M14.7` cadevano per il nome di una cartella e per una nota di un altro
programma. **Fatta lì**, in due file di prove e nel loro aiuto; il titolo del merge porta i due id uniti da «+».

***Annotato il 2026-12-30*** (decisioni 76 e 82 del branch `m9.12-le-attese-nuove`): **la SPEC di `M9.12` è scritta, e resta Proposta.** Sta sopra `M9.10`, ed entra dopo di lei. ~~Propone che il suo codice
venga dopo `M15.4`.~~ Il costo dei test di M13.9 è misurato, ed è sotto la soglia: il debito resta aperto finché non lo salda il suo ADR. L'ordine non cambia.
***Corretta lo stesso giorno*** (decisione 101): la SPEC è approvata, e l'ordine l'ha deciso la sessione principale. `M9.10` entra in `main`, il blocco 1 di `M15.4` fa il suo push, poi si scrive il codice di `M9.12`,
prima dei blocchi 2–4 di `M15.4`.
***Annotato il 2027-01-01*** (decisione 120 dello stesso branch): **l'ordine è cambiato**, e l'ha deciso la sessione principale. `M9.10` è in `main`; il codice di `M9.12` si scrive adesso, mentre `M15.4` prende `main` e fa il suo
`make check`. Se lo vogliono tutte e due, passa prima `M15.4`.
***Annotato il 2027-01-01*** (decisione 129 dello stesso branch): **`M9.12` è In corso.** Il codice è scritto, con ADR 0097 Proposta, che paga i due debiti di ADR 0094: la regola delle attese nuove e il costo dei test
di M13.9. Diventa Implementata dopo `make check`, quando la quota è riletta. L'ordine non cambia.
***Annotato il 2027-01-01*** (decisione 157 dello stesso branch): **`M9.12` è Implementata**, con ADR 0097 Accettata. La quota dei test di M13.9 è riletta nel `make check` finale, e resta sotto la soglia.

***Annotato il 2027-01-01*** (decisioni 156 e 157 dello stesso branch, dalla sessione principale): **`M13.4g` parte subito dopo `M9.12`, sul suo branch.** Il suo test è rosso sul job macOS di `main` a `c00e33a`, giro 53159355840, e
un macOS rosso si ripara subito (Tommaso, 29 dicembre 2026). Completa l'annotazione del 2026-12-04, che la metteva dopo la parte seconda di `M13.11`: quella parte è in `main`, a `59451a2`. **`M14.1e` e `M7.1c` vengono dopo di lei.**

***Annotato il 2027-01-01*** (decisioni 169-185 del branch `m13.4g-il-click-che-apre-unaltra-pagina`): **`M13.4g` è In corso.** Il codice è scritto, con ADR 0098 Proposta: il tempo di chi aspetta finisce con la risposta, non con la chiusura della pagina; e la
fermata di ELA finisce al primo segnale anche con una chiusura in corso. Diventa Implementata dopo `make check`. **Si registra fuori dalla fila `M14.7c`** — il tempo della domanda del campanello comprende il saluto, e una risposta pagata può diventare «non
ha risposto» —, e **va con `M14.1e` e `M7.1c`, subito dopo `M13.4g`**.

***Annotato il 2027-01-01*** (decisioni 188 e 192 dello stesso branch): si registra fuori dalla fila **`M13.9g`** — con una richiesta in volo che non finisce ELA non esce, nemmeno al secondo segnale —, e **viene subito dopo `M14.1e`, `M7.1c` e `M14.7c`**.

***Annotato il 2027-01-01*** (decisioni 196 e 221 dello stesso branch): si registra fuori dalla fila **`M13.13f`** — se il disco non lascia togliere uno scaricamento andato male il file resta, e lo step dice che è stato tolto —, e **viene subito dopo `M13.9g`**.

***Annotato il 2027-01-02*** (decisioni 13-25 del branch `m14.1e-perche-pesata-sulla-finestra`): **`M14.1e` è In corso**, con la SPEC approvata. Si registra fuori dalla fila **`M8.2b`** — la riga di comando stampa una ragione com'è, e
un carattere che comanda il terminale ci arriva crudo —, e **viene dopo `M13.13f`**.

***Annotato di nuovo il 2027-01-02*** (decisioni 26-31 dello stesso branch): **`M14.1e` è Implementata**. ADR 0091 resta Proposta: aspetta la chiamata dal PC e `M7.1c`.

***Annotato il 2027-01-01*** (decisioni 203-205 dello stesso branch, dalla sessione principale): si registra fuori dalla fila **`M9.13`**, e si fa subito, su questo branch. Il job macOS è rosso alla punta del blocco 1 di `M15.4`, a `0664eaa`,
giro 53188532930: il browser del profilo ci ha messo fino a 22,5 secondi a partire, e due prove ne aspettavano 20 e 6. **Il blocco 1 di `M15.4`, `M13.4g` e `M9.13` entrano in `main` con un push solo e un merge solo.**

***Annotato il 2027-01-01*** (decisioni 200 e 212 dello stesso branch): **`M13.4g` e `M9.13` sono Implementate**, con ADR 0098 Accettata.

***Annotato il 2027-01-02*** (decisioni 234-240 dello stesso branch): il primo push, a `88e994c`, è verde su ubuntu e su windows e **rosso su macOS, per una prova** (giro 53217929547): dava due secondi a una chiusura sana. La riparazione è qui, in `tests/` e `docs/`, e chiede un secondo push. Il merge resta uno.

***Annotato il 2027-01-02*** (branch `m9.14-la-guardia-e-il-ps-che-esce`, blocco 1-10 della sessione principale): si registra fuori dalla fila **`M9.14`** — la guardia delle prove del browser conta un `ps` che sta finendo, e la prova
dopo cade senza cominciare; trovata dal primo `make check` di `M14.1e` —, e **viene dopo `M13.13f`**. Ha un branch suo, e la SPEC. Solo `tests/` e `docs/`.

***Annotato di nuovo il 2027-01-02*** (decisioni 11-29 dello stesso branch): **`M9.14` è Implementata**. Nessun ADR suo, nessuna prova a mano.

***Annotato il 2026-12-27*** (decisioni 192 e 194 dello stesso branch): **`M9.8` passa davanti**, per la regola scritta qui sopra: uno dei suoi test è rosso per l'attesa che eredita. È
`test_a_browser_ela_did_not_start_is_told_once_too`, in `tests/infrastructure/machine/test_account_window.py`, nel giro 52134186879 della CI, a `3e740c6`, sul job macOS: aspetta 0,2 secondi fissi, e se
`ps` ci mette di più il controllo arriva prima del segnale, com'è riprodotto sul Mac. **Si fa in una sessione e su un branch suoi, dopo il codice del branch `m4.3b-un-si-che-scade` e prima del merge di `M14.7`**, che prende `main` con lei dentro. Sul branch di `M14.7` non si ripara niente.

***Annotato il 2026-12-27*** (decisioni 193 e 194 dello stesso branch): si registra fuori dalla fila, riservata, **`M9.11`** — ELA che si spegne nell'istante in cui lancia un programma può non finire di chiudersi. **Letto nel codice, non provato in ELA.**
Si è visto nello stesso giro: dopo il rosso il processo della suite è rimasto appeso, e il limite di 50 minuti ha tagliato il passo. È un difetto noto di CPython, gh-103847, che il revisore dà riparato il 2025-11-13 in 3.13 e successive e non in 3.12, che
ELA usa (`.python-version`). **Misurato il 2026-12-27**, con la sola libreria standard e ventisette casi per versione: 3.12.14 resta appeso ogni volta che si annulla tutto da uno a tre giri del ciclo dopo il lancio, nove casi su nove, e mai negli
altri; 3.13.15 e 3.14.7 mai. In quelle due c'è anche una riscrittura più recente dello stesso punto, gh-119710: che la prima riparazione basti da sola non è misurato.

***Annotato il 2026-12-27*** (decisione 194 dello stesso branch): si registra fuori dalla fila, riservata, **`M14.3d`** — una frase che comincia con un comando di Claude Code, come «/clear», non fa partire nessuna chiamata, e la sessione guidata finisce
«riuscita». L'ha trovata la sessione del branch `m14.1d-il-caso-peggiore-vero`, nel suo `riepilogo-2.txt`.

***Annotato il 2026-12-27*** (branch `m14.1d-il-caso-peggiore-vero`, blocco 1–21 del revisore): si registra fuori dalla fila
**`M14.1d`** — il caso peggiore di una chiamata, prenotato sulla finestra intera e tenuto fermo fino a fine mese se l'esito non si
sa. **Viene dopo la milestone che porta Opus 5.6 e Sonnet 5.6**, che vive sul branch `m14.8-opus-5.6-e-sonnet-5.6` e il cui documento
qui non c'è ancora, **e prima del blocco 2 di `M15.4`**.

***Annotato il 2026-12-27*** (decisione 31 dello stesso branch): si registra fuori dalla fila **`M13.12b`** — cinque commenti di `src/`
che nominano chi ha scritto ELA, trovati dal revisore —. Qui c'è solo il documento: le parole si cambiano con il codice.

***Annotato il 2026-12-27*** (decisione 1 del branch `m9.8-le-attese`): **`M9.8` passa davanti**, perché due dei
suoi test sono stati rossi per l'attesa che eredita — la regola del 2026-11-17, qui sopra —, tutti e due su macOS: nel giro
48687338529, a `026ab69`, e nel giro 52134186879, a `3e740c6`, dove il test è rimasto appeso fino al limite del job. Quando si
scrive il codice lo dice il suo documento.
**Si registra fuori dalla fila `M9.12`**: la regola per le attese nuove, le letture dell'uscita prima dello stato e il costo dei
test di M13.9. Si apre quando `M13.11` e `M14.7` sono in `main`.

***Annotato il 2026-12-27*** (decisioni 7 e 16 del branch `m4.3b-un-si-che-scade`): si registra fuori dalla fila **`M4.3b`** — l'ora di
un sì comincia quando lo step riparte e non dalla risposta, e un sì lasciato in coda vale anche dopo giorni. Tommaso, quel giorno: quando
un sì è scaduto prima di essere usato, ELA glielo richiede. **In conto a `M16.2` e all'ELA per amici e parenti**: un sì non è legato al
modello che la sua domanda nominava. `M4.3b` lo lega solo per le sessioni guidate del browser.

***Annotato il 2026-12-28*** (decisione 43 dello stesso branch): **`M4.3b` è fatta**, con la prova a mano passata a `3c9735e`, e ADR 0090
Accettata. **Resta in conto a `M16.2` e all'ELA per amici e parenti** ogni altro sì, che non è legato al modello che la sua domanda nominava.
L'ordine non cambia.

***Annotato il 2026-12-28*** (risposta 52 del branch `m9.8-le-attese`): **`M9.8` è fatta**, con ADR 0094 Accettata: le ventidue attese
aspettano un evento, e un test della finestra che cade finisce e dice perché. **Ciò che non paga dei due debiti che aveva a carico è di
`M9.12`**, che si apre quando `M13.11` e `M14.7` sono in `main`. L'ordine non cambia.

***Annotato il 2026-12-28*** (decisioni 398 e 400 del branch `m13.11-il-browser-sul-pc`): si registra fuori dalla fila **`M13.2b`**, ed è fatta su quel branch, con
commit suoi: il job macOS di `M13.11` è caduto su un difetto del lanciatore del terminale, che c'è anche in `main`. **`M13.11` aspettava lei.** Il titolo del merge porta i tre id.
**Una parte del difetto dei lanci annullati, che il branch `m14.7-il-lavoro-su-un-progetto` ha riservato con la sua decisione 193, è pagata qui**: il
lanciatore del terminale, annullato mentre il comando parte. **Non sono pagati** un ciclo di asyncio chiuso a forza, e gli altri lanci di `src/`, che hanno la stessa
forma con un figlio solo. La riga di quella riserva non è ancora in questo file: lo dirà quando il suo branch prende `main`. ***C'è dal 2026-12-28***: è `M9.11`, qui sotto, e dice che cosa è pagato e che cosa resta.

***Annotato il 2026-12-28*** (decisione 43 del branch `m14.8-opus-5.6-e-sonnet-5.6`): si registra fuori dalla fila, e **si fa subito, su
quel branch, `M9.8b`** — due programmi dei test perdono un segnale che arriva un istante prima del loro sonno. La CI di `main` a `02a0918`
è rossa su ubuntu per un test della finestra, e questa è la spiegazione migliore. Solo in `tests/`. L'ordine non cambia.

***Annotato il 2026-12-28*** (decisioni 47–50 dello stesso branch): **`M14.8` è In corso, ed entra in `main` così** — il codice dopo la parte
del Mac della prova, i passi 1–4; la chiamata dal PC no —, per decisione di Tommaso: la chiamata si fa dopo, da `main`, dal 6 gennaio 2027, e
fino ad allora sul PC ELA resta spenta. La rilettura del listino, che l'annotazione del 2026-12-23 metteva insieme a lei, è fatta. **`M9.8b`
è fatta.** L'ordine non cambia.

***Annotato il 2026-12-29*** (decisioni 58–60 dello stesso branch): **la parte del Mac della prova di `M14.8` è passata** quel giorno, a
`52c214d`. **`M14.8` resta In corso**: manca la chiamata dal PC, da `main`, dal 6 gennaio 2027. L'ordine non cambia.

***Annotato il 2026-12-30*** (decisioni 66–71 del branch `m14.1d-il-caso-peggiore-vero`): **la parte del Mac della prova di `M14.1d` è passata** quel
giorno, a `061ca12`. **`M14.1d` resta In corso, ed entra in `main` così**: manca la chiamata dal PC, da `main`, dal 6 gennaio 2027. **Si registrano
fuori dalla fila `M14.1e`** — una sessione che si ferma perché ELA non conosce la forma di una chiamata non dice perché — **e `M7.1c`** — la chiave del
modello va all'indirizzo che una variabile dell'ambiente dice —, decisa dalla chat principale quel giorno. **Si fanno insieme, su un branch solo, dopo
il merge di `M14.1d` e prima che ADR 0091 diventi Accettata.** L'ordine non cambia.
***Corretto il 2027-01-02*** (punto 9 del blocco del revisore, sul branch `m14.1e-perche-pesata-sulla-finestra`): **non più su un branch solo.** Per regola di
Tommaso una milestone ha una sessione, una chat e un branch suoi: `M14.1e` e `M7.1c` sono due. Vengono sempre prima che ADR 0091 diventi Accettata.

- `M4.3b` — Implementata — Un sì che scade davvero
- `M7.1b` — Implementata — Un test senza uno script sulla pila può aprire un socket verso il mondo
- `M7.1c` — Proposta — La chiave va solo all'indirizzo di Anthropic
- `M8.2b` — Proposta — Una ragione arriva al terminale senza caratteri che lo comandano
- `M9.2` — Proposta — Le liste che restano scritte a mano
- `M9.7` — Proposta — Ogni blocco della guida che mostra un'uscita della CLI è confrontato con la CLI
- `M9.8` — Implementata — Le attese che nessun elenco conosceva
- `M9.8b` — Implementata — Un segnale che arriva un istante prima del sonno si perde
- `M9.9` — Implementata — Il log dei lanci: un lancio del browser che non arriva dice dove si è fermato
- `M9.10` — Implementata — La suite non rifà lo stesso lavoro a ogni prova
- `M9.11` — riservata — ELA che si spegne mentre lancia un programma può non finire di chiudersi
- `M9.12` — Implementata — La regola delle attese nuove, le letture dell'uscita, e il costo dei test di M13.9
- `M9.13` — Implementata — Le attese che comprendono il lancio di un browser, e la fotografia di uno che non risponde
- `M9.14` — Implementata — La guardia delle prove non conta un `ps` che sta uscendo
- `M10.3b` — Implementata — Una riga che `ela init` scrive, tolto il `#`, ferma l'avvio
- `M13.2b` — Implementata — Un comando annullato mentre parte non lascia vivo niente
- `M13.3b` — Implementata — Un merge in main il cui titolo non comincia con Merge: il test non lo vede
- `M13.4d` — Proposta — Lo shell del browser vuoto gira senza il sandbox di Chromium
- `M13.4g` — Implementata — Il click che apre un'altra pagina, con il browser del profilo: un'azione che a volte non dice la sua pagina
- `M13.6` — Proposta — Spostare un lavoro già in corso: il ripiazzamento, quando due capability sanno dichiararsi ripetibili
- `M13.9d` — Implementata — Un lancio del browser del profilo che a volte non arriva
- `M13.9e` — Proposta — Un lancio del browser del profilo che in un test, una volta, non è arrivato
- `M13.9f` — Proposta — Un test che manda un segnale a un pid letto prima, senza guardare di chi è
- `M13.9g` — Proposta — `ela serve` esce al primo segnale, qualunque richiesta sia in volo
- `M13.12b` — Implementata — Cinque commenti del codice nominano chi ha scritto ELA
- `M13.13c` — Implementata — Il browser del profilo che cade allo scaricamento, dal terzo sullo stesso profilo
- `M13.13d` — Implementata — Un test che non può diventare rosso: gli id delle capability dei file contro i nomi dei tool
- `M13.13e` — Proposta — Il file del browser lasciato quando la posa di uno scaricamento trova il tetto delle attese del disco
- `M13.13f` — Proposta — Uno scaricamento che il disco non lascia togliere
- `M13.14b` — Implementata — Il modello sente dire che il gesto chiede sempre, e da M13.14 non è vero
- `M13.21` — Proposta — Il vault sul PC: un login con la password presa dal vault del PC
- `M13.22` — Proposta — Chrome vero sul Mac: il browser del profilo nel Chrome installato
- `M13.24` — Proposta — Uno step su un nodo che sparisce: il task che nessuno sveglia
- `M14.1c` — Implementata — Il caso peggiore senza prezzo: un ramo e un rifiuto che nessun produttore raggiunge
- `M14.1d` — In corso — Il caso peggiore vero: una chiamata persa tiene fermi due dollari fino a fine mese
- `M14.1e` — Implementata — Una sessione che si ferma perché ELA non conosce la forma di una chiamata dice perché
- `M14.3b` — Implementata — «La sessione è chiusa» non può fallire in produzione
- `M14.3c` — Implementata — Gli errori di Claude Code di una sessione guidata finiscono sul terminale di ELA
- `M14.3d` — riservata — Una frase che comincia con un comando di Claude Code finisce «riuscita» senza nessuna chiamata
- `M14.7b` — Implementata — Le prove dei recinti cadono per un nome che non è loro
- `M14.7c` — Proposta — Il tempo di una domanda al modello non comprende il saluto
- `M14.8` — In corso — ELA passa a Opus 5.6 e Sonnet 5.6
- **WhatsApp Web con il profilo di ELA**, senza un numero: nessuna milestone finché la causa della barra di
  caricamento ferma non è nota ([ADR 0065](adr/0065-browser-steps.md) §5, punto 9).

## Riservate

Un numero riservato non ha un documento. **Il documento nasce quando la milestone è la prossima o quella dopo**:
quel giorno la sua riga esce da questa tabella, e accanto al suo numero, nella tappa, compare lo stato del
documento. Un numero non sta mai nei due posti.

| Numero | Titolo | Che cosa porta | Spec |
|---|---|---|---|
| `M13.20` | I programmi che ELA lancia, fra i suoi posti | Ogni programma che ELA lancia — i browser, il trascrittore con il suo modello, e gli altri che il suo censimento trova — derivato a mondo chiuso da chi lo lancia, ed entrato fra i posti che nessuna lettura e nessuna scrittura raggiunge; ADR 0068 e ADR 0074 lo dichiarano e non lo risolvono. | §58, §65 |
| `M13.18` | L'eseguibile firmato | ~~Solo se il grant TCC di `M13.5` non tiene (la tappa 5).~~ ***Dal 2026-12-27*** si fa comunque, e il permesso si prova una volta sola, sull'eseguibile firmato (decisione 178 di `M14.7`). | §11, §20 |
| `M13.19` | Mouse e tastiera sul PC | Le capacità di `M13.5` e di `M14.4` sul nodo Windows: chi usa ELA vuole le stesse capacità sul Mac e sul PC, come `M13.11` fa per il browser. | §17, §18, §20, §56 |
| `M15.1` | La wake word | Il quarto stato del microfono, e la riga della 5.6 di `STATO.md` sulla voce: una voce riconosciuta non vale mai come un sì. ***Aggiunta il 2026-12-11*** (risposta 334 della review di `M13.11`): la voce di chi la usa nasce come un elenco di voci con dentro una voce sola, perché `M15.8` lo allunghi. | §9, §11, §34 |
| `M15.8` | Le voci che ELA conosce | Registrata il 2026-12-11, chiesta da Tommaso («voglio che lei sappia distinguere la mia voce in primis ma anche le voci degli altri e che se le ricordi»): ELA distingue la voce di chi la usa, poi quelle degli altri, e se le ricorda. Le proposte del revisore per la sua SPEC — non decisioni di Tommaso — sono in [`M13.11`](milestones/M13.11.md), «La 334». | §11, §21, §57 |
| `M15.10` | Le parole che restano: l'audit senza parole, e i task che si possono cancellare | Registrata il 2026-12-26 (decisione 28 del branch `m15.4-la-memoria`). L'obiettivo di un task, il testo di una domanda di approvazione, i bersagli di uno step e ciò che ELA ha letto restano per sempre, nel database e in parte nell'audit; da `M15.4` anche le parole di un ricordo, quando il modello le scrive in un piano. L'audit smette di portarne, e i task si possono cancellare. Le righe d'audit già scritte sono nella catena e non si riscrivono: che cosa farne lo dice la sua SPEC. | §21, §32, §57 |
| `M9.11` | ELA che si spegne mentre lancia un programma può non finire di chiudersi | Letto nel codice, non provato in ELA. È un difetto noto di Python 3.12, gh-103847, che 3.13 e successive non hanno: misurato il 2026-12-27 con la sola libreria standard («Fuori dalla fila»). **Una parte è pagata**: il lanciatore del terminale, annullato mentre il comando parte, da `M13.2b`; quello dei recinti, dalla decisione 225 di `M14.7`, con la stessa funzione. **Restano** un ciclo di asyncio chiuso a forza, e gli altri lanci di `src/`, che non passano da quella funzione: anche quelli dei recinti che avviano un programma da sé, come il login e l'uscita. | §33, §51 |
| `M12.7` | ELA continua dal PC quando il Mac è spento | Chiesta da Tommaso il 2026-12-27: «si voglio che continui». Viene prima di `M15.5`; `M15.9` ne tiene conto e non la costruisce. | §4, §22, §56 |
| `M14.3d` | Una frase che comincia con un comando di Claude Code finisce «riuscita» senza nessuna chiamata | Con «/clear» la sessione guidata non fa niente, e dice di essere riuscita. Trovata sul branch `m14.1d-il-caso-peggiore-vero`. | §19, §63 |
| `M15.5` | La proattività | ELA parte da sola. ***In conto dal 2026-12-26*** (decisione 27 del branch `m15.4-la-memoria`): in `M15.4` ciò che un piano porta fuori con le parole di un ricordo regge su una persona che lo fa partire, e che prima può leggerne i ricordi. Il giorno in cui ELA parte da sola quella difesa si riguarda. | §34, §61 |
| `M15.6` | La domanda trova chi la usa dove sta | Anche sul computer. | §6, §7, §62 |
| `M15.7` | Le chiamate | Con Twilio. | §7, §8 |
| `M16.1` | ELA ripara il proprio codice su richiesta | Il meccanismo di `M14.7` puntato sul suo repository; il diff si approva, e il merge non lo fa mai ELA. | §35, §36 |
| `M16.2` | ELA si accorge dei propri errori, e propone | Con l'Evolution Dashboard. | §38 |
| `M16.3` | La copia di prova, il confronto e il ritorno alla versione prima | Ogni evoluzione si prova su una copia, si confronta, e si può disfare. | §36, §37 |

## Che cosa tiene vero questo file

`tests/docs/test_roadmap.py`, a mondo chiuso, con i suoi casi negativi:

- ogni milestone `Proposta` con un documento compare qui **una volta sola**, in una tappa o fuori dalla fila, e
  nessuna voce compare due volte;
- **lo stato accanto a ogni voce è quello del suo documento**, e il titolo è quello del documento o della riga
  fra le riservate;
- **ogni id che questo file nomina ha un documento oppure è riservato, mai tutti e due**, e ogni numero
  riservato sta in una tappa ***o, dal 2026-12-27*** (decisione 178 di `M14.7`), fuori dalla fila;
- le tappe sono numerate da 1 senza buchi, e le sezioni della spec delle riservate esistono.
- ***dal 2026-11-14*** (decisione 6 di `m9.5-la-pulizia-della-suite`): **ogni documento ancora `Proposta` ha una
  riga «Ordine», e quella riga rimanda qui** — letta intera, con le sue righe di continuazione —, così che una
  frase d'ordine rimasta in un documento dica sempre dove l'ordine vive davvero.

**Che cosa il test non tiene.** L'ordine: è una decisione di Tommaso, e nessuna riga del repository la contiene.
E una voce già fatta tolta da una tappa: il mondo chiuso parte dalle `Proposta`, perché le milestone fatte prima
del 2026-11-13 non stanno in nessuna tappa; che una voce fatta resti al suo posto lo tiene chi rilegge.
