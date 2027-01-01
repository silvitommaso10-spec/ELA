Fase: v0.1 — Model Provider abstraction e ProviderRegistry (spec §26, §50, §54).

- `registry.py` — `ProviderRegistry`, il registro dei provider (port `ProviderRegistryPort`).
- `anthropic/` — l'adapter Anthropic: **l'unico posto in cui `import anthropic` è ammesso**
  (regola di architettura 24, contratto import-linter 10, ADR 0020).

Importare `ela.providers` non importa nessun SDK: l'adapter si prende esplicitamente con
`from ela.providers.anthropic import anthropic_provider`.

Il log dell'SDK resta spento, qualunque cosa chieda l'ambiente (M15.4, ADR 0088 §2): con
`ANTHROPIC_LOG=debug` scriverebbe l'intera richiesta, e lì ci sono le parole della persona.

Chi *chiama* un provider è uno solo: `ela.tools.model`, la base di `model.complete`, di
`memory.learn` e di `memory.supersede` (regola di architettura 25, ADR 0021 §5). Un provider
risponde a chiunque; che il contenuto dell'utente esca solo dietro una decisione del Guardian è una
proprietà di quel modulo, non della chiamata.
