# Note tecniche — inpa-bandi-open

## Fonte

**Portale inPA** (MEF/DFP) — API pubblica non documentata:
`https://portale.inpa.gov.it/concorsi-smart/api/concorso-public-area/search-better`.
Harvest daily con `scripts/harvest_bandi.py --status OPEN` (script source, richiede
`TOOLKIT_ALLOW_SCRIPT_SOURCE=1`; `purpose: api_harvest`).

Copertura: **enti che pubblicano su inPA**. Non include i concorsi pubblicati
solo in Gazzetta Ufficiale, 4ª serie speciale (ASL, università, ecc.). Vedi
Discussion `dataciviclab/dataciviclab#456`.

## Grano e chiave

- Una riga = un bando/avviso con `status = OPEN` (snapshot giornaliero).
- `id` è la chiave naturale (UUID inPA), deduplicata con `ROW_NUMBER` in clean.
- `num_posti` azzera le sentinelle della fonte: valori tutti `9` (999/9999/...)
  e valori > 50.000 (graduatorie scolastiche); queste ultime alimentano
  `is_graduatoria = TRUE`.
- `is_likely_update` (regex ampia su titolo: calendari prove, rettifiche,
  graduatorie, scorrimenti, …) marca gli aggiornamenti di procedura che non
  sono nuovi bandi: i mart li escludono dai conteggi.

## Campi catturati e limiti dell'API

- Dal 2026-12-22 il raw conserva anche `descrizione_completa` (testo API
  `descrizione`, distinto da `descrizioneBreve`), `link_reindirizzamento`
  (`linkReindirizzamento`) e `tipi_procedure_gruppo`.
- `sedi` nell'API viva è una **lista piatta di stringhe** (`["Sicilia","Palermo"]`,
  in multi-sede `["Lombardia","Liguria","Milano","Genova"]`), non oggetti
  regione/provincia. `regione` e `provincia` nel clean sono liste ordinate
  distinte: l'abbinamento provincia→regione non è garantito nelle righe
  multi-sede. **Non esiste un campo comune**: il comune è ricostruibile solo
  come ente datore (`ente = 'Comune di …'`), non come sede del posto.
- `allegatoMediaId` (UUID presente in ~94% dei bandi) non è salvato: senza
  endpoint media non è leggibile. `group`, `importaCandidature`, `options`,
  `tests`, `numCandidaturePending/Submitted`, `procedureStatusLabel`, `status`
  ed `ente` sono null nel campione API.
- `data_pubblicazione` è la data di pubblicazione inPA (`dataPubblicazione`),
  usata come proxy della data di apertura candidature; l'API non espone un
  campo separato «apertura». `data_scadenza` è la scadenza candidature.

## Mart

- `mart_trend_anno` — serie/KPI per anno di pubblicazione; esclude
  `is_graduatoria` e `is_likely_update`.
- `mart_scadenze_calendario` — bandi aperti per data di scadenza futura
  (`data_scadenza >= CURRENT_DATE`); `posti_totali` può essere NULL se nessun
  bando della data dichiara posti.
- `mart_enti`, `mart_geografia_bandi`, `mart_profili_ricercati`,
  `mart_tipo_procedura` — viste dello snapshot corrente (solo `OPEN`, senza
  aggiornamenti/graduatorie). `mart_geografia_bandi` esclude le righe
  multi-regione e quelle senza regione (dichiarato in dashboard).
- `mart_ranking_ente` — nuovo, grano `[anno, ente]`: conteggio bandi validi per
  anno e media posti; include anche enti con bandi senza `num_posti`
  (`posti_totali` somma i valori non null).
- `mart_profili_ricercati` normalizza `figura_ricercata` in bucket larghi; il
  bucket `Altro` raccoglie le figure non mappate.

Tutti i mart escludono gli aggiornamenti (`is_likely_update = FALSE`), e i mart
di ranking/geografia escludono anche `is_graduatoria`. Regole in
`mart.validate.table_rules`.

## Verifiche

- Snapshot GCS del 2026-12-21: clean 1.605 righe, 854 enti, 109 righe multi-geo,
  1 senza `sedi`; `mart_trend_anno` 4 anni (2023-2026).
- API viva del 2026-12-22: 1.610 bandi aperti (differenza snapshot/live).
- Test di contratto/harvest in `tests/test_harvest_bandi.py` e
  `tests/test_mart_semantica.py`.
