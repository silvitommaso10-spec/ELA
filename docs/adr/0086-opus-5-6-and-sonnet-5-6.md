# 0086. Opus 5.6 e Sonnet 5.6 al posto dei 5.5, e l'`effort` che lo scrive il modello

- **Stato:** Proposta il **2026-12-28**, con l'implementazione di M14.8 sul branch `m14.8-opus-5.6-e-sonnet-5.6`, dalla SPEC
  approvata dal revisore il 2026-12-26 (decisioni 13–32) e dai blocchi del 2026-12-28 (33–50), in
  `docs/milestones/M14.8.md`. Diventa Accettata con un commit suo quando la prova a mano della sezione 39 di
  `docs/GETTING_STARTED.md` è passata tutta: la parte del Mac e la chiamata dal PC.
  **Entra in `main` Proposta** (la 50, 2026-12-28): per decisione di Tommaso il merge viene dopo la parte del Mac, e **manca la chiamata dal
  PC**, che si fa da `main`, dal 6 gennaio 2027.
  ***Annotato il 2026-12-29***: **la parte del Mac è passata** quel giorno, a `52c214d`, con sette chiamate vere per 0,0543802 $, e
  `medium` resta; l'esito e il suo limite sono in `docs/milestones/M14.8.md`. **Manca la chiamata dal PC**, e fino ad allora resta
  Proposta.
  **Rivista da ADR 0091 (M14.1d)** il 2026-12-29: §1, §2, §3 — quei casi peggiori sono quelli della finestra; una pianificazione prenota 0,439592 $, e una chiamata di Sonnet scaduta lascia prenotato ciò che portava; con il listino si rilegge anche la tabella di ciò che il fornitore aggiunge a una chiamata (ADR 0091 §2, §10).
- **Data:** 2026-12-28
- **Riferimenti spec:** §25, §26, §30, §57
- **Milestone:** [M14.8](../milestones/M14.8.md)

## Contesto

Il 2026-12-22 la pagina dei modelli ha in primo piano Claude Opus 5.6 e Claude Sonnet 5.6, e le pagine di Opus 5.5 e di
Sonnet 5.5 li segnano «Active (legacy)» e consigliano di passare ai 5.6 (ADR 0067 §1, la nota di quel giorno). Tommaso vuole
che ELA usi sempre i modelli nuovi (decisione 366 di M13.11, dove M14.8 è registrata).

I prezzi, il contesto e l'uscita massima dei due 5.6 sono quelli dei due 5.5. **Due cose no:**

- **L'`effort` di default.** Quello di Sonnet 5.5 è high, quello di Sonnet 5.6 medium. ELA mandava `effort` solo quando la
  richiesta lo portava, e nessuna parte di ELA ce lo metteva: cambiando solo il nome del modello, `balanced` avrebbe ragionato
  meno senza che nessuno l'avesse scelto.
- **La conservazione.** Opus 5.6 è un modello «covered», Opus 5.5 no; Sonnet 5.6 e Haiku 5.5 no (§5).

E il listino si rilegge: ADR 0067 §1 voleva una persona entro il 2027-01-21.

## Decisione

### 1. Il listino

ADR 0067 §1 è rivisto: **Opus 5.6 e Sonnet 5.6 entrano, Opus 5.5 e Sonnet 5.5 escono**, come uscì Haiku 4.5 (ADR 0067 §3):
nessuna lapide, nessuna lista di modelli ritirati. Haiku 5.5 resta. Tre modelli, quattro righe.

| Modello | ID | Contesto | Max output | Fascia, token d'ingresso del prompt | $/MTok input | $/MTok output | $/MTok lettura dalla cache | `effort` |
|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 | `claude-opus-5-6` | 1M | 128000 | — | 4 | 20 | 0,2 | medium |
| Claude Sonnet 5.6 | `claude-sonnet-5-6` | 1M | 128000 | — | 2 | 10 | 0,1 | medium |
| Claude Haiku 5.5 | `claude-haiku-5-5` | 1M | 128000 | fino a 100000 | 0,10 | 0,50 | 0,01 | medium |
| Claude Haiku 5.5 | `claude-haiku-5-5` | 1M | 128000 | oltre 100000 | 0,50 | 2,50 | 0,05 | medium |

La lettura dalla cache costa **il 5% dell'input su Opus 5.6 e Sonnet 5.6, il 10% su Haiku 5.5**, in ogni fascia. ELA non
scrive in cache (ADR 0057 §2), quindi le colonne della scrittura restano fuori. Il default è `claude-sonnet-5-6`, non il
modello più potente.

**La colonna `effort` porta il livello che ELA ha scelto**, dove in ADR 0067 diceva «sì» (§3). `tests/docs/test_adr_provider.py`
la confronta con `MODELS` e con il corpo di una chiamata che non scrive niente.

- **Listino verificato il:** 2026-12-28 (fonte: `platform.claude.com/docs/en/about-claude/pricing`,
  `platform.claude.com/docs/en/models/overview`, `platform.claude.com/docs/en/models/opus-5-6/overview`,
  `platform.claude.com/docs/en/models/sonnet-5-6/overview` e `platform.claude.com/docs/en/models/haiku-5-5/overview`)

Tommaso ha letto le cinque pagine nel suo Chrome, con i tre articoli di ADR 0063 §6, e il revisore le ha confrontate con la
tabella di §4 di `docs/milestones/M14.8.md`: **tutte e otto sono uguali a ciò che la tabella aspettava** (decisione 34). Per i
due 5.6 nessuna fascia; per tutti e tre un milione di token di contesto, 128K d'uscita e `effort` di default medium; il
pensiero «Adaptive (always on)» per Opus 5.6 e Sonnet 5.6, «Adaptive» per Haiku 5.5. ELA non manda `thinking`.

**Lo stato e le date**, come le tre pagine le mostrano il 2026-12-28: Opus 5.6 e Sonnet 5.6 «Active», usciti il December 21,
2026, ritiro «Not sooner than December 21, 2027»; Haiku 5.5 «Active», uscito il October 7, 2026, ritiro «Not sooner than
October 7, 2027» — la data letta il 2026-12-02, che il 22 dicembre non era stata riletta.

`tests/docs/test_adr_provider.py` legge il listino, i profili, il default e la data da questo ADR, che è il più recente a
scriverli; la scadenza la deriva `tests/composition/test_policy_wiring.py` dalla data e dai trenta giorni del promemoria, e
vuole che questa sezione, le Conseguenze e ADR 0063 §6 la nominino.

**Il prezzo non si controlla da sé**: lo rilegge una persona entro il 2027-01-27, e con lui la politica del fornitore
di ADR 0063 §6. *Con il listino di ADR 0067 era il 2027-01-21.*

*Dal 2026-12-29 (M14.1d) si rilegge insieme anche la tabella dei token che il fornitore aggiunge a una chiamata, contro `MARGIN_TOKENS` (ADR
0091 §2).*

#### I profili

| `model_hint` | Modello |
|---|---|
| `quality`, `reasoning`, `planning`, `coding`, `analysis` | `claude-opus-5-6` |
| `balanced` | `claude-sonnet-5-6` |
| `fast`, `cheap`, `classification`, `extraction`, `routine` | `claude-haiku-5-5` |

Le rotte non cambiano: nominano profili, non modelli (ADR 0022). Cambia il modello dietro due di loro.

### 2. I casi peggiori di oggi

La funzione è quella di ADR 0057 §2, con le fasce di ADR 0061 §4: d'ingresso la finestra meno `max_tokens`, e la fascia più
cara che quell'ingresso raggiunge. Ogni modello del listino a 4096, il default, e a 8192, l'uscita del piano lungo della
sezione 23. **Gli importi sono quelli di ADR 0067 §2, al centesimo**: i prezzi e la finestra non cambiano, e l'`effort` non
entra nella formula, perché il pensiero sta dentro `max_tokens`.

| Modello | Uscita | Caso peggiore |
|---|---|---|
| `claude-opus-5-6` | 4096 | 4,065536 $ |
| `claude-opus-5-6` | 8192 | 4,131072 $ |
| `claude-sonnet-5-6` | 4096 | 2,032768 $ |
| `claude-sonnet-5-6` | 8192 | 2,065536 $ |
| `claude-haiku-5-5` | 4096 | 0,508192 $ |
| `claude-haiku-5-5` | 8192 | 0,516384 $ |

E una pianificazione, con i suoi 16384 token d'uscita (ADR 0058 §2), prenota ancora **4,262144 $**, su Opus 5.6.
`tests/docs/test_adr_models_5_6.py` confronta la tabella con `MODELS` e con `worst_cost`.

*Dal 2026-12-29 (M14.1d) questi sono i casi peggiori sulla finestra: una pianificazione prenota 0,439592 $ (ADR 0091 §10).*

### 3. L'`effort` lo scrive il modello

**`Model` ha un campo `effort`, senza default, e ogni chiamata di `model.complete` lo manda.** Se lo step scrive
`parameters.effort` vale il suo, con gli stessi rifiuti di prima: un livello che non è di `EFFORT_LEVELS` è
`provider.unsupported_parameter`, prima della rete. `PROFILES`, `model_for_hint` e le rotte non cambiano.

- **Nel modello e non nel profilo** (decisione 13): i livelli sono tarati modello per modello, quindi la scelta va rifatta
  quando il modello cambia, e un campo obbligatorio costringe a farla. È la dimenticanza da cui nasce questa milestone. E un id
  fissato nel `model_hint` ha il suo `effort` senza un caso a parte.
- **`medium` per tutti e tre** (decisione 14): per Opus e Haiku è la parola che il fornitore applicava già; per Sonnet era
  high. Il pensiero consuma gli stessi 4096 token e gli stessi 60 secondi della risposta, e una chiamata di Sonnet scaduta
  lascia 2,032768 $ prenotati nel mese. Chi vuole più ragionamento ha due strade che ci sono già: l'`effort` nello step, e le
  rotte di Opus.

**L'`effort` scritto può muovere la spesa vera solo nell'uscita di Sonnet**, e per una chiamata con 4096 token d'uscita al massimo di
0,04096 $, a qualunque livello: per Opus e Haiku la parola è quella di prima. **Quanto la muovano i due modelli nuovi, Opus
compreso, non l'ha misurato nessuno**: i livelli dei 5.6 non sono quelli dei 5.5. Il tetto resta il caso peggiore di §2.

*Dal 2026-12-29 (M14.1d) una chiamata di Sonnet scaduta lascia prenotato ciò che portava — 0,043364 $ per quella della sezione 23 della guida —, e
non 2,032768 $ (ADR 0091 §10).*

### 4. Il giorno del cambio, nel mezzo del mese

M14.6b aspettò la fine del mese perché una prenotazione aperta su un modello uscito sarebbe rimasta senza prezzo. **Quella
ragione è caduta con ADR 0067 §6**: gli importi si leggono com'erano scritti, e niente li riprezza. Una riga aperta sul nome di
un 5.5 tiene il suo caso peggiore fino alla fine del mese, e una chiamata nuova si somma sotto lo stesso tetto. Lo tiene
`tests/composition/test_a_month_gone_by.py`, con un mese che ha una riga di Sonnet 5.5 chiusa, una di Opus 5.5 aperta e una
chiamata nuova a Sonnet 5.6. Nessuna migrazione.

**Una rotta che nomina ancora un 5.5 ferma il Core e il nodo all'avvio**, con la funzione di ADR 0067 §4:

> ELA_MODEL_ROUTES cannot be used: the route of task type 'planning' names the profile 'claude-opus-5-5', which no model
> answers. The profiles are analysis, balanced, cheap, classification, coding, extraction, fast, planning, quality,
> reasoning, routine; the model ids are claude-haiku-5-5, claude-opus-5-6, claude-sonnet-5-6.

**La procedura** è in `docs/milestones/M14.8.md`, §2: nessun task in `WAITING_APPROVAL`, `QUEUED` o `EXECUTING`; si fermano
`ela serve` e il nodo; il Mac prende il commit nuovo, e sul PC ELA resta spenta finché non è su `main`, dal 6 gennaio 2027 (decisione
di Tommaso del 2026-12-28). Tiene due limiti che il codice non tiene, e stanno nelle Conseguenze.

### 5. Opus 5.6 è un modello «covered»

ADR 0063 §6 vuole che chi cambia il modello di una rotta rilegga la politica del fornitore per quel modello. **Riletta il
2026-12-28**, con i tre articoli, e la nota è in quella sezione. Ciò che riguarda questo ADR:

- **i modelli «covered» conservano ciò che si manda e ciò che rispondono per 30 giorni**, e la pagina nomina Claude Opus 5.6;
  Sonnet 5.6 e Haiku 5.5 non ci sono;
- la regola, dice la pagina, tocca solo le organizzazioni con zero data retention, e per le altre non cambia niente.
  **L'organizzazione di Tommaso non ce l'ha**: la Console, lo stesso giorno, dice conservazione per 30 giorni e routing
  globale;
- **il sì di Tommaso per Opus 5.6, con i suoi 30 giorni, è del 2026-12-26** (decisione 23), e valeva a due condizioni: che il
  giorno del codice le pagine dicessero ancora lo stesso, e che la conservazione fosse quella normale. Tutte e due ci sono.

Con la zero data retention Opus 5.6 risponde `400`, dice la sua pagina: per ELA sarebbe un `provider.bad_request`, e la chiamata
fallisce con il codice che ha già. **Quali modelli sono «covered» ELA non lo scrive da nessuna parte** (ADR 0063 §6): è una
pagina che cambia.

**ADR 0020 §4 dava due ragioni per lasciare fuori Fable**, oltre al profilo che nessuno chiede: il prezzo e i 30 giorni. **La
seconda cade**, perché li chiede anche Opus 5.6. Fable resta fuori per la prima.

## Alternative considerate

- **L'`effort` nel profilo**: scartata (decisione 13, che rivede la 9). Il profilo sopravvive al modello, e con lui
  sopravviverebbe un livello scelto per un altro modello, in silenzio.
- **Non scrivere niente, e prendere il default del fornitore**: scartata. È il default che è cambiato da solo.
- **`high` per Sonnet, com'era**: scartata (decisione 14). I livelli dei 5.6 non corrispondono a quelli dei 5.5, quindi la
  stessa parola non sarebbe lo stesso ragionamento.
- **Aspettare la fine del mese**, come M14.6b: scartata, per §4.
- **Legare un sì a `model.complete` al modello della domanda**, qui: scartata (decisioni 16 e 28). L'ordine che va a un nodo
  non porta quel nome: intera, la difesa tocca il protocollo del nodo, e una mezza non si aggiunge.
- **Riscrivere la tabella di ADR 0067**: scartata. Gli ADR non si riscrivono: il listino di oggi sta qui.

## Conseguenze

Nessuna regola di architettura, nessun contratto di import-linter, nessun port, nessuna rotta, nessun comando e nessuna
migrazione nuovi.

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice, con
la sezione di questo ADR a cui guardare.

- **ADR 0020** §4, §5 — Fable resta fuori per il prezzo e perché nessun profilo lo chiede: i 30 giorni non sono più una ragione (§5); il corpo della chiamata porta sempre `output_config.effort`, dove diceva «se richiesto» (§3).
- **ADR 0057** §3 — il modello di default è `claude-sonnet-5-6`, e il listino è quello di §1 qui (§1).
- **ADR 0058** §2 — la rotta `planning` è di Opus 5.6, e il caso peggiore di una pianificazione è lo stesso (§1, §2).
- **ADR 0067** §1, §2, §4 — il listino, la cache, i profili, la data e la scadenza sono quelli di §1 qui; la colonna `effort` porta un livello (§3); i casi peggiori di oggi sono quelli di §2 qui; gli id che il rifiuto all'avvio elenca sono quelli di oggi (§4).

**ADR 0061 non è fra le righe riviste**: dal 2026-11-11 manda ad ADR 0067, che manda qui. **ADR 0063 §6 nemmeno**: la sua nota è
quella di una rilettura, che sulla riga «Stato:» non lascia un marchio.

**Gli script che chiamavano un 5.5** — le prove di M14.2 e di M13.13, e la misura di M14.3 — portano da sé i valori del loro
giorno, datati, e si fermano in `main()` prima di ogni chiamata: sono storia, e si importano ancora.

Ciò che questo ADR dichiara e non risolve:

- **Quanto meno ragioni Sonnet 5.6 a `medium` di Sonnet 5.5 a high non l'ha misurato nessuno**, e nemmeno quanto i due modelli
  nuovi, Opus compreso, muovano la spesa vera (§3). La prova guarda le risposte, non la differenza.
- **Due profili sullo stesso modello non possono avere `effort` diversi.** Oggi nessuno lo chiede.
- **L'`effort` di una sessione guidata lo scrive Claude Code**, ed ELA inoltra il corpo com'è. Per Haiku 5.5 è medium, misurato
  in M14.3 con `claude-agent-sdk` 0.2.165; M14.7 porta la 0.2.205, e lì nessuno l'ha rimisurato.
- **Un sì a `model.complete` non è legato al modello che la domanda nominava**, sul Core e su un nodo, e la chiamata del Planner
  è una di queste: dopo il sì il caso peggiore si ricalcola, e niente confronta il nome. Dura quanto la domanda, ventiquattro
  ore, e quanto il suo sì, un'ora dalla risposta (ADR 0090). Il giorno del cambio lo tiene la procedura di §4. **La procedura non
  basterà il giorno in cui ELA si aggiorna da sola o gira in casa di altri**: il limite è in conto a `M16.2`. *Per una sessione
  guidata non c'è più*: da M4.3b confronta il modello che la domanda nominava prima di aprire la stanza, e se è un altro non
  parte e chiude la prenotazione a zero (`guided.route_changed`, ADR 0090 §3). Sotto una policy non si confronta, e a tenere il
  modello sono i termini della policy (ADR 0062).
- **Un PC rimasto indietro chiamerebbe i 5.5**, con lo stesso caso peggiore: il Core confronta il fornitore e il profilo, non
  l'id. Lo tiene la stessa procedura: il suo nodo resta spento finché non è aggiornato.
- **Il prezzo non si controlla da sé**: lo rilegge una persona entro il 2027-01-27.
  *Con il listino di ADR 0067 era il 2027-01-21.*
