Fase: v0.1 — Executive Core (spec §12): l'executor della pipeline Planner → Capability → Guardian
→ Authorization → Tool → Device → Audit → **Verification** di §27 e §20 (M5.1, ADR 0013; M5.2,
ADR 0014; M5.3, ADR 0015; M7.2, ADR 0021).

- `executor.py`: `Executor.execute(task_id, step_id, arguments)` esegue **uno step** (una
  capability) di un task EXECUTING: legge lo step dal piano, prende il grant dall'ultima
  `Approval` GRANTED dello step nell'`ApprovalStore` o dai grant di policy, chiama `authorize`, e
  con una decisione `ALLOWED` in mano consuma il grant, chiama il tool, **persiste il risultato**
  nell'`ExecutionResultStore`, scrive `TOOL_EXECUTED`, chiede al **verifier** se le
  `success_conditions` dello step valgono, scrive `EXECUTION_VERIFIED` e chiude lo step:
  `complete_step` solo se la verifica è passata; altrimenti `fail_step` **e `fail`** (una verifica
  fallita è un dubbio: il task si ferma). Un risultato FAILED del tool chiude solo lo step.
  `DENIED` porta il task in DENIED; `REQUIRES_APPROVAL` **persiste** l'`Approval` e mette il task in
  attesa: la risposta arriva dallo store (`respond`, mai dal Core: regola 19). Un'azione senza
  verifier, senza condizioni o con una condizione fuori vocabolario non viene eseguita. **Un retry
  riprende** ciò che un crash ha lasciato a metà: un risultato già nello store non fa girare il
  tool una seconda volta, ma completa l'audit, la verifica o la chiusura dello step
  (`"recovered": true` sugli eventi scritti al retry); una richiesta già nello store viene
  richiesta, non duplicata, e mai se scaduta; uno step FAILED per verifica chiude il task. Per un
  tool che dichiara `idempotent = False` — il primo è `model.complete` — l'executor scrive un
  `ExecutionResult` **STARTED prima** della chiamata (protocollo di ADR 0021 §1): un retry che
  trova quella riga senza esito **non richiama il tool** e fallisce lo step con
  `execution.interrupted`, perché rifarlo costerebbe di nuovo e manderebbe fuori il contenuto
  dell'utente una seconda volta. Per un lavoro preso da un nodo la `STARTED` nasce alla presa, e da
  M13.3 per un tool che dichiara `relocatable = False` (ADR 0048 §6): `fs.read` è ripetibile sulla sua
  macchina e non si sposta, perché su un'altra lo stesso percorso è un altro file; una presa scaduta
  con la `STARTED` si chiude `execution.interrupted`, una senza si ripiazza — oggi solo l'eco.
  Da M13.3 (ADR 0048 §7, §8) un effetto che un nodo verifica sulla propria macchina — `fs.*` — ha il
  **verdetto del nodo**: l'executor non chiama mai il proprio verifier sul risultato di un nodo il
  cui verifier legge la macchina, né alla consegna né in una ripresa, e un verdetto mancante o fuori
  vocabolario è `verification.missing`; e la domanda di uno step piazzato su quel nodo nasce da ciò
  che il piano afferma (`asserted`), nomina la macchina e dice che ELA non ha guardato quel disco.
  La `ProviderUsage` del risultato finisce in `AuditEvent.usage`
  del `TOOL_EXECUTED` (§32): è l'unico posto dove ELA scrive quel campo. È l'unico modulo del Core
  che chiama `Tool.execute` (regola 16) e `complete_step` (regola 17), e per questo da M13.3 dice lo
  stato di `local` (ADR 0048 §13): `running_here` è vero dall'avvio di un tool su questa macchina al
  suo risultato registrato, e il battito lo porta come `BUSY`.
  Da M6.3c (ADR 0054) l'executor **ascolta la fermata del task** prima di consumare la grant, la
  consegna al tool per chiamata (`StopOfTask`, in `stops.py`), e scrive nel risultato di un tool con un
  punto di non ritorno se l'ha passato (`metadata["point"]`). Chiude lo step che un task finito ha
  lasciato `RUNNING` con **`close_open_step`**, sotto il lock del task: `CANCELLED` (`stop_step`, di cui
  è l'unico chiamante: regola 17) se il tool non aveva passato il suo punto, come uno step normale se
  l'aveva passato; all'avvio, dopo `recover()`, lo fa per i task finiti che ne hanno uno, e quali sono lo
  chiede al database (`close_every_open_step`, ADR 0088 §1). E
  `halt` dice che cosa aveva fatto lo step in corso quando il task è stato fermato.
  Da M15.4 (ADR 0088 §2) una capability con `references` ha nel piano solo degli id: l'executor li fa
  diventare parole con il port `References` subito prima del Guardian, le dà al tool, e non le scrive;
  e la esegue solo in un task che ELA si è data da sola per quella stessa capability.
- `errands.py`: `Errands`, chi fa nascere i task che ELA si dà da sola e li fa camminare, uno alla volta
  (M15.4, ADR 0088 §1): la quinta porta dei piani (regola 62). Guarda che nel mese resti il posto per un
  piano della persona; senza rete prova tre volte; a un avvio chiude ciò che trova. Di ogni ricordo nato
  ne fa nascere un altro, se ha dei vicini: che cosa supera. Non vede una parola.
- `stops.py`: `StopOfTask`, la fermata di un task come la vede una chiamata di un tool — la legge,
  non la alza mai (regola 58).
- `errors.py`: `ExecutorError`, le precondizioni che rifiutano prima di scrivere.

Il Planner (§13) resta il pezzo mancante; l'orchestrator che percorre il grafo degli step è in
`runner.py` (M6.3, ADR 0019), e da M6.3c non solleva mai per un task fermato: lo rilegge, chiude lo
step aperto, e risponde `cancelled` con la ragione della fermata e `halt`.
