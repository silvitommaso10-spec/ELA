Fase: v0.1 — catalogo delle capability di §28–§29 (M4.1, ADR 0010), Permission Guardian di
§27, §29, §33 (M4.2, ADR 0011) e nascita delle autorizzazioni da un'approvazione di §30 (M4.3,
ADR 0012).

- `capabilities.py`: `CapabilityRegistry` immutabile, limitato a `MAX_RISK` (MEDIUM in v0.1,
  HIGH da M13.1, ADR 0045), validazione JSON Schema degli argomenti, catalogo `catalogue_v01`
  (`core.echo`, `workspace.write_note`, `model.complete`), e `production_catalogue`, che da M13.2
  finisce con `terminal.run` (HIGH, scope `ELA_TERMINAL_PROGRAMS`: l'unica capability il cui scope
  vuoto è una risposta, `DECLARES_AN_EMPTY_SCOPE`). Lo scope di `workspace.write_note` è configurabile da M8.3
  (`ELA_NOTES_SCOPE`, ADR 0025 §5); `DEFAULT_NOTES_SCOPE` ne è il default, non più una
  convenzione.
- `scope.py`: cosa vuol dire "dentro lo scope" (prefisso di percorso, regole fail-safe).
- `guardian.py`: `PermissionGuardian` — `decide` (port, sincrono, puro, non solleva mai) e
  `authorize` (decide e scrive `PERMISSION_DECIDED`); `RISK_POLICY`, la policy per rischio;
  `DEFAULT_DECISION_TTL` (5 minuti) e `MAX_DECISION_TTL` (1 ora): oltre non è una decisione, è
  un permesso, e i permessi sono le `Authorization` (ADR 0025 §6).

  `CapabilitySpec.references` (M15.4, ADR 0088 §2) è il segno di ciò che può chiedere solo ELA: nel piano
  solo id, e il catalogo rifiuta ogni strada per cui un argomento finirebbe in una domanda o nell'audit.
  Oggi ce l'hanno `memory.learn` e `memory.supersede`.

- `authorizations.py`: `authorization_from_approval` — la funzione pura che trasforma
  un'`Approval` GRANTED in un'`Authorization` monouso legata a task, step, capability e bersagli
  approvati; otto controlli in ordine (`CHECKS`), `ApprovalMismatchError` al primo che fallisce;
  `DEFAULT_AUTHORIZATION_TTL` (1 ora), `MAX_AUTHORIZATION_TTL` (24 ore), **contate dalla
  risposta** e non dal `run` (ADR 0090 §1): un grant può nascere già scaduto, e lo step si richiede.
  `expired_yes` — la riga che dice, sulla domanda che torna, che il sì è scaduto e quanto è durato.

Fuori da questo package nessuno chiama `decide` (regola 14), costruisce una decisione `ALLOWED`
(regola 12) né costruisce o allarga un'`Authorization` (regola 15): l'executor (M5) chiama
`authorize`, genera il grant con `authorization_from_approval`, lo salva, lo consuma
(`AuthorizationStore.consume`) e poi esegue il tool.
