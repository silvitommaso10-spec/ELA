# ELA — le pagine del Command Center

Fase 17 — il Command Center v1 (spec §46, §48; M17.2, ADR 0044). Qui ci sono **i modelli delle
pagine** che `ela.api` compone e serve al browser del Mac, e la guida per arruolarlo.

Non è un'applicazione e non è Python: sono file HTML con delle fessure — `{nome}` — che il
compositore riempie **sempre passando da `html.escape`**. L'aspetto è quello di
`apps/design-system/` (ADR 0042): i modelli usano le sue classi e non ne inventano, e la sfera si
**include** da `components/_orb.html` invece di ricopiarla.

`capabilities.txt` non è un modello: è **l'impronta** di ciò che ELA sapeva fare quando il Command
Center è stato costruito, generata da `scripts/generate_command_center.py`. Dice di sé che cos'è —
un allarme, non una dimostrazione — e che cosa fare quando suona.

## Le regole di questa cartella, e il test che le tiene

Le regole di ciò che sta in `apps/` non camminano Python: vivono nei test della loro cartella.

| Regola | Test |
|---|---|
| Nessun modello contiene uno `<script>`, un attributo `on*`, un `javascript:`, un `<iframe>`, un `<object>`, un `<embed>` o un `<base>` | `tests/command_center/test_templates.py` |
| Ogni classe usata è una che `components.css` definisce | `tests/command_center/test_templates.py` |
| Il `<title>` è «ELA» e basta: la cronologia di un browser viaggia | `tests/command_center/test_templates.py` |
| Ogni `href` e ogni `action` è una rotta della console; gli id viaggiano nella query, mai nel percorso | `tests/command_center/test_templates.py` |
| I modelli e il codice che li riempie sono un mondo chiuso nei due versi | `tests/command_center/test_templates.py` |
| Ogni fessura è un nome minuscolo che il compositore sa vedere | `tests/command_center/test_templates.py` |
| `capabilities.txt` è byte per byte ciò che il generatore produce, e una capability nuova fa fallire | `tests/command_center/test_capabilities.py` |
| Questo README nomina ogni test della cartella, e nessun altro | `tests/command_center/test_documents.py` |
| Una foto di un progetto è servita solo se quel progetto la nomina, e solo la pagina che ne ha può mostrare immagini (M14.7, ADR 0084 §9) | `tests/api/test_console_projects.py` |
| Le parole di un progetto stanno in una cornice che dice di chi sono, e nessun elemento della pagina viene da loro; il sì e la modifica sono due gesti; ciò che comincia un lavoro si dà dal Mac (M14.7, ADR 0084 §9) | `tests/api/test_console_projects.py` |
| Verso GitHub la pagina dice prima dove va il lavoro e che cosa partirebbe là; un sì a tutto il lavoro sta sotto il diff che lo mostra, ed è a quel commit; dove ELA offre due strade nessuna delle due è un sì (M14.7, ADR 0085 §1, §6, §9) | `tests/api/test_project_pages_on_github.py` |
| Una frase che ELA non capisce come un avviso preciso non è scritta, e la pagina chiede quale era; di un avviso si dice com'era con un tocco; che cosa si vuole dalla suoneria si dà dal Mac (M14.7, ADR 0084 §10) | `tests/api/test_project_bell.py` |
| Di ciò che ELA ricorda ogni gesto nomina ciò che la pagina mostrava: se è cambiato, non fa niente e lo mostra di nuovo. La cartella si apre e si ricomincia solo dal Mac dove gira ELA, lo dice il socket, e altrove quei bottoni non ci sono (M15.4, ADR 0087 §8) | `tests/api/test_memory.py` |
| Ogni pagina risponde con la `Content-Security-Policy` che vieta gli script, e i valori dell'utente arrivano con l'escape | `tests/api/test_console.py` |
| Il modulo d'arruolamento e la pagina «rifiutata» portano i fogli dentro, in ogni modo in cui ci si arriva; la loro politica ammette solo l'hash del blocco che servono, e non nominano niente da caricare | `tests/api/test_enrolment_page.py` |
| Niente di chi ha scritto ELA in ciò che ELA installa e serve: nessun host delle reti Tailscale di `TAILNET_RANGES` e nessun percorso assoluto dentro la home di un utente, qui e in `src/` (M9.6, ADR 0056). Il resto della regola di `CLAUDE.md` — un nome, una macchina descritta, una preferenza — è della review | `tests/architecture/test_the_author_is_not_in_the_product.py`, `test_no_tailnet_host_and_no_path_inside_a_home_in_src_and_apps` |

La prima e l'ultima riga sono le **due difese di «niente JavaScript»**, e non sono la stessa cosa
detta due volte: se un giorno un valore sfuggisse all'escape, il browser si rifiuterebbe comunque
di eseguirlo.

## Arruolare il browser del Mac

1. **Al Mac**, conia il codice della console:

   ```
   ela node enroll --privacy TRUSTED --role console
   ```

   Il codice dura **dieci minuti** e si usa una volta sola. Presentato su un'altra rotta di
   arruolamento è rifiutato **e non si consuma**: non hai perso niente.

2. **Nel browser**, apri `http://127.0.0.1:<porta>/console` — la porta su cui ELA ascolta la dice
   `ela diagnostics`, riga `addresses` —, oppure l'indirizzo del Mac sulla
   tailnet, se vuoi aprirlo da fuori —, incolla il codice, dai un nome e invia. Da lì in poi il
   browser porta la sua credenziale in un cookie e la pagina si apre da sola.

3. **Da quale indirizzo**, perché conta: un cookie è **di un browser e di un indirizzo**. Arruolata
   su `127.0.0.1`, la console non manda niente all'indirizzo della tailnet e viceversa — misurato
   (M17.2, misura C1). Arruola l'indirizzo che userai; se ne usi due, sono due console, e
   `ela device list` le mostra.

## Che cosa sapere, detto una volta

- **Il tetto di ciò che vedi si deriva da dove stai leggendo** (M17.2 dec. J). Su `127.0.0.1` il
  contenuto dei task `LOCAL_ONLY` è visibile: non sta lasciando la macchina su cui vive.
  Dall'indirizzo della tailnet vedi ciò che vede il telefono — l'id di quei task, non il
  contenuto. **La pagina lo dice nei due versi**, in fondo a ogni vista, e quella frase è anche il
  modo di accorgersi a occhio se qualcosa cominciasse a inoltrare le connessioni attraverso il
  loopback.
- **La console non prende lavoro**: non manda heartbeat e non è mai «disponibile», qualunque sia
  il suo ultimo contatto. Sono due fatti e due colonne, e il Device Center li mostra separati.
- **Il tema è scuro, sempre**, anche su un Mac in tema chiaro: seguire `prefers-color-scheme`
  vuole una media query che deve derivare il generatore del design system, non una superficie
  (M17.2 dec. F).
- **La pagina di arruolamento porta i suoi fogli dentro** (M17.2c, ADR 0050), e così la pagina
  «rifiutata»: le due pagine che possono arrivare a chi non è ancora riconosciuto. I fogli restano
  dietro l'identità come tutto il resto — nessuna rotta risponde a chi non è nessuno —, e viaggiano
  in un blocco `<style>` dentro la risposta, che la politica ammette con il suo `sha256`, calcolato a
  ogni risposta dagli stessi file che una pagina riconosciuta collega.
- **Il contenuto di un risultato non si legge qui.** Il riassunto di un task dice che il risultato
  c'è e dove si legge — `GET /tasks/<id>/results`, dietro il token del Core — e non finisce con
  «completato» come se non ci fosse niente.
- **Il Command Center v1 osserva e risponde**: approva, rifiuta e ferma un task. Non ne avvia, non
  mette in pausa, non cambia dispositivo né priorità: quelle rotte non esistono.
- **Un progetto si comincia, si legge e si ferma da qui** (M14.7, ADR 0084 §9): la pagina `Progetti`. Da una
  console che non è sul Mac si vede, si risponde e si ferma, e il resto la pagina dice dove si dà. A ciò che
  andrebbe su GitHub si risponde da lì solo se una policy lo potrebbe coprire (ADR 0085 §2).
- **Revocare una console** è `ela node revoke <id>`: la pagina successiva è il modulo di
  arruolamento.
