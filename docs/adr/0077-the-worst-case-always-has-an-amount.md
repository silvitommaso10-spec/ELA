# 0077. Il caso peggiore ha sempre un importo

- **Stato:** **Accettata** il **2026-12-02**, con un commit suo, sul branch `riparazioni-piccole-di-dicembre` (decisione
  39 del revisore); Proposta dallo stesso giorno, con il codice di [M14.1c](../milestones/M14.1c.md), `c2f9107`. **La
  prova a mano del branch è passata a `3386bd0`**, l'ultimo commit del branch su origin, con l'albero pulito: la sezione
  36 di `docs/GETTING_STARTED.md`, con `scripts/prova_m13_14b.py` (`~/Downloads/prova-m13.14b-20261202-183441.txt`: 6
  PASSATI al primo giro, 0 FALLITI, 0 no, 0 SALTATI). **La mano della prova non ha visto niente di lui**: la prova
  guarda le parole di M13.14b e il conteggio di M10.3b, e nessun passo passa dal caso peggiore. **Chi lo tiene, per
  id**: la suite, nella CI 46903637027 a `3386bd0`, verde sui tre job — ubuntu 143539701572, Windows 143539701130, macOS
  143550873220 al tentativo 2, dopo il job 143539701674 mai partito, rifatto partire una volta —, e in `make check` a
  `3386bd0`, letto intero. **A voce alta**: dopo quei giri sono cambiati solo `docs/` e `tests/`, nei commit della
  chiusura del branch, questo compreso: le righe «Stato:» e l'indice dei due ADR del branch, i loro test —
  `tests/docs/test_adr_worst_case.py` e `tests/docs/test_adr_no_test_reaches.py` —, e i documenti della chiusura: le
  cinque milestone, il CHANGELOG, la ROADMAP e `docs/STATO.md`.
  **Rivista da ADR 0091 (M14.1d)** il 2026-12-29: §1 — `worst` del gateway restituisce i due casi peggiori, e non un `Decimal` (ADR 0091 §4).
  **Rivista da ADR 0091 (M14.1e)** il 2027-01-02: §4 — la frase di `spending.over_cap` ha un seguito quando la chiamata è pesata sulla finestra, e dice perché (ADR 0091 §12).
- **Data:** 2026-12-02
- **Riferimenti spec:** §30, §33
- **Milestone:** [M14.1c](../milestones/M14.1c.md)

## Contesto

ADR 0057 §2 ha dato a un modello che la tabella dei prezzi non conosce un caso peggiore **senza importo**, e al cancello
del tetto un rifiuto per lui, `spending.unpriced` (§7). Da M14.6b (ADR 0067) il listino e i modelli sono un mondo
chiuso: `MODELS` e `PRICES` hanno le stesse chiavi, e un id fuori listino è `provider.unknown_model_hint` **prima** della
prenotazione (ADR 0067 §3).

Il censimento di M14.1c, il 2026-12-02 a `c54ea19` (nel suo documento, «Il censimento»), ha seguito ogni strada fino a
`worst_cost` e fino al cancello della sessione: **nessuna strada del prodotto produce il ramo**. Il modello del provider
viene da `MODELS`; quello del gateway è il modello della prenotazione, nato dal caso peggiore del provider; un `Model`
in `src/` nasce solo in `providers/anthropic/models.py`. Un ramo che nessun produttore raggiunge, e un rifiuto che non
scatta: lo stesso difetto che ADR 0026 §7 chiama «una difesa che sembra attiva e non può scattare».

ADR 0061 §1 dice che «un modello che sparisce dal listino farebbe di una sua prenotazione aperta una chiamata senza
prezzo». Non è un produttore del ramo: un listino cambia solo con un codice nuovo, cioè con un riavvio, e una sessione
viva — l'unica che chiede un caso peggiore dopo la sua prenotazione — muore col processo; ciò che resta aperto nel libro
del mese si legge con gli importi scritti allora, mai riprezzato dal listino. La frase parla del costo **dopo** la
chiamata, che è `estimate_cost` (§5).

## Decisione

### 1. `worst_cost` dà sempre un importo

`worst_cost(model, output_tokens=…)` è un `Decimal`: legge `PRICES[model.id]`. Il `KeyError` di un modello senza prezzo
**non ha strada**, per le regole che i test tengono:

- **un `Model` dell'adapter nasce solo in `models.py`**, dentro `MODELS`: la regola di architettura **76**,
  `a-model-is-born-in-models` — nessuna chiamata a `Model` fuori da `providers/anthropic/models.py`, col suo nome, sotto un
  alias o come attributo, e nessun `dataclasses.replace` in un modulo che importa `Model`;
- **il mondo chiuso del listino**: `set(PRICES) == set(MODELS)`, e `TIERS` dentro `PRICES`
  (`tests/providers/test_pricing.py`, con il suo caso negativo su liste costruite).

Il gateway di una sessione guidata fa lo stesso: `worst(model, max_tokens)` è un `Decimal`, per il modello della
prenotazione, che è di `MODELS`.

*Dal 2026-12-29 (M14.1d) `worst` del gateway prende anche il corpo e restituisce i due casi peggiori, ciascuno con il suo importo (ADR 0091 §4).*

### 2. `WorstCase.amount` è un `Decimal` obbligatorio

Nessuna chiamata parte senza un caso peggiore con un importo, **per tipo** e non per un controllo. Il validatore di
`ExecutionResult` perde il suo controllo dell'importo assente: lo fa il tipo. Le righe salvate — le `STARTED` nel database,
e il `reserved` che il Core manda a un nodo — hanno sempre avuto un importo, perché quel validatore lo imponeva da M14.1:
una riga di prima si rilegge. **La valuta resta com'è.**

### 3. Ciò che esce

Con il ramo, ogni suo lettore:

- `SpendingCode.UNPRICED` e la sua frase, «<modello> has no price in ELA's table: a call whose cost cannot be bounded is
  not made (ELA_SPENDING_CAP_USD)»;
- `ReservationError`, il libro del mese che rifiutava di contare una prenotazione senza importo;
- «no price» nella riga del caso peggiore di una domanda e nell'anteprima di una policy di sessione;
- il confronto saltato fra il tetto di una sessione e il caso peggiore di una sua chiamata;
- sul nodo, la frase «has no price for <modello>» e il controllo dell'importo assente; «nothing» resta, per una
  prenotazione che non c'è;
- nel bilancio di una sessione, il rifiuto `guided.cost` «<modello> has no price in ELA's table». Il `None` che il relè
  passa quando la richiesta non ha un `max_tokens` con cui fare il conto è rifiutato come `guided.max_tokens`, prima del
  costo, come una richiesta senza `max_tokens`.

### 4. Le frasi del diniego del tetto, oggi

La ragione nomina la riga, sempre. **Le frasi**, ciascuna con il suo codice nel payload dell'audit:

- `spending.no_cap`: «no monthly cap: ELA_SPENDING_CAP_USD in the Core's .env sets it, in USD»;
- `spending.unbounded`: «this call cannot be bounded: <codice>: <messaggio>»;
- `spending.over_cap`: «the monthly cap would be crossed: spent S + reserved R + this call's worst case W > cap C USD
  (ELA_SPENDING_CAP_USD, AAAA-MM)».

Le righe del bilancio di una sessione sono quelle di ADR 0060 §2, salvo una: `guided.cost` è «una chiamata che non ci
sta».

*Dal 2027-01-02 (M14.1e) la frase di `spending.over_cap` ha un seguito quando la chiamata è pesata sulla finestra del suo modello, e dice perché (ADR 0091 §12).*

### 5. Ciò che resta

- **`estimate_cost`** e il suo `None`, il costo **dopo** una chiamata. Il nome che riceve può venire dalla risposta del
  fornitore — il nome del modello che la risposta scrive, o quello dell'ammissione —, e un nome che il fornitore scrive
  diverso dall'id del listino lo produrrebbe: il suo effetto è prudente, la prenotazione resta al caso peggiore. Non è una
  difesa che non può scattare, e non cambia (risposta 22 del revisore).
- Il payload di un rifiuto il cui caso peggiore è un errore — `spending.unbounded` — non ha un importo, com'è.

## Alternative considerate

- **Lasciare il ramo**, com'era: un rifiuto che nessuna strada raggiunge, e una frase che dice un caso che non c'è. La
  registrazione di M14.1c è nata per toglierlo, o per dargli un produttore vero.
- **Un controllo all'avvio** che rifiuti un modello senza prezzo: il mondo chiuso lo tiene già un test, al giorno in cui
  il listino cambia; un secondo posto che dice la stessa cosa è uno di troppo.
- **Il ramo, e una regola che dica che non scatta**: il tipo lo dice meglio, e senza un'eccezione.

## Conseguenze

**Righe riviste** — gli ADR non si riscrivono: si leggono con questo accanto, e la riga «Stato:» di ciascuno lo dice,
con la sezione di questo ADR a cui guardare.

- **ADR 0057** §2 — «Un modello che la tabella dei prezzi non conosce ha un caso peggiore senza importo, e la chiamata è
  negata (`spending.unpriced`)»: nessun modello che ELA chiama è senza prezzo, e il caso peggiore ha sempre un importo
  (§1, §2). §7 — le frasi del diniego di oggi sono la tabella di §4 di questo ADR.
- **ADR 0060** §2 — la riga «una chiamata che non ci sta, o senza prezzo» di `guided.cost`: «una chiamata che non ci sta»;
  una chiamata di cui non si può fare il conto, senza `max_tokens`, è `guided.max_tokens` (§3).

Le altre conseguenze:

- **Il dominio**: `WorstCase.amount` non ammette più `None`.
- **I port**: `ModelGateway.worst` dà un `Decimal`.
- **Regola di architettura 76**, `a-model-is-born-in-models` (§1).
- **Nessuna migrazione**: le righe salvate avevano già un importo.

Con questo ADR le regole di architettura sono **settantasei**: la 75, `the-product-calls-itself-ela`, è di M13.14b, che
non ha un ADR ([M13.14b](../milestones/M13.14b.md)); la 76 è di questo. I contratti di import-linter restano **sedici**;
i port **trentasei**, le rotte dell'API **settantadue**, i comandi della CLI **trentanove**, le capability **ventidue**,
le identità del middleware **sei**.
