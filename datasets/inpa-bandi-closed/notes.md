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

- Snapshot GCS del 2026-11-25: clean 78.675 righe, 7.693 enti, 3.643 multi-geo,
  5.141 senza `sedi`; anno 2026: 19.657 righe (18.587 validi escludendo
  `is_graduatoria`/`is_likely_update`), 4.568 enti; 21 righe `is_graduatoria`
  nel totale di cui 7 non già `is_likely_update` (prima incluse nel trend, ora
  escluse).
