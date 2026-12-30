# 0090. Un sì che scade davvero: la durata si conta dalla risposta, la domanda che torna dice perché, e una sessione guidata parte solo con il modello che la domanda nominava

- **Stato:** **Accettata** il **2026-12-28**, con un commit suo, sul branch `m4.3b-un-si-che-scade` (decisione 43 del revisore); Proposta dal
  2026-12-27, con il codice di [M4.3b](../milestones/M4.3b.md), `abdf3ec`. **La prova a mano è passata a `3c9735e`**, l'ultimo commit del
  branch su origin, con l'albero pulito: la sezione 41 di `docs/GETTING_STARTED.md`, con `scripts/prova_m4_3b.py`
  (`~/Downloads/prova-m4.3b-20261228-002329.txt`: 15 PASSATI al primo giro, 0 FALLITI, 0 no, 0 SALTATI). **La mano ha visto** §1 e §2, con un
  sì di 60 secondi: dato dalla CLI e scaduto; il `run`, undici secondi dopo la scadenza, ha richiesto con la frase di §2; Tommaso ha letto sul
  telefono perché; il secondo sì è venuto dal telefono, e il task è finito. **La mano non ha visto** il modello di una sessione guidata (§3),
  il nodo spento, il bordo dell'ora (§4) e una policy: **li tiene la suite**, nella CI 52175003315 a `3c9735e`, verde sui tre job — ubuntu
  161338782485, Windows 161338782823, macOS 161348611394 al tentativo 2, dopo il job 161338782761 mai partito, rifatto partire una volta —, e
  in `make check` a `3c9735e`, letto intero. **A voce alta**: dopo quei giri cambiano solo `docs/` e `tests/`, nei commit della chiusura del
  branch, questo compreso.
  **Rivista da ADR 0082 (M13.11)** il 2026-12-28: §1 — la domanda non torna per uno step che continua una pagina: la pagina finisce con il sì, e lo step fallisce (ADR 0082 §1).
- **Data:** 2026-12-27
- **Riferimenti spec:** §30, §33, §62
- **Milestone:** [M4.3b](../milestones/M4.3b.md)

## Contesto

La pagina che chiede un sì promette «un uso, entro un'ora dal tuo sì» (M12.5). Il grant però nasceva quando lo step ripartiva, e la sua ora
cominciava lì: `expires_at = now + ttl`, con il `now` del `run` (ADR 0012 §2). Un sì in coda — il nodo spento, il `run` dimenticato —
valeva ancora dopo giorni. La frase era giusta e il codice no. Tommaso, il 2026-12-27: un sì scaduto prima di essere usato, ELA glielo
richiede.

E ADR 0060 §1 dice che il modello della domanda di una sessione guidata è quello dell'esecuzione. Il confronto che doveva tenerlo guardava
la prenotazione, che lo stesso router scrive nello stesso `run`: i due erano sempre uguali, e il rifiuto non scattava mai. Una sonda, con
due ELA sullo stesso database e due rotte per `browsing`: la domanda nominava `claude-haiku-5-5`, e la sessione è partita con
`claude-sonnet-5-5`.

## Decisione

### 1. La durata si conta dalla risposta

`authorization_from_approval` scrive `expires_at = approval.responded_at + ttl`. `created_at` resta l'istante in cui il grant nasce, quello
del `run`; un grant può quindi nascere **già scaduto**. Non c'è un controllo nuovo in `CHECKS` né un ramo nuovo: il Guardian trova il grant
scaduto e risponde `REQUIRES_APPROVAL`, come per uno speso, e l'executor chiede. All'istante esatto della fine il sì è scaduto (ADR 0005
§2-bis). `RESPONDER` garantisce `responded_at`, quindi la fine non è mai assente.

- **Un grant già nello store tiene la sua scadenza**: nessuno lo riscrive, e nessuna migrazione.
- **`ELA_AUTHORIZATION_TTL_SECONDS` cambiata fra la domanda e il `run`**: vale quella del `run`, che è quando il grant nasce. La domanda ha
  mostrato l'altra.
- **La domanda torna quando il lavoro riparte**, non allo scadere dell'ora: ELA non sveglia nessuno per un lavoro fermo.

### 2. La domanda che torna dice perché

`expired_yes(grant, answered, now=…)`, in `ela.permissions.authorizations`, è una funzione pura: dentro l'ora non dice niente; dalla fine in
poi dice

> you said yes to this step, and that yes has expired: it lasted 60 minutes from your answer

`_ask` la mette **in testa a `why`, per ogni capability**, con l'ora della risposta letta dall'approvazione che ha dato il grant e l'istante
della decisione. Le righe delle policy, dove ci sono, seguono. Le tre superfici mostravano già `why` quando c'è, e non cambiano.

- **La durata è quella del grant** — la sua fine meno l'ora della risposta —, non quella della configurazione, che può essere cambiata; in
  minuti interi, o in secondi quando non lo è. Di un grant di prima di questo ADR dice quanto è durato davvero.
- **È vera anche di un sì speso e poi scaduto**: non dice che non è stato usato. Un sì solo speso, ancora dentro l'ora, non ha la riga.
- **Un sì scaduto richiede anche se nel frattempo una policy copre**, come uno speso: un sì dato a uno step resta la sua risposta
  (ADR 0015 §6), e la riga della policy lo dice.

### 3. Una sessione guidata parte solo con il modello che la domanda nominava

`prospect` di `browser.guided` e di `browser.guided_as_you` mette il modello in `Prospect.named` (ADR 0065 §2), e `_decided` lo confronta con
quello che il router sceglie adesso, **prima di aprire la stanza**. Se è un altro lo step fallisce, `guided.route_changed`, e la prenotazione si
chiude a zero, perché non è uscito niente. Il confronto con la prenotazione non c'è più.

- **Un sì a una domanda che non portava il modello** — una di prima di questo ADR — è lo stesso rifiuto, con parole sue: ELA non può sapere
  quale fosse.
- **Sotto una policy non si confronta** (`under_a_policy`): nessuna domanda ha nominato un modello, e a tenerlo sono i termini della policy
  (ADR 0062).
- **Se una chiamata del modello nuovo costa più del tetto della sessione**, il diniego viene prima del confronto: la chiamata non si può
  limitare (`guided.cap_below_one_call`), il task è `DENIED`, e la sessione non parte lo stesso.
- `named` non entra nell'audit e nessuna rotta lo serve: la regola di architettura 71 vale com'è. Il nome del modello invece sta nella
  ragione del rifiuto, e quindi nell'audit: la domanda lo mostrava già.

### 4. Il bordo dell'ora si dichiara, e non si ripara

Una decisione non vive oltre il suo grant (ADR 0011 §9). Se l'ora finisce fra la decisione e l'azione:

| Dove | Che cosa succede |
|---|---|
| sul Core | il tool rifiuta: task `FAILED`, sì speso, niente fatto. Il tratto, misurato su 50 sì con SQLite, è di 1–4 ms |
| su un nodo, prima della presa | l'offerta finisce con l'ora, e il `run` dopo richiede |
| su un nodo, dopo la presa | rilegge la scadenza il suo orologio, e rifiuta: lo step fallisce alla consegna, il task è `FAILED` al `run` dopo. Il tratto, non misurato, è il viaggio dell'ordine più lo scarto fra i due orologi |
| fra la spesa del sì e l'offerta | `assign` solleva `AssignmentRefusedError`, che l'API non traduce: un 500, e il `run` dopo richiede |

**Il margine di un nodo si accorcia in fondo all'ora.** I 180 s che i default lasciano a un'offerta presa all'ultimo istante (ADR 0048 §14)
valgono finché al sì restano almeno cinque minuti; sotto i cinque minuti sono meno, e sotto i due sono zero.

**Nessun margine in più**: il sì si spende entro l'ora e mai dopo, lo tiene `consume`, e un margine renderebbe falsa la promessa dall'altra
parte. Un nodo con l'orologio indietro può cominciare appena dopo. **Nessuna riga in `FAILURES`** per `AssignmentRefusedError`: il `run` dopo
richiede da sé.

**Due cose sono in conto a `M14.1d`** (la chat principale, 2026-12-27; il suo documento sta sul branch `m14.1d-il-caso-peggiore-vero`, non
ancora in `main`): la prenotazione che resta aperta fino al mese dopo quando il tool rifiuta — 0,70 $ nella sonda —, anche se l'esito si sa,
perché non è partito niente; e il rifiuto che non dice il motivo: `refused the decision <id>`, non che il sì è scaduto.

*Dal 2026-12-29 (M14.1d) le due cose sono fatte: il rifiuto chiude la sua prenotazione a zero, e dice quando il permesso è scaduto e su quale
orologio (ADR 0091 §8).*

## Alternative considerate

- **Cambiare la frase e non il codice**: «entro un'ora da quando il lavoro riparte» è vera, e lascia in coda un permesso senza fine.
- **Rifiutare in `CHECKS` una risposta più vecchia di `ttl`**: sarebbe un `ApprovalMismatchError`, cioè un'incoerenza, che nessuno traduce: il
  `run` risponderebbe 500, e nessuno richiederebbe. Un sì scaduto non è un sì fuori contesto.
- **Un orologio che fa tornare la domanda allo scadere dell'ora**: Tommaso la vuole quando il lavoro riparte.
- **Un margine in fondo all'ora**, perché il bordo non scatti: §4.
- **Tenere anche il confronto con la prenotazione**: una difesa che non può scattare è peggio di una che non c'è (ADR 0026 §7).

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice, con la sezione di questo
ADR a cui guardare.

- **ADR 0012** §2 — «`expires_at = now + ttl`»: `expires_at = responded_at + ttl` (§1).
- **ADR 0038** §11 — «nessuna richiesta che un chiamante possa fare lo produce», di `AssignmentRefusedError`: una sì, un `run` la cui ora
  finisce fra la spesa del sì e l'offerta. Resta fuori dalla tabella (§4).
- **ADR 0048** §14 — «180 s con i default», la vita che resta a un'offerta presa all'ultimo istante: non è più il caso peggiore; lo è la fine
  dell'ora, che ne lascia meno, fino a zero (§4).
- **ADR 0062** §8 — «La domanda di una capability con `policy_terms`»: si legge «e ogni domanda che torna perché il sì è scaduto» (§2).

Le altre conseguenze:

- **ADR 0060** §1, «Il modello della domanda è quello dell'esecuzione», diventa vero, e la sua frase non cambia.
- **ADR 0065** §2: `named` porta anche il modello di una sessione guidata, oltre alla voce di un login e alla dimensione e all'impronta di un
  file da caricare (ADR 0066 §6). Continua a non viaggiare verso un nodo.
- **Una domanda di sessione guidata rimasta aperta da prima di M4.3b**, al sì, fallisce una volta: si rifà il task.
- **Ogni altro sì** non è legato al modello che la domanda nominava: è in conto a `M16.2`.
- Nessuna migrazione, nessuna rotta, nessuna variabile e nessuna regola di architettura in più.
