# Note tecniche — inpa-bandi-closed

## Fonte

**Portale inPA** (MEF/DFP) — API pubblica non documentata:
`https://portale.inpa.gov.it/concorsi-smart/api/concorso-public-area/search-better`.
Harvest mensile con `scripts/harvest_bandi.py --status CLOSED` (script source,
`purpose: api_harvest`; `workers=3`, timeout alto perché l'API è lenta sulle
pagine profonde).

Copertura: **enti che pubblicano su inPA**, bandi nello stato CLOSED. Restano
fuori i concorsi pubblicati solo in Gazzetta Ufficiale, 4ª serie speciale
(Discussion `dataciviclab/dataciviclab#456`).

## Grano e chiave

- Una riga = un bando/avviso chiuso; `id` (UUID inPA) è la chiave naturale,
  deduplicata in clean.
- `num_posti` azzera sentinelle tutti-`9` e valori > 50.000; `is_graduatoria`
  marca le graduatorie scolastiche; `is_likely_update` marca gli aggiornamenti
  di procedura (regex ampia, tradeoff dichiarato nel clean).
- I mart escludono `is_graduatoria` e `is_likely_update` dai conteggi.

## Campi catturati e limiti dell'API

- Dal 2026-12-22 il raw conserva `descrizione_completa` (testo completo),
  `link_reindirizzamento` e `tipi_procedure_gruppo`, oltre a `descrizione`
  (breve).
- `sedi` è una lista piatta di stringhe nell'API viva (regioni e province;
  es. `["Lombardia","Liguria","Milano","Genova"]`), senza comune né mapping
  univoco provincia→regione nelle righe multi-sede. `regione`/`provincia` in
  clean sono insiemi ordinati separati.
- **Nessun campo comune di sede**: il comune è l'ente datore (`ente`), es.
  `Comune di Vicenza`; non tutti i bandi sono di un Comune.
- `data_pubblicazione` = data di pubblicazione inPA (`dataPubblicazione`), usata
  come proxy dell'apertura candidature; l'API non espone un campo «apertura»
  separato. `data_scadenza` = scadenza delle domande.
- `allegatoMediaId` e campi interni null/vuoti non sono salvati nel clean.
- 5.141 righe del clean non hanno `sedi` (snapshot 2026-11-25); 3.643 righe
  hanno più di una regione o provincia (multi-sede).

## Pulizia clean (qualità fonte)

- stesse regole di `inpa-bandi-open`: alias regioni e provincia→regione,
  date 2000-2100, `num_posti > 0`, `salary_* > 0`, esclusione titoli di prova,
  `is_likely_update` esteso a `convocazione`/`ammessi`/`prova finale`/
  `pubblicazione graduatoria`/`graduatoria finale`;
- il dataset tiene solo `status = 'CLOSED'` (l'API CLOSED può restituire
  occasionalmente righe cambiate a OPEN tra una pagina e l'altra);
- `Nazionale` non è regione/provincia (NULL).

## Mart

- `mart_trend_anno` — serie/KPI per anno di pubblicazione (esclude
  `is_graduatoria` e `is_likely_update`).
- `mart_ranking_ente` — nuovo, grano `[anno, ente]`: numero bandi validi,
  posti totali (somma non-null) e media posti; include i Comuni come ente
  datore. È il mart da usare per «quanti concorsi ha bandito il Comune X nel
  2026». `n_bandi` conta anche bandi senza `num_posti`.
- `mart_ranking_regione` — nuovo, grano `[anno, regione]`; solo bandi con una
  singola regione (le righe multi-sede restano fuori).
- `mart_composizione_categoria` — nuovo, grano `[anno, categoria]` con
  `quota_pct` calcolata sui bandi validi dell'anno (somma ~100 per anno,
  arrotondamenti).
- Regole in `mart.validate.table_rules`; `notes.md` e test in
  `tests/test_mart_semantica.py`.

## Verifiche

- Run completo 2026-12-22 dopo i fix: raw 80.230 → clean **80.156 righe**
  (29 colonne), 4/4 mart validati, readiness `ready (8/8)`; 7.738 enti.
- `status` = CLOSED su tutte le righe; 4.888 `is_likely_update`, 21
  `is_graduatoria`; 7.684 righe senza regione/provincia (di cui 5.123 senza
  `sedi`, il resto `Nazionale`); nessun `prov_no_reg`.
- Per anno: 2023 12.736 bandi / 100.222 posti, 2024 21.871 / 181.880, 2025
  23.373 / 248.530, 2026 21.200 / 128.471 (validi). `data_pubblicazione` NULL
  2 (refusi anno 0002/0202), `ente` NULL 8, `categoria` NULL 5; nessuna data
  >2100, nessun `num_posti`/salary non positivo, nessun titolo di test.
- Fonte: restano righe con date scadenza lontane (2099) e qualche `data_scadenza`
  < `data_pubblicazione` nella fonte; il clean non le inventa, le tiene come
  arrivate (salvo anni fuori 2000-2100).
