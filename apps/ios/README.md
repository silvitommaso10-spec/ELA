# ELA — le pagine dell'iPhone

Fase 12 — il companion iPhone (spec §6, §48; M12.5, ADR 0043). Qui ci sono **i modelli delle
pagine** che `ela.api` compone e serve al browser del telefono, e la guida per arruolarlo.

Non è un'applicazione e non è Python: sono file HTML con delle fessure — `{nome}` — che il
compositore riempie **sempre passando da `html.escape`**. L'aspetto è quello di
`apps/design-system/` (ADR 0042): i modelli usano le sue classi e non ne inventano, e la sfera si
**include** da `components/_orb.html` invece di ricopiarla.

## Le regole di questa cartella, e il test che le tiene

Le regole di ciò che sta in `apps/` non camminano Python: vivono nei test della loro cartella.

| Regola | Test |
|---|---|
| Nessun modello contiene uno `<script>`, un attributo `on*`, un `javascript:`, un `<iframe>`, un `<object>`, un `<embed>` o un `<base>` | `tests/ios/test_templates.py` |
| Ogni classe usata è una che `components.css` definisce | `tests/ios/test_templates.py` |
| Il `<title>` è «ELA» e basta: la cronologia di un browser viaggia | `tests/ios/test_templates.py` |
| Ogni `href` e ogni `action` è una rotta del companion; gli id viaggiano nella query, mai nel percorso | `tests/ios/test_templates.py` |
| I modelli e il codice che li riempie sono un mondo chiuso nei due versi | `tests/ios/test_templates.py` |
| Ogni fessura è un nome minuscolo che il compositore sa vedere | `tests/ios/test_templates.py` |
| Ogni pagina risponde con la `Content-Security-Policy` che vieta gli script, e i valori dell'utente arrivano con l'escape | `tests/api/test_companion.py` |
| Il modulo d'arruolamento e la pagina «rifiutata» portano i fogli dentro, in ogni modo in cui ci si arriva; la loro politica ammette solo l'hash del blocco che servono, e non nominano niente da caricare | `tests/api/test_enrolment_page.py` |
| Una foto di un progetto è servita solo se quel progetto la nomina, e solo la pagina che ne ha può mostrare immagini (M14.7, ADR 0084 §9) | `tests/api/test_companion_projects.py` |
| Un progetto chiuso al telefono non lascia traccia: le pagine sono, byte per byte, quelle di prima che nascesse; e i gesti del telefono su un progetto sono la risposta, la parola su un avviso e il «ferma», e nient'altro (M14.7, ADR 0084 §9) | `tests/api/test_companion_projects.py` |
| Il solo collegamento fuori da ELA è quello di una pull request, e lo scrive ELA (M14.7, ADR 0085 §2) | `tests/api/test_project_pages_on_github.py` |
| La domanda di ciò che andrebbe su GitHub si legge qui intera; si risponde qui se una policy la potrebbe coprire, e se no al Mac, anche per chi chiama la rotta a mano (M14.7, ADR 0085 §2) | `tests/api/test_projects_on_github.py` |
| Accanto a ciò che aspetta c'è l'ora in cui ELA decide di nuovo se suonare, e di un avviso si dice com'era con un tocco; che cosa si vuole dalla suoneria qui si vede soltanto (M14.7, ADR 0084 §10) | `tests/api/test_project_bell.py` |
| Di ciò che ELA ricorda qui si vede, si cerca, si corregge e si dimentica tutto; ogni gesto nomina ciò che la pagina mostrava; la cartella si apre solo al Mac, e qui il bottone non c'è (M15.4, ADR 0087 §8) | `tests/api/test_memory.py` |
| Niente di chi ha scritto ELA in ciò che ELA installa e serve: nessun host delle reti Tailscale di `TAILNET_RANGES` e nessun percorso assoluto dentro la home di un utente, qui e in `src/` (M9.6, ADR 0056). Il resto della regola di `CLAUDE.md` — un nome, una macchina descritta, una preferenza — è della review | `tests/architecture/test_the_author_is_not_in_the_product.py`, `test_no_tailnet_host_and_no_path_inside_a_home_in_src_and_apps` |

La prima riga e quella della `Content-Security-Policy` sono le **due difese di «niente JavaScript»**, e non sono la stessa cosa
detta due volte: se un giorno un valore sfuggisse all'escape, il browser si rifiuterebbe comunque
di eseguirlo.

## Arruolare il telefono

1. **Al Mac**, conia il codice del companion:

   ```
   ela node enroll --privacy TRUSTED --role companion
   ```

   Il codice dura **dieci minuti**, si usa una volta sola, e si copia con un doppio clic sulla
   cella `CODE` della tabella.

2. **Sull'iPhone**, apri `http://<indirizzo del Mac sulla tailnet>:<porta>/companion/` — la porta su
   cui ELA ascolta la dice `ela diagnostics`, riga `addresses`, sul Mac — **nel browser
   predefinito del telefono** — quello che si apre quando tocchi un collegamento —, incolla il
   codice nel modulo, lascia «IOS» nel campo Sistema, e invia. Da lì in poi il browser porta la
   sua credenziale in un cookie e la pagina si apre da sola.

   **Perché proprio il browser predefinito:** lo Shortcut e il tocco di una notifica aprono
   *quello*, e un cookie messo in un altro browser lì non si vede. Il predefinito può non essere
   Safari: con quale browser sono state fatte le misure lo dice M12.5, «Gli esiti delle misure, con
   data e macchina».

3. **Lo Shortcut**, per aprire la pagina senza digitare l'indirizzo. In Comandi: un'azione sola,
   **«Apri URL»**, con l'indirizzo del passo 2. **Chiamalo «Cruscotto»**: è il nome che Siri, nella
   misura di M12.5 («Gli esiti delle misure, con data e macchina»), ha riconosciuto anche a telefono
   bloccato — chiede il codice di sblocco e poi apre. «ELA» da solo Siri non l'ha capito, e «esegui
   ELA prova» ha funzionato solo a telefono sbloccato.

   Lo Shortcut **non contiene nessun segreto**: apre un indirizzo, e la credenziale è quella del
   browser. Condividerlo, esportarlo o sincronizzarlo non porta con sé niente.

## Che cosa sapere, detto una volta

- **Cambiare il browser predefinito vuol dire riarruolarsi**: il cookie sta nel browser in cui
  l'hai messo.
- **Con Chrome la cronologia e le schede possono sincronizzarsi sull'account Google.** Per questo
  gli indirizzi del companion non portano mai uno scopo o un nome: al più un id opaco.
- **L'app web della schermata Home resta fuori scope**: copia i cookie quando la aggiungi e poi li
  tiene separati, quindi non vede né una revoca né un riarruolamento.
- **La pagina di arruolamento porta i suoi fogli dentro** (M17.2c, ADR 0050), e così la pagina
  «rifiutata»: le due pagine che possono arrivare a chi non è ancora riconosciuto. I fogli restano
  dietro l'identità come tutto il resto — nessuna rotta risponde a chi non è nessuno —, e viaggiano
  in un blocco `<style>` dentro la risposta, che la politica ammette con il suo `sha256`, calcolato a
  ogni risposta dagli stessi file che una pagina riconosciuta collega.
- **Un task `LOCAL_ONLY` non si risponde dal telefono**: la pagina mostra la capability, il rischio
  e le ore, e dice che il contenuto resta sul Mac. Per rispondere dall'iPhone, il task va creato
  `TRUSTED`.
